# Bộ nhớ đệm DNS, TTL, bản ghi âm và độ trễ cập nhật tên

Khi người dùng truy cập www.example.com, máy tính cần tìm địa chỉ IP tương ứng để thiết lập kết nối. Việc hỏi máy chủ DNS cho mọi lần truy cập sẽ tạo thêm độ trễ và tải cho hệ thống tên miền. Vì vậy, các trình phân giải DNS (*DNS resolver*) và một số thành phần ở máy khách lưu câu trả lời trong **bộ nhớ đệm DNS** (*DNS cache*) để tái sử dụng trong một khoảng thời gian.

Thời gian một câu trả lời được phép lưu trong cache thường được điều khiển bởi **TTL** (*Time To Live*). TTL ảnh hưởng trực tiếp tới việc một địa chỉ cũ có thể tiếp tục được trả về bao lâu sau khi bản ghi trên DNS có thẩm quyền được thay đổi. DNS cũng có thể cache câu trả lời phủ định như NXDOMAIN hoặc NODATA; cơ chế này thường được gọi là **negative caching** (bộ nhớ đệm câu trả lời âm).

Bài này thuộc chương **Giao thức ứng dụng** trong lộ trình nền tảng hệ thống máy tính. Người học sẽ hiểu cache DNS hoạt động ở nhiều tầng, phân biệt bản ghi dương và câu trả lời âm, tính TTL còn lại và giải thích vì sao cập nhật DNS không có hiệu lực đồng thời ở mọi nơi.

## 1. DNS phân giải tên miền như thế nào?

DNS (*Domain Name System*) là hệ thống phân tán ánh xạ tên miền và các tên dịch vụ sang thông tin cần thiết để ứng dụng kết nối. Với một truy vấn A, mục tiêu là tìm địa chỉ IPv4 của tên được hỏi; truy vấn AAAA tìm địa chỉ IPv6.

Một ứng dụng thường gọi resolver trên máy cục bộ thông qua thư viện hệ thống hoặc cấu hình mạng. Resolver đệ quy (*recursive resolver*) chịu trách nhiệm tìm câu trả lời bằng cách sử dụng cache hoặc hỏi các máy chủ DNS khác. Khi cache chưa có câu trả lời phù hợp, resolver có thể lần lượt truy vấn:

1. **Root name server:** chỉ đường tới máy chủ quản lý miền cấp cao nhất, chẳng hạn .com.
2. **TLD name server:** chỉ đường tới máy chủ có thẩm quyền của miền, chẳng hạn example.com.
3. **Authoritative name server:** trả lời dữ liệu DNS chính thức cho vùng tên miền đó.

Luồng này là mô hình khái quát. Resolver có thể dùng dữ liệu đã cache, gửi truy vấn song song hoặc áp dụng các tối ưu khác.

~~~mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant Stub as Stub resolver
    participant Rec as Recursive resolver
    participant Root as Root DNS
    participant TLD as TLD DNS
    participant Auth as Authoritative DNS
    App->>Stub: Cần phân giải www.example.com
    Stub->>Rec: Truy vấn A
    Rec->>Rec: Kiểm tra cache
    Rec->>Root: Hỏi hướng đi nếu cache miss
    Root-->>Rec: Referral tới .com
    Rec->>TLD: Hỏi example.com
    TLD-->>Rec: Referral tới authoritative DNS
    Rec->>Auth: Hỏi bản ghi A
    Auth-->>Rec: Câu trả lời và TTL
    Rec-->>Stub: Trả địa chỉ IP
    Stub-->>App: Trả kết quả phân giải
~~~

Máy chủ authoritative lưu dữ liệu có thẩm quyền cho vùng DNS. Resolver đệ quy thường lưu bản sao tạm thời của câu trả lời để phục vụ các truy vấn sau mà không phải thực hiện lại toàn bộ quá trình.

## 2. Bản ghi DNS và TTL

Một bản ghi DNS (*resource record*, RR) có các thành phần cơ bản như tên, kiểu, TTL, lớp và dữ liệu. Trong vùng DNS, các bản ghi thường được quản lý theo nhóm cùng tên và kiểu, gọi là **RRset**.

Ví dụ rút gọn:

~~~text
www.example.com.  300  IN  A     203.0.113.10
www.example.com.  300  IN  AAAA  2001:db8::10
~~~

Trong ví dụ:

- www.example.com. là tên được khai báo.
- 300 là TTL, đơn vị giây.
- IN là lớp Internet.
- A và AAAA là kiểu bản ghi.
- Phần cuối là dữ liệu địa chỉ IPv4 hoặc IPv6.

Các địa chỉ trong ví dụ thuộc dải dành cho tài liệu minh họa, không phải địa chỉ máy chủ thật.

**TTL** cho biết một resolver có thể giữ câu trả lời trong cache tối đa bao lâu kể từ khi nhận được câu trả lời đó, theo chính sách và quy tắc DNS áp dụng. Với TTL 300 giây, resolver có thể sử dụng dữ liệu đã cache trong tối đa khoảng 5 phút trước khi cần xác thực lại bằng truy vấn mới.

TTL không phải thời gian tồn tại của máy chủ hay tên miền. Nó cũng không phải cam kết rằng cache sẽ giữ dữ liệu đủ toàn bộ khoảng thời gian đó: resolver có thể loại bỏ mục cache sớm do thiếu bộ nhớ hoặc chính sách nội bộ.

### TTL được tính giảm như thế nào?

Giả sử authoritative DNS trả về TTL 300 giây. Một resolver nhận câu trả lời và cache lại. Sau 120 giây, TTL còn lại xấp xỉ:

\[
TTL_{\text{còn lại}}=300-120=180\text{ giây}.
\]

Nếu resolver khác hỏi resolver thứ nhất ở thời điểm này, câu trả lời chuyển tiếp thường mang TTL còn lại thay vì bắt đầu lại từ 300 giây. TTL giảm theo thời gian kể từ lúc cache nhận dữ liệu.

~~~mermaid
flowchart LR
    A["Authoritative trả TTL 300 s"] --> B["Resolver cache: 300 s"]
    B --> C["Sau 120 s: còn 180 s"]
    C --> D["Sau thêm 100 s: còn 80 s"]
    D --> E["Hết TTL: cần phân giải lại"]
~~~

TTL là giới hạn cache, không phải lịch hẹn chính xác cho mọi máy khách. Một số ứng dụng có cache riêng, resolver có thể áp dụng giới hạn tối thiểu/tối đa, và một số hệ thống có cơ chế phục vụ dữ liệu cũ trong tình huống đặc biệt.

## 3. Cache DNS tồn tại ở nhiều tầng

Một câu trả lời DNS có thể được lưu ở nhiều nơi:

- **Cache trong ứng dụng hoặc runtime:** trình duyệt, JVM hoặc thư viện ứng dụng có thể có chính sách cache riêng.
- **Cache của hệ điều hành hoặc stub resolver:** dịch vụ phân giải tên cục bộ có thể lưu câu trả lời.
- **Cache của recursive resolver:** resolver do doanh nghiệp, ISP hoặc nhà cung cấp DNS công cộng vận hành thường cache dữ liệu cho nhiều máy khách.
- **Cache ở các lớp trung gian:** proxy, thiết bị mạng hoặc dịch vụ phân giải chuyên dụng có thể có chính sách riêng.

~~~mermaid
flowchart TD
    APP["Ứng dụng / trình duyệt"]
    OS["Cache OS / stub resolver"]
    REC["Recursive resolver"]
    AUTH["Authoritative DNS"]
    APP -->|"Cache miss"| OS
    OS -->|"Cache miss"| REC
    REC -->|"Cache miss"| AUTH
    AUTH --> REC --> OS --> APP
~~~

Mỗi tầng có thể nhận câu trả lời ở thời điểm khác nhau và giữ cache theo chính sách riêng. Vì thế, hai máy tính cùng mạng có thể tạm thời nhận kết quả khác nhau nếu một máy còn cache cũ còn máy kia đã hỏi lại authoritative DNS.

Việc xóa cache trên máy tính chỉ tác động tới những tầng mà người dùng hoặc quản trị viên kiểm soát. Xóa cache trình duyệt không nhất thiết xóa cache hệ điều hành; xóa cache hệ điều hành cũng không xóa cache của recursive resolver bên ngoài.

## 4. Bộ nhớ đệm câu trả lời dương: A, AAAA và CNAME

**Positive caching** là lưu câu trả lời cho một tên hoặc loại bản ghi đã tồn tại. Ví dụ:

- Truy vấn A cho app.example.com trả về một địa chỉ IPv4.
- Truy vấn AAAA trả về một địa chỉ IPv6.
- Truy vấn CNAME cho biết một tên là bí danh của tên chuẩn khác.

Ví dụ một chuỗi CNAME:

~~~text
shop.example.com.       300 IN CNAME edge.cdn.example.net.
edge.cdn.example.net.   120 IN A     203.0.113.25
~~~

Resolver cần lưu ý TTL của từng RRset trong chuỗi. TTL 300 giây của CNAME và TTL 120 giây của A là hai giá trị riêng. Việc cache bí danh không tự động làm cho địa chỉ A ở đích có cùng thời hạn cache.

Một tên có thể có nhiều bản ghi A hoặc AAAA. Resolver cache dữ liệu theo tên, kiểu, lớp và các yếu tố liên quan; ứng dụng có thể nhận một hoặc nhiều địa chỉ tùy truy vấn và chính sách. Khi thay đổi một địa chỉ trong RRset, cần xem TTL của cả RRset và hành vi của resolver.

## 5. Bộ nhớ đệm câu trả lời âm (negative caching)

DNS không chỉ trả lời rằng một tên hoặc loại bản ghi tồn tại. Nó cũng có thể trả lời phủ định. **Negative caching** là việc resolver lưu câu trả lời phủ định trong một khoảng thời gian để tránh lặp lại những truy vấn chắc chắn không có kết quả theo thông tin hiện tại.

Hai trường hợp quan trọng:

- **NXDOMAIN:** tên miền hoặc tên được hỏi không tồn tại theo dữ liệu authoritative. Ví dụ truy vấn missing.example.com và nhận câu trả lời rằng tên đó không tồn tại.
- **NODATA:** tên tồn tại, nhưng không có bản ghi thuộc kiểu được hỏi. Ví dụ api.example.com có bản ghi A nhưng truy vấn AAAA không có dữ liệu AAAA.

NXDOMAIN và NODATA không giống nhau. NXDOMAIN phủ định sự tồn tại của tên; NODATA phủ định sự tồn tại của một kiểu dữ liệu tại tên đó. Sự phân biệt này quan trọng vì một tên có thể có A nhưng không có AAAA.

~~~mermaid
flowchart TD
    Q["Resolver nhận truy vấn DNS"] --> R{"Authoritative trả lời gì?"}
    R -->|"Có RRset"| POS["Positive answer"]
    R -->|"NXDOMAIN"| NX["Tên không tồn tại"]
    R -->|"NODATA"| ND["Tên có tồn tại, thiếu kiểu RR được hỏi"]
    POS --> PC["Cache dữ liệu dương theo TTL"]
    NX --> NC["Cache câu trả lời âm"]
    ND --> NC
~~~

### TTL của câu trả lời âm

Negative caching được mô tả trong RFC 2308. Trong trường hợp chuẩn, resolver xác định thời gian cache âm dựa trên thông tin SOA (*Start of Authority*) trong phần Authority của câu trả lời. TTL âm được giới hạn bởi giá trị nhỏ hơn giữa TTL của bản ghi SOA và trường MINIMUM trong SOA:

\[
TTL_{\text{negative}}=\min(TTL_{\text{SOA}},SOA.MINIMUM).
\]

Giá trị này được dùng làm negative TTL theo quy tắc của RFC 2308. Các resolver có thể áp dụng giới hạn cục bộ tối thiểu hoặc tối đa theo cấu hình và triển khai.

Ví dụ giả định:

~~~text
example.com.  900 IN SOA ns1.example.com. hostmaster.example.com. (
    2026112901 3600 600 1209600 300
)
~~~

Trong ví dụ, TTL của SOA là 900 giây và SOA.MINIMUM là 300 giây, nên negative TTL theo công thức là 300 giây. Đây là ví dụ cấu trúc dữ liệu để minh họa; giá trị SOA thực tế phải lấy từ vùng DNS đang quản lý.

### Vì sao negative caching có thể làm tên mới chưa truy cập được?

Giả sử lúc 09:00, một máy khách hỏi new-app.example.com. Tên chưa được tạo nên resolver nhận NXDOMAIN và cache câu trả lời âm trong 300 giây. Đến 09:01, quản trị viên tạo bản ghi A cho tên đó. Máy khách vẫn có thể nhận NXDOMAIN từ resolver cho tới khi mục negative cache hết hạn hoặc bị xóa theo chính sách resolver.

Đây là lý do việc tạo bản ghi mới đôi khi không có hiệu lực ngay với người dùng đã hỏi tên đó trước khi bản ghi được tạo.

## 6. TTL và độ trễ cập nhật tên miền

Khi quản trị viên thay đổi bản ghi tại authoritative DNS, câu trả lời mới không nhất thiết xuất hiện ngay tại mọi máy khách. Có một số nguyên nhân độc lập:

1. **Cache dương cũ:** resolver đã lưu địa chỉ trước khi thay đổi và còn TTL.
2. **Cache âm cũ:** resolver đã lưu NXDOMAIN hoặc NODATA trước khi tên/bản ghi được tạo.
3. **Đồng bộ authoritative:** các máy chủ authoritative chính và phụ có thể chưa nhận cùng phiên bản dữ liệu.
4. **Cache ở nhiều tầng:** trình duyệt, hệ điều hành, recursive resolver và dịch vụ trung gian có thể có dữ liệu được lưu riêng.
5. **Delegation và glue:** thay đổi NS hoặc địa chỉ máy chủ DNS có thể chịu TTL của bản ghi NS, glue và dữ liệu ở vùng cha.
6. **Chính sách resolver:** một số resolver áp dụng TTL tối thiểu/tối đa hoặc có chế độ phục vụ dữ liệu cũ khi máy chủ authoritative tạm thời không phản hồi.

~~~mermaid
flowchart TD
    UPDATE["Quản trị viên thay đổi zone"] --> AUTH["Authoritative DNS cập nhật"]
    AUTH --> REPL{"Các authoritative đã đồng bộ?"}
    REPL -->|"Chưa"| MIX["Có thể nhận câu trả lời khác nhau"]
    REPL -->|"Rồi"| CACHE["Resolver vẫn có thể giữ cache cũ"]
    MIX --> CACHE
    CACHE --> TTL{"TTL cũ đã hết?"}
    TTL -->|"Chưa"| OLD["Có thể tiếp tục trả dữ liệu cũ"]
    TTL -->|"Rồi"| REFRESH["Resolver hỏi lại"]
    REFRESH --> NEW["Nhận dữ liệu mới"]
~~~

Trong thực tế, người ta thường gọi quá trình này là **DNS propagation** (lan truyền cập nhật DNS). Cụm từ này dễ gây hiểu nhầm: DNS không phát một thông báo bắt buộc tới mọi cache để tất cả đổi cùng lúc. Cập nhật được đưa lên các authoritative server, còn cache ở nơi khác sẽ hết hạn theo TTL hoặc được làm mới theo cơ chế riêng.

Vì vậy, propagation không có một thời lượng cố định cho mọi lần thay đổi. Nếu chỉ thay đổi một bản ghi A có TTL 300 giây và mọi authoritative đã đồng bộ, phần lớn resolver tuân thủ TTL có thể dùng dữ liệu mới sau khi cache cũ hết hạn. Nhưng nếu thay đổi delegation, có cache âm, nhiều tầng cache hoặc resolver giữ dữ liệu cũ theo chính sách, thời gian quan sát có thể dài hơn.

## 7. Hạ TTL trước khi chuyển địa chỉ dịch vụ

Giả sử một website chuyển từ máy chủ cũ sang máy chủ mới. Nếu TTL hiện tại là 86.400 giây (24 giờ), một resolver vừa cache địa chỉ cũ có thể tiếp tục dùng nó gần một ngày sau khi quản trị viên thay đổi bản ghi.

Một quy trình cutover thường dùng:

1. **Chuẩn bị trước:** giảm TTL của bản ghi cần thay đổi, ví dụ từ 86.400 giây xuống 300 giây.
2. **Chờ TTL cũ hết hạn:** cần đợi ít nhất thời hạn cache theo TTL cũ để các resolver đã giữ giá trị cũ có cơ hội hết hạn.
3. **Thực hiện chuyển đổi:** thay địa chỉ hoặc đích CNAME sang hạ tầng mới.
4. **Kiểm tra:** truy vấn nhiều recursive resolver và authoritative server để xác nhận kết quả.
5. **Theo dõi:** giữ dịch vụ cũ hoạt động trong khoảng chuyển tiếp phù hợp nếu ứng dụng cho phép.
6. **Khôi phục TTL:** sau khi hệ thống ổn định, có thể tăng TTL để giảm tải truy vấn DNS.

Việc hạ TTL ngay trước thời điểm đổi địa chỉ không làm các cache đã nhận TTL cũ tự động đổi sang TTL thấp. Những mục cache cũ tiếp tục dùng thời hạn đã nhận ban đầu. Vì vậy phải hạ TTL và chờ trước khi thực hiện thay đổi thực tế.

Ví dụ:

| Thời điểm | Hành động | Ý nghĩa |
|---|---|---|
| T - 24 giờ | TTL cũ là 86.400 giây | Cache có thể giữ địa chỉ cũ tối đa 24 giờ |
| T - 24 giờ | Giảm TTL xuống 300 giây | Authoritative bắt đầu trả TTL mới |
| T - 24 giờ đến T | Chờ ít nhất TTL cũ | Cho cache cũ hết hạn dần |
| T | Đổi địa chỉ đích | Resolver mới hỏi sẽ nhận dữ liệu mới |
| Sau T | Theo dõi và tăng TTL khi ổn định | Giảm số lần truy vấn về sau |

Các mốc là minh họa. Khi triển khai cần tính cả TTL của CNAME, A/AAAA, NS, glue, negative cache và chính sách của resolver liên quan.

## 8. Thay đổi bản ghi A, AAAA, CNAME và delegation

Không phải mọi thay đổi DNS đều có cùng phạm vi:

- **Thay A hoặc AAAA:** thay địa chỉ IPv4 hoặc IPv6 của một tên. Cache của đúng RRset đó là yếu tố trực tiếp, nhưng cache CNAME ở phía trước và cache ứng dụng cũng có thể ảnh hưởng.
- **Thay CNAME:** thay đích của bí danh. Resolver cần làm mới CNAME; sau đó còn cần phân giải bản ghi của tên đích.
- **Tạo tên mới:** resolver có thể đang giữ NXDOMAIN cho tên đó.
- **Thêm kiểu bản ghi mới:** resolver có thể đang giữ NODATA cho kiểu đó, dù tên đã tồn tại.
- **Thay NS/delegation:** cache của vùng cha, NS và glue có thể khiến resolver tiếp tục truy vấn máy chủ DNS cũ.

Ví dụ, www.example.com là CNAME trỏ tới edge.cdn.example.net. Khi thay A ở tên đích, resolver có thể vẫn dùng CNAME đã cache nhưng sẽ cần cập nhật RRset A ở đích theo TTL của nó. Nếu thay chính CNAME, TTL của CNAME quyết định khoảng cache bí danh cũ có thể còn được sử dụng.

Đặc biệt, khi đổi nameserver cho cả miền, cần phối hợp cập nhật ở registrar/parent zone và cấu hình zone trên authoritative mới. Chỉ sửa NS trong zone con chưa chắc làm resolver bên ngoài tìm được máy chủ mới nếu delegation ở vùng cha vẫn trỏ tới máy chủ cũ.

## 9. TTL bằng 0 và các giới hạn của TTL

TTL bằng 0 thường được dùng để yêu cầu resolver không lưu câu trả lời trong cache sau giao dịch hiện tại. Điều này có thể hữu ích cho dữ liệu cần thay đổi nhanh, nhưng làm tăng số truy vấn và phụ thuộc vào cách các resolver, ứng dụng triển khai chính sách.

Một số giới hạn cần nhớ:

- Resolver có thể đặt TTL tối thiểu hoặc tối đa theo chính sách.
- Ứng dụng có thể giữ kết quả lâu hơn hoặc ngắn hơn TTL DNS theo cache riêng.
- Một cache có thể bị loại bỏ trước khi hết TTL do áp lực bộ nhớ.
- Một số resolver hỗ trợ *serve stale*, tức tạm thời trả dữ liệu đã hết TTL khi authoritative không truy cập được, theo điều kiện và chính sách cụ thể.
- TTL không bảo đảm các authoritative server đã đồng bộ dữ liệu mới.

Do đó, TTL là tham số quan trọng nhưng không phải công cụ duy nhất để bảo đảm một thay đổi DNS xuất hiện đúng thời điểm trên toàn hệ thống.

## 10. Quan sát cache DNS bằng công cụ

Có thể dùng dig để truy vấn resolver hoặc authoritative server và quan sát TTL còn lại. Ví dụ:

~~~sh
# Hỏi recursive resolver công cộng về bản ghi A
dig @1.1.1.1 www.example.com A

# Hỏi authoritative server trực tiếp; thay địa chỉ bằng máy chủ có thẩm quyền thực tế
dig @<authoritative-ip> www.example.com A +norecurse

# Xem quá trình phân giải từ root tới authoritative
dig +trace www.example.com A
~~~

Trong phần ANSWER, trường TTL cho biết thời gian còn lại theo phản hồi của resolver. Nếu truy vấn cùng resolver hai lần cách nhau một khoảng thời gian, TTL thường giảm tương ứng nếu mục cache vẫn tồn tại và resolver không làm mới dữ liệu giữa hai lần.

Để điều tra câu trả lời âm:

~~~sh
dig missing.example.com A
dig existing.example.com AAAA
~~~

Hãy quan sát mã phản hồi (NXDOMAIN hoặc NOERROR nhưng không có RRset phù hợp), phần AUTHORITY và bản ghi SOA nếu có. Không nên chỉ nhìn phần ANSWER trống rồi kết luận tên không tồn tại: NODATA cũng có thể trả về không có bản ghi trong ANSWER.

### Xóa cache cục bộ

Trên một số hệ thống:

~~~powershell
ipconfig /flushdns
~~~

~~~sh
resolvectl flush-caches
~~~

Các lệnh này chỉ tác động tới cache cục bộ mà dịch vụ tương ứng quản lý. Chúng không xóa cache trên recursive resolver của ISP, DNS công cộng, máy chủ authoritative hoặc cache riêng của mọi ứng dụng. Trình duyệt có thể cần thao tác riêng hoặc khởi động lại tùy nền tảng.

## 11. Ví dụ phân tích một tình huống cập nhật DNS

Giả sử tên api.example.com đang trỏ tới 203.0.113.10 với TTL 600 giây. Một recursive resolver cache câu trả lời lúc 10:00. Quản trị viên đổi bản ghi trên authoritative sang 203.0.113.20 lúc 10:02.

Resolver đã cache lúc 10:00 có thể tiếp tục trả 203.0.113.10 cho tới khoảng 10:10, nếu không có chính sách đặc biệt hoặc cache bị loại bỏ sớm. Một resolver chưa từng hỏi tên này sau 10:02 có thể hỏi authoritative và nhận ngay địa chỉ mới. Vì thế hai người dùng có thể thấy kết quả khác nhau trong khoảng chuyển tiếp.

Một tình huống khác: lúc 10:00, resolver nhận NXDOMAIN cho new-api.example.com với negative TTL 300 giây. Quản trị viên tạo bản ghi A lúc 10:01. Resolver đã cache NXDOMAIN có thể tiếp tục trả câu trả lời âm tới khoảng 10:05, dù authoritative hiện đã có bản ghi mới.

Hai tình huống cho thấy cần phân biệt:

- Cache dương cũ giữ một địa chỉ đã từng tồn tại.
- Cache âm giữ kết luận tên hoặc kiểu bản ghi chưa tồn tại.
- Resolver chưa có cache sẽ hỏi lại và có thể nhận dữ liệu mới ngay khi authoritative sẵn sàng.

## 12. Các nhầm lẫn thường gặp

1. **Cho rằng TTL là thời gian máy chủ authoritative giữ bản ghi.** TTL là thời hạn cache của câu trả lời; dữ liệu trong zone authoritative được quản lý theo cơ chế khác.
2. **Cho rằng TTL bắt đầu lại khi câu trả lời được chuyển qua resolver khác.** Resolver thường chuyển TTL còn lại, không mặc nhiên đặt lại TTL gốc.
3. **Cho rằng DNS propagation là thông báo đẩy tới mọi cache.** Phần lớn cache tự hết hạn hoặc làm mới theo TTL và chính sách riêng.
4. **Cho rằng đổi A record sẽ lập tức ảnh hưởng mọi người dùng.** Cache cũ ở nhiều tầng có thể còn hiệu lực.
5. **Cho rằng NXDOMAIN và NODATA giống nhau.** Một trường hợp phủ định tên, trường hợp kia phủ định kiểu bản ghi.
6. **Cho rằng chỉ bản ghi A mới có TTL.** Các RRset khác như AAAA, CNAME, NS và SOA cũng có TTL hoặc tham số liên quan.
7. **Cho rằng xóa cache trên laptop sẽ xóa cache DNS toàn Internet.** Thao tác cục bộ không điều khiển recursive resolver bên ngoài.
8. **Cho rằng TTL 0 bảo đảm mọi thành phần không cache.** Ứng dụng và resolver có thể có chính sách riêng.
9. **Cho rằng thay đổi zone đã xong khi một authoritative server trả dữ liệu mới.** Cần xác nhận các authoritative server và delegation liên quan đã đồng bộ.

## 13. Quy trình xử lý khi người dùng thấy địa chỉ DNS cũ

Khi một người dùng vẫn truy cập máy chủ cũ sau khi thay đổi DNS, hãy kiểm tra theo thứ tự:

1. **Xác định tên và kiểu bản ghi:** đang kiểm tra A, AAAA, CNAME hay NS?
2. **Hỏi authoritative trực tiếp:** xác nhận dữ liệu mới đã có trên các máy chủ có thẩm quyền.
3. **Kiểm tra delegation:** nếu đổi nameserver, xác nhận NS và glue ở vùng cha.
4. **Hỏi recursive resolver:** so sánh TTL còn lại và câu trả lời từ nhiều resolver.
5. **Kiểm tra negative cache:** nếu tên vừa được tạo, xem trước đó có NXDOMAIN hoặc NODATA được cache không.
6. **Kiểm tra cache cục bộ:** OS, trình duyệt, runtime hoặc ứng dụng có thể giữ kết quả riêng.
7. **Đối chiếu thời gian:** so sánh thời điểm thay đổi với TTL cũ, negative TTL và TTL của các mắt xích CNAME/delegation.
8. **Kiểm tra chính sách đặc biệt:** serve-stale, TTL clamp hoặc cache nội bộ của nền tảng.

Chỉ sau khi xác định tầng nào đang trả dữ liệu cũ mới nên quyết định xóa cache, chờ TTL hay điều chỉnh cấu hình. Việc đổi TTL mới không thể rút ngắn thời hạn của các mục cache đã nhận TTL cũ.

## 14. Ghi nhớ

DNS cache lưu câu trả lời để giảm truy vấn và độ trễ. TTL giới hạn thời gian cache; TTL còn lại thường giảm dần khi dữ liệu được chuyển qua các resolver. Positive caching lưu các RRset có câu trả lời như A, AAAA và CNAME. Negative caching lưu câu trả lời phủ định như NXDOMAIN hoặc NODATA, với thời hạn được xác định từ thông tin SOA theo quy tắc DNS.

Độ trễ cập nhật tên xuất hiện vì các authoritative server, resolver đệ quy, hệ điều hành và ứng dụng không nhất thiết làm mới dữ liệu cùng lúc. Khi chuyển dịch vụ, cần hạ TTL đủ sớm, chờ cache cũ hết hạn, kiểm tra cả câu trả lời dương lẫn âm và xác nhận delegation nếu có thay đổi nameserver. **Hiểu TTL ở từng tầng giúp dự đoán thời điểm người dùng nhìn thấy dữ liệu DNS mới và xử lý chính xác tình trạng còn nhận địa chỉ cũ.**
