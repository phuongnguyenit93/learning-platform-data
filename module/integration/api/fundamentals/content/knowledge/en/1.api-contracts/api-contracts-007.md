# Che giấu chi tiết triển khai và giảm phụ thuộc giữa các bên

## 1. Vì sao một API cần tạo ranh giới giữa các hệ thống?

Giả sử hệ thống bán hàng cần kiểm tra hàng còn có thể bán trước khi nhận đơn. Bộ phận kho đang lưu dữ liệu trong PostgreSQL; bộ phận bán hàng có một ứng dụng riêng. Một cách làm ban đầu là cấp quyền cho ứng dụng bán hàng truy vấn trực tiếp bảng `warehouse_stock`:

```sql
SELECT sku, quantity_on_hand - quantity_reserved AS available
FROM warehouse_stock
WHERE sku = 'SKU-1042';
```

Yêu cầu “kiểm tra hàng có thể bán” được đáp ứng nhanh. Tuy nhiên, ứng dụng bán hàng nay biết tên bảng, tên cột, công thức tính tồn, cấu trúc cơ sở dữ liệu và cách kết nối đến hệ thống kho. Nếu kho chuyển dữ liệu sang hệ thống quản lý khác, tách bảng, thêm hàng đang vận chuyển hoặc thay đổi quy tắc giữ hàng, ứng dụng bán hàng có nguy cơ phải sửa theo.

Trong bài **API như hợp đồng giao tiếp giữa các hệ thống** của module `INTEGRATION_API_FUNDAMENTALS`, một mục đích quan trọng của API là đặt **ranh giới ổn định** giữa bên cung cấp (*provider*) và bên sử dụng (*consumer*). Consumer hỏi về **khả năng nghiệp vụ được công bố**; provider tự quyết định dùng database, cache, hàng đợi, thuật toán hay dịch vụ nào để đáp ứng.

Một API tốt **che giấu chi tiết triển khai có thể thay đổi**, đồng thời **công bố đủ hành vi và điều kiện mà consumer cần biết** để tích hợp đúng.

## 2. Che giấu chi tiết triển khai (information hiding) là gì?

**Che giấu thông tin triển khai** là nguyên tắc thiết kế: những quyết định nội bộ có khả năng thay đổi nên được giữ phía sau một giao diện ổn định, thay vì buộc các bên phụ thuộc vào chúng. Đó là một hình thức *encapsulation* ở cấp hệ thống.

Với ví dụ kho hàng, API có thể công bố:

```http
GET /v1/inventory/SKU-1042/availability HTTP/1.1
Host: inventory.example.org
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "sku": "SKU-1042",
  "availableToSell": 18,
  "unit": "item",
  "asOf": "2026-11-27T08:00:00Z"
}
```

Phía sau API, provider có thể tính `availableToSell` từ nhiều nguồn hoặc dùng cache. Consumer chỉ cần hiểu **ý nghĩa** và **độ mới của số liệu**. Trường `asOf` là một ví dụ giúp công bố thời điểm dữ liệu phản ánh trạng thái tồn kho; chỉ thêm trường này nếu provider thực sự có thể xác định và đáp ứng ý nghĩa đó. `Cache-Control: no-store` được dùng ở đây để minh họa yêu cầu không lưu response trong cache theo HTTP; nó không bảo đảm dữ liệu nguồn luôn cập nhật tức thời.

Hai mô hình kết nối:

```mermaid
flowchart TB
    subgraph Direct["Phụ thuộc trực tiếp vào chi tiết nội bộ"]
        A["Ứng dụng bán hàng"] -->|"SQL, schema, thông tin DB"| D[("CSDL kho")]
    end
    subgraph Contract["Phụ thuộc vào hợp đồng API"]
        B["Ứng dụng bán hàng"] -->|"GET /inventory/{sku}/availability"| API["API kiểm tra tồn"]
        API --> S["Quy tắc nghiệp vụ kho"]
        S --> X[("CSDL / cache / hệ thống kho")]
    end
```

Với mô hình thứ hai, ứng dụng bán hàng biết contract nhưng **không biết** provider đang lưu dữ liệu trong bảng nào hoặc dùng ngôn ngữ lập trình nào. Provider có quyền điều chỉnh kiến trúc nội bộ miễn vẫn thỏa hợp đồng đã cam kết.

### 2.1. Những gì nên che giấu

| Chi tiết nội bộ | Vì sao không nên buộc consumer biết? |
| --- | --- |
| Tên bảng, cột, khóa ngoại, câu SQL | Cấu trúc lưu trữ thường thay đổi theo tối ưu hoặc di chuyển dữ liệu. |
| Ngôn ngữ/framework, tên class, package | Consumer không cần được biên dịch hoặc triển khai cùng công nghệ provider. |
| Sơ đồ microservice, luồng gọi nội bộ | Provider có thể tách/gộp service và định tuyến lại. |
| Thuật toán tính toán, chiến lược cache | Có thể tối ưu trong khi giữ nguyên kết quả và những ràng buộc được công bố. |
| Tên topic hàng đợi, job nội bộ, bảng trạng thái | Consumer không nên phải hiểu cấu trúc điều phối và triển khai nội bộ. |
| Địa chỉ máy chủ nội bộ, credential, quy tắc vận hành riêng | Gắn chặt hệ thống và có thể tạo rủi ro bảo mật. |

**Ngoại lệ có chủ đích:** trong một API quản trị, API hạ tầng hoặc dịch vụ dữ liệu chuyên biệt, một số chi tiết vốn là *đối tượng nghiệp vụ* đối với consumer. Chẳng hạn API quản lý schema có thể cần công bố tên bảng. Nguyên tắc không phải “cấm công bố mọi chi tiết kỹ thuật”, mà là **công bố đúng điều consumer thực sự cần và cam kết duy trì**.

### 2.2. Những gì phải công bố rõ

Che giấu nội bộ không đồng nghĩa với một “hộp đen” khó dùng. API phải làm rõ:

- **Hành vi nghiệp vụ:** `availableToSell` là lượng có thể bán tại thời điểm nào, đã trừ hàng giữ chỗ chưa, tính theo đơn vị nào?
- **Cấu trúc request/response:** method, URL/path, query, headers, schema, kiểu dữ liệu, giá trị có thể rỗng.
- **Kết quả và lỗi:** khi SKU không tồn tại, dữ liệu tạm thời không khả dụng hoặc người gọi không có quyền thì trả gì?
- **Tính nhất quán và thời gian:** dữ liệu có thể trễ không; nếu có, cam kết độ mới theo điều kiện nào?
- **Bảo mật và vận hành:** cách xác thực, phân quyền, giới hạn tốc độ, timeout, retry, phân trang và chính sách phiên bản nếu liên quan.

**Điều được phép thay đổi** là cách provider thực hiện; **điều consumer dựa vào** là ngữ nghĩa và hành vi đã công bố.

## 3. “Giảm phụ thuộc” thực sự là giảm những phụ thuộc nào?

Trong thiết kế tích hợp, *coupling* là mức độ một hệ thống phải biết, giả định hoặc thay đổi theo hệ thống khác. Có nhiều chiều phụ thuộc:

| Dạng phụ thuộc | Biểu hiện khi tích hợp trực tiếp | API có thể cải thiện bằng cách |
| --- | --- | --- |
| **Cấu trúc dữ liệu** | Consumer dùng tên bảng/cột hoặc model ORM của provider. | Công bố DTO/schema theo khái niệm nghiệp vụ ổn định. |
| **Công nghệ** | Consumer cần thư viện nội bộ hoặc cùng framework. | Dùng giao thức/định dạng được thống nhất như HTTP + JSON. |
| **Triển khai** | Thay DB hoặc tách service khiến consumer phải sửa. | Giữ giao diện ngoài; thay đổi kiến trúc sau API/gateway. |
| **Ngữ nghĩa** | Consumer phải tự tính quy tắc nghiệp vụ của provider. | Provider công bố thao tác và kết quả nghiệp vụ có định nghĩa rõ. |
| **Thời gian** | Hai hệ thống phải cùng hoạt động tại một thời điểm. | Dùng mô hình bất đồng bộ khi bài toán cho phép; định nghĩa trạng thái và retry. |
| **Vận hành** | Consumer phải biết từng node nội bộ và cách phục hồi. | Công bố địa chỉ ổn định, tình trạng lỗi, timeout, giới hạn, cơ chế phục hồi. |

API **không xóa bỏ phụ thuộc**: consumer vẫn phụ thuộc vào tên field, ngữ nghĩa, quyền truy cập, chất lượng dịch vụ và các cam kết hoạt động. Mục tiêu là **chuyển phụ thuộc từ chi tiết dễ thay đổi sang hợp đồng được quản lý**.

Một sự phụ thuộc chỉ thực sự giảm nếu provider có thể thay đổi quyết định nội bộ mà consumer vẫn hoạt động đúng. Nếu response chỉ sao chép nguyên xi bảng database, ta có thể đã thay kết nối SQL bằng HTTP nhưng **vẫn giữ nguyên sự phụ thuộc vào schema nội bộ**.

## 4. Thiết kế từ nhu cầu nghiệp vụ, không từ bảng dữ liệu

### 4.1. Thiết kế khiến consumer biết quá nhiều

Giả sử backend trả nguyên hàng dữ liệu:

```json
{
  "inv_tbl_pk": 85771,
  "wh_id": 12,
  "qty_phys": 21,
  "qty_alloc": 3,
  "calc_mode": "V2_BATCH",
  "sync_job_id": 3399
}
```

Consumer phải biết `qty_phys - qty_alloc` có phải là lượng được phép bán hay không, biết `wh_id` nào cần cộng gộp và hiểu `calc_mode`. Khi provider bổ sung hàng đang trên đường, kiểm đếm hoặc kho cách ly, các giả định này sẽ sai.

### 4.2. Thiết kế định hướng hợp đồng

Một representation theo nhu cầu của consumer có thể là:

```json
{
  "sku": "SKU-1042",
  "availableToSell": 18,
  "unit": "item",
  "asOf": "2026-11-27T08:00:00Z"
}
```

Ý nghĩa hợp đồng giả định:

| Trường | Ý nghĩa công bố | Ràng buộc ví dụ |
| --- | --- | --- |
| `sku` | Mã sản phẩm do đối tác dùng để tra cứu. | Chuỗi không rỗng. |
| `availableToSell` | Số đơn vị hiện được phép nhận đơn theo quy tắc kho. | Số nguyên không âm; **không** phải lời hứa giữ hàng. |
| `unit` | Đơn vị đếm của số lượng. | `item` trong ví dụ. |
| `asOf` | Thời điểm của dữ liệu được dùng để tính kết quả. | Chuỗi thời gian RFC 3339/ISO 8601 có múi giờ. |

Ví dụ này loại bỏ chi tiết công nghệ, nhưng giữ đủ thông tin cho quyết định bán hàng. Đặc biệt, **kiểm tra còn hàng không tương đương đặt giữ hàng**: hai đơn cùng kiểm tra có thể cùng nhìn thấy 18 đơn vị trước khi một bên đặt chỗ. Nếu quy trình cần đảm bảo không bán quá số lượng, provider phải công bố thêm thao tác **giữ/đặt hàng có kiểm soát đồng thời**.

### 4.3. Đặt tên theo nghiệp vụ và tránh rò rỉ cấu trúc bên trong

Tên `availableToSell` có ý nghĩa đối với consumer hơn `qty_phys_minus_alloc_v2`. Tuy nhiên tên đẹp chưa đủ: contract còn phải định nghĩa những đơn nào được tính là “đang giữ chỗ”, liệu số âm được phép hay không, dữ liệu stale được xử lý ra sao và response có thay đổi theo quyền người dùng không.

Đừng dùng chính lớp entity ORM làm response chỉ vì tiện. Entity có thể thêm thuộc tính nội bộ, đổi tên hoặc xuất hiện trường nhạy cảm. Nên có **model hợp đồng (DTO/schema công khai)** và một lớp chuyển đổi từ model nội bộ.

## 5. Ranh giới provider và consumer: ai chịu trách nhiệm gì?

```mermaid
sequenceDiagram
    participant C as Ứng dụng bán hàng
    participant A as Inventory API
    participant B as Nghiệp vụ kho
    participant D as Hệ thống lưu trữ
    C->>A: GET /v1/inventory/SKU-1042/availability
    A->>B: Tra cứu khả năng bán
    B->>D: Đọc dữ liệu theo triển khai hiện tại
    D-->>B: Dữ liệu nội bộ
    B-->>A: Kết quả nghiệp vụ
    A-->>C: 200 + JSON hợp đồng
```

| Provider chịu trách nhiệm | Consumer chịu trách nhiệm |
| --- | --- |
| Công bố và duy trì ngữ nghĩa API. | Gọi đúng endpoint, method và định dạng đã thỏa thuận. |
| Bảo vệ dữ liệu và kiểm soát truy cập. | Lưu trữ, sử dụng và bảo vệ credential của mình. |
| Chuyển đổi từ model nội bộ sang schema công khai. | Parse response theo schema; không dựa vào field không công bố. |
| Mô tả lỗi, timeout, giới hạn và tính nhất quán. | Xử lý lỗi, retry và timeout theo hợp đồng. |
| Quản lý thay đổi tương thích, phiên bản và thông báo di trú. | Test tích hợp khi nâng phiên bản hoặc đổi môi trường. |

Chẳng hạn provider có thể đổi từ một database sang hai microservice nhưng vẫn giữ `GET /v1/inventory/{sku}/availability` và ý nghĩa `availableToSell`. Consumer không phải cập nhật chỉ vì bên kho đổi công nghệ; tuy nhiên provider vẫn phải bảo đảm độ trễ, lỗi và độ mới dữ liệu theo những gì đã cam kết.

## 6. Một hợp đồng HTTP đủ rõ trông như thế nào?

Đây là **ví dụ thiết kế giả định**, không phải chuẩn bắt buộc cho mọi dịch vụ tồn kho.

**Endpoint**

```text
GET https://inventory.example.org/v1/inventory/{sku}/availability
Authorization: Bearer <access-token>
Accept: application/json
```

**Tiền điều kiện:** người gọi có quyền đọc tồn kho; `sku` có định dạng hợp lệ. **Hậu điều kiện:** request không thay đổi tồn kho. Response trả số lượng có thể bán tại thời điểm `asOf` và không giữ hàng cho người gọi.

**Thành công**

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-1042",
  "availableToSell": 18,
  "unit": "item",
  "asOf": "2026-11-27T08:00:00Z"
}
```

**Không tìm thấy SKU**

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "https://inventory.example.org/problems/sku-not-found",
  "title": "SKU không tồn tại",
  "status": 404,
  "code": "SKU_NOT_FOUND"
}
```

Định dạng lỗi trên minh họa cách mở rộng **Problem Details** (RFC 9457) bằng `code` ổn định; `type` minh họa URI tài liệu mô tả lỗi, không phải một đích bắt buộc đang hoạt động. Trong sản phẩm thực, hãy công bố các giá trị `type` và `code` có thật.

| Tình huống | HTTP status có thể dùng | Consumer nên làm gì? |
| --- | --- | --- |
| Lấy dữ liệu thành công | `200 OK` | Đọc body, kiểm tra `asOf` theo nhu cầu. |
| SKU không tồn tại | `404 Not Found` | Hiển thị hoặc xử lý lỗi nghiệp vụ, không retry liên tục. |
| Không có hoặc sai thông tin xác thực | `401 Unauthorized` | Kiểm tra cơ chế xác thực/cấp token. |
| Có danh tính nhưng không đủ quyền | `403 Forbidden` | Không tự động thử lại bằng chính credential đó. |
| Vượt giới hạn yêu cầu | `429 Too Many Requests` | Tôn trọng `Retry-After` nếu có, giảm tốc độ gọi. |
| Lỗi phía server hoặc phụ thuộc tạm thời | `503 Service Unavailable` | Retry có giới hạn, backoff/jitter khi phù hợp. |

Không bắt mọi lỗi phải khớp bảng; điều quan trọng là contract nói rõ **lỗi nào có thể phục hồi** và **phải xử lý theo cách nào**. Với yêu cầu tạo/đổi trạng thái, retry còn phụ thuộc idempotency: gửi lặp một `POST` tạo đơn có thể tạo dữ liệu trùng nếu API không có cơ chế khử lặp được cam kết.

### 6.1. Điều không được che giấu: tính nhất quán và thời gian

Một endpoint đọc số lượng tồn kho có thể trả dữ liệu từ cache với độ trễ chấp nhận được. Nếu consumer dùng nó để quyết định có nhận đơn hay không, contract phải nói rõ đây là **số liệu tham khảo**, hay dữ liệu có ràng buộc độ mới cụ thể. Không nên quảng bá “real-time” nếu triển khai chỉ đồng bộ mỗi vài phút.

Nếu một thao tác là bất đồng bộ, có thể công bố trạng thái theo mẫu:

```http
POST /v1/reservations HTTP/1.1
Host: inventory.example.org
Content-Type: application/json
Idempotency-Key: reservation-request-7198

{"sku": "SKU-1042", "quantity": 2}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/reservations/REQ-7198
```

`202 Accepted` thông báo server đã nhận để xử lý nhưng **chưa cam kết hoàn tất**. Consumer cần endpoint/trạng thái để biết kết quả cuối, cơ chế timeout, và quy tắc chống tạo trùng. Header `Idempotency-Key` là một quy ước được nhiều API sử dụng, **không phải yêu cầu bắt buộc của mọi API HTTP**; chỉ dựa vào nó khi contract công bố rõ cách xử lý và thời hạn lưu key.

## 7. Thay đổi triển khai mà không phá vỡ consumer

Một lợi ích thiết thực của contract là khả năng thay nội bộ theo từng bước:

**Trước khi thay đổi**

```text
Inventory API -> ứng dụng kho -> PostgreSQL
```

**Sau khi thay đổi**

```text
Inventory API -> service tính tồn -> cache / event stream / hệ quản trị mới
```

Consumer vẫn dùng `GET /v1/inventory/{sku}/availability`, cùng schema và cùng ý nghĩa. Để thực sự giữ tương thích, provider phải kiểm tra nhiều mặt hơn việc URL còn tồn tại:

| Khía cạnh hợp đồng | Điều phải bảo toàn hoặc quản lý thay đổi |
| --- | --- |
| Request | Method, path, query, required headers, kiểu dữ liệu, default. |
| Response | Tên trường, kiểu, ý nghĩa, khả năng `null`, đơn vị đo và cấu trúc lỗi. |
| Ngữ nghĩa | Kết quả có cùng cách tính và giới hạn đã cam kết. |
| Trạng thái HTTP | Các tình huống trả `200`, `404`, `409`, `429`, `503` nếu đã công bố. |
| Quy tắc thời gian | Timeout, dữ liệu trễ, xử lý đồng bộ/bất đồng bộ, retry. |
| Bảo mật | Cơ chế xác thực và phạm vi quyền công bố cho consumer. |
| Giới hạn | Rate limit, kích thước page, quy tắc phân trang và thứ tự trả dữ liệu. |

Một thay đổi nội bộ có thể tạo ra **breaking change về hành vi** dù URL và JSON giữ nguyên. Ví dụ: trước đây `availableToSell` luôn tính cả kho khu vực, sau đó chỉ tính kho trung tâm mà không thông báo. Client vẫn parse được JSON nhưng ra quyết định kinh doanh sai.

### 7.1. Thay đổi nào thường an toàn hơn?

- Sửa thuật toán nội bộ nhưng giữ nguyên ý nghĩa đầu ra và cam kết thời gian.
- Thêm một trường response **tùy chọn** trong hệ sinh thái client đã được yêu cầu bỏ qua trường không biết. Một số client strict vẫn có thể vỡ nên cần biết năng lực consumer thực tế.
- Bổ sung endpoint mới không thay đổi endpoint hiện có.
- Tối ưu cache, database, phân vùng, dịch vụ nội bộ mà không phá ràng buộc đã công bố.

Những thay đổi cần được xem xét cẩn trọng: xóa/đổi tên trường; đổi kiểu từ số sang chuỗi; thay đơn vị `item` thành `box`; làm trường bắt buộc trở thành `null`; thêm tham số bắt buộc; đổi mã lỗi hoặc thay ngữ nghĩa retry; chuyển tác vụ đồng bộ sang bất đồng bộ khiến consumer phải polling.

Một phiên bản mới (`/v2`, media type hoặc header theo chiến lược của tổ chức) là lựa chọn khi cần thay đổi phá vỡ contract; **đặt `v2` trong path không tự động bảo đảm chất lượng tương thích**. Cần có thời gian chuyển đổi, tài liệu mapping và kiểm thử với các consumer thực tế.

## 8. Lớp chuyển đổi giúp cách ly domain model

Đối với provider, một lớp **application service/adapter/DTO mapping** giúp API ổn định khi nội bộ thay đổi:

```mermaid
flowchart LR
    C["Consumer"] --> H["HTTP Controller / API Layer"]
    H --> M["DTO + Validation + Mapping"]
    M --> S["Business Service"]
    S --> R["Repository / External Adapter"]
    R --> DB[("Storage / Service nội bộ")]
```

Ví dụ mã giả minh họa:

```typescript
type AvailabilityResponse = {
  sku: string;
  availableToSell: number;
  unit: "item";
  asOf: string;
};

async function getAvailability(sku: string): Promise<AvailabilityResponse> {
  const result = await inventoryDomain.calculateSellableQuantity(sku);

  return {
    sku: result.publicSku,
    availableToSell: result.sellableUnits,
    unit: "item",
    asOf: result.observedAt.toISOString(),
  };
}
```

Mã giả này nêu **ranh giới ánh xạ**, không có nghĩa endpoint production chỉ cần từng đó dòng. Hệ thống thực phải validate path parameter, kiểm tra quyền, xử lý lỗi, timeout và metrics phù hợp.

Phía consumer cũng có thể có **adapter hoặc anti-corruption layer** để chuyển response của đối tác sang model nội bộ. Khi đối tác đổi schema hoặc tổ chức thay nhà cung cấp, sự thay đổi sẽ tập trung ở lớp tích hợp, tránh lan đến toàn bộ hệ thống bán hàng.

## 9. Hợp đồng cần được mô tả và kiểm chứng

**Tài liệu** làm rõ API mong muốn hoạt động thế nào; **kiểm thử hợp đồng** kiểm tra provider còn thực hiện đúng các cam kết mà consumer dựa vào.

Một đoạn OpenAPI 3.1 rút gọn:

```yaml
openapi: 3.1.0
info:
  title: Inventory Availability API
  version: 1.0.0
servers:
  - url: https://inventory.example.org/v1
paths:
  /inventory/{sku}/availability:
    get:
      summary: Tra cứu lượng có thể bán
      parameters:
        - name: sku
          in: path
          required: true
          schema:
            type: string
            minLength: 1
      responses:
        "200":
          description: Số lượng có thể bán theo thời điểm quan sát
          content:
            application/json:
              schema:
                type: object
                required: [sku, availableToSell, unit, asOf]
                properties:
                  sku:
                    type: string
                  availableToSell:
                    type: integer
                    minimum: 0
                  unit:
                    type: string
                    const: item
                  asOf:
                    type: string
                    format: date-time
        "404":
          description: SKU không tồn tại
        "503":
          description: Dịch vụ tạm thời không khả dụng
```

Đoạn trên chỉ mô tả **một phần contract**. Để đủ dùng trong production, còn cần security scheme, ví dụ lỗi, định nghĩa trạng thái, rate limit và các quy tắc phi chức năng bằng tài liệu hoặc phần mở rộng phù hợp. Không phải mọi cam kết như “tồn kho trễ tối đa 30 giây” đều có thể suy ra chỉ từ schema JSON.

### 9.1. Những loại kiểm thử thực sự kiểm tra ranh giới

1. **Schema/contract test:** request và response đúng kiểu, trường bắt buộc, mã trạng thái; ví dụ `availableToSell` không âm và `asOf` hợp lệ.
2. **Behavior/semantic test:** giá trị trả ra có đúng quy tắc nghiệp vụ đã cam kết, kể cả khi thay cách lưu trữ.
3. **Consumer-driven contract test:** ghi nhận các tương tác mà consumer thực sự dựa vào và xác minh provider vẫn đáp ứng chúng. Không nên dùng consumer test để đóng băng cả những chi tiết nội bộ.
4. **Integration test:** kiểm tra xác thực, network, gateway, timeout, mapping, dữ liệu và lỗi ngoài phạm vi mock.
5. **Backward compatibility check:** trước khi phát hành, so schema và hành vi có ảnh hưởng đến các phiên bản client đang vận hành.

Mock chỉ mô phỏng kỳ vọng của client. Một bài kiểm thử chạy với mock “đẹp” không chứng minh provider thật trả response và xử lý lỗi tương ứng; cần kiểm tra contract với provider thực hoặc môi trường gần production.

## 10. Khi nào abstraction chưa đủ và phải cân nhắc trade-off?

Một lớp API thêm ranh giới rất có ích, đồng thời có **chi phí thực tế**: gọi qua mạng tăng độ trễ, kết nối có thể lỗi, tăng công bảo trì version/documentation/monitoring và có thể tạo điểm nghẽn mới.

| Quyết định | Lợi ích | Chi phí/rủi ro phải xử lý |
| --- | --- | --- |
| Dùng API thay truy cập DB chéo hệ thống | Cô lập schema, kiểm soát quyền và hợp đồng. | Độ trễ HTTP, retry, giám sát, vận hành API. |
| Dùng DTO riêng thay entity nội bộ | Hạn chế rò rỉ model và thay đổi schema ngoài ý muốn. | Cần mapping và duy trì cả hai model. |
| Dùng gateway/base URL ổn định | Giấu việc đổi địa chỉ các service bên trong. | Cấu hình route và policy phải chính xác, tránh điểm nghẽn. |
| Chuyển thao tác lâu sang bất đồng bộ | Giảm thời gian chờ mở kết nối, tăng khả năng điều phối. | Consumer phải xử lý trạng thái, kết quả cuối, retry, idempotency. |
| Cho phép query/filter linh hoạt | Giảm số endpoint và đáp ứng nhiều use case. | Query tùy ý có thể gây tải nặng, cần giới hạn và phân trang. |

Đừng xây API quá tổng quát kiểu `POST /execute` với payload tùy ý chỉ để “che giấu mọi thứ”. Consumer sẽ khó hiểu khả năng thật, khó xử lý lỗi và khó quản lý phân quyền. Trừ khi đó là lựa chọn kiến trúc có chủ đích, nên công bố các **năng lực nghiệp vụ rõ ràng** với hợp đồng ổn định.

Ranh giới cũng không che giấu được bản chất **hệ thống phân tán**. Nếu mạng chậm hoặc provider ngừng hoạt động, consumer phải có timeout, fallback hay phản hồi thích hợp. Một API không thể hứa “luôn sẵn sàng” chỉ bằng cách đặt thêm lớp adapter.

## 11. Checklist thiết kế một ranh giới API ít phụ thuộc

Khi đánh giá một API tích hợp, hãy tự hỏi:

1. Consumer đang cần **kết quả nghiệp vụ** nào? Những field nào thực sự bắt buộc để ra quyết định?
2. Response hoặc tham số nào đang phản ánh **tên bảng, tên class, trạng thái job, hạ tầng nội bộ** mà consumer không nên phụ thuộc?
3. Trường dữ liệu có **ngữ nghĩa, đơn vị, phạm vi, giá trị mặc định, độ mới** được viết rõ chưa?
4. Nếu đổi database, tách service hoặc thay thuật toán, liệu consumer có cần viết lại không? Nếu có, phụ thuộc đang rò ở đâu?
5. Đã công bố **mã lỗi, retry, idempotency, timeout, authentication, rate limit** cho trường hợp liên quan chưa?
6. Có **schema và test hợp đồng** để bắt thay đổi không tương thích trước khi phát hành chưa?
7. Đã có kế hoạch **versioning, deprecation và di trú** khi không thể giữ tương thích chưa?
8. Chi phí độ trễ, tính sẵn sàng, cache và đồng bộ dữ liệu có phù hợp yêu cầu tích hợp không?

Đây là các câu hỏi để ra quyết định thiết kế, không phải yêu cầu mọi API phải mang mọi trường hay mọi cơ chế kỹ thuật. Độ chi tiết của hợp đồng cần tương xứng với rủi ro nghiệp vụ và yêu cầu tích hợp.

## 12. Bài tập tình huống

### Bài tập 1: Phân biệt hợp đồng với triển khai

Một API trả:

```json
{
  "cust_master_pk": 726,
  "crm_tbl_status": "A",
  "last_sync_job": 99112
}
```

Ứng dụng marketing phải tự hiểu `crm_tbl_status = A` là “được phép nhận ưu đãi”. Hãy xác định ít nhất ba điểm phụ thuộc và đề xuất representation theo nhu cầu nghiệp vụ.

### Bài tập 2: Refactor mà không sửa consumer

Provider chuyển tồn kho từ PostgreSQL sang dịch vụ chuyên dụng. Các consumer hiện gọi `GET /v1/inventory/{sku}/availability`. Những kiểm tra nào cần thực hiện trước khi xác nhận việc di chuyển là tương thích?

### Bài tập 3: Đâu là chi tiết bắt buộc phải công bố?

API `POST /v1/payments` nhận yêu cầu thanh toán. Provider quyết định chuyển từ xử lý đồng bộ sang hàng đợi và trả `202 Accepted` thay vì `200 OK`. Có thể gọi đây là thay đổi nội bộ không ảnh hưởng consumer không? Vì sao?

### Bài tập 4: Chọn mức độ abstraction

Trong một hệ thống đơn khối, hai module cùng nhóm phát triển đang dùng chung function để tính thuế. Có nên bắt buộc chuyển mọi lời gọi thành HTTP API chỉ để giảm coupling? Nêu các yếu tố cần cân nhắc.

<details>
<summary>Gợi ý đáp án</summary>

1. Consumer phụ thuộc vào tên cột `cust_master_pk`, mã trạng thái nội bộ `A` và job đồng bộ. Có thể đề xuất response như `{"customerId":"C-726","eligibleForPromotion":true,"asOf":"2026-11-27T08:00:00Z"}`, sau khi đã định nghĩa rõ điều kiện đủ nhận ưu đãi, quyền truy cập và thời điểm dữ liệu.
2. Kiểm tra method/path, schema và kiểu dữ liệu, quy tắc tính tồn, đơn vị, các trường hợp không tìm thấy SKU, quyền truy cập, lỗi/timeout, độ mới dữ liệu, tải thực tế và consumer-driven contract tests.
3. Không. Consumer đang phải đổi cách chờ kết quả, xử lý trạng thái, retry và idempotency; đó là thay đổi hành vi công khai và có thể là breaking change. Cần thiết kế version/transition hoặc giữ cơ chế cũ cho consumer hiện hữu.
4. Không nhất thiết. Ranh giới module qua interface/hàm nội bộ và model được encapsulate có thể đã đủ. Cân nhắc độc lập triển khai, đội ngũ sở hữu, bảo mật, tần suất thay đổi, chi phí mạng và yêu cầu mở rộng trước khi chọn HTTP.

</details>

## 13. Kết nối với các mục tiêu thiết kế API khác

Giảm coupling không thể được đánh giá chỉ qua việc “đổi truy vấn SQL thành URL”. Cần xem ranh giới hợp đồng có làm tốt bốn điều:

- **Đúng nghiệp vụ:** provider công bố năng lực và ý nghĩa dữ liệu rõ ràng.
- **An toàn:** kiểm soát truy cập, không rò bí mật hoặc schema dữ liệu nhạy cảm, xác thực và phân quyền phù hợp.
- **Đáng tin cậy và hiệu quả:** timeout, retry, dữ liệu trễ, tải và chiến lược cache được lựa chọn có chủ đích.
- **Tiến hóa được:** thay đổi triển khai, cải tiến công nghệ, xử lý version và giữ tương thích với consumer.

Đây là nền tảng để thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, thay vì chỉ là một cách truy cập dữ liệu từ xa.

### Tài liệu tham khảo

- [David Parnas, *On the Criteria To Be Used in Decomposing Systems into Modules* (1972)](https://dl.acm.org/doi/10.1145/361598.361623): nguyên tắc phân rã module và che giấu quyết định thiết kế có thể thay đổi.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods, status codes, ngữ nghĩa tài nguyên.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): biểu diễn lỗi có cấu trúc dành cho HTTP API.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): mô tả công khai các đường dẫn, tham số, request và response.
- [Martin Fowler — Consumer-Driven Contracts](https://martinfowler.com/articles/consumerDrivenContracts.html): cách kiểm chứng những kỳ vọng tích hợp giữa consumer và provider.

**Câu hỏi ghi nhớ:** Nếu ngày mai provider thay database, framework hoặc cách chia dịch vụ, consumer có còn sử dụng API đúng theo những gì đã được cam kết không? Nếu không, hãy tìm xem **chi tiết nào của triển khai đã lọt qua ranh giới hợp đồng**.
