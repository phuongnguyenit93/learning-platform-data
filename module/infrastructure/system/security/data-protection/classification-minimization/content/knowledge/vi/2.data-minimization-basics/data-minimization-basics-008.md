# Tối giản trong runtime

> **Chương:** Khái niệm tối giản  
> **Chủ đề:** Thực thi nguyên tắc tối thiểu hóa dữ liệu khi ứng dụng đang chạy: đầu vào, xử lý trong bộ nhớ, truyền giữa dịch vụ, cache, log, hàng đợi và dữ liệu phát sinh từ vận hành.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt việc **thiết kế thu thập ít dữ liệu** với việc **thực sự chỉ xử lý và truyền dữ liệu cần thiết tại runtime**.
2. Xác định dữ liệu nào cần đi qua từng bước thực thi, theo mục đích, vai trò, mức chi tiết và thời điểm.
3. Thiết kế các điểm kiểm soát tối thiểu hóa tại API, service, message broker, cache và hệ thống quan sát.
4. Nhận diện các bản sao ngoài ý muốn trong log, trace, exception, bộ nhớ, retry, dead-letter queue và môi trường thử nghiệm.
5. Kiểm chứng chính sách tối thiểu hóa trong hoạt động thường ngày bằng hợp đồng dữ liệu, kiểm thử và bằng chứng quan sát phù hợp.

## 1. Tối giản trong runtime là gì?

**Runtime** là thời điểm phần mềm thực thi một yêu cầu hoặc công việc: nhận dữ liệu, kiểm tra quyền, đọc cơ sở dữ liệu, tính toán, gọi dịch vụ khác, sinh sự kiện, trả kết quả và ghi dấu vết vận hành.

**Tối giản dữ liệu trong runtime (runtime data minimization)** là áp dụng nguyên tắc chỉ sử dụng **dữ liệu đủ, liên quan và giới hạn ở mức cần thiết** tại **mỗi bước xử lý thực tế**. Một biểu mẫu có ít trường chưa đảm bảo hệ thống đã tối giản: service vẫn có thể đọc toàn bộ hồ sơ, truyền cả đối tượng khách hàng sang dịch vụ khác, chép request vào log hoặc lưu bản sao trong cache quá lâu.

Ví dụ: tác vụ tính tổng tiền đơn hàng chỉ cần các dòng hàng, số lượng, giá và quy tắc tính giá có liên quan. Nếu service còn lấy ngày sinh, địa chỉ và ảnh đại diện chỉ vì ORM tải toàn bộ đối tượng `Customer`, thiết kế truy vấn và phạm vi dữ liệu ở runtime đang cần được xem lại.

Tối giản runtime đặt ra bốn câu hỏi ở mỗi chặng:

- **Để làm gì?** Mục đích xử lý cụ thể là gì?
- **Cần gì?** Trường, số bản ghi và độ chi tiết tối thiểu nào vẫn cho kết quả đúng?
- **Ai nhận?** Thành phần và vai trò nào được phép xử lý dữ liệu đó?
- **Tồn tại bao lâu?** Dữ liệu nằm trong bộ nhớ, hàng đợi, log, cache hoặc kho khác bao lâu, và khi nào phải loại bỏ hay giảm chi tiết?

### 1.1. Mối quan hệ với phân loại dữ liệu

Tính cần thiết và mức nhạy cảm là hai thuộc tính riêng:

| Câu hỏi | Ví dụ | Quyết định thiết kế |
| --- | --- | --- |
| Trường có cần cho tác vụ này không? | Địa chỉ để giao hàng tận nơi | Chỉ lấy và chuyển khi tạo yêu cầu giao hàng. |
| Trường nhạy cảm đến mức nào? | Địa chỉ và số liên hệ cá nhân | Giới hạn quyền, bảo vệ đường truyền, hạn chế ghi log. |
| Biểu diễn nào đã đủ? | Dịch vụ tính phí vùng giao hàng chỉ cần mã vùng | Truyền mã vùng thay cho địa chỉ đầy đủ. |
| Thời điểm nào cần giá trị gốc? | Dịch vụ vận chuyển cần điểm giao khi giao hàng | Chỉ cung cấp trong giai đoạn được phép; không sao chép vào báo cáo thống kê. |

Nếu một trường không cần thiết, giải pháp đầu tiên là **không đưa nó qua chặng đó**. Nếu trường thực sự cần, gắn nhãn nhạy cảm và áp dụng biện pháp kiểm soát phù hợp. Masking, mã hóa hoặc phân quyền bổ sung không biến một lần thu thập thừa thành cần thiết.

## 2. Xem runtime như một chuỗi ranh giới dữ liệu

Một thao tác nghiệp vụ có thể đi qua nhiều nơi, mỗi nơi có nhu cầu dữ liệu khác nhau:

```mermaid
flowchart LR
    U[Người dùng] --> A[API: kiểm tra input]
    A --> B[Service: dữ liệu cần cho xử lý]
    B --> C[(Cơ sở dữ liệu)]
    B --> D[API đối tác: payload được rút gọn]
    B --> E[Event: dữ liệu người nhận cần]
    B --> O[Log / trace / metrics: thông tin chẩn đoán đã lọc]
    E --> W[Worker và hàng đợi lỗi]
    D --> R[Kết quả / trạng thái]
    W --> R
    R --> U
```

Tại mỗi mũi tên, xem xét **trường nào được truyền**, **dữ liệu có thể bị nhân bản ở đâu**, **bên nhận xử lý trong bối cảnh nào** và **thời điểm hết cần**. Tên gọi “nội bộ” không phải lý do để truyền mọi trường: ứng dụng, thư viện, worker, nhà cung cấp vận chuyển, công cụ APM và bộ thu log có thể có quyền truy cập rất khác nhau.

Bảng điểm kiểm soát thường gặp:

| Điểm chạy | Sai lệch dễ xảy ra | Cách tối giản |
| --- | --- | --- |
| HTTP/gRPC ingress | Nhận payload thừa hoặc JSON có trường ngoài hợp đồng | Schema/DTO rõ ràng, từ chối trường không được hỗ trợ, giới hạn kích thước. |
| Truy vấn DB/ORM | Tải toàn bộ entity và quan hệ dù chỉ cần vài thuộc tính | Projection, chọn cột, truy vấn theo phạm vi và giới hạn kết quả. |
| Xử lý trong service | Dùng chung object nhiều trường cho mọi hàm | Truyền cấu trúc chuyên cho tác vụ, hạn chế thời gian giữ tham chiếu. |
| HTTP/gRPC egress | Serialize nguyên entity hoặc chuyển tiếp request đầu vào | Dựng payload từ danh sách trường cho phép theo hợp đồng bên nhận. |
| Sự kiện/hàng đợi | Đẩy bản sao hồ sơ vào mọi event và bản retry | Event schema riêng, chỉ gửi tham chiếu/trạng thái khi đủ. |
| Cache | Cache nguyên object với TTL mặc định quá dài | Cache kết quả cần thiết, đặt TTL và chính sách truy cập theo mục đích. |
| Log/trace/metrics | Ghi request body, header, exception chứa PII | Quy tắc lọc trước khi ghi, chặn capture payload mặc định, nhãn metrics ít chi tiết. |
| Công cụ gỡ lỗi | Heap dump, debug snapshot, replay lưu dữ liệu thực | Kiểm soát tạo, truy cập, thời gian lưu và quy trình xử lý bản sao. |

## 3. Quyết định mức dữ liệu tối thiểu cho từng tác vụ

Không có một payload “tối thiểu” duy nhất cho mọi hệ thống. Hãy xác định mục đích *đúng tại thời điểm thực thi*, rồi rút dữ liệu về phạm vi đủ để hoàn thành công việc đó.

### 3.1. Từ mục đích đến tập trường

Giả sử nền tảng bán hàng có ba thao tác:

| Tác vụ runtime | Kết quả cần tạo | Dữ liệu có thể đủ | Dữ liệu không nên tự động chuyển theo |
| --- | --- | --- | --- |
| Tính phí giao hàng theo khu vực | Số tiền phí | Mã vùng, loại kiện, khối lượng, quy tắc giá | Họ tên, số điện thoại, ngày sinh người nhận |
| Đặt chuyến giao hàng | Yêu cầu giao hàng hợp lệ | Mã tham chiếu, người nhận, điểm giao, đặc tính kiện cần thiết; kênh liên hệ nếu dịch vụ cần | Toàn bộ hồ sơ mua hàng, lịch sử truy cập |
| Hiển thị trạng thái đơn | Trạng thái giao hàng cho đúng người được quyền xem | Mã đơn, trạng thái, mốc thời gian có liên quan | Địa chỉ đầy đủ và thông tin liên hệ người nhận trong mọi phản hồi |

Sự tối giản phải đi cùng tính **đủ**: nếu lựa chọn phương thức giao hàng khiến tài xế cần một thông tin bổ sung, hãy xác định điều kiện và thời điểm cần trường đó. Không bắt buộc trường bổ sung cho tất cả trường hợp chỉ vì đôi lúc có ngoại lệ.

### 3.2. Tối giản theo số lượng, độ chi tiết và thời gian

Tối giản không dừng ở việc bớt số cột:

- **Theo thuộc tính:** chỉ trường dùng cho phép tính hoặc quyết định hiện tại.
- **Theo số bản ghi:** chỉ đơn hàng của người dùng được quyền truy cập và khoảng thời gian cần thiết; giới hạn số bản ghi mỗi trang.
- **Theo độ chi tiết:** mã vùng thay cho địa chỉ; cờ đạt điều kiện thay cho ngày sinh khi đáng tin cậy và đáp ứng yêu cầu.
- **Theo thời điểm:** xin địa chỉ giao hàng khi người dùng chọn giao tận nơi; không yêu cầu khi chỉ xem danh mục sản phẩm.
- **Theo người nhận:** dịch vụ báo cáo cần thống kê tổng hợp; đối tác giao hàng cần thông tin giao nhận theo đơn.
- **Theo thời gian tồn tại:** chỉ giữ dữ liệu trong cache, message hoặc log khi có lý do và thời hạn cụ thể.

Các mã định danh giả, token và giá trị đã hash vẫn có thể được liên kết trở lại một cá nhân. Không mặc nhiên coi chúng là dữ liệu vô danh khi quyết định quyền truy cập hoặc thời hạn lưu.

## 4. Áp dụng ở điểm nhận dữ liệu (ingress)

### 4.1. Hợp đồng đầu vào theo mục đích

Với một endpoint `POST /shipping-quotes`, đầu vào đủ có thể là:

```json
{
  "destinationRegion": "VN-HCM",
  "parcel": {
    "weightGrams": 900,
    "sizeClass": "SMALL"
  }
}
```

Endpoint này chỉ báo giá theo vùng, nên tên và số điện thoại người nhận không có trong hợp đồng. Nếu client gửi thêm `customerProfile`, backend cần **từ chối hoặc xử lý theo quy tắc rõ ràng**, tránh vô tình chuyển tiếp và lưu trường không thuộc mục đích. Việc client không hiển thị một trường không đủ: kiểm tra phải thực hiện cả ở server.

Tại ingress nên có:

1. **Allowlist trường đầu vào:** mô tả những trường được xử lý, quy tắc bắt buộc/có điều kiện, kích thước và kiểu dữ liệu.
2. **Validation theo nghiệp vụ:** yêu cầu thông tin cần thiết nhưng không thu thập thêm để thuận tiện cho phát triển.
3. **Kiểm tra quyền:** giới hạn dữ liệu người gọi được phép cung cấp hoặc xem, tránh tin vào `userId` tùy ý trong body.
4. **Giới hạn kích thước/batch:** phòng việc gửi kèm khối dữ liệu lớn không phục vụ tác vụ.
5. **Xử lý lỗi tiết chế:** phản hồi lỗi nêu trường/ràng buộc bị vi phạm, không chép nguyên payload chứa dữ liệu cá nhân.

Ví dụ thông báo lỗi phù hợp: `destinationRegion is required`. Không nên trả về bản sao toàn bộ request trong `error.details`.

### 4.2. Tránh dữ liệu nhạy cảm trên URL

Query string thường đi vào proxy access log, lịch sử trình duyệt, công cụ phân tích và một số hệ thống quan sát. Không đặt địa chỉ cá nhân, số giấy tờ, token xác thực hoặc thông tin nhạy cảm trực tiếp trong URL nếu không có lý do thật sự cần. Chuyển sang body cũng **chưa tự động an toàn**: vẫn phải kiểm soát việc ứng dụng và middleware có ghi lại body hay không.

## 5. Tối giản trong xử lý và truy vấn

### 5.1. Chỉ truy vấn các giá trị cần thiết

Cách viết truy vấn có ảnh hưởng trực tiếp đến lượng dữ liệu vào bộ nhớ ứng dụng:

```sql
-- Nhiệm vụ: tính phí giao hàng theo mã vùng và kiện hàng.
SELECT destination_region, parcel_weight_grams, size_class
FROM pending_shipments
WHERE shipment_id = :shipment_id;
```

Truy vấn này thể hiện nhu cầu rõ hơn `SELECT *`. Với ORM, có thể dùng DTO projection hoặc query chọn thuộc tính cụ thể; đồng thời rà soát lazy/eager loading để tránh kéo theo các quan hệ không cần thiết. Nếu cần nhiều bản ghi, phân trang/giới hạn theo phạm vi nghiệp vụ và quyền người gọi.

Một truy vấn chọn ít cột **không đủ để chứng minh tối giản toàn hệ thống** nếu những cột đó sau đó lại bị lưu trong log, cache hoặc bản sao khác.

### 5.2. Tạo cấu trúc dữ liệu riêng cho từng mục đích

Ví dụ bằng Java, giả sử đối tượng `Order` đã được tải từ kho dữ liệu theo quyền hợp lệ:

```java
// DTO chỉ mang dữ liệu đủ cho tác vụ tính phí theo vùng.
record ShippingQuoteInput(
    String destinationRegion,
    int weightGrams,
    String sizeClass
) {}

ShippingQuoteInput forQuote(Order order) {
    return new ShippingQuoteInput(
        order.destinationRegion(),
        order.parcelWeightGrams(),
        order.sizeClass()
    );
}

// Tính phí bằng quoteInput, không truyền nguyên Order/Customer.
```

Đây là mẫu **projection theo mục đích**. Trong triển khai thực tế, hãy ưu tiên truy vấn trực tiếp các trường trên thay vì tải `Order` với toàn bộ quan hệ rồi mới cắt giảm. Không serialize entity persistence ra API công khai; entity có thể phát sinh thêm trường sau một lần sửa schema.

Với dữ liệu “có điều kiện”, xác định điều kiện thực sự cần tại runtime. Ví dụ, chỉ tạo trường số liên hệ trong yêu cầu giao hàng khi đơn vị vận chuyển và lựa chọn giao nhận hợp lệ cần nó; trường không cần thì **bỏ khỏi payload**, không chỉ để `null` và tiếp tục duy trì đường dữ liệu không có mục đích.

### 5.3. Vòng đời trong bộ nhớ

Đối tượng, chuỗi, buffer và biến tạm có thể tồn tại lâu hơn ý định ban đầu do tham chiếu còn sống, hàng đợi công việc, cache nội bộ hoặc bộ thu thập rác. Với dữ liệu nhạy cảm:

- Tránh lưu trên biến toàn cục, singleton, session hoặc context dài hạn khi chỉ cần cho một tác vụ.
- Không giữ bản sao gốc sau khi đã tạo ra kết quả hoặc biểu diễn ít chi tiết hơn, trừ khi có nhu cầu hợp lệ khác.
- Tránh đưa giá trị nhạy cảm vào `toString()`, thông điệp exception, tên thread và closure/callback chạy dài.
- Với khóa bí mật hoặc byte buffer có thể chủ động xóa, áp dụng cơ chế phù hợp với nền tảng và thư viện đang dùng.

**Giới hạn kỹ thuật:** giải phóng tham chiếu hoặc gọi garbage collector không bảo đảm dữ liệu đã bị xóa ngay khỏi RAM, swap, heap dump hay mọi bản sao bất biến. Khi có yêu cầu bảo vệ bí mật mạnh, cần thiết kế vùng chứa và API hỗ trợ giảm bản sao, giới hạn thời gian sống, và áp dụng kiểm soát bộ nhớ theo nền tảng. Đừng tuyên bố “xóa sạch RAM” chỉ vì gán biến bằng `null`.

## 6. Tối giản khi truyền giữa dịch vụ (egress)

### 6.1. Thiết kế payload cho người nhận

Một service nội bộ có thể nắm giữ hồ sơ khách hàng, nhưng một bên vận chuyển chỉ cần tập trường phục vụ giao kiện hàng cụ thể.

```json
{
  "orderRef": "ORDER-DEMO-001",
  "recipient": {
    "displayName": "Nguoi Nhan Mau",
    "deliveryAddress": "Dia chi giao hang gia lap"
  },
  "parcel": {
    "sizeClass": "SMALL"
  }
}
```

Nếu luồng giao hàng thực sự cần gọi người nhận, chỉ bổ sung `recipient.contact` trong trường hợp đã được xác định và cho phép. Payload không nên chứa số giấy tờ, lịch sử mua hàng hay toàn bộ `Customer`.

Cần kiểm tra cả **response** từ đối tác: nếu chỉ cần mã vận đơn và trạng thái, tránh lưu nguyên response chứa nhiều dữ liệu hơn. Việc nhà cung cấp trả thêm trường không tạo ra mục đích sử dụng mới cho ứng dụng.

### 6.2. Context truyền qua dịch vụ

Hệ thống phân tán thường chuyển tiếp `traceId`, `correlationId`, thông tin phân quyền và các giá trị trong request context. Một lỗi thường gặp là đưa họ tên, email, số điện thoại, địa chỉ hoặc token phiên vào tracing baggage, gRPC metadata hay message headers. Những giá trị này có thể đi qua nhiều hệ thống ngoài phạm vi dự kiến.

Dùng định danh tương quan không chứa thông tin trực tiếp khi có thể; vẫn quản lý phân quyền truy cập vì mã tương quan có thể liên kết tới một người hoặc giao dịch. Chỉ truyền claims/quyền cần thiết, không chuyển tiếp toàn bộ identity object hoặc token sang dịch vụ không cần.

## 7. Tối giản trong hàng đợi và xử lý bất đồng bộ

Một request xử lý xong có thể để lại dữ liệu trong message broker, bản retry, dead-letter queue (DLQ), hệ thống giám sát hàng đợi hoặc công cụ replay.

### 7.1. Sự kiện về trạng thái, không phải bản sao hồ sơ

Thay vì sự kiện có nguyên khách hàng:

```json
{
  "eventType": "ShipmentStatusChanged",
  "orderRef": "ORDER-DEMO-001",
  "status": "IN_TRANSIT",
  "occurredAt": "2026-01-01T08:00:00Z"
}
```

Worker nhận sự kiện cần thông tin bổ sung thì lấy **đúng tập trường được phép** từ dịch vụ sở hữu dữ liệu, sau khi kiểm tra quyền và nhu cầu. Phương án chỉ gửi mã tham chiếu giúp giảm sao chép nhưng làm tăng nhu cầu truy vấn, phụ thuộc mạng và rủi ro truy cập nhầm; cần đánh giá theo mục đích, tính sẵn sàng và thời gian sống của sự kiện. Không coi “chỉ gửi ID” là giải pháp tự động cho mọi event.

### 7.2. Retry và DLQ có thể kéo dài thời gian giữ dữ liệu

- Cấu hình **retention/TTL** cho message, kết quả và DLQ theo nhu cầu nghiệp vụ; phân biệt TTL thông điệp với thời gian lưu của hệ thống log và backup broker.
- Xem xét số lần retry, khoảng chờ, việc duplicate message và quyền đọc hàng đợi.
- Không đính kèm nguyên request gốc hoặc stack trace chứa payload nhạy cảm vào thông điệp lỗi nếu thông tin chẩn đoán rút gọn đã đủ.
- Khi đưa message sang kho replay, kiểm tra lại mục đích, tập trường và thời gian lưu; replay không mặc nhiên cho phép khôi phục dữ liệu đã hết hạn hoặc đã bị hạn chế xử lý.
- Bảo đảm worker không log thêm chi tiết trong mỗi lần thử lại.

## 8. Cache, session và dữ liệu phát sinh khi chạy

### 8.1. Cache tối giản theo đầu ra

Nếu cache dùng để lưu phí giao hàng, hãy cache `{region, parcelClass, price, expiry}` hoặc khóa kỹ thuật tương ứng thay vì nguyên hồ sơ đặt hàng.

Cần xác định:

| Thuộc tính | Câu hỏi kiểm soát |
| --- | --- |
| Cache key | Khóa có vô tình chứa email, số điện thoại, địa chỉ hay token không? |
| Cached value | Có chứa trường ngoài mục đích đọc nhanh không? |
| TTL | Bao lâu giá trị còn hợp lệ và cần thiết? |
| Phạm vi | Cache dùng chung có làm lộ dữ liệu giữa tenant/người dùng không? |
| Invalidation | Khi dữ liệu nguồn được sửa, rút quyền hoặc xóa thì bản cache xử lý thế nào? |
| Bản sao | Cache có persist ra disk, snapshot hoặc replicate sang node khác không? |

TTL là một cơ chế giảm tồn tại nhưng **không thay thế** chính sách xóa khi có sự kiện phải vô hiệu hóa sớm. Việc cache eviction cũng không bảo đảm byte dữ liệu biến mất ngay khỏi mọi snapshot, replication hoặc bản sao lưu.

### 8.2. Phiên đăng nhập và session state

Không lưu trọn hồ sơ, thông tin thanh toán hoặc nội dung riêng tư trong cookie và session chỉ vì cần nhận diện phiên. Chỉ giữ tham chiếu trạng thái/claims cần thiết, đặt thời hạn phù hợp, kiểm soát scope và đường đi của giá trị trong gateway, session store và telemetry. Cookie có bảo vệ kỹ thuật vẫn có thể là dữ liệu cá nhân và cần được tối giản.

## 9. Log, trace, metrics và xử lý lỗi

Đây thường là nơi dữ liệu “lọt” khỏi thiết kế chính vì cơ chế ghi log do framework, middleware, thư viện HTTP, APM hoặc cấu hình debug kích hoạt.

### 9.1. Log theo nhu cầu chẩn đoán

Khi một lần gọi dịch vụ giao hàng thất bại, log thường chỉ cần: tên thao tác, thời điểm, mã tương quan, mã đối tác, loại lỗi, trạng thái và thời gian xử lý. Tránh ghi body yêu cầu đầy đủ, địa chỉ người nhận hoặc số điện thoại vào mọi dòng log.

```json
{
  "event": "shipping.create.failed",
  "correlationId": "CORR-DEMO-17",
  "carrierCode": "CARRIER_A",
  "errorCategory": "TIMEOUT",
  "retryable": true
}
```

Nếu cần phục vụ điều tra đặc biệt, hãy quy định thủ tục truy cập dữ liệu bổ sung có kiểm soát thay vì bật log nguyên payload cho mọi người dùng. ID tương quan vẫn cần giới hạn truy cập vì có thể nối ngược tới đơn hàng.

### 9.2. Các vị trí thường bị bỏ quên

| Nguồn | Dữ liệu có thể lọt ra | Biện pháp |
| --- | --- | --- |
| HTTP access log / reverse proxy | URL, query string, đôi khi header | Chặn hoặc rút gọn trường nhạy cảm trước khi ghi. |
| Request/response logging interceptor | Body, token, địa chỉ, email | Tắt body capture mặc định; allowlist các field an toàn. |
| Exception và stack trace | Chuỗi thông báo có kèm dữ liệu đầu vào | Không đưa raw input vào exception; chuẩn hóa mã lỗi. |
| Distributed tracing | Baggage, span attribute, tag theo user | Dùng attribute giới hạn; không thêm PII vào tag. |
| Metrics | Email hoặc ID mỗi cá nhân làm label | Dùng label phân loại ít giá trị như trạng thái/nhóm lỗi; tránh cardinality và rò rỉ. |
| Crash report / heap dump | Snapshot chứa đối tượng trong bộ nhớ | Hạn chế tạo, mã hóa/truy cập, thời hạn lưu, quy trình xóa. |
| Log của bên thứ ba | Dữ liệu được truyền từ SDK/APM | Kiểm tra cấu hình capture, field filtering và nơi nhận. |

### 9.3. Lọc trước khi dữ liệu rời ứng dụng

Ưu tiên **không tạo ra** log chứa dữ liệu thừa. Nếu bắt buộc nhận log cấu trúc từ nhiều nguồn, lọc tại logger/interceptor trước khi xuất sang collector. Việc chỉ áp dụng masking trong trang xem log là quá muộn nếu giá trị gốc đã được gửi tới nhiều nơi.

Minh họa ở mức thiết kế:

```text
emitOperationalLog({
  event: "shipping.create.failed",
  correlationId: request.correlationId,
  errorCategory: classify(error),
  retryable: isRetryable(error)
})
// Không: log(request), log(customer), log(error.rawResponseBody)
```

**Lưu ý:** masking bằng regex ở cuối pipeline dễ bỏ sót biến thể, dữ liệu lồng nhau hoặc định dạng mới. Một schema log với tập field cho phép thường dễ kiểm soát hơn. Khi được phép lưu giá trị đã che một phần, hãy bảo đảm phần còn lại thực sự đủ cho mục đích chẩn đoán.

## 10. Tối giản trong xử lý lỗi, thử lại và quan sát sự cố

Luồng lỗi thường đi đường khác luồng thành công, nên cần kiểm soát riêng:

1. **Validation error:** trả mã và tên trường cần sửa, không phản chiếu toàn bộ dữ liệu gửi vào.
2. **Timeout đối tác:** lưu mã yêu cầu, loại lỗi, trạng thái retry; không mặc định lưu raw request/response để “phòng khi cần”.
3. **DLQ:** giới hạn trường, quyền truy cập, thời hạn và dữ liệu tái xử lý.
4. **Debug tạm thời:** quy định ai được kích hoạt, trường nào được phép thu thập, thời hạn bật và thời điểm tắt; kiểm tra cấu hình sau sự cố.
5. **Crash/heap dump:** xem như bản sao nhạy cảm nếu chứa dữ liệu thực; không tự động tải lên hệ thống chia sẻ rộng.

Khi sự cố có yêu cầu chẩn đoán đặc biệt, xác định mục đích điều tra cụ thể, phạm vi dữ liệu và người được phép truy cập, rồi kết thúc quyền truy cập và thời gian giữ khi công việc hoàn thành.

## 11. Tối giản đối với thử nghiệm và môi trường không sản xuất

Runtime ở môi trường phát triển, staging, kiểm thử tự động hoặc trình diễn cũng xử lý dữ liệu. Dữ liệu thật đưa vào các môi trường này có thể bị in ra console, lưu artifact CI, snapshot, video quay màn hình hoặc bản dump test.

Ưu tiên bộ dữ liệu **giả lập/tổng hợp** đủ thể hiện nghiệp vụ: địa chỉ không có thật, đơn hàng giả và các trường hợp ngoại lệ được dựng có chủ đích. Nếu có nhu cầu hợp lệ phải dùng bản sao thực, cần đánh giá kỹ phạm vi, giảm khả năng định danh, quyền truy cập, bảo vệ và thời hạn xóa; việc thay họ tên đơn giản không bảo đảm vô danh khi các thuộc tính khác vẫn kết hợp nhận diện được.

Kiểm thử chức năng cũng nên xác minh rằng hệ thống **không đưa dữ liệu thừa ra ngoài**:

```text
Given: tác vụ tính phí theo vùng
When: ứng dụng gọi dịch vụ báo giá
Then:
  - request chỉ chứa region và thông số kiện cần thiết
  - không có name, phone, birthDate, fullCustomerProfile
  - log/tracing không chứa thông tin người nhận
  - trạng thái/cache chỉ giữ kết quả báo giá và TTL phù hợp
```

Cần kiểm tra cả đường thành công và thất bại, đặc biệt khi bật debug, retry hoặc gửi event.

## 12. Thực thi chính sách tại runtime: các lớp kiểm soát

Một chính sách viết trong tài liệu sẽ yếu nếu không có cơ chế thực thi nhất quán. Có thể thiết kế các lớp phòng vệ phối hợp:

| Lớp | Cơ chế | Ví dụ kiểm tra |
| --- | --- | --- |
| **Hợp đồng dữ liệu** | DTO/schema allowlist, kiểm tra phiên bản | Thêm field mới vào event phải qua đánh giá mục đích. |
| **Đường truy vấn** | Projection và giới hạn truy vấn | Service tính phí không tải bảng nhận dạng người mua. |
| **Phân quyền** | Kiểm tra theo tài nguyên và mục đích | Worker không đọc thông tin đơn của tenant khác. |
| **Ranh giới xuất dữ liệu** | Mapping có chủ đích, lọc header/context | Payload cho đối tác không chứa trường ngoài hợp đồng. |
| **Bản sao vận hành** | Logger có schema, cache TTL, retention DLQ | Không xuất PII qua log khi phát sinh exception. |
| **Vòng đời** | Xóa hoặc giảm độ chi tiết khi hết mục đích | Hoàn thành đơn thì hạ quyền, xử lý các bản sao liên quan theo chính sách. |
| **Giám sát thay đổi** | Đánh giá lại khi thêm field, đối tác, pipeline, tính năng | Cảnh báo khi schema bắt đầu chứa thuộc tính mới. |

Phân loại và gắn nhãn nhạy cảm có thể hỗ trợ kiểm soát nhưng nhãn không tự bảo toàn khi dữ liệu được biến đổi, nối chuỗi hoặc copy qua API. Với các hệ thống hỗ trợ data classification/lineage hoặc taint tracking, cần xác minh quy tắc lan truyền nhãn; không dựa vào nhãn duy nhất để thay cho thiết kế payload và phân quyền.

### 12.1. Quy tắc bất biến nên được kiểm thử

Chẳng hạn:

- Dịch vụ báo giá **không nhận** họ tên, số điện thoại, địa chỉ chi tiết khi mã vùng đã đủ.
- Dịch vụ vận chuyển **chỉ nhận** thông tin để giao đúng đơn ở trạng thái đang xử lý.
- Phản hồi trạng thái đơn **không trả về** hồ sơ người nhận cho vai trò không cần xem.
- Log và trace của các endpoint này **không chứa** body, token hay thông tin nhận diện trực tiếp.
- Khi dữ liệu hết thời hạn, hệ thống có quy trình xử lý các bản sao cache, message, log và backup trong phạm vi áp dụng.

Những quy tắc này có thể trở thành kiểm thử hợp đồng, kiểm thử tích hợp, rà soát cấu hình và kiểm tra định kỳ. Tránh chạy thử bằng dữ liệu cá nhân thực khi bộ dữ liệu giả vẫn chứng minh được hành vi cần kiểm tra.

## 13. Quy trình rà soát một đường chạy thực tế

Khi thiết kế hoặc review một endpoint, job hay event, có thể theo chuỗi sau:

1. **Chọn một tác vụ và mục đích:** Ví dụ “tính phí giao hàng cho giỏ hàng hiện tại”.
2. **Vẽ đường dữ liệu:** Xác định ingress, DB, xử lý trong bộ nhớ, service liên quan, egress, event và observability.
3. **Liệt kê đầu ra cần đạt:** Có tính chính xác, ngoại lệ, nhu cầu truy vết và các nghĩa vụ liên quan.
4. **Lập ma trận dữ liệu theo chặng:** Với từng trường, ghi nơi nguồn, nơi nhận, mục đích, dạng biểu diễn, mức nhạy cảm và thời gian sống.
5. **Thử loại bớt:** Nếu không cần một trường, số bản ghi hay mức chi tiết để đạt đầu ra, loại bỏ ở nguồn gần nhất có thể.
6. **Xét ca ngoại lệ:** Quy định khi nào được bổ sung dữ liệu và ai quyết định; không chuyển nhu cầu ngoại lệ thành mặc định cho toàn hệ thống.
7. **Kiểm tra các bản sao:** Log, metrics, trace, cache, retry, DLQ, export, debugging, backup và môi trường test.
8. **Đặt kiểm soát và tiêu chí kiểm thử:** Schema, DTO, phân quyền, TTL, chính sách log và test cho đường thành công/lỗi.
9. **Đánh giá lại khi thay đổi:** Các điểm kích hoạt gồm thêm trường, đổi đối tác, đổi thư viện, bật APM, mở mục đích và triển khai pipeline mới.

Ma trận kiểm kê gợi ý:

| Trường/nhóm dữ liệu | Bước sử dụng | Mục đích và người nhận | Mức chi tiết tối thiểu | Thời gian tồn tại / cách kết thúc |
| --- | --- | --- | --- | --- |
| `destination_region` | Báo giá | Pricing service | Mã vùng | Theo thời hạn hiệu lực báo giá/cache. |
| `delivery_address` | Tạo chuyến giao | Service và đối tác giao hàng được phép | Địa chỉ đủ giao hàng | Theo quy trình giao nhận và nghĩa vụ áp dụng. |
| `correlation_id` | Chẩn đoán | Log/tracing được phân quyền | Mã tham chiếu không chứa PII trực tiếp | Theo chính sách log/trace. |
| `shipment_status` | Thông báo | Client/worker liên quan | Trạng thái đơn và thời điểm cần thiết | Theo vòng đời xử lý/thông báo. |

Thời hạn trong bảng phải được cụ thể hóa bằng chính sách của hệ thống, không sao chép một giá trị chung cho mọi loại dữ liệu.

## 14. Tình huống thực hành

Một endpoint `POST /delivery/quote` nhận cả `customerProfile`, `paymentCard`, `deliveryAddress` và `parcel`. Service tải đầy đủ đơn hàng và khách hàng, chuyển toàn bộ dữ liệu sang bên báo giá, ghi raw request/response vào log debug, cache kết quả cùng hồ sơ khách 30 ngày và phát event chứa tất cả thuộc tính để “dễ dùng về sau”.

**Yêu cầu:** Hãy điều chỉnh đường chạy để tính được phí giao hàng theo vùng với thông tin kiện hàng, đồng thời hỗ trợ điều tra lỗi mà không duy trì các bản sao dư thừa.

**Hướng giải:**

1. Xác nhận bên báo giá chỉ cần vùng nhận hàng và thông số kiện. Nếu một biểu phí cần chi tiết bổ sung, mô tả điều kiện cụ thể trước khi mở rộng hợp đồng.
2. Thu hẹp đầu vào thành `destinationRegion` và các thông số kiện thực sự dùng trong tính giá. Không nhận thông tin thanh toán hoặc hồ sơ người mua qua endpoint báo giá.
3. Để service truy vấn projection cần thiết; xây DTO báo giá riêng thay cho serialize entity.
4. Egress chỉ chuyển thông tin phục vụ báo giá. Khi đối tác trả về dữ liệu thừa, chỉ giữ mã báo giá, số tiền, hiệu lực và mã lỗi cần thiết.
5. Log event, correlation ID và error category; bỏ capture raw body, token và thông tin nhận diện. Rà soát interceptor, proxy và APM.
6. Cache kết quả báo giá trong thời hạn phù hợp với hiệu lực giá; không cache `customerProfile`. Event phát ra chỉ mang thông tin đủ cho consumer đã biết, hoặc chỉ tham chiếu khi hợp lý.
7. Viết kiểm thử cho hợp đồng đầu vào/đầu ra, luồng thất bại, trace/log, cache và event. Kiểm tra lại khi thêm phương thức giao hàng hoặc đối tác mới.

**Câu hỏi tự kiểm tra:**

- Khi nào dịch vụ báo giá cần biết địa chỉ cụ thể thay vì mã vùng? Làm thế nào để giới hạn trường bổ sung cho đúng trường hợp?
- Nếu đã bỏ dữ liệu khách khỏi request nhưng APM vẫn lưu raw payload, hệ thống đã tối giản runtime chưa?
- Một event chỉ chứa `customerId` có luôn ít rủi ro hơn event chứa thuộc tính nghiệp vụ hay không? Cần xem xét quyền tra cứu, khả năng liên kết và nhu cầu consumer như thế nào?
- Cache TTL hết hạn có bảo đảm thông tin biến mất đồng thời khỏi bản snapshot, replica và backup không?

## 15. Điểm ghi nhớ

**Tối giản trong runtime** yêu cầu kiểm soát lượng dữ liệu **thực sự đi qua và được tạo ra** ở mỗi ranh giới thực thi, không chỉ số trường trên biểu mẫu hay trong bảng cơ sở dữ liệu. Luôn xác định mục đích, chỉ lấy mức thông tin đủ, giới hạn người nhận, hạn chế bản sao và đưa thời gian tồn tại vào thiết kế.

Một đường chạy tốt cần chứng minh được ba điều: **tác vụ vẫn hoạt động chính xác khi chỉ có dữ liệu cần thiết**; **các đường phụ như log, cache, event và lỗi không làm tăng thu thập ngoài mục đích**; và **quyền truy cập, phân loại nhạy cảm, retention, xóa cùng các bản sao** được kiểm soát trong toàn bộ vòng đời.


