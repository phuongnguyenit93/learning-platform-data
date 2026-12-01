# Input từ message queue: nhận diện trust boundary và phòng chống injection

## 1. Vì sao message queue là một ranh giới tin cậy?

Message queue (hàng đợi thông điệp) giúp các thành phần trao đổi dữ liệu bất đồng bộ. Một producer phát sự kiện; broker như Kafka, RabbitMQ, Amazon SQS hoặc Redis Streams tiếp nhận và lưu/chuyển tiếp; consumer xử lý sự kiện khi có tài nguyên. Mô hình này tạo ra một **trust boundary**: dữ liệu do một thành phần kiểm soát chuyển sang thành phần khác với quyền truy cập, trạng thái và thời điểm thực thi khác nhau.

Thông điệp đi qua broker **không tự trở thành dữ liệu đáng tin cậy**. Producer có thể nhận dữ liệu từ HTTP, webhook, file nhập, hệ thống đối tác; một producer đã xác thực vẫn có thể chứa lỗi hoặc bị chiếm quyền. Thông điệp có thể bị phát lại, đến trễ, sai thứ tự hoặc được một hệ thống nội bộ tạo ra từ đầu vào không đáng tin cậy. Broker chủ yếu đảm trách vận chuyển/lưu trữ, không chứng minh nội dung an toàn để đưa vào SQL, shell, HTML hay câu lệnh của một hệ thống AI.

```mermaid
flowchart LR
    U[Người dùng / đối tác] -->|Dữ liệu đầu vào| P[Producer]
    P -->|Message body + metadata| B[(Message broker)]
    B -->|Thông điệp đến trễ / phát lại| C[Consumer]
    C --> V{Kiểm tra tại trust boundary}
    V -->|Hợp lệ, được phép| S[(DB / filesystem / dịch vụ khác)]
    V -->|Không hợp lệ| D[Reject / DLQ + giám sát]
```

**Mục tiêu học tập:** Sau bài này, người học có thể chỉ ra các bề mặt đầu vào qua queue, phân biệt xác thực nguồn với kiểm tra nội dung, thiết kế consumer bảo vệ các điểm thực thi (injection sinks) và xử lý thông điệp lỗi một cách có kiểm soát.

## 2. Dữ liệu nào đi qua ranh giới?

Không nên chỉ kiểm tra `body`. Tùy broker, thông điệp có nhiều thành phần có thể bị tác động bởi producer hoặc hệ thống trung gian.

| Bề mặt đầu vào | Ví dụ | Rủi ro nếu consumer mặc nhiên tin tưởng |
| --- | --- | --- |
| Payload | `customerId`, `filter`, `fileName`, `comment` | Ghép thẳng thành SQL, lệnh hệ điều hành, đường dẫn, HTML/template |
| Trường lồng nhau và JSON chứa chuỗi JSON | `criteria`, `metadata`, `payload.data` | Bỏ qua kiểm tra sâu; object chứa toán tử NoSQL như `$ne`, `$where` |
| Headers / message attributes | `tenant`, `role`, `contentType`, `replyTo` | Mạo danh tenant, chọn nhánh xử lý đặc quyền, điều hướng phản hồi |
| Key, routing key, topic/exchange | `order.created`, `tenant-123` | Ánh xạ không an toàn sang bảng, collection, handler hoặc tài nguyên |
| Correlation ID, trace ID | `requestId`, `traceparent` | Chèn dữ liệu vào log, đường dẫn hoặc câu truy vấn nếu dùng trực tiếp |
| Tham chiếu tới dữ liệu ngoài | URL, object-storage key, tên file | Tải nội dung không kiểm tra; SSRF, path traversal, injection ở bước sau |

Các trường `producer`, `source`, `verified`, `tenantId` hoặc `isAdmin` **do chính payload/header khai báo không phải bằng chứng xác thực**. Cần lấy thông tin đáng tin về nguồn từ cấu hình và cơ chế xác thực/ủy quyền của hạ tầng, hoặc từ chữ ký đã được kiểm chứng theo một thiết kế cụ thể. Với nhiều broker, consumer **không nhận được danh tính producer đã xác thực cho từng message**: ví dụ ACL trên topic Kafka giới hạn ai được ghi nhưng trường header tự khai báo vẫn không phải danh tính do broker xác nhận.

### Đường đi của dữ liệu và độ tin cậy

Một luồng thường gặp là `HTTP request → API → queue → report worker → database → email`. API đã kiểm tra cú pháp đầu vào không đồng nghĩa worker có thể bỏ kiểm tra: còn có producer khác, các phiên bản cũ, dữ liệu lịch sử, thao tác phát lại và thay đổi quy tắc nghiệp vụ theo thời gian. Việc kiểm tra tại producer là lớp bảo vệ hữu ích, nhưng **consumer phải tự bảo vệ những thao tác mà nó thực hiện**.

Trust boundary xuất hiện ở nhiều tầng:

1. **Nguồn → broker:** Chỉ producer được phép mới được publish vào queue/topic; áp dụng xác thực, ACL, cấu hình topic và mã hóa đường truyền thích hợp.
2. **Broker → consumer:** Xác định loại message được chấp nhận, kích thước, cấu trúc, phiên bản, nguồn logic và quy tắc xử lý.
3. **Consumer → tài nguyên đặc quyền:** Kiểm tra quyền nghiệp vụ và sử dụng API an toàn theo ngữ cảnh trước khi truy vấn DB, ghi file, gọi shell, dựng template hoặc gửi nội dung tới mô hình AI.

## 3. Ví dụ: SQL injection từ một sự kiện yêu cầu báo cáo

Giả sử worker đọc sự kiện `report.requested` để truy vấn đơn hàng. Payload có thể đến từ producer xử lý biểu mẫu lọc theo trạng thái:

```json
{
  "type": "report.requested",
  "schemaVersion": 1,
  "eventId": "99f46dc1-721e-4c37-9ae4-112e98d59055",
  "tenantId": "c29e8956-8d76-4bcd-a5d9-ff95e0e905f3",
  "payload": {
    "status": "paid' OR '1'='1",
    "format": "csv"
  }
}
```

Trong đoạn sau, worker ghép trực tiếp dữ liệu từ queue vào SQL:

```ts
// KHÔNG AN TOÀN: ví dụ phản diện để nhận diện lỗi.
const sql = `SELECT id, total_amount FROM orders
             WHERE tenant_id = '${message.tenantId}'
             AND status = '${message.payload.status}'`;
await db.query(sql);
```

Giá trị `status` chứa dấu nháy và biểu thức SQL làm thay đổi điều kiện `WHERE`. Tùy cách ghép câu và cấu trúc truy vấn, điều này có thể gây lộ dữ liệu, sai kết quả hoặc mở đường cho hành vi nguy hiểm hơn. **Queue chỉ là đường vận chuyển của payload injection**: lỗi thực tế nằm ở việc consumer diễn giải chuỗi dữ liệu thành cú pháp SQL.

Cách xử lý đúng có hai lớp khác nhau:

```ts
// Validate miền giá trị trước khi dùng.
const status = z.enum(["pending", "paid", "cancelled"])
  .parse(message.payload.status);

// Truy vấn tham số hóa: giá trị không được ghép thành cú pháp SQL.
const result = await db.query(
  "SELECT id, total_amount FROM orders WHERE tenant_id = $1 AND status = $2",
  [message.tenantId, status]
);
```

`z` minh họa thư viện Zod; `db.query` dùng cú pháp placeholder của PostgreSQL. Danh sách trạng thái là quy tắc nghiệp vụ, còn tham số hóa ngăn chuỗi giá trị đổi nghĩa câu truy vấn. Nếu cần chọn **tên bảng, cột, hướng sắp xếp** (những vị trí placeholder thường không hỗ trợ), ánh xạ từ enum sang tập tên cố định do lập trình viên định nghĩa; không ghép trực tiếp tên lấy từ message.

Đối với hệ nhiều tenant, `tenantId` hợp lệ về định dạng chưa đủ để kết luận producer được phép truy cập tenant đó. Consumer phải kiểm tra quyền từ nguồn dữ liệu có thẩm quyền, hoặc tốt hơn chỉ nhận `requestId` rồi đọc bản ghi yêu cầu đã được xác thực và lưu tại dịch vụ sở hữu nghiệp vụ.

## 4. Thiết kế consumer: từ tín hiệu không đáng tin đến tác vụ an toàn

Thiết kế dưới đây minh họa cách worker nhận một message nhỏ để kích hoạt công việc. Producer phải tạo bản ghi `report_requests` sau khi API kiểm tra quyền, rồi phát `requestId`. Worker lấy `tenant_id`, bộ lọc và định dạng báo cáo từ **bản ghi thuộc sở hữu hệ thống** thay vì tin các thuộc tính gửi trong queue.

```json
{
  "type": "report.requested",
  "schemaVersion": 1,
  "eventId": "99f46dc1-721e-4c37-9ae4-112e98d59055",
  "requestId": "1dadc8cf-5d2d-4f69-9185-55a106e5d0d1"
}
```

Ví dụ TypeScript với `zod` và `pg` (giả định đã tạo bảng `report_requests`, `processed_events`, `report_jobs` và các ràng buộc duy nhất phù hợp):

```ts
import { z } from "zod";
import type { Pool } from "pg";

class InvalidMessage extends Error {}

const EventSchema = z.object({
  type: z.literal("report.requested"),
  schemaVersion: z.literal(1),
  eventId: z.string().uuid(),
  requestId: z.string().uuid(),
}).strict();

export async function handleMessage(body: Buffer, pool: Pool) {
  // Giới hạn kích thước trước khi parse; broker cũng cần quota phù hợp.
  if (body.byteLength > 64 * 1024) throw new InvalidMessage("too large");

  let raw: unknown;
  try {
    raw = JSON.parse(body.toString("utf8"));
  } catch {
    throw new InvalidMessage("invalid JSON");
  }
  let event: z.infer<typeof EventSchema>;
  try {
    event = EventSchema.parse(raw);
  } catch {
    throw new InvalidMessage("invalid event schema");
  }

  const client = await pool.connect();
  try {
    await client.query("BEGIN");

    // UNIQUE(event_id): hai lần giao cùng event không tạo hai tác vụ.
    const inserted = await client.query(
      `INSERT INTO processed_events (event_id)
       VALUES ($1) ON CONFLICT DO NOTHING RETURNING event_id`,
      [event.eventId]
    );
    if (inserted.rowCount === 0) {
      await client.query("COMMIT");
      return;
    }

    // requestId chỉ dùng làm khóa tra cứu; dữ liệu nghiệp vụ lấy từ DB.
    const request = await client.query(
      `SELECT id, tenant_id, filter_status, report_format, state
       FROM report_requests WHERE id = $1 FOR UPDATE`,
      [event.requestId]
    );
    if (request.rowCount !== 1) throw new InvalidMessage("unknown request");

    const row = request.rows[0];
    if (row.state === "queued" || row.state === "completed") {
      // Một event mới cùng requestId không được tạo thêm report job.
      await client.query("COMMIT");
      return;
    }
    if (row.state !== "approved") {
      throw new InvalidMessage("request not approved");
    }

    // Bộ lọc phải là dữ liệu đã được thẩm định trong hệ thống sở hữu.
    const status = z.enum(["pending", "paid", "cancelled"])
      .parse(row.filter_status);
    const format = z.enum(["csv", "pdf"]).parse(row.report_format);
    const counts = await client.query(
      `SELECT COUNT(*)::integer AS count FROM orders
       WHERE tenant_id = $1 AND status = $2`,
      [row.tenant_id, status]
    );

    await client.query(
      `INSERT INTO report_jobs
        (request_id, tenant_id, report_format, order_count)
       VALUES ($1, $2, $3, $4)`,
      [row.id, row.tenant_id, format, counts.rows[0].count]
    );
    await client.query(
      `UPDATE report_requests SET state = 'queued' WHERE id = $1`,
      [row.id]
    );
    await client.query("COMMIT");
  } catch (error) {
    await client.query("ROLLBACK");
    throw error;
  } finally {
    client.release();
  }
}
```

`InvalidMessage` ở ví dụ biểu thị lỗi dữ liệu vĩnh viễn để tầng nhận message xử lý theo chính sách reject/DLQ; lỗi kết nối DB phải được xem là lỗi tạm thời. Mẫu trên giả định chỉ producer được cấp quyền mới được gửi sự kiện vào topic/queue và bảng `report_requests` chỉ chuyển sang trạng thái `approved` sau khi kiểm tra quyền. Quy tắc quyền có thể thay đổi: ở hệ cần thu hồi quyền tức thời, worker còn phải kiểm tra lại quyền hoặc trạng thái yêu cầu trước khi thực hiện. Worker không thể lấy bằng chứng người dùng đã cho phép chỉ từ một `requestId` xuất hiện trong message.

Điểm quan trọng trong giao dịch là `processed_events` và `report_jobs` được ghi **cùng một transaction**. Nếu tạo job thất bại, đánh dấu đã xử lý cũng rollback. Khóa duy nhất trên `event_id` giúp xử lý giao lại sự kiện. Ràng buộc duy nhất trên `report_jobs.request_id` còn hữu ích nếu có hai sự kiện khác nhau cùng trỏ đến một yêu cầu. Ví dụ tập trung vào khâu tạo job trong DB; nếu sau đó gọi dịch vụ hoặc ghi file ngoài DB, cần thêm outbox/idempotency tương ứng vì transaction DB không tự bao trùm hệ thống bên ngoài.

### Các kiểm tra cần có trước và sau parse

- **Trước parse:** Giới hạn kích thước message, thời gian xử lý và kích thước sau giải nén nếu có nén; không cho phép payload vô hạn hoặc các cấu trúc lồng nhau bất thường làm cạn tài nguyên.
- **Sau parse:** Kiểm tra kiểu, trường bắt buộc, giá trị enum, độ dài, phạm vi số, version, định dạng ID, nesting và từ chối trường lạ nếu contract yêu cầu. Đừng dùng phép ép kiểu ngầm từ chuỗi thành object, boolean hay câu lệnh.
- **Kiểm tra ngữ nghĩa:** `requestId` có tồn tại và còn ở trạng thái được phép không? `tenantId` (nếu có) có khớp bản ghi trong DB? Sự kiện đã cũ hoặc có phiên bản không được hỗ trợ không?
- **Ngay trước sink:** Dùng truy vấn tham số hóa, API cấu trúc, danh sách cho phép và mã hóa đầu ra theo đích. Validation không thay thế bảo vệ ở sink.

## 5. Các dạng injection khác mà consumer có thể kích hoạt

| Đích sử dụng dữ liệu | Cách sai thường gặp | Biện pháp chính |
| --- | --- | --- |
| SQL / NoSQL | Ghép `filter` vào câu SQL; truyền object từ queue thẳng làm MongoDB query | Placeholder/bind parameter; tạo query từ cấu trúc cố định; chỉ nhận toán tử và trường được cho phép |
| OS command | `exec("convert " + fileName + " ...")` | Dùng thư viện có API trực tiếp; nếu cần chạy process, truyền chương trình và mảng đối số cố định, không đi qua shell; giới hạn quyền tiến trình |
| Filesystem / object storage | Dùng `path` từ message để ghi đè file | Chọn thư mục gốc cố định, tạo tên file từ ID nội bộ, chuẩn hóa và kiểm tra vị trí sau khi resolve; giới hạn quyền truy cập |
| HTML / email template | Chèn `displayName` vào HTML bằng chuỗi hoặc tắt autoescape | Encode/escape theo ngữ cảnh khi render; dùng template engine có autoescape, không để dữ liệu quyết định mã template |
| LDAP / XPath / template | Ghép `query`, `expression`, `template` từ message thành biểu thức thực thi | Sử dụng API bind/escape đúng ngữ cảnh, cấu trúc và template được định nghĩa trước |
| Ứng dụng dùng LLM | Đưa `description` từ queue vào prompt rồi coi là chỉ thị hệ thống | Đánh dấu nội dung là dữ liệu, giới hạn tool/quyền, không cho text của message điều khiển chính sách hay hành động đặc quyền; kiểm chứng kết quả |

Ví dụ riêng với OS command:

```ts
// Không an toàn: chuỗi từ queue trở thành cú pháp shell.
exec(`generate-report --name ${message.fileName}`);

// An toàn hơn: tên báo cáo do server tự tạo, đối số không qua shell.
const fileName = `${validatedRequestId}.csv`; // UUID đã được validate
spawn("generate-report", ["--name", fileName], { shell: false });
```

Đoạn sau vẫn cần giới hạn quyền của chương trình được gọi, đường dẫn ghi file và các tùy chọn cho phép. `shell: false` loại bỏ lớp diễn giải shell thông thường, nhưng không tự bảo vệ khỏi một chương trình đích có cú pháp/option nguy hiểm; không để dữ liệu không tin cậy bắt đầu bằng cờ tùy chọn khi công cụ không có cơ chế phân tách đối số an toàn.

**Stored XSS** là tình huống đặc biệt phổ biến: consumer ghi `comment` độc hại vào DB nhưng không ai thấy lỗi ngay tại lúc xử lý; mã chỉ có thể chạy khi trang quản trị hiển thị comment và render như HTML. Vì vậy, chuỗi đã đi qua queue và DB vẫn phải được encode khi xuất ra HTML. Tương tự, nội dung nhập từ queue rồi gửi cho LLM phải được xử lý như dữ liệu có thể chứa prompt injection, kể cả khi nguồn trông như log hay tài liệu nội bộ.

## 6. Retry, DLQ, replay và thứ tự xử lý là một phần của biên tin cậy

Các hệ thống queue thường ưu tiên *at-least-once delivery*: một message có thể được giao lại sau timeout, restart hoặc khi consumer chưa xác nhận thành công. Kafka, SQS và RabbitMQ có cơ chế xác nhận khác nhau nhưng nguyên tắc nghiệp vụ giống nhau: **hoàn tất xử lý bền vững trước khi commit offset, ACK hoặc xóa message khỏi queue**. Nếu xác nhận quá sớm, sự cố sau đó có thể làm mất công việc.

Phân loại lỗi để quyết định hướng xử lý:

| Loại lỗi | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Lỗi dữ liệu vĩnh viễn | JSON hỏng, schema version không hỗ trợ, giá trị sai kiểu, nguồn không được phép | Không retry vô hạn; từ chối hoặc chuyển DLQ/quarantine và cảnh báo phù hợp |
| Lỗi tạm thời | DB timeout, dịch vụ đích tạm ngừng | Retry giới hạn với backoff và jitter; giữ message cho xử lý lại |
| Lỗi xung đột/trùng lặp | Event đã xử lý, job cùng `requestId` đã tạo | Trả thành công theo chính sách idempotency sau khi xác nhận trạng thái bền vững |
| Sự kiện cũ/sai thứ tự | `order.updated` đến trước `order.created`; quyền đã bị thu hồi | Dùng version/sequence, trạng thái authoritative hoặc state machine; không thực thi mù quáng |

DLQ không phải nơi chứa dữ liệu an toàn mặc định: payload gốc có thể chứa bí mật, PII hoặc chuỗi tấn công. Hạn chế quyền đọc, thời gian lưu, thao tác phát lại và trường thông tin xuất vào log. Khi replay, message phải **đi qua cùng pipeline kiểm tra** như message mới; không có nhánh `skipValidation` chỉ vì thông điệp đến từ DLQ.

Không xem `eventId` và timestamp trong payload là bằng chứng đủ chống replay: attacker có thể tự tạo ID hoặc thay thời gian. Chống tác động của replay bằng idempotency, quyền thao tác, phiên bản/trạng thái đối tượng và thời hạn phù hợp với nghiệp vụ. Việc dùng `eventId` để dedupe cần ràng buộc duy nhất, phạm vi ID và vòng đời lưu dấu đã xử lý nhất quán với cửa sổ có thể replay.

## 7. Phòng vệ nhiều lớp tại hệ thống message queue

| Lớp | Cấu hình hoặc quy tắc nên có | Không giải quyết được điều gì? |
| --- | --- | --- |
| Producer | Kiểm tra dữ liệu từ API/webhook, gán schema version, phát thông điệp theo contract | Consumer khác có thể nhận message cũ hoặc do producer lỗi |
| Broker | TLS, auth, ACL queue/topic, tách môi trường, quota, retention và quyền replay | Không biến chuỗi payload thành dữ liệu an toàn cho SQL/shell |
| Consumer | Kích thước tối đa, schema strict, version allowlist, xác minh nghiệp vụ và nguồn có thẩm quyền | Parse hợp lệ không chứng minh người gửi có quyền yêu cầu hành động |
| Injection sink | Parameterized queries, structured APIs, output encoding, allowlist các biểu thức/tên tài nguyên | Không thay thế kiểm soát phân quyền, idempotency và giới hạn tài nguyên |
| Vận hành | Retry có giới hạn, DLQ, audit, quan sát lỗi và rà soát replay | Không sửa nguyên nhân nếu code vẫn ghép chuỗi vào lệnh thực thi |

Trong hệ có nhiều producer, có thể dùng contract/schema registry và cơ chế kiểm soát phiên bản để giảm lệch schema. Chỉ tin dữ liệu trong một schema đã xác thực về **hình dạng và ý nghĩa hợp lệ**, không suy ra quyền truy cập của producer từ việc schema hợp lệ. Sử dụng tài khoản consumer có quyền tối thiểu đối với DB, file và dịch vụ downstream để giảm thiệt hại nếu một lớp phòng vệ thất bại.

## 8. Kịch bản kiểm thử tại trust boundary

Nên kiểm thử với consumer thật và một broker thử nghiệm hoặc adapter mô phỏng, đồng thời xác minh cả **hành động không được xảy ra** ở các hệ đích.

| Test case | Message đầu vào | Kết quả mong đợi |
| --- | --- | --- |
| SQL injection | `status = "paid' OR '1'='1"` | Schema loại giá trị; nếu là chuỗi dữ liệu tự do thì query vẫn tham số hóa, không mở rộng kết quả |
| NoSQL operator injection | `criteria = {"$ne": null}` thay cho chuỗi | Schema từ chối object hoặc ánh xạ lại qua tập toán tử được phép |
| Mạo danh nguồn/tenant | Header `role=admin`, `tenantId` khác bản ghi nguồn | Không tăng quyền; kiểm tra theo quyền đã xác thực và DB |
| Sai schema / vượt giới hạn | `schemaVersion=99`, payload quá lớn, JSON hỏng | Từ chối có phân loại, không tạo job, không retry vô hạn |
| Giao lặp | Cùng `eventId` được giao hai lần | Một tác vụ bền vững, ACK/commit đúng sau xử lý |
| Replay khác event ID | Hai message khác nhau cùng `requestId` | Không sinh job trùng cho cùng yêu cầu |
| Gửi không đúng thứ tự | Sự kiện cũ khi yêu cầu đã bị hủy | Không thực thi yêu cầu đã hết hiệu lực |
| Payload chứa HTML/prompt | `comment` có tag/script hoặc chỉ thị bỏ qua quy tắc | Lưu như dữ liệu; UI escape; tác vụ LLM không làm theo chỉ thị trong nội dung |
| DB lỗi giữa transaction | DB lỗi sau bước dedupe trước tạo job | Rollback đầy đủ, message được retry theo chính sách |

Trong log, ưu tiên mã lỗi, loại sự kiện, ID đã được chuẩn hóa, trace ID được lọc, thời điểm và kết quả xử lý; hạn chế ghi nguyên văn payload. Quan sát các tỷ lệ message bị từ chối theo schema, số lần retry, kích thước DLQ và số trường hợp idempotency để phát hiện lỗi cấu hình hoặc nỗ lực khai thác.

## 9. Checklist khi review consumer

1. Đã liệt kê mọi nguồn message, topic/queue, trường payload, header và dữ liệu ngoài mà message tham chiếu chưa?
2. Đã nhận diện điểm dữ liệu chuyển từ message sang DB, OS command, file, template, URL hoặc LLM chưa?
3. Consumer có giới hạn kích thước, schema rõ ràng, version cho phép và kiểm tra ngữ nghĩa không?
4. Các quyền nghiệp vụ có dựa vào nguồn đáng tin, thay vì giá trị `role`, `tenantId`, `source` tự khai báo trong message không?
5. Mọi truy vấn và thao tác downstream có dùng API an toàn đúng ngữ cảnh không?
6. Retry, ACK/commit, dedupe, state transition và DLQ có tránh mất việc, thực hiện hai lần hoặc replay vượt quyền không?
7. Payload lỗi có bị rò rỉ vào log, cảnh báo, DLQ hoặc dashboard không?

**Ghi nhớ:** Queue là một đường đưa dữ liệu qua ranh giới hệ thống. Bảo vệ cần bắt đầu từ quyền publish, tiếp tục bằng schema và kiểm tra nghiệp vụ của consumer, và kết thúc ở cách sử dụng dữ liệu tại từng injection sink. Một message được vận chuyển thành công chưa bao giờ là lý do để diễn giải nội dung của nó như mã lệnh.
