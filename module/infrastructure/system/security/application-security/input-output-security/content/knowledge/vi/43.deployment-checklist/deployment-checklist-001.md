# Checklist nguồn input, schema, size và normalization

Kiểm soát dữ liệu đầu vào phải được triển khai tại mọi ranh giới tin cậy của ứng dụng. Dữ liệu không chỉ đến từ form hoặc query string của browser; nó còn có thể đến từ API, webhook, message queue, file upload, import hàng loạt, cookie, header, cấu hình, cache, dịch vụ đối tác và tác vụ nền. Một nguồn được xem là nội bộ hoặc đã qua gateway vẫn có thể chứa dữ liệu lỗi, cũ, bị sửa đổi hoặc được tạo bởi phiên bản producer khác.

Checklist này giúp đội phát triển và vận hành xác định đầy đủ nguồn input, kiểm tra schema, giới hạn kích thước và thống nhất quy tắc normalization trước khi triển khai. Các bước cần được kiểm tra ở cả ứng dụng, reverse proxy, API gateway, worker, kho dữ liệu và hệ thống lưu trữ tệp. Mục tiêu là để mọi thành phần hiểu cùng một dữ liệu, từ chối payload không hợp lệ hoặc quá lớn một cách nhất quán, và dùng cùng giá trị đã chuẩn hóa cho validation, authorization và thao tác cuối cùng.

## 1. Lập danh mục tất cả nguồn input

Trước khi phát hành, lập inventory các nguồn dữ liệu và luồng xử lý. Với mỗi nguồn, ghi rõ producer, transport, parser, consumer, chủ sở hữu dữ liệu và ranh giới tin cậy.

| Nguồn | Ví dụ | Kiểm soát cần xác định |
|---|---|---|
| Browser request | Path, query, form, JSON body, header, cookie. | Authentication, schema, giới hạn request, parser và validation theo endpoint. |
| API bên ngoài | Đối tác, identity provider, payment provider. | TLS, xác thực nguồn, schema version, timeout, response validation và giới hạn dữ liệu. |
| Webhook | Sự kiện từ hệ thống thanh toán hoặc SaaS. | Xác minh chữ ký trên đúng byte payload, chống replay, schema và idempotency. |
| Message queue/event bus | Sự kiện nghiệp vụ, job nền, stream. | Producer identity, schema registry/version, giới hạn message, retry và dead-letter policy. |
| File upload/import | CSV, JSON, XML, ảnh, tài liệu, archive. | Kích thước, loại nội dung, parser an toàn, malware scan và vùng lưu trữ cách ly. |
| Database/cache | Record cũ, cache entry, replica. | Data provenance, schema migration, freshness, tenant scope và validation khi đọc. |
| Cấu hình/secret store | Environment variable, file config, secret manager. | Quyền ghi/đọc, schema config, version, nguồn phát hành và không trộn secret với input public. |
| CLI/admin tool | Tham số dòng lệnh, script vận hành, import thủ công. | Quyền người vận hành, parser, validation và audit trail. |
| Hệ thống nội bộ | Service-to-service request, RPC, gRPC. | Service identity, contract, giới hạn và kiểm tra độc lập ở consumer. |

Không bỏ qua nguồn dữ liệu ít được sử dụng. Một endpoint quản trị, webhook hiếm gặp hoặc worker chạy theo lịch vẫn có thể trở thành đường vào cho dữ liệu không tin cậy. Khi một luồng có nhiều producer, cần liệt kê từng producer và phiên bản contract đang được hỗ trợ.

### 1.1 Xác định ranh giới tin cậy

- [ ] Mỗi nguồn có owner và mục đích sử dụng được ghi rõ.
- [ ] Phân biệt dữ liệu do người dùng, đối tác, service nội bộ và hệ thống vận hành tạo.
- [ ] Không coi dữ liệu nội bộ là đáng tin tuyệt đối; consumer vẫn xác thực, parse và validate.
- [ ] Ghi rõ nơi TLS kết thúc, nơi xác thực danh tính diễn ra và nơi payload được giải mã.
- [ ] Xác định dữ liệu nào có thể bị thay đổi bởi proxy, queue, cache hoặc middleware.
- [ ] Xác định dữ liệu nào chứa định danh tenant, user, owner hoặc quyền; không tin trường do client tự khai để quyết định quyền.
- [ ] Xác định nơi lưu raw payload để điều tra và chính sách giữ/xóa dữ liệu đó.
- [ ] Đảm bảo raw payload dùng cho audit được bảo vệ, giới hạn truy cập và không chứa secret ngoài nhu cầu.

### 1.2 Không nhầm nguồn gốc với tính hợp lệ

Chữ ký webhook hợp lệ chỉ chứng minh payload đến từ bên giữ khóa theo giao thức; nó không chứng minh mọi trường đều đúng schema hoặc phù hợp nghiệp vụ. Message từ queue nội bộ vẫn có thể được tạo bởi producer lỗi hoặc phiên bản cũ. Dữ liệu từ cache có thể hợp lệ về cú pháp nhưng hết hạn hoặc thuộc tenant khác.

Vì vậy, kiểm soát nguồn gốc và validation là hai việc riêng. Xác minh transport, chữ ký hoặc service identity trước; sau đó parse, kiểm tra schema, giới hạn, freshness và quyền trước khi dùng dữ liệu.

## 2. Chuẩn hóa hợp đồng schema

Mỗi API, event, file import và cấu hình nên có schema hoặc contract được version hóa. Schema mô tả cấu trúc dữ liệu; validation nghiệp vụ bổ sung các điều kiện mà schema không thể diễn đạt đầy đủ.

Checklist schema:

- [ ] Mỗi endpoint hoặc message type có schema rõ ràng và owner chịu trách nhiệm.
- [ ] Có phiên bản schema hoặc quy tắc tương thích khi producer và consumer được triển khai độc lập.
- [ ] Kiểu dữ liệu được khai báo cụ thể; không chấp nhận ép kiểu tùy tiện từ chuỗi sang số, boolean hoặc ngày tháng.
- [ ] Trường bắt buộc, trường tùy chọn, giá trị null và default có ý nghĩa rõ ràng.
- [ ] Độ dài chuỗi, số phần tử, phạm vi số, precision và scale được giới hạn.
- [ ] Enum và trạng thái dùng allowlist; giá trị không nhận biết bị xử lý theo contract.
- [ ] Quan hệ giữa các trường và bất biến nghiệp vụ được kiểm tra sau parse.
- [ ] Trường chỉ đọc hoặc trường quản trị không được nhận từ client nếu không có luồng đặc quyền riêng.
- [ ] Trường không nhận biết được từ chối hoặc bỏ qua theo chính sách tương thích đã công bố; không tự động gán vào object nội bộ.
- [ ] Duplicate key, duplicate parameter và dữ liệu mơ hồ có hành vi được xác định rõ.
- [ ] Parser và schema validator có phiên bản được quản lý; thay đổi phiên bản có kiểm thử tương thích.

### 2.1 Validate theo allowlist

Với các trường có miền giá trị hữu hạn, ưu tiên allowlist. Ví dụ, trạng thái đơn hàng chỉ nhận các trạng thái đã định nghĩa; loại tài liệu chỉ nhận các định dạng được hỗ trợ; mã vùng hoặc loại tài khoản phải thuộc danh sách được phép.

Không dựa vào denylist vài chuỗi nguy hiểm như dấu nháy, dấu ngoặc, từ khóa SQL hoặc thẻ script. Dữ liệu có thể được biểu diễn bằng nhiều cách, và việc xóa ký tự có thể làm thay đổi giá trị hợp lệ. Với trường văn bản tự do, xác định giới hạn độ dài, quy tắc Unicode và cách xuất an toàn theo ngữ cảnh thay vì cố gắng loại bỏ mọi ký tự có vẻ nguy hiểm.

### 2.2 Ngăn mass assignment

Mass assignment xảy ra khi ứng dụng ánh xạ trực tiếp mọi trường trong request vào object domain hoặc database model. Client có thể thêm trường không được phép như role, ownerId, tenantId, isApproved, price hoặc internalStatus.

- [ ] Dùng request DTO riêng với allowlist các trường client được phép thay đổi.
- [ ] Không bind trực tiếp request vào entity, ORM model hoặc object chứa trường quản trị.
- [ ] Tách thao tác cập nhật hồ sơ thông thường khỏi thao tác đặc quyền.
- [ ] Server tự xác định owner, tenant, role và trạng thái được kiểm soát.
- [ ] Test gửi thêm trường ngoài schema và xác minh chúng bị từ chối hoặc bỏ qua đúng contract.
- [ ] Kiểm tra quyền trên từng trường nhạy cảm, không chỉ quyền gọi endpoint.

### 2.3 Duplicate key và tham số trùng

JSON, query string và form có thể chứa khóa hoặc tên tham số trùng. Các parser khác nhau có thể chọn giá trị đầu tiên, giá trị cuối cùng, giữ tất cả hoặc báo lỗi. Nếu gateway kiểm tra một giá trị còn backend dùng giá trị khác, có thể xảy ra bypass validation hoặc sai lệch quyền.

- [ ] JSON parser phát hiện hoặc từ chối duplicate object key theo chính sách.
- [ ] API định nghĩa cách xử lý query parameter trùng; từ chối khi giá trị có thể làm thay đổi quyết định bảo mật.
- [ ] Không để proxy và backend dùng quy tắc chọn giá trị khác nhau.
- [ ] Kiểm thử các trường định danh, tenant, role, redirect URL và filter khi có tham số trùng.

## 3. Kiểm soát Content-Type và parser

Parser phải phù hợp với định dạng được khai báo và với contract của endpoint. Không dùng parser lỏng để cố đọc mọi kiểu payload.

- [ ] Kiểm tra Content-Type và charset trước khi parse body.
- [ ] Endpoint JSON chỉ nhận media type được hỗ trợ; không tự parse XML, form hoặc text tùy ý.
- [ ] Không tin Content-Type do client khai như bằng chứng duy nhất về loại file thực tế.
- [ ] Từ chối byte sequence lỗi hoặc charset không được hỗ trợ theo contract.
- [ ] Dùng parser chuẩn của định dạng thay vì regex hoặc thao tác chuỗi tự viết.
- [ ] Tắt tính năng parser không cần thiết, ví dụ external entity trong XML nếu không có yêu cầu hợp lệ.
- [ ] Giới hạn độ sâu lồng nhau, số token, số phần tử và thời gian parse.
- [ ] Định nghĩa rõ hành vi với BOM, newline, whitespace và ký tự điều khiển.
- [ ] Không decode cùng một lớp giao thức ở cả proxy lẫn ứng dụng nếu contract chỉ định một nơi chịu trách nhiệm.
- [ ] Không tự động thử nhiều charset hoặc nhiều parser cho đến khi một parser chấp nhận payload.

Với XML, cần tắt external entity và các tính năng có thể truy cập file hoặc mạng nếu ứng dụng không cần chúng; giới hạn entity expansion và độ sâu. Với JSON, giới hạn kích thước, nesting, số phần tử và phát hiện duplicate key nếu trường nhạy cảm có thể bị ảnh hưởng. Với CSV, xác định delimiter, quote, escape, encoding và cách xử lý dòng lỗi; không coi CSV là văn bản thuần vô hại khi dữ liệu được mở trong spreadsheet.

## 4. Giới hạn kích thước ở nhiều lớp

Giới hạn kích thước cần được áp dụng trước khi parser tiêu thụ quá nhiều bộ nhớ hoặc CPU. Chỉ giới hạn tại controller là chưa đủ nếu reverse proxy, framework hoặc middleware đã buffer toàn bộ body trước đó.

| Lớp | Giới hạn cần cấu hình |
|---|---|
| CDN / edge | Kích thước request, rate, timeout, header size và hành vi khi quá giới hạn. |
| Reverse proxy / gateway | Body size, header size, số header, timeout đọc body và giới hạn upload. |
| Web server / framework | Request body, form field, multipart part, số file và buffer. |
| Parser | Độ sâu JSON/XML, số token, số phần tử, độ dài string và thời gian parse. |
| Application | Giới hạn theo nghiệp vụ, số bản ghi, số trường và tổng kích thước dữ liệu. |
| Queue / event bus | Kích thước message, batch size, retention và giới hạn consumer. |
| File processing | Kích thước file, kích thước sau giải nén, số entry, độ sâu archive và thời gian xử lý. |
| Database / storage | Độ dài cột, dung lượng object, quota và giới hạn transaction. |

### 4.1 Byte, ký tự và kích thước thực tế

Không nhầm giới hạn byte với giới hạn ký tự. Một chuỗi Unicode có thể dùng nhiều byte UTF-8 cho mỗi code point; emoji hoặc ký tự ngoài BMP cũng có thể được đếm khác nhau theo runtime. Nếu API giới hạn nội dung theo số ký tự, backend vẫn cần giới hạn byte để bảo vệ bộ nhớ và transport.

- [ ] Định nghĩa đơn vị của từng giới hạn: byte, code point, UTF-16 code unit, grapheme cluster, phần tử hay bản ghi.
- [ ] Giới hạn tổng request body và từng trường riêng biệt.
- [ ] Kiểm tra kích thước sau decode nếu encoding làm tăng kích thước dữ liệu.
- [ ] Tính đến kích thước header, query string và cookie; không chỉ body.
- [ ] Giới hạn số lượng field, số phần tử array và độ sâu object.
- [ ] Trả lỗi rõ ràng khi vượt giới hạn, không cắt cụt âm thầm nếu việc cắt làm thay đổi định danh hoặc quyết định bảo mật.

### 4.2 Nén và archive

Payload nén có thể nhỏ khi truyền nhưng mở rộng thành dữ liệu rất lớn. Archive cũng có thể chứa nhiều entry, đường dẫn sâu hoặc nội dung lồng nhau.

- [ ] Giới hạn kích thước compressed và decompressed.
- [ ] Giới hạn tỷ lệ nén, số entry, độ sâu thư mục và tổng số byte được ghi.
- [ ] Áp dụng timeout và giới hạn CPU/bộ nhớ cho giải nén.
- [ ] Chặn path traversal, đường dẫn tuyệt đối và symlink không an toàn.
- [ ] Không giải nén vào web root hoặc vùng có thể thực thi.
- [ ] Từ chối archive lồng nhau quá sâu hoặc vượt ngân sách tài nguyên.
- [ ] Test archive bomb và file có kích thước metadata không khớp nội dung thực.

## 5. Giới hạn thời gian, tần suất và tài nguyên

Kích thước nhỏ vẫn có thể gây cạn tài nguyên nếu parser xử lý quá lâu hoặc endpoint bị gọi liên tục.

- [ ] Đặt timeout cho đọc request, parse, gọi upstream và xử lý file.
- [ ] Có rate limit theo principal, IP, API key hoặc tenant theo mô hình rủi ro.
- [ ] Giới hạn số request đồng thời và số job nền đang xử lý.
- [ ] Giới hạn số lần retry và thời gian retry; không retry vô hạn payload lỗi.
- [ ] Đưa tác vụ nặng vào queue có giới hạn và backpressure.
- [ ] Có quota cho import, export, upload và bulk operation.
- [ ] Trả lỗi quá tải có kiểm soát, không để stack trace hoặc chi tiết nội bộ lộ ra.
- [ ] Theo dõi độ trễ parse, kích thước request, tỷ lệ reject và mức tiêu thụ tài nguyên.

Rate limiting không thay thế size limit, và size limit không thay thế timeout. Cần áp dụng cả hai vì payload nhỏ có thể gây tốn CPU, còn payload lớn có thể gây áp lực bộ nhớ ngay cả khi chỉ gửi một lần.

## 6. Normalization theo từng trường dữ liệu

Normalization giúp các thành phần xử lý cùng một ý nghĩa, nhưng không được áp dụng một quy tắc chung cho mọi input. Chọn normalization theo ngữ nghĩa của trường và ghi trong contract.

| Loại trường | Quy tắc nên xác định | Điều cần tránh |
|---|---|---|
| Username / mã định danh Unicode | Chọn NFC hoặc quy tắc cụ thể; áp dụng nhất quán khi tạo, lưu, tra cứu và kiểm tra uniqueness. | Chuẩn hóa khác nhau giữa service hoặc dùng NFKC toàn cục không có lý do. |
| Email | Dùng parser và chính sách domain/local-part được công bố; tránh tự viết canonicalizer phỏng đoán. | Tự lowercase toàn bộ địa chỉ nếu hệ thống chưa quy định ngữ nghĩa. |
| Hostname / domain | Dùng thư viện IDNA và quy tắc DNS thống nhất. | So sánh hậu tố chuỗi đơn giản hoặc tự xử lý Unicode domain. |
| URL | Parse thành scheme, host, port, path, query; chuẩn hóa và kiểm tra từng phần. | Decode toàn bộ URL bằng chuỗi thao tác chung. |
| Filesystem path | Dùng API path của nền tảng, resolve dưới root cố định rồi kiểm tra containment. | So sánh tiền tố chuỗi hoặc chỉ xóa đoạn lùi thư mục bằng regex. |
| Enum / mã kỹ thuật | Dùng ASCII allowlist và quy tắc case rõ ràng. | Chấp nhận ký tự tùy ý rồi tự sửa thành giá trị gần nhất. |
| Mật khẩu / token / chữ ký | Giữ nguyên byte hoặc chuỗi theo giao thức; chỉ biến đổi nếu chuẩn xác thực quy định. | Trim, lowercase hoặc Unicode-normalize tự động. |
| Văn bản tự do | Giữ nguyên nội dung; tạo dạng phụ trợ cho tìm kiếm nếu cần. | Thay đổi dữ liệu gốc hoặc coi normalization là output encoding. |

### 6.1 Decode đúng một lần

Mỗi lớp encoding của giao thức phải có thành phần chịu trách nhiệm giải mã. Ví dụ, URL parser xử lý percent-encoding của URL; JSON parser xử lý JSON escapes; multipart parser xử lý boundary và header. Không decode thủ công trước khi gọi parser đã tự decode cùng lớp.

- [ ] Xác định lớp nào giải mã và giá trị nào được chuyển cho bước tiếp theo.
- [ ] Từ chối escape lỗi, byte UTF-8 không hợp lệ hoặc charset không được hỗ trợ theo contract.
- [ ] Không lặp decode cho đến khi chuỗi không còn dấu phần trăm hoặc entity.
- [ ] Kiểm thử proxy, gateway và backend để bảo đảm không có decode lặp ngoài ý muốn.
- [ ] Giữ byte gốc nếu cần xác minh chữ ký, MAC hoặc hash được định nghĩa trên byte truyền tải.

### 6.2 Unicode và độ dài

Hai chuỗi có thể hiển thị giống nhau nhưng khác code point. Nếu trường định danh dùng normalization, cần kiểm tra cả uniqueness và tra cứu trên dạng chuẩn. NFC/NFD xử lý tương đương chuẩn tắc; NFKC/NFKD còn có thể gộp ký tự tương thích và làm mất khác biệt có ý nghĩa.

- [ ] Xác định dạng chuẩn cho từng trường Unicode.
- [ ] Có test NFC/NFD, ký tự kết hợp, ký tự ngoài BMP, combining mark và ký tự vô hình.
- [ ] Kiểm tra uniqueness trên canonical value bằng ràng buộc database phù hợp.
- [ ] Không coi normalization là giải pháp chống homoglyph hoặc giả mạo tên.
- [ ] Định nghĩa độ dài theo byte, code point hay grapheme cluster và kiểm tra nhất quán ở client/server.
- [ ] Không cắt chuỗi giữa byte sequence hoặc surrogate pair.

## 7. Thứ tự xử lý input chuẩn

Thứ tự thực hiện cần rõ ràng để tránh kiểm tra một biểu diễn nhưng dùng biểu diễn khác:

1. **Giới hạn transport:** kiểm tra kích thước request, header, timeout và rate trước khi buffer hoặc parse toàn bộ.
2. **Xác minh nguồn và giao thức:** xác thực TLS, chữ ký webhook hoặc service identity khi contract yêu cầu; kiểm tra Content-Type và charset.
3. **Parse một lần:** dùng parser phù hợp với định dạng, từ chối cấu trúc lỗi hoặc mơ hồ.
4. **Canonicalize theo trường:** chỉ áp dụng quy tắc được quy định cho từng loại dữ liệu.
5. **Validate schema và nghiệp vụ:** kiểu, miền giá trị, độ dài, quan hệ trường và bất biến.
6. **Authorize:** kiểm tra principal có quyền với tài nguyên được biểu diễn bởi canonical value.
7. **Xử lý nghiệp vụ:** dùng chính giá trị đã parse, chuẩn hóa và kiểm tra; không quay lại raw input.
8. **Bảo vệ output:** khi trả dữ liệu, tạo DTO và encode theo đúng ngữ cảnh đích.

~~~mermaid
flowchart TD
    A[Input source] --> B[Transport size and rate limits]
    B --> C[Source identity and Content-Type]
    C --> D[Protocol parser]
    D --> E[Field-specific canonicalization]
    E --> F[Schema and business validation]
    F --> G[Authentication and authorization]
    G --> H[Business operation using checked value]
    H --> I[DTO filtering and output encoding]
~~~

Không phải mọi nguồn đều cần cùng một bước xác minh transport, nhưng mỗi bước áp dụng phải có owner và contract rõ. Nếu một bước thất bại, dữ liệu không được chuyển sang nhánh xử lý ít kiểm soát hơn.

## 8. Checklist riêng cho API và webhook

### API

- [ ] Mỗi endpoint có schema request/response và phiên bản được quản lý.
- [ ] Method và Content-Type đúng với chức năng endpoint.
- [ ] Header, query, path parameter và body đều được kiểm tra.
- [ ] Không bind trực tiếp request vào domain entity hoặc ORM model.
- [ ] Unknown field, duplicate key và kiểu dữ liệu sai có hành vi xác định.
- [ ] Pagination, filter, sort và bulk size có giới hạn.
- [ ] Không tin tenantId, ownerId hoặc role do client gửi để quyết định quyền.
- [ ] Response chỉ chứa trường client được phép biết.

### Webhook

- [ ] Xác minh chữ ký theo đúng byte payload và thuật toán được công bố.
- [ ] Kiểm tra timestamp, nonce hoặc cơ chế chống replay nếu giao thức hỗ trợ.
- [ ] Kiểm tra event type, schema version và identifier.
- [ ] Có idempotency để tránh xử lý lặp sự kiện.
- [ ] Giới hạn body size, timeout và tốc độ nhận.
- [ ] Không gọi URL hoặc host tùy ý được cung cấp trong payload.
- [ ] Xác minh quyền và trạng thái nghiệp vụ trước khi thực hiện hành động.
- [ ] Không log secret ký hoặc toàn bộ payload nhạy cảm.

## 9. Checklist riêng cho file upload và import

- [ ] Giới hạn tổng request, từng file, số file và kích thước sau giải nén.
- [ ] Kiểm tra extension theo allowlist nhưng không coi extension là bằng chứng loại file.
- [ ] Kiểm tra MIME và signature nội dung bằng thư viện phù hợp.
- [ ] Parse bằng parser được cập nhật; cô lập xử lý định dạng phức tạp.
- [ ] Quét malware hoặc giữ cách ly khi trạng thái scan chưa hoàn tất.
- [ ] Tạo tên lưu trữ do server quản lý; không dùng đường dẫn client gửi để ghi trực tiếp.
- [ ] Chặn path traversal, đường dẫn tuyệt đối và symlink không an toàn trong archive.
- [ ] Lưu ngoài web root hoặc vùng không thể thực thi.
- [ ] Giới hạn số dòng, số cột, độ sâu và tổng record khi import.
- [ ] Kiểm tra formula injection nếu dữ liệu CSV có thể được mở bằng spreadsheet.
- [ ] Không hiển thị file upload như HTML/SVG hoạt động trong origin tin cậy nếu chưa có cơ chế cô lập.
- [ ] Ghi nhận trạng thái scan, checksum và nguồn gốc để các service sau dùng cùng phiên bản file.

Tên file, MIME type và Content-Type do client gửi có thể giả mạo. Việc chấp nhận một file phải dựa trên kiểm tra nhiều lớp và chính sách nghiệp vụ, không dựa vào một trường metadata.

## 10. Cấu hình triển khai và quản lý thay đổi

Các giới hạn và schema phải được quản lý như cấu hình production, không để mỗi instance hoặc môi trường tự chọn giá trị khác nhau.

- [ ] Lưu schema, size limit, timeout, rate limit và normalization policy trong cấu hình có version.
- [ ] Review thay đổi giới hạn cùng thay đổi API hoặc loại dữ liệu mới.
- [ ] Đồng bộ giới hạn giữa CDN, proxy, gateway, framework, queue và worker.
- [ ] Kiểm tra giới hạn ở tầng sớm nhất có thể và vẫn giữ validation ở consumer.
- [ ] Có compatibility plan khi nâng schema; xác định thời gian hỗ trợ producer cũ.
- [ ] Không cho phép môi trường production dùng parser permissive chỉ để tương thích tạm thời.
- [ ] Quản lý config bằng quyền tối thiểu; validate config trước khi áp dụng.
- [ ] Không đặt secret trong file cấu hình public hoặc biến môi trường được đưa vào frontend bundle.
- [ ] Có rollback cho thay đổi schema/limit nhưng không mở giới hạn vô hạn để khắc phục sự cố.
- [ ] Kiểm thử cấu hình thực tế sau deploy thay vì chỉ review file nguồn.

Khi thay đổi size limit, cần đánh giá ảnh hưởng tới client, proxy, queue, storage và downstream consumer. Nới giới hạn ở gateway mà không tăng ngân sách parser hoặc storage có thể chuyển sự cố sang tầng sau. Tăng giới hạn phải có lý do, giới hạn tài nguyên và kiểm thử tải.

## 11. Kiểm thử và giám sát sau triển khai

### 11.1 Bộ kiểm thử bắt buộc

| Nhóm | Dữ liệu test | Kết quả mong đợi |
|---|---|---|
| Schema | Thiếu field, field thừa, sai kiểu, null và enum lạ. | Từ chối hoặc xử lý theo contract; không bind trường ngoài allowlist. |
| Duplicate | JSON key trùng, query parameter trùng, header lặp. | Từ chối hoặc chọn theo quy tắc thống nhất giữa mọi lớp. |
| Size | Ngay dưới, đúng bằng và vượt giới hạn. | Ranh giới được áp dụng nhất quán; không cắt cụt âm thầm. |
| Unicode | NFC/NFD, combining marks, emoji, homoglyph, zero-width. | Canonicalization đúng theo trường và độ dài được tính theo đơn vị đã định. |
| Encoding | UTF-8 lỗi, escape lỗi, encoding kép và charset không khớp. | Từ chối nhất quán; không decode lặp. |
| Archive | Nhiều entry, path traversal, symlink, tỷ lệ nén cao. | Bị giới hạn hoặc từ chối; không ghi ra ngoài root. |
| Import | Nhiều dòng/cột, CSV formula, giá trị quá dài. | Giới hạn được áp dụng; không thực thi nội dung import. |
| Authorization | Tenant/owner giả, trường role hoặc trạng thái đặc quyền. | Không thể thay đổi quyền qua input; kiểm tra trên canonical resource. |
| Resource exhaustion | Request chậm, nesting sâu, message lặp, retry liên tục. | Timeout, quota, backpressure và rate limit hoạt động. |

### 11.2 Telemetry

- [ ] Ghi nhận kích thước request theo endpoint và nguồn, không ghi payload nhạy cảm.
- [ ] Theo dõi schema validation failure, parser error và unknown field.
- [ ] Theo dõi request bị từ chối do size, timeout, rate hoặc quota.
- [ ] Theo dõi queue message bị dead-letter và lý do.
- [ ] Theo dõi thời gian parse, giải nén, scan và import.
- [ ] Cảnh báo khi một nguồn bắt đầu gửi schema version cũ hoặc payload bất thường.
- [ ] Log có correlation ID và metadata cần thiết nhưng không ghi secret, token hoặc toàn bộ body.
- [ ] Có dashboard theo endpoint, tenant hoặc producer phù hợp với quyền truy cập dữ liệu.

Thông báo lỗi cho client nên chỉ rõ trường hoặc giới hạn bị vi phạm ở mức cần thiết. Không trả stack trace, parser internals, đường dẫn máy chủ hoặc raw payload. Với message queue và import batch, ghi nhận record index hoặc correlation ID để điều tra mà không làm lộ dữ liệu.

## 12. Checklist release tổng hợp

### Nguồn input

- [ ] Đã lập inventory browser, API, webhook, queue, file, database/cache, config và công cụ vận hành.
- [ ] Có owner, transport, parser và ranh giới tin cậy cho từng nguồn.
- [ ] Nguồn nội bộ và đối tác vẫn được xác minh và validate ở consumer.
- [ ] Chữ ký, service identity và chống replay được áp dụng khi cần.

### Schema

- [ ] Contract và version được quản lý.
- [ ] Kiểu, field bắt buộc, enum, độ dài và bất biến nghiệp vụ được kiểm tra.
- [ ] Unknown field, duplicate key và duplicate parameter có hành vi rõ.
- [ ] DTO allowlist ngăn mass assignment và trường đặc quyền.
- [ ] Parser phù hợp định dạng và không có tính năng nguy hiểm không cần thiết.

### Size và tài nguyên

- [ ] Có giới hạn ở edge, proxy, framework, parser, application, queue, file và storage.
- [ ] Phân biệt byte, code point, grapheme cluster, phần tử và bản ghi.
- [ ] Giới hạn compressed/decompressed size, archive entry và nesting.
- [ ] Timeout, rate limit, concurrency, quota và retry có giới hạn.
- [ ] Vượt giới hạn được từ chối rõ ràng, không bị cắt cụt âm thầm.

### Normalization

- [ ] Mỗi trường có quy tắc decode, normalization và so sánh riêng.
- [ ] Mỗi lớp encoding được decode đúng một lần tại thành phần đã chỉ định.
- [ ] Unicode normalization chỉ áp dụng khi ngữ nghĩa trường yêu cầu.
- [ ] Mật khẩu, token, chữ ký và dữ liệu opaque được giữ nguyên theo contract.
- [ ] Validation, authorization và thao tác cuối cùng dùng cùng canonical value.
- [ ] Proxy, gateway và consumer có kiểm thử tương thích.

### Release evidence

- [ ] Test schema, size boundary, Unicode, encoding và parser differential đã PASS.
- [ ] Test upload/import/archive và resource exhaustion đã PASS.
- [ ] Cấu hình production được kiểm tra sau deploy.
- [ ] Telemetry và cảnh báo hoạt động mà không thu thập secret.
- [ ] Có owner và quy trình review khi schema, limit hoặc normalization policy thay đổi.

## 13. Kết luận

Kiểm soát input vững chắc bắt đầu từ việc biết dữ liệu đến từ đâu và thành phần nào chịu trách nhiệm parse nó. Schema xác định cấu trúc và kiểu; size limit bảo vệ bộ nhớ, CPU, storage và downstream; normalization giúp các thành phần thống nhất cách hiểu những trường có nhiều biểu diễn. Ba nhóm kiểm soát cần phối hợp với authentication, authorization và output encoding.

Trước khi triển khai, hãy xác minh mọi nguồn input đã có owner và contract, mọi parser có giới hạn, mọi trường nhạy cảm có allowlist và quy tắc normalization phù hợp, và mọi thao tác sử dụng đúng giá trị đã validate. Khi một lớp không thể xác minh dữ liệu hoặc dữ liệu vượt giới hạn, hệ thống cần từ chối an toàn và ghi nhận đủ metadata để điều tra.
