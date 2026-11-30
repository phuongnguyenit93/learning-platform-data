# DNS: không gian tên, truy vấn đệ quy và phân giải có thẩm quyền

Khi một ứng dụng kết nối đến `www.example.com`, nó thường cần biết địa chỉ IP tương ứng trước khi có thể mở kết nối mạng. DNS (Domain Name System) cung cấp một hệ thống tên phân cấp và một giao thức phân tán để tìm các bản ghi gắn với tên đó. DNS giúp con người dùng tên dễ nhớ, trong khi máy tính vẫn định tuyến và trao đổi dữ liệu bằng địa chỉ IP.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, DNS là ví dụ điển hình về cách một giao thức ứng dụng dựa trên mạng, bộ nhớ đệm và nhiều máy chủ phối hợp. Cấu trúc phân cấp giúp phân chia quyền quản lý; cơ chế cache giảm độ trễ và tải; còn truy vấn đệ quy cùng phân giải có thẩm quyền cho thấy một yêu cầu từ ứng dụng có thể đi qua nhiều miền quản trị như thế nào.

## 1. DNS giải quyết vấn đề gì?

Địa chỉ IP phù hợp với định tuyến, nhưng khó ghi nhớ và có thể thay đổi khi dịch vụ chuyển máy chủ hoặc nhà cung cấp. DNS tạo một lớp tên ổn định hơn để ứng dụng tra cứu địa chỉ và nhiều loại thông tin khác.

Ví dụ, khi người dùng nhập `www.example.com` vào trình duyệt, hệ thống có thể cần hỏi DNS để lấy bản ghi `A` (IPv4) hoặc `AAAA` (IPv6). Trình duyệt sau đó dùng địa chỉ nhận được để thiết lập kết nối. DNS không truyền nội dung trang web; nó trả lời câu hỏi về tên và dữ liệu liên quan.

DNS có các đặc điểm quan trọng:

- **Phân cấp:** không gian tên được tổ chức thành cây từ gốc đến các miền con.
- **Ủy quyền:** mỗi tổ chức có thể quản lý một zone và giao quyền cho zone con.
- **Phân tán:** dữ liệu nằm trên nhiều máy chủ tên, không có một cơ sở dữ liệu duy nhất chứa và phục vụ mọi tên.
- **Bộ nhớ đệm:** resolver lưu câu trả lời trong một khoảng thời gian để giảm số truy vấn lặp lại.
- **Đa dạng bản ghi:** DNS lưu địa chỉ IP, máy chủ tên, máy chủ thư, bí danh và nhiều loại dữ liệu dịch vụ khác.

## 2. Không gian tên phân cấp

Không gian tên DNS là một cây. Mỗi nút có một nhãn (label); tên đầy đủ của nút được tạo bằng cách ghép các nhãn từ nút đó lên gốc, theo thứ tự từ trái sang phải.

Ví dụ với tên `api.sales.example.com.`:

- `.` là gốc (root) của toàn bộ không gian tên.
- `com` là miền cấp cao nhất (top-level domain, TLD).
- `example` là miền con trực tiếp của `com`.
- `sales` là miền con của `example`.
- `api` là tên máy chủ hoặc dịch vụ nằm dưới `sales`.

Dấu chấm cuối cùng biểu diễn root. Vì thế `api.sales.example.com.` là tên miền đầy đủ (FQDN) tuyệt đối. Khi bỏ dấu chấm cuối, nhiều công cụ vẫn hiểu tên theo cách tuyệt đối trong ngữ cảnh truy vấn thông thường; tuy nhiên trong tệp zone và cấu hình DNS, dấu chấm cuối giúp phân biệt rõ tên tuyệt đối với tên tương đối theo `$ORIGIN`.

Tên DNS không phân biệt chữ hoa và chữ thường: `WWW.EXAMPLE.COM` và `www.example.com` là cùng một tên. Mỗi label có giới hạn 63 octet; toàn bộ tên có giới hạn 255 octet ở dạng mã hóa trên dây. Tên quốc tế hóa (IDN) được biểu diễn trong DNS bằng dạng ASCII tương thích (A-label), thường có tiền tố `xn--`.

### Domain và zone khác nhau như thế nào?

Hai khái niệm này liên quan nhưng không đồng nhất:

- **Domain (miền)** là một nút trong cây tên cùng toàn bộ các tên nằm bên dưới nó.
- **Zone (vùng quản lý DNS)** là phần không gian tên được một đơn vị quản trị phục vụ bằng dữ liệu DNS có thẩm quyền.

Một domain có thể được quản lý trong một zone duy nhất, hoặc được chia thành nhiều zone khi một nhánh được ủy quyền cho tổ chức hay hệ thống khác. Ví dụ, zone `example.com.` có thể ủy quyền `sales.example.com.` cho một nhóm quản trị riêng. Khi đó, máy chủ có thẩm quyền của `example.com.` lưu thông tin delegation, còn dữ liệu bên trong `sales.example.com.` do máy chủ của zone con quản lý.

Điểm phân chia giữa zone cha và zone con được gọi là zone cut. Zone cha công bố các bản ghi `NS` chỉ ra máy chủ tên của zone con. Nếu tên máy chủ được ủy quyền nằm bên trong chính zone con (ví dụ `ns1.sales.example.com.`), resolver có thể cần địa chỉ của máy chủ đó để tiếp tục truy vấn. Zone cha khi ấy thường cung cấp thêm glue record `A` hoặc `AAAA` để phá vòng phụ thuộc này.

## 3. Máy chủ tên và các vai trò resolver

Một yêu cầu phân giải tên thường đi qua một số thành phần:

1. **Stub resolver:** thành phần phía máy khách, thường nằm trong thư viện hệ thống hoặc dịch vụ DNS của hệ điều hành. Nó nhận yêu cầu từ ứng dụng và gửi truy vấn đến resolver đã cấu hình.
2. **Recursive resolver:** máy chủ cung cấp dịch vụ phân giải đệ quy cho máy khách. Nó có thể trả lời từ cache hoặc tự truy vấn các máy chủ DNS khác để tìm kết quả.
3. **Root name server:** máy chủ có thẩm quyền đối với zone gốc `.`. Nó chỉ đường đến máy chủ của TLD tương ứng.
4. **TLD name server:** máy chủ có thẩm quyền cho zone như `.com` hoặc `.vn`; nó trả lời hoặc chỉ đường đến máy chủ có thẩm quyền của domain được đăng ký bên dưới.
5. **Authoritative name server:** máy chủ giữ dữ liệu có thẩm quyền cho zone cụ thể và trả lời dựa trên dữ liệu zone đó.

Recursive resolver và authoritative name server có mục đích khác nhau. Resolver đệ quy tìm câu trả lời thay cho máy khách và thường cache kết quả. Máy chủ có thẩm quyền cung cấp dữ liệu của zone mà nó quản lý; nó không cần thực hiện đệ quy cho mọi truy vấn từ bên ngoài.

Một nhà cung cấp có thể vận hành cả dịch vụ recursive resolver và authoritative DNS, nhưng đó vẫn là hai vai trò logic khác nhau. Khi cấu hình máy chủ, cần biết dịch vụ đang cung cấp vai trò nào và có cho phép recursion từ máy khách hay không.

## 4. Bản ghi tài nguyên (Resource Record)

DNS lưu dữ liệu dưới dạng các bản ghi tài nguyên (RR). Một RR cơ bản có các trường:

| Trường | Ý nghĩa |
|---|---|
| Owner name | Tên mà bản ghi mô tả |
| TTL | Thời gian một resolver có thể cache bản ghi, tính bằng giây |
| Class | Lớp dữ liệu; phổ biến nhất là `IN` (Internet) |
| Type | Loại thông tin, ví dụ `A`, `AAAA`, `NS`, `MX` |
| RDATA | Nội dung dữ liệu của bản ghi, phụ thuộc loại RR |

Các loại bản ghi thường gặp:

| Loại | Công dụng | Ví dụ dữ liệu |
|---|---|---|
| `A` | Ánh xạ tên sang địa chỉ IPv4 | `192.0.2.80` |
| `AAAA` | Ánh xạ tên sang địa chỉ IPv6 | `2001:db8::80` |
| `CNAME` | Tạo bí danh trỏ đến tên chuẩn khác | `web.example.net.` |
| `NS` | Chỉ định máy chủ tên có thẩm quyền cho zone | `ns1.example.com.` |
| `SOA` | Chứa thông tin quản trị và phiên bản của zone | Primary NS, email quản trị dạng tên DNS, serial và các timer |
| `MX` | Chỉ định máy chủ nhận thư cho domain, kèm độ ưu tiên | `10 mail.example.com.` |
| `TXT` | Lưu dữ liệu văn bản theo mục đích của ứng dụng | Chuỗi xác minh hoặc chính sách email |
| `PTR` | Ánh xạ địa chỉ trong không gian reverse DNS về tên | `host.example.com.` |
| `SRV` | Công bố máy chủ cho một dịch vụ, gồm priority, weight, port và target | `10 20 5060 sip.example.com.` |

`A` và `AAAA` là những bản ghi phổ biến khi tìm địa chỉ. `CNAME` cho biết tên này là bí danh của tên khác; resolver phải tiếp tục phân giải tên đích để có dữ liệu cuối cùng. Theo quy tắc DNS thông thường, một owner name có `CNAME` không đồng thời chứa các loại dữ liệu thông thường khác. Vì zone apex phải có các bản ghi `SOA` và `NS`, không thể đặt một `CNAME` thông thường tại apex của zone.

### Ví dụ một phần dữ liệu zone

Đoạn minh họa sau mô tả một số bản ghi trong zone `example.com.`. Các địa chỉ thuộc dải dành cho tài liệu theo RFC 5737 và RFC 3849, không phải địa chỉ máy chủ công cộng thực tế.

```dns
$ORIGIN example.com.
$TTL 3600

@       IN  SOA ns1.example.com. hostmaster.example.com. (
                2026112901 ; serial
                3600       ; refresh
                900        ; retry
                1209600    ; expire
                300        ; negative caching TTL field
        )

@       IN  NS      ns1.example.com.
@       IN  NS      ns2.example.com.
ns1     IN  A       192.0.2.53
ns2     IN  A       192.0.2.54
@       IN  MX  10  mail.example.com.
mail    IN  A       192.0.2.25
www     IN  A       192.0.2.80
www     IN  AAAA    2001:db8::80
blog    IN  CNAME   sites.example.net.
```

Trong bản ghi `SOA`, serial giúp máy chủ phụ nhận biết zone đã được cập nhật. `refresh`, `retry` và `expire` điều khiển cách máy chủ phụ kiểm tra và duy trì bản sao zone. Trường cuối cùng tham gia xác định thời gian cache câu trả lời phủ định theo quy tắc negative caching; TTL hiệu lực cho câu trả lời phủ định được tính theo quy tắc của DNS, không đơn giản là TTL mặc định áp dụng cho mọi RR.

## 5. Truy vấn DNS và hai kiểu trao đổi

Một DNS query chứa tên cần hỏi (`QNAME`), loại bản ghi (`QTYPE`) và lớp (`QCLASS`). Ví dụ, ứng dụng muốn biết địa chỉ IPv4 của `www.example.com.` sẽ hỏi loại `A`; nếu cần IPv6, nó hỏi `AAAA`.

Thông điệp DNS có phần header chứa transaction ID, các cờ và số lượng mục trong những section. Phần question chứa câu hỏi; response có thể chứa các section answer, authority và additional. Các bản ghi trong section additional thường cung cấp dữ liệu hỗ trợ, chẳng hạn glue address cho máy chủ tên được ủy quyền.

### Truy vấn đệ quy (recursive query)

Trong truy vấn đệ quy, máy khách yêu cầu resolver trả về câu trả lời cuối cùng hoặc một lỗi phân giải. Máy khách không phải tự hỏi root, TLD rồi authoritative server. Stub resolver thường đặt bit `RD` (Recursion Desired) để biểu thị yêu cầu này.

Nếu có câu trả lời còn hiệu lực trong cache, recursive resolver có thể trả lời ngay. Nếu chưa có, nó sẽ tự tìm câu trả lời bằng cách liên hệ các máy chủ DNS khác. Sau khi nhận kết quả, resolver trả lời cho máy khách và thường lưu các RR phù hợp vào cache cho những truy vấn tiếp theo.

### Truy vấn lặp (iterative query)

Trong truy vấn lặp, máy chủ được hỏi trả về dữ liệu mà nó biết, hoặc một referral chỉ đến máy chủ gần hơn với zone có thẩm quyền. Bên hỏi tự quyết định truy vấn máy chủ tiếp theo.

Ví dụ, root server không cần biết địa chỉ của mọi tên miền. Với câu hỏi `www.example.com.`, nó có thể trả về danh sách NS của `.com` và glue cần thiết. Resolver tiếp tục hỏi máy chủ `.com`, nhận referral đến `example.com.`, rồi hỏi máy chủ có thẩm quyền của `example.com.`.

Vì vậy, một điểm dễ nhầm là: **máy khách thường dùng truy vấn đệ quy đến recursive resolver, còn recursive resolver thường dùng truy vấn lặp đến hệ thống máy chủ có thẩm quyền**. Đây là cách triển khai phổ biến giúp máy khách đơn giản và phân phối trách nhiệm theo cấu trúc DNS.

## 6. Phân giải có thẩm quyền diễn ra như thế nào?

Giả sử máy khách cần địa chỉ IPv4 của `www.example.com.` và recursive resolver chưa có kết quả trong cache. Một luồng phân giải điển hình như sau:

```mermaid
sequenceDiagram
    participant C as Stub resolver
    participant R as Recursive resolver
    participant Root as Root server
    participant TLD as .com server
    participant Auth as Authoritative server
    C->>R: Query A www.example.com (RD=1)
    R->>Root: Query A www.example.com (iterative)
    Root-->>R: Referral: NS của .com (+ glue nếu cần)
    R->>TLD: Query A www.example.com
    TLD-->>R: Referral: NS của example.com (+ glue nếu cần)
    R->>Auth: Query A www.example.com
    Auth-->>R: Authoritative answer: A 192.0.2.80
    R-->>C: Final answer (cache theo TTL)
```

Các bước có thể diễn giải như sau:

1. Stub resolver gửi truy vấn đệ quy đến recursive resolver đã cấu hình, chẳng hạn resolver của ISP, doanh nghiệp hoặc nhà cung cấp DNS công cộng.
2. Resolver kiểm tra cache. Nếu không có RR còn hiệu lực, nó bắt đầu từ root hoặc dùng thông tin delegation đã cache để hỏi một máy chủ phù hợp.
3. Root server trả referral đến máy chủ tên của TLD `.com`. Referral thường chứa các RR `NS`; glue `A`/`AAAA` có thể xuất hiện trong additional section khi cần để tìm địa chỉ máy chủ tên.
4. Resolver hỏi một máy chủ `.com`. Máy chủ TLD trả referral đến máy chủ tên có thẩm quyền của `example.com.`.
5. Resolver hỏi authoritative server của `example.com.`. Máy chủ này tra dữ liệu zone và trả RR `A` nếu tên có bản ghi đó.
6. Resolver trả câu trả lời cho stub resolver và cache dữ liệu theo TTL. Ứng dụng nhận địa chỉ để tiếp tục kết nối.

Root và TLD thường trả referral, không trả địa chỉ cuối cùng của máy chủ web. Máy chủ có thẩm quyền của zone chứa bản ghi mới là nơi trả dữ liệu gốc cho tên đó. Nếu `www.example.com.` là CNAME, authoritative server trả CNAME; resolver tiếp tục phân giải tên đích cho đến khi có kết quả phù hợp hoặc gặp lỗi.

### Delegation và glue record

Giả sử `example.com.` ủy quyền cho `ns1.example.com.`. Để hỏi `ns1.example.com.`, resolver cần biết địa chỉ IP của chính máy chủ tên đó. Nếu phải hỏi authoritative server của `example.com.` mới biết địa chỉ, resolver sẽ rơi vào vòng phụ thuộc: cần máy chủ để tìm địa chỉ của máy chủ.

Parent zone có thể công bố glue record cho tên máy chủ nằm bên trong child zone. Glue là dữ liệu bổ trợ giúp resolver tiếp cận máy chủ được ủy quyền; nó không thay thế bản ghi địa chỉ có thẩm quyền nằm trong zone con. Resolver có thể xác minh hoặc cập nhật địa chỉ này bằng cách hỏi authoritative server của child zone khi đã liên hệ được máy chủ.

### Cờ quan trọng trong DNS response

Một số cờ giúp đọc kết quả truy vấn:

| Cờ | Tên | Ý nghĩa |
|---|---|---|
| `RD` | Recursion Desired | Bên hỏi yêu cầu xử lý đệ quy |
| `RA` | Recursion Available | Máy chủ thông báo nó có cung cấp recursion |
| `AA` | Authoritative Answer | Câu trả lời được đánh dấu có thẩm quyền cho tên được hỏi |
| `TC` | Truncated | Response bị cắt ngắn; bên hỏi có thể cần thử lại qua TCP |
| `AD` | Authenticated Data | Resolver xác nhận dữ liệu đã vượt qua kiểm tra DNSSEC của nó |

`RD` phản ánh yêu cầu của máy khách; `RA` phản ánh khả năng recursion của máy chủ. `AA` nói về thẩm quyền của câu trả lời, không có nghĩa rằng máy chủ đã thực hiện recursion. Một recursive resolver trả lời từ cache thường không đặt `AA`, dù dữ liệu ban đầu đến từ authoritative server. `AD` chỉ có ý nghĩa trong bối cảnh resolver thực hiện xác thực DNSSEC và máy khách tin cậy resolver đó.

## 7. Cache, TTL và câu trả lời phủ định

Nếu mọi truy vấn đều phải đi từ root đến authoritative server, DNS sẽ tạo nhiều lượt trao đổi và tăng tải cho hệ thống phân tán. Cache cho phép recursive resolver giữ RR trong một khoảng thời gian và tái sử dụng kết quả.

**TTL (Time To Live)** là thời gian tính bằng giây mà RR có thể được cache. Khi resolver cache một RR, nó giảm TTL theo thời gian lưu giữ. Khi TTL hết hạn, resolver cần lấy lại dữ liệu trước khi tiếp tục dùng như một câu trả lời mới.

TTL tạo ra sự cân bằng:

- TTL dài giảm số truy vấn lặp và thường giảm độ trễ, nhưng thay đổi trên authoritative zone có thể mất nhiều thời gian hơn mới được phản ánh ở các cache.
- TTL ngắn giúp thay đổi được nhìn thấy sớm hơn, nhưng tăng số truy vấn và tải lên resolver cùng authoritative server.

Thay đổi một bản ghi trên authoritative server không xóa ngay bản sao đã cache ở mọi nơi. Nếu một RR cũ còn TTL, một số người dùng có thể tiếp tục nhận giá trị cũ cho đến khi cache hết hạn. Khi di chuyển dịch vụ, quản trị viên thường hạ TTL trước thời điểm chuyển đổi, chờ TTL cũ hết hạn, rồi mới thay đổi địa chỉ; sau khi ổn định có thể tăng TTL trở lại.

Resolver cũng cache câu trả lời phủ định:

- **NXDOMAIN:** tên được hỏi không tồn tại theo dữ liệu authoritative.
- **NODATA:** tên tồn tại, nhưng không có RRset thuộc loại được hỏi. Response thường có mã kết quả `NOERROR` nhưng phần answer không có loại bản ghi yêu cầu; SOA trong authority section giúp xác định negative cache.

Negative caching giúp giảm truy vấn lặp cho tên không tồn tại hoặc loại RR không có. Theo cơ chế DNS negative caching, thời gian cache câu trả lời phủ định được xác định từ TTL của SOA và trường MINIMUM trong SOA theo quy tắc chuẩn. Điều này cũng giải thích vì sao vừa tạo một bản ghi mới vẫn có thể chưa phân giải được ngay nếu trước đó resolver đã cache NXDOMAIN.

Ngoài cache tại recursive resolver, hệ điều hành, trình duyệt hoặc ứng dụng có thể có cache riêng. Khi chẩn đoán, cần xác định cache nào đang trả lời và có cần xóa cache hay chờ TTL hết hạn hay không.

## 8. DNSSEC: xác thực dữ liệu DNS

DNS truyền thống không tự cung cấp bằng chứng mật mã rằng RR nhận được đúng là dữ liệu được chủ zone ủy quyền. Kẻ tấn công có thể tìm cách giả mạo response hoặc đầu độc cache để khiến người dùng nhận địa chỉ sai.

DNSSEC bổ sung chữ ký số và chuỗi tin cậy cho dữ liệu DNS:

- `DNSKEY` công bố khóa công khai của zone.
- `RRSIG` chứa chữ ký cho một RRset.
- `DS` ở zone cha tạo liên kết xác thực đến khóa của zone con.
- `NSEC` hoặc `NSEC3` cung cấp bằng chứng có thể kiểm tra về việc một tên hoặc RRset không tồn tại.

Resolver xác thực bắt đầu từ trust anchor, thường là khóa gốc DNSSEC, rồi kiểm tra chuỗi từ root qua zone cha đến zone con. Khi chữ ký và chuỗi liên kết hợp lệ, resolver có thể đánh dấu dữ liệu là đã xác thực. Nếu dữ liệu không xác thực được, resolver xác thực thường trả lỗi thay vì chấp nhận dữ liệu giả.

DNSSEC cung cấp xác thực nguồn gốc và tính toàn vẹn của dữ liệu DNS; nó **không mã hóa** nội dung truy vấn và không che giấu tên miền khỏi bên quan sát đường truyền. DNSSEC cũng không chứng minh rằng nội dung tại địa chỉ IP là an toàn hay đáng tin cậy; nó chứng minh dữ liệu DNS đã được ký bởi chuỗi khóa được tin cậy.

## 9. DNS dùng UDP, TCP và các giao thức mã hóa như thế nào?

DNS truyền thống sử dụng cổng 53 trên cả UDP và TCP:

- UDP thường được dùng cho truy vấn và phản hồi thông thường vì chi phí thiết lập thấp.
- TCP được dùng khi cần truyền phản hồi lớn hoặc khi response UDP bị đánh dấu `TC`; TCP cũng được dùng cho các thao tác như zone transfer.
- EDNS(0) cho phép các bên trao đổi khả năng mở rộng, trong đó có kích thước payload UDP mà bên nhận có thể chấp nhận. Nếu phản hồi vẫn quá lớn hoặc không thể truyền phù hợp qua UDP, resolver có thể thử lại qua TCP.

DNS hiện đại còn có các lựa chọn mã hóa đường truyền:

| Giao thức | Cách hoạt động | Ý nghĩa chính |
|---|---|---|
| DNS over TLS (DoT) | Đóng gói DNS trong TLS, thường dùng cổng 853 | Mã hóa trao đổi giữa client và resolver |
| DNS over HTTPS (DoH) | Gửi thông điệp DNS qua HTTPS | Cho phép DNS đi qua hạ tầng HTTPS, thường trên cổng 443 |
| DNS over QUIC (DoQ) | Truyền DNS qua QUIC | Cung cấp kênh DNS mã hóa dựa trên QUIC |

DoT và DoH bảo vệ trao đổi giữa máy khách và resolver được chọn, nhưng không tự động mã hóa mọi chặng từ resolver đến authoritative server theo DNS truyền thống. Resolver vẫn nhìn thấy tên được hỏi. DNSSEC và DNS mã hóa giải quyết hai vấn đề khác nhau: DNSSEC xác thực dữ liệu DNS; DoT/DoH/DoQ bảo vệ kênh truyền đến resolver.

## 10. Chẩn đoán DNS bằng công cụ thực tế

Trên Linux và macOS, `dig` là công cụ hữu ích để gửi truy vấn DNS và xem chi tiết response. Ví dụ:

```bash
# Hỏi địa chỉ IPv4
dig www.example.com A

# Hỏi địa chỉ IPv6
dig www.example.com AAAA

# Hỏi một recursive resolver cụ thể
dig @1.1.1.1 www.example.com A

# Lần theo chuỗi phân giải từ root
dig +trace www.example.com A

# Hỏi trực tiếp authoritative server, không yêu cầu recursion
dig @192.0.2.53 www.example.com A +norecurse

# Hiển thị thông tin DNSSEC trong truy vấn
dig www.example.com A +dnssec

# Tra cứu ngược một địa chỉ IPv4
dig -x 192.0.2.80

# Buộc dùng TCP
dig +tcp www.example.com A
```

Trong ví dụ, `192.0.2.53` là địa chỉ minh họa thuộc dải dành cho tài liệu; hãy thay bằng địa chỉ thật của máy chủ có thẩm quyền đã xác định được. Với Windows, có thể dùng `nslookup` để kiểm tra nhanh:

```powershell
nslookup -type=A www.example.com
nslookup -type=NS example.com
nslookup www.example.com 192.0.2.53
```

Khi đọc kết quả, chú ý status như `NOERROR`, `NXDOMAIN`, phần answer, authority, additional, TTL và các cờ trong header. Với `dig +trace`, quan sát từng referral để biết tên bị dừng ở root, TLD hay authoritative server. Với truy vấn trực tiếp authoritative server, `AA` thường được đặt khi câu trả lời thuộc dữ liệu có thẩm quyền của zone đó.

### Một số tình huống thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Tên miền không phân giải được ở mọi resolver | Sai bản ghi, thiếu delegation hoặc zone chưa được nạp | Kiểm tra `SOA`, `NS`, `A`/`AAAA` và `dig +trace` |
| Một resolver trả địa chỉ cũ, resolver khác trả địa chỉ mới | Cache chưa hết TTL hoặc các máy chủ authoritative chưa đồng bộ | So sánh TTL, truy vấn trực tiếp từng authoritative server |
| Truy vấn nhận `NXDOMAIN` sau khi vừa tạo tên mới | Resolver đang giữ negative cache hoặc tên được tạo sai | Kiểm tra zone authoritative và chờ negative TTL hết hạn |
| Trả `SERVFAIL` | Lỗi truy vấn upstream, lỗi DNSSEC validation, timeout hoặc authoritative server có vấn đề | Dùng `dig +trace`, `dig +dnssec`, so sánh resolver khác và kiểm tra trạng thái authoritative |
| Trình duyệt vào được bằng IP nhưng không bằng tên | Lỗi DNS, cấu hình resolver, cache hoặc search suffix | Kiểm tra phân giải ở hệ điều hành và ứng dụng |
| Một mạng phân giải được, mạng khác không | Split-horizon DNS, VPN, firewall hoặc chính sách resolver khác nhau | So sánh DNS server được cấu hình và truy vấn từ từng mạng |

Không nên kết luận mọi lỗi kết nối đều là lỗi DNS. DNS có thể phân giải đúng địa chỉ nhưng kết nối TCP/QUIC vẫn thất bại do định tuyến, firewall, dịch vụ đích hoặc chứng chỉ TLS. Hãy kiểm tra từng lớp: phân giải tên, khả năng đến địa chỉ, thiết lập kết nối và phản hồi của ứng dụng.

## 11. DNS trong hệ thống phân tán và vận hành dịch vụ

DNS là một hệ thống phân tán theo cả dữ liệu lẫn trách nhiệm quản trị. Root, TLD và các zone của tổ chức được vận hành bởi nhiều đơn vị độc lập. Delegation cho phép mỗi đơn vị thay đổi dữ liệu trong phạm vi của mình mà không cần một cơ sở dữ liệu trung tâm cập nhật mọi tên trên Internet.

Một zone thường có nhiều authoritative name server để tăng khả năng sẵn sàng. Máy chủ phụ có thể nhận bản sao zone qua cơ chế zone transfer như AXFR hoặc IXFR. Các nhà cung cấp DNS quy mô lớn còn có thể dùng anycast để quảng bá cùng một địa chỉ IP từ nhiều điểm hiện diện; mạng định tuyến đưa truy vấn đến một điểm phù hợp theo đường đi hiện tại.

DNS cũng hỗ trợ một số kỹ thuật vận hành:

- **Phân phối tải:** một tên có thể có nhiều bản ghi địa chỉ; resolver hoặc client có thể chọn một địa chỉ trong tập kết quả. Cách chọn thực tế phụ thuộc resolver, client và ứng dụng.
- **Chuyển hướng dịch vụ:** thay đổi RR để đưa tên đến hạ tầng mới. TTL quyết định khoảng thời gian các cache có thể còn giữ địa chỉ cũ.
- **Phân tách nội bộ và công cộng:** split-horizon DNS có thể trả dữ liệu khác nhau tùy mạng hoặc resolver, chẳng hạn tên máy chủ nội bộ chỉ phân giải trong VPN.
- **Phát hiện dịch vụ:** các bản ghi như `SRV` công bố target và port cho một số giao thức ứng dụng.

DNS không phải cơ chế kiểm tra sức khỏe máy chủ theo thời gian thực. Nếu một địa chỉ bị lỗi, bản ghi DNS vẫn có thể tồn tại trong cache cho đến khi TTL hết hạn; việc tự động loại máy chủ hỏng cần thêm hệ thống health check và cơ chế cập nhật dữ liệu phù hợp. Tương tự, nhiều địa chỉ `A`/`AAAA` không bảo đảm mọi client đều phân phối tải đồng đều.

Về hiệu năng, cache giảm số lượt truy vấn và thời gian chờ; TTL ngắn có thể giúp thay đổi nhanh nhưng làm tăng tải; nhiều vòng referral khi cache lạnh làm tăng độ trễ ban đầu. Về độ tin cậy, cần duy trì delegation chính xác, nhiều authoritative server, giám sát đồng bộ zone, bảo vệ tài khoản quản trị và theo dõi lỗi DNSSEC nếu zone có ký.

## 12. Kết nối các khái niệm

Khi một ứng dụng yêu cầu `www.example.com.`, stub resolver chuyển câu hỏi đến recursive resolver. Resolver dùng cache hoặc lần theo hệ thống phân cấp root → TLD → authoritative để tìm RR. Delegation cho phép zone cha giao quyền cho zone con; RR cung cấp dữ liệu; TTL quyết định thời gian cache; DNSSEC cho phép kiểm tra tính xác thực của dữ liệu.

Những cơ chế này liên hệ trực tiếp với các nền tảng hệ thống máy tính:

- DNS dùng giao thức truyền tải và cổng mạng, nên có thể gặp timeout, mất gói, phân mảnh hoặc lỗi định tuyến.
- Cache DNS là một dạng lưu trữ tạm thời có thời hạn; nó cải thiện hiệu năng nhưng tạo ra độ trễ lan truyền khi dữ liệu thay đổi.
- Delegation và authoritative server là ví dụ về phân chia trách nhiệm trong hệ phân tán.
- Nhiều máy chủ tên, zone transfer, anycast và DNSSEC góp phần tăng khả năng sẵn sàng và độ tin cậy.

Khi phân tích một sự cố, hãy xác định trước **máy khách đang hỏi resolver nào**, **resolver đang nhận câu trả lời từ cache hay authoritative server**, và **tên được ủy quyền đến zone nào**. Ba câu hỏi này thường giúp khoanh vùng nhanh lỗi cấu hình, lỗi cache, lỗi delegation hoặc lỗi hạ tầng DNS.
