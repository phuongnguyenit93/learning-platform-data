# Subdomain discovery: khám phá tên miền con có kiểm soát

**Subdomain discovery** là quá trình tìm và xác minh các tên miền con thuộc một miền gốc, ví dụ `api.example.com`, `admin.example.com` hoặc `staging.example.com` thuộc `example.com`. Trong quản lý bề mặt tấn công, việc này giúp tổ chức phát hiện các dịch vụ web, API, cổng quản trị, môi trường thử nghiệm và endpoint cũ có thể chưa được ghi nhận trong service inventory.

Tên miền con thường được tạo bởi nhiều nhóm và nhiều nền tảng khác nhau. Một nhóm có thể quản lý DNS công khai, nhóm khác triển khai ứng dụng trên cloud, trong khi nhà cung cấp SaaS tạo bản ghi xác minh hoặc CNAME cho tích hợp. Vì vậy, danh sách subdomain có thể thay đổi nhanh và không phải tên nào cũng còn hoạt động hoặc thuộc quyền quản lý trực tiếp của tổ chức.

Khám phá có kiểm soát phải bắt đầu từ phạm vi được phép, ưu tiên nguồn thụ động và xác minh bằng bằng chứng phù hợp. Khi cần truy vấn chủ động, phải giới hạn tên miền, phương pháp, tốc độ và thời gian thực hiện. Mục tiêu là tạo danh mục có thể truy vết và giao cho đúng owner xử lý, không phải mở rộng kiểm tra sang các hệ thống ngoài phạm vi.

## 1. Subdomain là gì và vì sao cần kiểm kê?

DNS phân giải tên miền thành thông tin định tuyến hoặc dữ liệu dịch vụ. Một miền gốc có thể có nhiều tên miền con phục vụ các mục đích khác nhau:

| Ví dụ | Mục đích có thể có | Điều cần xác minh |
|---|---|---|
| `www.example.com` | Website công khai | Dịch vụ và owner đang vận hành |
| `api.example.com` | API cho ứng dụng hoặc đối tác | Endpoint, xác thực, phiên bản và dữ liệu |
| `admin.example.com` | Giao diện quản trị | Exposure, danh tính và quyền đặc quyền |
| `staging.example.com` | Môi trường tiền sản xuất | Dữ liệu, secret và kết nối đến production |
| `dev.example.com` | Môi trường phát triển | Owner, phạm vi truy cập và trạng thái hiện tại |
| `vpn.example.com` | Cổng truy cập từ xa | Đường quản trị và kiểm soát xác thực |
| `old.example.com` | Dịch vụ cũ hoặc chuyển đổi | Backend còn tồn tại, DNS còn cần thiết hay không |

Tên gọi chỉ là gợi ý. `admin.example.com` không chắc chắn là giao diện quản trị; một hostname có chữ `test` vẫn có thể phục vụ dữ liệu thật. Cần xác minh chức năng qua nguồn cấu hình, owner, chứng thư, định tuyến và bằng chứng vận hành.

Kiểm kê subdomain hỗ trợ:

- Tìm endpoint công khai chưa được đăng ký trong service catalog.
- Nhận diện môi trường staging, development hoặc preview đang bị phơi lộ.
- Phát hiện giao diện quản trị hoặc API cũ còn tồn tại.
- Nối tên miền với IP, CNAME, load balancer, CDN, API gateway và dịch vụ cloud.
- Tìm cấu hình DNS lỗi thời, bản ghi trỏ đến dịch vụ đã ngừng hoặc nguy cơ chiếm quyền subdomain.
- Theo dõi thay đổi bề mặt công khai khi nhóm phát triển triển khai hoặc di chuyển dịch vụ.

Subdomain discovery là một phần của asset discovery. Kết quả DNS không tự chứng minh một máy chủ có thể truy cập, một dịch vụ có lỗ hổng hay một tổ chức sở hữu hạ tầng đích. Những kết luận đó cần bằng chứng riêng.

## 2. Xác định phạm vi trước khi khám phá

Trước khi thu thập, xác định rõ miền gốc và các tên miền thuộc phạm vi. Phạm vi có thể dựa trên danh sách domain đã được tổ chức xác nhận, hồ sơ đăng ký, DNS zone do tổ chức quản lý hoặc văn bản ủy quyền kiểm thử.

Một bản xác định phạm vi nên ghi nhận:

- Miền gốc và các biến thể được phê duyệt.
- Tổ chức hoặc đơn vị sở hữu tài sản và người phê duyệt.
- Các zone, account DNS và nhà cung cấp DNS liên quan.
- Tên miền được bao gồm, loại trừ và điều kiện xử lý wildcard.
- Phương pháp thụ động và chủ động được phép.
- Giới hạn truy vấn, tốc độ, thời gian và nguồn thực hiện.
- Quy trình báo cáo nếu phát hiện tài sản của bên thứ ba hoặc dữ liệu nhạy cảm.

Không giả định rằng mọi hostname có chứa tên thương hiệu đều thuộc tổ chức. Một tên miền có thể được đăng ký bởi đơn vị khác, một công ty con, đối tác hoặc cá nhân. Nếu chưa có bằng chứng về quyền quản lý, đánh dấu `ownership-unverified` và dừng các bước chủ động trên tài sản đó cho đến khi phạm vi được xác nhận.

### 2.1. Phân biệt miền gốc, miền con và tài sản bên thứ ba

Miền gốc (*apex domain*) là miền như `example.com`. Tên miền con có thể ở nhiều cấp, ví dụ `dev.api.example.com`. Một bản ghi CNAME có thể trỏ đến hostname của nhà cung cấp cloud hoặc SaaS. Việc tổ chức quản lý tên miền nguồn không có nghĩa tổ chức sở hữu hoặc được phép kiểm thử mọi hệ thống ở đích CNAME.

Khi gặp bản ghi trỏ đến bên thứ ba:

1. Ghi lại hostname nguồn, loại bản ghi và đích được công bố.
2. Xác định dịch vụ hoặc nhà cung cấp được dùng theo hồ sơ tích hợp.
3. Xác minh owner nội bộ và mục đích nghiệp vụ.
4. Giới hạn kiểm tra ở phần tài sản thuộc phạm vi được phê duyệt.
5. Chuyển phát hiện liên quan đến cấu hình nhà cung cấp qua đầu mối và quy trình phù hợp.

## 3. Các phương pháp khám phá subdomain

Có hai nhóm phương pháp chính: thụ động và chủ động. Nên bắt đầu bằng phương pháp thụ động để thu thập thông tin đã được công bố hoặc được tổ chức lưu giữ, sau đó dùng phương pháp chủ động có giới hạn để xác minh phần còn thiếu.

### 3.1. Nguồn nội bộ và DNS authoritative

Nguồn có độ tin cậy cao thường là dữ liệu do tổ chức quản lý:

- DNS zone và lịch sử thay đổi tại nhà cung cấp DNS.
- Infrastructure as Code, repository cấu hình và pipeline triển khai DNS.
- CMDB, service catalog, danh sách ứng dụng và hồ sơ domain.
- Cloud inventory, load balancer, CDN, API gateway và ingress controller.
- Certificate inventory và hệ thống quản lý chứng thư.
- Ticket thay đổi, hồ sơ mua dịch vụ và danh mục tích hợp SaaS.

Nguồn này giúp xác định bản ghi được tạo có chủ đích, owner và quan hệ với dịch vụ. Tuy nhiên, dữ liệu có thể chưa bao phủ những thay đổi thủ công hoặc zone do nhóm khác quản lý. Cần ghi rõ phạm vi và thời điểm trích xuất.

### 3.2. Certificate Transparency

Certificate Transparency (CT) là hệ thống ghi nhận công khai các chứng thư TLS được phát hành bởi các CA tham gia. Tên miền trong trường Subject Alternative Name (SAN) của chứng thư có thể làm lộ những hostname đã hoặc đang được dùng, kể cả hostname không xuất hiện trong tài liệu công khai.

CT hữu ích để tìm manh mối về subdomain, nhưng có giới hạn:

- Chứng thư có thể đã hết hạn hoặc bị thu hồi.
- Tên miền trong SAN không chứng minh endpoint còn hoạt động.
- Một chứng thư wildcard như `*.example.com` không liệt kê mọi hostname cụ thể.
- Chứng thư có thể bao gồm tên thử nghiệm hoặc tên được tạo tạm thời.
- Một hostname có thể được cấp chứng thư nhưng chưa từng phục vụ ứng dụng.

Vì vậy, hãy coi CT là nguồn khám phá thụ động. Kết quả cần được chuẩn hóa, loại trùng và đối chiếu với DNS cùng inventory nội bộ trước khi xếp loại.

### 3.3. DNS thụ động và dữ liệu lịch sử

Các nguồn DNS thụ động hoặc dữ liệu quan sát lịch sử có thể cung cấp tên miền từng được nhìn thấy trong quá khứ. Chúng hữu ích để tìm endpoint cũ, tên môi trường hoặc hostname ít được sử dụng. Tuy nhiên, dữ liệu lịch sử có thể cũ, thiếu ngữ cảnh và không phản ánh trạng thái hiện tại.

Với mỗi kết quả, ghi nguồn, ngày quan sát và mức độ tin cậy. Không xem một bản ghi lịch sử là bằng chứng rằng tên miền vẫn được tổ chức vận hành. Cần xác minh qua DNS hiện tại, owner và trạng thái dịch vụ.

### 3.4. Tìm kiếm công khai có giới hạn

Trang web, tài liệu kỹ thuật, kho mã công khai, trang trạng thái, tài liệu API và kết quả tìm kiếm có thể chứa hostname được tổ chức công bố. Khi sử dụng nguồn công khai, chỉ thu thập thông tin cần thiết cho miền nằm trong phạm vi. Nội dung trong kho mã hoặc tài liệu có thể đã lỗi thời hoặc do bên thứ ba đăng tải; cần kiểm tra nguồn và thời điểm.

Không đưa secret, token hoặc dữ liệu cá nhân tìm thấy vào danh mục subdomain. Nếu phát hiện thông tin nhạy cảm bị công khai, ghi nhận vị trí và bằng chứng tối thiểu, sau đó chuyển theo quy trình xử lý sự cố hoặc lộ lọt dữ liệu.

### 3.5. Truy vấn DNS trực tiếp

Truy vấn DNS giúp xác minh hostname có bản ghi hiện tại và xác định loại bản ghi. Các loại phổ biến gồm:

| Loại | Ý nghĩa | Giá trị trong inventory |
|---|---|---|
| A | Ánh xạ hostname sang địa chỉ IPv4 | Ghi nhận đích IPv4 và thời gian TTL |
| AAAA | Ánh xạ hostname sang địa chỉ IPv6 | Không bỏ sót đường IPv6 |
| CNAME | Bí danh trỏ đến hostname khác | Theo dõi dịch vụ đích và phụ thuộc nhà cung cấp |
| MX | Máy chủ nhận email cho miền | Nhận diện hạ tầng email liên quan |
| NS | Máy chủ DNS authoritative | Xác định nơi quản lý zone hoặc delegation |
| TXT | Dữ liệu văn bản, thường dùng xác minh và chính sách | Nhận diện tích hợp; tránh thu thập hoặc công bố giá trị nhạy cảm |
| SRV | Khai báo dịch vụ và cổng | Phát hiện một số dịch vụ chuyên biệt |

Ví dụ truy vấn một hostname đã được xác nhận thuộc phạm vi:

```bash
dig api.example.com A
dig api.example.com AAAA
dig api.example.com CNAME
```

Hoặc trên Windows:

```powershell
Resolve-DnsName api.example.com -Type A
Resolve-DnsName api.example.com -Type AAAA
Resolve-DnsName api.example.com -Type CNAME
```

Các lệnh trên chỉ truy vấn DNS cho hostname cụ thể. Kết quả có thể thay đổi theo resolver, cache và TTL. Nếu không có câu trả lời, hostname vẫn có thể tồn tại trong cấu hình nội bộ hoặc được phân giải qua split-horizon DNS.

### 3.6. Khám phá chủ động bằng danh sách tên

Trong phạm vi được phê duyệt, có thể dùng danh sách từ vựng có kiểm soát để kiểm tra các tên dự đoán như `api`, `admin`, `dev`, `staging` hoặc `status` dưới miền gốc. Phương pháp này thường được gọi là DNS brute-force hoặc wordlist enumeration. Nó có thể tạo nhiều truy vấn và gây tải cho resolver, vì vậy cần:

- Chỉ chạy trên miền và zone được xác nhận thuộc phạm vi.
- Dùng wordlist nhỏ, phù hợp với ngữ cảnh và được duyệt trước.
- Đặt giới hạn tốc độ, thời lượng và số truy vấn.
- Tuân thủ chính sách của nhà cung cấp DNS và quy trình nội bộ.
- Không thử zone transfer hoặc kỹ thuật kiểm tra khác ngoài phạm vi được cho phép.
- Lưu nhật ký công cụ, cấu hình, thời điểm và kết quả để tái lập.

Không dùng truy vấn tốc độ cao hoặc danh sách khổng lồ để mở rộng sang các miền không liên quan. Khi có dấu hiệu ảnh hưởng dịch vụ hoặc vượt giới hạn đã thống nhất, dừng hoạt động và báo đầu mối phê duyệt.

## 4. Quy trình subdomain discovery có kiểm soát

Một quy trình thực tế có thể chia thành các bước sau:

1. **Xác nhận phạm vi:** xác định miền gốc, zone, quyền kiểm tra, loại trừ và giới hạn.
2. **Thu thập thụ động:** lấy dữ liệu DNS nội bộ, CT, dữ liệu lịch sử và nguồn công khai phù hợp.
3. **Chuẩn hóa:** chuyển tên về định dạng thống nhất, xử lý dấu chấm cuối, chữ hoa/thường và loại trùng.
4. **Xác minh DNS:** truy vấn loại bản ghi cần thiết, lưu câu trả lời, TTL, resolver và thời điểm.
5. **Đối chiếu tài sản:** liên kết hostname với service catalog, cloud inventory, CDN, load balancer, API gateway và owner.
6. **Phân loại:** xác định môi trường, exposure, loại dịch vụ, mức độ quan trọng và tình trạng ownership.
7. **Xác minh chủ động có giới hạn:** chỉ thực hiện khi được phép và khi nguồn thụ động chưa đủ bằng chứng.
8. **Ưu tiên xử lý:** tìm endpoint không rõ owner, cấu hình cũ, dịch vụ nhạy cảm hoặc bản ghi trỏ đến đích không còn được quản lý.
9. **Cập nhật inventory:** lưu bằng chứng, người xác minh, thời điểm và trạng thái xử lý.
10. **Theo dõi thay đổi:** so sánh các lần thu thập và chuyển phát hiện mới đến đúng owner.

```mermaid
flowchart TD
    S[Miền gốc đã được phê duyệt] --> P[Thu thập thụ động]
    P --> N[Chuẩn hóa và loại trùng]
    N --> D[Xác minh DNS hiện tại]
    D --> A[Đối chiếu service catalog và cloud inventory]
    A --> O{Đã xác định owner và phạm vi?}
    O -->|Có| C[Phân loại exposure và mức độ quan trọng]
    O -->|Chưa| U[Đánh dấu pending validation]
    U --> R[Owner xác minh]
    R --> C
    C --> T{Cần kiểm tra chủ động?}
    T -->|Có, đã được duyệt| L[Kiểm tra có giới hạn]
    T -->|Không| I[Cập nhật inventory]
    L --> I
    I --> M[Theo dõi thay đổi và xử lý phát hiện]
```

## 5. Xác minh kết quả và xử lý false positive

Kết quả khám phá có thể chứa tên lỗi thời, hostname nội bộ, wildcard DNS, tên do nhà cung cấp tạo hoặc bản ghi không còn trỏ đến dịch vụ hợp lệ. Trước khi thêm một subdomain vào danh mục đã xác minh, cần phân biệt các trạng thái:

- **Discovered:** tên được tìm thấy từ ít nhất một nguồn.
- **DNS-resolved:** resolver hiện tại trả về bản ghi phù hợp.
- **Service-confirmed:** đã xác định được dịch vụ hoặc mục đích sử dụng.
- **Owner-confirmed:** owner có thẩm quyền xác nhận tài sản.
- **Out-of-scope:** tài sản không thuộc phạm vi kiểm tra.
- **Historical / stale:** chỉ có bằng chứng lịch sử hoặc bản ghi đã cũ.
- **Pending-validation:** cần thêm bằng chứng trước khi phân loại.

Không nên gộp tất cả tên tìm thấy thành danh sách endpoint đang hoạt động. Một hostname có DNS trả lời có thể trỏ đến địa chỉ dùng chung, CDN hoặc dịch vụ bên thứ ba. Ngược lại, một hostname không phân giải công khai có thể vẫn được dùng trong private DNS.

### 5.1. Wildcard DNS

Một zone có thể cấu hình wildcard như `*.example.com`, khiến nhiều tên không được khai báo riêng vẫn trả về cùng một câu trả lời. Điều này có thể làm wordlist enumeration tạo ra nhiều kết quả trông giống hostname hợp lệ.

Để nhận diện, so sánh một số tên ngẫu nhiên không có trong danh sách với các tên đã phát hiện, trong giới hạn truy vấn được duyệt. Nếu câu trả lời có cùng đặc điểm, đánh dấu khả năng wildcard và kiểm tra zone configuration hoặc xác nhận với owner DNS. Không kết luận mọi hostname dưới wildcard đều là một dịch vụ độc lập.

### 5.2. CNAME và nguy cơ dangling DNS

Dangling DNS xảy ra khi bản ghi DNS còn trỏ đến một hostname hoặc tài nguyên đích đã bị xóa, ngừng cấp phát hoặc không còn được tổ chức kiểm soát. Trong một số dịch vụ, nếu điều kiện của nhà cung cấp cho phép, bên khác có thể đăng ký hoặc chiếm tài nguyên đích và nhận lưu lượng gửi đến subdomain. Rủi ro này thường được gọi là subdomain takeover.

Khi phát hiện CNAME đáng ngờ:

1. Ghi lại hostname nguồn, đích CNAME, loại dịch vụ và thời điểm quan sát.
2. Đối chiếu với IaC, hồ sơ SaaS, cloud inventory và owner của ứng dụng.
3. Xác minh tài nguyên đích còn tồn tại và còn thuộc tài khoản của tổ chức hay không.
4. Không cố đăng ký tài nguyên đích hoặc thực hiện chiếm quyền để chứng minh vấn đề.
5. Nếu owner xác nhận bản ghi không còn cần thiết, yêu cầu xóa hoặc sửa DNS theo quy trình thay đổi.
6. Nếu tích hợp vẫn cần thiết, owner khôi phục hoặc cấu hình lại tài nguyên đích và xác minh quyền kiểm soát.

Không phải mọi CNAME không phân giải được đều có thể bị takeover. Cần bằng chứng về trạng thái tài nguyên đích, điều kiện đăng ký lại của nhà cung cấp và quyền kiểm soát. Báo cáo nên dùng cách diễn đạt “nghi ngờ dangling DNS” cho đến khi được xác minh.

### 5.3. Địa chỉ IP và hạ tầng dùng chung

Một subdomain có thể trỏ đến IP dùng chung của CDN, reverse proxy, hosting provider hoặc load balancer. Không nên coi mọi dịch vụ cùng IP là thuộc một chủ sở hữu. Ghi lại hostname, bản ghi DNS, CNAME và nhà cung cấp được nhận diện; chỉ liên kết với tài sản đích khi có bằng chứng cấu hình hoặc owner xác nhận.

## 6. Chuẩn hóa và lưu kết quả discovery

Danh mục nên lưu một bản ghi cho mỗi hostname đã phát hiện, kèm lịch sử quan sát và các bản ghi DNS liên quan. Một cấu trúc dữ liệu tham khảo:

| Trường | Nội dung |
|---|---|
| FQDN | Tên miền đầy đủ, ví dụ `api.example.com` |
| Root domain | Miền gốc đã được phê duyệt |
| Record type | A, AAAA, CNAME, MX, NS, TXT, SRV hoặc loại phù hợp |
| Record value | Giá trị trả về; xử lý cẩn thận nếu chứa dữ liệu nhạy cảm |
| TTL | Thời gian sống của bản ghi tại thời điểm quan sát |
| Source | DNS zone, CT, passive DNS, tài liệu hoặc nguồn khác |
| First seen / last seen | Thời điểm lần đầu và gần nhất quan sát được |
| Environment | Production, staging, development, test hoặc unknown |
| Service / owner | Dịch vụ liên quan và nhóm chịu trách nhiệm |
| Exposure | Public, private, delegated, third-party hoặc unknown |
| Validation state | Discovered, resolved, confirmed, stale, pending hoặc out-of-scope |
| Evidence | Kết quả truy vấn, ticket, cấu hình hoặc xác nhận owner |

Ví dụ bản ghi minh họa:

```yaml
subdomain:
  fqdn: api.example.com
  root_domain: example.com
  scope_status: approved
dns:
  records:
    - type: CNAME
      value: api-edge.example-provider.invalid
      ttl: 300
discovery:
  sources:
    - authoritative-dns-export
    - certificate-transparency
  first_seen: "2026-11-20T08:00:00Z"
  last_seen: "2026-11-28T08:00:00Z"
validation:
  dns_state: resolved
  service_state: confirmed
  ownership_state: owner-confirmed
  owner_team: api-platform
classification:
  environment: production
  exposure: public
  criticality: high
review:
  last_reviewed: "2026-11-28"
  next_review: "2026-12-28"
```

Các giá trị trên chỉ là ví dụ. Không lưu secret, token, thông tin đăng nhập hoặc dữ liệu người dùng vào bản ghi. Nếu một nguồn trả về dữ liệu nhạy cảm ngoài dự kiến, chỉ lưu bằng chứng tối thiểu theo quy trình bảo mật.

## 7. Ưu tiên phát hiện cần xử lý

Không phải mọi subdomain mới đều là vấn đề bảo mật. Cần đánh giá theo chức năng, exposure, dữ liệu, quyền và trạng thái ownership.

| Phát hiện | Vì sao cần chú ý | Hướng xử lý ban đầu |
|---|---|---|
| Giao diện quản trị công khai ngoài dự kiến | Có thể tạo điểm vào đặc quyền | Xác minh owner, exposure, MFA và quyền; giới hạn truy cập nếu không cần public |
| API production chưa có trong inventory | Có thể thiếu kiểm soát hoặc giám sát | Liên kết service, xác minh authn/authz, dữ liệu và owner |
| Subdomain staging/dev có dữ liệu thật | Môi trường có thể có mức bảo vệ thấp hơn | Xác minh dữ liệu, secret và đường kết nối đến production |
| CNAME trỏ đến dịch vụ không còn tồn tại | Có thể là dangling DNS | Owner xác minh và sửa hoặc xóa bản ghi theo quy trình |
| Hostname không có owner | Không rõ ai chịu trách nhiệm khi có sự cố | Đánh dấu pending-owner và giao đầu mối xác minh |
| Hostname cũ còn DNS hoặc chứng thư | Có thể tạo endpoint không được quản lý | Xác minh phụ thuộc và kế hoạch ngừng hoạt động |
| Subdomain mới xuất hiện ngoài quy trình | Có thể là thay đổi chưa được ghi nhận | Đối chiếu audit log, IaC, pipeline và owner |

Ưu tiên cao khi một hostname có thể tiếp cận công khai, cung cấp chức năng quản trị hoặc xử lý dữ liệu quan trọng, đồng thời thiếu owner hay kiểm soát xác thực phù hợp. Ghi rõ bằng chứng và mức độ chắc chắn của phát hiện để tránh nhầm giữa dấu hiệu và lỗ hổng đã xác nhận.

## 8. Theo dõi thay đổi và tự động hóa

Subdomain inventory nên được cập nhật theo sự kiện và theo chu kỳ. Các thay đổi cần quan sát gồm:

- Thêm, sửa hoặc xóa bản ghi A, AAAA, CNAME, MX, NS, TXT và SRV.
- Thay đổi nameserver hoặc delegation của zone.
- Chứng thư mới xuất hiện hoặc hết hạn.
- Thêm hostname trong CDN, load balancer, API gateway hoặc ingress.
- Thay đổi owner, môi trường hoặc trạng thái dịch vụ.
- CNAME đổi đích hoặc đích không còn được xác nhận.
- Hostname mới xuất hiện trong nguồn thụ động nhưng chưa có trong catalog.

Có thể tự động thu thập dữ liệu DNS zone, CT, cloud inventory và service catalog, sau đó chuẩn hóa và so sánh với lần chạy trước. Tự động hóa nên tạo yêu cầu xác minh hoặc cảnh báo có ngữ cảnh; không nên tự động xóa bản ghi chỉ vì một lần truy vấn không trả lời.

Một số chỉ số giúp đánh giá chất lượng:

- Tỷ lệ subdomain trong phạm vi có owner được xác nhận.
- Tỷ lệ hostname đã được liên kết với service catalog.
- Số subdomain mới chưa xác minh mỗi chu kỳ.
- Số bản ghi CNAME có đích không còn xác nhận được.
- Thời gian từ khi phát hiện hostname mới đến khi owner xác nhận.
- Số endpoint cũ hoặc không còn cần thiết đã được xử lý.
- Tỷ lệ zone và nguồn DNS được thu thập thành công.

Chỉ số cần có phạm vi và mẫu số rõ ràng. Nếu thiếu một zone hoặc một nhà cung cấp DNS, tỷ lệ bao phủ có thể bị đánh giá cao hơn thực tế.

## 9. Checklist subdomain discovery có kiểm soát

- [ ] Miền gốc, zone và tên miền được phép kiểm tra đã được xác nhận.
- [ ] Đã ghi rõ phạm vi loại trừ và cách xử lý tên miền bên thứ ba.
- [ ] Nguồn DNS nội bộ, CT, dữ liệu lịch sử và nguồn công khai được ghi nhận.
- [ ] Kết quả được chuẩn hóa, loại trùng và lưu nguồn cùng thời điểm quan sát.
- [ ] DNS hiện tại được xác minh bằng loại bản ghi phù hợp.
- [ ] Có xem xét A, AAAA, CNAME, NS, MX, TXT và SRV khi cần.
- [ ] Wildcard DNS được nhận diện để giảm false positive.
- [ ] CNAME được đối chiếu với tài nguyên đích và owner.
- [ ] Subdomain chưa xác minh quyền sở hữu được đánh dấu và không mở rộng kiểm tra.
- [ ] Hoạt động chủ động có phê duyệt, giới hạn tốc độ và thời gian.
- [ ] Không kiểm thử hoặc đăng ký tài nguyên của bên thứ ba ngoài phạm vi.
- [ ] Hostname được liên kết với service, tài nguyên, dữ liệu và owner.
- [ ] Phát hiện có bằng chứng, mức độ chắc chắn và người xử lý.
- [ ] Danh mục được cập nhật theo thay đổi DNS, chứng thư và triển khai.

## Kết luận

Subdomain discovery giúp tìm các hostname có thể đại diện cho website, API, giao diện quản trị, môi trường thử nghiệm và dịch vụ tích hợp. Quy trình đáng tin cậy cần xác định phạm vi trước, kết hợp nguồn nội bộ và thụ động, xác minh DNS hiện tại, đối chiếu owner và phân biệt hostname đang hoạt động với dữ liệu lịch sử. Khi cần truy vấn chủ động, phải giới hạn trong phạm vi được phê duyệt. Việc lưu bằng chứng, xử lý wildcard và CNAME, ưu tiên phát hiện theo exposure cùng mức độ quan trọng và theo dõi thay đổi sẽ giúp tổ chức duy trì bề mặt tên miền chính xác và giảm rủi ro từ endpoint bị bỏ quên.
