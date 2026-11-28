# Xác lập tiêu chí thành công và tiêu chí chấp nhận của hợp đồng

Trong module **INTEGRATION_API_FUNDAMENTALS**, API là **hợp đồng giao tiếp giữa các hệ thống**: bên cung cấp (*provider*) cam kết một tập hành vi có thể quan sát, còn bên sử dụng (*consumer*) xây quy trình của mình dựa trên cam kết đó. Hợp đồng không thể được đánh giá chỉ bằng câu “endpoint đã chạy” hoặc “API trả `200`”. Cần biết **tích hợp có mang lại kết quả mong muốn hay không**, và **dựa vào bằng chứng nào để chấp nhận bản hợp đồng API đưa vào sử dụng**.

Bài này thuộc chương **Xác định nhu cầu tích hợp và phạm vi hợp đồng**. Trọng tâm là cách chuyển mục tiêu nghiệp vụ thành **tiêu chí thành công có thể đo** và chuyển yêu cầu giao tiếp thành **tiêu chí chấp nhận có thể kiểm chứng**. Những tiêu chí ấy dẫn đường cho việc lựa chọn cấu trúc request–response, schema, HTTP status, bảo mật, độ tin cậy, hiệu năng, phiên bản và cách nghiệm thu.

## 1. Phân biệt kết quả thành công và điều kiện chấp nhận

**Tiêu chí thành công (success criteria)** trả lời: *Khi tích hợp hoạt động trong thực tế, điều gì chứng minh mục tiêu kinh doanh hoặc vận hành đã đạt?*

**Tiêu chí chấp nhận (acceptance criteria)** trả lời: *Những hành vi, giới hạn và bằng chứng cụ thể nào phải đạt để hai bên chấp thuận hợp đồng API hoặc một phiên bản triển khai của nó?*

Hai loại tiêu chí liên quan nhau nhưng không thay thế nhau:

| Góc nhìn | Tiêu chí thành công | Tiêu chí chấp nhận |
| --- | --- | --- |
| Đối tượng đánh giá | Kết quả của quy trình tích hợp | Hành vi quan sát được và mức chất lượng của giao diện |
| Câu hỏi trung tâm | Tích hợp có giải quyết được nhu cầu không? | API có đáp ứng hợp đồng đã thỏa thuận không? |
| Thời điểm đo | Trong thử nghiệm nghiệp vụ, chạy thử, sau triển khai | Khi kiểm thử hợp đồng, nghiệm thu tích hợp, trước phát hành; tiếp tục giám sát khi vận hành |
| Ví dụ | Tỷ lệ đơn phải đối soát thủ công giảm xuống dưới ngưỡng thống nhất | Gửi lại cùng khóa idempotency và cùng dữ liệu không tạo thêm bản giữ hàng |
| Bên chịu trách nhiệm | Chủ quy trình, product owner, chủ sở hữu tích hợp | API provider và consumer phối hợp; QA/SRE/bảo mật xác minh phần tương ứng |
| Bằng chứng | Chỉ số nghiệp vụ, nhật ký đối soát, báo cáo vận hành | Kết quả test, trace/log, mẫu HTTP, tài liệu hợp đồng đã duyệt |

Một API có thể **đạt mọi kiểm thử kỹ thuật** nhưng vẫn không đem lại giá trị nếu xử lý sai nghiệp vụ hoặc không đủ dữ liệu cho đối soát. Ngược lại, một vài giao dịch thành công trên môi trường thử nghiệm cũng **không chứng minh** API an toàn khi gặp lỗi mạng, tải cao hoặc client cũ.

### Ba lớp tiêu chí cần kết nối

```mermaid
flowchart TD
    G["Mục tiêu nghiệp vụ<br/>Giảm giữ hàng trùng và xử lý thủ công"]
    S["Tiêu chí thành công<br/>Tỷ lệ sự cố / thời gian xử lý / mức bao phủ"]
    A["Tiêu chí chấp nhận hợp đồng<br/>Schema, status, quyền, retry, hiệu năng"]
    E["Bằng chứng<br/>Test, đo tải, log, đối soát, ký xác nhận"]
    G --> S
    S --> A
    A --> E
    E -. "Kiểm tra lại giả định" .-> G
```

Mỗi tiêu chí nên có ít nhất **một cách chứng minh**, đồng thời có quan hệ rõ với yêu cầu hoặc rủi ro mà nó kiểm soát. Nếu không thể nêu bằng chứng đạt/không đạt, tiêu chí thường còn quá mơ hồ.

## 2. Bắt đầu từ nhu cầu và phạm vi tích hợp

Giả sử hệ thống **Bán hàng** cần gọi API của hệ thống **Kho** để giữ hàng khi khách đặt mua. Hiện tại nhân viên thường phải sửa đơn thủ công vì hai hệ thống cập nhật không đồng bộ. Nhóm dự án muốn giảm lỗi này và bảo đảm không giữ hàng lặp khi một cuộc gọi bị timeout.

Trước khi viết tiêu chí nghiệm thu, hai bên cần thống nhất:

- **Đầu vào và đầu ra nghiệp vụ:** bên bán cung cấp mã đơn, kho, SKU, số lượng; bên kho trả ID yêu cầu giữ hàng và trạng thái đủ để bên bán tiếp tục xử lý.
- **Hệ thống sở hữu dữ liệu:** kho quyết định khả năng giữ hàng; bên bán sở hữu mã đơn ngoại vi và giao diện cho khách.
- **Ranh giới hành vi:** API chỉ tạo và tra cứu yêu cầu giữ hàng, hay còn đảm nhận thanh toán, xuất hàng, hủy giữ hàng, hoàn hàng?
- **Vai trò và quyền:** client nào được giữ hàng ở kho nào, quyền được cấp và bị thu hồi thế nào.
- **Giới hạn mạng và vận hành:** thời hạn phản hồi, xử lý khi mất kết nối, tải dự kiến, yêu cầu đối soát và giám sát.
- **Tương thích:** consumer nào đang hoạt động, phiên bản schema nào đang dùng, quy tắc nâng cấp và ngừng hỗ trợ.

Ví dụ bản ghi phạm vi:

| Thành phần | Quyết định phạm vi cho ví dụ |
| --- | --- |
| **Trong phạm vi** | Tạo giữ hàng, đọc trạng thái giữ hàng, xác thực client, lỗi đầu vào, chống trùng, log/trace và giám sát |
| **Ngoài phạm vi của phiên bản này** | Thu tiền, chọn đơn vị giao vận, lập hóa đơn |
| **Phụ thuộc** | Kết nối đến dữ liệu kho và chính sách quyết định tồn có thể giữ |
| **Giả định cần xác minh** | Mã đơn ngoại vi duy nhất trong phạm vi một cửa hàng; một yêu cầu chỉ giữ hàng tại một kho |
| **Chủ sở hữu quyết định** | Product owner bán hàng xác nhận luồng đặt mua; nhóm kho xác nhận ngữ nghĩa giữ hàng; nhóm vận hành xác nhận ngưỡng và cách đo |

**Đưa “ngoài phạm vi” vào biên bản** giúp tránh nghiệm thu thất bại vì các kỳ vọng chưa được thỏa thuận. Tuy nhiên, nếu một phụ thuộc ngoài phạm vi có thể khiến kết quả tích hợp sai, vẫn phải ghi điều kiện và trách nhiệm kiểm tra liên quan.

## 3. Viết tiêu chí thành công có thể đo lường

Một câu như “Đồng bộ ổn định, nhanh và không bị trùng” chưa đủ. Thay vào đó, xác định **thước đo, công thức/cách đếm, ngưỡng, thời gian đánh giá, nguồn dữ liệu và người chịu trách nhiệm**.

### 3.1. Mẫu câu tiêu chí thành công

> Trong **[phạm vi giao dịch / nhóm người dùng]**, trong **[khoảng thời gian đo]**, **[chỉ số và phương pháp đo]** đạt **[ngưỡng]**, dựa trên **[nguồn bằng chứng]**, do **[người/nhóm xác nhận]**.

Ví dụ (mọi ngưỡng dưới đây là **giả định để học cách viết tiêu chí**, không phải chuẩn mặc định cho API nào):

| ID | Mục tiêu | Tiêu chí thành công minh họa | Bằng chứng dự kiến |
| --- | --- | --- | --- |
| SC-01 | Giảm can thiệp thủ công | Trong 30 ngày chạy thử, số đơn phải chỉnh tay vì lỗi giữ hàng không vượt quá 0,5% tổng đơn đủ điều kiện | Báo cáo đối soát từ hai hệ thống và phân loại nguyên nhân |
| SC-02 | Giữ hàng không trùng | Không có bản ghi giữ hàng trùng được xác nhận do retry của cùng một yêu cầu hợp lệ trong kịch bản kiểm chứng; theo dõi sự cố trùng thực tế sau triển khai | Test gửi lặp, truy vấn dữ liệu, báo cáo sự cố |
| SC-03 | Giảm độ trễ thao tác | Trong một luồng đặt mua đã xác định, p95 thời gian từ lúc bắt đầu gọi giữ hàng đến khi client nhận kết quả ở điều kiện tải mục tiêu ≤ 800 ms | Đo end-to-end có liên kết trace/request ID |
| SC-04 | Hạn chế dữ liệu lệch | Trong ngày đối soát, ≥ 99,5% đơn đủ điều kiện có trạng thái giữ hàng khớp giữa hai hệ thống trước mốc đối soát đã định | Báo cáo so sánh theo khóa nghiệp vụ |

Để tiêu chí SC-01 thật sự đo được, cần làm rõ **mẫu số**: “tổng đơn đủ điều kiện” là đơn nào, có loại trừ đơn hủy trước khi gọi API không? Để SC-04 có ý nghĩa, phải định nghĩa thế nào là “khớp”: giống tên trạng thái, hay giống ý nghĩa và cùng phiên bản nghiệp vụ?

### 3.2. Phân biệt chỉ số nghiệp vụ và chỉ số kỹ thuật

**Chỉ số nghiệp vụ** đo tác động đối với quy trình: số đơn lỗi, thời gian đối soát, số bước thủ công, tỷ lệ khách hoàn tất thanh toán.

**Chỉ số kỹ thuật** đo chất lượng hoạt động của giao diện: tỷ lệ request thành công, độ trễ p95/p99, thời gian không sẵn sàng, tỷ lệ timeout, queue backlog, giới hạn lưu lượng.

Chúng có quan hệ nhân quả cần kiểm chứng, nhưng không đồng nhất. Ví dụ: `99,9%` request trả `2xx` vẫn có thể đi kèm nhiều đơn phải sửa nếu response mang trạng thái nghiệp vụ sai hoặc consumer bỏ qua trang dữ liệu.

Một chỉ số kỹ thuật hữu ích phải ghi **cách tính**:

```text
Tỷ lệ thành công API =
    Số request thuộc tập đánh giá đạt định nghĩa thành công
    ----------------------------------------------------- × 100%
                 Tổng request thuộc tập đánh giá
```

Trong một hợp đồng, hãy nêu rõ các request lỗi do **client gửi sai dữ liệu**, probe giám sát, request thử nghiệm, retry và các đường gọi nào được tính. Nếu provider và consumer đếm khác nhau, cùng một API có thể có hai báo cáo “availability” trái ngược.

### 3.3. Đừng nhầm chỉ tiêu quan sát với cam kết dịch vụ

- **SLI (Service Level Indicator):** phép đo như tỷ lệ request hợp lệ nhận response đáp ứng điều kiện hoặc p95 latency.
- **SLO (Service Level Objective):** ngưỡng mục tiêu nội bộ hoặc mục tiêu giữa các nhóm cho SLI trong một khoảng đo.
- **SLA (Service Level Agreement):** thỏa thuận dịch vụ có hệ quả/điều khoản trách nhiệm cụ thể giữa các bên, nếu được lập.

Một tiêu chí chấp nhận thử tải **không tự biến thành SLA trong vận hành**. Nếu cần cam kết vận hành dài hạn, hai bên phải thống nhất phạm vi đo, lịch bảo trì, cách báo sự cố và cơ chế trách nhiệm theo thỏa thuận tương ứng.

## 4. Biến mỗi yêu cầu thành tiêu chí chấp nhận kiểm chứng được

Tiêu chí chấp nhận nên mô tả **điều kiện đầu vào, hành động, kết quả quan sát và phương pháp kiểm tra**. Tránh những câu như “API phải nhanh”, “API phải bảo mật”, “API xử lý lỗi tốt”.

Một khung dễ dùng là **Given–When–Then**:

```text
Given: môi trường / dữ liệu / quyền / trạng thái đã xác định
When:  client thực hiện một hành động hoặc có một sự cố cụ thể
Then:  HTTP status, headers, body, side effect và trạng thái cuối đúng như cam kết
```

Ví dụ:

> **AC-01 – Tạo yêu cầu giữ hàng:** Given client có quyền tại kho `WH-HCM` và tồn khả dụng ≥ 2 đơn vị `SKU-101`; When gửi `POST /v1/reservations` với body hợp lệ; Then API trả `201 Created`, có `Location` và `id`; dữ liệu lưu đúng một bản giữ hàng, với `externalOrderId` tương ứng và trạng thái `reserved`.

Các thành phần **có thể quan sát/đối chiếu** là quan trọng: chỉ kiểm tra HTTP `201` chưa đủ để biết side effect có đúng không. Đối với API không cho phép kiểm tra trực tiếp cơ sở dữ liệu, có thể kiểm tra qua API đọc, sự kiện hoặc một cách quan sát được hai bên thỏa thuận.

### 4.1. Nhóm tiêu chí theo rủi ro của hợp đồng

| Nhóm | Câu hỏi cần trả lời | Ví dụ điều kiện chấp nhận |
| --- | --- | --- |
| **Chức năng/ngữ nghĩa** | Thao tác thực sự tạo ra kết quả nghiệp vụ nào? | Giữ đúng SKU, số lượng, kho; không chấp nhận lượng âm |
| **Schema/dữ liệu** | Trường nào bắt buộc, kiểu dữ liệu ra sao? | Thiếu `externalOrderId` trả lỗi validation với mã trường |
| **HTTP/status** | Consumer phân biệt kết quả thế nào? | Tạo mới `201`, không đủ hàng `409` theo hợp đồng, body lỗi ổn định |
| **Bảo mật/quyền** | Ai được đọc/ghi dữ liệu nào? | Client không có quyền ở `WH-HCM` không thể giữ hàng tại kho đó |
| **Độ tin cậy** | Retry/timeout có gây xử lý trùng không? | Gửi lại cùng idempotency key và payload không sinh bản giữ hàng thứ hai |
| **Hiệu năng** | Ở mức tải nào phải đạt độ trễ nào? | p95 ≤ 350 ms ở tải thử định nghĩa, không vượt ngưỡng lỗi xác định |
| **Khả dụng/giới hạn** | Khi quá tải hoặc phụ thuộc lỗi sẽ làm gì? | Có `429` kèm hành vi retry công bố, không trả lỗi thành công giả |
| **Khả năng tương thích** | Client cũ có tiếp tục dùng được không? | Các mẫu request hợp lệ của `v1` vẫn được xử lý theo ngữ nghĩa đã cam kết |
| **Khả năng quan sát** | Khi lỗi có điều tra được không? | Log/trace có mã liên kết, không lộ token và dữ liệu nhạy cảm |

Không nhất thiết mỗi dòng có cùng cách kiểm chứng: schema có thể kiểm bằng test tự động; kiểm tra quyền cần thử vai trò và đối tượng; hiệu năng phải đo trong môi trường có cấu hình tải rõ; khả năng khôi phục cần fault injection hoặc mô phỏng mất response.

## 5. Ví dụ bộ tiêu chí chấp nhận cho API giữ hàng

Giả sử hai bên đồng ý mẫu request–response sau:

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-2846

{
  "externalOrderId": "order-2846",
  "warehouseId": "WH-HCM",
  "items": [
    { "sku": "SKU-101", "quantity": 2 }
  ]
}
```

Response khi đã giữ hàng thành công:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/reservations/res-9480

{
  "id": "res-9480",
  "externalOrderId": "order-2846",
  "status": "reserved",
  "warehouseId": "WH-HCM"
}
```

Các tên miền, khóa, mã đơn và ngưỡng trong bài đều **là dữ liệu giả định**. API thực tế có thể dùng các tên trường khác; quan trọng là hợp đồng định nghĩa được ý nghĩa và điều kiện quan sát.

### 5.1. Ma trận tiêu chí và bằng chứng

| ID | Given / When | Then — kết quả chấp nhận | Phương pháp/bằng chứng |
| --- | --- | --- | --- |
| AC-01 | Có quyền, đủ tồn; gửi payload hợp lệ | `201`, JSON đúng schema, một bản ghi giữ hàng đúng số lượng; `Location` trỏ tới tài nguyên | Test API + đọc lại tài nguyên hoặc kiểm tra qua cơ chế quan sát được thỏa thuận |
| AC-02 | Thiếu `warehouseId` hoặc `quantity` ≤ 0 | `422 Unprocessable Content` theo **hợp đồng ví dụ này**, body nêu trường sai; không tạo bản ghi | Test các biến thể sai schema |
| AC-03 | Không đủ tồn để giữ toàn bộ số lượng | `409 Conflict`, mã lỗi `INSUFFICIENT_STOCK`; **không tạo bản giữ hàng một phần** vì ví dụ chọn all-or-nothing | Test dữ liệu tồn sát ngưỡng và kiểm tra kết quả |
| AC-04 | Thiếu/hỏng token | `401`; không tạo dữ liệu | Test xác thực |
| AC-05 | Token hợp lệ nhưng không có quyền kho `WH-HCM` | `403`; không tạo dữ liệu, không rò dữ liệu kho | Test ma trận quyền |
| AC-06 | Gửi cùng `Idempotency-Key` và cùng body hai lần trong thời hạn hiệu lực khóa | Chỉ một bản giữ hàng được tạo; lần hai trả `201` cùng `id` và body kết quả gốc theo **quy ước ví dụ** | Test retry và kiểm tra số bản ghi |
| AC-07 | Gửi cùng khóa nhưng body khác trong thời hạn hiệu lực khóa | Trả `409 Conflict` với mã `IDEMPOTENCY_KEY_REUSED`; không dùng kết quả gốc cho payload khác | Test thay đổi `quantity` với cùng khóa |
| AC-08 | Ngắt kết nối sau khi server đã ghi thành công | Consumer có cách tra cứu/khôi phục kết quả; retry an toàn theo AC-06 | Fault injection + test đối soát |
| AC-09 | Gọi theo cấu hình tải `AC-P01` ở mục 6.1 | Đạt ngưỡng p95, p99 và tỷ lệ `5xx` nêu trong `AC-P01` | Báo cáo thử tải có dữ liệu thô, phân vị và môi trường |
| AC-10 | Bên cung cấp thêm trường tùy chọn trong response `v1` | Consumer tương thích vẫn xử lý đúng, không đổi ý nghĩa trường cũ | Consumer contract tests / regression |
| AC-11 | Request gửi `X-Request-Id: req-test-01` và được gateway chấp nhận | Response chứa mã theo dõi được chuẩn hóa theo hợp đồng, tra được log/trace liên quan; log không lộ token | Test quan sát + kiểm tra cấu hình log |

**Chưa đủ để nghiệm thu nếu chỉ có cột “Then”.** Mỗi hàng cần gán người phụ trách, môi trường, phiên bản liên quan và chứng cứ PASS/FAIL. Ví dụ, AC-09 sẽ vẫn mơ hồ cho tới khi chốt ngưỡng, loại request, thời gian đo, dữ liệu và cấu hình tải.

### 5.2. Phân biệt phản hồi kỹ thuật và kết quả nghiệp vụ

Kết quả HTTP và kết quả nghiệp vụ không luôn trùng:

| Phản hồi | Kết luận đúng | Điều không nên suy diễn |
| --- | --- | --- |
| `201 Created`, body `status="reserved"` | Tài nguyên giữ hàng được tạo; trạng thái có ý nghĩa theo schema nghiệp vụ | Không có nghĩa thanh toán đã hoàn tất |
| `202 Accepted` | Yêu cầu đã được tiếp nhận để xử lý | Không có nghĩa giữ hàng chắc chắn thành công |
| `409 Conflict` | Yêu cầu xung đột với trạng thái đã định nghĩa, ví dụ hết tồn | Không phải mọi lỗi `409` đều có cùng nguyên nhân |
| `503 Service Unavailable` | Có thành phần báo dịch vụ không khả dụng | Không tự chứng minh side effect chưa xảy ra nếu request đã tới server |
| Client timeout, không thấy HTTP status | Không nhận được kết quả trong thời hạn client chờ | Không thể kết luận server đã rollback hoặc chưa ghi dữ liệu |

**Tiêu chí chấp nhận phải giải thích những trường hợp không chắc chắn.** Nếu chỉ mô tả đường thành công, consumer có thể retry sai, tạo giao dịch trùng hoặc gán trạng thái không chính xác.

### 5.3. Trường hợp tạo trùng cần hợp đồng chính xác hơn

Với `POST` tạo một tài nguyên mới, HTTP không bảo đảm idempotency. Một tiêu chí tốt cần làm rõ:

- Phạm vi của `Idempotency-Key` (theo tenant, client, tài nguyên hay endpoint).
- Thời gian lưu khóa và kết quả; khóa hết hạn xử lý thế nào.
- Cùng khóa cùng nội dung trong khi request đầu **đang xử lý** có hành vi gì.
- Cùng khóa nhưng **khác payload** trả lỗi gì.
- Response của lần gửi lại có giữ nguyên mã/ID tài nguyên đầu không.
- Cơ chế đối soát khi không biết request đầu thành công hay thất bại.

Nếu hai bên chỉ ghi “hỗ trợ retry”, không có câu trả lời cho các điểm trên thì **AC-06 chưa đủ kiểm chứng**. Tiêu chí thành công SC-02 khó đạt bền vững dù một bài test gửi lặp đơn giản có thể PASS.

## 6. Gắn tiêu chí hiệu năng và độ tin cậy với điều kiện đo

### 6.1. Không đặt ngưỡng độ trễ mà thiếu ngữ cảnh

“API phản hồi trong 350 ms” có thể hiểu là mọi request hay trung bình? Đo từ gateway hay client? Có bao gồm TLS, dữ liệu lớn, truy vấn chưa cache hoặc lượng tải cao không?

Một tiêu chí đo được, **chỉ để minh họa**, là:

> **AC-P01:** Với 100 request/giây duy trì 30 phút, payload gồm tối đa 10 dòng hàng và dữ liệu kiểm thử xác định, trong môi trường nghiệm thu có cấu hình đã công bố, **p95** thời gian từ gateway nhận request tới lúc hoàn tất gửi response ≤ 350 ms, **p99** ≤ 900 ms; tỷ lệ response `5xx` do thành phần thuộc phạm vi thử nghiệm dưới 0,2%. Báo cáo phải ghi số mẫu, thời gian đo, phân bố mã trạng thái và cấu hình môi trường.

Đây là **mục tiêu giả lập** để biểu diễn cách viết tiêu chí, không phải tiêu chuẩn hiệu năng chung. Nếu việc đo bắt đầu tại gateway, tiêu chí chưa bao gồm độ trễ Internet của người dùng; muốn nghiệm thu trải nghiệm end-to-end phải thêm phép đo phía consumer.

Phân vị `p95` nghĩa là khoảng 95% mẫu có thời gian không lớn hơn giá trị phân vị được tính bằng phương pháp xác định. Không dùng trung bình thay thế p95 khi mục tiêu là độ trễ của đa số request; cũng không nên tuyên bố mọi request đều dưới ngưỡng p95.

### 6.2. Tiêu chí khả dụng phải có phạm vi và kỳ đo

Ví dụ:

> **AC-R01:** Trong kỳ quan sát 7 ngày của đợt chạy thử, tỷ lệ request đủ điều kiện được xử lý theo định nghĩa “thành công” ≥ 99,9%, đo ở điểm tiếp nhận do hai bên thống nhất; báo cáo tách request không hợp lệ, từ chối do quota và lỗi backend.

Để áp dụng thật, cần chốt **request đủ điều kiện**, điểm đo, khoảng thời gian, chính sách bảo trì và cách xử lý khi hệ thống giám sát không thu được dữ liệu. Mục tiêu “99,9%” không có ý nghĩa nếu chưa xác định mẫu số và quy tắc phân loại sự cố.

### 6.3. Kiểm chứng hành vi khi hỏng phụ thuộc

Các lỗi liên hệ thống có thể xuất hiện ở nhiều ranh giới:

```mermaid
sequenceDiagram
    participant C as Consumer
    participant G as Gateway
    participant S as Service kho
    participant D as Database
    C->>G: POST /v1/reservations
    G->>S: Chuyển request
    S->>D: Ghi giữ hàng
    D-->>S: Commit thành công
    S-->>G: 201 Created
    Note over C,G: Kết nối chiều về bị mất
    G--xC: Consumer timeout
    Note over C: Kết quả chưa biết
    C->>G: Retry cùng khóa idempotency
    G->>S: Chuyển request lại
    S-->>G: Trả kết quả theo hợp đồng chống trùng
    G-->>C: Không tạo giữ hàng thứ hai
```

Test này phải **kiểm tra trạng thái cuối** chứ không chỉ kiểm tra response của lần retry. Nếu cơ chế mạng làm thất lạc response, lần thử đầu có thể đã commit; consumer cần xử lý được trường hợp “không biết kết quả”. Nếu API không có chống trùng, phải xác định cơ chế tra cứu kết quả trước khi retry thao tác tạo mới.

## 7. Tổ chức kiểm thử và bằng chứng nghiệm thu

Để chấp nhận một hợp đồng API, không nên chỉ chạy vài lệnh `curl` và xem status. Cần tập hợp bằng chứng theo từng tầng kiểm tra.

| Tầng kiểm thử | Đối tượng kiểm chứng | Ai thường thực hiện |
| --- | --- | --- |
| **Schema/contract tests** | Kiểu dữ liệu, trường bắt buộc, status/headers, ví dụ request–response | Provider và consumer |
| **Functional/integration tests** | Quy tắc giữ hàng, tồn kho, dữ liệu lưu và mapping giữa các hệ thống | Backend/QA hai phía |
| **Security tests** | Danh tính, ma trận phân quyền, dữ liệu của tenant khác, token sai/hết hạn | Nhóm bảo mật/QA và chủ API |
| **Resilience tests** | Timeout, gửi lại, mất response, downstream lỗi, xử lý bản ghi trùng | Nhóm tích hợp/vận hành |
| **Performance tests** | p95/p99, throughput, mức đồng thời, error rate trong điều kiện xác định | Nhóm hiệu năng/vận hành |
| **Compatibility tests** | Consumer cũ với schema và ngữ nghĩa hiện có, quy tắc phiên bản | Provider phối hợp consumer |
| **Business acceptance / UAT** | Luồng nghiệp vụ đầu cuối và tiêu chí thành công thử nghiệm | Product owner/đại diện vận hành |

Một tiêu chí kiểm thử có thể phù hợp ở nhiều tầng. Ví dụ, `409` khi không đủ tồn cần contract test cho mã lỗi, integration test cho quyết định tồn kho và UAT cho thông báo hiển thị trên giao diện bán hàng.

### 7.1. Ma trận truy vết từ mục tiêu đến bằng chứng

```text
REQ-01  Không giữ hàng trùng khi client retry
   |
   +-- SC-02  Không có bản ghi trùng do retry trong thử nghiệm/giám sát
   |
   +-- AC-06  Cùng key + cùng payload không sinh bản ghi thứ hai
   +-- AC-07  Cùng key + khác payload có hành vi lỗi rõ ràng
   +-- AC-08  Mất response vẫn có đường khôi phục kết quả
             |
             +-- TEST-R01: gửi lặp tuần tự
             +-- TEST-R02: gửi lặp đồng thời
             +-- TEST-R03: giả lập mất response sau commit
             +-- TEST-R04: kiểm tra khóa hết hạn theo hợp đồng
```

Ma trận này giúp phát hiện **yêu cầu không có test** và **test không phục vụ mục tiêu nào**. Một tài liệu đẹp nhưng không có truy vết sẽ khó duy trì khi hợp đồng thay đổi.

### 7.2. Mẫu bản ghi nghiệm thu cho từng tiêu chí

```yaml
id: AC-06
requirement: REQ-01
description: Gửi lại cùng khóa và cùng payload không tạo bản giữ hàng thứ hai
owner: API Provider - Inventory Team
consumer_reviewer: Sales Integration Team
environment: staging
contract_version: v1
preconditions:
  - Client có quyền tại WH-HCM
  - Tồn khả dụng của SKU-101 đủ cho 2 đơn vị
steps:
  - Gửi POST với Idempotency-Key cố định
  - Gửi lại cùng request với cùng khóa
expected:
  - Chỉ có một bản giữ hàng tương ứng
  - Kết quả retry tuân chính sách idempotency đã công bố
evidence:
  - Báo cáo test và ID bản ghi
  - Log/trace đã loại bỏ bí mật
result: PENDING
```

Đây là **mẫu ghi chép**, không phải schema chuẩn bắt buộc. Khi kiểm thử thật, điền môi trường, phiên bản triển khai, timestamp, đường dẫn bằng chứng và kết quả thực tế. Không ghi `PASS` nếu chỉ mới chuẩn bị ca kiểm thử. Với kiểm thử cần quan sát dữ liệu, cách quan sát phải được xác nhận với provider trước.

### 7.3. Quản lý dữ liệu thử nghiệm

- Chuẩn bị tập dữ liệu xác định: kho, SKU, tồn khả dụng, quyền client và mã đơn; đảm bảo các bài test có thể chạy lại.
- Tách dữ liệu thử nghiệm với dữ liệu thật và không sử dụng token sản xuất trong báo cáo công khai.
- Có trường hợp biên: không đủ tồn, số lượng bằng 0, trùng `externalOrderId`, quá kích thước cho phép, nhiều request cạnh tranh cùng SKU.
- Với bất đồng bộ, quy định thời hạn chờ, cách poll/đọc kết quả và thế nào là “eventual success”; không dùng `sleep` cố định làm bằng chứng duy nhất.
- Khi có test tải và test lỗi, ghi cấu hình môi trường, số instance, dữ liệu cache và phụ thuộc để người khác có thể hiểu ý nghĩa kết quả.

## 8. Quy trình thống nhất và quyết định chấp nhận

Một bộ tiêu chí nên được thống nhất **trước khi triển khai**, có quản lý thay đổi và người xác nhận rõ ràng:

1. **Chốt vấn đề và phạm vi:** chủ nghiệp vụ xác nhận mục tiêu, ranh giới và phụ thuộc.
2. **Viết tiêu chí thành công:** xác định metric, baseline nếu có, ngưỡng mục tiêu, kỳ đo, nguồn dữ liệu và người xác nhận.
3. **Thiết kế hợp đồng quan sát được:** định nghĩa request, response, mã lỗi, tính nhất quán, idempotency, bảo mật và phiên bản.
4. **Viết tiêu chí chấp nhận:** dùng Given–When–Then, gán ID, tránh dùng ngôn từ “nhanh”, “an toàn”, “ổn định” mà không có điều kiện đo.
5. **Truy vết và phân công:** nối từng tiêu chí tới yêu cầu, rủi ro, ca kiểm thử, người thực hiện và người duyệt.
6. **Thực thi kiểm thử trên phiên bản xác định:** thu bằng chứng chức năng, lỗi, bảo mật, tải và tương thích.
7. **Đánh giá sai lệch:** ghi từng FAIL, mức ảnh hưởng, quyết định sửa hoặc ngoại lệ được người có thẩm quyền chấp thuận.
8. **Nghiệm thu và theo dõi sau phát hành:** ghi phiên bản hợp đồng/triển khai được chấp nhận, kết quả UAT, kế hoạch giám sát chỉ số thành công và điểm cần đối soát.

### Cửa quyết định trước phát hành

| Kết quả kiểm tra | Cách xử lý |
| --- | --- |
| Tiêu chí trọng yếu đạt, bằng chứng xác thực, đúng phiên bản | Có cơ sở xem xét chấp nhận/phát hành theo quy trình |
| Thiếu bằng chứng hoặc môi trường khác điều kiện cam kết | Trạng thái **chưa kiểm chứng**, cần đo lại hoặc thống nhất phạm vi giới hạn |
| Tiêu chí bảo mật/quyền hoặc chống trùng thất bại | Không tuyên bố đáp ứng tiêu chí đó; sửa và kiểm chứng lại trước khi phê duyệt tương ứng |
| Chỉ số nghiệp vụ chưa có đủ thời gian quan sát | Ghi nhận nghiệm thu kỹ thuật riêng với đánh giá kết quả nghiệp vụ sau chạy thử |
| Thay đổi schema/semantics trong quá trình nghiệm thu | Đánh giá ảnh hưởng, cập nhật tiêu chí, chạy lại test liên quan và lưu phiên bản bằng chứng |

**Nghiệm thu kỹ thuật** và **đạt mục tiêu nghiệp vụ sau vận hành** có thể diễn ra ở hai thời điểm. Nếu KPI cần 30 ngày dữ liệu, không thể chứng minh tại ngày triển khai; có thể chấp nhận triển khai có điều kiện theo quy trình và tiếp tục đo KPI trong kỳ đã thống nhất.

## 9. Những cách viết tiêu chí dễ gây hiểu lầm

| Cách viết mơ hồ | Vấn đề | Cách viết có thể nghiệm thu |
| --- | --- | --- |
| “API phải trả nhanh.” | Không có ngưỡng, điểm đo hay tải. | “p95 ≤ 350 ms tại gateway với 100 RPS trong 30 phút theo cấu hình thử tải đã lưu.” |
| “API không có lỗi.” | Không chỉ rõ loại lỗi hay phạm vi. | “Input sai schema nhận `400`/`422` theo hợp đồng và không phát sinh bản ghi.” |
| “Retry an toàn.” | Không mô tả trạng thái khi request đầu đã commit. | “Cùng key + payload không tạo thêm bản giữ hàng; kiểm chứng cả khi mất response sau commit.” |
| “Phải tương thích với phiên bản cũ.” | Không nêu consumer hay thay đổi nào. | “Bộ consumer contract tests của các client `v1` đã đăng ký đều PASS; ý nghĩa trường cũ giữ nguyên.” |
| “Hệ thống hoạt động 99,9%.” | Mẫu số, kỳ đo và ngoại lệ không rõ. | “SLI availability ≥ 99,9% trên các request đủ điều kiện của kỳ thử 7 ngày tại điểm đo đã thống nhất.” |
| “Có bảo mật.” | Không biết kiểm tra danh tính hay quyền đối tượng. | “Token hợp lệ không có quyền kho A nhận `403`, không tạo bản ghi và không trả dữ liệu kho A.” |
| “Job lấy đủ dữ liệu.” | Không biết bao nhiêu, dữ liệu có thay đổi không. | “Job đọc hết cursor trên snapshot thử nghiệm; tập ID khớp tập nguồn, không bỏ sót/trùng sau đối chiếu.” |

Đặc biệt, không được dùng một vài phản hồi `2xx` làm bằng chứng rằng luồng tích hợp “đã thành công”. Hợp đồng có thể đúng về HTTP nhưng sai về dữ liệu, quyền hoặc kết quả nghiệp vụ.

## 10. Tự thực hành: sửa bộ tiêu chí chưa hoàn chỉnh

Nhóm dự án đề xuất:

> “Xây API giữ hàng đáp ứng nhu cầu bán hàng. API phải nhanh, bảo mật tốt, có retry và tương thích với ERP. Khi trả `200` là thành công.”

**Hãy xác định ít nhất năm thông tin còn thiếu** trước khi có thể nghiệm thu. Một phương án:

1. **Kết quả nghiệp vụ:** “Đáp ứng nhu cầu” cụ thể đo bằng tỷ lệ đơn giữ hàng thành công, tỷ lệ xử lý tay hay độ trễ nào? Mẫu số và kỳ đo là gì?
2. **Trạng thái nghiệp vụ:** tạo giữ hàng trả `201 Created`, xử lý nền trả `202 Accepted` hay một mã khác? Body nào phân biệt đang xử lý với đã giữ thành công?
3. **Điều kiện đầu vào và quyền:** schema, trường bắt buộc, mã kho, SKU, quantity và ma trận quyền được định nghĩa chưa?
4. **“Nhanh” nghĩa là gì:** điểm đo, mức tải, payload, p95/p99, môi trường, kỳ đo và ngưỡng lỗi?
5. **“Retry” có nghĩa gì:** xử lý trùng theo khóa hay mã nghiệp vụ, timeout sau commit, thời hạn lưu khóa, cùng khóa khác payload?
6. **“Tương thích ERP” nghĩa là gì:** ERP cần endpoint nào, schema/event nào, phiên bản nào, bảo đảm dữ liệu và thời điểm cập nhật nào?
7. **Chứng cứ và chủ sở hữu:** ai viết test, ai xác nhận kết quả, báo cáo nào dùng để quyết định phát hành?

Một bộ tiêu chí tốt sẽ biến những câu trả lời đó thành các hàng có **ID, điều kiện, expected result, mức đo, bằng chứng và người duyệt**, thay vì chỉ đưa ra nhận định cảm tính về chất lượng.

## Ghi nhớ

**Tiêu chí thành công** xác định mục tiêu tích hợp đã mang lại kết quả mong muốn tới mức nào; **tiêu chí chấp nhận** xác định hợp đồng API và triển khai của nó có hành vi đúng, đủ an toàn, tin cậy và tương thích theo những điều kiện đã thỏa thuận hay chưa. Cả hai cần gắn với **phạm vi, thước đo, bằng chứng và trách nhiệm rõ ràng**.

Khi xây dựng hợp đồng giữa các hệ thống, hãy đi theo mạch **nhu cầu nghiệp vụ → tiêu chí thành công → hành vi API → tiêu chí chấp nhận → ca kiểm thử và bằng chứng → quyết định nghiệm thu → giám sát sau triển khai**. Đây là cách giúp các bên giảm hiểu lầm, kiểm soát rủi ro mạng và biết chính xác khi nào một tích hợp thực sự có thể được xem là đạt yêu cầu.
