# Tra cứu DNS bằng dig, host và getent

Khi một tên không phân giải như mong đợi, điều đầu tiên cần biết là **đang hỏi nguồn nào bằng công cụ nào**. `dig` và `host` chủ yếu hỏi DNS server; `getent` tra qua cơ chế NSS của hệ thống. Ba lệnh có thể trả kết quả khác nhau mà không lệnh nào bị hỏng.

Một phép tra cứu có thể được mô tả bằng năm dữ kiện: tên cần hỏi, loại record hoặc address family, server/nguồn, môi trường thực hiện và thời điểm. Nếu thiếu các dữ kiện ấy, câu “DNS trả sai IP” rất khó kiểm tra lại.

Bài học dùng Ubuntu làm môi trường thực hành. Các lệnh truy vấn không yêu cầu sửa Netplan, thay DNS server hệ thống, xóa cache hoặc restart mạng. Bạn chỉ cần một tên và một DNS server được phép kiểm tra; phần đọc output có thể làm hoàn toàn bằng dữ kiện giả định trong bài.

## Mục tiêu

Sau bài học, bạn có thể:

- Chọn `dig`, `host` hoặc `getent` theo câu hỏi cần trả lời.
- Truy vấn A, AAAA, CNAME, MX, NS, SOA, TXT và PTR có mục tiêu.
- Đọc header, status, flags, answer, authority và server trong output dig.
- Phân biệt NOERROR có dữ liệu, NOERROR không có loại dữ liệu, NXDOMAIN, SERVFAIL, REFUSED và timeout.
- Giữ riêng mã thoát của công cụ với ý nghĩa phản hồi DNS.
- Đối chiếu DNS trực tiếp với đường NSS gần ứng dụng.
- Kiểm tra khác biệt transport, cache, split DNS và tên ngắn mà không sửa cấu hình ngẫu nhiên.
- Viết một báo cáo có thể tái hiện phép tra cứu.

## 1. Chọn đúng công cụ trước khi tra cứu

| Công cụ | Câu hỏi phù hợp | Giới hạn chính |
|---|---|---|
| `dig` | Server DNS cụ thể trả gì cho tên và record type này? | Không mô phỏng đầy đủ chuỗi NSS hoặc mọi ứng dụng |
| `host` | Tra DNS nhanh với đầu ra dễ đọc; xem chi tiết khi cần | Cần chốt type/server để so sánh nhất quán |
| `getent` | Đường lookup qua NSS của tiến trình này trả gì? | Kết quả không nhất thiết từ DNS |
| Ứng dụng thực tế | Dịch vụ dùng tên ấy thành công không? | Có thể có cache, resolver, proxy và kết nối riêng |

### Ba đường đi giản lược

```text
dig / host
    -> DNS server đã chọn
    -> phản hồi DNS

getent
    -> NSS
    -> files / resolve / dns / nguồn khác theo chính sách
    -> kết quả của API

ứng dụng
    -> API hệ thống hoặc cơ chế riêng
    -> chọn địa chỉ
    -> kết nối và giao thức dịch vụ
```

Một kết quả DNS đúng không xác nhận route, listener, firewall hoặc TLS của dịch vụ. Ngược lại, `getent` trả một IP cục bộ không chứng minh DNS upstream có record đó.

### “Hỏi DNS” cần có server

Hai phép thử:

```bash
dig app.lab.example A
dig @192.0.2.53 app.lab.example A
```

không được coi là giống nhau trước khi biết lệnh thứ nhất thực sự dùng server nào.

Nếu resolver mặc định trỏ tới stub loopback, bạn đang hỏi một dịch vụ cục bộ. Nếu VPN cung cấp DNS nội bộ, truy vấn một server ngoài VPN có thể không thấy cùng namespace.

Đừng tự thay server hệ thống chỉ để tiện so sánh. Dùng tùy chọn server của công cụ để tạo một phép thử có phạm vi rõ.

### Luôn chốt record type khi so công cụ

Dig thường hỏi A nếu không nêu type. Host có thể thực hiện một tập truy vấn mặc định khác, tùy phiên bản. Vì vậy bài dùng `A`, `AAAA` hoặc `-t TYPE` tường minh.

Không so output tổng hợp mặc định của host với một truy vấn A rồi kết luận một công cụ làm mất dữ liệu IPv6 hoặc MX.

## 2. Chuẩn bị trên Ubuntu mà chưa thay cấu hình

### Kiểm tra công cụ hiện có

```bash
command -v dig
command -v host
command -v getent
```

Sau đó xem phiên bản/trợ giúp của công cụ có sẵn:

```bash
dig -v
host -V
getent --version
getent --help
```

Tên gói và tính năng có thể khác theo bản Ubuntu hoặc image tối giản. Nếu thiếu công cụ, ghi rõ và bổ sung theo quy trình quản lý gói của môi trường; không cần cài DNS server để dùng công cụ client.

Các ví dụ trong bài theo công cụ BIND cho dig/host và glibc cho getent. Nếu một hệ điều hành hoặc container cung cấp biến thể khác, dùng trợ giúp cục bộ trước khi áp dụng tùy chọn.

### Đọc resolver mặc định

```bash
ls -l /etc/resolv.conf
readlink -f /etc/resolv.conf
cat /etc/resolv.conf
```

Mục tiêu là biết đây là file thường hay symlink và server nào được trình bày cho các client đọc nó. Không sửa file trong bước này.

Nếu dùng systemd-resolved, có thể đọc thêm:

```bash
resolvectl status
```

Một file resolv.conf phẳng chưa chắc mô tả đủ DNS/domain theo từng link của VPN. Ghi giới hạn đó thay vì quy tất cả lookup về một nameserver duy nhất.

### Ghi môi trường và thời điểm

```bash
date --iso-8601=seconds
hostname
```

Đối với container, ghi tên/container context tương ứng. File hosts và resolver của container có thể khác host.

Ghi việc VPN có kết nối hay không nếu đó là điều kiện truy cập DNS nội bộ. Một kết quả lấy ngoài VPN không thay thế kết quả cần có trong VPN.

## 3. Bộ dữ kiện lab để luyện đọc

Đây là **bộ dữ kiện giả định**, không phải các record có sẵn trên Internet. Các địa chỉ documentation trong bảng không được dùng như một DNS thật nếu lab chưa được chuẩn bị.

| Thành phần | Dữ kiện giả định |
|---|---|
| DNS resolver lab | `192.0.2.53` |
| Resolver đối chiếu của cùng lab | `192.0.2.54` |
| Zone | `lab.example.` |
| `app.lab.example.` | A `192.0.2.40` và `192.0.2.41`; TTL ban đầu `300` |
| `app.lab.example.` | AAAA `2001:db8:120::40`; TTL ban đầu `300` |
| `www.lab.example.` | CNAME `app.lab.example.` |
| `v4-only.lab.example.` | A `192.0.2.60`, không có AAAA |
| `lab.example.` | MX priority `10` tới `mail.lab.example.` |
| `mail.lab.example.` | A `192.0.2.25` |
| SOA của zone | Serial minh họa `2026121501` |
| PTR cho `192.0.2.40` | `app.lab.example.` trong reverse zone của lab |
| `missing.lab.example.` | Không tồn tại trong view lab của ca |

Một số tình huống cuối bài sẽ cung cấp dữ kiện riêng; không cộng dồn chúng với bảng này nếu đề nói ca độc lập.

### Điều kiện để chạy lệnh thật

Nếu có lab được cấp:

1. Thay địa chỉ server bằng server thật của lab.
2. Thay tên bằng namespace và record đã được chuẩn bị.
3. Xác nhận được phép truy vấn server ấy.
4. Dùng dữ kiện thực tế để lập kỳ vọng.
5. Ghi kết quả khác mẫu một cách trung thực.

Nếu chỉ đọc bài, dùng output minh họa và bài tập mà không gửi truy vấn ra mạng. Không gửi tên nội bộ tới một DNS công cộng chỉ để có “server thứ hai”.

### Tên tuyệt đối giúp phép thử rõ hơn

Trong các truy vấn DNS tường minh, bài dùng dấu chấm cuối:

```text
app.lab.example.
```

Nó chỉ rõ tên tuyệt đối ở namespace DNS. Tên ngắn `app` có thể dẫn tới xử lý search domain khác, nên sẽ được xét thành ca riêng.

Không đưa nguyên URL như `https://app.lab.example:8443/api` vào chỗ QNAME. Tách hostname, port và path theo vai trò.


## 4. Dig: một truy vấn được diễn đạt tường minh

### Cú pháp thực hành

```bash
dig -r @192.0.2.53 app.lab.example. A
```

Trong ví dụ:

| Phần | Vai trò |
|---|---|
| `dig` | Công cụ client DNS |
| `-r` | Không nạp tùy chọn riêng từ file cấu hình dig của người dùng |
| `@192.0.2.53` | Server cần hỏi |
| `app.lab.example.` | Tên tuyệt đối cần tra |
| `A` | Loại record IPv4 |

Dùng địa chỉ số sau `@` giúp tránh một lookup phụ để tìm địa chỉ của chính server. Dig cho phép chỉ định server và kiểu record, đồng thời có các chế độ trình bày đầu ra. [Tài liệu dig của BIND](https://bind9.readthedocs.io/en/stable/manpages.html#dig-dns-lookup-utility).

### Hỏi IPv6 không đồng nghĩa gửi truy vấn qua IPv6

```bash
dig -r @192.0.2.53 app.lab.example. AAAA
```

Lệnh hỏi record IPv6 qua một DNS server có địa chỉ IPv4. Đây là việc bình thường: address family của **dữ liệu record** khác transport dùng tới DNS server.

Tùy chọn `-4`/`-6` của client điều khiển việc dùng IPv4/IPv6 cho transport. Không dùng `-6` như cách thay thế type AAAA.

Bảng tách hai chiều:

| Câu hỏi | Cách biểu đạt |
|---|---|
| Muốn địa chỉ IPv4 của tên | Type A |
| Muốn địa chỉ IPv6 của tên | Type AAAA |
| Muốn gửi DNS tới server bằng IPv4 | Transport IPv4, server phù hợp |
| Muốn gửi DNS tới server bằng IPv6 | Transport IPv6, server/đường IPv6 phù hợp |

Một record AAAA có thể tra được trong khi máy client không có đường IPv6 tới dịch vụ đích. Phép tra record không kiểm chứng kết nối đó.

### Tùy chọn giống chữ có thể khác nghĩa giữa công cụ

`dig -r` ở ví dụ tránh nạp cấu hình riêng của người dùng. Trong công cụ host, `-r` lại liên quan yêu cầu không recursion. Không chuyển nguyên mọi tùy chọn từ lệnh này sang lệnh kia.

Khi cần thay đổi một thuộc tính, đọc trợ giúp của đúng công cụ. Những chữ viết tắt không có một ý nghĩa chung cho mọi chương trình.

## 5. Đọc output dig từ trên xuống

Output minh họa đã rút gọn:

```text
;; ->>HEADER<<- opcode: QUERY, status: NOERROR, id: 12345
;; flags: qr rd ra; QUERY: 1, ANSWER: 2, AUTHORITY: 0, ADDITIONAL: 1

;; QUESTION SECTION:
;app.lab.example.              IN      A

;; ANSWER SECTION:
app.lab.example.       300     IN      A       192.0.2.40
app.lab.example.       300     IN      A       192.0.2.41

;; Query time: 3 msec
;; SERVER: 192.0.2.53#53(192.0.2.53) (UDP)
```

Đây là output tự tạo để giải thích, không phải kết quả chạy trên mạng của người học. Các dòng phụ và cách hiển thị có thể khác theo phiên bản.

### Header: đã nhận loại phản hồi nào?

`status: NOERROR` nghĩa là mã phản hồi không báo một lỗi DNS theo trường đó. Nó **không tự có nghĩa có record đúng loại trong answer**.

`id` là transaction ID phục vụ ghép câu hỏi/phản hồi ở giao thức, không phải ID của host hoặc serial của zone.

Các count nói số phần tử trong từng phần của thông điệp theo output. Chúng không đếm số server đã được hỏi trên toàn bộ chuỗi recursive resolution.

### Question: công cụ thực sự đã hỏi gì?

Đọc đủ:

```text
app.lab.example. IN A
```

Nếu đang tìm IPv6 mà question là A, bạn đang đọc nhầm phép thử. Nếu question có tên được search suffix khác, kỳ vọng ban đầu cũng cần điều chỉnh.

Khi chẩn đoán tên ngắn, question là một bằng chứng quan trọng hơn câu lệnh bạn nhớ đã chạy.

### Answer: đọc tên, TTL, class, type và RDATA

Một dòng:

```text
app.lab.example. 300 IN A 192.0.2.40
```

có thể phân tích:

| Trường | Giá trị trong ca |
|---|---|
| Owner name | `app.lab.example.` |
| TTL | `300` giây theo câu trả lời tại thời điểm đó |
| Class | `IN` |
| Type | `A` |
| Dữ liệu | `192.0.2.40` |

Phải nhìn type trước khi diễn giải cột cuối. Với MX, CNAME hoặc TXT, dữ liệu không có cùng nghĩa với một IP của A.

Hai record A là hai địa chỉ được trả trong ca. Nó không yêu cầu ứng dụng dùng cả hai đồng thời và không chứng minh cả hai endpoint khỏe.

### Authority không luôn là câu trả lời cuối

Phần authority có thể chứa thông tin zone, referral hoặc SOA trong một phản hồi không có dữ liệu. Đọc nó cùng status và answer.

Không thấy IP trong answer nhưng thấy NS ở authority chưa đủ để nói tên không tồn tại; có thể bạn đang nhận một referral từ server không thực hiện recursion cho yêu cầu đó.

### Additional có thể là dữ liệu phụ

Phần additional có thể chứa địa chỉ hỗ trợ hoặc metadata mở rộng như OPT. Một count lớn ở additional không có nghĩa công cụ đã tìm được nhiều IP cho QNAME.

Không lấy một IP trong additional rồi ghi là địa chỉ dịch vụ nếu chưa đọc owner name/type và quan hệ của nó với câu hỏi.

### SERVER: địa chỉ đang trả lời là bằng chứng bắt buộc

Dòng server giúp xác nhận bạn đã hỏi đúng endpoint DNS, port và transport được hiển thị. Nó không luôn nói server ấy là authoritative của zone.

Một stub cục bộ có thể là server trực tiếp của client, trong khi resolver đó dùng một upstream khác để hoàn thành yêu cầu.

### Query time không phải thời gian trang web

Giá trị query time đo trong phạm vi công cụ, không phải tổng thời gian phân giải của mọi ứng dụng và càng không phải thời gian HTTP/TLS.

Lần sau nhanh hơn có thể liên quan cache, đường truyền hoặc tải. Một lần đo đơn không đủ làm so sánh hiệu năng DNS tổng quát.

## 6. Flags: hiểu vừa đủ để không suy diễn

| Flag thường gặp | Cách đọc thận trọng |
|---|---|
| `qr` | Đây là thông điệp phản hồi |
| `rd` | Recursion được yêu cầu trong query/được phản ánh theo giao thức |
| `ra` | Server báo khả năng recursion |
| `aa` | Phản hồi được đánh dấu authoritative trong phạm vi giao thức |
| `tc` | Thông điệp bị cắt ngắn theo transport/kích thước |
| `ad` | Thông tin authenticated data theo cơ chế DNSSEC và resolver |
| `cd` | Checking disabled theo yêu cầu/cơ chế DNSSEC |

RD không chứng minh resolver đã thực sự đi hỏi mọi tầng của DNS; kết quả có thể đã có trong cache. RA không chứng minh client nào cũng được phép dùng recursion.

AA không phải dấu xác thực danh tính dịch vụ web. Không dùng nó thay cho DNSSEC hoặc TLS. Các trường nền tảng của thông điệp DNS được mô tả trong giao thức. [RFC 1035](https://www.rfc-editor.org/rfc/rfc1035.html).

### +dnssec không tự biến dig thành validator đầy đủ

Một truy vấn yêu cầu dữ liệu DNSSEC có thể nhận record chữ ký. Việc nhìn thấy RRSIG khác với việc đã tự xây và kiểm tra toàn bộ chuỗi tin cậy.

AD cần được diễn giải với resolver được tin cậy và đường tới nó, không đơn giản là một chữ bảo đảm mọi kết nối đích an toàn. [Cơ chế DNSSEC trong RFC 4035](https://www.rfc-editor.org/rfc/rfc4035.html).

Nếu mục tiêu bài chỉ là tra A/AAAA, không cần tắt DNSSEC hoặc đổi chính sách xác thực để có output ngắn hơn.

### Chỉ dùng non-recursive hoặc trace khi câu hỏi cần nó

`+norecurse` thay cách yêu cầu server xử lý; nó có thể phù hợp khi hỏi một authoritative server đã biết. `+trace` lần theo delegation bằng một chuỗi truy vấn riêng.

Trace không mô phỏng hoàn toàn đường resolver hệ thống, split DNS hoặc DNS nội bộ. Nó cũng không thay phép query thông thường khi môi trường chặn truy vấn trực tiếp ra các server Internet.

Không dùng trace làm bước bắt buộc cho mọi tên. Chỉ chọn khi có mục tiêu và phạm vi truy vấn phù hợp.


## 7. Truy vấn từng loại record có mục tiêu

### A và AAAA: tách hai câu hỏi địa chỉ

```bash
dig -r @192.0.2.53 app.lab.example. A
dig -r @192.0.2.53 app.lab.example. AAAA
```

Theo bộ dữ kiện lab, A trả hai IPv4 và AAAA trả một IPv6. Ghi cả ba địa chỉ với type tương ứng, không gộp thành “ba máy chủ DNS”.

Nếu ứng dụng chỉ cần IPv4, việc kiểm tra A là đúng phạm vi. Nếu dịch vụ được yêu cầu hỗ trợ dual stack, phải kiểm tra cả phân giải và kết nối của từng family.

### CNAME: đọc chuỗi alias

```bash
dig -r @192.0.2.53 www.lab.example. CNAME
dig -r @192.0.2.53 www.lab.example. A
```

Phản hồi CNAME theo fixture:

```text
www.lab.example. 300 IN CNAME app.lab.example.
```

Một truy vấn A qua recursive resolver có thể trả cả CNAME lẫn địa chỉ đích. Không kết luận record A có owner là www nếu dòng thực tế ghi owner app.

Ghi chuỗi:

```text
www.lab.example. -> app.lab.example. -> 192.0.2.40 / 192.0.2.41
```

Nếu chuỗi không kết thúc ở dữ liệu mong muốn, cần kiểm tra đích alias và phản hồi đầy đủ, không chỉ record đầu.

### MX: số priority không phải port

```bash
dig -r @192.0.2.53 lab.example. MX
```

Dữ liệu minh họa:

```text
lab.example. 300 IN MX 10 mail.lab.example.
```

`10` là preference của MX trong cơ chế mail, không phải TCP port. `mail.lab.example.` là tên mail exchanger, cần được phân giải địa chỉ trong những bước sử dụng thích hợp.

Có MX không chứng minh SMTP server đang nhận thư hoặc mọi chính sách mail đúng. Bài chỉ xác nhận dữ liệu lookup.

### NS và SOA: nhìn thông tin zone

```bash
dig -r @192.0.2.53 lab.example. NS
dig -r @192.0.2.53 lab.example. SOA
```

NS và SOA giúp tìm hiểu zone/authority. Khi đọc SOA, phân biệt serial với các giá trị timer khác.

Serial `2026121501` trong fixture nhìn giống ngày cộng số thứ tự, nhưng đó là cách đặt của ca. Không mặc định mọi zone dùng serial như một timestamp có thể diễn giải theo cùng quy ước.

Hai resolver có cùng serial quan sát được chưa đủ chứng minh mọi record của mọi view giống nhau; cần hỏi đúng record đang có sự cố.

### TXT: nội dung không mặc định là địa chỉ

```bash
dig -r @192.0.2.53 lab.example. TXT
```

TXT có thể có nhiều chuỗi hoặc record theo mục đích ứng dụng. Dấu ngoặc kép trong output là cách trình bày dữ liệu, không phải chỉ dẫn chạy nội dung ấy như một lệnh shell.

Đừng pipe dữ liệu DNS vào shell hoặc tự thực thi nội dung TXT. Trong bài, chỉ đọc và đối chiếu nội dung mong muốn của lab.

### PTR: tra ngược bằng -x

```bash
dig -r @192.0.2.53 -x 192.0.2.40
```

Công cụ tạo câu hỏi PTR ở namespace reverse phù hợp. Không cần tự viết đảo các octet khi dùng tùy chọn này.

Một A trỏ tới IP không tự tạo PTR. Tên PTR đúng cũng không tự xác nhận dịch vụ hoặc chứng chỉ ở IP.

Nếu yêu cầu cần đối chiếu forward/reverse, ghi hai phép kiểm tra riêng và so tên/IP trả về. Không giả định chúng tự đồng bộ.

### ANY không phải phép liệt kê toàn bộ dữ liệu

Không dùng `ANY` để chứng minh đã xem hết mọi loại record của một tên, và càng không coi nó là cách tải toàn bộ zone.

Server có thể trả kết quả tối thiểu hoặc chính sách khác cho ANY. Để kiểm tra A, AAAA, MX hoặc TXT, hỏi từng type cần thiết. [Cách xử lý truy vấn ANY trong RFC 8482](https://www.rfc-editor.org/rfc/rfc8482.html).

Không cần thử AXFR hoặc host list-zone để hoàn thành bài client lookup. Các phép đó thuộc yêu cầu khác và cần phạm vi quản trị phù hợp.

## 8. Phân loại kết quả trước khi đề xuất sửa

### NOERROR có answer mong muốn

Ví dụ status NOERROR và answer có A đúng theo fixture. Có thể kết luận server được hỏi đã trả record A tại thời điểm đó.

Chưa thể kết luận ứng dụng dùng cùng địa chỉ hoặc mọi endpoint đều hoạt động. Bước tiếp cần theo câu hỏi của sự cố, không tự sửa cấu hình.

### NOERROR nhưng không có loại record cần hỏi

Với `v4-only.lab.example.`, ca lab có A nhưng không có AAAA. Một phản hồi NOERROR không có AAAA có thể biểu đạt trường hợp thường gọi là NODATA, khi đã loại các trường hợp như referral.

NODATA là cách mô tả nội dung phản hồi; nó không phải một response code riêng giống NXDOMAIN. Đọc answer và authority cùng status trước khi kết luận. [Thuật ngữ DNS trong RFC 9499](https://www.rfc-editor.org/rfc/rfc9499.html).

Không viết “tên không tồn tại” chỉ vì truy vấn AAAA không có địa chỉ.

### NXDOMAIN

Đây là phản hồi về sự không tồn tại của tên trong phạm vi câu trả lời DNS, không chỉ thiếu một type cụ thể. Nếu có alias trong chuỗi, cần đọc tên nào được hỏi và đích nào liên quan tới kết quả cuối.

Kết luận phải gắn với server/view/time. Một tên nội bộ NXDOMAIN ở server ngoài mạng nội bộ không tự chứng minh hệ thống nội bộ cấu hình sai.

### SERVFAIL

Server không hoàn tất yêu cầu một cách thành công. Có thể liên quan upstream, delegation, xác thực hoặc lỗi xử lý; không thể chọn một nguyên nhân duy nhất chỉ từ response code.

Giữ output đầy đủ và các thông tin chẩn đoán bổ sung nếu server cung cấp. Nếu bạn quản trị resolver, đối chiếu log của đúng thời điểm; nếu không, chuyển bằng chứng cho chủ sở hữu thay vì đoán record nào phải xóa.

### REFUSED

Server trả lời nhưng từ chối xử lý yêu cầu theo chính sách/quyền. Đây khác việc hoàn toàn không liên lạc được.

Đối chiếu server đúng vai trò, phạm vi client và quyền recursion/zone. Không tắt ACL hoặc mở recursion cho toàn mạng chỉ để một phép query qua được.

### Timeout hoặc không có phản hồi

Một timeout không phải NXDOMAIN. Nó không có câu trả lời DNS để khẳng định tên tồn tại hay không.

Hướng kiểm tra gồm:

- Đúng server/port chưa.
- Client có route tới server không.
- Transport UDP/TCP phù hợp có được phép không.
- Server có chạy/nghe và có phản hồi cho client đó không.
- VPN hoặc chính sách upstream có ảnh hưởng không.

Không dùng ping server thành công làm bằng chứng UDP/TCP DNS chắc chắn hoạt động. ICMP và DNS là các phép trao đổi khác nhau.

### Bảng đọc nhanh

| Quan sát | Kết luận trong phạm vi lookup | Chưa đủ để nói |
|---|---|---|
| NOERROR + A mong muốn | Đã nhận dữ liệu A từ server đó | Dịch vụ hoạt động |
| NOERROR, không AAAA, phản hồi NODATA | Không có AAAA trong kết quả phù hợp | Tên hoàn toàn không tồn tại |
| NXDOMAIN | Phản hồi báo tên không tồn tại trong phạm vi đó | Mọi DNS view trên thế giới đều giống |
| SERVFAIL | Server không hoàn tất yêu cầu | Một nguyên nhân cụ thể đã được xác định |
| REFUSED | Server từ chối yêu cầu | Server không reachable |
| Timeout | Chưa nhận phản hồi trong phép thử | Record không tồn tại |
| Answer đúng nhưng app lỗi | Lookup đó đạt dữ liệu | Mọi lớp kết nối đã đúng |

## 9. Mã thoát lệnh và response code là hai lớp

Dig có thể hoàn thành với mã `0` khi đã nhận phản hồi DNS, kể cả NXDOMAIN. Vì vậy một script chỉ nhìn shell exit status sẽ không trả lời đủ câu “có record đúng hay không?”.

Ví dụ Bash giữ trạng thái ngay sau lệnh:

```bash
if dig -r @192.0.2.53 missing.lab.example. A
then
  DNS_TOOL_RC=0
else
  DNS_TOOL_RC=$?
fi

printf 'dig exit=%s\n' "$DNS_TOOL_RC"
```

Đọc thêm status và answer trong output. Không thêm `|| true` rồi báo PASS chỉ vì lệnh tổng có mã `0`.

### Mỗi công cụ có quy ước riêng

Getent có mã hoàn thành và mã không tìm được key theo giao diện của nó. Host cũng có hành vi kết thúc cần đọc theo phiên bản.

Không tái sử dụng một bảng mã của dig cho mọi công cụ. Báo cáo nên chứa cả output ngữ nghĩa và mã thoát, thay vì chỉ một số.

### Lỗi thu thập bằng pipeline

```bash
dig -r @192.0.2.53 app.lab.example. A | tee dns-query.log
printf '%s\n' "$?"
```

Trong một shell/pipeline theo mặc định thông thường, số vừa đọc có thể là trạng thái của `tee`. Việc log được ghi không chứng minh dig hoặc dữ liệu truy vấn đã đạt yêu cầu.

Nếu cần bằng chứng đơn giản, chuyển hướng output vào file có quyền phù hợp và giữ mã ngay trong cấu trúc if. Nếu dùng pipefail hoặc trạng thái từng phần tử, phải hiểu đúng shell đang chạy.


## 10. Host: tra cứu nhanh nhưng vẫn chốt type và server

### Cú pháp khác dig

```bash
host -t A app.lab.example. 192.0.2.53
```

Server nằm sau tên, không dùng tiền tố `@` như mẫu dig.

Theo dữ kiện lab, kết quả có thể chứa hai dòng dạng:

```text
app.lab.example has address 192.0.2.40
app.lab.example has address 192.0.2.41
```

Đây là dạng minh họa ngắn. Đọc mọi dòng liên quan thay vì dừng ở địa chỉ đầu tiên.

### Chuyển type có chủ đích

```bash
host -t AAAA app.lab.example. 192.0.2.53
host -t CNAME www.lab.example. 192.0.2.53
host -t MX lab.example. 192.0.2.53
host -t NS lab.example. 192.0.2.53
host -t SOA lab.example. 192.0.2.53
host -t TXT lab.example. 192.0.2.53
```

Tra ngược địa chỉ:

```bash
host 192.0.2.40 192.0.2.53
```

Các phép này cho cùng nhóm câu hỏi dữ liệu như dig nhưng trình bày gọn hơn. Công cụ host được mô tả trong tài liệu BIND. [Tài liệu host](https://bind9.readthedocs.io/en/stable/manpages.html#host-dns-lookup-utility).

### Muốn xem chi tiết, dùng verbose đúng nghĩa

```bash
host -v -t A app.lab.example. 192.0.2.53
```

Không dùng `host -a` chỉ vì nghĩ chữ a là “hiện thêm chi tiết”. Tùy chọn đó còn thay đổi câu hỏi sang ANY trong cách dùng thông thường của BIND host, nên bạn có thể đang so hai truy vấn khác nhau.

Nếu mục tiêu là xem A rõ hơn, giữ `-t A` và thêm verbose. So sánh phải giữ nguyên tên, type và server.

### Giới hạn thời gian khi kiểm tra một server chậm

Một mẫu lab:

```bash
host -W 2 -R 1 -t A app.lab.example. 192.0.2.53
```

Dùng tùy chọn theo trợ giúp phiên bản. Một timeout ngắn giúp tránh chờ quá lâu trong một phép thử cụ thể, nhưng không đủ làm cam kết chất lượng của server dưới mọi tải.

Nếu truy vấn nhiều type hoặc nhiều đích, tổng thời gian có thể gồm nhiều lần trao đổi. Không coi một tham số chờ là giới hạn tuyệt đối cho toàn bộ mọi hoạt động.

### Không dùng default output làm hợp đồng tự động hóa

Output dễ đọc cho con người có thể chứa dòng về alias, server hoặc lỗi từng loại truy vấn. Script chặt chẽ cần chốt kiểu dữ liệu, kiểm tra lỗi và tránh giả định “dòng cuối luôn là IP”.

Với công việc quản trị thường ngày, host phù hợp cho tra cứu nhanh. Khi cần xem section, flags và phân loại phản hồi chi tiết, quay về dig đầy đủ thay vì cố suy diễn từ một câu rút gọn.

## 11. Getent: kiểm tra phân giải qua hệ thống

### Getent không chỉ là một DNS client khác

```bash
getent ahosts app.lab.example
```

Getent sử dụng các database NSS của glibc. Các nguồn cho database hosts được điều khiển bởi `/etc/nsswitch.conf`, có thể gồm files, resolve, dns và module khác. [Tài liệu nsswitch.conf](https://man7.org/linux/man-pages/man5/nsswitch.conf.5.html).

Đọc chính sách và dữ liệu liên quan:

```bash
grep -n '^[[:space:]]*hosts:' /etc/nsswitch.conf
grep -nF 'app.lab.example' /etc/hosts
```

Grep chỉ tìm văn bản; một khớp ở comment hoặc token khác chưa phải mục ánh xạ hiệu lực. Đọc dòng thực tế.

### ahosts và hosts không phải cùng giao diện

| Database/biến thể | Mục đích thực hành |
|---|---|
| `ahosts` | Xem kết quả qua getaddrinfo với family không chốt như biến thể v4 |
| `ahostsv4` | Đối chiếu kết quả theo family IPv4 của công cụ |
| `ahostsv6` | Đối chiếu theo family IPv6 và các cờ mà công cụ dùng |
| `hosts` | Tra host theo giao diện host database tương ứng |

Các biến thể có thể có tập địa chỉ hoặc cách hiển thị khác nhau. Đặc biệt ahostsv6 có thể liên quan IPv4-mapped theo cờ API; đừng dùng nó như một bản sao tuyệt đối của truy vấn DNS AAAA.

Tài liệu getent nêu API và address family dùng cho từng database. [Tài liệu getent](https://man7.org/linux/man-pages/man1/getent.1.html).

### Đọc các dòng STREAM, DGRAM, RAW

Ví dụ:

```text
192.0.2.40 STREAM app.lab.example
192.0.2.40 DGRAM
192.0.2.40 RAW
```

Cùng một địa chỉ có thể được liệt kê cho nhiều kiểu socket. Không đếm chúng thành ba record A hoặc ba DNS server.

Để ghi báo cáo, giữ output thô và mô tả tập địa chỉ liên quan cùng đường lookup. Không xóa ngữ cảnh socket/family rồi suy luận ngược về nội dung zone.

### Ép một nguồn để cô lập, khi getent hỗ trợ

```bash
getent -s files hosts app.lab.example
getent -s dns hosts app.lab.example
```

Đây là phép thử cố tình thay chọn nguồn cho công cụ. Nó không đại diện nguyên dòng NSS bình thường.

Nếu `-s files` thấy một IP cũ, bạn đã có manh mối cục bộ. Nếu `-s dns` có kết quả, vẫn cần biết resolver/server bên dưới; DNS đó có thể đi tới stub cục bộ.

Không dùng một phép ép nguồn để khẳng định ứng dụng bình thường chắc chắn đi cùng đường.

### Tra địa chỉ ngược qua hệ thống

```bash
getent hosts 192.0.2.40
```

Kết quả có thể đến từ hosts hoặc nguồn NSS khác. So với `dig -x` phải giữ rõ hai nguồn, không mặc định getent ngược là PTR trực tiếp từ DNS server lab.

### Kết quả gần ứng dụng nhưng không mô phỏng mọi ứng dụng

Nhiều ứng dụng dùng API glibc nên getent hữu ích để kiểm tra đường hệ thống. Nhưng một trình duyệt/runtime có thể dùng cache, resolver hoặc proxy riêng.

Nếu getent và DNS đồng ý mà ứng dụng vẫn khác, hãy kiểm tra môi trường và chính sách của ứng dụng. Không chỉnh NSS toàn hệ thống chỉ để khớp một giả thuyết về một chương trình.

## 12. Đối chiếu ba công cụ mà không đổi câu hỏi giữa chừng

Một bộ so sánh có kiểm soát:

```bash
dig -r @192.0.2.53 app.lab.example. A
host -t A app.lab.example. 192.0.2.53
getent ahostsv4 app.lab.example
```

Hai lệnh đầu cùng hỏi DNS server/type tường minh. Lệnh cuối hỏi đường NSS IPv4 của hệ thống; nó được đưa vào để so **lớp khác**, không phải để yêu cầu byte output giống nhau.

### Trường hợp DNS trả .50 nhưng getent trả .40

Dữ kiện độc lập:

```text
DNS server: app.lab.example. A = 192.0.2.50
/etc/hosts: 192.0.2.40 app.lab.example
NSS: files ưu tiên cho lookup IPv4 đang xét
```

Nếu getent trả .40, nguyên nhân có thể là override cục bộ phù hợp chính sách. Không sửa DNS upstream để làm nó giống một mục hosts cũ.

Xác nhận bằng files riêng, dòng NSS và cùng chuỗi tên. Sau đó xử lý đúng nguồn nếu mục cục bộ là ngoài ý định.

### Trường hợp dig mặc định khác dig @server

Đọc dòng SERVER của lệnh mặc định. Nó có thể dùng stub/VPN/server khác. Không gọi sự khác nhau là “dig cache sai” trước khi thấy cùng endpoint.

Một resolver cục bộ như systemd-resolved có cache và dữ liệu cục bộ, gồm hosts theo cấu hình. Vì vậy một truy vấn DNS tới stub có thể phản ánh hosts dù bản thân dig không thực hiện chuỗi NSS để tìm QNAME. [Tài liệu systemd-resolved](https://www.freedesktop.org/software/systemd/man/latest/systemd-resolved.service.html).

### Trường hợp chỉ tên ngắn khác

`app` có thể được xử lý với search domain hoặc cơ chế khác. Khi kiểm tra DNS cụ thể, dùng FQDN tuyệt đối như trong ví dụ.

Không mặc định dig, host, NSS và resolved có cùng default search behavior. Đọc question/output và tùy chọn của đúng đường lookup trước khi so.

### Trường hợp host và dig đều đúng nhưng app vẫn lỗi

Chuyển sang câu hỏi tiếp theo:

- Ứng dụng dùng môi trường host hay container nào?
- Có cache hoặc kết nối cũ không?
- Có dùng DoH, proxy hoặc resolver riêng không?
- Nó chọn IPv4 hay IPv6?
- Route, cổng dịch vụ và TLS có đạt không?

DNS lookup chỉ là một bước. Đừng lặp truy vấn vô hạn khi bằng chứng cho thấy lỗi nằm ở bước kết nối.


## 13. Kiểm tra transport và thời gian mà không sửa mạng

### Giới hạn một lần thử

Khi một DNS server phản hồi chậm trong lab:

```bash
dig -r @192.0.2.53 app.lab.example. A +time=2 +tries=1
```

Đây là tham số cho phép thử, không phải thay đổi DNS hệ thống. Mục tiêu là thu thập một kết quả có thời gian chờ phù hợp, không chứng minh server luôn đáp ứng trong giới hạn đó.

Một thất bại đơn cần được ghi với thời điểm, đường mạng và lỗi. Không tăng retry vô hạn để che một đường không có phản hồi.

### So truy vấn TCP với đường thông thường

```bash
dig -r @192.0.2.53 app.lab.example. A
dig -r @192.0.2.53 app.lab.example. A +tcp
```

Hoặc với host:

```bash
host -T -t A app.lab.example. 192.0.2.53
```

Giữ cùng tên/type/server. Lệnh thông thường có thể dùng các cơ chế retry hoặc chuyển transport khi cần; phải đọc transport được dùng trong output thay vì mặc định toàn bộ lần chạy chỉ có UDP.

DNS không chỉ dùng UDP. TCP là một phần của hoạt động DNS theo chuẩn, không chỉ dành cho zone transfer. [Yêu cầu transport DNS trong RFC 7766](https://www.rfc-editor.org/rfc/rfc7766.html).

### Hai đường khác kết quả không tự chỉ ra một rule firewall cụ thể

Nếu TCP nhận phản hồi còn lần thử thông thường timeout, có một khác biệt cần điều tra về transport, đường mạng, server hoặc kích thước/cơ chế phản hồi.

Nhưng chỉ hai lệnh chưa đủ xác định chính xác firewall rule, MTU hay thành phần nào làm mất gói. Giữ kết luận ở mức bằng chứng, rồi kiểm tra có mục tiêu.

Không mở toàn bộ port hoặc tắt firewall để chữa một giả thuyết chưa được xác nhận.

### Server reachable bằng ping chưa đủ

Ping có thể thành công trong khi DNS bị từ chối hoặc không được phục vụ. Ngược lại, server có thể trả DNS nhưng không trả ICMP.

Dùng đúng giao thức cần kiểm tra. Route tới server là điều kiện cần trong nhiều ca, nhưng không thay kết quả query.

## 14. Cache, TTL và hai resolver khác nhau

### TTL quan sát được là dữ liệu theo lần trả lời

Một resolver cache có thể trả TTL còn lại thấp hơn TTL ban đầu trong fixture. Một lần query lại sau đó có thể thấy giá trị khác do cache được nạp lại hoặc đường xử lý khác.

Không dùng “TTL không đúng 300” làm bằng chứng zone sai nếu đang hỏi cache và chưa xét thời điểm.

TTL không phải thời gian phản hồi và không đảm bảo một ứng dụng sẽ tra lại tên đúng lúc đó. Ứng dụng có thể giữ kết nối sẵn hoặc có chính sách cache riêng.

### Câu trả lời âm cũng có thể được cache

Không có dữ liệu cũng là một loại kết quả có cơ chế cache. NXDOMAIN hoặc phản hồi không có record có thể tiếp tục được một resolver trả trong một khoảng thời gian thích hợp.

Khi một record vừa được tạo, cần phân biệt nguồn authoritative và cache đang được hỏi. Xóa cache ở máy khách không tự xóa cache upstream. [Cơ chế negative caching trong RFC 2308](https://www.rfc-editor.org/rfc/rfc2308.html).

Không flush mọi cache trước khi ghi bằng chứng. Trước hết chụp response code, answer/authority, server và thời điểm để biết lớp nào đang khác.

### Hai resolver có thể khác vì lý do hợp lệ

Trong lab, chỉ so `192.0.2.53` với `192.0.2.54` nếu chúng thực sự thuộc phạm vi được phép và bạn biết vai trò:

```bash
dig -r @192.0.2.53 app.lab.example. A
dig -r @192.0.2.54 app.lab.example. A
```

Khác biệt cần được giải thích bằng các yếu tố như cache, forwarder, view, routing DNS hoặc cập nhật zone. Không suy ra server thứ hai “tốt hơn” chỉ vì địa chỉ nhìn giống inventory bạn nhớ.

Muốn kết luận dữ liệu mới/cũ, cần nguồn có thẩm quyền và mốc thay đổi rõ. Nếu không có, ghi hai quan sát và chuyển câu hỏi cho chủ sở hữu zone/resolver.

### SOA hỗ trợ truy vết nhưng không thay mọi phép so

Hỏi SOA có thể cung cấp serial quan sát được. Tuy nhiên, một phép SOA qua cache vẫn là kết quả ở resolver đó, và các view khác nhau có thể có dữ liệu riêng.

Không dùng cùng serial để bỏ qua record đang sai, cũng không dùng khác serial để tự sửa một secondary mà chưa hiểu vai trò.

### Đo hiệu năng cần một bài toán khác

Một vài query time không đủ xếp hạng DNS resolver. Cache nóng/lạnh, tên được hỏi, tải, mạng và chính sách đều ảnh hưởng.

Bài này dùng query time để mô tả một phép chẩn đoán, không đề xuất đổi DNS của tổ chức theo một cuộc đo nhỏ.

## 15. Quy trình thực hành chỉ đọc

### Bước 1: Chọn một mục tiêu được cấp

Ghi:

| Mục | Giá trị thực |
|---|---|
| Máy/VM/container | |
| Thời điểm | |
| Tên đầu vào | |
| Type cần kiểm tra | |
| DNS server cụ thể | |
| Kết quả mong muốn và nguồn xác nhận | |
| VPN/link liên quan | |

Không cần một record công cộng cụ thể luôn trả cùng IP. Với mục tiêu học tập, fixture của bài đủ để luyện đọc; với lệnh thực, dùng dữ kiện của lab.

### Bước 2: Chụp cấu hình liên quan

```bash
date --iso-8601=seconds
hostname
ls -l /etc/resolv.conf
cat /etc/resolv.conf
grep -n '^[[:space:]]*hosts:' /etc/nsswitch.conf
```

Nếu được phép, đọc mục hosts liên quan. Chỉ chia sẻ phần cấu hình cần thiết; tên mạng nội bộ và TXT có thể chứa thông tin không nên đưa lên kênh công khai.

Không sửa resolver hoặc hosts trong bài thực hành này.

### Bước 3: Dig đầy đủ trước

```bash
dig -r @192.0.2.53 app.lab.example. A
```

Thay server/tên theo lab thật. Ghi question, status, flags cần thiết, answer, authority, server và transport.

Chưa rút gọn bằng `+short`. Nếu kết quả không như mong muốn, phân loại phản hồi trước khi chọn bước tiếp.

### Bước 4: Host cùng câu hỏi

```bash
host -t A app.lab.example. 192.0.2.53
```

Mục tiêu là đọc một cách trình bày ngắn của cùng query. Nếu khác dig, thêm verbose và xác nhận hai câu hỏi/server thực sự giống nhau.

Đừng so một lần ngoài VPN với một lần trong VPN mà không ghi điều kiện đã thay đổi.

### Bước 5: Đối chiếu đường hệ thống bằng getent

```bash
getent ahostsv4 app.lab.example
```

Đây là bước so lớp NSS. Nếu khác DNS trực tiếp, đọc files, module/action, resolver mặc định và môi trường ứng dụng.

Không coi getent là sai chỉ vì nó khác server bạn cố tình chọn bằng `@`.

### Bước 6: Thêm type theo yêu cầu

Với fixture, thử lần lượt:

```bash
dig -r @192.0.2.53 app.lab.example. AAAA
dig -r @192.0.2.53 www.lab.example. CNAME
dig -r @192.0.2.53 lab.example. MX
dig -r @192.0.2.53 lab.example. SOA
dig -r @192.0.2.53 -x 192.0.2.40
```

Không cần hỏi mọi type cho mọi tên. Mỗi query phải có một kỳ vọng hoặc câu hỏi.

### Bước 7: Luyện phản hồi không có dữ liệu

Trong lab đã được chuẩn bị theo fixture:

```bash
dig -r @192.0.2.53 v4-only.lab.example. AAAA
dig -r @192.0.2.53 missing.lab.example. A
```

Phân biệt NODATA và NXDOMAIN từ phản hồi thực. Nếu lab dùng chính sách trả khác, ghi đúng thực tế và không ép kết quả phải giống bảng giả định.

Không tạo tải lớn bằng cách sinh hàng nghìn tên ngẫu nhiên để kiểm tra lỗi. Một số query có mục tiêu đã đủ cho bài.

### Bước 8: Viết kết luận có giới hạn

Mẫu:

> Tại thời điểm T, dig và host cùng hỏi A của app.lab.example. tới DNS S và nhận hai IPv4 X/Y. Getent trên môi trường H trả tập Z theo đường NSS. Chưa kiểm tra kết nối tới các địa chỉ hoặc resolver riêng của ứng dụng.

Nếu có khác biệt, thêm nguồn đã xác nhận và điểm chưa biết. Không biến việc một phép query thành công thành câu “toàn bộ DNS và mạng đều tốt”.

## 16. Bảng chẩn đoán theo triệu chứng

| Triệu chứng | Phép thử tiếp phù hợp | Điều tránh kết luận vội |
|---|---|---|
| Dig default khác dig explicit | Xem SERVER, resolver/link/VPN | Dig tự chọn sai cache |
| Dig và host khác | Chốt QNAME/type/server, xem verbose | Một công cụ chắc chắn sai |
| DNS đúng, getent cũ | Files riêng, NSS và môi trường | Zone cần sửa giống hosts |
| Getent đúng, app khác | Cache/proxy/resolver và family app chọn | NSS toàn hệ thống hỏng |
| AAAA không có, A có | Đọc NOERROR/NODATA và yêu cầu dual stack | Tên không tồn tại |
| SERVFAIL | Giữ output/log theo server/time | Chắc chắn record bị xóa |
| REFUSED | Server role và chính sách client | Server không reachable |
| Timeout | Route, server/port, transport | NXDOMAIN |
| Chỉ reverse sai | PTR/reverse zone riêng | Sửa A sẽ tự sửa PTR |
| Chỉ tên ngắn sai | Search domain và tên thực được hỏi | Mọi FQDN đều sai |
| Có IP nhưng dịch vụ timeout | Kết nối/route/firewall/listener | Tiếp tục sửa DNS vô hạn |

Một tiến trình chẩn đoán tốt thu hẹp được lớp lỗi sau mỗi phép thử. Chạy nhiều lệnh khác nhau mà đổi đồng thời tên, server, family và thời điểm có thể tạo thêm dữ liệu nhưng giảm khả năng so sánh.


## 17. Bài tập đọc kết quả

Các tình huống độc lập; không cộng dồn dữ kiện và không chạy những lệnh minh họa lên một server không thuộc lab của bạn.

### Ca A: NOERROR nhưng không có AAAA

Dữ kiện rút gọn:

```text
Question: v4-only.lab.example. IN AAAA
Status: NOERROR
Answer: không có AAAA hoặc chuỗi CNAME
Authority: SOA của lab.example.
Server: resolver lab đúng view
Thông tin lab xác nhận đây không phải referral.
```

**Yêu cầu:** Phân loại phản hồi. Có được kết luận tên hoàn toàn không tồn tại không? Cần hỏi gì nếu muốn kiểm tra IPv4?

### Ca B: NXDOMAIN và mã thoát 0

Một dig nhận phản hồi:

```text
Question: missing.lab.example. IN A
Status: NXDOMAIN
Answer: không có địa chỉ
Shell exit: 0
```

**Yêu cầu:** Vì sao exit 0 không có nghĩa đã tìm thấy A? Báo cáo cần giữ những thông tin nào?

### Ca C: Timeout không phải tên không tồn tại

Dữ kiện:

```text
Đúng server được chỉ định bằng địa chỉ số.
Không nhận phản hồi trong phép thử.
Không có DNS response code từ server.
Ping tới server có trả lời.
```

**Yêu cầu:** Có đủ kết luận record không tồn tại hoặc DNS chắc chắn hoạt động không? Nêu nhánh kiểm tra tiếp phù hợp.

### Ca D: Host và dig đang hỏi hai thứ khác nhau

Một người so:

```bash
dig -r @192.0.2.53 app.lab.example. A
host -a app.lab.example. 192.0.2.53
```

Output khác nhau và người đó kết luận host làm mất record A.

**Yêu cầu:** Chỉ ra yếu tố cần chốt lại. Viết lệnh host để so cùng câu hỏi A, rồi một lệnh muốn xem verbose mà vẫn giữ type.

### Ca E: Truy vấn AAAA qua IPv4

Lệnh trong lab:

```bash
dig -r -4 @192.0.2.53 app.lab.example. AAAA
```

Kết quả trả `2001:db8:120::40`.

**Yêu cầu:** Có mâu thuẫn vì dùng -4 mà thấy IPv6 không? Kết quả đã kiểm tra được kết nối IPv6 tới dịch vụ chưa?

### Ca F: DNS và NSS khác IP

Dữ kiện:

```text
Dig explicit server: A app.lab.example. = 192.0.2.50
Host cùng server/type: 192.0.2.50
Files riêng trên client: app.lab.example -> 192.0.2.40
NSS ưu tiên files cho lookup IPv4 đang xét.
Getent ahostsv4: 192.0.2.40
```

**Yêu cầu:** Giải thích khác biệt và nguồn cần xử lý nếu override cục bộ đã hết hạn. Có cần đổi record DNS thành .40 không?

### Ca G: Ba dòng getent

Output:

```text
192.0.2.40 STREAM app.lab.example
192.0.2.40 DGRAM
192.0.2.40 RAW
```

**Yêu cầu:** Có thể suy ra ba DNS record hoặc ba DNS server không? Nêu một cách xác minh dữ liệu A của DNS server cụ thể.

### Ca H: CNAME và địa chỉ đích

Answer của một query A:

```text
www.lab.example. 300 IN CNAME app.lab.example.
app.lab.example. 300 IN A 192.0.2.40
```

**Yêu cầu:** Owner của record A là tên nào? Có thể nói tất cả dòng đều là record A của www không? Cần ghi chuỗi như thế nào?

### Ca I: Forward có nhưng reverse không có

DNS trả:

```text
app.lab.example. A = 192.0.2.40
PTR cho 192.0.2.40 không có trong reverse zone của ca.
```

**Yêu cầu:** Sự khác biệt có tự chứng minh A sai không? Nếu yêu cầu nghiệp vụ cần reverse, nguồn nào cần được quản lý?

### Ca J: Answer đầy đủ nhưng trang web vẫn chậm

Dig tới đúng resolver trả A dự kiến, query time nhỏ. Trình duyệt mất nhiều giây mới mở được trang. Chưa đo kết nối, TLS, proxy hoặc phản hồi HTTP.

**Yêu cầu:** Có đủ kết luận toàn bộ sự cố do DNS hay DNS chắc chắn không liên quan mọi lần truy cập không? Bước tiếp nên tách những thành phần nào?

### Ca K: Hai server cho hai view

Một tên nội bộ trả địa chỉ riêng khi hỏi DNS VPN, nhưng NXDOMAIN khi hỏi một server không phục vụ namespace nội bộ. Cả hai query có type A và FQDN như nhau.

**Yêu cầu:** Có thể xếp một server là hỏng chỉ từ kết quả này không? Cần ghi yếu tố nào để giải thích?

### Ca L: ANY trả ít dữ liệu

Fixture có nhiều record của zone/name, nhưng một truy vấn ANY chỉ trả kết quả tối thiểu theo chính sách server.

**Yêu cầu:** Có thể kết luận các record còn lại đã bị xóa không? Muốn kiểm tra A, AAAA và TXT thì đặt câu hỏi thế nào?

## 18. Tự đối chiếu lời giải

### Lời giải ca A

Dữ kiện phù hợp với NOERROR không có loại AAAA, thường gọi NODATA. Không kết luận tên hoàn toàn không tồn tại.

Để xem IPv4, hỏi A của cùng FQDN và server/view. Không thay cả server lẫn type rồi dùng kết quả mới để khẳng định phản hồi cũ sai.

### Lời giải ca B

Dig đã nhận một phản hồi DNS và hoàn thành theo quy ước của công cụ. Response code NXDOMAIN mới diễn đạt ý nghĩa không tồn tại của tên trong ca, không có A được trả.

Giữ QNAME, QTYPE, server, thời điểm, status, answer/authority cần thiết và mã thoát. Một số nguyên 0 đứng riêng không đủ làm báo cáo có record.

### Lời giải ca C

Chưa có response DNS để kết luận record tồn tại hay không. Ping chỉ chứng minh phép trao đổi ICMP tương ứng thành công, không chứng minh UDP/TCP DNS.

Kiểm tra đúng port, transport, đường/VPN, chính sách và trạng thái server. Không gắn nhãn NXDOMAIN cho timeout.

### Lời giải ca D

Tùy chọn -a của host không chỉ thay độ chi tiết; câu hỏi có thể là ANY. Hai lệnh chưa phải cùng QTYPE.

So A:

```bash
host -t A app.lab.example. 192.0.2.53
```

Xem chi tiết giữ A:

```bash
host -v -t A app.lab.example. 192.0.2.53
```

Sau đó vẫn đối chiếu tên, server và thời điểm.

### Lời giải ca E

Không mâu thuẫn. -4 nói transport tới DNS server, AAAA nói loại dữ liệu được hỏi.

Lookup đã nhận một IPv6 trong record. Nó chưa thử route, listener hoặc ứng dụng qua IPv6 tới địa chỉ ấy.

### Lời giải ca F

Đường NSS đang nhận override từ files theo dữ kiện ca, trong khi hai client DNS hỏi server và nhận .50.

Nếu mục cục bộ hết hạn, cần sửa/gỡ đúng ánh xạ hosts theo quyền và yêu cầu. Không đổi zone thành .40 chỉ để nó giống override cũ.

### Lời giải ca G

Ba dòng có thể là một địa chỉ được trình bày cho ba kiểu socket. Không suy ra số record hoặc số server.

Có thể hỏi trực tiếp:

```bash
dig -r @192.0.2.53 app.lab.example. A
```

rồi đọc answer đúng type. Đây là phép kiểm tra DNS riêng, không thay cách giải thích output getent.

### Lời giải ca H

Record A có owner `app.lab.example.`. Dòng đầu là CNAME của `www.lab.example.`, không phải A.

Ghi chuỗi `www.lab.example. -> app.lab.example. -> 192.0.2.40`. Nếu báo cáo địa chỉ cho tên ban đầu, giải thích đã theo alias thay vì đổi owner của record trong lời mô tả.

### Lời giải ca I

A không tự tạo PTR, nên thiếu reverse chưa tự chứng minh A sai. Đây là hai dữ kiện ở hai vùng quản lý tương ứng.

Nếu yêu cầu cần reverse, phối hợp chủ sở hữu reverse zone/IP để tạo và kiểm tra PTR phù hợp, rồi đối chiếu forward/reverse theo tiêu chí. Không chỉ sửa A rồi chờ PTR tự xuất hiện.

### Lời giải ca J

Một query nhanh chỉ nói về phép thử đó. Chưa đủ quy toàn bộ độ trễ cho DNS, cũng chưa đủ miễn trừ mọi đường resolver/cache khác mà trình duyệt có thể dùng.

Tách thời gian phân giải của ứng dụng, chọn địa chỉ/family, thiết lập kết nối, TLS/proxy và phản hồi HTTP. Dùng bằng chứng của đúng phiên truy cập.

### Lời giải ca K

Chưa thể gọi server hỏng. Namespace/view khác nhau có thể là chủ đích của split DNS.

Ghi vai trò server, trạng thái VPN, domain định tuyến và nguồn được yêu cầu cho tên nội bộ. Không thay resolver nội bộ bằng một server khác chỉ vì nó trả nhanh một NXDOMAIN.

### Lời giải ca L

Không. ANY không phải bản liệt kê đáng tin cậy mọi record. Kết quả tối thiểu không chứng minh dữ liệu khác đã mất.

Hỏi từng type cần kiểm tra ở cùng server/name và đọc output đầy đủ. Nếu record thuộc các owner khác nhau, chốt đúng owner cho từng query.

## 19. Mẫu báo cáo có thể tái hiện

```text
Máy/VM/container:
Thời điểm:
Phiên bản dig/host/getent:
VPN/link và môi trường liên quan:

Câu hỏi:
- Tên đầu vào:
- Tên tuyệt đối/QNAME thực tế:
- Record type hoặc address family:
- Kết quả mong muốn:
- Nguồn xác nhận kỳ vọng:

DNS trực tiếp:
- Lệnh dig:
- Server/port/transport:
- Response code:
- Flags có ý nghĩa:
- Answer:
- Authority/referral/SOA nếu liên quan:
- TTL quan sát:
- Query time:
- Shell exit status:

Đối chiếu:
- Lệnh host và output:
- Lệnh getent và output:
- Dòng NSS:
- Mục hosts liên quan:
- Resolver mặc định/stub:
- Các yếu tố khác nhau giữa phép thử:

Kết luận:
- Dữ liệu đã được xác nhận:
- Khác biệt đã giải thích:
- Giả thuyết chưa xác nhận:
- Phép kiểm tra tiếp theo:
- Đã kiểm tra kết nối/dịch vụ hay chưa:
```

Một báo cáo tốt nói chính xác “server S trả record T cho tên N ở thời điểm X”, rồi đặt kết quả NSS và ứng dụng cạnh đó. Cách ghi này giúp chọn đúng lớp cần xử lý và tránh biến mọi lỗi truy cập thành một lỗi DNS chung chung.
