# Tham số không được hỗ trợ hoặc không thể kết hợp

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt tùy chọn chung của Spring AI với tùy chọn riêng của provider hoặc model.
- Nhận diện các trường hợp tham số bị từ chối, bị bỏ qua hoặc được ánh xạ khác với mong đợi.
- Phân tích các tổ hợp options không tương thích theo capability của model và endpoint.
- Xây dựng policy để kiểm tra options trước khi gửi request.
- Chọn cách xử lý phù hợp: từ chối, điều chỉnh có kiểm soát hoặc dùng fallback.
- Kiểm thử và quan sát lỗi cấu hình options trong ứng dụng Spring Boot.

## 1. Vì sao một tham số có thể không được hỗ trợ?

Spring AI cung cấp abstraction để ứng dụng làm việc với nhiều nhà cung cấp mô hình. Tuy nhiên, các model và endpoint không có cùng khả năng. Một tham số có thể tồn tại trong API chung hoặc trong lớp options của một provider nhưng model đích không hiểu hoặc không chấp nhận tham số đó.

Ví dụ, ứng dụng có thể muốn đặt `temperature`, `topP`, giới hạn output token, stop sequence, seed, response format hoặc tool choice. Khả năng thực tế phụ thuộc vào:

- Provider và phiên bản API.
- Model hoặc deployment cụ thể.
- Endpoint đang được gọi, chẳng hạn chat completion hay một API sinh nội dung khác.
- Adapter và phiên bản Spring AI dùng để chuyển đổi request.
- Gateway hoặc proxy đứng giữa ứng dụng và model.

Vì vậy, việc một options builder có phương thức tương ứng không bảo đảm mọi model đều hỗ trợ tham số đó. API Java có thể cho phép biểu diễn một giá trị, nhưng endpoint cuối cùng vẫn có thể từ chối hoặc bỏ qua nó.

## 2. Phân biệt ba tình huống thường gặp

Khi một tham số không hoạt động, cần xác định nó thuộc trường hợp nào:

| Tình huống | Biểu hiện | Ý nghĩa |
| --- | --- | --- |
| Không được adapter hỗ trợ | Không có API hoặc không thể ánh xạ tham số sang request của provider. | Ứng dụng cần dùng API khác, phiên bản khác hoặc bỏ tham số đó. |
| Provider/model từ chối | Request trả lỗi validation, thường là lỗi HTTP 4xx hoặc lỗi tương đương. | Tổ hợp hoặc giá trị không hợp lệ đối với endpoint/model đích. |
| Provider/model bỏ qua hoặc diễn giải khác | Request thành công nhưng hành vi không thay đổi như mong đợi. | Tham số có thể bị bỏ qua, được thay thế bằng default hoặc có semantics khác. |

Ba trường hợp này cần cách xử lý khác nhau. Nếu endpoint từ chối một tham số, cần sửa request hoặc chọn model phù hợp. Nếu endpoint im lặng bỏ qua, cần kiểm tra khả năng thực tế bằng tài liệu, response metadata và thử nghiệm có kiểm soát. Không nên coi HTTP 200 là bằng chứng mọi options đều được áp dụng.

## 3. Options chung và options riêng của provider

Spring AI có các kiểu trừu tượng như `ChatOptions` để biểu diễn một số tham số sinh thường gặp. Mỗi tích hợp provider cũng có thể cung cấp lớp options riêng với nhiều trường đặc thù hơn.

| Nhóm | Ví dụ | Lưu ý |
| --- | --- | --- |
| Tham số thường gặp | Temperature, top-p, giới hạn output token. | Tên và phạm vi có thể khác nhau giữa API. |
| Tham số đặc thù | Top-k, seed, penalties, log probabilities hoặc metadata riêng. | Không phải provider nào cũng có khái niệm tương đương. |
| Điều khiển response | JSON mode, JSON schema, stop sequence. | Có thể phụ thuộc model, endpoint và chế độ sinh. |
| Điều khiển tương tác | Streaming, tool calling, tool choice. | Có thể có giới hạn khi kết hợp với response format hoặc modality. |
| Đa phương thức | Image, audio hoặc các content part khác. | Phụ thuộc model và endpoint; không suy ra từ hỗ trợ chat văn bản. |

Khi viết service có khả năng chuyển provider, nên ưu tiên abstraction chung cho các tham số thực sự cần dùng chung. Khi cần một tính năng riêng, hãy cô lập phần cấu hình trong adapter hoặc policy của provider thay vì giả định mọi model đều hiểu cùng một trường.

Ví dụ, `OpenAiChatOptions` thuộc OpenAI integration. Một provider khác có thể có kiểu options riêng và không hỗ trợ cùng tập trường. Tên package, phương thức builder và cách ánh xạ có thể thay đổi theo phiên bản Spring AI.

## 4. Các ví dụ về tham số không được hỗ trợ

### Temperature hoặc top-p

Một số model cho phép điều chỉnh temperature và top-p; một số model chuyên biệt có thể cố định hoặc giới hạn một trong hai tham số. Có endpoint chỉ chấp nhận một tập giá trị nhất định. Khi ứng dụng gửi giá trị ngoài phạm vi, provider có thể trả lỗi; ở trường hợp khác, adapter hoặc gateway có thể bỏ qua.

Không nên mặc định rằng `temperature: 0` là hợp lệ với mọi model hoặc rằng mọi model đều hỗ trợ top-p. Kiểm tra giới hạn theo tài liệu model đích.

### Giới hạn output token

Tên và ý nghĩa của giới hạn token có thể khác nhau giữa các API hoặc phiên bản. Một số endpoint dùng trường giới hạn token đầu ra riêng; một số endpoint cũ dùng tên khác. Nếu gửi trường không được hỗ trợ, provider có thể từ chối hoặc bỏ qua.

Ngoài ra, giới hạn đầu ra còn phụ thuộc context window, quota và giới hạn riêng của model. Giá trị hợp lệ về kiểu dữ liệu vẫn có thể vượt giới hạn dịch vụ.

### Seed, penalties và log probabilities

Các tham số này không phải tính năng phổ quát. Một model có thể hỗ trợ seed hoặc log probabilities trong một endpoint, nhưng model khác cùng provider không hỗ trợ. Việc có field trong lớp options cũng không bảo đảm endpoint tương ứng sử dụng nó.

### JSON mode và JSON schema

Structured output có thể được thực hiện bằng prompt, JSON mode hoặc JSON schema. Những cơ chế này khác nhau về mức độ ràng buộc. Model hoặc endpoint có thể chỉ hỗ trợ một dạng, hoặc chỉ hỗ trợ schema ở một tập con nhất định. Nếu ứng dụng yêu cầu schema mà endpoint không hiểu, request có thể bị từ chối hoặc đầu ra không đạt cấu trúc mong đợi.

### Streaming

Một model có thể hỗ trợ sinh văn bản đồng bộ nhưng không hỗ trợ streaming ở endpoint đang dùng. Một gateway cũng có thể buffer response, khiến client không nhận được chunk ngay cả khi backend hỗ trợ SSE. Cần xác minh cả model, endpoint và tuyến mạng.

## 5. Tổ hợp tham số không thể kết hợp

Một số tùy chọn hợp lệ khi đứng riêng nhưng không hợp lệ khi dùng cùng nhau. Quy tắc này phụ thuộc provider và model, nên không có một danh sách cấm chung cho mọi Spring AI integration.

Các ví dụ cần kiểm tra:

| Tổ hợp | Vì sao có thể xung đột | Việc cần xác minh |
| --- | --- | --- |
| Hai trường giới hạn output token khác thế hệ API | Endpoint có thể chỉ chấp nhận một trường giới hạn hoặc coi chúng là xung đột. | Tên trường đúng theo API/model và phiên bản adapter. |
| JSON schema và tool calling | Một số model/endpoint giới hạn việc yêu cầu schema đồng thời với tool call. | Endpoint có hỗ trợ cả hai trong cùng request hay không. |
| Streaming và structured output | Một số chế độ stream không phát hoặc không đảm bảo response theo schema như chế độ đồng bộ. | Schema chunk, cách kết thúc stream và khả năng validate sau khi ghép. |
| Tool choice bắt buộc nhưng không khai báo tool | Request yêu cầu gọi một tool không có trong danh sách. | Tên tool và danh sách tool được gửi có nhất quán không. |
| Modality không phù hợp với model | Prompt chứa ảnh hoặc audio nhưng model chỉ nhận văn bản. | Model ID, content type và endpoint đa phương thức. |
| Tham số sampling bị giới hạn cùng lúc | Model có thể cố định temperature hoặc không cho phép kết hợp một số tham số. | Quy tắc cụ thể của model, không suy rộng từ model khác. |

Đây là các tình huống minh họa, không phải khẳng định rằng mọi provider đều cấm những tổ hợp này. Trước khi áp dụng, hãy xác nhận tài liệu của model đích và kiểm thử request thực tế.

## 6. Mô tả capability theo model

Một ứng dụng hỗ trợ nhiều model nên có thông tin capability cho từng model đã được phê duyệt. Không nên chỉ lưu tên model và endpoint rồi để mọi service tự suy đoán tính năng.

Một capability profile có thể mô tả:

- Model ID và provider.
- Endpoint/API version.
- Các tham số được hỗ trợ cùng miền giá trị.
- Khả năng streaming, tools, structured output và modality.
- Những tổ hợp bị cấm hoặc cần điều kiện bổ sung.
- Giới hạn input/output token và request size.
- Ngày kiểm tra và nguồn tài liệu dùng để xác nhận.

Ví dụ metadata do ứng dụng tự định nghĩa:

```yaml
modelProfiles:
  support-text:
    provider: example-provider
    model: example-chat-model
    capabilities:
      temperature: true
      topP: false
      streaming: true
      tools: true
      jsonSchema: false
      imageInput: false
    limits:
      maxOutputTokens: 4096
    incompatibleCombinations:
      - streaming+toolChoiceRequired
```

Đây chỉ là schema minh họa do ứng dụng tự thiết kế, không phải cấu hình chuẩn của Spring AI. Capability profile cần được cập nhật khi provider đổi model, endpoint hoặc phiên bản API. Nếu chưa xác minh một khả năng, hãy đánh dấu là chưa biết và xử lý thận trọng thay vì mặc định hỗ trợ.

## 7. Kiểm tra options trước khi gửi request

Nên xác thực options ở tầng nghiệp vụ trước khi tạo request Spring AI. Việc kiểm tra có thể gồm:

1. Model đích có hỗ trợ tham số được yêu cầu không?
2. Giá trị có nằm trong miền được model cho phép không?
3. Những tham số được gửi có thể xuất hiện cùng nhau không?
4. Request có dùng modality, streaming hoặc tools phù hợp với model không?
5. Tổng token và kích thước request có nằm trong giới hạn không?
6. Giá trị có vi phạm policy về chi phí, dữ liệu hoặc quyền truy cập không?

Ví dụ một validator độc lập với provider:

```java
import java.util.ArrayList;
import java.util.List;

enum OutputMode {
    TEXT,
    JSON_SCHEMA
}

record GenerationRequest(
        Double temperature,
        Double topP,
        Integer maxOutputTokens,
        boolean streaming,
        boolean toolsEnabled,
        boolean requiredToolChoice,
        OutputMode outputMode) {}

record ModelCapabilities(
        boolean supportsTemperature,
        boolean supportsTopP,
        boolean supportsStreaming,
        boolean supportsTools,
        boolean supportsJsonSchema,
        boolean supportsStreamingWithJsonSchema,
        boolean supportsToolsWithJsonSchema,
        int maxOutputTokens) {}

class GenerationRequestValidator {

    List<String> validate(
            GenerationRequest request,
            ModelCapabilities capabilities) {
        List<String> errors = new ArrayList<>();

        if (request.temperature() != null) {
            if (!capabilities.supportsTemperature()) {
                errors.add("Model không hỗ trợ temperature");
            }
            if (request.temperature() < 0 || request.temperature() > 2) {
                errors.add("Temperature nằm ngoài miền policy của ứng dụng");
            }
        }

        if (request.topP() != null && !capabilities.supportsTopP()) {
            errors.add("Model không hỗ trợ topP");
        }

        if (request.maxOutputTokens() != null
                && (request.maxOutputTokens() < 1
                || request.maxOutputTokens() > capabilities.maxOutputTokens())) {
            errors.add("Giới hạn output token vượt policy của model");
        }

        if (request.streaming() && !capabilities.supportsStreaming()) {
            errors.add("Model không hỗ trợ streaming");
        }

        if (request.toolsEnabled() && !capabilities.supportsTools()) {
            errors.add("Model không hỗ trợ tool calling");
        }

        if (request.requiredToolChoice() && !request.toolsEnabled()) {
            errors.add("Tool choice bắt buộc nhưng không có tool nào được bật");
        }

        if (request.outputMode() == OutputMode.JSON_SCHEMA
                && !capabilities.supportsJsonSchema()) {
            errors.add("Model không hỗ trợ JSON schema output");
        }

        if (request.outputMode() == OutputMode.JSON_SCHEMA
                && request.streaming()
                && !capabilities.supportsStreamingWithJsonSchema()) {
            errors.add("Model không hỗ trợ kết hợp streaming với JSON schema");
        }

        if (request.outputMode() == OutputMode.JSON_SCHEMA
                && request.toolsEnabled()
                && !capabilities.supportsToolsWithJsonSchema()) {
            errors.add("Model không hỗ trợ kết hợp tools với JSON schema");
        }

        return errors;
    }
}
```

Đây là ví dụ về policy validator do ứng dụng sở hữu. Các miền như temperature từ 0 đến 2 chỉ là giới hạn minh họa; phải thay bằng giới hạn thực tế của model và policy nội bộ. Có thể mở rộng validator để kiểm tra modality, stop sequence, số lượng tools hoặc giới hạn context window.

Nếu validator trả lỗi, ứng dụng nên từ chối request trước khi gọi provider và trả thông báo có thể hành động. Không gửi một tổ hợp đã biết là không hợp lệ rồi trông chờ provider tự xử lý.

## 8. Ánh xạ options sau khi xác thực

Sau khi policy validator chấp nhận request, tầng adapter mới chuyển các giá trị đã được duyệt thành options của provider. Ví dụ dưới đây minh họa một phần ánh xạ sang OpenAI integration:

```java
import org.springframework.ai.openai.OpenAiChatOptions;

OpenAiChatOptions.Builder options = OpenAiChatOptions.builder();

if (request.temperature() != null) {
    options.temperature(request.temperature());
}

OpenAiChatOptions chatOptions = options.build();

String answer = chatClient.prompt()
        .user(question)
        .options(chatOptions)
        .call()
        .content();
```

Đoạn mã minh họa việc chỉ ánh xạ tham số đã có giá trị và đã được xác thực. Kiểu builder lồng nhau, package và phương thức có thể khác theo phiên bản Spring AI. Nếu dùng provider khác, thay bằng options class tương ứng và không gửi các trường mà provider đó không hỗ trợ.

Không nên tạo một đối tượng options chung rồi tái sử dụng để thay đổi theo từng request. Hãy tạo options bất biến hoặc cục bộ cho mỗi lần gọi để tránh request đồng thời ảnh hưởng lẫn nhau.

## 9. Chọn cách xử lý: từ chối, bỏ qua hay fallback

Không có một cách xử lý phù hợp cho mọi tham số. Cần dựa vào mức độ quan trọng của tham số đối với yêu cầu nghiệp vụ.

| Cách xử lý | Khi nên dùng | Ví dụ |
| --- | --- | --- |
| Từ chối request | Tham số là yêu cầu bắt buộc hoặc việc bỏ qua làm thay đổi ý nghĩa/kết quả. | Yêu cầu JSON schema cho luồng tích hợp máy đọc nhưng model không hỗ trợ. |
| Bỏ tham số tùy chọn | Tham số chỉ cải thiện chất lượng và việc không có nó vẫn giữ đúng hợp đồng. | Bỏ seed khi model không hỗ trợ, nếu nghiệp vụ không yêu cầu tái lập chính xác. |
| Chuyển sang profile/model khác | Tính năng là bắt buộc và có model được phê duyệt khác hỗ trợ. | Chọn model hỗ trợ vision khi request có ảnh. |
| Dùng fallback có kiểm soát | Có thể chuyển sang chế độ ít tính năng hơn mà vẫn bảo toàn hợp đồng. | Nếu structured output không có, chuyển sang model đã được xác nhận hỗ trợ JSON schema. |

Không âm thầm bỏ qua một tham số có ý nghĩa về bảo mật, quyền truy cập hoặc tính toàn vẹn dữ liệu. Ví dụ, nếu ứng dụng yêu cầu output theo schema để downstream parse tự động, trả về văn bản tự do không phải fallback an toàn.

Khi fallback sang model khác, cần kiểm tra quyền truy cập dữ liệu, vị trí xử lý dữ liệu, chi phí, latency và chất lượng. Không tự động chuyển sang provider bên ngoài nếu chính sách dữ liệu của request không cho phép.

## 10. Xử lý lỗi từ provider

Khi provider từ chối options, response thường chứa status hoặc mã lỗi cùng thông điệp mô tả. Adapter Spring AI có thể chuyển lỗi HTTP thành exception phù hợp với phiên bản và integration. Không nên phụ thuộc vào một tên exception duy nhất nếu ứng dụng hỗ trợ nhiều provider.

Quy trình xử lý:

1. Ghi nhận provider, model ID, endpoint/API version và loại request.
2. Phân loại lỗi đầu vào, lỗi xác thực, lỗi capability, rate limit hay lỗi tạm thời.
3. Xác định tham số hoặc tổ hợp nào gây lỗi từ mã lỗi và thông tin phản hồi đã được lọc.
4. Trả lỗi validation cho caller nếu request không hợp lệ.
5. Chỉ retry lỗi tạm thời theo policy có giới hạn.
6. Nếu dùng fallback, ghi lại model/profile thực sự đã xử lý request.

Không retry liên tục với lỗi validation hoặc tham số không được hỗ trợ; request giống nhau thường sẽ tiếp tục thất bại. Không đưa nguyên văn response lỗi chứa dữ liệu nhạy cảm vào log hoặc trả về client bên ngoài.

## 11. Kiểm thử capability và tổ hợp options

Một bộ kiểm thử nên xác nhận cả trường hợp hợp lệ lẫn không hợp lệ:

| Nhóm test | Trường hợp | Kết quả mong đợi |
| --- | --- | --- |
| Tham số được hỗ trợ | Model hỗ trợ temperature và giá trị nằm trong miền cho phép. | Validator chấp nhận, adapter ánh xạ đúng. |
| Tham số không hỗ trợ | Request bật top-p nhưng profile không hỗ trợ. | Từ chối hoặc áp dụng fallback theo policy. |
| Giá trị ngoài miền | Temperature hoặc max output token vượt giới hạn. | Bị chặn trước khi gọi provider. |
| Tổ hợp xung đột | Streaming + JSON schema trong profile không hỗ trợ. | Validator báo lỗi rõ ràng. |
| Tool choice sai | Bắt buộc chọn tool nhưng danh sách tools rỗng. | Bị từ chối trước khi gọi model. |
| Capability chưa biết | Profile chưa xác minh hỗ trợ một tính năng. | Không mặc định bật tính năng đó. |
| Provider từ chối | Mock provider trả lỗi validation. | Ứng dụng phân loại lỗi, không retry vô hạn. |
| Fallback | Model chính không hỗ trợ tính năng bắt buộc. | Chuyển model chỉ khi policy và dữ liệu cho phép. |

Unit test cho validator không cần gọi model thật. Integration test nên kiểm tra request cuối cùng được gửi đến adapter/provider test. Với endpoint thật, dùng credential riêng và chỉ chạy các case cần thiết để tránh chi phí không mong muốn.

## 12. Theo dõi và cập nhật capability profile

Capability profile chỉ đáng tin khi được cập nhật và có nguồn xác minh. Nên lưu:

- Model ID, provider, endpoint và phiên bản API.
- Phiên bản Spring AI adapter.
- Danh sách options đã kiểm tra cùng kết quả.
- Tổ hợp options đã thử và kết quả.
- Ngày kiểm tra, môi trường và nguồn tài liệu.
- Giới hạn hoặc lỗi đã biết.

Trong runtime, theo dõi tỷ lệ lỗi validation từ provider, số request fallback, model được chọn, latency và usage nếu có. Không ghi API key, authorization header hoặc nội dung prompt nhạy cảm. Khi provider cập nhật model hoặc gateway, chạy lại capability tests trước khi thay đổi profile.

Nếu một capability chưa được xác minh, biểu diễn nó là `UNKNOWN` thay vì `SUPPORTED`. Với các tính năng bắt buộc, chỉ cho phép request khi profile đã xác nhận hỗ trợ.

## 13. Ghi nhớ

Options của Spring AI không phải hợp đồng phổ quát cho mọi model. Tham số có thể không được adapter ánh xạ, bị provider từ chối hoặc bị endpoint bỏ qua. Những tổ hợp như streaming với structured output, tools với response format hoặc các tham số sampling có thể có giới hạn riêng theo model và API.

Ứng dụng nên quản lý capability profile theo model, xác thực giá trị và tổ hợp trước khi gửi request, rồi mới ánh xạ sang options của provider. Hãy từ chối request khi bỏ tham số sẽ phá vỡ hợp đồng; chỉ fallback khi tính năng thay thế vẫn đáp ứng yêu cầu và chính sách dữ liệu. Kiểm thử capability định kỳ và ghi nhận model thực sự đã xử lý request.

## Câu hỏi tự kiểm tra

1. Vì sao một tham số có trong options builder vẫn có thể không được model hỗ trợ?
2. Phân biệt trường hợp provider từ chối tham số với trường hợp provider âm thầm bỏ qua tham số.
3. Vì sao không có một danh sách tổ hợp options bị cấm áp dụng cho mọi provider?
4. Capability profile nên lưu những thông tin nào để hỗ trợ kiểm tra trước request?
5. Khi nào nên từ chối request thay vì âm thầm bỏ một tham số?
6. Vì sao fallback sang model khác cần kiểm tra cả quyền dữ liệu và chi phí?
