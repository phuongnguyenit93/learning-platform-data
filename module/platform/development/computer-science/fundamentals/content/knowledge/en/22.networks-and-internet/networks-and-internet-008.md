# DNS và quá trình phân giải tên

Khi người học mở địa chỉ `https://learn.academy.example/courses/71`, trình duyệt phải xác định **nơi cần kết nối** trước khi gửi yêu cầu HTTP. Người dùng nhớ một tên dễ đọc, nhưng tầng mạng thường cần địa chỉ IP và các thông tin kết nối. **Domain Name System (DNS)** là hệ thống phân tán giúp tìm bản ghi liên quan tới tên miền, đặc biệt bản ghi ánh xạ tên sang địa chỉ IPv4/IPv6.

DNS không đơn giản là một bảng duy nhất có sẵn ở mọi máy. Nó gồm **cấu trúc tên phân cấp**, **cơ chế ủy quyền vùng (delegation)**, **máy chủ có thẩm quyền**, **resolver đệ quy**, **các bộ nhớ đệm**, **giao thức truy vấn/phản hồi** và những quy tắc để hạn chế lỗi, giả mạo, rò rỉ thông tin. Từ một truy vấn tên duy nhất có thể xuất hiện nhiều truy vấn đến các máy khác nhau, hoặc **không có truy vấn ra Internet nào** nếu kết quả còn trong cache.

Bài thuộc chương **Mạng và Internet** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Ta liên kết cách biểu diễn ký tự và byte, cấu trúc cây, thuật toán tra cứu, caching, tính đúng của dữ liệu, tiến trình hệ điều hành, TCP/UDP, HTTP/TLS và thiết kế hệ thống. Những tên dưới đuôi `.example` và những địa chỉ `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` dùng trong bài chỉ **minh họa tài liệu**, không phải máy chủ đang hoạt động để thử kết nối.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích DNS giải quyết bài toán gì và phân biệt **tên miền**, **URL**, **địa chỉ IP**, **cổng** và **dịch vụ**.
2. Mô tả cây tên miền từ **gốc `.`**, TLD, nhãn (*label*) đến **FQDN** và **vùng DNS (zone)**.
3. Phân biệt **stub resolver**, **recursive resolver**, **caching resolver** và **authoritative name server**.
4. Diễn giải một lần phân giải tên qua **cache → root → TLD → máy chủ có thẩm quyền**, bao gồm các bước **ủy quyền** và **glue** khi cần.
5. Đọc được các bản ghi **A, AAAA, CNAME, NS, SOA, MX, TXT, PTR, SRV, CAA, HTTPS/SVCB** ở mức sử dụng phổ biến.
6. Hiểu cách **TTL**, cache dương, cache âm, **NXDOMAIN**, **NODATA**, `SERVFAIL` và timeout tác động tới sự cố thực tế.
7. Phân biệt truy vấn DNS qua **UDP/TCP**, **EDNS(0)**, DNSSEC, DNS over TLS và DNS over HTTPS.
8. Hiểu DNSSEC xác thực nguồn gốc/tính toàn vẹn dữ liệu DNS ra sao và vì sao **DNSSEC không mã hóa truy vấn**.
9. Dùng `dig`, `nslookup`, `getent`, `Resolve-DnsName` và Python `socket.getaddrinfo` để đặt câu hỏi chẩn đoán có mục tiêu.
10. Thiết kế đường truy cập tên cho dịch vụ web/API và ứng phó với thay đổi IP, CDN, cache, lỗi DNS, rủi ro bảo mật.

## 1. DNS là gì, không phải là gì?

DNS là hệ thống cơ sở dữ liệu phân tán và giao thức tra cứu **bản ghi tài nguyên (resource records, RR)** được tổ chức theo tên phân cấp. Một bản ghi có thể chứa địa chỉ IP, tên máy chủ thư điện tử, máy chủ tên có thẩm quyền, khóa DNSSEC hoặc metadata dịch vụ.

### 1.1. Tên miền không đồng nghĩa địa chỉ IP

Một tên như `api.academy.example.` có thể:

- Có **nhiều bản ghi A** (nhiều IPv4) và **AAAA** (nhiều IPv6).
- Trỏ qua **CNAME** tới một tên khác rồi mới có địa chỉ.
- Thay đổi kết quả theo thời gian, vị trí hỏi hoặc chính sách của authoritative DNS.
- Không có A/AAAA nhưng vẫn tồn tại với bản ghi loại khác.

Một IP cũng có thể phục vụ **nhiều tên miền**. Máy chủ HTTPS dùng các thông tin ở tầng trên như SNI và HTTP `Host`/`:authority` để quyết định ứng dụng và chứng chỉ liên quan.

### 1.2. DNS không phải công cụ tìm kiếm

DNS không tìm trang có nội dung «bài tập cấu trúc dữ liệu». Nó trả lời câu hỏi cụ thể như «bản ghi A của tên này là gì?» theo dữ liệu và quy tắc của DNS. Việc lập chỉ mục nội dung web thuộc công cụ tìm kiếm.

### 1.3. DNS không trực tiếp trả toàn bộ URL

Phân tích URL:

```text
https://learn.academy.example:8443/courses/71?lang=vi
└─scheme─┘└─────host─────────┘└port┘└────path/query─────┘
```

Thông thường, DNS tra cứu **host** `learn.academy.example`. `https` xác định giao thức ứng dụng và bảo mật; `8443` là cổng tường minh; `/courses/71?lang=vi` là đường dẫn và tham số do máy chủ HTTP xử lý. Bản ghi A/AAAA không chứa các đường dẫn này.

Một số loại bản ghi dành cho dịch vụ như **SRV** hoặc **HTTPS/SVCB** có thể cung cấp thông tin điểm cuối hoặc tham số kết nối trong phạm vi giao thức hỗ trợ, nhưng **DNS không thay thế việc xử lý URL và HTTP**.

### 1.4. DNS là dịch vụ phân giải, không bảo đảm dịch vụ đích sống

DNS trả một địa chỉ hợp lệ theo chính sách bản ghi, nhưng máy tại địa chỉ đó có thể:

- Không mở cổng mà ứng dụng cần.
- Đang bảo trì hoặc quá tải.
- Không có chứng chỉ TLS phù hợp tên.
- Trả HTTP 404, 500 hoặc từ chối truy cập.

Vì thế **DNS tra cứu thành công ≠ kết nối TCP thành công ≠ TLS thành công ≠ HTTP thành công ≠ nghiệp vụ thành công**.

## 2. Cấu trúc tên miền: gốc, nhãn và FQDN

DNS xây dựng một không gian tên dạng cây, trong đó các nhãn được phân cách bằng dấu chấm.

```text
                          . (root)
                          │
                       example
                          │
                       academy
                      ┌───┴────────┐
                    learn         api
                      │
                    www (nếu có)
```

Trong `api.academy.example.`:

- `.` ở cuối biểu thị **gốc DNS**.
- `example` là nhãn phía dưới gốc.
- `academy` là nhãn con của `example`.
- `api` là nhãn con của `academy.example.`.

Tên được đọc theo thứ tự **nhãn cụ thể nhất trước**, ngược hướng ta đi từ gốc xuống cây.

### 2.1. FQDN và dấu chấm cuối

**Fully Qualified Domain Name (FQDN)** xác định tên đầy đủ trong cây DNS, thường biểu diễn bằng dấu chấm cuối:

```text
api.academy.example.
```

Trình duyệt/người dùng thường bỏ dấu chấm cuối và vẫn phân giải đúng tên tuyệt đối nhờ cơ chế hệ thống. Nhưng trong **zone file, công cụ và cấu hình DNS**, dấu chấm cuối có thể phân biệt một **tên tuyệt đối** với tên cần ghép thêm origin.

### 2.2. Tên tương đối và search suffix

Khi người dùng nhập `printer` hoặc `api`, resolver hệ điều hành có thể áp dụng danh sách hậu tố tìm kiếm nội bộ, ví dụ thử `api.internal.academy.example.`. Thứ tự và điều kiện thử phụ thuộc **chính sách resolver, hệ điều hành và cấu hình**.

Không nên giả định mọi truy vấn `api` đều gửi trực tiếp tới gốc Internet, cũng không nên dùng search suffix cho các hệ thống yêu cầu tên dịch vụ tuyệt đối đáng tin.

### 2.3. Ký tự và giới hạn biểu diễn

Mỗi **label** trong định dạng DNS truyền thống có giới hạn **63 octet**. Một tên DNS ở dạng wire có giới hạn tổng chiều dài **255 octet** gồm nhãn và mã hóa độ dài; vì thế số ký tự hiển thị tối đa phụ thuộc dạng biểu diễn. Quy tắc đặt nhãn cho **hostname** có các ràng buộc thực tế riêng, không phải mọi ký tự có thể xuất hiện trong bất kỳ tên dịch vụ/hostname tùy ý.

DNS truyền thống không phân biệt chữ hoa/chữ thường của các chữ cái ASCII khi so khớp tên, dù một số trường tên trong phản hồi có thể giữ lại dạng chữ ở những hoàn cảnh nhất định.

### 2.4. Tên miền quốc tế hóa (IDN)

Người dùng có thể nhập tên có Unicode. Các ứng dụng và thư viện hỗ trợ **IDNA** chuyển những nhãn phù hợp sang dạng ASCII được DNS sử dụng, thường bắt đầu bằng `xn--` khi cần mã hóa Punycode.

Không nên tự viết một phép `lower()` hoặc thay ký tự Unicode tùy tiện rồi coi đó là quy trình IDNA đúng. Những chi tiết chuẩn hóa, tính hợp lệ, hiển thị và chống tên giống nhau (*homograph*) thuộc chính sách/tiêu chuẩn liên quan.

## 3. Cây tên miền khác ranh giới quản lý một zone

**Domain** là một phần của không gian tên phân cấp. **Zone** là phạm vi dữ liệu DNS mà một tập máy chủ **có thẩm quyền** quản lý trong một đơn vị ủy quyền tương ứng.

### 3.1. Một domain có thể chứa nhiều zone con

Ví dụ:

```text
academy.example.
├── learn.academy.example.
├── api.academy.example.
└── lab.academy.example.
    └── host1.lab.academy.example.
```

Nhóm quản trị có thể giữ `learn` và `api` trong cùng zone `academy.example.`, nhưng **ủy quyền** `lab.academy.example.` sang những authoritative server khác. Khi đó, ranh giới **zone** không nhất thiết trùng với toàn bộ cây domain.

### 3.2. Vì sao phân cấp giúp Internet mở rộng?

Một máy chủ không cần biết tất cả bản ghi trên Internet. Nó chỉ cần biết **nơi hỏi tiếp** hoặc phần dữ liệu mình có thẩm quyền. Root giúp tìm TLD; TLD giúp tìm zone đã được ủy quyền; zone có thẩm quyền trả những bản ghi thuộc phạm vi nó quản lý.

Khả năng **phân tán trách nhiệm** là nền tảng cho Internet có rất nhiều tên miền hoạt động độc lập.

### 3.3. Authority không đồng nghĩa được mọi người tin tuyệt đối

Máy chủ **authoritative** là nguồn trả lời có thẩm quyền theo chuỗi ủy quyền DNS, không tự đồng nghĩa phản hồi đã được **xác thực bằng mật mã**. Tính toàn vẹn và nguồn gốc dữ liệu có thể được bảo vệ bằng **DNSSEC** trong những chuỗi được ký/xác thực đúng; chính sách và lòng tin của resolver vẫn quan trọng.

## 4. Những thành phần tham gia phân giải tên

| Thành phần | Trách nhiệm | Điểm cần nhớ |
| --- | --- | --- |
| **Ứng dụng** | Hỏi địa chỉ/endpoint phục vụ kết nối | Thường gọi API hệ điều hành, không phải tự hỏi root |
| **Stub resolver** | Nhận yêu cầu ứng dụng, gửi câu hỏi theo cấu hình máy | Thường nhờ recursive resolver thực hiện phần việc lớn |
| **OS/local caching resolver** | Áp dụng hosts/cache/search policy và quản lý truy vấn theo OS | Không phải mọi máy có cùng thứ tự hoặc cùng tầng cache |
| **Recursive resolver** | Trả lời yêu cầu đệ quy bằng cache hoặc hỏi các DNS server khác | Có thể áp dụng kiểm tra DNSSEC, chính sách lọc, forwarder |
| **Root name servers** | Trả thông tin ủy quyền tới TLD thích hợp | Không giữ mọi A/AAAA của từng website |
| **TLD authoritative servers** | Cung cấp ủy quyền cho các zone bên dưới TLD | Có thể trả NS và glue theo trường hợp |
| **Authoritative servers của zone** | Trả bản ghi của zone có thẩm quyền | Không cần thực hiện truy vấn đệ quy thay client |

### 4.1. Stub resolver thường không tự đi khắp cây

Khi gọi `socket.getaddrinfo("learn.academy.example", 443)` trong Python, ứng dụng nhờ **giao diện phân giải tên của OS/runtime**. Theo cấu hình, OS có thể dùng hosts, cache, DNS resolver, hoặc nguồn tên khác.

Nó **không** mặc nhiên tự truy vấn lần lượt tất cả root, TLD và authoritative name servers từ mã Python.

### 4.2. Recursive resolver là thành phần làm phần lớn công việc

Một resolver đệ quy có thể:

1. Kiểm tra cache đang còn giá trị.
2. Hỏi root nếu chưa biết đường tới TLD.
3. Theo thông tin ủy quyền xuống TLD.
4. Theo ủy quyền xuống zone chứa tên.
5. Lấy câu trả lời, xử lý alias hoặc trường hợp lỗi.
6. Kiểm tra DNSSEC nếu cấu hình yêu cầu, cache và phản hồi client.

Nếu resolver được cấu hình **forwarding**, nó có thể gửi truy vấn tới upstream resolver khác thay vì trực tiếp làm toàn bộ quá trình iterative. Mô hình thực tế có thể gồm nhiều tầng.

### 4.3. Authoritative DNS khác recursive DNS

**Authoritative** trả dữ liệu thuộc zone mình quản lý. **Recursive** tra cứu thay client và thường giữ cache. Một phần mềm DNS có thể cung cấp cả hai vai trò tùy cấu hình, nhưng tách vai trò trong tư duy giúp phân tích lỗi và giảm rủi ro vận hành.

Không nên mở một **public recursive resolver không kiểm soát quyền** chỉ vì muốn cung cấp authoritative DNS cho domain của mình.

## 5. Trình tự đầy đủ: từ tên web đến địa chỉ IP

Giả sử một trình duyệt cần địa chỉ A của `learn.academy.example.` và kết quả chưa ở cache. Sơ đồ sau chỉ mô tả **một đường giải quyết qua DNS công cộng ở mức khái niệm**; `.example` là miền dành cho tài liệu nên không có một kết quả thực tế bắt buộc nào.

```mermaid
sequenceDiagram
    participant App as Trình duyệt / stub
    participant R as Recursive resolver
    participant Root as Root DNS
    participant TLD as TLD DNS
    participant Auth as Authoritative zone
    App->>R: A learn.academy.example. (yêu cầu đệ quy)
    R->>Root: A learn.academy.example. (iterative)
    Root-->>R: Referral: NS cho TLD
    R->>TLD: A learn.academy.example.
    TLD-->>R: Referral: NS cho zone liên quan
    R->>Auth: A learn.academy.example.
    Auth-->>R: Answer: A 192.0.2.71; TTL
    R-->>App: Answer (theo chính sách cache/validation)
```

### 5.1. Bước 0 — Ứng dụng xác định tên cần hỏi

Trình duyệt phân tích URL để biết host. Nó có thể:

- Dùng cache của chính trình duyệt/OS.
- Áp dụng proxy, chính sách mạng hoặc cơ chế phân giải khác.
- Tra A và AAAA, và trong những môi trường hỗ trợ có thể tra **HTTPS/SVCB** cùng dữ liệu liên quan.

Vì vậy, **một lần truy cập web không nhất thiết tạo đúng một truy vấn A qua UDP 53**.

### 5.2. Bước 1 — Stub chuyển câu hỏi tới recursive resolver

Stub gửi một câu hỏi về **tên, loại bản ghi, lớp** (thường `IN`) và các trường giao thức liên quan tới recursive resolver theo cấu hình.

Resolver này có thể do hệ điều hành, tổ chức, ISP hoặc dịch vụ DNS được người dùng lựa chọn cung cấp. Không có quy tắc mọi thiết bị đều hỏi cùng một DNS server toàn cầu.

### 5.3. Bước 2 — Recursive kiểm tra cache

Nếu đã có bản ghi A còn TTL, resolver có thể đáp ngay. Nếu không, nó phải làm việc tiếp với **thông tin ủy quyền** đã biết hoặc đi từ root/TLD theo nhu cầu.

**Không có truy vấn lên root trong mọi lần tìm DNS**: tên máy chủ TLD, delegation và bản ghi thường đã được cache.

### 5.4. Bước 3 — Root hướng tới TLD

Root authoritative trả thông tin **nơi quản lý TLD**, thường dưới dạng các bản ghi NS ở phần authority và thông tin địa chỉ hỗ trợ khi cần. Nó **không phải** trả luôn địa chỉ IP của mọi host ứng dụng.

### 5.5. Bước 4 — TLD hướng tới zone đã ủy quyền

Máy chủ TLD cung cấp thông tin ủy quyền thích hợp cho zone bên dưới theo phân cấp. Resolver theo địa chỉ các name server cần thiết để tiến tới authoritative server của zone.

### 5.6. Bước 5 — Authoritative trả kết quả

Máy chủ authoritative có thể trả:

- A/AAAA theo truy vấn.
- CNAME làm tên truy vấn chuyển sang tên đích cần phân giải tiếp.
- Phản hồi **không có bản ghi** hoặc **tên không tồn tại**, kèm dữ liệu authority phù hợp.
- Thông tin DNSSEC nếu được yêu cầu và zone được cấu hình tương ứng.

### 5.7. Bước 6 — Resolver trả lời và client kết nối

Resolver thường cache các RRsets hợp lệ theo TTL/chính sách và trả kết quả cho stub. Sau đó ứng dụng chọn địa chỉ, thiết lập kết nối và thực hiện giao thức ứng dụng như TLS/HTTPS.

**DNS là bước tìm thông tin kết nối, không phải chính phiên TLS hoặc HTTP**.

## 6. Đệ quy và truy vấn lặp: ai phải đi tìm tới cùng?

Hai kiểu yêu cầu thường được phân biệt:

- **Recursive query:** client mong resolver trả kết quả cuối hoặc thông báo không giải được theo khả năng/phạm vi dịch vụ.
- **Iterative query:** một DNS server có thể trả dữ liệu nó biết hoặc **referral** cho server khác, để bên hỏi tự tiếp tục.

### 6.1. Luồng hỏi điển hình

```text
Stub ──(đề nghị recursion)──► Recursive
                              │
                              ├─ hỏi Root (iterative)
                              ├─ hỏi TLD (iterative)
                              └─ hỏi authoritative (iterative)
Stub ◄──(kết quả cuối)──────── Recursive
```

Một **authoritative server** có thể không hỗ trợ recursion cho người ngoài, và điều đó hoàn toàn phù hợp vai trò của nó.

### 6.2. Các cờ RD và RA

Trong thông điệp DNS truyền thống:

- **RD (Recursion Desired):** phía gửi muốn sử dụng recursion.
- **RA (Recursion Available):** phía trả lời thông báo có hỗ trợ recursion.

Việc đặt cờ RD **không bắt buộc một server phải thực hiện recursion** nếu dịch vụ đó không cho phép. Một server authoritative có thể trả referral hoặc từ chối recursion theo cấu hình.

### 6.3. Recursive forwarding

Một resolver tại văn phòng có thể chuyển câu hỏi chưa cache cho resolver của doanh nghiệp hoặc upstream khác:

```text
Laptop → DNS nội bộ → DNS upstream → root/TLD/authoritative
```

Truy vấn mà người vận hành quan sát ở một hop **không tự chứng minh** upstream đã dùng đúng quy trình iterative trực tiếp; có thể còn nhiều tầng cache/forwarding.

### 6.4. Vì sao cần phân biệt trong chẩn đoán?

Nếu authoritative trả A đúng khi hỏi trực tiếp nhưng recursive resolver trả kết quả cũ, nguyên nhân có thể nằm ở **cache, DNSSEC validation hoặc forwarding policy**, không phải bản ghi authoritative hiện tại.

Ngược lại, recursive resolver không thể sửa một authoritative zone đang trả dữ liệu sai chỉ bằng cách «flush cache» ở laptop.

## 7. Delegation, NS và glue: cách resolver đi xuống một zone

**Ủy quyền** là việc một zone cha chỉ ra **name servers có thẩm quyền cho zone con**, thường qua các bản ghi NS ở điểm delegation.

### 7.1. Một ví dụ

```text
academy.example.              zone cha
lab.academy.example.          zone con được ủy quyền
ns1.lab.academy.example.      một name server của zone con
```

Nếu resolver cần địa chỉ của chính `ns1.lab.academy.example.` để hỏi zone con, nó có thể gặp vòng:

```text
Muốn hỏi lab → cần IP của ns1.lab
Muốn tìm IP của ns1.lab → lại cần hỏi lab
```

### 7.2. Glue giải quyết vấn đề khởi đầu

Zone cha có thể đưa bản ghi địa chỉ hỗ trợ (*glue*) cho những name server nằm **bên trong miền được ủy quyền**, theo quy tắc cần thiết.

```text
Referral ở zone cha:
  lab.academy.example.    NS    ns1.lab.academy.example.
  [glue] ns1.lab.academy.example. A 192.0.2.53
```

Glue giúp resolver **biết địa chỉ để liên hệ name server**, không thay thế các bản ghi authoritative của zone con. Quy tắc chấp nhận cache dữ liệu additional/glue còn phụ thuộc chính sách nguồn (*bailiwick*) nhằm giảm nguy cơ nhiễm độc cache.

### 7.3. Không phải mọi NS đều cần glue ở cha

Nếu name server của zone con ở **một tên bên ngoài phạm vi in-bailiwick cần glue**, resolver có thể phân giải địa chỉ name server theo đường tên của nó. Cách quản lý NS và glue cần tuân theo yêu cầu registry và DNS operator tương ứng.

### 7.4. Delegation không phải CNAME

**NS ở điểm ủy quyền** dùng để chỉ đến name server quản lý zone con. **CNAME** dùng để tạo bí danh tên trong dữ liệu DNS. Hai cơ chế khác chức năng:

- Delegation: **tìm nơi quản lý dữ liệu**.
- CNAME: **tìm tên đích thay cho tên bí danh**.

Không thể thay một bản ghi NS delegation bằng CNAME rồi mong recursive resolver hiểu đúng quyền quản lý zone.

## 8. Cấu trúc một bản ghi DNS

Một RR thông thường có các thành phần logic:

```text
OWNER_NAME   TTL   CLASS   TYPE   RDATA
learn.academy.example.  300  IN  A  192.0.2.71
```

Trong đó:

- **Owner name:** tên mà bản ghi thuộc về.
- **TTL (Time To Live):** thời gian cache theo cơ chế DNS, thường tính bằng giây.
- **CLASS:** thường là `IN` cho Internet.
- **TYPE:** A, AAAA, MX, NS, CNAME...
- **RDATA:** nội dung dữ liệu theo từng loại bản ghi.

### 8.1. RRset và nhiều câu trả lời

Các bản ghi cùng **owner name, class và type** tạo thành một **RRset**. Ví dụ:

```dns
api.academy.example.  300  IN  A  192.0.2.10
api.academy.example.  300  IN  A  192.0.2.11
```

Đây là **hai A records trong một RRset**, không phải hai domain khác nhau. Cơ chế DNS có thể trả nhiều địa chỉ và ứng dụng quyết định thử địa chỉ nào theo chính sách riêng.

TTL của các bản ghi trong cùng RRset được xử lý theo các quy tắc của giao thức; khi thiết kế zone nên giữ cách trình bày TTL nhất quán cho một RRset.

### 8.2. Bản ghi không nhất thiết «một hàng trong cơ sở dữ liệu quan hệ»

DNS là hệ thống bản ghi phân tán với ý nghĩa theo loại và giao thức. Không nên xem RR như bảng SQL có khóa chính bất biến và giao dịch ACID xuyên toàn bộ Internet.

Việc thay đổi zone và phân phối tới authoritative servers cần quan tâm **đồng bộ zone, serial, cache TTL và thời gian propagation**, không có một transaction chung khóa tất cả resolver trên thế giới.

## 9. Các loại bản ghi DNS phổ biến

| Loại | Dữ liệu chính | Dùng khi nào | Điểm dễ hiểu sai |
| --- | --- | --- | --- |
| **A** | Địa chỉ IPv4 | Truy cập host qua IPv4 | Không chứa cổng HTTP |
| **AAAA** | Địa chỉ IPv6 | Truy cập host qua IPv6 | Không nhất thiết cùng backend với A |
| **CNAME** | Tên miền đích của bí danh | Trỏ `www` hoặc tên dịch vụ tới tên chuẩn | Tên CNAME không dùng chung các RR dữ liệu thông thường khác tại cùng owner |
| **NS** | Name server có thẩm quyền | Ủy quyền zone, mô tả authoritative servers | Không tự là IP của host ứng dụng |
| **SOA** | Thông tin khởi đầu/quản lý zone | Serial, tham số quản lý, negative caching | Không phải địa chỉ trang chủ |
| **MX** | Độ ưu tiên và tên máy nhận thư | Định tuyến email tới domain | Đích MX là hostname, không phải URL |
| **TXT** | Các chuỗi văn bản | SPF, DKIM, xác minh quyền sở hữu... | Không có ý nghĩa cố định cho mọi TXT |
| **PTR** | Tên đích dạng reverse lookup | Tra tên từ IP trong reverse DNS | Reverse name không tự chứng minh danh tính |
| **SRV** | Độ ưu tiên, trọng số, cổng, target | Một số giao thức khám phá dịch vụ | Không phải mọi ứng dụng đều hỗ trợ |
| **CAA** | Chính sách CA được phép cấp chứng chỉ | Quản lý phát hành chứng chỉ | Không thay thế TLS certificate validation |
| **HTTPS/SVCB** | Dịch vụ/metadata kết nối | Tối ưu khám phá endpoint theo client hỗ trợ | Không bảo đảm mọi trình duyệt dùng cùng chính sách |
| **DNSKEY, DS, RRSIG** | Dữ liệu bảo mật DNSSEC | Xác thực bản ghi DNS | Không mã hóa dữ liệu DNS |

Một domain có thể có nhiều bản ghi với vai trò khác nhau. **Không nên dùng truy vấn ANY như một cách đáng tin để lấy «tất cả bản ghi»**: máy chủ có thể trả tập con hoặc đáp ứng hạn chế theo chính sách.

## 10. A, AAAA và CNAME chi tiết

### 10.1. A và AAAA không mang theo thông tin HTTP

```dns
learn.academy.example.  300  IN  A     192.0.2.71
learn.academy.example.  300  IN  AAAA  2001:db8::71
```

Ứng dụng có thể nhận cả hai địa chỉ, rồi chọn địa chỉ kết nối theo chính sách IPv4/IPv6 và khả năng mạng. Sự hiện diện của AAAA **không tự chứng minh kết nối IPv6 khả dụng từ mọi thiết bị**.

### 10.2. CNAME làm tên bí danh trỏ tới tên chuẩn

```dns
www.academy.example.   300  IN  CNAME  web-gateway.academy.example.
web-gateway.academy.example. 300 IN A 192.0.2.71
```

Resolver truy vấn A cho `www.academy.example.` có thể nhận chuỗi CNAME và cần phân giải tên đích để lấy địa chỉ.

**Không được hiểu CNAME là redirect HTTP**: trình duyệt vẫn đang truy cập host người dùng nhập; máy chủ HTTP không nhận một mã chuyển hướng 301 chỉ vì DNS có CNAME.

### 10.3. CNAME có quy tắc độc quyền tại tên đó

Theo mô hình DNS truyền thống, nếu một owner có CNAME, nó **không đồng thời có các RR dữ liệu thông thường khác** tại chính owner ấy (có một số chi tiết DNSSEC đặc thù). Vì vậy zone apex thường có SOA và NS, không thể đặt CNAME đơn giản tại apex theo cách thông thường.

Một số nhà cung cấp cung cấp tính năng thương mại như **ALIAS/ANAME** hoặc «CNAME flattening» ở apex. Đây là **cơ chế sản phẩm/cấu hình** tạo câu trả lời địa chỉ phù hợp, không phải một chuẩn RR CNAME thông thường có thể áp dụng ở mọi authoritative server.

### 10.4. CNAME chain và độ trễ

```text
www.academy.example.
  → edge.academy.example.
  → gateway.other-example.example.
  → A/AAAA
```

Một chuỗi nhiều alias có thể đòi hỏi thêm truy vấn nếu chưa được cache và tăng khả năng lỗi khi một mắt xích không phân giải được. Resolver phải xử lý các vòng CNAME không hợp lệ; cấu hình không nên tạo chu trình bí danh.

## 11. MX, TXT, SRV, PTR và metadata dịch vụ

### 11.1. MX phục vụ định tuyến thư điện tử

```dns
academy.example.  3600  IN  MX  10 mail1.academy.example.
academy.example.  3600  IN  MX  20 mail2.academy.example.
mail1.academy.example. 3600 IN A 192.0.2.25
mail2.academy.example. 3600 IN A 192.0.2.26
```

Số **preference** nhỏ hơn thường được ưu tiên hơn trong lựa chọn MX theo quy tắc SMTP. Cần phân giải hostname của MX tiếp để thiết lập kết nối.

Tên đích của MX theo quy tắc thông thường phải là tên có thể tra cứu địa chỉ phù hợp, **không nên cấu hình thành CNAME**. Việc có MX không chứng minh máy chủ thư đang hoạt động hoặc thư chắc chắn được nhận.

### 11.2. TXT là vùng dữ liệu theo quy ước ứng dụng

```dns
academy.example.  3600  IN TXT "v=spf1 -all"
_acme-challenge.academy.example. 300 IN TXT "illustrative-token"
```

Nội dung TXT có nghĩa theo giao thức/sản phẩm sử dụng nó; không phải DNS tự áp luật «v=spf1» cho mọi truy vấn.

Các hệ thống xác minh domain qua TXT nên đặt **token có thời hạn/phạm vi đúng**, tránh để bí mật dài hạn hoặc dữ liệu nhạy cảm trong những bản ghi DNS công khai.

### 11.3. SRV: tên dịch vụ, giao thức và cổng

```dns
_chat._tcp.academy.example. 300 IN SRV 10 20 5222 chat1.academy.example.
```

Các trường sau SRV gồm **priority, weight, port, target**. Một số ứng dụng có quy tắc sử dụng SRV để khám phá dịch vụ; **HTTP browser thông thường không suy ra phải hỏi SRV cho mọi URL**.

### 11.4. PTR và reverse DNS

Với địa chỉ IPv4 `192.0.2.71`, cây reverse DNS dùng tên dạng:

```text
71.2.0.192.in-addr.arpa.
```

Phản hồi PTR có thể chứa một hostname theo dữ liệu được cấu hình cho vùng reverse tương ứng. Reverse DNS **không tự chứng minh hostname đó sở hữu IP hoặc server đáng tin**. Muốn kiểm tra tính nhất quán có thể xem cả forward lookup, nhưng đây vẫn không thay cho xác thực mật mã hoặc ủy quyền.

Với IPv6, reverse DNS dùng tên dưới `ip6.arpa.` theo dạng các nibble hex đảo ngược; không dùng `in-addr.arpa.`.

### 11.5. CAA và HTTPS/SVCB

**CAA** giúp chủ domain bày tỏ **chính sách đối với các CA được phép phát hành chứng chỉ**, theo quy tắc đánh giá CAA của hệ sinh thái chứng chỉ. Nó **không mã hóa kết nối**, không thay thế chứng chỉ TLS và không bảo đảm client sẽ chấp nhận mọi certificate đã được CA phát hành.

**HTTPS/SVCB** có thể hỗ trợ những thông tin về endpoint hoặc thông số dịch vụ như ALPN và các gợi ý địa chỉ tùy chế độ/bản ghi và client. Chúng không xóa yêu cầu **xác thực TLS, kiểm tra DNS, quyền và kết nối thực tế**.

## 12. Định dạng zone file và SOA

Một zone file là cách trình bày dữ liệu DNS thường gặp trong những phần mềm authoritative. Cú pháp cụ thể và cách nạp phụ thuộc sản phẩm.

### 12.1. Ví dụ zone `academy.example.`

```dns
$ORIGIN academy.example.
$TTL 3600

@  IN SOA ns1.academy.example. hostmaster.academy.example. (
      2026112901 ; serial
      7200       ; refresh
      1800       ; retry
      1209600    ; expire
      300        ; minimum
)

@     IN NS   ns1.academy.example.
@     IN NS   ns2.academy.example.
ns1   IN A    192.0.2.53
ns2   IN A    198.51.100.53

learn IN A     192.0.2.71
learn IN AAAA  2001:db8::71
api   IN A     192.0.2.72
www   IN CNAME learn.academy.example.

@     IN MX 10 mail.academy.example.
mail  IN A     203.0.113.25
```

**Chỉ là dữ liệu minh họa**, không phải zone triển khai hoặc test thực. Khi dùng thật phải xét ủy quyền từ zone cha, nameserver đang hoạt động, bản ghi glue theo nhu cầu, quyền quản trị, tính nhất quán giữa các server và các chính sách bảo mật.

### 12.2. `$ORIGIN` và tên tương đối

Trong ví dụ:

- `@` biểu thị origin hiện hành `academy.example.`.
- `learn` chưa có dấu chấm cuối được hiểu tương đối với origin, tạo `learn.academy.example.`.
- `ns1.academy.example.` có dấu chấm cuối là tên tuyệt đối.

Một lỗi bỏ dấu chấm cuối ở RDATA của những loại RR chứa tên miền có thể khiến phần mềm ghép thêm origin ngoài ý muốn.

### 12.3. SOA chứa gì?

**Start of Authority (SOA)** truyền thống chứa:

- `MNAME`: primary master name theo mô hình zone.
- `RNAME`: mailbox liên lạc quản trị biểu diễn theo cú pháp tên miền.
- `SERIAL`: số phiên bản zone theo quy tắc serial arithmetic.
- `REFRESH`, `RETRY`, `EXPIRE`: những khoảng điều khiển truyền thống phục vụ secondary zone transfer.
- `MINIMUM`: hiện có vai trò quan trọng trong **negative caching** theo quy tắc DNS hiện đại.

Không nên giải thích `SOA.MINIMUM` như một lệnh chung buộc **mọi bản ghi dương trong zone** có TTL tối thiểu bằng giá trị đó.

### 12.4. Serial và phân phối zone

Trong mô hình primary/secondary DNS, server secondary có thể cập nhật dữ liệu bằng **zone transfer** (AXFR/IXFR theo hỗ trợ và cấu hình). Serial giúp xác định bản zone mới hơn theo quy tắc tương ứng.

**Zone transfer không phải recursive lookup dành cho browser** và thường phải giới hạn quyền bằng cấu hình mạng/xác thực thích hợp. Một server authoritative mới được cập nhật chưa làm mọi cache đệ quy toàn Internet hết TTL ngay.

## 13. TTL và positive caching: vì sao thay DNS không có hiệu lực tức thì?

DNS cho phép cache nhằm giảm số truy vấn, giảm độ trễ và giúp các authoritative servers không phải xử lý từng truy cập của mọi thiết bị. Mỗi RRset có **TTL**, chỉ khoảng thời gian mà dữ liệu có thể được lưu và tái sử dụng theo quy tắc resolver.

### 13.1. Một ví dụ thay IP

Tại thời điểm `t=0`:

```dns
learn.academy.example.  600  IN A 192.0.2.71
```

Recursive resolver R lấy bản ghi này và cache. Tại `t=100` giây, người quản trị đổi bản authoritative thành:

```dns
learn.academy.example.  600  IN A 198.51.100.71
```

R có thể tiếp tục trả `192.0.2.71` khi cache còn hợp lệ tới thời hạn tương ứng, tùy thời điểm bắt đầu cache và chính sách resolver. DNS thường không gửi một lệnh **xóa cache toàn Internet** khi quản trị viên sửa zone.

### 13.2. TTL giảm theo thời gian còn lại

Một câu trả lời từ cache có thể hiển thị TTL nhỏ hơn TTL của bản ghi gốc vì thời gian đã trôi qua. Ví dụ:

```text
Authoritative trả TTL ban đầu:   600 giây
Sau 200 giây trong cache:        khoảng 400 giây còn lại
Sau khi hết TTL:                 cần làm mới hoặc xử lý theo policy
```

Đây là mô hình thông thường, không phải phép đo các resolver thực tế. Resolver/browser/OS có thể có **chính sách cap/floor TTL, stale answer hoặc cache riêng** trong những trường hợp/triển khai cụ thể.

### 13.3. TTL thấp không đồng nghĩa cập nhật tuyệt đối ngay

Một TTL 30 giây có thể giảm thời gian dữ liệu cũ lưu ở các cache tuân thủ chính sách, nhưng:

- Một số ứng dụng vẫn giữ kết nối TCP/TLS tới IP cũ.
- Client có thể cache kết quả tại nhiều lớp.
- Resolver có thể dùng chính sách riêng đối với stale data.
- Các authoritative servers có thể chưa đồng bộ thay đổi.
- DNSSEC, proxy, load balancer hoặc đường phân giải nội bộ có thể tác động.

Do đó, **không nên cam kết «đổi DNS xong mọi người chuyển IP sau đúng 30 giây»**.

### 13.4. Chọn TTL theo mô hình thay đổi

| Mục tiêu | TTL ngắn hơn | TTL dài hơn |
| --- | --- | --- |
| Thay IP nhanh | Có thể có lợi | Cache cũ tồn tại lâu hơn |
| Giảm tải authoritative | Nhiều truy vấn làm mới hơn | Ít truy vấn hơn |
| Phụ thuộc mạng/authoritative | Có thể tăng mức phụ thuộc khi cache hết hạn | Cache đáp ứng lâu hơn nếu dữ liệu còn hợp lệ |
| Dữ liệu gần như cố định | Không luôn cần | Có thể hiệu quả |
| Độ tươi dữ liệu | Có xu hướng tốt hơn theo TTL | Có thể giữ giá trị cũ lâu hơn |

**TTL là một đánh đổi** giữa độ tươi, hiệu năng, tải và tính sẵn sàng, không phải một con số «càng nhỏ càng tốt» cho mọi bản ghi.

### 13.5. Lập kế hoạch chuyển đổi IP

Nếu dự định đổi IP vào ngày D, một cách triển khai:

1. Trước D, giảm TTL **đủ sớm để các cache cũ có TTL cao hết hạn**.
2. Xác minh những authoritative server công bố TTL mới.
3. Đến thời điểm chuyển, thay bản ghi đích.
4. Giữ endpoint cũ hoạt động một khoảng phù hợp với yêu cầu và quan sát tải.
5. Kiểm tra cache, DNSSEC, chứng chỉ và kết nối trước khi tắt endpoint cũ.

Không có một thời gian tuyệt đối bảo đảm cho mọi client, vì **kết nối đã mở** và các lớp chính sách ngoài DNS cũng ảnh hưởng.

## 14. Negative caching: khi «không tìm thấy» cũng được nhớ

DNS không chỉ cache câu trả lời dương như `A 192.0.2.71`, mà còn có thể cache **câu trả lời âm** để giảm truy vấn lặp tới những tên/loại bản ghi không có.

### 14.1. NXDOMAIN: tên không tồn tại

Nếu authoritative zone xác nhận tên `missing.academy.example.` không tồn tại theo dữ liệu của nó, DNS có thể trả **RCODE NXDOMAIN**.

Một client truy vấn liên tục tên đó có thể tiếp tục nhận NXDOMAIN từ cache một thời gian, **ngay cả khi người quản trị vừa thêm bản ghi mới** tại authoritative server.

### 14.2. NODATA: tên tồn tại nhưng thiếu loại bản ghi yêu cầu

Giả sử `learn.academy.example.` có bản ghi A, nhưng **không có MX**. Truy vấn MX có thể nhận:

```text
RCODE: NOERROR
Answer: không có MX cho tên được hỏi
Authority: có thể có SOA/metadata phù hợp
```

Đây là **NOERROR/NODATA** theo cách diễn giải DNS truyền thống, **khác NXDOMAIN**: tên vẫn tồn tại, chỉ không có RRset loại cần hỏi.

### 14.3. Negative TTL đến từ đâu?

Theo nguyên lý negative caching được chuẩn hóa, TTL của câu trả lời âm có liên quan tới **SOA trong phần authority**, với giá trị được xác định theo các trường TTL/SOA.MINIMUM phù hợp và chính sách resolver.

Không nên nói rằng «NXDOMAIN mãi mãi» hay «câu trả lời không tồn tại không được cache». Nếu thêm một hostname vừa bị truy vấn sai nhiều lần, cache NXDOMAIN có thể giải thích vì sao người dùng vẫn chưa thấy bản ghi mới.

### 14.4. Một bảng phân biệt nhanh

| Kết quả | Ý nghĩa trực tiếp | Hành động chẩn đoán |
| --- | --- | --- |
| A/AAAA hợp lệ | Có RRset được trả | Kiểm tra địa chỉ, TTL, client kết nối |
| CNAME | Có tên bí danh | Theo alias đến tên đích |
| NXDOMAIN | Tên không tồn tại theo câu trả lời DNS | Kiểm tra spelling, zone, delegation, cache âm |
| NOERROR nhưng không có loại RR cần hỏi | NODATA | Kiểm tra có bản ghi loại khác hay không |
| SERVFAIL | Server không xử lý thành công | Kiểm tra upstream, DNSSEC, server/log, timeout |
| REFUSED | Server từ chối thực hiện | Kiểm tra ACL, recursion policy, quyền truy vấn |
| Không nhận phản hồi | Timeout/mạng | Kiểm tra đường truyền, firewall, server, cổng/giao thức |

**Một thông báo lỗi trong trình duyệt không phải luôn ánh xạ một–một sang RCODE DNS.** Cần công cụ DNS và quan sát đúng tầng để xác định.

## 15. Giao thức DNS: UDP, TCP, EDNS(0) và phản hồi lớn

DNS truyền thống thường trao đổi qua **UDP 53** và **TCP 53**. Cả hai đều quan trọng trong vận hành, không được thiết kế firewall theo giả định DNS «chỉ dùng UDP».

### 15.1. UDP thường tiện cho câu hỏi nhỏ

Với UDP:

- Không cần thiết lập kết nối như TCP.
- Có thể gửi một thông điệp hỏi và nhận một thông điệp trả lời.
- Datagram có thể **mất, trễ hoặc bị chặn**.
- Resolver phải xử lý timeout, thử lại và chọn server theo chính sách.

Một truy vấn DNS qua UDP được xác định bởi các trường giao thức và thông tin endpoint liên quan; không được coi **chỉ transaction ID** là bảo vệ chống giả mạo đủ mạnh.

### 15.2. TCP không chỉ dành cho zone transfer

TCP được dùng cho nhiều hoạt động DNS, gồm:

- Một số truy vấn/phản hồi thông thường.
- Trường hợp phản hồi UDP bị **truncated (cờ TC)** và client thử lại qua TCP theo mô hình tương ứng.
- Những giao dịch dữ liệu lớn và chuyển zone theo cơ chế phù hợp.

DNS qua TCP có **cách đóng khung chiều dài** riêng vì TCP là luồng byte. Không áp dụng nguyên cách giả định datagram UDP cho stream TCP.

### 15.3. EDNS(0)

**Extension Mechanisms for DNS (EDNS(0))** cho phép mở rộng một số khả năng của DNS, như quảng bá kích thước UDP payload có thể chấp nhận và các tùy chọn mở rộng.

Nó thường xuất hiện qua một **OPT pseudo-RR** trong phần additional, không phải một RR dữ liệu zone thông thường như A hay MX.

EDNS không loại bỏ giới hạn MTU, nguy cơ fragmentation, lọc mạng hoặc các thiết bị trung gian xử lý sai. Một phản hồi quá lớn vẫn có thể phải chuyển sang TCP hoặc được thiết kế để tránh phân mảnh không cần thiết.

### 15.4. Cờ TC

Khi thông điệp DNS không thể chứa toàn bộ phản hồi theo cơ chế được dùng, phía trả lời có thể đặt **TC (Truncated)**. Client thích hợp có thể thử lại dùng TCP hoặc giải pháp phù hợp.

Chỉ thấy một câu trả lời UDP thiếu bản ghi rồi tự kết luận authoritative «không có bản ghi» là nguy hiểm nếu đã có dấu hiệu truncation.

### 15.5. Các phần của thông điệp

Một thông điệp DNS điển hình có:

```text
Header:
  ID, flags, counts
Question:
  QNAME, QTYPE, QCLASS
Answer:
  RRsets trả lời trực tiếp
Authority:
  dữ liệu thẩm quyền hoặc referral phù hợp
Additional:
  thông tin hỗ trợ như địa chỉ NS, OPT...
```

Không phải mọi câu hỏi đều có ba phần chứa RR không rỗng, và **additional** không tự là dữ liệu authoritative cho mọi tên xuất hiện trong đó.

## 16. Cách đọc một phản hồi DNS ở mức giao thức

Ví dụ kết quả giả lập ở định dạng tương tự `dig`:

```text
;; ->>HEADER<<- opcode: QUERY, status: NOERROR, id: 41234
;; flags: qr rd ra; QUERY: 1, ANSWER: 1, AUTHORITY: 0, ADDITIONAL: 1

;; QUESTION SECTION:
;learn.academy.example.    IN   A

;; ANSWER SECTION:
learn.academy.example.  240 IN A 192.0.2.71
```

**Đây là dữ liệu minh họa**, không phải đầu ra thật đã chạy lệnh.

### 16.1. Những cờ thường gặp

| Cờ/trường | Ý nghĩa cơ bản | Lưu ý |
| --- | --- | --- |
| **QR** | Query hoặc response | 1 ở response |
| **AA** | Authoritative Answer | Không đồng nghĩa đã qua xác thực DNSSEC |
| **TC** | Truncated | Có thể cần thử lại bằng TCP |
| **RD** | Recursion Desired | Client yêu cầu recursion |
| **RA** | Recursion Available | Server thông báo khả năng recursion |
| **AD** | Authenticated Data | Liên quan DNSSEC validation theo ngữ nghĩa/protocol |
| **CD** | Checking Disabled | Client yêu cầu cách xử lý kiểm tra DNSSEC tương ứng |
| **RCODE** | Mã kết quả | NOERROR, NXDOMAIN, SERVFAIL, REFUSED... |

### 16.2. Phân biệt `AA` và `AD`

`AA` thường xuất hiện ở phản hồi từ server có thẩm quyền đối với dữ liệu liên quan. `AD` là tín hiệu liên quan **dữ liệu đã được xác thực** theo quy tắc DNSSEC của bên trả lời/đường tin cậy.

Không nên diễn giải `AA=1` là «đã mã hóa và không thể giả mạo», cũng không nên tin `AD` của bất kỳ responder không đáng tin nào mà bỏ qua kênh/trust model.

### 16.3. TTL trong kết quả

`240` trong ví dụ là TTL hiển thị của bản ghi tại thời điểm phản hồi. Nó có thể là **thời gian còn lại từ cache**, không nhất thiết TTL gốc do authoritative server cấu hình.

### 16.4. Một phản hồi có nhiều phần tử

Truy vấn A cho một bí danh có thể có:

```text
www.academy.example.       CNAME learn.academy.example.
learn.academy.example.     A     192.0.2.71
```

Trong những trường hợp khác, phần trả lời chỉ có CNAME và client/resolver cần tiếp tục phân giải tên đích. Không được giả định mọi response đều có đầy đủ chuỗi địa chỉ cuối.

## 17. Từ resolver đến trình duyệt: các tầng có thể thay đổi kết quả

Một ứng dụng web truy cập `https://learn.academy.example` có thể đi theo pipeline:

```mermaid
flowchart TD
    A["Trình duyệt phân tích URL"] --> B["Cache/browser policy/proxy"]
    B --> C["API phân giải OS hoặc resolver riêng"]
    C --> D["Hosts, cache, search policy hoặc DNS"]
    D --> E["Chọn A/AAAA/địa chỉ, áp chính sách kết nối"]
    E --> F["TCP hoặc transport được hỗ trợ"]
    F --> G["TLS: xác thực chứng chỉ cho hostname"]
    G --> H["HTTP: request với authority/path"]
    H --> I["Ứng dụng / dữ liệu nghiệp vụ"]
```

### 17.1. Tệp hosts

Nhiều hệ điều hành có một tệp hosts cục bộ cho phép ánh xạ tên tới địa chỉ theo cơ chế của hệ thống. Ví dụ:

```text
192.0.2.71    learn.academy.example
```

Nếu chính sách name resolution ưu tiên hosts, thay đổi authoritative DNS có thể **không ảnh hưởng** kết quả trên máy đó. Trình tự xử lý thực tế phụ thuộc cấu hình OS, NSS và runtime.

### 17.2. Cache browser và OS

Ứng dụng có thể lưu kết quả tên trong bộ nhớ riêng, OS có cache, và recursive resolver có cache khác. «Flush DNS cache» ở **một tầng** không bảo đảm mọi tầng khác đều bị xóa.

Trong môi trường proxy, phía proxy có thể là nơi thực sự phân giải hostname đích; điều này thay đổi việc công cụ nào trên client cho kết quả đúng với đường truy cập thực.

### 17.3. `getaddrinfo` không phải «một truy vấn A»

API `getaddrinfo` có thể kết hợp:

- Nguồn name service hệ điều hành.
- Kết quả IPv4 và IPv6.
- Chính sách lựa chọn/sắp xếp địa chỉ.
- Tên cục bộ, cache hoặc cấu hình riêng.

Vì vậy kết quả API này không thể đồng nhất với đầu ra `dig ... A` trong mọi môi trường.

### 17.4. Happy Eyeballs và dual-stack

Khi một host có cả A và AAAA, client hiện đại có thể sử dụng các chiến lược tương tự **Happy Eyeballs** để tránh chậm quá mức nếu một họ địa chỉ kém khả dụng. Trình tự, đồng thời và độ trễ thử kết nối thuộc **client implementation**, không phải một quy tắc mà DNS yêu cầu browser luôn thử IPv6 trước một thời gian cố định.

### 17.5. DNS trả IP nhưng vẫn có lỗi TLS

Trình duyệt kết nối IP đã tìm được, nhưng máy chủ trả chứng chỉ cho hostname khác hoặc chứng chỉ đã hết hạn. Đây là **lỗi xác thực TLS**, không phải bằng chứng rằng DNS sai.

DNSSEC (nếu có) bảo vệ một phần **dữ liệu DNS**, còn TLS xác thực endpoint và bảo vệ phiên ứng dụng theo mô hình riêng.

## 18. DNS, CDN và điều hướng lưu lượng

Một nhà cung cấp CDN hoặc hệ thống điều phối có thể trả **những địa chỉ khác nhau** cho cùng một tên tùy resolver, khu vực, thời điểm và các tín hiệu vận hành.

### 18.1. Một tên, nhiều địa chỉ

```dns
static.academy.example. 120 IN A 192.0.2.10
static.academy.example. 120 IN A 192.0.2.11
```

Nhiều A record có thể cho client nhiều địa chỉ để chọn. Tuy nhiên DNS **không tự bảo đảm**:

- Mỗi IP đang khỏe tại thời điểm kết nối.
- Client chia đều traffic đúng 50/50.
- Mỗi request đi tới IP khác.
- Một session người dùng luôn đến cùng backend.

Ứng dụng cần cân nhắc health check, sticky session, stateless design và load balancer phù hợp.

### 18.2. Vì sao người dùng khác nơi có đáp án khác nhau?

Một hệ thống authoritative có chính sách địa lý hoặc độ trễ có thể dựa vào **vị trí được ước lượng từ recursive resolver**, hoặc các thông tin bổ trợ như **EDNS Client Subnet (ECS)** khi hỗ trợ, để chọn câu trả lời.

Điều này không bảo đảm phản hồi luôn là máy chủ «gần người dùng nhất», vì vị trí resolver, topology mạng, cache và chính sách provider có thể khác.

### 18.3. ECS và quyền riêng tư

ECS có thể truyền một phần thông tin mạng phía client qua hạ tầng DNS trong các trường hợp được bật/hỗ trợ, nhằm hỗ trợ chọn đích. Vì nó có thể làm lộ thêm thông tin về khu vực/client subnet và giảm khả năng chia sẻ cache, người vận hành cần cân nhắc **quyền riêng tư, cache hit và lợi ích định tuyến**.

### 18.4. DNS không giám sát kết nối đã thiết lập

Khi client đã kết nối tới một IP, thay câu trả lời DNS **không tự chuyển phiên TCP đang hoạt động** sang IP mới. Cần thiết kế failover ở client/proxy/transport và giới hạn vòng đời kết nối theo hệ thống.

### 18.5. Round robin không đồng nghĩa cân bằng tải hoàn chỉnh

Authoritative server có thể thay đổi thứ tự địa chỉ A/AAAA trong câu trả lời, nhưng client/resolver có thể cache, sắp xếp lại hoặc chọn một IP theo logic riêng. Muốn đánh giá hiệu quả điều phối, cần đo **lưu lượng và tỷ lệ lỗi thực tế ở backend**, không chỉ thứ tự bản ghi trong `dig`.

## 19. DNSSEC: xác minh nguồn gốc và tính toàn vẹn dữ liệu DNS

**DNS Security Extensions (DNSSEC)** thêm những cơ chế **chữ ký số** và **chuỗi tin cậy** cho dữ liệu DNS. Mục tiêu chính là cho resolver có khả năng xác minh rằng các RRsets nhận được khớp với dữ liệu được ký bởi những khóa liên quan theo chuỗi tin cậy.

DNSSEC nhằm giải quyết **xác thực nguồn gốc và tính toàn vẹn của dữ liệu DNS**, không nhằm mã hóa tên miền người dùng hỏi.

### 19.1. Những loại bản ghi quan trọng

| Loại | Vai trò khái niệm |
| --- | --- |
| **DNSKEY** | Công bố khóa công khai để kiểm tra chữ ký cho zone |
| **RRSIG** | Chữ ký số cho RRset tương ứng |
| **DS** | Thông tin ở parent zone để nối tin cậy tới DNSKEY của child |
| **NSEC/NSEC3** | Chứng minh có xác thực rằng tên hoặc loại RR không tồn tại theo cơ chế được dùng |

Không phải các bản ghi này có mặt trong mọi zone. Một zone **không ký DNSSEC** vẫn có thể được phân giải qua DNS bình thường theo chính sách của resolver.

### 19.2. Chuỗi tin cậy

Mô hình đơn giản:

```mermaid
flowchart TD
    A["Trust anchor mà validating resolver tin"] --> B["Kiểm tra root DNSKEY/RRSIG"]
    B --> C["DS của child ở parent"]
    C --> D["DNSKEY của child + chữ ký"]
    D --> E["RRset A/AAAA/MX... được ký"]
    E --> F["Kết quả được coi là xác thực theo policy"]
```

Resolver xác thực phải có một **trust anchor** đáng tin, và chuỗi bản ghi/thuật toán/đồng bộ thời gian/chữ ký phải hợp lệ theo quy tắc DNSSEC. **Việc nhìn thấy một bản ghi RRSIG trong output không tự chứng minh đã xác thực thành công**.

### 19.3. DNSSEC có thể làm truy vấn thất bại

Nếu zone có DS ở parent nhưng DNSKEY/RRSIG của child không hợp lệ, hết hạn hoặc cấu hình lỗi, một **validating resolver** có thể coi câu trả lời **bogus** và trả `SERVFAIL` theo cách xử lý thường gặp.

Một resolver không validation hoặc client đặt chính sách khác có thể có biểu hiện khác. Khi chẩn đoán «authoritative trả A đúng nhưng recursive trả SERVFAIL», cần xem **trạng thái DNSSEC, chữ ký và DS chain**.

### 19.4. Chứng minh không tồn tại

Không phải chỉ những câu trả lời dương mới cần xác thực. DNSSEC dùng những cơ chế như NSEC/NSEC3 để cung cấp **authenticated denial of existence** theo cách triển khai, giúp resolver kiểm chứng rằng một tên hoặc RRset nhất định không tồn tại.

### 19.5. DNSSEC không mã hóa và không thay TLS

DNSSEC:

- **Không** che tên miền được hỏi khỏi các điểm quan sát trên đường truyền DNS plaintext.
- **Không** bảo vệ nội dung trang web hoặc thông tin đăng nhập.
- **Không** tự xác nhận danh tính HTTP server qua TLS certificate.
- **Không** ngăn chủ zone cố ý công bố một địa chỉ sai hoặc độc hại nếu đó là dữ liệu được ký hợp lệ.

DNSSEC và TLS giải quyết **những tầng/thuộc tính bảo mật khác nhau**.

## 20. DNS-over-TLS, DNS-over-HTTPS và quyền riêng tư

DNS truyền thống qua UDP/TCP 53 thường **không được mã hóa ở tầng transport DNS**. Các cơ chế DNS qua kênh mã hóa gồm:

- **DoT (DNS over TLS):** DNS qua TLS, thường dùng TCP cổng 853 trong cấu hình tiêu chuẩn.
- **DoH (DNS over HTTPS):** DNS qua HTTPS, sử dụng tầng HTTP/TLS theo endpoint đã cấu hình.
- **DoQ (DNS over QUIC):** DNS qua QUIC theo triển khai và hệ sinh thái hỗ trợ.

### 20.1. Mã hóa giữa client và resolver có bảo vệ toàn đường không?

Nếu laptop dùng DoH tới recursive resolver R, lưu lượng DNS giữa laptop và R được bảo vệ theo mô hình HTTPS/TLS. Nhưng R vẫn **biết tên được hỏi** và có thể tiếp tục hỏi authoritative servers qua các kênh khác theo cấu hình.

Vì vậy, DoH/DoT không đồng nghĩa «không ai ngoài người dùng có thể biết domain được truy vấn».

### 20.2. So sánh các lớp bảo vệ

| Cơ chế | Bảo vệ gì? | Không tự bảo vệ gì? |
| --- | --- | --- |
| **DNSSEC** | Tính toàn vẹn/xác thực dữ liệu DNS theo trust chain | Bí mật của truy vấn, nội dung HTTPS |
| **DoH/DoT/DoQ** | Bảo vệ kênh client–resolver theo transport | Tính đúng của mọi dữ liệu authoritative nếu không xác thực thêm |
| **TLS cho website** | Xác thực endpoint và mã hóa kết nối ứng dụng theo cấu hình | Không tự đảm bảo DNS cache của mọi client luôn mới |
| **VPN** | Bảo vệ kênh tới VPN endpoint theo cấu hình | Không tự xóa mọi rò rỉ DNS hoặc quyền quan sát phía endpoint |

### 20.3. Cần lựa chọn resolver đáng tin

Mã hóa tới resolver R có nghĩa người quan sát trên mạng cục bộ khó đọc nội dung truy vấn trên kênh đó, nhưng R có thể thấy truy vấn và áp **chính sách logging, lọc hoặc dữ liệu phụ trợ**. Lựa chọn resolver là một quyết định tin cậy và quyền riêng tư.

### 20.4. Split DNS có thể bị bỏ qua khi đổi resolver

Mạng công ty có thể có zone nội bộ như `intranet.internal.example.` chỉ resolver nội bộ biết. Nếu trình duyệt tự chuyển sang một DoH resolver bên ngoài, tên đó có thể:

- Không phân giải được.
- Bị gửi ra ngoài ranh giới mạng nội bộ.
- Vi phạm chính sách tổ chức hoặc tạo cách truy cập khác.

Vì vậy, cài đặt DNS riêng của browser, OS, VPN và chính sách enterprise cần được xem như **một hệ thống cấu hình**, không phải các công tắc độc lập không liên quan.

### 20.5. QNAME minimization

Một recursive resolver có thể áp dụng kỹ thuật **QNAME minimization** để chỉ gửi lượng thông tin tên cần thiết tới các tầng phân cấp trong quá trình tìm delegation, thay vì công bố tên đầy đủ tới mọi server trung gian.

Nó giúp giảm sự tiết lộ tên không cần thiết ở các hop được áp dụng, nhưng **không đảm bảo ẩn toàn bộ tên khỏi authoritative server cuối hoặc resolver**.

## 21. Cache poisoning và giả mạo phản hồi DNS

**DNS cache poisoning** là việc khiến một resolver lưu phản hồi DNS không đúng, làm những truy vấn sau nhận kết quả sai cho tới khi dữ liệu bị thay thế/hết hiệu lực theo cơ chế liên quan.

### 21.1. Tại sao nguy hiểm?

Nếu một tên của dịch vụ học tập bị hướng tới IP không đúng, người dùng có thể:

- Bị chuyển tới endpoint không mong muốn.
- Nhìn thấy lỗi kết nối/TLS.
- Trong một tình huống có nhiều lỗ hổng phối hợp, bị dẫn tới trang giả mạo nhằm đánh cắp thông tin.

Tuy nhiên **TLS certificate validation đúng** có thể ngăn một endpoint giả mạo không có chứng chỉ phù hợp hoàn tất kết nối HTTPS hợp lệ. DNS sai và TLS bị vượt qua là **hai điều kiện khác nhau**, không nên coi chúng tự đi kèm.

### 21.2. Các biện pháp phòng vệ theo tầng

- **DNSSEC validation** khi chuỗi dữ liệu đã được ký hợp lệ.
- Ngẫu nhiên hóa source port/transaction ID và kiểm tra cặp yêu cầu–đáp ứng theo giao thức.
- Giới hạn chấp nhận và cache dữ liệu **ngoài phạm vi authority/bailiwick**.
- Không dùng recursive resolver công khai không kiểm soát quyền.
- Cập nhật phần mềm DNS, giám sát thay đổi bất thường.
- Dùng TLS/HTTPS và kiểm tra chứng chỉ cho endpoint ứng dụng.

Không có một trong các cơ chế trên thay thế mọi cơ chế khác; rủi ro phụ thuộc đường tấn công và cấu hình.

### 21.3. Glue không phải dữ liệu bổ trợ muốn tin gì cũng được

Thông tin địa chỉ NS trong phần additional có thể giúp resolver tiếp tục tìm authoritative server, nhưng nếu nó nằm ngoài phạm vi tin cậy phù hợp, **không nên cache vô điều kiện**. Các quy tắc bailiwick giúp chống một dạng nhiễm độc resolver.

### 21.4. Mã hóa transport không sửa dữ liệu authoritative bị chiếm quyền

Nếu tài khoản quản trị DNS bị chiếm đoạt và kẻ tấn công đổi bản ghi A hợp lệ ở authoritative zone, client dùng DoH vẫn có thể nhận **dữ liệu sai về mặt nghiệp vụ** qua kênh mã hóa.

Do đó cần cả **bảo vệ quyền quản trị, MFA, audit log, review thay đổi và kế hoạch khôi phục zone**.

## 22. DNS rebinding và ranh giới truy cập mạng nội bộ

**DNS rebinding** là họ rủi ro trong đó một tên do bên không tin cậy kiểm soát có thể thay đổi địa chỉ trả về theo thời gian để một ứng dụng/browser hoặc thành phần backend kết nối tới vùng mạng không mong muốn.

### 22.1. Tại sao liên quan tới ứng dụng web?

Một ứng dụng backend nhận URL từ người dùng để tải ảnh/bài nộp từ Internet có thể:

1. Phân giải hostname và kiểm tra IP ban đầu.
2. Sau đó thực hiện kết nối hoặc redirect/re-resolve.
3. Tại thời điểm kết nối, hostname trỏ tới IP nội bộ hoặc metadata service.

Nếu chính sách chỉ kiểm tra **tên hoặc IP ở bước đầu** mà không buộc kết nối tới endpoint đã được thẩm định, có nguy cơ **server-side request forgery (SSRF)** hoặc truy cập ngoài ý định.

### 22.2. Hướng phòng vệ cấp cao

- Không coi hostname bên ngoài là nguồn chứng minh quyền truy cập mạng.
- Phân loại và chặn phạm vi IP nội bộ, loopback, link-local, metadata theo yêu cầu.
- Ràng buộc/kiểm tra **địa chỉ thực được kết nối**, kể cả redirect và các lần phân giải lại.
- Sử dụng allowlist, proxy egress có chính sách và quyền mạng tối thiểu.
- Xác thực HTTP/TLS/authorization đúng đích.

Đây là bài toán **thiết kế ranh giới tin cậy**, không phải chỉ cần đặt TTL dài là loại bỏ hoàn toàn rebinding.

### 22.3. DNSSEC có ngăn DNS rebinding không?

DNSSEC chứng minh dữ liệu do zone ký hợp lệ, **không cấm chủ zone hợp lệ thay đổi IP theo thời gian**. Vì vậy DNSSEC không tự sửa một ứng dụng backend sai về chính sách egress hoặc chấp nhận hostname từ nguồn không tin cậy.

## 23. DNS amplification và khả năng lạm dụng resolver

Vì DNS truyền thống có thể dùng UDP và phản hồi đôi khi lớn hơn câu hỏi, một resolver cấu hình kém có thể bị lạm dụng trong **tấn công khuếch đại/phản xạ** nếu cơ chế mạng cho phép giả mạo địa chỉ nguồn và phản hồi gửi về nạn nhân.

### 23.1. Hệ quả cho người vận hành DNS

- Không cung cấp recursive resolver công khai khi không có nhu cầu và kiểm soát phù hợp.
- Giới hạn client được phép recursion qua ACL/mạng xác thực.
- Áp dụng rate limiting/response policy thích hợp cho authoritative/resolver.
- Theo dõi lưu lượng bất thường và phối hợp giảm spoofing ở mạng nguồn.
- Cấu hình UDP/TCP/EDNS hợp lý, tránh phản hồi quá lớn không cần thiết.

**Không cần tạo lưu lượng thử tải tấn công trên mạng công cộng** để học những khái niệm này; chẩn đoán và benchmark phải trong môi trường được cấp phép, có giới hạn.

### 23.2. Open resolver và authoritative server khác nhau

Một authoritative server mở cho Internet để trả dữ liệu zone công khai là bình thường trong nhiều trường hợp. Một **recursive resolver** nhận làm recursion cho người dùng không xác thực có thể trở thành **open resolver** không mong muốn.

Hai vai trò cần chính sách quyền và chống lạm dụng khác nhau.

### 23.3. Chống DoS không chỉ bằng DNSSEC

DNSSEC thêm chữ ký/dữ liệu có thể làm một số phản hồi lớn hơn và yêu cầu tính toán validation. Nó không thay thế quản lý băng thông, caching, rate limit và cơ chế phòng chống DDoS ở mạng.

## 24. Split-horizon DNS, private names và service discovery

Trong doanh nghiệp hoặc hệ thống nhiều môi trường, cùng một tên có thể trả câu trả lời khác tùy resolver/mạng:

```text
Nhân viên qua VPN:
  api.academy.example. → 10.20.0.10 (địa chỉ nội bộ theo chính sách)

Người dùng Internet:
  api.academy.example. → 203.0.113.10 (địa chỉ công khai minh họa)
```

Đây là một mô hình **split-horizon DNS**: dữ liệu được công bố theo phạm vi mạng/chính sách.

### 24.1. Rủi ro về chẩn đoán

Nếu kỹ sư hỏi authoritative công khai và thấy IP công khai, nhưng browser của nhân viên đang dùng resolver VPN nội bộ, hai kết quả có thể **đều phù hợp chính sách**, không phải một bên nhất thiết sai.

Khi debug phải ghi rõ:

- Máy/đường mạng đang sử dụng.
- Resolver được hỏi.
- Có VPN, proxy, DNS nội bộ và conditional forwarding không.
- Query name/type và thời điểm.

### 24.2. mDNS và tên cục bộ

**Multicast DNS (mDNS)** được dùng cho một số cơ chế khám phá tên/dịch vụ trong mạng cục bộ, thường với hậu tố `.local.` theo mô hình tương ứng. Nó **khác DNS unicast đệ quy công cộng**: phạm vi và cách phát câu hỏi/phản hồi khác nhau.

Một lệnh `ping printer.local` thành công trong LAN không chứng minh có delegation `local.` trên DNS root Internet.

### 24.3. LLMNR và những nguồn tên khác

Một số nền tảng hoặc mạng có thể bật **LLMNR**, NetBIOS name resolution hoặc các cơ chế tên cục bộ khác. Chúng có mô hình bảo mật, khả năng và rủi ro riêng; không được gộp tất cả hoạt động `getaddrinfo` thành «truy vấn DNS 53».

### 24.4. Service discovery trong cluster

Các hệ thống container/orchestration có thể cung cấp DNS nội bộ để tìm **service name**, thay đổi IP endpoint theo vòng đời workload. Khi đó:

- Tên service thuộc **phạm vi cluster**.
- Có chính sách DNS nội bộ, cache và TTL riêng.
- Kết quả có thể chỉ tới virtual IP hoặc nhiều endpoint theo cấu hình.
- Health/readiness và load balancing có thể do các thành phần ngoài DNS xử lý.

Không nên giả định tên DNS nội bộ của một cluster có thể được phân giải trực tiếp từ Internet hay từ mạng khác.

## 25. Quy trình chẩn đoán DNS theo từng tầng

Khi một người dùng báo «không vào được trang học», đừng kết luận ngay «DNS lỗi». Trước hết xác định **điểm thất bại**:

```mermaid
flowchart TD
    A["Không vào được dịch vụ bằng hostname"] --> B{"Ứng dụng có địa chỉ IP để thử?"}
    B -- "Không" --> C["Kiểm tra resolver, hosts, cache, DNS query/RCODE"]
    C --> D{"Resolver trả gì?"}
    D -- "NXDOMAIN/NODATA" --> E["Kiểm tra tên, loại record, authoritative và cache"]
    D -- "SERVFAIL/timeout" --> F["Kiểm tra resolver, DNSSEC, mạng, server"]
    D -- "REFUSED" --> G["Kiểm tra quyền recursion/ACL"]
    B -- "Có" --> H{"Thiết lập kết nối được?"}
    H -- "Không" --> I["Kiểm tra IP, port, firewall, routing, server"]
    H -- "Có" --> J{"TLS/HTTP/nghiệp vụ hoạt động?"}
    J -- "Không" --> K["Kiểm tra chứng chỉ, SNI, HTTP, auth, ứng dụng"]
    J -- "Có" --> L["Xác minh đúng dữ liệu/người dùng/đường đi"]
```

### 25.1. Ghi đủ thông tin ngay từ đầu

Một phiếu sự cố nên có:

- Hostname chính xác và **URL** (có port khác chuẩn không).
- Máy người dùng, hệ điều hành, mạng/VPN và thời điểm xảy ra.
- Có IPv4, IPv6 hay cả hai.
- Resolver được dùng và có proxy/DoH trình duyệt không.
- Truy vấn **loại nào**: A, AAAA, MX, TXT hay HTTPS.
- RCODE/timeout và TTL nếu có.
- Kết quả từ resolver cấu hình và authoritative server.
- Lỗi ở tầng TCP/TLS/HTTP nếu DNS có trả IP.

### 25.2. Bước 1 — Xác minh cách viết tên

Phân biệt:

```text
learn.academy.example.       FQDN đầy đủ
learn.academy.example        thường được hiểu là tên đầy đủ, tùy API
learn                       có thể áp dụng search suffix
learne.academy.example.      tên viết sai
```

Với tên quốc tế hóa, kiểm tra cả cách client áp dụng IDNA và tên ASCII kết quả. Một lỗi đánh máy có thể tạo **NXDOMAIN hợp lệ**, hoàn toàn không phải resolver bị hỏng.

### 25.3. Bước 2 — Truy vấn resolver mà ứng dụng đang sử dụng

Hãy đặt câu hỏi với **đúng resolver** từ đường truy cập thực tế. Nếu browser dùng DoH riêng, chỉ chạy `dig` theo resolver OS có thể cho kết quả khác vì nó đi qua **đường DNS khác**.

### 25.4. Bước 3 — So sánh với authoritative server

Nếu recursive resolver trả IP cũ nhưng authoritative server hiện trả IP mới, hãy xem:

- TTL còn lại của dữ liệu cũ.
- Có nhiều authoritative server chưa đồng bộ không.
- Có các CNAME chain hoặc cache khác không.
- Có split-horizon hoặc policy khác nhau không.

Nếu authoritative server cũng trả IP cũ, **xóa cache ở laptop không sửa được dữ liệu gốc**.

### 25.5. Bước 4 — Xem DNSSEC nếu cần

Khi authoritative trả dữ liệu nhưng validating resolver báo SERVFAIL, kiểm tra:

- Bản ghi DS ở parent và DNSKEY ở child.
- Chữ ký RRSIG hết hạn hoặc chưa hiệu lực.
- Khóa bị đổi mà chain chưa cập nhật đúng.
- Đồng hồ hệ thống/trạng thái validation.

Không tắt xác thực DNSSEC để «làm hết lỗi» rồi coi là đã sửa nguyên nhân. Có thể làm như vậy để **thử nghiệm chẩn đoán có kiểm soát**, nhưng cần giải quyết cấu hình ký/chain thực tế.

### 25.6. Bước 5 — Nếu DNS đúng, chuyển sang tầng tiếp theo

Địa chỉ đúng nhưng TCP timeout có thể do firewall, routing, IP không còn phục vụ hoặc cổng sai. TCP thành công nhưng TLS báo hostname mismatch là vấn đề chứng chỉ/SNI. HTTP 404 là việc server xử lý đường dẫn, không phải tên không có trong DNS.

## 26. `dig`: đọc và đặt câu hỏi DNS có chủ đích

`dig` là công cụ phổ biến trên hệ thống có bộ DNS utilities phù hợp. Các lệnh sau **chỉ minh họa cú pháp**, không được chạy trong quá trình viết bài này và không chứng minh một domain hiện đang có những bản ghi cụ thể.

### 26.1. Hỏi A, AAAA, MX, NS và TXT

```bash
dig example.com A
dig example.com AAAA
dig example.com MX
dig example.com NS
dig example.com TXT
```

Kết quả cần đọc:

1. **QUESTION SECTION:** đang hỏi đúng tên/type chưa.
2. **status/RCODE:** NOERROR, NXDOMAIN, SERVFAIL...
3. **ANSWER SECTION:** record thực sự trả lời.
4. **AUTHORITY/ADDITIONAL:** referral, SOA, glue, metadata bổ trợ.
5. **TTL và flags:** dữ liệu từ cache hay authoritative, recursion/TC/AD theo ngữ nghĩa.

### 26.2. Hỏi một resolver được chỉ định

```bash
# Dùng một DNS resolver mà bạn được phép sử dụng.
dig @192.0.2.53 learn.academy.example. A
```

Ở đây `192.0.2.53` là **địa chỉ tài liệu**, lệnh sẽ không cho kết quả thực tế hữu ích nếu không có một server thử nghiệm thực sự ở đó. Trong chẩn đoán thật, thay bằng địa chỉ resolver **được tổ chức cho phép**.

### 26.3. Hỏi authoritative server trực tiếp

```bash
# Nếu ns1 là authoritative thật trong môi trường kiểm soát:
dig @ns1.academy.example. learn.academy.example. A +norecurse
```

`+norecurse` yêu cầu không dùng recursion. Để xác định server có trả lời **authoritative** hay chỉ referral, xem **AA, answer, RCODE** và trạng thái server theo đúng zone.

Hỏi theo tên `ns1.academy.example.` cũng cần bước phân giải **địa chỉ của ns1** để công cụ kết nối tới nó. Trong điều tra vòng delegation, chỉ định IP server đã được xác minh có thể giúp tránh phụ thuộc đường tên đang lỗi.

### 26.4. `+trace`

```bash
dig +trace example.com A
```

Chế độ trace có thể cho thấy quá trình công cụ lần theo delegation qua các máy DNS. Nhưng **đường trace không nhất thiết giống đường lookup của trình duyệt**: nó có thể bỏ qua cache/forwarder/DoH của browser và chịu chính sách mạng riêng.

Đồng thời, trên mạng chặn UDP/TCP đến authoritative servers, trace có thể thất bại dù recursive resolver cấu hình của máy vẫn phục vụ bình thường.

### 26.5. Thử TCP

```bash
dig +tcp example.com A
```

Nếu UDP không hoạt động nhưng TCP trả lời, hoặc ngược lại, cần xem firewall, chính sách server và giới hạn phản hồi. **Không suy ra nguyên nhân từ đúng một phép thử** vì các resolver và đường mạng có thể khác nhau.

### 26.6. Quan sát DNSSEC

```bash
dig +dnssec example.com A
dig example.com DS
dig example.com DNSKEY
```

`+dnssec` có thể yêu cầu dữ liệu DNSSEC trong câu trả lời theo EDNS; việc thấy RRSIG không tự là xác minh chữ ký. **DNSSEC validation** đòi hỏi chuỗi tin cậy và một validating resolver/công cụ thích hợp.

### 26.7. Dạng ngắn

```bash
dig +short example.com A
```

Dạng ngắn thuận tiện cho script thử nghiệm nhưng **làm mất nhiều metadata quan trọng** như RCODE, authority, TTL, flags. Khi điều tra NXDOMAIN/SERVFAIL hoặc delegation, dùng dạng đầy đủ.

### 26.8. `ANY` không phù hợp kiểm kê mọi record

```bash
# KHÔNG dựa vào ANY để tìm đầy đủ các loại RR.
dig example.com ANY
```

Để kiểm tra bản ghi thật, truy vấn **từng loại cụ thể**, đọc zone từ nguồn quản trị được cấp quyền hoặc dùng API của DNS provider. Không nên coi phản hồi ANY thiếu MX/TXT là bằng chứng chúng không tồn tại.

## 27. `nslookup` và các công cụ theo hệ điều hành

Các công cụ khác nhau có thể đi qua **những đường name resolution khác nhau**. Chúng hữu ích khi được dùng để trả lời câu hỏi cụ thể, không nên chỉ chạy hết lệnh rồi xem có dòng màu đỏ không.

### 27.1. `nslookup`

```bash
nslookup example.com
nslookup -type=MX example.com
```

`nslookup` có trên nhiều môi trường; cách hiển thị và lựa chọn resolver có khác biệt theo nền tảng. Nó thường **truy vấn DNS** theo cấu hình riêng của công cụ, không nhất thiết áp dụng đúng mọi quy tắc `hosts`, NSS hay cache của ứng dụng.

### 27.2. Linux: xem đường name resolution của OS

```bash
# Nếu máy dùng NSS/glibc và có công cụ getent:
getent ahosts example.com

# Nếu máy dùng systemd-resolved và có công cụ phù hợp:
resolvectl status
resolvectl query example.com
```

`getent` hỏi các nguồn **name service** theo cấu hình NSS, nên có thể cho kết quả khác với `dig` nếu máy dùng `hosts` hoặc nguồn tên riêng. `resolvectl` liên quan hệ sử dụng **systemd-resolved**, không phải lệnh có sẵn trên mọi Linux.

Tệp cấu hình như `/etc/resolv.conf` có thể chứa chỉ dẫn resolver, nhưng đôi khi chỉ tới **local stub/forwarder** hoặc do một thành phần quản lý tự sinh. Không nên sửa tay file này mà không hiểu ai quản lý nó.

### 27.3. Windows: `Resolve-DnsName` và thông tin DNS client

```powershell
# PowerShell trên Windows có cmdlet phù hợp:
Resolve-DnsName -Name example.com -Type A
Resolve-DnsName -Name example.com -Type AAAA

# Một số thông tin cache và cấu hình DNS client:
ipconfig /displaydns
ipconfig /all
```

Những công cụ này không tự thay thế chẩn đoán DNS riêng trong browser hoặc proxy. Tùy cấu hình, một số truy vấn có thể không xuất hiện trong cùng cache được `ipconfig` hiển thị.

### 27.4. macOS: xem cấu hình resolver

```bash
scutil --dns

# Truy vấn một hostname qua cơ chế tra cứu hệ thống phù hợp:
dscacheutil -q host -a name example.com
```

Môi trường macOS có các cơ chế DNS và cache của hệ thống; dữ liệu công cụ trả về phụ thuộc phiên bản và cấu hình. Không nên dùng một tập lệnh Linux như thể macOS có sẵn đầy đủ `resolvectl` hoặc `getent`.

### 27.5. Flush cache là tác vụ can thiệp trạng thái

Các hệ điều hành/browser có cách xóa hoặc làm mới cache khác nhau. Trong vận hành, **ưu tiên kiểm tra TTL, authoritative và recursive trước**; flush cache có thể hỗ trợ xác định tầng bị giữ dữ liệu nhưng không sửa zone gốc, không làm những kết nối đã mở đổi IP và có thể ảnh hưởng những ứng dụng khác.

## 28. Python: phân giải tên bằng thư viện chuẩn

Python có module `socket` với API `getaddrinfo`, là một cách sử dụng cơ chế phân giải tên theo hệ thống/runtime.

### 28.1. Ví dụ `getaddrinfo`

```python
import socket


def resolve_web_endpoints(hostname: str, port: int = 443):
    return socket.getaddrinfo(
        hostname,
        port,
        family=socket.AF_UNSPEC,
        type=socket.SOCK_STREAM,
    )


if __name__ == "__main__":
    # example.com là domain dùng trong tài liệu;
    # kết quả thực tế phụ thuộc môi trường và thời điểm.
    try:
        endpoints = resolve_web_endpoints("example.com")
    except socket.gaierror as exc:
        print("Name resolution failed:", exc)
    else:
        for family, socktype, proto, canonname, sockaddr in endpoints:
            print(family, socktype, proto, sockaddr)
```

**Không có kết quả IP cố định được khẳng định cho đoạn mã này**; ví dụ nhằm dạy cách sử dụng API.

### 28.2. Vì sao dùng `AF_UNSPEC`?

`AF_UNSPEC` cho phép hệ thống xem xét các họ địa chỉ phù hợp như IPv4 và IPv6 theo chính sách. `SOCK_STREAM` nhắm tới endpoint stream. Với giao thức ứng dụng khác, cách chọn loại socket/port có thể khác.

Kết quả có thể chứa nhiều endpoint và có thể có trùng lặp theo cách hệ thống trình bày. Thứ tự trả về không nên được coi là một bảo đảm «địa chỉ đầu tiên luôn nhanh nhất» cho mọi mạng.

### 28.3. `gethostbyname` có giới hạn

`socket.gethostbyname` là API tra tên hướng IPv4 trong mô hình truyền thống, không phù hợp nếu muốn xử lý cả IPv6. Với ứng dụng mạng hiện đại cần hỗ trợ dual-stack, nên hiểu và dùng `getaddrinfo` phù hợp.

### 28.4. `getaddrinfo` có trả TTL không?

API `socket.getaddrinfo` **không thiết kế để trả TTL, RCODE chi tiết hoặc toàn bộ phần authority/additional** cho mỗi câu hỏi DNS. Nếu cần phân tích giao thức DNS, dùng công cụ/SDK DNS phù hợp.

Nếu `getaddrinfo` thành công dù `dig` tới authoritative chưa hoạt động, có thể do **hosts, cache hoặc chính sách resolver**. Không nên suy luận nó đã thực hiện một truy vấn UDP A trực tiếp.

### 28.5. Không ghi bộ cache ngây thơ không hết hạn

Một ứng dụng viết:

```python
# MẪU THIẾT KẾ SAI nếu dùng mãi cho host thay IP:
#
# IP_BY_HOST = {}
# def get_ip_once(host):
#     if host not in IP_BY_HOST:
#         IP_BY_HOST[host] = socket.gethostbyname(host)
#     return IP_BY_HOST[host]  # Không hết hạn, không IPv6.
```

Đây là ví dụ về **cache không có thời hạn**, có thể giữ IP cũ vô hạn theo vòng đời ứng dụng. Muốn cache trong sản phẩm, cần chính sách TTL/refresh, xử lý lỗi, nhiều địa chỉ và khả năng failover. Với nhiều thư viện HTTP, resolver/connection pool có chính sách riêng; không nên tự tạo lớp cache nếu không cần.

### 28.6. Python không tự làm truy vấn DoH

Một lời gọi `socket.getaddrinfo` không đồng nghĩa «Python dùng DoH». Nó đi qua cơ chế name resolution hiện hành của OS/runtime. Nếu muốn DoH trực tiếp, cần một client/giao thức phù hợp và phải hiểu trust, chính sách DNS nội bộ và bảo mật; không tự coi `https` ở URL ứng dụng là DoH.

## 29. Độ trễ DNS, caching và hiệu năng ứng dụng

Độ trễ DNS không chỉ là thời gian một gói tin đi đến một máy chủ. Nó có thể gồm:

- Tra cache trong browser/OS.
- Tra cache recursive resolver.
- Các truy vấn iterative nếu thiếu cache.
- Xử lý CNAME và A/AAAA/HTTPS theo nhu cầu.
- DNSSEC validation, TLS tới resolver nếu dùng DoH/DoT và chi phí kết nối liên quan.
- Retry/timeouts nếu mạng hoặc máy chủ không phản hồi.

### 29.1. Mô hình cache hit/miss đơn giản

Giả sử tỷ lệ cache hit là `h`, latency khi hit `L_h` và latency khi miss `L_m`. Một mô hình kỳ vọng đơn giản:

$$
E[L]=h L_h+(1-h)L_m.
$$

Ví dụ **chỉ là số giả định**:

```text
h       = 0.90
L_hit   = 2 ms
L_miss  = 80 ms

E[L] = 0.9×2 + 0.1×80 = 9.8 ms
```

Mô hình này không thể hiện tail latency, các yêu cầu song song, DNS alias chain, thời gian chờ và những hiệu ứng tải phụ thuộc nhau. Nó giúp thấy **tại sao cache có ích**, không phải dự đoán mọi lần mở web.

### 29.2. TTL và cache hit không tuyến tính đơn giản

Giảm TTL có thể làm nhiều truy vấn đến recursive/authoritative hơn, nhưng mức thay đổi phụ thuộc **phân phối yêu cầu, số client, các tầng cache và cách resolver làm mới**. Không thể nói «giảm TTL từ 600 xuống 60 làm tải tăng chính xác 10 lần» cho mọi hệ thống.

### 29.3. DNS latency và HTTP latency là hai đại lượng

Ứng dụng có thể tái sử dụng kết nối HTTP/2 hoặc HTTP/3 và không phân giải tên trước **mỗi request**. Một phiên có thể đã thiết lập TLS/QUIC, nên DNS chỉ ảnh hưởng một số thời điểm kết nối mới hoặc refresh.

Ngược lại, một kết nối đến IP cũ có thể tiếp tục tồn tại khi DNS đã đổi; việc cập nhật TTL không tự can thiệp kết nối đang hoạt động.

### 29.4. CNAME và nhiều lookup

Nếu ứng dụng cần một host có CNAME qua nhiều tên, resolver có thể phải tra thêm bản ghi của tên đích khi dữ liệu chưa cache. Tối ưu DNS chỉ hữu ích khi đo thấy **phân giải tên là phần đáng kể của độ trễ thực**, không nên bỏ qua bottleneck DB hoặc backend CPU.

### 29.5. Cấu hình DNS có thể tác động tính sẵn sàng

Một authoritative server gặp sự cố nhưng resolver còn cache dữ liệu hợp lệ có thể làm ứng dụng **chưa bị ảnh hưởng ngay**. Khi hết TTL, lỗi có thể xuất hiện. Một số resolver có khả năng **serve stale** trong những hoàn cảnh được cấu hình, nhưng đó là chính sách/khả năng cụ thể, không phải cam kết DNS luôn phục vụ dữ liệu quá hạn.

## 30. Tình huống thiết kế: DNS cho một nền tảng học tập

Giả sử nền tảng có:

- `learn.academy.example.`: ứng dụng web cho người học.
- `api.academy.example.`: API chính.
- `static.academy.example.`: tài nguyên tĩnh qua CDN.
- `mail.academy.example.`: hệ thống gửi thư theo yêu cầu riêng.
- `internal-api.academy.example.`: endpoint chỉ nhân viên/worker nội bộ.

### 30.1. Sơ đồ hệ thống khái niệm

```mermaid
flowchart TD
    U["Người học / trình duyệt"] --> R["Recursive resolver theo cấu hình"]
    R --> D["Authoritative DNS của academy.example"]
    D -->|"learn/api"| P["IP/endpoint public"]
    D -->|"static"| C["Tên/địa chỉ CDN"]
    U -->|"HTTPS sau khi phân giải"| P
    U -->|"HTTPS sau khi phân giải"| C
    I["Worker trong mạng nội bộ"] --> IR["Resolver nội bộ có split DNS"]
    IR --> B["Internal API / DB service"]
```

Mũi tên thể hiện **quan hệ khái niệm**, không phải mọi truy vấn DNS luôn đi thẳng tới authoritative. Resolver thường cache, forward hoặc tiếp tục iterative theo delegation.

### 30.2. Quyết định cho tên công khai

- Web và API nên có hostname rõ và chứng chỉ TLS phù hợp.
- Nếu dùng CDN cho `static`, phải hiểu cơ chế CNAME/ALIAS và những giới hạn ở zone apex.
- Khi đổi backend, lập kế hoạch TTL, health check và thời gian giữ endpoint cũ.
- Tránh hard-code IP trong client nếu dịch vụ có thể đổi máy.

### 30.3. Quyết định cho tên nội bộ

- DNS nội bộ có thể công bố địa chỉ riêng theo chính sách.
- Không dùng địa chỉ private DNS như một **thay thế duy nhất cho authentication/authorization**.
- Nếu VPN/DoH/browser resolver có đường đi khác, cần xác định tên nào phải được phân giải ở đâu.
- API backend nên bảo vệ truy cập bằng mTLS/identity/quyền phù hợp theo mô hình.

### 30.4. Quyết định về phụ thuộc và phục hồi

Một dịch vụ không nên giả định:

- DNS luôn trả một IP duy nhất.
- Trả IP có nghĩa backend khỏe.
- TTL hết hạn buộc tất cả client đổi ngay.
- Mọi recursive resolver tuân thủ hoàn toàn cùng một cache policy.

Thay vào đó, client cần **timeout kết nối, retry có giới hạn và idempotency khi có side effect**. Tầng mạng không tự sửa được một yêu cầu «nộp bài» bị gửi lại sau khi server đã ghi DB.

### 30.5. Quyền quản trị DNS

Những thay đổi nhạy cảm nên có:

1. Xác thực mạnh cho tài khoản quản trị DNS.
2. Phân quyền riêng với zone sản xuất.
3. Review thay đổi, history và audit.
4. Kiểm tra cú pháp zone và kết quả trên mọi authoritative.
5. Quy trình rollback, giữ thông tin bản ghi cũ.
6. Theo dõi lỗi DNSSEC, NXDOMAIN, SERVFAIL và bất thường.

DNS nằm trên **đường dẫn truy cập của nhiều dịch vụ**, nên một lỗi nhỏ ở delegation hoặc zone có thể tạo ảnh hưởng rộng hơn một bug trong một API đơn lẻ.

## 31. Ba kịch bản sự cố và cách tìm nguyên nhân

### Tình huống A — Vừa tạo `quiz.academy.example.` nhưng người dùng vẫn thấy NXDOMAIN

**Bằng chứng giả định:**

```text
Authoritative mới: quiz.academy.example. A 192.0.2.80
Recursive R1:     NXDOMAIN
Recursive R2:     A 192.0.2.80
```

**Giả thuyết:** trước khi tạo bản ghi, R1 từng cache NXDOMAIN; negative TTL chưa hết. Hoặc R1 đang dùng forwarding/split DNS khác, hoặc authoritative servers chưa đồng bộ.

**Cách điều tra:**

1. Hỏi từng authoritative server của zone và xem serial/bản ghi.
2. Kiểm tra RCODE và SOA trong phản hồi âm từ R1.
3. So sánh resolver R1/R2, TTL và chính sách.
4. Đợi cache hết hạn theo khả năng/chính sách hoặc dùng biện pháp refresh có kiểm soát.

**Không kết luận** «Internet chưa cập nhật» như một hiện tượng bí ẩn. Chỉ ra cụ thể **nguồn dữ liệu hoặc tầng cache nào còn khác**.

### Tình huống B — `dig` trả A đúng nhưng trình duyệt không vào được

**Bằng chứng giả định:**

```text
dig:          NOERROR, A 192.0.2.71
browser:      NET::ERR_CERT_COMMON_NAME_INVALID (minh họa)
```

**Giả thuyết:** DNS trả IP hợp lệ theo zone, nhưng TLS certificate của endpoint không phù hợp hostname hoặc đường kết nối đi tới sai virtual host.

**Điều tra:** kiểm tra SNI, certificate SAN, cổng, TLS termination, proxy/CDN và tên trong URL. Không sửa DNS nếu vấn đề là **cấu hình chứng chỉ** tại đúng endpoint.

### Tình huống C — Authoritative trả A nhưng một resolver luôn SERVFAIL

**Bằng chứng giả định:**

```text
Authoritative: trả RRset A và dữ liệu DNSSEC
Validating resolver: SERVFAIL
Resolver khác: có thể trả A theo chính sách khác
```

**Giả thuyết:** chain of trust DNSSEC lỗi do DS/DNSKEY không khớp, RRSIG hết hạn hoặc sai cấu hình validation. Cũng có thể là lỗi mạng/authoritative/EDNS; cần xác minh.

**Điều tra:** kiểm tra DS tại parent, DNSKEY và RRSIG tại child, chữ ký còn hiệu lực, đường truy vấn và các log validation. Sửa bản ghi/khóa có thẩm quyền; không coi việc tắt DNSSEC vĩnh viễn là phương án mặc định.

### 31.4. Những chi tiết cần giữ trong báo cáo sự cố

- Thời điểm ghi nhận với múi giờ.
- Resolver được hỏi, địa chỉ server và cách hỏi.
- Tên chính xác, type, RCODE, TTL, flags.
- Answer/authority/additional liên quan.
- So sánh authoritative và recursive.
- Sự cố nằm ở DNS, transport, TLS, HTTP hay nghiệp vụ.
- Đã thay đổi cấu hình gì, khi nào và kết quả kiểm tra sau thay đổi.

Nếu có bản ghi người dùng nội bộ hoặc thông tin mạng nhạy cảm, cần **ẩn dữ liệu thích hợp** trước khi chia sẻ báo cáo ra ngoài phạm vi được phép.

## 32. Bài tập tự luyện kèm đáp án gợi ý

### Bài 1 — Phân tích URL

Cho URL `https://learn.academy.example:8443/courses/71`. Thành phần nào thường được dùng làm tên để phân giải DNS? DNS có trả `/courses/71` không?

**Đáp án:** hostname là `learn.academy.example`. DNS thường cung cấp RR cho tên, không trả path `/courses/71`; ứng dụng HTTP xử lý path sau khi kết nối. `8443` là port tường minh, không nằm trong bản ghi A/AAAA.

### Bài 2 — Tên miền và IP

Một tên có hai bản ghi A và một bản ghi AAAA. Có thể nói DNS sai vì «một tên phải có đúng một IP» không?

**Đáp án:** không. Một RRset A có thể chứa nhiều địa chỉ IPv4; một tên cũng có thể có AAAA cho IPv6. Client lựa chọn địa chỉ theo chính sách và tình trạng kết nối.

### Bài 3 — FQDN và dấu chấm cuối

Giải thích dấu chấm cuối ở `api.academy.example.`. Nếu viết `api` trong zone file có `$ORIGIN academy.example.`, nó biểu thị tên nào?

**Đáp án:** dấu chấm cuối biểu thị tên tuyệt đối tới root. `api` là tên tương đối, thường được ghép thành `api.academy.example.` theo origin.

### Bài 4 — Domain và zone

`lab.academy.example.` được ủy quyền cho nhóm quản trị khác. Nó có nhất thiết vẫn nằm trong cùng zone file với `academy.example.` không?

**Đáp án:** không. Domain là cây tên; zone là ranh giới quản lý authoritative. Delegation có thể tách `lab.academy.example.` thành một zone con.

### Bài 5 — Vai trò resolver

Một ứng dụng gọi `getaddrinfo`, máy dùng stub resolver hỏi một recursive resolver. Ai thường làm việc hỏi root/TLD/authoritative khi cache miss?

**Đáp án:** recursive resolver hoặc các upstream/forwarder mà nó sử dụng, chứ không nhất thiết ứng dụng tự hỏi root.

### Bài 6 — Root có biết mọi website không?

Vì sao root DNS không cần lưu bản ghi A của hàng triệu host ứng dụng?

**Đáp án:** DNS phân cấp và ủy quyền; root có thể hướng resolver tới name servers của TLD, TLD hướng tới zone tương ứng, authoritative zone trả bản ghi.

### Bài 7 — Glue

Zone `lab.academy.example.` dùng NS `ns1.lab.academy.example.`. Tại sao zone cha có thể cần bản ghi glue?

**Đáp án:** địa chỉ NS nằm trong chính miền được ủy quyền. Nếu chưa có địa chỉ của NS, resolver có thể rơi vào vòng cần hỏi zone con để tìm địa chỉ server của zone con. Glue hỗ trợ bootstrap.

### Bài 8 — NS hay CNAME?

Một nhóm muốn ủy quyền `lab.academy.example.` cho server riêng và đề nghị thay NS bằng CNAME. Có đúng chức năng không?

**Đáp án:** không. NS thực hiện phân cấp/ủy quyền authoritative; CNAME là bí danh tên, không thay thế cơ chế delegation.

### Bài 9 — CNAME và chuyển trang

`www.academy.example.` có CNAME trỏ tới `learn.academy.example.`. Trình duyệt có tự nhận HTTP 301 và đổi thanh địa chỉ thành `learn.academy.example` không?

**Đáp án:** không. CNAME ảnh hưởng phân giải tên; HTTP redirect là phản hồi ứng dụng ở tầng khác.

### Bài 10 — CNAME tại apex

Vì sao không thể cấu hình một CNAME thông thường tại `academy.example.` cùng với các RR SOA và NS của zone apex?

**Đáp án:** owner có CNAME không được đồng thời mang các RR dữ liệu thông thường khác theo quy tắc DNS truyền thống; apex của zone có SOA/NS. Một số DNS provider có giải pháp ALIAS/flattening riêng.

### Bài 11 — TTL

Resolver lấy RRset A với TTL 600 giây tại `t=0`. Bản authoritative đổi tại `t=100`. Resolver có thể trả IP cũ ở `t=200` không?

**Đáp án:** có, nếu cache còn hợp lệ theo TTL và chính sách. Thay authoritative không tự xóa cache đó.

### Bài 12 — Negative caching

Người dùng hỏi `new.academy.example.` trước khi bản ghi được tạo và nhận NXDOMAIN. Sau đó bản ghi A mới xuất hiện. Tại sao một resolver vẫn trả NXDOMAIN?

**Đáp án:** nó có thể đã cache câu trả lời âm theo negative TTL. Cần kiểm tra SOA/negative caching, authoritative và chính sách resolver.

### Bài 13 — NXDOMAIN với NODATA

`learn.academy.example.` có A nhưng không có MX. Hỏi MX trả NOERROR với answer rỗng. Đó có nhất thiết là NXDOMAIN không?

**Đáp án:** không. Đây là trường hợp **NODATA** cho loại RR đã hỏi, khác với tên không tồn tại.

### Bài 14 — SERVFAIL

Một validating resolver trả SERVFAIL, nhưng authoritative có A và RRSIG. Có thể kết luận DNSSEC đã hợp lệ vì «có chữ ký» không?

**Đáp án:** không. Chữ ký có thể không hợp lệ, hết hạn hoặc chain DS/DNSKEY không đúng; cũng có thể có lỗi mạng/server. Cần kiểm tra validation và đường dữ liệu.

### Bài 15 — UDP và TCP

Phản hồi DNS UDP có cờ `TC=1`. Client có thể cần làm gì? TCP 53 có phải chỉ dùng cho zone transfer không?

**Đáp án:** có thể thử lại qua TCP theo cơ chế client. TCP dùng cả cho nhiều truy vấn DNS thông thường và các trường hợp phản hồi lớn, không chỉ zone transfer.

### Bài 16 — EDNS

EDNS(0) giúp DNS có thể làm gì? Nó có loại bỏ hoàn toàn giới hạn MTU và fragmentation không?

**Đáp án:** cung cấp những khả năng mở rộng, gồm thông báo kích thước UDP payload mong muốn và options. Không loại bỏ giới hạn mạng hoặc vấn đề phân mảnh.

### Bài 17 — DNSSEC và HTTPS

DNSSEC đã xác minh bản ghi A hợp lệ. Có thể bỏ kiểm tra TLS certificate của website không?

**Đáp án:** không. DNSSEC xác thực dữ liệu DNS theo chuỗi tin cậy; TLS xác thực endpoint và bảo vệ phiên ứng dụng.

### Bài 18 — DoH

Nếu laptop dùng DoH tới resolver R, R có thể biết tên miền người dùng hỏi không?

**Đáp án:** có. DoH bảo vệ kênh laptop–R, không ẩn truy vấn khỏi chính R và không mặc nhiên mã hóa những hop truy vấn tiếp theo.

### Bài 19 — CAA

Một bản ghi CAA có thay thế việc website cài certificate đúng tên và client kiểm tra certificate không?

**Đáp án:** không. CAA là chính sách cấp phát chứng chỉ theo cơ chế liên quan; nó không thay thế TLS.

### Bài 20 — IPv6 và A/AAAA

Trình duyệt thấy cả A lẫn AAAA nhưng IPv6 từ mạng hiện tại bị lỗi. Có được suy ra tất cả client sẽ luôn thất bại không?

**Đáp án:** không. Client có thể có chiến lược chọn/thử địa chỉ như Happy Eyeballs; kết quả thực tế phụ thuộc mạng, client và thời gian chờ.

### Bài 21 — DNS qua VPN

Máy trên VPN phân giải `api.academy.example.` thành địa chỉ private, nhưng `dig` từ máy ngoài trả địa chỉ public. Có chắc một bên bị cấu hình sai?

**Đáp án:** không. Có thể là split-horizon DNS theo chính sách. Cần biết resolver, VPN, scope và mục tiêu ứng dụng trước khi kết luận.

### Bài 22 — Browser khác `dig`

`dig` của OS trả IP mới, browser vẫn đi tới IP cũ. Nêu ít nhất ba khả năng.

**Gợi ý:** cache browser, kết nối TCP/TLS còn mở, DoH/proxy riêng, resolver policy, cache tại forwarder khác hoặc bản ghi alias chưa hết TTL.

### Bài 23 — DNS poisoning và TLS

Một attacker khiến resolver trả IP sai. Vì sao HTTPS với certificate validation đúng vẫn là lớp bảo vệ quan trọng?

**Đáp án:** client cần xác minh certificate/hostname của endpoint. Kết quả DNS bị sai không tự trao cho server giả quyền có certificate hợp lệ của domain.

### Bài 24 — DNS rebinding

Một backend kiểm tra hostname từ URL người dùng nhập, nhưng sau đó theo redirect/re-resolve tới IP nội bộ. Đâu là rủi ro và biện pháp tổng quát?

**Đáp án:** rủi ro SSRF/truy cập mạng nội bộ ngoài ý định. Cần kiểm tra và ràng buộc IP thực được kết nối, chính sách egress/allowlist, xử lý redirect và xác thực.

### Bài 25 — Mô hình latency

Giả sử cache hit `h=0.8`, thời gian hit 3 ms và miss 53 ms. Tính kỳ vọng đơn giản `E[L]`.

**Đáp án:** `0.8×3 + 0.2×53 = 2.4 + 10.6 = 13` ms. Đây là mô hình kỳ vọng có điều kiện đơn giản, không dự đoán tail latency.

### Bài 26 — Thay địa chỉ dịch vụ

Nền tảng muốn chuyển web sang IP mới vào ngày mai. Nêu một kế hoạch tránh sự cố do TTL cũ.

**Gợi ý:** giảm TTL đủ sớm; xác minh authoritative/serial; chuẩn bị backend mới và TLS; thay bản ghi; giữ IP cũ hoạt động trong khoảng chuyển; đo lưu lượng, lỗi và cache; chỉ tắt endpoint cũ khi an toàn.

### Bài 27 — Chọn lệnh chẩn đoán

Bạn cần biết recursive resolver trả MX gì, authoritative server nào quản lý zone và một công cụ có hỗ trợ trace delegation. Lệnh nhóm `dig` nào có thể giúp?

**Gợi ý:** `dig example.com MX`; `dig example.com NS`; `dig +trace example.com A`. Lưu ý `+trace` không nhất thiết mô phỏng đúng đường resolver của browser.

### Bài 28 — Tệp hosts

Một máy đã cấu hình ánh xạ tên trong hosts. Có thể sửa A tại DNS authoritative để chắc chắn ngay lập tức thay đổi kết quả của `getaddrinfo` trên máy đó không?

**Đáp án:** không. Nếu cơ chế name resolution ưu tiên hosts, kết quả có thể bị ghi đè bởi cấu hình cục bộ.

### Bài 29 — Một tên, nhiều dịch vụ

`api.academy.example.` trả A đúng nhưng HTTPS cổng 443 lỗi, trong khi một dịch vụ riêng trên cổng 8443 hoạt động. Đây là lỗi DNS hay chưa chắc?

**Đáp án:** chưa chắc là DNS. Bản ghi A không chứa cổng; cần kiểm tra URL, cổng mà client sử dụng, firewall, listener, TLS và proxy.

### Bài 30 — Thiết kế giám sát DNS

Đề xuất nhóm chỉ số và phép kiểm tra cho dịch vụ học tập nhiều vùng mạng: IP thay theo CDN, có DNSSEC và một API nội bộ sau VPN.

**Gợi ý:** theo dõi NXDOMAIN/SERVFAIL/timeout theo resolver, tỷ lệ cache hit và latency, DNSSEC validation, sự nhất quán authoritative, kết quả từ mạng public/VPN, trạng thái TLS/HTTP thật, và log thay đổi zone. Không chỉ theo dõi một phép `ping` tới một IP.

## 33. Bảng kiểm thiết kế và vận hành DNS

1. **Tên đúng:** tên miền, zone, FQDN, loại RR và môi trường (public/private) đã rõ?
2. **Quyền quản trị:** ai được sửa zone, có xác thực mạnh và audit không?
3. **Delegation:** NS ở parent trỏ đúng authoritative servers, có glue cần thiết không?
4. **Authority:** mọi authoritative server phục vụ dữ liệu nhất quán theo mô hình provider không?
5. **SOA/serial:** cập nhật zone và quá trình transfer/secondary đã được xác minh chưa?
6. **A/AAAA:** địa chỉ có đúng service, đúng mạng và đúng phiên bản triển khai?
7. **CNAME:** alias có vòng hoặc vi phạm ràng buộc cùng owner không?
8. **MX/TXT/SRV:** dữ liệu có đúng hợp đồng ứng dụng và không nhầm với IP/URL?
9. **TTL:** đã chọn theo nhu cầu thay đổi, tải và độ trễ; có kế hoạch giảm TTL trước cutover?
10. **Negative cache:** đã cân nhắc cache NXDOMAIN/NODATA khi tạo hostname mới?
11. **Resolver:** biết OS, browser, VPN, forwarder và DoH policy đang áp dụng?
12. **IPv4/IPv6:** A/AAAA và đường kết nối của cả hai họ địa chỉ đã được kiểm tra?
13. **Transport:** UDP, TCP, EDNS và phản hồi có TC có được xử lý đúng?
14. **DNSSEC:** chain DS/DNSKEY/RRSIG/NSEC khi áp dụng có hợp lệ và được giám sát?
15. **Privacy:** resolver, ECS, query logging, DoH/DoT và dữ liệu nội bộ có chính sách phù hợp?
16. **Security:** có chống poisoning, giới hạn recursion, bảo vệ tài khoản quản trị và kiểm tra TLS?
17. **Abuse prevention:** có ACL/rate limit/biện pháp chống khuếch đại và truy vấn bất thường?
18. **Proxy/CDN:** có hiểu bên nào thực sự phân giải tên và chọn endpoint?
19. **Khả năng kết nối:** DNS trả IP không thay thế health check TCP/TLS/HTTP?
20. **Ứng dụng:** client xử lý nhiều IP, timeout, retry và kết nối cũ theo hợp đồng?
21. **Vòng đời:** có kế hoạch rollback, giữ endpoint cũ và xác nhận cutover?
22. **Giám sát:** truy vấn đúng loại RR từ nhiều mạng/resolver và phân biệt RCODE với lỗi HTTP?
23. **Tính nhất quán:** split DNS, service discovery nội bộ và chính sách quyền đã rõ?
24. **Tài nguyên:** TTL ngắn và cache miss có đẩy tải quá mức lên resolver/authoritative không?
25. **Chẩn đoán:** đã lưu tên, QTYPE, resolver IP, timestamp, RCODE, TTL, flags, authoritative comparison?
26. **Kiểm thử:** thay A/AAAA, tạo tên mới, lỗi DNSSEC, thiếu thư viện mạng và timeout được kiểm tra ở môi trường phù hợp?
27. **Bảo mật backend:** URL từ người dùng có được kiểm tra nhằm tránh DNS rebinding/SSRF?
28. **Phân quyền:** không dùng sự có mặt của DNS private như chứng cứ duy nhất để cho phép truy cập dữ liệu?

## 34. Tổng kết: phân giải tên là một chuỗi hợp đồng

DNS nối **tên dễ nhớ** với **thông tin mạng/dịch vụ** bằng hệ thống dữ liệu phân cấp và phân tán. Một ứng dụng thường hỏi stub resolver; recursive resolver trả từ cache hoặc tìm qua root, TLD và những authoritative servers theo chuỗi ủy quyền. Zone chứa bản ghi tài nguyên; các loại A, AAAA, CNAME, NS, SOA, MX, TXT và những RR khác có **ý nghĩa khác nhau**, nên không được coi DNS chỉ là ánh xạ một tên sang một IP cố định.

**TTL và negative caching** giải thích vì sao bản ghi vừa thay hoặc vừa tạo không được mọi client thấy ngay. **NXDOMAIN** khác **NODATA**; `SERVFAIL` có thể liên quan upstream hoặc DNSSEC; một kết quả A đúng không chứng minh TCP, TLS hoặc ứng dụng web đang hoạt động. Phân tích lỗi đúng cần đi từ **tên, resolver, cache, delegation, authoritative, transport** sang **kết nối và nghiệp vụ** theo thứ tự.

**DNSSEC** giúp xác thực tính toàn vẹn và nguồn gốc dữ liệu DNS theo chuỗi tin cậy, còn **DoT/DoH/DoQ** bảo vệ những kênh truy vấn được cấu hình bằng cơ chế mã hóa. Chúng không thay thế **TLS cho website**, quản lý quyền, giới hạn recursion, phòng chống phishing/SSRF hay bảo vệ hệ thống quản trị DNS.

Với nền tảng học tập có API, CDN, worker nội bộ và nhiều mạng, thiết kế DNS cần cân bằng **tính đúng, hiệu năng cache, khả năng thay đổi IP, quyền riêng tư, an toàn và khả năng phục hồi**. Khi sự cố xảy ra, đừng chỉ hỏi «DNS đã cập nhật chưa», hãy hỏi **dữ liệu đang được lấy từ tầng nào, theo chính sách nào và lỗi xảy ra ở bước nào của chuỗi kết nối**.

**Ghi nhớ:** **DNS là hệ thống phân giải tên dựa trên cây phân cấp, ủy quyền, authoritative servers và các cache**. Trình tự điển hình là **ứng dụng/stub → recursive resolver → root/TLD/authoritative khi cần → trả RRset và TTL → ứng dụng chọn endpoint để kết nối**. **CNAME không phải HTTP redirect; NXDOMAIN không phải NODATA; DNSSEC không phải mã hóa; DoH không phải TLS của trang web; IP đúng không tự bảo đảm dịch vụ đúng**. Hiểu các ranh giới ấy giúp viết, vận hành và gỡ lỗi phần mềm Internet đáng tin cậy.
