# Query parameter, path variable và các giá trị tùy chọn

> **Chương:** HTTP và Spring MVC  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Phạm vi:** Học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt vai trò của **path variable** và **query parameter** trong hợp đồng HTTP và trong cơ chế routing/binding của Spring MVC.
2. Sử dụng **@PathVariable**, **@RequestParam**, **required**, **defaultValue**, **Optional<T>**, **@DateTimeFormat** và kiểu dữ liệu phù hợp để mô hình hóa tham số bắt buộc hoặc tùy chọn.
3. Thiết kế các scenario cho tham số **không xuất hiện**, **có nhưng rỗng**, **không hợp lệ**, **lặp lại**, **đúng biên** hoặc **không khớp route**.
4. Xác minh status, JSON, pagination, filtering và kết quả truy vấn thật bằng **JUnit**, **MockMvc**, **Spring TestContext** và **PostgreSQL Testcontainers**.
5. Nhận biết những giới hạn của MockMvc và lựa chọn full HTTP integration test khi cần kiểm chứng network, reverse proxy, URL encoding hoặc nhiều dịch vụ.

## 1. Vấn đề: một URL có nhiều loại đầu vào, mỗi loại có ý nghĩa khác nhau

Giả sử hệ thống giữ hàng có hai chức năng:

~~~http
GET /v1/reservations/4a00619e-3ec1-40bc-9a4f-8ba06cf0f9b2

GET /v1/reservations?status=CONFIRMED&page=0&size=20
~~~

Ở URL thứ nhất, đoạn UUID sau **/reservations/** xác định **một reservation cụ thể**; đây là **path variable**. Ở URL thứ hai, **status**, **page** và **size** điều chỉnh **cách tìm/lọc danh sách**; đây là **query parameters**.

Nếu chỉ kiểm tra rằng controller đã được gọi mà không xác nhận framework bind đúng tham số, API có thể mắc các lỗi như:

- Request **/reservations/abc** bị coi là ID hợp lệ dù hợp đồng đòi UUID.
- **?status=CONFIRMED** không được sử dụng, hệ thống trả cả đơn CANCELLED.
- Thiếu **size** khiến API lỗi 500 thay vì sử dụng giá trị mặc định đã công bố.
- **?page=-1** làm query OFFSET sai hoặc trở thành lỗi SQL.
- **?status=** bị coi là bộ lọc hợp lệ dù sản phẩm muốn từ chối đầu vào rỗng.
- **?status=CONFIRMED&status=CANCELLED** bị xử lý không nhất quán giữa môi trường test và proxy.

Những lỗi này không chỉ thuộc unit test của service. Chúng xuất hiện ở ranh giới **HTTP → Spring MVC routing → conversion/validation → controller → service → database**. Integration test phải kiểm chứng được cả dữ liệu truyền qua HTTP lẫn hệ quả nghiệp vụ.

## 2. Hiểu vị trí của query và path trong HTTP

~~~mermaid
flowchart LR
    U["GET /v1/reservations/{id}?includeHistory=true"] --> R[Spring MVC DispatcherServlet]
    R --> M[HandlerMapping: chọn route]
    M --> B[Argument resolvers: bind và convert]
    B --> V[Controller: kiểm tra hợp đồng]
    V --> S[Application Service]
    S --> D[(PostgreSQL thật)]
    V --> H[HTTP response]
    D --> H
~~~

| Thành phần | Ví dụ | Vai trò hợp đồng | Cách kiểm thử |
|---|---|---|---|
| **Path variable** | **/reservations/{reservationId}** | Định danh tài nguyên được truy cập | Đúng ID, ID không tồn tại, sai kiểu, thiếu segment |
| **Query parameter** | **?status=CONFIRMED** | Lọc/thay đổi cách biểu diễn hoặc xử lý yêu cầu | Vắng mặt, hợp lệ, rỗng, sai enum, nhiều giá trị |
| **Pagination** | **?page=0&size=20** | Chọn một trang trong tập kết quả | Default, page/size biên, thứ tự ổn định |
| **Request header** | **Accept**, **Authorization** | Content negotiation, authentication | 200/401/403/406 và response content type |
| **Request body** | JSON tạo reservation | Dữ liệu mới để thực hiện command | Binding, Bean Validation, trạng thái DB sau command |

**Path variable** nằm trong cấu trúc đường dẫn và có thể tham gia quyết định route nào được chọn. **Query parameter** là dữ liệu sau dấu hỏi; thông thường Spring MVC route tới cùng một handler rồi dùng **@RequestParam** để bind, nhưng có thể cấu hình điều kiện **params** trong mapping để chọn handler theo sự hiện diện/giá trị query parameter.

Ví dụ **GET /v1/reservations/UUID?expand=events** vẫn truy cập cùng tài nguyên theo ID; **expand** chỉ quyết định có mở rộng thông tin trả về hay không. Tuy nhiên đó là một **quy ước thiết kế API**, không có quy tắc cứng bắt buộc mọi ứng dụng phải thiết kế như vậy.

### 2.1. So sánh kết quả khi thiếu thành phần

~~~text
GET /v1/reservations/0b...        → route GET /{reservationId} được chọn
GET /v1/reservations             → route GET / được chọn nếu có
GET /v1/reservations/            → có thể khác /v1/reservations tùy cấu hình
GET /v1/reservations?page=1      → chọn route danh sách; bind page
GET /v1/reservations?page=       → route danh sách; page có giá trị rỗng
~~~

Không mặc định cho rằng mọi đường dẫn có hoặc không có dấu gạch chéo cuối sẽ được coi giống nhau. Điều đó phụ thuộc phiên bản/framework và cấu hình URL matching. Test nên dùng chính đường dẫn mà API công bố.

## 3. @PathVariable: định danh trong URL

### 3.1. Mapping và chuyển đổi kiểu

~~~java
import java.util.UUID;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/v1/reservations")
class ReservationController {
    private final ReservationQueryService service;

    ReservationController(ReservationQueryService service) {
        this.service = service;
    }

    @GetMapping("/{reservationId}")
    ReservationView findOne(
            @PathVariable("reservationId") UUID reservationId) {
        return service.findOne(reservationId);
    }
}
~~~

Ý nghĩa:

1. **@GetMapping("/{reservationId}")** định nghĩa route chứa một path segment.
2. **@PathVariable("reservationId")** lấy giá trị từ chính segment đó.
3. Spring MVC dùng conversion service để chuyển **String → UUID** trước khi gọi method.
4. Service chịu trách nhiệm tìm đúng reservation trong kho dữ liệu thật.

Ví dụ ba lớp lỗi khác nhau:

| Request | Giai đoạn xử lý | Kết quả hợp lý theo hợp đồng ví dụ |
|---|---|---|
| **/v1/reservations/{UUID có thật}** | Route + conversion + service query | **200** và JSON reservation |
| **/v1/reservations/{UUID không tồn tại}** | Route + conversion đạt, DB không có row | **404**, không phải conversion error |
| **/v1/reservations/not-a-uuid** | Route đạt, conversion thất bại | **400**, không gọi service |
| **/v1/reservations/** không có ID | Không khớp route ID; có thể trùng route khác tùy cấu hình | Thường **404** nếu không có mapping tương ứng |

**404 vì resource không tồn tại** và **400 vì ID sai cú pháp** là hai nhánh khác nhau, cần hai case riêng. Cần mô tả rõ status do hợp đồng chọn và cơ chế exception handling đã được cấu hình; không coi mọi ứng dụng tự động có cùng cấu trúc error JSON.

### 3.2. Path variable có thực sự là tùy chọn không?

Một bẫy thiết kế phổ biến:

~~~java
@GetMapping("/{id}")
ReservationView get(
        @PathVariable(name = "id", required = false) String id) {
    // ...
}
~~~

**required=false** không làm **/v1/reservations** tự động khớp route **/v1/reservations/{id}**. Trước khi Spring bind argument, **HandlerMapping** phải chọn được một đường dẫn phù hợp. Route có **/{id}** bình thường đòi một segment.

Nếu API muốn cả hai dạng, có hai cách minh bạch:

~~~java
@GetMapping
ReservationPage list() {
    return service.findAll();
}

@GetMapping("/{id}")
ReservationView get(@PathVariable("id") UUID id) {
    return service.findOne(id);
}
~~~

Đoạn trên chỉ minh họa cách tách mapping; các kiểu/biến được giả định đã định nghĩa ở ứng dụng. Nếu buộc sử dụng **một method với nhiều route**, có thể khai báo mapping cho cả route có ID và route không có ID, rồi bind **Optional** hoặc **required=false**, nhưng phải xác minh hành vi ở từng route và không làm mờ ý nghĩa nghiệp vụ của API.

**Khuyến nghị thực hành:** Nếu trả một resource và tìm danh sách có ngữ nghĩa khác nhau, hãy dùng **hai handler rõ ràng**.

### 3.3. Encoding, dấu gạch chéo và nguy cơ xử lý sai URL

Path segment không giống một chuỗi tùy ý. Các ký tự **/**, **?**, **#** có vai trò đặc biệt trong URI và phải được encode đúng khi chúng là một phần của dữ liệu.

- **%2F** biểu diễn slash được percent-encode, nhưng cách servlet container/proxy xử lý encoded slash có thể khác nhau và có các hạn chế bảo mật.
- **%20** biểu diễn khoảng trắng được percent-encode trong path; không tự thay dấu cộng vào path để thay cho khoảng trắng.
- Nhiều ký tự Unicode cần được client mã hóa theo UTF-8/percent encoding.
- Nếu business key có slash, cân nhắc dùng UUID/surrogate identifier cho path; không sửa bảo mật URL decoding tùy tiện chỉ để pass test.

**MockMvc** hữu ích để kiểm tra binding trong Spring MVC, nhưng nếu yêu cầu là kiểm chứng hành vi thật qua reverse proxy, firewall, URI normalization hoặc servlet container, phải bổ sung test gửi **HTTP qua cổng thật** với cùng hạ tầng liên quan.

## 4. @RequestParam: lọc, phân trang và tùy chọn

### 4.1. Tham số bắt buộc

~~~java
@GetMapping("/by-customer")
List<ReservationView> byCustomer(
        @RequestParam("customerId") UUID customerId) {
    return service.findByCustomer(customerId);
}
~~~

Mặc định, **@RequestParam** cho một giá trị đơn thông thường là **required=true**, trừ khi có cấu hình làm nó tùy chọn. Nếu **customerId** không xuất hiện, Spring MVC thường trả **400** trước khi vào controller. Nếu có giá trị không chuyển được thành UUID, conversion cũng thường trả **400**.

**Có mà rỗng** không nhất thiết tương đương **vắng mặt** với mọi kiểu dữ liệu. Với UUID và converter phù hợp, chuỗi rỗng có thể được chuyển thành null và bị coi là thiếu sau conversion. Với String, chuỗi rỗng có thể vẫn là một chuỗi hợp lệ tùy cấu hình binding. Hãy kiểm thử các trường hợp theo phiên bản và cấu hình ứng dụng, thay vì dựa vào suy đoán.

### 4.2. Tham số tùy chọn với required=false

~~~java
@GetMapping("/search")
List<ReservationView> search(
        @RequestParam(name = "status", required = false)
        String status) {
    // status có thể là null khi query không chứa status.
    return service.search(status);
}
~~~

Mẫu này phù hợp khi framework hoặc API nội bộ dùng **null** để biểu diễn “không có bộ lọc”. Tuy nhiên, String rỗng **""** có thể là một trạng thái khác; nếu business rule không chấp nhận status rỗng, cần chủ động kiểm tra hoặc định nghĩa một contract rõ.

### 4.3. Tham số tùy chọn bằng Optional<T>

~~~java
@GetMapping("/search")
List<ReservationView> search(
        @RequestParam("status") Optional<ReservationStatus> status) {
    return service.search(status);
}
~~~

Spring MVC hỗ trợ kiểu **Optional** cho tham số request. Khi tham số không xuất hiện, controller nhận **Optional.empty()** thay vì một giá trị mặc định giả. Nếu có chuỗi hợp lệ như **CONFIRMED**, conversion tạo **Optional.of(ReservationStatus.CONFIRMED)**.

Nếu enum sai như **?status=UNKNOWN**, cần kỳ vọng lỗi chuyển đổi kiểu (thường **400**) trước khi gọi service. Trường hợp **?status=** phải được quy định riêng: tùy converter/binding, giá trị rỗng có thể chuyển thành empty/null. Đừng mặc định rằng **Optional** luôn phân biệt được **không xuất hiện** và **xuất hiện nhưng rỗng**; nếu contract yêu cầu phân biệt, hãy đọc và kiểm tra raw request parameter.

**Một chi tiết quan trọng:** **Optional<T>** chỉ diễn đạt sự hiện diện của một giá trị, không phải một phép xác nhận rằng giá trị đó hợp lệ. Kiểm tra domain range, quy tắc nghiệp vụ và validation vẫn cần thiết.

### 4.4. Tham số có defaultValue

~~~java
@GetMapping
ReservationPage list(
        @RequestParam(defaultValue = "0") int page,
        @RequestParam(defaultValue = "20") int size) {
    return service.search(page, size);
}
~~~

Khi dùng **defaultValue**, Spring MVC sử dụng giá trị mặc định nếu tham số không được gửi **hoặc** được gửi dưới dạng chuỗi rỗng trong xử lý thông thường; khai báo này cũng ngầm làm tham số không bắt buộc. Do vậy:

| Request | page | size |
|---|---:|---:|
| **GET /v1/reservations** | 0 | 20 |
| **?page=2** | 2 | 20 |
| **?size=5** | 0 | 5 |
| **?page=&size=** | 0 | 20 |
| **?page=abc** | Conversion thất bại → thường 400 | Không nên chạy service |

Default không phải validation. **?size=-1** có thể được bind thành int -1; service/controller phải chặn vì giá trị này không đáp ứng hợp đồng phân trang. Cũng nên có giới hạn trên, ví dụ **size <= 100**, để ngăn truy vấn quá lớn.

### 4.5. Tham số kiểu ngày, enum và UUID

~~~java
@GetMapping("/history")
List<ReservationView> history(
        @RequestParam("customerId") UUID customerId,
        @RequestParam(name = "from", required = false)
        @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
        LocalDate from,
        @RequestParam(name = "status", required = false)
        ReservationStatus status) {
    return service.history(customerId, from, status);
}
~~~

Đây là một **mẫu cú pháp**; các import **java.time.LocalDate**, **org.springframework.format.annotation.DateTimeFormat** và kiểu service/enum cần có trong project. Nếu muốn ngày chuẩn **yyyy-MM-dd**, hãy kiểm tra **?from=2026-01-31** hợp lệ và **?from=31-01-2026** không hợp lệ theo format đã định.

Thời điểm ngày giờ có timezone là vấn đề khác: nếu API nhận thời điểm tuyệt đối, nên xác định rõ **Instant** hay **OffsetDateTime**, precision và timezone. Đừng tự suy diễn rằng **LocalDate** có múi giờ hoặc mọi khoảng từ 00:00 đến 23:59 luôn có 24 giờ (vì daylight saving ở một số timezone).

### 4.6. Tham số lặp lại hoặc có nhiều giá trị

~~~http
GET /v1/reservations?status=CONFIRMED&status=CANCELLED
GET /v1/reservations?tag=priority&tag=manual
~~~

Nếu API hỗ trợ nhiều status/tag, có thể bind kiểu collection:

~~~java
@GetMapping("/by-tags")
List<ReservationView> findByTags(
        @RequestParam("tag") List<String> tags) {
    return service.findByTags(tags);
}
~~~

Đối với **List<String>**, Spring MVC có thể xử lý nhiều giá trị và một số kiểu dữ liệu phân tách bằng dấu phẩy theo converter; hãy quyết định và kiểm thử **một quy tắc gửi danh sách** có tính hợp đồng, thay vì dựa vào những biến thể tình cờ hoạt động.

Nếu API chỉ cho **một status** nhưng client gửi hai status, binding vào scalar có thể chọn một giá trị hoặc áp dụng conversion không như mong đợi. Đừng mặc định rằng Spring tự báo 400 khi query key xuất hiện hai lần. Khi bắt buộc từ chối duplicate key, kiểm tra số lượng giá trị raw trước khi bind hoặc dùng **MultiValueMap**/request parameter API có chủ đích.

~~~java
import org.springframework.util.MultiValueMap;

@GetMapping("/strict-search")
ReservationPage strictSearch(
        @RequestParam MultiValueMap<String, String> params) {
    List<String> statuses = params.get("status");
    if (statuses != null && statuses.size() > 1) {
        throw new ResponseStatusException(
            HttpStatus.BAD_REQUEST,
            "status must appear at most once"
        );
    }
    // Parse các giá trị và gọi service theo contract.
    throw new UnsupportedOperationException("Phần xử lý search lược bỏ");
}
~~~

Đây là đoạn minh họa cách **đếm giá trị query**, không phải endpoint đầy đủ để dùng production. Nếu dùng nó, cần bổ sung import **HttpStatus**, **ResponseStatusException** và triển khai phần parse/search. Với API yêu cầu canonical URL, có thể quy định rõ cách chuẩn hóa/trả lỗi cho key lặp, chuỗi rỗng, khoảng trắng và danh sách.

## 5. Xác định rõ trạng thái vắng mặt, rỗng và giá trị không hợp lệ

Một trong những nguồn lỗi tinh vi nhất là dùng chung từ **“không có giá trị”** cho các trường hợp khác nhau.

| Dạng request | Điều quan sát được từ HTTP | Đề xuất thiết kế hợp đồng |
|---|---|---|
| **/reservations** | Không có query key status | Không lọc theo status nếu filter tùy chọn |
| **?status** | Query key status xuất hiện nhưng không có nội dung sau dấu bằng | Có thể xem là rỗng; phải chọn hành vi công bố |
| **?status=** | Query key status xuất hiện với chuỗi rỗng | Có thể từ chối 400 hoặc coi là không lọc theo quyết định API |
| **?status=%20** | Có khoảng trắng (sau URL decoding) | Không mặc định là giá trị enum hợp lệ |
| **?status=CONFIRMED** | Có một giá trị enum hợp lệ | Lọc những row trạng thái CONFIRMED |
| **?status=UNKNOWN** | Có chuỗi nhưng không thuộc enum | 400 khi conversion thất bại |
| **?status=CONFIRMED&status=CANCELLED** | Có hai giá trị cùng key | Hỗ trợ danh sách hoặc từ chối duplicate; phải định nghĩa rõ |
| **?size=** với defaultValue | Query key size có chuỗi rỗng | Giá trị default thường được áp dụng |
| **?size=0** | Một số nguyên hợp lệ về cú pháp nhưng không hợp lệ về miền nghiệp vụ | Từ chối 400 bằng range check |
| **?size=abc** | Không chuyển được sang int | 400 trước khi chạy query |

**Phân biệt HTTP với JSON:** Trong URL query thông thường không có khái niệm null kiểu JSON. Gửi **?status=null** tức gửi **bốn ký tự “null”**, không phải truyền một giá trị null typed. JSON body **{"status": null}** thuộc một cơ chế binding khác hoàn toàn.

### 5.1. Đừng sử dụng default để che một hợp đồng cần “không được phép rỗng”

Nếu API quy định **?size=** phải lỗi vì client đã chủ động gửi tham số không hợp lệ, việc khai báo **@RequestParam(defaultValue="20")** có thể che mất sự khác biệt đó. Khi đó có thể:

1. Bind raw String hoặc kiểm tra sự hiện diện của query key qua request.
2. Nếu key có nhưng nội dung rỗng, trả 400 với error code rõ.
3. Nếu key vắng mặt, áp dụng default.
4. Nếu key có nội dung, chuyển đổi và kiểm tra miền hợp lệ.

Không tồn tại một cách đúng cho tất cả API. Điểm quan trọng là test phải bảo vệ **lựa chọn được ghi trong hợp đồng**.

### 5.2. Missing, null và blank có thể đi qua conversion khác nhau

Với một tham số **String**, **null**, **""** và **"   "** có thể là ba giá trị khác nhau. Với **UUID**, enum, number hoặc date, chuỗi rỗng có thể được converter chuyển thành null, trong khi chuỗi chứa ký tự không hợp lệ phát sinh lỗi conversion.

Không nên ghi một bài test **Optional** và cho rằng nó phân biệt được tất cả các trạng thái trên. Nếu cần ghi lại sự hiện diện của query key chính xác, dùng **HttpServletRequest.getParameterMap()**, **getParameterValues()**, hoặc **MultiValueMap**, và kiểm thử ngay ở HTTP boundary.

### 5.3. Validation kiểu dữ liệu và validation nghiệp vụ

Có hai nhóm lỗi:

- **Lỗi cú pháp/chuyển đổi:** **page=abc**, **reservationId=xyz**, **status=NOT_A_STATUS**, **from=31/01/2026** không đúng định dạng. Thường được MVC phát hiện khi bind và trả 400 theo handler mặc định hoặc chính sách custom.
- **Lỗi miền nghiệp vụ:** **page=-1**, **size=0**, **size=1000000**, khoảng ngày **from > to**. Chúng có thể là giá trị Java hợp lệ nhưng không đáp ứng contract. Cần validation tại API hoặc service; sau đó ánh xạ thành 400 có cấu trúc lỗi ổn định.

Trong Spring MVC, có thể dùng constraint **@Min**, **@Max**, **@Positive** và cơ chế method validation thích hợp với phiên bản Spring/Spring Boot đang dùng. Tuy nhiên không nên mặc định hình dạng exception/error JSON giống nhau giữa các phiên bản và cấu hình **@Validated**. Bài thực hành tiếp theo sử dụng kiểm tra miền tường minh để dễ quan sát hành vi.

## 6. Thiết kế API ví dụ đầy đủ để có thể kiểm thử tích hợp

Ta thiết kế **Inventory Reservation Query API** có hai endpoint:

~~~http
GET /v1/reservations/{reservationId}
GET /v1/reservations?customerId={uuid}&status=CONFIRMED&page=0&size=20
~~~

Hợp đồng cụ thể của ví dụ:

1. **reservationId** trong path là UUID bắt buộc. UUID đúng cú pháp nhưng không có row trả **404**; UUID sai cú pháp trả **400**.
2. **customerId** và **status** ở query là tùy chọn. Vắng mặt nghĩa là **không lọc theo trường đó**.
3. **status** nhận một trong các giá trị **CONFIRMED**, **CANCELLED**; giá trị ngoài enum bị từ chối **400**.
4. **page** mặc định **0**, phải không âm; **size** mặc định **20**, giới hạn **1 đến 100**.
5. Search trả JSON gồm **items**, **page**, **size**. Khi không có kết quả, trả **200** với **items=[]**, không phải 404.
6. Phân trang cần **thứ tự xác định**: **created_at DESC, reservation_id DESC** để tránh kết quả bất định khi nhiều row có timestamp bằng nhau.
7. Bộ test chỉ dựa trên quy tắc query key một lần; nếu sản phẩm muốn từ chối key lặp, cần bổ sung validation raw values như mục 4.6.

Các mã HTTP, schema và tên response là **hợp đồng minh họa** của bài; ứng dụng thực tế có thể chọn quy ước khác.

### 6.1. Schema PostgreSQL rút gọn

Giả sử migration của ứng dụng tạo bảng:

~~~sql
CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('CONFIRMED', 'CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX idx_reservations_customer_status_created
    ON reservations(customer_id, status, created_at DESC);
~~~

Sơ đồ này cố tình chỉ chứa trường cần cho bài **query/path/optional**. Hệ thống giữ hàng thật có thể có **orderId, sku, quantity, ledger, outbox**, unique constraints và FK. Khi áp dụng, fixture/cleanup và assert phải tương thích schema thật, không tự sửa production migration chỉ để trùng ví dụ.

### 6.2. DTO, enum và controller

~~~java
import java.time.OffsetDateTime;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

enum ReservationStatus {
    CONFIRMED,
    CANCELLED
}

record ReservationView(
        UUID reservationId,
        UUID customerId,
        ReservationStatus status,
        OffsetDateTime createdAt
) {}

record ReservationPage(
        List<ReservationView> items,
        int page,
        int size
) {}

@RestController
@RequestMapping("/v1/reservations")
class ReservationQueryController {

    private final ReservationQueryService queries;

    ReservationQueryController(ReservationQueryService queries) {
        this.queries = queries;
    }

    @GetMapping("/{reservationId}")
    ReservationView findOne(
            @PathVariable("reservationId") UUID reservationId) {
        return queries.findOne(reservationId);
    }

    @GetMapping
    ReservationPage search(
            @RequestParam("customerId") Optional<UUID> customerId,
            @RequestParam("status") Optional<ReservationStatus> status,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size) {
        return queries.search(customerId, status, page, size);
    }
}
~~~

**Một lựa chọn quan trọng:** Với **Optional<UUID> customerId** và **Optional<ReservationStatus> status**, khi filter vắng mặt, service nhận **Optional.empty()**. Không viết “chuỗi UUID rỗng” vào database hay ép thành giá trị giả để biểu diễn điều kiện không lọc.

### 6.3. Service có truy vấn SQL thật và kiểm tra giá trị biên

Để minh họa cách Optional thực sự ảnh hưởng truy vấn, ta dùng **NamedParameterJdbcTemplate**, không mock repository. SQL được xây động theo filter xuất hiện:

~~~java
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
class ReservationQueryService {

    private final NamedParameterJdbcTemplate jdbc;

    ReservationQueryService(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    private final RowMapper<ReservationView> mapper =
            (ResultSet rs, int rowNum) ->
                new ReservationView(
                    rs.getObject("reservation_id", UUID.class),
                    rs.getObject("customer_id", UUID.class),
                    ReservationStatus.valueOf(rs.getString("status")),
                    rs.getObject(
                        "created_at",
                        java.time.OffsetDateTime.class
                    )
                );

    ReservationView findOne(UUID id) {
        List<ReservationView> rows = jdbc.query(
            """
            SELECT reservation_id, customer_id, status, created_at
            FROM reservations
            WHERE reservation_id = :id
            """,
            Map.of("id", id),
            mapper
        );

        return rows.stream().findFirst().orElseThrow(
            () -> new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Reservation not found"
            )
        );
    }

    ReservationPage search(
            Optional<UUID> customerId,
            Optional<ReservationStatus> status,
            int page,
            int size
    ) {
        if (page < 0 || size < 1 || size > 100) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST,
                "page must be >= 0 and size must be between 1 and 100"
            );
        }

        StringBuilder sql = new StringBuilder("""
            SELECT reservation_id, customer_id, status, created_at
            FROM reservations
            WHERE 1 = 1
            """);
        MapSqlParameterSource parameters = new MapSqlParameterSource();

        customerId.ifPresent(id -> {
            sql.append(" AND customer_id = :customerId");
            parameters.addValue("customerId", id);
        });
        status.ifPresent(value -> {
            sql.append(" AND status = :status");
            parameters.addValue("status", value.name());
        });

        sql.append(
            " ORDER BY created_at DESC, reservation_id DESC"
            + " LIMIT :limit OFFSET :offset"
        );
        parameters.addValue("limit", size);
        parameters.addValue("offset", (long) page * size);

        List<ReservationView> rows =
            jdbc.query(sql.toString(), parameters, mapper);

        return new ReservationPage(rows, page, size);
    }
}
~~~

Ở đây:

- Không sử dụng mẫu **(:customerId IS NULL OR customer_id = :customerId)** với một tham số null không có kiểu rõ, vì một số driver/engine có thể không suy được kiểu SQL của biểu thức null. Xây query động giúp tách biệt **không có filter** với **filter có giá trị hợp lệ**.
- Tham số SQL được bind bằng **NamedParameterJdbcTemplate**, không ghép giá trị người dùng trực tiếp vào chuỗi SQL, tránh SQL injection.
- Cột **created_at** dùng **TIMESTAMPTZ**; cách đọc **OffsetDateTime** phụ thuộc driver hỗ trợ, ở đây giả định PostgreSQL JDBC driver tương thích.
- Offset tính bằng **(long) page * size** để không overflow sớm như phép nhân int. Nếu sản phẩm giới hạn số trang/số row tối đa, cần thêm giới hạn nghiệp vụ phù hợp.
- **ResponseStatusException** giúp trả status có chủ đích; hình dạng JSON lỗi tùy Spring Boot error handling, nên test ở đây kiểm tra status thay vì giả định error JSON không được định nghĩa trong ví dụ.

### 6.4. Tại sao cần phân trang có thứ tự cố định?

Trong database, nếu query không có **ORDER BY**, thứ tự hàng trả về không được bảo đảm. Test kiểu “bản ghi thứ nhất phải là r1” có thể xanh trên máy này, đỏ trên CI hoặc sau khi index/migration đổi.

Ngay cả khi có **ORDER BY created_at DESC**, nhiều bản ghi có cùng timestamp vẫn có thể đảo vị trí. Thêm khóa duy nhất **reservation_id DESC** tạo một quy tắc nhất quán để kiểm tra paging.

Khi dữ liệu được sửa đồng thời trong lúc người dùng đi qua nhiều trang, **offset pagination** có thể bị trùng/bỏ row vì tập dữ liệu thay đổi. Nếu yêu cầu nghiệp vụ quan trọng, cân nhắc **cursor/keyset pagination** và viết integration test riêng; test này chỉ chứng minh hợp đồng offset pagination đã chọn.

## 7. Integration test với JUnit, Spring TestContext và Testcontainers

Mục tiêu: không chỉ kiểm chứng **Spring MVC bind query/path đúng**, mà còn **truy vấn PostgreSQL thật** và trả đúng dữ liệu đã seed. Ví dụ giả định project có Spring Boot application, controller/service ở mục 6, Spring JDBC, PostgreSQL driver, migration tạo bảng và các dependency JUnit/Testcontainers phù hợp.

**Đây là mẫu một integration test cho ứng dụng đã tồn tại**, không phải một project Java có thể chạy độc lập khi chưa có ứng dụng, build script và migrations.

### 7.1. Cấu hình test và fixture

~~~java
import java.time.OffsetDateTime;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class ReservationQueryHttpIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    // Mặc định JUnit Jupiter tạo test class instance mới cho mỗi method.
    // Từng scenario có ID riêng, không chia sẻ mutable DB fixture.
    private final UUID customerA = UUID.randomUUID();
    private final UUID customerB = UUID.randomUUID();
    private final UUID r1 = UUID.randomUUID();
    private final UUID r2 = UUID.randomUUID();
    private final UUID r3 = UUID.randomUUID();

    private void insert(
            UUID id,
            UUID customerId,
            String status,
            String createdAt
    ) {
        jdbc.update("""
            INSERT INTO reservations(
                reservation_id, customer_id, status, created_at
            ) VALUES (?, ?, ?, ?)
            """,
            id,
            customerId,
            status,
            OffsetDateTime.parse(createdAt)
        );
    }

    @BeforeEach
    void seed() {
        insert(r1, customerA, "CONFIRMED", "2026-01-01T00:00:00Z");
        insert(r2, customerA, "CANCELLED", "2026-01-02T00:00:00Z");
        insert(r3, customerB, "CONFIRMED", "2026-01-03T00:00:00Z");
    }

    @AfterEach
    void clean() {
        // Xóa chỉ các row do scenario này tạo.
        jdbc.update(
            "DELETE FROM reservations WHERE reservation_id IN (?, ?, ?)",
            r1, r2, r3
        );
    }

    @Test
    void validPathUuidFindsOneRealRow() throws Exception {
        mvc.perform(get("/v1/reservations/{reservationId}", r1))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.reservationId")
                .value(r1.toString()))
            .andExpect(jsonPath("$.customerId")
                .value(customerA.toString()))
            .andExpect(jsonPath("$.status").value("CONFIRMED"));
    }

    @Test
    void unknownButValidUuidIsNotFound() throws Exception {
        UUID unknown = UUID.randomUUID();

        mvc.perform(get("/v1/reservations/{reservationId}", unknown))
            .andExpect(status().isNotFound());
    }

    @Test
    void malformedPathUuidIsBadRequest() throws Exception {
        mvc.perform(get("/v1/reservations/{reservationId}", "bad-uuid"))
            .andExpect(status().isBadRequest());
    }

    @Test
    void absentOptionalFiltersUseDefaultPaging() throws Exception {
        mvc.perform(get("/v1/reservations"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.page").value(0))
            .andExpect(jsonPath("$.size").value(20))
            .andExpect(jsonPath("$.items.length()").value(3))
            .andExpect(jsonPath("$.items[0].reservationId")
                .value(r3.toString()));
    }

    @Test
    void statusAndCustomerFilterConstrainRealQuery() throws Exception {
        mvc.perform(get("/v1/reservations")
                .param("customerId", customerA.toString())
                .param("status", "CONFIRMED"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.items.length()").value(1))
            .andExpect(jsonPath("$.items[0].reservationId")
                .value(r1.toString()));
    }

    @Test
    void paginationUsesStableOrdering() throws Exception {
        mvc.perform(get("/v1/reservations")
                .param("page", "1")
                .param("size", "1"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.page").value(1))
            .andExpect(jsonPath("$.size").value(1))
            .andExpect(jsonPath("$.items.length()").value(1))
            .andExpect(jsonPath("$.items[0].reservationId")
                .value(r2.toString()));
    }

    @Test
    void invalidEnumIsRejectedAtHttpBinding() throws Exception {
        mvc.perform(get("/v1/reservations")
                .param("status", "UNKNOWN"))
            .andExpect(status().isBadRequest());
    }

    @Test
    void negativePageIsRejectedBeforeDatabaseQuery() throws Exception {
        mvc.perform(get("/v1/reservations")
                .param("page", "-1"))
            .andExpect(status().isBadRequest());
    }

    @Test
    void sizeZeroIsRejected() throws Exception {
        mvc.perform(get("/v1/reservations")
                .param("size", "0"))
            .andExpect(status().isBadRequest());
    }

    @Test
    void filterWithNoMatchesReturnsEmptyListNot404()
            throws Exception {
        mvc.perform(get("/v1/reservations")
                .param("customerId", UUID.randomUUID().toString()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.items.length()").value(0));
    }
}
~~~

### 7.2. Test chứng minh điều gì?

| Test | Ranh giới Spring MVC được kiểm tra | Bằng chứng nghiệp vụ/DB |
|---|---|---|
| **validPathUuidFindsOneRealRow** | UUID path variable được convert và bind | Lấy đúng reservation đã seed |
| **unknownButValidUuidIsNotFound** | Path hợp lệ → service query | Không có row → trả 404 |
| **malformedPathUuidIsBadRequest** | Conversion String → UUID | Giá trị sai kiểu bị từ chối 400 |
| **absentOptionalFiltersUseDefaultPaging** | Optional.empty + defaultValue | Kết quả gồm ba row; page/size mặc định |
| **statusAndCustomerFilterConstrainRealQuery** | UUID/enum query binding | SQL trả đúng một row khớp cả hai filter |
| **paginationUsesStableOrdering** | page/size binding | LIMIT/OFFSET theo ORDER BY xác định |
| **invalidEnumIsRejectedAtHttpBinding** | String → enum thất bại | Không cần service query để từ chối |
| **negativePageIsRejectedBeforeDatabaseQuery** | int đã bind; validation miền nghiệp vụ | Không chấp nhận OFFSET âm |
| **sizeZeroIsRejected** | int hợp lệ nhưng ngoài miền | Không chạy query với size=0 |
| **filterWithNoMatchesReturnsEmptyListNot404** | Query filter hợp lệ | Không có dữ liệu → 200 và items=[] |

**Giới hạn bằng chứng:** Test trên dùng **MockMvc**, thực thi Spring MVC trong JVM test. Nó không mở socket HTTP/HTTPS, không kiểm tra proxy, TLS hoặc network topology. Tuy nhiên việc xử lý request qua controller, service và **PostgreSQL Testcontainers thật** là integration test của các thành phần đó.

### 7.3. Vì sao không chỉ dùng @WebMvcTest?

Với **@WebMvcTest(ReservationQueryController.class)** và service mock, có thể kiểm tra:

- Routing và binding **@PathVariable/@RequestParam**.
- Conversion sang **UUID, enum, int**.
- HTTP status và error mapping tại web layer.
- Controller truyền giá trị Optional/default đến service.

Nhưng vì service/repository không chạy thật, test slice **không thể xác minh** SQL optional filtering, paging, database constraint hoặc result thật. Mục tiêu của bài integration test ở trên là kiểm tra **tương tác giữa HTTP binding và truy vấn SQL** nên chọn full Spring context + Testcontainers.

Một bộ test tốt có thể dùng cả hai: nhiều web slice tests nhanh cho edge cases, một số full integration tests cho các đường dữ liệu quan trọng. Không nhất thiết dựng PostgreSQL cho từng case conversion vốn được kiểm tra chắc chắn trong slice.

## 8. Thiết kế test chuyên sâu cho tham số tùy chọn và URL bất thường

### 8.1. Bảng quyết định: tham số page và size

Giả sử hợp đồng quy định page bắt đầu từ 0, size nằm trong đoạn 1–100 và sử dụng giá trị mặc định nếu không xuất hiện:

| Request | Kỳ vọng | Lý do |
|---|---|---|
| **/reservations** | 200, page=0, size=20 | Không có hai query key |
| **?page=3&size=10** | 200, page=3, size=10 | Hợp lệ |
| **?page=0&size=1** | 200, một phần tử tối đa | Biên dưới hợp lệ |
| **?page=0&size=100** | 200, tối đa 100 phần tử | Biên trên hợp lệ |
| **?page=0&size=101** | 400 | Vượt giới hạn size |
| **?page=-1** | 400 | page âm |
| **?page=abc** | 400 | Không convert được sang int |
| **?page=2147483648** | 400 nếu vượt miền int | Conversion/range sai |
| **?page=&size=** | 200, mặc định 0 và 20 theo khai báo hiện tại | defaultValue áp dụng cho chuỗi rỗng |
| **?size=0** | 400 | Hợp lệ về cú pháp int nhưng sai miền |
| **?page=999999999&size=100** | 200 hoặc lỗi được kiểm soát theo contract | Cần giới hạn page/offset hoặc database chịu offset lớn |

**Chú ý:** Khi page và size là int, Java có thể overflow với phép nhân **page * size**. Trong service minh họa, offset tính bằng **long**; đây là một yêu cầu kỹ thuật riêng bên cạnh giới hạn nghiệp vụ.

Nếu API quyết định rằng page/size quá lớn là lỗi 400, cần bổ sung kiểm tra có ý nghĩa thay vì dựa vào lỗi SQL từ database. Nếu API cho phép trang rất xa và trả mảng rỗng, cần test đảm bảo không có timeout/exception không kiểm soát.

### 8.2. Path variable không khớp route khác với query thiếu field

Giả sử có:

~~~java
@GetMapping
ReservationPage search(/* query params */) { /* ... */ }

@GetMapping("/{reservationId}")
ReservationView findOne(
        @PathVariable UUID reservationId) { /* ... */ }
~~~

Hai request:

~~~http
GET /v1/reservations
GET /v1/reservations/
~~~

có thể xử lý khác nhau nếu ứng dụng phân biệt dấu slash cuối. Khi **không có ID**, request cũng không “đi vào findOne với UUID null” chỉ nhờ khai báo **required=false**. Route matching diễn ra trước argument binding.

Một trường hợp khác là:

~~~http
GET /v1/reservations/not-a-uuid
~~~

Path **có** segment nên có thể khớp route, nhưng conversion UUID thất bại. Do đó status thường là 400 thay vì 404. Điều này cho phép API phân biệt input sai cú pháp với resource hợp lệ nhưng không có.

### 8.3. Duplicate query key: quyết định ở hợp đồng, không phỏng đoán framework

Với API chỉ cho **một status**, test cần quyết định xem request sau có bị từ chối không:

~~~http
GET /v1/reservations?status=CONFIRMED&status=CANCELLED
~~~

MockMvc có thể gửi lặp key bằng cách truyền nhiều giá trị:

~~~java
mvc.perform(get("/v1/reservations")
        .param("status", "CONFIRMED", "CANCELLED"));
~~~

Đây chỉ là **cú pháp tạo request**, chưa phải assertion. Nếu hợp đồng chọn **400 khi lặp**, phải bổ sung việc kiểm tra số lượng raw values như mục 4.6 rồi assert 400. Nếu hợp đồng chọn **hỗ trợ nhiều giá trị**, đổi tham số controller thành collection với chính sách rõ về thứ tự, trùng lặp và bộ lọc SQL.

Với scalars như **Optional<ReservationStatus>**, không được mặc định rằng Spring MVC tự báo lỗi khi có hai giá trị cùng key; cơ chế converter và binder có thể không coi đó là duplicate lỗi.

### 8.4. Case sensitivity và khoảng trắng

Spring conversion từ String sang enum thường dựa vào tên enum và không tự bảo đảm chấp nhận mọi kiểu chữ:

~~~http
GET /v1/reservations?status=CONFIRMED
GET /v1/reservations?status=confirmed
GET /v1/reservations?status=%20CONFIRMED%20
~~~

Trong hợp đồng strict, chỉ **CONFIRMED** đúng chính tả mới được chấp nhận. Nếu muốn case-insensitive hoặc tự trim whitespace, phải định nghĩa converter/normalization hoặc logic parse tường minh rồi test cả ba dạng. Không dựa vào việc một converter của một phiên bản tình cờ trim hay cho phép case khác.

Tương tự, nếu một path ID là UUID, dạng chữ hoa/thường của các ký tự hex thường được parser hỗ trợ, nhưng nên xác minh khi contract quy định chuẩn biểu diễn, không dùng string formatting để suy diễn tính đúng đắn của resource.

## 9. Binding, validation và exception handling tại ranh giới web

### 9.1. Luồng lỗi đi qua lớp nào?

~~~mermaid
flowchart TD
    A[HTTP request] --> B{Route có khớp?}
    B -->|Không| E404[404 theo routing policy]
    B -->|Có| C{Bind và convert được?}
    C -->|Không| E400[400 input/conversion]
    C -->|Có| D{Giá trị thỏa contract?}
    D -->|Không| E422[400 hoặc 422 theo hợp đồng]
    D -->|Có| S[Service và database]
    S --> F{Có dữ liệu?}
    F -->|Không| N[200 [] cho list / 404 cho detail]
    F -->|Có| OK[200 và JSON]
~~~

Mã **422** trong sơ đồ chỉ là một **lựa chọn thiết kế có thể dùng cho lỗi ngữ nghĩa**, không phải mã mặc định của controller ví dụ. Ví dụ trong bài sử dụng **400** cho range validation.

Spring MVC thường gặp các loại lỗi như:

- **MissingServletRequestParameterException** khi tham số bắt buộc không có.
- **MethodArgumentTypeMismatchException** hoặc lỗi conversion phù hợp khi String không đổi được sang UUID/enum/int.
- **MissingPathVariableException** nếu một path variable được yêu cầu nhưng không cung cấp đúng trong cấu hình mapping.
- Lỗi validation của method parameter, request body hoặc binding theo annotation/framework version.
- **ResponseStatusException** khi controller/service chủ động chọn mã HTTP.

Không cần viết một test cho chính tên exception trong mọi trường hợp. Với public API, ưu tiên khẳng định **status**, **error code**, **message an toàn** và **không có side effect** theo hợp đồng. Khi phải chẩn đoán sâu, có thể kiểm tra resolved exception trong MockMvc, nhưng đừng để test gắn quá chặt vào implementation nội bộ nếu contract không yêu cầu.

### 9.2. Exception handler và format lỗi nhất quán

Trong hệ thống thật, có thể dùng **@RestControllerAdvice** để quy chuẩn error body:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.server.ResponseStatusException;

record ApiError(String code, String message) {}

@RestControllerAdvice
class ApiErrorAdvice {
    @ExceptionHandler(ResponseStatusException.class)
    ResponseEntity<ApiError> statusError(
            ResponseStatusException exception) {
        int status = exception.getStatusCode().value();
        String code = status == 404 ? "NOT_FOUND" : "INVALID_REQUEST";
        return ResponseEntity.status(exception.getStatusCode())
                .body(new ApiError(code, "Request could not be completed"));
    }
}
~~~

Đây là **một ví dụ rất nhỏ**, chỉ xử lý **ResponseStatusException** và không bao phủ tất cả lỗi conversion, validation hoặc authorization. Trong production, cần thiết kế các handler còn lại cho cùng error contract, cân nhắc Spring **ProblemDetail** khi phù hợp, logging, correlation ID và tránh lộ stack trace/chi tiết database trong HTTP response.

Nếu import advice này vào ứng dụng minh họa, test mới có thể assert **code=NOT_FOUND** khi service ném ResponseStatusException 404. Nhưng không được assert một error code chưa được định nghĩa cho các lỗi conversion.

### 9.3. Security có thể làm thay đổi kết quả test

Một API có Spring Security có thể từ chối request ở filter chain **trước khi** Spring MVC bind **@RequestParam** hoặc **@PathVariable**. Nếu bài test **?page=abc** nhận **401/403**, đừng kết luận việc convert int hoạt động sai.

Hãy chuẩn bị authentication/authorization và CSRF theo **chính sách thực của API**; chỉ sau đó mới test binding. Với các endpoint đọc GET, thường không cần CSRF token, nhưng authentication/authorization vẫn có thể là bắt buộc.

Một web slice test (**@WebMvcTest**) có thể mock user và chạy security configuration được nạp. Full integration test qua server thật cần gửi credential/test token hợp lệ theo mức bằng chứng mong muốn. Không tắt toàn bộ security để ép status 200 mà không ghi rõ scope bị loại trừ.

## 10. Khi nào cần kiểm thử HTTP thật thay vì chỉ MockMvc?

**MockMvc** gọi web stack trong test process, rất hữu ích để xác minh controller/service/repository khi cấu hình đủ. Nhưng nó không mở một cổng mạng thật và không thể kiểm chứng toàn bộ hành vi của servlet container, gateway hoặc proxy.

Các tình huống nên cân nhắc test **@SpringBootTest(webEnvironment = RANDOM_PORT)** hoặc application container + HTTP client thật:

- Chuyển tiếp query parameters qua API gateway/reverse proxy có rewrite URL.
- Percent-encoding của path chứa ký tự đặc biệt, encoded slash hoặc proxy normalization.
- Header **Forwarded / X-Forwarded-*** ảnh hưởng đường dẫn hoặc absolute URL.
- TLS, redirect, hostname, port và nhiều middleware ngoài JVM.
- Tương tác thực giữa hai service bằng HTTP và service discovery/DNS.
- Giới hạn kích thước request, timeout mạng, connection pooling hoặc retry tại client.

### 10.1. Skeleton bài kiểm thử với server thật

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.ResponseEntity;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class ReservationRealHttpIT {
    @Autowired TestRestTemplate http;

    @Test
    void malformedPathIsRejectedThroughHttpSocket() {
        ResponseEntity<String> response =
            http.getForEntity(
                "/v1/reservations/not-a-uuid",
                String.class
            );
        assertEquals(400, response.getStatusCode().value());
    }
}
~~~

Đây là **skeleton để minh họa đường HTTP thực**; khi project có security phải truyền credential tương ứng, còn khi cần PostgreSQL thật phải cấu hình database container và fixture. Kiểm tra HTTP socket của **một Spring Boot application** không đồng nghĩa đã kiểm tra một gateway hoặc service khác nếu gateway/service đó không nằm trong topology test.

### 10.2. Vì sao status giống nhau chưa đủ chứng minh mạng?

Hai test có thể cùng trả **400** khi đường dẫn chứa invalid UUID:

- MockMvc test: chứng minh HandlerMapping và Spring conversion/exception handling trong ứng dụng.
- Real HTTP test: thêm bằng chứng server thật nhận request và chuyển nó vào Spring MVC.

Để chứng minh gateway routing hoặc URI encoding xuyên proxy, phải đặt proxy thực vào đường đi của test; gọi trực tiếp cổng ngẫu nhiên của ứng dụng chưa đủ.

## 11. Fixture, transaction và tính cô lập của test query

Các endpoint GET chủ yếu là read-only theo hợp đồng, nhưng fixture vẫn phải bảo đảm trạng thái ban đầu xác định. Với PostgreSQL thật:

1. Tạo **reservationId/customerId** riêng theo test.
2. Seed các row với status, timestamp **có chủ đích**.
3. Gọi GET qua đường tích hợp đang kiểm tra.
4. Assert response JSON và đối chiếu dữ liệu filter/pagination.
5. Cleanup đúng các row do test tạo, kể cả khi assertion thất bại.

Trong ví dụ mục 7, mỗi test seed ba row rồi xóa theo ID của chính mình. **@AfterEach** chạy để dọn fixture thông thường, nhưng không phải sự bảo đảm tuyệt đối nếu process bị dừng đột ngột; môi trường test riêng/reset container vẫn cần có chính sách lifecycle rõ ràng.

### 11.1. Test DB riêng nhưng vẫn cần quản lý state

**Testcontainers** tạo PostgreSQL thật trong một container phục vụ phạm vi test. Nếu container dùng chung cho nhiều method hoặc nhiều test classes, dữ liệu **không tự biến mất sau từng method**. Có thể dùng:

- Dữ liệu có ID riêng và cleanup tường minh.
- Schema/database riêng theo run hoặc test group nếu cần cô lập mạnh hơn.
- Transaction rollback khi phù hợp với phạm vi thực; không sử dụng rollback để né kiểm chứng commit nếu đó là mục tiêu.
- Container lifecycle phù hợp với Spring TestContext cache; tránh datasource context cache tiếp tục trỏ vào container của class trước đã dừng.

**@DirtiesContext** chỉ làm Spring evict ApplicationContext; nó **không** xóa PostgreSQL row hoặc Kafka message. Nếu test fail vì DB còn dữ liệu, dọn **DB**, đừng đổi context không có lý do.

### 11.2. Cô lập dữ liệu không đồng nghĩa với test concurrency

Đối với những test **độc lập**, mỗi test có customerId/reservationId riêng. Đối với scenario muốn kiểm tra **hai client truy vấn đồng thời**, có thể dùng cùng fixture có chủ đích, nhưng phải chứng minh điều kiện tranh chấp thực sự xảy ra và không để test khác can thiệp.

Với API search, pagination qua dữ liệu **đang được cập nhật** có thể phản ánh semantics của isolation level; nếu đây là điều quan trọng với nghiệp vụ, viết test riêng với hai transaction/connection và assertion rõ. Không lấy một GET tuần tự với ba row tĩnh làm bằng chứng cho isolation của hệ thống dưới ghi đồng thời.

### 11.3. Khi query có liên quan tới Kafka hoặc API bên ngoài

Một endpoint GET có thể đọc projection materialized bởi Kafka consumer. Trong trường hợp đó, test cần:

- Seed trạng thái ban đầu của nguồn và projection đích đúng nghiệp vụ.
- Publish sự kiện lên broker thật và chờ consumer xử lý đến trạng thái có thể quan sát.
- Sau đó gọi GET với optional filter/path để kiểm tra projection đã cập nhật.
- Kiểm tra rằng event đã được xử lý, thay vì chỉ thấy kết quả rỗng tức thời và vội kết luận 404.

Nếu test chỉ cần xác minh binding/query parameters, có thể seed trực tiếp projection DB mà **không** bật Kafka. Nhớ mô tả đây là **component integration** của HTTP + database, không phải Kafka end-to-end test.

## 12. Checklist lỗi thường gặp khi implement query/path

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| **404 với /reservations/** nhưng /reservations chạy | Trailing slash matching khác cấu hình | Dùng route được công bố hoặc cấu hình/test rõ cả hai |
| **400 khi path ID dạng chữ thường/hoa không mong đợi** | Converter/format khác hợp đồng | Kiểm tra UUID parsing và encoding |
| **404 thay vì 400 cho missing segment** | Handler không được route nên không tới conversion | Tách test route matching với test type conversion |
| **400 khi query required vắng mặt** | @RequestParam mặc định required | Dùng Optional hoặc required=false khi thực sự tùy chọn |
| **status=UNKNOWN làm test fail** | Enum converter từ chối giá trị | Assert 400, không giả định logic service chạy |
| **?status= bị coi như không có filter** | Optional/converter không giữ sự khác biệt empty/absent | Quy định contract, kiểm tra raw value nếu cần |
| **?size= không trả lỗi** | defaultValue nhận chuỗi rỗng | Bind/check raw khi contract yêu cầu reject |
| **page=-1 gây lỗi SQL/500** | Thiếu validation miền trước truy vấn | Chặn page/size, trả 400 có kiểm soát |
| **Query trả đúng count nhưng sai thứ tự** | Thiếu ORDER BY hoặc tie-breaker | Quy định sort ổn định và test paging |
| **Gửi status hai lần nhưng không báo lỗi** | Scalar binding không bảo đảm detect duplicate | Kiểm tra raw query values hoặc dùng List có chủ đích |
| **Request trả 403 trước validation** | Security/CSRF chặn trước controller | Chuẩn bị authentication và policy đúng |
| **MockMvc xanh nhưng qua proxy lỗi URL** | Môi trường network/encoding khác | Bổ sung HTTP test có proxy thực |
| **Test đọc DB cũ hoặc trùng key** | Fixture không cô lập/cleanup thiếu | UUID riêng và cleanup chính xác |
| **Test khác class connection refused** | Context cache trỏ tới container đã dừng | Đồng bộ lifecycle context/container hoặc làm mới context đúng trường hợp |

## 13. Bài tập thực hành

### Bài tập A — API tra cứu sản phẩm

Thiết kế một API:

~~~http
GET /v1/products/{productId}
GET /v1/products?category=BOOK&minPrice=100&page=0&size=20
~~~

Yêu cầu:

1. **productId** là UUID bắt buộc.
2. **category** là enum tùy chọn; nếu không có thì không lọc.
3. **minPrice** tùy chọn và phải không âm khi có.
4. **page** mặc định 0, **size** mặc định 20 và giới hạn 1–100.
5. GET detail với UUID không hợp lệ trả 400; UUID hợp lệ không có dữ liệu trả 404.
6. GET list không có kết quả trả **200** với danh sách rỗng.

Hãy viết signature controller với **@PathVariable**, **@RequestParam**, **Optional<T>** và cách kiểm tra miền giá trị. Thiết kế ít nhất **tám** case MockMvc bao phủ: valid, absent, blank, invalid enum, malformed UUID, out-of-range price, default size và empty result.

### Bài tập B — Phân biệt query parameter vắng mặt và rỗng

Sản phẩm quy định:

- **Không gửi status** nghĩa là trả tất cả.
- **?status=** phải trả **400 EMPTY_STATUS**.
- **?status=CONFIRMED** phải lọc đúng.
- **status xuất hiện hai lần** phải trả **400 DUPLICATE_STATUS**.

Hãy giải thích vì sao chỉ nhận **Optional<ReservationStatus>** chưa đủ để chứng minh contract này. Đề xuất phương thức lấy raw query parameter values để nhận diện số lần xuất hiện và chuỗi rỗng, trước khi parse enum và gọi service.

**Điểm kiểm tra:** Tách trường hợp absent (không có key) khỏi present-but-empty (key có chuỗi rỗng), và không để lỗi enum parser che lỗi duplicate được ưu tiên bởi contract.

### Bài tập C — Tìm lỗi trong test integration

Một test dùng dữ liệu có sẵn từ staging:

~~~java
mvc.perform(get("/v1/reservations")
        .param("status", "CONFIRMED"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.items[0].status")
        .value("CONFIRMED"));
~~~

Hãy chỉ ra ít nhất bốn vấn đề: không kiểm soát fixture, không biết bao nhiêu row được lọc, dựa vào vị trí đầu tiên khi không biết sort, không kiểm tra phân biệt status khác, và không bảo đảm trạng thái từ run trước. Viết lại một bài test có **PostgreSQL Testcontainers**, seed ba row có UUID riêng, kiểm tra kết quả filter và cleanup.

### Bài tập D — Khi nào cần HTTP thật?

API dùng business key chứa dấu **/** và chạy qua gateway. MockMvc test với đường dẫn encode có vẻ thành công, nhưng môi trường staging báo 404. Hãy xây kế hoạch kiểm tra ba lớp:

1. **Spring MVC route/binding** với MockMvc.
2. **HTTP server/servlet container** trên RANDOM_PORT.
3. **Gateway/reverse proxy thật** và quy tắc URL normalization, percent-encoding, bảo mật.

Giải thích tại sao không nên vội bật encoded slash trong production mà chưa đánh giá các rủi ro bảo mật và khả năng tương thích proxy.

## 14. Checklist trước khi đưa test vào CI

- [ ] Đã phân biệt đúng **path variable** (định danh route) và **query parameter** (lọc/điều chỉnh request).
- [ ] Với path ID bắt buộc, test riêng **UUID hợp lệ có row**, **UUID hợp lệ không có row**, **UUID sai cú pháp** và **segment vắng mặt**.
- [ ] Không kỳ vọng **@PathVariable(required=false)** làm một route có /{id} tự khớp đường dẫn không có id.
- [ ] Với tham số tùy chọn, lựa chọn rõ **Optional<T>**, **required=false** hoặc **defaultValue**.
- [ ] Có contract cho query key **absent**, **empty**, **blank**, **invalid**, **repeated** và trường hợp nhiều giá trị.
- [ ] Không nhầm chữ **"null"** trong query với JSON null.
- [ ] Enum/UUID/date/number được convert theo quy tắc đã công bố; sai kiểu trả lỗi có kiểm soát.
- [ ] Page/size có default, giới hạn miền và kiểm tra overflow/offset khi phù hợp.
- [ ] Sort ổn định trước khi assert pagination; không dựa vào thứ tự ngẫu nhiên của database.
- [ ] SQL sử dụng parameter binding; không nối giá trị query trực tiếp vào SQL.
- [ ] Controller/service trả **200 []** hay **404** theo đúng sự khác biệt list/detail của contract.
- [ ] Với security, test đã đi qua authentication/authorization cần thiết trước khi kết luận validation.
- [ ] Web slice tests kiểm tra routing/binding; full integration tests dùng PostgreSQL thật cho filter/query/transaction quan trọng.
- [ ] Testcontainers datasource và Spring TestContext có vòng đời tương thích; không hardcode cổng.
- [ ] Fixture có business key riêng, seed có chủ đích, cleanup phù hợp FK và trạng thái async.
- [ ] Không tuyên bố kiểm tra gateway/network từ một bài chỉ dùng MockMvc.
- [ ] Có test HTTP thật khi encoding, reverse proxy, TLS hoặc tương tác liên hệ thống thuộc mục tiêu.
- [ ] CI chạy đúng suite JUnit/Gradle, thu báo cáo/log và thất bại khi assertion không đạt.

**Ghi nhớ:** **@PathVariable** xác định tài nguyên qua cấu trúc URL; **@RequestParam** diễn đạt lựa chọn trong query; còn **Optional**, **required** và **defaultValue** quyết định hành vi khi đầu vào không được cung cấp. Integration test tốt không dừng ở việc controller nhận đúng tham số: nó chứng minh **HTTP contract, conversion, validation và truy vấn dữ liệu thật** phối hợp đúng, đồng thời nhận thức rõ giới hạn của MockMvc, transaction, fixture và môi trường CI.
