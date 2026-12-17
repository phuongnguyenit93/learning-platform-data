# Xác định phần nội dung công khai và phần phụ thuộc cookie hoặc phiên đăng nhập

Một website có thể hiển thị nhiều nội dung cho người đang sử dụng, nhưng công cụ tìm kiếm chỉ có thể thu thập và lập chỉ mục những nội dung mà crawler thực sự truy cập được. Vì vậy, khi xây dựng SEO, cần xác định rõ phần nào của trang có thể đọc công khai, phần nào chỉ xuất hiện sau khi có cookie, và phần nào yêu cầu một phiên đăng nhập hợp lệ.

Sự khác biệt này ảnh hưởng trực tiếp đến khả năng khám phá, thu thập dữ liệu và lập chỉ mục. Một bài viết có thể trông đầy đủ trong trình duyệt của nhân viên đã đăng nhập nhưng lại chỉ trả về trang đăng nhập cho khách truy cập mới. Nếu nội dung quan trọng nằm sau bước xác thực đó, crawler thông thường sẽ không đọc được nội dung để đưa vào chỉ mục.

Bài học này tập trung vào cách nhận diện các lớp nội dung, kiểm tra phản hồi của website trong trạng thái chưa đăng nhập, hiểu vai trò của cookie và lựa chọn cách triển khai phù hợp với mục tiêu SEO lẫn yêu cầu bảo vệ dữ liệu.

## 1. Phân biệt nội dung công khai, nội dung phụ thuộc cookie và nội dung yêu cầu đăng nhập

Không phải mọi cookie đều giới hạn quyền truy cập. Cookie có thể chỉ dùng để đo lường, lưu lựa chọn giao diện hoặc ghi nhận sự đồng ý về quyền riêng tư. Cần xác định cookie có thực sự quyết định việc máy chủ trả về nội dung hay không.

### Nội dung công khai

Nội dung công khai là nội dung mà người truy cập có thể xem mà không cần tài khoản, mật khẩu hoặc phiên xác thực. Một crawler chưa đăng nhập cũng có thể yêu cầu URL và nhận được nội dung chính.

Ví dụ:

- Bài hướng dẫn sử dụng sản phẩm.
- Trang danh mục và trang chi tiết sản phẩm.
- Thông tin doanh nghiệp, chính sách vận chuyển và đổi trả.
- Bài viết kiến thức, tài liệu giới thiệu và trang hỗ trợ công khai.

Một trang công khai vẫn có thể dùng cookie để ghi nhận ngôn ngữ, lựa chọn hiển thị hoặc đo lường. Điều quan trọng là nội dung chính vẫn được cung cấp khi cookie đó không tồn tại, miễn cookie không phải điều kiện xác thực.

### Nội dung phụ thuộc cookie

Đây là nội dung hoặc cách trình bày thay đổi dựa trên cookie mà trình duyệt gửi trong yêu cầu. Cookie có thể chứa mã định danh phiên, trạng thái giỏ hàng, lựa chọn thị trường, tùy chọn cá nhân hóa hoặc thông tin cần thiết để máy chủ xác định người dùng.

Có hai trường hợp cần phân biệt:

- **Cookie không kiểm soát quyền truy cập:** trang vẫn công khai, nhưng cookie thay đổi ngôn ngữ, bộ lọc, cách sắp xếp hoặc nội dung gợi ý. Nếu nội dung SEO quan trọng vẫn có sẵn khi không có cookie, crawler có thể đọc được phiên bản công khai đó.
- **Cookie là điều kiện để lấy nội dung:** máy chủ chỉ trả về nội dung đầy đủ khi nhận được cookie hợp lệ. Khi không có cookie, máy chủ trả về trang trống, yêu cầu bật cookie, thông báo lỗi hoặc chuyển hướng. Trường hợp này có thể khiến crawler không truy cập được nội dung chính.

Ví dụ, một trang danh mục vẫn hiển thị toàn bộ sản phẩm khi không có cookie cá nhân hóa, nhưng sắp xếp sản phẩm theo sở thích khi có cookie. Đây vẫn có thể là trang công khai. Ngược lại, nếu nội dung bài viết chỉ được tải từ API sau khi trình duyệt có cookie phiên hợp lệ, crawler chưa xác thực có thể chỉ nhận được khung trang rỗng.

### Nội dung yêu cầu phiên đăng nhập

Nội dung yêu cầu đăng nhập chỉ được cung cấp sau khi người dùng xác thực. Website thường kiểm tra cookie phiên hoặc token xác thực để biết người truy cập đã đăng nhập và có quyền xem tài nguyên hay chưa.

Ví dụ:

- Trang quản trị và bảng điều khiển tài khoản.
- Lịch sử đơn hàng, hóa đơn và thông tin thanh toán.
- Tài liệu nội bộ dành cho nhân viên.
- Khóa học, báo cáo hoặc nội dung thành viên chỉ dành cho tài khoản có quyền.
- Trang theo dõi đơn hàng chứa dữ liệu riêng của từng khách hàng.

Những nội dung này thường không nên được lập chỉ mục công khai. Nếu nội dung cần bảo vệ, phải thực thi xác thực và phân quyền ở máy chủ. Chỉ ẩn nội dung bằng CSS, JavaScript hoặc khai báo noindex không phải là biện pháp bảo mật.

### Bảng so sánh ba loại nội dung

| Loại nội dung | Có thể truy cập khi chưa đăng nhập? | Vai trò của cookie | Khả năng SEO thường gặp |
|---|---|---|---|
| Công khai | Có | Có thể chỉ lưu tùy chọn hoặc đo lường | Có thể được crawl và lập chỉ mục nếu đáp ứng các điều kiện SEO khác |
| Phụ thuộc cookie | Tùy cách triển khai | Có thể thay đổi nội dung hoặc quyết định việc tải nội dung | Phụ thuộc vào việc nội dung chính có truy cập được khi không có cookie hay không |
| Yêu cầu đăng nhập | Không | Cookie phiên xác định trạng thái xác thực và quyền truy cập | Nội dung riêng tư thường không phải mục tiêu lập chỉ mục công khai |

## 2. Cookie và phiên đăng nhập hoạt động như thế nào?

Cookie là dữ liệu nhỏ mà website yêu cầu trình duyệt lưu và gửi lại trong những yêu cầu phù hợp. Máy chủ có thể dùng cookie để duy trì trạng thái giữa nhiều lần tải trang.

Một luồng xác thực đơn giản diễn ra như sau:

~~~mermaid
sequenceDiagram
    participant U as Trình duyệt
    participant S as Máy chủ website
    U->>S: Yêu cầu trang đăng nhập
    S-->>U: Trả về biểu mẫu đăng nhập
    U->>S: Gửi thông tin xác thực
    S-->>U: Tạo phiên và gửi cookie phiên
    U->>S: Yêu cầu trang riêng kèm cookie phiên
    S->>S: Kiểm tra phiên và quyền truy cập
    S-->>U: Trả về nội dung nếu được phép
~~~

Ở lần truy cập sau, trình duyệt gửi cookie phù hợp theo phạm vi tên miền, đường dẫn, thời hạn và thuộc tính bảo mật đã cấu hình. Máy chủ kiểm tra giá trị đó để quyết định phản hồi.

Một số khái niệm cần hiểu:

- **Session cookie:** cookie thường dùng để duy trì trạng thái phiên. Thời gian tồn tại và cách kết thúc phiên phụ thuộc cấu hình website.
- **Persistent cookie:** cookie có thời hạn lưu cụ thể và có thể tồn tại qua nhiều lần đóng, mở trình duyệt.
- **Authentication cookie:** cookie gắn với trạng thái đăng nhập hoặc thông tin tham chiếu đến phiên đã xác thực.
- **Preference cookie:** cookie lưu lựa chọn như ngôn ngữ, giao diện hoặc tùy chọn hiển thị.
- **Consent cookie:** cookie ghi nhận trạng thái đồng ý hoặc từ chối các nhóm cookie theo cơ chế quản lý quyền riêng tư.

Tên cookie không cho biết chắc chức năng của nó. Cần kiểm tra luồng yêu cầu và phản hồi để biết cookie nào đang quyết định quyền truy cập.

### Crawler có phiên đăng nhập của người dùng không?

Khi thu thập một URL công khai, crawler thường gửi yêu cầu trong trạng thái không có phiên đăng nhập của khách hàng. Không nên giả định Googlebot hoặc crawler khác có tài khoản, mật khẩu, cookie cá nhân hay quyền truy cập giống người đang sử dụng website.

Do đó, nếu trang chỉ trả về nội dung khi có cookie xác thực, crawler không thể dựa vào phiên của một khách hàng đã đăng nhập để đọc nội dung đó. Cũng không nên yêu cầu crawler đăng nhập bằng cách tạo tài khoản giả hoặc tìm cách chuyển thông tin xác thực vào URL.

Với nội dung cần SEO, hãy thiết kế một phiên bản công khai có thể truy cập độc lập. Với nội dung riêng tư, hãy giữ cơ chế xác thực ở máy chủ và chấp nhận rằng nội dung đó không được lập chỉ mục như trang công khai.

## 3. Những tình huống dễ làm nội dung công khai bị phụ thuộc cookie ngoài ý muốn

Một website có thể có chủ đích công khai nội dung nhưng vô tình tạo ra rào cản cho crawler. Những lỗi sau thường xuất hiện khi triển khai giao diện, cá nhân hóa hoặc hệ thống quản lý phiên.

### Nội dung chỉ tải sau khi có cookie

Trang ban đầu trả về một khung HTML gần như trống. JavaScript đọc cookie rồi mới gọi API để lấy tiêu đề, nội dung và danh sách sản phẩm. Nếu cookie chưa có, API không trả dữ liệu hoặc mã JavaScript không xử lý được trạng thái chưa có cookie, phần nội dung chính sẽ không xuất hiện.

Cách xử lý:

- Đưa nội dung công khai quan trọng vào phản hồi HTML ban đầu hoặc bảo đảm nó có thể được kết xuất mà không cần phiên cá nhân.
- Chỉ dùng cookie để bổ sung trạng thái cá nhân hóa sau khi nội dung công khai đã tải.
- Kiểm tra cả HTML phản hồi ban đầu và DOM sau khi trình duyệt kết xuất.
- Bảo đảm API công khai không yêu cầu cookie xác thực nếu dữ liệu đó thực sự được phép xem công khai.

### Chuyển hướng khách chưa đăng nhập sang trang đăng nhập

Một middleware xác thực có thể áp dụng nhầm cho cả khu vực công khai. Khi đó, yêu cầu tới bài viết hoặc trang sản phẩm bị chuyển hướng đến trang đăng nhập.

Ví dụ về phản hồi có thể gặp:

~~~http
HTTP/1.1 302 Found
Location: /dang-nhap
~~~

Crawler sẽ đi theo chuyển hướng và có thể chỉ nhận được trang đăng nhập. Cần kiểm tra quy tắc phân quyền ở router, middleware và máy chủ để bảo đảm chỉ những đường dẫn riêng tư mới yêu cầu đăng nhập.

### Trả về mã 200 nhưng nội dung là trang đăng nhập

Một số website trả về mã HTTP 200 cho mọi URL, kể cả khi khách chưa đăng nhập và chỉ nhìn thấy biểu mẫu đăng nhập. Đây là phản hồi thành công ở tầng HTTP nhưng không chứa nội dung mà URL được kỳ vọng cung cấp.

Tình trạng này có thể khiến công cụ tìm kiếm hiểu sai nội dung URL, hoặc nhận diện trang như nội dung trùng lặp, trang lỗi mềm (soft 404) hay một trang đăng nhập có thể lập chỉ mục.

Hãy trả mã phản hồi phù hợp với trạng thái tài nguyên. Trang đăng nhập thực sự có thể trả về 200 nếu đó là nội dung của URL đăng nhập. Một tài nguyên yêu cầu xác thực nên dùng cơ chế xác thực và phản hồi phù hợp, chẳng hạn 401 hoặc 403 tùy trường hợp, thay vì giả làm trang nội dung công khai.

### Cookie đồng ý làm ẩn nội dung chính

Biểu ngữ xin chấp thuận cookie thường xuất hiện khi người dùng mở website lần đầu. Cần phân biệt:

- Biểu ngữ chỉ phủ lên giao diện, trong khi nội dung công khai vẫn có trong HTML hoặc DOM.
- Hệ thống không tải nội dung cho đến khi người dùng nhấn nút đồng ý.
- Một lớp chặn toàn màn hình ngăn truy cập nội dung cho đến khi có tương tác.

Nếu việc đồng ý cookie không liên quan đến quyền truy cập nội dung, không nên biến thao tác này thành điều kiện để tải nội dung công khai. Có thể tải nội dung cần thiết trước, đồng thời chỉ bật những công cụ đo lường hoặc quảng cáo theo trạng thái đồng ý phù hợp với yêu cầu quyền riêng tư.

### Nội dung thay đổi quá nhiều theo cookie cá nhân hóa

Cookie có thể khiến cùng một URL trả về nội dung khác nhau theo lịch sử xem, vị trí, giỏ hàng hoặc sở thích. Cá nhân hóa hữu ích cho trải nghiệm người dùng nhưng cần giữ một nội dung nền ổn định để công cụ tìm kiếm hiểu chủ đề chính của trang.

Ví dụ, trang danh mục giày có thể gợi ý sản phẩm khác cho từng người dùng, nhưng tiêu đề danh mục, mô tả danh mục và danh sách sản phẩm công khai vẫn cần nhất quán và có thể truy cập. Tránh để một cookie tùy chọn làm thay đổi tiêu đề, nội dung chính hoặc canonical theo cách khiến crawler và người dùng nhận được những phiên bản không thể đối chiếu.

## 4. Cách xác định một URL đang công khai hay bị khóa bởi cookie hoặc phiên đăng nhập

Không thể kết luận chỉ từ giao diện khi đã đăng nhập. Cần kiểm tra URL trong một môi trường không có cookie và không có phiên xác thực, sau đó so sánh với phiên đã đăng nhập.

### Kiểm tra bằng trình duyệt

**Bước 1: Mở cửa sổ riêng tư hoặc phiên mới**

Mở URL trực tiếp trong cửa sổ ẩn danh, chưa đăng nhập vào website. Nếu website tự khôi phục trạng thái qua một tiện ích mở rộng, tài khoản trình duyệt hoặc cơ chế đăng nhập một lần, hãy dùng một hồ sơ trình duyệt sạch để kiểm tra.

**Bước 2: Quan sát nội dung hiển thị**

Ghi nhận:

- Tiêu đề và nội dung chính có xuất hiện không.
- Trang có yêu cầu đăng nhập, bật cookie hoặc đồng ý một thao tác nào đó không.
- Danh sách sản phẩm, hình ảnh, giá và liên kết có tải được không.
- Nội dung có bị thay thế bằng thông báo lỗi hoặc trang trống không.
- URL có bị chuyển hướng sang trang đăng nhập hoặc URL khác không.

**Bước 3: Kiểm tra yêu cầu mạng**

Mở Developer Tools của trình duyệt, chọn thẻ Network rồi tải lại trang. Kiểm tra yêu cầu tài liệu HTML và những API tải nội dung chính:

- Mã trạng thái HTTP.
- URL đích sau chuyển hướng.
- Header Request và Response.
- Cookie được gửi trong yêu cầu.
- API có trả nội dung khi xóa cookie hoặc mở phiên mới không.
- Nội dung quan trọng nằm trong HTML ban đầu hay chỉ được tải sau một yêu cầu phụ thuộc phiên.

Không chia sẻ công khai giá trị cookie, token hoặc header xác thực khi chụp ảnh màn hình hay gửi log hỗ trợ. Những giá trị này có thể cho phép người khác sử dụng phiên của tài khoản.

### Kiểm tra phản hồi HTTP

Có thể dùng lệnh curl để xem phản hồi mà một yêu cầu chưa có cookie nhận được:

~~~bash
curl -sS -D headers.txt -o page.html https://example.com/bai-viet
~~~

Lệnh trên lưu header phản hồi vào headers.txt và nội dung trả về vào page.html. Không thêm tùy chọn gửi cookie hoặc thông tin xác thực khi đang mô phỏng một khách truy cập công khai.

Nếu muốn theo dõi chuyển hướng, có thể dùng:

~~~bash
curl -sS -L -D headers.txt -o page.html https://example.com/bai-viet
~~~

Sau đó kiểm tra:

- Header trạng thái ở từng phản hồi.
- Header Location nếu có chuyển hướng.
- Nội dung cuối cùng có phải bài viết hoặc trang sản phẩm mong muốn không.
- HTML có chứa tiêu đề, nội dung chính và liên kết quan trọng không.
- Trang có trả về biểu mẫu đăng nhập hoặc thông báo yêu cầu cookie không.

Một lệnh curl đơn giản không mô phỏng đầy đủ trình duyệt có JavaScript. Nếu nội dung được kết xuất phía máy khách, cần kết hợp kiểm tra HTML ban đầu với DOM sau khi chạy JavaScript và kiểm tra các yêu cầu API.

### So sánh hai trạng thái truy cập

| Hạng mục | Chưa đăng nhập, không có cookie phiên | Đã đăng nhập |
|---|---|---|
| URL cuối cùng | Ghi nhận URL sau chuyển hướng | Ghi nhận URL sau chuyển hướng |
| Mã phản hồi | Kiểm tra 200, 3xx, 401, 403 hoặc lỗi khác | So sánh với trạng thái chưa đăng nhập |
| Nội dung chính | Có đọc được phần công khai không? | Có thêm nội dung riêng nào? |
| API | API công khai có trả dữ liệu không? | API nào yêu cầu xác thực? |
| Cookie | Cookie nào cần thiết để tải trang? | Cookie phiên nào quyết định quyền truy cập? |
| Quyền truy cập | Có vô tình lộ dữ liệu cá nhân không? | Có chỉ hiển thị đúng dữ liệu thuộc tài khoản không? |

Mục tiêu của phép so sánh là phân loại nội dung và tìm điều kiện truy cập. Không được dùng dữ liệu tài khoản thật để kiểm tra rồi vô tình đưa thông tin riêng tư vào một trang công khai.

## 5. Cách thiết kế nội dung để vừa hỗ trợ SEO vừa giữ phần riêng tư an toàn

Cách triển khai phụ thuộc vào bản chất nội dung. Không nên công khai dữ liệu chỉ vì muốn có thêm trang được lập chỉ mục. Hãy phân chia rõ nội dung có thể truy cập công khai và nội dung cần bảo vệ.

### Với nội dung cần được tìm kiếm khám phá

- Cung cấp URL công khai có thể truy cập mà không cần tài khoản.
- Trả nội dung chính trong HTML ban đầu hoặc kết xuất được mà không phụ thuộc cookie xác thực.
- Dùng liên kết nội bộ có thể thu thập dữ liệu để dẫn tới trang.
- Đưa URL chuẩn vào sitemap nếu trang đáp ứng điều kiện.
- Bảo đảm trang có tiêu đề, nội dung, liên kết và canonical nhất quán.
- Không yêu cầu người dùng chấp thuận cookie đo lường hoặc quảng cáo chỉ để xem nội dung công khai thiết yếu.
- Dùng cookie cho tùy chọn cá nhân hóa, nhưng giữ phiên bản nội dung nền ổn định.

### Với nội dung chỉ dành cho thành viên

- Yêu cầu xác thực ở máy chủ cho mọi yêu cầu lấy dữ liệu riêng tư, kể cả yêu cầu API.
- Kiểm tra quyền của tài khoản đối với từng tài nguyên; không chỉ kiểm tra rằng người dùng đã đăng nhập.
- Không đưa nội dung riêng tư vào HTML ban đầu, dữ liệu JavaScript, API công khai hoặc bộ nhớ đệm có thể truy cập bởi khách khác.
- Không dùng URL chứa session ID, token hoặc bí mật xác thực.
- Không dựa vào robots.txt hoặc noindex để bảo vệ dữ liệu.
- Có thể dùng noindex cho các trang tài khoản hoặc trang đăng nhập nếu không muốn chúng xuất hiện trong kết quả tìm kiếm, nhưng vẫn phải giữ kiểm soát truy cập thực sự.

Một trang đăng nhập có thể được truy cập công khai mà không đồng nghĩa nội dung sau đăng nhập cũng công khai. Hãy kiểm tra từng URL và từng API riêng biệt.

### Với mô hình nội dung xem trước và nội dung đầy đủ

Một số website có nội dung miễn phí và phần chuyên sâu dành cho thành viên. Có thể xây dựng:

- Phần giới thiệu, tóm tắt hoặc nội dung mẫu công khai có giá trị thực.
- Phần đầy đủ chỉ được trả về sau khi xác thực và kiểm tra quyền.
- Liên kết rõ ràng từ phần công khai đến trang đăng ký hoặc đăng nhập.
- Metadata và dữ liệu có cấu trúc phản ánh đúng nội dung người dùng có thể xem, tuân theo hướng dẫn của loại kết quả tương ứng.

Không nên chỉ hiển thị toàn bộ nội dung cho crawler nhưng khóa người dùng thông thường bằng cách nhận diện user-agent. Cách làm này tạo ra khác biệt nội dung thiếu minh bạch và có thể vi phạm chính sách chống cloaking. Nếu có cơ chế nội dung trả phí hoặc đăng ký, hãy dùng cách triển khai công khai và có cấu trúc đúng với chính sách của công cụ tìm kiếm áp dụng cho mô hình đó.

## 6. Những cấu hình kỹ thuật cần kiểm tra

### HTTP status và chuyển hướng

| Phản hồi | Cách hiểu trong kiểm tra truy cập |
|---|---|
| 200 OK | Máy chủ trả về nội dung; cần kiểm tra nội dung đó có đúng trang công khai mong muốn không |
| 301 hoặc 308 | Chuyển hướng lâu dài; kiểm tra URL đích và tính nhất quán của canonical |
| 302 hoặc 307 | Chuyển hướng tạm thời; xác định lý do và xem khách chưa đăng nhập có bị chuyển đến trang đăng nhập không |
| 401 Unauthorized | Yêu cầu xác thực; thường cho biết tài nguyên cần thông tin đăng nhập |
| 403 Forbidden | Máy chủ từ chối truy cập; có thể do quyền, chính sách bảo mật hoặc quy tắc chặn |
| 404 Not Found | Không tìm thấy tài nguyên tại URL được yêu cầu |
| 5xx | Lỗi phía máy chủ; cần kiểm tra hệ thống ứng dụng và hạ tầng |

Mã 200 không chứng minh nội dung có thể lập chỉ mục. Luôn đọc phần thân phản hồi và xác minh nó là nội dung đúng của URL.

### Meta robots và HTTP header

Với trang công khai muốn được lập chỉ mục, kiểm tra để bảo đảm không có chỉ thị noindex ngoài ý muốn trong HTML hoặc HTTP header X-Robots-Tag.

Ví dụ về một trang được phép lập chỉ mục:

~~~html
<meta name="robots" content="index, follow">
~~~

Đây là chỉ thị cho phép lập chỉ mục và theo liên kết, nhưng không bảo đảm công cụ tìm kiếm sẽ chọn trang vào chỉ mục.

Với trang tài khoản không cần xuất hiện trong tìm kiếm, có thể dùng noindex. Tuy nhiên, nếu URL bị chặn crawl trong robots.txt, crawler có thể không đọc được chỉ thị noindex. Quy tắc robots.txt cũng không phải cơ chế bảo vệ thông tin riêng tư.

### Cache và nội dung thay đổi theo cookie

Nếu máy chủ trả về HTML khác nhau tùy cookie, cần kiểm tra cấu hình cache. Một bộ nhớ đệm không phân biệt đúng phiên hoặc biến thể có thể:

- Trả nội dung cá nhân hóa của người này cho người khác.
- Trả trang đăng nhập cho một URL vốn phải công khai.
- Lưu phiên bản HTML cũ sau khi người dùng thay đổi trạng thái.
- Tạo ra nhiều biến thể không cần thiết của cùng một URL.

Đối với nội dung cá nhân, cần thiết lập chính sách cache phù hợp, thường là không lưu trong cache công khai dùng chung. Với trang công khai, hãy tránh phụ thuộc vào cookie không cần thiết để tạo nội dung nền. Header như Cache-Control và Vary phải phản ánh đúng cách máy chủ tạo phản hồi; không thêm Vary: Cookie một cách máy móc vì có thể làm giảm hiệu quả cache và tạo nhiều biến thể.

### Cookie và bảo mật phiên

Cookie xác thực cần được cấu hình bảo mật phù hợp, chẳng hạn thuộc tính Secure, HttpOnly và SameSite theo mô hình ứng dụng. Các thuộc tính này hỗ trợ bảo vệ phiên, nhưng không thay thế việc kiểm tra quyền truy cập ở máy chủ.

Không ghi giá trị cookie phiên vào log công khai, không nhúng token xác thực vào mã HTML dành cho khách và không gửi cookie của một người dùng trong phản hồi dành cho người khác.

## 7. Quy trình kiểm tra một nhóm URL trước khi triển khai SEO

Với website thương mại điện tử, nền tảng học tập hoặc cổng thông tin, có thể kiểm tra theo quy trình sau:

**Bước 1: Phân loại URL**

Lập danh sách các nhóm URL: trang chủ, danh mục, sản phẩm, bài viết, trang tìm kiếm nội bộ, trang tài khoản, giỏ hàng, đơn hàng và nội dung thành viên. Ghi rõ nhóm nào cần công khai và nhóm nào phải xác thực.

**Bước 2: Kiểm tra trạng thái chưa đăng nhập**

Mở mỗi nhóm URL bằng phiên trình duyệt sạch. Ghi lại mã phản hồi, URL cuối cùng, nội dung chính và những yêu cầu API cần thiết. Xác nhận các trang công khai vẫn hoạt động khi không có cookie phiên.

**Bước 3: Kiểm tra phụ thuộc cookie**

Xóa cookie hoặc mở phiên mới rồi tải lại trang. So sánh nội dung HTML, DOM và yêu cầu mạng. Xác định cookie nào chỉ phục vụ tùy chọn, cookie nào ảnh hưởng đến nội dung và cookie nào dùng để xác thực.

**Bước 4: Kiểm tra quyền riêng tư**

Thử truy cập URL riêng tư khi chưa đăng nhập và khi đăng nhập bằng tài khoản không có quyền. Xác nhận máy chủ không trả dữ liệu cá nhân, không để lộ nội dung qua API và không dùng cache công khai cho dữ liệu riêng.

**Bước 5: Kiểm tra tín hiệu SEO**

Với nhóm URL công khai, kiểm tra robots.txt, meta robots, X-Robots-Tag, canonical, liên kết nội bộ, sitemap và khả năng kết xuất. Dùng công cụ Kiểm tra URL trong Google Search Console để xem cách Google nhận và xử lý URL.

**Bước 6: Kiểm tra sau triển khai**

Sau khi thay đổi middleware, cookie banner, hệ thống đăng nhập hoặc cách tải nội dung, chạy lại phép kiểm tra ở trạng thái chưa đăng nhập. Theo dõi báo cáo lập chỉ mục và hiệu suất tìm kiếm để phát hiện thay đổi bất thường.

### Bảng checklist kiểm tra

| Hạng mục | Câu hỏi cần trả lời | Kết quả mong muốn cho URL công khai |
|---|---|---|
| Truy cập | Có mở được khi chưa đăng nhập không? | Có |
| HTTP | Máy chủ trả mã nào và nội dung gì? | Phản hồi hợp lệ với nội dung đúng |
| Cookie | Có cần cookie phiên để đọc nội dung chính không? | Không |
| JavaScript | Nội dung chính có xuất hiện sau kết xuất không? | Có, không cần phiên cá nhân |
| Robots | Crawler có được phép truy cập không? | Có |
| Indexing | Có noindex ngoài ý muốn không? | Không |
| Canonical | URL chuẩn có nhất quán không? | Có |
| Sitemap | URL có được khai báo đúng nếu thuộc phạm vi sitemap không? | Có |
| Bảo mật | Dữ liệu cá nhân có bị trả về cho khách chưa xác thực không? | Không |

## 8. Ví dụ thực tế: website bán hàng có trang sản phẩm và trang đơn hàng

Giả sử một cửa hàng trực tuyến có hai URL:

- Trang sản phẩm: /san-pham/giay-chay-trail
- Trang đơn hàng: /tai-khoan/don-hang/12345

Trang sản phẩm cần thu hút người tìm kiếm. Khách chưa đăng nhập phải xem được tên sản phẩm, mô tả, hình ảnh, thông số, giá công khai và liên kết mua hàng. Website có thể dùng cookie để lưu lựa chọn ngôn ngữ hoặc sản phẩm yêu thích, nhưng nội dung chính vẫn cần tải được khi không có cookie xác thực.

Trang đơn hàng chứa thông tin cá nhân, địa chỉ giao hàng và trạng thái thanh toán. Trang này chỉ được trả về sau khi máy chủ xác minh người dùng đã đăng nhập và có quyền xem đơn hàng đó. Nếu khách chưa đăng nhập, hệ thống phải yêu cầu xác thực; nếu đăng nhập bằng tài khoản khác, hệ thống vẫn phải từ chối truy cập đơn hàng không thuộc quyền của tài khoản đó.

| Kiểm tra | Trang sản phẩm | Trang đơn hàng |
|---|---|---|
| Mục tiêu | Tiếp cận khách hàng từ tìm kiếm | Cho khách theo dõi giao dịch riêng |
| Truy cập chưa đăng nhập | Cho phép | Yêu cầu đăng nhập |
| Nội dung chính | Công khai | Riêng tư |
| Cookie phiên | Không phải điều kiện để đọc nội dung sản phẩm | Dùng để xác định phiên và quyền |
| SEO | Có thể lập chỉ mục nếu đáp ứng điều kiện | Không phải mục tiêu lập chỉ mục công khai |
| Bảo vệ dữ liệu | Không trả thông tin cá nhân của khách khác | Kiểm tra quyền sở hữu đơn hàng ở máy chủ |

Nếu hệ thống dùng chung một middleware xác thực cho cả hai URL, trang sản phẩm có thể bị chuyển hướng sang đăng nhập ngoài ý muốn. Nếu hệ thống bỏ xác thực để crawler xem được trang đơn hàng, dữ liệu khách hàng có thể bị lộ. Cần phân loại quyền truy cập theo loại tài nguyên và kiểm tra từng URL, API.

## 9. Những sai lầm cần tránh

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Nghĩ rằng mọi cookie đều chặn SEO | Có thể dẫn đến loại bỏ những cookie vô hại hoặc bỏ qua cookie xác thực thực sự | Kiểm tra chức năng và tác động của từng cookie |
| Chỉ kiểm tra trang khi đã đăng nhập | Không phát hiện được nội dung công khai bị khóa | Luôn kiểm tra trong phiên sạch |
| Cho rằng mã 200 nghĩa là Google đọc được nội dung | Có thể bỏ sót trang đăng nhập hoặc khung HTML rỗng | Kiểm tra nội dung phản hồi và DOM sau kết xuất |
| Chỉ dùng noindex để bảo vệ trang riêng | Dữ liệu vẫn có thể bị truy cập trực tiếp | Thực thi xác thực và phân quyền ở máy chủ |
| Chặn robots.txt để bảo vệ thông tin tài khoản | URL vẫn có thể được phát hiện và không phải lúc nào cũng ngăn xuất hiện trong chỉ mục | Dùng kiểm soát truy cập thực sự |
| Dùng cookie cá nhân hóa để thay toàn bộ nội dung nền | Crawler và người dùng mới có thể nhận trang thiếu nội dung | Giữ phần nội dung công khai ổn định |
| Hiển thị nội dung khác cho crawler bằng cách nhận diện bot | Có nguy cơ bị xem là cloaking | Cung cấp cùng nội dung nền cho crawler và người dùng |
| Đưa session ID hoặc token vào URL | Có nguy cơ rò rỉ thông tin phiên qua lịch sử, log hoặc liên kết | Dùng cookie bảo mật và quản lý phiên đúng cách |

## Kết luận

Muốn kiểm soát tốt SEO, cần biết nội dung nào thực sự công khai và nội dung nào phụ thuộc vào trạng thái cookie hoặc phiên đăng nhập. Cookie lưu tùy chọn không tự động cản trở lập chỉ mục; rào cản xuất hiện khi nội dung chính chỉ được trả về sau khi có cookie xác thực, thao tác đồng ý hoặc một phiên mà crawler không có.

Với trang cần tiếp cận từ tìm kiếm, hãy cung cấp nội dung công khai ổn định, có thể đọc khi chưa đăng nhập và không phụ thuộc cookie cá nhân. Với trang chứa thông tin tài khoản, đơn hàng hoặc tài liệu thành viên, hãy kiểm soát truy cập ở máy chủ và bảo vệ dữ liệu trong mọi yêu cầu. Kiểm tra bằng phiên trình duyệt sạch, phản hồi HTTP, HTML ban đầu, DOM sau kết xuất và Google Search Console giúp xác định chính xác phần nào có thể được crawl, phần nào cần xác thực và phần nào nên được lập chỉ mục.
