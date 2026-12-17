# Luồng phân giải tên qua NSS, hosts và DNS

Khi một chương trình trên Ubuntu cần kết nối tới `app.lab.example`, nó cần địa chỉ trước khi mở kết nối. Địa chỉ ấy có thể đến từ `/etc/hosts`, DNS, một dịch vụ phân giải cục bộ hoặc cơ chế khác được chọn qua NSS.

Vì vậy, “phân giải tên” rộng hơn “gửi truy vấn DNS”. Một lệnh trả đúng địa chỉ trong DNS chưa chứng minh ứng dụng sẽ dùng cùng địa chỉ; một tên phân giải được khi mất Internet cũng chưa chứng minh kết quả đến từ file hosts.

Bài học tập trung vào đường phân giải phổ biến của ứng dụng dùng glibc trên Ubuntu. Các ứng dụng dùng resolver riêng, môi trường container hoặc thư viện khác có thể có đường đi khác; cần nhận diện trước khi áp dụng kết luận.

## Mục tiêu và phạm vi thực hành

Sau bài học, bạn có thể:

- Giải thích vai trò của API phân giải tên, NSS, file hosts và DNS.
- Đọc dòng `hosts:` trong `/etc/nsswitch.conf` cùng điều kiện dừng/tiếp tục.
- Đọc đúng cú pháp `/etc/hosts` và giới hạn của ánh xạ cục bộ.
- Phân biệt `files`, `dns` và `resolve` trong cấu hình NSS.
- Biết `getent`, `dig` và `resolvectl` trả lời những câu hỏi nào.
- Theo dõi một tên ngắn, tên đầy đủ và địa chỉ IPv4/IPv6 qua các lớp.
- Chẩn đoán trường hợp ứng dụng và công cụ DNS cho kết quả khác nhau.

Phần đầu chỉ đọc cấu hình và gửi truy vấn tới các dịch vụ được phép dùng. Phần thay đổi file hosts, nếu thực hiện, chỉ dành cho VM lab có quyền quản trị và có kế hoạch hoàn nguyên đúng dòng đã thêm.

Các địa chỉ `192.0.2.0/24`, `198.51.100.0/24`, `2001:db8::/32` và tên dưới `lab.example` là dữ kiện minh họa. Chúng không phải dịch vụ công cộng được bảo đảm tồn tại hoặc có thể kết nối.

## 1. Bắt đầu từ câu hỏi của ứng dụng

Một ứng dụng có thể gọi API như `getaddrinfo()` để yêu cầu địa chỉ cho một tên. Kết quả có thể gồm nhiều địa chỉ và loại socket phù hợp với các tham số mà ứng dụng yêu cầu. [Tài liệu getaddrinfo](https://man7.org/linux/man-pages/man3/getaddrinfo.3.html).

Đây là bước tìm thông tin để kết nối, không phải chính kết nối tới dịch vụ.

### Phân giải và kết nối là hai bước

```text
Tên app.lab.example
        |
        v
API phân giải tên
        |
        v
Một hoặc nhiều địa chỉ
        |
        v
Ứng dụng chọn/thử địa chỉ
        |
        v
Route + kết nối + giao thức dịch vụ
```

Nếu API trả `192.0.2.40`, chưa có bằng chứng dịch vụ ở địa chỉ ấy đang chạy. Ngược lại, một dịch vụ truy cập được bằng IP chưa chứng minh phân giải tên đúng.

Bảng tách triệu chứng:

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Không nhận được địa chỉ | Nguồn phân giải, NSS, resolver, DNS |
| Nhận địa chỉ cũ/sai | Hosts, cache, DNS view và tên thực tế đã hỏi |
| Nhận đúng địa chỉ nhưng timeout | Route, firewall, dịch vụ và đường về |
| Kết nối HTTPS báo chứng chỉ | Tên dịch vụ, chứng chỉ và thời gian, không chỉ IP |
| Chỉ một ứng dụng khác kết quả | Resolver/cache/proxy/phạm vi của ứng dụng |

Không chữa lỗi kết nối bằng cách sửa hosts trước khi biết địa chỉ là nguyên nhân.

### Một tên có thể có nhiều địa chỉ

Một dịch vụ có thể có nhiều A, nhiều AAAA hoặc nhiều địa chỉ từ các nguồn khác nhau. API còn có thể lọc/sắp xếp theo address family, cờ và cấu hình hệ thống.

Do đó:

- Không dùng số dòng của một công cụ làm số DNS server.
- Không mặc định dòng đầu là địa chỉ mà mọi ứng dụng chắc chắn chọn.
- Không coi A thành công là bằng chứng IPv6 cũng hoạt động.
- Không coi AAAA không có là bằng chứng tên hoàn toàn không tồn tại.

Phải ghi phép truy vấn và loại dữ liệu đang được kiểm tra.

## 2. NSS là bộ chọn nguồn, không phải DNS server

NSS là Name Service Switch. Trong phạm vi glibc, nó xác định nguồn dữ liệu và hành động theo kết quả cho các database như users, groups, services và hosts.

Dòng `hosts:` trong `/etc/nsswitch.conf` điều khiển việc tra thông tin host. Nó không phải tên file hosts và không phải khai báo một DNS zone.

### Cấu hình giản lược để hiểu luồng

```text
hosts: files dns
```

Đây là ví dụ mô hình, không phải yêu cầu thay dòng thực tế của máy thành nội dung này.

Có thể hiểu luồng cơ bản:

```text
Ứng dụng dùng API glibc
         |
         v
NSS database hosts
         |
         +--> files: tra /etc/hosts
         |
         +--> dns: tra bằng cơ chế DNS của resolver
```

Với hành động mặc định của mô hình và một kết quả tìm thấy phù hợp, NSS có thể dừng trước khi cần nguồn tiếp theo.

Cấu hình thực tế có thể thêm `resolve`, `myhostname`, `mymachines` hoặc module mDNS. Không đoán thứ tự theo một bản Ubuntu khác.

### Đọc cấu hình đang có

Nếu `rg` sẵn có:

```bash
rg -n '^[[:space:]]*hosts:' /etc/nsswitch.conf
```

Hoặc công cụ cơ bản:

```bash
grep -n '^[[:space:]]*hosts:' /etc/nsswitch.conf
```

Ghi nguyên dòng có hiệu lực và các khối điều kiện đi kèm. Chỉ chép hai từ đầu sẽ làm mất thông tin về hành vi dừng.

Không sửa file chỉ vì thứ tự của máy khác ví dụ. Có thể hệ thống có lý do cần ưu tiên các nguồn cục bộ, container hoặc dịch vụ phân giải đặc thù.

### Những từ thường gặp

| Từ nguồn | Vai trò khái quát trong tra host |
|---|---|
| `files` | Dữ liệu file hosts cục bộ |
| `dns` | Module phân giải qua DNS |
| `resolve` | Nhờ systemd-resolved qua module NSS phù hợp |
| `myhostname` | Các tên cục bộ được module cung cấp |
| `mymachines` | Tên máy/container do cơ chế tương ứng quản lý |
| `mdns4_minimal` và dạng liên quan | Phân giải mDNS theo phạm vi/kiểu của module |

Tên trong dòng NSS không tự chứng minh module tương ứng đã có hoặc dịch vụ bên dưới đang chạy. Cấu hình và khả năng cung cấp nguồn cần được đối chiếu.

## 3. Thứ tự chỉ là một nửa: còn trạng thái và hành động

Không đọc dòng NSS như một danh sách “luôn thử tất cả từ trái sang phải”. Kết quả của nguồn và khối hành động quyết định tiếp hay dừng.

### Bốn trạng thái cần phân biệt

| Trạng thái NSS | Cách hiểu khái quát | Hành động mặc định thông dụng |
|---|---|---|
| `SUCCESS` | Tìm được kết quả cho yêu cầu | `return` |
| `NOTFOUND` | Nguồn được tra nhưng không có mục phù hợp | `continue` |
| `UNAVAIL` | Nguồn/dịch vụ không khả dụng | `continue` |
| `TRYAGAIN` | Lỗi tạm hoặc điều kiện cần thử lại | `continue` |

Đây là trạng thái ở giao diện NSS, không phải bảng ánh xạ một-một với mọi DNS response code. Ví dụ không nên tự đồng nhất mọi `NOTFOUND` với duy nhất một NXDOMAIN trên đường truyền.

Cú pháp dạng `[STATUS=ACTION]` gắn hành động với nguồn đứng ngay trước nó; dấu `!` phủ định phép kiểm tra. [Tài liệu nsswitch.conf](https://man7.org/linux/man-pages/man5/nsswitch.conf.5.html).

### Ví dụ 1: tìm thấy trong files

Với:

```text
hosts: files dns
```

và một ánh xạ phù hợp trong file hosts, luồng giản lược là:

```text
files -> SUCCESS -> return
dns   -> không cần cho kết quả này theo mô hình
```

Nếu không có mục phù hợp, `files` có thể trả NOTFOUND và luồng tiếp tục sang nguồn sau.

Đừng mở rộng ví dụ này thành cam kết mọi ứng dụng, mọi address family và mọi cấu hình đều chỉ làm một phép đọc file. Các phần sau sẽ tách các yếu tố đó.

### Ví dụ 2: NOTFOUND có thể yêu cầu dừng

Một mẫu minh họa:

```text
hosts: files mdns4_minimal [NOTFOUND=return] dns
```

Nếu module đứng trước khối điều kiện trả đúng trạng thái NOTFOUND cho yêu cầu đang xét, hành động là return, nên nguồn `dns` phía sau không được dùng cho nhánh đó.

Điều quan trọng là **module thực sự trả trạng thái nào** và yêu cầu có thuộc phạm vi nó xử lý hay không. Không nói mọi tên đều bị chặn chỉ vì có khối này.

Module nss-mdns phục vụ tên mDNS với phạm vi và biến thể riêng, thường liên quan `.local`. [Tài liệu nss-mdns](https://github.com/avahi/nss-mdns).

### Ví dụ 3: đọc đúng dấu phủ định

Mẫu:

```text
hosts: files resolve [!UNAVAIL=return] dns
```

Có thể đọc khối sau `resolve` như sau:

| Kết quả resolve | Khối `!UNAVAIL` có khớp không? | Hành động của khối |
|---|---|---|
| UNAVAIL | Không | Xét hành động tương ứng còn lại/mặc định |
| SUCCESS | Có | Return |
| NOTFOUND | Có | Return |
| TRYAGAIN | Có | Return |

Do đó, DNS phía sau trong mẫu này không có nghĩa “resolve không tìm thấy thì luôn thử DNS tiếp”. Nó phục vụ nhánh nguồn resolve không khả dụng theo quy tắc đã đặt.

Đây là bài đọc logic, không phải khuyến nghị thay dòng NSS của hệ thống đang dùng.


## 4. /etc/hosts: ánh xạ cục bộ có phạm vi rõ

File hosts là một bảng văn bản nối địa chỉ với tên:

```text
IP_address canonical_hostname [aliases...]
```

Ví dụ dữ kiện lab:

```text
192.0.2.40 app.lab.example app-lab
2001:db8:120::40 app6.lab.example app6-lab
```

Trường đầu là một địa chỉ, các trường sau là tên chính và alias trên dòng. Dấu `#` bắt đầu comment. [Tài liệu hosts](https://man7.org/linux/man-pages/man5/hosts.5.html).

### Những điều hosts không biểu đạt

| Mong muốn | Hosts có giải quyết trực tiếp không? |
|---|---|
| Ánh xạ tên sang IPv4/IPv6 cục bộ | Có |
| Ghi port của ứng dụng | Không |
| Chuyển hướng URL/path | Không |
| Tạo DNS record MX/SRV/TXT | Không |
| Tạo một wildcard cho mọi subdomain | Không theo cú pháp hosts thông thường |
| Cập nhật DNS server cho các máy khác | Không |
| Xác nhận dịch vụ ở IP đang chạy | Không |
| Cấu hình chứng chỉ HTTPS | Không |

Đừng viết:

```text
192.0.2.40:8443 https://app.lab.example/path
```

rồi kỳ vọng nó là một ánh xạ host hợp lệ. File này không phải cấu hình URL hay proxy.

### Alias là tên được liệt kê, không phải CNAME DNS

Dòng:

```text
192.0.2.40 app.lab.example app-lab
```

cho phép nguồn file biết hai tên được liệt kê. Nó không xuất bản một CNAME lên DNS và không làm DNS server trả thêm record cho mọi máy.

Tên `app` không có trong dòng trên chỉ vì nó là phần đầu của `app.lab.example`. Nếu cần tên ngắn theo hosts, phải có alias hoặc một cơ chế khác thực hiện việc mở rộng tên.

Đừng coi search domain là việc tự thêm alias trong file hosts.

### Loopback cần được hiểu đúng

Các mục như:

```text
127.0.0.1 localhost
::1 localhost
```

trỏ về máy hiện tại trong phạm vi mạng của tiến trình. Một mục `127.0.1.1` cho tên cục bộ có thể gặp trên các hệ thống thuộc họ Debian/Ubuntu, nhưng phải đọc cấu hình thực tế, không tự thay toàn bộ.

Nếu một tên dịch vụ được ánh xạ sang loopback, ứng dụng trên máy đó có thể kết nối về chính máy. Điều này không làm máy khác truy cập được dịch vụ qua cùng IP loopback.

Không xóa các mục cục bộ để “ưu tiên DNS” khi chưa biết phần mềm hệ thống đang dựa vào tên nào.

### Cục bộ với tiến trình nào?

`/etc/hosts` bên trong container có thể khác file của host; nền tảng container có thể tạo hoặc mount file riêng. Một dịch vụ có sandbox/chroot cũng có thể thấy một filesystem khác.

Vì vậy, chỉnh hosts ở máy host không tự chứng minh tiến trình trong container sẽ đọc cùng nội dung. Cần xác định môi trường của ứng dụng, không chỉ terminal bạn đang dùng.

### Trùng hoặc mâu thuẫn làm kết quả khó giải thích

Nếu cùng tên được liệt kê với nhiều địa chỉ, kết quả có thể gồm nhiều địa chỉ hoặc chịu ảnh hưởng của API/address family và module. Không xây dựng quy trình dựa vào một giả định “dòng cuối luôn thắng”.

Tốt hơn là giữ ý định rõ: tên lab nào, địa chỉ nào, ai quản lý và thời điểm cần gỡ. Nếu nhiều địa chỉ là chủ đích, phải ghi đúng yêu cầu IPv4/IPv6 hoặc nhiều endpoint.

Một bản ghi cũ ở hosts có thể khiến máy tiếp tục tới endpoint cũ dù DNS đã được cập nhật. Đây là lý do phải đọc nguồn cục bộ khi getent và DNS khác nhau.

### Hiệu lực thay đổi và cache

Sửa file thường có hiệu lực ở các lần tra cứu tiếp theo, nhưng ứng dụng hoặc dịch vụ trung gian có thể giữ cache hoặc kết nối sẵn. Không phải mọi chương trình đều đọc lại cùng lúc.

Không restart toàn bộ mạng để làm hosts “có hiệu lực”. Trước hết dùng một tiến trình kiểm tra mới, xác định cache nằm ở đâu và chỉ xử lý đúng lớp cần thiết.

## 5. DNS là một nguồn và một giao thức riêng

Khi yêu cầu đi tới nguồn DNS, resolver cần biết máy chủ nào nhận truy vấn và tên/loại record nào được hỏi.

Trong đường resolver truyền thống, `/etc/resolv.conf` có thể cung cấp nameserver, search domain và một số tùy chọn. Trên Ubuntu hiện đại, file này có thể là symlink tới cấu hình do một dịch vụ khác quản lý.

### Đọc trạng thái trước khi sửa file resolver

```bash
ls -l /etc/resolv.conf
readlink -f /etc/resolv.conf
cat /etc/resolv.conf
```

Nếu file có `nameserver 127.0.0.53`, địa chỉ đó là loopback cục bộ, không phải DNS server ở Internet. Cần xác định dịch vụ stub đang nghe và upstream do nó quản lý.

Không tự thay file bằng một nameserver công cộng. Bạn có thể bỏ mất DNS nội bộ, split DNS hoặc quyền quản lý từ backend mạng.

### Các record không trả lời cùng một câu hỏi

| Loại | Câu hỏi khái quát |
|---|---|
| A | IPv4 của tên |
| AAAA | IPv6 của tên |
| CNAME | Tên alias trong DNS |
| PTR | Tên theo phép tra ngược ở namespace DNS tương ứng |
| MX | Mail exchanger |
| SRV | Thông tin dịch vụ theo tên quy ước |
| TXT | Dữ liệu văn bản của record |

API host-to-address chủ yếu cần địa chỉ. Nó không biến một MX hoặc TXT thành địa chỉ kết nối theo cách giống A/AAAA.

File hosts chỉ ánh xạ địa chỉ/tên; nó không thay vai trò của một zone DNS có các loại record khác.

### DNS server được hỏi quan trọng như tên được hỏi

Một tên nội bộ có thể chỉ tồn tại trong DNS của VPN/công ty. Truy vấn một DNS công cộng và nhận không có record chưa chứng minh tên nội bộ sai.

Một tên cũng có thể có các view khác nhau theo nguồn truy vấn/chính sách. Khi ghi kết quả DNS, luôn ghi server, loại record, tên đầy đủ và thời điểm.

Không dùng server từ một mạng khác như tiêu chuẩn tuyệt đối để sửa resolver của máy đang ở môi trường split DNS.

### DNS không tự nhận mọi thay đổi trong hosts của máy khách

Nếu sửa hosts trên máy A, máy B không tự có cùng ánh xạ. DNS server upstream cũng không tự được cập nhật bởi thao tác đó.

Một phép truy vấn DNS trực tiếp vẫn có thể trả địa chỉ cũ của zone trong khi ứng dụng trên A dùng địa chỉ cục bộ mới. Hai kết quả có thể đều đúng theo nguồn riêng.

## 6. systemd-resolved và hai đường tích hợp phổ biến

Không phải mọi Ubuntu image đều dùng đúng một cấu trúc resolver. Hãy đọc cấu hình thật trước khi vẽ luồng.

### Đường qua nss-resolve

Một mô hình:

```text
Ứng dụng / getaddrinfo
        |
        v
NSS -> resolve
        |
        v
systemd-resolved qua giao tiếp cục bộ
        |
        +--> dữ liệu cục bộ/cache
        +--> DNS theo link/chính sách
        +--> mDNS/LLMNR khi được cấu hình
```

`resolve` là tên module NSS, không phải một nameserver trong resolv.conf. Tài liệu nss-resolve mô tả việc chuyển yêu cầu từ glibc tới dịch vụ systemd-resolved. [Tài liệu nss-resolve](https://www.freedesktop.org/software/systemd/man/latest/nss-resolve.html).

### Đường qua DNS stub

Mô hình khác:

```text
Ứng dụng / API DNS hoặc NSS dns
        |
        v
/etc/resolv.conf -> 127.0.0.53
        |
        v
DNS stub của systemd-resolved
        |
        v
Nguồn cục bộ/cache hoặc upstream phù hợp
```

Nếu `dns` gửi đến stub thì nguồn cuối vẫn có thể là cùng systemd-resolved. Vì vậy hai tên module khác nhau không luôn đồng nghĩa hai DNS server mạng hoàn toàn khác nhau.

Một công cụ DNS truy vấn 127.0.0.53 có thể được dịch vụ cục bộ trả kết quả từ dữ liệu cục bộ, thay vì gửi mọi yêu cầu ra upstream.

### resolved cũng có thể đọc hosts

systemd-resolved hỗ trợ dữ liệu `/etc/hosts` và một số tên tổng hợp; việc đọc hosts có thể phụ thuộc cấu hình như `ReadEtcHosts`. Nó không chỉ là một bộ chuyển tiếp DNS thụ động. [Tài liệu systemd-resolved](https://www.freedesktop.org/software/systemd/man/latest/systemd-resolved.service.html).

Điều này làm câu “dig không qua NSS nên không thể thấy hosts” trở nên quá đơn giản. Bản thân dig không đọc hosts như nguồn cho QNAME, nhưng nếu server nó hỏi là một resolver cục bộ có đọc hosts, câu trả lời vẫn có thể phản ánh dữ liệu đó.

Phải giữ riêng **đường công cụ gửi yêu cầu** và **nguồn dữ liệu server dùng để trả lời**.

### Nameserver trong resolv.conf chưa đủ mô tả split DNS

resolved có thể nhận DNS và domain theo từng link từ backend mạng, DHCP, VPN hoặc thiết lập quản trị. Một file resolv.conf phẳng không luôn mô tả đầy đủ quyết định gửi tên nào qua link nào.

Đọc, nếu dịch vụ có trên máy:

```bash
systemctl --no-pager --full status systemd-resolved.service
resolvectl status
```

`resolvectl status` cho biết thiết lập theo link; `resolvectl query` hỏi qua dịch vụ đó. Chúng không thay thế phép kiểm tra chính sách NSS của một ứng dụng glibc.


## 7. Chọn công cụ theo câu hỏi cần trả lời

Ba phép kiểm tra sau không tương đương:

```bash
getent ahosts app.lab.example
resolvectl query app.lab.example
dig app.lab.example A
```

Chỉ chạy với tên thực tế của môi trường hoặc ca lab đã tạo. Nếu công cụ chưa được cài, ghi rõ giới hạn; không cần cài mọi bộ công cụ chỉ để hoàn thành phần đọc luồng.

### getent: quan sát một đường tra cứu qua NSS

Đối với ứng dụng dùng glibc, đây thường là điểm bắt đầu hữu ích:

```bash
getent ahosts app.lab.example
getent ahostsv4 app.lab.example
getent ahostsv6 app.lab.example
```

`ahosts` dùng `getaddrinfo`; hai biến thể v4/v6 giới hạn address family theo cách công cụ quy định. `getent hosts` dùng giao diện tra host khác, nên không mặc định mọi biến thể phải in cùng số dòng. [Tài liệu getent](https://man7.org/linux/man-pages/man1/getent.1.html).

Output của `ahosts` có thể lặp địa chỉ với các kiểu socket như STREAM, DGRAM hoặc RAW. Đó không phải bằng chứng có ba DNS record hay ba DNS server.

Một getent thành công cho biết đường của chính phép tra cứu đó trả kết quả. Nó không kiểm tra HTTP, SSH hoặc route tới IP được trả về.

### Tách nguồn bằng getent -s khi được hỗ trợ

Trên glibc có tùy chọn tương ứng:

```bash
getent -s files hosts app.lab.example
getent -s dns hosts app.lab.example
```

Đây là phép tra cứu **cố tình thay lựa chọn nguồn** cho công cụ. Nó giúp cô lập một nhánh, nhưng không đại diện nguyên dòng NSS bình thường.

`-s dns` cũng không bảo đảm bỏ qua mọi resolver cục bộ: nếu DNS backend gửi tới stub được cấu hình, stub vẫn là nơi trả lời. Nó chỉ không đi qua chuỗi nguồn NSS thông thường theo cùng cách của lệnh không ép nguồn.

Không kết luận “ứng dụng chắc chắn dùng DNS” chỉ vì lệnh ép nguồn DNS có kết quả.

### resolvectl: hỏi systemd-resolved

Nếu dịch vụ hiện có:

```bash
resolvectl status
resolvectl query app.lab.example
```

Lệnh query đi qua giao diện của dịch vụ, không thực hiện đầy đủ chính sách dòng `hosts:` như một lookup glibc thông thường. Status giúp đọc DNS/domain theo link. [Tài liệu resolvectl](https://www.freedesktop.org/software/systemd/man/latest/resolvectl.html).

Đây là điểm so sánh tốt khi NSS có `resolve` hoặc DNS đi qua stub. Tuy nhiên, kết quả của nó vẫn có thể đến từ cache hay dữ liệu cục bộ của dịch vụ.

Nếu systemd-resolved không thuộc kiến trúc resolver của máy, lỗi của resolvectl không tự chứng minh mọi ứng dụng không phân giải được.

### dig: hỏi DNS server bằng truy vấn DNS

Dạng tường minh cho lab:

```bash
dig -r @192.0.2.53 app.lab.example. A
dig -r @192.0.2.53 app.lab.example. AAAA
```

`192.0.2.53` là DNS server minh họa. Thay bằng server được phép truy vấn; dùng địa chỉ số giúp không phát sinh thêm bước phân giải tên server.

`-r` tránh lấy tùy chọn riêng từ file cấu hình dig của người dùng. Dấu chấm cuối biểu đạt tên tuyệt đối trong truy vấn DNS. Ghi rõ server và loại record giúp phép so sánh có phạm vi.

Nếu bỏ `@server`, dig dùng cấu hình server từ resolv.conf theo cách của công cụ; nó không hỏi toàn bộ chuỗi NSS cho QNAME. [Tài liệu dig của BIND](https://bind9.readthedocs.io/en/stable/manpages.html#dig-dns-lookup-utility).

### Không dùng +short trong lần chẩn đoán đầu tiên

Đầu ra đầy đủ giúp thấy status, question, answer, authority và server. Một output ngắn rỗng có thể che khác biệt giữa không có record loại đó, tên không tồn tại hoặc không nhận được phản hồi.

Sau khi đã hiểu kết quả, dùng chế độ rút gọn để trình bày là lựa chọn tiện lợi. Đừng lấy một màn hình trống làm kết luận duy nhất.

Mã thoát dig cũng khác khái niệm “có địa chỉ”: công cụ có thể nhận một phản hồi DNS NXDOMAIN và vẫn hoàn thành ở mức nhận phản hồi. Hãy đọc status cùng answer, không chỉ `$?`.

### Bảng công cụ và giới hạn

| Phép thử | Đường chính được kiểm tra | Không tự kiểm tra |
|---|---|---|
| `getent ahosts` | API/NSS của tiến trình đó | Resolver riêng của mọi ứng dụng |
| `getent -s files` | Nhánh file được chọn tường minh | Luồng NSS bình thường |
| `resolvectl query` | Dịch vụ systemd-resolved | Mọi nguồn NSS trước/sau resolve |
| `dig @server` | DNS tới server đã chọn | File hosts trực tiếp của client |
| Trình duyệt | Luồng riêng của trình duyệt cùng kết nối web | Một lookup glibc thuần túy |
| Ping theo tên | Phân giải rồi một phép thử ICMP | Dịch vụ TCP/TLS và mọi endpoint |

Công cụ tốt là công cụ trả lời đúng câu hỏi, không phải công cụ in nhiều dòng nhất.

## 8. Tên ngắn, tên đầy đủ và search domain

### Tên ngắn tạo thêm một quyết định

`app` là single-label name. `app.lab.example` có nhiều label. Một yêu cầu dùng tên ngắn có thể được mở rộng với search domain, được xử lý bởi nguồn cục bộ hoặc cơ chế link-local tùy đường resolver.

Ví dụ một cấu hình truyền thống có:

```text
search lab.example
```

có thể làm nhánh DNS của một lookup tên ngắn thử `app.lab.example`. Điều đó không làm file hosts tự có alias `app` nếu file chỉ liệt kê tên đầy đủ.

### ndots thuộc một cơ chế cụ thể

Trong resolver truyền thống, tùy chọn `ndots` ảnh hưởng thứ tự thử tên tương đối và tuyệt đối; search list có thể tạo thêm truy vấn. [Tài liệu resolv.conf](https://man7.org/linux/man-pages/man5/resolv.conf.5.html).

Không áp dụng máy móc mọi quy tắc đó cho đường nss-resolve/resolved hoặc một ứng dụng dùng DNS riêng. Chúng có thể xử lý tên nhiều label và search theo cách khác.

Khi hai lệnh khác nhau với tên ngắn, trước hết so tên đầy đủ thực sự được hỏi và đường resolver, không đổi DNS server ngẫu nhiên.

### Dấu chấm cuối là công cụ kiểm tra DNS, không phải mọi nguồn

Trong truy vấn DNS, `app.lab.example.` chỉ rõ tên tuyệt đối. Nó hữu ích để giảm mơ hồ về search khi so các câu trả lời DNS.

Nhưng đừng dùng việc thêm dấu chấm rồi so với một alias trong hosts như thể mọi module bắt buộc chuẩn hóa hoàn toàn giống nhau. Nếu đang kiểm tra nguồn file, dùng đúng chuỗi tên đã liệt kê và ghi lại chuỗi đầu vào.

### .local có ý nghĩa đặc biệt

Tên dưới `.local` thường gắn với mDNS. Một máy có module mDNS hoặc resolved có thể đưa yêu cầu tới cơ chế khác với DNS unicast thông thường.

Nếu môi trường cũ dùng một zone nội bộ `.local`, cần đọc chính sách thực tế thay vì giả định DNS unicast sẽ được thử giống mọi suffix khác.

Bài dùng `lab.example` trong dữ kiện giả định để tránh vô tình biến ví dụ thành bài mDNS. Không sửa tên miền của hệ thống thật chỉ dựa trên một ví dụ học tập.

### Tên cục bộ có thể được tổng hợp

Một hostname của chính máy hoặc `localhost` có thể được trả bởi module như myhostname hoặc resolved. Vì thế, `getent hosts localhost` thành công không chứng minh DNS upstream đang tốt.

Module nss-myhostname cung cấp các tên cục bộ theo cơ chế riêng. [Tài liệu nss-myhostname](https://www.freedesktop.org/software/systemd/man/latest/nss-myhostname.html).

Dùng một tên dịch vụ được biết có record ở DNS để kiểm tra upstream; dùng localhost khi mục tiêu là kiểm tra tên cục bộ.

## 9. IPv4, IPv6 và tra ngược

### Cùng tên, hai address family

Hosts có thể chứa cả IPv4 và IPv6 cho một tên; DNS có thể có A và AAAA. Một ứng dụng còn có thể chỉ yêu cầu một family hoặc thử chúng theo chính sách riêng.

Ví dụ để đọc dữ liệu:

```text
192.0.2.40 app.lab.example
2001:db8:120::40 app.lab.example
```

Nếu IPv4 kết nối được mà IPv6 không, cần tách hai việc:

1. Nguồn có trả IPv6 theo ý định không?
2. Đường IPv6 và dịch vụ có hoạt động không?

Xóa AAAA/hosts IPv6 ngay từ đầu có thể che vấn đề đường mạng, trong khi yêu cầu hệ thống vẫn cần IPv6.

### getent và dig không luôn có cùng bộ lọc

Một yêu cầu API có cờ hoặc giới hạn family có thể không trả cùng tập với hai truy vấn DNS A/AAAA thuần túy. Khác biệt này cần được ghi trong phép so sánh.

Không dùng câu “dig có AAAA nên getent ahostsv6 bắt buộc phải in đúng như vậy” khi chưa biết môi trường, cờ công cụ và module.

### Tra ngược là một yêu cầu riêng

Ví dụ:

```bash
getent hosts 192.0.2.40
dig -r @192.0.2.53 -x 192.0.2.40
```

Getent đi qua cơ chế NSS tương ứng; dig tra PTR ở DNS server đã chọn. Một mục hosts có thể cung cấp tên ở phép tra cục bộ trong khi DNS không có PTR.

A trỏ tới một IP không tự tạo PTR cho IP đó. PTR trỏ tới một tên cũng không tự chứng minh tên có A/AAAA tương ứng hoặc dịch vụ được xác thực.

Không dùng một reverse name làm bằng chứng tin cậy về danh tính máy. Các cơ chế xác thực của dịch vụ phải được xem riêng.


## 10. Cache và đường riêng của ứng dụng

### Không có truy vấn mạng chưa chứng minh dùng hosts

Một kết quả có thể đến từ:

| Lớp | Ví dụ dữ liệu có thể được giữ |
|---|---|
| Ứng dụng | Địa chỉ đã tra hoặc kết nối đang mở |
| Dịch vụ phân giải cục bộ | Kết quả dương/âm và dữ liệu cục bộ |
| DNS resolver upstream | Record được cache theo cơ chế DNS |
| Nền tảng/proxy | Địa chỉ hoặc kết nối do một thành phần khác chọn |

Vì vậy, một lookup nhanh không chứng minh hosts được ưu tiên; không thấy gói DNS ở NIC vật lý cũng không chứng minh không có một phép phân giải.

Truy vấn có thể đi qua loopback tới stub, qua giao tiếp nội bộ tới resolved hoặc được trả ở cache trước đó. Quan sát packet chỉ có ý nghĩa khi bạn biết mình đang nhìn interface/giao thức nào.

### Cache âm cũng là dữ kiện

Một tên trước đó không có kết quả có thể được cache ở một lớp. Sau khi nguồn được cập nhật, một ứng dụng cũ còn thất bại không tự chứng minh nguồn mới sai.

Trước khi xóa cache:

1. Ghi thời điểm và kết quả cũ.
2. Xác nhận tên, server và loại record đã cập nhật.
3. Thử bằng một tiến trình công cụ mới ở đúng đường cần kiểm tra.
4. Xác định lớp nào còn giữ kết quả cũ.
5. Chỉ can thiệp đúng cache khi cần và được phép.

Không flush mọi cache rồi restart cả mạng như một phản xạ. Bạn có thể mất bằng chứng về lớp gây khác biệt.

### TTL DNS không phải timer chung cho mọi ứng dụng

TTL trong câu trả lời DNS liên quan khả năng cache record theo DNS. Nó không bảo đảm mọi ứng dụng sẽ đóng kết nối, tra lại tên hoặc bỏ cache ở cùng thời điểm.

Hosts cũng không có cú pháp TTL trên mỗi dòng như DNS zone. Đừng thêm số TTL vào giữa địa chỉ và hostname.

Khi kiểm tra endpoint chuyển đổi, cần biết cả việc phân giải lại và việc ứng dụng tái sử dụng kết nối. Sửa nguồn tên không tự chuyển một TCP connection đã tồn tại sang IP mới.

### Trình duyệt hoặc runtime có resolver riêng

Một số ứng dụng có cache riêng, tùy chọn DNS over HTTPS hoặc cơ chế phân giải không đi qua cùng chuỗi glibc/NSS của getent.

Ví dụ Firefox có tính năng DNS over HTTPS theo thiết lập của trình duyệt. Không được suy ra đường đang dùng chỉ từ tên sản phẩm; phải xem thiết lập và chính sách có hiệu lực. [Tài liệu DNS over HTTPS của Firefox](https://support.mozilla.org/en-US/kb/firefox-dns-over-https).

Ứng dụng còn có thể dùng proxy. Khi đó việc phân giải tên đích có thể diễn ra ở proxy hoặc ở client theo giao thức/chế độ. Một getent trên máy client không chứng minh proxy dùng cùng nguồn.

Không tắt tính năng resolver của mọi ứng dụng để làm kết quả giống terminal. Trước hết xác định đường nào là yêu cầu đúng.

## 11. Quy trình chẩn đoán chỉ đọc

### Bước 1: Ghi đúng yêu cầu

Mẫu:

```text
Ứng dụng:
Môi trường host/container:
Tên đầu vào chính xác:
Có dấu chấm cuối không:
Loại địa chỉ mong muốn:
Kết quả mong muốn và nguồn có thẩm quyền:
Thời điểm:
```

Một tên ngắn `app` và tên `app.lab.example` không phải hai đầu vào tương đương trong mọi cơ chế.

Nếu người dùng báo “web lỗi”, tách thêm hostname khỏi URL, port và path trước khi chạy công cụ. Đừng đưa nguyên URL vào một lệnh tra hostname.

### Bước 2: Đọc dòng NSS và mục hosts liên quan

```bash
grep -n '^[[:space:]]*hosts:' /etc/nsswitch.conf
grep -nF 'app.lab.example' /etc/hosts
```

Phép grep thứ hai chỉ tìm văn bản liên quan, không chứng minh đó là một hostname token hợp lệ hay một dòng có hiệu lực. Nó có thể khớp comment hoặc tên dài hơn. Hãy đọc nội dung dòng và cột.

Không cần in toàn bộ dữ liệu cấu hình lên một kênh chia sẻ nếu nó chứa tên mạng nội bộ. Ghi đúng phần cần thiết theo quy trình của môi trường.

### Bước 3: Tra bằng đường gần ứng dụng

```bash
getent ahosts app.lab.example
```

Nếu cần tách family:

```bash
getent ahostsv4 app.lab.example
getent ahostsv6 app.lab.example
```

Lưu cả output và trạng thái hoàn thành của chính lệnh. Khi không tìm được, không tự gắn nguyên nhân DNS; nguồn có thể dừng trước DNS hoặc đường cần kiểm tra không được gọi.

Nếu ứng dụng không dùng glibc/NSS, ghi rằng getent là phép đối chiếu hệ thống, chưa phải mô phỏng đầy đủ ứng dụng.

### Bước 4: Cô lập nhánh có chủ đích

```bash
getent -s files hosts app.lab.example
```

Nếu nguồn files trả IP cũ và dòng NSS ưu tiên nguồn đó cho yêu cầu tương ứng, đây là một bằng chứng mạnh về khác biệt cục bộ.

Nếu không có mục files, kiểm tra nguồn tiếp theo thực tế. Không tự thêm hosts chỉ để làm kết quả thành công trong lúc chưa biết mục tiêu.

### Bước 5: Đọc resolver và hỏi đúng server

```bash
ls -l /etc/resolv.conf
readlink -f /etc/resolv.conf
cat /etc/resolv.conf
```

Nếu dùng resolved, đọc `resolvectl status` và query tên qua dịch vụ. Nếu cần kiểm tra DNS zone, dùng server được môi trường chỉ định và record type tường minh.

Một phép DNS trực tiếp minh họa:

```bash
dig -r @192.0.2.53 app.lab.example. A
```

Không chạy nguyên server minh họa trên mạng không có DNS đó. Địa chỉ được chọn phải có lý do và quyền truy vấn.

### Bước 6: Đặt các kết quả cạnh nhau

| Đầu vào/phép thử | Kết quả | Nguồn/phạm vi | Kết luận được phép |
|---|---|---|---|
| Files riêng | | File cục bộ của môi trường đó | Có/không có ánh xạ phù hợp |
| Getent bình thường | | NSS/API của tiến trình | Kết quả hệ thống theo đường kiểm tra |
| Resolved query | | Dịch vụ cục bộ | Kết quả của dịch vụ |
| Dig explicit server | | DNS server đã chọn | Record ở server/view đó |
| Ứng dụng | | Resolver/cache/proxy riêng | Hành vi thực tế của ứng dụng |

Không đánh dấu một dòng “sai” chỉ vì nó khác dòng khác. Trước hết xem hai dòng có cùng tên tuyệt đối, family, server, thời điểm và phạm vi hay không.

### Bước 7: Chỉ sửa khi đã biết nguồn cần đổi

| Bằng chứng | Hướng xử lý phù hợp |
|---|---|
| Hosts cũ ngoài ý định | Sửa/gỡ đúng ánh xạ ở môi trường của ứng dụng |
| DNS nội bộ sai | Cập nhật ở nguồn quản lý zone có thẩm quyền |
| Sai DNS/domain của link | Sửa ở backend/cấu hình mạng quản lý link |
| NSS dừng trước nguồn cần thiết | Đánh giá chính sách module/action theo thiết kế |
| Cache ứng dụng giữ địa chỉ cũ | Xử lý vòng đời/cache của đúng ứng dụng |
| Proxy phân giải từ xa | Kiểm tra resolver/chính sách của proxy |
| IPv6 trả đúng nhưng không kết nối | Điều tra đường IPv6/dịch vụ, không quy thành lỗi tên |

Một thay đổi ở hosts có thể là override lab hợp lệ, nhưng không phải phương thuốc chung cho mọi lỗi DNS.

## 12. Lab có kiểm soát với một ánh xạ hosts

### Mục tiêu

Quan sát nguồn files riêng và đường NSS bình thường, sau đó giải thích khác biệt với một truy vấn DNS nếu lab có DNS phù hợp. Không cần kết nối tới địa chỉ được ghi trong hosts.

### Điều kiện

- VM Ubuntu lab được phép sửa `/etc/hosts`.
- Có console hoặc quyền quản trị thích hợp.
- Không có công cụ khác đồng thời cập nhật hosts trong thời gian thực hành.
- Dùng tên lab riêng chưa được file hiện tại sử dụng.
- Giữ nguyên dòng NSS; bài không yêu cầu đổi chính sách toàn hệ thống.

Nếu không có quyền sửa, thực hiện phần đọc và các tình huống trên giấy. Không cần yêu cầu quyền root chỉ để trả lời các câu hỏi logic NSS.

### Bước 1: Ghi trạng thái và tạo bản sao đối chiếu

Dùng Bash:

```bash
NAMEFLOW_LAB_DIR="$(mktemp -d /tmp/nameflow-lab.XXXXXX)"
printf 'Lab directory: %s\n' "$NAMEFLOW_LAB_DIR"
test -d "$NAMEFLOW_LAB_DIR"
```

Chỉ tiếp tục nếu thư mục mới được tạo thành công.

```bash
sudo cp --preserve=mode,ownership,timestamps \
  /etc/hosts "$NAMEFLOW_LAB_DIR/hosts.before"

grep -n '^[[:space:]]*hosts:' /etc/nsswitch.conf
getent -s files hosts nss-lab-002.lab.example
```

Nếu tên đã có trong nguồn files, chọn một tên lab riêng khác rồi ghi nhất quán. Không sửa một mục hiện hữu của dịch vụ thật để dùng làm thí nghiệm.

### Bước 2: Thêm đúng một dòng lab

Mở bằng editor quản trị:

```bash
sudoedit /etc/hosts
```

Thêm ở một dòng riêng:

```text
192.0.2.77 nss-lab-002.lab.example nss-lab-002 # NAMEFLOW-LAB-002
```

Địa chỉ documentation ở đây chỉ để quan sát ánh xạ, không phải một endpoint lab có dịch vụ. Không ping, SSH hoặc curl tới nó để đánh giá bài.

Không xóa hoặc thay các mục localhost/hostname của hệ thống. Không thêm port, URL hoặc wildcard.

### Bước 3: Kiểm tra nguồn files

```bash
getent -s files hosts nss-lab-002.lab.example
getent -s files hosts nss-lab-002
```

Kỳ vọng của ca là nguồn files thấy tên đầy đủ và alias được liệt kê cùng `192.0.2.77`. Nếu không, đọc lại dòng, spelling và môi trường filesystem.

Đây là phép kiểm tra nhánh bị ép nguồn, không chứng minh toàn bộ NSS đã đi theo cùng đường.

### Bước 4: Kiểm tra NSS bình thường

```bash
getent ahostsv4 nss-lab-002.lab.example
getent ahostsv4 nss-lab-002
```

Giải thích kết quả theo dòng NSS thực tế. Nếu files được ưu tiên và yêu cầu được xử lý theo nhánh tương ứng, kết quả có thể đến từ dòng vừa thêm.

Nếu không giống kỳ vọng giản lược, kiểm tra module/action đứng trước, môi trường và cache. Không thay dòng NSS để buộc bài “đúng đáp án”.

### Bước 5: So DNS nếu có nguồn lab

Chỉ khi lab cung cấp một DNS server và quyền truy vấn, hỏi tên đó ở server cụ thể. Ghi response code, answer và server.

Không yêu cầu DNS phải có `192.0.2.77`: thao tác thêm hosts không cập nhật zone. Nếu hỏi stub cục bộ và nó phản ánh hosts, ghi rõ đây là câu trả lời của resolver cục bộ, chưa phải bằng chứng zone upstream đã đổi.

Nếu lab không có DNS được chuẩn bị, đánh dấu bước này chưa thực hiện. Không thay bằng một DNS công cộng để gửi tên nội bộ ra ngoài.

### Bước 6: Hoàn nguyên đúng thay đổi

Mở hosts và gỡ chính dòng có marker `NAMEFLOW-LAB-002` đã thêm. Kiểm tra không làm mất các thay đổi hợp lệ khác.

Có thể đối chiếu:

```bash
sudo diff -u "$NAMEFLOW_LAB_DIR/hosts.before" /etc/hosts
```

Nếu không ai thay đổi ngoài lab, file sau hoàn nguyên nên khớp nội dung trước đó. Nếu có khác biệt khác, xác định trước khi phục hồi toàn bộ bản sao; không ghi đè một thay đổi của người khác.

Kiểm tra lại nguồn files riêng cho tên lab. Không còn mục files không có nghĩa mọi cache hoặc DNS nguồn khác đều không biết tên đó.

### Tiêu chí hoàn thành

Báo cáo phải nêu được:

1. Mục hosts đã thêm và cách gỡ.
2. Dòng NSS thực tế.
3. Kết quả files riêng.
4. Kết quả NSS bình thường và lý do diễn giải.
5. DNS có được kiểm tra hay chưa, với server nào.
6. Các cache/phạm vi ứng dụng chưa được mô phỏng.
7. Kết quả hoàn nguyên.

Mục tiêu là hiểu đường dữ liệu, không phải làm mọi công cụ in cùng một địa chỉ bằng mọi giá.


## 13. Những kết luận thường sai và cách viết lại

| Kết luận vội | Cách viết có phạm vi |
|---|---|
| “Linux luôn đọc hosts trước DNS” | Dòng NSS và đường của ứng dụng quyết định nguồn/hành động |
| “Dig đúng thì ứng dụng phải đúng” | Dig kiểm tra DNS theo server; ứng dụng có thể dùng NSS/cache/proxy khác |
| “Getent có IP nên DNS server khỏe” | Getent có thể nhận dữ liệu cục bộ hoặc nguồn khác |
| “Không có gói DNS nên chắc dùng hosts” | Cache hoặc giao tiếp resolver cục bộ cũng có thể giải thích |
| “127.0.0.53 là DNS ngoài mạng” | Đây là địa chỉ loopback; cần xác định stub và upstream |
| “Thêm hosts đã sửa DNS cho cả mạng” | Chỉ ánh xạ cục bộ trong môi trường đọc file đó thay đổi |
| “Ba dòng STREAM/DGRAM/RAW là ba record A” | Công cụ có thể biểu diễn cùng địa chỉ cho nhiều kiểu socket |
| “DNS không có A nghĩa tên không tồn tại” | Cần xem response code, loại record và tên được hỏi |
| “Có IP đúng thì HTTPS phải thành công” | Kết nối, TLS, tên và dịch vụ còn là các bước khác |
| “Flush cache là sửa nguyên nhân” | Flush chỉ thay trạng thái cache; nguồn/policy sai vẫn còn |

### Báo cáo nguyên nhân bằng một chuỗi có thể kiểm tra

Ví dụ tốt:

> DNS server lab trả A là 192.0.2.50 cho app.lab.example. Trên máy khách, nguồn files còn ánh xạ cùng tên sang 192.0.2.40. Dòng NSS của máy ưu tiên files cho yêu cầu tương ứng và getent trả địa chỉ cục bộ. Khác biệt nằm ở override cục bộ; chưa có bằng chứng DNS upstream sai.

Ví dụ này nêu tên, loại dữ liệu, hai nguồn và phép kiểm tra. Nó không cần quy mọi khác biệt cho cache hoặc “DNS chưa cập nhật”.

Nếu chưa biết nguồn nào trả kết quả, viết “chưa xác định nguồn” và liệt kê phép kiểm tra tiếp. Không gắn nhãn DNS cho một kết quả chỉ vì tên nhìn giống tên miền.

### Giới hạn về thời gian và xác thực

Thời gian hệ thống có thể ảnh hưởng các bước xác thực như TLS hoặc kiểm tra chữ ký trong một kiến trúc DNSSEC. Nhưng thấy lỗi chứng chỉ chưa đủ kết luận NSS hoặc hosts hỏng.

Tách thời điểm phân giải khỏi thời điểm xác thực/kết nối. Bài này không yêu cầu đổi đồng hồ, tắt xác thực hay vô hiệu DNSSEC để làm một tên dùng được.

Nguồn trả một IP chỉ cho biết phép phân giải đã có kết quả trong phạm vi đó. Nó không tự xác nhận danh tính máy đích hoặc quyền truy cập dịch vụ.

## 14. Bài tập tình huống

Các ca độc lập. Hãy giải trước khi đọc phần tự đối chiếu.

### Ca A: Hosts và DNS có địa chỉ khác nhau

Dữ kiện:

```text
NSS: hosts: files dns
/etc/hosts: 192.0.2.40 app.lab.example
DNS server lab 192.0.2.53: A app.lab.example. = 192.0.2.50
Phép kiểm tra xét IPv4, không có cache ứng dụng riêng trong ca.
getent ahostsv4 trả 192.0.2.40.
```

**Yêu cầu:** Giải thích vì sao khác biệt không tự là lỗi DNS. Nguồn nào cần xem nếu mục hosts là override cũ ngoài ý định?

### Ca B: Điều kiện dừng sau một nguồn

Dòng mô hình:

```text
hosts: files mdns4_minimal [NOTFOUND=return] dns
```

Trong yêu cầu đang xét, files không tìm được, module mdns4_minimal trả NOTFOUND.

**Yêu cầu:** Nguồn dns phía sau có được gọi theo nhánh này không? Khối điều kiện gắn với nguồn nào? Không suy diễn trạng thái của module cho các tên khác.

### Ca C: Phủ định UNAVAIL

Dòng mô hình:

```text
hosts: files resolve [!UNAVAIL=return] dns
```

Files không tìm được. Xét hai lần độc lập:

1. Resolve trả NOTFOUND.
2. Resolve trả UNAVAIL.

**Yêu cầu:** Đọc tác dụng của khối điều kiện cho từng lần và giải thích vì sao “không tìm thấy thì luôn fallback DNS” là câu sai.

### Ca D: Dig tới stub thấy dữ liệu hosts

Dữ kiện:

```text
/etc/resolv.conf trỏ nameserver 127.0.0.53.
Dịch vụ stub cục bộ đọc /etc/hosts trong cấu hình ca.
Hosts có app.lab.example -> 192.0.2.40.
Dig tới stub trả 192.0.2.40.
DNS upstream của lab vẫn trả 192.0.2.50.
```

**Yêu cầu:** Có cần kết luận dig trực tiếp đọc hosts qua NSS không? Phân biệt client gửi truy vấn và server tạo câu trả lời.

### Ca E: Tên đầy đủ có nhưng alias ngắn không có

Hosts chỉ có:

```text
192.0.2.40 app.lab.example
```

Nguồn files riêng tìm được `app.lab.example` nhưng không tìm được `app`. Một search domain được cấu hình cho nhánh DNS.

**Yêu cầu:** Vì sao search domain không tự thêm alias app vào file hosts? Muốn kiểm tra hai đường cần dùng những phép nào?

### Ca F: Nhiều dòng trong ahosts

Đầu ra minh họa đã rút gọn:

```text
192.0.2.40 STREAM app.lab.example
192.0.2.40 DGRAM
192.0.2.40 RAW
```

**Yêu cầu:** Có đủ bằng chứng DNS có ba record hoặc đã hỏi ba server không? Các dòng nói gì về cách công cụ trình bày?

### Ca G: Địa chỉ IPv6 đúng nhưng kết nối lỗi

DNS server lab trả A và AAAA đúng theo inventory. Getent có thể trả cả hai. Ứng dụng thử IPv6 và không kết nối được, trong khi IPv4 hoạt động.

**Yêu cầu:** Đã đủ cơ sở xóa AAAA hoặc sửa hosts để ép IPv4 chưa? Cần tách hai lớp vấn đề nào?

### Ca H: Dig không có answer nhưng mã thoát 0

Một lệnh DNS nhận phản hồi NXDOMAIN, không có địa chỉ, và công cụ hoàn thành với mã 0.

**Yêu cầu:** Mã 0 có nghĩa tên tồn tại không? Cần ghi những trường nào để mô tả đúng kết quả?

### Ca I: Host đúng, container khác

Getent trên host trả địa chỉ mới sau khi hosts của host được sửa. Ứng dụng trong container vẫn dùng địa chỉ cũ. Chưa xem file hoặc resolver trong container.

**Yêu cầu:** Có đủ bằng chứng host bỏ qua hosts không? Phạm vi nào cần kiểm tra tiếp?

### Ca J: Localhost phân giải khi DNS upstream tắt

Một máy vẫn tra được localhost khi đường tới DNS server không hoạt động.

**Yêu cầu:** Điều này có chứng minh DNS upstream còn tốt không? Kể những nguồn cục bộ có thể giải thích mà không yêu cầu mọi máy đều có cùng cấu hình.

### Ca K: Hosts không nhận URL

Một bản nháp thêm:

```text
192.0.2.40:8443 https://app.lab.example/api
```

vào file hosts để đổi endpoint của ứng dụng.

**Yêu cầu:** Chỉ ra các loại dữ liệu bị đặt sai vai trò. Phần port/path cần được xử lý ở lớp nào?

### Ca L: Browser khác getent

Getent trả IP theo NSS. Trình duyệt vẫn truy cập endpoint khác. Chưa kiểm tra DoH, proxy, cache hoặc kết nối đang mở.

**Yêu cầu:** Vì sao không nên đổi dòng NSS ngay? Cần điều tra những yếu tố nào của ứng dụng?

## 15. Tự đối chiếu lời giải

### Lời giải ca A

Với mô hình và yêu cầu IPv4 đã cho, files trả thành công trước DNS nên getent nhận `192.0.2.40` phù hợp.

DNS upstream trả `192.0.2.50` vẫn có thể hoàn toàn đúng theo zone. Nếu override cục bộ đã cũ, cần xử lý đúng mục hosts sau khi xác nhận yêu cầu; không sửa zone để làm nó giống dữ liệu cục bộ cũ.

### Lời giải ca B

Không đi tiếp tới dns trong nhánh đã cho. Khối `[NOTFOUND=return]` gắn với nguồn mdns4_minimal đứng ngay trước nó.

Không từ ca này kết luận module sẽ trả NOTFOUND cho mọi tên. Đề bài đã cung cấp trạng thái cụ thể để luyện đọc hành động.

### Lời giải ca C

Nếu resolve trả NOTFOUND, phép kiểm tra “không phải UNAVAIL” khớp nên return. Nếu resolve trả UNAVAIL, khối phủ định không khớp; với hành động mặc định tương ứng trong mô hình, luồng có thể tiếp tục sang dns.

Khác biệt là trạng thái không tìm thấy dữ liệu và trạng thái nguồn không khả dụng. Hai trạng thái không đồng nghĩa.

### Lời giải ca D

Không cần và không nên kết luận dig dùng chuỗi NSS để tra QNAME. Dig gửi DNS tới stub.

Stub là server cục bộ có nguồn dữ liệu riêng, trong ca này gồm hosts. Nó có thể trả `192.0.2.40` mà upstream vẫn giữ `192.0.2.50`. Cần ghi rõ server của mỗi phép thử.

### Lời giải ca E

Một alias trong file là một token được liệt kê. Search domain của nhánh DNS không sửa nội dung hay tự tạo token app trong nguồn files.

Dùng files riêng với từng chuỗi để kiểm tra file; dùng getent bình thường và, khi cần, DNS tên đầy đủ để hiểu việc mở rộng ở đường thực tế. Không so tên ngắn của công cụ này với FQDN của công cụ kia mà bỏ qua bước chuyển tên.

### Lời giải ca F

Không đủ bằng chứng về số record hoặc số server. Các dòng có thể là một địa chỉ được liệt kê cho nhiều kiểu socket.

Muốn biết DNS trả gì, xem truy vấn DNS tường minh với record type và server. Muốn biết ứng dụng nhận gì, giữ đúng API/đường lookup của ứng dụng.

### Lời giải ca G

Chưa đủ. Theo dữ kiện, phân giải đã trả địa chỉ đúng; lỗi kết nối có thể nằm ở đường IPv6, firewall, listener hoặc chính sách chọn địa chỉ.

Cần kiểm tra kết nối IPv6 riêng và yêu cầu của hệ thống. Ép IPv4 có thể là một thử nghiệm hẹp có chủ đích trong quy trình phù hợp, nhưng không phải bằng chứng đã sửa nguồn tên hoặc nguyên nhân gốc.

### Lời giải ca H

Mã 0 nói công cụ đã nhận/xử lý phản hồi theo quy ước của nó, không có nghĩa tên tồn tại và có A/AAAA.

Ghi QNAME, record type, server, response code NXDOMAIN, phần answer và thời điểm. Không đổi kết quả thành PASS có địa chỉ chỉ vì mã thoát.

### Lời giải ca I

Chưa có bằng chứng host bỏ qua hosts; phép thử trên host đã có kết quả mới.

Cần xem filesystem/config resolver và cách ứng dụng phân giải trong container, cùng cache của ứng dụng. Host và container có thể không dùng cùng file hoặc cùng DNS đường đi.

### Lời giải ca J

Không. Localhost có thể được cung cấp bởi file hosts, một module tên cục bộ hoặc resolved theo cấu hình.

Đó là phép thử tên cục bộ, không phải kiểm chứng upstream. Muốn kiểm tra upstream, dùng tên/record và server phù hợp với môi trường.

### Lời giải ca K

Trường địa chỉ không phải nơi ghi port; trường hostname không nhận nguyên URL có scheme và path.

Hosts chỉ cần ánh xạ dạng `192.0.2.40 app.lab.example` nếu đó là ý định hợp lệ. Port, scheme và path thuộc cấu hình/URL của ứng dụng hoặc cơ chế proxy/dịch vụ, không phải hosts.

### Lời giải ca L

Trình duyệt có thể dùng resolver hoặc cache riêng, DoH theo chính sách, proxy hoặc kết nối đã mở tới endpoint cũ. Dòng NSS chưa chắc là lớp gây khác biệt.

Xác định đường phân giải và địa chỉ kết nối thực tế của ứng dụng, rồi so cùng thời điểm và tên. Không chỉnh chính sách hệ thống để chữa một giả thuyết chưa có bằng chứng.

## 16. Mẫu biên bản đối chiếu luồng phân giải

```text
Host/VM/container:
Thời điểm:
Ứng dụng và cách truy cập:
Tên đầu vào chính xác:
Loại địa chỉ/record mong muốn:

Đường hệ thống:
- libc/NSS có liên quan hay không:
- Dòng hosts trong nsswitch.conf:
- Các action cần chú ý:
- Mục /etc/hosts liên quan:
- /etc/resolv.conf là file hay symlink:
- Stub/resolver cục bộ nếu có:
- DNS/domain theo link nếu có:

Các phép thử:
- Lệnh:
- Tên thực tế và record type:
- Server hoặc nguồn đã chọn:
- Output và trạng thái:
- Address family:
- Phạm vi tiến trình/filesystem:

Ứng dụng:
- Resolver riêng/DoH:
- Proxy:
- Cache hoặc kết nối đang mở:
- Địa chỉ thực tế đã chọn:
- Kết quả kết nối/dịch vụ:

Kết luận:
- Nguồn trả kết quả đã xác nhận:
- Lý do các công cụ khác nhau:
- Điểm còn chưa biết:
- Nguồn cần sửa, nếu có:
- Cách kiểm tra lại:
- Thay đổi lab đã hoàn nguyên:
```

Luồng phân giải chỉ rõ khi biết **ai hỏi, hỏi tên nào, qua nguồn nào và trong môi trường nào**. Với bốn dữ kiện đó, bạn có thể phân biệt override hosts, chính sách NSS, câu trả lời DNS và hành vi riêng của ứng dụng trước khi quyết định sửa đúng lớp.
