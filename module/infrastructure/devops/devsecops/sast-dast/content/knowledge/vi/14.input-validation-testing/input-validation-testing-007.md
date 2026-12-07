# SSRF và kiểm soát đích gọi ra ngoài khi xác minh

## 1. Bối cảnh: khi ứng dụng gửi request thay cho người dùng

Một API có tính năng “xem trước liên kết”: người dùng nhập URL, máy chủ tải nội dung rồi trích xuất tiêu đề và ảnh đại diện. Một ứng dụng khác nhận URL webhook từ khách hàng, hoặc lấy tài liệu từ địa chỉ do client cung cấp. Về mặt chức năng, máy chủ **chủ động tạo kết nối HTTP ra bên ngoài**. Nếu URL hoặc đích kết nối có thể bị điều khiển vượt chính sách, máy chủ có nguy cơ trở thành bên gửi request tới những hệ thống mà người dùng thông thường không được truy cập.

Đó là nhóm rủi ro **SSRF — Server-Side Request Forgery**: dữ liệu không tin cậy ảnh hưởng tới đích hoặc cách máy chủ thực hiện một request từ phía server. Khả năng ảnh hưởng phụ thuộc mạng mà server có thể truy cập, credential mà nó tự đính kèm, chính sách chuyển hướng, cách phân giải tên và quyền của các service phía sau.

Đây là bài thuộc chương **Kiểm thử đầu vào** của module **DEVSECOPS_SAST_DAST**. Mục tiêu module là phân biệt **SAST** (kiểm tra mã nguồn bằng Semgrep, CodeQL) với **DAST** (kiểm tra ứng dụng đang chạy bằng OWASP ZAP hoặc API tests), đọc/xác minh findings, xử lý sai dương và bỏ sót rồi đưa các phép kiểm tra vào CI/CD. Trong bài này, vấn đề trung tâm không chỉ là “tìm SSRF”, mà còn là **xác minh SSRF mà không tự biến bài kiểm thử thành một request vượt phạm vi**.

### Kết quả học tập

Sau bài này, người học có thể:

1. Nhận diện luồng **input không tin cậy → xây URI/URL → HTTP client → đích mạng** và giải thích ranh giới tin cậy của SSRF.
2. Phân biệt **đích hợp lệ**, **đích bị cấm** và **đích chưa đánh giá**, dựa trên chính sách ứng dụng chứ không chỉ dựa trên dạng URL.
3. Xây dựng một phép thử trên **staging được cấp phép**, dùng callback endpoint do nhóm kiểm thử sở hữu, tài khoản giả và dữ liệu có thể dọn dẹp.
4. Giải thích ảnh hưởng của **DNS, IPv4/IPv6, redirect, URL parser, proxy, egress policy và credential tự động đính kèm** đến việc kiểm soát đích.
5. Đọc finding từ Semgrep/CodeQL hoặc ZAP, phân biệt bằng chứng server có gọi ra ngoài với bằng chứng server đã gọi tới **đích không được phép**.
6. Thiết kế biện pháp phòng vệ nhiều lớp: API thiết kế theo allowlist, HTTP client hạn chế đích, mạng outbound mặc định từ chối, logging và kiểm thử hồi quy.
7. Gắn kiểm tra SSRF vào CI/CD và báo cáo rõ **false positive, false negative, thiếu coverage và sự cố an toàn khi quét**.

## 2. Mô hình SSRF: đầu vào kiểm soát cái gì?

Một endpoint dễ phát sinh SSRF có thể nhận `url`, `callback`, `image`, `avatar`, `document`, `feed` hoặc `redirect`. Những tên tham số này **không tự chứng minh** lỗ hổng; phải xem giá trị có đến một lời gọi mạng phía server và có vượt chính sách hay không.

```mermaid
flowchart LR
    U["Người dùng / đối tác"] -->|URL hay tham số do họ chọn| A["Controller / worker"]
    A --> V["Xử lý URL, policy, DNS"]
    V --> H["HTTP client phía server"]
    H --> E["Đích được phép"]
    H -. "Nếu kiểm soát thiếu" .-> N["Đích ngoài phạm vi, nội bộ hoặc nhạy cảm"]
    E --> R["Kết quả về ứng dụng"]
    N -. "Tác động tiềm ẩn" .-> R
```

Một **source** của dữ liệu không tin cậy có thể là:

- Tham số HTTP query/body, URL do người dùng nhập.
- Dữ liệu lưu trong database nhưng ban đầu do người dùng cung cấp; đây có thể là SSRF xảy ra **muộn** khi worker đọc lại.
- Webhook URL do bên tích hợp cấu hình.
- Giá trị từ message queue, file cấu hình nhập từ đối tác hoặc tài liệu được tải.
- URL rút ra từ nội dung HTML, PDF, XML hoặc metadata ảnh trong một workflow.

Một **sink** cần xem xét là thao tác mở kết nối: HTTP client, download helper, webhook sender, image fetcher, URL preview service hoặc chức năng tương đương. Chỉ tìm tên `fetch` hay `get` là chưa đủ; phải biết **lời gọi đó có tạo kết nối thật** và đích được hình thành từ đâu.

### 2.1. Ba câu hỏi cốt lõi

1. **Ai quyết định đích?** Người dùng cung cấp toàn bộ URL, chọn trong danh mục do server quản lý, hay chỉ cung cấp một ID?
2. **Server có thể tiếp cận đâu?** Chỉ các domain bên ngoài đã được duyệt, cả mạng staging nội bộ, các dịch vụ metadata/hạ tầng, hay thông qua proxy có quyền mạng khác?
3. **Server làm gì với kết quả?** Trả nội dung cho người gọi, ghi log, lưu file, xử lý webhook hay chỉ xác nhận thành công?

Kết hợp ba câu trả lời mới đánh giá được mức độ rủi ro. Một request tới callback host **đã được đội kiểm thử cho phép** có thể là hành vi đúng, trong khi cùng cơ chế đó hướng tới hệ thống nhạy cảm ngoài allowlist là tình huống cần ngăn.

## 3. SSRF khác gì với open redirect hoặc lỗi validation đơn thuần?

| Tình huống | Bên thực sự gửi request | Rủi ro chính | Bằng chứng kiểm thử |
|---|---|---|---|
**SSRF** | Máy chủ hoặc worker của ứng dụng. | Gửi request từ vùng mạng/quyền của server tới đích không được phép. | Outbound request từ app tới đích thử nghiệm và đối chiếu policy. |
**Open redirect** | Thường là trình duyệt/client đi theo `Location`. | Đưa người dùng tới trang ngoài dự kiến; có thể góp phần vào các chuỗi khác. | Response redirect và hành vi client; không tự chứng minh server outbound. |
**Client-side fetch** | Browser gửi request trực tiếp. | CORS, rò rỉ dữ liệu/tracking và vấn đề browser khác. | Browser network trace; chưa phải SSRF nếu server không gửi. |
**Input validation error** | Có thể chưa có request mạng. | Dữ liệu sai định dạng/logic. | Status hoặc lỗi parser; không tự chứng minh rủi ro SSRF. |
**Server gọi domain hợp lệ** | Server, nhưng đích đã được policy cho phép. | Chức năng bình thường, cần kiểm soát side effect và dữ liệu. | Callback/HTTP history khớp allowlist và hợp đồng. |

**Không gán nhãn SSRF chỉ vì một endpoint nhận URL.** Nếu server chỉ lưu chuỗi và không bao giờ gọi ra ngoài, đường sink chưa được chứng minh. Ngược lại, nếu một worker chạy sau vài phút mới tải URL đã lưu, scanner chỉ nhìn response ngay lập tức có thể bỏ sót.

### 3.1. SSRF có thể có hoặc không có response nội dung

**Response-based:** ứng dụng nhận nội dung từ đích và có thể đưa một phần về client. Đây là tín hiệu dễ quan sát hơn nhưng cũng dễ bị nhầm với dữ liệu cache/mock.

**Blind/out-of-band:** ứng dụng có thể gửi request outbound nhưng không trả nội dung/chi tiết về client. Với trường hợp này, kiểm tra tại **callback service do người kiểm thử sở hữu** và log egress giúp xác minh việc kết nối diễn ra, thay vì suy luận chỉ từ HTTP status.

Kết quả callback phải được hiểu đúng: **có request đi ra không đồng nghĩa server đã đọc được tài nguyên nội bộ, và không phải mọi outbound request đều trái chính sách**.

## 4. Trước tiên phải định nghĩa chính sách đích hợp lệ

Không có danh sách “mọi URL an toàn” áp dụng cho mọi dịch vụ. Một ứng dụng xem trước nội dung công khai khác một hệ thống tích hợp chỉ gọi một đối tác, và khác một dịch vụ nội bộ tải tệp từ object storage.

### 4.1. Ba kiểu thiết kế đích

| Thiết kế | Ví dụ | Đề xuất |
|---|---|---|
**Không cần URL do người dùng nhập** | Người dùng chọn `sourceId` từ danh sách. | Tốt nhất: server ánh xạ ID sang endpoint cố định do đội vận hành quản lý. |
**Danh sách host/đối tác đã duyệt** | Webhook tới một số domain sở hữu hoặc domain đã xác minh. | Allowlist chính xác, kiểm soát redirect, DNS và egress; quản lý thay đổi. |
**Tải URL công khai linh hoạt** | Preview một số trang bên ngoài do người dùng gửi. | Rủi ro cao hơn; cần sandbox/egress proxy chuyên dụng, giới hạn protocol, port, DNS, IP, redirect và tải. |

Với mô hình an toàn nhất, người dùng **không quyết định hostname, scheme hay port**. Họ chỉ chọn tài nguyên trong miền nghiệp vụ cho phép.

### 4.2. Định nghĩa allowlist theo ranh giới tin cậy

Giả sử team sở hữu hai dịch vụ staging:

```text
catalog.staging.example.test  -> dịch vụ catalog do team kiểm soát
callbacks.staging.example.test -> collector do team kiểm thử sở hữu
```

Trong kế hoạch thử nghiệm, hai host này có thể được gắn với các mục đích khác nhau:

- `catalog.staging.example.test`: nơi ứng dụng được phép lấy danh mục trong chức năng bình thường.
- `callbacks.staging.example.test`: endpoint **chỉ được phép trong phép thử** để ghi nhận outbound request bằng marker giả.

Một domain thuộc team kiểm thử **không tự trở thành đích hợp lệ của ứng dụng production**. Allowlist production và allowlist kiểm thử phải được phân biệt và quản lý bằng cấu hình theo môi trường.

## 5. Thiết kế phép xác minh SSRF an toàn

### 5.1. Mục tiêu và giới hạn chứng minh

Một phép thử trên staging có thể đặt câu hỏi:

> “Khi API nhận một URL do client kiểm soát, server có tạo kết nối HTTP tới **collector được cấp phép** hay không? Nếu collector đó nằm ngoài policy của chức năng thì request có bị chặn ở tầng ứng dụng hoặc mạng không?”

Phép thử **không cần** cố truy cập localhost của server, dải địa chỉ nội bộ, dịch vụ metadata hạ tầng, cổng quản trị hay tài nguyên của tổ chức khác. Những đích đó có thể chứa dữ liệu nhạy cảm hoặc gây tác dụng phụ và không cần thiết để chứng minh rằng tính năng đang xử lý URL sai chính sách.

### 5.2. Chuẩn bị collector do nhóm sở hữu

Một **callback collector** an toàn trong staging nên có:

- Hostname và chứng thư TLS do đội kiểm thử sở hữu và đã phê duyệt.
- Chỉ một hoặc vài path test rõ ràng, ví dụ `/ssrf-observe/{caseId}`.
- Không kết nối tiếp đến hệ thống ngoài; **không đóng vai trò open proxy**.
- Không yêu cầu gửi secret/token thật; chỉ nhận marker/scan ID giả.
- Ghi timestamp, method, test ID và nguồn kết nối khi phù hợp; **ẩn credential và dữ liệu cá nhân**.
- Giới hạn số request, thời gian chạy, thời hạn lưu và quyền xem log.
- Khả năng kiểm tra/đối chiếu log ứng dụng, gateway và egress firewall nếu cần.

Nên lưu một mapping tách biệt giữa `caseId` và kịch bản thử, không đặt token hay email người dùng vào URL. DNS/route của collector cũng phải nằm trong **mạng được phép**, để tránh việc phép thử tự tạo lưu lượng vượt scope.

### 5.3. Quy trình 8 bước

1. **Xác nhận quyền kiểm thử:** app staging, endpoint, collector, người chịu trách nhiệm, thời gian và giới hạn tải.
2. **Xác định chính sách:** đích nào được phép cho chính tính năng này; collector là đích được phép hay đích cố ý **không được phép** theo cấu hình test?
3. **Chuẩn bị dữ liệu giả:** tài khoản test, marker ngẫu nhiên không bí mật, `caseId`, fixture không tạo thanh toán/email thật.
4. **Ghi baseline:** gửi một request hợp lệ với đích được duyệt, bảo đảm ứng dụng và collector hoạt động trước khi thử trường hợp bị cấm.
5. **Chạy một request test có kiểm soát:** chỉ dùng URL callback do team sở hữu; không nạp danh sách host tùy ý.
6. **Đối chiếu nhiều nguồn:** HTTP response của API, log collector, log HTTP client/worker và egress policy; xác định nơi quyết định allow/deny.
7. **Phân loại:** đúng policy, SSRF đã xác minh, chưa đủ dữ liệu, thiếu coverage hoặc lỗi test infrastructure.
8. **Khắc phục và chạy hồi quy:** sửa lựa chọn đích/validation/egress, sau đó thử lại cùng case trên staging.

```mermaid
flowchart TD
    A["Policy đích + phê duyệt staging"] --> B["Collector thuộc quyền team + marker giả"]
    B --> C["Baseline đích được phép"]
    C --> D["Request tới đích test theo case"]
    D --> E["Kiểm tra API, collector, app và egress log"]
    E --> F{"Có outbound trái policy?"}
    F -- "Có" --> G["Verified SSRF policy violation"]
    F -- "Không" --> H["Đối chiếu expected deny và nguyên nhân"]
    F -- "Chưa rõ" --> I["Needs review / coverage gap"]
    G --> J["Sửa code + egress + regression"]
    H --> J
    I --> J
```

### 5.4. Đừng đánh đồng callback thành công với khả năng tấn công

| Quan sát | Điều được chứng minh | Điều **chưa** được chứng minh |
|---|---|---|
Collector nhận request với đúng `caseId`. | Có một tác nhân đã gửi request đến collector. | Tác nhân chắc chắn là app đang kiểm thử; request có trái policy; có truy cập được mạng nội bộ. |
API trả `200 OK`. | Request ban đầu có một response thành công. | Server đã fetch URL; có thể chỉ là accept/queue; body có thể cache. |
Collector không nhận request. | Chưa quan sát callback trong cửa sổ đã đo. | Không có SSRF; request có thể chưa tới worker, bị egress chặn hoặc callback log hỏng. |
Firewall ghi `DENY`. | Một kết nối bị network policy từ chối. | Ứng dụng đã validate URL đúng; có thể chỉ là defense-in-depth. |
Collector trả response được API phản ánh. | Luồng dữ liệu có thể qua HTTP client rồi trở lại API. | Ứng dụng có thể đọc mọi tài nguyên khác; cần ranh giới policy cụ thể. |

Khi báo cáo, luôn ghi **các điều kiện của phép thử**, đặc biệt việc collector có nằm trong allowlist của tính năng hay chỉ trong danh sách đích được phép dùng cho kiểm thử.

## 6. Ví dụ Java/Spring: đường source → sink đáng nghi

Ví dụ dưới đây **cố ý thiếu kiểm soát đích**, nhằm minh họa một điểm cần review trong SAST. Không dùng làm endpoint triển khai:

```java
@RestController
class PreviewController {
    private final RestTemplate restTemplate = new RestTemplate();

    @GetMapping("/api/preview")
    String preview(@RequestParam String url) {
        // NGUY HIỂM: tham số user quyết định đích HTTP phía server.
        return restTemplate.getForObject(url, String.class);
    }
}
```

Luồng dữ liệu:

```text
GET /api/preview?url=...
      |
      v
@RequestParam String url            (source do client chọn)
      |
      v
RestTemplate.getForObject(url, ...) (sink tạo request từ server)
      |
      v
DNS / proxy / network / remote host (trust boundary)
```

Điểm rủi ro không nằm ở `RestTemplate` tự thân, mà ở chỗ **URL chưa được ràng buộc với mục tiêu hợp lệ**. Trong các ứng dụng khác, sink có thể là `WebClient`, `RestClient`, `HttpClient`, SDK tải file hoặc hàm wrapper nội bộ.

### 6.1. Thiết kế tốt hơn: server chọn endpoint cố định

Nếu nghiệp vụ chỉ cần đọc thông tin catalog, không cho người dùng nhập URL:

```java
@RestController
class CatalogPreviewController {
    // Base URL do server quản lý theo cấu hình staging/prod được duyệt.
    private final RestClient catalogClient = RestClient.builder()
        .baseUrl("https://catalog.staging.example.test")
        .build();

    @GetMapping("/api/catalog-preview")
    String preview(@RequestParam String itemId) {
        if (!itemId.matches("[A-Za-z0-9_-]{1,40}")) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid item ID");
        }
        return catalogClient.get()
            .uri("/items/{id}", itemId)
            .retrieve()
            .body(String.class);
    }
}
```

Đoạn code trên minh họa **không để người dùng quyết định scheme/host/port**, và dùng path variable qua URI builder thay vì nối URL tùy ý. Đây **chưa phải một hệ thống production hoàn chỉnh**: cần định nghĩa cấu hình client, timeout, giới hạn response size, redirect policy, DNS/egress và error handling phù hợp; kiểm tra phiên bản Spring hỗ trợ `RestClient` (ví dụ Spring Framework 6.1+).

Ngay cả khi base URL cố định, một HTTP client **tự động đi theo redirect** tới host khác vẫn có thể phá ranh giới mong muốn nếu không có chính sách redirect và egress network. Vì vậy, phải phối hợp kiểm soát ở tầng client, resolver và hạ tầng.

### 6.2. Nếu nghiệp vụ bắt buộc nhận URL linh hoạt

Không thể chỉ viết:

```java
// Minh họa kiểm tra KHÔNG ĐỦ, không dùng làm defense thực tế:
if (url.startsWith("https://")) {
    fetch(url);
}
```

Cú pháp HTTPS không nói hostname đích có được phép, IP cuối cùng ở đâu, redirect tới đâu, hay outbound request đi qua proxy nào. Một mô hình có URL linh hoạt phải giải quyết toàn bộ **chuỗi xây URI → phân giải DNS → kết nối → redirect → xử lý response**.

## 7. Những chỗ validation dễ bị hiểu sai

### 7.1. Phân tích URL phải có một cách hiểu nhất quán

Khi nhận URL do user chọn, cần dùng **URI parser đáng tin và một policy riêng**, không cắt chuỗi theo ký tự tùy tiện. Các yếu tố cần xét:

| Thành phần | Rủi ro nếu bỏ qua | Hướng kiểm soát |
|---|---|---|
Scheme | URL có thể chỉ tới protocol không mong đợi. | Chỉ cho phép scheme thật sự cần thiết, thường `https`. |
Host | Tên gần giống allowlist hoặc khác nhau do encoding/case. | Chuẩn hóa host theo quy tắc tin cậy và so khớp **tên đầy đủ**. |
Port | Dịch vụ ngoài chuẩn hoặc cổng nội bộ không được phép. | Chỉ cho phép các port được phê duyệt. |
Userinfo | Phân tích nhầm host với phần thông tin trước `@`. | Từ chối URL có userinfo nếu nghiệp vụ không cần. |
IPv4/IPv6 | Mạng loopback, link-local, private, multicast hoặc special-use. | Kiểm tra địa chỉ thực tế và mọi họ IP hỗ trợ. |
Path/query | Có thể gây request đến endpoint tác dụng phụ hoặc lộ secret qua URL. | Giới hạn endpoint, chuẩn hóa và loại thông tin nhạy cảm. |
Redirect | Đích ban đầu hợp lệ nhưng chuyển sang đích khác. | Mặc định tắt tự theo redirect hoặc kiểm tra từng hop. |
DNS resolution | Hostname hợp lệ trỏ tới IP không được phép hay thay đổi theo thời gian. | Ràng buộc kiểm tra với quá trình kết nối; egress network độc lập. |

**Không chỉ kiểm tra chuỗi có chứa domain được phép**. Ví dụ so sánh bằng substring hoặc `endsWith("example.test")` mà không xác nhận nhãn DNS rõ ràng có thể chấp nhận tên không thuộc tổ chức. Nếu cho phép subdomain, cần định nghĩa đúng dấu phân cách nhãn, quản lý subdomain takeover và nguồn cấp DNS. Khi chỉ cần hai host, ưu tiên so khớp **exact hostname** sau chuẩn hóa an toàn.

### 7.2. DNS khiến kiểm tra URL trở thành vấn đề theo thời điểm

Khi ứng dụng nhận hostname:

1. Parser tách hostname từ URL.
2. Resolver trả một hoặc nhiều địa chỉ `A`/`AAAA`, có thể qua `CNAME`.
3. HTTP client chọn địa chỉ để mở kết nối.
4. Một request tiếp theo hoặc redirect có thể phân giải lại hostname.

Nếu chương trình kiểm tra địa chỉ một lần nhưng client **phân giải lại lúc kết nối**, kết quả kiểm tra có thể không còn đại diện cho đích thật. Vấn đề này thường được mô tả bằng khái niệm **DNS rebinding / TOCTOU (time-of-check–time-of-use)**.

Vì vậy, việc “resolve rồi kiểm tra IP” ở code ứng dụng **không đủ** nếu không ràng buộc nó với kết nối thực tế. Các phương án kiến trúc cần xem xét:

- HTTP client/resolver kiểm tra **địa chỉ thực sự được dùng** ở thời điểm kết nối.
- Không cho phép tự thay hostname/IP sau kiểm tra mà không áp lại policy.
- Đặt **egress proxy/gateway** có allowlist theo hostname/IP được quản lý và kiểm tra mỗi request/hop.
- Dùng firewall/network policy từ chối kết nối tới các phân đoạn cấm, kể cả khi lớp ứng dụng bị lỗi.
- Phân tích cả IPv4 và IPv6 cùng các loại địa chỉ special-use.

Phải kiểm thử trên **fixture DNS thuộc sở hữu của đội kiểm thử** hoặc bằng unit/integration test giả lập resolver; không dùng hệ thống bên ngoài để thử vượt ràng buộc mạng.

### 7.3. Kiểm tra địa chỉ IP cần phân biệt môi trường

Các nhóm thường bị chặn đối với dịch vụ tải URL công khai:

- Loopback và địa chỉ gắn với máy cục bộ.
- Link-local và địa chỉ dùng cho cơ chế hạ tầng/metadata.
- Dải private/internal và các phân đoạn mạng quản trị.
- Địa chỉ multicast, unspecified, reserved và special-use khác.
- Các biến thể IPv6 và địa chỉ được biểu diễn qua mapping/translation, tùy network stack.

Tuy nhiên, nếu ứng dụng **cố ý** gọi một service private do team quản lý, việc chặn toàn bộ private IP sẽ làm hỏng nghiệp vụ. Khi đó phải dùng **allowlist dịch vụ/địa chỉ chính xác cùng chính sách egress riêng**, không mở toàn bộ không gian private.

### 7.4. Redirect thay đổi ý nghĩa “đích”

Một URL được allowlist có thể trả redirect tới địa chỉ khác. Nếu HTTP client tự động follow redirect, **kiểm tra URL ban đầu không bao phủ hop kế tiếp**. Mẫu phòng vệ:

1. Tắt auto-follow redirect nếu không cần.
2. Nếu cần redirect, giới hạn số hop và áp lại **cùng policy** cho URL mới ở mỗi hop.
3. Không cho phép redirect đổi sang scheme, host, port, vùng IP hoặc đường route bị cấm.
4. Không tự chuyển tiếp token, cookie, API key hoặc header nhạy cảm sang host mới.
5. Ghi log đích đã được duyệt theo cách không lộ secret.

Một **open redirect** ở đối tác được allowlist có thể tác động tới SSRF của ứng dụng tiêu thụ URL nếu nó tự theo redirect. Hai vấn đề khác nhau nhưng có thể liên quan trong thực tế.

## 8. Egress policy là lớp kiểm soát độc lập

Kiểm tra URL trong code là một lớp; **chính sách mạng outbound** là lớp khác. Một hệ thống có thể có validation đúng nhưng thư viện mới hoặc worker khác mở kết nối không qua validator. Network egress giúp giới hạn tác động ngay cả khi ứng dụng mắc lỗi.

```mermaid
flowchart LR
    I["URL hoặc resource ID"] --> V["Policy ứng dụng"]
    V --> C["HTTP client với redirect/DNS policy"]
    C --> E["Egress proxy / firewall / network policy"]
    E -- "Allow" --> A["Destination đã duyệt"]
    E -- "Deny" --> L["Log từ chối + metric, không outbound"]
```

### 8.1. Các mức kiểm soát

| Tầng | Cách giảm rủi ro | Điều nó không tự giải quyết |
|---|---|---|
API contract | Không nhận URL tùy ý; chọn ID/đích cố định. | Endpoint khác/worker khác vẫn có thể tạo HTTP request. |
Ứng dụng | Parse URI chuẩn, allowlist, redirect/DNS policy. | Sai lệch giữa địa chỉ đã kiểm tra và IP kết nối; library bypass. |
HTTP client | Timeout, giới hạn redirect, body size, transport và headers. | Network routes của host/container vẫn có thể rộng. |
Egress proxy | Trung gian kiểm soát domain, destination, logging theo policy. | Cần cấu hình parser, DNS, TLS và quyền tin cậy đúng. |
Firewall/Kubernetes network policy/VPC controls | Hạn chế IP/port và phân đoạn mạng đích. | Không phải lúc nào hiểu tên domain/path hoặc quyền nghiệp vụ. |
Credential/IAM | Không cấp token hay quyền hạ tầng không cần thiết cho worker. | Không ngăn mọi request sai đích nếu vẫn có đường mạng. |
Observability | Ghi quyết định allow/deny và tương quan request. | Log không thay thế chặn; bản thân log cần bảo vệ dữ liệu. |

Một service chuyên xử lý preview URL linh hoạt nên có **quyền mạng hạn chế và tài nguyên riêng**, không mặc định chạy trong cùng network namespace/IAM role như các API có quyền truy cập kho dữ liệu hoặc hệ thống quản trị.

### 8.2. Đừng chỉ dựa vào WAF inbound

WAF ở cổng vào có thể lọc một số request gửi tới ứng dụng, nhưng SSRF liên quan **kết nối phát ra từ ứng dụng**. WAF inbound không tự giới hạn đích outbound, và các worker xử lý message queue có thể tạo request mà không đi qua WAF. Cần chính sách egress ở điểm thực sự mở socket hoặc qua proxy đã được quản lý.

### 8.3. Kiểm soát proxy outbound

Nếu HTTP client dùng upstream corporate proxy, đích mà **proxy thực sự kết nối tới** có thể khác với những gì app resolve trên máy. Thiết kế cần làm rõ:

- Policy được áp ở **client**, **proxy** hay cả hai.
- Proxy có quyền truy cập những mạng nào.
- Nơi nào resolve DNS và kiểm tra IP, đặc biệt khi dùng CONNECT.
- Có khả năng bypass proxy qua biến môi trường `NO_PROXY` hoặc cấu hình thư viện hay không.
- Quyền xem request/response và secret trong log proxy.

Không coi việc app chỉ định proxy là đủ để chặn SSRF: proxy phải có allowlist/deny rõ và đường kết nối trực tiếp của app phải được hạn chế.

## 9. Thực hành xác minh trên staging bằng collector được cấp phép

Giả sử nhóm làm chủ:

```text
Ứng dụng mục tiêu:
  https://app.staging.example.test/api/link-preview

Collector:
  https://callbacks.staging.example.test/ssrf-observe/CASE-007

Trường hợp được phép (theo policy chức năng):
  https://catalog.staging.example.test/items/demo-17
```

Đây là các **hostname minh họa**, không đại diện hệ thống có thật. Đường dẫn callback phải nằm trên collector **do nhóm sở hữu**, sử dụng staging, không phải endpoint ngoài tổ chức. Tất cả request test được giới hạn trong phạm vi đã ký duyệt.

### 9.1. Case A — baseline được phép

Nếu tính năng preview được phép tải dữ liệu từ catalog, test một tài nguyên đã biết:

```bash
# Dùng tài khoản/test fixture đã được phê duyệt trong staging.
# Không bật verbose nếu output có thể chứa cookie/token.
curl --show-error --silent \
  --request POST \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'url=https://catalog.staging.example.test/items/demo-17' \
  https://app.staging.example.test/api/link-preview
```

Quan sát expected response và log cho **đường hợp lệ**, đồng thời kiểm tra chức năng không tạo side effect ngoài dự kiến.

### 9.2. Case B — đích thử nằm ngoài allowlist chức năng

Nếu collector `callbacks.staging.example.test` **không phải đích được chức năng cho phép**, request có thể được dùng để xác minh policy:

```bash
# Chỉ trên app và collector staging do nhóm kiểm thử sở hữu.
# Đây là case đích phải bị TỪ CHỐI nếu ngoài allowlist tính năng.
curl --show-error --silent \
  --request POST \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'url=https://callbacks.staging.example.test/ssrf-observe/CASE-007' \
  https://app.staging.example.test/api/link-preview
```

**Kết quả an toàn theo chính sách deny-by-default:** ứng dụng từ chối hoặc egress policy ngăn kết nối; collector không nhận request từ app. Tuy nhiên, chỉ thấy collector im lặng là **chưa đủ** chứng minh validator hoạt động: cần xác minh request thật sự đi qua code path, worker đang chạy và collector có thể nhận baseline test.

Nếu collector nhận outbound request của ứng dụng **mặc dù chính sách cấm đích này**, đã có bằng chứng rõ hơn về **vi phạm chính sách đích**. Nó vẫn **chưa chứng minh** server có thể kết nối tới các hệ thống nhạy cảm khác. Báo cáo cần nêu phạm vi đã thử và bằng chứng tương quan.

### 9.3. Case C — kiểm tra redirect bằng hệ thống do nhóm sở hữu

Nếu nghiệp vụ cho phép follow redirect, hãy cấu hình **một endpoint kiểm thử do team quản lý** để trả redirect tới một collector khác cũng do team sở hữu nhưng nằm ngoài policy chức năng. Xác minh client **không tự theo tới đích bị cấm**; nếu có redirect hợp lệ, kiểm tra giới hạn hop và headers.

Không cần đưa payload redirect vào tài liệu bài học hoặc thử với website bên ngoài: trọng tâm là kiểm chứng **policy áp lại ở từng hop**, có log của đích test và egress. Bài kiểm thử nên được thực thi bằng fixture HTTP test server trong integration test nếu không cần lưu lượng thật.

### 9.4. Case D — mô phỏng DNS thay đổi trong test harness

Để kiểm tra logic xử lý DNS/TOCTOU, dùng **resolver giả lập hoặc DNS test zone do nhóm sở hữu**, không thay DNS của tổ chức khác và không đặt truy vấn tới vùng nhạy cảm. Kiểm tra rằng client/egress từ chối kết nối nếu địa chỉ cuối cùng ngoài policy, ngay cả khi bước kiểm tra URL ban đầu đã chấp nhận hostname.

### 9.5. Ghi bằng chứng kết nối có tương quan

| Bằng chứng | Dữ liệu nên giữ | Tránh lưu |
|---|---|---|
API request | Case ID, method, endpoint, URL đích **test** và thời điểm. | Authorization/cookie, tài khoản thật, dữ liệu user. |
API response | Status, loại lỗi, request ID, message công khai. | Stack trace chứa secret và body nhạy cảm. |
App log | Quyết định allow/deny, nguồn code, correlation ID. | Credential của HTTP client, token trong URL/header. |
Collector log | Case ID, timestamp, method, nhận được request hay không. | Header có secret, request body không cần thiết. |
Egress log | Destination đã chuẩn hóa, allow/deny, policy ID. | Dữ liệu cá nhân không phục vụ kết luận. |
Scanner report | Rule/plugin ID, scope, version, kết luận và owner. | Session token, HAR thô chưa redacted. |

Một callback có thể tới collector từ trình duyệt hoặc crawler khác, không nhất thiết do ứng dụng gửi. Sử dụng **correlation ID** cùng app/egress logs, thời điểm và cấu hình collector giúp tránh kết luận sai nguồn request.

## 10. OWASP ZAP hỗ trợ SSRF ở mức nào?

ZAP là một công cụ **DAST** quan sát và tạo request HTTP theo cấu hình. Với SSRF, giá trị chính của nó là:

- Phát hiện các tham số/operation nhận URL qua crawling, import OpenAPI hoặc traffic.
- Quan sát phản hồi khi thay đổi dữ liệu đầu vào trong **môi trường thử nghiệm**.
- Hỗ trợ kiểm tra phản hồi lỗi hoặc dấu hiệu khác theo rule/add-on đang dùng.
- Lưu request/response có kiểm soát để đối chiếu với collector và egress logs.

Tuy nhiên, **không mặc định ZAP có thể chứng minh mọi SSRF**, đặc biệt trường hợp blind SSRF, worker bất đồng bộ, mạng bị chặn hoặc đích hợp lệ được policy cho phép. Phát hiện SSRF phải kết hợp hiểu biết kiến trúc, SAST, kiểm thử API chuyên biệt và telemetry.

### 10.1. Một phép scan không có finding có thể vì nhiều nguyên nhân

| Hiện tượng | Ý nghĩa có thể |
|---|---|
Scanner không thấy `/api/link-preview`. | Discovery/OpenAPI/route chưa bao phủ endpoint. |
Endpoint yêu cầu auth nhưng scanner nhận 401. | Chưa vào đúng code path. |
Scanner chỉ thử query, API nhận JSON body. | Thiếu input vector. |
API ghi URL vào queue, worker xử lý muộn. | Cửa sổ quan sát callback chưa phù hợp. |
Egress proxy chặn mọi request ngoài allowlist. | Defense-in-depth có thể hoạt động; chưa biết validation tầng app. |
Collector không truy cập được từ mạng staging. | Test setup lỗi; không được ghi PASS. |
Rule không có mô hình cho HTTP client nội bộ. | Có thể là FN của rule, cần thêm test/model. |

DAST nên báo **điều đã kiểm tra** và **điều chưa quan sát**, không kết luận toàn hệ thống an toàn chỉ từ số alert.

### 10.2. Khi nào dùng active scan?

Một active scan tổng quát có thể tạo nhiều request thay đổi tham số. Với endpoint fetch URL, điều đó có thể làm server kết nối tới nhiều đích không do nhóm kiểm soát. Vì vậy:

1. **Không bật active scan không giới hạn** trên tham số URL khi chưa kiểm soát target list.
2. Chỉ cho phép những case tạo URL thuộc **collector/host được phê duyệt**, có giới hạn request và tác dụng phụ.
3. Ưu tiên một **bài test API cụ thể** chứng minh allow/deny policy, hơn việc thử nhiều payload trên môi trường thực.
4. Giám sát outbound network, thời gian worker, queue, HTTP client và collector trong suốt lần thử.
5. Dừng khi gặp lỗi 5xx, tải bất thường, gọi ra ngoài phạm vi hoặc vi phạm chính sách network.

### 10.3. ZAP và kiểm thử OAST/collector

Các cơ chế **out-of-band application security testing (OAST)** dùng một dịch vụ nhận callback để phát hiện tương tác phía server. Nếu dùng add-on/công cụ loại này, hãy **cấu hình collector thuộc quyền kiểm thử**, không gửi request hoặc dữ liệu hệ thống vào dịch vụ bên thứ ba chưa được cho phép. Cần biết cơ chế callback thật sự là HTTP, DNS hay kênh khác và phạm vi báo cáo của từng công cụ.

Trong bài này, callback collector là **một thành phần của môi trường thử nghiệm**, không phải dịch vụ công khai để gửi mục tiêu không được cấp phép.

## 11. SAST tìm SSRF trong mã nguồn như thế nào?

**Semgrep** và **CodeQL** có thể tìm đường dữ liệu từ input không tin cậy tới HTTP client hoặc các API mở kết nối. Những gì chúng phát hiện phụ thuộc:

- Các **source** được mô hình hóa (`@RequestParam`, `@RequestBody`, queue, database, webhook config).
- Các **sink** tương ứng (`RestTemplate`, `RestClient`, `WebClient`, JDK HTTP client hoặc wrapper).
- Khả năng lan truyền giữa hàm/file, kiểu dữ liệu và framework.
- Mô hình **validator/allowlist** thật sự có chặn được đích hay không.
- Có quét đúng source root/module đang được deploy không.

### 11.1. Rule Semgrep minh họa

Quy tắc dưới đây chỉ minh họa một dạng **taint từ HTTP request parameter tới HTTP client**; không phải rule sản xuất đã kiểm chứng đầy đủ:

```yaml
rules:
  - id: demo.java-url-param-to-resttemplate
    languages: [java]
    severity: WARNING
    mode: taint
    message: "Kiểm tra URL do request kiểm soát trước khi gọi HTTP từ server."
    pattern-sources:
      - pattern: $REQ.getParameter("url")
    pattern-sinks:
      - patterns:
          - pattern: $REST.getForObject($DEST, ...)
          - focus-metavariable: $DEST
```

Trong dự án có file rule như `rules/ssrf.yml`, có thể thử:

```bash
# Đường dẫn rule là ví dụ, bài học không tạo file rules/ssrf.yml.
semgrep scan --config rules/ssrf.yml \
  --json --output ssrf-sast-results.json \
  src/main/java
```

**Giới hạn rõ ràng:** rule minh họa chỉ nhận `getParameter("url")` và lời gọi `getForObject` theo pattern. Nó có thể **bỏ sót `@RequestParam`, WebClient, RestClient, wrapper nội bộ hoặc URL lưu trong database**. Ngược lại, nó có thể báo cảnh báo đối với code đã có allowlist đúng mà rule không hiểu. Cần mở rộng mô hình, thêm corpus TP/FP/FN và kiểm chứng cú pháp theo phiên bản Semgrep thực tế.

### 11.2. CodeQL và kiểm tra trace

Với CodeQL, reviewer nên xem **source → propagation → sink** nếu query có path tracking, đồng thời xác minh query pack/model hỗ trợ framework đang dùng.

```bash
# Ví dụ workflow cho dự án Java Maven có môi trường build phù hợp.
codeql database create codeql-db-java \
  --language=java --source-root=. \
  --command="./mvnw -DskipTests compile"

codeql database analyze codeql-db-java codeql/java-queries \
  --format=sarif-latest --output=codeql-ssrf-results.sarif
```

Đây là workflow **minh họa**, không phải cam kết query pack luôn có một finding SSRF cho ví dụ trên. Cần kiểm tra CodeQL version, build/extractor logs, query selection và ứng dụng có được model đúng không.

### 11.3. Phân biệt FP với kiểm soát thật

Một SAST finding có thể là **false positive** nếu user chỉ cung cấp một `itemId` và server chọn endpoint từ tập URI cố định, hoặc đầu vào được validator/egress kiểm soát đầy đủ theo policy. Nhưng người review phải xác minh:

- Validator chạy **trước mọi lần kết nối** và không bị bypass bởi nhánh khác.
- Redirect có bị chặn hoặc revalidate không.
- DNS/địa chỉ thực sự kết nối có khớp policy không.
- Worker/background job dùng chung validator không.
- Credential/header không bị chuyển tiếp tới host ngoài dự kiến.

Không đóng finding chỉ vì tên hàm là `isSafeUrl()` hoặc vì WAF chặn một request thử. Đọc implementation và kiểm tra runtime có mục tiêu.

## 12. Những giới hạn kỹ thuật cần chú ý khi xác minh

### 12.1. URL encoding và parser khác nhau

Các lớp có thể phân tích URL khác nhau: framework nhận input, URI library, HTTP client, proxy và gateway. Ngay cả khi bước đầu đã kiểm tra, client có thể chuẩn hóa hoặc giải mã lại ký tự trước khi kết nối.

Phòng vệ: **một nguồn policy canonical**, chỉ chấp nhận cấu trúc URL được mô tả rõ và kiểm tra đích thực tế ở lúc kết nối. Trong test, dùng **unit corpus về canonicalization** thay vì thử payload không giới hạn trên hệ thống thật.

### 12.2. DNS và nhiều địa chỉ trả về

Một hostname có thể trả nhiều địa chỉ IPv4/IPv6, có CNAME hoặc thay đổi qua thời gian. Không chỉ kiểm tra địa chỉ đầu tiên rồi để HTTP client tự chọn một địa chỉ khác. Khi cần dùng các domain linh hoạt, ưu tiên kiểm soát ở **egress boundary** và xác minh mọi địa chỉ có thể được dùng.

### 12.3. Redirect chain và credential

Một client có thể tự theo nhiều redirect. Nếu URL đầu được duyệt nhưng hop sau đổi host, port hoặc scheme, policy phải tiếp tục có hiệu lực. Đặc biệt, **không forward header `Authorization` hoặc cookie** sang hostname mới một cách mặc định.

### 12.4. Worker bất đồng bộ

Nếu API đưa URL vào queue và trả `202 Accepted`, không có callback ngay lập tức chưa phải kết luận deny. Phải quan sát worker, retry, dead-letter, trạng thái job và log egress trong **thời gian hợp lý của workflow**. Lần thử nên dùng `caseId` để không lẫn với job từ test trước.

### 12.5. Cache hoặc mock tạo bằng chứng giả

Response có thể đến từ cache hoặc stub thay vì kết nối mới. Ngược lại, collector có thể nhận request từ health check hoặc một agent không phải app đang kiểm thử. Dùng **marker riêng từng case**, app log và egress log để quy thuộc nguồn request.

### 12.6. Phạm vi mạng và nơi chạy scanner

ZAP có thể chạy trong container/runner với mạng khác ứng dụng. Scanner gọi được collector **không chứng minh app cũng gọi được**; phải quan sát request từ network identity của service đang được kiểm thử. Nếu egress firewall chặn, ghi rõ chặn ở tầng nào và policy ID.

## 13. Đọc finding và quyết định mức rủi ro

### 13.1. Ba tầng bằng chứng

| Mức bằng chứng | Ý nghĩa | Kết luận thận trọng |
|---|---|---|
**Static path** | SAST thấy user input có thể tới HTTP client. | Có mẫu rủi ro cần xác minh, chưa chắc gọi đích trái policy ở runtime. |
**Outbound callback** | Collector nhận request do ứng dụng tạo trong ca thử. | Có hành vi outbound; phải so với allowlist và mô hình đích. |
**Unauthorized destination observed** | Có bằng chứng app kết nối tới **collector đã được định nghĩa là đích cấm theo policy của chức năng**. | Xác minh được vi phạm kiểm soát đích trong phạm vi case; cần đánh giá tác động và sửa. |

Đừng suy rộng từ callback test sang tuyên bố “có thể truy cập mọi hệ thống nội bộ”. Mức độ tác động thực tế phụ thuộc vào network policy, quyền của worker và dữ liệu có thể bị đọc/gửi.

### 13.2. False positive, false negative và missing coverage

| Quan sát | Phân loại ban đầu | Việc cần làm |
|---|---|---|
SAST báo `getForObject(url)`, nhưng `url` lấy từ enum URL cố định do server sở hữu. | Có thể FP theo policy. | Xác minh không có nhánh nhận URL tùy ý và redirect không mở rộng đích. |
Collector đã nhận request, nhưng collector vốn thuộc allowlist của tính năng. | **Không tự gọi là SSRF**. | Đánh giá data handling và policy nếu có vấn đề khác. |
Collector cấm nhận request từ app dù tính năng không được phép gọi collector. | Finding có bằng chứng vi phạm policy. | Triage nguồn, egress, phạm vi tác động và sửa. |
Không có callback vì DNS collector sai. | `TEST_SETUP_ERROR`. | Sửa mạng/collector, thử baseline trước. |
Không có callback vì app trả `401`. | `NOT_COVERED`. | Cấu hình phiên test hợp lệ, không coi là an toàn. |
Rule bỏ sót URL được load từ queue mà lỗi đã xác minh. | FN của rule/model tương ứng. | Thêm source/model và regression test. |
Phép thử bị egress firewall chặn như mong đợi. | Kiểm soát network có dấu hiệu hoạt động. | Xác minh validator tầng app và không suy ra mọi path an toàn. |

### 13.3. Hồ sơ triage mẫu

```yaml
# Đây là schema báo cáo học tập, không phải cấu hình ZAP/Semgrep.
ssrf_case:
  case_id: CASE-007
  environment: staging
  feature: link-preview
  input_source: request.body.url
  expected_policy: "only catalog.staging.example.test"
  controlled_test_target: callbacks.staging.example.test
  api_result: "202 Accepted"
  collector_result: "request observed"
  app_egress_result: "connection to collector confirmed"
  classification: "unauthorized destination observed"
  owner: team-api
  evidence: "redacted request and correlated logs"
  next_action: "restrict target selection, validate redirect, enforce egress"
```

Các giá trị này **chỉ minh họa một kết quả giả định**. Chúng không phải sự kiện đã xảy ra trên hệ thống thực và không tự chứng minh có lỗ hổng trên môi trường ngoài bài học.

## 14. Đưa kiểm thử SSRF vào CI/CD

Một chu trình tốt nên chia thành **kiểm tra sớm ở mã nguồn**, **kiểm thử mạng/HTTP client có kiểm soát** và **DAST có phạm vi trên staging**.

```mermaid
flowchart TD
    A["PR thay đổi endpoint/HTTP client"] --> B["Semgrep/CodeQL + review URI sink"]
    B --> C["Unit tests parser/allowlist/redirect/DNS"]
    C --> D["Integration test với HTTP server/collector giả"]
    D --> E["Deploy staging có egress policy"]
    E --> F["Auth + scope preflight"]
    F --> G["DAST case với collector thuộc quyền team"]
    G --> H["App/collector/egress correlation + triage"]
    H --> I{"Policy đạt và coverage đủ?"}
    I -- "Có trong ca đã thử" --> J["Lưu bằng chứng đã redacted"]
    I -- "Chưa" --> K["Sửa validator, client, egress hoặc test setup"]
    K --> A
```

### 14.1. Các tầng kiểm tra và trách nhiệm

| Giai đoạn | Kiểm tra | Vì sao cần |
|---|---|---|
PR SAST | Source URL, sink HTTP client, thiếu ràng buộc đích, wrapper. | Phát hiện mẫu rủi ro trước deploy. |
Unit tests | Parse, canonical host, scheme/port, redirect policy, IPv4/IPv6, lỗi DNS. | Có thể kiểm thử nhiều ca biên **không tạo request ra mạng thật**. |
Integration tests | HTTP client gọi collector giả, timeout, redirect, headers, egress mock. | Kiểm chứng implementation với server được kiểm soát. |
Staging DAST | Một số case từ input đến outbound callback host do team sở hữu. | Xác minh môi trường runtime và network policy thực. |
Observability | Đường request ID, app/worker log, collector, proxy/firewall. | Phân biệt request do app tạo với tín hiệu nhiễu. |
Release | Verified finding, FP/FN, NOT_COVERED và lỗi guardrail. | Không đánh đồng thiếu alert với an toàn. |

### 14.2. Gate không được để scan lỗi biến thành PASS

```text
SAST_RULE_ERROR          Quy tắc/query không chạy hoặc mất coverage
SSRF_POLICY_TEST_PASS    Case cho phép/chặn đích khớp policy
SSRF_POLICY_VIOLATION    Đã xác minh outbound trái chính sách
COLLECTOR_UNREACHABLE    Test collector hoặc mạng không sẵn sàng
DAST_AUTH_NOT_READY      Chưa vào được endpoint yêu cầu auth
EGRESS_LOG_MISSING       Không có bằng chứng để quy thuộc outbound
SCAN_ABORTED_SAFETY     Dừng vì tải, side effect hay vượt scope
NOT_COVERED             Chưa kiểm tra hết đích/role/path đã yêu cầu
FINDING_NEEDS_REVIEW    Cảnh báo chưa đủ bằng chứng
```

Các nhãn là **ví dụ quản trị pipeline**, không phải tên status cố định của Semgrep, CodeQL hay ZAP. Đối với job chạy song song, cần biết **build ID, case ID và network identity** để không trộn kết quả giữa hai lần quét.

### 14.3. Thời điểm chạy

- **Mỗi PR có thay đổi HTTP client/URL handling:** chạy corpus validation và SAST phù hợp.
- **Sau deploy staging:** chạy một số case smoke dùng collector và egress log trên code path liên quan.
- **Trước release hoặc định kỳ:** kiểm tra toàn bộ inventory endpoint có outbound request, policy mạng, redirect và worker.
- **Sau sửa finding:** chạy lại đúng case đã chứng minh lỗi cùng một hoặc nhiều trường hợp âm tính để tránh rule mới chặn luôn chức năng hợp lệ.

Không cần active-scan toàn bộ tham số URL của production; tập trung vào phép kiểm tra được phê duyệt trên staging và các điểm code đã biết.

## 15. Bài thực hành: review một tính năng link preview

### 15.1. Mã tình huống

Giả sử controller:

```java
@PostMapping("/api/link-preview")
ResponseEntity<String> preview(@RequestBody PreviewRequest body) {
    String target = body.url();
    String text = httpClient.get(target);
    return ResponseEntity.ok(text);
}
```

Giả định `httpClient.get` tạo HTTP request từ server. Cả `PreviewRequest` và `httpClient` là type giả định; đoạn mã **chưa có validator, timeout, redirect policy và egress restriction**, nên không phải mẫu production.

Nhóm có chính sách:

```text
Allowed host: catalog.staging.example.test
Allowed scheme: HTTPS
Allowed port: 443
Allowed feature: fetch catalog items by approved item identifier
Redirect: disabled by default
All other destinations: deny
```

Collector test: `callbacks.staging.example.test` do nhóm kiểm thử kiểm soát, nhưng **không nằm trong allowlist của tính năng preview**.

### 15.2. Yêu cầu học viên

1. Chỉ rõ **source, sink và ranh giới tin cậy** trong đoạn code.
2. Vì sao việc kiểm tra `target.startsWith("https://")` chưa đủ?
3. Vì sao nên thay `PreviewRequest.url` bằng `PreviewRequest.itemId` nếu nghiệp vụ cho phép?
4. Thiết kế một testcase **allowed** với catalog staging và một testcase **denied** với collector thuộc quyền team.
5. Giải thích vì sao collector không nhận request vẫn cần đối chiếu app/egress logs.
6. Đề xuất cơ chế xử lý redirect sao cho không mở rộng allowlist.
7. Nếu DNS của hostname được phép thay đổi sau bước kiểm tra, lớp nào phải bảo vệ đích kết nối thực?
8. Nếu scanner báo 401 trước khi gọi HTTP client, kết luận coverage ra sao?
9. Nếu callback tới collector được xác minh, đã đủ kết luận server đọc được mọi mạng nội bộ chưa?
10. Chọn hai regression tests cần đưa vào CI và một metric cần đo sau deploy.

### 15.3. Gợi ý lời giải

| Câu hỏi | Hướng trả lời |
|---|---|
Source → sink | `body.url()` từ HTTP request → `httpClient.get(target)` gửi request từ server. |
Validation | HTTPS là một thuộc tính của URL, không giới hạn hostname/port/IP/redirect. |
Thiết kế API | Dùng `itemId` và server tự chọn endpoint catalog cố định. |
Case allowed | ID/URL catalog đã phê duyệt trả kết quả đúng fixture. |
Case denied | Collector test bị từ chối theo policy; không có outbound tới collector. |
DNS/redirect | Ràng buộc policy tới kết nối thật, revalidate redirect hoặc tắt redirect, có egress network độc lập. |
401/không callback | Chưa tới sink; không thể kết luận tính an toàn của code path. |
Callback | Chứng minh outbound tới đích test trong case đã tương quan, không suy ra toàn bộ mạng. |
CI | Unit policy tests + integration collector mock + staging egress smoke. |

### 15.4. Phiếu đánh giá kỹ thuật

| Hạng mục | Kết quả cần ghi |
|---|---|
Endpoint và môi trường | Staging, path, method, role và build ID. |
Input được kiểm soát | URL toàn phần, host, path hay resource ID? |
Đích cho phép | Chính sách hostname/scheme/port/route. |
Network egress | Nơi áp allow/deny, phân đoạn nội bộ bị cấm. |
Redirect | Tắt hay kiểm soát từng hop; có forward credential không? |
DNS | Resolve ở đâu, có IPv6/CNAME, kiểm tra khi connect không? |
HTTP client | Timeout, response size, retry, redirect, auth headers. |
Collector | Do team sở hữu, marker giả, log có thể đối chiếu. |
Kết quả | Verified policy violation / expected deny / not covered / needs review. |
Sau sửa | Regression, owner, thời hạn theo dõi và điều kiện đóng ticket. |

## 16. Các ngộ nhận thường gặp

**“Có tham số URL là chắc chắn SSRF.”** Không đúng. Phải xác minh user có kiểm soát đích request của server và có thể vượt chính sách.

**“SSRF chỉ xảy ra khi trả nội dung của đích về client.”** Sai. Worker có thể tạo blind/outbound request không có response hiển thị.

**“Chỉ cần chặn chuỗi `localhost` là đủ.”** Sai. Đích có thể được biểu diễn và phân giải theo nhiều cách, gồm IP, IPv6, tên DNS và redirect. Thiết kế cần kiểm tra đích thật tại kết nối và có egress policy.

**“URL bắt đầu bằng HTTPS là an toàn.”** Sai. Scheme không tự chứng minh host và địa chỉ cuối nằm trong allowlist.

**“DNS resolve ra IP công khai một lần là đủ.”** Không chắc. Địa chỉ kết nối có thể thay đổi theo thời điểm, resolver/client và redirect; cần bảo vệ tại boundary thực tế.

**“Collector nhận callback nghĩa là đã truy cập được tài nguyên nội bộ.”** Sai. Chỉ chứng minh request tới collector test trong ca đã tương quan; tác động tới hệ thống nhạy cảm chưa được xác minh.

**“Không có callback nghĩa là không có SSRF.”** Sai. Có thể auth thiếu, worker chưa chạy, DNS/collector lỗi hoặc network policy chặn.

**“WAF inbound chặn một request thì khỏi cần sửa code.”** Sai. Rủi ro outbound cần kiểm soát ở code và egress; worker/queue có thể hoạt động ngoài luồng HTTP inbound.

**“DAST không báo thì SAST chắc chắn sai.”** Sai. SAST thấy đường source–sink có thể tồn tại nhưng DAST chưa tới code path; cần triage theo bằng chứng và coverage.

**“Chạy active scan mọi URL giúp kiểm tra đầy đủ.”** Sai và không an toàn. Endpoint có thể gửi request tới những đích không do team kiểm soát; ưu tiên các case đã duyệt với collector riêng.

## 17. Checklist trước–trong–sau khi xác minh SSRF

| Trước khi thử | Trong khi thử | Sau khi thử |
|---|---|---|
Đã xác nhận target/app/collector nằm trong scope. | Chỉ dùng URL test do team sở hữu. | Ghi chính xác điều đã chứng minh và giới hạn. |
Policy allowlist/deny của chức năng được công bố. | Quan sát response, worker, collector và egress. | Phân loại FP/FN/NOT_COVERED, không suy diễn. |
Dùng account/marker/dữ liệu giả. | Không đưa token thật vào URL hoặc log. | Redact CI artifacts và dữ liệu cá nhân. |
Đã có baseline đích hợp lệ. | Giới hạn request, retry, thời gian, tải và side effect. | Kiểm tra không còn worker/retry tạo outbound. |
Collector ghi log tối thiểu, có correlation ID. | Dừng nếu có request vượt scope hoặc sự cố. | Sửa code, redirect/DNS policy và egress nếu cần. |
Đã xác định proxy, DNS và egress path của app. | Không nhầm network của ZAP với network của app. | Lưu bằng chứng đúng tầng và regression tests. |

## 18. Tổng kết

**SSRF là vấn đề kiểm soát đích kết nối do server tạo ra**, không đơn thuần là vấn đề chuỗi URL đầu vào. Khi dữ liệu không tin cậy ảnh hưởng tới HTTP client, cần xem **ai chọn host/port, DNS trả gì, client có theo redirect không, request đi qua proxy nào và mạng outbound có cho phép đích đó hay không**. Hướng phòng vệ tốt nhất thường là **không nhận URL tùy ý nếu nghiệp vụ chỉ cần ID**, kết hợp allowlist rõ ràng, HTTP client có chính sách kết nối và egress network mặc định từ chối các đích không được duyệt.

Để **xác minh** bằng DAST, hãy dùng **staging và callback collector do nhóm kiểm thử sở hữu**, với marker giả, scope rõ, giới hạn tải và log có thể tương quan. Một request outbound tới collector chỉ trở thành bằng chứng về vi phạm SSRF khi nó **trái chính sách đích của chức năng**; không được suy rộng sang tài nguyên nhạy cảm chưa kiểm tra. Khi không có callback, phải phân biệt application deny, egress deny và lỗi setup.

Trong **DEVSECOPS_SAST_DAST**, **Semgrep/CodeQL** hỗ trợ tìm đường source → sink và review validator ở mã nguồn; **OWASP ZAP cùng API tests** hỗ trợ quan sát hành vi runtime có kiểm soát. Đưa các ca allowed/denied, DNS/redirect và egress policy vào CI/CD giúp giảm false positive, phát hiện khoảng trống kiểm thử và tạo bằng chứng bảo mật **đúng phạm vi, có thể giải thích và không gây truy cập vượt quyền**.
