# Thiết lập property, xác minh quyền sở hữu và quản lý truy cập

Google Search Console là công cụ giúp chủ sở hữu và đội ngũ vận hành theo dõi cách website xuất hiện trên Google Search, kiểm tra tình trạng kỹ thuật và phát hiện các vấn đề liên quan đến thu thập dữ liệu hoặc lập chỉ mục. Trước khi đọc báo cáo hiệu suất, gửi sitemap hay kiểm tra một URL, cần xác định đúng tài sản website cần quản lý, chứng minh quyền kiểm soát tài sản đó và cấp quyền phù hợp cho những người tham gia.

Trong Search Console, tài sản được quản lý gọi là property. Một property có thể đại diện cho toàn bộ domain, một subdomain, một giao thức hoặc một thư mục URL tùy loại property được chọn. Nếu phạm vi được khai báo quá hẹp, báo cáo có thể bỏ sót phiên bản www, HTTPS, subdomain hoặc thư mục ngôn ngữ. Nếu phạm vi quá rộng và quyền truy cập không được kiểm soát, người dùng có thể nhìn thấy dữ liệu hoặc thực hiện thao tác ngoài trách nhiệm của họ.

Bài học này hướng dẫn cách lựa chọn Domain property và URL-prefix property, thêm property, xác minh quyền sở hữu bằng DNS, HTML file, HTML tag, Google Analytics hoặc Google Tag Manager, quản lý owner và user, thu hồi quyền của người không còn phụ trách và bảo vệ token xác minh. Mục tiêu là thiết lập một cấu trúc Search Console đầy đủ, có thể duy trì lâu dài và phù hợp với kiến trúc website.

## 1. Search Console và property là gì?

Search Console là công cụ quản trị sự hiện diện của website trên Google Search. Công cụ cung cấp dữ liệu hiệu suất tìm kiếm và báo cáo về tình trạng thu thập dữ liệu, lập chỉ mục, trải nghiệm và một số tính năng tìm kiếm.

Property là đơn vị tài sản mà người dùng có thể chọn để xem dữ liệu hoặc quản lý trong Search Console. Với website, property được xác định bằng domain hoặc URL prefix.

Ví dụ, cùng một website có thể có:
- Domain property cho example.com.
- URL-prefix property cho https://www.example.com/.
- URL-prefix property cho https://www.example.com/vi/.
- URL-prefix property cho https://shop.example.com/.

Mỗi property có phạm vi URL và quyền quản lý riêng. Một người có thể có quyền trên nhiều property với vai trò khác nhau.

### 1.1. Property không phải tài khoản Google

Tài khoản Google xác định danh tính người đăng nhập. Property xác định website hoặc phần website mà người đó được phép quản lý.

Một tài khoản Google có thể:
- Tạo và xác minh nhiều property.
- Được người khác cấp quyền vào property.
- Là owner của một property và full user của property khác.
- Có quyền trên một property cha và được thừa hưởng quyền trên property con theo cấu trúc phù hợp.

Không nên tạo tài khoản Google dùng chung cho cả đội. Mỗi người cần dùng danh tính riêng để có thể kiểm soát, thay đổi và thu hồi quyền theo trách nhiệm.

### 1.2. Thêm property không làm website thay đổi thứ hạng

Thêm property vào Search Console chỉ cho phép theo dõi và quản lý dữ liệu của tài sản đó. Thao tác này không tự thay đổi nội dung website, không gửi trang vào chỉ mục và không trực tiếp làm tăng thứ hạng.

Dữ liệu của property bắt đầu được thu thập khi property được thêm vào tài khoản, nhưng thường cần một khoảng thời gian trước khi báo cáo có dữ liệu hiển thị. Xác minh quyền sở hữu là bước cần thiết để quản lý property; nó không phải một yếu tố xếp hạng.

### 1.3. Search Console không thay thế Analytics

Search Console tập trung vào cách người dùng tìm thấy và tương tác với website trên Google Search. Google Analytics tập trung vào hành vi trên website hoặc ứng dụng sau khi người dùng truy cập.

Ví dụ:
- Search Console ghi nhận lượt hiển thị, lượt nhấp và truy vấn tìm kiếm.
- Analytics ghi nhận phiên, sự kiện, hành động và chuyển đổi theo cấu hình đo lường.

Hai công cụ có phạm vi, cách xử lý dữ liệu và định nghĩa chỉ số khác nhau. Không nên kỳ vọng số click trong Search Console luôn bằng số session trong Analytics.

## 2. Hiểu hai loại website property

Search Console hỗ trợ hai loại website property chính: Domain property và URL-prefix property.

| Tiêu chí | Domain property | URL-prefix property |
|---|---|---|
| Phạm vi | Domain và các subdomain, giao thức, đường dẫn bên dưới | URL bắt đầu bằng prefix đã khai báo |
| Có phân biệt HTTP/HTTPS | Không | Có |
| Có bao gồm subdomain khác | Có | Không, trừ khi prefix cụ thể bao gồm đúng host đó |
| Có thể giới hạn theo thư mục | Không trực tiếp | Có |
| Xác minh | DNS record | Nhiều phương pháp |
| Phù hợp | Theo dõi tổng thể một domain | Theo dõi riêng host, giao thức hoặc thư mục |

Không có loại property nào tốt hơn trong mọi trường hợp. Cần chọn theo cấu trúc website và nhu cầu phân tích.

### 2.1. Domain property

Domain property bao gồm:
- Domain gốc.
- Các subdomain như www, shop, blog, support hoặc m.
- Các giao thức HTTP và HTTPS.
- Các đường dẫn thuộc domain và subdomain đó.

Ví dụ, property example.com bao gồm:
- http://example.com/
- https://example.com/
- https://www.example.com/
- https://shop.example.com/
- https://blog.example.com/
- https://shop.example.com/vi/san-pham/

Domain property tổng hợp dữ liệu của phạm vi này. Nó không tự tạo báo cáo riêng cho từng subdomain hoặc thư mục; muốn phân tích chi tiết có thể dùng bộ lọc hoặc tạo thêm URL-prefix property.

### 2.2. URL-prefix property

URL-prefix property bao gồm các URL bắt đầu bằng đúng prefix đã khai báo, bao gồm giao thức, hostname và path nếu có.

Ví dụ:
- https://www.example.com/ bao gồm các đường dẫn bên dưới host HTTPS www.
- https://www.example.com/vi/ bao gồm các URL dưới thư mục vi.
- https://shop.example.com/ bao gồm các URL trên host shop qua HTTPS.

Nếu property là https://www.example.com/ thì nó không tự bao gồm:
- http://www.example.com/
- https://example.com/
- https://shop.example.com/

Cần thêm property riêng nếu muốn theo dõi các prefix đó.

### 2.3. Ví dụ về phạm vi prefix

Property https://www.example.com/vi/ bao gồm:
- https://www.example.com/vi/
- https://www.example.com/vi/san-pham/
- https://www.example.com/vi/blog/bai-viet/

Nó không bao gồm:
- https://www.example.com/en/
- https://www.example.com/vietnam/
- https://example.com/vi/
- http://www.example.com/vi/

Hãy kiểm tra cả dấu gạch chéo cuối prefix và cách website định tuyến URL để tránh khai báo sai phạm vi.

## 3. Chọn loại property theo kiến trúc website

Trước khi thêm property, hãy lập danh sách domain, subdomain, giao thức và thư mục chính của website.

### 3.1. Website dùng một domain và nhiều subdomain

Ví dụ:
- www.example.com là website chính.
- shop.example.com là cửa hàng.
- blog.example.com là blog.
- help.example.com là trung tâm hỗ trợ.

Nếu cần báo cáo tổng thể, Domain property example.com là lựa chọn phù hợp. Có thể bổ sung URL-prefix property cho từng host khi cần báo cáo riêng.

### 3.2. Website dùng thư mục theo ngôn ngữ

Ví dụ:
- example.com/vi/
- example.com/en/
- example.com/ja/

Domain property cho example.com giúp nhìn tổng thể. URL-prefix property cho từng thư mục giúp nhóm báo cáo theo locale.

Property theo thư mục không thay thế hreflang, canonical hoặc kiến trúc đa ngôn ngữ. Đây chỉ là cách tổ chức phạm vi báo cáo trong Search Console.

### 3.3. Website dùng nhiều domain quốc gia

Ví dụ:
- example.vn
- example.sg
- example.de

Mỗi domain gốc là một Domain property riêng. Không thể dùng example.com để bao gồm example.vn hoặc example.de vì đây là các domain khác nhau.

Có thể quản lý tất cả property trong cùng một tài khoản Google, nhưng cần xác minh quyền trên từng domain.

### 3.4. Website có cả HTTP và HTTPS

Nếu dùng Domain property, cả hai giao thức được bao gồm trong cùng phạm vi. Nếu dùng URL-prefix property, phải khai báo đúng giao thức. Ví dụ https://example.com/ không bao gồm http://example.com/.

Nếu website đã chuyển hẳn sang HTTPS, hãy dùng URL prefix HTTPS cho phạm vi đang hoạt động. Có thể giữ property HTTP cũ để kiểm tra lịch sử hoặc theo dõi URL cũ trong giai đoạn migration khi cần.

### 3.5. Chọn cấu trúc quản lý tổng thể và chi tiết

Một cấu trúc thường hữu ích:
- Một Domain property cho domain chính.
- Các URL-prefix property cho subdomain hoặc thư mục cần báo cáo riêng.
- Các Domain property riêng cho domain quốc gia khác.

Không cần tạo property cho từng URL hoặc từng bài viết. Chỉ tạo property khi có nhu cầu theo dõi một phạm vi rõ ràng.

## 4. Lập kế hoạch property trước khi thêm

Một kế hoạch ngắn giúp tránh trùng lặp và thiếu phạm vi.

### 4.1. Kiểm kê tài sản

Ghi lại:
- Domain chính.
- Các domain quốc gia.
- Subdomain.
- Giao thức.
- Thư mục ngôn ngữ.
- Host mobile nếu có.
- Website staging hoặc môi trường nội bộ.
- Người sở hữu DNS và hosting.
- Người phụ trách Search Console.

Không đưa môi trường staging có dữ liệu nội bộ vào quy trình quản lý giống website công khai nếu không có lý do rõ ràng.

### 4.2. Xác định mục đích của từng property

Ví dụ:
- Tổng thể: xem dữ liệu của toàn bộ domain.
- Locale: xem hiệu suất thư mục /vi/ hoặc /en/.
- Commerce: theo dõi riêng shop.example.com.
- Migration: so sánh domain cũ và domain mới.
- Báo cáo đối tác: cấp quyền chỉ đọc hoặc quyền phù hợp cho agency.

### 4.3. Quy ước tên trong tài liệu nội bộ

Search Console hiển thị property theo URL hoặc domain. Đội ngũ có thể duy trì một bảng kiểm kê bên ngoài gồm:
- Property URL.
- Loại property.
- Phạm vi.
- Ngày thêm.
- Người xác minh.
- Phương pháp xác minh.
- Owner hiện tại.
- Mục đích.
- Nhóm báo cáo.
- Trạng thái hoạt động.

Bảng này là tài liệu vận hành nội bộ; không cần sửa tên hoặc metadata của property nếu giao diện không hỗ trợ.

## 5. Thêm property trong Search Console

Quy trình cơ bản:

1. Đăng nhập bằng tài khoản Google được phép quản lý website.
2. Mở Google Search Console.
3. Mở property selector.
4. Chọn Add property.
5. Chọn Website property.
6. Chọn Domain hoặc URL-prefix.
7. Nhập domain hoặc URL prefix chính xác.
8. Chọn phương pháp xác minh được giao diện đề xuất.
9. Thực hiện xác minh.
10. Kiểm tra property xuất hiện trong property selector.

Nếu đã được owner khác cấp quyền, không cần thêm và xác minh lại property. Chỉ cần chọn property trong danh sách.

### 5.1. Nhập Domain property

Với Domain property:
- Nhập domain gốc, ví dụ example.com.
- Không nhập http:// hoặc https://.
- Không thêm path như /vi/.
- Không dùng www như một phạm vi riêng; Domain property bao gồm www và non-www.

Nếu muốn theo dõi riêng shop.example.com, có thể tạo Domain property cho subdomain đó. Property này bao gồm subdomain shop và các subdomain con của nó, nhưng không bao gồm domain cha example.com.

### 5.2. Nhập URL-prefix property

Với URL-prefix:
- Nhập đầy đủ giao thức.
- Nhập hostname.
- Thêm path nếu cần giới hạn.
- Dùng dấu gạch chéo cuối để xác định prefix rõ ràng.
- Kiểm tra prefix có khớp URL thực tế hay không.

Ví dụ:
- https://www.example.com/
- https://www.example.com/vi/
- https://shop.example.com/

Không nhập một URL bài viết nếu mục tiêu là theo dõi toàn bộ website. Có thể dùng prefix ở cấp thư mục khi muốn báo cáo riêng cho một phần nội dung.

### 5.3. Property đã được thêm nhưng chưa xác minh

Search Console có thể lưu property ở trạng thái chưa xác minh để người dùng hoàn tất sau. Chọn property đó từ selector và tiếp tục quy trình xác minh.

Không nên tạo nhiều property giống nhau chỉ vì lần xác minh đầu tiên chưa thành công. Trước tiên hãy kiểm tra phạm vi và phương pháp đang dùng.

## 6. Xác minh quyền sở hữu có ý nghĩa gì?

Xác minh quyền sở hữu là quá trình chứng minh với Google rằng tài khoản có quyền kiểm soát website hoặc phạm vi website đang khai báo.

Owner có quyền cao nhất trong property:
- Xem dữ liệu.
- Quản lý người dùng.
- Thay đổi một số cài đặt.
- Sử dụng các công cụ và chức năng được cấp cho owner.

Google yêu cầu xác minh vì Search Console có dữ liệu tìm kiếm nhạy cảm và có một số công cụ có thể ảnh hưởng đến cách website xuất hiện trên Google Search.

### 6.1. Xác minh không đồng nghĩa sở hữu pháp lý domain

Xác minh bằng DNS, HTML file hoặc tag chứng minh khả năng kiểm soát một phương thức cụ thể tại thời điểm xác minh. Nó không thay thế hợp đồng mua domain, quyền sở hữu thương hiệu hoặc quyền pháp lý đối với website.

### 6.2. Một property có thể có nhiều verified owner

Nhiều người có thể xác minh cùng một property bằng token riêng. Không dùng token của người này thay cho người khác và không ghi đè token xác minh đang được sử dụng.

### 6.3. Xác minh được duy trì bằng token

Google kiểm tra định kỳ token xác minh. Nếu token bị xóa, đổi hoặc không còn hợp lệ, quyền xác minh có thể bị mất sau thời gian gia hạn mà Google áp dụng.

Vì vậy, sau khi xác minh thành công, cần giữ nguyên token và ghi lại nơi token được quản lý.

## 7. Xác minh Domain property bằng DNS

Domain property yêu cầu xác minh bằng DNS record, thường là TXT hoặc CNAME theo hướng dẫn trong wizard.

Phương pháp này chứng minh quyền kiểm soát cấu hình DNS của domain.

### 7.1. Điều kiện

Cần:
- Quyền đăng nhập hệ thống quản lý DNS.
- Xác định đúng nhà cung cấp DNS authoritative.
- Có quyền thêm hoặc sửa record.
- Có người phụ trách theo dõi việc xác minh.

Nhà đăng ký domain và nhà cung cấp DNS có thể là hai đơn vị khác nhau. Nếu không biết nơi quản lý DNS, hãy kiểm tra nameserver của domain trước.

### 7.2. Quy trình TXT record

1. Tạo Domain property trong Search Console.
2. Chọn phương pháp xác minh Domain name provider.
3. Sao chép giá trị TXT do Search Console cung cấp.
4. Đăng nhập hệ thống quản lý DNS authoritative.
5. Tạo TXT record theo đúng host/name và value mà nhà cung cấp yêu cầu.
6. Lưu thay đổi.
7. Chờ DNS cập nhật.
8. Quay lại Search Console và chọn Verify.

Record thường có giá trị dạng:

~~~text
google-site-verification=chuoi-xac-minh-do-google-cung-cap
~~~

Chuỗi trên chỉ là ví dụ minh họa. Luôn dùng giá trị do wizard cấp cho property và tài khoản đang xác minh.

### 7.3. Host/Name và TTL

Tùy nhà cung cấp DNS:
- Host có thể là @ hoặc để trống cho domain gốc.
- Value chứa chuỗi xác minh.
- TTL có thể giữ mặc định của nhà cung cấp.

Không tự điền host hoặc sửa value theo suy đoán. Giao diện DNS có thể dùng cách gọi khác nhau cho cùng một trường.

### 7.4. CNAME record

Một số cấu hình có thể yêu cầu CNAME. Khi đó Search Console cung cấp cả tên record và đích record. Nhập đúng hai giá trị theo wizard.

Không tự thay TXT bằng CNAME hoặc ngược lại nếu chưa xác định cấu hình và hướng dẫn của Google.

### 7.5. Chờ DNS propagation

Record có thể xuất hiện sau vài phút nhưng cũng có thể cần một khoảng thời gian dài hơn, tùy nhà cung cấp và cache DNS. Nếu xác minh chưa thành công:
- Kiểm tra record có ở đúng zone không.
- Kiểm tra host/name.
- Kiểm tra value.
- Kiểm tra loại record.
- Dùng công cụ DNS lookup để xem record công khai.
- Chờ propagation rồi thử lại.

Không xóa record ngay sau khi xác minh thành công. DNS token cần còn tồn tại để duy trì quyền xác minh.

## 8. Xác minh URL-prefix property bằng HTML file

HTML file upload là một phương pháp phổ biến cho URL-prefix property.

### 8.1. Điều kiện

Cần:
- Có quyền upload file lên vị trí được yêu cầu.
- File có thể truy cập công khai mà không cần đăng nhập.
- File được giữ nguyên tên và nội dung.
- Hệ thống không xóa file trong các lần deploy.

Phương pháp này không dùng cho Domain property.

### 8.2. Quy trình

1. Chọn URL-prefix property.
2. Chọn HTML file upload.
3. Tải file xác minh do Search Console tạo.
4. Upload file vào đúng vị trí được chỉ định, thường là root của host.
5. Mở URL file trong cửa sổ riêng tư.
6. Xác nhận file trả về đúng nội dung và không yêu cầu đăng nhập.
7. Quay lại Search Console và chọn Verify.

### 8.3. Lỗi thường gặp

- Upload sai thư mục.
- Đổi tên file.
- Sửa nội dung file.
- CDN hoặc firewall chặn file.
- Website redirect sang domain khác.
- File bị xóa trong lần deploy.
- URL file yêu cầu authentication.

Search Console không theo redirect sang domain khác khi kiểm tra HTML verification file. Vì vậy, URL file phải truy cập được ở đúng địa chỉ mà wizard chỉ định.

### 8.4. Duy trì token

Nếu xóa file xác minh, quyền xác minh của người dùng gắn với file đó có thể bị mất. Thêm file vào quy trình deploy hoặc tài liệu vận hành để tránh bị xóa ngoài ý muốn.

## 9. Xác minh URL-prefix property bằng HTML meta tag

HTML tag verification dùng một meta tag do Search Console cung cấp.

### 9.1. Điều kiện

Cần:
- Quyền sửa HTML của trang chủ công khai.
- Có thể thêm tag vào phần head.
- Trang chủ không yêu cầu đăng nhập.
- Tag tồn tại trong HTML được Google kiểm tra.

Phương pháp này không dùng cho Domain property.

### 9.2. Ví dụ vị trí tag

~~~html
<head>
  <title>Example website</title>
  <meta name="google-site-verification" content="CHUOI_XAC_MINH_DO_GOOGLE_CAP" />
</head>
~~~

Đây là ví dụ cấu trúc. Không tự tạo chuỗi xác minh; sao chép nguyên văn tag do Search Console cung cấp.

### 9.3. Quy trình

1. Chọn HTML tag trong wizard.
2. Sao chép tag.
3. Thêm tag vào phần head của trang chủ công khai.
4. Publish thay đổi.
5. Mở source của trang chủ và tìm google-site-verification.
6. Quay lại Search Console và chọn Verify.

### 9.4. Lỗi thường gặp

- Tag được đặt trong body.
- Tag xuất hiện trên bản staging nhưng không có trên production.
- CMS xóa tag khi render.
- Tag bị sửa nội dung.
- Tag đặt trên trang không phải trang chủ mà wizard kiểm tra.
- Trang chủ redirect đến trang khác nhưng tag không nằm trên trang đích được kiểm tra.

Không chỉ nhìn giao diện trình duyệt. Hãy kiểm tra HTML source của trang được phục vụ cho người dùng chưa đăng nhập.

## 10. Xác minh bằng Google Analytics

Search Console có thể dùng mã Google Analytics hiện có để xác minh URL-prefix property nếu tài khoản và mã đáp ứng điều kiện.

### 10.1. Điều kiện

- Đăng nhập Search Console bằng cùng Google Account có quyền phù hợp trong Analytics.
- Có quyền Edit đối với account Analytics liên quan theo yêu cầu hiện hành.
- Trang chủ công khai có snippet Analytics được hỗ trợ.
- Tracking code nằm trong phần head theo hướng dẫn.
- Mã không bị sửa hoặc thay thế.

Với Google Analytics 4, mã xác minh gắn với cấu hình stream tương ứng. Không nên áp dụng hướng dẫn cũ về Universal Analytics như thể còn là phương thức mặc định.

### 10.2. Quy trình

1. Kiểm tra website đang dùng mã Analytics nào.
2. Xác nhận tài khoản Google có quyền Edit trong Analytics.
3. Đăng nhập Search Console bằng tài khoản đó.
4. Chọn URL-prefix property.
5. Chọn Google Analytics.
6. Chọn Verify.
7. Nếu thất bại, kiểm tra snippet trên trang chủ và quyền tài khoản.

### 10.3. Lưu ý

Không cài thêm Analytics chỉ để xác minh nếu doanh nghiệp không có nhu cầu đo lường phù hợp. Chọn phương pháp đơn giản và bền vững hơn nếu quyền truy cập Analytics thay đổi thường xuyên.

## 11. Xác minh bằng Google Tag Manager

Google Tag Manager có thể được dùng để xác minh URL-prefix property khi container đã cài trên website và tài khoản có quyền phù hợp.

### 11.1. Điều kiện

- Container GTM đang hoạt động trên trang chủ.
- Tài khoản Google dùng trong Search Console có quyền Publish hoặc Admin trên container.
- Snippet GTM nằm đúng vị trí.
- Phần noscript được đặt ngay sau thẻ body mở theo hướng dẫn.
- Không sửa code do Google cung cấp.

Phương pháp này không dùng cho Domain property.

### 11.2. Quy trình

1. Kiểm tra container GTM đang cài trên production.
2. Xác nhận quyền Publish hoặc Admin.
3. Đăng nhập Search Console bằng cùng tài khoản.
4. Chọn URL-prefix property.
5. Chọn Google Tag Manager.
6. Chọn Verify.
7. Kiểm tra source nếu xác minh thất bại.

### 11.3. Không cấp quyền GTM quá rộng chỉ để xác minh

Quyền Publish hoặc Admin có thể cho phép thay đổi cách website tải thẻ và script. Nếu chỉ cần xác minh ownership, cân nhắc phương pháp khác hoặc quy trình phối hợp có kiểm soát.

## 12. Chọn phương pháp xác minh phù hợp

| Phương pháp | Property hỗ trợ | Quyền cần có | Điểm cần lưu ý |
|---|---|---|---|
| DNS TXT/CNAME | Domain và URL-prefix | Quản lý DNS | Phù hợp xác minh phạm vi domain; giữ record |
| HTML file | URL-prefix | Upload file | Không sửa file; không để deploy xóa |
| HTML meta tag | URL-prefix | Sửa HTML trang chủ | Tag ở head và trang công khai |
| Google Analytics | URL-prefix | Quyền Edit phù hợp trong GA | Dùng cùng Google Account |
| Google Tag Manager | URL-prefix | Publish hoặc Admin | Quyền GTM khá rộng |
| Google Sites/Blogger | Theo hỗ trợ nền tảng | Tài khoản quản lý nền tảng | Có thể xác minh tự động trong điều kiện phù hợp |

Không phải mọi phương pháp đều xuất hiện cho mọi property hoặc nền tảng. Wizard của Search Console sẽ hiển thị phương pháp được hỗ trợ tại thời điểm xác minh.

### 12.1. Khi nào nên dùng DNS?

Ưu tiên DNS khi:
- Có quyền quản lý domain.
- Cần theo dõi toàn bộ domain và subdomain.
- Muốn giảm phụ thuộc vào template hoặc CMS.
- Có quy trình quản lý DNS ổn định.

### 12.2. Khi nào dùng HTML file hoặc tag?

Có thể dùng khi:
- Chỉ cần URL-prefix property.
- Không có quyền DNS.
- Có quyền sửa website.
- Muốn xác minh một host hoặc thư mục cụ thể.

### 12.3. Khi nào dùng GA hoặc GTM?

Dùng khi:
- Hệ thống đã cài mã hợp lệ.
- Quyền tài khoản phù hợp.
- Có lý do vận hành để duy trì quyền này.
- Không cần thêm thành phần theo dõi chỉ để xác minh.

## 13. Duy trì xác minh và sử dụng nhiều phương pháp

Google kiểm tra định kỳ token xác minh. Nếu token không còn hợp lệ, owner có thể nhận thông báo và quyền có thể hết hiệu lực sau thời gian gia hạn.

### 13.1. Giữ token sau khi xác minh

- Giữ DNS record.
- Giữ HTML file.
- Giữ meta tag.
- Giữ snippet hoặc quyền cần thiết cho phương pháp đã chọn.
- Đưa token vào quy trình quản lý thay đổi.
- Không để deploy tự động xóa file hoặc tag.

### 13.2. Thêm phương pháp dự phòng

Có thể thêm nhiều phương pháp xác minh cho cùng property. Điều này hữu ích khi:
- Website thường xuyên đổi template.
- DNS do một nhóm khác quản lý.
- Một phương thức có thể bị gián đoạn.
- Cần có phương án dự phòng khi di chuyển CMS.

Thêm phương pháp dự phòng không có nghĩa cần cài mọi loại token. Chỉ chọn phương pháp có người chịu trách nhiệm và có thể duy trì.

### 13.3. Không ghi đè token của owner khác

Nhiều người có thể xác minh cùng property. Khi dùng HTML file, meta tag hoặc DNS, cần bảo đảm không xóa hoặc ghi đè token của người khác trong quá trình triển khai.

### 13.4. Khi token bị mất

Nếu Search Console báo mất xác minh:
1. Xác định phương pháp đã dùng.
2. Kiểm tra token còn trên website hoặc DNS không.
3. Kiểm tra lần deploy hoặc thay đổi gần nhất.
4. Khôi phục token nếu đúng người và đúng quyền.
5. Nếu không còn quyền kiểm soát token, thực hiện lại quy trình xác minh.
6. Kiểm tra owner và người dùng khác có còn quyền hay không.

## 14. Hiểu vai trò Owner, Full user và Restricted user

Search Console có các vai trò chính sau:

| Vai trò | Quyền tổng quát | Phù hợp với |
|---|---|---|
| Owner | Toàn quyền quản lý property, người dùng và cài đặt | Chủ sở hữu website, người chịu trách nhiệm cao nhất |
| Full user | Xem toàn bộ dữ liệu và thực hiện một số thao tác | SEO lead, chuyên viên kỹ thuật |
| Restricted user | Quyền xem giới hạn trên phần lớn báo cáo | Stakeholder cần theo dõi hiệu suất |
| Associate | Kết nối tài khoản hoặc dịch vụ khác theo loại liên kết | Tích hợp nền tảng, không phải user truy cập dashboard |

### 14.1. Owner

Owner có thể:
- Xem tất cả dữ liệu.
- Sử dụng các công cụ dành cho owner.
- Thêm hoặc xóa user.
- Thay đổi một số cài đặt property.
- Quản lý owner khác theo cơ chế xác minh.

Một property cần có ít nhất một verified owner để duy trì khả năng truy cập cho những người dùng khác. Nếu không còn verified owner, quyền của user và delegated owner có thể mất sau thời gian gia hạn.

### 14.2. Verified owner

Verified owner chứng minh quyền kiểm soát bằng token như:
- DNS record.
- HTML file.
- HTML meta tag.
- Google Analytics.
- Google Tag Manager.
- Phương thức khác được Search Console hỗ trợ.

Token gắn với người xác minh. Xóa token có thể làm mất quyền verified owner tương ứng.

### 14.3. Delegated owner

Delegated owner được một owner hiện tại cấp quyền owner trong Search Console mà không cần tự thêm token xác minh riêng.

Delegated owner có quyền owner tương tự verified owner trong property, nhưng nguồn quyền khác nhau. Có thể quản lý delegated owner trực tiếp trong Users and permissions.

### 14.4. Full user

Full user có thể xem toàn bộ dữ liệu và thực hiện một số thao tác được phép. Họ không có toàn quyền quản lý owner và user như owner.

Đây thường là lựa chọn phù hợp cho nhân viên SEO hoặc agency cần phân tích, gửi sitemap hoặc sử dụng các chức năng được cấp nhưng không cần quản lý danh sách người dùng.

### 14.5. Restricted user

Restricted user có quyền xem giới hạn trên phần lớn báo cáo. Vai trò này phù hợp với người chỉ cần xem hiệu suất hoặc theo dõi tình trạng website.

Không nên cấp owner chỉ vì một người cần xem báo cáo.

### 14.6. Associate không giống user

Associate là quan hệ giữa property và một tài khoản hoặc dịch vụ khác. Associate không nhất thiết đăng nhập và xem dữ liệu Search Console như owner hoặc user. Quyền và hành động phụ thuộc loại association.

Không thêm một người vào vai trò associate khi mục tiêu thực sự là cấp quyền xem dashboard.

## 15. Cấp quyền cho người dùng

Chỉ owner mới có thể quản lý quyền truy cập của người khác.

### 15.1. Quy trình thêm user

1. Chọn đúng property.
2. Mở Settings.
3. Chọn Users and permissions.
4. Chọn Add user.
5. Nhập địa chỉ Google Account.
6. Chọn Full hoặc Restricted theo trách nhiệm.
7. Lưu thay đổi.
8. Yêu cầu người nhận xác nhận có thể truy cập property.

Tên nút hoặc vị trí giao diện có thể thay đổi theo bản cập nhật. Hãy dùng đúng property trước khi cấp quyền.

### 15.2. Cấp quyền theo nguyên tắc tối thiểu

Ví dụ:
- SEO analyst: Full user nếu cần toàn bộ báo cáo và các thao tác được phép.
- Content writer: Restricted user nếu chỉ cần xem hiệu suất.
- Agency SEO: Full user hoặc Restricted user tùy phạm vi hợp đồng.
- Chủ doanh nghiệp: Owner hoặc Full user theo trách nhiệm thực tế.
- Developer quản lý xác minh và quyền: Owner khi thực sự cần.

Không cấp owner cho mọi thành viên đội SEO. Owner có thể thay đổi người dùng và cài đặt, nên cần giới hạn số người có quyền này.

### 15.3. Kiểm tra email trước khi cấp

Xác nhận:
- Đúng tài khoản Google của người nhận.
- Không nhầm email cá nhân với email công việc.
- Không nhập email nhóm nếu hệ thống không hỗ trợ.
- Người nhận cần quyền trên property nào.
- Vai trò được chọn có đúng phạm vi công việc.

Không chia sẻ mật khẩu owner qua email hoặc tin nhắn.

## 16. Thay đổi hoặc thu hồi quyền

Khi nhân viên, agency hoặc đối tác ngừng phụ trách, cần thu hồi quyền đúng thời điểm.

### 16.1. Thu hồi Full hoặc Restricted user

Owner có thể:
1. Mở Users and permissions.
2. Tìm user.
3. Mở menu quản lý bên cạnh user.
4. Chọn Remove access.
5. Xác nhận user không còn trong danh sách.

Nếu user chỉ có vai trò Full hoặc Restricted, thao tác này thường đủ để thu hồi quyền trong property.

### 16.2. Thay đổi quyền

Có thể đổi quyền của non-verified owner theo nhu cầu. Nếu user là verified owner, không thể đơn giản hạ vai trò như user thông thường; cần xử lý verified owner và token liên quan.

### 16.3. Rà soát định kỳ

Nên rà soát:
- Người đã rời công ty.
- Agency hết hợp đồng.
- Nhà cung cấp không còn vận hành.
- Tài khoản không nhận diện.
- Owner không còn vai trò thực tế.
- Tài khoản dùng email cá nhân thay vì email công việc.
- Quyền được cấp quá rộng.

Ghi lại ai phê duyệt và ngày thu hồi để phục vụ kiểm toán.

## 17. Verified owner và token xác minh: rủi ro cần hiểu

Xóa một verified owner trong Search Console không tự động xóa mọi token xác minh của người đó. Nếu token vẫn còn, người đó có thể xác minh lại quyền.

Đây là khác biệt quan trọng giữa thu hồi quyền trong giao diện và thu hồi phương thức chứng minh quyền sở hữu.

### 17.1. Kiểm tra Unused ownership tokens

Trong Users and permissions, owner có thể kiểm tra danh sách token xác minh chưa còn gắn với owner đang hoạt động.

Danh sách này giúp phát hiện token của người đã bị xóa nhưng vẫn còn trên:
- DNS.
- HTML file.
- HTML meta tag.
- Google Analytics.
- Google Tag Manager.
- Dịch vụ liên quan.

### 17.2. Xóa token đúng người

Khi thu hồi verified owner:
1. Xác định người cần thu hồi.
2. Kiểm tra các phương thức xác minh của người đó.
3. Xác định token nào thuộc người đó.
4. Xác nhận token không còn cần cho dịch vụ khác.
5. Gỡ token khỏi đúng vị trí.
6. Kiểm tra lại quyền và ownership history.

Không xóa toàn bộ token trên website chỉ vì muốn loại bỏ một owner.

### 17.3. Token có thể được dùng chung cho dịch vụ Google khác

Một token có thể hỗ trợ xác minh trong nhiều sản phẩm Google. Xóa token không kiểm tra trước có thể ảnh hưởng đến Merchant Center, Google Workspace hoặc dịch vụ khác đang dựa vào token đó.

Trước khi xóa DNS record, HTML file hoặc tag, hãy xác định dịch vụ nào còn sử dụng và phối hợp với người phụ trách.

### 17.4. Nếu không nhận ra owner

Một owner không nhận diện có thể là dấu hiệu tài khoản hoặc website bị xâm nhập. Không chỉ xóa tên khỏi danh sách rồi kết thúc.

Cần:
- Ghi lại thông tin owner và token.
- Kiểm tra ownership history.
- Kiểm tra DNS, HTML file và meta tag lạ.
- Kiểm tra tài khoản Google quản trị.
- Rà soát quyền hosting, CMS và Tag Manager.
- Thu hồi token không được phép sau khi đánh giá tác động.
- Đổi thông tin xác thực và điều tra khả năng bị xâm nhập.

## 18. Ownership history và kiểm toán quyền

Search Console cung cấp lịch sử sự kiện quyền sở hữu, giúp owner xem các thay đổi quan trọng.

Có thể kiểm tra:
- Owner được thêm.
- Owner bị xóa.
- Lần xác minh thành công.
- Lần xác minh thất bại.
- Token xác minh đã biết bị xóa.

### 18.1. Khi nào nên xem ownership history?

- Có owner mới không rõ nguồn.
- Một người bị mất quyền đột ngột.
- Website chuyển giao giữa agency.
- DNS hoặc template vừa được thay đổi.
- Có cảnh báo bảo mật.
- Đang rà soát quyền trước khi bàn giao.

### 18.2. Đối chiếu lịch sử với hệ thống nội bộ

So sánh thời điểm thay đổi quyền với:
- Ticket IT.
- Lịch sử deploy.
- Thay đổi DNS.
- Hợp đồng agency.
- Email phê duyệt.
- Thay đổi nhân sự.

Nếu có owner không rõ nguồn, cần xem xét khả năng token bị thêm trái phép.

### 18.3. Ghi nhật ký quản trị

Tài liệu nội bộ nên ghi:
- Property.
- Email người dùng.
- Vai trò trước và sau.
- Người phê duyệt.
- Ngày thay đổi.
- Lý do.
- Token có cần thu hồi không.
- Dịch vụ Google khác bị ảnh hưởng hay không.

Search Console không thay thế toàn bộ hệ thống quản lý danh tính nội bộ.

## 19. Quyền trên property cha và property con

Khi website có Domain property và URL-prefix property, cần hiểu quan hệ giữa chúng.

### 19.1. Property con có thể được xác minh tự động

Sau khi một property đã được xác minh, các property con được thêm trong phạm vi của property cha có thể được tự động xác minh bằng cùng phương thức xác minh đó.

Ví dụ:
- Domain property example.com.
- URL-prefix https://www.example.com/vi/.
- URL-prefix https://shop.example.com/.

Nếu owner của Domain property thêm property con phù hợp, Search Console có thể tự xác minh quyền theo token của property cha.

### 19.2. Quyền có thể được kế thừa

Owner của property cha có thể có quyền trên property con thuộc phạm vi. Điều này có thể ảnh hưởng đến việc cấp quyền hoặc hạ quyền trên property con.

Nếu một user đã là owner của property cha, hệ thống có thể chỉ cho phép thêm họ dưới vai trò owner trên property con thay vì Full hoặc Restricted user.

### 19.3. Phân tích dữ liệu theo phạm vi

Domain property tổng hợp dữ liệu của toàn domain. URL-prefix property giúp tách riêng một phần.

Ví dụ:
- Domain property: xem toàn bộ website.
- URL-prefix /vi/: xem dữ liệu phiên bản tiếng Việt.
- URL-prefix /en/: xem dữ liệu phiên bản tiếng Anh.
- URL-prefix shop.: xem riêng cửa hàng.

Các property có thể chứa dữ liệu chồng lặp. Không cộng số click từ Domain property và URL-prefix property như thể đó là hai tập dữ liệu độc lập.

## 20. Quản lý Search Console khi làm việc với agency và đối tác

Khi thuê agency SEO, developer hoặc nhà cung cấp, cần cấp quyền đủ để thực hiện công việc và thu hồi đúng hạn.

### 20.1. Không chia sẻ tài khoản owner

Mỗi người dùng một Google Account riêng. Không gửi mật khẩu hoặc token xác minh của owner cho agency.

### 20.2. Chọn quyền theo hợp đồng

Ví dụ:
- Agency chỉ báo cáo: Restricted user.
- Agency cần phân tích và thao tác được cấp: Full user.
- Agency quản lý toàn bộ tài sản và quyền: chỉ cấp Owner nếu có lý do đặc biệt, phê duyệt rõ và quy trình giám sát.

### 20.3. Bàn giao khi kết thúc hợp đồng

Checklist bàn giao:
- Xác nhận owner nội bộ vẫn còn.
- Thu hồi user của agency.
- Thu hồi delegated owner nếu có.
- Xử lý verified owner và token của họ.
- Kiểm tra Unused ownership tokens.
- Kiểm tra Ownership history.
- Kiểm tra quyền DNS, hosting, CMS, GA4 và GTM.
- Cập nhật tài liệu quản trị.

Không chỉ xóa user trong Search Console nếu agency từng xác minh bằng token.

### 20.4. Duy trì ít nhất hai đầu mối nội bộ có khả năng khôi phục

Một tổ chức nên có quy trình để tránh phụ thuộc vào một cá nhân duy nhất. Có thể duy trì owner nội bộ được ủy quyền phù hợp và lưu trữ hướng dẫn khôi phục an toàn.

Không tạo nhiều owner không cần thiết chỉ để dự phòng. Quyền owner cần được kiểm soát như quyền quản trị quan trọng.

## 21. Xử lý các lỗi xác minh thường gặp

| Lỗi | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| DNS record not found | Record chưa publish hoặc sai DNS provider | Kiểm tra nameserver và DNS lookup |
| DNS value mismatch | Sai host/name hoặc value | Sao chép lại record từ wizard |
| HTML file not found | Upload sai path hoặc file bị xóa | Mở URL file trong cửa sổ riêng tư |
| HTML file wrong content | Đổi tên hoặc sửa nội dung | Tải lại file xác minh nguyên bản |
| Meta tag not found | Tag sai trang hoặc sai vị trí | Kiểm tra source trang chủ và head |
| GA code not found | Không có snippet phù hợp | Kiểm tra trang chủ và tài khoản GA |
| GTM insufficient permissions | Thiếu Publish/Admin | Kiểm tra quyền trên container |
| Timeout | Máy chủ phản hồi chậm | Kiểm tra uptime, DNS và network |
| Too many redirects | Redirect loop | Kiểm tra redirect chain |
| Invalid response | Authentication hoặc WAF chặn | Kiểm tra quyền truy cập công khai |

### 21.1. Kiểm tra DNS

- Xác định nameserver authoritative.
- Kiểm tra đúng zone.
- Kiểm tra record type.
- Kiểm tra host/name.
- Kiểm tra value.
- Chờ DNS propagation.
- Thử xác minh lại.

### 21.2. Kiểm tra HTML file

- Mở đúng URL file.
- Không cần đăng nhập.
- Status code hợp lệ.
- File không bị redirect sang domain khác.
- Nội dung khớp nguyên bản.
- File không bị CDN hoặc server chặn.

### 21.3. Kiểm tra HTML tag

- Tag nằm trong head.
- Tag nằm trên trang chủ thực tế.
- Không bị CMS loại bỏ.
- Không nằm trong template chỉ dùng cho người đăng nhập.
- Chuỗi xác minh đúng.
- Kiểm tra source sau khi publish.

### 21.4. Kiểm tra quyền GA4 và GTM

- Đúng tài khoản Google.
- Đúng GA4 property hoặc stream.
- Quyền Edit trong Analytics.
- Đúng GTM container.
- Quyền Publish hoặc Admin.
- Snippet đang được cài trên production.
- Mã ở đúng vị trí theo hướng dẫn.

## 22. Tình huống thực hành: website thương mại điện tử có nhiều subdomain

Một doanh nghiệp có:
- www.example.com: website chính.
- shop.example.com: cửa hàng.
- blog.example.com: blog.
- support.example.com: trung tâm hỗ trợ.

### 22.1. Mục tiêu

Đội SEO cần xem tổng thể website và theo dõi riêng hiệu suất cửa hàng, blog và trung tâm hỗ trợ.

### 22.2. Thiết kế property

Có thể tạo:
- Domain property example.com.
- URL-prefix https://shop.example.com/.
- URL-prefix https://blog.example.com/.
- URL-prefix https://support.example.com/.

Domain property dùng để nhìn toàn bộ domain. Các URL-prefix property phục vụ báo cáo từng host.

### 22.3. Xác minh

- Domain property xác minh bằng DNS.
- URL-prefix property có thể được tự xác minh thông qua quyền từ property cha nếu đáp ứng điều kiện.
- Kiểm tra property selector sau khi thêm.
- Không cần tạo một Domain property riêng cho từng subdomain nếu mục tiêu là chỉ theo dõi một host cụ thể và đã có Domain property tổng thể.

### 22.4. Cấp quyền

- SEO lead: Full user hoặc Owner tùy trách nhiệm.
- Content team: Restricted user nếu chỉ cần xem báo cáo.
- Developer phụ trách DNS và xác minh: Owner khi thực sự cần.
- Agency: quyền phù hợp hợp đồng, không mặc định Owner.

### 22.5. Đọc dữ liệu đúng cách

Không cộng số liệu từ Domain property và ba URL-prefix property vì có phần dữ liệu trùng nhau. Dùng Domain property cho tổng thể và URL-prefix property để phân tích từng nhóm.

## 23. Tình huống thực hành: website đa ngôn ngữ dùng subdirectory

Một website có domain example.com và các thư mục:
- /vi-vn/
- /en-us/
- /en-sg/
- /de-de/

### 23.1. Mục tiêu

Đội SEO muốn xem hiệu suất tổng thể và tách báo cáo theo từng thị trường.

### 23.2. Thiết kế property

Có thể dùng:
- Domain property example.com cho tổng thể.
- URL-prefix https://www.example.com/vi-vn/.
- URL-prefix https://www.example.com/en-us/.
- URL-prefix https://www.example.com/en-sg/.
- URL-prefix https://www.example.com/de-de/.

Nếu website chỉ dùng một host HTTPS, URL-prefix thư mục có thể tách dữ liệu theo locale.

### 23.3. Phân biệt property và hreflang

Property chỉ xác định phạm vi báo cáo. Hreflang giúp Google hiểu quan hệ giữa các phiên bản locale.

Tạo property /vi-vn/ không tự khai báo hreflang và không tự làm Google hiển thị đúng phiên bản ngôn ngữ.

### 23.4. Quyền truy cập theo nhóm

Có thể cấp Restricted user cho stakeholder từng thị trường nếu họ chỉ cần xem báo cáo. Full user dành cho người cần xem toàn bộ dữ liệu và thao tác được phép.

Cần kiểm tra quyền kế thừa từ Domain property để tránh cấp quyền trùng hoặc vượt mức.

## 24. Quy trình quản trị quyền Search Console định kỳ

Một quy trình quản trị nên có ba thời điểm: cấp quyền, thay đổi quyền và kiểm tra định kỳ.

### 24.1. Khi cấp quyền

1. Xác nhận property.
2. Xác định công việc cần làm.
3. Chọn vai trò tối thiểu.
4. Xác nhận Google Account.
5. Ghi người phê duyệt.
6. Ghi ngày cấp.
7. Xác nhận người nhận truy cập được.

### 24.2. Khi thay đổi nhân sự hoặc đối tác

1. Xác nhận ngày kết thúc trách nhiệm.
2. Liệt kê property người đó đang truy cập.
3. Xóa user hoặc delegated owner phù hợp.
4. Nếu là verified owner, xử lý token xác minh.
5. Kiểm tra Unused ownership tokens.
6. Kiểm tra quyền DNS, GA4, GTM và hosting.
7. Kiểm tra Ownership history.
8. Cập nhật tài liệu nội bộ.

### 24.3. Kiểm tra định kỳ

Theo chu kỳ nội bộ, kiểm tra:
- Owner có còn phù hợp không.
- User có còn làm việc với website không.
- Có email lạ không.
- Có token chưa sử dụng không.
- Có thay đổi ownership không được phê duyệt không.
- Có property trùng hoặc không còn dùng không.
- Có ít nhất một verified owner nội bộ không.

### 24.4. Xử lý khi mất owner duy nhất

Nếu verified owner duy nhất rời tổ chức:
- Xác định ai còn quyền kiểm soát domain hoặc website.
- Thực hiện lại quy trình xác minh.
- Khôi phục quyền owner.
- Kiểm tra user và delegated owner.
- Kiểm tra token cũ.
- Cập nhật đầu mối quản trị.

Không xóa owner cuối cùng trước khi xác nhận đã có phương án xác minh thay thế.

## 25. Checklist thiết lập property và quản lý truy cập

### Phạm vi property
- [ ] Đã kiểm kê domain và subdomain.
- [ ] Đã xác định HTTP/HTTPS.
- [ ] Đã xác định các thư mục locale.
- [ ] Đã chọn Domain hay URL-prefix theo nhu cầu.
- [ ] Đã xác định mục đích của từng property.
- [ ] Không tạo property trùng lặp không cần thiết.

### Xác minh
- [ ] Đã thêm đúng property.
- [ ] Domain property dùng DNS.
- [ ] URL-prefix dùng phương pháp phù hợp.
- [ ] DNS record hoặc HTML token đúng nguyên bản.
- [ ] Đã kiểm tra file/tag trên website production.
- [ ] Đã bấm Verify và xác nhận thành công.
- [ ] Token được duy trì sau xác minh.
- [ ] Có phương pháp dự phòng khi cần.

### Quyền truy cập
- [ ] Có verified owner nội bộ.
- [ ] Owner được giới hạn cho người thực sự cần.
- [ ] Full user và Restricted user được cấp đúng vai trò.
- [ ] Không chia sẻ tài khoản hoặc mật khẩu.
- [ ] Email người nhận được kiểm tra.
- [ ] Agency có thời hạn và người phê duyệt.
- [ ] Có quy trình thu hồi quyền khi kết thúc hợp đồng.

### Bảo mật ownership
- [ ] Đã rà soát Users and permissions.
- [ ] Đã rà soát verified và delegated owner.
- [ ] Đã kiểm tra Unused ownership tokens.
- [ ] Đã kiểm tra Ownership history.
- [ ] Đã xác định token nào dùng chung với dịch vụ Google khác.
- [ ] Không xóa token khi chưa đánh giá tác động.
- [ ] Có ít nhất một phương án khôi phục owner.

### Vận hành
- [ ] Có danh mục property nội bộ.
- [ ] Có người chịu trách nhiệm từng property.
- [ ] Có lịch rà soát quyền.
- [ ] Có quy trình bàn giao agency.
- [ ] Không cộng dữ liệu giữa property tổng thể và property con bị chồng lặp.
- [ ] Có hướng dẫn cập nhật khi domain hoặc kiến trúc URL thay đổi.

## 26. Tài liệu tham khảo chính thức

- [Google Search Console Help – Add a website or platform property](https://support.google.com/webmasters/answer/34592): phân biệt Domain property và URL-prefix property, phạm vi URL và cách thêm property.
- [Google Search Console Help – Verify your site ownership](https://support.google.com/webmasters/answer/9008080): các phương pháp xác minh DNS, HTML file, HTML tag, Google Analytics và Google Tag Manager.
- [Google Search Console Help – Managing owners, users, and permissions](https://support.google.com/webmasters/answer/7687615): vai trò owner, full user, restricted user, delegated owner và quản lý token.
- [Google Search Console Help – Property Settings](https://support.google.com/webmasters/answer/7687465): các cài đặt của property và quyền truy cập.
- [Google Search Central – About Search Console](https://developers.google.com/search/docs/monitor-debug/search-console-start): tổng quan công cụ và cách sử dụng dữ liệu Search Console.
- [Google Search Central – Search Console Performance report](https://support.google.com/webmasters/answer/7576553): cách đọc dữ liệu hiệu suất tìm kiếm.
- [Google Search Central – URL Inspection tool](https://support.google.com/webmasters/answer/9012289): kiểm tra cách Google truy cập và xử lý URL.

Thiết lập Search Console đúng bắt đầu từ việc chọn phạm vi property phù hợp với kiến trúc domain, subdomain, giao thức và thư mục URL. Domain property phù hợp để theo dõi tổng thể domain; URL-prefix property phù hợp để tách một host hoặc path cụ thể. Sau khi xác minh bằng phương pháp phù hợp, cần cấp quyền theo nguyên tắc tối thiểu, duy trì token và kiểm tra lịch sử ownership. Việc quản lý owner và token cẩn thận giúp đội SEO duy trì dữ liệu liên tục, bàn giao an toàn và giảm nguy cơ người không còn trách nhiệm vẫn có thể truy cập hoặc xác minh lại property.
