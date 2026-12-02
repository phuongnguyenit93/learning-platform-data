# Truyền định danh sang nhà cung cấp analytics

> **Chương:** Cookie, tracking và analytics  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích và giảm thu thập đến minh bạch, quyền của chủ thể dữ liệu, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định những mã định danh và tín hiệu có thể được truyền cho nhà cung cấp analytics qua SDK, pixel, cookie, request trình duyệt hoặc tích hợp từ máy chủ.
2. Phân biệt dữ liệu sự kiện tổng hợp, dữ liệu bút danh và dữ liệu có khả năng nhận diện người dùng; hiểu vì sao hash hoặc token không tự biến dữ liệu cá nhân thành vô danh.
3. Đánh giá mục đích xử lý, cơ sở xử lý phù hợp, thông báo minh bạch và sự lựa chọn của người dùng **trước khi** gửi định danh.
4. Thiết kế danh sách trường được phép gửi, giới hạn khả năng theo dõi chéo bối cảnh, quản lý quyền truy cập, thời hạn giữ và xóa dữ liệu ở cả hai phía.
5. Thực hiện kiểm thử thực tế để phát hiện định danh rò rỉ qua URL, header, metadata, SDK tự động thu thập, tag và server-side tracking.

## 1. Truyền định danh sang analytics là gì và vì sao cần kiểm soát?

Analytics giúp đo số lượt truy cập, hành trình sử dụng, tỷ lệ chuyển đổi hoặc hiệu quả tính năng. Nhà cung cấp analytics có thể nhận sự kiện theo mẫu:

~~~json
{
  "event": "purchase_completed",
  "event_time": "2026-11-30T03:00:00Z",
  "product_category": "books",
  "value": 250000,
  "currency": "VND",
  "client_id": "c_4b9f...",
  "user_id": "customer-938127"
}
~~~

Phần đầu mô tả **sự kiện**; `client_id` và `user_id` là thông tin giúp liên kết các sự kiện với cùng trình duyệt hoặc tài khoản. Khi gửi đến dịch vụ bên ngoài, tổ chức đã tạo một luồng chia sẻ dữ liệu cần được xem xét về mục đích, quyền truy cập, thời gian lưu, khả năng nhận diện và trách nhiệm của các bên.

Ngay cả khi không có tên hoặc email, mã thiết bị, cookie, địa chỉ IP, thời gian chính xác và tập hợp các hành động vẫn có thể giúp nhận ra hoặc phân biệt một cá nhân. Vì vậy, “không gửi tên thật” **không đồng nghĩa** “không gửi dữ liệu cá nhân”.

Nguyên tắc **Privacy by Design**: trước khi chọn SDK hoặc copy đoạn tracking script, hãy hỏi **cần ra quyết định kinh doanh nào, cần phép đo nào, và cần gửi trường nào để đo được điều đó?** Nếu chỉ cần biết tổng số lượt hoàn tất mua hàng theo ngày, không nên mặc định gửi mã khách hàng lâu dài.

## 2. Những định danh có thể đi ra ngoài

### 2.1. Phân loại theo khả năng nhận diện và liên kết

| Dữ liệu | Ví dụ minh họa | Khả năng liên kết/rủi ro | Quyết định cần cân nhắc |
| --- | --- | --- | --- |
| Định danh trực tiếp | Email, điện thoại, họ tên, số giấy tờ | Có thể trực tiếp nhận diện cá nhân | Mặc định **không đưa vào analytics**; xem xét ngoại lệ theo mục đích được phê duyệt |
| Mã người dùng nội bộ | `user_id`, `customer_id`, mã nhân viên | Liên kết chặt với hồ sơ ở hệ thống của tổ chức | Chỉ chuyển khi thật cần; tách khỏi ID nghiệp vụ; giới hạn phạm vi và thời gian |
| Cookie hoặc client ID | Cookie bền vững, ID do SDK sinh | Theo dõi các lượt truy cập qua nhiều phiên | Xem xét yêu cầu lựa chọn/đồng ý, thời hạn tồn tại và quyền của người dùng |
| Mobile advertising ID | AAID/IDFA hoặc định danh quảng cáo tương đương | Dùng để nhận diện thiết bị, đôi khi kết nối nhiều ứng dụng | Tuân thủ quy định nền tảng, lựa chọn người dùng và quy tắc quyền riêng tư áp dụng |
| IP, user-agent, thiết bị | Địa chỉ IP, phiên bản trình duyệt, thông số thiết bị | Có thể giúp phân biệt hoặc suy ra vị trí gần đúng; kết hợp thành fingerprint | Giảm độ chi tiết, tắt thu tự động khi không cần; không coi là vô danh |
| URL, referrer, query string | `/checkout?email=...`, mã reset trong liên kết | Vô tình lộ định danh, token hoặc nội dung cá nhân | Dùng route template, loại tham số nhạy cảm ở nguồn |
| ID giao dịch/đơn hàng | `order_id`, `payment_reference` | Có thể tra ngược ra khách hàng, phát sinh liên kết nhiều hệ thống | Chỉ gửi trường phục vụ phép đo; nếu cần đối soát dùng mã chuyên dụng và kiểm soát ánh xạ |
| ID đã hash/HMAC/token | `SHA256(email)`, `sub_hmac_v2_...` | Có thể liên kết sự kiện, có thể khôi phục gián tiếp hoặc đối chiếu | Vẫn đánh giá như dữ liệu có khả năng nhận diện; quản lý khóa, phạm vi và mục đích |
| ID phiên ngắn hạn | Random session reference chỉ dùng trong một phiên | Giảm theo dõi qua thời gian nhưng vẫn phân biệt một phiên/người dùng | Chỉ dùng nếu mục đích cần; giới hạn thời hạn và điểm chia sẻ |
| Sự kiện tổng hợp | `daily_purchases=142` | Có thể có rủi ro nếu nhóm quá nhỏ hoặc nhiều chiều | Ưu tiên khi đo lường không cần cấp cá nhân; kiểm tra ngưỡng nhóm |

**Định danh trực tiếp**, **định danh bền vững** và **định danh gián tiếp** đều cần đánh giá. Tùy ngữ cảnh và khả năng ghép dữ liệu của các bên, một ID tưởng chừng ngẫu nhiên có thể là dữ liệu cá nhân.

### 2.2. “Hash email rồi gửi” chưa giải quyết bài toán

Ví dụ: ứng dụng gửi `SHA-256("mai.nguyen@example.test")` thay cho email nguyên văn. Nếu nhà cung cấp hoặc người có dữ liệu đối chiếu tính hash cho danh sách email dự đoán, họ có thể tìm ra các giá trị khớp. Không gian email/điện thoại có thể đoán được; việc hash không có khóa còn tạo cùng kết quả giữa các ứng dụng, hỗ trợ liên kết danh tính.

`HMAC` dùng khóa bí mật tách riêng theo mục đích có thể giảm khả năng dò đoán đối với bên không giữ khóa, nhưng một giá trị HMAC ổn định vẫn nối được sự kiện với nhau. Nếu gửi cùng bút danh cho một nhà cung cấp trong thời gian dài, bên nhận vẫn có thể xây dựng lịch sử hoạt động theo bút danh. Cần làm rõ mục tiêu nối phiên, thời hạn, phạm vi và điều kiện nhận diện lại trước khi chọn kỹ thuật này.

**Mã hóa khi truyền** bảo vệ đường truyền khỏi nghe lén; **hash, HMAC, token hóa hoặc mã hóa** không tự tạo cơ sở pháp lý để chia sẻ và không thay thế yêu cầu thông báo, giới hạn mục đích hay thực hiện quyền dữ liệu.

## 3. Dữ liệu thực sự được gửi qua những đường nào?

Một website có thể truyền định danh mà không có lệnh `send("email")` trong mã ứng dụng. SDK, trình duyệt, server-side collector và công cụ giám sát có thể tự thêm metadata.

~~~mermaid
flowchart LR
    U["Người dùng"] --> B["Website / App"]
    B -->|"SDK, pixel, HTTP request"| V["Nhà cung cấp analytics"]
    B -->|"Sự kiện nghiệp vụ"| S["Backend"]
    S -->|"Batch / API / server-side tagging"| V
    V --> D[("Lưu trữ, báo cáo,<br/>xuất và chia sẻ tiếp")]
    C["Quản lý lựa chọn<br/>và chính sách"] -.->|"Kiểm soát điểm gửi"| B
    C -.->|"Kiểm soát điểm gửi"| S
~~~

| Đường truyền | Dữ liệu có thể bị lộ | Vấn đề dễ bỏ sót |
| --- | --- | --- |
| Script, pixel của bên thứ ba | Cookie ID, địa chỉ IP, user-agent, URL, referrer, event parameters | Bên thứ ba có thể nhận request ngay khi script/pixel được tải, trước khi ứng dụng gọi API sự kiện |
| SDK mobile/web | Advertising ID, installation ID, device model, screen name, auto-collected events | Mặc định SDK có thể bật tính năng thu thập hoặc phát sinh định danh |
| Tag manager | Các biến trong data layer, URL, thông tin form, event | Nhiều thẻ cùng đọc một biến; quyền thay đổi tag làm thay đổi dữ liệu chia sẻ |
| Server-side analytics | ID tài khoản, IP từ proxy, log sự kiện, thông tin đơn hàng | “Server-side” không đồng nghĩa không thu thập và không cần lựa chọn/căn cứ xử lý |
| Đối tác qua API/batch | Tệp CSV với email, mã đơn hàng, trạng thái mua | Dữ liệu có thể được giữ lâu, sao chép và dùng cho mục đích khác |
| Deep link và URL | Email trong query string, token khôi phục, mã quảng cáo | Browser history, referer, logs và request gửi tới SDK có thể sao chép URL |
| Session replay/heatmap/analytics nâng cao | Thao tác, nội dung biểu mẫu, ô nhập dữ liệu, sự kiện tương tác | Cần cấu hình loại trường nhạy cảm; “masking” trên giao diện chưa chắc ngăn bộ thu thập |

### 3.1. Đường rò rỉ không rõ ràng: trang lỗi

Giả sử URL trang lỗi là:

~~~text
https://app.example.test/checkout?email=mai.nguyen%40example.test&order=938127
~~~

Nếu SDK gửi `page_location` nguyên vẹn, email và mã đơn hàng có thể xuất hiện trong dữ liệu của nhà cung cấp dù ứng dụng chỉ muốn đo số lần xảy ra lỗi. Cần thay bằng đường dẫn đã chuẩn hóa, ví dụ `/checkout`, và loại tham số nhận diện trước khi gửi. Tốt hơn là không đặt thông tin nhạy cảm vào URL ngay từ thiết kế.

### 3.2. Cookie bên thứ nhất và bên thứ ba

**Cookie bên thứ nhất (first-party)** gắn với miền mà người dùng đang truy cập; **cookie bên thứ ba (third-party)** gắn với miền khác trong ngữ cảnh tải nội dung. Phân biệt này mô tả **ngữ cảnh trình duyệt**, không xác định ai kiểm soát dữ liệu hoặc việc theo dõi có hợp lệ hay không.

Một cookie first-party chứa ID được gửi qua API đến bên analytics vẫn có thể cho phép bên đó liên kết các sự kiện. Việc browser hạn chế third-party cookie cũng không tự chặn tracking dựa trên ID người dùng, server-side event hoặc các tín hiệu khác.

## 4. Kiểm tra mục đích, cơ sở xử lý và lựa chọn người dùng

Các yêu cầu cụ thể phụ thuộc pháp luật áp dụng, loại cookie/SDK, mục đích, khu vực và vai trò các bên. Không nên áp dụng một kết luận “mọi analytics đều phải consent” hoặc “analytics chỉ cần lợi ích hợp pháp” cho mọi tình huống. Việc lựa chọn cơ sở xử lý và cơ chế đồng ý cần được tổ chức đánh giá theo quy định liên quan.

### 4.1. Cần xác định trước khi tích hợp

1. **Mục đích:** đo hiệu năng chức năng, thống kê sử dụng, phân tích hành vi, quảng cáo cá nhân hóa, đối soát chuyển đổi hay nhận diện người dùng đa thiết bị?
2. **Dữ liệu:** từng trường, nguồn thu, dữ liệu SDK tự thu, dữ liệu nhà cung cấp suy ra hoặc kết hợp.
3. **Pháp lý và minh bạch:** cơ sở xử lý phù hợp, nội dung thông báo, trường hợp cần đồng ý, cách từ chối/rút lại và chứng minh lựa chọn.
4. **Vai trò và luồng chia sẻ:** nhà cung cấp xử lý theo chỉ dẫn hay tự xác định một số mục đích? Có đối tác phụ hoặc chuyển dữ liệu ra nước ngoài không?
5. **Giới hạn:** thời hạn lưu, mục đích sử dụng lại, ghép định danh giữa các dịch vụ, xuất dữ liệu, xóa và trách nhiệm khi xảy ra sự cố.

**Đồng ý (consent) chỉ có giá trị nếu đáp ứng yêu cầu của quy định áp dụng.** Với trường hợp cần đồng ý trước khi đặt định danh/thu thập sự kiện, không khởi tạo tag/SDK gửi dữ liệu cho đến khi có lựa chọn phù hợp; từ chối phải có tác dụng thực tế, và rút lại phải ngăn các lần gửi tiếp theo. Không tự coi việc đóng banner hoặc tiếp tục cuộn trang là một sự đồng ý hợp lệ trong mọi trường hợp.

Một số phép đo kỹ thuật tối thiểu có thể thuộc nhóm cần thiết trong bối cảnh và pháp luật nhất định; điều đó không đồng nghĩa mọi tính năng analytics, quảng cáo hay theo dõi hành vi đều được phép bật mặc định. Khi không chắc, áp dụng trạng thái an toàn hạn chế thu thập và để bộ phận phụ trách quyền riêng tư/pháp chế xác định cách xử lý thích hợp.

### 4.2. Không trộn mục đích trong một lựa chọn

Đo lỗi kỹ thuật, thống kê lượng truy cập, lập hồ sơ người dùng, cá nhân hóa quảng cáo và chia sẻ dữ liệu cho bên thứ ba **không phải một mục đích duy nhất**. Nếu người dùng có quyền lựa chọn theo từng nhóm mục đích, hệ thống phải bảo đảm tắt analytics marketing không vô tình vô hiệu hóa chức năng thiết yếu, và từ chối quảng cáo không bị lờ đi vì người dùng vẫn đồng ý đo hiệu năng cơ bản.

Thông báo cho người dùng cần giải thích dễ hiểu về loại dữ liệu, mục đích, đối tác tiếp nhận, thời hạn hoặc tiêu chí lưu giữ, quyền và cách thực hiện quyền. Một thông điệp chung như “dùng cookie để cải thiện trải nghiệm” có thể quá mơ hồ nếu hệ thống thực tế gửi email đã băm để đối tác ghép với danh tính bên ngoài.

## 5. Thiết kế truyền định danh theo Privacy by Design

### 5.1. Quy trình quyết định cho một trường gửi đi

~~~mermaid
flowchart TD
    A["Muốn gửi một trường sang analytics"] --> B{"Có phục vụ mục đích cụ thể?"}
    B -->|"Không"| X["Không gửi trường"]
    B -->|"Có"| C{"Có đo được bằng số liệu tổng hợp<br/>hoặc dữ liệu ít chi tiết hơn?"}
    C -->|"Có"| D["Chọn phương án ít dữ liệu hơn"]
    C -->|"Không"| E{"Cơ sở xử lý, thông báo,<br/>lựa chọn đã đáp ứng?"}
    D --> E
    E -->|"Chưa"| X
    E -->|"Đã đáp ứng"| F["Kiểm soát phạm vi ID,<br/>retention, quyền và điểm gửi"]
    F --> G["Test request thực tế,<br/>theo dõi và rà soát định kỳ"]
~~~

Ví dụ, để biết tỷ lệ lỗi checkout theo phiên bản ứng dụng, có thể chỉ gửi `eventName`, `appVersion` và `status`. Chỉ khi cần phân tích hành trình trong một phiên và có điều kiện xử lý phù hợp mới cân nhắc ID phiên ngắn hạn. Không mặc định thêm email, số điện thoại, mã tài khoản hoặc advertising ID.

### 5.2. So sánh các lựa chọn định danh

| Cách đo lường | Khả năng phân tích | Nguy cơ quyền riêng tư | Điều kiện bảo vệ |
| --- | --- | --- | --- |
| Số liệu tổng hợp theo ngày/trang/nhóm đủ lớn | Xu hướng và tỷ lệ tổng | Thấp hơn nếu không có khả năng nhận diện từ nhóm nhỏ | Ngưỡng nhóm, tránh lát cắt làm lộ cá nhân, giới hạn mục đích |
| Sự kiện không có ID bền vững | Đếm sự kiện, phân đoạn theo thuộc tính ít nhạy cảm | Có thể vẫn nhận diện qua IP và metadata | Giảm metadata, cấu hình SDK, thời hạn lưu, kiểm thử đường truyền |
| ID phiên ngẫu nhiên, hết hạn nhanh | Phân tích chuỗi thao tác trong một phiên | Liên kết trong phiên; có thể bị ghép ngược từ tín hiệu khác | Không dùng chung giữa mục đích, làm mới/hủy đúng lúc |
| ID khách hàng bút danh ổn định | Nối hành vi nhiều phiên/thiết bị | Tạo lịch sử hành vi dài hạn và có thể nhận diện lại | Mục đích rõ, cơ sở xử lý, quyền hạn, giới hạn lưu/chia sẻ |
| Email/điện thoại hash để đối chiếu | Ghép tập người dùng, đo chuyển đổi định danh | Khả năng đối chiếu danh tính cao, nhất là với dữ liệu đối tác | Đánh giá riêng mục đích, thông báo/đồng ý nếu áp dụng; tối thiểu hóa và hợp đồng rõ |

**Bút danh hóa** làm giảm mức phơi lộ của tên thật nhưng không tự xóa nghĩa vụ bảo vệ dữ liệu cá nhân. Một ID ổn định gửi cho nhiều đối tác có thể tạo liên kết không mong muốn; khi cần, tách không gian định danh theo đối tác và mục đích, với quyền tra cứu chặt chẽ.

### 5.3. Giới hạn tại điểm phát sinh, trước khi xuất dữ liệu

- Dùng **allowlist cho event và thuộc tính**; từ chối thuộc tính lạ thay vì tự serialize toàn bộ object người dùng hoặc đơn hàng.
- Không đưa email, số điện thoại, tên, địa chỉ giao hàng, số giấy tờ, token hoặc mã khôi phục vào data layer dùng chung cho tag manager.
- Dùng route template như `/products/{productId}` hoặc `/checkout` thay cho URL chứa tham số cá nhân.
- Tắt những tính năng SDK không cần như thu thập quảng cáo, fingerprint, tự ghi màn hình/form hoặc cross-device linking nếu chúng vượt mục đích đã phê duyệt.
- Dùng API/proxy phía máy chủ khi có ích để kiểm soát dữ liệu xuất ra, nhưng vẫn áp dụng đầy đủ cơ sở xử lý, lựa chọn, kiểm soát IP/header và lưu giữ.
- Xem xét tách analytics vận hành, analytics sản phẩm và marketing thành các luồng có quyền, mục đích và thời hạn riêng.
- Mã hóa khi truyền, xác thực hệ thống gửi, giữ bí mật API key và giới hạn quyền xuất dữ liệu; mã hóa chỉ bảo vệ một phần rủi ro sau khi dữ liệu được chia sẻ.

## 6. Ví dụ triển khai: chỉ gửi sự kiện được phép

Ví dụ TypeScript minh họa **bộ lọc phía ứng dụng** trước khi tạo request tới nhà cung cấp. Đây là logic mẫu; tích hợp thực tế phải gắn với hệ thống quản lý lựa chọn, xử lý thay đổi trạng thái và cấu hình SDK cụ thể.

~~~typescript
type AnalyticsEventName = "page_view" | "checkout_completed";
type AnalyticsPurpose = "product_analytics";

type AnalyticsChoices = {
  product_analytics: boolean;
};

type AllowedEvent = {
  event: AnalyticsEventName;
  route: "/home" | "/products" | "/checkout";
  result?: "success" | "failure";
};

type AnalyticsPayload = AllowedEvent & {
  purpose: AnalyticsPurpose;
};

// API trả về chính sách và trạng thái lựa chọn phù hợp quy định áp dụng.
// Khi cần sự đồng ý trước, trạng thái chưa rõ phải được xử lý như chưa cấp.
function buildAnalyticsPayload(
  choices: AnalyticsChoices | null,
  event: AllowedEvent
): AnalyticsPayload | null {
  if (choices?.product_analytics !== true) return null;

  const allowedNames: ReadonlySet<AnalyticsEventName> =
    new Set(["page_view", "checkout_completed"]);
  const allowedRoutes = new Set(["/home", "/products", "/checkout"]);
  if (!allowedNames.has(event.event) || !allowedRoutes.has(event.route)) {
    return null;
  }

  // Cấp phát object mới, chỉ sao chép các trường trong danh sách cho phép.
  const payload: AnalyticsPayload = {
    purpose: "product_analytics",
    event: event.event,
    route: event.route,
  };
  if (event.result === "success" || event.result === "failure") {
    payload.result = event.result;
  }
  return payload;
}

// Ví dụ:
const payload = buildAnalyticsPayload(
  { product_analytics: true },
  { event: "checkout_completed", route: "/checkout", result: "success" }
);
// Chỉ gọi sender sau khi đã kiểm tra chính sách, trạng thái và payload.
// Không truyền toàn bộ user object, order object, URL hoặc browser headers.
~~~

Điểm chính của ví dụ là **không tồn tại tham số `userId`, `email` hay `orderId` để vô tình serialize**. Nếu nghiệp vụ cần ghép sự kiện theo ID, hãy lập yêu cầu riêng, xác định cơ sở xử lý, quyền, thời hạn, thuật toán/tạo ID và rà soát bổ sung trước khi thêm.

**Giới hạn cần xử lý khi đưa vào production:**

1. Chỉ gọi hàm lọc ở ứng dụng **không ngăn SDK tự gửi request** lúc khởi tạo. Hãy kiểm soát thời điểm tải tag/pixel/SDK hoặc cấu hình SDK để thật sự không phát dữ liệu trước khi đủ điều kiện.
2. **Trạng thái lựa chọn thay đổi được**: nếu người dùng rút lại, hủy luồng gửi tiếp theo, dừng các bộ thu thập liên quan và xử lý định danh/cookie theo chính sách. Việc dữ liệu đã chia sẻ trước đó được xóa hay giữ phụ thuộc quy định, mục đích và quy trình ở nhà cung cấp.
3. Trên máy chủ, vẫn kiểm tra cơ sở xử lý/lựa chọn theo thiết kế; không dựa mù quáng vào cờ boolean mà client tự gửi, vì cờ có thể bị sửa.
4. Nếu có nhiều mục đích như analytics và quảng cáo, quản lý trạng thái **tách biệt**, không dùng một cờ đồng ý chung.
5. Kiểm tra request thật qua proxy, trình duyệt, SDK và phía nhận: một payload không có ID vẫn có thể đi kèm IP, cookie, referrer hoặc metadata do tầng vận chuyển bổ sung.
6. Thông tin về consent/lựa chọn cần được lưu, thay đổi và chứng minh trong phạm vi hợp lệ; không ghi các bí mật hoặc dữ liệu cá nhân không cần thiết vào nhật ký phục vụ chứng minh.

### 6.1. Trường hợp cần liên kết nhiều phiên

Một nhà quản lý sản phẩm muốn đo thời gian quay lại của người dùng đã đăng nhập. Nhóm kỹ thuật đề xuất gửi `customerId` cho nhà cung cấp. Trước khi làm vậy, nên so sánh các cách sau:

1. **Tổng hợp nội bộ** bằng dữ liệu hành vi có phạm vi truy cập hạn chế và chỉ xuất số liệu thống kê.
2. **Phân tích phiên ngắn hạn** nếu bài toán chỉ cần chuỗi thao tác trong một phiên.
3. **Mã bút danh riêng cho mục đích/phía nhận** nếu thực sự cần liên kết các phiên và cơ sở xử lý cho phép. Tránh sử dụng định danh gốc hoặc cùng mã ID cho mọi nhà cung cấp.

Nếu dùng HMAC để tạo bút danh, cần khóa bảo vệ riêng, chuẩn hóa đầu vào, giới hạn phạm vi, cân nhắc luân chuyển và thời hạn lưu. Không xem HMAC là kỹ thuật ẩn danh hóa tuyệt đối; phía nhận vẫn thấy những hoạt động của cùng bút danh, còn bên giữ khóa có thể tính lại từ các giá trị ứng viên.

## 7. Quản lý nhà cung cấp và các bên tiếp nhận

Việc lựa chọn một sản phẩm analytics phải dựa trên **dữ liệu thực tế và quyền sử dụng**, không chỉ chức năng dashboard hay tuyên bố “privacy friendly”.

| Nội dung thẩm định | Câu hỏi tối thiểu |
| --- | --- |
| **Vai trò pháp lý** | Nhà cung cấp xử lý theo chỉ dẫn hay tự quyết định một số mục đích? Tổ chức có vai trò gì đối với từng luồng? |
| **Mục đích được phép** | Nhà cung cấp có thể kết hợp dữ liệu với sản phẩm khác, dùng cho quảng cáo, huấn luyện mô hình hoặc profiling không? Có cách tắt không? |
| **Dữ liệu thu thực tế** | SDK tự lấy IP, user-agent, device ID, URL, GPS, referrer, session replay hoặc metadata nào? |
| **Đối tác phụ và địa điểm xử lý** | Những bên nào còn nhận dữ liệu? Có chuyển dữ liệu ra khu vực/quốc gia khác và cần cơ chế bảo đảm nào theo pháp luật áp dụng? |
| **Bảo mật** | Mã hóa khi truyền/lưu, giới hạn quyền truy cập, nhật ký truy cập, chứng thực danh tính và phản ứng sự cố ra sao? |
| **Lưu giữ và xóa** | Cho phép cấu hình retention, xóa ID, xóa event, xóa batch, ngừng xử lý sau khi rút lại lựa chọn và xóa khi chấm dứt hợp đồng thế nào? |
| **Quyền chủ thể dữ liệu** | Có hỗ trợ tra cứu, truy cập, sửa, xóa, phản đối hoặc các quyền phù hợp quy định qua API/quy trình không? |
| **Kiểm chứng** | Có tài liệu cấu hình, log thay đổi, thử nghiệm deletion, điều khoản xử lý dữ liệu và báo cáo kiểm toán phù hợp không? |

Cần có thỏa thuận xử lý/chia sẻ dữ liệu và cơ chế chuyển dữ liệu quốc tế khi pháp luật áp dụng yêu cầu; nêu rõ trách nhiệm, giới hạn sử dụng, quyền của chủ thể và xử lý sự cố. **Hợp đồng không thay thế kiểm chứng kỹ thuật**: nếu SDK đang gửi email qua URL, cần sửa từ nguồn ngay cả khi hợp đồng nói không gửi dữ liệu cá nhân.

Nếu phía nhận dùng dữ liệu cho mục đích riêng, đánh giá riêng việc chuyển giao hoặc chia sẻ theo cơ sở xử lý phù hợp, thông báo minh bạch và trách nhiệm của từng bên. Không mặc định mọi “nhà cung cấp” đều có cùng vai trò pháp lý.

## 8. Quyền của chủ thể dữ liệu và quản lý vòng đời

Một định danh gửi sang analytics có thể tồn tại trong raw event, index, dữ liệu tổng hợp, export, dashboard, alert, backup và hệ thống của đối tác phụ. Vì vậy, quy trình thực hiện quyền cần có **bản đồ dữ liệu**, trách nhiệm và cơ chế tương tác với nhà cung cấp.

### 8.1. Luồng từ thu thập đến xóa

| Giai đoạn | Việc cần làm |
| --- | --- |
| **Trước thu thập** | Xác định mục đích, cơ sở xử lý, mức cần thiết, thông báo và lựa chọn; cấu hình SDK/tag theo chế độ phù hợp |
| **Trong thu thập** | Chỉ gửi event, ID và metadata trong allowlist; bảo vệ transport, ngăn payload nhạy cảm và phân tách mục đích |
| **Khi phân tích** | Phân quyền dashboard, giới hạn lọc theo ID, export, ghép dữ liệu và chia sẻ ngoài; tránh phân tích nhóm quá nhỏ |
| **Khi người dùng thay đổi lựa chọn** | Cập nhật trạng thái tại các điểm gửi, dừng hoạt động không còn được phép; xem xét yêu cầu đối với dữ liệu đã nhận |
| **Khi có yêu cầu quyền dữ liệu** | Xác minh và chuyển yêu cầu theo quy trình; dùng cách tra cứu ID có kiểm soát, phối hợp nhà cung cấp |
| **Khi hết thời hạn** | Xóa hoặc tổng hợp phù hợp chính sách tại nguồn và phía nhận; đánh giá dữ liệu lưu ở backup, export, công cụ khác |
| **Khi chấm dứt dịch vụ** | Thu hồi khóa/API, ngừng gửi event, xác nhận cách xử lý dữ liệu còn lại và dữ liệu của đối tác phụ |

### 8.2. Điều gì xảy ra khi rút lại lựa chọn?

Giả sử người dùng đã bật analytics một tháng rồi chọn từ chối. Hệ thống cần **ngừng việc thu thập/chia sẻ tiếp theo thuộc phạm vi bị rút lại**, cập nhật trạng thái tại client lẫn server và xử lý định danh lưu trên thiết bị theo chính sách tương ứng. Không thể suy luận rằng rút lại là yêu cầu xóa vô điều kiện mọi dữ liệu lịch sử trong mọi hệ thống; nghĩa vụ xóa hoặc tiếp tục lưu một số dữ liệu phải được quyết định theo căn cứ pháp lý, quyền và nghĩa vụ áp dụng.

Nếu dữ liệu lịch sử phải được xóa, tổ chức cần biết định danh nào đã gửi và có thể tra cứu dữ liệu liên quan tại phía nhận mà không mở rộng thu thập quá mức. Đối với kết quả đã được tổng hợp thực sự không thể nhận diện, yêu cầu xóa cá nhân có thể có cách xử lý khác với raw event còn mang định danh.

### 8.3. Vấn đề chuyển dữ liệu ra nước ngoài

Analytics SaaS có thể xử lý dữ liệu tại trung tâm dữ liệu, bộ phận hỗ trợ hoặc đối tác phụ ở nhiều quốc gia. Vị trí đặt máy chủ hiển thị trong dashboard chưa chắc phản ánh toàn bộ luồng truy cập, sao lưu và hỗ trợ kỹ thuật. Cần rà soát nơi lưu, nơi truy cập, chuyển tiếp cho bên phụ, điều kiện bảo đảm và tài liệu đánh giá tác động/chuyển dữ liệu theo quy định áp dụng.

## 9. Kiểm thử và giám sát luồng gửi định danh

Không chỉ kiểm thử đoạn `trackEvent()`: hãy quan sát **request thực tế** trên trình duyệt, thiết bị và máy chủ ở những trạng thái lựa chọn khác nhau. Thử cả tải trang đầu tiên, đăng nhập, đăng xuất, chuyển trang, khôi phục phiên, lỗi thanh toán, từ chối và rút lại đồng ý.

### 9.1. Ma trận kiểm thử

| Tình huống | Điều cần xác nhận |
| --- | --- |
| Trước khi người dùng chọn, trong trường hợp cần đồng ý trước | Không phát sinh request hoặc định danh thuộc loại cần đồng ý; không tải pixel/SDK gây gửi dữ liệu ngoài dự kiến |
| Người dùng từ chối analytics | Event không được gửi đến nhà cung cấp của mục đích bị từ chối; việc từ chối được tôn trọng qua các bước liên quan |
| Người dùng đồng ý đúng một mục đích | Chỉ nhóm event/nhà cung cấp thuộc mục đích đó hoạt động; các nhóm khác vẫn tắt |
| Người dùng rút lại | Ngừng các request tiếp theo thuộc phạm vi; cập nhật cookie/ID và trạng thái phía máy chủ theo thiết kế |
| Trang có URL, query hoặc fragment nhạy cảm | Dữ liệu định danh và token không xuất hiện trong event, page location, referrer hay header gửi ngoài |
| Đăng nhập và đăng xuất | Không tự gửi email, ID gốc, profile object, tên hoặc thuộc tính nhạy cảm; danh tính liên kết đổi đúng phạm vi |
| Sử dụng nhiều thiết bị/trình duyệt | Không vô tình tạo liên kết ngoài mục đích đã phê duyệt |
| SDK/tag manager được cập nhật | Không tự bật thu quảng cáo, session replay, auto events hoặc các metadata mới |
| Server-side event, webhook và batch | Không vượt qua cơ chế lựa chọn; dữ liệu được lọc theo cùng chính sách, không chứa IP/header không cần thiết |
| Người dùng yêu cầu xóa hoặc hết thời hạn | Có cơ chế chứng minh xóa hoặc xử lý dữ liệu tương ứng, kể cả phần lưu tại nhà cung cấp |

### 9.2. Các bước kiểm thử thực tế

1. Tạo dữ liệu giả có dấu hiệu dễ nhận ra, ví dụ `privacy-canary@example.test`, `CANARY_ORDER_001` và một mã thiết bị giả; không sử dụng dữ liệu cá nhân hoặc token thật.
2. Mở công cụ Network của trình duyệt, kiểm tra mọi request tới domain bên analytics: URL, query string, request body, cookies, referrer, headers và thời điểm gửi.
3. Kiểm tra SDK mobile qua công cụ quan sát mạng phù hợp môi trường test; kiểm tra cả telemetry tự sinh và background task.
4. So sánh các trạng thái trước lựa chọn, từ chối, chấp thuận từng mục đích và rút lại. Đừng chỉ nhìn UI banner; phải xác nhận hành vi truyền thực tế.
5. Kiểm tra đầu ra của server-side gateway, log tích hợp, batch export và dashboard ở phía nhận. Nếu request sạch nhưng export lại có trường bí mật, luồng kiểm soát chưa hoàn chỉnh.
6. Lưu bằng chứng kiểm thử và danh sách trường được gửi; kiểm thử lại sau khi đổi SDK, vendor, config consent, tag, route hoặc mô hình sự kiện.

Nếu thấy dữ liệu cá nhân bị truyền trái với thiết kế, trước tiên chặn điểm phát sinh và ngừng dòng dữ liệu không phù hợp; sau đó xác định phạm vi dữ liệu đã được bên nhận lưu, phối hợp xử lý/xóa, đánh giá ảnh hưởng và thực hiện quy trình ứng phó sự cố. **Sửa SDK chỉ bảo vệ request mới, không tự xóa được bản sao đã gửi.**

## 10. Tình huống thực tế: đo chuyển đổi không cần gửi mã khách hàng

Một nền tảng thương mại điện tử muốn biết “tỷ lệ chuyển đổi mua hàng theo nhóm sản phẩm và phiên bản ứng dụng”. Nhà cung cấp analytics đề xuất gửi `user_id`, email đã hash, IP và danh sách sản phẩm mỗi lần mua.

**Phân tích:** để tính tỷ lệ chuyển đổi theo nhóm sản phẩm và phiên bản, một hệ thống có thể đo tổng số phiên/sự kiện hợp lệ và số giao dịch thành công theo các chiều không nhận diện. Gửi email hash hoặc ID tài khoản tạo khả năng liên kết người mua nhiều phiên, có thể vượt mục tiêu ban đầu. IP và metadata do SDK tự thu cũng phải được xem xét.

**Giải pháp đề xuất:**

1. Ghi rõ công thức phép đo và các trường thực sự cần: `eventName`, `productCategory`, `appVersion`, `result`, thời gian được làm tròn nếu phù hợp; dùng thống kê tổng hợp hoặc session ID ngắn hạn chỉ khi cần cho mẫu số.
2. Loại email, số điện thoại, tên, ID tài khoản gốc, danh sách sản phẩm có thể nhạy cảm và query string khỏi luồng analytics phổ thông.
3. Kiểm soát SDK/tag và thời điểm gửi theo mục đích, cơ sở xử lý và lựa chọn của người dùng. Các event quảng cáo/cá nhân hóa có mục đích và lựa chọn riêng.
4. Rà soát hợp đồng với nhà cung cấp về giữ dữ liệu, kết hợp dữ liệu, đối tác phụ, vị trí xử lý và quyền xóa.
5. Kiểm thử request thực tế và chỉ số báo cáo: phép đo phải còn đáp ứng quyết định kinh doanh mà không mở rộng phạm vi nhận diện.

Nếu nhóm marketing sau đó muốn triển khai **đối chiếu chuyển đổi theo email**, đó là **mục đích và luồng dữ liệu mới**, cần đánh giá riêng trước khi dùng dữ liệu đã thu cho mục đích khác. Hash email không đủ để bỏ qua việc xem xét.

## 11. Những nhận định sai thường gặp

| Nhận định | Vì sao chưa đúng | Cách làm phù hợp |
| --- | --- | --- |
| “Nhà cung cấp chỉ nhận hash nên không có dữ liệu cá nhân” | Hash có thể bị dò đoán hoặc dùng để nối sự kiện | Đánh giá khả năng nhận diện/liên kết và mục đích, không dựa vào tên kỹ thuật |
| “Đặt cookie first-party thì không chia sẻ dữ liệu ra ngoài” | ID cookie có thể được chuyển đến nhà cung cấp qua API | Kiểm tra các request và bên nhận thực tế |
| “Không gọi event trước consent là đủ” | Script/SDK có thể tự gửi request lúc tải | Kiểm soát cả tải SDK, auto collect, cookie và mọi điểm gửi |
| “Server-side tracking không cần kiểm soát quyền riêng tư” | Vẫn truyền dữ liệu cho một bên nhận khác và có thể chứa ID | Áp dụng cùng đánh giá mục đích, cơ sở xử lý, lựa chọn và data minimization |
| “Dùng HTTPS là bảo đảm dữ liệu chia sẻ đúng mục đích” | HTTPS bảo vệ đường truyền, không giới hạn việc xử lý sau đó | Kết hợp bảo mật kỹ thuật, hợp đồng, phân quyền và giới hạn sử dụng |
| “Người dùng tắt tracking thì dữ liệu cũ tự biến mất” | Event, index, backup và export đã tồn tại ở phía nhận | Thiết kế quy trình xử lý dữ liệu lịch sử và quyền dữ liệu phù hợp |
| “Privacy policy đã có một dòng nhắc tới analytics là đủ” | Có thể chưa phản ánh rõ ID, mục đích, nhà cung cấp hoặc lựa chọn | Minh bạch về luồng dữ liệu thực tế và cập nhật khi thay đổi |

## 12. Checklist trước khi phát hành tích hợp analytics

- [ ] Mục đích đo lường, công thức KPI và trường dữ liệu cần thiết được xác định rõ.
- [ ] Có sơ đồ luồng truyền dữ liệu từ website/app/backend đến vendor, đối tác phụ, lưu trữ và xuất dữ liệu.
- [ ] Có danh sách đầy đủ ID, cookie, IP, URL, referrer, device ID, auto events và các trường SDK có thể tự thu.
- [ ] Đã chọn phương án ít khả năng nhận diện nhất đáp ứng mục đích; không gửi trường ngoài allowlist.
- [ ] Cơ sở xử lý, thông báo, yêu cầu đồng ý hoặc các cơ chế lựa chọn khác được xác định theo quy định áp dụng.
- [ ] Khi cần đồng ý trước, tag/SDK/pixel không phát dữ liệu thuộc phạm vi đó trước khi có lựa chọn hợp lệ.
- [ ] Từ chối và rút lại có hiệu lực ở cả client, server và các luồng batch.
- [ ] Mỗi mục đích analytics, quảng cáo, cá nhân hóa có điều khiển và phạm vi riêng khi cần.
- [ ] Thỏa thuận nhà cung cấp quy định trách nhiệm, mục đích, lưu giữ, bên phụ, xóa dữ liệu, bảo mật và chuyển quốc tế khi áp dụng.
- [ ] Có kiểm soát retention, dashboard, phân quyền export, truy xuất/xóa theo quyền chủ thể và dừng chia sẻ sau chấm dứt.
- [ ] Test network request thực tế ở tất cả trạng thái lựa chọn; có dữ liệu canary và kiểm thử lại khi thay SDK/tag.
- [ ] Rủi ro còn lại và đánh giá tác động quyền riêng tư đã được ghi nhận theo mức độ và nghĩa vụ áp dụng.

## 13. Ghi nhớ

**Truyền định danh sang nhà cung cấp analytics là một quyết định xử lý và chia sẻ dữ liệu, không chỉ là cấu hình kỹ thuật.** Cookie ID, device ID, mã tài khoản, email đã hash hoặc bút danh ổn định có thể giúp liên kết hành vi và vẫn cần bảo vệ như dữ liệu có khả năng nhận diện.

Hãy bắt đầu từ mục đích đo lường, chọn dữ liệu tối thiểu, xác định cơ sở xử lý và lựa chọn của người dùng, kiểm soát SDK/server-side trước khi gửi, rồi quản trị hợp đồng, quyền truy cập, thời hạn lưu và xóa ở nơi nhận. Đó là cách áp dụng Privacy by Design vào cookies, tracking và analytics, đồng thời bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu cá nhân.
