# Thu thập lưu lượng từ bộ kiểm thử và hành trình trình duyệt

Một công cụ DAST không thể đánh giá những endpoint hoặc trạng thái ứng dụng mà nó chưa biết cách truy cập. Với ứng dụng có đăng nhập, giao diện SPA, API chỉ được gọi sau vài bước, phân quyền theo tenant hay chức năng ẩn sau feature flag, việc chạy một crawler từ trang chủ thường **không phản ánh toàn bộ bề mặt có thể kiểm thử**. Cách bổ sung hữu ích là đưa **hành trình thực của trình duyệt** và **các ca kiểm thử tự động** qua một điểm quan sát được kiểm soát, thu thập request/response, rồi dùng bằng chứng ấy để lập danh sách endpoint và điều kiện truy cập.

Bài thuộc chương **Khám phá bề mặt** của module **DEVSECOPS_SAST_DAST**. Trọng tâm là cách thu thập và kiểm chứng lưu lượng HTTP(S) do người dùng kiểm thử và test runner tạo ra, sử dụng **OWASP ZAP** làm proxy/điểm quan sát và **DevTools/HAR** làm nguồn đối chiếu. Sau đó, ta kết hợp bản đồ hành vi runtime với kết quả **Semgrep/CodeQL** để quyết định nơi cần kiểm thử DAST sâu hơn, giảm cảnh báo sai và đưa hoạt động khám phá vào CI/CD có kiểm soát.

> **Ranh giới an toàn:** các ví dụ chỉ dành cho ứng dụng, tài khoản và mạng **được phép kiểm thử**, tốt nhất là lab/staging có dữ liệu giả. Thu thập lưu lượng có thể nhìn thấy cookie phiên, access token, request body và dữ liệu cá nhân. Không ghi, chia sẻ hoặc tải nguyên HAR/proxy session chứa thông tin nhạy cảm lên nơi không được cấp quyền. Không biến việc “ghi nhận lưu lượng” thành active scan hoặc gửi payload tùy ý vào production.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao hành trình trình duyệt và test automation giúp khám phá **bề mặt ứng dụng đã chạy** mà crawler đơn thuần có thể bỏ sót.
2. Phân biệt **quan sát thụ động lưu lượng**, **proxy interception**, **replay có kiểm soát** và **active security scanning**.
3. Cấu hình một trình duyệt thử nghiệm hoặc **Playwright** dùng proxy ZAP để thu thập request/response theo kịch bản có xác thực.
4. Dùng **Browser DevTools/HAR** làm bằng chứng bổ sung; nêu rõ dữ liệu HAR có thể chứa và không thể chứng minh điều gì.
5. Lập ma trận **endpoint × phương thức × vai trò × trạng thái × hành vi mong đợi** cho ứng dụng có authentication/authorization.
6. Xác định khoảng trống do mock, cache, service worker, đường gọi API không qua proxy, lỗi TLS, proxy bypass hoặc phiên hết hạn.
7. Lưu thông tin thu thập dưới dạng có thể tái kiểm tra mà vẫn **loại bỏ secret và dữ liệu nhạy cảm**.
8. Đưa hoạt động khám phá vào CI/CD và liên kết các endpoint tìm thấy với finding SAST hoặc phép kiểm thử DAST được phép.

## 2. Thu thập lưu lượng giúp khám phá điều gì?

**Bề mặt tấn công** (*attack surface*) trong phạm vi bài này là tập những điểm vào và chức năng của ứng dụng đang chạy mà các chủ thể khác nhau có thể tương tác, cùng các ranh giới bảo mật mà dữ liệu đi qua. Nó không chỉ là danh sách URL: hai request cùng path nhưng khác phương thức, danh tính, tenant hoặc trạng thái có thể kích hoạt **hành vi bảo mật khác nhau**.

Ví dụ:

```text
GET  /api/orders                -> liệt kê đơn của người gọi
POST /api/orders                -> tạo đơn, có thay đổi trạng thái
GET  /api/orders/{id}           -> đọc đơn của một chủ thể
POST /api/orders/{id}/cancel    -> hủy đơn, cần quyền và trạng thái phù hợp
POST /api/payments/webhook      -> điểm vào server-to-server
GET  /api/admin/reports         -> chỉ dành cho vai trò được cấp phép
```

Chỉ mở trang `/orders` có thể kích hoạt `GET /api/orders`, nhưng **không chắc** sẽ gửi request hủy đơn, không tự khám phá webhook, và không bao phủ trang quản trị. Hành trình có chủ đích và các ca kiểm thử API sẽ giúp ghi nhận thêm những tương tác này.

### 2.1. Ba dạng bằng chứng cần phân biệt

| Loại | Ví dụ | Điều nó chứng minh | Điều nó **không** chứng minh |
| --- | --- | --- | --- |
| **Hành trình UI đã chạy** | Người dùng test đăng nhập, mở chi tiết, bấm nút xem đơn | Những request thực sự phát ra trong phiên và trạng thái ấy | Mọi route khác đều đã được khám phá |
| **Lưu lượng từ test API** | Gửi `GET /api/orders/ORDER-A` bằng phiên A/B | Endpoint phản hồi thế nào cho input và danh tính đã thử | Các biến thể input, role và trạng thái khác đều an toàn |
| **Mã nguồn/route specification** | Spring controller, Express router, OpenAPI | Có đường vào được định nghĩa hoặc dự kiến | Route chắc chắn được triển khai, được proxy truy cập và nằm trong luồng người dùng |

Việc nối cả ba nguồn giúp nhận ra **đường có trong code nhưng chưa được truy cập**, **đường xuất hiện trong runtime nhưng chưa được mô tả**, và **đường có thể truy cập bởi vai trò không mong muốn**.

### 2.2. Quy trình tổng quát

```mermaid
flowchart TD
    A[Định nghĩa scope và tài khoản test] --> B[Khởi tạo app + ZAP proxy trong lab]
    B --> C[Thực hiện hành trình browser và test API]
    C --> D[ZAP History / Sites, DevTools / HAR]
    D --> E[Kiểm tra host, role, session, endpoint, method]
    E --> F[Chuẩn hóa thành inventory + coverage matrix]
    F --> G{Có khoảng trống đáng kể?}
    G -->|Có| H[Thêm journey, fixture, test role hoặc API spec]
    H --> C
    G -->|Không trong scope đã định| I[Chọn kiểm thử DAST/logic tiếp theo]
    I --> J[Đối chiếu SAST, báo cáo và lưu evidence an toàn]
```

Đây là vòng lặp **khám phá và xác minh mức bao phủ**, không phải lời khẳng định một vòng chạy có thể tìm hết mọi đường đi trong sản phẩm.

## 3. Các nguồn lưu lượng có thể thu thập

### 3.1. Duyệt thủ công theo kịch bản

Người kiểm thử mở ứng dụng qua browser được cấu hình proxy, đăng nhập bằng tài khoản test và đi theo các bước có mục tiêu:

- trang đăng nhập, đăng xuất, làm mới phiên;
- trang danh sách, tìm kiếm, lọc, phân trang;
- chi tiết tài nguyên thuộc chính mình và tài nguyên chia sẻ hợp lệ;
- thao tác thay đổi trạng thái bằng dữ liệu giả;
- upload/download mẫu an toàn;
- trang quản trị và chức năng dành cho vai trò đặc biệt, **chỉ bằng tài khoản được cấp**;
- luồng lỗi, quyền bị từ chối và phiên hết hạn.

Ưu điểm là quan sát được hành vi thực của browser như cookie, redirect, request `fetch`/XHR và tải tài nguyên. Giới hạn là thao tác thủ công dễ quên nhánh, khó lặp lại hoàn toàn và đôi khi bỏ sót lưu lượng từ các job server-to-server.

### 3.2. Kiểm thử UI tự động

Playwright, Selenium hoặc một bộ test E2E tương đương có thể chạy lại chuỗi hành động ổn định và sinh lưu lượng cho ZAP. Với mỗi kịch bản, nên lưu:

- mã hành trình/test ID và commit;
- role/tenant của tài khoản test;
- trang/feature mà test vào;
- request hoặc endpoint dự kiến;
- điều kiện trước test, dữ liệu giả và cleanup;
- trạng thái thành công của bước UI, không chỉ “đã thấy HTTP 200”.

Một test vượt qua tất cả assertion **có thể vẫn chưa tạo lưu lượng thật** nếu dùng mock hoặc stub cho API. Cần phân biệt **test logic UI với mạng giả lập** và **test có request đi tới ứng dụng thật trong staging**.

### 3.3. Test API/contract/integration

Các test HTTP có thể gọi trực tiếp API mà UI không đi tới, như webhook, API tạo token thử nghiệm, callback nội bộ hoặc endpoint quản trị. Chúng hữu ích cho kiểm thử quyền A/B, tenant boundary, mã trạng thái 401/403, dữ liệu bất thường và workflow nhiều bước.

Tuy nhiên, không phải test runner nào cũng tự đi qua proxy. Ví dụ:

- **Supertest** có thể gọi handler/app Node.js **trong cùng process** mà không mở request mạng qua ZAP; test vẫn hợp lệ nhưng không tạo traffic trên proxy.
- HTTP client có cơ chế proxy riêng; chỉ đặt biến môi trường `HTTP_PROXY`/`HTTPS_PROXY` **không bảo đảm** mọi thư viện sẽ tuân theo.
- Test dùng mock server hoặc các network intercept có thể không gửi request tới backend thật.

Nếu mục tiêu là **đưa traffic vào ZAP**, phải xác nhận từng client đã thực sự gửi request qua proxy, không dựa vào giả định.

### 3.4. Browser DevTools và HAR

Network panel của browser ghi request phát ra hoặc nhận được trong phiên đang mở. Tính năng xuất **HAR (HTTP Archive)** giúp lưu một bản diễn giải của lưu lượng cho mục đích kiểm tra lại hoặc xử lý sau. HAR có thể bổ sung khi chưa dùng proxy, nhưng **HAR không tự động tương đương một phiên ZAP** và không đảm bảo mọi công cụ/phiên bản ZAP có thể import trực tiếp.

## 4. Thiết lập phạm vi trước khi ghi traffic

Trước khi bấm “record”, cần có thỏa thuận về **hệ thống được phép quan sát** và **độ sâu tương tác**.

| Thuộc tính | Ví dụ trong lab | Điều cần quyết định |
| --- | --- | --- |
| Target | `https://staging.example.test` | Domain, cổng, API subdomain, endpoint ngoài scope |
| Môi trường | Staging cô lập | Có dùng dữ liệu giả và reset được không? |
| Người dùng | `customer-a`, `customer-b`, `support-readonly` | Mỗi role/tenant được phép làm gì? |
| Các hành trình | Đăng nhập, xem đơn, xem chi tiết, hủy đơn giả | Những hành động có thay đổi trạng thái nào được phép? |
| Giao thức | HTTPS, WebSocket, API JSON | Proxy và collector có hỗ trợ đúng giao thức không? |
| Dữ liệu | Đơn hàng giả `ORDER-A`/`ORDER-B` | Có tạo/xóa được, có chạm dịch vụ thanh toán/email thật không? |
| Thu thập | ZAP history, HAR, test manifest | Ai đọc artifact và thời hạn giữ bao lâu? |
| Giới hạn | Chỉ quan sát + passive scanning | Active scan/replay có được duyệt riêng không? |

`example.test` là domain minh họa; cần thay bằng địa chỉ **đã được cấp quyền**. Hạn chế lưu lượng đến các dịch vụ analytics, CDN hoặc SSO bên ngoài không thuộc scope. Nếu browser phải truy cập nhà cung cấp xác thực thật, cần phối hợp với đội vận hành để không vô tình thu cookie, mã xác thực hoặc thông tin người dùng ngoài mục đích kiểm thử.

### 4.1. Thu thập khác với tấn công chủ động

**Thu thập qua proxy** chủ yếu ghi nhận request/response mà test hoặc browser đã tạo. **Passive scan** của ZAP có thể phân tích lưu lượng đã thấy mà không phải tự gửi những request tấn công mới tới target. **Active scan** chủ động tạo request thử nghiệm với nhiều tham số khác nhau; có thể đổi trạng thái hoặc tăng tải, nên cần phê duyệt và cấu hình riêng.

Ngay cả thu thập qua proxy cũng không hoàn toàn “không tác động”: **các bước người dùng/test đang thực hiện có thể tạo đơn, gửi thông báo, gọi dịch vụ ngoài**. Cần kiểm soát tính an toàn của chính hành trình thử nghiệm và fixture.

### 4.2. Lưu lượng nhạy cảm xuất hiện ở đâu?

Khi đăng nhập hoặc duyệt API, các vị trí đáng chú ý gồm:

- `Authorization: Bearer ...`, cookie session, CSRF token;
- request body chứa email test, mật khẩu test, mã OTP giả hoặc trường PII;
- query string có mã mời, token reset, signed URL hoặc ID tài nguyên;
- response JSON chứa dữ liệu hồ sơ, số tiền, quyền của người dùng;
- URL của hệ thống nội bộ, header `Set-Cookie`, redirect hoặc WebSocket message.

**Không thể coi HAR an toàn chỉ vì không lưu response body.** URL, header và cookie cũng có thể chứa secret. Vì vậy nên dùng tài khoản riêng cho lab, secret ngắn hạn, storage có ACL, và bước **lọc/ẩn thông tin trước khi chia sẻ**.

## 5. Thu thập bằng OWASP ZAP làm HTTP(S) proxy

ZAP có thể hoạt động như một **intercepting proxy** nằm giữa browser hoặc HTTP client và ứng dụng. Khi client được cấu hình gửi traffic qua proxy, ZAP ghi nhận request/response vào các vùng như **History** và tổ chức host/path ở **Sites**.

### 5.1. Luồng dữ liệu ở chế độ proxy

```mermaid
sequenceDiagram
    participant T as Người kiểm thử / Playwright
    participant B as Browser
    participant Z as ZAP proxy
    participant A as Staging API/UI
    T->>B: Đi theo journey được duyệt
    B->>Z: HTTP(S) request qua proxy
    Z->>A: Chuyển request tới target trong scope
    A-->>Z: Response
    Z-->>B: Response tới browser
    Z->>Z: Ghi History / passive analysis
    B-->>T: Giao diện và assertion
```

Trên máy phát triển, địa chỉ proxy thường được cấu hình bằng host/port, chẳng hạn `127.0.0.1:8080` trong ví dụ. **Cổng thực tế phụ thuộc cấu hình ZAP**; khi ZAP chạy trong container hoặc VM, `127.0.0.1` có thể trỏ tới **container/client khác**, không phải máy có proxy.

### 5.2. Quy trình thao tác trên lab

1. Khởi động ZAP trong môi trường thử nghiệm, kiểm tra **local proxy listener** đang nghe đúng địa chỉ/cổng.
2. Xác định target URL, các host được phép và chế độ ghi session; bật lưu session **chỉ khi có nhu cầu**, vào vùng lưu bảo vệ bằng quyền hạn thích hợp.
3. Dùng trình duyệt được ZAP mở/cấu hình ở chế độ khám phá thủ công, **hoặc** cấu hình proxy cho một browser profile dành riêng cho test.
4. Với HTTPS, thiết lập **tin cậy CA của ZAP trong browser/test profile riêng**, theo quy trình của phiên bản ZAP đang dùng; không đưa CA thử nghiệm vào trust store chung của máy production.
5. Truy cập endpoint kiểm tra ít rủi ro của staging và xác nhận request xuất hiện trong **History** đúng host.
6. Ghi lại journey ID, role, thời điểm, data fixture và thực hiện từng bước; quan sát **Sites** mở rộng theo các route/API đã đi qua.
7. Dừng hành trình, xuất bằng chứng tối thiểu theo chính sách, lọc dữ liệu nhạy cảm và xóa/đóng session không cần giữ.

Trong ZAP, **History** cho biết những request đã quan sát; **Sites** là cách tổ chức cây host/đường dẫn, không phải danh sách mọi endpoint tồn tại. Một URL xuất hiện trong Sites **không chứng minh** đã có ca kiểm thử bảo mật thích hợp cho mọi phương thức, vai trò hoặc tham số của URL đó.

### 5.3. HTTPS và chứng chỉ ZAP

Với HTTPS, một proxy phân tích nội dung có thể tạo chứng chỉ cho kết nối đến browser bằng **CA của ZAP**, rồi thiết lập kết nối TLS riêng đến máy đích. Browser hoặc client cần tin CA đó trong **môi trường kiểm thử**.

Nếu không cấu hình đúng, bạn có thể gặp lỗi chứng chỉ hoặc không nhìn thấy body đã mã hóa. Không nên chữa bằng cách **tắt xác minh TLS toàn hệ thống** hoặc dùng `--insecure` làm mặc định: cách đó che khuất lỗi chứng chỉ, làm yếu test và dễ bị mang sang môi trường thật. Nên dùng trust store/test profile riêng và ghi rõ đây là môi trường proxy hợp lệ.

Một số ứng dụng, mobile client hoặc SDK có **certificate pinning**, mutual TLS hoặc cơ chế kết nối đặc biệt, nên không thể thu thập dễ dàng bằng proxy thông thường. Trong trường hợp này cần phối hợp với chủ sở hữu ứng dụng để có **build/config thử nghiệm được cho phép** thay vì cố vô hiệu hóa kiểm soát của hệ thống production.

### 5.4. Kiểm tra nhanh proxy đã thấy request chưa

Một test tối thiểu:

```text
Target: https://staging.example.test/health
Client: browser test profile đã cấu hình ZAP proxy
Kỳ vọng:
  1. Browser nhận response theo thiết kế của staging.
  2. ZAP History có GET /health trên đúng host.
  3. Không có request đi tới host ngoài scope ngoài các thành phần đã duyệt.
  4. Thời điểm/response code trùng với quan sát từ browser.
```

Không dựa riêng vào việc browser hiển thị trang thành công: proxy bypass hoặc cấu hình sai vẫn có thể cho browser đi **thẳng đến target** mà ZAP không ghi gì.

## 6. Thu thập từ Browser DevTools và HAR

Browser DevTools giúp quan sát lưu lượng tại phía client, không cần thiết lập trước một proxy trung gian. Đây là nguồn **đối chiếu độc lập hữu ích** khi traffic trên ZAP trống hoặc thiếu.

### 6.1. Các bước bằng Network panel

1. Mở ứng dụng **staging được phép** trong một browser profile test riêng.
2. Mở **Developer Tools → Network** trước khi bắt đầu journey.
3. Bật **Preserve log** khi cần giữ request qua redirect hoặc chuyển trang; cân nhắc **Disable cache** để nghiên cứu request mạng thực sự, ghi rõ việc này thay đổi hành vi so với người dùng thường.
4. Làm mới trang và thực hiện hành trình: đăng nhập, danh sách, chi tiết, tìm kiếm, thao tác nghiệp vụ giả.
5. Kiểm tra các nhóm **Fetch/XHR**, Document, JS/CSS, WebSocket tùy trình duyệt; chú ý phương thức, host, path, status, redirect, request initiator và timing.
6. Chỉ khi cần, xuất **HAR có hoặc không kèm content** theo khả năng DevTools; giữ file ở nơi bảo vệ phù hợp và lọc trước khi chia sẻ.

Phiên bản trình duyệt có thể đặt tên tùy chọn HAR khác nhau. Một số chế độ không xuất cookie hoặc nội dung nhạy cảm mặc định, nhưng **không được giả định** file kết quả đã sạch: phải kiểm tra thực tế từng trường được ghi.

### 6.2. Một bản ghi traffic cần những trường nào?

| Trường | Ví dụ | Giá trị khi khám phá |
| --- | --- | --- |
| Journey/test ID | `ORD-VIEW-A` | Gắn endpoint với hành vi đã tạo request |
| Thời gian và commit | `build-2026-12-07-X` | Đối chiếu đúng bản staging |
| Role/tenant | `customer-a / tenant-a` | Phân biệt điều kiện truy cập |
| Phương thức | `GET`, `POST` | Cùng path có thể là thao tác khác nhau |
| Host và route chuẩn hóa | `api.staging.example.test /api/orders/{id}` | Nhóm URL có ID động, so với OpenAPI |
| Query/body *schema* | `filter: string`, `page: integer` | Xác định đầu vào cần kiểm thử sau |
| HTTP status / redirect | `200`, `302`, `401`, `403` | Xem hành vi dưới trạng thái kiểm thử |
| Content-Type | `application/json`, `text/html` | Hỗ trợ đọc ngữ cảnh đầu ra |
| Nguồn capture | ZAP History, browser HAR, API test | Biết giới hạn của mỗi nguồn |
| Test assertion | “A đọc đơn A thành công” | Không nhầm thấy request với đã xác minh quyền |

**Không lưu giá trị token hay toàn bộ body chỉ để lập inventory.** Nhiều trường có thể được ghi ở mức **kiểu**, **tên field**, **trạng thái có/không**, hoặc một ID giả đã định trước.

### 6.3. HAR không bao phủ mọi hoạt động

HAR ghi nhận các giao dịch HTTP mà browser/tool có thể xuất tại thời điểm thu thập. Không nên suy ra nó chứa:

- mọi request của worker/job phía server không chạy qua browser;
- mọi kết nối socket hoặc nội dung frame WebSocket ở cùng mức chi tiết;
- toàn bộ trạng thái DOM hoặc thao tác UI không gây HTTP mới;
- logic phân quyền nội bộ không được kích hoạt trong hành trình;
- những lần dùng dữ liệu từ cache/service worker mà không gửi request mạng.

Nếu cần chi tiết WebSocket, xem khả năng quan sát **WebSocket messages** của browser/ZAP trong phiên bản đang dùng, và ghi rõ collector nào thực sự có frame; không “đếm” một handshake HTTP là toàn bộ nội dung giao tiếp socket.

## 7. Tự động hóa browser journey bằng Playwright

Playwright có thể mở Chromium và cấu hình **HTTP proxy** ngay khi khởi tạo browser. Khi hành trình sử dụng backend staging thật, request từ browser sẽ qua ZAP nếu mạng và proxy được cấu hình phù hợp.

Ví dụ dưới đây mô phỏng một ứng dụng bán hàng thử nghiệm có màn hình đăng nhập và danh sách đơn. **Selector, URL và fixture chỉ là giả định của bài học**, cần đổi cho đúng ứng dụng thật. Đoạn code không thực hiện security active scan.

### 7.1. Mẫu script thu thập

```javascript
// capture-journey.mjs — chạy trong project thực hành có cài Playwright.
import { chromium } from 'playwright';
import { mkdir } from 'node:fs/promises';

const baseUrl = process.env.LAB_BASE_URL;
const zapProxy = process.env.ZAP_PROXY ?? 'http://127.0.0.1:8080';
const email = process.env.TEST_USER_EMAIL;
const password = process.env.TEST_USER_PASSWORD;

if (!baseUrl || !email || !password) {
  throw new Error('Missing LAB_BASE_URL or isolated test identity');
}

// Chỉ dùng khi baseUrl là origin nằm trong scope đã được phê duyệt.
const allowedOrigin = new URL(baseUrl).origin;
await mkdir('artifacts', { recursive: true });

const browser = await chromium.launch({
  headless: true,
  proxy: { server: zapProxy },
});

let context;
try {
  context = await browser.newContext({
    // HAR là bằng chứng nhạy cảm, không được tự động công bố.
    recordHar: {
      path: 'artifacts/order-journey.har',
      content: 'omit',
    },
  });
  const page = await context.newPage();

  // Chỉ log method/path/status trong origin được phép;
  // tránh ghi query string, header và body có chứa secret.
  page.on('response', (response) => {
    const url = new URL(response.url());
    if (url.origin === allowedOrigin) {
      console.log(response.request().method(), url.pathname,
                  response.status());
    }
  });

  // Selector tùy giao diện test thực tế.
  await page.goto(`${baseUrl}/login`);
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password').fill(password);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await page.getByRole('link', { name: 'My orders' }).click();
  await page.getByRole('link', { name: 'ORDER-A' }).click();
} finally {
  // Playwright ghi HAR khi context đóng; vẫn cần lọc file sau đó.
  if (context) await context.close();
  await browser.close();
}
```

Để chạy trong một project lab đã chuẩn bị dependency và browser tương ứng:

```bash
# Cần cài Playwright và browser theo phiên bản project đã chọn.
npm install --save-dev playwright
npx playwright install chromium

# Ví dụ trên shell có hỗ trợ biến môi trường đã cấu hình.
node capture-journey.mjs
```

Trước khi gọi script, runner phải cung cấp `LAB_BASE_URL`, `TEST_USER_EMAIL` và `TEST_USER_PASSWORD` qua cơ chế secret của môi trường thử nghiệm, **không commit credentials vào code**. ZAP cũng phải đang nghe ở `ZAP_PROXY` và browser phải có cách tin CA ZAP cho HTTPS.

**Cảnh báo quan trọng:** `recordHar.content: 'omit'` giúp không nhúng một số nội dung body vào HAR, nhưng **không bảo đảm loại toàn bộ thông tin nhạy cảm**, nhất là URL, cookie/header và metadata. Chỉ sử dụng HAR đã qua bước kiểm tra/lọc có quyền. Nếu bài toán không cần HAR, có thể bỏ cấu hình `recordHar` và chỉ lưu inventory đã chuẩn hóa.

### 7.2. Khẳng định “đã proxy” bằng hai quan sát

Sau khi chạy script:

1. Script đã hoàn thành những bước UI mong đợi và không chỉ thoát do timeout/redirect login?
2. ZAP History có request tương ứng (ít nhất `GET /login`, request đăng nhập và `GET /api/orders...`) đúng host và thời điểm?

Nếu script hiển thị thành công nhưng ZAP không có request, cần xử lý **kết nối proxy**, không ghi “đã quét endpoint”. Nếu History có mỗi `/login`, hành trình chưa chắc đã xác thực thành công hoặc UI chưa tới được API cần kiểm thử.

### 7.3. Điều chỉnh Playwright theo CI mà không đánh đổi bảo mật

- Dùng **browser context riêng** cho mỗi user/role; không tái sử dụng cookie của A làm bằng chứng về hành vi của B.
- Dùng **tài khoản và dữ liệu test có tuổi thọ ngắn**. Nếu tạo storage state chứa cookie, file ấy cũng là bí mật và phải được bảo vệ.
- Tránh chụp screenshot hoặc trace có mật khẩu, mã OTP hoặc thông tin người dùng thật.
- Không mặc định bật `ignoreHTTPSErrors: true` để “cho test qua”: nó bỏ qua kiểm tra TLS và có thể che lỗi cấu hình. Nên cấu hình tin CA thử nghiệm đúng.
- Cấu hình proxy cho **đúng browser instance**, và kiểm tra trường hợp target nằm ở loopback/local network có cơ chế bypass proxy của browser.
- Việc chặn **service worker** hoặc xóa cache có thể giúp quan sát request mạng nhưng **thay đổi hành vi sản phẩm**; ghi rõ khi dùng chế độ kiểm thử đó.
- Nếu framework mock một route qua `page.route`/test stub, request bị chặn hoặc trả lời ngay trong runner có thể **không chạm backend/ZAP**.

Không nhất thiết mọi bước browser test phải bị ép qua cùng proxy. Thường nên có **suite riêng dành cho discovery có mạng thật**, khác với suite UI nhanh dùng mock và fixture cục bộ.

## 8. Thu thập lưu lượng từ bộ kiểm thử API

Browser chỉ gửi request phát sinh từ hành trình UI đang thực thi. Để kiểm tra bề mặt API đầy đủ hơn, hãy bổ sung test trực tiếp HTTP tới những endpoint nằm trong scope, nhất là những đường **không có giao diện**.

### 8.1. Quy trình API test đi qua proxy

```text
Chuẩn bị một HTTP client/test runner có proxy support
    ↓
Trỏ proxy đến ZAP listener trong lab
    ↓
Chạy một ca đọc dữ liệu test ít rủi ro
    ↓
Xác minh request xuất hiện trong ZAP History
    ↓
Chạy ca kiểm thử theo method/role/fixture đã duyệt
    ↓
Thu inventory + kết quả assertion + scope của mỗi ca
```

Với client hỗ trợ cURL, có thể thử một request read-only qua proxy:

```bash
# Ví dụ cho lab có CA ZAP xuất ra file riêng và endpoint được cấp quyền.
curl --proxy http://127.0.0.1:8080 \
     --cacert ./zap-lab-ca.pem \
     https://staging.example.test/health
```

Đường dẫn CA, tên option và mạng thực tế phải khớp môi trường. Nếu CA được cấp quyền và đã cài đúng trust store của client, cấu hình riêng `--cacert` có thể không cần. Tránh dùng `-k/--insecure` làm cách khắc phục mặc định lỗi TLS.

Với Node.js, Java, Python hoặc test framework khác, hãy xác nhận HTTP client hỗ trợ proxy theo **API và phiên bản đang chạy**. Một số thư viện không tự áp dụng `HTTPS_PROXY`; những lần gọi service trực tiếp trong process hoặc mock không tạo request mạng để ZAP ghi.

### 8.2. Ví dụ test phân quyền giữa hai tài khoản

Một API đơn hàng cần thử **cùng một tài nguyên, khác chủ thể**, với fixture giả:

| Test | Danh tính | Endpoint | Kỳ vọng chính sách |
| --- | --- | --- | --- |
| `ORD-01` | Alice (sở hữu `ORDER-A`) | `GET /api/orders/ORDER-A` | Cho phép đọc |
| `ORD-02` | Bob (không sở hữu) | `GET /api/orders/ORDER-A` | Không được thấy dữ liệu của Alice |
| `ORD-03` | Chloe (tenant khác) | `GET /api/orders/ORDER-A` | Không được thấy dữ liệu tenant A |
| `ORD-04` | Chưa đăng nhập | `GET /api/orders/ORDER-A` | Bị từ chối theo cơ chế xác thực |
| `ORD-05` | Alice | `POST /api/orders/ORDER-A/cancel` | Chỉ thực hiện khi trạng thái test cho phép |

Các status có thể là `401`, `403`, `404` hoặc redirect tùy thiết kế và chiến lược che giấu sự tồn tại tài nguyên. **Status code một mình chưa đủ**: phải biết Alice đọc được chính tài nguyên đó, Bob không nhận dữ liệu và quyền trong policy được áp dụng.

Traffic recorder chỉ cho biết **request đã được gửi và response nhận được**. Kết luận BOLA/IDOR cần **assertion**, đối chứng và hiểu chính sách, không thể lấy từ việc thấy `GET /api/orders/ORDER-A` trong History.

### 8.3. Những endpoint đặc biệt

Một số bề mặt cần cách thu thập riêng:

- **Webhook:** tạo sự kiện giả trong sandbox hoặc test contract với chữ ký test; tránh kích hoạt nhà cung cấp thanh toán/email thật.
- **File upload/download:** dùng file nhỏ không chứa dữ liệu thật; theo dõi content type, file name, quyền và đường response.
- **GraphQL:** nhiều hoạt động đi qua cùng `POST /graphql`, vì vậy **chỉ đếm URL** che giấu query/mutation, operation name, role và schema. Ghi operation + loại input đã được kiểm thử nhưng không lưu secret.
- **WebSocket:** handshake HTTP chưa thể hiện đủ message types, authorization hoặc state transitions; cần collector/test có khả năng đọc frame và ghi chính sách.
- **Server-sent events (SSE):** một kết nối response dài có thể chứa nhiều event, cần xác định test đã quan sát loại event nào.
- **gRPC/HTTP/2 và client không dùng proxy HTTP truyền thống:** cần công cụ quan sát phù hợp giao thức; không giả định HAR HTTP/1 sẽ ghi được đầy đủ.
- **Background jobs:** không chạy qua browser và có thể cần trace/log/test riêng trong môi trường được phép.

## 9. Thiết kế hành trình có xác thực và nhiều vai trò

Một **journey** là chuỗi bước có danh tính và trạng thái cụ thể, không chỉ tập URL. Ví dụ dưới đây có thể được chuyển thành test E2E và test API.

### 9.1. Ma trận hành trình mẫu

| ID | Vai trò / trạng thái | Hành động | Endpoint dự kiến | Kiểm tra |
| --- | --- | --- | --- | --- |
| `J01` | Guest | Mở trang chủ | `GET /`, assets | Trang đúng, không lộ dữ liệu riêng |
| `J02` | Guest | Vào trang đăng nhập | `GET /login` | Form và session ban đầu |
| `J03` | Customer A | Đăng nhập bằng account giả | `POST /login` hoặc endpoint auth tương ứng | Phiên hợp lệ, không lộ token trong log |
| `J04` | Customer A | Xem danh sách đơn | `GET /api/orders` | Chỉ đơn được phép thấy |
| `J05` | Customer A | Mở đơn A | `GET /api/orders/{id}` | Đúng tài nguyên A |
| `J06` | Customer B | Mở đơn A | `GET /api/orders/{id}` | Từ chối đọc theo policy |
| `J07` | Support read-only | Xem trang hỗ trợ | `GET /api/support/orders` | Đúng scope và role |
| `J08` | Customer A | Hủy đơn giả hợp lệ | `POST /api/orders/{id}/cancel` | Đúng trạng thái, có cleanup |
| `J09` | Customer A | Đăng xuất / hết hạn phiên | `POST /logout` hoặc cơ chế thực tế | Request sau đó bị từ chối |
| `J10` | API test identity | Gửi webhook sandbox | `POST /api/payments/webhook` | Kiểm tra chữ ký, không gọi thanh toán thật |

**Đây là danh sách giả định để thiết kế bài thực hành**, không phải tên route thực của một dự án cụ thể. Khi đưa vào test cần căn cứ code/spec/runtime, không tự tạo endpoint hoặc vai trò không có thật rồi coi là đã được kiểm thử.

### 9.2. Cookie, CSRF và đăng nhập không nên được đoán

Một ứng dụng có thể dùng cookie/session, access token, OAuth/OIDC, SSO, CSRF token hoặc cả hai. Đừng ép mọi ứng dụng dùng request đăng nhập cố định. Với UI test, ưu tiên **đi theo cơ chế đăng nhập test hợp lệ**; với API test, lấy token test theo quy trình có quyền.

Khi ZAP ghi request có cookie/Authorization, đó là **vật liệu nhạy cảm**. Không thêm cookie thực vào đoạn hướng dẫn chia sẻ, không upload storage state lên artifact công khai. Các ca thử Bob/Chloe phải dùng **session riêng** và kiểm tra logout/invalidation nếu bài toán liên quan.

### 9.3. State-dependent và feature flags

Một số API chỉ xuất hiện khi:

- đơn hàng chuyển từ `created` sang `paid` hoặc `cancelled`;
- người dùng bật một tùy chọn hoặc có gói dịch vụ cụ thể;
- feature flag bật ở staging;
- một form đi qua xác thực bước hai;
- chức năng phân trang/tìm kiếm được bật;
- dữ liệu có đủ điều kiện để xuất hiện nút hành động.

Nếu test không tạo đúng fixture hoặc không đi tới state đó, proxy sẽ không thấy request. Trong hồ sơ coverage, ghi “**chưa kích hoạt vì thiếu state/fixture**”, không ghi “endpoint không tồn tại”.

## 10. Từ History/HAR thành danh mục endpoint có thể kiểm chứng

Một danh sách request thô có thể chứa hàng nghìn bản ghi trùng, ảnh, font, analytics, session refresh và ID động. Để dùng được trong kế hoạch DAST, cần **lọc, nhóm và gắn ngữ cảnh** mà không xóa mất đặc tính bảo mật quan trọng.

### 10.1. Các bước chuẩn hóa

1. **Lọc host trong scope**: giữ target và những host API được duyệt; ghi các host ngoài scope ở mức metadata cần thiết, không quét chúng.
2. **Tách loại tài nguyên**: HTML document, API, asset tĩnh, auth callback, WebSocket, third-party.
3. **Nhóm route động**: ví dụ `/api/orders/ORDER-A` và `/api/orders/ORDER-B` thành `/api/orders/{id}` nhưng vẫn giữ test A/B và chủ thể gốc.
4. **Giữ phương thức**: `GET /api/orders` khác `POST /api/orders`.
5. **Giữ context**: role, tenant, journey, trạng thái phiên, operation GraphQL, feature flag.
6. **Ghi response class**: redirect, `2xx`, `4xx`, `5xx`, content type; không coi status đơn lẻ là kết luận lỗ hổng.
7. **Gắn assertion**: response có dữ liệu đúng role không, có ghi trạng thái sai không, policy mong đợi là gì?
8. **So sánh nguồn khác**: OpenAPI/route definitions, SAST, test code và hành trình chưa chạy.

Một bảng inventory tối thiểu:

| Method | Route chuẩn hóa | Nguồn thấy | Role/state | Mức kiểm tra |
| --- | --- | --- | --- | --- |
| `GET` | `/api/orders` | `J04` / ZAP History | Customer A | Response và danh sách giả được assert |
| `GET` | `/api/orders/{id}` | `J05`, `J06` / API tests | A và B | Có đối chứng phân quyền |
| `POST` | `/api/orders/{id}/cancel` | `J08` / UI test | A, đơn created | Chỉ chức năng trong state cho phép |
| `POST` | `/api/payments/webhook` | API contract test | Sandbox integration | Chưa được browser kích hoạt; có test riêng |
| `GET` | `/api/admin/reports` | Spec/code; chưa thấy traffic | Admin | **Khoảng trống**: cần account/fixture đúng |

Đừng đồng nhất “có trong inventory” với “đã kiểm thử an ninh”. Cột trạng thái nên cho biết **đã quan sát**, **đã có assertion chức năng**, **đã test quyền**, hay **đã quét DAST theo scope**.

### 10.2. Đo coverage như thế nào?

Không có một con số traffic coverage duy nhất đúng cho mọi ứng dụng. Nhóm có thể định nghĩa:

```text
Route coverage trong scope
  = số method+route có ít nhất một request đã xác nhận
    -------------------------------------------------
    tổng số method+route đã biết thuộc scope
```

Ví dụ trong một lab có 20 method+route được xác nhận từ spec/code, proxy/test đã ghi nhận 15 cặp: **route observation coverage = 15/20 = 75%**. Đây **không phải 75% độ an toàn** và không chứng minh 15 route đã được kiểm thử đủ input/role/state.

Cần thêm những chiều khác:

| Chiều coverage | Cách ghi | Giới hạn |
| --- | --- | --- |
| **Route/method** | Đã thấy `GET`/`POST` trên route nào | Không phân biệt quyền hoặc đầu vào |
| **Identity/tenant** | Guest, A, B, admin, tenant khác | Một role có thể cần nhiều quyền và dữ liệu |
| **State/workflow** | Draft, paid, cancelled, expired | Thường khó kích hoạt đầy đủ bằng crawler |
| **Parameter/schema** | Tên và loại tham số, ràng buộc input | Không đồng nghĩa đã thử injection |
| **HTTP behavior** | Status, redirect, cookie, CORS, headers | Không chỉ từ response code kết luận security |
| **DOM/front-end** | Route SPA, event, API call, WebSocket | Request không phản ánh toàn bộ trạng thái DOM |
| **Security assertion** | AuthN/AuthZ, isolation, validation, data minimization | Cần test oracle/policy, không chỉ ghi traffic |

### 10.3. Đối chiếu ba nguồn để phát hiện khoảng trống

Nếu nguồn code/spec nói có `POST /api/orders/{id}/cancel` nhưng ZAP chưa thấy, hãy hỏi:

- UI có cho phép nút hủy ở state hiện tại không?
- Test có thực sự bấm và đợi request hoàn tất không?
- Request đã bị browser intercept/mock hoặc đi qua backend server-side chưa?
- API chạy trên host khác mà ZAP listener không thấy không?
- Có lỗi xác thực hoặc redirect 302/401 làm chặn luồng trước khi tới endpoint không?
- Endpoint chỉ dành cho role khác hoặc feature flag chưa bật không?

Nếu ZAP thấy `/internal/debug` nhưng spec không liệt kê, cần kiểm tra **nó có thuộc scope và ai có thể truy cập**. Ghi lại, đánh giá với chủ sở hữu và chính sách; không tự chủ động fuzz hoặc mở rộng quét sang host lân cận khi chưa được cho phép.

## 11. Vệ sinh bằng chứng: HAR, proxy session và log

**Traffic archive là dữ liệu bảo mật nhạy cảm.** Không nên đẩy HAR nguyên bản vào pull request hoặc issue công khai. Bảo vệ dữ liệu là một phần của quy trình khám phá, không phải việc phụ sau cùng.

### 11.1. Các nguyên tắc tối thiểu

- **Dữ liệu giả ngay từ đầu**: tạo user, đơn hàng, webhook payload không chứa dữ liệu thật.
- **Secret ngắn hạn**: credential/token test dễ thu hồi, không dùng tài khoản production.
- **Ít trường nhất**: để lập inventory, thường chỉ cần method, route chuẩn hóa, status, role và assertion; không cần request body đầy đủ.
- **Che thông tin trước khi chia sẻ**: Authorization, Cookie, Set-Cookie, query token, mật khẩu, PII, signed URL, session ID, response body nhạy cảm.
- **Không ghi toàn bộ header/body ra console CI**. Kể cả log thất bại của test runner cũng phải áp dụng chính sách dữ liệu.
- **Kiểm soát truy cập và thời hạn giữ**: artifact, ZAP session, HAR, trace và screenshot có ACL và TTL phù hợp.
- **Xóa sạch fixture**: dọn trạng thái, thu hồi token test và đóng proxy sau khi chạy.

### 11.2. Ví dụ tách raw evidence và inventory chia sẻ

```text
Raw capture (giới hạn quyền):
  - POST https://staging.example.test/login
  - Request headers/body: [được bảo vệ, không đưa vào tài liệu]
  - Set-Cookie: [được bảo vệ]

Sanitized inventory (để review):
  - Journey: J03
  - Role: customer-a
  - Method/route: POST /login
  - Status class: 2xx or 3xx theo ứng dụng
  - Session result: authenticated (đã assert ở test)
  - Token/cookie/body values: REDACTED / NOT COLLECTED
```

Việc thay token bằng `[REDACTED]` trong một đoạn text **không đủ** để khẳng định cả tệp HAR đã sạch: token có thể xuất hiện trong URL, header, cookie, body, redirect hoặc một response khác. Nếu xây bộ lọc tự động, phải kiểm tra nó trên mẫu có secret giả rồi **đánh giá lại file đầu ra** trước khi cấp quyền truy cập rộng hơn.

### 11.3. Tại sao không nên đưa HAR thô vào Git?

Git lưu lịch sử lâu dài; xóa file ở commit mới không bảo đảm nó biến mất khỏi những commit trước. HAR có thể chứa phiên còn sống, tài khoản test, đường dẫn nội bộ và cả dữ liệu người dùng. Nếu bắt buộc lưu bằng chứng, dùng kho artifact có quyền/TTL và chỉ lưu phần inventory đã xử lý trong repository khi chính sách cho phép.

## 12. Liên kết khám phá runtime với kết quả SAST

**Semgrep** và **CodeQL** có thể phát hiện đường mã nguy hiểm, nhưng cần hiểu **đường đó có xuất hiện trong bản triển khai và hành trình nào** để ưu tiên xác minh.

Ví dụ giả định CodeQL báo:

```text
HTTP source: @RequestParam("q")
     ↓
Controller.search(q)
     ↓
SearchService.buildSql(q)
     ↓
JdbcTemplate.execute(dynamicSql)  [SQL text sink]
```

Nếu inventory ZAP cho thấy browser đã gửi `GET /api/search?q=...` sau khi đăng nhập bằng customer A, nhóm có bằng chứng **route ở staging đang được sử dụng trong hành trình đó**. Tiếp theo vẫn phải xem driver/wrapper, nguồn, tham số hóa, role, test đối chứng và xử lý input. **Thấy request trong proxy không tự chứng minh SQL injection**.

### 12.1. Ma trận kết nối SAST → observation → validation

| Finding SAST | Dấu hiệu runtime cần tìm | Bước kiểm tra bổ sung |
| --- | --- | --- |
| XSS trong template | URL render trang, nguồn dữ liệu, Content-Type | Browser/DOM test, so sánh output text với HTML raw |
| SQL injection từ filter | Request gửi `q/filter` tới đúng route | Rà SQL text/bind parameter; test an toàn khi được phép |
| BOLA/IDOR ở tài nguyên | A/B gọi cùng method+route+ID trong lab | Test quyền nhiều phiên và đối chứng tài nguyên tồn tại |
| SSRF trong webhook/URL fetch | Endpoint nhận URL ngoài trong scope | Rà policy URL/network egress; dùng mock service, không gọi địa chỉ nội bộ tùy ý |
| Missing auth middleware | Request guest tới route xác định | Test guest vs logged-in; phân biệt 302, 401, 403, 404 theo policy |
| Secret trong response/log | HTTP response hoặc audit event có dữ liệu giả | Rà mức dữ liệu trả về, không lưu secret thật vào capture |

### 12.2. Không kết luận “false positive” chỉ vì chưa thấy traffic

Một finding tĩnh có thể nằm trong code chưa được kích hoạt bởi hành trình hiện tại nhưng vẫn có đường khai thác thông qua API, cron hoặc role khác. Không thấy route trong ZAP History là **chưa quan sát**, không phải **không thể truy cập**.

Ngược lại, khi người rà soát chứng minh đường mã SAST đã **tham số hóa SQL ở tầng wrapper**, hoặc HTML được đưa vào text node đã escape, có thể ghi false positive cho **giả thuyết cụ thể ấy**; cần lưu bằng chứng source→sink và ngữ cảnh, không căn cứ duy nhất vào việc proxy không báo alert.

### 12.3. DAST dựa trên traffic đã thu thập

ZAP có thể thực hiện **passive analysis trên request/response đã quan sát**. Một số chế độ kiểm thử khác có thể gửi request chủ động hoặc tạo request mới, nên phải được cấp quyền và giới hạn riêng. Traffic discovery có thể giúp lựa chọn endpoint và session để kiểm chứng, nhưng **không tự tạo một active scan an toàn**.

Đừng cho rằng một lần spider hoặc ZAP baseline đã kiểm tra **mọi trạng thái** chỉ vì có báo cáo. Spider/crawl, passive scan, active scan và manual/API tests có độ bao phủ, khả năng tác động và ý nghĩa rất khác nhau.

## 13. Đưa thu thập lưu lượng vào CI/CD

Một job CI phù hợp cần **target cô lập, proxy tạm thời, test data được quản lý và đầu ra đã vệ sinh**. Nhiệm vụ là khám phá hoặc kiểm tra regression của bề mặt, không phải tự động tấn công bất kỳ URL nào được PR đưa vào.

### 13.1. Kiến trúc CI gợi ý

```mermaid
flowchart TD
    PR[PR hoặc commit xác định] --> BUILD[Build artifact]
    BUILD --> LAB[Khởi tạo staging/ephemeral lab]
    LAB --> FIXTURE[Tạo user/role và dữ liệu giả]
    FIXTURE --> PROXY[Khởi động ZAP proxy trong mạng CI]
    PROXY --> E2E[Playwright/browser journeys có mạng thật]
    PROXY --> API[API tests đi qua proxy]
    E2E --> AUDIT[Xác minh request trong ZAP/DevTools]
    API --> AUDIT
    AUDIT --> INVENTORY[Chuẩn hóa inventory + coverage]
    INVENTORY --> SAST[Đối chiếu route/spec và Semgrep/CodeQL]
    SAST --> REPORT[Report + action items]
    REPORT --> CLEANUP[Đóng session, thu hồi token, xóa fixture]
```

### 13.2. Các bước và điều kiện đạt

| Bước | Điều kiện đạt | Trường hợp phải báo chưa hoàn tất |
| --- | --- | --- |
| Khởi tạo app | Artifact cùng commit chạy đúng trong lab | App khởi động lỗi, dùng nhầm môi trường |
| Fixture | User/tenant và dữ liệu test được tạo, quyền được xác minh | Thiếu user/role hoặc dữ liệu không đúng state |
| Proxy ZAP | Listener hoạt động, request kiểm tra xuất hiện trong History | Proxy bypass, TLS lỗi, host/cổng sai |
| E2E | Các journey quan trọng đạt assertion | Chỉ mở trang login hoặc UI mock toàn bộ API |
| API | Các endpoint ngoài UI có test HTTP thực và proxy capture | Test in-process/mock không sinh network |
| Inventory | Host/method/route/role được ghi, path động chuẩn hóa | Chỉ đếm số request hoặc bỏ metadata role |
| Sanitization | Artifact chia sẻ không còn secret/PII thử nghiệm nhạy cảm | HAR/raw ZAP session bị upload mặc định |
| Coverage | So sánh với danh sách route/spec được duyệt | Ghi “100%” dù không biết tổng số route |
| Cleanup | Tài khoản/token/fixture/session test được xử lý theo policy | CI để lại trạng thái hoặc token còn hiệu lực |

### 13.3. Pseudocode workflow cho pipeline

Đây là **quy trình minh họa**, không phải tệp GitHub Actions chạy được ngay; các script khởi tạo target/ZAP và test phải được dự án xây dựng trước:

```yaml
# Ý tưởng cho một job CI, không phải cấu hình copy-paste hoàn chỉnh.
steps:
  - name: Build isolated test deployment
    run: ./ci/start-isolated-app.sh
  - name: Seed synthetic identities and fixtures
    run: ./ci/seed-security-fixtures.sh
  - name: Start ZAP proxy with scope and secure API config
    run: ./ci/start-zap-proxy.sh
  - name: Verify proxy readiness and connectivity
    run: ./ci/check-traffic-capture.sh
  - name: Run authorized real-network E2E journeys
    run: npm run test:e2e:discovery
  - name: Run proxied API contract/authz journeys
    run: npm run test:api:discovery
  - name: Produce sanitized inventory and coverage report
    run: ./ci/export-safe-traffic-inventory.sh
  - name: Ensure cleanup even if a preceding step fails
    run: ./ci/cleanup-test-environment.sh
```

Trong GitHub Actions hoặc nền tảng CI khác, cleanup cần được gắn với cơ chế **luôn chạy** thích hợp (ví dụ điều kiện `always()`, finalizer hoặc teardown của runner), không chỉ đặt một dòng cuối và hy vọng các bước trước luôn thành công. Cũng cần tách quyền của job chạy PR không tin cậy khỏi secret có đặc quyền và nơi lưu raw traffic.

### 13.4. Quyết định quality gate

Nên chặn hoặc yêu cầu xử lý khi:

- bài test bắt buộc **không gửi traffic qua proxy dù đã tuyên bố có capture**;
- job **không thể tạo fixture/đăng nhập** cho role trọng yếu;
- inventory thiếu các route bắt buộc hoặc không thể so sánh với scope xác định;
- một test xác thực/phân quyền hoặc hành vi bảo mật trọng yếu thất bại;
- raw HAR chứa secret bị chuẩn bị upload ngoài chính sách;
- scanner hoặc bộ thu thập lỗi làm báo cáo không đầy đủ.

Một khác biệt route mới có thể cần review vì có chức năng mới, không mặc định là lỗ hổng. Ghi **confidence và mức độ rủi ro riêng**: “endpoint mới xuất hiện trong History” là bằng chứng khám phá, không phải kết luận “endpoint bị khai thác”.

## 14. Xử lý các lỗi thường gặp khi thu thập

| Triệu chứng | Nguyên nhân có thể | Bước xác minh hoặc sửa |
| --- | --- | --- |
| Browser mở trang nhưng ZAP History trống | Chưa cấu hình proxy, có proxy bypass hoặc sai host/port | Kiểm tra listener, browser proxy, request test đối chiếu |
| Chỉ thấy `/login` và asset | Đăng nhập thất bại, phiên hết hạn, selector test sai | Kiểm tra assertion đăng nhập, redirect và trạng thái session |
| HTTPS hiện lỗi certificate | Browser chưa tin CA ZAP hoặc host/cert sai | Dùng CA/trust store của lab theo quy trình hỗ trợ, không tắt TLS mặc định |
| HTTP status khác nhau giữa local và proxy | Khác cookie, header, proxy, upstream hoặc phiên | So sánh cấu hình/role, không vội gắn nhãn lỗ hổng |
| HAR có request mà ZAP không có | Browser đi thẳng, proxy bypass, client khác tạo request | So origin/port, transport và cài proxy; ghi giới hạn |
| ZAP có request nhưng backend không thấy | Request được mock/stub, lỗi mạng hoặc đi tới host khác | Đối chiếu backend access log và test fixture |
| API test xanh nhưng ZAP không thấy | Supertest in-process, HTTP client không dùng proxy | Dùng test HTTP mạng thật hoặc cấu hình proxy đúng API client |
| Không thấy request khi đổi trang SPA | Cache, service worker, router client-side | Dùng context mới, kiểm tra network; cân nhắc test chế độ không cache có ghi chú |
| Chỉ thấy `GET /graphql` hoặc `POST /graphql` | Nhiều operation cùng một endpoint | Theo dõi operation name/type, biến test đã vệ sinh |
| Thấy handshake WebSocket mà không có các message | HAR/proxy không thu frame hoặc collector chưa cấu hình | Dùng quan sát WebSocket hỗ trợ, ghi rõ phạm vi đã thu |
| Lượng traffic nhiều nhưng coverage thấp | Asset, analytics, repeated polling hoặc chỉ một role | Lọc host trong scope, chuẩn hóa method/route, thêm journey có mục tiêu |
| Có `401`/`403` nhưng không biết phân quyền đúng chưa | Thiếu fixture đối chứng và expected policy | Test owner/other tenant, dữ liệu tồn tại và assertion |
| ZAP báo alert nhưng browser test vẫn đạt | Assertion chức năng không kiểm tra bảo mật | Triage alert, bổ sung test phù hợp và xem false positive |
| Không có alert sau hành trình | Chưa quét đúng rule, route hoặc trạng thái; passive-only | Báo đúng mức “đã quan sát”, không tuyên bố toàn ứng dụng an toàn |
| HAR chứa cookie/token trong artifact | Thiếu chính sách lọc hoặc upload mặc định | Thu hồi token test, xử lý artifact theo quy trình và sửa pipeline |

## 15. Bài thực hành: từ hành trình tới ma trận bề mặt

**Bối cảnh lab giả định:** ứng dụng đặt hàng có frontend `https://staging.example.test` và API dưới `/api`. Có ba user thử nghiệm: Alice và Bob ở tenant A, Chloe ở tenant B. Dữ liệu giả gồm `ORDER-A` của Alice, `ORDER-B` của Bob và `ORDER-C` của Chloe. Bạn được phép **quan sát HTTP, chạy test an toàn và passive scan**, không chạy active scan ngoài phạm vi phê duyệt.

### 15.1. Nhiệm vụ

1. Viết ba hành trình browser: khách chưa đăng nhập; Alice đăng nhập và xem đơn A; Bob đăng nhập và thử xem đơn A.
2. Định nghĩa hai ca API riêng cho một route không đi qua UI và một ca phân quyền khác tenant.
3. Cho biết cần quan sát gì ở ZAP History và Browser DevTools để xác nhận browser thực sự qua proxy.
4. Xây inventory method+route gắn với role, response và test assertion; phân biệt request quan sát với kiểm chứng chính sách.
5. Chỉ ra ít nhất bốn loại dữ liệu phải che trước khi lưu/chia sẻ HAR.
6. Giải thích vì sao sau ba journey không được tuyên bố “ZAP đã quét toàn bộ API”.

### 15.2. Gợi ý hành trình và kết quả mong đợi

**Journey J-GUEST:** mở trang chủ và trang đăng nhập. Lưu `GET /`, `GET /login` (nếu có); xác nhận không nhận dữ liệu đơn hàng riêng tư. Không thử các chức năng thay đổi trạng thái.

**Journey J-ALICE:** đăng nhập bằng tài khoản test, mở danh sách đơn và chi tiết `ORDER-A`. Xác nhận ZAP thấy request login và `GET /api/orders`, `GET /api/orders/{id}` theo hành vi thực tế; assert nội dung hiển thị chỉ chứa tài nguyên được phép.

**Journey J-BOB:** tạo **browser context mới** cho Bob, dùng session độc lập, thử đọc `ORDER-A` bằng luồng UI/API được phép. Kiểm tra chính sách không cho Bob nhìn thấy dữ liệu Alice; `403` hoặc `404` chỉ có ý nghĩa khi biết tài nguyên tồn tại và Alice đọc được.

Hai ca API có thể là: một webhook sandbox có chữ ký test và một yêu cầu Chloe đọc `ORDER-A` ở tenant khác. Nếu webhook tạo sự kiện có tác động, phải dùng mock/sandbox và fixture có thể reset. Không gửi request giả đến nhà cung cấp thật.

### 15.3. Bảng mẫu để người học hoàn thiện

| Journey | Role | Request quan sát | Assertion | Kết luận giới hạn |
| --- | --- | --- | --- | --- |
| J-GUEST | Guest | Trang home/login | Không có dữ liệu đơn riêng | Chỉ xác minh luồng guest đã chạy |
| J-ALICE | Customer A | List + detail A | Đúng đơn A | Đường API có thể tiếp cận trong phiên A |
| J-BOB | Customer B | Detail A | Không nhận dữ liệu A | Một ca kiểm tra quyền A/B đạt nếu fixture hợp lệ |
| J-WEBHOOK | Sandbox service | Webhook test | Chữ ký sai bị từ chối | Chỉ cho webhook sandbox |
| J-CHLOE | Customer khác tenant | Detail A | Không nhận dữ liệu tenant A | Một ca kiểm tra ranh giới tenant |

**Bài tập mở rộng:** nếu sau khi thu traffic, inventory có `GET /api/orders/{id}` nhưng không có `POST /api/orders/{id}/cancel`, hãy đề xuất hai cách làm tăng coverage: tạo đơn giả đúng trạng thái để nút hủy xuất hiện; và chạy test API an toàn được phép cho thao tác hủy. Giải thích vì sao **không có traffic** không đồng nghĩa **không có endpoint**.

### 15.4. Câu hỏi kiểm tra hiểu biết

**Câu 1.** Một test dùng Supertest gọi Express app trong cùng process, tất cả assertion đều đạt, nhưng ZAP không có request. Test có sai không?

**Trả lời:** không nhất thiết. Test có thể đúng về xử lý handler mà không tạo HTTP request qua mạng; nó **không đạt mục tiêu thu thập traffic qua ZAP**. Cần test HTTP qua proxy thật hoặc ghi rõ đây là nguồn kiểm thử không có capture mạng.

**Câu 2.** Browser DevTools ghi 50 request và ZAP ghi 40 request. Có thể kết luận “ZAP bỏ sót 20% endpoint”?

**Trả lời:** không. 50 request có thể gồm asset, các lần gọi lặp, host ngoài scope, cache, service worker hoặc đường dùng transport khác. Cần đối chiếu từng **host/method/route/context**, không dùng tỷ lệ tổng request làm route coverage.

**Câu 3.** Một request Bob đọc tài nguyên A trả `404`; có thể kết luận đã kiểm tra BOLA thành công?

**Trả lời:** cần xác nhận `ORDER-A` tồn tại và Alice đọc được, policy yêu cầu Bob bị từ chối và response không làm lộ dữ liệu. Chỉ `404` mà không có đối chứng có thể là do sai ID, thiếu fixture hoặc routing.

**Câu 4.** CodeQL báo SQL injection ở `/api/search`, nhưng ZAP không có URL đó trong Sites. Có thể đóng finding là false positive?

**Trả lời:** không. Đây là **khoảng trống quan sát**. Cần kiểm tra route từ code/spec, bản deploy, feature flag, role/fixture và thử hành trình được phép. Việc xác minh đúng/sai của finding SQL injection còn phụ thuộc source→sink, driver và cách tham số hóa.

**Câu 5.** HAR không có response body thì chắc chắn không chứa bí mật?

**Trả lời:** không. Query string, cookie, Authorization header, signed URL, redirect và metadata vẫn có thể chứa secret. Chỉ chia sẻ sau khi đã kiểm tra và lọc theo chính sách.

## 16. Checklist trước khi kết luận hoạt động discovery hoàn tất

- [ ] Target, host, vai trò, môi trường và thời hạn kiểm thử đã được chủ sở hữu chấp thuận?
- [ ] Chỉ dùng tài khoản và dữ liệu giả, tránh dịch vụ sản xuất không thuộc scope?
- [ ] Browser/test runner thực sự đi qua ZAP proxy; đã đối chiếu bằng một request chuẩn?
- [ ] Với HTTPS, CA ZAP được tin cậy **trong môi trường lab** mà không bỏ qua TLS tùy tiện?
- [ ] Đã ghi journey/test ID, commit, role, tenant, feature state và fixture cần thiết?
- [ ] Có hành trình guest, đăng nhập, phân quyền nhiều chủ thể, logout/expired session khi phù hợp?
- [ ] Các bước UI quan trọng có assertion; không chỉ dựa vào status của một request?
- [ ] API tests tạo **traffic qua mạng thật**, hoặc được ghi rõ nếu chạy in-process/mock?
- [ ] Đã xem xét cache, service worker, network intercept, proxy bypass và request từ host ngoài scope?
- [ ] Đã có kế hoạch cho GraphQL operation, WebSocket frames, webhook và background jobs nếu thuộc hệ thống?
- [ ] Inventory giữ **method+route**, vai trò, response class, trạng thái và test assertion?
- [ ] Đã so với spec/code và ghi các route còn thiếu coverage?
- [ ] Đã phân biệt “đã quan sát”, “đã test chức năng”, “đã test bảo mật” và “đã active scan”?
- [ ] ZAP passive scan được hiểu đúng; active scan chỉ thực hiện khi được cho phép riêng?
- [ ] Raw HAR/ZAP session và log không bị công khai; token/PII đã được xử lý theo chính sách?
- [ ] Những finding Semgrep/CodeQL được đối chiếu route/runtime mà không tự suy “không thấy traffic = false positive”?
- [ ] CI có báo **analysis incomplete** khi proxy/capture/test/fixture lỗi và có cleanup dù job thất bại?
- [ ] Báo cáo nêu giới hạn phạm vi, người phụ trách và bước cần làm tiếp thay vì tuyên bố “toàn bộ ứng dụng an toàn”?

**Ghi nhớ:** thu thập lưu lượng từ browser journey và bộ kiểm thử giúp biến những tương tác thực với ứng dụng thành **bằng chứng khám phá bề mặt** có thể truy vết. ZAP proxy cho biết request/response nào đã đi qua điểm quan sát; DevTools/HAR và test assertion giúp đối chiếu hành vi; code/spec cùng Semgrep/CodeQL chỉ ra những đường có thể tồn tại nhưng chưa được kích hoạt. Khi giữ đúng **scope, danh tính, trạng thái, an toàn dữ liệu và giới hạn coverage**, nhóm DevSecOps có thể chọn phép thử DAST hợp lý và tích hợp discovery vào CI/CD mà không nhầm “đã thấy lưu lượng” với “đã chứng minh an toàn”.
