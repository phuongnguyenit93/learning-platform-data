# HTTP parameter pollution và cách máy chủ diễn giải tham số trùng

## 1. Vấn đề: một tên tham số, nhiều giá trị

Một yêu cầu HTTP có thể chứa **cùng một tên tham số nhiều lần**, chẳng hạn:

```http
GET /api/reports?reportId=101&reportId=202 HTTP/1.1
Host: staging.learning.example.test
```

Câu hỏi quan trọng không phải chỉ là “URL có hợp lệ không?” mà là **ứng dụng thực sự hiểu `reportId` bằng giá trị nào**. Tùy tầng xử lý, chương trình có thể lấy giá trị đầu tiên, giá trị cuối cùng, toàn bộ danh sách, nối thành chuỗi, hoặc từ chối vì yêu cầu mơ hồ. Nếu bộ lọc bảo mật kiểm tra một cách, còn Controller hoặc dịch vụ phía sau hiểu theo cách khác, kiểm tra đầu vào có thể bị vô hiệu hóa.

Đó là trọng tâm của **HTTP Parameter Pollution (HPP)**: lợi dụng hoặc vô tình tạo ra **nhiều lần xuất hiện của một tham số** trong query string hoặc form data, dẫn tới khác biệt về cách phân tích, chuẩn hóa và dùng tham số. HPP không tự động là lỗ hổng. Nó trở thành vấn đề khi việc diễn giải không nhất quán làm thay đổi **kiểm soát bảo mật, kết quả nghiệp vụ hoặc dữ liệu được truy cập**.

Chủ đề thuộc chương **Kiểm thử đầu vào** của module `DEVSECOPS_SAST_DAST`. Bài hướng dẫn xây phép kiểm thử DAST cho ứng dụng đang chạy, hiểu giới hạn của phản hồi HTTP, đọc code Java/Spring để xác minh nguyên nhân bằng SAST (Semgrep, CodeQL), xử lý false positive/false negative và duy trì kiểm tra trong CI/CD cùng OWASP ZAP.

**Sau bài học, bạn có thể:**

1. Phân biệt HPP với việc dùng tham số lặp lại có chủ đích và các vấn đề tương tự như duplicate JSON keys.
2. Theo dấu một tham số từ URL/form qua proxy, WAF, Servlet container, Spring binding và Service.
3. Xác định hậu quả của cách diễn giải **first / last / list / join / reject** khi các lớp dùng chính sách khác nhau.
4. Viết quy tắc API rõ ràng cho tham số đơn trị và đa trị, không phụ thuộc giả định ngầm của framework.
5. Kiểm thử an toàn các biến thể trùng tham số trong ZAP, API/integration test và MockMvc.
6. Ghi bằng chứng, phân loại cảnh báo đúng và đưa ca hồi quy vào CI/CD.

## 2. HPP được hình thành ở đâu?

### 2.1. Phần query string của URL

```http
GET /api/courses?sort=title&sort=createdAt HTTP/1.1
Host: staging.learning.example.test
```

Hai cặp `sort=value` có **cùng tên sau khi giải mã**. Cú pháp HTTP/URI không đưa ra một quy tắc toàn cục áp dụng cho mọi ứng dụng rằng phải lấy cặp đầu hay cặp cuối. Cách xử lý phụ thuộc parser, framework, cấu hình và hợp đồng API.

Các kết quả có thể xảy ra về mặt thiết kế:

| Cách diễn giải | Giá trị ứng dụng nhìn thấy | Khi nào hợp lý? | Rủi ro nếu dùng sai |
| --- | --- | --- | --- |
| **First wins** | `title` | API quy định rõ ưu tiên đầu, tất cả lớp thống nhất | Validator xem phần tử cuối có thể bỏ qua giá trị thực thi |
| **Last wins** | `createdAt` | API và mọi lớp cùng thực hiện nhất quán | WAF xem phần tử đầu có thể kiểm tra nhầm |
| **List/array** | `["title", "createdAt"]` | Trường đa trị như tag/filter được phép lặp | Logic chỉ mong một giá trị có thể xử lý không đúng |
| **Join/convert** | Ví dụ `title,createdAt` hoặc biểu diễn khác | Có quy tắc chuyển đổi được đặc tả | Nối giá trị thành một chuỗi không tương đương với chọn một giá trị |
| **Reject duplicate** | HTTP `400` theo hợp đồng API | Tham số đơn trị, nhất là ID, số tiền, redirect, quyền | Cần tránh từ chối nhầm trường được phép lặp |

**Không suy ra hành vi thật chỉ từ tên framework.** Ngay cả trong cùng hệ sinh thái, `getParameter()`, `getParameterValues()`, binding một `String`, binding `List<String>` và cấu hình parser ở gateway có thể mang lại cách biểu diễn khác nhau. Phải kiểm tra phiên bản và cấu hình đang chạy.

### 2.2. Body dạng form-urlencoded

Tham số lặp lại không chỉ nằm trong URL:

```http
POST /api/search HTTP/1.1
Host: staging.learning.example.test
Content-Type: application/x-www-form-urlencoded

tag=security&tag=java
```

Một danh sách `tag` được cho phép lặp **có thể hoàn toàn hợp lệ**. Nhưng nếu API chỉ cho phép một `courseId` mà nhận `courseId=101&courseId=202`, ứng dụng cần quyết định rõ sẽ từ chối hay áp dụng một quy tắc đã được định nghĩa và kiểm chứng.

### 2.3. Query và form cùng dùng một tên

```http
POST /api/enrollments?courseId=101 HTTP/1.1
Host: staging.learning.example.test
Content-Type: application/x-www-form-urlencoded

courseId=202
```

Trong môi trường Servlet, API lấy tham số request có thể tổng hợp giá trị từ **query string** và **body form** cho những yêu cầu/form encoding phù hợp. Thứ tự và cơ chế tổng hợp chịu ràng buộc của Servlet implementation và quy tắc tương ứng; các lớp bên ngoài như WAF/proxy vẫn có thể chỉ xét query hoặc body.

Nếu ứng dụng không quy định `courseId` phải được đọc từ đâu, một thành phần kiểm tra `courseId=101` ở URL trong khi logic đăng ký dùng `202` từ body sẽ tạo **sự không nhất quán nguy hiểm**. Giải pháp là quy định nguồn dữ liệu của từng trường, phát hiện sự nhập nhằng và xử lý thống nhất.

### 2.4. Những vấn đề gần giống nhưng không nên gộp nhầm

- **Duplicate JSON object keys** như `{"role":"student","role":"teacher"}` cũng có thể dẫn tới parser khác nhau, nhưng đó là vấn đề **khóa JSON trùng**, không đồng nhất với cơ chế query/form HPP. Cần test riêng theo parser JSON.
- **Duplicate HTTP headers** liên quan các quy tắc header khác và có thể dẫn tới bất đồng cách hiểu giữa proxy/server; không coi đó là HPP query parameter một cách tự động.
- **Path parameters** (`/students/{id}`), matrix parameters và dấu chấm phẩy có cách xử lý khác nhau theo router/container; chỉ coi là tương tự khi có bằng chứng parser thực tế.
- **Percent-encoding** hoặc khác biệt Unicode có thể khiến hai tên **trông khác nhau trước chuẩn hóa nhưng giống nhau sau chuẩn hóa**; cần xác minh cụ thể, không tự cho rằng mọi lớp giải mã giống nhau.

## 3. Nhiều lớp có thể diễn giải một request khác nhau

### 3.1. Sơ đồ đường đi

```mermaid
flowchart LR
    C["Client<br/>?reportId=101&reportId=202"] --> G["CDN / API gateway"]
    G --> W["WAF / validation layer"]
    W --> P["Reverse proxy"]
    P --> S["Servlet container<br/>parameter parsing"]
    S --> M["Spring MVC<br/>data binding"]
    M --> L["Service / policy"]
    L --> D["Repository / downstream API"]
```

Mỗi lớp có thể có các giả định khác nhau:

| Lớp | Nó cần hiểu gì? | Ví dụ sai lệch |
| --- | --- | --- |
| **Client/UI** | Những trường nào có thể lặp lại | UI chỉ gửi một ID, nhưng API vẫn nhận request tự tạo với hai ID |
| **CDN/cache** | Chuẩn hóa cache key theo query | Cache bỏ qua một bản sao hoặc đổi thứ tự, trong khi backend dùng bản khác |
| **WAF/gateway** | Giá trị nào dùng để áp rule | WAF kiểm tra một phần tử nhưng backend quyết định bằng phần tử còn lại |
| **Reverse proxy** | URL normalization, routing, query forwarding | Tên đã giải mã ở một tầng, chưa giải mã ở tầng khác |
| **Servlet container** | Gom các tham số từ query/form | `getParameterValues` có nhiều giá trị, còn code chỉ lấy một |
| **Spring MVC binding** | Bind `String`, `List`, `MultiValueMap` hoặc DTO | Convert chuỗi/danh sách khác giả định của validator |
| **Service/policy** | Tài nguyên, danh tính và action nào được phép | Authz dùng `reportId=101` còn thao tác đọc dùng `202` |
| **Downstream** | Truyền tham số tới API khác/cơ sở dữ liệu | Logic tự chọn một giá trị khác với đầu vào đã validate |

**Không có bảo đảm rằng một lớp đã kiểm tra thì tất cả lớp sau sử dụng đúng cùng một giá trị.** Kiểm thử HPP nhằm phát hiện điểm không thống nhất, không phải chỉ đoán parser nào lấy giá trị đầu tiên.

### 3.2. Ví dụ nguy cơ về phân quyền

Giả sử một API trả báo cáo cho sinh viên:

```text
GET /api/reports?reportId=101&reportId=202

Gateway policy kiểm tra reportId=101, thuộc Student A
Backend service thực hiện truy vấn với reportId=202, thuộc Student B
```

Đây là **mô hình lỗi giả định** để lý giải tác động của parser discrepancy. Nó chỉ trở thành lỗ hổng BOLA/IDOR khi thực tế backend truy cập báo cáo 202 **mà không kiểm tra quyền của Student A đối với 202**. Nếu Service luôn xác minh quyền với **đúng ID mà Repository thực thi**, cách xử lý trùng tham số vẫn cần cải thiện nhưng không đồng nghĩa xảy ra lộ dữ liệu.

### 3.3. Một loại rủi ro khác: kiểm tra số lượng/trị số

```text
GET /api/courses?limit=20&limit=2000
```

Nếu gateway áp hạn `limit <= 100` cho giá trị đầu, nhưng backend lấy giá trị cuối, điều kiện giới hạn truy vấn có thể bị vượt qua. Ngược lại, nếu backend kiểm tra lại `limit` đã được chọn, giữ ngưỡng an toàn và từ chối request mơ hồ, rủi ro giảm rõ rệt.

**Nguyên tắc:** kiểm soát bảo mật liên quan dữ liệu phải được áp lên **giá trị thực sự được dùng**, không chỉ một phiên bản đã được thành phần khác nhìn thấy.

## 4. Java Servlet: đọc một tham số và nhiều tham số

Trong Servlet API, các phương thức thường gặp:

```java
String first = request.getParameter("reportId");
String[] all = request.getParameterValues("reportId");
Map<String, String[]> parameters = request.getParameterMap();
```

| API | Dạng dữ liệu | Rủi ro cần xem |
| --- | --- | --- |
| `getParameter(name)` | Một `String` hoặc `null` | Có thể che việc request có nhiều giá trị; API Servlet lấy một phần tử theo quy tắc của container |
| `getParameterValues(name)` | Mảng `String[]` hoặc `null` | Cho phép đếm và kiểm tra mọi giá trị; phải quyết định khi mảng có nhiều phần tử |
| `getParameterMap()` | `Map<String, String[]>` | Có thể phát hiện duplicate đã được parser tổng hợp; tên/nguồn đã qua xử lý của container |
| `getQueryString()` | Chuỗi query thô chưa giải mã theo mức Servlet cung cấp | Có ích khi điều tra khác biệt chuẩn hóa, nhưng **không tự viết parser để quyết định quyền** |

Theo hợp đồng của Servlet, `getParameter(name)` trả về một giá trị của tham số (thông thường là giá trị đầu tiên trong `getParameterValues`), còn `getParameterValues` dùng để lấy nhiều giá trị. Tuy nhiên **không nên suy từ đó ra toàn bộ hành vi Spring binding, thứ tự giá trị giữa query–body hoặc cách proxy phía trước kiểm tra**; hãy đo trên chính môi trường có cấu hình tương ứng.

### 4.1. Vì sao không nên dùng `getParameter()` để quyết định request có hợp lệ?

```java
// Ví dụ cách kiểm tra thiếu: chỉ nhìn một giá trị.
String reportId = request.getParameter("reportId");
if (reportId != null && reportId.matches("[0-9]{1,12}")) {
    return reportService.getReport(reportId);
}
```

Đoạn mã có thể vận hành nhất quán trong một container, nhưng **không có kiểm tra số lần xuất hiện**. Nếu hợp đồng API yêu cầu đúng một `reportId`, request lặp lại cần bị từ chối để tránh sự nhập nhằng, nhất là khi gateway, controller và Service không cùng cách lấy tham số.

Đây là **điểm cần rà soát**, chưa phải bằng chứng đã có khai thác. Nếu toàn bộ hệ thống dùng cùng một giá trị và xác minh quyền đúng thì rủi ro cụ thể có thể không xuất hiện; tuy vậy quy tắc reject duplicate thường giúp giảm bề mặt lỗi cho scalar quan trọng.

## 5. Spring MVC: binding có thể làm mất thông tin về số lần xuất hiện

Ví dụ một Controller:

```java
@RestController
class ReportController {
    @GetMapping("/api/reports")
    ResponseEntity<?> show(@RequestParam String reportId) {
        return ResponseEntity.ok(reportService.show(reportId));
    }
}
```

Trong Spring MVC, cách binding `@RequestParam String` từ nhiều giá trị có thể chịu ảnh hưởng của conversion service, binder và cấu hình framework. **Không mặc định rằng `reportId=101&reportId=202` sẽ được chọn phần tử đầu/ cuối hay luôn tạo lỗi**. Kiểm tra phiên bản Spring, đường xử lý thực tế và giá trị Controller nhận được bằng integration test.

### 5.1. Lấy tất cả giá trị trước khi quyết định

Spring MVC hỗ trợ `@RequestParam MultiValueMap<String, String>` để truy cập danh sách giá trị của các tham số đã bind:

```java
@RestController
class ReportController {
    private final ReportService reportService;

    ReportController(ReportService reportService) {
        this.reportService = reportService;
    }

    @GetMapping("/api/reports")
    ResponseEntity<?> show(
            @RequestParam MultiValueMap<String, String> params,
            Authentication authentication) {

        // Hợp đồng API: chỉ có một reportId, không có tham số khác.
        if (!params.keySet().equals(Set.of("reportId"))) {
            return ResponseEntity.badRequest().build();
        }

        List<String> ids = params.get("reportId");
        if (ids == null || ids.size() != 1) {
            return ResponseEntity.badRequest().build();
        }

        String raw = ids.get(0);
        if (!raw.matches("[0-9]{1,12}")) {
            return ResponseEntity.badRequest().build();
        }

        long reportId = Long.parseLong(raw);
        // Quyền với reportId thực sự sử dụng phải được kiểm tra
        // bởi Service hoặc lớp policy đáng tin.
        return ResponseEntity.ok(
            reportService.forCurrentUser(
                reportId, authentication.getName()
            )
        );
    }
}
```

Ví dụ giả định route được Spring Security bảo vệ và `Authentication` đến từ security context đã được xác thực. Các class `Set`, `List`, `MultiValueMap`, `Authentication` và `ResponseEntity` cần import phù hợp. Mẫu code là minh họa để thấy ba bước:

1. **Xác minh danh sách tham số được phép**, nếu hợp đồng thực sự chỉ cho phép `reportId`.
2. **Kiểm tra đúng một giá trị** cho scalar, gồm cả trường hợp hai giá trị **giống nhau**.
3. **Parse an toàn và kiểm tra quyền trên đúng reportId đã dùng**.

Đừng lấy `reportId` hay tên tài khoản từ client làm quyền mặc định. Với API thực tế cần thiết kế lỗi `400`/`403`/`404` và thông điệp không tiết lộ dữ liệu nhạy cảm theo hợp đồng.

### 5.2. Đừng từ chối bừa mọi tham số trùng

Một endpoint tìm kiếm có thể cố ý cho phép:

```http
GET /api/courses?tag=java&tag=security&sort=recent HTTP/1.1
Host: staging.learning.example.test
```

Hợp đồng có thể quy định:

- `tag`: **đa trị**, cho phép lặp tối đa một số lượng hợp lý, kiểm tra độ dài từng phần tử và số phần tử.
- `sort`: **đơn trị**, bắt buộc chỉ xuất hiện một lần; giá trị nằm trong allowlist `recent` / `title`.
- `pageSize`: **đơn trị**, parse số nguyên và giới hạn tối đa.

Với parameter cố ý đa trị, hãy dùng danh sách **sau khi parser đã xử lý** và xác minh không bị đổi thứ tự/nhân bản ngoài ý muốn; không áp `getFirst()` khiến mọi giá trị sau bị bỏ qua âm thầm. Cần cân nhắc quy tắc URL encoding hoặc Spring conversion đối với dữ liệu như dấu phẩy, thay vì tự kết luận một chuỗi dấu phẩy luôn tương đương với hai giá trị.

### 5.3. Đặc biệt với form/query kết hợp

`@RequestParam` trong Spring MVC có thể bind **query parameter và các form field đã được Servlet parser đưa vào parameter map**; nó không mặc định là “chỉ đọc query string”. Đối với một API mà nguồn phải được phân biệt (ví dụ `courseId` chỉ từ JSON body, không từ query), hãy thiết kế contract và binding phù hợp, thay vì hy vọng annotation chọn đúng nguồn trong mọi tình huống.

Ví dụ phương thức dùng `@RequestBody EnrollmentRequest` với `Content-Type: application/json` có thể làm ranh giới dữ liệu rõ hơn, nhưng vẫn phải kiểm tra **duplicate JSON keys** theo yêu cầu riêng và phải từ chối query parameter cạnh tranh nếu ảnh hưởng nghiệp vụ. Đừng tự viết URL decoder/parser nhằm thay các cơ chế chuẩn đã được kiểm định.

## 6. Khi nào HPP biến thành một lỗ hổng thực?

### 6.1. Bỏ qua validation và policy khi dùng giá trị khác

| Kịch bản giả định | Kiểm soát nhìn thấy | Hành động sử dụng | Tác động tiềm năng |
| --- | --- | --- | --- |
| Giới hạn kích thước truy vấn | `limit=20` | Backend dùng `limit=2000` | Tài nguyên bị sử dụng vượt giới hạn |
| Kiểm tra quyền xem báo cáo | `reportId=101` | Service trả `reportId=202` | Truy cập chéo bản ghi nếu thiếu authz trên ID thực tế |
| Kiểm tra nơi redirect | `next=/home` | Ứng dụng redirect theo giá trị khác | Open redirect nếu URL cuối không được kiểm soát |
| Kiểm tra lựa chọn thanh toán | `plan=basic` | Downstream xử lý `plan=enterprise` | Sai luồng thanh toán/quyền nếu server tin dữ liệu ngoài |
| Tạo cache key | Cache bỏ một tham số | Backend thay đổi response theo tham số bị bỏ | Nhầm cache entry, sai quyền nếu cache không phân tách người dùng |

**Đây là các khả năng có điều kiện, không phải các phát hiện đã được xác minh.** Chỉ gọi “bypass” khi có bằng chứng một kiểm soát đã kiểm tra giá trị A, còn hành động bảo vệ lại dùng giá trị B và điều đó tạo tác động bảo mật.

### 6.2. Phân quyền theo bản ghi vẫn là lớp bảo vệ bắt buộc

Một API tài nguyên phải kiểm tra quyền ở thời điểm truy cập đối tượng:

```text
Identity từ Spring Security / session đáng tin
    + ID tài nguyên sau khi parse và reject ambiguity
    → Service authorization policy
    → Repository truy cập đúng đối tượng đã được cho phép
```

Ngay cả khi gateway và backend diễn giải khác nhau, **một kiểm soát ủy quyền độc lập trên ID thực sự sử dụng** có thể ngăn BOLA. Không dựa hoàn toàn vào WAF, regex ở gateway hoặc frontend để ra quyết định quyền.

### 6.3. Cần xem xét cache và request signing

Một API có chữ ký HMAC hoặc cơ chế cache cần có **quy tắc canonicalization duy nhất**:

- Những tham số nào được phép và có thể lặp?
- Thứ tự xuất hiện có ý nghĩa không?
- Tên và giá trị được percent-decode lúc nào, mấy lần?
- Khoảng trắng, dấu cộng, dấu phân cách, Unicode được chuẩn hóa ra sao?
- Chữ ký bao phủ toàn bộ giá trị được ứng dụng **thực thi** hay chỉ một phần?
- Cache key có phân biệt người dùng/tenant và mọi tham số thực sự ảnh hưởng response không?

Nếu hệ thống ký một biểu diễn nhưng thực thi biểu diễn khác, việc kiểm tra chữ ký có thể mất ý nghĩa. **Đừng tự tạo canonicalization theo cảm tính**; sử dụng đặc tả được chuẩn hóa, thư viện đã được đánh giá và kiểm thử tương thích end-to-end.

## 7. Quy tắc thiết kế API để tránh nhập nhằng

### 7.1. Một chính sách theo từng trường

| Loại trường | Ví dụ | Quy tắc khởi đầu có thể kiểm chứng |
| --- | --- | --- |
| **ID đơn trị** | `reportId`, `courseId` | Xuất hiện đúng một lần, không rỗng, parse kiểu, kiểm tra quyền đối tượng |
| **Giới hạn số lượng** | `pageSize`, `limit` | Đúng một lần, số nguyên trong khoảng server cho phép |
| **Trường điều hướng** | `returnTo` | Đúng một lần, kiểm tra allowlist/đường dẫn hợp lệ sau chuẩn hóa |
| **Trường chọn trạng thái** | `action`, `mode` | Đúng một lần; enum allowlist, chính sách state ở server |
| **Danh sách lọc** | `tag`, `category` | Cho phép lặp có chủ đích, giới hạn số phần tử, kiểm tra từng giá trị |
| **Trường không nằm trong hợp đồng** | `debug`, `role` | Từ chối hoặc bỏ qua nhất quán theo contract, không cho tác động tới quyền |

**Reject duplicate** là phương án phòng vệ rõ ràng cho scalar quan trọng. Nếu tương thích ngược yêu cầu chọn first/last, phải công bố quy tắc, áp dụng **trước validation và authorization**, bảo đảm mọi lớp proxy/gateway/backend đồng nhất và kiểm thử trên đường vào thật. Phương án “chọn đại một giá trị” mà không có contract là nguồn rủi ro.

### 7.2. Chuẩn hóa một lần và kiểm tra đúng nơi

```mermaid
flowchart TD
    A["Raw HTTP request"] --> B["Parser được phê duyệt<br/>tên/giá trị sau giải mã"]
    B --> C{"Đúng schema<br/>và số lần xuất hiện?"}
    C -->|"Không"| D["400 Bad Request<br/>không xử lý nghiệp vụ"]
    C -->|"Có"| E["Parse kiểu và giới hạn giá trị"]
    E --> F["Validation + authorization<br/>trên giá trị đã được chọn"]
    F --> G["Service / Repository<br/>dùng cùng giá trị"]
    G --> H["Kiểm tra hậu điều kiện<br/>và log đã khử nhạy cảm"]
```

Để chặn mâu thuẫn giữa tầng ngoài và trong, cần thống nhất **hợp đồng canonical parameter** từ API gateway/WAF đến ứng dụng. Trong hệ thống có nhiều client cũ, cần chiến lược chuyển đổi hoặc xử lý có kiểm soát, tránh thay đổi cách hiểu parameter mà không chạy regression test.

### 7.3. Giới hạn tài nguyên

Dù tham số lặp là hợp lệ, attacker có thể gửi **rất nhiều phần tử hoặc giá trị cực dài**. Đặt giới hạn kích thước URL/body, số field, số lần lặp, độ dài từng giá trị và thời gian parse phù hợp. Nên thực thi giới hạn tại gateway và ở lớp ứng dụng có tính đến sự khác biệt parser. Giới hạn resource chỉ là lớp bổ trợ; không sửa lỗi kiểm tra quyền sai do ambiguity.

## 8. Xây ma trận kiểm thử HPP theo contract

Giả sử API mẫu:

```text
GET /api/reports?reportId=101
  - reportId: scalar bắt buộc, số nguyên dương, đúng một lần
  - mọi tham số khác: không thuộc contract
  - role: học viên có quyền đối với reportId
  - hành động: chỉ đọc bản ghi được phép
```

Các ca sau **chỉ chạy trên endpoint/tài khoản test đã được cấp phép**:

| ID | Input minh họa | Mục tiêu kiểm tra | Kỳ vọng theo contract |
| --- | --- | --- | --- |
| **HPP-01** | `?reportId=101` | Một scalar hợp lệ | Trả dữ liệu đúng quyền của bản ghi 101 |
| **HPP-02** | `?reportId=101&reportId=101` | Lặp **cùng giá trị** | `400` vì lặp, dù giá trị giống nhau |
| **HPP-03** | `?reportId=101&reportId=202` | Lặp **khác giá trị** | `400`; không trả dữ liệu 101 hoặc 202 |
| **HPP-04** | `?reportId=202&reportId=101` | Đảo thứ tự | `400` như HPP-03, không phụ thuộc thứ tự |
| **HPP-05** | `?reportId=101&reportId=` | Một giá trị rỗng | `400`, không xử lý một phần |
| **HPP-06** | `?reportId=&reportId=101` | Đảo vị trí rỗng | `400` |
| **HPP-07** | Không có `reportId` | Tham số bắt buộc | `400` |
| **HPP-08** | `?reportId=abc` | Sai kiểu | `400`, không lỗi server |
| **HPP-09** | `?reportId=101&debug=true` | Field ngoài schema | `400` theo contract mẫu |
| **HPP-10** | `?reportId=101&report%49d=202` | Tên có phần mã hóa | Không được âm thầm dùng sai đối tượng; nếu parser quy về cùng tên, phải từ chối duplicate |
| **HPP-11** | `?reportId=101&ReportId=202` | Khác chữ hoa/thường | Áp dụng quy tắc tên khóa case-sensitive/allowlist đã định nghĩa |
| **HPP-12** | `?reportId=101&reportId=999999999999999999999` | Giá trị quá phạm vi số | `400`; không bỏ qua kiểm tra vì phần tử đầu hợp lệ |
| **HPP-13** | `?reportId=101&reportId=202&reportId=303` | Ba lần xuất hiện | `400` |
| **HPP-14** | `?reportId[]=101&reportId[]=202` | Ký hiệu mảng ngoài contract | `400`; không coi là `reportId` khi API không hỗ trợ |

Mục `HPP-10` là ví dụ percent-encoding **tên**: parser nào chuẩn hóa `report%49d` thành `reportId` phải được kiểm chứng trên ứng dụng. Các biến thể semicolon delimiter, double decoding hoặc bất đồng chuẩn hóa Unicode nên được đưa vào **tập thử có mục tiêu** sau khi biết parser thực tế, không suy diễn mọi backend xử lý giống nhau.

### 8.1. Trường đa trị: phải có test hợp lệ và test giới hạn

Với `GET /api/courses?tag=java&tag=security`:

| Case | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| **TAG-01** | Một `tag` hợp lệ | Được xử lý |
| **TAG-02** | Hai `tag` hợp lệ | Cả hai được diễn giải theo contract (AND/OR/sắp xếp rõ ràng) |
| **TAG-03** | Một `tag` rỗng | Từ chối hoặc xử lý theo contract đã định |
| **TAG-04** | Quá số lượng tag cho phép | Từ chối có kiểm soát, không gây lỗi/tải bất thường |
| **TAG-05** | Tag chứa ký tự đặc biệt hợp lệ | Không bị làm hỏng do cách nối chuỗi/encoding |
| **TAG-06** | `sort=title&sort=recent` | Từ chối vì `sort` đơn trị |

**Không gắn tất cả duplicate thành lỗ hổng**: `tag` có thể được phép lặp, `sort` thì không. Độ chính xác của đánh giá phụ thuộc contract và hậu điều kiện thực tế.

## 9. Kiểm thử truy vấn và form cùng tên

Với endpoint sử dụng form-urlencoded, tạo các ca tối thiểu:

| Case | Query | Form body | Điều cần xác minh |
| --- | --- | --- | --- |
| **MIX-01** | Không có `courseId` | `courseId=101` | Hợp đồng có cho nhận ID từ body không? |
| **MIX-02** | `courseId=101` | Không có `courseId` | API có cho nhận ID từ query không? |
| **MIX-03** | `courseId=101` | `courseId=101` | Có phát hiện duplicate xuyên nguồn không? |
| **MIX-04** | `courseId=101` | `courseId=202` | Có từ chối giá trị mâu thuẫn trước khi tạo enrollment không? |
| **MIX-05** | `courseId=202` | `courseId=101` | Thứ tự/nguồn có thay đổi kết quả không? |
| **MIX-06** | `courseId=101` | `courseId=` | Không âm thầm dùng một giá trị và bỏ qua giá trị rỗng |

Nếu contract quy định `courseId` chỉ trong JSON body, mọi ca form/query trái định dạng có thể bị từ chối theo policy. Nếu API chủ đích hỗ trợ cả query và form, cần **quy tắc ưu tiên rõ ràng, có test**, hoặc từ chối khi hai nguồn đồng thời cung cấp trường đơn trị.

Để kiểm tra **đường truyền thực tế** qua gateway–proxy–Servlet–Spring, ưu tiên integration test với HTTP server/stack tương đương staging. MockMvc rất phù hợp với kiểm thử binding và Controller nhưng không tái hiện mọi hành vi URL normalization, reverse proxy hoặc WAF.

## 10. Thực hành với Spring MockMvc

### 10.1. Kiểm tra scalar duplicate không được chấp nhận

Sau khi tích hợp logic kiểm tra `MultiValueMap` trong mục 5 và tạo fixture/phân quyền test:

```java
@Test
@WithMockUser(username = "studentA", roles = "STUDENT")
void rejectDifferentDuplicateReportIds() throws Exception {
    mockMvc.perform(get("/api/reports")
            .param("reportId", "101", "202"))
        .andExpect(status().isBadRequest());
}

@Test
@WithMockUser(username = "studentA", roles = "STUDENT")
void rejectEvenIdenticalDuplicateReportIds() throws Exception {
    mockMvc.perform(get("/api/reports")
            .param("reportId", "101", "101"))
        .andExpect(status().isBadRequest());
}
```

`MockMvc` với `param(name, values...)` cho phép tạo nhiều giá trị trong **request parameter map của Mock Servlet**, hữu ích để kiểm tra Controller/validation. Nó **không tự chứng minh** encoding của URL thực hay cách proxy chuyển tiếp tham số. Nếu phần kiểm thử nhắm vào bất đồng parser giữa gateway và backend, cần test end-to-end qua HTTP trên staging được phép.

### 10.2. Kiểm tra không xử lý nghiệp vụ khi input mơ hồ

Một response `400` chưa đủ nếu Controller đã thực hiện side effect trước khi validate. Với endpoint đọc, có thể verify Service **không được gọi**; với endpoint ghi, cần kiểm tra dữ liệu sau request không thay đổi.

Ví dụ ý tưởng test Spring:

```java
@Test
@WithMockUser(username = "studentA", roles = "STUDENT")
void duplicateMustNotReachBusinessService() throws Exception {
    mockMvc.perform(get("/api/reports")
            .param("reportId", "101", "202"))
        .andExpect(status().isBadRequest());

    verifyNoInteractions(reportService);
}
```

Ví dụ này giả định `reportService` là mock trong test context và không có lời gọi từ setup/filter khác; điều chỉnh fixture/import theo cấu trúc dự án. Nếu dùng repository thật, có thể assert không có truy vấn ngoài mong đợi bằng hook/test DB hoặc quan sát có kiểm soát.

### 10.3. Kiểm tra giá trị đơn hợp lệ và phân quyền

```java
@Test
@WithMockUser(username = "studentA", roles = "STUDENT")
void singleReportIdMustStillCheckOwnership() throws Exception {
    // Fixture: report 202 thuộc học viên B, không thuộc A.
    mockMvc.perform(get("/api/reports")
            .param("reportId", "202"))
        .andExpect(status().isForbidden());
}
```

Test giả định API chọn `403` khi không có quyền. Một hệ thống có thể dùng `404` để tránh tiết lộ đối tượng; hãy dựa vào contract thực tế. **Bảo vệ HPP không thay thế phân quyền** với một tham số đơn hợp lệ.

## 11. Kiểm thử DAST bằng OWASP ZAP

### 11.1. Chuẩn bị phạm vi và dữ liệu

Trước khi chạy các biến thể HPP:

1. Xác nhận hostname staging, danh sách endpoint/method và quyền kiểm thử **được phê duyệt**.
2. Chuẩn bị tài khoản A/B và bản ghi tổng hợp, không dùng dữ liệu học viên thật.
3. Ghi contract của từng trường: scalar/list, nguồn query/body, kiểu, số lượng, max length và hậu điều kiện.
4. Xác minh ZAP Context/Authentication/Users giúp các request đi tới **API thật**, không chỉ nhận `302` về login.
5. Chọn endpoint **không có side effect** để khảo sát ban đầu; endpoint ghi phải có fixture và cách phục hồi.
6. Giới hạn tốc độ và số request, che cookie/token trong report; không quét host ngoài scope.

### 11.2. Passive scan, active scan và request thủ công

| Cách dùng ZAP | Phù hợp đến đâu với HPP? | Giới hạn |
| --- | --- | --- |
| **Passive scanning** | Xem response/header và request đã ghi nhận | Không tự tạo các trường hợp duplicate để chứng minh parser discrepancy |
| **Spider/AJAX spider** | Khám phá route, thu thập mẫu query từ UI | Không bảo đảm tạo `param=a&param=b` hoặc đến đủ role/state |
| **OpenAPI import** | Biết operation, tham số, kiểu dữ liệu dự kiến | Đặc tả thường mô tả một tham số một lần; không tự kiểm tra mọi bất đồng parser |
| **Request Editor/Manual Request** | Gửi có chủ đích những cặp tham số lặp với dữ liệu mẫu | Cần quan sát hậu điều kiện và scope; một HTTP status không đủ |
| **Fuzzer/test workflow được cấu hình** | Chạy bộ biến thể đã lên kế hoạch với giới hạn yêu cầu | Phải có expected result, tránh số lượng request không kiểm soát |
| **Active scan chung** | Có thể tìm một số dấu hiệu xử lý input không an toàn | Không giả định mọi rule tự phát hiện HPP; có thể tạo side effect |

**Không kết luận “DAST đã kiểm tra HPP” chỉ vì ZAP active scan hoàn tất.** Cần bằng chứng request trùng tham số đã được gửi qua cùng đường vào và được xác minh với đúng policy.

### 11.3. Mẫu request minh họa gửi trong staging

```http
GET /api/reports?reportId=101&reportId=202 HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <student-A-test-token>
Accept: application/json
```

**Kết quả mong đợi** của contract scalar mẫu là HTTP `400 Bad Request`, không có dữ liệu riêng của báo cáo 101 hay 202. Tiếp tục kiểm tra bản ghi request/log đã khử nhạy cảm và, nếu có thao tác ghi, state sau request. Không sao chép bearer token hoặc cookie thật vào ticket.

### 11.4. Chứng minh khác biệt parser bằng bằng chứng chứ không đoán

Nếu gateway báo đã kiểm tra `reportId=101` nhưng backend log ghi giá trị 202, đó là tín hiệu **parser discrepancy** cần điều tra. Để xác minh chính xác, có thể dùng log/tracing **chỉ trên staging**, ghi giá trị đã mask hoặc ID fixture, và đối chiếu:

```text
Request test ID: HPP-03
Raw query (redacted): reportId=101&reportId=202
Gateway-parsed values: [101, 202]
Gateway-selected value: 101    (nếu gateway có quyết định)
Spring-parsed values: [101, 202]
Service-selected value: 202   (nếu có, phải điều tra)
Authorization checked for: 101
Repository executed for: 202
Outcome: unauthorized data access?  [phải chứng minh độc lập]
```

Đây là **bản ghi giả định** nhằm chỉ ra chứng cứ cần thu. Không lạm dụng log toàn bộ request trong production; trường dữ liệu nhạy cảm, mã phiên và thông tin cá nhân phải được bảo vệ. Nếu app đã từ chối duplicate từ đầu, việc ghi `Service-selected value` là không áp dụng.

## 12. SAST hỗ trợ phát hiện HPP đến mức nào?

### 12.1. Tín hiệu mã nguồn có thể rà soát

| Dấu hiệu | Có thể hỏi gì khi code review? | Vì sao chưa đủ kết luận? |
| --- | --- | --- |
| `request.getParameter("id")` | Contract có cho tham số lặp không? | Không có bằng chứng parser bất đồng hoặc tác động bảo mật |
| `params.getFirst("reportId")` | Có chủ ý lấy phần tử đầu không? Có reject duplicate trước không? | Có thể là phương án đã đặc tả và đồng nhất |
| `@RequestParam String role` | Có đang tin quyền do client khai báo không? | Cần kiểm tra Service/SecurityContext thực tế |
| `@RequestParam List<String> tags` | Đây có phải field đa trị hợp lệ? | Lặp tham số có thể là chức năng mong muốn |
| `getQueryString()` rồi tự split/decode | Có lỗi chuẩn hóa, encoding hoặc khác parser proxy không? | Cần xem implementation và các test |
| Gateway kiểm `limit`, backend parse lại `limit` | Có áp validation và sử dụng cùng giá trị không? | Cần trace luồng thực và config gateway |
| Downstream ký/canonicalize query | HMAC/cache key có bao phủ mọi giá trị và thứ tự có nghĩa không? | Phụ thuộc đặc tả ký và cách backend xác minh |

### 12.2. Semgrep: rule định vị API cần review

Một quy tắc **minh họa hẹp** để tìm lời gọi Servlet đọc một giá trị:

```yaml
rules:
  - id: java.servlet-single-parameter-review
    languages: [java]
    severity: INFO
    message: >-
      Review whether this scalar parameter can occur more than once
      and whether duplicate values are rejected consistently.
    metadata:
      category: security
      technology: [java, servlet]
    pattern: $REQ.getParameter($NAME)
```

Rule này **không phát hiện lỗ hổng HPP theo nghĩa đầy đủ**. Nó tìm lời gọi `getParameter`, có thể báo rất nhiều code an toàn; đồng thời **bỏ sót** code dùng `@RequestParam`, `getFirst`, custom parser hoặc binding ở gateway. Do đó nên dùng để khảo sát/triage, không gắn severity cao hay fail CI chỉ vì match.

Ví dụ lệnh khảo sát khi đã cài Semgrep:

```bash
semgrep scan --config rules/java-servlet-review.yml \
  --json --output semgrep-hpp-review.json .
```

Tên đường dẫn `rules/java-servlet-review.yml` chỉ là tên cấu hình giả định nếu người học đặt rule tại đó. Cần tạo test dương/âm và kiểm tra rule có match đúng Java API trong repository thực tế. Quy tắc thực tế có thể cần ràng buộc loại `HttpServletRequest` và các cách gọi thuộc framework để giảm nhiễu.

### 12.3. CodeQL: đọc dữ liệu đã chọn và nguồn sử dụng

CodeQL có thể hỗ trợ lần theo **giá trị tham số đã được parse** từ Controller/Servlet qua Service đến Repository hoặc sink khi query/model tương ứng có hỗ trợ. Nhưng một cảnh báo data-flow thông thường không tự biết **API contract yêu cầu đúng một lần xuất hiện** hay gateway chọn first/last theo cách nào.

Để kiểm tra HPP thực tế cần kết hợp:

- Code review/CodeQL nhằm xác định đầu vào, phương thức parse và nơi giá trị được dùng;
- kiểm tra cấu hình gateway/WAF/cache và việc chuẩn hóa;
- test HTTP thật qua cùng đường mạng trong staging;
- test bảo mật nghiệp vụ trên đúng ID/giá trị đã thực thi.

Không khẳng định “CodeQL không báo thì không có HPP”; và không coi bất kỳ `getParameter` nào là lỗ hổng chưa được chứng minh.

## 13. Phân loại false positive, false negative và coverage gap

| Tình huống | Phân loại ban đầu | Chứng cứ cần thu |
| --- | --- | --- |
| Rule SAST thấy `getParameter` ở endpoint dùng một giá trị, nhưng code đã từ chối duplicate trước khi xử lý | Ứng viên **false positive** của một rule gắn nhãn lỗ hổng | Đường kiểm tra số lần xuất hiện và test HTTP |
| ZAP thấy HTTP `400` khi gửi duplicate đúng contract | **Hành vi bảo vệ mong muốn** | Response, không có side effect hoặc lộ dữ liệu |
| ZAP gửi duplicate nhưng toàn bộ request bị chuyển về login | **Coverage blocked** | Cấu hình auth/session và endpoint có thực sự nhận request không |
| Parser/WAF nhận giá trị đầu, Service dùng giá trị cuối và truy cập bản ghi trái quyền | **True positive nếu xác minh được** | Trace theo lớp, quyền A/B, kết quả dữ liệu |
| Không có finding nhưng không hề chạy ca duplicate | **Not-tested**, không phải TN | Ma trận test và log chạy |
| Rule HPP dự kiến bao phủ trường hợp trùng trong form nhưng chỉ kiểm tra query | **Có thể false negative của rule cụ thể** | Rule scope, testcase, dữ liệu form và kết quả thực |
| Hai giá trị lặp của `tag` được API hỗ trợ và xử lý an toàn | **Hành vi hợp lệ**, không mặc định là lỗ hổng | Contract, test multi-value và giới hạn số lượng |

**Lưu ý:** nếu một công cụ không hề tuyên bố kiểm tra HPP, việc nó không báo không tự động là false negative. Đó là **khoảng trống coverage** cần API test hoặc rule được thiết kế đúng mục tiêu.

### 13.1. Các bước triage finding

1. Đối chiếu run/commit, host, request, role và scope thực tế.
2. Kiểm tra contract của field: đơn trị hay đa trị, nguồn dữ liệu nào được phép.
3. Xác định chuỗi tham số **trước và sau** từng lớp xử lý quan trọng.
4. Kiểm tra Controller/Service **thực sự dùng giá trị gì** và validation có chạy trên giá trị đó không.
5. Nếu phát hiện liên quan quyền, kiểm tra role/owner/tenant đối với **đúng tài nguyên đã truy cập**.
6. Xác minh hậu điều kiện: dữ liệu phản hồi, bản ghi đã thay đổi hoặc cache entry khi được phép.
7. Kết luận `confirmed`, `false_positive`, `needs_investigation`, `coverage_gap` hay `fixed_and_retested` với bằng chứng đã khử nhạy cảm.

Một response `200` khi gửi duplicate **không tự là lỗ hổng** nếu API chủ đích cho phép danh sách. Một response `400` **không chứng minh mọi lớp parser đồng nhất** nếu có thể xảy ra side effect trước khi từ chối. Hãy dựa trên ngữ cảnh và hậu điều kiện.

## 14. Case study: API đăng ký khóa học qua gateway

### 14.1. Bối cảnh giả định

Nền tảng học tập có:

- `POST /api/enrollments` nhận `courseId` trong form body.
- Gateway kiểm tra khóa học nào được phép đăng ký đối với user A.
- Spring Controller nhận dữ liệu request và gọi EnrollmentService.
- Service ghi bản ghi đăng ký mới qua Repository.

Một client gửi `courseId=101` ở query và `courseId=202` trong body form. Nếu gateway kiểm tra 101 còn Service sử dụng 202 mà **không kiểm tra lại quyền/course eligibility đối với 202**, có thể có lỗi kiểm soát nghiệp vụ. Ngược lại, nếu server từ chối request mơ hồ hoặc Service luôn kiểm tra ủy quyền với 202, rủi ro này có thể đã được chặn.

### 14.2. Bản đồ đường dữ liệu cần vẽ

```mermaid
flowchart TD
    A["POST /api/enrollments<br/>query courseId=101<br/>form courseId=202"] --> B["Gateway / WAF<br/>parse + validate"]
    B --> C["Servlet / Spring<br/>parameter binding"]
    C --> D{"Scalar contract có được<br/>thực thi nhất quán?"}
    D -->|"Không"| E["Service có thể nhận<br/>giá trị không dự kiến"]
    D -->|"Có: reject conflict"| F["400 trước nghiệp vụ"]
    E --> G["Authorization trên đúng courseId"]
    G --> H["Repository ghi enrollment<br/>nếu đúng quyền"]
```

### 14.3. Bài toán cần giải

| Câu hỏi | Thông tin phải kiểm chứng |
| --- | --- |
| Hợp đồng quy định `courseId` ở đâu? | Query, form hay JSON; một lần hay nhiều lần |
| Gateway thực sự kiểm giá trị nào? | Log/cấu hình đã khử nhạy cảm và kiểm tra thử |
| Servlet container tổng hợp các giá trị ra sao? | `getParameterValues`, parser/encoding trong test thực |
| Spring Controller nhận gì? | Binding `@RequestParam` hoặc DTO có bị mất thông tin duplicate? |
| Service kiểm tra điều gì? | Quyền và eligibility trên **ID được ghi** |
| Có side effect không? | Bản ghi enrollment trước/sau trên DB thử nghiệm |
| Đâu là cách sửa? | Reject ambiguity, ràng buộc nguồn dữ liệu, authz ở Service, regression test |

### 14.4. Phương án sửa ưu tiên

1. Định nghĩa lại API contract, ví dụ chỉ nhận một `courseId` trong JSON body và cấm giá trị cạnh tranh từ query/form.
2. Kiểm tra input thuộc **đúng schema, số lần xuất hiện và kiểu dữ liệu** trước logic ghi.
3. Đảm bảo gateway và backend dùng cùng cách chuẩn hóa; không lấy validation ở gateway thay cho kiểm soát ở Service.
4. Service kiểm tra user A **được phép đăng ký đúng courseId thực thi**, kể cả khi có lỗi ở lớp parser ngoài.
5. Thêm test cho trường hợp query/form trùng, đảo thứ tự, cùng/khác giá trị, và các ca đã gửi hợp lệ.
6. Xác minh không tạo bản ghi sai với request bị từ chối; quét lại trên staging có cùng proxy.

Không sửa bằng cách chọn first/last tùy tiện để giữ cho request “hoạt động”. Hãy ưu tiên loại bỏ mơ hồ hoặc chuẩn hóa đúng contract và áp kiểm tra quyền trên giá trị cuối cùng.

## 15. Đưa kiểm thử HPP vào CI/CD

### 15.1. Giai đoạn và công cụ

| Giai đoạn | Kiểm tra phù hợp | Mục tiêu |
| --- | --- | --- |
| **Pull request** | Unit/MockMvc test reject duplicate scalar, test list hợp lệ, Semgrep/CodeQL ở code thay đổi | Phát hiện lệch contract hoặc helper parse thiếu kiểm soát |
| **Integration/build** | HTTP test qua Spring + Servlet container, query/form mix, test proxy nếu có | Xác minh hành vi parser thực tế và không có side effect |
| **Staging sau deploy** | ZAP manual/API workflow trên host được duyệt, authenticated A/B tests | Kiểm tra gateway–WAF–backend và phân quyền thực |
| **Đánh giá định kỳ** | So sánh hành vi khi nâng Spring, container, gateway, WAF và API spec | Phát hiện regression parser/canonicalization |
| **Sau khắc phục** | Chạy lại ca đã từng sai, ca âm và kiểm tra side effect | Chứng minh sửa nguyên nhân thay vì tắt cảnh báo |

### 15.2. Quality gate theo ba trục

Đánh giá riêng:

1. **Execution health:** test/DAST có thực sự chạy trên đúng build, host và tài khoản không?
2. **Coverage:** các ca scalar duplicate, multi-value hợp lệ, query/form mix và authz trên đối tượng đã được test chưa?
3. **Security:** có phát hiện đã xác minh dẫn đến truy cập trái quyền, bỏ qua giới hạn hoặc sai nghiệp vụ không?

Không cho phép pipeline “xanh” vì không có alert khi ZAP chưa đăng nhập được hoặc test suite không tạo request trùng. Nếu một test bị skip vì thiếu fixture, ghi trạng thái `coverage_incomplete` và người phụ trách, không mặc định passed.

### 15.3. Mẫu kết quả kiểm thử

```yaml
assessment_id: "HPP-STAGING-EXAMPLE-001"
service: "learning-api-example"
environment: "staging"
build: "commit-under-test"
case_id: "HPP-03"
request:
  method: "GET"
  route: "/api/reports"
  parameter_names: ["reportId", "reportId"]
  test_values: ["101", "202"]
  role: "student-A-test"
  credential_recorded: false
contract:
  reportId:
    cardinality: 1
    duplicate_policy: "reject"
observed:
  http_status: 400
  business_action_executed: false
  unauthorized_data_returned: false
classification: "verified_expected_behavior"
coverage:
  endpoint_reachable: true
  duplicate_case_exercised: true
  postcondition_checked: true
owner: "backend-security-team"
```

Đây là **báo cáo minh họa**, không phải kết quả từ hệ thống thật. Trong tình huống thực tế, log cần gắn run ID, phiên bản parser/gateway/ứng dụng, timestamp và bằng chứng đã khử nhạy cảm. Không lưu cookie/token, thông tin cá nhân hoặc dữ liệu nhạy cảm vào artifact chung.

### 15.4. Theo dõi coverage có ý nghĩa

- **Scalar-parameter coverage:** số trường đơn trị nhạy cảm có test lặp giống/lặp khác trên tổng trường đã duyệt.
- **Source coverage:** query, form, route, JSON (nếu áp dụng) và đường reverse proxy được test đúng hợp đồng.
- **Role/ownership coverage:** kịch bản dùng tài nguyên của mình/người khác được kiểm chứng.
- **Normalization coverage:** case percent-encoding, đổi thứ tự và mixed-source thực sự đã chạy.
- **Regression stability:** sau nâng framework/proxy/WAF, test không thay đổi kết luận ngoài dự kiến.
- **False-positive burden:** số alert chỉ báo duplicate hợp lệ hoặc API match mà không có tác động bảo mật.

**Không dùng số lượng URL hoặc tổng số finding làm đại diện cho HPP coverage.** Một endpoint có thể được crawl đầy đủ nhưng chưa có bất kỳ ca trùng tham số nào.

## 16. Bài tập thực hành có đáp án định hướng

**Bối cảnh:** đội phát triển cho phép endpoint:

```text
GET /api/courses?tag=java&tag=security&sort=recent&limit=20
```

Hợp đồng:

- `tag`: có thể lặp tối đa 4 giá trị, mỗi giá trị thuộc danh sách hợp lệ;
- `sort`: đúng một lần, chỉ `recent` hoặc `title`;
- `limit`: đúng một lần, số nguyên từ 1 đến 100;
- ngoài ra không cho tham số khác;
- quyền dữ liệu được kiểm tra theo người đang đăng nhập.

### Câu hỏi

1. Request `?tag=java&tag=security&sort=recent&limit=20` có phải HPP gây lỗi không?
2. Request `?tag=java&sort=recent&sort=title&limit=20` cần trả gì?
3. Request `?tag=java&sort=recent&limit=20&limit=2000` cần xử lý thế nào?
4. Nếu WAF chọn `limit=20` còn backend dùng `2000` và trả lượng dữ liệu vượt giới hạn thì phát hiện thuộc loại nào?
5. Nếu ZAP không báo cảnh báo nào nhưng chưa gửi request có duplicate, có được kết luận không có HPP không?
6. Rule Semgrep tìm `getParameter("limit")` có đủ bằng chứng tồn tại lỗ hổng chưa?
7. Vì sao cần test qua gateway thay vì chỉ dùng MockMvc?

### Đáp án định hướng

1. **Không.** `tag` được phép lặp, đó là hành vi hợp lệ nếu mọi giá trị và số lượng đều đáp ứng contract.
2. **Từ chối**, ví dụ `400`, vì `sort` đơn trị và xuất hiện hai lần.
3. **Từ chối**, không chọn 20 rồi bỏ qua 2000 hoặc ngược lại; `limit` vừa bị lặp vừa có phần tử ngoài ngưỡng.
4. Có **bất đồng parser/validation** với tác động bỏ qua giới hạn; xác minh end-to-end và hậu điều kiện rồi phân loại finding thực.
5. **Không.** Đây là **coverage gap**; không nên coi là true negative.
6. **Chưa.** Rule định vị API đọc một giá trị nhưng cần kiểm tra logic chống trùng, parser thực tế và tác động nghiệp vụ.
7. MockMvc kiểm tra Spring binding và Controller trong môi trường giả lập; gateway, WAF, reverse proxy hoặc Servlet container thực tế có thể chuẩn hóa khác nhau.

## 17. Checklist trước khi xác nhận HPP đã được kiểm soát

- [ ] Có danh mục route, HTTP method, nguồn query/form/body và hợp đồng schema rõ ràng.
- [ ] Mỗi tham số được phân loại **đơn trị** hay **đa trị được phép lặp**, không suy từ UI.
- [ ] Scalar quan trọng có kiểm tra số lần xuất hiện trước validation và hành động nghiệp vụ.
- [ ] Trường đa trị có giới hạn số lượng/độ dài và kiểm tra từng giá trị.
- [ ] Đã thử duplicate giống nhau, khác nhau, đảo thứ tự, giá trị rỗng, thiếu/sai kiểu.
- [ ] Đã thử tên parameter percent-encoded hoặc biến thể chuẩn hóa phù hợp parser đang dùng.
- [ ] Nếu query và form cùng tên có thể được gửi, đã xác minh chính sách nguồn/ưu tiên hoặc từ chối nhập nhằng.
- [ ] Đã rà việc Spring/Servlet chuyển mảng giá trị thành scalar, không kết luận dựa trên giả định phiên bản.
- [ ] Gateway/WAF/cache/ứng dụng có chính sách canonicalization nhất quán và có integration test.
- [ ] Authorization kiểm tra trên **đúng tài nguyên/giá trị mà Service thực sự sử dụng**.
- [ ] Request không hợp lệ bị từ chối **trước side effect**, trạng thái DB/cache được kiểm tra khi cần.
- [ ] API có thể nhận danh sách hợp lệ vẫn hoạt động đúng, không bị chặn sai bởi rule quá rộng.
- [ ] Semgrep/CodeQL được dùng để bổ sung code review, không coi một pattern match là chứng minh HPP.
- [ ] ZAP/API test chạy trên staging được phép, đúng role/session, có fixture và giới hạn yêu cầu.
- [ ] Đã phân biệt finding thật, false positive, false negative của rule có mục tiêu và coverage gap.
- [ ] Kết quả CI/CD có run/build ID, ca kiểm thử, bằng chứng khử nhạy cảm và hành động tái kiểm tra.

**Ghi nhớ:** HTTP parameter pollution không đơn thuần là “URL có hai dấu `=`”. Rủi ro phát sinh khi **cùng dữ liệu được các tầng phân tích và dùng khác nhau**, nhất là trước kiểm tra quyền, giới hạn hoặc tạo cache key. Hãy quy định cardinality rõ ràng, từ chối tham số đơn trị bị lặp khi hợp đồng không cho phép, thống nhất parser/canonicalization và kiểm tra quyền trên giá trị thực sự sử dụng. ZAP giúp xác minh hành vi qua HTTP; Semgrep/CodeQL giúp đọc đường mã; test tích hợp và regression trong CI/CD giúp bảo đảm mọi lớp tiếp tục hiểu request nhất quán.
