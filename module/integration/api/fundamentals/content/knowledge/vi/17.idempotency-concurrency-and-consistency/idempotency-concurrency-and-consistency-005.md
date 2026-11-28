# Xử lý các request đồng thời sử dụng cùng idempotency key

Trong một API tích hợp, client thường phải gửi lại request khi mất kết nối, hết thời gian chờ hoặc không chắc server đã hoàn tất thao tác. Nếu đó là thao tác **tạo đơn hàng**, **ghi nhận thanh toán** hoặc **chuyển tiền**, việc gửi lại thiếu kiểm soát có thể tạo hai đối tượng hoặc thực hiện cùng tác dụng phụ hai lần.

Một cách giải quyết phổ biến là cho client gửi **idempotency key**: một mã định danh ổn định cho *một ý định thực hiện thao tác*. Khi nhận lại request cùng khóa trong phạm vi được quy định, server phải xử lý theo hợp đồng sao cho việc retry không vô tình nhân đôi tác dụng phụ.

Khó khăn xuất hiện khi **hai hoặc nhiều request mang cùng khóa đến đồng thời**, trước khi request đầu hoàn tất. Nếu cả hai cùng đọc “chưa có khóa” rồi đều thực thi thao tác, việc lưu khóa sau khi xử lý sẽ quá muộn. Để làm đúng, hệ thống cần phối hợp **xác thực và so khớp request, chiếm quyền xử lý nguyên tử, quản lý trạng thái, ghi kết quả có thể phát lại và phục hồi sau lỗi**.

Bài thuộc chương **Tính lũy đẳng, đồng thời và tính nhất quán** của module **INTEGRATION_API_FUNDAMENTALS**. Nội dung đặt trong mục tiêu xem API là hợp đồng giao tiếp giữa các hệ thống, gắn request-response, HTTP và lỗi với thiết kế độ tin cậy, bảo mật, hiệu năng và khả năng tương thích.

Sau bài học, bạn sẽ có thể giải thích cuộc đua cùng idempotency key, thiết kế phản hồi cho request trùng đang xử lý hoặc đã hoàn tất, phân biệt khóa trùng nội dung với khóa trùng nhưng khác nội dung, xây mô hình lưu trạng thái an toàn và kiểm thử các kịch bản thực sự đồng thời.

## 1. Phân biệt idempotency với việc “mỗi request chỉ chạy một lần”

Về mặt ngữ nghĩa HTTP, một phương thức được gọi là **idempotent** khi việc lặp lại nhiều yêu cầu giống nhau có *hiệu quả dự kiến trên trạng thái server* tương đương thực hiện một lần. Ví dụ, `PUT` thường có ngữ nghĩa lũy đẳng, `DELETE` cũng được định nghĩa lũy đẳng, còn `POST` **không mặc định** có thuộc tính đó.

Điều này không đồng nghĩa mọi lần gọi trả cùng một HTTP status: hai lần `DELETE` có thể trả mã khác nhau tùy trạng thái tài nguyên, nhưng tác dụng mong muốn là tài nguyên không còn tồn tại.

Với idempotency key, ứng dụng muốn có một bảo đảm cụ thể hơn ở các thao tác có tác dụng phụ:

> Trong phạm vi và thời gian hiệu lực đã công bố, nhiều lần gọi **cùng khóa, cùng ý định thao tác** không tạo thêm tác dụng phụ của cùng một thao tác; request lặp lại được xử lý hoặc phản hồi theo chính sách của API.

Cần phân biệt:

| Khái niệm | Ý nghĩa | Điều không bảo đảm |
|---|---|---|
| Idempotent HTTP method | Lặp request giống nhau có cùng hiệu quả dự kiến | Không bắt buộc mọi response y hệt |
| Idempotency key ở API | Gắn nhiều lần thử với một ý định thao tác | Không tự tạo bảo đảm exactly-once xuyên mọi hệ thống |
| Unique constraint | Không cho hai bản ghi trùng khóa trong DB | Không tự ngăn hai lần gọi dịch vụ ngoài |
| Retry | Thử lại sau lỗi truyền tải/tạm thời | Không tự an toàn cho POST thiếu idempotency |
| Transaction DB | Gộp thay đổi cục bộ thành đơn vị commit/rollback | Không mở rộng nguyên tử sang HTTP call tới bên thứ ba |

**Khóa chỉ là đầu vào của cơ chế**, không phải biện pháp phòng vệ tự hoàn chỉnh. Server phải chủ động thực thi deduplication, concurrency control và logic phục hồi.

## 2. Ví dụ: hai request tạo đơn đến cùng lúc

Một ứng dụng bán hàng gửi yêu cầu:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: "ord-submit-7bf4c2d1"

{
  "currency": "VND",
  "items": [
    {"sku": "SKU-001", "quantity": 2}
  ]
}
```

Trong ví dụ, server quy định khóa `ord-submit-7bf4c2d1` là định danh của **một lần xác nhận đặt hàng**, không phải định danh của mọi request từ cùng người dùng. Nếu người dùng thật sự muốn tạo đơn khác, client phải dùng khóa mới.

Giả sử client gặp timeout và gửi lại khi request đầu vẫn chạy:

```text
Thời gian →
Client A: POST(key=K, body=P) ──────────── đang xử lý ─────→ 201
Client B:             POST(key=K, body=P) ── trùng đang chạy → ?
```

Nếu server làm theo quy trình không an toàn sau, hai đơn có thể được tạo:

```text
Request A: SELECT key=K → không thấy
Request B: SELECT key=K → không thấy
Request A: INSERT orders → ord_101
Request B: INSERT orders → ord_102
Request A: lưu kết quả cho K
Request B: lưu kết quả cho K (hoặc bị lỗi unique nhưng đã tạo ord_102)
```

Đây là lỗi **check-then-act race**. Kiểm tra tồn tại khóa rồi làm nghiệp vụ ở các bước rời rạc **không đủ**, kể cả nếu bảng khóa có unique constraint nhưng constraint chỉ được dùng *sau* khi tác dụng phụ xảy ra.

Mục tiêu là chỉ **một request thắng quyền thực thi**; các request còn lại phải quan sát trạng thái của ý định đang xử lý, chờ có giới hạn, nhận phản hồi “đang xử lý”, hoặc nhận lại kết quả khi đã hoàn tất.

## 3. Ba trường hợp cùng idempotency key

Khi một request mới đến, không được chỉ so sánh chuỗi khóa. Cần xét thêm **phạm vi khóa** và **nội dung thao tác**.

| Tình huống | Khóa/phạm vi | Nội dung thao tác | Trạng thái trước đó | Hành vi mong muốn |
|---|---|---|---|---|
| Lần đầu | K chưa tồn tại | P | Chưa có | Chỉ một xử lý được quyền bắt đầu |
| Trùng đang chạy | Cùng K | Cùng P | `PROCESSING` | Không xử lý lần hai; thông báo đang xử lý hoặc chờ kết quả |
| Trùng hoàn tất | Cùng K | Cùng P | `COMPLETED` | Trả kết quả đã lưu theo hợp đồng |
| Tái sử dụng sai | Cùng K | P khác Q | Bất kỳ trạng thái đã ghi nhận | Từ chối, không biến Q thành thao tác mới |
| Khóa mới | K2 khác K | Cùng P | Chưa có K2 | Được xem là ý định mới theo hợp đồng |
| Khác phạm vi | K giống nhau nhưng tenant/operation khác | Có thể giống hoặc khác | Hai namespace khóa khác nhau | Xử lý theo scope độc lập, không rò rỉ giữa tenant |

**Cùng khóa nhưng payload khác** là lỗi đặc biệt quan trọng: nếu chỉ phát lại kết quả cũ, client có thể tưởng thao tác mới đã được áp dụng; nếu thực thi payload mới, cơ chế chống trùng bị phá vỡ. Vì vậy cần từ chối với lỗi rõ ràng ở mức an toàn.

### 3.1. Ví dụ request khác nội dung

Request đầu gửi số lượng `2`, request thứ hai dùng lại khóa nhưng thay bằng `3`:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: "ord-submit-7bf4c2d1"

{
  "currency": "VND",
  "items": [{"sku": "SKU-001", "quantity": 3}]
}
```

Nếu hệ thống đã ghi nhận khóa với số lượng `2`, request `quantity=3` **không phải retry tương đương**, mà là một ý định khác. Ví dụ API có thể trả `422 Unprocessable Content` hoặc `409 Conflict` theo chính sách công bố; bài này chọn `422` cho trường hợp **khóa đã gắn với payload khác**, và `409` cho request trùng đang xử lý.

Đây là lựa chọn thiết kế của API, không phải một quy tắc nói rằng mọi hệ thống bắt buộc dùng đúng hai mã này.

## 4. Hợp đồng cần ghi rõ phạm vi khóa và thời hạn

Trước khi thiết kế lưu trữ, API phải trả lời **một khóa có nghĩa duy nhất trong phạm vi nào**.

Ví dụ namespace khóa có thể là:

```text
scope = (
  authenticated_tenant_id,
  client_application_id,
  HTTP_method,
  canonical_operation
)

idempotency_record_identity = (scope, idempotency_key)
```

Các thành phần lấy từ **ngữ cảnh đáng tin cậy**, không dựa vào một header `tenantId` do client tự đặt. Với một tài khoản có quyền thao tác trên nhiều tenant, cần định nghĩa nhất quán tenant được chọn và kiểm tra authorization trước khi truy cập record.

Một số lựa chọn khác:

- Mỗi tenant, mỗi loại thao tác có namespace riêng.
- Mỗi danh tính/client application có namespace riêng khi không muốn chia sẻ kết quả giữa các ứng dụng.
- Cùng key được phép lặp trên các endpoint khác nhau hay không phải được công bố.
- Quyền truy cập kết quả và scope phải được kiểm tra **ở mỗi lần gọi**, kể cả khi chỉ phát lại response.

Khóa không nên chứa mật khẩu, email, số thẻ hoặc dữ liệu cá nhân. Client có thể sinh giá trị ngẫu nhiên đủ khó đoán, ví dụ UUID dạng phù hợp, hoặc mã giao dịch nội bộ có tính duy nhất theo ý định. Server nên giới hạn chiều dài, tập ký tự và tần suất tạo khóa để tránh lạm dụng bộ nhớ/lưu trữ.

### 4.1. Thời hạn giữ khóa không phải vô hạn

Một API có thể chọn lưu kết quả theo key trong **24 giờ kể từ khi tiếp nhận**, chẳng hạn. Đây là **con số minh họa**, không phải thời hạn chuẩn chung.

Nếu client retry cùng key **sau khi record hết hạn và bị xóa**, server có thể coi request là thao tác mới. Hợp đồng phải nói rõ điều đó. Với các thao tác tài chính, hệ thống có thể cần thêm định danh nghiệp vụ duy nhất sống lâu hơn thời hạn idempotency record để tránh tạo giao dịch trùng ngoài cửa sổ.

Nếu record còn ở `PROCESSING`, không được xóa tùy tiện chỉ vì TTL thông thường đã tới. Cần chính sách phục hồi/đối soát và vòng đời riêng cho record chưa hoàn tất.

### 4.2. Cách biểu diễn khóa trong HTTP

Ví dụ bài học dùng header `Idempotency-Key` như một **hợp đồng do API công bố**. Hệ sinh thái HTTP có các tài liệu đặc tả liên quan đến header này; không nên giả định mọi server, proxy hay client tự thực thi lũy đẳng chỉ vì thấy header. Cú pháp chính xác của giá trị (ví dụ yêu cầu quoted string hay token) và giới hạn độ dài phải khớp với đặc tả/phiên bản và công cụ HTTP mà dịch vụ triển khai.

Không nên tự tạo nhiều biến thể header như `Idempotency-Key` trong header, `idempotencyKey` trong body và `requestId` trong query rồi dùng lẫn lộn nếu không có quy tắc ưu tiên rõ ràng.

## 5. Dấu vân tay request: xác nhận “cùng ý định”

Để nhận biết request mới có thật sự tương đương request đã giữ khóa không, server có thể lưu **request fingerprint**:

```text
fingerprint = Hash(
  canonical_method
  + canonical_operation
  + canonical_relevant_request_fields
)
```

Đây chỉ là công thức khái niệm. Cần định nghĩa chính xác cách mã hóa/canonicalize và phạm vi dữ liệu vào fingerprint:

- HTTP method và operation/route nào tạo tác dụng phụ.
- Path parameter, query parameter hoặc header nào **ảnh hưởng nghiệp vụ**.
- Các field body đã được parse, validate và chuẩn hóa theo hợp đồng.
- Có cần gồm currency, amount, customer, sản phẩm, địa chỉ, giảm giá, version và các thuộc tính có tác dụng khác không.
- Các field client không được phép gửi cần được từ chối trước khi xây fingerprint.

Ví dụ hai JSON này có thể được coi tương đương **nếu** canonicalization quy định thứ tự khóa object không quan trọng:

```json
{"currency":"VND","quantity":2}
```

```json
{"quantity":2,"currency":"VND"}
```

Nhưng không được tự động coi mọi khác biệt là tương đương. Ví dụ `"2"` và `2` khác kiểu; array có thể có thứ tự có nghĩa; thiếu trường và trường `null` có thể khác tác dụng; timestamp khác nhau có thể là một ý định mới. Nếu request chứa bí mật như payment token, cần xem xét policy về fingerprint, không lưu raw request hay secret chỉ để so trùng.

**Không bảo đảm an toàn chỉ bằng hash:** một hàm hash không thay thế so khớp ngữ nghĩa, kiểm soát quyền hay chống collision. Với dữ liệu nhạy cảm hoặc không gian đầu vào nhỏ có thể bị đoán, có thể dùng HMAC với khóa server quản lý thay vì lưu digest dễ bị thử đoán offline; việc lựa chọn phải theo mô hình đe dọa và chính sách dữ liệu.

## 6. Mô hình trạng thái cho cùng một khóa

Một record idempotency có thể có các trạng thái:

| Trạng thái | Ý nghĩa | Request cùng khóa/cùng fingerprint |
|---|---|---|
| **Chưa có** | Chưa request nào giữ quyền xử lý | Tranh quyền tạo record nguyên tử |
| `PROCESSING` | Một xử lý đã giành quyền; kết quả chưa chốt | Chờ có giới hạn hoặc trả `409`/trạng thái đang xử lý |
| `COMPLETED` | Kết quả nghiệp vụ và response đã được chốt | Phát lại kết quả được công bố |
| `FAILED_FINAL` (tùy chọn) | Thất bại đã được xác định là kết quả cuối theo hợp đồng | Phát lại hoặc trả lỗi đã lưu, không tự thực thi lại |
| `UNKNOWN/RECONCILING` (tùy chọn) | Chưa biết side effect bên ngoài đã xảy ra hay chưa | Không chạy lại bừa; đối soát trước khi quyết định |

Một mô hình đơn giản cho thao tác **chỉ ghi trong một DB transaction** có thể không cần lưu `PROCESSING` lâu dài; record đang chờ commit nằm trong transaction đang mở. Với thao tác lâu hoặc có hệ thống bên ngoài, cần trạng thái bền vững và đường phục hồi.

```mermaid
stateDiagram-v2
  [*] --> Absent
  Absent --> Processing: chiếm quyền nguyên tử
  Processing --> Completed: kết quả đã chốt
  Processing --> FailedFinal: lỗi cuối được lưu
  Processing --> Reconciling: timeout/crash, kết quả chưa rõ
  Reconciling --> Completed: xác nhận tác dụng đã xảy ra
  Reconciling --> FailedFinal: xác nhận không còn tác dụng dở dang
  Completed --> [*]: hết thời hạn giữ an toàn
  FailedFinal --> [*]: hết thời hạn giữ an toàn
```

Sơ đồ là mô hình minh họa; **không nên tự động chuyển `PROCESSING` sang “chưa có” sau timeout** nếu side effect có thể đã xảy ra. Thời gian xử lý quá lâu chỉ chứng minh request chưa kết thúc theo quan sát, không chứng minh thao tác đã rollback.

## 7. Giành quyền xử lý nguyên tử trước khi gây tác dụng phụ

Một quy trình sai:

```text
if not exists(idempotency_key):
    charge_card()
    insert_idempotency_record()
```

Nó có cửa sổ đua giữa `exists` và `insert`. Unique constraint trên bảng khóa vẫn không cứu được tiền đã bị thu hai lần nếu hai request gọi `charge_card()` trước khi insert.

### 7.1. Unique constraint và atomic claim

Có thể xây bảng idempotency như sau (SQL mang tính minh họa):

```sql
CREATE TABLE idempotency_requests (
    tenant_id         TEXT NOT NULL,
    client_id         TEXT NOT NULL,
    operation         TEXT NOT NULL,
    idempotency_key   TEXT NOT NULL,
    request_fingerprint TEXT NOT NULL,
    status            TEXT NOT NULL,
    response_status   INTEGER,
    response_body     JSONB,
    created_at        TIMESTAMPTZ NOT NULL,
    expires_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, client_id, operation, idempotency_key)
);
```

Các record phải có uniqueness ở **DB hoặc kho lưu trữ có thao tác điều kiện tuyến tính hóa được**, không chỉ lock trong bộ nhớ một application instance. Khi có 10 instance sau load balancer, mỗi instance tự giữ một `Set` hoặc `Mutex` riêng sẽ không ngăn được hai request chạy ở hai instance khác nhau.

Một thao tác claim hợp lệ về nguyên tắc:

```sql
INSERT INTO idempotency_requests (
  tenant_id, client_id, operation, idempotency_key,
  request_fingerprint, status, created_at, expires_at
)
VALUES (
  :tenant_id, :client_id, :operation, :key,
  :fingerprint, 'PROCESSING', :now, :expires_at
)
ON CONFLICT DO NOTHING;
```

Nếu câu insert thành công, request đó là ứng viên giành quyền; nếu không, ứng dụng phải **đọc record đã tồn tại và so fingerprint, trạng thái** theo cơ chế cách ly phù hợp. Đừng suy luận rằng `ON CONFLICT DO NOTHING` tự làm retry an toàn — nó chỉ giải quyết việc tranh tạo record, không tự chốt tác dụng phụ hay giải quyết lỗi mạng.

### 7.2. Quy trình khi request mới tới

```mermaid
flowchart TD
  A["Request POST có Idempotency-Key"] --> B["Xác thực, kiểm tra quyền và validation"]
  B --> C["Xác định scope và fingerprint"]
  C --> D{"Atomic claim theo scope + key"}
  D -->|Thắng claim| E["Thực thi duy nhất; quản lý trạng thái"]
  E --> F["Chốt tác dụng và kết quả; COMPLETED"]
  D -->|Đã có record| G{"Fingerprint trùng?"}
  G -->|Không| H["422 theo hợp đồng: key khác payload"]
  G -->|Có| I{"Trạng thái?"}
  I -->|COMPLETED| J["Phát lại kết quả đã lưu"]
  I -->|PROCESSING| K["409 in-progress / chờ có giới hạn"]
  I -->|UNKNOWN| L["Đối soát; không tự chạy lại"]
```

**Bất biến tối thiểu:** Không có hai worker độc lập cùng được quyền gây side effect cho một `(scope, key)` khi chưa có cơ chế phối hợp bổ sung. Để đạt được, lock/claim và thao tác xử lý phải liên kết qua transaction, lease/fencing hoặc mô hình job được thiết kế đúng; một mutex cục bộ hoặc check-then-insert là chưa đủ.

## 8. Hai mô hình triển khai: transaction cục bộ và xử lý bất đồng bộ

### 8.1. Trường hợp A: chỉ thay đổi một cơ sở dữ liệu

Nếu tạo đơn và ghi kết quả idempotency **cùng trong một database transaction**, có thể tận dụng atomic commit để tránh khoảng hở “đơn đã tạo nhưng record kết quả chưa chốt”.

Mã giả:

```text
BEGIN TRANSACTION

try claim (scope, key) bằng UNIQUE INSERT trong transaction
if key đã có:
    đọc fingerprint + trạng thái của record đã commit
    xử lý theo bảng trạng thái
else:
    validate business constraints
    INSERT orders (...)
    tạo response từ order đã lưu
    UPDATE idempotency_record
      SET status=COMPLETED, response_status=201, response_body=...
    COMMIT

return HTTP response
```

Trong biến thể này, claim ban đầu **chưa được commit riêng**; transaction giữ quyền độc nhất trong khi thực hiện công việc cục bộ và commit **cả đơn hàng lẫn kết quả**. Một transaction khác tranh cùng key có thể phải chờ unique constraint/lock; nếu quá timeout, API trả trạng thái đang xử lý hoặc lỗi tạm thời theo hợp đồng.

Ưu điểm: nếu process crash trước commit, **cả đơn và record đều rollback**, nên lần thử sau có thể an toàn chạy lại theo cơ chế cục bộ. Nếu commit thành công nhưng HTTP response thất lạc, record đã chứa kết quả để phát lại.

Giới hạn: không nên giữ một DB transaction dài chỉ để chờ HTTP call tới dịch vụ thanh toán bên ngoài; lock và transaction dài có thể gây nghẽn, deadlock hoặc timeout.

### 8.2. Trường hợp B: có tác dụng phụ tới dịch vụ bên ngoài

Giả sử thao tác tạo thanh toán gọi cổng thanh toán qua HTTP. Không có một transaction DB thông thường nào tự động gộp commit DB và giao dịch tại cổng thanh toán thành một thao tác nguyên tử.

Một thiết kế thường dùng:

1. Trong transaction, tạo request/job có khóa duy nhất và **outbox event** tương ứng; commit atomically.
2. Trả `202 Accepted` cùng job ID hoặc trạng thái processing theo hợp đồng.
3. Worker lấy job bằng cơ chế claim/lease và xử lý, gắn **idempotency key/tham chiếu giao dịch ổn định** khi gọi provider nếu provider hỗ trợ.
4. Ghi kết quả và trạng thái job một cách bền vững, phát phản hồi/cho phép client tra cứu.
5. Khi gặp timeout, đối soát với provider bằng transaction reference hoặc status API trước khi quyết định retry.
6. Nếu worker crash, cơ chế phục hồi tiếp tục xử lý mà không tạo thêm side effect không được kiểm soát.

```mermaid
sequenceDiagram
  participant C as Client
  participant A as API
  participant D as DB + Outbox
  participant W as Worker
  participant P as Payment Provider
  C->>A: POST /payments (key K)
  A->>D: Claim K + ghi job/outbox (transaction)
  D-->>A: Commit
  A-->>C: 202 Accepted + jobId
  W->>D: Nhận job có claim hợp lệ
  W->>P: Tạo giao dịch (provider key/reference ổn định)
  P-->>W: Kết quả hoặc timeout
  W->>P: Đối soát khi kết quả không rõ
  W->>D: Chốt trạng thái/kết quả
  C->>A: GET /jobs/{id}
  A-->>C: succeeded/failed/processing
```

Với nhiều worker, một **lease có hạn** giúp phục hồi khi worker chết, nhưng **lease hết hạn không tự đảm bảo worker cũ đã ngừng gửi side effect**. Có thể cần *fencing token*, optimistic concurrency, unique business reference và idempotency phía provider. Nếu provider không hỗ trợ thao tác idempotent/tra cứu, không thể chỉ bằng một record DB nội bộ mà bảo đảm hoàn toàn “gọi bên ngoài đúng một lần” khi mạng thất bại.

**Thông điệp then chốt:** Phân biệt **một lần ghi nhận ý định cục bộ** với **một lần tác dụng thực tế tại hệ thống ngoài**. Đúng ở DB nhưng sai ở downstream vẫn là lỗi nhất quán của tích hợp.

## 9. Request đồng thời tới từ nhiều instance

Trên hệ thống phân tán:

```text
                Load balancer
                 /          \
                v            v
             API A          API B
             key=K          key=K
                \            /
                 v          v
               Shared idempotency store
                  UNIQUE(scope, key)
                       |
                       v
                  Business state
```

Yêu cầu:

- Record idempotency nằm trong **kho dùng chung** với cơ chế claim nguyên tử.
- Trạng thái và fingerprint phải đọc nhất quán đủ để quyết định retry.
- Không dựa vào cache hoặc sticky session làm cơ chế duy nhất.
- Nhiều request cùng key phải tạo đúng **một người thắng claim**.
- Nếu kho lưu trữ lỗi, cần fail closed hoặc chính sách fallback **không dẫn đến nhân đôi tác dụng phụ**.

Dùng Redis với `SET NX`/TTL có thể hữu ích để điều phối, nhưng **lock Redis độc lập** không tự bảo vệ transaction DB, crash giữa side effect và lưu kết quả hoặc một worker cũ tiếp tục sau khi lock hết hạn. Cần hiểu tính bảo đảm của Redis/deployment cụ thể và phối hợp với unique constraint/business state/transaction nếu yêu cầu độ an toàn cao.

## 10. HTTP response cho request cùng key

Có nhiều thiết kế hợp lệ; client cần được biết chính xác API chọn cách nào.

### 10.1. Request đầu thành công

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_101
Cache-Control: no-store

{
  "id": "ord_101",
  "status": "created",
  "totalMinor": 240000
}
```

Khi cùng khóa, cùng fingerprint được gửi **sau khi COMPLETED**, API có thể phát lại `201 Created` với cùng body nghiệp vụ và cùng `Location`:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_101
Cache-Control: no-store
Idempotency-Replayed: true

{
  "id": "ord_101",
  "status": "created",
  "totalMinor": 240000
}
```

Header `Idempotency-Replayed` chỉ là **extension minh họa**; không được coi là header HTTP bắt buộc hoặc một tiêu chuẩn chung. Có thể có các header thay đổi theo lần gửi (như `Date`, `requestId`). Hợp đồng phải định nghĩa trường/headers nào được lưu và phát lại, và không được làm mất các header quan trọng như `Location` nếu client cần dùng.

Một số API chọn trả `200 OK` khi replay thay vì lặp `201`. Điều đó cũng có thể được thiết kế rõ ràng, nhưng không nên thay đổi ngẫu nhiên giữa các lần retry.

### 10.2. Request trùng khi bản đầu đang chạy

Nếu K vẫn ở `PROCESSING`, API có thể **chờ có giới hạn** để nhận kết quả, hoặc trả lỗi/tình trạng mà client hiểu cần thử lại đúng khóa.

Ví dụ chính sách chọn `409 Conflict`:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 2

{
  "type": "https://api.example.test/problems/idempotency-in-progress",
  "title": "Thao tác đang được xử lý",
  "status": 409,
  "detail": "Yêu cầu mang khóa này đang được xử lý. Không gửi lại bằng khóa khác.",
  "code": "IDEMPOTENCY_IN_PROGRESS"
}
```

`Retry-After: 2` là gợi ý chờ theo chính sách API **nếu server hỗ trợ**; client không nên giả định mọi response `409` đều có hoặc cần `Retry-After`. Nếu server dùng `202 Accepted` cho một job đã được tiếp nhận, client có thể dùng `Location`/status endpoint để theo dõi; `202` không chứng minh thao tác đã hoàn tất.

Khi chờ request khác, server cần timeout và quota để tránh hàng nghìn connection cùng khóa giữ tài nguyên quá lâu.

### 10.3. Cùng key nhưng payload khác

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/idempotency-key-mismatch",
  "title": "Khóa đã được dùng cho yêu cầu khác",
  "status": 422,
  "detail": "Khóa này đã gắn với nội dung thao tác khác. Dùng khóa mới cho ý định mới.",
  "code": "IDEMPOTENCY_KEY_MISMATCH"
}
```

Không phản chiếu raw body ban đầu hoặc fingerprint nhạy cảm trong thông báo lỗi. Nếu việc key tồn tại có thể là thông tin nhạy cảm giữa các identity, **scope và authorization phải ngăn một caller nhìn thấy record của caller khác**.

### 10.4. Các lỗi khác

| Tình huống | Cách xử lý thường gặp |
|---|---|
| Thiếu key tại operation bắt buộc key | `400 Bad Request` theo hợp đồng |
| Key sai định dạng hoặc quá dài | `400`/`422` theo chính sách |
| Xác thực sai | `401 Unauthorized`, không cần lộ trạng thái idempotency record |
| Thiếu quyền thao tác | `403 Forbidden` hoặc `404` theo visibility |
| Validation payload sai | `400`/`422`; chính sách phải quyết định có tạo record hay không |
| Một tác vụ đang chạy | `409`, chờ có giới hạn, hoặc `202` nếu job được chấp nhận |
| Server/downstream quá tải | `429`/`503` khi phù hợp; dùng backoff có kiểm soát |
| Lỗi nội bộ với kết quả chưa rõ | Không trả lời rằng chắc chắn chưa xử lý; cần đối soát/khôi phục |

**Không có một mã HTTP duy nhất giải quyết mọi trường hợp lũy đẳng.** Điều cần duy trì là cùng một hợp đồng ổn định, tài liệu rõ và client có thể quyết định retry mà không nhân đôi tác dụng phụ.

## 11. Quyết định lưu hay không lưu phản hồi lỗi

Một vấn đề dễ bỏ sót: nếu request đầu trả lỗi, lần gọi trùng key có nhận lại lỗi đó không?

| Kết quả | Chính sách có thể áp dụng | Điều cần cân nhắc |
|---|---|---|
| Thành công đã commit | Lưu và replay kết quả | Không tạo tác dụng phụ lần hai |
| Validation lỗi trước xử lý nghiệp vụ | Thường không chiếm key; hoặc theo hợp đồng | Cho client sửa payload và gửi lại |
| Thiếu xác thực/không có quyền | Không công bố trạng thái record cho caller không được phép | Bảo vệ thông tin và tránh bypass auth |
| Nghiệp vụ từ chối dứt điểm (ví dụ đã đóng) | Có thể chốt lỗi và replay | Có cần bảo toàn quyết định thời điểm T? |
| `5xx` do sự cố tạm thời trước side effect | Có thể cho retry cùng key | Phải biết chắc chưa commit/không có tác dụng ngoài |
| `5xx` hoặc timeout sau side effect không rõ | Giữ trạng thái cần đối soát | Không coi request là “mới” và chạy lại mù quáng |

Một số API lưu cả lỗi `500`; một số chỉ lưu kết quả khi xử lý đã bắt đầu hoặc sau commit. **Hai chính sách có thể dẫn đến hành vi retry khác nhau**. Hợp đồng phải nêu trạng thái nào được coi là kết quả cuối, phạm vi replay, và cách client xử lý lỗi không chắc chắn.

Nếu server cache lỗi `500` như kết quả cuối khi side effect thực tế đã thành công, client có thể bị hiểu lầm. Nếu server xóa key ngay sau lỗi không rõ, retry có thể làm tác dụng phụ hai lần. Thiết kế đúng phải dựa trên khả năng xác nhận commit, phục hồi và đối soát thực tế.

## 12. Retry của client: cùng khóa, cùng ý định, backoff

Client nên sinh khóa **trước lần thử đầu**, lưu ổn định xuyên các lần retry của **cùng một ý định**. Không sinh key mới mỗi lần gặp timeout.

```text
Người dùng bấm "Xác nhận đơn" một lần:
    intent_id = checkout_928
    key = K1

Lần thử 1: POST /orders, key=K1, payload=P -> timeout
Lần thử 2: POST /orders, key=K1, payload=P -> 409 processing
Lần thử 3: POST /orders, key=K1, payload=P -> 201 ord_101 (replay)

Người dùng đặt thêm một đơn mới:
    intent_id = checkout_929
    key = K2   (khác K1)
```

Nếu request đầu timeout **sau khi đã commit**, client không biết kết quả chỉ từ timeout. Việc dùng lại key giúp server tìm được kết quả đã chốt thay vì tạo thêm đơn.

### 12.1. Chính sách retry gợi ý

- Giữ nguyên key và payload có ý nghĩa nghiệp vụ trong mọi lần thử của cùng intent.
- Không retry vô hạn khi nhận `401`, `403`, validation error hoặc key mismatch.
- Với `409 in-progress`, chờ theo chỉ dẫn/backoff; nếu có status endpoint, ưu tiên tra cứu.
- Dùng **exponential backoff với jitter**, tổng số lần thử và thời gian chờ có giới hạn để tránh dồn tải.
- Nếu nhận `429`/`503` và `Retry-After`, cân nhắc chỉ dẫn đó cùng chính sách retry của client.
- Với timeout của thao tác ghi, không đổi sang key mới chỉ để “thử cho nhanh”.
- Khi TTL đã hết và kết quả chưa rõ, cần **tra cứu/đối soát** bằng business reference; không mặc định retry an toàn.

### 12.2. Client phải lưu gì?

Tối thiểu, để retry bền vững qua restart:

| Trường | Ý nghĩa |
|---|---|
| `intentId` | Định danh ý định của ứng dụng |
| `idempotencyKey` | Khóa gửi lên API |
| `requestParameters` hoặc fingerprint cục bộ | Giữ nguyên dữ liệu nghiệp vụ qua retry |
| `attemptCount`, `lastAttemptAt` | Kiểm soát backoff và điều tra sự cố |
| `resultId`/`status` | Kết quả khi đã xác nhận |
| `createdAt` | Biết có còn trong cửa sổ TTL đã công bố không |

Client phải bảo vệ dữ liệu nhạy cảm và chỉ lưu mức cần thiết. Không nhất thiết lưu raw payment token lâu dài; có thể cần thiết kế provider token/operation để retry an toàn theo khả năng của hệ thống thanh toán.

## 13. Các cuộc đua khó: timeout, crash và lease hết hạn

### 13.1. Hai request cùng chờ unique constraint

Cùng thời điểm, A và B đều cố insert `(scope, key=K)`. DB có unique constraint, chỉ một transaction có thể commit bản ghi đó. Tùy mức cách ly và cơ chế conflict, request thứ hai có thể bị block tạm thời, nhận conflict hoặc đọc record đã commit.

Đừng viết logic “nếu insert trả 0 dòng nghĩa là request đầu chắc chắn đã hoàn tất”: record có thể đang `PROCESSING`, hoặc transaction đầu đã rollback và B cần thử claim lại. Kiểm tra trạng thái và điều kiện giao dịch thật, có timeout và xử lý exception phù hợp.

### 13.2. Server crash sau khi ghi đơn nhưng trước khi lưu key

Nếu hai thao tác không cùng transaction, đây là cửa sổ gây trùng phổ biến:

```text
INSERT orders -> COMMIT
process crash
INSERT idempotency result -> chưa chạy

Retry K -> không thấy record kết quả -> tạo thêm đơn
```

Phương án cho DB cục bộ: **cùng transaction** cho ghi đơn và hoàn tất record; hoặc áp thêm **unique business reference** liên kết trực tiếp với ý định tạo đơn. Với downstream ngoài DB, dùng outbox và đối soát/khóa idempotency ở đích.

### 13.3. Client timeout nhưng server vẫn chạy

Timeout phía client **không đồng nghĩa server đã hủy**. Một HTTP request đã mất kết nối vẫn có thể tiếp tục xử lý, commit DB hoặc hoàn tất giao dịch ở dịch vụ ngoài.

Vì vậy khi nhận retry K, server phải biết trạng thái thật của xử lý cũ, không coi lỗi mạng của client là tín hiệu an toàn để khởi chạy một lần mới.

### 13.4. Lease hết hạn trong khi worker cũ chưa dừng

Nếu worker A giữ lease để xử lý K, sau đó bị chậm do network, lease có thể hết hạn và worker B nhận quyền. A vẫn có thể tỉnh dậy và gọi provider. Nếu chỉ có một khóa TTL, **hai worker có thể gây tác dụng ngoài**.

Có thể cần **fencing token** tăng đơn điệu hoặc một reference duy nhất tại hệ thống downstream để từ chối thao tác từ worker cũ, cộng với idempotency của provider. Một fencing token chỉ có tác dụng nếu **sink/đích kiểm tra** token đó; lưu token trong DB nhưng không dùng ở nơi thực hiện side effect không đủ.

### 13.5. Redis/DB không sẵn sàng

Nếu kho khóa mất kết nối, lựa chọn “cho xử lý nghiệp vụ bình thường vì không kiểm tra được idempotency” làm phá vỡ bảo đảm của API. Với thao tác quan trọng, thường cần **fail closed** với lỗi tạm thời hoặc hàng đợi an toàn, sau đó retry theo cùng key.

Việc đặt timeout cho kho khóa và cơ chế degrade phải được đánh giá dựa trên mức độ nghiêm trọng của tác dụng phụ; không nên đánh đổi an toàn thanh toán để giữ tỷ lệ `2xx` tức thời.

## 14. Idempotency không thay thế kiểm soát đồng thời trên tài nguyên

Hai request có **khóa khác nhau** vẫn có thể đua khi cùng sửa một tài nguyên. Ví dụ:

```text
A: PATCH /accounts/acc_10, key=K1, set displayName="An"
B: PATCH /accounts/acc_10, key=K2, set displayName="Bình"
```

Idempotency key giúp mỗi ý định không bị chạy lặp, **không quyết định phiên cập nhật nào được quyền ghi trước hay sau**. Để tránh mất cập nhật, có thể dùng `ETag`/`If-Match`, version column, optimistic concurrency, unique constraint và transaction theo nghiệp vụ.

Ví dụ:

```http
PATCH /v1/accounts/acc_10 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "v7"
Idempotency-Key: "profile-change-928"

{"displayName":"An"}
```

Ở đây:

- `If-Match` bảo vệ điều kiện “chỉ cập nhật nếu representation còn đúng phiên bản v7” theo ngữ nghĩa HTTP.
- `Idempotency-Key` giúp nhận diện cùng ý định khi retry.
- Authorization vẫn quyết định caller có quyền sửa tài khoản và trường `displayName` hay không.

Khi request đầu đã **thành công** và được retry với cùng key, server nên phát lại kết quả đã chốt **trước khi tái áp precondition `If-Match` như một thao tác mới**, sau khi thực hiện kiểm tra xác thực/phạm vi cần thiết. Nếu không, retry có thể bị `412 Precondition Failed` vì lần thành công đầu đã làm version thay đổi, dù đó chính là request cần được phát lại. Phải ghi rõ thứ tự kiểm tra trong hợp đồng và triển khai nhất quán.

### 14.1. Những rủi ro không do key tự giải quyết

- Hai yêu cầu hợp lệ khác key cùng tiêu thụ tồn kho còn một sản phẩm.
- Giao dịch A trừ tiền và giao dịch B đồng thời trả tiền ở hai dịch vụ khác nhau.
- Cùng một webhook từ provider được giao lại với event ID khác nhưng cùng transaction.
- Một client cố tình tạo nhiều key mới để vượt một giới hạn “mỗi request một giao dịch”.
- Hai bản cập nhật khác nhau gây lost update trên cùng record.

Các tình huống đó cần ràng buộc nghiệp vụ, rate limit, consistency/concurrency control và đối soát bổ sung.

## 15. Bảo mật idempotency key và dữ liệu lưu lại

Idempotency key không phải credential, nhưng hệ thống vẫn cần bảo vệ nó vì khóa có thể trở thành **tham chiếu đến kết quả nghiệp vụ**.

### 15.1. Kiểm tra quyền khi replay

Khi một caller gửi lại K, server phải xác thực và áp scope/permission phù hợp. **Không chỉ thấy key là trả kết quả**; điều đó có thể làm lộ đơn hàng, số tiền hoặc thông tin cá nhân nếu key bị đoán/sao chép.

Kết quả phát lại cũng cần tuân thủ chính sách privacy:

- Không phát lại body có thông tin nhạy cảm cho caller đã mất quyền nếu chính sách không cho phép.
- Không trả thông tin tồn tại của key ở tenant khác.
- Không tin body/request header client để xác định scope.
- Nếu quyền có thể thay đổi giữa hai lần gọi, phải công bố cách xử lý replay và khả năng kết quả bị từ chối sau khi quyền bị thu hồi.

### 15.2. Tài nguyên lưu trữ và chống lạm dụng

Hệ thống có thể bị làm đầy idempotency store bằng nhiều khóa mới. Vì vậy:

- Giới hạn độ dài và định dạng khóa.
- Áp rate limit/quota theo tenant/client app.
- Chỉ tạo record sau các bước kiểm tra hợp lệ phù hợp, tránh lưu hàng loạt lỗi không cần thiết.
- Có TTL và chính sách dọn dữ liệu an toàn theo trạng thái.
- Không lưu raw Authorization header, payment token hoặc PII không cần thiết vào record.
- Mã hóa dữ liệu nhạy cảm khi lưu và giới hạn quyền đọc record.
- Theo dõi tỷ lệ new key, replay, mismatch, in-progress và unknown để phát hiện bất thường.

Khóa có entropy cao giúp giảm đoán trúng vô tình và tấn công dò key; nó **không thay thế** authentication/authorization.

## 16. Tính nhất quán của response khi phát lại

Một response thực tế có thể chứa các phần thay đổi theo thời gian:

| Phần phản hồi | Có thể replay thế nào? | Lưu ý |
|---|---|---|
| `status code` của kết quả nghiệp vụ | Lưu và trả lại theo hợp đồng | Ví dụ `201` cho lần tạo đơn thành công |
| `orderId`, `Location` | Giữ ổn định | Không sinh ID mới khi retry |
| Các giá trị đã chốt (giá, currency) | Giữ từ kết quả lần đầu | Tránh tính lại theo giá hiện tại |
| `Date`/`requestId` | Có thể khác từng response theo chính sách | Phân biệt correlation lần gọi và kết quả nghiệp vụ |
| Header liên quan đến bảo mật/cache | Phải áp đúng trong mỗi response | Không sao chép mù quáng header đã lỗi thời |
| Trạng thái tài nguyên hiện tại | Có thể đã thay đổi sau lần đầu | Cần nói rõ replay snapshot ban đầu hay trạng thái mới |

Ví dụ một đơn hàng tạo thành công trả `status="pending_payment"`; năm phút sau một webhook cập nhật thành `paid`. Khi retry request tạo đơn bằng key K, nếu API cam kết **replay response ban đầu**, nó có thể tiếp tục trả `pending_payment` trong body đã lưu. Client cần gọi `GET /v1/orders/{id}` để xem trạng thái **hiện tại**. Không nên lẫn lộn “kết quả của lần tạo” với “biểu diễn tài nguyên mới nhất”.

Nếu API chọn “replay ID nhưng đọc trạng thái mới nhất”, đó là một hợp đồng khác, cần tài liệu hóa và kiểm tra quyền/caching phù hợp.

## 17. Kiểm thử race thật sự, không chỉ thử tuần tự

Một test gửi A xong rồi B chưa chứng minh hệ thống an toàn khi A và B đến **cùng lúc**. Cần kiểm thử với hàng rào đồng bộ/bộ tạo tải để hai request tranh claim gần như đồng thời trên nhiều instance.

| Ca kiểm thử | Thiết lập | Bất biến cần kiểm chứng |
|---|---|---|
| Hai request K/P cùng lúc | A và B vào hai instance khác nhau | Chỉ một side effect, một kết quả nghiệp vụ |
| Nhiều request K/P đồng thời | 50 request cùng key | Không tạo 50 đơn; mọi response theo hợp đồng |
| Replay sau COMPLETED | Gọi lại K/P | Không tạo mới, trả kết quả chốt |
| K/P đang xử lý | Giữ worker A lâu; gửi B | B chờ hữu hạn/nhận in-progress; không thực thi |
| K/P và K/Q đồng thời | Hai payload khác nhau, cùng key | Không áp Q như ý định mới; mismatch được xử lý |
| Khóa giống, tenant khác | Tenant A và B cùng gửi K | Không chia sẻ kết quả hay làm lộ dữ liệu |
| Khóa giống, operation khác | POST orders và POST payments cùng K | Phạm vi/namespace đúng theo hợp đồng |
| Bị thiếu key | Endpoint bắt buộc key | Trả lỗi đầu vào trước side effect |
| Key dài bất thường | Header vượt giới hạn | Bị từ chối an toàn, không làm đầy store |
| Crash trước DB commit | Dừng worker ở giữa transaction | Rollback cả business state và key result |
| Commit thành công, mất HTTP response | Ngắt kết nối sau commit | Retry cùng K lấy lại đúng order ID |
| Crash sau external side effect | Provider thành công nhưng API timeout | Không thu tiền lần hai; đối soát |
| Lease hết hạn | A chậm, B nhận lease mới | Fencing/provider reference bảo vệ tác dụng |
| Store idempotency không sẵn sàng | Ngắt kết nối DB/Redis | Không xử lý thiếu kiểm soát |
| TTL đã hết | Retry lại một key cũ | Theo hợp đồng; cần biết rủi ro tái thực thi |
| Payload đổi thứ tự khóa JSON | P và P' tương đương về object | Fingerprint theo canonicalization đã công bố |
| Payload đổi giá trị nghiệp vụ | `quantity` 2 → 3 | Bị báo mismatch |
| Precondition `If-Match` | Retry sau khi lần đầu đổi version | Trả replay, không xử lý lại như request mới |
| Quyền bị thu hồi | Caller retry sau revoke | Không lộ response ngoài quyền hiện tại |
| Hai key khác nhau, cùng resource | A và B cập nhật version cũ | Concurrency control ngăn lost update |
| Quá tải retry | Nhiều client nhận `409`/`429` | Có backoff và giới hạn kết nối |
| Lỗi validation | Body sai schema với K | Chính sách lưu/bỏ record đúng, không side effect |

### 17.1. Kiểm thử đối soát dữ liệu, không chỉ status code

Sau test đồng thời, phải kiểm tra:

1. Có bao nhiêu bản ghi đơn/thanh toán thực tế được tạo?
2. Đã trừ tồn kho hoặc ghi sổ kế toán bao nhiêu lần?
3. Có bao nhiêu event/outbox message được phát?
4. Có lời gọi downstream nào tạo hai side effect hay không?
5. `idempotency_requests` có trạng thái và fingerprint nào?
6. Response replay có đúng cùng resource ID và giá trị đã chốt không?
7. Có thể phục hồi tất cả trạng thái còn `PROCESSING/UNKNOWN` không?

Một test chỉ thấy “A trả 201, B trả 409” **chưa đủ**: có thể B đã tạo tác dụng phụ trước khi trả lỗi. Phải xác minh side effect trong hệ thống nguồn sự thật và các downstream liên quan.

## 18. Lỗi thiết kế thường gặp

**Chỉ SELECT xem key đã có chưa rồi mới thực thi.** Hai request đồng thời đều có thể thấy “chưa có”; cần atomic claim/unique constraint trước side effect.

**Ghi idempotency record sau khi gọi payment provider.** Lỗi timeout/crash có thể làm mất record dù tiền đã được thu. Dùng reference/idempotency ở downstream và cơ chế đối soát.

**Chỉ lock trong bộ nhớ một instance.** Các instance khác vẫn thực thi cùng key; cần kho điều phối có tính nguyên tử phù hợp.

**Thấy key trùng là phát lại bất kể payload.** Có thể khiến client tưởng yêu cầu khác đã được áp dụng; cần fingerprint và mismatch policy.

**Thấy `409` là đổi sang key mới.** Việc này phá bảo vệ retry của cùng ý định; chờ/backoff và giữ key cũ.

**Xóa key khi processing quá lâu.** Worker cũ có thể vẫn chạy; cần trạng thái unknown/reconciliation và policy lease/fencing.

**Cho rằng unique DB key bảo vệ cả cổng thanh toán.** Unique constraint chỉ chi phối dữ liệu cục bộ; cần idempotency/đối soát tại provider.

**Coi mọi `500` là chưa làm gì.** Side effect có thể đã commit; không retry bằng key mới thiếu kiểm tra.

**Coi idempotency giải quyết mọi concurrency bug.** Hai key khác nhau vẫn có thể đua trên cùng tài nguyên; cần version, constraint và transaction.

**Dùng key như token truy cập kết quả.** Phải xác thực, phân quyền và giới hạn tenant trước replay.

**Không công bố TTL.** Client không biết retry cùng key sau một ngày có còn được bảo vệ không.

## 19. Bài tập tình huống: thanh toán đồng thời

Giả sử hệ thống có endpoint `POST /v1/payments`. Client muốn thanh toán đơn `ord_500` số tiền 450.000 VND, tạo key `pay-ord500-attempt1` rồi gửi request. Hai kết nối cùng gửi K/P; một kết nối bị timeout sau khi provider có thể đã thu tiền.

Đề bài:

1. Có nên gọi provider ở cả hai request vì cả hai đều đã xác thực đúng?
2. Nếu server thấy K nhưng request thứ hai sửa amount thành 500.000 VND, cần xử lý thế nào?
3. Khi timeout mà provider chưa trả kết quả, có nên xóa K để cho client retry?
4. Làm thế nào phát hiện payment thật đã tồn tại?
5. Sau 24 giờ nếu record K hết hạn, có bảo đảm request cũ không tạo giao dịch mới?

**Hướng giải:**

1. Không. Claim K phải được phân xử nguyên tử; chỉ một luồng sở hữu quyền xử lý ý định.
2. Từ chối mismatch; amount là trường phải tham gia fingerprint.
3. Không xóa bừa. Giữ trạng thái không rõ và đối soát trước khi cho chạy tiếp.
4. Dùng business reference duy nhất và API kiểm tra trạng thái/idempotency của provider khi hỗ trợ, cộng cơ chế ghi nhận bền vững ở hệ thống mình.
5. Không có bảo đảm tự động. Cần chính sách TTL được công bố và định danh nghiệp vụ bền vững hơn nếu nguy cơ thanh toán trùng kéo dài.

Bài tập cho thấy idempotency là **hợp đồng về ý định và cơ chế xử lý**, không phải một trường header thuần túy.

## 20. Checklist khi thiết kế xử lý cùng idempotency key

- [ ] Đã xác định operation nào cần idempotency key và thế nào là một **ý định thao tác**.
- [ ] Key có định dạng, độ dài, cách sinh, scope và TTL được công bố.
- [ ] Scope ràng buộc tenant/client/operation từ danh tính đáng tin, không dựa input tự khai.
- [ ] Có fingerprint đủ các tham số ảnh hưởng nghiệp vụ và canonicalization rõ ràng.
- [ ] Cùng key nhưng payload khác bị từ chối; không thực thi như ý định mới.
- [ ] Có atomic claim hoặc unique constraint **trước** tác dụng phụ.
- [ ] Nhiều instance cùng sử dụng kho điều phối/kết quả nhất quán.
- [ ] Request trùng `PROCESSING` không chạy song song; có timeout và phản hồi in-progress rõ ràng.
- [ ] Request trùng `COMPLETED` nhận kết quả đã chốt theo chính sách replay.
- [ ] Việc ghi nghiệp vụ và chốt record được atomic khi dùng chung DB; không có cửa sổ mất kết quả sau commit.
- [ ] Tác dụng ngoài DB có outbox/reference/idempotency ở đích và đường đối soát.
- [ ] Lease/timeout/crash không làm hai worker gây side effect trùng; có fencing khi cần.
- [ ] Client giữ nguyên key/payload khi retry, dùng backoff/jitter và biết khi nào phải dừng.
- [ ] Lỗi `409`/`422`/`429`/`503` có ngữ nghĩa và cấu trúc ổn định.
- [ ] Chính sách lưu/replay lỗi cuối và xử lý kết quả chưa rõ được công bố.
- [ ] Replay vẫn đi qua authentication/authorization và không làm lộ dữ liệu khác tenant.
- [ ] Đã đánh giá TTL, quota store, cleanup và ảnh hưởng quyền riêng tư.
- [ ] Hai ý định khác key cập nhật cùng resource có concurrency control riêng (ETag/version/transaction).
- [ ] Có test race đồng thời thật và kiểm tra số **side effect thực tế**, không chỉ mã HTTP.
- [ ] Có metric: claim thắng, duplicate, mismatch, processing timeout, replay, unknown, reconciliation.

**Kết luận:** Khi hai request dùng cùng idempotency key đến đồng thời, hệ thống phải **xác định đúng cùng ý định, phân xử quyền thực thi nguyên tử và không để request thua cuộc gây tác dụng phụ**. Khi thao tác đã hoàn tất, server cần phát lại kết quả theo hợp đồng; khi trạng thái chưa rõ, cần đối soát thay vì chạy lại tùy tiện. Thiết kế này chỉ đáng tin khi được nối với transaction, kiểm soát đồng thời, bảo vệ downstream và cơ chế khôi phục thực tế.

### Tài liệu tham khảo

- **RFC 9110 — HTTP Semantics**: ngữ nghĩa phương thức lũy đẳng, `409 Conflict`, `422 Unprocessable Content`, `202 Accepted` và `Retry-After`. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs**: cấu trúc phản hồi lỗi `application/problem+json`. https://www.rfc-editor.org/rfc/rfc9457
- **RFC 9111 — HTTP Caching**: cần phân biệt replay ứng dụng với HTTP cache thông thường. https://www.rfc-editor.org/rfc/rfc9111
- **RFC 7232 — HTTP Conditional Requests** và các cập nhật trong RFC 9110: điều kiện cập nhật/ETag không thay thế idempotency key. https://www.rfc-editor.org/rfc/rfc7232
- **PostgreSQL — INSERT / ON CONFLICT**: atomic uniqueness và hành vi conflict của transaction trong PostgreSQL. https://www.postgresql.org/docs/current/sql-insert.html
- **OWASP API Security Top 10 (2023) — API4: Unrestricted Resource Consumption**: quota/rate limit và bảo vệ tài nguyên khi xử lý retry. https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/
