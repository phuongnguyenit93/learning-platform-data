# Origin là OSS hoặc dịch vụ ứng dụng trên Alibaba Cloud

## 1. Mục tiêu và bối cảnh

Một website thương mại điện tử lưu ảnh sản phẩm, tệp JavaScript và CSS trên Object Storage Service (OSS), nhưng trang giỏ hàng và API đơn hàng được tạo bởi ứng dụng Spring Boot trên ECS hoặc cụm container. Khi đưa **Alibaba Cloud CDN** vào hệ thống, câu hỏi quan trọng là: **CDN phải lấy nội dung gốc (origin) từ đâu?**

- Với ảnh và tệp tĩnh, **OSS bucket** có thể là nơi lưu phiên bản gốc của object.
- Với HTML sinh theo người dùng, API, nội dung từ cơ sở dữ liệu hoặc kết quả tính toán, **dịch vụ ứng dụng** thường là origin phù hợp.
- Một domain CDN có thể có nhiều cơ chế chọn origin theo điều kiện, nhưng cache, quyền, giao thức và lưu lượng phải được thiết kế riêng.

Bài thuộc chương **Phân phối và xử lý nội dung** của mô-đun **CLOUD_PROVIDERS_ALIBABA**, nằm trong lộ trình xây dựng ứng dụng Alibaba Cloud an toàn, mở rộng được, có giám sát và kiểm soát chi phí. Người học sẽ kết nối nội dung này với tài nguyên VPC, ECS, OSS, cơ sở dữ liệu, container, serverless và sự kiện trong những kiến trúc ứng dụng thực tế.

Sau bài, bạn có thể:

1. Giải thích **origin**, **origin fetch**, **CDN POP**, **cache hit/miss**, **origin Host** và **origin SNI**.
2. Chọn origin **OSS** hoặc **ứng dụng** dựa trên nguồn dữ liệu, tính động, quyền truy cập và nhu cầu vận hành.
3. Thiết kế cấu hình CDN cho OSS bucket public hoặc private, kể cả quyền CDN đọc bucket private.
4. Đưa dịch vụ ECS/ALB hoặc Function Compute làm origin, đồng thời giữ đúng Host, SNI, TLS và route.
5. Tổ chức cache TTL, invalidate, cache key và xác thực để không lộ dữ liệu người dùng.
6. Phân tích lỗi 403/404/502/504, vòng lặp DNS/redirect, cache stale và chi phí origin fetch.
7. Thiết kế và kiểm tra luồng triển khai, thay đổi và thu hồi origin có phương án rollback.

## 2. Origin là gì trong kiến trúc CDN?

**Origin (máy chủ nguồn hoặc dịch vụ nguồn)** là nơi CDN truy xuất tài nguyên khi edge node chưa có bản cache dùng được hoặc nội dung không được lưu cache. Đây là **nguồn dữ liệu phục vụ origin fetch**, không đồng nghĩa mọi request đều đi về origin.

**Point of Presence (POP)** là điểm hiện diện của CDN gần người dùng. Client truy cập **accelerated domain** (domain tăng tốc), DNS đưa request đến POP phù hợp. Nếu POP có nội dung tươi trong cache, nó trả ngay; nếu không, POP gửi request đến origin đã cấu hình rồi trả response về client.

~~~mermaid
flowchart LR
    U["Người dùng / trình duyệt"] -->|"GET https://static.example.com/images/a.webp"| DNS["DNS / CNAME tới CDN"]
    DNS --> POP["Alibaba Cloud CDN POP"]
    POP --> CACHE{"Bản cache hợp lệ?"}
    CACHE -->|HIT| U
    CACHE -->|MISS| ORIGIN["Origin: OSS hoặc web/app server"]
    ORIGIN -->|"Dữ liệu và HTTP headers"| POP
    POP -->|"Trả response, có thể lưu cache"| U
~~~

Sơ đồ trên chỉ là luồng logic: trên thực tế POP trả nội dung cho client, còn DNS chỉ giải quyết đường đi trước kết nối. Origin có thể là bucket OSS, máy chủ web, IP public của dịch vụ, domain của ALB hoặc domain của Function Compute được CDN hỗ trợ.

Các khái niệm cần phân biệt:

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| Accelerated domain | Domain mà người dùng yêu cầu | static.example.com |
| CDN CNAME | Giá trị do CDN cấp để cấu hình bản ghi DNS | Tên CNAME hiển thị trong CDN Console |
| Origin address | Địa chỉ nguồn mà POP sẽ kết nối | bucket.oss-ap-southeast-1.aliyuncs.com hoặc origin.example.com |
| Origin type | Cách CDN xử lý nguồn | OSS Domain, IP, Site Domain, Function Compute Domain |
| Origin Host | HTTP **Host** gửi tới origin | bucket.oss-ap-southeast-1.aliyuncs.com |
| Origin SNI | Tên server trong TLS handshake tới origin | origin.example.com |
| Origin protocol | POP kết nối HTTP hay HTTPS tới origin | HTTPS:443 |
| Origin fetch | POP tải nội dung từ nguồn khi cần | GET /images/a.webp |
| Cache hit | POP có bản cache phù hợp và đủ mới | Không cần truy cập OSS lần này |
| Cache miss | POP phải tải lại hoặc xác minh với origin | Có thể phát sinh request/traffic origin |

**Không đặt origin address bằng chính accelerated domain hoặc CDN CNAME**: POP sẽ gửi request vòng lại CDN, tạo vòng lặp phân giải hoặc origin fetch thất bại. Origin phải là **địa chỉ nguồn thực** và có thể được POP truy cập đúng giao thức.

### 2.1. Hai kết nối TLS tách biệt

Khi khách truy cập qua HTTPS, có thể có hai kết nối bảo mật:

~~~mermaid
flowchart LR
    USER["Browser"] -->|"TLS 1: HTTPS client → CDN"| EDGE["CDN POP"]
    EDGE -->|"TLS 2: HTTPS CDN → origin"| SRC["OSS / ALB / app"]
~~~

**Chứng chỉ trên accelerated domain tại CDN không tự động bảo đảm HTTPS cho chặng CDN → origin.** Origin cũng cần hỗ trợ TLS và có chứng chỉ hợp lệ nếu chọn HTTPS origin fetch. Cấu hình CDN **Origin Protocol Policy** có các lựa chọn HTTP, HTTPS, Follow:

- **HTTPS**: POP luôn dùng HTTPS tới origin. Phù hợp bảo mật đầu cuối khi origin hỗ trợ và có chứng chỉ TLS hợp lệ.
- **HTTP**: POP dùng HTTP tới origin. Phải đánh giá nguy cơ trên đường truyền và các yêu cầu chính sách.
- **Follow**: POP đi HTTP/HTTPS giống protocol client. Nếu client dùng HTTPS mà origin không hỗ trợ HTTPS, request origin fetch có thể báo 502.

Mặc định khi không bật origin protocol policy, cổng origin **443** tương ứng HTTPS, còn **80** hoặc cổng tùy chỉnh thường dùng HTTP; muốn HTTPS trên cổng tùy chỉnh cần cấu hình chính sách origin protocol phù hợp. Kiểm tra kỹ giao thức thực tế thay vì chỉ đổi con số cổng.

## 3. Chọn OSS hay dịch vụ ứng dụng làm origin?

| Tiêu chí | OSS làm origin | Dịch vụ ứng dụng làm origin |
|---|---|---|
| Bản chất dữ liệu | Object/file đã tồn tại, ít thay đổi | Response tính theo request, DB, phiên đăng nhập |
| Ví dụ | Ảnh, CSS, JS, PDF, gói tải về, video tĩnh | API đơn hàng, catalog có logic, HTML cá nhân hóa |
| Sẵn sàng phục vụ | Phụ thuộc OSS và quyền đọc object | Phụ thuộc ECS/ACK/Function Compute, DB, scaling |
| Cập nhật | Upload/overwrite object, version file | Deploy code, logic và nguồn dữ liệu ứng dụng |
| Cache | Thường hiệu quả cao, TTL dài với tên file bất biến | Phải phân loại rõ public/private, nhiều endpoint không cache |
| Xác thực origin | ACL/bucket policy, quyền CDN private OSS | TLS, Host/SNI, Security Group, auth và bảo vệ origin |
| Scale | OSS xử lý truy xuất object | App cần scale instance, LB, connection pool |
| Rủi ro | Lộ object do CDN công khai, stale cache, chi phí OSS fetch | Cache nhầm dữ liệu người dùng, quá tải app, vòng lặp redirect |
| Chi phí | CDN client egress + OSS fetch/requests/storage | CDN client egress + tài nguyên app/LB/egress/log |
| Thích hợp với | Dữ liệu tĩnh có thể phân phối rộng | Nội dung phụ thuộc người dùng hoặc logic nghiệp vụ |

**Quy tắc thực hành:** dùng OSS cho **file đã được kết xuất trước** và có thể xác định bằng object key. Dùng application origin nếu request phải **chạy mã, truy vấn database hoặc kiểm tra quyền tại thời điểm gọi**. Nhiều ứng dụng sử dụng **cả hai**, mỗi loại có domain và cache policy riêng để giảm sai sót.

Ví dụ:

| Đường dẫn | Origin phù hợp | Cache đề xuất |
|---|---|---|
| /assets/app.f2a9c1.js | OSS | TTL dài vì file version theo hash |
| /images/product-42.webp | OSS | TTL tùy chiến lược cập nhật ảnh |
| /downloads/manual-v4.pdf | OSS | Cache có kiểm soát, hỗ trợ Range nếu cần |
| /api/products/public | Ứng dụng | Chỉ cache nếu response thật sự công khai, key đủ |
| /api/cart | Ứng dụng | Không cache chia sẻ giữa người dùng |
| /api/orders | Ứng dụng | Không cache chia sẻ, bảo đảm xác thực |
| /profile | Ứng dụng | No-store với HTML có dữ liệu riêng |

**Lưu ý về sản phẩm:** Alibaba Cloud CDN tập trung tăng tốc **nội dung tĩnh**. Với traffic động nhiều, Alibaba Cloud khuyến nghị **Edge Security Acceleration (ESA)**. Tài liệu sản phẩm cập nhật cho biết **DCDN không nhận kích hoạt khách hàng mới từ 12/03/2026**; khi cần tăng tốc động mới, cân nhắc ESA thay vì thiết kế mới dựa trên DCDN.

## 4. Sơ đồ tham chiếu dùng đồng thời hai origin

Tình huống: ứng dụng shop-api chạy Spring Boot trên ECS/ACK sau ALB, lấy dữ liệu từ ApsaraDB RDS; ảnh và bundle frontend đã build nằm trong OSS.

~~~mermaid
flowchart TB
    BROWSER["Trình duyệt khách hàng"]
    CDN["CDN: static.example.com"]
    OSS["OSS bucket private\nảnh, CSS, JS"]
    EDGE["ESA/CDN theo nhu cầu: app.example.com"]
    ALB["Public ALB\nHTTPS + health check"]
    APP["ECS / ACK / Spring Boot"]
    DB["RDS private"]
    OBS["CloudMonitor / SLS / ActionTrail"]

    BROWSER -->|Static GET| CDN
    CDN -->|Origin fetch được ủy quyền| OSS
    BROWSER -->|API / HTML| EDGE
    EDGE -->|Origin fetch / proxy, không cache riêng tư| ALB
    ALB --> APP
    APP --> DB
    CDN -. metrics/logs .-> OBS
    EDGE -. metrics/logs .-> OBS
    APP -. logs .-> OBS
~~~

Ở mô hình này, CDN đọc từ OSS bằng endpoint OSS công khai ở tầng network và cơ chế **private bucket origin fetch** để xác thực. Bucket không cần được mở public-read chỉ vì có CDN. Với ứng dụng, origin là endpoint **có thể được dịch vụ edge truy cập**, chẳng hạn ALB public hoặc domain ứng dụng. **Private IP VPC (10.x.x.x) không dùng trực tiếp làm IP origin của Alibaba Cloud CDN thông thường.** Những cơ chế kết nối private origin khác, nếu có ở sản phẩm edge cụ thể, cần kiểm tra riêng.

Phân tách hai domain giúp đơn giản hóa cache policy và quyền. Nếu muốn dùng một domain duy nhất cho nhiều origin, phải cấu hình quy tắc conditional origin/advanced origin và **origin Host** rõ ràng, đồng thời bảo đảm fallback đúng.
## 5. Cấu hình OSS làm origin

### 5.1. Chọn địa chỉ và kiểu origin đúng

Giả sử:

- Bucket: **shop-assets-prod**.
- Region: **Singapore / ap-southeast-1**.
- OSS public endpoint mẫu: **shop-assets-prod.oss-ap-southeast-1.aliyuncs.com**.
- Accelerated domain: **static.example.com**.
- Tệp gốc: **images/product-42.webp**.

Đây là địa chỉ và tên miền **minh họa**. Bucket cần có thật, tên miền do tổ chức sở hữu và xác minh trước khi sử dụng.

Khi cấu hình Alibaba Cloud CDN, chọn **Origin Info = OSS Domain** và chọn bucket trong cùng tài khoản hoặc nhập **public endpoint của OSS**. Alibaba Cloud CDN **không hỗ trợ private/internal OSS endpoint làm OSS origin**. Public endpoint ở đây mô tả **địa chỉ mạng có thể tới từ CDN**, không có nghĩa bucket phải cho mọi người đọc dữ liệu.

**Không chọn Site Domain cho endpoint OSS chỉ để tiện nhập tên miền.** Với origin đúng kiểu OSS Domain, OSS nhận biết traffic xuất phát từ CDN là traffic CDN back-to-origin và có thể áp dụng đơn giá ưu đãi. Nếu chọn Site Domain, OSS có thể tính như Internet outbound traffic. Phí và điều kiện ưu đãi phải đối chiếu ở thời điểm triển khai.

### 5.2. Quy trình thiết lập cơ bản trên Console

1. Tạo OSS bucket trong region phù hợp, tải object thử nghiệm như **images/demo.webp** và xác nhận **Content-Type** đúng.
2. Thiết lập quyền bucket theo mức bảo vệ dữ liệu; dùng private khi không muốn truy cập trực tiếp.
3. Mở Alibaba Cloud CDN Console, thêm accelerated domain **static.example.com** và hoàn thành xác minh quyền sở hữu domain.
4. Chọn business type phù hợp với loại tệp, ví dụ **Image and Small File** cho ảnh/CSS/JS hoặc **Large File Download** cho tệp lớn. Không giả định có thể đổi business type sau khi tạo domain.
5. Trong **Origin Information**, chọn **OSS Domain** và endpoint OSS public của bucket.
6. Kiểm tra **Default Origin Host** phải trỏ đến tên bucket endpoint đúng. Ví dụ Host được gửi khi origin fetch là **shop-assets-prod.oss-ap-southeast-1.aliyuncs.com**.
7. Thiết lập HTTPS phục vụ client, và chọn HTTPS origin fetch nếu origin hỗ trợ; xác nhận TLS, cấu hình Host và các yêu cầu trong tài liệu OSS/CDN.
8. Thiết lập cache TTL cho đường dẫn static, cấu hình anti-hotlink/URL authentication theo phân loại nội dung.
9. Lấy **CNAME được CDN cấp**, tạo bản ghi DNS cho **static.example.com**, chờ DNS và cấu hình được phân phối.
10. Thử GET từ client, xem **X-Cache** và origin traffic rồi mới đưa URL vào ứng dụng production.

**Lưu ý:** Không tạo CNAME cho hostname thuộc endpoint OSS mặc định. Người dùng truy cập custom accelerated domain của doanh nghiệp; CDN dùng endpoint OSS làm origin. Nếu mục tiêu là hiển thị nội dung trực tiếp trên trình duyệt hoặc website tĩnh, cần kiểm tra quy định custom domain của OSS, MIME type, routing và các điều kiện liên quan.

### 5.3. Vì sao Origin Host rất quan trọng với OSS?

CDN có thể kết nối tới một địa chỉ mạng nhưng gửi **Host header khác**. OSS dựa vào hostname và chữ ký liên quan để nhận diện bucket và xác thực request.

Ví dụ cấu hình hợp lệ:

~~~text
Client:
GET /images/demo.webp HTTP/1.1
Host: static.example.com

CDN origin fetch:
GET /images/demo.webp HTTP/1.1
Host: shop-assets-prod.oss-ap-southeast-1.aliyuncs.com

Origin address:
shop-assets-prod.oss-ap-southeast-1.aliyuncs.com
~~~

Nếu **Origin Host = static.example.com** trong khi bucket không được thiết lập để phục vụ hostname đó ở origin, OSS có thể trả **403** hoặc **404**, dù object tồn tại. Với nhiều OSS origin khác nhau, mỗi conditional origin cần Host trỏ đúng bucket tương ứng; việc chỉ chọn đúng địa chỉ origin là chưa đủ.

### 5.4. Public bucket và private bucket khác nhau thế nào?

| Đặc điểm | Public-read bucket | Private bucket |
|---|---|---|
| Đọc object trực tiếp bằng URL OSS | Có thể cho phép nếu object/policy phù hợp | Mặc định bị chặn nếu không có xác thực |
| CDN có thể đọc | Thường có nếu endpoint và quyền đúng | Phải bật private OSS origin fetch và cấp quyền |
| Nguy cơ truy cập vượt CDN | Có nếu object có thể được đọc trực tiếp | Thấp hơn khi quyền được giới hạn |
| Mục đích phù hợp | Nội dung thật sự công khai, ít yêu cầu bảo vệ | Tệp cần kiểm soát truy cập hoặc muốn chặn direct access |
| Bảo vệ client phía CDN | Vẫn cần tùy chính sách | Vẫn cần vì cache của CDN có thể công khai |

**Private origin không có nghĩa private delivery.** Khi CDN được phép đọc bucket private, **nội dung cache trên POP có thể được truy cập công khai theo URL CDN** nếu không bật điều kiện truy cập phù hợp ở tầng CDN. Nếu có tài liệu cá nhân hoặc nội dung trả phí, cần **URL signing**, xác thực/ủy quyền phù hợp hoặc kiến trúc phân phối có kiểm soát; không nghĩ rằng bucket ACL private tự bảo vệ request đến CDN.

## 6. Cho CDN đọc OSS bucket private đúng cách

### 6.1. Cơ chế xác thực

Alibaba Cloud CDN hỗ trợ tính năng **Configure origin fetch from a private OSS bucket**. Sau khi được cấp quyền, CDN ký request origin fetch bằng thông tin xác thực được ủy quyền. OSS kiểm tra chữ ký trước khi trả object.

Luồng:

~~~mermaid
sequenceDiagram
    participant User as Client
    participant CDN as CDN POP
    participant OSS as OSS bucket private
    User->>CDN: GET /images/demo.webp
    CDN->>CDN: Kiểm tra URL auth / cache
    alt Có cache được phép trả
      CDN-->>User: 200 từ cache
    else Cache MISS
      CDN->>OSS: GET object + Authorization do CDN tạo
      OSS->>OSS: Kiểm tra quyền và chữ ký
      OSS-->>CDN: 200 object hoặc 403
      CDN-->>User: Trả kết quả theo policy
    end
~~~

Với **bucket trong cùng account**, phương pháp được khuyến nghị là **STS temporary security token**, thuận lợi hơn so với quản lý AccessKey dài hạn. Với bucket cross-account, có thể dùng STS cùng bucket policy phù hợp hoặc phương pháp AccessKey khi STS không áp dụng được. Cần đối chiếu chính xác yêu cầu trust policy, bucket policy và account ID theo tài liệu hiện hành trước khi kích hoạt.

**Không nhúng AccessKey vào ứng dụng frontend, source code hoặc file học tập.** Nếu phải dùng thông tin xác thực dài hạn vì hạn chế tích hợp, quản lý nó qua hệ thống secret, hạn chế quyền và có quy trình xoay khóa.

### 6.2. Các bước triển khai private OSS origin fetch

1. Đặt bucket ở chế độ **private** và thử truy cập object trực tiếp không xác thực: yêu cầu phải bị từ chối.
2. Chọn origin **OSS Domain** của bucket trên accelerated domain.
3. Vào **Origin Fetch → Alibaba Cloud OSS Private Bucket Access** trong CDN Console.
4. Thực hiện **Authorize** cho CDN khi account chưa cấp quyền. Với cài đặt thủ công, chỉ cấu hình role/policy theo đúng tài liệu dịch vụ.
5. Bật tính năng private bucket access. Chọn phương pháp **Bucket in the Same Account** dùng STS nếu phù hợp.
6. Với bucket khác account, thiết lập bucket policy cho chủ thể STS/role được phép đọc, kiểm tra ARN và quyền read-only cần thiết.
7. Thử một request cache MISS để bảo đảm CDN truy cập object thành công trong khi URL OSS trực tiếp vẫn không đọc được.
8. Thêm **URL signing**, hotlink protection hoặc cơ chế xác thực ở CDN khi nội dung không dành cho công chúng.
9. Theo dõi lỗi 403 và ghi lại nơi sở hữu role/policy, thời hạn kiểm tra quyền.

Điều kiện hạn chế quan trọng:

- Một khi tính năng được bật, accelerated domain có thể truy xuất **toàn bộ object của bucket origin** theo phạm vi quyền mà tính năng cấp. Không xem nó là cơ chế giới hạn đọc riêng một prefix ở tầng CDN.
- Không gửi đồng thời **OSS presigned URL signature** trong query và chữ ký origin fetch do CDN thêm vào HTTP header; sự xung đột chữ ký có thể gây lỗi xác thực.
- Cấu hình **default homepage** của chế độ static website hosting có thể xung đột với private bucket origin fetch. Khi cần website index, dùng quy tắc URL rewrite/redirect theo tài liệu thay vì mặc định nó tự hoạt động.
- Khi giảm quyền hoặc thu hồi, phải tắt tính năng, thu hồi role/policy liên quan và kiểm tra hậu quả trên các accelerated domain khác đang dùng cùng ủy quyền.

### 6.3. Dữ liệu riêng tư không nên phát trực tiếp qua cache công cộng

Ví dụ: hóa đơn PDF theo user ID được lưu trong OSS private. Nếu dùng **static.example.com/invoices/user-1001.pdf** và CDN có quyền fetch nhưng client không phải xác thực, người biết URL có thể đọc nội dung qua CDN. URL khó đoán không thay thế authorization.

Thiết kế an toàn hơn là:

- Ứng dụng xác minh quyền người dùng trước khi cung cấp URL truy cập có hạn hoặc trả nội dung qua endpoint được bảo vệ.
- URL signing ở CDN chỉ được cấp cho người có quyền; thời hạn và phạm vi URL phù hợp.
- Không cache chia sẻ cho nội dung mà việc xác thực vẫn cần xảy ra ở mỗi request.
- Đánh giá khả năng thu hồi quyền: khi URL hoặc cache đã phát tán, một số bản tải về trước đó không thể thu hồi từ thiết bị client.

## 7. Thiết kế cache cho OSS origin

Cache làm giảm số request về OSS và giảm độ trễ, nhưng cũng có thể đưa nội dung cũ tới người dùng. Cần phân biệt **POP cache TTL**, **browser cache TTL**, **origin response headers** và yêu cầu **refresh/purge**.

| Loại nội dung | Mẫu cache policy | Lý do |
|---|---|---|
| JS/CSS có hash trong tên | TTL dài (ví dụ 7–30 ngày hoặc hơn) | Nội dung bất biến, deploy phiên bản mới dùng URL khác |
| Ảnh có version trong URL | TTL trung bình/dài tùy quy trình | Hạn chế origin fetch, dễ rollback |
| Ảnh thay tại cùng object key | TTL ngắn hoặc purge sau upload | Cần cập nhật kịp thời |
| Trang HTML tĩnh | TTL ngắn và có quy trình refresh | Nội dung triển khai có thể thay thường xuyên |
| API cá nhân hóa | Không lưu cache chia sẻ | Dữ liệu phụ thuộc danh tính |
| File tải xuống lớn | TTL phù hợp + kiểm tra Range | Tối ưu trải nghiệm tải/seek |
| Nội dung bị hạn chế truy cập | Chính sách riêng, có thể không cache | Không rò rỉ dữ liệu do cache key hoặc URL |

Theo tài liệu Alibaba Cloud CDN hiện hành, **origin no-cache directives** như **Cache-Control: no-store**, **no-cache** hoặc **max-age=0** có thể ngăn cache, trừ khi cấu hình **Ignore Origin No-Cache Header** chủ động bỏ qua. Quy tắc **Cache Expiration** trên Console có thể ưu tiên hơn header origin khi không có chỉ thị no-cache đặc biệt; nếu không có rule/header, CDN áp dụng policy mặc định được mô tả trong tài liệu sản phẩm. Không suy luận chỉ từ header mà không xem rule của domain.

Ví dụ header thích hợp cho file JS có hash:

~~~http
HTTP/1.1 200 OK
Content-Type: application/javascript
Cache-Control: public, max-age=3600, s-maxage=604800, immutable
ETag: "app-f2a9c1"
~~~

**s-maxage** là một gợi ý TTL cho shared cache như CDN (7 ngày trong ví dụ), **max-age** dành cho trình duyệt (1 giờ). Tuy nhiên TTL thực tế còn chịu ảnh hưởng rule CDN, khả năng bị evict và cách POP triển khai; không lấy header minh họa làm bảo đảm tài nguyên luôn ở POP đủ 7 ngày.

Ví dụ header cho API giỏ hàng:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Vary: Authorization, Cookie
~~~

Đối với API có cookie hoặc Authorization, **không ép cache chung** bằng cách bỏ qua no-cache nếu chưa có thiết kế cache key phân tách được từng người dùng, quyền và phiên. Thông thường API đơn hàng nên để ứng dụng xử lý mà không lưu public cache.

### 7.1. Cache key và query string

CDN có thể quyết định hai URL có cùng cache key hay không dựa vào path, query string và cấu hình tương ứng. Ví dụ:

~~~text
/images/product.webp?v=1
/images/product.webp?v=2
~~~

Nếu hai URL bị gộp thành cùng cache key, người dùng có thể nhìn thấy phiên bản ảnh sai. Nếu giữ tất cả query ngẫu nhiên vào cache key, hit ratio có thể giảm mạnh và origin bị gọi nhiều hơn. Chỉ giữ các tham số ảnh hưởng nội dung, loại bỏ tracking parameter không ảnh hưởng kết quả khi sản phẩm hỗ trợ và chính sách đã được kiểm thử.

**Không dùng cookie, session, Authorization hoặc thông tin user làm cache key công cộng nếu chưa có cơ chế cô lập và bảo vệ được chứng minh.** Một rule cache sai có thể gây rò rỉ response liên tài khoản.

### 7.2. Invalidation và versioned file

Có hai cách vận hành nội dung cập nhật:

1. **Version hóa tên file**: khi thay nội dung, xuất **app.f2a9c1.js → app.c307b2.js**, giữ TTL dài cho bản cũ; HTML mới trỏ đến URL mới. Đây là cách thường phù hợp cho asset build.
2. **Giữ nguyên object key**: upload đè rồi dùng **URL refresh/purge** và kiểm tra thời gian phân phối cấu hình. Quá trình purge có thể bất đồng bộ; không coi việc submit tác vụ là mọi POP đã có bản mới.

Với hình ảnh sản phẩm quan trọng, có thể kết hợp version ID hoặc query version đã kiểm chứng cấu hình cache key. Nên chuẩn hóa cách cập nhật để QA không thấy kết quả khác nhau giữa POP hoặc giữa cache trình duyệt và CDN.
## 8. Dùng dịch vụ ứng dụng làm origin

Khi response phải được tính dựa vào trạng thái ứng dụng, tài khoản người dùng, dữ liệu RDS hoặc các rule nghiệp vụ, origin là **dịch vụ ứng dụng**. Tùy hình thức triển khai, có các lựa chọn chính:

| Backend triển khai | Origin type trong Alibaba Cloud CDN | Lưu ý |
|---|---|---|
| ECS với public IPv4 | IP | CDN cần truy cập được IP public và cổng dịch vụ |
| ECS sau một ALB/NLB có public DNS | Site Domain | Cấu hình domain backend riêng, TLS/Host/SNI đúng |
| Server/ngõ vào ngoài Alibaba Cloud | Site Domain hoặc IP | Đảm bảo DNS, route, allowlist, bandwidth |
| Function Compute có domain được tích hợp | Function Compute Domain | Chọn domain/region theo khả năng Console |
| ACK (Kubernetes) | Site Domain của ingress/LB có thể truy cập | Không trỏ CDN thẳng vào pod IP hoặc ClusterIP |
| Ứng dụng private-only | Không dùng IP private trực tiếp làm IP origin CDN | Cần kiến trúc edge/private-origin được sản phẩm hỗ trợ hoặc public ingress được bảo vệ |

### 8.1. Vì sao nên dùng ALB phía trước nhiều ECS?

Một IP ECS đơn lẻ có thể là origin cho bài tập, nhưng không giải quyết tự động failover ở tầng app. Với production có hai ECS sau ALB:

~~~mermaid
flowchart LR
    C["Browser"] --> POP["CDN / ESA POP"]
    POP -->|"HTTPS origin fetch"| ALB["ALB public\norigin.example.com"]
    ALB -->|Health check + routing| A["ECS A / Spring Boot"]
    ALB -->|Health check + routing| B["ECS B / Spring Boot"]
    A --> DB["RDS private"]
    B --> DB
~~~

ALB hỗ trợ health check, phân phối request tới backend, xử lý HTTPS theo cấu hình và thay đổi backend mà không cần sửa origin trên CDN mỗi khi thay ECS. **CDN không tự thay thế ALB.** Trong trường hợp chỉ có nội dung tĩnh, ALB + ECS có thể tốn chi phí và công vận hành hơn OSS origin.

**Không chọn domain ALB dạng CNAME của CDN làm origin.** Origin phải là host DNS trỏ vào ALB hoặc endpoint backend thật, không quay lại accelerated domain.

### 8.2. Chọn origin Host và SNI cho ứng dụng

Giả sử:

- Accelerated domain: **app.example.com**.
- Origin domain: **origin.example.com** trỏ đến ALB.
- Backend phục vụ virtual host **origin.example.com** và có chứng chỉ TLS đúng tên.

Cấu hình tham khảo:

| Thành phần | Giá trị |
|---|---|
| Origin Type | Site Domain |
| Origin Address | origin.example.com |
| Origin Protocol | HTTPS |
| Origin Port | 443 |
| Origin Host | origin.example.com |
| Origin SNI | origin.example.com |
| Client HTTPS Certificate | Chứng chỉ hợp lệ cho app.example.com |
| Origin HTTPS Certificate | Chứng chỉ hợp lệ cho origin.example.com |

**Origin Host** là trường **Host** của HTTP request sau khi POP kết nối đến ALB. **Origin SNI** là tên trong TLS ClientHello dùng để ALB/origin chọn chứng chỉ trước khi đọc HTTP request. Chúng không nhất thiết bằng nhau ở mọi hệ thống, nhưng phải phù hợp với virtual host, certificate và chính sách routing thực tế.

Ví dụ nếu ALB chứa hai HTTPS site trên cùng một địa chỉ và CDN chỉ gửi đúng Host nhưng sai SNI, TLS handshake có thể nhận certificate của site khác và origin fetch thất bại. Ngược lại, SNI đúng nhưng Host sai có thể nhận 404/403 từ ứng dụng vì route virtual host không khớp.

### 8.3. Xử lý redirect mà không tạo vòng lặp

Một lỗi điển hình:

1. Client truy cập **https://app.example.com**.
2. CDN kết nối origin bằng **HTTP:80**.
3. Origin trả **301 Location: https://app.example.com/...** vì bắt buộc HTTPS.
4. Client hoặc CDN lại yêu cầu cùng URL và chu kỳ lặp.

Cách sửa ưu tiên là **đưa CDN → origin sang HTTPS** và để application nhận đúng scheme/proxy headers đã được tin cậy. Nếu muốn giữ HTTP origin vì lý do riêng, phải sửa chính sách redirect và hiểu rủi ro của chặng không mã hóa. Không nên tắt HTTPS enforcement trên origin mà chưa đánh giá khả năng truy cập trực tiếp.

Kiểm soát forwarding header (ví dụ **X-Forwarded-Proto**) đúng cách. Chỉ tin những header do proxy đáng tin cậy tạo; không tin header tự khai báo từ client vì có thể gây open redirect hoặc sai scheme.

### 8.4. Dịch vụ Function Compute làm origin

Alibaba Cloud CDN hỗ trợ kiểu **Function Compute Domain** trong các trường hợp tính năng hiện hành cho phép. Đó là lựa chọn khi nội dung được hàm tạo ra theo request (ảnh đã xử lý, trang đơn giản, API serverless).

Các điểm kiểm tra:

- Domain/region của Function Compute được chọn đúng và có quyền công bố phù hợp.
- Hàm trả HTTP status, Content-Type, Cache-Control và body tương ứng.
- Tải thử xử lý **cache MISS tăng đột biến** và thời gian cold start; CDN không bảo đảm giảm load cho endpoint không cache.
- Đối với xử lý ảnh tốn CPU, cân nhắc **xử lý trước rồi lưu kết quả vào OSS**, hoặc cơ chế image processing được sản phẩm hỗ trợ; đừng tạo lại cùng ảnh ở mọi cache miss nếu có thể tránh.
- Giữ giới hạn concurrency, timeout, log và cảnh báo chi phí cho Function Compute.

## 9. Nhiều origin: fallback, cân bằng và chọn theo path

### 9.1. Primary/secondary origin

CDN cho phép cấu hình nhiều origin address với **Priority** và **Weight**:

- **Priority**: số càng nhỏ thì ưu tiên càng cao; ví dụ primary **20**, secondary **30**.
- **Weight**: khi các origin cùng priority, dùng weight để phân phối origin fetch; tỷ lệ thực tế không bảo đảm khớp chính xác, nhất là khi ít request, session reuse hoặc client tập trung ở ít POP.
- **Failover**: CDN có thể chuyển sang secondary khi **kết nối TCP với origin chính thất bại** theo cơ chế mô tả trong tài liệu. Không suy luận failover cho mọi response 500 hoặc nội dung sai.

Ví dụ cấu hình logic:

~~~text
Accelerated domain: static.example.com
  Origin A: oss-origin-primary, priority=20, weight=100
  Origin B: oss-origin-secondary, priority=30, weight=100

  Điều kiện:
  - Cả hai origin cung cấp cùng object key và phiên bản tương ứng.
  - Host cho mỗi origin được định nghĩa đúng.
  - Cả hai có quyền và protocol hợp lệ.
  - Failover được thử trên sự cố kết nối mô phỏng.
~~~

Trong môi trường nhiều OSS bucket, chỉ tạo secondary origin là chưa đủ. Phải **đồng bộ nội dung**, kiểm tra sự nhất quán của object, metadata và quyền; tránh secondary có tệp cũ làm CDN cache phiên bản không tương thích. Việc chọn fallback theo cache miss/404/5xx cần dựa vào khả năng thực tế của CDN, không mặc định CDN sẽ tìm origin khác nếu origin chính trả 404.

### 9.2. Conditional origin theo đường dẫn

Một domain có thể yêu cầu:

- **/static/** lấy từ OSS.
- **/api/** lấy từ application origin.
- Các đường dẫn khác lấy từ origin mặc định.

Alibaba Cloud CDN có **conditional origin** và **advanced origin** với rule conditions. Quy tắc được đánh giá theo điều kiện đã cấu hình; khi đã khớp conditional/advanced origin, việc định tuyến có thể **bỏ qua primary/secondary priority/weight của basic origins**. Vì vậy phải thiết kế **fallback riêng** và xác nhận từng rule.

~~~mermaid
flowchart TD
    REQ["CDN nhận URL"] --> PATH{"Đường dẫn?"}
    PATH -->|/static/*| OSS["Origin: OSS"]
    PATH -->|/api/*| APP["Origin: ALB / ứng dụng"]
    PATH -->|Không khớp| DEFAULT["Basic origin / fallback"]
    OSS --> VERIFY["Đúng Host, auth, TTL?"]
    APP --> VERIFY
    DEFAULT --> VERIFY
~~~

Một cấu hình conditional origin có thể tạo ra lỗi khó tìm: người dùng nhận **403 SignatureDoesNotMatch** khi đường dẫn được chuyển từ bucket A sang bucket B nhưng **Origin Host** vẫn trỏ về bucket A. Với từng rule và fallback, luôn xác minh cả origin address **và Host**.

**Khuyến nghị thực hành:** nếu workload vừa có dữ liệu riêng vừa có file public, hai accelerated domain thường dễ kiểm tra và phân quyền hơn một domain dùng nhiều rule phức tạp. Nếu phải dùng một domain duy nhất, quản lý bảng đường dẫn và kiểm thử toàn bộ nhánh fallback trước khi phát hành.

## 10. Bảo mật đường origin và chống truy cập vòng qua CDN

### 10.1. OSS origin

Với private OSS:

- Duy trì bucket ACL private và quyền đọc cho CDN ở phạm vi được kiểm soát.
- Bật tính năng private bucket origin fetch; dùng STS khi phù hợp.
- Đảm bảo object không được truy cập trực tiếp bởi principal không có quyền.
- Nếu nội dung dành cho nhóm người dùng cụ thể, bảo vệ **client → CDN** bằng URL signing/access policy phù hợp.
- Không kết luận rằng private bucket làm cache CDN tự động riêng tư.
- Theo dõi hotlink, traffic bất thường, 403 và những đợt cache MISS quá lớn.

### 10.2. Application origin

Với ALB/ECS public origin:

- Giới hạn traffic đi vào backend theo **nguồn origin fetch của CDN** hoặc cơ chế origin authentication được sản phẩm hỗ trợ, khi phù hợp. Danh sách IP nguồn có thể thay đổi và phải được cập nhật, không đặt allowlist tĩnh không có vòng đời.
- Sử dụng HTTPS trên CDN → origin và certificate hợp lệ.
- Bảo vệ ứng dụng bằng xác thực/ủy quyền riêng; **CDN không thay thế kiểm tra quyền của API**.
- Kiểm tra host, proxy header, chống header spoofing, limit request, WAF/ESA nếu có nhu cầu.
- Tránh lộ trực tiếp domain quản trị, endpoint debug, database hoặc port nội bộ.
- Tách log CDN và origin để theo dõi request, cache MISS, lỗi TLS và rủi ro bypass.

### 10.3. Tại sao signed URL và cache phải được thiết kế cùng nhau?

Giả sử ứng dụng tạo URL ngắn hạn cho một tệp. Nếu CDN kiểm tra chữ ký **trước khi trả cache**, việc cache nội dung vẫn có thể an toàn trong phạm vi cơ chế xác thực đã xác minh. Nếu cache public được trả trước khi xác thực hoặc URL signing bị bỏ qua, người khác có thể truy cập không được phép.

Vì vậy cần kiểm tra chính xác thứ tự áp dụng **URL authentication, cache key, policy và origin fetch** ở sản phẩm Alibaba Cloud đang dùng. Với dữ liệu người dùng cực kỳ nhạy cảm, ưu tiên endpoint không cache chia sẻ hoặc delivery gateway chỉ trả nội dung sau khi xác minh quyền.

## 11. Tác động đến vận hành ứng dụng

### 11.1. Request header và HTTP method

Đa số tệp static được đọc bằng GET/HEAD. Với application origin, còn có POST/PUT/PATCH/DELETE, cookie, Authorization và request body. CDN chủ yếu phục vụ cache nội dung tĩnh; không tự suy luận cách nó xử lý mọi method và header ở origin mà chưa đọc capability của tính năng cụ thể.

Để thiết kế API qua edge:

1. Chọn sản phẩm phù hợp traffic động (**ESA** thường thích hợp).
2. Bảo đảm các method, URL query, cookie, Authorization và header cần thiết được forward đúng.
3. Cấm cache chia sẻ cho response riêng tư; kiểm tra không lưu response gắn token/user.
4. Giữ yêu cầu idempotency và retry đúng với API, tránh lặp giao dịch khi client/proxy retry.
5. Đánh giá giới hạn timeout, response size, upload size và streaming của dịch vụ edge.
6. Theo dõi trace/correlation ID từ client qua edge và ALB đến ứng dụng.

### 11.2. CORS, Content-Type và Range

Các lỗi phát sinh không nhất thiết do origin fetch:

- **CORS**: khi web app ở **app.example.com** gọi asset hoặc API tại **static.example.com**, browser áp dụng same-origin policy. Cấu hình CORS trên OSS hoặc app và bảo đảm CDN không cache nhầm response CORS khác origin.
- **Content-Type**: ảnh, CSS, JS, PDF cần đúng MIME. OSS object metadata hoặc header tại app quyết định cách trình duyệt xử lý. Sai MIME có thể gây lỗi dù status 200.
- **Range**: tệp video hoặc download hỗ trợ seek/resume thường cần **206 Partial Content** và header **Content-Range** đúng. Nếu bật Range origin fetch nhưng application origin bỏ qua Range, CDN có thể tải lại toàn bộ hoặc gặp lỗi.
- **Compression**: response có **Content-Encoding** phải phù hợp với cache key/header; không ghi nhầm nội dung gzip thành bản không nén hay phục vụ bản nén sai client.
- **Cookies**: static asset thường không cần cookie; gửi cookie tới CDN origin làm giảm hiệu quả cache và tăng rủi ro vô tình phân phối thông tin phiên.

### 11.3. Tránh cache stampede và quá tải origin

Khi một asset nóng hết hạn tại nhiều POP hoặc bị purge đồng thời, nhiều cache MISS có thể cùng quay về OSS/app. OSS thường xử lý đọc object tốt, nhưng app sinh ảnh hoặc gọi RDS có thể bị quá tải.

Biện pháp:

- Version hóa file, hạn chế purge phạm vi rộng.
- Thiết kế TTL theo mức độ cập nhật và quy mô traffic, không đặt tất cả asset hết hạn một lúc.
- Dùng cache prewarming khi tính năng và ngân sách cho phép.
- Với application origin, có app-level cache, connection pool, autoscaling và rate limit phù hợp.
- Với file tạo động nhưng có thể dùng lại, cân nhắc đưa kết quả vào OSS để giảm số lần compute.
- Giám sát **origin fetch QPS/bandwidth/latency** trước khi tăng lượng traffic đến CDN.
## 12. Kiểm chứng end-to-end: CDN thật sự lấy từ origin nào?

### 12.1. Kiểm tra DNS và kết nối client

Giả sử đã tạo accelerated domain **static.example.com** và cấu hình CNAME trong DNS. Từ máy khách có terminal:

~~~bash
# Xem tên CNAME nếu DNS provider đã công bố.
nslookup -type=CNAME static.example.com

# Gọi tệp qua accelerated domain.
curl -I --connect-timeout 5 --max-time 20 \
  https://static.example.com/images/demo.webp

# Gọi lần thứ hai để quan sát cache (kết quả tùy POP và rule).
curl -I --connect-timeout 5 --max-time 20 \
  https://static.example.com/images/demo.webp
~~~

Các domain trong ví dụ chỉ mang tính minh họa; thay bằng domain đã sở hữu. Nếu dùng Windows PowerShell 5.1, gọi **curl.exe** để tránh alias **curl** trỏ tới Invoke-WebRequest.

Đọc các header liên quan:

| Header / tín hiệu | Cách đọc |
|---|---|
| HTTP status | 200/206 là nội dung, 301/302 là redirect, 403/404/5xx cần điều tra |
| **X-Cache** | **HIT** khi edge trả từ cache; **MISS** khi cần origin fetch, tùy định dạng header |
| Cache-Control | Chỉ dẫn cache của response; cần đối chiếu policy đang áp dụng |
| ETag / Last-Modified | Dùng để nhận diện phiên bản và revalidation |
| Content-Type | Cho biết kiểu nội dung; quan trọng với JS/CSS/ảnh |
| Age / header cache riêng | Hỗ trợ quan sát tuổi cache nếu POP gửi |
| Location | Xác định đích redirect và nguy cơ vòng lặp |
| Correlation/request ID | Ghép log CDN, origin và application nếu đã cấu hình |

Hai request liên tiếp **không nhất thiết** cho kết quả MISS rồi HIT ở mọi hoàn cảnh: DNS có thể đưa tới POP khác, cache có thể bị evict, nội dung bị no-cache hoặc phương thức/response không đủ điều kiện lưu cache. Kiểm tra điều kiện tiên quyết trước khi kết luận lỗi.

### 12.2. Kiểm tra riêng OSS origin

Khi bucket **private**, truy cập URL OSS trực tiếp không có chữ ký có thể trả **403**, trong khi CDN được ủy quyền có thể trả **200**. Đó thường là hành vi mong muốn.

~~~bash
# Origin private: 403 có thể là kết quả đúng.
curl -I --connect-timeout 5 --max-time 15 \
  https://shop-assets-prod.oss-ap-southeast-1.aliyuncs.com/images/demo.webp

# Qua CDN sau khi bật quyền private OSS origin fetch:
curl -I --connect-timeout 5 --max-time 15 \
  https://static.example.com/images/demo.webp
~~~

Nếu CDN cũng trả 403, kiểm tra **nguồn phản hồi 403**: tầng CDN chặn URL sign/anti-hotlink hay OSS trả AccessDenied/SignatureDoesNotMatch trên cache MISS? Xem header/log origin và mục cấu hình quyền thực tế.

Với object không tồn tại, cả hai endpoint có thể 404. Khi CDN có rule cache lỗi, 404 có thể được lưu theo TTL riêng và cần chờ hoặc refresh khi object vừa được tải lên.

### 12.3. Kiểm tra riêng application origin

Trước khi cấu hình CDN, kiểm tra origin trực tiếp có đúng response và certificate:

~~~bash
# Kiểm tra backend có trả header và chứng chỉ HTTPS hợp lệ.
curl -Iv --connect-timeout 5 --max-time 20 \
  https://origin.example.com/health

# Kiểm tra accelerated domain đã được route qua CDN.
curl -Iv --connect-timeout 5 --max-time 20 \
  https://app.example.com/health
~~~

Nếu origin dùng nhiều virtual host trên cùng IP, có thể dùng **curl --resolve** để ghép domain và IP thực khi cần điều tra DNS:

~~~bash
# Thay <PUBLIC_ALB_IP> bằng IPv4 công khai của endpoint thử nghiệm.
curl -Iv --resolve "origin.example.com:443:<PUBLIC_ALB_IP>" \
  https://origin.example.com/health
~~~

Lệnh này giúp gửi **SNI/Host** đúng tên trong URL nhưng kết nối tới IP được chỉ định. Không dùng IP private ở máy bên ngoài VPC. Chỉ thử endpoint mà bạn sở hữu/quản lý.

**Health endpoint** thường nên trả kết quả không chứa dữ liệu nhạy cảm, không bị cache chung sai và có giám sát ở tầng backend. CDN hit ratio cao không chứng minh application origin vẫn khỏe nếu các endpoint cần cache đã không phát sinh MISS trong thời gian dài.

## 13. Ma trận xử lý lỗi theo lớp

| Hiện tượng | Lớp nghi ngờ | Kiểm tra và hướng xử lý |
|---|---|---|
| DNS không vào CDN | CNAME chưa đúng hoặc chưa cập nhật | Đối chiếu CNAME trong CDN Console và bản ghi DNS |
| CDN trả 404 với file có thật trong OSS | Origin Host sai, path rewrite, object key khác chữ hoa/thường | Kiểm tra OSS endpoint, Host, path và tên object |
| CDN trả 403 cho OSS private | Chưa cấp quyền, policy sai, chữ ký xung đột | Bật private bucket origin fetch, xem role/bucket policy, bỏ signature trùng |
| 403 chỉ khi dùng domain CDN | URL signing/Referer/IP access control của CDN | Kiểm tra rule bảo vệ tại edge |
| 502 với app origin HTTPS | Origin port/protocol sai, SNI hoặc certificate lỗi | Kiểm tra kết nối TLS trực tiếp, Origin Host/SNI và origin protocol |
| 504 khi cache MISS | Origin không phản hồi kịp, firewall/route, backend quá tải | Quan sát latency, connect timeout, SG và health của app |
| ERR_TOO_MANY_REDIRECTS | CDN ↔ origin khác scheme, redirect đến chính accelerated domain | Dùng HTTPS origin fetch hoặc sửa logic redirect/proxy |
| 200 nhưng nhầm site | Origin Host trỏ virtual host khác | Cấu hình Host theo site/bucket thực |
| 200 cũ sau deploy | TTL, cache key hoặc browser cache | Version file, refresh, kiểm tra policy và ETag |
| 206 sai, video seek lỗi | Range không được origin hỗ trợ đúng | Kiểm tra Content-Range, Content-Length, ETag và CDN Range policy |
| API trả dữ liệu user khác | Cache policy/key không cô lập | Ngừng cache shared ngay, điều tra rò rỉ, sửa rule và quyền |
| Cost OSS tăng dù dùng CDN | Nhiều MISS, TTL quá ngắn, origin type sai | Xem hit ratio, OSS origin fetch, chọn đúng OSS Domain |
| Ảnh bị lỗi trong browser nhưng curl 200 | MIME, CORS, browser cache, CSP | Kiểm tra Console Network, Content-Type, CORS, header |

### 13.1. Thứ tự chẩn đoán hợp lý

Thay vì sửa đồng thời nhiều policy, đi theo một luồng:

1. **Xác nhận URL** gồm accelerated domain, path, query, protocol, method.
2. **DNS**: domain có đúng CNAME do CDN cấp không?
3. **CDN**: kiểm tra cache HIT/MISS, status, URL authentication, redirect và rule path.
4. **Origin configuration**: type, address, Host, SNI, HTTPS, port, conditional origin.
5. **Origin itself**: object có tồn tại không; application còn healthy không; policy/SG có cho phép không?
6. **Response headers**: Content-Type, Cache-Control, ETag, Content-Range, Location, Vary.
7. **Sửa một nguyên nhân**, kiểm tra lại từ client và logs; chỉ purge khi biết dữ liệu cache đang gây lỗi.

**Phân biệt lỗi origin và lỗi cache** là kỹ năng quan trọng: nếu lần đầu MISS nhận 403 và lần sau vẫn 403, có thể do quyền origin; nếu đã sửa origin nhưng POP còn 403 vì cache status code, phải xem TTL lỗi trước khi tiếp tục sửa IAM.

## 14. Quan sát vận hành và tính chi phí

### 14.1. Các chỉ số nên theo dõi

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Cache hit ratio theo request | Tỷ lệ request được edge xử lý từ cache | Đo hiệu quả của cache policy |
| Byte hit ratio | Tỷ lệ byte được phục vụ từ cache | Hữu ích khi tệp kích thước rất khác nhau |
| Origin fetch QPS | Số request POP gửi về OSS/app | Dự báo áp lực origin |
| Origin fetch bandwidth/bytes | Lưu lượng dữ liệu mà origin trả cho edge | Đối chiếu phí OSS hoặc egress backend |
| Origin fetch latency | Thời gian truy xuất nguồn | Phát hiện chậm backend hoặc mạng |
| HTTP 4xx/5xx tại edge | Trạng thái lỗi đến client | Phân biệt lỗi quyền, đường dẫn và upstream |
| OSS 403/404 và request count | Lỗi chữ ký, object key và chi phí | Điều tra bucket policy/CORS |
| CPU, memory, RDS latency, ALB health | Sức khỏe app origin | Đánh giá bottleneck ở hệ thống nghiệp vụ |
| CDN traffic/HTTPS requests | Mức dùng và khoản phí edge | Lập budget/cảnh báo |
| CDN rule/config changes | Ai thay origin, Host, TTL, access control | Dùng audit và kiểm soát thay đổi |

Tỷ lệ hit đơn giản theo request:

\[
\text{Cache hit ratio} = \frac{\text{Số request HIT}}{\text{Tổng request đủ điều kiện thống kê}} \times 100\%
\]

Ví dụ 8.000 HIT trong 10.000 request có phân loại HIT/MISS thì hit ratio là **80%** trong mẫu thống kê. **Không suy luận origin QPS giảm đúng 80%** cho mọi workload: conditional fetch, revalidation, range requests, nhiều tầng POP, bypass và phần traffic động có thể làm sai phép suy ra đơn giản.

### 14.2. CDN và OSS tính phí ở những điểm khác nhau

Khi origin là OSS, có ba chiều dữ liệu chính:

~~~mermaid
flowchart LR
    OSS["OSS origin"] -->|"③ OSS → CDN\norigin fetch: OSS tính phí theo cơ chế áp dụng"| CDN["CDN POP"]
    CDN -->|"① CDN → client\nCDN tính phí phân phối"| CLIENT["Client"]
    CDN -->|"② CDN → OSS\norigin fetch request"| OSS
~~~

Theo tài liệu Alibaba Cloud, **CDN và OSS tính phí riêng**:

- Lưu lượng **CDN → client**: thường là chi phí data transfer của CDN, tùy phương thức tính phí.
- Khi cache MISS, **OSS → CDN**: có thể phát sinh phí **OSS back-to-origin traffic**, theo ưu đãi/region/quy tắc hiện hành. CDN không tính riêng phí truyền dữ liệu ở chiều origin fetch này theo mô hình được mô tả.
- OSS còn có chi phí **lưu trữ, request, các thao tác tùy storage class**; CDN có thể có **HTTPS request** hoặc dịch vụ giá trị gia tăng khác.
- Nếu cấu hình origin OSS dưới kiểu **Site Domain** thay vì **OSS Domain**, phí outbound OSS có thể bị phân loại khác và không có đơn giá ưu đãi tương ứng.

Với application origin, ngoài CDN outbound traffic còn có hạ tầng **ECS/ACK/Function Compute, ALB, cơ sở dữ liệu, logging và lưu lượng từ backend ra CDN** theo cách tính của từng dịch vụ. Cache MISS lớn có thể gây cả tăng chi phí origin lẫn quá tải app.

Một biểu thức lập dự toán:

\[
C_{\text{OSS model}} \approx C_{\text{CDN egress}} + C_{\text{OSS fetch}} + C_{\text{OSS storage/requests}} + C_{\text{HTTPS/other}}
\]

\[
C_{\text{App model}} \approx C_{\text{CDN egress}} + C_{\text{compute/LB}} + C_{\text{origin egress}} + C_{\text{logs/other}}
\]

Không dùng các công thức như bảng giá chính thức; phải đối chiếu region, pricing plan, traffic, cache, đặc điểm request và từng hạng mục tài nguyên thực tế.

### 14.3. Chọn vùng triển khai và kế hoạch dự phòng

- CDN có POP gần người dùng nhưng origin vẫn nằm ở region đã chọn. Cache MISS chịu ảnh hưởng latency giữa POP và origin.
- Chọn OSS region theo yêu cầu dữ liệu, chi phí và vị trí workload; không mặc định region gần CDN nhất là region đúng.
- Với application origin đa zone, ALB và backend nên có health check, autoscaling và cách xử lý khi một zone lỗi.
- Với OSS đa origin, cần cơ chế replicate/đồng bộ object và metadata **trước khi** kỳ vọng secondary trả nội dung tương đương.
- Nếu origin bị lỗi, cache còn nội dung có thể giúp một số request static tiếp tục được phục vụ nhưng **không là bảo đảm sẵn sàng liên tục**; nó phụ thuộc TTL, điều kiện stale cache và policy.
- Định nghĩa SLO như **tỷ lệ GET thành công**, **p95 latency từ client**, **p95 origin fetch latency** và **tỷ lệ 5xx**; cảnh báo tách static với API.

## 15. Quy trình thay đổi và rollback

Thay origin trên CDN đang phục vụ khách hàng có thể khiến hàng triệu URL cùng đi về nguồn mới. Một quy trình an toàn:

1. **Chuẩn bị:** xác định danh sách accelerated domains, origin addresses, quy tắc Host/SNI, TTL và quyền hiện tại.
2. **Tạo origin mới:** upload object và metadata sang bucket mới hoặc chuẩn bị dịch vụ/ALB mới với TLS và health check đạt.
3. **Kiểm thử trực tiếp:** xác minh object key hoặc response, certificate, Host, CORS, Range và quyền đọc.
4. **Kiểm thử qua CDN thử nghiệm:** dùng domain phụ hoặc môi trường test; đo cache MISS, 403/404/5xx và latency.
5. **Đánh giá tác động:** origin traffic, phí region, cấu hình access control, tỷ lệ khách có thể gặp cache cũ.
6. **Triển khai có kiểm soát:** thay rule/priority theo khả năng sản phẩm, giám sát phản hồi thực tế.
7. **Rollback:** có sẵn cấu hình Host/SNI, origin priority và bản dữ liệu tương ứng để chuyển về nguồn cũ.
8. **Xác nhận sau thay đổi:** logs, health, error rate, hit ratio, chi phí và ticket thay đổi.

Không xóa bucket cũ hoặc giải phóng ALB ngay sau khi đổi origin: có thể còn request chưa hoàn thành, đường fallback hoặc quy trình rollback cần tài nguyên cũ. Sau thời gian quan sát, thu hồi theo kế hoạch và xác minh phí còn lại.
## 16. Bài thực hành: phân phối ảnh từ OSS và API từ ứng dụng

**Bối cảnh:** đội platform đang triển khai ứng dụng **shop** trên Alibaba Cloud. Ảnh sản phẩm là nội dung public nhưng bucket OSS phải giữ private để tránh đọc trực tiếp ngoài CDN. API **/api/products** và **/api/cart** do Spring Boot chạy sau ALB; giỏ hàng phụ thuộc đăng nhập và không được cache chia sẻ.

**Điều kiện trước khi thực hành:** tài khoản sandbox đã được cấp quyền, domain thử nghiệm thuộc sở hữu của nhóm, có ngân sách và phương án thu hồi. Nếu chưa có môi trường Alibaba Cloud, thực hiện bài ở dạng **thiết kế và mô phỏng request/response**, không cần mua tài nguyên.

### Phần A — Thiết kế nguồn và quyền

1. Lập bảng hai nhóm URL: **static.example.com/images/** về OSS, **app.example.com/api/** về ALB.
2. Xác định bucket, region, public OSS endpoint, ACL private, quyền để CDN đọc và owner dữ liệu.
3. Xác định origin application domain, ALB public, TLS certificate, backend health và Security Group.
4. Chọn cache policy: ảnh có version TTL dài; API giỏ hàng **private, no-store**; API sản phẩm chỉ được cache khi không cá nhân hóa và chính sách đã kiểm chứng.
5. Vẽ sơ đồ request từ trình duyệt qua edge đến hai origin; gắn nhãn client TLS, origin TLS và nơi phát sinh chi phí.

**Câu hỏi thiết kế:** Vì sao không trỏ **static.example.com** trực tiếp vào **app.example.com** làm origin, và vì sao không dùng một bucket public chứa cả ảnh công khai lẫn hóa đơn riêng tư?

### Phần B — Triển khai OSS origin

1. Tạo bucket private trong region được cho phép, tải **images/demo-v1.webp** và gán Content-Type **image/webp**.
2. Thêm accelerated domain trong CDN và chọn **OSS Domain**, đúng public endpoint của bucket.
3. Cấu hình **Default Origin Host** đúng bucket endpoint.
4. Bật **private OSS origin fetch**, xác nhận quyền qua STS/role theo tài liệu sản phẩm.
5. Cấu hình cache TTL cho thư mục ảnh và giới hạn truy cập client phù hợp nhu cầu public/không public.
6. Cập nhật CNAME của accelerated domain và xác minh DNS.
7. Kiểm tra URL OSS trực tiếp không có chữ ký bị từ chối; URL CDN trả nội dung đúng.
8. Tải **demo-v2.webp** (tên mới), kiểm tra nội dung mới phân phối mà không cần xóa cache v1.

**Bằng chứng cần lưu:** bucket ID/tên, endpoint origin, accelerated domain, CNAME, rule cache, trạng thái quyền private fetch, HTTP headers và screenshot/log metric theo tiêu chuẩn của lớp. Không đính kèm secret hoặc token nhạy cảm.

### Phần C — Triển khai application origin

1. Chuẩn bị một ứng dụng có hai endpoint:
   - **/api/products/public**: trả danh sách sản phẩm giống nhau cho mọi client trong dữ liệu thử nghiệm.
   - **/api/cart**: trả dữ liệu theo phiên và kèm **Cache-Control: private, no-store**.
2. Đặt ứng dụng sau ALB public hoặc dùng domain Function Compute được CDN hỗ trợ nếu có.
3. Tạo accelerated domain thử nghiệm theo sản phẩm phù hợp với traffic động. Nếu dùng CDN cho luồng minh họa, không ép cache giỏ hàng; với kiến trúc động thực tế, đánh giá ESA.
4. Chọn origin **Site Domain** của ALB hoặc origin type phù hợp; cấu hình HTTPS, Origin Host và Origin SNI đúng.
5. Xác nhận /api/cart giữa hai phiên thử nghiệm không bao giờ trả dữ liệu chéo.
6. Kiểm tra log tại ứng dụng và ALB để chứng minh request đã đi qua edge và tới đúng backend.

**Ví dụ phản hồi của ứng dụng:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Vary: Authorization, Cookie

{"items":[{"sku":"SKU-001","qty":1}]}
~~~

Trong triển khai thật, endpoint còn phải xác thực phiên/token tại application và không sử dụng JSON ví dụ làm dữ liệu tài khoản thực.

### Phần D — Kiểm thử lỗi có kiểm soát

| Thao tác trong sandbox | Dự đoán | Bằng chứng cần xác minh |
|---|---|---|
| Đặt sai Origin Host cho OSS | 403/404 tùy tình huống | Status, log OSS, Host khi origin fetch |
| Tắt private bucket fetch | CDN MISS có thể trả 403 | Quyền OSS không còn đủ |
| Chỉ cho origin HTTP nhưng ép CDN HTTPS origin | TLS error/502 | Thử direct HTTPS và origin policy |
| Đặt TTL dài cho ảnh cùng key rồi overwrite | POP có thể tiếp tục trả bản cũ | X-Cache, ETag và thời điểm refresh |
| Đặt Origin SNI sai tên site trên ALB | Lỗi certificate hoặc virtual host | curl TLS, ALB logs |
| Bật shared caching cho /api/cart | Có nguy cơ lộ response liên phiên | Dừng thử nghiệm, sửa policy ngay |

Không cố ý gây lỗi bảo mật hoặc gián đoạn trên domain production. Sau mỗi thí nghiệm, khôi phục cấu hình hợp lệ, ghi rõ triệu chứng thay đổi và xác nhận hệ thống bình thường.

### Phần E — Đối soát chi phí và thu hồi

1. Từ log và dashboard, tổng hợp request, HIT/MISS, bytes từ edge và bytes origin fetch.
2. So sánh nguồn chi phí **CDN outbound**, **OSS back-to-origin**, **OSS storage/request**, **ALB/ECS** và log theo mô hình đã chọn.
3. Kiểm tra CDN domain thử nghiệm còn được ứng dụng tham chiếu không.
4. Gỡ CNAME hoặc chuyển DNS về điểm đích thay thế có chủ đích; không xóa origin khi client vẫn phụ thuộc.
5. Tắt accelerated domain và các rule/tính năng liên quan theo quy trình; gỡ quyền private OSS fetch nếu không còn được dùng.
6. Chỉ xóa bucket và object lab sau khi xác minh dữ liệu không cần giữ và không có domain/ứng dụng khác sử dụng.
7. Thu hồi ALB/ECS và tài nguyên phụ trợ **thuộc lab** theo thứ tự phụ thuộc; kiểm tra hóa đơn còn phát sinh.

### Tiêu chí hoàn thành

- Giải thích được vì sao **origin address**, **Host** và **SNI** là ba cấu hình liên quan nhưng khác nhau.
- Chọn đúng origin cho ảnh tĩnh và API cá nhân hóa.
- Giữ bucket private mà CDN vẫn đọc được với quyền được cấp.
- Không dùng cache shared cho /api/cart.
- Đọc được ít nhất một request HIT/MISS hoặc chứng minh điều kiện khiến CDN không cache.
- Có sơ đồ luồng, log xác minh, dự toán phí và quy trình thu hồi phù hợp.

## 17. Bài toán lựa chọn kiến trúc

**Bài toán 1: Tải 20 triệu ảnh sản phẩm mỗi tháng.** Ảnh có tên chứa hash, thay đổi khi sản phẩm cập nhật. Lựa chọn hợp lý thường là **OSS + CDN**, TTL dài, upload object mới khi đổi phiên bản. Theo dõi byte hit ratio, phí CDN và origin fetch. Nếu ảnh cần xử lý kích thước, cân nhắc tạo variant trước hoặc dùng dịch vụ xử lý ảnh được hỗ trợ.

**Bài toán 2: API lịch sử giao dịch.** Response phụ thuộc danh tính và trạng thái database. Nên đặt sau app origin với xác thực, HTTPS và **no-store**; ESA phù hợp nếu cần bảo mật/tăng tốc dynamic. Không ép CDN cache chung vì có thể làm lộ dữ liệu nhạy cảm.

**Bài toán 3: Hai OSS bucket dự phòng.** Chọn primary/secondary origin có priority khác nhau, kiểm tra quyền, Host và object synchronization cho cả hai. Không kỳ vọng tự động failover cho mọi lỗi HTTP hoặc lấy object từ secondary khi primary trả 404 nếu tài liệu tính năng không bảo đảm.

**Bài toán 4: Một domain vừa phục vụ SPA vừa phục vụ API.** Có thể chọn rule path **/assets/** tới OSS và **/api/** tới app, nhưng phải quản lý conditional origin, Origin Host, cache policy và fallback. Hai domain riêng thường giảm độ phức tạp của quyền và debug.

**Bài toán 5: Người dùng muốn upload video dung lượng lớn qua CDN.** CDN chủ yếu tối ưu **đọc và cache static**; upload có đặc tính khác. Nên xem OSS upload trực tiếp bằng credential có thời hạn hoặc **OSS Transfer Acceleration** theo nhu cầu đường truyền và region. Không cho frontend dùng AccessKey dài hạn.

## 18. Câu hỏi tự đánh giá

1. Origin là gì? Cache HIT và MISS khác nhau thế nào?
2. Tại sao không được dùng accelerated domain hoặc CDN CNAME làm origin address?
3. OSS origin khác application origin ở dữ liệu, khả năng scale và cache?
4. Vì sao phải chọn **OSS Domain** và public OSS endpoint thay vì Site Domain/internal endpoint?
5. Bucket private có thể làm origin cho CDN không? Điều kiện xác thực là gì?
6. Vì sao nội dung tại CDN vẫn có thể công khai dù OSS bucket có ACL private?
7. Origin Host và Origin SNI có vai trò khác nhau như thế nào?
8. Tại sao HTTPS giữa client và CDN không bảo đảm HTTPS từ CDN tới origin?
9. Khi CDN trả 502 cho application HTTPS, cần kiểm tra những gì?
10. Các rule TTL trên CDN, Cache-Control tại origin và browser cache ảnh hưởng nhau thế nào?
11. Vì sao nên đặt hash trong tên file JS/CSS? Khi nào cần purge?
12. Nếu cùng origin có API sản phẩm public và giỏ hàng cá nhân, thiết kế cache thế nào?
13. CDN có thể dùng private IP ECS làm origin IP thông thường không?
14. Primary/secondary origin có luôn tự chuyển khi primary trả HTTP 404 không?
15. Tại sao thay OSS origin mà không sửa Origin Host có thể trả 403?
16. Nêu ít nhất ba khoản chi phí khi phục vụ OSS qua CDN.
17. Khi cache hit ratio cao nhưng khách gặp 500 tại API, cần điều tra lớp nào?
18. Phải làm gì trước khi xóa bucket cũ sau khi chuyển origin?

**Gợi ý đáp án:** (1) nguồn cung cấp dữ liệu khi fetch; HIT không cần lấy body origin còn MISS cần tải/xác minh; (2) tránh vòng lặp; (3) object tĩnh so với response có logic, lưu cache khác nhau; (4) đúng cách xử lý OSS, Host và phân loại phí; (5) có, bằng private OSS origin fetch và quyền STS/role; (6) quyền tại edge khác quyền trực tiếp ở OSS; (7) Host là HTTP, SNI là TLS; (8) hai kết nối độc lập; (9) protocol, port, Host, SNI, certificate, origin health; (10) kiểm tra rule ưu tiên/no-cache và thực tế cache tại từng lớp; (11) URL version mới tránh stale, purge nếu giữ key cũ; (12) chỉ cân nhắc cache public, không cache shared giỏ hàng; (13) không đối với IP origin CDN thông thường; (14) không được mặc định; (15) OSS nhận diện bucket/chữ ký theo Host; (16) CDN egress, OSS fetch, OSS storage/requests, HTTPS request; (17) app/ALB/DB và đường proxy; (18) kiểm tra dữ liệu, traffic, rollback, quyền và phụ thuộc.

## 19. Tài liệu Alibaba Cloud tham khảo

Nguồn dưới đây là tài liệu sản phẩm chính thức, hữu ích để xác minh giao diện Console, giá/giới hạn và hành vi origin fetch. Nội dung có thể thay đổi theo phiên bản sản phẩm hoặc region; hãy kiểm tra lại tại thời điểm triển khai.

- [What is Alibaba Cloud CDN?](https://www.alibabacloud.com/help/en/cdn/product-overview/what-is-alibaba-cloud-cdn): phạm vi CDN, phân phối static và so sánh với ESA/DCDN.
- [Quick access to Alibaba Cloud CDN](https://www.alibabacloud.com/help/en/cdn/getting-started/quick-access-to-alibaba-cloud-cdn): thêm accelerated domain, xác minh sở hữu và cấu hình origin.
- [Configure an origin](https://www.alibabacloud.com/help/en/cdn/user-guide/configure-an-origin-server): kiểu OSS Domain, IP, Site Domain, Function Compute Domain; priority, weight, port, nguồn gốc billing.
- [Configure the default origin Host](https://www.alibabacloud.com/help/en/cdn/user-guide/configure-the-default-origin-host): HTTP Host trong request về origin, ví dụ OSS và virtual host.
- [Configure origin SNI](https://www.alibabacloud.com/help/en/cdn/user-guide/configure-sni): TLS SNI khi origin có nhiều HTTPS site.
- [Configure the origin protocol policy](https://www.alibabacloud.com/help/en/cdn/user-guide/configure-the-origin-protocol-policy): HTTP, HTTPS, Follow và cổng origin.
- [Configure origin fetch from a private OSS bucket](https://www.alibabacloud.com/help/en/cdn/user-guide/grant-alibaba-cloud-cdn-access-permissions-on-private-oss-buckets): quyền CDN, STS, bucket policy và các rủi ro cache.
- [Accelerate OSS resources with CDN](https://www.alibabacloud.com/help/en/cdn/use-cases/accelerate-the-retrieval-of-resources-from-an-oss-bucket-in-the-alibaba-cloud-cdn-console): thiết lập bucket, CDN, CNAME và giám sát.
- [Configure a conditional origin](https://www.alibabacloud.com/help/en/cdn/user-guide/configure-a-conditional-origin): rule-based origin, Host của nhiều OSS bucket và ảnh hưởng tới failover.
- [Configure CDN cache expiration time](https://www.alibabacloud.com/help/en/cdn/user-guide/configure-the-cdn-cache-expiration-time): TTL, header, ưu tiên rule, kiểm tra X-Cache.
- [Origin fetch troubleshooting](https://www.alibabacloud.com/help/en/cdn/user-guide/back-to-origin-troubleshooting): lỗi 403/404/502/504, redirect loop và Range.
- [Billing of OSS content acceleration](https://www.alibabacloud.com/help/en/cdn/product-overview/billing-of-oss-content-acceleration): phân biệt phí client traffic, origin fetch và OSS.
- [OSS access and network overview](https://www.alibabacloud.com/help/en/oss/user-guide/access-and-network-overview): endpoint OSS, custom domain, CDN và Transfer Acceleration.

Origin là một quyết định kiến trúc quan trọng: **OSS** phù hợp lưu object tĩnh có thể cache, còn **dịch vụ ứng dụng** phục vụ dữ liệu và logic phụ thuộc request. Chọn đúng nguồn, cấu hình đúng Host/SNI/TLS, bảo vệ quyền, đo cache và giám sát origin fetch sẽ giúp ứng dụng có trải nghiệm tốt mà vẫn kiểm soát được độ chính xác dữ liệu, bảo mật và chi phí.
