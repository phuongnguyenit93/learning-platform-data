# Đặt giới hạn thời gian, độ sâu và số lượng yêu cầu

## Mục tiêu bài học

**DAST (Dynamic Application Security Testing)** kiểm tra ứng dụng đang chạy bằng cách khám phá URL, gửi HTTP request và quan sát phản hồi. Với một ứng dụng có nhiều route, phân trang, bộ lọc tìm kiếm, API và luồng đăng nhập, số request mà scanner có thể tạo ra lớn hơn nhiều so với số trang ban đầu. Nếu không đặt giới hạn, một phiên crawl hoặc active scan có thể kéo dài, sinh lưu lượng không cần thiết, làm thay đổi dữ liệu thử hoặc ảnh hưởng đến sức khỏe dịch vụ.

Trong chương **Cấu hình DAST** thuộc module **DEVSECOPS_SAST_DAST**, bài này giải thích cách đặt và kiểm chứng ba nhóm giới hạn cốt lõi: **thời gian**, **độ sâu khám phá** và **số lượng yêu cầu**. Ví dụ tập trung vào **OWASP ZAP** và CI/CD. Kết quả DAST được phối hợp với **SAST bằng Semgrep và CodeQL**: việc quét nhanh và an toàn vẫn phải nêu rõ phạm vi đã kiểm tra và những khoảng trống còn lại.

Học xong, bạn có thể:

- Phân biệt giới hạn **thời gian tổng**, thời gian cho từng công đoạn, **độ sâu crawler** và **ngân sách HTTP request**.
- Hiểu vì sao các giới hạn có liên quan nhưng **không thay thế nhau**.
- Ước lượng tải quét cho web, SPA và API có phân trang hoặc nhiều tham số.
- Chọn giới hạn riêng cho spider, AJAX Spider, passive scan và active scan.
- Thiết lập điều kiện dừng vì vượt phạm vi, quá tải, thay đổi dữ liệu hoặc lỗi xác thực.
- Đo request thực tế và độ phủ, không nhầm job thành công với ứng dụng đã được kiểm thử đầy đủ.
- Ghi policy và báo cáo để triển khai DAST có kiểm soát trong CI/CD.

## 1. Ba loại giới hạn giải quyết ba vấn đề khác nhau

| Loại giới hạn | Câu hỏi được trả lời | Ví dụ | Điều giới hạn **không** bảo đảm |
| --- | --- | --- | --- |
| **Thời gian** | Scanner được phép chạy đến khi nào? | Crawl tối đa 5 phút; toàn job tối đa 20 phút | Không tự chặn số request lớn trong vài giây |
| **Độ sâu** | Crawler được theo bao nhiêu bước liên kết hoặc mở rộng từ điểm bắt đầu? | Chỉ đi tối đa 3 cấp khám phá | Không giới hạn số URL tại mỗi cấp |
| **Số request** | Tổng bao nhiêu yêu cầu HTTP được phép gửi? | Tối đa 800 request trong phiên test | Không bảo đảm tốc độ tức thời hoặc an toàn của từng request |

Ngoài ba giới hạn trên, cần đặt **tốc độ (RPS)**, **số request đồng thời (concurrency)**, **timeout cho từng request**, **số lần retry**, **allowlist phạm vi** và **điều kiện dừng khẩn cấp**.

Ví dụ, một spider với độ sâu bằng 1 vẫn có thể phát hiện 20.000 URL từ một trang danh mục. Ngược lại, quét 500 request trong vòng 10 giây vẫn có thể vượt sức chịu đựng của môi trường staging. Đặt thời gian 15 phút cũng không ngăn scanner thử một endpoint xóa dữ liệu ngay trong phút đầu.

**Nguyên tắc:** phải áp dụng đồng thời hạn mức **thời gian + độ sâu + tổng request + tốc độ/đồng thời + phạm vi/chính sách hành động**, rồi đo xem công cụ thật sự tuân thủ tới đâu.

## 2. Hiểu vòng đời của một phiên DAST

Không phải toàn bộ thời gian hoặc request của DAST đều đến từ một quá trình. Một pipeline thông dụng gồm:

~~~mermaid
flowchart TD
    A["Xác nhận phạm vi, quyền và budget"] --> B["Deploy staging và health check"]
    B --> C["Chuẩn bị phiên, dữ liệu và tài khoản thử"]
    C --> D["Crawl HTML / AJAX / import OpenAPI"]
    D --> E["Passive scan trên lưu lượng đã quan sát"]
    E --> F{"Active scan có được phép?"}
    F -->|Không| G["Tổng hợp coverage và finding"]
    F -->|Có| H["Active scan trên endpoint được duyệt"]
    H --> G
    G --> I["Triage, retest, cleanup và báo cáo CI/CD"]
~~~

Mỗi giai đoạn có đặc trưng khác nhau:

| Giai đoạn | Tạo HTTP request? | Loại ngân sách cần chú ý |
| --- | --- | --- |
| Health check, đăng nhập, thiết lập fixture | Có | Thời gian chuẩn bị, số request và quyền |
| Traditional Spider/crawler HTML | Có | Độ sâu, số liên kết/URL, thời gian, request count và RPS |
| AJAX Spider/browser-driven crawl | Có | Thời gian trình duyệt, số action, URL, state change và request count |
| Import OpenAPI | Đọc spec có thể không tạo request API nghiệp vụ ngay | Số operation được đưa vào phạm vi và tác động lúc gửi request thực |
| Passive scan | Bản thân bước phân tích message đã thu thập không gửi payload thử chủ động | Thời gian xử lý hàng đợi, bộ nhớ và số message |
| Active scan | Có, có thể gửi nhiều biến thể request | Tổng request, thời gian, rule, concurrency, rate và endpoint được phép |
| Retest và báo cáo | Có thể có request kiểm chứng | Phần budget dành riêng cho xác minh, cleanup và log |

**Phân biệt quan trọng:** passive scanner có thể phân tích dữ liệu mà không tự phát request thử nghiệm, nhưng bước **spider/proxy thu thập dữ liệu** vẫn tạo lưu lượng. Khi ZAP Automation Framework báo một job hoàn tất, không mặc định tổng tải đã ngừng nếu còn browser, job khác, request bất đồng bộ hoặc passive queue đang xử lý. Cần kiểm tra trạng thái của toàn pipeline.

## 3. Giới hạn thời gian: nhiều đồng hồ, không chỉ timeout của CI

Một phiên kiểm tra thường có các mốc:

1. **Timeout request:** thời gian tối đa chờ một kết nối hoặc phản hồi HTTP.
2. **Giới hạn thời gian crawl:** thời lượng được phép dùng để khám phá URL.
3. **Giới hạn thời gian active scan:** thời gian chạy các phép thử chủ động.
4. **Thời gian chờ passive scan:** thời gian để các message trong hàng đợi được phân tích.
5. **Hạn cuối tổng của job:** bao gồm khởi tạo công cụ, đăng nhập, khám phá, quét, xuất báo cáo và dọn dữ liệu.

### 3.1. Xác định deadline chung

Giả sử một job CI có ngân sách tối đa **25 phút**. Không nên phân bổ đủ 25 phút cho riêng active scan rồi hy vọng vẫn còn thời gian tạo báo cáo. Một kế hoạch minh họa:

| Công đoạn | Ngân sách tối đa |
| --- | ---: |
| Health check và phiên test | 3 phút |
| Spider và thu thập API | 6 phút |
| Passive scan và xử lý hàng đợi | 3 phút |
| Active scan được duyệt | 8 phút |
| Xuất báo cáo, cleanup và dự phòng | 5 phút |
| **Tổng** | **25 phút** |

Đây là số giả định cho một hệ thống thử nhỏ, **không phải mặc định phù hợp cho mọi ứng dụng hoặc ZAP**. Nếu bước crawl hoàn tất sớm, có thể cân nhắc chuyển phần thời gian còn lại theo chính sách; nếu đến mốc cứng, phải dừng an toàn và ghi **scan incomplete** cho giai đoạn chưa hoàn thành.

### 3.2. Timeout cho từng request

Nếu timeout quá ngắn, scanner có thể ghi lỗi kết nối dù ứng dụng đang xử lý bình thường; nếu quá dài, một endpoint treo có thể chiếm worker và kéo dài job. Cần đo thời gian phản hồi bình thường, phân vị p95/p99 và đặc tính endpoint. Timeout cũng không phải hạn mức chống quá tải: nhiều request đồng thời chờ 30 giây vẫn có thể chiếm kết nối/database.

**Các trạng thái cần phân biệt:**

- **Completed:** bước đã chạy hết các công việc được lên kế hoạch trong giới hạn.
- **Time-limited:** dừng vì hết thời gian; có thể đã xử lý một phần.
- **Timeout error:** một request hoặc công đoạn lỗi do chờ quá lâu.
- **Stopped for safety:** dừng sớm vì sức khỏe dịch vụ, vượt phạm vi hoặc tác động dữ liệu.
- **Authentication failed:** scan chưa vào được luồng cần kiểm tra dù đồng hồ vẫn chạy.

Không báo “không có lỗ hổng” nếu active scan bị cắt ở phút thứ hai mà chưa kiểm tra các endpoint quan trọng.

## 4. Độ sâu khám phá: phải hiểu cách crawler định nghĩa

**Độ sâu crawl (crawl depth)** thường nói tới số bước mở rộng từ một điểm khởi đầu trong đồ thị liên kết/khám phá, nhưng chi tiết đếm và ngữ nghĩa của giới hạn phụ thuộc loại crawler và phiên bản công cụ.

Ví dụ khái niệm:

~~~mermaid
flowchart TD
    H["Trang chủ: mức 0"] --> P["/products: mức 1"]
    H --> A["/account: mức 1"]
    P --> D["/products/42: mức 2"]
    P --> S["/search: mức 2"]
    A --> O["/orders: mức 2"]
    D --> R["/reviews/42: mức 3"]
    O --> X["/orders/1001: mức 3"]
~~~

Nếu chính sách chỉ cho khám phá **tối đa mức 2** theo mô hình trên, các URL ở mức 3 không được mở rộng. Tuy nhiên, một công cụ có thể đánh số khác nhau hoặc xử lý redirect/form/action theo quy ước riêng, nên phải **kiểm tra log và tài liệu phiên bản đang dùng**.

### Độ sâu liên kết khác độ sâu thư mục trong URL

Không thể lấy số dấu gạch chéo trong path làm độ sâu crawl:

- Trang chủ có thể liên kết trực tiếp đến **/api/v1/orders/1001/lines/3**, tuy path dài nhưng chỉ một bước phát hiện.
- Trang /shop có thể dẫn qua nhiều trang phân trang cùng một path **/search?page=n**; độ sâu liên kết có thể tăng dù cấu trúc path không đổi.
- API không có HTML link nên crawler dựa vào liên kết có thể **không tìm thấy**, dù endpoint nằm ngay sau một cấp URL.

### Độ sâu và độ rộng là hai chiều riêng

Trang /products có 1.000 liên kết tới sản phẩm. Giới hạn độ sâu 2 vẫn có thể cho phép khám phá 1.000 trang ở mức kế tiếp. Để kiểm soát khối lượng cần bổ sung:

- Tổng URL/operation hoặc tổng request tối đa.
- Số URL con hoặc số action ở mỗi trang, nếu crawler hỗ trợ.
- Loại trừ tham số tạo vô số trạng thái như session ID, timestamp hoặc bộ lọc không giới hạn.
- Chuẩn hóa/canonicalization có kiểm chứng, tránh gộp sai route có ý nghĩa quyền khác nhau.
- Cho phép chọn trang mẫu đại diện theo loại chức năng.

**Không giảm depth chỉ để job xanh** nếu chức năng quan trọng bị bỏ sót. Khi giới hạn khiến đường đi hợp lệ ở mức sâu hơn không được phát hiện, hãy **seed trực tiếp endpoint được phê duyệt hoặc bổ sung OpenAPI/browser flow**, thay vì tăng độ sâu toàn cục không kiểm soát.

## 5. Nguy cơ bùng nổ URL và vòng lặp crawl

Một số ứng dụng sinh gần như vô hạn URL:

~~~text
/catalog?page=1
/catalog?page=2
/catalog?page=3
...
/search?q=a&sort=price&currency=VND
/search?q=a&sort=rating&currency=VND
/search?q=b&sort=price&currency=VND
...
/calendar?day=2026-01-01
/calendar?day=2026-01-02
...
~~~

Các trạng thái phiên, query ngẫu nhiên hoặc filter kết hợp có thể biến vài route thành hàng chục nghìn URL. Crawler còn có thể lặp khi canonicalization, redirect, parameter reordering hay phần mềm frontend tạo URL thay đổi theo thời gian.

| Dấu hiệu | Nguyên nhân có thể | Biện pháp kiểm soát |
| --- | --- | --- |
| URL tăng liên tục nhưng route mới rất ít | Phân trang hoặc query combinatorial | Giới hạn mẫu tham số, số trang và ngân sách URL |
| URL chứa session/token khác nhau | Session ID nhúng vào URL | Loại khóa biến động khỏi việc mở rộng nếu an toàn theo nghiệp vụ; không log secret |
| URL lặp do thứ tự query | Canonicalization chưa tốt | Chuẩn hóa có kiểm chứng nhưng giữ raw evidence |
| Redirect quay vòng | Cấu hình login/session/HTTPS lỗi | Giới hạn redirect, sửa xác thực và dừng vòng |
| Browser liên tục gọi API polling | SPA tự làm mới dữ liệu | Giới hạn thời gian/action, lọc request nền khi phù hợp |
| Lịch và ngày không có điểm cuối | Crawler mở trang theo ngày vô hạn | Giới hạn khoảng ngày, chọn fixture mẫu |
| File tĩnh và ảnh rất nhiều | Spider theo cả asset không cần DAST sâu | Lọc loại tài nguyên khi mục tiêu cho phép |

Tránh loại bỏ tất cả query parameter một cách mù quáng: **?owner=A** và **?owner=B** có thể ảnh hưởng phân quyền. Có thể gộp để đo route coverage, nhưng vẫn phải giữ mẫu biến thể quan trọng cho kiểm thử authorization và input validation.

## 6. Ngân sách số lượng yêu cầu: đếm đúng điều đang gửi

**Tổng số request (request budget)** là số HTTP request mà chương trình được phép gửi tới target trong một chiến dịch. Trước khi áp dụng, phải định nghĩa **cách đếm**:

- Request của health check và đăng nhập có tính vào tổng không?
- Mỗi retry được tính là một request mới không?
- Mỗi redirect sang URL mới có tính không? Nếu ngoài phạm vi, có phải dừng?
- Request do trình duyệt tự tải ảnh, JavaScript, font, API polling có tính không?
- Một lần active check sinh 20 payload thử thì tính 1 phép kiểm tra hay 20 request?
- Có nhiều runner/scanner dùng chung target; tổng ngân sách được cộng dồn như thế nào?

Để bảo vệ dịch vụ, lựa chọn thực tế thường là **đếm mọi request thực sự được gửi tới target**, kể cả retry và request phụ, theo quan sát ở proxy/gateway hoặc một bộ điều phối có khả năng cưỡng chế. Có thể tách thêm số request theo giai đoạn để phân tích hiệu quả.

### Ví dụ ngân sách tổng 900 request

| Nhóm | Dự trù tối đa |
| --- | ---: |
| Health, auth và fixture | 80 |
| Traditional Spider | 250 |
| Browser/AJAX exploration | 170 |
| Active scan được duyệt | 300 |
| Retest, cleanup và dự phòng | 100 |
| **Tổng** | **900** |

Nếu traditional spider dùng hết 250 request nhưng tìm được rất ít route mới, không nên tự tăng ngân sách mà không xem nguyên nhân: có thể scanner đang lặp bộ lọc hoặc nhận login page. Chuyển sang nhập OpenAPI hoặc ghi luồng có kiểm soát có thể hiệu quả hơn.

### Quan hệ giữa RPS, thời gian và tổng request

Đặt **R** là mức request/giây tối đa và **T** là thời gian gửi request (giây). Với một tốc độ ổn định ở mức R, số request tối đa có thể gửi xấp xỉ:

\[
N_{\mathrm{rate}} \approx R \times T
\]

Ví dụ giới hạn 2 request/giây trong 300 giây cho phép **khoảng 600 request** nếu luôn gửi ở mức đó. Nhưng phép tính này không thay thế **hard cap N**: cách triển khai rate limiter, burst, retry, nhiều worker hoặc request phía trình duyệt có thể làm số đếm thực tế khác. Nếu chính sách đặt N = 400, bộ điều phối phải chặn khi đạt 400 ngay cả khi vẫn còn thời gian.

Một mô hình điều kiện dừng dễ hiểu:

~~~text
Stop when ANY of the following is true:
  now >= absolute_deadline
  requests_sent >= global_request_budget
  health_or_error_threshold_breached
  target_outside_allowlist
  unexpected_state_change
  operator_cancel_requested
~~~

Đây là pseudocode chính sách, **không phải các khóa cấu hình được ZAP tự động hiểu**.

### RPS không bằng concurrency

Với request mất trung bình 2 giây:

- Giới hạn **1 request đồng thời** có thể làm tốc độ thấp hơn 1 request/giây.
- Giới hạn **10 request đồng thời** vẫn có thể tạo tải lớn nếu mỗi request tốn tài nguyên nặng.
- Giới hạn **2 request/giây** không tự bảo đảm chỉ có 2 request đang xử lý.

Nên đặt đồng thời **RPS, concurrency, timeout, request budget** và giám sát sức khỏe hệ thống. Với nhiều runner, cần giới hạn **tổng** ở cấp môi trường, không chỉ theo từng container ZAP.

## 7. Mỗi loại scanner cần giới hạn riêng

### 7.1. Traditional Spider của ZAP

Spider dựa trên liên kết có thể cần cấu hình các giới hạn **độ sâu, thời lượng, số trang/URL con, scope và luồng xác thực** tùy phiên bản. Đọc tài liệu của phiên bản ZAP/Automation Framework đang dùng để chọn đúng field, vì tên tham số và cách tính có thể khác giữa giao diện, API, script và addon.

**Tình huống:** từ trang /catalog, spider gặp hàng nghìn sản phẩm. Thay vì cho phép crawl toàn bộ, có thể chỉ cho phép một số mẫu URL đại diện ở staging, tách API spec để bao phủ các route chưa xuất hiện trong liên kết.

### 7.2. AJAX Spider hoặc browser-driven crawl

Crawler dùng trình duyệt phải được giới hạn theo **thời gian, action/state và phạm vi request**. Một lần tải trang có thể gọi hàng chục API, kể cả background polling; vì vậy “một action” không đồng nghĩa “một HTTP request”.

Phải chú ý:

- SPA chuyển route ở phía client mà URL HTTP trên mạng có thể không thay đổi.
- Đăng nhập và refresh token tạo request phụ.
- Click vào nút có thể kích hoạt POST hoặc DELETE.
- JavaScript có thể tải tài nguyên từ miền ngoài phạm vi.
- Browser có thể vẫn có request chưa hoàn thành khi runner dừng click.

Nếu browser automation không cung cấp hard cap request toàn cục, cần **proxy hoặc gateway đo và chặn** theo ngân sách thật.

### 7.3. Passive scan

Passive scan phân tích lưu lượng thu thập được. Với lượng message lớn, hàng đợi passive có thể tiếp tục xử lý sau khi spider đã dừng. Cần giới hạn **thời gian chờ drain queue** và kiểm tra liệu tất cả message dự định đã được phân tích chưa.

**Không được ghi là passive scan hoàn tất** nếu job bị cắt trước khi queue được xử lý và không có bằng chứng về độ phủ. Trong báo cáo nên tách “số request thu thập” và “số message đã được passive analyzer xử lý”.

### 7.4. Active scan

Active scan có thể gửi nhiều biến thể request tới cùng một endpoint. Số lượng request phụ thuộc rule, tham số, phương thức, phiên, cấu hình và cách scanner tái thử. Do đó không suy từ **10 endpoint × 5 rule = 50 request**.

Nên:

1. Chỉ quét các endpoint/method nằm trong danh sách được phép.
2. Loại các action tạo giao dịch thật, xóa tài nguyên hoặc gửi thông báo ngoài ý muốn.
3. Giới hạn rule/phép thử theo rủi ro và mục tiêu, thay vì bật tất cả mặc định.
4. Đặt thời gian tối đa và số request được giám sát riêng cho active scan.
5. Giảm concurrency và tốc độ trên endpoint nặng; dùng fixture và môi trường cô lập.
6. Dừng khi có nhiều HTTP 429/5xx, rủi ro trạng thái hoặc ngưỡng sức khỏe bị vượt.
7. Lưu tình trạng **các rule nào thực sự chạy xong**, tránh diễn giải “đã active scan hết”.

**Quan trọng:** một tùy chọn ZAP đặt thời lượng job không mặc nhiên là hard cap tổng request. Để bảo đảm chính sách có thể cưỡng chế, phải kiểm tra các tính năng thực tế của công cụ/phiên bản và dùng lớp kiểm soát bổ sung khi cần.

## 8. Thiết kế policy ngân sách có thể kiểm chứng

Một policy tốt phải xác định **cả ý định và cơ chế cưỡng chế**:

| Nhóm policy | Giá trị minh họa | Cơ chế cần xác minh |
| --- | --- | --- |
| Môi trường | staging cô lập | Scanner được cấu hình đúng base URL và DNS |
| Host/path/method | Chỉ host được duyệt; loại thanh toán và xóa dữ liệu | Context/allowlist và kiểm tra redirect |
| Thời gian tổng | 25 phút | Deadline ở bộ điều phối, có cleanup dự phòng |
| Crawl timeout | 6 phút | Cấu hình spider/browser và watchdog |
| Active timeout | 8 phút | Cấu hình scan và kiểm tra trạng thái dừng |
| Max crawl depth | 3 mức theo crawler | Kiểm tra URL thực được duyệt trong history |
| Max total requests | 900 | Bộ đếm HTTP thực và hard-stop |
| Rate | 2 RPS tới target | Throttle/proxy/gateway áp dụng lên mọi worker |
| In flight | Không quá 2 | Semaphore hoặc giới hạn concurrency chung |
| Retry | Ít, chỉ với request phù hợp | Retry policy, backoff, đếm lại request |
| Abort | 429 kéo dài, 5xx, latency, out-of-scope | Monitoring và cơ chế kill/stop |

### Mẫu YAML quản trị nội bộ

~~~yaml
dast_budget_plan:
  application: demo-shop
  environment: isolated-staging
  approval: SEC-DAST-EXAMPLE
  owner: shop-platform

  scope:
    base_url: https://staging-shop.example.test
    allowed_paths:
      - /
      - /search
      - /api/products
      - /api/cart
    excluded_paths:
      - /api/payments/live
      - /admin/delete
    follow_external_redirects: false

  hard_limits:
    overall_minutes: 25
    max_total_http_requests: 900
    requests_per_second: 2
    max_in_flight: 2

  phase_limits:
    setup_minutes: 3
    spider_minutes: 6
    max_spider_depth: 3
    passive_drain_minutes: 3
    active_minutes: 8
    cleanup_and_reporting_minutes: 5

  safety:
    data: synthetic-only
    stop_on_out_of_scope: true
    stop_on_unexpected_write: true
    stop_on_health_regression: true
    retry_budget_included: true

  evidence:
    count_requests_at: controlled-proxy-or-gateway
    record_scan_coverage: true
    redact_auth_headers: true
~~~

**Đây chỉ là định dạng policy minh họa**, không phải YAML Automation Framework/ZAP chạy trực tiếp. Các trường như max_total_http_requests, max_in_flight hay max_spider_depth **không được mặc định có cùng tên hoặc được ZAP hỗ trợ nguyên dạng**. Một pipeline thực phải ánh xạ từng mục sang các tùy chọn hiện có hoặc bộ điều phối/proxy bên ngoài, sau đó kiểm nghiệm khả năng dừng.

## 9. Áp dụng trong OWASP ZAP: phân biệt tham số và bảo đảm thực tế

ZAP có thể được điều khiển qua giao diện, API, script hoặc **Automation Framework**, với các job liên quan như spider, passive scan wait, active scan và report. Tên tham số/các tùy chọn cụ thể tùy phiên bản và addon; không tự suy ra một trường được hỗ trợ chỉ vì tồn tại trong policy nội bộ.

### Quy trình cấu hình an toàn

1. Tạo **context** chỉ bao gồm host/path được phê duyệt; kiểm tra URL ngoại lệ.
2. Thiết lập tài khoản thử, trạng thái đã đăng nhập và cách phát hiện phiên mất hiệu lực.
3. Chọn phương pháp khám phá: traditional spider, browser/AJAX hoặc nhập OpenAPI.
4. Cấu hình giới hạn crawl được công cụ hỗ trợ: **thời lượng và độ sâu**, kèm giới hạn bổ sung nếu có.
5. Xác định khi nào phải chờ passive scan hoàn tất, và **timeout chờ** được áp dụng ra sao.
6. Nếu được duyệt, cấu hình active scan với rule/endpoint, thời lượng và tải phù hợp.
7. Áp dụng **hard cap request, RPS và concurrency** ở lớp có thể đo/cưỡng chế, nếu ZAP không hỗ trợ trực tiếp.
8. Chạy thử rất ngắn và kiểm tra HTTP history, gateway logs và stop conditions.
9. Sau đó mới đưa vào pipeline CI/CD có monitoring, báo cáo và cleanup.

### Ví dụ lệnh baseline ở môi trường có quyền

Một số bản phân phối ZAP cung cấp script **zap-baseline.py** cho phép chạy spider giới hạn thời gian rồi passive scan. Ví dụ:

~~~bash
# Chỉ minh họa cho staging được cấp phép.
# Xác minh cách hiểu -m của đúng bản ZAP đang dùng.
zap-baseline.py -t https://staging-shop.example.test -m 3 -r baseline-report.html
~~~

Ở các bản script thông dụng, tham số **-m** liên quan thời lượng spider tính theo phút; nó **không phải giới hạn tuyệt đối số request** và không nên được coi là **deadline cứng của toàn container/pipeline**. Lệnh baseline cũng **không tương đương active scan**. Hãy xem help và tài liệu tương ứng với bản ZAP trước khi chạy và điều chỉnh theo chính sách tổ chức.

Không chạy ví dụ trên production hoặc host không thuộc quyền kiểm thử. Tên miền **example.test** chỉ dùng làm placeholder.

### Vì sao cấu hình đủ không đồng nghĩa giới hạn đã có hiệu lực?

Một job có thể ghi “max duration 5 phút” nhưng:

- Browser vẫn phát request nền sau khi một bước kết thúc.
- Nhiều runner quét chung host, tổng request vượt hạn mức.
- Scanner tự retry khi gặp lỗi và không tính vào chỉ tiêu nội bộ.
- Một proxy khác hoặc lớp kiểm thử tích hợp tạo thêm request.
- Crawler đã gửi nhiều request trước khi nhận tín hiệu stop.

Vì vậy phải có kiểm chứng ở nơi **quan sát request thực tế** (ví dụ proxy/gateway/log trong quyền truy cập). Nếu cần hard cap tuyệt đối, cơ chế cưỡng chế phải ngăn request mới trước khi gửi; một bộ đếm cập nhật chậm chỉ phát hiện vượt ngưỡng sau khi sự việc đã xảy ra.

## 10. Quản lý lỗi, retry và phản hồi giới hạn tải

### 10.1. HTTP 429 và Retry-After

Khi target trả **429 Too Many Requests**, đó thường là dấu hiệu rate limit/quota. Nếu phản hồi có **Retry-After**, cần tôn trọng thời gian mà server yêu cầu và làm giảm tải; không tăng số luồng để “hoàn thành cho kịp”. Nhiều 429 liên tục cho thấy ngân sách/cấu hình cần được giảm hoặc lượt kiểm thử nên dừng.

### 10.2. Retry phải được tính trong ngân sách

Ví dụ request A thất bại do timeout rồi scanner thử lại hai lần; về mặt tải lên server có thể đã có **ba request**, ngay cả khi phía client chỉ ghi một “test case”. Nên giới hạn retry, backoff và không tự động retry những POST/DELETE có thể đã tạo side effect.

Một request bị timeout phía client **không chứng minh server chưa xử lý**. Trước khi retry thao tác ghi, phải hiểu idempotency, request ID và trạng thái tài nguyên.

### 10.3. Dừng do sức khỏe dịch vụ

Các ngưỡng dừng nên được chủ dịch vụ phê duyệt và đo ở staging:

| Tín hiệu | Phản ứng |
| --- | --- |
| Số HTTP 429 tăng kéo dài | Giảm tốc/tạm dừng, không bù tải bằng retry |
| Tỷ lệ 5xx tăng hoặc latency cao hơn baseline | Giảm tải, đánh giá log và dừng nếu vượt chính sách |
| CPU, memory, connection pool hoặc queue vượt ngưỡng | Dừng theo runbook và thông báo owner |
| Token hết hạn, 401/403 liên tục ngoài dự kiến | Dừng khám phá, sửa phiên; không quét mù |
| Có request tới host ngoài allowlist | Ngắt ngay; rà redirect và chính sách header/secret |
| Tạo đơn hàng/giao dịch/email bất ngờ | Dừng ngay và kiểm tra dữ liệu/test account |
| Chạm deadline hoặc request budget | Dừng và xuất kết quả phần đã hoàn thành |

### 10.4. Cẩn trọng với độ sâu và request đến API bên thứ ba

Một liên kết từ website có thể trỏ sang dịch vụ thanh toán, IdP, analytics, CDN hoặc môi trường vendor. **Không tăng depth hoặc cho follow external redirect** để quét các nơi đó nếu chưa có quyền riêng. Nếu một endpoint nội bộ gọi API đối tác, nên dùng stub/sandbox được phê duyệt để tránh tạo tác động ngoài phạm vi.

## 11. Theo dõi số đếm và độ phủ thực tế

Một báo cáo DAST đáng tin cần tách **ngân sách được cấp**, **đã tiêu thụ** và **phạm vi được phân tích**.

| Chỉ số | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Planned max requests | 900 | Trần cho phép |
| Actual HTTP requests | 720 | Số request thực ghi nhận ở proxy/gateway |
| Crawler URLs discovered | 120 | URL mới được tìm thấy |
| Distinct method + route | 36 | Số operation đã quan sát theo phương pháp chuẩn hóa |
| Authenticated operations | 22/30 planned | Phần có request hợp lệ với role thử |
| Active tested operations | 12 | Đơn vị đã nhận phép active scan phù hợp |
| Max observed crawl depth | 3 | Độ sâu theo cách crawler ghi nhận |
| Elapsed time | 18 phút | Thời gian job |
| Passive queue remaining | 0 | Hàng đợi còn hay đã xử lý xong |
| Incomplete/excluded operations | 18 | Khoảng trống do giới hạn, scope hoặc lỗi |

### Tại sao số URL và số request khác nhau?

Một URL có thể nhận nhiều request để đăng nhập, lấy dữ liệu, kiểm tra các giá trị khác nhau hoặc thử nhiều rule. Một route cũng có thể có GET, POST và DELETE với tác động hoàn toàn khác. Số URL tìm được **không** cho biết số request hay độ sâu kiểm thử của từng operation.

### Cách tính độ phủ operation

Nếu inventory có 40 operation **được phép** kiểm thử trong kỳ và DAST đã kiểm tra 28 operation theo tiêu chí đã thống nhất:

\[
Coverage_{operation} = \frac{28}{40} \times 100\% = 70\%
\]

Tỷ lệ 70% **không** có nghĩa hệ thống an toàn 70%. Phải ghi rõ 12 operation còn lại chưa được kiểm tra do role, điều kiện dữ liệu, ngân sách, bị loại trừ hay công cụ thiếu hỗ trợ.

Nên đo nhiều mức:

- **Discovered:** scanner biết operation/URL.
- **Reached:** đã gửi request và nhận phản hồi thực từ ứng dụng, không chỉ login page.
- **Passive-analyzed:** message đã được passive scanner xử lý.
- **Active-tested:** phép thử chủ động phù hợp đã được thực hiện và kết thúc.
- **Verified:** finding được triage hoặc test được xác minh.

**Không gộp các trạng thái** này thành một ô “DAST passed”.

## 12. Thiết kế ngân sách theo mức ưu tiên

Khi budget hữu hạn, nên ưu tiên theo rủi ro và độ phủ nghiệp vụ thay vì chỉ thứ tự URL.

### Ví dụ: 4 nhóm route

| Nhóm route | Mức quan trọng | Chiến lược khi bị giới hạn |
| --- | --- | --- |
| Đăng nhập, xác thực, phân quyền | Cao | Chuẩn bị account/role thử; dành budget cho negative cases hợp lệ |
| API nhận dữ liệu và upload | Cao | Chọn request mẫu, rule phù hợp và dữ liệu tổng hợp |
| Trang nội dung công khai và tìm kiếm | Trung bình | Crawl chọn mẫu; tránh vòng filter/phân trang vô hạn |
| Tài nguyên tĩnh | Thấp nếu không có logic nhạy cảm | Kiểm tra cấu hình/headers phù hợp, giảm crawl sâu |

Một thiết kế có thể dùng **2 vòng**:

1. **Vòng nhanh trên PR:** ít phút, phạm vi endpoint thay đổi và mẫu trọng yếu, chủ yếu kiểm tra khởi động, cấu hình/auth, passive scan; nếu cần active phải theo phê duyệt và tác động.
2. **Vòng sâu sau merge/định kỳ:** nhiều thời gian hơn, đầy đủ các role, API spec và bộ rule được duyệt, có giám sát chặt.

Việc chỉ kiểm tra “đường dẫn thay đổi” có thể bỏ sót lỗi do cấu hình gateway, thư viện chung hoặc luồng liên dịch vụ. Kết hợp kết quả SAST và lịch quét toàn bộ để bổ sung phần chưa được kiểm tra.

### Phân bổ theo mục tiêu, không theo công cụ

Nếu API báo cáo có vai trò admin quan trọng nhưng crawler chưa đăng nhập được, cấp thêm thời gian cho spider anonymous ít ý nghĩa. Nên sửa profile auth hoặc import request hợp lệ trước, rồi chuyển budget sang endpoint ưu tiên.

## 13. CI/CD: điều kiện hoàn tất và trạng thái cần báo

Ví dụ sơ đồ:

~~~mermaid
flowchart LR
    A["PR / merge"] --> S["SAST: Semgrep + CodeQL"]
    S --> B["Build + deploy staging"]
    B --> H["Health/auth + budget check"]
    H --> D["ZAP discovery với depth/time/request limits"]
    D --> P["Passive scan + queue drain"]
    P --> Q{"Active scan được phép?"}
    Q -->|Có| X["Active scan trong ngân sách"]
    Q -->|Không| R["Coverage + findings"]
    X --> R
    R --> G{"Completed / incomplete / safety stop?"}
    G --> F["Policy gate và ticket có bằng chứng"]
~~~

Một hệ thống CI cần phân biệt ít nhất:

| Trạng thái | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| **COMPLETED_NO_FINDINGS** | Đã hoàn thành phép kiểm tra được lên lịch, không có finding | Báo phạm vi và giới hạn; không gọi là chứng nhận an toàn |
| **COMPLETED_WITH_FINDINGS** | Đã hoàn thành, có cảnh báo | Triage theo rule và policy |
| **INCOMPLETE_TIME_LIMIT** | Hết thời gian trước khi các công việc cần thiết xong | Báo coverage thiếu, lên lịch bổ sung hoặc điều chỉnh kế hoạch |
| **INCOMPLETE_REQUEST_LIMIT** | Đạt trần request | Bảo vệ dịch vụ đã đúng; ghi phần không được scan |
| **INCOMPLETE_AUTH** | Session/token không hợp lệ, thiếu role | Sửa config, không coi 401/403 là kết quả an toàn |
| **FAILED_TOOL_OR_ENV** | Tool, mạng, API hoặc môi trường lỗi | Tách khỏi finding bảo mật, kiểm tra lại pipeline |
| **STOPPED_FOR_SAFETY** | Có dấu hiệu quá tải/vượt phạm vi/tác động dữ liệu | Không tự retry; thông báo owner và làm theo runbook |

**Hoàn tất trong hạn mức** và **đã kiểm thử đủ phạm vi** là hai tiêu chí riêng. Nếu depth=2 khiến một nghiệp vụ quan trọng ở cấp sâu hơn không được quan sát, dù crawler kết thúc bình thường, báo cáo vẫn cần ghi **coverage gap**.

### Bằng chứng tối thiểu trong artifact

- Repository/commit, bản deploy, URL target và môi trường đã duyệt.
- ZAP version, addon/automation config revision và profile xác thực.
- Thời điểm bắt đầu, kết thúc, giới hạn thời gian từng giai đoạn và lý do dừng.
- Độ sâu cấu hình và độ sâu đã ghi nhận, số URL/route/method quan sát.
- Tổng request thực, RPS/concurrency quan sát, response 401/403/429/5xx.
- Tỷ lệ operation/role dự kiến so với đã kiểm tra, số phần thiếu.
- Danh sách rule/passive/active được áp dụng, tình trạng hoàn tất.
- Finding kèm request/response **đã khử cookie/token/bí mật** và kết luận triage.

## 14. Bài tập tính toán và lựa chọn cấu hình

Giả sử staging của một ứng dụng có:

- 1 trang chủ liên kết tới 25 trang danh mục.
- Mỗi trang danh mục liên kết tới 40 trang sản phẩm khác nhau.
- 12 operation API cần login được liệt kê trong OpenAPI.
- Công cụ có thời gian tối đa 15 phút, hard cap 500 HTTP request và rate limit 2 RPS trên **toàn bộ target**.

**Câu hỏi 1:** Nếu crawler đi tới trang sản phẩm (mức 2 theo ví dụ) và mỗi URL cần một request, số request lý thuyết chỉ để tải các trang HTML là bao nhiêu, trước redirect/tài nguyên phụ?

Tổng tối thiểu theo sơ đồ giả định: **1 + 25 + 25 × 40 = 1.026 request**. Con số vượt hard cap 500, cho dù depth chỉ bằng 2. Điều này cho thấy **depth cap không phải request cap**.

**Câu hỏi 2:** Chỉ nhờ giới hạn 2 RPS, có thể chắc chắn trong 15 phút không vượt 500 request không?

Không. 15 phút = 900 giây; 2 RPS liên tục có thể tương ứng **khoảng 1.800 request**, cao hơn 500. Cần **hard cap 500** và để ngân sách dùng chung giữa crawler, auth, API và scan. Bộ đếm thực cần tính cả request phụ.

**Câu hỏi 3:** Nên ưu tiên cách nào để tăng độ phủ operation?

Giải pháp hợp lý có thể là giới hạn một số trang sản phẩm đại diện, nhập **12 operation OpenAPI** và dùng tài khoản thử hợp lệ để gọi request mẫu. Giữ nguồn bằng chứng rằng các URL sản phẩm không được crawl hết. Không tự động gửi POST/DELETE nguy hiểm chỉ vì được liệt kê trong OpenAPI.

**Câu hỏi 4:** Scanner hết 500 request sau 8 phút và có 3 finding. Trạng thái nên là gì?

Không nên ghi “scan completed” cho toàn bộ kế hoạch nếu chưa xong. Ghi **INCOMPLETE_REQUEST_LIMIT**, liệt kê phạm vi đã kiểm tra, ba finding cần xác minh và các operation chưa được scan. Giới hạn bảo vệ đã hoạt động đúng nhưng độ phủ chưa đầy đủ.

**Câu hỏi 5:** Vì sao tăng độ sâu lên 5 chưa chắc có ích?

Nếu ứng dụng phân trang/lặp query, tăng depth có thể chỉ tạo thêm biến thể URL mà không tăng route quan trọng. Trước tiên kiểm tra các operation/role đang thiếu, chọn seed URL/API spec và điều chỉnh budget theo rủi ro.

## 15. Những lỗi cấu hình thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Chỉ đặt timeout của CI | Scanner có thể gửi quá nhiều request trước deadline | Thêm request cap, RPS, concurrency và stop rule |
| Chỉ đặt depth | Một cấp có thể chứa hàng nghìn URL | Giới hạn tổng URL/request và chống vòng lặp |
| Coi độ dài path là độ sâu | Sai ngữ nghĩa khám phá | Đọc crawler depth và log thực |
| Dùng cùng một budget cho nhiều runner mà không phối hợp | Tổng lưu lượng vượt trần | Cơ chế đếm/cưỡng chế toàn cục, tuần tự hóa khi cần |
| Không tính retry, redirect và traffic trình duyệt | Số thực lớn hơn báo cáo | Đo request thực ở lớp proxy/gateway |
| Tăng worker để bù HTTP 429 | Gây tải và có thể khóa phiên | Backoff, giảm tốc và dừng theo policy |
| Đặt active scan lên mọi endpoint | Tạo giao dịch, xóa dữ liệu hoặc gọi bên thứ ba | Giới hạn method/path/rule, dùng sandbox và fixture |
| Dừng passive scan khi queue còn lớn | Thiếu phân tích các message đã thu thập | Chờ drain có timeout và báo thiếu độ phủ |
| Mất login session nhưng không phát hiện | Chỉ quét lớp 401/403 hoặc trang login | Smoke test auth và health theo role |
| Xem scan timeout là “0 lỗi” | False negative về báo cáo | Phân loại incomplete/failed và ghi coverage |
| Không lưu phiên bản cấu hình ZAP | Không tái hiện được số lượng request | Version hóa policy, tool và addon |

## 16. Checklist trước khi triển khai cấu hình DAST

**Phạm vi và an toàn**

- [ ] Chỉ có host, path, method và môi trường đã được phê duyệt.
- [ ] Đã loại endpoint có tác động lớn, dịch vụ bên thứ ba và redirect ngoài phạm vi.
- [ ] Dùng tài khoản/tenant và dữ liệu tổng hợp; có người phụ trách dừng quét.
- [ ] Có kiểm soát trạng thái phiên, tốc độ, tài nguyên và điều kiện dừng.

**Ngân sách và công cụ**

- [ ] Có deadline tổng và thời gian riêng cho crawl, passive queue, active, báo cáo.
- [ ] Định nghĩa depth theo crawler đang dùng; không nhầm path depth.
- [ ] Có hard cap request thực, tính cả retry, redirect và browser traffic.
- [ ] Có giới hạn RPS, concurrency, timeout và retry; không chỉ dựa vào depth/time.
- [ ] Đã xác minh từng cấu hình được ZAP/Automation Framework phiên bản hiện tại hỗ trợ; các hạn mức chưa hỗ trợ được cưỡng chế bên ngoài.
- [ ] Có bộ đếm/người giám sát nhận biết request ngoài phạm vi, 429/5xx và thay đổi dữ liệu.

**Kết quả và CI/CD**

- [ ] Báo cáo số request/URL/operation thực tế và thời gian/độ sâu đã dùng.
- [ ] Phân biệt discovered, reached, passive-analyzed, active-tested và verified.
- [ ] Mọi giai đoạn bị cắt bởi ngân sách đều được báo incomplete, không mặc nhiên pass.
- [ ] Có bằng chứng request/response được khử bí mật, tool/rule version và commit/deploy.
- [ ] Có kế hoạch bổ sung độ phủ cho endpoint chưa kiểm tra được.
- [ ] Retest và xử lý finding tuân theo đúng phạm vi, không tự nới limit khi có lỗi.

## Ghi nhớ

Giới hạn **thời gian** bảo vệ lịch chạy, **độ sâu** kiểm soát cách mở rộng liên kết và **số request** bảo vệ ngân sách tương tác với ứng dụng. Ba giới hạn là **bổ sung, không thay thế nhau**: vẫn cần rate limit, concurrency, phạm vi, xác thực và điều kiện dừng vì sức khỏe hệ thống. Với ZAP, hãy kiểm tra tham số thực của phiên bản đang dùng và đo request ở nơi có thể cưỡng chế giới hạn. Khi budget hết, dừng đúng chính sách và báo **phạm vi đã quét cùng các khoảng trống**; không đánh đồng “quét kết thúc” với “đã kiểm thử đầy đủ”. Sự minh bạch đó giúp kết quả DAST kết hợp hiệu quả với SAST trong quy trình CI/CD.
