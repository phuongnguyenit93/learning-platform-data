# Streaming response, token budget và giới hạn lời gọi mô hình trên Alibaba Cloud

## 1. Mục tiêu và bối cảnh

Trong chương **AI và machine learning** của module `CLOUD_PROVIDERS_ALIBABA`, người học xây dựng ứng dụng trên Alibaba Cloud rồi kết nối các dịch vụ AI vào hệ thống đang chạy trên **ECS**, **ACK** hoặc nền tảng serverless. Một REST API Java gọi mô hình ngôn ngữ có thể gặp ba vấn đề ngay khi lên sản xuất:

1. Người dùng phải đợi toàn bộ câu trả lời trước khi thấy chữ đầu tiên, dù mô hình đang sinh từng phần.
2. Lịch sử hội thoại, tài liệu truy xuất và câu trả lời dự kiến vượt quá **context window** hoặc vượt ngân sách token/chi phí.
3. Nhiều người dùng gửi câu hỏi cùng lúc khiến ứng dụng bị **429 / throttling**, timeout, mất luồng SSE hoặc vượt giới hạn chi tiêu.

Bài học này giải quyết cả ba qua **streaming response**, **token budget** và **quản lý giới hạn lời gọi mô hình**. Phạm vi minh họa là **Alibaba Cloud Model Studio (DashScope/OpenAI-compatible Chat API)**, ứng dụng Spring Boot/Java 21 chạy trong Alibaba Cloud; nguyên tắc có thể dùng với nhà cung cấp LLM khác sau khi kiểm tra khác biệt API.

Sau bài học, người học có thể:

- Giải thích tại sao streaming giảm *thời gian chờ token đầu tiên* (TTFT cảm nhận) nhưng không nhất thiết làm giảm tổng thời gian sinh kết quả hoặc số token tính phí.
- Gọi Model Studio ở chế độ SSE, phân tích `delta.content`, `finish_reason`, chunk `usage` và tín hiệu `[DONE]`; xử lý stream bị ngắt an toàn.
- Lập ngân sách input/output/context cho chat, RAG, tool calls và mô hình có cơ chế reasoning.
- Ước lượng năng lực RPM/TPM, giới hạn đồng thời, tổ chức hàng đợi, retry và backoff để tránh bão yêu cầu.
- Đo TTFT, độ trễ tổng thể, tỷ lệ 429, token/request, chi phí và độ hoàn chỉnh của kết quả từ ứng dụng Java tới Model Studio.

**Giả định xuyên suốt:** một dịch vụ `assistant-api` nhận câu hỏi, truy xuất tài liệu nội bộ từ nguồn được cho phép (ví dụ dữ liệu trong OSS hoặc cơ sở dữ liệu), gửi prompt đến một mô hình Qwen qua Model Studio, rồi trả các đoạn text về trình duyệt bằng SSE. Backend đặt trên ECS/ACK, khóa API được cấp riêng cho dịch vụ, không đặt trong JavaScript của trình duyệt. Tên model, endpoint và hạn mức phải xác minh trong region/workspace đang dùng.

## 2. Ba lớp giới hạn cần phân biệt

| Lớp giới hạn | Câu hỏi cần trả lời | Đơn vị/đặc điểm | Khi vượt ngưỡng |
| --- | --- | --- | --- |
| **Context window** | Một lần gọi chấp nhận bao nhiêu token từ input + phần sinh ra theo cách tính của model? | Token cho **từng request**, phụ thuộc model | Lỗi context length, bị cắt nội dung hoặc request bị từ chối |
| **Output budget** | Mô hình được phép sinh tối đa bao nhiêu token? | `max_tokens` hoặc `max_completion_tokens`, giới hạn riêng theo model | `finish_reason: "length"`, kết quả có thể bị cụt |
| **Throughput/quota** | Trong giây/phút có thể gửi bao nhiêu request và tiêu thụ bao nhiêu token? | RPS/RPM, TPS/TPM, concurrency; giới hạn theo model/account/workspace | Throttling, thường HTTP 429 |
| **Chi phí tài chính** | Chi phí input, output và tính năng phụ trong ngày/tháng là bao nhiêu? | Giá theo token/tính năng/bậc cache, tùy model và region | Chạm ngân sách nội bộ hoặc quota thanh toán; không đồng nhất với 429 |
| **Timeout** | Client/proxy chờ kết nối, token đầu tiên, dữ liệu tiếp theo, hoặc cả response bao lâu? | Giây/phút | Stream bị ngắt và có thể chỉ trả kết quả từng phần |

Các giới hạn trên có liên hệ nhưng **không thể thay thế lẫn nhau**. Streaming không tăng context window. Tăng `max_completion_tokens` không tăng RPM. Cấp thêm tiền không tự bảo đảm được nâng throughput tĩnh; phải xem chính sách cụ thể của Model Studio.

```mermaid
flowchart LR
    U["Trình duyệt"] -->|"GET /api/answer/stream hoặc POST qua backend"| B["Spring Boot / Gateway"]
    B --> A["Auth + budget token + concurrency limiter"]
    A --> R["RAG / history rút gọn"]
    R --> M["Model Studio Chat API\nstream=true"]
    M -->|"SSE chunks"| B
    B -->|"SSE delta tới client"| U
    M -->|"usage, finish reason, error"| O["Metrics, billing, trace"]
    A --> O
    B --> O
```

## 3. Streaming response: hoạt động và ngữ nghĩa

### 3.1. Streaming giải quyết vấn đề gì?

Trong chế độ **không streaming**, server đợi mô hình hoàn thành, trả một JSON chứa `choices[0].message.content`. Người dùng thường chỉ thấy nội dung khi request kết thúc.

Trong chế độ **streaming**, client gửi `"stream": true`. Model Studio dùng **Server-Sent Events (SSE)** trên kết nối HTTP tồn tại trong suốt lần sinh; mỗi sự kiện chứa một `data: {...}`, thường là mảnh text ở `choices[0].delta.content`. Client nối các mảnh theo thứ tự; kết thúc bằng `data: [DONE]`.

Có ba thời gian khác nhau:

- **TTFT (time to first token):** từ lúc phát request đến khi ứng dụng nhận được mảnh nội dung đầu tiên. Nếu model có giai đoạn reasoning hoặc chờ hàng đợi, TTFT có thể dài.
- **Thời gian hoàn thành:** từ lúc bắt đầu đến khi nhận đủ nội dung và `[DONE]`.
- **Thời gian hiển thị:** khi proxy/backend flush và trình duyệt thật sự render chunk; có thể bị kéo dài bởi buffering, mạng và UI.

SSE cho phép hiển thị sớm và có thể hủy yêu cầu khi người dùng rời trang; **không làm câu trả lời tự nhiên nhanh hơn hay rẻ hơn**. Quy tắc tính phí input/output về cơ bản giống non-streaming; nếu hủy giữa chừng, lượng output đã tạo trước khi server nhận tín hiệu hủy vẫn có thể được tính phí.

### 3.2. Cấu trúc phản hồi thường gặp

Ví dụ SSE minh họa theo OpenAI-compatible Chat API (giản lược một số field):

```text
data: {"choices":[{"delta":{"role":"assistant","content":""},"finish_reason":null}],"usage":null}

data: {"choices":[{"delta":{"content":"Xin chào"},"finish_reason":null}],"usage":null}

data: {"choices":[{"delta":{"content":" bạn!"},"finish_reason":null}],"usage":null}

data: {"choices":[{"delta":{},"finish_reason":"stop"}],"usage":null}

data: {"choices":[],"usage":{"prompt_tokens":42,"completion_tokens":18,"total_tokens":60}}

data: [DONE]
```

Đây là ví dụ về **hình dạng dữ liệu**, không phải bản ghi từ một yêu cầu thật. Các chi tiết cần xử lý:

1. Không mặc định chunk đầu đã có chữ; `delta.content` có thể trống hoặc `null`.
2. `delta` là **phần tăng thêm**, không phải toàn bộ câu trả lời từ đầu. Nối theo thứ tự nhận.
3. Khi đặt `"stream_options":{"include_usage":true}`, Model Studio trả usage ở chunk cuối trước `[DONE]`, thường có `choices: []`; nếu parser luôn gọi `choices[0]` sẽ gây lỗi hoặc bỏ sót usage.
4. `finish_reason` mang tín hiệu kết thúc: `stop` là hoàn thành bình thường; `length` nghĩa là sinh chạm giới hạn, **không được coi câu trả lời hoàn chỉnh**; `tool_calls` cần gọi công cụ rồi tiếp tục vòng hội thoại theo hợp đồng API.
5. Một số model có các phần riêng như `reasoning_content`, tool-call fragments hoặc output đa phương thức. Chỉ hiển thị cho người dùng phần nội dung được thiết kế để hiển thị; cần quy tắc xử lý riêng đối với trường khác.
6. `[DONE]` khác với chunk báo `finish_reason`. Hãy quan sát cả trạng thái kết thúc và usage; khi kết nối rớt trước `[DONE]`, kết quả là **partial**, kể cả khi đã nhận nhiều chữ.

SSE là **giao thức sự kiện theo dòng**, không đồng nghĩa mỗi TCP packet là một chunk. Production parser phải chịu được dòng bị chia/gộp, ký tự Unicode, comment, nhiều dòng `data:` trong một event và kết nối bất ngờ chấm dứt. Không tự split theo ký tự tùy ý trong mỗi lần đọc socket.

## 4. Chuẩn bị Alibaba Cloud Model Studio

1. Tạo/định vị **workspace** ở region mong muốn; kiểm tra model có được cung cấp trong region đó, chính sách xử lý dữ liệu, giá và hạn mức.
2. Lấy API key của **đúng workspace/region** và endpoint tương ứng; dùng biến môi trường hoặc trình quản lý secret của pipeline/runtime.
3. Với production, ưu tiên **workspace-dedicated domain** được hiển thị trong Model Studio; ví dụ tại Singapore: `https://{WorkspaceId}.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1`.
4. Kiểm tra ECS/ACK/Serverless có tuyến mạng, DNS, TLS egress đến endpoint. Cấu hình VPC/Security Group/NAT/proxy theo yêu cầu thực tế; không mở quyền inbound tùy tiện.
5. Không đưa API key vào frontend, query string, Git, log hoặc Docker image. Phân quyền truy cập secret và tách key giữa staging/production.

**Lưu ý:** tên miền legacy như `dashscope-intl.aliyuncs.com` có thể vẫn hoạt động, nhưng tài liệu hiện hành khuyến nghị workspace-specific endpoint. API key gắn với khu vực/loại gói tương ứng; sử dụng key sai endpoint có thể trả `401`. Danh mục model, quota và giá thay đổi theo region, vì thế tất cả giới hạn cụ thể ở phần thực hành dưới đây đều là **số ví dụ để tính toán**, không phải quota được Alibaba Cloud cam kết.

### 4.1. Kiểm thử SSE bằng curl

Đặt biến môi trường trên máy có `curl` (Bash):

```bash
# DASHSCOPE_API_KEY được môi trường/pipeline cấp qua secret manager.
# Kiểm tra biến đã tồn tại mà không in giá trị hoặc ghi key vào shell history.
: "${DASHSCOPE_API_KEY:?Cần cấp DASHSCOPE_API_KEY trước khi gọi}"
export MODEL_STUDIO_BASE_URL="https://<workspace-id>.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1"

curl --no-buffer --show-error --silent \
  "$MODEL_STUDIO_BASE_URL/chat/completions" \
  -H "Authorization: Bearer $DASHSCOPE_API_KEY" \
  -H "Content-Type: application/json" \
  -H "Accept: text/event-stream" \
  -d '{
    "model": "qwen3.5-plus",
    "messages": [
      {"role": "system", "content": "Trả lời ngắn gọn bằng tiếng Việt."},
      {"role": "user", "content": "Giải thích lợi ích của streaming trong 3 câu."}
    ],
    "stream": true,
    "stream_options": {"include_usage": true},
    "max_completion_tokens": 256
  }'
```

`curl --no-buffer` hạn chế buffering ở phía client để nhìn thấy chunk ngay khi nhận. Model `qwen3.5-plus` là **lựa chọn minh họa**, cần kiểm tra model ID, điều kiện kích hoạt và khả năng hỗ trợ `max_completion_tokens` ở region/workspace cụ thể trước khi dùng. Nếu dùng model cũ chưa hỗ trợ tham số này, kiểm tra tài liệu và thay bằng `max_tokens` phù hợp; `max_tokens` đang trong lộ trình ngừng dùng đối với nhiều tích hợp mới.

**Không chạy ví dụ với key giả rồi kết luận model hoặc region không hoạt động.** Trước khi thử, xác nhận từ bảng model của workspace rằng model đã có quyền gọi.

## 5. Đọc streaming từ Java 21

Ví dụ sau dành cho ứng dụng Java 21 có dependency `com.fasterxml.jackson.core:jackson-databind` (trong Spring Boot có thể quản lý phiên bản qua BOM). Mẫu là **client console tối thiểu**: nhận SSE, nối nội dung, lấy token usage, nhận biết response bị cắt và stream ngắt bất thường. Nó minh họa cách xử lý protocol; đối với backend phục vụ nhiều người dùng, dùng client HTTP bất đồng bộ/reactive và bộ quản lý quota ở các phần sau.

**File `ModelStudioStream.java`:**

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.Map;

public final class ModelStudioStream {
    private static final ObjectMapper JSON = new ObjectMapper();

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment variable: " + name);
        }
        return value;
    }

    public static void main(String[] args) throws Exception {
        String apiKey = requiredEnv("DASHSCOPE_API_KEY");
        String baseUrl = requiredEnv("MODEL_STUDIO_BASE_URL")
                .replaceAll("/+$", "");

        Map<String, Object> body = Map.of(
                "model", "qwen3.5-plus",
                "messages", List.of(
                        Map.of("role", "system",
                               "content", "Trả lời ngắn gọn bằng tiếng Việt."),
                        Map.of("role", "user",
                               "content", "Streaming SSE giúp trải nghiệm tốt thế nào?")
                ),
                "stream", true,
                "stream_options", Map.of("include_usage", true),
                "max_completion_tokens", 256
        );

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(10))
                .build();
        HttpRequest request = HttpRequest.newBuilder(
                        URI.create(baseUrl + "/chat/completions"))
                .timeout(Duration.ofMinutes(3))
                .header("Authorization", "Bearer " + apiKey)
                .header("Content-Type", "application/json")
                .header("Accept", "text/event-stream")
                .POST(HttpRequest.BodyPublishers.ofString(
                        JSON.writeValueAsString(body), StandardCharsets.UTF_8))
                .build();

        HttpResponse<java.io.InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        // Trạng thái HTTP >=400: xử lý riêng, không parse như SSE.
        if (response.statusCode() != 200) {
            try (var err = response.body()) {
                byte[] preview = err.readNBytes(2048);
                throw new IllegalStateException(
                        "Model Studio HTTP " + response.statusCode()
                        + ": " + new String(preview, StandardCharsets.UTF_8));
            }
        }

        boolean complete = false;
        String finishReason = null;
        StringBuilder answer = new StringBuilder();
        StringBuilder eventData = new StringBuilder();

        try (BufferedReader reader = new BufferedReader(
                new InputStreamReader(response.body(), StandardCharsets.UTF_8))) {
            String line;
            while ((line = reader.readLine()) != null) {
                if (line.startsWith("data:")) {
                    if (!eventData.isEmpty()) eventData.append('\n');
                    eventData.append(line.substring(5).stripLeading());
                    continue;
                }
                // Một dòng trống phân tách các sự kiện SSE.
                if (!line.isEmpty() || eventData.isEmpty()) continue;

                String data = eventData.toString();
                eventData.setLength(0);
                if ("[DONE]".equals(data)) {
                    complete = true;
                    break;
                }

                JsonNode chunk = JSON.readTree(data);
                if (chunk.hasNonNull("error")) {
                    throw new IllegalStateException("Upstream stream error");
                }

                JsonNode choices = chunk.path("choices");
                if (choices.isArray() && !choices.isEmpty()) {
                    JsonNode first = choices.get(0);
                    JsonNode delta = first.path("delta").path("content");
                    if (delta.isTextual()) {
                        String piece = delta.asText();
                        answer.append(piece);
                        System.out.print(piece);
                        System.out.flush();
                    }
                    JsonNode reason = first.path("finish_reason");
                    if (reason.isTextual()) finishReason = reason.asText();
                }

                JsonNode usage = chunk.path("usage");
                if (usage.isObject()) {
                    System.err.printf(
                            "%nusage: input=%d output=%d total=%d%n",
                            usage.path("prompt_tokens").asLong(),
                            usage.path("completion_tokens").asLong(),
                            usage.path("total_tokens").asLong());
                }
            }
        }

        System.out.println();
        if (!complete) {
            throw new IllegalStateException(
                    "Stream disconnected before [DONE]; result is partial");
        }
        if ("length".equals(finishReason)) {
            System.err.println("Answer truncated by output token limit");
        }
        System.err.println("Characters received: " + answer.length());
    }
}
```

**Điểm cần chú ý khi dùng mẫu:**

- `send(...ofInputStream())` nhận response và cho đọc dữ liệu dần; không dùng `BodyHandlers.ofString()` với stream nếu muốn hiển thị từng phần.
- Có thể xuất hiện `choices: []` trong chunk usage. Mẫu **kiểm tra mảng trước** khi truy cập.
- Trong thực tế, parser SSE nên dùng thư viện đã được kiểm chứng và hỗ trợ đầy đủ chuẩn SSE. Mẫu trên xử lý sự kiện `data:` cơ bản của Model Studio; không thực hiện tự động reconnect hoặc `event:`/`id:`.
- Với `tool_calls`, cần ghép các mảnh argument thành JSON hợp lệ, xác thực tool/arguments, rồi thực hiện một vòng gọi mới; **không** coi mảnh JSON chưa hoàn thành là lệnh có thể chạy.
- Timeout tổng là 3 phút để giới hạn demo; hệ thống production cần tách timeout kết nối, **thời gian chờ chunk đầu**, timeout không có chunk mới và deadline toàn yêu cầu.
- Nếu client ngắt trước `[DONE]`, output đang hiển thị là **partial**. Hủy request upstream khi người dùng không còn tiêu thụ stream; tránh chạy mô hình vô ích. Dù đã hủy, usage chunk cuối có thể không đến nên chi phí cần đối soát bằng số liệu provider.

### 5.1. Streaming từ Spring Boot sang trình duyệt

Đối với hệ thống Java sản xuất, bố trí **backend làm cổng SSE**:

```text
Browser EventSource/fetch stream
   |  HTTPS, auth người dùng, correlation ID
   v
Spring Boot endpoint /api/answers/stream
   |  gọi Model Studio bằng WebClient/HTTP async, gắn API key phía server
   v
Model Studio stream=true -> parse delta/finish/usage
   |  gửi text delta tới client, ghi usage và metric nội bộ
   v
Browser cập nhật nội dung từng đoạn
```

Nếu dùng Spring WebFlux, trả `Flux<ServerSentEvent<?>>` với `produces = text/event-stream`, ưu tiên xử lý bất đồng bộ. Nếu dùng Spring MVC, có thể dùng `SseEmitter` nhưng phải xử lý thread pool, flush, timeout và hủy. **Không khởi tạo một thread chờ cho mỗi người dùng mà không giới hạn số lượng**.

**Khác biệt EventSource:** `EventSource` native chỉ dùng HTTP GET và không gửi request body tùy ý; nếu prompt lớn, cần `fetch()` + đọc stream qua POST, hoặc tạo một session ID qua POST rồi mở EventSource GET tới session. Không đặt prompt chứa dữ liệu nhạy cảm hoặc API key vào query string. Nếu dùng proxy như NGINX/Ingress, kiểm tra `proxy_buffering`, read timeout, compression buffering và keepalive. Khi browser mất kết nối, backend phải hủy subscription/call upstream và ghi nhận `cancelled`.

Để tránh lỗi XSS/hiển thị không an toàn, mặc định render từng `delta.content` như **text**, chỉ render Markdown đã được sanitize theo chính sách ứng dụng.

## 6. Thiết kế token budget cho từng lần gọi

### 6.1. Token không bằng số ký tự

Token là đơn vị tokenizer của từng model. Một tiếng Việt có dấu, mã nguồn, emoji hoặc JSON có thể phân mảnh khác nhau; công thức `4 ký tự = 1 token` chỉ là ước lượng thô cho vài trường hợp, không phải bảo đảm. Muốn quản lý ngân sách chắc chắn:

1. Dùng tokenizer/công cụ đếm token tương thích model khi có; test với tiếng Việt, JSON, bảng và input thực tế.
2. Nếu không đếm chính xác trước request, dành **margin** bảo thủ và đối soát bằng `usage.prompt_tokens` cuối cuộc gọi.
3. Cộng cả **system/developer instructions, lịch sử chat, RAG chunks, metadata, tool schema/arguments, hình ảnh/âm thanh nếu có**. Không đếm riêng câu hỏi cuối.
4. Tách giới hạn **context window**, **input maximum**, **output maximum**, và giới hạn của tham số như `max_completion_tokens`; mỗi model có thể có quy tắc khác.
5. Đối với model reasoning, token dành cho quá trình suy luận có thể nằm trong ngân sách completion hoặc bị tính phí theo quy tắc model; kiểm tra `usage` và tài liệu tương ứng. `max_completion_tokens` (nếu model hỗ trợ) giới hạn tổng completion phù hợp hơn cho ứng dụng mới.

### 6.2. Công thức kiểm soát

Đặt:

- `W`: context window của model được chọn.
- `I`: token input ước lượng (system + messages + history + RAG + tools).
- `O`: token output cần dành.
- `M`: margin để xử lý sai số đếm token và overhead giao thức.

Điều kiện an toàn cơ bản:

```text
I + O + M <= W
O <= output_limit_cua_model
I <= input_limit_cua_model (nếu model có giới hạn riêng)
```

Nên có một **ngân sách ứng dụng** riêng nhỏ hơn trần nhà cung cấp, để kiểm soát chi phí và giữ latency. Ví dụ giả định có `W=8192` token, lịch sử `4600`, RAG `2400`, hệ thống/câu hỏi `500`, dự trù output `1200`, margin `300`:

```text
I = 4600 + 2400 + 500 = 7500
I + O + M = 7500 + 1200 + 300 = 9000 > 8192
Thiếu ít nhất 808 token.
```

Một chiến lược là giới hạn RAG còn `1400` token và rút gọn lịch sử còn `4200`:

```text
I_moi = 4200 + 1400 + 500 = 6100
I_moi + O + M = 6100 + 1200 + 300 = 7600 <= 8192
Du dia 592 token.
```

Đây là **bài tính minh họa**, không tuyên bố một model Qwen cụ thể có context `8192`. Khi chọn model thật, lấy context/input/output limits từ trang thông tin model của đúng region, rồi dùng tokenizer/usage để hiệu chỉnh.

### 6.3. Phân bổ ngân sách chat và RAG

Một thiết kế đơn giản và có thể kiểm thử:

| Thành phần | Cách phân bổ | Khi vượt |
| --- | --- | --- |
| System & safety instructions | Bảo toàn phần cốt lõi, đo token và version prompt | Loại lặp lại hoặc prompt phụ, không bỏ nguyên tắc bảo mật |
| Câu hỏi hiện tại | Giữ đủ ngữ cảnh để trả lời chính xác | Từ chối/đề nghị chia nhỏ nếu dài bất thường |
| Chat history | Giữ các lượt gần, tóm tắt các lượt cũ có kiểm chứng | Tóm tắt, nhưng giữ facts và quyết định còn hiệu lực |
| RAG passages | Top-k theo relevance, trần token/chunk và trần tổng | Loại đoạn ít liên quan, trùng lặp; giữ citation/source ID |
| Tool definitions/results | Chỉ cho tool hợp lệ, rút gọn result và page | Giới hạn kết quả, chuẩn hóa fields |
| Output | Giới hạn theo task và UI (ví dụ 300–1000 token) | Nếu `finish_reason=length`, cung cấp cơ chế “tiếp tục” an toàn |
| Margin | Một phần dự trữ theo sai số thực nghiệm | Giữ trước khi gửi, không dùng hết theo cảm tính |

**Chống prompt injection:** dữ liệu RAG/tool output là nội dung không đáng tin; không cho tài liệu truy xuất thay đổi role/system instruction, không thực thi lệnh từ model khi thiếu xác thực tool call và authorization. Cắt context không được làm mất nguồn dẫn hoặc giới hạn quyền tài liệu.

### 6.4. Đọc usage và kiểm soát chi phí

Trong OpenAI-compatible streaming, gửi:

```json
{
  "stream": true,
  "stream_options": {
    "include_usage": true
  }
}
```

Khi stream hoàn tất, lưu:

- `prompt_tokens`, `completion_tokens`, `total_tokens` (khi API cung cấp).
- Thành phần chi tiết như cached/reasoning tokens nếu model/API trả, nhưng **không suy diễn có đủ ở mọi model**.
- `finish_reason` và trạng thái kết thúc: `complete`, `truncated`, `cancelled`, `failed`, `unknown_usage`.
- `model`, region/workspace, release, user/tenant **đã pseudonymize**, request ID và duration.

Ước lượng chi phí dựa trên bảng giá **thực tế của model/region/tính năng**:

```text
cost_estimate =
  input_tokens * input_unit_price
  + output_tokens * output_unit_price
  + optional_feature_cost
```

Giá có thể khác nhau giữa token cache hit/miss, reasoning, batch, modality và nhà cung cấp. Đừng gán `total_tokens * một đơn giá` nếu các nhóm token bị tính phí khác nhau. Với luồng bị hủy trước khi có `usage`, lưu trạng thái **chưa đối soát** và ước lượng sơ bộ; không ghi usage=0.

## 7. Giới hạn lời gọi: RPM, TPM, RPS, TPS và đồng thời

### 7.1. Rate limit trên Model Studio

Model Studio có thể xét:

- **RPM:** số request mỗi phút.
- **TPM:** tổng input + output token mỗi phút theo quy tắc model/quota.
- **RPS/TPS:** giới hạn theo giây hoặc các đợt request dồn dập. Không đủ để chỉ chia RPM cho 60 rồi bắn một burst lớn.
- **Mức tăng đột ngột (traffic burst):** request tăng từ ít lên nhiều trong thời gian rất ngắn có thể bị bảo vệ dù chưa chạm quota phút.
- **Concurrency/đường truyền:** nhiều streaming connection tồn tại lâu, chiếm file descriptor, connection pool, bộ nhớ và worker trên backend.

Theo tài liệu Model Studio cập nhật cuối tháng 11/2026, rate limit của các model được tính gộp **theo tài khoản chính và model**, tổng request qua nhiều API key/RAM user/workspace; một số workspace có thể có cấu hình riêng. Một số model dùng **dynamic/soft TPM limit** theo mức sử dụng và tài nguyên còn trống, các model/region khác dùng quota tĩnh. **Không có một RPM/TPM cố định dùng chung cho mọi Qwen**.

Khi vượt giới hạn, thường nhận **HTTP 429**, với mã con giúp xác định nguyên nhân:

| Tình huống | Gợi ý mã/triệu chứng | Hướng xử lý |
| --- | --- | --- |
| Hết RPM/RPS | `Throttling.RateQuota`, request-rate exceeded | Giảm tần suất, chia đều request, giới hạn concurrency |
| Hết TPM/TPS | `Throttling.AllocationQuota`, allocated quota exceeded | Giảm input/output, chọn model phù hợp, chặn ở budgeter |
| Burst tăng quá nhanh | `Throttling.BurstRate` | Tăng tải từ từ, queue, smoothing; cân nhắc server-side queue hỗ trợ |
| Provider thiếu tài nguyên tạm thời | `Throttling.ResourceExhausted` / `ServiceOverloaded` ở một số model dynamic | Retry có jitter trong deadline; không giả định quota của account đã hết |
| Vượt context | `context_length_exceeded` hoặc invalid parameter | Rút input, giảm max output; **không retry cùng payload** |
| Hết quota thanh toán/gói | Có thể trả 403 hoặc mã khác theo account | Kiểm tra billing/quota; không coi mọi lỗi là 429 |

Mã cụ thể thay đổi theo API/model. Với HTTP 429, phân tích response code và message trả về, không chọn giải pháp theo status code một cách máy móc.

### 7.2. Tính công suất lý thuyết

**Ví dụ giả định** model có hạn mức `RPM=120` và `TPM=60.000`. Trung bình mỗi request dùng 1800 input + 600 output = `2400` token. Công suất theo token:

```text
TPM_capacity = floor(60000 / 2400) = 25 requests/phút
RPM_capacity = 120 requests/phút
Throughput_upper_bound = min(25, 120) = 25 requests/phút
```

Đây chỉ là trần ước tính với token trung bình không đổi. Để có khoảng trống cho variance và burst, có thể đặt **mục tiêu nội bộ 70–80%** trần đo được, sau đó tăng/giảm theo thực nghiệm. Với 75%, mục tiêu khởi đầu là khoảng `18–19 request/phút`; nếu nhiều yêu cầu streaming dài, limit concurrency/backend có thể thấp hơn.

### 7.3. Giới hạn trước khi gọi thay vì chờ 429

Một kiến trúc production nên có:

1. **Rate limiter theo account + model/region**; không chỉ theo API key của từng Pod. Khi ACK có nhiều replica/HPA, cần một bộ điều phối quota dùng chung (ví dụ Redis với thao tác atomic, gateway chuyên dụng hoặc một service điều phối).
2. **Token reservation:** trước request, ước lượng `input_tokens + reserved_output_tokens`; chỉ nhận request nếu còn hạn mức tạm. Khi nhận usage thật, đối soát phần chênh và giải phóng phần đã giữ dư theo quy tắc limiter.
3. **Concurrency semaphore:** hạn chế số SSE đang mở, không để request dài độc chiếm connection/CPU/memory của service.
4. **Bounded queue + deadline:** nếu quá tải, xếp hàng có giới hạn và trả lỗi rõ ràng khi không thể phục vụ trong SLO; queue vô hạn chỉ chuyển 429 thành timeout/OOM.
5. **Fairness:** phân quota theo tenant/user, ưu tiên công việc tương tác; batch/background chạy ở lane riêng để không chặn chat.
6. **Circuit breaker + fallback:** khi provider liên tục lỗi, ngừng dồn request, trả thông báo có kiểm soát hoặc dùng model đã được kiểm chứng tương đương về dữ liệu/chính sách.

```mermaid
flowchart TD
  A["Request mới"] --> B{"Được phép theo user/tenant?"}
  B -->|Không| C["429/403 nội bộ theo policy"]
  B -->|Có| D["Đếm/ước lượng input token"]
  D --> E{"Context và output budget hợp lệ?"}
  E -->|Không| F["Rút gọn lịch sử/RAG hoặc trả 422"]
  E -->|Có| G{"Rate limit, token quota và concurrency còn chỗ?"}
  G -->|Không| H["Queue có deadline hoặc 429 + Retry-After"]
  G -->|Có| I["Reserve token và gọi Model Studio"]
  I --> J["Stream delta; xử lý cancel/finish/usage"]
  J --> K["Reconcile token + metrics + giải phóng slot"]
```

**Pseudo-code độc lập framework:**

```java
// Pseudocode minh họa cơ chế; không phải class Java triển khai đầy đủ.
Budget b = estimateTokens(messages, desiredCompletion);
if (b.input() + b.output() + safetyMargin > model.contextWindow()) {
    throw new ContextBudgetExceeded();
}

Permit p = quota.reserve(
    accountId, modelId,
    1 /* request */, b.input() + b.output(),
    deadline
);
try {
    streamModelAndForwardChunks();
    quota.reconcile(p, providerUsageOrConservativeEstimate());
} finally {
    quota.releaseConcurrencySlot(p);
}
```

Đừng coi reservation là số token tính phí cuối. Với stream bị hủy hoặc mất mạng, số token sinh thực tế có thể không biết ngay; tạm tính theo cách bảo thủ và đối soát bằng monitoring/billing sau.

## 8. Retry, timeout và backpressure trong streaming

### 8.1. Phân biệt lỗi trước và sau khi đã gửi chữ cho người dùng

| Thời điểm lỗi | Có thể làm gì? | Vì sao |
| --- | --- | --- |
| HTTP 429/503 **trước chunk đầu** | Retry giới hạn số lần, exponential backoff + jitter, tôn trọng `Retry-After` nếu có | Người dùng chưa thấy nội dung; vẫn phải kiểm soát chi phí và khả năng duplicate |
| Lỗi mạng **sau khi đã gửi một phần** | Đánh dấu partial và cho người dùng chủ động “thử lại/tiếp tục”; không âm thầm replay | Retry có thể sinh câu khác, lặp text hoặc phát sinh tính phí lần hai |
| HTTP 400/context exceeded | Sửa prompt/budget/parameter; không retry cùng payload | Đây là lỗi logic yêu cầu |
| HTTP 401/403 | Kiểm tra key, region, quyền/billing | Retry liên tục không sửa được quyền |
| Người dùng hủy stream | Hủy subscription và upstream, release slot, ghi cancelled | Tránh tốn tài nguyên; server có thể đã tạo một phần output |
| Model trả `finish_reason=length` | Cảnh báo kết quả bị cắt; nếu cần, thực hiện yêu cầu tiếp nối có ngữ cảnh và trần token rõ ràng | `[DONE]` về giao thức không đồng nghĩa câu trả lời đủ ý |

Áp dụng *exponential backoff with jitter*, ví dụ `delay = min(cap, base * 2^attempt) + random_jitter`, số lần retry nhỏ và tính vào **deadline toàn request**. Tránh nhiều replica cùng retry ngay một thời điểm (retry storm). Đối với tải burst, Model Studio có hỗ trợ header `X-DashScope-Wait-Timeout` ở một số trường hợp; tính năng này chỉ áp dụng cho hạn chế tăng trưởng đột biến theo tài liệu, **không thay quota RPM/TPM**, và tăng thời gian chờ ban đầu.

### 8.2. Timeout cần được chia theo giai đoạn

Một request streaming có thể mất 30–120 giây trong khi được sinh bình thường. Thiết kế timeouts độc lập:

- **Connect timeout:** thời gian tạo TCP/TLS.
- **Response header / first token timeout:** thời gian chờ backend/provider bắt đầu phát; ghi TTFT riêng.
- **Idle timeout:** khoảng tối đa không nhận event; cần xét giai đoạn reasoning và tính năng heartbeat hợp lệ.
- **Overall deadline:** tổng thời gian được phép giữ yêu cầu tính từ thời điểm nhận request.
- **Browser/proxy idle timeout:** phải lớn hơn khoảng idle hợp lệ hoặc có heartbeat/keepalive được kiểm soát.

`read timeout=10s` áp dụng máy móc có thể làm rớt stream hoàn toàn hợp lệ; nhưng `timeout=∞` lại giữ tài nguyên vô hạn khi đường truyền chết. Phân loại nguyên nhân để tối ưu.

### 8.3. Backpressure và consumer chậm

Nếu model phát nhanh hơn UI đọc/đường truyền tới client, backend có thể tích tụ dữ liệu. Bảo vệ bằng:

- Streaming reactive, không gom toàn bộ response vào một `String` trước khi trả cho browser.
- Giới hạn số chunk/buffer tối đa và hàng đợi per-request; dùng tín hiệu hủy khi consumer mất kết nối.
- Giảm tần suất cập nhật DOM bằng cách gom các mảnh nhỏ tại UI (ví dụ mỗi 30–50 ms) để tránh re-render quá nhiều lần; không thay đổi thứ tự nội dung.
- Phân biệt **SSE từ Model Studio** và **SSE ra trình duyệt**: backend có thể gửi event chuẩn hóa riêng (`delta`, `done`, `error`) nhưng phải công bố contract rõ, và không lộ raw request/secret.
- Bảo đảm reverse proxy và gateway **không buffer** toàn bộ response rồi mới flush.

## 9. Vận hành trên ECS, ACK, OSS và các dịch vụ Alibaba Cloud

Đưa streaming vào ứng dụng production không chỉ cần một lời gọi `curl`:

| Thành phần | Vai trò và kiểm tra |
| --- | --- |
| **ECS/ACK** | CPU/memory/network, HPA và số request đang mở; đảm bảo shutdown/drain đúng với SSE |
| **Model Studio** | Model/region/workspace, API key, streaming semantics, RPM/TPM, giá, quota và cảnh báo |
| **VPC/Security Group/NAT** | Đường egress TLS đến endpoint; DNS, proxy, thời gian kết nối, kiểm soát IP/truy cập |
| **OSS hoặc database nguồn RAG** | Lưu/truy xuất tài liệu trong phạm vi quyền người dùng; rút gọn chunk trước khi tính token |
| **RAM/KMS/Secret management** | Giữ API key và cấu hình nhạy cảm ngoài image/log/client; hạn chế người/Pod được đọc |
| **SLS/CloudMonitor/ARMS** | Ghi metric, log và trace, điều tra 429, timeout, latency, token usage và chi phí |
| **Queue (nếu cần)** | Dời tác vụ không tương tác để hấp thụ burst; có deadline và chính sách hủy |

Không có một mẫu quota duy nhất cho cả account: tổng tải các workspace/API key có thể ảnh hưởng nhau. Khi ứng dụng scale-out bằng ACK HPA, **quota Model Studio không tự tăng tương ứng số Pod**.

### 9.1. Các metric nên đo theo request và theo model

| Metric | Ý nghĩa |
| --- | --- |
| `model_request_count{status,model}` | Thành công, 429, 4xx, 5xx, cancelled, partial |
| `ttft_seconds` p50/p95/p99 | Trải nghiệm trước chunk nội dung đầu tiên |
| `generation_total_seconds` p50/p95/p99 | Thời gian đến `[DONE]` hoặc kết thúc bất thường |
| `input_tokens`, `output_tokens`, `unknown_usage_count` | Token thực tế, chi phí và khả năng đối soát |
| `output_tokens_per_second` | Tốc độ sinh quan sát được sau token đầu |
| `stream_active_connections`, `stream_buffer_bytes` | Áp lực connection, memory và backpressure |
| `retry_count`, `429_rate`, `queue_wait_seconds` | Quota/đột biến tải hoặc policy retry |
| `finish_reason_length_count` | Tỷ lệ câu trả lời bị cắt |
| `cost_estimate_by_model` | Chi phí theo model/tenant/application và budget tháng |

Đối với logging: lưu request ID, status, model, region và độ dài/usage; **không log prompt, toàn bộ câu trả lời, key hoặc thông tin người dùng nhạy cảm** theo mặc định. Traces được đặt tên ổn định, giới hạn cardinality labels; user/tenant ID cần pseudonymize hoặc không xuất nếu không cần.

### 9.2. Graceful shutdown với stream đang mở

Khi triển khai rolling update trên ACK, Pod có thể nhận `SIGTERM` khi đang trả SSE. Thiết kế readiness chuyển sang trạng thái không nhận request mới, cho stream đang chạy một khoảng **grace period có giới hạn**, sau đó hủy upstream và trả event/thông báo partial nếu còn kết nối. Thời gian `terminationGracePeriodSeconds`, proxy timeout và deadline request phải phối hợp để tránh mất kết quả mà không rõ nguyên nhân.

## 10. Bài thực hành: endpoint chat streaming có giới hạn token

**Bối cảnh:** một service Spring Boot Java 21 chạy trên ECS hoặc ACK, truy vấn Model Studio bằng key của workspace Singapore. Đây là tình huống mẫu; có thể dùng region khác nếu đúng endpoint/key. Số quota trong bài là giả định.

**Phần A — xác minh streaming:**

1. Gửi request thử bằng `curl --no-buffer` với `stream=true`, `stream_options.include_usage=true`.
2. Quan sát `delta.content` trong ít nhất hai chunk, chunk usage (nếu có) và `[DONE]`.
3. Ghi `TTFT`, thời gian hoàn thành, `prompt_tokens` và `completion_tokens`; so sánh với chế độ non-streaming cùng prompt nhưng tránh kết luận nếu số lần chạy quá ít.
4. Ngắt client giữa dòng, chứng minh ứng dụng đánh dấu `partial/cancelled` và không ghi usage=0.

**Phần B — token budget:**

1. Giả lập model có context `8192`, output `1200`, safety margin `300` và nguồn RAG dài.
2. Xây hàm đếm/ước lượng input; rút bớt lịch sử và RAG cho đến khi `input + output + margin <= 8192`.
3. Nếu model trả `finish_reason=length`, UI hiển thị cảnh báo và hành động tiếp tục theo ý người dùng.
4. Lưu token usage thực tế (nếu có) để đánh giá sai số ước lượng qua 20 request.

**Phần C — giới hạn tải:**

1. Giả lập quota `RPM=120`, `TPM=60000`; mức trung bình `2400` token/request. Chứng minh token là nút thắt ở khoảng `25 request/phút`.
2. Thêm semaphore concurrency, token reservation và hàng đợi có giới hạn; chạy 50 request đồng thời trong staging.
3. Giả lập HTTP 429 để kiểm tra exponential backoff + jitter, `Retry-After` và deadline. Tạo lỗi sau chunk đầu để xác minh **không tự retry**.
4. Scale backend từ một lên hai replica; xác nhận giới hạn dùng chung hoặc giả lập Redis/limiter phân tán tránh nhân đôi quota.
5. Ghi metric TTFT, p95 latency, token/request, queue wait, lỗi 429/5xx, số stream bị hủy và chi phí ước tính.

**Tiêu chí nghiệm thu:** cùng một yêu cầu cho thấy được text streaming đến trình duyệt, có trạng thái hoàn thành rõ; usage cuối và token budget được ghi có kiểm chứng; không truyền API key tới trình duyệt; lỗi context không bị retry vô hạn; 429 được kiểm soát bằng limiter/retry có deadline; các Pod không vượt quota giả định khi scale-out. Nếu chưa có tài khoản Model Studio, phần parser có thể kiểm thử bằng bản ghi SSE mô phỏng và phần rate limiter bằng stub trả lỗi có chủ đích.

## 11. Lỗi thường gặp và cách khắc phục

| Lỗi | Nguyên nhân phổ biến | Hướng kiểm tra |
| --- | --- | --- |
| Client chỉ thấy toàn bộ câu trả lời sau cùng | `stream` chưa bật, body bị buffer trong backend/nginx, không flush | Kiểm tra raw SSE qua `curl --no-buffer`; `text/event-stream`, proxy/Ingress config |
| `IndexOutOfBounds` khi đọc chunk cuối | Parser luôn truy cập `choices[0]`; chunk usage có `choices: []` | Kiểm tra mảng trước khi đọc delta, xử lý usage riêng |
| Đã thấy câu trả lời nhưng không có usage | Quên `stream_options.include_usage` hoặc stream ngắt | Bật include_usage; ghi `unknown_usage` nếu chưa có final chunk |
| Nội dung lặp sau lỗi mạng | Tự retry sau khi đã forward một phần text | Dừng auto retry, đánh dấu partial và yêu cầu thao tác rõ từ người dùng |
| `finish_reason=length` | Output budget quá nhỏ, reasoning ăn budget hoặc prompt quá dài | Kiểm tra model output limit, context và chính sách tiếp nối |
| `context_length_exceeded` | History/RAG/tools vượt context/input limit | Đếm token, rút gọn tài liệu, tóm tắt hội thoại, dành output margin |
| `429` dù RPM vẫn dưới giới hạn | TPM/TPS, burst, concurrency, account khác cùng dùng quota | Đối chiếu error code, monitoring theo model/account và tốc độ tức thời |
| `401` sau khi đổi domain | Key không thuộc workspace/region/plan tương ứng | Xác minh API host và key từ cùng workspace/billing plan |
| `403` do quota thanh toán | Free quota/billing/quyền đã hết hoặc thiếu | Kiểm tra billing/permission, không tự động tăng retry |
| Stream bị ngắt tại 60 giây | Proxy, load balancer, idle timeout, client disconnect | Tracing qua từng hop, phân biệt first-byte và idle timeout |
| RAM backend tăng theo concurrent streams | Buffer hết câu trả lời, queue vô hạn, nhiều connection không hủy | Áp backpressure, bounded queue và cancellation |
| Chi phí vượt dự tính | RAG dài, output không chặn, retry trùng, model mạnh cho tác vụ đơn giản | Giám sát input/output token, giới hạn ngân sách và so sánh model phù hợp |

## Tài liệu tham khảo chính thức

- [Alibaba Cloud Model Studio — Streaming output](https://www.alibabacloud.com/help/en/model-studio/stream): SSE, `stream`, `include_usage` và cách tính phí streaming.
- [Model Studio — OpenAI-compatible Chat API](https://www.alibabacloud.com/help/en/model-studio/qwen-api-via-openai-chat-completions): request parameters, `max_tokens`/`max_completion_tokens` và schema response.
- [Model Studio — Base URL overview](https://www.alibabacloud.com/help/en/model-studio/base-url): endpoint theo region, workspace-dedicated domain và phân loại API key.
- [Model Studio — Rate limiting](https://www.alibabacloud.com/help/en/model-studio/rate-limit): quota RPM/TPM, hạn mức động/tĩnh, account-level enforcement và mã lỗi.
- [Model Studio — Best practices for handling rate limiting](https://www.alibabacloud.com/help/en/model-studio/rate-limiting-best-practices): giới hạn burst, token bucket, semaphore, queue và retry.
- [Model Studio — Error codes](https://www.alibabacloud.com/help/en/model-studio/error-code): `429`, `context_length_exceeded`, `401`, `403` và xử lý sai tham số.
- [Model Studio — Model usage](https://www.alibabacloud.com/help/en/model-studio/model-usage-statistics): theo dõi usage, chi phí và lượng token.
- [MDN — Using server-sent events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events): xử lý sự kiện SSE trên trình duyệt.

**Ghi nhớ khi áp dụng:** ví dụ được viết theo tài liệu Model Studio tra cứu đến **29/11/2026**. Trước khi triển khai thật, xem lại model list, region, context/output limits, rate limit và bảng giá đang có hiệu lực trong chính workspace của mình.

