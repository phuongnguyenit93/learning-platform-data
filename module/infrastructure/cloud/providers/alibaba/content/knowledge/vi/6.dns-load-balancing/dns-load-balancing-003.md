# TTL, cache DNS và kế hoạch chuyển đổi tên miền trên Alibaba Cloud

## 1. Bối cảnh: đổi DNS nhưng người dùng vẫn đến hệ thống cũ

Đội vận hành một ứng dụng thương mại điện tử trên Alibaba Cloud. Hiện tại `www.example.com` trỏ tới Application Load Balancer (ALB) cũ; doanh nghiệp đã tạo ALB mới cùng nhóm ECS/ACK backend ở hai Availability Zone và cần chuyển lưu lượng mà không làm gián đoạn đơn hàng. Người quản trị sửa DNS record, thấy máy của mình truy cập ALB mới, nhưng một số khách hàng tiếp tục đến ALB cũ. Đây là hiện tượng bình thường khi các tầng DNS cache giữ câu trả lời trước đó trong suốt thời hạn hợp lệ.

Trong chương **DNS và cân bằng tải** của module **CLOUD_PROVIDERS_ALIBABA**, bài này giải thích cách **Time to Live (TTL)** và các bộ nhớ đệm DNS ảnh hưởng tới quá trình đổi địa chỉ; cách chuẩn bị, thực hiện, quan sát và quay lui một đợt **DNS cutover** an toàn; đồng thời phân biệt đổi đích của cùng hostname với đổi tên miền và đổi nhà cung cấp DNS.

Sau bài học, người học có thể:

- Giải thích TTL của record, cache ở recursive resolver và client, positive/negative caching và DNS delegation.
- Phân biệt thay đổi DNS record tại authoritative DNS với thời điểm từng nhóm người dùng thực sự nhìn thấy câu trả lời mới.
- Chọn TTL khả thi theo phiên bản **Alibaba Cloud DNS Public Zone**, mô tả lịch giảm TTL trước khi cutover.
- Thiết kế việc chuyển `A/AAAA/CNAME` từ ứng dụng/ALB cũ sang ALB mới, chuẩn bị HTTPS, backend, dữ liệu và phiên kết nối.
- Kiểm chứng DNS từ authoritative name server và nhiều recursive resolver, xác định lỗi cache, record, HTTPS hay ứng dụng.
- Viết runbook cutover, rollback, kiểm soát thời gian giữ hệ thống cũ và kế hoạch khôi phục khi lỗi xảy ra.

## 2. DNS phân giải tên miền qua những thành phần nào?

Khi người dùng mở `https://www.example.com`, máy khách không nhất thiết hỏi trực tiếp máy chủ DNS có thẩm quyền của domain. Quá trình thường đi qua nhiều lớp:

```text
Browser / ứng dụng
      |
      v
Cache ứng dụng, hệ điều hành hoặc runtime (nếu có)
      |
      v
Recursive DNS resolver của ISP / doanh nghiệp / DNS công cộng
      |
      +-- Có record trong cache, TTL còn hiệu lực -> trả lời từ cache
      |
      +-- Cache miss / TTL hết hạn
                 |
                 v
          DNS root / TLD / authoritative nameserver
                 |
                 v
           Authoritative DNS (ví dụ Alibaba Cloud DNS)
                 |
                 v
              Trả record + TTL
```

DNS authoritative quản lý câu trả lời của zone; recursive resolver hỏi thay cho client và lưu câu trả lời theo chính sách cache; client hoặc ứng dụng có thể tiếp tục lưu địa chỉ sau khi resolver đã cập nhật. Do đó một lần sửa record tại authoritative **không phát lệnh xóa cache trên toàn Internet**.

| Thành phần | Vai trò | Điểm cần nhớ khi cutover |
| --- | --- | --- |
| Registrar/registry và delegation NS | Chỉ định authoritative nameserver cho domain | Thay nhà cung cấp DNS là thay đổi delegation, khác với sửa A/CNAME |
| Authoritative DNS | Trả record của zone theo cấu hình đang có | Có thể nhìn thấy bản ghi mới ngay trong khi resolver vẫn cache bản cũ |
| Recursive resolver | Cache câu trả lời theo TTL và chính sách riêng | Resolver khác nhau có thể trả kết quả khác nhau trong giai đoạn chuyển đổi |
| Cache OS/browser/runtime | Tránh phân giải DNS lại liên tục | Có thể giữ kết quả hoặc kết nối lâu hơn TTL ở authoritative |
| Load Balancer / ứng dụng | Nhận request HTTP(S) từ IP/hostname đã phân giải | DNS đổi đích không đảm bảo TLS, listener hay backend đang khỏe |

**Ví dụ:** recursive resolver đã lấy `www.example.com CNAME alb-old.example.net` với TTL 3.600 giây lúc 09:55. Đến 10:00 người quản trị đổi record sang `alb-new.example.net`. Resolver đó có thể trả CNAME cũ cho đến khoảng 10:55, dù authoritative đã trả giá trị mới. Thời điểm thay đổi thực tế ở các resolver khác nhau nên lượng traffic thường chuyển **dần dần**, không đồng loạt.

## 3. TTL là gì và ảnh hưởng chính xác đến điều gì?

TTL là thời gian (giây) một bản ghi DNS được phép tồn tại trong cache. Khi câu trả lời được lưu ở recursive resolver, TTL thông thường đếm ngược; nếu có truy vấn lặp lại trong khoảng đó, resolver có thể trả dữ liệu cũ mà không hỏi authoritative.

| TTL | Diễn giải gần đúng | Tình huống phù hợp |
| --- | --- | --- |
| 60 giây | Cache ngắn, thuận tiện chuyển đổi nhanh hơn ở resolver tuân thủ | Cutover/traffic steering khi phiên bản dịch vụ cho phép |
| 300 giây | 5 phút | Cần cập nhật tương đối nhanh; không phải edition nào cũng hỗ trợ |
| 600 giây | 10 phút | Mức tối thiểu của một số edition Alibaba Cloud DNS Public Zone |
| 3.600 giây | 1 giờ | Endpoint ít thay đổi, muốn cân bằng cache và linh hoạt |
| 86.400 giây | 24 giờ | Record ổn định, ít cần đổi nhanh |

Đây là thời gian cache **theo thiết kế**, không phải SLA đảm bảo mọi người dùng sẽ đổi đích đúng sau từng ấy giây. Một số ISP/recursive resolver có thể áp dụng chính sách TTL riêng; client cũng có cache, connection pool hoặc session đang hoạt động.

### 3.1. Giới hạn TTL của Alibaba Cloud DNS Public Zone

Theo tài liệu Alibaba Cloud DNS **Configure TTL** được cập nhật ngày 18/09/2026:

| Phiên bản Public Zone | TTL tối thiểu | TTL tối đa |
| --- | ---: | ---: |
| Free | 600 giây | 86.400 giây |
| Personal | 600 giây | 86.400 giây |
| Enterprise Ultimate/Premium | 1 giây | 86.400 giây |

Cần đối chiếu phiên bản thực tế và thông tin mới nhất trong console/tài liệu trước khi lập kế hoạch. Không đặt TTL 60 giây trong runbook nếu zone đang dùng bản Free chỉ cho tối thiểu 600 giây. TTL quá thấp lâu dài cũng có thể làm tăng số lần resolver hỏi authoritative, giảm hiệu quả cache và ảnh hưởng chi phí/phân tích DNS tùy sản phẩm.

### 3.2. Vì sao phải giảm TTL từ trước?

Giả sử TTL hiện tại là 3.600 giây, mục tiêu là giảm xuống 600 giây để cutover:

```text
09:00  Authoritative: CNAME old-alb, TTL=3600s
09:50  Resolver R1 lấy bản ghi cũ, cache đến khoảng 10:50
10:00  Operator giảm TTL từ 3600s xuống 600s
10:10  Resolver R2 lấy bản ghi old-alb với TTL=600s
10:15  Operator chuyển CNAME sang new-alb
10:20  R2 có thể thấy new-alb; R1 vẫn còn old-alb
10:50  R1 hết cache cũ, lúc truy vấn lại sẽ nhận CNAME mới
```

**Giảm TTL không thay đổi thời hạn của câu trả lời đã được cache trước đó.** Với TTL gốc 3.600 giây, nên giảm TTL rồi chờ tối thiểu một chu kỳ TTL gốc trước khi cutover; đồng thời dự phòng thêm cho cache không tuân thủ và lớp client. Nếu TTL gốc là 24 giờ, thao tác giảm TTL vài phút trước cutover **không** rút ngắn thời gian các resolver đang giữ record cũ.

Sau khi hệ thống mới ổn định, có thể nâng TTL trở lại mức phù hợp với nhu cầu vận hành. Với record liên quan đến failover DNS, cân nhắc không nâng quá cao vì DNS cache có thể tiếp tục trỏ tới endpoint lỗi sau khi chính sách failover đã thay đổi.

### 3.3. TTL không đồng nghĩa thời gian truyền thay đổi toàn Internet

Thường có hai khái niệm bị trộn:

- **Thay đổi bản ghi authoritative:** hệ thống DNS có thẩm quyền bắt đầu trả lời theo cấu hình mới.
- **Cache convergence:** các recursive resolver và client dần ngừng dùng kết quả cũ.

Hai việc này xảy ra ở các thời điểm khác nhau. Một tỷ lệ người dùng vẫn đến endpoint cũ sau cutover là **có thể dự đoán**; phải giữ endpoint cũ hoạt động trong giai đoạn chuyển tiếp, quan sát request thực tế và đặt tiêu chí thu hồi dựa trên bằng chứng.

## 4. Những loại cache thường làm kế hoạch thất bại

### 4.1. Positive caching: lưu bản ghi đã phân giải thành công

Một recursive resolver có thể cache record `A`, `AAAA`, `CNAME` hoặc các record khác theo TTL tương ứng. Khi `www.example.com` là CNAME đến hostname ALB, có thể xuất hiện **nhiều TTL trong một chuỗi truy vấn**:

```text
www.example.com    CNAME  alb-new.example.net   (TTL riêng)
alb-new.example.net  A    203.0.113.20         (TTL riêng)
```

Đổi CNAME của `www` phụ thuộc cache của record CNAME; thay đổi địa chỉ ở đích CNAME phụ thuộc các record của tên đích và cơ chế ALB. Vì vậy không suy ra toàn bộ chuỗi phân giải chỉ có một TTL.

### 4.2. Negative caching: cache câu trả lời không tồn tại

Nếu client hỏi `api-new.example.com` trước khi record được tạo và nhận `NXDOMAIN` hoặc kết quả không có loại record cần hỏi, resolver có thể cache **kết quả âm** theo thông tin SOA và chính sách DNS. Khi thêm record sau đó, một số resolver vẫn có thể trả thất bại cho đến khi negative cache hết hạn.

Ví dụ: đội kiểm thử cho ứng dụng gọi tên mới trước khi tên được xuất bản, sau đó tạo record rồi kết luận DNS lỗi vì vẫn thấy `NXDOMAIN`. Cần phân biệt: authoritative đã có record chưa, resolver đang giữ negative cache hay ứng dụng đang lưu kết quả thất bại?

Biện pháp là **tạo record trước khi cho client hoặc health check bắt đầu hỏi**, kiểm tra trực tiếp authoritative, và dự phòng thời gian cho negative caching nếu trước đó đã có truy vấn thất bại.

### 4.3. Cache ở browser, OS, container và ứng dụng

Một số runtime giữ địa chỉ phân giải trong process, dùng connection pool hoặc tái sử dụng kết nối HTTP keep-alive. TTL DNS không bắt một kết nối TCP/TLS đang hoạt động phải ngắt để phân giải lại.

Trường hợp cần chú ý:

- Java, proxy, HTTP client và ứng dụng có bộ nhớ đệm DNS hoặc TTL nội bộ.
- Mobile app lưu IP/hostname, dùng connection pool dài hạn hoặc đang ngoại tuyến.
- DNS caching proxy trong mạng doanh nghiệp/Kubernetes; quy tắc cache có thể khác resolver Internet.
- Nhà mạng dùng resolver có minimum TTL hoặc cơ chế phục vụ stale answers khi upstream lỗi.

Do đó, đổi DNS cần phối hợp với **connection draining**, cấu hình timeout hợp lý và khả năng cả backend cũ/mới phục vụ trong giai đoạn song song.

### 4.4. Cache khi đổi nameserver

Nếu chuyển nhà cung cấp authoritative DNS, còn có cache của **NS delegation tại parent zone** và những dữ liệu như **DS của DNSSEC**. Giảm TTL của record `A` không tự thay TTL delegation hay sửa vấn đề ký DNSSEC. Đây là một kiểu migration riêng, sẽ có checklist ở mục 10.

## 5. Record nào cần chuyển khi ứng dụng chạy qua Alibaba Cloud ALB?

Các ứng dụng trên Alibaba Cloud thường có luồng:

```mermaid
flowchart LR
    U["Client HTTPS"] --> R["Recursive DNS"]
    R --> D["Alibaba Cloud DNS Public Zone"]
    D -->|CNAME| L["ALB DNS name"]
    U -->|HTTPS sau phân giải| ALB["ALB: listener + TLS"]
    L -. "Đích DNS" .-> ALB
    ALB --> ECS["ECS / ACK backend"]
    ECS --> DB["RDS / dữ liệu ứng dụng"]
```

Sơ đồ biểu diễn mối quan hệ tên miền và đường request, không có nghĩa tất cả request DNS đều tới authoritative; phần lớn có thể được phục vụ từ cache. Với một website đi qua ALB, Alibaba Cloud khuyến nghị **trỏ CNAME của hostname do doanh nghiệp sở hữu tới DNS name của ALB**. Tránh hardcode một IP/VIP/EIP cụ thể của ALB vào record `A` chỉ để chuyển nhanh, vì tập địa chỉ có thể thay đổi theo AZ và trạng thái dịch vụ.

| Record | Vai trò | Lưu ý cutover |
| --- | --- | --- |
| `A` | Hostname ánh xạ đến IPv4 | Dùng khi đích là IPv4 cố định phù hợp và được vận hành như vậy |
| `AAAA` | Hostname ánh xạ đến IPv6 | Nếu có IPv6, phải chuyển cả kênh truy cập này có chủ đích |
| `CNAME` | Hostname là alias của hostname khác | Phù hợp cho `www` trỏ tới DNS name của ALB; không ghi `https://` hoặc path |
| `NS` | Chỉ định authoritative nameserver | Thay đổi khi đổi hệ thống DNS có thẩm quyền, khác với chuyển ALB |
| `SOA` | Metadata zone, liên quan đến hành vi negative caching | Xem xét khi di chuyển zone hoặc tạo tên mới |
| `TXT` | Xác minh quyền sở hữu, SPF/DKIM và nhiều mục đích khác | Không vô tình bỏ sót khi chuyển nhà cung cấp DNS |
| `MX` | Đường đi thư điện tử | Phải bảo toàn khi mục tiêu chỉ là chuyển website |
| `CAA` | Giới hạn CA có thể cấp chứng chỉ | Kiểm tra trước khi cấp/chuyển chứng chỉ HTTPS |

Theo quy tắc DNS chuẩn, một tên có `CNAME` thông thường không thể đồng thời có các record khác ở cùng owner name. Điều này đặc biệt cần chú ý tại **zone apex** như `example.com`, nơi phải có SOA/NS. Với apex, chọn giải pháp record/alias được nhà cung cấp hỗ trợ hoặc redirect từ apex sang `www`, thay vì cố tạo CNAME không hợp lệ. Khả năng hỗ trợ ALIAS/flattening là phụ thuộc dịch vụ, không được tự giả định.

## 6. TTL và cân bằng tải: DNS khác Load Balancer

**DNS-based distribution:** authoritative có thể trả một hoặc nhiều địa chỉ/alias, đôi khi theo trọng số, vị trí hay chính sách. Resolver sẽ cache kết quả nên không nhất thiết truy vấn authoritative trên từng HTTP request.

**ALB-based distribution:** sau khi client đến ALB, load balancer chọn backend dựa trên listener/routing rule, health check và cấu hình backend. Cơ chế này vận hành ở tầng request hoặc kết nối; không cần chờ client phân giải DNS lại khi một backend ECS bị lỗi.

| Vấn đề | Dùng DNS record trực tiếp | Dùng ALB hoặc GTM theo vai trò riêng |
| --- | --- | --- |
| Một backend ECS chết | DNS A record tĩnh có thể còn trả IP lỗi cho đến khi được cập nhật/cache hết hạn | ALB health check có thể ngừng gửi traffic đến backend lỗi theo cấu hình |
| Thay backend trong một Region | Cần cập nhật record nếu trỏ thẳng IP | Giữ CNAME trỏ ALB; thay backend của ALB, ít tác động tới DNS public |
| Chuyển sang Region dự phòng | Có thể đổi record thủ công, bị ảnh hưởng bởi TTL | Global Traffic Manager (GTM) hỗ trợ chính sách và health check DNS failover, vẫn chịu ảnh hưởng TTL |
| Traffic canary 5% | DNS weight chỉ tác động xác suất câu trả lời DNS, không bảo đảm 5% HTTP requests | ALB routing/weighted forwarding khi tính năng hỗ trợ thường thích hợp hơn cho canary theo request |
| Rollback | Resolver có thể tiếp tục giữ địa chỉ đích trước đó | Rollback backend/routing của ALB có thể ít phụ thuộc cache DNS nếu DNS name không đổi |

Alibaba Cloud DNS có **weighted record values** cho một số loại record, nhưng trọng số phản ánh cách trả lời truy vấn DNS và không đảm bảo đúng tỷ lệ session hay request từ người dùng. Một recursive resolver lớn có thể đại diện cho rất nhiều người dùng. Cần kiểm tra loại record, edition và cơ chế weight được hỗ trợ trước khi áp dụng.

**Global Traffic Manager (GTM)** dùng health check và chính sách điều phối theo tên miền để định tuyến tới điểm đến khỏe. GTM không thể cam kết mọi resolver trên Internet đồng loạt chuyển đích sau khi một probe báo lỗi; TTL và cache bên ngoài vẫn tồn tại. Nếu cần phục hồi theo yêu cầu RTO nghiêm ngặt, đánh giá các phương án ở cả tầng ứng dụng, cân bằng tải, dữ liệu và DNS.

## 7. Phân biệt ba kiểu chuyển đổi tên miền

| Kiểu chuyển đổi | Việc thay đổi | Rủi ro trọng tâm |
| --- | --- | --- |
| **Đổi đích của hostname hiện có** | `www.example.com` từ ALB cũ sang ALB mới | Positive caching, kết nối tồn tại, HTTPS và dữ liệu hai hệ thống |
| **Đổi authoritative DNS provider** | Registrar/registry thay delegation NS của `example.com` | Zone chưa đồng bộ, NS/DS/DNSSEC cache, mất MX/TXT/CAA, registrar và propagation |
| **Đổi hostname/domain của ứng dụng** | `old.example.com` hoặc `old-brand.com` sang `new-brand.com` | URL, redirect 301/302, cookie, OAuth callback, email, API clients, SEO và chứng chỉ |

Ba kiểu có thể xảy ra cùng lúc, nhưng sẽ khó chẩn đoán và rollback hơn. Nên tách từng đợt nếu có thể. Trong các mục tiếp theo, runbook chính tập trung vào **đổi đích `www.example.com` từ ALB cũ sang ALB mới trong khi giữ nguyên hostname và DNS provider**.

## 8. Kịch bản xuyên suốt: ALB cũ sang ALB mới

### 8.1. Đầu vào và điều kiện

Giả sử `www.example.com` hiện có record:

```dns
; Trạng thái trước chuyển đổi - tên minh họa, không phải bản ghi thật
www.example.com.  3600  IN  CNAME  alb-old.example.net.
```

ALB mới đã tạo, có hostname minh họa `alb-new.example.net`, certificate HTTPS hợp lệ cho `www.example.com`, listener 443 và các backend `orders-api` đang khỏe. Hệ thống đọc/ghi dữ liệu từ RDS/OSS theo một thiết kế nhất quán; cần xác định rõ backend cũ và mới có thể cùng ghi dữ liệu an toàn không.

**Tiêu chí chấp nhận:**

- Người dùng truy cập `https://www.example.com` và nhận nội dung đúng, certificate hợp lệ, không bị lỗi redirect/cookie.
- Số lỗi 5xx, request timeout, latency, lỗi đăng nhập và lỗi đơn hàng không vượt ngưỡng đã phê duyệt.
- ALB cũ còn hoạt động trong thời gian chuyển tiếp, đủ sức xử lý người dùng đến qua cache cũ.
- Có quyền thay DNS, quyền khôi phục record, quyền ALB và người chịu trách nhiệm quyết định go/no-go.
- Có đồng hồ thống nhất, nhật ký thay đổi, dashboard và đầu mối liên lạc giữa DNS, ứng dụng và database.

### 8.2. Lịch cutover mẫu

Giả sử TTL ban đầu 3.600 giây và edition cho phép TTL 600 giây. Đây là **lịch tương đối minh họa**; phải thay bằng thời gian thật theo công tác triển khai.

| Mốc | Hành động | Bằng chứng cần lưu |
| --- | --- | --- |
| T−2 ngày | Chốt inventory record, cấu hình ALB mới, HTTPS, DB và dashboard; thử từ mạng lab | Biên bản kiểm tra backend mới, owner và kế hoạch rollback |
| T−90 phút | Giảm TTL `www CNAME` từ 3.600 xuống 600 giây | Authoritative trả record cũ với TTL mới |
| T−30 phút | Đã chờ hơn 3.600 giây từ lúc giảm TTL; kiểm tra nhiều resolver; xác nhận health check | Record cũ ở các resolver mới có TTL gần 600 giây; không lỗi chức năng |
| T−10 phút | Đóng băng thay đổi hạ tầng không liên quan; xác nhận người quyết định | Dashboard, token và quyền DNS/ALB sẵn sàng |
| T0 | Đổi `www CNAME` sang `alb-new.example.net`, giữ TTL 600 giây | Authoritative trả record mới, lưu thời điểm |
| T+10/20/40 phút | Quan sát DNS của nhiều resolver và request logs ở cả hai ALB | Lượng traffic chuyển dần, lỗi/latency trong ngưỡng |
| T+60 phút trở lên | Đánh giá trạng thái của client còn cache cũ, kết nối dài hạn và metric nghiệp vụ | Quyết định tiếp tục, rollback hoặc kéo dài chuyển tiếp |
| Sau thời gian giữ cũ đã phê duyệt | Nếu ổn định, nâng TTL phù hợp, giảm tải và tháo bỏ hệ thống cũ có kiểm soát | Biên bản kết thúc, bằng chứng không còn dependency |

**Vì sao T−90 phút?** TTL cũ 60 phút nên giảm trước T0 90 phút để có khoảng chờ hơn một TTL gốc và thêm biên kiểm tra. Đây không phải công thức chung cho mọi ISP/cache. Nếu TTL cũ là 24 giờ, lịch phải bắt đầu sớm hơn; nếu còn cache dài trong ứng dụng, phải tăng thời gian duy trì song song.

### 8.3. Luồng chuyển đổi

```mermaid
flowchart TD
    A["Chuẩn bị ALB mới, TLS, backend, dữ liệu"] --> B["Giảm TTL trước ít nhất một TTL cũ"]
    B --> C{"Preflight và health check đạt?"}
    C -->|Không| X["Hoãn thay DNS, sửa lỗi"]
    C -->|Có| D["Đổi CNAME authoritative sang ALB mới"]
    D --> E["Theo dõi resolver + traffic hai ALB + nghiệp vụ"]
    E --> F{"Vượt ngưỡng lỗi?"}
    F -->|Có| R["Rollback CNAME, giữ cả hai ALB hoạt động"]
    F -->|Không| G["Giữ song song đến khi cache cũ giảm"]
    G --> H["Xác nhận ổn định, tăng TTL và dọn hệ thống cũ"]
```

DNS cutover không nên đồng thời là lúc nâng cấp database schema không tương thích. Nếu hai ứng dụng cũ/mới dùng cùng dữ liệu, phải tính đến request ghi song song, schema migration backward-compatible, session và idempotency. Một rollback DNS không đảo ngược các thay đổi dữ liệu đã xảy ra.

## 9. Runbook triển khai theo từng giai đoạn

### Giai đoạn A — Khảo sát hiện trạng

Thu thập toàn bộ record liên quan đến hostname: `A`, `AAAA`, `CNAME`, TTL hiện tại, tên zone, authoritative NS, policy nguồn truy vấn nếu dùng intelligent DNS, GTM, WAF/CDN và DNSSEC nếu có. Ghi nhận bất kỳ endpoint hardcode ở ứng dụng, mobile client, cronjob hay đối tác tích hợp.

Kiểm tra kiến trúc ứng dụng: request có đến qua CDN/WAF/ALB không; ALB có listener 80/443 và redirect HTTPS đúng không; RDS/OSS/KMS/Redis có quyền và kết nối từ backend mới không; certificate có SAN chứa đúng domain không; health check có kiểm tra nghiệp vụ quan trọng không.

### Giai đoạn B — Chuẩn bị endpoint mới

1. Tạo listener/routing/backend của ALB mới, xác nhận target healthy ở các AZ mong muốn.
2. Gắn chứng chỉ TLS hợp lệ cho hostname mà client truy cập, kiểm tra SNI/Host, protocol và cipher phù hợp.
3. Kiểm tra authentication/session/cookie, CORS, redirect URL, OAuth callback, WAF/CDN nếu có.
4. Xác nhận dữ liệu và secret: kết nối RDS, quyền OSS, môi trường, đồng bộ dữ liệu hoặc khả năng chạy hai phiên bản song song.
5. Đặt dashboard cho request rate, 4xx/5xx, p95/p99 latency, timeout, health checks, kết nối DB, số đơn hàng và các chỉ số lỗi liên quan.
6. Đặt ngưỡng rollback cụ thể do nhóm vận hành phê duyệt, ví dụ lỗi 5xx vượt ngưỡng trong một cửa sổ quan sát và không thể khắc phục tại ALB/backend.

**Kiểm tra ALB mới trước khi sửa DNS:** dùng công cụ hỗ trợ đổi đích kết nối trong khi giữ Host/SNI, chẳng hạn:

```bash
# ALB mới ở ví dụ được đại diện bằng alb-new.example.net.
# Tên miền URL vẫn là www.example.com để kiểm chứng SNI và HTTP Host.
curl -v --connect-to www.example.com:443:alb-new.example.net:443 \
  https://www.example.com/health
```

`curl --connect-to` kết nối đến địa chỉ ALB mới nhưng giữ hostname trong URL để kiểm tra TLS và routing dựa trên Host. Cần thay tên minh họa bằng DNS name thật của ALB. Không dùng `-k` để bỏ kiểm chứng chứng chỉ khi nghiệm thu HTTPS.

### Giai đoạn C — Giảm TTL sớm

Trong **Alibaba Cloud DNS – Public Zone**, chọn record `www` và chỉnh TTL về giá trị hợp lệ nhỏ hơn (ví dụ 600 giây nếu edition có giới hạn tối thiểu này). Ghi lại TTL cũ, thời điểm thay đổi và bằng chứng từ authoritative.

**Chờ ít nhất TTL cũ** trước T0. Trong thời gian chờ, vẫn giữ record đích `alb-old`; việc này khiến các resolver lấy lại kết quả cũ với TTL mới. Không nhầm thao tác giảm TTL với thao tác đổi record.

### Giai đoạn D — Thực hiện cutover

Tại T0, chỉ đổi đúng record `CNAME` từ tên ALB cũ sang DNS name ALB mới; giữ TTL đã hạ. Lưu chính xác giá trị trước/sau và thời điểm để rollback. Không xóa record MX/TXT của zone, không đổi NS delegation hoặc DNSSEC trong cùng đợt nếu không có lý do bắt buộc.

Nếu hostname còn `AAAA`, có định tuyến theo đường mạng/ISP/Region hoặc dùng GTM, cần kế hoạch tương ứng cho từng luồng; kiểm tra record đang thực sự có hiệu lực theo chính sách resolver. Không kết luận tất cả người dùng đã chuyển chỉ vì truy vấn mặc định từ một máy đã trả ALB mới.

### Giai đoạn E — Quan sát và quyết định

Theo dõi **hai mặt**:

- **Control plane DNS:** authoritative đã trả record mới? Các recursive resolver đa mạng/đa khu vực đã đổi chưa? TTL trả về đang đếm ngược hay cấu hình không như dự kiến?
- **Data plane ứng dụng:** request thực tế vào ALB cũ/mới có chuyển dần không? Tỷ lệ thành công, lỗi, latency, TLS, đăng nhập, checkout và database có ổn định không?

Một authoritative trả record mới nhưng ALB mới báo 5xx là lỗi backend/routing/TLS cần xử lý; resolver trả record cũ với TTL còn hiệu lực là hành vi cache có thể chờ; một số client dùng DNS mới nhưng vẫn có session nối ALB cũ là hiện tượng connection reuse có thể xảy ra.

### Giai đoạn F — Kết thúc

Chỉ khi số liệu đạt ngưỡng ổn định và không còn dependency đáng kể với ALB cũ mới đưa ra kế hoạch drain/decommission. Có thể nâng TTL lại mức hợp lý khi không còn cần chuyển đổi nhanh. Giữ backup, cấu hình và cơ chế phục hồi theo thời gian retention đã định.

Không được tắt ALB cũ ngay ở T+TTL rồi mặc định hết lưu lượng: ISP có thể không tuân thủ TTL, ứng dụng có thể cache riêng, TCP/TLS session còn sống, mobile client có thể trở lại sau thời gian offline.

## 10. Khi đổi nhà cung cấp DNS hoặc đổi domain thật sự

### 10.1. Chuyển authoritative DNS provider

Nếu thay Alibaba Cloud DNS bằng nhà cung cấp khác hoặc chuyển zone từ nhà cung cấp cũ vào Alibaba Cloud DNS, cần lập runbook riêng:

1. **Sao kê toàn bộ zone:** `A/AAAA/CNAME/MX/TXT/CAA/SRV/NS`, wildcard, subdomain delegation, chính sách theo nguồn truy vấn, record dùng cho email và xác minh domain.
2. **Tạo zone tại nhà cung cấp mới trước:** nhập record và so sánh đầy đủ; xác nhận authoritative mới trả cùng dữ liệu cần thiết.
3. **Kiểm tra DNSSEC:** nếu có DS tại parent, xử lý trình tự chuyển key/DS được nhà cung cấp hỗ trợ để tránh chain of trust không hợp lệ. Không xóa DS tùy tiện.
4. **Chuẩn bị thời gian chuyển delegation:** NS cache, TTL tại parent, resolver behavior và khả năng cả hai nhà cung cấp cùng phục vụ trong giai đoạn chuyển tiếp.
5. **Đổi NS tại registrar** theo quy trình được hỗ trợ, ghi nhận danh sách NS cũ/mới và thời điểm.
6. **Giữ cả hai zone hoạt động** trong giai đoạn chuyển tiếp, tránh lỗi do resolver vẫn hỏi NS cũ.
7. **Kiểm tra email, website, API và cấp chứng chỉ** từ nhiều resolver, sau đó mới đóng hệ thống DNS cũ.

Giảm TTL của `www A` **không đủ** để bảo đảm thay đổi NS delegation nhanh. Khi chuyển DNS provider có traffic steering, private zone hoặc GTM, phải chuyển cả logic và quyền vận hành, không chỉ sao chép vài record A/CNAME.

### 10.2. Đổi hostname hoặc thương hiệu

Nếu chuyển từ `old-brand.example` sang `new-brand.example`, ngoài DNS cần:

- Chứng chỉ HTTPS cho **cả tên cũ và tên mới**, chuyển hướng HTTPS đúng cách.
- Redirect 301/302 theo kế hoạch, ánh xạ đường dẫn, SEO/canonical/sitemap khi áp dụng cho website.
- Cập nhật OAuth/OIDC callback, cookies domain và SameSite, CORS, webhooks, API clients, callback thanh toán, link trong email.
- Cập nhật allowlist firewall/WAF/CDN, CSP, CAA và cấu hình reverse proxy.
- Bảo toàn `MX`, SPF, DKIM, DMARC và cơ chế xác minh email nếu email domain cũng đổi.
- Giữ tên cũ tiếp tục phục vụ hoặc redirect trong thời gian đủ cho client và đối tác chuyển đổi.

**Điểm khác biệt:** DNS không tự trả HTTP `301` hoặc `302`. Muốn trình duyệt chuyển từ URL cũ sang URL mới cần web server, CDN, ALB rule hoặc thành phần HTTP hỗ trợ redirect.

## 11. Kiểm tra DNS trước, trong và sau cutover

Những ví dụ sau sử dụng `dig` và `curl` trên máy có các công cụ đó; hostname là placeholder `example.com`. Trên Windows có thể dùng WSL, terminal có `dig` hoặc `nslookup`/PowerShell với trường tương đương.

### 11.1. Xác định authoritative nameserver

```bash
dig +short NS example.com
dig +trace www.example.com CNAME
```

`dig +trace` giúp xem chuỗi delegation và lời giải từng cấp, nhưng công cụ không nhất thiết phản ánh chính sách DNS đặc thù (theo Region/ISP) như một resolver thực. Lấy tên authoritative NS được trả về rồi hỏi trực tiếp:

```bash
dig @ns-authoritative.example.net www.example.com CNAME +noall +answer
```

Thay `ns-authoritative.example.net` bằng **authoritative NS thật** của zone, không dùng như hostname hợp lệ ngoài ví dụ. Truy vấn trực tiếp authoritative giúp kiểm chứng cấu hình đang công bố, không phải toàn bộ client đã nhìn thấy nó.

### 11.2. So sánh recursive resolver

```bash
dig @1.1.1.1 www.example.com CNAME +noall +answer
dig @8.8.8.8 www.example.com CNAME +noall +answer
dig www.example.com CNAME +noall +answer
dig www.example.com A +noall +answer
dig www.example.com AAAA +noall +answer
```

Phần TTL trong kết quả `dig` từ recursive resolver thường là **TTL còn lại** của cache, không phải nhất thiết là giá trị TTL gốc đã nhập vào DNS console. Hai resolver trả record khác nhau trong giai đoạn chuyển đổi có thể do cache; cần kết hợp thời điểm, TTL đếm ngược và truy vấn authoritative trước khi kết luận lỗi.

Các DNS công cộng trên chỉ là **vị trí quan sát**; kết quả của chúng không đại diện cho mọi ISP, Region hay client. Nếu domain dùng chính sách DNS theo vị trí, kết quả có thể khác nhau theo đường mạng một cách có chủ đích.

### 11.3. Kiểm tra ứng dụng độc lập với DNS

```bash
curl -I https://www.example.com/

# Kết nối thử tới ALB mới nhưng vẫn dùng Host và SNI của domain thật:
curl --connect-to www.example.com:443:alb-new.example.net:443 \
  https://www.example.com/health
```

Kiểm tra cả HTTPS certificate, status code, response body nếu cần, redirect và request log của ALB. Nếu DNS đã đổi nhưng curl trả lỗi HTTPS, kiểm tra chứng chỉ/listener/SNI. Nếu trả `503`, kiểm tra backend health và route của ALB. Nếu lỗi chỉ xuất hiện với một số người dùng, kiểm tra resolver cụ thể, IPv6, ISP và đường truy cập tại khu vực đó.

### 11.4. Tạo ma trận bằng chứng

| Nguồn truy vấn | CNAME trả về | TTL còn lại | HTTP qua domain | Ghi chú |
| --- | --- | ---: | --- | --- |
| Authoritative NS | `alb-new.example.net` | TTL cấu hình | Không áp dụng | Xác nhận authoritative đã đổi |
| Resolver công cộng A | `alb-new.example.net` | 410 giây | 200 | Cache mới |
| Resolver công cộng B | `alb-old.example.net` | 95 giây | 200 | Cache cũ còn hiệu lực |
| Resolver doanh nghiệp | `alb-old.example.net` | Tùy chính sách | 200 | Cần tiếp tục giữ ALB cũ |
| Client mobile | Có thể dùng kết nối cũ | Không rõ | 200 | Theo dõi request log thay vì dựa hoàn toàn DNS |

Các giá trị trong bảng là **giả lập để minh họa cách ghi nhận**, không phải số đo thực tế. Để đo tỷ lệ chuyển thực tế, dùng access log/metric ALB, quan sát request rate, trạng thái response và endpoint mà client đã kết nối.

## 12. Rollback khi DNS cutover gặp lỗi

Rollback DNS nghĩa là **đổi record authoritative về giá trị trước**, không phải thu hồi ngay câu trả lời đã cache ở mọi resolver. Một số resolver có thể đã cache ALB mới; sau khi rollback chúng vẫn tiếp tục trỏ tới ALB mới cho đến khi cache hết hạn. Vì vậy cần giữ cả ALB cũ và ALB mới ở trạng thái phục vụ được trong giai đoạn rollback nếu còn lưu lượng tại cả hai.

**Quy trình khuyến nghị:**

1. Kích hoạt rollback theo ngưỡng đã định (ví dụ lỗi checkout hoặc 5xx vượt mức chấp nhận, lỗi TLS diện rộng, backend mới không khỏe).
2. Ghi lại thời điểm, triệu chứng, resolver/endpoint ảnh hưởng và kết quả kiểm thử để chẩn đoán.
3. Đổi đúng record `www CNAME` về `alb-old.example.net`; giữ TTL thấp tạm thời để hỗ trợ phục hồi.
4. Duy trì ALB mới trong thời gian client còn cache địa chỉ mới; nếu có lỗi nghiêm trọng tại ALB mới, khắc phục hoặc dùng route backend tạm thời để giảm ảnh hưởng.
5. Kiểm tra authoritative, nhiều resolver và request/metric hai ALB, xác nhận lượng lỗi giảm và các giao dịch quan trọng phục hồi.
6. Đánh giá dữ liệu phát sinh ở endpoint mới: đơn hàng, session, event, queue, webhook, idempotency. Không đảo ngược dữ liệu một cách thủ công khi chưa có kế hoạch.
7. Sau khi ổn định, quyết định thử cutover lại hoặc trì hoãn; nâng TTL theo trạng thái vận hành cuối cùng.

**Giới hạn quan trọng:** Nếu ALB cũ không còn chạy, không có rollback DNS khả dụng cho khách hàng vẫn cache ALB cũ. Nếu ứng dụng mới đã thay đổi schema dữ liệu không tương thích, rollback DNS về ALB cũ có thể gây lỗi nghiệp vụ. Kế hoạch rollback phải được thiết kế **trước khi** cắt chuyển, bao gồm cả application và data layer.

## 13. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Sửa CNAME xong nhưng nhiều người vẫn đến ALB cũ | Resolver đang cache record cũ với TTL trước khi đổi | Kiểm tra TTL còn lại tại resolver, giữ ALB cũ, chờ và quan sát |
| Vừa giảm TTL xuống thấp nhưng không thấy hiệu lực | Resolver đã cache TTL cao trước đó; edition giới hạn TTL | Chờ TTL gốc, xác nhận giới hạn edition |
| Domain mới trả `NXDOMAIN` dù vừa tạo record | Negative caching; delegation sai; record không tồn tại ở authoritative đúng | Hỏi authoritative, kiểm tra SOA/NS, theo dõi TTL negative cache |
| Authoritative trả bản ghi mới nhưng site báo 502/503 | ALB/backend/listener/routing hoặc health check không đạt | Test qua `curl --connect-to`, xem access log/health check |
| HTTPS báo mismatch certificate sau cutover | ALB mới chưa có certificate cho hostname hoặc SNI/routing sai | Kiểm tra TLS chain/SAN, listener và Host/SNI |
| Một số mạng lỗi trong khi mạng khác bình thường | Cache ISP, IPv6 record cũ, chính sách Geo/ISP, WAF/CDN hoặc đường mạng khác | Kiểm tra từ nhiều resolver, cả A/AAAA, kết hợp request log |
| Đổi nhà cung cấp DNS rồi email ngừng | Chưa copy MX/TXT/SPF/DKIM/DMARC, delegation/DS sai | So sánh zone cũ/mới, kiểm tra mail auth và DNSSEC |
| Chọn weighted DNS 10% nhưng lượng request 50% | Resolver cache và số người dùng/resolver không đồng đều | Đo HTTP traffic; dùng cân bằng tải ở request layer khi cần canary chính xác |
| Rollback nhưng khách hàng vẫn đến endpoint mới | Họ còn cache DNS mới hoặc giữ kết nối mở | Giữ endpoint mới phục vụ, quan sát và chờ cache/connection hết |
| Một số client không gọi được API sau đổi tên miền | URL hardcode, CORS, cookie, OAuth callback, allowlist chưa cập nhật | Rà soát dependency ở client/đối tác và cơ chế chuyển tiếp |

Không xử lý tất cả lỗi bằng thao tác flush DNS trên máy quản trị. Flush một máy chỉ ảnh hưởng cache cục bộ, không xóa cache resolver của ISP hoặc cache trong máy của khách hàng. Chẩn đoán từ **nguồn truy vấn cụ thể** và tầng xảy ra lỗi.

## 14. Bài thực hành: xây dựng kế hoạch cutover có rollback

**Bối cảnh:** Hệ thống Orders có `www.example.com` đang CNAME tới ALB cũ; TTL hiện tại 3.600 giây. ALB mới đã cấu hình trên ECS/ACK đa AZ, có `/health` và certificate cho domain. Nhóm học sử dụng tài khoản lab hoặc mô phỏng; không thực hiện thay đổi DNS của môi trường Production đang phục vụ khách hàng.

**Nhiệm vụ:**

1. Vẽ đường đi từ client tới authoritative DNS, recursive resolver, ALB và backend; mô tả nơi cache có thể tồn tại.
2. Lập bảng TTL của record CNAME hiện tại, TTL dự kiến 600 giây và thời gian chờ tối thiểu trước T0. Giải thích vì sao không giảm TTL ngay tại T0.
3. Kiểm tra phiên bản Public Zone của Alibaba Cloud DNS. Nếu lab ở bản Free/Personal, chứng minh tại sao TTL 60 giây không hợp lệ; nếu dùng edition khác, kiểm tra minimum hiện hành.
4. Thiết kế timeline từ T−2 ngày đến kết thúc, gồm owner, DNS record trước/sau, bước xác minh HTTPS/ALB, health check, chi phí duy trì song song và điều kiện go/no-go.
5. Viết ít nhất sáu phép thử: authoritative trả record mới; resolver A/B; HTTPS/SNI tới ALB mới; backend health; giao dịch đơn hàng; rollback DNS nhưng vẫn giữ ALB mới.
6. Thiết kế phương án thay thế khi một số resolver tiếp tục trả kết quả cũ lâu hơn TTL cấu hình; nêu cách theo dõi traffic thực tế.
7. Mở rộng kế hoạch cho trường hợp đổi authoritative DNS provider hoặc chuyển từ `old.example.com` sang `new.example.com`; chỉ ra phần nào cần thêm so với đổi CNAME.

**Biểu mẫu nghiệm thu:**

| Test | Hành động | Kết quả mong đợi | Bằng chứng |
| --- | --- | --- | --- |
| T01 | Đọc record ở authoritative trước T0 | CNAME cũ, TTL đã giảm và hợp lệ | `dig @authoritative` |
| T02 | Đọc record ở authoritative sau T0 | CNAME mới | Query lưu timestamp |
| T03 | Đọc 2–3 recursive resolvers | Có thể khác nhau trong giai đoạn cache, sau đó dần về mới | Kết quả + TTL còn lại |
| T04 | Gọi thử HTTPS ALB mới bằng hostname thật | TLS hợp lệ, HTTP 200, đúng backend | `curl --connect-to`, log |
| T05 | Kiểm tra luồng đăng nhập/đặt hàng | Không lỗi dữ liệu/session vượt ngưỡng | Metric và kết quả giao dịch |
| T06 | Đổi CNAME về đích cũ trong lab | Authoritative trả cũ; cả hai ALB vẫn phục vụ trong lúc cache phân tán | DNS + access log hai phía |
| T07 | Sau thời gian chuyển tiếp | Không còn dependency quan trọng trên ALB cũ | Báo cáo traffic, client, kết nối |

**Đầu ra:** sơ đồ, inventory record, bảng TTL và lịch, runbook có người phụ trách, ngưỡng rollback, bằng chứng `dig/curl`, kết quả metric ALB và biên bản rút kinh nghiệm. Nếu dùng tài khoản lab thật, chỉ dùng zone và endpoint được phép thử nghiệm, kiểm soát phí ALB/ECS và dọn tài nguyên đúng quy trình.

## 15. Checklist trước khi chốt thay đổi

- [ ] Xác định chính xác kiểu chuyển đổi: đổi đích record, đổi DNS provider hay đổi hostname/domain.
- [ ] Biết authoritative NS, record/type, TTL gốc, edition DNS và giới hạn TTL thấp nhất.
- [ ] Giảm TTL **trước** cutover và chờ tối thiểu một TTL gốc, có dự phòng cache ngoài kiểm soát.
- [ ] Có kiểm thử HTTPS/TLS, Host/SNI, ALB listener, backend health và nghiệp vụ thật.
- [ ] Cả endpoint cũ và mới đều có thể phục vụ trong thời gian cache phân tán; dữ liệu tương thích.
- [ ] Có inventory các record liên quan, gồm A/AAAA/CNAME; MX/TXT/CAA/NS/DS nếu đổi zone hoặc provider.
- [ ] Có điểm quan sát authoritative, recursive resolvers, access log và metric ứng dụng.
- [ ] Có owner, thời điểm, ngưỡng rollback, record trước/sau và quyền chỉnh DNS.
- [ ] Đã kiểm tra TTL/health check nếu dùng GTM, không xem DNS cache như failover tức thời.
- [ ] Chỉ decommission endpoint cũ sau khi có bằng chứng đủ và được phê duyệt.

## 16. Tài liệu Alibaba Cloud tham khảo

- [Alibaba Cloud DNS — Configure TTL](https://www.alibabacloud.com/help/en/dns/pubz-how-to-modify-ttl-time) — cơ chế cache, thời gian TTL tối thiểu/tối đa và quy trình giảm TTL.
- [Alibaba Cloud DNS — Add DNS records](https://www.alibabacloud.com/help/en/dns/pubz-add-parsing-record) — cấu hình A/AAAA/CNAME và giới hạn record theo edition.
- [Alibaba Cloud DNS — Modify, delete and export DNS records](https://www.alibabacloud.com/help/en/dns/pubz-manage-resolution-records) — quy trình chỉnh record/record set.
- [Application Load Balancer — Configure a CNAME record](https://www.alibabacloud.com/help/en/slb/application-load-balancer/configure-cname-resolution-for-alb) — sử dụng DNS name của ALB và kiểm chứng alias.
- [Alibaba Cloud DNS — Weight configuration](https://www.alibabacloud.com/help/en/dns/pubz-weight-configuration) — DNS record weighting và giới hạn phân phối.
- [Alibaba Cloud DNS — Global Traffic Manager FAQ](https://www.alibabacloud.com/help/en/dns/gtm3-faq) — health check, failover và ảnh hưởng của ISP cache.
- [Alibaba Cloud DNS — Health check](https://www.alibabacloud.com/help/en/dns/pubz-address-health-check) — cách kết hợp health check với GTM.

**Ghi chú thực thi:** Ví dụ domain, endpoint, ngưỡng metric và lịch triển khai ở bài này là dữ liệu minh họa. Trước mỗi thay đổi thật, đối chiếu với edition Alibaba Cloud DNS, Region, chính sách cache hiện hành, cấu hình ALB/GTM và nhu cầu của ứng dụng; DNS cutover thành công là khi **người dùng và giao dịch thực tế ổn định**, không chỉ khi một lệnh `dig` trả record mới.
