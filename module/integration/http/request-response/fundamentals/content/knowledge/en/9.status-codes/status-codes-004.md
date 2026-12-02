# 202 Accepted: được tiếp nhận nhưng chưa xác nhận hoàn tất công việc

Trong HTTP, một request có thể **được server chấp nhận để xử lý** nhưng việc xử lý vẫn còn ở phía trước. Khi đó, mã trạng thái **`202 Accepted`** cho client biết rằng request đã được nhận để xử lý, **chưa được xử lý xong**, và kết quả cuối cùng **có thể thành công hoặc thất bại**. Đây là một trạng thái thuộc nhóm **`2xx` (Successful)**, nhưng chữ “thành công” ở đây chỉ mô tả **việc chấp nhận request tại thời điểm phản hồi**, không cam kết nhiệm vụ đã hoàn tất.

Chủ đề thuộc chương **Mã trạng thái** trong kiến thức nền tảng HTTP request–response. Để hiểu `202` chính xác, cần đọc đồng thời **URL, method, status code, request/response headers, body, phiên bản HTTP và kết nối**. Đặc biệt, `202` thường xuất hiện trong hệ thống xử lý bất đồng bộ: tạo báo cáo lớn, chuyển mã video, xử lý dữ liệu hàng loạt, nhập tệp hoặc thực hiện quy trình nhiều bước.

> **Ghi nhớ trước tiên:** `202 Accepted` có nghĩa **“Đã nhận yêu cầu xử lý, kết quả chưa được xác nhận”**, không phải “Tác vụ đã hoàn thành” và cũng không phải “Chắc chắn tác vụ sẽ thành công”.

## 1. Ngữ nghĩa chuẩn của `202 Accepted`

Theo ngữ nghĩa HTTP (RFC 9110), `202` biểu thị request đã được **accepted for processing**, nhưng quá trình xử lý **chưa hoàn tất**. Request có thể cuối cùng được thực thi hoặc **không được thực thi**; trong quá trình xử lý sau này, hệ thống vẫn có thể quyết định không thực hiện tác vụ.

Một response `202` có thể trông như sau:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json; charset=utf-8
Location: /api/operations/job-742
Cache-Control: no-store

{
  "operationId": "job-742",
  "state": "queued",
  "statusUrl": "/api/operations/job-742"
}
```

Ở đây, chỉ riêng **status code `202`** đã xác nhận rằng server chấp nhận request để xử lý; các trường JSON và header `Location` **là hợp đồng do API minh họa lựa chọn**, không phải trường bắt buộc trong mọi response `202`.

Các hệ quả quan trọng:

- **Không có kết quả nghiệp vụ cuối:** một bản xuất báo cáo có thể chưa tồn tại, dù server vừa trả `202`.
- **Có thể thất bại về sau:** hàng đợi có thể đầy, tiến trình nền có thể lỗi, dữ liệu có thể vi phạm quy tắc ở bước xử lý sau, hoặc người dùng có thể hủy tác vụ.
- **Không tự có cơ chế thông báo cuối:** HTTP không định nghĩa sẵn một cách để server “gửi lại mã cuối” cho **cùng request** sau khi response `202` đã kết thúc. Client cần giao thức theo dõi riêng: polling, webhook, SSE, WebSocket hoặc cơ chế tương đương theo hợp đồng API.
- **`202` có thể chứa body:** `202` không cấm body; body nên mô tả tình trạng hiện tại và cho biết cách kiểm tra tiến trình nếu server có hỗ trợ.
- **Không phải redirect:** ngay cả khi response có `Location`, client không mặc định tự đi theo như với `301`, `302` hay `303`.

### Vì sao vẫn thuộc nhóm `2xx`?

Trong nhóm `2xx`, “thành công” có nhiều dạng. `200 OK` thường báo việc thực hiện request đã thành công theo method; `201 Created` báo một hoặc nhiều tài nguyên đã được tạo; `204 No Content` báo thực hiện thành công mà không gửi body; **`202 Accepted` chỉ báo server đã chấp nhận việc xử lý**. Mã trạng thái diễn đạt **giai đoạn xử lý của request**, không phải lời hứa rằng một nghiệp vụ bất đồng bộ đã hoàn thành.

## 2. Ví dụ thực tế: yêu cầu xuất báo cáo lớn

Giả sử người dùng bấm **Xuất báo cáo 12 tháng**. Việc tổng hợp hàng triệu bản ghi có thể mất hàng phút. Nếu server bắt client giữ nguyên kết nối HTTP đến khi xong, có thể phát sinh timeout ở trình duyệt, proxy hoặc load balancer. Một cách thiết kế là **tách nhận yêu cầu và thực thi công việc**.

### Bước 1 — Client gửi request tạo yêu cầu xuất

```http
POST /api/report-exports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json

{
  "report": "sales",
  "from": "2026-01-01",
  "to": "2026-12-31",
  "format": "csv"
}
```

`POST` phù hợp vì client yêu cầu server bắt đầu một công việc với tham số trong body. Header `Content-Type` nói client **gửi JSON**; `Accept` nói client muốn **nhận JSON** nếu server có biểu diễn phù hợp.

### Bước 2 — Server chấp nhận request, trả `202` sớm

```http
HTTP/1.1 202 Accepted
Location: /api/operations/exp-742
Content-Type: application/json; charset=utf-8
Cache-Control: no-store

{
  "operationId": "exp-742",
  "state": "queued",
  "statusUrl": "/api/operations/exp-742",
  "message": "Yêu cầu đã được tiếp nhận để xử lý."
}
```

Server đã tạo bản ghi hoặc thông tin theo dõi công việc theo thiết kế API; **tệp CSV cuối cùng chưa chắc đã tồn tại**. Trong ví dụ này, `Location` chỉ tài nguyên theo dõi tác vụ, còn `statusUrl` cung cấp cùng thông tin trong body để client dễ sử dụng. **Không có yêu cầu chuẩn nào bắt buộc `202` phải dùng cả hai trường**. API có thể chỉ cung cấp một URL trong body, hoặc một cơ chế theo dõi khác.

### Bước 3 — Client kiểm tra tiến trình qua một request mới

```http
GET /api/operations/exp-742 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json

```

Server trả về **trạng thái của tài nguyên công việc**, ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "exp-742",
  "state": "running",
  "progressPercent": 65
}
```

`200` ở đây **không nói báo cáo đã xong**. Nó chỉ nói request `GET` đến tài nguyên **theo dõi công việc** đã thành công. Muốn biết báo cáo đã xong chưa, phải đọc trường `state` theo hợp đồng của API. Một số API dùng `202` ngay cả khi kiểm tra tiến trình; đó là một lựa chọn thiết kế, **không phải quy tắc bắt buộc của HTTP**.

### Bước 4 — Một request theo dõi sau đó cho thấy đã hoàn thành

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "exp-742",
  "state": "succeeded",
  "resultUrl": "/api/report-exports/files/exp-742.csv"
}
```

Client dùng `resultUrl` để gửi **một request mới**, ví dụ:

```http
GET /api/report-exports/files/exp-742.csv HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: text/csv

```

```http
HTTP/1.1 200 OK
Content-Type: text/csv
Content-Disposition: attachment; filename="sales-2026.csv"

month,revenue
01,1000
02,1200
```

Lúc này tài nguyên báo cáo mới thực sự có nội dung để tải. **`202` của request đầu tiên không thay thế `200` của request tải tệp**.

### Sơ đồ toàn bộ hành trình

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as HTTP API
    participant Q as Queue/Worker
    C->>A: POST /api/report-exports
    A->>Q: Ghi công việc và lên lịch xử lý
    A-->>C: 202 Accepted + statusUrl
    Q->>Q: Xử lý ở nền
    C->>A: GET /api/operations/exp-742
    A-->>C: 200 OK + state=running
    Q->>Q: Tạo xong tệp CSV
    C->>A: GET /api/operations/exp-742
    A-->>C: 200 OK + state=succeeded + resultUrl
    C->>A: GET /api/report-exports/files/exp-742.csv
    A-->>C: 200 OK + nội dung CSV
```

Sơ đồ là **một kiến trúc minh họa**, không phải yêu cầu bắt buộc của HTTP: API có thể không dùng queue, có thể trả URL theo dõi theo cách khác, hoặc chủ động gửi callback khi công việc hoàn thành.

## 3. Các trạng thái của tác vụ: mã HTTP khác trạng thái nghiệp vụ

Đây là điểm quan trọng nhất khi thiết kế API bất đồng bộ: **HTTP status** mô tả kết quả của **request HTTP hiện tại**, còn **job state** mô tả tiến trình xử lý công việc có thể kéo dài qua nhiều request.

| Lần trao đổi | HTTP status | Trạng thái trong body | Diễn giải |
|---|---|---|---|
| Gửi yêu cầu xuất | `202 Accepted` | `queued` | Request được nhận, chưa tạo xong báo cáo |
| Kiểm tra sau một lúc | `200 OK` | `running` | Truy vấn trạng thái thành công, công việc đang chạy |
| Kiểm tra lần nữa | `200 OK` | `succeeded` | Truy vấn trạng thái thành công, công việc đã đạt kết quả |
| Kiểm tra một tác vụ lỗi | `200 OK` | `failed` | Truy vấn trạng thái thành công, **công việc thất bại** |
| Tải tệp sau khi xong | `200 OK` | Không nhất thiết có JSON | Đã lấy thành công tài nguyên tệp |

Một sơ đồ trạng thái thường gặp:

```mermaid
flowchart TD
    A[accepted / queued] --> B[running]
    B --> C[succeeded]
    B --> D[failed]
    A --> E[cancelled]
    B --> E
    A --> D
```

Tên trạng thái như `queued`, `running`, `succeeded`, `failed` và `cancelled` **do API định nghĩa**, không phải mã HTTP chuẩn. Cần ghi rõ trường hợp nào được chuyển trạng thái, có thể hủy hay không, khi nào trạng thái cuối được lưu và trong bao lâu.

### Tác vụ thất bại sau khi đã nhận `202`

Ví dụ, một worker đọc dữ liệu và phát hiện nguồn báo cáo không còn sẵn sàng. Request kiểm tra trạng thái vẫn có thể thành công về mặt HTTP:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "exp-742",
  "state": "failed",
  "error": {
    "code": "SOURCE_UNAVAILABLE",
    "message": "Không thể đọc nguồn dữ liệu để tạo báo cáo."
  }
}
```

**Không có mâu thuẫn** giữa `200` (đọc trạng thái thành công) và `failed` (công việc thất bại). Tương tự, `202` trước đó vẫn đúng vì server đã chấp nhận yêu cầu tại thời điểm nhận request. Nếu API chọn dùng HTTP `4xx`/`5xx` để thể hiện một số lỗi khi đọc trạng thái hoặc truy xuất kết quả, cần mô tả hợp đồng riêng; không được mặc định mọi job thất bại đều trả `500` ở request theo dõi.

Một endpoint theo dõi trạng thái nên trả metadata rõ ràng về **ID, state, thời điểm cập nhật, kết quả hoặc lý do lỗi**, đồng thời giới hạn thông tin nhạy cảm. Tránh yêu cầu client suy đoán công việc đã xong chỉ vì mất bản ghi trong hàng đợi.

## 4. Phân biệt `202` với các mã gần nghĩa

| Mã | Điều được xác nhận | Khác `202` ở đâu? |
|---|---|---|
| **`200 OK`** | Request hiện tại đã được xử lý thành công theo ngữ nghĩa method | Với `GET` monitor, `200` có thể chỉ nói **truy vấn tiến trình** thành công; với hành động xử lý xong, `200` có thể trả kết quả cuối |
| **`201 Created`** | Một hoặc nhiều tài nguyên **đã được tạo** | `202` chưa cam kết việc xử lý cuối đã hoàn thành; `201` khẳng định tài nguyên được nói đến thực sự đã tạo |
| **`204 No Content`** | Request đã được hoàn tất thành công, không có response body | `202` cho phép có body mô tả tiến trình và **chưa xác nhận hoàn tất** |
| **`102 Processing`** | Thông báo trung gian thuộc **1xx** rằng việc xử lý đang tiếp diễn (WebDAV) | `102` **chưa phải response cuối**; `202` là response cuối cho request hiện tại |
| **`303 See Other`** | Đề nghị client truy xuất một tài nguyên khác, thường dùng `GET` | Là redirect thực thụ; `202` kèm `Location` **không tự động** tạo redirect |
| **`429 Too Many Requests`** | Request bị giới hạn do gửi quá nhiều | Server đang từ chối hoặc giới hạn request, không nói đã tiếp nhận xử lý |
| **`503 Service Unavailable`** | Dịch vụ chưa thể đáp ứng, thường vì quá tải/bảo trì | Không đồng nghĩa request đã được nhận vào quy trình xử lý |
| **`504 Gateway Timeout`** | Gateway không nhận kịp response từ upstream | Không xác nhận tác vụ được nhận hay kết quả cuối; cần kiểm tra các hop và trạng thái thực tế |

### `201 Created` có thể dùng cho “job” đang chạy không?

Có một khác biệt tinh tế: **tài nguyên công việc** (*job resource*) và **kết quả của công việc** là hai thứ khác nhau. Nếu `POST /jobs` đã tạo thành công một tài nguyên job với ID và URI riêng, API **có thể** chọn `201 Created` để nói tài nguyên **job** đã được tạo, mặc dù quá trình sinh báo cáo của job chưa kết thúc. API khác có thể chọn `202 Accepted` để nhấn mạnh việc **yêu cầu xử lý chưa hoàn tất**.

Điều cần rõ trong hợp đồng là: **đã tạo cái gì?** `201` không được hiểu nhầm thành “báo cáo chắc chắn đã xuất xong” nếu server mới chỉ tạo bản ghi job. `202` cũng không nên dùng để che giấu một lỗi vốn đã được xác định ngay khi nhận request.

### `202` khác `204` ngay cả khi server không trả body

Server có thể trả:

```http
HTTP/1.1 202 Accepted
Cache-Control: no-store

```

Đây vẫn có nghĩa **request chỉ mới được tiếp nhận để xử lý**. Không có body không làm nó trở thành `204 No Content`. Tuy nhiên, client sẽ khó biết cách theo dõi công việc nếu API không cung cấp URL, ID hoặc cơ chế thông báo ở nơi khác. Với tác vụ kéo dài, **nên** trả chỉ dẫn theo dõi hữu ích.

## 5. Thiết kế tài nguyên theo dõi công việc

Không có một mẫu JSON hay URI duy nhất bắt buộc cho mọi API trả `202`. Một hợp đồng dễ sử dụng có thể dựa trên các thành phần sau:

| Thành phần | Có bắt buộc theo HTTP không? | Gợi ý thiết kế |
|---|---|---|
| `operationId` | Không | ID ổn định giúp tra cứu và đối chiếu log |
| `state` | Không | Đặt tên trạng thái rõ ràng, công bố các trạng thái cuối |
| `statusUrl` | Không | URL để `GET` trạng thái; cần quyền truy cập phù hợp |
| `Location` | Không đối với `202` | Có thể trỏ đến tài nguyên liên quan, ví dụ status monitor; tài liệu API cần nói rõ |
| `resultUrl` | Không | Chỉ trả khi kết quả sẵn sàng hoặc khi hợp đồng cho phép |
| `progressPercent` | Không | Chỉ là tiến độ ước lượng, không phải cam kết thời gian hoàn tất |
| `error` | Không | Khi thất bại, cho biết mã lỗi ổn định và thông điệp an toàn |
| `expiresAt` hoặc chính sách lưu trữ | Không | Nêu thời hạn xem trạng thái/tải kết quả |

### Tạo một luồng giao tiếp có thể dự đoán

Một hợp đồng ví dụ:

1. **`POST /api/report-exports`:** validate request, xác thực, kiểm tra quyền, tiếp nhận tác vụ và trả `202` với mã công việc.
2. **`GET /api/operations/{id}`:** trả `200` với `state`; nếu còn chạy thì tiếp tục theo dõi, nếu đã xong thì lấy kết quả hoặc đọc lỗi.
3. **`GET /api/report-exports/files/{id}`:** trả tài nguyên kết quả khi sẵn sàng; định dạng được diễn tả qua `Content-Type`.
4. **Tùy chọn `DELETE /api/operations/{id}` hoặc một endpoint hủy khác:** server định nghĩa rõ hủy là yêu cầu hay đã hoàn tất, và các trạng thái có thể hủy.

Nếu job chưa tồn tại vì ID sai, endpoint theo dõi có thể trả `404 Not Found`. Nếu job từng tồn tại nhưng đã hết thời hạn lưu trữ và server biết tình trạng đó mang tính lâu dài, `410 Gone` có thể phù hợp. **Không suy ra mọi `404` là job thất bại**: đó có thể là sai URL, thiếu quyền hoặc chính sách ẩn tài nguyên.

### Polling: kiểm tra bao lâu một lần?

**Polling** là client gửi `GET` theo chu kỳ để biết công việc đã xong chưa. Không có khoảng thời gian polling chung do `202` áp đặt. API có thể công bố hướng dẫn trong tài liệu hoặc response body, ví dụ:

```json
{
  "operationId": "exp-742",
  "state": "queued",
  "statusUrl": "/api/operations/exp-742",
  "pollAfterSeconds": 3
}
```

Trường `pollAfterSeconds` là **quy ước riêng của API minh họa**. Header `Retry-After` có ngữ nghĩa chuẩn khi gặp một số response như `503` và `429`; nếu API dùng nó để gợi ý nhịp polling cùng `202` thì phải **ghi rõ quy ước**, không nên xem đó là cơ chế bắt buộc của `202`.

Client nên đặt **giới hạn tổng thời gian**, khoảng nghỉ có kiểm soát, **backoff** khi lỗi tạm thời và dừng ngay khi gặp trạng thái cuối. Nếu nhiều client cùng polling, thêm **jitter** (độ lệch ngẫu nhiên nhỏ) giúp tránh dồn tải đúng một thời điểm. Server có thể chọn SSE, WebSocket hoặc webhook để giảm số lần polling, nhưng phải xử lý chuyện mất kết nối và xác thực của kênh thông báo.

## 6. Xử lý `202` trong JavaScript client

Đoạn JavaScript sau minh họa cách client phân biệt **HTTP response được chấp nhận** với **job hoàn tất**. Các trường `state` và `statusUrl` là hợp đồng của API ví dụ ở trên; cần thay theo API thực tế.

```js
const pause = (ms) => new Promise(resolve => setTimeout(resolve, ms));

async function createExportAndWait(payload) {
  // Bước 1: gửi yêu cầu tạo báo cáo.
  const response = await fetch('/api/report-exports', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Accept': 'application/json'
    },
    body: JSON.stringify(payload)
  });

  if (response.status !== 202) {
    throw new Error('Không nhận được 202: HTTP ' + response.status);
  }

  // API ví dụ cam kết trả body JSON chứa statusUrl.
  const accepted = await response.json();
  if (!accepted.statusUrl) {
    throw new Error('Thiếu statusUrl theo hợp đồng API');
  }

  // Chỉ chấp nhận đường dẫn theo dõi cùng origin trong ví dụ này.
  const monitorUrl = new URL(accepted.statusUrl, response.url);
  if (monitorUrl.origin !== new URL(response.url).origin) {
    throw new Error('URL theo dõi không cùng origin');
  }

  // Bước 2: kiểm tra tiến trình có giới hạn.
  for (let attempt = 0; attempt < 20; attempt++) {
    await pause(2000);
    const check = await fetch(monitorUrl, {
      headers: { 'Accept': 'application/json' },
      cache: 'no-store'
    });

    if (!check.ok) {
      throw new Error('Không đọc được trạng thái: HTTP ' + check.status);
    }

    const job = await check.json();

    if (job.state === 'succeeded') {
      return job.resultUrl;
    }
    if (job.state === 'failed' || job.state === 'cancelled') {
      throw new Error('Tác vụ kết thúc với trạng thái: ' + job.state);
    }
    if (job.state !== 'queued' && job.state !== 'running') {
      throw new Error('Trạng thái tác vụ không xác định: ' + job.state);
    }
  }

  throw new Error('Quá thời gian theo dõi; chưa xác định kết quả cuối');
}
```

Đây là **ví dụ học thuật rút gọn**: chưa bao gồm `AbortController`, xử lý `429`/`503`, retry với backoff/jitter, chính sách phân quyền hay cách xác thực lại; ứng dụng thật cần xây dựng theo SLA và hợp đồng API. Giới hạn 20 lần chỉ là giá trị minh họa, **không chứng minh tác vụ thất bại** nếu hết lượt kiểm tra.

Điểm cốt lõi của thuật toán là:

1. **Kiểm tra `response.status === 202`** ở request khởi tạo.
2. **Nhận ID hoặc URL theo dõi** từ response theo hợp đồng.
3. **Gửi request mới** để theo dõi; đọc đồng thời HTTP status và trạng thái nghiệp vụ.
4. **Chỉ công bố thành công khi trạng thái tác vụ chuyển sang cuối thành công**, thay vì ngay lúc nhận `202`.
5. **Giới hạn polling** và xử lý lỗi/khả năng mất kết nối.

### `fetch` và sự cố kết nối

`fetch()` thường **không reject Promise chỉ vì HTTP status là `400` hoặc `500`**: client cần xem `response.ok` hoặc `response.status`. Promise có thể reject khi DNS/TLS/kết nối lỗi, bị hủy hoặc response bị chặn bởi chính sách bảo mật. Khi request khởi tạo bị ngắt trước khi nhận response, client **không biết chắc server đã nhận tác vụ hay chưa**; đây là vấn đề khác với việc đã nhận được `202`.

Đừng coi timeout phía client đồng nghĩa server đã hủy job. Một tác vụ có thể vẫn chạy dù client ngừng polling, đóng tab hoặc mất kết nối, tùy hợp đồng API.

## 7. Retry, idempotency và chống tạo công việc trùng

Giả sử client gửi `POST /api/report-exports`. Server nhận request, đưa job vào hàng đợi và chuẩn bị trả `202`, nhưng kết nối bị đứt **trước khi client nhận response**. Nếu client gửi lại `POST` ngay, server có thể tạo **hai job xuất báo cáo giống nhau**.

### Vì sao đây là vấn đề khó?

- `POST` **không mặc định idempotent** theo ngữ nghĩa HTTP; lặp cùng request có thể tạo công việc/tác dụng phụ mới.
- `202` nói server chấp nhận request tại thời điểm trả response, **không giải quyết chuyện retry sau lỗi kết nối**.
- `GET` dùng để kiểm tra trạng thái về nguyên tắc là method an toàn; lỗi mạng khi polling thường ít rủi ro trùng nghiệp vụ hơn lỗi mạng khi khởi tạo job.

Một API có thể hỗ trợ **idempotency key** do client tạo và tái sử dụng khi gửi lại **cùng một yêu cầu logic**:

```http
POST /api/report-exports HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: 04c8a744-182f-495c-b710-a441ea102f1c

{"report":"sales","format":"csv"}
```

`Idempotency-Key` trong ví dụ chỉ có hiệu lực nếu **server tuyên bố và thực thi hợp đồng idempotency**. Không được cho rằng chỉ thêm header này là server tự ngăn tạo trùng. Server cần quyết định phạm vi khóa (theo tài khoản/tài nguyên), thời hạn lưu, cách xử lý khi cùng khóa nhưng khác payload và trạng thái phản hồi khi request bị lặp.

Trên phía server, với hệ thống yêu cầu độ tin cậy, cần cân nhắc **lưu bền trạng thái công việc và thao tác đưa vào queue**, tránh trả `202` rồi mất tác vụ vì crash. Đây là một yêu cầu thiết kế hệ thống, **không phải bảo đảm mà riêng mã `202` cung cấp**.

## 8. Headers, cache và content negotiation khi dùng `202`

| Thành phần | Dùng để làm gì? | Lưu ý |
|---|---|---|
| `Location` (response) | Có thể chỉ tài nguyên liên quan, như endpoint theo dõi | Trong `202` không tự khiến client chuyển hướng như `3xx` |
| `Content-Type` (response) | Xác định media type của body, ví dụ `application/json` | `202` có thể có body; client parse theo đúng media type và hợp đồng |
| `Accept` (request) | Client chọn kiểu biểu diễn muốn nhận | Ví dụ muốn JSON metadata theo dõi |
| `Content-Type` (request) | Cho biết định dạng request body | Phân biệt với `Accept`; sai media type có thể bị `415` |
| `Cache-Control` | Điều khiển việc lưu/tái sử dụng HTTP response | Response có dữ liệu tiến trình thường cần tránh cache sai, ví dụ `no-store` |
| `Authorization` | Xác thực request tạo/đọc công việc | Không trả token hoặc URL nhạy cảm trong log công khai |
| `Retry-After` | Có ý nghĩa chuẩn ở một số mã như `503`/`429` | Chỉ dùng làm gợi ý polling `202` nếu API quy định cụ thể |

### Có được cache response `202` không?

`202` **không phải mã được cache mặc định bằng heuristic freshness** như một số mã khác. Nếu hệ thống có chính sách lưu và tái sử dụng response, phải xét **method, headers và quy tắc HTTP caching**. Với response chứa `operationId`, thông tin tiến trình và thông tin người dùng, `Cache-Control: no-store` là lựa chọn thực tế phổ biến để tránh việc client hoặc proxy dùng dữ liệu cũ/sai ngữ cảnh.

Endpoint **`GET /api/operations/{id}`** cũng nên có chính sách cache rõ ràng: nếu client nhận trạng thái `queued` cũ từ cache, nó có thể tưởng công việc không tiến triển. `Cache-Control: no-store` hoặc cơ chế kiểm soát freshness/revalidation phù hợp là những lựa chọn cần cân nhắc theo yêu cầu hệ thống.

### `202` có liên quan đến phiên bản HTTP không?

Với HTTP/1.1, response có status line:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"state":"queued"}
```

Với HTTP/2 hoặc HTTP/3, mã `202` được truyền trong pseudo-header `:status`; phần reason phrase `Accepted` không được truyền như status line HTTP/1.1. **Ngữ nghĩa `202` không đổi**. Việc truyền response `202` thành công cũng **không đồng nghĩa kết nối phải được giữ mở** cho đến lúc job hoàn thành.

## 9. Kiểm tra bằng `curl`, Network và log

Có thể thử luồng bằng lệnh mẫu sau; các URL `example.test` là địa chỉ minh họa, phải thay bằng endpoint hoạt động:

```bash
# 1. Gửi request tạo yêu cầu xuất; xem status line và response headers.
curl -i -X POST \
  https://api.example.test/api/report-exports \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -d '{"report":"sales","format":"csv"}'

# 2. Dùng ID hoặc statusUrl thực tế nhận được ở bước 1.
curl -i -H 'Accept: application/json' \
  https://api.example.test/api/operations/exp-742

# 3. Khi trạng thái là succeeded, truy xuất URL kết quả được trả về.
curl -i -H 'Accept: text/csv' \
  https://api.example.test/api/report-exports/files/exp-742.csv
```

Khi đọc Network tab của trình duyệt hoặc trace ở reverse proxy, hãy đối chiếu:

- **Request khởi tạo:** method `POST`, path, body, `Content-Type`, status cuối `202`.
- **Response khởi tạo:** `Location`/`statusUrl`, `Content-Type`, `Cache-Control`, nội dung `state` nếu có.
- **Request theo dõi:** các `GET` mới, status riêng của từng lần và dữ liệu trạng thái hiện tại.
- **Request lấy kết quả:** request cuối đến `resultUrl`, media type và body tải về.
- **Timing:** response `202` có thể nhanh dù công việc nền mất nhiều phút; cần đo riêng **thời gian chấp nhận** và **thời gian hoàn tất công việc**.

Log nên liên kết request ban đầu với job qua `operationId` hoặc một correlation ID có thể tra cứu; đừng nhầm việc server gửi response `202` với thời điểm worker hoàn tất.

### Phân biệt timeout HTTP với job timeout

Nếu gateway trả `504 Gateway Timeout`, client không nhận `202` thành công trên request đó. Tuy nhiên, **không thể suy ra chắc job chưa được tạo**: upstream có thể đã tiếp nhận trước khi gateway hết thời gian chờ. Nếu server đã trả `202` mà client nhận được, việc job chạy quá lâu về sau **không tự biến response `202` thành `504`**. API có thể ghi trạng thái `failed` hoặc `expired` cho job và cung cấp cách xử lý tiếp theo.

## 10. Các hiểu nhầm và cách sửa

| Nhận định hoặc cách làm sai | Cách hiểu và xử lý đúng |
|---|---|
| “`202` nghĩa là báo cáo đã xuất xong.” | `202` xác nhận **đã tiếp nhận**, chưa bảo đảm hoàn tất. |
| “`202` chắc chắn sẽ hoàn tất thành công.” | Tác vụ có thể thất bại hoặc không được thực hiện về sau. |
| “`Location` của `202` luôn được browser tự chuyển hướng.” | Không. Client cần làm theo hợp đồng theo dõi; `202` không phải `3xx`. |
| “Sau `202`, server sẽ gửi thêm `200` cho cùng request.” | Response `202` đã kết thúc request hiện tại; cần **request khác** hoặc kênh thông báo khác. |
| “Polling trả `200` nghĩa là job đã xong.” | `200` có thể chỉ xác nhận **đọc tài nguyên trạng thái thành công**; hãy kiểm tra `state`. |
| “Job lỗi thì GET monitor bắt buộc phải trả `500`.” | API có thể trả `200` với `state: failed`; HTTP status và job state là hai lớp khác nhau. |
| “`202` bắt buộc phải có `Location` và JSON body.” | Đó là lựa chọn API hữu ích, không phải cấu trúc bắt buộc của HTTP. |
| “Dùng `Retry-After` với `202` là quy tắc bắt buộc.” | Nhịp polling theo hợp đồng API; `Retry-After` không tự tạo quy tắc polling chung cho `202`. |
| “Không nhận response `202` thì chắc server chưa làm gì.” | Kết nối có thể đứt sau khi server đã tạo job; cần xử lý retry/idempotency. |
| “Cứ polling mỗi 100 ms cho đến khi xong.” | Cần giới hạn, nhịp phù hợp, backoff/jitter và tôn trọng quota của API. |

## 11. Tình huống thực hành

**Tình huống 1 — Tạo báo cáo:** Một API nhận request xuất báo cáo, đưa vào hàng đợi rồi trả `202 Accepted` và `operationId`. Giao diện nên hiển thị gì?

**Gợi ý:** Hiển thị **đã tiếp nhận / đang chờ xử lý**, kèm khả năng kiểm tra tiến độ. Không hiển thị “Tải tệp thành công” khi chưa có `resultUrl` hợp lệ.

**Tình huống 2 — Lỗi ở bước nền:** Request ban đầu trả `202`. Năm phút sau, `GET /operations/123` trả `200 OK` với `{"state":"failed"}`. Hai mã này có mâu thuẫn không?

**Giải thích:** Không. `202` mô tả **chấp nhận request**, còn `200` mô tả **đọc trạng thái thành công**. `failed` là kết quả nghiệp vụ của job.

**Tình huống 3 — Có URL theo dõi:** Server trả `202` với `Location: /operations/123`. Trình duyệt có tự động đi đến URL đó như `303 See Other` không?

**Giải thích:** Không theo ngữ nghĩa `202`. Ứng dụng phải đọc hợp đồng API và tự gửi request theo dõi nếu cần.

**Tình huống 4 — Phản hồi bị mất:** Client gửi `POST /payments/batch` nhưng timeout trước khi nhận response. Có thể gửi lại cùng body ngay không?

**Giải thích:** Không mặc định an toàn; request đầu có thể đã được tiếp nhận. Cần cơ chế tra cứu hoặc idempotency do API hỗ trợ để tránh chạy tác vụ thanh toán hai lần.

**Tình huống 5 — Tạo tài nguyên job:** Server đã tạo tài nguyên `/jobs/99` có trạng thái `queued` nhưng chưa tạo báo cáo. Dùng `201` hay `202`?

**Giải thích:** Tùy **tài nguyên và hợp đồng API**. `201` có thể đúng nếu hành động cần mô tả là **đã tạo tài nguyên job**. `202` có thể đúng nếu nhấn mạnh **request xử lý công việc đã được nhận nhưng chưa hoàn tất**. Phải nêu rõ client cần theo dõi gì; không mặc định `201` nghĩa là báo cáo đã hoàn thành.

**Tình huống 6 — Người dùng đóng tab:** Client đã nhận `202`, sau đó người dùng đóng trình duyệt. Job có bị hủy không?

**Giải thích:** HTTP không quy định tự hủy job khi client ngắt kết nối sau `202`. Việc tiếp tục, hủy hoặc hết hạn phụ thuộc kiến trúc và quy tắc ứng dụng.

## 12. Tổng kết cách đọc `202 Accepted`

Khi thấy `202 Accepted`, hãy hỏi bốn câu:

1. **Chính xác điều gì đã được nhận?** Yêu cầu tạo báo cáo, nhập tệp, chuyển mã video hay một hành động khác?
2. **Cách theo dõi là gì?** Body có `operationId`/`statusUrl` không, `Location` mang nghĩa gì, có webhook hay kênh thông báo khác không?
3. **Lúc nào coi là hoàn thành?** API quy định trạng thái cuối như `succeeded`, `failed`, `cancelled` ra sao, có URL lấy kết quả hoặc thông tin lỗi không?
4. **Điều gì xảy ra khi mạng lỗi hoặc client gửi lại?** Có giới hạn polling, cơ chế retry, idempotency và chính sách lưu lịch sử công việc không?

**`202` kết thúc một HTTP response nhưng chưa kết thúc toàn bộ công việc nghiệp vụ.** Hiểu được ranh giới này giúp thiết kế client hiển thị đúng trạng thái, server tổ chức xử lý nền đáng tin cậy và hệ thống quan sát được các giai đoạn từ tiếp nhận đến kết quả cuối.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics, `202 Accepted](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.3): ngữ nghĩa chuẩn, tính không cam kết và hướng dẫn representation của `202`.
- [RFC 9110 — Location](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.2): ý nghĩa của header `Location` khi đi kèm các status khác nhau.
- [RFC 9110 — Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3): cách biểu diễn thời gian chờ và phạm vi ngữ nghĩa chuẩn.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): điều kiện lưu, dùng lại response và kiểm soát cache.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): định dạng mô tả lỗi nếu API cần trả thông tin lỗi theo cấu trúc.
