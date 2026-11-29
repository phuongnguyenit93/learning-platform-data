# Từ thao tác người dùng đến yêu cầu mạng và kết quả trả về

## 1. Bức tranh tổng thể: người dùng bấm nút thì điều gì thật sự diễn ra?

Khách hàng mở trang sản phẩm, xem giá sổ tay mã `P-42` rồi nhấn **Đặt mua 2 cuốn**. Trên giao diện, đó là hai thao tác rất ngắn. Ở phía sau có thể là một chuỗi công việc:

1. Trình duyệt hoặc ứng dụng tiếp nhận thao tác người dùng.
2. Mã giao diện quyết định **có cần gọi mạng hay không** và chuẩn bị dữ liệu.
3. HTTP client xác định URL, method, header và body; kết nối đến đúng máy chủ hoặc tái sử dụng kết nối.
4. Request đi qua mạng, có thể qua CDN, proxy hoặc API gateway, tới server phụ trách.
5. Server xác thực, kiểm tra dữ liệu, thực thi nghiệp vụ rồi tạo response.
6. HTTP client nhận status, header và body; mã giao diện diễn giải kết quả, hiển thị thành công, lỗi hoặc trạng thái đang chờ.

Đây là hành trình trung tâm của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**: hiểu giao tiếp client–server từ URL đến method, status code, header, body, phiên bản giao thức, kết nối, cache, redirect, content negotiation và lỗi truyền tải.

**Cần phân biệt ngay:** thao tác người dùng **không đồng nghĩa chắc chắn có một HTTP request**. Một nút có thể chỉ mở menu ở phía client; dữ liệu có thể lấy từ bộ nhớ hoặc cache; một thao tác khác có thể tạo nhiều request; còn một HTTP request có thể phát sinh tự động mà không có thao tác trực tiếp, chẳng hạn tải ảnh hoặc làm mới dữ liệu định kỳ.

Trong bài này, ta theo một kịch bản giả định:

| Thành phần | Giá trị |
|---|---|
| Website người dùng mở | `https://shop.example` |
| API đọc sản phẩm | `GET /api/v1/products/P-42` |
| API tạo đơn hàng | `POST /api/v1/orders` |
| Sản phẩm | Sổ tay `P-42`, giá hiển thị 120.000 VND/cuốn |
| Số lượng cần đặt | `2` |
| Kết quả thành công giả định | Đơn `O-501`, trạng thái `pending_payment` |

Tên miền `.example` và tất cả dữ liệu đều phục vụ minh họa, **không phải API có thật**. Các lời gọi ở ví dụ JavaScript dùng đường dẫn tương đối cùng origin `https://shop.example` để tập trung vào luồng HTTP.

## 2. Sơ đồ toàn bộ hành trình

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant UI as Giao diện trình duyệt
    participant H as HTTP client / bộ nhớ đệm
    participant G as Gateway / reverse proxy
    participant P as Dịch vụ sản phẩm
    participant O as Dịch vụ đơn hàng
    U->>UI: Mở trang P-42
    UI->>H: fetch GET /api/v1/products/P-42
    alt Cache đủ mới
        H-->>UI: Trả representation đã lưu
    else Cần gọi qua mạng
        H->>G: HTTP GET
        G->>P: Định tuyến request
        P-->>G: 200 OK + JSON sản phẩm
        G-->>H: Response
        H-->>UI: Status, header, body
    end
    UI-->>U: Hiển thị tên, giá, số lượng
    U->>UI: Nhấn Đặt mua 2 cuốn
    UI->>UI: Kiểm tra input và chuyển trạng thái đang gửi
    UI->>H: fetch POST /api/v1/orders + JSON
    H->>G: HTTP POST
    G->>O: Định tuyến và kiểm tra yêu cầu
    O-->>G: 201 Created + dữ liệu đơn
    G-->>H: Response
    H-->>UI: Status, header, body
    UI-->>U: Hiện O-501 đang chờ thanh toán
```

Sơ đồ dùng HTTP theo cách trao đổi request–response. Thực tế, các bước DNS, kết nối, TLS, kiểm tra quyền, truy cập cơ sở dữ liệu và xử lý cache có thể diễn ra ở những lớp hoặc máy khác nhau. Mỗi lời gọi có vòng đời riêng; một `GET` thành công **không cam kết** `POST` tiếp theo sẽ thành công.

## 3. Giai đoạn 1 — sự kiện giao diện được biến thành ý định

Trên web, một hành động có thể được xử lý theo ba kiểu thường gặp:

| Thao tác giao diện | Cơ chế điển hình | Điều người học cần chú ý |
|---|---|---|
| Nhấn liên kết `<a href="/products/P-42">` | Trình duyệt điều hướng và có thể tải tài liệu mới. | Browser quản lý navigation, cache, redirect và tải tài nguyên phụ. |
| Gửi HTML `<form>` | Browser có thể tạo request `GET` hoặc `POST` theo `method`/`action`. | Kiểu body thường là form encoding hoặc multipart theo `enctype`. |
| Nhấn nút do JavaScript xử lý | Event handler gọi `fetch`/XMLHttpRequest hoặc thư viện HTTP. | Ứng dụng tự quản lý loading, error, parse JSON và cập nhật UI. |

Với giao diện kiểu SPA, một nút có thể được xử lý như sau:

```javascript
const button = document.querySelector("#reload-product");

button.addEventListener("click", async () => {
  const response = await fetch("/api/v1/products/P-42", {
    headers: { Accept: "application/json" }
  });
  console.log(response.status);
});
```

Đây là ví dụ đơn giản: người dùng click → trình duyệt phát sinh sự kiện `click` → callback gọi `fetch` → browser chuẩn bị lời gọi HTTP. `fetch` trả một **Promise**; `await` chờ kết quả bất đồng bộ của lời gọi, không có nghĩa JavaScript khóa toàn bộ trình duyệt cho đến khi nhận response.

Ở ứng dụng thật, một handler nên đặt trạng thái đang tải, xử lý lỗi HTTP, lỗi mạng, việc hủy request, và đảm bảo không cập nhật UI đã bị thay thế bởi thao tác mới. Phần sau sẽ xây dựng handler đầy đủ hơn.

### Khi nào click không tạo request?

- Dữ liệu đã có trong state của ứng dụng và không cần tải lại.
- Service worker hoặc HTTP cache cung cấp response phù hợp mà không truy cập origin.
- Người dùng nhấn một thành phần chỉ đổi hiển thị ở phía client.
- Logic kiểm tra đầu vào từ chối gửi, ví dụ số lượng bằng 0.

Vì vậy khi debug, cần quan sát **event handler và Network panel** chứ không suy ra request từ việc giao diện có nút bấm.

## 4. Giai đoạn 2 — client tạo URL, method, header và body

Khi tải sản phẩm `P-42`, client cần trả lời: “Gọi tài nguyên nào và muốn làm gì với nó?”

### URL xác định đích

Ví dụ URL đầy đủ:

```text
https://shop.example/api/v1/products/P-42?currency=VND
```

| Thành phần | Giá trị | Vai trò |
|---|---|---|
| Scheme | `https` | Dùng HTTP qua kết nối bảo mật. |
| Host | `shop.example` | Tên miền đích. |
| Port | Ngầm định `443` | Cổng HTTPS mặc định nếu URL không ghi port. |
| Path | `/api/v1/products/P-42` | Chọn tài nguyên hoặc điểm cuối của API. |
| Query | `currency=VND` | Tham số do hợp đồng API định nghĩa. |

Fragment như `#reviews` được xử lý phía client và **không gửi trong HTTP request**. Tránh đặt token, mật khẩu hoặc dữ liệu nhạy cảm trong query vì URL có thể đi vào lịch sử trình duyệt, log gateway và công cụ theo dõi.

### Dạng request HTTP/1.1 để người học đọc

```http
GET /api/v1/products/P-42?currency=VND HTTP/1.1
Host: shop.example
Accept: application/json
Accept-Language: vi

```

Trong dạng thông điệp HTTP/1.1:

- **Request line:** `GET` là method; tiếp theo là request target và phiên bản HTTP.
- **Headers:** `Host` xác định host đích; `Accept` là kiểu representation mong nhận; `Accept-Language` là ngôn ngữ ưu tiên.
- **Dòng trống:** ngăn cách phần header với body. Request `GET` này **không có body**.

Một số thư viện bổ sung header tự động; những ví dụ trong tài liệu lược bỏ chi tiết đóng khung truyền tải. HTTP/2 và HTTP/3 không gửi request line dạng văn bản như trên, nhưng **ngữ nghĩa của method, target và header tương ứng vẫn giữ nguyên**.

### Khác biệt giữa yêu cầu đọc và yêu cầu ghi

| Lời gọi | Mục tiêu | Body | Đặc tính cần nhớ |
|---|---|---|---|
| `GET /api/v1/products/P-42` | Đọc representation sản phẩm. | Thường không có. | Safe, idempotent theo ngữ nghĩa HTTP. |
| `POST /api/v1/orders` | Yêu cầu xử lý và tạo đơn. | Thường là JSON đơn hàng. | Không bảo đảm idempotent mặc định. |

`GET` có ngữ nghĩa *safe*: client không yêu cầu thay đổi trạng thái nghiệp vụ; ghi log và thống kê vẫn có thể diễn ra. *Idempotent* có nghĩa việc lặp lại cùng yêu cầu có tác động dự kiến tương đương gửi một lần. Nó không bảo đảm dữ liệu `GET` lần nào cũng giống nhau, vì giá hoặc tồn kho có thể thay đổi.

## 5. Giai đoạn 3 — từ URL đến kết nối và gói tin

Sau khi ứng dụng đã mô tả request, browser/HTTP client cần đưa nó tới nơi có thể xử lý. Trình tự tổng quát:

```mermaid
flowchart TD
    A[Nhận URL HTTPS] --> B[Kiểm tra cache và khả năng dùng kết nối sẵn có]
    B --> C{Cần kết nối mới?}
    C -- Có --> D[Phân giải tên miền nếu cần]
    D --> E[Thiết lập kết nối và bảo mật TLS / QUIC]
    C -- Không --> F[Chuẩn bị gửi request]
    E --> F
    F --> G[Truyền request]
    G --> H[Nhận response hoặc lỗi]
```

Các bước không nhất thiết luôn xảy ra đúng một lần hay theo một đường duy nhất. Browser có thể đã có bản ghi DNS, đã có kết nối, có proxy hoặc dùng cache. Với HTTP/3, cơ chế thiết lập dựa trên QUIC khác TCP; trình tự phía trên chỉ thể hiện các **quyết định logic**, không phải bản ghi packet capture cố định.

| Thành phần | Công dụng | Nếu xảy ra lỗi |
|---|---|---|
| DNS | Phân giải tên miền thành địa chỉ dùng để kết nối khi cần. | Lỗi phân giải tên; có thể chưa có HTTP response. |
| TCP | Cung cấp luồng byte đáng tin cậy cho HTTP/1.1 và HTTP/2 thông dụng. | Không mở được kết nối hoặc kết nối bị ngắt. |
| TLS | Mã hóa và xác thực kết nối HTTPS theo cấu hình. | Lỗi chứng chỉ hoặc handshake; chưa có HTTP response. |
| QUIC | Truyền tải cho HTTP/3 trên UDP, tích hợp TLS 1.3 và nhiều stream. | Có thể xuất hiện lỗi thiết lập hoặc mất kết nối. |
| HTTP | Truyền ngữ nghĩa request/response qua kênh đã chọn. | Có thể nhận mã HTTP `4xx/5xx`, hoặc không nhận được response. |

**HTTPS không phải phiên bản HTTP.** HTTP/1.1 có thể dùng TLS; HTTP/2 trên web thường dùng TLS; HTTP/3 sử dụng QUIC với TLS 1.3 tích hợp. HTTPS bảo vệ dữ liệu khi truyền trên chặng được mã hóa, nhưng server vẫn phải xác thực người dùng và phân quyền truy cập.

### Một request có bắt buộc mở kết nối mới?

Không. HTTP/1.1 cho phép giữ kết nối để tái sử dụng; HTTP/2 dùng frame nhị phân và multiplex nhiều stream qua một kết nối TCP; HTTP/3 multiplex stream qua QUIC, giúp giảm ảnh hưởng chặn giữa các stream khi mất gói. Hai request dùng chung kết nối vẫn là **hai tương tác HTTP và hai quyết định nghiệp vụ riêng**.

## 6. Giai đoạn 4 — proxy, gateway và server nhận request

Một request từ trình duyệt có thể đi qua nhiều lớp:

```mermaid
flowchart LR
    C[Browser] --> G[CDN / Reverse proxy]
    G --> A[API Gateway]
    A --> P[Product service]
    A --> O[Order service]
    P --> D[(Product data)]
    O --> E[(Order data)]
```

Trong ví dụ, path `/api/v1/products/...` được gateway chuyển đến dịch vụ sản phẩm, còn `/api/v1/orders` được chuyển đến dịch vụ đơn hàng. Gateway có thể thêm một request ID hoặc truyền trace context, xác thực sơ bộ, giới hạn tốc độ và định tuyến theo phiên bản API.

Server thường thực hiện các bước:

1. Xác định endpoint và method được hỗ trợ.
2. Xác thực danh tính và kiểm tra quyền với tài nguyên đích.
3. Kiểm tra query, header, body, schema và ràng buộc dữ liệu.
4. Thực hiện logic nghiệp vụ, có thể gọi database hoặc dịch vụ khác.
5. Chọn status code, response headers, representation và gửi response về client.

**HTTP không quyết định logic giá hay tồn kho.** Nó chỉ cung cấp ngôn ngữ giao tiếp. Việc server trả giá nào, cho phép đặt bao nhiêu, có tạo đơn hay không đều do hợp đồng và nghiệp vụ quyết định.

### Server có thể là client của server khác

Khi Order service gọi Inventory service để kiểm tra và giữ tồn kho, Order service là **server đối với request tạo đơn từ gateway**, đồng thời là **client đối với Inventory service**. Mỗi lời gọi phụ có timeout, status và khả năng lỗi riêng. Thời gian chờ tổng có thể tăng vì chuỗi phụ thuộc này.

## 7. Giai đoạn 5 — response GET được tạo và trở về

Giả sử dịch vụ sản phẩm trả representation dạng JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30
ETag: "p42-v3"
Vary: Accept-Language

{"id":"P-42","name":"Notebook A5","price":120000,"currency":"VND","available":3}
```

Hãy đọc response từ trên xuống:

| Thành phần | Điều client biết được |
|---|---|
| `200 OK` | Server báo request đọc đã xử lý thành công theo ngữ nghĩa HTTP. |
| `Content-Type: application/json` | Body là JSON; client có thể parse theo schema API. |
| `Cache-Control: private, max-age=30` | Cache riêng tư có thể dùng lại response trong khoảng thời gian fresh phù hợp. |
| `ETag: "p42-v3"` | Validator để xác thực lại representation đã lưu. |
| `Vary: Accept-Language` | Cache cần xét giá trị ngôn ngữ yêu cầu khi lựa chọn bản đã lưu. |
| `price`, `available` | Dữ liệu nghiệp vụ được gửi trong JSON response tại thời điểm representation này. |

Response có thể đi qua gateway rồi mới tới trình duyệt. Trình duyệt có thể giải nén body nếu `Content-Encoding` được sử dụng và thư viện HTTP có hỗ trợ. **HTTP status không xác nhận JSON có đúng schema ứng dụng mong muốn**: client vẫn phải kiểm tra các trường quan trọng trước khi dùng.

Body response là representation của **resource** sản phẩm. Resource là khái niệm “sản phẩm P-42”; JSON chỉ là một biểu diễn của nó, có thể thay đổi theo thời gian. Vì thế `available: 3` là dữ liệu để hiển thị, **không phải cam kết giữ ba sản phẩm** cho người vừa mở trang.

## 8. Giai đoạn 6 — mã giao diện chuyển response thành trạng thái hiển thị

Trong ứng dụng web, lời gọi mạng thường nối với các trạng thái giao diện:

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Loading: Người dùng mở / tải lại
    Loading --> Success: Response hợp lệ + parse thành công
    Loading --> Empty: Không có dữ liệu theo hợp đồng
    Loading --> Error: HTTP error / lỗi mạng / dữ liệu sai
    Success --> Loading: Người dùng làm mới
    Error --> Loading: Thử lại
    Empty --> Loading: Thử lại
```

Ví dụ JavaScript sử dụng Fetch API:

```javascript
async function loadProduct(productId) {
  const url = "/api/v1/products/" + encodeURIComponent(productId);
  const response = await fetch(url, {
    method: "GET",
    headers: { Accept: "application/json" }
  });

  // fetch() vẫn trả Response nếu server phản hồi HTTP 404 hay 503.
  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  const mediaType = response.headers.get("Content-Type") || "";
  if (!mediaType.toLowerCase().includes("application/json")) {
    throw new Error("Response không phải JSON như hợp đồng");
  }

  const product = await response.json();
  if (typeof product.price !== "number" ||
      typeof product.available !== "number") {
    throw new Error("Dữ liệu sản phẩm thiếu trường hợp lệ");
  }
  return product;
}
```

Hàm trả về dữ liệu; lớp UI có thể dùng kết quả để cập nhật DOM hoặc state của framework:

```javascript
async function showProduct() {
  const status = document.querySelector("#product-status");
  status.textContent = "Đang tải sản phẩm...";

  try {
    const product = await loadProduct("P-42");
    status.textContent =
      product.price.toLocaleString("vi-VN") + " VND, còn " +
      product.available + " sản phẩm";
  } catch (error) {
    status.textContent = "Không tải được sản phẩm. Hãy thử lại.";
    console.error(error);
  }
}
```

Điểm quan trọng: `fetch` chỉ **thành công về mạng và nhận response** khi Promise được resolve. Với status `404` hoặc `503`, Promise của `fetch` thường **không tự reject**; cần kiểm tra `response.ok` hoặc `response.status`. Ngược lại, lỗi DNS/TLS/kết nối có thể khiến `fetch` reject trước khi có Response. Việc đọc hoặc parse body cũng có thể thất bại riêng.

Nếu HTML cần hiển thị văn bản do server gửi, ưu tiên API của DOM như `textContent` cho dữ liệu không tin cậy, tránh ghép trực tiếp chuỗi chưa được xử lý vào `innerHTML`.

## 9. Giai đoạn 7 — nhấn “Đặt mua”: kiểm tra dữ liệu và tạo POST

Sau khi người dùng thấy giá, chọn số lượng `2`, lớp UI cần kiểm tra thao tác và tạo request **thay đổi trạng thái**. Một HTTP/1.1 request minh họa:

```http
POST /api/v1/orders HTTP/1.1
Host: shop.example
Content-Type: application/json
Accept: application/json
Idempotency-Key: checkout-P42-intent-501

{"sku":"P-42","quantity":2}
```

Ở đây:

- `POST` biểu diễn yêu cầu endpoint đơn hàng xử lý payload; việc tạo đơn là nghiệp vụ theo hợp đồng API.
- `Content-Type: application/json` mô tả **body request đang gửi**, trong khi `Accept: application/json` nói client muốn **nhận JSON**.
- Body chứa mã hàng và số lượng; giá chốt cuối cùng phải do **server** xác định và xác thực.
- `Idempotency-Key` là header theo **quy ước API giả định**, giúp server nhận ra cùng một ý định khi phải gửi lại. Nó chỉ có tác dụng nếu server **thực sự triển khai** cơ chế khử trùng lặp và lưu kết quả.

Giao diện có thể ngăn click liên tiếp bằng cách khóa nút khi đang gửi, nhưng chỉ khóa nút **không đủ bảo đảm** tránh tạo hai đơn: client có thể refresh, chạy trên nhiều thiết bị hoặc bị mất response. Cơ chế chống lặp phải được quyết định tại server theo hợp đồng nghiệp vụ.

### Server xử lý POST có thể trả gì?

Một response thành công giả định:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/v1/orders/O-501
Cache-Control: no-store

{"id":"O-501","status":"pending_payment","quantity":2,"total":240000,"currency":"VND"}
```

**`201 Created`** báo tài nguyên đơn đã được tạo. **`Location`** cung cấp URI của đơn hàng. Body chứa trạng thái **`pending_payment`**, nghĩa là đơn đang chờ thanh toán — **không được hiển thị “Thanh toán thành công”** chỉ vì nhận `201`.

Nếu đơn được đưa vào xử lý nền, một API khác có thể trả `202 Accepted` cùng mã tác vụ để client tra cứu sau. `202` xác nhận đã tiếp nhận, **chưa bảo đảm xử lý xong**. Nếu tồn kho không đủ, API giả định có thể trả `409 Conflict` kèm thông tin còn bao nhiêu sản phẩm.

## 10. Bắt lỗi đúng chỗ trong UI khi tạo đơn

Một handler tạo đơn cần phân biệt: **lỗi đầu vào**, **HTTP error đã nhận response**, **lỗi đọc/parse body** và **lỗi truyền tải chưa có response**.

```javascript
async function placeOrder(quantity, idempotencyKey) {
  if (!Number.isInteger(quantity) || quantity <= 0) {
    throw new Error("Số lượng không hợp lệ");
  }

  const response = await fetch("/api/v1/orders", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
      "Idempotency-Key": idempotencyKey
    },
    body: JSON.stringify({ sku: "P-42", quantity })
  });

  if (response.status === 409) {
    throw new Error("Không đủ hàng hoặc trạng thái đã thay đổi");
  }
  if (response.status === 429) {
    throw new Error("Đã vượt giới hạn tần suất; hãy thử lại sau");
  }
  if (!response.ok) {
    throw new Error("Server trả HTTP " + response.status);
  }
  if (response.status !== 201) {
    throw new Error("Kết quả khác hợp đồng tạo đơn dự kiến");
  }

  const order = await response.json();
  if (!order || typeof order.id !== "string") {
    throw new Error("Thiếu mã đơn hàng trong response");
  }
  return order;
}

// Sinh một khóa mới cho MỘT ý định đặt hàng.
// Nếu cần gửi lại chính ý định này, dùng lại khóa theo hợp đồng API.
const intentKey = "checkout-" + crypto.randomUUID();
```

Hàm ví dụ mô tả **API trả `201` khi tạo xong đơn**. Với API sử dụng `202`, cần thay logic bằng xử lý theo dõi tác vụ. Mã nguồn thực tế cần kiểm tra thêm timeout, quyền, CSRF/session, trạng thái của nút, thông tin lỗi chi tiết và xử lý tác vụ chưa rõ kết quả. Không dùng cùng khóa cho hai ý định mua khác nhau.

### Bảng ánh xạ response sang cách xử lý giao diện

| Tình huống | Điều HTTP client quan sát được | Giao diện nên làm gì? |
|---|---|---|
| `200 OK` khi `GET` | JSON sản phẩm hợp lệ | Hiển thị giá/tồn kho |
| `201 Created` khi `POST` | ID và trạng thái đơn | Hiển thị “Đã tạo đơn”, lưu ID để theo dõi |
| `202 Accepted` | Đã nhận tác vụ, chưa hoàn tất | Hiển thị “Đang xử lý”, theo dõi tiến độ |
| `204 No Content` | Thành công, không có body | Không gọi `response.json()` trên body rỗng |
| `400` / `422` | Request không hợp lệ | Hiển thị thông tin cần sửa theo hợp đồng |
| `401` / `403` | Thiếu xác thực hợp lệ / không có quyền | Hướng dẫn đăng nhập hoặc thông báo từ chối |
| `404` | Không tìm thấy tài nguyên | Hiển thị không tìm thấy, có thể quay lại danh sách |
| `409 Conflict` | Xung đột trạng thái, như hết hàng | Tải lại tồn kho, đề nghị chọn số lượng mới |
| `429 Too Many Requests` | Giới hạn tần suất | Tạm dừng, cân nhắc `Retry-After` |
| `500` / `502` / `503` / `504` | Lỗi phía server hoặc gateway | Báo gián đoạn; retry theo quy tắc an toàn |
| Không nhận được response | Lỗi DNS, TLS, mất kết nối, timeout | Không tự kết luận server chưa xử lý `POST` |

## 11. Cache: request được tạo nhưng có thể không đi tới server

Khi người dùng mở lại sản phẩm, browser/cache có thể trả representation đã lưu nếu chính sách cho phép. Ví dụ response:

```http
Cache-Control: private, max-age=30
ETag: "p42-v3"
```

Nếu cần xác thực lại representation, cache/client có thể gửi:

```http
GET /api/v1/products/P-42?currency=VND HTTP/1.1
Host: shop.example
If-None-Match: "p42-v3"

```

Nếu representation được chọn chưa đổi, server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v3"
Cache-Control: private, max-age=30

```

**`304` không có response body**. Cache tái sử dụng nội dung đã lưu. Khi gọi `fetch` thông thường, trình duyệt có thể xử lý việc xác thực cache ở tầng HTTP và cung cấp response sử dụng representation đã lưu cho ứng dụng; không nên mặc định code JavaScript lúc nào cũng trực tiếp nhận `304`.

- `no-store` hướng cache không lưu request/response theo chỉ thị.
- `no-cache` **cho phép lưu** nhưng yêu cầu xác thực lại trước khi tái sử dụng.
- `private` cho phép cache riêng tư lưu, không cho shared cache lưu response đó.
- Dữ liệu đơn hàng và thông tin cá nhân cần chính sách cache bảo vệ phù hợp.

Ngay cả khi trang hiển thị `available: 3` từ cache còn fresh, dữ liệu tồn kho **có thể đã thay đổi ở server**. Vì vậy POST tạo đơn phải kiểm tra lại.

## 12. Redirect và content negotiation thay đổi những gì client thấy

### Redirect: một thao tác có thể tạo thêm request

Giả sử server báo endpoint sản phẩm đã chuyển:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://shop.example/api/v2/products/P-42

```

Với `307` và `308`, khi theo redirect, client giữ method và body; `303 See Other` thường hướng client đọc tài nguyên khác bằng `GET`; với `301`/`302`, một số client có thể đổi `POST` thành `GET` do hành vi lịch sử. `304 Not Modified` không phải redirect.

Browser `fetch` mặc định có thể **tự đi theo redirect**, nên response mà mã ứng dụng cuối cùng nhận được có thể là response của URL đích. Có thể quan sát `response.redirected` và `response.url`, nhưng việc kiểm soát redirect nhạy cảm, đặc biệt với token và POST, phải được thiết kế trước ở tầng client/gateway. Không gửi credential sang origin không đáng tin cậy.

### Content negotiation: cùng URI có thể trả nhiều representation

Request:

```http
GET /api/v1/products/P-42 HTTP/1.1
Host: shop.example
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip, br

```

Server có thể chọn JSON, nội dung theo ngôn ngữ phù hợp và nén body. `Content-Type` mô tả media type thực trả; `Content-Language` mô tả ngôn ngữ; `Content-Encoding` mô tả content coding đã áp dụng. Nếu representation phụ thuộc header request, `Vary` giúp cache phân biệt các biến thể.

Phân biệt lỗi thương lượng: `406 Not Acceptable` thường liên quan kiểu response client chấp nhận, trong khi `415 Unsupported Media Type` liên quan kiểu **request body** server không hỗ trợ. Không nên suy ra body là JSON chỉ vì URL có `/api/`.

## 13. Khi mạng lỗi giữa lúc tạo đơn: trạng thái chưa chắc rõ ràng

Đây là tình huống không thể xử lý chỉ bằng cách nhìn thấy chữ “timeout”:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Ứng dụng
    participant S as Server đơn hàng
    U->>C: Nhấn Đặt hàng
    C->>S: POST /api/v1/orders + Idempotency-Key
    Note over S: Ghi đơn O-501 thành công
    S--xC: Response 201 bị mất trên mạng
    Note over C: Timeout, không biết đơn đã tạo hay chưa
    C-->>U: Trạng thái chưa xác định, cần kiểm tra
    C->>S: Tra cứu trạng thái theo mã yêu cầu/khóa nếu API hỗ trợ
    S-->>C: Xác nhận đơn O-501 đã tồn tại
    C-->>U: Hiển thị đơn đã tạo, không tạo đơn thứ hai
```

Lưu ý:

1. **Timeout phía client không phải HTTP status code.** Nếu không có response, client không nhận được status để đọc.
2. **`504 Gateway Timeout` khác timeout phía client:** `504` là response mà gateway đã thực sự tạo và gửi; upstream vẫn có thể đã xử lý một phần hoặc toàn bộ.
3. **Retry `GET`** thường có thể dựa vào ngữ nghĩa idempotent; **retry `POST`** cần biết hợp đồng chống lặp, hoặc kiểm tra trạng thái trước.
4. Với `Idempotency-Key`, server phải xác định phạm vi, thời gian hiệu lực, cách so khớp payload và xử lý request trùng. Việc client thêm header mà server không hiểu **không làm POST an toàn**.
5. Nếu retry được cho phép, nên giới hạn số lần, dùng exponential backoff kèm jitter và tôn trọng `Retry-After` khi phù hợp.

Hủy request ở trình duyệt (ví dụ `AbortController.abort()`) cũng **không chứng minh server đã hủy thao tác nghiệp vụ**. Request có thể đã đến server và hoàn tất trước khi client ngừng chờ.

## 14. Quan sát bằng Developer Tools: xác minh từng giai đoạn

Trong Chrome/Edge/Firefox, tab **Network** hỗ trợ theo dõi request khi mở trang và bấm nút. Tên mục hoặc cách hiển thị có thể khác nhau giữa trình duyệt/phiên bản, nhưng một quy trình hữu ích là:

1. Mở Developer Tools → **Network**, giữ tab mở và tải lại trang.
2. Lọc **Fetch/XHR** để tập trung vào API; lưu ý các request tải HTML, CSS, JS, ảnh cũng là HTTP.
3. Nhấn vào request `GET` và xem **Headers**: URL, method, status, response headers; kiểm tra query và `Accept`.
4. Xem **Preview/Response**: JSON thực tế có `price`, `available` và các trường hợp đồng hay không.
5. Mở phần **Timing** để đối chiếu các giai đoạn chờ, gửi, nhận và dùng kết quả từ cache hoặc service worker nếu có.
6. Nhấn **Đặt hàng** và xem request `POST`: request payload, `Content-Type`, response `201`/`409`/`5xx`.
7. Nếu thấy redirect, mở chuỗi request hoặc URL cuối; nếu thấy cache hit, kiểm tra nguồn bản lưu và header cache.
8. Nếu request thất bại và không có status, xem lỗi ở Console/Network và đối chiếu log backend bằng request ID/trace ID.

| Dấu hiệu trong công cụ | Gợi ý điều tra |
|---|---|
| Không thấy request sau khi click | Event handler có chạy không, client có bỏ qua lời gọi hoặc dùng dữ liệu cache không? |
| Request báo `404` | Kiểm tra path, query, môi trường và route của server. |
| Request `POST` báo `415` | Kiểm tra `Content-Type` và body thực gửi. |
| Server trả `200` nhưng UI lỗi | Kiểm tra parse JSON, schema, null, dữ liệu bất ngờ. |
| Request có `307` hoặc URL khác | Kiểm tra `Location`, redirect policy và method/body. |
| Lỗi CORS | Kiểm tra origin, preflight và CORS response headers, không đồng nhất với phân quyền. |
| `(failed)`, lỗi TLS hoặc timeout | Kiểm tra kết nối, chứng chỉ, DNS, gateway, log và việc request có đến server. |

**CORS** là chính sách bảo vệ phía trình duyệt khi JavaScript đọc response từ origin khác. Trong ví dụ này, UI dùng đường dẫn API cùng origin, nên luồng bình thường không cần CORS cross-origin. Nếu UI `https://shop.example` gọi `https://api.shop.example`, đó là **khác origin**; browser có thể thực hiện preflight `OPTIONS`, ví dụ khi gửi `POST` với `Content-Type: application/json`. Preflight thành công hoặc CORS cho phép **không thay thế** xác thực, phân quyền và bảo vệ CSRF cho những thao tác cần thiết.

## 15. Thực hành không cần giao diện: tái hiện các bước bằng curl

Các lệnh dùng host tài liệu giả định; phải thay bằng API thử nghiệm hợp lệ nếu muốn chạy thật.

### Đọc sản phẩm và quan sát header

```bash
curl -i 'https://shop.example/api/v1/products/P-42?currency=VND' \
  -H 'Accept: application/json' \
  -H 'Accept-Language: vi'
```

`-i` hiển thị response headers và body, giúp kiểm tra status, `Content-Type`, ETag và cache policy.

### Gửi yêu cầu tạo đơn

```bash
curl -i 'https://shop.example/api/v1/orders' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -H 'Idempotency-Key: checkout-demo-P42-501' \
  --data '{"sku":"P-42","quantity":2}'
```

`curl --data` thường dùng `POST` theo mặc định. API thực tế có thể yêu cầu xác thực, cookie/session hoặc header riêng; không gửi request tạo đơn vào môi trường sản xuất khi chưa rõ tác động.

### Xem kết nối và thời gian

```bash
curl -v 'https://shop.example/api/v1/products/P-42'
```

`-v` hiển thị thông tin request/response và kết nối; che token, cookie và thông tin nhạy cảm trước khi chia sẻ output. Một số công cụ dùng `000` để thể hiện không có mã HTTP nhận được; đó **không phải HTTP status**.

### Xác thực cache bằng ETag

```bash
curl -i 'https://shop.example/api/v1/products/P-42?currency=VND' \
  -H 'If-None-Match: "p42-v3"'
```

Nếu server hỗ trợ và representation chưa đổi, response có thể là `304` không body; nếu đã đổi, có thể nhận `200` với nội dung mới.

## 16. Liên hệ với Java HttpClient: cùng hành trình, khác lớp giao diện

Ứng dụng backend Java cũng có thể là HTTP client, dù không có người dùng click trực tiếp. Với Java 11+, `java.net.http.HttpClient` sử dụng cùng nguyên tắc URL, method, headers, status và body:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class HttpJourney {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://shop.example/api/v1/products/P-42"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response =
            client.send(request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP status = " + response.statusCode());
        System.out.println("Content-Type = " +
            response.headers().firstValue("Content-Type").orElse("(none)"));
        System.out.println("Body = " + response.body());
    }
}
```

Với `404` hoặc `503`, Java HttpClient thường vẫn trả `HttpResponse` để chương trình kiểm tra `statusCode()`. Khi lỗi DNS, TLS hoặc kết nối, lời gọi có thể ném exception trước khi nhận response. Cũng như browser, Java client cần quyết định timeout, retry và cách diễn giải dữ liệu theo hợp đồng. Không dùng `send` đồng bộ trong một luồng UI nơi việc chặn luồng ảnh hưởng trải nghiệm; khi thích hợp có thể dùng `sendAsync`.

## 17. Bài tập phân tích một chuỗi thao tác

Giả sử người dùng vừa mở sản phẩm `P-42` và muốn mua hai cuốn:

**Tình huống A.** Người dùng thấy “Đang tải…” nhưng Network không có request mới. Có thể suy ra lỗi server không?

**Gợi ý:** Không. Có thể event handler không chạy, UI state không được cập nhật, dữ liệu đang lấy từ cache/service worker hoặc code chưa gọi `fetch`. Kiểm tra client trước.

**Tình huống B.** `GET` trả `200` với `available: 3`, nhưng `POST` tạo đơn trả `409`.

**Gợi ý:** Không nhất thiết có lỗi HTTP. Tồn kho có thể thay đổi giữa hai lượt gọi; việc `POST` không đủ hàng là xung đột nghiệp vụ. Tải lại dữ liệu và yêu cầu chọn số lượng phù hợp.

**Tình huống C.** `fetch` nhận `503 Service Unavailable`. `catch` có nhất thiết chạy nếu code chỉ viết `await fetch(...)` không?

**Gợi ý:** Không. `fetch` thường resolve khi có HTTP response, kể cả `503`; code phải kiểm tra `response.ok` hoặc `status` và chủ động xử lý.

**Tình huống D.** Người dùng nhấn tạo đơn, client timeout, không có HTTP response. Có chắc đơn chưa được tạo không?

**Gợi ý:** Không. Server có thể đã ghi đơn nhưng response mất trên đường truyền. Tra cứu kết quả theo cơ chế API hoặc dùng lại idempotency key cho cùng ý định nếu server hỗ trợ.

**Tình huống E.** Developer Tools báo `304 Not Modified`, nhưng UI vẫn hiển thị dữ liệu cũ. Phải parse JSON body của `304` không?

**Gợi ý:** Không. `304` không có body; nó xác thực representation đã cache. Kiểm tra policy và dữ liệu lưu; nếu cần trạng thái mới tức thì, nghiệp vụ phải thiết kế quy tắc làm mới phù hợp.

**Tình huống F.** `POST` tạo đơn trả `201 Created` và `status: pending_payment`. Có được hiển thị “Đã thanh toán” không?

**Gợi ý:** Không. HTTP xác nhận tài nguyên đơn hàng đã tạo; trường trạng thái nghiệp vụ cho biết đơn còn chờ thanh toán.

**Tình huống G.** Website gọi API khác origin và trình duyệt gửi `OPTIONS` trước `POST`. Có phải người dùng đã bấm “Đặt hàng” hai lần không?

**Gợi ý:** Không. `OPTIONS` có thể là CORS preflight do trình duyệt thực hiện để kiểm tra chính sách cross-origin. Nó khác request `POST` thực hiện nghiệp vụ.

## 18. Checklist lần theo một thao tác từ đầu đến cuối

Khi một chức năng client–server không đúng kỳ vọng, hãy kiểm tra theo thứ tự:

1. **Thao tác:** event người dùng có thực sự được xử lý? Logic có quyết định gọi API không?
2. **Request:** URL, method, query, `Accept`, `Content-Type` và body có đúng hợp đồng không?
3. **Kết nối:** có cần DNS, TCP/TLS hoặc QUIC mới; lỗi có xuất hiện trước khi HTTP bắt đầu không?
4. **Trung gian:** cache/service worker, redirect, CDN, proxy, gateway có ảnh hưởng đến đường đi không?
5. **Server:** request đã đến đúng endpoint? Xác thực, phân quyền, kiểm tra dữ liệu và nghiệp vụ ra sao?
6. **Response:** nhận được status HTTP nào? Header có chỉ định format/cache/redirect? Có body hay không?
7. **Diễn giải:** code đã kiểm tra `response.ok`, xử lý `204/304`, parse schema và cập nhật UI đúng trạng thái chưa?
8. **Sự cố:** nếu không có response, có phân biệt lỗi mạng với `5xx`, kiểm tra trạng thái trước retry thao tác ghi chưa?
9. **Quan sát:** có request ID/trace ID, log đã che bí mật, timing và số lần gọi để đối chiếu không?

**Điểm cần ghi nhớ:** một cú click chỉ là khởi đầu của ý định. Từ UI đến kết quả hiển thị là chuỗi **event → tạo HTTP request → định tuyến/kết nối → xử lý server → HTTP response → diễn giải và cập nhật UI**. Hiểu đúng từng tầng giúp phân biệt lỗi giao diện, lỗi mạng và lỗi HTTP; đồng thời xử lý được cache, redirect, content negotiation, phiên bản giao thức, timeout và các thao tác ghi cần chống trùng.
