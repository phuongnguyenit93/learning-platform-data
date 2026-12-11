# Quy tắc đặt giá trị mặc định và kiểm tra tham số trước khi gửi

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, HTTP client tin cậy phải tạo đúng URI, method, header và body trước khi quan tâm đến timeout, retry hay connection pool. Một tham số sai có thể khiến downstream trả `400`, lọc nhầm dữ liệu, phân trang quá lớn hoặc thực hiện thao tác không mong muốn. Một giá trị mặc định áp dụng tùy tiện cũng có thể âm thầm thay đổi ý nghĩa yêu cầu.

Bài thuộc chương **URI và tham số**, tập trung vào hai việc xảy ra **trước khi gửi HTTP request**: xác định giá trị mặc định theo hợp đồng API và kiểm tra/chuẩn hóa tất cả tham số được phép đưa vào request. Các ví dụ áp dụng cho Java, JDK `HttpClient`, Spring `RestClient` và `WebClient`.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt tham số bắt buộc, tùy chọn, có mặc định và tham số có giá trị rỗng hợp lệ.
2. Xây dựng quy tắc ưu tiên giá trị rõ ràng, nhất quán với hợp đồng của dịch vụ từ xa.
3. Kiểm tra kiểu, miền giá trị, độ dài, tổ hợp tham số và quan hệ giữa các trường **trước khi tạo URI**.
4. Phân biệt **kiểm tra dữ liệu đầu vào** với **mã hóa URI**; tránh mã hóa thủ công sai hoặc mã hóa hai lần.
5. Dùng chung một đối tượng tham số đã được kiểm tra để gửi qua nhiều HTTP client mà không lặp quy tắc.
6. Thiết kế kiểm thử chứng minh request sai không được gửi và request hợp lệ tạo đúng path/query/header.

## 2. Vì sao cần kiểm tra ở phía client?

Giả sử ứng dụng tích hợp gọi một API tra cứu đơn hàng:

~~~http
GET /v1/tenants/acme_01/orders?page=1&size=20&sort=createdAt%3Adesc HTTP/1.1
Host: api.partner.example
Accept: application/json
~~~

API có thể chấp nhận `page`, `size`, `sort`, `status`, `keyword` và khoảng ngày `from`/`to`. Nếu không quy định rõ:

- Không truyền `page` có nghĩa gì: dùng trang đầu hay lỗi?
- `size=0` là một giá trị hợp lệ hay phải báo lỗi?
- `status=` có giống không truyền `status` không?
- `keyword=a&b` là một giá trị chứa ký tự `&`, hay bị tách thành tham số `b`?
- `from` có mặt nhưng `to` không có thì lọc đến ngày nào?
- `sort=drop_table` có được phép đi đến downstream không?
- `tenantId` chứa dấu `/` có còn là một path segment an toàn không?

Nếu những câu hỏi này chưa được trả lời, code gọi HTTP đúng cú pháp vẫn có thể sai nghiệp vụ.

**Quy tắc nền tảng:** client nên xác nhận tham số tuân thủ hợp đồng mà nó biết. Server vẫn **phải tự kiểm tra** mọi dữ liệu nhận được; kiểm tra tại client giúp phát hiện lỗi sớm, tạo lỗi dễ hiểu và hạn chế request vô ích, nhưng không thay thế bảo vệ ở server.

## 3. Phân loại tham số trước khi đặt mặc định

| Loại tham số | Ví dụ | Khi thiếu | Khi có giá trị không hợp lệ |
| --- | --- | --- | --- |
| **Bắt buộc** | `tenantId` trong path | Báo lỗi trước khi gửi | Báo lỗi; không tự tạo ID thay thế |
| **Tùy chọn, không có mặc định** | `status`, `keyword` | Không đưa tham số vào URI | Báo lỗi hoặc chuẩn hóa có chủ đích theo hợp đồng |
| **Tùy chọn, có mặc định** | `page=1`, `size=20` | Dùng giá trị mặc định đã công bố | Báo lỗi; không âm thầm thay giá trị sai bằng mặc định |
| **Có miền giá trị giới hạn** | `sort` ∈ tập cho phép | Dùng mặc định nếu hợp đồng cho phép | Từ chối giá trị ngoài tập |
| **Phụ thuộc lẫn nhau** | `from` và `to` | Cả hai cùng vắng mặt là hợp lệ | Nếu chỉ có một, hoặc `from > to`, báo lỗi |
| **Do hệ thống quản lý** | API base URL, bearer token, tenant xác thực | Lấy từ cấu hình/credential provider đáng tin cậy | Không nhận giá trị tùy ý từ query của người dùng |

Một quy tắc mặc định chỉ đúng khi **hợp đồng API cho phép**. Ví dụ, backend có thể định nghĩa thiếu `size` là 50, còn client lại gán 20. Khi đó cùng một yêu cầu sẽ có hai cách hiểu tùy bên tạo request. Nên chọn một hợp đồng thống nhất và, nếu cần, đặt mặc định tường minh để dễ quan sát.

### 3.1. Thiếu, null, chuỗi rỗng và số 0 khác nhau

Cần phân biệt tối thiểu bốn trạng thái:

| Input | Ý nghĩa có thể có | Hướng xử lý với API đơn hàng trong bài |
| --- | --- | --- |
| Không cung cấp `size` / `size == null` | Chưa chỉ định kích thước trang | Áp dụng `size = 20` |
| `size = 0` | Người gọi chỉ định giá trị 0 | **Báo lỗi** vì miền hợp lệ là 1–100 |
| Không cung cấp `keyword` / `keyword == null` | Không lọc bằng từ khóa | **Bỏ hẳn** query parameter `keyword` |
| `keyword = ""` hoặc chỉ chứa khoảng trắng | Người gọi đã đưa một giá trị nhưng không có nội dung | **Báo lỗi** trong hợp đồng ví dụ |
| `status = "PAID"` | Chỉ lấy đơn đã thanh toán | Gửi `status=PAID` |
| `status = ""` | Có tham số `status` nhưng giá trị trống | **Báo lỗi**, không tự hiểu thành “tất cả trạng thái” |

Tại API Java, các giá trị được mô hình hóa bằng `null` hay kiểu `Optional` tùy thiết kế. Nhưng **trên wire** cần phân biệt `?keyword`, `?keyword=` và hoàn toàn không có `keyword`: server/proxy/framework có thể diễn giải khác nhau. Đừng gộp chúng nếu hợp đồng không nói chúng tương đương.

Trong JSON body, **field vắng mặt**, `"field": null` và `"field": ""` cũng có thể khác nhau; đặc biệt với API cập nhật từng phần (PATCH). Bài này tập trung URI/query nhưng quy tắc phân biệt vẫn áp dụng cho body.

### 3.2. Giá trị boolean: false không phải “không cung cấp”

Ví dụ API hỗ trợ `includeArchived` tùy chọn với mặc định `false`. Nếu Java dùng `Boolean`, có thể phân biệt `null` (chưa chỉ định), `false` và `true`. Nếu dùng primitive `boolean`, giá trị mặc định `false` làm mất thông tin liệu người gọi thực sự đã nhập `false`.

Tương tự, biểu thức `if (page == 0) page = 1` là nguy hiểm nếu `0` cần bị từ chối. Giá trị mặc định chỉ nên áp dụng cho trạng thái “không cung cấp”, không áp dụng cho bất kỳ dữ liệu sai nào.

## 4. Quy tắc chọn giá trị mặc định

Với mỗi tham số, ghi rõ năm điểm trong hợp đồng: **nguồn giá trị, khi nào vắng mặt, giá trị mặc định, miền hợp lệ, và cách biểu diễn trên HTTP**.

Cho API `GET /v1/tenants/{tenantId}/orders`, ví dụ dùng hợp đồng sau (đây là hợp đồng minh họa, không phải quy chuẩn chung cho mọi API):

| Tham số | Vị trí | Bắt buộc? | Mặc định nếu vắng mặt | Miền hợp lệ |
| --- | --- | --- | --- | --- |
| `tenantId` | Path segment | Có | Không có | 1–40 ký tự ASCII: chữ, số, `_`, `-` |
| `page` | Query | Không | `1` | Số nguyên từ 1 trở lên |
| `size` | Query | Không | `20` | Số nguyên 1–100 |
| `sort` | Query | Không | `createdAt:desc` | `createdAt:desc`, `createdAt:asc`, `amount:desc` |
| `status` | Query | Không | Bỏ tham số | `NEW`, `PAID`, `CANCELLED` |
| `keyword` | Query | Không | Bỏ tham số | 1–80 ký tự sau khi loại khoảng trắng hai đầu; không chứa control character |
| `from`, `to` | Query | Cặp tùy chọn | Cùng bỏ nếu không lọc thời gian | ISO date, có đủ cả hai, `from ≤ to`, tối đa 31 ngày lịch tính cả hai đầu |

Cần quy định tiếp:

- **Định dạng cố định:** ngày ở dạng ISO-8601 `yyyy-MM-dd`. Nếu nhận ngày giờ, cần thống nhất timezone/offset; không để timezone mặc định của máy chạy âm thầm thay đổi khoảng lọc.
- **Định danh và enum:** `tenantId` là ID nên không tự `trim()` rồi coi là cùng ID; `status` trong ví dụ được cho phép `trim()` và chuyển sang chữ hoa theo `Locale.ROOT` trước khi kiểm tra.
- **Phân trang:** nếu API đối tác dùng chỉ số từ 0 thay vì 1, không tái dùng `page = 1` ở trên. Tham số có giống tên cũng chưa chắc giống ngữ nghĩa.
- **Giới hạn:** phải áp dụng tối đa `size = 100` ngay cả khi client dùng default 20. Không cho `size = 1_000_000` đi xuống server rồi chờ server từ chối.
- **Nguồn cấu hình:** một mặc định có thể do ứng dụng quy định, lấy từ cấu hình service hoặc dựa trên người gọi; thứ tự ưu tiên phải ổn định. Ví dụ: *giá trị explicit hợp lệ → mặc định ứng dụng*; không để header/config vô tình ghi đè lựa chọn có ý thức của người gọi.

### 4.1. Gửi mặc định ra wire hay bỏ cho server tự mặc định?

Có hai chiến lược hợp lệ, tùy hợp đồng:

1. **Áp dụng tại client và gửi tường minh**, ví dụ `page=1&size=20`. Ưu điểm: request có thể đọc/ghi log và tái hiện dễ hơn, ít phụ thuộc vào default ngầm của server. Nhược điểm: client phải theo dõi khi hợp đồng thay đổi.
2. **Không gửi tham số vắng mặt, để server áp dụng mặc định**. Ưu điểm: theo sát quy định server, giảm ràng buộc duplicate default. Nhược điểm: kết quả có thể thay đổi khi server đổi default mà request wire vẫn giống hệt.

Bài này dùng cách 1 cho `page`, `size` và `sort`; dùng cách 2 (bỏ hẳn) cho các bộ lọc không được chỉ định. **Không áp dụng đồng thời hai chiến lược một cách tùy hứng** với cùng tham số.

## 5. Quy trình xử lý trước khi gửi

Tách các bước giúp dễ kiểm thử và tránh mang lỗi qua nhiều lớp:

~~~mermaid
flowchart TD
    A["Input từ nghiệp vụ / API / cấu hình"] --> B["Phân biệt vắng mặt và giá trị được chỉ định"]
    B --> C["Áp dụng mặc định cho trường được phép"]
    C --> D["Chuẩn hóa có chủ đích: enum, keyword, date"]
    D --> E["Kiểm tra từng trường: kiểu, miền, độ dài, allowlist"]
    E --> F["Kiểm tra liên trường: from/to, quyền, phụ thuộc"]
    F --> G{"Hợp lệ?"}
    G -- "Không" --> H["Trả lỗi dữ liệu cho caller; không gửi HTTP"]
    G -- "Có" --> I["Tạo đối tượng tham số bất biến đã hợp lệ"]
    I --> J["Dùng URI builder để encode path/query"]
    J --> K["Thêm method, header, auth và timeout"]
    K --> L["Gửi qua JDK HttpClient / RestClient / WebClient"]
~~~

### 5.1. Kiểm tra theo cấp độ

**Kiểu dữ liệu:** Nếu input ban đầu là chuỗi JSON/HTTP, parse sang kiểu số nguyên, ngày hoặc enum **trước khi** tạo request. `size="20abc"` phải tạo lỗi parse/validation. Không để `NumberFormatException` không được phân loại lan đến retry pipeline.

**Miền giá trị:** `page >= 1`, `1 <= size <= 100`, tập `sort`/`status` cho phép. Mặc định không phải cơ chế “chữa” dữ liệu sai: `size=0` không nên bị biến thành 20.

**Độ dài và nội dung:** `keyword` bị giới hạn độ dài và control character để tránh payload bất thường, log injection hoặc tạo URL quá dài. Cần xác định độ dài tính theo đơn vị nào (Java `String.length()` đếm UTF-16 code units; Unicode code points có thể khác). Ví dụ bên dưới dùng `codePointCount`.

**Quan hệ giữa trường:** `from` và `to` phải cùng xuất hiện hoặc cùng vắng, đúng thứ tự, không vượt cửa sổ cho phép. Kiểm tra từng field độc lập không phát hiện hết lỗi này.

**Ràng buộc theo quyền/nghiệp vụ:** Dữ liệu có thể hợp cú pháp nhưng người dùng không có quyền xem tenant đó. Kiểm tra phân quyền phải dựa trên thông tin xác thực của request và vẫn được server xác nhận; một regex hợp lệ cho tenant ID không chứng minh quyền truy cập tenant.

## 6. Ví dụ Java: chuẩn hóa và kiểm tra thành kiểu bất biến

Ví dụ sử dụng Java 17+ và record. `RawOrderFilter` chứa input từ caller; `OrderFilter` chỉ đại diện dữ liệu đã qua bộ kiểm tra dưới đây. Sử dụng phương thức factory để tạo `OrderFilter`; trong một codebase lớn nên hạn chế hoặc kiểm soát mọi đường tạo trực tiếp kiểu dữ liệu đã hợp lệ.

~~~java
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;
import java.util.regex.Pattern;

public final class OrderFilters {
    private OrderFilters() {}

    private static final Pattern TENANT_ID =
            Pattern.compile("[A-Za-z0-9_-]{1,40}");

    private static final Set<String> SORTS = Set.of(
            "createdAt:desc", "createdAt:asc", "amount:desc");

    private static final Set<String> STATUSES =
            Set.of("NEW", "PAID", "CANCELLED");

    public record RawOrderFilter(
            String tenantId,
            Integer page,
            Integer size,
            String sort,
            String status,
            String keyword,
            LocalDate from,
            LocalDate to
    ) {}

    public record OrderFilter(
            String tenantId,
            int page,
            int size,
            String sort,
            String status,
            String keyword,
            LocalDate from,
            LocalDate to
    ) {}

    public static OrderFilter normalizeAndValidate(RawOrderFilter raw) {
        Objects.requireNonNull(raw, "raw filter");

        // ID là định danh, không tự sửa khoảng trắng hay ký tự lạ.
        if (raw.tenantId() == null
                || !TENANT_ID.matcher(raw.tenantId()).matches()) {
            throw new IllegalArgumentException(
                    "tenantId: chỉ nhận 1-40 ký tự chữ/số/_/-");
        }

        // Null = chưa cung cấp, 0/số âm = giá trị sai.
        int page = raw.page() == null ? 1 : raw.page();
        int size = raw.size() == null ? 20 : raw.size();
        if (page < 1) {
            throw new IllegalArgumentException("page phải >= 1");
        }
        if (size < 1 || size > 100) {
            throw new IllegalArgumentException("size phải từ 1 đến 100");
        }

        String sort = raw.sort() == null
                ? "createdAt:desc" : raw.sort();
        if (!SORTS.contains(sort)) {
            throw new IllegalArgumentException("sort không được hỗ trợ");
        }

        String status = raw.status() == null
                ? null
                : raw.status().strip().toUpperCase(Locale.ROOT);
        if (status != null && !STATUSES.contains(status)) {
            throw new IllegalArgumentException("status không hợp lệ");
        }

        String keyword = raw.keyword() == null
                ? null : raw.keyword().strip();
        if (keyword != null) {
            int count = keyword.codePointCount(0, keyword.length());
            if (keyword.isEmpty() || count > 80
                    || keyword.codePoints()
                              .anyMatch(Character::isISOControl)) {
                throw new IllegalArgumentException(
                        "keyword rỗng, quá dài hoặc có control character");
            }
        }

        LocalDate from = raw.from();
        LocalDate to = raw.to();
        if ((from == null) != (to == null)) {
            throw new IllegalArgumentException(
                    "from và to phải đi cùng nhau");
        }
        if (from != null) {
            if (from.isAfter(to)
                    || ChronoUnit.DAYS.between(from, to) >= 31) {
                throw new IllegalArgumentException(
                        "Khoảng ngày phải tăng dần và tối đa 31 ngày");
            }
        }

        return new OrderFilter(
                raw.tenantId(), page, size, sort,
                status, keyword, from, to);
    }
}
~~~

**Điều đáng chú ý trong ví dụ:**

- Chỉ `null` kích hoạt mặc định cho `page`, `size`, `sort`. Giá trị `0` hoặc chuỗi rỗng vẫn được nhận diện là lỗi.
- `tenantId` chỉ được chấp nhận theo pattern được phép; không có thao tác xóa `/`, `..` hoặc cắt bớt tên rồi tiếp tục như request hợp lệ.
- Với `status`, lựa chọn *cho phép viết thường và khoảng trắng ngoài* là quy định cụ thể của client; một API phân biệt chữ hoa chữ thường có thể đòi hỏi cách khác.
- Với `keyword`, chuẩn hóa bằng `strip()` có chủ đích. Nếu từ khóa phải khớp chính xác cả khoảng trắng, bỏ bước này và điều chỉnh hợp đồng.
- `ChronoUnit.DAYS.between(from, to) >= 31` giới hạn khoảng **tối đa 31 ngày khi tính cả hai đầu**: ngày đầu và ngày thứ 31 cách nhau 30 ngày. Quy tắc khác (ví dụ giới hạn 30 × 24 giờ) cần thuật toán khác.
- `IllegalArgumentException` phù hợp minh họa bộ kiểm tra cục bộ. Trong ứng dụng thực, nên có loại exception/validation result ổn định với mã lỗi riêng để API layer trả `400` và gửi thông điệp đúng cho caller.

Các record trong ví dụ có constructor công khai; nếu muốn bảo đảm **mọi** `OrderFilter` đều hợp lệ, hãy đặt record/constructor trong phạm vi kiểm soát hoặc kiểm tra bất biến ngay trong constructor. Không nên coi tên kiểu “Validated” là bằng chứng đủ khi code khác vẫn có thể tạo giá trị sai.

## 7. Tạo URI sau khi đã kiểm tra

**Kiểm tra tham số** và **URI encoding** giải quyết hai vấn đề khác nhau:

- Validation trả lời **giá trị này có được phép về nghiệp vụ không?**
- Encoding trả lời **cách biểu diễn giá trị này thành path/query an toàn đúng cú pháp URI là gì?**

Ví dụ, từ khóa `sữa & bánh` có thể hợp lệ, nhưng ký tự `&` trong query nếu ghép chuỗi thủ công dễ bị hiểu thành dấu phân tách tham số. Ngược lại, mã hóa `%2F` không làm một tenant ID chứa dấu `/` trở thành hợp lệ nếu hợp đồng chỉ chấp nhận chữ, số, `_` và `-`.

### 7.1. Dùng URI builder với URI template variables

Với Spring Framework 6.x, `UriComponentsBuilder` cho phép xây URI từ các thành phần và mã hóa giá trị biến theo ngữ cảnh:

~~~java
import java.net.URI;
import java.util.HashMap;
import java.util.Map;
import org.springframework.web.util.UriComponentsBuilder;

public final class OrderUris {
    private OrderUris() {}

    public static URI buildOrdersUri(OrderFilters.OrderFilter filter) {
        UriComponentsBuilder builder = UriComponentsBuilder
                .fromUriString("https://api.partner.example")
                .path("/v1/tenants/{tenantId}/orders")
                .queryParam("page", "{page}")
                .queryParam("size", "{size}")
                .queryParam("sort", "{sort}");

        Map<String, Object> vars = new HashMap<>();
        vars.put("tenantId", filter.tenantId());
        vars.put("page", filter.page());
        vars.put("size", filter.size());
        vars.put("sort", filter.sort());

        if (filter.status() != null) {
            builder.queryParam("status", "{status}");
            vars.put("status", filter.status());
        }
        if (filter.keyword() != null) {
            builder.queryParam("keyword", "{keyword}");
            vars.put("keyword", filter.keyword());
        }
        if (filter.from() != null) {
            builder.queryParam("from", "{from}");
            builder.queryParam("to", "{to}");
            vars.put("from", filter.from().toString());
            vars.put("to", filter.to().toString());
        }

        // Encode template và đặc biệt là giá trị URI variables.
        return builder.encode().buildAndExpand(vars).toUri();
    }
}
~~~

Chỉ gọi `buildOrdersUri()` sau khi `normalizeAndValidate()` thành công. Các tham số tùy chọn không có giá trị được **bỏ hẳn**; không tạo `status=null`, `status=` hay `keyword=` ngoài ý muốn.

**Tại sao dùng template variables?** Với Spring `UriComponentsBuilder.encode()` trước khi expand, các giá trị biến được mã hóa chặt chẽ hơn, kể cả ký tự dành riêng có thể gây thay đổi cấu trúc URI. Điều này giúp bảo toàn giá trị `keyword` chứa `&`, `+`, `%`, dấu cách hoặc ký tự Unicode. Dù vậy, luôn kiểm thử wire URI theo phiên bản Spring thực tế; cách các builder mã hóa template và giá trị đã có khác biệt giữa các API và cấu hình.

**Không encode trước rồi lại đưa vào builder encode lần nữa.** Nếu caller biến dấu cách thành `%20` trước, builder có thể mã hóa dấu `%` thành `%25`; server nhận giá trị `%20` thay vì khoảng trắng. Chỉ nên áp dụng encoding **một lần**, ở lớp xây URI có trách nhiệm với path và query.

**Không tự nối chuỗi:** Tránh code như:

~~~java
// Không nên dùng: giá trị chứa '&', '#', '+' hoặc '%' có thể sai nghĩa.
String url = "https://api.partner.example/orders?keyword="
        + rawKeyword + "&size=" + size;
~~~

Đối với query phức tạp, `URI.create(base + "?q=" + value)` chỉ kiểm tra cú pháp URI ở mức nhất định, không tự xử lý đúng mọi giá trị người dùng.

### 7.2. Minh họa input và URI

Caller nhập:

~~~text
tenantId = "acme_01"
page     = null
size     = null
sort     = null
status   = " paid "
keyword  = "  sữa & bánh  "
from     = null
to       = null
~~~

Sau khi chuẩn hóa/kiểm tra:

~~~text
tenantId = "acme_01"
page     = 1
size     = 20
sort     = "createdAt:desc"
status   = "PAID"
keyword  = "sữa & bánh"
from/to  = vắng mặt
~~~

Và request URI có dạng tương đương (thứ tự query parameters không phải ngữ nghĩa mặc định):

~~~text
https://api.partner.example/v1/tenants/acme_01/orders
    ?page=1
    &size=20
    &sort=createdAt%3Adesc
    &status=PAID
    &keyword=s%E1%BB%AFa%20%26%20b%C3%A1nh
~~~

Đây là cách **trình bày tách dòng để dễ đọc**; URI thực tế phải là một dòng, không chứa khoảng trắng/xuống dòng. Mã hóa `:` thành `%3A` là lựa chọn biểu diễn hợp lệ; một số builder có thể giữ nguyên dấu `:` trong query mà vẫn đúng cú pháp. Hợp đồng và cách server giải mã là yếu tố quyết định.

### 7.3. Query lặp lại và thứ tự tham số

Nhiều API cho phép `tag=java&tag=spring`; một số API khác yêu cầu `tag=java,spring` hoặc `tag[]=java&tag[]=spring`. Không được tự áp dụng một cách biểu diễn chung. Cần quy định:

- Khi danh sách rỗng: bỏ tham số, gửi key trống, hay báo lỗi?
- Có chấp nhận phần tử trùng không? Thứ tự có ý nghĩa không?
- Có giới hạn số phần tử và độ dài từng phần tử không?
- Khi server nhận nhiều giá trị cho tham số một trị (`size=20&size=1000`), quy tắc của server là gì?

Trong các hệ thống có ký request bằng HMAC hoặc dùng cache key dựa trên URI, thứ tự và encoding thậm chí phải được **canonicalize theo đúng đặc tả ký**. Không tự sắp xếp tham số cho “đẹp” nếu đặc tả yêu cầu giữ thứ tự hoặc ký nguyên văn một biểu diễn khác.

## 8. Gửi URI đã hợp lệ bằng JDK và Spring

Dùng **cùng một URI đã được xây dựng từ dữ liệu hợp lệ** giúp chính sách default/validation không bị phân tán giữa các HTTP client.

### 8.1. JDK HttpClient

~~~java
OrderFilters.RawOrderFilter raw = new OrderFilters.RawOrderFilter(
        "acme_01", null, 50, null, "paid",
        "sữa & bánh", null, null);

OrderFilters.OrderFilter valid =
        OrderFilters.normalizeAndValidate(raw);
URI uri = OrderUris.buildOrdersUri(valid);

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(5))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());

// HTTP 4xx/5xx vẫn là HttpResponse: cần tự xử lý status.
if (response.statusCode() >= 400) {
    throw new IllegalStateException(
            "Partner returned HTTP " + response.statusCode());
}
~~~

Đoạn mã giả định có import `java.net.URI`, `java.net.http.*` và `java.time.Duration`, có thể đặt trong method cho phép `InterruptedException` và `IOException`. Ví dụ dùng endpoint minh họa; cần thay bằng endpoint thực trước khi chạy. Nên tái sử dụng `HttpClient` qua các request, không khởi tạo mới cho từng lần gọi.

### 8.2. Spring RestClient

~~~java
OrderFilters.OrderFilter valid =
        OrderFilters.normalizeAndValidate(raw);
URI uri = OrderUris.buildOrdersUri(valid);

String body = restClient.get()
        .uri(uri)
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .body(String.class);
~~~

### 8.3. Spring WebClient

~~~java
OrderFilters.OrderFilter valid =
        OrderFilters.normalizeAndValidate(raw);
URI uri = OrderUris.buildOrdersUri(valid);

Mono<String> body = webClient.get()
        .uri(uri)
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .bodyToMono(String.class);
~~~

Ở cả ba ví dụ, `raw` được kiểm tra **trước khi gửi**. Với `WebClient`, việc truyền request vào pipeline reactive phải có boundary rõ ràng: không nên trì hoãn validation đến sau lúc subscription nếu lỗi cần được trả đồng bộ cho caller. Nếu ứng dụng thiết kế validation trong pipeline, hãy đảm bảo lỗi vẫn xuất hiện **trước thao tác I/O**.

**Lưu ý khác biệt xử lý lỗi:** JDK `send()` trả về `HttpResponse` khi server trả 400/500; Spring `RestClient.retrieve()` và `WebClient.retrieve()` mặc định ánh xạ 4xx/5xx thành exception. Dù dùng API nào, **dữ liệu đầu vào sai mà client đã biết** nên bị chặn trước network, không dựa vào response từ đối tác để phát hiện.

## 9. Các tham số ngoài query cũng cần quy tắc

### 9.1. Path variables

Path thường biểu diễn danh tính tài nguyên: `/tenants/{tenantId}/orders/{orderId}`. Các ID bắt buộc không được tự thay bằng `default-id`. Cần kiểm tra domain, độ dài, tập ký tự, định dạng UUID (nếu contract yêu cầu) và bảo đảm URI builder xử lý từng **path segment** như dữ liệu. Đặc biệt cẩn thận với `/`, `..`, ký tự đã percent-encode hoặc nhiều lớp proxy giải mã không giống nhau.

### 9.2. Header

`Accept: application/json` có thể là mặc định hợp lệ khi client chỉ hỗ trợ JSON. `Content-Type` nên phản ánh **body được gửi**, không mặc định thêm `Content-Type: application/json` cho mọi GET không có body. Header xác thực lấy từ credential provider và scope phù hợp; không sử dụng “token mặc định” để che tình trạng chưa có credential.

Header user-controlled cần được kiểm tra tên, giá trị, độ dài và các ký tự xuống dòng; thư viện HTTP thường từ chối CRLF, nhưng vẫn cần allowlist về ý nghĩa nghiệp vụ. Đối với header `Idempotency-Key` ở thao tác ghi, hợp đồng cần định nghĩa cách tạo, phạm vi tái sử dụng giữa các lần retry và thời gian hiệu lực.

### 9.3. Request body

Đặt mặc định cho body có thể thay đổi semantics của `POST`, `PUT` hoặc `PATCH`. Ví dụ, trong PATCH, field vắng mặt có thể nghĩa là “giữ nguyên”, trong khi field `null` nghĩa là “xóa giá trị”. Không áp dụng default rồi serialize toàn bộ field nếu hợp đồng yêu cầu giữ sự phân biệt này.

### 9.4. Configuration và truy cập mạng

**Base URL không phải tham số tự do**: nó nên đến từ cấu hình được kiểm soát, được kiểm tra scheme và danh sách host được phép theo nhu cầu tích hợp. Nếu cho caller chỉ định endpoint tùy ý, có nguy cơ **SSRF** (yêu cầu HTTP đến mạng nội bộ/metadata endpoints). Validation query và percent encoding không giải quyết SSRF.

Đối với yêu cầu phải cố định upstream, đừng lấy hostname, port hoặc URL đầy đủ từ `tenantId` hay query. Cũng cần đánh giá chính sách redirect của HTTP client: một URL đầu vào được phép vẫn có thể redirect sang địa chỉ không được phép nếu không có kiểm soát bổ sung.

## 10. Fail fast, retry, log và quan sát

Một lỗi tham số như `size=-1` là lỗi **deterministic** và **không thể sửa bằng retry**. Nó khác lỗi network timeout, TLS handshake hoặc HTTP 503 tạm thời.

| Sự kiện | Phản ứng client phù hợp |
| --- | --- |
| `tenantId` thiếu/không hợp lệ | Trả lỗi validation; **không gửi request**, không retry |
| `size=200` khi tối đa 100 | Trả lỗi validation; **không tự giảm về 100** nếu hợp đồng không quy định clamp |
| `from > to` | Trả lỗi quan hệ giữa các trường trước I/O |
| Request hợp lệ, server trả 400 | Xem lại hợp đồng, bản dịch request và mã hóa; không retry mù quáng |
| Request hợp lệ, server trả 429 hoặc 503 | Cân nhắc `Retry-After`, backoff, jitter, deadline và idempotency |
| Connect/response timeout | Phân biệt lỗi mạng và ngữ nghĩa thao tác; request có thể đã tới server |

Để quan sát, có thể đếm `client_validation_rejected_total` theo **mã lỗi và tên tham số**, không nên gắn nguyên giá trị người dùng làm nhãn metric. Log mức DEBUG có thể ghi **URI template**, tên trường bị lỗi và correlation ID; tránh log query chứa email, token, từ khóa nhạy cảm hoặc bearer credentials. Không đưa access token/API key vào query string nếu có cơ chế header phù hợp.

Giới hạn `size` cũng là một phần kiểm soát tài nguyên: một request cố lấy hàng triệu bản ghi có thể tăng latency, băng thông và bộ nhớ, làm ảnh hưởng pool hoặc retry. Validation phối hợp với **timeout, max in-flight requests, retry budget và connection management** để bảo vệ cả ứng dụng tích hợp lẫn dịch vụ đối tác.

## 11. Kiểm thử quy tắc trước khi gửi

Nên tách **unit test thuần cho normalize/validate** khỏi **integration test quan sát URI được gửi**. Test tham số sai phải xác minh **transport không nhận lời gọi**, ngoài việc kiểm tra exception.

| Input | Kết quả mong đợi | Điều cần xác minh |
| --- | --- | --- |
| `page=null, size=null, sort=null` | Hợp lệ | URI có `page=1`, `size=20` và mặc định `sort` |
| `page=0` hoặc `page=-2` | Từ chối | Không có HTTP request |
| `size=1`, `size=100` | Hợp lệ | Giữ đúng giá trị biên |
| `size=0`, `size=101` | Từ chối | Không bị tự thay bằng mặc định |
| `status=null` | Hợp lệ | Không xuất hiện key `status` |
| `status=" paid "` | Hợp lệ | `status=PAID` |
| `status=""`, `sort="random"` | Từ chối | Không có HTTP request |
| `keyword="a&b + c"` | Hợp lệ | Sau decode, server nhận đúng **một** giá trị keyword |
| `keyword` chỉ có khoảng trắng | Từ chối | Không bị biến thành query parameter rỗng |
| `tenantId="a/b"` hoặc `".."` | Từ chối | Path không bị người dùng điều khiển cấu trúc |
| Chỉ có `from` mà thiếu `to` | Từ chối | Không ngầm tạo mốc thời gian |
| `from=2026-01-01, to=2026-01-31` | Hợp lệ | Cửa sổ 31 ngày tính cả hai đầu |
| `from=2026-01-01, to=2026-02-01` | Từ chối | Quá 31 ngày tính cả hai đầu |
| `keyword` chứa control character hoặc quá 80 code points | Từ chối | Không gửi/lộ dữ liệu vào log |

### 11.1. Unit test không cần network

Ví dụ JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class OrderFiltersTest {
    @Test
    void defaultsApplyOnlyToMissingValues() {
        var raw = new OrderFilters.RawOrderFilter(
                "acme_01", null, null, null, null, null, null, null);

        var value = OrderFilters.normalizeAndValidate(raw);
        assertEquals(1, value.page());
        assertEquals(20, value.size());
        assertEquals("createdAt:desc", value.sort());
        assertNull(value.status());
    }

    @Test
    void invalidPageFailsBeforeHttp() {
        var raw = new OrderFilters.RawOrderFilter(
                "acme_01", 0, null, null, null, null, null, null);

        assertThrows(IllegalArgumentException.class,
                () -> OrderFilters.normalizeAndValidate(raw));
    }
}
~~~

### 11.2. Integration test với HTTP server kiểm soát được

Dùng WireMock, MockWebServer hoặc một test server cục bộ để nhận request thực, sau đó xác nhận:

1. Path chứa đúng tenant ID, không bị biến thành nhiều segment.
2. Query có đúng keys/values, không có `status`/`keyword` khi vắng mặt.
3. `keyword="a&b"` được server decode thành một giá trị `a&b`.
4. Không phát sinh request khi validation ném lỗi.
5. Cùng dữ liệu chuẩn hóa tạo request tương đương trên JDK HttpClient, RestClient và WebClient.

Khi kiểm thử URI, hãy phân biệt **URI encoded trên wire** với **giá trị decoded ở server**. Không nên so sánh raw query string một cách cứng nhắc nếu thứ tự query không thuộc hợp đồng; ngược lại, với API ký request cần so sánh đúng canonical representation theo đặc tả.

## 12. Những sai lầm thường gặp

**“Thiếu và rỗng đều là không có.”** Điều này chỉ đúng nếu hợp đồng quy định; trong nhiều API, `?status=` có nghĩa khác với không truyền `status`.

**“Nếu người dùng truyền giá trị sai thì cứ dùng default.”** Việc âm thầm thay `size=1000` thành 20 che lỗi caller và làm kết quả khó giải thích. Default dành cho giá trị **chưa được cung cấp**.

**“Đã encode thì không cần validate.”** Encoding bảo đảm cấu trúc URI, không xác nhận người gọi có quyền truy cập tenant hay `size` nằm trong giới hạn.

**“Gọi `URLEncoder.encode()` cho từng đoạn URL là đủ.”** `URLEncoder` dùng quy tắc biểu mẫu `application/x-www-form-urlencoded` (dấu cách thành `+`), không phải cách chung để mã hóa toàn bộ path, URI hoặc query template. Dùng URI builder phù hợp ngữ cảnh và kiểm tra kết quả thực tế.

**“Client đã kiểm tra, server không cần kiểm tra nữa.”** Bất kỳ client nào cũng có thể lỗi hoặc bị giả mạo. Server phải độc lập xác minh giới hạn, phân quyền, kiểu và miền giá trị.

**“Chỉ cần test response thành công.”** Một request hợp lệ vẫn có thể tạo URI sai nếu encoding không đúng. Cần kiểm tra request thực sự đi ra, cả trường hợp **không được gửi** khi input sai.

## 13. Bài thực hành

Bạn cần triển khai request tra cứu đơn hàng cho đối tác với hợp đồng ở mục 4.

1. Viết `normalizeAndValidate()` theo mẫu, bổ sung một bộ lọc `includeArchived` kiểu `Boolean` có default `false`; quyết định xem nó sẽ luôn có mặt trong query hay chỉ xuất hiện nếu caller chỉ định.
2. Dùng `UriComponentsBuilder` tạo URI an toàn, hỗ trợ từ khóa `"cà phê + trà & bánh"` mà server giải mã nguyên vẹn.
3. Chặn toàn bộ request với `tenantId="a/b"`, `page=0`, `size=101` hoặc chỉ có `from`.
4. Gọi cùng URI bằng JDK `HttpClient` và Spring `RestClient`; ghi nhận status và exception nhưng không đổi quy tắc đầu vào.
5. Viết test xác nhận giá trị mặc định, các biên, quan hệ `from/to`, encoding và số request thực tế khi có lỗi validation.

**Câu hỏi tự kiểm tra:**

- **Câu 1:** Caller truyền `size=0`, default là 20. Có nên gửi `size=20`? **Đáp án:** Không, theo hợp đồng ví dụ phải báo lỗi vì `0` là giá trị đã được chỉ định nhưng không hợp lệ.
- **Câu 2:** `keyword` không được cung cấp. Nên gửi `keyword=` hay bỏ hẳn? **Đáp án:** Bỏ hẳn theo hợp đồng ví dụ; hai hình thức không mặc nhiên tương đương.
- **Câu 3:** Vì sao phải kiểm tra `from <= to` sau khi kiểm tra từng ngày? **Đáp án:** Hai ngày có thể hợp lệ riêng lẻ nhưng tạo thành khoảng sai hoặc vượt giới hạn khi kết hợp.
- **Câu 4:** Vì sao không nối `"?keyword=" + input`? **Đáp án:** Ký tự có ý nghĩa trong URI như `&`, `+`, `#`, `%` có thể làm sai cấu trúc/giá trị; nên dùng builder encode theo thành phần.

> **Ghi nhớ:** Chỉ áp dụng giá trị mặc định khi hợp đồng cho phép và người gọi **chưa cung cấp** giá trị. Hãy kiểm tra từng tham số và quan hệ giữa các tham số, sau đó mới dùng URI builder mã hóa và gửi HTTP. Client kiểm tra sớm để tạo request có thể dự đoán; server vẫn phải kiểm tra độc lập.
