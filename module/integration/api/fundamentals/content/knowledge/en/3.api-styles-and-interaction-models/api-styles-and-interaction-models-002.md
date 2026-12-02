# Mô hình request–response đồng bộ và sự phụ thuộc theo thời gian

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích một tương tác **request–response đồng bộ** diễn ra từ lúc client gửi yêu cầu đến khi nhận kết quả hoặc hết thời gian chờ.
- Phân biệt **chờ kết quả nghiệp vụ**, **chờ phản hồi giao thức** và **chặn luồng thực thi**; nhận biết vì sao dùng `async/await` không tự biến một API thành giao tiếp bất đồng bộ.
- Phân tích **phụ thuộc theo thời gian (temporal coupling)**: độ trễ, tính sẵn sàng và thời hạn của các thành phần liên quan đến nhau như thế nào.
- Thiết kế thời hạn xử lý, timeout, retry, xử lý lỗi và khả năng giảm cấp dịch vụ cho một chuỗi lời gọi API.
- Quyết định khi nào cần phản hồi đồng bộ và khi nào nên trả mã công việc để xử lý bất đồng bộ.

## 1. Mô hình request–response đồng bộ là gì?

Trong mô hình **request–response**, một bên đóng vai trò **client** gửi yêu cầu đến một bên đóng vai trò **server**; server xử lý và gửi phản hồi tương ứng. Yêu cầu thường mang thông tin cần xử lý, ví dụ phương thức HTTP, đường dẫn, header, body và dữ liệu xác thực. Phản hồi thường cho biết trạng thái, metadata và kết quả hoặc thông tin lỗi.

Trong **tương tác đồng bộ về mặt nghiệp vụ**, bên gọi **cần biết kết quả của yêu cầu trước khi hoàn thành bước công việc hiện tại**. Ví dụ, khi khách nhấn “Áp dụng mã giảm giá”, giao diện chờ kết quả kiểm tra mã để hiển thị giá cuối cùng; khi khách xác nhận thanh toán, ứng dụng cần biết kết quả đã được xác minh trước khi hiển thị trạng thái thành công.

Một chu trình thông thường:

1. Client tạo request theo hợp đồng đã công bố.
2. Request đi qua đường truyền và có thể qua load balancer, API gateway hoặc proxy.
3. Server xác thực, kiểm tra dữ liệu, thực thi logic và có thể gọi các dịch vụ phía sau.
4. Server trả response chứa kết quả, mã lỗi hoặc trạng thái phù hợp.
5. Client giải mã response và quyết định bước tiếp theo.

```mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant C as Ứng dụng client
    participant A as API đơn hàng
    participant I as Dịch vụ tồn kho
    U->>C: Chọn sản phẩm và xác nhận
    C->>A: POST /v1/orders
    A->>I: Yêu cầu kiểm tra hoặc giữ hàng
    I-->>A: Kết quả tồn kho
    A-->>C: Phản hồi kết quả tạo đơn
    C-->>U: Hiển thị kết quả
```

Trong ví dụ trên, client cần phản hồi từ API đơn hàng để kết thúc thao tác trên giao diện. API đơn hàng lại cần kết quả từ dịch vụ tồn kho; vì vậy thời gian người dùng chờ bao gồm cả thời gian xử lý của phụ thuộc phía sau.

**“Đồng bộ” không bắt buộc có nghĩa một thread bị khóa.** Một chương trình JavaScript dùng `await fetch(...)` có thể nhường event loop để xử lý công việc khác trong lúc chờ mạng. Tuy nhiên, về mặt hợp đồng nghiệp vụ, request hiện tại vẫn đang **đợi kết quả**. Tương tự, việc dùng HTTP không mặc nhiên nói lên toàn bộ quy trình xử lý là đồng bộ: server có thể trả `202 Accepted` sau khi nhận một công việc và xử lý kết quả về sau.

### 1.1. Ví dụ hợp đồng HTTP

Một API tra cứu phí vận chuyển có thể nhận:

```http
GET /v1/shipping/quotes?weightKg=2&destination=HCM HTTP/1.1
Host: shipping.example.test
Accept: application/json
Authorization: Bearer <access-token>
```

Nếu tính được phí trong thời gian chấp nhận được:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-Id: req-7f3a

{"feeVnd":30000,"currency":"VND"}
```

Nếu đầu vào không hợp lệ, API có thể trả phản hồi lỗi có cấu trúc, ví dụ:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{"type":"about:blank","title":"Invalid request","status":400,
 "detail":"weightKg must be greater than 0"}
```

Các endpoint và số liệu là minh họa. Trong API thực tế, cần quy định chặt chẽ kiểu dữ liệu, đơn vị, phạm vi giá trị, mã lỗi và ý nghĩa từng trạng thái. `400` biểu thị yêu cầu không hợp lệ trong ví dụ này; một API khác có thể chọn `422` cho lỗi kiểm tra ngữ nghĩa, miễn hợp đồng nhất quán.

## 2. Sự phụ thuộc theo thời gian: khái niệm cốt lõi

**Phụ thuộc theo thời gian (temporal coupling)** xảy ra khi một hoạt động chỉ tiến triển đúng yêu cầu nếu những bên liên quan **đang sẵn sàng và phản hồi trong một khoảng thời gian nhất định**. Trong request–response đồng bộ, client phải nhận đủ thông tin cần thiết trước deadline; một sự cố hoặc chậm trễ ở server có thể trực tiếp kéo dài hay làm thất bại thao tác của client.

Hãy hình dung một thao tác **xác nhận đơn hàng** gồm API đơn hàng, dịch vụ tồn kho và dịch vụ tính giá. API đơn hàng nhận request khi hai dịch vụ phía sau đều có thể truy cập. Nếu giá trả về ngay nhưng tồn kho dừng phản hồi, API đơn hàng vẫn không thể xác nhận kết quả nếu hợp đồng yêu cầu đủ hai thông tin.

```mermaid
flowchart LR
    C[Client] -->|Đợi kết quả| O[API đơn hàng]
    O -->|Đợi tồn kho| I[Dịch vụ tồn kho]
    O -->|Đợi giá| P[Dịch vụ tính giá]
    I --> D1[(Dữ liệu kho)]
    P --> D2[(Bảng giá)]
```

Cần phân biệt ba loại phụ thuộc:

| Loại phụ thuộc | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Phụ thuộc chức năng** | Thành phần nào cung cấp dữ liệu hoặc hành vi cần thiết? | API đơn hàng cần dữ liệu tồn kho để quyết định có bán được không. |
| **Phụ thuộc triển khai** | Thành phần nào phải được phát hành hoặc cấu hình cùng nhau? | Thay đổi giao diện thư viện cục bộ có thể cần build lại ứng dụng sử dụng. |
| **Phụ thuộc theo thời gian** | Thành phần nào phải hoạt động và trả kết quả *ngay trong cửa sổ chờ hiện tại*? | Dịch vụ kho chậm 5 giây khiến request tạo đơn vượt deadline 2 giây. |

Tách dịch vụ giúp triển khai độc lập nhưng **không tự loại bỏ phụ thuộc theo thời gian** nếu request nghiệp vụ vẫn phải chờ dữ liệu của dịch vụ đó. Ngược lại, một hệ thống đơn khối có thể có phụ thuộc thời gian vào cơ sở dữ liệu hoặc dịch vụ thanh toán bên ngoài. Đây là đặc tính của **luồng xử lý**, không chỉ của kiến trúc microservices.

### 2.1. Cộng dồn độ trễ qua chuỗi gọi

Nếu lời gọi phải được thực hiện **tuần tự**, thời gian đầu cuối xấp xỉ tổng độ trễ của các bước cộng thêm overhead:

\[
T_{\text{total}} \approx T_{\text{gateway}} + T_A + T_B + T_C + T_{\text{overhead}}
\]

Ví dụ, API đơn hàng cần gọi tính giá 250 ms, sau đó tra tồn kho 300 ms, rồi thanh toán 400 ms. Riêng ba bước tuần tự đã mất khoảng **950 ms**, chưa kể xác thực, xử lý ứng dụng và thời gian mạng khác.

Nếu **tính giá** và **tra cứu khả dụng kho** độc lập, có thể chạy song song để giảm thời gian chờ:

\[
T_{\text{parallel}} \approx \max(T_{\text{pricing}},T_{\text{inventory}})
\]

Theo số minh họa, hai lời gọi 250 ms và 300 ms hoàn tất sau khoảng **300 ms**, so với **550 ms** nếu tuần tự. Nhưng xử lý song song không thay đổi điều kiện nghiệp vụ: nếu cả hai kết quả đều bắt buộc, vẫn phải xử lý trường hợp một bên thất bại. Không thực hiện thanh toán khi điều kiện xác nhận đơn chưa được thỏa mãn.

Đây là **ước lượng thời gian cho một lượt chạy**, không phải công thức suy ra percentile. Không thể cộng hoặc lấy max các giá trị p95 từng dịch vụ rồi coi kết quả là p95 chính xác của toàn bộ hệ thống; cần đo phân phối độ trễ đầu cuối.

### 2.2. Phụ thuộc tính sẵn sàng

Nếu một request bắt buộc cả ba dịch vụ đều thành công, bất kỳ dịch vụ nào thất bại đều có thể làm request thất bại. Trong một mô hình đơn giản **giả định lỗi của các dịch vụ độc lập**:

\[
P(\text{thành công toàn bộ}) = P(A)\times P(B)\times P(C)
\]

Nếu mỗi dịch vụ thành công với xác suất 99,9% trong một request, xác suất cả ba cùng thành công xấp xỉ:

\[
0{,}999^3 \approx 0{,}997003 = 99{,}7003\%
\]

Đây là ví dụ xác suất có điều kiện giả định, **không phải SLA thực tế**. Lỗi chia sẻ hạ tầng, dữ liệu và các cơ chế retry có thể tạo tương quan giữa những lần thất bại. Điểm cần nhớ: **một luồng đồng bộ yêu cầu nhiều phụ thuộc bắt buộc thường nhạy cảm hơn với sự cố của từng phụ thuộc**. Khi một kết quả chỉ mang tính bổ trợ, thiết kế fallback có thể cho phép hoàn thành chức năng chính.

### 2.3. Chờ lâu còn tiêu tốn tài nguyên

Ngay cả khi ứng dụng dùng I/O bất đồng bộ và không giữ riêng một thread cho mỗi request, request đang chờ vẫn có thể chiếm kết nối, bộ nhớ, slot concurrency, transaction hoặc các quota khác. Khi lưu lượng tăng, độ trễ cao khiến số request đồng thời tăng; từ đó tăng nguy cơ hàng đợi dài và quá tải.

Theo dạng gần đúng của **định luật Little** trong trạng thái ổn định:

\[
L=\lambda W
\]

Trong đó `L` là số yêu cầu trung bình đang ở trong hệ thống, `λ` là tốc độ request trung bình và `W` là thời gian ở trong hệ thống. Với **100 request/giây** và **2 giây** thời gian xử lý trung bình, có thể có khoảng **200 request đang trong hệ thống**. Nếu độ trễ tăng lên **10 giây** trong khi tốc độ vào giữ nguyên, con số tăng lên khoảng **1.000**. Các con số chỉ minh họa cho điều kiện đo phù hợp; chúng cho thấy nguyên nhân một dịch vụ chậm có thể kéo theo nghẽn tài nguyên ở các dịch vụ chờ nó.

## 3. Deadline, timeout và các trạng thái không chắc chắn

### 3.1. Phân biệt timeout với deadline

- **Timeout**: giới hạn thời gian chờ cho một thao tác, ví dụ gọi tồn kho tối đa 300 ms.
- **Deadline**: thời điểm muộn nhất mà toàn bộ công việc phải hoàn tất, ví dụ request của người dùng phải kết thúc trước mốc 1,2 giây sau khi bắt đầu.
- **Time budget**: lượng thời gian còn lại để các bước phía sau sử dụng trước deadline.

Một request có nhiều tầng nếu mỗi tầng đặt timeout độc lập là **3 giây** có thể kéo dài vượt xa **3 giây** khi các lời gọi diễn ra tuần tự. Vì vậy cần phân phối ngân sách thời gian từ đầu cuối và kiểm tra **thời gian còn lại**, thay vì khởi động một timeout đầy đủ tại mỗi chặng.

Ví dụ ngân sách thiết kế cho một request có deadline **1.200 ms**:

| Thành phần | Ngân sách minh họa |
| --- | ---: |
| Gateway, xác thực và định tuyến | 80 ms |
| Xử lý nội bộ tại API đơn hàng | 100 ms |
| Tính giá và kiểm tra kho, **song song** | max(250, 300) = 300 ms |
| Thao tác thanh toán sau các bước bắt buộc | 400 ms |
| Tạo và gửi phản hồi | 70 ms |
| Dự phòng biến động | 100 ms |
| **Tổng kế hoạch** | **1.050 ms** |

Như vậy còn **150 ms** so với deadline 1.200 ms. Giá trị ở bảng là ngân sách giả định, chưa phản ánh biến động tải và phân phối tail latency. Ngân sách phải được kiểm chứng bằng quan sát thực tế, và một lời gọi không cần thiết không nên được cấp hết thời gian còn lại.

### 3.2. Không nhận được phản hồi khác với thất bại nghiệp vụ

Xét một request tạo đơn:

```mermaid
sequenceDiagram
    participant C as Client
    participant O as API đơn hàng
    participant D as Cơ sở dữ liệu
    C->>O: POST /orders
    O->>D: Ghi đơn hàng
    D-->>O: Ghi thành công
    Note over O,C: Kết nối đứt hoặc phản hồi đến quá muộn
    O--xC: Response không đến client
    Note over C: Client thấy timeout, chưa rõ đơn đã tạo
```

Client có thể gặp timeout trong ít nhất ba hoàn cảnh: request chưa tới server; server nhận request nhưng chưa thực hiện xong; hoặc server **đã hoàn thành xử lý nhưng phản hồi thất lạc**. Chỉ từ tín hiệu timeout, client thường **không đủ thông tin** để khẳng định thao tác chưa xảy ra.

Điều này đặc biệt quan trọng với các thao tác có tác dụng phụ như tạo đơn, trừ tiền, giữ chỗ, gửi email hay trừ tồn kho. Gửi lại một request bất kỳ có thể tạo bản ghi hoặc giao dịch trùng.

Một thiết kế an toàn hơn cho thao tác tạo đơn qua mạng thường kết hợp:

1. **Idempotency key** do client tạo riêng cho một ý định nghiệp vụ, được gửi lại **cùng key và cùng payload** nếu phải thử lại.
2. Server lưu liên hệ giữa key, thông tin yêu cầu và kết quả đã xử lý, theo phạm vi và thời hạn được công bố; **từ chối dùng lại một key với payload khác**.
3. Endpoint **tra cứu trạng thái** bằng mã yêu cầu hoặc mã đơn khi client không biết kết quả sau timeout.
4. Retry có giới hạn, dùng backoff và jitter, và chỉ được áp dụng khi hợp đồng cho phép.

Idempotency key **không tự được HTTP cung cấp**; đó là cơ chế hai phía phải chủ động thiết kế và thực thi đúng, bao gồm xử lý đồng thời, lưu kết quả và phạm vi key. `GET` thường được thiết kế an toàn theo ngữ nghĩa HTTP, trong khi `POST` có thể tạo tác dụng phụ; tuy nhiên vẫn cần đọc hợp đồng endpoint cụ thể trước khi retry.

### 3.3. Ví dụ giới hạn thời gian chờ trong mã client

```ts
type ShippingQuote = { feeVnd: number; currency: "VND" };

async function getShippingQuote(
  weightKg: number,
  destination: string,
  timeoutMs = 800
): Promise<ShippingQuote> {
  const token = process.env.SHIPPING_API_TOKEN;
  if (!token) throw new Error("MISSING_API_TOKEN");

  const url = new URL("https://shipping.example.test/v1/shipping/quotes");
  url.searchParams.set("weightKg", String(weightKg));
  url.searchParams.set("destination", destination);

  const response = await fetch(url, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${token}`,
    },
    signal: AbortSignal.timeout(timeoutMs),
  });

  if (!response.ok) {
    throw new Error(`SHIPPING_HTTP_${response.status}`);
  }

  const data: unknown = await response.json();
  if (
    typeof data !== "object" || data === null ||
    !("feeVnd" in data) || typeof data.feeVnd !== "number" ||
    !Number.isFinite(data.feeVnd) || data.feeVnd < 0 ||
    !("currency" in data) || data.currency !== "VND"
  ) {
    throw new Error("INVALID_SHIPPING_RESPONSE");
  }

  return { feeVnd: data.feeVnd, currency: "VND" };
}
```

Ví dụ dùng runtime Node.js có `fetch` và `AbortSignal.timeout`. `AbortSignal.timeout(timeoutMs)` giúp giới hạn chờ ở client; **không bảo đảm server dừng mọi xử lý** sau khi client hủy request. Đoạn mã minh họa timeout, kiểm tra HTTP và cấu trúc phản hồi; hệ thống thật cần xử lý các loại lỗi riêng, đo thời gian, retry theo hợp đồng và truyền deadline còn lại xuống các chặng khi cần. Token chỉ lấy từ cấu hình an toàn; không ghi token vào log.

## 4. Cơ chế giảm rủi ro cho chuỗi phụ thuộc đồng bộ

### 4.1. Giới hạn độ trễ và truyền ngân sách

Tại điểm vào, hệ thống xác định thời hạn chấp nhận được theo trải nghiệm người dùng hoặc SLA. Mỗi tầng chỉ được dùng một phần của ngân sách còn lại cho xử lý nội bộ và các phụ thuộc. Với luồng có nhiều hop, cần tránh để deadline của tầng sau vượt deadline của tầng trước.

Các hệ thống có thể truyền **deadline** hoặc **remaining timeout** qua header/metadata theo hợp đồng. Khi dùng thời điểm tuyệt đối trên nhiều máy, cần cân nhắc sai lệch đồng hồ; khi dùng khoảng thời gian còn lại, phải trừ thời gian đã tiêu hao. Nên dự trù một khoảng để đóng request, ghi nhận trạng thái và gửi phản hồi.

### 4.2. Retry có kiểm soát

Retry đôi khi giúp vượt qua lỗi tạm thời, nhưng **không phải mọi lỗi đều đáng thử lại**. Lỗi đầu vào do client gây ra thường không tự hết; lỗi quá tải có thể nghiêm trọng hơn nếu tất cả client đồng loạt retry. Lựa chọn retry phụ thuộc vào loại thao tác, khả năng chống trùng, mã lỗi, ngân sách còn lại và tải hệ thống.

Ví dụ thực tế: một API gateway và hai dịch vụ phía sau cùng retry mỗi request **3 lần**. Trong trường hợp xấu, sự phối hợp thiếu kiểm soát có thể nhân số lần gọi tới phụ thuộc cuối lên **27 lần** cho một yêu cầu ban đầu. Con số `3 × 3 × 3` minh họa rủi ro **khuếch đại tải**; vì vậy nên quy định cấp nào có quyền retry, số lần tối đa và cách dừng khi hết deadline. Dùng **exponential backoff có jitter** và tôn trọng `Retry-After` khi được công bố phù hợp.

### 4.3. Giới hạn và cô lập tài nguyên

Các kỹ thuật thường dùng:

- **Concurrency limit / bulkhead:** giới hạn số request đang dùng một phụ thuộc, tránh để một kết nối chậm chiếm toàn bộ tài nguyên của hệ thống khác.
- **Circuit breaker:** tạm thời ngừng gọi phụ thuộc đang lỗi liên tiếp và kiểm tra phục hồi theo chính sách, tránh liên tục dồn tải vào nơi không hoạt động.
- **Rate limiting và backpressure:** giảm lượng công việc nhận vào hoặc báo bên gọi cần gửi chậm lại khi quá tải.
- **Load shedding:** từ chối có kiểm soát những yêu cầu không thể phục vụ đúng hạn, thay vì để tất cả cùng chờ rồi timeout.
- **Fallback có giới hạn:** trả dữ liệu cache hoặc bỏ trường bổ trợ khi nghiệp vụ cho phép; **không** giả định một thao tác thanh toán hoặc giữ hàng đã thành công chỉ để giữ tỷ lệ phản hồi tốt.

Đây là các cơ chế giảm ảnh hưởng sự cố, không xóa được phụ thuộc nghiệp vụ. Khi dịch vụ kho là nguồn xác nhận duy nhất cho việc giữ hàng, việc bỏ qua kho có thể gây bán vượt tồn và vi phạm hợp đồng đặt hàng.

### 4.4. Quan sát độ trễ từ đầu đến cuối

Chỉ đo thời gian xử lý của riêng một endpoint là chưa đủ. Cần theo dõi tối thiểu: số request, tỷ lệ thành công/lỗi, độ trễ đầu cuối, p50/p95/p99, timeout, retry, số kết nối/request đang chờ, độ dài hàng đợi và độ trễ từng phụ thuộc.

Sử dụng **request ID / correlation ID** hoặc **distributed tracing** để nối các chặng của một yêu cầu. Log cần thể hiện nguyên nhân và thời điểm lỗi nhưng không lộ mật khẩu, token hay dữ liệu cá nhân. Khi thấy tăng timeout ở API đơn hàng, trace có thể chỉ ra nguyên nhân thật là dịch vụ tồn kho hoặc pool kết nối đã bão hòa.

## 5. Đọc kết quả HTTP đúng với trạng thái của tương tác

| Phản hồi / hiện tượng | Cách hiểu ở góc độ request–response |
| --- | --- |
| **200 OK**, **201 Created** | Request đã được xử lý thành công theo hợp đồng; `201` thường cho biết tài nguyên được tạo. |
| **400 Bad Request**, **422 Unprocessable Content** | Client gửi đầu vào không hợp lệ hoặc không được chấp nhận theo quy tắc; cần sửa yêu cầu, không retry nguyên trạng vô hạn. |
| **401 Unauthorized**, **403 Forbidden** | Cần kiểm tra xác thực hoặc quyền truy cập; timeout không giải quyết được lỗi quyền. |
| **429 Too Many Requests** | Client vượt giới hạn lưu lượng; có thể dùng `Retry-After` khi được cung cấp và phù hợp. |
| **503 Service Unavailable** | Dịch vụ tạm thời không thể đáp ứng, ví dụ quá tải hoặc bảo trì; có thể công bố `Retry-After`. |
| **504 Gateway Timeout** | Gateway/proxy không nhận phản hồi kịp thời từ upstream. Không phải mọi timeout do client quan sát đều trở thành HTTP 504. |
| **Client timeout / mất kết nối** | Client chưa nhận được kết quả đáng tin cậy; server có thể đã xử lý thành công. |
| **202 Accepted** | Yêu cầu đã được chấp nhận để xử lý, **chưa khẳng định tác vụ nghiệp vụ hoàn tất**; phù hợp khi chuyển sang xử lý nền kèm cách theo dõi trạng thái. |

Với API đồng bộ, **hợp đồng lỗi** cần mô tả rõ mã trạng thái, mã lỗi nghiệp vụ, khả năng retry và trạng thái của các tác dụng phụ. Một response `500` đơn thuần không giúp client quyết định có nên tạo lại đơn hoặc thanh toán lần nữa hay không.

## 6. Đồng bộ, bất đồng bộ và những cách kết hợp

Có ít nhất ba khía cạnh dễ bị gọi chung là “sync/async”:

| Khía cạnh | Đồng bộ | Bất đồng bộ |
| --- | --- | --- |
| **Luồng lập trình** | Một thread có thể chờ chặn trong lúc gọi hàm hoặc I/O. | Dùng callback, event loop, future/Promise, coroutine để chờ mà không nhất thiết chặn thread. |
| **Hợp đồng tương tác** | Bước nghiệp vụ hiện tại cần kết quả trước khi tiếp tục. | Bên gọi nhận xác nhận tiếp nhận rồi hoàn tất bước khác; kết quả chính có thể tới sau. |
| **Phân phối kết quả** | Response của yêu cầu hiện tại chứa kết quả nghiệp vụ. | Qua polling, webhook, event, hàng đợi hoặc một lần gọi khác. |

Ví dụ, đoạn code `await fetch("/v1/shipping/quotes")` thuộc cách viết lập trình bất đồng bộ, nhưng **thao tác tra cứu phí vẫn là request–response cần kết quả ngay**. Ngược lại, `POST /v1/reports` có thể trả `202 Accepted` và `jobId`, sau đó client hỏi `GET /v1/reports/jobs/{jobId}`; kết quả báo cáo được xử lý ngoài vòng chờ ban đầu.

### 6.1. Khi không cần chờ toàn bộ tác vụ

Một yêu cầu xuất báo cáo mất vài phút khó phù hợp với request–response chờ kết quả trực tiếp. Có thể thiết kế:

```http
POST /v1/reports HTTP/1.1
Host: reporting.example.test
Content-Type: application/json
Idempotency-Key: rpt-2026-001

{"from":"2026-11-01","to":"2026-11-30"}
```

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/report-jobs/job-42

{"jobId":"job-42","status":"queued"}
```

Sau đó client kiểm tra trạng thái:

```http
GET /v1/report-jobs/job-42 HTTP/1.1
Host: reporting.example.test
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"jobId":"job-42","status":"completed",
 "downloadUrl":"/v1/reports/report-42"}
```

Mô hình này giảm thời gian phải giữ request ban đầu mở, nhưng tạo những trách nhiệm mới: lưu trạng thái job, kiểm soát truy cập vào kết quả, quy định thời hạn lưu trữ, xử lý công việc trùng, lỗi cuối cùng, retry worker và cách thông báo hoàn tất. `202` chỉ xác nhận chấp nhận xử lý, không phải chứng chỉ công việc đã hoàn tất thành công.

### 6.2. Chọn cách phản hồi theo yêu cầu nghiệp vụ

| Nhu cầu | Mô hình thường phù hợp | Lý do |
| --- | --- | --- |
| Kiểm tra một mã giảm giá hoặc lấy báo giá trong vài trăm mili giây | Request–response đồng bộ | Người dùng cần kết quả ngay để ra quyết định tiếp theo. |
| Kiểm tra quyền truy cập trước khi mở tài nguyên | Request–response đồng bộ | Bước sau chỉ được thực hiện nếu quyền được xác nhận. |
| Xuất báo cáo hoặc xử lý tệp lớn mất vài phút | Nhận job và trả `202`, theo dõi bằng polling/webhook | Tránh giữ request mở rất lâu; quản lý kết quả ngoài vòng chờ. |
| Gửi email sau khi đơn đã được xác nhận | Queue/event hoặc job nền | Email không nhất thiết phải chặn việc trả kết quả đặt hàng. |
| Yêu cầu thanh toán qua nhà cung cấp có trạng thái chờ xác nhận | Phối hợp phản hồi ban đầu và đối soát trạng thái sau đó | Tránh khẳng định thành công khi kết quả chưa chắc chắn; xử lý callback/webhook và trạng thái trung gian. |

**Không có một lựa chọn phù hợp cho mọi bước.** Một luồng tích hợp thường có tương tác đồng bộ ở những quyết định cần ngay, kết hợp tác vụ bất đồng bộ ở các việc tốn thời gian hoặc có thể hoàn thành về sau.

## 7. Tình huống thiết kế: đặt hàng qua nhiều hệ thống

Giả sử hệ thống thương mại điện tử phải kiểm tra giá, kiểm tra tình trạng kho và tạo yêu cầu thanh toán. Người dùng kỳ vọng nhìn thấy phản hồi sớm; tuy nhiên giao dịch thanh toán có thể mất lâu hoặc có trạng thái chờ xác nhận.

**Phương án ban đầu:** API nhận `POST /checkout`, lần lượt gọi dịch vụ giá, kho, thanh toán và gửi email trước khi phản hồi. Khi dịch vụ email chậm 8 giây, khách hàng nhìn thấy checkout quay mãi mặc dù đơn đã được tạo. Client timeout có thể khiến họ bấm lại, dẫn đến xử lý trùng nếu server không chống trùng.

**Phương án cải tiến theo nhu cầu nghiệp vụ:**

1. API tiếp nhận `POST /checkout` cùng định danh thao tác/idempotency key; xác thực và kiểm tra đầu vào.
2. Tra cứu những thông tin độc lập như giá và khả dụng kho song song nếu nghiệp vụ cho phép, mỗi bước có budget rõ ràng.
3. Giữ hàng và khởi tạo thanh toán theo quy tắc nhất quán, ghi trạng thái đơn có thể tra cứu được; không gọi thanh toán lại tùy tiện sau timeout.
4. Nếu có xác nhận cuối cùng trong deadline, trả trạng thái thành công hoặc từ chối rõ ràng theo hợp đồng.
5. Nếu kết quả chưa được xác nhận nhưng hệ thống đã tiếp nhận công việc, trả trạng thái trung gian đã được định nghĩa (chẳng hạn `202` và mã theo dõi) và cung cấp khả năng truy vấn hoặc nhận callback về sau.
6. Chuyển việc gửi email thành tác vụ nền, có chính sách gửi lại và chống trùng theo ý định nghiệp vụ.

Thiết kế này cần quy định **mốc nào thật sự được coi là hoàn tất**: “đã nhận yêu cầu”, “đã giữ tồn”, “đã xác minh thanh toán” và “đơn đã xác nhận” không đồng nghĩa. Client phải hiển thị đúng trạng thái đã được server xác minh, kể cả khi mạng bị gián đoạn.

### 7.1. Phân tích sự cố timeout

Giả sử API cho phép xử lý tối đa 1,2 giây. Dịch vụ kho mất 300 ms, dịch vụ thanh toán mất 1,4 giây. Nếu kho hoàn tất trước khi gọi thanh toán, request không thể hoàn tất trong 1,2 giây chỉ bằng tăng thời gian chờ tại gateway; tăng timeout sẽ khiến người dùng đợi lâu hơn và có thể chiếm thêm tài nguyên.

Các hướng cần cân nhắc là: rút ngắn đường xử lý cần thiết, thay đổi mức chờ hợp lý theo trải nghiệm, hoặc chuyển sang **xác nhận trạng thái về sau** nếu hành vi nghiệp vụ cho phép. Trước khi chuyển sang bất đồng bộ, hãy làm rõ hiệu lực của việc giữ hàng, cách hủy/hoàn tác và đối soát thanh toán. Không thể giải quyết tính nhất quán chỉ bằng việc trả `202`.

## 8. Bài tập vận dụng

**Bối cảnh:** Một endpoint cần nhận kết quả từ dịch vụ A, B và C mới tạo được bản tổng hợp. A mất 120 ms, B mất 280 ms, C mất 200 ms. Phần xử lý và giao tiếp khác mất 100 ms. Giả sử độ trễ ổn định trong lần chạy đang xét và ba lời gọi không phụ thuộc dữ liệu lẫn nhau.

1. Nếu gọi A, B, C **tuần tự**, thời gian dự kiến là bao nhiêu?
2. Nếu gọi **song song**, thời gian dự kiến là bao nhiêu?
3. Nếu B timeout nhưng bản tổng hợp bắt buộc đủ ba kết quả, API có thể trả `200 OK` với kết quả đầy đủ không?
4. Nếu một request `POST` thanh toán timeout sau 1 giây, client nên xử lý thế nào?
5. Nếu việc tạo báo cáo mất 3 phút, bạn chọn mô hình tương tác nào và sẽ công bố hợp đồng trạng thái ra sao?

**Gợi ý đáp án:**

1. Tuần tự: `120 + 280 + 200 + 100 = 700 ms`.
2. Song song: `max(120, 280, 200) + 100 = 380 ms`, bỏ qua overhead điều phối bổ sung. Điều này chỉ đúng khi ba lời gọi đủ độc lập.
3. **Không**, nếu hợp đồng yêu cầu cả ba dữ liệu và không có fallback được phép. Cần trả lỗi phù hợp hoặc thay đổi hợp đồng để hỗ trợ dữ liệu một phần với trạng thái rõ ràng.
4. **Không suy ra thanh toán thất bại hoặc chưa diễn ra** từ timeout. Tra cứu trạng thái/đối soát với định danh nghiệp vụ; chỉ retry theo cơ chế idempotency và hợp đồng nhà cung cấp.
5. Thường trả `202 Accepted` và `jobId`, cung cấp endpoint tra trạng thái `queued/running/completed/failed`, quy định cách lấy kết quả, quyền truy cập, lỗi cuối cùng và thời hạn lưu trạng thái.

## 9. Checklist trước khi chọn request–response đồng bộ

- Người gọi **có thật sự cần kết quả ngay** để thực hiện bước tiếp theo không?
- Kết quả nào **bắt buộc**, kết quả nào có thể lấy về sau hoặc dùng fallback?
- Đã đo độ trễ **đầu cuối** và từng phụ thuộc, kể cả p95/p99 khi tải tăng chưa?
- Đã thiết kế **deadline**, ngân sách còn lại và timeout hợp lý cho từng chặng chưa?
- Khi client timeout, có cách **xác minh tác dụng phụ đã xảy ra** hay không?
- Nếu retry, thao tác có an toàn/idempotent và có giới hạn thử lại để tránh khuếch đại tải không?
- Có cơ chế giới hạn tài nguyên, giảm cấp chức năng và phản hồi lỗi rõ ràng khi phụ thuộc chậm không?
- Hợp đồng request/response đã mô tả dữ liệu, mã trạng thái, lỗi, bảo mật, quan sát và khả năng tương thích chưa?

## Kết luận

Mô hình request–response đồng bộ phù hợp khi một bước công việc **cần kết quả trong thời gian ngắn để tiếp tục**. Đổi lại, người gọi phụ thuộc vào việc server và những dịch vụ bắt buộc phía sau **sẵn sàng cùng lúc, xử lý đủ nhanh và trả về kết quả trong deadline**.

Thiết kế API tích hợp tốt cần coi thời gian là một phần của hợp đồng: có timeout và deadline rõ ràng; tách lỗi giao tiếp khỏi kết quả nghiệp vụ; bảo đảm thao tác có tác dụng phụ không bị thực hiện trùng; và dùng tương tác bất đồng bộ khi quy trình có thể nhận kết quả về sau. Các quyết định này ảnh hưởng trực tiếp đến **độ tin cậy, hiệu năng, bảo mật và khả năng tương thích** của hệ thống.
