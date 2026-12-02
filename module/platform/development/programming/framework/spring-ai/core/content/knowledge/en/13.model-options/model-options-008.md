# Cấu hình mặc định, giá trị không khai báo và thứ tự áp dụng

Khi gọi mô hình qua Spring AI, ứng dụng có thể đặt tùy chọn ở cấu hình provider, ở `ChatModel`, ở `ChatClient` hoặc ngay trên từng request. Nếu không khai báo một tùy chọn, giá trị cuối cùng thường được provider hoặc model áp dụng theo mặc định của chúng. Vì vậy, cần hiểu rõ nguồn của mỗi giá trị và thứ tự ưu tiên giữa các lớp cấu hình để tránh trường hợp request chạy được nhưng hành vi khác với dự kiến.

Các tùy chọn thường gặp gồm model ID, temperature, top-p, giới hạn token đầu ra, stop sequence và định dạng phản hồi. Một số tùy chọn thuộc hợp đồng chung của Spring AI; một số khác chỉ có ở provider hoặc model cụ thể. Bài này tập trung vào cách tổ chức giá trị mặc định, hiểu trường hợp không khai báo, xử lý ghi đè và kiểm tra cấu hình hiệu lực trước khi đưa tính năng vào sử dụng.

## 1. Các lớp cấu hình tùy chọn mô hình

Một ứng dụng có thể nhận giá trị tùy chọn từ nhiều nơi. Mô hình khái niệm sau giúp xác định nguồn nào đang điều khiển hành vi:

```mermaid
flowchart TD
    A[Giá trị mặc định của provider/model] --> B[Provider starter configuration]
    B --> C[ChatModel defaults]
    C --> D[ChatClient Builder defaults]
    D --> E[Request-level options]
    E --> F[Request gửi đến model]
```

Đây là sơ đồ các lớp cấu hình có thể tham gia, không phải cam kết rằng mọi starter đều triển khai mọi lớp hoặc có một thuật toán merge giống nhau. Trong một dự án cụ thể, cần xác minh lớp nào được cấu hình, lớp nào được truyền xuống và cách implementation xử lý các trường trùng nhau.

| Lớp | Phạm vi | Ví dụ |
|---|---|---|
| Mặc định provider/model | Khi request không cung cấp giá trị cho một trường | Temperature mặc định hoặc giới hạn của model |
| Provider starter/configuration | Mặc định được khai báo qua property của starter | Model ID, option mặc định cho provider |
| `ChatModel` | Các request đi qua model bean đó | Default `ChatOptions` của model hoặc cấu hình adapter |
| `ChatClient.Builder` | Các request qua client được tạo từ builder | `defaultOptions(...)` |
| Request | Một lần gọi cụ thể | `.options(...)` cho tác vụ hiện tại |

Không phải dự án nào cũng cần dùng tất cả các lớp. Ứng dụng nhỏ có thể chỉ cấu hình provider và dùng một `ChatClient`; hệ thống nhiều tác vụ có thể đặt default theo client rồi ghi đè một số trường ở request.

## 2. Phân biệt giá trị mặc định, giá trị không khai báo và giá trị tường minh

Ba trạng thái này cần được hiểu riêng:

- **Có giá trị tường minh:** ứng dụng truyền một giá trị cụ thể, ví dụ temperature `0.2`.
- **Không khai báo (unset):** ứng dụng không cung cấp giá trị cho trường đó; lớp bên dưới có thể áp dụng mặc định của nó.
- **Có giá trị mặc định:** một lớp cấu hình hoặc provider đã đặt giá trị được dùng khi không có giá trị ưu tiên cao hơn.

Ví dụ, nếu ứng dụng không đặt temperature ở request, điều đó không có nghĩa temperature bằng `0`. Nó có nghĩa request không chỉ định giá trị tại lớp đó; model/provider có thể sử dụng default riêng. Tương tự, không đặt giới hạn output không đồng nghĩa với “không giới hạn”; provider hoặc model vẫn có giới hạn tối đa.

Không nên dùng một giá trị giả như `0`, chuỗi rỗng hoặc số âm để biểu diễn “không khai báo” trừ khi API định nghĩa rõ ý nghĩa đó. Một số giá trị có ý nghĩa hợp lệ: temperature bằng `0` có thể là một thiết lập tường minh, còn `null` hoặc không gọi setter thường biểu thị trường chưa được đặt. Cách phân biệt chính xác phụ thuộc kiểu options và phiên bản thư viện.

## 3. Mặc định của provider và model

Provider và từng model có thể có mặc định khác nhau. Cùng một request không chỉ định temperature, giới hạn đầu ra hoặc stop sequence có thể tạo hành vi khác khi chuyển model.

Những điều cần ghi nhận:

- Model ID chính xác, không chỉ tên thương mại của provider.
- Mặc định của model cho các option quan trọng nếu provider công bố.
- Giới hạn context và output.
- Option nào được hỗ trợ, option nào bị bỏ qua hoặc bị từ chối.
- Sự khác biệt giữa endpoint, API version, region hoặc deployment.

Không suy đoán default của provider từ giá trị đã thấy ở một model khác. Nếu tài liệu không công bố một default, hãy ghi là “provider/model quyết định” hoặc “chưa xác minh”, thay vì tự gán một con số.

## 4. Cấu hình mặc định ở provider starter

Provider starter thường cho phép cấu hình model và một số option qua `application.yml` hoặc `application.properties`. Ví dụ dưới đây minh họa cấu hình cho starter OpenAI; prefix và tên property phải khớp với phiên bản Spring AI đang dùng:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:gpt-4o-mini}
          temperature: 0.2
          # Đặt các option khác chỉ khi starter/version hỗ trợ.
```

Trong ví dụ, model ID và temperature là giá trị mặc định cho các lời gọi dùng cấu hình provider này, trừ khi một lớp cao hơn ghi đè. API key lấy từ biến môi trường; không ghi secret thật vào file được commit.

Các provider khác có prefix và option riêng. Không sao chép nguyên cấu trúc `spring.ai.openai` sang provider khác. Hãy đọc property metadata hoặc tài liệu starter tương ứng để xác định trường được hỗ trợ và cách bind.

### 4.1. Tách cấu hình theo môi trường

Có thể dùng profile để thay model hoặc option theo môi trường:

```yaml
# application.yml
spring:
  ai:
    openai:
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:gpt-4o-mini}
          temperature: 0.2
```

```yaml
# application-test.yml
spring:
  ai:
    openai:
      chat:
        options:
          model: ${OPENAI_TEST_MODEL:gpt-4o-mini}
          temperature: 0.0
```

Giá trị test ở đây chỉ là ví dụ cấu hình tường minh; temperature thấp không bảo đảm phản hồi giống hệt nhau. Integration test vẫn cần đánh giá output theo tiêu chí, và không nên gọi provider thật trong unit test mặc định.

## 5. Đặt default options ở ChatClient.Builder

`ChatClient.Builder` có thể được cấu hình với các option mặc định để những request đi qua client đó dùng chung một baseline. Trong các phiên bản Spring AI phổ biến, builder cung cấp `defaultOptions(...)` để thiết lập nhóm tùy chọn mặc định.

Ví dụ minh họa:

```java
@Configuration
class AiClientConfiguration {
    @Bean
    ChatClient supportChatClient(
            ChatClient.Builder builder,
            ChatOptions supportDefaults) {
        return builder
                .defaultSystem("Bạn là trợ lý hỗ trợ kỹ thuật; trả lời rõ ràng và không suy đoán.")
                .defaultOptions(supportDefaults)
                .build();
    }
}
```

`supportDefaults` là bean `ChatOptions` do ứng dụng cấu hình; cách tạo options phụ thuộc API chung hoặc provider-specific options đang dùng. Ví dụ tách bean nhằm làm rõ rằng default thuộc client có mục đích nghiệp vụ riêng.

`defaultSystem(...)` và `defaultOptions(...)` có vai trò khác nhau. Default system message là nội dung chỉ dẫn được thêm vào prompt; default options là tham số điều khiển lần gọi model. Đừng dùng system prompt để cố đặt một giá trị kỹ thuật như temperature hoặc giới hạn token.

### 5.1. Tạo nhiều client với baseline khác nhau

Nếu ứng dụng có tác vụ phân loại và tác vụ giải thích, có thể tạo hai client riêng với default khác nhau. Điều này giúp mỗi luồng có chính sách rõ ràng và tránh phải đặt lại mọi option ở từng request.

```java
@Bean
@Qualifier("classificationClient")
ChatClient classificationClient(ChatClient.Builder builder,
                                ChatOptions classificationDefaults) {
    return builder.defaultOptions(classificationDefaults).build();
}

@Bean
@Qualifier("explanationClient")
ChatClient explanationClient(ChatClient.Builder builder,
                             ChatOptions explanationDefaults) {
    return builder.defaultOptions(explanationDefaults).build();
}
```

Đây là ví dụ cấu trúc. Nếu builder được chia sẻ hoặc có trạng thái mutable trong phiên bản đang dùng, hãy tạo builder riêng cho từng client theo cơ chế Spring AI cung cấp, tránh thay đổi builder dùng chung sau khi đã tạo client. Khi có nhiều model/provider, chọn `ChatModel` rõ ràng trước khi tạo client và dùng qualifier khi inject.

## 6. Ghi đè tùy chọn ở từng request

Một tác vụ cụ thể có thể cần thay đổi một số option so với baseline. `ChatClient` cho phép cung cấp options ở request thông qua `.options(...)` theo API phiên bản tương ứng.

Ví dụ khái niệm:

```java
String answer = chatClient.prompt()
        .user("Tóm tắt nội dung sau trong tối đa 5 câu: " + documentText)
        .options(requestOptions)
        .call()
        .content();
```

`requestOptions` là đối tượng options được tạo cho lần gọi này. Các trường cụ thể và quy tắc kết hợp với default phụ thuộc implementation/version. Khi một trường request-level được đặt, thông thường nó được dùng để tùy chỉnh request hiện tại; các trường không được cung cấp có thể tiếp tục nhận default từ lớp dưới nếu cơ chế merge của API hỗ trợ.

Không nên giả định rằng `.options(...)` luôn thay thế toàn bộ object default hoặc luôn merge từng field giống nhau ở mọi phiên bản. Kiểm tra tài liệu và test thực tế cho các trường quan trọng, nhất là khi kết hợp generic `ChatOptions` với provider-specific options.

### 6.1. Chỉ ghi đè trường thực sự cần thiết

Nếu một tác vụ chỉ cần giới hạn output khác, hãy tránh tạo request options có các trường khác được gán giá trị giả. Giá trị giả có thể vô tình ghi đè model, temperature hoặc response format đã cấu hình ở client.

Khi API options yêu cầu object đầy đủ, hãy tạo object dựa trên default đã xác định rồi thay đổi trường cần thiết bằng cơ chế copy/builder được hỗ trợ. Nếu không có cơ chế merge rõ ràng, hãy cấu hình toàn bộ trường một cách tường minh và viết test cho hành vi đó.

## 7. Thứ tự áp dụng và quy tắc precedence

Có thể dùng nguyên tắc thiết kế sau để tổ chức cấu hình:

1. **Provider/model defaults:** giá trị nền nếu request không cung cấp option.
2. **Starter/model configuration:** giá trị ứng dụng cấu hình cho model bean và provider.
3. **Client defaults:** baseline cho nhóm request đi qua một `ChatClient`.
4. **Request-level options:** tùy chỉnh dành riêng cho một lần gọi.

Trong thiết kế này, giá trị cụ thể hơn ở phạm vi request thường được ưu tiên cho trường mà nó đặt. Tuy nhiên, đây là nguyên tắc tổ chức và kỳ vọng cần kiểm chứng, không thay thế hợp đồng merge của từng phiên bản Spring AI/provider. Một provider-specific option có thể được xử lý khác option chung; một trường không hỗ trợ có thể bị bỏ qua hoặc gây lỗi.

Hãy lập bảng cho các option quan trọng:

| Option | Provider default | Starter/model | Client default | Request override | Kết quả cần xác minh |
|---|---|---|---|---|---|
| Model ID | Model mặc định của endpoint nếu có | Model ứng dụng chọn | Có thể không nên đổi ở client nếu client gắn với một model | Chỉ đổi nếu API/kiến trúc cho phép | Model thực tế được gọi |
| Temperature | Theo model/provider | Baseline của môi trường | Baseline của tác vụ | Điều chỉnh theo request nếu hợp lệ | Giá trị được provider áp dụng |
| Output limit | Giới hạn model/provider | Ngân sách mặc định | Giới hạn theo tác vụ | Giảm/tăng trong giới hạn được phép | Finish reason và độ dài |
| Response format | Định dạng mặc định | Có thể đặt theo starter | Schema/format theo tác vụ | Chỉ đổi nếu tác vụ cho phép | Parse và validation |

Nếu một giá trị xuất hiện ở nhiều lớp, hãy xác minh lớp nào thắng bằng unit/context test hoặc integration test có kiểm soát. Đừng suy ra precedence chỉ từ thứ tự dòng trong YAML hoặc thứ tự gọi builder nếu tài liệu API không nói rõ.

## 8. Ý nghĩa của trường không khai báo

Một trường không khai báo có thể có các hành vi khác nhau:

- Provider/model dùng default riêng.
- Starter không gửi trường đó trong payload.
- Adapter áp dụng default nội bộ.
- API từ chối request nếu trường là bắt buộc trong cấu hình cụ thể.
- Một lớp default thấp hơn cung cấp giá trị nếu cơ chế merge cho phép.

Do đó, “không khai báo” không có một ý nghĩa chung cho mọi option. Hãy xem tài liệu provider và kiểm tra payload/hành vi nếu cần.

### 8.1. Không khai báo khác với đặt 0

Temperature bằng `0` là một giá trị được chỉ định nếu API cho phép. Bỏ qua temperature là không chỉ định trường. Hai trạng thái có thể tạo hành vi khác nhau vì provider/model có default riêng.

Tương tự, `maxTokens = 0` có thể là giá trị không hợp lệ hoặc có ý nghĩa đặc biệt trong một API; không dùng nó để biểu diễn “không giới hạn” nếu tài liệu không định nghĩa. Hãy bỏ trường hoặc dùng giá trị được API quy định.

### 8.2. Không khai báo khác với giá trị mặc định của ứng dụng

Nếu ứng dụng tự gán `temperature = 0.2` trong cấu hình chung, đây là default do ứng dụng sở hữu. Nếu ứng dụng bỏ qua trường, provider quyết định default. Ghi rõ nguồn này trong tài liệu vận hành để tránh nhầm lẫn khi chuyển model.

## 9. Generic ChatOptions và provider-specific options

Spring AI có abstraction options chung để biểu diễn các tham số có thể áp dụng rộng rãi. Provider integration có thể bổ sung các option riêng cho dịch vụ hoặc model cụ thể.

| Loại | Lợi ích | Giới hạn |
|---|---|---|
| Generic `ChatOptions` | Mã ứng dụng dễ chuyển đổi giữa các provider hơn | Chỉ bao phủ tập trường chung và không bảo đảm mọi provider hỗ trợ như nhau |
| Provider-specific options | Truy cập được tính năng riêng của provider/model | Tăng phụ thuộc vào implementation và cần kiểm thử khi đổi provider |

Nếu ứng dụng chỉ dùng option chung, khả năng chuyển provider thường dễ hơn. Nếu dùng option riêng, hãy cô lập nó trong cấu hình/adapter hoặc service chuyên biệt. Không ép một option riêng của provider này thành một trường generic tự đặt tên rồi kỳ vọng provider khác hiểu.

Khi trộn hai loại, cần xác định rõ cách chuyển đổi, cách merge và trường nào có quyền ghi đè. Không dùng hai nguồn cấu hình khác nhau để đặt cùng một trường mà không có quy tắc rõ ràng.

## 10. Giá trị mặc định cho các nhóm option phổ biến

### 10.1. Model ID

Model ID xác định model được gọi. Nếu không đặt ở request, model có thể lấy từ starter hoặc endpoint. Với client được thiết kế cho một model cụ thể, nên cố định model ở cấu hình của client/model và không cho input người dùng tự do thay model.

### 10.2. Temperature và sampling

Temperature, top-p và các tham số sampling ảnh hưởng cách model lựa chọn token. Giá trị mặc định phụ thuộc model/provider. Không suy luận rằng cùng một con số có hiệu ứng giống nhau ở hai model khác nhau. Ghi lại option thực tế khi đánh giá chất lượng.

### 10.3. Giới hạn output

Nếu không khai báo output limit, provider/model vẫn có giới hạn riêng. Ứng dụng nên đặt giới hạn phù hợp với tác vụ và ngân sách context. Kiểm tra finish reason để phát hiện nội dung bị cắt khi trường đó được cung cấp.

### 10.4. Stop sequence và response format

Nếu không đặt stop sequence, model sinh theo điều kiện kết thúc mặc định. Nếu không đặt response format, provider có thể trả text tự do. Khi cần JSON/schema, phải cấu hình cơ chế hỗ trợ tương ứng và vẫn validate kết quả sau khi ánh xạ.

### 10.5. Option đa phương thức hoặc tool calling

Một số option chỉ có ý nghĩa khi model hỗ trợ media hoặc tool calling. Bỏ qua option không có nghĩa model tự động bật capability. Kiểm tra khả năng model/endpoint và chỉ bật tính năng khi ứng dụng có validation, authorization và giới hạn phù hợp.

## 11. Tránh cấu hình mặc định gây bất ngờ

Một số lỗi cấu hình phổ biến:

- **Đặt default ở nhiều nơi:** cùng temperature được đặt trong YAML, ChatModel và ChatClient nhưng không biết giá trị nào thắng.
- **Dùng object options đầy đủ ở request:** vô tình ghi đè model hoặc các trường khác bằng giá trị không mong muốn.
- **Dùng chung một client cho nhiều mục đích:** default của tác vụ này ảnh hưởng tác vụ khác.
- **Giả định provider default ổn định:** đổi model hoặc API version làm thay đổi hành vi dù không sửa code.
- **Coi trường thiếu là zero:** số liệu quan sát hoặc logic nghiệp vụ hiểu sai giá trị không có.
- **Trộn option riêng và chung:** chuyển provider nhưng option cũ bị bỏ qua hoặc gây lỗi.
- **Cho người dùng tự ghi đè option nhạy cảm:** input có thể tăng chi phí, chọn model ngoài allowlist hoặc mở tính năng chưa được phê duyệt.

Giữ một nguồn cấu hình có thẩm quyền cho từng trường. Nếu cho phép client request tùy chỉnh, dùng allowlist và giới hạn giá trị ở backend.

## 12. Kiểm tra cấu hình hiệu lực

Không chỉ đọc YAML để kết luận request sẽ dùng giá trị nào. Cần kiểm tra cấu hình sau khi Spring bind, bean nào được inject và request thực tế được tạo ra ra sao.

Một quy trình kiểm tra:

1. Xác định profile và nguồn property đang active.
2. Kiểm tra provider starter cùng phiên bản Spring AI.
3. Xác nhận `ChatModel` được tạo với model ID mong muốn.
4. Xác nhận `ChatClient` nhận đúng model và `defaultOptions`.
5. Tạo request có và không có override.
6. So sánh hành vi của các trường quan trọng bằng test hoặc metadata/log đã làm sạch.
7. Kiểm tra trường không hỗ trợ, trường null và trường không khai báo.

Nếu provider không trả lại option đã áp dụng, có thể dùng request capture/stub trong integration test hoặc đánh giá hành vi đầu ra theo tiêu chí. Không ghi credential hoặc payload nhạy cảm khi debug.

## 13. Kiểm thử precedence và trường không khai báo

Nên có test cho ít nhất các trường hợp sau:

| Tình huống | Mục tiêu kiểm tra |
|---|---|
| Không cấu hình option ở bất kỳ lớp ứng dụng nào | Xác nhận default provider/model hoặc hành vi mặc định đã biết |
| Chỉ cấu hình starter/model | Xác nhận bean dùng baseline đã cấu hình |
| Chỉ cấu hình client default | Xác nhận request qua client nhận baseline |
| Client default và request override cùng trường | Xác nhận quy tắc precedence của phiên bản đang dùng |
| Request chỉ đặt một trường | Xác nhận trường còn lại được merge hay bị bỏ tùy hợp đồng API |
| Trường được đặt thành 0 | Phân biệt giá trị tường minh với unset |
| Trường null hoặc không khai báo | Xác nhận API xử lý ra sao |
| Option provider-specific không được hỗ trợ | Xác nhận lỗi hoặc hành vi bỏ qua có thể quan sát |

Unit test có thể kiểm tra cấu hình và cách tạo options bằng object/fake. Context test kiểm tra bean và profile. Integration test với provider thật xác minh hành vi thực tế nhưng cần quota, secret và giới hạn chi phí. Không cần gọi provider thật trong mọi build.

Với output không tất định, không kiểm tra một câu trả lời cố định để suy ra temperature hoặc precedence. Dùng request capture nếu có thể, metadata do provider cung cấp và bộ đánh giá nhiều lần để quan sát xu hướng.

## 14. Bảo mật và kiểm soát override

Không cho người dùng truyền trực tiếp toàn bộ `ChatOptions` hoặc tên model tùy ý qua API công khai. Nếu sản phẩm cho phép tùy chỉnh một số option, backend cần:

- Chỉ cho phép các trường được phê duyệt.
- Kiểm tra miền giá trị và giới hạn output.
- Dùng allowlist model ID.
- Không cho client thay credential, endpoint hoặc region.
- Giới hạn số request, token và chi phí theo người dùng/tác vụ.
- Ghi nhận override để truy vết nhưng không log secret.

Default options cũng là một phần chính sách vận hành. Một default output quá lớn hoặc model đắt tiền có thể làm tăng chi phí cho mọi request. Hãy đặt baseline theo nhu cầu thực tế và quan sát mức sử dụng.

## 15. Bài thực hành: kiểm tra thứ tự áp dụng options

Tạo một ứng dụng Spring Boot có một `ChatModel` và một `ChatClient` phục vụ tác vụ tóm tắt ticket.

1. Cấu hình model ID và temperature ở provider starter.
2. Tạo `ChatClient` với default options riêng cho tác vụ tóm tắt.
3. Tạo một request không đặt option và ghi nhận hành vi.
4. Tạo request thứ hai ghi đè một trường, ví dụ output limit, bằng options cấp request.
5. Tạo request thứ ba đặt temperature bằng `0` để phân biệt giá trị tường minh với trường không khai báo.
6. Kiểm tra API merge options của phiên bản Spring AI đang dùng và viết test cho các trường trùng nhau.
7. Kiểm tra model ID, usage, finish reason hoặc request capture nếu provider hỗ trợ.
8. Thử một model khác trong môi trường test và ghi lại khác biệt về default/capability.
9. Thêm allowlist và giới hạn nếu API cho phép người dùng chọn một số tùy chọn.

Bài thực hành hoàn thành khi có thể giải thích nguồn của từng option, xác định giá trị nào được áp dụng trong mỗi request, phân biệt unset với zero và chứng minh quy tắc precedence bằng test hoặc bằng chứng từ provider.

## 16. Checklist tự đánh giá

- [ ] Tôi phân biệt được provider/model default với default do ứng dụng cấu hình.
- [ ] Tôi hiểu trường không khai báo không đồng nghĩa với zero hoặc không giới hạn.
- [ ] Tôi biết cấu hình baseline ở provider starter và `ChatClient.Builder`.
- [ ] Tôi phân biệt `defaultSystem` với `defaultOptions`.
- [ ] Tôi biết request-level `.options(...)` có thể thay đổi hành vi của một lần gọi.
- [ ] Tôi xác minh quy tắc merge/precedence theo phiên bản Spring AI đang dùng.
- [ ] Tôi phân biệt generic `ChatOptions` với provider-specific options.
- [ ] Tôi không tạo object options đầy đủ với các giá trị giả gây ghi đè ngoài ý muốn.
- [ ] Tôi có test cho unset, zero, null, client default và request override.
- [ ] Tôi giới hạn override từ người dùng và quan sát cấu hình hiệu lực an toàn.

Khi hoàn thành checklist, người học có thể tổ chức giá trị mặc định nhất quán, hiểu tác động của trường không khai báo và kiểm chứng thứ tự áp dụng tùy chọn trước khi triển khai thay đổi model hoặc provider.
