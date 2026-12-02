# Dự phòng giữa các mô hình và điều kiện cho phép chuyển đổi

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích mục đích của cơ chế dự phòng (failover) khi ứng dụng sử dụng nhiều chat model.
- Phân biệt failover giữa các model/provider với retry trên cùng một provider.
- Đăng ký nhiều `ChatModel` và tạo `ChatClient` tương ứng trong Spring Boot.
- Xây dựng chính sách xác định lỗi nào được phép chuyển sang model dự phòng.
- Kết hợp timeout, circuit breaker, retry có giới hạn và ngân sách tổng cho một request.
- Bảo đảm model dự phòng đáp ứng yêu cầu về năng lực, dữ liệu, định dạng và quyền riêng tư.
- Xử lý đúng failover đối với structured output, tool calling và streaming.
- Ghi nhận model thực tế, nguyên nhân chuyển đổi, chi phí và chất lượng để vận hành hệ thống.

## Vì sao cần dự phòng giữa các model?

Một ứng dụng Spring AI có thể phụ thuộc vào một model hoặc provider chính để trả lời câu hỏi, phân loại yêu cầu hay trích xuất dữ liệu. Provider đó có thể tạm thời không khả dụng, quá tải, trả lỗi rate limit hoặc vượt thời gian chờ. Nếu mọi request đều phụ thuộc vào một endpoint, sự cố tại endpoint đó có thể làm gián đoạn toàn bộ tính năng AI.

Failover cho phép ứng dụng chuyển một request sang model hoặc provider khác khi điều kiện đã định trước được thỏa mãn. Mục tiêu là duy trì dịch vụ trong giới hạn chất lượng, chi phí, bảo mật và thời gian phản hồi mà sản phẩm chấp nhận.

Failover không có nghĩa cứ gặp bất kỳ lỗi nào cũng gửi prompt sang một model khác. Một lỗi có thể đến từ dữ liệu đầu vào, quyền truy cập, cấu hình sai hoặc vi phạm chính sách. Những lỗi này thường không được giải quyết bằng cách đổi model. Chuyển đổi thiếu điều kiện còn có thể gửi dữ liệu sang một nhà cung cấp không được phép hoặc tạo ra hành vi nghiệp vụ khác.

## Phân biệt retry, failover và routing

Ba cơ chế thường được dùng cùng nhau nhưng có mục đích khác nhau:

| Cơ chế | Hành động | Khi nào dùng |
|---|---|---|
| Retry | Gửi lại request đến cùng model/provider. | Lỗi tạm thời có khả năng tự hết, ví dụ một số lỗi mạng hoặc rate limit sau thời gian chờ. |
| Failover | Chuyển request sang model/provider dự phòng. | Model chính không khả dụng hoặc không thể đáp ứng trong ngân sách thời gian, và model thay thế được phép dùng. |
| Routing | Chọn model phù hợp ngay từ đầu theo tác vụ hoặc yêu cầu. | Tác vụ khác nhau cần năng lực, chi phí, độ trễ hoặc modality khác nhau. |

Ví dụ: tác vụ phân loại đơn giản có thể được route đến model nhỏ và nhanh; tác vụ phân tích dài được route đến model có năng lực cao hơn. Nếu model nhỏ bị quá tải, hệ thống có thể retry một lần rồi failover sang model tương đương đã được phê duyệt.

Không nên dùng failover để che giấu một lỗi cấu hình cố định. Nếu API key sai, model ID không tồn tại hoặc endpoint cấu hình nhầm, chuyển sang provider khác có thể khiến lỗi khó phát hiện hơn và tạo chi phí ngoài dự kiến.

## Kiến trúc failover ở cấp ứng dụng

Spring AI cung cấp abstraction `ChatModel` và `ChatClient` để gọi model. Cơ chế quyết định khi nào đổi provider thường thuộc lớp điều phối của ứng dụng hoặc thư viện resilience được tích hợp. Không nên giả định mọi `ChatClient` tự động có một fallback provider chỉ vì có nhiều starter trên classpath.

Một kiến trúc thường gặp:

```mermaid
flowchart TD
    A[Request nghiệp vụ] --> B[Model routing / Failover policy]
    B --> C{Primary circuit mở?}
    C -- Không --> D[Primary ChatClient]
    C -- Có --> H[Fallback eligibility]
    D --> E{Kết quả?}
    E -- Thành công --> Z[Trả kết quả]
    E -- Lỗi tạm thời --> F{Được phép retry?}
    F -- Có --> D
    F -- Không --> H
    H --> I{Được phép failover?}
    I -- Không --> X[Trả lỗi phù hợp]
    I -- Có --> J[Fallback ChatClient]
    J --> K{Kết quả?}
    K -- Thành công --> Z
    K -- Thất bại --> X
```

Lớp điều phối chịu trách nhiệm:

- Chọn model chính theo tác vụ.
- Chuẩn hóa exception từ provider thành nhóm lỗi nội bộ.
- Kiểm tra chính sách cho phép gửi dữ liệu sang model dự phòng.
- Giới hạn số lần retry, số provider được thử và tổng thời gian.
- Ghi nhận model/provider thực tế cùng nguyên nhân chuyển đổi.
- Trả lỗi rõ ràng nếu không có model phù hợp còn khả dụng.

## Đăng ký nhiều ChatModel trong Spring Boot

Mỗi provider cần dependency starter và cấu hình riêng theo phiên bản Spring AI đang dùng. Khi ứng dụng có nhiều `ChatModel`, nên đặt tên bean và dùng `@Qualifier` để chọn đúng model.

Ví dụ cấu hình hai model đã được auto-configure hoặc đăng ký bởi ứng dụng:

```java
@Configuration
public class AiClientConfiguration {

    @Bean("primaryChatClient")
    ChatClient primaryChatClient(
        @Qualifier("primaryChatModel") ChatModel primaryModel
    ) {
        return ChatClient.builder(primaryModel).build();
    }

    @Bean("fallbackChatClient")
    ChatClient fallbackChatClient(
        @Qualifier("fallbackChatModel") ChatModel fallbackModel
    ) {
        return ChatClient.builder(fallbackModel).build();
    }
}
```

`primaryChatModel` và `fallbackChatModel` là tên bean minh họa. Chúng phải được tạo từ cấu hình provider thực tế hoặc cấu hình Java riêng. Nếu starter chỉ tạo một bean `ChatModel` mặc định, cần cấu hình thêm bean cho provider/model thứ hai theo hướng dẫn của adapter. Không đặt hai bean cùng kiểu mà không có `@Qualifier` hoặc quy tắc chọn mặc định rõ ràng.

Có thể inject hai client vào một service điều phối:

```java
@Service
public class ModelFailoverService {

    private final ChatClient primaryClient;
    private final ChatClient fallbackClient;

    public ModelFailoverService(
        @Qualifier("primaryChatClient") ChatClient primaryClient,
        @Qualifier("fallbackChatClient") ChatClient fallbackClient
    ) {
        this.primaryClient = primaryClient;
        this.fallbackClient = fallbackClient;
    }
}
```

Ứng dụng có thể tạo nhiều client với system message, options và advisors riêng. Điều đó giúp cấu hình model dự phòng phù hợp với nhiệm vụ thay vì chỉ thay endpoint.

## Xác định điều kiện được phép failover

Trước khi chuyển model, cần phân loại nguyên nhân lỗi. Không nên chỉ dựa vào việc bắt mọi `RuntimeException` rồi gọi fallback.

### Lỗi thường có thể xem xét failover

- Provider chính không truy cập được hoặc kết nối bị ngắt.
- Request timeout do provider phản hồi quá chậm, trong khi còn đủ ngân sách tổng.
- Provider trả lỗi dịch vụ tạm thời, ví dụ một số phản hồi 5xx.
- Provider trả rate limit và thời gian `Retry-After` vượt ngân sách request, nếu model dự phòng có quota và được phép sử dụng.
- Circuit breaker của provider chính đang mở do lỗi liên tiếp.

Các tình huống trên vẫn cần kiểm tra chính sách, khả năng provider dự phòng và deadline tổng. Ví dụ, nếu request chỉ còn 100 ms trước deadline mà model dự phòng cần vài giây, failover không có ích.

### Lỗi thường không nên tự động failover

- Prompt hoặc dữ liệu đầu vào sai định dạng.
- Request vượt giới hạn do ứng dụng gửi quá nhiều token hoặc payload không hợp lệ.
- Người dùng không có quyền thực hiện tác vụ.
- Nội dung bị từ chối theo chính sách an toàn.
- API key hoặc cấu hình xác thực bị sai cố định.
- Model dự phòng không hỗ trợ modality, tool hoặc response format bắt buộc.
- Structured output không hợp lệ do prompt/schema hoặc logic nghiệp vụ chưa đúng.
- Model trả lời không đạt tiêu chí chất lượng nhưng không có một đánh giá tự động đáng tin cậy để quyết định đổi model.

Một số lỗi 4xx có thể phản ánh rate limit hoặc quota; một số lỗi 5xx có thể là sự cố tạm thời. Mã HTTP đơn lẻ không phải lúc nào cũng đủ. Cần dùng mã lỗi, header, loại exception và ngữ cảnh request để phân loại.

## Chuẩn hóa lỗi provider

Mỗi adapter có thể bọc lỗi HTTP hoặc lỗi mạng bằng kiểu exception khác nhau. Lớp điều phối nên chuyển chúng thành một mô hình lỗi nội bộ, ví dụ:

```java
public enum AiFailureKind {
    TRANSIENT_NETWORK,
    TIMEOUT,
    RATE_LIMITED,
    PROVIDER_UNAVAILABLE,
    AUTHENTICATION,
    INVALID_REQUEST,
    CAPABILITY_MISMATCH,
    CONTENT_POLICY,
    UNKNOWN
}
```

```java
public interface AiFailureClassifier {
    AiFailureKind classify(Throwable error);
}
```

`AiFailureClassifier` kiểm tra nguyên nhân gốc và metadata lỗi do adapter cung cấp. Việc ánh xạ cụ thể phải dựa trên exception của provider đang tích hợp. Tránh phân loại bằng cách tìm một chuỗi thông báo lỗi vì thông báo có thể thay đổi theo phiên bản hoặc ngôn ngữ.

Chính sách failover có thể bắt đầu từ một allowlist:

```java
public boolean mayFailover(Throwable error) {
    return switch (failureClassifier.classify(error)) {
        case TRANSIENT_NETWORK,
             TIMEOUT,
             RATE_LIMITED,
             PROVIDER_UNAVAILABLE -> true;
        case AUTHENTICATION,
             INVALID_REQUEST,
             CAPABILITY_MISMATCH,
             CONTENT_POLICY,
             UNKNOWN -> false;
    };
}
```

Đây là chính sách mẫu. Hệ thống thực tế có thể xử lý `UNKNOWN` bằng một quy tắc khác, nhưng không nên mặc định mọi lỗi chưa phân loại đều được chuyển provider.

## Ví dụ điều phối failover đồng bộ

Với tác vụ trả một kết quả hoàn chỉnh, có thể thực hiện failover trong service trước khi trả response cho người dùng:

```java
public String complete(String question) {
    try {
        return primaryClient.prompt()
            .user(question)
            .call()
            .content();
    } catch (RuntimeException primaryError) {
        if (!failurePolicy.mayFailover(primaryError)) {
            throw primaryError;
        }

        return fallbackClient.prompt()
            .user(question)
            .call()
            .content();
    }
}
```

Ví dụ này minh họa điểm quyết định. Trong production, cần thêm timeout, circuit breaker, retry có giới hạn, log/metric, tổng deadline và xử lý lỗi của fallback. Không để exception từ fallback ghi đè hoàn toàn nguyên nhân lỗi ban đầu; nên lưu cả hai làm thông tin chẩn đoán.

Một response nội bộ có thể ghi nhận nguồn kết quả:

```java
public record AiCompletion(
    String content,
    String provider,
    String model,
    boolean fallbackUsed
) {}
```

Nếu dùng `ChatResponse`, có thể đọc metadata model khi provider cung cấp:

```java
ChatResponse response = selectedClient.prompt()
    .user(question)
    .call()
    .chatResponse();

String content = response.getResult().getOutput().getText();
String actualModel = response.getMetadata().getModel();
```

Metadata model có thể vắng mặt hoặc khác cách biểu diễn giữa adapter. Nên lưu provider và route đã chọn từ cấu hình ứng dụng cùng với metadata thực tế nếu có.

## Kết hợp retry và circuit breaker

Retry và circuit breaker giải quyết hai tình huống khác nhau:

- Retry cho phép thử lại một số lỗi tạm thời trong giới hạn nhỏ.
- Circuit breaker ngăn ứng dụng tiếp tục gọi một provider đang thất bại liên tục.

Một circuit breaker thường có ba trạng thái:

| Trạng thái | Hành vi |
|---|---|
| Closed | Request được gửi đến provider; lỗi được ghi nhận trong cửa sổ thống kê. |
| Open | Request mới bị từ chối nhanh trong một khoảng thời gian. |
| Half-open | Cho phép một số request thử nghiệm để xác định provider đã phục hồi chưa. |

Có thể dùng Resilience4j hoặc cơ chế resilience tương đương để bảo vệ từng provider. Nên đặt circuit breaker riêng cho từng model/provider; nếu dùng chung một breaker cho toàn bộ model, sự cố ở một provider có thể làm chặn cả provider còn khỏe.

Thứ tự retry và failover phải được thiết kế rõ. Một chiến lược thường gặp là retry rất ít lần cho lỗi tạm thời trên provider chính, sau đó kiểm tra điều kiện failover và chuyển sang provider dự phòng. Không lồng nhiều lớp retry không giới hạn vì tổng số request có thể tăng theo cấp số nhân.

Ví dụ cấu trúc với Resilience4j CircuitBreaker:

```java
Supplier<String> primaryCall = CircuitBreaker.decorateSupplier(
    primaryCircuitBreaker,
    () -> invoke(primaryClient, question)
);

try {
    return primaryCall.get();
} catch (RuntimeException error) {
    if (!failurePolicy.mayFailover(error)) {
        throw error;
    }

    return fallbackCircuitBreaker.executeSupplier(
        () -> invoke(fallbackClient, question)
    );
}
```

Ví dụ giả định đã cấu hình hai circuit breaker và hàm `invoke(...)`. Cần đặt timeout cho từng lần gọi, giới hạn concurrency và kiểm tra deadline tổng. Circuit breaker không thay thế timeout; nếu request treo vô hạn, lỗi có thể không được ghi nhận kịp thời.

## Điều kiện năng lực của model dự phòng

Model dự phòng phải đáp ứng hợp đồng của tác vụ. Hai model đều là chat model không có nghĩa chúng có cùng khả năng.

Trước khi cho phép chuyển đổi, cần kiểm tra:

- Hỗ trợ ngôn ngữ và chất lượng cần thiết.
- Context window đủ cho prompt và lịch sử hội thoại.
- Hỗ trợ image/audio input nếu request có dữ liệu đa phương thức.
- Hỗ trợ structured output hoặc JSON schema theo yêu cầu.
- Hỗ trợ tool calling và các kiểu tool choice cần thiết.
- Hỗ trợ streaming nếu endpoint đang phát nội dung theo luồng.
- Tương thích với các tham số options được dùng.
- Đáp ứng giới hạn an toàn, độ trễ, chi phí và quota.

Không chuyển sang model chỉ hỗ trợ text khi request đang chứa ảnh hoặc audio. Không bỏ tool calling hoặc schema constraint một cách âm thầm để fallback chạy được. Nếu model dự phòng không đáp ứng một yêu cầu bắt buộc, trả lỗi có ý nghĩa hoặc route đến model khác có khả năng phù hợp.

## Chính sách dữ liệu và quyền riêng tư

Failover có thể làm dữ liệu được gửi sang một tổ chức hoặc khu vực xử lý khác. Vì vậy, danh sách provider dự phòng phải được phê duyệt theo cùng yêu cầu dữ liệu như provider chính.

Trước khi chuyển request, cần xác minh:

- Provider có được phép xử lý loại dữ liệu này hay không.
- Khu vực xử lý và lưu trữ có đáp ứng chính sách của tổ chức hay không.
- Dữ liệu có được lưu giữ, dùng để cải thiện model hoặc chia sẻ theo điều khoản nào.
- Có cần che hoặc loại bỏ thông tin cá nhân trước khi gửi hay không.
- API key, tenant và quyền truy cập được cấu hình riêng cho provider.
- Nội dung truy xuất từ RAG và lịch sử hội thoại có được phép chuyển sang provider dự phòng hay không.

Không tự động failover từ một endpoint nội bộ được phê duyệt sang một dịch vụ công khai chưa được phê duyệt. Nếu chính sách dữ liệu không cho phép, failover phải bị chặn ngay cả khi provider dự phòng đang khỏe.

## Structured output khi chuyển model

Hai model có thể tạo output khác nhau dù nhận cùng prompt. Với structured output, cần giữ nguyên hợp đồng schema và validate kết quả của cả model chính lẫn model dự phòng.

Quy trình an toàn:

1. Gửi request đến model được chọn.
2. Nhận nội dung hoàn chỉnh.
3. Parse thành kiểu Java hoặc JSON theo schema.
4. Validate trường bắt buộc, enum, miền giá trị và quy tắc nghiệp vụ.
5. Chỉ chấp nhận kết quả khi vượt qua validation.

Nếu output parse không được, không nhất thiết đó là lỗi khả dụng của provider. Có thể đây là lỗi tuân thủ định dạng hoặc prompt. Chỉ failover nếu chính sách đánh giá cho phép và model dự phòng có năng lực tương ứng. Không dùng một kết quả sai schema để tiếp tục workflow.

Nếu kết quả của model chính đã được dùng để thực hiện side effect, không chạy lại toàn bộ tác vụ ở model dự phòng mà không có cơ chế idempotency và kiểm tra trạng thái. Việc đổi model không tự hoàn tác hành động trước đó.

## Tool calling và side effect

Model có thể đề xuất gọi tool, nhưng tool do ứng dụng thực thi. Nếu một lần gọi model trả tool call, ứng dụng phải kiểm tra tên tool, tham số, quyền người dùng và trạng thái nghiệp vụ trước khi thực thi.

Không tự động gửi lại toàn bộ hội thoại sang model dự phòng sau khi tool đã chạy thành công. Nếu fallback tiếp tục từ cùng một trạng thái, cần giữ kết quả tool và đảm bảo không thực thi tool lần thứ hai ngoài ý muốn.

Với tool có side effect như tạo đơn, gửi email, thanh toán hoặc cập nhật dữ liệu, cần:

- Idempotency key hoặc mã tác vụ duy nhất.
- Ghi nhận trạng thái thực thi trước và sau tool call.
- Kiểm tra quyền ở backend, không dựa vào lời model.
- Chỉ retry hành động khi biết chắc lần trước chưa được thực hiện hoặc thao tác có tính idempotent.
- Tách quyết định model khỏi việc xác nhận và thực thi hành động.

Failover nên tập trung vào bước sinh nội dung trước side effect hoặc tiếp tục từ một trạng thái workflow đã được lưu và xác minh.

## Failover đối với streaming

Streaming phức tạp hơn phản hồi đầy đủ vì client có thể đã nhận một phần nội dung trước khi provider chính gặp lỗi.

Ví dụ, model chính đã phát:

```text
“Spring AI cho phép ứng dụng...”
```

Sau đó kết nối lỗi. Nếu ứng dụng nối ngay các chunk từ model dự phòng vào cùng luồng, câu trả lời có thể thành:

```text
“Spring AI cho phép ứng dụng...Spring AI là framework...”
```

Đây là hai lần sinh khác nhau bị ghép thành một câu trả lời không nhất quán. Với JSON streaming, việc nối hai phần còn có thể tạo dữ liệu sai cú pháp.

Các lựa chọn an toàn:

- Chỉ cho phép failover trước khi phát chunk đầu tiên ra client.
- Nếu lỗi xảy ra sau khi đã phát dữ liệu, kết thúc stream với event lỗi và yêu cầu client bắt đầu request mới.
- Dùng giao thức event có `generationId` và event `restart` để client xóa nội dung cũ trước khi nhận câu trả lời mới.
- Với tác vụ cần một object hoàn chỉnh, tích lũy nội dung phía server và chỉ phát kết quả sau khi hoàn tất, nếu độ trễ cho phép.

Không dùng `onErrorResume` để nối một stream model khác vào stream đã phát nội dung mà không có quy tắc restart rõ ràng. Cancellation từ client cũng cần truyền đến request model để tránh tiếp tục tiêu tốn tài nguyên nếu adapter hỗ trợ.

## Ngân sách thời gian và chi phí

Failover có thể tăng tổng thời gian và chi phí vì một request có thể gọi nhiều model. Cần xác định ngân sách tổng trước khi gửi request:

\[
T_{total} \leq T_{primary} + T_{retry} + T_{fallback} + T_{overhead}
\]

Ví dụ, nếu API nghiệp vụ có deadline 8 giây, không thể dành 8 giây cho model chính rồi mới bắt đầu fallback. Phải chia ngân sách cho từng bước và dừng khi không còn đủ thời gian hữu ích.

Các giới hạn nên có:

- Timeout riêng cho từng provider.
- Deadline tổng cho request nghiệp vụ.
- Số lần retry tối đa trên mỗi provider.
- Số provider tối đa được thử trong một chuỗi failover.
- Token limit và model allowlist theo tác vụ.
- Trần chi phí hoặc quota theo user/tenant.
- Giới hạn concurrency để tránh sự cố provider chính làm dồn tải sang provider dự phòng.

Nếu nhiều ứng dụng cùng failover sang một provider thứ hai khi provider thứ nhất gặp sự cố, provider thứ hai có thể bị quá tải theo hiệu ứng dây chuyền. Circuit breaker, bulkhead, rate limit và giới hạn concurrency giúp giảm nguy cơ này.

## Quan sát và ghi nhận failover

Mỗi lần chuyển đổi nên được quan sát như một sự kiện vận hành. Các thông tin hữu ích gồm:

- Request ID và tenant/user đã được giả danh hóa.
- Tác vụ hoặc route được chọn.
- Provider/model chính và dự phòng.
- Nguyên nhân failover đã chuẩn hóa.
- Số lần retry và provider đã thử.
- Thời gian từng lần gọi và tổng thời gian.
- Token usage, chi phí ước tính và finish reason nếu có.
- Kết quả validation và trạng thái hoàn tất.
- Circuit breaker state và rate limit response.

Không log API key, header xác thực, prompt nhạy cảm hoặc toàn bộ nội dung hội thoại mặc định. Có thể dùng metric để theo dõi:

- Tỷ lệ request dùng fallback.
- Tỷ lệ thành công của primary và fallback.
- Số lần circuit breaker mở.
- Latency p50/p95/p99 theo provider.
- Chi phí trung bình khi có failover.
- Tỷ lệ structured output hợp lệ theo model.
- Tỷ lệ stream lỗi trước và sau chunk đầu tiên.

Nếu tỷ lệ failover tăng liên tục, cần điều tra provider chính, cấu hình timeout, quota hoặc chất lượng mạng thay vì mặc định tăng số lần fallback.

## Kiểm thử chính sách failover

Không chỉ kiểm tra trường hợp provider chính lỗi và provider dự phòng thành công. Cần bao phủ các tình huống:

1. Primary thành công: fallback không được gọi.
2. Primary lỗi mạng tạm thời: retry theo số lần giới hạn.
3. Primary timeout: failover nếu còn deadline và chính sách cho phép.
4. Primary rate limit: xử lý `Retry-After` hoặc chuyển model nếu phù hợp.
5. Primary lỗi xác thực: không chuyển đổi âm thầm để che cấu hình sai.
6. Input không hợp lệ: không gọi fallback.
7. Model dự phòng không hỗ trợ modality hoặc tool: failover bị chặn.
8. Fallback cũng thất bại: trả lỗi đã chuẩn hóa và giữ nguyên nguyên nhân của cả hai lần gọi.
9. Circuit breaker open: bỏ qua primary và kiểm tra fallback eligibility.
10. Structured output sai schema: không đưa kết quả lỗi vào workflow.
11. Tool đã thực hiện: không thực thi side effect lần thứ hai.
12. Streaming lỗi sau chunk đầu: không nối nội dung hai generation một cách âm thầm.
13. Hết deadline hoặc vượt ngân sách: dừng chuỗi gọi model.
14. Chính sách dữ liệu không cho phép provider thứ hai: không gửi request sang provider đó.

Unit test nên mock client và failure classifier để xác minh quyết định. Integration test với provider thật nên chạy trong profile riêng, giới hạn quota và dùng dữ liệu không nhạy cảm. Không dùng nội dung sinh ngẫu nhiên làm điều kiện duy nhất để xác nhận failover.

## Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Mọi lỗi đều gọi fallback | Bắt mọi exception mà không phân loại. | Dùng allowlist lỗi tạm thời và policy rõ ràng. |
| Fallback cũng lỗi hoặc timeout | Không có timeout/deadline riêng và circuit breaker. | Đặt ngân sách từng provider và giới hạn chuỗi thử. |
| Chi phí tăng đột ngột | Retry nhiều lớp hoặc failover đồng thời trên nhiều provider. | Giới hạn retry, provider count, token và concurrency. |
| Kết quả khác hẳn khi failover | Model có năng lực, prompt semantics hoặc options khác nhau. | Định nghĩa contract, capability matrix và evaluation cho từng model. |
| Dữ liệu gửi sang provider ngoài chính sách | Không kiểm tra data residency/retention trước failover. | Dùng allowlist provider theo loại dữ liệu và tenant. |
| Stream có nội dung lặp hoặc ghép sai | Fallback sau khi đã phát chunk mà không restart protocol. | Chỉ failover trước chunk đầu hoặc phát event restart rõ ràng. |
| Tool chạy hai lần | Retry/failover toàn bộ workflow sau side effect. | Dùng idempotency và lưu trạng thái tool execution. |
| Không biết request dùng model nào | Không ghi nhận route và metadata thực tế. | Ghi provider/model, fallback flag và nguyên nhân chuyển đổi. |

## Ghi nhớ

- Retry gọi lại cùng provider; failover chuyển sang provider/model khác; routing chọn model phù hợp ngay từ đầu.
- Chỉ failover với nhóm lỗi đã được phân loại và còn đủ deadline, ngân sách, quyền dữ liệu cùng năng lực model.
- Dùng nhiều `ChatModel`/`ChatClient` có tên bean và `@Qualifier` rõ ràng.
- Không tự động chuyển provider cho lỗi input, authorization, policy refusal hoặc cấu hình sai cố định.
- Kết hợp retry có giới hạn, timeout, circuit breaker, bulkhead và deadline tổng.
- Model dự phòng phải hỗ trợ modality, context, structured output, tool và streaming mà tác vụ yêu cầu.
- Validate output của model dự phòng như model chính; bảo vệ side effect bằng idempotency.
- Không nối chunk của hai generation thành một stream liên tục nếu chưa có giao thức restart rõ ràng.
- Ghi nhận provider/model thực tế, lý do failover, latency, usage, chi phí và kết quả validation.
