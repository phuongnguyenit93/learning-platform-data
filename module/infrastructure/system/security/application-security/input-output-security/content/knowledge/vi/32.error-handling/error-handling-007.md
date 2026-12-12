# Fallback không được bỏ qua validation hoặc encoding

Fallback là cơ chế giúp ứng dụng tiếp tục cung cấp một phần chức năng khi nguồn dữ liệu, dịch vụ phụ thuộc hoặc một bước xử lý gặp sự cố. Ví dụ, ứng dụng có thể đọc cache khi API chính tạm thời không truy cập được, dùng bản sao dự phòng khi kho dữ liệu chính gián đoạn, hoặc trả một phản hồi suy giảm thay cho kết quả đầy đủ. Cơ chế này tăng khả năng phục hồi, nhưng cũng tạo thêm một đường đi của dữ liệu. Nếu đường đi dự phòng bỏ qua kiểm tra đầu vào, kiểm tra quyền, validation dữ liệu hoặc output encoding, lỗi sẵn sàng có thể biến thành lỗ hổng bảo mật.

Trong phạm vi bảo mật dữ liệu đầu vào và đầu ra của ứng dụng, nguyên tắc cần giữ là: **mọi giá trị được sử dụng hoặc trả ra, dù đến từ luồng chính hay luồng fallback, đều phải đi qua các kiểm soát bảo mật tương ứng trước khi được sử dụng**. Fallback có thể thay đổi nguồn dữ liệu hoặc mức độ đầy đủ của kết quả; nó không được làm thay đổi các điều kiện về tính hợp lệ, quyền truy cập và cách mã hóa dữ liệu.

## 1. Vì sao fallback dễ tạo ra lỗ hổng?

Đường đi chính thường được kiểm tra kỹ trong quá trình thiết kế. Khi bổ sung fallback, nhóm phát triển có thể thêm một nhánh xử lý nhanh để tránh lỗi hiển thị hoặc giữ cho API tiếp tục phản hồi. Nhánh này đôi khi trả thẳng dữ liệu cache, giá trị mặc định hoặc thông báo lỗi mà không chạy qua pipeline chung.

Một số tình huống thường gặp:

- API chính trả dữ liệu đã qua schema validation, nhưng khi API lỗi, ứng dụng dùng object từ cache cũ mà không kiểm tra phiên bản schema, tenant, quyền truy cập hoặc thời hạn.
- Bộ phân tích dữ liệu chính từ chối payload lỗi, nhưng nhánh dự phòng dùng parser lỏng hơn hoặc trích xuất bằng regex rồi tiếp tục xử lý.
- Template chính tự động HTML-escape dữ liệu, nhưng trang lỗi hoặc trang fallback nối chuỗi trực tiếp vào HTML.
- API chính tạo response DTO chỉ có trường được phép công khai, nhưng fallback serialize toàn bộ object nội bộ hoặc trả nguyên văn exception.
- Dịch vụ quét tệp không sẵn sàng, nhưng ứng dụng cho phép tải tệp lên hoặc tải tệp xuống như thể tệp đã được kiểm tra.
- Truy vấn chính dùng prepared statement, nhưng nhánh dự phòng dựng câu lệnh SQL hoặc lệnh shell bằng cách nối chuỗi.

Những lỗi này có thể dẫn đến injection, XSS, truy cập chéo tenant, dùng dữ liệu đã hết hạn, rò rỉ thông tin nội bộ hoặc xử lý nội dung tệp chưa được kiểm tra. Chúng thường khó phát hiện vì chỉ xuất hiện khi có timeout, lỗi mạng, cache miss, lỗi parser hoặc một trạng thái suy giảm ít xảy ra.

## 2. Phân biệt lỗi được phép fallback và lỗi phải từ chối

Không phải mọi lỗi đều nên kích hoạt fallback. Trước khi thiết kế nhánh dự phòng, cần phân loại nguyên nhân và xác định hành vi an toàn:

| Loại tình huống | Hành vi phù hợp | Lý do |
|---|---|---|
| Timeout hoặc dịch vụ phụ thuộc tạm thời không sẵn sàng | Có thể dùng nguồn dự phòng đã được phê duyệt, sau đó vẫn kiểm tra dữ liệu và quyền. | Đây là lỗi sẵn sàng; nguồn thay thế có thể đáp ứng cùng hợp đồng dữ liệu. |
| Cache miss hoặc bản sao chính không truy cập được | Có thể dùng cache/bản sao khác nếu kiểm tra được nguồn gốc, phạm vi, độ mới và quyền. | Dữ liệu thay thế có thể cũ hoặc thuộc phạm vi khác. |
| Input không hợp lệ hoặc vi phạm schema | Từ chối yêu cầu; không đổi sang fallback để tiếp tục xử lý. | Fallback không biến một yêu cầu sai thành yêu cầu hợp lệ. |
| Authentication hoặc authorization thất bại | Từ chối theo chính sách bảo mật; không thử nguồn dự phòng với quyền rộng hơn. | Không được dùng fallback để né kiểm tra danh tính hoặc quyền. |
| Dữ liệu nguồn sai định dạng, vi phạm integrity hoặc validation thất bại | Mặc định từ chối; chỉ dùng fallback nếu chính sách xác định rõ trường hợp này và fallback độc lập được kiểm tra đầy đủ. | Dữ liệu lỗi có thể là dấu hiệu tấn công, hỏng dữ liệu hoặc sai lệch giữa các thành phần. |
| Lỗi lập trình hoặc lỗi không dự kiến | Ghi nhận, xử lý bằng phản hồi lỗi an toàn và điều tra; không âm thầm biến thành kết quả thành công. | Bắt mọi exception rồi trả dữ liệu mặc định có thể che giấu lỗi bảo mật. |

Đặc biệt, không nên dùng fallback để xử lý lỗi validation của dữ liệu do người dùng gửi. Ví dụ, nếu người dùng yêu cầu một mã tài nguyên sai định dạng, ứng dụng không nên tự thay bằng mã mặc định rồi trả dữ liệu của tài nguyên khác. Hành vi đó vừa che giấu lỗi đầu vào vừa có thể tạo ra truy cập ngoài ý muốn.

Fallback thường chỉ phù hợp sau khi yêu cầu đã được kiểm tra về cú pháp, kiểu, miền giá trị và quyền ban đầu, và khi nguyên nhân chuyển nhánh thuộc nhóm lỗi đã được cho phép. Sau khi chọn được nguồn dữ liệu, dữ liệu từ nguồn đó vẫn phải được parse, canonicalize khi cần, validate và kiểm tra quyền trước khi sử dụng.

## 3. Pipeline bảo mật phải dùng chung cho luồng chính và fallback

Thiết kế tốt là tách việc chọn nguồn dữ liệu khỏi việc kiểm tra và sử dụng dữ liệu. Hai nhánh có thể lấy dữ liệu từ các nguồn khác nhau, nhưng sau đó hội tụ về cùng một pipeline:

~~~mermaid
flowchart TD
    A[Nhận request] --> B[Parse và kiểm tra giới hạn]
    B --> C[Validate input]
    C --> D[Authenticate và authorize]
    D --> E[Đọc nguồn chính]
    E -->|Thành công| G[Chọn candidate]
    E -->|Lỗi được phép fallback| F[Đọc nguồn dự phòng]
    F --> G
    G --> H[Parse theo hợp đồng]
    H --> I[Canonicalize nếu cần]
    I --> J[Validate dữ liệu và freshness]
    J --> K[Authorize trên tài nguyên thực tế]
    K --> L[Tạo DTO tối thiểu]
    L --> M[Encode / serialize theo sink]
    M --> N[Trả kết quả]
~~~

Các bước kiểm soát có ý nghĩa khác nhau:

1. **Validate request trước khi gọi nguồn:** kiểm tra kiểu, độ dài, định dạng, miền giá trị và giới hạn tài nguyên. Không để fallback nhận một request chưa hợp lệ.
2. **Kiểm tra danh tính và quyền:** xác định principal, tenant và phạm vi hành động trước khi truy cập dữ liệu. Việc dùng nguồn dự phòng không làm thay đổi principal hoặc policy.
3. **Chọn nguồn theo lỗi được phân loại:** chỉ fallback với những lỗi đã được chính sách cho phép. Không bắt mọi lỗi rồi coi như lỗi sẵn sàng.
4. **Parse và canonicalize candidate:** áp dụng parser và quy tắc biểu diễn đã quy định cho cả dữ liệu chính lẫn dữ liệu dự phòng.
5. **Validate candidate:** kiểm tra schema, kiểu, miền giá trị, bất biến nghiệp vụ, nguồn gốc và độ mới.
6. **Kiểm tra quyền trên dữ liệu thực tế:** xác nhận principal có quyền xem hoặc thay đổi tài nguyên được candidate đại diện.
7. **Tạo kết quả có chủ đích:** chuyển dữ liệu sang DTO hoặc mô hình đầu ra chỉ chứa trường được phép.
8. **Encode tại điểm xuất:** dùng serializer hoặc output encoding đúng ngữ cảnh. Không bỏ bước này vì dữ liệu đến từ cache, hằng số hoặc nguồn nội bộ.

Nếu không thể xác nhận dữ liệu fallback đạt các điều kiện cần thiết, ứng dụng phải trả lỗi an toàn hoặc trạng thái suy giảm không chứa dữ liệu nhạy cảm. Giữ sẵn sàng không có nghĩa là phải trả một kết quả không đáng tin cậy.

## 4. Validation áp dụng cho mọi candidate

Candidate là dữ liệu được chọn để tiếp tục xử lý, bất kể đến từ API chính, cache, replica, file cấu hình, giá trị mặc định hay dịch vụ đối tác. Nên xác định một hợp đồng chung và kiểm tra candidate sau khi parse:

- **Schema và kiểu:** trường bắt buộc, kiểu dữ liệu, cấu trúc lồng nhau, phiên bản schema và trường không được hỗ trợ.
- **Kích thước và giới hạn:** độ dài chuỗi, số phần tử, độ sâu lồng nhau, kích thước byte và giới hạn thời gian xử lý.
- **Miền giá trị:** enum, khoảng số, định dạng mã định danh, trạng thái hợp lệ và các quy tắc allowlist.
- **Bất biến nghiệp vụ:** quan hệ giữa các trường, trạng thái chuyển tiếp được phép, tổng tiền, chủ sở hữu hoặc điều kiện nhất quán.
- **Nguồn gốc và phạm vi:** nguồn tạo dữ liệu, tenant, user hoặc đối tượng mà dữ liệu thuộc về.
- **Độ mới:** thời điểm tạo, thời điểm hết hạn, phiên bản và chính sách cho phép dùng dữ liệu cũ.
- **Tính toàn vẹn:** checksum, chữ ký hoặc định danh nội dung nếu hợp đồng yêu cầu.

Không nên chỉ kiểm tra rằng object không null hoặc có đủ một vài trường. Dữ liệu cache có thể đúng cấu trúc nhưng thuộc tenant khác; dữ liệu replica có thể hợp lệ về kiểu nhưng đã bị thu hồi quyền; giá trị mặc định có thể hợp lệ về schema nhưng không phù hợp với trạng thái nghiệp vụ hiện tại.

### 4.1 Cache và dữ liệu cũ

Cache là nguồn fallback phổ biến nhưng có những rủi ro riêng:

- Gắn cache key với đầy đủ phạm vi cần thiết, chẳng hạn tenant, principal hoặc quyền truy cập, thay vì dùng một key chung cho nhiều người dùng.
- Không xem cache key là bằng chứng authorization. Kiểm tra quyền vẫn cần được thực hiện theo policy hiện tại.
- Lưu metadata về thời điểm tạo, thời điểm hết hạn, phiên bản schema và nguồn dữ liệu.
- Có chính sách rõ về stale data: trường nào có thể cũ, cũ tối đa bao lâu và khi nào phải từ chối.
- Khi quyền bị thu hồi hoặc dữ liệu bị xóa, có cơ chế vô hiệu hóa cache và tránh trả bản sao cũ trái với chính sách.
- Nếu cache chứa nội dung do người dùng tạo, tiếp tục xem nội dung đó là dữ liệu không tin cậy khi render hoặc chuyển tiếp.

### 4.2 Giá trị mặc định và cấu hình dự phòng

Giá trị mặc định viết sẵn trong ứng dụng có thể đáng tin hơn dữ liệu từ mạng, nhưng vẫn cần kiểm tra rằng nó phù hợp với schema và ngữ cảnh nghiệp vụ. Một giá trị mặc định không được tự động cấp quyền, chọn tenant, mở rộng phạm vi tìm kiếm hoặc thay thế định danh tài nguyên do người dùng yêu cầu.

Nếu fallback dùng cấu hình cục bộ, hãy kiểm soát quyền ghi file cấu hình, xác thực cấu trúc khi tải cấu hình và quản lý phiên bản. Không dùng một giá trị mặc định chung cho mọi tenant hoặc người dùng khi trường đó có ý nghĩa về quyền hay quyền sở hữu.

## 5. Fallback không được bỏ qua output encoding

Validation xác định candidate có được phép sử dụng hay không. Output encoding bảo đảm giá trị được diễn giải như dữ liệu trong ngữ cảnh đích. Hai việc này không thay thế cho nhau. Dữ liệu đã qua validation vẫn có thể chứa dấu nháy, dấu ngoặc, ký tự phân cách hoặc nội dung do người dùng kiểm soát; nếu đưa vào sai ngữ cảnh, nó có thể trở thành cú pháp thực thi.

Một lỗi phổ biến là template chính có auto-escape nhưng trang fallback được tạo bằng cách nối chuỗi. Một lỗi khác là response thành công dùng JSON serializer trong khi error handler trả JSON bằng cách ghép thông điệp exception vào chuỗi. Cả hai nhánh phải dùng chung lớp render hoặc serializer đã được kiểm soát.

| Ngữ cảnh xuất | Hành vi an toàn cho kết quả fallback | Hành vi cần tránh |
|---|---|---|
| HTML text | Dùng template engine auto-escape hoặc API DOM như textContent. | Nối trực tiếp dữ liệu fallback vào innerHTML. |
| HTML attribute | Để template engine encode attribute; chỉ dùng tên attribute cố định và an toàn. | Chèn dữ liệu vào onclick, onerror hoặc attribute có khả năng thực thi. |
| URL | Parse URL, kiểm tra scheme/host/đích theo allowlist, encode từng thành phần và encode attribute HTML nếu URL được đặt trong HTML. | Chỉ escape HTML hoặc nối URL tùy ý từ dữ liệu fallback. |
| JavaScript | Tránh nội suy dữ liệu vào mã nguồn; chuyển dữ liệu bằng JSON an toàn hoặc DOM API. | Tạo đoạn script hoặc event handler bằng cách ghép chuỗi. |
| JSON | Dùng JSON serializer với Content-Type chính xác; tạo DTO chỉ gồm trường được phép. | Tự ghép JSON hoặc trả nguyên object lỗi nội bộ. |
| SQL | Dùng prepared statement/query parameter cho dữ liệu; allowlist tên bảng hoặc cột nếu phải chọn động. | Dùng chuỗi truy vấn khác ở nhánh fallback và nối input vào SQL. |
| Shell/process | Gọi executable cố định bằng API truyền mảng đối số; kiểm tra từng argument và quyền gọi. | Tạo command string từ input hoặc từ thông báo lỗi. |
| Log | Dùng structured logging, escape CR/LF theo định dạng và che secret. | Ghi nguyên văn dữ liệu hoặc exception có thể chứa token, cookie và thông tin cá nhân. |

Output encoding phải được thực hiện tại điểm xuất và theo đúng ngữ cảnh. Không lưu một chuỗi đã HTML-escape trong cache rồi dùng lại ở JavaScript, URL hoặc JSON. Không đánh dấu dữ liệu là “đã an toàn” bằng một cờ chung. Nếu lưu dạng đã mã hóa cho một giao thức cụ thể, phải ràng buộc rõ với ngữ cảnh đó và tránh encode lặp gây thay đổi nội dung.

### 5.1 HTML và XSS trong trang fallback

Trang lỗi, trang bảo trì và thông báo suy giảm cũng là giao diện có thể nhận dữ liệu không tin cậy. Các giá trị như tên dịch vụ, tham số request, mã tài nguyên, tên tệp hoặc thông điệp từ upstream không nên được chèn trực tiếp vào HTML.

Hãy dùng template engine có auto-escaping cho text và attribute, hoặc đặt nội dung bằng textContent. Nếu cần hiển thị HTML do người dùng tạo, phải dùng HTML sanitizer có allowlist được duy trì tốt và vẫn đặt kết quả vào đúng ngữ cảnh. Không dùng regex hoặc một vài thao tác thay chuỗi để làm sanitizer.

### 5.2 JSON và thông báo lỗi

API fallback nên trả một cấu trúc lỗi ổn định, ví dụ mã lỗi, thông điệp chung và mã tương quan. Serializer JSON chịu trách nhiệm escape ký tự theo cú pháp JSON. Tuy nhiên, việc serialize thành JSON không cho phép trả mọi trường nội bộ: cần loại bỏ stack trace, câu truy vấn, đường dẫn máy chủ, token và dữ liệu nhạy cảm.

Không đưa exception message trực tiếp vào response vì thông điệp có thể chứa input, URL nội bộ, tên bảng hoặc thông tin xác thực. Ghi chi tiết lỗi vào hệ thống quan sát có kiểm soát và trả thông báo an toàn cho client.

### 5.3 URL và chuyển hướng dự phòng

Một trang fallback có thể chuyển người dùng đến trang đăng nhập, trang trạng thái hoặc một dịch vụ thay thế. Đích chuyển hướng phải được xác định bằng cấu hình tin cậy hoặc allowlist. Không dùng URL do client gửi hoặc URL lấy từ exception mà chưa parse và kiểm tra scheme, host, port và chính sách redirect.

Nếu URL được hiển thị trong liên kết HTML, phải kiểm tra URL theo chính sách trước, rồi encode cho attribute HTML. URL validation và HTML attribute encoding là hai lớp bảo vệ riêng.

## 6. Không hạ thấp kiểm soát ở các quy trình nhạy cảm

Trong một số quy trình, fallback không an toàn có thể tạo hậu quả nghiêm trọng hơn việc tạm thời không cung cấp chức năng:

- **Đăng nhập và phân quyền:** không fallback sang tài khoản mặc định, session cũ hoặc policy cho phép rộng hơn khi dịch vụ danh tính lỗi. Nếu không xác minh được danh tính hay quyền, từ chối thao tác cần bảo vệ.
- **Thanh toán và giao dịch:** không dùng giá, hạn mức hoặc trạng thái cũ vượt quá thời gian cho phép; không tự xác nhận giao dịch khi dịch vụ kiểm tra rủi ro hoặc sổ cái không sẵn sàng.
- **Upload và tải tệp:** nếu dịch vụ quét malware hoặc kiểm tra định dạng không sẵn sàng, giữ tệp ở trạng thái cách ly hoặc từ chối phục vụ. Không coi “không quét được” là “đã sạch”.
- **Xử lý archive:** fallback parser không được bỏ kiểm tra đường dẫn, symlink, kích thước sau giải nén và số lượng entry.
- **Truy vấn dữ liệu:** nhánh dự phòng phải giữ điều kiện tenant và quyền truy cập. Không bỏ bộ lọc quyền chỉ để có kết quả.
- **Thực thi tiến trình:** nếu lệnh chính lỗi, không gọi một shell command khác được tạo từ input chưa kiểm tra. Mọi argument vẫn phải qua validation và được truyền bằng API an toàn.

Khi không thể đáp ứng điều kiện bảo mật tối thiểu, chọn trạng thái từ chối an toàn hoặc phản hồi suy giảm không chứa dữ liệu nhạy cảm. Cần thông báo rõ chức năng nào tạm thời không khả dụng để người dùng hoặc hệ thống gọi có thể thử lại theo chính sách.

## 7. Mẫu triển khai: chọn nguồn trước, kiểm tra candidate sau

Ví dụ giả mã dưới đây minh họa việc chỉ fallback cho lỗi sẵn sàng đã biết. Candidate sau khi được chọn luôn đi qua parser, canonicalization, validation và authorization chung:

~~~text
function getAccount(request, principal):
    input = validateAccountRequest(request)
    authorizeAccountLookup(principal, input.accountId)

    try:
        rawCandidate = primaryStore.read(input.accountId)
    catch error:
        if not isApprovedAvailabilityError(error):
            raise safeServiceError()
        rawCandidate = fallbackCache.read(input.accountId)

    parsed = parseAccountAccordingToContract(rawCandidate)
    canonical = canonicalizeAccountFields(parsed)
    validateAccountSchemaAndRules(canonical)
    validateFreshnessAndProvenance(canonical)
    authorizeAccountRead(principal, canonical)

    responseDto = createPublicAccountDto(canonical)
    return jsonSerializer(responseDto)
~~~

Mẫu này có một số điểm cần giữ:

- Validation của request diễn ra trước khi truy cập nguồn chính hoặc nguồn dự phòng.
- Chỉ lỗi sẵn sàng được xác định rõ mới chuyển sang fallback.
- Lỗi parse hoặc validation của candidate không bị bắt chung rồi biến thành thành công.
- Candidate từ cache vẫn được kiểm tra schema, freshness, provenance và quyền.
- DTO giới hạn trường được trả ra; JSON serializer chịu trách nhiệm mã hóa cú pháp.

Trong hệ thống thực tế, cần bổ sung timeout, retry có giới hạn, circuit breaker, cancellation và giới hạn tài nguyên phù hợp. Các cơ chế này điều khiển khả năng phục hồi và tải hệ thống; chúng không thay thế validation hoặc authorization.

## 8. Xử lý exception và ghi log an toàn

Error handler là một điểm xuất dữ liệu và cũng là một nơi có thể làm lộ thông tin. Khi fallback được kích hoạt, nên ghi nhận nguyên nhân ở phía server nhưng chỉ trả nội dung đã được thiết kế cho client.

- Bắt loại exception cụ thể mà ứng dụng dự kiến xử lý; không dùng catch all để che mọi lỗi.
- Phân biệt timeout, lỗi kết nối, lỗi xác thực, lỗi phân quyền, lỗi dữ liệu và lỗi lập trình.
- Không ghi toàn bộ request, header hoặc exception nếu chúng có thể chứa mật khẩu, token, cookie, khóa API hay dữ liệu cá nhân.
- Dùng structured logging để lưu mã lỗi, tên nguồn, trạng thái fallback, thời gian xử lý và correlation ID.
- Escape hoặc xử lý CR/LF theo định dạng log để dữ liệu đầu vào không thể giả mạo dòng log.
- Không đưa stack trace, đường dẫn nội bộ, câu truy vấn hay tên lớp vào response công khai.
- Đặt cảnh báo khi fallback tăng bất thường, dữ liệu cache quá cũ, validation thất bại hoặc nhiều nguồn cùng không sẵn sàng.

Log nên cho phép đội vận hành phân biệt request thành công từ nguồn chính với request thành công nhờ fallback. Không ghi dữ liệu nhạy cảm chỉ để phục vụ việc chẩn đoán; dùng định danh tương quan và thông tin trạng thái đã được chọn lọc.

## 9. Kiểm thử các nhánh fallback như một phần của bề mặt tấn công

Kiểm thử chỉ đường đi thành công sẽ bỏ sót các lỗi chỉ xuất hiện khi nguồn chính không hoạt động. Mỗi endpoint hoặc luồng xử lý có fallback nên có kiểm thử cho cả nguồn chính, nguồn dự phòng và trạng thái không thể phục hồi:

| Tình huống | Điều cần xác minh |
|---|---|
| Nguồn chính thành công | Request và candidate đều được validate; authorization và output encoding được áp dụng. |
| Timeout và dùng cache | Candidate cache qua cùng pipeline; kiểm tra tenant, quyền, schema và độ mới. |
| Cache miss | Trả trạng thái được định nghĩa; không tự tạo dữ liệu hoặc quyền mặc định không an toàn. |
| Candidate dự phòng sai schema | Từ chối an toàn; không serialize hoặc sử dụng candidate lỗi. |
| Request không hợp lệ | Bị từ chối trước khi gọi fallback; không thay input sai bằng giá trị mặc định. |
| Authentication/authorization thất bại | Không thử nguồn dự phòng với danh tính hoặc quyền khác. |
| Dữ liệu cũ hoặc quyền đã bị thu hồi | Không trả dữ liệu trái chính sách; cache invalidation và kiểm tra quyền hoạt động. |
| Exception chứa secret | Response không lộ chi tiết; log được che và có correlation ID. |
| Chuỗi XSS hoặc ký tự điều khiển trong dữ liệu | HTML/JS/URL/JSON/log vẫn được xử lý theo đúng ngữ cảnh. |
| Lỗi dịch vụ quét tệp | Tệp ở trạng thái cách ly hoặc bị từ chối; không được coi là đã kiểm tra. |
| Lỗi liên tiếp và retry | Không tạo vòng lặp fallback, retry vô hạn hoặc cạn tài nguyên. |

Ngoài kiểm thử chức năng, nên có kiểm thử hợp đồng giữa nguồn chính và nguồn dự phòng để bảo đảm chúng cung cấp cùng schema hoặc các phiên bản được hỗ trợ rõ ràng. Kiểm thử bảo mật cần xác nhận không có nhánh nào bỏ qua validation, authorization, DTO filtering, serializer hoặc output encoding.

## 10. Checklist review

- [ ] Đã phân loại lỗi nào được phép kích hoạt fallback và lỗi nào phải từ chối.
- [ ] Input được validate và request được authorize trước khi gọi nguồn dữ liệu.
- [ ] Fallback không thay thế request sai bằng giá trị mặc định để tiếp tục xử lý.
- [ ] Mọi candidate đều được parse theo hợp đồng và validate độc lập.
- [ ] Cache/bản sao có kiểm tra tenant, provenance, schema, freshness và quyền hiện tại.
- [ ] Dữ liệu fallback không được tin cậy chỉ vì đến từ nội bộ hoặc được lưu cục bộ.
- [ ] Authorization được thực hiện trên tài nguyên thực tế trước khi trả hoặc thay đổi dữ liệu.
- [ ] Response được tạo từ DTO giới hạn trường, không serialize trực tiếp object nội bộ.
- [ ] HTML, JavaScript, URL, JSON, SQL, shell và log được bảo vệ theo đúng ngữ cảnh.
- [ ] Exception không bị trả nguyên văn cho client hoặc ghi log cùng secret.
- [ ] Upload và xử lý tệp vẫn yêu cầu kiểm tra định dạng, nội dung và trạng thái quét.
- [ ] Các nhánh timeout, cache miss, dữ liệu lỗi, quyền bị thu hồi và lỗi lặp đã được kiểm thử.

Fallback chỉ giúp ứng dụng phục hồi khi nguồn thay thế đáp ứng cùng yêu cầu bảo mật của luồng chính. Nếu không thể xác minh candidate hoặc không thể encode đầu ra đúng cách, ứng dụng cần từ chối an toàn hay trả trạng thái suy giảm không chứa dữ liệu nhạy cảm. Mọi nhánh xử lý đều phải giữ nguyên validation, authorization và output encoding theo ngữ cảnh.
