# Kiểm tra xác thực bot và phân biệt truy cập tự động giả mạo

Website thường nhận yêu cầu từ nhiều loại bot: crawler của công cụ tìm kiếm, công cụ kiểm tra SEO, dịch vụ giám sát, trình tạo bản xem trước liên kết và các chương trình tự động khác. Bên cạnh những bot hợp lệ, máy chủ còn có thể nhận truy cập giả mạo danh tính crawler, bot thu thập dữ liệu không mong muốn hoặc chương trình tự động dò tìm tài nguyên.

Một yêu cầu có User-Agent tự nhận là Googlebot hoặc Bingbot chưa chứng minh đó là crawler thật. User-Agent là chuỗi do bên gửi yêu cầu khai báo và có thể bị giả mạo. Nếu website cho phép, chặn hoặc ưu tiên truy cập chỉ dựa trên chuỗi này, quản trị viên có thể vô tình mở cửa cho bot giả hoặc chặn crawler hợp lệ.

Kiểm tra xác thực bot cần kết hợp danh tính được công bố bởi nhà cung cấp, địa chỉ IP nguồn, reverse DNS, forward DNS, dải IP chính thức và ngữ cảnh hành vi trong log. Sau khi xác minh, cần phân loại rõ crawler tìm kiếm, fetcher đặc biệt, bot của bên thứ ba và truy cập tự động chưa xác định để lựa chọn cách xử lý phù hợp.

Bài học này thuộc chương **Thu thập dữ liệu** của dịch vụ **SEO_FUNDAMENTALS**. Nội dung hướng dẫn cách nhận diện bot, xác minh Googlebot và Bingbot, kiểm tra bot của bên thứ ba, đọc log, phát hiện User-Agent giả mạo, cấu hình biện pháp bảo vệ và theo dõi tác động đến khả năng thu thập dữ liệu.

## 1. Vì sao cần xác thực bot?

Bot có thể truy cập website với tần suất và phạm vi lớn hơn người dùng thông thường. Việc nhận diện đúng giúp đội SEO và kỹ thuật biết yêu cầu nào đến từ crawler cần phục vụ, yêu cầu nào là công cụ tự động hợp lệ và yêu cầu nào cần hạn chế.

### Lợi ích với SEO và vận hành

- Tránh chặn nhầm crawler tìm kiếm hợp lệ bằng WAF, firewall hoặc rate limit.
- Phát hiện chương trình giả mạo User-Agent để vượt quy tắc truy cập.
- Hiểu crawler đang truy cập URL nào, nhận mã phản hồi nào và có gặp lỗi không.
- Phân biệt lượt crawl của công cụ tìm kiếm với bot kiểm tra SEO hoặc bot giám sát.
- Giảm tải do truy cập tự động không mong muốn.
- Hạn chế dữ liệu log và báo cáo bị diễn giải sai.
- Điều tra các đợt tăng request bất thường và những đường dẫn bị dò quét.

Bot giả mạo thường là vấn đề vận hành, bảo mật và chất lượng dữ liệu. Không nên mặc định mọi request tự động đều ảnh hưởng trực tiếp đến thứ hạng tìm kiếm. Tác động SEO thường xuất hiện gián tiếp khi bot gây quá tải, làm máy chủ trả lỗi cho crawler hợp lệ, hoặc khi quy tắc chặn nhầm ngăn công cụ tìm kiếm truy cập nội dung.

### Vì sao không thể chỉ nhìn User-Agent?

User-Agent là một trường trong HTTP request, ví dụ chuỗi có chứa tên Googlebot. Máy khách có thể tự đặt giá trị này. Một chương trình thu thập dữ liệu không chính thức có thể khai báo giống crawler thật để được miễn giới hạn hoặc được phục vụ nội dung đặc biệt.

Ngược lại, không phải mọi bot hợp lệ đều dùng một chuỗi User-Agent duy nhất. Nhà cung cấp có thể có nhiều loại crawler, fetcher và công cụ kiểm tra với tên gọi khác nhau. Vì vậy, cần xác minh theo đúng loại bot và tài liệu chính thức của nhà cung cấp.

## 2. Phân biệt các nhóm bot thường gặp

Trước khi xác thực, hãy xác định loại truy cập tự động mà website đang nhận. Mỗi nhóm có mục đích, danh tính và cách xử lý khác nhau.

| Nhóm | Mục đích | Ví dụ | Cách quản lý |
|---|---|---|---|
| Crawler công cụ tìm kiếm | Khám phá và thu thập nội dung để phục vụ tìm kiếm | Googlebot, Bingbot | Xác minh danh tính và bảo đảm truy cập phù hợp |
| Crawler đặc biệt của công cụ tìm kiếm | Phục vụ một sản phẩm hoặc tác vụ riêng | Crawler quảng cáo, kiểm tra nội dung hoặc tài nguyên | Xác minh theo nhóm crawler và phạm vi công bố |
| Fetcher do người dùng kích hoạt | Lấy nội dung sau một hành động cụ thể của người dùng | Trình tạo bản xem trước, công cụ kiểm tra URL | Phân biệt với crawler tìm kiếm thông thường |
| Bot của công cụ SEO | Thu thập dữ liệu để phân tích backlink, thứ hạng hoặc website | Crawler của nhà cung cấp SEO | Kiểm tra chính sách sử dụng và giới hạn truy cập |
| Bot giám sát | Kiểm tra uptime, tốc độ hoặc trạng thái dịch vụ | Health check, monitor | Cho phép theo phạm vi cần thiết |
| Bot nội bộ | Tác vụ kiểm tra hoặc đồng bộ do doanh nghiệp vận hành | Kiểm tra sitemap, kiểm tra liên kết | Quản lý bằng danh tính và hạ tầng nội bộ |
| Bot không xác định | Truy cập tự động nhưng chưa xác minh được chủ sở hữu | Script thu thập dữ liệu không rõ nguồn | Theo dõi, giới hạn hoặc điều tra |
| Bot giả mạo | Tự nhận là một crawler hoặc dịch vụ khác | User-Agent giả Googlebot | Không tin danh tính khai báo; xác minh độc lập |

### Crawler, fetcher và bot không đồng nghĩa

Crawler tìm kiếm thường tự động khám phá URL theo lịch và tín hiệu của hệ thống. Fetcher do người dùng kích hoạt có thể truy cập URL sau khi người dùng yêu cầu xem trước hoặc kiểm tra nội dung. Crawler đặc biệt có thể chỉ truy cập một số loại tài nguyên hoặc phục vụ sản phẩm riêng.

Nếu chỉ cho phép một danh sách IP của crawler tìm kiếm thông thường, website có thể chặn nhầm fetcher hợp lệ. Ngược lại, nếu cho phép tất cả yêu cầu có tên nhà cung cấp trong User-Agent, bot giả có thể lợi dụng quy tắc đó.

Hãy xác định mục đích và loại bot trước khi tạo quy tắc allowlist hoặc blocklist.

## 3. Hiểu các tín hiệu nhận diện bot

Không có một trường đơn lẻ nào luôn đủ để xác minh danh tính bot. Nên kết hợp nhiều tín hiệu và kiểm tra chúng theo nguồn chính thức.

### User-Agent

User-Agent cho biết ứng dụng hoặc crawler tự khai báo trong request. Trường này hữu ích để phân loại ban đầu:

- Tìm request có chuỗi nhận diện crawler.
- Nhóm log theo tên bot được khai báo.
- So sánh với loại nội dung và hành vi dự kiến.
- Phát hiện một IP gửi nhiều User-Agent không nhất quán.

Nhưng User-Agent không phải bằng chứng xác thực. Không cấp quyền truy cập đặc biệt chỉ vì chuỗi này chứa tên Googlebot, Bingbot hoặc một nhà cung cấp SEO.

### Địa chỉ IP nguồn

IP nguồn cho biết địa chỉ mạng gửi request mà máy chủ hoặc lớp proxy ghi nhận. Các nhà cung cấp crawler có thể công bố dải IP hoặc cơ chế xác minh riêng.

Cần phân biệt:

- IP của máy khách thực tế.
- IP của reverse proxy hoặc CDN kết nối đến origin.
- IP được ghi trong header chuyển tiếp.
- IP do ứng dụng tự suy ra.

Nếu website đứng sau CDN hoặc load balancer, log origin có thể chỉ hiển thị IP của hạ tầng trung gian. Hãy dùng trường IP khách hàng do proxy đáng tin cậy cung cấp và chỉ tin header chuyển tiếp khi request thực sự đi qua proxy đó. Không tin một header như X-Forwarded-For từ bất kỳ kết nối Internet nào, vì bên gửi có thể tự đặt giá trị.

### Reverse DNS

Reverse DNS tra cứu bản ghi PTR từ địa chỉ IP để tìm tên máy chủ tương ứng. Ví dụ, khi kiểm tra một IP được cho là crawler, quản trị viên có thể truy vấn tên miền ngược mà chủ sở hữu dải IP công bố.

Reverse DNS là một bước xác minh, không nên dừng lại ở việc nhìn thấy một tên miền có vẻ hợp lệ. Cần kiểm tra tên miền đó có đúng hậu tố chính thức hay không và thực hiện forward DNS để xác nhận.

### Forward DNS

Forward DNS tra cứu tên máy chủ vừa tìm được để lấy địa chỉ IP. Kết quả cần chứa lại IP nguồn ban đầu. Quy trình reverse rồi forward giúp kiểm tra mối quan hệ giữa IP và tên máy chủ.

Ví dụ về nguyên tắc:

1. IP nguồn được reverse lookup thành một hostname.
2. Hostname phải kết thúc bằng hậu tố chính thức được nhà cung cấp quy định.
3. Tra cứu hostname theo chiều thuận.
4. Kết quả A hoặc AAAA phải chứa IP nguồn ban đầu.

Không xác thực bằng cách tìm một chuỗi con trong hostname. Ví dụ, tên có chứa chữ googlebot ở giữa nhưng kết thúc bằng một tên miền khác không chứng minh nó thuộc Google. Hãy kiểm tra ranh giới tên miền và hậu tố chính xác.

### Dải IP chính thức

Một số nhà cung cấp công bố danh sách dải IP cho crawler hoặc nhóm fetcher. Có thể đối chiếu IP nguồn với các dải này thay cho hoặc kết hợp với phương pháp DNS, tùy hướng dẫn chính thức.

Danh sách cần được lấy từ nguồn của chính nhà cung cấp và cập nhật theo cơ chế công bố của họ. Không sao chép một danh sách IP cũ vào cấu hình lâu dài rồi xem đó là dữ liệu bất biến.

### Tín hiệu từ CDN hoặc WAF

Một số CDN và nền tảng bảo vệ bot cung cấp trường đánh dấu bot đã xác minh hoặc phân loại bot. Tín hiệu này có thể hữu ích nếu được tạo bởi hạ tầng đáng tin cậy và không thể bị người gửi bên ngoài tự đặt.

Cần kiểm tra tài liệu của nhà cung cấp để biết:

- Trường nào thể hiện bot đã xác minh.
- Trường có được ghi ở edge log hay origin log.
- Giá trị có bị ghi đè bởi header từ client không.
- Danh mục bot bao gồm crawler nào.
- Dữ liệu có thể chậm hoặc thiếu trong một số tình huống không.

Không coi một header có tên giống verified bot là đáng tin nếu chưa xác minh nơi tạo và cách bảo vệ header đó.

## 4. Quy trình xác minh Googlebot

Google công bố cách xác minh crawler của mình. Hai cách phổ biến là reverse DNS kết hợp forward DNS, hoặc đối chiếu địa chỉ IP với dải IP chính thức tương ứng.

### Cách 1: Reverse DNS rồi forward DNS

Quy trình tổng quát:

1. Lấy IP nguồn thực tế của request từ log đáng tin cậy.
2. Tra cứu PTR của IP đó.
3. Kiểm tra hostname có đúng hậu tố được Google quy định cho loại crawler đang xác minh hay không.
4. Tra cứu hostname theo chiều thuận.
5. Kiểm tra kết quả trả về có chứa đúng IP nguồn ban đầu.
6. Ghi kết quả, thời điểm kiểm tra và loại crawler.

Tài liệu hiện hành của Google phân biệt các nhóm request và mẫu hostname cụ thể. Không nên chỉ kiểm tra xem hostname có chứa hoặc kết thúc chung chung bằng google.com hay googleusercontent.com.

| Nhóm request | Mẫu reverse DNS được Google công bố | Danh sách IP tương ứng |
|---|---|---|
| Common crawlers, gồm Googlebot | crawl-...googlebot.com hoặc geo-crawl-...geo.googlebot.com | common-crawlers.json |
| Special-case crawlers, ví dụ AdsBot | rate-limited-proxy-...google.com | special-crawlers.json |
| User-triggered fetchers | ...gae.googleusercontent.com hoặc google-proxy-...google.com | user-triggered-fetchers.json, user-triggered-fetchers-google.json và user-triggered-agents.json |

Với user-triggered fetchers, Google phân biệt các IP do người dùng kích hoạt từ dịch vụ bên ngoài với các fetcher do Google kiểm soát. Hãy chọn đúng danh sách IP và mẫu hostname cho loại request. Không allowlist toàn bộ miền googleusercontent.com; chỉ chấp nhận mẫu cụ thể được tài liệu nêu, chẳng hạn hostname thuộc gae.googleusercontent.com, cùng kết quả xác minh tương ứng.

Kiểm tra ranh giới và mẫu hostname đầy đủ. Một tên như googlebot.com.example.net không thuộc googlebot.com; một hostname chỉ chứa chữ googlebot ở giữa cũng không đủ điều kiện xác minh.

### Cách 2: Đối chiếu dải IP do Google công bố

Google công bố các danh sách IP riêng cho những nhóm crawler hoặc fetcher khác nhau. Khi sử dụng phương pháp này:

- Chọn đúng danh sách cho loại crawler cần xác minh.
- Đối chiếu IP nguồn với dải IPv4 hoặc IPv6.
- Cập nhật danh sách theo nguồn công bố chính thức.
- Không dùng danh sách crawler thông thường thay cho danh sách crawler đặc biệt hoặc fetcher do người dùng kích hoạt.
- Ghi lại phiên bản hoặc thời điểm lấy dữ liệu nếu dùng để audit.

Không nên hardcode một vài IP ví dụ trong firewall. Các dải có thể thay đổi và có thể có nhiều nhóm địa chỉ khác nhau.

### Các loại Google request cần phân biệt

Không phải mọi request từ hạ tầng Google đều là Googlebot tìm kiếm thông thường. Có thể có crawler đặc biệt hoặc fetcher được kích hoạt bởi hành động của người dùng hay sản phẩm khác.

Khi thấy User-Agent có tên Google, hãy xác định:

- Tên crawler hoặc fetcher được khai báo.
- Mục đích truy cập.
- Danh sách IP hoặc hậu tố DNS áp dụng cho nhóm đó.
- Phạm vi URL mà nhóm đó cần truy cập.
- Quy tắc robots hoặc chính sách truy cập liên quan.

Nếu không xác định được nhóm, hãy tra cứu tài liệu crawler chính thức của Google trước khi thay đổi allowlist.

Lưu ý thêm về robots.txt: common crawlers tuân thủ robots.txt khi crawl tự động; special-case crawlers có thể tuân thủ hoặc không tùy chức năng; user-triggered fetchers bỏ qua robots.txt vì request được kích hoạt bởi người dùng. Vì vậy, xác minh danh tính và xác định loại request trước khi suy ra quy tắc crawl.

## 5. Quy trình xác minh Bingbot

Bing cũng có hướng dẫn xác minh crawler. Cách phổ biến là reverse DNS rồi forward DNS.

### Các bước xác minh

1. Lấy IP nguồn thực tế của request.
2. Reverse lookup để tìm hostname PTR.
3. Kiểm tra hostname có kết thúc bằng hậu tố chính thức của Bingbot, thường là search.msn.com, theo tài liệu hiện hành của Microsoft.
4. Forward lookup hostname.
5. Xác nhận kết quả phân giải có chứa IP nguồn ban đầu.
6. Ghi nhận kết quả và đối chiếu với hướng dẫn Bing Webmaster Tools.

Không chỉ kiểm tra chuỗi User-Agent có chứa Bingbot. Một script có thể tự khai báo như vậy mà không thuộc hạ tầng Microsoft.

Microsoft cũng cung cấp công cụ Verify Bingbot trong Bing Webmaster Tools và một phiên bản công khai để kiểm tra IP trong các trường hợp cần xác minh riêng lẻ. Khi DNS không cho kết quả rõ ràng, hãy dùng công cụ chính thức này và lưu kết quả kiểm tra. Không dùng danh sách IP tổng hợp từ bên thứ ba làm bằng chứng duy nhất hoặc hardcode dải IP không có nguồn Microsoft xác nhận vào firewall.

### Khi DNS không cho kết quả rõ ràng

Nếu không có PTR, hostname không đúng hậu tố hoặc forward lookup không trả lại IP ban đầu, không nên xác nhận request là Bingbot. Ghi nhận là chưa xác minh và kiểm tra bằng công cụ Verify Bingbot hoặc tài liệu hiện hành của Microsoft.

Không tự tạo ngoại lệ chỉ vì request có tần suất thấp hoặc chỉ truy cập một vài URL.

## 6. Xác minh bot của công cụ SEO và dịch vụ bên thứ ba

Các công cụ SEO, dịch vụ giám sát và bot kiểm tra website có thể cần truy cập để cung cấp chức năng cho khách hàng. Chúng không phải crawler tìm kiếm của Google hoặc Bing.

### Xác minh theo nhà cung cấp

Với từng dịch vụ:

- Xác định tên sản phẩm và mục đích crawler.
- Tìm tài liệu chính thức mô tả User-Agent và IP.
- Kiểm tra nhà cung cấp có công bố dải IP hoặc công cụ xác minh không.
- Kiểm tra hostname reverse DNS nếu nhà cung cấp có hướng dẫn.
- Đối chiếu với hợp đồng hoặc cấu hình sử dụng dịch vụ.
- Xác định phạm vi URL và tần suất truy cập cần thiết.
- Ghi người sở hữu và thời điểm review lại.

Không suy ra danh tính từ một chuỗi User-Agent hoặc hostname không được xác nhận trong tài liệu của nhà cung cấp.

### Có nên cho phép mọi crawler SEO?

Không nhất thiết. Doanh nghiệp có thể cho phép crawler của nhà cung cấp đang sử dụng, giới hạn tốc độ hoặc chỉ cho phép truy cập những khu vực cần thiết. Với dịch vụ không còn sử dụng, hãy xem lại quy tắc allowlist để tránh duy trì quyền truy cập không cần thiết.

Nếu nhà cung cấp không công bố cách xác minh đủ tin cậy, hãy phân loại là bot bên thứ ba chưa xác minh và dùng chính sách giới hạn phù hợp thay vì gắn nhãn crawler chính thức.

## 7. Thực hiện reverse DNS và forward DNS

Có thể dùng công cụ dòng lệnh để kiểm tra một IP trong log. Các lệnh dưới đây là mẫu; thay placeholder bằng IP và hostname lấy từ dữ liệu thực tế.

### Trên Linux hoặc macOS

~~~bash
# Reverse lookup: IP -> hostname PTR
dig -x <IP_NGUON> +short

# Forward lookup: hostname -> IPv4
dig <TEN_MIEN_PTR> A +short

# Forward lookup: hostname -> IPv6
dig <TEN_MIEN_PTR> AAAA +short
~~~

### Trên Windows

~~~powershell
# Reverse lookup
nslookup <IP_NGUON>

# Forward lookup
nslookup <TEN_MIEN_PTR>
~~~

### Cách đọc kết quả

Giả sử một request tự nhận là crawler của nhà cung cấp X:

- Reverse lookup trả về một hostname.
- Hostname phải kết thúc bằng hậu tố chính thức của nhà cung cấp X.
- Forward lookup hostname trả về một hoặc nhiều địa chỉ IP.
- Trong kết quả phải có đúng IP nguồn đã kiểm tra.

Nếu hostname có hậu tố đúng nhưng forward lookup không trả lại IP nguồn, quy trình xác minh không đạt. Nếu không có PTR hoặc DNS tạm thời lỗi, hãy ghi trạng thái chưa xác minh và thử lại theo chính sách vận hành; không tự kết luận đó là bot hợp lệ.

### Xử lý nhiều bản ghi và IPv6

Một hostname có thể phân giải ra nhiều địa chỉ. Chỉ cần kiểm tra IP nguồn có nằm trong tập kết quả hợp lệ theo hướng dẫn của nhà cung cấp hay không.

Với IPv6, cần kiểm tra bản ghi AAAA và địa chỉ nguồn đúng định dạng. Không bỏ qua IPv6 trong khi firewall hoặc CDN vẫn nhận request qua IPv6.

### Tránh tra cứu DNS đồng bộ trên mọi request

Reverse và forward DNS có thể thêm độ trễ và tạo tải nếu thực hiện trực tiếp trong đường xử lý request. Với hệ thống production, nên:

- Thu thập IP và User-Agent trong log.
- Xác minh bất đồng bộ hoặc qua tác vụ nền.
- Cache kết quả theo TTL hợp lý.
- Làm mới khi dữ liệu DNS hoặc dải IP thay đổi.
- Ghi thời điểm và nguồn xác minh.
- Có trạng thái chưa xác minh khi DNS timeout hoặc lỗi.

Không nên để một lần DNS lỗi khiến hệ thống cho phép hoặc chặn vĩnh viễn một địa chỉ.

## 8. Đảm bảo lấy đúng IP khách hàng khi website dùng CDN hoặc proxy

Một lỗi phổ biến là xác minh nhầm IP của CDN thay vì IP crawler thực tế. Khi website dùng reverse proxy, load balancer hoặc CDN, origin thường nhận kết nối từ hạ tầng trung gian.

### Phân biệt các lớp IP

- **Client/source IP:** IP của crawler hoặc máy khách gửi request đến edge.
- **Edge IP:** IP của CDN hoặc proxy kết nối đến máy chủ gốc.
- **Origin IP:** IP máy chủ website nhận kết nối.
- **Forwarded IP:** IP được ghi trong header do proxy chuyển tiếp.

Nếu lấy edge IP để tra cứu Googlebot, kết quả sẽ xác minh CDN chứ không xác minh crawler.

### Quy tắc an toàn

1. Xác định proxy nào được tin cậy.
2. Chỉ nhận header IP khách hàng từ proxy đó.
3. Cấu hình origin không cho phép truy cập trực tiếp nếu kiến trúc yêu cầu chỉ đi qua CDN.
4. Không tin header chuyển tiếp từ kết nối không qua proxy đáng tin.
5. Dùng log edge để đối chiếu client IP, User-Agent và verdict bot.
6. Ghi rõ trường IP nào được dùng cho xác minh.

### Ví dụ

Một request đến CDN từ IP của crawler, sau đó CDN kết nối đến origin bằng IP của chính CDN. Log origin chỉ ghi IP CDN. Nếu nhóm vận hành dùng IP này để reverse DNS, họ có thể kết luận sai rằng request không phải Googlebot.

Cách xử lý là dùng trường client IP do CDN xác nhận hoặc log edge tương ứng. Không tự lấy giá trị đầu tiên trong X-Forwarded-For nếu không biết header được tạo và bảo vệ như thế nào.

## 9. Phân tích log để phát hiện bot giả mạo

Sau khi có tín hiệu danh tính, cần xem hành vi request để phân loại và xác định mức độ ảnh hưởng.

### Trường log nên có

| Trường | Mục đích |
|---|---|
| Timestamp | Xác định thời điểm và tần suất |
| Client IP | Địa chỉ nguồn đáng tin cậy |
| User-Agent | Danh tính do client khai báo |
| Host | Website hoặc hostname được yêu cầu |
| Path/query | URL và tham số được truy cập |
| HTTP method | GET, HEAD, POST hoặc phương thức khác |
| Status code | Phản hồi của máy chủ |
| Response time | Thời gian xử lý |
| Bytes sent | Dung lượng phản hồi |
| Referrer | Nguồn giới thiệu nếu có |
| Edge/WAF action | Cho phép, challenge, rate limit hoặc block |
| Bot verification | Kết quả xác minh và phương pháp |
| ASN/network | Thông tin mạng để điều tra bổ sung |
| Request ID | Ghép log giữa CDN, proxy và origin |

Không phải mọi hệ thống đều cần lưu tất cả trường. Chỉ thu thập dữ liệu phục vụ vận hành, bảo mật và đo lường; áp dụng chính sách bảo vệ và thời hạn lưu log của doanh nghiệp.

### Dấu hiệu cần điều tra

- User-Agent tự nhận là crawler chính thức nhưng IP không vượt qua xác minh.
- Một IP thay đổi liên tục giữa nhiều User-Agent không liên quan.
- Tần suất request tăng đột biến so với hành vi nền.
- Truy cập hàng loạt URL tham số, bộ lọc hoặc trang tìm kiếm nội bộ.
- Liên tục thử URL không tồn tại hoặc đường dẫn quản trị.
- Gửi phương thức HTTP không phù hợp với chức năng trang.
- Tạo nhiều request có mẫu lặp, bỏ qua cache hoặc tải tài nguyên quá mức.
- Truy cập các khu vực không cần cho chức năng crawler đã khai báo.
- Nguồn IP, hostname và danh tính khai báo mâu thuẫn nhau.

Các dấu hiệu hành vi chỉ là tín hiệu điều tra. Một crawler hợp lệ có thể tạo nhiều request, truy cập URL lỗi hoặc thay đổi IP theo hạ tầng. Không chặn chỉ dựa trên một dấu hiệu như tốc độ cao hay ASN của trung tâm dữ liệu.

### So sánh hành vi với danh tính

| Danh tính khai báo | Xác minh DNS/IP | Hành vi | Cách phân loại ban đầu |
|---|---|---|---|
| Googlebot | Đạt | Phù hợp | Googlebot đã xác minh |
| Googlebot | Không đạt | Bất thường | User-Agent giả mạo hoặc chưa xác minh |
| Bingbot | Đạt | Phù hợp | Bingbot đã xác minh |
| Bot SEO bên thứ ba | Đạt theo tài liệu nhà cung cấp | Trong phạm vi đã thỏa thuận | Crawler bên thứ ba đã xác minh |
| Không khai báo bot | Không xác minh | Tự động và lặp lại | Bot chưa xác định |
| User-Agent trình duyệt | Không xác minh | Hành vi giống script | Có thể là tự động giả dạng người dùng |

## 10. Phân loại kết quả xác minh

Dùng trạng thái rõ ràng giúp nhóm kỹ thuật và SEO trao đổi nhất quán.

### Các trạng thái gợi ý

| Trạng thái | Ý nghĩa | Hướng xử lý |
|---|---|---|
| Verified search crawler | Đã xác minh thuộc crawler tìm kiếm theo tài liệu chính thức | Cho phép crawl trong phạm vi hợp lý và theo robots |
| Verified special crawler/fetcher | Đã xác minh thuộc nhóm crawler hoặc fetcher đặc biệt | Áp dụng chính sách theo mục đích và phạm vi |
| Verified third-party bot | Đã xác minh bot của nhà cung cấp bên thứ ba | Cho phép hoặc giới hạn theo nhu cầu dịch vụ |
| Internal automation | Bot nội bộ được doanh nghiệp quản lý | Xác thực bằng cơ chế nội bộ |
| Unverified claimed crawler | Tự nhận là crawler nhưng chưa vượt qua xác minh | Không cấp quyền đặc biệt chỉ dựa trên User-Agent |
| Unknown automation | Có dấu hiệu tự động nhưng chưa xác định chủ sở hữu | Theo dõi, giới hạn hoặc điều tra |
| Suspected abusive bot | Có hành vi gây tải, dò quét hoặc vi phạm chính sách | Dùng WAF, rate limit hoặc block theo bằng chứng |
| Human/normal client | Không có bằng chứng cho thấy là bot | Xử lý theo quy tắc người dùng thông thường |

### Phân biệt chưa xác minh với giả mạo đã xác nhận

Không có PTR hoặc DNS timeout không nhất thiết chứng minh bên gửi cố tình giả mạo. Có thể có lỗi DNS, dữ liệu chưa cập nhật hoặc giới hạn của môi trường ghi log.

Nên dùng:

- **Chưa xác minh:** chưa đủ bằng chứng để xác nhận danh tính.
- **Không vượt qua xác minh:** bằng chứng hiện tại không khớp quy trình của nhà cung cấp.
- **Giả mạo có căn cứ:** User-Agent nhận là crawler cụ thể nhưng IP/hostname không phù hợp, kết hợp với bằng chứng bổ sung.
- **Truy cập lạm dụng:** hành vi gây hại hoặc vi phạm chính sách đã được xác định.

Cách phân loại này giúp tránh kết luận quá mức và giảm nguy cơ chặn nhầm.

## 11. Ví dụ: request tự nhận là Googlebot

Giả sử log ghi nhận một request có User-Agent chứa Googlebot. Đội vận hành cần quyết định có đưa IP vào allowlist hay không.

### Dữ liệu cần thu thập

| Trường | Giá trị minh họa |
|---|---|
| User-Agent | Chuỗi tự nhận Googlebot |
| Client IP | 203.0.113.42 |
| URL | /san-pham/quan-ly-kho/ |
| Status | 200 |
| Request rate | 12 request/giây trong một khoảng ngắn |
| Reverse DNS | Chưa kiểm tra |
| Forward DNS | Chưa kiểm tra |
| IP range | Chưa đối chiếu |

Địa chỉ 203.0.113.42 thuộc dải dành cho tài liệu minh họa, không phải IP crawler thật. Bảng chỉ mô tả cách ghi nhận dữ liệu.

### Trường hợp A: xác minh đạt

- Reverse DNS trả về hostname thuộc hậu tố được Google công bố cho loại crawler đó.
- Forward DNS của hostname trả lại IP nguồn.
- Hoặc IP nguồn khớp dải IP chính thức tương ứng.
- Loại crawler được xác định đúng.
- Hành vi và phạm vi request không có dấu hiệu bất thường nghiêm trọng.

Kết luận: có cơ sở xác nhận request thuộc crawler Google tương ứng. Tiếp tục theo dõi mã phản hồi, tốc độ và khả năng truy cập nội dung.

### Trường hợp B: xác minh không đạt

- User-Agent tự nhận Googlebot.
- Reverse DNS trả về hostname không thuộc hậu tố chính thức.
- Hoặc forward DNS không trả lại IP nguồn.
- IP không nằm trong dải chính thức tương ứng.

Kết luận: không xác nhận request là Googlebot. Ghi nhận là User-Agent khai báo không được xác minh; tiếp tục xem hành vi và chính sách bảo vệ trước khi block hoặc rate limit.

### Trường hợp C: DNS tạm thời không phản hồi

- User-Agent tự nhận Googlebot.
- Reverse lookup timeout.
- Chưa có kết quả để xác nhận.

Kết luận: trạng thái chưa xác minh. Có thể thử lại ở tác vụ nền, đối chiếu dải IP chính thức hoặc nguồn xác thực khác. Không tự động đưa vào allowlist chỉ vì DNS lỗi, cũng không nên kết luận giả mạo chỉ từ một lần timeout.

## 12. Ví dụ: phân biệt Bingbot và script giả mạo

Giả sử website nhận nhiều request với User-Agent Bingbot từ một IP không quen thuộc.

### Kiểm tra

1. Ghi IP nguồn thực tế sau khi xử lý proxy.
2. Reverse lookup IP.
3. Kiểm tra hostname có kết thúc bằng hậu tố Bingbot được công bố hay không.
4. Forward lookup hostname.
5. So sánh kết quả với IP nguồn.
6. Đối chiếu hướng dẫn xác minh hiện hành của Bing.
7. Xem tần suất, URL và mã phản hồi trong log.

### Kết quả minh họa

| Kiểm tra | Request 1 | Request 2 |
|---|---|---|
| User-Agent | Bingbot | Bingbot |
| PTR | Hậu tố chính thức | Tên miền không liên quan |
| Forward DNS | Khớp IP nguồn | Không khớp IP nguồn |
| URL | Trang nội dung công khai | Nhiều URL dò tìm và trang đăng nhập |
| Kết luận | Có cơ sở xác minh Bingbot | Không xác minh; có dấu hiệu giả mạo hoặc truy cập tự động không rõ nguồn |

Không nên block mọi request từ cùng một nhà mạng chỉ vì một request có dấu hiệu giả mạo. Cần xác định IP, phạm vi và hành vi cụ thể; có thể dùng rate limit hoặc rule hẹp cho nguồn đã xác nhận lạm dụng.

## 13. Kết hợp xác thực bot với robots.txt

Robots.txt là cơ chế hướng dẫn crawler tuân thủ quy tắc về URL có thể hoặc không nên crawl. Đây không phải cơ chế xác thực danh tính và không phải biện pháp bảo mật.

Mức độ tuân thủ còn phụ thuộc loại bot. Theo tài liệu Google, common crawlers tuân thủ robots.txt khi crawl tự động; special-case crawlers có thể tuân thủ hoặc không; user-triggered fetchers bỏ qua robots.txt. Với Bingbot và các bot bên thứ ba, hãy kiểm tra chính sách của nhà cung cấp tương ứng.

### Robots.txt không làm được gì?

- Không chứng minh bot là crawler thật.
- Không buộc bot xấu phải tuân thủ.
- Không ngăn truy cập trực tiếp đến URL.
- Không thay thế xác thực người dùng hoặc phân quyền.
- Không bảo vệ tài nguyên nhạy cảm khỏi người biết URL.

Một bot giả có thể bỏ qua robots.txt. Nếu cần bảo vệ tài nguyên riêng tư, hãy dùng authentication, authorization và kiểm soát truy cập ở máy chủ.

### Quy tắc xử lý

- Dùng robots.txt để hướng dẫn crawler hợp lệ về phạm vi crawl.
- Dùng xác minh IP/DNS hoặc tín hiệu đáng tin để xác thực danh tính.
- Dùng WAF, firewall hoặc rate limiting để xử lý truy cập lạm dụng.
- Không dùng robots.txt như cách block một bot giả đã biết.
- Kiểm tra quy tắc robots không vô tình chặn crawler tìm kiếm hợp lệ khỏi nội dung cần lập chỉ mục.

Không nên đưa đường dẫn nhạy cảm vào robots.txt với kỳ vọng chúng sẽ được bảo mật. Việc công khai một URL trong robots.txt thậm chí có thể khiến người khác chú ý đến URL đó.

## 14. Thiết kế allowlist, rate limit và block an toàn

Sau khi phân loại bot, cần chọn chính sách phù hợp. Allowlist quá rộng có thể tạo lỗ hổng; block quá rộng có thể gây ảnh hưởng đến crawler hợp lệ và người dùng.

### Allowlist

Chỉ cho phép theo danh tính đã xác minh và phạm vi cần thiết:

- Dùng IP ranges hoặc verified-bot signal từ nguồn đáng tin.
- Cập nhật danh sách theo công bố của nhà cung cấp.
- Phân biệt crawler tìm kiếm với fetcher đặc biệt.
- Giới hạn quyền vào các khu vực cần thiết.
- Không cho phép mọi request chỉ vì User-Agent chứa tên crawler.
- Ghi log quyết định allow và nguồn xác minh.

### Rate limiting

Rate limit có thể áp dụng theo IP, token, đường dẫn hoặc hành vi. Cần xem bot hợp lệ có thể truy cập nhiều URL trong thời gian ngắn hay không trước khi đặt ngưỡng.

Có thể dùng:

- Giới hạn mềm cho bot chưa xác minh.
- Giới hạn riêng cho trang tìm kiếm nội bộ và URL tham số.
- Giảm tốc độ khi máy chủ chịu tải cao.
- Trả phản hồi phù hợp và nhất quán.
- Theo dõi 429 để phát hiện cấu hình quá chặt.

Không áp một ngưỡng request chung cho tất cả crawler và mọi website. Khả năng máy chủ, kích thước website, lịch crawl và phạm vi URL đều ảnh hưởng đến ngưỡng phù hợp.

### Block

Chỉ block khi có bằng chứng đủ rõ về truy cập không mong muốn hoặc lạm dụng. Có thể block IP, subnet hoặc mẫu hành vi cụ thể theo mức chắc chắn và phạm vi ảnh hưởng.

Trước khi block, kiểm tra:

- IP có thuộc crawler hợp lệ không?
- IP đó có dùng chung cho nhiều dịch vụ không?
- Có proxy hoặc CDN làm sai nguồn IP không?
- Quy tắc có ảnh hưởng đến nhiều khách hàng hoặc người dùng không?
- Có thể dùng challenge hoặc rate limit hẹp hơn không?
- Có cơ chế rollback nếu block nhầm không?

### Không tạo ngoại lệ chỉ dựa trên User-Agent

Một rule kiểu “nếu User-Agent chứa Googlebot thì bỏ qua mọi kiểm tra” rất dễ bị giả mạo. Nếu cần miễn rate limit cho crawler, hãy dựa trên danh tính đã xác minh ở lớp edge hoặc đối chiếu IP theo tài liệu chính thức.

## 15. Theo dõi ảnh hưởng đến hoạt động crawl

Xác thực bot chỉ có ích khi kết quả được kết nối với dữ liệu crawl và trạng thái website.

### Chỉ số vận hành

| Chỉ số | Ý nghĩa |
|---|---|
| Verified crawler requests | Số request từ crawler đã xác minh |
| Unverified claimed crawler | Request tự nhận crawler nhưng chưa vượt xác minh |
| Unknown automated requests | Truy cập có dấu hiệu tự động chưa rõ chủ sở hữu |
| Allowed/blocked/challenged | Kết quả xử lý ở WAF hoặc edge |
| Response code distribution | Phân bố 2xx, 3xx, 4xx, 5xx |
| Request rate | Tần suất theo IP, bot và nhóm URL |
| Response time | Thời gian máy chủ xử lý request |
| Crawlable URL coverage | Mức độ crawler có thể truy cập URL quan trọng |
| Error rate | Tỷ lệ lỗi theo bot và loại trang |
| Bandwidth consumption | Dung lượng phục vụ cho từng nhóm truy cập |

### Chỉ số SEO

- URL quan trọng được crawler tìm kiếm truy cập.
- Trang nhận phản hồi 200, 304 hoặc chuyển hướng đúng.
- Lượt crawl vào trang sản phẩm, danh mục và nội dung trọng tâm.
- URL bị chặn hoặc nhận 403/429 ngoài ý muốn.
- Lỗi 5xx trong thời điểm crawler truy cập.
- Trạng thái lập chỉ mục của URL quan trọng.
- Thay đổi trong Crawl Stats hoặc báo cáo liên quan của công cụ tìm kiếm.

Log máy chủ cho biết request đã đến website; báo cáo của công cụ tìm kiếm cung cấp góc nhìn riêng về hoạt động crawl và index. Hai nguồn có thể khác nhau về thời điểm, phạm vi và cách ghi nhận. Hãy đối chiếu thay vì kỳ vọng chúng khớp từng request.

### Phân đoạn dữ liệu

Nên tách theo:

- Crawler và nhà cung cấp.
- Crawler thông thường, crawler đặc biệt và fetcher.
- IP hoặc dải IP đã xác minh.
- Loại trang và thư mục URL.
- Mã trạng thái.
- Thời gian và mức tải máy chủ.
- IPv4 và IPv6.
- Edge và origin.

Không cộng tất cả request tự động thành một nhóm “bot” rồi kết luận website đang được Google crawl nhiều hay ít.

## 16. Quy trình điều tra khi thấy bot giả mạo hoặc truy cập bất thường

Một quy trình nhất quán giúp tránh phản ứng quá mức với một request riêng lẻ.

### Bước 1: Ghi nhận sự kiện

Lưu timestamp, IP nguồn, User-Agent, URL, phương thức, status code, request ID và log edge/origin liên quan.

### Bước 2: Xác định IP thực tế

Kiểm tra website có CDN, reverse proxy hoặc load balancer không. Xác định trường IP nào đáng tin và tránh dùng header do client tự khai báo.

### Bước 3: Kiểm tra danh tính khai báo

Xem User-Agent tự nhận là crawler nào, thuộc loại crawler hay fetcher nào và có mục đích phù hợp không.

### Bước 4: Xác minh DNS hoặc IP range

Dùng reverse/forward DNS và danh sách IP chính thức theo hướng dẫn của nhà cung cấp. Ghi phương pháp, thời điểm và kết quả.

### Bước 5: Phân tích hành vi

Xem tần suất, đường dẫn, phương thức, mã phản hồi, mức tải và sự lặp lại. So sánh với mẫu hoạt động bình thường của crawler đã xác minh.

### Bước 6: Phân loại

Chọn trạng thái verified, unverified, unknown hoặc suspected abusive. Nêu rõ bằng chứng và mức độ chắc chắn.

### Bước 7: Áp dụng chính sách

Có thể theo dõi, giới hạn, challenge hoặc block. Chọn phạm vi hẹp nhất đủ xử lý vấn đề và không chặn nhầm crawler hợp lệ.

### Bước 8: Kiểm tra tác động

Theo dõi WAF, log, Crawl Stats, mã phản hồi và truy cập đến URL quan trọng sau khi thay đổi.

### Bước 9: Ghi lại và review

Lưu rule, người phê duyệt, nguồn xác minh, ngày cập nhật và ngày cần xem lại. Xóa ngoại lệ không còn cần thiết.

~~~mermaid
flowchart TD
    A["Phát hiện request tự động"] --> B["Lấy IP nguồn đáng tin cậy"]
    B --> C["Đọc User-Agent và loại bot khai báo"]
    C --> D["Reverse DNS / forward DNS / IP ranges"]
    D --> E{"Danh tính được xác minh?"}
    E -->|Có| F["Phân loại crawler hoặc fetcher"]
    E -->|Chưa| G["Đánh dấu chưa xác minh"]
    F --> H["Đánh giá hành vi và phạm vi"]
    G --> H
    H --> I{"Có dấu hiệu lạm dụng?"}
    I -->|Không| J["Theo dõi và áp dụng chính sách phù hợp"]
    I -->|Có| K["Rate limit / challenge / block có phạm vi"]
    J --> L["Đo crawl, lỗi và tải máy chủ"]
    K --> L
    L --> M["Ghi nhận và review quy tắc"]
~~~

## 17. Ví dụ audit bot cho website thương mại điện tử

Giả sử website có nhiều trang danh mục, sản phẩm và URL lọc. Đội kỹ thuật phát hiện lượng request tự nhận là Googlebot tăng mạnh trong một ngày.

### Quan sát ban đầu

- Nhiều request đến URL có tham số bộ lọc.
- User-Agent tự nhận Googlebot.
- Một phần request nhận 200, một phần nhận 404.
- Máy chủ tăng tải và thời gian phản hồi.
- Log origin ghi IP của CDN thay vì client IP.

### Cách điều tra

1. Lấy log edge để xác định client IP.
2. Nhóm request theo IP và User-Agent.
3. Xác minh từng nhóm IP theo phương pháp chính thức của Google.
4. Phân biệt crawler đã xác minh với request chưa xác minh.
5. Xem nhóm URL lọc có tạo ra vô số biến thể không cần thiết không.
6. Kiểm tra robots.txt, canonical và quy tắc URL.
7. Đối chiếu request của crawler đã xác minh với Crawl Stats.
8. Xem WAF có đang chặn nhầm request hợp lệ không.

### Hướng xử lý

- Giữ đường truy cập phù hợp cho crawler đã xác minh.
- Điều chỉnh cấu trúc URL và tín hiệu crawl cho các trang lọc theo chiến lược index.
- Rate limit các nguồn tự động chưa xác minh có hành vi gây tải.
- Chỉ block IP hoặc mẫu hành vi có bằng chứng lạm dụng.
- Kiểm tra lại log edge và origin sau khi triển khai.
- Theo dõi lỗi 5xx và khả năng truy cập của trang sản phẩm quan trọng.

Không nên block toàn bộ request có User-Agent Googlebot trước khi xác minh. Điều đó có thể ngăn crawler hợp lệ truy cập website.

## 18. Những sai lầm thường gặp

- **Tin User-Agent:** cho phép bot chỉ vì chuỗi tự nhận có tên crawler.
- **Chỉ reverse DNS:** không kiểm tra forward DNS để xác nhận IP nguồn.
- **Kiểm tra chuỗi con:** thấy hostname chứa tên nhà cung cấp rồi kết luận hợp lệ dù hậu tố không đúng.
- **Dùng danh sách IP cũ:** hardcode dải IP đã lỗi thời.
- **Dùng sai danh sách crawler:** lấy dải crawler thông thường để xác minh fetcher hoặc crawler đặc biệt.
- **Xác minh IP của CDN:** dùng IP proxy thay cho client IP thực tế.
- **Tin header chuyển tiếp tùy ý:** chấp nhận X-Forwarded-For từ nguồn không đáng tin.
- **Coi DNS timeout là bằng chứng giả mạo:** không phân biệt lỗi tạm thời với kết quả xác minh thất bại.
- **Coi mọi bot tự động là độc hại:** chặn nhầm monitor, crawler SEO hoặc fetcher hợp lệ.
- **Dùng robots.txt để bảo mật:** bot không tuân thủ vẫn có thể truy cập URL.
- **Allowlist theo User-Agent:** tạo ngoại lệ dễ bị giả mạo.
- **Block theo ASN hoặc quốc gia đơn lẻ:** có thể ảnh hưởng nhiều người dùng và dịch vụ hợp lệ.
- **Đặt rate limit quá chặt:** làm crawler hợp lệ nhận 429.
- **Chỉ xem log origin:** bỏ qua thông tin xác thực ở edge/CDN.
- **Không theo dõi sau khi block:** không phát hiện việc chặn nhầm crawler.
- **Không lưu nguồn xác minh:** lần review sau không biết vì sao IP được cho phép.

## 19. Checklist xác thực bot

### Thu thập dữ liệu

- Có IP nguồn thực tế từ log đáng tin cậy.
- Phân biệt client IP với IP CDN/proxy.
- Có User-Agent và URL được yêu cầu.
- Có timestamp, status code và request ID.
- Có log edge/WAF khi cần.

### Xác minh danh tính

- Đã xác định đúng loại crawler hoặc fetcher.
- Đã tham khảo tài liệu chính thức của nhà cung cấp.
- Reverse DNS có hostname phù hợp.
- Forward DNS trả lại IP nguồn ban đầu.
- Hoặc IP khớp dải chính thức tương ứng.
- Đã kiểm tra IPv4/IPv6 khi cần.
- Đã ghi thời điểm và phương pháp xác minh.
- Không dùng User-Agent làm bằng chứng duy nhất.

### Phân tích hành vi

- Tần suất request nằm trong phạm vi có thể chấp nhận.
- URL truy cập phù hợp mục đích crawler.
- Mã phản hồi không có lỗi bất thường chưa được giải thích.
- Không có dấu hiệu dò quét hoặc tạo tải quá mức.
- Không nhầm bot hợp lệ với script giả mạo.

### Xử lý và theo dõi

- Allowlist dựa trên danh tính đã xác minh.
- Rate limit có phạm vi phù hợp.
- Block có bằng chứng và có thể rollback.
- Robots.txt chỉ dùng để hướng dẫn crawl.
- Trang quan trọng không bị chặn nhầm.
- Đã kiểm tra log và dữ liệu crawl sau thay đổi.
- Quy tắc có chủ sở hữu và ngày review lại.

## 20. Nguồn tham khảo chính thức và cách duy trì

Quy tắc xác minh, tên miền crawler và dải IP có thể thay đổi. Khi triển khai thực tế, hãy dùng tài liệu mới nhất từ chính nhà cung cấp thay vì sao chép hostname hoặc IP từ một bài viết cũ.

Các tài liệu nên tra cứu:

- Google Search Central – [Verify requests from Google crawlers and fetchers](https://developers.google.com/crawling/docs/crawlers-fetchers/verify-google-requests): hướng dẫn reverse DNS, forward DNS, mẫu hostname và danh sách IP theo từng nhóm.
- Google Search Central – [Overview of Google crawlers and fetchers](https://developers.google.com/crawling/docs/crawlers-fetchers/overview-google-crawlers): phân biệt crawler thông thường, crawler đặc biệt và fetcher do người dùng kích hoạt.
- Danh sách IP Google – [common-crawlers.json](https://developers.google.com/static/crawling/ipranges/common-crawlers.json), [special-crawlers.json](https://developers.google.com/static/crawling/ipranges/special-crawlers.json), [user-triggered-fetchers.json](https://developers.google.com/static/crawling/ipranges/user-triggered-fetchers.json), [user-triggered-fetchers-google.json](https://developers.google.com/static/crawling/ipranges/user-triggered-fetchers-google.json) và [user-triggered-agents.json](https://developers.google.com/static/crawling/ipranges/user-triggered-agents.json).
- Bing Webmaster Tools – [How to verify Bingbot](https://www.bing.com/webmasters/help/how-to-verify-bingbot-3905dc26) và [Verify Bingbot tool](https://www.bing.com/webmasters/help/verify-bingbot-2195837f): hướng dẫn DNS và công cụ kiểm tra IP.
- Tài liệu chính thức của nhà cung cấp CDN/WAF: cách đọc client IP, verified bot signal và log tại edge.

### Quản lý quy tắc theo thời gian

- Chỉ định người chịu trách nhiệm cập nhật danh sách IP và hậu tố DNS.
- Lưu nguồn tài liệu và ngày kiểm tra.
- Tự động cập nhật dải IP từ endpoint chính thức nếu nhà cung cấp hỗ trợ.
- Kiểm tra kết quả sau mỗi lần thay đổi firewall hoặc WAF.
- Review các ngoại lệ allowlist và blocklist định kỳ.
- Xóa quy tắc cho dịch vụ không còn sử dụng.
- Kiểm tra crawler hợp lệ sau khi thay đổi hạ tầng CDN hoặc proxy.

## Kết luận

Xác thực bot cần dựa trên danh tính mạng được kiểm chứng, không chỉ dựa vào User-Agent. Với crawler như Googlebot và Bingbot, hãy lấy IP nguồn đáng tin cậy, thực hiện reverse DNS và forward DNS theo hướng dẫn của nhà cung cấp, hoặc đối chiếu dải IP chính thức tương ứng. Với crawler đặc biệt, fetcher và bot bên thứ ba, cần xác định đúng nhóm và dùng cơ chế xác minh do nhà cung cấp công bố.

Sau khi xác minh, hãy kết hợp dữ liệu log và hành vi để phân loại bot hợp lệ, bot chưa xác minh và truy cập có dấu hiệu lạm dụng. Robots.txt chỉ hướng dẫn crawler tuân thủ; WAF, rate limit và firewall mới là các lớp kiểm soát truy cập. Mọi quy tắc cần được kiểm tra sau triển khai để bảo đảm bot giả bị xử lý phù hợp và crawler tìm kiếm hợp lệ vẫn có thể khám phá các trang quan trọng của website.
