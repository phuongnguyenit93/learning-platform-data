# Tính chi phí từ mức sử dụng thực tế và biểu giá của nhà cung cấp

Khi tích hợp mô hình AI vào ứng dụng Spring Boot, chi phí không chỉ phụ thuộc số request. Mỗi request có thể tiêu thụ lượng token đầu vào và đầu ra khác nhau; một số model tính giá riêng cho token đọc từ cache, token ghi vào cache, audio, ảnh hoặc reasoning. Một luồng có tool calling còn có thể thực hiện nhiều lần gọi model trước khi trả kết quả cuối cùng.

Spring AI cung cấp `ChatResponseMetadata` và `Usage` để đọc số liệu mà provider trả về. Kết hợp dữ liệu usage với biểu giá đúng model, đúng tier và đúng thời điểm, ứng dụng có thể tính chi phí theo request, người dùng, tenant, tác vụ và tháng. Phần quan trọng là chuẩn hóa usage theo cách tính tiền của từng provider, giữ lịch sử biểu giá và đối chiếu kết quả với hóa đơn thực tế.

## 1. Những yếu tố tạo nên chi phí AI

Với API chat tính phí theo token, chi phí cơ bản thường gồm token đầu vào và token đầu ra:

\[
\text{Chi phí token} =
\frac{\text{Input tokens}}{1.000.000}\times\text{Giá input/MTok}
+\frac{\text{Output tokens}}{1.000.000}\times\text{Giá output/MTok}
\]

Trong đó MTok là một triệu token. Tuy nhiên, biểu giá thực tế có thể chia nhỏ hơn:

- Input thông thường và input đọc từ prompt cache.
- Token ghi mới vào cache, có thể có mức giá khác input thông thường.
- Output token, đôi khi bao gồm reasoning/thinking token theo cách tính của provider.
- Token theo modality như audio hoặc image.
- Giá theo request, giây audio, ký tự TTS, ảnh tạo ra hoặc thao tác tool.
- Phụ phí theo tier, context window, endpoint khu vực, tốc độ xử lý hoặc chế độ batch/priority.

Ngoài phí model, ứng dụng có thể trả thêm cho embedding, reranking, vector database, object storage, web search, tool bên ngoài, mạng và hạ tầng chạy ứng dụng. Vì vậy, cần phân biệt **chi phí API model** với **tổng chi phí vận hành tính năng AI**.

## 2. Đọc usage thực tế từ Spring AI

Spring AI cung cấp `ChatResponseMetadata` trong `ChatResponse`. Metadata có thể chứa ID phản hồi, model, rate limit, prompt metadata và usage. `Usage` cung cấp số token prompt, completion, tổng token và native usage của provider.

Khi dùng `ChatClient`, lấy `ChatResponse` bằng `.chatResponse()`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.metadata.ChatResponseMetadata;
import org.springframework.ai.chat.metadata.Usage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.stereotype.Service;

@Service
public class AiUsageService {

    private final ChatClient chatClient;

    public AiUsageService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public ChatResponse ask(String question) {
        return chatClient.prompt()
                .user(question)
                .call()
                .chatResponse();
    }

    public void recordUsage(ChatResponse response) {
        ChatResponseMetadata metadata = response.getMetadata();
        Usage usage = metadata == null ? null : metadata.getUsage();

        if (usage == null) {
            // Provider không trả usage chuẩn cho request này.
            return;
        }

        Integer promptTokens = usage.getPromptTokens();
        Integer completionTokens = usage.getCompletionTokens();
        Integer totalTokens = usage.getTotalTokens();
        Long cacheReadTokens = usage.getCacheReadInputTokens();
        Long cacheWriteTokens = usage.getCacheWriteInputTokens();

        String model = metadata == null ? null : metadata.getModel();
        String responseId = metadata == null ? null : metadata.getId();

        // Lưu các trường này vào usage ledger cùng request/task/tenant ID.
        // Không ghi toàn bộ prompt hoặc response chỉ để tính chi phí.
    }
}
```

`promptTokens` là lượng token dùng để xử lý prompt; `completionTokens` là lượng token tạo ra cho phản hồi; `totalTokens` thường là tổng của hai nhóm. Các giá trị có thể không có nếu provider hoặc adapter không cung cấp usage. Hãy giữ trạng thái unavailable bằng `null` hoặc một trạng thái riêng, không tự đổi thành `0`, vì “không được báo cáo” khác với “không tiêu thụ”.

### 2.1. Metadata usage và rate limit là hai khái niệm khác nhau

`Usage` mô tả lượng tài nguyên đã dùng trong request. `RateLimit` mô tả giới hạn và phần quota còn lại của tài khoản/provider, ví dụ số request hoặc token còn lại và thời điểm reset. Không dùng số quota còn lại để tính hóa đơn; dùng usage và biểu giá để tính chi phí.

Một số provider trả rate limit trong HTTP headers. Adapter Spring AI có thể ánh xạ các giá trị đó vào `ChatResponseMetadata.getRateLimit()`. Hỗ trợ phụ thuộc từng model implementation; nếu không có dữ liệu, Spring AI có thể trả `EmptyRateLimit` với accessor bằng zero. Cần phân biệt trường hợp này với quota thực tế bằng 0.

### 2.2. Usage trong streaming

Với `.stream()`, metadata usage có thể chỉ xuất hiện ở chunk cuối hoặc phụ thuộc cách provider hỗ trợ usage trong streaming. Không cộng `completionTokens` của mọi chunk nếu các chunk không chứa usage độc lập. Hãy kiểm tra response cuối và tài liệu adapter; nếu provider không gửi usage trong stream, ghi trạng thái unavailable hoặc thực hiện một cơ chế đo lường được đánh dấu là ước tính. Không dùng số ký tự của các chunk thay cho token billing thực tế.

## 3. Cache token và cách chuẩn hóa usage

Prompt caching có thể giảm chi phí khi một phần prompt lặp lại giữa các request. Tuy nhiên, cách provider biểu diễn token cache không hoàn toàn giống nhau:

| Provider | Ví dụ trường native | Cách tính thường gặp |
|---|---|---|
| OpenAI | `prompt_tokens`, `cached_tokens` trong prompt token details | Prompt token tổng có thể bao gồm cached token; tách cached token khỏi phần input tính giá thường |
| Anthropic | `input_tokens`, `cache_read_input_tokens`, `cache_creation_input_tokens` | Input thường, cache read và cache write được báo thành các bucket riêng; tổng input gồm cả ba |
| Google Gemini | `promptTokenCount`, `cachedContentTokenCount` và usage metadata khác | Đối chiếu tài liệu model/API để xác định cached token nằm trong tổng prompt hay được báo riêng |

Spring AI 2.1 cung cấp các accessor thống nhất `Usage.getCacheReadInputTokens()` và `Usage.getCacheWriteInputTokens()` khi adapter hỗ trợ. Các phương thức này có thể trả `null` nếu provider không hỗ trợ hoặc request không có cache hit/write. Khi cần phân biệt hai trường hợp, kiểm tra native usage và tài liệu của adapter.

Không lấy `promptTokens` rồi cộng tiếp cache read/write một cách máy móc. Ở một số API, cache token đã nằm trong prompt total; ở API khác, trường input thông thường chỉ biểu diễn phần chưa cache. Nếu cộng sai, hệ thống có thể tính trùng token hoặc bỏ sót phí cache write.

### 3.1. Chuẩn hóa thành các bucket tính phí

Để dùng chung công thức, tạo một lớp adapter theo provider/model, chuyển usage native thành các bucket không chồng lặp:

| Bucket chuẩn hóa | Ý nghĩa |
|---|---|
| `uncachedInputTokens` | Input token tính theo giá input thông thường |
| `cacheReadInputTokens` | Input token được đọc từ cache |
| `cacheWriteInputTokens` | Input token được ghi mới vào cache |
| `outputTokens` | Token đầu ra được tính phí theo biểu giá của model |
| `audioInputUnits` / `audioOutputUnits` | Đơn vị audio nếu provider tính riêng theo token, giây hoặc phút |
| `imageUnits` | Đơn vị ảnh hoặc token ảnh nếu có biểu giá riêng |
| `toolRequests` | Số lượt gọi tool có phí riêng |

Các bucket token phải loại trừ nhau theo cách tính tiền của provider. Adapter cần hiểu liệu `promptTokens` đã bao gồm cached token hay chưa, cách tính cache creation, reasoning token, image/audio token và các trường đặc thù khác.

Ví dụ, nếu một API báo tổng prompt token 10.000 và trong đó có 4.000 cached token, bucket chuẩn hóa là 6.000 input thường và 4.000 cache read. Nếu một API khác báo 6.000 input thường, 4.000 cache read và 1.000 cache write riêng, giữ nguyên ba bucket đó. Không ép hai cấu trúc native thành cùng một phép trừ nếu định nghĩa trường khác nhau.

### 3.2. Tool calling có thể tạo nhiều lần model call

Một lượt hội thoại có tool calling có thể gồm: model phát tool call, ứng dụng thực thi tool, rồi model nhận kết quả tool và tạo câu trả lời. Vì thế, một thao tác người dùng có thể tiêu thụ token qua nhiều lần gọi model.

Trong Spring AI 2.1, `Usage` trên response của một luồng tool-calling nhiều bước được cộng dồn qua các model call trong exchange. `UsageCalculator` cộng các số liệu chuẩn và cache metrics. Tuy nhiên, native usage riêng của từng provider không thể merge; `getNativeUsage()` có thể trả `null` sau khi đã tổng hợp nhiều lần gọi.

Nếu mọi bước dùng cùng model và biểu giá, usage tổng hợp hữu ích để tính tổng chi phí token. Nếu workflow có thể đổi model/provider giữa các bước, hãy ghi nhận từng model call riêng cùng model ID, provider ID và price card tương ứng. Đừng áp một biểu giá duy nhất lên tổng token của nhiều model khác nhau.

## 4. Đọc biểu giá đúng model và đúng điều kiện tính phí

Biểu giá của provider thường được công bố theo một triệu token hoặc đơn vị riêng. Trước khi tính, cần xác định đủ các thuộc tính:

- Provider và model ID thực tế được gọi.
- API/endpoint đang dùng, vì cùng nhà cung cấp có thể có nhiều API và cách tính khác nhau.
- Tier xử lý: standard, batch, flex, priority hoặc tier đã thỏa thuận.
- Context window hoặc ngưỡng độ dài prompt nếu giá thay đổi theo kích thước context.
- Khu vực xử lý và endpoint global/regional.
- Input, output, cache read, cache write và modality-specific rates.
- Thời điểm hiệu lực của biểu giá.
- Đơn vị tiền tệ, thuế, chiết khấu, credit hoặc điều chỉnh theo hợp đồng.

Không nên hard-code giá trong service Java. Hãy lưu biểu giá trong cấu hình hoặc bảng dữ liệu có version và `effectiveFrom`/`effectiveTo`. Mỗi usage record phải tham chiếu đến price card được dùng để tính, để có thể giải thích hóa đơn lịch sử sau khi provider đổi giá.

### 4.1. Price card nên lưu những trường nào?

Một price card tối thiểu có thể chứa:

| Trường | Ví dụ |
|---|---|
| `providerId` | `openai`, `anthropic`, `google` |
| `modelId` | Model ID chính xác từ cấu hình/response |
| `apiType` | Chat Completions, Responses, Messages, Gemini API |
| `serviceTier` | `standard`, `batch`, `priority` |
| `region` | `global`, `us`, hoặc region cụ thể |
| `contextBand` | Nhóm độ dài context áp dụng biểu giá |
| `inputPricePerMillion` | Giá input thường / 1M token |
| `cacheReadPricePerMillion` | Giá cache read / 1M token |
| `cacheWritePricePerMillion` | Giá cache write / 1M token |
| `outputPricePerMillion` | Giá output / 1M token |
| `currency` | `USD` |
| `effectiveFrom`, `effectiveTo` | Khoảng thời gian biểu giá có hiệu lực |
| `sourceUrl`, `retrievedAt` | URL nguồn và thời điểm cập nhật |

Với model đa phương thức hoặc dịch vụ có phí theo request/giây/ký tự, thêm rate card riêng cho từng đơn vị. Không gộp audio minute rate vào token rate nếu provider công bố cách tính khác.

### 4.2. Giá có thể thay đổi theo thời gian

Provider có thể cập nhật model, giảm giá, thay tier, bổ sung phí cache hoặc ngừng model cũ. Hãy xem biểu giá chính thức trước khi phát hành hoặc điều chỉnh ngân sách. Một số trang giá còn phân biệt giá theo endpoint khu vực, batch, context window hoặc tier xử lý.

Không sao chép một con số từ bài blog, bài so sánh hoặc trang không chính thức vào hệ thống tính tiền. Lưu snapshot biểu giá chính thức cùng ngày hiệu lực; nếu hợp đồng doanh nghiệp có giá riêng, dùng hóa đơn hoặc rate card trong hợp đồng thay cho giá niêm yết công khai.

## 5. Công thức tính chi phí token

Sau khi usage được chuẩn hóa thành bucket không chồng lặp, công thức có thể biểu diễn như sau:

\[
\begin{aligned}
C_{token} = \frac{1}{1.000.000}(&U_iP_i + C_rP_r \\
&+ C_wP_w + U_oP_o)
\end{aligned}
\]

Trong đó:

- \(U_i\): uncached input tokens.
- \(C_r\): cache read input tokens.
- \(C_w\): cache write input tokens.
- \(U_o\): output tokens.
- \(P_i, P_r, P_w, P_o\): giá tương ứng cho một triệu token.

Nếu provider không hỗ trợ cache, các bucket cache bằng 0 và phần input được tính theo giá input thông thường. Nếu provider tính cache write bằng một bội số của giá input, có thể lưu giá cache write đã quy đổi trong price card hoặc lưu multiplier cùng rate card để tính nhất quán.

## 6. Cài đặt bộ tính chi phí bằng BigDecimal

Không dùng `double` cho phép tính tiền vì sai số dấu phẩy động có thể tích lũy khi cộng hàng triệu request. Dùng `BigDecimal`, giữ độ chính xác trong quá trình tính và chỉ làm tròn ở bước hiển thị hoặc đối chiếu hóa đơn.

Ví dụ mô hình dữ liệu cho usage đã chuẩn hóa và biểu giá:

```java
import java.math.BigDecimal;
import java.time.LocalDate;

public record BillableUsage(
        long uncachedInputTokens,
        long cacheReadInputTokens,
        long cacheWriteInputTokens,
        long outputTokens) {
}

public record PriceCard(
        String providerId,
        String modelId,
        String serviceTier,
        String currency,
        LocalDate effectiveFrom,
        LocalDate effectiveTo,
        BigDecimal inputPricePerMillion,
        BigDecimal cacheReadPricePerMillion,
        BigDecimal cacheWritePricePerMillion,
        BigDecimal outputPricePerMillion) {
}
```

Bộ tính:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

public class TokenCostCalculator {

    private static final BigDecimal ONE_MILLION =
            new BigDecimal("1000000");

    public BigDecimal calculate(BillableUsage usage, PriceCard price) {
        return charge(usage.uncachedInputTokens(), price.inputPricePerMillion())
                .add(charge(usage.cacheReadInputTokens(),
                        price.cacheReadPricePerMillion()))
                .add(charge(usage.cacheWriteInputTokens(),
                        price.cacheWritePricePerMillion()))
                .add(charge(usage.outputTokens(), price.outputPricePerMillion()))
                .setScale(10, RoundingMode.HALF_UP);
    }

    private BigDecimal charge(long tokens, BigDecimal pricePerMillion) {
        if (tokens < 0) {
            throw new IllegalArgumentException("Token count không được âm");
        }
        if (tokens == 0) {
            return BigDecimal.ZERO;
        }
        if (pricePerMillion == null) {
            throw new IllegalStateException("Thiếu rate cho bucket có usage");
        }

        return BigDecimal.valueOf(tokens)
                .multiply(pricePerMillion)
                .divide(ONE_MILLION, 12, RoundingMode.HALF_UP);
    }
}
```

Đoạn code giả định mọi rate trong một `PriceCard` dùng cùng currency và cùng đơn vị giá trên một triệu token. Nếu bucket không được provider hỗ trợ, cấu hình rate tương ứng theo chính sách tính phí của provider; nếu usage thực tế xuất hiện mà không có rate, calculator dừng với lỗi thay vì âm thầm bỏ qua chi phí.

Price card cần được chọn theo `providerId`, `modelId`, tier, region, context band và thời điểm request. Không lấy price card mới nhất để tính lại request lịch sử nếu giá đã thay đổi.

## 7. Ví dụ tính chi phí cho một request

Giả sử một price card minh họa có các rate giả định sau. Đây là số liệu dùng để thực hành phép tính, không phải biểu giá của một provider cụ thể:

| Bucket | Usage | Rate giả định / 1M token | Chi phí |
|---|---:|---:|---:|
| Input chưa cache | 12.000 | 2,00 USD | 0,0240 USD |
| Cache read | 8.000 | 0,20 USD | 0,0016 USD |
| Cache write | 1.000 | 2,50 USD | 0,0025 USD |
| Output | 1.500 | 10,00 USD | 0,0150 USD |
| **Tổng** | **22.500** | — | **0,0431 USD** |

Phép tính:

\[
C = \frac{12.000\times2 + 8.000\times0,2 + 1.000\times2,5 + 1.500\times10}{1.000.000}
= 0,0431\text{ USD}
\]

Tổng token được xử lý ở ví dụ là 22.500, nhưng chi phí không thể tính bằng cách nhân 22.500 với một rate duy nhất vì các bucket có mức giá khác nhau.

## 8. Tính chi phí cho toàn bộ workflow

Chi phí của một thao tác người dùng có thể gồm nhiều dòng:

```text
Một thao tác hỗ trợ khách hàng
  ├─ Chat model: phân loại yêu cầu
  ├─ Embedding: vector hóa câu hỏi
  ├─ Vector search: truy xuất tài liệu
  ├─ Chat model: tạo câu trả lời
  ├─ Tool: tra cứu đơn hàng qua API nội bộ/bên ngoài
  ├─ Chat model: tổng hợp kết quả tool
  └─ TTS: đọc câu trả lời thành audio (nếu người dùng chọn)
```

Tổng chi phí workflow:

\[
C_{workflow}=\sum C_{model\ calls}+C_{embedding}+C_{rerank}
+C_{tools}+C_{media}+C_{storage}+C_{infrastructure}
\]

Một số dịch vụ tính phí theo request hoặc thời lượng thay vì token. Ví dụ, web search có thể tính theo số lượt tìm kiếm; TTS có thể tính theo ký tự, token hoặc đơn vị audio; image generation có thể tính theo kích thước và chất lượng ảnh. Hãy lưu các loại usage riêng và dùng đúng rate card của dịch vụ đó.

### 8.1. Tính cả retry và fallback

Nếu request đầu tiên timeout sau khi provider đã xử lý và tính phí, rồi ứng dụng retry hoặc chuyển sang provider phụ, chi phí có thể phát sinh ở nhiều lần gọi. Không chỉ lưu lần gọi cuối cùng.

Mỗi model invocation nên có:

- `requestId` và `workflowId` để liên kết các lần gọi.
- `providerId`, `modelId`, endpoint và service tier.
- Số lần thử, nguyên nhân retry/fallback và trạng thái kết quả.
- Usage, price card version và chi phí tính được.
- `tenantId`, `userId` hoặc `taskType` theo chính sách phân quyền dữ liệu.

Tính tổng chi phí workflow bằng cách cộng tất cả invocation, bao gồm cả lần gọi lỗi nhưng provider vẫn báo usage. Nếu provider không trả usage cho request lỗi, ghi nhận là chưa xác định và đối chiếu invoice thay vì gán chi phí bằng zero.

### 8.2. Cost per successful task

Chi phí trên một request không nói lên hiệu quả cuối cùng nếu một số request thất bại hoặc phải chạy lại. Một metric hữu ích là:

\[
\text{Cost per successful task}=
\frac{\text{Tổng chi phí của các lần thử}}{\text{Số tác vụ hoàn thành đạt yêu cầu}}
\]

Ví dụ, model A có chi phí 0,02 USD mỗi lần gọi nhưng chỉ 80% tác vụ đạt yêu cầu. Model B có chi phí 0,025 USD mỗi lần gọi nhưng đạt 98%. Nếu phải gọi lại hoặc nhờ nhân viên sửa, model rẻ hơn trên mỗi request có thể đắt hơn trên mỗi tác vụ thành công.

## 9. Tổng hợp chi phí theo ngày, tháng, user và tenant

Một usage ledger có thể lưu một bản ghi cho mỗi model invocation:

| Field | Mục đích |
|---|---|
| `occurredAt` | Thời điểm phát sinh usage |
| `workflowId` / `requestId` | Liên kết các bước trong một thao tác |
| `providerId` / `modelId` | Chọn đúng biểu giá |
| `priceCardId` | Giữ phiên bản biểu giá đã dùng |
| `promptTokens`, `completionTokens` | Usage chuẩn Spring AI |
| `cacheReadTokens`, `cacheWriteTokens` | Usage cache nếu có |
| `billableUsage` | Các bucket không chồng lặp sau chuẩn hóa |
| `costAmount`, `currency` | Chi phí đã tính |
| `tenantId`, `taskType` | Phân bổ chi phí theo phạm vi nghiệp vụ |
| `status`, `attempt` | Thành công, lỗi, retry hoặc fallback |

Từ ledger, có thể tổng hợp:

- Chi phí theo model/provider và service tier.
- Chi phí theo ngày, tuần, tháng và billing period.
- Chi phí theo user, tenant, tính năng hoặc loại tác vụ.
- Input/output/cache ratio và token trung bình mỗi request.
- Chi phí retry/fallback và chi phí cho request lỗi.
- Chi phí trên tác vụ thành công.
- Top workflow tiêu thụ nhiều token hoặc chi phí bất thường.

Khi tính tổng, nhóm theo currency trước. Chỉ cộng USD với USD hoặc VND với VND sau khi quy đổi theo tỷ giá đã ghi nhận. Lưu tỷ giá, nguồn và ngày quy đổi để báo cáo có thể tái hiện.

## 10. Ước tính ngân sách theo lưu lượng thực tế

Để dự báo ngân sách tháng, cần dữ liệu usage thực tế theo từng loại tác vụ. Một mô hình đơn giản:

\[
\text{Monthly cost} = \sum_{t=1}^{n}
\text{Requests}_t\times\text{Average cost per request}_t
\]

Trong đó mỗi nhóm tác vụ có thể dùng model, prompt và độ dài output khác nhau. Ví dụ:

| Tác vụ | Request/tháng | Chi phí trung bình/request | Chi phí tháng |
|---|---:|---:|---:|
| Phân loại ticket | 100.000 | 0,0008 USD | 80 USD |
| Hỏi đáp RAG | 40.000 | 0,012 USD | 480 USD |
| Phân tích tài liệu | 5.000 | 0,08 USD | 400 USD |
| Tạo audio | 2.000 | 0,025 USD | 50 USD |
| **Tổng** | **147.000** | — | **1.010 USD** |

Các con số trên chỉ minh họa cách lập ngân sách. Khi có dữ liệu, dùng phân phối thực tế và xem cả p50/p95 token, không chỉ trung bình. Một số request dài hiếm gặp có thể chiếm phần lớn chi phí.

Để lập forecast đáng tin cậy:

1. Thu thập usage ít nhất qua một chu kỳ tải đại diện.
2. Phân nhóm theo model, task type, tenant và modality.
3. Tính chi phí trung bình, p50, p95 và tỷ lệ retry.
4. Nhân với volume dự kiến, tính cả mùa vụ và tăng trưởng.
5. Tạo kịch bản thấp/cơ sở/cao cho token length và request volume.
6. Đặt ngân sách cảnh báo và hard limit theo tenant/tính năng nếu cần.
7. So sánh forecast với hóa đơn thực tế để hiệu chỉnh.

## 11. Theo dõi và đối chiếu với hóa đơn provider

Usage từ API giúp ứng dụng ước tính chi phí theo từng request. Hóa đơn provider mới là nguồn đối chiếu cuối cùng, vì có thể có discount, credit, batch pricing, regional uplift, phí theo công cụ hoặc điều chỉnh hợp đồng.

Quy trình đối chiếu nên gồm:

1. Tổng hợp usage ledger theo provider, project, model và billing period.
2. Tính lại chi phí bằng price card có hiệu lực tại thời điểm request.
3. Lấy invoice/export usage từ trang quản trị provider.
4. So sánh số token, model, tier, region và khoản phí ngoài token.
5. Tìm request thiếu usage, retry chưa được ghi hoặc model alias đã đổi.
6. Ghi nhận chênh lệch, nguyên nhân và điều chỉnh có audit trail.

Không mong số liệu API và hóa đơn luôn bằng nhau tuyệt đối nếu provider có cách làm tròn, batch discount, credit hoặc khoản phí không xuất hiện trong response. Nhưng chênh lệch lớn phải được điều tra.

## 12. Các lưu ý đặc biệt khi tính chi phí

### 12.1. Reasoning/thinking tokens

Một số model có token dành cho reasoning hoặc thinking. Tùy provider, chúng có thể được tính vào output token, hiển thị riêng trong native usage hoặc áp dụng cách tính riêng. Không tự cộng reasoning token vào `completionTokens` nếu chúng đã nằm trong đó. Đọc tài liệu model và native usage để tránh double-count.

### 12.2. Image và audio tokens

Ảnh có thể được tính theo token ảnh, độ phân giải, số patch/crop hoặc đơn vị ảnh. Audio có thể được tính theo input/output audio token, giây/phút hoặc kết hợp với text token. Không dùng dung lượng file hoặc số ký tự làm thay thế cho usage mà provider trả về.

Nếu adapter không trả chi tiết modality, ghi rõ chi phí là ước tính hoặc lấy số liệu từ provider usage export. Không gán toàn bộ chi phí multimodal vào input text rate.

### 12.3. Embedding và model phụ trợ

Một request RAG thường gọi embedding model cho query; nếu tài liệu mới được ingest, còn có chi phí embedding cho các chunk tài liệu. Reranker có thể có biểu giá riêng. Nếu chỉ tính chat model, dashboard sẽ thấp hơn tổng chi phí AI thực tế.

Ghi usage riêng cho embedding, reranking, moderation, transcription và TTS, cùng workflow ID để phân bổ về tính năng hoặc tenant.

### 12.4. Cache application và prompt cache của provider

Hai loại cache này khác nhau:

- **Application response cache:** ứng dụng trả lại kết quả đã lưu mà không gọi model. Nếu cache hit thực sự không gọi provider, không phát sinh usage model mới cho lần đó.
- **Provider prompt cache:** request vẫn gửi tới provider, nhưng một phần input token được đọc từ cache và có thể có mức giá thấp hơn.

Không tính application cache hit như provider cache read. Cần ghi nhận cache hit ở tầng ứng dụng và cache read/write trong usage của provider riêng biệt.

### 12.5. Tiền tệ, thuế và chiết khấu

Provider thường công bố giá bằng USD nhưng hóa đơn có thể được quy đổi sang tiền tệ khác hoặc cộng thuế theo khu vực. Nếu báo cáo nội bộ bằng VND, giữ chi phí gốc, tỷ giá, ngày quy đổi và giá trị quy đổi. Không ghi đè số USD gốc bằng số đã quy đổi.

## 13. Tối ưu chi phí dựa trên số liệu

Khi đã có usage ledger, có thể tối ưu dựa trên nguyên nhân cụ thể:

- Rút gọn system prompt hoặc loại bỏ lịch sử không còn cần thiết.
- Dùng prompt caching cho prefix dài và ổn định khi provider hỗ trợ.
- Chọn model nhỏ hơn cho phân loại hoặc tác vụ đơn giản.
- Giới hạn output token theo nhu cầu thực tế.
- Dùng structured output chỉ với các trường cần thiết.
- Rút gọn context RAG, loại bỏ đoạn trùng và cải thiện retrieval.
- Chỉ gọi tool khi thực sự cần và giới hạn số vòng tool calling.
- Dùng batch cho tác vụ không cần phản hồi tức thời nếu có giá ưu đãi.
- Cache kết quả ở tầng ứng dụng cho dữ liệu có thể tái sử dụng và không nhạy cảm.
- Giám sát retry/fallback để tránh chi phí tăng do lỗi hoặc timeout.

Không tối ưu bằng cách giảm token đến mức làm chất lượng suy giảm. Theo dõi đồng thời cost per successful task, độ chính xác, tỷ lệ cần người xử lý và latency để chọn trade-off phù hợp.

## 14. Bảo mật dữ liệu usage và cost ledger

Usage record có thể chứa tenant ID, model ID, thời điểm, request ID và metadata vận hành. Không nhất thiết lưu prompt hoặc response để tính chi phí. Nếu cần liên kết với nội dung, dùng ID tham chiếu có quyền truy cập kiểm soát.

Các nguyên tắc:

- Không log API key, authorization header hoặc raw payload nhạy cảm.
- Giới hạn quyền đọc usage ledger và invoice export.
- Tách dữ liệu theo tenant khi có yêu cầu phân vùng.
- Lưu audit trail khi điều chỉnh price card hoặc chi phí lịch sử.
- Đặt retention cho usage chi tiết và báo cáo tổng hợp.
- Không cho client tự gửi `modelId`, `tenantId` hoặc price card ID để ghi nhận usage; backend phải xác định các giá trị đó.

## 15. Kiểm thử bộ tính chi phí

Unit test cho calculator nên kiểm tra ít nhất:

| Tình huống | Kết quả mong đợi |
|---|---|
| Không có usage | Đánh dấu unavailable, không tính thành 0 nếu chưa xác minh |
| Chỉ có input token | Tính theo input rate |
| Chỉ có output token | Tính theo output rate |
| Có cache read/write | Áp đúng rate cho từng bucket, không đếm trùng |
| Token count bằng 0 | Chi phí bucket bằng 0 |
| Token count âm | Từ chối dữ liệu usage sai |
| Thiếu rate cho bucket có token | Báo lỗi cấu hình price card |
| Biểu giá hết hiệu lực | Không dùng price card đó cho request mới |
| Model/tier/region không khớp | Không chọn nhầm rate card |
| Retry và tool loop | Cộng tất cả invocation, không chỉ response cuối |
| Khác currency | Không cộng trực tiếp trước khi quy đổi |
| Làm tròn | Giữ precision khi cộng, chỉ làm tròn ở bước trình bày/đối chiếu |

Ngoài unit test, dùng fixture usage native từ từng provider để kiểm tra adapter chuẩn hóa. Khi provider đổi API response, test sẽ phát hiện bucket bị thiếu hoặc tính trùng. Đối chiếu định kỳ với invoice export là bước kiểm tra tích hợp quan trọng.

## 16. Checklist triển khai

- [ ] Đã lấy usage từ `ChatResponseMetadata.getUsage()` khi provider cung cấp.
- [ ] Đã lưu provider ID, model ID, request ID và workflow ID.
- [ ] Đã phân biệt prompt token, completion token, total token và cache metrics.
- [ ] Đã chuẩn hóa native usage thành các bucket tính phí không chồng lặp.
- [ ] Đã xử lý usage null/unavailable mà không mặc định bằng zero.
- [ ] Đã tính cumulative usage của tool-calling loop và retry/fallback.
- [ ] Đã ghi từng invocation nếu workflow có thể dùng nhiều model hoặc provider.
- [ ] Đã có price card theo model, API, tier, region, context band và effective date.
- [ ] Đã dùng BigDecimal cho phép tính tiền.
- [ ] Đã tính phí modality, tool, embedding, rerank và hạ tầng ngoài token khi có.
- [ ] Đã tổng hợp theo request, workflow, user, tenant và billing period.
- [ ] Đã lưu currency gốc, tỷ giá và ngày quy đổi nếu báo cáo VND.
- [ ] Đã đối chiếu usage ledger với invoice/export của provider.
- [ ] Đã kiểm thử cache, missing usage, retry, tool loop và biểu giá hết hiệu lực.
- [ ] Đã bảo vệ usage ledger và không lưu payload nhạy cảm không cần thiết.

## Tài liệu tham khảo

- [Spring AI Reference – Chat Response Metadata and Usage](https://docs.spring.io/spring-ai/reference/api/usage-handling.html)
- [Spring AI Javadoc – Usage](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/metadata/Usage.html)
- [OpenAI API Pricing](https://developers.openai.com/api/docs/pricing)
- [Anthropic API Pricing](https://platform.claude.com/docs/en/about-claude/pricing)
- [Anthropic Prompt Caching and Usage Fields](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)
- [Google Gemini API Pricing](https://ai.google.dev/gemini-api/docs/pricing)

## Kết luận

Để tính chi phí AI chính xác, hãy lấy usage thực tế từ Spring AI và response native của provider, chuẩn hóa thành các bucket tính phí không chồng lặp rồi áp biểu giá đúng model, tier, region và thời điểm. `ChatResponseMetadata` và `Usage` cung cấp số liệu chuẩn; native usage giúp xử lý cache, reasoning và modality khi cần. Lưu price card có hiệu lực theo thời gian, tính bằng `BigDecimal`, cộng toàn bộ model invocation trong workflow và đối chiếu định kỳ với hóa đơn. Nhờ đó, ứng dụng có thể biết chi phí theo request, tenant và tác vụ, dự báo ngân sách và tối ưu theo chi phí trên mỗi tác vụ thành công.
