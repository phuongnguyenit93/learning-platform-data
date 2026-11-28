# Mã 301, 302, 303, 307 và 308 với ảnh hưởng tới method khi chuyển hướng

## 1. Chuyển hướng HTTP là một phần của hợp đồng tích hợp

Trong mô-đun **INTEGRATION_API_FUNDAMENTALS**, API được xem là **hợp đồng giao tiếp giữa các hệ thống**. Hợp đồng không chỉ mô tả request, response, URI, dữ liệu và mã lỗi; nó còn phải cho bên gọi biết nên làm gì khi tài nguyên hoặc kết quả cần được truy cập tại một URI khác.

Các mã **301, 302, 303, 307 và 308** đều thuộc nhóm **3xx (Redirection)**, nhưng chúng không đưa ra cùng một chỉ dẫn. Điểm khác biệt quan trọng nhất khi thiết kế API là: **sau khi nhận phản hồi chuyển hướng, client gửi request tiếp theo bằng method nào?**

Giả sử một client gửi:

~~~http
POST /v1/payments HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"orderId":"ORD-81","amountMinor":250000}
~~~

Nếu server trả mã 3xx cùng header `Location`, client có thể gửi một request khác đến URI được chỉ ra. Nhưng request mới có thể là **GET** hoặc vẫn là **POST**, tùy mã trạng thái và chính sách của client. Khác biệt này ảnh hưởng trực tiếp đến việc **gửi lại body, xác thực, thao tác có tác dụng phụ, timeout, retry và khả năng tương thích**.

### Ba câu hỏi cần đặt ra

1. **URI có chuyển tạm thời hay lâu dài?** Client có nên tiếp tục dùng URI cũ trong những lần gọi sau?
2. **Giữ nguyên method hay chuyển sang truy xuất kết quả?** POST chứa dữ liệu khác GET chỉ đọc tài nguyên.
3. **Client có thể và có nên tự động đi theo chuyển hướng không?** Điều này còn phụ thuộc thư viện, quyền, origin, dữ liệu nhạy cảm và khả năng phát lại request body.

**Nguyên tắc:** Mã 3xx không tự thực hiện request tiếp theo. Nó cung cấp thông tin để client hoặc user agent quyết định cách tiếp tục. Các thư viện HTTP có thể tự động theo redirect, bị cấu hình không theo, hoặc dừng khi gặp điều kiện không an toàn.

## 2. Đọc chuỗi request–response khi có redirect

Một trao đổi chuyển hướng có ít nhất **hai lượt HTTP** nếu client quyết định theo redirect:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API endpoint ban đầu
    participant B as URI đích
    C->>A: Request 1: METHOD /old-path
    A-->>C: Response 3xx + Location: /new-path
    Note over C: Xác định method, body, quyền và redirect policy
    C->>B: Request 2: METHOD? /new-path
    B-->>C: Response cuối cùng
~~~

Ví dụ với một tài nguyên chỉ cần đọc:

~~~http
GET /v1/catalog HTTP/1.1
Host: api.example.com

HTTP/1.1 301 Moved Permanently
Location: /v2/catalog
~~~

Client có thể tiếp tục:

~~~http
GET /v2/catalog HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{"items":[{"sku":"BOOK-42","priceMinor":125000}]}
~~~

Với **GET**, chuỗi này thường dễ hiểu vì không có request body cần tái gửi, đồng thời GET có ngữ nghĩa **safe**. Với **POST, PUT, PATCH hoặc DELETE**, việc thay đổi method hoặc gửi lại body phải được cân nhắc cẩn thận hơn.

### Location là metadata của redirect

`Location` chỉ **URI-reference của đích được đề xuất**. Nó có thể là:

- URI tuyệt đối: `Location: https://api.example.com/v2/catalog`.
- Tham chiếu tương đối: `Location: /v2/catalog`.

Client phải phân giải tham chiếu tương đối theo URI của request hiện tại. Một response chuyển hướng thiếu đích hợp lệ có thể không đủ thông tin để tự động thực hiện lượt request tiếp theo.

**Không nhầm 3xx với mã 304:** `304 Not Modified` liên quan đến sử dụng bản cache cho conditional request, không phải chỉ dẫn đổi URI và method như các mã được phân tích ở đây.

## 3. Bảng so sánh quan trọng nhất

| Mã | Tên chuẩn | Tính lâu dài | Khi request ban đầu là **POST** | Khi request ban đầu là **PUT/PATCH/DELETE** | Tình huống sử dụng |
| --- | --- | --- | --- | --- | --- |
| **301** | Moved Permanently | **Lâu dài** | User agent **có thể** đổi POST thành GET khi tự động theo redirect | Về nguyên tắc không tự đổi method vì lý do redirect này | URI tài nguyên chuyển lâu dài, đặc biệt GET |
| **302** | Found | **Tạm thời** | User agent **có thể** đổi POST thành GET do tương thích lịch sử | Về nguyên tắc không tự đổi method vì lý do redirect này | Đích GET tạm đổi vị trí, không muốn client dùng đích mãi |
| **303** | See Other | Chỉ dẫn truy xuất **một URI khác**; không phải thông báo chuyển vĩnh viễn | Truy xuất đích bằng **GET** (hoặc HEAD nếu phù hợp) | Truy xuất đích bằng **GET/HEAD**, thay vì lặp lại hành động ban đầu | POST/Redirect/GET; truy xuất kết quả sau xử lý |
| **307** | Temporary Redirect | **Tạm thời** | **Phải giữ nguyên POST** nếu tự động theo redirect; body cần được phát lại phù hợp | **Phải giữ nguyên method** | Chuyển nơi xử lý tạm thời mà không thay đổi thao tác |
| **308** | Permanent Redirect | **Lâu dài** | **Phải giữ nguyên POST** nếu tự động theo redirect; body cần được phát lại phù hợp | **Phải giữ nguyên method** | Di chuyển endpoint lâu dài mà vẫn giữ ý nghĩa request |

**Sự khác biệt cốt lõi:**

- **301/302** có ngoại lệ lịch sử cho **POST → GET** khi tự động theo redirect; client **không bắt buộc** luôn phải đổi POST.
- **303** chủ động hướng client thực hiện **một lượt truy xuất** ở URI khác, thông thường GET.
- **307/308** được thiết kế để **không được thay đổi request method** khi tự động chuyển hướng.
- **301/308** thể hiện chuyển URI theo hướng **lâu dài**; **302/307** thể hiện chuyển **tạm thời**.

Lưu ý rằng nếu client không tự động theo redirect thì **không có lượt request thứ hai**, nên quy tắc giữ/chuyển method được áp dụng khi client thật sự thực hiện chuyển hướng.

## 4. 301 Moved Permanently: chuyển lâu dài, POST có thể thành GET

**301 Moved Permanently** cho biết tài nguyên đích đã được gán một URI mới theo hướng lâu dài. Server thường cung cấp `Location` và những liên kết/khách gọi phù hợp có thể cập nhật để dùng URI mới trong tương lai.

### 4.1. Ví dụ phù hợp với GET

~~~http
GET /v1/products/BOOK-42 HTTP/1.1
Host: api.example.com

HTTP/1.1 301 Moved Permanently
Location: /v2/products/BOOK-42
~~~

Client sau đó có thể gửi:

~~~http
GET /v2/products/BOOK-42 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{"sku":"BOOK-42","available":15}
~~~

Nếu đây thực sự là URL canonical mới và hợp đồng vẫn tương thích, 301 có thể giúp các client đang dùng URI cũ di chuyển dần.

### 4.2. Bẫy khi 301 được trả cho POST

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"customerId":"CUS-81","sku":"BOOK-42"}

HTTP/1.1 301 Moved Permanently
Location: /v2/orders
~~~

Theo ngữ nghĩa HTTP hiện hành, user agent **được phép** chuyển một **POST** thành **GET** trong quá trình tự động chuyển hướng 301, để tương thích với hành vi triển khai lịch sử. Khi làm vậy, client cũng **không tiếp tục gửi request body như POST trước đó**.

Một client có thể tạo request tiếp theo:

~~~http
GET /v2/orders HTTP/1.1
Host: api.example.com
~~~

Điều này **khác hoàn toàn** với ý định “tạo đơn hàng”. Một client khác có thể giữ POST theo chính sách, dẫn đến hành vi không đồng nhất giữa các consumer.

**Không nên dựa vào 301 để bảo đảm chuyển một POST giữ nguyên method/body.** Nếu thật sự cần giữ request khi chuyển endpoint lâu dài, mã **308** diễn đạt rõ hơn.

### 4.3. 301 có thể để lại ảnh hưởng dài hạn

Vì 301 nói về chuyển lâu dài, client, browser và cache có thể ghi nhớ/cập nhật cách truy cập URI trong những điều kiện thích hợp. Khi thử nghiệm di chuyển URI, cần chọn cache policy, thời gian chuyển đổi và khả năng rollback cẩn thận; không nên phát 301 lâu dài chỉ để điều hướng một đợt bảo trì ngắn.

## 5. 302 Found: đích thay đổi tạm, POST cũng có ngoại lệ lịch sử

**302 Found** biểu thị tài nguyên tạm được tìm thấy ở URI khác. Client có thể truy cập URI được chỉ ra cho request hiện tại, nhưng các request về sau vẫn nên dùng **URI ban đầu**, trừ khi có thông tin cập nhật khác.

Ví dụ một endpoint đọc dữ liệu được phục vụ tạm ở cụm khác:

~~~http
GET /v1/public-catalog HTTP/1.1
Host: api.example.com

HTTP/1.1 302 Found
Location: https://read.example.com/public-catalog
~~~

Client có thể tiếp tục bằng GET tới địa chỉ mới. Cách dùng này không yêu cầu giữ body request và không thay đổi thao tác nghiệp vụ.

### 5.1. 302 với POST gây mơ hồ ở đâu?

~~~http
POST /v1/report-exports HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"period":"2026-11"}

HTTP/1.1 302 Found
Location: /v1/export-gateway
~~~

Khi tự động theo **302**, user agent **có thể chuyển POST thành GET**. Vì vậy client có thể gửi:

~~~http
GET /v1/export-gateway HTTP/1.1
Host: api.example.com
~~~

Nếu `/v1/export-gateway` được thiết kế để tiếp nhận POST có JSON body, request này **không tương đương** với request gốc. Nếu ý định là chuyển nơi thực thi POST tạm thời, **307 Temporary Redirect** là mã thể hiện rõ yêu cầu giữ method.

### 5.2. 302 không phải mã chung cho mọi trường hợp chuyển hướng

Trong lịch sử, nhiều ứng dụng dùng 302 sau khi xử lý form POST rồi điều hướng browser sang trang kết quả. Ngữ nghĩa hiện nay có mã **303 See Other** để biểu đạt rõ luồng **POST xong → GET tài nguyên khác**; 302 không nên bị dùng thay vì 303 khi hành vi đổi method là yêu cầu thiết kế.

## 6. 303 See Other: sau thao tác, truy xuất một tài nguyên khác

**303 See Other** hướng client tới **một URI khác** để thực hiện request truy xuất, điển hình là **GET**. Nó có ích khi response của thao tác trước được cung cấp gián tiếp qua một tài nguyên khác. Khi client theo 303 sau POST, ý định là **không gửi lại thao tác POST ở URI mới**.

### 6.1. Mẫu POST/Redirect/GET

Ví dụ website gửi biểu mẫu xác nhận đơn:

~~~http
POST /checkout HTTP/1.1
Host: shop.example.com
Content-Type: application/x-www-form-urlencoded

cartId=CART-81&confirm=true

HTTP/1.1 303 See Other
Location: /orders/ORD-42/confirmation
~~~

Client theo redirect bằng một lượt truy xuất:

~~~http
GET /orders/ORD-42/confirmation HTTP/1.1
Host: shop.example.com

HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<html><body>Đơn hàng ORD-42 đã được ghi nhận.</body></html>
~~~

Vì kết quả được truy xuất bằng **GET**, việc người dùng tải lại trang xác nhận không trực tiếp gửi lại POST tạo đơn. Đây là mục tiêu quen thuộc của **POST/Redirect/GET (PRG)**.

**Nhưng PRG không tự ngăn request POST gốc bị thực hiện trùng** khi mạng mất phản hồi và client chủ động gửi lại. Thao tác tạo đơn/thanh toán vẫn cần idempotency hoặc cơ chế xác minh kết quả nếu có tác dụng phụ quan trọng.

### 6.2. 303 sau POST/PUT/PATCH/DELETE

303 có thể được dùng sau **một method khác GET** để chỉ nơi đọc kết quả:

~~~http
POST /v1/price-calculations HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"shipmentId":"SHIP-18"}

HTTP/1.1 303 See Other
Location: /v1/price-calculations/CALC-91/result
~~~

Client sau đó **GET** URI kết quả theo hợp đồng.

Với request **HEAD**, client có thể dùng HEAD để truy xuất metadata ở URI khác; với các request khác, chuyển sang GET là hành vi phổ biến. 303 không nhằm sao chép body hoặc làm lại thao tác thay đổi trạng thái tại `Location`.

### 6.3. Phân biệt 303 với 201 và 202

Ba tình huống có thể trông tương tự, nhưng cam kết khác nhau:

| Kết quả thật | Status hợp lý | Ý nghĩa với client |
| --- | --- | --- |
| POST đã tạo tài nguyên mới; muốn xác nhận nơi tài nguyên tồn tại | **201 Created** với `Location` | Đã tạo tài nguyên; URI có thể dùng truy xuất |
| POST đã tiếp nhận công việc chạy sau, chưa có kết quả cuối | **202 Accepted** với thông tin theo dõi | Cần kiểm tra tiến trình và kết quả cuối |
| POST đã xử lý, server muốn client **đọc tài nguyên khác** để thấy kết quả | **303 See Other** với `Location` | Thực hiện GET/HEAD ở URI mới |

**`Location` của 201 và `Location` của 303 phục vụ ngữ nghĩa khác nhau.** Với 201, nó thường nhận diện tài nguyên vừa tạo. Với 303, nó chỉ tài nguyên khác dùng để truy xuất một phản hồi gián tiếp. Không nên thay tất cả response tạo tài nguyên bằng 303 nếu consumer API cần thông tin tạo mới ngay tại response đầu.

### 6.4. Lợi ích và giới hạn với API tích hợp

303 có ích khi kết quả đã có tại một URI truy xuất ổn định hoặc khi tách rõ thao tác ghi và bước đọc kết quả. Tuy nhiên, không phải mọi HTTP SDK đều tự theo redirect 303, và client không theo redirect phải có khả năng xử lý `Location`. Vì vậy cần tài liệu hóa **chuỗi trao đổi**, schema của response cuối và các quyền truy cập cần thiết.

## 7. 307 Temporary Redirect: giữ method khi chuyển tạm thời

**307 Temporary Redirect** chỉ ra đích tạm thời **mà không được tự động thay đổi method**. Khi client theo redirect, request mới phải dùng cùng method với request ban đầu.

### 7.1. Ví dụ chuyển endpoint POST tạm thời

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: order-CUS81-20261127

{"customerId":"CUS-81","sku":"BOOK-42"}

HTTP/1.1 307 Temporary Redirect
Location: https://orders-backup.example.com/v1/orders
~~~

Nếu client được phép theo redirect và có thể phát lại body, nó gửi:

~~~http
POST /v1/orders HTTP/1.1
Host: orders-backup.example.com
Content-Type: application/json
Idempotency-Key: order-CUS81-20261127

{"customerId":"CUS-81","sku":"BOOK-42"}
~~~

**POST vẫn là POST**; request body không bị cố ý chuyển thành một lượt GET. Vì địa chỉ chuyển hướng trong ví dụ là host khác, **chính sách chuyển tiếp Authorization, cookie, token và dữ liệu nhạy cảm phải được kiểm tra trước**. Client an toàn có thể không theo chuyển hướng tự động.

### 7.2. Cũng áp dụng với PUT, PATCH và DELETE

Ví dụ:

~~~http
PUT /v1/preferences/CUS-81 HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"emailNotifications":true}

HTTP/1.1 307 Temporary Redirect
Location: /v1/settings/CUS-81
~~~

Client theo 307 bằng **PUT /v1/settings/CUS-81**, không tự chuyển thành GET. Ngữ nghĩa này cũng áp dụng với PATCH và DELETE. Tuy vậy, client phải xác định đích mới **có chấp nhận cùng thao tác và cùng hợp đồng dữ liệu** hay không.

### 7.3. 307 không có nghĩa phải theo redirect bằng mọi giá

Nếu body được tạo từ một stream chỉ đọc được một lần, thư viện có thể **không phát lại được body**. Khi đó client cần dừng và báo lỗi/đòi cơ chế body có thể replay, thay vì âm thầm gửi một request không đủ dữ liệu.

307 cũng không tự bảo đảm request ban đầu **chưa có tác dụng phụ** trước khi server trả redirect. Hợp đồng cần đảm bảo endpoint redirect chỉ chuyển tiếp tại thời điểm phù hợp; với thao tác có tác dụng phụ, phải thiết kế idempotency để xử lý mất response hoặc retry.

## 8. 308 Permanent Redirect: chuyển lâu dài và giữ method

**308 Permanent Redirect** mô tả chuyển URI lâu dài, đồng thời **không cho phép user agent tự động thay đổi request method** khi theo redirect. Đây là khác biệt then chốt so với 301 đối với POST.

Ví dụ chuyển endpoint cập nhật hồ sơ sang URI mới:

~~~http
PATCH /v1/accounts/ACC-42 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json
If-Match: "account-v3"

{"displayName":"Nguyen An"}

HTTP/1.1 308 Permanent Redirect
Location: /v2/accounts/ACC-42
~~~

Client theo redirect:

~~~http
PATCH /v2/accounts/ACC-42 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json
If-Match: "account-v3"

{"displayName":"Nguyen An"}
~~~

Client không được thay PATCH thành GET do 308. Nhưng cần lưu ý: **giữ method và body không bảo đảm hợp đồng v1 tương thích với v2**. Nếu v2 thay đổi schema, điều kiện ETag, phân quyền hoặc nghĩa của PATCH, redirect thuần túy có thể làm request thất bại hoặc cập nhật sai.

### 8.1. Tạm thời hay lâu dài?

| Nhu cầu | Mã phù hợp khi cần giữ method |
| --- | --- |
| Chuyển một endpoint ghi sang upstream khác trong thời gian bảo trì | **307 Temporary Redirect** |
| Thay đổi URI chính thức, API mới hỗ trợ cùng method/body | **308 Permanent Redirect** |

308 có thể khiến client hoặc cache tiếp tục dùng URI mới ở các lần gọi sau theo chính sách của chúng. Nếu migration chưa ổn định hoặc cần rollback thường xuyên, không nên phát mã chuyển **vĩnh viễn** tùy tiện.

### 8.2. Không dùng 308 như cơ chế thay version API một cách mù quáng

Giả sử `/v1/payments` nhận trường `amountMinor`, nhưng `/v2/payments` đổi schema sang cấu trúc `money`. Chuyển hướng 308 làm client phát lại **chính body v1** sang v2; điều này không phải chuyển đổi schema. Cần một lớp tương thích, adapter hoặc kế hoạch nâng cấp client thực sự.

**Redirect giữ method giải quyết vấn đề điều hướng đến URI**, không tự xử lý việc **chuyển đổi hợp đồng dữ liệu và ngữ nghĩa nghiệp vụ**.

## 9. Năm mã trên cùng một request POST: kết quả khác nhau

Giả sử client muốn gửi:

~~~http
POST /old/commands HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"command":"reserve","sku":"BOOK-42","quantity":2}
~~~

Mỗi response dưới đây đưa ra chỉ dẫn khác:

| Response ban đầu | Method mà client có thể/phải dùng khi theo redirect | Body request gốc | Kỳ vọng thiết kế |
| --- | --- | --- | --- |
| **301** + `Location: /new/commands` | POST **có thể** đổi thành GET | Nếu đổi GET thì body POST không được phát lại như cũ | Di chuyển lâu dài, nhưng **không chắc** bảo toàn POST |
| **302** + `Location: /temporary/commands` | POST **có thể** đổi thành GET | Nếu đổi GET thì body POST không được phát lại như cũ | Điều hướng tạm, nhưng **không chắc** bảo toàn POST |
| **303** + `Location: /results/R-91` | **GET** (hoặc HEAD phù hợp) | Không phát lại body như một POST | Đọc một tài nguyên kết quả |
| **307** + `Location: /temporary/commands` | **POST** | Giữ nội dung khi phát lại được | Chuyển nơi thực hiện POST tạm thời |
| **308** + `Location: /new/commands` | **POST** | Giữ nội dung khi phát lại được | Chuyển nơi thực hiện POST lâu dài |

Nếu request đầu là **GET**, việc method tiếp tục là GET trong nhiều trường hợp khiến các mã trông giống nhau. Sự khác biệt lộ rõ khi request ban đầu **thay đổi trạng thái** hoặc có **body**.

### Một lưu đồ chọn nhanh

~~~mermaid
flowchart TD
    A["Cần trả redirect cho request?"] --> B{"Mục tiêu là đọc tài nguyên khác<br/>sau thao tác?"}
    B -- "Có" --> C["303 See Other"]
    B -- "Không" --> D{"Có cần giữ nguyên method<br/>khi client theo redirect?"}
    D -- "Có" --> E{"Đổi URI lâu dài?"}
    E -- "Có" --> F["308 Permanent Redirect"]
    E -- "Không" --> G["307 Temporary Redirect"]
    D -- "Không, chủ yếu GET" --> H{"Đổi URI lâu dài?"}
    H -- "Có" --> I["301 Moved Permanently"]
    H -- "Không" --> J["302 Found"]
~~~

Đây là **cây quyết định thực hành**. Trước khi chọn mã, còn phải cân nhắc quyền, khả năng phát lại body, tính tương thích của endpoint đích, cache và khả năng tự động theo redirect của client.

## 10. Browser, SDK, proxy và API gateway có thể xử lý khác nhau

Một server trả đúng status chưa đủ để bảo đảm mọi client tích hợp hoạt động như kỳ vọng.

### 10.1. Tự động theo redirect

HTTP clients thường có cấu hình như:

- **Không theo redirect**: nhận response 3xx và tự đọc `Location`.
- **Theo redirect tự động**: tạo request tiếp theo trong giới hạn số lần.
- **Theo redirect có điều kiện**: chỉ cho GET/HEAD, chỉ trong cùng origin hoặc dừng khi method/body không an toàn.

Một SDK có thể trả về **response cuối cùng** sau khi đã theo nhiều redirect. Nếu chỉ kiểm tra response cuối, lập trình viên có thể không nhận ra POST đã bị biến thành GET ở một bước trung gian.

### 10.2. Khả năng phát lại request body

Với **307/308**, preserving method thường đi kèm nhu cầu **gửi lại cùng request content**. Thư viện có thể làm được với JSON body đã buffer nhưng không làm được với file stream hoặc một nguồn dữ liệu chỉ đọc một lần.

Những câu hỏi cần hỏi trước khi bật auto-follow:

1. Request body có thể đọc lại từ đầu không?
2. Client có giới hạn kích thước body phải buffer không?
3. Request ban đầu có được server thực thi trước khi redirect không?
4. Nếu mất response ở lượt thứ hai, thao tác có idempotency key không?
5. Cấu hình có tự chuyển tiếp thông tin xác thực sang host mới không?

Không được âm thầm bỏ body rồi gửi request không đủ dữ liệu, hoặc tự đổi sang GET để “giải quyết” việc stream không replay được khi status yêu cầu giữ method.

### 10.3. Proxy/gateway có thể chặn hoặc thay đổi hành vi

Một API gateway có thể xử lý redirect nội bộ, trả 3xx về cho client hoặc chuyển tiếp request theo cấu hình. Cần xác định **thành phần nào thực sự theo redirect**, bởi nó quyết định ai kiểm soát method, body, credentials và timeout.

Ví dụ frontend dùng HTTP/2 nhưng gateway gọi backend bằng HTTP/1.1 không làm thay đổi các **ngữ nghĩa 301/302/303/307/308**. Tuy nhiên, cấu hình proxy, buffer body và cách xử lý Location qua các origin vẫn có thể thay đổi hành vi quan sát được.

## 11. Bảo mật khi redirect: host mới có thực sự đáng tin?

Redirect có thể làm request đi đến URI khác, thậm chí host khác. Đây là quyết định liên quan trực tiếp đến bảo mật.

### 11.1. Open redirect

Nếu server cho phép một tham số tùy ý quyết định `Location` mà không kiểm tra:

~~~text
GET /redirect?next=https://attacker.example/collect
~~~

server có thể trở thành **open redirect**, dẫn người dùng hoặc client đến website ngoài ý muốn. Một số luồng xác thực, callback hoặc liên kết từ email có thể bị lợi dụng qua open redirect.

Hướng thiết kế:

- Xác thực đích bằng **allowlist** host/scheme/path phù hợp.
- Ưu tiên URI tương đối nội bộ khi chỉ cần điều hướng trong cùng dịch vụ.
- Không tin một `next` hoặc `returnUrl` từ client mà không kiểm tra.
- Không đưa token hoặc mã bí mật vào URI chuyển hướng.

### 11.2. Chuyển tiếp Authorization và cookie

Giả sử client gọi:

~~~http
POST /v1/payments HTTP/1.1
Host: api.example.com
Authorization: Bearer <secret-token>
Content-Type: application/json

{"orderId":"ORD-81","amountMinor":250000}

HTTP/1.1 307 Temporary Redirect
Location: https://external.example/payments
~~~

Nếu client tự động phát lại **POST** sang host khác, body thanh toán có thể được gửi đến đích mới. Không được giả định host mới có cùng độ tin cậy hoặc được phép nhận cùng token.

Client nên kiểm tra:

- **Scheme:** không tự hạ từ HTTPS xuống HTTP cho dữ liệu nhạy cảm.
- **Origin/host:** có trong danh sách được phép cho operation này không?
- **Credentials:** có nên gửi lại Authorization hoặc cookie không? Thông thường phải giới hạn theo origin và chính sách bảo mật.
- **Body:** có chứa thông tin nhạy cảm hoặc thao tác gây tác dụng phụ không?
- **Quyền:** đích mới có cùng hợp đồng xác thực và phạm vi dữ liệu không?

Các thư viện có thể tự loại bỏ header xác thực khi đổi origin; đây là hành vi bảo vệ hữu ích, nhưng hệ thống **phải kiểm thử client được sử dụng** thay vì dựa vào giả định.

### 11.3. Không dùng redirect như cách vượt qua kiểm tra quyền

Nếu endpoint cũ kiểm tra quyền còn endpoint đích không kiểm tra, redirect có thể tạo lỗ hổng. **Mỗi endpoint có thể được gọi trực tiếp** phải xác thực và phân quyền đúng. 301/302/307/308 không thay thế validation, access control, rate limiting hay audit ở đích.

## 12. Redirect có liên quan gì đến idempotency và lỗi mạng?

Một redirect không phải một “retry” của cùng HTTP exchange, nhưng nó khiến client **phát sinh thêm một request**. Với các method có tác dụng phụ, cần hiểu ranh giới thực thi.

### 12.1. Điều gì xảy ra nếu server đã làm việc trước khi trả redirect?

Giả sử endpoint ban đầu đã tạo đơn hàng rồi mới trả **307** đến endpoint khác. Client tự động theo 307 và gửi lại POST tạo đơn. Nếu cả hai endpoint thực hiện tạo đơn, hệ thống có thể tạo **hai đơn hàng**.

Vì vậy, nếu định dùng **307/308** để chuyển nơi xử lý request, gateway/endpoint cũ nên xác định rõ **không thực hiện tác dụng phụ nghiệp vụ trước khi redirect**, hoặc phải có một cơ chế chống trùng đủ mạnh xuyên các endpoint.

### 12.2. Idempotency key cho thao tác tạo hoặc thanh toán

Ví dụ gửi cùng một ý định:

~~~http
POST /v1/payments HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: payment-ORD-81-01

{"orderId":"ORD-81","amountMinor":250000}
~~~

Nếu client theo 307/308, việc giữ lại idempotency key (khi được phép và phù hợp phạm vi bảo mật) có thể giúp endpoint đích nhận diện cùng ý định. Nhưng **header đó không tự chống trùng**: cả hai phía phải có thiết kế lưu khóa, kiểm tra payload, phạm vi khóa và kết quả thao tác.

Nếu request đầu đã commit nhưng response 3xx hoặc response cuối bị mất, client có thể không biết trạng thái. Khi đó cần **tra cứu theo request ID**, **operation status** hoặc các phương pháp đối soát trước khi gửi lại một thao tác tạo mới.

### 12.3. Deadline phải tính cả chuỗi redirect

Ví dụ:

~~~text
Ngân sách thời gian từ client: 3 giây

Request tới URI cũ:         0,4 giây
Nhận và xử lý redirect:     0,1 giây
Request tới URI mới:        1,8 giây
Tổng:                      2,3 giây
~~~

Đây là số giả định. Một client có thể bị chậm vì DNS/TLS mới, route tới vùng khác hoặc nhiều bước redirect. **Overall deadline** nên bao trùm toàn bộ chuỗi request liên quan, không cấp vô hạn thời gian cho mỗi lượt chuyển hướng.

Giới hạn số redirect và nhận diện **vòng lặp** như `/a → /b → /a` để tránh tạo tải hoặc chờ vô hạn.

## 13. Redirect, cache và kế hoạch thay đổi URI

301 và 308 được hiểu là chỉ dẫn chuyển **lâu dài**; 302 và 307 chỉ dẫn chuyển **tạm thời**. Sự khác nhau này ảnh hưởng đến client lưu bookmark/cấu hình, cache redirect và kế hoạch vận hành.

### 13.1. Chuyển lâu dài không có nghĩa client cập nhật tức thời

Một số SDK lưu URI trong cấu hình hoặc source code, không tự thay đổi vĩnh viễn chỉ vì nhận 301/308. Vì vậy, nếu thay endpoint API:

1. Công bố URI mới trong tài liệu và SDK.
2. Đảm bảo endpoint mới tương thích với method, headers, body và xác thực đã hứa.
3. Kiểm tra từng loại consumer có theo redirect không.
4. Theo dõi số request vẫn gọi endpoint cũ.
5. Thiết lập thời hạn chuyển đổi và hỗ trợ rollback phù hợp.

### 13.2. Cẩn thận với caching redirect

Phản hồi chuyển hướng có thể được cache khi thỏa các quy tắc HTTP caching và chính sách của client/cache. Đặc biệt, các mã **chuyển lâu dài** có thể được lưu nhớ lâu hơn dự kiến; cache policy và hành vi browser cần được kiểm thử.

Không nên chỉ dựa vào “temporary” trong tên mã để kết luận mọi tầng đều không cache. Nếu cần kiểm soát rõ thời gian lưu, server nên khai báo `Cache-Control` phù hợp và xác minh qua proxy/CDN thực tế.

Ví dụ với giai đoạn thử nghiệm:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /temporary/orders
Cache-Control: no-store
~~~

Trong trường hợp này, `no-store` thể hiện yêu cầu không lưu response theo cơ chế HTTP caching chuẩn, nhưng không thay thế việc quản lý cấu hình route của client hoặc proxy. Khi migration đã xác định ổn định và endpoint mới tương thích, mới cân nhắc chỉ dẫn chuyển vĩnh viễn.

### 13.3. Redirect không tự quản lý phiên bản API

Nếu `/v1/orders` và `/v2/orders` có **schema và ngữ nghĩa khác nhau**, trả 308 không giúp payload v1 được chuyển đổi. Bên cung cấp phải có adapter, endpoint tương thích hoặc kế hoạch nâng cấp consumer. Khả năng tương thích bao gồm **status code, method, request/response, version, quyền và hành vi lỗi**, không chỉ URI.

## 14. Cách thiết kế API sử dụng redirect đúng mục đích

### Trường hợp A — Tài nguyên đọc đổi URI chính thức

**Bối cảnh:** `GET /v1/articles/A-7` đã được đổi canonical URI sang `/v2/articles/A-7`, hai representation đáp ứng hợp đồng đọc.

**Đề xuất:** **301 Moved Permanently** với `Location` mới.

**Điều kiện:** xác minh GET mới trả dữ liệu tương đương; quyền đọc/caching hoạt động đúng; migration đã được công bố.

### Trường hợp B — Chuyển thao tác ghi tạm đến backend khác

**Bối cảnh:** `POST /v1/imports` cần được một backend tạm tiếp nhận trong đợt bảo trì, request body phải giữ nguyên.

**Đề xuất:** **307 Temporary Redirect**.

**Điều kiện:** client hỗ trợ theo 307 và replay body; đích thuộc vùng tin cậy; token và idempotency được xử lý đúng; endpoint cũ không tạo tác dụng phụ trước khi chuyển hướng.

### Trường hợp C — Chuyển chính thức một endpoint PUT

**Bối cảnh:** `PUT /v1/preferences/CUS-81` chuyển tới `/preferences/CUS-81`, hợp đồng thao tác không đổi.

**Đề xuất:** **308 Permanent Redirect**.

**Điều kiện:** đích hỗ trợ cùng method, content type, schema, concurrency/ETag và xác thực; consumer sẵn sàng cho địa chỉ mới.

### Trường hợp D — Người dùng gửi form và được đưa đến màn hình xác nhận

**Bối cảnh:** `POST /checkout` xử lý xong, website muốn browser truy xuất trang kết quả bằng GET.

**Đề xuất:** **303 See Other**, `Location` đến trang xác nhận.

**Điều kiện:** POST được thiết kế tránh tạo trùng khi response bị mất; trang GET được cấp quyền; result URI có thể đọc.

### Trường hợp E — URI GET tạm được phục vụ tại vùng khác

**Bối cảnh:** trong một đợt vận hành, tài nguyên GET được phục vụ từ một endpoint tạm.

**Đề xuất:** **302 Found** cho GET trong trường hợp không cần tái sử dụng method ghi. Nếu muốn giữ method với mọi operation, cân nhắc **307**.

**Điều kiện:** client hiểu Location, origin và quyền truy cập hợp lệ; có kế hoạch quay về URI ban đầu.

## 15. Thiết kế kiểm thử chuyển hướng

**Không chỉ kiểm tra response 3xx.** Cần kiểm tra **request tiếp theo** mà browser, SDK, proxy hoặc gateway thực sự phát ra.

| Kịch bản kiểm thử | Kỳ vọng cần xác minh |
| --- | --- |
| GET nhận 301 | Client theo GET tới URI mới khi được cấu hình; không gặp redirect loop |
| POST nhận 301 | Nhận diện client có đổi thành GET không; không giả định bảo toàn POST |
| POST nhận 302 | Kiểm tra hành vi lịch sử POST → GET; không dùng làm hợp đồng giữ method |
| POST nhận 303 | Client gửi **GET** tới result URI, không gửi lại POST body |
| PUT/PATCH nhận 303 | Client chuyển sang truy xuất kết quả bằng GET/HEAD thay vì lặp thao tác |
| POST nhận 307 | Method vẫn POST; body được phát lại nguyên nghĩa nếu client theo |
| DELETE/PUT nhận 307 | Method không đổi; backend đích hỗ trợ thao tác tương ứng |
| POST nhận 308 | Method vẫn POST; kế hoạch URI lâu dài và body compatibility được kiểm thử |
| Client không auto-follow | Trả về 3xx + Location cho ứng dụng xử lý đúng |
| Body là stream chỉ đọc một lần | Client từ chối phát lại nếu không thể replay an toàn |
| Location trỏ sang origin khác | Không lộ Authorization/cookie/body ngoài phạm vi tin cậy |
| Location trỏ từ HTTPS sang HTTP | Client/chính sách bảo mật chặn downgrade nếu cần |
| Redirect lặp nhiều lần | Có giới hạn hop, timeout và phát hiện loop |
| Redirect response được cache | Không giữ URI tạm quá lâu, rollback có hiệu lực |
| Request ghi timeout trong chuỗi redirect | Không tạo giao dịch trùng khi retry theo chính sách |
| Endpoint mới dùng schema v2 không tương thích | Không phát lại body v1 mù quáng; có adapter hoặc yêu cầu nâng cấp |

### Mẫu pseudocode cho client kiểm soát redirect

~~~text
function requestWithRedirect(originalRequest):
    current = originalRequest
    visited = set()
    deadline = originalRequest.deadline

    for hop in 0..maxRedirects:
        if current.url in visited:
            return error("redirect loop")
        visited.add(current.url)

        response = send(current, remainingTime(deadline))
        if response.status not in [301, 302, 303, 307, 308]:
            return response

        target = resolveLocation(current.url, response.Location)
        if not isAllowedTarget(target, current):
            return error("unsafe redirect target")

        if response.status == 303:
            current = makeRetrievalRequest(target, current)
        else if response.status in [307, 308]:
            if not canReplayBody(current):
                return error("body cannot be replayed")
            current = moveRequestPreservingMethod(current, target)
        else:
            // 301, 302: quyết định chính sách POST -> GET của client.
            current = apply301or302Policy(current, target)

    return error("too many redirects")
~~~

Đây là **mã giả để giải thích quyết định**, không phải đoạn code dùng trực tiếp trong production. Trong implementation thực tế còn cần xử lý header theo method, quy tắc bỏ body/content headers khi đổi thành GET, bảo mật credentials, URI fragment, relative Location, cancellation và logging.

## 16. Bài tập tình huống

### Câu 1 — Di chuyển endpoint tạo đơn hàng

Một API muốn chuyển `POST /v1/orders` sang `POST /v2/orders` và yêu cầu giữ nguyên JSON body. Giữa 301 và 308, chọn mã nào? Vì sao?

### Câu 2 — Trang xác nhận sau khi người dùng thanh toán

Browser gửi POST xác nhận mua hàng. Server xử lý xong và muốn browser hiển thị trang `GET /orders/ORD-42/confirmation`. Chọn 302, 303 hay 307?

### Câu 3 — Chuyển backend bảo trì

Endpoint `PATCH /profiles/ACC-42` phải chuyển tạm sang cụm khác. Chọn 302 hay 307 để giữ method?

### Câu 4 — Dữ liệu nhạy cảm và redirect liên origin

Client nhận `307` đến một host khác khi đang gửi POST thanh toán có Authorization và body chứa dữ liệu nhạy cảm. Client cần kiểm tra những điều gì trước khi theo?

### Câu 5 — Redirect không phù hợp với schema

Một endpoint v1 nhận trường `amountMinor` nhưng v2 yêu cầu object `money`. Server trả 308 từ v1 sang v2. Điều gì có thể sai dù method POST không đổi?

### Câu 6 — Không thấy response cuối

Client tự theo một chuỗi 307 → 308 → 200, nhưng logs ở ứng dụng chỉ cho biết 200. Làm sao điều tra xem request đã qua các đích nào, và rủi ro khi retry POST là gì?

### Đáp án gợi ý

1. **308 Permanent Redirect**: thể hiện chuyển lâu dài và giữ method; phải kiểm tra body/schema tương thích và client hỗ trợ.
2. **303 See Other**: biểu đạt rõ lượt GET truy xuất kết quả sau POST; vẫn cần chống POST gốc bị thực hiện trùng.
3. **307 Temporary Redirect**: bảo toàn PATCH khi theo redirect, đích chỉ dùng tạm.
4. Kiểm tra scheme HTTPS, origin tin cậy, chính sách credentials, quyền của đích mới, nội dung body và khả năng replay/idempotency.
5. 308 không tự biến JSON v1 thành JSON v2; endpoint mới có thể từ chối hoặc xử lý sai. Cần adapter/versioning thay vì chỉ redirect.
6. Bật quan sát chuỗi redirects tại client/gateway theo hướng an toàn, ghi URI và status không chứa bí mật; retry POST sau timeout phải có định danh ý định và cách xác minh kết quả để tránh thao tác trùng.

## 17. Checklist thiết kế redirect cho API

- [ ] Đã xác định rõ **URI đổi tạm thời hay lâu dài**.
- [ ] Đã xác định rõ **có cần giữ nguyên request method/body không**.
- [ ] Dùng **303** cho ý định chuyển từ thao tác sang lượt truy xuất kết quả.
- [ ] Không giả định **301/302** luôn giữ POST; đã kiểm tra hành vi user agent thực tế.
- [ ] Dùng **307/308** khi cần bảo toàn method; client có khả năng replay body an toàn.
- [ ] `Location` hợp lệ, có cơ chế phân giải URI tương đối và kiểm tra đích được phép.
- [ ] Không tự chuyển Authorization, cookie, token hoặc body nhạy cảm sang origin không tin cậy.
- [ ] Endpoint đích thực hiện xác thực, phân quyền, validation và rate limiting như bình thường.
- [ ] Redirect không làm thay đổi ngữ nghĩa schema/phiên bản ngoài hiểu biết của consumer.
- [ ] Với POST/PATCH có tác dụng phụ, có idempotency hoặc cách tra cứu kết quả sau lỗi.
- [ ] Có giới hạn hop, overall deadline, chống vòng lặp và xử lý redirect không được hỗ trợ.
- [ ] Cache và chính sách chuyển URI lâu dài được kiểm soát, có kế hoạch migration/rollback.
- [ ] Đã kiểm thử request **sau** redirect, bao gồm method, body, headers, quyền và response cuối.
- [ ] Tài liệu OpenAPI và hướng dẫn SDK mô tả status 3xx, Location và hành vi client cần hỗ trợ.

---

**Ghi nhớ:** **301** và **302** có thể khiến **POST chuyển thành GET** khi client tự động theo redirect; **303** chủ động hướng client tới lượt **GET/HEAD** để đọc kết quả; **307** và **308** yêu cầu **giữ nguyên method**, lần lượt cho điều hướng **tạm thời** và **lâu dài**. Trong tích hợp API, chọn đúng mã phải đi cùng kiểm soát **Location, request body, credentials, idempotency, timeout, cache và khả năng tương thích**, vì một redirect sai có thể thay đổi ý nghĩa nghiệp vụ của request.
