# Thêm span, tag, lỗi và sự kiện tại điểm nghiệp vụ

Instrumentation tự động có thể quan sát HTTP, database hoặc các thư viện được hỗ trợ, nhưng thường không biết “đã kiểm tra giỏ hàng”, “đã quyết định từ chối” hay “đã hoàn tất bước lưu đơn”. Những mốc này thuộc logic ứng dụng.

Custom spans, thuộc tính, trạng thái lỗi và span events bổ sung ngữ cảnh tại điểm nghiệp vụ. Mục tiêu là giúp người điều tra hiểu công việc nào đang diễn ra và kết quả có nghĩa gì, đồng thời giữ trace dễ đọc và overhead phù hợp.

Bài học dùng checkout tổng hợp làm ví dụ. API, cách ánh xạ tags/status/events và những khả năng hiển thị trong Datadog phụ thuộc tracer cùng phiên bản. Đoạn Java sử dụng OpenTelemetry API để minh họa vòng đời chuẩn; nó cần một implementation/đường tích hợp tương thích đã được cấu hình gửi dữ liệu đến Datadog.

## 1. Chọn khoảng mù cần bổ sung

Giả sử trace hiện có:

```text
POST /checkout: 900 ms
├─ Inventory HTTP call: 150 ms
├─ Payment HTTP call: 300 ms
└─ Database query: 80 ms
```

Những span con cho thấy một số lời gọi, nhưng chưa giải thích các đoạn xử lý nghiệp vụ bên trong request. Không cộng/trừ mọi duration để kết luận chính xác phần thiếu là CPU: spans có thể lồng nhau, chồng lấp hoặc chưa bao phủ mọi nguồn chờ.

Một câu hỏi bổ sung có thể là:

```text
Bước quyết định và hoàn tất checkout mất bao lâu,
đi theo loại xử lý nào và kết thúc với outcome nào?
```

Custom span cần trả lời câu hỏi này, không chỉ thêm một lớp bao có cùng tên với HTTP span mà không thêm thông tin.

### Chọn ranh giới có nghĩa

Các ranh giới thường hữu ích:

- Kiểm tra một nhóm điều kiện nghiệp vụ.
- Tính toán giá hoặc tổng hợp kết quả.
- Thực hiện một bước workflow.
- Chờ/tương tác với một thành phần chưa được instrument.
- Chạy một tác vụ nền có đơn vị công việc rõ.

Không cần tạo span cho mọi getter, vòng lặp hoặc dòng code. Quá nhiều spans nhỏ làm khó đọc và tăng lượng dữ liệu mà chưa chắc thêm bằng chứng.

## 2. Span, tag, lỗi và sự kiện khác nhau thế nào?

| Thành phần | Dùng để mô tả | Ví dụ |
| --- | --- | --- |
| Span | Một thao tác có thời điểm bắt đầu/kết thúc | `checkout.submit` |
| Tag/attribute | Thuộc tính của thao tác | `checkout.flow=standard` |
| Trạng thái lỗi | Thao tác thất bại theo hợp đồng quan sát | Không hoàn tất do lỗi kỹ thuật |
| Span event | Một mốc xảy ra trong vòng đời span | `checkout.validation.completed` |
| Log liên quan | Thông điệp chi tiết có context phù hợp | Thông tin chẩn đoán được phép giữ |

Tag là ngữ cảnh, event là mốc thời gian, còn span là khoảng hoạt động. Event không có duration riêng như một child span.

Trong các API chuẩn, từ attribute có thể được dùng; trong giao diện Datadog thường gặp cách gọi tag. Cần kiểm tra cách dữ liệu thật được ánh xạ để tìm và phân tích đúng.

## 3. Viết hợp đồng cho custom span

Ví dụ thiết kế:

| Mục | Quy ước |
| --- | --- |
| Span name/operation | `checkout.submit`, một tên ổn định |
| Điểm bắt đầu | Khi bắt đầu orchestration nghiệp vụ theo hợp đồng |
| Điểm kết thúc | Khi có kết quả của thao tác đồng bộ này |
| Parent | Current span hợp lệ của request hoặc công việc |
| Outcome | `approved`, `declined`, `technical_error` |
| Thuộc tính | Flow hoặc loại phương thức đã được phân nhóm có chủ đích |
| Sự kiện | Một số mốc hữu ích, không ghi mọi item |
| Lỗi | Theo định nghĩa của thao tác, khác lỗi của attempt bên trong |

Một span đồng bộ kết thúc không tự chứng minh mọi xử lý bất đồng bộ sau đó đã hoàn thành. Nếu cần đo workflow dài hơn, thiết kế ranh giới và liên kết công việc theo mô hình hỗ trợ.

### Tên span/resource phải ổn định

Không đặt:

```text
checkout.submit.order-<mã riêng từng đơn>
```

làm operation mới cho mỗi lần thực hiện. Dùng tên thao tác ổn định và chỉ giữ định danh chi tiết ở thuộc tính/tín hiệu được phép khi thực sự cần.

Resource name trong Datadog có cách xác định theo instrumentation. Không mặc định một attribute bất kỳ tự thay đổi resource; nếu cần custom resource, dùng cơ chế tracer hỗ trợ và kiểm chứng.

## 4. Giữ quan hệ với trace hiện có

Custom span thông thường nên kế thừa current context của thao tác đang xử lý, thay vì tự tạo trace mới không cần thiết.

```mermaid
flowchart TD
    H[Span HTTP request] --> B[Custom span checkout.submit]
    B --> I[Span gọi inventory đã có]
    B --> P[Span gọi payment đã có]
    B --> D[Span database đã có]
```

Đây là cấu trúc mong muốn khi các lời gọi chạy trong context của custom span và instrumentation tự động tương thích. Kết quả thực tế cần được kiểm tra.

### 4.1. Tạo span và làm current là hai bước

Một API có thể tạo span nhưng chưa đưa nó thành current. Nếu không kích hoạt context phù hợp, lời gọi con có thể tiếp tục nằm dưới span khác hoặc không có quan hệ như thiết kế.

### 4.2. Đóng scope khác kết thúc span

Scope quản lý context hiện hành. End/finish quản lý vòng đời span. Dùng đúng cơ chế của thư viện để khôi phục context trước và kết thúc span trong mọi nhánh xử lý.

Đừng chỉ kết thúc span ở đường thành công. Exception hoặc early return cũng phải đi qua cơ chế đóng phù hợp.

### 4.3. Không chia sẻ current span qua biến global

Nhiều request có thể chạy đồng thời. Một biến “span gần nhất” dùng chung có thể gắn tags/events của request này vào request khác.

Truyền context theo cơ chế được runtime/tracer hỗ trợ, đặc biệt qua thread pool hoặc công việc bất đồng bộ.

## 5. Ví dụ Java dùng OpenTelemetry API

Giả định trước khi dùng đoạn mã:

- Service có một tracing implementation phù hợp, được khởi tạo đúng.
- Đường dữ liệu tới Datadog đã được kiểm chứng.
- Nếu dùng Datadog tracer kết hợp API OpenTelemetry, tính tương thích và cấu hình cầu nối được xác nhận theo phiên bản.
- Không tự thêm một SDK/exporter thứ hai tạo spans trùng với đường đang hoạt động.

Chỉ có dependency API không tự bảo đảm tạo trace có thể tìm. Một API chưa có implementation phù hợp có thể không xuất dữ liệu.

```java
import java.util.Locale;
import java.util.Objects;

import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class CheckoutObservation {
    private static final Tracer TRACER =
        GlobalOpenTelemetry.getTracer("learning-checkout-business");

    public enum Outcome {
        APPROVED,
        DECLINED
    }

    @FunctionalInterface
    public interface CheckoutAction {
        Outcome run() throws Exception;
    }

    public static Outcome observe(CheckoutAction action) throws Exception {
        Span span = TRACER.spanBuilder("checkout.submit")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("checkout.flow", "standard");
            span.addEvent("checkout.started");

            Outcome outcome = Objects.requireNonNull(action.run());

            span.setAttribute(
                "checkout.outcome",
                outcome.name().toLowerCase(Locale.ROOT)
            );
            span.addEvent("checkout.finished");
            return outcome;
        } catch (Exception error) {
            span.setAttribute("checkout.outcome", "technical_error");
            span.recordException(error);
            span.setStatus(StatusCode.ERROR, "Checkout operation failed");
            throw error;
        } finally {
            span.end();
        }
    }
}
```

Đây là wrapper cho một thao tác đồng bộ. Callback phải trả kết quả khi đơn vị công việc đã kết thúc theo hợp đồng. Nếu callback chỉ trả một future đang chạy, wrapper trên sẽ kết thúc quá sớm; cần cơ chế async tương ứng.

### 5.1. Cách thử bằng dữ liệu tổng hợp

Có thể gọi wrapper trong một request lab đã được instrument:

```java
CheckoutObservation.observe(
    () -> CheckoutObservation.Outcome.APPROVED
);
```

Trường hợp từ chối nghiệp vụ:

```java
CheckoutObservation.observe(
    () -> CheckoutObservation.Outcome.DECLINED
);
```

Trường hợp lỗi kỹ thuật tổng hợp:

```java
CheckoutObservation.observe(() -> {
    throw new IllegalStateException("Synthetic checkout dependency failure");
});
```

Đoạn cuối cố ý ném exception. Test qua môi trường lab với cơ chế xử lý request phù hợp, không tạo lỗi tùy ý trên production.

### 5.2. Code không thay đổi kết quả nghiệp vụ

Wrapper trả lại outcome và ném lại exception để logic gọi xử lý theo hợp đồng. Không nuốt lỗi chỉ để trace trông thành công, và không ném thêm lỗi nghiệp vụ chỉ để tạo span đỏ.

Instrumentation phải quan sát hành vi có nghĩa, không tự thay quyết định của ứng dụng.

### 5.3. Ghi exception cần kiểm tra nội dung

`recordException` có thể đưa message/stack trace và metadata lỗi vào telemetry theo implementation. Ví dụ dùng exception tổng hợp không có dữ liệu thật.

Trước khi dùng với nguồn thật, kiểm tra exception message và chính sách capture/scrub. Không mặc định mọi exception đều chỉ chứa thông tin an toàn; URL, câu truy vấn hoặc dữ liệu đầu vào có thể xuất hiện trong đó.

## 6. Phân biệt declined với technical error

Một thanh toán bị từ chối theo nghiệp vụ và một timeout kỹ thuật là hai kết quả khác nhau.

| Tình huống | Outcome minh họa | Có nhất thiết đánh dấu span ERROR không? |
| --- | --- | --- |
| Hoàn tất thành công | `approved` | Không theo hợp đồng ví dụ |
| Từ chối hợp lệ theo nghiệp vụ | `declined` | Không trong ví dụ; cần chính sách của hệ thống |
| Không hoàn tất do lỗi kỹ thuật | `technical_error` | Có theo hợp đồng ví dụ |
| Attempt lỗi rồi phục hồi | Outcome cuối cùng tùy kết quả | Đọc span attempt và span cha riêng |

Không có một quy tắc chung rằng mọi outcome không approved đều là lỗi kỹ thuật. Nhưng cũng không nên bỏ error flag của sự cố thật chỉ để giảm tỷ lệ lỗi hiển thị.

### Lỗi ở đâu thì ghi ở đó

Một attempt payment timeout có thể có child span lỗi. Nếu retry sau thành công, span orchestration có thể kết thúc thành công theo hợp đồng. Người điều tra cần thấy cả chi phí retry và kết quả cuối.

Nếu callback chỉ ghi log lỗi rồi trả approved dù thao tác thực thất bại, wrapper không tự biết sự thật. Định nghĩa kết quả phải được thực thi ở logic nghiệp vụ.

### Record exception và set status là hai ý nghĩa

Trong API của ví dụ, ghi exception bổ sung thông tin lỗi; đặt status thể hiện trạng thái thao tác. Không giả định một API luôn tự thực hiện bước kia.

Cách Datadog ánh xạ status/error fields cần được kiểm tra trên span thật, không chỉ dựa vào màu sắc kỳ vọng của code mẫu.

## 7. Chọn tags có giá trị điều tra

Những thuộc tính thường có ích khi định nghĩa rõ:

| Thuộc tính | Câu hỏi |
| --- | --- |
| `checkout.flow` | Thao tác theo quy trình nào? |
| `checkout.outcome` | Kết quả cuối của đơn vị công việc là gì? |
| Nhóm phương thức thanh toán | Có tập trung ở một loại xử lý không? |
| Nhóm lý do từ chối | Có phân loại nghiệp vụ hữu hạn cần xem không? |
| Số lượng item | Quy mô công việc có liên quan duration không? |

Các tên ngoài ví dụ cần theo schema tổ chức và tracer. Không thêm mọi field của request vào span chỉ vì API cho phép.

### 7.1. Danh mục hữu hạn thay cho nội dung tự do

`decline_reason_class=validation` dễ nhóm hơn toàn bộ message lỗi. Một thông điệp chứa mã riêng liên tục sẽ tạo nhiều giá trị và có thể mang dữ liệu không cần thiết.

Giữ thông tin chi tiết được phép ở logs khi cần, với tương quan phù hợp.

### 7.2. Định danh chi tiết không phải chiều metric mặc định

Order ID hoặc request ID có thể cần cho điều tra một tình huống nhưng không cần đưa thành tag của mọi metric tạo từ spans.

Cardinality của dữ liệu tracing, indexing và metric có cách quản lý riêng. Một attribute có trên span không tự có nghĩa nên được dùng làm chiều nhóm cho mọi sản phẩm downstream.

### 7.3. Service/env/version có nguồn chuẩn riêng

Không đặt lại service hoặc env cho từng custom span bằng giá trị ngẫu nhiên. Giữ danh tính từ cấu hình triển khai theo cơ chế supported.

Nếu custom span vô tình có tên service khác, trace có thể trông như một thành phần mới dù code vẫn trong cùng ứng dụng. Kiểm tra mapping trước khi dùng dữ liệu cho dashboard.

## 8. Dùng span events cho mốc có nghĩa

Events phù hợp cho một số mốc trong vòng đời thao tác:

```text
checkout.validation.completed
checkout.inventory.reserved
checkout.persistence.completed
```

Chỉ ghi khi mốc thực sự xảy ra. Không thêm sự kiện “persisted” trước khi kết quả lưu đã được xác nhận theo hợp đồng.

### 8.1. Event không thay child span có duration

Nếu cần biết bước reserve inventory mất bao lâu, một child span có ranh giới phù hợp có thể hữu ích hơn một event đơn lẻ.

Hai events start/end có thể cung cấp mốc, nhưng không tự có mọi ngữ nghĩa, quan hệ và phép phân tích của một span. Chọn loại dữ liệu theo câu hỏi.

### 8.2. Giới hạn số events

Không tạo một event cho mỗi phần tử của một batch lớn nếu mục đích chỉ là ghi tổng số item. Trace có thể trở nên rất lớn và implementation có giới hạn/lựa chọn dữ liệu.

Có thể ghi số lượng cùng một số mốc quan trọng. Nếu cần chi tiết từng item, thiết kế nguồn khác hoặc phạm vi riêng có mục đích.

### 8.3. Xác nhận khả năng xuất và hiển thị

Tracer/API, exporter hoặc đường cầu nối, intake và giao diện đều có điều kiện hỗ trợ. Nếu event không xuất hiện, kiểm tra toàn tuyến và phiên bản trước khi thay nó bằng một tag có timestamp ở mỗi request.

Một span có thể hiện ra đúng trong Datadog nhưng một phần event attributes không được thể hiện theo kỳ vọng. Ghi khả năng đã kiểm chứng, không suy mọi trường đều được giữ như nhau.

## 9. Custom spans và instrumentation tự động

### 9.1. Tránh đo trùng một thao tác

Nếu thư viện HTTP đã tạo span cho payment call, thường không cần thêm một custom span có cùng ranh giới và không thêm nghĩa gì. Có thể bổ sung ngữ cảnh nghiệp vụ ở span orchestration hoặc vị trí phù hợp.

Nếu tạo thêm một lớp để mô tả retry tổng thể, đặt tên và hợp đồng rõ: lớp bao là toàn quá trình thử, child spans là từng lần gọi.

### 9.2. Không sửa mọi span đang active tùy ý

Active span có thể là một thao tác hạ tầng hoặc child span khác với điểm nghiệp vụ muốn mô tả. Gắn outcome checkout lên một span database chỉ vì nó đang active có thể làm người đọc hiểu sai.

Chọn đúng span sở hữu ngữ nghĩa đó. Khi cần, tạo custom span có ranh giới riêng và giữ tham chiếu trong phạm vi an toàn theo API.

### 9.3. Kế thừa context phải được kiểm tra

Kiểm tra trace cuối: custom span có parent mong muốn không, những lời gọi bên trong có nằm dưới nó theo thiết kế không và có duplicate spans không.

Một cấu trúc đúng trên giấy chưa bảo đảm hai instrumentation libraries phối hợp như mong muốn ở runtime.

## 10. Xử lý bất đồng bộ và retry

### 10.1. Không kết thúc span trước công việc

Nếu một phương thức submit trả future ngay, span đồng bộ bao quanh việc submit chỉ đo thời gian xếp lịch, không đo toàn bộ tác vụ.

Muốn đo hoàn tất async, cần gắn end/error vào vòng đời completion theo cơ chế hỗ trợ, truyền context đúng và bảo đảm kết thúc một lần.

### 10.2. Context có thể sống khác phạm vi gọi

Đừng giữ scope của request mở trên một thread sau khi request đã trả để chờ công việc không liên quan. Điều đó có thể làm các thao tác sau nhận sai parent.

Dùng context propagation hoặc span links/parenting theo ngữ nghĩa của công việc và mức hỗ trợ, thay vì truyền một span qua mọi nơi theo cách thủ công.

### 10.3. Retry cần phân biệt tổng và lần thử

Một thiết kế có thể gồm:

```text
checkout.submit: kết quả orchestration
└─ payment.authorize: quá trình thanh toán theo hợp đồng
   ├─ attempt 1: lỗi
   └─ attempt 2: thành công
```

Không bắt buộc tạo đủ mọi lớp cho mọi ứng dụng. Chọn ranh giới hữu ích và để instrumentation hiện có cung cấp các spans phù hợp.

## 11. Sampling và dữ liệu downstream

Custom span/tag/event không bảo đảm trace đó chắc chắn được giữ để tìm. Cơ chế lấy mẫu, tiếp nhận, lưu giữ, giới hạn và quyền vẫn có thể ảnh hưởng.

Không dùng count custom spans được giữ làm tổng số checkout nếu tập đó không có tính đầy đủ hoặc phương pháp thống kê phù hợp. Metrics nghiệp vụ cần hợp đồng cùng tuyến dữ liệu riêng khi dùng để đo quy mô.

Nếu tạo metrics từ spans, xác định quy tắc nhìn tập nào, nằm trước/sau lựa chọn dữ liệu và dùng thuộc tính nào làm tags. Một thay đổi outcome hoặc span name có thể thay tập metric đầu vào.

Giữ đồng nhất đơn vị nếu duration được đưa ra nhiều tín hiệu. Một trường numeric milliseconds trên log không tự tương đương duration chuẩn của span theo mọi API.

## 12. Kiểm chứng bằng tình huống biết trước

| Tình huống | Điều cần quan sát |
| --- | --- |
| Approved | Có span đúng parent, outcome approved, event hoàn tất và thời lượng hợp lý |
| Declined | Outcome declined theo hợp đồng, không nhầm thành lỗi kỹ thuật ngoài thiết kế |
| Exception tổng hợp | Có chi tiết lỗi được phép, trạng thái ERROR và span đã kết thúc |
| Early return trong logic | Span vẫn kết thúc qua cơ chế vòng đời |
| Retry phục hồi | Attempt lỗi có ngữ cảnh, outcome cuối không bị đánh đồng |
| Async | Ranh giới span phản ánh đúng việc submit hay hoàn tất đã chọn |
| Trường có ID riêng | Không nằm trong operation/resource hoặc metric tags ngoài ý định |
| Event không thấy | Kiểm tra khả năng thư viện/export/intake cùng chính sách dữ liệu |

### Các bước đầu cuối

1. Ghi service/env/version, tracer/API version và thời gian thử.
2. Xác nhận implementation tracing hoạt động trước khi xét custom code.
3. Tạo một số thao tác hữu hạn với kết quả đã biết.
4. Kiểm tra Agent/collector cùng đường gửi khi cần.
5. Mở trace mới trong Datadog, xác nhận parent, operation/resource, tags, lỗi và events.
6. Đối chiếu logs hoặc kết quả request để bảo đảm instrumentation không đổi hành vi.
7. Ghi giới hạn sampling, phiên bản và dữ liệu chưa xác nhận.

Không thấy một trace riêng không đủ kết luận code không chạy; cũng không dùng một trace thành công để xác nhận mọi nhánh lỗi đều đúng.

## 13. Theo dõi overhead và chất lượng

Sau khi mở rộng instrumentation, theo dõi số spans mỗi request, kích thước dữ liệu, CPU/RAM ứng dụng, độ trễ gửi và thông tin bị bỏ nếu có.

Một span quá rộng có thể khó định vị; quá nhiều spans nhỏ có thể tạo nhiễu. Events và attributes cũng có giới hạn cùng chi phí xử lý, không phải một kho dữ liệu tùy ý vô hạn.

Giữ chủ sở hữu cho tên span, outcome và danh mục thuộc tính. Khi refactor code, kiểm tra các query, metric từ spans hoặc monitor phụ thuộc vào tên/field đó.

Đổi ngữ nghĩa không nên chỉ đổi một giá trị trong code mà bỏ mặc người đọc lịch sử. Ghi thời điểm và phạm vi thay đổi khi nó ảnh hưởng kết luận vận hành.

## 14. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Thêm API nhưng chưa có tracing implementation | Không có dữ liệu xuất | Xác nhận runtime và đường tích hợp |
| Tạo span nhưng không quản lý scope | Quan hệ child không như ý định | Dùng cơ chế current context đúng |
| Chỉ end ở đường thành công | Span không kết thúc khi lỗi | Vòng đời có finally/completion phù hợp |
| Dùng ID làm operation/resource | Tên phân mảnh, cardinality tăng | Tên ổn định và chi tiết ở thuộc tính phù hợp |
| Mọi declined đều bị đánh dấu technical error | Sai đánh giá kết quả hệ thống | Hợp đồng outcome/error rõ |
| Record exception được coi là tự đủ mọi trạng thái | Lỗi không ánh xạ như kỳ vọng | Kiểm tra status và trường lỗi thật |
| Span async kết thúc lúc submit | Đo sai ranh giới | Theo vòng đời công việc đã chọn |
| Event mỗi item trong batch lớn | Trace nặng và khó đọc | Mốc hữu hạn, số lượng tổng hợp có nghĩa |
| Ghi toàn exception/input không xem nội dung | Đưa dữ liệu không cần vào trace | Schema/capture policy và fixture tổng hợp |

## 15. Bài thực hành instrument một điểm nghiệp vụ

Trong môi trường được phép:

1. Chọn một khoảng mù trong trace hiện có.
2. Viết hợp đồng span: tên, ranh giới, parent và outcome.
3. Chọn API/tracer tương thích với đường Datadog đang dùng.
4. Tạo span với scope và vòng đời đầy đủ.
5. Thêm một số tags hữu hạn có câu hỏi sử dụng rõ.
6. Thêm hai mốc event thực sự có nghĩa hoặc giải thích vì sao cần child span thay thế.
7. Ghi lỗi kỹ thuật đúng nơi, tách khỏi từ chối nghiệp vụ.
8. Thử approved, declined, exception và retry/async nếu thuộc phạm vi.
9. Xem trace mới, đối chiếu hành vi ứng dụng cùng các giới hạn dữ liệu.
10. Ghi chủ sở hữu, thuộc tính không được thu và đối tượng downstream phụ thuộc.

Bài học hoàn tất khi custom instrumentation làm rõ một câu hỏi nghiệp vụ mà không đổi nghĩa kết quả hoặc phá quan hệ trace. Span, tag, lỗi và events được đặt đúng ranh giới giúp Datadog nối đường thực thi kỹ thuật với công việc thực tế của ứng dụng để điều tra có căn cứ hơn.