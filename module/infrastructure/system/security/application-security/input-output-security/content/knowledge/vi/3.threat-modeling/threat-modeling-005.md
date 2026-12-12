# Attacker lợi dụng khác biệt giữa các lớp parse

Bài học thuộc phạm vi `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, trong chương **Mô hình đe dọa**. Phạm vi này tập trung thiết kế kiểm soát cho dữ liệu không tin cậy khi đi vào và đi ra khỏi ứng dụng: phân biệt input validation, canonicalization, sanitization và output encoding theo ngữ cảnh HTML, JavaScript, URL hoặc JSON; phòng chống injection và XSS; xử lý tệp nguy hiểm; hạn chế rò rỉ qua log, API và shell.

Một ứng dụng thường có nhiều thành phần cùng đọc hoặc diễn giải một dữ liệu: CDN, reverse proxy, API gateway, WAF, web server, framework, middleware, bộ định tuyến, thư viện nghiệp vụ, cơ sở dữ liệu, filesystem và trình duyệt. Mỗi thành phần có thể áp dụng quy tắc parse, giải mã, chuẩn hóa hoặc xử lý giá trị trùng lặp khác nhau. **Attacker khai thác parser differential khi cùng một đầu vào được các lớp diễn giải thành hai cấu trúc hoặc hai giá trị khác nhau.** Khi lớp kiểm tra nhìn thấy một ý nghĩa nhưng lớp thực thi dùng ý nghĩa khác, kiểm soát bảo mật có thể bị vượt qua.

Vấn đề cốt lõi là tính nhất quán xuyên suốt luồng dữ liệu. Validation ở gateway chỉ có ý nghĩa nếu ứng dụng phía sau sử dụng cùng cách hiểu về ranh giới thông điệp, đường dẫn, header, encoding và cấu trúc body. Canonicalization phải diễn ra theo một quy tắc thống nhất; dữ liệu sau đó cần được validation và đưa vào sink bằng API an toàn. Không thể giải quyết parser differential bằng cách thêm một regex hoặc một hàm escape chung.

## 1. Mô hình hóa các lớp parse và ranh giới tin cậy

Parser là thành phần biến chuỗi byte hoặc văn bản thành cấu trúc có ý nghĩa: HTTP request thành method, path, header và body; URL thành scheme, host, path và query; JSON thành object; multipart thành các trường và tệp; HTML thành DOM; đường dẫn thành đối tượng filesystem. Parser cũng quyết định cách xử lý đầu vào lỗi, ký tự mã hóa, trường trùng lặp và dấu phân cách.

Một luồng request web có thể đi qua nhiều lớp:

```mermaid
flowchart TD
    A[Client không tin cậy] --> B[CDN / Load balancer]
    B --> C[Reverse proxy / WAF]
    C --> D[Web server / HTTP parser]
    D --> E[Framework / Middleware]
    E --> F[Router / Input validation]
    F --> G[Logic nghiệp vụ]
    G --> H[Database / Filesystem / Process]
    G --> I[Serializer / Template]
    I --> J[Browser hoặc API client]
```

Mỗi mũi tên là một ranh giới cần hiểu rõ. Một request có thể được parse ở proxy rồi được tái tạo thành request khác khi chuyển tiếp. Body có thể được giải nén, giải mã hoặc chuyển đổi kiểu trước khi đến framework. Một đường dẫn có thể được router giải mã rồi filesystem tiếp tục chuẩn hóa. HTML đã qua sanitizer có thể được trình duyệt parse lại. Vì vậy, threat model cần ghi nhận toàn bộ các parser tham gia, không chỉ endpoint cuối cùng.

Với mỗi tầng, hãy xác định:

- Đầu vào là byte thô, chuỗi đã giải mã, object đã parse hay dữ liệu đã chuẩn hóa?
- Parser nào chịu trách nhiệm xác định ranh giới và cấu trúc? Phiên bản và cấu hình nào đang được dùng?
- Quy tắc xử lý giá trị trùng lặp, khoảng trắng, ký tự lỗi, encoding và trường thiếu là gì?
- Tầng tiếp theo nhận nguyên văn đầu vào hay một biểu diễn mới đã được tạo lại?
- Thành phần nào thực hiện kiểm tra bảo mật, thành phần nào thực thi hành động cuối cùng?
- Khi hai tầng bất đồng, hệ thống từ chối, chọn một giá trị, ghép giá trị hay tiếp tục xử lý?

Không giả định các thư viện khác nhau sẽ có hành vi giống nhau chỉ vì chúng cùng hỗ trợ HTTP, URL, JSON hoặc HTML. Cần xác minh bằng tài liệu, cấu hình và kiểm thử tích hợp.

## 2. Vì sao khác biệt parser tạo ra lỗ hổng

Một kiểm soát bảo mật thường có hai phần: **quyết định** (ví dụ request có được phép đi qua không) và **hành động** (ví dụ route nào được gọi, tài nguyên nào được đọc, câu lệnh nào được chạy). Parser differential xuất hiện khi hai phần này không cùng dựa trên một cách diễn giải.

Ví dụ khái quát: WAF phân tích một đường dẫn theo quy tắc A và kết luận nó trỏ tới tài nguyên thông thường. Framework phía sau giải mã hoặc chuẩn hóa thêm theo quy tắc B và kết luận đường dẫn trỏ tới một vùng nhạy cảm. WAF đã kiểm tra một giá trị khác với giá trị mà ứng dụng sử dụng. Tương tự, proxy và backend có thể không thống nhất điểm kết thúc của HTTP request; gateway và ứng dụng có thể chọn hai giá trị khác nhau khi header xuất hiện nhiều lần.

Các điều kiện làm tăng nguy cơ gồm:

1. **Parse nhiều lần:** dữ liệu bị giải mã hoặc phân tích lại ở nhiều tầng, mỗi lần áp dụng quy tắc khác nhau.
2. **Nhiều parser cho cùng một dữ liệu:** WAF, proxy, framework và ứng dụng tự diễn giải request thay vì chia sẻ một cấu trúc đã được kiểm chứng.
3. **Đầu vào mơ hồ:** trường trùng lặp, dấu phân cách xung đột, khoảng trắng bất thường, encoding không hợp lệ hoặc cấu trúc sai nhưng vẫn được chấp nhận.
4. **Chuyển đổi giao thức:** một lớp chuyển HTTP/2 sang HTTP/1.1, hoặc giải nén và tái tạo body, làm xuất hiện cách diễn giải mới.
5. **Kiểm tra và sử dụng ở hai biểu diễn khác nhau:** validation dùng chuỗi trước chuẩn hóa, còn thao tác filesystem, router hoặc browser dùng giá trị sau chuẩn hóa.
6. **Hành vi lỗi không nhất quán:** một lớp từ chối dữ liệu sai, lớp khác tự sửa hoặc cố gắng phục hồi để tiếp tục xử lý.

Mục tiêu phòng thủ là giảm tính mơ hồ, giữ một biểu diễn chuẩn xuyên suốt và bảo đảm mọi kiểm tra được thực hiện trên chính giá trị mà thành phần thực thi sẽ sử dụng.

## 3. Các tình huống parser differential thường gặp

### HTTP request smuggling: proxy và backend bất đồng về ranh giới request

HTTP/1.1 cần xác định chính xác phần nào thuộc header và phần nào thuộc body của mỗi request. Nếu reverse proxy và backend diễn giải khác nhau các chỉ dẫn về độ dài body, chúng có thể không thống nhất nơi request kết thúc. Tình trạng mất đồng bộ này thường được gọi là **HTTP request smuggling**. Khi một kết nối được tái sử dụng, byte mà một tầng xem là phần dư hoặc dữ liệu tiếp theo có thể bị tầng khác xem là một request khác.

Một nguồn rủi ro kinh điển là thông tin framing xung đột, chẳng hạn request chứa cả chỉ dẫn độ dài nội dung và chỉ dẫn truyền theo chunked theo cách không được các tầng xử lý nhất quán. Các proxy, WAF và backend có thể khác nhau về thứ tự ưu tiên, kiểm tra tính hợp lệ hoặc cách loại bỏ header khi chuyển tiếp. Những khác biệt về header trùng lặp, khoảng trắng, dòng header lỗi và chuyển đổi giữa HTTP/2 với HTTP/1.1 cũng cần được xem xét.

Hệ quả có thể bao gồm request bị ghép nhầm, kiểm soát truy cập áp dụng cho request khác với request backend thực thi, hoặc dữ liệu của một người dùng ảnh hưởng đến xử lý trên kết nối dùng chung. Đây là rủi ro ở ranh giới giao thức và proxy; việc validation một trường JSON trong controller không xử lý được nó.

Biện pháp phòng thủ:

- Dùng proxy, web server và framework được cập nhật; tuân thủ cùng một phiên bản đặc tả và cấu hình HTTP.
- Từ chối request có framing mơ hồ, header framing xung đột, giá trị trùng lặp không được phép hoặc cú pháp lỗi; đóng kết nối khi cần để tránh tái sử dụng trạng thái không đồng bộ.
- Ở gateway, chuẩn hóa và tái tạo request theo một quy trình rõ ràng; loại bỏ header hop-by-hop đúng quy tắc, không chuyển tiếp các chỉ dẫn framing đã bị thay thế.
- Cấu hình proxy và backend thống nhất về việc chấp nhận HTTP/1.1, HTTP/2 và chuyển đổi giao thức. Kiểm thử cả đường đi qua gateway lẫn kết nối nội bộ.
- Không chỉ dựa vào WAF để bù cho một backend parser có hành vi khác biệt hoặc không an toàn.

### URL và đường dẫn: giải mã hoặc chuẩn hóa nhiều lần

URL chứa nhiều thành phần với quy tắc mã hóa riêng. Proxy có thể kiểm tra path ở dạng percent-encoded, router giải mã path, middleware tiếp tục decode, rồi thư viện filesystem chuẩn hóa dấu phân cách và đoạn đường dẫn. Nếu các tầng không thống nhất số lần decode và thứ tự chuẩn hóa, một chuỗi có thể vượt qua kiểm tra ở dạng này nhưng mang ý nghĩa khác ở tầng sau.

Ví dụ về một luồng sai: bộ lọc chỉ kiểm tra chuỗi thô để tìm đoạn đường dẫn bị cấm; router giải mã phần trăm sau khi bộ lọc đã chạy; một middleware khác tiếp tục decode; filesystem cuối cùng phân giải đường dẫn đã biến đổi. Khi đó, giá trị được kiểm tra không còn là giá trị được mở.

Biện pháp phòng thủ:

- Dùng một URL parser được xác định rõ ở ranh giới tiếp nhận; tránh tự tách URL bằng `split`, regex hoặc thay thế chuỗi tùy tiện.
- Quy định tầng nào chịu trách nhiệm decode từng thành phần. Không decode lặp lại và không cho một tầng âm thầm diễn giải lại chuỗi đã được parser trước đó xử lý.
- Canonicalize đường dẫn bằng API filesystem phù hợp với hệ điều hành triển khai; sau đó kiểm tra đường dẫn cuối cùng nằm trong thư mục gốc được phép.
- Kiểm tra quyền trên tài nguyên đã được phân giải, không chỉ trên chuỗi URL trước chuẩn hóa.
- Xử lý symlink và race condition: phép kiểm tra chuỗi đường dẫn trước khi mở tệp không đủ nếu cấu trúc thư mục có thể bị thay đổi giữa hai thao tác.

Đối với URL điều hướng do người dùng cung cấp, parse thành các thành phần, kiểm tra scheme và host/origin theo allowlist, rồi mới sử dụng. Percent-encoding không ngăn open redirect hoặc giao thức URL không được phép.

### Header trùng lặp và quy tắc chọn giá trị khác nhau

Một số header có thể bị gửi lặp lại hoặc được nhiều tầng gộp lại. Proxy có thể chọn giá trị đầu tiên, giá trị cuối cùng hoặc ghép các giá trị bằng dấu phẩy; framework phía sau có thể áp dụng quy tắc khác. Nếu header liên quan đến định tuyến, xác thực, địa chỉ client hoặc chính sách bảo mật bị diễn giải khác nhau, các lớp có thể đưa ra quyết định dựa trên các danh tính hoặc thuộc tính request không giống nhau.

Ví dụ cần đưa vào threat model gồm header định danh host, thông tin chuyển tiếp như `Forwarded` hoặc `X-Forwarded-*`, header xác thực, cookie trùng tên và các header liên quan đến framing. Không mặc định mọi header đều có ngữ nghĩa cho phép gộp nhiều giá trị.

Biện pháp phòng thủ:

- Xác định header nào được phép xuất hiện nhiều lần theo giao thức và hợp đồng ứng dụng; từ chối trường trùng lặp ở những vị trí cần một giá trị duy nhất.
- Định nghĩa một nguồn sự thật cho host và client address. Chỉ tin header do proxy tin cậy ghi đè; không tin giá trị do client tự gửi trực tiếp.
- Cấu hình proxy ghi đè hoặc loại bỏ header chuyển tiếp từ client trước khi thêm giá trị đáng tin cậy.
- Không dùng header tùy ý làm căn cứ phân quyền. Danh tính phải được xác thực bằng cơ chế xác thực và session/token có kiểm tra chữ ký, thời hạn, audience và quyền phù hợp.

### JSON: khóa trùng lặp, kiểu số và schema không thống nhất

JSON có thể được parse bởi gateway, thư viện xác thực schema và ứng dụng bằng các parser khác nhau. Một object có khóa trùng lặp có thể được thư viện này giữ giá trị đầu, thư viện khác giữ giá trị cuối, hoặc bị từ chối. Nếu gateway kiểm tra một giá trị nhưng ứng dụng dùng giá trị khác, kiểm soát có thể bị vượt qua.

Kiểu số cũng có thể gây sai khác. Một runtime dùng số dấu phẩy động có thể không biểu diễn chính xác số nguyên rất lớn; runtime khác có thể giữ số nguyên 64-bit. Các hệ thống cũng có thể khác nhau về việc chấp nhận giá trị ngoài miền nghiệp vụ, ép kiểu chuỗi thành số, hoặc xử lý `null`, trường thiếu và trường bổ sung.

Biện pháp phòng thủ:

- Dùng một parser JSON thống nhất hoặc bảo đảm mọi tầng áp dụng cùng chính sách; từ chối object có khóa trùng lặp.
- Áp dụng schema rõ ràng: kiểu dữ liệu, trường bắt buộc, trường tùy chọn, miền giá trị, độ dài, giới hạn lồng nhau và chính sách trường không nhận diện.
- Không âm thầm ép kiểu các giá trị không đúng schema. Phân biệt rõ trường không tồn tại, `null`, chuỗi rỗng và số 0.
- Với định danh hoặc số nguyên vượt khả năng biểu diễn chính xác của runtime, dùng định dạng chuỗi có kiểm tra hoặc kiểu số nguyên chuyên dụng.
- Gateway và ứng dụng phải xác thực cùng một cấu trúc đã parse, hoặc gateway chuyển tiếp một biểu diễn chuẩn được tạo ra sau parse thay vì để backend diễn giải lại body mơ hồ.

### Multipart và tệp tải lên: parser không thống nhất ranh giới hoặc tên tệp

`multipart/form-data` chứa boundary, header từng phần, trường văn bản và nội dung tệp. Middleware upload, WAF, bộ quét mã độc và ứng dụng có thể khác nhau về cách xử lý boundary lỗi, trường trùng tên, nhiều tệp cho cùng trường, filename, filename có mã hóa hoặc header phần không chuẩn.

Nếu bộ quét kiểm tra một phần tệp nhưng ứng dụng lưu hoặc xử lý một phần khác, hoặc nếu bộ lọc kiểm tra tên tệp trước khi một parser khác giải mã tên, kiểm soát có thể bị né. Metadata như phần mở rộng và MIME type cũng không chứng minh nội dung thực sự thuộc loại đó.

Biện pháp phòng thủ:

- Dùng một thư viện multipart được duy trì và thống nhất parser giữa lớp kiểm tra, lưu trữ và xử lý.
- Từ chối boundary hoặc cấu trúc phần lỗi, trường trùng lặp không được hợp đồng cho phép và header tệp mơ hồ.
- Tạo tên lưu trữ mới ở phía máy chủ; không dùng filename do client cung cấp làm đường dẫn.
- Kiểm tra phần mở rộng theo allowlist, MIME và chữ ký nội dung như các tín hiệu bổ trợ; phân tích tệp bằng parser chuyên dụng trong môi trường hạn chế quyền.
- Giới hạn kích thước request, số phần, kích thước giải nén, thời gian và tài nguyên. Lưu ngoài web root, cấm thực thi và chỉ cho tải xuống qua endpoint kiểm tra quyền.

### HTML: sanitizer và browser parser khác nhau

HTML là ngôn ngữ có cấu trúc phức tạp. Browser parser có cơ chế phục hồi khi markup sai cú pháp, tự đóng hoặc tái cấu trúc một số phần tử. Một sanitizer có thể parse HTML bằng thư viện hoặc cấu hình khác với trình duyệt. Nếu ứng dụng sanitize một chuỗi, sau đó sửa đổi chuỗi hoặc đưa nó vào một ngữ cảnh khiến trình duyệt parse theo cách khác, cấu trúc nguy hiểm có thể xuất hiện trở lại. Một số lỗi kiểu này được gọi chung là mutation XSS.

Biện pháp phòng thủ:

- Khi chỉ cần văn bản, dùng `textContent` hoặc template auto-escape; không đưa chuỗi không tin cậy vào `innerHTML`.
- Khi cần rich text, dùng sanitizer HTML được duy trì, cấu hình allowlist thẻ, thuộc tính và scheme URL; cập nhật thư viện và kiểm thử với browser thực tế.
- Không chỉnh sửa chuỗi HTML đã sanitize bằng các thao tác nối hoặc thay thế không hiểu cú pháp HTML trước khi render.
- Đưa kết quả sanitizer vào đúng HTML context được hỗ trợ. Sanitizer HTML không làm dữ liệu an toàn cho JavaScript, CSS, URL, SQL hoặc shell.
- Dùng `Content-Type` chính xác và `X-Content-Type-Options: nosniff` khi phục vụ nội dung; tách origin cho nội dung người dùng tải lên nếu phù hợp.

## 4. Nhận diện và ưu tiên rủi ro trong threat model

Không phải mọi khác biệt giữa hai parser đều là lỗ hổng. Rủi ro xuất hiện khi khác biệt ảnh hưởng đến một quyết định bảo mật hoặc một hành động nhạy cảm. Đánh giá theo đường đi từ nguồn dữ liệu đến sink và xác định hậu quả nếu hai tầng hiểu khác nhau.

| Thành phần / ranh giới | Dạng bất đồng cần tìm | Tác động có thể xảy ra | Ưu tiên kiểm soát |
|---|---|---|---|
| CDN, proxy, backend HTTP | Framing body, header lặp, chuyển đổi giao thức | Request desynchronization, nhầm request hoặc chính sách | Đồng bộ parser, từ chối request mơ hồ, kiểm thử end-to-end |
| WAF, router, middleware | Decode URL, chuẩn hóa path, dấu phân cách | Bypass route policy, path traversal | Một quy tắc canonicalization, kiểm tra tài nguyên cuối cùng |
| Gateway, JSON parser, service | Khóa trùng, ép kiểu, trường bổ sung | Validation một giá trị, thực thi giá trị khác | Parser/schema thống nhất, từ chối khóa trùng và ép kiểu ngầm |
| Upload middleware, scanner, worker | Boundary, filename, MIME, nội dung tệp | Quét một nội dung nhưng xử lý nội dung khác | Một parser, tên lưu trữ máy chủ, sandbox và giới hạn tài nguyên |
| Sanitizer, template, browser | HTML lỗi cú pháp, ngữ cảnh nhúng, reparse | XSS hoặc mutation XSS | Text API, sanitizer duy trì, kiểm thử browser |
| Application, filesystem | Unicode, separator, symlink, path resolution | Đọc/ghi ngoài thư mục cho phép | API filesystem, canonical path, quyền tối thiểu |

Khi ưu tiên, cân nhắc mức độ phơi bày, khả năng kiểm soát dữ liệu đầu vào, độ phức tạp của chuỗi parser, quyền của thành phần cuối cùng và mức ảnh hưởng. Parser ở ranh giới internet hoặc nơi chuyển đổi giao thức thường có phạm vi tác động rộng vì một lỗi có thể ảnh hưởng nhiều endpoint.

## 5. Quy trình phân tích một kịch bản parser differential

Có thể dùng quy trình sau trong threat modeling, review kiến trúc hoặc đánh giá một luồng dữ liệu mới.

### Bước 1: Xác định tài sản và hành động nhạy cảm

Ghi rõ dữ liệu hoặc hành động cần bảo vệ: phiên đăng nhập, quyền truy cập API, dữ liệu cá nhân, tệp nội bộ, bản ghi cơ sở dữ liệu, tiến trình hệ điều hành hoặc nội dung được trình duyệt thực thi. Tránh mô tả chung chung như “bảo vệ request”; hãy xác định chính xác hậu quả nếu parser cuối cùng hiểu sai.

### Bước 2: Vẽ đường đi và liệt kê mọi parser

Theo một request từ điểm tiếp nhận đến nơi thực thi. Ghi tên thành phần, thư viện, phiên bản, giao thức vào/ra và mọi bước parse, decode, normalize, serialize hoặc reparse. Đánh dấu nơi dữ liệu được kiểm tra và nơi dữ liệu được sử dụng.

### Bước 3: Tìm điểm có thể mơ hồ

Rà soát các nhóm sau:

- Ranh giới thông điệp: độ dài body, chunking, multipart boundary và dấu phân cách.
- Giá trị lặp: HTTP header, cookie, JSON key, trường form hoặc tên tệp.
- Mã hóa: percent-encoding, Unicode, charset, UTF-8 không hợp lệ, escape sequence và giải nén.
- Chuẩn hóa: chữ hoa/thường, dấu phân cách đường dẫn, dấu chấm, khoảng trắng và ký tự tương đương.
- Phục hồi lỗi: parser tự sửa markup, bỏ qua byte lỗi, ép kiểu hoặc giữ lại phần dữ liệu dư.
- Chuyển đổi giao thức: HTTP/2 sang HTTP/1.1, JSON sang object, URL sang path hoặc nội dung tệp sang cấu trúc nội bộ.

### Bước 4: Viết abuse case có thể kiểm chứng

Mô tả điều kiện đầu vào ở mức cấu trúc, parser nào hiểu theo cách nào, kiểm soát nào bị bỏ qua và sink cuối cùng làm gì. Ví dụ: “Gateway từ chối một giá trị trường theo schema, nhưng service phía sau chọn một bản sao khác của trường trùng lặp; service sử dụng giá trị đó để quyết định quyền truy cập.” Cách viết này giúp nhóm xác định được nơi cần sửa và kiểm thử.

### Bước 5: Chọn kiểm soát tại đúng ranh giới

Ưu tiên từ chối dữ liệu mơ hồ hoặc sai cú pháp tại parser đầu tiên có thẩm quyền. Dùng một parser hoặc một biểu diễn chuẩn dùng chung; canonicalize một lần; validation sau canonicalization; truyền dữ liệu có cấu trúc thay vì chuỗi thô; và kiểm tra quyền trên tài nguyên thực tế. Nếu không thể thống nhất parser, cần xác định hợp đồng chuyển tiếp chính xác và kiểm thử sự tương đương giữa các tầng.

### Bước 6: Xác nhận hành vi ở môi trường tích hợp

Kiểm thử toàn bộ đường đi thực tế qua CDN/proxy/WAF, web server, framework và backend. Unit test riêng lẻ cho parser không chứng minh các tầng tích hợp hiểu giống nhau. Kiểm thử phải chạy trên cấu hình và phiên bản gần với triển khai, bao gồm cả đường đi HTTP/1.1, HTTP/2 hoặc gateway chuyển đổi nếu hệ thống sử dụng.

## 6. Thiết kế quy tắc xử lý nhất quán

Một hợp đồng xử lý đầu vào tốt cần xác định rõ các điểm sau:

| Giai đoạn | Quy tắc thiết kế |
|---|---|
| Tiếp nhận byte | Giới hạn kích thước, timeout, số header/phần và độ sâu cấu trúc trước khi parse sâu |
| Parse | Chọn parser có thẩm quyền; từ chối cú pháp sai, trường trùng không hợp lệ và biểu diễn mơ hồ |
| Canonicalization | Quy định một lần chuẩn hóa cho mỗi loại dữ liệu; không decode lặp hoặc normalize tùy tiện ở nhiều tầng |
| Validation | Kiểm tra kiểu, schema, độ dài, miền giá trị và quy tắc nghiệp vụ trên giá trị chuẩn hóa |
| Authorization | Kiểm tra danh tính và quyền trên tài nguyên cuối cùng sau khi định danh tài nguyên đã được giải quyết |
| Thực thi | Dùng API có cấu trúc: parameterized query, API filesystem, process API với argument tách biệt |
| Output | Serialize đúng định dạng; encode theo HTML/JavaScript/URL context; dùng sanitizer chỉ cho rich HTML |
| Logging | Ghi sự kiện có cấu trúc, không ghi bí mật; tránh ghi nguyên byte nhạy cảm hoặc chuỗi có thể làm giả bản ghi |

Nếu nhiều service cùng nhận một loại dữ liệu, hãy công bố schema và hợp đồng canonicalization dùng chung. Phiên bản schema cần được quản lý như một giao diện giữa các service. Khi thay đổi parser hoặc thư viện, đánh giá tác động đến cách xử lý dữ liệu cũ, dữ liệu lỗi và giá trị trùng lặp.

### Ví dụ: xử lý URL theo một hợp đồng duy nhất

Ví dụ JavaScript dưới đây minh họa cách parse URL thành cấu trúc bằng API chuẩn, sau đó kiểm tra scheme và host trước khi sử dụng. Trong hệ thống thật, cần thống nhất với router về việc path được decode ở tầng nào; không decode `pathname` thêm lần nữa nếu framework đã làm việc đó.

```js
function parseAllowedRedirect(input) {
  if (typeof input !== "string" || input.length > 2048) {
    throw new Error("URL không hợp lệ");
  }

  const base = new URL("https://app.example.invalid");
  const target = new URL(input, base);

  if (
    target.protocol !== "https:" ||
    target.origin !== base.origin ||
    target.username !== "" ||
    target.password !== ""
  ) {
    throw new Error("Đích điều hướng không được phép");
  }

  return target;
}
```

Đoạn mã kiểm soát URL điều hướng tương đối hoặc tuyệt đối theo origin đã chọn. Nó không thay thế authorization cho route đích, cũng không phải hàm canonicalization path cho filesystem. Hệ thống phải tránh parse lại chuỗi ban đầu ở một tầng khác với quy tắc khác.

### Ví dụ: validation trên object đã parse

```js
function validateCreateRequest(body) {
  if (body === null || typeof body !== "object" || Array.isArray(body)) {
    throw new Error("Body phải là JSON object");
  }

  const allowedKeys = new Set(["displayName", "plan"]);
  for (const key of Object.keys(body)) {
    if (!allowedKeys.has(key)) {
      throw new Error("Trường không được hỗ trợ");
    }
  }

  if (
    typeof body.displayName !== "string" ||
    body.displayName.length < 1 ||
    body.displayName.length > 80
  ) {
    throw new Error("displayName không hợp lệ");
  }

  if (!["basic", "pro"].includes(body.plan)) {
    throw new Error("plan không hợp lệ");
  }

  return {
    displayName: body.displayName.normalize("NFC").trim(),
    plan: body.plan
  };
}
```

Đây là ví dụ validation ở tầng ứng dụng sau khi body đã được parse. Nó không phát hiện khóa JSON trùng lặp nếu parser đã âm thầm gộp chúng trước đó. Muốn bảo đảm thuộc tính này, cần cấu hình parser hoặc dùng parser có khả năng phát hiện và từ chối khóa trùng ngay khi đọc byte JSON. Ví dụ cũng không thay thế xác thực, authorization, giới hạn request hoặc kiểm tra trạng thái nghiệp vụ.

## 7. Kiểm thử parser differential

Kiểm thử cần so sánh cách các tầng hiểu cùng một bộ dữ liệu. Không chỉ kiểm tra phản hồi cuối cùng có mã trạng thái mong đợi; cần xác nhận cấu trúc request và giá trị được kiểm tra trùng với cấu trúc và giá trị mà backend thực thi.

Một bộ test nên bao gồm:

- HTTP: header trùng lặp, header framing xung đột, khoảng trắng bất thường, dòng header lỗi, body thiếu hoặc thừa byte, chunking và đường đi qua proxy.
- URL/path: percent-encoding, encoding lồng, dấu phân cách thay thế, dấu chấm, Unicode NFC/NFD, ký tự null và path có symlink.
- JSON: khóa trùng lặp, trường không biết, trường thiếu, `null`, số rất lớn, số thập phân, kiểu không đúng và cấu trúc lồng sâu.
- Multipart: boundary lỗi, trường trùng tên, nhiều tệp, filename có ký tự đặc biệt, MIME không khớp và tệp nén có kích thước giải nén lớn.
- HTML: markup lỗi cú pháp, thẻ/thuộc tính không cho phép, URL trong thuộc tính, nội dung được sửa sau sanitization và kết quả parse trong browser được hỗ trợ.
- API và log: header nhận diện bị giả mạo, trường response thừa, ký tự điều khiển, dữ liệu nhạy cảm và chuỗi làm giả dòng log.

Kỹ thuật kiểm thử hữu ích gồm:

1. **Differential testing:** gửi cùng một corpus qua các parser hoặc tầng xử lý và so sánh cấu trúc đã parse, quyết định từ chối/chấp nhận và giá trị cuối cùng.
2. **Property-based testing:** sinh nhiều biến thể có cấu trúc từ schema để tìm trường hợp ranh giới, trường trùng hoặc encoding khác nhau.
3. **Fuzzing parser:** kiểm tra parser với đầu vào lỗi và bất thường trong môi trường thử nghiệm có giới hạn tài nguyên.
4. **Integration testing:** chạy qua cấu hình proxy, WAF, server và service giống triển khai; kiểm tra cả chuyển đổi giao thức.
5. **Regression testing:** lưu lại trường hợp gây ra lỗi đã phát hiện để bảo đảm cập nhật thư viện hoặc cấu hình không làm lỗi quay lại.

Một invariant hữu ích là: **giá trị được kiểm tra phải là giá trị được sử dụng**. Với tài nguyên filesystem, có thể kiểm tra rằng đối tượng file thực sự được mở nằm trong thư mục gốc được phép. Với JSON, schema phải được áp dụng trên object được tạo từ parser đã quy định và không có khóa trùng. Với HTTP, proxy và backend phải thống nhất ranh giới của từng request. Với HTML, nội dung đưa vào DOM phải là văn bản hoặc kết quả sanitizer đúng ngữ cảnh.

Khi ghi nhận lỗi, log mã định danh request, thành phần xử lý, phiên bản parser, quyết định và mã lỗi. Không ghi tùy tiện toàn bộ request thô, cookie, token, mật khẩu hoặc tệp tải lên vào log. Nếu cần lưu mẫu tái hiện, dùng môi trường kiểm thử có kiểm soát, che dữ liệu nhạy cảm và đặt thời hạn lưu.

## 8. Các sai lầm trong thiết kế và review

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ kiểm tra ở WAF | Backend có thể parse request theo cách khác | Đồng bộ parser và kiểm thử xuyên suốt proxy đến backend |
| Decode ở nhiều middleware | Một giá trị có thể đổi nghĩa sau khi qua kiểm tra | Chỉ định tầng decode; từ chối dữ liệu đã bị decode lặp hoặc không hợp lệ |
| Dùng regex để xác thực URL/path/HTML phức tạp | Regex không mô hình hóa đầy đủ cú pháp và quy tắc phục hồi parser | Dùng parser chuyên dụng và kiểm tra cấu trúc đã parse |
| Chấp nhận trường trùng theo “giá trị cuối cùng” mà không có hợp đồng | Gateway và service có thể chọn giá trị khác nhau | Từ chối trường trùng không được phép; quy định rõ semantics |
| Chỉ kiểm tra tên tệp và MIME | Tên và metadata có thể giả mạo; nội dung có thể khác | Parse nội dung, đổi tên phía máy chủ, sandbox và giới hạn tài nguyên |
| Tin rằng JSON parse đồng nghĩa dữ liệu an toàn | Dữ liệu vẫn có thể không hợp schema hoặc được dùng sai context | Validate schema, phân quyền và encode khi xuất |
| Sanitize HTML rồi nối thêm chuỗi | Việc sửa đổi có thể tạo lại cấu trúc nguy hiểm | Không biến đổi chuỗi sau sanitize; dùng DOM API và sanitizer phù hợp |
| Kiểm thử từng service riêng lẻ | Không phát hiện khác biệt giữa proxy, gateway và backend | Differential testing trên đường đi tích hợp thật |

## 9. Checklist review threat model

Trước khi chấp nhận một luồng dữ liệu mới, hãy xác nhận:

- [ ] Đã vẽ đầy đủ các lớp parse từ điểm tiếp nhận đến sink.
- [ ] Đã xác định parser, phiên bản, cấu hình và giao thức tại từng ranh giới.
- [ ] Đã quy định rõ cách xử lý header/trường trùng, encoding lỗi, khoảng trắng và cấu trúc mơ hồ.
- [ ] Mỗi loại dữ liệu chỉ được decode/canonicalize theo một quy tắc có thẩm quyền.
- [ ] Validation chạy trên biểu diễn chuẩn hóa mà logic nghiệp vụ thực sự sử dụng.
- [ ] Authorization được thực hiện trên danh tính và tài nguyên đã được xác định cuối cùng.
- [ ] Dữ liệu được chuyển tới SQL, shell, filesystem và browser bằng API phù hợp, tách khỏi cú pháp.
- [ ] Output được serialize hoặc encode theo đúng context; HTML rich text dùng sanitizer được duy trì.
- [ ] Upload được parse, giới hạn, lưu trữ và phân phối theo chính sách an toàn.
- [ ] Gateway, proxy và backend có kiểm thử tích hợp chứng minh cách hiểu nhất quán.
- [ ] Log đủ hỗ trợ điều tra nhưng không làm lộ bí mật hoặc tạo log injection.
- [ ] Regression test được lưu cho các khác biệt parser đã phát hiện.

## Kết luận

Parser differential là rủi ro phát sinh khi nhiều lớp cùng diễn giải một dữ liệu nhưng không thống nhất về cấu trúc, encoding, giá trị trùng lặp hoặc ranh giới thông điệp. Kẻ tấn công tìm cách khiến lớp kiểm tra và lớp thực thi nhìn thấy hai ý nghĩa khác nhau. Threat model cần theo dõi toàn bộ chuỗi parser, xác định điểm mơ hồ và mô tả hậu quả ở sink cuối cùng. Phòng thủ hiệu quả dựa trên parser có thẩm quyền, từ chối đầu vào mơ hồ, canonicalization nhất quán, validation trên giá trị thực sự được sử dụng, API tách dữ liệu khỏi cú pháp và kiểm thử tích hợp giữa các lớp. Khi mọi tầng dùng chung một hợp đồng dữ liệu rõ ràng, khả năng một lớp bị đánh lừa trong khi lớp khác thực thi một ý nghĩa khác sẽ giảm đáng kể.
