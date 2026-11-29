# Quy ước trường mở rộng và cách tránh phụ thuộc không cần thiết

HTTP cho phép các ứng dụng sử dụng **trường header mở rộng** để chuyển thông tin ngoài những trường có sẵn trong các tiêu chuẩn phổ biến. Một API có thể cần correlation ID, một khả năng thử nghiệm, thông tin ưu tiên xử lý hoặc metadata phục vụ gateway. Nhưng một trường tùy biến cũng có thể tạo ra **phụ thuộc ngầm**: client chỉ hoạt động khi một proxy nhất định chuyển tiếp header, cache không biết response đã thay đổi theo header, hoặc phiên bản mới thay đổi cách hiểu một tên trường cũ.

Vì vậy, thiết kế trường mở rộng tốt không chỉ là chọn một tên nghe hợp lý. Nó gồm **ngữ nghĩa, cú pháp giá trị, phạm vi tin cậy, cách xử lý khi thiếu hoặc không biết trường, cách đăng ký/chuẩn hóa, khả năng đi qua HTTP/1.1–HTTP/3 và chiến lược tương thích**.

Bài thuộc chương **Trường HTTP** của mô-đun **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Trong hành trình request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối, chúng ta dùng trường mở rộng như một ví dụ để thực hành đọc thông điệp, phân tích content negotiation, cache, redirect và các lỗi giao tiếp client–server.

Sau bài học, bạn có thể:

- Nêu rõ khác biệt giữa **standard field**, **extension field**, **trường đăng ký trong registry** và **trường riêng theo hợp đồng API**.
- Chọn tên field ổn định, hiểu vì sao không nên mặc định thêm tiền tố `X-` cho một trường mới.
- Định nghĩa ngữ pháp value, quy tắc lặp/gộp field, chữ hoa–thường, giới hạn dữ liệu và ý nghĩa của giá trị thiếu/rỗng/sai.
- Phân biệt hành vi **ignore**, **fallback**, **reject** và **capability negotiation** khi gặp trường không được hỗ trợ.
- Dự đoán tác động của proxy, gateway, cache, CORS và sự khác nhau giữa HTTP/1.1, HTTP/2, HTTP/3.
- Giảm phụ thuộc vào header tùy biến khi đã có cơ chế chuẩn như `Accept`, `Prefer`, `Link`, `Location` hoặc `traceparent`.
- Xây chiến lược tương thích ngược và kiểm thử hành trình request–response có nhiều trung gian.

## 1. Trường mở rộng là gì?

Một HTTP field gồm **tên** và **giá trị**. Ví dụ:

~~~http
GET /reports HTTP/1.1
Host: api.example
Accept: application/json
Example-Feature: preview

~~~

Trong ví dụ, `Accept` là một trường HTTP đã có ngữ nghĩa chuẩn. `Example-Feature` là **tên giả định dùng trong bài học**: nó chưa tự có ý nghĩa chỉ vì được viết đúng cú pháp header. Để dùng được, client và server phải thống nhất rằng giá trị `preview` nghĩa là gì, có thể bỏ qua hay không và response sẽ thay đổi ra sao.

Có bốn khái niệm nên phân biệt:

| Khái niệm | Ý nghĩa thực tế |
|---|---|
| **Trường có ngữ nghĩa được tiêu chuẩn hóa** | Có đặc tả quy định vai trò, cú pháp và cách xử lý, ví dụ `Content-Type`, `Cache-Control` |
| **Trường mở rộng** | Một tên field bổ sung được định nghĩa bởi đặc tả/ứng dụng khác để mở rộng chức năng HTTP |
| **Trường đã đăng ký** | Tên và metadata được ghi trong **IANA HTTP Field Name Registry**; trạng thái đăng ký có thể khác nhau |
| **Trường riêng theo API** | Tên được hai phía sử dụng theo hợp đồng riêng, có thể chưa đăng ký hoặc chưa có tiêu chuẩn rộng rãi |

**Không nên đồng nhất “có trong registry” với “mọi browser, server và proxy phải hỗ trợ”.** Đăng ký giúp tránh xung đột tên và công khai tài liệu tham chiếu; nó không tự thêm tính năng vào các phần mềm đang chạy.

Ngược lại, một trường riêng không tự động là “HTTP bất hợp lệ”. Nếu có tên hợp lệ và message dùng đúng quy tắc giao thức, hệ thống có thể chuyển và xử lý nó theo hợp đồng ứng dụng. Vấn đề xuất hiện khi ứng dụng **đòi hỏi tất cả intermediaries đều hiểu trường đó** dù chưa có cơ chế thương lượng rõ ràng.

### 1.1. Khả năng mở rộng không đồng nghĩa khả năng tương tác

Giả sử:

~~~http
GET /invoice/42 HTTP/1.1
Host: api.example
Example-Feature: new-pdf-renderer

~~~

Nếu API bỏ qua `Example-Feature` khi chưa được hỗ trợ và vẫn trả biểu diễn mặc định, client có đường lùi. Nhưng nếu client luôn tin rằng sự hiện diện của field sẽ kích hoạt trình render mới và parse body theo định dạng mới, hai bên dễ **hiểu sai hợp đồng** khi request đi qua phiên bản server cũ.

Khả năng mở rộng tốt cần định nghĩa **trường hợp không được hiểu** ngay từ đầu.

## 2. Trước khi tạo trường mới: HTTP đã có cơ chế nào?

Một trường mở rộng chỉ nên được tạo khi nó giải quyết một yêu cầu không được mô tả đầy đủ bằng các cơ chế đã có. Đừng tạo tên mới chỉ để tránh đọc đặc tả chuẩn.

| Nhu cầu | Ưu tiên xem xét | Không nên tự tạo khi không cần |
|---|---|---|
| Client muốn JSON hay HTML | `Accept` và `Content-Type` | `X-Response-Format: json` |
| Client chấp nhận gzip/Brotli | `Accept-Encoding`, `Content-Encoding` | `X-Gzip-Enabled: true` |
| Chọn ngôn ngữ biểu diễn | `Accept-Language`, `Content-Language` | `X-Locale: vi` nếu chỉ mô tả negotiation thông thường |
| Client đề nghị kiểu xử lý | `Prefer` nếu preference đã có ngữ nghĩa phù hợp | `X-Please-Return-Minimal: yes` |
| Liên kết trang kế/quan hệ tài nguyên | `Link` với relation type | `X-Next-Page-Url` |
| Chuyển hướng hoặc tài nguyên mới tạo | Status `3xx`/`201` cùng `Location` | `X-Redirect-To` |
| Thời điểm nên thử lại | `Retry-After` | `X-Retry-In-Milliseconds` nếu không có hợp đồng đặc biệt |
| Chỉ thị cache | `Cache-Control`, `Vary`, `ETag` | `X-Can-Cache: true` |
| Xác thực cho tài nguyên | `Authorization`, `WWW-Authenticate` | `X-User-Role` do client tự khai báo |
| Quan sát phân tán | W3C Trace Context: `traceparent`, `tracestate` | Tạo mới nhiều trường trace có nghĩa mơ hồ |

Không phải mọi nhu cầu đều có một trường chuẩn tương ứng. Ví dụ một **idempotency key** ở API tạo giao dịch hoặc một tùy chọn thử nghiệm có thể cần hợp đồng riêng. Trong trường hợp đó, hãy dùng **đặc tả đang được hệ sinh thái chấp nhận** nếu có, hoặc thiết kế trường tùy biến với ngữ nghĩa và khả năng tương thích rõ ràng.

### 2.1. Khi nào nên đặt dữ liệu trong URL, body hoặc header?

Một field mới không phải nơi phù hợp cho mọi thông tin ứng dụng:

- **URL/path/query**: định danh tài nguyên hoặc tham số lựa chọn tài nguyên phù hợp. Ví dụ `/reports/42?view=summary` có thể là phần của thiết kế API.
- **Request body**: dữ liệu nghiệp vụ có cấu trúc như đơn hàng, bộ lọc phức tạp, bản cập nhật, danh sách đối tượng.
- **Header**: metadata của request/response cần xử lý ở tầng giao thức hoặc hạ tầng, ví dụ negotiation, điều kiện truy cập, correlation, một preference ngắn.
- **Response status**: kết quả ở cấp HTTP, như `201 Created`, `202 Accepted`, `304 Not Modified`, `429 Too Many Requests`.

Đừng đưa một payload JSON dài hàng chục kilobyte vào header vì “dễ lấy trong middleware”. Nhiều server/proxy giới hạn kích thước header section và có thể từ chối bằng `431 Request Header Fields Too Large` hoặc lỗi khác. Header còn dễ bị log rộng rãi hơn body.

## 3. Quy ước tên field: ngắn gọn, ổn định, không mơ hồ

### 3.1. Tên HTTP field có ngữ pháp riêng

Tên field HTTP là một **token**; nó không được có khoảng trắng, dấu hai chấm hoặc ký tự điều khiển. Các ví dụ:

| Tên | Đánh giá | Vì sao |
|---|---|---|
| `Example-Feature` | Đúng cú pháp | Có chữ cái và dấu gạch ngang |
| `Example-Request-ID` | Đúng cú pháp | Có số và dấu gạch ngang |
| `example_feature` | Đúng cú pháp token | Dấu gạch dưới được phép, dù tên có gạch ngang thường dễ đọc hơn |
| `Example Feature` | Sai | Có khoảng trắng |
| `Example:Feature` | Sai | Dấu `:` phân cách tên và giá trị |
| `/example-feature` | Sai | Dấu gạch chéo không hợp lệ trong tên field |
| `:example` | Sai đối với HTTP field thường | Dấu `:` không phải cú pháp tên field thường; H2/H3 có pseudo-header được định nghĩa riêng |

Tên field **không phân biệt chữ hoa–thường**:

~~~http
Example-Feature: preview
example-feature: preview
EXAMPLE-FEATURE: preview
~~~

Đây là ba cách viết **cùng một tên field**, không phải ba namespace độc lập. Đừng tạo hai tính năng mang tên chỉ khác chữ hoa–thường.

Trong HTTP/2 và HTTP/3, **field name truyền trên wire phải viết thường**, ví dụ `example-feature`. Một thư viện có thể hiển thị dạng chuẩn hóa khác nhau; sự khác biệt hình thức không thay đổi ngữ nghĩa. **Giá trị** vẫn cần tuân theo ngữ pháp riêng và không được tự hạ thành lowercase.

### 3.2. Tên nên nói đúng mục đích

So sánh:

~~~http
Example-Flag: 1
~~~

với:

~~~http
Example-Report-Mode: summary
~~~

Trong một hợp đồng API, tên thứ hai dễ được tài liệu hóa hơn. Tuy nhiên, không nên nhồi mọi chi tiết triển khai vào tên, ví dụ `Example-Enable-Report-Renderer-V2-Use-Algorithm-B-Now`: đó là dấu hiệu feature flag nội bộ đang trở thành một phần của API công khai.

Nguyên tắc đặt tên:

1. **Mô tả khái niệm ổn định** chứ không nêu tên lớp Java hoặc máy chủ triển khai.
2. **Tránh va chạm** với field chuẩn hoặc tên extension phổ biến có ngữ nghĩa khác.
3. **Tránh tên quá chung** như `Mode`, `Version`, `Flag` nếu không rõ phạm vi.
4. **Ưu tiên một field có schema rõ** hơn nhiều flag gần giống nhau và mâu thuẫn.
5. **Đừng biến tên field thành một số phiên bản** mỗi khi thay thuật toán; giữ semantic contract hoặc có kế hoạch migration.

## 4. Tiền tố `X-`: lịch sử và khuyến nghị hiện đại

Trong các hệ thống cũ, developer hay đặt tên:

~~~http
X-Request-ID: abc-123
X-Feature-Flag: preview
X-Trace-Source: gateway
~~~

Tiền tố `X-` từng được dùng như tín hiệu “không chuẩn” hoặc “chỉ dành riêng”. Tuy nhiên, **RFC 6648** khuyến nghị không tạo **tiền tố phân loại kiểu `X-` và biến thể tương tự** cho tên parameter/protocol element mới, vì cách đặt tên này gây vấn đề tương thích lâu dài.

### 4.1. Vì sao việc đổi từ X-Foo sang Foo gây rắc rối?

Giả sử phiên bản thử nghiệm dùng:

~~~http
X-Example-Mode: fast
~~~

Sau khi được dùng rộng rãi, nhóm tác giả muốn công bố tên “chính thức”:

~~~http
Example-Mode: fast
~~~

Lập tức xuất hiện nhiều câu hỏi:

- Client cũ chỉ gửi `X-Example-Mode` còn server mới chỉ đọc `Example-Mode` thì sao?
- Nếu **cả hai field cùng có**, giá trị khác nhau thì giá trị nào thắng?
- Proxy có đang cho phép một tên nhưng chặn tên kia không?
- Cache có `Vary: X-Example-Mode` trong bản cũ nhưng `Vary: Example-Mode` trong bản mới không?
- Có cần hỗ trợ hai tên mãi mãi chỉ vì lịch sử đặt tên không?

Chính việc “đang thử nghiệm” không bảo đảm tên field sau này có thể thay đổi miễn phí. **Một tên mở rộng được triển khai và lưu trong tài liệu là một phần của giao diện tương tác.**

### 4.2. Có phải mọi field bắt đầu X- đều sai?

**Không.** Nhiều ứng dụng và hạ tầng đang dùng các tên lịch sử như `X-Request-ID`, `X-Forwarded-For` hay `X-Forwarded-Host`. Sự tồn tại của chúng **không tự làm HTTP message sai cú pháp**, và RFC 6648 **không ra lệnh đổi tên đồng loạt** mọi triển khai cũ.

Nếu phải hỗ trợ hệ thống đang chạy:

- Giữ hợp đồng hiện hữu khi chưa có kế hoạch migration an toàn.
- Không giả định mọi header có `X-` là đáng tin hoặc do proxy tạo.
- Với trường mới, ưu tiên tên có ngữ nghĩa rõ và không cần tiền tố `X-`.
- Khi đổi tên, phải định nghĩa quy tắc xử lý hai tên đồng thời và tình huống xung đột.

### 4.3. Không nên “đoán” tính chất field từ tiền tố

Các câu khẳng định sau đều không đáng tin:

- “Bắt đầu `X-` nghĩa là proxy được quyền loại tùy ý.”
- “Không có `X-` nghĩa là đã là trường chuẩn IETF.”
- “Tên `X-Forwarded-User` nghĩa là user đã được gateway xác thực.”
- “Tên `X-Cache` nghĩa là response chắc chắn cacheable.”

Phạm vi, độ tin cậy và nghĩa vụ xử lý phải đến từ **đặc tả hoặc hợp đồng được xác định**, không phải hình thức tên.

## 5. Đăng ký tên field: IANA và sự khác nhau giữa đăng ký, chuẩn hóa, hỗ trợ

**IANA HTTP Field Name Registry** lưu danh mục tên trường và tham chiếu tài liệu. Các cơ chế đăng ký được mô tả bởi HTTP Semantics, trong đó có các trạng thái như **permanent** và **provisional**.

Khi một extension hướng đến nhiều sản phẩm hoặc nhiều tổ chức, đăng ký giúp:

1. Tránh trùng tên với field đã tồn tại.
2. Công khai định nghĩa và tài liệu cho implementer.
3. Hỗ trợ công cụ, thư viện và hạ tầng nhận diện một tên thống nhất.
4. Có nơi tra cứu để người khác không phát minh lại một tên khác cho cùng ngữ nghĩa.

Tuy nhiên:

- **Registration không bằng standardization**: một entry có thể mang trạng thái khác nhau; hãy đọc tài liệu tham chiếu và quy trình liên quan.
- **Registration không bằng adoption**: server không tự có parser cho field chỉ vì nó nằm trong registry.
- **Registration không tạo trust**: field đã đăng ký vẫn có thể chứa dữ liệu client tự khai báo hoặc thông tin giả mạo.
- **Không nên tự nhận một tên là “đã chuẩn hóa”** nếu chưa có đặc tả và trạng thái tương ứng.

Với trường chỉ dùng trong một tổ chức, vẫn cần **tài liệu hợp đồng nội bộ**: ai tạo, ai tiêu thụ, phạm vi, cú pháp, xử lý unknown/duplicate và thời gian hỗ trợ. Khi phạm vi mở rộng ra nhiều hệ thống độc lập, cân nhắc công khai đặc tả/đăng ký thay vì giữ một tên mơ hồ lan truyền.

## 6. Hợp đồng cho giá trị: cú pháp quan trọng hơn tên đẹp

Một extension được đặt tên tốt vẫn có thể thất bại vì mọi bên hiểu **giá trị** khác nhau.

Hãy xem:

~~~http
Example-Feature: preview
~~~

Tối thiểu, đặc tả phải nói rõ:

| Câu hỏi phải có trong hợp đồng | Ví dụ quyết định |
|---|---|
| Trường xuất hiện ở đâu? | Chỉ request GET của endpoint `/reports` |
| Tên có nghĩa gì? | Yêu cầu server dùng bản biểu diễn preview nếu hỗ trợ |
| Giá trị hợp lệ? | `preview` hoặc `stable`; token khác được xem là unknown |
| Giá trị có phân biệt hoa–thường? | Trong ví dụ, định nghĩa token mode case-insensitive |
| Vắng field nghĩa là gì? | Dùng `stable` mặc định |
| Field rỗng nghĩa là gì? | Không hợp lệ, không đồng nghĩa vắng field |
| Có được lặp nhiều field line không? | Không; chỉ một giá trị được phép |
| Nhận cả hai giá trị trái ngược thì sao? | Từ chối request, không lấy dòng đầu hoặc cuối |
| Unknown value thì sao? | `400` theo hợp đồng, hoặc fallback được tài liệu hóa |
| Response báo mode thực dùng thế nào? | Body metadata hoặc một response field riêng nếu cần |
| Khi qua cache? | `Vary: Example-Feature` nếu mode ảnh hưởng response có thể cache |
| Khi qua proxy và browser? | Không dùng `Connection` để đánh dấu; xác định CORS nếu cross-origin |

Hai API khác nhau có thể đưa ra quyết định khác. **Không có một quy tắc HTTP chung** cho giá trị của `Example-Feature` vì đây là field minh họa chưa được tiêu chuẩn hóa.

### 6.1. Phân biệt field absent, empty, unknown và malformed

| Dạng request | Tình trạng | Cách xử lý minh họa |
|---|---|---|
| Không có `Example-Feature` | **Absent** | Trả biến thể mặc định |
| `Example-Feature: preview` | **Known value** | Dùng preview nếu có hỗ trợ |
| `Example-Feature:` | **Empty** | Theo đặc tả ví dụ: lỗi cú pháp/giá trị |
| `Example-Feature: experimental-v9` | **Unknown value** | Fallback hoặc lỗi theo hợp đồng rõ ràng |
| Hai dòng `Example-Feature` với giá trị đối nghịch | **Duplicate/conflicting** | Từ chối hoặc dùng quy tắc được đặc tả; không tùy tiện |
| Giá trị chứa ký tự điều khiển hoặc vượt giới hạn | **Malformed/oversized** | Từ chối an toàn, không chèn thẳng vào log/response |

Đây là lý do **“nếu không hiểu thì bỏ qua”** chỉ an toàn với extension được thiết kế **tùy chọn và có fallback**. Nếu giá trị có thể thay đổi bảo mật hoặc hành vi có tác dụng phụ, không được im lặng coi mọi trường hợp là mặc định.

### 6.2. Nhiều field line và dấu phẩy: đừng tự gộp

Ví dụ:

~~~http
Example-Feature: preview
Example-Feature: stable
~~~

Nếu field được định nghĩa là **đơn trị**, hai dòng có thể tạo giá trị mâu thuẫn. Một proxy hoặc framework không nên tự nối thành `preview, stable` rồi chọn một giá trị theo ý thích.

Ngược lại, một field **được định nghĩa là danh sách** có thể cho phép nhiều giá trị theo cú pháp và quy tắc lặp được đặc tả. Cách ghép thường phải giữ thứ tự và ngữ nghĩa của phần tử.

**Không phải mọi field đều là comma-separated list**. `Set-Cookie` là ví dụ quan trọng không được gộp bằng dấu phẩy; `Expires=Wed, ...` có dấu phẩy bên trong ngày. Với extension mới, người thiết kế **phải ghi rõ có cho phép kết hợp field lines không**.

### 6.3. Đừng đặt cú pháp CSV hoặc JSON tùy tiện vào header

Một trường như:

~~~http
Example-Options: mode=fast,retries=3,labels="a,b"
~~~

sẽ cần parser hiểu quote, escape, dấu phẩy, khoảng trắng và kiểu dữ liệu. Nếu mỗi client tự dùng `split(",")`, dữ liệu `labels="a,b"` có thể bị cắt thành hai mảnh.

Nếu metadata có cấu trúc nhưng vẫn phù hợp đặt trong field, hãy cân nhắc **Structured Field Values for HTTP (RFC 8941)** thay vì sáng tạo cú pháp không có parser chung. Nếu dữ liệu là đối tượng nghiệp vụ lớn và phức tạp, thường nên đặt trong **body** với media type phù hợp.

## 7. Structured Fields: một cách thiết kế cú pháp mở rộng có thể kiểm chứng

RFC 8941 định nghĩa những kiểu giá trị có cấu trúc như **Item**, **List** và **Dictionary**, với cú pháp nhất quán cho token, string, number, boolean và parameter.

Giả sử hợp đồng mới muốn biểu diễn hai cờ khả năng:

~~~http
Example-Features: export=?1, preview=?0
~~~

Đây là **ví dụ field chưa đăng ký** nhưng value được thiết kế theo dạng **Structured Field Dictionary**:

- Khóa `export` có boolean `?1` (true).
- Khóa `preview` có boolean `?0` (false).
- Các khóa, giá trị và thứ tự cần được xử lý theo quy tắc Structured Fields và đặc tả của field.

Điều này hữu ích hơn việc để mỗi service tự quyết `true`, `TRUE`, `1`, `yes` hay `on` có phải cùng nghĩa không.

### 7.1. Structured Fields không tự quyết định nghiệp vụ

Ngay cả với RFC 8941, hợp đồng vẫn cần trả lời:

- `export=?1` là **yêu cầu** hay chỉ là **ưu tiên**?
- Nếu server không hỗ trợ `export` thì bỏ qua, trả lỗi hay dùng fallback?
- Có thể thêm khóa mới mà client cũ không bị hỏng không?
- Giá trị có được ảnh hưởng cache key không?
- Dictionary có thể xuất hiện nhiều field lines không và xử lý duplicate keys thế nào theo parser/đặc tả?
- Những giới hạn kích thước và bảo mật nào áp dụng?

**Structured Fields là chuẩn cú pháp, không phải tự động có chuẩn ngữ nghĩa.** Việc chọn một cú pháp machine-readable rõ ràng làm giảm khả năng parser khác nhau nhưng không miễn trách nhiệm tài liệu hóa.

### 7.2. Không tự biến mọi field chuẩn thành Structured Fields

`Set-Cookie`, `Date`, `Authorization` và nhiều field HTTP cũ có cú pháp riêng. Không được dùng RFC 8941 parser lên chúng chỉ vì muốn thống nhất. Structured Fields phù hợp cho **field được định nghĩa theo cú pháp đó**, không phải công cụ thay thế parser của mọi trường sẵn có.

## 8. Tương thích: trường chưa biết không nên làm hỏng chức năng cốt lõi

HTTP là giao thức có khả năng mở rộng, nhưng **bên nhận không thể tự hiểu ý nghĩa của một tên chưa từng được đặc tả cho mình**.

### 8.1. Trường tùy chọn với fallback an toàn

Client:

~~~http
GET /reports/42 HTTP/1.1
Host: api.example
Accept: application/json
Example-Feature: preview

~~~

Server cũ không biết `Example-Feature`. Nếu thiết kế feature này **tùy chọn**, server vẫn có thể trả dạng stable mặc định:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private
~~~

Client mới phải đọc **response thực tế** và không giả định preview đã được áp dụng chỉ vì đã gửi yêu cầu. Có thể dùng body có `mode` thực tế, hoặc một field response được định nghĩa rõ, ví dụ:

~~~http
Example-Feature-Applied: stable
~~~

Đây cũng là tên minh họa, **không phải field HTTP chuẩn**. Nó phải có hợp đồng riêng và không thay `Content-Type` khi media type thực sự khác.

### 8.2. Khi nào không được âm thầm fallback?

Giả sử client dùng:

~~~http
Example-Require-Signed-Result: true
~~~

và sẽ thanh toán hoặc ra quyết định bảo mật khi nhận response. Nếu server cũ bỏ qua field rồi trả một kết quả **không được ký**, client không thể coi response là hợp lệ.

Một yêu cầu bắt buộc cần có **cơ chế phát hiện rõ**, ví dụ:

- Thương lượng capability trước bằng endpoint hoặc phiên bản hợp đồng được hỗ trợ.
- Dùng media type/version hoặc protocol extension với quy tắc “must understand” rõ ràng.
- Kiểm chứng trực tiếp chữ ký/tính chất bắt buộc trong response, thay vì chỉ dựa vào việc request chứa một header.
- Không tiếp tục thao tác nhạy cảm khi điều kiện bắt buộc chưa được thỏa mãn.

**HTTP không tự có cơ chế tổng quát “server bắt buộc hiểu mọi custom header”.** Vì vậy thiết kế một yêu cầu bảo mật bắt buộc thành một field tùy chọn chỉ được gửi đi mà không có bước xác nhận là lỗi giao thức ứng dụng.

### 8.3. Hỗ trợ mở rộng nên có hai chiều

Một pattern hữu ích:

~~~text
Client:
  Gửi preference/capability request.
  Không đoán kết quả trước khi nhận response.

Server:
  Áp dụng nếu hỗ trợ và được phép.
  Trả metadata hoặc status/body xác nhận kết quả khi cần.

Client:
  Đối chiếu kết quả với yêu cầu bắt buộc/tùy chọn.
  Có fallback hoặc lỗi rõ ràng.
~~~

Không cần tạo field response mới cho mọi preference nếu body hoặc status chuẩn đã đủ nêu kết quả. Mục đích là **tránh phụ thuộc ngầm vào việc một field đã được hiểu**.

## 9. Dùng cơ chế chuẩn `Prefer` thay vì phát minh flag theo thói quen

RFC 7240 định nghĩa request field `Prefer` cho client biểu đạt **ưu tiên về cách server xử lý request**. Ví dụ:

~~~http
POST /jobs HTTP/1.1
Host: api.example
Prefer: respond-async
Content-Type: application/json
Content-Length: 2

{}
~~~

`respond-async` là preference có ngữ nghĩa đã được định nghĩa; nó không bắt buộc server luôn xử lý bất đồng bộ. Một server có hỗ trợ và chọn đáp ứng có thể trả:

~~~http
HTTP/1.1 202 Accepted
Preference-Applied: respond-async
Location: /jobs/42
Content-Length: 0

~~~

Đoạn này minh họa hợp đồng API bất đồng bộ: `Location: /jobs/42` là địa chỉ theo **thiết kế riêng của API** để xem trạng thái công việc, **không phải lệnh redirect tự động do `202`**. `Preference-Applied` cho client biết preference nào được áp dụng, nhưng vẫn phải xét status, response body và hợp đồng endpoint.

Một ví dụ preference khác:

~~~http
Prefer: return=minimal
~~~

Khi phù hợp, client nói muốn response có ít nội dung hơn. Server có thể hỗ trợ hoặc không hỗ trợ và phải xử lý theo ngữ nghĩa của RFC và chính sách ứng dụng.

### 9.1. Khi nào Prefer không đủ?

Nếu một yêu cầu đòi hỏi **bảo đảm nghiệp vụ** — ví dụ một giao dịch bắt buộc xử lý với isolation level nhất định — không nên nhét tùy chọn ấy vào `Prefer` rồi tin rằng server đã cam kết. Preference có nghĩa khác requirement. Hãy dùng hợp đồng API và bước xác nhận rõ.

Nếu một trường mới có chức năng khác hẳn, thiết kế extension riêng có thể hợp lý. Mục tiêu không phải “cấm custom header”, mà là **tránh trùng một cơ chế đã được chuẩn hóa**.

## 10. Proxy và gateway: trường mở rộng đi qua nhiều hop thế nào?

### 10.1. Unknown field không mặc định là hop-by-hop

Request đến proxy:

~~~http
GET /reports HTTP/1.1
Host: api.example
Example-Feature: preview
Accept: application/json

~~~

Một HTTP/1.1 intermediary không được mặc định loại `Example-Feature` chỉ vì chưa biết tên. Theo nghĩa chung của HTTP forwarding, **các field không được nhận diện không tự động trở thành connection-specific**. Dĩ nhiên, proxy có thể thực hiện một chính sách filter đã được cấu hình, giới hạn bảo mật hoặc protocol gateway với hợp đồng rõ ràng; ứng dụng không nên thiết kế chức năng quan trọng mà không kiểm thử chuỗi proxy thực tế.

### 10.2. Quy tắc `Connection` không phải cách khai báo extension end-to-end

~~~http
GET /reports HTTP/1.1
Host: api.example
Connection: Example-Feature
Example-Feature: preview

~~~

Đây là cấu hình không phù hợp nếu `Example-Feature` được thiết kế cho origin và có ngữ nghĩa qua nhiều hop. `Connection` nêu tên field dành riêng cho hop hiện tại: intermediary xử lý nó theo quy tắc HTTP/1.1 và loại khi chuyển tiếp.

**Đừng đưa trường end-to-end vào danh sách `Connection` chỉ để “đăng ký” hay “kích hoạt” extension.** Điều đó có thể khiến field **không đến được nơi cần xử lý**.

### 10.3. Header riêng của một hop phải được quy định đúng

Có lúc proxy thực sự cần metadata dùng **chỉ với upstream kế tiếp** hoặc chỉ từ client đến edge. Khi đó, phải quy định rõ nơi field được sinh, kiểm chứng và loại bỏ. Không mặc định `X-` thể hiện phạm vi này.

Với HTTP/1.1, `Connection` là cơ chế khai báo các trường connection-specific ở hop nhận; khi chuyển sang HTTP/2/3, không được phát sinh `Connection`. Nhiều cơ chế nội bộ nên được thực hiện thông qua cấu hình, kết nối tin cậy, tracing hoặc giao thức giữa service thay vì một field công khai do bất kỳ client nào cũng có thể giả mạo.

### 10.4. Đừng sao chép riêng header mà quên framing

Gateway chuyển HTTP/1.1 → HTTP/2 có thể giữ trường mở rộng như `Example-Feature` nếu hợp lệ và được phép, nhưng phải:

1. Bỏ `Connection`, `Keep-Alive`, `Transfer-Encoding` kiểu HTTP/1.1 khi chuyển sang H2.
2. Chuyển request target và authority sang pseudo-header phù hợp.
3. Parse `Transfer-Encoding: chunked` ở H1, rồi gửi byte content qua DATA frames của H2.
4. Giữ hoặc cập nhật representation metadata như `Content-Type`, `Content-Encoding`, `Content-Length` theo thực tế.
5. Kiểm soát các trường chứa credentials hoặc metadata nhạy cảm.

**Một field tùy biến không thể thay thế quy tắc message framing.** Sự có mặt của header mở rộng không cho phép recipient bỏ qua mâu thuẫn `Content-Length`/`Transfer-Encoding`.

## 11. Cache và `Vary`: trường mới có thể tạo biến thể response

Giả sử cùng URL có hai biểu diễn:

~~~http
GET /reports/42 HTTP/1.1
Host: api.example
Example-Feature: preview

~~~

Server trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Example-Feature
Cache-Control: public, max-age=60
~~~

Nếu việc chọn response thực sự phụ thuộc vào `Example-Feature`, `Vary` giúp cache biết phải xét giá trị request field này khi quyết định tái sử dụng response. Nếu thiếu `Vary`, shared cache có thể phục vụ nhầm bản preview cho request stable hoặc ngược lại.

### 11.1. Khi nào không nên thêm Vary?

**Không cần máy móc đưa mọi custom header vào `Vary`.** Nếu `Example-Request-ID` chỉ phục vụ tracing, không làm thay đổi biểu diễn được chọn, thường không nên dùng:

~~~http
Vary: Example-Request-ID
~~~

Vì mỗi request có ID khác nhau, cache reuse có thể giảm mạnh, dù nội dung thực chất giống nhau.

Ngược lại, nếu field tùy biến ảnh hưởng status, lựa chọn media type, ngôn ngữ, encoding hoặc byte của biểu diễn có thể cache, phải đánh giá `Vary` hoặc chính sách cache khác theo ngữ nghĩa RFC 9111.

### 11.2. Trường chứa thông tin cá nhân và cache

Một anti-pattern nguy hiểm:

~~~http
GET /account HTTP/1.1
Host: api.example
Example-User-ID: 42

~~~

Server trả dữ liệu tài khoản chỉ vì tin `Example-User-ID`. Vấn đề không chỉ là cache key. **Client có thể tự khai báo bất kỳ ID nào**, nên việc cấp quyền dựa trên header đó là sai về bảo mật.

Giải pháp:

- Xác thực principal qua cơ chế có kiểm chứng.
- Ủy quyền cho từng tài nguyên hoặc tenant.
- Với response cá nhân nhạy cảm, sử dụng `Cache-Control: private` hoặc `no-store` theo yêu cầu.
- Không dùng `Vary: Example-User-ID` như một phương án thay thế authentication.

### 11.3. Tương tác với cache và extension dùng để thử nghiệm

Nếu một API đang chuyển từ tên `X-Example-Mode` sang `Example-Mode`, một số response có thể `Vary` theo tên cũ, một số theo tên mới. Hai cache key đó không tự tương đương. Trong giai đoạn migration cần **kiểm tra cả chính sách chọn biến thể lẫn Vary**; tránh cơ chế chọn giá trị theo một tên nhưng Vary theo tên còn lại.

## 12. Browser và CORS: custom request header có thể tạo preflight

Trong trình duyệt, một request cross-origin dùng custom header có thể cần **CORS preflight** trước khi request chính được gửi.

Ví dụ:

~~~javascript
const response = await fetch("https://api.example/reports/42", {
  method: "GET",
  headers: {
    "Accept": "application/json",
    "Example-Feature": "preview"
  }
});
console.log(response.status);
~~~

`Accept` với giá trị phù hợp thường thuộc nhóm request header CORS-safelisted. `Example-Feature` **không phải** một safelisted request header, nên browser có thể gửi `OPTIONS` preflight khi đây là cross-origin fetch.

Preflight minh họa:

~~~http
OPTIONS /reports/42 HTTP/1.1
Host: api.example
Origin: https://app.example
Access-Control-Request-Method: GET
Access-Control-Request-Headers: example-feature

~~~

Một response cho phép origin và request header đó có thể chứa:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: Example-Feature
Vary: Origin

~~~

Đây là các field minh họa cho một **policy CORS** cụ thể. Browser còn áp dụng các quy tắc khác về credentials, cache preflight và bảo mật; không mặc định tất cả server phải trả đúng ví dụ này.

### 12.1. CORS không phải authentication

Cho phép `Example-Feature` trong `Access-Control-Allow-Headers` **không xác thực** client hoặc giá trị `preview`. Các HTTP clients không phải trình duyệt có thể không thực thi CORS, nên server phải kiểm tra dữ liệu và quyền truy cập độc lập.

### 12.2. Custom header có thể làm tăng chi phí mạng

Thêm một custom header vào mọi request từ web app có thể khiến các request cross-origin trước đây đơn giản trở thành request cần preflight, tăng độ trễ và tải hạ tầng. Trước khi thêm, hỏi:

- Nó có thực sự cần được gửi cho **mọi endpoint**?
- Có thể dùng chuẩn `Accept`, `Prefer` hoặc dữ liệu URL/body thay thế không?
- Request có đi cross-origin không và có cần credentials mode riêng không?
- Header có làm tăng cardinality của cache key hoặc log không?

**Không nên tạo một header chỉ để “đánh dấu mọi fetch từ ứng dụng”** khi nó không phục vụ tính năng quan trọng.

## 13. Ranh giới tin cậy, dữ liệu nhạy cảm và header injection

Mọi field do bên ngoài gửi tới server phải được xem là **dữ liệu không tin cậy** cho đến khi có cơ chế xác thực phù hợp. Tên field “trông như metadata nội bộ” không làm nó đáng tin.

### 13.1. Không lấy custom header làm danh tính

~~~http
GET /admin HTTP/1.1
Host: api.example
Example-Role: administrator

~~~

Nếu server cấp quyền admin chỉ vì giá trị `Example-Role` thì attacker có thể tự gửi field này. Tương tự, một header `X-Internal-Request: true` không chứng minh request đến từ mạng nội bộ.

Nếu API gateway xác thực và muốn truyền principal tới backend:

1. Chỉ tin metadata danh tính qua **kênh giữa các thành phần được ủy quyền**.
2. Edge phải loại/ghi đè các header giả mạo cùng tên từ phía client.
3. Backend kiểm tra kết nối/nguồn proxy đáng tin và áp dụng authorization cho resource.
4. Không dựa vào một tên field không thể kiểm chứng thay cho token, mTLS, session hoặc cơ chế xác thực thích hợp.

### 13.2. Không chứa secrets trong field dễ bị log

Header có thể xuất hiện trong proxy logs, tracing, APM, error reports và browser developer tools. Đừng đặt password, access token hoặc dữ liệu cá nhân vào `Example-Request-ID`, `Example-Debug-Context` hay field telemetry chỉ vì “nó không phải Authorization”.

Nếu thực sự cần credentials, hãy dùng cơ chế bảo mật được định nghĩa, che giá trị trong log, giới hạn thời gian sống và phạm vi truy cập. Với correlation ID, dùng định danh ngẫu nhiên không nhúng PII hoặc secret.

### 13.3. Giá trị header không được chứa CR/LF tùy tiện

Một cách ghép chuỗi nguy hiểm về mặt thiết kế:

~~~text
headerLine = "Example-Note: " + userInput + "\r\n"
~~~

Nếu `userInput` chứa CR/LF không được kiểm tra, các thành phần HTTP lỗi thời có thể hiểu thành dòng header mới hoặc làm hỏng ranh giới message. Đây là vấn đề **HTTP response splitting/header injection**.

Cách giảm thiểu:

- Sử dụng HTTP library có API thêm field và kiểm tra cú pháp.
- Kiểm tra giá trị theo **grammar và giới hạn độ dài** của field.
- Không tự tạo raw HTTP message từ chuỗi người dùng.
- Không sinh field line gấp dòng kiểu cũ (**obs-fold**); các giao thức hiện đại không cho phép tùy tiện tạo dạng đó.
- Không phản chiếu giá trị không tin cậy vào `Location`, `Set-Cookie`, `Content-Disposition` hoặc field nhạy cảm khi chưa kiểm tra/canonicalize.

### 13.4. Kích thước và số lượng field

Một field tùy biến chứa danh sách hàng nghìn giá trị có thể làm request bị từ chối ở CDN hoặc proxy trước khi tới ứng dụng. HTTP không đặt **một giới hạn byte chung bắt buộc cho mọi triển khai**; các phần mềm và cấu hình có giới hạn khác nhau.

Client phải chuẩn bị xử lý `431 Request Header Fields Too Large` khi phù hợp. Server cũng cần giới hạn:

- Tổng kích thước header section.
- Độ dài mỗi tên/giá trị và số trường.
- Kích thước sau khi giải mã/parse giá trị có cấu trúc.
- Chi phí log, tracing, kiểm tra chữ ký và lưu cache key.

Nếu dữ liệu cần truyền lớn, **body** thường phù hợp hơn.

## 14. Java 11+: thêm custom field và xử lý fallback rõ ràng

Ví dụ Java dưới đây tạo request trong bộ nhớ và mô phỏng hai response: server mới có metadata xác nhận tính năng, server cũ không có field đó. **Không có cuộc gọi mạng nào được thực hiện.**

~~~java
import java.net.URI;
import java.net.http.HttpHeaders;
import java.net.http.HttpRequest;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public class ExtensionFieldDemo {
    // Tập giá trị minh họa được hợp đồng API này hỗ trợ.
    private static final Set<String> MODES = Set.of("stable", "preview");

    static String appliedMode(HttpHeaders headers) {
        List<String> values =
            headers.allValues("Example-Feature-Applied");

        // Thiếu field = server chưa xác nhận tính năng.
        if (values.isEmpty()) {
            return "stable";
        }
        // Field ví dụ được định nghĩa là đơn trị: reject duplicate.
        if (values.size() != 1) {
            throw new IllegalArgumentException("Duplicate mode field");
        }

        String mode = values.get(0).trim().toLowerCase(Locale.ROOT);
        if (!MODES.contains(mode)) {
            throw new IllegalArgumentException("Unknown applied mode");
        }
        return mode;
    }

    public static void main(String[] args) {
        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://api.example/reports/42"))
            .header("Accept", "application/json")
            .header("Example-Feature", "preview")
            .GET()
            .build();

        System.out.println(request.headers()
            .firstValue("example-feature").orElse("(missing)"));

        HttpHeaders newServer = HttpHeaders.of(
            Map.of(
                "Content-Type", List.of("application/json"),
                "Example-Feature-Applied", List.of("preview"),
                "Vary", List.of("Example-Feature")
            ),
            (name, value) -> true
        );
        HttpHeaders oldServer = HttpHeaders.of(
            Map.of("Content-Type", List.of("application/json")),
            (name, value) -> true
        );

        System.out.println(appliedMode(newServer)); // preview
        System.out.println(appliedMode(oldServer)); // stable
    }
}
~~~

Lưu ý khi triển khai thật:

1. `Example-Feature` và `Example-Feature-Applied` **chỉ là field minh họa theo hợp đồng**; chương trình không chứng minh server thật hỗ trợ chúng.
2. Hàm `appliedMode` cho thấy cách **không mặc định server đã hiểu request field**. Với một yêu cầu bắt buộc, bạn phải **từ chối** khi thiếu xác nhận, thay vì fallback `stable`.
3. `allValues` được dùng để kiểm tra field lặp; `firstValue` có thể che đi sự mâu thuẫn nếu hợp đồng là đơn trị.
4. Việc chuẩn hóa `toLowerCase(Locale.ROOT)` chỉ đúng **vì hợp đồng minh họa định nghĩa mode token không phân biệt hoa–thường**. Không áp dụng quy tắc này lên Bearer token, `ETag`, chữ ký hoặc mọi header value khác.
5. `HttpHeaders.of` không parse raw HTTP wire data, không kiểm tra CORS, cache, proxy, trust hay quyền truy cập.
6. Với HTTP client thực, hãy dùng API chuẩn để tạo headers và kiểm thử hành vi redirect, proxy, giới hạn kích thước và phiên bản HTTP. Đừng tự đặt các field bị cấm như `Connection` trên HTTP/2/3.

### 14.1. Viết test tương thích cho field mở rộng

Một test matrix tối thiểu nên có:

| Test | Kỳ vọng |
|---|---|
| Không gửi extension | Hành vi mặc định đúng và nhất quán |
| Gửi giá trị được hỗ trợ | Server thực hiện hoặc phản hồi xác nhận theo contract |
| Giá trị unknown | Fallback hoặc lỗi có chủ đích theo đặc tả |
| Giá trị rỗng | Không bị nhầm với absent |
| Gửi hai field line mâu thuẫn | Không chọn tùy tiện một giá trị |
| Viết tên field khác hoa–thường | Vẫn tra cứu là cùng một field name |
| HTTP/2/3 | Field name lowercase, không gắn connection-specific headers |
| Qua reverse proxy/CDN | Không biến mất, trùng hoặc thay đổi ngữ nghĩa trái contract |
| Cross-origin browser | Preflight/CORS xử lý đúng |
| Response cacheable theo extension | `Vary` và cache policy cho đúng biến thể |
| Giá trị CR/LF hoặc quá dài | Từ chối an toàn, không chèn vào log/message |

**Chỉ cần test trực tiếp client ↔ origin chưa đủ** nếu luồng sản xuất có CDN, gateway hoặc các hop khác.

## 15. Chuyển đổi tên cũ và tránh phụ thuộc lâu dài

Giả sử phiên bản cũ đang dùng:

~~~http
X-Example-Mode: preview
~~~

Bạn muốn chuyển dần sang:

~~~http
Example-Mode: preview
~~~

Một kế hoạch migration ít rủi ro nên:

1. **Định nghĩa một semantic contract duy nhất** cho cả hai tên trong giai đoạn chuyển tiếp.
2. **Triển khai khả năng đọc tên mới ở server trước**, đồng thời vẫn nhận tên cũ ở những nơi cần hỗ trợ.
3. **Quy định ưu tiên hoặc từ chối xung đột** nếu request chứa hai tên với giá trị khác nhau. Không gộp chúng mù quáng.
4. **Cập nhật cache/Vary và proxy allowlist** khi các tên có ảnh hưởng tới lựa chọn biểu diễn.
5. **Triển khai client gửi tên mới**, có fallback có kiểm soát nếu hợp đồng cho phép.
6. **Theo dõi tỷ lệ sử dụng tên cũ** qua telemetry đã giảm dữ liệu nhạy cảm.
7. **Thông báo deprecation và thời hạn hỗ trợ** rõ ràng; chỉ loại tên cũ khi đã đánh giá tác động.

### 15.1. Nếu cả hai tên cùng xuất hiện

~~~http
X-Example-Mode: stable
Example-Mode: preview
~~~

Đây là **hai tên field khác nhau**, không phải hai cách viết hoa–thường của cùng tên. Vì thế, parser mặc định không thể biết chúng đại diện cùng tính năng. Chính **hợp đồng migration** mới xác định cách xử lý; một lựa chọn bảo thủ là từ chối request có giá trị mâu thuẫn để tránh client/proxy/server đưa ra quyết định khác nhau.

### 15.2. Feature flag không nhất thiết phải là public API

Không nên đưa toàn bộ hệ thống feature flag nội bộ ra HTTP header công khai. Nếu một thuật toán mới chỉ là thay đổi triển khai mà không ảnh hưởng hợp đồng response, hãy thực hiện nó phía server bằng cấu hình, rollout hoặc experimentation infrastructure.

Một field công khai chỉ nên xuất hiện khi client thực sự **cần khai báo, lựa chọn hoặc biết kết quả** theo hợp đồng. Càng ít surface phải tương thích dài hạn, hệ thống càng dễ phát triển.

### 15.3. Dấu hiệu đã tạo phụ thuộc không cần thiết

- Client mới luôn gửi `Example-Feature` cho mọi URL, kể cả endpoint không dùng nó.
- Server không có giá trị mặc định hợp lý và trả lỗi chỉ vì một flag debugging tùy chọn bị thiếu.
- Một proxy bị coi là “bắt buộc” do chỉ proxy đó biết bổ sung custom header.
- Hệ thống dùng nhiều tên `X-...` khác nhau cho cùng correlation ID.
- Một custom field chứa cả authentication, tenant, timeout và response format trong chuỗi không có schema.
- Client giả định feature được áp dụng chỉ vì request đã gửi header, không kiểm tra response.
- Cache phục vụ sai biến thể do không xử lý `Vary`.

Những dấu hiệu này cho thấy cần **đơn giản hóa contract và xác định đúng ranh giới trách nhiệm**.

## 16. Bài tập tình huống có lời giải

### Bài A — Có nên đặt X- cho field mới?

Nhóm API đang thiết kế một field thử nghiệm `X-Example-Feature` và dự định đổi thành `Example-Feature` khi ra mắt.

**Hỏi:** Có nhất thiết phải bắt đầu bằng `X-` để “đúng HTTP” không?

**Lời giải:** Không. RFC 6648 khuyến nghị tránh tạo tiền tố `X-` cho tên mới vì dễ gây migration/compatibility debt. Chọn một tên rõ, đủ riêng biệt và có hợp đồng ngay từ đầu; không mặc định sẽ đổi tên khi feature ổn định.

### Bài B — Unknown custom header có làm HTTP sai không?

~~~http
GET /reports HTTP/1.1
Host: api.example
Example-Feature: preview

~~~

**Hỏi:** Server cũ không biết field này có bắt buộc trả lỗi không?

**Lời giải:** Không theo một quy tắc HTTP tổng quát. Với extension tùy chọn, server có thể bỏ qua và dùng hành vi mặc định. Nhưng nếu hợp đồng API bắt buộc phải hiểu giá trị để bảo toàn an toàn/nghiệp vụ, cần cơ chế nhận biết và phản hồi lỗi/xác nhận rõ.

### Bài C — Header name khác hoa–thường

~~~http
Example-Feature: preview
example-feature: stable
~~~

**Hỏi:** Đây là hai field khác tên hay hai field line của cùng tên?

**Lời giải:** Cùng một **field name**; tên HTTP không phân biệt hoa–thường. Nếu contract định nghĩa đơn trị, đây là trường hợp lặp/mâu thuẫn cần xử lý theo quy tắc đã công bố, không coi là hai tính năng.

### Bài D — Mất extension sau proxy

Request:

~~~http
Connection: Example-Feature
Example-Feature: preview
~~~

**Hỏi:** Vì sao origin không nhận được `Example-Feature`?

**Lời giải:** Trong HTTP/1.1, tên trong `Connection` được đánh dấu là field riêng của hop nhận và intermediary phải loại trước khi forward. Không đưa field dành cho origin vào `Connection` để “kích hoạt” tính năng.

### Bài E — Unknown field qua HTTP/2

Một client H2 gửi:

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /reports
example-feature: preview
~~~

**Hỏi:** Tên field mở rộng có cần thêm dấu `:` ở đầu không?

**Lời giải:** Không. `example-feature` là HTTP field thường, còn các pseudo-header bắt đầu bằng `:` chỉ có những tên được giao thức định nghĩa. Client không được tự phát minh `:example-feature`.

### Bài F — CORS preflight bất ngờ

Browser gọi API cross-origin bằng `GET`, sau đó nhóm frontend thêm `Example-Feature: preview` và thấy một request `OPTIONS` xuất hiện.

**Hỏi:** Đây có chắc là lỗi proxy không?

**Lời giải:** Không. Custom request header không thuộc CORS-safelisted request headers có thể khiến browser thực hiện preflight. Cấu hình CORS của server phải cho phép origin, method và header phù hợp; không xem CORS là authentication.

### Bài G — Cache sai biến thể

Server trả hai body khác nhau tùy `Example-Feature` nhưng response cacheable không có `Vary`.

**Hỏi:** Điều gì có thể xảy ra?

**Lời giải:** Cache có thể tái sử dụng response preview cho request stable hoặc ngược lại. Nếu field ảnh hưởng lựa chọn biểu diễn, cần đánh giá `Vary: Example-Feature` và cache policy phù hợp.

### Bài H — Trace ID có cần nằm trong Vary?

~~~http
Example-Request-ID: 8f2c...
~~~

**Hỏi:** Nếu ID chỉ dùng tương quan log, có nên thêm `Vary: Example-Request-ID`?

**Lời giải:** Thường **không**. ID thay đổi mỗi request sẽ làm giảm cache reuse mà không tương ứng với biến thể nội dung. Chỉ đưa request field vào `Vary` khi nó thực sự ảnh hưởng lựa chọn response theo ngữ nghĩa caching.

### Bài I — X-User-Role là admin

~~~http
X-User-Role: admin
~~~

**Hỏi:** Backend có thể cấp quyền admin chỉ vì giá trị này không?

**Lời giải:** Không. Client có thể tự gửi field. Nếu thông tin được proxy xác thực chuyển xuống, cần tin cậy kết nối/proxy và chống giả mạo field từ client; vẫn phải kiểm tra authorization với tài nguyên.

### Bài J — Hai tên trong migration

~~~http
X-Example-Mode: stable
Example-Mode: preview
~~~

**Hỏi:** Có nên lấy tên mới hoặc tên cũ theo thứ tự dòng xuất hiện không?

**Lời giải:** Không mặc định. Đây là hai tên khác nhau với giá trị mâu thuẫn. Contract migration phải định nghĩa ưu tiên/điều kiện lỗi; từ chối mâu thuẫn thường dễ dự đoán và an toàn hơn hành vi phụ thuộc thứ tự.

### Bài K — Structured Fields giải quyết gì?

~~~http
Example-Features: export=?1, preview=?0
~~~

**Hỏi:** RFC 8941 có quyết định `export` được kích hoạt ngay không?

**Lời giải:** Không. RFC 8941 định nghĩa cú pháp Dictionary và boolean; ngữ nghĩa `export`, cơ chế xác nhận, fallback, bảo mật và cache vẫn do hợp đồng field quyết định.

### Bài L — Header quá lớn

Client gửi một custom header chứa hàng nghìn mục dữ liệu, server trả `431 Request Header Fields Too Large`.

**Hỏi:** Có nên chia dữ liệu thành nhiều dòng header cùng tên rồi gửi lại?

**Lời giải:** Không phải cách khắc phục đáng tin. Tổng kích thước header vẫn có thể vượt giới hạn, việc lặp có thể vi phạm schema. Nên chuyển payload nghiệp vụ lớn vào **request body** và thiết kế kích thước/validation phù hợp.

### Bài M — Preference không phải requirement

~~~http
Prefer: respond-async
~~~

**Hỏi:** Client có thể tự kết luận server đã đưa công việc vào queue và chỉ trả `202` không?

**Lời giải:** Không. `Prefer` diễn đạt preference; server có thể không hỗ trợ hoặc không áp dụng. Client phải đọc status và metadata thực nhận. Nếu tính chất bất đồng bộ là bắt buộc, cần hợp đồng và xác nhận rõ.

### Bài N — Vắng field phản hồi xác nhận

Client gửi `Example-Feature: preview`, server trả `200` nhưng không có xác nhận mode áp dụng.

**Hỏi:** Client phải hiểu như thế nào?

**Lời giải:** Theo contract đã thiết kế. Với tính năng tùy chọn, client có thể dùng fallback và kiểm tra body; với yêu cầu bắt buộc, **không được giả định** đã kích hoạt, phải coi là chưa được xác nhận hoặc báo lỗi.

### Bài O — Extension và Content-Encoding

Server trả:

~~~http
Content-Type: application/json
Content-Encoding: gzip
Example-Feature-Applied: preview
~~~

**Hỏi:** Client có được parse JSON trực tiếp từ byte gzip chỉ vì biết mode preview?

**Lời giải:** Không. Custom header không thay đổi trình tự giải mã biểu diễn: cần đọc status/framing, giải mã `Content-Encoding`, rồi parse theo `Content-Type`. Extension bổ sung ngữ nghĩa ứng dụng chứ không thay thế HTTP.

### Bài P — Qua HTTP/2/3, có dùng Connection để chuyển extension?

**Hỏi:** Một gateway muốn bảo đảm `Example-Feature` đến origin H2 nên gửi `connection: example-feature` cùng field đó?

**Lời giải:** Không. `Connection` bị cấm trong HTTP/2 và HTTP/3. Việc giữ ngữ nghĩa extension phải dựa trên field hợp lệ và chính sách forwarding; không dùng tùy chọn kết nối HTTP/1.1 ở giao thức mới.

## 17. Checklist thiết kế và tài liệu tham khảo

Trước khi công bố một custom HTTP field, hãy trả lời đầy đủ:

1. **Có thực sự cần field mới không?** Đã xem `Accept`, `Prefer`, `Link`, `Location`, `Retry-After`, `Authorization`, body và URL chưa?
2. **Tên có ổn định không?** Đúng token grammar, không va chạm registry, không dựa vào tiền tố `X-` để biểu thị “thử nghiệm”?
3. **Ngữ nghĩa rõ không?** Bên gửi/nhận, chiều request/response, endpoint áp dụng, giá trị hợp lệ, kiểu dữ liệu?
4. **Giá trị thiếu/rỗng/unknown/trùng** được xử lý thế nào? Có an toàn nếu receiver cũ bỏ qua không?
5. **Có cần xác nhận hỗ trợ?** Preference tùy chọn hay requirement bắt buộc, response có báo feature thực dùng không?
6. **Parser có chuẩn không?** Nếu phù hợp đã cân nhắc Structured Fields; không tách mọi giá trị theo dấu phẩy?
7. **Qua proxy/gateway ổn không?** Không đưa end-to-end field vào `Connection`; tương thích H1/H2/H3 và framing?
8. **Có ảnh hưởng cache không?** `Vary`, cache key, `Cache-Control` và biến thể có nhất quán?
9. **Browser/CORS có thay đổi không?** Custom header có gây preflight và cần policy khác?
10. **Độ tin cậy thế nào?** Có thể bị client giả mạo, chứa PII/secrets, CR/LF, dữ liệu quá lớn không?
11. **Chiến lược nâng cấp là gì?** Hỗ trợ server cũ, dual-name migration, deprecation và telemetry?
12. **Đã kiểm thử qua đường đi thực tế chưa?** CDN, reverse proxy, cache, gateway, browser, Java client và các phiên bản HTTP?

**Điểm cốt lõi:** HTTP hỗ trợ mở rộng, nhưng một extension có giá trị chỉ khi các bên có **hợp đồng rõ, fallback đúng và ít phụ thuộc không cần thiết**. Hãy ưu tiên cơ chế chuẩn đã tồn tại; nếu cần trường riêng, định nghĩa cú pháp/semantics cẩn thận, xác thực ranh giới tin cậy, hỗ trợ cả client cũ và mới, đồng thời bảo toàn tính đúng đắn của request–response qua mọi intermediary.

### Nguồn tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): định nghĩa HTTP field, forwarding, message semantics và quy tắc đăng ký field names.
- [RFC 9110 — mục 5: Field Syntax and Semantics](https://www.rfc-editor.org/rfc/rfc9110.html#section-5): tên trường, giá trị, field lines và cú pháp.
- [RFC 9110 — mục 7.6: Message Forwarding](https://www.rfc-editor.org/rfc/rfc9110.html#section-7.6): trách nhiệm intermediary và `Connection`.
- [RFC 9110 — mục 16.3: Field Name Registration](https://www.rfc-editor.org/rfc/rfc9110.html#section-16.3): quy tắc đăng ký HTTP field name.
- [IANA HTTP Field Name Registry](https://www.iana.org/assignments/http-fields/http-fields.xhtml): tra cứu các tên field và tham chiếu đặc tả.
- [RFC 6648 — Deprecating the X- Prefix](https://www.rfc-editor.org/rfc/rfc6648.html): lý do nên tránh tạo tiền tố `X-` cho tên mở rộng mới.
- [RFC 8941 — Structured Field Values for HTTP](https://www.rfc-editor.org/rfc/rfc8941.html): cú pháp Item, List, Dictionary và parser tương ứng.
- [RFC 7240 — Prefer Header for HTTP](https://www.rfc-editor.org/rfc/rfc7240.html): cách client đưa ra preference và `Preference-Applied`.
- [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html): `Link` và các relation types.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Cache-Control`, `Vary`, cache key và sự an toàn của response.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585.html): `431 Request Header Fields Too Large`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html), [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html), [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): framing, giới hạn connection-specific fields và quy tắc truyền.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent` và `tracestate` cho tracing phân tán, không phải authentication.
