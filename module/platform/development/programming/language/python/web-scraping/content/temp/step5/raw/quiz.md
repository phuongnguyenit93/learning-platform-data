Một nhóm muốn thu thập danh mục sản phẩm công khai nhưng chưa xác định điều khoản và quyền sử dụng dữ liệu; bước chuẩn bị nào phù hợp nhất trước khi lập crawler?
A. Chỉ kiểm tra HTTP 200 rồi coi nội dung được tái sử dụng
B. Xác minh quyền thu thập, điều khoản và phạm vi dùng dữ liệu
C. Đổi User-Agent theo trình duyệt để suy ra quyền truy cập
D. Dựa vào khả năng mở trang bằng trình duyệt để quyết định
Đáp án đúng: B

Một website cho phép truy cập một đường dẫn trong robots.txt; điều đó có ý nghĩa gì đối với quyền thu thập và tái sử dụng nội dung?
A. Robots bảo đảm chủ sở hữu đã đồng ý tái phân phối dữ liệu
B. Robots chỉ hướng dẫn crawler, không cấp quyền tái sử dụng
C. Robots là giấy phép bắt buộc cho mọi cách khai thác dữ liệu
D. Robots cho phép bỏ qua điều khoản sử dụng của website
Đáp án đúng: B

Một trang hồ sơ yêu cầu tài khoản được cấp quyền, còn crawler được đề xuất dùng mẹo vượt cơ chế đăng nhập; phương án xử lý nào đúng?
A. Tận dụng cache công khai để suy ra dữ liệu bị giới hạn
B. Thử thay cookie ngẫu nhiên đến khi nhận được trang
C. Chỉ truy cập trong quyền được cấp, không né kiểm soát
D. Thu thập trước rồi xin phê duyệt truy cập sau
Đáp án đúng: C

Crawler HTTPX nhận mã 429 cùng header Retry-After trong đợt quét danh mục; nên điều phối các yêu cầu tiếp theo thế nào?
A. Thử lại ngay nhiều lần để giữ thông lượng thu thập
B. Tuân Retry-After và giảm tốc độ request về nguồn
C. Chuyển sang nhiều IP để tiếp tục cùng mức lưu lượng
D. Bỏ header phản hồi vì retry tự động luôn đã đủ
Đáp án đúng: B

Một dịch vụ web đôi lúc trả 503 trong vài giây và nhóm muốn retry mà không gây tải đột biến; chính sách nào phù hợp?
A. Tăng số kết nối song song sau mỗi lần gặp HTTP 503
B. Retry liên tục không giới hạn cho đến lúc nhận HTTP 200
C. Luôn đợi đúng một khoảng cố định ở mọi lần thử
D. Backoff có jitter, số lần thử tối đa và giới hạn tải
Đáp án đúng: D

Server trả 304 cho request có If-None-Match, trong khi kho dữ liệu vẫn còn bản nội dung của lần trước; crawler nên làm gì?
A. Parse HTML trực tiếp từ body của phản hồi 304
B. Xóa bản cũ vì phản hồi 304 có nghĩa dữ liệu rỗng
C. Giữ bản nội dung trước và chỉ cập nhật mốc kiểm tra mới
D. Coi 304 là lỗi quyền truy cập rồi đăng nhập lại
Đáp án đúng: C

Một nguồn công bố Last-Modified nhưng không có ETag, nhóm muốn giảm lượng dữ liệu tải lại trong lượt quét sau; cách nào phù hợp?
A. Gửi If-Modified-Since và xử lý cả phản hồi 304
B. Dùng Last-Modified làm thời gian truy vấn database cục bộ
C. Gửi If-None-Match bằng timestamp của máy crawler
D. Đặt Last-Modified trong request body rồi parse lại
Đáp án đúng: A

Một URL cũ redirect sang host và đường dẫn mới, trong khi crawler chỉ được phép thu thập một tập nguồn xác định; nên lưu và kiểm tra điều gì?
A. Ghi URL gốc, URL cuối và kiểm tra phạm vi đích
B. Bỏ kiểm tra quyền vì redirect đến từ server trước
C. Chỉ lưu URL gốc, bỏ qua địa chỉ sau redirect
D. Coi mọi host nhận redirect đều tự động được cho phép
Đáp án đúng: A

Một worker gửi hàng nghìn request HTTPX đến một host và đang tạo client mới ở mỗi request; cách sử dụng kết nối nào phù hợp hơn?
A. Khởi tạo AsyncClient mới cho từng URL để tránh pool
B. Mở thêm client trong từng lần retry để giữ kết nối
C. Tái sử dụng HTTPX Client hoặc AsyncClient có vòng đời rõ ràng
D. Chỉ dùng httpx.get đồng bộ từ mọi coroutine cùng lúc
Đáp án đúng: C

Một crawler HTTPX thỉnh thoảng bị treo khi kết nối chậm và lúc đọc nội dung lớn, nhưng chỉ ghi một timeout chung; cách cấu hình nào hợp lý?
A. Chỉ đặt timeout cho bước phân tích HTML sau response
B. Đặt timeout riêng cho kết nối, đọc, ghi và chờ trong pool
C. Thay timeout bằng số lượng retry không giới hạn
D. Tắt timeout toàn cục để request có thể hoàn tất
Đáp án đúng: B

Một endpoint đôi khi trả trang đăng nhập mã 403 thay vì dữ liệu, nhưng crawler vẫn parse HTML và lưu bản ghi rỗng; nên đặt bước kiểm tra nào?
A. Kiểm tra trạng thái HTTP trước khi trích xuất dữ liệu
B. Thử lại vô hạn vì HTTP 403 luôn là lỗi tạm thời
C. Đưa mọi response body qua BeautifulSoup rồi mới xét lỗi
D. Coi status lỗi là trang không có dữ liệu cần ghi
Đáp án đúng: A

Một ứng dụng dùng HTTPX async để quét URL nhanh nhưng vô tình tạo quá nhiều kết nối, khiến server từ chối; giải pháp nào thích hợp?
A. Tạo toàn bộ coroutine rồi chạy không hạn chế luồng
B. Giới hạn tác vụ đồng thời, pool và nhịp gửi yêu cầu
C. Bỏ timeout đọc để mọi connection được giữ lâu hơn
D. Chuyển toàn bộ request sang browser ở chế độ headless
Đáp án đúng: B

Một trang sản phẩm đổi thứ tự thẻ con khi cập nhật giao diện, làm CSS selector nth-child liên tục sai; cách chọn phần tử nào bền vững hơn?
A. Dựa vào đúng vị trí phần tử thứ tư trong mọi lần tải
B. Dựa vào thuộc tính hoặc cấu trúc ngữ nghĩa ổn định
C. Dùng chuỗi class ngẫu nhiên sinh từ mỗi lần render
D. Đếm ký tự HTML thô rồi cắt vị trí cố định
Đáp án đúng: B

Một thẻ HTML chứa tên sản phẩm được chia thành nhiều span, nên thuộc tính string chỉ trả None; cách lấy văn bản nào hợp lý?
A. Chạy regex trên toàn HTML để bỏ hết thẻ không cần
B. Chỉ đọc .string vì nó luôn nối mọi thẻ con
C. Dùng get_text và chuẩn hóa khoảng trắng sau đó
D. Chọn thuộc tính href thay cho nội dung văn bản
Đáp án đúng: C

Một thẻ a đôi khi thiếu href và URL có thể là đường dẫn tương đối, làm scraper bị lỗi hoặc lưu liên kết sai; cách xử lý nào phù hợp?
A. Bỏ kiểm tra href vì mọi thẻ a đều phải có thuộc tính
B. Đọc href bằng chỉ số và nối trực tiếp với hostname
C. Dùng đường dẫn tệp cục bộ làm base cho mọi liên kết
D. Dùng get lấy href, rồi ghép URL bằng urljoin nếu có
Đáp án đúng: D

Hai máy phân tích cùng một HTML lỗi cấu trúc nhưng BeautifulSoup chọn parser khác nhau và tạo cây DOM khác; nên ổn định pipeline thế nào?
A. Chuyển mọi response sang JSON rồi mới parse DOM
B. Cố định parser và thử trên HTML không hoàn chỉnh
C. Cắt bỏ các tag đóng trước khi đưa vào parser bất kỳ
D. Để môi trường tự chọn parser nhanh nhất ở mỗi máy
Đáp án đúng: B

Một bộ trích xuất lxml cần lấy URL từ các thẻ a có thuộc tính data-id, thay vì lấy toàn bộ phần tử a; nên tổ chức XPath ra sao?
A. Dùng XPath chọn đúng các thuộc tính href mong muốn
B. Lấy toàn bộ text() vì nó chính là giá trị URL đích
C. Lấy tên tag rồi suy ra href từ vị trí trong DOM
D. Dùng count() để trả một danh sách URL của thẻ
Đáp án đúng: A

Một phần tử lxml chứa văn bản ở nhiều nút con và nhóm dùng XPath text() chỉ nhận các text node trực tiếp; khi cần nội dung kết hợp nên dùng gì?
A. Lấy thuộc tính id của phần tử thay cho các text node
B. Dùng name(.) để lấy tất cả văn bản của các phần tử con
C. Dùng XPath string(.) để lấy văn bản từ toàn cây con
D. Dùng count(.) để chuyển nội dung của mọi nút thành chuỗi
Đáp án đúng: C

Một tài liệu XML đưa tên phần tử vào namespace và XPath thông thường không tìm thấy nút dù nó tồn tại; cách truy vấn nào đúng?
A. Khai báo namespace mapping và dùng prefix trong XPath
B. Thay biểu thức XPath bằng CSS nth-child cho mọi tài liệu
C. Xóa toàn bộ dấu hai chấm trong XML trước khi parse
D. Bỏ qua namespace vì parser tự đổi tên về dạng thường
Đáp án đúng: A

HTML trả qua HTTPX không chứa bảng giá vốn chỉ xuất hiện sau khi JavaScript chạy, dù người dùng thấy bảng trên trình duyệt; bước nào hợp lý?
A. Đọc lại cùng HTML nhiều lần để kích hoạt mã JavaScript
B. Tăng timeout BeautifulSoup vì parser sẽ chạy JavaScript
C. Đổi lxml thành html.parser để tự tạo dữ liệu bị thiếu
D. Tìm nguồn dữ liệu hợp lệ, chỉ render JS khi cần
Đáp án đúng: D

Một trang động tải dữ liệu qua endpoint JSON và endpoint đó được phép sử dụng; trước khi dùng Playwright cho mọi trang, nhóm nên làm gì?
A. Lấy dữ liệu bằng cách bỏ qua xác thực của endpoint JSON
B. Bắt buộc render mọi trang trong Chrome dù dữ liệu có API
C. Chỉ trích xuất text đã hiển thị sau thao tác screenshot
D. Đánh giá endpoint JSON được phép trước khi render browser
Đáp án đúng: D

Trang tiếng Việt có ký tự lỗi sau khi scraper giải mã response với charset không chính xác; nhóm nên kiểm chứng dữ liệu đầu vào thế nào?
A. Đối chiếu charset khai báo với byte gốc và ký tự sau decode
B. Chọn Latin-1 cho mọi trang để chắc chắn không có lỗi
C. Luôn loại mọi ký tự ngoài ASCII trước khi lưu dữ liệu
D. Tự đổi mọi byte lớn hơn 127 thành dấu hỏi trong HTML
Đáp án đúng: A

Một endpoint trả JSON có cấu trúc rõ ràng, nhưng nhóm parse nó bằng BeautifulSoup khiến các trường bị mất; cách xử lý nào đúng?
A. Trích JSON bằng CSS selector từ chuỗi response.text
B. Render JSON trong browser rồi đọc screenshot của trang
C. Giải mã JSON, kiểm tra schema và trường trước khi lưu dữ liệu
D. Dùng XPath //div để tìm các object JSON trong response
Đáp án đúng: C

Một scraper tổng hợp ngày giờ và giá từ nhiều quốc gia, gây nhầm dấu thập phân và timezone khi hợp nhất; quy trình nào phù hợp?
A. Ép mọi chuỗi sang float bằng cách xóa mọi dấu câu
B. Chuyển tất cả giá trị thành string rồi bỏ kiểm tra định dạng
C. Giữ bản gốc và chuẩn hóa locale, đơn vị cùng timezone
D. Lấy timezone theo nơi máy crawler đang chạy để ghi đè
Đáp án đúng: C

Một trang React tải nút sản phẩm không đồng bộ, khiến thao tác Playwright chạy trước khi nút sẵn sàng; nên chọn cách đợi nào?
A. Chạy lại click liên tục mà không kiểm trạng thái trang
B. Dùng sleep cố định vì mọi máy có cùng thời gian tải
C. Đọc page.content ngay sau goto rồi mặc định đủ dữ liệu
D. Dùng locator với trạng thái chờ trước khi tương tác phần tử
Đáp án đúng: D

Một Single Page Application duy trì kết nối nền liên tục, làm việc chờ networkidle không đáng tin để xác định đã có dữ liệu; nên làm gì?
A. Chỉ chờ networkidle vì đó là chuẩn sẵn sàng của mọi SPA
B. Chờ phần tử hoặc điều kiện dữ liệu thực tế sau khi render
C. Kiểm tra status của request HTML ban đầu rồi coi đã xong
D. Chờ một thời lượng lớn cố định không phụ thuộc trang
Đáp án đúng: B

Khi click nút Xem thêm trong SPA, URL không đổi nhưng danh sách bản ghi đang cập nhật bất đồng bộ; scraper nên đồng bộ theo điều kiện nào?
A. Chờ danh sách đổi sau khi click, không chỉ URL
B. Đọc lại locator cũ tức thì vì không cần đợi cập nhật
C. Chờ mọi lần click đều phát sinh navigation đến URL mới
D. Chụp ảnh màn hình rồi coi toàn bộ dữ liệu đã sẵn sàng
Đáp án đúng: A

Một trang dùng class CSS sinh ngẫu nhiên ở mỗi lần build, khiến Playwright locator theo tên class bị lỗi; nên ưu tiên chiến lược nào?
A. Dùng vị trí nth của mọi nút vì thứ tự không thể đổi
B. Dùng class được thấy ở một lần chạy làm selector vĩnh viễn
C. Ưu tiên role, label hoặc thuộc tính ổn định của phần tử
D. Tìm theo mã hash của bundle JavaScript thay vì nhãn
Đáp án đúng: C

Crawler Playwright xử lý nhiều phiên được cấp quyền và cần tránh cookie của khách hàng này rò sang khách hàng khác; nên cô lập phiên thế nào?
A. Dùng chung một context rồi đổi tab cho từng khách hàng
B. Ghi cookie của mọi khách hàng chung vào một file log
C. Sao chép storage state giữa phiên để giảm thời gian login
D. Dùng browser context tách biệt và quản lý storage state
Đáp án đúng: D

Một crawler phải đọc 100 nghìn trang HTML tĩnh, nhưng hiện khởi động browser cho từng URL làm thời gian và RAM tăng mạnh; nên điều phối công cụ nào?
A. Chuyển sang Selenium cho toàn bộ trang để giảm chi phí
B. Gửi mọi HTML qua screenshot để tăng chất lượng dữ liệu
C. Dùng browser mới cho mỗi URL vì luôn ít overhead hơn
D. Dùng HTTPX cho HTML tĩnh và browser khi cần chạy JavaScript
Đáp án đúng: D

Một doanh nghiệp đã có hạ tầng Selenium WebDriver và bộ test ổn định, muốn thêm một luồng trích xuất tương thích với driver hiện có; khi nào nên cân nhắc Selenium?
A. Khi cần HTML parser thuần không sử dụng trình duyệt
B. Khi muốn mọi HTTP request tự động thành tác vụ async
C. Tận dụng hạ tầng và driver WebDriver hiện có
D. Khi cần tính năng mà chỉ BeautifulSoup mới cung cấp
Đáp án đúng: C

Một trang tải phần tử chậm và script Selenium dùng time.sleep cố định nên lúc thừa thời gian, lúc thiếu; cách đợi nào phù hợp?
A. Dùng sleep ngắn nhất từng chạy được trên laptop
B. Lấy WebElement ngay khi mở trang rồi đợi về sau
C. Đổi sang implicit wait lớn và bỏ mọi kiểm tra trạng thái
D. Dùng WebDriverWait với điều kiện hiển thị hoặc sẵn sàng
Đáp án đúng: D

Một script Selenium giữ WebElement từ trước khi SPA render lại cây DOM và gặp StaleElementReferenceException; nên khôi phục thế nào?
A. Tiếp tục gọi method trên WebElement cũ vì locator không đổi
B. Tìm lại phần tử sau khi DOM đổi và chờ trạng thái cần
C. Bỏ kiểm tra phần tử và tái sử dụng reference qua reload
D. Tăng timeout HTTPX để browser giữ element sống lâu
Đáp án đúng: B

Một Scrapy Spider cần theo liên kết phân trang và đưa dữ liệu thu thập qua bước chuẩn hóa riêng; thiết kế nào phù hợp?
A. Chỉ trả list URL từ parse mà không sinh Request hợp lệ
B. Ghi dữ liệu ngay trong downloader middleware thay mọi Item
C. Dùng item pipeline để khởi tạo tất cả request tiếp theo
D. Yield Request để đi trang tiếp và Item cho bước pipeline
Đáp án đúng: D

Một dự án Scrapy có crawler tự động nhưng chưa bật chính sách robots.txt trong settings, dù nguồn yêu cầu tuân thủ; nên cấu hình gì?
A. Đưa robots.txt vào item pipeline sau khi đã tải trang
B. Đổi User-Agent thường xuyên để robot rules không áp dụng
C. Chỉ tăng RETRY_TIMES để crawler chấp nhận robots.txt
D. Bật ROBOTSTXT_OBEY và tuân thủ chính sách nguồn
Đáp án đúng: D

Một Scrapy crawler bị giới hạn tốc độ khi số URL tăng, trong khi nhóm chỉ tăng số lần retry để đạt đủ dữ liệu; nên kiểm soát tải thế nào?
A. Điều chỉnh concurrency, delay, AutoThrottle theo tải
B. Tăng số request song song đến khi hết lỗi 429
C. Gọi lặp cùng URL để giữ kết nối server không rỗi
D. Bỏ mọi khoảng nghỉ và chỉ thay header Accept
Đáp án đúng: A

Một Scrapy Spider tải lại nhiều URL tương đương chỉ khác tham số tracking và trùng kết quả, làm tăng tải; nên giải quyết thế nào?
A. Chỉ dựa vào thứ tự item xuất hiện để loại request
B. Bỏ dupefilter để bảo đảm mọi đường dẫn đều được gọi
C. Chuẩn hóa URL và fingerprint request trước khi lọc
D. Coi mỗi URL có query khác là một tài liệu hoàn toàn mới
Đáp án đúng: C

Một job Scrapy bị dừng giữa chừng và muốn tiếp tục request còn chờ sau khi khởi động lại, đồng thời tránh ghi bản ghi trùng; cần kết hợp gì?
A. Dùng biến toàn cục trong tiến trình làm checkpoint lâu dài
B. Bỏ dupefilter mỗi lần restart để crawler tìm lại dữ liệu
C. Dùng JOBDIR để phục hồi hàng đợi, ghi Item theo khóa idempotent
D. Dùng JOBDIR như database lưu mọi Item tự động vĩnh viễn
Đáp án đúng: C

Một pipeline Scrapy nhận Item có giá không hợp lệ hoặc thiếu mã sản phẩm, nhưng nhóm vẫn xuất thẳng sang CSV; nên đặt bước kiểm tra nào?
A. Validate schema và chuẩn hóa Item trước khi lưu
B. Thay item pipeline bằng tăng số lượng downloader threads
C. Chỉ kiểm tra dữ liệu sau khi đã đồng bộ vào kho chung
D. Dùng CSS selector trong output exporter để sửa HTML
Đáp án đúng: A

Một crawler đi theo nút Next của trang kết quả nhưng đôi lúc trang cuối trỏ về trang đầu, gây vòng lặp vô tận; nên có cơ chế nào?
A. Theo dõi URL hoặc token đã thăm và điều kiện dừng rõ
B. Chỉ kiểm tra chữ Next có trong HTML để quyết định dừng
C. Xóa tập visited mỗi lần qua trang để tránh bỏ sót
D. Click Next mãi đến khi hết thời gian máy chủ cho phép
Đáp án đúng: A

Một nguồn thay đổi URL theo phiên nhưng vẫn trả về cùng sản phẩm, khiến tập URL đã thăm không đủ để loại bản ghi trùng; nên dựa thêm vào gì?
A. Tổng độ dài HTML của mỗi trang làm mã định danh chính
B. Thứ tự kết quả trong từng request làm khóa vĩnh viễn
C. Thời gian crawl tính tới mili giây làm khóa của sản phẩm
D. Dùng khóa nghiệp vụ sản phẩm ổn định và upsert khi lưu dữ liệu
Đáp án đúng: D

Một hệ thống quét lại hằng ngày chỉ muốn cập nhật sản phẩm đổi giá, thay vì coi mọi lần tải là dữ liệu mới; chiến lược nào phù hợp?
A. Đếm tổng số link mỗi ngày rồi suy ra bản ghi nào đổi
B. Dùng conditional request và fingerprint các trường
C. Coi mỗi HTTP 304 là tín hiệu sản phẩm đã biến mất
D. Tải lại mọi trang rồi ghi thêm bản ghi mới không kiểm tra
Đáp án đúng: B

Một bảng giá được trích xuất nhưng nhóm không lưu URL nguồn, thời điểm lấy hoặc phiên bản parser, khiến khó kiểm toán khi giá sai; nên lưu metadata gì?
A. Ghi URL nguồn, thời gian thu thập và phiên bản bộ trích xuất
B. Chỉ lưu số request thành công ở cấp toàn bộ crawler
C. Chỉ lưu tên file CSV được sinh sau mỗi đợt chạy
D. Chỉ lưu giá cuối cùng để tiết kiệm số cột database
Đáp án đúng: A

Một nguồn thỉnh thoảng thiếu trường ngày hiệu lực, làm dữ liệu downstream sai nhưng crawler vẫn trả status thành công; cần gate nào?
A. Thay mọi giá trị thiếu bằng chuỗi bất kỳ không báo lỗi
B. Kiểm tra trường bắt buộc, kiểu dữ liệu và tỷ lệ thiếu
C. Dùng parser khác mỗi lần để tránh đo tỷ lệ trường thiếu
D. Chỉ dựa HTTP 200 để kết luận mọi bản ghi đã hợp lệ
Đáp án đúng: B

Một site thay đổi markup làm số bản ghi trích xuất giảm 90% nhưng HTTP response vẫn là 200; tín hiệu giám sát nào có ích nhất?
A. Chỉ đo dung lượng byte đã tải ở cấp toàn bộ hệ thống
B. Chỉ theo dõi tỷ lệ HTTP 200 vì trang vẫn truy cập được
C. Chỉ ghi thời gian DNS resolve để phát hiện lỗi markup
D. Theo dõi yield count, null rate, lỗi selector theo nguồn
Đáp án đúng: D

Một bộ trích xuất cần kiểm thử khi website đổi thứ tự class, thêm thẻ lồng và thiếu một số field, nhưng test hiện gọi trực tiếp site thật; nên bổ sung cách kiểm thử nào?
A. Dựa vào một trang hiện tại duy nhất cho mọi lần phát hành
B. Chỉ kiểm tra screenshot giao diện ở độ phân giải chuẩn
C. Sử dụng HTML fixtures đa dạng và regression tests trích xuất
D. Chỉ test site live hằng giờ, bỏ hoàn toàn fixture cố định
Đáp án đúng: C

Một crawler được cấp quyền đọc hồ sơ có dữ liệu cá nhân, nhưng kho lưu trữ đang giữ cả thông tin không cần cho mục tiêu thu thập; phương án nào phù hợp?
A. Chỉ xóa dữ liệu nhạy cảm nếu người dùng gửi khiếu nại
B. Giới hạn dữ liệu cần thiết và bảo vệ dữ liệu nhạy cảm
C. Lưu mọi thông tin có thể nhìn thấy để dùng trong tương lai
D. Ẩn dữ liệu ở giao diện nhưng giữ nguyên secret trong log
Đáp án đúng: B

Một job lấy dữ liệu bị retry sau lỗi mạng và tạo thêm bản ghi trùng, làm sai thống kê dù tiến độ URL đã lưu; nên thay đổi thiết kế nào?
A. Kết hợp checkpoint bền vững và ghi dữ liệu idempotent
B. Tắt validation khi retry để giảm số bản ghi bị loại
C. Tạo ID ngẫu nhiên mới ở mỗi lần thử để tránh trùng khóa
D. Xóa tập URL đã thăm trước mỗi lần retry để quét kỹ hơn
Đáp án đúng: A
