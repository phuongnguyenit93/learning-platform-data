# Thiết kế khóa idempotency và lưu kết quả thao tác khi cần

## 1. Vì sao một yêu cầu có thể được thực hiện nhiều lần?

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, một ứng dụng Java có thể thao tác với MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Khi kết nối bị ngắt, timeout hoặc service restart, caller có thể gửi lại cùng một yêu cầu dù datastore đã ghi thành công. Nếu thao tác tạo đơn hàng, trừ tồn kho, tăng bộ đếm hoặc tạo quan hệ bị chạy lần hai, hệ thống có thể tạo **tác dụng nghiệp vụ trùng lặp**.

Hãy xét thao tác `POST /orders`:

```text
T1  Client gửi tạo đơn, requestId = R42
T2  Java service kiểm tra yêu cầu và ghi Order O42
T3  Database commit thành công
T4  Kết nối HTTP đứt trước khi response tới client
T5  Client không biết kết quả, gửi lại cùng thao tác
T6  Server xử lý như yêu cầu mới => tạo Order O43 (SAI)
```

**Idempotency** ở mức nghiệp vụ nghĩa là: khi gửi lại *cùng một ý định* với cùng danh tính/idempotency key và cùng nội dung hợp lệ, hệ thống không áp dụng tác dụng nghiệp vụ thêm lần nữa. Nó thường trả lại **kết quả đã ghi nhận** của lần thực hiện trước, thay vì thực thi lại.

Một điểm quan trọng: sau timeout, **client không thể suy ra lệnh đã thất bại**. Có thể server chưa nhận lệnh, đã xử lý nhưng chưa commit, hoặc đã commit và chỉ mất response. Vì vậy “retry khi timeout” chỉ an toàn khi có chính sách thao tác và cơ chế chống lặp.

### 1.1. Bốn tình huống phải phân biệt

| Tình huống | Database đã xử lý? | Client biết gì? | Quyết định đúng |
|---|---|---|---|
| Request chưa đến server | Chưa | Lỗi mạng hoặc timeout | Có thể gửi lại cùng key |
| Request đến, đang xử lý | Chưa rõ | Chưa có kết quả cuối | Không cho hai worker cùng thực thi tác dụng |
| Mutation commit, response mất | Có | Timeout | Tra cứu và trả kết quả đã commit |
| Request được gửi lại với cùng key nhưng payload khác | Có thể đã có thao tác cũ | Không tương đương yêu cầu cũ | Từ chối vì **key reuse mismatch** |

Với nghiệp vụ như thanh toán, xuất vé hoặc cấp phát tài nguyên có hạn, việc kiểm tra duy nhất trạng thái cuối của một field chưa chắc đủ: hai tác dụng phụ có thể để lại giá trị giống nhau nhưng vẫn là hai giao dịch khác biệt.

## 2. Idempotent operation khác “exactly once”

**Idempotent về kết quả** là tính chất của một phép toán hoặc một hợp đồng nghiệp vụ. **Exactly-once end-to-end** đòi hỏi xác định mọi tác dụng quan sát được trên nhiều thành phần và kiểm soát lần thực thi của chúng; không được suy ra từ một retry option của Java driver, một transaction cục bộ hoặc hệ thống gửi message.

| Thao tác | Gửi lặp có an toàn mặc định không? | Lý do |
|---|---|---|
| `SET key "ACTIVE"` trong Redis | Thường có cùng giá trị cuối, nếu không có điều kiện/side effect khác | Ghi một giá trị cố định, nhưng vẫn có thể ghi đè phiên bản mới hơn |
| MongoDB `$set status = "PAID"` | Giá trị cuối có thể giống nhau | Không bảo vệ transition, revision hoặc event/phần thưởng gửi kèm |
| Redis `INCR counter` | **Không** | Mỗi lần gọi tăng thêm một đơn vị |
| MongoDB `$inc available: -1` | **Không** | Gửi lại có thể trừ hai lần |
| Cassandra counter update | **Không** theo yêu cầu chống tác dụng lặp | Retry có thể lặp delta trong một số tình huống |
| Neo4j `CREATE (n:Order {...})` | **Không** | Có thể tạo thêm node nếu thiếu uniqueness/idempotency |
| Neo4j `MERGE` với khóa nghiệp vụ duy nhất | Có thể chống tạo trùng thực thể trong phạm vi quy tắc thiết kế | Cần constraint và không đặt side effect ngoài transaction |
| HTTP `POST /orders` với key và receipt bền vững | Có thể idempotent theo **hợp đồng API đã cài đúng** | Cần kiểm soát key, fingerprint, đồng thời và dữ liệu đã commit |

Các mô hình chống trùng thường hướng tới **at-least-once delivery + idempotent processing**. Một request/message có thể đến nhiều lần, nhưng hệ thống nhận diện rằng đó vẫn là **một ý định nghiệp vụ**.

Không nhầm với **optimistic locking**: revision/CAS phát hiện có một cập nhật cạnh tranh, nhưng nếu một request A đã thành công rồi được retry với revision cũ, hệ thống có thể trả `CONFLICT` mà không biết đó là **chính A đã làm revision thay đổi**. Muốn trả kết quả của A, thường cần operation ID hoặc một trạng thái đủ để truy xuất tác vụ trước.

## 3. Thiết kế khóa idempotency

Thông thường client tạo một khóa ngẫu nhiên mới cho **mỗi thao tác logic** và giữ nguyên khóa ấy khi retry. Ví dụ:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: 8e1d0b55-43fd-4f57-a15e-95d229b9dc53

{"productId":"p-42","quantity":1}
```

Khóa ở ví dụ chỉ là dữ liệu minh họa. Có thể dùng UUID ngẫu nhiên hoặc định danh tương đương có đủ entropy, tránh key dễ va chạm hay thông tin nhạy cảm như mật khẩu. **Khóa không phải token xác thực**: có một key không cho phép vượt qua authorization.

### 3.1. Định nghĩa phạm vi duy nhất (scope)

Không nên lấy mỗi chuỗi header làm khóa toàn cục cho mọi thứ. Một hợp đồng thường gắn key với:

```text
tenant / principal
  + loại thao tác hoặc route logic
  + idempotency key từ client
```

Ví dụ logical scope `(tenant-7, CREATE_ORDER, 8e1d...)`. Cùng một key thuộc tenant khác hoặc operation khác **không được trỏ tới kết quả của tenant-7**. Cần dùng encoding có ranh giới rõ ràng (tuple/length-prefix/structured key); nếu ghép chuỗi với ký tự phân tách tự chọn, phải loại bỏ khả năng các thành phần chứa delimiter gây va chạm.

Các quy tắc cần xác định:

- **Ai sinh key?** Client nên giữ nguyên khi retry. Nếu backend tự tạo key mới cho mỗi lần nhận request thì khó nhận diện hai request là cùng ý định.
- **Giới hạn chiều dài và ký tự:** chặn key quá dài/ký tự điều khiển; áp dụng rate limit/quota để tránh tạo vô hạn bản ghi dedup.
- **Thời gian hiệu lực:** một key được nhớ bao lâu? Cần dài hơn cửa sổ retry/redelivery thực tế; với hành vi không thể lặp như thanh toán, có thể phải lưu dấu bền vững lâu hơn cache.
- **Phạm vi quyền:** từ authentication context của server, không tin tenant ID tùy ý do client đính kèm.
- **Khả năng truy xuất:** cùng key và cùng payload phải trả lại một trạng thái hoặc kết quả phù hợp, kể cả sau khi client không nhận response lần đầu.

### 3.2. Fingerprint nội dung yêu cầu

**Không được xem “cùng key” luôn là “cùng yêu cầu”.** Client có thể gửi lại key cũ nhưng đổi `quantity = 1` thành `quantity = 3`. Nếu server chỉ tra key rồi trả đơn cũ, request mới có thể bị bỏ qua mà không có cảnh báo.

Lưu một **request fingerprint** bên cạnh key, ví dụ hash của:

```text
method + logicalOperation + normalizedRouteParameters
+ canonicalRequestBody + relevantBusinessContext
```

Khi nhận request trùng key:

1. Nếu fingerprint **bằng** bản đã lưu: replay kết quả hoặc trả trạng thái đang xử lý.
2. Nếu fingerprint **khác**: từ chối bằng mã lỗi ổn định, thường phản hồi dạng `409 Conflict` tùy hợp đồng API.

Cần xác định **canonicalization**: chuẩn hóa JSON theo thứ tự field, kiểu số, giá trị mặc định và quy tắc phân biệt missing/null. Một body có field sắp theo thứ tự khác nhưng cùng ý nghĩa không nên bị xem là yêu cầu mới chỉ vì chuỗi byte khác. Ngược lại, bỏ qua field có ảnh hưởng nghiệp vụ sẽ cho hai yêu cầu khác nhau cùng fingerprint. Có thể hash raw bytes nếu hợp đồng khẳng định byte-level equality; phải nói rõ điều đó cho client.

Fingerprint SHA-256 không phải chữ ký xác thực và không nên dùng để thay authorization. Nếu payload có dữ liệu cá nhân hoặc miền giá trị nhỏ, việc lưu hash thô có thể tiết lộ thông tin qua thử đoán; cân nhắc HMAC với key nội bộ và không log nguyên payload. Bảo vệ cả bản ghi idempotency theo quy định lưu trữ dữ liệu.

### 3.3. Lưu những gì cùng một key?

Một bản ghi **idempotency receipt** phổ biến:

```json
{
  "tenantId": "tenant-7",
  "operation": "CREATE_ORDER",
  "idempotencyKey": "8e1d0b55-43fd-4f57-a15e-95d229b9dc53",
  "requestFingerprint": "sha256-of-canonical-request",
  "status": "COMPLETED",
  "resourceId": "order-942",
  "httpStatus": 201,
  "responseBody": {"orderId": "order-942", "status": "CREATED"},
  "completedAt": "2026-11-29T10:20:00Z",
  "expiresAt": "2026-12-06T10:20:00Z"
}
```

Đây là **mô hình logic**, không áp đặt một schema giống nhau lên mọi kho. Thông tin `httpStatus` và `responseBody` cho phép server replay phản hồi đã cam kết, tránh dựng lại câu trả lời từ một bản ghi có thể đã đổi hoặc bị xóa sau đó.

**Không lưu thông tin nhạy cảm quá mức** chỉ để hỗ trợ replay. Có thể lưu ID, mã kết quả và version thay vì toàn bộ JSON nếu response chứa PII/token hoặc cần đọc trạng thái mới nhất. Nhưng khi chỉ lưu ID rồi đọc lại, API phải xác định: replay trả **phản hồi gốc** hay **phản hồi tại thời điểm hiện tại**; hai cách có ngữ nghĩa khác nhau.

## 4. State machine của một yêu cầu

Một idempotency receipt có thể có trạng thái:

```mermaid
stateDiagram-v2
    [*] --> ABSENT
    ABSENT --> IN_PROGRESS: Chấp nhận key
    IN_PROGRESS --> COMPLETED: Mutation + receipt đã hoàn tất
    IN_PROGRESS --> REJECTED: Lỗi nghiệp vụ cuối
    IN_PROGRESS --> RECOVERABLE: Lease hết hạn / kết quả chưa rõ
    RECOVERABLE --> IN_PROGRESS: Worker được tiếp quản có kiểm soát
    RECOVERABLE --> COMPLETED: Đối chiếu thấy đã commit
    RECOVERABLE --> REJECTED: Đối chiếu xác nhận không thể thực hiện
```

**Không nhất thiết phải lưu `IN_PROGRESS` riêng** cho thao tác ngắn có thể ghi mutation và receipt **trong một transaction duy nhất**. Với thao tác dài hoặc dịch vụ ngoài, cần trạng thái tiến trình/lease và quy tắc phục hồi sau crash.

| Trạng thái | Ý nghĩa | Hành vi khi cùng key được gọi lại |
|---|---|---|
| Không có receipt | Chưa thấy tác vụ nào được ghi nhận | Thử tiếp nhận tác vụ bằng thao tác cạnh tranh an toàn |
| `IN_PROGRESS` | Có worker đang xử lý hoặc đang chờ kết quả | Không chạy song song một tác dụng nữa; trả pending hoặc hướng dẫn retry |
| `COMPLETED` | Kết quả cuối đã commit | Replay phản hồi hoặc truy xuất resource theo hợp đồng |
| `REJECTED` (terminal) | Thao tác đã bị từ chối cuối cùng theo quy tắc đã định | Có thể replay cùng lỗi, tùy chính sách |
| `RECOVERABLE`/unknown | Worker cũ mất hoặc ACK không rõ | Đối chiếu kết quả, chỉ tiếp quản theo lease/fencing/dedup |

### 4.1. Chọn lỗi nào cần lưu kết quả?

Không phải mọi lỗi đều có cùng ngữ nghĩa:

| Kết quả | Có nên lưu cho replay? | Lý do |
|---|---|---|
| Tạo đơn thành công, HTTP 201 | **Có** | Client retry cần cùng order ID, không tạo đơn thứ hai |
| Không đủ tồn kho và chính sách coi đó là kết luận cuối của thao tác | **Có thể** | Cùng key replay cùng kết quả; muốn đặt lại khi có hàng phải dùng key mới |
| Payload không hợp lệ trước khi tiếp nhận key | **Thường không** | Đây là lỗi kiểm tra đầu vào, chưa thực thi nghiệp vụ |
| Sai authentication/authorization | **Không dùng key để cache như một bằng chứng quyền** | Quyền phải được xác minh trên mỗi request và có thể thay đổi |
| Timeout sau khi gửi lệnh ghi | **Chưa kết luận** | Không lưu `FAILED` khi chưa biết lệnh có commit hay không |
| Lỗi hạ tầng tạm thời trước khi thao tác bắt đầu | Thường cho phép retry cùng key | Không nên đóng băng một lỗi 503 nếu hệ thống chưa thực thi |
| Gọi dịch vụ thanh toán ngoài đang chờ kết quả | Lưu trạng thái và ID giao dịch | Tránh gọi lại như một thanh toán mới khi response bị mất |

Một số API lựa chọn lưu cả kết quả lỗi server theo hợp đồng riêng; nhưng **không có quy tắc toàn cục rằng mọi HTTP 500 phải được replay**. Quyết định phụ thuộc việc đã commit tác dụng hay chưa và cách khôi phục kết quả.

### 4.2. Atomic boundary và điểm crash

Xét quy trình sai:

```text
1. Ghi "IN_PROGRESS" vào Redis.
2. Tạo Order trên MongoDB.
3. Ghi "COMPLETED" vào Redis.
```

Nếu crash giữa bước 2 và 3, MongoDB đã có Order nhưng Redis vẫn cho rằng chưa xong. Nếu TTL hết và worker mới tạo Order khác, khóa idempotency không còn ngăn được duplicate.

**Nguyên tắc quan trọng:** khi có thể, ghi **business mutation và final receipt trong cùng một phạm vi nguyên tử của kho có thẩm quyền**. Nếu chúng nằm ở hai kho không có transaction chung, phải xây **workflow phục hồi** với ID cố định, truy vấn đối chiếu, state machine, outbox hoặc compensation; không chỉ ghép ba lệnh rồi kỳ vọng luôn hoàn thành cả ba.

## 5. Luồng xử lý API idempotent từ đầu đến cuối

```mermaid
flowchart TD
    A[POST với Idempotency-Key] --> B[Xác thực + phân quyền + validate]
    B --> C[Chuẩn hóa yêu cầu và tạo fingerprint]
    C --> D[Tra/ghi nhận key bằng ràng buộc atomic]
    D --> E{Đã tồn tại?}
    E -->|Có, fingerprint khác| F[409 KEY_REUSE_MISMATCH]
    E -->|Có, đã COMPLETED| G[Replay kết quả đã lưu]
    E -->|Có, đang chạy| H[Pending / Retry-After]
    E -->|Không| I[Thực hiện mutation có điều kiện]
    I --> J[Commit mutation + receipt hoặc chuyển workflow]
    J --> K{Kết quả commit rõ?}
    K -->|Có| G
    K -->|Không| L[Đối chiếu bằng operation ID]
    L --> D
```

Sơ đồ là **hợp đồng logic**, không có nghĩa tất cả các bước diễn ra thành những query độc lập. Cách triển khai tốt có thể dùng một transaction để xác lập uniqueness, thực hiện thay đổi và ghi receipt; nhánh lỗi trùng key nằm trong xử lý ngoại lệ.

Một API cần quy định rõ:

- Header key có bắt buộc cho operation tạo tác dụng không thể lặp không?
- Nếu cùng key gửi đồng thời hai lần, server trả pending, chờ kết quả hay một response lỗi có thể retry?
- Mismatch được trả với mã nào, và có che thông tin payload đã ghi trước hay không?
- Kết quả được giữ trong bao lâu, sau khi hết hạn thì có coi key là mới không?
- Kết quả trả lại sau retry có giữ nguyên status/body hay đọc trạng thái mới của resource?
- Những thao tác bên ngoài database (thanh toán, gửi email, publish event) được chống lặp ra sao?

**Khuyến nghị:** phân biệt rõ “cùng ID nghiệp vụ”, “cùng request key” và “cùng payload”. Hai lần mua cùng sản phẩm với cùng quantity vẫn có thể là **hai đơn hợp lệ** nếu người dùng chủ ý nhấn mua hai lần và dùng hai key khác nhau. Không deduplicate chỉ dựa vào hash nội dung yêu cầu rồi vô tình cấm một giao dịch hợp lệ.

## 6. Java: hợp đồng đầu vào, fingerprint và loại kết quả

Nên đặt idempotency tại **ranh giới use case/command handler**, không cài rải rác trong controller hoặc repository để mỗi nơi hiểu key một kiểu.

### 6.1. Mô hình dữ liệu trung lập

```java
import java.util.Objects;

record CommandIdentity(
    String tenantId,
    String operation,
    String idempotencyKey,
    String fingerprint
) {
    CommandIdentity {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(operation);
        Objects.requireNonNull(idempotencyKey);
        Objects.requireNonNull(fingerprint);
    }
}

enum ReceiptState {
    IN_PROGRESS, COMPLETED, REJECTED, RECOVERABLE
}

record StoredReply(
    int httpStatus,
    String responseJson,
    String resourceId
) {}

sealed interface CommandResult
    permits Applied, Replayed, Pending, KeyMismatch, Unknown {}

record Applied(StoredReply reply) implements CommandResult {}
record Replayed(StoredReply reply) implements CommandResult {}
record Pending(String operationId) implements CommandResult {}
record KeyMismatch() implements CommandResult {}
record Unknown(String operationId) implements CommandResult {}
```

Ví dụ sử dụng cú pháp `record` và `sealed` từ Java 17+. Đây là interface ở tầng ứng dụng, **không** mô tả rằng mỗi Redis/MongoDB/Cassandra/Neo4j driver trả cùng một đối tượng lỗi hoặc có cùng cơ chế transaction.

Phân biệt `Applied` và `Replayed` giúp quan sát, nhưng client có thể nhận cùng HTTP body/status của lần đầu theo hợp đồng. `Pending`/`Unknown` không được tự chuyển thành “thất bại cuối cùng” khi chưa có bằng chứng.

### 6.2. Tạo fingerprint có quy tắc rõ ràng

Ví dụ Java 17 sau giả định tầng API đã tạo một **canonical JSON** bằng bộ chuẩn hóa được kiểm thử riêng (định dạng, defaults, thứ tự key, số, missing/null):

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

final class RequestFingerprints {
    static String sha256(
            String tenantId, String logicalOperation,
            String canonicalJson) {
        try {
            String input = tenantId.length() + ":" + tenantId
                + logicalOperation.length() + ":" + logicalOperation
                + canonicalJson.length() + ":" + canonicalJson;
            byte[] digest = MessageDigest
                .getInstance("SHA-256")
                .digest(input.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }
}
```

Ví dụ dùng length-prefix của chuỗi Java để phân tách các phần và tránh nhập nhằng do dấu phân cách. Trong production cần định nghĩa encoding thống nhất (thường dựa trên UTF-8 byte length hoặc một định dạng nhị phân chuẩn) nếu nhiều ngôn ngữ cùng tạo fingerprint. Có thể dùng HMAC nếu fingerprint có nguy cơ bị dùng để thử đoán payload; secret HMAC phải được quản lý an toàn.

**Không gọi `toString()` trên một Java Map tùy ý rồi hash**: thứ tự của Map, cách in giá trị và cấu trúc object không nhất thiết ổn định qua phiên bản. Khi nâng cấp schema request, cần version của quy tắc canonicalization và chính sách tương thích cho receipt cũ.

### 6.3. Chọn HTTP response nhất quán

| Tình huống | Gợi ý phản hồi | Ghi chú |
|---|---|---|
| Thực thi lần đầu thành công | 201 Created, `Location` và body có order ID | Lưu status/body cần replay hoặc dữ liệu đủ tái dựng |
| Cùng key, cùng fingerprint, đã xong | Trả lại response gốc (ví dụ 201) hoặc hợp đồng replay được công bố | Không tạo resource thứ hai |
| Cùng key, payload khác | 409 Conflict hoặc mã tương đương đã tài liệu hóa | Không tiết lộ payload cũ, đặc biệt khi principal khác |
| Cùng key đang xử lý | 202 Accepted + operation URL/Retry-After, hoặc 409 in-progress theo thiết kế | Không khởi chạy một worker thứ hai |
| Thiếu/không hợp lệ key bắt buộc | 400 Bad Request theo quy ước API | Validate trước thao tác có tác dụng |
| Phân quyền không hợp lệ | 401/403 | Không dùng receipt để vượt qua kiểm tra quyền hiện tại |
| Kết quả commit chưa rõ | 202/503 hoặc response domain-specific nêu cách truy vấn trạng thái | Không nói “chưa tạo đơn” khi chưa biết chắc |

Một API có thể dùng header riêng như `Idempotency-Replayed: true` để hỗ trợ debug nếu không tiết lộ thông tin nhạy cảm. Trả lại một `201` đã lưu khi replay là lựa chọn hợp lệ nếu tài liệu API nói rõ; không bắt buộc biến nó thành `200` chỉ vì request gửi lại.

## 7. MongoDB: receipt và business mutation trong cùng transaction

MongoDB hỗ trợ **unique index**, cập nhật có điều kiện và multi-document transaction trên topology tương thích. Nếu một thao tác tạo Order cần cùng lúc ghi receipt riêng, **transaction trong cùng MongoDB deployment** thường là cơ chế phù hợp để tránh tình trạng “có Order nhưng không có receipt”.

### 7.1. Đặt unique index theo scope

```javascript
db.idempotency_receipts.createIndex(
  { tenantId: 1, operation: 1, key: 1 },
  { unique: true }
);

// Chỉ cân nhắc TTL khi chính sách cho phép quên idempotency key.
db.idempotency_receipts.createIndex(
  { expiresAt: 1 },
  { expireAfterSeconds: 0 }
);

db.orders.createIndex(
  { tenantId: 1, orderId: 1 },
  { unique: true }
);
```

Không chỉ làm `findOne(receipt)` rồi `insertOne` và coi là chống race: **hai request có thể cùng thấy chưa có receipt**. Unique index là cơ chế bảo đảm chỉ một bản ghi cùng scope có thể tồn tại, còn transaction ràng buộc receipt với thay đổi nghiệp vụ.

Nếu TTL xóa receipt, cùng key sau đó có thể bị coi là yêu cầu mới. Với thao tác không thể tạo lại trong suốt vòng đời resource, cân nhắc **lưu dấu idempotency lâu dài trong dữ liệu nghiệp vụ** hoặc một chỉ mục unique không tự hết hạn; TTL cho receipt ngắn hơn cần phù hợp hợp đồng sản phẩm.

### 7.2. Một transaction mẫu với MongoDB Sync Driver

Ví dụ Java dưới đây minh họa **đường ghi cho request lần đầu**. Nó giả định các biến đã được validate: `tenantId`, `key`, `fingerprint`, `orderId` và `responseJson`.

```java
import com.mongodb.ReadConcern;
import com.mongodb.TransactionOptions;
import com.mongodb.WriteConcern;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import java.util.Date;

final class MongoOrderUnit {
    static void createOnce(
        MongoClient client,
        MongoCollection<Document> orders,
        MongoCollection<Document> receipts,
        String tenantId, String key, String fingerprint,
        String orderId, String responseJson, Date expiresAt
    ) {
        // Tạo orderId và responseJson bên ngoài transaction callback,
        // để callback được retry vẫn dùng cùng một kết quả logic.
        var options = TransactionOptions.builder()
            .readConcern(ReadConcern.SNAPSHOT)
            .writeConcern(WriteConcern.MAJORITY)
            .build();

        try (ClientSession session = client.startSession()) {
            session.withTransaction(() -> {
                receipts.insertOne(session, new Document()
                    .append("tenantId", tenantId)
                    .append("operation", "CREATE_ORDER")
                    .append("key", key)
                    .append("fingerprint", fingerprint)
                    .append("state", "COMPLETED")
                    .append("resourceId", orderId)
                    .append("httpStatus", 201)
                    .append("responseJson", responseJson)
                    .append("createdAt", new Date())
                    .append("expiresAt", expiresAt));

                orders.insertOne(session, new Document()
                    .append("tenantId", tenantId)
                    .append("orderId", orderId)
                    .append("status", "CREATED")
                    .append("requestKey", key));
                return null;
            }, options);
        }
    }
}
```

Transaction chỉ commit khi cả hai insert được chấp nhận. Nếu cùng scope bị dùng lần hai, unique index trên receipt khiến bên thua gặp **duplicate-key/conflict**, không tạo thêm Order từ transaction đó. Lớp gọi cần:

1. Bắt và phân loại **đúng mã lỗi duplicate-key**, thay vì coi mọi exception là key trùng.
2. Đọc receipt hiện có từ nguồn có thẩm quyền.
3. So sánh fingerprint và quyền của request hiện tại.
4. Nếu trùng và `COMPLETED`, trả lại `httpStatus`/`responseJson` đã lưu; nếu khác, trả `KEY_REUSE_MISMATCH`.
5. Nếu không nhìn thấy receipt và trạng thái commit chưa rõ, dùng operation ID để đối chiếu/retry **an toàn**, không chuyển sang key mới.

Mẫu code cố tình **không gọi payment gateway, gửi email hay publish message** trong callback, vì managed transaction có thể retry callback khi gặp một số lỗi transient. Tạo ID nghiệp vụ và kết quả dự kiến trước callback tránh sinh ID mới cho từng lần retry nội bộ. Sau khi commit rõ, side effect ngoài kho nên đi qua outbox/consumer idempotent nếu cần bảo đảm.

### 7.3. Trường hợp MongoDB không cần receipt riêng

Nếu chính resource có ID duy nhất do client cung cấp, ví dụ `orderId` của một workflow, và chỉ cần insert một document, có thể dùng **unique key của resource** làm điểm chống trùng. Khi insert lần hai bị duplicate key, đọc resource hiện có rồi so sánh owner và fingerprint. Tuy nhiên:

- Không dùng cùng một `orderId` của người khác làm bằng chứng đã xử lý yêu cầu hiện tại.
- Nếu một Order có nhiều tác dụng tiếp theo, cần chính sách idempotency cho từng loại operation.
- Nếu response chứa dữ liệu tại thời điểm tạo mà sau này thay đổi, phải xác định cách replay phản hồi gốc.
- Nếu thao tác tạo là nhiều document, unique key đơn lẻ chưa chắc đủ cho toàn bộ quy trình.

Với `findOneAndUpdate` có điều kiện, có thể bảo vệ một document khỏi cập nhật lặp dựa trên `lastOperationId`/revision. Nhưng **một trường “lastOperationId” duy nhất chỉ nhớ operation gần nhất**; request cũ được replay sau nhiều cập nhật có thể không còn nhận diện được. Chọn retention và cấu trúc idempotency theo cửa sổ retry thực tế.

## 8. Redis: kiểm tra key, cập nhật và ghi receipt trong một script

Redis phù hợp cho thao tác trên key/hash/counter khi có thể diễn đạt **tất cả dữ liệu cần thay đổi trong cùng một phạm vi lệnh/script**. Với một lệnh `INCR` hay `DECR`, việc gửi lại request có thể làm thay đổi giá trị thêm lần nữa, nên cần lưu operation ID nếu không chấp nhận tác dụng lặp.

Ví dụ Redis là **nguồn có thẩm quyền của một quota tạm thời**, không phải cache của một nguồn khác. Mỗi request giảm một đơn vị quota và trả kết quả đã quyết định. Ta dùng:

- `KEYS[1]`: Hash receipt cho một key đã scope và validate.
- `KEYS[2]`: String lưu số quota còn lại.
- `ARGV[1]`: fingerprint, `ARGV[2]`: thời gian giữ receipt (mili giây).

### 8.1. Lua script có chống lặp

```lua
-- KEYS[1] = idem:{tenant-7:quota}:<request-key>
-- KEYS[2] = quota:{tenant-7:quota}
-- ARGV[1] = request fingerprint
-- ARGV[2] = receipt TTL milliseconds, already validated > 0

local existing = redis.call('HGET', KEYS[1], 'fingerprint')
if existing then
  if existing ~= ARGV[1] then
    return {'KEY_REUSE_MISMATCH'}
  end
  return {
    'REPLAY',
    redis.call('HGET', KEYS[1], 'httpStatus'),
    redis.call('HGET', KEYS[1], 'body')
  }
end

local raw = redis.call('GET', KEYS[2])
if not raw or not tonumber(raw) then
  return {'MISSING_OR_INVALID_QUOTA'}
end

local status = '200'
local body = '{"reserved":true}'
local remaining = tonumber(raw)

if remaining < 1 then
  status = '409'
  body = '{"reserved":false,"reason":"NO_CAPACITY"}'
else
  redis.call('DECR', KEYS[2])
end

redis.call('HSET', KEYS[1],
    'fingerprint', ARGV[1],
    'httpStatus', status,
    'body', body)
redis.call('PEXPIRE', KEYS[1], tonumber(ARGV[2]))
return {'APPLIED', status, body}
```

Với Redis Cluster, **mọi key trong script cần đáp ứng cùng hash slot** theo ràng buộc cluster; cú pháp hash tag trong ví dụ là một cách đặt cùng slot. Trong dữ liệu thật, scope và tên key phải được encode từ tenant/resource và tránh va chạm ký tự do input người dùng cung cấp.

Một script Redis chạy nguyên tử đối với **tính xen kẽ với các lệnh khác trên server**, nhưng **không có rollback chung kiểu transaction SQL** nếu script phát sinh runtime error sau khi đã ghi một số thay đổi. Ví dụ trên kiểm tra dữ liệu trước khi giảm quota để giảm bớt khả năng lỗi, nhưng production cần validate kiểu key, TTL, giới hạn số và đường lỗi, không dựa vào giả định mọi lệnh trong script chắc chắn thành công.

Nếu request lần đầu thấy hết quota, ví dụ **chọn lưu 409 như kết quả cuối cho key đó**. Sau khi quota được bổ sung, dùng **key mới** cho một lần thử nghiệp vụ mới. Nếu sản phẩm muốn 409 có thể thử lại cùng key khi điều kiện thay đổi, phải công bố và cài một chính sách state khác; không được ngầm vừa cache 409 vừa kỳ vọng key cũ tự được thử lại.

### 8.2. Vì sao `SET NX` rồi xử lý riêng chưa đủ?

Một cách dễ mắc:

```text
SET idem:R42 IN_PROGRESS NX EX 60
DECR quota:tenant-7
SET idem:R42 COMPLETED
```

Nếu worker crash sau `DECR`, key `IN_PROGRESS` có thể hết hạn rồi một worker khác thực hiện `DECR` lần nữa. `SET NX` chỉ ngăn hai worker **đồng thời trong một khoảng lease**, không tạo ra transaction với mutation khác.

Với Redis là nguồn chứa chính dữ liệu cần thay đổi, gói kiểm tra–mutation–receipt trong script/function có thể giải quyết một nhóm bài toán. Nếu business mutation ở **MongoDB hoặc Neo4j**, script Redis không thể commit thay cho database kia: phải dùng cơ chế nguồn có thẩm quyền và quy trình đối chiếu.

### 8.3. TTL, memory eviction và persistence

Redis receipt có thể mất do TTL, eviction, failover hoặc policy persistence. Nếu receipt mất trong khi quota/order vẫn tồn tại, retry cũ có thể được coi như mới. Cần cân nhắc:

- Có cho Redis xóa key idempotency bằng **eviction** không? Nếu không, cấu hình memory policy và cách lưu phù hợp.
- Nếu AOF/RDB chưa đồng bộ, receipt và mutation có thể sống sót sau crash ở mức nào? Replication lag có thể làm mất kết quả khi failover không?
- **Một script atomic không tự bảo đảm durability qua mọi failure**.
- Lưu `responseBody` trong hash có chứa PII hay token không? Có cần chỉ giữ mã kết quả/resource ID?
- Khi key hết hạn, có business identity duy nhất khác để ngăn lặp lâu dài không?

Spring Data Redis cho phép gọi Lua script thông qua `RedisTemplate.execute(...)` hoặc dùng Redis client hỗ trợ scripts/functions. Nên giữ mã trạng thái/phần dữ liệu trả về ở các kiểu xác định, kiểm tra behavior khi Redis timeout, và không đặt cùng một receipt vào Redis nếu nó là **bằng chứng duy nhất** cho một thay đổi đã commit ở datastore khác.

## 9. Cassandra: conditional insert của receipt và giới hạn cross-partition

Cassandra phân tán dữ liệu theo partition và có **lightweight transaction (LWT)**, ví dụ `IF NOT EXISTS`, để giải quyết cạnh tranh khi cần chấp nhận một thao tác duy nhất.

### 9.1. Chỉ nhận một bản ghi command theo scope

Giả sử **bản ghi command được chấp nhận chính là dữ liệu nghiệp vụ cần lưu** (append một command/event có định danh), thiết kế:

```sql
CREATE TABLE accepted_commands (
    tenant_id text,
    operation_id text,
    request_fingerprint text,
    command_type text,
    result_code text,
    result_json text,
    created_at timestamp,
    PRIMARY KEY ((tenant_id, operation_id))
);

INSERT INTO accepted_commands (
    tenant_id, operation_id, request_fingerprint,
    command_type, result_code, result_json, created_at
)
VALUES (
    'tenant-7', 'R42', 'fingerprint-1',
    'ACCEPT_EVENT', 'ACCEPTED', '{"eventId":"R42"}',
    toTimestamp(now())
)
IF NOT EXISTS;
```

Với schema này, cặp `(tenant_id, operation_id)` xác định một partition và một command. **LWT** đảm bảo theo ngữ nghĩa của Cassandra rằng hai conditional insert cạnh tranh cho cùng khóa không cùng được báo `[applied] = true`.

Ứng dụng phải đọc `[applied]`, rồi khi bằng false:

1. Đọc bản ghi đã tồn tại.
2. So sánh `request_fingerprint` với request hiện tại.
3. Nếu giống nhau, trả lại `result_code`/`result_json` theo hợp đồng.
4. Nếu khác, báo key reuse mismatch.

Khi chỉ cần nhận một event duy nhất, cách này có thể tránh bảng receipt tách rời vì **chính hàng command là tác dụng nghiệp vụ**. Nếu một worker đọc `accepted_commands` rồi tiến hành tác dụng phụ ở hệ khác, phải bổ sung cơ chế idempotency cho worker đó; LWT của command không ngăn tự động việc gửi lặp ra ngoài.

### 9.2. Java Driver: kiểm tra `[applied]`

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Instant;

final class CassandraCommandReceipt {
    static boolean acceptOnce(
            CqlSession session,
            String tenantId, String operationId, String fingerprint,
            String resultJson) {

        PreparedStatement statement = session.prepare(
            "INSERT INTO accepted_commands " +
            "(tenant_id, operation_id, request_fingerprint, " +
            "command_type, result_code, result_json, created_at) " +
            "VALUES (?, ?, ?, ?, ?, ?, ?) IF NOT EXISTS");

        ResultSet result = session.execute(statement.bind(
            tenantId, operationId, fingerprint,
            "ACCEPT_EVENT", "ACCEPTED", resultJson, Instant.now()));

        Row first = result.one();
        if (first == null) {
            throw new IllegalStateException("Missing LWT result");
        }
        return first.getBoolean("[applied]");
    }
}
```

Khi `false`, caller không nên tự suy ra fingerprint giống nhau; phải kiểm tra hàng đang có. Khi timeout hoặc kết quả LWT không chắc chắn, **không tự kết luận chưa insert**. Đọc lại bản ghi theo khóa/consistency policy thích hợp rồi đối chiếu, hoặc dùng cơ chế khôi phục có operation ID.

LWT có chi phí phối hợp, có thể tăng latency khi contention lớn; không dùng cho mọi write nếu thao tác không cần CAS. Phạm vi điều kiện và serial consistency cần được cấu hình/kiểm thử theo topology và phiên bản Cassandra.

### 9.3. Receipt và thay đổi trên bảng/partition khác

Một lỗi thiết kế phổ biến:

```text
LWT: INSERT receipt R42 IF NOT EXISTS  -> APPLIED
UPDATE inventory_by_product SET quantity = quantity - 1
```

Ở đây có **hai thao tác**, và bảng inventory có thể ở partition khác. Crash sau LWT nhưng trước thay đổi inventory khiến receipt nói đã tiếp nhận trong khi tồn kho chưa được trừ. Đảo thứ tự hai lệnh chỉ chuyển cửa sổ lỗi sang hướng ngược lại.

**Cassandra LWT không phải transaction ACID tổng quát để gộp tùy ý các write xuyên nhiều partition/bảng/datastore.** Nếu cần giữ bất biến:

- Thiết kế dữ liệu để **mutation và trạng thái lặp thuộc cùng một đơn vị được cập nhật có điều kiện**, khi semantics của Cassandra thực sự đáp ứng.
- Hoặc lưu một **command/event có định danh** và worker xử lý nó theo một protocol có retry + idempotency tại nguồn có thẩm quyền của hiệu ứng.
- Hoặc chọn datastore có transaction phù hợp để sở hữu invariant, dùng Cassandra làm lịch sử/read model.

Đặc biệt, việc lập một bảng `request_receipts` riêng với key khác không làm hai write trở nên nguyên tử chỉ vì đều dùng `LOCAL_QUORUM`. Consistency level điều khiển replica acknowledgement, không thay thế ranh giới atomic nghiệp vụ.

### 9.4. TTL của receipt không phải TTL của nghiệp vụ

Khi ghi TTL trên receipt hoặc command:

- Receipt có thể hết hạn trong khi tác dụng nghiệp vụ vẫn tồn tại.
- Xóa dữ liệu trong Cassandra thường liên quan tombstone, compaction và repair; tính chi phí khi tạo rất nhiều receipt ngắn hạn.
- Nếu thao tác không được phép thực thi lần nữa trong cả đời resource, nên có một định danh bền vững hoặc constraint ở nơi sở hữu kết quả, không dựa duy nhất vào receipt có TTL.
- Nếu có nhiều datacenter, phải kiểm tra mức nhất quán mong muốn cho việc đọc receipt sau failover hoặc khi mạng bị chia cắt.

Ví dụ `accepted_commands` không gán TTL cố định vì command có thể là bản ghi nghiệp vụ cần giữ lâu dài. Nếu chỉ lưu metadata chống trùng tạm thời, cần một bảng/chính sách retention riêng và kế hoạch cleanup.

## 10. Neo4j: receipt và thay đổi graph trong cùng transaction

Neo4j cung cấp transaction trên graph và uniqueness constraint cho dữ liệu được hỗ trợ. Nếu một use case vừa tạo Order node vừa lưu receipt của thao tác, có thể thực hiện chúng **trong cùng một transaction Neo4j**.

### 10.1. Khóa scope có uniqueness constraint

```cypher
CREATE CONSTRAINT receipt_scope_unique IF NOT EXISTS
FOR (r:RequestReceipt)
REQUIRE r.scopeKey IS UNIQUE;

CREATE CONSTRAINT order_id_unique IF NOT EXISTS
FOR (o:Order)
REQUIRE o.id IS UNIQUE;
```

`scopeKey` phải được tính từ tenant, tên operation và key bằng cách mã hóa không nhập nhằng. Không đưa payload chứa thông tin nhạy cảm vào property scopeKey. Với schema phục vụ nhiều tenant, cần đảm bảo giá trị ID và quyền truy cập không tạo va chạm ngoài ý muốn.

Một transaction Cypher tạo receipt, order và mối liên kết:

```cypher
CREATE (r:RequestReceipt {
    scopeKey: $scopeKey,
    fingerprint: $fingerprint,
    state: 'COMPLETED',
    httpStatus: 201,
    responseBody: $responseBody,
    createdAt: datetime()
})
CREATE (o:Order {
    id: $orderId,
    tenantId: $tenantId,
    status: 'CREATED'
})
CREATE (r)-[:RESULTED_IN]->(o)
RETURN r.httpStatus AS status, r.responseBody AS body;
```

Khi hai transaction cùng tạo receipt có cùng `scopeKey`, uniqueness constraint chỉ cho phép một bản ghi hợp lệ commit. Transaction bên thua phải bắt lỗi constraint/transaction conflict ở **ngoài transaction callback**, đọc receipt đã tồn tại và kiểm tra fingerprint. Không phát hành thêm một order bằng key mới chỉ để “thoát lỗi”.

### 10.2. Neo4j Java Driver: retry callback an toàn

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import java.util.Map;

final class GraphOrderUnit {
    static String createOnce(
            Driver driver, String scopeKey, String fingerprint,
            String tenantId, String orderId, String responseBody) {

        try (Session session = driver.session()) {
            return session.executeWrite(tx -> tx.run(
                "CREATE (r:RequestReceipt {" +
                " scopeKey:$scopeKey, fingerprint:$fingerprint," +
                " state:'COMPLETED', httpStatus:201," +
                " responseBody:$body }) " +
                "CREATE (o:Order {" +
                " id:$orderId, tenantId:$tenantId, status:'CREATED' }) " +
                "CREATE (r)-[:RESULTED_IN]->(o) " +
                "RETURN r.responseBody AS body",
                Map.of(
                    "scopeKey", scopeKey,
                    "fingerprint", fingerprint,
                    "tenantId", tenantId,
                    "orderId", orderId,
                    "body", responseBody)
            ).single().get("body").asString());
        }
    }
}
```

Ví dụ chỉ thể hiện đường ghi trong transaction; xử lý duplicate, stale read, auth và unknown commit phải được thực hiện ở tầng gọi. **Managed transaction callback có thể được driver retry** với một số transient errors. Vì vậy:

- Tạo `orderId` và response dự kiến **bên ngoài callback**.
- Không gửi email, gọi payment provider hoặc publish message trực tiếp trong callback.
- Dùng uniqueness constraint và kiểm tra receipt sau những lỗi chưa xác định.
- Nếu có quan hệ khác được tạo ở bước sau, định nghĩa idempotency cho thao tác quan hệ đó; transaction tạo một Order không tự bảo vệ side effect ở hệ ngoài.

Không suy luận mọi lệnh `MERGE` đều an toàn chống trùng trong mọi pattern graph. Cần constraint phù hợp, mô hình hóa định danh quan hệ và kiểm thử cạnh tranh. Neo4j transaction bảo vệ graph trong phạm vi của nó; không có transaction tự động bao trùm Redis, Cassandra hay MongoDB.

## 11. Khi không thể commit cùng receipt: workflow dài và side effect ngoài kho

Một use case có thể phải:

1. Tạo Order ở MongoDB.
2. Gọi payment provider.
3. Cập nhật Redis cache.
4. Lưu sự kiện ở Cassandra.
5. Cập nhật quan hệ mua hàng ở Neo4j.

Không thể dùng annotation `@Transactional` của một Spring transaction manager để kết luận **năm bước trên có cùng ranh giới nguyên tử**. Nếu mất điện sau bước 2, MongoDB có Order và payment provider đã trừ tiền, nhưng response HTTP và các projection có thể chưa được cập nhật.

### 11.1. Chọn nơi sở hữu thao tác và lưu workflow state

Một thiết kế thường dùng: **Order aggregate ở MongoDB là nguồn có thẩm quyền**, receipt/idempotency và trạng thái workflow được lưu ở đó. Khi tạo Order:

- Transaction lưu Order, receipt và outbox event trong cùng datastore.
- Publisher gửi outbox event sang queue/broker; có thể gửi **nhiều lần**.
- Consumer cập nhật Redis/Cassandra/Neo4j và deduplicate bằng event ID hoặc version.
- Nếu có bước thanh toán, workflow ghi payment attempt ID ổn định và sử dụng cơ chế idempotency của payment provider (khi hỗ trợ).
- Service trả trạng thái pending hoặc hoàn tất theo hợp đồng; không tạo Order mới khi client retry.

```mermaid
flowchart LR
    A[Client + Idempotency-Key] --> B[Java order service]
    B --> C[(MongoDB: Order + Receipt + Outbox)]
    C --> D[Outbox publisher]
    D --> E[Event broker]
    E --> F[Redis cache consumer]
    E --> G[Cassandra audit consumer]
    E --> H[Neo4j graph consumer]
    B --> I[Payment workflow]
    I --> J[Provider với payment attempt ID ổn định]
```

**Outbox giúp tránh mất dấu ý định phát sự kiện khi local transaction commit**, nhưng không đảm bảo consumer đúng một lần. Consumer vẫn phải có idempotency key/last-applied revision ở datastore đích. Receipt của HTTP request không tự thay thế event ID của consumer vì chúng ở những phạm vi khác nhau.

### 11.2. Payment provider trả timeout

Không viết:

```java
// SAI: request thanh toán có thể đã thành công ở provider.
try {
    paymentProvider.charge(orderId, amount);
} catch (TimeoutException timeout) {
    paymentProvider.charge(orderId, amount); // Có thể thu tiền hai lần.
}
```

Thay vào đó, dùng payment attempt ID cố định cho một ý định thanh toán, truyền làm idempotency key của provider nếu API của họ hỗ trợ. Khi kết quả chưa rõ, tra cứu theo attempt ID và phối hợp trạng thái nội bộ. Nếu provider không hỗ trợ idempotency/reconciliation, hệ thống cần một quy trình an toàn riêng, không thể tuyên bố chống lặp chỉ nhờ khóa trong MongoDB.

Một operation ID cấp API và một payment attempt ID không nhất thiết trùng nhau: một đơn có thể có nhiều lần thanh toán hợp lệ sau khi lần trước bị từ chối. Phải xác định quan hệ 1–N và không tái sử dụng key cho một **ý định nghiệp vụ khác**.

### 11.3. Worker lease và fencing

Với tác vụ dài, receipt có thể mang:

```json
{
  "operationId": "R42",
  "state": "IN_PROGRESS",
  "owner": "worker-3",
  "leaseExpiresAt": "2026-11-29T10:21:00Z",
  "leaseEpoch": 18
}
```

Khi worker crash, một worker khác có thể tiếp quản sau khi lease hết hạn. Nhưng worker cũ có thể chỉ bị pause rồi hoạt động trở lại. Nếu cả hai cùng gửi tác dụng ra ngoài, lease **không đủ** để ngăn duplicate.

Cần một trong các chiến lược:

- **Fencing:** tăng `leaseEpoch` mỗi lần tiếp quản, buộc datastore/nguồn tác dụng đích từ chối thao tác với epoch thấp hơn.
- **Operation ID được nguồn đích deduplicate:** kể cả hai worker gọi lại cùng operation, nguồn chỉ chấp nhận một.
- **Một transaction có điều kiện** ở nơi nắm bất biến, để chỉ một transition có thể thắng.
- **Đối chiếu trước tiếp quản:** truy xuất trạng thái đã commit từ nguồn có thẩm quyền trước khi tạo mutation mới.

Một field `leaseExpiresAt` không tự cung cấp fencing. Ngoài ra, lease theo đồng hồ của nhiều máy cần cân nhắc clock skew; nếu có thể, sử dụng thời gian và điều kiện cập nhật do một nguồn lưu trữ có thẩm quyền quyết định. Với nhiều backend, không giả định chúng hỗ trợ lease/CAS có cùng semantics.

### 11.4. Kết quả được tạo khi nào?

Một workflow có thể chọn hai hợp đồng:

| Hợp đồng | Lúc lưu và trả kết quả | Hành vi retry |
|---|---|---|
| **Synchronous result** | Mutation đã commit, có final receipt | Trả lại phản hồi đã lưu |
| **Accepted asynchronous operation** | Đã nhận command bền vững, workflow chạy nền | Trả `202` với operation ID/URL để theo dõi |

Nếu chọn asynchronous, **202 chỉ nói yêu cầu đã được tiếp nhận**, không phải thanh toán/tạo resource cuối cùng đã thành công. API status phải phân biệt `PENDING`, `SUCCEEDED`, `REJECTED`, `UNKNOWN` và trạng thái cần can thiệp. Cùng idempotency key phải trỏ về **cùng một operation** trong suốt vòng đời đã cam kết.

## 12. Thời hạn lưu receipt, dung lượng và bảo mật

Một bảng receipt không thể phát triển vô hạn trong mọi hệ thống, nhưng xóa quá sớm lại khiến replay tạo tác dụng mới. Cần cân bằng:

| Vấn đề | Quy tắc cần quyết định |
|---|---|
| Cửa sổ retry của client | Receipt sống lâu hơn thời gian client có thể gửi lại một operation |
| Redelivery của queue/outbox | Consumer dedup record sống đủ lâu hoặc lưu version bền vững |
| Kết quả nghiệp vụ không được lặp suốt vòng đời | Natural unique key/operation record lâu dài, không phụ thuộc TTL cache |
| Lượng request rất lớn | Quota theo tenant, key validation, cleanup, index và lưu tối thiểu |
| Chứa dữ liệu cá nhân hoặc token | Giới hạn trường, mã hóa khi cần, retention và quyền truy cập |
| Backup/restore/failover | Receipt và mutation phải có kế hoạch phục hồi tương thích |
| Thay đổi schema response | Lưu version của response hoặc quy tắc tái dựng tương thích |
| Thay đổi fingerprint algorithm | Lưu fingerprint version, không so sánh sai receipt cũ |

### 12.1. Lưu nguyên response hay chỉ reference?

Ba lựa chọn:

1. **Full response snapshot:** lưu status, body và những header cần replay. Dễ trả đúng kết quả ban đầu nhưng tốn dung lượng, chứa dữ liệu nhạy cảm và phải quản lý serialization/version.
2. **Resource reference:** lưu ID, result code/revision rồi đọc lại resource. Tiết kiệm chỗ nhưng dữ liệu có thể khác lúc tạo, đã bị xóa hoặc caller đã mất quyền đọc.
3. **Kết hợp:** lưu các trường phản hồi bất biến tối thiểu và ID để tra cứu chi tiết theo quyền hiện tại.

Nếu một token bí mật chỉ được hiển thị đúng một lần, **không nên lưu bản rõ token trong receipt để replay vô hạn**. Thay vào đó, nêu rõ API không trả lại plaintext lần hai hoặc sử dụng cơ chế phát hành/token lifecycle phù hợp. Tương tự, không replay thông tin của người dùng sau khi người đó bị thu hồi quyền chỉ vì có một idempotency key cũ.

### 12.2. Một ví dụ TTL không an toàn

```text
Ngày 1: POST /charge, key=R42, trừ tiền thành công.
Ngày 2: Receipt R42 hết TTL và bị xóa.
Ngày 3: Một job retry gửi lại POST /charge, key=R42.
        Nếu chỉ nhìn receipt: không thấy key => trừ tiền lần nữa!
```

Giải pháp không nhất thiết là “giữ full HTTP response mãi mãi”. Có thể giữ **dấu operation ID không trùng trong ledger nghiệp vụ lâu dài**, còn body phản hồi có TTL ngắn hơn. Phải tương thích với retention pháp lý, dữ liệu cần xóa và hành vi khôi phục sau backup cũ.

### 12.3. Receipt không là ranh giới phân quyền

Một idempotency key bị đoán hoặc rò rỉ có thể được gửi lại từ một tài khoản khác. Vì vậy:

- Xác thực/ủy quyền từng request trước khi truy xuất receipt.
- Scope theo tenant/principal/operation và kiểm tra quyền hiện tại với resource.
- Không cho response mismatch tiết lộ payload, email, order ID hoặc tenant của người khác.
- Không log raw payload, credential, token hoặc PII chỉ để debug replay.
- Kiểm soát mức đọc/ghi của service account, audit những lần replay bất thường và giới hạn tốc độ theo nguồn.

Nếu một ứng dụng có nhiều phiên bản API, receipt cần gắn rõ logic operation. Cùng key của `CREATE_ORDER` không được tự chặn request `CANCEL_ORDER`, vì đó là hai ý định khác nhau dù cùng orderId.

## 13. Xử lý lỗi theo ngữ nghĩa idempotency

Một chính sách retry phù hợp không nên dựa duy nhất trên tên ngoại lệ:

| Kết quả hoặc lỗi | Phân loại | Hành động |
|---|---|---|
| Duplicate receipt với fingerprint bằng nhau | Replay | Đọc kết quả đã lưu, không thực thi lại |
| Duplicate receipt với fingerprint khác | Conflict | Trả lỗi key reuse, không tạo resource |
| CAS/unique constraint thua vì request khác | Business/data conflict | Đọc trạng thái/đánh giá lại; không đổi key để “ép thành công” |
| Transaction commit timeout | Unknown outcome | Tra cứu receipt/operation ID; chỉ retry với cùng ý định và quy tắc an toàn |
| Redis timeout khi chạy script | Unknown outcome | Tra receipt và trạng thái resource; chú ý replication/durability |
| Cassandra LWT `[applied] = false` | Không tiếp nhận lần đầu | Kiểm tra bản ghi hiện tại và fingerprint |
| Neo4j uniqueness violation | Có thể key đã tồn tại hoặc business ID xung đột | Phân loại đúng constraint, tra receipt và kiểm tra quyền |
| HTTP 400 validation trước business mutation | Invalid input | Không cần lưu receipt terminal nếu chưa tiếp nhận |
| Payment provider trả pending | External unknown/pending | Theo dõi payment attempt ID; không gửi charge mới với ID khác |
| MongoDB/Neo4j transient transaction error | Retryable nếu driver/hợp đồng cho phép | Callback không có side effect ngoài transaction, retry giới hạn |
| Permission denied/schema lỗi | Permanent/configuration | Không retry vô hạn, báo vận hành đúng lớp lỗi |

Chú ý khác biệt giữa **đã áp dụng mutation** và **đã xác nhận độ bền**: một engine có thể có các mức ACK/replication khác nhau. Khi phục hồi sau failover từ bản sao cũ hơn, receipt có thể biến mất trong khi side effect bên ngoài vẫn tồn tại. Lựa chọn durability, backup/reconciliation và retention receipt phải tương xứng với giá trị nghiệp vụ.

### 13.1. Retry budget và backoff

Một thiết kế thường cần:

- Timeout riêng cho connection, datastore command và tổng thời gian xử lý request.
- Giới hạn số lần retry và thời gian tổng cộng (retry budget).
- Backoff có jitter khi gặp lỗi tạm thời để tránh retry storm.
- Không retry business conflict như `KEY_REUSE_MISMATCH` hoặc validation error.
- Với request pending, chỉ dẫn `Retry-After`/operation status thay vì cố chạy lại mutation.
- Phân loại operation **safe to repeat**, **safe to query** và **unknown**, không gộp mọi write vào cùng policy.

Nếu cần phản hồi trong vài trăm mili giây nhưng workflow có thể mất nhiều giây, trả `202` với operation ID có thể tốt hơn giữ connection HTTP chờ và vô tình làm client retry nhiều lần.

## 14. Kiểm thử cạnh tranh, retry và phục hồi sau crash

**Unit test chỉ mô phỏng repository không chứng minh idempotency ở database thật.** Một chiến lược kiểm thử đầy đủ phải đánh vào ranh giới transaction, uniqueness, durability, retry và các điểm crash. Có thể dùng integration test với MongoDB/Redis/Cassandra/Neo4j phiên bản phù hợp và công cụ tạo tải đồng thời.

### 14.1. Bộ tình huống tối thiểu

| Tình huống | Điều phải kiểm chứng |
|---|---|
| Hai request **cùng key/cùng payload** đến đồng thời | Chỉ một mutation được commit; cả hai nhận cùng kết quả hoặc một bên pending rồi replay |
| Hai request **cùng key/khác payload** | Có đúng một operation hợp lệ, bên còn lại bị từ chối mismatch |
| Hai request **khác key/cùng payload** | Cả hai có thể là hai thao tác nghiệp vụ hợp lệ, trừ khi resource invariant không cho phép |
| Process crash trước khi transaction commit | Không còn mutation mồ côi/receipt sai trong ranh giới atomic đã thiết kế |
| Crash sau commit nhưng trước HTTP response | Retry cùng key không tạo tác dụng thứ hai và trả lại kết quả trước |
| Timeout khi kết quả DB chưa rõ | Trạng thái được đối chiếu bằng operation ID; không trả “chưa ghi” khi không biết |
| Retry 10 lần từ nhiều instance Java | Số resource/side effect vẫn đúng số ý định nghiệp vụ |
| Receipt có `IN_PROGRESS` nhưng worker chết | Worker mới tiếp quản đúng lease/fencing, không có hai writer cũ/mới cùng ghi |
| Receipt hết TTL khi resource còn tồn tại | Chính sách có ngăn được lặp ngoài cửa sổ hỗ trợ đã cam kết không? |
| Nhận duplicate event từ outbox | Projection Redis/Cassandra/Neo4j không nhân đôi tác dụng |
| Event revision 11 đến trước 10 | Snapshot projection không bị ghi ngược bởi event cũ |
| Replica/failover trong lúc ghi | Receipt và mutation có độ bền nhất quán với hợp đồng ACK/topology đã chọn |
| Đổi fingerprint version hoặc API version | Replay request cũ được xử lý theo chính sách tương thích rõ ràng |
| Principal mất quyền sau khi request gốc xong | Không dùng replay để đọc thông tin người dùng không còn được phép |
| Thử key cực dài, ký tự lạ hoặc rất nhiều key | Input bị giới hạn, không tạo lỗ hổng DoS hoặc key collision |

### 14.2. Một test hai luồng Java

Giả sử 100 request đồng thời gửi **cùng một key** tạo đơn hàng:

```text
Given:
  tenant=tenant-7, key=R42, payload={productId:p-42, quantity:1}
  Không có receipt hoặc Order nào của R42.

When:
  100 request cùng đến qua nhiều Java instances.

Then:
  Số Order của R42 = 1.
  Số receipt cùng scope = 1.
  Không có response thành công trỏ tới Order khác.
  Mọi request đã hoàn tất với cùng fingerprint nhận cùng kết quả,
  hoặc một trạng thái pending đúng hợp đồng để retry/tra cứu.
```

Thử riêng trường hợp **100 key khác nhau** cùng muốn đặt một sản phẩm còn 7 đơn vị: idempotency key không thay kiểm tra tồn kho. Kỳ vọng chỉ **7 ý định đặt hàng hợp lệ** được chấp nhận, còn lại nhận kết quả không đủ hàng. Cần kết hợp **idempotency** với **conditional stock update/CAS** và cấu trúc transaction đúng nghiệp vụ.

Đánh giá hiệu năng cũng quan trọng: unique index/LWT/lock có thể tạo contention nếu mọi request cùng truy cập một key nóng. Đo p95/p99, số lần conflict, số lần replay, thời gian giữ receipt, kích thước ledger và tác động của cleanup.

### 14.3. Tạo lỗi có kiểm soát tại từng điểm

Trong môi trường test, tạo các điểm dừng:

```text
P1  Trước khi tiếp nhận key
P2  Sau khi claim IN_PROGRESS (nếu có)
P3  Sau khi business mutation được commit
P4  Sau khi final receipt commit
P5  Trước khi trả HTTP response
P6  Sau khi publish event nhưng trước khi ACK broker
P7  Sau khi consumer apply event nhưng trước khi ACK message
```

Với mutation và receipt nằm trong **một transaction**, P3/P4 chỉ là ranh giới logic; không có cửa sổ commit riêng giữa hai phần nếu transaction được sử dụng đúng. Với workflow liên kho, chúng lại có thể là các ranh giới thật cần thiết kế phục hồi.

Không cần phá hạ tầng production để chạy test. Có thể dùng fault injection, proxy mạng, container restart và test fixtures; phải quan sát đúng loại lỗi thực tế từ driver. Sau mỗi kịch bản, kiểm tra **invariant nghiệp vụ**, không chỉ kết luận mọi HTTP request “đã có response”.

## 15. Checklist triển khai và vận hành

Trước khi phát hành API idempotent, đội phát triển cần xác nhận:

1. **Phạm vi key:** key có gắn tenant, principal/operation, schema/API version và chống va chạm nhập nhằng không?
2. **Fingerprint:** có bao gồm tất cả input làm thay đổi ý định? Có quy tắc canonicalization và xử lý missing/null không?
3. **Tính nguyên tử:** nơi nào ghi business mutation và receipt? Cùng transaction hay cần workflow/reconciliation?
4. **Cạnh tranh:** unique constraint/CAS/script/LWT/transaction đã được kiểm thử với nhiều request đồng thời chưa?
5. **Trạng thái chưa rõ:** timeout sau commit, callback retry và failover được đối chiếu qua operation ID thế nào?
6. **Phản hồi:** lưu status/body/header nào? Có phân biệt replay kết quả gốc với đọc resource mới không?
7. **Terminal vs transient:** lỗi nào được lưu, lỗi nào có thể retry cùng key, lỗi nào cần key mới?
8. **Retention:** receipt tồn tại đủ lâu theo SLA retry, message replay và tuổi đời nghiệp vụ không?
9. **Bảo mật:** replay có xác thực/ủy quyền lại? Có giới hạn kích thước key và thông tin trong receipt/log?
10. **Side effect:** outbox, payment provider và consumer đã có cơ chế dedup riêng theo phạm vi chưa?
11. **Durability:** backup/replication và chính sách ACK có đảm bảo receipt và tác dụng nghiệp vụ phục hồi cùng nhau không?
12. **Quan sát:** có metric conflict, duplicate, pending age, unknown outcome, cleanup và recovery không?

Những chỉ số phù hợp:

| Metric | Mục đích |
|---|---|
| `idempotency_first_applied_total` | Số operation hợp lệ được áp dụng lần đầu |
| `idempotency_replay_total` | Số lần request lặp đã được nhận diện |
| `idempotency_mismatch_total` | Phát hiện key dùng lại với payload khác |
| `idempotency_pending_age_seconds` | Tìm workflow/lease bị treo |
| `idempotency_unknown_outcome_total` | Đo tần suất không biết chắc trạng thái commit |
| `idempotency_receipt_count` | Theo dõi tăng trưởng ledger và cleanup |
| `idempotency_reconciliation_failed_total` | Phát hiện failure khi đối chiếu nguồn có thẩm quyền |

Không gắn raw idempotency key, request body, thông tin thanh toán hoặc PII làm label của metric: chúng có cardinality cao và có thể làm lộ dữ liệu. Dùng logical operation name và nhóm lỗi allowlist. Trong log điều tra, nếu cần liên hệ yêu cầu, có thể dùng correlation ID được quản lý quyền truy cập phù hợp hoặc dạng ID đã bảo vệ theo chính sách nội bộ.

## 16. Bài tập thực hành

### Bài tập 1 — MongoDB: tạo một đơn qua nhiều lần retry

Một API nhận `POST /orders` và client có thể retry trong 7 ngày. MongoDB lưu `orders` và `idempotency_receipts`.

1. Đề xuất unique index cho receipt theo tenant, operation và key.
2. Viết giả mã của transaction tạo Order + receipt với status HTTP 201 và body chứa `orderId`.
3. Hai instance cùng nhận key R42, cùng fingerprint. Instance nào được phép tạo Order, instance kia xử lý duplicate thế nào?
4. Nếu client mất response sau commit, làm sao trả đúng `orderId` đã tạo?
5. Nếu chỉ giữ receipt 24 giờ nhưng SLA retry là 7 ngày, điều gì có thể xảy ra? Đề xuất cách sửa.
6. Nếu lệnh tạo Order còn phải gọi payment provider, vì sao không đặt lời gọi đó trong callback transaction MongoDB có thể retry?

### Bài tập 2 — Redis: giảm quota một lần

Redis có `quota:{tenant-7:quota} = 1`. Hai request cùng key R42 và một request khác key R43 đến đồng thời.

1. Dựa trên Lua script ở mục 8, dự đoán số quota còn lại và những kết quả trả về theo từng thứ tự hợp lệ.
2. Vì sao script tốt hơn ba lệnh `SET NX → DECR → SET COMPLETED` tách rời?
3. Nếu server crash và mất key receipt nhưng còn quota đã giảm, điều gì xảy ra khi R42 retry?
4. Giải thích vì sao AOF, replication và TTL cần nằm trong thiết kế độ bền của receipt.
5. Nếu quota thực sự được quản lý bởi MongoDB, vì sao Lua script trên Redis không thể là bằng chứng duy nhất rằng nghiệp vụ đã xử lý đúng?

### Bài tập 3 — Cassandra: conditional receipt

Cassandra lưu bảng `accepted_commands` với partition key `(tenant_id, operation_id)`.

1. Viết CQL `INSERT ... IF NOT EXISTS` và nêu ý nghĩa `[applied]`.
2. Khi `[applied] = false`, tại sao vẫn phải đọc fingerprint và result đã lưu?
3. Nếu ngay sau LWT, worker phải cập nhật tồn kho nằm ở partition khác, hãy vẽ điểm crash có thể tạo sai lệch.
4. Đề xuất workflow hoặc mô hình dữ liệu khác để tránh tạo hai hiệu ứng khi worker bị phát lại.
5. Vì sao `LOCAL_QUORUM` hoặc batch không tự tạo một transaction ACID xuyên mọi partition?

### Bài tập 4 — Neo4j và side effect bên ngoài

Một hệ tạo Order node, quan hệ `(Customer)-[:PLACED]->(Order)` và gửi email xác nhận.

1. Chọn uniqueness constraint cho order ID và receipt scopeKey.
2. Viết Cypher trong một graph transaction để tạo Order và receipt.
3. Nếu hai transaction dùng cùng scopeKey, response cuối cùng phải được xác định thế nào?
4. Tại sao callback `executeWrite` không nên gửi email trực tiếp?
5. Đề xuất outbox/event với event ID riêng để email consumer không gửi hai lần khi message redelivery.

### Bài tập 5 — Thiết kế API đầy đủ

Định nghĩa endpoint `POST /payments` có thể mất 30 giây, trong khi HTTP timeout của client là 5 giây.

1. Mô tả nghĩa của header idempotency key và fingerprint.
2. Thiết kế response `202 Accepted`, operation status endpoint và cách retry bằng cùng key.
3. Định nghĩa state machine xử lý worker bị crash và lease hết hạn.
4. Nêu cách phát hiện provider đã thu tiền nhưng client/service không nhận response.
5. Phân biệt một yêu cầu thanh toán lặp với một ý định thanh toán mới cho cùng đơn hàng.
6. Xác định retention cho receipt, operation ID và dữ liệu thanh toán theo yêu cầu nghiệp vụ.

### Câu hỏi tự kiểm tra

1. Idempotent operation khác “câu lệnh ghi nguyên tử” ở điểm nào?
2. Vì sao một lệnh `$inc` hoặc `INCR` có thể được thực thi hai lần dù từng lần đều atomic?
3. Cùng key nhưng payload khác cần được xử lý như thế nào?
4. Vì sao phải lưu kết quả cuối hoặc ít nhất một reference đủ truy xuất, thay vì chỉ lưu `true`?
5. Crash sau business commit nhưng trước receipt commit gây lỗi gì?
6. MongoDB unique index và transaction giải quyết những phần nào khác nhau của bài toán?
7. Vì sao Redis `SET NX` có TTL không tự bảo vệ writer cũ sau khi lease hết hạn?
8. LWT của Cassandra giúp chống điều gì và không bao trùm những write nào?
9. Neo4j transaction callback được retry ảnh hưởng thế nào tới email/payment side effect?
10. Khi response HTTP chứa token bí mật, nên cân nhắc gì trước khi lưu nó trong receipt?
11. Vì sao xóa receipt khi hết TTL có thể làm một request cũ được thực thi lại?
12. Khi một thao tác liên quan MongoDB, Redis, Cassandra, Neo4j và payment provider, idempotency cần tồn tại ở những ranh giới nào?
13. Vì sao nhận diện duplicate message không đồng nghĩa có snapshot nhất quán của mọi dữ liệu?
14. Khi timeout, vì sao kết quả `UNKNOWN` không được chuyển thành `FAILED` nếu chưa đối chiếu?

**Ghi nhớ:** Idempotency key xác định **một ý định nghiệp vụ**, không chỉ một lần gọi HTTP. Muốn retry an toàn, cần scope key theo người gọi/loại thao tác, đối chiếu fingerprint, chống race bằng unique constraint/CAS/script/transaction phù hợp, và lưu **kết quả hoặc trạng thái đủ để truy xuất kết quả**. MongoDB có thể ghi receipt cùng mutation trong transaction; Redis có thể gói thao tác cùng receipt trong một script khi chính nó là nguồn dữ liệu; Cassandra cần cân nhắc giới hạn LWT/cross-partition; Neo4j có thể dùng graph transaction và uniqueness. Khi tác dụng nằm ở **nhiều kho hoặc dịch vụ ngoài**, phải có workflow, operation ID, idempotent consumer và reconciliation. **Không coi timeout là thất bại chắc chắn, cũng không coi receipt hết hạn là bằng chứng một thao tác cũ chưa từng diễn ra.**
