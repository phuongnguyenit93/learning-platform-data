# Tag name, attribute name và URL không phải string context thường

## Mục tiêu

Khi dữ liệu không tin cậy được đưa vào HTML, không phải vị trí nào cũng là một vùng văn bản thông thường. Tên thẻ quyết định loại phần tử mà trình duyệt tạo ra; tên thuộc tính quyết định hành vi của phần tử; còn giá trị URL có thể khiến trình duyệt điều hướng, tải tài nguyên, gửi biểu mẫu hoặc mở một tài liệu khác. Những vị trí này có ngữ nghĩa và tác động bảo mật riêng.

HTML text node và giá trị thuộc tính dạng văn bản có thể được bảo vệ bằng output encoding phù hợp với context. Tuy nhiên, encoding không biến một tên thẻ tùy ý thành tên thẻ an toàn, không biến một tên thuộc tính nguy hiểm thành thuộc tính vô hại và không chứng minh một URL là đích đáng tin cậy. Các giá trị đó cần được lựa chọn, kiểm tra và xây dựng theo chính sách của ứng dụng.

Bài học này tập trung vào ba vùng đặc biệt:

- **Tag name:** tên phần tử trong cấu trúc HTML.
- **Attribute name:** tên thuộc tính trong thẻ mở, có thể kích hoạt hành vi hoặc đưa dữ liệu vào một parser khác.
- **URL-valued attribute và URL context:** giá trị được trình duyệt hoặc thành phần khác diễn giải như địa chỉ tài nguyên.

Sau bài học, người học có thể:

1. Giải thích vì sao tag name và attribute name là cú pháp, không phải văn bản cần escape.
2. Thiết kế allowlist cho loại phần tử và thuộc tính được phép.
3. Nhận diện thuộc tính có ngữ nghĩa đặc biệt như event handler, style, srcdoc và URL.
4. Phân tích URL bằng parser chuẩn và kiểm tra scheme, host, port, origin cùng đích cuối.
5. Kết hợp URL component encoding với HTML attribute encoding đúng thứ tự.
6. Tránh XSS, open redirect và các lỗi định tuyến do URL không được kiểm soát.
7. Kiểm thử DOM, URL và hành vi thực tế của trình duyệt ở mọi điểm xuất dữ liệu.

## 1. Phân biệt dữ liệu văn bản với cấu trúc HTML

HTML parser đọc tài liệu theo cú pháp. Trong một thẻ mở, parser cần nhận diện tên thẻ, tên thuộc tính, dấu bằng và giá trị thuộc tính. Những phần này định hình cây DOM và hành vi của trình duyệt.

Ví dụ:

    <a href="/profile" title="Hồ sơ">Mở hồ sơ</a>

Trong ví dụ này:

- **a** là tag name.
- **href** và **title** là attribute name.
- **/profile** và **Hồ sơ** là attribute value.
- **Mở hồ sơ** là text node.

Nếu ứng dụng chèn dữ liệu vào text node, mục tiêu là giữ dữ liệu ở dạng văn bản. Nếu chèn vào một attribute value thông thường, mục tiêu là giữ dữ liệu trong đúng giá trị thuộc tính. Nhưng nếu dữ liệu quyết định tag name hoặc attribute name, ứng dụng đang cho dữ liệu điều khiển cấu trúc tài liệu.

Ví dụ về một mẫu thiết kế không an toàn:

    <[userTag] [userAttribute]="[userValue]">Nội dung</[userTag]>

Dù userTag và userAttribute được HTML-escape như một chuỗi, việc đó không tạo ra một tên thẻ hoặc tên thuộc tính hợp lệ và an toàn. Parser phải hiểu chúng là cú pháp, vì vậy cần lựa chọn cấu trúc từ mã tin cậy hoặc một tập cho phép đã được định nghĩa.

Cần nhớ ba câu hỏi riêng:

- **Giá trị có hợp lệ theo nghiệp vụ không?** Đây là câu hỏi của input validation.
- **Cấu trúc HTML nào được phép tạo?** Đây là câu hỏi của allowlist và lựa chọn component.
- **Giá trị dữ liệu được biểu diễn an toàn trong vị trí đó ra sao?** Đây là câu hỏi của output encoding theo context.

Không dùng một encoder để trả lời cả ba câu hỏi.

## 2. Tag name là cấu trúc, không phải string context

### 2.1. Vì sao tên thẻ động có rủi ro?

Tag name xác định loại phần tử mà trình duyệt tạo ra. Một số thẻ chỉ trình bày nội dung; một số thẻ tạo form, tải tài nguyên, nhúng tài liệu hoặc cung cấp nội dung có thể được thực thi. Nếu người dùng có thể chọn tag name tùy ý, họ có thể tác động tới cấu trúc DOM và các khả năng của trình duyệt.

Ví dụ, cùng một chuỗi nội dung nếu được đặt trong phần tử văn bản thông thường sẽ có hành vi khác khi được đặt trong phần tử có thể tải tài nguyên hoặc thực thi nội dung. Việc escape ký tự trong tên thẻ không giải quyết được vấn đề vì parser cần một tên thẻ hợp lệ để tạo phần tử.

Không tạo thẻ bằng cách ghép chuỗi với tên do client gửi. Không dùng tên thẻ từ query parameter, JSON body, database hoặc cấu hình có thể bị người dùng sửa mà không có kiểm soát.

### 2.2. Dùng component hoặc allowlist cố định

Thiết kế ưu tiên là để mã ứng dụng quyết định loại phần tử. Nếu nghiệp vụ cần một số kiểu hiển thị, ánh xạ giá trị đầu vào sang tập component hoặc tag đã định nghĩa.

Ví dụ khái niệm:

    const allowedTags = {
      paragraph: "p",
      heading: "h2",
      emphasis: "strong"
    };

    const tagName = allowedTags[requestedStyle] || "p";
    const element = document.createElement(tagName);
    element.textContent = userText;
    container.appendChild(element);

Ở đây, dữ liệu người dùng chỉ chọn một khóa trong allowlist. Giá trị tag name thực tế đến từ mã tin cậy. Giá trị văn bản được gán qua textContent.

Allowlist cần được xác định theo nhu cầu nghiệp vụ, không phải theo danh sách tất cả thẻ HTML mà trình duyệt hỗ trợ. Nếu giao diện chỉ cần đoạn văn, tiêu đề và nhấn mạnh, chỉ cho phép những loại đó. Không thêm các phần tử có khả năng tải tài nguyên, tạo form, nhúng tài liệu hoặc thay đổi ngữ cảnh thực thi nếu không có nhu cầu rõ ràng.

Nếu dùng custom element, tên phải đến từ component đã đăng ký và được kiểm soát bởi mã ứng dụng. Không cho phép client tạo tên custom element tùy ý để kích hoạt component hoặc behavior không dự kiến.

### 2.3. Template engine không thể tự cứu tag name tùy ý

Auto-escaping thường hữu ích cho dữ liệu được chèn vào text node hoặc attribute value. Nhưng một biểu thức dùng để tạo tên thẻ nằm trong vị trí cú pháp. Không phải template engine nào cũng hỗ trợ context-aware escaping cho tag name, và ngay cả khi escape được ký tự, tên thẻ vẫn có thể thuộc loại không mong muốn.

Không viết template kiểu:

    <{{ requestedTag }}>{{ content }}</{{ requestedTag }}>

Hãy dùng nhánh template tĩnh hoặc component registry:

    if style == "heading":
        render fixed heading component
    else if style == "emphasis":
        render fixed emphasis component
    else:
        render fixed paragraph component

Tên thẻ phải là phần cấu trúc do template hoặc component tin cậy quyết định. Nội dung do người dùng cung cấp phải đi qua cơ chế hiển thị văn bản an toàn.

## 3. Attribute name là cấu trúc và có thể kích hoạt hành vi

### 3.1. Tên thuộc tính không phải dữ liệu văn bản

Attribute name xác định cách phần tử hoạt động. Một số thuộc tính chứa văn bản hoặc metadata; một số thuộc tính nhận URL; một số thuộc tính có thể chứa JavaScript, CSS hoặc HTML lồng nhau. Một số thuộc tính boolean có thể bật một khả năng của phần tử chỉ bằng sự hiện diện của chúng.

Vì vậy, cho phép dữ liệu người dùng quyết định attribute name có thể tạo ra hành vi ngoài dự kiến ngay cả khi attribute value được encode đúng.

Ví dụ về thiết kế rủi ro:

    const name = request.attributeName;
    element.setAttribute(name, request.value);

Tên thuộc tính không được kiểm soát có thể chọn một event handler, thuộc tính tải tài nguyên, thuộc tính form hoặc thuộc tính có ngữ nghĩa đặc biệt. HTML attribute encoding không áp dụng cho attribute name theo cách có thể làm cho nó trở nên vô hại.

### 3.2. Allowlist theo phần tử và theo thuộc tính

Nếu ứng dụng cần cho phép người dùng cấu hình một số thuộc tính, hãy xác định allowlist theo từng loại phần tử. Không dùng một danh sách chung cho mọi thẻ, vì thuộc tính an toàn trên phần tử này có thể mang ý nghĩa khác hoặc không phù hợp trên phần tử khác.

Ví dụ, một hệ thống dựng nội dung có thể cho phép:

| Loại phần tử | Thuộc tính được cân nhắc | Điều kiện |
|---|---|---|
| Đoạn văn | class, title | class ánh xạ sang danh sách style cố định; title là văn bản |
| Ảnh | alt, width, height, src | src phải qua URL policy; width và height có giới hạn số |
| Liên kết | href, title, rel | href phải qua URL policy; rel do ứng dụng quyết định |
| Danh sách | class | class lấy từ allowlist |
| Thành phần biểu mẫu | value, name, required | Chỉ cho phép trong component đã xác định và kiểm tra quyền |

Đây là ví dụ về cách phân loại, không phải danh sách cho phép mặc định. Mỗi ứng dụng cần xác định phần tử và thuộc tính thực sự cần dùng.

Không cho phép thuộc tính event handler dạng on* như onclick, onerror, onload. Không cho phép thuộc tính style chứa CSS tùy ý. Không cho phép srcdoc nhận HTML do người dùng kiểm soát nếu chưa có thiết kế sandbox và sanitization phù hợp. Hạn chế các thuộc tính điều khiển form hoặc tải tài nguyên nếu nghiệp vụ không cần.

### 3.3. Xử lý thuộc tính boolean và thuộc tính có ngữ nghĩa quyền

Một số thuộc tính hoạt động dựa trên sự hiện diện, chẳng hạn disabled, autofocus hoặc formnovalidate. Không nên cho người dùng tự quyết định mọi thuộc tính boolean. Sự hiện diện của một thuộc tính có thể thay đổi trải nghiệm, luồng gửi form hoặc tương tác với trình duyệt.

Các thuộc tính liên quan đến form như formaction, formmethod, formenctype và formtarget có thể thay đổi nơi hoặc cách dữ liệu được gửi. Chúng phải được quyết định bởi mã ứng dụng và chính sách endpoint, không nhận tên hoặc giá trị tùy ý từ client.

Thuộc tính liên quan đến quyền hoặc nội dung nhúng cũng cần được quản lý rõ ràng. Ví dụ, sandbox trên iframe có thể giảm quyền của tài liệu nhúng, nhưng cấu hình sandbox sai có thể làm mất tác dụng cô lập. Không cho phép dữ liệu đầu vào tự quyết định tập token sandbox.

### 3.4. DOM API không biến tên động thành an toàn

Các API như setAttribute và createElement giúp tránh nối chuỗi HTML, nhưng vẫn phải kiểm soát tên được truyền vào.

- createElement cần nhận tag name từ component hoặc allowlist.
- setAttribute cần nhận attribute name cố định hoặc được allowlist theo phần tử.
- Không gán dữ liệu không tin cậy vào event handler, style, srcdoc hoặc các thuộc tính có ngữ nghĩa thực thi.
- Với sự kiện, dùng addEventListener với callback được định nghĩa trong mã tin cậy.
- Với nội dung văn bản, dùng textContent.
- Với URL, parse và kiểm tra URL trước khi gán vào thuộc tính tương ứng.

DOM API tránh một số lỗi parse chuỗi nhưng không thay thế kiểm soát ngữ nghĩa của HTML.

## 4. URL là một ngữ cảnh riêng, không phải string thông thường

### 4.1. URL có cấu trúc và có thể điều khiển luồng dữ liệu

Một URL có thể gồm scheme, authority, hostname, port, path, query và fragment. Mỗi phần có ý nghĩa riêng. Trình duyệt hoặc server có thể dùng URL để điều hướng, tải ảnh, gửi form, nhúng tài liệu hoặc gọi một endpoint.

Ví dụ:

    https://docs.example.test:443/guide/view?id=42#section

Các thành phần:

- Scheme: https
- Hostname: docs.example.test
- Port: 443
- Path: /guide/view
- Query: id=42
- Fragment: section

Không nên coi URL là một chuỗi bất kỳ rồi kiểm tra bằng cách tìm một đoạn văn bản. Hãy parse URL thành các thành phần, áp dụng chính sách cho từng thành phần và chỉ sử dụng URL sau khi đã xác minh.

### 4.2. Encoding URL không đồng nghĩa với xác minh URL

URL component encoding dùng để đưa dữ liệu vào một thành phần URL mà không làm thay đổi cấu trúc của URL. Ví dụ, một giá trị tìm kiếm được đưa vào query parameter cần được encode theo quy tắc query component.

Điều đó không xác nhận scheme, host hoặc đích của URL có đáng tin cậy hay không. Một URL có thể được encode đúng nhưng vẫn dẫn tới một scheme hoặc host mà ứng dụng không cho phép.

Cần phân biệt:

- **URL component encoding:** bảo vệ cấu trúc của một thành phần path hoặc query khi xây dựng URL.
- **URL parsing và validation:** xác định URL thực sự trỏ tới scheme, host, port và path nào.
- **HTML attribute encoding:** bảo vệ cú pháp HTML khi toàn bộ URL được đưa vào href, src hoặc một thuộc tính URL khác.
- **Redirect policy:** quyết định ứng dụng có cho phép điều hướng tới đích đó hay không.
- **Network egress policy:** kiểm soát server có được phép kết nối tới đích đó hay không khi server tải URL.

Một lớp không thay thế lớp khác.

### 4.3. Parse URL bằng thư viện chuẩn

Khi nhận URL từ người dùng, parse bằng URL parser của nền tảng. Không tự tách URL bằng split, regex hoặc kiểm tra tiền tố.

Sau khi parse, kiểm tra theo chính sách:

1. Scheme có nằm trong tập cho phép không?
2. Hostname có đúng miền được phép không, nếu nghiệp vụ giới hạn miền?
3. Port có được phép không?
4. Có username hoặc password trong authority không? Nếu không cần, hãy từ chối.
5. URL có phải relative URL hay absolute URL? Base URL nào được dùng để resolve?
6. Path có nằm trong phạm vi endpoint hoặc tài nguyên được phép không?
7. Có redirect tiếp theo tới đích ngoài chính sách không?
8. URL có chứa thành phần mơ hồ mà parser hoặc hệ thống đích diễn giải khác không?

Ví dụ khái niệm:

    const parsed = new URL(userSuppliedUrl, trustedBaseUrl);

    if (parsed.protocol !== "https:") {
      rejectUrl();
    }

    if (!allowedHosts.has(parsed.hostname)) {
      rejectUrl();
    }

    if (parsed.username !== "" || parsed.password !== "") {
      rejectUrl();
    }

    useUrl(parsed);

Ví dụ này chỉ minh họa. Cần xác định trustedBaseUrl và allowlist theo nghiệp vụ. Nếu chỉ chấp nhận absolute URL, hãy từ chối relative URL thay vì tự động resolve. Nếu chấp nhận relative URL, resolve trên base đáng tin cậy rồi kiểm tra origin kết quả.

### 4.4. Không dùng kiểm tra chuỗi con cho hostname

Một lỗi thường gặp là kiểm tra URL có chứa tên miền mong muốn hay không. Điều đó có thể chấp nhận host giả mạo có tên miền tin cậy nằm trong một phần khác của URL.

Ví dụ khái niệm:

    https://trusted.example.attacker.invalid/path
    https://attacker.invalid/?next=trusted.example

Việc chuỗi URL có chứa trusted.example không chứng minh hostname là trusted.example. Hãy parse URL rồi so sánh hostname chính xác hoặc theo quy tắc domain suffix được định nghĩa cẩn thận.

Nếu cần cho phép subdomain, so sánh theo ranh giới nhãn DNS. Chỉ kiểm tra kết thúc bằng chuỗi tên miền có thể chấp nhận nhầm tên miền khác có cùng hậu tố văn bản nhưng không có dấu phân cách nhãn đúng. Cần tính đến chữ thường, IDNA và dấu chấm cuối theo chính sách parser.

### 4.5. Scheme cần allowlist rõ ràng

Với liên kết điều hướng thông thường, chính sách thường chỉ cho phép HTTPS và có thể HTTP trong môi trường hoặc nghiệp vụ cụ thể. Các scheme khác như javascript, data, file hoặc các scheme tùy chỉnh có thể dẫn tới hành vi không mong muốn tùy context và trình duyệt.

Không dùng blacklist vài scheme đã biết rồi cho phép mọi thứ còn lại. Hãy allowlist các scheme thật sự cần. Nếu sản phẩm cần mailto hoặc tel, xử lý chúng theo chính sách riêng và kiểm tra cấu trúc giá trị tương ứng. Không coi data URL hoặc file URL là URL web thông thường.

Các scheme và dạng biểu diễn cần được kiểm tra sau khi parse, bởi khoảng trắng, ký tự điều khiển, percent-encoding hoặc cách parser chuẩn hóa có thể làm cho kiểm tra chuỗi thô không phản ánh scheme thực tế.

## 5. Kết hợp URL component encoding và HTML attribute encoding

Khi tạo một URL có dữ liệu động rồi đưa URL đó vào HTML, có thể có nhiều lớp context lồng nhau. Thứ tự cần được giữ rõ:

1. Xây dựng URL bằng URL builder.
2. Encode riêng path segment hoặc query parameter theo API tương ứng.
3. Parse và kiểm tra URL hoàn chỉnh theo chính sách scheme, host và port.
4. Đưa URL đã xác minh vào thuộc tính HTML bằng template engine có attribute auto-escaping hoặc DOM API.
5. Không tự HTML-encode trước khi đưa vào template nếu template đã auto-escape.

Ví dụ khái niệm:

    const url = new URL("/search", trustedOrigin);
    url.searchParams.set("q", userSearchTerm);

    if (url.origin !== trustedOrigin) {
      rejectUrl();
    }

    link.href = url.href;
    link.textContent = "Xem kết quả";

URLSearchParams xử lý encoding của query parameter. Gán link.href bằng DOM API tránh phải nối chuỗi HTML. Nếu render phía máy chủ trong template, URL hoàn chỉnh vẫn cần được escape theo HTML attribute context.

Không URL-encode toàn bộ URL như một chuỗi duy nhất nếu mục tiêu là tạo URL có cấu trúc. Làm như vậy sẽ mã hóa cả dấu phân cách scheme, host, path và query, khiến URL không còn mang cấu trúc mong muốn. Ngược lại, không chỉ HTML-encode URL rồi cho rằng các thành phần bên trong đã được xây dựng đúng.

## 6. Các thuộc tính URL cần được kiểm soát riêng

Không phải mọi thuộc tính nhận URL đều có cùng tác động. Cần xác định trình duyệt hoặc ứng dụng sử dụng URL đó để làm gì.

| Thuộc tính | Mục đích | Kiểm soát chính |
|---|---|---|
| href | Điều hướng khi người dùng mở liên kết | Allowlist scheme, host/origin theo chính sách, kiểm tra redirect |
| src | Tải tài nguyên như ảnh hoặc script | Allowlist nguồn, kiểm soát loại tài nguyên và nguồn tải |
| action | Đích nhận dữ liệu form | Endpoint cố định hoặc allowlist chặt chẽ |
| formaction | Ghi đè đích gửi form cho nút | Không cho người dùng chọn tùy ý; kiểm tra CSRF và endpoint |
| poster | Tải ảnh poster cho media | URL policy và kiểm soát nguồn |
| cite | Tham chiếu tài liệu hoặc nguồn | Parse URL và áp dụng chính sách hiển thị |
| data | Nguồn tài nguyên cho object | Hạn chế hoặc không cho phép nếu không cần |
| srcset | Danh sách nhiều URL cùng descriptor | Parse theo cú pháp srcset và kiểm tra từng URL |

Các thuộc tính tải script, stylesheet, iframe hoặc object có ảnh hưởng lớn hơn liên kết văn bản thông thường. Nếu sản phẩm không cần cho phép nguồn do người dùng chọn, hãy để ứng dụng tạo URL từ tài nguyên đã quản lý. Với tài nguyên bên ngoài, dùng allowlist origin và chính sách Content Security Policy phù hợp.

Đừng quên URL trong CSS, SVG, email HTML, metadata hoặc template khác. Việc bảo vệ một thuộc tính href không chứng minh mọi điểm xuất URL trong ứng dụng đều an toàn.

## 7. Open redirect và URL do người dùng cung cấp

Open redirect xảy ra khi ứng dụng cho phép một người dùng hoặc tác nhân bên ngoài khiến ứng dụng chuyển hướng tới một đích không được phép. Đây có thể là công cụ lừa đảo, vượt qua một số kiểm soát luồng xác thực hoặc làm suy giảm niềm tin vào tên miền của ứng dụng.

Không tạo redirect bằng cách nhận một URL tùy ý rồi trả về header Location. Hãy ưu tiên:

- Dùng mã định danh đích hoặc khóa lựa chọn được ánh xạ tới URL cố định.
- Nếu cần nhận URL, parse và allowlist scheme, host và port.
- Nếu chỉ cho phép redirect nội bộ, xác nhận origin kết quả bằng base URL đáng tin cậy.
- Từ chối dạng protocol-relative hoặc URL mơ hồ nếu chúng không thuộc hợp đồng.
- Xem xét chuỗi redirect tiếp theo nếu đích được phép có thể tự chuyển hướng tới nơi khác.
- Không tin vào URL đã encode hoặc URL đã được client xác nhận.

Một mẫu an toàn hơn là client gửi returnTarget có giá trị từ danh sách đã biết, chẳng hạn dashboard hoặc profile. Server ánh xạ giá trị đó sang đường dẫn cố định. Nếu cần hỗ trợ đường dẫn động, dùng URL parser và kiểm tra origin sau khi resolve.

## 8. URL server-side và rủi ro tải tài nguyên

Khi server tải một URL do người dùng cung cấp, rủi ro có thể vượt ra ngoài XSS hoặc điều hướng trình duyệt. Server có thể bị yêu cầu kết nối tới dịch vụ nội bộ, metadata endpoint, địa chỉ loopback hoặc mạng riêng. Đây là nhóm rủi ro thường được gọi là SSRF.

URL parser và allowlist scheme là bước đầu, nhưng chưa đủ. Cần thêm kiểm soát mạng:

- Chỉ cho phép scheme và port cần thiết.
- Allowlist hostname hoặc đích theo nghiệp vụ.
- Resolve DNS và kiểm tra địa chỉ IP theo chính sách trước khi kết nối.
- Xử lý DNS rebinding và thay đổi kết quả resolve giữa kiểm tra và kết nối.
- Chặn loopback, link-local, private network và địa chỉ đặc biệt nếu không có nhu cầu.
- Kiểm soát redirect; xác minh lại mọi đích sau redirect.
- Đặt timeout, giới hạn kích thước response và số lần redirect.
- Không gửi credential hoặc header nội bộ tới host không tin cậy.
- Thực thi egress policy ở tầng mạng hoặc môi trường chạy dịch vụ.

Không chỉ kiểm tra hostname một lần rồi cho phép thư viện HTTP tự theo redirect không giới hạn. Mỗi đích kết nối thực tế phải nằm trong chính sách. Nếu chức năng chỉ cần lấy ảnh hoặc tài liệu từ một số nhà cung cấp, hãy dùng danh sách host cụ thể và giới hạn loại nội dung được tải.

## 9. Rich HTML, sanitizer và Trusted Types

Một số sản phẩm cần cho phép người dùng tạo nội dung HTML có định dạng. Trong trường hợp đó, sanitizer có thể cho phép một tập thẻ và thuộc tính cụ thể. Tuy nhiên, sanitizer phải kiểm soát cả tag name, attribute name và giá trị URL trong thuộc tính.

Chính sách sanitizer cần:

- Allowlist tag name theo nhu cầu hiển thị.
- Allowlist attribute name theo từng tag.
- Loại bỏ toàn bộ event handler attributes.
- Kiểm tra URL trong href, src và các thuộc tính liên quan theo scheme/host policy.
- Loại bỏ hoặc xử lý riêng style, srcdoc, SVG và nội dung có parser lồng nhau.
- Dùng parser HTML chuẩn và thư viện được duy trì.
- Kiểm thử đầu ra sau khi trình duyệt parse, không chỉ kiểm tra chuỗi sanitizer trả về.

Không dùng regex để lọc tag hoặc attribute. Cấu trúc HTML lỗi định dạng, cách parser tự sửa DOM và cú pháp lồng nhau khiến regex không thể thay thế parser HTML.

Trusted Types có thể giúp giảm việc truyền chuỗi tùy ý vào các DOM sink nguy hiểm trong những trình duyệt và ứng dụng hỗ trợ. Chính sách Trusted Types nên chỉ cấp quyền tạo TrustedHTML cho sanitizer hoặc module được kiểm soát. Trusted Types là lớp phòng vệ bổ sung; nó không tự xác minh tag name, attribute name hoặc URL policy.

## 10. Kiểm thử và bằng chứng bảo mật

Kiểm thử phải xác nhận cả chuỗi HTML sinh ra và cấu trúc DOM sau khi trình duyệt parse. Với URL, cần xác nhận parser tạo ra đúng scheme, hostname, port, path và origin dự kiến.

### 10.1. Kiểm thử tag name và attribute name

| Nhóm kiểm thử | Điều cần xác nhận |
|---|---|
| Tag name từ dữ liệu đầu vào | Chỉ giá trị ánh xạ trong allowlist tạo được phần tử |
| Tag name không biết | Bị từ chối hoặc ánh xạ về component mặc định an toàn |
| Custom element | Chỉ component đã đăng ký được phép tạo |
| Attribute name động | Chỉ thuộc tính được allowlist theo loại phần tử được gán |
| Event handler | Không có dữ liệu đầu vào nào tạo thuộc tính on* |
| Style | Không có CSS tùy ý được ghép từ request |
| Thuộc tính boolean | Chỉ mã tin cậy quyết định sự hiện diện và giá trị |
| DOM structure | Không phát sinh thẻ hoặc thuộc tính ngoài schema dự kiến |

### 10.2. Kiểm thử URL

- Scheme được phép và không được phép.
- Host chính xác, host giả mạo có chứa tên miền tin cậy trong chuỗi và subdomain.
- Port mặc định và port ngoài chính sách.
- URL có username/password trong authority.
- Relative URL và protocol-relative URL.
- URL có khoảng trắng, ký tự điều khiển hoặc percent-encoding bất thường.
- Unicode hostname và IDNA.
- URL có redirect tới đích khác.
- URL được dùng trong href, src, action, formaction và srcset.
- URL được server tải, bao gồm kết quả DNS và từng bước redirect.

Dùng parser chuẩn trong test để xác nhận giá trị cuối cùng mà trình duyệt hoặc HTTP client sẽ sử dụng. Không chỉ kiểm tra một biểu thức chính quy trên chuỗi gốc.

### 10.3. Kiểm thử sanitizer và template

- Xác nhận sanitizer loại bỏ tag và attribute không nằm trong allowlist.
- Xác nhận URL không được phép bị loại bỏ hoặc xử lý theo chính sách.
- Kiểm tra raw HTML helper và vị trí tắt auto-escaping.
- Kiểm tra dữ liệu đi qua preview, email, export và trang quản trị.
- Kiểm tra SSR và client-side rendering tạo cấu trúc tương đương.
- Kiểm tra cập nhật thư viện parser hoặc sanitizer không làm thay đổi chính sách ngoài dự kiến.
- Kiểm tra CSP và Trusted Types nếu được sử dụng, đồng thời xác nhận không có sink ngoài kiểm soát.

Mọi trường hợp kiểm thử phải dùng dữ liệu thử nghiệm vô hại trong môi trường được phép. Mục tiêu là chứng minh cấu trúc và đích URL được kiểm soát, không cần thực thi mã hoặc truy cập tài nguyên thật.

## 11. Sai lầm thường gặp

- **HTML-escape tên thẻ:** encoding không biến tag name do người dùng chọn thành cấu trúc được phép.
- **HTML-escape tên thuộc tính:** attribute name là cú pháp; cần cố định hoặc allowlist.
- **Dùng một allowlist thuộc tính cho mọi thẻ:** ngữ nghĩa thuộc tính phụ thuộc phần tử.
- **Tin setAttribute luôn an toàn:** API không tự quyết định tên thuộc tính hoặc xác minh URL.
- **Cho phép mọi scheme trừ vài scheme bị cấm:** hãy allowlist scheme cần thiết.
- **Kiểm tra URL bằng startsWith hoặc includes:** chuỗi hiển thị không chứng minh hostname hoặc origin.
- **URL-encode toàn bộ URL:** làm hỏng cấu trúc scheme, authority, path và query.
- **Chỉ HTML-encode URL:** bảo vệ cú pháp attribute nhưng không xác minh đích.
- **Chỉ kiểm tra href:** bỏ sót src, action, formaction, srcset, poster và các điểm xuất khác.
- **Tin URL nội bộ vì có cùng tiền tố:** cần parse origin và kiểm tra đích sau resolve hoặc redirect.
- **Để người dùng điều khiển event handler hoặc style:** đây là các context có ngữ nghĩa thực thi riêng.
- **Dùng regex để sanitize HTML:** parser HTML thực tế có hành vi phức tạp hơn regex.
- **Tin sanitizer mà không kiểm tra cấu hình:** sanitizer cần allowlist rõ ràng, được cập nhật và kiểm thử.
- **Bỏ qua SSRF khi server tải URL:** URL validation cần kết hợp kiểm soát DNS, redirect và egress.
- **Không kiểm tra DOM sau parse:** chuỗi response không phản ánh đầy đủ cấu trúc và hành vi cuối cùng của trình duyệt.

## 12. Checklist review

Trước khi phát hành tính năng tạo HTML hoặc nhận URL từ người dùng, hãy xác nhận:

- [ ] Tag name đến từ component hoặc allowlist cố định.
- [ ] Không có template ghép tag name tùy ý từ dữ liệu đầu vào.
- [ ] Attribute name là cố định hoặc được allowlist theo từng loại phần tử.
- [ ] Không cho phép event handler attributes do người dùng điều khiển.
- [ ] Không nhận CSS tùy ý qua style hoặc các context tương tự.
- [ ] Các thuộc tính boolean và thuộc tính form nhạy cảm do mã ứng dụng quyết định.
- [ ] DOM API chỉ nhận tag và attribute đã được kiểm soát.
- [ ] URL được parse bằng thư viện chuẩn, không tách bằng regex hoặc kiểm tra chuỗi con.
- [ ] Scheme, hostname, port, origin và credential được kiểm tra theo chính sách.
- [ ] Relative URL được resolve trên base đáng tin cậy và kiểm tra origin kết quả.
- [ ] URL component encoding được áp dụng khi xây dựng từng phần URL.
- [ ] HTML attribute encoding được áp dụng khi URL được nhúng vào HTML.
- [ ] Redirect và URL server-side tải tài nguyên có kiểm soát đích cuối.
- [ ] Rich HTML được sanitizer bằng parser và allowlist tag, attribute, URL.
- [ ] Có kiểm thử DOM, URL parser, redirect, sanitizer và các đường render liên quan.
- [ ] Log và cảnh báo không lưu token, dữ liệu cá nhân hoặc payload nhạy cảm không cần thiết.

Tag name, attribute name và URL đều có ngữ nghĩa cấu trúc hoặc hành vi riêng. Hãy để mã tin cậy quyết định phần tử và thuộc tính được tạo, dùng allowlist cụ thể khi nghiệp vụ cần lựa chọn động, và parse URL thành các thành phần để kiểm tra đích thực tế. Khi kết hợp lựa chọn cấu trúc, validation ngữ nghĩa và encoding theo context, ứng dụng có thể hiển thị dữ liệu linh hoạt mà vẫn giữ quyền kiểm soát đối với DOM, điều hướng và việc tải tài nguyên.
