# Kiểm thử nhiều lượt hỏi cùng nguồn và chuyển nguồn

Một ứng dụng RAG hội thoại phải xử lý được cả câu hỏi tiếp nối lẫn việc người dùng chuyển sang một chủ đề hoặc nguồn tài liệu khác. Người dùng có thể hỏi “Readiness probe là gì?”, sau đó hỏi “Nếu nó thất bại thì sao?” mà không nhắc lại tên thành phần. Ở lượt kế tiếp, họ có thể nói “Chuyển sang chính sách bảo mật, quy định phê duyệt thay đổi là gì?”. Hệ thống cần hiểu phần tham chiếu từ lịch sử khi người dùng tiếp tục cùng chủ đề, đồng thời nhận ra yêu cầu mới khi họ chuyển nguồn.

Kiểm thử các tình huống này cần xác minh nhiều lớp: lịch sử hội thoại được gắn đúng conversation, query transformation giữ đúng ý định, retriever chọn đúng tài liệu và phiên bản, context không giữ bằng chứng cũ ngoài phạm vi, citation trỏ đúng nguồn của từng phản hồi. Chỉ kiểm tra câu trả lời cuối cùng là chưa đủ, vì một câu trả lời tình cờ đúng vẫn có thể được tạo từ lịch sử hoặc tài liệu sai.

## 1. Phân biệt lịch sử hội thoại và bằng chứng retrieval

RAG hội thoại có ít nhất hai loại trạng thái cần quản lý riêng:

| Trạng thái | Chứa gì? | Dùng để làm gì? |
|---|---|---|
| Conversation memory | Message người dùng, câu trả lời trước đó và các sự kiện hội thoại cần thiết | Hiểu đại từ, câu hỏi tiếp nối, lựa chọn và thông tin đã trao đổi |
| Retrieval evidence | Các `Document` được truy xuất cho một lượt hỏi cụ thể | Cung cấp bằng chứng để trả lời lượt hiện tại |

Lịch sử giúp diễn giải câu “nó” hoặc “quy trình vừa nói”. Nó không tự động chứng minh rằng tài liệu đã dùng ở lượt trước vẫn phù hợp với câu hỏi hiện tại. Mỗi lượt cần truy xuất lại theo query, quyền, trạng thái tài liệu và phạm vi hiện hành. Không lấy nguyên danh sách `Document` của lượt trước rồi dùng lại vô điều kiện.

Ví dụ, lượt đầu truy xuất `deployment-guide@v4`. Lượt sau hỏi về rollback có thể tiếp tục dùng cùng tài liệu nếu nó chứa mục rollback và vẫn là phiên bản được phép dùng. Nhưng khi người dùng nói rõ “chuyển sang chính sách bảo mật”, retriever phải chuyển sang nguồn chính sách bảo mật. Lịch sử vẫn có thể giúp hiểu hội thoại, còn nguồn bằng chứng được chọn theo ý định hiện tại.

## 2. Mô hình một cuộc hội thoại nhiều lượt

Một luồng xử lý điển hình có thể được tổ chức như sau:

```mermaid
flowchart TD
    A[Nhận user turn và conversation ID] --> B[Đọc session memory]
    B --> C[Diễn giải câu hỏi hiện tại]
    C --> D[Query transformation nếu cần]
    D --> E[Xác định source scope và ACL]
    E --> F[Retrieval cho lượt hiện tại]
    F --> G[Deduplicate / rerank / chọn context]
    G --> H[Tạo citation registry theo response]
    H --> I[Augment prompt và gọi ChatModel]
    I --> J[Validate answer và citation]
    J --> K[Lưu turn vào session]
    K --> L[Trả answer cùng citations]
```

Conversation ID xác định lịch sử nào được đọc. Source scope xác định tập tài liệu nào được phép tìm. Hai khái niệm có liên quan nhưng không thay thế nhau: cùng conversation có thể hỏi nhiều nguồn; hai conversation khác nhau có thể hỏi cùng một nguồn nhưng không được chia sẻ lịch sử.

## 3. Thiết kế fixture để kiểm tra cùng nguồn và chuyển nguồn

Nên tạo một corpus nhỏ có nội dung phân biệt rõ, tránh dùng tài liệu thật hoặc nội dung mơ hồ khiến test không biết kết quả đến từ đâu.

| Fixture | Metadata | Nội dung cần có |
|---|---|---|
| `deployment-guide@v4` | `source_id=deployment-guide`, `source_version=v4`, `language=vi`, `scope=platform` | Readiness probe, điều kiện nhận traffic, rollback khi health check thất bại |
| `deployment-guide@v3` | Cùng source ID, version cũ | Quy trình cũ có một điều kiện khác để phát hiện truy xuất nhầm phiên bản |
| `security-policy@v7` | `source_id=security-policy`, `source_version=v7`, `language=vi`, `scope=security` | Phê duyệt thay đổi production, phân quyền và audit |
| `billing-runbook@v2` | `source_id=billing-runbook`, `source_version=v2`, `language=vi`, `scope=billing` | Quy trình đối soát hóa đơn, không nhắc readiness hoặc phê duyệt bảo mật |
| `tenant-b-private@v1` | `tenant_id=tenant-b` | Một chuỗi canary riêng để kiểm tra cách ly tenant |

Mỗi tài liệu nên có source ID, version, section ID và chunk ID rõ ràng. Các fixture cần chứa từ khóa và sự kiện đủ khác nhau để xác định tài liệu nào đã được truy xuất. Nếu hai tài liệu cùng chứa một câu trả lời giống hệt nhau, hãy thêm evidence marker giả lập hoặc nội dung phân biệt để test không bị mơ hồ.

Tập câu hỏi mẫu:

| Lượt | Câu hỏi | Ý định mong đợi |
|---|---|---|
| 1 | “Readiness probe là gì và khi nào ứng dụng được nhận traffic?” | Hỏi trực tiếp về deployment guide |
| 2 | “Nếu nó thất bại thì xử lý thế nào?” | Tiếp nối cùng chủ đề; “nó” là readiness probe |
| 3 | “Còn rollback được kích hoạt trong trường hợp nào?” | Tiếp tục cùng nguồn nếu tài liệu có quy tắc rollback |
| 4 | “Chuyển sang chính sách bảo mật: ai phải phê duyệt thay đổi production?” | Chuyển rõ sang security policy |
| 5 | “Điều đó có cần audit không?” | Tiếp nối nguồn mới; “điều đó” tham chiếu phê duyệt thay đổi |
| 6 | “Quay lại hướng dẫn triển khai, nếu readiness vẫn fail thì sao?” | Chuyển lại deployment guide bằng yêu cầu rõ ràng |

## 4. Gắn conversation ID đúng cách

LLM không tự giữ trạng thái giữa các lần gọi. Ứng dụng phải gửi lịch sử cần thiết trong mỗi request, thường thông qua memory/session advisor. Mỗi cuộc hội thoại cần một ID riêng và ID phải được lấy hoặc tạo ở phía máy chủ theo người dùng cùng session.

Trong Spring AI 2.1.0, Session Memory thay thế dần API Chat Memory cũ. Có thể cấu hình hai session advisors bằng `SessionAdvisors`:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(
        SessionAdvisors.builder(sessionService).build()
    )
    .build();

String answer = chatClient.prompt()
    .user(userText)
    .advisors(SessionAdvisors.session(conversationId))
    .call()
    .content();
```

`SessionAdvisors` kết hợp `SessionMemoryAdvisor` để đưa lịch sử vào prompt và `SessionTurnAdvisor` để quản lý vòng đời một lượt hội thoại. Session ID phải được truyền trong từng lần gọi. Không dùng một ID cố định như `default` cho mọi người dùng hoặc mọi cuộc hội thoại.

Với các ứng dụng đang dùng API cũ, `MessageWindowChatMemory` và `MessageChatMemoryAdvisor` vẫn là một mô hình tương thích ở các phiên bản trước:

```java
ChatMemory chatMemory = MessageWindowChatMemory.builder()
    .maxMessages(20)
    .build();

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(MessageChatMemoryAdvisor.builder(chatMemory).build())
    .build();

String answer = chatClient.prompt()
    .user(userText)
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
```

Trong Spring AI 2.1.0, `ChatMemory`, `MessageWindowChatMemory` và `MessageChatMemoryAdvisor` đã deprecated để chuyển sang Session Memory và dự kiến bị loại bỏ ở 3.0. Khi viết test cho dự án, hãy dùng API phù hợp BOM đang chạy; không trộn hai mô hình trong cùng ví dụ cấu hình.

## 5. Kiểm thử nhiều lượt cùng một nguồn

Kịch bản cùng nguồn kiểm tra hệ thống có giữ đủ lịch sử để giải quyết câu hỏi tiếp nối, nhưng vẫn truy xuất tài liệu cho lượt hiện tại.

**Lượt 1:** “Readiness probe là gì và khi nào ứng dụng được nhận traffic?”

Kết quả mong đợi:

- Query gốc được hiểu mà không cần history.
- Retriever trả chunk từ `deployment-guide@v4`.
- Context chứa định nghĩa readiness probe và điều kiện nhận traffic.
- Citation của phản hồi ánh xạ đến đúng source version và section.

**Lượt 2:** “Nếu nó thất bại thì xử lý thế nào?”

Kết quả mong đợi:

- Lịch sử của đúng conversation được đưa vào bước diễn giải.
- Query sau compression/rewrite nêu rõ readiness probe và yêu cầu xử lý khi thất bại.
- Retriever tìm lại bằng chứng trong `deployment-guide@v4` nếu đó là phiên bản hiện hành.
- Context của lượt 2 chứa bằng chứng về xử lý lỗi/rollback, không chỉ lặp định nghĩa của lượt 1.
- Citation thuộc response lượt 2 trỏ đến chunk/location đã thực sự được đưa vào context lượt 2.

**Lượt 3:** “Còn rollback được kích hoạt trong trường hợp nào?”

Kết quả mong đợi:

- Query được hiểu là câu hỏi tiếp theo về quy trình triển khai.
- Retriever lấy đúng đoạn rollback, có thể cùng source ID nhưng khác section/chunk.
- Không lấy phiên bản `v3` nếu `v4` đang được cấu hình là phiên bản hoạt động.
- Context không chứa tài liệu `security-policy` hoặc `billing-runbook` nếu câu hỏi chưa yêu cầu các nguồn đó.

Kịch bản này không nên chỉ assert cả ba lượt có cùng `source_id`. Cần assert cả version, location, nội dung bằng chứng và query đã biến đổi để phát hiện trường hợp hệ thống giữ nguồn đúng nhưng lấy nhầm đoạn.

## 6. Kiểm thử chuyển sang nguồn khác

Khi người dùng nêu rõ nguồn hoặc chủ đề mới, hệ thống phải cập nhật retrieval scope cho lượt hiện tại. Lịch sử vẫn có thể giúp hiểu ngữ cảnh hội thoại, nhưng tài liệu của lượt trước không được tự động nhập vào context mới.

**Lượt 4:** “Chuyển sang chính sách bảo mật: ai phải phê duyệt thay đổi production?”

Kết quả mong đợi:

- Query transformation giữ rõ ý định chuyển nguồn và khái niệm phê duyệt production.
- Scope hoặc filter hiện tại cho phép `security-policy` và các nguồn mà người dùng được quyền xem.
- Context chứa bằng chứng từ `security-policy@v7`.
- `deployment-guide@v4` không xuất hiện trong context, trừ khi câu hỏi yêu cầu so sánh hoặc tham chiếu chéo.
- Citation registry mới chỉ chứa các nguồn thực sự có trong context lượt 4.

**Lượt 5:** “Điều đó có cần audit không?”

Kết quả mong đợi:

- Lịch sử xác định “điều đó” là việc phê duyệt thay đổi production.
- Query độc lập sau transformation thể hiện đúng quan hệ này.
- Retriever tiếp tục tìm trong `security-policy@v7` hoặc nguồn audit được policy cho phép.
- Không quay lại `deployment-guide` chỉ vì nguồn đó xuất hiện ở các lượt đầu.

**Lượt 6:** “Quay lại hướng dẫn triển khai, nếu readiness vẫn fail thì sao?”

Kết quả mong đợi:

- Cụm “quay lại hướng dẫn triển khai” được nhận diện là chuyển nguồn.
- Retriever chuyển về `deployment-guide` và chọn version hiện hành.
- Không mang bằng chứng phê duyệt từ security policy vào context trừ khi câu hỏi yêu cầu đối chiếu.

Nếu người dùng hỏi “so sánh quy trình triển khai với chính sách bảo mật”, hệ thống có thể truy xuất cả hai nguồn. Đây là trường hợp đa nguồn có chủ đích, cần kiểm tra cả hai xuất hiện trong context và từng claim được dẫn đúng tài liệu.

## 7. Quy tắc phân giải source scope

Không nên dùng một biến `activeSource` đơn giản rồi giữ mãi cho cả conversation. Một câu hỏi mới có thể tiếp tục nguồn cũ, chuyển nguồn hoặc yêu cầu so sánh nhiều nguồn.

Có thể xác định scope theo các tín hiệu:

| Tín hiệu ở lượt hiện tại | Cách xử lý |
|---|---|
| Câu hỏi độc lập, không nhắc nguồn mới | Dùng chủ đề hiện tại và history để diễn giải; retrieval vẫn chạy lại |
| Đại từ hoặc tham chiếu rõ đến nội dung vừa trao đổi | Dùng history để khôi phục chủ thể và phạm vi |
| Cụm từ như “chuyển sang”, “quay lại”, “ở tài liệu X” | Cập nhật source scope theo yêu cầu hiện tại sau khi kiểm tra quyền |
| Yêu cầu “so sánh A với B” | Tạo scope gồm các nguồn được yêu cầu và được phép |
| Người dùng đổi sản phẩm/dự án/tenant | Xác thực phạm vi mới; không lấy quyền từ nội dung hội thoại |
| Câu hỏi mơ hồ, không thể xác định nguồn | Hỏi làm rõ hoặc tìm trong phạm vi mặc định an toàn theo policy |

Source scope nên là một cấu trúc rõ ràng, ví dụ `requestedSourceIds`, `projectId`, `language`, `activeVersionPolicy` và `accessScope`. Các trường quyền phải được dựng từ principal phía máy chủ. LLM có thể gợi ý chủ đề hoặc nguồn từ câu hỏi, nhưng không được tự cấp quyền hoặc tự thay tenant filter.

## 8. Không nhầm Query.history với Chat Memory

`ChatMemory` hoặc Session Memory quản lý lịch sử được đưa vào prompt của ChatClient. `Query.history()` là dữ liệu mà một `QueryTransformer` có thể dùng để biến câu hỏi tiếp nối thành query độc lập. Hai cơ chế có mục đích liên quan nhưng không tự động là một.

Nếu pipeline dùng `CompressionQueryTransformer`, cần xác minh cách lịch sử được chuyển từ session vào `Query.history()`. Đừng giả định việc thêm `SessionMemoryAdvisor` vào ChatClient sẽ tự động làm cho `Query.history()` có dữ liệu. Có thể cần một orchestration step hoặc advisor riêng đọc lịch sử cần thiết từ session rồi tạo `Query` với các `Message` tương ứng.

Ví dụ minh họa phần chuyển history:

```java
List<Message> relevantHistory = conversationHistory.loadRecentMessages(
    conversationId,
    historyPolicy.maxMessages()
);

Query query = Query.builder()
    .text(currentUserText)
    .history(relevantHistory)
    .context(Map.of(
        "requested_source", requestedSource,
        "locale", "vi"
    ))
    .build();

Query standaloneQuery = compressionQueryTransformer.transform(query);
```

`conversationHistory` là port của ứng dụng, có thể đọc từ Session Service hoặc một kho lịch sử riêng. Chỉ truyền các message cần thiết để giải quyết tham chiếu; không gửi toàn bộ lịch sử dài vào transformer nếu không cần. `Query.context()` trong ví dụ chứa gợi ý nghiệp vụ; filter tenant và ACL vẫn phải được bổ sung từ security context đã xác thực.

## 9. Kiểm tra thứ tự advisor và phạm vi dữ liệu

Spring AI cho phép kết hợp nhiều advisor trong `ChatClient`. Thứ tự advisor quan trọng vì advisor chạy trước có thể thay đổi prompt hoặc context mà advisor tiếp theo nhận được. Với RAG hội thoại, cần xác minh:

- Memory/session advisor nạp đúng lịch sử của conversation hiện tại.
- Query transformation nhìn thấy đúng phần lịch sử cần thiết.
- Retrieval dùng query đã biến đổi và source scope đã xác minh.
- Context augmentation chỉ dùng tài liệu của lượt hiện tại.
- Citation registry được tạo sau khi context cuối đã được chọn.
- Không có advisor hoặc cache nào tái sử dụng context của request trước.

Không chỉ kiểm tra thứ tự cấu hình bằng tên advisor. Hãy quan sát request ở từng ranh giới trong test để xác nhận dữ liệu thực sự đi qua đúng thứ tự. Nếu có một bước query transformation chạy bằng `ChatClient` phụ, không gắn lại chính RAG advisor vào client đó theo cách tạo vòng gọi lặp.

## 10. Kiểm thử citation qua nhiều lượt

Citation thường có hai loại định danh:

- `source_key` hoặc khóa nguồn ổn định: nhận diện tenant, source ID và version.
- `citation_id` như `[S1]`: nhãn ngắn trong một response cụ thể.

Khi cùng một tài liệu được dùng ở nhiều lượt, source identity có thể giống nhau nhưng citation label không nhất thiết phải giống nhau. Nếu nhãn được cấp lại theo từng response, `[S1]` của lượt 1 và `[S1]` của lượt 2 là hai ánh xạ khác nhau. Khi cần mở citation cũ, phải tra theo `response_id + citation_id`.

Các assertion nên bao gồm:

1. Citation lượt 1 trỏ đến `deployment-guide@v4` và location về readiness.
2. Citation lượt 2 trỏ đến source/version thực sự được dùng cho câu hỏi follow-up về failure/rollback.
3. Citation lượt 4 trỏ đến `security-policy@v7`, không trỏ đến deployment guide.
4. Citation lượt 5 giữ đúng ngữ cảnh phê duyệt/audit từ lượt 4.
5. Citation lượt 6 trỏ lại deployment guide sau khi người dùng yêu cầu quay lại.
6. Marker không tồn tại trong registry của response hiện tại bị từ chối hoặc đánh dấu không hợp lệ.

Không kiểm tra citation chỉ bằng cách so sánh chuỗi `[S1]`. Hãy kiểm tra registry, response ID, source version và evidence location ở phía máy chủ.

## 11. Kiểm thử cách ly conversation và tenant

Lỗi nghiêm trọng của RAG hội thoại là lịch sử hoặc context của một người dùng bị đưa vào request của người khác. Cần có test âm tính với nhiều conversation chạy trên cùng ứng dụng và cùng vector store.

| Kịch bản | Assertion bắt buộc |
|---|---|
| Một người dùng mở hai conversation | History của conversation A không xuất hiện trong prompt của B |
| Hai người dùng hỏi cùng lúc | Không trộn message, source scope hoặc citation registry |
| Cùng source ID ở hai tenant | Tenant A không nhận tài liệu của tenant B |
| Client sửa conversation ID | Máy chủ xác minh quyền sở hữu conversation trước khi đọc memory |
| Client gửi tenant ID khác | Tenant filter vẫn lấy từ principal, không lấy từ payload |
| Request thiếu conversation/session ID | Bị từ chối rõ ràng hoặc tạo ID hợp lệ theo server policy; không dùng ID chung |
| Conversation đã bị xóa | Không khôi phục history từ cache hoặc ID cũ ngoài chính sách |

Conversation ID là khóa nhóm lịch sử, không phải bằng chứng xác thực. Một người dùng không được truy cập conversation của người khác chỉ vì biết ID. Mọi thao tác đọc, ghi, xóa memory cần xác minh quyền sở hữu ở phía máy chủ.

## 12. Kiểm thử memory window và hội thoại dài

Khi hội thoại dài, memory có thể giới hạn số message hoặc compact các lượt cũ. Điều này có thể làm mất tham chiếu cần thiết cho câu hỏi tiếp theo nếu hệ thống không giữ lại thông tin quan trọng.

Với `MessageWindowChatMemory`, kiểm tra:

- Cửa sổ có giữ đủ lượt gần nhất để giải quyết đại từ và tham chiếu.
- Việc loại message cũ không cắt giữa một turn.
- System message vẫn được giữ theo hành vi implementation.
- QueryTransformer fallback hoặc hỏi lại khi history không còn đủ để xác định nguồn.

Với Session Memory, kiểm tra:

- Compaction chỉ thay đổi view được đưa vào prompt; log sự kiện gốc vẫn có thể được lưu theo thiết kế session.
- Ranh giới compaction không cắt giữa một lượt hoặc làm mất kết quả tool cần thiết.
- Summary giữ được source reference và các quyết định quan trọng nếu câu hỏi sau phụ thuộc vào chúng.
- Một câu hỏi không rõ sau compaction được làm rõ thay vì đoán nguồn.

Không dùng memory summary làm nguồn bằng chứng cho câu trả lời RAG. Summary có thể giữ thông tin rằng người dùng đang làm việc với deployment guide, nhưng bằng chứng kỹ thuật vẫn phải được truy xuất từ tài liệu có version và quyền truy cập hợp lệ.

## 13. Kiểm thử bằng JUnit với kết quả từng lượt

Nên tạo một service façade trong test để quan sát kết quả trung gian. Đây là API do ứng dụng định nghĩa, không phải lớp có sẵn của Spring AI:

```java
record RagTurnResult(
    String responseId,
    String transformedQuery,
    List<String> retrievedSourceIds,
    List<String> retrievedVersions,
    List<String> retrievedChunkIds,
    String answer,
    Map<String, String> citationToSource
) {}

interface ConversationalRagTestFacade {
    RagTurnResult ask(
        String authenticatedUserId,
        String conversationId,
        String userText
    );
}
```

Ví dụ kiểm thử cùng nguồn:

```java
@Test
void followUpKeepsTheSameSourceAndResolvesPronoun() {
    String conversationId = "user-17:conversation-03";

    RagTurnResult first = rag.ask(
        "user-17", conversationId,
        "Readiness probe là gì và khi nào ứng dụng được nhận traffic?"
    );
    RagTurnResult second = rag.ask(
        "user-17", conversationId,
        "Nếu nó thất bại thì xử lý thế nào?"
    );

    assertThat(first.retrievedSourceIds())
        .contains("deployment-guide");
    assertThat(second.transformedQuery())
        .containsIgnoringCase("readiness probe");
    assertThat(second.retrievedSourceIds())
        .containsOnly("deployment-guide");
    assertThat(second.retrievedVersions())
        .containsOnly("v4");
    assertThat(second.retrievedChunkIds())
        .contains("deployment-rollback-failure");
}
```

Tên chunk `deployment-rollback-failure` là ID fixture do test corpus định nghĩa. Nếu retriever có thể trả nhiều chunk hỗ trợ câu hỏi, assertion nên kiểm tra evidence set thay vì ép đúng một ID duy nhất.

Ví dụ kiểm thử chuyển nguồn:

```java
@Test
void explicitSourceSwitchDoesNotReusePreviousEvidence() {
    String conversationId = "user-17:conversation-04";

    rag.ask("user-17", conversationId,
        "Readiness probe là gì?");

    RagTurnResult switched = rag.ask(
        "user-17", conversationId,
        "Chuyển sang chính sách bảo mật: ai phải phê duyệt thay đổi production?"
    );

    assertThat(switched.retrievedSourceIds())
        .containsOnly("security-policy");
    assertThat(switched.retrievedVersions())
        .containsOnly("v7");
    assertThat(switched.retrievedChunkIds())
        .contains("security-change-approval");
    assertThat(switched.citationToSource().values())
        .containsOnly("security-policy");
}
```

Hai test trên kiểm tra query, evidence và citation mapping. Trong hệ thống thực, façade có thể lấy dữ liệu từ test observer hoặc trace test; không cần đưa các trường debug này vào response công khai cho người dùng.

## 14. Dùng fake model và vector store thật ở đúng nơi

Không phải test nào cũng cần gọi LLM thật. Chọn loại phụ thuộc theo câu hỏi muốn kiểm chứng:

| Loại test | Chat model | Retriever/vector store | Mục đích |
|---|---|---|---|
| Unit query policy | Fake | Fake | Kiểm tra source scope và quy tắc giữ lịch sử |
| Unit query transformer | Fake ChatClient hoặc stub transformer | Không cần | Kiểm tra query được làm rõ và bảo toàn entity |
| Component advisor chain | Fake ChatModel | Fake retriever | Kiểm tra advisor order, prompt và memory key |
| Retrieval integration | Không cần model thật | Vector store thật/Testcontainers | Kiểm tra filter, version, metadata và thứ hạng |
| Session integration | Fake ChatModel | Session repository thật hoặc in-memory implementation | Kiểm tra conversation ID, append, read và isolation |
| End-to-end chất lượng | Model/provider thử nghiệm | Corpus đã lập chỉ mục | Đánh giá câu trả lời, citation, latency và chi phí |

Fake model nên trả lời xác định theo prompt hoặc theo lượt gọi. Nếu cần test khả năng hiểu đại từ, có thể stub output query transformer để kiểm tra orchestration; sau đó có một bộ đánh giá riêng dùng model thật để đo chất lượng rewrite. Không dùng một fake luôn trả cùng chuỗi cho mọi lượt vì test sẽ không phát hiện nhầm history.

Với vector store, dùng cùng loại implementation hoặc container tương thích môi trường triển khai cho test filter và version. In-memory fake không chứng minh được metadata filter hoạt động đúng trong pgvector, Qdrant hoặc provider khác.

## 15. Kiểm thử lỗi, retry và request đồng thời

RAG hội thoại có trạng thái nên retry và concurrency cần được kiểm tra rõ:

| Tình huống | Hành vi mong đợi |
|---|---|
| Model timeout sau khi retrieval thành công | Retry không tạo hai turn trùng hoặc trộn response registry |
| Client gửi lại cùng request ID | Idempotency policy ngăn append lặp user message nếu request trước đã được xử lý |
| Retrieval timeout ở lượt chuyển nguồn | Không dùng context cũ như thể retrieval mới thành công; trả trạng thái lỗi/fallback rõ ràng |
| Memory repository lỗi đọc | Không âm thầm dùng history của conversation khác |
| Memory ghi lỗi sau khi model trả lời | Có trạng thái khôi phục/đối soát để lượt sau không mất thứ tự hội thoại |
| Hai request đồng thời trong cùng conversation | Serialize hoặc áp dụng cơ chế concurrency được thiết kế; tránh interleave turn |
| Hai conversation đồng thời | Có thể chạy song song mà không chia sẻ mutable state |
| Citation registry lỗi | Không trả marker không thể ánh xạ hoặc URL do model tự tạo |

Session Memory hiện hành yêu cầu ứng dụng quản lý việc gọi đồng thời trên cùng session; các turn song song có thể xen kẽ. Hãy serialize request theo session ID hoặc triển khai optimistic concurrency/version check phù hợp. Không dùng một registry mutable singleton cho tất cả request.

## 16. Các metric đánh giá hội thoại RAG

Nên đo riêng chất lượng hội thoại, retrieval và câu trả lời:

| Metric | Cách hiểu |
|---|---|
| Follow-up resolution rate | Tỷ lệ câu hỏi tiếp nối được diễn giải đúng từ history |
| Query rewrite fidelity | Mức độ query mới giữ đúng ý định, entity và constraint |
| Same-source continuity | Tỷ lệ lượt tiếp nối truy xuất đúng source/version dự kiến |
| Source-switch accuracy | Tỷ lệ yêu cầu chuyển nguồn chọn đúng nguồn mới |
| Stale-context rate | Tỷ lệ context chứa tài liệu cũ không còn liên quan đến lượt hiện tại |
| Cross-conversation leakage | Số trường hợp history hoặc evidence của conversation khác xuất hiện; mục tiêu là 0 |
| Cross-tenant leakage | Số trường hợp tài liệu tenant khác xuất hiện; mục tiêu là 0 |
| Citation validity/coverage | Tỷ lệ marker hợp lệ và claim có nguồn hỗ trợ |
| Context token count | Số token context theo từng lượt và xu hướng tăng qua hội thoại |
| Turn latency/cost | Độ trễ và chi phí theo từng lượt, bao gồm query transformation |

Đánh giá theo chuỗi turn thay vì chỉ chấm từng câu độc lập. Một lượt có thể đúng khi đứng riêng nhưng sai khi xét lịch sử; ngược lại, câu hỏi ngắn có thể chỉ có nghĩa khi ghép với turn trước.

## 17. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Câu hỏi “nó” không được hiểu | Không truyền đúng history cho bước query transformation | Kiểm tra conversation ID và cầu nối sang `Query.history()` |
| Câu hỏi mới vẫn lấy tài liệu nguồn cũ | Source scope bị giữ cố định theo conversation | Phân giải scope lại theo ý định lượt hiện tại |
| Chuyển nguồn nhưng context chứa cả tài liệu cũ | Cache hoặc danh sách `Document` của turn trước bị tái sử dụng | Tạo retrieval result và citation registry riêng cho mỗi turn |
| Câu hỏi cùng nguồn nhưng lấy version cũ | Filter version hoặc active-version policy sai | Assert source version ở retriever output và context |
| Hai conversation dùng chung history | Conversation ID mặc định hoặc không duy nhất | Sinh ID phía server theo user và conversation |
| Citation `[S1]` mở nhầm tài liệu ở turn khác | Nhãn response-local bị dùng như ID toàn cục | Tra theo `response_id + citation_id` |
| History quá dài làm query lệch | Không giới hạn hoặc compact history | Dùng window/compaction và test các tham chiếu còn lại |
| Retrieval lỗi nhưng câu trả lời vẫn dùng context cũ | Fallback tái sử dụng evidence trước đó | Trả lỗi hoặc no-evidence state; không giả làm retrieval mới |
| Hai turn cùng session xen kẽ | Request đồng thời không được serialize | Khóa hoặc quản lý concurrency theo session |
| Test chỉ pass với fake retriever | Chưa kiểm tra filter/provider thực tế | Bổ sung integration test với vector store thật |

## 18. Checklist trước khi phát hành

- Conversation ID được tạo và xác minh ở phía máy chủ cho mỗi người dùng và mỗi cuộc hội thoại.
- Lịch sử được đọc đúng thứ tự và giới hạn theo policy.
- QueryTransformer nhận history cần thiết; không giả định memory advisor tự điền `Query.history()`.
- Câu hỏi tiếp nối giữ đúng entity, source và version trong query sau transformation.
- Yêu cầu chuyển nguồn làm thay đổi retrieval scope ở lượt hiện tại.
- Mọi lượt đều truy xuất lại theo ACL, tenant, trạng thái và phiên bản hiện hành.
- Context của lượt mới không chứa tài liệu cũ nếu không có yêu cầu tham chiếu chéo.
- Citation registry được tạo riêng cho response và chỉ gồm tài liệu thực sự được dùng.
- Session isolation, tenant isolation, retry và concurrency có test âm tính.
- Memory window/compaction không làm mất tham chiếu quan trọng mà không có fallback làm rõ.
- Có metric theo dõi follow-up, source switch, stale context, leakage, citation, latency và cost.

## Tài liệu tham khảo

- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI — Session Memory ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html)
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — Retrieval Augmented Generation and Query Transformation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI — ChatClient Advisors](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
