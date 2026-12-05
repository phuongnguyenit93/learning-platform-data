# Đồng bộ trạng thái token trong hệ thống OAuth 2.0 phân tán

## 1. Vì sao phải đồng bộ trạng thái token?

Trong một hệ thống OAuth 2.0 có nhiều **Authorization Server (AS)** và **Resource Server (RS)**, một opaque access token có thể được phát hành tại AS ở vùng A, được kiểm tra bởi AS ở vùng B và được sử dụng đồng thời tại hàng chục instance RS. Khi token hết hạn, bị thu hồi hoặc quyền cấp phát thay đổi, **mọi thành phần có thẩm quyền đưa ra quyết định truy cập phải quan sát được trạng thái mới đủ kịp thời**.

Giả sử nhân viên bị thu hồi quyền truy cập `orders-api` lúc 10:00:00. AS-1 ghi trạng thái revoked thành công, nhưng:

- AS-2 đang đọc **replica** chưa nhận được thay đổi và tiếp tục trả introspection `active: true`.
- RS-1 cache kết quả `active: true` trong 30 giây nên chưa cần gọi introspection lại.
- RS-2 đã nhận sự kiện xóa cache và chặn token.
- RS-3 đang mất kết nối với AS, không xác minh được token.

Nếu không có thiết kế đồng bộ, cùng một token có thể **được chấp nhận ở RS-1 nhưng bị từ chối ở RS-2** tại cùng thời điểm. Trạng thái này có thể xuất hiện trong một kiến trúc nhất quán cuối cùng (*eventual consistency*), nhưng phải có **giới hạn rủi ro được thỏa thuận**, chứ không được mặc định là an toàn.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, đồng bộ trạng thái đặc biệt quan trọng vì **opaque access token** thường được RS xác minh qua **token introspection (RFC 7662)**. RS phụ thuộc vào dữ liệu có thẩm quyền của AS, trực tiếp hoặc thông qua cache. Scope, audience, thời hạn, revocation và tình trạng của grant đều có thể ảnh hưởng đến việc token còn được chấp nhận hay không.

> **Mục tiêu bài học:** thiết kế cách **ghi, truyền, quan sát và thực thi thay đổi trạng thái** của token/grant qua nhiều instance AS–RS, biết rõ **mức độ nhất quán, độ trễ, hành vi khi lỗi và bằng chứng kiểm thử**.

## 2. Những tầng trạng thái cần phân biệt

“Đồng bộ trạng thái token” không chỉ là sao chép một cột `status` giữa hai database. Hệ thống có thể có nhiều nguồn thông tin với chức năng khác nhau:

| Tầng | Ví dụ | Vai trò | Rủi ro khi không đồng bộ |
| --- | --- | --- | --- |
| **Trạng thái có thẩm quyền tại AS** | Token record, grant, thời hạn, revocation marker | Xác định điều kiện hiệu lực theo chính sách | AS instance khác nhau cho kết quả khác nhau |
| **Bản sao/kho phân tán** | Primary/replica, multi-region database | Phục vụ đọc/ghi có độ trễ và phạm vi địa lý khác nhau | Replica lag khiến đọc trạng thái cũ |
| **Phản hồi introspection** | `active`, `scope`, `aud`, `exp`, `client_id` | AS công bố kết quả đã đánh giá cho caller hợp lệ | RS nhận metadata không còn phù hợp |
| **Cache introspection ở RS** | `active:true` còn TTL, metadata gắn token | Giảm tải mạng và độ trễ | RS vẫn tin vào snapshot trước revoke |
| **Cache/biểu diễn quyền nghiệp vụ** | Membership, owner của đơn hàng, trạng thái tài khoản | RS phân quyền trên đối tượng cụ thể | Token hợp lệ nhưng quyền tài nguyên đã bị rút |
| **Dòng sự kiện và audit** | `token.revoked`, `grant.disabled`, version, correlation ID | Lan truyền thông báo, theo dõi và phục hồi | Mất hoặc xử lý sai sự kiện invalidation |

Không được coi các bản sao là **nguồn có thẩm quyền ngang nhau** nếu kiến trúc không được thiết kế để giải quyết xung đột. Cần xác định **điểm cam kết thay đổi trạng thái** và quy tắc nào khiến một token không còn được chấp nhận.

Một điều cần nhớ: RFC 7662 cung cấp phản hồi **`active: true/false`**, **không chuẩn hóa một enum** `ISSUED`, `REVOKED`, `EXPIRED` cho kho nội bộ AS. Các trạng thái nội bộ dưới đây chỉ là ví dụ kiến trúc.

## 3. Trạng thái có hiệu lực được suy ra từ nhiều điều kiện

AS có thể lưu token với trạng thái `issued`, nhưng **tại thời điểm kiểm tra**, hiệu lực phải phụ thuộc các ràng buộc thực tế.

```text
effective_active(token, caller, now) =
    token_exists
    AND token_not_revoked
    AND grant_and_client_acceptable
    AND now >= not_before_if_any
    AND now < expires_at
    AND sender_binding_valid_if_required
    AND caller_allowed_to_introspect_this_token
    AND other_applicable_authorization_server_policy
```

Biểu thức này là **mô hình minh họa**. AS có thể dùng chính sách khác và trả metadata giới hạn theo người hỏi. Điều quan trọng là **trạng thái hiệu lực phải được tính từ nguồn dữ liệu đúng và đồng bộ**, không chỉ từ giá trị cờ đã lưu cách đây vài phút.

| Thay đổi | Cần đồng bộ gì? | Tác động dự kiến |
| --- | --- | --- |
| Token vừa được phát hành | Metadata, thời điểm hết hạn, grant, scope/audience | Introspection biết token mới theo cam kết phát hành |
| Token hết hạn | Thời gian và điều kiện hết hạn, không nhất thiết cần event | AS/RS không chấp nhận khi đã hết hạn |
| Token bị thu hồi | Marker thu hồi có thẩm quyền; cache/invalidation | Các lần xác minh mới trả token không hoạt động |
| Grant hoặc Client bị vô hiệu hóa | Trạng thái grant/Client và liên kết tới token | Token liên quan bị chặn theo chính sách |
| Scope/quyền bị rút | Trạng thái grant/chính sách và tác động lên token đã cấp | Không giữ quyền bị rút vượt giới hạn được đặt |
| Refresh token rotation | Quan hệ token cũ–mới và trạng thái tiêu thụ một lần | Ngăn hai refresh đồng thời cùng thành công sai chính sách |

**Thời hạn `exp` và thu hồi là hai cơ chế khác nhau.** Token có thể hết hạn chỉ do đồng hồ tiến lên, không cần một tiến trình chạy định kỳ cập nhật `status=EXPIRED`. Nếu hệ thống trì hoãn dọn bản ghi, việc đó không có nghĩa token vẫn active.

## 4. Kiến trúc điển hình: AS có thẩm quyền, RS quan sát qua introspection

```mermaid
flowchart LR
    C[OAuth Client] -->|Bearer opaque token| R1[RS instance 1]
    C -->|Bearer opaque token| R2[RS instance 2]
    R1 --> K1[(Cache introspection 1)]
    R2 --> K2[(Cache introspection 2)]
    R1 -->|Introspect khi cần| A1[AS instance A]
    R2 -->|Introspect khi cần| A2[AS instance B]
    A1 --> D[(Kho trạng thái có thẩm quyền)]
    A2 --> D
    A1 -->|Sự kiện sau commit| E[Event bus]
    E -->|Invalidation| R1
    E -->|Invalidation| R2
```

Sơ đồ mô tả **một kiến trúc tham khảo**, không phải yêu cầu bắt buộc của OAuth 2.0. AS có thể dùng nhiều database replica hoặc kiến trúc khác; cũng có thể không dùng event bus nếu TTL/ngân sách an ninh cho phép.

Có **hai đường truyền trạng thái**:

1. **Đường kéo (*pull*)**: RS introspect token qua AS. Khi AS đọc trạng thái mới và RS không dùng cache cũ, RS nhận biết revoke.
2. **Đường đẩy (*push*)**: AS công bố sự kiện thu hồi/thay đổi chính sách để RS xóa cache hoặc thay đổi phiên bản chính sách sớm hơn.

Đường push có thể giảm thời gian nhận biết nhưng **không được coi là luôn giao nhận thành công**. Một event bị thất lạc, một RS đang restart hoặc một mạng bị chia cắt đều có thể khiến một instance chưa nhận được invalidation. TTL và cách xác minh khi cache miss vẫn cần rõ ràng.

## 5. Mức độ nhất quán cần hiểu trước khi thiết kế

Những lựa chọn nhất quán có tác động trực tiếp lên bảo mật và availability:

| Mô hình | Tính chất | Đánh đổi khi dùng cho trạng thái token |
| --- | --- | --- |
| **Strong/linearizable read** trên trạng thái quan trọng | Đọc sau một revoke đã commit quan sát trạng thái mới theo cam kết của kho | Giảm stale, nhưng có thể tăng latency/giảm availability khi mất quorum |
| **Read-your-writes** trong một phiên/đường xử lý | Bên vừa ghi nhìn thấy cập nhật của mình | Chưa chắc các AS instance/RS khác đã thấy |
| **Eventual consistency** | Bản sao sẽ hội tụ nếu hệ thống tiếp tục hoạt động | Một replica có thể báo active sau revoke trong một khoảng không rõ nếu không có giới hạn |
| **Bounded staleness** | Giới hạn tuổi dữ liệu cũ dưới điều kiện vận hành đã xác định | Cần đo/kiểm chứng replica lag và thời gian lỗi |
| **Event invalidation** | RS nhận tín hiệu để xóa cache trước TTL | Phụ thuộc xác thực, giao nhận và phục hồi event |
| **Short-lived token** | Token tự hết hạn sau khoảng ngắn | Giảm thời gian lạm dụng tối đa, không thay thế revoke khi cần chặn nhanh |

**Không có lựa chọn nào vừa bảo đảm chặn tức thì tuyệt đối sau mọi revoke, vừa luôn cho phép mọi request trong mọi tình huống phân vùng mạng.** Hệ thống phải xác định ưu tiên: đối với API nhạy cảm, thường cần **không cấp quyền khi không chứng minh được token hợp lệ** (*fail closed*).

Cần thống nhất ít nhất ba thời điểm:

- **`t_commit`**: thay đổi trạng thái được AS/kho có thẩm quyền commit thành công.
- **`t_visible`**: các AS instance phục vụ introspection có thể quan sát trạng thái mới.
- **`t_enforced`**: các RS ngừng chấp nhận token theo chính sách, bao gồm cache và tầng phân quyền.

**`t_commit` không đồng nghĩa `t_enforced`.** Công bố sự kiện revoke hoặc trả HTTP 200 cho yêu cầu revoke cũng không tự chứng minh mọi RS đã ngừng chấp nhận token.

## 6. Dòng thời gian thu hồi: vì sao cache làm chậm đồng bộ?

Ví dụ AS có thẩm quyền cam kết thu hồi `otk_X` lúc 10:00:05. RS đã introspect token vào 10:00:00 và cache dương TTL 30 giây.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant K as Cache RS
    participant A as Authorization Server
    C->>R: Request với otk_X (10:00:00)
    R->>A: Introspect otk_X
    A-->>R: active true
    R->>K: Cache đến 10:00:30
    Note over A: Revoke commit lúc 10:00:05
    C->>R: Request lúc 10:00:12
    R->>K: Cache hit vẫn còn TTL
    K-->>R: active true từ trước revoke
    R-->>C: Có thể chấp nhận theo cache policy
    Note over K: Đến 10:00:30 cache hết hạn
    C->>R: Request tiếp
    R->>A: Introspect lại
    A-->>R: active false nếu AS thấy revoke
    R-->>C: Từ chối token
```

Nếu không có invalidation, RS có thể tiếp tục sử dụng snapshot đã xác minh **đến khi TTL hết**. Với AS replicas có trễ đồng bộ, **một lần introspection mới sau revoke vẫn có thể nhận `active: true`** từ replica cũ; việc cache tiếp kết quả đó làm tăng thời gian chấp nhận.

Trong một mô hình đơn giản có giới hạn:

```text
worst_case_revocation_visibility
  ≲ maximum_authoritative_state_read_lag
   + maximum_positive_cache_ttl
   + processing_and_network_margin
```

Đây chỉ là **ước lượng ngân sách kiến trúc** nếu từng thành phần có giới hạn đo được. Nếu replication lag không bị chặn hoặc một RS được phép dùng stale cache khi outage, **không thể suy ra giới hạn chặn cuối cùng** bằng công thức trên.

Ví dụ mục tiêu “toàn bộ RS chặn token trong tối đa 10 giây sau `t_commit`” đòi hỏi **ngân sách cho replication, cache và truyền sự kiện phải cộng lại dưới 10 giây**, kèm biên dự phòng. Đặt TTL đúng 10 giây rồi bỏ qua các độ trễ khác **không chứng minh đạt mục tiêu**.

## 7. Đồng bộ trạng thái tại các Authorization Server instance

Trước khi tối ưu RS cache, phải bảo đảm **các AS instance cùng đánh giá trạng thái có thẩm quyền**. Một số chiến lược thiết kế:

### 7.1. Đọc từ kho có bảo đảm nhất quán phù hợp

Với dữ liệu revocation nhạy cảm, AS có thể dùng một nguồn đọc đáp ứng tính nhất quán yêu cầu (ví dụ primary/leader read hoặc cơ chế đồng thuận được thiết kế đúng). Điều này giúp giảm trường hợp AS-2 introspect trên replica đã chậm. Đổi lại, latency và khả dụng khi leader mất kết nối có thể bị ảnh hưởng.

**Đọc từ primary không mặc nhiên bảo đảm mọi thứ**, nếu dữ liệu token và grant nằm trong nhiều kho chưa có giao dịch nhất quán. Phải bảo đảm các điều kiện cần cho quyết định `active` được quan sát dưới cùng hợp đồng nhất quán.

### 7.2. Bounded replication và kiểm tra độ trễ

Một AS có thể dùng replica để phục vụ tải lớn, nhưng phải đo **replication lag thực** và xác định cách xử lý khi replica trễ quá ngưỡng. Ví dụ nếu bản sao chưa cập nhật quá 2 giây, AS có thể chuyển sang nguồn đọc tin cậy hơn hoặc **không xác nhận token active** khi thiếu bằng chứng. Không được lặng lẽ trả kết quả cũ vô hạn.

### 7.3. Trạng thái grant ảnh hưởng nhiều token

Nếu một grant bị thu hồi, AS có thể:

- Ghi `grant.revoked_at` và mỗi lần introspection liên kết token tới grant để đánh giá;
- Hoặc duy trì một phiên bản/epoch grant, sau đó kiểm tra trạng thái token so với epoch chính sách;
- Hoặc vô hiệu hóa các token liên quan bằng thao tác có bảo đảm nhất quán tương ứng.

Không đủ nếu chỉ đổi `grant.status` ở một nơi nhưng introspection ở nơi khác **chỉ kiểm tra `token.status` và bỏ qua grant**. Phải xác định rõ revocation của grant tác động tới access token đã cấp như thế nào.

### 7.4. Không tạo “split-brain” cho revocation

Trong một sự cố phân vùng mạng, hai vùng không thể tùy ý cùng coi mình là nguồn ghi authoritative mà không có quy tắc giải quyết xung đột. Với cập nhật chặn quyền, ưu tiên mô hình **không làm mất sự kiện thu hồi**; nếu một vùng không đủ thông tin để xác nhận active, nó nên trả lỗi xác minh theo chính sách thay vì cho qua.

## 8. Ghi thay đổi trạng thái và sự kiện sau commit

Một sai sót phổ biến là:

1. AS phát event `token.revoked`.
2. Tiến trình gặp lỗi trước khi commit transaction thu hồi.
3. RS xóa cache, nhưng một introspection mới lại thấy token active, tạo trạng thái mâu thuẫn.

Ngược lại, nếu AS commit revoke thành công nhưng crash trước khi phát event, RS không nhận tín hiệu invalidation. Có thể giảm rủi ro bằng **transactional outbox pattern**:

```mermaid
flowchart TD
    A[Nhận yêu cầu thu hồi] --> B[Transaction tại kho có thẩm quyền]
    B --> C[Cập nhật token/grant revoked]
    B --> D[Ghi outbox event cùng transaction]
    C --> E{Commit thành công?}
    D --> E
    E -- Không --> F[Rollback, không báo revoke đã commit]
    E -- Có --> G[Worker đọc outbox]
    G --> H[Publish event có ID và phiên bản]
    H --> I[RS xử lý: invalidate cache]
    H --> J[Audit và monitoring]
    I --> K[RS introspect lại khi cần]
```

Mục đích của outbox là **ghi trạng thái và ý định phát sự kiện trong cùng giao dịch**. Worker có thể phát lại event khi thất bại; consumer vì vậy cần **idempotent**.

Ví dụ một sự kiện nội bộ giả định, **không phải schema OAuth tiêu chuẩn**:

```json
{
  "event_id": "evt-81f4",
  "type": "oauth.token.revoked",
  "issuer": "https://auth.example.test",
  "token_ref": "protected-fingerprint",
  "grant_ref": "grant-42",
  "state_version": 12,
  "committed_at": "2026-12-05T03:00:00Z",
  "correlation_id": "req-91ab"
}
```

Không đưa **bearer token thô**, refresh token, client secret hoặc dữ liệu cá nhân không cần thiết vào event bus. `token_ref` nên là một định danh nội bộ được bảo vệ, chỉ cho phép consumer được ủy quyền sử dụng để xác định cache entry cần invalidation.

## 9. Sự kiện trùng, sai thứ tự và độ bền của revocation

Event bus thường không bảo đảm “giao đúng một lần, đúng thứ tự toàn cục” trong mọi cấu hình. Những trường hợp cần xử lý:

| Trường hợp | Tác động nếu consumer xử lý ngây thơ | Cách làm |
| --- | --- | --- |
| **Event bị phát lại** | Xóa cache nhiều lần hoặc kích hoạt workflow sai | Invalidation idempotent theo `event_id`/version |
| **Event đến sai thứ tự** | Snapshot cũ ghi đè trạng thái mới | Dùng version/epoch và quy tắc không quay về trạng thái cũ |
| **Event bị mất** | RS giữ `active:true` tới hết TTL | TTL trần + cơ chế replay/reconciliation |
| **Consumer restart** | Mất dữ liệu in-memory và offset | Lưu checkpoint/offset, xử lý lại an toàn |
| **Producer crash sau commit** | Revoke thành công nhưng event chưa gửi | Outbox và retry publish |
| **RS tách mạng** | Không nhận event hoặc introspect | Không dùng cache quá TTL, fail closed khi không đủ chứng cứ |

Một cách đơn giản để ngăn trạng thái “hồi sinh” là **xóa cache khi nhận sự kiện revoke**, không tự ghi `active:true` từ event. Phản hồi introspection tương lai phải được đánh giá từ nguồn trạng thái đáng tin cậy, không dùng event cũ để khôi phục quyền.

Nếu dùng phiên bản `state_version`, phiên bản phải được cấp/so sánh trong **đúng phạm vi định danh** (token, grant hoặc tenant). Không dùng một số tăng cục bộ của hai vùng như một thứ tự toàn cục nếu không có cơ chế phối hợp.

### Idempotency và thứ tự ảnh hưởng tới refresh token rotation

Refresh token rotation thường yêu cầu token cũ chỉ được **tiêu thụ một lần**. Hai yêu cầu refresh đồng thời phải được giải quyết bằng thao tác **nguyên tử tại AS/kho trạng thái**, không chỉ bằng event eventual-consistency. Event phục vụ đồng bộ và audit sau commit; nó không thể thay thế điều kiện cập nhật nguyên tử cho thao tác cấp token mới.

## 10. Đọc/ghi nhất quán khi phát hành và gia hạn token

Đồng bộ trạng thái không chỉ liên quan đến revoke. Ngay **sau khi AS cấp opaque access token mới**, RS có thể lập tức gọi introspection qua một AS instance khác.

Nếu bản ghi token mới chưa kịp replicate, RS có thể nhận `active:false` dù Client vừa nhận token. Đây là ví dụ về **read-after-issue visibility gap**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A1 as AS vùng A
    participant D as Kho trạng thái
    participant A2 as AS vùng B
    participant R as Resource Server
    C->>A1: Xin access token
    A1->>D: Ghi token mới
    D-->>A1: Commit theo hợp đồng
    A1-->>C: access_token mới
    C->>R: Gọi API ngay với token mới
    R->>A2: Introspect
    A2->>D: Đọc trạng thái token
    D-->>A2: Token mới chỉ thấy nếu replication phù hợp
    A2-->>R: active true hoặc trạng thái chưa quan sát được
```

Để tránh lỗi:

1. Xác định thời điểm token được xem là **đã phát hành thành công**: phải có dữ liệu mà con đường introspection cam kết có thể đọc.
2. Thiết kế **read-your-writes hoặc read-after-issue** tại những điểm cần thiết; không trả token cho Client trước khi trạng thái cần để xác minh được durable/visible theo hợp đồng.
3. Nếu AS dùng nhiều vùng, cần chiến lược consistency hoặc routing được phê duyệt; không để Client phải thử token ngẫu nhiên cho đến khi có replica nhìn thấy.
4. Cache `active:false` nếu có phải có TTL ngắn và được kiểm soát: cache âm quá lâu có thể khiến một token mới tiếp tục bị từ chối ngay cả sau khi replication hoàn tất.
5. Với refresh token rotation, phản hồi chứa token mới và cập nhật token cũ phải được quản lý theo một đơn vị nhất quán phù hợp.

**Một kết quả introspection `active:false` không nên được Client/RS tự chuyển thành `active:true` chỉ vì “token mới có thể chưa replicate”**. Tối ưu khả dụng phải được triển khai ở phía AS/hạ tầng với cơ chế xác minh tin cậy; RS vẫn fail closed.

## 11. Đồng bộ kết quả introspection cache tại Resource Server

RS có thể có cache cục bộ ở mỗi instance, cache dùng chung hoặc kết hợp. Những phương án này có các đánh đổi:

| Phương án | Ưu điểm | Khó khăn |
| --- | --- | --- |
| **Cache cục bộ mỗi RS** | Latency thấp, ít phụ thuộc cache trung tâm | Mỗi instance nhận revoke ở thời điểm khác; invalidation fan-out |
| **Cache chia sẻ** | Dễ quản lý TTL và trạng thái giữa RS cùng phạm vi | Lộ metadata nếu phân quyền sai, thành điểm phụ thuộc thêm |
| **Không cache dương** | Quan sát trạng thái AS thường xuyên hơn | Tăng tải AS và độ trễ; outage ảnh hưởng nhiều hơn |
| **Cache TTL ngắn + push invalidation** | Giảm tải và cải thiện tốc độ chặn | Cần event bảo mật và cơ chế phục hồi khi bỏ lỡ |

Một **cache key** không nên chỉ là `hash(token)` trong hệ thống nhiều issuer/RS/tenant. Kết quả introspection có thể được AS giới hạn theo caller, audience hoặc chính sách. Khóa cache cần gắn các ngữ cảnh ảnh hưởng kết quả:

- Giá trị token qua fingerprint/HMAC được bảo vệ;
- **Issuer/AS** đáng tin cậy;
- Danh tính RS/caller introspection và **audience** tương ứng;
- Tenant đã được xác minh, phiên bản chính sách khi cần;
- Các điều kiện đặc thù nếu token ràng buộc với sender/thiết bị.

**Không cache quyền nghiệp vụ vĩnh viễn trong metadata token.** Một token hợp lệ với scope `orders.read` vẫn phải được RS kiểm tra quyền trên đơn hàng cụ thể theo chính sách đang hiệu lực.

### Xác định TTL dương

```text
if response.active is not exactly boolean true:
    reject_or_handle_according_to_policy()

remaining_lifetime = response.exp - now  # khi exp được AS cung cấp
positive_cache_ttl = min(
    configured_max_ttl,
    remaining_lifetime,
    maximum_revocation_staleness_budget,
    other_policy_limits
)

cache_only_if_ttl_positive_and_context_valid()
```

Đây là giả mã; cần dự phòng độ lệch đồng hồ và cách quản lý TTL bằng đồng hồ **monotonic** ở RS khi thích hợp. Nếu `exp` không có, RS cần một hợp đồng đủ tin cậy về lifetime hoặc chọn không cache; thiếu `exp` phải bị từ chối nếu hợp đồng yêu cầu nó.

**Không kéo dài TTL** khi AS timeout hoặc event bus gián đoạn. Việc sử dụng cache dương còn hạn là một quyết định chính sách **chấp nhận bounded staleness**, không phải bằng chứng trạng thái AS chắc chắn vẫn active.

## 12. Đồng bộ trạng thái scope, audience và quyền tài nguyên

Khi một grant bị thay đổi, không phải lúc nào AS cũng có thể sửa **scope/audience** của access token đã cấp một cách có ý nghĩa với mọi cách triển khai.

Ví dụ access token A từng có `scope=orders.read orders.write`. Quản trị viên rút `orders.write` ở thời điểm t1. Có các lựa chọn chính sách:

1. **Thu hồi token A**, yêu cầu Client xin token mới với scope thu hẹp;
2. **Đánh giá hiệu lực theo grant/chính sách hiện hành** và trả `active:false` cho token cũ;
3. Trong một kiến trúc opaque/stateful được thiết kế hỗ trợ, **cung cấp metadata scope đã thay đổi** cho lần introspection mới, đồng thời xác định cách cache RS nhận biết thay đổi.

Không có lựa chọn nào được tự động bảo đảm bởi RFC 7662. **Hợp đồng AS–RS phải quy định trạng thái token và quyền đã cấp được cập nhật như thế nào**, nhất là với những quyền có rủi ro cao. Với JWT access token được xác minh chữ ký cục bộ, claim cũ vẫn nằm trong token; thu hồi trước hạn thường cần kiểm tra trạng thái riêng.

Tương tự, **audience không nên được mở rộng ngầm** sau phát hành: một token dành cho `orders-api` không được tự có hiệu lực ở `billing-api` chỉ vì cấu hình cache hoặc metadata bị trộn. RS vẫn kiểm tra đúng audience ngay cả khi `active:true`.

Nếu quyền **trên bản ghi** đổi (ví dụ người dùng không còn thuộc nhóm quản lý đơn hàng 42), RS cần dùng nguồn chính sách nghiệp vụ đúng thời điểm. Invalidation của cache token **không tự đồng bộ** cache membership hoặc quyền trên dữ liệu; phải xác định ngân sách trễ và cơ chế riêng cho tầng này.

## 13. Không biến “không xác minh được” thành “đang hoạt động”

Phân biệt ba trạng thái thực hành:

| Tình huống | RS biết gì? | Hành động an toàn |
| --- | --- | --- |
| Introspection được xác thực, `active:true` và metadata/ràng buộc đủ | Có chứng cứ cho phép tiếp tục đánh giá quyền | Kiểm tra scope, audience, exp, quyền bản ghi |
| Introspection được xác thực, `active:false` | Token không được coi là hoạt động trong ngữ cảnh hỏi | Từ chối token |
| Timeout, lỗi kết nối, `5xx`, JSON sai schema, credential RS lỗi | **Không xác minh được** trạng thái hiện hành | Không cấp quyền nếu không có cache hợp lệ theo policy |

**Fail closed** không đồng nghĩa luôn trả `401 invalid_token`. Nếu AS không sẵn sàng, RS có thể trả **`503 Service Unavailable`** hoặc lỗi hạ tầng phù hợp để Client không hiểu nhầm rằng phiên chắc chắn đã hết hạn.

Khi dùng cache:

- Cache dương còn hạn chỉ được dùng nếu chính sách cho phép chấp nhận staleness đó và vẫn kiểm tra quyền request.
- Cache hết hạn **không được hồi sinh** trong outage.
- Lỗi AS không được ghi vào cache như `active:true`.
- Không dùng một **cache âm** `active:false` để che giấu lỗi hạ tầng; nếu cache âm được áp dụng, TTL và nguyên nhân phải được phân biệt đúng.

Retry introspection cần có **timeout hữu hạn, backoff/jitter, giới hạn concurrency** và cơ chế single-flight theo token/context để tránh *thundering herd*. AS bị nghẽn mà mọi RS cùng retry vô hạn có thể khiến sự cố kéo dài.

## 14. Bảo vệ đường đồng bộ và metadata nhạy cảm

Đường đồng bộ là một bề mặt an ninh, không chỉ là plumbing vận hành:

- **Introspection:** dùng TLS, RS được xác thực và phân quyền tại AS. Không cho Client tự chỉ định endpoint; tránh SSRF hoặc rò credential khi redirect.
- **Event bus:** xác thực producer/consumer, áp dụng ACL cho topic, mã hóa đường truyền và lọc dữ liệu event.
- **Cache:** phân quyền đọc/ghi, tách issuer/RS/tenant khi cần, giới hạn TTL và tránh công khai cache key chứa token thô.
- **Kho trạng thái:** kiểm soát thao tác revoke/rotation, ghi audit và bảo vệ backup; không ghi token thô ở mọi nơi.
- **Log/tracing:** không ghi `Authorization` header, refresh token, credential RS hoặc body introspection đầy đủ.
- **Sự kiện quản trị:** người yêu cầu thu hồi phải được xác thực/ủy quyền; event giả không được tùy ý vô hiệu hóa tài khoản hoặc làm lộ metadata.

Một **event thu hồi giả** có thể tạo từ chối dịch vụ nếu consumer tin mọi bản tin. Ngược lại, một event **“token active” giả** có thể nguy hiểm hơn nhiều nếu consumer dùng nó để ghi kết quả `active:true` vào cache. Quy tắc an toàn là **sự kiện có thể invalidation, nhưng chỉ bằng chứng xác minh hợp lệ từ AS mới cấp quyền**.

```text
KHÔNG AN TOÀN:
onEvent({ token, active: true }) => cache.put(token, { active: true })

AN TOÀN HƠN:
onAuthenticatedRevokeEvent(event) => cache.invalidate(event.token_ref)
nextRequest => performTrustedIntrospectionIfNeeded()
```

## 15. Giám sát độ trễ đồng bộ và bằng chứng đạt yêu cầu

Muốn nói “token bị thu hồi sẽ bị chặn trong 10 giây” thì phải **đo từ AS tới quyết định cuối cùng của RS**. Một dashboard chỉ hiển thị số lượng event phát ra không chứng minh được điều đó.

| Metric/audit gợi ý | Đo điều gì? | Khi tăng/cảnh báo |
| --- | --- | --- |
| `token_revocation_commits_total` | Số lần AS commit thu hồi thành công | Kiểm tra hành vi quản trị bất thường |
| `revocation_commit_to_visible_ms` | Trễ từ commit tới lúc introspection ở các AS instance thấy trạng thái mới | Replica lag, đồng bộ cross-region chậm |
| `revocation_commit_to_enforced_ms` | Trễ từ commit tới lúc RS ngừng chấp nhận token | Vượt SLO thu hồi |
| `event_outbox_backlog` và `event_delivery_lag_ms` | Sự kiện chờ phát hoặc consumer xử lý chậm | Invalidation không kịp |
| `introspection_active_false_rate` | Xu hướng kết quả token không hoạt động | Đổi chính sách, revoke, hết hạn tăng |
| `introspection_latency_ms` p50/p95/p99 | Chi phí đọc trạng thái tại AS | RS bị tăng tail latency |
| `introspection_cache_hit_ratio` | Tỷ lệ RS dùng cache | Có thể điều chỉnh TTL nhưng phải giữ ngân sách revoke |
| `introspection_error_rate` | Timeout/`5xx`/lỗi caller/schema | RS phải fail closed nhiều hơn |
| `refresh_token_reuse_detected_total` | Phát hiện refresh token cũ được dùng lại | Có thể replay hoặc race/lost response |

Các tên trên là **ví dụ**, không phải bộ metric chuẩn. Không gắn raw token, `sub`, email hoặc fingerprint làm label có cardinality cao. Khi cần điều tra một vụ việc, dùng audit bảo vệ với **correlation ID**, token reference nội bộ và phạm vi truy cập hẹp.

### Đo `t_enforced` thế nào?

Đối với một test thu hồi, ghi `t_commit` khi AS xác nhận transaction có thẩm quyền đã commit. Gửi các request kiểm thử đến **từng RS instance/zone** bằng token liên quan; ghi thời điểm cuối cùng API còn chấp nhận và thời điểm đầu tiên từ chối ổn định. Theo dõi thêm AS introspection response, cache hit, event delivery và các lần failover để xác định nguyên nhân.

Một kiểm thử chỉ gọi `POST /revoke` rồi kiểm tra `HTTP 200` **chưa đủ** chứng minh SLO. Cũng không thể suy ra toàn bộ hệ thống từ một RS duy nhất khi cache và routing có thể khác nhau.

## 16. Ví dụ thiết kế: yêu cầu chặn trong tối đa 10 giây

Giả sử một hệ thống xử lý dữ liệu nhạy cảm đặt yêu cầu: “Sau khi AS commit revoke, mọi RS phải ngừng cho phép access token đó trong không quá **10 giây**, dưới các giả định vận hành đã công bố.”

Một ngân sách **minh họa**, không phải giá trị chuẩn:

| Thành phần | Giới hạn mục tiêu |
| --- | ---: |
| Trễ AS trạng thái mới có thể đọc ở mọi điểm introspection | 1 giây |
| TTL cache dương tối đa của RS | 6 giây |
| Biên mạng, xử lý và lệch giữa instance/đồng hồ | 2 giây |
| Dự phòng | 1 giây |
| **Tổng ngân sách** | **10 giây** |

Nếu **replica lag vượt 1 giây**, hệ thống cần cơ chế cảnh báo và xử lý phù hợp, như đọc từ nguồn nhất quán hoặc từ chối xác nhận active khi thiếu chứng cứ. Nếu RS giữ cache 30 giây hoặc tự gia hạn TTL khi mất mạng, **không đạt yêu cầu 10 giây**.

Event invalidation có thể giúp chặn sớm, nhưng nếu bảo đảm phụ thuộc vào event thì phải xác định giao nhận, retry, kiểm tra xác thực, xử lý offline consumer và thời hạn cuối cùng. Đừng lấy latency event trung bình 100 ms rồi khẳng định “mọi RS chặn trong 100 ms”.

### Quy trình thiết kế thực tế

1. **Định nghĩa phạm vi**: token riêng lẻ, grant, phiên người dùng hay toàn bộ Client cần bị chặn?
2. **Chọn nguồn có thẩm quyền** và điểm commit cho revoke; xác định cách introspection đánh giá token + grant.
3. **Xác định tính nhất quán** của AS replicas, đặc biệt với thu hồi, phát hành token mới và rotation.
4. **Giới hạn cache TTL** theo `exp` và ngân sách revoke; phân vùng cache theo trust context.
5. **Triển khai invalidation** nếu cần SLO nhanh hơn TTL; chuẩn bị cơ chế khôi phục khi bỏ lỡ event.
6. **Quy định fail closed** khi AS/cache không còn bằng chứng hợp lệ.
7. **Kiểm thử đa vùng** với network partition, restart, event reorder và replica lag; đo kết quả ở RS.

## 17. Kịch bản lỗi quan trọng cần kiểm thử

| Test | Điều kiện tạo ra | Kết quả mong đợi |
| --- | --- | --- |
| **Revoke bình thường** | AS commit revoke rồi RS introspect mới | Token bị từ chối theo trạng thái mới |
| **RS còn cache dương** | Cache `active:true` trước revoke | Không chấp nhận vượt TTL/ngân sách được phê duyệt |
| **Replica AS trễ** | AS-2 đọc phiên bản trước revoke | Không vượt giới hạn nhất quán đã cam kết; cảnh báo khi quá ngưỡng |
| **Outbox worker crash** | Commit revoke xong, worker chưa publish | Event được gửi lại hoặc TTL trần vẫn bảo vệ |
| **Event bị gửi trùng** | Consumer nhận cùng `event_id` nhiều lần | Xử lý idempotent, không sinh tác dụng phụ sai |
| **Event đến sai thứ tự** | Phiên bản cũ đến sau phiên bản mới | Không khôi phục quyền từ dữ liệu cũ |
| **Consumer restart** | RS tắt khi AS phát revoke | Cache không tồn tại quá hạn; replay/reconcile khi cần |
| **Network partition** | RS mất kết nối tới AS, cache hết TTL | Không cấp quyền |
| **AS timeout/`5xx`** | Không có introspection hợp lệ | Không biến lỗi thành `active:true` |
| **Token vừa phát hành** | Gọi introspection qua replica khác ngay sau issuance | Kết quả tuân thủ read-after-issue contract |
| **Negative cache quá lâu** | Token mới từng nhận `active:false` do replica trễ | Không từ chối kéo dài ngoài TTL được đặt |
| **Hai refresh cùng lúc** | Dùng một refresh token rotation hai lần | Chỉ xử lý thành công theo chính sách một lần, cập nhật nguyên tử |
| **Mất response refresh** | AS đã commit rotation nhưng Client timeout | Không retry mù quáng, xử lý recovery đã thiết kế |
| **Thu hồi cả grant** | Một grant có nhiều access token | Các token liên quan bị xử lý đúng chính sách |
| **Đổi scope** | Rút `orders.write` ở grant | RS không tiếp tục chấp nhận quyền đã rút vượt ngân sách |
| **Đổi audience/issuer** | Migrate AS hoặc cấu hình RS | Cache cũ không làm token sai issuer/audience được chấp nhận |
| **Multi-tenant cache** | Hai tenant dùng token/subject reference tương tự | Không rò metadata hoặc quyền qua tenant |
| **Thời gian lệch** | Đồng hồ AS/RS có sai lệch được kiểm soát | Token không sống quá hạn theo policy, TTL tính an toàn |

Nên có **test hợp đồng** với mock AS để điều khiển thời gian, phiên bản và response, cùng **test tích hợp** với hệ thống thật để xác nhận giao dịch, replication, cache invalidation và kết quả cuối cùng tại RS. Không thay thế kiểm thử end-to-end bằng những bài unit test chỉ kiểm tra event đã được publish.

## 18. So sánh với JWT khi đánh giá đồng bộ trạng thái

| Chủ đề | Opaque access token + introspection | JWT access token xác minh cục bộ |
| --- | --- | --- |
| Trạng thái có thẩm quyền | AS thường quản lý trạng thái token/grant | AS phát token ký; RS có thể chỉ dựa vào claim và khóa |
| Xác minh tại RS | Gọi introspection hoặc dùng cache đã xác minh | Kiểm tra chữ ký, `iss`, `aud`, `exp`, scope cục bộ |
| Thu hồi trước hạn | AS có thể trả `active:false` khi trạng thái mới được nhìn thấy | Cần denylist, introspection hoặc cơ chế trạng thái bổ sung nếu cần chặn ngay |
| Độ trễ đồng bộ | AS replica lag, mạng và cache introspection | Cache denylist/khóa/chính sách, hoặc chờ token hết hạn |
| Khi AS không sẵn sàng | Cache miss có thể không xác minh được | RS có thể tiếp tục verify cục bộ nếu khóa còn hợp lệ và policy cho phép |
| Bảo vệ quyền | RS vẫn phải xét scope, audience, quyền bản ghi | RS cũng phải xét các điều kiện tương tự |

**JWT không đồng nghĩa “không có trạng thái”**; các hệ thống JWT có thể thêm session store, denylist hoặc token version. **Opaque token không bảo đảm thu hồi tức thì** chỉ vì nó là reference: còn phụ thuộc nơi đọc trạng thái, khả năng đồng bộ, cache và hành vi lúc lỗi.

Chọn mô hình dựa trên yêu cầu **độ trễ, chi phí xác minh, giới hạn revoke và khả năng chịu lỗi**, không chỉ dựa vào kích thước hay hình thức token.

## 19. Những nhầm lẫn cần tránh

1. **“AS đã commit revoke thì mọi RS ngừng nhận token ngay.”** Không nếu cache hoặc replica còn stale.
2. **“Sao chép một cột `status` giữa các database là đồng bộ xong.”** Không. Cần grant, thời hạn, chính sách, event và cache phù hợp.
3. **“Có event revoke thì khỏi cần TTL.”** Không. Event có thể mất, trễ hoặc đến sai thứ tự.
4. **“Introspection trả `active:true` nghĩa là chắc chắn đang đọc trạng thái mới nhất.”** Không nếu AS đọc replica trễ hoặc hệ thống cho phép stale.
5. **“AS timeout thì tạm coi token còn hoạt động.”** Không. Không có bằng chứng hợp lệ thì fail closed.
6. **“Thu hồi refresh token sẽ luôn tự thu hồi mọi access token.”** Phạm vi thu hồi phụ thuộc chính sách AS và quan hệ grant/token.
7. **“Có thể dùng event `active:true` để mở lại cache mà không xác minh.”** Không. Cấp quyền phải dựa trên xác minh tin cậy.
8. **“Token vừa cấp bị `active:false` thì RS nên tự cho qua.”** Không. Cần sửa consistency tại AS, không bỏ validation.
9. **“Một test RS từ chối sau revoke là đủ.”** Không khi có nhiều instance, vùng, tầng cache và network partition.
10. **“Scope/audience đã có trong cache thì không cần kiểm tra lại theo request.”** Không. RS vẫn phải xét route, tài nguyên và chính sách hiện hành.
11. **“JWT giải quyết đồng bộ tốt hơn vì không có cache.”** JWT thường không cần introspection mỗi request, nhưng thu hồi/quyền thay đổi trước hạn có bài toán đồng bộ riêng.

## 20. Câu hỏi tự kiểm tra

1. Phân biệt `t_commit`, `t_visible` và `t_enforced` trong một sự kiện revoke.
2. Vì sao `active: true` từ AS replica có thể là trạng thái cũ dù AS chính đã commit revoke?
3. RS có cache dương TTL 30 giây, mục tiêu revoke 10 giây: khi nào cấu hình đó không đạt?
4. Transactional outbox giải quyết lỗi nào giữa việc ghi revoke và phát event?
5. Vì sao consumer cần xử lý idempotent và các event đến sai thứ tự?
6. Một token vừa phát hành tại vùng A nhưng introspection tại vùng B trả `active:false`: đây có thể là lỗi consistency gì?
7. Nếu AS timeout và cache hết hạn, RS phải làm gì để fail closed?
8. Vì sao cache key phải tính cả issuer, RS identity và tenant khi các ngữ cảnh này ảnh hưởng kết quả introspection?
9. Rotation refresh token khác việc phát event trạng thái ở điểm yêu cầu tính nguyên tử nào?
10. Chỉ số nào chứng minh các RS thực sự ngừng chấp nhận token trong SLO sau revoke?
11. Khi quyền `orders.write` bị rút, vì sao chỉ xóa cache introspection có thể chưa đủ?
12. Opaque và JWT khác nhau ở đâu về đường đồng bộ trạng thái và yêu cầu thu hồi trước hạn?

**Ghi nhớ:** **Đồng bộ trạng thái token** là bảo đảm mọi quyết định xác minh dựa trên **trạng thái có thẩm quyền đủ mới**, qua AS replicas, introspection, RS cache và các cơ chế invalidation. Với **opaque access token**, `active` được AS trả về phải phản ánh đúng hạn dùng, grant, thu hồi và chính sách; RS tiếp tục kiểm tra **issuer, audience, scope và quyền trên tài nguyên**. Thiết kế cần xác định **mức nhất quán, điểm commit, ngân sách stale, cách xử lý event, TTL và fail closed**, rồi **đo thời gian thu hồi end-to-end** ở mọi RS — không đánh đồng “đã ghi revoke” với “đã chặn truy cập”.
