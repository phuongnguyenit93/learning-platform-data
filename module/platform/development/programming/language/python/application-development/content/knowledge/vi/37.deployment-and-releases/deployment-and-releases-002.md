# Chuẩn bị cấu hình production, tên miền và HTTPS

> **Trọng tâm bài học:** Rà soát cấu hình production, quyền sử dụng tên miền và vòng đời HTTPS như một hợp đồng phát hành có bằng chứng. **Nguyên tắc cốt lõi:** Chỉ cho qua hồ sơ khi mọi điều kiện bắt buộc đều đạt trong đúng phạm vi; dữ kiện thiếu hoặc chưa biết phải chặn phát hành, không được đổi cấu hình để bỏ bảo vệ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt cấu hình công khai, thông tin bí mật và bằng chứng vận hành.
- Giải thích tại sao một tên miền, một chứng thư và một cờ “HTTPS” chưa đủ tạo thành dịch vụ production an toàn.
- Xác định điểm kết thúc TLS và điều kiện để ứng dụng tin thông tin do proxy chuyển tiếp.
- Lập hồ sơ sở hữu, phê duyệt, gia hạn và phương án trở về trạng thái an toàn.
- Quyết định cho qua hay chặn một bản phát hành từ dữ kiện ngoại tuyến, kể cả khi dữ kiện thiếu.

## 1. Bối cảnh và mô hình tư duy

Một ứng dụng Python có thể vượt qua kiểm thử nghiệp vụ nhưng vẫn chưa sẵn sàng phát hành: cấu hình còn dành cho phát triển, tên miền chưa được chủ sở hữu duyệt, hoặc việc gia hạn chứng thư không có người chịu trách nhiệm. Bài này xây dựng cách rà soát ba phần đó như một hợp đồng phát hành có bằng chứng, thay vì một danh sách cờ bật tắt.

Trong phạm vi xây dựng và phát hành ứng dụng Python, công cụ dòng lệnh, tiến trình tác vụ nền và dịch vụ web cần cùng một nguyên tắc quản lý cấu hình. Riêng dịch vụ WSGI/ASGI còn cần xác định ranh giới HTTPS và độ tin cậy của reverse proxy.

> **Phạm vi thực hành:** chỉ đọc, phân loại và tính toán trên hồ sơ tổng hợp ngoại tuyến do nhóm học tập giả lập sở hữu. Các nhãn `HOST_WEB_A`, `EDGE_A`, `APP_A` là mã hồ sơ, không phải hostname, địa chỉ hay tài nguyên có thể kết nối. Không chạy ứng dụng, gửi yêu cầu mạng, tra DNS, cấp/gia hạn chứng thư, cấu hình dịch vụ hoặc truy cập tài khoản. Không có khóa, mật khẩu, token hay nội dung chứng thư trong bài. Liên kết tài liệu chỉ dùng để tra cứu kiến thức, không phải đích triển khai.

Kiến thức đầu vào: biết biến cấu hình, kiểu dữ liệu Python, HTTP request/response và vai trò khái quát của WSGI hoặc ASGI. Bài không hướng dẫn dựng máy chủ hay thao tác hệ thống thật.

### Ba lớp không được đánh đồng

| Lớp | Câu hỏi cần trả lời | Bằng chứng trong hồ sơ học tập |
|---|---|---|
| Cấu hình ứng dụng | Đúng môi trường, đúng kiểu, không còn chế độ phát triển? | Bản cấu hình đã che thông tin nhạy cảm, phiên bản hợp đồng cấu hình |
| Danh tính và định tuyến | Tên được dùng đã được sở hữu, cho phép và gắn với đích đúng? | Phiếu phê duyệt tên, phiên bản thiết kế DNS và đường đi |
| Kênh truyền và vận hành | TLS bảo vệ đoạn nào, ai gia hạn và xử lý khi có lỗi? | Sơ đồ TLS, trạng thái kiểm chứng đã ghi sẵn, lịch và chủ thể gia hạn |

“Fail closed” trong bài nghĩa là khi một điều kiện bắt buộc không đạt hoặc chưa biết, **chặn phát hành hoặc từ chối thao tác cần điều kiện đó**, không tự bỏ bảo vệ để tiếp tục. Nó không có nghĩa cứ một thành phần chậm là tắt toàn bộ hệ thống.

## 2. Thiết kế hợp đồng cấu hình production

### 2.1. Tách mã nguồn khỏi giá trị theo môi trường

Một gói phát hành nên được nhận diện bằng phiên bản cố định; cấu hình mô tả cách gói đó hoạt động ở môi trường đã chọn. Tránh một gói khác nhau không thể truy vết cho từng môi trường. Đồng thời, không coi “cùng một gói” là “mọi môi trường dùng chung dữ liệu và quyền truy cập”.

Chia thông tin thành ba nhóm:

| Nhóm | Ví dụ về loại thông tin, không phải giá trị thật | Cách thể hiện trong hồ sơ |
|---|---|---|
| Không bí mật | Môi trường, mã bản phát hành, timeout, chế độ log, mã tên đã duyệt | Có thể lưu bản khai để so sánh thay đổi |
| Bí mật | Thông tin xác thực cơ sở dữ liệu, bí mật ký của ứng dụng | Chỉ ghi trạng thái sẵn sàng và người quản lý, không ghi vật liệu bí mật |
| Bằng chứng | Phê duyệt cấu hình, lần kiểm tra gia hạn, phiên bản topology | Mã bằng chứng, thời điểm và phạm vi áp dụng |

Biến môi trường là một cách truyền giá trị, không tự biến giá trị thành bí mật. Hồ sơ rà soát không cần bản chụp toàn bộ môi trường tiến trình. Chỉ cần biết các trường bắt buộc đã được cấp đúng quyền và đúng môi trường.

### 2.2. Quy định kiểu, miền giá trị và quan hệ giữa các trường

Hợp đồng cấu hình cần nêu rõ:

1. Trường nào bắt buộc, trường nào có mặc định an toàn.
2. Kiểu dữ liệu chấp nhận và cách biểu diễn hợp lệ.
3. Giới hạn giá trị, đơn vị và các quan hệ liên trường.
4. Nguồn nào được phép ghi đè và thứ tự ưu tiên đã duyệt.
5. Điều kiện khiến cấu hình bị từ chối.

Ví dụ về quy tắc thiết kế của nhóm giả lập:

| Trường logic | Quy tắc của bài | Khi thiếu hoặc sai |
|---|---|---|
| Môi trường | Phải ghi rõ `production` cho hồ sơ phát hành này | Chặn, không ngầm chọn development |
| Debug và tự nạp lại mã | Đều phải tắt | Chặn phát hành |
| Danh sách host | Không rỗng, chỉ chứa nhãn đã duyệt khi rà soát | Chặn, không mở rộng ra tất cả |
| Timeout | Số dương, ghi đơn vị giây và quan hệ với ngân sách xử lý | Trả lỗi cấu hình, không đổi thành “không giới hạn” |
| Bí mật bắt buộc | Chỉ ghi trạng thái khả dụng, không ghi giá trị | Chặn thành phần cần bí mật đó |
| Cơ sở dữ liệu và hàng đợi | Mã môi trường phải trùng môi trường ứng dụng | Chặn phần phụ thuộc bị trộn môi trường |
| Log | Có mã bản phát hành và mã sự kiện; không chứa nội dung nhạy cảm | Chưa đủ bằng chứng để duyệt |

Nếu một nguồn dùng chuỗi văn bản để biểu diễn boolean, bộ nạp phải có quy tắc chuyển đổi tường minh. Không suy luận “có chữ là bật” hay chấp nhận một giá trị lạ như thể nó là mặc định. Trong hồ sơ YAML ở bài tập, `false` là boolean; `"false"` là chuỗi và bị từ chối theo hợp đồng của bài.

### 2.3. Cùng một hợp đồng cho web, CLI và tác vụ nền

Web, CLI quản trị và worker có thể đọc cùng nhóm cấu hình nhưng không nên có cùng mọi quyền. Một worker chỉ xử lý tác vụ không cần quyền thay đổi tên miền hay chứng thư. CLI thực hiện nghiệp vụ nội bộ cũng không tự được miễn kiểm tra môi trường.

Khi rà soát, so sánh mã bản phát hành, phiên bản cấu hình và môi trường của từng thành phần. Hồ sơ chỉ ghi “web đã đúng” chưa chứng minh worker hoặc lệnh quản trị dùng cấu hình tương ứng. Đặc biệt, việc thay đổi cấu hình kết nối dữ liệu cần kế hoạch tương thích và hoàn nguyên riêng, không gộp thành một cờ HTTPS.

## 3. Tên miền: xác nhận quyền trước khi nói đến DNS

### 3.1. Bốn vai trò cần phân biệt

- **Chủ sở hữu tên miền:** chịu trách nhiệm về quyền sử dụng và thời hạn đăng ký.
- **Người được quyền quản lý DNS:** chỉ được thay đổi trong phạm vi đã giao.
- **Chủ dịch vụ:** duyệt tên nào được ứng dụng phục vụ và mục đích sử dụng.
- **Chủ thể quản lý TLS:** chịu trách nhiệm vòng đời chứng thư tại điểm kết thúc TLS.

Một người có thể giữ nhiều vai trò, nhưng hồ sơ vẫn phải tách trách nhiệm. Có khả năng sửa DNS không đồng nghĩa có phê duyệt phục vụ mọi tên. Một chứng thư đã được cấp cũng không thay thế việc tổ chức duyệt tên và dịch vụ.

Một phiếu tên miền đủ để rà soát cần có mã tên, chủ sở hữu, phạm vi ủy quyền, dịch vụ được phép sử dụng, người duyệt, thời hạn hiệu lực, người nhận cảnh báo và quyết định khi ngừng dịch vụ. Trong bài, mọi phiếu đều là dữ liệu giả lập, không cần tìm tên thật để điền vào.

### 3.2. Hiểu bản ghi mà không thao tác DNS

Về khái niệm, A ánh xạ tên đến IPv4, AAAA đến IPv6; CNAME trỏ một tên sang tên chuẩn khác, không phải chuyển hướng HTTP. TTL mô tả thời gian bộ phân giải có thể lưu phản hồi trước khi xác thực lại. Đây là các khái niệm của [tài liệu loại bản ghi DNS của Cloudflare](https://developers.cloudflare.com/dns/manage-dns-records/reference/dns-record-types/).

Hồ sơ thay đổi DNS nên cho biết loại bản ghi dự kiến, mã đích được duyệt, TTL với đơn vị, các đường IPv4/IPv6 có liên quan và khả năng khôi phục. Không cần chép địa chỉ thật vào tài liệu học tập.

```yaml
# Hồ sơ thiết kế ngoại tuyến, không phải zone file hay cấu hình nhà cung cấp.
record_id: DNS_PLAN_A
name_ref: HOST_WEB_A
owner_ref: TEAM_DOMAIN_A
approval_ref: APPROVAL_A
planned_record_type: CNAME
planned_target_ref: EDGE_A
planned_ttl_seconds: 300
ipv6_review: COVERED_BY_APPROVED_PLAN
rollback_plan_ref: RETURN_PLAN_A
```

`300` giây là số liệu tự đặt cho tình huống, không phải khuyến nghị mặc định. TTL thấp không làm mọi bộ nhớ đệm biến mất ngay. Vì vậy kế hoạch đổi tên/đích phải xét trạng thái cũ còn tồn tại, không hứa “quay lại tức thì”. Một đường IPv4 đúng nhưng đường IPv6 cũ vẫn nằm ngoài phạm vi đã duyệt là hồ sơ chưa hoàn chỉnh.

### 3.3. Đừng nhầm ba danh sách tên

- Danh sách DNS mô tả tên được phân giải theo thiết kế.
- Danh sách tên trên chứng thư mô tả danh tính mà chứng thư bao phủ.
- Danh sách host ứng dụng chấp nhận mô tả phạm vi ứng dụng được phục vụ.

Ba danh sách có liên hệ nhưng không thay thế nhau. Nhóm nên có một bảng đối chiếu theo mã tên để phát hiện tên thiếu, dư hoặc thuộc dịch vụ khác. Một tên phụ dùng để chuyển hướng cũng cần được xét quyền sở hữu và TLS cho phần truy cập HTTPS của chính nó.

## 4. HTTPS và vòng đời chứng thư

### 4.1. Đánh dấu từng đoạn TLS

```text
TRINH_DUYET_GIA_LAP
        |
        | TLS: hồ sơ EDGE_A chịu trách nhiệm
        v
      EDGE_A                 <- kết thúc TLS phía ngoài
        |
        | kết nối nội bộ: chính sách riêng, phải được duyệt
        v
  WSGI_HOAC_ASGI_A
        |
        v
      APP_A
```

Sơ đồ này không khẳng định đường nội bộ tự an toàn. Có thể cần TLS cho cả đoạn nội bộ tùy yêu cầu và ranh giới hạ tầng. Đường truyền có mã hóa và quyền được tin thông tin do một proxy cung cấp là hai quyết định khác nhau.

Trong hồ sơ TLS, cần biết danh tính mong đợi, chuỗi tin cậy, thời gian hiệu lực và nơi chứng thư đang được sử dụng. Khi ứng dụng Python đóng vai trò máy khách đến dịch vụ khác, kiểm tra tên và kiểm tra chứng thư vẫn cần được giữ nguyên; tài liệu [`ssl` của Python](https://docs.python.org/3/library/ssl.html#ssl.SSLContext.check_hostname) phân biệt các cơ chế này. Bài chỉ dùng trạng thái tổng hợp đã cho, không tạo kết nối để kiểm chứng.

### 4.2. Cấp được một lần chưa phải vận hành được

Một hồ sơ vòng đời nên trả lời:

| Mốc | Câu hỏi rà soát |
|---|---|
| Cho phép sử dụng | Các mã tên nào được chủ sở hữu duyệt cho dịch vụ này? |
| Xác nhận quyền kiểm soát | Cách xác nhận nào được tổ chức cho phép, do ai quản lý? |
| Sử dụng tại điểm TLS | Phiên bản chứng thư nào được ghi nhận tại từng điểm kết thúc TLS? |
| Gia hạn | Ai quản lý tự động hóa, ai dự phòng, khi nào cần xem xét lại? |
| Sau gia hạn | Có bằng chứng các điểm TLS đã dùng bản mới, không chỉ bằng chứng bản mới tồn tại? |
| Sự cố hoặc ngừng dùng | Ai quyết định thay thế, thu hồi khi cần, và loại bỏ tài nguyên cũ? |

Ưu tiên việc gia hạn được tự động hóa và có giám sát, thay vì phụ thuộc một lần nhắc thủ công. Let’s Encrypt hướng dẫn dùng ACME Renewal Information khi phù hợp và lên lịch gia hạn trước khi hết hiệu lực; chính sách có thể thay đổi. Không đóng đinh một thời hạn chứng thư chung cho mọi nhà cấp. Xem [Integration Guide](https://letsencrypt.org/docs/integration-guide/#when-to-renew).

Trong thiết kế nội bộ, tách cảnh báo “gia hạn chưa thành công” khỏi “chứng thư đang phục vụ sắp hết hạn”. Một tác vụ báo hoàn tất chưa chứng minh mọi điểm TLS đã nhận bản mới. Cũng cần phân biệt **gia hạn đăng ký tên miền** với **gia hạn chứng thư TLS**: hai trách nhiệm này có thể thuộc hai nhóm khác nhau.

Nếu thiếu quyền hoặc chứng thư không còn phù hợp, quyết định an toàn là dừng thay đổi và báo đúng chủ thể quản lý. Không hạ xuống HTTP cho nghiệp vụ nhạy cảm, không yêu cầu người dùng bỏ qua lỗi TLS và không tắt xác minh của máy khách để “giữ ứng dụng chạy”.

### 4.3. Chuyển hướng, cookie và HSTS

Trong Django 5.2, `SESSION_COOKIE_SECURE` và `CSRF_COOKIE_SECURE` là các thiết lập liên quan đến cookie chỉ được gửi qua HTTPS. Chúng không thay thế HTTPS hay bảo vệ CSRF đầy đủ. Xem [Security in Django 5.2](https://docs.djangoproject.com/en/5.2/topics/security/#ssl-https).

HSTS cho trình duyệt ghi nhớ yêu cầu dùng HTTPS; `max-age` tính bằng giây, `includeSubDomains` mở rộng phạm vi xuống tên con. Bỏ header trong bản phát hành sau không xóa ngay chính sách trình duyệt đã nhớ. [RFC 6797](https://www.rfc-editor.org/rfc/rfc6797.html#section-6.1) mô tả cơ chế và hệ quả này.

Vì vậy, nhóm nên duyệt HTTPS trước, xác nhận phạm vi tên con, rồi mới quyết định chính sách HSTS có thời hạn tăng dần. Việc mở rộng tên con hoặc tham gia preload cần phê duyệt riêng và kế hoạch phục hồi phù hợp; không coi đó là cờ có thể hoàn nguyên tức thì. Bài không thực hiện bất kỳ đăng ký preload nào.

## 5. Ranh giới tin cậy giữa proxy và ứng dụng Python

### 5.1. Tin một thông tin cần có nguồn và đường đi

Khi TLS kết thúc trước ứng dụng, tiến trình Python cần hiểu đúng giao thức bên ngoài. Một số nền tảng cung cấp thông tin qua các header chuyển tiếp. Không thể chỉ nhìn thấy một header rồi coi nội dung của nó là sự thật.

Hợp đồng tin cậy của topology giả lập gồm:

1. Có danh sách proxy được tổ chức quản lý và phê duyệt.
2. Chỉ đường đi đã duyệt được phép tới lớp ứng dụng.
3. Tại biên, thông tin chuyển tiếp từ nguồn không tin cậy được xử lý theo chính sách; proxy tạo thông tin đáng tin từ kết nối nó thực sự quan sát.
4. Ứng dụng chỉ diễn giải các trường cần thiết, từ nguồn và chuỗi proxy đã xác định.
5. Khi topology thay đổi, bằng chứng cũ hết hiệu lực đối với cấu hình mới.

Đây là điều kiện thiết kế cần rà soát, không phải yêu cầu gửi gói tin hoặc tái hiện đường đi. Trong bài tập, chúng được cho bằng các trạng thái `true`, `false` hoặc `UNKNOWN`.

### 5.2. Khác biệt giữa các công cụ

- **Django 5.2:** chỉ cấu hình `SECURE_PROXY_SSL_HEADER` khi kiểm soát được proxy và bảo đảm nó đặt/loại bỏ header đúng cách. Thiết lập này tác động cách Django nhận biết kết nối an toàn. Xem [tham chiếu thiết lập](https://docs.djangoproject.com/en/5.2/ref/settings/#secure-proxy-ssl-header).
- **Flask, tài liệu nhánh 3.1.x:** `ProxyFix` chỉ dùng khi thực sự có proxy; số proxy tin cậy được xét theo từng loại header, không suy ra từ một con số chung cho mọi trường. Xem [Tell Flask it is Behind a Proxy](https://flask.palletsprojects.com/en/stable/deploying/proxy_fix/).
- **Uvicorn:** tài liệu phân biệt xử lý proxy header với giới hạn nguồn được tin qua `forwarded-allow-ips`. Khi rà soát cần dùng đúng phiên bản đã khóa trong dự án, không dựa vào mặc định nhớ được hoặc tin mọi nguồn. Xem [Settings của Uvicorn](https://uvicorn.dev/settings/#http).

Các cơ chế này không phải bộ cấu hình tương đương có thể sao chép giữa các framework. Không chồng thêm nhiều lớp diễn giải header mà chưa biết lớp nào chịu trách nhiệm cuối cùng.

Nếu hồ sơ cho thấy vòng chuyển hướng hoặc URL sinh ra có giao thức sai, trước tiên đánh dấu mâu thuẫn giữa topology và cách nhận biết HTTPS. Không khắc phục bằng mở rộng tập nguồn tin cậy hoặc bỏ yêu cầu HTTPS. Công việc trong bài dừng ở kết luận hồ sơ nào cần chủ thể quản lý xác minh lại.

## 6. Đối chiếu với một ứng dụng Django 5.2

Dùng Django 5.2 làm mốc minh họa có phiên bản, không khẳng định đây là phiên bản mới nhất. Django yêu cầu tắt debug khi production, có `ALLOWED_HOSTS` phù hợp và dùng máy chủ WSGI/ASGI dành cho production thay cho máy chủ phát triển. Xem [Deployment checklist của Django 5.2](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/).

Bảng sau là **phiếu rà soát**, không phải mã `settings.py` để chạy:

| Mục rà soát | Kỳ vọng trong phiếu giả lập |
|---|---|
| Chế độ | Debug tắt, tự nạp lại mã tắt |
| Thành phần phục vụ | Có lựa chọn WSGI/ASGI đã được người quản lý duyệt |
| Bí mật | Chỉ ghi `AVAILABLE` hoặc `MISSING`, không đưa giá trị vào phiếu |
| Tên ứng dụng phục vụ | Danh sách mã tên đã duyệt, không mở rộng tùy tiện |
| HTTPS | Xác định rõ lớp chuyển hướng và lớp nhận biết kết nối an toàn |
| Cookie | Có quyết định theo yêu cầu phiên đăng nhập và thiết kế ứng dụng |
| Proxy | Cấu hình khớp topology và có bằng chứng biên tin cậy |
| Quan sát | Log đã che dữ liệu, có mã phát hành và người nhận cảnh báo |

Trong Django 5.2, `ALLOWED_HOSTS` chứa host, không phải URL đầy đủ; `CSRF_TRUSTED_ORIGINS` chứa origin được tin cho các yêu cầu liên quan CSRF. Không dùng trường này thay cho trường kia hoặc mở rộng danh sách để che lỗi cấu hình. Xem [Settings](https://docs.djangoproject.com/en/5.2/ref/settings/#csrf-trusted-origins).

Một origin bao gồm giao thức, host và cổng hiệu lực. Vì các nhãn học tập không phải hostname, bài không tạo giá trị thật cho các danh sách trên. Khi chuyển sang công việc thực tế có ủy quyền riêng, người quản lý phải ánh xạ mã tên sang giá trị hợp lệ, đúng phiên bản framework và đúng tài nguyên thuộc phạm vi cho phép.

## 7. Sản phẩm mẫu: cổng duyệt phát hành ngoại tuyến

### 7.1. Dữ kiện và chính sách riêng của tình huống

Nhóm giả lập sở hữu ứng dụng `APP_A`, hồ sơ tên `HOST_WEB_A` và điểm TLS `EDGE_A`. Tất cả là ký hiệu trong bộ dữ liệu lớp học. Các trạng thái dưới đây được cung cấp sẵn, không phải kết quả đo từ hệ thống nào.

Quy tắc tự đặt cho bài tập:

- Mọi điều kiện boolean bắt buộc phải đúng kiểu và bằng `true`; `UNKNOWN`, chuỗi, giá trị thiếu hoặc `null` đều không đạt.
- Debug phải là boolean `false`.
- Ngưỡng chặn bản phát hành mới là **không còn quá 20 ngày hiệu lực**. Đây là biên an toàn của bài, không phải thời hạn hay lịch gia hạn do nhà cấp chứng thư quy định.
- Không có phép “lấy trung bình”: một điều kiện bắt buộc không đạt đủ để chặn.
- Các ca trong bảng biến thể là độc lập, mỗi ca bắt đầu từ hồ sơ nền.

```yaml
# Chỉ là dữ liệu học tập ngoại tuyến. Không phải cấu hình triển khai.
case_id: BASE_A
service_ref: APP_A
host_ref: HOST_WEB_A
edge_ref: EDGE_A
config_reviewed: true
production_selected: true
debug: false
reload_disabled: true
required_secrets_ready: true
host_ownership_approved: true
domain_renewal_owner_assigned: true
dns_plan_approved: true
host_lists_aligned: true
tls_identity_and_chain_approved: true
tls_active_at_all_edges: true
https_policy_approved: true
proxy_boundary_verified: true
renewal_owner_assigned: true
renewal_evidence_current: true
rollback_plan_approved: true
certificate_days_remaining: 45
release_hold_threshold_days: 20
```

`required_secrets_ready` là kết quả tổng hợp, không chứa hay cho phép đọc bí mật. `tls_identity_and_chain_approved` bao gồm kết luận danh tính và chuỗi tin cậy do hồ sơ cung cấp. `renewal_evidence_current` nghĩa là bằng chứng còn hiệu lực với chính topology và phiên bản đang xét, không chỉ là có một bản ghi cũ.

### 7.2. Thuật toán đọc bằng tay

```text
Tạo danh sách LY_DO_CHAN rỗng.
Với mỗi trường boolean bắt buộc:
    Nếu thiếu, sai kiểu hoặc khác true: thêm mã lỗi tương ứng.
Nếu debug không phải boolean false: thêm DEBUG_NOT_DISABLED.
Nếu số ngày hoặc ngưỡng không phải số nguyên hợp lệ: thêm BAD_TIME_DATA.
Nếu dữ liệu thời gian hợp lệ và số ngày còn lại <= ngưỡng:
    thêm CERTIFICATE_MARGIN_INSUFFICIENT.
Nếu LY_DO_CHAN không rỗng: kết luận HOLD.
Nếu LY_DO_CHAN rỗng: kết luận PASS_HO_SO.
```

Trong thuật toán, các trường boolean bắt buộc là toàn bộ trường boolean của hồ sơ nền **trừ `debug`**, vì `debug` có quy tắc riêng. Ngưỡng phải lớn hơn 0; số ngày còn lại có thể âm để biểu diễn chứng thư đã hết hạn. Số nguyên âm đó hợp lệ về kiểu dữ liệu nhưng không đạt điều kiện hiệu lực.

`PASS_HO_SO` chỉ nói các dữ kiện đã cho đáp ứng chính sách giả lập. Nó không chứng minh một dịch vụ thật đã được triển khai an toàn và không cho phép thao tác tài nguyên thật.

Sơ đồ sau mô tả quá trình phân loại hồ sơ, không phải luồng truy cập dịch vụ:

```mermaid
flowchart TD
    A["Nhận hồ sơ tổng hợp ngoại tuyến"] --> B["Đối chiếu boolean bắt buộc và debug"]
    B --> C["Ghi mọi mã lỗi cấu hình hoặc phê duyệt"]
    C --> D{"Số ngày và ngưỡng đúng kiểu, ngưỡng dương?"}
    D -->|Không| E["Thêm BAD_TIME_DATA"]
    D -->|Có| F{"Số ngày còn lại lớn hơn ngưỡng?"}
    F -->|Không| G["Thêm CERTIFICATE_MARGIN_INSUFFICIENT"]
    F -->|Có| H{"Danh sách lý do chặn rỗng?"}
    E --> H
    G --> H
    H -->|Có| I["PASS_HO_SO cho đúng phạm vi hồ sơ"]
    H -->|Không| J["HOLD và ghi vai trò cần bổ sung bằng chứng"]
```

### 7.3. Sản phẩm đầu ra và phân tích thiết kế

Sản phẩm là một bộ phân loại thuần Python và phiếu quyết định, chỉ xử lý các trường của hồ sơ do nhóm học tập sở hữu. Đầu vào là `BASE_A` ở mục 7.1; luồng đầu-cuối là đối chiếu kiểu, thu thập toàn bộ lý do, so sánh biên thời gian rồi ghi kết luận. Đoạn mã hoàn chỉnh dưới đây biểu diễn quy tắc để đọc và đối chiếu trên giấy; không thực thi mã trong bài. Mã không đọc file, môi trường, bí mật hay mạng và không thay đổi tài nguyên.

```python
REQUIRED_TRUE = {
    "config_reviewed": "CONFIG_UNREVIEWED",
    "production_selected": "PRODUCTION_NOT_SELECTED",
    "reload_disabled": "RELOAD_NOT_DISABLED",
    "required_secrets_ready": "REQUIRED_SECRETS_UNAVAILABLE",
    "host_ownership_approved": "HOST_OWNERSHIP_UNAPPROVED",
    "domain_renewal_owner_assigned": "DOMAIN_RENEWAL_OWNER_MISSING",
    "dns_plan_approved": "DNS_PLAN_UNAPPROVED",
    "host_lists_aligned": "HOST_LISTS_NOT_ALIGNED",
    "tls_identity_and_chain_approved": "TLS_IDENTITY_OR_CHAIN_UNAPPROVED",
    "tls_active_at_all_edges": "TLS_NOT_ACTIVE_AT_ALL_EDGES",
    "https_policy_approved": "HTTPS_POLICY_UNAPPROVED",
    "proxy_boundary_verified": "PROXY_BOUNDARY_UNVERIFIED",
    "renewal_owner_assigned": "RENEWAL_OWNER_MISSING",
    "renewal_evidence_current": "RENEWAL_EVIDENCE_STALE",
    "rollback_plan_approved": "ROLLBACK_PLAN_UNAPPROVED",
}


def review_release(record):
    reasons = [
        code for field, code in REQUIRED_TRUE.items()
        if record.get(field) is not True
    ]
    if record.get("debug") is not False:
        reasons.append("DEBUG_NOT_DISABLED")

    days = record.get("certificate_days_remaining")
    threshold = record.get("release_hold_threshold_days")
    time_valid = (
        type(days) is int
        and type(threshold) is int
        and threshold > 0
    )
    if not time_valid:
        reasons.append("BAD_TIME_DATA")
    elif days <= threshold:
        reasons.append("CERTIFICATE_MARGIN_INSUFFICIENT")

    return {
        "case_id": record.get("case_id", "UNSPECIFIED_CASE"),
        "review_scope": "OFFLINE_SYNTHETIC_RECORD_ONLY",
        "verdict": "HOLD" if reasons else "PASS_HO_SO",
        "reason_codes": reasons,
        "external_action_performed": False,
    }


# Dựng dict tương ứng BASE_A từ các trường đã cho, không nạp dữ liệu ngoài.
base_record = {field: True for field in REQUIRED_TRUE}
base_record.update({
    "case_id": "BASE_A",
    "service_ref": "APP_A",
    "host_ref": "HOST_WEB_A",
    "edge_ref": "EDGE_A",
    "debug": False,
    "certificate_days_remaining": 45,
    "release_hold_threshold_days": 20,
})
# Biểu thức mô tả đầu ra mong đợi, không phải lệnh triển khai.
expected_review = review_release(base_record)
```

Phiếu đầu ra suy luận bằng tay cho `BASE_A`:

```yaml
case_id: BASE_A
review_scope: OFFLINE_SYNTHETIC_RECORD_ONLY
verdict: PASS_HO_SO
reason_codes: []
external_action_performed: false
```

Ba lựa chọn thiết kế cần giải thích khi bàn giao:

1. **Giữ danh sách trường bắt buộc cố định:** không chỉ lặp qua các trường có mặt trong đầu vào, vì như vậy trường bị thiếu có thể bị bỏ qua. So sánh `is True` và `is False` ngăn chuỗi hoặc số được coi là boolean hợp lệ.
2. **Tách kiểm tra kiểu khỏi so sánh thời gian:** `type(value) is int` loại cả boolean; ngưỡng phải dương. Số ngày âm vẫn có nghĩa là đã hết hạn và đi đến `HOLD`, không bị đổi thành mặc định an toàn giả.
3. **Thu thập đủ mã lỗi và giữ phạm vi ngoại tuyến:** nhiều lý do được ghi đồng thời để tránh sửa một mục rồi tưởng toàn bộ hồ sơ đã đạt. Kết quả không chứa bí mật và không đại diện cho một phép kiểm tra hệ thống thật.

Nhánh ngoại lệ của sản phẩm mẫu: nếu hồ sơ nền thiếu trường `certificate_days_remaining`, `record.get` trả về `None`, nên kiểm tra kiểu tạo `BAD_TIME_DATA` và kết luận `HOLD`. Không suy diễn số ngày từ một ca khác hoặc dùng 45 ngày làm mặc định. Phiếu chỉ yêu cầu chủ hồ sơ TLS bổ sung dữ kiện tổng hợp hợp lệ, không cho phép tra cứu hay tác động chứng thư thật.

## Lỗi thường gặp và cách sửa

| Nhận định sai / biểu hiện | Nguyên nhân hoặc hệ quả | Cách sửa trong hồ sơ rà soát |
|---|---|---|
| “Có HTTPS nghĩa là mọi đoạn đã mã hóa” | Chỉ xét đoạn ngoài nên bỏ sót đoạn nội bộ chưa được duyệt | Đánh dấu từng đoạn và điểm kết thúc TLS; để chưa đạt nếu thiếu chính sách cho một đoạn |
| “DNS đã trỏ được nên được phép phát hành” | Nhầm khả năng định tuyến với quyền sử dụng tên, có thể phục vụ ngoài phạm vi | Kiểm tra quyền sử dụng, người duyệt và phạm vi dịch vụ; thiếu phê duyệt thì ghi `HOLD` |
| “Tên nằm trên chứng thư thì ứng dụng nên nhận nó” | Phạm vi chứng thư không phải danh sách host ứng dụng được phép phục vụ | Đối chiếu riêng danh sách host được chủ dịch vụ cho phép; ghi tên thừa hoặc thiếu theo mã hồ sơ |
| “Thiếu biến thì dùng giá trị development cho tiện” | Mặc định che lỗi có thể trộn môi trường hoặc bật debug | Chặn ở bước kiểm tra cấu hình, báo mã trường thiếu; không chép giá trị bí mật vào báo cáo |
| “Cấu hình proxy giống dự án trước là được” | Topology và số lớp tin cậy có thể khác nên bằng chứng cũ không còn áp dụng | Yêu cầu topology và bằng chứng phù hợp bản hiện tại; chưa có thì ghi `PROXY_BOUNDARY_UNVERIFIED` |
| “Gia hạn xong thì hết việc” | Bản mới tồn tại nhưng một điểm TLS vẫn có thể chưa dùng bản mới | Cần trạng thái sử dụng tại mọi điểm TLS và chủ cảnh báo; `tls_active_at_all_edges: false` vẫn chặn |
| “Hoàn nguyên mã nguồn sẽ xóa mọi tác động” | DNS có bộ nhớ đệm và HSTS có trạng thái trình duyệt độc lập với mã nguồn | Tách cấu hình, DNS, TLS, dữ liệu và trạng thái HSTS đã lưu trong kế hoạch phục hồi, không hứa xóa ngay |
| “Log càng nhiều thì càng dễ hỗ trợ” | Ghi toàn bộ môi trường hoặc dữ liệu yêu cầu có thể làm lộ thông tin nhạy cảm | Chỉ giữ bằng chứng đủ dùng, che dữ liệu nhạy cảm; dùng mã phát hành và mã lỗi thay giá trị bí mật |

Cần phân biệt lỗi cấu hình cố định với trục trặc phụ thuộc tạm thời. Thiếu phê duyệt host là lý do chặn phát hành. Một phụ thuộc tùy chọn chậm có thể chỉ làm ngừng tính năng liên quan theo thiết kế đã duyệt. Trong cả hai trường hợp, không tự bỏ kiểm tra danh tính, mở rộng quyền hay đổi môi trường để làm trạng thái trở nên xanh.

## Bài thực hành

Các bài chỉ dùng hồ sơ ngoại tuyến ở mục 7.1. Với từng ca độc lập, ghi kết luận, mã lý do chặn và người/vai trò cần xử lý trong hồ sơ. Không liên hệ ai và không thực hiện thay đổi thật. Mỗi ca trong bảng khởi đầu từ `BASE_A`, không kế thừa thay đổi của ca khác.

| Ca | Khác biệt so với hồ sơ nền |
|---|---|
| A | Không thay đổi |
| B | `certificate_days_remaining: 20` |
| C | `proxy_boundary_verified: UNKNOWN` |
| D | `required_secrets_ready: false` |
| E | `debug: "false"` |
| F | `dns_plan_approved: false`; `host_lists_aligned: false` |
| G | `certificate_days_remaining: -1`; `renewal_evidence_current: false` |

Ca A là ca đối chứng giữ nguyên dữ liệu của sản phẩm mẫu. Bốn bài cần tự giải dùng các biến thể còn lại:

1. **Cơ bản về kiểu dữ liệu, ca E:** Lập phiếu kết quả với mã ca, phạm vi, kết luận, danh sách lý do, vai trò phụ trách và trạng thái có thực hiện hành động ngoài hay không. Giải thích vì sao chuỗi `"false"` không được xem là đạt.
2. **Biên thời gian, ca B:** Lập phiếu kết quả với các trường như bài 1, chỉ rõ điều kiện thất bại và vai trò phụ trách. Nêu phép so sánh tại đúng 20 ngày và phân biệt ngưỡng chặn của bài với thời hạn chứng thư của nhà cấp.
3. **Bằng chứng và phê duyệt, ca C, D và F:** Lập ba dòng quyết định độc lập, ghi đủ mọi mã lỗi của từng ca cùng vai trò cần bổ sung bằng chứng. Không dùng số ngày còn lại đạt để bù cho lỗi phê duyệt.
4. **Tổng hợp vòng đời, ca G:** Lập phiếu chặn đầy đủ, tách hai lý do và hai loại bằng chứng cần bổ sung. Nêu vì sao chỉ thay trạng thái “tác vụ gia hạn thành công” vẫn chưa đủ để mở cổng duyệt.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

Mỗi phiếu đều ghi `review_scope: OFFLINE_SYNTHETIC_RECORD_ONLY` và `external_action_performed: false`; `case_id` là mã ca tương ứng. Các bài liệt kê các mã dưới đây; riêng ca đối chứng A có `reason_codes: []`. Không cần người xử lý một lỗi ở ca A vì hồ sơ tổng hợp không có lý do chặn.

| Bài | Ca | Kết luận | Lý do và trách nhiệm |
|---|---|---|---|
| Đối chứng | A | `PASS_HO_SO` | 45 > 20 và mọi điều kiện bắt buộc đạt |
| 1 | E | `HOLD` | `DEBUG_NOT_DISABLED`; chuỗi không đáp ứng quy tắc boolean `false`; chủ cấu hình cần sửa biểu diễn dữ liệu |
| 2 | B | `HOLD` | `CERTIFICATE_MARGIN_INSUFFICIENT`; chủ TLS cần cập nhật phương án trong hồ sơ |
| 3 | C | `HOLD` | `PROXY_BOUNDARY_UNVERIFIED`; người quản lý topology thiếu bằng chứng, không được đoán là đạt |
| 3 | D | `HOLD` | `REQUIRED_SECRETS_UNAVAILABLE`; chủ cấu hình/bí mật xử lý trạng thái sẵn sàng, không chép bí mật vào phiếu |
| 3 | F | `HOLD` | `DNS_PLAN_UNAPPROVED` và `HOST_LISTS_NOT_ALIGNED`; cần đồng thời đối chiếu người duyệt DNS và chủ dịch vụ |
| 4 | G | `HOLD` | `CERTIFICATE_MARGIN_INSUFFICIENT` và `RENEWAL_EVIDENCE_STALE`; chứng thư đã hết hạn, không chỉ thiếu biên an toàn |

Bài 2 dùng điều kiện `20 <= 20`, nên vẫn chặn. Đây là chính sách giả lập cho phép duyệt bản phát hành mới, không quy định nhà cấp phải phát hành hay gia hạn chứng thư vào ngày nào.

Bài 4 cần hồ sơ hiệu lực mới có biên lớn hơn 20 ngày và bằng chứng gia hạn còn hiệu lực đối với topology hiện tại, do chủ TLS/chủ gia hạn chịu trách nhiệm. Báo tác vụ thành công chưa chứng minh bản phù hợp đã được sử dụng tại mọi điểm TLS; các điều kiện này vẫn cần đạt riêng. Đây là yêu cầu cập nhật hồ sơ giả lập, không phải yêu cầu cấp hoặc gia hạn thật.

Một kết quả gọn có thể ghi cho ca C của bài 3:

```yaml
# Kết quả phân loại trên giấy cho ca C.
case_id: C
review_scope: OFFLINE_SYNTHETIC_RECORD_ONLY
verdict: HOLD
reason_codes:
  - PROXY_BOUNDARY_UNVERIFIED
responsible_role: TOPOLOGY_OWNER
next_evidence_needed: BOUNDARY_REVIEW_FOR_CURRENT_TOPOLOGY
external_action_performed: false
```

</details>

## Câu hỏi tự kiểm tra

1. Nếu tác vụ gia hạn ghi “thành công” nhưng `tls_active_at_all_edges` là `false`, có cho qua không?
2. Nếu đổi topology mà chưa có bằng chứng mới, có giữ `proxy_boundary_verified: true` từ bản trước không?
3. Nếu web có cấu hình đúng nhưng worker dùng hồ sơ môi trường khác, kết luận nào của hồ sơ web cần giới hạn lại?
4. Vì sao tên có trong DNS không đồng nghĩa tên được ứng dụng phục vụ hoặc được chứng thư bao phủ?
5. Bỏ header HSTS ở bản phát hành sau có bảo đảm trình duyệt quên ngay chính sách đã lưu không? Vì sao cần duyệt phạm vi tên con?
6. Gia hạn đăng ký tên miền và gia hạn chứng thư TLS có phải cùng một công việc không? Vì sao cần ghi hai chủ thể trách nhiệm?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Bằng chứng tạo bản mới và bằng chứng sử dụng bản mới tại các điểm TLS là hai điều kiện riêng.
2. Không. Cần coi điều kiện là chưa được xác minh cho topology mới và chặn phát hành theo hợp đồng của bài.
3. Hồ sơ chỉ đủ kết luận cho web. Chưa thể nói toàn bộ bản phát hành, gồm worker và CLI liên quan, cùng đáp ứng hợp đồng cấu hình.
4. DNS mô tả định tuyến; chứng thư mô tả danh tính được bao phủ; danh sách host ứng dụng mô tả phạm vi phục vụ được duyệt. Phải đối chiếu cả ba theo mã tên, vì không danh sách nào tự cấp quyền cho danh sách khác.
5. Không. Trình duyệt có thể còn giữ chính sách đến hết thời gian đã ghi nhớ. `includeSubDomains` mở rộng ảnh hưởng xuống tên con, nên cần hồ sơ phê duyệt phạm vi và phục hồi riêng trước khi quyết định chính sách.
6. Không. Một việc duy trì quyền đăng ký tên, việc kia duy trì chứng thư và việc sử dụng nó tại điểm TLS. Ghi rõ người chính và dự phòng cho từng việc giúp tránh việc cả hai nhóm tưởng nhóm kia đã xử lý.

</details>

## Checklist nghiệm thu hồ sơ

- [ ] Chỉ dùng mã hồ sơ và dữ liệu giả lập được cung cấp; phiếu xác nhận không thực hiện hành động bên ngoài.
- [ ] Ghi mã phát hành, phiên bản cấu hình, môi trường và thành phần được rà soát; không mở rộng kết luận từ web sang worker/CLI chưa được xét.
- [ ] Kiểm đủ các trường boolean bắt buộc bằng `true` và `debug` bằng boolean `false`; trường thiếu, chuỗi hoặc `UNKNOWN` phải chặn.
- [ ] Kiểm số ngày và ngưỡng đúng kiểu số nguyên, ngưỡng dương; số ngày còn lại phải lớn hơn ngưỡng 20 ngày của tình huống.
- [ ] Có trạng thái sẵn sàng cho bí mật bắt buộc, không có giá trị bí mật hay bản chụp môi trường trong phiếu.
- [ ] Đối chiếu quyền sở hữu, người duyệt, phạm vi tên phục vụ và kế hoạch DNS theo cùng mã tên; xét cả đường IPv4/IPv6 trong hồ sơ.
- [ ] Đánh dấu từng đoạn TLS, danh tính/chuỗi tin cậy và trạng thái sử dụng chứng thư tại mọi điểm TLS được xét.
- [ ] Đối chiếu bằng chứng proxy với đúng topology hiện tại; thay topology phải rà lại bằng chứng thay vì mở rộng nguồn tin cậy.
- [ ] Ghi riêng chủ gia hạn tên miền, chủ gia hạn TLS, người dự phòng và chủ nhận cảnh báo; kiểm bằng chứng gia hạn còn áp dụng.
- [ ] Có kế hoạch phục hồi riêng cho cấu hình, DNS, TLS và HSTS; kết luận `HOLD` ghi đủ mọi mã lỗi, không bỏ bảo vệ để chuyển thành đạt.

## 8. Chốt hồ sơ trước khi bàn giao

Bản bàn giao nên liên kết được năm thứ: **mã bản phát hành, phiên bản cấu hình, phạm vi tên được duyệt, topology tin cậy và trách nhiệm gia hạn**. Mỗi kết luận cần có phạm vi và thời điểm hiệu lực, đặc biệt sau khi thay đổi nhà cung cấp hoặc đường đi.

Trước khi duyệt hồ sơ giả lập, tự hỏi:

- Các giá trị đã được kiểm tra kiểu và môi trường, hay chỉ nhìn có vẻ hợp lý?
- Tên nào thuộc quyền sở hữu và phạm vi phê duyệt của nhóm?
- TLS bảo vệ đoạn nào, trạng thái danh tính và hiệu lực do hồ sơ nào xác nhận?
- Thông tin proxy được tin dựa trên bằng chứng gì?
- Ai xử lý gia hạn tên miền, ai xử lý gia hạn TLS, ai dự phòng?
- Nếu một điều kiện bắt buộc trở thành chưa biết, cổng duyệt có chặn mà vẫn giữ nguyên bảo vệ không?

Năng lực cần đạt là đọc được hồ sơ, nhận ra phần chưa được chứng minh và giao đúng trách nhiệm. Việc thao tác DNS, chứng thư hay máy chủ thật nằm ngoài bài này và cần một phạm vi công việc được ủy quyền riêng.

## Tài liệu tham khảo

- [Django 5.2 — Deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/): Tra cứu các điều kiện production, debug, host được phép và lựa chọn thành phần phục vụ ứng dụng.
- [Django 5.2 — Settings](https://docs.djangoproject.com/en/5.2/ref/settings/): Đối chiếu `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, cookie an toàn và điều kiện dùng `SECURE_PROXY_SSL_HEADER`.
- [Python — ssl](https://docs.python.org/3/library/ssl.html#ssl.SSLContext.check_hostname): Phân biệt kiểm tra danh tính host và kiểm chứng chứng thư khi ứng dụng đóng vai trò máy khách TLS.
- [Cloudflare — DNS record types](https://developers.cloudflare.com/dns/manage-dns-records/reference/dns-record-types/): Tra cứu ý nghĩa A, AAAA và CNAME để đọc bản thiết kế DNS, không dùng làm chỉ dẫn thao tác tài nguyên.
- [Let’s Encrypt — Integration Guide](https://letsencrypt.org/docs/integration-guide/#when-to-renew): Tra cứu phần tích hợp vòng đời và thời điểm gia hạn; không coi ngưỡng 20 ngày của bài là chính sách của nhà cấp.
- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797.html#section-6.1): Tra cứu `max-age`, `includeSubDomains` và ảnh hưởng của trạng thái HSTS được trình duyệt lưu.
