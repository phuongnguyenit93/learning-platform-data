# Vòng gọi đệ quy, sai thứ tự advisor hoặc trộn lịch sử hội thoại

Một request RAG có thể gọi mô hình nhiều lần, truy xuất tài liệu lặp lại hoặc đưa nhầm lịch sử của cuộc hội thoại khác vào prompt. Các triệu chứng thường thấy là response lặp, tool được gọi liên tục, retrieval chạy nhiều lần ngoài dự kiến, câu trả lời nhắc lại nội dung cũ, hai người dùng nhìn thấy cùng ngữ cảnh hoặc lỗi stack overflow khi một advisor gọi lại chính ChatClient đang xử lý nó.

Trong Spring AI, cần phân biệt ba cơ chế:

- **Advisor chain** là chuỗi các advisor xử lý request trước khi đến model và xử lý response khi quay ngược lại.
- **Recursive advisor** có thể chạy lại phần chain phía sau nó nhiều lần. ToolCallingAdvisor dùng cơ chế này để thực hiện tool loop.
- **Session memory** lưu các event của hội thoại và dựng active view cho từng lần gọi model. Session ID và thứ tự advisor quyết định lịch sử nào được đưa vào prompt.

Phần lớn lỗi trong chủ đề này xuất phát từ việc nhầm lẫn ranh giới giữa một lần gọi ChatClient, một vòng lặp tool và một lượt hội thoại. Bài học dùng API Session Memory và Advisor của Spring AI 2.1.0 làm mốc; nếu dự án dùng phiên bản khác, cần đối chiếu API và giá trị mặc định của đúng phiên bản đang chạy.

## 1. Nhận diện triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Dấu hiệu xác minh |
|---|---|---|
| Một câu hỏi tạo ra nhiều lần gọi model ngoài dự kiến | Advisor gọi lại ChatClient hoặc recursive loop không có điều kiện dừng | Stack trace lặp cùng advisor; số model call tăng theo cấp số nhân |
| Tool được gọi lại dù đã có kết quả | Model tiếp tục yêu cầu tool, tool trả kết quả không giúp hoàn tất, hoặc tool loop thiếu giới hạn | Cùng tool name/arguments xuất hiện ở nhiều vòng |
| Retrieval chạy ở mọi vòng tool | RAG advisor nằm bên trong ToolCallingAdvisor | Một request có nhiều lần similarity search |
| Lịch sử không có trong prompt | Session ID không được truyền, memory advisor không nằm trong chain hoặc request dùng ID mới | Active view rỗng hoặc session khác |
| Hai cuộc hội thoại bị trộn | Dùng chung session ID, conversation ID mặc định hoặc lấy ID từ client không kiểm tra | Message của principal khác xuất hiện trong cùng session |
| User message hoặc tool result bị lặp | Vừa dùng Session Memory vừa tự append history hoặc dùng hai memory advisor | Một message xuất hiện nhiều lần trong active view |
| Model thấy tool call nhưng không thấy tool result | Advisor/filter cắt mất một phần tool interaction | Prompt có assistant tool call nhưng thiếu tool response |
| Request cùng session xen lẫn message | Hai ChatClient call chạy đồng thời trên cùng session | Event order không còn tương ứng với lượt người dùng |
| Logging advisor báo thời gian sai khi stream | Xử lý sau nextStream() ngay lúc Flux mới được tạo | Log “completed” trước khi stream kết thúc |

Không kết luận có vòng đệ quy vô hạn chỉ vì một request có nhiều model call. Tool loop, structured-output validation retry hoặc một recursive advisor được thiết kế đúng có thể tạo nhiều vòng hợp lệ. Cần xác định advisor nào lặp, lặp bao nhiêu lần và điều kiện nào kết thúc.

## 2. Advisor chain hoạt động như một stack

Spring AI sắp xếp advisor theo getOrder(). Giá trị số **nhỏ hơn chạy trước** khi request đi vào model. Response quay ngược qua chain nên advisor chạy trước sẽ xử lý response sau cùng.

Ví dụ chain có ba advisor A, B và C:

```text
Request
  |
  v
A.before
  |
  v
B.before
  |
  v
C.before
  |
  v
Chat Model
  |
  v
C.after
  |
  v
B.after
  |
  v
A.after
  |
  v
Response
```

Vì vậy, “advisor được thực thi trước” có thể có nghĩa là phần xử lý request chạy trước, nhưng phần xử lý response của nó lại chạy sau. Nếu một advisor cần đọc dữ liệu do advisor khác bổ sung, phải xác định rõ dữ liệu đó được tạo ở chiều request hay response.

Các nguyên tắc khi đọc chain:

- Giá trị order nhỏ hơn có ưu tiên cao hơn và nằm ngoài các advisor có order lớn hơn.
- Advisor đầu tiên nhận request trước và nhận response sau.
- Nếu hai advisor có cùng order, không nên dựa vào thứ tự ổn định giữa chúng.
- defaultAdvisors(...) và advisor được thêm tại từng request đều tham gia chain; không suy luận thứ tự chỉ từ thứ tự viết trong builder.
- Advisor có thể sửa request, chặn request hoặc gọi advisor tiếp theo; không phải advisor nào cũng chỉ là middleware quan sát.

## 3. Recursive advisor tạo ranh giới lặp

Một recursive advisor có thể gọi phần chain nằm sau nó nhiều lần. CallAdvisorChain.copy(this) tạo một sub-chain bắt đầu từ các advisor sau recursive advisor hiện tại. Những advisor đứng trước nó không chạy lại trong mỗi vòng.

Ví dụ, nếu thứ tự là A → Loop → B → C → Model:

```text
Lần đầu:
A -> Loop -> B -> C -> Model

Vòng tiếp theo do Loop khởi tạo:
          Loop -> B -> C -> Model

Vòng tiếp theo nữa:
          Loop -> B -> C -> Model
```

Advisor A chỉ chạy một lần cho request. B và C chạy trong mỗi vòng của Loop. Đây là hành vi có chủ đích, nhưng nếu B thực hiện retrieval, ghi audit hoặc gọi dịch vụ ngoài thì chi phí và tác dụng phụ cũng lặp theo.

ToolCallingAdvisor là recursive advisor tích hợp. Nó gửi request tới model, thực thi tool call nếu response có tool calls, nối kết quả vào lịch sử của lượt hiện tại rồi gọi lại phần chain phía sau cho đến khi điều kiện kiểm tra cho biết không còn tool call cần xử lý. StructuredOutputValidationAdvisor cũng có thể lặp lại request khi output không đạt schema.

## 4. Phân biệt tool loop hợp lệ với vòng gọi đệ quy ngoài ý muốn

Một tool loop hợp lệ thường có dạng:

1. Model nhận câu hỏi và quyết định gọi một tool.
2. ToolCallingManager tìm và thực thi ToolCallback.
3. Tool result được thêm vào lịch sử của lượt hiện tại.
4. Model nhận tool result và quyết định tiếp tục gọi tool hoặc trả lời.
5. Loop dừng khi response không còn tool call, tool được cấu hình returnDirect, hoặc giới hạn thực thi được áp dụng.

Một vòng gọi ngoài ý muốn thường có dạng khác:

- Advisor gọi chatClient.prompt().call() bên trong adviseCall(). Request mới lại chạy toàn bộ advisor chain, bao gồm advisor đang gọi nó.
- Custom advisor gọi chain.nextCall() nhiều lần mà không có điều kiện retry rõ ràng.
- Tool luôn trả về chỉ dẫn khiến model gọi lại chính tool đó.
- Tool execution eligibility checker luôn trả true dù response không còn tool call.
- Một advisor ghi message vào history, rồi lại đọc message vừa ghi và tự kích hoạt hành động lặp.

### Ví dụ sai: gọi lại toàn bộ ChatClient từ bên trong advisor

```java
@Override
public ChatClientResponse adviseCall(
        ChatClientRequest request,
        CallAdvisorChain chain) {

    // Sai: request mới lại đi qua ChatClient và advisor chain này.
    return chatClient.prompt()
        .messages(request.prompt().getInstructions())
        .call()
        .chatClientResponse();
}
```

Đoạn code tạo một lần gọi ChatClient mới thay vì tiếp tục chain hiện tại. Nếu chatClient đăng ký chính advisor này, advisor có thể gọi lại chính nó cho đến khi stack tràn hoặc request cạn tài nguyên.

### Cách sửa khi chỉ cần chuyển tiếp request

```java
@Override
public ChatClientResponse adviseCall(
        ChatClientRequest request,
        CallAdvisorChain chain) {

    // Xử lý trước request nếu cần.
    ChatClientResponse response = chain.nextCall(request);
    // Xử lý response sau khi phần chain còn lại hoàn tất.
    return response;
}
```

chain.nextCall(request) tiếp tục từ advisor kế tiếp trong chain hiện tại. Nó không khởi tạo một ChatClient call mới.

## 5. Khi thực sự cần retry, hãy giới hạn vòng lặp

Có những advisor cần gọi downstream chain lại, ví dụ kiểm tra structured output và yêu cầu model sửa kết quả. Khi đó, hãy tạo sub-chain bằng chain.copy(this), đặt số lần thử tối đa và điều kiện dừng rõ ràng.

```java
@Override
public ChatClientResponse adviseCall(
        ChatClientRequest request,
        CallAdvisorChain chain) {

    CallAdvisorChain downstream = chain.copy(this);
    ChatClientResponse response = downstream.nextCall(request);

    int maxRetries = 2;
    for (int attempt = 0;
            attempt < maxRetries && needsCorrection(response);
            attempt++) {

        ChatClientRequest retryRequest =
            addValidationFeedback(request, response, attempt + 1);

        response = downstream.nextCall(retryRequest);
    }

    return response;
}
```

needsCorrection(...) và addValidationFeedback(...) là logic của ứng dụng. Ví dụ chỉ minh họa cấu trúc recursive advisor. Mỗi vòng cần dùng kết quả của lần trước để quyết định có retry hay không; không lặp lại nguyên request vô hạn.

Các quy tắc an toàn:

- Có maxRetries hoặc một giới hạn ngân sách tương đương.
- Điều kiện dừng phải kiểm tra kết quả thực tế, không chỉ kiểm tra số lần gọi.
- Mỗi lần retry cần thay đổi request có ý nghĩa, chẳng hạn thêm validation error.
- Không thực hiện side effect như gửi email hoặc ghi dữ liệu trước khi biết request có phải retry hay không.
- Nếu cần ghi audit một lần cho toàn call, đặt advisor ở ngoài recursive boundary hoặc dùng idempotency key.
- Nếu cần quan sát từng vòng, đặt advisor ở phía trong recursive boundary.

## 6. Đọc đúng thứ tự mặc định của Session Memory và ToolCallingAdvisor

Trong Spring AI 2.1.0, SessionAdvisors tạo hai advisor có vị trí khác nhau quanh tool loop:

| Advisor | Order mặc định | Vị trí | Vai trò |
|---|---:|---|---|
| SessionTurnAdvisor | Ordered.HIGHEST_PRECEDENCE + 200 | Bên ngoài tool loop | Quản lý một lượt ChatClient, session và compaction |
| ToolCallingAdvisor | Ordered.HIGHEST_PRECEDENCE + 300 | Ranh giới recursive | Lặp model/tool cho đến khi dừng |
| SessionMemoryAdvisor | Ordered.HIGHEST_PRECEDENCE + 1000 | Bên trong tool loop | Đọc active view và lưu message của từng vòng |

Ordered.HIGHEST_PRECEDENCE là Integer.MIN_VALUE; vì vậy +1000 vẫn là một số âm rất nhỏ. Đừng nhầm rằng giá trị 1000 đứng trước +300 chỉ vì nhìn phần số cộng. Hãy so sánh giá trị đầy đủ.

SessionAdvisors.builder(sessionService).build() đã lắp hai advisor với thứ tự mặc định phù hợp cho tool loop. Nếu tự tạo advisor hoặc đổi order, cần hiểu rõ hành vi sẽ thay đổi:

- SessionTurnAdvisor bao quanh toàn bộ lượt, nên có thể xử lý kết quả cuối cùng của loop và compaction.
- SessionMemoryAdvisor chạy trong từng vòng model, nên ghi cả tool call và tool result theo đúng tiến trình.
- Chỉ có SessionMemoryAdvisor thì không có compaction do SessionTurnAdvisor quản lý.
- Chỉ có SessionTurnAdvisor thì không lưu message hội thoại.

Không tự sắp xếp hai advisor theo thứ tự ngẫu nhiên hoặc cùng một order. Khi cần tùy chỉnh, giữ rõ ranh giới “một lần mỗi lượt” và “một lần mỗi vòng model”.

## 7. Advisor đặt trước hay sau tool loop?

Vị trí của advisor quyết định số lần nó chạy:

| Vị trí | Số lần chạy | Phù hợp với |
|---|---|---|
| Trước recursive advisor | Một lần cho mỗi ChatClient call | Chuẩn bị dữ liệu chung, đo thời gian toàn lượt, tạo correlation ID |
| Sau recursive advisor | Một lần cho mỗi vòng lặp | Quan sát từng model round, xử lý tool result, bổ sung context theo vòng |
| Bên ngoài toàn bộ SessionTurn | Có thể bao quanh toàn lượt và các xử lý session | Correlation/audit ở cấp request |
| Bên trong SessionMemory | Chạy theo từng model round và nhìn request đã được memory advisor xử lý | Xử lý prompt theo từng vòng |

Ví dụ advisor quan sát từng vòng tool:

```java
public final class ToolRoundObserver implements CallAdvisor {

    private final ToolRoundMetrics metrics;

    public ToolRoundObserver(ToolRoundMetrics metrics) {
        this.metrics = metrics;
    }

    @Override
    public String getName() {
        return "tool-round-observer";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 400;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        long startedAt = System.nanoTime();
        ChatClientResponse response = chain.nextCall(request);
        metrics.recordRound(System.nanoTime() - startedAt);
        return response;
    }
}
```

Với ToolCallingAdvisor ở order HIGHEST_PRECEDENCE + 300, observer có order +400 nằm bên trong loop và chạy cho từng vòng. Nếu cần đo tổng thời gian của một call, đặt observer ở order nhỏ hơn +300 và đo quanh chain.nextCall(...).

Một advisor dùng để gửi thông báo “request đã hoàn tất” không nên đặt bên trong tool loop, nếu không thông báo có thể được phát nhiều lần.

## 8. Chẩn đoán RAG advisor chạy lặp

QuestionAnswerAdvisor và RetrievalAugmentationAdvisor cũng là advisor trong cùng chain. Nếu chúng nằm sau ToolCallingAdvisor, chúng có thể chạy lại sau mỗi vòng tool. Điều này hữu ích khi tool result làm thay đổi câu hỏi hoặc cần retrieval mới, nhưng không cần thiết nếu retrieval chỉ cần chạy một lần cho toàn request.

Trước khi đổi order, trả lời hai câu hỏi:

1. Retrieval có cần nhìn thấy tool result của vòng trước không?
2. Retrieval có cần chạy lại sau mỗi tool call không?

Nếu cần retrieval mỗi vòng, giữ advisor trong loop và theo dõi số lần search. Nếu chỉ cần retrieval một lần, đặt advisor trước ToolCallingAdvisor bằng order phù hợp với phiên bản Spring AI đang dùng.

Ví dụ cấu hình vị trí nằm trước tool loop:

```java
var retrievalAdvisor = RetrievalAugmentationAdvisor.builder()
    .documentRetriever(documentRetriever)
    // Order phải thấp hơn ToolCallingAdvisor.DEFAULT_ORDER.
    // Giữ nó sau SessionTurnAdvisor nếu cần nằm trong toàn bộ session turn.
    .order(ToolCallingAdvisor.DEFAULT_ORDER - 50)
    .build();

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(
        SessionAdvisors.builder(sessionService).build(),
        retrievalAdvisor
    )
    .build();
```

Đoạn code minh họa ý đồ order: advisor retrieval nằm giữa SessionTurnAdvisor (+200) và ToolCallingAdvisor (+300). Xác nhận builder của RAG advisor trong đúng phiên bản dự án có hỗ trợ order(...); không dựa vào thứ tự gọi defaultAdvisors(...) để suy luận.

Một trade-off quan trọng: SessionMemoryAdvisor mặc định nằm bên trong tool loop, nên retrieval advisor đặt trước tool loop không tự động nhận lịch sử đã được Session Memory chèn vào prompt. Nếu retrieval cần history, hãy làm rõ query trước khi gọi ChatClient bằng SessionService/Query.history() hoặc thiết kế một bước query transformation có giới hạn. Không chuyển toàn bộ memory advisor ra ngoài loop chỉ để retrieval nhìn thấy history nếu ứng dụng còn cần lưu tool interaction từng vòng.

## 9. Tránh chạy hai cơ chế quản lý lịch sử cùng lúc

Một nguyên nhân phổ biến của lịch sử bị trộn hoặc lặp là ứng dụng vừa dùng Session Memory vừa tự quản lý message history.

Không nên đồng thời:

- Dùng SessionAdvisors để tự động đọc và ghi message.
- Tự append lại cùng user message/assistant response vào session sau mỗi call.
- Đưa một bản history thủ công vào prompt trong khi Session Memory cũng chèn active view.
- Đăng ký MessageChatMemoryAdvisor và SessionMemoryAdvisor cho cùng một conversation.

Điều này có thể khiến một lượt xuất hiện hai lần, tool transcript bị nhân đôi hoặc prompt có hai bản system/history khác nhau.

Trong Spring AI 2.1.0, MessageChatMemoryAdvisor và API ChatMemory đã deprecated để chuyển sang Session Memory. Với code mới, chọn một cơ chế quản lý lịch sử rõ ràng. Nếu đang migration, không chạy song song hai cơ chế trên cùng một luồng session trừ khi có kế hoạch chuyển dữ liệu và ranh giới trách nhiệm cụ thể.

## 10. Phân biệt lịch sử nội bộ của ToolCallingAdvisor và Session Memory

ToolCallingAdvisor có thể tự giữ transcript của các vòng tool trong một lượt. Khi Session Memory được đặt bên trong loop, Session Memory cũng quản lý lịch sử qua từng vòng. Nếu cả hai cùng thêm toàn bộ transcript, prompt có thể lặp message.

Với auto-registered ToolCallingAdvisor, DefaultChatClient nhận biết MemoryAdvisor đặt bên trong loop và tự tắt internal conversation history để memory advisor quản lý các vòng. Nếu tự khởi tạo ToolCallingAdvisor thủ công, phải cấu hình disableInternalConversationHistory() khi memory advisor nằm bên trong loop.

Ví dụ:

```java
ToolCallingAdvisor toolLoop = ToolCallingAdvisor.builder()
    .disableInternalConversationHistory()
    .advisorOrder(Ordered.HIGHEST_PRECEDENCE + 300)
    .build();

SessionTurnAdvisor turnAdvisor =
    SessionTurnAdvisor.builder(sessionService).build();

SessionMemoryAdvisor memoryAdvisor =
    SessionMemoryAdvisor.builder(sessionService).build();

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(turnAdvisor, toolLoop, memoryAdvisor)
    .build();
```

Đây là cấu hình thủ công để minh họa trách nhiệm. Khi tự tạo ToolCallingAdvisor, cần bảo đảm SessionTurnAdvisor, tool loop và memory advisor có order tương ứng, đồng thời cấu hình tool manager và compaction theo ứng dụng. Với ứng dụng thông thường, ưu tiên SessionAdvisors.builder(...) để tránh phải lắp sai thứ tự.

## 11. Trộn lịch sử giữa các cuộc hội thoại

Session Memory cần một session ID trên mọi request. Spring AI không dùng một session mặc định chung khi thiếu ID; thiếu session ID sẽ gây lỗi. Đây là hành vi có chủ đích vì một session dùng chung có thể làm lẫn lịch sử của nhiều người dùng.

Các lỗi thường gặp:

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Hard-code một session ID cho mọi request | Mọi người dùng cùng ghi vào một history | Tạo session riêng cho mỗi conversation |
| Dùng user ID làm session ID cho mọi cuộc trò chuyện | Các chủ đề khác nhau của cùng người dùng bị trộn | Tạo conversation/session ID riêng; lưu owner mapping |
| Tạo UUID mới ở mỗi request | Mỗi lượt bắt đầu với history rỗng | Lưu và dùng lại session ID của conversation |
| Tin session ID client gửi mà không xác minh owner | Người khác có thể đọc/ghi session không thuộc họ | Resolve session từ conversation registry phía server |
| Không gọi SessionAdvisors.session(sessionId) | Memory advisor không có session để đọc/ghi | Truyền session ID cho từng call |
| Dùng InMemorySessionRepository trong nhiều instance production | Mỗi instance có history riêng và mất dữ liệu khi restart | Dùng JDBC hoặc repository dùng chung |

Tạo session ID ở server khi mở cuộc hội thoại. Lưu mapping conversationId -> owner/principal -> sessionId trong kho dữ liệu có kiểm soát. Với mỗi request, xác thực principal, kiểm tra quyền sở hữu conversation và lấy session ID nội bộ. Không dùng trực tiếp giá trị do client gửi làm căn cứ phân quyền.

Ví dụ:

```java
String sessionId = conversationRepository
    .requireOwnedSessionId(authenticatedPrincipal, conversationId);

String answer = chatClient.prompt()
    .user(question)
    .advisors(SessionAdvisors.session(sessionId))
    .call()
    .content();
```

requireOwnedSessionId(...) là logic của ứng dụng. Nó phải từ chối conversation không tồn tại hoặc không thuộc principal hiện tại. SessionAdvisors.session(...) chỉ truyền session ID vào advisor context; nó không thay thế authorization của ứng dụng.

## 12. Không chạy đồng thời hai call trên cùng session

Session event log ghi các lượt theo thứ tự. Spring AI Session Memory yêu cầu một ChatClient call cho mỗi session tại một thời điểm. Nếu hai request cùng session chạy đồng thời, message của chúng có thể xen lẫn. Với tool call đang chờ kết quả, request thứ hai có thể khiến session xử lý một tool call chưa hoàn tất như một lượt bị bỏ dở.

Một tình huống lỗi:

```text
Request A: User "Tìm nguyên nhân lỗi 503"
Request A: Assistant yêu cầu gọi tool getDeploymentStatus

Request B: User "Còn rollback thì sao?"
Request B: SessionTurnAdvisor thấy tool call A chưa có kết quả

Request A: Tool result thực tế đến muộn
```

Lịch sử có thể chứa tool call/result không còn khớp với thứ tự dự kiến. Vì vậy, hãy tuần tự hóa request theo session ID:

- Dùng keyed lock hoặc queue có key là session ID.
- Chỉ cho một call đang thực thi trong một session.
- Các session khác nhau vẫn có thể chạy song song.
- Đặt timeout và xử lý queue đầy để tránh giữ request vô hạn.
- Nếu request bị hủy, ghi nhận trạng thái turn và xử lý tool call đang chờ theo policy trước khi nhận lượt tiếp theo.

Không dùng một synchronized toàn cục cho mọi session nếu không cần thiết; cách đó làm giảm throughput giữa những người dùng độc lập.

## 13. Giữ tool call và tool result thành một cặp

Tool call là một phần của lịch sử hội thoại. Nếu prompt có assistant message yêu cầu gọi tool nhưng thiếu tool result tương ứng, model có thể lặp lại lời gọi hoặc suy luận dựa trên một thao tác chưa hoàn tất.

Session Memory lưu tool calls và tool results để bảo toàn tool loop. EventFilter cũng có guard để không đưa một tool call vào prompt nếu thiếu counterpart của nó. Vì vậy:

- Không tự lọc bỏ tool result chỉ vì nó không phải user/assistant text.
- Không serialize session history bằng DTO chỉ giữ UserMessage và AssistantMessage nếu ứng dụng có tool calling.
- Không tự thêm tool result lần nữa nếu advisor đã ghi nó.
- Với returnDirect hoặc tool loop kết thúc mà không có model round tiếp theo, SessionTurnAdvisor xử lý việc ghi tool result cuối.
- Khi request bị dừng giữa chừng, kiểm tra session có tool call đang chờ hay không trước khi chấp nhận request tiếp theo.

Nếu cần lưu lịch sử ra hệ thống khác, phải giữ đủ loại message/event và thứ tự. Không flatten tool call thành một câu văn rồi coi đó là lịch sử tương đương.

## 14. Dùng state theo request, không dùng mutable field trong advisor singleton

Một advisor instance có thể được dùng cho nhiều request đồng thời. Nếu lưu currentSessionId, currentRequestId, lastResponse hoặc iteration vào mutable field của advisor, request A có thể ghi đè state của request B.

Ví dụ thiết kế sai:

```java
public final class DebugAdvisor implements CallAdvisor {

    private String currentSessionId;
    private int iteration;

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {
        currentSessionId = readSessionId(request);
        iteration++;
        return chain.nextCall(request);
    }
}
```

Đây là state chia sẻ giữa các lần gọi. Kết quả có thể phụ thuộc vào request nào chạy trước hoặc thread nào ghi sau.

Hãy giữ advisor stateless. Dữ liệu theo request nên nằm trong advisor context của ChatClientRequest/ChatClientResponse; context được truyền qua chain và được cập nhật bằng API updateContext(...). Với dữ liệu cần tồn tại qua nhiều vòng recursive, dùng session/event store hoặc context của call theo đúng vòng đời. Với dữ liệu cần tồn tại qua nhiều request, dùng repository/cache có khóa theo session/principal và có kiểm soát đồng thời.

Không dùng ThreadLocal để thay thế request context trong luồng reactive hoặc streaming; request có thể đổi thread khi stream được thực thi.

## 15. Cấu hình giới hạn vòng lặp và tool execution

Tool loop cần có giới hạn về số lần gọi, thời gian và chi phí. Nếu model liên tục yêu cầu tool hoặc tool trả dữ liệu khiến model không thể kết thúc, một request có thể tiêu tốn nhiều token và thời gian.

Các biện pháp:

- Cấu hình tool-call limit phù hợp trong ToolCallingManager/cơ chế tool calling của phiên bản đang dùng.
- Đặt timeout cho tool và cho toàn request.
- Giới hạn số lần retry của advisor kiểm tra output.
- Dùng ToolExecutionEligibilityChecker phù hợp nếu provider có finish reason đặc thù; mặc định ToolCallingAdvisor tiếp tục khi response có tool calls.
- Trả lỗi rõ ràng khi vượt giới hạn; không giả vờ rằng model đã hoàn tất tác vụ.
- Ghi nhận số model round, tool call count, token usage và elapsed time.
- Với tool có side effect, dùng idempotency key và xác nhận hành động theo policy.

Không đặt checker luôn trả true. Checker phải kết thúc loop khi response không còn tool call hoặc khi trạng thái cho biết không được tiếp tục. Nếu thay checker, test cả response có tool call, response cuối bình thường, null response và trường hợp provider trả finish reason không như mong đợi.

## 16. Phân biệt blocking và streaming advisor

Với CallAdvisor, chain.nextCall(request) trả về response sau khi phần chain bên dưới hoàn tất. Với StreamAdvisor, chain.nextStream(request) trả về một Flux; code ngay sau lời gọi đó chạy khi stream được tạo, không phải khi toàn bộ stream đã kết thúc.

Ví dụ sai:

```java
@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain) {

    Flux<ChatClientResponse> response = chain.nextStream(request);
    audit.markCompleted(); // Sai: stream chưa chắc đã hoàn tất.
    return response;
}
```

Cách làm phù hợp:

```java
@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request,
        StreamAdvisorChain chain) {

    return chain.nextStream(request)
        .doOnNext(this::observeChunk)
        .doOnComplete(() -> audit.markCompleted())
        .doOnError(audit::markFailed);
}
```

Nếu cần aggregate toàn bộ response để đo usage hoặc ghi audit, dùng ChatClientMessageAggregator hoặc xử lý terminal signal phù hợp. Không block stream chỉ để chờ response nếu ứng dụng đang dùng reactive execution.

## 17. Quy trình chẩn đoán từng bước

Khi gặp vòng lặp hoặc history bị trộn, thực hiện theo thứ tự:

1. **Tái hiện bằng một session test:** dùng một query cố định, một principal giả lập và một tool đơn giản.
2. **Đếm số ChatClient call và model round:** phân biệt một call có nhiều tool round với nhiều call độc lập.
3. **Liệt kê advisor chain:** ghi getName() và getOrder() của từng advisor sau khi cấu hình; xác định recursive boundary.
4. **Tính số lần chạy dự kiến:** advisor trước loop chạy một lần; advisor sau loop chạy theo từng vòng.
5. **Kiểm tra custom advisor:** tìm lời gọi chatClient.prompt() bên trong advisor, lời gọi chain.nextCall() không có giới hạn và state mutable trong field.
6. **Kiểm tra session ID:** xác minh request nào cũng có session ID đúng và mapping owner/principal chính xác.
7. **Kiểm tra memory mechanism:** xác nhận chỉ một cơ chế quản lý history ghi cùng conversation.
8. **Kiểm tra tool transcript:** đối chiếu từng tool call với tool result và thứ tự event.
9. **Kiểm tra concurrency:** gửi hai request đồng thời cùng session và xác minh queue/lock đang tuần tự hóa.
10. **Kiểm tra streaming riêng:** đo thời điểm stream complete/error, không dùng timing của lúc Flux được tạo.

Thử thêm ba cấu hình test: không có tool, một tool chỉ gọi một lần, và một tool được model yêu cầu nhiều vòng. Ba cấu hình này giúp tách lỗi advisor chain khỏi lỗi tool provider hoặc model.

## 18. Ma trận lỗi và hướng xử lý

| Quan sát | Nguyên nhân khả dĩ | Hướng xử lý |
|---|---|---|
| Stack trace lặp cùng advisor | Advisor gọi lại ChatClient | Dùng chain.nextCall() hoặc sub-chain có giới hạn |
| Một advisor xuất hiện N lần cho một request | Advisor nằm trong recursive boundary | Đổi order nếu chỉ cần chạy một lần |
| RAG search lặp sau từng tool result | RAG advisor ở bên trong tool loop | Chuyển retrieval ra ngoài loop nếu không cần chạy lại |
| Tool call lặp cùng arguments | Tool result không giúp model tiến triển hoặc loop limit thiếu | Kiểm tra output tool, schema, checker và tool-call limit |
| Lịch sử trống mỗi lượt | Session ID thay đổi hoặc thiếu | Lấy session ID từ conversation registry |
| Lịch sử của người khác xuất hiện | Dùng chung session ID hoặc thiếu owner check | Tách session và kiểm tra principal |
| Message bị nhân đôi | Session Memory và manual append cùng ghi | Chọn một write path |
| Tool result bị thiếu | Custom filter/repository loại tool event | Giữ đầy đủ tool event và kiểm tra serializer |
| History lẫn giữa hai request cùng session | Concurrent calls | Serialize theo session ID |
| Audit hoàn tất trước stream | Xử lý sau nextStream() ngay lập tức | Dùng doOnComplete/doFinally |
| Token/latency tăng bất thường | Retry, RAG hoặc tool loop lặp | Đếm vòng, đặt budget và theo dõi metrics |

## 19. Quan sát advisor và session mà không làm lộ dữ liệu

Spring AI cung cấp observation cho ChatClient và advisor. Có thể dùng trace để xác định advisor nào tốn thời gian và thứ tự thực thi. Nên ghi:

- Tên advisor và order.
- Request/trace ID giả danh.
- Session ID đã pseudonymize hoặc correlation ID không thể dùng để truy cập session.
- Số model round, số tool call và số retrieval.
- Thời gian từng advisor, tổng thời gian call và thời gian tool.
- Số message/event trong active view.
- Kết quả compaction và số token ước lượng.
- Lỗi kết thúc loop, tool timeout hoặc vượt giới hạn.

Không log toàn bộ prompt, completion, session history hoặc tool arguments nhạy cảm trong production. Prompt/completion logging thường tắt mặc định vì nội dung có thể chứa dữ liệu riêng tư. Nếu bật để điều tra, cần giới hạn môi trường, thời gian, quyền truy cập và chính sách masking.

Các metric hữu ích:

| Metric | Mục đích |
|---|---|
| chat_client_calls_total | Số request ChatClient |
| chat_model_rounds_per_call | Số vòng model trong mỗi call |
| tool_calls_per_round | Số tool call mỗi vòng |
| advisor_invocations_total | Số lần advisor chạy theo tên/order |
| rag_retrievals_per_call | Số lần retrieval trong một call |
| session_active_events | Số event history được đọc |
| session_duplicate_message_detected | Dấu hiệu message bị ghi lặp |
| session_concurrent_call_rejected | Request bị chặn/đưa vào queue do cùng session đang chạy |
| tool_loop_limit_exceeded | Số lần vượt giới hạn tool loop |
| advisor_retry_exhausted | Số lần hết số lần retry |

Giữ metric label cardinality thấp. Không gắn raw query, raw session ID, principal ID hoặc source text vào label.

## 20. Kiểm thử hồi quy cho thứ tự advisor

Tạo một advisor giả lập ghi lại số lần chạy. Đặt một advisor ở trước tool loop và một advisor ở trong loop. Dùng model giả lập trả về một tool call rồi một final answer.

Kết quả mong đợi:

| Advisor | Vị trí | Số lần dự kiến |
|---|---|---:|
| Whole-call observer | Trước ToolCallingAdvisor | 1 |
| Tool-round observer | Sau ToolCallingAdvisor | Số model round |
| SessionTurnAdvisor | Bên ngoài loop | 1 |
| SessionMemoryAdvisor | Bên trong loop | Mỗi model round |

Test cần assert số lần chạy, không chỉ assert nội dung câu trả lời. Khi đổi order, cập nhật expected invocation count để phát hiện việc advisor vô tình đi qua recursive boundary.

## 21. Kiểm thử session isolation và lịch sử không bị trộn

Tạo hai session riêng:

```java
String sessionA = "test-session-a";
String sessionB = "test-session-b";

chatClient.prompt()
    .user("Dự án của tôi dùng PostgreSQL.")
    .advisors(SessionAdvisors.session(sessionA))
    .call()
    .content();

chatClient.prompt()
    .user("Dự án của tôi dùng MongoDB.")
    .advisors(SessionAdvisors.session(sessionB))
    .call()
    .content();
```

Ở lượt tiếp theo, gửi một câu hỏi phụ thuộc history vào mỗi session. Xác minh session A chỉ chứa thông tin PostgreSQL và session B chỉ chứa thông tin MongoDB. Không chỉ kiểm tra câu trả lời cuối; nên kiểm tra active view hoặc prompt fixture mà model nhận được.

Thêm các test:

- Thiếu session ID phải bị từ chối, không tự dùng session mặc định.
- Principal B không thể dùng conversation ID thuộc principal A.
- Hai request cùng session được tuần tự hóa.
- Một request session khác vẫn có thể chạy đồng thời.
- User message không bị append hai lần.
- Tool call và tool result vẫn là cặp hợp lệ sau khi đọc history.
- Session mới có active view rỗng.

## 22. Phiên bản và persistence

Session Memory 2.1 lưu lịch sử như append-only event log và tạo active view cho model. SessionRepository có implementation in-memory cho test và JDBC cho production. ChatClient không tự giữ state hội thoại; advisor đọc và ghi session thông qua SessionService.

Các lưu ý:

- InMemorySessionRepository không chia sẻ dữ liệu giữa instance và mất khi process restart; chỉ dùng cho test/demo.
- Với nhiều instance production, dùng JDBC repository hoặc một repository dùng chung phù hợp.
- Không chạy song song nhiều phiên bản schema/session adapter mà không kiểm tra tương thích event.
- Compaction tạo boundary cho active view, không xóa log gốc.
- Khi migration từ ChatMemory sang Session Memory, kiểm tra lại session ID, tool events, active view và advisor order.

Nếu chỉ một instance có lịch sử đúng còn instance khác trả history rỗng, hãy kiểm tra repository backend và datasource/namespace trước khi sửa advisor order.

## 23. Checklist trước khi đóng sự cố

- [ ] Advisor chain được liệt kê theo getOrder() thực tế.
- [ ] Recursive boundary được xác định rõ.
- [ ] Advisor cần chạy một lần nằm trước recursive advisor.
- [ ] Advisor cần chạy mỗi vòng nằm sau recursive advisor.
- [ ] Custom advisor không gọi lại ChatClient cùng chain một cách vô hạn.
- [ ] Recursive retry có giới hạn và điều kiện dừng.
- [ ] State theo request nằm trong advisor context/session store, không nằm trong mutable singleton field.
- [ ] SessionTurnAdvisor và SessionMemoryAdvisor được cấu hình đúng vai trò.
- [ ] Chỉ một cơ chế ghi conversation history được sử dụng cho mỗi luồng.
- [ ] Session ID được tạo ở server và xác minh owner trên mọi request.
- [ ] Mỗi session chỉ có một ChatClient call đang chạy tại một thời điểm.
- [ ] Tool call và tool result được giữ đúng thứ tự, không bị lọc rời nhau.
- [ ] RAG advisor chỉ chạy trong tool loop khi thực sự cần retrieval mỗi vòng.
- [ ] Streaming advisor xử lý completion/error trên terminal signal của Flux.
- [ ] Metrics xác nhận số vòng và số retrieval nằm trong ngân sách dự kiến.
- [ ] Prompt/history logging không làm lộ dữ liệu nhạy cảm.

Vòng gọi lặp, advisor order sai và lịch sử bị trộn là ba vấn đề liên quan nhưng cần chẩn đoán riêng. Hãy tìm recursive boundary để biết advisor nào chạy một lần và advisor nào chạy nhiều lần; kiểm tra session ID và cơ chế ghi history để bảo đảm đúng conversation; cuối cùng xác minh concurrency và tool transcript. Khi các ranh giới này rõ ràng, pipeline RAG sẽ dễ dự đoán hơn, tránh retrieval/model call lặp không cần thiết và giữ lịch sử của từng cuộc hội thoại độc lập.

## Tài liệu tham khảo

- [Spring AI 2.1.0 — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [Spring AI 2.1.0 — Recursive Advisors](https://docs.spring.io/spring-ai/reference/api/advisors-recursive.html)
- [Spring AI 2.1.0 — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI 2.1.0 — ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI 2.1.0 — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI 2.1.0 — Observability](https://docs.spring.io/spring-ai/reference/observability/)
