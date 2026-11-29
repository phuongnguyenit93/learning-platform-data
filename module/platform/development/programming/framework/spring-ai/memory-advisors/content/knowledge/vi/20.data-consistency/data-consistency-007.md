# Thiết kế mã yêu cầu để hỗ trợ xử lý lặp an toàn

> **Chương:** Nhất quán dữ liệu  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Phạm vi học:** Quản lý ngữ cảnh hội thoại bằng `ChatMemory`, `ChatMemoryRepository`, các Advisor của `ChatClient`, cửa sổ thông điệp và bộ nhớ ngữ nghĩa `VectorStore`; thiết kế mã yêu cầu (`requestId`) để kiểm soát retry, phân quyền, chi phí và tính nhất quán.  
> **Nhánh API thực hành:** Spring AI **2.0.x**, Java **17+**, Spring Boot, ví dụ persistence bằng PostgreSQL. API Chat Memory truyền thống được đánh dấu deprecated từ Spring AI 2.1.0; xem mục 19.

## 1. Vấn đề thực tế: người dùng hỏi một lần, hệ thống ghi hai lần

Học viên bấm gửi câu hỏi:

```text
USER: "Hãy tóm tắt phần ChatMemoryRepository mà tôi vừa học."
```

Backend gọi mô hình và mô hình đã xử lý câu hỏi, nhưng kết nối HTTP bị ngắt trước khi trình duyệt nhận câu trả lời. Trình duyệt tự retry. Nếu ứng dụng không xác định được đó là **cùng một yêu cầu nghiệp vụ**, nó có thể:

- Gọi model **lần thứ hai**, phát sinh thêm token và chi phí.
- Ghi hai `UserMessage` có cùng nội dung vào `MessageWindowChatMemory`.
- Ghi hai `AssistantMessage` khác nhau vì kết quả LLM không hoàn toàn tất định.
- Gây eviction những lượt cũ vì `maxMessages` bị chiếm bởi dữ liệu lặp.
- Thêm hai vector document vào `VectorStore`, khiến ký ức ngữ nghĩa bị trùng.
- Gọi tool có tác dụng bên ngoài (đặt lịch, gửi email, tạo phiếu) **hai lần**.

Một người dùng cũng có thể chủ động đặt cùng câu hỏi ở **hai thời điểm khác nhau**. Vì vậy không thể lấy nội dung text làm dấu hiệu duy nhất để gộp hai lần hỏi.

**Yêu cầu hệ thống:** khi cùng một *yêu cầu logic* được gửi lại, backend phải nhận ra nó, không xử lý song song thành hai lượt độc lập, và có khả năng trả lại kết quả đã hoàn thành hoặc báo chính xác trạng thái chưa hoàn tất.

**Đây không phải tính năng mặc định của `ChatMemory.CONVERSATION_ID`**. Conversation ID gom những *lượt khác nhau* vào một thread; request ID phân biệt một lượt logic và các lần thử của nó.

## 2. Ba loại ID có vai trò khác nhau

| ID | Phạm vi và vòng đời | Ví dụ | Dùng để làm gì? |
| --- | --- | --- | --- |
| `conversationId` | Xuyên suốt nhiều lượt trong một thread | `conv-5f8a...` | Chọn memory/history theo hội thoại; cấp cho `ChatMemory.CONVERSATION_ID` |
| `requestId` (idempotency key / turn ID) | Ổn định qua **mọi retry của một lượt logic** | `req-7a14...` | Phát hiện yêu cầu trùng; lưu trạng thái và trả lại kết quả |
| `attemptId` | Thay đổi theo **mỗi lần thực thi** / gọi provider | `attempt-003` | Phân biệt lần thử, đo lỗi và chi phí; không dùng để gộp retry |

Ví dụ:

```text
conversationId = C123
  requestId = R01: hỏi "ChatMemory là gì?"
       attemptId = A01 (timeout)
       attemptId = A02 (retry nếu chính sách cho phép)
  requestId = R02: hỏi "ChatMemoryRepository thì sao?"
       attemptId = A03 (thành công)
  requestId = R03: người dùng CỐ Ý hỏi lại "ChatMemory là gì?"
       attemptId = A04
```

`R01` và `R03` có **nội dung giống nhau nhưng là hai lượt khác nhau**. Ngược lại, `A01` và `A02` là hai attempt của **cùng R01**. Dựa vào chuỗi câu hỏi hay chỉ dựa vào conversation ID sẽ phân loại sai.

### 2.1. Ai cấp request ID?

Có hai thiết kế hợp lệ:

1. **Frontend tạo một UUID ngẫu nhiên** khi người dùng thực hiện hành động gửi và tái sử dụng UUID đó cho retry tự động. Backend xác thực định dạng, kiểm tra scope và lưu ràng buộc; ID không tạo ra quyền.
2. **Backend cấp mã lượt** trước khi bắt đầu xử lý và gửi cho client; khi kết nối lỗi, client dùng lại mã đó. Thiết kế này cần một endpoint hoặc handshake để cấp mã trước khi gọi model.

Điểm bất biến là **cùng logical turn → cùng `requestId`**, còn một lượt mới cố ý → request ID mới. Không tạo UUID mới trong mỗi retry handler, và cũng không dùng một UUID cố định cho cả hội thoại.

Giả sử client gửi header:

```http
POST /api/chat/threads/thread-42/turns HTTP/1.1
Idempotency-Key: 8ca3ca98-ef4a-451b-b075-e6af7208a57d
Content-Type: application/json

{"message":"Tôi đang học gì?"}
```

Tên header `Idempotency-Key` là **quy ước HTTP ứng dụng**, không phải một tham số mà Spring AI tự đọc. Service phải kiểm tra và thực thi bằng database/transaction của mình; `ChatClient` không tự chống trùng chỉ vì header tồn tại.

## 3. “Idempotent” có nghĩa gì trong một hệ thống gọi LLM?

Một thao tác được coi là **idempotent theo nghiệp vụ** nếu thực hiện cùng một yêu cầu logic nhiều lần không tạo thêm tác dụng bên ngoài ngoài kết quả được phép của lần đầu.

Với API ChatClient, cần phân biệt các mức bảo đảm:

| Mức bảo đảm | Ví dụ | Có thể cam kết khi nào? |
| --- | --- | --- |
| **At-most-one active execution** | Hai HTTP request cùng ID không đồng thời gọi model | Có khóa claim nguyên tử trên request ID |
| **Replay kết quả thành công** | Retry sau success trả đúng answer đã lưu, không gọi model mới | Có kho kết quả bền vững và ràng buộc scope/fingerprint |
| **Exactly-once ghi lượt vào DB nội bộ** | Không có hai bản `turn` cùng request ID | Có UNIQUE constraint và transaction ghi trạng thái cùng dữ liệu lượt |
| **Exactly-once toàn hệ thống** | Không bao giờ gọi model/tool ngoài DB hai lần dù crash/network | **Không thể suy ra** từ transaction DB nội bộ; cần hỗ trợ idempotency của từng hệ thống ngoài hoặc cơ chế reconciliation |
| **Không mất lượt khi retry** | Hai request khác nhau cùng thread được xếp đúng thứ tự | Cần điều phối riêng theo `conversationId`, không chỉ khóa theo request ID |

Đặc biệt, mô hình có thể **đã tạo câu trả lời** nhưng backend không nhận được vì timeout; không có cách chắc chắn kết luận model chưa chạy chỉ từ exception. Một retry có thể gọi provider lần nữa và bị tính phí lần nữa. Trong tool calling, tác dụng bên ngoài có thể đã xảy ra trước khi request gặp lỗi.

**Mục tiêu thực tế:** đặt một ranh giới idempotency rõ ràng ở tầng ứng dụng, chỉ công bố trạng thái có thể chứng minh và có phương án xử lý các trạng thái **chưa biết kết quả**.

## 4. Vòng đời một lượt có idempotency key

Mỗi request ID có thể được theo dõi bằng một state machine:

```mermaid
stateDiagram-v2
    [*] --> PENDING: INSERT claim (chưa tồn tại)
    PENDING --> SUCCEEDED: commit kết quả + trạng thái
    PENDING --> FAILED_FINAL: input/policy lỗi vĩnh viễn
    PENDING --> IN_DOUBT: timeout / lỗi sau side effect / worker crash
    IN_DOUBT --> PENDING: reconciliation + retry có fencing
    IN_DOUBT --> SUCCEEDED: tìm được kết quả đã commit
    IN_DOUBT --> FAILED_FINAL: xác minh không thể hoàn tất
    SUCCEEDED --> [*]
    FAILED_FINAL --> [*]
```

| Trạng thái | Khi request trùng xuất hiện | Phản hồi API minh họa |
| --- | --- | --- |
| **Chưa có key** | Claim nguyên tử; chỉ một caller trở thành owner | Tiếp tục xử lý |
| `PENDING` với lease còn hiệu lực | Không chạy model lần nữa | `202 Accepted` hoặc `409 Conflict` kèm `Retry-After` |
| `SUCCEEDED` | Trả **kết quả đã lưu** | `200 OK`, cùng `requestId` và answer |
| `FAILED_FINAL` | Trả cùng lỗi/khuyến nghị sửa input | Mã 4xx hoặc trạng thái nghiệp vụ tương ứng |
| `IN_DOUBT` | Không retry mù khi chưa biết tác dụng bên ngoài | `202`, điều tra/reconcile |
| Cùng key nhưng **payload khác** | **Từ chối**; không sử dụng bản ghi cũ cho yêu cầu mới | `409 Conflict` |

Đây là **state machine ứng dụng đề xuất**, không phải enum có sẵn của Spring AI. Việc chọn HTTP `202` hay `409` cho request đang chạy là quyết định API; cần nhất quán và tài liệu hóa cho client.

### 4.1. Luồng hai request đồng thời

```mermaid
sequenceDiagram
    participant C1 as HTTP request #1
    participant C2 as Retry #2
    participant DB as Idempotency DB
    participant AI as ChatClient / Model
    C1->>DB: claim(tenant, requestId, fingerprint)
    DB-->>C1: OWNER + fencing token 1
    C2->>DB: claim(cùng tenant, requestId)
    DB-->>C2: PENDING (không phải owner)
    C2-->>C2: Trả 202, không gọi model
    C1->>AI: call(model)
    AI-->>C1: answer
    C1->>DB: completeIfOwner(token=1, answer)
    DB-->>C1: SUCCEEDED
    C1-->>C1: HTTP 200
    Note over C2: Retry sau đó sẽ đọc lại answer đã lưu
```

**Không làm:** `SELECT` để kiểm tra key chưa tồn tại rồi `INSERT` một cách độc lập không có UNIQUE/atomic insert. Hai request có thể cùng quan sát “chưa tồn tại” và đều gọi model.

## 5. Xác định ranh giới của idempotency key

Không nên chỉ xây key bằng `requestId` thô và cho mọi user truy cập cùng một bảng không kiểm tra quyền. Có hai lựa chọn phổ biến:

- Khóa theo `(tenantId, requestId)`. ID lượt phải duy nhất trong tenant; nếu key cũ được dùng với conversation khác thì trả **conflict** vì fingerprint khác. Dễ kiểm soát việc một mã chỉ đại diện **một hành động**.
- Khóa theo `(tenantId, conversationId, requestId)`. ID có thể lặp giữa conversation, nhưng phải kiểm tra đầy đủ scope khi đọc/ghi. Có thể phù hợp khi API cấp mã tuần tự trong từng thread.

Trong bài, chọn **`PRIMARY KEY (tenant_id, request_id)`** và lưu `conversation_id` làm một phần fingerprint. Không lưu key dưới dạng `PRIMARY KEY (request_id)` nếu ID do những client khác nhau cấp mà chưa có bảo đảm duy nhất toàn hệ thống; không bao giờ trả cached answer của tenant khác cho người hỏi.

### 5.1. Fingerprint của nội dung request

Nếu client tái sử dụng một request ID nhưng đổi câu hỏi, model, tool permission hoặc conversation ID, đó **không phải cùng thao tác**. Backend cần lưu một fingerprint tính từ các tham số có ý nghĩa nghiệp vụ:

```text
fingerprint = HMAC-SHA256(serverSecret, canonical(
  tenantId,
  authenticatedUserId,
  conversationId,
  question,
  modelPolicyVersion,
  allowedToolScope,
  relevantOptions
))
```

**Đây là công thức thiết kế, không phải API Spring AI.** Dùng HMAC có secret ở server nếu cần giảm nguy cơ brute-force câu hỏi ngắn từ hash; không log canonical payload hoặc fingerprint kèm thông tin giúp suy đoán nội dung. `canonical(...)` phải có encoding chuẩn, version schema và quy tắc ổn định: không phụ thuộc thứ tự key JSON, locale hoặc khoảng trắng ngẫu nhiên do serializer.

**Không bắt buộc mọi trường cấu hình đều nằm trong fingerprint.** Chọn những trường làm thay đổi ý nghĩa thao tác, ghi rõ hợp đồng API và cách xử lý khi config/model version thay đổi trong lúc retry. Trường requestId chính nó không thay thế fingerprint.

### 5.2. Phân quyền trước khi lộ kết quả cached

Trình tự cần giữ:

1. Xác thực người dùng/tenant.
2. Kiểm tra người dùng được phép truy cập `threadId`; lấy **canonical conversation ID** ở backend.
3. Validate request ID và input; tính fingerprint theo policy.
4. Claim/lookup bản ghi theo scope đã kiểm tra.
5. Chỉ trả cached answer nếu **owner, conversation và fingerprint** khớp.

Không tiết lộ một request ID tồn tại, trạng thái hoặc answer chỉ vì client biết được UUID. UUID giúp giảm va chạm, **không phải quyền truy cập**.

## 6. Bảng trạng thái bền vững: database là nơi phân xử

Một `ConcurrentHashMap` trong một JVM có thể thử nghiệm ý tưởng nhưng không đủ cho nhiều instance hoặc restart. Hãy dùng **kho có UNIQUE constraint và thao tác claim nguyên tử**. Ví dụ PostgreSQL:

```sql
-- Schema nghiệp vụ minh họa, KHÔNG phải bảng có sẵn của Spring AI.
CREATE TABLE chat_turn_claim (
    tenant_id        VARCHAR(128) NOT NULL,
    request_id       UUID NOT NULL,
    user_id          VARCHAR(128) NOT NULL,
    conversation_id  VARCHAR(256) NOT NULL,
    payload_hmac     CHAR(64) NOT NULL,
    state            VARCHAR(32) NOT NULL,
    owner_token      UUID,
    fence            BIGINT NOT NULL DEFAULT 1,
    lease_until      TIMESTAMPTZ,
    answer_ciphertext BYTEA,
    error_code       VARCHAR(80),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, request_id),
    CHECK (state IN (
        'PENDING', 'SUCCEEDED', 'FAILED_FINAL', 'IN_DOUBT'))
);

CREATE INDEX idx_chat_claim_conversation
    ON chat_turn_claim (tenant_id, conversation_id, created_at);
```

**Giải thích lựa chọn:**

- `PRIMARY KEY (tenant_id, request_id)` là người phân xử **ai đã chiếm claim**. Không dùng vòng `if (!exists) insert` trong RAM.
- `conversation_id`/`user_id`/`payload_hmac` cho phép phát hiện một key bị dùng lại sai phạm vi hoặc sai nội dung.
- `owner_token` và `fence` giúp từ chối một worker cũ hoàn thành khi quyền xử lý đã chuyển sang worker khác.
- `lease_until` dùng để biết cần kiểm tra/reconcile một request có vẻ bị bỏ dở. **Lease hết hạn không chứng minh provider chưa xử lý.**
- `answer_ciphertext` đại diện cho kết quả lưu mã hóa; tùy chính sách có thể chỉ lưu ID để lấy từ kho kết quả có phân quyền.
- `error_code` nên là mã lỗi ngắn theo danh sách cho phép, không lưu nguyên exception chứa prompt hoặc tool arguments.
- `created_at` và `updated_at` giúp retention và giám sát; không dùng chúng làm thứ tự hội thoại duy nhất.

Với ứng dụng chứa thông tin nhạy cảm, hãy cân nhắc khóa mã hóa, thời hạn lưu, cách xóa trên backup và quyền truy cập bảng. Bảng idempotency có thể chứa cached answer nên nó **cũng là nơi lưu dữ liệu cá nhân**, không phải log vô hại.

### 6.1. Claim nguyên tử với INSERT ... ON CONFLICT

```sql
-- Chạy trong transaction ngắn; ownerToken do server sinh.
INSERT INTO chat_turn_claim (
    tenant_id, request_id, user_id, conversation_id,
    payload_hmac, state, owner_token, lease_until
)
VALUES (
    :tenantId, :requestId, :userId, :conversationId,
    :payloadHmac, 'PENDING', :ownerToken,
    now() + interval '90 seconds'
)
ON CONFLICT (tenant_id, request_id) DO NOTHING
RETURNING tenant_id, request_id, fence, owner_token;
```

Nếu `RETURNING` có một hàng, caller vừa **chiếm claim mới**. Nếu không có hàng, caller cần đọc trạng thái đã có **bằng một statement sau** và xác minh đủ owner/scope/fingerprint:

```sql
SELECT user_id, conversation_id, payload_hmac,
       state, fence, owner_token, lease_until,
       answer_ciphertext, error_code
FROM chat_turn_claim
WHERE tenant_id = :tenantId AND request_id = :requestId;
```

Với PostgreSQL `READ COMMITTED`, nếu insert xung đột một transaction khác đang commit, một câu `SELECT` **sau khi lệnh insert hoàn tất** sẽ đọc theo snapshot statement mới. Cần xử lý retry đối với lỗi transaction/deadlock và không mặc định câu SELECT luôn trả bản ghi khi có xóa/retention đồng thời.

**Không bao giờ:** thấy `INSERT ... DO NOTHING` rồi cứ tiếp tục gọi model. Không chiếm được claim thì caller **không phải owner**.

### 6.2. Commit thành công chỉ khi vẫn là owner

```sql
UPDATE chat_turn_claim
SET state = 'SUCCEEDED',
    answer_ciphertext = :encryptedAnswer,
    owner_token = NULL,
    lease_until = NULL,
    updated_at = now()
WHERE tenant_id = :tenantId
  AND request_id = :requestId
  AND state = 'PENDING'
  AND owner_token = :ownerToken
  AND fence = :fence
RETURNING request_id;
```

Nếu không có hàng được cập nhật, worker **không được công bố kết quả như thể đã commit**. Có thể claim bị thu hồi, request đã hoàn tất qua đường khác hoặc scope không hợp lệ; cần đọc lại và reconciliation.

**Quan trọng:** thao tác này chỉ chứng minh bảng claim đã cập nhật. Nếu memory, full transcript, vector index hoặc tool external dùng các kho khác, update trạng thái claim **chưa đồng nghĩa mọi side effect đã commit**.

### 6.3. Tại sao không giữ một database transaction qua lúc gọi model?

Một request tới LLM có thể mất nhiều giây hoặc lâu hơn. Giữ `SELECT ... FOR UPDATE`/transaction mở trong toàn bộ khoảng đó có thể giữ lock và connection quá lâu, gây contention hoặc timeout DB.

Thường nên:

1. Transaction ngắn để **claim** request.
2. Gọi model/tool **ngoài transaction DB**, có timeout và budget.
3. Transaction ngắn để **commit** kết quả nếu fence còn hợp lệ.
4. Có recovery/reconciliation khi tiến trình chết giữa các bước.

Nếu hệ thống bắt buộc tuần tự các lượt trong cùng conversation, hãy dùng **queue theo conversation** hoặc lease có fencing ở tầng điều phối; không giả định transaction claim theo `requestId` đồng thời giải quyết thứ tự của mọi request trong `conversationId`.

## 7. Java service mẫu: chống chạy trùng tại ranh giới ChatClient

Một API an toàn nên tách phần **phân quyền**, **idempotency store**, **fingerprint** và **gọi model**. Ví dụ sau là một **service chạy theo các interface/port nghiệp vụ**; bạn phải cung cấp triển khai PostgreSQL cho những port này.

```java
package com.example.learning.consistency;

import java.util.UUID;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

record VerifiedPrincipal(String tenantId, String userId) {}

interface ConversationAccess {
    // Xác thực ownership và trả canonical conversation ID từ backend.
    String requireOwner(VerifiedPrincipal principal, UUID threadId);
}

interface RequestFingerprint {
    // HMAC của payload canonical; không trả/ghi raw prompt vào log.
    String fingerprint(
            VerifiedPrincipal principal, String conversationId,
            String question);
}

enum ClaimType {
    OWNER, PENDING, SUCCEEDED, IN_DOUBT, FAILED_FINAL, CONFLICT
}

record ClaimDecision(
        ClaimType type, UUID ownerToken, long fence,
        String cachedAnswer) {}

interface TurnClaimStore {
    // Thực hiện INSERT UNIQUE atomically, kiểm tra owner/scope/fingerprint.
    ClaimDecision claim(
            VerifiedPrincipal principal, UUID requestId,
            String conversationId, String fingerprint);

    // Commit/replay phải dùng cùng key và fencing token.
    boolean completeIfOwner(
            VerifiedPrincipal principal, UUID requestId,
            UUID ownerToken, long fence, String answer);

    // Không đoán rollback khi model/DB có kết quả chưa chắc chắn.
    void markInDoubtIfOwner(
            VerifiedPrincipal principal, UUID requestId,
            UUID ownerToken, long fence, String errorCode);
}

enum ReplyStatus { COMPLETED, IN_PROGRESS, UNCERTAIN, REJECTED }

record AskReply(
        ReplyStatus status, String answer, boolean replayed) {}

@Service
public final class IdempotentChatService {

    private final ConversationAccess access;
    private final RequestFingerprint fingerprint;
    private final TurnClaimStore claims;
    private final ChatClient chatClient;

    public IdempotentChatService(
            ConversationAccess access,
            RequestFingerprint fingerprint,
            TurnClaimStore claims,
            ChatClient chatClient) {
        this.access = access;
        this.fingerprint = fingerprint;
        this.claims = claims;
        this.chatClient = chatClient;
    }

    public AskReply ask(
            VerifiedPrincipal principal, UUID threadId,
            UUID requestId, String question) {

        if (principal == null || threadId == null || requestId == null
                || question == null || question.isBlank()) {
            throw new IllegalArgumentException("Invalid request");
        }

        // Kiểm tra quyền TRƯỚC khi tìm bản ghi idempotency.
        String conversationId = access.requireOwner(principal, threadId);
        String payloadHmac = fingerprint.fingerprint(
                principal, conversationId, question);

        ClaimDecision decision = claims.claim(
                principal, requestId, conversationId, payloadHmac);

        return switch (decision.type()) {
            case SUCCEEDED ->
                    new AskReply(ReplyStatus.COMPLETED,
                            decision.cachedAnswer(), true);
            case PENDING ->
                    new AskReply(ReplyStatus.IN_PROGRESS, null, false);
            case IN_DOUBT ->
                    new AskReply(ReplyStatus.UNCERTAIN, null, false);
            case FAILED_FINAL, CONFLICT ->
                    new AskReply(ReplyStatus.REJECTED, null, false);
            case OWNER -> generateAndComplete(
                    principal, conversationId, requestId,
                    question, decision);
        };
    }

    private AskReply generateAndComplete(
            VerifiedPrincipal principal, String conversationId,
            UUID requestId, String question, ClaimDecision decision) {

        try {
            String answer = chatClient.prompt()
                    .user(question)
                    .advisors(a -> a.param(
                            ChatMemory.CONVERSATION_ID, conversationId))
                    .call()
                    .content();

            if (answer == null || answer.isBlank()) {
                claims.markInDoubtIfOwner(principal, requestId,
                        decision.ownerToken(), decision.fence(),
                        "EMPTY_ANSWER");
                return new AskReply(ReplyStatus.UNCERTAIN, null, false);
            }

            boolean committed = claims.completeIfOwner(
                    principal, requestId, decision.ownerToken(),
                    decision.fence(), answer);

            if (!committed) {
                // Không trả answer chưa được commit vào claim store.
                return new AskReply(ReplyStatus.UNCERTAIN, null, false);
            }
            return new AskReply(ReplyStatus.COMPLETED, answer, false);
        }
        catch (RuntimeException error) {
            claims.markInDoubtIfOwner(principal, requestId,
                    decision.ownerToken(), decision.fence(),
                    "MODEL_OR_MEMORY_FAILURE");
            return new AskReply(ReplyStatus.UNCERTAIN, null, false);
        }
    }
}
```

### 7.1. Chính xác service này bảo đảm gì?

**Nếu `TurnClaimStore` thực sự dùng UNIQUE/transaction/fencing**, service có thể chặn hai HTTP calls cùng request ID **cùng lúc** đi vào model. Nếu claim `SUCCEEDED` còn tồn tại, retry có thể nhận lại câu trả lời đã lưu mà không gọi model.

Tuy nhiên, đoạn code **chưa bảo đảm “memory chỉ có một USER và một ASSISTANT”** vì `MessageChatMemoryAdvisor` vẫn có thể **ghi USER trong `before()`**, trước khi model trả kết quả. Khi model lỗi, memory có thể đã thay đổi. `answer.isBlank()` được kiểm tra **sau** khi Advisor có thể đã lưu output.

Ngoài ra, nếu model đã trả answer và ghi memory, nhưng update claim thất bại, service sẽ báo `UNCERTAIN`. Một retry không được tự xem đó là một lượt hoàn toàn mới. Cần reconciliation dựa trên nguồn trạng thái có thẩm quyền và quy tắc retry của mục 10.

**Đừng gọi `claims.markInDoubtIfOwner` một cách mù quáng trong catch nếu chính phương thức đó đã lỗi**: tầng API phải xử lý việc không lưu được trạng thái bằng log sự kiện an toàn, mã lỗi chuẩn hóa và quy trình recovery. Mẫu này ưu tiên làm rõ ranh giới; production cần chính sách cho lỗi DB, timeout và exception của từng provider.

### 7.2. Ánh xạ AskReply sang HTTP

```text
COMPLETED + replayed=false → 200/201 + answer + requestId
COMPLETED + replayed=true  → 200 + cached answer + requestId
IN_PROGRESS                → 202 + requestId + Retry-After
UNCERTAIN                  → 202 + requestId + trạng thái đang điều tra
REJECTED do key sai payload → 409 Conflict
REJECTED do input sai       → 400/422 (theo API contract)
```

Đây là gợi ý ánh xạ, **không phải Spring AI tự tạo HTTP status**. Không dùng `500` như một tín hiệu “hãy tạo requestId mới”: như vậy client có thể vô tình nhân đôi side effect.

## 8. Ràng buộc trạng thái request với dữ liệu lượt hội thoại

Nếu sản phẩm yêu cầu chứng minh rằng một lượt **được lưu đúng một lần** trong database ứng dụng, có thể lưu một bảng `chat_turn` làm nguồn dữ liệu chuẩn tắc:

```sql
CREATE TABLE chat_turn (
    tenant_id         VARCHAR(128) NOT NULL,
    conversation_id   VARCHAR(256) NOT NULL,
    request_id        UUID NOT NULL,
    turn_sequence     BIGINT NOT NULL,
    user_payload      BYTEA NOT NULL,
    assistant_payload BYTEA NOT NULL,
    committed_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, conversation_id, request_id),
    UNIQUE (tenant_id, conversation_id, turn_sequence)
);
```

`user_payload` và `assistant_payload` là bản mã hóa/serialize của các message ứng dụng cần lưu, **không nhất thiết chỉ là text**. Với tool/media cần schema sự kiện có cấu trúc hơn; bảng hai payload phù hợp minh họa **một lượt text-only đã hoàn tất**.

Trong **cùng transaction** của database, có thể:

```sql
BEGIN;

-- Lock bản ghi thread để cấp turn_sequence tăng đúng thứ tự.
SELECT next_sequence
FROM chat_conversation
WHERE tenant_id = :tenantId
  AND conversation_id = :conversationId
FOR UPDATE;

-- Bảng chat_conversation phải được tạo và quản lý riêng.
-- INSERT mới nếu chưa có; unique constraint chặn ghi trùng requestId.
INSERT INTO chat_turn (
    tenant_id, conversation_id, request_id,
    turn_sequence, user_payload, assistant_payload
) VALUES (
    :tenantId, :conversationId, :requestId,
    :sequence, :encryptedQuestion, :encryptedAnswer
)
ON CONFLICT (tenant_id, conversation_id, request_id) DO NOTHING;

-- Chỉ tăng next_sequence nếu INSERT thật sự tạo lượt mới.
-- Cùng transaction phải cập nhật claim sang SUCCEEDED
-- khi requestId/ownerToken/fence còn hợp lệ.

COMMIT;
```

Đây là **sơ đồ transaction**, chưa phải một stored procedure hoàn chỉnh: `chat_conversation`, `next_sequence`, kiểm tra số hàng insert, câu update claim và xử lý xung đột phải được triển khai thực tế. Không tăng sequence khi insert bị trùng. Không giữ khóa thread qua toàn bộ thời gian model sinh câu trả lời.

**Lợi ích:** bảng `chat_turn` và trạng thái claim có thể commit **atomically nếu cùng database/transaction**. Nhưng nếu `MessageChatMemoryAdvisor` đang ghi một `ChatMemoryRepository` **khác**, hay Vector Store/index được cập nhật ngoài transaction, các side effect đó vẫn cần điều phối riêng.

### 8.1. Memory là read model, turn log là nguồn sự thật

Một thiết kế mạnh hơn cho sản phẩm cần retry và audit:

```mermaid
flowchart LR
    HTTP["HTTP + requestId"] --> AUTH["Auth + ownership"]
    AUTH --> CLAIM["Unique request claim"]
    CLAIM --> MODEL["ChatModel/ChatClient<br/>không auto ghi memory cho đường này"]
    MODEL --> TX["DB transaction:<br/>chat_turn + claim + outbox"]
    TX --> HISTORY[("Turn log<br/>source of truth")]
    TX --> OUTBOX[("Outbox")]
    OUTBOX --> PROJECT["Projector có idempotency"]
    PROJECT --> WINDOW["ChatMemory window"]
    PROJECT --> VECTOR["VectorStore memory nếu được phép"]
```

Trong mô hình này:

- **Canonical turn log** có `requestId` duy nhất và thứ tự `turn_sequence`. Một lượt chỉ được commit sau khi response đủ hợp lệ theo nghiệp vụ.
- `ChatMemory` là **projection** dùng làm prompt, không phải sổ ghi gốc; có thể tái dựng từ các lượt hợp lệ sau restart.
- `VectorStore` là projection ngữ nghĩa khác, có ID ổn định cho mỗi event/document và khả năng xóa theo scope.
- `Outbox` ghi cùng transaction với `chat_turn`, rồi worker cập nhật các projection bằng **idempotent upsert**. Nếu crash, event có thể phát lại mà không nhân đôi memory/vector.

Nếu muốn tự kiểm soát commit như sơ đồ, **không gắn `MessageChatMemoryAdvisor` vào chính đường gọi model đó**, bởi Advisor mặc định sẽ ghi memory trước/ sau model theo lifecycle của nó. Bạn có thể gọi `ChatModel` với prompt xây từ history đã xác thực, hoặc tùy biến `ChatClient` mà không lắp memory Advisor cho đường này. Khi dùng tool/RAG/streaming, cần bảo toàn workflow và các loại message; không thể chỉ thay mỗi một dòng gọi.

## 9. Hai cấp điều phối: theo request và theo conversation

Một request ID chỉ giúp gộp **các lần thử của cùng một lượt**. Nó không giúp xếp thứ tự **hai lượt khác nhau** cùng conversation.

```text
Cùng conversation C:
R1: "Tôi muốn học JDBC."            (model chậm)
R2: "Đổi sang Spring AI."            (model nhanh)

R2 hoàn tất trước R1.
Nếu cứ ghi theo thời điểm hoàn tất: [R2, R1]
Model lượt sau có thể tưởng JDBC là cập nhật cuối.
```

`ChatMemoryRepository.saveAll(conversationId, messages)` của Spring AI 2.0.x có ngữ nghĩa **thay thế toàn bộ snapshot**. `MessageWindowChatMemory.add` cần đọc lịch sử, nối message, cắt cửa sổ rồi ghi lại. Hai request với **request ID khác nhau**, nhưng cùng conversation, vẫn có thể:

```mermaid
sequenceDiagram
    participant A as R1
    participant B as R2
    participant M as Memory repository
    A->>M: get(C) -> [U0,A0]
    B->>M: get(C) -> [U0,A0]
    A->>M: saveAll([U0,A0,U1,A1])
    B->>M: saveAll([U0,A0,U2,A2])
    Note over M: U1/A1 có thể bị ghi đè
```

Để tránh, cần **hai lớp**:

| Lớp | Key | Bảo vệ điều gì? |
| --- | --- | --- |
| **Idempotency claim** | `(tenantId, requestId)` | Không xử lý trùng cùng một lượt |
| **Conversation sequencing** | `(tenantId, conversationId)` | Không đánh mất hoặc đảo thứ tự các lượt khác nhau |

### 9.1. Các phương án tuần tự hóa

1. **Queue theo conversation ID:** mọi lượt của một conversation đi vào cùng partition/consumer hoặc một hàng đợi có thứ tự; chỉ xử lý lượt tiếp sau khi lượt trước đã có trạng thái rõ ràng. Đơn giản nhất để giải thích quy tắc “học viên đổi ý sau”.
2. **Per-conversation lease + fencing:** lấy quyền chạy lượt ở đầu service, có version/epoch tăng khi owner thay đổi; commit phải kiểm tra fence. Cần cơ chế duy trì lease khi model chạy lâu.
3. **Optimistic concurrency:** mỗi lượt đọc `historyVersion` rồi commit với điều kiện version chưa đổi; khi conflict, tính lại ngữ cảnh và quyết định chạy lại model hay báo người dùng. Không mặc định cùng câu trả lời cũ vẫn đúng với history đã thay đổi.
4. **Append-only turn log:** ghi sự kiện theo `turn_sequence` và từ đó dựng view memory, tránh thay thế snapshot mà không có version trong luồng nghiệp vụ.

**Lưu ý:** khóa `synchronized` trên một instance không bảo vệ những instance Spring Boot khác. Một database lock chỉ bao quanh `saveAll` không đủ nếu phần đọc và model call đã chạy song song. Không giữ một transaction DB lâu qua call model; ưu tiên queue/lease đủ rộng hoặc kiểm tra version khi commit.

### 9.2. Khi client gửi lượt R2 trước khi R1 xong

Hợp đồng API nên quy định rõ:

- **Strict sequence:** R2 được queue sau R1; frontend hiển thị “đang xử lý lượt trước”.
- **User cancellation:** người dùng hủy R1, backend đánh dấu cancel và chặn mọi kết quả đến muộn của R1; R2 bắt đầu trên trạng thái được cho phép.
- **Parallel reasoning:** cho phép hai lượt chạy song song nhưng ghi **hai nhánh** hoặc có conflict resolution rõ ràng; không giả vờ chúng là một transcript tuyến tính.

Không có lựa chọn đúng cho mọi sản phẩm. Với trợ giảng có ngữ cảnh phụ thuộc mạnh vào lượt trước, strict sequence thường dễ bảo đảm tính đúng hơn.

## 10. Retry sau timeout, crash và trạng thái chưa biết

Retry không phải một vòng `catch (Exception) { callAgain(); }`. Trước khi thử lại, cần xác định **bước nào đã hoàn tất**.

| Vị trí lỗi | Điều đã có thể xảy ra | Tác động khi retry ngay | Quyết định an toàn |
| --- | --- | --- | --- |
| Trước khi claim request ID | Chưa có owner | Có thể claim lại | Retry với **cùng key** |
| Sau claim, trước khi gọi model | `PENDING` còn trong DB | Hai request cùng key bị chặn | Reconcile owner/lease, rồi chuyển quyền có fence |
| Trong `MessageChatMemoryAdvisor.before()` | USER có thể đã lưu | USER có thể bị lặp | Đọc trạng thái memory và quyết định recovery |
| Model timeout | Provider có thể đã chạy/tính phí | Hai lời đáp/calls có thể phát sinh | `IN_DOUBT`, giới hạn retry, kiểm tra provider/tool |
| Model trả answer nhưng DB chưa ghi | Có output ở RAM, chưa có receipt bền vững | Không có answer để replay sau crash | Retry/recovery có rủi ro chi phí; chính sách rõ ràng |
| Lưu canonical turn thành công, gửi HTTP lỗi | Turn đã commit | Ghi turn thứ hai nếu không có key unique | Trả cached answer từ turn đã lưu |
| Lưu memory thành công, claim DB lỗi | Memory có thể đã có USER/ASSISTANT | Retry Advisor có thể ghi lại | Reconciliation theo request ID ở nguồn có thẩm quyền |
| Gọi tool ngoài hệ thống rồi network lỗi | Side effect tool có thể đã xảy ra | Đặt lịch/thanh toán/gửi email hai lần | Tool nhận idempotency key riêng hoặc kiểm tra outcome |
| Stream gửi một phần rồi cancel | Client đã thấy một phần; memory có thể thay đổi | Kết quả nối/duplicate sai | Đánh dấu `CANCELLED/IN_DOUBT`, không giả completion |
| Delete thread trong khi retry đang chạy | Writer có thể ghi lại dữ liệu đã xóa | Vi phạm yêu cầu xóa dữ liệu | State `DELETING/DELETED` và fencing trên commit |

### 10.1. Lease hết hạn không phải quyền retry vô điều kiện

Giả sử worker A có lease tới 11:00:30, đang gọi model. Đến 11:00:31, một worker B thấy lease hết hạn. Nếu B tự bắt đầu lại khi A vẫn chạy, hệ thống có **hai lời gọi model**.

Cách dùng lease/fencing đúng hơn:

1. Chuyển trạng thái claim cũ sang `IN_DOUBT` khi không có heartbeat và cần điều tra.
2. Xác minh **kết quả canonical turn** đã được ghi hay chưa; nếu đã commit thì replay.
3. Khi chính sách cho phép thực thi lại, atomically cấp `ownerToken` mới và tăng `fence`.
4. Mọi commit của worker A phải từ chối vì fence cũ, kể cả khi provider trả kết quả đến muộn.
5. Nếu A đã gọi một tool ngoài hệ thống không hỗ trợ idempotency, fencing tại DB **không tự hoàn tác tool đó**.

Nếu không có cơ chế heartbeat/lease thực sự, **đừng đặt một timeout cố định rồi xem request chắc chắn thất bại**. LLM có thể cần thời gian dài cho tool loop hoặc phản hồi streaming.

### 10.2. Những lỗi nào được retry?

Thường có thể cân nhắc retry với backoff/jitter cho lỗi kết nối tạm thời, 429 hoặc 5xx, **nếu** provider/tool và trạng thái lượt cho phép. Không retry vô hạn với:

- Lỗi xác thực/quyền truy cập.
- Key đã dùng cho payload khác (409).
- Input hoặc schema không hợp lệ (400/422).
- Output bị chặn theo chính sách mà retry cùng input không thay đổi điều kiện.
- Một external tool mà kết quả đã có nhưng chưa được xác minh.

Retry có thể tăng token/model calls dù cuối cùng chỉ có một `chat_turn` trong database. Báo cáo chi phí phải tính theo **attempt**, còn business turn tính theo **requestId**.

## 11. Idempotency cho streaming và SSE

Streaming làm vấn đề khó hơn vì client có thể đã nhận một phần dữ liệu **trước khi** trạng thái `SUCCEEDED` được commit. Ví dụ:

```text
R1: SSE "Xin " -> "chào" -> mất kết nối
Backend: model có thể hoàn tất sau đó
Client reconnect: vẫn requestId=R1
```

Không được mặc định mở một `Flux` mới với cùng prompt là cách “tiếp tục stream cũ”. Với cold publisher, mỗi subscription có thể gọi model lại.

### 11.1. Chọn một chính sách reconnect

| Cách xử lý | Ưu điểm | Đổi lại |
| --- | --- | --- |
| **Không hỗ trợ resume** | Triển khai đơn giản | Client xem trạng thái `PENDING` và chờ answer hoàn chỉnh hoặc báo lỗi |
| **Replay khi đã `SUCCEEDED`** | Retry nhận đúng answer cũ | Không phát lại chính xác nhịp của từng chunk |
| **Durable SSE event log** | Có thể resume bằng `Last-Event-ID`/cursor | Cần lưu chunk/event có thứ tự, quyền truy cập, retention và giới hạn dung lượng |
| **Dùng chung một in-flight stream trong một node** | Có thể giảm trùng model calls ở một process | Không đủ nếu process chết hoặc client nối sang node khác |

Ví dụ hợp đồng API:

```http
POST /api/chat/threads/thread-42/turns
Idempotency-Key: 8ca3ca98-ef4a-451b-b075-e6af7208a57d

{"message":"Xin giải thích ChatClientMessageAggregator"}
```

Server trả `requestId` và một `statusUrl`. Client theo dõi:

```http
GET /api/chat/turns/8ca3ca98-ef4a-451b-b075-e6af7208a57d
```

Trong production, endpoint GET cũng phải xác thực owner, không cho người biết UUID đọc câu trả lời của người khác. Nếu cung cấp SSE event ID, cursor phải xác minh thuộc đúng `tenant/requestId`; không nhận cursor của một stream khác.

### 11.2. Aggregator không giải quyết idempotency

`MessageAggregator` và `ChatClientMessageAggregator` giúp tổng hợp các chunks thành response cuối ở những tầng API tương ứng. Chúng **không** tự:

- Lưu `requestId` vào database có unique constraint.
- Cấm hai subscription tạo hai model calls.
- Bảo đảm callback final chạy sau stream error/cancel.
- Cấp idempotency key cho tool bên ngoài.
- Commit canonical turn và vector document trong một transaction.

Với `MessageChatMemoryAdvisor`, USER có thể được ghi ở bước `before()` và ASSISTANT được ghi sau khi stream đã aggregate. Một stream lỗi giữa chừng có thể chỉ để lại USER. Nếu muốn retry không nhân đôi USER, không chỉ thêm `doOnError` vào Flux; phải thiết kế ranh giới commit hoặc logic reconciliation riêng.

## 12. Tác dụng bên ngoài: tool, Vector Store và outbox

### 12.1. Tool calling có thể cần key riêng

Một request `R1` có thể thực hiện nhiều bước tool:

```text
R1 -> searchDocs (chỉ đọc)
   -> createStudyPlan (ghi database)
   -> sendEmailNotification (dịch vụ ngoài)
```

Gộp R1 ở HTTP boundary **không bảo đảm** `sendEmailNotification` chỉ chạy một lần nếu worker crash rồi quy trình được resume sai vị trí. Với tool có side effect, cần một **operation ID ổn định**, ví dụ `R1:createStudyPlan:v1`, và hợp đồng idempotency riêng tại tool:

- Tool ghi DB: unique key `(tenantId, operationId)` trong cùng transaction.
- Tool gọi nhà cung cấp hỗ trợ idempotency key: truyền một key ổn định theo operation và kiểm tra contract provider.
- Tool không hỗ trợ idempotency: lưu outbox + trạng thái, kiểm tra kết quả bằng mã nghiệp vụ/cơ chế bù phù hợp; **không hứa exactly-once**.

**Không dùng một key chung cho hai công cụ khác nhau**. Nếu cả `createStudyPlan` và `sendEmail` dùng đúng một key nhưng nhà cung cấp coi key duy nhất theo namespace, có thể gây trùng giả hoặc kết quả khó truy vết.

### 12.2. VectorStoreChatMemoryAdvisor và embedding lặp

`VectorStoreChatMemoryAdvisor` lưu message text vào `VectorStore`. Việc retry toàn bộ `ChatClient` có thể thêm những document gần giống nhau dưới **ID vector khác nhau**. Search top-K sau đó ưu tiên những bản copy, tăng token và làm giảm diversity.

Giải pháp khi **tự quản ingestion**:

```text
documentId = stableId(tenantId, conversationId, requestId, messageRole)
metadata = { conversationId, tenantId, requestId, messageType }
```

Đây là **quy tắc thiết kế**, không phải cách `VectorStoreChatMemoryAdvisor` mặc định tự đặt document ID. Muốn upsert idempotent, backend phải hỗ trợ update theo ID hoặc ứng dụng xóa/ghi có kiểm soát, có ledger và kiểm thử hành vi thật. Nếu một lượt có nhiều assistant/tool events, cần event index/part ID để không gây va chạm.

**Xóa:** `chatMemory.clear(conversationId)` không tự xóa Vector Store. Khi một request bị hủy/xóa, outbox/projector cần biết không được index thêm dữ liệu của conversation đã chuyển trạng thái `DELETING/DELETED`.

### 12.3. Outbox không có nghĩa consumer chỉ chạy đúng một lần

Một outbox worker có thể xử lý sự kiện rồi chết trước khi đánh dấu `DELIVERED`; sự kiện sẽ được phát lại. Vì vậy **consumer của từng projection cũng phải idempotent**:

| Projection | Cách tránh trùng |
| --- | --- |
| Chat history | Unique `(tenantId, requestId, eventIndex)` |
| Memory window | Dựng lại từ turn log theo sequence hoặc apply version monotonic |
| Vector index | Stable document ID + upsert/ledger, dedup theo event ID |
| Audit event | Unique event ID hoặc idempotent insert |
| External tool | Provider idempotency key hoặc reconciliation |

Không dùng outbox rồi để consumer `repository.saveAll` dựa trên snapshot cũ, vì một sự kiện phát lại muộn có thể ghi đè trạng thái memory mới. Mỗi projection cần **thứ tự và version/offset** riêng.

## 13. Quyền riêng tư và vòng đời của mã yêu cầu

Idempotency giúp giảm gửi trùng dữ liệu, nhưng bản ghi của nó cũng chứa thông tin về người dùng và hành vi:

- Không nhét email, số điện thoại hay câu hỏi thô vào `requestId`. UUID ngẫu nhiên phù hợp hơn ID có thể đọc ngược danh tính.
- Không log nguyên câu hỏi, model output, tool arguments, prompt sau retrieval hoặc `ChatClientResponse.context()` chỉ để tìm request trùng.
- Với fingerprint, dùng HMAC có secret (hoặc cách bảo vệ phù hợp) và mã hóa/giới hạn quyền đối với cached answer; đánh giá nguy cơ đoán nội dung ngắn.
- Phân quyền mọi thao tác `claim/getStatus/getResult/delete` theo tenant/user/thread; không để UUID trở thành bearer token.
- Có TTL/retention cho `chat_turn_claim`, cached result, attempt logs và event buffer. Hết TTL thì **cam kết chống trùng cũng hết hạn**; không được tự quảng cáo xử lý trùng vô thời hạn.
- Nếu người dùng xóa conversation, làm sạch các claim/turn/stream events/vector liên quan theo chính sách, đồng thời chặn retry cũ làm dữ liệu xuất hiện trở lại.
- Không đưa idempotency key của người dùng sang log của provider/tool khi không cần; nếu phải truyền cho external idempotency, tạo scoped operation key riêng.

### 13.1. Không xóa record quá sớm

Nếu claim `SUCCEEDED` bị xóa sau 5 phút nhưng frontend còn retry sau 10 phút, backend sẽ coi key như mới và có thể gọi model lại. Hãy đặt thời hạn idempotency **dài hơn cửa sổ retry thực tế** và công bố thời hạn đó.

Nếu cần giữ khả năng nhận diện lượt đã commit lâu hơn nhưng không muốn lưu cached answer lâu dài, có thể giữ **tombstone tối thiểu** `(tenantId, requestId, fingerprint/status/turnRef)` trong khoảng phù hợp. Tuy nhiên, tombstone cũng là dữ liệu liên quan đến người dùng và chịu chính sách xóa.

### 13.2. Xóa hội thoại và request đang chạy

Nếu conversation chuyển sang `DELETING`, backend cần:

1. Từ chối claim request mới cho conversation này.
2. Đánh dấu/hủy các request đang xử lý hoặc vô hiệu hóa fencing token để ngăn **commit mới**.
3. Xóa chat memory, canonical turn log và các vector liên quan theo chính sách.
4. Không cho một retry cũ dùng requestId đã biết **tái tạo** memory sau khi xóa.
5. Đồng bộ trạng thái với retention của backup/replica, không nói “xóa vật lý ngay” khi chưa có bằng chứng.

Việc xóa chỉ ở `ChatMemoryRepository` không bao phủ cached answer trong bảng idempotency hoặc dữ liệu semantic memory.

## 14. Chi phí và observability: đếm attempt riêng với turn

| Metric | Khóa phân loại phù hợp | Giúp trả lời |
| --- | --- | --- |
| `logical_turns_total` | Trạng thái cuối của requestId | Có bao nhiêu lượt thực sự được người dùng gửi? |
| `provider_attempts_total` | Provider/model/loại lỗi | Một lượt gọi model mấy lần? |
| `idempotency_replay_total` | API endpoint/tenant nhóm | Có bao nhiêu retry được trả cache? |
| `claim_conflict_total` | Trạng thái conflict | Có ai dùng lại key sai payload không? |
| `in_flight_duplicate_total` | PENDING | Bao nhiêu request bị gộp khi đang chạy? |
| `in_doubt_total` và tuổi claim | Recovery queue | Có request nào cần điều tra? |
| `fencing_reject_total` | Worker/operation | Có owner cũ cố ghi muộn? |
| `conversation_version_conflict_total` | Service | Có lost-update được phát hiện không? |
| `memory_message_count` | Role/count, không text | Có USER lặp hoặc eviction bất thường? |
| `vector_duplicate_event_total` | Projection | Có embedding bị index hai lần không? |
| `tokens_input/output` và `llm_cost` | Provider/model/tenant được phép | Retry có phát sinh chi phí không? |

Không dùng `requestId`/`conversationId` làm **label cardinality cao** trên mọi metric time series; giữ chúng ở trace/log truy cập có kiểm soát với masking và retention. Metrics báo chi phí theo **attempt**, còn báo cáo số lượt nghiệp vụ theo **requestId**.

Với hệ thống có nhiều provider, ngoài token nên đo số lần gọi tool, số truy vấn Vector Store, số message đưa vào prompt và độ trễ DB/queue. Một lượt chỉ trả lời một lần không đồng nghĩa chỉ bị tính phí một lần nếu đã có nhiều attempt do lỗi.

## 15. Kiểm thử: bằng chứng phải nằm ở state và side effects

Với LLM, assert câu trả lời chứa một cụm từ không chứng minh idempotency. Một service có thể gọi model **hai lần** nhưng cả hai lần đều trả cùng text. Vì vậy bộ kiểm thử phải xác minh:

- Số lần gọi model/provider/tool.
- Số bản ghi `chat_turn` và trạng thái claim.
- Danh sách message trong `ChatMemoryRepository` theo role và thứ tự.
- Số vector documents được index cho một logical turn.
- Hành vi của retry cùng key, key khác payload, key khác conversation và key khác tenant.
- Recovery sau restart, lỗi network và hai request đến đồng thời.

### 15.1. Ma trận test hợp đồng

| Ca test | Các request | Điều cần xác minh |
| --- | --- | --- |
| Lượt mới | R1, payload P | Chỉ một owner nhận claim; có thể gọi model |
| Retry đang chạy | R1/P tới hai lần đồng thời | Một OWNER, một PENDING; một model call |
| Retry sau thành công | R1/P khi đã SUCCEEDED | Trả đúng cached answer, **không** gọi model |
| Cùng key nhưng payload khác | R1/P rồi R1/Q | CONFLICT, không trả answer cũ cho Q |
| Cùng key nhưng conversation khác | R1/C1 rồi R1/C2 | CONFLICT theo scope đã chọn |
| Hai request khác nhau cùng thread | R1/C và R2/C | Hai lượt hợp lệ; không lost update/đảo thứ tự |
| Hai tenant | tenantA/R1 và tenantB/R1 | Hai scope độc lập; không rò answer |
| Same text, requestId khác | R1/P rồi R2/P | Hai lượt **cố ý**, không tự gộp |
| Model ném lỗi trước output | R1/P | IN_DOUBT hoặc trạng thái failure đúng policy, không giả thành công |
| DB update lỗi sau model | R1/P đã sinh answer | Không trả “committed” khi chưa chắc trạng thái |
| Crash sau commit trước HTTP 200 | R1/P rồi retry | Reply từ canonical store, không tạo lượt thứ hai |
| Lease owner cũ trả muộn | Owner A fence 1, B fence 2 | A không được commit; không trả kết quả A như đã commit |
| Provider tool thực thi rồi timeout | R1 với external tool | Reconcile hoặc idempotency tool, không nhân đôi side effect |
| Retry sau thời gian TTL | R1 sau khi record hết hạn | Hành vi tuân thủ thời hạn đã công bố |
| Stream complete rồi reconnect | R1 | Replay answer/event đã lưu, không tạo stream model mới |
| Stream cancel/error | R1 | Không coi partial text là final; không ghi message trùng |
| Xóa thread khi đang xử lý | C chuyển DELETING | Worker cũ không thể ghi lại memory |
| Vector projector replay | Cùng event hai lần | Không có hai vector cho cùng event logical |

### 15.2. JUnit 5: contract test trên TurnClaimStore

Ví dụ dưới đây **giả định** đã có bean `TurnClaimStore` chạy trên PostgreSQL hoặc môi trường test tương đương. Các interface/record là những port ứng dụng ở mục 7, không phải class do Spring AI cung cấp:

```java
package com.example.learning.consistency;

import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class TurnClaimStoreContractTest {

    @Autowired TurnClaimStore claims;

    @Test
    void retryReplaysCommittedResponse() {
        VerifiedPrincipal principal =
                new VerifiedPrincipal("tenant-1", "user-1");
        UUID requestId = UUID.randomUUID();
        String conversationId = "test-conv-" + UUID.randomUUID();
        String fingerprint = "test-hmac-1";

        ClaimDecision first = claims.claim(
                principal, requestId, conversationId, fingerprint);
        assertEquals(ClaimType.OWNER, first.type());

        assertTrue(claims.completeIfOwner(
                principal, requestId,
                first.ownerToken(), first.fence(), "Câu trả lời A"));

        ClaimDecision retry = claims.claim(
                principal, requestId, conversationId, fingerprint);
        assertEquals(ClaimType.SUCCEEDED, retry.type());
        assertEquals("Câu trả lời A", retry.cachedAnswer());
    }

    @Test
    void sameKeyCannotBeReusedWithDifferentPayload() {
        VerifiedPrincipal principal =
                new VerifiedPrincipal("tenant-2", "user-2");
        UUID requestId = UUID.randomUUID();
        String conversationId = "test-conv-" + UUID.randomUUID();

        ClaimDecision original = claims.claim(
                principal, requestId, conversationId, "hash-P");
        assertEquals(ClaimType.OWNER, original.type());

        ClaimDecision changed = claims.claim(
                principal, requestId, conversationId, "hash-Q");
        assertEquals(ClaimType.CONFLICT, changed.type());
    }

    @Test
    void staleOwnerCannotCompleteAfterFencingChange() {
        // Arrange: bằng admin/test fixture, chuyển owner từ fence=1
        // sang fence=2 khi chính sách recovery cho phép.
        // Act: gọi completeIfOwner với token/fence cũ.
        // Assert: trả false và dữ liệu mới không bị ghi đè.
        // Cần triển khai fixture theo TurnClaimStore thật.
    }
}
```

Hai test đầu kiểm tra **hợp đồng idempotency**. Test thứ ba là **khung test** và chưa có assertion: triển khai fixture/hook test theo DB thực để mô phỏng chuyển owner; không đánh dấu nó là một test đã chứng minh tính an toàn cho tới khi có setup và assertion đầy đủ.

### 15.3. Kiểm tra claim đồng thời

Trong test tích hợp, hai thread cùng gửi một `(tenant, requestId, conversationId, fingerprint)` vào `TurnClaimStore` sau một barrier:

```java
import java.util.List;
import java.util.UUID;
import java.util.concurrent.*;
import static org.junit.jupiter.api.Assertions.*;

VerifiedPrincipal principal =
        new VerifiedPrincipal("test-tenant", "test-user");
UUID requestId = UUID.randomUUID();
String conversationId = "test-conv-" + UUID.randomUUID();
String payloadHmac = "test-hmac";

ExecutorService pool = Executors.newFixedThreadPool(2);
CountDownLatch start = new CountDownLatch(1);
try {
    Callable<ClaimDecision> call = () -> {
        start.await();
        return claims.claim(
                principal, requestId, conversationId, payloadHmac);
    };
    Future<ClaimDecision> one = pool.submit(call);
    Future<ClaimDecision> two = pool.submit(call);
    start.countDown();

    ClaimDecision a = one.get(10, TimeUnit.SECONDS);
    ClaimDecision b = two.get(10, TimeUnit.SECONDS);

    long owners = List.of(a, b).stream()
            .filter(x -> x.type() == ClaimType.OWNER)
            .count();
    assertEquals(1, owners);
    assertEquals(1, List.of(a, b).stream()
            .filter(x -> x.type() == ClaimType.PENDING)
            .count());
}
finally {
    pool.shutdownNow();
}
```

Đặt đoạn này trong phương thức `@Test` với một `claims` dùng **database thật và unique constraint**. Nên chạy test lặp, tăng số thread và thêm test qua **hai instance** để phát hiện race; một kết quả chạy đơn lẻ chưa chứng minh hệ thống không có lỗi trong mọi lịch thực thi. Thời hạn 10 giây là timeout của **test**, không phải thời hạn provider ở production.

### 15.4. Kiểm thử ChatMemory và dữ liệu bền vững

Với `MessageChatMemoryAdvisor` mặc định, hãy kiểm tra riêng:

1. Gọi model thành công, request ID R1 được `SUCCEEDED`; retry R1 chỉ replay, **không đi vào Advisor lần nữa**.
2. Model ném exception sau `before()`: kiểm tra `ChatMemory.get(conversationId)` để xem USER đã được ghi và chính sách phục hồi xử lý thế nào.
3. Hai request ID **khác nhau** cùng conversation: test quy tắc tuần tự/optimistic version, không chỉ unique request ID.
4. Dùng repository persistent, restart app giữa hai lượt và giữa claim/model/commit; kiểm tra state không mất.
5. Với `VectorStoreChatMemoryAdvisor`, assert số document theo **event ID/metadata có thẩm quyền**, không dựa chỉ vào `similaritySearch(topK)`.

Unit test fake model có thể kiểm tra số lời gọi; integration test SQL/NoSQL cần kiểm tra transaction, thứ tự và consistency; test Vector Store thật cần xác nhận metadata filter, ID và khả năng xóa.

## 16. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng `conversationId` làm idempotency key | Các lượt khác nhau bị gộp làm một | Cấp `requestId` riêng cho từng logical turn |
| Tạo requestId mới mỗi lần retry | Không phát hiện trùng | Giữ nguyên key qua mọi lần thử của cùng lượt |
| Hash raw question làm requestId | Hai lần hỏi cố ý giống nhau bị gộp | RequestId ngẫu nhiên + fingerprint để phát hiện sai payload |
| Chỉ dùng `ConcurrentHashMap` local | Hai node có thể cùng chạy model | Claim nguyên tử ở store chung |
| `SELECT NOT EXISTS` rồi `INSERT` | Race giữa hai request | UNIQUE constraint + atomic INSERT/compare |
| Không so fingerprint/scope | Key cũ có thể trả cached answer cho request khác | Kiểm tra tenant, user, conversation và payload |
| Coi timeout là “model chưa chạy” | Retry tạo thêm cost/side effect | `IN_DOUBT` và reconciliation |
| Coi `ChatMemory.CONVERSATION_ID` tự chống trùng | USER/ASSISTANT có thể được ghi hai lần | Idempotency ở service và state store |
| Chỉ khóa `saveAll` | Read–modify–write vẫn lost update | Queue/version/lease theo conversation |
| Trả answer trước khi commit trạng thái | Client thấy success nhưng retry không replay được | Commit receipt/canonical turn trước khi khẳng định success |
| Ghi claim và turn trên hai DB độc lập rồi gọi là atomic | Xóa/ghi một phần khi lỗi | Transaction cùng DB hoặc outbox/saga có reconciliation |
| Lease hết hạn tự động khởi động model mới | Hai execution song song | Fencing + kiểm tra outcome cũ |
| Retry `Flux` bằng subscription mới | Model có thể gọi lại | Stable requestId + replay/status rõ ràng |
| Ghi từng stream chunk thành memory | Cửa sổ bị phình và lộn thứ tự | Chỉ commit output hoàn chỉnh theo policy |
| Tin rằng outbox bảo đảm exactly-once consumer | Consumer có thể nhận event lại | Idempotent projector theo event ID |
| Xóa `ChatMemory` rồi bỏ quên claim/vector | Dữ liệu vẫn còn hoặc hồi sinh | Quy trình xóa nhiều kho và chặn writer cũ |
| Giữ cached answer không hạn | Tăng lưu trữ dữ liệu nhạy cảm | TTL, mã hóa và retention minh bạch |
| Ghi request ID/user ID vào metric label | Cardinality và rò rỉ metadata | Trace có kiểm soát, metric tổng hợp |

## 17. Bài tập tình huống

**Tình huống:** Hệ thống trợ giảng có một `ChatClient` singleton, `MessageChatMemoryAdvisor` giữ 8 message và `VectorStoreChatMemoryAdvisor` lưu ký ức ngữ nghĩa. Hai học viên A và B thuộc hai tenant; A có conversation C1.

```text
08:00:00 A gửi yêu cầu R1: "Tóm tắt Java Streams"
08:00:01 Server ghi USER trong memory và bắt đầu gọi model.
08:00:03 Model tạo xong answer, HTTP mất kết nối.
08:00:04 Browser retry R1 (cùng câu hỏi).
08:00:05 A gửi yêu cầu mới R2: "Bây giờ học Spring AI".
08:00:06 B gửi R1 trong tenant khác để hỏi "JDBC là gì?"
08:00:07 A yêu cầu xóa C1.
```

### Câu hỏi

1. Phân biệt rõ `conversationId` của C1, `requestId` của R1/R2, và `attemptId` của từng lần gọi model. B gửi cùng chuỗi R1 có phải conflict không khi khóa claim theo `(tenantId, requestId)`?
2. Trình bày client phải tái sử dụng requestId nào ở mốc 08:00:04; tại sao không tạo ID mới?
3. Viết pseudo-code `claim` nguyên tử bằng `INSERT ... ON CONFLICT DO NOTHING` và mô tả response cho retry khi R1 đang `PENDING`.
4. Mốc 08:00:03 chưa đủ để biết claim R1 đã `SUCCEEDED`. Phân biệt hai tình huống “answer đã commit vào DB” và “answer chỉ còn trong RAM”.
5. Khi R2 đến trong khi R1 chưa rõ trạng thái, nên queue, cancel hay cho chạy song song? Trình bày chính sách bạn chọn và hậu quả với memory.
6. Cho cùng request ID R1 nhưng message đổi thành “Kotlin là gì?”. Backend cần phản hồi gì? Điều kiện nào phải so trong fingerprint?
7. Giả sử Worker A giữ fence=3 nhưng lease hết hạn; Worker B được cấp fence=4 sau reconciliation. Khi A trả response đến muộn, làm sao chặn commit?
8. Nếu `MessageChatMemoryAdvisor` đã ghi USER nhưng model timeout, tại sao chỉ lưu requestId trong bảng claim không tự xóa USER đó?
9. Thiết kế `chat_turn` hoặc canonical event log với unique key để không có hai bản ghi cho R1, và mô tả cách dựng lại `MessageWindowChatMemory` từ nguồn đó.
10. Chọn một phương án SSE reconnect: trả trạng thái/answer sau hoàn tất hay replay event chunks. Những trường bổ sung cần lưu là gì?
11. Nếu tool của R1 gửi email trước timeout, request ID chung đủ để ngăn gửi lại chưa? Cần thêm loại operation ID nào?
12. Với hai tenant dùng chung Vector Store, làm sao tránh index trùng và tránh xóa nhầm dữ liệu B khi A xóa C1?
13. Tính những metric nào để đo **số lượt thực**, **số attempt/provider calls** và chi phí tăng do retry?
14. Xác định TTL cho idempotency record phù hợp cửa sổ retry client và yêu cầu xóa dữ liệu; điều gì xảy ra nếu client retry sau TTL?

### Gợi ý đối chiếu

- R1 và R2 của A là **hai lượt**. Retry tại 08:00:04 phải dùng **lại R1**; không gọi model lần thứ hai khi R1 còn claim hợp lệ hoặc đã thành công.
- `(tenantId, requestId)` cho phép A/R1 và B/R1 độc lập, nhưng backend vẫn phải phân quyền và so fingerprint/owner; không để người dùng chiếm key của người khác trong cùng tenant.
- R2 cần cơ chế **conversation sequencing** ngoài idempotency claim. Nếu R1 còn bất định, queue R2 là một lựa chọn bảo thủ để tránh đảo lịch sử.
- Việc model hoàn tất **không chứng minh** answer đã commit. Chỉ replay khi có kết quả bền vững xác minh được.
- Fencing từ chối writer cũ **ở điểm commit**; nó không thể tự hoàn tác external tool đã chạy.
- Xóa C1 phải ngăn request R1/R2 còn chạy ghi lại dữ liệu và phải tính tới canonical turn log, short-term memory, vector index, cache và bản ghi idempotency.

## 18. Checklist trước khi triển khai

- [ ] Phân biệt `conversationId`, `requestId` và `attemptId` trong API/database/trace.
- [ ] Mỗi logical turn có request ID ổn định qua retry; lượt mới có ID mới.
- [ ] Có policy server-side kiểm tra ownership và canonical conversation ID.
- [ ] Scope request ID rõ ràng theo tenant, có UNIQUE constraint/atomic claim.
- [ ] Khi key cũ dùng payload khác, trả conflict; không trả answer của request khác.
- [ ] Có fingerprint/canonicalization version và chính sách khi model policy đổi.
- [ ] Có state `PENDING/SUCCEEDED/FAILED_FINAL/IN_DOUBT`, không coi timeout là rollback.
- [ ] Replay answer đã commit thay vì gọi lại model khi `SUCCEEDED`.
- [ ] Nếu dùng lease, có fencing và cơ chế kiểm tra kết quả trước khi cấp lại quyền.
- [ ] Có tuần tự hóa/version riêng theo conversation để tránh lost update.
- [ ] Biết memory Advisor tự ghi USER/ASSISTANT và các trường hợp retry vẫn có thể làm bẩn memory.
- [ ] Nếu yêu cầu commit mạnh, có turn log độc nhất và outbox/projector idempotent.
- [ ] Tool có tác dụng bên ngoài có operation ID và reconciliation riêng.
- [ ] SSE/stream có quy tắc reconnect, completion và cancellation rõ ràng.
- [ ] Không index vector hai lần cho cùng event; có metadata/ID ổn định khi tự quản.
- [ ] Xóa thread chặn writer cũ, xóa claim/result, history, memory và vector theo scope.
- [ ] Có TTL của idempotency record, cached answer, logs và event buffer.
- [ ] Có integration tests concurrent claim, crash/restart, fencing, retry/cancel và cross-tenant.
- [ ] Metric đếm logical turns khác provider attempts và model/tool costs.
- [ ] Không log raw prompt, cached answer, context hoặc ID chứa dữ liệu nhạy cảm.

## 19. Tài liệu tham khảo và lưu ý phiên bản

**Phạm vi xác minh:** Các ví dụ Spring AI dùng contract `ChatClient`, `ChatMemory`, `ChatMemoryRepository` và Advisor ở nhánh **2.0.x**. `TurnClaimStore`, các bảng SQL `chat_turn_claim`/`chat_turn`, fingerprint, state machine và outbox trong bài là **thiết kế nghiệp vụ bổ sung**, không phải các tiện ích idempotency do Spring AI cung cấp.

Nguồn Spring AI chính thức:

- [Spring AI 2.0 — Chat Memory và vòng đời ChatMemory/Advisor](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI 2.0 — ChatClient API và truyền Advisor params theo request](https://docs.spring.io/spring-ai/reference/2.0/api/chatclient.html)
- [Spring AI 2.0 — Upgrade Notes: conversation ID bắt buộc, bỏ default ID](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html)
- [Spring AI 2.0.1 — Javadoc ChatMemoryRepository: saveAll replace snapshot](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html)
- [Spring AI 2.0.1 — Javadoc MessageWindowChatMemory](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/MessageWindowChatMemory.html)
- [Spring AI — Tool Calling: memory outside the tool loop](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — Chat Memory và cảnh báo deprecated ở 2.1](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html)

Nguồn về tính nhất quán và xử lý retry:

- [PostgreSQL — INSERT, ON CONFLICT và RETURNING](https://www.postgresql.org/docs/current/sql-insert.html)
- [PostgreSQL — Transaction Isolation và concurrency](https://www.postgresql.org/docs/current/transaction-iso.html)
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html)
- [RFC 9110 — HTTP Semantics, idempotent methods](https://www.rfc-editor.org/rfc/rfc9110.html)
- [IETF — Idempotency-Key HTTP Header (Internet-Draft; kiểm tra phiên bản/spec hiện hành)](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/)

**Lưu ý phiên bản:** từ Spring AI **2.1.0**, `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` truyền thống được đánh dấu **deprecated** để chuyển sang **Session Memory**, một kiến trúc lưu event rồi dựng view cho prompt. Session Memory có thể hỗ trợ quản lý lượt và tool events có cấu trúc tốt hơn, nhưng **không tự thay thế** idempotency key ở HTTP/API, transaction với tool bên ngoài hay bảo đảm retry của provider. Khi đổi phiên bản, phải đối chiếu lại API session, context key, dữ liệu lưu và kế hoạch migration.

**Kết luận:** `conversationId` chọn **nơi lưu lịch sử**, `requestId` nhận diện **một lượt logic** để chống xử lý trùng, còn `attemptId` phân biệt **những lần thực thi**. Một hệ thống retry an toàn cần claim nguyên tử, fingerprint và quyền sở hữu, response replay từ trạng thái bền vững, điều phối riêng theo conversation, fencing/reconciliation khi kết quả chưa chắc chắn và cơ chế idempotency cho các side effect ngoài model. Nếu thiếu các yếu tố này, một nút “thử lại” đơn giản có thể làm trùng memory, lệch thứ tự và tăng chi phí mà không ai nhận thấy.



