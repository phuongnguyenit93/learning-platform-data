# Tránh span quá chi tiết, span trùng và span không kết thúc

Instrumentation tốt giúp trace giải thích được một request đi qua những bước nào và bước nào gây ra độ trễ. Tuy nhiên, thêm càng nhiều span không đồng nghĩa với quan sát càng tốt. Nếu tạo span cho mọi hàm nhỏ, lặp lại span mà Java agent đã tạo hoặc quên kết thúc span khi xử lý bất đồng bộ, trace sẽ khó đọc và dữ liệu có thể gây hiểu nhầm.

Với ứng dụng Java/Spring Boot, cần kiểm soát ba vấn đề cùng lúc: **mức độ chi tiết**, **quyền sở hữu instrumentation** và **vòng đời span**. Một span nên đại diện cho thao tác có ý nghĩa, chỉ được tạo một lần cho ranh giới đó và phải kết thúc khi công việc thực sự hoàn tất hoặc thất bại.

## Span quá chi tiết làm trace khó đọc

Một span có thời lượng, tên, kind, attributes và trạng thái. Nó phù hợp với một đơn vị công việc cần đo riêng, chẳng hạn nhận HTTP request, gọi dịch vụ kho, truy vấn cơ sở dữ liệu hoặc thực hiện bước nghiệp vụ quan trọng.

Nếu tạo span cho từng hàm nội bộ nhỏ như getter, setter, chuyển đổi DTO hoặc từng vòng lặp, trace có thể phình thành hàng trăm hoặc hàng nghìn span mà không cung cấp thêm thông tin hữu ích. Khi đó:

- Các thao tác quan trọng bị chìm giữa nhiều span nhỏ.
- Payload traces tăng, kéo theo băng thông, bộ nhớ và chi phí lưu trữ.
- Việc tìm span gây chậm hoặc lỗi khó hơn.
- Sampling có thể loại bỏ một phần dữ liệu chi tiết mà nhóm thực sự cần.

Ví dụ, một endpoint tính giá đơn hàng gọi 30 hàm helper. Tạo span cho cả 30 hàm thường không hữu ích nếu chúng đều là thao tác rất ngắn và không có ranh giới I/O hoặc nghiệp vụ độc lập. Một span `order.calculate-price` bao quanh bước tính giá có thể cung cấp tín hiệu rõ hơn.

```text
Quá chi tiết:
POST /orders
  └── order.create
      ├── dto.getCustomer
      ├── dto.getItems
      ├── list.iterator
      ├── item.getPrice
      ├── item.getQuantity
      ├── money.multiply
      ├── money.add
      └── ... nhiều span helper khác

Tập trung vào thao tác có ý nghĩa:
POST /orders
  └── order.create
      ├── order.validate
      ├── order.calculate-price
      ├── inventory.reserve
      │   └── HTTP CLIENT inventory-service
      └── order.persist
          └── JDBC/DB CLIENT span
```

## Chọn độ chi tiết phù hợp

Trước khi tạo span, hãy tự hỏi: nếu span này xuất hiện trong trace, người vận hành sẽ dùng nó để trả lời câu hỏi nào? Nếu không thể nêu rõ câu hỏi, có thể ranh giới đó chưa cần một span riêng.

Một thao tác thường đáng có span khi nó:

- Có thời lượng đủ quan trọng để cần đo riêng.
- Gọi một hệ thống phụ thuộc hoặc thực hiện I/O.
- Có thể thất bại độc lập và cần khoanh vùng lỗi.
- Đại diện cho một bước nghiệp vụ mà nhóm cần theo dõi.
- Chạy bất đồng bộ hoặc qua ranh giới thread/tiến trình.

Với các mốc tức thời như cache hit, retry bắt đầu hoặc validation hoàn tất, dùng span event nếu cần đặt mốc trong span hiện tại. Với số lượng hoặc phân bố qua nhiều request, dùng metrics. Với thông tin sự kiện chi tiết cần tìm kiếm độc lập, dùng logs có trace context.

| Nhu cầu | Cách ghi phù hợp |
| --- | --- |
| Đo thời lượng một lời gọi HTTP hoặc database | Span, thường do instrumentation thư viện tạo |
| Đo một bước nghiệp vụ kéo dài | Span thủ công |
| Đánh dấu cache hit hoặc bước kiểm tra hoàn tất | Event trong span hiện tại |
| Đếm tổng số đơn hàng hoặc đo phân bố độ trễ | Metric |
| Lưu thông báo chi tiết về trạng thái hoặc dữ liệu lỗi | Log có trace context |

Không đưa mã đơn hàng, user ID hoặc giá trị động vào tên span. Tên ổn định như `order.create` hoặc `inventory.reserve` giúp gom nhóm các lần chạy và so sánh độ trễ. Giá trị biến đổi chỉ nên được ghi vào attributes khi có ích, được phép và không gây cardinality hoặc rủi ro dữ liệu quá mức.

## Tránh span trùng giữa Java agent và instrumentation thủ công

OpenTelemetry Java agent có thể tự động instrument nhiều framework và thư viện trong Java/Spring Boot, ví dụ HTTP server, HTTP client, JDBC và một số messaging client. Nếu nhóm phát triển tạo thêm span thủ công quanh đúng cùng một lời gọi, trace có thể xuất hiện hai span mô tả một thao tác.

Ví dụ, agent đã tạo `CLIENT` span cho lời gọi HTTP tới `inventory-service`. Nếu mã ứng dụng cũng tạo span `inventory.http-call` chỉ để bao quanh chính lời gọi đó, trace có thể có hai span gần như trùng thời gian và nội dung:

```text
order.create
  ├── inventory.http-call       (manual)
  │   └── HTTP GET /inventory   (Java agent)
```

Trong một số trường hợp span cha thủ công vẫn có giá trị nếu nó đại diện cho bước nghiệp vụ `inventory.reserve`, còn span agent đại diện cho HTTP request. Vấn đề xuất hiện khi cả hai cùng mô tả đúng một ranh giới kỹ thuật mà không bổ sung ngữ nghĩa mới.

Hãy phân chia trách nhiệm:

- Để agent instrument ranh giới framework và lời gọi thư viện được hỗ trợ.
- Dùng span thủ công cho bước nghiệp vụ mà agent không thể hiểu, ví dụ `order.validate` hoặc `inventory.reserve`.
- Kiểm tra trace hiện có trước khi thêm instrumentation.
- Nếu một thư viện có cả agent instrumentation và annotation/API thủ công, chọn một cơ chế cho cùng ranh giới hoặc cấu hình loại trừ instrumentation tự động theo cách được hỗ trợ.

Đừng tạo một SDK hoặc exporter thứ hai chỉ để sửa span trùng. Trước tiên xác định nguồn tạo span, thư viện nào đã instrument và cấu hình nào đang được nạp.

## Không tạo span ở mọi tầng của ứng dụng

Một lỗi thiết kế thường gặp là mỗi controller, service, repository và helper đều tạo span cho cùng một thao tác. Điều này làm cây span phản ánh cấu trúc class thay vì luồng công việc.

Ví dụ, nếu `OrderController.create()`, `OrderService.create()`, `OrderRepository.save()` và `OrderMapper.toEntity()` đều tạo span, cần đánh giá mỗi span có trả lời câu hỏi riêng không. Có thể giữ span server do agent tạo, một span nghiệp vụ `order.create`, và span database do JDBC instrumentation tạo. Span mapper thường không cần thiết trừ khi chuyển đổi dữ liệu là nút thắt đã được xác định.

Thiết kế instrumentation theo trách nhiệm thay vì theo số lượng lớp. Một lớp có thể chứa nhiều thao tác nghiệp vụ, và một thao tác có thể đi qua nhiều lớp. Ranh giới span nên theo thao tác, dependency và đơn vị công việc có ý nghĩa.

## Luôn kết thúc span đúng vòng đời

Span phải được kết thúc khi thao tác mà nó đại diện hoàn tất, thất bại hoặc bị hủy. Nếu không gọi `end()`, span có thể không được export, hoặc chỉ xuất hiện sau khi tiến trình kết thúc với trạng thái thiếu nhất quán. Một span mở quá lâu cũng làm người xem hiểu sai thời lượng và trạng thái request.

Với xử lý đồng bộ, đặt `span.end()` trong `finally` để đảm bảo mọi nhánh đều kết thúc span:

```java
Span span = tracer.spanBuilder("order.calculate-price")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

try (Scope scope = span.makeCurrent()) {
    return calculatePrice(order);
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
```

`try-with-resources` đóng `Scope` để khôi phục context trước đó; `finally` kết thúc span kể cả khi có exception. Không chỉ gọi `end()` ở nhánh thành công vì lỗi hoặc return sớm sẽ làm span bị bỏ mở.

Một span nên có một nơi chịu trách nhiệm kết thúc. Tránh gọi `end()` ở cả service và caller nếu hai lớp cùng sở hữu vòng đời của cùng span. Cũng không nên kết thúc span ngay sau khi khởi tạo tác vụ bất đồng bộ nếu công việc thực tế vẫn đang chạy.

## Giữ Scope ngắn và không để context rò rỉ

`span.makeCurrent()` đặt span vào context hiện hành trong phạm vi `Scope`. Khi scope đóng, context cũ được khôi phục. Nếu gọi `makeCurrent()` mà không đóng scope, các thao tác sau đó trên cùng thread có thể vô tình trở thành span con của span không còn phù hợp.

Luôn giới hạn scope bằng `try-with-resources`:

```java
try (Scope scope = span.makeCurrent()) {
    performOperation();
}
```

Không giữ scope mở qua một khoảng chờ dài hoặc qua ranh giới thread. Với executor và callback, capture context rồi khôi phục context trong callback hoặc task thực thi. Context propagation và vòng đời span có liên quan nhưng là hai trách nhiệm riêng: truyền context để giữ quan hệ cha-con; kết thúc span khi công việc hoàn tất.

## Xử lý CompletableFuture và tác vụ bất đồng bộ

Một lỗi phổ biến là tạo span quanh lời gọi trả về `CompletableFuture`, sau đó kết thúc span ngay khi phương thức trả về future. Khi đó span chỉ đo thời gian tạo tác vụ, không đo thời gian công việc bất đồng bộ thực sự.

Ví dụ dưới đây giữ span đến khi future hoàn tất và khôi phục context trong callback:

```java
public CompletableFuture<InventoryResult> reserveAsync(String sku) {
    Context parentContext = Context.current();
    Span span = tracer.spanBuilder("inventory.reserve")
            .setSpanKind(SpanKind.INTERNAL)
            .setParent(parentContext)
            .startSpan();
    Context spanContext = parentContext.with(span);

    CompletableFuture<InventoryResult> future;
    try (Scope scope = spanContext.makeCurrent()) {
        future = inventoryClient.reserveAsync(sku);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        span.end();
        throw exception;
    }

    return future.whenComplete((result, error) -> {
        try (Scope scope = spanContext.makeCurrent()) {
            if (error != null) {
                span.recordException(error);
                span.setStatus(StatusCode.ERROR);
            }
        } finally {
            span.end();
        }
    });
}
```

Trong ví dụ, span được tạo dưới context hiện tại, sau đó context chứa span được capture cho callback. `Scope` chỉ mở trong lúc khởi tạo lời gọi async và trong callback; nó không được giữ xuyên suốt thời gian chờ future. Span chỉ kết thúc khi future hoàn tất. Nếu việc tạo future ném exception đồng bộ, nhánh `catch` ghi nhận lỗi và kết thúc span.

Khi dùng thư viện async có instrumentation tự động, kiểm tra xem thư viện đã tạo span và truyền context chưa. Không bọc thêm span chỉ vì API trả về future nếu span do agent đã mô tả đúng lời gọi. Với tác vụ nền sống lâu hơn request, hãy xác định rõ span đại diện cho bước khởi tạo hay toàn bộ tác vụ nền; không giữ span request mở vô hạn chỉ để theo dõi công việc sau response.

## Đảm bảo span kết thúc khi lỗi, hủy hoặc timeout

Không chỉ exception mới kết thúc vòng đời. Một tác vụ có thể bị hủy, timeout hoặc bị từ chối trước khi bắt đầu. Cần xác định nơi sở hữu span và đảm bảo tất cả đường kết thúc đều đi qua cùng cơ chế cleanup.

| Tình huống | Cách xử lý |
| --- | --- |
| Thành công | Ghi thuộc tính/kết quả cần thiết rồi gọi `end()`. |
| Exception | Ghi exception, đặt status phù hợp và gọi `end()`. |
| Timeout | Ghi nhận timeout tại span phản ánh thao tác thất bại; kết thúc span khi thao tác thực sự dừng hoặc khi contract của API xác định timeout là điểm kết thúc. |
| Cancellation | Kết thúc span khi cancellation được xử lý và công việc không còn chạy; tránh để callback cleanup bị bỏ qua. |
| Tác vụ không được submit | Nếu span đã được tạo trước khi submit, kết thúc span trong nhánh bị từ chối. |
| Ứng dụng shutdown | Để provider flush/shutdown theo vòng đời; không dùng shutdown làm cách thay thế cho `end()` ở từng span. |

Với stream hoặc subscription kéo dài, span có thể sống theo vòng đời stream, nhưng cần chính sách rõ ràng cho cancel, error và complete. Nếu một luồng có thể tồn tại hàng giờ, cân nhắc span cho từng đơn vị xử lý hoặc event/metric thay vì giữ một span request rất dài.

## Sampling không thay thế việc kết thúc span

Span có thể không được recording do sampling. Dù vậy, mã instrumentation vẫn cần tuân thủ vòng đời: đóng scope và gọi `end()` đúng lúc. Không nên bỏ qua cleanup chỉ vì `span.isRecording()` trả về false. Sampling quyết định dữ liệu nào được giữ để xuất; nó không thay đổi trách nhiệm quản lý tài nguyên và context của mã ứng dụng.

Khi trace bị sampling loại bỏ, span và attributes có thể không xuất hiện ở backend. Nếu nhóm đang kiểm tra span trùng hoặc span không kết thúc, dùng cấu hình sampling phù hợp trong môi trường thử nghiệm để có thể quan sát đầy đủ hơn. Không tăng sampling production một cách tùy tiện chỉ để tìm một lỗi instrumentation.

## Cách rà soát span quá chi tiết, trùng hoặc bị bỏ mở

Hãy kiểm tra một trace đầu cuối với request đại diện:

1. **Đếm và phân nhóm span:** xác định span server, client, database, messaging và span nghiệp vụ.
2. **Tìm span nhỏ không có ý nghĩa:** span chỉ bao quanh getter, mapper hoặc helper rất ngắn có thể được bỏ hoặc gộp vào thao tác cha.
3. **Tìm span trùng:** so sánh tên, thời gian, kind và parent để nhận ra một lời gọi bị agent và mã thủ công instrument hai lần.
4. **Kiểm tra thời lượng:** span có thời lượng bất thường dài có thể bị thiếu `end()`, hoặc đang bao trùm công việc async lâu hơn dự kiến.
5. **Kiểm tra cây cha-con:** span con có parent đúng không; context có bị rò rỉ hoặc mất khi đổi thread không?
6. **Kiểm tra mọi nhánh kết thúc:** thành công, exception, timeout, cancellation và lỗi submit đều phải đóng span.
7. **Đánh giá giá trị chẩn đoán:** mỗi span còn lại có giúp trả lời câu hỏi về độ trễ, lỗi hoặc dependency không?

Có thể bổ sung kiểm thử cho instrumentation thủ công bằng SDK test exporter hoặc in-memory exporter phù hợp với phiên bản thư viện. Kiểm thử nên xác nhận số span được tạo, quan hệ parent-child, attributes quan trọng và việc span kết thúc khi exception xảy ra. Với async, kiểm tra span chỉ kết thúc sau khi future hoàn tất và context trong callback đúng như mong đợi.

## Checklist thiết kế cho Java/Spring Boot

- Dùng Java agent cho instrumentation framework/thư viện được hỗ trợ và kiểm tra trace trước khi thêm span thủ công.
- Tạo span thủ công cho ranh giới nghiệp vụ có thời lượng hoặc kết quả cần phân tích độc lập.
- Dùng event cho mốc tức thời, metrics cho số liệu tổng hợp và logs cho chi tiết sự kiện.
- Đặt tên span ổn định, không chứa ID hoặc dữ liệu động.
- Chọn `SpanKind` đúng vai trò server, client, internal, producer hoặc consumer.
- Giữ attributes có chọn lọc, tuân theo Semantic Conventions và chính sách dữ liệu.
- Dùng `try-with-resources` để đóng `Scope` và `finally` để kết thúc span đồng bộ.
- Với async, capture/restore context và kết thúc span khi công việc thực sự hoàn tất.
- Đảm bảo exception, timeout, cancellation và submit failure đều có đường cleanup.
- Theo dõi số span, dropped telemetry, chi phí CPU/bộ nhớ và độ trễ export sau khi triển khai.

Trace hữu ích khi mỗi span đại diện cho một thao tác có ý nghĩa, không lặp với instrumentation khác và có vòng đời khớp với công việc thực tế. Với Java/Spring Boot, hãy để agent bao phủ các ranh giới kỹ thuật được hỗ trợ, bổ sung span nghiệp vụ vừa đủ và quản lý `Scope`/`end()` rõ ràng ở mọi nhánh đồng bộ lẫn bất đồng bộ. Điều đó giữ trace dễ đọc, giảm chi phí và tránh những span có thời lượng hoặc quan hệ không phản ánh đúng hoạt động của ứng dụng.
