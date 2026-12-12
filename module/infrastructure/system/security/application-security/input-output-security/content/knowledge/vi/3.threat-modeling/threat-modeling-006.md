# Đánh giá impact, exploitability và khả năng phát hiện

## Mục tiêu

Trong mô hình đe dọa, việc liệt kê một lỗ hổng hoặc một đường tấn công mới chỉ cho biết điều gì có thể xảy ra. Đội phát triển còn cần đánh giá hậu quả nếu kịch bản xảy ra, mức độ dễ dàng để kẻ tấn công thực hiện và khả năng đội vận hành nhận ra sự kiện. Ba góc nhìn đó giúp xác định rủi ro nào cần xử lý trước, biện pháp nào làm giảm rủi ro và bằng chứng nào chứng minh các biện pháp đang hoạt động.

Bài học này đặt việc đánh giá trong phạm vi bảo mật dữ liệu đầu vào và đầu ra của ứng dụng: dữ liệu không tin cậy đi qua API, giao diện, bộ phân tích tệp, cơ sở dữ liệu, hàng đợi, log và các thành phần xử lý; tại mỗi điểm, dữ liệu có thể bị diễn giải thành cú pháp, mã hoặc lệnh. Một lỗi validation, canonicalization, sanitization hay output encoding có thể dẫn đến hậu quả rất khác nhau tùy tài sản bị ảnh hưởng và vị trí của điểm yếu trong luồng.

Sau bài học, người học có thể:

1. Mô tả impact bằng hậu quả cụ thể đối với dữ liệu, người dùng, dịch vụ và hoạt động kinh doanh.
2. Đánh giá exploitability dựa trên khả năng tiếp cận, điều kiện tiên quyết, quyền cần có và mức độ phức tạp của kịch bản.
3. Đánh giá khả năng phát hiện ở cả giai đoạn kiểm thử trước phát hành và khi tấn công xảy ra trong môi trường vận hành.
4. Phân biệt rủi ro vốn có với rủi ro còn lại sau kiểm soát.
5. Ghi lại giả định, bằng chứng, mức độ tin cậy và lý do ưu tiên xử lý.
6. Chọn biện pháp giảm thiểu và tín hiệu giám sát phù hợp với từng kịch bản.

## 1. Đặt đánh giá vào đúng kịch bản đe dọa

Không nên chấm điểm một nhãn chung như “XSS”, “upload nguy hiểm” hoặc “API thiếu validation” mà không mô tả đường đi thực tế. Cùng một loại điểm yếu có thể có impact và exploitability khác nhau tùy vị trí, quyền hạn và dữ liệu mà nó chạm tới.

Một kịch bản đe dọa tối thiểu cần nêu:

- **Tác nhân:** ai có thể gây ra sự kiện, chẳng hạn người dùng ẩn danh, người dùng đã đăng nhập, nhân viên nội bộ, đối tác hoặc một dịch vụ bị xâm nhập.
- **Tài sản:** dữ liệu, chức năng, tài khoản, dịch vụ hoặc quy trình có thể bị ảnh hưởng.
- **Điểm vào:** API, biểu mẫu, webhook, tệp tải lên, header, cookie, tham số URL, hàng đợi hoặc cấu hình.
- **Đường xử lý:** thành phần phân tích, lưu trữ, chuyển tiếp hoặc sử dụng dữ liệu.
- **Điểm diễn giải:** nơi dữ liệu có thể trở thành SQL, HTML, JavaScript, URL, lệnh shell, đường dẫn hoặc nội dung log.
- **Điều kiện thành công:** quyền, tương tác của nạn nhân, cấu hình, trạng thái hệ thống hoặc sự kết hợp của nhiều điểm yếu.
- **Hậu quả:** điều gì xảy ra với tính bí mật, tính toàn vẹn, tính sẵn sàng, quyền riêng tư và hoạt động.
- **Tín hiệu:** dữ liệu nào được ghi nhận, cảnh báo nào có thể phát ra và ai sẽ xử lý.

Ví dụ, “có thể có XSS” là mô tả quá rộng. Một kịch bản hữu ích hơn là: người dùng bên ngoài gửi bình luận được lưu lại; trang quản trị hiển thị bình luận trong phiên của nhân viên hỗ trợ có quyền cao; dữ liệu không được xử lý đúng tại điểm xuất HTML; hoạt động hiển thị có thể ảnh hưởng tới phiên làm việc hoặc thao tác của nhân viên. Kịch bản này cho phép đánh giá tài sản, điều kiện tấn công và khả năng phát hiện cụ thể.

Mỗi kịch bản nên có một phạm vi rõ ràng. Nếu hai đường tấn công có tác nhân, tài sản, điều kiện hoặc hậu quả khác nhau, hãy ghi thành hai kịch bản thay vì gộp chúng vào một điểm số.

## 2. Đánh giá impact: nếu sự kiện xảy ra thì điều gì bị ảnh hưởng?

Impact là mức độ nghiêm trọng của hậu quả khi kịch bản đe dọa thành công. Đánh giá impact cần trả lời: dữ liệu hoặc chức năng nào bị ảnh hưởng, ai chịu tác động, phạm vi bao nhiêu, hậu quả kéo dài bao lâu và tổ chức cần làm gì để phục hồi.

### 2.1. Xem xét các loại hậu quả

Bắt đầu với ba thuộc tính bảo mật cơ bản:

| Thuộc tính | Câu hỏi | Ví dụ hậu quả |
|---|---|---|
| Tính bí mật (Confidentiality) | Ai có thể xem dữ liệu mà họ không được phép xem? | Lộ hồ sơ khách hàng, token, thông tin thanh toán hoặc dữ liệu nội bộ |
| Tính toàn vẹn (Integrity) | Ai có thể sửa, thêm, xóa hoặc làm sai dữ liệu và quyết định? | Sửa đơn hàng, thay đổi quyền, làm sai báo cáo hoặc chèn nội dung vào trang quản trị |
| Tính sẵn sàng (Availability) | Dịch vụ hoặc dữ liệu có thể bị gián đoạn đến mức nào? | Cạn CPU/bộ nhớ khi phân tích tệp, hàng đợi bị nghẽn hoặc API không phục vụ được |

Không dừng ở ba thuộc tính này. Với ứng dụng thực tế, hãy xem thêm:

- **Quyền riêng tư:** loại dữ liệu cá nhân, số lượng chủ thể dữ liệu, độ nhạy cảm và nguy cơ tái nhận diện.
- **Tác động tài chính:** giao dịch sai, gian lận, chi phí khắc phục, bồi hoàn hoặc mất doanh thu.
- **Tác động vận hành:** quy trình bị dừng, nhân viên không thể làm việc, dữ liệu phải khôi phục hoặc xử lý thủ công.
- **Tác động pháp lý và hợp đồng:** nghĩa vụ thông báo, điều khoản dịch vụ, yêu cầu lưu trữ và kiểm toán.
- **Uy tín và niềm tin:** mức độ ảnh hưởng tới khách hàng, đối tác và khả năng tiếp tục sử dụng dịch vụ.
- **An toàn con người:** hậu quả nếu ứng dụng hỗ trợ quyết định hoặc quy trình có ảnh hưởng đến sức khỏe, an toàn hay quyền lợi thiết yếu.

Một kịch bản có thể ảnh hưởng đồng thời nhiều loại hậu quả. Ví dụ, lộ token trong log vừa làm mất bí mật xác thực, vừa có thể cho phép truy cập dữ liệu và tạo ra chi phí điều tra, thu hồi thông tin xác thực.

### 2.2. Đo phạm vi và độ sâu ảnh hưởng

Đánh giá impact theo các câu hỏi cụ thể:

1. **Phân loại dữ liệu:** dữ liệu công khai, nội bộ, bí mật, dữ liệu cá nhân hay bí mật xác thực?
2. **Số lượng:** một bản ghi, một tài khoản, một khách hàng, một tenant hay toàn bộ hệ thống?
3. **Quyền bị tác động:** quyền người dùng thông thường, nhân viên hỗ trợ, quản trị viên hay tài khoản dịch vụ?
4. **Khả năng lan truyền:** dữ liệu có được sao chép sang cache, log, bản sao lưu, data warehouse, đối tác hoặc hệ thống phân tích không?
5. **Khả năng tồn tại:** dữ liệu bị lộ trong một request, tồn tại lâu trong log hay tiếp tục được phân phối qua nhiều hệ thống?
6. **Khả năng phục hồi:** có thể thu hồi token, khôi phục bản ghi, xóa bản sao hay xác định đầy đủ phạm vi đã bị truy cập không?
7. **Tác động dây chuyền:** một thành phần bị chiếm quyền có thể dùng quyền của nó để truy cập thành phần khác không?

Phạm vi ảnh hưởng không chỉ là số lượng bản ghi. Một token quản trị có thể ảnh hưởng tới nhiều tài khoản dù chỉ có một giá trị bị lộ. Một lỗi phân tích tệp có thể tác động tới cả worker xử lý chung nếu các job dùng chung quyền và tài nguyên.

Phân biệt **hậu quả trực tiếp** với **hậu quả thứ cấp**. Một bình luận được lưu sai cách có thể trước hết làm thay đổi nội dung hiển thị; nếu nội dung đó xuất hiện trong trang quản trị, hậu quả tiếp theo có thể liên quan đến phiên hoặc dữ liệu mà nhân viên có quyền truy cập. Một tệp nén gây cạn tài nguyên ở worker có thể làm chậm cả hàng đợi và ảnh hưởng các tác vụ không liên quan.

### 2.3. Dùng thang impact có tiêu chí rõ ràng

Tổ chức có thể dùng thang định tính từ 1 đến 5. Ví dụ sau là một quy ước minh họa; cần điều chỉnh theo phân loại dữ liệu, mức chịu đựng rủi ro và nghĩa vụ của tổ chức.

| Mức | Mô tả | Ví dụ |
|---|---|---|
| 1 – Không đáng kể | Ảnh hưởng nhỏ, giới hạn, dễ khôi phục; không có dữ liệu nhạy cảm | Một thông báo công khai hiển thị sai trong thời gian ngắn |
| 2 – Thấp | Ảnh hưởng tới một chức năng hoặc số ít người dùng; chi phí khắc phục thấp | Một số bản ghi không nhạy cảm bị hiển thị sai |
| 3 – Trung bình | Ảnh hưởng rõ tới một nhóm người dùng, một quy trình hoặc dữ liệu nội bộ | Lộ một tập dữ liệu nội bộ giới hạn hoặc gián đoạn một chức năng quan trọng |
| 4 – Cao | Ảnh hưởng dữ liệu nhạy cảm, nhiều khách hàng, quyền cao hoặc hoạt động quan trọng | Truy cập trái phép hồ sơ cá nhân quy mô đáng kể hoặc sửa dữ liệu giao dịch |
| 5 – Rất cao | Ảnh hưởng diện rộng, khó phục hồi hoặc có hậu quả pháp lý, tài chính hay an toàn nghiêm trọng | Lộ thông tin xác thực có quyền rộng, phá hủy dữ liệu trọng yếu hoặc gián đoạn dịch vụ thiết yếu |

Khi chấm, ghi lý do và phạm vi thay vì chỉ lưu con số. Nếu một kịch bản có mức tác động khác nhau theo từng chiều, ghi cả các chiều đó. Có thể lấy mức nghiêm trọng nhất làm điểm tổng hợp để sàng lọc, nhưng không được để điểm tổng hợp che mất việc một chiều cụ thể có hậu quả rất cao.

Không giảm impact chỉ vì hiện tại chưa có bằng chứng sự cố. Impact mô tả hậu quả nếu kịch bản thành công; xác suất xảy ra và kiểm soát hiện có được đánh giá ở các bước khác.

## 3. Đánh giá exploitability: kịch bản có thể được thực hiện dễ đến đâu?

Exploitability là mức độ thuận lợi để tác nhân biến điểm yếu thành hành động gây hại. Đây không chỉ là câu hỏi “có lỗ hổng hay không”; nó phụ thuộc vào khả năng tiếp cận điểm vào, điều kiện cần, quyền mà tác nhân phải có và các rào cản thực tế.

### 3.1. Các yếu tố cần kiểm tra

| Yếu tố | Câu hỏi đánh giá | Dấu hiệu exploitability tăng |
|---|---|---|
| Khả năng tiếp cận | Điểm vào có thể được gọi từ Internet, mạng nội bộ hay chỉ từ môi trường đặc quyền? | Endpoint công khai, không giới hạn nguồn gọi |
| Xác thực | Tác nhân cần đăng nhập hay có thể gửi request ẩn danh? | Không cần tài khoản hoặc có thể tự đăng ký dễ dàng |
| Quyền cần có | Cần quyền người dùng thường, nhân viên hay quản trị viên? | Quyền thấp đủ để tác động tới tài sản có giá trị cao |
| Tương tác nạn nhân | Có cần người khác mở trang, tải tệp hoặc chấp thuận thao tác không? | Tác động xảy ra tự động khi dữ liệu được xử lý |
| Độ phức tạp | Có cần điều kiện hiếm, cấu hình đặc biệt hoặc nhiều bước phối hợp không? | Lặp lại được trong điều kiện thông thường |
| Khả năng lặp lại | Kết quả có ổn định qua nhiều lần thử không? | Có thể tự động hóa và thử với số lượng lớn |
| Phạm vi tiếp xúc | Có thể nhắm tới nhiều tenant, tài khoản hoặc worker không? | Một điểm vào phục vụ nhiều khách hàng |
| Rào cản hiện có | Rate limit, phân quyền, sandbox, kiểm tra nội dung có hoạt động không? | Rào cản thiếu, dễ vượt qua hoặc không áp dụng đồng đều |

Cũng cần xem năng lực và nguồn lực của tác nhân. Một kịch bản đòi hỏi tài khoản nội bộ, hiểu biết về cấu hình và thời gian tiếp cận dài có thể khó hơn một request công khai đơn giản. Tuy nhiên, không nên mặc định chỉ tác nhân chuyên môn cao mới gây được rủi ro: lỗi có thể bị tự động hóa hoặc khai thác bởi người có kỹ năng vừa phải.

### 3.2. Xem exploitability theo đường đi, không theo tên lỗi

Đối với ứng dụng xử lý dữ liệu không tin cậy, hãy lần theo các bước:

- Tác nhân có thể đưa dữ liệu vào hệ thống bằng cách nào?
- Dữ liệu có đi qua parser hoặc lớp kiểm tra nào?
- Có thể thay đổi biểu diễn, kiểu hoặc cấu trúc dữ liệu trên đường đi không?
- Có thành phần nào giải mã, chuẩn hóa hoặc diễn giải dữ liệu lần nữa không?
- Điểm sử dụng có tách dữ liệu khỏi cú pháp không?
- Nếu một kiểm soát thất bại, quyền của thành phần xử lý cho phép tác động tới đâu?

Ví dụ, một lỗi path traversal trong xử lý tệp có exploitability khác nhau tùy việc API nhận đường dẫn trực tiếp hay chỉ nhận ID tệp do máy chủ quản lý; tiến trình có quyền đọc những thư mục nào; và đường dẫn có được canonicalize trước khi mở tệp không. Không thể đánh giá chỉ từ việc chuỗi đầu vào có chứa ký tự đáng ngờ.

Tương tự, một điểm chèn dữ liệu vào HTML chỉ có thể tạo thành kịch bản stored XSS nếu dữ liệu tới được trang được render và được diễn giải như markup hoặc mã có thể thực thi. Nếu điểm hiển thị dùng API văn bản an toàn, hoặc nội dung được xử lý đúng tại ranh giới, điều kiện thành công có thể không còn.

### 3.3. Phân biệt điểm yếu, khả năng khai thác và bằng chứng khai thác

Ba trạng thái sau không giống nhau:

- **Có điểm yếu:** review mã hoặc kiểm thử cho thấy một đường xử lý thiếu kiểm soát.
- **Có thể khai thác:** các điều kiện trong môi trường triển khai cho phép tác nhân thực hiện kịch bản.
- **Đã bị khai thác:** có bằng chứng sự kiện thực tế đã xảy ra.

Không có bằng chứng khai thác không có nghĩa là không thể khai thác. Ngược lại, một đoạn mã trông đáng ngờ chưa đủ để kết luận đường tấn công khả thi nếu còn thiếu điều kiện cần hoặc có kiểm soát hiệu quả ở điểm sử dụng.

Bằng chứng nên đến từ code path, cấu hình triển khai, kiểm thử được phép, quyền thực tế, luồng mạng và kết quả quan sát. Ghi rõ điều gì đã được xác minh và điều gì chỉ là giả định.

### 3.4. Thang exploitability minh họa

| Mức | Mô tả |
|---|---|
| 1 – Rất thấp | Khó tiếp cận; cần nhiều điều kiện hiếm, quyền đặc biệt hoặc tương tác phức tạp |
| 2 – Thấp | Có rào cản đáng kể; chỉ một nhóm tác nhân hạn chế có thể tiếp cận |
| 3 – Trung bình | Có thể thực hiện khi đáp ứng một số điều kiện thông thường hoặc cần tương tác của người dùng |
| 4 – Cao | Điểm vào dễ tiếp cận, điều kiện ít, có thể lặp lại với quyền hạn phổ biến |
| 5 – Rất cao | Điểm vào công khai, ít hoặc không cần xác thực, dễ tự động hóa và có thể mở rộng |

Thang này đo mức thuận lợi của đường tấn công trong bối cảnh cụ thể. Không dùng nó để mô tả mức độ tinh vi của một kỹ thuật tấn công nói chung.

## 4. Đánh giá khả năng phát hiện: đội ngũ có nhận ra sự kiện kịp thời không?

Trong bài này, **khả năng phát hiện** gồm hai câu hỏi liên quan nhưng khác nhau:

1. **Phát hiện điểm yếu trước phát hành:** đội phát triển có thể tìm ra lỗi trong thiết kế, mã nguồn, dependency hoặc cấu hình trước khi triển khai không?
2. **Phát hiện hành vi tấn công khi vận hành:** đội an ninh và vận hành có thể nhận ra dấu hiệu khai thác, xác định phạm vi và phản ứng kịp thời không?

Không nên gộp hai câu hỏi thành một. Một lỗ hổng dễ được SAST phát hiện vẫn có thể không tạo ra tín hiệu khi bị khai thác ở runtime. Một hệ thống có cảnh báo runtime tốt vẫn có thể phát hành lỗi mà không có kiểm thử phù hợp.

### 4.1. Phát hiện điểm yếu trước phát hành

Xem các nguồn kiểm tra có bao phủ đường xử lý hay không:

- **Code review:** người review có nhận diện điểm dữ liệu được diễn giải như HTML, SQL, URL, shell hoặc đường dẫn không?
- **SAST:** quy tắc phân tích có theo dõi dữ liệu từ nguồn vào đến điểm sử dụng không? Có nhận diện API nguy hiểm và cách dùng sai framework không?
- **DAST:** kiểm thử động có chạm được endpoint, vai trò người dùng và luồng dữ liệu liên quan không?
- **SCA:** dependency có parser, sanitizer hoặc thư viện xử lý tệp đã lỗi thời hay có lỗ hổng đã biết không?
- **Kiểm thử schema và fuzzing:** có thử dữ liệu sai kiểu, quá lớn, mã hóa nhiều lớp, cấu trúc lồng sâu và trường hợp biên không?
- **Kiểm thử tích hợp:** dữ liệu có được kiểm tra lại khi đi qua queue, cache, worker hoặc dịch vụ khác không?
- **Kiểm tra cấu hình:** các chế độ escape, quyền file, giới hạn tài nguyên, sandbox và thiết lập log có được kiểm tra trong môi trường gần sản xuất không?

Một công cụ báo không có finding không chứng minh hệ thống không có lỗi. Cần ghi phạm vi quét, thành phần bị bỏ qua, quyền và trạng thái đăng nhập đã dùng, loại dữ liệu thử nghiệm, phiên bản công cụ và các giới hạn đã biết.

### 4.2. Phát hiện hành vi tấn công trong môi trường vận hành

Khả năng phát hiện runtime phụ thuộc vào bốn phần:

- **Độ bao phủ tín hiệu:** các thành phần quan trọng có phát ra log, metric, trace hoặc audit event không?
- **Chất lượng tín hiệu:** sự kiện có chứa đủ ngữ cảnh để phân biệt hoạt động hợp lệ và bất thường không?
- **Tốc độ phát hiện:** cảnh báo xuất hiện trong vài phút, vài giờ hay chỉ khi có người báo cáo?
- **Khả năng điều tra:** đội xử lý có thể liên kết request, actor, tenant, file, job và hành động tiếp theo để xác định phạm vi không?

Ví dụ về tín hiệu có ích:

| Kịch bản | Tín hiệu có thể quan sát | Điều cần tránh |
|---|---|---|
| Thử nghiệm đầu vào bất thường trên API | Tỷ lệ request lỗi tăng, vi phạm schema theo endpoint, actor hoặc nguồn gọi | Chỉ đếm lỗi chung mà không có định danh tương quan |
| Tải lên tệp bất thường | Loại nội dung không khớp, file bị cách ly, parser timeout, kích thước hoặc tỷ lệ giải nén bất thường | Ghi toàn bộ nội dung tệp hoặc bí mật vào log |
| Truy cập tệp trái phép | Sự kiện authorization deny, truy cập đường dẫn ngoài vùng cho phép, tần suất tải xuống bất thường | Chỉ log lỗi hệ thống mà thiếu actor và file ID |
| Khả năng XSS hoặc nội dung độc hại được lưu | Sự kiện sanitizer từ chối, vi phạm chính sách nội dung, CSP report và luồng truy cập liên quan | Cho rằng log request chứng minh trình duyệt đã thực thi hay chưa |
| Lộ dữ liệu qua API | Số lượng bản ghi trả về bất thường, trường nhạy cảm xuất hiện sai chính sách, truy cập hàng loạt | Ghi response đầy đủ chứa dữ liệu cá nhân hoặc token |
| Giả mạo hoặc lạm dụng log | Ký tự điều khiển bị loại bỏ, trường log vượt giới hạn, thay đổi mẫu sự kiện | Đưa dữ liệu thô không tin cậy vào dòng log |

Tín hiệu cần có ngữ cảnh nhưng phải tuân thủ nguyên tắc tối thiểu dữ liệu. Không ghi mật khẩu, token, cookie, khóa bí mật hoặc toàn bộ nội dung nhạy cảm chỉ để làm cho cảnh báo “dễ điều tra”. Có thể dùng ID tương quan, mã sự kiện, actor ID đã được kiểm soát, loại tài nguyên và kết quả chính sách.

### 4.3. Đo khả năng phát hiện bằng kiểm thử

Không nên chỉ dựa vào việc “đã có log” hoặc “đã có SIEM”. Hãy kiểm tra từ đầu đến cuối:

1. Tạo một sự kiện kiểm thử được phép trong môi trường phù hợp.
2. Xác nhận thành phần nguồn phát ra sự kiện có cấu trúc.
3. Kiểm tra sự kiện được chuyển tới nơi thu thập và không bị mất do sampling hoặc cấu hình.
4. Xác nhận quy tắc phát hiện kích hoạt với ngưỡng dự kiến.
5. Đo thời gian từ sự kiện đến cảnh báo.
6. Kiểm tra cảnh báo chứa đủ thông tin để phân loại và điều tra.
7. Diễn tập việc gán người xử lý, cô lập, thu thập bằng chứng và đóng sự cố.
8. Xác nhận dữ liệu nhạy cảm không bị lộ trong log, cảnh báo hoặc ticket.

Đánh giá cả false positive và false negative. Cảnh báo quá nhiễu có thể bị bỏ qua; cảnh báo quá hẹp có thể bỏ lỡ hành vi khác thường. Một chỉ số hữu ích là thời gian trung bình để phát hiện (MTTD), nhưng phải xem cùng tỷ lệ cảnh báo được xử lý, độ bao phủ và chất lượng điều tra. MTTD thấp ở một loại sự kiện không chứng minh mọi kịch bản đều được phát hiện tốt.

### 4.4. Quy ước chiều điểm và mức độ

“Khả năng phát hiện” có thể được hiểu theo hai chiều trái ngược. Để tránh nhầm lẫn, trong hồ sơ đánh giá nên ghi rõ:

- **Detection capability:** năng lực phát hiện càng cao thì càng có lợi.
- **Detection gap:** khoảng trống phát hiện càng lớn thì rủi ro càng cao.

Khi so sánh rủi ro, nên ghi detection gap để cùng chiều với impact và exploitability. Thang minh họa:

| Mức khoảng trống | Ý nghĩa |
|---|---|
| 1 – Rất thấp | Có tín hiệu đáng tin cậy, cảnh báo đã kiểm thử, phản hồi nhanh và có thể điều tra |
| 2 – Thấp | Phần lớn đường đi quan trọng có tín hiệu; còn một số điểm mù nhỏ |
| 3 – Trung bình | Có log cơ bản nhưng thiếu liên kết hoặc phát hiện chậm |
| 4 – Cao | Nhiều thành phần không có telemetry; chỉ phát hiện qua báo cáo thủ công hoặc dấu hiệu gián tiếp |
| 5 – Rất cao | Hầu như không thể nhận biết hoặc xác định phạm vi sự kiện bằng dữ liệu hiện có |

Mức 5 không có nghĩa là không thể phát hiện bằng bất kỳ cách nào; nó mô tả năng lực hiện tại của tổ chức đối với kịch bản đang đánh giá. Nếu tổ chức chọn chấm trực tiếp “khả năng phát hiện”, phải đảo chiều thang điểm và ghi rõ quy ước. Không trộn hai cách chấm trong cùng bảng.

## 5. Kết hợp ba góc nhìn để ưu tiên rủi ro

Impact, exploitability và detection gap trả lời ba câu hỏi khác nhau:

- Impact cho biết hậu quả nếu kịch bản thành công.
- Exploitability cho biết mức thuận lợi để tác nhân thực hiện.
- Detection gap cho biết khả năng sự kiện bị bỏ sót hoặc chỉ được phát hiện sau khi hậu quả đã mở rộng.

Một kịch bản có impact cao nhưng exploitability thấp vẫn có thể cần kế hoạch xử lý, đặc biệt nếu liên quan tới dữ liệu hoặc chức năng trọng yếu. Một kịch bản impact trung bình nhưng dễ tự động hóa trên endpoint công khai và khó phát hiện cũng có thể cần ưu tiên cao vì khả năng lặp lại và phạm vi tích lũy.

### 5.1. Hồ sơ định tính

Có thể dùng bảng sau để thảo luận trước khi chọn phương pháp tính điểm:

| Impact | Exploitability | Detection gap | Cách xem xét |
|---|---|---|---|
| Cao | Cao | Cao | Ưu tiên khẩn cấp; giới hạn đường vào, giảm quyền và bổ sung phát hiện |
| Cao | Thấp | Thấp | Xác minh điều kiện khó khai thác và duy trì kiểm soát; lập kế hoạch xử lý có thời hạn |
| Trung bình | Cao | Cao | Xử lý sớm vì dễ lặp lại và có thể tích lũy thành ảnh hưởng lớn |
| Thấp | Cao | Thấp | Xem xét giới hạn tần suất, chi phí vận hành và nguy cơ tăng phạm vi |
| Cao | Cao | Thấp | Cần xử lý điểm yếu; giám sát tốt giúp phát hiện nhưng không ngăn hậu quả ban đầu |
| Thấp | Thấp | Cao | Theo dõi và cải thiện tín hiệu nếu chi phí xử lý thấp hoặc bối cảnh thay đổi |

Bảng này chỉ là hướng dẫn thảo luận. Mức ưu tiên cuối cùng còn phụ thuộc vào nghĩa vụ pháp lý, mức độ quan trọng của tài sản, hoạt động khai thác đang diễn ra, thời hạn phát hành và chi phí khắc phục.

### 5.2. Điểm số chỉ là công cụ sàng lọc

Nếu cần lượng hóa, tổ chức có thể quy định thang 1–5 cho impact, exploitability và detection gap, rồi dùng một phép tổng hợp đơn giản để xếp hàng. Ví dụ minh họa:

    Điểm sàng lọc = Impact x Exploitability x Detection gap

    Điểm tối đa theo thang 1-5 = 125

Công thức này không phải chuẩn phổ quát và không tự tạo ra xác suất sự cố. Nó chỉ giúp sắp xếp các kịch bản khi mọi nhóm dùng cùng tiêu chí. Không được coi khoảng cách giữa điểm 20 và 40 là rủi ro thực tế tăng gấp đôi. Không nên để điểm thấp che mất một hậu quả rất nghiêm trọng; có thể đặt quy tắc ưu tiên bắt buộc cho dữ liệu đặc biệt nhạy cảm, quyền quản trị, hệ thống thiết yếu hoặc sự cố đã có bằng chứng khai thác.

Khi tổ chức dùng phương pháp khác, hãy ghi rõ phiên bản thang điểm, cách xử lý dữ liệu thiếu, trọng số và ngưỡng ưu tiên. Tránh trộn điểm CVSS, điểm DREAD, mức severity của scanner và điểm rủi ro nội bộ thành một con số mà không có phép chuyển đổi được định nghĩa.

### 5.3. Phân biệt rủi ro vốn có và rủi ro còn lại

**Rủi ro vốn có** mô tả kịch bản trước khi tính đến các kiểm soát hiện có. **Rủi ro còn lại** là mức rủi ro sau khi xem xét hiệu lực thực tế của các kiểm soát.

Ví dụ, một API công khai có thể nhận dữ liệu không tin cậy và trả về thông tin khách hàng. Rủi ro vốn có có thể cao. Nếu API áp dụng schema validation, authorization theo từng tài nguyên, giới hạn truy vấn, output minimization, logging và alerting đã được kiểm thử, rủi ro còn lại có thể giảm. Tuy nhiên, chỉ ghi tên các kiểm soát không đủ: cần bằng chứng cấu hình, kiểm thử, phạm vi áp dụng và hoạt động vận hành.

Khi đánh giá kiểm soát, hãy hỏi:

- Kiểm soát có áp dụng cho tất cả endpoint và mọi đường đi không?
- Có thể bị bỏ qua qua API phiên bản cũ, job nền hoặc luồng nội bộ không?
- Có được cấu hình giống nhau giữa staging và production không?
- Có kiểm thử hồi quy khi code hoặc dependency thay đổi không?
- Ai sở hữu kiểm soát và ai nhận cảnh báo khi nó thất bại?

Một kiểm soát phòng ngừa có thể giảm exploitability hoặc impact. Một kiểm soát phát hiện chủ yếu giảm detection gap và thời gian kẻ tấn công hoạt động không bị nhận ra. Phát hiện tốt không xóa bỏ hậu quả đã xảy ra; do đó không nên dùng log hoặc cảnh báo để thay thế một biện pháp phòng ngừa khả thi.

## 6. Ví dụ đánh giá: bình luận được lưu và hiển thị trong trang quản trị

Giả sử ứng dụng cho phép người dùng gửi bình luận. Nội dung được lưu trong database và nhân viên hỗ trợ xem qua trang quản trị. Trang có quyền truy cập dữ liệu khách hàng và một số thao tác nghiệp vụ.

**Kịch bản:** dữ liệu bình luận không được xử lý đúng tại điểm xuất HTML, khiến nội dung có thể được trình duyệt diễn giải như markup hoặc mã có thể thực thi khi nhân viên mở trang.

### 6.1. Impact

- Tài sản: phiên làm việc của nhân viên hỗ trợ, dữ liệu khách hàng và chức năng quản trị.
- Tính bí mật: có khả năng truy cập dữ liệu mà nhân viên được phép xem.
- Tính toàn vẹn: có thể tác động tới thao tác hoặc dữ liệu nếu phiên có quyền thực hiện hành động.
- Phạm vi: phụ thuộc số nhân viên xem nội dung, quyền của từng vai trò và số trang dùng chung thành phần hiển thị.
- Hậu quả thứ cấp: sự cố có thể lan sang quy trình hỗ trợ, gây mất niềm tin và cần thu hồi phiên hoặc rà soát hành động.

Đánh giá minh họa: impact 4 nếu trang quản trị có quyền cao và dữ liệu nhạy cảm. Nếu bình luận chỉ hiển thị trên trang công khai không có phiên đặc quyền, mức impact có thể thấp hơn. Phải dựa vào quyền và dữ liệu thật của môi trường.

### 6.2. Exploitability

- Điểm vào: API gửi bình luận có thể được gọi bởi người dùng thông thường.
- Điều kiện: nội dung phải được lưu và sau đó được một nhân viên có phiên hợp lệ mở.
- Tương tác: cần có người xem nội dung; nếu hệ thống tự động mở preview hoặc gửi thông báo có nội dung, điều kiện có thể khác.
- Kiểm soát: cần xác minh template có auto-escaping không, có đoạn render raw HTML không, sanitizer có dùng đúng cấu hình và dữ liệu có đi qua một thành phần khác trước khi hiển thị không.

Đánh giá minh họa: exploitability 3 hoặc 4 tùy mức độ công khai của API, khả năng nội dung được xem và hiệu lực kiểm soát hiện tại. Không thể kết luận chỉ từ việc bình luận được lưu trong database.

### 6.3. Detection gap

- Log API có ghi nhận người gửi và ID bình luận nhưng không cho biết nội dung đã được render trong trình duyệt.
- Không có kiểm tra định kỳ để xác nhận mọi template dùng cơ chế escape.
- CSP report có thể được thu thập nhưng chưa có quy tắc phân loại hoặc người xử lý.
- Không có liên kết giữa bình luận, tài khoản gửi, nhân viên xem và sự kiện bất thường sau đó.

Đánh giá minh họa: detection gap 4 nếu chỉ có log lưu bình luận và không có tín hiệu hữu ích về trang quản trị. Cần kiểm thử thực tế để xác nhận mức độ này.

### 6.4. Hành động giảm rủi ro

- Dùng text rendering hoặc template auto-escaping tại mọi điểm xuất; nếu cho phép rich text, dùng sanitizer có allowlist được duy trì.
- Xóa các đường render raw HTML không cần thiết và kiểm tra cả bản xem trước, email, export và ứng dụng di động.
- Giảm quyền của trang hỗ trợ theo vai trò và yêu cầu xác thực lại cho thao tác nhạy cảm.
- Dùng CSP như lớp phòng vệ bổ sung, kiểm thử chính sách và thu thập báo cáo phù hợp.
- Ghi nhận sự kiện tạo và xem nội dung bằng ID tương quan, không lưu bí mật hoặc toàn bộ dữ liệu nhạy cảm.
- Tạo cảnh báo cho các mẫu bất thường có thể quan sát được và diễn tập quy trình phản ứng.

Sau khi triển khai, đánh giá lại exploitability và detection gap dựa trên bằng chứng. Nếu output encoding đã được áp dụng đầy đủ và kiểm thử trên mọi điểm hiển thị, đường tấn công có thể bị loại bỏ. Nếu chỉ thêm cảnh báo, exploitability có thể không đổi; detection gap mới giảm.

## 7. Ví dụ so sánh: tệp tải lên và rò rỉ dữ liệu qua log

Hai kịch bản cùng thuộc phạm vi input/output security nhưng cần cách đánh giá khác nhau.

| Tiêu chí | Tệp tải lên gây cạn tài nguyên | Token bị ghi vào log |
|---|---|---|
| Tài sản | Worker xử lý tệp, hàng đợi và tính sẵn sàng dịch vụ | Tài khoản, API và dữ liệu mà token truy cập được |
| Impact | Có thể gây chậm hoặc ngừng xử lý nếu worker dùng chung tài nguyên | Có thể cho phép truy cập trái phép và ảnh hưởng nhiều tài nguyên |
| Exploitability | Phụ thuộc quyền tải lên, giới hạn kích thước, parser và mức cô lập | Phụ thuộc việc token xuất hiện trong log, quyền đọc log và thời hạn token |
| Detection gap | Có thể cao nếu chỉ theo dõi lỗi chung, không theo dõi timeout và mức sử dụng tài nguyên | Có thể cao nếu không quét mẫu bí mật và không audit truy cập log |
| Kiểm soát chính | Giới hạn tài nguyên, parser cập nhật, sandbox, cách ly và rate limit | Redaction trước khi ghi, quyền truy cập tối thiểu, thu hồi token và kiểm soát lưu giữ |
| Bằng chứng cần có | Metric worker, kết quả parser, giới hạn thực tế, sự kiện cách ly | Cấu hình logger, mẫu log, quyền truy cập, thời hạn lưu và quy trình rotation token |

Không nên mặc định token trong log luôn có impact tối đa: cần xác định token còn hiệu lực bao lâu, có quyền gì, có bị giới hạn theo tenant hay không và ai có thể đọc log. Cũng không nên xem tệp tải lên chỉ là rủi ro availability; tùy loại tệp và cách phục vụ, nó có thể ảnh hưởng tới tính toàn vẹn hoặc tạo ra nội dung độc hại ở trình duyệt.

## 8. Ghi kết quả đánh giá sao cho người khác có thể kiểm chứng

Một đánh giá hữu ích phải có thể được một nhóm khác đọc lại và hiểu vì sao kịch bản được xếp ở mức đó. Hồ sơ nên lưu:

| Trường | Nội dung cần ghi |
|---|---|
| Scenario ID | Mã duy nhất của kịch bản |
| Mô tả | Tác nhân, điểm vào, đường xử lý, điểm sử dụng và hậu quả |
| Tài sản | Dữ liệu, dịch vụ, tài khoản và quy trình bị ảnh hưởng |
| Impact | Mức, chiều tác động, phạm vi và lý do |
| Exploitability | Mức, điều kiện tiên quyết, quyền, tương tác và bằng chứng |
| Detection capability | Nguồn telemetry, độ bao phủ, thời gian phát hiện và người xử lý |
| Detection gap | Mức khoảng trống, điểm mù và giả định |
| Kiểm soát hiện có | Phòng ngừa, phát hiện, giới hạn tác động và bằng chứng hiệu lực |
| Rủi ro vốn có | Đánh giá trước kiểm soát |
| Rủi ro còn lại | Đánh giá sau kiểm soát |
| Quyết định | Xử lý, giảm thiểu, chuyển giao hoặc chấp nhận có thời hạn |
| Chủ sở hữu | Nhóm hoặc người chịu trách nhiệm |
| Thời hạn | Ngày xử lý và mốc xem xét lại |
| Điều kiện thay đổi | Sự kiện khiến đánh giá cần được cập nhật |

Ví dụ mẫu ngắn:

    Scenario ID: IO-THREAT-014
    Tác nhân: Người dùng đã đăng nhập
    Tài sản: Bình luận và trang quản trị hỗ trợ
    Điểm vào: API tạo bình luận
    Điểm sử dụng: Template HTML của trang quản trị
    Impact: 4 - ảnh hưởng phiên nhân viên và dữ liệu khách hàng
    Exploitability: 3 - cần bình luận được nhân viên mở
    Detection gap: 4 - chưa có tín hiệu runtime liên kết tới trang hiển thị
    Kiểm soát: Auto-escaping, kiểm tra template, CSP report, audit event
    Bằng chứng: Kết quả review, test tích hợp và diễn tập cảnh báo
    Rủi ro còn lại: Chấm lại sau khi xác minh toàn bộ điểm hiển thị
    Chủ sở hữu: Nhóm ứng dụng
    Thời hạn: Theo SLA xử lý rủi ro của tổ chức

Các mức trong ví dụ chỉ minh họa cách ghi hồ sơ, không phải kết quả đánh giá của một hệ thống thực tế.

### 8.1. Ghi giả định và độ tin cậy

Nếu chưa biết endpoint có công khai hay không, token có quyền gì hoặc log được lưu bao lâu, hãy ghi đó là giả định chưa xác minh. Đừng tự chọn giá trị thuận tiện để hoàn tất bảng.

Có thể ghi độ tin cậy của đánh giá:

- **Cao:** có bằng chứng từ mã nguồn, cấu hình triển khai, kiểm thử và telemetry thực tế.
- **Trung bình:** đã xác minh phần lớn đường đi nhưng còn một số giả định hoặc môi trường chưa tương đương production.
- **Thấp:** dựa chủ yếu vào mô tả, tài liệu cũ hoặc giả định chưa được kiểm chứng.

Độ tin cậy không phải impact. Một kịch bản impact cao với độ tin cậy thấp vẫn cần được điều tra sớm nếu hậu quả tiềm tàng đáng kể. Hãy ưu tiên thu thập bằng chứng thay vì hạ mức rủi ro để phản ánh sự thiếu thông tin.

## 9. Chọn quyết định xử lý và theo dõi

Sau khi đánh giá, cần có quyết định và chủ sở hữu cụ thể.

- **Tránh rủi ro:** loại bỏ chức năng hoặc đường dữ liệu không cần thiết, chẳng hạn ngừng nhận loại tệp không có nhu cầu nghiệp vụ.
- **Giảm thiểu:** sửa validation, canonicalization, sanitizer, output encoding, phân quyền hoặc giới hạn tài nguyên.
- **Tăng phát hiện:** bổ sung telemetry, cảnh báo, liên kết sự kiện và quy trình phản ứng khi không thể loại bỏ hoàn toàn rủi ro ngay.
- **Chuyển giao hoặc chia sẻ:** dùng dịch vụ chuyên dụng hoặc thỏa thuận với nhà cung cấp khi trách nhiệm và giới hạn được xác định rõ.
- **Chấp nhận:** chỉ chấp nhận rủi ro còn lại khi người có thẩm quyền hiểu phạm vi, lý do, thời hạn và điều kiện xem xét lại.

Chấp nhận rủi ro phải có thời hạn hoặc sự kiện xem xét lại. Không dùng một quyết định chấp nhận cũ cho kiến trúc đã thay đổi, endpoint mới hoặc loại dữ liệu mới.

Đặt điều kiện đánh giá lại khi:

- API mới được công khai hoặc thay đổi cách xác thực.
- Một chức năng bắt đầu nhận thêm loại dữ liệu hoặc tệp.
- Dữ liệu được chuyển sang dịch vụ, queue, cache hoặc nhà cung cấp khác.
- Quyền của worker, tài khoản dịch vụ hoặc nhân viên thay đổi.
- Dependency parser, sanitizer hoặc framework được nâng cấp.
- Phát hiện lỗ hổng mới, có khai thác ngoài thực tế hoặc xảy ra sự cố liên quan.
- Log, cảnh báo hoặc quy trình phản ứng bị thay đổi.

## 10. Sai lầm thường gặp khi đánh giá

- **Chấm điểm theo tên lỗ hổng:** hai lỗi cùng tên có thể tác động tới tài sản và đường đi khác nhau. Hãy đánh giá kịch bản cụ thể.
- **Đồng nhất impact với exploitability:** hậu quả nghiêm trọng không có nghĩa việc khai thác dễ dàng; hai chiều cần được ghi riêng.
- **Coi chưa có khai thác là không thể khai thác:** thiếu bằng chứng sự cố không chứng minh đường tấn công không tồn tại.
- **Coi có log là phát hiện được:** log có thể thiếu ngữ cảnh, không được thu thập, không tạo cảnh báo hoặc không có người xử lý.
- **Đảo chiều thang detectability:** không ghi rõ điểm cao là dễ phát hiện hay khó phát hiện sẽ làm sai kết quả so sánh.
- **Dùng cảnh báo thay cho phòng ngừa:** phát hiện sau sự kiện không ngăn được hậu quả ban đầu.
- **Chỉ đánh giá điểm vào:** bỏ qua các lần dữ liệu được giải mã, chuyển đổi hoặc diễn giải ở thành phần phía sau.
- **Bỏ qua quyền của thành phần:** một lỗi trong worker có quyền rộng có thể tạo impact lớn hơn cùng lỗi trong sandbox hạn chế.
- **Dùng điểm số như xác suất:** phép nhân các mức định tính không tạo ra xác suất sự cố hoặc thiệt hại tài chính.
- **Không ghi giả định:** người review sau không thể biết kết quả dựa trên bằng chứng hay suy đoán.
- **Không đánh giá lại:** thay đổi dữ liệu, quyền, dependency và môi trường có thể làm exploitability hoặc impact thay đổi.

## 11. Checklist đánh giá một kịch bản

Trước khi chốt mức ưu tiên, hãy xác nhận:

- [ ] Kịch bản có tác nhân, tài sản, điểm vào, đường xử lý và điểm sử dụng rõ ràng.
- [ ] Impact bao gồm tính bí mật, toàn vẹn, sẵn sàng và các hậu quả nghiệp vụ phù hợp.
- [ ] Phạm vi ảnh hưởng, quyền liên quan, dữ liệu nhạy cảm và khả năng lan truyền đã được xem xét.
- [ ] Exploitability được đánh giá theo khả năng tiếp cận, xác thực, quyền, tương tác và độ phức tạp.
- [ ] Các kiểm soát phòng ngừa đã được xác minh trên mọi đường đi liên quan.
- [ ] Khả năng phát hiện trước phát hành và phát hiện runtime được đánh giá riêng.
- [ ] Detection gap có quy ước điểm rõ ràng, tín hiệu, độ trễ và điểm mù được ghi lại.
- [ ] Rủi ro vốn có và rủi ro còn lại được phân biệt.
- [ ] Mỗi điểm số có lý do, bằng chứng, giả định và độ tin cậy.
- [ ] Có quyết định xử lý, chủ sở hữu, thời hạn và điều kiện đánh giá lại.
- [ ] Cảnh báo và quy trình phản ứng đã được kiểm thử mà không làm lộ bí mật hoặc dữ liệu cá nhân.

Impact, exploitability và khả năng phát hiện chỉ có ý nghĩa khi gắn với một kịch bản và bằng chứng cụ thể. Impact cho biết điều gì có thể mất hoặc bị thay đổi; exploitability cho biết tác nhân có thể đi tới hậu quả đó dễ đến đâu; detection gap cho biết tổ chức có thể bỏ lỡ sự kiện trong bao lâu và khó xác định phạm vi đến mức nào. Đánh giá tách bạch ba góc nhìn, ghi rõ giả định và kiểm tra hiệu lực kiểm soát giúp đội phát triển ưu tiên đúng điểm yếu, giảm tác động và phản ứng có căn cứ khi sự cố xảy ra.
