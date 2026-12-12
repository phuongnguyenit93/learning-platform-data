# Chuẩn hóa trước khi so sánh hoặc áp dụng policy

Canonicalization là quá trình đưa những biểu diễn khác nhau của cùng một giá trị về một dạng chuẩn theo quy tắc đã xác định. Ứng dụng cần chuẩn hóa trước khi so sánh, tra cứu, kiểm tra allowlist/denylist hoặc áp dụng policy, vì cùng một tài nguyên có thể được biểu diễn theo nhiều cách.

Nếu một tầng kiểm tra chuỗi thô còn tầng sau giải mã, đổi chữ hoa/thường hoặc phân giải đường dẫn, hai tầng có thể đưa ra quyết định khác nhau. Kết quả là một giá trị bị policy từ chối ở dạng này nhưng lại được chấp nhận sau khi biến đổi, hoặc ứng dụng kiểm tra một tài nguyên rồi thao tác trên tài nguyên khác.

Canonicalization phải gắn với ý nghĩa của từng loại dữ liệu. Không có một hàm normalize chung an toàn cho mọi chuỗi. Hãy xác định dạng chuẩn, thứ tự parse/giải mã, phép biến đổi được phép và điểm sử dụng cuối cùng trước khi viết policy.

## Kết quả học tập

Sau bài này, bạn có thể:

- Giải thích vì sao phải chuẩn hóa trước khi so sánh hoặc áp dụng policy.
- Phân biệt parsing, decoding, canonicalization, validation và output encoding.
- Xây dựng dạng chuẩn cho URL, hostname, địa chỉ IP, Unicode, identifier và đường dẫn tệp theo đúng ngữ nghĩa.
- Tránh double decoding, path traversal, bypass allowlist và khác biệt diễn giải giữa proxy, framework và ứng dụng.
- Áp dụng cùng một thuật toán cho dữ liệu đầu vào và các giá trị trong policy.
- Thiết kế kiểm thử để phát hiện các biểu diễn tương đương, trường hợp biên và khác biệt giữa các tầng.

## 1. Vì sao phải chuẩn hóa trước khi so sánh

Một policy thường so sánh dữ liệu với một tập giá trị hoặc điều kiện: host nào được phép, thư mục nào được truy cập, username nào đã tồn tại, scheme nào được chấp nhận, IP nào thuộc mạng tin cậy, hoặc tên tài nguyên nào được phép thao tác.

Phép so sánh chỉ đáng tin cậy nếu hai phía được biểu diễn theo cùng quy tắc. Ví dụ, một hostname có thể xuất hiện với chữ hoa hoặc chữ thường; một URL có thể chứa percent-encoding; một tên Unicode có thể có dạng ký tự dựng sẵn hoặc ký tự cơ sở đi cùng dấu kết hợp. Nếu policy so sánh chuỗi thô, các dạng biểu diễn khác nhau có thể né được phép kiểm tra dù chúng có cùng ý nghĩa ở tầng tiêu thụ.

Hãy xét policy chỉ cho phép truy cập vào thư mục lưu trữ:

~~~text
Allowed root: /srv/app/uploads
Requested path: /srv/app/uploads/../secrets/key.txt
~~~

Nếu kiểm tra chỉ dựa vào việc chuỗi bắt đầu bằng /srv/app/uploads, ứng dụng có thể chấp nhận đường dẫn rồi hệ điều hành phân giải thành /srv/app/secrets/key.txt. Kiểm tra đã áp dụng trên biểu diễn chưa được phân giải, trong khi thao tác file dùng một đường dẫn khác.

Quy tắc cốt lõi là:

1. Parse dữ liệu theo định dạng đã công bố.
2. Giải mã lớp truyền tải đúng một lần tại tầng chịu trách nhiệm.
3. Canonicalize theo ngữ nghĩa của trường.
4. Validate dạng chuẩn và miền giá trị.
5. So sánh hoặc áp dụng policy trên dạng chuẩn.
6. Thực hiện thao tác bằng chính giá trị đã được kiểm tra, với API phù hợp.

Nếu thao tác cuối cùng lại diễn giải hoặc biến đổi giá trị theo cách khác, cần giải quyết khác biệt đó trước khi coi policy là có hiệu lực.

### Ví dụ về các dạng biểu diễn tương đương

| Loại dữ liệu | Các dạng có thể gặp | Rủi ro khi so sánh chuỗi thô |
|---|---|---|
| Hostname | EXAMPLE.COM, example.com | Bỏ qua khác biệt hoa/thường theo quy tắc DNS |
| URL path | /a/../admin, /admin | Kiểm tra prefix trước khi loại dot segment |
| Percent-encoding | %2e%2e và .. | Kiểm tra trước giải mã có thể bỏ sót đường dẫn thực |
| Unicode | Ký tự dựng sẵn và ký tự kết hợp | Hai tên nhìn giống nhau nhưng có byte khác nhau |
| Địa chỉ IP | Các dạng văn bản của cùng địa chỉ | Policy và thư viện mạng diễn giải không thống nhất |
| UUID | Chữ hoa hoặc chữ thường | So sánh chuỗi có thể coi cùng ID là hai giá trị |
| Đường dẫn Windows | Dấu gạch chéo xuôi hoặc ngược | Một tầng kiểm tra một dạng, hệ điều hành hiểu dạng khác |

Không phải mọi dạng nhìn giống nhau đều có cùng ý nghĩa. Canonicalization cần dựa trên tiêu chuẩn và semantics của loại dữ liệu, không dựa vào cảm nhận thị giác.

## 2. Phân biệt parsing, decoding, canonicalization và validation

Các bước này liên quan nhưng không đồng nghĩa:

| Bước | Vai trò | Ví dụ |
|---|---|---|
| Parsing | Chuyển dữ liệu từ định dạng truyền tải thành cấu trúc có kiểu | Parse request URL thành scheme, host, path và query |
| Decoding | Giải mã biểu diễn của một lớp định dạng | Percent-decode path segment hoặc giải mã escape trong JSON |
| Canonicalization | Chọn một biểu diễn chuẩn duy nhất cho cùng ngữ nghĩa | Chuẩn hóa hostname về chữ thường và IDNA ASCII |
| Validation | Kiểm tra giá trị có đáp ứng schema và quy tắc nghiệp vụ | Từ chối scheme ngoài HTTPS hoặc host ngoài allowlist |
| Authorization/policy | Quyết định actor được phép thực hiện hành động trên tài nguyên | Cho phép user đọc tài liệu trong tenant của mình |
| Output encoding | Biểu diễn dữ liệu an toàn trong ngữ cảnh đầu ra | Encode HTML attribute khi hiển thị URL |

Canonicalization không tự quyết định giá trị có được phép hay không. Nó làm cho phép so sánh có ý nghĩa nhất quán. Validation và policy vẫn phải được thực hiện sau đó.

Ví dụ, chuyển hostname về chữ thường không có nghĩa host đó được phép. Chuẩn hóa đường dẫn không cấp quyền đọc file. Parse UUID thành công không chứng minh actor có quyền truy cập bản ghi.

## 3. Xác định hợp đồng canonicalization

Trước khi viết hàm chuẩn hóa, hãy trả lời các câu hỏi sau cho từng trường:

- **Kiểu dữ liệu:** Đây là URL, hostname, IP, filesystem path, username, email, UUID hay chuỗi văn bản tự do?
- **Ngữ nghĩa tương đương:** Những biểu diễn nào được xem là cùng một giá trị theo yêu cầu sản phẩm?
- **Nguồn encoding:** Lớp nào giải mã percent-encoding, Unicode escape, form encoding hoặc encoding riêng?
- **Thứ tự:** Parse và decode ở tầng nào, canonicalize trước hay sau bước nào, và policy chạy trên giá trị nào?
- **Case sensitivity:** Giá trị có phân biệt chữ hoa/thường không?
- **Unicode:** Có dùng NFC, NFKC hoặc quy tắc khác không? Tại sao?
- **Dấu phân cách và dot segment:** Có quy tắc chuẩn cho slash, backslash, dấu chấm, port hoặc dấu chấm cuối hostname không?
- **Tính ổn định:** Phiên bản thuật toán có được cố định giữa các dịch vụ và policy không?
- **Giá trị lỗi:** Dạng không thể parse hoặc không thể chuẩn hóa sẽ bị từ chối như thế nào?

Hãy định nghĩa một hàm chuẩn hóa riêng cho từng kiểu dữ liệu thay vì tạo hàm chung nhận bất kỳ chuỗi nào. Tên hàm nên thể hiện ngữ nghĩa, chẳng hạn canonicalizeHost, canonicalizeUuid hoặc resolveUploadPath.

### Các thuộc tính nên có

Một thuật toán canonicalization đáng tin cậy thường có các thuộc tính:

- **Deterministic:** Cùng một đầu vào và cùng phiên bản quy tắc luôn cho cùng kết quả.
- **Idempotent:** Chuẩn hóa một giá trị đã chuẩn hóa không làm nó thay đổi thêm.
- **Explicit:** Mọi phép biến đổi đều được định nghĩa; không phụ thuộc ngầm vào locale hoặc cấu hình máy.
- **Consistent:** Giá trị request và giá trị policy được xử lý bằng cùng quy tắc.
- **Fail closed:** Nếu không parse hoặc không chuẩn hóa được, từ chối thay vì đoán.
- **Traceable:** Có thể biết phiên bản quy tắc nào đã được dùng khi kiểm tra và khi vận hành policy.

Idempotence có thể biểu diễn như sau:

\[
C(C(x)) = C(x)
\]

Trong đó C là hàm canonicalization. Tính chất này giúp phát hiện pipeline vô tình tiếp tục biến đổi giá trị qua nhiều tầng. Tuy nhiên, idempotence không chứng minh thuật toán đúng về mặt nghiệp vụ; một phép biến đổi sai vẫn có thể idempotent.

## 4. Thứ tự giải mã và chống double decoding

Một lỗi phổ biến là kiểm tra chuỗi trước khi mọi lớp encoding được xử lý, hoặc để nhiều tầng cùng giải mã một giá trị.

Ví dụ, chuỗi percent-encoded sau:

~~~text
%252e%252e%252fadmin
~~~

Sau một lần percent-decode sẽ thành:

~~~text
%2e%2e%2fadmin
~~~

Nếu một tầng khác decode thêm lần nữa, nó trở thành:

~~~text
../admin
~~~

Một filter kiểm tra chuỗi sau lần decode đầu có thể không thấy dấu chấm và slash thật. Tầng sau lại nhìn thấy đường dẫn traversal.

### Quy tắc xử lý

- Xác định parser nào chịu trách nhiệm giải mã mỗi lớp. Router xử lý URL path, form parser xử lý form encoding, JSON parser xử lý escape của JSON.
- Giải mã đúng số lần mà định dạng quy định. Không gọi decode lần nữa chỉ để “chắc chắn”.
- Không giải mã đệ quy cho tới khi chuỗi không còn ký tự phần trăm. Chuỗi phần trăm có thể là dữ liệu hợp lệ trong một số ngữ cảnh.
- Sau parse/decode, canonicalize và validate dạng chuẩn. Nếu dạng còn mơ hồ hoặc có encoding không được phép, từ chối.
- Truyền giá trị đã parse có kiểu qua các lớp. Hạn chế truyền chuỗi thô rồi để mỗi lớp tự decode.
- Đảm bảo proxy, gateway, framework và ứng dụng có cùng kỳ vọng về path normalization và dấu phân cách.

### Field lặp và parser khác nhau

Canonicalization không thể sửa một request mà các tầng đã parse thành các cấu trúc khác nhau. Ví dụ, query có hai tham số cùng tên có thể được gateway chọn giá trị đầu, framework chọn giá trị cuối hoặc ứng dụng nhận một mảng. Với trường dùng cho policy như redirect target, tenant ID hoặc role, hãy quy định chỉ một giá trị và từ chối field lặp.

Nếu proxy và backend có thể diễn giải URL khác nhau, cần kiểm tra cấu hình thực tế của cả chuỗi xử lý. Một policy ở backend không bảo vệ được request nếu proxy định tuyến tới một tài nguyên khác trước đó.

## 5. Canonicalize URL trước khi áp dụng policy

URL là cấu trúc gồm scheme, authority, host, port, path, query và fragment. Không nên kiểm tra URL bằng phép nối chuỗi hoặc regex đơn giản. Hãy parse bằng thư viện URL của nền tảng, rồi áp dụng quy tắc cho từng thành phần.

### Hostname

Tên miền DNS không phân biệt chữ hoa và chữ thường. Một dạng chuẩn thường gồm:

1. Parse hostname theo URL parser.
2. Chuyển hostname Unicode về dạng ASCII theo IDNA policy được hỗ trợ.
3. Chuẩn hóa chữ thường.
4. Xử lý dấu chấm cuối theo quy tắc DNS và policy của ứng dụng.
5. So sánh host chính xác với allowlist đã được canonicalize theo cùng thuật toán.

Không dùng phép kiểm tra kiểu endsWith("example.com") nếu chưa kiểm tra ranh giới nhãn. Chuỗi evil-example.com hoặc example.com.attacker.invalid không phải subdomain hợp lệ của example.com. Nếu cho phép subdomain, kiểm tra hostname bằng phép so sánh nhãn, ví dụ host bằng example.com hoặc kết thúc bằng .example.com.

Hostname canonicalization không thay thế việc kiểm soát DNS resolution hoặc SSRF. Một host được phép có thể phân giải tới IP nội bộ hoặc thay đổi DNS theo thời gian. Nếu server sẽ kết nối tới host, cần policy riêng cho địa chỉ IP đã phân giải, redirect, proxy và dải mạng được phép.

### Scheme và port

Scheme thường được chuẩn hóa về chữ thường khi parse URL. Policy nên kiểm tra scheme sau parse, ví dụ chỉ cho phép HTTPS. Port mặc định có thể được parser biểu diễn theo cách khác với port được ghi rõ; nếu policy xem hai URL có cùng endpoint là tương đương, hãy dùng port hiệu lực sau parse để so sánh.

Không loại bỏ port tùy tiện. HTTPS port 443 và HTTPS port 8443 có thể là hai dịch vụ khác nhau. Policy cần nói rõ port nào được phép.

### Path và query

URL parser có thể chuẩn hóa dot segment trong path, nhưng quy tắc percent-encoding, slash và backslash có thể khác giữa proxy, server và framework. Hãy kiểm tra theo đúng parser và routing stack thực tế. Không tự decode thêm sau khi parser đã xử lý.

Query parameter có thể lặp và thứ tự có thể có ý nghĩa tùy API. Chỉ sắp xếp lại query khi hợp đồng xác định thứ tự không mang ý nghĩa. Không loại bỏ tham số trùng hoặc đổi cách viết một cách tùy tiện nếu server đích diễn giải khác.

### Ví dụ kiểm tra redirect

~~~javascript
const target = new URL(input.returnUrl);

const host = target.hostname.toLowerCase();
const allowed = allowedHosts.has(host);

if (
  target.protocol !== "https:" ||
  !allowed ||
  target.username !== "" ||
  target.password !== "" ||
  !allowedPorts.has(target.port || "443")
) {
  throw new Error("Redirect target is not allowed");
}

return target.href;
~~~

Ví dụ này giả định allowedHosts và allowedPorts đã được chuẩn hóa theo cùng quy tắc, và URL parser của runtime là parser chuẩn cho ứng dụng. Nếu cho phép subdomain, dùng phép kiểm tra nhãn DNS chính xác. Nếu redirect tới URL tương đối, định nghĩa riêng cách resolve với base URL đáng tin cậy. Không dùng URL do client gửi làm base URL cho chính nó.

## 6. Unicode: chuẩn hóa theo ý nghĩa trường

Unicode cho phép một số ký tự được biểu diễn theo nhiều chuỗi code point. Ví dụ, một chữ có dấu có thể được biểu diễn bằng ký tự dựng sẵn hoặc ký tự cơ sở cộng dấu kết hợp. Hai chuỗi có thể trông giống nhau nhưng khác byte.

### NFC và NFKC

- **NFC** kết hợp các chuỗi tương đương về dạng composed khi có thể. Đây thường là lựa chọn phù hợp khi muốn so sánh văn bản Unicode theo dạng chuẩn mà vẫn giữ tương đối sát ý nghĩa ký tự.
- **NFKC** áp dụng thêm các phép tương thích, có thể gộp ký tự full-width, ligature hoặc dạng trình bày. Điều này có thể hữu ích cho một số trường tìm kiếm hoặc định danh, nhưng cũng có thể làm thay đổi ý nghĩa và phân biệt mà sản phẩm muốn giữ.

Không chọn NFKC chỉ vì nó “mạnh hơn”. Với username, account name hoặc identifier, hãy xác định chính sách rõ ràng, cân nhắc Unicode security profile và confusable characters. Chuẩn hóa Unicode không loại bỏ hoàn toàn ký tự nhìn giống nhau giữa các bảng chữ cái.

### Case folding và locale

Chuyển chữ thường bằng hàm phụ thuộc locale có thể tạo kết quả khác nhau theo môi trường. Với identifier không phân biệt hoa thường, dùng quy tắc case folding được quy định cho loại trường đó, không dùng tùy tiện hàm lowercase theo locale của máy.

Email cũng cần chính sách riêng: domain không phân biệt hoa thường theo DNS, nhưng local part có quy tắc kỹ thuật phức tạp và hệ thống mail có thể xử lý khác nhau. Không tự lowercase toàn bộ email rồi coi đó là canonicalization đúng cho mọi nhà cung cấp.

### Bảo toàn giá trị hiển thị

Nếu cần canonicalize username để so sánh, có thể lưu cả giá trị hiển thị ban đầu và khóa so sánh chuẩn hóa, với quy tắc rõ ràng. Không ghi đè dữ liệu hiển thị bằng dạng chuẩn nếu điều đó làm mất cách viết người dùng mong muốn.

Ví dụ:

~~~text
displayName = originalUserInput
comparisonKey = canonicalizeUsername(originalUserInput)
~~~

Unique constraint nên đặt trên comparisonKey nếu chính sách định danh coi các dạng chuẩn hóa tương đương là cùng một username. Cần xử lý race condition tại database, không chỉ kiểm tra trước khi insert.

## 7. Địa chỉ IP và policy mạng

Địa chỉ IP thường được nhận dưới dạng văn bản nhưng policy mạng nên áp dụng trên dạng địa chỉ đã parse thành cấu trúc nhị phân.

### IPv4 và IPv6

Một địa chỉ có thể có nhiều cách viết hợp lệ, đặc biệt với IPv6: chữ hex hoa/thường, nhóm số 0 có thể được rút gọn và có quy tắc biểu diễn chuẩn. Hãy dùng thư viện IP parser để chuyển sang dạng nhị phân hoặc đối tượng địa chỉ, sau đó so sánh với CIDR đã parse.

Không tự parse IP bằng regex hoặc chia chuỗi theo dấu chấm/colon. Một số runtime hỗ trợ dạng IPv4 rút gọn hoặc biểu diễn đặc biệt; nếu ứng dụng chỉ cho phép IPv4 dotted-decimal chuẩn, hãy yêu cầu đúng dạng đó theo parser và từ chối dạng khác.

### IPv4-mapped IPv6

Một địa chỉ IPv4 có thể được biểu diễn dưới dạng IPv4-mapped IPv6 trong một số API mạng. Nếu policy áp dụng cho cả IPv4 và IPv6, hãy xác định cách xử lý loại địa chỉ này. Một tầng có thể coi địa chỉ là IPv6, tầng khác chuyển thành IPv4; policy CIDR phải nhất quán.

### Không tin header proxy tùy ý

Các header như X-Forwarded-For hoặc Forwarded có thể chứa địa chỉ do client cung cấp. Chỉ đọc chúng từ proxy đáng tin cậy đã cấu hình; parse danh sách theo đúng quy tắc và xác định địa chỉ client theo chuỗi proxy tin cậy. Canonicalize địa chỉ trước khi so sánh với policy mạng, nhưng đừng để client tự khai báo IP được dùng cho authorization hoặc rate limiting.

## 8. Đường dẫn tệp: canonicalize trước khi kiểm tra thư mục

Đường dẫn là một trong những trường hợp canonicalization có tác động trực tiếp tới bảo mật. Hệ điều hành và filesystem có thể hiểu dấu phân cách, dot segment, symbolic link, tên dành riêng và case sensitivity theo quy tắc riêng.

Một kiểm tra chuỗi đơn giản như “đường dẫn bắt đầu bằng thư mục upload” không đủ để ngăn path traversal.

### Các dạng cần chú ý

- Dot segment: ../ hoặc ./.
- Percent-encoded separator hoặc dot: %2f, %5c, %2e.
- Dấu phân cách Windows: backslash và slash.
- Đường dẫn tuyệt đối hoặc drive prefix như C:.
- UNC path hoặc network share.
- Tên có dấu chấm/khoảng trắng cuối có thể được filesystem xử lý đặc biệt.
- Symbolic link trỏ ra ngoài thư mục gốc.
- Khác biệt case sensitivity giữa filesystem và phép so sánh trong ứng dụng.

### Cách xử lý

Ưu tiên thiết kế trong đó client gửi một storage key do server cấp thay vì đường dẫn tùy ý. Server ánh xạ key sang vị trí lưu trữ riêng, không ghép tên client trực tiếp vào filesystem path.

Nếu nghiệp vụ thật sự cần nhận một đường dẫn tương đối:

1. Parse theo quy tắc của hệ điều hành/runtime triển khai.
2. Từ chối đường dẫn tuyệt đối, drive prefix, UNC path và thành phần không được phép.
3. Resolve đường dẫn dựa trên thư mục gốc cố định.
4. Kiểm tra đường dẫn đã resolve nằm bên trong root theo phép so sánh path-aware, không dùng string prefix đơn giản.
5. Xem xét symbolic link và quyền filesystem; đảm bảo thao tác mở file dùng đúng đối tượng đã kiểm tra.
6. Áp dụng quyền truy cập và giới hạn loại thao tác trên file.

Ví dụ giả mã:

~~~text
root = realPath(configuredUploadRoot)
candidate = resolve(root, validatedRelativePath)
resolved = realPath(candidate)

if not isWithinDirectory(resolved, root):
    reject()

openFileSafely(resolved)
~~~

Đây là mô tả nguyên tắc, không phải một triển khai hoàn chỉnh. Hàm realPath có thể thất bại nếu file chưa tồn tại; kiểm tra symlink và race condition cần API filesystem phù hợp. Giữa bước kiểm tra và bước mở file, một tiến trình khác có thể thay symlink hoặc entry. Với hệ thống nhạy cảm, dùng API mở tương đối với directory handle (chẳng hạn openat với cờ phù hợp trên nền tảng hỗ trợ), tránh theo symlink ngoài ý muốn và thao tác trên file descriptor đã mở.

### Giải nén archive

Khi giải nén ZIP hoặc archive khác, mỗi entry có thể chứa đường dẫn tương đối, dấu phân cách khác nền tảng hoặc dot segment. Canonicalize từng entry theo quy tắc filesystem đích và xác minh nó nằm trong thư mục giải nén. Không tin tên entry chỉ vì archive đã được tải lên từ người dùng hợp lệ. Giới hạn số entry, tổng kích thước sau giải nén, tỷ lệ nén và thời gian xử lý để giảm zip bomb.

## 9. Áp dụng cùng canonicalization cho policy và dữ liệu

Một lỗi tinh vi là chuẩn hóa request nhưng giữ policy ở dạng thô, hoặc ngược lại. Ví dụ, request hostname được lowercase và IDNA-convert, trong khi allowlist chứa Unicode chưa được chuyển đổi. Phép so sánh có thể thất bại hoặc tạo ngoại lệ ngoài dự kiến.

Hãy tạo một quy trình quản lý policy:

1. Khi policy được nhập hoặc cấu hình, parse và canonicalize giá trị policy bằng cùng thư viện và phiên bản với request.
2. Validate policy trước khi kích hoạt. Từ chối entry mơ hồ hoặc không thể chuẩn hóa.
3. Lưu dạng chuẩn hoặc lưu cả raw value và canonical value để phục vụ audit.
4. Khi request đến, canonicalize theo cùng quy tắc.
5. So sánh canonical value với canonical policy value.
6. Khi cập nhật thuật toán, version hóa policy hoặc chuyển đổi dữ liệu có kiểm soát; không để một nửa hệ thống dùng quy tắc cũ và nửa còn lại dùng quy tắc mới.

Ví dụ allowlist host:

~~~text
configuredHosts = [
    "EXAMPLE.COM",
    "api.example.com."
]

canonicalAllowedHosts = configuredHosts.map(canonicalizeHost)

requestHost = canonicalizeHost(parsedUrl.hostname)

if requestHost not in canonicalAllowedHosts:
    deny()
~~~

Trong triển khai thật, canonicalizeHost phải định nghĩa rõ IDNA, dấu chấm cuối và quy tắc hostname. Nếu policy cho phép toàn bộ subdomain, biểu diễn policy bằng loại rule rõ ràng thay vì lưu một chuỗi suffix mơ hồ.

### Không áp dụng policy trên bản hiển thị

Giá trị hiển thị và giá trị dùng cho policy có thể khác nhau. Ví dụ, người dùng muốn giữ cách viết tên gốc, nhưng policy so sánh dùng NFC và case folding. Hãy đặt tên biến rõ ràng để không nhầm:

~~~text
rawInput
parsedValue
canonicalValue
displayValue
policyDecision
~~~

Không dùng lại displayValue để kiểm tra quyền nếu nó chưa được chuẩn hóa theo chính sách. Cũng không dùng canonicalValue làm nội dung hiển thị nếu nó đã thay đổi cách viết người dùng mong muốn.

## 10. Canonicalization và các điểm sử dụng khác

Canonicalization giúp so sánh đúng, nhưng không thay thế biện pháp bảo vệ tại sink:

- **SQL:** Chuẩn hóa identifier nghiệp vụ trước khi tra cứu nếu hợp đồng yêu cầu, nhưng luôn dùng parameterized query cho giá trị. Không nối chuỗi đã canonicalize vào SQL.
- **HTML/JavaScript:** Chuẩn hóa tên hoặc nội dung để so sánh không làm nó an toàn để hiển thị. Vẫn dùng output encoding hoặc DOM API phù hợp.
- **URL:** Canonicalize và validate URL trước khi quyết định redirect hoặc fetch. Khi đưa URL vào HTML attribute, vẫn encode attribute.
- **Shell:** Chuẩn hóa key hoặc tên tài nguyên không biến nó thành command argument an toàn. Tránh shell và truyền argument riêng theo allowlist.
- **Log:** Ghi giá trị chuẩn hóa có cấu trúc nếu cần đối chiếu, nhưng vẫn biểu diễn an toàn ký tự điều khiển và che dữ liệu nhạy cảm.
- **Chữ ký và hash:** Nếu nhiều hệ thống ký cùng một object JSON, cần quy tắc canonical serialization thống nhất, chẳng hạn chuẩn hóa key ordering và number representation theo một tiêu chuẩn đã chọn. Không tự sort hoặc stringify tùy tiện rồi giả định chữ ký tương đương.

Mỗi sink vẫn cần API bảo vệ riêng. Canonicalization không phải sanitizer, output encoding hoặc cơ chế authorization.

## 11. Lỗi thường gặp và cách phòng tránh

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| So sánh trước khi decode/canonicalize | Biểu diễn thay thế có thể né policy | Parse và canonicalize theo đúng định dạng trước khi so sánh |
| Decode nhiều lần | Giá trị thay đổi sau khi đã kiểm tra | Một tầng chịu trách nhiệm cho mỗi lớp encoding |
| Dùng regex chung cho mọi URL/path | Bỏ sót quy tắc parser và filesystem | Dùng parser chuẩn, API path-aware và policy theo kiểu |
| Lowercase mọi chuỗi | Thay đổi identifier phân biệt hoa thường | Chỉ case-fold trường có semantics không phân biệt case |
| Dùng NFKC cho mọi nội dung | Có thể gộp ký tự và thay đổi ý nghĩa | Chọn normalization theo loại trường và chính sách |
| Chuẩn hóa request nhưng không chuẩn hóa allowlist | So sánh thiếu nhất quán | Canonicalize cả dữ liệu policy và dữ liệu đầu vào bằng cùng thuật toán |
| Kiểm tra path bằng string prefix | Path traversal hoặc symlink có thể vượt root | Resolve path và kiểm tra theo ngữ nghĩa filesystem |
| Kiểm tra một file rồi mở lại bằng path khác | TOCTOU hoặc symlink race | Mở an toàn và thao tác trên handle đã kiểm tra |
| Dùng host đã canonicalize nhưng bỏ qua DNS/redirect | SSRF hoặc truy cập mạng ngoài policy | Kiểm soát IP đích, redirect và proxy ở tầng kết nối |
| Tin canonicalization đã làm dữ liệu an toàn | XSS, SQL hoặc command injection vẫn có thể xảy ra | Bảo vệ riêng tại từng sink |

## 12. Kiểm thử canonicalization và policy

Kiểm thử không nên chỉ dùng một chuỗi hợp lệ và một chuỗi không hợp lệ. Hãy tạo nhóm đầu vào tương đương, nhóm biên và nhóm có cách diễn giải khác nhau giữa các tầng.

### Bộ ca kiểm thử tối thiểu

- **Idempotence:** canonicalize(canonicalize(x)) phải bằng canonicalize(x).
- **Tương đương:** Các dạng được chính sách xem là tương đương phải cho cùng canonical value.
- **Phân biệt:** Các giá trị mà nghiệp vụ xem là khác nhau không được bị gộp nhầm.
- **Invalid input:** Giá trị không parse được phải bị từ chối; không trả về một giá trị mặc định có thể vượt policy.
- **Decode count:** Chuỗi double-encoded không được biến đổi bất ngờ qua nhiều tầng.
- **Policy parity:** Cùng một hàm chuẩn hóa phải được dùng cho policy entry và request value.
- **Cross-layer parity:** Proxy, router, framework và ứng dụng phải đồng ý về path/host/URL mà policy bảo vệ.
- **Filesystem race:** Kiểm tra symlink, đổi entry giữa check và open, và đường dẫn archive traversal.

### Ví dụ nhóm test

| Trường hợp | Input A | Input B | Kỳ vọng |
|---|---|---|---|
| Hostname case | EXAMPLE.COM | example.com | Cùng canonical host |
| Unicode NFC | Dạng composed | Dạng decomposed tương đương | Cùng khóa so sánh nếu policy chọn NFC |
| Opaque ID case-sensitive | AbC123 | abc123 | Khác nhau nếu hợp đồng phân biệt case |
| URL dot segment | /a/../admin | /admin | Cùng path sau parser chuẩn nếu semantics URL quy định |
| Double encoding | %252e%252e%252f | ../ | Không được decode nhiều lần để biến đầu vào thành path khác sau kiểm tra |
| File path traversal | uploads/../secret | secret | Từ chối nếu resolve nằm ngoài upload root |
| IPv6 notation | Hai dạng hợp lệ của cùng địa chỉ | Dạng rút gọn tương đương | Cùng đối tượng địa chỉ sau parse |
| Host suffix | example.com.attacker.invalid | example.com | Không được coi là subdomain được phép |

Các kỳ vọng trong bảng phụ thuộc hợp đồng của từng trường. Ví dụ, URL parser có thể chuẩn hóa dot segment, nhưng policy filesystem phải dùng semantics của filesystem. Test cần xác nhận đúng parser và runtime thực tế của ứng dụng.

### Kiểm thử thay đổi policy

Khi thay đổi thuật toán canonicalization, chạy test trên toàn bộ policy entry hiện có trước khi rollout. Một thay đổi Unicode, IDNA hoặc path normalization có thể làm hai entry cũ hội tụ thành một giá trị, khiến unique constraint xung đột hoặc mở rộng phạm vi policy. Hãy có kế hoạch phát hiện collision, xử lý entry trùng và triển khai phiên bản mới có kiểm soát.

## Kết luận

Canonicalization phải diễn ra trước khi so sánh hoặc áp dụng policy để mọi tầng cùng đánh giá một biểu diễn có ý nghĩa nhất quán. Hãy parse và decode đúng một lần, chuẩn hóa theo semantics của từng loại dữ liệu, áp dụng cùng thuật toán cho request và policy, rồi validate và kiểm tra quyền trên giá trị chuẩn. Đối với URL, Unicode, IP và đường dẫn tệp, dùng parser/API chuyên dụng và kiểm thử khác biệt giữa các tầng. Canonicalization làm cho quyết định policy đáng tin cậy hơn; nó không thay thế validation, authorization, sanitization hay output encoding.
