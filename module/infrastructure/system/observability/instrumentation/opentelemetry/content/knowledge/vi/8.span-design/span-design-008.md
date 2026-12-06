# Ngoại lệ đã xử lý, thao tác dự phòng và kết quả đầu cuối

Một yêu cầu đặt hàng có thể gọi dịch vụ kho chính, thử lại khi gặp timeout rồi chuyển sang kho dự phòng. Lần gọi đầu tiên có thể thất bại, nhưng toàn bộ thao tác vẫn hoàn tất thành công nhờ phương án dự phòng. Nếu chỉ nhìn trạng thái của span ngoài cùng, người vận hành có thể bỏ lỡ lỗi phụ thuộc đã được phục hồi. Nếu đánh dấu toàn bộ trace là lỗi ngay khi lần gọi đầu tiên thất bại, dữ liệu lại thể hiện sai kết quả mà người dùng nhận được.

Thiết kế span cần phân biệt **kết quả của từng lần thử**, **kết quả của thao tác nghiệp vụ** và **kết quả đầu cuối của request**. Span của lần gọi thất bại có thể mang trạng thái `ERROR`; span nghiệp vụ bao quanh có thể kết thúc bình thường nếu fallback thành công. Nếu mọi phương án đều thất bại, span nghiệp vụ cần thể hiện lỗi cuối cùng. Cấu trúc này giúp trace vừa giữ được chi tiết sự cố, vừa phản ánh đúng kết quả thực tế.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, các ví dụ dùng ứng dụng Java/Spring Boot để mô hình hóa retry, fallback và ngoại lệ đã xử lý. Mục tiêu là tạo trace đủ rõ để điều tra mà không biến một lần phục hồi thành một lỗi đầu cuối giả hoặc làm mất dấu lỗi phụ thuộc.

## 1. Ba cấp độ kết quả cần quan sát

Khi một request có nhiều bước và có cơ chế phục hồi, hãy phân biệt ba cấp độ:

| Cấp độ | Phạm vi | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|---|
| Lần thử (attempt) | Một lời gọi tới phụ thuộc | Lần gọi cụ thể có thành công không? | Gọi kho chính timeout |
| Thao tác nghiệp vụ | Một công việc có thể gồm nhiều lần thử | Công việc có hoàn thành theo quy tắc nghiệp vụ không? | Kho dự phòng giữ hàng thành công |
| Request đầu cuối | Toàn bộ xử lý của request | Người gọi cuối cùng nhận kết quả gì? | API trả về đơn hàng đã được giữ hàng |

Một trace có thể có cấu trúc như sau:

```mermaid
flowchart TD
    A[HTTP server span: POST /orders] --> B[Business span: order.submit]
    B --> C[Attempt span: inventory.reserve primary]
    B --> D[Attempt span: inventory.reserve backup]
    B --> E[Business event: fallback succeeded]
```

Trong trường hợp này, span kho chính ghi nhận timeout và kết thúc với `ERROR`. Span kho dự phòng ghi nhận thành công. Span `order.submit` không nhất thiết phải có `ERROR`, vì thao tác nghiệp vụ đã hoàn thành. Server span phản ánh kết quả HTTP cuối cùng theo instrumentation của HTTP server.

## 2. Chọn ranh giới span theo ý nghĩa vận hành

Span nên đại diện cho một đơn vị công việc có thể giải thích được khi đọc trace. Với retry và fallback, nên có một span cho thao tác nghiệp vụ bao quanh và một span con cho mỗi lần gọi phụ thuộc.

- **Span nghiệp vụ:** mô tả ý định tổng thể, ví dụ `inventory.reserve` hoặc `order.submit`. Nó trả lời thao tác có hoàn tất hay không sau tất cả chiến lược phục hồi.
- **Span attempt:** mô tả một lần gọi cụ thể tới phụ thuộc, ví dụ `inventory.reserve` với thuộc tính `app.inventory.provider=primary` hoặc `backup`.
- **Event:** đánh dấu một mốc trong span nghiệp vụ như `inventory.fallback.started`, `inventory.fallback.succeeded` hoặc `inventory.retry.exhausted`.
- **Server/client span tự động:** thể hiện ranh giới HTTP hoặc thư viện phụ thuộc đã được agent instrument. Không tạo span thủ công trùng với cùng một lời gọi nếu agent đã tạo span phù hợp.

Tên span nên ổn định, có cardinality thấp. Không đưa order ID, user ID, exception message hoặc URL chứa dữ liệu động vào tên span. Giá trị cần phân biệt lần thử nên được đặt trong attributes có tập giá trị giới hạn, ví dụ `app.inventory.provider=primary|backup` và `retry.attempt=1|2|3`.

## 3. Ghi lỗi ở span của lần thử thất bại

Khi một lần gọi phụ thuộc thực sự thất bại, span mô tả lần gọi đó nên lưu exception và trạng thái `ERROR`. Điều này giữ lại bằng chứng kỹ thuật ngay cả khi tầng nghiệp vụ bắt exception và tiếp tục bằng fallback.

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public Reservation reserveAt(
        String provider,
        InventoryGateway gateway,
        Order order) {
    Span attempt = tracer.spanBuilder("inventory.reserve")
            .setSpanKind(SpanKind.CLIENT)
            .startSpan();

    try (Scope scope = attempt.makeCurrent()) {
        attempt.setAttribute("app.inventory.provider", provider);
        Reservation reservation = gateway.reserve(order);
        attempt.setAttribute("app.dependency.outcome", "success");
        return reservation;
    } catch (InventoryUnavailableException exception) {
        attempt.recordException(exception);
        attempt.setStatus(StatusCode.ERROR);
        attempt.setAttribute("app.dependency.outcome", "failure");
        throw exception;
    } finally {
        attempt.end();
    }
}
```

Ví dụ giả định `InventoryGateway` ném `InventoryUnavailableException` khi dịch vụ kho không thể hoàn tất yêu cầu. Trong ứng dụng thực tế, có thể dùng HTTP client instrumentation để tạo client span tự động; khi đó chỉ thêm span thủ công nếu cần một ranh giới attempt hoặc ngữ nghĩa riêng mà span tự động chưa thể hiện.

`recordException()` ghi exception event trên span. `setStatus(StatusCode.ERROR)` thể hiện lần gọi đã thất bại. Hãy tránh ghi toàn bộ exception message nếu nó có thể chứa request body, token, thông tin cá nhân hoặc dữ liệu nghiệp vụ nhạy cảm. Loại exception và mã lỗi đã được chuẩn hóa thường hữu ích hơn nội dung tùy ý.

## 4. Span nghiệp vụ bao quanh retry và fallback

Span nghiệp vụ nên bao phủ toàn bộ chiến lược phục hồi. Nếu kho chính lỗi nhưng kho dự phòng thành công, span attempt đầu tiên vẫn có lỗi; span nghiệp vụ có thể kết thúc mà không đánh dấu `ERROR`.

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public Reservation reserveWithFallback(Order order) {
    Span operation = tracer.spanBuilder("inventory.reserve")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

    try (Scope scope = operation.makeCurrent()) {
        try {
            Reservation result = reserveAt("primary", primaryGateway, order);
            operation.setAttribute("app.operation.outcome", "success");
            return result;
        } catch (InventoryUnavailableException primaryFailure) {
            operation.setAttribute("app.inventory.fallback.used", true);
            operation.addEvent("inventory.primary.failed",
                    Attributes.of(AttributeKey.stringKey("error.type"),
                            primaryFailure.getClass().getName()));

            try {
                Reservation result = reserveAt("backup", backupGateway, order);
                operation.addEvent("inventory.fallback.succeeded");
                operation.setAttribute("app.operation.outcome", "success");
                return result;
            } catch (InventoryUnavailableException fallbackFailure) {
                operation.setStatus(StatusCode.ERROR);
                operation.setAttribute("app.operation.outcome", "failure");
                operation.addEvent("inventory.fallback.failed",
                        Attributes.of(AttributeKey.stringKey("error.type"),
                                fallbackFailure.getClass().getName()));
                throw fallbackFailure;
            }
        }
    } finally {
        operation.end();
    }
}
```

Trong ví dụ:

- Span attempt `primary` ghi exception và kết thúc với `ERROR`.
- Event trên span nghiệp vụ cho biết fallback đã được kích hoạt.
- Span attempt `backup` ghi kết quả lần gọi dự phòng.
- Nếu backup thành công, span nghiệp vụ ghi outcome `success` và không bị đánh dấu `ERROR` chỉ vì primary thất bại.
- Nếu backup cũng thất bại, span nghiệp vụ đặt status `ERROR` và ghi event về loại lỗi cuối cùng; exception chi tiết đã được ghi trên span attempt.

Không nhất thiết phải gọi `setStatus(StatusCode.OK)` khi fallback thành công. Status mặc định `UNSET` thường phù hợp cho thao tác không có lỗi cuối cùng. Hãy dùng thuộc tính nghiệp vụ như `app.operation.outcome` hoặc event để diễn tả trạng thái phục hồi nếu cần truy vấn riêng.

## 5. Khi nào một ngoại lệ được xem là lỗi?

Không phải mọi exception đều có cùng ý nghĩa. Hãy phân loại theo kết quả của đơn vị công việc mà span đang mô tả:

| Tình huống | Span attempt | Span nghiệp vụ | Lý do |
|---|---|---|---|
| Primary timeout, backup thành công | `ERROR` | Không cần `ERROR` | Một phụ thuộc lỗi nhưng thao tác được phục hồi |
| Retry lần đầu lỗi, lần sau thành công | Attempt lỗi có `ERROR`; attempt thành công bình thường | Không cần `ERROR` | Kết quả cuối cùng thành công |
| Tất cả lần thử đều thất bại | Các attempt lỗi có `ERROR` | `ERROR` | Không hoàn thành được thao tác |
| Business validation từ chối hợp lệ | Tùy ngữ nghĩa span và quy ước giao thức | Thường không coi là lỗi hệ thống | Từ chối có thể là kết quả nghiệp vụ dự kiến |
| Lỗi lập trình không được xử lý | Span liên quan ghi exception và `ERROR` | Span bao quanh cũng `ERROR` nếu thao tác thất bại | Không có phương án phục hồi |
| Dùng cache stale theo chính sách cho phép | Cache miss/refresh attempt có thể được ghi event hoặc trạng thái phù hợp | Có thể thành công hoặc degraded | Kết quả vẫn được cung cấp nhưng chất lượng dữ liệu khác |

Một exception được bắt và chuyển thành kết quả nghiệp vụ hợp lệ không nhất thiết làm span ngoài cùng thành `ERROR`. Ngược lại, nếu ngoại lệ khiến thao tác mà span đại diện không hoàn thành, hãy ghi trạng thái lỗi ở cấp đó. Không đặt status theo việc có đi vào `catch` hay không; đặt theo ý nghĩa kết quả của span.

Với HTTP server span, hãy tuân theo HTTP semantic conventions và instrumentation của framework. Không suy ra trạng thái lỗi HTTP chỉ từ việc một exception nội bộ từng xuất hiện: một request có thể trả về thành công sau fallback. Server instrumentation thường biết response status cuối cùng và có thể áp dụng quy tắc HTTP phù hợp.

## 6. Thiết kế retry thành các attempt có giới hạn

Retry nên có số lần thử tối đa, khoảng chờ và điều kiện retry rõ ràng. Trace cần cho biết lần thử nào đã xảy ra, nguyên nhân retry và kết quả cuối cùng.

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public Result callWithRetry(Request request) {
    Span operation = tracer.spanBuilder("partner.call")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

    try (Scope scope = operation.makeCurrent()) {
        for (int attemptNumber = 1; attemptNumber <= 3; attemptNumber++) {
            try {
                return callPartnerAttempt(request, attemptNumber);
            } catch (RetryablePartnerException exception) {
                operation.addEvent("partner.attempt.failed",
                        Attributes.of(
                                AttributeKey.longKey("retry.attempt"),
                                (long) attemptNumber));

                if (attemptNumber == 3) {
                    operation.setStatus(StatusCode.ERROR);
                    operation.addEvent("partner.retry.exhausted",
                            Attributes.of(
                                    AttributeKey.stringKey("error.type"),
                                    exception.getClass().getName()));
                    throw exception;
                }

                backoffBeforeRetry(attemptNumber);
            }
        }

        throw new IllegalStateException("Retry loop ended unexpectedly");
    } finally {
        operation.end();
    }
}
```

`callPartnerAttempt()` nên tạo span con cho từng lần gọi nếu mỗi attempt cần được điều tra riêng. Span cha `partner.call` mô tả toàn bộ chuỗi retry. Tránh chỉ ghi một span bao quanh ba lần gọi nếu cần xác định attempt nào timeout hoặc trả lỗi.

Số lần thử là một giá trị nhỏ, có giới hạn nên có thể dùng làm attribute nếu cần. Không đưa request ID hoặc exception message làm nhãn metric. Với số lần retry lớn hoặc không giới hạn, trace có thể phình to và che khuất nguyên nhân chính; cần giới hạn retry và cân nhắc chỉ ghi các attempt có ý nghĩa vận hành.

## 7. Ghi nhận fallback và kết quả degraded

Fallback không phải lúc nào cũng trả về kết quả tương đương hoàn toàn với đường chính. Ví dụ, ứng dụng có thể trả dữ liệu cache cũ khi database tạm thời không truy cập được. Request có thể hoàn tất theo chính sách, nhưng kết quả bị degraded.

Trong trường hợp đó, hãy ghi rõ:

- Fallback có được kích hoạt không.
- Loại fallback được dùng, với tập giá trị giới hạn.
- Kết quả cuối cùng là `success`, `degraded` hoặc `failure` theo quy ước nội bộ.
- Dữ liệu có stale hoặc thiếu trường quan trọng hay không, nếu thông tin đó an toàn và hữu ích.

Ví dụ:

```java
operation.setAttribute("app.fallback.used", true);
operation.setAttribute("app.fallback.strategy", "stale-cache");
operation.setAttribute("app.operation.outcome", "degraded");
operation.addEvent("response.served_from_stale_cache");
```

Nếu kết quả degraded vẫn là phản hồi được chấp nhận theo hợp đồng API, không nhất thiết đánh dấu span `ERROR`. Hãy dùng status để thể hiện thao tác thất bại theo ngữ nghĩa span, còn attributes/events để thể hiện chất lượng hoặc đường xử lý đã chọn. Nếu degraded đồng nghĩa với vi phạm yêu cầu nghiệp vụ hoặc request không hoàn thành, hãy đánh dấu lỗi ở span đại diện cho kết quả đó.

## 8. Đặt tên span và attributes cho retry/fallback

Một quy ước nhất quán giúp truy vấn và so sánh các lần phục hồi:

| Thông tin | Ví dụ | Cách dùng |
|---|---|---|
| Span name | `inventory.reserve` | Giữ ổn định giữa primary và backup |
| Provider | `app.inventory.provider=primary` | Phân biệt đích gọi bằng tập giá trị nhỏ |
| Attempt | `retry.attempt=2` | Số lần thử có giới hạn |
| Fallback used | `app.inventory.fallback.used=true` | Cho biết đã chuyển đường xử lý |
| Outcome | `app.operation.outcome=success` | Kết quả cuối cùng của thao tác |
| Error type | `error.type=TimeoutException` | Phân loại lỗi bằng tên loại ổn định |
| Event | `inventory.fallback.succeeded` | Ghi mốc phục hồi quan trọng |

Ưu tiên semantic conventions của OpenTelemetry cho thuộc tính kỹ thuật như HTTP, RPC, database và error. Với thuộc tính riêng, dùng namespace ứng dụng như `app.inventory.*`. Không tạo tên span chứa provider hoặc số attempt nếu có thể dùng attributes để nhóm dữ liệu; tên span có cardinality cao làm việc tổng hợp khó hơn.

## 9. Không ghi exception trùng lặp hoặc làm lộ dữ liệu

Một exception có thể đi qua nhiều lớp `catch`. Nếu mỗi lớp đều ghi cùng exception lên span cha, trace sẽ chứa nhiều event giống nhau và làm khó xác định điểm phát sinh.

Hãy chọn span chịu trách nhiệm cho lần thất bại thực tế:

- Span attempt ghi exception của lời gọi phụ thuộc.
- Span nghiệp vụ đánh dấu `ERROR` và ghi event/mã lỗi tổng kết nếu toàn bộ thao tác thất bại. Chỉ gọi `recordException()` ở span này khi exception chưa được ghi ở span attempt nào và span nghiệp vụ là nơi chịu trách nhiệm ghi nhận nó.
- Span đầu cuối chỉ ghi lỗi nếu request thực sự thất bại theo ngữ nghĩa của nó; server instrumentation có thể tự ghi response status và exception.
- Các lớp chỉ chuyển tiếp exception không cần lặp lại `recordException()` nếu không bổ sung ngữ cảnh mới.

Không ghi nguyên văn exception message nếu nó có thể chứa SQL, URL đầy đủ, header, token, dữ liệu cá nhân hoặc nội dung request. Dùng loại exception, mã lỗi đã chuẩn hóa và thuộc tính có cardinality thấp. Kiểm tra cả exception event lẫn log vì cùng dữ liệu có thể được xuất ở hai tín hiệu.

## 10. Đọc một trace có fallback

Giả sử trace của `POST /orders` cho thấy:

| Span | Thời lượng | Status | Ý nghĩa |
|---|---:|---|---|
| `HTTP POST /orders` | 850 ms | Theo response HTTP | Toàn bộ request |
| `order.submit` | 820 ms | `UNSET` | Thao tác hoàn tất |
| `inventory.reserve` provider=`primary` | 300 ms | `ERROR` | Lần gọi chính timeout |
| `inventory.reserve` provider=`backup` | 410 ms | `UNSET` | Lần gọi dự phòng thành công |

Khi đọc trace, không nên kết luận request thất bại chỉ vì có một span con `ERROR`. Hãy kiểm tra span nghiệp vụ, span attempt tiếp theo, event fallback và response HTTP. Nếu `order.submit` kết thúc thành công và server trả response thành công, đây là một request đã được phục hồi nhưng có vấn đề ở phụ thuộc chính.

Nếu cả hai attempt đều `ERROR`, span `order.submit` cũng phải thể hiện thất bại. Nếu server trả response lỗi, server span sẽ phản ánh kết quả HTTP theo quy ước tương ứng. Khi đó trace cung cấp đủ thông tin để phân biệt lỗi phụ thuộc ban đầu, nỗ lực phục hồi và nguyên nhân cuối cùng.

## 11. Metric bổ sung cho tỷ lệ phục hồi

Trace giúp điều tra từng request; metric giúp biết fallback có đang xảy ra thường xuyên hay không. Có thể ghi các metric tổng hợp như:

- `app.inventory.fallback.count`: số lần dùng fallback.
- `app.inventory.attempt.duration`: thời gian của một lần gọi phụ thuộc.
- `app.inventory.operation.duration`: thời gian toàn bộ thao tác sau retry/fallback.
- `app.inventory.operation.failures`: số thao tác thất bại cuối cùng.

Các metric cần có dimensions cardinality thấp như provider, outcome hoặc environment. Không dùng order ID, trace ID hoặc exception message làm metric attributes. Đảm bảo metric đếm thao tác cuối cùng tách biệt với số attempt; nếu gộp hai loại này, tỷ lệ lỗi và throughput có thể bị hiểu sai.

Nếu backend hỗ trợ exemplars, metric fallback hoặc duration có thể liên kết tới trace mẫu. Khi tỷ lệ fallback tăng, người vận hành có thể mở trace đại diện để xem primary timeout, backup latency và kết quả cuối cùng.

## 12. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Đánh dấu span nghiệp vụ `ERROR` ngay khi primary lỗi | Trace trông như request thất bại dù fallback thành công | Đánh dấu lỗi trên attempt; đánh giá status span cha theo kết quả cuối |
| Chỉ ghi span ngoài cùng | Không biết phụ thuộc nào lỗi hoặc bao nhiêu lần retry | Tạo child span cho từng attempt có ý nghĩa |
| Nuốt exception mà không ghi gì | Mất bằng chứng về lỗi đã được phục hồi | Ghi exception/status trên span attempt và event fallback trên span cha |
| Ghi cùng exception ở mọi lớp | Trace có nhiều event trùng | Chọn span chịu trách nhiệm cho từng thất bại |
| Tên span chứa ID hoặc exception message | Cardinality cao và khó nhóm | Dùng tên ổn định, attributes có tập giá trị giới hạn |
| Retry vô hạn | Trace phình to, request kéo dài và tài nguyên cạn | Giới hạn số lần thử, timeout và backoff |
| Coi mọi exception là lỗi nghiệp vụ | Từ chối hợp lệ hoặc fallback được chấp nhận bị đánh dấu sai | Đánh giá theo kết quả của đơn vị công việc |
| Ghi toàn bộ exception message | Có thể làm lộ dữ liệu nhạy cảm | Chỉ ghi loại lỗi/mã lỗi đã chuẩn hóa và lọc dữ liệu |

## 13. Quy trình kiểm tra trước khi phát hành

1. Chọn một luồng nghiệp vụ có retry hoặc fallback, ví dụ giữ hàng ở kho chính rồi chuyển kho dự phòng.
2. Xác định span nghiệp vụ bao quanh và span attempt cho từng lần gọi.
3. Tạo tình huống primary thất bại, backup thành công; kiểm tra attempt primary có `ERROR`, fallback event xuất hiện và span nghiệp vụ không bị đánh dấu lỗi cuối cùng.
4. Tạo tình huống mọi attempt thất bại; kiểm tra span nghiệp vụ có status `ERROR` và event/mã lỗi tổng kết, trong khi exception chi tiết được ghi tại span attempt.
5. Kiểm tra response HTTP hoặc message outcome phản ánh kết quả thực tế của request.
6. Kiểm tra span name ổn định, attributes không chứa dữ liệu nhạy cảm và cardinality được kiểm soát.
7. Đối chiếu metric số lần fallback, số attempt và số thao tác thất bại cuối cùng.
8. Xác nhận Java Agent không tạo span trùng với span attempt thủ công.

Với `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, cách thiết kế này giúp trace phản ánh cả sự cố lẫn khả năng phục hồi. Span attempt lưu dấu từng lần phụ thuộc thất bại; span nghiệp vụ thể hiện thao tác cuối cùng có hoàn thành hay không; server span hoặc span đầu cuối phản ánh kết quả request. Khi tách đúng các cấp độ, người vận hành có thể nhận ra một request đã thành công nhờ fallback nhưng vẫn phát hiện được phụ thuộc đang suy giảm.
