# Khi nào người dùng được phép nhập HTML

## Mục tiêu

HTML do người dùng gửi có thể tạo ra nội dung phong phú như tiêu đề, đoạn văn, danh sách, liên kết và hình ảnh. Nhưng HTML cũng là ngôn ngữ cấu trúc mà trình duyệt phân tích để tạo DOM, tải tài nguyên và kết hợp với các ngữ cảnh có thể thực thi. Nếu ứng dụng lưu hoặc hiển thị nguyên văn HTML không tin cậy, nội dung đó có thể thay đổi trang, tạo XSS, tải tài nguyên ngoài ý muốn hoặc ảnh hưởng tới người dùng khác.

Vì vậy, câu hỏi không chỉ là người dùng có quyền gửi một nội dung hay không. Ứng dụng cần quyết định tính năng nào thực sự cần HTML, ai được dùng tính năng đó, loại markup nào được phép, ở đâu nội dung sẽ được hiển thị và cách kiểm soát nội dung trước mỗi lần render.

Nguyên tắc mặc định là nhận văn bản thuần hoặc dữ liệu có cấu trúc. Chỉ cho phép HTML khi có nhu cầu sản phẩm cụ thể không thể đáp ứng hợp lý bằng văn bản thuần hoặc một định dạng cấu trúc an toàn hơn. Khi cho phép, ứng dụng chỉ chấp nhận một tập con HTML được định nghĩa rõ, dùng sanitizer dựa trên parser được duy trì và tiếp tục bảo vệ theo context ở mọi điểm xuất dữ liệu.

Sau bài học, người học có thể:

1. Xác định trường hợp nghiệp vụ thực sự cần người dùng gửi HTML.
2. Phân biệt quyền tạo nội dung với quyền đưa markup tùy ý vào trang.
3. Chọn giữa văn bản thuần, Markdown, mô hình nội dung có cấu trúc và HTML giới hạn.
4. Thiết kế allowlist thẻ, thuộc tính và URL theo từng tính năng.
5. Áp dụng sanitizer ở ranh giới tin cậy và render nội dung đã kiểm soát đúng context.
6. Xử lý quyền người dùng, tenant, nội dung được chia sẻ, preview và các kênh xuất khác nhau.
7. Kiểm thử XSS, HTML parser edge cases, nội dung dán/import và thay đổi thư viện sanitizer.

## 1. HTML do người dùng gửi là một quyết định sản phẩm và bảo mật

### 1.1. Vì sao HTML cần được kiểm soát?

Khi trình duyệt nhận HTML, nó không hiển thị toàn bộ body như một chuỗi văn bản. Nó phân tích tag, attribute, namespace, URL và các nội dung đặc biệt để tạo cây DOM. Một số phần tử và thuộc tính có thể:

- Tạo liên kết hoặc điều hướng người dùng tới nơi khác.
- Tải hình ảnh, font, stylesheet, media hoặc tài nguyên từ máy chủ bên ngoài.
- Tạo biểu mẫu hoặc thay đổi cách dữ liệu được gửi.
- Nhúng tài liệu hoặc nội dung có parser riêng.
- Gắn hành vi sự kiện hoặc đưa dữ liệu vào JavaScript, CSS hay một ngữ cảnh thực thi khác.
- Thay đổi giao diện, che nội dung, giả mạo nút hoặc làm người dùng thao tác nhầm.

Một bình luận được lưu trong database vẫn là dữ liệu không tin cậy. Khi nhân viên hỗ trợ mở trang quản trị, nội dung đó có thể được render trong phiên có quyền cao hơn. Đây là lý do stored XSS thường có ảnh hưởng lớn hơn một lỗi chỉ xuất hiện trong phiên của người gửi.

### 1.2. Quyền gửi nội dung không đồng nghĩa với quyền gửi HTML tùy ý

Một người dùng có thể được phép:

- Tạo bình luận.
- Viết mô tả sản phẩm.
- Gửi nội dung trợ giúp hoặc bài viết.
- Chỉnh sửa hồ sơ.
- Đăng tài liệu cho một nhóm hoặc tenant.

Các quyền nghiệp vụ này không tự động cho phép họ tạo tag, attribute, script, stylesheet hoặc nội dung nhúng tùy ý. Quyền tạo bản ghi và quyền sử dụng một capability có rủi ro cao là hai quyết định khác nhau.

Ngay cả quản trị viên hoặc nhân viên nội bộ cũng có thể vô tình dán nội dung không an toàn, dùng tài khoản bị chiếm quyền hoặc tạo nội dung ảnh hưởng tới người khác. Không coi vai trò đặc quyền là lý do để bỏ qua sanitizer. Nếu một nhóm thật sự cần khả năng HTML rộng hơn, hãy xác định riêng phạm vi, người phê duyệt, nơi hiển thị và biện pháp cô lập.

### 1.3. Đánh giá theo nơi nội dung sẽ xuất hiện

Cùng một nội dung có mức rủi ro khác nhau tùy nơi render:

| Nơi hiển thị | Câu hỏi cần đánh giá |
|---|---|
| Trang công khai | Nội dung có thể ảnh hưởng mọi khách truy cập hoặc uy tín thương hiệu không? |
| Trang cá nhân | Một người dùng có thể tác động tới người xem hồ sơ khác không? |
| Trang quản trị | Nội dung có được xem trong phiên nhân viên có quyền cao không? |
| Hộp thư hỗ trợ | Nội dung có xuất hiện trong công cụ nội bộ hoặc quy trình xử lý dữ liệu khách hàng không? |
| Email HTML | Client email có parser và chính sách riêng; nội dung có thể được chuyển tiếp ra ngoài không? |
| Preview hoặc editor | Nội dung có được render ngay trong lúc nhập, trước khi lưu hoặc duyệt không? |
| Export, PDF hoặc báo cáo | Nội dung có đi qua template hoặc renderer khác không? |
| Ứng dụng di động/webview | Parser và API hiển thị có thể khác trình duyệt chính không? |

Không thể quyết định cho phép HTML chỉ dựa trên editor. Phải lập danh sách mọi điểm hiển thị và các hệ thống tiêu thụ nội dung.

## 2. Khi nào nên cho phép HTML?

### 2.1. Chỉ bật khi có nhu cầu rõ ràng

HTML giới hạn có thể phù hợp khi tính năng cần giữ lại ngữ nghĩa trình bày như đoạn văn, tiêu đề, danh sách, trích dẫn, liên kết hoặc một số hình ảnh. Ví dụ:

- Một hệ thống quản lý tri thức cho phép tác giả định dạng hướng dẫn dài.
- Một công cụ hỗ trợ cho phép nhân viên gửi câu trả lời có danh sách và liên kết.
- Một nền tảng nội dung cho phép biên tập viên tạo bài viết có định dạng.
- Một ứng dụng cộng tác cho phép rich text trong mô tả hoặc ghi chú.

Trong các trường hợp này, cần xác định chính xác tập chức năng. Nếu sản phẩm chỉ cần in đậm, nghiêng và danh sách, không có lý do để chấp nhận form, iframe, script, style hoặc các thành phần tải tài nguyên tùy ý.

### 2.2. Khi nào nên dùng văn bản thuần?

Văn bản thuần thường phù hợp cho:

- Tên, địa chỉ, mã định danh và nhãn giao diện.
- Bình luận ngắn, trạng thái, tiêu đề, thông báo và mô tả không cần định dạng.
- Trường tìm kiếm, tham số API và metadata.
- Nội dung được dùng trong log, email plain text hoặc hệ thống tích hợp.
- Trường mà markup không mang lại giá trị nghiệp vụ.

Khi hiển thị, dùng textContent hoặc template engine có auto-escaping. Không cần chạy HTML sanitizer nếu ứng dụng không cho phép markup; việc encode theo HTML text context đơn giản và ít rủi ro hơn.

### 2.3. Khi nào nên dùng Markdown hoặc dữ liệu có cấu trúc?

Nếu người dùng cần định dạng cơ bản, có thể nhận Markdown hoặc một mô hình dữ liệu có cấu trúc thay vì HTML thô.

Ví dụ, editor có thể lưu nội dung thành các node được định nghĩa:

    {
      "type": "document",
      "children": [
        {
          "type": "paragraph",
          "children": [
            { "type": "text", "value": "Hướng dẫn sử dụng" }
          ]
        },
        {
          "type": "list",
          "items": [
            { "type": "text", "value": "Bước đầu tiên" }
          ]
        }
      ]
    }

Ứng dụng kiểm tra schema, loại node, số lượng, độ sâu và giá trị. Khi hiển thị, renderer chỉ tạo component và element được hỗ trợ. Cách này giúp sản phẩm kiểm soát cấu trúc rõ hơn.

Markdown cũng cần được xử lý cẩn thận. Một số parser cho phép raw HTML trong Markdown hoặc hỗ trợ extension có thể tạo HTML rộng hơn dự kiến. Cần tắt raw HTML nếu không cần, giới hạn extension và sanitize HTML đầu ra nếu parser có thể sinh markup không tin cậy.

### 2.4. Bảng quyết định

| Nhu cầu | Lựa chọn ưu tiên | Điều kiện |
|---|---|---|
| Văn bản ngắn, không cần định dạng | Văn bản thuần | Render bằng textContent hoặc auto-escaping |
| Định dạng cơ bản | Markdown giới hạn hoặc rich-text schema | Parser/renderer có cấu hình chặt; sanitize HTML đầu ra nếu cần |
| Nội dung biên tập có danh sách, liên kết, hình ảnh | HTML giới hạn | Có allowlist, sanitizer parser-based và kiểm thử mọi điểm render |
| Nhúng widget hoặc nội dung tương tác | Component do ứng dụng quản lý | Không nhận raw HTML/JavaScript; dùng component registry và quyền riêng |
| Người dùng yêu cầu gửi bất kỳ HTML nào | Từ chối hoặc chuyển sang môi trường cô lập chuyên biệt | Chỉ cân nhắc nếu có threat model, sandbox, origin và quy trình quản trị riêng |

Nếu nhu cầu không thể giải thích bằng chức năng cụ thể, không bật HTML. Tính năng cho phép HTML là một capability bảo mật cần có chủ sở hữu, chính sách và quy trình thay đổi.

## 3. Xác định ai được phép dùng HTML và trong phạm vi nào

### 3.1. Quyền phải được kiểm tra ở phía máy chủ

Nếu chỉ một số vai trò được phép tạo rich content, server phải kiểm tra quyền trên mỗi request tạo, cập nhật, import và publish. Không dựa vào việc giao diện ẩn nút hoặc editor không hiển thị chế độ HTML.

Quyền nên được mô hình hóa theo hành động và tài nguyên:

- Ai được tạo nội dung rich text?
- Ai được sửa nội dung đã xuất bản?
- Ai được duyệt và publish?
- Ai được thêm liên kết hoặc media?
- Ai được thay đổi policy hoặc cấu hình sanitizer?
- Nội dung được chia sẻ trong một tenant, một nhóm hay toàn hệ thống?
- Người dùng có thể sửa nội dung thuộc người khác không?

Kiểm tra quyền trên từng tài nguyên, không chỉ vai trò tổng quát. Một tác giả có thể được phép sửa bài của nhóm mình nhưng không được sửa bài của tenant khác.

### 3.2. Phân biệt người tạo, người duyệt và người xem

Với nội dung có phạm vi ảnh hưởng lớn, có thể dùng quy trình:

1. Tác giả gửi nội dung qua editor.
2. Server xác thực quyền và kiểm tra schema.
3. Sanitizer tạo phiên bản HTML theo policy hiện hành.
4. Nội dung được lưu ở trạng thái draft hoặc pending review.
5. Người có quyền duyệt xem preview trong môi trường an toàn.
6. Sau khi duyệt, nội dung được publish.
7. Khi render cho người xem, ứng dụng vẫn dùng output path đã kiểm soát.

Review thủ công không thay thế sanitizer. Người duyệt có thể không nhận diện được mọi parser edge case hoặc nội dung nguy hiểm ẩn trong cấu trúc phức tạp.

### 3.3. Giới hạn theo tính năng, tenant và audience

Một policy HTML nên gắn với loại nội dung và phạm vi sử dụng. Ví dụ, bài viết kiến thức có thể cho phép danh sách và liên kết, trong khi bình luận chỉ cho phép đoạn văn và xuống dòng. Nội dung của tenant này không được dùng policy rộng hơn để tác động trang của tenant khác.

Không dùng một cấu hình sanitizer quá rộng cho toàn bộ ứng dụng chỉ vì một tính năng cần rich text. Tách cấu hình theo use case, nhưng giữ số lượng policy có thể quản lý được và có test cho từng policy.

## 4. Định nghĩa tập con HTML được phép

### 4.1. Allowlist thẻ theo chức năng

Một policy rich text cơ bản có thể chỉ cho phép các thẻ ngữ nghĩa và trình bày đơn giản, ví dụ:

- Đoạn và ngắt dòng: p, br.
- Tiêu đề trong phạm vi được chọn: h2, h3, h4.
- Nhấn mạnh: strong, em, b, i.
- Danh sách: ul, ol, li.
- Trích dẫn: blockquote.
- Mã văn bản: code, pre.
- Liên kết: a, nếu URL qua policy riêng.
- Hình ảnh: img, chỉ khi có nhu cầu và nguồn ảnh được kiểm soát.

Đây chỉ là tập minh họa. Ứng dụng nên chọn tối thiểu các thẻ thực sự cần. Nếu nội dung không cần ảnh, bỏ img. Nếu không cần tiêu đề, không cho phép h1 đến h6. Không mở rộng allowlist chỉ vì editor mặc định sinh ra nhiều thẻ.

### 4.2. Các nhóm thường nên loại bỏ

Trừ khi có thiết kế riêng được đánh giá, không cho nội dung người dùng tạo các nhóm sau:

| Nhóm | Ví dụ | Lý do |
|---|---|---|
| Script và nội dung thực thi | script, event handler | Có thể tạo hoặc kích hoạt JavaScript |
| Nhúng tài liệu và plugin | iframe, object, embed | Tạo context lồng, tải tài nguyên và quyền riêng |
| Form và điều khiển gửi dữ liệu | form, input, button, textarea | Có thể giả mạo giao diện hoặc gửi dữ liệu tới đích khác |
| Metadata và điều khiển tài liệu | base, meta, link | Có thể thay đổi URL cơ sở, điều hướng hoặc tài nguyên |
| Stylesheet | style, link rel=stylesheet | Có thể thay đổi giao diện, selector và tải tài nguyên |
| SVG và MathML | svg, math | Có parser và khả năng phức tạp; cần policy riêng |
| Template và custom element | template, tên thẻ tùy biến | Có thể tạo cấu trúc hoặc behavior không được dự kiến |
| Media và nguồn nhúng | video, audio, source, track | Có thể tải tài nguyên và có hành vi riêng |

Không coi một thẻ vô hại trong một trang là vô hại ở mọi nơi. Chính sách phải dựa trên nơi HTML được render, trình duyệt hỗ trợ và các parser có liên quan.

### 4.3. Allowlist thuộc tính theo từng thẻ

Không nên cho phép mọi thuộc tính trên mọi thẻ. Một policy có thể cho phép class hoặc title ở một số vị trí, alt và kích thước có giới hạn cho ảnh, href cho liên kết sau khi URL được kiểm tra.

Luôn loại bỏ:

- Thuộc tính sự kiện dạng on*, ví dụ onclick, onerror hoặc onload.
- Các thuộc tính chứa nội dung có thể thực thi hoặc HTML lồng nhau.
- style nếu không có CSS sanitizer và use case được đánh giá riêng.
- srcdoc, formaction và các thuộc tính có thể thay đổi đích hoặc hành vi gửi dữ liệu.
- Các thuộc tính không cần thiết chỉ vì chúng có trong HTML specification.

Với class, nên ánh xạ sang danh sách class hoặc design token do ứng dụng quản lý nếu class có thể tác động stylesheet của trang. Không cho phép class tùy ý làm thay đổi thành phần ngoài phạm vi nội dung.

### 4.4. URL là policy riêng

Nếu cho phép href hoặc src, cần parse URL bằng thư viện chuẩn và kiểm tra scheme. Thường chỉ cho phép HTTPS và các URL tương đối theo quy tắc được xác định. Nếu có nhu cầu mailto hoặc tel, xử lý theo policy riêng.

Không dùng blacklist vài scheme rồi chấp nhận mọi giá trị còn lại. Không kiểm tra hostname bằng cách tìm chuỗi con. Với ảnh, ưu tiên upload qua hệ thống của ứng dụng, lưu file ID và tạo URL do máy chủ quản lý. URL ngoài có thể tiết lộ thông tin người xem, theo dõi truy cập hoặc dẫn tới nội dung thay đổi sau khi được duyệt.

Với liên kết mở tab mới, ứng dụng có thể tự thêm rel phù hợp, chẳng hạn noopener và noreferrer theo chính sách. Không tin rel do người dùng cung cấp.

## 5. Sanitization phải dựa trên parser

### 5.1. Vì sao không dùng regex?

HTML có cấu trúc lồng nhau, thuộc tính có thể được quote theo nhiều cách, parser có quy tắc phục hồi markup sai định dạng và một số nội dung có parser lồng nhau. Regex đơn giản không thể mô phỏng đầy đủ hành vi của trình duyệt.

Không dùng các cách sau làm sanitizer:

- Xóa một số chuỗi như script hoặc onerror bằng replace.
- Chặn một danh sách ký tự hoặc từ khóa.
- Dùng regex để tìm tag rồi xóa tag không mong muốn.
- Tự parse attribute bằng split theo dấu cách hoặc dấu bằng.
- Giả định HTML hợp lệ do editor tạo ra nên không cần kiểm tra.

Kẻ gửi request có thể bỏ qua editor, thay đổi request, dùng client khác hoặc đưa dữ liệu qua import/API. Mọi dữ liệu HTML đều cần được xử lý ở phía server theo policy.

### 5.2. Dùng thư viện sanitizer được duy trì

Chọn thư viện HTML sanitizer có parser phù hợp, được cập nhật và có cấu hình allowlist rõ. Ví dụ, trong hệ sinh thái JavaScript có DOMPurify; các nền tảng khác cũng có thư viện chuyên dụng. Đánh giá cách thư viện hoạt động trong môi trường server, phiên bản parser DOM phụ thuộc, cấu hình mặc định và hướng dẫn bảo mật của dự án.

Cấu hình phải xác định:

- Thẻ được phép.
- Thuộc tính được phép theo từng thẻ.
- Scheme URL được phép.
- Cách xử lý target và rel của liên kết.
- Cách xử lý class, id và data-*.
- Có cho phép SVG, MathML, style hoặc custom element hay không.
- Cách xử lý comment, namespace, template và markup sai định dạng.
- Giới hạn kích thước và độ sâu đầu vào.

Không dựa vào default config mà không review. Policy mặc định của thư viện có thể rộng hoặc thay đổi theo phiên bản. Hãy khóa cấu hình theo nhu cầu ứng dụng và có test hồi quy.

### 5.3. Sanitizer không phải validator nghiệp vụ

Sanitizer quyết định markup nào được giữ lại. Nó không xác nhận người dùng có quyền tạo nội dung, nội dung có đúng đối tượng hay không, độ dài có phù hợp hay nội dung có vi phạm quy tắc nghiệp vụ không.

Ví dụ, sanitizer có thể giữ một liên kết hợp lệ về cú pháp, nhưng server vẫn cần kiểm tra quyền publish bài viết, giới hạn số liên kết hoặc policy miền được phép. Validation, authorization và sanitization phải được thực hiện như các kiểm soát riêng.

### 5.4. Không tự đánh dấu chuỗi là HTML an toàn

Sau khi sanitizer trả kết quả, một số framework yêu cầu đánh dấu chuỗi là trusted hoặc safe để render raw HTML. Chỉ làm việc đó ngay sau sanitizer với policy đã xác định và không để chuỗi đó đi qua bước biến đổi tùy ý.

Không đặt tên biến chung như safeHtml nếu không thể biết nó đã qua sanitizer nào, phiên bản nào và policy nào. Nếu hệ thống cần theo dõi trạng thái, dùng kiểu dữ liệu hoặc wrapper nội bộ thể hiện rõ đây là kết quả từ sanitizer có cấu hình cụ thể. Không coi dữ liệu từ database là trusted chỉ vì nó đã được lưu.

## 6. Quy trình tiếp nhận, lưu trữ và hiển thị

### 6.1. Luồng xử lý đề xuất

    Người dùng gửi nội dung
            |
            v
    Xác thực danh tính và quyền trên tài nguyên
            |
            v
    Kiểm tra kích thước, schema và loại nội dung
            |
            v
    Xác định policy theo tính năng và phạm vi
            |
            v
    Parse HTML và sanitize bằng allowlist
            |
            v
    Lưu nội dung cùng metadata policy/phiên bản
            |
            v
    Kiểm tra quyền khi đọc và xác định điểm render
            |
            v
    Render HTML trong HTML context đã kiểm soát
            |
            v
    Kiểm thử/giám sát và cập nhật policy khi cần

Không có bước nào ở đây cho phép dữ liệu tự quyết định policy hoặc quyền. Server chọn policy dựa trên endpoint, loại tài nguyên và quyền đã xác minh.

### 6.2. Nên sanitize ở đâu?

Sanitize ở server tại ranh giới tiếp nhận trước khi nội dung được lưu hoặc phát hành ra các hệ thống khác. Điều này bảo đảm mọi client và consumer dùng chung một policy. Client-side sanitization có thể giúp preview hoặc trải nghiệm editor, nhưng không phải ranh giới bảo mật vì request có thể bị gửi trực tiếp.

Với nội dung lưu trữ lâu dài, cần xác định chiến lược khi policy hoặc thư viện sanitizer thay đổi:

- Có thể lưu bản gốc ở vùng dữ liệu không được render trực tiếp, với quyền truy cập rất hạn chế, nếu cần khả năng chỉnh sửa lại hoặc audit.
- Lưu phiên bản sanitized hoặc tái tạo phiên bản sanitized từ nguồn gốc theo policy hiện hành.
- Ghi lại policy ID và phiên bản sanitizer đã áp dụng.
- Khi nâng cấp sanitizer hoặc thay allowlist, chạy quy trình re-sanitize và kiểm thử trước khi publish lại.
- Không phục vụ bản gốc như HTML trong bất kỳ trường hợp nào.

Nếu lưu cả bản gốc và bản sanitized, phải kiểm soát quyền đọc bản gốc, thời hạn lưu, backup, export và log. Bản gốc có thể chứa markup nguy hiểm và vẫn là dữ liệu không tin cậy.

### 6.3. Render theo từng điểm sử dụng

HTML đã sanitize cho một HTML fragment context vẫn không tự động an toàn trong JavaScript, CSS, URL, XML, SQL hoặc shell. Không đưa fragment đó vào script string, style, thuộc tính URL hoặc câu lệnh khác.

Các điểm render cần được lập danh sách:

- Trang bài viết và trang preview.
- Trang quản trị, dashboard và công cụ hỗ trợ.
- Email HTML và notification.
- Export, PDF, báo cáo và nội dung được chuyển tiếp.
- API trả lại HTML fragment.
- Ứng dụng di động, webview hoặc client bên thứ ba.

Nếu một consumer không cần HTML, hãy chuyển nội dung thành plain text hoặc cấu trúc dữ liệu phù hợp. Không tái sử dụng HTML đã sanitize chỉ vì nó có sẵn.

### 6.4. Chuyển đổi sau sanitization

Nếu ứng dụng sửa chuỗi sau khi sanitize, ví dụ nối thêm markup, thay URL, đổi attribute, chạy plugin hoặc chuyển đổi qua một parser khác, kết quả có thể không còn nằm trong policy ban đầu. Hãy sanitize sau bước biến đổi cuối cùng hoặc xây dựng lại qua API cấu trúc và kiểm tra lại.

Không HTML-decode kết quả sanitizer để sửa hiển thị. Không ghép raw HTML vào kết quả đã sanitize. Không coi output của sanitizer là trạng thái an toàn vĩnh viễn.

## 7. Editor, paste, import và nội dung từ bên ngoài

### 7.1. Editor chỉ là giao diện tạo nội dung

WYSIWYG editor có thể tạo markup đúng theo cấu hình giao diện, nhưng người dùng có thể sửa request hoặc gửi nội dung qua API khác. Không dựa vào editor để thực thi policy. Server phải sanitize mọi đường tiếp nhận.

Nếu editor hỗ trợ source mode hoặc paste HTML, hãy cấu hình để chỉ cung cấp các chức năng được phép. Tắt plugin, extension hoặc toolbar không cần thiết. Tuy vậy, cấu hình editor chỉ là kiểm soát trải nghiệm; sanitizer phía server vẫn bắt buộc.

### 7.2. Paste từ ứng dụng khác

Nội dung dán từ Word, trình duyệt, email hoặc công cụ thiết kế có thể chứa:

- Style inline và class riêng của ứng dụng nguồn.
- Namespace, metadata hoặc comment.
- Liên kết và hình ảnh bên ngoài.
- Markup lồng nhau hoặc lỗi định dạng.
- Thuộc tính không cần thiết cho sản phẩm.

Nên chuyển đổi nội dung dán sang mô hình rich text có giới hạn, loại bỏ metadata không cần và sanitize HTML. Nếu sản phẩm không cần giữ định dạng phức tạp, có thể chuyển sang plain text.

### 7.3. Import và tích hợp

Nội dung HTML từ RSS, CMS, đối tác, file export hoặc database cũ vẫn là dữ liệu không tin cậy. Gắn nhãn nguồn gốc và áp dụng cùng policy ở ranh giới import. Không bỏ qua sanitizer vì nguồn được coi là đối tác hoặc nội bộ.

Nếu cần giữ markup đặc thù của đối tác, xây dựng adapter chuyển đổi sang schema nội bộ và allowlist. Không để mỗi consumer tự xử lý raw HTML theo cách riêng.

## 8. Tách biệt nội dung và mã ứng dụng

### 8.1. Không cho phép script và event handler

Không cho phép script, event handler attributes, javascript URL hoặc các cấu trúc có thể chuyển dữ liệu thành mã thực thi. Không cho người dùng tạo callback, handler hoặc code block có thể được trang tự động thực thi.

Nếu sản phẩm cần widget tương tác, dùng component do ứng dụng phát triển và một schema cấu hình có giới hạn. Ví dụ, người dùng chọn loại biểu đồ và cung cấp dữ liệu; component tin cậy tạo DOM. Người dùng không gửi JavaScript để điều khiển component.

### 8.2. CSS và style là capability riêng

Không mặc định cho phép style attribute hoặc thẻ style trong rich HTML. CSS có thể thay đổi giao diện, che thông tin hoặc tải tài nguyên ngoài chính sách. Nếu cần tùy chỉnh trình bày, dùng class/design token do ứng dụng quản lý. Chỉ cho phép CSS qua một policy riêng có parser, allowlist property/value và kiểm thử, khi sản phẩm có nhu cầu rõ ràng.

### 8.3. SVG, MathML và custom element

SVG và MathML có cấu trúc, namespace và khả năng phức tạp. Không thêm chúng vào allowlist HTML thông thường chỉ vì editor có thể tạo ra. Nếu cần hiển thị biểu đồ hoặc công thức, ưu tiên renderer hoặc component chuyên dụng. Nếu bắt buộc nhận định dạng đó, dùng sanitizer được thiết kế cho đúng loại nội dung và đánh giá kỹ mọi attribute, URL, animation và parser behavior.

Custom element có thể kích hoạt behavior được đăng ký trong ứng dụng. Không cho phép tên custom element tùy ý từ nội dung người dùng nếu ứng dụng có component tự động nâng cấp hoặc gắn hành vi.

## 9. CSP, sandbox và phòng vệ bổ sung

Sanitization là kiểm soát chính đối với HTML fragment được phép. Các lớp khác có thể giảm tác động nếu một lỗi lọt qua:

- **Content Security Policy:** hạn chế nguồn script, style, image, font, frame và các tài nguyên khác; tránh cấu hình cho phép inline script không cần thiết.
- **Trusted Types:** trong ứng dụng hỗ trợ, hạn chế chuỗi tùy ý đi vào DOM sink nguy hiểm; chỉ cấp TrustedHTML qua sanitizer hoặc module tin cậy.
- **Iframe sandbox và tách origin:** cân nhắc khi cần hiển thị nội dung có độ tin cậy thấp với phạm vi quyền riêng.
- **Cookie HttpOnly, Secure và SameSite:** giảm một số rủi ro liên quan tới phiên, nhưng không ngăn nội dung giả mạo giao diện hoặc mọi tác động XSS.
- **Authorization và phân tách tenant:** giới hạn ai có thể tạo, đọc, duyệt và publish nội dung.
- **Giới hạn tài nguyên:** giới hạn kích thước HTML, độ sâu, số node và thời gian xử lý.

Không lớp nào thay thế sanitizer. CSP có thể bị cấu hình sai; Trusted Types không tự quyết định nội dung nào được phép; iframe sandbox có thể có ngoại lệ; cookie bảo vệ phiên không ngăn mọi hậu quả của nội dung độc hại.

## 10. Lưu trữ, audit và vận hành policy

### 10.1. Metadata cần lưu

Với rich content, cân nhắc lưu:

- Content ID và chủ sở hữu.
- Tenant hoặc phạm vi chia sẻ.
- Trạng thái draft, pending review, published hoặc rejected.
- Loại nội dung và policy sanitizer được áp dụng.
- Phiên bản thư viện sanitizer và thời điểm xử lý.
- Người tạo, người duyệt và thời điểm thay đổi.
- Phiên bản nguồn nếu cần audit hoặc re-sanitize.

Không lưu token, cookie hoặc bí mật trong metadata. Không log toàn bộ HTML nếu nội dung có thể chứa dữ liệu cá nhân hoặc thông tin nhạy cảm.

### 10.2. Thay đổi allowlist cần có quản trị

Allowlist là một phần của bề mặt tấn công. Mỗi thay đổi cần:

1. Nêu nhu cầu sản phẩm cụ thể.
2. Xác định thẻ, thuộc tính và scheme mới cần thiết.
3. Đánh giá các điểm render và audience.
4. Kiểm tra thư viện sanitizer hỗ trợ đúng policy.
5. Viết test cho nội dung hợp lệ và các trường hợp bị loại bỏ.
6. Review bảo mật và phê duyệt theo mức rủi ro.
7. Triển khai có version và khả năng rollback.
8. Xem xét re-sanitize nội dung đã lưu nếu policy thay đổi.

Không thêm thẻ hoặc thuộc tính để xử lý một báo cáo hiển thị đơn lẻ mà không hiểu ngữ nghĩa và tác động bảo mật.

### 10.3. Xử lý nội dung cũ

Khi phát hiện nội dung cũ được lưu dưới dạng raw HTML hoặc sanitizer trước đây có policy quá rộng:

- Ngừng render raw content ngay khi có thể.
- Xác định nguồn, người tạo, audience và các điểm render.
- Sanitize lại bằng policy hiện tại trong môi trường kiểm thử.
- So sánh nội dung trước/sau và xử lý các trường hợp cần biên tập lại.
- Publish phiên bản đã kiểm soát.
- Rà soát log, export, email và bản sao lưu theo chính sách dữ liệu.
- Thêm regression test cho lỗi đã phát hiện.

Không âm thầm xóa hoặc thay đổi nội dung nghiệp vụ nếu có yêu cầu bảo toàn; cần quy trình chuyển đổi và thông báo phù hợp.

## 11. Ví dụ thiết kế: bình luận và bài viết rich text

### 11.1. Bình luận ngắn

Một tính năng bình luận chỉ cần văn bản, xuống dòng và có thể một liên kết tự động được tạo bởi ứng dụng.

Thiết kế:

- Nhận trường comment là chuỗi plain text.
- Giới hạn kích thước và kiểm tra schema.
- Kiểm tra quyền tạo bình luận trên tài nguyên.
- Lưu văn bản ở dạng nghiệp vụ.
- Render qua textContent hoặc template auto-escaping.
- Nếu cần nhận diện URL, parse và tạo liên kết bằng component tin cậy sau khi kiểm tra URL.

Không cần cho phép HTML. Nếu người dùng gửi markup, nó được hiển thị như văn bản hoặc bị từ chối theo hợp đồng.

### 11.2. Bài viết kiến thức

Một hệ thống knowledge base cần tiêu đề, đoạn văn, tiêu đề phụ, danh sách, trích dẫn, liên kết và hình ảnh.

Thiết kế:

1. Chỉ vai trò tác giả được phép tạo bài viết; server kiểm tra quyền trên knowledge space.
2. Editor gửi rich-text schema hoặc HTML.
3. Server giới hạn kích thước, parse và sanitize theo policy riêng cho bài viết.
4. Policy cho phép các thẻ định dạng cần thiết; URL phải qua scheme policy; ảnh dùng asset ID của hệ thống.
5. Nội dung chuyển sang trạng thái pending review nếu audience rộng.
6. Reviewer xem preview trong trang có CSP và output path đã kiểm soát.
7. Khi publish, lưu phiên bản sanitized cùng policy ID và audit metadata.
8. Mọi điểm render khác như email, export hoặc trang quản trị dùng adapter riêng, không đưa raw source trực tiếp vào sink.
9. Khi sanitizer được nâng cấp, chạy test và quy trình re-sanitize theo phiên bản.

### 11.3. Nội dung của đối tác

Một đối tác gửi mô tả sản phẩm dưới dạng HTML qua API. Không coi partner là nguồn tin cậy tuyệt đối.

- Xác thực client và quyền ghi vào tenant.
- Validate schema, kích thước và loại nội dung.
- Sanitize theo policy dành cho mô tả sản phẩm.
- Kiểm tra URL và media reference.
- Lưu nguồn gốc và phiên bản policy.
- Chỉ render trong component sản phẩm đã kiểm soát.
- Theo dõi thay đổi nội dung và xử lý khi partner gửi markup ngoài policy.

## 12. Kiểm thử và tiêu chí chấp nhận

Kiểm thử cần xác nhận policy được áp dụng ở server và đầu ra sau sanitizer không tạo cấu trúc ngoài dự kiến. Không chỉ kiểm tra chuỗi trả về có chứa hoặc không chứa một từ khóa.

### 12.1. Nhóm kiểm thử cần có

| Nhóm | Trường hợp | Kết quả mong đợi |
|---|---|---|
| Thẻ được phép | Đoạn văn, danh sách, tiêu đề theo policy | Giữ lại đúng cấu trúc cần thiết |
| Thẻ bị cấm | Script, iframe, form, object, embed | Bị loại bỏ hoặc từ chối |
| Thuộc tính | Event handler, style, srcdoc | Không tồn tại trong đầu ra |
| URL | Scheme không được phép, URL sai định dạng, host ngoài policy | Bị loại bỏ hoặc chuyển thành text |
| Markup sai định dạng | Thẻ lồng, quote thiếu, entity lỗi | Parser/sanitizer xử lý an toàn và ổn định |
| Namespace | SVG, MathML hoặc namespace không được hỗ trợ | Bị loại bỏ theo policy |
| Độ lớn | Body lớn, nhiều node, độ sâu cao | Bị giới hạn trước hoặc trong xử lý |
| Quyền | Người dùng không có quyền rich content hoặc sai tenant | Request bị từ chối |
| Nhiều điểm render | Preview, admin, email, export, mobile | Mỗi sink dùng adapter/context phù hợp |
| Nâng cấp thư viện | Phiên bản sanitizer mới | Regression suite phát hiện thay đổi policy |

### 12.2. Kiểm thử parser và trình duyệt

- Parse đầu ra sanitizer bằng parser tương thích với môi trường thực tế.
- Kiểm tra DOM tree, tag, attribute và URL cuối cùng.
- Kiểm tra các dạng markup sai định dạng mà browser có thể tự sửa.
- Kiểm tra mXSS và mutation sau khi browser parse hoặc serialize lại.
- Kiểm tra nội dung dán từ editor và dữ liệu import.
- Kiểm tra các browser được hỗ trợ và webview nếu có.
- Kiểm tra không có request mạng ngoài policy do ảnh, font hoặc CSS tạo ra.
- Kiểm tra preview không render raw HTML trước khi server sanitize.

Dùng bộ test của thư viện sanitizer và bổ sung test theo policy ứng dụng. Dữ liệu thử nghiệm phải được chạy trong môi trường kiểm soát, không dùng nội dung độc hại trên người dùng thật.

### 12.3. Kiểm thử quyền và quy trình

- Người dùng không có capability HTML không thể bật chế độ source qua API.
- Người dùng chỉ sửa được nội dung thuộc phạm vi quyền.
- Reviewer không thể vô tình publish bản raw chưa sanitize.
- Thay đổi policy có audit trail và người phê duyệt.
- Tenant không thể dùng stylesheet, asset hoặc nội dung của tenant khác.
- Nội dung cũ được xử lý khi policy thay đổi.
- Log không lưu toàn bộ payload hoặc bí mật không cần thiết.

### 12.4. Tiêu chí chấp nhận

Có thể cho phép HTML giới hạn khi:

- Nhu cầu sản phẩm được mô tả cụ thể và không có phương án cấu trúc đơn giản hơn phù hợp.
- Quyền sử dụng được kiểm tra phía server theo user, tài nguyên và phạm vi.
- Policy allowlist tối thiểu cho tag, attribute và URL đã được định nghĩa.
- Sanitizer parser-based được duy trì, cấu hình và kiểm thử.
- Không có raw HTML path bỏ qua sanitizer.
- Mọi điểm render được lập danh sách và dùng đúng output context.
- Nội dung có giới hạn kích thước, độ sâu và số node.
- Có quy trình review, audit, cập nhật policy và re-sanitize.
- Có CSP hoặc lớp phòng vệ bổ sung phù hợp.
- Integration test chứng minh đầu ra và quyền hoạt động đúng.

## 13. Sai lầm thường gặp

- **Cho phép HTML vì editor hỗ trợ:** UI không phải ranh giới bảo mật; request có thể được tạo trực tiếp.
- **Cho mọi người dùng HTML tùy ý:** quyền tạo nội dung không đồng nghĩa quyền điều khiển DOM hoặc mã.
- **Dùng HTML khi chỉ cần văn bản:** làm tăng bề mặt tấn công không cần thiết.
- **Tin Markdown luôn an toàn:** parser có thể hỗ trợ raw HTML hoặc extension tạo markup rộng.
- **Chỉ sanitize ở client:** server phải áp dụng policy vì client có thể bị bỏ qua.
- **Dùng regex hoặc blacklist:** không mô phỏng được HTML parser và các trường hợp sai định dạng.
- **Chỉ loại bỏ script:** nhiều thẻ, thuộc tính và URL khác có thể tạo rủi ro.
- **Cho phép mọi attribute trên tag đã duyệt:** attribute có thể mang ngữ nghĩa riêng và parser lồng nhau.
- **Cho phép URL chỉ vì đã HTML-escape:** cần parse và kiểm tra scheme/host theo policy.
- **Dùng sanitizer mặc định không review:** cấu hình và phiên bản có thể thay đổi.
- **Tin nội dung trong database là an toàn:** dữ liệu lưu trữ vẫn có nguồn gốc không tin cậy.
- **Chỉ sanitize một lần rồi biến đổi tùy ý:** bước sau có thể tạo markup ngoài policy.
- **Render HTML đã sanitize vào JavaScript hoặc CSS:** trạng thái an toàn chỉ áp dụng cho HTML context.
- **Bỏ qua trang quản trị và email:** stored content có thể xuất hiện trong nhiều sink khác nhau.
- **Cho admin bỏ qua mọi kiểm soát:** tài khoản đặc quyền có thể bị chiếm quyền hoặc nhập nhầm nội dung.
- **Không quản lý policy version:** nội dung cũ có thể không còn an toàn sau khi thư viện hoặc browser thay đổi.

## 14. Checklist quyết định và review

Trước khi bật tính năng nhận HTML, hãy xác nhận:

- [ ] Có nhu cầu sản phẩm cụ thể cần markup; plain text hoặc schema không đáp ứng phù hợp.
- [ ] Phạm vi người dùng, tài nguyên, tenant và audience đã được xác định.
- [ ] Quyền tạo, sửa, duyệt và publish được kiểm tra phía server.
- [ ] Editor không được coi là ranh giới bảo mật.
- [ ] Allowlist tag được chọn tối thiểu theo use case.
- [ ] Allowlist attribute được định nghĩa theo từng tag.
- [ ] Event handler, script, form, iframe, object, embed, style, srcdoc và namespace không cần thiết bị loại bỏ.
- [ ] URL được parse và kiểm tra scheme/host; media dùng asset ID hoặc nguồn được quản lý.
- [ ] Sanitizer parser-based được duy trì và cấu hình rõ.
- [ ] Không có regex hoặc raw HTML path bỏ qua sanitizer.
- [ ] Kích thước, độ sâu và số node có giới hạn.
- [ ] Nội dung được sanitize ở server trước khi lưu hoặc publish.
- [ ] Bản gốc nếu được lưu có quyền và thời hạn riêng, không bao giờ render trực tiếp.
- [ ] Policy ID và phiên bản sanitizer được theo dõi.
- [ ] Mọi điểm render gồm preview, admin, email, export và mobile đã được rà soát.
- [ ] HTML fragment không được tái sử dụng trong JavaScript, CSS, URL, XML hoặc shell.
- [ ] Có CSP/Trusted Types hoặc biện pháp bổ sung phù hợp.
- [ ] Có test parser, DOM, URL, quyền, tenant isolation và regression.
- [ ] Có quy trình thay đổi allowlist, cập nhật thư viện và re-sanitize nội dung cũ.

Người dùng chỉ nên được phép gửi HTML khi tính năng thực sự cần nội dung có cấu trúc, phạm vi người dùng và nơi hiển thị đã được xác định, và ứng dụng có thể giới hạn markup bằng một policy tối thiểu được thực thi ở server. Quyền đó luôn là quyền dùng một tập con HTML đã định nghĩa, không phải quyền đưa bất kỳ markup nào vào trang. Nếu nhu cầu chỉ là văn bản hoặc định dạng cơ bản, hãy chọn plain text, Markdown giới hạn hoặc schema rich-text; khi cho phép HTML, dùng sanitizer parser-based, kiểm tra quyền và bảo vệ mọi điểm render theo đúng context.
