# Analytics first-party và third-party

## 1. Vì sao cách triển khai analytics ảnh hưởng quyền riêng tư?

Một website bán hàng muốn biết có bao nhiêu lượt xem trang sản phẩm, người dùng thường bỏ dở ở bước nào và những thay đổi nào giúp biểu mẫu dễ sử dụng hơn. Các số liệu này có ích để cải thiện dịch vụ. Tuy nhiên, việc đo lường có thể tạo ra chuỗi sự kiện liên kết với từng người: trang đã xem, thời điểm, nút đã nhấn, thiết bị, địa chỉ mạng, mã khách hàng và đôi khi cả thông tin trong URL hoặc biểu mẫu.

**Analytics first-party** thường mô tả hoạt động phân tích trong mối quan hệ trực tiếp giữa người dùng và đơn vị cung cấp website/ứng dụng, do đơn vị đó xác định mục đích và kiểm soát việc thu thập, sử dụng dữ liệu. **Analytics third-party** thường đề cập việc sử dụng dịch vụ hoặc bên ngoài có thể nhận, xử lý, phân tích dữ liệu; mức độ kiểm soát và mục đích riêng của bên đó phụ thuộc vai trò thực tế và hợp đồng. Trong kỹ thuật web, từ *first-party/third-party* cũng được dùng để nói về **site, cookie, script và yêu cầu mạng**. Hai cách dùng này liên quan nhưng **không đồng nhất**.

Một công cụ analytics có thể tạo cookie first-party trên miền website nhưng vẫn chuyển dữ liệu cho nhà cung cấp ngoài. Ngược lại, doanh nghiệp có thể tự xử lý số liệu tổng hợp trên hệ thống của mình mà không dùng cookie hoặc mã định danh theo dõi. Vì vậy, không thể kết luận một giải pháp “bảo vệ quyền riêng tư” chỉ dựa vào tên loại cookie.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, việc lựa chọn analytics phải gắn với mục đích rõ ràng, thu thập tối thiểu, thông báo minh bạch, Privacy by Design, quyền của chủ thể dữ liệu, quản lý chia sẻ, lưu giữ/xóa và đánh giá tác động khi có rủi ro cao.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích first-party và third-party ở **góc độ tổ chức** và **góc độ kỹ thuật trình duyệt**.
- Nhận diện luồng dữ liệu đi từ website/ứng dụng tới công cụ analytics và đối tác.
- Phân tích rủi ro về định danh, kết hợp dữ liệu, theo dõi chéo ngữ cảnh và mất kiểm soát khi chia sẻ.
- Chọn phương án đo lường phù hợp với mục đích: tổng hợp tại nguồn, sự kiện hạn chế, nhà cung cấp ngoài hoặc kết hợp có kiểm soát.
- Thiết kế lựa chọn quyền riêng tư, quản lý đồng ý khi cần, tối thiểu hóa dữ liệu, thời hạn lưu và cơ chế xử lý yêu cầu của người dùng.

## 2. First-party và third-party: hai trục phân biệt

### 2.1. Trục quan hệ xử lý dữ liệu

Giả sử người dùng mở website **shop.example**, do Công ty A vận hành:

| Tình huống | Ai vận hành/nhận dữ liệu? | Cần hiểu thế nào? |
| --- | --- | --- |
| A đếm tổng lượt mở trang trên máy chủ của A | A thu thập, A xử lý | Phân tích nội bộ first-party; vẫn có nghĩa vụ về dữ liệu cá nhân nếu bản ghi có thể nhận diện người |
| A dùng dịch vụ SaaS của B để phân tích lượt xem | B nhận dữ liệu từ website A | Có bên thứ ba tham gia xử lý; B có thể là bên xử lý dữ liệu thay A hoặc có vai trò/mục đích khác theo thực tế |
| A gửi sự kiện từ máy chủ A tới B | A thu thập trước, B nhận sau | Luồng dữ liệu có bên thứ ba dù trình duyệt chỉ thấy yêu cầu tới máy chủ A |
| A nhúng script của B vào trang A | Mã của B chạy trong trang A, có thể quan sát hành vi và gửi dữ liệu | Kiểm tra kỹ quyền truy cập DOM, phạm vi dữ liệu, mục đích, cấu hình và đường truyền tới B |
| A dùng dịch vụ lưu trữ của B nhưng chỉ nhận các bản thống kê đã khử định danh đầy đủ | B tham gia cung cấp hạ tầng, tính chất dữ liệu tùy thiết kế | Cần xem bản dữ liệu B thực sự được tiếp cận, hợp đồng và biện pháp kiểm soát; không suy đoán chỉ từ tên dịch vụ |

Trong pháp lý bảo vệ dữ liệu, cần phân biệt **bên quyết định mục đích/phương tiện**, **bên xử lý theo chỉ dẫn** và những bên có thể sử dụng dữ liệu cho mục đích riêng. Việc một nhà cung cấp là “third-party analytics” trong ngôn ngữ kỹ thuật không tự động nói lên vai trò pháp lý chính xác của họ. Vai trò phải được xác định theo hoạt động thực tế, hợp đồng, cách cấu hình và quy định áp dụng.

### 2.2. Trục trình duyệt: cookie, site và request

**First-party cookie** thường là cookie gắn với site người dùng đang truy cập theo quy tắc của trình duyệt. **Third-party cookie** là cookie trong ngữ cảnh site bên ngoài được nhúng, tùy cơ chế nhận diện site và chính sách trình duyệt. Cookie chỉ là **một** phương tiện lưu trạng thái, không phải bản thân hoạt động analytics.

Ví dụ khi đang ở trang shop.example:

1. Website đặt cookie đo lường trên shop.example rồi JavaScript gửi mã cookie cho máy chủ của nhà cung cấp B: cookie có thể là first-party, **nhưng dữ liệu vẫn được chia sẻ tới B**.
2. Trang tải ảnh pixel từ metrics.example-vendor và gửi thông tin request: không cần third-party cookie vẫn có thể truyền địa chỉ IP, user-agent và thông tin referer theo chính sách trình duyệt.
3. A tạo endpoint metrics.shop.example trỏ tới hệ thống của B qua proxy hoặc cấu hình DNS: địa chỉ trông như first-party không chứng minh B không nhận dữ liệu.
4. A tự đếm số lần vào trang theo nhóm, không dùng cookie và không thiết lập mã định danh bền vững: có thể giảm khả năng theo dõi ở cấp cá nhân, nhưng vẫn cần xem log máy chủ và dữ liệu phụ trợ.

Các trình duyệt có cơ chế hạn chế hoặc phân vùng cookie bên thứ ba, giới hạn theo dõi và kiểm soát truy cập. **Không được coi việc chặn third-party cookie là đồng nghĩa với chặn mọi hình thức tracking**: còn có request trực tiếp, SDK, pixel, định danh đăng nhập, lưu trữ trong trình duyệt, nhận dạng thiết bị hoặc truyền sự kiện phía server.

## 3. So sánh khả năng và rủi ro theo kiến trúc

| Tiêu chí | Analytics nội bộ first-party | Analytics sử dụng nhà cung cấp ngoài |
| --- | --- | --- |
| Mục tiêu triển khai | Đo lường phục vụ sản phẩm của chính đơn vị vận hành | Sử dụng nền tảng bên ngoài để thống kê, phân tích và vận hành |
| Kiểm soát schema | Có thể kiểm soát trực tiếp nếu tự xây dựng | Phụ thuộc cấu hình, SDK và hợp đồng; cần kiểm tra sự kiện tự động thu thập |
| Đường đi dữ liệu | Trình duyệt → hạ tầng của đơn vị vận hành | Có thể trình duyệt → nhà cung cấp, hoặc trình duyệt → máy chủ đơn vị vận hành → nhà cung cấp |
| Khả năng tối thiểu hóa | Có thể tự giới hạn ở số đếm tổng hợp | Có thể cấu hình tối thiểu nhưng phải kiểm tra dữ liệu SDK/pixel thực sự gửi đi |
| Nguy cơ kết hợp chéo ngữ cảnh | Giảm khi chỉ xử lý nội bộ, tránh định danh bền vững | Cần đánh giá khả năng nhà cung cấp kết hợp dữ liệu từ nguồn khác và điều kiện cấm/hạn chế |
| Quản lý vòng đời | Đơn vị vận hành chủ động thiết kế xóa và lưu | Phải phối hợp thời hạn, xóa, bản sao và yêu cầu quyền với nhà cung cấp |
| Chi phí và năng lực | Cần tự vận hành, bảo trì và phân tích | Thường có sẵn báo cáo, hỗ trợ, SDK và tích hợp; đổi lại cần quản trị nhà cung cấp |
| Nghĩa vụ quyền riêng tư | Vẫn áp dụng nếu xử lý dữ liệu cá nhân | Vẫn áp dụng, đồng thời cần quản lý chia sẻ và vai trò xử lý của bên ngoài |

**Nhận xét:** first-party không mặc nhiên ít rủi ro nếu hệ thống tự xây dựng vẫn ghi toàn bộ URL, IP, ID tài khoản và sự kiện hành vi trong thời gian dài. Một dịch vụ ngoài được cấu hình giới hạn, có thỏa thuận phù hợp và cơ chế xóa rõ ràng cũng có thể đáp ứng nhu cầu hợp lệ. Quyết định phải dựa trên **luồng dữ liệu thực tế**, không dựa trên nhãn tiếp thị “privacy-friendly”, “cookie-free” hoặc “first-party”.

## 4. Nhìn thấy dữ liệu đi qua những đâu

### 4.1. Analytics nội bộ, tối thiểu hóa từ điểm thu thập

~~~mermaid
flowchart LR
    U[Người dùng] --> W[Website/ứng dụng]
    W --> E[Endpoint đo lường của tổ chức]
    E --> V[Lọc, kiểm tra allowlist]
    V --> A[Bộ đếm/tổng hợp]
    A --> R[Báo cáo nội bộ]
    E -.-> L[Nhật ký vận hành có giới hạn]
~~~

Ví dụ, chỉ cần đếm số lần mở trang định giá mỗi ngày. Máy chủ có thể nhận một sự kiện "pricing_view", tăng bộ đếm theo ngày rồi loại bỏ dữ liệu request không cần thiết. Không cần cấp mã định danh lâu dài cho người dùng để giải bài toán tổng lượt xem; cũng không nhất thiết phải lưu một bản ghi sự kiện gắn với cá nhân.

Nhưng nếu máy chủ mặc định ghi đầy đủ IP, URL, user-agent vào access log, vẫn có dữ liệu cần bảo vệ. Thiết kế endpoint chỉ là một phần; phải kiểm tra lớp proxy, CDN, hệ thống lỗi, APM và bản sao dữ liệu.

### 4.2. Analytics từ nhà cung cấp ngoài

~~~mermaid
flowchart LR
    U[Người dùng] --> W[Website/ứng dụng của A]
    W --> T[Script/SDK analytics]
    T --> P[Hạ tầng phân tích của B]
    P --> D[Báo cáo cho A]
    W -.-> S[Máy chủ A]
    S -. có thể gửi sự kiện .-> P
~~~

Các đường cần kiểm tra gồm:

- Script nào được tải, từ domain nào, và có gửi sự kiện ngay khi tải không.
- Dữ liệu tự động thu thập: page view, URL đầy đủ, referer, tên trang, click, scroll, biểu mẫu, thông tin thiết bị, thông số quảng cáo.
- Cookies/ID được tạo, mục đích, hạn dùng và khả năng liên kết giữa các phiên hoặc nhiều dịch vụ.
- Trình duyệt có kết nối thẳng tới B không; máy chủ A có gửi bổ sung các sự kiện gắn với ID tài khoản hay không.
- B có nhà thầu phụ, dịch vụ quảng cáo, tính năng chia sẻ dữ liệu hoặc cơ chế dùng dữ liệu để cải tiến sản phẩm hay mục đích khác không.
- Số liệu thô và dữ liệu đã tổng hợp được lưu bao lâu, có thể xuất, xóa và giới hạn quyền truy cập thế nào.

Một SDK chạy trong trang được phục vụ bởi website thường có thể đọc DOM và nội dung không được bảo vệ phù hợp bởi cơ chế trình duyệt. Thuộc tính **HttpOnly** giúp JavaScript không đọc trực tiếp cookie tương ứng, nhưng không thay thế việc kiểm soát dữ liệu DOM, API, sự kiện và request được gửi đi. Chỉ nạp SDK tin cậy, giới hạn tính năng, kiểm tra phiên bản và xác minh đường truyền thực tế.

## 5. Nguyên tắc chọn chỉ số trước khi chọn công cụ

Một cách làm theo **Privacy by Design** là bắt đầu từ câu hỏi sản phẩm, sau đó mới xác định dữ liệu tối thiểu để trả lời:

| Câu hỏi sản phẩm | Dữ liệu tối thiểu có thể đủ | Dữ liệu thường không cần cho câu hỏi đó |
| --- | --- | --- |
| Trang hướng dẫn có bao nhiêu lượt xem? | Số lượt xem theo ngày/trang | Tên, email, IP lưu dài hạn, ID người dùng xuyên phiên |
| Người dùng bỏ dở bước đăng ký nào? | Số lượt hoàn thành từng bước theo nhóm hoặc phiên ngắn hạn khi cần | Nội dung người dùng nhập trong biểu mẫu, mật khẩu, toàn bộ lịch sử duyệt web |
| Phiên bản A hay B có tỷ lệ hoàn thành cao hơn? | Nhóm thử nghiệm và số lần chuyển đổi; mẫu thống kê đủ lớn | Danh tính thực của từng người nếu không cần |
| Tính năng nào được sử dụng nhiều? | Sự kiện allowlist theo tính năng và khoảng thời gian | Tên tài liệu nhạy cảm, nội dung tin nhắn, dữ liệu của người khác |
| Có lỗi sau khi phát hành phiên bản mới? | Mã lỗi, phiên bản ứng dụng, loại thao tác, số lần lỗi | Request body, token, dữ liệu cá nhân đầy đủ, ảnh chụp màn hình có thông tin nhạy cảm |

Phân biệt **đo lường tổng hợp** với **phân tích hành trình cá nhân**. Muốn tính tỷ lệ chuyển đổi qua nhiều bước có thể cần liên kết các sự kiện trong một phạm vi, nhưng đó phải là một quyết định có mục đích. Ưu tiên phạm vi liên kết ngắn hoặc thống kê theo bước nếu đủ, thay vì mặc định tạo lịch sử chi tiết gắn với ID bền vững.

Các cách giảm rủi ro thường áp dụng được:

1. Dùng danh sách sự kiện cho phép (allowlist) thay vì gửi mọi tương tác.
2. Chuẩn hóa URL thành tên tuyến như "/products/:id" để tránh lộ mã hồ sơ, email trong query string hoặc thông tin tìm kiếm.
3. Tránh gửi tên người, email, số điện thoại, mã giấy tờ, giá trị form, token, thông điệp cá nhân, dữ liệu sức khỏe và thông tin thanh toán.
4. Giảm độ chi tiết thời gian/địa lý, giới hạn số chiều báo cáo và gộp nhóm khi có nguy cơ tái nhận diện.
5. Xóa sự kiện thô theo hạn; chỉ giữ số liệu tổng hợp phù hợp mục đích, sau khi đánh giá khả năng tái nhận diện từ nhóm quá nhỏ.
6. Tách hoàn toàn mục đích analytics khỏi quảng cáo, cá nhân hóa hoặc theo dõi đa website nếu không có cơ sở và lựa chọn tương ứng.

Ngay cả khi đã bỏ email và dùng ID ngẫu nhiên, chuỗi thao tác duy nhất vẫn có thể liên kết với một người. **Pseudonymization giảm rủi ro nhưng không mặc nhiên biến dữ liệu thành anonymous**.

## 6. Cookie, tracking và lựa chọn của người dùng

### 6.1. Phân loại theo mục đích

Một số hoạt động như duy trì phiên đăng nhập hoặc lưu lựa chọn giỏ hàng có thể cần cho chức năng người dùng yêu cầu. Hoạt động đo lường lượt truy cập, phân tích hành vi, cá nhân hóa hoặc quảng cáo có mục đích khác và cần được đánh giá riêng.

| Nhóm | Ví dụ | Câu hỏi phải trả lời |
| --- | --- | --- |
| Chức năng cần thiết | Cookie phiên, lưu trạng thái bảo mật | Thực sự cần để cung cấp dịch vụ người dùng yêu cầu hay không? Có cách ít dữ liệu hơn không? |
| Analytics sản phẩm | Đếm lượt xem, sự kiện hoàn thành | Dữ liệu có nhận diện được người không? Phải xin đồng ý theo quy định áp dụng hay có cơ sở khác phù hợp? |
| Cá nhân hóa | Ghi nhận sở thích xuyên phiên | Người dùng đã được thông báo rõ, có cơ sở và quyền lựa chọn phù hợp chưa? |
| Marketing/đo lường quảng cáo | Pixel chuyển đổi, nhận diện lượt nhấp quảng cáo | Có chia sẻ tới mạng quảng cáo, liên kết chéo ngữ cảnh và yêu cầu riêng về đồng ý không? |

Không có quy tắc toàn cầu rằng cứ gọi là “first-party” hoặc “cookieless” thì được miễn yêu cầu đồng ý. Tùy nơi áp dụng, mục đích, loại truy cập/ghi dữ liệu trên thiết bị, khả năng nhận diện và vai trò các bên, yêu cầu về sự đồng ý và cơ sở xử lý có thể khác nhau. Nhóm pháp chế và bảo vệ dữ liệu cần xác định quy tắc cụ thể trước khi triển khai.

### 6.2. Quy tắc vận hành khi hoạt động cần đồng ý

Nếu một loại analytics cần đồng ý trước khi kích hoạt, thiết kế cần:

- **Không nạp script, gọi pixel hoặc phát sự kiện** liên quan trước khi có lựa chọn đồng ý hợp lệ. Nhiều SDK gửi request ngay lúc tải, dù chưa gọi hàm track.
- Trình bày ngắn gọn **mục đích, loại dữ liệu, bên nhận, thời hạn và cách thay đổi lựa chọn**; không gộp đo lường sản phẩm và quảng cáo nếu chúng cần các quyết định riêng.
- Cho phép từ chối và rút lại theo cách rõ ràng, dễ thao tác; tránh gây nhầm lẫn bằng nút bấm hoặc màu sắc.
- Tôn trọng tín hiệu đồng ý trên mọi điểm phát sự kiện: trình duyệt, máy chủ, ứng dụng di động, kết nối CRM và công cụ chuyển đổi quảng cáo.
- Khi người dùng rút lại, chặn thu thập về sau, xử lý cookie/ID có liên quan, và đánh giá yêu cầu xóa dữ liệu đã thu thập theo căn cứ áp dụng.
- Lưu chứng cứ lựa chọn ở mức tối thiểu cần thiết, với thời hạn riêng; không biến bản ghi đồng ý thành hệ thống theo dõi hành vi.

Nếu người dùng chưa chọn, trạng thái cần được xử lý rõ ràng; không diễn giải sự im lặng như một lựa chọn tích cực khi luật hoặc chính sách yêu cầu đồng ý rõ ràng.

## 7. Thiết kế kỹ thuật: first-party analytics tối thiểu

### 7.1. Schema sự kiện giới hạn

Ví dụ nhóm sản phẩm chỉ cần đo số lượt vào các trang công khai:

~~~json
{
  "eventType": "page_view",
  "route": "/pricing",
  "experiment": "layout-b"
}
~~~

Trong trường hợp này, tránh đưa vào payload IP, email, userId hoặc raw URL. Điều đó **không có nghĩa** request mạng không mang theo địa chỉ IP hoặc thông tin kết nối; máy chủ, reverse proxy và CDN cần được cấu hình để chỉ lưu những gì thật sự cần.

Ví dụ TypeScript phía server:

~~~ts
type EventType = "page_view" | "signup_step_complete";
type AllowedRoute = "/pricing" | "/help" | "/signup";

const allowedEvents = new Set<EventType>([
  "page_view",
  "signup_step_complete"
]);
const allowedRoutes = new Set<AllowedRoute>([
  "/pricing",
  "/help",
  "/signup"
]);

type AnalyticsInput = {
  eventType?: unknown;
  route?: unknown;
  experiment?: unknown;
};

async function recordAnonymousAggregate(input: AnalyticsInput) {
  if (
    typeof input.eventType !== "string" ||
    !allowedEvents.has(input.eventType as EventType) ||
    typeof input.route !== "string" ||
    !allowedRoutes.has(input.route as AllowedRoute)
  ) {
    throw new Error("Unsupported analytics event");
  }

  const experiment =
    input.experiment === "layout-a" || input.experiment === "layout-b"
      ? input.experiment
      : "none";

  // Bộ đếm tổng hợp, không lưu request body, session hay ID cá nhân.
  // Giới hạn kích thước/lưu lượng ở tầng nhận để chống lạm dụng.
  const day = new Date().toISOString().slice(0, 10);
  await aggregateCounter.increment({
    day,
    eventType: input.eventType as EventType,
    route: input.route as AllowedRoute,
    experiment
  });
}
~~~

Đây là ví dụ khái niệm; \`aggregateCounter\` cần được triển khai an toàn, có giới hạn tốc độ và kiểm soát độ tin cậy của số liệu. Endpoint HTTP vẫn cần xác thực khi dữ liệu chỉ dành cho người dùng đăng nhập, kiểm soát CSRF khi phù hợp và quyết định xem đo lường này có phải chịu lựa chọn quyền riêng tư hay không. Không dùng tên hàm \`recordAnonymousAggregate\` để khẳng định toàn bộ hệ thống đã ẩn danh nếu access log hoặc hệ thống giám sát vẫn lưu dữ liệu nhận diện.

### 7.2. Chỉ thu thập trong phạm vi được phép

Ví dụ mã phía client cho sự kiện được phép ghi theo chính sách đã đánh giá:

~~~ts
type EventName = "page_view" | "signup_step_complete";

async function sendProductMetric(
  eventType: EventName,
  route: "/pricing" | "/help" | "/signup",
  analyticsAllowed: boolean
) {
  // analyticsAllowed phải phản ánh quyết định có hiệu lực của người dùng
  // khi chính sách yêu cầu đồng ý; server cũng phải tôn trọng trạng thái đó.
  if (!analyticsAllowed) return;

  await fetch("/api/metrics/product", {
    method: "POST",
    credentials: "omit",
    cache: "no-store",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ eventType, route })
  });
}
~~~

Không được chỉ dựa vào kiểm tra \`analyticsAllowed\` trên client để bảo đảm tuân thủ: request có thể được gọi trực tiếp hoặc phát ra từ dịch vụ khác. Nếu hệ thống cần một bản ghi sự đồng ý để chặn ở server, phải dùng cơ chế liên kết phù hợp và giới hạn dữ liệu. Nếu chỉ làm đo lường tổng hợp không cần nhận dạng, không nên tự tạo ID bền vững chỉ để “kiểm chứng” chức năng analytics.

## 8. Tích hợp third-party analytics có kiểm soát

Một tích hợp bên ngoài nên được đánh giá theo cả **cách nạp SDK** và **quan hệ chia sẻ dữ liệu**.

### 8.1. Nạp script theo lựa chọn

Ví dụ minh họa cho trường hợp chính sách yêu cầu đồng ý trước khi dùng SDK:

~~~ts
const analyticsScriptUrl = "https://metrics-vendor.example/sdk.js";

function enableVendorAnalytics(analyticsConsentGranted: boolean) {
  if (!analyticsConsentGranted) return;

  const existing = document.querySelector(
    'script[data-purpose="product-analytics"]'
  );
  if (existing) return;

  const script = document.createElement("script");
  script.src = analyticsScriptUrl;
  script.async = true;
  script.dataset.purpose = "product-analytics";
  script.referrerPolicy = "strict-origin-when-cross-origin";
  document.head.appendChild(script);
}
~~~

Đoạn code trên chỉ minh họa **chặn tải SDK khi chưa được phép**. Trong ứng dụng thật, phần quản lý consent cần chạy trước các thẻ analytics và tag manager khác; kiểm tra SDK có tự gửi sự kiện khi tải, cấu hình ẩn các trường nhạy cảm, thiết lập chính sách an ninh như CSP phù hợp, và xác minh mọi request thực tế. Cấu hình \`referrerPolicy\` chỉ giảm một nguồn thông tin; nó không hạn chế các dữ liệu mà chính SDK chủ động đọc hoặc gửi.

Khi rút lại đồng ý, **xóa thẻ \`script\` khỏi DOM không đủ** để dừng SDK đã thực thi. Phải gọi cơ chế opt-out/disable của nhà cung cấp nếu có, ngừng gửi mọi sự kiện ở các đường client/server, xử lý identifier và cookie được tạo, đồng bộ lựa chọn và đánh giá xóa dữ liệu đã nhận. Nếu SDK không thể dừng một cách đáng tin cậy sau khi tải, nên thiết kế chuyển trang/tải lại trong trạng thái bị chặn hoặc chọn phương án kỹ thuật khác.

### 8.2. Server-side tagging không tự động biến dữ liệu thành first-party

Một số kiến trúc gửi sự kiện từ trình duyệt đến endpoint của A, sau đó máy chủ A chuyển tiếp dữ liệu tới B:

~~~mermaid
flowchart LR
    C[Client] -->|Sự kiện tối thiểu| A[Endpoint của A]
    A --> F[Lọc PII + kiểm tra mục đích/consent]
    F -->|Chỉ khi hợp lệ| B[Nhà cung cấp B]
    F -->|Không hợp lệ| X[Hủy sự kiện]
~~~

Kiến trúc này cho phép A giới hạn thuộc tính và kiểm soát một số đường dữ liệu trước khi chia sẻ, nhưng vẫn là **chia sẻ cho bên ngoài** nếu B nhận được sự kiện. Không được dùng tên miền first-party, CNAME hoặc proxy để né yêu cầu minh bạch hay quyết định của người dùng. Cũng cần tránh âm thầm đưa định danh ở hệ thống CRM, email hay số điện thoại băm vào sự kiện khi người dùng chưa được thông báo và chưa có cơ sở xử lý thích hợp.

## 9. Trường hợp thường gặp và cách xử lý

### 9.1. Công cụ báo cáo nhận URL đầy đủ

Đường dẫn \`/customers/12345/medical-result?email=a@example.com\` có thể chứa dữ liệu cá nhân hoặc nhạy cảm trong cả path và query. Một SDK tự động gửi \`page_location\` sẽ làm lộ thông tin đó cho bên nhận.

Giải pháp: chuẩn hóa route thành \`/customers/:id/medical-result\` hoặc một nhãn sự kiện khái quát hơn, không chuyển query string chứa dữ liệu cá nhân, ngăn ghi tên trang có nội dung nhạy cảm và kiểm tra cả referer. Cân nhắc **không thu thập analytics** ở các màn hình đặc biệt nhạy cảm nếu không thật sự cần.

### 9.2. Công cụ “session replay” ghi biểu mẫu

Ghi lại phiên tương tác dưới dạng video/DOM có thể giúp tìm lỗi UX, nhưng cũng có thể ghi văn bản được gõ, thông tin thanh toán, tin nhắn riêng hoặc thao tác nhạy cảm.

Nếu có mục đích phù hợp, cần đánh giá riêng, tắt các chế độ thu thập quá rộng, loại trừ vùng nhạy cảm từ nguồn, kiểm tra tính năng mask của SDK và giới hạn người xem. Với những bề mặt rủi ro cao, nên ưu tiên số liệu tổng hợp hoặc nghiên cứu người dùng có kiểm soát thay cho ghi lại phiên hàng loạt.

### 9.3. Third-party cookie bị chặn nhưng dữ liệu vẫn xuất hiện

Không có cookie bên thứ ba trong Developer Tools không chứng minh không có tracking. Pixel vẫn có thể gửi request, SDK vẫn có thể dùng lưu trữ khác, hoặc sự kiện được máy chủ chuyển tiếp. Cần kiểm tra toàn bộ request, response, storage, batch job và tích hợp server-side, không chỉ mục Cookies.

### 9.4. Analytics được gắn từ nhiều đường

Website có thể vừa cài SDK trực tiếp, vừa đưa SDK vào tag manager, vừa gửi conversion event từ server. Nếu không có sơ đồ luồng và kiểm soát tập trung, một lần click có thể bị ghi nhiều lần, hoặc việc rút lại consent chỉ ngăn được một đường.

Giải pháp: lập bản đồ các nguồn sự kiện, khai báo rõ người sở hữu từng tích hợp, dùng mã sự kiện kiểm soát trùng lặp khi cần và kiểm thử mọi đường phát cùng một mục đích.

## 10. Quản lý nhà cung cấp và toàn bộ vòng đời dữ liệu

Khi analytics có bên ngoài tham gia, không chỉ đánh giá dashboard. Cần xem:

1. **Mục đích và vai trò:** bên nào quyết định mục đích và phương tiện xử lý; bên nào chỉ xử lý theo chỉ dẫn; có dùng dữ liệu cho mục đích riêng hoặc kết hợp dữ liệu với các khách hàng khác không.
2. **Minh bạch và lựa chọn:** nội dung thông báo, các quyền và cơ chế rút lại/đổi lựa chọn của người dùng; trách nhiệm xử lý yêu cầu của chủ thể dữ liệu.
3. **Hợp đồng và chia sẻ:** thỏa thuận xử lý dữ liệu phù hợp, nhà thầu phụ, nơi lưu/chuyển dữ liệu, giới hạn sử dụng và các nghĩa vụ pháp lý áp dụng.
4. **Bảo mật:** quyền truy cập, xác thực, mã hóa, nhật ký truy cập của người quản trị, hạn chế xuất dữ liệu, xử lý sự cố.
5. **Data minimization:** danh sách sự kiện cho phép, trường chặn, cấu hình tự động thu thập, masking dữ liệu nhạy cảm và kiểm tra thực tế.
6. **Retention và xóa:** thời hạn cho sự kiện thô, chỉ số tổng hợp, ID/cookie, bản xuất, cache và bản sao; khả năng xóa theo yêu cầu và khi chấm dứt hợp đồng.
7. **Đánh giá rủi ro:** nguy cơ tái nhận diện, theo dõi chéo trang/dịch vụ, suy luận dữ liệu nhạy cảm, quy mô và số lượng cá nhân bị ảnh hưởng; thực hiện đánh giá tác động quyền riêng tư khi cần.

### Ví dụ bảng chính sách minh họa

| Dữ liệu | Mục đích | Gợi ý thời hạn *giả định* | Sau thời hạn |
| --- | --- | --- | --- |
| Sự kiện thô \`page_view\` được phép thu thập | Tổng hợp báo cáo lượt xem | 30 ngày | Xóa sự kiện thô, chỉ giữ nhóm thống kê đủ lớn |
| Sự kiện chuyển đổi gắn với phiên ngắn hạn | Đo tỷ lệ hoàn thành | 60 ngày | Hủy liên kết theo phiên và xóa dữ liệu chi tiết |
| Bộ đếm theo ngày/trang | Xem xu hướng sản phẩm | 12 tháng nếu thật sự cần | Đánh giá lại giá trị thống kê, mức độ nhận diện; xóa khi hết mục đích |
| Bản ghi lựa chọn quyền riêng tư | Chứng minh và thực thi lựa chọn | Theo nghĩa vụ đã được phê duyệt | Xóa/giảm chi tiết khi không còn cần |
| Log vận hành SDK, proxy, API | Chẩn đoán và bảo mật | Theo chính sách nhật ký riêng | Xóa từ các kho, chỉ mục và bản sao được quản lý |

Không dùng các thời hạn minh họa ở trên như chuẩn pháp lý. Chính sách thực tế cần có căn cứ, người phê duyệt, nơi lưu và cơ chế thực thi tương ứng. Xóa một bảng dữ liệu trên dashboard chưa chứng minh dữ liệu đã được xóa khỏi export, API, backup hoặc hệ thống của nhà cung cấp.

### Vòng đời của một sự kiện analytics

~~~mermaid
flowchart TD
    A[Định nghĩa câu hỏi và mục đích] --> B[Chọn chỉ số tối thiểu]
    B --> C[Kiểm tra quyền riêng tư và lựa chọn]
    C -->|Được phép| D[Thu thập với schema hạn chế]
    C -->|Không được phép| X[Không thu thập]
    D --> E[Kiểm tra dữ liệu trước khi xử lý/chia sẻ]
    E --> F[Phân tích và tổng hợp]
    F --> G[Truy cập báo cáo có phân quyền]
    G --> H{Đến hạn hoặc có yêu cầu hợp lệ?}
    H -->|Chưa| G
    H -->|Có| I[Xóa hoặc xử lý theo nghĩa vụ]
    I --> J[Đối soát kho chính, bên nhận và bản sao]
~~~

## 11. Tình huống thực hành: website đăng ký dịch vụ

**Bối cảnh:** một trang đăng ký có 4 bước. Nhóm sản phẩm muốn biết người dùng thường dừng ở bước nào. Trang đang dùng một tag manager của nhà cung cấp ngoài, hai công cụ analytics và một pixel đo lường quảng cáo.

**Hiện trạng:**

- Mỗi khi vào trang, mọi SDK đều được tải trước khi người dùng chọn mục đích analytics.
- URL chứa mã email xác minh; công cụ analytics ghi toàn bộ URL.
- Trình quản lý thẻ gửi sự kiện click tới hai nền tảng, một trong số đó sử dụng cho quảng cáo.
- Khi người dùng tắt analytics, giao diện ngừng hiển thị báo cáo cá nhân nhưng SDK vẫn gửi sự kiện.
- Tổ chức chưa biết sự kiện thô được lưu ở đâu và bao lâu.

**Giải pháp đề xuất theo từng quyết định:**

1. Định nghĩa mục tiêu tối thiểu: số người đi tới từng bước, số người hoàn thành, lỗi theo loại bước; không cần lưu nội dung biểu mẫu.
2. Thiết kế schema \`signup_step_view\` và \`signup_step_complete\` với trường \`step\` chỉ nhận giá trị 1–4; không gửi email, mã xác minh, raw URL hay ID hồ sơ.
3. Ưu tiên phương án đếm tổng hợp first-party nếu đủ trả lời câu hỏi. Nếu cần theo dõi tỷ lệ chuyển đổi theo phiên, dùng phạm vi liên kết hẹp và thời hạn ngắn đã được đánh giá.
4. Phân loại riêng công cụ analytics và pixel quảng cáo theo mục đích. Không tải hoặc kích hoạt tác vụ cần đồng ý khi chưa có sự đồng ý phù hợp.
5. Xác minh trên Network và máy chủ mọi đường gửi sự kiện, bao gồm tag manager, proxy và job server-side; thử từ chối, chấp thuận, rồi rút lại.
6. Rà soát hợp đồng, bên nhận, thời hạn lưu, khả năng xóa và trách nhiệm giải quyết quyền của người dùng.
7. Kiểm tra chỉ số trước/sau để bảo đảm phương án ít dữ liệu vẫn cho phép trả lời câu hỏi nghiệp vụ; tránh thu thêm trường không cần thiết vì lý do “phòng khi dùng đến”.

**Câu hỏi tự suy ngẫm:**

- Cookie được đặt trên domain của chính website nhưng dữ liệu gửi tới nhà cung cấp quảng cáo: đó có thật sự là hoạt động phân tích nội bộ không?
- Một giải pháp “không dùng cookie” vẫn thu IP, user-agent và một fingerprint bền vững: có thể mặc nhiên gọi là ẩn danh không?
- Nếu mục tiêu chỉ là so sánh hai phiên bản biểu mẫu, bạn cần bao nhiêu thông tin về từng cá nhân?
- Khi người dùng rút lại lựa chọn, còn những đường nào có thể tiếp tục gửi dữ liệu dù popup đã đóng?

## 12. Checklist triển khai và kiểm thử

| Kiểm tra | Điều kiện đạt |
| --- | --- |
| Mục đích | Từng công cụ và từng event có mục đích rõ ràng, liên hệ trực tiếp với chỉ số cần đo |
| Kiểm kê | Có sơ đồ script, pixel, SDK, tag manager, proxy, server-to-server và bên nhận |
| Phân loại | Phân biệt quan hệ first-party/third-party, cookie và vai trò pháp lý theo hoạt động thực tế |
| Tối thiểu hóa | Không gửi PII trong URL, tên trang, property, biểu mẫu, payload lỗi hoặc dữ liệu tự động thu thập |
| Đồng ý/lựa chọn | Nếu cần đồng ý: không có request trước khi được phép; từ chối, đồng ý và rút lại đều được thực thi nhất quán |
| Server-side | Endpoint trung gian có kiểm tra, lọc và chặn trước khi gửi cho nhà cung cấp; không coi proxy là miễn trừ |
| Bảo mật | SDK, quyền truy cập dashboard và các quyền xuất dữ liệu được kiểm soát; không đưa token bí mật vào client |
| Lưu giữ | Có hạn lưu và cơ chế xóa cho dữ liệu thô, dữ liệu tổng hợp có thể nhận diện, export, cookie/ID và bản sao |
| Quyền chủ thể dữ liệu | Có quy trình nhận diện phạm vi, phản hồi và phối hợp nhà cung cấp để xử lý yêu cầu hợp lệ |
| Đánh giá tác động | Rủi ro liên kết chéo ngữ cảnh, tái nhận diện và dữ liệu nhạy cảm được xem xét trước triển khai |
| Kiểm thử | Dùng Developer Tools/network capture và log máy chủ để kiểm tra dữ liệu thực tế trong mọi trạng thái consent |
| Giám sát | Cảnh báo khi xuất hiện event/field/domain lạ; định kỳ rà soát việc thay đổi SDK và nhà cung cấp |

### Gợi ý bài kiểm thử trên môi trường giả lập

1. Xóa dữ liệu site của trình duyệt thử nghiệm, mở trang ở chế độ chưa chọn analytics. Kiểm tra Network, Storage và log server để xác định có kết nối bất hợp lệ tới công cụ đo lường hay không.
2. Chọn **Từ chối** analytics, chuyển các trang, đi qua biểu mẫu và bảo đảm những tính năng đo lường cần đồng ý không gửi sự kiện.
3. Chọn **Đồng ý**, thực hiện một thao tác có trong allowlist; kiểm tra dữ liệu gửi đi chỉ gồm các trường dự kiến và không chứa email, token hoặc URL nhạy cảm.
4. **Rút lại** đồng ý, thực hiện lại thao tác và xác minh không còn phát sự kiện; kiểm tra cookie/ID và xử lý dữ liệu đã thu theo chính sách.
5. Trực tiếp gọi endpoint server-to-server hoặc API nhận sự kiện bằng dữ liệu không hợp lệ để xác minh kiểm tra quyền, trạng thái lựa chọn, allowlist và rate limit.
6. Kiểm tra retention bằng dữ liệu thử nghiệm: sự kiện quá hạn được xóa trong kho chính và các hệ thống/bản xuất liên quan theo lịch.

## 13. Ghi nhớ

- **First-party/third-party là khái niệm nhiều lớp.** Cookie first-party không chứng minh dữ liệu chỉ được giữ nội bộ; server-side tagging cũng có thể tiếp tục chia sẻ dữ liệu cho bên ngoài.
- **Cookie-free không đồng nghĩa anonymous.** IP, user-agent, định danh đăng nhập, hành vi duy nhất hoặc thông tin kết hợp vẫn có thể dẫn đến nhận diện.
- **Đo đúng mục tiêu với ít dữ liệu nhất.** Ưu tiên số liệu tổng hợp, allowlist sự kiện, chuẩn hóa route và giới hạn thời gian liên kết dữ liệu.
- **Lựa chọn của người dùng phải được thực thi trên mọi đường thu thập.** Nạp SDK, pixel, client events và chuyển tiếp từ máy chủ đều cần tuân thủ mục đích và căn cứ tương ứng.
- **Privacy by Design xuyên suốt vòng đời:** minh bạch, giảm chia sẻ, kiểm soát nhà cung cấp, giới hạn quyền truy cập, retention, xóa và hỗ trợ quyền của chủ thể dữ liệu.
