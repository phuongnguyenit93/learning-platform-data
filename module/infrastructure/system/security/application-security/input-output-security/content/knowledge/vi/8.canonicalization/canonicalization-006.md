# Tránh double decode và decode không nhất quán

## Mục tiêu

Dữ liệu truyền qua HTTP, URL, biểu mẫu, cookie, header, tệp và các dịch vụ trung gian thường được mã hóa để phù hợp với một giao thức hoặc định dạng. Khi dữ liệu đi qua nhiều lớp, mỗi lớp có thể phân tích hoặc giải mã nó. Nếu cùng một biểu diễn bị giải mã nhiều lần, hoặc các thành phần áp dụng quy tắc giải mã khác nhau, ứng dụng có thể kiểm tra một giá trị nhưng lại sử dụng một giá trị khác.

Đây là nguyên nhân phổ biến của lỗi canonicalization, path traversal, bypass validation, sai lệch chữ ký và các dạng injection. Một gateway có thể xem dữ liệu là chuỗi vô hại, trong khi backend giải mã thêm một lần rồi diễn giải thành dấu phân cách hoặc cú pháp có ý nghĩa. Một bộ lọc có thể kiểm tra đường dẫn theo dấu gạch chéo, nhưng hệ thống tệp phía sau lại xử lý cả dấu gạch chéo ngược. Một thành phần có thể chuẩn hóa Unicode trong khi thành phần khác so sánh chuỗi thô.

Bài học này giải thích cách thiết kế quy trình phân tích và giải mã nhất quán, đặc biệt với dữ liệu đầu vào và đầu ra của ứng dụng. Nội dung tập trung vào việc xác định ranh giới giải mã, tránh double decode, kiểm soát các dạng biểu diễn tương đương và bảo đảm mọi lớp sử dụng cùng một cách hiểu về dữ liệu.

Sau bài học, người học có thể:

1. Giải thích vì sao double decode và decode không nhất quán tạo ra lỗ hổng.
2. Phân biệt giải mã theo giao thức với việc giải mã lặp cùng một lớp dữ liệu.
3. Xác định thứ tự parse, decode, canonicalize và validate phù hợp.
4. Nhận diện khác biệt giữa proxy, gateway, framework, ứng dụng và hệ điều hành.
5. Thiết kế kiểm soát an toàn cho URL, đường dẫn tệp, Unicode, API và dữ liệu có chữ ký.
6. Kiểm thử các biểu diễn bất thường mà không làm lộ dữ liệu hoặc phá vỡ tính tương thích.

## 1. Vì sao double decode nguy hiểm?

Encoding chuyển dữ liệu sang dạng phù hợp với một ngữ cảnh truyền tải. Decoding đảo ngược phép biến đổi đó theo quy tắc của định dạng. Ví dụ, URL có thể biểu diễn một ký tự bằng percent-encoding; một form có thể mã hóa dấu cách theo quy ước riêng; HTML có character reference; JSON có escape sequence; dữ liệu nhị phân có thể được biểu diễn bằng Base64.

Giải mã là thao tác có ngữ cảnh. Cùng một chuỗi ký tự có thể mang ý nghĩa khác nhau tùy lớp đang xử lý nó. Vì vậy, ứng dụng phải biết rõ:

- Dữ liệu hiện đang ở định dạng nào.
- Thành phần nào chịu trách nhiệm parse hoặc decode định dạng đó.
- Giá trị sau parse sẽ được chuyển cho thành phần nào.
- Thành phần tiếp theo có được phép decode thêm một lớp khác hay không.
- Kiểm tra bảo mật được thực hiện trên biểu diễn nào.

### 1.1. Một ví dụ về giải mã hai lần

Giả sử một giá trị URL-encoded biểu diễn dấu chấm và dấu phân cách đường dẫn. Nếu dữ liệu được encode thêm một lớp, lần giải mã đầu có thể chỉ làm lộ ra chuỗi trông vẫn còn được mã hóa. Một thành phần phía sau tiếp tục giải mã lần nữa và tạo ra đường dẫn có ý nghĩa đặc biệt.

    Giá trị nhận được:
    %252e%252e%252fprivate

    Sau một lần percent-decode:
    %2e%2e%2fprivate

    Sau lần percent-decode thứ hai:
    ../private

Nếu gateway kiểm tra giá trị sau lần giải mã đầu nhưng backend giải mã lần nữa trước khi mở tệp, hai thành phần đã kiểm tra và sử dụng hai giá trị khác nhau. Việc kiểm tra chuỗi đầu vào hoặc chỉ tìm một số ký tự bị cấm không giải quyết được nguyên nhân.

Ví dụ này minh họa sự khác nhau giữa **một lớp encoding được parse đúng một lần** và **cùng một lớp encoding bị decode lặp**. Một thông điệp có thể chứa nhiều định dạng lồng nhau hợp lệ, chẳng hạn JSON chứa một URL. Khi đó, mỗi parser xử lý đúng lớp định dạng của mình theo hợp đồng. Vấn đề là một lớp URL đã được parse xong lại bị parse hoặc decode lần nữa ngoài dự kiến.

### 1.2. Các kiểu lỗi thường gặp

- **Double decode:** một lớp encoding được giải mã lặp ở nhiều thành phần hoặc nhiều bước.
- **Decode không nhất quán:** proxy, gateway, framework và ứng dụng không thống nhất quy tắc hoặc thứ tự xử lý.
- **Kiểm tra trước, biến đổi sau:** validation áp dụng trên chuỗi thô nhưng một bước sau làm thay đổi ý nghĩa của chuỗi.
- **Chuẩn hóa khác nhau:** hai thành phần xử lý chữ hoa/thường, Unicode, dấu phân cách hoặc thành phần đường dẫn theo cách khác nhau.
- **Decode một phần:** một thành phần chỉ giải mã một số ký tự hoặc một số lớp, khiến phần còn lại được diễn giải khác ở nơi khác.
- **Giải mã sai định dạng:** dùng URL decoder cho dữ liệu form, HTML decoder cho dữ liệu URL hoặc một decoder chung cho chuỗi không xác định định dạng.
- **Mất thông tin về nguồn gốc:** dữ liệu đã parse bị chuyển tiếp dưới dạng chuỗi thông thường, khiến thành phần sau không biết nó đã được giải mã.

### 1.3. Hậu quả đối với bảo mật

Các lỗi này có thể dẫn đến:

- Path traversal hoặc truy cập tệp ngoài vùng được phép.
- Bypass allowlist hoặc validation vì ký tự bị che trong lớp encoding khác.
- Injection khi dữ liệu sau decode trở thành cú pháp trong SQL, shell, HTML hoặc ngôn ngữ truy vấn.
- Sai lệch giữa quy tắc định tuyến của proxy và ứng dụng, khiến request đi tới tài nguyên khác với tài nguyên đã được kiểm tra.
- Bypass chữ ký hoặc xác thực nếu bên ký và bên xác minh canonicalize khác nhau.
- Log không phản ánh đúng giá trị được sử dụng, gây khó điều tra và tương quan sự kiện.

Không phải mọi trường hợp decode hai lần đều tự động tạo lỗ hổng. Rủi ro xuất hiện khi các bước xử lý không có hợp đồng rõ ràng và giá trị sau biến đổi có thể được dùng theo cách vượt qua kiểm soát hoặc thay đổi ranh giới bảo mật.

## 2. Thiết lập hợp đồng parse và decode

Cách phòng vệ hiệu quả nhất là chỉ định rõ thành phần sở hữu từng bước parse và decode. Không nên để mọi lớp tùy ý gọi một hàm decode trên chuỗi mà chúng nhận được.

### 2.1. Xác định định dạng ngay tại ranh giới

Tại mỗi điểm tiếp nhận, xác định định dạng dựa trên giao thức và Content-Type đã được chấp nhận. Ví dụ:

| Nguồn | Định dạng cần xử lý | Thành phần phù hợp |
|---|---|---|
| Query string của URL | Query component theo quy tắc URL/form đã chọn | HTTP framework hoặc URL parser |
| Path của URL | Path và từng segment theo quy tắc của router | Router hoặc thư viện URL |
| Form body | application/x-www-form-urlencoded hoặc multipart/form-data | Form parser |
| JSON body | JSON và escape sequence của JSON | JSON parser |
| HTML fragment | HTML markup và character reference | HTML parser và sanitizer khi cần |
| Cookie | Cú pháp cookie và quy ước giá trị của ứng dụng | Cookie parser của framework |
| Header | Quy tắc của từng header cụ thể | HTTP stack và parser chuyên biệt |
| Tệp nhị phân | Định dạng tệp được xác định và kiểm tra | Parser dành riêng cho loại tệp |

Không suy đoán định dạng chỉ từ nội dung chuỗi. Không thử nhiều decoder liên tiếp cho đến khi chuỗi “trông có vẻ hợp lệ”. Cách làm đó tạo ra hành vi mơ hồ và mở ra nhiều cách diễn giải khác nhau.

### 2.2. Mỗi lớp chỉ parse định dạng mà nó sở hữu

Một nguyên tắc hữu ích là: mỗi giao thức hoặc định dạng được parse tại ranh giới chịu trách nhiệm cho nó, sau đó truyền tiếp giá trị đã parse dưới dạng kiểu dữ liệu phù hợp.

Ví dụ, web framework đã parse query parameter thì mã nghiệp vụ nên dùng giá trị query đã parse. Không gọi URL decoder thêm lần nữa trên giá trị đó chỉ vì tên hàm có chữ decode hoặc vì một test cũ mong muốn chuỗi đã decode.

    // Mẫu khái niệm:
    request = httpFramework.parseIncomingRequest(rawRequest)

    // queryValue đã được parser xử lý theo hợp đồng URL của framework.
    queryValue = request.query["name"]

    // Kiểm tra và sử dụng queryValue.
    validateName(queryValue)
    processName(queryValue)

    // Tránh decode lại queryValue theo cùng định dạng URL.
    // Không gọi urlDecode(queryValue) lần nữa.

Nếu một trường chứa một định dạng lồng nhau theo hợp đồng, ví dụ JSON có trường URL, hãy parse JSON trước để lấy chuỗi URL rồi dùng URL parser cho trường đó. Đây là hai lớp khác nhau và mỗi lớp được xử lý một lần theo đúng định dạng. Cần ghi rõ hợp đồng đó trong schema và tài liệu API.

### 2.3. Không decode theo phỏng đoán

Tránh các mẫu xử lý như:

- Nếu chuỗi còn chứa dấu phần trăm thì decode tiếp.
- Decode lặp cho đến khi chuỗi không đổi.
- Thử URL decoder, HTML decoder rồi Unicode decoder để tìm dạng “đúng”.
- Chỉ decode khi validation thất bại.
- Decode dữ liệu dựa vào một số ký tự đặc biệt xuất hiện trong chuỗi.
- Để từng controller hoặc service tự quyết định số lần decode.

Một chuỗi có thể chứa dấu phần trăm hợp lệ như một phần của dữ liệu người dùng. Việc tự động decode đến khi không còn thay đổi có thể biến dữ liệu vốn chỉ là văn bản thành cấu trúc có ý nghĩa đặc biệt.

Nếu hợp đồng yêu cầu đúng một lớp encoding, hãy parse một lần và từ chối dữ liệu sai định dạng hoặc không hợp lệ. Nếu hợp đồng yêu cầu dữ liệu lồng nhau, hãy mô tả từng lớp và thứ tự parse một cách tường minh, đồng thời giới hạn kích thước và độ sâu.

## 3. Thứ tự an toàn: parse, canonicalize, validate và sử dụng

Không có thứ tự chung cho mọi định dạng, nhưng có một nguyên tắc quan trọng: validation phải áp dụng trên giá trị đã được parse và chuẩn hóa theo đúng hợp đồng của miền dữ liệu, trước khi giá trị được dùng để truy cập tài nguyên hoặc đi vào parser khác.

Quy trình điển hình:

    Dữ liệu thô tại ranh giới
        |
        v
    Kiểm tra kích thước và định dạng giao thức
        |
        v
    Parse bằng parser chính thức
        |
        v
    Chuẩn hóa theo quy tắc của kiểu dữ liệu
        |
        v
    Kiểm tra schema và allowlist
        |
        v
    Kiểm tra quyền trên tài nguyên
        |
        v
    Sử dụng qua API an toàn, không ghép cú pháp
        |
        v
    Encode theo ngữ cảnh khi xuất dữ liệu

### 3.1. Giới hạn trước khi parse

Parser cũng là bề mặt tấn công. Trước khi parse, áp dụng giới hạn kích thước request, số phần tử, độ sâu lồng nhau và thời gian xử lý nếu giao thức cho phép. Từ chối request quá lớn hoặc sai định dạng sớm bằng lỗi ổn định.

Không cố decode một body không giới hạn để rồi mới kiểm tra kích thước. Không cho phép một chuỗi mã hóa rất dài được mở rộng thành dữ liệu lớn ngoài dự kiến mà không có giới hạn tài nguyên.

### 3.2. Canonicalize theo hợp đồng

Canonicalization đưa các biểu diễn tương đương về dạng chuẩn để so sánh và quyết định. Tuy nhiên, quy tắc chuẩn hóa phụ thuộc vào kiểu dữ liệu:

- Đường dẫn cần được phân giải theo quy tắc hệ điều hành và filesystem.
- Tên miền cần được xử lý theo quy tắc hostname và IDNA phù hợp.
- Identifier không phân biệt hoa thường có thể cần case folding theo quy tắc được định nghĩa.
- Unicode có thể cần normalization form được chọn cho trường nghiệp vụ.
- URL cần được parse thành scheme, authority, path, query và fragment; không chuẩn hóa bằng nối chuỗi.

Không áp dụng một phép chuẩn hóa chung cho mọi dữ liệu. Không tự ý thay đổi mật khẩu, token, chữ ký, khóa hoặc dữ liệu nhị phân; các giá trị này thường cần được giữ nguyên byte hoặc theo quy tắc mã hóa đã quy định.

### 3.3. Validate sau khi đã có giá trị chuẩn

Validation nên kiểm tra giá trị mà thành phần tiếp theo thực sự sẽ sử dụng. Ví dụ:

- Kiểm tra path sau khi parse và phân giải, không chỉ kiểm tra chuỗi URL thô.
- Kiểm tra hostname sau khi parse URL, không chỉ tìm một chuỗi con trong URL.
- Kiểm tra identifier sau normalization nếu hợp đồng xác định các dạng Unicode tương đương.
- Kiểm tra scheme và host được phép trước khi dùng URL làm redirect hoặc tải tài nguyên.
- Kiểm tra enum và kiểu dữ liệu sau khi parser đã xác định giá trị thực.

Không nên biến validation thành blacklist ký tự. Một tên hợp lệ có thể chứa dấu nháy, dấu phần trăm hoặc ký tự Unicode. Cần chấp nhận hoặc từ chối dựa trên hợp đồng của trường, đồng thời tách dữ liệu khỏi cú pháp ở điểm sử dụng.

## 4. Những nơi thường xuất hiện decode không nhất quán

### 4.1. Reverse proxy, gateway và backend

Request có thể đi qua CDN, load balancer, reverse proxy, API gateway, web server, framework và router. Mỗi lớp có thể xử lý path, query, dấu phân cách, ký tự percent-encoded hoặc header theo cách riêng.

Các câu hỏi cần xác minh:

- Proxy có decode path trước khi áp dụng rule định tuyến hoặc ACL không?
- Backend nhận raw path hay path đã được normalize?
- Router xử lý dấu gạch chéo lặp, dấu chấm, dấu gạch chéo ngược và percent-encoding ra sao?
- Gateway và backend có cùng cách xử lý ký tự không hợp lệ không?
- Một lớp có decode dữ liệu trước khi chuyển tiếp trong khi lớp sau tiếp tục decode không?
- Quy tắc giới hạn kích thước và từ chối request sai định dạng có giống nhau ở mọi đường vào không?

Cần kiểm tra cấu hình và hành vi thực tế của toàn bộ chuỗi thành phần. Tài liệu của một proxy riêng lẻ không đủ để chứng minh ứng dụng cuối cùng nhận cùng một giá trị mà gateway đã kiểm tra.

Nếu gateway áp dụng allowlist theo route, hãy bảo đảm giá trị route được kiểm tra và giá trị router sử dụng có cùng cách diễn giải. Tránh việc một thành phần kiểm tra raw path nhưng thành phần khác route trên path đã decode hoặc normalize khác.

### 4.2. URL path và query string

Path và query có vai trò khác nhau. Không nên dùng một decoder chung cho cả hai:

- Path thường được xử lý theo segment; dấu phân cách có ý nghĩa cấu trúc.
- Query là tập các cặp tên/giá trị theo quy tắc parser đã chọn.
- Một số framework dùng quy tắc form encoding cho query, trong đó dấu cộng có thể biểu diễn dấu cách.
- Path có thể có quy tắc khác đối với dấu cộng.
- Fragment thường chỉ được xử lý ở client và không được gửi trong HTTP request thông thường.

Không decode toàn bộ URL thành một chuỗi rồi tự tách bằng dấu phân cách. Hãy dùng URL parser và truy cập thành phần đã parse. Khi tạo URL, dùng URL builder để encode đúng từng component.

Không lấy một giá trị query đã được framework parse rồi đưa vào hàm decode URL lần nữa. Nếu ứng dụng cần hỗ trợ một URL được truyền như dữ liệu trong một tham số, hãy định nghĩa rõ đó là một URL lồng nhau và parse giá trị đó bằng URL parser riêng sau khi parse request bên ngoài.

### 4.3. Form, JSON và dữ liệu lồng nhau

Form URL-encoded, multipart và JSON là các định dạng khác nhau. Chúng có quy tắc biểu diễn riêng:

- Form URL-encoded có quy tắc encode tên và giá trị của field.
- Multipart có boundary và header riêng cho từng phần.
- JSON dùng escape sequence cho chuỗi và có thể chứa URL dưới dạng giá trị.
- Một field JSON có thể chứa văn bản được người dùng nhập, không có nghĩa field đó cần URL-decode.
- Một field JSON được định nghĩa là URL phải được parse như URL theo schema của API.

Tránh giải mã URL toàn bộ JSON body trước khi JSON parser xử lý. Việc đó có thể thay đổi dấu nháy, dấu gạch chéo hoặc ký tự cấu trúc và làm hỏng dữ liệu. Tương tự, không HTML-decode mọi chuỗi JSON chỉ vì response sẽ hiển thị trên web; output encoding phải diễn ra ở điểm hiển thị và theo ngữ cảnh.

### 4.4. Cookie và header

Cookie và header có cú pháp và giới hạn riêng. Dùng parser của HTTP stack hoặc thư viện chuyên biệt. Không áp dụng URL decoder chung lên mọi cookie hoặc header; một giá trị có thể là token opaque, chữ ký hoặc dữ liệu có encoding do ứng dụng định nghĩa.

Với header được dùng cho định tuyến, host, filename hoặc redirect, cần xác minh parser và quy tắc chuẩn hóa thống nhất giữa proxy và ứng dụng. Không tin vào một header do client gửi để xác định danh tính hoặc quyền truy cập nếu giao thức xác thực không bảo đảm nguồn gốc của nó.

### 4.5. Unicode và chuẩn hóa ký tự

Unicode cho phép một số ký tự được biểu diễn bằng nhiều chuỗi code point tương đương về mặt hiển thị hoặc ngữ nghĩa. Hai chuỗi có thể trông giống nhau nhưng so sánh byte khác nhau. Ngược lại, hai biểu diễn có thể được normalization thành cùng một dạng.

Các vấn đề thường gặp:

- Kiểm tra allowlist trước normalization nhưng so sánh sau normalization.
- Một dịch vụ dùng NFC, dịch vụ khác giữ nguyên chuỗi hoặc dùng NFKC.
- Quy tắc case folding khác nhau giữa ngôn ngữ và hệ thống.
- Ký tự tương tự về hình thức bị nhầm với ký tự ASCII.
- Giới hạn độ dài được tính theo byte, code point hoặc grapheme cluster khác nhau.

Chọn normalization form phù hợp với trường dữ liệu và áp dụng nhất quán ở ranh giới sở hữu trường đó. Không dùng normalization để thay đổi bí mật hoặc dữ liệu cần bảo toàn nguyên dạng. Với định danh, hãy xác định rõ quy tắc lưu trữ, so sánh, uniqueness và hiển thị; kiểm thử các trường hợp Unicode tương đương và ký tự gây nhầm lẫn.

## 5. Bảo vệ đường dẫn và truy cập tệp

Path traversal thường xuất hiện khi một giá trị được kiểm tra ở dạng này nhưng được filesystem diễn giải ở dạng khác. Các khác biệt có thể đến từ percent-decoding, dấu phân cách, thành phần đường dẫn tương đối, Unicode, liên kết tượng trưng hoặc quy tắc riêng của hệ điều hành.

### 5.1. Ưu tiên định danh do máy chủ quản lý

Thiết kế tốt nhất thường là API nhận file ID thay vì nhận đường dẫn tùy ý. Máy chủ ánh xạ ID sang vị trí lưu trữ đã được quản lý, sau đó kiểm tra quyền của người gọi trên file đó.

    // Mẫu khái niệm:
    file = repository.findById(fileId)
    authorize(currentUser, "read", file)
    stream(file.storageHandle)

Không nối tên tệp hoặc đường dẫn client gửi trực tiếp vào thư mục gốc. Tên hiển thị do client cung cấp nên được lưu như metadata riêng, giới hạn độ dài và encode khi hiển thị.

### 5.2. Nếu cần nhận đường dẫn tương đối

Nếu nghiệp vụ thực sự cần đường dẫn tương đối, quy trình cần:

1. Parse và decode theo đúng giao thức đầu vào một lần.
2. Từ chối dạng sai định dạng, ký tự null và các biểu diễn không được hỗ trợ.
3. Canonicalize đường dẫn theo quy tắc filesystem của hệ điều hành đích.
4. Phân giải đường dẫn thực tế, bao gồm thành phần tương đối và liên kết tượng trưng.
5. Xác nhận đường dẫn thực tế nằm bên trong thư mục gốc được phép, có kiểm tra ranh giới thư mục.
6. Mở tệp theo API an toàn, hạn chế race condition giữa bước kiểm tra và bước mở.
7. Kiểm tra quyền truy cập và ghi nhận sự kiện cần thiết.

Không chỉ dùng kiểm tra tiền tố chuỗi. Ví dụ, một đường dẫn bắt đầu bằng tên thư mục uploads có thể thực tế thuộc một thư mục khác có tên bắt đầu giống vậy. Cũng không tự thay dấu gạch chéo ngược thành dấu gạch chéo xuôi rồi giả định đã xử lý xong; cần theo quy tắc của filesystem thực tế.

### 5.3. Tránh kiểm tra một đường dẫn rồi mở đường dẫn khác

Đây là một biến thể TOCTOU: ứng dụng kiểm tra đường dẫn, sau đó trạng thái filesystem thay đổi hoặc một symbolic link được thay thế trước khi tệp được mở. Khi nền tảng hỗ trợ, dùng API mở tệp tương đối với directory handle đã tin cậy, không theo symbolic link hoặc cơ chế tương đương. Hạn chế quyền ghi vào thư mục chứa tệp và không cho người dùng thay đổi cấu trúc thư mục trong khoảng thời gian xử lý.

## 6. Dữ liệu có chữ ký, hash hoặc xác thực mật mã

Canonicalization không nhất quán có thể làm bên tạo chữ ký và bên xác minh chữ ký tính toán trên hai biểu diễn khác nhau. Điều này có thể gây lỗi xác thực hoặc tạo cơ hội để cùng một nội dung được hiểu khác nhau.

Ví dụ, một webhook có thể ký raw request body. Nếu một proxy hoặc ứng dụng parse rồi serialize lại JSON trước khi xác minh, thứ tự trường, khoảng trắng hoặc escape sequence có thể thay đổi byte. Ngược lại, nếu giao thức quy định ký trên dạng canonicalized, cả hai bên phải dùng chính xác cùng thuật toán canonicalization.

Nguyên tắc:

- Tuân thủ chính xác tài liệu giao thức về dữ liệu được ký: raw bytes hay canonical representation.
- Xác minh chữ ký trước khi biến đổi dữ liệu nếu giao thức yêu cầu ký raw bytes.
- Nếu giao thức yêu cầu canonicalization, dùng thư viện hoặc triển khai chuẩn được kiểm thử, thống nhất phiên bản và quy tắc.
- Không tự decode, normalize, đổi newline hoặc serialize lại trước bước xác minh khi việc đó làm thay đổi nội dung được ký.
- So sánh chữ ký bằng hàm constant-time phù hợp; không ghi secret hoặc chữ ký nhạy cảm vào log.
- Sau xác minh, parse payload theo định dạng và schema được công bố; chữ ký hợp lệ không thay thế validation hay authorization.

Đối với token, khóa và bí mật, không thử decode để “làm sạch” hoặc chuẩn hóa nếu hợp đồng không yêu cầu. Nhiều token là chuỗi opaque; thay đổi một ký tự có thể làm sai token hoặc thay đổi ý nghĩa bảo mật.

## 7. Giữ nguyên dữ liệu giữa canonicalization và output encoding

Canonicalization và output encoding có mục tiêu khác nhau:

- **Canonicalization** xác định một biểu diễn chuẩn để so sánh, phân quyền hoặc định vị tài nguyên.
- **Output encoding** bảo đảm dữ liệu được hiểu là dữ liệu tại một parser đích như HTML, JavaScript, URL hoặc JSON.
- **Sanitization** chỉ dùng khi cần cho phép một tập con nội dung có cấu trúc, ví dụ HTML giàu định dạng.
- **Validation** xác nhận dữ liệu đáp ứng hợp đồng kiểu và nghiệp vụ.

Không dùng URL-decoding để thay thế HTML encoding. Không lưu một chuỗi đã HTML-encode rồi dùng lại cho JSON, SQL hoặc shell. Không decode dữ liệu chỉ vì cần hiển thị nó.

Mô hình xử lý nên là:

    Nhận dữ liệu
        |
        v
    Parse đúng giao thức
        |
        v
    Canonicalize theo kiểu dữ liệu nếu cần
        |
        v
    Validate và authorize
        |
        v
    Lưu hoặc xử lý giá trị miền nghiệp vụ
        |
        v
    Encode theo đúng ngữ cảnh đích khi xuất

Nếu một giá trị được đưa ra nhiều đích, mỗi đích phải áp dụng kiểm soát riêng. Một tên tệp được lưu ở dạng chuẩn có thể cần HTML attribute encoding khi hiển thị, JSON serialization khi trả API và xử lý an toàn khi ghi log.

## 8. Lỗi và cách xử lý dữ liệu sai định dạng

Khi parser gặp encoding sai, escape sequence không hợp lệ hoặc biểu diễn mơ hồ, ứng dụng cần có chính sách rõ ràng. Với trường bảo mật nhạy cảm như đường dẫn, định danh, token và dữ liệu định tuyến, thường nên từ chối giá trị không hợp lệ thay vì cố sửa theo cách phỏng đoán.

Một chính sách lỗi tốt cần:

- Dùng parser strict mode khi nền tảng hỗ trợ và phù hợp với giao thức.
- Từ chối percent escape sai định dạng, byte sequence không hợp lệ hoặc encoding không được hỗ trợ.
- Giới hạn độ dài và độ sâu trước cũng như trong quá trình parse.
- Không tự sửa chuỗi theo nhiều cách khác nhau giữa các lớp.
- Trả lỗi client ổn định, không tiết lộ stack trace, đường dẫn nội bộ hoặc chi tiết parser.
- Ghi nhận mã lỗi và ID tương quan để điều tra, không ghi toàn bộ dữ liệu nhạy cảm.
- Đếm và giám sát tỷ lệ request sai định dạng để phát hiện lỗi tích hợp hoặc hành vi bất thường.

Có những hệ thống cần khả năng tương thích với dữ liệu cũ. Khi đó, quy tắc tương thích phải được xác định theo phiên bản hoặc loại dữ liệu, có thời hạn chuyển đổi và kiểm thử. Không âm thầm thêm một lần decode cho mọi request chỉ để xử lý một nhóm dữ liệu lịch sử.

## 9. Kiểm thử double decode và decode không nhất quán

Kiểm thử cần bao phủ toàn bộ đường đi từ ranh giới tiếp nhận đến điểm sử dụng. Một unit test cho hàm decoder không đủ để chứng minh proxy, framework và backend có cùng cách hiểu.

### 9.1. Bộ trường hợp kiểm thử

| Nhóm | Trường hợp cần thử | Kết quả mong đợi |
|---|---|---|
| Percent-encoding | Giá trị có ký tự được encode một lớp | Parser xử lý theo hợp đồng một lần |
| Encoding lồng | Giá trị được encode nhiều lớp | Không tự decode lặp; từ chối nếu không phù hợp schema |
| Escape sai định dạng | Dấu phần trăm hoặc chuỗi escape không đầy đủ | Parser strict từ chối ổn định |
| Dấu phân cách | Dấu gạch chéo, dấu gạch chéo ngược, dấu chấm và dấu phân cách lặp | Các lớp định tuyến và filesystem thống nhất cách xử lý |
| Unicode | Dạng tổ hợp, normalization khác nhau và ký tự gây nhầm lẫn | So sánh theo quy tắc trường đã định nghĩa |
| Form và query | Dấu cộng, dấu phần trăm và khoảng trắng | Không nhầm quy tắc form với path |
| URL lồng trong JSON | JSON chứa một field URL | JSON parse trước; field URL parse riêng theo schema |
| Proxy/backend | Cùng request qua gateway và đường nội bộ | Route, ACL và ứng dụng dùng cùng giá trị hiệu lực |
| Chữ ký | Raw bytes hoặc canonical representation theo giao thức | Bên ký và bên xác minh tính cùng biểu diễn |
| Filesystem | Đường dẫn tương đối, symbolic link và thay đổi đồng thời | Không truy cập ngoài thư mục được phép |

### 9.2. Kiểm thử theo chuỗi thành phần

Với mỗi trường dữ liệu, ghi lại giá trị hoặc dấu vết an toàn ở các ranh giới:

1. Byte hoặc chuỗi thô nhận từ giao thức.
2. Giá trị sau parser của proxy hoặc gateway nếu có.
3. Giá trị ứng dụng nhận được từ framework.
4. Giá trị sau canonicalization.
5. Giá trị được validation và authorization kiểm tra.
6. Giá trị được truyền vào API sử dụng như filesystem, database hoặc renderer.

Trong môi trường kiểm thử, có thể ghi hash, độ dài, loại dữ liệu và biểu diễn đã được che phù hợp thay vì log toàn bộ nội dung. Mục tiêu là chứng minh các thành phần đang dùng cùng một giá trị logic mà không làm lộ token, thông tin cá nhân hoặc dữ liệu nhạy cảm.

### 9.3. Kiểm thử hồi quy và tích hợp

- Tạo test cho parser và canonicalization của từng kiểu dữ liệu.
- Tạo integration test đi qua reverse proxy, gateway và backend.
- Kiểm thử các phiên bản API và đường đi cũ vẫn còn được hỗ trợ.
- Kiểm thử cùng dữ liệu qua request trực tiếp, queue, worker và tác vụ nền.
- Kiểm thử các thay đổi dependency hoặc cấu hình parser.
- Thêm regression test cho mọi lỗi decode đã được phát hiện.
- Xác minh lỗi bị từ chối không làm phát sinh tác dụng phụ như tạo file tạm, ghi dữ liệu dở dang hoặc lộ payload trong log.

## 10. Ví dụ tổng hợp: API tải tệp theo đường dẫn

Giả sử API cũ nhận một đường dẫn tương đối từ client. Gateway kiểm tra chuỗi đã parse theo quy tắc của nó, nhưng service tải tệp lại gọi một decoder khác trước khi mở tệp.

Đánh giá và sửa thiết kế:

**Vấn đề:** hai lớp có thể không thống nhất số lần decode và cách xử lý dấu phân cách. Giá trị đã vượt qua kiểm tra ở gateway có thể mang ý nghĩa khác khi service sử dụng.

**Thiết kế khắc phục:**

1. Thay API nhận đường dẫn bằng API nhận file ID do máy chủ quản lý nếu có thể.
2. Nếu phải duy trì đường dẫn tương đối, định nghĩa chính xác encoding được phép và thành phần sở hữu parse.
3. Dùng một parser thống nhất; service không decode lại giá trị đã được framework parse.
4. Canonicalize bằng API filesystem của nền tảng, phân giải đường dẫn thực tế và kiểm tra nằm trong root cho phép.
5. Dùng API mở tệp an toàn để hạn chế symbolic link và race condition.
6. Kiểm tra quyền người gọi trên file và giới hạn loại thao tác.
7. Ghi audit event với actor ID, file ID hoặc mã tham chiếu, kết quả và request ID; tránh ghi bí mật hoặc nội dung tệp.

**Bằng chứng xác nhận:** integration test qua đúng gateway và backend cho thấy mọi biểu diễn sai định dạng bị từ chối nhất quán, không có đường truy cập ngoài vùng cho phép và không có bước decode bổ sung trong service.

## 11. Sai lầm thường gặp

- **Decode mọi thứ ngay khi nhận:** có thể phá vỡ định dạng, làm thay đổi dữ liệu opaque và khiến lớp sau decode lần nữa.
- **Decode đến khi chuỗi không đổi:** tạo hành vi không giới hạn, khó dự đoán và dễ biến dữ liệu thành cú pháp.
- **Validate chuỗi thô rồi mới decode:** kiểm tra một giá trị nhưng sử dụng giá trị khác.
- **Dùng chung decoder cho mọi định dạng:** URL, form, HTML, JSON, cookie và dữ liệu nhị phân có quy tắc riêng.
- **Giải mã toàn bộ URL trước khi tách thành phần:** có thể làm thay đổi dấu phân cách cấu trúc.
- **Dùng regex thay parser:** dễ bỏ sót cách parser thực tế diễn giải dữ liệu.
- **Giả định proxy và backend giống nhau:** cấu hình và phiên bản khác nhau có thể tạo ra cách xử lý khác.
- **Chuẩn hóa mọi chuỗi Unicode:** có thể thay đổi token, mật khẩu, chữ ký hoặc dữ liệu cần bảo toàn.
- **Chỉ kiểm tra tiền tố đường dẫn:** không bảo đảm đường dẫn thực tế nằm trong thư mục gốc cho phép.
- **Decode trước khi xác minh chữ ký:** có thể làm thay đổi byte được ký và phá vỡ hợp đồng xác thực.
- **Ghi payload thô vào log để debug:** có thể tạo log injection hoặc lộ bí mật.
- **Không kiểm thử end-to-end:** unit test của decoder không chứng minh cả chuỗi thành phần thống nhất.

## 12. Checklist thiết kế và review

Trước khi đưa một luồng dữ liệu vào vận hành, hãy xác nhận:

- [ ] Định dạng và encoding của từng trường được xác định trong hợp đồng API hoặc schema.
- [ ] Có thành phần sở hữu parse/decode cho từng lớp giao thức.
- [ ] Mỗi lớp định dạng được parse đúng theo hợp đồng; không decode lặp cùng lớp ngoài dự kiến.
- [ ] Không có logic decode theo phỏng đoán hoặc decode đến khi chuỗi không đổi.
- [ ] Giới hạn kích thước, độ sâu và thời gian xử lý được áp dụng trước và trong parse.
- [ ] Canonicalization được định nghĩa theo kiểu dữ liệu, không dùng một quy tắc cho mọi chuỗi.
- [ ] Validation và authorization áp dụng trên giá trị chuẩn mà thành phần tiếp theo sẽ sử dụng.
- [ ] Proxy, gateway, framework, router và backend có cùng cách hiểu về path và query liên quan đến bảo mật.
- [ ] URL path, query, form, JSON, cookie và header được parse theo đúng định dạng riêng.
- [ ] Đường dẫn tệp được phân giải theo filesystem, kiểm tra containment và hạn chế TOCTOU.
- [ ] Dữ liệu có chữ ký được xác minh theo đúng byte hoặc canonical representation mà giao thức quy định.
- [ ] Output encoding vẫn được thực hiện riêng tại điểm xuất HTML, JavaScript, URL hoặc JSON.
- [ ] Log không lưu bí mật hoặc dữ liệu thô không cần thiết.
- [ ] Có integration test và regression test cho các biểu diễn encoding bất thường.
- [ ] Các giả định, giới hạn tương thích và trách nhiệm từng thành phần được ghi lại.

Tránh double decode không chỉ là bỏ một lời gọi decoder. Cần thiết kế rõ ai parse từng định dạng, giá trị nào được chuyển giữa các lớp và quy tắc canonicalization nào được dùng trước khi kiểm tra hoặc truy cập tài nguyên. Khi gateway, framework, ứng dụng và hệ điều hành cùng diễn giải dữ liệu theo một hợp đồng nhất quán, validation mới kiểm tra đúng giá trị được sử dụng và các kiểm soát phía sau mới có hiệu lực.
