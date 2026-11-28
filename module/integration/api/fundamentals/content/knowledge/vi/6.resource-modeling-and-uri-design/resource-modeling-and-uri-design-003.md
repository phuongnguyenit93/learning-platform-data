# Chọn định danh ổn định và tránh để lộ chi tiết lưu trữ

> **Chương:** Mô hình tài nguyên và thiết kế URI  
> **Học phần:** `INTEGRATION_API_FUNDAMENTALS`

## Mục tiêu học tập

API là **hợp đồng giao tiếp giữa các hệ thống**. Khi API trả mã vận đơn như `shp_7K3P9F`, hệ thống khác có thể lưu mã đó trong đơn hàng, báo cáo, lịch sử giao dịch, webhook hoặc các quy trình đối soát. Mã đã công bố trở thành **điểm tham chiếu lâu dài**, dù bảng dữ liệu hay hạ tầng phía cung cấp thay đổi.

Giả sử hãng vận chuyển chuyển từ một cơ sở dữ liệu đơn sang nhiều phân vùng. Nếu ID bên ngoài phụ thuộc trực tiếp vào khóa dòng, tên bảng hoặc máy chủ, hệ thống bán hàng có thể không còn tìm được vận đơn đã lưu. Nếu URI chứa địa chỉ email hoặc mã vùng nội bộ, API còn vô tình làm lộ dữ liệu và buộc consumer phụ thuộc vào chi tiết mà provider muốn tự do thay đổi.

Sau bài này, bạn có thể:

1. Phân biệt **danh tính tài nguyên**, **ID công khai**, **khóa DB nội bộ**, **mã nghiệp vụ**, **mã đối tác** và **URI**.
2. Chọn định danh ổn định theo phạm vi duy nhất, quyền sở hữu và vòng đời của tài nguyên.
3. Cân nhắc opaque ID, UUID, mã số, slug, business key và khóa ghép theo nhu cầu tích hợp.
4. Thiết kế URI không để lộ chi tiết lưu trữ hoặc thông tin cá nhân không cần thiết.
5. Xử lý tham chiếu khi đổi tên, di chuyển dữ liệu, chuyển tenant, hợp nhất, xóa hoặc đổi phiên bản API.
6. Viết tiêu chí chấp nhận kiểm tra tính bền vững của ID, phân quyền và khả năng tương thích.

## 1. Danh tính tài nguyên khác vị trí lưu tài nguyên

Một vận đơn có thể có những thông tin sau:

| Khái niệm | Ví dụ | Ai sử dụng? |
| --- | --- | --- |
| **Danh tính nghiệp vụ** | Lần giao đầu tiên của đơn `order-8245` | Các quy tắc nghiệp vụ |
| **Public resource ID** | `shp_7K3P9F` | Consumer gọi API và nhận event |
| **DB primary key** | `shipment_row_id = 84513` | DB và logic nội bộ |
| **Vị trí lưu trữ** | Bảng `shipments`, shard 3 | Hạ tầng provider |
| **URI** | `/v1/shipments/shp_7K3P9F` | Client truy cập tài nguyên |
| **Representation** | JSON chứa `status`, `trackingCode` | Người đọc response |

Một tài nguyên vẫn là **cùng vận đơn** khi trạng thái từ `CREATED` chuyển sang `IN_TRANSIT`, tên hiển thị đổi, hoặc bản ghi được chuyển từ DB A sang DB B. Vì vậy, ID được chọn cho hợp đồng nên theo **bản sắc nghiệp vụ bền vững**, thay vì theo địa chỉ vật lý của bản ghi.

Ví dụ:

```text
Trước migration:
DB A: row_id=84513, public_id=shp_7K3P9F

Sau migration:
DB B: row_id=301, public_id=shp_7K3P9F

Client vẫn gọi:
GET /v1/shipments/shp_7K3P9F
```

Khóa `row_id` có thể thay đổi mà không làm hỏng tham chiếu bên ngoài, vì provider duy trì ánh xạ tới `public_id`.

**Không phải mọi hệ thống đều bắt buộc tách public ID khỏi DB key.** Nếu một khóa DB được chủ động công bố và provider cam kết giữ nó ổn định, khóa đó có thể là ID công khai hợp lệ. Vấn đề là **đừng vô tình biến một chi tiết lưu trữ dễ thay đổi thành lời hứa lâu dài**.

### 1.1. ID không đồng nghĩa URI hoặc biểu diễn

ID `shp_7K3P9F` là mã định danh trong phạm vi do hợp đồng quy định. URI `/v1/shipments/shp_7K3P9F` là địa chỉ để truy cập tài nguyên trong một giao diện API cụ thể. JSON trả về là **biểu diễn tại thời điểm đọc**. Một tài nguyên có thể có nhiều representation, ví dụ JSON cho API và PDF cho tài liệu tải xuống.

Có thể đổi cách trình bày JSON mà không đổi ID. Việc nâng `/v1` lên `/v2` có thể tạo URI khác nhưng vẫn chỉ cùng tài nguyên. Nếu URI cũ bị ngừng hỗ trợ, cần chính sách tương thích riêng; **ổn định ID không tự bảo đảm mọi URI có chứa ID sống mãi**.

## 2. Phân biệt các loại mã khi thiết kế API

| Loại mã | Chức năng | Ví dụ | Có nên coi là ID tài nguyên? |
| --- | --- | --- | --- |
| **Public ID** | Định danh tài nguyên do API công bố | `shp_7K3P9F` | Có, nếu đã chốt phạm vi và vòng đời. |
| **DB primary key** | Khóa dòng hoặc liên kết nội bộ | `84513` | Chỉ khi chủ động đưa vào hợp đồng và bảo đảm ổn định. |
| **Business key** | Mã theo quy tắc nghiệp vụ | `ORD-2026-00418` | Có thể, nếu duy nhất, ổn định và phù hợp bảo mật. |
| **Slug** | Tên dễ đọc cho URL nội dung | `thiet-ke-api` | Thường nên là bí danh nếu tên có thể đổi. |
| **External ID** | Mã do đối tác cấp | `carrier-A:10001` | Không tự động là ID trong hệ thống của mình. |
| **Client reference** | Mã bên gọi dùng liên kết yêu cầu với nghiệp vụ | `order-8245-attempt-1` | Có thể làm khóa tra cứu theo hợp đồng, khác public ID do provider cấp. |
| **Idempotency key** | Nhận biết cùng ý định qua nhiều lần gửi | `ship-order-8245-once` | Thường không: khóa có phạm vi và thời hạn xử lý lệnh. |
| **Request/trace ID** | Truy vết lời gọi hoặc hành trình kỹ thuật | `req-9e82` | Không: không mang danh tính tài nguyên. |
| **Version / ETag** | Nhận diện phiên bản trạng thái hoặc representation | `"shipment-repr-v17"` | Không: dùng để kiểm soát thay đổi, không phải ID tài nguyên. |

Ví dụ một lệnh tạo vận đơn có thể mang đồng thời:

- `Idempotency-Key: ship-order-8245-once` để tránh tạo trùng khi retry.
- `X-Request-Id: req-9e82` để điều tra lần gọi HTTP hiện tại.
- `clientReference: order-8245-attempt-1` để đối soát với đơn hàng.
- `shipmentId: shp_7K3P9F` do provider trả để truy cập vận đơn sau khi được tạo.

**Bốn giá trị này không nên bị đồng nhất.** Mỗi loại có vòng đời, phạm vi và chủ sở hữu riêng.

### 2.1. Phiếu định nghĩa một ID

Với mỗi trường định danh công bố, hợp đồng cần trả lời:

1. Ai sinh ID: provider, consumer hay bên thứ ba?
2. ID đại diện cho **đơn hàng**, **lần giao**, **yêu cầu xử lý**, **sự kiện** hay **giao dịch HTTP**?
3. ID duy nhất toàn cầu, trong tenant, trong đối tác, trong loại tài nguyên hay trong tài nguyên cha?
4. Có thể thay đổi sau khi được công bố không?
5. Khi tài nguyên bị xóa hoặc hợp nhất, ID cũ được xử lý ra sao?
6. Consumer có được phân tích cấu trúc ID không, hay phải coi nó như một chuỗi opaque?
7. Biết ID có đủ quyền truy cập hay còn cần xác thực và phân quyền?

Nếu một trường ID chưa có câu trả lời rõ ràng, nguy cơ hai hệ thống hiểu khác nhau thường lớn hơn bất kỳ lợi ích nào của cách đặt tên đẹp.

## 3. Những thuộc tính của một định danh ổn định

### 3.1. Duy nhất trong phạm vi đã cam kết

Nếu `shipmentId` được công bố là toàn hệ thống, hai vận đơn khác nhau không được dùng cùng giá trị. Nếu chỉ duy nhất trong tenant, thì việc tra cứu phải nhận diện đúng tenant.

Ví dụ phạm vi tenant:

```text
GET /v1/tenants/tnt_A/shipments/shp_102
GET /v1/tenants/tnt_B/shipments/shp_102
```

Hai URI có thể chỉ hai tài nguyên khác nhau **nếu hợp đồng chủ động cho phép `shp_102` trùng giữa các tenant**. Nếu không có phạm vi rõ, một webhook chỉ chứa `shipmentId` có thể cập nhật nhầm bản ghi của tenant khác.

### 3.2. Không đổi khi những thuộc tính bình thường thay đổi

ID nên giữ nguyên khi sửa tên, mô tả, địa chỉ, trạng thái, nhãn hiển thị, quyền sở hữu nội bộ hoặc nơi lưu trữ, **nếu đối tượng nghiệp vụ vẫn là cùng một tài nguyên**. Một ngoại lệ như cấp ID mới sau hợp nhất hoặc chia tách thực thể phải là quyết định nghiệp vụ được công bố, không phải hệ quả tình cờ của migration.

### 3.3. Không tái sử dụng bừa bãi

Một hệ thống khác có thể giữ `shp_7K3P9F` trong lịch sử nhiều năm. Nếu vận đơn A bị xóa rồi mã đó được cấp lại cho B, tham chiếu cũ có thể mở ra thông tin của B. Chính sách thường hợp lý là **không tái cấp public ID cho tài nguyên khác trong phạm vi và vòng đời đã cam kết**.

Việc tuân thủ chính sách xóa dữ liệu riêng tư vẫn bắt buộc: có thể giữ dấu vết tối thiểu không nhạy cảm về ID đã cấp hoặc sử dụng bộ sinh ID với đặc tính phù hợp, thay vì giữ toàn bộ hồ sơ cá nhân vô thời hạn.

### 3.4. Không gắn chặt vào bảng, shard hoặc vùng dữ liệu

Các mã `db3`, `shard-07`, `server-a` và tên bảng là thông tin hạ tầng, trừ trường hợp chúng thực sự là một phần có chủ đích của mô hình tài nguyên. Nếu gắn chúng vào URI, chuyển máy hoặc tái phân vùng có thể gây ảnh hưởng cho consumer. Tốt hơn là để provider duy trì ánh xạ/định tuyến bên trong.

### 3.5. Dễ truyền tải và lưu giữ qua nhiều hệ thống

ID được gửi trong URI, JSON, event, báo cáo và công cụ hỗ trợ. Cần có quy tắc về kiểu dữ liệu, độ dài, bộ ký tự, phân biệt hoa–thường, canonical form và việc mã hóa khi dùng trong path. Không nên yêu cầu client tự cắt ID hoặc diễn giải số thứ tự trong chuỗi để tìm dữ liệu khác.

## 4. So sánh các chiến lược sinh ID

**Opaque ID** là ID mà consumer được yêu cầu coi như một giá trị định danh, không dựa vào ý nghĩa của các thành phần bên trong. Opaque ID **không mặc nhiên bí mật hoặc khó đoán**.

| Chiến lược | Ví dụ | Điểm thuận lợi | Điểm cần cân nhắc |
| --- | --- | --- | --- |
| **Số tự tăng** | `84513` | Ngắn, tiện theo dõi và lập chỉ mục ở một nơi cấp số. | Dễ suy đoán trình tự hoặc quy mô; phải quản trị phạm vi khi mở rộng hệ thống. |
| **Opaque ID với tiền tố loại** | `shp_7K3P9F` | Dễ phân biệt loại tài nguyên, ít gắn với dữ liệu nội bộ. | Cần sinh duy nhất, định dạng rõ, không để consumer suy ra thông tin không cam kết. |
| **UUIDv4** | `7fd28f89-6fb7-4b20-a21d-bcbdadcbfd1c` | Có khả năng trùng rất thấp khi sinh đúng; khó đoán với nguồn ngẫu nhiên phù hợp. | Dài, khó đọc; vẫn phải phân quyền. |
| **UUIDv7** | UUID có thành phần thời gian | Có thể hỗ trợ một số kiểu sắp xếp/chèn theo thời gian. | Có thể tiết lộ metadata thời gian; không là bằng chứng về thứ tự nghiệp vụ toàn cục. |
| **ULID** | Chuỗi 26 ký tự theo quy ước ULID | Gọn dưới dạng chuỗi và mang đặc tính sắp xếp thời gian. | Cần thống nhất cách sinh/so sánh; thành phần thời gian có thể lộ. |
| **Mã nghiệp vụ** | `ORD-2026-00418` | Thuận tiện cho con người và đối soát. | Có thể đổi quy tắc, trùng giữa chi nhánh, lộ thông tin thương mại. |
| **Slug** | `api-fundamentals` | Dễ đọc và phù hợp URL nội dung. | Dễ đổi tên, trùng và phụ thuộc ngôn ngữ. |
| **Khóa ghép** | `/orders/{orderId}/items/{itemId}` | Thể hiện phạm vi tài nguyên con. | Phụ thuộc quan hệ cha và có thể phức tạp khi chuyển quyền hoặc tách tài nguyên. |

Ví dụ UUIDv4 có 122 bit ngẫu nhiên khi được sinh đúng chuẩn. Nó giúp giảm khả năng đoán mò nhưng **không thay thế kiểm tra quyền truy cập theo tài nguyên**. Các loại ID chứa thời gian có thể hữu ích cho hiệu năng, song cần xem mức độ tiết lộ thời điểm tạo.

### 4.1. Vì sao email và số điện thoại thường không nên là ID công khai?

```text
GET /v1/users/nguyen.van.a@example.test
GET /v1/users/+84901234567
```

Email, điện thoại có thể đổi, được tái sử dụng hoặc là thông tin cá nhân. URL còn xuất hiện trong log, lịch sử duyệt, công cụ giám sát và đường dẫn chia sẻ. Một lựa chọn ổn định hơn:

```text
GET /v1/users/usr_9M6H2Q
```

Hệ thống vẫn có thể hỗ trợ **tìm kiếm theo email qua một API được phân quyền**, nhưng email không nhất thiết phải trở thành danh tính bất biến.

### 4.2. Business key vẫn có thể dùng nếu điều kiện phù hợp

Một mã chứng từ được quản lý chặt, duy nhất, không bao giờ đổi theo quy định và không gây lộ dữ liệu có thể là public ID hợp lý. Cần kiểm tra điều kiện đó thay vì mặc định mọi business key đều tốt hoặc mọi mã ngữ nghĩa đều xấu.

Nếu chưa chắc, tách ID và mã nghiệp vụ:

```json
{
  "shipmentId": "shp_7K3P9F",
  "carrierTrackingCode": "TRK-2026-001582",
  "status": "IN_TRANSIT"
}
```

`shipmentId` là định danh tài nguyên trong API đang thiết kế; `carrierTrackingCode` thuộc hệ mã và chính sách của hãng vận chuyển.

## 5. URI mô tả tài nguyên, không công bố cấu trúc lưu trữ

URI nên phản ánh **những tài nguyên mà provider muốn công bố**, ví dụ `/shipments`, `/courses`, `/certificates`, chứ không phản ánh bảng SQL, ổ đĩa hoặc máy chủ hiện tại.

| Nhu cầu | URI minh họa | Thiết kế phụ thuộc nội bộ cần tránh |
| --- | --- | --- |
| Tra một vận đơn | `GET /v1/shipments/shp_7K3P9F` | `GET /db3/shipment_records/84513` |
| Liệt kê vận đơn của đơn hàng | `GET /v1/orders/ord_9J4A/shipments` | `GET /tables/order_shipments?fk=84513` |
| Tra một khóa học | `GET /v1/courses/crs_4Z8B1N` | `GET /catalog_table/course_row/37` |
| Đọc chứng chỉ đã cấp | `GET /v1/certificates/cert_7X3B` | `GET /files/certificates/2026/27.pdf` |
| Theo dõi tác vụ cấp chứng chỉ | `GET /v1/certificate-requests/cerq_5R1T` | `GET /worker-node-2/job-table/91` |

Các danh từ `shipments` và `certificates` là một phần **mô hình tài nguyên công khai có chủ đích**. Điều cần che giấu là **chi tiết triển khai tình cờ**, không phải chính ngữ nghĩa của tài nguyên.

### 5.1. URI trực tiếp và URI lồng nhau

```text
GET /v1/orders/ord_9J4A/shipments
GET /v1/shipments/shp_7K3P9F
```

Đường dẫn đầu có thể liệt kê các vận đơn liên quan tới đơn hàng. Đường dẫn sau truy cập một vận đơn theo ID riêng. Nếu vận đơn được hệ thống khác tham chiếu độc lập, URI trực tiếp thường giảm phụ thuộc vào quan hệ với đơn hàng.

Lồng theo tài nguyên cha có thể phù hợp khi tài nguyên con chỉ có nghĩa trong cha, ví dụ `/orders/{orderId}/items/{lineId}`. Nhưng cần xem quan hệ cha có thay đổi không. Nếu chuyển tenant, chuyển đơn hoặc tách tài nguyên sẽ làm đổi URI, phải có chính sách canonical và tham chiếu cũ.

### 5.2. Đừng dùng vị trí tệp như danh tính tài nguyên

Một chứng chỉ có thể lưu ở object storage A hôm nay và B ngày mai. API có thể công bố:

```text
GET /v1/certificates/cert_7X3B
GET /v1/certificates/cert_7X3B/document
```

Một URL tải PDF được ký có thể có thời hạn và thay đổi sau mỗi lần tải. Nó là **đường truy cập tài liệu tạm thời**, không phải ID chứng chỉ dài hạn. Lưu ID chứng chỉ vào bản ghi nghiệp vụ rồi xin URL tải mới khi cần.

### 5.3. URI version khác version của tài nguyên

`/v1/shipments/shp_7K3P9F` và `/v2/shipments/shp_7K3P9F` có thể đại diện cùng vận đơn dưới hai hợp đồng API. Không suy ra `shp_7K3P9F` phải đổi theo `v1/v2`. Ngược lại, việc giữ ID cũng không có nghĩa endpoint `v1` được duy trì vô thời hạn; vòng đời phiên bản cần được công bố rõ.

## 6. Quy tắc định dạng ID trong URI và JSON

Khi định nghĩa `shipmentId` là chuỗi, hãy quyết định:

- Bộ ký tự và độ dài được hỗ trợ; có thể có dấu gạch ngang, gạch dưới hoặc Unicode không?
- `shp_a1` và `shp_A1` có là cùng một ID không? Hợp đồng có canonical form nào?
- Có được bỏ số 0 đầu, chuyển sang số hoặc tự chuẩn hóa chuỗi không?
- Khi dùng trong path, những ký tự nào phải percent-encode?
- Nếu ID mới có format/độ dài khác, client cũ có còn nhận được không?

Client nên **lưu ID đúng như provider cấp**, coi là chuỗi và chỉ diễn giải cấu trúc được công bố chính thức. Không tự ý tăng ID để tìm đối tượng tiếp theo hay suy ra shard từ tiền tố.

Ví dụ JavaScript mã hóa **một path segment**:

```js
const shipmentId = "shp_7K3P9F";
const url = "/v1/shipments/" + encodeURIComponent(shipmentId);
```

Mã hóa URL không thay thế xác thực, phân quyền hoặc quy tắc canonical ở server. Nếu ID chứa ký tự dành riêng, client/server cần xử lý percent-encoding nhất quán, tránh giải mã lặp và nhập nhằng đường dẫn.

### 6.1. ID có tiền tố loại khác ID chứa vị trí máy chủ

Tiền tố `shp_` hữu ích để nhìn ra loại tài nguyên. Nhưng một ID như `shard3-eu-server2-84513` có thể buộc provider giữ topology cũ trong hợp đồng. Nếu thật sự cần định tuyến nội bộ, cân nhắc duy trì bộ phân giải/bản đồ bên server, đồng thời công bố một ID độc lập hơn.

## 7. Ví dụ dữ liệu: tách public ID khỏi khóa lưu trữ

Giả sử provider duy trì hai giá trị:

- `row_id` dùng làm khóa và quan hệ nội bộ trong cơ sở dữ liệu hiện tại.
- `public_id` được gửi trong API, webhook và tài liệu hỗ trợ.

Lược đồ minh họa:

```sql
-- Ví dụ khái niệm; kiểu/cú pháp có thể đổi tùy hệ quản trị.
CREATE TABLE shipments (
    row_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    public_id VARCHAR(64) NOT NULL UNIQUE,
    order_public_id VARCHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL,
    created_at TIMESTAMP NOT NULL
);
```

Khi nhận `GET /v1/shipments/shp_7K3P9F`, provider xác thực người gọi, lấy ngữ cảnh tenant tin cậy, tra tài nguyên theo `public_id` trong phạm vi thích hợp rồi phân quyền. Cuối cùng nó trả representation chứa `shipmentId` là public ID, không phải `row_id`.

**Ví dụ SQL đã lược bỏ tenant để dễ nhìn.** Nếu ID chỉ duy nhất trong tenant, cần chọn ràng buộc như `UNIQUE(tenant_id, public_id)` và đảm bảo mọi truy vấn đều dùng ngữ cảnh tenant đúng. Nếu public ID toàn cục, vẫn phải kiểm tra quyền của tenant khi đọc.

### 7.1. Chuyển DB mà không đổi public ID

Trước migration:

| `row_id` DB cũ | `public_id` | `status` |
| --- | --- | --- |
| `84513` | `shp_7K3P9F` | `IN_TRANSIT` |
| `84514` | `shp_9Q2M4B` | `PENDING` |

Sau migration:

| `row_id` DB mới | `public_id` | `status` |
| --- | --- | --- |
| `301` | `shp_7K3P9F` | `IN_TRANSIT` |
| `302` | `shp_9Q2M4B` | `PENDING` |

URI cũ vẫn phải chỉ đúng vận đơn theo hợp đồng. Việc này đòi quá trình migration bảo toàn ánh xạ, kiểm tra các khóa duy nhất, quyền, trạng thái và các tham chiếu ngoài hệ thống. **Chỉ sao chép dữ liệu mà không kiểm thử lookup theo ID đã công bố là chưa đủ**.

### 7.2. Đổi cách sinh ID cho tài nguyên mới

Nếu phiên bản đầu sinh `shp_...` và sau này muốn sinh UUIDv7 cho vận đơn mới, provider không nên âm thầm tái định danh vận đơn cũ. Khả năng consumer cũ chấp nhận định dạng mới còn phụ thuộc hợp đồng: nếu đã hứa ID luôn dài 10 ký tự hoặc khớp một regex nhất định, thay đổi định dạng có thể phá tương thích.

Nên công bố ID là **opaque string** với các ràng buộc thực sự cần thiết, chuẩn bị kiểm thử consumer và có kế hoạch nâng version khi cần.

## 8. Hành trình request–response: tạo tài nguyên và trả ID

Giả định hãng vận chuyển xử lý tạo vận đơn **đồng bộ** và cấp một public ID:

```http
POST /v1/shipments HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: shipment-order-8245-attempt-1

{
  "clientReference": "order-8245-attempt-1",
  "orderId": "ord_9J4A",
  "package": {
    "weightGrams": 850
  }
}
```

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/shipments/shp_7K3P9F

{
  "shipmentId": "shp_7K3P9F",
  "clientReference": "order-8245-attempt-1",
  "orderId": "ord_9J4A",
  "status": "CREATED"
}
```

Ba loại thông tin cần tách:

- **`shipmentId`**: ID công khai cho vận đơn đã được tạo.
- **`clientReference`**: mã liên kết với ý định của consumer; phạm vi duy nhất do hai bên thỏa thuận.
- **`Idempotency-Key`**: khóa chống tạo trùng qua retry, với thời hạn và cách xử lý payload khác nhau đã được provider công bố.

`Location` cho biết URI tài nguyên được tạo. Nếu công việc chỉ mới được tiếp nhận để làm sau, provider có thể dùng `202 Accepted` cùng một ID yêu cầu để theo dõi; không nên báo `201 Created` nếu ý nghĩa nghiệp vụ của “tạo thành công” chưa đạt theo hợp đồng.

Truy vấn sau đó:

```http
GET /v1/shipments/shp_7K3P9F HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

JSON có thể cập nhật trạng thái mà **không đổi ID**:

```json
{
  "shipmentId": "shp_7K3P9F",
  "orderId": "ord_9J4A",
  "status": "IN_TRANSIT"
}
```

Một webhook `ShipmentStatusChanged` nên tham chiếu cùng `shipmentId` để consumer ghép sự kiện vào đúng vận đơn. `eventId` dùng nhận biết thông điệp trùng, `sourceVersion` dùng kiểm tra thứ tự khi nguồn hỗ trợ; hai mã đó cũng không thay thế ID tài nguyên.

### 8.1. Sơ đồ các lớp định danh

```mermaid
sequenceDiagram
    autonumber
    participant C as Order Service
    participant A as Shipping API
    participant D as DB nội bộ
    C->>A: POST /v1/shipments + Idempotency-Key K
    A->>A: Kiểm tra quyền và ý định K
    A->>D: Lưu row_id nội bộ và public_id=shp_7K3P9F
    D-->>A: Ghi thành công
    A-->>C: 201 Created + Location + shipmentId
    C->>C: Lưu shipmentId cho lần giao
    C->>A: GET /v1/shipments/shp_7K3P9F
    A->>D: Tra cứu public ID với phạm vi quyền
    D-->>A: Dữ liệu hiện tại
    A-->>C: 200 OK với cùng shipmentId
    Note over A,D: DB và row_id có thể đổi về sau
    Note over C,A: Public ID ổn định theo hợp đồng
```

ID tài nguyên giúp **tra đúng tài nguyên**; idempotency key giúp **không thực hiện lệnh trùng ý định**; request/trace ID giúp **điều tra một lần gọi**. Mỗi loại phải có phạm vi rõ.

## 9. Tránh tiết lộ chi tiết lưu trữ và dữ liệu nhạy cảm

| Chi tiết đưa vào URI hoặc ID | Rủi ro |
| --- | --- |
| Tên bảng, cột, mã shard, server | Client phụ thuộc kiến trúc nội bộ; migration khó hơn. |
| Khóa tuần tự dễ đoán | Có thể hỗ trợ hành vi liệt kê; có thể hé lộ tốc độ tăng số bản ghi. |
| Email, số điện thoại, thông tin cá nhân | Có thể xuất hiện ở log, lịch sử, link chia sẻ và công cụ giám sát. |
| Tên khách hàng hoặc hợp đồng | Có thể lộ quan hệ thương mại và trở nên sai khi đổi tên. |
| Timestamp hoặc khu vực mã hóa trong ID | Có thể bộc lộ thời điểm hoặc vị trí tạo tài nguyên. |
| Đường dẫn storage thực tế | Client phụ thuộc cấu trúc lưu trữ và URL có thể hết hạn. |
| Quy luật cộng một để tìm ID kế tiếp | Consumer dựng URL ngoài hợp đồng, gây rủi ro liệt kê và phụ thuộc. |

### 9.1. ID khó đoán không thay thế phân quyền

Một UUID khó đoán vẫn có thể bị lộ qua log, email hoặc link. Nếu chỉ cần biết ID là đọc được vận đơn của người khác, API có lỗi phân quyền cấp đối tượng (*broken object-level authorization*).

Với mỗi request nhạy cảm:

1. Xác thực danh tính hoặc quyền ủy quyền.
2. Xác định tenant/phạm vi từ nguồn đáng tin, không chỉ từ chuỗi trong URL.
3. Kiểm tra **quyền với chính tài nguyên đang được yêu cầu**.
4. Giới hạn trường dữ liệu được trả theo quyền.
5. Trả lỗi nhất quán, tránh tiết lộ tài nguyên thuộc tenant khác khi không cần thiết.

Biết `shipmentId` **không phải credential**. Nếu một sản phẩm cần liên kết “ai có URL cũng có quyền”, đó là thiết kế capability token/link riêng với yêu cầu về độ khó đoán, hạn dùng, thu hồi và giám sát; không nên đánh đồng với ID tài nguyên thông thường.

### 9.2. Chọn 403 hay 404?

Một API có thể trả `403 Forbidden` khi người gọi đã xác thực nhưng không có quyền, hoặc `404 Not Found` để tránh tiết lộ sự tồn tại của tài nguyên ngoài phạm vi. Lựa chọn phụ thuộc chính sách bảo mật và hợp đồng. Điều quan trọng là không để những khác biệt về lỗi hoặc thời gian phản hồi tạo ra kênh dò thông tin ngoài ý muốn.

## 10. ID trong hệ thống đa tenant và nhiều đối tác

Một lần giao có thể liên quan nhiều mã:

| Hệ thống cấp | Loại mã | Ví dụ |
| --- | --- | --- |
| Nền tảng bán hàng | `orderId` | `ord_9J4A` |
| Dịch vụ điều phối | `shipmentAttemptId` | `sat_1X7C` |
| API hãng vận chuyển | `shipmentId` | `shp_7K3P9F` |
| Hãng giao chặng cuối | `trackingCode` | `TRK-2026-001582` |
| Công cụ truy vết | `requestId` | `req-9e82` |

Không nên ép các mã này bằng nhau cho tiện. Mỗi bên sở hữu **không gian định danh** riêng.

### 10.1. Mã đối tác có thể trùng

Hai hãng cùng cấp mã `10001`:

```text
(provider="carrier-A", externalId="10001")
(provider="carrier-B", externalId="10001")
```

Đây là hai khóa ánh xạ khác nhau. Nếu một hãng có nhiều tài khoản con hoặc tenant, có thể cần thêm cả ngữ cảnh tài khoản. Một event chỉ chứa `externalId: "10001"` nhưng thiếu nguồn có thể khiến hệ thống cập nhật nhầm.

### 10.2. Chọn toàn cục hay theo tenant?

| Phương án | Lợi ích | Điểm cần lưu ý |
| --- | --- | --- |
| **ID duy nhất toàn hệ thống** | Thuận tiện tham chiếu trong webhook, log và nhiều service. | Vẫn phải phân quyền theo tenant và tài nguyên. |
| **ID duy nhất trong từng tenant** | Hỗ trợ mã cục bộ đã tồn tại trong nghiệp vụ. | Mọi lookup và event cần ngữ cảnh tenant đáng tin cậy. |
| **URI chứa tenant + ID toàn cục** | Thể hiện phạm vi quản lý và khả năng điều hướng. | URI có thể đổi khi tài nguyên chuyển tenant; cần quyết định canonical và alias. |

Nếu tài nguyên chuyển tenant, hãy xác định đó vẫn là **cùng tài nguyên đổi chủ**, hay thực sự là tài nguyên mới. Quyết định ảnh hưởng đến ID, quyền truy cập, lịch sử và audit; không nên để kiểu URI tự động quyết định thay cho nghiệp vụ.

## 11. Đổi tên, slug, di chuyển và hợp nhất tài nguyên

### 11.1. Slug có thể là alias

Một khóa học tên “API căn bản” có slug `api-can-ban`. Khi đổi tên thành “Thiết kế API tích hợp”, slug có thể thành `thiet-ke-api-tich-hop`. Nếu API dùng ID độc lập:

```text
GET /v1/courses/crs_4Z8B1N
```

thì đổi tên không làm hỏng tham chiếu của hệ thống khác. Trang nội dung công khai có thể hỗ trợ:

```text
/courses/api-can-ban                 (alias cũ)
/courses/thiet-ke-api-tich-hop      (alias mới)
/v1/courses/crs_4Z8B1N              (URI API theo ID)
```

Khi có alias, cần chỉ rõ **canonical URI**, chính sách đổi slug, tên trùng, vòng đời alias và chuyển hướng. Với HTTP, `301 Moved Permanently` có thể phù hợp cho một URL GET chuyển lâu dài; `308 Permanent Redirect` giữ nguyên method/body. Không tự áp dụng redirect cho các thao tác ghi nếu chưa xem xét client, an toàn retry và hợp đồng.

### 11.2. Đổi phiên bản URI nhưng giữ ID

Provider có thể chuyển `/v1/parcels/{id}` thành `/v2/shipments/{id}`. Nếu cùng tài nguyên, không nhất thiết phải cấp ID mới. Tuy nhiên, API `v1` có vòng đời hỗ trợ riêng: có thể duy trì endpoint cũ trong giai đoạn chuyển tiếp, công bố ánh xạ hoặc cơ chế redirect thích hợp, rồi ngừng hỗ trợ theo chính sách được thông báo.

**ID ổn định và URI ổn định là hai cam kết khác nhau.** Cần ghi rõ mỗi cam kết, không hứa ngầm tất cả phiên bản endpoint tồn tại mãi mãi.

### 11.3. Hợp nhất hai hồ sơ

Nếu hai tài nguyên bị phát hiện trùng rồi hợp nhất, nghiệp vụ cần quyết định:

- ID nào tiếp tục là định danh chính?
- ID cũ trở thành alias, dấu vết đã hợp nhất hay ngừng truy cập?
- Những consumer lưu ID cũ có đường tìm kết quả mới không?
- Có được công bố quan hệ hợp nhất hay bị hạn chế bởi quyền riêng tư?
- Các sự kiện và báo cáo lịch sử tham chiếu ID cũ sẽ được giải thích thế nào?

Không âm thầm thay ID nếu các hệ thống khác đang lưu tham chiếu. Nếu dùng alias, tránh vòng lặp, ánh xạ sai và vượt quyền khi truy cập sau hợp nhất.

## 12. Xóa tài nguyên và chính sách vòng đời ID

| Tình huống | Response/ứng xử có thể xem xét | Lưu ý |
| --- | --- | --- |
| Không có tài nguyên trong phạm vi được phép | `404 Not Found` | Có thể dùng để ẩn sự tồn tại của tài nguyên ngoài quyền. |
| Tài nguyên đã bị xóa vĩnh viễn và provider muốn công bố điều đó | `410 Gone` | Chỉ khi biết và chủ động công bố trạng thái đã xóa. |
| Tài nguyên không còn hoạt động nhưng giữ lịch sử | Representation chứa `CANCELLED` hoặc `ARCHIVED` | Không nhầm hủy nghiệp vụ với xóa bản ghi. |
| Tài nguyên đổi URI | Alias, endpoint tương thích hoặc redirect | Cần xem method, cache và vòng đời chuyển tiếp. |
| Cần xóa dữ liệu vì chính sách riêng tư | Xóa dữ liệu đúng nghĩa vụ và tránh tái cấp ID theo cơ chế phù hợp | Không giữ PII vô hạn chỉ để giữ alias. |

Không bắt buộc trả `410` trong mọi trường hợp. `404` có thể hợp lý vì bảo mật hoặc giới hạn lưu dấu vết. Nhưng **không nên cấp lại ID của vận đơn A cho vận đơn B** trong phạm vi đã cam kết; tham chiếu lịch sử tới A có thể truy nhầm dữ liệu B.

## 13. Đổi hạ tầng mà vẫn giữ hiệu năng và hợp đồng

Tách public ID khỏi DB key mang lại tính linh hoạt, nhưng cần quản trị index, uniqueness, lookup và migration.

```mermaid
flowchart TD
    A[Client gọi URI bằng public ID] --> B[API]
    B --> C[Xác thực và xác định ngữ cảnh tenant]
    C --> D[Tra public ID trong phạm vi phù hợp]
    D --> E{Có tài nguyên và quyền?}
    E -- Không --> F[Phản hồi 403/404 theo chính sách]
    E -- Có --> G[Đọc trạng thái nội bộ]
    G --> H[Trả representation với public ID ổn định]
```

Trong triển khai thật, lookup và kiểm tra quyền có thể được gộp trong một truy vấn theo tenant để tránh đọc nhầm và tiết kiệm chi phí. Không tra ID toàn hệ thống rồi trả thông tin nhạy cảm trước khi kiểm tra quyền.

### 13.1. Hiệu năng index

ID số ngắn, UUID ngẫu nhiên và ID có thứ tự thời gian có đặc tính lưu trữ/index khác nhau tùy DB. Không nên chọn chỉ bằng nhận định “UUID luôn chậm” hoặc “ID tuần tự luôn tốt”. Hãy đo trong tải, index, số lượng dòng và mô hình truy cập thực tế. Có thể dùng khóa DB gọn bên trong và public ID riêng bên ngoài.

Cần đặt **ràng buộc duy nhất ở nơi ghi có thẩm quyền** cho ID theo scope đã chốt, xử lý va chạm nếu phát sinh, không chỉ tin rằng thuật toán sinh ID chắc chắn không trùng.

### 13.2. Checklist migration ID

1. Kiểm kê ID đã phát hành qua HTTP, webhook, export và hệ thống đối tác.
2. Bảo toàn hoặc ánh xạ chính xác public ID, tenant, các quan hệ và trạng thái.
3. Kiểm tra không mất bản ghi, không sinh trùng ID sau chuyển.
4. Kiểm thử URI cũ vẫn trả đúng tài nguyên **và đúng quyền truy cập**.
5. Thử đối soát event cũ hoặc ID đã lưu ở consumer từ trước.
6. Theo dõi tăng bất thường của `404`, lỗi lookup, độ trễ và lỗi ánh xạ sau cutover.

Consumer không nên phải biết provider chuyển sang hệ quản trị dữ liệu hoặc vùng lưu trữ nào.

## 14. Tương thích khi định dạng ID hoặc URI thay đổi

| Thay đổi | Rủi ro | Cách quản lý |
| --- | --- | --- |
| `shipmentId` từ số JSON thành chuỗi | Client có kiểu cố định có thể lỗi parse. | Công bố kiểu chuỗi khi có thể; migration/version nếu đã phát hành kiểu số. |
| Thêm prefix hoặc tăng độ dài ID | Client kiểm tra regex cũ sẽ từ chối. | Chốt format tối thiểu cần thiết và kiểm thử consumer trước thay đổi. |
| Đổi quy tắc chữ hoa/thường | Client tự lowercase có thể truy sai. | Công bố canonical form và duy trì hành vi nhất quán. |
| Thay slug thành ID trong URI | Bookmark và tích hợp cũ bị hỏng. | Alias hoặc redirect/endpoint tương thích trong thời hạn được chốt. |
| Đổi ID khi chuyển DB | Các hệ thống bên ngoài mất liên kết. | Bảo toàn public ID hoặc có ánh xạ chuyển tiếp được kiểm chứng. |
| ID toàn cục chuyển thành ID theo tenant | Một giá trị ID không còn tự xác định tài nguyên. | Cập nhật hợp đồng scope, quyền và migration. |
| Tái dùng ID sau khi xóa | Tham chiếu cũ có thể mở tài nguyên mới. | Không tái cấp trong phạm vi và vòng đời cam kết. |
| Đổi mã theo hãng vận chuyển | Consumer nhầm tracking code với resource ID. | Giữ public ID riêng và mapping có nguồn/phạm vi. |

Một thay đổi về **ngữ nghĩa ID** có thể phá tương thích dù URL không đổi. Hãy mô tả ID là opaque string nếu phù hợp, để dành quyền thay đổi thuật toán sinh mà không buộc consumer diễn giải ký tự bên trong.

## 15. Ma trận quyết định khi chọn định danh

| Câu hỏi | Hướng lựa chọn | Cần kiểm chứng |
| --- | --- | --- |
| Các hệ thống khác sẽ lưu tham chiếu lâu dài? | Public ID ổn định, độc lập lưu trữ. | Vòng đời và khả năng tra cứu sau migration. |
| Có business key bất biến, duy nhất, không nhạy cảm? | Có thể dùng làm ID hoặc trường tra cứu phụ. | Quy tắc cấp, sửa, hủy, phân phạm vi. |
| Tên hoặc slug có thể đổi? | ID độc lập, slug làm alias. | Canonical URI và đường dẫn cũ. |
| Dữ liệu có nhiều tenant? | Chốt ID toàn cục hoặc theo tenant. | Scope uniqueness và authorization. |
| Có nhiều đối tác cùng cấp mã? | Public ID riêng và mapping external ID kèm nguồn. | Không trùng nhầm giữa đối tác/tài khoản. |
| Có khả năng tách DB hoặc shard? | Không mã hóa vị trí lưu trữ thành ID. | Lookup/index và migration. |
| ID khó đoán có cần thiết? | Cân nhắc opaque ID với entropy phù hợp. | Vẫn xác thực, phân quyền và rate limit. |
| Có xóa, hợp nhất, chuyển chủ sở hữu? | Quy định alias/tombstone và vòng đời tham chiếu. | Không tái sử dụng ID gây sai lịch sử. |
| Cần tối ưu lưu trữ? | Đo thực tế và dùng khóa nội bộ riêng nếu hợp lý. | Không đánh đổi hợp đồng lâu dài chỉ vì tối ưu cục bộ. |

## 16. Tiêu chí chấp nhận kiểm tra tính ổn định và quyền truy cập

### AC-01 — Đổi tên không đổi danh tính

```gherkin
Given khóa học có courseId crs_4Z8B1N
When người quản trị đổi tên và slug của khóa học
Then GET /v1/courses/crs_4Z8B1N vẫn trỏ đúng tài nguyên cũ
And courseId trong response vẫn là crs_4Z8B1N
And alias/slug cũ được xử lý theo chính sách đã công bố
```

### AC-02 — Chuyển DB vẫn tra bằng ID cũ

```gherkin
Given consumer đã lưu shipmentId shp_7K3P9F
When provider chuyển bản ghi sang DB có row_id nội bộ khác
Then GET /v1/shipments/shp_7K3P9F vẫn trả đúng vận đơn theo hợp đồng
And response không tiết lộ row_id hoặc mã shard mới
And phân quyền đối với tài nguyên vẫn có hiệu lực
```

### AC-03 — Biết ID không đồng nghĩa có quyền đọc

```gherkin
Given tenant A sở hữu vận đơn shp_7K3P9F
And consumer tenant B biết giá trị ID đó
When consumer B gọi GET /v1/shipments/shp_7K3P9F
Then API áp chính sách từ chối hoặc ẩn tài nguyên
And không tiết lộ thông tin vận đơn của tenant A
```

### AC-04 — External ID trùng giữa đối tác

```gherkin
Given carrier A có externalId 10001
And carrier B có externalId 10001
When hệ thống nhận dữ liệu từ từng carrier
Then mỗi mã được ánh xạ theo đúng nguồn và phạm vi tài khoản
And không cập nhật nhầm vận đơn của carrier còn lại
```

### AC-05 — Retry không làm đổi ID tài nguyên đã tạo

```gherkin
Given provider đã tạo vận đơn và cấp shipmentId shp_7K3P9F
And response chứa ID bị mất trên mạng
When consumer gửi lại cùng ý định với Idempotency-Key theo hợp đồng
Then provider không tạo thêm vận đơn cho cùng lần giao
And consumer nhận hoặc tra cứu được shipmentId đã phát hành
```

### AC-06 — Không tái cấp ID sau xóa

```gherkin
Given public ID shp_7K3P9F từng thuộc vận đơn A
And vận đơn A bị xóa theo chính sách lưu giữ
When provider tạo vận đơn B khác
Then provider không tái cấp shp_7K3P9F cho vận đơn B
And truy cập ID cũ theo đúng chính sách vòng đời và phân quyền
```

## 17. Bài thực hành: thiết kế ID cho khóa học và chứng chỉ

**Bối cảnh:** Nền tảng học trực tuyến tích hợp với hệ thống nhân sự và dịch vụ cấp chứng chỉ. Ban đầu dữ liệu khóa học nằm trong bảng có khóa tự tăng. Tên khóa có thể đổi; học viên có thể học lại để được cấp chứng chỉ mới theo quy tắc; dữ liệu dự kiến tách theo tổ chức.

**Nhiệm vụ:**

1. Xác định các tài nguyên cần ID công khai: khóa học, lần hoàn thành, yêu cầu cấp chứng chỉ, chứng chỉ đã cấp.
2. Phân biệt public ID với khóa DB, external HR ID, idempotency key và request ID.
3. Đề xuất URI tra cứu các tài nguyên và giải thích khi nào nên dùng URI lồng.
4. Chọn cơ chế sinh ID, nêu scope duy nhất, canonical form, chính sách không tái cấp và cách kiểm tra quyền.
5. Mô tả hệ quả khi đổi tên khóa học, chuyển DB, chuyển học viên giữa hai tổ chức hoặc thu hồi chứng chỉ.
6. Viết ba bài kiểm thử: đổi tên, đổi DB row ID, truy cập sai tenant.
7. Chỉ ra thông tin cá nhân hoặc vị trí storage cần tránh trong URI.

**Một phương án tham khảo:**

| Tài nguyên / mục đích | ID minh họa | Quy tắc |
| --- | --- | --- |
| Khóa học | `crs_4Z8B1N` | Không đổi khi sửa tên hoặc chuyển DB. |
| Lần hoàn thành | `cmp_1V6D` | Phân biệt lần hoàn thành cũ và lần học lại hợp lệ. |
| Yêu cầu cấp chứng chỉ | `cerq_5R1T` | Theo dõi một lần xử lý bất đồng bộ. |
| Chứng chỉ | `cert_7X3B` | Giữ nguyên khi trạng thái từ `ISSUED` sang `REVOKED`. |
| External HR ID | `HR-COURSE-1001` | Lưu kèm nguồn và phạm vi, không đồng nhất với ID khóa học. |
| Idempotency key | `issue-cmp_1V6D` | Giữ ổn định qua retry cùng ý định. |
| HTTP request ID | `req-a8d2` | Đổi theo lời gọi để hỗ trợ truy vết. |

URI có thể là:

```text
GET /v1/courses/crs_4Z8B1N
GET /v1/completions/cmp_1V6D
GET /v1/certificate-requests/cerq_5R1T
GET /v1/certificates/cert_7X3B
GET /v1/certificates/cert_7X3B/document
```

Các tên trên minh họa một thiết kế có thể kiểm tra. **Câu hỏi phải xác nhận với nghiệp vụ:** một lần hoàn thành được cấp tối đa một chứng chỉ hay có thể cấp lại bản thay thế? Chuyển tổ chức có đổi phạm vi truy cập không? Khi hai khóa được hợp nhất, ID nào là canonical? Những quyết định đó xác định bản sắc tài nguyên và hợp đồng, không phải tên cột DB.

## 18. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Đưa tên bảng hoặc `row_id` lên URI một cách tình cờ | Di chuyển DB làm hỏng API. | Chọn public ID có chủ đích hoặc bảo đảm ánh xạ ổn định. |
| Dùng email/điện thoại làm ID chính | Lộ PII, hỏng liên kết khi đổi thông tin. | Dùng ID ổn định và endpoint tìm kiếm có phân quyền khi cần. |
| Dùng slug đổi được làm khóa bất biến | Link cũ gãy khi đổi tên. | Slug là alias hoặc có redirect rõ ràng. |
| Dùng số tự tăng và quên phân quyền | Có thể dễ liệt kê tài nguyên ngoài quyền. | Kiểm tra quyền theo đối tượng và giới hạn truy cập. |
| Dùng UUID rồi coi đó là bí mật | Vẫn lộ khi chia sẻ ID, bỏ qua authorization. | Phân biệt ID với token xác thực/quyền truy cập. |
| Dùng ID đối tác làm ID duy nhất | Đổi hãng hoặc gặp mã trùng gây sai ánh xạ. | Mapping theo provider và scope, cấp public ID riêng. |
| Dùng request ID làm ID tài nguyên | Retry tạo request ID mới, khó đối soát. | Tách ID nghiệp vụ, idempotency và trace. |
| Client tự phân tích prefix của opaque ID | Format mới làm client hỏng. | Lưu/tra ID theo hợp đồng, không dựa cấu trúc ngầm. |
| Tái dùng ID đã xóa | Tham chiếu lịch sử trỏ nhầm tài nguyên mới. | Chính sách không tái sử dụng trong phạm vi cam kết. |
| Đổi toàn bộ public ID khi migration | Mất liên kết ở hệ thống ngoài. | Duy trì ID và kiểm thử ánh xạ sau chuyển. |
| Lấy URL tải tạm làm danh tính file | URL hết hạn, đổi storage khiến link hỏng. | ID tài nguyên riêng, tạo URL tải theo nhu cầu. |
| Gắn tenant vào path rồi bỏ kiểm tra quyền | Dễ sửa URL để dò tài nguyên tenant khác. | Backend phân quyền theo danh tính và đối tượng. |

## 19. Checklist trước khi công bố URI và ID

- [ ] Đã xác định tài nguyên nghiệp vụ và hệ thống sở hữu danh tính.
- [ ] Phân biệt public ID, DB PK, business key, external ID, request ID, idempotency key và version.
- [ ] Biết ai cấp ID, phạm vi duy nhất và cơ chế chống va chạm.
- [ ] ID không đổi khi sửa thuộc tính hoặc di chuyển dữ liệu, nếu vẫn là cùng tài nguyên.
- [ ] Có chính sách không tái sử dụng ID và xử lý tài nguyên bị xóa/hợp nhất.
- [ ] URI công bố ngữ nghĩa tài nguyên, không vô tình lộ tên bảng, shard, đường dẫn file hoặc topology.
- [ ] Tránh dùng PII hoặc thông tin thương mại nhạy cảm trong path khi không thật sự cần.
- [ ] Hợp đồng nêu kiểu dữ liệu, độ dài/bộ ký tự cần thiết, canonical form, case sensitivity và percent-encoding.
- [ ] Có quy tắc alias/slug, canonical URI và chuyển hướng khi đổi tên.
- [ ] ID toàn cục hay theo tenant đã rõ; mỗi request kiểm tra quyền tài nguyên.
- [ ] External ID được ánh xạ theo nguồn và scope.
- [ ] API tạo tài nguyên trả ID/URI có ngữ nghĩa, kể cả khi công việc bất đồng bộ.
- [ ] Chính sách version/compatibility được chốt trước khi đổi định dạng ID.
- [ ] Tính ổn định sau migration, phân quyền và retry được kiểm thử.
- [ ] Consumer được hướng dẫn coi ID opaque theo hợp đồng và không suy ra cấu trúc nội bộ.

**Ghi nhớ:** định danh công khai nên nói **“đây là tài nguyên nào”**, thay vì **“nó hiện nằm ở đâu trong cơ sở dữ liệu”**. Khi chủ động xác định phạm vi duy nhất, quyền sở hữu, vòng đời, định dạng và URI, chúng ta giữ được khả năng đổi kiến trúc bên trong mà vẫn bảo toàn hợp đồng request–response, dữ liệu, lỗi, phiên bản, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích của tích hợp.
