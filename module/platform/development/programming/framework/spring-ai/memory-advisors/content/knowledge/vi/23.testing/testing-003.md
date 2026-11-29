# Kiểm thử thứ tự thông điệp và cách chia ranh giới lượt

## 1. Tại sao không thể chỉ đếm số message?

Một trợ lý hỗ trợ học Spring AI dùng `ChatMemory` để lưu lịch sử và `ChatClient` để gọi Chat Model. Sau một số lượt, bạn thấy repository vẫn còn năm message. Điều đó **chưa chứng minh** model sẽ nhận được một cuộc hội thoại hợp lệ:

- `AssistantMessage` có thể đứng **trước** câu hỏi `UserMessage` mà nó trả lời.
- `ToolResponseMessage` có thể còn lại sau khi message chứa tool call bị cắt mất.
- Một lời gọi model có thể bao gồm **nhiều rounds** nhưng vẫn chỉ thuộc **một lượt** của người dùng.
- Một bộ lọc chỉ giữ `ASSISTANT` và `TOOL` có thể làm view bắt đầu giữa lượt.
- Hai request đồng thời cùng `conversationId` có thể lưu message bị chen nhau.
- Một lần compaction có thể giảm active view, dù full session event log vẫn giữ nguyên thứ tự lịch sử.

Vì vậy, các kiểm thử quan trọng nhất không hỏi “còn bao nhiêu message?” mà hỏi:

1. **Thứ tự có đúng không?** Message được lưu và đưa vào prompt theo thứ tự logic của các sự kiện đã xảy ra.
2. **Ranh giới lượt có toàn vẹn không?** Việc cắt ngữ cảnh không giữ lại nửa lượt với lời gọi công cụ thiếu kết quả.
3. **Vai trò có đúng không?** `USER`, `ASSISTANT`, `TOOL` và `SYSTEM` không bị đổi nhầm.
4. **Thông điệp thuộc đúng hội thoại không?** Không trộn dữ liệu các principal hoặc tenant.
5. **Dữ liệu đang kiểm tra thuộc lớp nào?** Repository gốc, memory window, Session active view hay prompt cuối cùng.

Bài thuộc chương **Kiểm thử** của module **SPRING_AI_MEMORY_ADVISORS**. Toàn module học quản lý ngữ cảnh bằng `ChatMemory`, `ChatMemoryRepository` và các Advisor gắn với `ChatClient`; lưu/truy xuất thông điệp, giới hạn cửa sổ, kết hợp ký ức ngữ nghĩa từ Vector Store, đồng thời giữ quyền riêng tư, kiểm soát chi phí và tính nhất quán. Trọng tâm bài này là **kiểm chứng cấu trúc và thứ tự của lịch sử** trước khi dựa vào câu trả lời từ LLM.

### Kết quả học tập

Sau khi học, bạn có thể:

- Định nghĩa *turn*, *model round* và *message* theo cách Spring AI 2.1 dùng.
- Viết unit test cho `MessageWindowChatMemory` để đảm bảo eviction **không cắt giữa một lượt**.
- Viết integration-style test cho `SessionService` và `EventFilter.lastN` để kiểm tra cửa sổ **mở rộng về đầu lượt**.
- Kiểm tra cặp tool call/result theo **ID, role và thứ tự**, kể cả kết quả có nhiều công cụ.
- Capture `Prompt.getInstructions()` để test kết quả thực sự đi vào Chat Model.
- Phân biệt full log, active view, summary, synthetic events và message filters.
- Phát hiện lỗi do streaming, tool loop, retry, đồng thời ghi, sai ID và repository không lưu một số kiểu message.

## 2. Hợp đồng về message, round và turn

### 2.1. Đơn vị nhỏ nhất: `Message`

Các kiểu thường gặp trong Spring AI:

| Kiểu Java | `MessageType` | Vai trò |
| --- | --- | --- |
| `SystemMessage` | `SYSTEM` | Chỉ dẫn ứng dụng, không coi là một lượt user |
| `UserMessage` | `USER` | Mở đầu một lượt mới |
| `AssistantMessage` | `ASSISTANT` | Phản hồi model; có thể mang **tool calls** |
| `ToolResponseMessage` | `TOOL` | Kết quả của tool, gắn với lời gọi assistant trước đó |

Trong Spring AI 2.1, `Message` còn có các **content parts** cho text, media, reasoning, tool call/result. Bài minh họa bằng văn bản và tool calls; trong production, **không** quy tất cả message thành `getText()` rồi cho rằng đã giữ đủ thông tin đa phương thức.

### 2.2. Một lượt (turn) bắt đầu từ đâu?

Trong Session Memory 2.1, một *turn* bắt đầu tại `UserMessage` và gồm **toàn bộ message đi sau nó cho đến trước `UserMessage` kế tiếp**. Ví dụ:

```text
TURN 1
  USER: "ChatMemory là gì?"
  ASSISTANT: "Một lớp trừu tượng để giữ ngữ cảnh."

TURN 2
  USER: "Tìm bài giải thích Advisor rồi trả lời."
  ASSISTANT(tool_call id=call-7, name=searchCourse)
  TOOL(result for call-7): "Tìm được tài liệu..."
  ASSISTANT: "Đây là phần giải thích..."

TURN 3
  USER: "Cho ví dụ khác."
  ASSISTANT: "Ví dụ tiếp theo..."
```

**TURN 2 có bốn message nhưng chỉ là một lượt.** Model đã gọi nhiều lần; đó là các **model rounds**, không phải nhiều lượt user mới.

### 2.3. Tại sao ranh giới lượt quan trọng với tool calling?

Giả sử ứng dụng cắt mất message `ASSISTANT(tool_call id=call-7)` nhưng còn `TOOL(result call-7)`. Provider có thể từ chối prompt vì có kết quả công cụ không có lời gọi tương ứng.

Tình huống đối xứng: giữ tool call nhưng bỏ result. Provider có thể báo một lời gọi chưa được trả lời. Với một *paused tool confirmation* trong event log, tool call chưa có result **có thể là trạng thái hợp lệ ở tầng lưu trữ**, nhưng **không có nghĩa nên gửi nguyên văn chuỗi chưa khép kín đó vào model** trong một prompt tiếp theo.

### 2.4. Một sơ đồ toàn vẹn

```mermaid
flowchart LR
    U1["USER U1"] --> A1["ASSISTANT A1"]
    A1 --> U2["USER U2"]
    U2 --> TC["ASSISTANT tool_call call-7"]
    TC --> TR["TOOL result call-7"]
    TR --> AF["ASSISTANT final"]
    AF --> U3["USER U3"]
    U3 --> A3["ASSISTANT A3"]
```

Khi chọn cửa sổ gần đây, **điểm cắt** hợp lệ là trước `USER U2` hoặc trước `USER U3`, không phải trước `TOOL result call-7`. Một bộ kiểm thử đúng phải biểu diễn rõ điểm cắt này.

## 3. Định nghĩa các invariant để test

Một bộ kiểm thử có thể tuyên bố các invariant như sau:

| Mã | Invariant | Cách chứng minh |
| --- | --- | --- |
| O1 | Message trong một read được trả về **cũ → mới** | So sánh role/text/event ID theo thứ tự |
| O2 | Khi lịch sử còn các message hội thoại, phần đầu (bỏ system/preamble) bắt đầu bằng `USER` | Kiểm tra phần tử đầu phù hợp |
| O3 | Không cắt một turn thành mẩu cuối rồi xem như turn đầy đủ | Seed turn nhiều message, áp window/compaction |
| O4 | `ToolResponse` đáp đúng tool call ID và tên công cụ | Kiểm tra `ToolCall.id` và `ToolResponse.id` |
| O5 | Không có tool result đứng trước assistant tool call tương ứng | Duyệt danh sách theo thứ tự |
| O6 | Một model round không bị tính thành một user turn mới | Đếm user turn starts thay vì model calls |
| O7 | `SYSTEM` có chính sách xử lý riêng | Test system pinning/replacement, không cộng vào turn count |
| O8 | Hai ID khác nhau không truy hồi chéo message | Gọi API cho A/B rồi so sánh |
| O9 | Full session log không bị mất event vì compaction | So sánh trước/sau compaction |
| O10 | Prompt thực gửi tới model có thứ tự hợp lệ | Capture `Prompt` của Chat Model giả |
| O11 | Retry và ghi đồng thời không làm rơi/lặp event ngoài hợp đồng | Test ID ổn định, version/CAS hoặc turn serialization |
| O12 | Streaming lỗi/hủy không bị coi là một turn hoàn chỉnh | Phân biệt `onComplete`, `onError`, `cancel` |

**Không nên gộp mọi invariant vào một assert khổng lồ.** Khi test thất bại, cần biết đó là lỗi thứ tự, sai role, cắt lượt, thiếu result, sai quyền hay thiếu persistence.

### 3.1. Scope của invariant

Hãy phân biệt:

- **Raw event log:** có thể chứa turn đang xử lý, tool call chờ duyệt, compaction boundary và event ứng dụng; không bắt buộc mọi turn đã kết thúc.
- **Memory window:** chỉ chứa các message còn trong chính sách lưu, có thể không có lượt cũ.
- **Session active view:** chứa những message có hiệu lực để dựng prompt, có thể có **synthetic summary turn**.
- **Prompt gửi model:** phải hợp lệ theo provider và chính sách quyền; Session read guard có thể loại tool exchange chưa toàn vẹn.
- **Transcript giao diện:** có thể có chunk đang streaming; chưa phải assistant final.

Chỉ áp invariant “mọi tool call đều đã có kết quả” cho **turn đã hoàn tất hoặc prompt phải khép kín**, không cho mọi snapshot của event log đang ở trạng thái `AWAITING_APPROVAL`.

## 4. Spring AI 2.1: `MessageWindowChatMemory` cắt tại ranh giới lượt

`MessageWindowChatMemory` là implementation của API `ChatMemory` cũ. Nó giữ tối đa `maxMessages` message (mặc định 20) và khi vượt ngưỡng thì **evict các turn cũ trọn vẹn**, thay vì cắt đúng một vị trí đếm message dù vị trí đó nằm giữa lượt.

Theo hợp đồng của Spring AI 2.1:

1. Bắt đầu từ các message trong repository và các message mới.
2. Xử lý `SystemMessage` riêng: **giữ system**, nếu thêm một system mới thì thay các system cũ theo quy tắc.
3. Nếu vượt `maxMessages`, tính vị trí phải loại theo số message.
4. Nếu vị trí cắt rơi vào `ASSISTANT` hoặc `TOOL`, **dịch điểm cắt về phía trước đến `UserMessage` kế tiếp**.
5. Xóa toàn bộ các non-system messages trước điểm cắt.

**Hệ quả:** `maxMessages` là **giới hạn trên**, không phải số lượng message chắc chắn được giữ. Nếu một turn dài hơn cả cửa sổ, toàn bộ non-system messages của turn đó có thể bị evict.

### 4.1. Ví dụ cửa sổ 5 message

Ban đầu:

```text
S  U1 A1 U2 A2       (5 message)
```

Ghi thêm `U3 A3`:

```text
S  U1 A1 U2 A2 U3 A3       (7 message)
         ^ vị trí cắt thô rơi vào U2
```

Kết quả:

```text
S  U2 A2 U3 A3              (5 message)
```

Trong ví dụ có hai điểm cắt hợp lệ trước `U2` và `U3`. Do vị trí cắt đã đúng tại `U2`, thuật toán giữ hai lượt cuối. Bản `SYSTEM` không biến thành một turn user.

### 4.2. Trường hợp điểm cắt nằm giữa một lượt

Giả sử không có system:

```text
U1 A1  U2 A2[tool_call] T2[tool_result] A2-final  U3 A3
             ^ vị trí cắt thô (maxMessages=5)
```

Với `maxMessages=5`, chuỗi có 8 message, phải loại tối thiểu 3. Chỉ số cắt thô là vị trí thứ tư (`A2[tool_call]`), **không phải đầu lượt**. Thuật toán dịch tới `U3` rồi loại toàn bộ các message trước đó.

Kết quả đúng:

```text
U3 A3
```

Không được mong đợi “giữ đúng 5 message”, vì năm message cuối nếu giữ cơ học sẽ bắt đầu bằng một phần của turn 2.

### 4.3. Cửa sổ nhỏ hơn một turn

Nếu `maxMessages=3` nhưng một turn có `U2 + A(tool call) + T(result) + A(final)` = 4 message, toàn bộ turn có thể bị loại. Đây là **hành vi theo hợp đồng**, không phải repository bị mất ngẫu nhiên.

Nếu ứng dụng thường xuyên dùng tool calling dài, cấu hình window cần đủ rộng cho turn điển hình hoặc chuyển sang Session Memory có active-view/compaction phù hợp.

## 5. JUnit 5: kiểm thử chính xác thứ tự và eviction của cửa sổ

Các ví dụ dùng **JUnit 5** và Spring AI 2.1; không cần gọi LLM hoặc database thật. `InMemoryChatMemoryRepository` phù hợp với unit test có lịch sử nhỏ và deterministic.

### 5.1. Kiểm thử cả role lẫn nội dung

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

class MessageWindowTurnBoundaryTest {

    @Test
    void evictsOldestWholeTurnAndPreservesOrder() {
        ChatMemory memory = MessageWindowChatMemory.builder()
            .chatMemoryRepository(new InMemoryChatMemoryRepository())
            .maxMessages(5)
            .build();

        String id = "unit-order-1";

        memory.add(id, List.of(
            new SystemMessage("Bạn là trợ lý học Java."),
            new UserMessage("U1"),
            new AssistantMessage("A1"),
            new UserMessage("U2"),
            new AssistantMessage("A2")
        ));

        memory.add(id, List.of(
            new UserMessage("U3"),
            new AssistantMessage("A3")
        ));

        List<Message> actual = memory.get(id);

        assertEquals(List.of(
            MessageType.SYSTEM,
            MessageType.USER, MessageType.ASSISTANT,
            MessageType.USER, MessageType.ASSISTANT
        ), actual.stream().map(Message::getMessageType).toList());

        assertEquals(List.of(
            "Bạn là trợ lý học Java.", "U2", "A2", "U3", "A3"
        ), actual.stream().map(Message::getText).toList());

        assertFalse(actual.stream().anyMatch(
            message -> "U1".equals(message.getText())));
    }
}
```

**Vì sao test này mạnh hơn `assertEquals(5, actual.size())`?** Vì một implementation có thể giữ năm message nhưng trả `[A1,U2,A2,U3,A3]`, sai ranh giới và không còn câu hỏi của turn 1. Kiểm tra **danh sách chính xác** phát hiện lỗi này.

### 5.2. Hạn chế của test in-memory

Test trên chứng minh luật eviction của `MessageWindowChatMemory` trong môi trường đơn tiến trình. Nó **không chứng minh**:

- JDBC đã lưu/reload đúng thứ tự qua restart.
- Hai luồng cùng ghi ID không mất cập nhật.
- Tool call/result đa phương thức được repository cụ thể hỗ trợ.
- `MessageChatMemoryAdvisor` thực sự đưa lịch sử đó vào prompt.
- Dữ liệu không bị rò rỉ giữa tenant.

Các vấn đề này cần test khác ở những lớp tương ứng.

## 6. Java: dựng một turn có tool call và tool result đúng ID

Trong Spring AI 2.1, lời gọi công cụ thuộc `AssistantMessage`. Kết quả tool thuộc `ToolResponseMessage`. Hai bên được nối bởi **tool-call ID**, không chỉ bằng tên hoặc nội dung text.

```java
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.ToolResponseMessage;

AssistantMessage calls = AssistantMessage.builder()
    .toolCalls(List.of(
        new AssistantMessage.ToolCall(
            "call-7", "function", "searchCourse",
            "{\"query\":\"Spring AI Memory\"}")
    ))
    .build();

ToolResponseMessage results = ToolResponseMessage.builder()
    .responses(List.of(
        new ToolResponseMessage.ToolResponse(
            "call-7", "searchCourse", "Tìm thấy hai bài học")
    ))
    .build();
```

Code minh họa trên dùng API `AssistantMessage.ToolCall` và `ToolResponseMessage.ToolResponse`. Với Spring AI 2.1, `ToolResponseMessage.getResults()` còn có các `ToolResultPart` hỗ trợ nội dung không chỉ là text; `getResponses()` là view tương thích dành cho kết quả text.

### 6.1. Cặp tool đúng không nhất thiết chỉ có một `TOOL`

Một assistant response có thể chứa **hai tool calls**. Kết quả có thể nằm trong một `ToolResponseMessage` gồm hai phần response, hoặc nhiều message/parts theo hợp đồng provider. Ví dụ:

```text
USER: so sánh hai tài liệu
ASSISTANT tool_calls:
    call-a -> searchCourse("memory")
    call-b -> searchCourse("session")
TOOL:
    (call-a, searchCourse, "Tài liệu A")
    (call-b, searchCourse, "Tài liệu B")
ASSISTANT: kết luận
```

Một validator chỉ đếm “1 assistant tool-call message và 1 tool result message” sẽ bỏ sót trường hợp một trong **hai call IDs** không có result.

### 6.2. Bộ invariant riêng cho một **completed turn**

Với một turn đã chốt, có thể yêu cầu:

- `UserMessage` đứng đầu; các `SystemMessage` nếu có được xử lý ở preamble riêng.
- Khi `AssistantMessage` có tool calls, mọi call ID phải phân biệt được hoặc phải được định danh theo giao thức provider/confirmation tương ứng.
- Các tool results trả về phải đáp ứng **đúng tập call IDs và tool names**.
- Tool result không đứng trước lời gọi của assistant.
- Chỉ sau khi cặp call/result được khép kín mới đến assistant final hoặc bước model tiếp.
- Không tự thêm một `UserMessage` mới vào cùng turn đang còn pending results.
- Trường hợp `returnDirect` có thể kết thúc với **tool result là kết quả cuối** mà không có assistant final; validator phải cho phép theo hợp đồng.

**Không dùng validator completed-turn để từ chối một paused tool call đang chờ phê duyệt trong raw session log.** Với trạng thái đó, kiểm tra workflow `AWAITING_APPROVAL` và chính sách resume; prompt cho model phải qua read guard hợp lệ.

## 7. Helper test: phát hiện tool result mồ côi hoặc sai thứ tự

Đoạn dưới đây là một **assertion helper tự xây cho completed textual turns**; không phải validator tích hợp của Spring AI. Nó dùng `getToolCalls()` và `getResponses()` để kiểm tra message text thông thường.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;

final class TurnAssertions {

    private TurnAssertions() {}

    static void assertCompletedToolTurn(List<Message> turn) {
        assertFalse(turn.isEmpty(), "Turn must contain messages");
        assertInstanceOf(UserMessage.class, turn.get(0));

        Map<String, String> pending = new LinkedHashMap<>();

        for (int index = 1; index < turn.size(); index++) {
            Message message = turn.get(index);

            if (message instanceof UserMessage) {
                fail("A new UserMessage starts a different turn");
            }

            if (message instanceof AssistantMessage assistant) {
                assertTrue(pending.isEmpty(),
                    "Assistant continued before required tool results");

                for (AssistantMessage.ToolCall call
                        : assistant.getToolCalls()) {
                    assertNotNull(call.id(), "Missing tool call id");
                    assertFalse(call.id().isBlank());
                    assertFalse(pending.containsKey(call.id()),
                        "Duplicate tool call id in open batch");

                    pending.put(call.id(), call.name());
                }
            }
            else if (message instanceof ToolResponseMessage tool) {
                for (ToolResponseMessage.ToolResponse result
                        : tool.getResponses()) {
                    String expectedName = pending.remove(result.id());
                    assertNotNull(expectedName,
                        "Orphan or duplicated tool result: " + result.id());
                    assertEquals(expectedName, result.name(),
                        "Tool name differs from the call");
                }
            }
        }

        assertTrue(pending.isEmpty(),
            "Completed turn has unanswered tool calls: " + pending);
    }
}
```

Đây là kiểm tra cấu trúc **đơn giản cho text-only và completed turns**. Nó không chứng minh kết quả nghiệp vụ của tool đúng, không xử lý đầy đủ provider-specific tool-call IDs rỗng/trùng hay đa phương thức. Với dữ liệu phức tạp, cần xử lý `ToolResultPart` và các khóa fallback `#0`, `#1` theo `ToolCallDecisions.toolCallKeys(...)` đúng hợp đồng.

### 7.1. Hai ca test có lỗi được phát hiện

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;

class ToolTurnIntegrityTest {

    @Test
    void completeToolExchangePasses() {
        AssistantMessage call = AssistantMessage.builder()
            .toolCalls(List.of(new AssistantMessage.ToolCall(
                "call-7", "function", "searchCourse", "{}")))
            .build();

        ToolResponseMessage result = ToolResponseMessage.builder()
            .responses(List.of(new ToolResponseMessage.ToolResponse(
                "call-7", "searchCourse", "Found")))
            .build();

        assertDoesNotThrow(() -> TurnAssertions.assertCompletedToolTurn(
            List.of(
                new UserMessage("Tìm tài liệu"),
                call,
                result,
                new AssistantMessage("Đã tìm được tài liệu.")
            )));
    }

    @Test
    void orphanResultFails() {
        ToolResponseMessage result = ToolResponseMessage.builder()
            .responses(List.of(new ToolResponseMessage.ToolResponse(
                "unknown-call", "searchCourse", "Found")))
            .build();

        assertThrows(AssertionError.class,
            () -> TurnAssertions.assertCompletedToolTurn(
                List.of(
                    new UserMessage("Tìm tài liệu"),
                    result,
                    new AssistantMessage("Đã tìm.")
                )));
    }
}
```

Nếu test helper dùng `fail(...)` của JUnit, phương thức có thể ném `AssertionFailedError` (là `AssertionError`). Đây là lý do test `assertThrows(AssertionError.class, ...)` là đủ rộng cho ví dụ; khi muốn thông báo lỗi đẹp hơn, dùng `assertThrows(AssertionFailedError.class, ...)`.

### 7.2. Khi nào helper này không được dùng?

Không áp nó cho:
- Full event log còn **tool call đang chờ xác nhận**;
- Một turn đang streaming;
- Lịch sử đã được filter bỏ `TOOL` hoặc `ASSISTANT`;
- Kết quả công cụ đa phương thức nếu không duyệt `getResults()`;
- Một prompt server-side đang dùng provider-managed conversation thay vì các message do app sở hữu.

Trước hết hãy xác định **tập dữ liệu kiểm tra** là “completed turn phải hợp lệ” hay chỉ “log ghi lại mọi trạng thái, kể cả tạm thời”.

## 8. Test cửa sổ bị cắt giữa tool turn: loại cả turn, không cắt tool result

Dùng dữ liệu ở phần 4.2:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.ToolResponseMessage;

class LongToolTurnEvictionTest {

    @Test
    void evictsTheEntireToolTurnWhenCutFallsInsideIt() {
        var memory = MessageWindowChatMemory.builder()
            .chatMemoryRepository(new InMemoryChatMemoryRepository())
            .maxMessages(5)
            .build();

        AssistantMessage toolCall = AssistantMessage.builder()
            .toolCalls(List.of(new AssistantMessage.ToolCall(
                "call-7", "function", "searchCourse", "{}")))
            .build();

        ToolResponseMessage toolResult = ToolResponseMessage.builder()
            .responses(List.of(new ToolResponseMessage.ToolResponse(
                "call-7", "searchCourse", "Found")))
            .build();

        String id = "unit-tool-window";

        memory.add(id, List.of(
            new UserMessage("U1"), new AssistantMessage("A1"),
            new UserMessage("U2"), toolCall, toolResult,
            new AssistantMessage("A2-final"),
            new UserMessage("U3"), new AssistantMessage("A3")
        ));

        List<Message> kept = memory.get(id);

        assertEquals(List.of("U3", "A3"),
            kept.stream().map(Message::getText).toList());

        assertEquals(2, kept.size()); // < maxMessages là hợp lệ.
    }
}
```

**Chú ý:** ví dụ dùng `InMemoryChatMemoryRepository` để có thể lưu/đọc `ToolResponseMessage`. `JdbcChatMemoryRepository` legacy trong Spring AI 2.1 **không hỗ trợ lưu tool-call/tool-response messages** và có thể âm thầm lọc chúng, nên test này **không thể** dùng nguyên kỳ vọng ở JDBC Chat Memory. Với JDBC và tool calls, ưu tiên **Session Memory**.

## 9. Test `ChatClient`: capture `Prompt` thực gửi model

Một cửa sổ lưu đúng không bảo đảm Advisor đưa message đúng vào model. Vì vậy test integration-style nên dùng **Chat Model giả** rồi bắt `Prompt` sau khi `MessageChatMemoryAdvisor` đã chạy.

### 9.1. Hai lượt bình thường cùng conversation

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

class ChatClientPromptOrderTest {

    @Test
    void secondPromptHasPreviousTurnBeforeCurrentUser() {
        ChatModel model = mock(ChatModel.class);

        when(model.call(any(Prompt.class)))
            .thenReturn(
                new ChatResponse(List.of(
                    new Generation(new AssistantMessage("A1")))),
                new ChatResponse(List.of(
                    new Generation(new AssistantMessage("A2"))))
            );

        ChatMemory memory = MessageWindowChatMemory.builder()
            .chatMemoryRepository(new InMemoryChatMemoryRepository())
            .maxMessages(10)
            .build();

        ChatClient client = ChatClient.builder(model)
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
            .build();

        String id = "unit-chatclient-order";

        client.prompt()
            .user("U1")
            .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
            .call()
            .content();

        client.prompt()
            .user("U2")
            .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
            .call()
            .content();

        ArgumentCaptor<Prompt> prompts =
            ArgumentCaptor.forClass(Prompt.class);

        verify(model, times(2)).call(prompts.capture());

        List<Message> second =
            prompts.getAllValues().get(1).getInstructions();

        assertEquals(List.of(
            MessageType.USER, MessageType.ASSISTANT, MessageType.USER
        ), second.stream().map(Message::getMessageType).toList());

        assertEquals(List.of("U1", "A1", "U2"),
            second.stream().map(Message::getText).toList());
    }
}
```

Bài test này kiểm tra **đúng thứ tự dữ liệu đầu vào model**, không chỉ kiểm tra model “có vẻ nhớ” nội dung cũ. Không dùng LLM thật trong test thứ tự vì LLM có thể dự đoán câu trả lời mà không cần memory.

### 9.2. Hai conversation độc lập

Sau khi đã có lượt ở A, gọi cùng câu hỏi dưới ID B. Prompt của B **không được** chứa U1/A1 của A. Test với dữ liệu có cùng từ khóa nhưng khác nội dung (“A đang học Java 21”, “B đang học Python”) để phát hiện rò rỉ.

Nếu dùng principal/tenant có database thật, phải thử trường hợp B cố truyền ID của A: backend cần **từ chối trước khi đi vào Memory Advisor**. `conversationId` chỉ là khóa truy xuất, **không tự là cơ chế phân quyền**.

## 10. Session Memory 2.1: event log và cửa sổ **mở rộng** về đầu lượt

Các API `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` đã được đánh dấu **deprecated từ Spring AI 2.1.0**, dự kiến loại bỏ ở 3.0. Với ứng dụng mới, dùng **Session Memory** qua `SessionService` và `SessionAdvisors`.

Session Memory có hai lớp:

- **Full event log:** append-only, chứa message events, compaction boundaries và những event của ứng dụng.
- **Active view:** một projection từ log để dựng prompt; việc compact/window **không xóa event nguồn**.

### 10.1. Ngữ nghĩa khác biệt của `EventFilter.lastN`

Trong Session Memory 2.1:

> `EventFilter.lastN(n)` lấy **ít nhất n event cuối** phù hợp rồi **mở rộng ngược về đầu lượt** nếu điểm bắt đầu rơi vào giữa một turn.

Vì thế, **n là lower bound**, không phải upper bound. Nó trái ngược một cách có chủ ý với `MessageWindowChatMemory.maxMessages(n)`, nơi hệ thống **dịch điểm cắt về phía trước**, có thể còn ít hơn n message.

| API | Hướng điều chỉnh ranh giới | Ví dụ |
| --- | --- | --- |
| `MessageWindowChatMemory.maxMessages(5)` | **Cắt thêm về phía trước** tới `USER` kế tiếp | 8 message có thể chỉ còn 2 |
| `EventFilter.lastN(2)` | **Lấy thêm về phía trước trong lịch sử (ngược thời gian)** tới `USER` mở turn | 2 event cuối có thể trả 4 event |
| `WindowCompactionStrategy.lastTurns(k)` | Giữ k **lượt hoàn chỉnh** | Không cắt giữa tool call/result |
| `getActiveMessages(id)` | Đọc active view theo compaction/filter | Có thể chứa summary synthetic |

### 10.2. Ví dụ cửa sổ `lastN(2)`

```text
FULL LOG:
  U1 A1   U2 A2(tool-call) T2(tool-result) A2-final

Nếu chỉ lấy 2 event cuối:
  T2 A2-final                  <-- SAI: mất tool call

Session EventFilter.lastN(2) thực tế:
  U2 A2(tool-call) T2 A2-final <-- ĐÚNG: giữ cả turn
```

Đây là **trường hợp bắt buộc phải test** khi ứng dụng sử dụng memory window trong tool loop. Nếu một adapter tự viết chỉ dùng SQL `LIMIT 2` rồi trả nguyên hai bản ghi cuối, adapter đó **không tuân thủ hợp đồng turn-aware** của Session Memory.

## 11. JUnit 5: kiểm tra `EventFilter.lastN` với SessionService

Trong test, `DefaultSessionService` và `InMemorySessionRepository` cho phép tạo session/event mà không cần model hoặc database. Các import thuộc package `org.springframework.ai.session`.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.session.CreateSessionRequest;
import org.springframework.ai.session.DefaultSessionService;
import org.springframework.ai.session.EventFilter;
import org.springframework.ai.session.InMemorySessionRepository;
import org.springframework.ai.session.SessionService;

class SessionTurnBoundaryTest {

    @Test
    void lastTwoEventsExpandBackToStartOfToolTurn() {
        SessionService sessions = DefaultSessionService.builder()
            .sessionRepository(
                InMemorySessionRepository.builder().build())
            .build();

        String id = "unit-session-window";
        sessions.create(CreateSessionRequest.builder().id(id).build());

        var call = AssistantMessage.builder()
            .toolCalls(List.of(new AssistantMessage.ToolCall(
                "call-7", "function", "searchCourse", "{}")))
            .build();

        var result = ToolResponseMessage.builder()
            .responses(List.of(new ToolResponseMessage.ToolResponse(
                "call-7", "searchCourse", "Found")))
            .build();

        sessions.appendMessage(id, new UserMessage("U1"));
        sessions.appendMessage(id, new AssistantMessage("A1"));
        sessions.appendMessage(id, new UserMessage("U2"));
        sessions.appendMessage(id, call);
        sessions.appendMessage(id, result);
        sessions.appendMessage(id, new AssistantMessage("A2-final"));

        var recentEvents = sessions.getEvents(id, EventFilter.lastN(2));

        assertEquals(4, recentEvents.size());
        assertEquals(List.of(
            MessageType.USER,
            MessageType.ASSISTANT,
            MessageType.TOOL,
            MessageType.ASSISTANT
        ), recentEvents.stream()
            .map(event -> event.getMessage().getMessageType())
            .toList());

        assertEquals("U2", recentEvents.get(0).getMessage().getText());
        assertEquals("A2-final",
            recentEvents.get(3).getMessage().getText());

        assertEquals(6, sessions.getMessages(id).size());
    }
}
```

Kỳ vọng test rất cụ thể: **yêu cầu 2 event nhưng nhận 4 event**, vì phải bắt đầu tại `U2`. Bộ lọc không xóa các event `U1`/`A1` trong full log.

### 11.1. Khi nào `lastN` không thể mở rộng?

Tài liệu Spring AI nêu những ngoại lệ:
- Chưa có một user/turn-start trước điểm cắt (preamble events);
- Bạn cấu hình `messageTypes` loại `USER` trước khi áp cửa sổ;
- Cửa sổ lớn hơn toàn bộ lịch sử.

Vì thế, nếu tự cấu hình filter **chỉ lấy `TOOL` và `ASSISTANT`**, bạn có thể tự bỏ đi anchor để hệ thống tìm ranh giới. Không coi `lastN` là công cụ sửa mọi filter sai.

### 11.2. Filter đọc khác filter ghi

- `EventFilter`: quyết định **đọc những event nào** trong log hoặc active view.
- `MessageFilter`: quyết định **những message nào được lưu** bởi `SessionMemoryAdvisor` trong những đường được hỗ trợ.
- Read guard: chặn các **cặp tool-call/result chưa hợp lệ** khỏi prompt sau khi đọc.

Cấu hình `messageTypes` không bao gồm `TOOL` có thể làm prompt mất tool results dù log còn đủ. Hãy test **full log**, **kết quả filter** và **prompt sau read guard** riêng để tìm đúng nguyên nhân.

## 12. Compaction: không tách lượt và không xóa event nguồn

Khi Session Memory cần giảm context, `WindowCompactionStrategy` có thể giữ k lượt gần nhất. Compaction ghi **`COMPACTION` boundary event**; nếu dùng summarizer thì có thể ghi thêm **synthetic summary turn**.

### 12.1. Ba lớp so sánh

```text
FULL LOG:
  U1 A1 U2 A2 U3 A3 COMPACTION
   └── các event cũ vẫn nằm trong log

ACTIVE VIEW sau compact giữ lastTurns(1):
  U3 A3

ACTIVE VIEW với summarizer, ví dụ:
  USummary(synthetic) ASummary(synthetic) U3 A3
```

`USummary` là **shadow user prompt** mở summary turn, `ASummary` là summary của assistant; không được coi chúng là **hai lượt user thật** khi tính số turn nghiệp vụ.

### 12.2. Test compaction không có summarizer

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.session.CreateSessionRequest;
import org.springframework.ai.session.DefaultSessionService;
import org.springframework.ai.session.InMemorySessionRepository;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.compaction.TurnCountTrigger;
import org.springframework.ai.session.compaction.WindowCompactionStrategy;

class SessionCompactionBoundaryTest {

    @Test
    void compactionKeepsWholeTurnAndFullLog() {
        SessionService sessions = DefaultSessionService.builder()
            .sessionRepository(
                InMemorySessionRepository.builder().build())
            .build();

        String id = "unit-compaction";
        sessions.create(CreateSessionRequest.builder().id(id).build());

        for (int n = 1; n <= 3; n++) {
            sessions.appendMessage(id, new UserMessage("U" + n));
            sessions.appendMessage(id, new AssistantMessage("A" + n));
        }

        var result = sessions.compact(
            id,
            new TurnCountTrigger(2),
            WindowCompactionStrategy.builder().lastTurns(1).build()
        );

        assertFalse(result.isUnchanged());

        // getMessages đọc message events của cả log, không mất lịch sử.
        assertEquals(6, sessions.getMessages(id).size());

        // Active view chỉ còn turn cuối.
        var active = sessions.getActiveMessages(id);
        assertEquals(2, active.size());
        assertEquals("U3", active.get(0).getText());
        assertEquals("A3", active.get(1).getText());
    }
}
```

Đây là ví dụ **window-only compaction** không gọi Chat Model để tạo summary. Khi dùng `ChatModelSummarizer`, active view có thể chứa summary synthetic bên cạnh các lượt được giữ; test phải kiểm tra **vai trò và provenance** của chúng thay vì áp `active.size()==2`.

### 12.3. Vì sao không test bằng timestamp?

`SessionEvent` có timestamp, nhưng **thứ tự của event log là thứ tự append**. `JdbcSessionRepository` dùng `seq` tăng dần trong session. Một summary sinh ở thời điểm compaction có thể được đưa trước recent turns trong active view qua boundary, dù nó được ghi **sau** các event gần đây.

Do đó:
- Test thứ tự log bằng **vị trí/seq/event ID**, không sort lại bằng `timestamp`.
- Test thứ tự active view bằng danh sách sau phép projection.
- Không giả định “event có timestamp mới nhất luôn là message cuối trong prompt”.

### 12.4. Với summarizer và synthetic events

Tạo test có `ChatModelSummarizer` giả (hoặc mô hình test) để kiểm tra:
1. Full log còn những message đã được covered.
2. Active view chứa summary turn có `USER` synthetic + `ASSISTANT` synthetic theo hợp đồng.
3. `EventFilter.excludeSynthetic(true)` có thể ẩn chúng khi đọc cho một mục đích riêng.
4. `CompactionRequest.currentTurnCount()` không cộng synthetic user vào số lượt thật.
5. Một compaction tiếp theo không ghép nhầm summary mới vào giữa tool exchange.

**Đừng áp `excludeSynthetic(true)` bừa bãi khi dựng prompt**: bạn có thể làm mất phần duy nhất đại diện cho nhiều turn đã compact.

## 13. Read guard và tool call chưa có kết quả

Trong Session Memory 2.1, `SessionMemoryAdvisor` kiểm tra lịch sử để không gửi chuỗi tool không hợp lệ:

- Một `AssistantMessage` có tool calls mà **không đủ các tool result đi ngay sau** sẽ không được đưa nguyên trạng vào prompt.
- `ToolResponseMessage` không đáp một tool call trước đó cũng bị loại khỏi prompt.
- Advisor ghi cảnh báo khi phát hiện, ví dụ do `messageTypes` filter loại `TOOL` hoặc do tool loop lỗi giữa chừng.

Điều này **không xóa** message khỏi event log. Hãy tách kiểm tra “event đã lưu” với kiểm tra “message thực sự được model nhận”.

### 13.1. Lượt đang chờ xác nhận

```text
LOG:
  USER: "Đặt lịch"
  ASSISTANT(tool-call call-17, requiresConfirmation)
  [chưa có TOOL RESULT]
```

Đây là **pause hợp lệ** nếu workflow đang ở trạng thái chờ duyệt. Nhưng một prompt gửi model không được tùy tiện nối thêm user turn mới phía sau một tool call chưa có result.

Theo Spring AI 2.1, nếu một turn trước để lại tool calls chưa trả và người dùng gửi **một turn mới** thay vì resume, `SessionTurnAdvisor` có thể ghi kết quả trung tính `UNANSWERED_TOOL_RESULT` cho các call cũ. Nó **không chứng minh tool chưa chạy**, chỉ thể hiện log không có result; nếu một tool đã gây side effect nhưng lỗi trước khi ghi kết quả, cần đối soát hệ thống nghiệp vụ.

### 13.2. Ma trận test cho read guard

| Dữ liệu đã lưu | Prompt mong đợi | Cần điều tra gì |
| --- | --- | --- |
| Assistant tool-call + đầy đủ result | Giữ cặp đúng thứ tự | Kiểm tra ID/name |
| Assistant tool-call thiếu 1 trong 2 results | Không đưa cặp thiếu đó như lịch sử hợp lệ | Kết quả có bị filter? tool thất bại? |
| Tool result không có lời gọi trước | Loại phần orphan | Có replay nhầm result? |
| Pause `AWAITING_APPROVAL` | Không chạy tool khi chưa duyệt | Backend lưu paused state |
| User gửi yêu cầu mới bỏ qua pause | Đóng pending calls theo cơ chế turn advisor | Không resume muộn gây hai results |
| Một call ID có hai tool results | Không coi là hoàn tất hợp lệ | Duplicate delivery/race |
| Turn có `returnDirect` | Ghi result theo đúng đường session turn advisor | Không bắt buộc final assistant round |

### 13.3. Bảo vệ tool calls không chỉ là thứ tự

Một `ToolResponseMessage` được đặt đúng vị trí **không chứng minh công cụ thực thi thành công**. Tool có thể trả thông báo lỗi hoặc dữ liệu sai quyền. Hãy kiểm tra `ToolResultPart`, event/status nghiệp vụ và quyền đọc. Không dùng text của tool hoặc summary làm chứng chỉ rằng đã thanh toán, xóa dữ liệu hoặc cấp quyền thành công.

## 14. Tích hợp `SessionAdvisors`: kiểm tra prompt theo từng model round

`SessionAdvisors` dựng hai Advisor:

| Advisor | Vị trí mặc định | Vai trò |
| --- | --- | --- |
| `SessionTurnAdvisor` | Ngoài `ToolCallingAdvisor` | Một `ChatClient.call()` = một turn, xử lý kết thúc/compaction |
| `SessionMemoryAdvisor` | Trong vòng tool | Đọc active view, ghi user/tool results và assistant reply **mỗi model round** |

Một cấu hình Spring AI 2.1:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.EventFilter;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(
        SessionAdvisors.builder(sessionService)
            .memory(m -> m.eventFilter(EventFilter.lastN(50)))
            .build()
    )
    .build();

String reply = client.prompt()
    .user("Tìm tài liệu về Session Memory.")
    .tools(new CourseSearchTools(knowledgeService))
    .advisors(SessionAdvisors.session(verifiedSessionId))
    .call()
    .content();
```

`CourseSearchTools` và `knowledgeService` là thành phần do ứng dụng tự viết. `verifiedSessionId` phải thuộc quyền principal hiện tại. Khi test, fake Chat Model trả một tool-call response rồi một final response. Capture hai `Prompt`:
- **Round 1:** có user question của turn.
- **Round 2:** có lịch sử đến thời điểm đó cùng tool-call/result theo vai trò, không có bản copy lặp của những message cũ.
- **Lượt tiếp theo:** active history có final assistant của lượt trước.
- **Session log:** có dữ liệu cần thiết cho việc dựng lại, kể cả tool messages theo hợp đồng.

Không dùng số vòng gọi model để đếm turn; một turn có thể tạo nhiều lời gọi model. Việc lọc `EventFilter.lastN(50)` giữ ranh giới lượt, nhưng chỉ **đọc** dữ liệu; nó không giới hạn số event thật sự lưu vào repository.

### 14.1. Khi nào test sai dù hệ thống đúng?

Nếu bạn viết:

```java
assertEquals(2, sessionService.getMessages(id).size());
```

cho một lượt có tool calls, test có thể sai vì một turn có `USER`, `ASSISTANT(tool call)`, `TOOL` và `ASSISTANT(final)` — bốn message, chưa kể tool rounds khác. Kiểm tra **cấu trúc turn** thay vì áp “mỗi lượt luôn là 2 message”.

Nếu bạn dùng `getMessages(id)` sau compaction rồi mong nó chỉ trả active view, test cũng sai: `getMessages` trả **full message log**. Dùng `getActiveMessages` để đo ngữ cảnh mô hình nhận.

## 15. Streaming: ranh giới lượt chỉ được chốt khi có kết thúc hợp lệ

`ChatClient.prompt().stream()` trả `Flux`. Các chunk có thể đến theo thứ tự:

```text
subscribe
  onNext("Tôi ")
  onNext("đang ")
  onNext("học Java.")
  onComplete
```

Có hai chuyện khác nhau:
1. Thứ tự **các chunks** trong một model response.
2. Thứ tự **message đã được ghi vào memory/session** sau khi phản hồi được tổng hợp.

Không được ghi mỗi chunk thành một `AssistantMessage` độc lập rồi coi đó là nhiều lượt assistant. Khi `MessageChatMemoryAdvisor` lưu streaming, nó dùng logic tổng hợp phản hồi cuối; user message có thể đã được ghi trước khi model hoàn thành. Nếu stream lỗi/hủy, không giả định assistant final đã được lưu.

### 15.1. Test happy-path streaming

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamingMemoryOrderTest {

    @Test
    void completedStreamPersistsOneAssistantInCorrectOrder() {
        ChatModel model = mock(ChatModel.class);
        when(model.stream(any(Prompt.class)))
            .thenReturn(Flux.just(
                new ChatResponse(List.of(
                    new Generation(new AssistantMessage("Tôi ")))),
                new ChatResponse(List.of(
                    new Generation(new AssistantMessage("học Java."))))
            ));

        ChatMemory memory = MessageWindowChatMemory.builder()
            .chatMemoryRepository(new InMemoryChatMemoryRepository())
            .maxMessages(10)
            .build();

        ChatClient client = ChatClient.builder(model)
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
            .build();

        String id = "stream-complete";

        StepVerifier.create(client.prompt()
                .user("Bạn đang học gì?")
                .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
                .stream()
                .content()
                .collectList())
            .assertNext(parts ->
                assertEquals("Tôi học Java.", String.join("", parts)))
            .verifyComplete();

        List<Message> stored = memory.get(id);

        assertEquals(List.of(MessageType.USER, MessageType.ASSISTANT),
            stored.stream().map(Message::getMessageType).toList());
        assertEquals("Tôi học Java.", stored.get(1).getText());
    }
}
```

Bài test này có **hai chunks nhưng chỉ một assistant message** sau khi stream hoàn tất bình thường. Không dựa trên text UI đơn thuần; nó đọc lại memory.

### 15.2. Error/cancel không phải completed turn

Thêm hai test đối chứng:

- `Flux.concat(Flux.just(firstChunk), Flux.error(...))`: provider lỗi giữa chừng; không chấm assistant final như câu trả lời hoàn chỉnh.
- `StepVerifier.create(stream).expectNextCount(2).thenCancel().verify()`: subscriber hủy; không coi `doFinally(CANCEL)` là `onComplete`.

Một `take(2)` có thể hoàn tất downstream và **hủy upstream**, nên khi đo trạng thái phải xác định đang quan sát nhánh nào. Khi ứng dụng cần lưu partial transcript cho UI, phải đánh dấu `INCOMPLETE` riêng, không đưa chúng vào memory như một assistant final bình thường.

## 16. JDBC và thứ tự: kiểm tra bằng kho thật, không sort theo thời gian

`JdbcChatMemoryRepository` trong Spring AI 2.1 lưu `sequence_id` để đọc message **cũ → mới**; `timestamp` trong metadata dùng cho hiển thị hoặc phân tích. Nếu hai message có timestamp bằng nhau, thứ tự vẫn được xác định từ chuỗi/số thứ tự repository, không phải bằng việc bạn tự sort theo `createdAt`.

### 16.1. Test tích hợp cần kiểm tra gì?

1. Tạo database test riêng, schema/dialect tương thích với Spring AI đang dùng.
2. Ghi 2–3 turn qua `ChatMemory`; đọc lại bằng một repository instance khác dùng **cùng database**.
3. Xác nhận thứ tự role và text chính xác.
4. Restart context hoặc mở connection mới và đọc lại, xác nhận persistence.
5. Thử thêm một `SystemMessage` mới, xác nhận policy giữ system mới và bỏ system cũ theo cấu hình.
6. Nếu cần tool transcript với JDBC, **không dùng kỳ vọng rằng legacy JDBC Chat Memory giữ tool messages**; sử dụng `JdbcSessionRepository` của Session Memory.
7. Thử đọc bằng conversation ID khác; repository chỉ trả đúng ID đã yêu cầu.
8. Kiểm tra quyền owner/tenant **trước** khi cho caller truy cập ID.

### 16.2. Đừng dùng timestamp thay thứ tự event

```sql
-- Minh họa việc kiểm tra thứ tự lưu message:
-- tên schema/column phụ thuộc dialect và bản Spring AI.
SELECT *
FROM SPRING_AI_CHAT_MEMORY
WHERE conversation_id = :conversation_id
ORDER BY sequence_id ASC;
```

Đây là câu SQL **minh họa để quan sát**, không phải hướng dẫn sửa bảng do Spring AI quản lý. Dùng API `ChatMemory.get(...)`/`SessionService.getEvents(...)` trong test ứng dụng trước; chỉ query SQL khi điều tra lỗi persistence/dialect.

Với Session JDBC, `SessionEvent` được đọc theo **thứ tự chèn/seq**, không theo timestamp; compaction boundary có thể sắp lại active view có chủ đích. Không so sánh “log order == active view order” một cách mù quáng sau compaction.

## 17. Ghi đồng thời: kiểm tra thứ tự *logical turn*, không chỉ thứ tự commit

Hai yêu cầu A và B cùng `conversationId` có thể chạy đồng thời:

```text
Thread A                       Thread B
--------                       --------
read [U1,A1]                   read [U1,A1]
append U2                      append U3
call model A ...               call model B ...
saveAll [U1,A1,U2,A2]          saveAll [U1,A1,U3,A3]
         \                     /
          \--- last writer wins --> có nguy cơ mất một turn
```

`ChatMemoryRepository.saveAll` có nghĩa **replace danh sách** đối với conversation ID. Transaction của mỗi lệnh save **không tự ngăn lost update** khi hai request cùng đọc state cũ.

### 17.1. Phép thử đồng thời cần đồng bộ tại barrier

Đừng cố tái hiện race bằng `Thread.sleep(50)` rồi hy vọng chúng giao nhau. Dùng `CountDownLatch` hoặc barrier trong fake repository/service:

```text
1. Repository có [U1, A1].
2. Thread A đọc snapshot, dừng ở barrier.
3. Thread B đọc cùng snapshot, dừng ở barrier.
4. Thả cả hai, mỗi thread thêm một turn.
5. Kiểm tra có bao nhiêu turn được lưu; nếu thiếu là lost update.
6. Bật queue/CAS/fencing theo conversation.
7. Lặp lại và chứng minh hai lượt đều tồn tại, theo thứ tự được chấp nhận.
```

Đây là **test chứng minh nhu cầu điều phối**, không phải test hứa rằng `MessageWindowChatMemory` có sẵn lock xuyên pod. Nếu nghiệp vụ yêu cầu hội thoại tuyến tính, dùng **một active turn/session tại một thời điểm**, queue theo ID hoặc compare-and-swap event version.

### 17.2. Session Memory cũng cần serialize turn

`SessionRepository` có optimistic concurrency cho append events, nhưng Session Memory **không tự biết một tool call đang chạy hay chỉ bị bỏ dở**. Một turn mới có thể thấy tool call đang mở và xem đó là pause bị bỏ. Spring AI khuyến cáo **một ChatClient call tại một thời điểm cho mỗi session**.

- Test hai lượt cùng session được queue và không xen message.
- Test optimistic append với `getEventVersion`/`appendEvents(expectedVersion)` để phát hiện stale writer.
- Test một tool call bị bỏ dở và cách `SessionTurnAdvisor` đóng nó khi có turn mới.
- Test không resume một pending confirmation sau khi turn mới đã chốt kết quả thay thế.
- Không giữ JDBC transaction mở trong suốt lúc chờ LLM/tool.

## 18. Bộ test hồi quy và kỹ thuật phát hiện lỗi

### 18.1. Ma trận bắt buộc

| Kịch bản | Input/cách tạo | Kỳ vọng |
| --- | --- | --- |
| Hai turn đơn giản | `U1,A1,U2,A2` | Giữ đúng thứ tự |
| Cửa sổ vừa khít | `maxMessages=4`, bốn message | Không evict |
| Cắt đúng `USER` | `maxMessages=5` với system | Bỏ đúng turn cũ |
| Cắt giữa `ASSISTANT` | Turn nhiều message | Dịch tới user tiếp theo, không giữ nửa turn |
| Một turn dài hơn window | 4 message, `maxMessages=3` | Có thể bỏ toàn bộ non-system turn |
| Thay system | Thêm system mới | System cũ bị thay theo policy |
| Tool call/result hợp lệ | Call ID `call-7` và response `call-7` | Không orphan, role chính xác |
| Tool result sai ID | Call `call-7`, result `call-8` | Validator phát hiện |
| Tool result đi trước | TOOL trước ASSISTANT call | Validator phát hiện |
| Hai tool calls, thiếu một result | `call-a`, `call-b`; chỉ có a | Không coi turn completed hợp lệ |
| Session `lastN(2)` | Đuôi tool turn có 4 message | Mở rộng về `USER`, trả 4 event |
| Filter ẩn USER | Filter chỉ ASSISTANT/TOOL | Không giả định tự mở rộng về user |
| Compaction 3→1 turn | Giữ lastTurns(1) | Full log còn, active view giữ nguyên turn |
| Summary synthetic | Summarizer bật | Phân biệt synthetic turn và turn thật |
| Prompt qua Advisor | Chat Model giả capture prompt | History trước user mới, không trùng |
| Tool loop hai rounds | Model→tool→model | Chỉ một user turn |
| Unanswered tool call | Tool call thiếu result trong log | Read guard không đưa prompt sai |
| Confirmation pause | Pending approval | Không tự thực thi tool hoặc resume sai |
| Streaming complete | Hai chunks | Một assistant final và đúng thứ tự |
| Streaming cancel | Hủy trước terminal | Không chốt final giả |
| Legacy JDBC | Ghi tool messages | Biết repository có thể filter chúng |
| Session JDBC | Ghi tool messages | Persist call/result và đúng seq |
| Hai request cùng ID | Barrier concurrent writes | Không mất/invert turn sau điều phối |
| Hai principal | Dùng A/B IDs | Không lấy nhầm memory |
| Xóa trong khi stream | Mark DELETING, chặn writer | Không hồi sinh turn sau xóa |
| Vector Store retrieval | Ký ức xa tìm theo nghĩa | Không suy “độ tương đồng cao” thành thứ tự thời gian |

### 18.2. Property-based testing

Ngoài vài fixture cố định, hãy sinh nhiều chuỗi turn hợp lệ:

```text
Turn = USER
       + 0..k lần [ASSISTANT(tool_calls) + TOOL(results)]
       + 0..1 lần ASSISTANT(final)

Conversation = Turn1 + Turn2 + ... + TurnN
WindowSize = 1..M
```

Với mỗi chuỗi và kích thước:
1. Dùng cửa sổ Spring AI thực hoặc một reference model độc lập.
2. Kiểm tra mọi non-system message còn lại **bắt đầu ở đầu turn**.
3. Kiểm tra thứ tự của các message còn lại là một **suffix của các turn nguyên vẹn**, không đảo.
4. Với Session filter, kiểm tra kết quả cuối **không cắt giữa turn** khi có turn-start trong tập lọc.
5. Kiểm tra bảo toàn tool call/result cho completed turns, không tạo orphan.
6. Khi kích hoạt compaction, kiểm tra full log giữ nguyên nguồn và active view hợp lệ.

Đây là mô tả **chiến lược kiểm thử**; có thể dùng jqwik hoặc QuickTheories trong ứng dụng Java. Đừng viết một property “cửa sổ lúc nào cũng có đúng N message”: nó trái hợp đồng turn-boundary eviction.

### 18.3. Metamorphic tests

Một vài quan hệ dễ kiểm chứng mà không cần LLM thật:
- Thêm một turn **mới và hoàn chỉnh** không được đảo thứ tự các turn còn giữ.
- Tăng `maxMessages` không được làm mất thêm một turn hợp lệ khi cùng một lịch sử được nạp ở một lần xử lý (cần lưu ý khác biệt nếu chạy incremental eviction từ các trạng thái đã mất dữ liệu).
- Thay `conversationId` nhưng không đổi nội dung phải tạo lịch sử độc lập.
- Tắt compaction không được làm thay đổi thứ tự **raw append log** đã ghi.
- Thay provider/model stub không được ảnh hưởng phép so sánh message role/ID ở một fixture cố định.
- Bật logging/metrics Advisor không được tự tạo message mới hoặc subscribe stream lần thứ hai.

**Đừng chạy test property trên LLM thật** nếu mục đích là invariant cấu trúc: nondeterminism, chi phí và độ trễ làm lỗi khó tái hiện.

## 19. Các lỗi kiểm thử thường gặp

### Lỗi 1 — Chỉ dùng `assertEquals(N, memory.get(id).size())`

Đếm đúng không chứng minh thứ tự đúng, thậm chí có thể trái với turn-boundary eviction. **Sửa:** so sánh role + text + ID theo thứ tự và điểm bắt đầu lượt.

### Lỗi 2 — Đồng nhất maxMessages với số turn

Một turn có nhiều message, nhất là khi gọi công cụ. **Sửa:** đếm `UserMessage` mở lượt, không lấy `messages.size()/2`.

### Lỗi 3 — Tưởng `Session EventFilter.lastN(n)` phải trả đúng n

Nó có thể **trả nhiều hơn n** khi mở rộng ngược về đầu lượt. **Sửa:** test lower bound và toàn vẹn turn.

### Lỗi 4 — Tưởng window legacy luôn giữ n message cuối

Nếu điểm cắt rơi giữa lượt, hệ thống dịch tới user tiếp theo; có thể giữ ít hơn n. **Sửa:** test whole-turn eviction.

### Lỗi 5 — Dùng `getMessages` để đo active view

`SessionService.getMessages` đọc full message log; `getActiveMessages` đọc active view. **Sửa:** chọn đúng API và chấm riêng.

### Lỗi 6 — Sort event theo timestamp

Timestamps có thể trùng, còn compaction xây view theo boundary. **Sửa:** giữ insertion/sequence order.

### Lỗi 7 — Đọc `ToolResponseMessage.getText()` và tưởng đã giữ tất cả content parts

Với media/multimodal, text không bao quát mọi nội dung. **Sửa:** test `getResults()` và `getParts()` khi ứng dụng có media.

### Lỗi 8 — Yêu cầu mọi paused tool call trong raw log đều có result

Pause đang chờ duyệt có thể hợp lệ. **Sửa:** kiểm tra trạng thái workflow và read guard của prompt.

### Lỗi 9 — Dùng legacy JDBC để kiểm thử persistence của tool messages

Repository legacy JDBC có thể lọc các message đó. **Sửa:** dùng `JdbcSessionRepository` khi cần lưu tool flow.

### Lỗi 10 — Test Chat Model bằng câu trả lời tự nhiên

Model có thể đoán đúng dù prompt thiếu lịch sử. **Sửa:** capture `Prompt.getInstructions()` và so sánh cấu trúc.

### Lỗi 11 — Dùng `Thread.sleep` để tạo race

Không deterministic, dễ flaky CI. **Sửa:** barrier/latch/fake repository có lịch điều khiển.

### Lỗi 12 — Chỉ test cùng conversation ID trong một thread

Không phát hiện rò rỉ liên tenant hoặc lost update. **Sửa:** test nhiều ID, nhiều principal và concurrency.

### Lỗi 13 — Coi streaming `onNext` là assistant final

Chunk là phần của response, không phải turn hoàn chỉnh. **Sửa:** kiểm tra normal completion và readback memory.

### Lỗi 14 — Không kiểm tra quyền trước memory retrieval

`conversationId` là định danh, không phải quyền. **Sửa:** service xác thực owner/tenant trước khi gọi Advisor; test `FORBIDDEN` riêng.

## 20. Bài thực hành

### Bài tập A — Xác định điểm cắt hợp lệ

Cho chuỗi:

```text
S U1 A1 U2 A(tool-a) T(a) A2-final U3 A3
```

Với `MessageWindowChatMemory.maxMessages(5)`, hãy xác định message còn lại và giải thích vì sao `ToolResponseMessage` không thể là message đầu cửa sổ. Sau đó áp `EventFilter.lastN(2)` cho **full Session log tương đương, không tính S trong các event test**. Giải thích vì sao hai API có thể cho kết quả khác nhau mà vẫn đúng hợp đồng.

### Bài tập B — Tạo validator có nhiều tool calls

Mở rộng `TurnAssertions` để hỗ trợ:
- Hai tool calls trong một assistant reply;
- Tool ID bị trùng và fallback position key theo provider;
- `ToolResultPart` có nội dung đa phương thức;
- Một tool result báo lỗi nhưng vẫn có ID hợp lệ;
- Một turn kết thúc `returnDirect` mà không có final assistant.

**Đạt:** không bỏ sót một result hoặc nhầm “có result” với “tool thành công”.

### Bài tập C — Session 2.1 và compaction

Tạo 10 turn, trong đó một turn có hai vòng tool. Test `EventFilter.lastN(3)`, compaction giữ `lastTurns(2)`, full log và active view. Bật summarizer giả trả một summary kiểm soát được, xác minh synthetic summary turn và không tăng số user turns thật.

**Đạt:** không mất event gốc và không cắt tool call/result.

### Bài tập D — Thứ tự prompt qua ChatClient

Dùng Mockito Chat Model với `MessageChatMemoryAdvisor` và hai conversation IDs. Sau hai lượt A, một lượt B, capture ba `Prompt` và đối chiếu role/text ở đúng ID.

**Đạt:** prompt A2 chứa A1 trước user mới; prompt B không chứa bất kỳ thông tin nào của A.

### Bài tập E — JDBC và concurrency

Dùng Testcontainers PostgreSQL cho `JdbcSessionRepository`. Tạo một session, chạy các turn qua service có **một active turn**. Cho hai HTTP requests tới gần như đồng thời; kiểm tra thứ tự event, số event và không có result mồ côi. Bỏ cơ chế serialize trong môi trường test cô lập để thấy race có thể xảy ra.

**Đạt:** kết quả bền vững qua restart và có quy tắc thứ tự theo session, không dựa vào timestamp.

### Bài tập F — Streaming hoàn tất, lỗi và hủy

Fake Chat Model phát chunks thành công, lỗi giữa chừng và bị subscriber cancel. Đọc lại memory sau từng nhánh; phân biệt `UserMessage` đã chấp nhận, assistant partial và assistant final.

**Đạt:** không lưu mỗi chunk như một turn, không biến cancel thành completion.

### Tự đánh giá

**1. Một turn bắt đầu bởi message nào?** Thông thường bởi `UserMessage` và kéo dài đến ngay trước `UserMessage` kế tiếp.

**2. Có phải mỗi turn luôn có hai message?** Không; tool call/result và nhiều rounds làm một turn có nhiều message.

**3. `MessageWindowChatMemory.maxMessages(5)` có luôn trả năm message không?** Không; whole-turn eviction có thể làm danh sách ngắn hơn.

**4. `EventFilter.lastN(2)` có thể trả bốn event không?** Có; nó mở rộng về đầu turn nếu điểm cắt rơi giữa turn.

**5. Vì sao không xóa tool-call message mà giữ tool result?** Vì provider cần cặp tool-call/result hợp lệ; một result mồ côi có thể làm prompt bị từ chối.

**6. Tại sao `getMessages` khác `getActiveMessages`?** Một bên đọc full message log, một bên đọc active view sau compaction.

**7. Thứ tự Session event có nên sắp bằng `Instant` không?** Không; thứ tự append/seq mới là hợp đồng đọc log.

**8. Legacy JDBC Chat Memory có phù hợp để lưu tool transcript đầy đủ không?** Không; nhiều tool messages bị lọc. Dùng Session JDBC nếu cần lưu toàn bộ tool flow.

**9. Tool call chưa có result trong raw log có luôn là lỗi không?** Không; có thể là trạng thái pause hợp lệ, nhưng prompt phải được xử lý bởi read guard hoặc quy trình đóng pending calls.

**10. Lấy memory A bằng ID A có tự chứng minh người gọi có quyền đọc không?** Không. Cần kiểm tra principal/tenant/owner tại backend.

## 21. Tài liệu tham khảo

- [Spring AI 2.1 — Chat Memory, turn-boundary eviction và MessageWindowChatMemory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI 2.1 — Session Memory: append-only log và active view](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI 2.1 — Session Concepts: turn, synthetic summary và event ordering](https://docs.spring.io/spring-ai/reference/api/session/concepts.html)
- [Spring AI 2.1 — Event Filtering và `EventFilter.lastN`](https://docs.spring.io/spring-ai/reference/api/session/event-filter.html)
- [Spring AI 2.1 — Session ChatClient Integration, read guard và tool loop](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI 2.1 — Session Compaction và WindowCompactionStrategy](https://docs.spring.io/spring-ai/reference/api/session/compaction.html)
- [Spring AI 2.1 — ChatClient và MessageChatMemoryAdvisor](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1 — Tool Calling và advisor order](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1 — `AssistantMessage.Builder` Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/AssistantMessage.Builder.html)
- [Spring AI 2.1 — `ToolResponseMessage` Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/ToolResponseMessage.html)
- [Spring AI 2.1 — `EventFilter` Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/session/EventFilter.html)
- [Spring AI 2.1 — `SessionService` Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/session/SessionService.html)
- [Spring AI 2.1 — `ChatMemoryRepository` Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html)
- [Project Reactor — StepVerifier](https://projectreactor.io/docs/core/release/reference/testing.html)
- [JUnit 5 — Assertions](https://junit.org/junit5/docs/current/user-guide/)

> **Ghi nhớ:** Kiểm thử memory không chỉ là đếm message. Với **`MessageWindowChatMemory`**, điểm cắt được dịch **về phía trước** để giữ những turn nguyên vẹn, nên cửa sổ có thể ngắn hơn `maxMessages`. Với **Session Memory `EventFilter.lastN`**, điểm bắt đầu được mở rộng **ngược về đầu turn**, nên kết quả có thể dài hơn `n`. Luôn kiểm tra **thứ tự theo sự kiện, vai trò, cặp tool-call/result, ranh giới lượt và prompt thực sự gửi model**; đồng thời tách full log khỏi active view, giữ quyền tenant và không biến streaming partial thành assistant final.
