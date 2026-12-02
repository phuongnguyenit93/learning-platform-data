# Phân biệt địa chỉ mạng, địa chỉ dịch vụ và định danh tài nguyên

Khi một ứng dụng gọi API, ta thường thấy một URL như `https://api.warehouse.example/v1/warehouses/WH-HCM/inventory/SKU-101` và nói ngắn gọn rằng “client gọi đến máy chủ kho”. Thực tế có **ba loại thông tin cần tách bạch**: địa chỉ dùng để kết nối qua mạng, địa chỉ dùng để truy cập một dịch vụ, và định danh của tài nguyên nghiệp vụ mà client muốn thao tác. Nhầm lẫn các lớp này khiến thiết kế API phụ thuộc vào địa chỉ máy, định tuyến sai, lộ thông tin nội bộ hoặc xử lý lỗi không đúng.

Trong module **INTEGRATION_API_FUNDAMENTALS**, API được xem như **hợp đồng giao tiếp giữa các hệ thống**. Bài học thuộc chương **Vòng đời request–response và ranh giới lỗi qua mạng** và giúp đọc chính xác đường đi của request–response, dữ liệu định danh trong HTTP, cũng như các lựa chọn về bảo mật, độ tin cậy, hiệu năng và khả năng tương thích khi tích hợp.

Ví dụ xuyên suốt: **ứng dụng bán hàng** hỏi **dịch vụ kho** về tồn khả dụng của mã hàng `SKU-101` tại kho `WH-HCM`. Các tên miền `.example` và địa chỉ IP minh họa sau đây không phải hạ tầng đang hoạt động.

## 1. Ba khái niệm khác nhau

| Khái niệm | Trả lời câu hỏi | Ví dụ | Ai thường sử dụng? |
| --- | --- | --- | --- |
| **Địa chỉ mạng** (*network address*) | Gói tin hoặc kết nối đi tới điểm mạng nào? | IPv4 `203.0.113.10`, IPv6 `2001:db8::10`; với TCP thêm cổng `:443` | Hệ điều hành, mạng, proxy, bộ cân bằng tải |
| **Địa chỉ dịch vụ** (*service address/endpoint*) | Muốn truy cập năng lực API nào, qua điểm tiếp nhận nào? | `https://api.warehouse.example/v1` hoặc tên nội bộ `inventory.internal.example:8080` | Ứng dụng tích hợp, cấu hình service discovery, gateway |
| **Định danh tài nguyên** (*resource identifier*) | Đối tượng nghiệp vụ nào được hỏi hoặc tác động? | `/v1/warehouses/WH-HCM/inventory/SKU-101`; mã `SKU-101` trong dữ liệu nghiệp vụ | API consumer, API provider, mô hình dữ liệu |

**Quan hệ cốt lõi:**

- Địa chỉ mạng cho biết một **đích kết nối** ở tầng truyền tải; nó không tự mô tả nghiệp vụ.
- Địa chỉ dịch vụ cho biết **cách tìm đến một năng lực** theo quy ước của hệ thống, có thể trỏ tới một gateway hoặc một nhóm instance.
- Định danh tài nguyên cho biết **cái gì đang được truy cập** trong không gian định danh mà hợp đồng API công bố.

Một URL HTTP thường **kết hợp thông tin để tìm dịch vụ và tài nguyên** trong cùng chuỗi. Vì thế phân biệt ở đây là phân biệt **vai trò và mức trừu tượng**, không phải đòi mỗi lớp phải có một chuỗi hoàn toàn độc lập.

### Ví dụ đọc một lời gọi theo từng lớp

```text
Client muốn: xem tồn kho của SKU-101 tại WH-HCM

Định danh nghiệp vụ:        warehouseId = WH-HCM; sku = SKU-101
Path tài nguyên:           /v1/warehouses/WH-HCM/inventory/SKU-101
Địa chỉ truy cập API:      https://api.warehouse.example
Điểm mạng được chọn:       203.0.113.10:443 (minh họa)
Tuyến xử lý nội bộ:        inventory-service -> 10.20.1.24:8080
```

Giá trị ở từng dòng có thể **thay đổi độc lập trong giới hạn hợp đồng**. Dịch vụ chuyển sang instance `10.20.1.25` không làm `SKU-101` thành tài nguyên khác. Đổi đường mạng công khai cũng không đòi client đổi mã SKU. Ngược lại, thay ý nghĩa `SKU-101` có thể phá vỡ nghiệp vụ ngay cả khi IP và URL không hề thay đổi.

## 2. Địa chỉ mạng: nơi thiết lập kết nối

### 2.1. IP, cổng và giao thức truyền tải

**Địa chỉ IP** dùng để xác định điểm đích ở tầng mạng trong một ngữ cảnh định tuyến. IPv4 thường viết dạng số chấm, ví dụ `203.0.113.10`; IPv6 thường viết dạng dấu hai chấm, ví dụ `2001:db8::10`. Cả hai ví dụ đều thuộc dải dành cho tài liệu kỹ thuật.

Với kết nối TCP hoặc UDP, **cổng (port)** giúp chọn đầu nhận phù hợp trên địa chỉ IP đó:

```text
203.0.113.10:443           IPv4 và cổng TCP/UDP được minh họa
[2001:db8::10]:443        IPv6 trong dấu [] khi ghép với port
10.20.1.24:8080           Địa chỉ nội bộ một instance dịch vụ
```

Port `443` là cổng mặc định thường gặp của HTTPS, `80` của HTTP; ứng dụng có thể dùng cổng khác. **IP + port vẫn chưa nói đây là API kho hay API thanh toán**, bởi gateway có thể phân tuyến theo host/path trong HTTP hoặc thông tin TLS. Bên cạnh IP/port, **giao thức truyền tải** (TCP hay UDP/QUIC) cũng cần xét khi mô tả endpoint kết nối; cùng số port trên hai giao thức không đồng nghĩa một kết nối.

### 2.2. Một IP không tương ứng một service

Trong thực tế có nhiều quan hệ **một–nhiều**:

- **Một IP, nhiều dịch vụ:** reverse proxy tiếp nhận HTTPS trên một IP và phân tuyến theo host như `api.warehouse.example` hoặc `api.billing.example`, hoặc theo path `/inventory` và `/payments`.
- **Một dịch vụ, nhiều IP:** tên miền có thể trả nhiều địa chỉ; load balancer hoặc service discovery có thể chọn nhiều node/instance.
- **Một dịch vụ, nhiều instance nội bộ:** các pod/container hoặc máy chủ thay đổi địa chỉ theo đợt triển khai, tự mở rộng và thay thế khi lỗi.
- **Một IP công khai, nhiều máy phía sau:** NAT, proxy, cân bằng tải hoặc CDN che cấu trúc địa chỉ nội bộ.

```mermaid
flowchart LR
    C["Client"]
    N["DNS:<br/>api.warehouse.example"]
    E["Edge / gateway<br/>203.0.113.10:443"]
    I1["Kho - instance A<br/>10.20.1.24:8080"]
    I2["Kho - instance B<br/>10.20.1.25:8080"]
    P["Dịch vụ thanh toán<br/>đường xử lý khác"]
    C -->|"Tên dịch vụ"| N
    N -->|"IP điểm tiếp nhận"| E
    E -->|"host/path: /v1/warehouses/..."| I1
    E -->|"Cân bằng tải"| I2
    E -->|"host/path của API khác"| P
```

Địa chỉ trong sơ đồ là ví dụ. Không phải lúc nào IP công khai cũng có một gateway hoặc hai instance: đường đi phụ thuộc vào kiến trúc và cấu hình thực tế.

### 2.3. Vì sao không nên gắn hợp đồng API với một IP máy cụ thể?

IP của instance có thể thay khi deploy, autoscale, failover hoặc chuyển môi trường. Nếu consumer lưu cứng `10.20.1.24:8080` thay vì tên/endpoint ổn định, một đợt triển khai nội bộ có thể làm hỏng tích hợp. Gọi trực tiếp IP còn có thể đi vòng qua gateway nơi áp dụng xác thực, rate limit, ghi log và chính sách bảo mật.

Trong một số hạ tầng, IP cố định hoặc allowlist IP vẫn cần thiết theo yêu cầu mạng. **Allowlist IP là ràng buộc kết nối**, không thay cho danh tính ứng dụng và phân quyền nghiệp vụ.

## 3. Địa chỉ dịch vụ: điểm truy cập năng lực

### 3.1. Domain, service name, base URL và endpoint

Một **địa chỉ dịch vụ** thường biểu diễn bằng tên DNS hoặc **base URL** trong cấu hình ứng dụng:

```text
Base URL công khai:       https://api.warehouse.example/v1
Tên service nội bộ:       inventory.internal.example
Endpoint cụ thể:          GET /v1/warehouses/WH-HCM/inventory/SKU-101
```

Ở ví dụ này, `https://api.warehouse.example` là **origin** HTTP (scheme + host + port hiệu lực). `/v1` có thể là tiền tố tuyến/phiên bản trong base URL do hợp đồng quy định. Cụm “service address” không phải một kiểu dữ liệu chuẩn duy nhất của HTTP: tùy tài liệu, nó có thể chỉ **hostname**, **origin**, **base URL**, hoặc một **endpoint URL**. Khi giao tiếp giữa nhóm, hãy nói rõ đang dùng nghĩa nào.

Một endpoint API thường được mô tả bằng **method + đường dẫn** (và yêu cầu về headers/body), chẳng hạn `GET /v1/warehouses/{warehouseId}/inventory/{sku}`. Method xác định **hành động**, còn URI xác định **đích/tài nguyên**; method không phải một phần của URI.

### 3.2. DNS và service discovery tách tên logic khỏi nơi chạy

Trong một lời gọi HTTPS thông thường, client có thể nhờ DNS phân giải hostname ra IP của edge/gateway; sau đó tạo kết nối. Nhưng DNS không giải thích ý nghĩa của `SKU-101` và không nhất thiết trỏ thẳng tới instance chứa dữ liệu đó.

```text
api.warehouse.example
       | DNS / kết quả cache
       v
203.0.113.10 (IP điểm tiếp nhận)
       | HTTP routing / load balancing
       v
inventory-service (tên logic nội bộ)
       | service discovery / chọn instance
       +--> 10.20.1.24:8080
       +--> 10.20.1.25:8080
```

Trong các hệ thống container/service mesh, service discovery có thể sử dụng DNS nội bộ, registry hoặc cơ chế riêng của nền tảng. **Tên dịch vụ nội bộ** có thể không truy cập được từ Internet. Consumer bên ngoài chỉ cần biết endpoint được công bố và cơ chế xác thực, không cần biết địa chỉ pod.

### 3.3. Một hostname có thể dẫn tới nhiều API

Gateway có thể công bố:

| URL | Dịch vụ logic tiếp nhận |
| --- | --- |
| `https://api.business.example/v1/inventory/...` | Inventory service |
| `https://api.business.example/v1/orders/...` | Order service |
| `https://api.business.example/v1/payments/...` | Payment service |

Các URL cùng origin nhưng khác route. Nếu chuyển Inventory service sang nhóm máy khác, gateway chỉ cần cập nhật đích nội bộ; **client vẫn dùng hợp đồng công khai cũ** nếu hành vi không đổi.

Ngược lại, nhiều tên công khai có thể dẫn tới cùng gateway/IP nhưng mang chính sách xác thực, tenant hoặc phiên bản khác nhau. Không nên suy luận rằng hai URL là một API chỉ vì DNS trả cùng IP.

### 3.4. Địa chỉ dịch vụ qua các môi trường

```text
Phát triển:  https://api.dev.warehouse.example
Kiểm thử:   https://api.staging.warehouse.example
Sản xuất:   https://api.warehouse.example
```

Các hostname đều là giả định. Mỗi môi trường có thể dùng **dữ liệu, credential, chính sách và giới hạn riêng**. Chọn sai base URL có thể tạo dữ liệu thử nghiệm tại nơi không mong muốn hoặc làm lộ credential. Nên cấu hình URL theo môi trường và triển khai, xác minh TLS/hostname và cấp quyền phù hợp; không chôn IP nội bộ hoặc secret vào source code.

## 4. Định danh tài nguyên: đối tượng API nói đến

### 4.1. Resource không đồng nghĩa bản ghi vật lý

**Tài nguyên HTTP** là một đối tượng hoặc khái niệm mà URI định danh và API cung cấp representation/hành vi của nó. Nó có thể là sản phẩm, giỏ hàng, một bản giữ hàng, một tập kết quả tìm kiếm, hoặc trạng thái của một tác vụ; không nhất thiết tương ứng đúng một hàng trong database.

Ví dụ tài nguyên “tồn khả dụng của một SKU tại một kho”:

```text
/v1/warehouses/WH-HCM/inventory/SKU-101
             |                     |
             +-- warehouseId       +-- sku
```

Trong ngữ cảnh hợp đồng của ví dụ này, cặp `(warehouseId, sku)` quyết định **một tài nguyên tồn kho cụ thể**. Còn `SKU-101` là **định danh nghiệp vụ của mã hàng**, có thể được dùng ở nhiều hệ thống, kho và URI khác nhau. Nếu chỉ truyền `SKU-101`, không thể tự biết đang hỏi kho nào trừ khi hợp đồng quy định sẵn một ngữ cảnh kho mặc định.

### 4.2. Phân biệt ID nghiệp vụ, URI và URL

| Dạng | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Business ID** | `SKU-101` hoặc `res_8472` | Mã/khóa do hệ thống quản lý nghiệp vụ; tự nó không nhất thiết là URL. |
| **Path của tài nguyên** | `/v1/warehouses/WH-HCM/inventory/SKU-101` | Đường dẫn trong một không gian URL; cần origin tương ứng để tạo URL đầy đủ. |
| **URI tuyệt đối** | `https://api.warehouse.example/v1/warehouses/WH-HCM/inventory/SKU-101` | Định danh tài nguyên đầy đủ theo URI dạng HTTPS. |
| **URL** | Cùng ví dụ HTTPS ở trên | Một dạng URI còn cung cấp cách truy cập tài nguyên qua cơ chế được chỉ ra. |
| **URI tham chiếu tương đối** | `../inventory/SKU-101` | Phải giải theo base URI mới xác định đích cuối cùng. |
| **URN** | `urn:example:product:SKU-101` | Minh họa một URI định danh theo không gian tên, không mặc nhiên có endpoint HTTP để gọi. |

URI là khái niệm tổng quát về **định danh tài nguyên**. URL thường là URI thể hiện cách xác định vị trí/truy cập; URN là cách định danh theo tên. Không nên coi mọi URI đều gọi được bằng HTTP. Với API HTTP, provider thường công bố HTTPS URL; **đổi IP phục vụ URL** không làm URI tài nguyên đổi.

### 4.3. Một tài nguyên có thể có nhiều đường tham chiếu

Một nguồn dữ liệu có thể được truy cập bằng alias, đường dẫn phiên bản, route qua gateway khác hoặc tham chiếu do API trả về. Tuy nhiên, **hai URI khác nhau không mặc nhiên là cùng một tài nguyên**. API phải công bố quan hệ đó, nếu cần có thể dùng redirect hoặc link canonical phù hợp.

Ví dụ giả định:

```text
/v1/products/SKU-101
/v1/catalog/items/SKU-101
```

Hai đường trên có thể được thiết kế để cùng tham chiếu một mặt hàng, nhưng cũng có thể là hai cách nhìn nghiệp vụ khác nhau. Cùng `SKU-101` không đủ để tự kết luận chúng hoàn toàn tương đương.

**ID ổn định** giúp tích hợp tránh gắn nghiệp vụ với dữ liệu dễ đổi như tên hiển thị, thứ tự bản ghi hay địa chỉ IP. Nếu mã nghiệp vụ có thể tái sử dụng hoặc đổi theo thời gian, hợp đồng phải nói rõ quy tắc và cách tham chiếu bản ghi cũ.

## 5. Phân tích URL: phần nào thuộc dịch vụ, phần nào thuộc tài nguyên?

Xem URL minh họa:

```text
https://api.warehouse.example:443/v1/warehouses/WH-HCM/inventory/SKU-101?include=reservations#availability
```

| Thành phần | Giá trị | Vai trò |
| --- | --- | --- |
| **Scheme** | `https` | Chọn cơ chế truy cập HTTP trên kết nối bảo mật. |
| **Host** | `api.warehouse.example` | Tên điểm tiếp nhận dịch vụ, được dùng trong phân giải/routing và xác minh TLS. |
| **Port** | `443` | Cổng đích; có thể lược bỏ vì là cổng mặc định của HTTPS. |
| **Path** | `/v1/warehouses/WH-HCM/inventory/SKU-101` | Tuyến API và thông tin định danh tài nguyên theo hợp đồng. |
| **Query** | `include=reservations` | Tham số điều chỉnh representation hoặc thao tác đọc theo hợp đồng. |
| **Fragment** | `availability` | Tham chiếu phía client tới một phần của representation; **không gửi trong request target HTTP**. |

Điều quan trọng là **từng thành phần có trách nhiệm khác nhau**:

- Scheme, host và port giúp client xác định **origin** và thiết lập đường truy cập; DNS/transport quyết định điểm mạng sẽ kết nối.
- Path và query được ứng dụng/gateway giải nghĩa theo **hợp đồng** để tìm tài nguyên, chọn thao tác hoặc điều chỉnh cách trả dữ liệu.
- Fragment thuộc cơ chế tham chiếu phía client và không được gửi cho HTTP server.

Ví dụ request HTTP/1.1 thực tế do client gửi thường chứa **request target** dạng path + query, còn host xuất hiện riêng:

```http
GET /v1/warehouses/WH-HCM/inventory/SKU-101?include=reservations HTTP/1.1
Host: api.warehouse.example
Accept: application/json
Authorization: Bearer <access-token>
```

Ví dụ có `:443` ở URL nhưng header `Host` không cần ghi cổng mặc định; với cổng không mặc định, authority thường bao gồm cổng đó. HTTP/2 và HTTP/3 sử dụng các **pseudo-header** như `:method`, `:scheme`, `:authority`, `:path` thay cho request line HTTP/1.1. Cùng một URL logic có thể được biểu diễn khác ở từng phiên bản HTTP.

### 5.1. Query có thể ảnh hưởng tới định danh hay chỉ cách hiển thị

Không có quy tắc chung rằng **mọi query chỉ dùng để lọc** hoặc **mọi query luôn tạo tài nguyên hoàn toàn khác**. Hợp đồng phải định nghĩa ngữ nghĩa:

- `?include=reservations` có thể chỉ yêu cầu mở rộng representation của tài nguyên tồn kho.
- `?warehouseId=WH-HCM` trên endpoint danh sách có thể giới hạn tập kết quả theo kho.
- `?cursor=abc&limit=100` có thể chọn một trang dữ liệu.

Tuy vậy, query là **một phần của URI**: các chuỗi khác nhau có thể được cache, log và định tuyến khác nhau theo chính sách. Khi định nghĩa cache hoặc chữ ký HTTP, phải xét cách chuẩn hóa và so khớp URI theo hợp đồng; không tự ý giả định mọi biến thể query là tương đương.

### 5.2. Ký tự đặc biệt và mã hóa URI

Path parameter và query parameter cần được **mã hóa đúng** theo cú pháp URI. Ví dụ nếu mã hàng chứa dấu `/` thì gắn thẳng vào path có thể làm thay đổi các segment; hãy dùng thư viện xây URI/percent-encoding phù hợp thay vì nối chuỗi thủ công. Server và gateway có thể xử lý dấu `%2F` hoặc chuẩn hóa đường dẫn khác nhau; hợp đồng nên tránh thiết kế định danh mơ hồ với ký tự phân tách.

Tên host thường không phân biệt hoa thường theo DNS, nhưng **path và mã ID không được mặc định không phân biệt hoa thường**. Việc `SKU-101` có khác `sku-101` hay không phải được định nghĩa. Query có thể bị ghi vào lịch sử và log trung gian; không truyền password, token hoặc dữ liệu bí mật qua URL.

## 6. Đi qua mạng nhưng vẫn giữ nguyên ý nghĩa tài nguyên

Đây là một luồng logic của lần gọi đọc tồn kho:

```mermaid
sequenceDiagram
    autonumber
    participant C as Ứng dụng bán hàng
    participant D as DNS
    participant G as Gateway 203.0.113.10:443
    participant S as Inventory service
    participant B as Kho dữ liệu
    C->>D: Tra api.warehouse.example
    D-->>C: 203.0.113.10 (ví dụ)
    C->>G: HTTPS GET /v1/warehouses/WH-HCM/inventory/SKU-101
    Note over G: Dựa vào host/path để chọn service
    G->>S: Chuyển request tới instance được chọn
    Note over S: Đọc warehouseId + sku theo hợp đồng
    S->>B: Tìm tồn khả dụng của WH-HCM, SKU-101
    B-->>S: availableQuantity = 12
    S-->>G: 200 OK + JSON
    G-->>C: 200 OK + JSON
```

Ở đây:

1. **DNS** chỉ giúp tìm IP của điểm truy cập; không hiểu `warehouseId` hay `sku`.
2. **TLS** bảo vệ đường client–gateway và giúp client xác minh tên đích theo chứng chỉ phù hợp; các chặng gateway–service có chính sách kết nối riêng.
3. **Gateway** dùng hostname, tuyến/path và các quy tắc khác để chuyển tiếp request; có thể tự từ chối vì xác thực/quota trước khi service xử lý.
4. **Service** hiểu mô hình tài nguyên, kiểm tra quyền, kiểm tra dữ liệu và tìm kết quả nghiệp vụ.
5. **Response** quay lại theo đường logic mà proxy thiết lập; client thường không biết IP của instance đã đọc database.

Một response minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
ETag: "inv-WH-HCM-SKU-101-v9"

{
  "sku": "SKU-101",
  "warehouseId": "WH-HCM",
  "availableQuantity": 12,
  "self": "https://api.warehouse.example/v1/warehouses/WH-HCM/inventory/SKU-101"
}
```

Trường `self` là link do API ví dụ chọn cung cấp, **không phải trường HTTP bắt buộc**. Nó cho consumer URL để tham chiếu tài nguyên mà không cần biết IP và port nội bộ. `ETag` ở đây là ví dụ validator representation; không phải version của gateway hay địa chỉ mạng. Cần xác nhận cache policy phù hợp tính riêng tư và sự biến động của tồn kho.

### 6.1. Tạo tài nguyên mới: để server cấp URI

Khi tạo bản giữ hàng, client thường không biết trước ID do server cấp:

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Content-Type: application/json
Authorization: Bearer <access-token>
Idempotency-Key: checkout-0042

{
  "externalOrderId": "checkout-0042",
  "warehouseId": "WH-HCM",
  "sku": "SKU-101",
  "quantity": 2
}
```

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/reservations/res_8472

{
  "id": "res_8472",
  "externalOrderId": "checkout-0042",
  "status": "reserved"
}
```

`Location` ở response `201` có thể là tham chiếu URI tương đối hoặc URL tuyệt đối hợp lệ. Client cần giải URI tương đối dựa trên URI của request theo quy tắc phù hợp, không mặc định `Location` là địa chỉ IP hay đường dẫn tệp. Ví dụ, hệ thống nên công bố URL/URI có thể truy cập từ phía consumer; không đưa `http://10.20.1.24:8080/...` vào `Location` cho client Internet nếu địa chỉ đó chỉ tồn tại nội bộ.

`externalOrderId` thuộc phía bán hàng, còn `res_8472` do phía kho cấp. Chúng có thể liên kết một-một theo hợp đồng hoặc có quan hệ phức tạp hơn; **không nên dùng chung một ID chỉ vì cả hai hệ thống đều gọi đó là “mã đơn”**.

## 7. Khi một lớp thay đổi, lớp nào cần giữ ổn định?

| Biến cố | Địa chỉ mạng | Địa chỉ dịch vụ | Định danh tài nguyên | Việc phía consumer nên làm |
| --- | --- | --- | --- | --- |
| Autoscale/thay instance | IP/port backend có thể thay | URL công khai thường giữ nguyên | URI tài nguyên giữ nguyên | Tiếp tục gọi URL theo hợp đồng; không lưu cứng IP instance |
| Chuyển gateway/CDN | IP public có thể đổi, DNS cập nhật | Tên host và base URL có thể giữ nguyên | URI giữ nguyên nếu origin/path không đổi | Tôn trọng DNS, vòng đời connection, TLS; không pin địa chỉ cũ |
| Đổi tên miền công khai | IP có thể giữ hoặc đổi | Base URL thay đổi | URI tuyệt đối cũng có thể đổi | Có kế hoạch migration, redirect/link, cập nhật client và chính sách chứng chỉ |
| Phát hành `/v2` | Backend có thể giữ nguyên | Route hoặc version thay | URI của endpoint `v2` khác `v1` | Kiểm tra ngữ nghĩa/schema và khả năng tương thích |
| Đổi tên hiển thị sản phẩm | Không liên quan | Không liên quan | ID/URI lý tưởng vẫn ổn định | Dùng ID bền vững, không dùng tên hiển thị làm khóa |
| Gộp hoặc tách tài nguyên | Không nhất thiết đổi | Không nhất thiết đổi | Có thể phải tạo ID/URI mới | Công bố mapping, lifecycle và cách xử lý link cũ |

“Giữ nguyên” là **mục tiêu thiết kế**, không phải bảo đảm tự động. Nếu API dùng hostname trong URI tuyệt đối, đổi hostname thực sự có thể làm URI thay đổi. Vì vậy nhà cung cấp API cần chính sách alias, redirect, vòng đời phiên bản hoặc tham chiếu canonical nếu muốn duy trì tương thích.

### Độ tin cậy khi DNS hoặc địa chỉ instance thay đổi

DNS có TTL và nhiều tầng cache. Client có thể giữ connection pool lâu hơn TTL hoặc tiếp tục dùng địa chỉ đã phân giải trước đó. Trong chuyển vùng/failover, không nên kỳ vọng mọi client ngay lập tức nối tới IP mới khi bản ghi DNS vừa đổi. Cần thiết kế cơ chế reconnect, refresh DNS phù hợp HTTP client, timeout và retry có giới hạn.

**Retry phải xét ngữ nghĩa thao tác.** Tự động gọi lại `GET` thường ít rủi ro side effect hơn `POST` tạo giao dịch, nhưng cũng phải xét tần suất và giới hạn tải. Nếu `POST` bị timeout sau khi server đã commit, đổi IP khi retry không giúp biết giao dịch đã xảy ra hay chưa; cần idempotency hoặc tra cứu kết quả theo hợp đồng.

## 8. Ranh giới lỗi: địa chỉ sai khác tài nguyên không tồn tại

Cùng một câu “không truy cập được API” có thể do những vấn đề hoàn toàn khác nhau.

| Biểu hiện từ client | Tầng có khả năng liên quan | Điều kiểm tra tiếp theo |
| --- | --- | --- |
| Không phân giải được `api.warehouse.example` | DNS/tên dịch vụ | Tên đúng môi trường chưa, DNS nội bộ/công khai, resolver và cache |
| Phân giải được IP nhưng `connection refused` hoặc connect timeout | Đường mạng, cổng, firewall, upstream | IP/port, route, kết nối, quy định cho phép truy cập |
| Chứng chỉ TLS không khớp hostname | Kết nối bảo mật/tên dịch vụ | Tên client đang dùng, chứng chỉ, SNI, proxy/TLS termination |
| Nhận `404 Not Found` | Có thể route không khớp hoặc tài nguyên không tồn tại | Gateway đã tìm đúng service chưa, path/version/ID đúng chưa, log ứng dụng |
| Nhận `401` hoặc `403` | Danh tính/quyền | Credential, audience/scope, quyền theo đối tượng; không tự đổi IP để “vượt” lỗi |
| Nhận `502`, `503`, `504` | Proxy/gateway hoặc service/phụ thuộc | Sức khỏe upstream, kết nối gateway–service, timeout, log/trace các chặng |
| Nhận `200` nhưng dữ liệu của kho khác | Định danh tài nguyên/ngữ nghĩa nghiệp vụ | `warehouseId`, mapping, tenant context, kiểm tra quyền và dữ liệu |
| Client timeout sau khi gửi `POST` | Chặng phản hồi hoặc xử lý ở server | Kết quả **chưa biết**; tra cứu trạng thái/idempotency trước khi retry |

Đặc biệt, **404 không tự cho biết “IP không tồn tại”**: nếu nhận được HTTP `404`, một thành phần HTTP đã xử lý và trả response. Nó có thể do gateway không nhận ra route hoặc service không tìm thấy tài nguyên. Cần mã theo dõi, logs và khả năng đối chiếu để phân biệt nguồn.

### 8.1. Cách kiểm tra một vấn đề định tuyến

Với môi trường thực có quyền truy cập, các thao tác chẩn đoán thường gồm:

1. Xác nhận URL mà ứng dụng đang dùng, gồm scheme, hostname, port, path, query và phiên bản.
2. Kiểm tra DNS có trả địa chỉ hợp lệ cho **đúng môi trường** hay không; xác nhận có proxy/VPN hay service discovery nội bộ.
3. Kiểm tra kết nối và TLS tới hostname đã công bố; kiểm tra lỗi chứng chỉ, timeout và redirect.
4. Đối chiếu HTTP status, headers, request ID/trace ID giữa client, gateway và service.
5. Xác minh tài nguyên nghiệp vụ thực sự tồn tại, client có quyền và ID có thuộc đúng tenant/kho không.

Ví dụ lệnh chỉ để minh họa cách đặt câu hỏi (hostname `.example` là miền dành cho tài liệu, không phải endpoint đang chạy):

```bash
# Xem phân giải tên từ môi trường chạy client
nslookup api.warehouse.example

# Xem kết nối TLS, request, response và headers khi kiểm thử
curl --verbose --include \
  --header 'Accept: application/json' \
  'https://api.warehouse.example/v1/warehouses/WH-HCM/inventory/SKU-101'
```

Khi chia sẻ output `curl --verbose`, cần ẩn token, cookie, dữ liệu cá nhân và thông tin hạ tầng nhạy cảm. Kết quả chẩn đoán từ **máy của bạn** có thể khác server chạy ứng dụng vì DNS, proxy, firewall và cấu hình mạng khác nhau. Việc DNS trả IP không chứng minh ứng dụng hoặc endpoint nghiệp vụ khỏe mạnh.

## 9. Bảo mật và tính tương thích theo từng lớp

### 9.1. Tên miền và TLS không phải bảo đảm nghiệp vụ

HTTPS giúp bảo vệ chặng kết nối được thiết lập và cho phép xác minh chứng chỉ với tên đích. Với nhiều website dùng chung một IP, TLS/SNI và thông tin HTTP `Host`/`:authority` giúp các tầng tương ứng chọn hostname/virtual host thích hợp. Nhưng một kết nối TLS hợp lệ **không tự chứng minh caller được phép đọc `SKU-101` của `WH-HCM`**. Server vẫn phải xác thực, phân quyền theo tài nguyên và giới hạn dữ liệu trả về.

Nếu dùng reverse proxy, các header như `Forwarded`, `X-Forwarded-Host` và `X-Forwarded-For` có thể giúp ứng dụng biết thông tin request bên ngoài. **Không tin các giá trị do client tự gửi**: chỉ dùng chúng theo cấu hình proxy đáng tin cậy, tránh giả mạo host/client IP và tạo URL phản hồi sai.

### 9.2. Đừng để địa chỉ triển khai lọt vào hợp đồng công khai

Một response như `Location: http://10.20.1.24:8080/v1/reservations/res_8472` thường là dấu hiệu **URL nội bộ bị lộ**, có thể không truy cập được từ consumer bên ngoài. Provider nên tạo link công khai theo cấu hình canonical origin hoặc theo cơ chế reverse proxy đáng tin cậy. Đừng lấy tùy tiện `Host` do người gọi gửi để dựng URL tuyệt đối nếu chưa kiểm tra host được phép.

Trong thiết kế multi-tenant, ngay cả khi URI định danh tài nguyên đúng cú pháp, server cần đối chiếu quyền trên **tài nguyên cụ thể**. Tránh kiểu lỗi mà thay `warehouseId` trên path là xem được tồn kho của đối tác khác.

### 9.3. Quản lý phiên bản và hợp đồng

Version ở `/v1` là một cách biểu diễn **phiên bản API**, không đồng nghĩa:

- địa chỉ IP/gateway đang là phiên bản 1;
- bản ghi tồn kho có version 1;
- mọi hệ thống backend đã deploy cùng phiên bản;
- URI `/v2/...` và `/v1/...` chắc chắn cùng ngữ nghĩa.

Một API cần chiến lược tương thích: đổi IP/instance thường là thay đổi triển khai; đổi hostname/path/schema có thể là thay đổi hợp đồng cần thông báo, kiểm thử, redirect hoặc hỗ trợ song song. Các ID tài nguyên và mã lỗi đã được consumer lưu cũng là một phần cần xem xét khi nâng cấp.

## 10. Thực hành: phân loại chính xác các trường thông tin

Giả sử client gửi request:

```http
GET /v1/warehouses/WH-HCM/inventory/SKU-101?include=metadata HTTP/1.1
Host: api.warehouse.example
Accept: application/json
Authorization: Bearer <access-token>
```

DNS tại thời điểm gọi trả `203.0.113.10`. Gateway chuyển tiếp tới instance `10.20.1.25:8080`. API trả `200 OK` với dữ liệu `SKU-101` của `WH-HCM`.

**Câu 1. Đâu là địa chỉ mạng, đâu là địa chỉ dịch vụ?**  
`203.0.113.10:443` là điểm kết nối mạng công khai minh họa; `10.20.1.25:8080` là địa chỉ instance nội bộ. `https://api.warehouse.example` là origin truy cập dịch vụ; hostname là đầu vào cho DNS và định tuyến.

**Câu 2. Đâu là định danh tài nguyên?**  
Path `/v1/warehouses/WH-HCM/inventory/SKU-101` chọn tài nguyên theo hợp đồng. Cặp business ID `WH-HCM` và `SKU-101` giúp định danh ngữ nghĩa; query `include=metadata` thay đổi representation theo quy tắc đã định.

**Câu 3. Nếu instance đổi sang `10.20.1.26`, client có phải sửa URL không?**  
Không nếu tên dịch vụ và gateway tiếp tục định tuyến đúng theo hợp đồng. Đây là lợi ích của việc tách địa chỉ logic khỏi địa chỉ triển khai.

**Câu 4. Nếu gọi URL vẫn nhận `200` nhưng sai kho, nên sửa DNS trước?**  
Không có căn cứ ưu tiên DNS. Cần kiểm tra path, mapping `warehouseId`, tenant, chính sách phân quyền và dữ liệu phía server vì request đã đến thành phần HTTP có trả response.

**Câu 5. Nếu gọi `GET` trả `404`, có khẳng định SKU không tồn tại?**  
Chưa. `404` có thể do định tuyến gateway không khớp, sai phiên bản/path, thiếu quyền làm server che tài nguyên, hoặc tài nguyên thực sự không tồn tại. Đối chiếu hợp đồng và log/trace để xác định.

**Câu 6. Dùng URL gắn `#availability` có giúp server biết phải đọc phần availability không?**  
Không. Fragment `#availability` không được gửi trong HTTP request target. Muốn chọn dữ liệu server trả, dùng path/query/header theo hợp đồng.

## Ghi nhớ

**Địa chỉ mạng** cho biết request được chuyển đến điểm kết nối nào (IP, port, giao thức). **Địa chỉ dịch vụ** cho biết API được công bố qua tên/endpoint nào, có thể qua DNS, gateway và service discovery. **Định danh tài nguyên** cho biết đối tượng nghiệp vụ nào mà API đang đọc hoặc thay đổi, thường được biểu diễn bằng URI cùng các khóa nghiệp vụ có nghĩa.

Ba lớp có liên hệ nhưng không thể thay thế cho nhau: **đổi IP không đồng nghĩa đổi tài nguyên**, **cùng IP không đồng nghĩa cùng dịch vụ**, và **đúng URL chưa bảo đảm đúng quyền hay đúng dữ liệu nghiệp vụ**. Một hợp đồng tích hợp tốt giữ URL công khai và ngữ nghĩa tài nguyên ổn định khi hạ tầng đổi, đồng thời quy định rõ routing, xác thực, xử lý lỗi, timeout và cách kiểm chứng kết quả qua request–response.
