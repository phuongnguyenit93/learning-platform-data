# Phân biệt kiểm soát truy cập bot với cơ chế bảo vệ thông tin

Trong chương **Robots và sitemap**, bài học này giải thích sự khác nhau giữa việc hướng dẫn crawler truy cập website và việc bảo vệ dữ liệu khỏi người không có quyền. `robots.txt` có thể yêu cầu crawler tuân thủ không truy cập một số đường dẫn; sitemap có thể giúp công cụ tìm kiếm phát hiện URL. Cả hai đều không phải cơ chế xác thực, phân quyền hay bảo mật nội dung. Nếu một trang chứa dữ liệu riêng tư hoặc bí mật, website phải kiểm soát quyền truy cập ở máy chủ hoặc tầng ứng dụng.

SEO_FUNDAMENTALS tập trung xây dựng chiến lược dựa trên nhu cầu tìm kiếm, chất lượng nội dung và liên kết; kiểm tra khả năng thu thập dữ liệu và lập chỉ mục; tối ưu theo thị trường; đo hiệu quả và chẩn đoán nguyên nhân sụt giảm lưu lượng tìm kiếm. Trong phạm vi này, cần phân biệt rõ ba nhiệm vụ: cho phép hoặc hạn chế crawler thu thập dữ liệu, hướng dẫn công cụ tìm kiếm xử lý việc lập chỉ mục và bảo vệ thông tin khỏi truy cập trái phép. Nhầm lẫn các nhiệm vụ có thể khiến dữ liệu nhạy cảm bị lộ hoặc làm nội dung công khai biến mất khỏi tìm kiếm ngoài ý muốn.

Sau bài học, bạn có thể:

- Phân biệt crawling, indexing, URL discovery và kiểm soát truy cập.
- Giải thích giới hạn bảo mật của `robots.txt` và XML sitemap.
- Chọn cơ chế xác thực, phân quyền, firewall/WAF và giới hạn tốc độ phù hợp.
- Dùng `noindex` đúng cách cho trang công khai không muốn xuất hiện trên kết quả tìm kiếm.
- Hiểu vì sao chặn crawl có thể khiến crawler không đọc được chỉ thị `noindex`.
- Xử lý URL riêng tư, trang staging, tài liệu nội bộ và dữ liệu đã bị lộ.
- Tránh đưa thông tin nhạy cảm vào URL, sitemap, log và nội dung công khai.
- Kiểm tra cấu hình sau triển khai để bảo vệ dữ liệu mà vẫn duy trì khả năng crawl các trang SEO quan trọng.

## 1. Bốn nhiệm vụ thường bị nhầm lẫn

Một website có thể được crawler phát hiện, truy cập, thu thập nội dung và sau đó được xem xét lập chỉ mục. Đây là các bước khác nhau. Kiểm soát quyền truy cập là một lớp khác, có nhiệm vụ quyết định ai được xem dữ liệu.

| Khái niệm | Câu hỏi cần trả lời | Cơ chế hoặc ví dụ |
|---|---|---|
| URL discovery | Crawler biết URL tồn tại bằng cách nào? | Liên kết nội bộ, backlink, sitemap và các nguồn URL khác |
| Crawling | Crawler có thể gửi yêu cầu và lấy tài nguyên không? | `robots.txt`, trạng thái HTTP, cấu hình máy chủ và khả năng truy cập |
| Indexing | Công cụ tìm kiếm có lưu và hiển thị nội dung trong chỉ mục không? | `noindex`, canonical, chất lượng nội dung và quyết định của công cụ tìm kiếm |
| Access control | Ai được phép xem nội dung hoặc thực hiện hành động? | Đăng nhập, xác thực, phân quyền, ACL, firewall và kiểm soát ở ứng dụng/máy chủ |

### 1.1. Phát hiện URL không đồng nghĩa với truy cập được

Crawler có thể biết một URL từ liên kết hoặc sitemap nhưng không lấy được nội dung nếu máy chủ yêu cầu đăng nhập, trả `403`, lỗi máy chủ hoặc có quy tắc chặn phù hợp trong `robots.txt`.

### 1.2. Crawl được không đồng nghĩa với lập chỉ mục

Một trang trả `200` và được crawl vẫn có thể không được lập chỉ mục. Trang có thể có `noindex`, canonical sang URL khác, nội dung trùng lặp hoặc không đáp ứng tiêu chí lập chỉ mục của công cụ tìm kiếm.

### 1.3. Không được lập chỉ mục không đồng nghĩa với được bảo vệ

Một trang `noindex` vẫn có thể được bất kỳ ai truy cập nếu URL công khai. Người biết URL vẫn có thể đọc nội dung. `noindex` là chỉ thị liên quan đến tìm kiếm, không phải mật khẩu hay quyền truy cập.

### 1.4. Chặn crawler không đồng nghĩa chặn người dùng

`robots.txt` chủ yếu là quy ước mà crawler tự nguyện tuân thủ. Trình duyệt, người dùng, scraper hoặc bot không tuân thủ có thể bỏ qua. Nội dung tại URL bị `Disallow` vẫn có thể được yêu cầu trực tiếp nếu máy chủ cho phép.

## 2. `robots.txt` thực sự làm gì?

`robots.txt` là tệp văn bản theo Robots Exclusion Protocol, được đặt tại thư mục gốc của một origin để hướng dẫn crawler những đường dẫn nào được hoặc không được thu thập dữ liệu. Một origin được xác định bởi giao thức, hostname và cổng. Ví dụ, `https://www.example.com/robots.txt` và `https://example.com/robots.txt` là hai địa chỉ khác nhau; HTTP và HTTPS cũng có thể có tệp riêng.

### 2.1. Ví dụ cấu hình cơ bản

```text
User-agent: *
Disallow: /admin/
Disallow: /tim-kiem-noi-bo/

Sitemap: https://www.example.com/sitemap.xml
```

Trong ví dụ:

- `User-agent: *` áp dụng cho crawler không có nhóm cụ thể phù hợp hơn.
- `Disallow: /admin/` yêu cầu crawler thuộc nhóm áp dụng không crawl đường dẫn bắt đầu bằng `/admin/`.
- `Disallow: /tim-kiem-noi-bo/` yêu cầu không crawl khu vực tìm kiếm nội bộ.
- `Sitemap:` thông báo vị trí XML sitemap.

Các quy tắc này không yêu cầu máy chủ từ chối truy cập người dùng. Nếu `/admin/` không có xác thực, người biết URL vẫn có thể mở trang dù crawler tuân thủ robots không crawl.

### 2.2. `Allow` và `Disallow`

- `Disallow` yêu cầu crawler không truy cập những URL khớp với đường dẫn được khai báo.
- `Allow` có thể cho phép một đường dẫn cụ thể bên trong khu vực rộng hơn đã bị disallow, tùy cách crawler áp dụng quy tắc.

Ví dụ:

```text
User-agent: Googlebot
Disallow: /tai-lieu/
Allow: /tai-lieu/cong-khai/
```

Ý định là không cho Googlebot crawl phần `/tai-lieu/` nói chung nhưng cho phép khu vực `/tai-lieu/cong-khai/`. Cần kiểm tra quy tắc theo đặc tả và công cụ kiểm tra của crawler mục tiêu, nhất là khi các pattern giao nhau.

### 2.3. Wildcard và ký hiệu kết thúc

Một số crawler lớn, trong đó có Google, hỗ trợ `*` để khớp chuỗi bất kỳ và `$` để chỉ vị trí kết thúc URL trong các quy tắc robots.

Ví dụ:

```text
User-agent: *
Disallow: /*?session=
Disallow: /*.pdf$
```

Ví dụ đầu nhắm đến URL có tham số `session`; ví dụ sau nhắm đến đường dẫn kết thúc bằng `.pdf`. Cần kiểm tra URL thực tế và cách crawler hỗ trợ pattern trước khi triển khai. Không nên dùng wildcard rộng nếu chưa hiểu phạm vi khớp.

### 2.4. Nhóm user-agent

Có thể viết quy tắc cho một crawler cụ thể:

```text
User-agent: Googlebot
Disallow: /preview/

User-agent: *
Disallow: /search/
```

Crawler chọn nhóm quy tắc áp dụng theo tên user-agent. Cấu hình phức tạp với nhiều nhóm cần được kiểm tra kỹ vì cách nhóm và kết hợp quy tắc có thể khác với giả định của người viết. Không sao chép các nhóm quy tắc từ website khác mà không kiểm tra tác động.

### 2.5. Những điều `robots.txt` không làm

`robots.txt` không:

- Xác thực danh tính người dùng.
- Yêu cầu mật khẩu hoặc phiên đăng nhập.
- Phân quyền đọc, sửa, tải xuống hay xóa dữ liệu.
- Mã hóa nội dung khi truyền qua mạng.
- Ngăn bot không tuân thủ gửi yêu cầu trực tiếp.
- Bảo đảm URL bị chặn không xuất hiện trong kết quả tìm kiếm.
- Bảo đảm URL được phép crawl sẽ được lập chỉ mục.
- Thay thế firewall, WAF hoặc kiểm soát ở ứng dụng.

## 3. Vì sao không được dùng `robots.txt` để bảo vệ thông tin?

`robots.txt` là tệp công khai. Bất kỳ ai cũng có thể mở tệp và đọc các đường dẫn được khai báo. Một quy tắc như `Disallow: /private-payroll/` thậm chí có thể tiết lộ tên khu vực nhạy cảm mà đội ngũ muốn giữ kín.

### 3.1. URL bị chặn vẫn có thể được biết đến

Crawler có thể phát hiện URL qua:

- Liên kết từ một trang công khai.
- Backlink từ website khác.
- URL được chia sẻ trong tài liệu hoặc diễn đàn.
- Dữ liệu đã từng xuất hiện trong sitemap hoặc nguồn công khai.
- Một người dùng hoặc hệ thống gửi URL trực tiếp.

Nếu crawler tuân thủ `Disallow`, nó có thể không tải nội dung để đọc. Tuy nhiên, URL vẫn có thể được biết đến và trong một số trường hợp vẫn xuất hiện trong kết quả tìm kiếm mà không có nội dung mô tả đầy đủ. Vì vậy, không thể dùng `Disallow` làm cách bảo đảm bí mật.

### 3.2. Người dùng và bot không tuân thủ vẫn có thể truy cập

Trình duyệt không có nghĩa vụ tuân theo `robots.txt`. Một script có thể bỏ qua quy tắc và gửi yêu cầu đến URL. Nếu máy chủ trả nội dung mà không kiểm tra quyền, dữ liệu vẫn bị lộ.

### 3.3. Tên đường dẫn bị tiết lộ

Các dòng như:

```text
Disallow: /staff/
Disallow: /backup/
Disallow: /customer-export/
Disallow: /draft-contracts/
```

có thể gợi ý cho người khác những khu vực tồn tại trên website. Không nên liệt kê tên thư mục bí mật trong robots như một cách “giấu” chúng.

### 3.4. Tệp và bản sao có thể vẫn tồn tại ở nơi khác

Ngay cả khi trang gốc đã được chặn, bản sao có thể tồn tại trong cache, bản tải xuống, hệ thống lưu trữ, log, email hoặc dịch vụ bên thứ ba. Bảo vệ dữ liệu cần bao phủ cả nguồn gốc và những nơi dữ liệu được sao chép.

## 4. Cơ chế thực sự bảo vệ thông tin

Để bảo vệ dữ liệu, máy chủ phải kiểm tra quyền trước khi trả nội dung hoặc cho phép hành động. Có thể kết hợp nhiều lớp.

### 4.1. Xác thực (authentication)

Xác thực trả lời câu hỏi “người hoặc hệ thống đang truy cập là ai?”. Các cơ chế thường gặp:

- Tài khoản và mật khẩu.
- Đăng nhập một lần (SSO).
- Multi-factor authentication (MFA).
- API key hoặc token cho hệ thống máy-máy.
- Chứng thư máy khách trong những kiến trúc phù hợp.

Xác thực phải được triển khai an toàn: lưu mật khẩu theo chuẩn băm phù hợp, bảo vệ phiên, giới hạn thử đăng nhập và quản lý vòng đời token. Không đặt mật khẩu hoặc token bí mật trong URL.

### 4.2. Phân quyền (authorization)

Phân quyền trả lời câu hỏi “danh tính này được phép làm gì?”. Sau khi xác thực, hệ thống cần kiểm tra quyền theo người dùng, vai trò, tài nguyên và hành động.

Ví dụ:

- Nhân viên hỗ trợ được xem yêu cầu khách hàng được giao.
- Quản lý có thể xem báo cáo tổng hợp của nhóm.
- Chỉ bộ phận nhân sự được xem hồ sơ nhân viên.
- Người dùng chỉ xem được đơn hàng thuộc tài khoản của mình.

Không nên chỉ kiểm tra người dùng đã đăng nhập hay chưa. Cần kiểm tra quyền trên từng tài nguyên để tránh một người dùng thay ID trong URL rồi xem dữ liệu của người khác.

### 4.3. Kiểm soát ở máy chủ và ứng dụng

Quyền truy cập cần được kiểm tra phía server hoặc tầng ứng dụng, không chỉ ẩn nút hoặc menu ở giao diện. Nếu một API trả dữ liệu nhạy cảm cho mọi người rồi JavaScript mới ẩn phần hiển thị, dữ liệu vẫn có thể bị lấy trực tiếp.

Với tài liệu riêng tư, máy chủ có thể yêu cầu xác thực, kiểm tra quyền, sau đó mới trả tệp. Với nội dung công khai, máy chủ có thể trả `200` mà không cần đăng nhập.

### 4.4. Firewall và WAF

Firewall kiểm soát lưu lượng mạng theo địa chỉ, cổng, giao thức hoặc chính sách. Web Application Firewall (WAF) có thể phát hiện và chặn một số mẫu yêu cầu độc hại ở tầng ứng dụng.

WAF hữu ích để giảm tấn công, bot độc hại, khai thác lỗ hổng hoặc lưu lượng bất thường. Tuy nhiên:

- WAF không thay thế kiểm tra quyền ở từng tài nguyên.
- Quy tắc quá rộng có thể chặn người dùng thật hoặc crawler hợp lệ.
- User-agent có thể bị giả mạo; không nên cho phép một yêu cầu chỉ vì nó ghi “Googlebot”.
- Cần ghi log và theo dõi false positive để điều chỉnh.

### 4.5. Giới hạn tốc độ và quản lý bot

Rate limiting giới hạn số yêu cầu trong một khoảng thời gian theo IP, tài khoản, token hoặc loại endpoint. Nó giúp giảm lạm dụng và bảo vệ tài nguyên nhưng không phải cách xác thực nội dung.

Bot management có thể phân loại bot hợp lệ, bot tìm kiếm, bot giám sát và bot độc hại. Khi cần cho phép crawler tìm kiếm truy cập trang công khai, hãy xác minh crawler bằng phương pháp chính thức thay vì chỉ dựa vào user-agent.

### 4.6. Mã hóa và bảo vệ dữ liệu lưu trữ

HTTPS/TLS bảo vệ dữ liệu khi truyền giữa client và máy chủ. Mã hóa dữ liệu lưu trữ giúp giảm rủi ro khi thiết bị hoặc bản sao lưu bị truy cập trái phép. Những biện pháp này bổ sung cho authentication và authorization; chúng không tự quyết định ai được xem một trang.

### 4.7. Bảo vệ môi trường staging và nội bộ

Website staging, preview, dashboard và tài liệu nội bộ nên được bảo vệ bằng đăng nhập, VPN, mạng riêng hoặc cơ chế kiểm soát phù hợp. Không dựa vào `Disallow: /staging/` để ngăn người ngoài xem bản chưa phát hành.

Một trang staging có thể vừa cần xác thực vừa có `noindex` như lớp bảo vệ bổ sung cho tìm kiếm, nhưng xác thực mới là cơ chế ngăn truy cập trái phép. Khi triển khai production, cần kiểm tra không để lại bản sao staging công khai.

## 5. Phân biệt `noindex` với `Disallow`

Đây là một trong những nhầm lẫn SEO quan trọng nhất.

| Cơ chế | Tác động chính | Có bảo vệ nội dung khỏi người không có quyền không? |
|---|---|---|
| `robots.txt` `Disallow` | Hướng dẫn crawler không crawl URL khớp quy tắc | Không |
| Meta robots `noindex` | Yêu cầu công cụ tìm kiếm không đưa trang vào chỉ mục sau khi đọc được chỉ thị | Không |
| `X-Robots-Tag: noindex` | Chỉ thị noindex qua HTTP header, có thể dùng cho PDF và tài nguyên khác | Không |
| Authentication | Yêu cầu xác minh danh tính trước khi cấp quyền | Có, nếu triển khai đúng |
| Authorization | Giới hạn tài nguyên/hành động theo quyền | Có, nếu kiểm tra ở phía server |
| Firewall/WAF | Lọc hoặc chặn lưu lượng theo chính sách | Là lớp phòng vệ bổ sung, không thay thế phân quyền |

### 5.1. `noindex` cần crawler truy cập được trang

Để đọc meta robots `noindex`, crawler phải được phép crawl trang và nhận được nội dung hoặc header chứa chỉ thị. Nếu `robots.txt` chặn URL, crawler có thể không đọc được `noindex`.

Ví dụ không phù hợp:

```text
User-agent: Googlebot
Disallow: /khong-can-index/
```

Trong khi trang `/khong-can-index/` lại có:

```html
<meta name="robots" content="noindex">
```

Googlebot không thể crawl URL theo quy tắc trên để đọc meta `noindex`. Nếu URL được phát hiện từ liên kết bên ngoài, nó vẫn có thể được biết đến và có khả năng xuất hiện trong kết quả tìm kiếm mà không có nội dung mô tả đầy đủ.

Nếu mục tiêu là loại một trang công khai khỏi chỉ mục, thông thường cần cho crawler truy cập để đọc `noindex`, đồng thời không đưa URL đó vào sitemap dành cho trang muốn lập chỉ mục.

### 5.2. Dùng `X-Robots-Tag` cho tài nguyên không phải HTML

Với PDF hoặc tài nguyên không có phần `<head>` HTML, có thể gửi chỉ thị qua HTTP header:

```http
X-Robots-Tag: noindex
```

Crawler cần truy cập được tài nguyên để nhận header. Nếu robots.txt chặn tài nguyên, crawler có thể không nhìn thấy chỉ thị này.

### 5.3. `noindex` không phải cơ chế riêng tư

Người dùng vẫn có thể mở URL `noindex` nếu máy chủ cho phép. Không dùng `noindex` để bảo vệ hợp đồng, hồ sơ khách hàng, tài liệu nhân sự hoặc dữ liệu tài chính. Những nội dung đó cần authentication và authorization.

## 6. Sitemap có vai trò gì và không có vai trò gì?

XML sitemap là tệp giúp công cụ tìm kiếm khám phá những URL mà website muốn cung cấp để xem xét crawl và lập chỉ mục. Sitemap thường nên tập trung vào URL chuẩn, công khai, trả trạng thái phù hợp và có giá trị tìm kiếm.

### 6.1. Sitemap không phải danh sách quyền truy cập

Đưa URL vào sitemap không cấp quyền truy cập cho bot hoặc người dùng. Nếu URL yêu cầu đăng nhập, crawler không có quyền vẫn không đọc được nội dung. Nếu URL công khai chứa thông tin nhạy cảm, sitemap có thể làm URL dễ được phát hiện hơn.

### 6.2. Sitemap không bảo đảm crawl hoặc index

Gửi sitemap chỉ là một tín hiệu khám phá URL. Công cụ tìm kiếm vẫn quyết định có crawl và lập chỉ mục hay không dựa trên khả năng truy cập, chỉ thị, canonical, nội dung và các tín hiệu khác.

### 6.3. Không đưa URL riêng tư vào sitemap công khai

Không liệt kê URL của:

- Trang tài khoản hoặc hồ sơ cá nhân.
- Đơn hàng, hóa đơn hoặc tài liệu riêng tư.
- Dashboard nội bộ.
- Bản nháp và trang preview.
- Tài liệu nội bộ hoặc tệp có token truy cập.
- Trang không muốn lập chỉ mục.

Việc bỏ URL khỏi sitemap không làm URL bí mật nếu nó vẫn được liên kết công khai hoặc máy chủ cho phép truy cập.

### 6.4. Sitemap và robots.txt có thể phối hợp

Có thể khai báo vị trí sitemap trong robots.txt:

```text
User-agent: *
Disallow: /tim-kiem-noi-bo/

Sitemap: https://www.example.com/sitemap.xml
```

Quy tắc `Disallow` ở đây hướng dẫn crawler không crawl khu vực tìm kiếm nội bộ; dòng `Sitemap` thông báo vị trí tệp sitemap. Hai chỉ thị có mục đích khác nhau. Sitemap không ghi đè `Disallow`, và `Disallow` không biến URL thành tài nguyên riêng tư.

## 7. Chọn cơ chế theo mục tiêu

Trước khi sửa robots.txt, hãy xác định mục tiêu chính. Dùng sai công cụ có thể tạo ra rủi ro bảo mật hoặc vấn đề SEO.

| Mục tiêu | Cơ chế phù hợp | Không nên chỉ dựa vào |
|---|---|---|
| Không cho người ngoài đọc tài liệu nội bộ | Authentication, authorization và kiểm soát ở server | `Disallow` hoặc `noindex` |
| Không cho trang công khai xuất hiện trong tìm kiếm | Meta `noindex` hoặc `X-Robots-Tag`, cho phép crawler đọc chỉ thị | Chỉ `Disallow` |
| Giảm crawl một khu vực URL không cần thiết | Quy tắc robots.txt có kiểm tra tác động | WAF chặn toàn bộ bot |
| Giúp crawler tìm trang công khai quan trọng | Liên kết nội bộ và XML sitemap phù hợp | Đưa URL riêng tư vào sitemap |
| Bảo vệ staging/preview | Xác thực, mạng riêng hoặc kiểm soát server; có thể bổ sung noindex | Chỉ robots.txt |
| Chặn request độc hại hoặc bất thường | Firewall/WAF, rate limiting và giám sát | Chỉ user-agent filter |
| Bảo vệ dữ liệu truyền qua mạng | HTTPS/TLS | `noindex` hoặc robots.txt |
| Hạn chế quyền xem từng hồ sơ khách hàng | Authorization theo tài nguyên và chủ sở hữu | Chỉ yêu cầu đăng nhập chung |

## 8. Ví dụ cấu hình cho các tình huống phổ biến

### 8.1. Website công khai có khu vực quản trị được bảo vệ

Mục tiêu:

- Trang sản phẩm, bài viết và danh mục công khai cho crawler.
- Khu vực quản trị yêu cầu đăng nhập và phân quyền.
- Không dựa vào robots để bảo vệ dữ liệu quản trị.

Ví dụ robots.txt:

```text
User-agent: *
Disallow: /tim-kiem-noi-bo/
Disallow: /preview/

Sitemap: https://www.example.com/sitemap.xml
```

Ví dụ kiểm soát ứng dụng:

- `/admin/` yêu cầu đăng nhập.
- Mỗi route quản trị kiểm tra vai trò và quyền.
- API quản trị cũng kiểm tra quyền phía server.
- Tài khoản không có quyền nhận phản hồi từ chối phù hợp.

Robots ở đây chỉ giảm crawl các khu vực được chọn; authentication/authorization bảo vệ dữ liệu.

### 8.2. Trang công khai không muốn xuất hiện trên Google

Ví dụ trang xác nhận đăng ký hoặc trang kết quả tìm kiếm nội bộ không chứa dữ liệu riêng tư nhưng không có giá trị tìm kiếm.

Có thể trả:

```html
<meta name="robots" content="noindex, follow">
```

Hoặc dùng HTTP header:

```http
X-Robots-Tag: noindex
```

Hãy để crawler truy cập để đọc chỉ thị và không chặn URL bằng robots.txt nếu cần công cụ tìm kiếm nhìn thấy `noindex`. Không đưa các URL này vào sitemap dành cho nội dung muốn lập chỉ mục.

### 8.3. Tài liệu nội bộ cần giữ bí mật

Không dùng:

```text
User-agent: *
Disallow: /tai-lieu-noi-bo/
```

như biện pháp bảo vệ duy nhất.

Thay vào đó:

- Yêu cầu đăng nhập hoặc truy cập qua mạng nội bộ/VPN.
- Kiểm tra quyền trên từng tài liệu.
- Không trả nội dung cho request chưa được xác thực.
- Không đưa URL vào sitemap công khai.
- Kiểm tra quyền truy cập của tệp tải xuống và API liên quan.
- Chỉ bổ sung robots nếu muốn giảm request của crawler tuân thủ, không coi đó là lớp bảo mật.

### 8.4. Website staging

Staging nên được bảo vệ bằng xác thực hoặc mạng riêng. Có thể bổ sung `noindex` như lớp hỗ trợ nếu crawler có thể truy cập, nhưng nếu staging chứa dữ liệu nhạy cảm thì phải khóa truy cập trước.

Khi phát hành production:

- Xác nhận production không còn `noindex` ngoài chủ đích.
- Kiểm tra robots.txt không chặn trang công khai quan trọng.
- Kiểm tra sitemap dùng hostname production và chỉ chứa URL phù hợp.
- Kiểm tra staging không bị công khai qua DNS, liên kết hoặc bản sao.

### 8.5. Chặn bot độc hại nhưng cho phép crawler tìm kiếm hợp lệ

Không nên chặn mọi bot theo user-agent hoặc chặn toàn bộ lưu lượng tự động. Hãy:

- Xác định mẫu request gây hại hoặc quá tải.
- Dùng rate limiting, WAF và quy tắc theo endpoint khi phù hợp.
- Xác minh crawler tìm kiếm bằng phương pháp chính thức.
- Cho phép bot hợp lệ truy cập trang công khai cần crawl.
- Theo dõi 403, 429 và 5xx để phát hiện false positive.

Không tạo ngoại lệ dựa trên chuỗi user-agent tự khai báo vì bot giả có thể bắt chước Googlebot.

## 9. Xử lý khi thông tin nhạy cảm đã bị công khai

Nếu phát hiện tài liệu hoặc dữ liệu riêng tư có thể truy cập công khai, cần xử lý như một sự cố bảo mật, không chỉ là vấn đề SEO.

### Bước 1: Ngăn truy cập trái phép

- Khóa quyền truy cập ở server hoặc storage.
- Thu hồi URL token, link chia sẻ hoặc thông tin xác thực nếu có.
- Kiểm tra API, bản sao và endpoint khác có cùng dữ liệu.
- Bảo toàn log và bằng chứng cần thiết theo quy trình ứng phó sự cố.

Không chỉ thêm `Disallow` hoặc `noindex` trong robots.txt. Những thay đổi đó không thu hồi quyền truy cập.

### Bước 2: Xác định phạm vi lộ dữ liệu

- URL nào đã công khai?
- Dữ liệu nào có thể xem hoặc tải xuống?
- Thời gian bắt đầu và kết thúc sự cố?
- Có bản sao, cache hoặc liên kết chia sẻ ở nơi khác không?
- Có yêu cầu truy cập bất thường trong log không?
- Những người hoặc hệ thống nào có thể bị ảnh hưởng?

Phối hợp với đội bảo mật, pháp lý và chủ sở hữu dữ liệu theo quy trình của tổ chức. Không đưa dữ liệu nhạy cảm vào báo cáo SEO hoặc kênh trao đổi không được phê duyệt.

### Bước 3: Xử lý hiển thị trên công cụ tìm kiếm

Sau khi đã bảo vệ dữ liệu ở nguồn:

- Kiểm tra URL còn truy cập công khai hay không.
- Nếu nội dung không còn, trả trạng thái phù hợp hoặc yêu cầu xác thực.
- Nếu trang công khai nhưng không muốn lập chỉ mục, dùng `noindex` và cho crawler truy cập chỉ thị.
- Dùng công cụ xóa nội dung khẩn cấp của công cụ tìm kiếm khi đáp ứng điều kiện, như một biện pháp bổ sung để xử lý kết quả đang hiển thị.
- Kiểm tra lại URL và các biến thể để xác nhận dữ liệu không còn được phục vụ.

Yêu cầu xóa khỏi kết quả tìm kiếm không thay thế việc khóa tài nguyên tại nguồn. Công cụ tìm kiếm có thể cần thời gian xử lý và các URL khác có thể vẫn tham chiếu đến dữ liệu.

### Bước 4: Kiểm tra nguyên nhân gốc

Tìm hiểu vì sao dữ liệu có thể truy cập:

- Storage bucket hoặc thư mục bị đặt quyền công khai.
- API không kiểm tra authorization.
- URL token không hết hạn hoặc bị chia sẻ.
- Bản staging được triển khai công khai.
- File backup hoặc export nằm trong thư mục web.
- Quy tắc server/WAF bị cấu hình sai.
- Nhân viên chia sẻ tài liệu bằng quyền “anyone with the link”.

Sửa nguyên nhân gốc và kiểm tra các tài nguyên tương tự để tránh tái diễn.

## 10. Rủi ro rò rỉ thông tin qua URL và metadata

Ngay cả khi nội dung chính được bảo vệ, URL và metadata có thể làm lộ thông tin không cần thiết.

### 10.1. Không đặt bí mật trong query string

Tránh đưa vào URL:

- Mật khẩu hoặc API secret.
- Session token hoặc token có quyền truy cập.
- Email, số điện thoại hoặc thông tin định danh cá nhân.
- Mã đơn hàng hoặc mã khách hàng có thể tra cứu dữ liệu riêng tư.
- Thông tin nội bộ hoặc tên tài liệu nhạy cảm.

URL có thể xuất hiện trong browser history, server log, analytics, referrer, hệ thống giám sát và ảnh chụp màn hình. HTTPS không ngăn URL bị lưu trong những nơi này.

### 10.2. Cẩn trọng với tên đường dẫn và tên tệp

Tên như `/merger-acquisition/`, `/salary-review/` hoặc `customer-export-final.csv` có thể tiết lộ ngữ cảnh dù nội dung đã bị khóa. Dùng tên đường dẫn không nhạy cảm và kiểm soát truy cập thực sự.

### 10.3. Kiểm tra metadata và nội dung tài liệu

PDF, ảnh và tài liệu có thể chứa tên tác giả, vị trí, thông tin thiết bị, comment, revision history hoặc dữ liệu ẩn. Trước khi công khai, kiểm tra và loại bỏ metadata không cần thiết.

### 10.4. Log cũng cần được bảo vệ

Access log có thể chứa URL và query string. Không chia sẻ log thô nếu chưa lọc token, dữ liệu cá nhân và thông tin nhạy cảm. Giới hạn quyền truy cập, thời gian lưu và mục đích sử dụng theo chính sách nội bộ.

## 11. Quy trình kiểm tra robots, sitemap và bảo mật trước phát hành

Một checklist phối hợp giữa SEO, phát triển và bảo mật giúp tránh việc tối ưu crawl làm suy yếu kiểm soát truy cập.

### Bước 1: Phân loại nội dung

Chia URL thành:

- Nội dung công khai cần crawl và có thể lập chỉ mục.
- Nội dung công khai nhưng không cần lập chỉ mục.
- Nội dung chức năng cần truy cập theo tài khoản.
- Nội dung nội bộ hoặc bí mật.
- Tài nguyên API hoặc tệp chỉ dành cho hệ thống.

### Bước 2: Chọn cơ chế phù hợp

- Trang công khai cần SEO: cho phép crawler phù hợp, dùng canonical và sitemap đúng.
- Trang công khai không cần SEO: cân nhắc `noindex`.
- Trang riêng tư: xác thực và phân quyền ở server.
- Bot độc hại: WAF, firewall, rate limiting và giám sát.
- Tài nguyên cần mã hóa khi truyền: HTTPS/TLS.

### Bước 3: Kiểm tra robots.txt

- Đúng hostname, protocol và đường dẫn `/robots.txt`.
- Không vô tình chặn CSS, JavaScript hoặc tài nguyên cần để kết xuất trang quan trọng.
- Không chặn trang cần crawl để đọc `noindex`.
- Quy tắc `Allow`/`Disallow` không mâu thuẫn ngoài dự kiến.
- Sitemap khai báo đúng URL và có thể truy cập.
- Không tiết lộ tên thư mục hoặc thông tin nhạy cảm không cần thiết.

### Bước 4: Kiểm tra sitemap

- Chỉ chứa URL công khai, chuẩn và có giá trị tìm kiếm.
- Không chứa URL tài khoản, tài liệu riêng tư hoặc token.
- URL trả trạng thái phù hợp và canonical nhất quán.
- Không liệt kê URL `noindex` hoặc URL chuyển hướng như trang đích chuẩn.
- Tệp sitemap không yêu cầu đăng nhập nếu được gửi cho công cụ tìm kiếm công khai.

### Bước 5: Kiểm tra kiểm soát truy cập

- URL riêng tư yêu cầu xác thực.
- Quyền được kiểm tra ở server/API, không chỉ ở giao diện.
- Người dùng không thể xem tài nguyên của người khác bằng cách đổi ID.
- Tệp tải xuống và endpoint phụ cũng được bảo vệ.
- Staging, backup và môi trường nội bộ không bị công khai.
- WAF/rate limit không chặn nhầm crawler hợp lệ hoặc người dùng thật.

### Bước 6: Kiểm tra từ nhiều vai trò

Thử truy cập cùng URL bằng:

- Người dùng chưa đăng nhập.
- Người dùng đã đăng nhập nhưng không có quyền.
- Người dùng có quyền phù hợp.
- Crawler tìm kiếm đã xác minh đối với trang công khai.
- Công cụ kiểm tra trong môi trường staging được phép.

Kết quả phải đúng với chính sách dự kiến. Không dùng user-agent giả để kết luận rằng Googlebot sẽ có quyền tương tự một người dùng đã đăng nhập.

### Bước 7: Kiểm tra sau phát hành

Mở robots.txt, sitemap và các URL mẫu trên production. Kiểm tra response, header, nội dung, canonical, meta robots và quyền truy cập. Theo dõi log để phát hiện 403/429/5xx bất thường sau khi thay đổi WAF hoặc cấu hình server.

## 12. Ma trận quyết định cho tình huống thực tế

| Tình huống | Robots.txt | Noindex | Kiểm soát truy cập |
|---|---|---|---|
| Bài blog công khai cần SEO | Cho phép crawl | Không dùng nếu muốn index | Không cần đăng nhập |
| Trang kết quả tìm kiếm nội bộ công khai | Có thể hạn chế crawl theo chiến lược | Có thể dùng nếu không muốn index và crawler đọc được chỉ thị | Không cần nếu không có dữ liệu riêng tư |
| Hồ sơ khách hàng | Không dùng làm bảo vệ | Không đủ | Bắt buộc xác thực và phân quyền |
| Dashboard nhân viên | Có thể thêm để giảm crawl tuân thủ, nhưng không phải lớp bảo vệ | Có thể bổ sung | Bắt buộc xác thực và phân quyền |
| PDF chính sách công khai | Cho phép crawl nếu muốn tìm kiếm phát hiện | Không dùng nếu muốn index | Không cần đăng nhập |
| PDF hợp đồng nội bộ | Không dùng làm bảo vệ | Không đủ | Bắt buộc kiểm soát quyền tải xuống |
| Trang xác nhận đơn hàng riêng | Không phải cơ chế bảo vệ | Có thể dùng như chỉ thị bổ sung | Phải kiểm tra quyền sở hữu đơn hàng |
| Website staging | Có thể bổ sung | Có thể bổ sung | Bắt buộc khóa bằng xác thực hoặc mạng riêng |
| Bot gửi request quá nhanh | Robots có thể hướng dẫn bot tuân thủ nhưng không xử lý bot xấu | Không liên quan | Rate limiting/WAF và xác minh bot |

## 13. Những lỗi cấu hình thường gặp

**Dùng `Disallow` để giấu thư mục bí mật.** Robots.txt công khai và bot không tuân thủ có thể bỏ qua. Hãy khóa quyền ở server.

**Chặn crawl rồi kỳ vọng Google đọc được `noindex`.** Crawler bị chặn có thể không thấy meta hoặc header. Nếu cần loại trang công khai khỏi chỉ mục, cho phép crawl để đọc chỉ thị.

**Đưa URL riêng tư vào sitemap.** Sitemap làm URL dễ được phát hiện. Hãy loại bỏ và kiểm tra vì sao URL đó xuất hiện trong nguồn công khai.

**Cho rằng URL không có trong sitemap là bí mật.** URL vẫn có thể được phát hiện qua liên kết, log hoặc nguồn khác. Bảo mật phải dựa trên quyền truy cập.

**Ẩn nút trên giao diện nhưng API vẫn công khai.** Người dùng có thể gọi API trực tiếp. Hãy kiểm tra authorization ở backend cho từng endpoint.

**Chỉ bảo vệ trang HTML nhưng quên tệp tải xuống.** PDF, ảnh, CSV và bản backup có thể được truy cập trực tiếp. Cần kiểm tra cả tài nguyên tĩnh và storage.

**WAF chặn Googlebot hợp lệ.** Quy tắc dựa trên user-agent hoặc rate limit quá chặt có thể tạo 403/429. Xác minh bot và theo dõi log trước khi điều chỉnh.

**Để sót `noindex` khi phát hành production.** Trang quan trọng có thể không được lập chỉ mục. Kiểm tra meta robots, X-Robots-Tag và robots.txt sau mỗi release.

**Dùng `noindex` như một giải pháp cho sự cố lộ dữ liệu.** Noindex không thu hồi quyền đọc. Khóa dữ liệu trước, sau đó xử lý hiển thị trên công cụ tìm kiếm.

**Để token trong URL.** Token có thể bị ghi lại hoặc chia sẻ. Dùng cơ chế xác thực và truyền thông tin nhạy cảm an toàn.

## 14. Ví dụ thực tế: bảo vệ tài liệu nội bộ mà vẫn giữ SEO cho website công khai

Một doanh nghiệp có website công khai với bài viết, sản phẩm và trang dịch vụ. Cùng hostname đó có thêm các đường dẫn:

- `/nhan-vien/` chứa hồ sơ và thông tin nhân sự.
- `/tai-lieu-hop-dong/` chứa hợp đồng với đối tác.
- `/preview/` chứa bài viết đang chờ duyệt.
- `/blog/` chứa bài viết công khai cần được tìm kiếm phát hiện.

Nhóm SEO đề xuất thêm:

```text
User-agent: *
Disallow: /nhan-vien/
Disallow: /tai-lieu-hop-dong/
Disallow: /preview/

Sitemap: https://www.example.com/sitemap.xml
```

### 14.1. Đánh giá đề xuất

Robots có thể hướng dẫn crawler tuân thủ không crawl ba khu vực được liệt kê. Tuy nhiên, quy tắc không bảo vệ hồ sơ nhân sự hoặc hợp đồng. Nếu các đường dẫn này trả nội dung khi không đăng nhập, bất kỳ ai biết URL vẫn có thể đọc.

Tên thư mục trong robots.txt cũng công khai các khu vực tồn tại. Cần xem xét liệu việc liệt kê có thực sự cần thiết và tránh xem đây là lớp bảo mật.

### 14.2. Thiết kế biện pháp đúng

- `/nhan-vien/` yêu cầu đăng nhập và phân quyền theo vai trò; API hồ sơ kiểm tra quyền từng nhân viên.
- `/tai-lieu-hop-dong/` lưu trong hệ thống tệp riêng hoặc storage có kiểm soát; URL tải xuống cần kiểm tra quyền.
- `/preview/` yêu cầu xác thực hoặc quyền preview; không chỉ dựa vào `noindex`.
- `/blog/` vẫn được crawl và lập chỉ mục theo mục tiêu SEO.
- XML sitemap chỉ chứa URL công khai chuẩn như bài blog, sản phẩm và dịch vụ.
- robots.txt chỉ được dùng để hướng dẫn crawler đối với khu vực phù hợp, không thay thế các kiểm soát trên.

### 14.3. Kiểm tra sau triển khai

Thử truy cập tài liệu hợp đồng khi chưa đăng nhập, bằng tài khoản không có quyền và bằng tài khoản có quyền. Kiểm tra API và URL tải xuống. Mở sitemap để chắc chắn không có URL nội bộ. Kiểm tra bài blog quan trọng vẫn được phép crawl và không có `noindex` ngoài ý muốn.

Nếu trước đây hợp đồng đã công khai, cần xử lý như sự cố dữ liệu: khóa tài nguyên, xác định phạm vi, kiểm tra log, xử lý kết quả tìm kiếm và rà soát các bản sao.

## 15. Checklist phân biệt crawl control và information security

### Mục tiêu và phân loại dữ liệu

- [ ] Đã xác định trang nào công khai, trang nào không cần index và trang nào là riêng tư.
- [ ] Đã phân biệt discovery, crawling, indexing và access control.
- [ ] Đã xác định dữ liệu nào nhạy cảm hoặc cần giới hạn theo vai trò.

### Robots.txt và sitemap

- [ ] Robots.txt được dùng để hướng dẫn crawler, không dùng như cơ chế bảo mật.
- [ ] Tệp robots.txt không tiết lộ đường dẫn hoặc thông tin nhạy cảm không cần thiết.
- [ ] Không chặn crawler khỏi trang cần đọc `noindex`.
- [ ] Không chặn tài nguyên cần để kết xuất trang SEO quan trọng.
- [ ] Sitemap chỉ chứa URL công khai, chuẩn và phù hợp mục tiêu tìm kiếm.
- [ ] Sitemap không chứa tài khoản, hợp đồng, dữ liệu khách hàng, staging hoặc URL token.
- [ ] Vị trí sitemap và robots.txt đúng origin và có thể truy cập theo mục tiêu.

### Bảo vệ thông tin

- [ ] Trang riêng tư yêu cầu xác thực.
- [ ] Quyền được kiểm tra ở server và API.
- [ ] Tài liệu tải xuống và tài nguyên tĩnh được bảo vệ.
- [ ] Staging, preview, backup và dashboard được khóa phù hợp.
- [ ] Không có mật khẩu, token hoặc dữ liệu cá nhân trong URL.
- [ ] WAF/firewall/rate limiting có quy tắc phù hợp và không chặn nhầm crawler hợp lệ.
- [ ] HTTPS/TLS được cấu hình cho dữ liệu truyền qua mạng.

### Kiểm tra và giám sát

- [ ] Đã thử bằng người dùng chưa đăng nhập, không có quyền và có quyền.
- [ ] Đã kiểm tra response, header, meta robots và canonical.
- [ ] Đã kiểm tra log 401/403/429/5xx và false positive.
- [ ] Đã kiểm tra sau phát hành trên production.
- [ ] Có quy trình xử lý khi dữ liệu riêng tư bị công khai.

## 16. Bài tập tự kiểm tra

Một website giáo dục có các URL sau:

1. `/khoa-hoc/seo-co-ban/` là trang khóa học công khai, cần xuất hiện trên Google.
2. `/tai-khoan/hoc-vien/12345/` là hồ sơ học viên có thông tin cá nhân.
3. `/xac-nhan-thanh-toan/abc123/` là trang xác nhận thanh toán có mã đơn hàng.
4. `/tim-kiem/?q=seo` là trang tìm kiếm nội bộ công khai nhưng không có giá trị tìm kiếm độc lập.
5. `/preview/bai-hoc-moi/` là bản xem trước chỉ dành cho biên tập viên.
6. `/tai-lieu/huong-dan-cong-khai.pdf` là tài liệu công khai cần được tìm thấy.

**Yêu cầu:**

1. Phân loại từng URL thành công khai cần index, công khai không cần index hoặc riêng tư.
2. Chọn cơ chế phù hợp cho từng URL: robots, noindex, authentication/authorization, sitemap hoặc kết hợp.
3. Giải thích vì sao không thể dùng `Disallow` để bảo vệ hồ sơ học viên và trang thanh toán.
4. Nêu cách bảo vệ trang preview và tệp tài liệu riêng tư nếu có.
5. Đề xuất nội dung sitemap và quy tắc kiểm tra sau phát hành.

**Gợi ý tự đối chiếu:**

- Khóa học công khai: cho phép crawl, không `noindex`, có thể đưa vào sitemap nếu là URL chuẩn.
- Hồ sơ học viên: authentication và authorization ở server/API; không đưa vào sitemap. Robots có thể là hướng dẫn bổ sung nhưng không phải lớp bảo vệ.
- Trang xác nhận thanh toán: kiểm tra quyền sở hữu đơn hàng hoặc yêu cầu phiên hợp lệ; không để mã đơn/token trong URL công khai nếu có thể tránh. Có thể dùng `noindex` như lớp bổ sung nhưng không thay kiểm soát truy cập.
- Tìm kiếm nội bộ: có thể dùng `noindex` nếu muốn loại khỏi chỉ mục; cho crawler truy cập để đọc chỉ thị. Có thể cân nhắc robots cho các URL tạo vô hạn nếu mục tiêu là hạn chế crawl, nhưng hiểu rằng nó không thay noindex.
- Preview: yêu cầu xác thực hoặc mạng riêng; không chỉ dùng robots/noindex.
- PDF công khai: có thể crawl và đưa vào sitemap nếu có giá trị tìm kiếm; PDF riêng tư cần kiểm soát quyền ở storage/server.
- Sitemap chỉ nên chứa khóa học và tài liệu công khai chuẩn, cùng các URL công khai phù hợp khác.

### Câu hỏi củng cố

**Câu 1.** Vì sao `robots.txt` không thể bảo vệ dữ liệu riêng tư?

**Gợi ý trả lời:** Đây là tệp công khai và chỉ hướng dẫn crawler tuân thủ. Nó không xác thực, không phân quyền và không ngăn người hoặc bot khác truy cập URL nếu máy chủ vẫn trả nội dung.

**Câu 2.** Nếu muốn một trang công khai không xuất hiện trong kết quả tìm kiếm, nên dùng `Disallow` hay `noindex`?

**Gợi ý trả lời:** Thường dùng `noindex` và cho phép crawler truy cập để đọc chỉ thị. `Disallow` có thể khiến crawler không thấy noindex.

**Câu 3.** Đưa URL vào XML sitemap có bảo đảm Google lập chỉ mục không?

**Gợi ý trả lời:** Không. Sitemap chỉ hỗ trợ khám phá URL; Google vẫn quyết định crawl và index dựa trên nhiều tín hiệu.

**Câu 4.** WAF có thay thế authorization trong ứng dụng không?

**Gợi ý trả lời:** Không. WAF lọc request theo quy tắc bảo mật; ứng dụng vẫn phải kiểm tra quyền trên từng tài nguyên và hành động.

**Câu 5.** Khi phát hiện hợp đồng nội bộ đã xuất hiện trên Google, bước đầu tiên là gì?

**Gợi ý trả lời:** Khóa truy cập trái phép tại nguồn bằng kiểm soát server/storage, sau đó điều tra phạm vi và xử lý kết quả tìm kiếm. Không chỉ thêm robots hoặc yêu cầu xóa URL.

## 17. Nguồn tham khảo

- **Google Search Central – Introduction to robots.txt:** https://developers.google.com/search/docs/crawling-indexing/robots/intro — mục đích, phạm vi và giới hạn của robots.txt.
- **Google Search Central – Block search indexing with noindex:** https://developers.google.com/search/docs/crawling-indexing/block-indexing — cách dùng noindex và lý do crawler cần truy cập để đọc chỉ thị.
- **Google Search Central – Build and submit a sitemap:** https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap — cách tạo sitemap và những URL nên cung cấp.
- **Google Search Central – Learn about sitemaps:** https://developers.google.com/search/docs/crawling-indexing/sitemaps/overview — vai trò sitemap trong việc khám phá URL và giới hạn của nó.
- **Google Search Central – robots.txt specification:** https://developers.google.com/search/docs/crawling-indexing/robots/robots_txt — cú pháp và cách Google xử lý robots.txt.
- **Google Search Central – Verify Googlebot and other Google crawlers:** https://developers.google.com/search/docs/crawling-indexing/verifying-googlebot — xác minh crawler của Google khi xây dựng chính sách cho phép bot.
- **OWASP – Authorization Cheat Sheet:** https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html — nguyên tắc kiểm soát quyền ở phía ứng dụng.
- **OWASP – Authentication Cheat Sheet:** https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html — nguyên tắc xác thực danh tính và bảo vệ phiên.
- **OWASP – Web Application Firewall:** https://owasp.org/www-community/Web_Application_Firewall — vai trò và giới hạn của WAF.

Tài liệu Google mô tả hành vi crawler và cơ chế tìm kiếm; OWASP cung cấp hướng dẫn bảo mật ứng dụng. Robots và sitemap phục vụ quản lý crawl/discovery, còn việc bảo vệ thông tin cần được thiết kế theo mô hình đe dọa, quyền truy cập và quy định dữ liệu của tổ chức.

## Kết luận

`robots.txt` hướng dẫn crawler tuân thủ nên crawl đường dẫn nào; sitemap hỗ trợ phát hiện URL; `noindex` hướng dẫn công cụ tìm kiếm không đưa trang vào chỉ mục sau khi đọc được chỉ thị. Không cơ chế nào trong số này xác thực người dùng hoặc bảo vệ dữ liệu riêng tư. Thông tin nội bộ cần được bảo vệ bằng authentication, authorization và kiểm soát ở server/storage; firewall, WAF, rate limiting và mã hóa là các lớp bổ sung. Khi cấu hình SEO, hãy phân loại URL theo mục tiêu, giữ sitemap cho nội dung công khai phù hợp, cho crawler đọc `noindex` khi cần, và không bao giờ dùng `Disallow` như một biện pháp bảo mật. Nếu dữ liệu đã bị lộ, khóa truy cập tại nguồn trước rồi mới xử lý hiển thị trên công cụ tìm kiếm.
