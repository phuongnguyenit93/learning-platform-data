# Request smuggling: nhận diện nguy cơ khi các tầng hiểu ranh giới khác nhau

## 1. Vấn đề nằm ở ranh giới thông điệp

Trong hành trình HTTP request-response, một request có thể đi từ client qua CDN, WAF, load balancer hoặc reverse proxy rồi mới tới ứng dụng. Mỗi tầng phải trả lời cùng một câu hỏi: **request hiện tại kết thúc ở byte nào và request tiếp theo bắt đầu ở đâu?** Nếu hai tầng trả lời khác nhau, dữ liệu mà tầng trước xem là phần thân của một request có thể bị tầng sau xem là phần mở đầu của request khác. Hiện tượng này được gọi là **HTTP request smuggling**, thường thuộc nhóm lỗi **HTTP desynchronization (desync)**.

Ví dụ, gateway cho rằng toàn bộ 6 byte thuộc body của request A, nhưng máy chủ phía sau chỉ đọc 5 byte. Byte còn lại vẫn nằm trên kết nối tới máy chủ và có thể ảnh hưởng cách máy chủ đọc các byte tiếp theo. Nguy cơ xuất hiện ở **sự bất đồng khi phân tích cùng một luồng byte**, chứ không phụ thuộc riêng vào một HTTP method, URL hoặc status code.

Sau bài này, bạn cần có khả năng:

- Giải thích cách `Content-Length`, `Transfer-Encoding` và ranh giới kết nối quyết định độ dài request HTTP/1.1.
- Phân biệt các nhóm bất đồng `CL.TE`, `TE.CL`, `TE.TE`, `CL.CL` và nguy cơ khi chuyển HTTP/2 hoặc HTTP/3 xuống HTTP/1.1.
- Đọc một tình huống có proxy và origin, chỉ ra phần byte mà hai tầng phân tích khác nhau.
- Nhận diện dấu hiệu qua cấu hình, log, kiểm thử an toàn; chọn cách chuẩn hóa và từ chối request mơ hồ.

## 2. Vì sao HTTP/1.1 đặc biệt nhạy cảm?

HTTP/1.1 truyền nhiều thông điệp nối tiếp trên cùng kết nối TCP. TCP chỉ cung cấp **luồng byte**, không tự đánh dấu đâu là ranh giới giữa hai HTTP request. HTTP phải tự xác định ranh giới ấy bằng cú pháp và các trường header.

Một request có cấu trúc khái quát:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: text/plain
Content-Length: 5

hello
```

Các dòng header kết thúc bởi `\r\n`; dòng trống `\r\n\r\n` đánh dấu **hết phần header**, chưa nhất thiết là hết thông điệp. Ở ví dụ trên, `Content-Length: 5` cho biết body có đúng **5 octet (byte)**: `hello`. Nếu body chứa ký tự UTF-8 nhiều byte, không được lấy số ký tự hiển thị để thay cho `Content-Length`.

HTTP/1.1 cũng có cách đóng khung body theo chunk:

```http
POST /events HTTP/1.1
Host: api.example.test
Transfer-Encoding: chunked

4
Wiki
0

```

Trong ví dụ hiển thị, mỗi lần xuống dòng của cú pháp HTTP thực tế được mã hóa bằng `\r\n`. Dòng `4` là kích thước chunk ở hệ thập lục phân; `Wiki` có 4 byte; chunk kích thước `0` kết thúc chuỗi chunk và được theo sau bởi phần trailer (nếu có) cùng dòng trống kết thúc. Cách đọc ranh giới ở đây dựa vào **cú pháp chunk**, không dựa vào một `Content-Length` cố định.

Với request HTTP/1.1 hợp lệ, các quy tắc quan trọng là:

| Tình huống | Cách xác định độ dài request | Lưu ý an toàn |
| --- | --- | --- |
| Có `Content-Length` hợp lệ, không có `Transfer-Encoding` | Đọc đúng số byte được khai báo | Giá trị phải là độ dài thập phân hợp lệ; kiểm soát giới hạn kích thước. |
| Có `Transfer-Encoding: chunked` hợp lệ | Phân tích từng chunk đến chunk `0`, trailer và kết thúc | Kiểm tra chặt cú pháp, thứ tự transfer coding và trailer. |
| Không có cả hai trường | Body của request có độ dài bằng `0` | Không suy diễn body từ method `POST` hay việc TCP vẫn còn byte. |
| Có cả `Content-Length` và `Transfer-Encoding` | Thông điệp có khả năng mơ hồ/nguy hiểm | Sender không được tạo tổ hợp này; lớp nhận nên từ chối request thay vì để các tầng tự chọn quy tắc khác nhau. |
| `Content-Length` lặp hoặc không nhất quán | Có nguy cơ các tầng chọn giá trị khác nhau | Áp dụng chính sách nghiêm ngặt, ưu tiên từ chối giá trị mơ hồ. |

Theo quy tắc HTTP/1.1, `Transfer-Encoding` có ưu tiên khi cả hai trường cùng xuất hiện; tuy nhiên sender **không được gửi** đồng thời hai trường. Một intermediary nếu vẫn chuyển tiếp thông điệp như vậy phải loại bỏ `Content-Length` trước khi forward. Trong hệ thống cần giảm nguy cơ smuggling, **từ chối request nhập nhằng ngay tại biên** là lựa chọn phòng thủ rõ ràng, dễ kiểm chứng hơn.

> **Phân biệt:** Header `Connection: close` ảnh hưởng việc tái sử dụng kết nối, nhưng không sửa một parser xác định sai độ dài thông điệp. Việc đóng kết nối có thể giảm một số kịch bản lan truyền sai lệch, song không thay cho kiểm tra framing.

## 3. Hai tầng hiểu khác nhau thì chuyện gì xảy ra?

Xét luồng điển hình:

```text
Client
  │  request HTTP
  ▼
CDN / WAF / reverse proxy  ── phân tích ranh giới lần 1
  │  gửi byte đến origin trên kết nối upstream có thể tái sử dụng
  ▼
Application server        ── phân tích ranh giới lần 2
  │
  ▼
Ứng dụng tạo HTTP response
```

Một chuỗi nhân quả có thể xảy ra:

1. Client gửi một request có cách biểu diễn độ dài không nhất quán hoặc không được các tầng kiểm tra giống nhau.
2. Frontend đọc request theo quy tắc A và chuyển tiếp dữ liệu tới backend.
3. Backend đọc cùng dữ liệu theo quy tắc B, kết thúc request tại byte khác frontend.
4. Byte còn dư hoặc byte bị đọc sang request kế tiếp làm luồng upstream mất đồng bộ.
5. Nếu kết nối tiếp tục được tái sử dụng, request/response tiếp theo có thể bị gán sai ngữ cảnh hoặc bị phân tích thành request ngoài dự kiến.

Điểm cần nhớ là **frontend không nhất thiết đã chấp nhận một request độc hại theo nghĩa nghiệp vụ**. Sự không nhất quán ở tầng framing có thể xuất hiện trước khi route, xác thực, kiểm soát truy cập hay logic ứng dụng hoạt động.

### Một phép đếm byte vô hại

Giả sử trong một mô hình parser thử nghiệm, frontend *chọn* `Content-Length` còn backend *chọn* `Transfer-Encoding`. Header thử nghiệm có hai trường mâu thuẫn:

```http
POST /demo HTTP/1.1
Host: lab.invalid
Content-Length: 6
Transfer-Encoding: chunked
```

Sau dòng trống kết thúc header, sáu byte của body được biểu diễn dưới dạng chuỗi escape: `0\r\n\r\nX`.

| Góc nhìn | Cách đọc body | Kết quả |
| --- | --- | --- |
| Frontend dùng `Content-Length: 6` | Đếm đủ 6 byte `0\r\n\r\nX` | Cho rằng request kết thúc sau `X`. |
| Backend dùng `chunked` | Đọc `0\r\n\r\n` gồm 5 byte | Cho rằng request kết thúc trước `X`; byte `X` còn lại trên luồng. |

Đây chỉ là **ví dụ minh họa phép phân tích byte**, không phải request HTTP hợp lệ để sử dụng với hệ thống thật. Một frontend được cấu hình phòng thủ đúng phải từ chối thông điệp chứa đồng thời `Content-Length` và `Transfer-Encoding`. Một byte `X` đơn lẻ cũng không tự tạo thành request hợp lệ; nguy cơ chỉ hình thành khi phần dư kết hợp với các byte phía sau, đường đi upstream và hành vi parser cụ thể.

## 4. Những nhóm bất đồng thường gặp

Tên `CL.TE` và `TE.CL` mô tả **thứ tự tầng quyết định framing**: vế trước là frontend; vế sau là backend. Chúng mô tả một kiểu sai lệch trong triển khai, không phải các biến thể HTTP hợp lệ.

| Nhóm | Frontend hiểu ranh giới theo | Backend hiểu ranh giới theo | Rủi ro chính |
| --- | --- | --- | --- |
| **CL.TE** | `Content-Length` | `Transfer-Encoding` | Backend kết thúc body sớm hoặc muộn hơn frontend. |
| **TE.CL** | `Transfer-Encoding` | `Content-Length` | Backend có thể coi byte mà frontend đã xử lý như thông điệp mới hoặc body chưa hoàn tất. |
| **TE.TE** | Một cách phân tích `Transfer-Encoding` | Cách phân tích khác của cùng trường | Khác biệt về nhận dạng coding, thứ tự, cú pháp hay chuẩn hóa header. |
| **CL.CL** | Một giá trị `Content-Length` | Giá trị `Content-Length` khác | Có thể xảy ra khi header bị lặp, có danh sách giá trị hoặc parser áp dụng quy tắc khác nhau. |
| **Chuyển giao thức** | HTTP/2 hoặc HTTP/3 có framing riêng | HTTP/1.1 sau khi gateway chuyển đổi | Lỗi chuyển đổi header/body có thể tái tạo thông điệp HTTP/1.1 mơ hồ. |

### Không chỉ là hai header khác nhau

Một số dấu hiệu đặc biệt cần xem xét khi audit luồng HTTP:

- **Header trùng lặp hoặc sai cú pháp:** hai dòng `Content-Length` bất đồng; tên trường có khoảng trắng trước dấu `:`; cách xử lý dòng gấp (obsolete line folding); cách gộp nhiều giá trị không giống nhau.
- **Giá trị `Transfer-Encoding` không được chuẩn hóa thống nhất:** tầng trước và tầng sau khác nhau trong việc chấp nhận transfer coding, dấu phân cách hoặc cú pháp bất thường.
- **Chunk và trailer không hợp lệ:** các tầng không cùng xác định chunk cuối hay điểm kết thúc trailer.
- **Khác biệt khi xử lý body theo route:** một server hoặc middleware bỏ qua body ở một endpoint trong khi proxy vẫn tin vào chiều dài khai báo.
- **Downgrade HTTP/2/HTTP/3:** gateway chuyển pseudo-header, header thường và DATA thành request HTTP/1.1 nhưng không kiểm tra/escape đầy đủ dữ liệu đầu vào.

Không nên kết luận chỉ từ việc thấy `Content-Length` hoặc `Transfer-Encoding`. Hai trường này tự thân là bình thường; **sự mơ hồ, cú pháp sai hoặc khác biệt giữa các parser** mới là yếu tố cần điều tra.

## 5. HTTP/2, HTTP/3 có giải quyết hoàn toàn vấn đề không?

HTTP/2 và HTTP/3 định nghĩa ranh giới thông điệp qua **frame/stream**, nên không cần chuỗi chunk của HTTP/1.1 để tìm điểm kết thúc body. Tuy nhiên, một request có thể đi qua nhiều phiên bản giao thức:

```text
Trình duyệt -- HTTP/2 --> Gateway -- HTTP/1.1 --> Origin
                              │
                              └─ chuyển header + DATA thành request-line,
                                 header và body HTTP/1.1
```

Nếu gateway chuyển đổi sai, thông điệp HTTP/1.1 kết quả vẫn có thể mơ hồ. Chẳng hạn, trong HTTP/2, `Content-Length` nếu hiện diện phải phù hợp với kích thước body thực tế; trường `TE` chỉ được dùng với giá trị `trailers`, không được dùng để yêu cầu `chunked` như HTTP/1.1. Một gateway không xác minh các quy tắc này trước khi chuyển đổi có thể tạo điều kiện cho parser phía sau hiểu khác ý định ban đầu.

Điều tương tự cần được xem xét khi gateway nhận HTTP/3 rồi giao tiếp với origin bằng HTTP/1.1. **Dùng HTTP/2/HTTP/3 ở phía client không đủ để khẳng định toàn chuỗi miễn nhiễm**; phải kiểm tra cả điểm chuyển giao thức, cách xây dựng request-line/header và framing ở upstream.

## 6. Tác động có thể xảy ra

Tác động cụ thể phụ thuộc topology, chính sách chia sẻ kết nối, khả năng kiểm soát byte và logic từng tầng:

- **Vượt qua kiểm soát ở lớp trước:** WAF hoặc proxy kiểm tra nội dung theo ranh giới A, trong khi ứng dụng xử lý theo ranh giới B.
- **Nhiễm bẩn request phía sau:** phần dư từ một thông điệp có thể tác động cách backend giải mã request tiếp theo.
- **Lệch ghép request-response:** trong một số kiến trúc, phản hồi của các request trên kết nối dùng chung có thể bị liên kết sai với client, dẫn tới rò rỉ dữ liệu hoặc sai chức năng.
- **Cache poisoning:** nếu frontend cache một response dưới khóa của request khác do lệch luồng, nội dung không mong muốn có thể được phân phối lại. Điều này **không tự động xảy ra** ở mọi hệ thống có cache.
- **Lỗi từ chối dịch vụ:** parser chờ thêm byte, timeout, đóng upstream connection hoặc sinh nhiều lỗi 400/502.

Request smuggling khác **HTTP response splitting**: response splitting thường liên quan việc tiêm ký tự phân cách vào dữ liệu response/header. Trong request smuggling, điểm cốt lõi là các thành phần **không đồng ý về ranh giới request**. Hai kiểu lỗi có thể tác động gần nhau nhưng cần phân tích và khắc phục riêng.

## 7. Nhận diện nguy cơ từ cấu hình và nhật ký

Phân tích cấu hình và luồng xử lý trước; không suy đoán chỉ từ một mã trạng thái hoặc một request lạ.

### Các câu hỏi khi rà soát kiến trúc

1. Client tới edge dùng HTTP/1.1, HTTP/2 hay HTTP/3? Edge tới origin dùng giao thức nào?
2. Có bao nhiêu tầng tự parse HTTP, thêm/xóa/chuẩn hóa header hoặc chuyển đổi phiên bản giao thức?
3. Request có được kiểm tra xung đột `Content-Length`/`Transfer-Encoding` **trước** WAF, routing và upstream forwarding không?
4. Các tầng có cùng quy tắc đối với trường trùng lặp, cú pháp sai, chunk, trailer và giới hạn kích thước không?
5. Upstream connection được dùng riêng cho từng request hay tái sử dụng cho nhiều request/client? Hệ thống ghi nhận được kết nối nào đã phục vụ request nào không?

### Tín hiệu cần đối chiếu

| Tín hiệu | Có thể gợi ý | Vì sao chưa đủ để kết luận |
| --- | --- | --- |
| Edge ghi một request nhưng origin ghi thêm lỗi parse trên cùng upstream connection | Hai tầng có thể kết thúc request tại vị trí khác nhau | Cũng có thể do truyền tải bị cắt, timeout hoặc client lỗi. |
| Có `400`, `502` hoặc đóng kết nối bất thường theo từng đợt | Một tầng từ chối framing hoặc tầng sau đọc dữ liệu không như dự kiến | Nhiều lỗi HTTP thông thường cũng có triệu chứng này. |
| Số byte body edge ghi nhận khác số byte origin đọc | Dấu hiệu đáng chú ý của lệch framing | Middleware có thể giải nén, biến đổi hoặc ghi log độ dài khác thời điểm. |
| Response bị gán nhầm request ID hoặc khác thứ tự mong đợi | Có thể có lệch trạng thái trên kết nối tái sử dụng | Cần loại trừ lỗi correlation, timeout, retry và multiplexing. |
| Header bất thường xuất hiện dày đặc | Có thể là lưu lượng thử parser | Header lỗi chưa chứng minh đã xảy ra smuggling. |

Ví dụ log **giả lập** sau có ích để hình dung cách đối chiếu hai phía:

```text
edge   upstream=conn-42 trace=A framing=content-length body_bytes=6
origin upstream=conn-42 trace=A framing=chunked        body_bytes=5
origin upstream=conn-42 event=unexpected_unparsed_byte
```

Trong thực tế, log của từng tầng có thể định nghĩa `body_bytes` khác nhau; cần biết nó đếm byte nhận trên dây, byte đã giải mã hay byte chuyển vào ứng dụng. Đừng ghi dữ liệu body nhạy cảm chỉ để điều tra. Nên có **request ID**, **upstream connection ID**, phiên bản HTTP ở từng chặng, quyết định framing, số byte sau khi chuẩn hóa và nguyên nhân từ chối. Với HTTP/2/HTTP/3, cần thêm stream ID khi thích hợp.

Một quy trình điều tra an toàn:

1. Vẽ sơ đồ các hop và xác định chính xác chặng có chuyển HTTP/2/3 sang HTTP/1.1.
2. Kiểm tra phiên bản, cấu hình parser và chính sách lọc header tại từng hop.
3. Đối chiếu cùng request/connection qua trace ID; phân biệt lỗi trên mạng với lỗi phân tích framing.
4. Tái hiện bằng **dữ liệu tổng hợp trong môi trường kiểm thử cô lập**; xác nhận mỗi tầng từ chối cùng một đầu vào không hợp lệ hoặc cùng xác định một ranh giới.
5. Sửa cấu hình/phiên bản và chạy lại bộ kiểm thử hồi quy trên toàn đường đi tới origin.

## 8. Phòng ngừa theo nguyên tắc một ranh giới duy nhất

Mục tiêu là: **mỗi request được chấp nhận phải có cùng một ranh giới ở mọi hop, hoặc bị từ chối trước khi chuyển tiếp**.

### Tại edge, proxy và gateway

- **Từ chối framing mơ hồ:** đặc biệt tổ hợp `Content-Length` + `Transfer-Encoding`, giá trị `Content-Length` bất hợp lệ hoặc không thống nhất, cú pháp `Transfer-Encoding`/chunk sai và header không tuân thủ chuẩn.
- **Chuẩn hóa có kiểm soát:** xác định một cách duy nhất để parse, sau đó khi cần chuyển tiếp phải tạo lại header framing phù hợp với body thực tế; không chuyền nguyên các trường có nguy cơ xung đột.
- **Không chấp nhận cách viết header ngoài quy tắc:** kiểm tra tên trường, khoảng trắng bất hợp lệ, byte điều khiển, dòng gấp cũ và trường trùng lặp theo chính sách nghiêm ngặt.
- **Xử lý downgrade đúng chuẩn:** xác minh pseudo-header, tên trường và body length của HTTP/2/3; không ghép giá trị header chưa kiểm tra thành cú pháp HTTP/1.1.
- **Cập nhật và kiểm thử tương thích giữa các tầng:** hai sản phẩm đều "đúng" riêng lẻ vẫn có thể phát sinh rủi ro khi cấu hình hoặc cách normalize khác nhau.

### Tại application server

- Dùng HTTP parser có bản vá, cấu hình chặt và đồng nhất với proxy ở phía trước.
- Không tự cắt body theo method/route trong khi lớp parser vẫn đang quản lý framing.
- Xử lý đầy đủ body được định nghĩa bởi parser hoặc từ chối request đúng cách; không để byte chưa đọc làm mất đồng bộ upstream connection.
- Giới hạn kích thước header, body, chunk, thời gian đọc và số lượng request trên kết nối để giảm ảnh hưởng của input lỗi.
- Duy trì trace IDs và lý do từ chối để phát hiện bất đồng giữa các hop.

### Phòng vệ nhiều lớp không thay thế sửa gốc

Giảm tái sử dụng kết nối upstream hoặc buộc đóng kết nối sau lỗi parse có thể hạn chế một số hậu quả. Tuy nhiên, các biện pháp đó **không chứng minh hai parser đã đồng ý về framing** và có thể ảnh hưởng hiệu năng. Tương tự, WAF chỉ kiểm tra đúng khi chính nó và origin thống nhất cách đọc request.

### Pseudocode của chính sách kiểm tra biên

Đây là mô hình để thiết kế validation, **không phải parser HTTP hoàn chỉnh**:

```text
parse_request(request, protocol):
    if protocol in {HTTP/2, HTTP/3}:
        validate_header_rules_and_stream_framing()
        validate_content_length_matches_body_if_present()
        validate_te_is_only_trailers_if_present()
        reject_if_malformed()
        return request_defined_by_stream

    headers = parse_http1_headers_strictly()
    reject_invalid_header_syntax_or_conflicting_duplicates(headers)

    if has(headers, "Content-Length") and has(headers, "Transfer-Encoding"):
        reject("ambiguous request framing")

    if has(headers, "Transfer-Encoding"):
        validate_supported_codings_and_final_chunked()
        return parse_chunks_and_trailers_strictly()

    if has(headers, "Content-Length"):
        n = parse_valid_single_nonnegative_decimal_length()
        return read_exactly_n_bytes(n)

    return empty_request_body
```

Parser thực còn phải tuân thủ nhiều quy tắc giao thức khác, ví dụ trailer, giới hạn bộ nhớ, timeout và việc diễn giải các trường chỉ hợp lệ ở từng phiên bản. Không tự triển khai HTTP parser production từ pseudocode này.

## 9. Kiểm thử hồi quy mà không cần tấn công hệ thống thật

Lập bài kiểm thử bằng các chuỗi byte tổng hợp đưa vào parser ở từng hop trong môi trường cô lập. Với mỗi trường hợp, yêu cầu một trong hai kết quả: **tất cả tầng từ chối nhất quán**, hoặc **tất cả tầng chấp nhận và thống nhất byte kết thúc request**.

| Trường hợp kiểm thử | Kết quả mong đợi |
| --- | --- |
| HTTP/1.1 có `Content-Length` hợp lệ, body đủ số byte | Chấp nhận và cùng xác định vị trí byte kết thúc. |
| HTTP/1.1 có `Transfer-Encoding: chunked` hợp lệ | Đọc đúng các chunk, trailer và ranh giới. |
| Đồng thời có `Content-Length` và `Transfer-Encoding` | Chính sách biên từ chối, không forward yêu cầu mơ hồ. |
| `Content-Length` lặp với các giá trị khác nhau | Từ chối. |
| `Content-Length` sai cú pháp, âm hoặc vượt giới hạn | Từ chối theo chính sách. |
| Chunk size/trailer sai định dạng hoặc transfer coding không hỗ trợ | Từ chối với kết nối ở trạng thái an toàn. |
| HTTP/2/3 có độ dài body không khớp `Content-Length` | Từ chối thông điệp sai. |
| HTTP/2/3 sử dụng `TE` không hợp lệ | Từ chối trước khi downgrade. |
| Request hợp lệ liên tiếp trên một upstream connection | Không có byte dư, không gán sai request/response. |

Đặc biệt cần chạy các ca trên **toàn chuỗi** (CDN → proxy → WAF → ứng dụng), vì kiểm tra riêng từng thư viện không đủ chứng minh các hop đồng thuận. Nếu dùng fuzzing/property-based testing nội bộ, thuộc tính quan trọng là: một luồng đầu vào không được khiến hai parser hợp lệ đưa ra **hai vị trí kết thúc request khác nhau**.

## 10. Tự kiểm tra hiểu bài

**Tình huống A.** Trong môi trường giả lập, frontend đếm 6 byte theo `Content-Length`, backend đọc chunk kết thúc sau 5 byte. Byte thứ sáu có tự động biến thành request hợp lệ không?

**Đáp án:** Không. Byte ấy chỉ là dữ liệu còn dư. Hậu quả phụ thuộc các byte tiếp theo và cách backend xử lý kết nối; đây vẫn là tín hiệu đáng kiểm tra vì hai tầng không thống nhất ranh giới.

**Tình huống B.** Người dùng kết nối tới CDN bằng HTTP/2, nhưng CDN giao tiếp với origin bằng HTTP/1.1. Có thể bỏ qua request smuggling không?

**Đáp án:** Không. Phải kiểm tra bước downgrade và cách CDN chuyển header, độ dài body và stream thành HTTP/1.1.

**Tình huống C.** Sau khi phát hiện hai tầng parse khác nhau, đội vận hành bật `Connection: close` ở một hop. Vậy lỗi đã được khắc phục chưa?

**Đáp án:** Chưa thể kết luận. Cần sửa hoặc chặn input gây sai lệch và xác nhận bằng kiểm thử rằng các tầng chấp nhận cùng ranh giới hoặc đồng loạt từ chối.

**Tình huống D.** Request chứa cả `Content-Length` và `Transfer-Encoding`, nhưng frontend vẫn có thể chọn một trường theo quy tắc. Nên xử lý ra sao ở biên hệ thống?

**Đáp án:** Thiết kế phòng thủ nên **từ chối tổ hợp nhập nhằng** ngay tại biên. Chỉ dựa vào việc một tầng có thể diễn giải nó không đảm bảo các tầng phía sau sẽ diễn giải giống nhau.

## 11. Ghi nhớ và tài liệu chuẩn

Request smuggling là lỗi **không đồng thuận về độ dài/rào chắn của HTTP message** trên một chuỗi nhiều tầng. Khi đọc một sự cố, hãy lần theo **byte nào thuộc request nào ở từng hop**, cách frame/chunk được xử lý, việc tái sử dụng upstream connection và những thay đổi phiên bản giao thức. Khắc phục bền vững bắt đầu từ parser nghiêm ngặt, chuyển tiếp nhất quán và từ chối request có framing mơ hồ.

Đọc thêm trong các đặc tả kỹ thuật:

- **RFC 9112 — HTTP/1.1:** cú pháp thông điệp, `Content-Length`, `Transfer-Encoding`, quy tắc xác định message body length và request smuggling.
- **RFC 9110 — HTTP Semantics:** ý nghĩa các trường và nguyên tắc HTTP xuyên suốt nhiều phiên bản.
- **RFC 9113 — HTTP/2:** framing, xử lý request không hợp lệ và quy tắc đối với các trường header.
- **RFC 9114 — HTTP/3:** cấu trúc thông điệp, trường header và việc chuyển thông điệp qua stream.
