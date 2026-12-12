# Không trả JSON dưới text/html

## Mục tiêu

JSON là định dạng dữ liệu, còn HTML là định dạng tài liệu có thể chứa markup và nội dung được trình duyệt diễn giải. Nếu một endpoint trả JSON nhưng khai báo Content-Type là text/html, trình duyệt và các thành phần trung gian có thể xử lý response như tài liệu HTML thay vì dữ liệu JSON. Điều này có thể dẫn tới XSS, hiển thị sai nội dung, sai hành vi cache, lỗi tích hợp và khó kiểm soát cách dữ liệu được tiêu thụ.

Mỗi response phải khai báo đúng kiểu nội dung mà nó thực sự chứa. Với JSON API, dùng Content-Type là application/json, kèm charset phù hợp nếu cần, và bật X-Content-Type-Options: nosniff để giảm nguy cơ trình duyệt tự suy đoán MIME type. Client cũng phải parse response theo hợp đồng JSON, thay vì đưa response vào HTML như markup.

Bài học này thuộc phạm vi bảo vệ dữ liệu không tin cậy khi vào và ra khỏi ứng dụng. Nội dung giải thích sự khác nhau giữa media type của request và response, cách cấu hình header, cách xử lý lỗi và cache, cách tránh đưa JSON vào HTML sai context, cùng các kiểm thử xác nhận trình duyệt và API client nhận đúng định dạng.

Sau bài học, người học có thể:

1. Giải thích vì sao response JSON không được khai báo hoặc phục vụ dưới text/html.
2. Phân biệt Content-Type, Accept và MIME sniffing.
3. Thiết lập Content-Type application/json và X-Content-Type-Options: nosniff cho API.
4. Dùng JSON serializer và parser chuẩn, không tự ghép hoặc render JSON như HTML.
5. Bảo đảm response lỗi, response rỗng, download và các phiên bản API có media type nhất quán.
6. Kiểm soát cache, CORS, xác thực và quyền truy cập mà không nhầm chúng với MIME type.
7. Kiểm thử header, body, browser behavior và các đường đi qua proxy hoặc CDN.

## 1. JSON và HTML có mục đích khác nhau

### 1.1. JSON là dữ liệu, HTML là tài liệu

JSON biểu diễn các giá trị như object, array, string, number, boolean và null. JSON không định nghĩa giao diện và không yêu cầu trình duyệt tạo DOM. Một response JSON điển hình có thể chứa thông tin hồ sơ:

    {
      "id": "u-1042",
      "displayName": "Lan",
      "active": true
    }

HTML là một tài liệu có cấu trúc gồm element, attribute và text node. Trình duyệt parse HTML để tạo DOM, tải tài nguyên và áp dụng hành vi của các phần tử. Nếu cùng một response JSON được gửi với Content-Type text/html, browser có thể xử lý nội dung theo HTML parsing rules thay vì xem nó là dữ liệu API.

Sự khác biệt này quan trọng khi JSON chứa chuỗi do người dùng kiểm soát. Một trường bình luận có thể chứa ký tự giống markup. Khi response được parse đúng là JSON, các ký tự đó là giá trị chuỗi. Khi response bị xử lý như HTML, trình duyệt có thể tạo element hoặc diễn giải markup theo nội dung thực tế.

### 1.2. Content-Type mô tả kiểu nội dung của response

Header Content-Type cho biết media type và, khi phù hợp, charset của nội dung response. Với JSON API, kiểu thường dùng là:

    Content-Type: application/json

Có thể chỉ định charset UTF-8 theo quy ước của hệ thống, nhưng JSON trao đổi trên web nên dùng UTF-8. Không khai báo application/json rồi gửi HTML error page hoặc nội dung khác trong cùng response; header và body phải thống nhất.

Không trả JSON dưới các kiểu sau:

- text/html: khiến response được xem như HTML document.
- text/plain: có thể hiển thị văn bản nhưng không thể hiện hợp đồng JSON; client có thể xử lý sai hoặc dựa vào sniffing.
- application/octet-stream: phù hợp với nội dung nhị phân không có media type chuyên biệt, không phải mặc định cho JSON API.
- Một media type tùy chỉnh không được client và server thống nhất: có thể gây lỗi parse, cache hoặc tích hợp.

Nếu API trả JSON, hãy khai báo application/json nhất quán ở mọi đường response, gồm thành công, lỗi validation, lỗi authorization và lỗi hệ thống.

### 1.3. Content-Type không phải Accept

Hai header này có vai trò khác nhau:

| Header | Hướng truyền | Ý nghĩa |
|---|---|---|
| Content-Type | Request hoặc response | Kiểu dữ liệu thực sự có trong message body |
| Accept | Request từ client | Các media type client có thể nhận |
| X-Content-Type-Options | Response | Chỉ thị trình duyệt không tự suy đoán kiểu nội dung trong các trường hợp được hỗ trợ |

Ví dụ, client gửi Accept: application/json để yêu cầu JSON. Server phải chọn response phù hợp và khai báo Content-Type tương ứng. Accept không tự biến body thành JSON và cũng không bảo vệ response nếu server vẫn gửi text/html.

Với request có JSON body, client gửi Content-Type: application/json để mô tả body request. Server parse theo media type đó, kiểm tra schema và trả response với Content-Type riêng phù hợp với body response.

## 2. Vì sao JSON dưới text/html tạo rủi ro?

### 2.1. Trình duyệt có thể parse body như HTML

Khi response được khai báo text/html, browser xử lý body theo HTML parsing model. Nếu body chứa chuỗi có thể tạo element, attribute hoặc cấu trúc HTML, nội dung có thể được diễn giải thành DOM.

Điều này đặc biệt đáng chú ý khi:

- JSON có trường chứa nội dung do người dùng gửi.
- API trả dữ liệu lưu trữ trước đó từ database.
- Endpoint được mở trực tiếp trong browser hoặc được điều hướng tới.
- Một trang khác nhúng response bằng cơ chế khiến browser xử lý nó như tài liệu HTML.
- Proxy, gateway hoặc framework thay đổi Content-Type mà không thay body tương ứng.

Đừng giả định body “trông giống JSON” thì browser sẽ luôn xử lý là JSON. MIME type, cách điều hướng, chế độ tiêu thụ và các quy tắc browser đều có vai trò.

### 2.2. Rủi ro XSS và diễn giải sai dữ liệu

Nếu dữ liệu JSON chứa markup hoặc nội dung có ý nghĩa đặc biệt với HTML parser, response bị phục vụ dưới text/html có thể tạo ra XSS trong một số điều kiện. Hậu quả phụ thuộc body, browser, origin, cách endpoint được truy cập và chính sách bảo mật của trang.

Một số trường hợp có thể chỉ gây hiển thị sai hoặc lỗi parse. Trường hợp khác có thể tạo DOM không mong muốn hoặc khiến nội dung bị xử lý như tài liệu HTML. Không nên dựa vào việc payload hiện tại “chỉ có object JSON” để biện minh cho Content-Type sai; schema và dữ liệu có thể thay đổi theo thời gian.

Content-Type đúng làm cho browser và client có cơ sở xử lý response theo định dạng JSON. X-Content-Type-Options: nosniff bổ sung một lớp phòng vệ để ngăn một số hành vi MIME sniffing. Hai header này không thay thế output encoding khi dữ liệu sau đó được hiển thị trong HTML.

### 2.3. Rủi ro tích hợp và vận hành

Sai media type còn gây hậu quả ngoài XSS:

- Client gọi JSON parser có thể từ chối response hoặc rơi vào nhánh xử lý lỗi.
- Một số thư viện HTTP, browser API hoặc gateway có thể xử lý khác nhau dựa trên Content-Type.
- CDN hoặc proxy có thể cache và phân phối nội dung theo metadata không chính xác.
- Công cụ giám sát có thể phân loại sai response và bỏ qua lỗi.
- API consumer có thể hiển thị dữ liệu theo cách không mong muốn hoặc ghi response vào log như văn bản.
- Response lỗi HTML từ reverse proxy có thể bị client hiểu nhầm là response JSON, làm mất thông tin lỗi có cấu trúc.

Một hợp đồng API ổn định cần body, status code và header nhất quán. Nếu server không thể trả JSON trong một trường hợp, cần khai báo rõ kiểu nội dung thực tế và bảo đảm client có nhánh xử lý tương ứng.

## 3. Cấu hình response JSON an toàn

### 3.1. Thiết lập media type đúng tại server

Dùng response helper hoặc framework API đã được thiết kế để serialize JSON. Ví dụ khái niệm:

    const payload = {
      id: user.id,
      displayName: user.displayName
    };

    return response
      .status(200)
      .type("application/json")
      .json(payload);

Tên API cụ thể tùy framework. Điều quan trọng là response helper phải:

- Serialize object bằng JSON serializer chuẩn.
- Đặt Content-Type là application/json.
- Không render object qua HTML template engine.
- Giữ status code và header đúng với response body.
- Không cho phép một middleware phía sau ghi đè Content-Type thành text/html.

Nếu framework có helper json() tự đặt media type, hãy dùng helper đó thay cho render() hoặc send() không rõ ngữ nghĩa. Kiểm tra tài liệu và hành vi thực tế của phiên bản framework.

### 3.2. Bổ sung X-Content-Type-Options: nosniff

Đối với response API JSON, nên thiết lập:

    X-Content-Type-Options: nosniff

Header này yêu cầu browser không tự suy đoán MIME type trong các tình huống được hỗ trợ, thay vào đó tôn trọng Content-Type được khai báo. Nó giúp giảm nguy cơ một response có media type không chính xác bị xử lý như một loại nội dung khác.

nosniff không sửa một Content-Type sai. Nếu response JSON được khai báo text/html, nosniff không biến nó thành application/json. Hãy sửa media type trước, sau đó dùng nosniff như lớp phòng vệ bổ sung.

Cần xác nhận header được áp dụng ở response cuối cùng sau middleware, reverse proxy, CDN và gateway. Nếu ứng dụng đặt header đúng nhưng proxy ghi đè, client vẫn nhận metadata sai.

### 3.3. Charset và encoding

JSON trao đổi giữa các hệ thống nên được mã hóa UTF-8. Server cần serialize chuỗi Unicode đúng chuẩn và response body phải chứa byte UTF-8. Tránh tạo JSON bằng cách encode từng trường theo charset khác rồi ghép byte tùy tiện.

Nếu framework đặt Content-Type là application/json; charset=utf-8, hãy giữ nhất quán. Không khai báo charset khác với encoding thực tế. Client nên parse JSON bằng thư viện chuẩn và không tự decode byte theo một charset suy đoán.

### 3.4. Không dùng HTML renderer cho JSON endpoint

Một lỗi kiến trúc thường gặp là dùng chung handler hoặc template cho nhiều kiểu response:

    // Không render dữ liệu API như một trang HTML:
    return render("profile", userObject);

    // Dùng JSON serializer cho API:
    return jsonResponse(userObject);

Phân tách rõ endpoint HTML và endpoint JSON. Nếu một route hỗ trợ nhiều representation qua content negotiation, hãy xác định media type dựa trên Accept theo chính sách, serialize đúng định dạng và trả Vary: Accept khi response cache phụ thuộc vào header đó.

Không trả cùng một body dưới nhiều Content-Type tùy ý. Mỗi representation cần được tạo đúng định dạng và có header phù hợp.

## 4. Bảo đảm mọi response path đều nhất quán

### 4.1. Response thành công và lỗi

Không chỉ endpoint thành công mới cần application/json. Các response sau cũng cần hợp đồng rõ:

- Lỗi validation, ví dụ field sai kiểu hoặc thiếu trường.
- Lỗi authentication và authorization.
- Tài nguyên không tồn tại.
- Rate limit hoặc request vượt giới hạn.
- Lỗi nghiệp vụ.
- Lỗi không dự kiến từ ứng dụng.

Ví dụ cấu trúc lỗi JSON:

    {
      "error": {
        "code": "VALIDATION_FAILED",
        "message": "Dữ liệu yêu cầu không hợp lệ",
        "requestId": "req-8f2c"
      }
    }

Không trả stack trace, câu SQL, đường dẫn máy chủ, token, secret hoặc thông tin cấu hình trong error body. Nội dung lỗi có thể an toàn về định dạng nhưng vẫn rò rỉ dữ liệu nếu chứa chi tiết nội bộ.

### 4.2. Lỗi do proxy, gateway hoặc web server

Một API có thể trả JSON ở tầng ứng dụng nhưng request lại bị chặn ở proxy hoặc gateway. Thành phần trung gian có thể trả trang lỗi HTML, ví dụ khi request quá lớn, timeout hoặc route không tồn tại.

Client gọi API cần kiểm tra:

1. HTTP status code.
2. Content-Type response.
3. Body có parse được theo định dạng dự kiến không.
4. Request ID hoặc mã lỗi có sẵn để điều tra không.

Không giả định mọi response từ một API host đều là JSON. Client cần xử lý trường hợp gateway trả HTML hoặc plain text một cách an toàn, không đưa body đó vào DOM bằng innerHTML và không làm lộ nội dung nhạy cảm trong thông báo lỗi.

Ở phía server, cấu hình error handler của proxy và gateway để trả JSON cho API route nếu sản phẩm yêu cầu hợp đồng JSON xuyên suốt. Nếu không thể bảo đảm, tài liệu API phải nêu rõ các trường hợp response có thể mang media type khác.

### 4.3. Response rỗng và các status đặc biệt

Một số status không có response body, chẳng hạn 204 No Content. Không gửi một chuỗi JSON hoặc trang HTML nếu hợp đồng và status quy định body rỗng. Với HEAD, server trả header tương ứng với representation của GET nhưng không gửi body.

Đối với redirect, response có thể không phải JSON; client cần xử lý theo redirect policy. Không gắn application/json cho một HTML page hoặc redirect document chỉ để mọi response có cùng header. Header phải mô tả body thực tế.

### 4.4. Download JSON

Nếu endpoint cung cấp file JSON để tải xuống, media type vẫn cần phản ánh nội dung JSON, thường là application/json. Có thể dùng Content-Disposition: attachment với filename được tạo hoặc kiểm tra an toàn để trình duyệt tải file thay vì hiển thị inline.

Tên file không được ghép tùy ý vào header. Hãy dùng API xây dựng Content-Disposition hoặc encode filename theo chuẩn phù hợp, giới hạn ký tự và tránh CR/LF. Nếu response là export chứa dữ liệu nhạy cảm, cần authorization, kiểm soát cache và chính sách lưu giữ phù hợp.

## 5. Serialize JSON đúng cách

### 5.1. Không tự ghép JSON bằng chuỗi

Không xây dựng JSON bằng nối chuỗi hoặc thay thế ký tự thủ công:

    // Không tự ghép JSON:
    const body = '{"name":"' + userName + '"}';

Cách này dễ tạo JSON sai định dạng hoặc làm dữ liệu thay đổi cấu trúc. Dùng JSON serializer của ngôn ngữ hoặc framework:

    const body = JSON.stringify({
      name: userName
    });

Serializer chịu trách nhiệm escape string theo JSON grammar. Tuy nhiên, JSON serialization chỉ tạo JSON hợp lệ; nó không phải HTML encoding và không tự bảo vệ khi chuỗi JSON được chèn vào tài liệu HTML.

### 5.2. JSON response không phải HTML template

Nếu client nhận JSON, hãy parse nó như JSON:

    const response = await fetch("/api/profile", {
      headers: { "Accept": "application/json" }
    });

    if (!response.ok) {
      handleApiError(response.status);
    }

    const contentType = response.headers.get("content-type") || "";

    if (!contentType.toLowerCase().startsWith("application/json")) {
      throw new Error("Unexpected response media type");
    }

    const profile = await response.json();
    nameElement.textContent = profile.displayName;

Trong ví dụ này, client xác nhận media type, parse JSON bằng response.json() và đưa một trường văn bản vào DOM qua textContent. Không đưa toàn bộ JSON string vào innerHTML.

Nếu API dùng vendor media type như application/vnd.example.profile+json, client có thể chấp nhận loại đó theo hợp đồng. Đừng dùng kiểm tra chuỗi quá rộng như chỉ tìm từ json ở bất kỳ vị trí nào trong header; hãy parse media type hoặc kiểm tra allowlist các loại được hỗ trợ.

### 5.3. JSON parse không thay thế validation

JSON parser xác nhận cú pháp JSON, không xác nhận schema hay quy tắc nghiệp vụ. Sau khi parse, client hoặc server cần kiểm tra kiểu, trường bắt buộc, giới hạn và quyền truy cập theo hợp đồng.

Ví dụ, một response có thể chứa trường role hoặc accountStatus mà client không nên dùng để quyết định quyền. Authorization phải được thực hiện ở server. JSON đúng media type không có nghĩa nội dung đáng tin cậy hoặc người nhận được phép xem mọi trường.

## 6. Không nhúng JSON vào HTML sai context

### 6.1. JSON hợp lệ không tự động an toàn khi đặt trong thẻ script

Một số ứng dụng serialize object thành JSON rồi nhúng trực tiếp vào tài liệu HTML:

    <script>
      const initialState = [JSON_DATA];
    </script>

Đây là hai context lồng nhau: JSON grammar và HTML script/raw-text parsing. JSON serializer tạo JSON hợp lệ nhưng chuỗi JSON có thể chứa ký tự ảnh hưởng tới cách HTML parser nhận diện nội dung thẻ script. Vì vậy, không được giả định rằng JSON.stringify một object rồi nối vào HTML là luôn an toàn.

Ưu tiên tải dữ liệu từ endpoint application/json riêng rồi parse bằng response.json(). Nếu cần truyền state ban đầu trong HTML, dùng cơ chế serialization/embedding đã được framework kiểm chứng, có xử lý riêng cho HTML script context; không tự nối JSON vào template.

### 6.2. Không dùng JSON endpoint như script hoặc JSONP tùy tiện

Tránh cơ chế JSONP cũ, trong đó server bọc dữ liệu trong lời gọi hàm JavaScript và client tải endpoint bằng thẻ script. JSONP khiến dữ liệu được thực thi như script và có các rủi ro quyền truy cập khác với JSON API.

Dùng fetch hoặc XMLHttpRequest với response JSON và CORS được cấu hình theo nhu cầu. Không đặt Content-Type application/javascript cho dữ liệu JSON chỉ để thẻ script có thể tải nó. Nếu endpoint là JSON API, body phải là JSON và media type phải là application/json.

### 6.3. Output encoding vẫn cần thiết ở nơi hiển thị

Sau khi client parse JSON, các trường trong object vẫn có thể là dữ liệu không tin cậy. Nếu hiển thị chúng trong HTML, phải dùng textContent hoặc template auto-escaping. Nếu đưa vào attribute, URL, CSS hoặc JavaScript, phải áp dụng kiểm soát tương ứng cho context đích.

Content-Type application/json chỉ xác định cách response được tiêu thụ. Nó không đánh dấu mọi trường trong JSON là safe HTML, safe URL hoặc safe JavaScript.

## 7. MIME sniffing và X-Content-Type-Options

### 7.1. MIME sniffing là gì?

Một số user agent có thể suy đoán kiểu nội dung dựa trên body hoặc context khi header thiếu hoặc không rõ. Hành vi này có thể làm response được xử lý khác với ý định của server. MIME sniffing từng hỗ trợ tương thích với nội dung web cũ, nhưng có thể tạo rủi ro khi dữ liệu không tin cậy được phục vụ dưới kiểu không chính xác.

Để giảm rủi ro:

- Đặt Content-Type chính xác cho mọi response có body.
- Bật X-Content-Type-Options: nosniff.
- Không phục vụ dữ liệu người dùng dưới text/html hoặc loại có thể thực thi nếu đó không phải mục đích.
- Dùng Content-Disposition phù hợp cho tệp tải xuống.
- Đặt Content-Type nhất quán ở ứng dụng, reverse proxy, gateway và CDN.
- Kiểm thử browser behavior với các response có nội dung thử nghiệm.

### 7.2. nosniff không thay thế các kiểm soát khác

nosniff không phải sanitizer, không validate JSON, không xác thực người dùng và không bảo đảm mọi browser xử lý mọi tình huống giống nhau. Nó cũng không sửa body hoặc header sai.

Các kiểm soát vẫn cần có:

- JSON serializer chuẩn.
- Content-Type application/json.
- Schema validation và giới hạn request/response.
- Authentication và authorization.
- CORS đúng phạm vi.
- Output encoding khi dữ liệu được hiển thị ở context khác.
- Cache policy và kiểm soát rò rỉ dữ liệu.
- Logging an toàn, không ghi token hoặc dữ liệu nhạy cảm.

## 8. CORS, CSRF và quyền truy cập là lớp riêng

JSON API thường được truy cập từ browser, vì vậy cần phân biệt MIME type với chính sách cross-origin và quyền.

### 8.1. CORS

CORS xác định browser có cho JavaScript ở một origin đọc response từ origin khác hay không. CORS không thay đổi media type và không làm response text/html trở thành JSON.

Chỉ cho phép origin được tin cậy theo nhu cầu. Tránh phản chiếu tùy tiện giá trị Origin vào Access-Control-Allow-Origin. Nếu response thay đổi theo Origin, cấu hình Vary: Origin để cache không chia sẻ nhầm representation giữa các origin.

Nếu API dùng credential, không kết hợp Access-Control-Allow-Credentials: true với wildcard origin. Cấu hình CORS cần dựa trên danh sách origin rõ ràng và kiểm tra cả preflight khi cần.

### 8.2. CSRF và JSON request

Không giả định request JSON tự động miễn nhiễm CSRF. Browser có thể gửi một số dạng request cross-origin và ứng dụng có thể có endpoint nhận dữ liệu qua nhiều content type. Bảo vệ CSRF cần dựa trên cơ chế xác thực, cookie SameSite phù hợp, token CSRF hoặc kiểm tra nguồn request theo thiết kế.

Ở server, chỉ chấp nhận Content-Type request mà endpoint hỗ trợ. Nếu endpoint yêu cầu application/json, từ chối form-urlencoded hoặc text/plain khi chúng không thuộc hợp đồng. Tuy nhiên, việc kiểm tra Content-Type không thay thế token CSRF hoặc authorization.

### 8.3. Authorization và dữ liệu trả về

Một response application/json vẫn có thể rò rỉ dữ liệu nếu trả quá nhiều trường hoặc không kiểm tra quyền. Chỉ serialize các trường mà caller được phép xem. Không dựa vào client để ẩn field nhạy cảm. Không đưa token, password hash, secret, thông tin nội bộ hoặc dữ liệu cá nhân không cần thiết vào JSON response.

## 9. Cache, proxy và content negotiation

### 9.1. Cache phải giữ đúng metadata và representation

CDN, reverse proxy và browser cache có thể lưu response cùng header. Nếu cùng một URL trả HTML hoặc JSON tùy Accept, cần dùng content negotiation đúng và đặt Vary: Accept. Nếu không, cache có thể phân phối body hoặc Content-Type của một representation cho client mong đợi representation khác.

Nếu response chứa dữ liệu cá nhân hoặc phụ thuộc quyền, dùng Cache-Control phù hợp, ví dụ private hoặc no-store tùy trường hợp. Không cache response nhạy cảm ở shared cache nếu chưa có thiết kế rõ về khóa cache và phân tách người dùng.

### 9.2. Không để proxy tự đổi Content-Type

Kiểm tra các lớp trung gian:

- Reverse proxy có thêm default_type hoặc MIME mapping không?
- API gateway có biến response JSON thành text/html khi xử lý lỗi không?
- CDN có áp dụng content-type override hoặc transform response không?
- Compression hoặc body transformation có làm metadata không còn khớp không?
- Middleware có đặt Content-Type trước khi biết representation cuối cùng không?

Header cần được xác minh ở response cuối mà client thực sự nhận, không chỉ trong unit test của controller.

### 9.3. Accept và Vary

Nếu endpoint luôn trả JSON, có thể quy định response là application/json bất kể Accept, hoặc trả 406 Not Acceptable khi client không chấp nhận JSON, tùy hợp đồng. Nếu endpoint hỗ trợ nhiều representation, phải chọn theo Accept và khai báo Vary: Accept.

Không dùng Accept để quyết định có được bỏ qua authentication hoặc authorization. Content negotiation là lựa chọn representation, không phải kiểm soát truy cập.

## 10. Logging và xử lý lỗi an toàn

Log response JSON hoặc request body không đúng cách có thể làm lộ thông tin nhạy cảm. Không ghi toàn bộ body theo mặc định. Hãy chọn các trường phục vụ chẩn đoán, che token, cookie, mật khẩu, dữ liệu cá nhân và thông tin thanh toán.

Đối với response sai media type:

- Ghi mã route, status code, Content-Type thực tế và request ID.
- Ghi nhận thành phần đã thay đổi header nếu có trace.
- Không ghi toàn bộ response body nếu nó chứa dữ liệu người dùng hoặc bí mật.
- Tạo metric cho tỷ lệ response JSON có media type sai hoặc body không parse được.
- Phân biệt lỗi do ứng dụng với lỗi do proxy/gateway.

Error handler không được trả stack trace hoặc trang debug HTML cho API production. Nếu API cam kết JSON, hãy cấu hình exception handler để trả error envelope JSON với mã lỗi ổn định. Nếu lỗi xảy ra trước khi request tới ứng dụng, proxy cần có chính sách response phù hợp hoặc tài liệu client phải xử lý media type khác một cách an toàn.

## 11. Ví dụ tổng hợp: endpoint hồ sơ người dùng

Giả sử endpoint GET /api/profile trả thông tin hồ sơ hiện tại. Dữ liệu gồm tên hiển thị, email và trạng thái tài khoản.

Response đúng:

    HTTP/1.1 200 OK
    Content-Type: application/json; charset=utf-8
    X-Content-Type-Options: nosniff
    Cache-Control: private, no-store

    {
      "displayName": "Lan",
      "email": "lan@example.test",
      "active": true
    }

Các bước thiết kế:

1. Xác thực caller và lấy user ID từ identity đã xác minh.
2. Kiểm tra quyền truy cập hồ sơ.
3. Chọn đúng trường được phép trả về.
4. Serialize bằng JSON serializer.
5. Đặt Content-Type application/json và X-Content-Type-Options: nosniff.
6. Áp dụng Cache-Control phù hợp với dữ liệu cá nhân.
7. Client xác nhận media type và parse bằng response.json().
8. Client hiển thị tên và email bằng textContent hoặc template auto-escaping.

Nếu proxy trả một trang lỗi HTML vì timeout, client cần phát hiện Content-Type không phải JSON và hiển thị lỗi chung phù hợp. Không đưa body lỗi vào innerHTML và không giả định đó là object JSON.

## 12. Kiểm thử và tiêu chí chấp nhận

### 12.1. Kiểm thử header và body

| Trường hợp | Kết quả mong đợi |
|---|---|
| Response thành công | Content-Type là application/json; body parse được bằng JSON parser |
| Lỗi validation | Error body JSON, media type đúng và không có chi tiết nội bộ |
| Lỗi authorization | Status phù hợp, JSON error envelope theo hợp đồng |
| Lỗi hệ thống | Không có stack trace; media type nhất quán nếu API cam kết JSON |
| Body rỗng | Status và body tuân thủ quy tắc HTTP, không gửi body giả |
| HEAD | Không gửi body; header mô tả representation tương ứng |
| Download JSON | application/json và Content-Disposition được xây dựng an toàn |
| Accept không phù hợp | Hành vi theo hợp đồng: JSON nhất quán hoặc 406 |
| Proxy/gateway error | Client nhận biết media type thực tế và không render body như HTML |
| Cache | Không chia sẻ response cá nhân hoặc nhầm representation |

### 12.2. Kiểm thử browser và client

- Mở endpoint trực tiếp trong browser và xác nhận response được nhận diện là JSON.
- Kiểm tra X-Content-Type-Options: nosniff ở response cuối.
- Kiểm tra body JSON có chuỗi chứa ký tự giống HTML vẫn được parse thành dữ liệu.
- Xác nhận client không đưa JSON string hoặc error body vào innerHTML.
- Xác nhận response text/html bị client từ chối khi endpoint yêu cầu JSON.
- Kiểm tra các media type JSON được hỗ trợ, bao gồm vendor +json nếu có.
- Kiểm tra CORS, credential và preflight theo origin được phép.
- Kiểm tra proxy, CDN, compression và cache không làm sai Content-Type.

### 12.3. Kiểm thử regression

Mỗi lỗi MIME mismatch hoặc JSON bị render như HTML cần có regression test tại response path tương ứng. Khi thay framework, middleware, API gateway hoặc CDN, xác minh lại Content-Type và nosniff trên response cuối.

Có thể thêm kiểm tra tự động trong integration test: với mọi route API JSON, xác nhận status, Content-Type, body parse được và header bảo vệ. Danh sách route phải bao gồm error handler và endpoint phiên bản cũ vẫn đang được hỗ trợ.

## 13. Sai lầm thường gặp

- **Trả JSON dưới text/html:** khiến browser có thể parse dữ liệu như tài liệu HTML.
- **Nghĩ body giống JSON là đủ:** client và browser cần media type chính xác.
- **Dùng text/plain làm mặc định:** không thể hiện đúng hợp đồng JSON và dễ gây xử lý không nhất quán.
- **Cho rằng nosniff sửa Content-Type sai:** header này không chuyển HTML thành JSON.
- **Chỉ đặt header ở controller:** middleware, proxy hoặc CDN có thể ghi đè.
- **Chỉ kiểm tra response thành công:** error handler có thể trả HTML dưới cùng API route.
- **Tự ghép JSON:** dễ tạo dữ liệu sai định dạng; dùng serializer.
- **Đưa JSON vào innerHTML:** JSON là dữ liệu, không phải markup.
- **Nhúng JSON trực tiếp vào script:** cần xử lý cả HTML script context; ưu tiên endpoint JSON riêng.
- **Dùng JSONP để tránh CORS:** biến dữ liệu thành script thực thi và mở rộng rủi ro.
- **Tin Content-Type là authorization:** MIME type không xác minh danh tính hoặc quyền.
- **Tin JSON request không có CSRF:** cần kiểm soát CSRF theo cơ chế xác thực và cookie.
- **Bỏ qua cache và Vary:** có thể phân phối nhầm representation hoặc dữ liệu cá nhân.
- **Ghi toàn bộ JSON vào log:** có thể lộ token, thông tin cá nhân hoặc bí mật.
- **Chỉ test controller:** không kiểm tra response cuối sau proxy và CDN.

## 14. Checklist review

Trước khi phát hành JSON API, hãy xác nhận:

- [ ] Body JSON được tạo bằng serializer chuẩn.
- [ ] Mọi response JSON có Content-Type application/json và UTF-8 phù hợp.
- [ ] Response JSON có X-Content-Type-Options: nosniff.
- [ ] Không có middleware hoặc proxy ghi đè media type thành text/html.
- [ ] Response thành công và lỗi tuân thủ cùng hợp đồng media type.
- [ ] Status không body như 204 và HEAD được xử lý đúng.
- [ ] Client kiểm tra media type và parse bằng JSON parser chuẩn.
- [ ] JSON không được đưa vào innerHTML hoặc render như markup.
- [ ] Nếu nhúng state vào HTML, dùng cơ chế embedding an toàn theo script context.
- [ ] Không dùng JSONP cho API dữ liệu thông thường.
- [ ] Schema validation, authorization và data minimization vẫn được áp dụng.
- [ ] CORS, CSRF và cookie được cấu hình độc lập theo threat model.
- [ ] Cache-Control và Vary phù hợp với representation và dữ liệu.
- [ ] Proxy, gateway và CDN giữ nguyên Content-Type chính xác.
- [ ] Log không lưu token, cookie, secret hoặc payload nhạy cảm không cần thiết.
- [ ] Integration test xác minh header và body trên response cuối.

JSON phải được phục vụ như dữ liệu JSON. Đặt application/json cho response, bật nosniff, serialize bằng thư viện chuẩn và kiểm tra header ở đầu cuối giúp browser, client, proxy và cache thống nhất cách hiểu nội dung. Khi dữ liệu JSON được đưa vào giao diện, tiếp tục xử lý từng trường theo HTML, URL hoặc context đích; media type đúng là ranh giới tiêu thụ dữ liệu, không phải dấu xác nhận mọi nội dung bên trong đều an toàn.
