# Timeout, memory limit và concurrency limit

## Mục tiêu và phạm vi

Ứng dụng có thể nhận dữ liệu đúng định dạng nhưng vẫn bị làm chậm, tiêu tốn hết bộ nhớ hoặc chiếm toàn bộ worker nếu request yêu cầu quá nhiều công việc hoặc tạo ra quá nhiều thao tác đồng thời. Vì vậy kiểm soát dữ liệu không tin cậy cần giới hạn cả thời gian, bộ nhớ và mức song song. Ba giới hạn này giảm nguy cơ từ chối dịch vụ (Denial of Service, DoS), bảo vệ tài nguyên dùng chung và giúp hệ thống phục hồi khi một dependency chậm hoặc lỗi.

Bài học thuộc chương **Kích thước và tài nguyên** của miền **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**. Miền này hướng dẫn thiết kế kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo ngữ cảnh HTML, JavaScript, URL hoặc JSON. Các kiểm soát về timeout, memory và concurrency bổ sung cho validation: dữ liệu có thể hợp lệ về cú pháp nhưng vẫn vượt quá ngân sách tài nguyên mà ứng dụng cho phép, gây ảnh hưởng đến API, xử lý tệp, log, shell hoặc dịch vụ phụ trợ.

Ba loại giới hạn trả lời ba câu hỏi khác nhau:

- **Timeout limit**: một thao tác được phép tiêu tốn bao lâu trước khi bị hủy hoặc kết thúc bằng lỗi?
- **Memory limit**: một request, worker hoặc tiến trình được phép giữ bao nhiêu dữ liệu trong bộ nhớ?
- **Concurrency limit**: có bao nhiêu thao tác cùng lúc được phép sử dụng một tài nguyên?

Không có một con số phù hợp cho mọi ứng dụng. Giới hạn phải dựa trên SLA, loại workload, dung lượng triển khai, độ trễ dependency, kích thước dữ liệu dự kiến và mức rủi ro. Cần đo tải thực tế, đặt ngân sách có dự phòng, theo dõi và điều chỉnh có kiểm soát.

## 1. Vì sao cần giới hạn tài nguyên

Request có thể làm cạn tài nguyên theo nhiều cách:

- Gửi payload rất lớn, mảng có hàng triệu phần tử hoặc object lồng nhau quá sâu.
- Kích hoạt truy vấn không giới hạn, regex có độ phức tạp cao, thuật toán xử lý đầu vào lớn hoặc phép nén/giải nén tốn CPU.
- Mở kết nối tới dịch vụ chậm rồi giữ worker, socket hoặc connection pool trong thời gian dài.
- Tạo hàng nghìn tác vụ đồng thời, mỗi tác vụ giữ buffer, promise, thread, file handle hoặc database connection.
- Upload archive nhỏ nhưng giải nén thành dữ liệu khổng lồ, hoặc gửi ảnh/tài liệu khiến parser dùng nhiều bộ nhớ.
- Khi dependency chậm, request xếp hàng không giới hạn, khiến lượng bộ nhớ và độ trễ tiếp tục tăng.

Điểm quan trọng là các giới hạn tương tác với nhau. Timeout dài làm mỗi tác vụ giữ tài nguyên lâu hơn; concurrency cao làm tổng bộ nhớ tăng; memory limit quá thấp có thể khiến worker bị hệ điều hành kết thúc; retry thiếu kiểm soát có thể nhân số request tới dependency đang quá tải.

Ví dụ, nếu mỗi request giữ trung bình 8 MB bộ nhớ và ứng dụng cho phép 200 request xử lý cùng lúc, phần bộ nhớ tạm cho request có thể đạt khoảng 1.6 GB, chưa tính runtime, cache, connection pool và các thành phần nền. Đây là phép tính ước lượng để thấy tác động của concurrency; bộ nhớ thực tế phải được đo bằng tải đại diện.

## 2. Timeout: giới hạn thời gian xử lý

Timeout ngăn một thao tác chờ vô hạn. Nếu không có timeout, một kết nối mạng treo, truy vấn chậm hoặc client không đọc response có thể giữ tài nguyên rất lâu. Tuy nhiên, timeout chỉ có tác dụng khi được áp dụng ở đúng tầng và việc hủy được truyền tới công việc thực tế.

### 2.1. Phân biệt các loại timeout

| Loại timeout | Giới hạn điều gì | Ví dụ áp dụng |
| --- | --- | --- |
| Connection timeout | Thời gian thiết lập kết nối tới dependency | Kết nối TCP, TLS hoặc database. |
| Request/response timeout | Thời gian chờ response hoặc một request HTTP | Gọi API nội bộ hoặc đối tác. |
| Read timeout | Thời gian chờ dữ liệu đọc tiếp theo | Đọc body từ socket hoặc stream. |
| Write timeout | Thời gian ghi dữ liệu ra socket | Gửi request body hoặc response lớn. |
| Database statement timeout | Thời gian một câu truy vấn được chạy | Query tìm kiếm, báo cáo hoặc cập nhật. |
| Queue/job timeout | Thời gian xử lý một message hoặc background job | Worker xử lý tài liệu hoặc tác vụ bất đồng bộ. |
| End-to-end deadline | Tổng ngân sách thời gian của toàn request | Từ lúc nhận request đến khi trả response. |

Timeout ở một tầng không thay thế timeout ở các tầng khác. Ví dụ, HTTP client có request timeout nhưng câu SQL vẫn có thể tiếp tục chạy trên database sau khi client ngừng chờ. Cần cấu hình giới hạn ở cả ứng dụng và dependency, đồng thời bảo đảm hủy truy vấn hoặc tác vụ khi hết hạn nếu nền tảng hỗ trợ.

### 2.2. Dùng deadline tổng và ngân sách con

Đặt một deadline tổng cho request, sau đó chia ngân sách cho các bước như xác thực, truy vấn dữ liệu, gọi dịch vụ ngoài và tạo response. Mỗi bước phải biết thời gian còn lại thay vì bắt đầu một timeout mới không liên quan.

Ví dụ minh họa: API có ngân sách tổng 2 giây. Sau khi parse và kiểm tra request, ứng dụng dành tối đa 500 ms cho truy vấn chính, 800 ms cho dependency và phần còn lại cho logic/response. Đây chỉ là ví dụ; con số thực tế cần dựa trên SLA và phân bố độ trễ.

```text
Deadline tổng: 2.000 ms
  ├─ Parse + validation: tối đa 100 ms
  ├─ Database: tối đa 500 ms
  ├─ Dịch vụ phụ trợ: tối đa 800 ms
  └─ Logic còn lại + response: phần ngân sách còn lại
```

Không cộng các timeout độc lập theo cách làm tổng thời gian vượt deadline. Nếu request đã dùng 1.7 giây, một lời gọi dependency không nên bắt đầu với timeout 2 giây nữa. Hãy truyền deadline hoặc thời gian còn lại qua các lớp và dịch vụ.

### 2.3. Hủy công việc khi timeout

Khi deadline hết hạn, hệ thống cần dừng hoặc ngừng xếp thêm công việc. Việc chỉ trả HTTP 504 trong khi truy vấn hoặc tác vụ nền vẫn chạy có thể khiến tài nguyên tiếp tục bị chiếm.

- Truyền cancellation token hoặc signal xuống HTTP client, database driver, parser và worker khi API hỗ trợ.
- Dùng query cancellation/statement timeout ở database; xác minh driver thực sự gửi lệnh hủy.
- Kiểm tra cancellation tại các vòng lặp hoặc bước xử lý dài do ứng dụng kiểm soát.
- Khi client ngắt kết nối, cân nhắc hủy công việc chỉ phục vụ request đó; không hủy một tác vụ đã được chấp nhận và chuyển thành job bền vững nếu hợp đồng yêu cầu job tiếp tục.
- Đóng socket, stream, file handle và giải phóng lock trong `finally`, `defer` hoặc cơ chế quản lý tài nguyên tương ứng.

Không phải thao tác nào cũng có thể hủy tức thời. Một số thư viện chỉ kiểm tra cancellation giữa các bước; một số câu truy vấn cần driver/database hỗ trợ. Hãy xác định giới hạn thực tế và tránh khởi chạy công việc không thể kiểm soát với input không tin cậy.

Ví dụ TypeScript minh họa truyền signal cho lời gọi HTTP:

```ts
async function loadProfile(userId: string, parentSignal: AbortSignal) {
  const remainingMs = getRemainingBudgetMs(parentSignal);
  if (remainingMs <= 0) throw deadlineExceeded();

  const signal = AbortSignal.any([
    parentSignal,
    AbortSignal.timeout(remainingMs)
  ]);

  const response = await fetch(buildProfileUrl(userId), { signal });
  if (!response.ok) throw dependencyError(response.status);
  return response.json();
}
```

`getRemainingBudgetMs`, `deadlineExceeded` và `buildProfileUrl` là hàm minh họa. Trong ứng dụng thực tế, signal phải được tạo từ deadline của request và truyền xuyên suốt chuỗi gọi. Nếu runtime chưa hỗ trợ `AbortSignal.any` hoặc `AbortSignal.timeout`, dùng cơ chế cancellation tương đương của nền tảng.

### 2.4. Timeout, retry và circuit breaker

Retry có thể cải thiện khả năng chịu lỗi tạm thời, nhưng retry không giới hạn sẽ khuếch đại tải khi dependency đang chậm. Nếu một request tạo ba lần thử và mỗi lần thử lại gọi thêm nhiều dịch vụ, tổng số thao tác có thể tăng nhanh.

Chính sách retry cần:

- Chỉ retry lỗi tạm thời phù hợp; không retry validation error, lỗi quyền hoặc lỗi nghiệp vụ không thể tự phục hồi.
- Giới hạn số lần thử và tổng thời gian retry trong deadline ban đầu.
- Dùng exponential backoff kèm jitter để các client không đồng loạt thử lại.
- Chỉ retry thao tác an toàn hoặc có idempotency key/cơ chế chống thực hiện trùng.
- Tôn trọng `Retry-After` khi phù hợp và giới hạn theo deadline của request.
- Tránh retry ở nhiều tầng cùng lúc nếu không có ngân sách chung; nhiều lớp retry có thể nhân số lần gọi.

Circuit breaker tạm ngừng gọi dependency khi tỷ lệ lỗi hoặc timeout vượt ngưỡng, rồi cho phép thử lại theo chính sách. Nó giúp tránh tiếp tục dồn tải vào một dịch vụ đang lỗi. Circuit breaker, retry và timeout là các cơ chế bổ sung; cần cấu hình phối hợp để tránh retry ngay khi breaker đang mở.

### 2.5. Timeout theo loại endpoint

Không nên đặt cùng timeout cho mọi request:

- Endpoint tương tác ngắn như đọc hồ sơ hoặc cập nhật cờ thường cần deadline ngắn và phản hồi nhanh.
- Báo cáo lớn, export hoặc xử lý tài liệu nên chuyển sang background job có thời hạn riêng, trạng thái theo dõi và cơ chế hủy.
- Upload/download lớn nên dùng stream và timeout phù hợp với tốc độ truyền, đồng thời giới hạn tổng thời gian hoặc thời gian không có tiến triển.
- WebSocket hoặc kết nối dài cần idle timeout, heartbeat và giới hạn số kết nối; request timeout ngắn thông thường không phù hợp.

Đừng tăng timeout vô hạn chỉ để một request nặng có thể hoàn tất. Nếu công việc vốn dài, hãy thiết kế thành job có giới hạn tài nguyên, hàng đợi và khả năng theo dõi.

## 3. Memory limit: giới hạn bộ nhớ

Memory limit hạn chế lượng RAM mà một request, worker, container hoặc tiến trình có thể sử dụng. Khi bộ nhớ cạn, runtime có thể ném lỗi allocation, garbage collector hoạt động liên tục, container bị OOM-kill hoặc toàn bộ dịch vụ mất khả năng xử lý request mới.

### 3.1. Các tầng giới hạn bộ nhớ

Cần xem xét bộ nhớ ở nhiều tầng:

| Tầng | Ví dụ giới hạn | Mục đích |
| --- | --- | --- |
| Request | Kích thước body, số trường, độ sâu JSON, số phần tử | Ngăn một request chiếm quá nhiều bộ nhớ. |
| File/stream | Kích thước upload, buffer, số chunk, kích thước sau giải nén | Ngăn tệp hoặc archive lớn làm cạn RAM/disk. |
| Worker/task | Số bản ghi đang xử lý, kích thước batch, số tác vụ giữ dữ liệu | Giữ mức tiêu thụ của mỗi công việc trong ngân sách. |
| Process/container | Heap, RSS hoặc memory limit của container | Bảo vệ máy chủ và các dịch vụ cùng chạy. |
| Cache | Tổng dung lượng, TTL và chính sách eviction | Tránh cache tăng vô hạn. |

Giới hạn request không thay thế memory limit của process. Một lỗi logic hoặc thư viện có thể giữ nhiều object ngoài dự kiến dù body nhỏ. Ngược lại, memory limit của container không ngăn một request chiếm phần lớn RAM và làm các request khác bị ảnh hưởng. Cần cả giới hạn cục bộ lẫn giới hạn tổng.

### 3.2. Giới hạn kích thước trước khi parse

Kiểm tra kích thước sớm, trước khi đọc toàn bộ body vào RAM:

- Đặt maximum request body ở reverse proxy/API gateway và ứng dụng; không chỉ dựa vào `Content-Length` vì request có thể truyền theo chunk hoặc header không đáng tin.
- Giới hạn kích thước từng trường, số trường, số phần tử mảng và độ sâu JSON.
- Từ chối payload vượt giới hạn bằng lỗi phù hợp, ví dụ HTTP 413 Payload Too Large.
- Giới hạn multipart field, số file, kích thước mỗi file và tổng kích thước.
- Với parser, chọn chế độ streaming hoặc incremental khi có thể; tránh đọc toàn bộ nội dung rồi tạo thêm nhiều bản sao trong bộ nhớ.

Độ sâu JSON quá lớn có thể gây stack overflow hoặc tốn CPU khi parse/validate. Một mảng có nhiều phần tử nhỏ vẫn có thể tạo hàng triệu object. Vì vậy cần giới hạn cả byte, số node/phần tử và độ sâu, không chỉ giới hạn kích thước tổng.

### 3.3. Dùng streaming và backpressure

Streaming xử lý dữ liệu theo từng chunk thay vì nạp toàn bộ nội dung vào bộ nhớ. Backpressure giúp bên nhận báo cho bên gửi giảm tốc độ khi downstream chưa tiêu thụ kịp.

Ví dụ với upload:

```text
Client
  │ stream từng chunk
  ▼
HTTP gateway (giới hạn tổng byte và tốc độ)
  │
  ▼
Application stream (đếm byte, kiểm tra deadline)
  │ backpressure
  ▼
Storage/quarantine (ghi theo chunk)
```

Không chuyển stream thành buffer đầy đủ chỉ để kiểm tra loại tệp. Có thể đọc một phần đầu để nhận diện sơ bộ, sau đó tiếp tục stream vào vùng cách ly và dùng parser/quét chuyên dụng theo chính sách. Nếu cần random access hoặc giải nén, hãy đặt giới hạn dung lượng đầu ra và xử lý trong môi trường cô lập.

Backpressure cũng quan trọng khi tạo response, proxy dữ liệu hoặc ghi log. Nếu producer tạo dữ liệu nhanh hơn consumer, queue/buffer không giới hạn sẽ chuyển áp lực thành tăng RAM. Khi downstream chậm, hãy tạm dừng producer, giới hạn queue hoặc từ chối công việc mới.

### 3.4. Xử lý archive và tệp có chi phí mở rộng

Archive bomb là tệp nén nhỏ nhưng giải nén thành lượng dữ liệu rất lớn. Tương tự, một tệp có thể khiến parser ảnh, PDF, XML hoặc tài liệu văn phòng tạo ra cấu trúc trong bộ nhớ lớn hơn nhiều so với kích thước tệp.

Khi xử lý tệp không tin cậy:

- Giới hạn byte nén, byte giải nén, tỷ lệ nén tối đa, số entry và độ sâu thư mục.
- Giới hạn số pixel ảnh, kích thước canvas, số trang, số object và thời gian parse theo loại tệp.
- Chặn archive entry có đường dẫn tuyệt đối, `..`, symlink hoặc đường dẫn thoát khỏi thư mục đích.
- Thực hiện parse, render hoặc quét trong worker/container có memory, CPU và timeout riêng.
- Không giữ đồng thời bản gốc, bản giải nén, bản chuyển đổi và bản preview nếu có thể xử lý tuần tự hoặc theo stream.
- Cách ly nội dung chưa được xác minh; chỉ xuất bản hoặc cho tải xuống sau khi hoàn tất các kiểm tra cần thiết.

Chỉ kiểm tra phần mở rộng hoặc MIME type do client khai báo không giới hạn được chi phí parse. Cần xác định định dạng thực bằng parser phù hợp và áp dụng ngân sách tài nguyên cho parser.

### 3.5. Cache và cấu trúc dữ liệu trong bộ nhớ

Cache, map, session store cục bộ và bộ đệm phải có giới hạn dung lượng và chính sách loại bỏ. Không giữ cache theo input key do client tạo mà không có quota; kẻ tấn công có thể gửi vô số key duy nhất để làm cache tăng mãi.

- Đặt maximum entries hoặc maximum bytes, TTL và eviction policy.
- Chuẩn hóa key theo hợp đồng; giới hạn độ dài và cardinality của key.
- Tránh giữ request, response, exception hoặc object lớn trong closure, listener và queue sau khi tác vụ kết thúc.
- Giải phóng stream, file handle, transaction và listener trong mọi nhánh lỗi.
- Theo dõi heap, RSS, allocation rate, garbage collection và số lần OOM.

Memory leak thường biểu hiện qua bộ nhớ tăng dần dù lưu lượng ổn định. Tuy nhiên, memory spike có thể do một request hoặc batch quá lớn. Phân biệt hai hiện tượng qua metrics theo process, worker và loại tác vụ.

## 4. Concurrency limit: giới hạn xử lý đồng thời

Concurrency là số công việc đang chạy cùng lúc. Không giới hạn concurrency có thể làm thread pool, event loop, database pool, outbound socket hoặc dịch vụ phụ trợ bị quá tải. Một hệ thống có thể xử lý một request rất nhanh khi chạy đơn lẻ nhưng sụp đổ khi hàng nghìn request cùng lúc.

### 4.1. Phân biệt concurrency, rate và queue

- **Concurrency limit** giới hạn số thao tác đang chạy đồng thời.
- **Rate limit** giới hạn số thao tác trong một khoảng thời gian, ví dụ request mỗi giây hoặc mỗi phút.
- **Queue limit** giới hạn số công việc đang chờ xử lý.

Ba giới hạn này không thay thế nhau. Rate limit có thể cho phép nhiều request đến trong một burst; concurrency limit chặn số việc chạy đồng thời; queue limit ngăn các việc chưa chạy tích tụ vô hạn.

| Cơ chế | Ví dụ | Khi vượt giới hạn |
| --- | --- | --- |
| Concurrency | Tối đa 20 tác vụ render đang chạy | Chờ trong queue có giới hạn hoặc từ chối. |
| Rate | Tối đa 60 request/phút cho một API key | Trả HTTP 429 và có thể kèm `Retry-After`. |
| Queue | Tối đa 100 job chờ | Từ chối nhận job mới hoặc trả trạng thái quá tải. |

### 4.2. Semaphore và worker pool

Semaphore giới hạn số tác vụ cùng giữ một tài nguyên. Worker pool có số worker cố định lấy việc từ queue. Đây là hai mẫu phổ biến để kiểm soát concurrency:

```text
Incoming jobs
    │
    ▼
Bounded queue (tối đa Q jobs)
    │
    ▼
Worker pool (tối đa N workers)
    │
    ▼
Dependency / CPU / file parser
```

Khi queue đầy, hệ thống phải có hành vi rõ ràng: từ chối, trả lỗi quá tải, yêu cầu client thử lại sau hoặc lưu vào một hàng đợi bền vững có quota. Không tạo một queue trong bộ nhớ không giới hạn để che giấu tình trạng quá tải.

Ví dụ pseudocode cho semaphore:

```ts
const renderSlots = new Semaphore(4);

async function renderDocument(input: DocumentInput, signal: AbortSignal) {
  const release = await renderSlots.acquire({ signal, timeoutMs: 200 });
  try {
    return await renderWithLimits(input, {
      signal,
      timeoutMs: 5000,
      maxMemoryBytes: 128 * 1024 * 1024
    });
  } finally {
    release();
  }
}
```

`Semaphore`, `renderWithLimits` và các tham số trên là minh họa, không phải API có sẵn của TypeScript. `acquire` cần hỗ trợ hủy khi request hết deadline; `release` phải luôn được gọi trong `finally`, kể cả khi parser lỗi hoặc timeout. Timeout chờ slot và timeout xử lý là hai ngân sách khác nhau.

### 4.3. Giới hạn theo dependency và bulkhead

Không nên dùng một giới hạn concurrency duy nhất cho toàn ứng dụng. Nếu một dịch vụ tìm kiếm chậm, nó không nên chiếm hết worker khiến đăng nhập hoặc endpoint thanh toán không thể chạy. Dùng bulkhead: chia pool/queue/connection theo dependency hoặc nhóm công việc.

Các tài nguyên nên được giới hạn riêng khi có nguy cơ tranh chấp:

- Database connection pool và số query chạy đồng thời.
- Mỗi dịch vụ HTTP bên ngoài, với giới hạn riêng theo host hoặc API.
- CPU-bound parser, image processing, export và mã hóa.
- Background worker theo loại job và mức ưu tiên.
- Tác vụ nặng của một tenant hoặc user để tránh ảnh hưởng tenant khác.

Đặt giới hạn tổng và giới hạn từng nhóm. Nếu mỗi nhóm có pool riêng nhưng tổng số worker vượt khả năng máy, các pool vẫn có thể làm cạn tài nguyên. Cần tính cả tổng kết nối, thread, file descriptor và bộ nhớ.

### 4.4. Công bằng giữa user và tenant

Giới hạn toàn cục bảo vệ hệ thống nhưng có thể để một tenant chiếm phần lớn capacity. Với API đa tenant, cân nhắc quota hoặc concurrency limit theo user, tenant, API key và loại công việc. Kết hợp quota riêng với giới hạn toàn cục để tránh một nhóm chiếm toàn bộ tài nguyên.

Chính sách cần tránh tạo ra khóa hoặc counter không giới hạn theo ID do client tự tạo. Chỉ dùng principal/key đã xác thực, giới hạn số bucket được giữ và đặt TTL. Với tác vụ dài, ghi nhận owner và quota ở hàng đợi bền vững.

### 4.5. Hành vi khi quá tải

Khi không còn capacity, ứng dụng cần phản hồi có kiểm soát:

- Trả HTTP 429 Too Many Requests cho giới hạn theo client/user khi phù hợp.
- Trả HTTP 503 Service Unavailable khi dịch vụ không thể nhận thêm việc tạm thời; có thể kèm `Retry-After`.
- Không giữ connection và worker vô thời hạn chỉ để chờ một slot.
- Không trả stack trace, thông tin nội bộ hoặc trạng thái dependency nhạy cảm.
- Ghi metrics về số lần bị từ chối, queue depth, thời gian chờ và nguyên nhân.
- Có chính sách ưu tiên cho health check, traffic quản trị hoặc thao tác phục hồi nếu kiến trúc cần, nhưng phải tránh tạo đường vòng không được kiểm soát.

Không phản hồi `200 OK` khi công việc chưa được nhận hoặc bị loại bỏ. Nếu API nhận job bất đồng bộ, trả mã và trạng thái rõ ràng, ví dụ `202 Accepted` cùng job ID chỉ khi job đã được lưu bền vững và hệ thống đã nhận trách nhiệm xử lý.

## 5. Kết hợp ba giới hạn thành ngân sách tài nguyên

Timeout, memory và concurrency cần được thiết kế cùng nhau. Có thể lập ngân sách cho mỗi loại công việc:

| Loại công việc | Timeout/deadline | Memory | Concurrency/queue |
| --- | --- | --- | --- |
| API đọc ngắn | Deadline ngắn theo SLA | Giới hạn body/response và số bản ghi | Giới hạn request đồng thời, DB pool |
| Tìm kiếm/báo cáo | Deadline riêng; truy vấn có statement timeout | Page size và số dòng export giới hạn | Pool riêng, queue có giới hạn hoặc chuyển background |
| Upload tệp | Tổng thời gian và idle timeout | Stream, max bytes, buffer nhỏ | Giới hạn upload đồng thời theo user và toàn cục |
| Parse/convert tệp | Deadline theo loại tệp | Giới hạn parser, pixel/page/archive expansion | Worker pool cô lập, queue bounded |
| Background job | Job deadline và heartbeat | Memory limit theo worker/job | Worker count và queue quota |

Ví dụ minh họa: một dịch vụ chuyển đổi PDF có thể giới hạn kích thước tệp đầu vào, số trang, thời gian parse, memory cho mỗi worker và số worker đồng thời. Nếu chỉ giới hạn kích thước upload mà không giới hạn số trang hoặc concurrency, nhiều tệp vừa phải vẫn có thể làm cạn bộ nhớ.

### 5.1. Ước lượng capacity

Một phép ước lượng ban đầu cho bộ nhớ request là:

\[M_{requests} \approx C \times M_{per\ request}\]

Trong đó `C` là số request đang xử lý đồng thời và `M_per request` là bộ nhớ đỉnh trung bình hoặc percentile phù hợp của mỗi request. Cần cộng thêm heap nền, cache, connection pool, buffer, worker và phần dự phòng cho spike.

Với một dependency, throughput xấp xỉ có liên hệ với concurrency và thời gian xử lý trung bình theo định luật Little:

\[L = \lambda W\]

Trong đó `L` là số việc trung bình trong hệ thống, `λ` là throughput và `W` là thời gian trung bình trong hệ thống. Khi latency tăng, số việc đang tồn tại có thể tăng nếu arrival rate không đổi. Đây là lý do queue cần giới hạn và timeout cần được thực thi.

Các công thức chỉ giúp ước lượng. Hãy đo p95/p99 latency, peak memory, CPU, queue wait, số kết nối và tỷ lệ lỗi dưới tải đại diện. Không chọn concurrency chỉ từ số core CPU nếu workload chủ yếu chờ I/O hoặc mỗi job tiêu tốn nhiều RAM.

### 5.2. Tránh timeout và retry tạo hiệu ứng dây chuyền

Khi dependency chậm, request ở upstream chờ lâu, giữ connection và worker; queue tăng; client timeout rồi retry; dependency nhận thêm tải. Vòng lặp này có thể tạo cascading failure.

Giảm rủi ro bằng cách:

1. Đặt deadline end-to-end và timeout cho từng dependency.
2. Giới hạn concurrency và queue ở mỗi ranh giới.
3. Hủy công việc khi request không còn cần kết quả, nếu thao tác có thể hủy an toàn.
4. Retry có giới hạn, backoff, jitter và idempotency.
5. Dùng circuit breaker/bulkhead để cô lập dependency lỗi.
6. Trả lỗi quá tải sớm thay vì tích lũy thêm việc không thể xử lý.

## 6. Giới hạn tài nguyên tại các ranh giới triển khai

Kiểm soát cần được áp dụng xuyên suốt các lớp, vì mỗi lớp nhìn thấy một phần khác nhau của workload:

- **CDN/WAF/API gateway**: giới hạn request rate, header/body size, số kết nối, thời gian đọc header/body và các mẫu traffic bất thường.
- **Reverse proxy/web server**: giới hạn request body, buffer, connection, idle timeout và thời gian ghi response.
- **Application server**: giới hạn request đồng thời, queue, thread/event-loop workload, parser và deadline.
- **Database**: connection pool, statement timeout, transaction timeout, query/resource governor và giới hạn kết quả.
- **Message broker/worker**: queue quota, consumer count, prefetch, job timeout, retry/dead-letter và giới hạn payload.
- **Container/orchestrator/OS**: memory/CPU quota, process/thread, file descriptor, ephemeral storage và restart policy.

Không dựa vào một lớp duy nhất. Gateway có thể giới hạn body nhưng worker nền vẫn có thể nhận job độc hại từ queue; container có memory limit nhưng không ngăn queue nội bộ tăng vô hạn; database có statement timeout nhưng ứng dụng vẫn cần deadline và xử lý cancellation.

## 7. Quan sát và vận hành

Giới hạn chỉ có ích khi được đo và vận hành đúng. Theo dõi các chỉ số:

- Request duration p50/p95/p99, timeout count và tỷ lệ hủy.
- Số request đang xử lý, số slot đang dùng, số tác vụ chờ và queue wait time.
- Heap, RSS/container memory, allocation rate, garbage collection pause và OOM event.
- CPU, event-loop lag, thread pool saturation và số file descriptor/socket.
- Database active connections, pool wait, query duration và statement timeout.
- Dependency latency/error, retry count, circuit breaker state và HTTP 429/503.
- Upload bytes, bytes sau giải nén, số trang/pixel/entry và thời gian parse theo loại tệp.

Dùng metrics có nhãn được kiểm soát như endpoint, loại job và dependency. Tránh dùng user ID, tenant ID, URL đầy đủ hoặc input tùy ý làm label có cardinality cao; chúng có thể làm hệ thống metrics tự cạn bộ nhớ. Có thể ghi định danh trong log có cấu trúc với kiểm soát truy cập và redaction phù hợp.

Log timeout và quá tải cần đủ thông tin để điều tra nhưng không ghi token, cookie, nội dung tệp, dữ liệu cá nhân hoặc payload nhạy cảm. Trả lỗi ổn định cho client, giữ chi tiết kỹ thuật trong telemetry nội bộ.

### 7.1. Cấu hình và thay đổi giới hạn

Đưa giới hạn vào cấu hình có kiểm soát, ghi rõ đơn vị, phạm vi áp dụng và giá trị mặc định. Ví dụ `request_timeout_ms`, `max_body_bytes`, `max_json_depth`, `max_concurrent_exports` dễ review hơn một số không có đơn vị.

Khi thay đổi giới hạn:

- Kiểm tra tác động đến peak memory, CPU, latency, dependency và chi phí.
- Triển khai theo môi trường/canary khi phù hợp; theo dõi OOM, queue và timeout sau thay đổi.
- Tránh cho client truyền trực tiếp giá trị timeout, memory hoặc concurrency mà server dùng làm cấu hình thực thi.
- Có ngưỡng tối đa ở server để một lỗi cấu hình không mở giới hạn vô hạn.
- Ghi nhận ai thay đổi, lý do và cách rollback.

Không tự động tăng concurrency hoặc memory vô hạn khi thấy queue tăng. Điều đó có thể chuyển nghẽn từ ứng dụng sang database hoặc dependency. Trước tiên xác định bottleneck, sau đó thay đổi một giới hạn có đo lường.

## 8. Ví dụ luồng xử lý có giới hạn

Giả sử endpoint nhận yêu cầu tạo bản xem trước cho một tài liệu do người dùng upload. Một thiết kế có kiểm soát có thể làm như sau:

```text
1. Gateway kiểm tra kích thước request, tốc độ upload và idle timeout.
2. Ứng dụng xác thực actor, kiểm tra quota và schema metadata.
3. Nội dung được stream vào vùng cách ly; đếm tổng byte và hủy nếu vượt giới hạn.
4. Tệp được đưa vào queue có giới hạn; nếu queue đầy thì từ chối nhận.
5. Worker pool chạy parser trong container có CPU, memory và deadline riêng.
6. Parser giới hạn số trang/pixel/entry và kiểm tra cancellation.
7. Kết quả được lưu sau khi kiểm tra; response chỉ trả job ID/trạng thái cần thiết.
8. Metrics ghi thời gian, memory peak, queue wait và kết quả mà không ghi nội dung bí mật.
```

Trong thiết kế này, việc nhận upload không đồng nghĩa parser bắt đầu ngay trên request thread. Queue có giới hạn ngăn việc tích tụ không kiểm soát; worker cô lập giới hạn ảnh hưởng của một tệp lỗi; deadline và cancellation tránh giữ tài nguyên sau khi công việc hết hạn.

## 9. Các lỗi thiết kế thường gặp

| Lỗi | Tác động | Cách khắc phục |
| --- | --- | --- |
| Không đặt timeout cho outbound call | Worker/socket bị giữ vô hạn khi dependency treo. | Connection/read/request timeout và deadline tổng. |
| Chỉ trả 504 mà không hủy công việc | Query hoặc tác vụ vẫn chạy và tiếp tục tiêu tốn tài nguyên. | Propagate cancellation và cấu hình timeout ở dependency. |
| Retry vô hạn hoặc retry ở nhiều tầng | Khuếch đại tải và tạo cascading failure. | Giới hạn retry trong deadline, backoff, jitter và idempotency. |
| Đọc toàn bộ upload vào RAM | Một tệp lớn hoặc nhiều upload đồng thời làm cạn bộ nhớ. | Giới hạn byte, streaming và backpressure. |
| Chỉ giới hạn kích thước archive nén | Archive bomb tạo đầu ra giải nén rất lớn. | Giới hạn bytes sau giải nén, entry, tỷ lệ và thời gian parse. |
| Queue không giới hạn | Công việc chờ tích tụ và heap tăng dần. | Bounded queue, quota và từ chối sớm. |
| Không giới hạn concurrency theo dependency | Một dịch vụ chậm chiếm hết connection/worker. | Semaphore, pool riêng và bulkhead. |
| Chỉ có rate limit | Burst vẫn có thể tạo quá nhiều tác vụ đồng thời hoặc queue lớn. | Kết hợp rate, concurrency và queue limit. |
| Chỉ dựa vào memory limit container | Một request có thể làm ảnh hưởng toàn bộ process trước khi bị OOM-kill. | Per-request/per-worker budget và giới hạn tổng. |
| Metrics dùng ID tùy ý làm label | Cardinality cao làm hệ thống quan sát tốn bộ nhớ. | Dùng nhãn hữu hạn, định danh chi tiết ở log có kiểm soát. |

## 10. Kiểm thử và checklist review

Kiểm thử giới hạn phải xác minh cả hành vi bình thường, trường hợp vượt ngưỡng và khả năng phục hồi sau khi tải giảm. Một checklist review:

- [ ] Có deadline tổng cho request và timeout phù hợp cho connect/read/write, database statement và background job.
- [ ] Deadline hoặc cancellation được truyền xuống các lời gọi con; công việc có thể hủy được dừng khi hết hạn.
- [ ] Retry có giới hạn, backoff/jitter, idempotency và nằm trong ngân sách thời gian ban đầu.
- [ ] Body, header, JSON depth, số phần tử, multipart và upload có giới hạn rõ ràng ở gateway và ứng dụng.
- [ ] Parser/file processor có memory, CPU, thời gian, số trang/pixel/entry và kích thước sau giải nén được giới hạn.
- [ ] Dữ liệu lớn được stream khi phù hợp; buffer và queue có backpressure/bound.
- [ ] Cache, session, queue và cấu trúc dữ liệu trong bộ nhớ có quota, TTL hoặc eviction.
- [ ] Concurrency được giới hạn theo endpoint, dependency, worker pool và toàn hệ thống.
- [ ] Có rate limit và queue limit riêng; hành vi 429/503 hoặc từ chối job được định nghĩa.
- [ ] Có quota công bằng theo user/tenant khi cần và vẫn giữ giới hạn tổng.
- [ ] Database pool, outbound connections, thread/event-loop và file descriptor được theo dõi.
- [ ] Metrics không dùng input tùy ý làm label cardinality cao; log không chứa bí mật.
- [ ] Có test tải đồng thời, dependency chậm, client ngắt kết nối, queue đầy, payload quá lớn, archive bomb và worker hết memory.
- [ ] Sau khi quá tải kết thúc, queue và latency trở về bình thường; hệ thống không cần restart thủ công ngoài chính sách.

Trong load test, tăng tải từ từ để quan sát điểm bão hòa thay vì chỉ chạy một mức cực lớn. Kiểm tra p95/p99, memory peak, queue depth và tỷ lệ lỗi. Thử dependency chậm hoặc mất kết nối; xác nhận timeout, circuit breaker và bulkhead hoạt động. Thử gửi payload vượt giới hạn và bảo đảm request bị từ chối trước khi chiếm nhiều tài nguyên. Kiểm tra rằng worker đã được giải phóng sau timeout và slot concurrency được trả lại kể cả khi exception xảy ra.

## Kết luận

Timeout, memory limit và concurrency limit là ba lớp kiểm soát bổ sung để bảo vệ ứng dụng trước workload không tin cậy và sự cố dependency. Deadline tổng cùng cancellation giới hạn thời gian giữ tài nguyên; giới hạn body, streaming, backpressure và memory budget kiểm soát dữ liệu trong RAM; semaphore, worker pool và bounded queue kiểm soát số việc đang chạy hoặc chờ. Kết hợp chúng với rate limit, retry có ngân sách, bulkhead, quota và telemetry giúp hệ thống từ chối tải vượt khả năng một cách có kiểm soát, thay vì để quá tải lan rộng thành sự cố toàn dịch vụ.
