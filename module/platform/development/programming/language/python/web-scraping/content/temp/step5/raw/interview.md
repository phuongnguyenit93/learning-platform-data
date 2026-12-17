Khi nhận yêu cầu thu thập dữ liệu từ một website, bạn xác định phạm vi được phép, mục đích sử dụng và điều kiện sử dụng dữ liệu trước khi viết crawler như thế nào?
Một trang công khai cho phép người dùng xem dữ liệu nhưng chưa rõ quyền thu thập tự động, bạn sẽ kiểm tra nguồn quy định và liên hệ chủ sở hữu ra sao?
Bạn phân biệt vai trò của robots.txt, điều khoản dịch vụ và giấy phép dữ liệu khi thiết kế quy trình scraping như thế nào?
Khi robots.txt thay đổi trong lúc crawler đang chạy nhiều ngày, bạn thiết kế cách kiểm tra lại và điều chỉnh lịch thu thập như thế nào?
Một tổ chức có API chính thức lẫn trang HTML hiển thị dữ liệu tương tự, bạn lựa chọn nguồn nào dựa trên sự cho phép, ổn định và tính đầy đủ như thế nào?
Khi website yêu cầu đăng nhập, bạn xác minh quyền truy cập và giới hạn tự động hóa mà không mặc định rằng tài khoản hợp lệ cho phép mọi hình thức scraping như thế nào?
Một bộ dữ liệu có tên, email và địa chỉ liên hệ của cá nhân, bạn xác định mức tối thiểu cần thu thập và quy tắc lưu giữ như thế nào?
Bạn thiết kế chính sách không thu thập dữ liệu ngoài phạm vi hợp đồng ngay cả khi HTML chứa thêm thông tin không được yêu cầu như thế nào?
Khi website báo yêu cầu ngừng thu thập hoặc trả mã 403, bạn quy định hành vi crawler và quy trình rà soát quyền truy cập như thế nào?
Bạn phân biệt phát hiện cơ chế chống bot với quyền được phép truy cập, và vì sao không tự coi việc vượt qua rào cản kỹ thuật là hợp lệ như thế nào?
Một crawler được phép truy cập trang nhưng có nguy cơ làm tăng tải dịch vụ, bạn thương lượng giới hạn tần suất và khung giờ thu thập ra sao?
Bạn ghi nhận bằng chứng về nguồn dữ liệu, thời điểm chấp thuận và phạm vi sử dụng để phục vụ kiểm toán nội bộ như thế nào?
Khi nội dung nguồn có điều kiện cấm phân phối lại, bạn thiết kế giới hạn xuất dữ liệu và chia sẻ kết quả thu thập như thế nào?
Một website cung cấp sitemap XML với hàng nghìn URL, bạn quyết định URL nào thuộc phạm vi được phép và cần thu thập như thế nào?
Khi một URL dẫn sang domain khác qua redirect, bạn kiểm tra domain đích có thuộc danh sách nguồn được phép trước khi tải tiếp như thế nào?
Bạn phân biệt thu thập metadata công khai với tải lại toàn bộ tài liệu có bản quyền trong việc giới hạn dữ liệu lưu trữ như thế nào?
Một nguồn cho phép crawl nhưng yêu cầu định danh chương trình, bạn cấu hình User-Agent và thông tin liên hệ một cách minh bạch ra sao?
Khi cần xóa dữ liệu theo yêu cầu của chủ thể hoặc nguồn cung cấp, bạn truy tìm những bản ghi, file và bản xuất liên quan như thế nào?
Trong HTTPX, bạn tổ chức vòng đời Client và connection pooling như thế nào khi phải gọi hàng nghìn URL cùng host?
Khi chuyển từ httpx.get riêng lẻ sang một httpx.Client dùng lại, bạn đánh giá tác động tới kết nối, tài nguyên và kiểm thử như thế nào?
Một crawler bất đồng bộ dùng httpx.AsyncClient, bạn giới hạn số request đồng thời và đóng client đúng cách như thế nào?
Bạn giải thích sự khác nhau giữa connect timeout, read timeout, write timeout và pool timeout trong HTTPX qua một tình huống thu thập như thế nào?
Khi một trang trả 200 nhưng nội dung chỉ là thông báo lỗi từ ứng dụng, bạn phát hiện sự khác biệt giữa HTTP status và tính hợp lệ của dữ liệu ra sao?
Bạn xử lý các mã 301, 302, 307 và 308 khi request có phương thức hoặc body cần được bảo toàn như thế nào?
Khi gặp redirect chain kéo dài hoặc vòng lặp, bạn thiết kế giới hạn chuyển hướng và ghi lại nguyên nhân thất bại như thế nào?
Một API trả 304 Not Modified sau khi gửi If-None-Match, bạn cập nhật checkpoint mà không làm mất phiên bản dữ liệu cũ như thế nào?
Bạn tổ chức lưu ETag và Last-Modified theo URL để hỗ trợ conditional requests và tránh tải lại nội dung không đổi như thế nào?
Khi server trả Retry-After cùng mã 429, bạn tính thời điểm thử lại và hạn mức chung cho toàn host như thế nào?
Bạn phân biệt lỗi kết nối DNS, lỗi TLS, timeout và HTTP 5xx để quyết định retry có giới hạn và ghi log như thế nào?
Khi một trang trả về nội dung gzip hoặc brotli, bạn xác minh giải nén đúng và giới hạn kích thước response sau giải nén như thế nào?
Bạn xử lý encoding được khai báo trong Content-Type khác với encoding thực tế của HTML như thế nào?
Khi tải một tệp lớn qua HTTPX, bạn sử dụng chế độ stream và giới hạn dung lượng để tránh giữ toàn bộ response trong RAM như thế nào?
Một API phân trang bằng cursor thay vì số trang, bạn theo dõi cursor kế tiếp và điều kiện dừng như thế nào?
Khi nguồn trả kết quả theo offset nhưng dữ liệu liên tục thay đổi, bạn phát hiện khả năng bỏ sót hoặc trùng bản ghi như thế nào?
Bạn xây request headers và query parameters trong HTTPX để tránh tự ghép URL gây sai encoding như thế nào?
Một request mang cookie hoặc token được chủ nguồn cấp hợp lệ, bạn quản lý vòng đời thông tin xác thực mà không để lộ vào log như thế nào?
Khi chạy crawler sau proxy của doanh nghiệp, bạn kiểm tra cấu hình proxy, chứng chỉ và chính sách truy cập mạng như thế nào?
Bạn xử lý một response có Content-Type là PDF trong khi extractor chỉ chấp nhận HTML như thế nào?
Khi server trả HTML rỗng nhưng response có status 200, bạn xác minh nguyên nhân do nguồn rỗng hay sai endpoint như thế nào?
Bạn thiết kế hàm HTTP fetch trả metadata về status, URL cuối, redirect, headers và thời điểm tải để tầng parse sử dụng như thế nào?
Một host bất chợt chậm hơn bình thường, bạn đánh giá latency percentile và pool contention trước khi tăng timeout ra sao?
Khi cần kiểm chứng rằng crawler không gửi request vượt scope, bạn tạo test với transport giả lập của HTTPX như thế nào?
Bạn lựa chọn BeautifulSoup hay lxml trực tiếp dựa trên tốc độ parse, mức kiểm soát cây DOM và chất lượng HTML đầu vào như thế nào?
Một trang chứa thẻ HTML không đóng đúng chuẩn, bạn so sánh hành vi parser của BeautifulSoup với các backend khác nhau như thế nào?
Khi dùng BeautifulSoup với parser được chỉ định, bạn bảo đảm môi trường phát triển và production sử dụng kết quả parse nhất quán như thế nào?
Một selector CSS bám vào class name sinh động từ build frontend, bạn tìm dấu hiệu nhận diện ổn định hơn để trích xuất dữ liệu ra sao?
Bạn dùng select_one và select trong BeautifulSoup như thế nào để phân biệt trường bắt buộc và tập phần tử lặp lại?
Một element có nhiều phần text lồng nhau, bạn lựa chọn get_text, stripped_strings hoặc truy cập node con sao cho không mất cấu trúc như thế nào?
Một thuộc tính HTML bị thiếu ở một số bản ghi, bạn tổ chức xử lý mặc định, cảnh báo và kiểm chứng missingness như thế nào?
Khi một bảng HTML sử dụng rowspan và colspan, bạn ánh xạ hàng cột thành dữ liệu chuẩn mà không gán nhầm giá trị như thế nào?
Bạn xác định URL tuyệt đối cho các liên kết relative, query-only và protocol-relative từ URL gốc như thế nào?
Khi trang có thẻ base href, bạn quyết định dùng base URL nào để chuẩn hóa các đường dẫn tương đối như thế nào?
Một danh sách sản phẩm có nhiều node quảng cáo xen giữa, bạn giới hạn vùng DOM và xác minh số bản ghi thu được như thế nào?
Bạn thiết kế extractor để phân biệt giá gốc, giá khuyến mại và đơn vị tiền tệ khi chúng xuất hiện ở các phần HTML khác nhau như thế nào?
Một trường số dùng dấu phẩy thập phân hoặc dấu phân nhóm theo locale, bạn chuẩn hóa thành giá trị số có thể kiểm tra như thế nào?
Bạn xử lý chuỗi ngày giờ được hiển thị theo múi giờ địa phương khi nguồn không ghi rõ offset như thế nào?
Khi nội dung dùng Unicode kết hợp dấu khác nhau, bạn chuẩn hóa văn bản mà vẫn bảo toàn giá trị nguồn phục vụ đối soát như thế nào?
Bạn trích xuất các trường JSON-LD từ script application/ld+json và đối chiếu với phần HTML hiển thị như thế nào?
Một trang nhúng dữ liệu vào script JSON cạnh HTML, bạn đánh giá độ tin cậy, schema và độ ổn định của dữ liệu nhúng ra sao?
Bạn dùng XPath trong lxml để chọn phần tử theo quan hệ cha con và thuộc tính khi CSS selector không đủ diễn đạt như thế nào?
Khi lxml trả một danh sách text nodes và elements khác nhau, bạn kiểm soát kiểu kết quả để tránh lỗi chuyển đổi như thế nào?
Bạn phân biệt text được hiển thị cho người dùng với dữ liệu nằm trong aria-label, title và data-* khi chọn trường trích xuất như thế nào?
Một selector trả nhiều kết quả thay vì một giá trị duy nhất, bạn báo lỗi cardinality và lưu bằng chứng HTML tương ứng như thế nào?
Bạn thiết kế parser hoạt động với cả phiên bản trang mới và cũ nhưng vẫn phát hiện schema drift như thế nào?
Khi trang không còn phần tử theo selector chính, bạn xác định fallback hợp lý mà không tự lấp dữ liệu sai như thế nào?
Bạn kiểm thử parser với HTML fixture lưu sẵn bao gồm trường thiếu, thẻ lồng sai, whitespace và ký tự đặc biệt như thế nào?
Một trang có canonical URL khác URL truy cập ban đầu, bạn chọn identifier dùng để gộp bản ghi như thế nào?
Scrapy khác gì so với một script HTTPX kết hợp BeautifulSoup về scheduler, request queue, middleware và pipeline dữ liệu?
Bạn chọn mô hình Spider, Item và Item Pipeline trong Scrapy để tách crawl, parse, chuẩn hóa và lưu trữ như thế nào?
Khi dùng Scrapy start_requests hoặc cơ chế khởi tạo request tương ứng, bạn xác định URL đầu vào và phạm vi domain như thế nào?
Một Spider đi qua liên kết phân trang và chi tiết sản phẩm, bạn thiết kế callback, cb_kwargs và cấu trúc dữ liệu trung gian như thế nào?
Bạn vận dụng response.follow để giải quyết URL tương đối và theo dõi quan hệ cha-con của request ra sao?
Bạn cấu hình OffsiteMiddleware hoặc quy tắc domain để tránh tự phát sinh request đến nguồn ngoài phạm vi như thế nào?
Bạn thiết kế custom downloader middleware cho request headers và retry có điều kiện mà không trộn logic này vào parser như thế nào?
Một Spider cần giới hạn tải trên host, bạn phối hợp CONCURRENT_REQUESTS_PER_DOMAIN và DOWNLOAD_DELAY như thế nào?
Bạn đánh giá khi nào bật AUTOTHROTTLE_ENABLED và cách theo dõi độ trễ trước-sau để không vượt giới hạn nguồn như thế nào?
Trong Scrapy, bạn phân biệt việc Request có dont_filter với hoạt động của dupefilter và rủi ro crawl lặp như thế nào?
Một site có URL phân trang cùng query parameters khác thứ tự, bạn xác định canonical fingerprint cho request như thế nào?
Khi redirect gây thay đổi URL danh sách, bạn theo dõi redirect metadata để phân biệt URL nguồn và URL cuối như thế nào?
Bạn sử dụng Item Loader hoặc lớp chuẩn hóa riêng để xử lý text, giá, ngày và giá trị thiếu nhất quán như thế nào?
Một Item Pipeline có thao tác lưu DB chậm, bạn thiết kế backpressure hoặc chuyển giao công việc để tránh nghẽn toàn crawler như thế nào?
Bạn phân biệt extensions, downloader middleware, spider middleware và pipelines khi bổ sung quan sát hoặc logic xử lý như thế nào?
Một Spider bị dừng đột ngột, bạn đánh giá JOBDIR của Scrapy giúp lưu queue và trạng thái nào, cùng những giới hạn gì như thế nào?
Bạn phối hợp checkpoint của scheduler với trạng thái đã ghi dữ liệu để tránh mất Item trong tình huống tiến trình dừng giữa chừng như thế nào?
Khi chạy nhiều Spider đồng thời cho các nguồn khác nhau, bạn bố trí cấu hình và ngân sách request theo domain ra sao?
Bạn sử dụng thống kê Scrapy để phát hiện số response 200 tăng nhưng số Item hợp lệ lại giảm như thế nào?
Một Spider gặp trang không hợp lệ nhưng vẫn yield Item rỗng, bạn thiết kế Item validation và drop policy như thế nào?
Bạn triển khai xuất JSON Lines từ Scrapy và kiểm tra tính đầy đủ, encoding và khả năng tiếp tục import ra sao?
Bạn phân biệt crawl toàn bộ và crawl tăng dần trong Scrapy theo thay đổi URL, thời gian cập nhật và chi phí request như thế nào?
Khi cần tránh truy cập URL đã crawl, bạn kết hợp cache HTTP, dupefilter và dữ liệu phiên trước mà không bỏ sót bản ghi thay đổi như thế nào?
Bạn kiểm thử Spider bằng response giả lập và fixture thay vì phụ thuộc liên tục vào website thật như thế nào?
Một nguồn có các đường dẫn tạo vòng lặp giữa danh mục và chi tiết, bạn xác định giới hạn độ sâu và số URL theo quy tắc nào?
Bạn nhận biết một trang cần render JavaScript bằng cách so sánh HTML tải qua HTTPX với DOM sau render như thế nào?
Khi dữ liệu được trả từ API XHR/fetch mà giao diện chỉ là lớp hiển thị, bạn chọn trích xuất qua API được phép hay browser automation theo tiêu chí nào?
Trong Playwright Python, bạn tổ chức Browser, BrowserContext và Page để cô lập phiên chạy và hạn chế rò rỉ tài nguyên như thế nào?
Một trang tải dữ liệu chậm và liên tục gửi analytics, bạn chọn điều kiện chờ cụ thể nào thay vì dựa duy nhất vào networkidle như thế nào?
Bạn dùng locator dựa trên role, label hoặc thuộc tính ổn định để giảm phụ thuộc CSS class thay đổi trong Playwright ra sao?
Khi một locator khớp nhiều phần tử, bạn kiểm tra strictness và xác định đúng đối tượng mà không tùy tiện lấy phần tử đầu như thế nào?
Bạn thiết kế bước cuộn trang khi nội dung được lazy-load để có điều kiện dừng chắc chắn và tránh cuộn vô hạn như thế nào?
Một website áp dụng infinite scroll với phần tử cũ bị loại khỏi DOM, bạn lưu dữ liệu từng lượt mà không mất bản ghi như thế nào?
Bạn xử lý popup hoặc dialog xuất hiện hợp lệ trong luồng giao diện trước khi trích xuất dữ liệu như thế nào?
Khi cần click nút tải thêm dữ liệu, bạn kết hợp chờ response phù hợp và kiểm tra DOM thay vì sleep cố định như thế nào?
Một trang chuyển route bằng client-side navigation, bạn theo dõi URL và điều kiện dữ liệu sẵn sàng sau chuyển trang như thế nào?
Bạn dùng browser context tách biệt để tránh cookie, localStorage và cache của nguồn này ảnh hưởng nguồn khác như thế nào?
Một trang dùng iframe từ domain đã được phép, bạn xác định frame đúng và kiểm tra phạm vi truy cập khi thu thập như thế nào?
Khi Playwright phát hiện lỗi JavaScript trong page, bạn phân biệt lỗi frontend với việc API dữ liệu vẫn trả thành công ra sao?
Bạn thiết kế giới hạn thời gian tổng thể cho một lượt browser automation gồm navigation, wait, extraction và cleanup như thế nào?
Một trang có hơn một nghìn sản phẩm nhưng browser dùng quá nhiều RAM, bạn so sánh đóng Page/Context định kỳ với giảm phạm vi render như thế nào?
Khi cần chọn giữa Chromium, Firefox và WebKit để kiểm tra tính tương thích, bạn quyết định phạm vi engine cần chạy như thế nào?
Bạn so sánh Playwright với Selenium về locator, cơ chế chờ, hệ sinh thái driver và yêu cầu tương thích với môi trường hiện có như thế nào?
Một tổ chức đã đầu tư Selenium Grid, bạn xác định tiêu chí kỹ thuật khiến việc duy trì Selenium hoặc chuyển sang Playwright phù hợp như thế nào?
Bạn đánh giá độ ổn định của screenshot, HTML snapshot và network trace để chẩn đoán lỗi trích xuất trên trang động như thế nào?
Khi một trang yêu cầu CAPTCHA hoặc chặn tự động hóa, bạn quyết định dừng, xác minh phạm vi cho phép và tìm kênh truy cập chính thức ra sao?
Bạn kiểm thử browser extractor với trang giả lập local bao gồm tải chậm, phân trang động và lỗi API như thế nào?
Một trang hiển thị dữ liệu nhạy cảm ngoài mục tiêu sau đăng nhập, bạn thiết kế selector và logging thế nào để không thu thập nội dung ngoài phạm vi?
Bạn giảm nguy cơ browser automation vô tình nhấn nút thay đổi hoặc xóa dữ liệu khi mục tiêu chỉ là đọc trang như thế nào?
Khi nhiều nguồn có ngưỡng tải khác nhau, bạn tổ chức token bucket hoặc rate limiter riêng theo hostname như thế nào?
Một crawler có 20 worker nhưng nguồn chỉ cho phép hai request mỗi giây, bạn đảm bảo giới hạn được chia sẻ giữa các worker như thế nào?
Bạn phân biệt giới hạn số request đồng thời với giới hạn số request trên giây và khi nào cần áp dụng cả hai như thế nào?
Khi server trả hàng loạt 503 trong giờ cao điểm, bạn xác định điểm giảm tốc, tạm dừng và điều kiện phục hồi như thế nào?
Bạn thiết kế exponential backoff có jitter cho retry để không tạo các đợt request đồng loạt như thế nào?
Khi gặp một URL luôn báo 404 và một URL thỉnh thoảng báo 502, bạn xây chính sách retry khác nhau như thế nào?
Bạn giới hạn tổng số lần thử, tuổi tác vụ và thời lượng toàn job để tránh retry vô hạn như thế nào?
Một request gửi thành công nhưng response mất vì mạng đứt, bạn kiểm soát tính idempotent khi crawler có hành động ghi ở hệ thống đích như thế nào?
Bạn sử dụng circuit breaker hoặc tạm dừng toàn nguồn khi lỗi liên tục thay vì retry từng URL độc lập như thế nào?
Khi một host có latency tăng đột biến sau thay đổi giao diện, bạn xác minh nguyên nhân do selector, browser render hay server quá tải như thế nào?
Bạn thiết kế hàng đợi ưu tiên cho URL mới, URL cập nhật và URL retry mà vẫn bảo đảm tính công bằng như thế nào?
Khi crawler cần chạy lịch định kỳ, bạn tránh hai phiên crawl cùng nguồn chạy chồng và nhân đôi tải như thế nào?
Một nguồn có trang phản hồi lớn bất thường, bạn đặt giới hạn byte tải, kích thước parse và thời gian xử lý ra sao?
Bạn xử lý file robots.txt tạm thời không truy cập được mà không tự suy diễn rằng tất cả URL đều được phép như thế nào?
Khi DNS thay đổi giữa các lần request, bạn phân biệt lỗi hạ tầng tạm thời với endpoint đã chuyển chính thức như thế nào?
Bạn thiết kế bộ đo tỷ lệ lỗi, request/sec và độ trễ theo nguồn để tự phát hiện crawler đang gây áp lực quá mức như thế nào?
Khi job crawl phải chạy trong khung giờ giới hạn, bạn chọn thứ tự URL và chiến lược resume để thu thập phần quan trọng trước như thế nào?
Bạn đặt timeout browser và timeout HTTP theo ngân sách job tổng thể thay vì để mọi request chờ độc lập như thế nào?
Khi API yêu cầu xác thực định kỳ và token hết hạn, bạn làm mới token hợp lệ mà không retry vô hạn các response 401 như thế nào?
Bạn bảo vệ crawler trước HTML cực lớn, vòng redirect bất thường và số liên kết tăng bùng nổ như thế nào?
Khi một sản phẩm xuất hiện ở nhiều danh mục, bạn xây khóa định danh ổn định dựa trên source_id hoặc URL canonical như thế nào?
Bạn phân biệt duplicate URL, duplicate nội dung và duplicate thực thể nghiệp vụ khi làm sạch dữ liệu thu thập như thế nào?
Một nguồn thêm tham số theo dõi vào URL, bạn xác định quy tắc bỏ query tracking mà không xóa tham số ảnh hưởng nội dung như thế nào?
Khi một bài viết đổi tiêu đề nhưng giữ ID nguồn, bạn xử lý cập nhật bản ghi thay vì tạo trùng như thế nào?
Bạn thiết kế fingerprint nội dung có chọn lọc các trường quan trọng để phát hiện thay đổi mà không nhiễu bởi timestamp hiển thị như thế nào?
Khi bản ghi đã tồn tại nhưng một số trường mới chưa được thu thập, bạn quyết định merge, overwrite hay giữ lịch sử phiên bản như thế nào?
Một URL bị xóa ở nguồn sau vài tháng, bạn biểu diễn trạng thái không còn hoạt động mà không vội xóa dữ liệu lịch sử như thế nào?
Bạn thiết kế checkpoint cho crawler phân trang bằng cursor khi tiến trình dừng giữa lúc tải trang và ghi kết quả như thế nào?
Bạn dùng transaction hoặc upsert idempotent để hạn chế duplicate khi cùng trang bị xử lý lại sau restart như thế nào?
Một job lưu checkpoint trước khi ghi Item thành công, bạn giải thích nguy cơ mất dữ liệu và chọn thứ tự commit an toàn như thế nào?
Khi nhiều worker xử lý trùng một URL do thông điệp được phát lại, bạn dùng unique constraint hoặc khóa nghiệp vụ để đảm bảo kết quả như thế nào?
Bạn phân biệt exactly-once ở tầng nghiệp vụ với at-least-once ở tầng queue và thiết kế dedup tương ứng ra sao?
Một crawler có hàng triệu URL pending, bạn lựa chọn lưu queue bền vững và chia partition theo nguồn như thế nào?
Bạn khôi phục job đang chạy dở khi phiên bản selector hoặc schema thay đổi giữa hai lần khởi động ra sao?
Một nguồn cho phép sử dụng ETag nhưng đôi khi thay đổi dữ liệu mà không đổi header, bạn xác định lịch đối soát định kỳ như thế nào?
Bạn tổ chức lưu lịch sử bản ghi dưới dạng snapshots hoặc change events để truy vết thay đổi theo thời gian như thế nào?
Khi cần reprocess HTML đã tải bằng parser mới, bạn quyết định lưu raw HTML có giới hạn, thời hạn lưu và quyền truy cập như thế nào?
Một website đổi layout nhưng ID và dữ liệu vẫn giữ nguyên, bạn xây test hồi quy để bảo đảm không tạo hàng nghìn bản ghi mới như thế nào?
Bạn định nghĩa ranh giới giữa job run ID, page fetch ID và entity ID để theo dõi tiến độ và dữ liệu không trùng như thế nào?
Khi cùng nguồn có bản ghi phiên bản ngôn ngữ khác nhau, bạn xây identity key và quy tắc hợp nhất bản dịch như thế nào?
Bạn thiết kế schema dữ liệu chuẩn có trường bắt buộc, optional, kiểu dữ liệu và đơn vị đo như thế nào trước khi trích xuất?
Một extractor trả giá sản phẩm bằng chuỗi có cả tiền tệ và dấu phân cách địa phương, bạn xác nhận chuyển đổi số không làm mất ngữ nghĩa như thế nào?
Khi một trang chỉ có 20 sản phẩm thay vì 200 như thông lệ, bạn dùng kiểm tra kỳ vọng và cảnh báo để phát hiện thu thập thiếu như thế nào?
Bạn đánh giá coverage của các trường dữ liệu theo từng nguồn, phiên bản extractor và thời điểm chạy như thế nào?
Một trường description có thể trống hợp lệ, bạn phân biệt missing do nguồn, giá trị rỗng hợp lệ và lỗi selector như thế nào?
Bạn lưu URL nguồn, thời điểm fetch, thời điểm parse và phiên bản extractor để truy vết mỗi bản ghi như thế nào?
Khi metadata công bố ngày cập nhật khác thời điểm tải trang, bạn phân biệt source_updated_at và collected_at trong schema như thế nào?
Một trang có giá trị xuất hiện trong HTML và JSON-LD khác nhau, bạn xác định luật ưu tiên và cách ghi lại bất đồng nguồn như thế nào?
Bạn thiết kế validation cho các ràng buộc liên trường như giá khuyến mại không lớn hơn giá gốc trong ngữ cảnh phù hợp như thế nào?
Khi cùng thực thể có hai nguồn công khai báo dữ liệu khác nhau, bạn giữ provenance và giải quyết conflict theo quy tắc nào?
Bạn lấy mẫu thủ công một tỷ lệ bản ghi theo mức rủi ro và thay đổi nguồn để kiểm chứng độ chính xác của parser ra sao?
Một batch trả số item hợp lệ bằng không dù tải trang thành công, bạn xây quality gate chặn xuất dữ liệu sai như thế nào?
Bạn nhận biết sự thay đổi schema bằng thống kê độ thiếu, phân phối độ dài và số giá trị bất thường so với lịch sử như thế nào?
Khi số lượng duplicate tăng đột biến, bạn xác định đó là thay đổi nguồn, lỗi chuẩn hóa URL hay lỗi khóa định danh như thế nào?
Bạn thiết kế dead-letter queue cho trang parse thất bại và lưu đủ bối cảnh để xử lý lại an toàn như thế nào?
Một trang tải về bị chèn nội dung lỗi tạm thời, bạn tránh ghi đè dữ liệu tốt trước đó bằng bản ghi rỗng như thế nào?
Bạn xây báo cáo độ tin cậy theo nguồn gồm fetch success, parse success, entity completeness và freshness như thế nào?
Khi cần xuất CSV từ dữ liệu web có xuống dòng hoặc dấu phân cách trong trường, bạn bảo đảm escape và encoding chính xác như thế nào?
Một giá trị được chuẩn hóa nhưng người dùng yêu cầu đối soát bản gốc, bạn lưu raw_value và normalized_value theo chính sách nào?
Bạn quản lý phiên bản extractor và schema để tái lập kết quả từ cùng một HTML fixture như thế nào?
Khi kết quả phải dùng cho phân tích thống kê, bạn đánh giá bias do phân trang, xếp hạng, lỗi chọn mẫu và thay đổi thuật toán nguồn như thế nào?
Bạn xây tiêu chí nghiệm thu dữ liệu gồm tính đầy đủ, nhất quán, trùng lặp và dấu vết nguồn ở mức có thể đo được như thế nào?
Bạn tổ chức package Python cho transport, extractor, validation, persistence và orchestration để có thể kiểm thử riêng từng lớp như thế nào?
Khi dùng HTTPX, BeautifulSoup và Playwright trong một hệ thống, bạn tách interface tải trang khỏi interface trích xuất để thay backend như thế nào?
Một crawler chỉ chạy trên máy cá nhân nhưng phải triển khai định kỳ, bạn xác định dependencies, môi trường và cấu hình secrets thế nào?
Bạn thiết kế logging có correlation ID cho từng URL và job mà không ghi token, cookie hay thông tin cá nhân ngoài phạm vi như thế nào?
Khi crawler chạy trong container bị giới hạn RAM và CPU, bạn đo đạc các bottleneck của browser, parser và queue như thế nào?
Bạn so sánh triển khai đồng bộ, asyncio và nhiều process đối với pipeline tải I/O-bound và parse CPU-bound như thế nào?
Một parser lxml xử lý HTML nặng và làm event loop bị chặn, bạn quyết định dùng thread hoặc process worker như thế nào?
Khi job định kỳ có thể mất nhiều giờ, bạn thiết kế health checks, heartbeats và cảnh báo không tiến triển ra sao?
Bạn xác định metrics về độ trễ end-to-end từ URL được lên lịch tới khi Item ghi thành công như thế nào?
Khi lưu dữ liệu vào cơ sở dữ liệu, bạn thiết kế batching và transaction mà vẫn bảo đảm không mất checkpoint như thế nào?
Một lệnh chạy crawler vô tình bị gọi hai lần trong CI, bạn dùng job lock và identity để tránh thu thập trùng như thế nào?
Bạn kiểm thử HTTP retry bằng fake server trả tuần tự 429, 500 và 200 để xác minh backoff và giới hạn thử như thế nào?
Bạn tạo fixture HTML cho hai biến thể layout của cùng nguồn và kiểm tra selector giữ đúng giá trị trường như thế nào?
Bạn thiết kế integration test cho Scrapy Spider với trang local có liên kết, redirect, phân trang và lỗi mạng như thế nào?
Một Playwright test chập chờn vì animation và lazy load, bạn thay sleep cứng bằng điều kiện chờ xác định như thế nào?
Bạn kiểm chứng không crawler nào gửi request ra ngoài domain được phép bằng cách quan sát URL thực tế trong test như thế nào?
Bạn thiết kế load test chỉ trên server giả lập do tổ chức kiểm soát để đo tốc độ và giới hạn tải của crawler như thế nào?
Khi version của BeautifulSoup, lxml hoặc browser engine thay đổi, bạn chạy regression suite để phát hiện khác biệt kết quả parse như thế nào?
Bạn tổ chức baseline về số request, số item, tỷ lệ lỗi và bộ nhớ để so sánh các bản phát hành crawler như thế nào?
Một deploy mới làm số bản ghi giảm nhưng không phát sinh exception, bạn sử dụng alert và rollback criteria như thế nào?
Bạn điều tra một bản ghi sai bằng cách truy từ output qua version extractor, source URL, response snapshot và log job như thế nào?
Bạn phân biệt lỗi mạng, lỗi định dạng HTML, lỗi dữ liệu nghiệp vụ và lỗi lưu trữ để thiết kế dashboard vận hành như thế nào?
Khi nhóm cần thay website nguồn, bạn lập kế hoạch di chuyển extractor và tái đối soát dữ liệu cũ với nguồn mới như thế nào?
Bạn bảo vệ hệ thống lưu trữ trước nội dung HTML không tin cậy được thu thập bằng cách tách xử lý, sanitize khi hiển thị và giới hạn tài nguyên như thế nào?
Một crawler hoàn tất 100% URL nhưng chất lượng dữ liệu không đạt, bạn định nghĩa điều kiện thành công ở cấp job khác với hoàn tất queue như thế nào?
