# OWASP WSTG attack surface identification

Một bài kiểm thử bảo mật ứng dụng web chỉ có giá trị khi người kiểm thử biết rõ những ứng dụng, tên miền, máy chủ ảo và dịch vụ nào thực sự nằm trong phạm vi. Một địa chỉ IP có thể phục vụ nhiều ứng dụng; một tên miền có thể đưa người dùng tới nhiều ứng dụng ở các đường dẫn khác nhau; một máy chủ có thể mở giao diện web trên cổng không phổ biến. Nếu chỉ kiểm tra trang chủ đã được bàn giao, nhóm có thể bỏ sót cổng quản trị, môi trường thử nghiệm, ứng dụng cũ hoặc API vẫn có thể truy cập.

OWASP Web Security Testing Guide (WSTG) đặt hoạt động này trong nhóm Information Gathering. Kịch bản **Attack Surface Identification** có mã **WSTG-INFO-04**. Mục tiêu là tìm các ứng dụng web, domain, subdomain, virtual host và dịch vụ web liên quan tới hạ tầng được phép đánh giá, sau đó xác minh và lập bản đồ để các bước kiểm thử tiếp theo có phạm vi đầy đủ.

Sau bài học này, người học có thể:

- Giải thích vai trò của WSTG-INFO-04 và mối liên hệ với các kịch bản thu thập thông tin khác.
- Nhận diện ba nguyên nhân thường làm bỏ sót ứng dụng: base URL khác nhau, cổng không chuẩn và virtual host.
- Kết hợp DNS, subdomain, chứng thư số, Certificate Transparency, dữ liệu công khai và kiểm tra chủ động có giới hạn.
- Xác minh ứng dụng tìm được có thuộc phạm vi và có thể truy cập thực tế hay không.
- Lập danh mục tài sản cùng bằng chứng, độ tin cậy, chủ sở hữu và đường liên kết giữa các thành phần.

## 1. WSTG-INFO-04 trong quy trình kiểm thử

WSTG là hướng dẫn kiểm thử bảo mật ứng dụng web và web service của OWASP. WSTG-INFO-04 tập trung vào việc khám phá ứng dụng và dịch vụ web gắn với hạ tầng mục tiêu. Đây là bước xây dựng phạm vi kỹ thuật cho các hoạt động tiếp theo như nhận diện điểm vào, lập bản đồ luồng thực thi, kiểm tra xác thực, phân quyền và logic nghiệp vụ.

Tại thời điểm biên soạn, trang Latest của WSTG đang phát triển theo cấu trúc phiên bản 5.0. Trong cấu trúc này, kịch bản có tên **Attack Surface Identification**, mã WSTG-INFO-04. Kịch bản tương ứng trong WSTG v4.2 có tên **Enumerate Applications on Webserver**, vẫn dùng mã WSTG-INFO-04. Vì tên chương và cách tổ chức có thể thay đổi giữa các phiên bản, báo cáo cần ghi rõ phiên bản WSTG đã áp dụng thay vì chỉ ghi mã kiểm thử.

Các kịch bản Information Gathering liên quan gồm:

| Mã WSTG | Chủ đề | Đóng góp cho việc nhận diện bề mặt tấn công |
|---|---|---|
| WSTG-INFO-01 | Conduct Search Engine Reconnaissance for Information Leakage | Tìm tên miền, URL, tài liệu và dấu vết công khai đã được lập chỉ mục |
| WSTG-INFO-02 | Fingerprint Web Server | Nhận diện đặc điểm máy chủ web và dịch vụ đang phản hồi |
| WSTG-INFO-03 | Review Webserver Metafiles | Xem robots.txt, sitemap và các tệp metadata có thể tiết lộ đường dẫn |
| WSTG-INFO-04 | Attack Surface Identification | Khám phá ứng dụng, tên miền, virtual host và dịch vụ web liên quan |
| WSTG-INFO-05 | Review Web Page Content for Information Leakage | Xem nội dung trang, liên kết, script và thông tin được công bố |
| WSTG-INFO-06 | Identify Application Entry Points | Xác định URL, phương thức, tham số, header và điểm nhận dữ liệu |
| WSTG-INFO-07 | Map Execution Paths Through Application | Theo dõi đường đi của yêu cầu qua các chức năng và trạng thái ứng dụng |
| WSTG-INFO-08 | Fingerprint Web Application Framework | Nhận diện framework và thành phần nền tảng qua dấu hiệu có thể quan sát |
| WSTG-INFO-09 | Map Application Architecture | Xác định các thành phần và quan hệ kiến trúc của ứng dụng |

WSTG-INFO-04 trả lời câu hỏi “những ứng dụng và dịch vụ web nào đang hiện diện trong phạm vi?”. WSTG-INFO-06 đi sâu hơn vào các điểm nhận yêu cầu của một ứng dụng cụ thể. Hai hoạt động bổ sung cho nhau: khám phá ứng dụng trước, rồi lập danh sách endpoint và luồng xử lý của từng ứng dụng.

## 2. Phạm vi và quyền kiểm thử

Trước khi thu thập thông tin, cần có tài liệu phạm vi hoặc quy tắc thực hiện (Rules of Engagement). Tài liệu này phải nêu rõ tài sản được phép kiểm tra, phương pháp được phép, giới hạn tốc độ, thời gian thực hiện và đầu mối xử lý khi phát hiện hệ thống ngoài dự kiến.

Phạm vi có thể được xác định bằng một hoặc nhiều loại đầu vào:

- Tên miền gốc và danh sách subdomain được phê duyệt.
- Tên máy chủ, URL, base URL hoặc đường dẫn ứng dụng cụ thể.
- Địa chỉ IP, dải CIDR, tài khoản cloud hoặc môi trường được chỉ định.
- Tên ứng dụng, tenant, project, subscription hoặc dịch vụ do chủ sở hữu xác nhận.
- Danh sách nhà cung cấp và dịch vụ bên thứ ba được phép kiểm thử.

Phải làm rõ cả phần được phép và phần bị loại trừ. Ví dụ, một tổ chức có thể cho phép kiểm tra `portal.example.test` nhưng không cho phép quét toàn bộ địa chỉ IP của CDN dùng chung. Một subdomain tìm thấy trong Certificate Transparency có thể thuộc một nhà cung cấp khác hoặc một đơn vị không nằm trong hợp đồng. Việc nhìn thấy tên miền không tự động mở rộng quyền kiểm thử.

Trước khi chạy công cụ chủ động, ghi lại:

1. Danh sách domain, IP, cổng và URL nằm trong phạm vi.
2. Có được phép phân giải DNS chủ động, thử virtual host, quét cổng hoặc dò đường dẫn hay không.
3. Tốc độ yêu cầu, số luồng, khung giờ và giới hạn tải được chấp thuận.
4. Tài khoản thử nghiệm, vai trò được cấp và dữ liệu thử nghiệm được sử dụng.
5. Cách xử lý khi phát hiện tài sản nhạy cảm, hệ thống sản xuất hoặc tài sản có chủ sở hữu chưa rõ.

Nếu phát hiện tài sản có vẻ liên quan nhưng chưa xác minh được quyền sở hữu hoặc phạm vi, hãy ghi nhận như một ứng viên và chuyển chủ sở hữu hoặc người điều phối xác minh. Không tiếp tục quét sâu, đăng nhập, thử thông tin xác thực hay kiểm thử khai thác trên tài sản đó.

## 3. Mô hình bề mặt tấn công ứng dụng web

Bề mặt tấn công của ứng dụng web gồm các điểm mà người dùng, hệ thống khác hoặc tác nhân bên ngoài có thể tương tác. Khi làm WSTG-INFO-04, cần nhìn bề mặt này như một đồ thị quan hệ thay vì chỉ một danh sách hostname.

Một đường liên kết thường gặp là:

`Domain → DNS record → IP/CDN → port → TLS service → virtual host → base URL → web application → entry point → identity/data flow`.

Mỗi lớp có thể tạo thêm nhánh:

- Một domain có nhiều subdomain như `www`, `api`, `admin`, `stage` hoặc `support`.
- Một IP có thể phục vụ nhiều domain thông qua virtual host.
- Một virtual host có thể có nhiều ứng dụng tại các base URL như `/portal`, `/billing` và `/legacy`.
- Một máy chủ có thể chạy HTTP hoặc HTTPS trên cổng 80, 443 và các cổng khác.
- Một ứng dụng có thể gọi API, dịch vụ xác thực, CDN, object storage hoặc nhà cung cấp bên ngoài.
- Một chứng thư TLS có thể chứa nhiều hostname trong trường Subject Alternative Name (SAN).

Phân biệt các khái niệm sau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Domain/subdomain | Tên DNS trỏ tới một hoặc nhiều đích | `example.test`, `api.example.test` |
| IP/host | Địa chỉ hoặc máy chủ nhận kết nối | `203.0.113.10` |
| Port/service | Điểm tiếp nhận kết nối trên máy chủ | TCP 443, dịch vụ HTTPS |
| Virtual host | Cấu hình chọn nội dung theo hostname và thường cả TLS SNI | `portal.example.test` và `admin.example.test` cùng IP |
| Base URL | Điểm gốc của một ứng dụng, gồm scheme, host, port và path | `https://example.test/portal` |
| Application | Một hệ thống web có chức năng và ranh giới nghiệp vụ riêng | Cổng khách hàng, webmail, giao diện quản trị |
| Entry point | Nơi ứng dụng nhận yêu cầu hoặc dữ liệu | URL, API route, form, upload, webhook |

Một IP không tương đương với một ứng dụng. Một domain cũng không nhất thiết chỉ có một ứng dụng. Đây là lý do cần khảo sát các quan hệ giữa tên miền, cổng, virtual host và base URL.

## 4. Ba chiều khám phá trọng tâm của WSTG-INFO-04

### 4.1. Nhiều base URL trên cùng hostname

Địa chỉ gốc `https://www.example.test/` có thể chỉ trả về trang mặc định hoặc không có nội dung. Các ứng dụng thực tế có thể nằm tại:

- `https://www.example.test/portal`
- `https://www.example.test/helpdesk`
- `https://www.example.test/legacy`
- `https://www.example.test/admin-console`

Các đường dẫn này có thể được tìm thấy qua liên kết nội bộ, sitemap, robots.txt, tài liệu API, JavaScript, URL lịch sử hoặc nội dung đã được công cụ tìm kiếm lập chỉ mục. Một số đường dẫn không được liên kết từ trang chủ nhưng vẫn có thể truy cập nếu biết URL.

Không nên coi một đường dẫn không được quảng bá là tài nguyên bí mật. Nếu ứng dụng cần giới hạn truy cập, nó phải dùng xác thực và phân quyền đúng cách. `robots.txt` là chỉ dẫn cho crawler, không phải cơ chế kiểm soát truy cập.

### 4.2. Cổng không chuẩn

HTTP thường dùng TCP 80 và HTTPS thường dùng TCP 443, nhưng dịch vụ web có thể chạy trên cổng khác, ví dụ 8000, 8080, 8443 hoặc một cổng riêng do tổ chức lựa chọn. Giao diện quản trị, ứng dụng cũ, dashboard giám sát hoặc dịch vụ thử nghiệm có thể được công bố qua các cổng này.

Khi được cho phép, kiểm tra danh sách cổng đã thống nhất trong phạm vi. Nếu cần quét toàn bộ dải cổng TCP, phải có phê duyệt rõ ràng vì hoạt động này có thể tạo lưu lượng đáng kể và ảnh hưởng hệ thống. Không suy luận rằng một cổng là HTTP chỉ từ số cổng hoặc nhãn dịch vụ; cần xác minh giao thức bằng một yêu cầu an toàn và phù hợp.

### 4.3. Virtual host

DNS có thể ánh xạ nhiều tên miền tới cùng một IP. Máy chủ web dùng hostname trong HTTP `Host` header và thông tin Server Name Indication (SNI) trong quá trình bắt tay TLS để chọn virtual host hoặc chứng thư phù hợp.

Ví dụ, cùng một IP có thể phục vụ `www.example.test`, `mail.example.test` và `admin.example.test`. Truy cập trực tiếp IP có thể chỉ trả về trang mặc định, trong khi truy cập với hostname phù hợp sẽ trả về ứng dụng khác.

Vì vậy, cần kết hợp tên miền đã phát hiện với IP đích và xác minh phản hồi theo cả hostname và TLS. Không gửi một danh sách hostname tùy ý vào hệ thống dùng chung nếu chưa xác nhận phạm vi và giới hạn kiểm thử.

## 5. Thu thập thụ động trước khi tương tác trực tiếp

Thu thập thụ động sử dụng dữ liệu công khai hoặc dữ liệu đã có sẵn mà không chủ động tạo lưu lượng tới hạ tầng mục tiêu. Cách tiếp cận này phù hợp để tạo danh sách ứng viên ban đầu, giảm tác động và giúp ưu tiên các kiểm tra chủ động.

Các nguồn thường dùng:

| Nguồn | Thông tin có thể thu được | Giới hạn cần nhớ |
|---|---|---|
| Hồ sơ DNS công khai | A, AAAA, CNAME, NS, MX, TXT, CAA và PTR | Bản ghi có thể cũ, dùng wildcard hoặc trỏ tới hạ tầng chia sẻ |
| Passive DNS | Lịch sử hostname và địa chỉ từng được ghi nhận | Dữ liệu phụ thuộc thời điểm và độ bao phủ của nhà cung cấp |
| Search engine | URL, subdomain, tài liệu, trang đăng nhập và đường dẫn ít được liên kết | Kết quả lập chỉ mục có thể cũ hoặc thiếu |
| Certificate Transparency | Hostname xuất hiện trong chứng thư TLS đã phát hành | Chứng thư không chứng minh hostname còn hoạt động hoặc thuộc phạm vi hiện tại |
| Reverse-IP lookup | Các hostname được ghi nhận cùng địa chỉ IP | Có thể trộn nhiều khách hàng trên shared hosting hoặc CDN |
| Internet asset search engine | Banner, port, chứng thư và dấu hiệu dịch vụ công khai | Kết quả có thể cũ, không đầy đủ hoặc sai do nhận diện banner |
| Web archive | URL cũ, ứng dụng đã ngừng quảng bá và đường dẫn lịch sử | URL lưu trữ không chứng minh dịch vụ còn tồn tại |
| Tài liệu và repository công khai | Tên môi trường, endpoint, hostname, cấu trúc API và tài liệu triển khai | Cần kiểm tra nguồn, ngày cập nhật và quyền sử dụng dữ liệu |

Với mỗi dữ liệu thu được, ghi nguồn và thời điểm truy xuất. Không gộp các hostname từ nhiều nguồn thành danh sách tài sản đã xác nhận nếu chưa kiểm tra DNS, quyền sở hữu và khả năng truy cập.

### Certificate Transparency

Certificate Transparency (CT) là hệ thống ghi nhận công khai các chứng thư TLS đã được phát hành. Trường Subject Alternative Name của chứng thư có thể tiết lộ nhiều hostname, bao gồm `dev`, `staging`, `old`, `vpn` hoặc giao diện quản trị.

Quy trình xử lý dữ liệu CT:

1. Tìm chứng thư liên quan tới domain nằm trong phạm vi.
2. Trích hostname từ CN và SAN.
3. Chuẩn hóa chữ thường, bỏ bản ghi trùng và giữ lại tên đầy đủ.
4. Phân giải DNS để kiểm tra hostname còn có bản ghi hiện hành không.
5. Đối chiếu IP, CNAME, chủ sở hữu và phạm vi được duyệt.
6. Chỉ thực hiện kiểm tra chủ động sau khi xác nhận hostname thuộc phạm vi.

CT có thể chứa hostname của hệ thống đã ngừng hoạt động hoặc tên miền từng được cấp cho một dịch vụ bên thứ ba. Không được xem mọi kết quả CT là tài sản đang hoạt động.

## 6. DNS và khám phá subdomain

DNS enumeration giúp tìm các tên liên quan tới domain mục tiêu và xác định đích mà chúng phân giải tới. Có hai nhóm phương pháp.

**Thụ động:** tra cứu dữ liệu DNS công khai, passive DNS, search engine, CT log, reverse-IP và các nguồn dữ liệu đã lập chỉ mục. Những phương pháp này không trực tiếp kiểm tra dịch vụ ứng dụng.

**Chủ động:** gửi truy vấn trực tiếp tới DNS, phân giải danh sách hostname, kiểm tra zone transfer hoặc tạo candidate bằng wordlist và permutation. Các hoạt động này có thể được ghi log và cần nằm trong phạm vi được duyệt.

Một số truy vấn DNS cơ bản trên domain thử nghiệm đã được cấp phép:

```bash
# Các bản ghi địa chỉ IPv4 và IPv6
dig A example.test +short
dig AAAA example.test +short

# Máy chủ DNS và các bản ghi thư điện tử
dig NS example.test +short
dig MX example.test +short

# Bản ghi TXT và chính sách chứng thư
dig TXT example.test +short
dig CAA example.test +short

# Reverse DNS cho một địa chỉ IP thuộc phạm vi
dig -x 203.0.113.10 +short
```

Với công cụ thu thập subdomain, có thể dùng chế độ thụ động trước:

```bash
subfinder -d example.test -silent
amass enum -passive -d example.test
```

Kết quả cần được hợp nhất, chuẩn hóa và phân giải lại. Nếu dùng wordlist, permutation hoặc brute force, phải đặt giới hạn tốc độ và số lượng truy vấn theo quy tắc thực hiện. Chỉ thử zone transfer trên máy chủ DNS được nêu rõ trong phạm vi; không coi việc thử một máy chủ cùng nhà cung cấp là quyền kiểm tra toàn bộ hạ tầng.

Wildcard DNS là nguồn gây nhầm lẫn phổ biến. Một hệ thống có thể trả về cùng IP cho mọi tên ngẫu nhiên dưới domain. Hãy kiểm tra bằng một hostname ngẫu nhiên làm đối chứng và xác minh nội dung HTTP/TLS trước khi kết luận candidate là ứng dụng thật.

## 7. Xác minh virtual host và TLS SNI

Khi nhiều hostname cùng phân giải tới một IP, cần xác định hostname nào thực sự phục vụ ứng dụng. Dữ liệu có thể đến từ DNS, CT, reverse-IP, cấu hình được chủ sở hữu cung cấp hoặc liên kết trong ứng dụng.

Đối với HTTPS, hostname được dùng trong SNI để chọn chứng thư trong quá trình bắt tay TLS; sau đó HTTP `Host` header giúp máy chủ chọn nội dung virtual host. Công cụ kiểm tra cần gửi đúng hostname và SNI. Truy cập IP đơn thuần có thể nhận chứng thư mặc định hoặc trang mặc định và không đại diện cho tất cả ứng dụng trên IP đó.

Ví dụ kiểm tra một hostname đã được phê duyệt tại một IP thử nghiệm dành riêng cho tài liệu:

```bash
curl --resolve portal.example.test:443:203.0.113.10 \
  --head https://portal.example.test/
```

Lệnh trên buộc kết nối tới IP chỉ định nhưng vẫn dùng hostname trong URL, do đó giữ đúng Host header và SNI. Chỉ sử dụng với hostname và IP được cho phép. Ghi lại mã trạng thái, chứng thư, redirect, tiêu đề phản hồi và thời điểm kiểm tra.

Không dùng `Host` header để thử tên miền ngoài phạm vi hoặc để vượt qua cơ chế kiểm soát truy cập. Nếu phản hồi thay đổi theo hostname, hãy ghi nhận đó là bằng chứng về virtual host và chuyển sang xác minh chủ sở hữu, ứng dụng và mức phơi lộ.

## 8. Khám phá ứng dụng ở base URL và đường dẫn ít hiển thị

Một ứng dụng có thể nằm dưới path prefix thay vì root. Các nguồn giúp tìm base URL gồm:

- Liên kết trong HTML, menu, footer và trang lỗi.
- `robots.txt`, `sitemap.xml`, tệp manifest và tài liệu `security.txt`.
- Tài liệu OpenAPI/Swagger, GraphQL schema được công bố hợp lệ và tài liệu tích hợp.
- JavaScript bundle, source map, cấu hình frontend và các URL được tham chiếu trong mã phía máy khách.
- URL lịch sử từ web archive hoặc search engine.
- Đường dẫn trong redirect, cookie path, form action và liên kết từ ứng dụng cùng tổ chức.
- Danh sách ứng dụng, reverse proxy và cấu hình gateway do chủ sở hữu cung cấp.

Nếu phạm vi cho phép content discovery, hãy dùng danh sách đường dẫn phù hợp, giới hạn tốc độ và dừng khi xuất hiện dấu hiệu quá tải hoặc tác động bất thường. Ghi nhận các phản hồi như 200, 30x, 401, 403 và 404; không dựa vào mã trạng thái đơn lẻ để kết luận ứng dụng tồn tại hay không. Ví dụ, một reverse proxy có thể trả 200 cho trang fallback với mọi đường dẫn.

Đối với mỗi base URL được xác nhận, ghi scheme, hostname, port, path prefix, tên ứng dụng, môi trường và yêu cầu xác thực. Một đường dẫn `/admin` có thể chỉ là trang đăng nhập hợp lệ; việc nhận diện nó không đồng nghĩa đã phát hiện lỗ hổng.

## 9. Nhận diện dịch vụ web trên cổng không chuẩn

Danh sách cổng cần kiểm tra được quyết định bởi phạm vi và mục tiêu đánh giá. Với một IP được phê duyệt, ví dụ sau chỉ kiểm tra một số cổng TCP thường gặp trong môi trường web:

```bash
nmap -Pn -sT -sV -p 80,443,8000,8080,8443 203.0.113.10
```

Trong đó:

- `-Pn` bỏ qua bước dò host discovery mặc định.
- `-sT` dùng TCP connect scan.
- `-sV` thử nhận diện dịch vụ.
- `-p` giới hạn danh sách cổng được kiểm tra.

Đây là ví dụ minh họa cho tài sản đã được phê duyệt. Nếu cần quét dải cổng rộng hơn, phải xác nhận riêng về phạm vi, thời gian, tốc độ và khả năng chịu tải. Không quét IP dùng chung của CDN hoặc nhà cung cấp chỉ vì một domain của tổ chức phân giải tới IP đó.

Khi công cụ nhận diện một cổng là `http`, `https`, `ssl` hoặc `unknown`, cần xác minh giao thức. Một dịch vụ TLS không nhất thiết là HTTPS; một dịch vụ có banner HTTP có thể là proxy hoặc giao diện quản trị. Dùng yêu cầu GET/HEAD nhẹ hoặc trình duyệt trong phạm vi cho phép để xác định phản hồi, sau đó gắn kết quả với hostname và ứng dụng cụ thể.

## 10. Xác minh và phân loại ứng viên tài sản

Một hostname hoặc port chỉ nên trở thành tài sản đã xác nhận sau khi có đủ bằng chứng phù hợp. Có thể dùng các trạng thái sau:

| Trạng thái | Điều kiện | Hành động tiếp theo |
|---|---|---|
| Candidate | Được tìm thấy qua CT, search engine, passive DNS hoặc nguồn dữ liệu khác | Kiểm tra DNS, chủ sở hữu và phạm vi |
| Resolved | Có bản ghi DNS hoặc địa chỉ IP hiện hành | Kiểm tra quan hệ CNAME, IP, shared hosting và chủ sở hữu |
| Reachable | Có phản hồi mạng hoặc dịch vụ từ vị trí kiểm tra | Ghi port, giao thức, thời gian và điều kiện truy cập |
| Application confirmed | Có bằng chứng về ứng dụng, virtual host hoặc base URL cụ thể | Đưa vào inventory và xác định chủ sở hữu |
| In scope | Chủ sở hữu và quy tắc thực hiện xác nhận tài sản thuộc phạm vi | Chuyển sang các bước kiểm thử được phê duyệt |
| Out of scope | Tài sản không thuộc phạm vi hoặc do bên thứ ba kiểm soát | Dừng kiểm tra chủ động và ghi lý do loại trừ |
| Retired/unreachable | Tài sản không còn phân giải hoặc không phản hồi tại thời điểm kiểm tra | Ghi thời điểm, giữ lịch sử và xác minh với chủ sở hữu |

Không nên gộp `resolved`, `reachable` và `in scope` thành một trạng thái. Một hostname có thể phân giải nhưng không có dịch vụ web; một IP có thể phản hồi nhưng thuộc nhà cung cấp; một ứng dụng có thể tồn tại nhưng bị loại trừ khỏi đánh giá hiện tại.

## 11. Lập inventory và bản đồ quan hệ

Inventory nên cho phép người khác tái hiện kết quả và hiểu vì sao một tài sản được đưa vào phạm vi. Mỗi bản ghi tối thiểu nên có:

| Trường | Nội dung |
|---|---|
| Asset ID | Định danh ổn định trong hồ sơ đánh giá |
| Hostname/domain | Tên đầy đủ, chuẩn hóa chữ thường |
| IP/CNAME | Địa chỉ hoặc đích DNS tại thời điểm kiểm tra |
| Port/protocol | Cổng, TCP/UDP nếu có và giao thức được xác minh |
| TLS/SNI | Chứng thư, SAN, hostname SNI và thời hạn nếu có |
| Virtual host | Hostname gửi trong HTTP và nội dung nhận được |
| Base URL/application | Scheme, host, port, path prefix và tên ứng dụng |
| Environment | Production, staging, development, test hoặc chưa xác định |
| Owner | Nhóm kỹ thuật, nhóm nghiệp vụ hoặc nhà cung cấp |
| Scope status | In scope, candidate, out of scope hoặc chưa xác minh |
| Discovery method | Passive DNS, CT, search, browser, DNS query, port scan… |
| Evidence | Log, ảnh chụp, phản hồi, kết quả DNS hoặc tham chiếu nguồn |
| Confidence | Cao, trung bình hoặc thấp cùng lý do |
| Last verified | Ngày giờ và múi giờ kiểm tra gần nhất |

Sau khi lập inventory, vẽ đồ thị liên kết domain → IP → port → virtual host → base URL → application. Nếu đã có dữ liệu kiến trúc, bổ sung CDN, WAF, reverse proxy, API gateway, dịch vụ xác thực, backend và nhà cung cấp. Đánh dấu rõ quan hệ đã xác nhận và quan hệ mới suy luận.

Đồ thị giúp tìm các điểm có khả năng dùng chung: nhiều ứng dụng cùng một gateway, nhiều hostname cùng chứng thư, các môi trường cùng tài khoản cloud hoặc các ứng dụng cùng cơ chế xác thực. Những quan hệ này định hướng bước kiểm thử tiếp theo, nhưng không tự chứng minh một ứng dụng có thể truy cập dữ liệu của ứng dụng khác.

## 12. Quy trình thực hiện từ đầu đến cuối

Một quy trình có thể tổ chức thành năm giai đoạn:

1. **Xác nhận đầu vào:** đọc phạm vi, domain, IP, tài sản loại trừ, phương pháp và giới hạn đã duyệt.
2. **Thu thập thụ động:** tìm DNS, CT, passive DNS, reverse-IP, search engine, archive và tài liệu công khai.
3. **Tạo ứng viên:** chuẩn hóa hostname, loại bản ghi trùng, ghi nguồn và phân loại độ tin cậy ban đầu.
4. **Xác minh chủ động có kiểm soát:** phân giải DNS, kiểm tra cổng được duyệt, xác minh SNI/Host, base URL và phản hồi ứng dụng.
5. **Lập inventory và bàn giao:** xác nhận chủ sở hữu, trạng thái phạm vi, bằng chứng, quan hệ và các câu hỏi còn mở.

```mermaid
flowchart TD
    A[Phạm vi và quy tắc kiểm thử] --> B[Thu thập thụ động]
    B --> C[Danh sách hostname và dịch vụ ứng viên]
    C --> D{Đã xác minh quyền sở hữu và phạm vi?}
    D -->|Chưa| E[Ghi nhận và yêu cầu xác minh]
    D -->|Rồi| F[Kiểm tra chủ động có giới hạn]
    F --> G[DNS, IP, port, SNI, Host và base URL]
    G --> H[Inventory và đồ thị tài sản]
    H --> I[Bàn giao cho các bước kiểm thử tiếp theo]
```

Ở mỗi giai đoạn, lưu lại đầu vào và đầu ra. Nếu phát hiện tài sản ngoài phạm vi, chuyển về bước xác minh và dừng kiểm tra chủ động cho tới khi có quyết định rõ ràng.

## 13. Tình huống thực hành: một IP phục vụ nhiều ứng dụng

Nhóm kiểm thử được giao `portal.example.test` và IP `203.0.113.10` trong môi trường lab. Quy tắc thực hiện cho phép thu thập DNS thụ động, kiểm tra một số cổng TCP đã thống nhất và gửi yêu cầu HTTP nhẹ. Không có quyền thử đăng nhập, khai thác hoặc quét IP của nhà cung cấp dùng chung.

### Bước 1: Thu thập thụ động

Nhóm tra cứu DNS của `portal.example.test`, kiểm tra chứng thư TLS và tìm hostname liên quan trong CT log. Kết quả cho thấy `api.example.test` và `stage.example.test` xuất hiện trong SAN của một chứng thư cũ. Reverse-IP cũng trả về một số hostname khác, nhưng có dấu hiệu dùng chung hạ tầng CDN.

Các hostname mới được đưa vào danh sách candidate. Nhóm ghi nguồn, thời gian và trạng thái chứng thư; không kết luận rằng tất cả đều đang hoạt động.

### Bước 2: Xác minh DNS và phạm vi

`api.example.test` phân giải tới IP lab đã được cấp và chủ sở hữu xác nhận thuộc cùng sản phẩm. `stage.example.test` phân giải tới một nhà cung cấp bên ngoài, chưa có xác nhận phạm vi. Nhóm đánh dấu `api.example.test` là ứng viên có thể kiểm tra tiếp và giữ `stage.example.test` ở trạng thái chờ xác minh.

Các hostname khác từ reverse-IP không được đưa vào quét vì IP có thể được chia sẻ với khách hàng khác.

### Bước 3: Kiểm tra cổng và virtual host

Trên IP được phê duyệt, nhóm kiểm tra các cổng trong danh sách cho phép. Kết quả cho thấy HTTPS ở 443 và một dịch vụ web khác ở 8443. Nhóm dùng hostname được xác nhận để kiểm tra SNI và Host header. Cổng 8443 trả về một trang đăng nhập có tên ứng dụng quản trị; nhóm ghi nhận hostname, chứng thư, tiêu đề trang và mã phản hồi mà không thử thông tin xác thực.

### Bước 4: Tìm base URL

Trang portal có liên kết tới `/billing`. Sitemap của ứng dụng cũng liệt kê `/api/docs`. Nhóm xác minh các đường dẫn này bằng yêu cầu nhẹ trong phạm vi được duyệt. `/billing` là ứng dụng nghiệp vụ riêng; `/api/docs` là tài liệu API. Hai base URL được ghi thành hai bản ghi liên kết với cùng virtual host.

### Bước 5: Bàn giao

Inventory cuối cùng có `portal.example.test`, `api.example.test`, hai base URL trên portal và một giao diện quản trị trên cổng 8443. `stage.example.test` vẫn là candidate ngoài phạm vi đang chờ chủ sở hữu xác nhận. Nhóm bàn giao các ứng dụng đã xác nhận cho bước lập bản đồ entry point và kiểm thử bảo mật tiếp theo.

| Ứng viên | Bằng chứng | Trạng thái cuối |
|---|---|---|
| `portal.example.test:443/` | DNS, TLS và phản hồi HTTP | In scope, application confirmed |
| `portal.example.test:443/billing` | Sitemap và phản hồi ứng dụng riêng | In scope, application confirmed |
| `portal.example.test:443/api/docs` | Liên kết và tài liệu API | In scope, application confirmed |
| `portal.example.test:8443/` | Port scan giới hạn, SNI và trang đăng nhập | In scope, management interface identified |
| `api.example.test:443/` | CT, DNS và phản hồi HTTPS | In scope, application confirmed |
| `stage.example.test` | Chứng thư cũ, DNS trỏ tới nhà cung cấp ngoài | Candidate, pending scope confirmation |

Tình huống cho thấy cần phân biệt kết quả phát hiện với kết quả xác minh. Một hostname có thể được tìm thấy nhưng không còn hoạt động; một IP có thể chứa nhiều virtual host; một hostname có thể có nhiều ứng dụng ở các base URL khác nhau.

## 14. Bằng chứng và báo cáo kết quả

Một kết quả discovery tốt phải có thể kiểm tra lại. Mỗi phát hiện nên ghi:

- Phạm vi gốc và phiên bản WSTG sử dụng.
- Công cụ, phương pháp và thời điểm thực hiện.
- Nguồn phát hiện: DNS, CT, search engine, reverse-IP, HTTP response hay port scan.
- Hostname, IP, port, protocol, SNI, Host header và base URL đã xác minh.
- Kết quả quan sát: mã trạng thái, redirect, chứng thư, title, banner hoặc nội dung nhận diện.
- Chủ sở hữu, môi trường và trạng thái trong/ngoài phạm vi.
- Độ tin cậy, giới hạn dữ liệu và bước xác minh còn thiếu.
- Bằng chứng gốc hoặc vị trí lưu bằng chứng theo quy trình của tổ chức.

Không đưa token, cookie phiên, dữ liệu cá nhân hoặc nội dung nhạy cảm vào báo cáo rộng. Nếu cần lưu request/response đầy đủ, hãy bảo vệ tệp bằng quyền truy cập phù hợp và che thông tin bí mật trong bản chia sẻ.

Phần kết quả nên phân biệt:

1. **Tài sản đã xác nhận:** có bằng chứng hiện hành và chủ sở hữu/phạm vi rõ.
2. **Ứng viên cần xác minh:** có dấu vết nhưng chưa chứng minh còn hoạt động hoặc thuộc phạm vi.
3. **Tài sản loại trừ:** ngoài phạm vi, bên thứ ba hoặc đã được chủ sở hữu xác nhận không thuộc mục tiêu.
4. **Giới hạn đánh giá:** phương pháp chưa được phép, nguồn dữ liệu không có, hoặc hệ thống không phản hồi trong thời gian kiểm tra.

## 15. Sai lầm thường gặp

- **Đồng nhất IP với ứng dụng:** một IP có thể chứa nhiều virtual host và cổng. Hãy kiểm tra hostname, SNI và dịch vụ theo phạm vi.
- **Chỉ kiểm tra trang chủ:** ứng dụng có thể nằm ở path prefix khác. Hãy đối chiếu sitemap, liên kết, tài liệu và URL lịch sử.
- **Chỉ kiểm tra cổng 80/443:** giao diện web có thể nằm trên cổng khác. Hãy dùng danh sách cổng đã được phê duyệt.
- **Coi CT log là inventory hiện hành:** chứng thư cũ không chứng minh hostname còn hoạt động. Hãy phân giải và xác minh lại.
- **Quét IP dùng chung:** reverse-IP hoặc DNS có thể cho thấy nhiều tenant. Hãy xác minh quyền kiểm soát trước khi chủ động kiểm tra.
- **Bỏ qua SNI và Host header:** truy cập IP trực tiếp có thể chỉ trả về virtual host mặc định. Hãy kiểm tra với hostname đã biết.
- **Coi robots.txt là kiểm soát truy cập:** tệp này chỉ là chỉ dẫn crawler và có thể làm lộ tên đường dẫn. Quyền truy cập phải được kiểm tra riêng.
- **Tin tuyệt đối vào banner:** header `Server` hoặc dấu hiệu framework có thể bị ẩn, sửa hoặc thuộc reverse proxy. Hãy kết hợp nhiều bằng chứng.
- **Gộp candidate với tài sản trong phạm vi:** một tên miền tìm được chưa phải quyền kiểm thử. Hãy có bước xác nhận chủ sở hữu và phạm vi.
- **Không ghi thời điểm và nguồn:** dữ liệu DNS, CT và asset search thay đổi theo thời gian. Hãy giữ nguồn và timestamp để kết quả có thể tái lập.

## 16. Checklist WSTG-INFO-04

### Trước khi kiểm tra

- [ ] Có phạm vi domain, IP, URL, cổng và tài sản loại trừ được phê duyệt.
- [ ] Đã thống nhất phương pháp thụ động/chủ động, giới hạn tốc độ và thời gian thực hiện.
- [ ] Đã xác định đầu mối liên hệ và quy trình khi phát hiện tài sản ngoài phạm vi.
- [ ] Đã ghi phiên bản WSTG và mã kịch bản sử dụng.

### Khám phá

- [ ] Thu thập DNS, passive DNS, search engine, reverse-IP và CT log.
- [ ] Tìm subdomain, hostname, chứng thư và URL lịch sử.
- [ ] Kiểm tra các base URL và path prefix đã được phát hiện.
- [ ] Xem xét cổng không chuẩn trong giới hạn đã duyệt.
- [ ] Kiểm tra virtual host bằng hostname, Host header và SNI phù hợp.
- [ ] Đối chiếu ứng dụng, môi trường, giao diện quản trị và dịch vụ liên quan.

### Xác minh và bàn giao

- [ ] Phân giải và kiểm tra trạng thái hoạt động của từng hostname.
- [ ] Xác nhận chủ sở hữu và trạng thái in scope/out of scope.
- [ ] Loại bản ghi trùng, wildcard và dữ liệu lỗi thời.
- [ ] Lập inventory có nguồn, timestamp, bằng chứng và độ tin cậy.
- [ ] Vẽ quan hệ domain → IP → port → virtual host → base URL → application.
- [ ] Ghi rõ ứng viên chưa xác minh và giới hạn của hoạt động đánh giá.
- [ ] Bàn giao danh sách ứng dụng đã xác nhận cho bước nhận diện entry point và kiểm thử tiếp theo.

## 17. Kết luận

WSTG-INFO-04 giúp nhóm kiểm thử xây dựng bức tranh đầy đủ hơn về các ứng dụng web có thể truy cập trong phạm vi đã được duyệt. Cần khảo sát đồng thời base URL, cổng không chuẩn và virtual host; kết hợp DNS, subdomain, chứng thư, CT log và dữ liệu công khai; sau đó xác minh chủ sở hữu, khả năng truy cập và trạng thái phạm vi. Inventory có bằng chứng và đồ thị quan hệ là đầu vào quan trọng để các bước kiểm thử tiếp theo không bỏ sót ứng dụng, đồng thời giữ hoạt động đánh giá trong giới hạn được cho phép.

## Tài liệu tham khảo

- [OWASP Web Security Testing Guide — Attack Surface Identification (Latest)](https://wstg.owasp.org/latest/05-Information_Gathering/04-Attack_Surface_Identification/)
- [OWASP WSTG v4.2 — Enumerate Applications on Webserver (WSTG-INFO-04)](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/01-Information_Gathering/04-Enumerate_Applications_on_Webserver/)
- [OWASP Web Security Testing Guide — Project home and version guidance](https://wstg.owasp.org/)
