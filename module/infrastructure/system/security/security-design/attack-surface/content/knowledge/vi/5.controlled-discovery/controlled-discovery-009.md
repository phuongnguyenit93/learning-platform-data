# Rà soát URL từ kho lưu trữ (Archive URL review)

Rà soát URL từ kho lưu trữ là kỹ thuật khám phá thụ động, sử dụng các bản ghi và bản chụp trang web được lưu lại theo thời gian để tìm hiểu những đường dẫn mà một tên miền từng công bố. Kết quả có thể cho thấy endpoint cũ, API phiên bản trước, trang quản trị, tệp tài liệu, luồng đăng nhập, tham số URL và các hostname từng được sử dụng.

Trong đánh giá bề mặt tấn công, những URL lịch sử có giá trị vì chúng phản ánh dấu vết triển khai qua nhiều giai đoạn. Một ứng dụng có thể đã loại bỏ một chức năng nhưng URL vẫn còn trong tài liệu, liên kết ngoài hoặc bản ghi archive. Một endpoint không còn được quảng bá có thể vẫn tồn tại trong môi trường hiện tại. Ngược lại, một URL có trong archive không chứng minh endpoint vẫn hoạt động hoặc còn thuộc quyền quản lý của tổ chức.

Rà soát cần có phạm vi được phê duyệt, giới hạn rõ ràng và cách xử lý dữ liệu phù hợp. Mục tiêu là lập danh sách ứng viên để chủ sở hữu xác minh, tìm tài sản bị bỏ quên và cập nhật bản đồ bề mặt tấn công. Việc khám phá từ archive không phải là cho phép truy cập vào mọi URL được tìm thấy, tải hàng loạt nội dung nhạy cảm hoặc kiểm thử khai thác endpoint.

Bài học này trình bày cách xác định phạm vi, chọn nguồn archive, truy vấn và thu thập URL, chuẩn hóa dữ liệu, phân loại endpoint và tham số, đánh giá độ tin cậy, xác minh an toàn, ưu tiên phát hiện, lưu bằng chứng và theo dõi thay đổi.

## 1. Archive URL review là gì?

**Archive URL review** là quá trình tìm kiếm, phân tích và xác minh các URL lịch sử được ghi nhận bởi dịch vụ lưu trữ web hoặc nguồn dữ liệu lịch sử có thẩm quyền. Các nguồn này có thể lưu URL đã được crawler phát hiện, thời điểm thu thập, mã phản hồi, loại nội dung, fingerprint nội dung và bản chụp của trang.

Rà soát URL lịch sử có thể giúp trả lời:

- Những hostname và đường dẫn nào từng được công bố?
- API hoặc giao diện nào từng tồn tại?
- Các phiên bản cũ của ứng dụng đã dùng route hoặc tham số nào?
- Có trang quản trị, debug, tài liệu hoặc chức năng thử nghiệm từng được đưa ra Internet không?
- Có endpoint cũ liên quan đến upload, export, tìm kiếm, đăng nhập hoặc tích hợp không?
- Những URL nào cần được chủ sở hữu xác minh trong hệ thống hiện tại?
- Bề mặt tấn công đã thay đổi ra sao giữa các giai đoạn phát hành?

Archive chỉ là một nguồn bằng chứng lịch sử. Bản ghi có thể không đầy đủ, trùng lặp, bị lỗi hoặc được thu thập khi trang chuyển hướng. Snapshot có thể khác nội dung hiện tại do phiên bản, vị trí địa lý, cookie, cache hoặc quyền truy cập. Do đó, cần tách biệt ba trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| Được ghi nhận trong archive | Có bản ghi URL hoặc snapshot trong nguồn lịch sử |
| Được xác minh hiện tại | Có bằng chứng an toàn cho thấy URL hoặc tài nguyên tương ứng hiện còn tồn tại |
| Được xác nhận thuộc phạm vi | Chủ sở hữu hoặc bằng chứng quản lý xác nhận tài sản thuộc hệ thống đang đánh giá |

Một URL chỉ được coi là phát hiện hiện tại sau khi có bước xác minh phù hợp. Một URL lịch sử không còn hoạt động vẫn có giá trị để hiểu thay đổi kiến trúc, nhưng không nên được báo cáo như một endpoint đang phơi lộ.

## 2. Khi nào nên sử dụng nguồn archive?

Nguồn archive đặc biệt hữu ích khi đánh giá cần hiểu lịch sử công bố của một ứng dụng hoặc tên miền. Các trường hợp thường gặp:

- Chuẩn bị kiểm kê bề mặt tấn công cho một ứng dụng đã vận hành lâu năm.
- Tìm endpoint cũ sau khi tái cấu trúc hoặc thay đổi phiên bản API.
- Đối chiếu danh sách URL hiện tại với các route từng được công bố.
- Kiểm tra hostname và đường dẫn từng xuất hiện trong tài liệu công khai.
- Rà soát chức năng thử nghiệm hoặc trang quản trị đã bị bỏ quên.
- Xác định các URL cũ có thể còn được liên kết từ trang khác.
- Hỗ trợ đánh giá thay đổi trước và sau khi chuyển nền tảng hoặc nhà cung cấp.
- Chuẩn bị danh sách ứng viên để chủ sở hữu ứng dụng rà soát.

Archive không thay thế kiểm kê DNS, API gateway, cloud inventory, repository, tài liệu API hoặc dữ liệu runtime. Các nguồn này phản ánh trạng thái ở những góc nhìn khác nhau. Archive cho biết điều gì từng được quan sát từ bên ngoài; inventory và cấu hình hiện tại giúp xác định điều gì đang được quản lý; log runtime cho biết điều gì thực sự nhận lưu lượng.

Không nên dùng archive làm nguồn duy nhất để xác nhận một endpoint đã bị xóa, một chức năng không còn tồn tại hoặc một hệ thống không còn thuộc phạm vi. Kết luận đó cần được đối chiếu với chủ sở hữu và dữ liệu hiện tại.

## 3. Xác định phạm vi và điều kiện cho phép

Trước khi truy vấn, ghi rõ đối tượng được phép rà soát. Việc một tên miền có thể tìm thấy trên Internet không tự động chứng minh người đánh giá có quyền kiểm thử hệ thống liên quan.

### 3.1. Xác định tài sản mục tiêu

Phạm vi có thể bao gồm:

- Tên miền gốc được tổ chức sở hữu.
- Subdomain đã được xác nhận thuộc ứng dụng.
- Hostname của API, tài liệu hoặc cổng người dùng.
- Tên miền cũ vẫn thuộc quyền quản lý của tổ chức.
- Tên miền hoặc hostname của môi trường staging nếu được cho phép.
- Các hostname liên quan được chủ sở hữu xác nhận trong văn bản phạm vi.

Với mỗi mục tiêu, ghi nhận tên chuẩn, chủ sở hữu, ứng dụng liên quan, môi trường và nguồn xác minh quyền kiểm soát. Nếu một hostname chuyển sang nhà cung cấp hoặc chủ sở hữu khác, cần xác minh quyền rà soát trước khi tiếp tục.

### 3.2. Ghi rõ phần bao gồm và loại trừ

Một phạm vi kiểm tra nên chỉ ra:

| Thành phần | Nội dung cần xác định |
|---|---|
| Domain | Tên miền gốc và hostname cụ thể được phép tìm kiếm |
| Subdomain | Có bao gồm subdomain lịch sử, wildcard hoặc hostname cũ không? |
| Thời gian | Khoảng thời gian archive cần xem xét |
| Nguồn | Dịch vụ archive hoặc dữ liệu nội bộ được phép sử dụng |
| Phương pháp | Truy vấn chỉ đọc, tải snapshot có chọn lọc hay xác minh URL hiện tại |
| Giới hạn | Số truy vấn, tần suất, dung lượng và thời gian thực hiện |
| Dữ liệu | Quy tắc xử lý thông tin cá nhân, secret và tài liệu nhạy cảm |
| Ngoại lệ | Domain bên thứ ba, hệ thống không thuộc quyền quản lý và loại nội dung bị loại trừ |
| Đầu mối | Chủ sở hữu, người phê duyệt và liên hệ khi phát hiện dữ liệu nhạy cảm |

Nếu phạm vi chỉ cho phép thu thập URL từ archive, không mở rộng sang truy cập trực tiếp endpoint hiện tại. Nếu cần xác minh hiện trạng, phải có bước và giới hạn tương ứng trong phạm vi được phê duyệt.

### 3.3. Tôn trọng ranh giới bên thứ ba

Một ứng dụng có thể nhúng script, hình ảnh, font hoặc API từ nhà cung cấp khác. URL của những tài nguyên này có thể xuất hiện trong snapshot nhưng không vì thế trở thành tài sản thuộc tổ chức. Ghi nhận chúng là dependency hoặc tham chiếu bên ngoài, rồi xác minh chủ sở hữu trước khi đưa vào danh sách kiểm tra trực tiếp.

Không thử đăng nhập, gửi dữ liệu, thay đổi trạng thái hoặc chạy kiểm thử trên endpoint của bên thứ ba nếu chưa có sự cho phép riêng.

## 4. Nguồn dữ liệu archive

### 4.1. Internet Archive Wayback Machine

Wayback Machine lưu các bản chụp trang web theo thời gian. Có thể tìm kiếm theo URL hoặc dùng chỉ mục CDX để thu thập metadata về các URL đã được ghi nhận.

Một bản ghi CDX thường có các trường:

| Trường | Ý nghĩa |
|---|---|
| original | URL ban đầu được crawler ghi nhận |
| timestamp | Thời điểm snapshot được tạo |
| statuscode | Mã phản hồi được ghi lại |
| mimetype | Loại nội dung |
| digest | Fingerprint nội dung trong hệ thống archive |
| length | Kích thước bản ghi hoặc nội dung theo định dạng nguồn |

Các trường có thể khác nhau theo nguồn, truy vấn và định dạng trả về. Không giả định mọi bản ghi đều có đầy đủ metadata.

### 4.2. Common Crawl

Common Crawl cung cấp các tập dữ liệu crawl web và chỉ mục có thể dùng để tìm URL lịch sử. Dữ liệu được tổ chức theo từng đợt crawl; kết quả phụ thuộc thời gian thu thập, phạm vi crawler và chính sách của tập dữ liệu.

Khi dùng Common Crawl:

- Ghi lại tên hoặc mã của crawl index.
- Lưu thời điểm crawl và nguồn chỉ mục.
- Phân biệt URL được lập chỉ mục với nội dung snapshot có thể truy xuất.
- Không xem một lần không tìm thấy là bằng chứng URL chưa từng tồn tại.
- Tuân thủ điều kiện sử dụng và giới hạn truy vấn của dịch vụ.

### 4.3. Nguồn lịch sử nội bộ

Ngoài archive công khai, tổ chức có thể có:

- Báo cáo attack surface từ các đợt đánh giá trước.
- Log crawler và hệ thống kiểm kê URL.
- Tài liệu API hoặc sơ đồ route cũ.
- Kết quả kiểm thử bảo mật đã được phê duyệt.
- Snapshot cấu hình reverse proxy, gateway hoặc CDN.
- Ticket thay đổi và lịch sử phát hành.

Nguồn nội bộ cần được phân loại theo độ tin cậy, quyền truy cập và thời điểm tạo. Không trộn dữ liệu nội bộ nhạy cảm vào kho kết quả dùng chung nếu chưa được phép.

## 5. Thu thập URL từ archive

Quy trình thu thập nên bắt đầu bằng truy vấn hẹp cho tên miền đã được phê duyệt, sau đó mở rộng có kiểm soát khi cần. Mục tiêu là thu được danh sách ứng viên có nguồn gốc rõ ràng, không phải tạo càng nhiều URL càng tốt.

### 5.1. Truy vấn CDX theo domain

Ví dụ truy vấn chỉ đọc cho một domain minh họa:

~~~bash
curl -G 'https://web.archive.org/cdx/search/cdx' \
  --data-urlencode 'url=example.org/*' \
  --data-urlencode 'output=json' \
  --data-urlencode 'fl=original,timestamp,statuscode,mimetype,digest,length' \
  --data-urlencode 'filter=statuscode:200' \
  --data-urlencode 'collapse=urlkey'
~~~

Trong ví dụ:

- Thay example.org bằng domain đã được cho phép.
- Trường fl yêu cầu các metadata cần thiết cho rà soát.
- Bộ lọc statuscode:200 chỉ lấy bản ghi có mã phản hồi 200 theo dữ liệu archive; không chứng minh URL hiện vẫn trả về 200.
- collapse=urlkey giúp giảm các bản ghi lặp theo khóa URL trong kết quả phù hợp.
- Truy vấn có thể cần phân trang hoặc giới hạn thời gian tùy quy mô dữ liệu.

Không nên dùng truy vấn domain rộng trên các tên miền không nằm trong phạm vi. Nếu nguồn hỗ trợ lọc theo thời gian, loại nội dung hoặc hostname, hãy sử dụng các bộ lọc phù hợp để giảm dữ liệu không liên quan.

### 5.2. Tìm theo hostname

Khi cần bao gồm subdomain, xác định rõ cách truy vấn của nguồn. Một số dịch vụ hỗ trợ tìm kiếm theo domain và subdomain; một số chỉ khớp hostname chính xác hoặc cần wildcard. Kiểm tra cú pháp của nguồn trước khi kết luận phạm vi kết quả.

Ghi nhận riêng:

- Domain gốc.
- Subdomain hiện được xác nhận.
- Hostname lịch sử chưa rõ chủ sở hữu.
- Hostname của nhà cung cấp hoặc nền tảng bên ngoài.

Không tự động thêm mọi hostname xuất hiện trong archive vào phạm vi trực tiếp.

### 5.3. Lưu nguồn và thời điểm

Mỗi tập kết quả cần có metadata của lần thu thập:

- Người hoặc quy trình thực hiện.
- Domain và điều kiện truy vấn.
- Nguồn archive.
- Thời điểm truy vấn.
- Khoảng thời gian snapshot được yêu cầu.
- Bộ lọc và cách phân trang.
- Số bản ghi nhận được.
- Lỗi, giới hạn hoặc kết quả không đầy đủ.

Lưu dữ liệu thô ở dạng chỉ đọc hoặc có kiểm soát phiên bản để có thể tái tạo quá trình phân tích. Không chỉnh sửa bản ghi gốc khi chuẩn hóa; lưu kết quả chuẩn hóa trong trường hoặc tập dữ liệu riêng.

## 6. Chuẩn hóa và khử trùng lặp URL

Dữ liệu archive thường có nhiều biểu diễn của cùng một URL. Chuẩn hóa giúp so sánh và nhóm kết quả, nhưng cần bảo toàn URL gốc vì thay đổi nhỏ có thể làm thay đổi ý nghĩa của request.

### 6.1. Các bước chuẩn hóa

Có thể tạo một khóa chuẩn hóa để so sánh:

1. Loại bỏ khoảng trắng thừa quanh bản ghi.
2. Tách scheme, hostname, port, path, query và fragment.
3. Chuẩn hóa hostname về dạng chữ thường và xử lý IDNA nhất quán.
4. Loại bỏ port mặc định nếu không làm mất ý nghĩa nguồn.
5. Loại bỏ fragment khi so sánh request tới server vì fragment thường chỉ được xử lý phía client.
6. Chuẩn hóa cách biểu diễn ký tự percent-encoding một cách thận trọng.
7. Giữ nguyên path và query gốc trong trường raw_url.
8. Ghi riêng normalized_url và lý do của từng phép biến đổi.

Không tự động đổi chữ hoa thành chữ thường trong path. Máy chủ có thể phân biệt /Admin với /admin. Không xóa dấu gạch chéo cuối, không giải mã hoặc mã hóa lại toàn bộ query, và không sắp xếp tham số nếu chưa biết hệ thống có coi thứ tự là có ý nghĩa hay không.

### 6.2. Khử trùng lặp

Nên thực hiện nhiều mức khử trùng lặp:

- **Trùng chính xác:** raw URL giống nhau hoàn toàn.
- **Trùng theo khóa URL:** cùng URL theo quy tắc của nguồn archive.
- **Trùng nội dung:** các snapshot có cùng digest.
- **Trùng route:** cùng hostname và path nhưng khác query hoặc thời điểm.

Không gộp các URL khác tham số thành một URL duy nhất. Tham số có thể biểu diễn chức năng hoặc đối tượng khác nhau. Giữ danh sách tham số và các biến thể trong tập dữ liệu liên kết.

### 6.3. Ví dụ dữ liệu sau chuẩn hóa

| Raw URL | Host | Path | Query keys | Ghi chú |
|---|---|---|---|---|
| https://example.org/docs?lang=vi | example.org | /docs | lang | Trang tài liệu |
| https://example.org/api/v1/orders?id=123 | example.org | /api/v1/orders | id | URL có tham số định danh |
| https://old.example.org/login | old.example.org | /login | — | Hostname lịch sử |
| https://example.org/assets/app.js?v=4 | example.org | /assets/app.js | v | Tài nguyên tĩnh |

Các URL trên chỉ là ví dụ minh họa. Không dùng giá trị tham số trong ví dụ làm bằng chứng về dữ liệu thực tế.

## 7. Phân loại endpoint và chức năng

Sau khi chuẩn hóa, phân loại URL để xác định loại tài sản và câu hỏi cần đặt ra. Không suy ra lỗ hổng chỉ từ tên path.

| Nhóm | Dấu hiệu thường gặp | Câu hỏi rà soát |
|---|---|---|
| Trang công khai | Trang nội dung, trang sản phẩm, tài liệu | Có thuộc ứng dụng hiện tại không? |
| Xác thực và tài khoản | Login, logout, callback, reset, profile | Luồng xác thực cũ có còn được dùng không? |
| API | Version, resource, endpoint dữ liệu | API có tài liệu và owner không? |
| Quản trị | Portal, console, management route | Có còn hoạt động và được bảo vệ đúng không? |
| Debug và vận hành | Health, metrics, status, diagnostics | Có lộ thông tin vận hành hoặc chỉ dành nội bộ không? |
| Upload và import | Upload, attachment, import, media | Có kiểm soát loại tệp và quyền truy cập không? |
| Export và báo cáo | Export, download, report | Có thể lộ dữ liệu hoặc bản xuất cũ không? |
| Tìm kiếm và truy vấn | Search, filter, query, lookup | Tham số có thể truy cập dữ liệu vượt phạm vi không? |
| Webhook và tích hợp | Callback, webhook, notify | Nguồn gửi và chữ ký có được xác minh không? |
| Tài nguyên tĩnh | JS, CSS, image, font, source map | Có metadata hoặc tài liệu nội bộ bị công bố không? |
| Tệp cấu hình và backup | Manifest, backup, archive, config | Có nguy cơ lộ dữ liệu hoặc bí mật không? |
| Endpoint cũ | Legacy route, API version cũ, hostname cũ | Có phụ thuộc còn hoạt động hoặc route thay thế không? |

Tên đường dẫn chỉ là tín hiệu để phân loại. Ví dụ, path có từ admin không chứng minh trang đó là bảng quản trị; path có từ debug không chứng minh endpoint đang lộ thông tin. Cần kiểm tra ngữ cảnh và nguồn bằng chứng.

### 7.1. Nhóm theo chức năng

Có thể nhóm URL theo:

- Hostname và ứng dụng.
- Path prefix hoặc route.
- Phiên bản API.
- Loại nội dung.
- Nhóm nghiệp vụ.
- Môi trường.
- Thời gian xuất hiện lần đầu và lần cuối trong archive.

Việc nhóm giúp phát hiện các route cũ cùng thuộc một chức năng, nhưng cần giữ lại URL cụ thể để chủ sở hữu xác minh.

## 8. Phân tích tham số URL

Tham số giúp hiểu cách một endpoint nhận dữ liệu và xác định đối tượng. Archive có thể ghi lại tên tham số, nhưng giá trị trong URL đôi khi chứa thông tin cá nhân, token hoặc dữ liệu nhạy cảm.

### 8.1. Lập danh sách tên tham số

Ghi nhận tên tham số theo endpoint và thời điểm. Ví dụ các nhóm thường gặp:

| Nhóm tham số | Ví dụ tên | Ý nghĩa cần xem xét |
|---|---|---|
| Định danh đối tượng | id, user, account, order | Chọn đối tượng hoặc bản ghi |
| Điều hướng | next, return, redirect, callback | Chuyển hướng sau thao tác |
| Tìm kiếm | q, query, filter, sort | Điều kiện tìm hoặc lọc dữ liệu |
| Tệp | file, path, name, download | Chọn hoặc tải tài nguyên |
| Phân trang | page, offset, limit, cursor | Điều khiển tập kết quả |
| Ngôn ngữ và giao diện | lang, locale, theme | Thay đổi cách hiển thị |
| Phiên hoặc xác thực | token, code, state, session | Có thể chứa dữ liệu xác thực hoặc trạng thái |
| Tích hợp | signature, event, source | Xử lý thông điệp từ hệ thống khác |

Tên tham số chỉ là gợi ý. Cần đối chiếu tài liệu API, mã nguồn hoặc owner để hiểu đúng chức năng.

### 8.2. Bảo vệ giá trị nhạy cảm

Không sao chép giá trị token, code, session, email, số điện thoại hoặc định danh cá nhân vào báo cáo. Nếu phát hiện giá trị có vẻ nhạy cảm:

- Che giá trị và chỉ giữ tên tham số cùng vị trí.
- Không thử dùng token hoặc mã xác thực.
- Không mở rộng truy cập vào dữ liệu được tham chiếu.
- Ghi nhận nguồn, thời điểm và loại dữ liệu ở mức tối thiểu.
- Báo chủ sở hữu hoặc đầu mối an ninh theo quy trình xử lý dữ liệu nhạy cảm.

URL lịch sử có thể chứa reset token hoặc liên kết chia sẻ đã hết hạn. Dù vậy, không nên giả định giá trị đã vô hại; cần coi là dữ liệu nhạy cảm cho đến khi được xác minh.

### 8.3. Không suy luận lỗ hổng chỉ từ tham số

Một URL có tham số id không chứng minh có lỗi phân quyền đối tượng. Tham số redirect không chứng minh có open redirect. Tham số file hoặc path không chứng minh có path traversal. Các tên này chỉ giúp tạo giả thuyết cần kiểm tra bằng tài liệu, mã nguồn hoặc thử nghiệm được cho phép.

Không thêm payload, thử truy cập đối tượng khác hoặc thay đổi giá trị để kiểm tra trên hệ thống thật nếu phạm vi chưa cho phép.

## 9. Phân tích thời gian và lịch sử thay đổi

Mốc thời gian giúp hiểu một URL xuất hiện trong giai đoạn nào và có thể liên quan tới phiên bản ứng dụng nào. Không coi thời điểm archive là ngày endpoint được tạo hoặc xóa chính xác; đó là thời điểm crawler ghi nhận snapshot.

Với mỗi URL, có thể lưu:

- Snapshot đầu tiên tìm thấy.
- Snapshot gần nhất tìm thấy.
- Số lần được ghi nhận.
- Các giai đoạn có thay đổi nội dung.
- Các status code được archive ghi lại.
- Thay đổi hostname, path, query hoặc MIME type.
- Digest hoặc fingerprint theo snapshot.

Các câu hỏi hữu ích:

- URL xuất hiện lần đầu trong giai đoạn phát hành nào?
- Có thay đổi từ API v1 sang v2 không?
- Hostname cũ có được chuyển hướng sang hostname mới không?
- Một trang quản trị từng xuất hiện rồi biến mất ở thời điểm nào?
- Có tài liệu hoặc JavaScript cũ tham chiếu endpoint không còn được quảng bá?
- Một URL có xuất hiện lại sau thời gian dài không?

Khi so sánh snapshot, phân biệt thay đổi nội dung thực với thay đổi do banner, quảng cáo, timestamp hoặc nội dung cá nhân hóa. Digest khác nhau không nhất thiết có nghĩa là logic endpoint đã thay đổi.

## 10. Đánh giá độ tin cậy của phát hiện

Không phải bản ghi archive nào cũng có chất lượng như nhau. Đánh giá độ tin cậy giúp tránh biến một URL lỗi hoặc URL của bên thứ ba thành phát hiện bảo mật.

Các yếu tố:

1. **Nguồn:** archive có uy tín và truy vấn có thể tái tạo không?
2. **Thời gian:** snapshot có timestamp rõ ràng và phù hợp mục tiêu không?
3. **Hostname:** domain có được xác nhận thuộc tổ chức tại thời điểm đánh giá không?
4. **Mã phản hồi:** status code có đáng tin cậy và phù hợp với loại nội dung không?
5. **Loại nội dung:** MIME type có phù hợp với endpoint được suy luận không?
6. **Tính nhất quán:** URL có xuất hiện ở nhiều snapshot hoặc nguồn độc lập không?
7. **Liên hệ với ứng dụng:** có tài liệu, asset inventory hoặc owner xác nhận không?
8. **Xác minh hiện tại:** có bằng chứng hiện trạng được thu thập trong phạm vi cho phép không?

Có thể dùng mức tin cậy định tính:

| Mức | Điều kiện tham khảo |
|---|---|
| Cao | URL rõ ràng, hostname được xác nhận, nhiều bằng chứng nhất quán và hiện trạng được xác minh |
| Trung bình | Có snapshot đáng tin cậy nhưng thiếu xác nhận owner hoặc chưa xác minh hiện trạng |
| Thấp | Một bản ghi đơn lẻ, hostname chưa rõ, metadata thiếu hoặc có khả năng là URL bên thứ ba |

Ghi rõ điều gì đã được quan sát và điều gì mới là giả thuyết. Ví dụ, "archive ghi nhận endpoint /api/v1/orders vào tháng 4" là sự kiện; "endpoint này vẫn mở trong production" chỉ được khẳng định khi có bằng chứng hiện tại.

## 11. Xác minh URL hiện tại một cách an toàn

Sau khi thu thập và phân loại, một số URL cần được xác minh hiện trạng. Bước này phải nằm trong phạm vi cho phép và sử dụng phương pháp có tác động thấp.

### 11.1. Ưu tiên xác minh từ nguồn nội bộ

Trước khi gửi request tới hệ thống đang chạy, đối chiếu:

- DNS và certificate inventory.
- API gateway và reverse proxy configuration.
- Route trong source code hoặc API specification.
- Cloud asset inventory và load balancer.
- Release history và tài liệu kiến trúc.
- Log truy cập đã được thu thập hợp lệ.
- Chủ sở hữu ứng dụng hoặc đội vận hành.

Nguồn nội bộ có thể xác nhận endpoint còn được cấu hình mà không cần gửi request trực tiếp.

### 11.2. Nếu được phép gửi request

Khi phạm vi cho phép kiểm tra trực tiếp:

- Dùng hostname và URL đã được xác nhận trong phạm vi.
- Ưu tiên request không gây thay đổi trạng thái.
- Giới hạn tần suất, thời gian và số lượng URL.
- Không gửi dữ liệu cá nhân, token hoặc payload thử nghiệm.
- Không thử đăng nhập hoặc vượt qua xác thực.
- Không gọi hành động tạo, sửa, xóa, upload hoặc gửi giao dịch.
- Không tự động theo redirect sang domain ngoài phạm vi.
- Dừng khi có dấu hiệu gây tải, lỗi hoặc tác động không mong muốn.
- Ghi lại thời điểm, phương pháp, response metadata và giới hạn xác minh.

HEAD request có thể hữu ích nhưng không phải máy chủ nào cũng hỗ trợ hoặc xử lý giống GET. Một phản hồi 404 không chứng minh tài nguyên không tồn tại trong mọi trường hợp; gateway có thể che giấu route hoặc trả phản hồi chung. Một phản hồi 200 cũng không chứng minh chức năng được phép truy cập hoặc endpoint có lỗ hổng.

### 11.3. Phân biệt snapshot với hiện trạng

Một snapshot có thể chứa nội dung nhạy cảm không còn được công bố. Không dùng bản chụp lịch sử để suy ra dữ liệu hiện tại hoặc để truy cập vào tài khoản, tệp và chức năng của người khác. Nếu archive lưu dữ liệu cá nhân hoặc secret, áp dụng quy trình bảo vệ dữ liệu và báo cáo phù hợp.

## 12. Ưu tiên phát hiện và chuyển giao xử lý

Mục đích của archive review là tạo ra các phát hiện có thể hành động. Ưu tiên dựa trên tác động tiềm tàng, khả năng hiện diện hiện tại, độ nhạy cảm và độ tin cậy của bằng chứng.

Các yếu tố đánh giá:

| Yếu tố | Câu hỏi |
|---|---|
| Mức nhạy cảm | URL liên quan tới quản trị, xác thực, dữ liệu hoặc vận hành không? |
| Khả năng hiện diện | Có bằng chứng endpoint hoặc cấu hình còn tồn tại không? |
| Mức phơi lộ | Tài nguyên từng công khai hay chỉ được tham chiếu từ tài liệu? |
| Quyền cần thiết | Endpoint yêu cầu xác thực, vai trò hoặc điều kiện nào? |
| Tác động | Nếu chức năng còn tồn tại và thiếu kiểm soát, ảnh hưởng có thể là gì? |
| Tuổi dữ liệu | Snapshot cũ đến mức nào và có thể đã bị thay thế không? |
| Độ tin cậy | Có bao nhiêu nguồn và bằng chứng độc lập hỗ trợ? |
| Owner | Có nhóm chịu trách nhiệm xác minh và xử lý không? |

Ví dụ cách ưu tiên:

- **Ưu tiên cao để xác minh:** URL lịch sử liên quan đến quản trị hoặc dữ liệu nhạy cảm, hostname thuộc tổ chức và có dấu hiệu hiện diện hiện tại.
- **Ưu tiên trung bình:** API phiên bản cũ hoặc chức năng upload/export từng được công bố nhưng chưa rõ trạng thái.
- **Ưu tiên thấp:** tài nguyên tĩnh cũ, URL trùng lặp hoặc hostname bên thứ ba đã được xác nhận không thuộc phạm vi.

Đây là thứ tự rà soát, không phải kết luận rằng có lỗ hổng. Chủ sở hữu cần xác nhận trạng thái, mục đích và biện pháp bảo vệ trước khi phát hành phát hiện cuối cùng.

## 13. Lưu bằng chứng và lập báo cáo

Một phát hiện cần cho phép người khác tái tạo quá trình tìm kiếm mà không phải lưu trữ hoặc chia sẻ dữ liệu nhạy cảm không cần thiết.

### 13.1. Trường dữ liệu cho một phát hiện

| Trường | Nội dung |
|---|---|
| Finding ID | Mã phát hiện duy nhất |
| Scope ID | Mã phạm vi đã phê duyệt |
| Original URL | URL gốc, đã che giá trị nhạy cảm nếu cần |
| Normalized URL | URL dùng để nhóm và so sánh |
| Hostname owner | Chủ sở hữu hoặc trạng thái chưa xác minh |
| Archive source | Dịch vụ và chỉ mục nguồn |
| Snapshot timestamp | Thời điểm archive ghi nhận |
| Status / MIME | Metadata của snapshot |
| Classification | Loại endpoint hoặc chức năng |
| Parameter names | Tên tham số, không lưu giá trị nhạy cảm |
| Current verification | Chưa kiểm tra, xác nhận hiện diện, không tìm thấy hoặc chưa rõ |
| Evidence reference | Tham chiếu tới bản ghi hoặc snapshot được phép lưu |
| Confidence | Cao, trung bình hoặc thấp |
| Potential impact | Tác động nếu URL còn tồn tại và có kiểm soát yếu |
| Owner | Nhóm nhận xử lý |
| Recommendation | Bước xác minh hoặc khắc phục đề xuất |
| Review date | Ngày rà soát và trạng thái xử lý |

### 13.2. Bảo toàn bằng chứng

- Giữ truy vấn, metadata và thời điểm truy xuất.
- Lưu URL gốc ở vùng có quyền truy cập phù hợp.
- Che token, mã xác thực và dữ liệu cá nhân trong báo cáo.
- Ghi rõ snapshot có được tải về hay chỉ xem metadata.
- Dùng hash hoặc digest để xác nhận tệp bằng chứng không bị thay đổi khi cần.
- Hạn chế số người có thể xem snapshot chứa dữ liệu nhạy cảm.
- Tuân thủ chính sách lưu giữ và xóa dữ liệu.
- Không phát tán URL có chứa secret qua ticket hoặc chat thông thường.

Báo cáo nên tách ba phần: dữ liệu archive quan sát được, kết quả xác minh hiện tại và nhận định rủi ro. Cách trình bày này giúp đội vận hành không nhầm một URL lịch sử với sự cố đang diễn ra.

## 14. Ví dụ: phát hiện endpoint API cũ

Giả sử đội bảo mật được phép rà soát domain của cổng khách hàng. Truy vấn archive ghi nhận nhiều snapshot của một endpoint API phiên bản cũ. URL từng xuất hiện trong JavaScript công khai và tài liệu tích hợp.

Quy trình xử lý:

1. Ghi lại URL, snapshot timestamp, status code và MIME type từ archive.
2. Chuẩn hóa hostname và path, giữ nguyên URL gốc trong vùng bằng chứng.
3. Nhóm endpoint theo phiên bản API và thời điểm xuất hiện.
4. Kiểm tra tài liệu nội bộ và lịch sử phát hành để tìm owner.
5. Đối chiếu API gateway, route trong mã nguồn và log hiện tại.
6. Nếu phạm vi cho phép, xác minh bằng request không gây thay đổi và giới hạn tần suất.
7. Xác định endpoint đã bị loại bỏ, còn được dùng bởi client cũ hay vẫn được công bố.
8. Nếu còn tồn tại, chủ sở hữu đánh giá xác thực, phân quyền, logging và kế hoạch deprecation.
9. Cập nhật danh mục endpoint, bằng chứng và trạng thái xử lý.

Sơ đồ quy trình:

~~~mermaid
flowchart TD
    A[Phạm vi được phê duyệt] --> B[Truy vấn nguồn archive]
    B --> C[Thu thập URL và metadata]
    C --> D[Chuẩn hóa và khử trùng lặp]
    D --> E[Phân loại endpoint và tham số]
    E --> F[Đánh giá độ tin cậy và độ nhạy cảm]
    F --> G[Đối chiếu inventory và owner]
    G --> H{Có cần xác minh hiện tại?}
    H -->|Không| I[Ghi nhận phát hiện lịch sử]
    H -->|Có và được phép| J[Xác minh an toàn, giới hạn]
    J --> K[Đánh giá tác động và ưu tiên]
    I --> L[Báo cáo và cập nhật bản đồ]
    K --> L
~~~

Ví dụ này không khẳng định endpoint cũ có lỗ hổng. Kết quả cần mô tả rõ URL đã được archive ghi nhận, bằng chứng hiện trạng và quyết định của owner.

## 15. Theo dõi thay đổi qua nhiều lần rà soát

Archive review có thể được lặp lại theo chu kỳ hoặc sau các thay đổi lớn. So sánh kết quả giúp nhận diện route mới, hostname mới, API cũ biến mất hoặc chức năng xuất hiện trở lại.

Khi so sánh hai lần rà soát:

- Giữ nguyên phạm vi và bộ lọc để so sánh có ý nghĩa.
- Ghi lại nguồn archive và khoảng thời gian crawl.
- Phân biệt URL mới được archive ghi nhận với endpoint mới được triển khai.
- Đối chiếu hostname và route với inventory hiện tại.
- Nhóm thay đổi theo ứng dụng, owner và loại endpoint.
- Điều tra URL nhạy cảm mới xuất hiện hoặc URL cũ xuất hiện lại.
- Cập nhật trạng thái phát hiện và thời điểm owner xác minh.

Một URL lần đầu xuất hiện trong archive có thể chỉ là URL cũ vừa được crawler phát hiện. Không kết luận nó mới được triển khai nếu chưa có bằng chứng từ release hoặc cấu hình.

Các chỉ số theo dõi có thể gồm:

- Số URL lịch sử thu thập được trong phạm vi.
- Tỷ lệ URL đã chuẩn hóa và gắn loại.
- Số hostname chưa rõ owner.
- Số endpoint lịch sử đã được xác minh hiện trạng.
- Số URL nhạy cảm cần chủ sở hữu rà soát.
- Thời gian từ phát hiện đến khi owner xác nhận.
- Số endpoint cũ đã được deprecate hoặc loại bỏ có kiểm soát.
- Số phát hiện chưa xử lý qua các kỳ rà soát.

Không tối ưu chỉ số bằng cách loại bỏ URL khỏi báo cáo khi chưa hiểu trạng thái. Một phát hiện chưa xác minh cần giữ trạng thái chưa rõ và người chịu trách nhiệm.

## 16. Sai lầm thường gặp

**Coi mọi URL trong archive là endpoint đang hoạt động.** Archive ghi lại lịch sử. Xác minh trạng thái hiện tại trước khi báo cáo endpoint còn phơi lộ.

**Xem một lần không tìm thấy là bằng chứng không tồn tại.** Crawler có thể chưa thu thập URL hoặc nguồn archive không có snapshot. Đối chiếu thêm inventory và tài liệu.

**Truy vấn domain quá rộng.** Có thể thu được nhiều URL bên thứ ba hoặc hostname ngoài phạm vi. Giới hạn theo domain và xác nhận quyền sở hữu.

**Gộp URL chỉ vì cùng path.** Query, hostname, chữ hoa/thường và encoding có thể làm thay đổi ý nghĩa. Giữ URL gốc và quy tắc chuẩn hóa riêng.

**Lưu giá trị tham số nhạy cảm.** URL có thể chứa token, mã xác thực hoặc thông tin cá nhân. Chỉ giữ tên tham số và che giá trị.

**Tải hàng loạt snapshot không cần thiết.** Việc tải có thể thu thập dữ liệu cá nhân hoặc tài liệu nhạy cảm. Ưu tiên metadata, chỉ xem nội dung cần thiết và được phép.

**Tự động truy cập mọi URL tìm thấy.** URL có thể dẫn tới domain bên thứ ba hoặc chức năng thay đổi trạng thái. Xác minh owner và phạm vi trước khi gửi request.

**Theo redirect ra ngoài phạm vi.** Snapshot hoặc endpoint có thể chuyển hướng tới dịch vụ khác. Không tự động theo redirect nếu chưa xác nhận quyền.

**Suy luận lỗ hổng từ tên route hoặc tham số.** Từ ngữ như admin, debug, id hoặc redirect chỉ là tín hiệu. Cần bằng chứng cấu hình và xác minh được cho phép.

**Bỏ qua timestamp và nguồn.** Một URL không có thời điểm hoặc nguồn rõ ràng khó tái tạo và dễ bị hiểu sai. Lưu metadata truy vấn cùng phát hiện.

**Không chuyển phát hiện cho owner.** Danh sách URL không có người xử lý sẽ nhanh chóng lỗi thời. Gắn owner, hạn xác minh và trạng thái xử lý.

## 17. Checklist archive URL review

- [ ] Phạm vi domain, hostname và thời gian được phê duyệt.
- [ ] Các tên miền và hostname bên thứ ba được nhận diện riêng.
- [ ] Nguồn archive, truy vấn và thời điểm thu thập được ghi lại.
- [ ] Metadata snapshot được giữ cùng URL gốc.
- [ ] URL được chuẩn hóa mà không làm mất path hoặc query quan trọng.
- [ ] Bản ghi trùng lặp được xử lý có quy tắc.
- [ ] Endpoint được phân loại theo chức năng và mức nhạy cảm.
- [ ] Tên tham số được ghi nhận mà không lưu giá trị nhạy cảm.
- [ ] URL có dấu hiệu chứa token hoặc dữ liệu cá nhân được xử lý an toàn.
- [ ] Kết quả archive được phân biệt với hiện trạng đã xác minh.
- [ ] Việc truy cập trực tiếp chỉ diễn ra khi phạm vi cho phép.
- [ ] Request xác minh có giới hạn và không gây thay đổi trạng thái.
- [ ] Redirect và tài nguyên ngoài phạm vi được kiểm soát.
- [ ] Mỗi phát hiện có owner, độ tin cậy và khuyến nghị.
- [ ] Bằng chứng có nguồn, timestamp và quyền truy cập phù hợp.
- [ ] Kết quả được đối chiếu với inventory và cập nhật theo chu kỳ.

## 18. Đầu ra cần có

Một lần archive URL review có chất lượng nên tạo ra:

1. **Tuyên bố phạm vi:** domain, hostname, thời gian, nguồn và giới hạn được phê duyệt.
2. **Tập dữ liệu thô:** URL và metadata archive, có nguồn gốc và thời điểm truy vấn.
3. **Danh sách URL chuẩn hóa:** URL gốc, khóa chuẩn hóa, nhóm trùng lặp và biến thể.
4. **Danh mục endpoint:** loại chức năng, hostname, path, tham số và thời gian ghi nhận.
5. **Danh sách URL nhạy cảm:** mục cần owner xác minh, giá trị nhạy cảm đã được che.
6. **Bảng đối chiếu hiện trạng:** inventory, cấu hình, log hoặc kết quả xác minh an toàn.
7. **Danh sách phát hiện ưu tiên:** bằng chứng, độ tin cậy, tác động tiềm tàng và owner.
8. **Báo cáo giới hạn:** nguồn thiếu dữ liệu, hostname chưa rõ quyền sở hữu và URL chưa xác minh.
9. **Kế hoạch theo dõi:** lịch rà soát, cách so sánh kết quả và quy trình cập nhật.

Các đầu ra này giúp chuyển dữ liệu lịch sử thành thông tin hữu ích cho quản lý bề mặt tấn công. Khi một URL cũ được phát hiện, nhóm cần biết nó thuộc ứng dụng nào, ai chịu trách nhiệm, trạng thái hiện tại ra sao và bằng chứng nào hỗ trợ kết luận. Khi các câu trả lời được ghi nhận nhất quán, tổ chức có thể phát hiện tài sản bị bỏ quên, giảm endpoint không cần thiết và theo dõi thay đổi của bề mặt tấn công mà vẫn giữ hoạt động khám phá trong phạm vi được phép.

