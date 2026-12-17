# Quản lý systemd-resolved và kiểm tra bằng resolvectl

## 1. Hiểu đúng thành phần trước khi chữa lỗi DNS

Một máy Ubuntu có thể ping được địa chỉ IP nhưng không truy cập được dịch vụ bằng tên. Người vận hành mở `/etc/resolv.conf`, thấy `127.0.0.53` và cho rằng DNS bị cấu hình sai.

Trong nhiều cấu hình Ubuntu, đây là địa chỉ stub resolver local của systemd-resolved. Nó không phải địa chỉ DNS bên ngoài, cũng không tự chứng minh DNS đã hoạt động. Muốn chẩn đoán phải biết ứng dụng hỏi qua đường nào, resolver chọn DNS server/link nào và server đó trả lời gì.

Sau bài này, bạn có thể:

1. Giải thích vai trò của systemd-resolved, stub listener, NSS và upstream DNS.
2. Đọc trạng thái global/per-link bằng resolvectl.
3. Phân biệt search domain, route-only domain và DNS default route.
4. Kiểm tra tên, loại bản ghi, family và link với phạm vi kết luận phù hợp.
5. Sử dụng cache, statistics và log để hỗ trợ điều tra.
6. Thử cấu hình per-link tạm thời trên VM riêng, rồi hoàn nguyên.
7. Đưa cấu hình bền vững về đúng nguồn quản lý thay vì sửa đầu ra runtime.
8. Phân biệt lỗi phân giải tên với lỗi IP, dịch vụ, ứng dụng hoặc thời gian hệ thống.

Bài lấy Ubuntu làm môi trường thực hành nhưng không giả định mọi máy Ubuntu đều chạy systemd-resolved. Một container, image tối giản hoặc máy có resolver khác có thể dùng mô hình khác. Lệnh và tính năng cũng phụ thuộc phiên bản systemd đang cài.

## 2. Các tầng trong quá trình phân giải tên

### 2.1. Mô hình một máy dùng systemd-resolved

~~~text
Ứng dụng
  ├─ gọi getaddrinfo/NSS
  │    ├─ files / resolve / dns / module khác theo nsswitch.conf
  │    └─ có thể tới systemd-resolved hoặc đường khác tùy cấu hình
  ├─ dùng API của systemd-resolved
  ├─ gửi DNS tới stub local theo resolv.conf
  └─ dùng DNS/DoH riêng của ứng dụng, có thể bỏ qua resolver hệ thống

systemd-resolved
  ├─ nguồn local / bản ghi tổng hợp / hosts theo cấu hình
  ├─ cache
  ├─ policy DNS global và per-link
  └─ truy vấn DNS / LLMNR / mDNS phù hợp

Upstream DNS
  └─ trả dữ liệu DNS hoặc lỗi cho truy vấn
~~~

Sơ đồ mô tả các đường có thể có; không khẳng định một ứng dụng dùng tất cả chúng.

### 2.2. systemd-resolved làm gì?

Đây là dịch vụ phân giải tên cho ứng dụng local, có cache và các khả năng như DNSSEC, LLMNR, mDNS theo cấu hình. Nó nhận thông tin DNS từ nhiều nguồn: global config, backend mạng, DHCP, VPN hoặc thiết lập runtime.

Một DNS server per-link không nhất thiết do người dùng nhập bằng resolvectl. Nó có thể được networkd hoặc NetworkManager cung cấp. Xem mô tả dịch vụ tại [systemd-resolved.service](https://www.freedesktop.org/software/systemd/man/latest/systemd-resolved.service.html).

Dịch vụ không thay thế routing IP tới DNS server, cũng không bảo đảm dịch vụ web đích hoạt động sau khi tìm được IP.

### 2.3. Các địa chỉ loopback không phải upstream

Địa chỉ thường thấy:

~~~text
127.0.0.53
~~~

Đó là stub listener local trong mô hình phổ biến của bài. Upstream có thể là router, DNS nội bộ hoặc DNS do DHCP/VPN cấp; xem chúng bằng `resolvectl status`, không chỉ đọc dòng nameserver của stub.

Tài liệu systemd mới còn mô tả proxy listener `127.0.0.54` với đặc tính khác. Không lấy tài liệu latest để kết luận mọi Ubuntu LTS cũ đều có listener đó. Bài thực hành chỉ dựa vào mô hình đã quan sát trên VM.

### 2.4. NSS và ứng dụng có thể đi đường khác nhau

NSS quyết định cách các hàm phân giải tên của glibc tham khảo các nguồn theo `/etc/nsswitch.conf`. Module `nss-resolve` cho phép đường NSS dùng systemd-resolved. Module `nss-dns` có cách hoạt động khác và có thể gửi DNS qua nameserver trong resolv.conf.

Có thể đọc:

~~~bash
rg -n '^hosts:' /etc/nsswitch.conf
~~~

Nếu không có rg, đọc dòng hosts bằng công cụ sẵn có. Không sửa thứ tự NSS chỉ để khớp một ví dụ.

`resolvectl query` kiểm tra dịch vụ resolved; `getent ahosts` kiểm tra một đường NSS thường dùng. Hai công cụ liên quan nhưng không hoàn toàn tương đương. Thông tin về module có tại [nss-resolve](https://www.freedesktop.org/software/systemd/man/latest/nss-resolve.html).

Một trình duyệt dùng Secure DNS/DoH riêng có thể khác cả hai. Khi ứng dụng lỗi nhưng resolvectl thành công, cần xác định đường phân giải thực tế của ứng dụng đó.

## 3. Đọc /etc/resolv.conf mà không sửa mù

### 3.1. Kiểm tra loại tệp và đích symlink

Các lệnh đọc:

~~~bash
ls -l /etc/resolv.conf
readlink /etc/resolv.conf
readlink -f /etc/resolv.conf
cat /etc/resolv.conf
~~~

`readlink` có thể không trả đích khi đây là regular file. Đừng coi một lệnh readlink không có output là toàn bộ DNS đã hỏng.

Đọc đích và nội dung thực tế để phân loại mô hình. Không chạy một lệnh tạo symlink ngay từ một giả định chung về Ubuntu.

### 3.2. Các mô hình cần phân biệt

| Dạng quan sát | Ý nghĩa cần xem xét | Hệ quả cho kiểm tra |
|---|---|---|
| Symlink tới `/run/systemd/resolve/stub-resolv.conf` | Client DNS truyền thống thường đi stub resolved, có search domain được xuất | Dùng status để xem upstream/per-link |
| Symlink tới `/run/systemd/resolve/resolv.conf` | Tệp xuất danh sách upstream, không biểu diễn đầy đủ split DNS per-link | Client dùng tệp có thể hỏi upstream trực tiếp |
| Symlink tới tệp static stub được distro cung cấp | Stub local nhưng nội dung/search có thể khác | Kiểm tra cấu hình thực của bản cài |
| Regular file do công cụ khác quản lý | Resolved có thể là consumer trong chế độ tương thích hoặc không nằm trên đường ứng dụng | Xác định chủ quản lý và NSS |
| Symlink hỏng hoặc stub không lắng nghe | Có thể gây lỗi client dùng tệp đó | Khoanh vùng service/listener trước sửa nguồn |

Các chế độ được giải thích tại [systemd-resolved: /etc/resolv.conf](https://www.freedesktop.org/software/systemd/man/latest/systemd-resolved.service.html#/etc/resolv.conf).

### 3.3. Vì sao không ghi nameserver công cộng để thử ngay?

Ghi đè resolv.conf có thể:

- Làm mất đường phân giải tên nội bộ/VPN.
- Bỏ qua policy per-link hoặc stub mà ứng dụng cần.
- Bị backend/công cụ khác tạo lại.
- Che nguyên nhân trong khi tạo thêm một thay đổi khó quy nguồn.

Nếu cần so sánh một upstream cụ thể, dùng phép truy vấn hữu hạn tới DNS lab được phép ở phần chẩn đoán. Không thay DNS của toàn máy bằng một địa chỉ bất kỳ chỉ vì địa chỉ đó được nhiều người biết đến.

Bài không chỉnh `/etc/resolv.conf`, không khóa immutable tệp và không thay trình quản lý resolver.

## 4. Kiểm tra dịch vụ và phiên bản

### 4.1. Các lệnh read-only ban đầu

~~~bash
cat /etc/os-release
resolvectl --version
resolvectl --help
systemctl is-active systemd-resolved.service
systemctl status systemd-resolved.service --no-pager
~~~

Nếu resolvectl không tồn tại hoặc service không có, xác định mô hình mạng/resolver đang dùng. Không cài hoặc bật dịch vụ khác chỉ để buộc máy giống bài.

Một service active chưa chứng minh upstream trả lời đúng. Ngược lại, một ứng dụng có thể phân giải được bằng nguồn khác khi service resolved không active.

### 4.2. Đọc log có giới hạn

~~~bash
sudo journalctl -b -u systemd-resolved.service --no-pager -n 100
~~~

Chọn boot và khoảng thời gian liên quan. Không lấy lỗi từ một boot trước để giải thích một sự cố mới nếu chưa có liên hệ.

Log có thể cho biết lỗi kết nối server, validation hoặc listener. Nhưng không phải mọi query đều được ghi ở log mặc định. Không thấy tên trong journal không tự chứng minh không có truy vấn.

Lab không yêu cầu đổi log level. Nếu cần debug sâu hơn, đó là thao tác riêng phải giới hạn thời gian và bảo vệ tên nội bộ có thể xuất hiện trong log.

### 4.3. Quan sát listener khi câu hỏi liên quan stub

~~~bash
sudo ss -luntp
~~~

Đọc entry loopback/port liên quan và process sở hữu. Không chỉ tìm số 53 ở bất kỳ địa chỉ nào rồi kết luận stub đúng.

Dịch vụ DNS khác có thể chiếm cổng hoặc listener bị cấu hình tắt. Cần đối chiếu với mode resolv.conf và cấu hình resolved, không tự kill process để giải phóng cổng.

### 4.4. Các command mới không có trên mọi LTS

| Lệnh/option | Vai trò | Cách dùng trong bài |
|---|---|---|
| `status`, `query`, `dns`, `domain` | Quan sát và thiết lập per-link cơ bản | Kiểm tra help của bản cài |
| `statistics`, `flush-caches` | Quan sát cache/counter, xóa cache local | Chỉ flush khi cần và trên lab |
| `--cache=no` | Bỏ qua cache của resolved cho query theo hỗ trợ | Tùy chọn, không bắt buộc lab |
| `monitor` | Dòng query local liên tục | Chỉ nếu bản cài có và giới hạn thời gian |
| `show-cache` | Nội dung cache theo scope | Không giả định có trên bản cũ |
| `show-server-state` | Trạng thái chi tiết server | Không dùng như yêu cầu mọi Ubuntu |

Đọc `man resolvectl` trên chính máy. Tài liệu Ubuntu theo bản phát hành hỗ trợ đối chiếu, ví dụ [resolvectl của Ubuntu 24.04 LTS](https://manpages.ubuntu.com/manpages/noble/man1/resolvectl.1.html). Không nâng cấp systemd giữa buổi lab chỉ để có một lệnh mới.

## 5. Đọc resolvectl status

### 5.1. Tổng thể và từng link

~~~bash
resolvectl status
resolvectl status enp1s0
~~~

Tên NIC là ví dụ; chọn từ `ip -br link` của fixture. Status không cần quyền root trong trường hợp thông thường.

Có thể đọc từng nhóm:

~~~bash
resolvectl dns
resolvectl domain
resolvectl default-route
~~~

Khi không truyền giá trị mới, các lệnh này giúp quan sát cấu hình. Khi thêm link và giá trị, chúng trở thành thao tác thay đổi; cần phân biệt trước khi copy lệnh.

### 5.2. Một output giản lược để học cách đọc

~~~text
Global
    resolv.conf mode: stub

Link 2 (enp1s0)
    Current Scopes: DNS
    Protocols: +DefaultRoute ...
    Current DNS Server: 10.92.1.53
    DNS Servers: 10.92.1.53
    DNS Domain: ~.

Link 3 (enp2s0)
    Current Scopes: DNS
    Protocols: -DefaultRoute ...
    Current DNS Server: 10.92.2.53
    DNS Servers: 10.92.2.53
    DNS Domain: ~dept.lab.test
~~~

Đây là mẫu rút gọn để giải thích, không phải output đã chạy. Tên trường, thứ tự và dấu +/- có thể khác theo phiên bản.

| Trường | Cách hiểu | Giới hạn |
|---|---|---|
| Global | Thiết lập ở mức toàn dịch vụ | Không gộp mọi policy per-link thành một danh sách duy nhất |
| Link | DNS gắn với interface | Cần route IP thực sự tới server đó |
| Current Scopes | Scope đang có khả năng phân giải tương ứng | Không chứng minh upstream sống |
| Current DNS Server | Server hiện được chọn cho scope | Không phải cam kết mọi query luôn đi một IP duy nhất |
| DNS Servers | Các server cấu hình cho scope | Không phải các zone nối tiếp tự động |
| DNS Domain | Search/routing domain | Phải đọc dấu `~` và độ cụ thể |
| DefaultRoute | Vai trò default cho DNS theo policy | Khác default route IP |

### 5.3. Current không có nghĩa primary vĩnh viễn

Resolved giữ trạng thái lựa chọn server trong một scope và có thể chuyển server khi gặp lỗi theo cơ chế của nó. Không xem danh sách là “hỏi server 1, nếu NXDOMAIN mới hỏi server 2 cho cùng tên”.

Các server trong cùng scope nên cung cấp góc nhìn zone tương đương theo thiết kế. Trộn một DNS chỉ biết tên nội bộ với một DNS chỉ biết bên ngoài trong cùng list không tạo split DNS đúng.

Nếu yêu cầu là tên thuộc hai miền dùng hai DNS khác nhau, cần domain routing/link scope phù hợp, không dựa vào vị trí đầu/cuối danh sách.

### 5.4. Global DNS và FallbackDNS

Global DNS là một nguồn cấu hình có vai trò trong việc chọn upstream; nó không đơn thuần đứng “thấp hơn mọi per-link DNS” trong mọi trường hợp.

FallbackDNS được dùng khi không có thông tin DNS phù hợp theo cơ chế tài liệu; không phải tên khác của “DNS thứ hai sau khi một server đã biết bị timeout”.

Do đó, thấy Fallback DNS Servers trong status không chứng minh các truy vấn đang dùng chúng. Cần đọc server/domain/link và thử đúng query.

Các thiết lập global và drop-in được mô tả tại [resolved.conf](https://www.freedesktop.org/software/systemd/man/latest/resolved.conf.html).



## 6. Search domain, route-only domain và split DNS

### 6.1. Search domain

Một search domain như:

~~~text
dept.lab.test
~~~

có thể được dùng để hoàn thiện một tên một nhãn trong đường phân giải phù hợp. Ví dụ `printer` được thử thành `printer.dept.lab.test`.

Search domain đồng thời tham gia lựa chọn DNS scope cho tên có suffix tương ứng. Không coi nó chỉ là chuỗi được thêm vào cuối tên.

Hành vi còn phụ thuộc client/NSS: một công cụ DNS thấp tầng có thể không tự làm cùng bước search như API cấp cao. Kiểm tra công cụ và tên đầu vào trước khi so kết quả.

### 6.2. Route-only domain

Một route-only domain có dấu `~`:

~~~text
~dept.lab.test
~~~

Nó giúp định tuyến query của miền đó tới DNS scope tương ứng. Nó **không** tự thêm suffix `dept.lab.test` vào tên ngắn `printer`.

Dấu `~` thuộc cú pháp cấu hình policy, không thuộc hostname cần hỏi. Không chạy query cho tên `~app.dept.lab.test`.

### 6.3. Miền gốc ~.

~~~text
~.
~~~

Đây là route-only root domain, dùng để ưu tiên scope đó cho những query không được một domain cụ thể hơn chọn.

Nếu có:

~~~text
Link A: ~.
Link B: ~dept.lab.test
~~~

thì `app.dept.lab.test` phù hợp miền B cụ thể hơn, còn `app.general.lab.test` có thể dùng A theo fixture không có policy khác.

`~.` không tự vô hiệu hóa những domain cụ thể hơn ở link khác. Không gọi nó là công tắc “mọi DNS chắc chắn chỉ đi qua một interface” khi chưa xem toàn bộ cấu hình.

### 6.4. Chọn domain khớp cụ thể nhất

Ví dụ thiết kế trên giấy:

| Scope | Domain |
|---|---|
| Link A | `~.` |
| Link B | `~dept.lab.test` |
| Link C | `~ops.dept.lab.test` |

Các query:

| Tên | Scope dự kiến theo domain |
|---|---|
| `www.general.lab.test` | A |
| `app.dept.lab.test` | B |
| `db.ops.dept.lab.test` | C |

Độ cụ thể dựa trên suffix/label domain, không phải route metric IP hoặc số thứ tự interface.

Nếu hai link cùng có best matching domain, có thể cả hai scope được tham khảo; không có quy tắc chung rằng link số nhỏ luôn thắng. Muốn tránh gửi tên nội bộ sang scope ngoài ý muốn, phải kiểm tra domain trùng và global config.

Các quy tắc định tuyến query được trình bày tại [systemd-resolved: Protocols and Routing](https://www.freedesktop.org/software/systemd/man/latest/systemd-resolved.service.html#Protocols%20and%20Routing).

### 6.5. DNS default route khác route IP

Hai câu hỏi độc lập:

1. Resolver có chọn DNS scope/link này cho tên cần hỏi không?
2. Kernel có đường IP tới DNS server được chọn không?

`resolvectl default-route enp2s0 no` thay policy DNS của link, không xóa default route IP khỏi kernel.

Tương tự, hạ metric một IP default route không tự làm tất cả tên dùng DNS server của interface đó.

Đọc cả:

~~~bash
resolvectl status enp2s0
ip -4 route get 10.92.2.53
~~~

Lệnh route get chỉ giải thích lookup IP tới server mẫu, không cho biết query domain nào được resolver gửi tới server đó.

### 6.6. Domain khớp không phải fallback theo câu trả lời

Giả sử tên thuộc `dept.lab.test` đã được policy chọn scope B. Nếu DNS B trả NXDOMAIN, không được xem DNS A là nơi tự động thử tiếp chỉ vì A biết “Internet”.

NXDOMAIN là một phản hồi DNS về tên trong góc nhìn server, khác với không liên lạc được server. Thiết kế split DNS phải gán đúng domain và DNS có thẩm quyền/góc nhìn phù hợp.

Nếu server trong scope B không biết một zone cần dùng, hãy sửa cấu trúc zone/forwarding hoặc policy đúng nguồn. Không thêm DNS ngoài vào cùng list để hy vọng tên nội bộ thỉnh thoảng được trả đúng.

### 6.7. Các tên đặc biệt cần tách riêng

- `localhost` hoặc hostname local có thể được trả từ nguồn local/tổng hợp.
- Tên có trong `/etc/hosts` có thể được giải quyết không cần upstream.
- Tên một nhãn như `printer` có thể liên quan search domain và LLMNR.
- Tên kết thúc `.local` thường liên quan mDNS theo cấu hình.
- Một FQDN lab như `app.dept.lab.test` giúp thử unicast DNS rõ hơn khi fixture được chuẩn bị.

Không dùng `localhost` làm phép kiểm tra Internet DNS. Không dùng tên `.local` để suy ra unicast DNS hỏng nếu chưa xem mDNS và policy.

Bài dùng `lab.test` cho namespace thử do người quản lý lab cung cấp, không dùng một domain thật của tổ chức khác.

## 7. Truy vấn bằng resolvectl

### 7.1. Query một tên đã biết

~~~bash
resolvectl query app.dept.lab.test
~~~

Ghi lại:

~~~text
Tên đầu vào:
Tên chuẩn hoặc alias được trả:
Address:
Protocol:
Interface/scope nếu được in:
Dữ liệu được xác thực theo output:
Thời gian và lỗi nếu có:
~~~

Cách in cụ thể phụ thuộc bản cài. Không tự điền một interface “chắc phải đúng” khi output chưa cho biết; đối chiếu status và phép thử có kiểm soát.

`resolvectl query` không chỉ là một alias của dig. Nó hỏi đường dịch vụ resolved và có thể sử dụng các nguồn local/cache/protocol phù hợp.

### 7.2. Tách A và AAAA

~~~bash
resolvectl --type=A query app.dept.lab.test
resolvectl --type=AAAA query app.dept.lab.test
~~~

Ở chế độ loại bản ghi thấp tầng này, logic search domain không được áp dụng như query tên một nhãn cấp cao. Dùng FQDN đã biết.

`-4` hoặc `-6` dùng cho phép phân giải địa chỉ theo family:

~~~bash
resolvectl -4 query app.dept.lab.test
resolvectl -6 query app.dept.lab.test
~~~

Chúng không phải lệnh buộc packet truy vấn tới upstream phải đi qua transport IPv4 hoặc IPv6. A record có thể được lấy qua kết nối tới DNS server IPv6, và ngược lại.

Không có AAAA trong fixture IPv4 không tự chứng minh DNS service hỏng. Đọc expected records của tên đang thử.

### 7.3. Truy vấn qua một link cụ thể

~~~bash
resolvectl --interface=enp2s0 query app.dept.lab.test
~~~

Dùng để khoanh vùng per-link khi bản cài hỗ trợ và link có DNS scope thích hợp.

Đây là query có ràng buộc thêm; nó không thay thế phép query bình thường dùng policy toàn hệ thống. Nếu query ép link thành công mà query bình thường sai scope, cần kiểm tra domain routing.

Tùy chọn interface cũng có giới hạn khi cấu hình DNS system-wide được dùng thay per-link. Không coi nó là cơ chế sandbox mọi query. Xem command và options tại [resolvectl](https://www.freedesktop.org/software/systemd/man/latest/resolvectl.html).

### 7.4. Giới hạn protocol để giải thích kết quả

Nếu muốn thử unicast DNS trong fixture phù hợp:

~~~bash
resolvectl --protocol=dns query app.dept.lab.test
~~~

Tùy chọn này giới hạn protocol có thể được dùng; nó không tự tạo DNS server hay link có khả năng truy vấn.

Không bật/tắt LLMNR hoặc mDNS chỉ để làm kết quả giống một mẫu. Trước hết đọc protocol thực tế và mục tiêu của tên cần kiểm tra.

### 7.5. Reverse query

~~~bash
resolvectl query 10.92.2.80
~~~

Một reverse query phụ thuộc dữ liệu PTR/reverse zone tương ứng. Forward A thành công không bảo đảm reverse thành công; hai phép này có dữ liệu và policy riêng.

Nếu fixture không có PTR, ghi “không thuộc tiêu chí” hoặc expected negative theo dữ liệu lab. Không tạo PTR giả trong hosts để che thiếu dữ liệu DNS server.

### 7.6. So sánh với đường NSS

~~~bash
getent ahosts app.dept.lab.test
~~~

Lệnh này giúp kiểm tra đường phân giải qua NSS của hệ thống. Nếu khác resolvectl, xem:

- Dòng `hosts:` và các module NSS có thật.
- Entry trong hosts hoặc nguồn local khác.
- Cách client xử lý search/family.
- Dịch vụ cache khác hoặc namespace của ứng dụng.

getent thành công chưa chứng minh trình duyệt dùng cùng đường. Một chương trình có DNS riêng cần kiểm tra cấu hình và log của chính nó theo phạm vi được phép.

### 7.7. So sánh với truy vấn trực tiếp DNS lab

Nếu dig đã có và được lab cho phép, có thể dùng truy vấn hữu hạn:

~~~bash
dig @10.92.2.53 app.dept.lab.test A +time=2 +tries=1
~~~

Phép thử này hỏi trực tiếp server được nêu. Nó giúp phân biệt upstream có trả dữ liệu với local resolver chọn upstream ra sao.

Nó không kiểm tra đầy đủ policy resolved, NSS hay stub của ứng dụng. “dig @server đúng” và “resolvectl đúng” là hai bằng chứng khác nhau.

Không cài thêm gói hoặc đổi cấu hình máy chỉ để bắt buộc có dig trong bài; resolvectl và bằng chứng manager là phần chính.

## 8. Cache, statistics và log

### 8.1. Cache tồn tại ở nhiều tầng

~~~text
Ứng dụng/browser cache
      ↓
Local resolver/cache khác nếu có
      ↓
systemd-resolved cache
      ↓
Upstream recursive cache
      ↓
Dữ liệu authoritative
~~~

Đây là sơ đồ khái niệm. Một máy có thể không có mọi tầng, và một ứng dụng có thể bỏ qua resolved.

Xóa cache resolved không xóa cache của trình duyệt hay server upstream. Nó cũng không sửa route, domain policy hoặc dữ liệu authoritative sai.

### 8.2. Đọc thống kê trước khi thay đổi

~~~bash
resolvectl statistics
~~~

Đọc nhóm cache/transactions/validation có trên bản cài. Lưu trước-sau nếu muốn quan sát một số query hữu hạn.

Không yêu cầu counter tăng đúng một đơn vị cho mỗi lệnh. Các ứng dụng khác, A/AAAA, CNAME và validation có thể tạo nhiều công việc. Counter toàn dịch vụ không tự chỉ ra ứng dụng gây ra query.

### 8.3. Flush cache khi có mục đích

Trên VM lab riêng, khi cần loại bớt yếu tố cache trước một phép thử:

~~~bash
sudo resolvectl flush-caches
~~~

Lệnh tác động cache local của dịch vụ, không thay cấu hình DNS. Nó có thể làm query tiếp theo cần hỏi lại upstream.

Không flush liên tục trong khi chẩn đoán mà không ghi nhận; bạn sẽ mất dữ kiện và làm số đo khó so sánh. Không restart dịch vụ chỉ để làm một công việc đã có command phù hợp.

### 8.4. Bỏ qua cache cho một query nếu bản cài có hỗ trợ

~~~bash
resolvectl --cache=no query app.dept.lab.test
~~~

Tùy chọn này liên quan cache của resolved cho phép thử đó. Nó không bảo đảm mọi upstream bỏ cache, không bỏ qua local synthetic/hosts theo một lời hứa chung và không chứng minh packet chỉ có một transaction.

Nếu phiên bản không hỗ trợ, có thể dùng flush có kiểm soát trong lab hoặc ghi nhận giới hạn. Không thay đổi DNSSEC hay protocol chỉ để ép “fresh query”.

### 8.5. Reset statistics và server features là các việc khác

| Lệnh | Tác động | Không làm |
|---|---|---|
| `flush-caches` | Xóa cache DNS local dịch vụ | Không xóa policy/server list |
| `reset-statistics` | Đưa các counter thống kê về điểm bắt đầu mới | Không chữa dữ liệu hoặc kết nối |
| `reset-server-features` | Bỏ thông tin capability server đã học để probe lại | Không đổi địa chỉ server |
| Restart service | Làm gián đoạn và khởi động lại dịch vụ theo bản cài | Không phải cách đầu tiên cho mọi lỗi DNS |

Bài chính không cần reset statistics hay server features. Hiểu phạm vi lệnh để không dùng chúng như các nút “sửa DNS” mơ hồ.

### 8.6. Monitor không phải packet capture upstream

Nếu `monitor` có trong help, có thể quan sát ngắn trên VM lab:

~~~bash
resolvectl monitor
~~~

Mở ở console riêng, chạy một query đã biết, rồi dừng bằng Ctrl+C sau khi lấy đủ dữ liệu.

Output là các hoạt động phân giải local theo cơ chế công cụ, không tương đương danh sách mọi packet gửi tới DNS server. Một câu trả lời từ cache có thể xuất hiện; một query có thể dẫn tới nhiều transaction.

Tên truy vấn có thể là thông tin nội bộ. Không để monitor chạy lâu trên máy dùng chung và không công khai toàn bộ output không cần thiết.

### 8.7. DNSSEC, DoT và thời gian

DNSSEC xác thực dữ liệu DNS theo thiết kế/trust anchor; DNS-over-TLS bảo vệ kết nối tới server theo chế độ tương ứng. Hai tính năng không thay thế nhau, và trạng thái authenticated trong một câu trả lời local không có nghĩa đã chứng minh toàn chuỗi DNSSEC Internet.

Nếu DNSSEC/DoT được dùng và có lỗi liên quan thời hạn chữ ký/chứng chỉ, đọc thời gian hệ thống:

~~~bash
timedatectl status
~~~

Sai thời gian có thể là một nguyên nhân cần xem xét. Bài không chỉnh đồng hồ thủ công, không tắt validation toàn máy và không thêm NTA tùy ý để làm query thành công.

Ghi rõ dữ liệu: policy DNSSEC/DoT, lỗi thực tế, đồng hồ và server. Một SERVFAIL không đủ để quy ngay cho thời gian.



## 9. Thử cấu hình per-link tạm thời trên VM riêng

### 9.1. Mục tiêu của lab

Lab kiểm tra:

- Tên thuộc `dept.lab.test` dùng DNS của link B.
- Tên tổng quát ngoài miền đó vẫn dùng DNS của link A.
- Route-only domain không tự tạo search suffix.
- Thay đổi runtime có thể đọc lại và hoàn nguyên.
- Kết quả DNS không được diễn đạt thành kết luận mọi dịch vụ đều hoạt động.

Không dựng DNS server trong bài. Không thay DNS công cộng hoặc VPN đang dùng. Hai DNS server và dữ liệu đã được người quản lý lab chuẩn bị trước.

### 9.2. Fixture bắt buộc

Một VM Ubuntu dùng riêng, có console hypervisor/snapshot và systemd-resolved đang active. Các interface đã được networkd quản lý:

~~~text
Link A enp1s0:
  Host address: 10.92.1.10/24
  DNS A:        10.92.1.53
  DNS domain:   ~.
  Nguồn cấu hình A đã có, không sửa trong lab.

Link B enp2s0:
  Host address: 10.92.2.10/24
  DNS B:        10.92.2.53
  Trước thử: không có DNS server/domain per-link.
  Không DHCP/RA/VPN cấp DNS cạnh tranh trên link B.
~~~

DNS và endpoint được cấp:

| Tên/địa chỉ | Dữ liệu fixture |
|---|---|
| `app.dept.lab.test` | DNS B trả A `10.92.2.80` |
| `printer.dept.lab.test` | DNS B trả A `10.92.2.81` |
| `app.general.lab.test` | DNS A trả A `10.92.1.80` |
| `10.92.1.53` | DNS A, có thể nhận query từ VM theo policy lab |
| `10.92.2.53` | DNS B, có thể nhận query từ VM theo policy lab |

Người quản lý xác nhận record, firewall và đường đi phù hợp. Nếu lab có AAAA/PTR thì dữ liệu expected phải được cấp riêng; bài không tự suy ra chúng từ A record.

Các địa chỉ và tên NIC chỉ dùng khi fixture thật khớp và không trùng mạng khác. Không gán chúng vào máy đang dùng hoặc quét tìm một DNS “có vẻ đúng”.

### 9.3. Điều kiện để dùng revert an toàn trong lab

Link B được giao riêng, baseline không có runtime override cần giữ. Các thiết lập per-link khác phải ở trạng thái baseline đã chốt, không có VPN agent hoặc tiến trình khác cùng thay đổi.

Điều kiện này quan trọng vì `resolvectl revert` reset nhóm thiết lập per-link rộng hơn chỉ hai dòng DNS/domain. Không dùng nó lên một link doanh nghiệp/VPN đang có policy do người khác quản lý.

Nếu link không đáp ứng điều kiện, dừng phần ghi và tiếp tục bài tập bằng dữ liệu mẫu. Không tự xóa thiết lập lạ để tạo một “baseline sạch”.

### 9.4. Thu baseline

~~~bash
resolvectl --version
systemctl is-active systemd-resolved.service
ip -br link
ip -4 -br address
resolvectl status
resolvectl status enp1s0
resolvectl status enp2s0
resolvectl dns enp2s0
resolvectl domain enp2s0
resolvectl default-route enp2s0
resolvectl statistics
~~~

Ghi đầy đủ trạng thái B, gồm DNS servers, domains, default-route và các policy per-link đang có. Ghi tên/version của manager và xác nhận không có bên khác ghi đè.

Đọc IP lookup tới hai DNS server:

~~~bash
ip -4 route get 10.92.1.53
ip -4 route get 10.92.2.53
~~~

Nếu route sai hoặc DNS server không được chuẩn bị, chưa đủ điều kiện thử resolver policy. Không dùng một lệnh resolvectl để chữa một route IP thiếu.

Thử tên tổng quát trước:

~~~bash
resolvectl --type=A query app.general.lab.test
~~~

Kỳ vọng A record của fixture. Nếu baseline này chưa đạt, điều tra trước khi thêm policy B.

### 9.5. Thiết lập runtime theo từng bước

Ba thay đổi trên đúng link B:

~~~bash
sudo resolvectl dns enp2s0 10.92.2.53
sudo resolvectl domain enp2s0 '~dept.lab.test'
sudo resolvectl default-route enp2s0 no
~~~

Dấu nháy giữ chuỗi domain như mong muốn trong shell. Đọc lại sau từng lệnh nếu cần khoanh vùng; dừng nếu lệnh báo lỗi.

Những lệnh này thay trạng thái runtime của resolver theo hỗ trợ bản cài. Chúng không ghi thành Netplan YAML bền vững và có thể bị manager cập nhật lại theo nguồn của nó.

Không thay LLMNR, mDNS, DNSSEC hoặc DoT để làm phép thử khác đi. Lab chỉ thay DNS list, domain list và vai trò default DNS của link B.

### 9.6. Readback runtime

~~~bash
resolvectl status enp2s0
resolvectl dns enp2s0
resolvectl domain enp2s0
resolvectl default-route enp2s0
~~~

Nội dung cần thấy:

~~~text
DNS B: 10.92.2.53
Domain B: ~dept.lab.test
DefaultRoute B: no
~~~

Đó là expected state, không phải output đã thực thi. Nếu DNS list hoặc domain khác, xác định có manager ghi đè hay tên NIC sai; không lặp lệnh vô hạn để tranh quyền với manager.

Không chỉ đọc link B. Đọc A/global để chắc không có cùng best match hoặc một global policy làm thay ma trận ngoài dự kiến.

### 9.7. Query bình thường theo policy

Trên VM lab, có thể flush cache trước một đợt kiểm tra có mục đích:

~~~bash
sudo resolvectl flush-caches
resolvectl --type=A query app.dept.lab.test
resolvectl --type=A query app.general.lab.test
~~~

Ma trận:

| Query | Giá trị mong đợi | Scope theo fixture |
|---|---|---|
| `app.dept.lab.test` | `10.92.2.80` | B, do domain cụ thể hơn |
| `app.general.lab.test` | `10.92.1.80` | A, theo `~.` |
| Query forced B cho tên dept | Cùng dữ liệu DNS B | Phép khoanh vùng per-link |

Ghi protocol/link nếu output in. Cần kiểm tra cả tên dept và tên tổng quát, vì chỉ thấy tên dept thành công chưa chứng minh các tên khác vẫn được xử lý đúng.

Nếu cần khoanh vùng:

~~~bash
resolvectl --interface=enp2s0 --type=A query app.dept.lab.test
~~~

Không lấy forced query này làm phép thay thế duy nhất cho query bình thường; mục tiêu chính là policy tự chọn scope đúng.

### 9.8. Chứng minh route-only không phải search domain

Với chỉ `~dept.lab.test`, tên một nhãn `printer` không tự được thêm suffix bởi domain route-only đó.

Có thể đọc cấu hình để giải thích trước khi thử. Nếu thực hiện query ngắn trên fixture, phải nhớ nó có thể liên quan LLMNR hoặc các search domain khác. Không gán mọi kết quả của `printer` cho DNS B.

Một phép thử search domain riêng trên link B:

~~~bash
sudo resolvectl domain enp2s0 dept.lab.test
resolvectl domain enp2s0
resolvectl query printer
~~~

Fixture không có nguồn local/LLMNR/search khác trả lời tên đó. Kỳ vọng query cấp cao có thể hoàn thiện thành `printer.dept.lab.test` và nhận address đã cấp.

Lệnh domain ở đây **thay danh sách domain runtime cho link** bằng giá trị mới; không phải cộng thêm một dòng vô điều kiện. Không dùng trên link có domain cần giữ.

Không dùng `--type=A query printer` để kết luận search domain không hoạt động, vì khi chỉ định type, logic search được tắt theo công cụ.

Sau phép thử, đưa domain về mục tiêu route-only:

~~~bash
sudo resolvectl domain enp2s0 '~dept.lab.test'
resolvectl domain enp2s0
~~~

Đây là nhánh minh họa riêng. Không giữ search suffix nếu yêu cầu cuối chỉ cần route-only.

### 9.9. So với NSS và upstream

Kiểm tra NSS:

~~~bash
getent ahosts app.dept.lab.test
getent ahosts app.general.lab.test
~~~

Nếu kết quả khác query, đọc NSS/hosts và mode resolv.conf; không sửa tất cả cùng lúc.

Nếu dig đã có, query trực tiếp DNS B như mục 7.7 để phân biệt upstream với resolver routing. Không dùng kết quả trực tiếp để bỏ qua việc đọc status.

Nếu fixture có dịch vụ ở `10.92.2.80`, người quản lý có thể cung cấp phép kiểm tra dịch vụ riêng. DNS A record thành công chưa chứng minh port, TLS hoặc ứng dụng phía đích hoạt động.

### 9.10. Statistics sau query

~~~bash
resolvectl statistics
~~~

Đối chiếu baseline và ghi nhận xu hướng. Không coi một counter cache-hit tăng là bằng chứng duy nhất về scope, và không coi thời gian lần hai ngắn hơn là bảo đảm query từ cache.

Nếu cần dùng `--cache=no`, chỉ dùng khi bản cài hỗ trợ và mô tả đúng cache nào bị bỏ qua. Bài không yêu cầu các counter phải bằng một con số mẫu.

## 10. Hoàn nguyên runtime

### 10.1. Revert đúng link đã được giao riêng

Khi kết thúc nhánh runtime:

~~~bash
sudo resolvectl revert enp2s0
resolvectl status enp2s0
resolvectl dns enp2s0
resolvectl domain enp2s0
resolvectl default-route enp2s0
~~~

Đối chiếu với baseline đã lưu. Theo cơ chế lệnh, revert reset các thiết lập per-interface về mặc định; nó không có nghĩa “khôi phục từ một snapshot bí mật của trạng thái trước lệnh dns”.

Trong fixture B không có DNS/domain trước thử và không có runtime override khác cần giữ, đây là cách hoàn nguyên phù hợp. Trên link do manager cấp dữ liệu, nguồn đó có thể cung cấp lại thiết lập; phải kiểm tra trạng thái thực tế.

### 10.2. Không gán sai kỳ vọng cho revert

Revert không:

- Khôi phục một tệp Netplan bạn đã sửa.
- Xóa một drop-in resolved.conf.
- Trả một DHCP lease cụ thể về giá trị cũ.
- Sửa cache upstream.
- Khôi phục mọi policy VPN bị thay ngoài phạm vi link.

Nếu baseline không trở lại, giữ console và xác định manager/source; không gọi revert trên tất cả interface như bước “dọn sạch”.

### 10.3. Kiểm tra chức năng baseline

~~~bash
resolvectl --type=A query app.general.lab.test
ip -4 route get 10.92.1.53
~~~

B phải không còn custom policy của buổi thử ngoài những gì nguồn baseline có chủ đích. A và chức năng tổng quát vẫn đạt.

Không yêu cầu tên dept tiếp tục phân giải sau khi rút policy B nếu DNS A không có zone đó. Đó là thay đổi expected theo mô hình lab, không tự chứng minh rollback hỏng.

Ghi rõ đã giữ hay đã hoàn nguyên runtime. Không reboot như cách thay thế việc kiểm tra baseline; runtime override có thể mất khi link/service/manager thay đổi nhưng cần biết nguồn bền vững trước mọi boot test.

## 11. Cấu hình bền vững thuộc nguồn nào?

### 11.1. Chọn đúng chủ quản lý

| Nhu cầu | Nguồn nên xem xét |
|---|---|
| DNS per-link của NIC do Netplan/networkd quản lý | Netplan nguồn và khả năng backend tương ứng |
| DNS per-link của profile NetworkManager | Profile/nguồn được NetworkManager quản lý theo tích hợp của bản Ubuntu |
| DNS do VPN cấp | Profile/agent VPN và domain policy được hỗ trợ |
| Policy global của resolved | resolved.conf/drop-in theo thiết kế |
| Thử nghiệm tạm thời | resolvectl runtime trên link riêng |
| VM có cloud-init tạo Netplan | Nguồn hạ tầng hoặc kế hoạch chuyển quyền đã được chốt |

Không ghi cả Netplan, NetworkManager, drop-in global và resolvectl cùng lúc cho một thay đổi nhỏ. Chốt nguồn, thay đúng phần cần thiết và đọc kết quả xuống runtime.

### 11.2. Ví dụ Netplan để phân tích

Fragment của definition link B đã có:

~~~yaml
nameservers:
  addresses:
    - 10.92.2.53
  search:
    - "~dept.lab.test"
~~~

Dấu `~` biểu thị ý đồ route-only khi được Netplan/backend của bản cài hỗ trợ. Phải generate và đọc lại resolvectl để chứng minh kết quả thực tế, không chỉ dựa vào tên khóa `search`.

Đây là fragment, không phải tệp đầy đủ và không tự cung cấp address/route của NIC. Không tạo một tệp phủ thêm lên một definition chưa hiểu.

Các DNS server và search domain của Netplan được mô tả tại [Netplan: DNS Servers and Search Domains](https://netplan.readthedocs.io/en/stable/examples/#how-to-configure-dns-servers-and-search-domains).

### 11.3. DNS từ DHCP/RA không tự biến mất khi thêm static nameserver

Nếu link nhận DNS từ DHCP, thêm nameservers tĩnh có thể cùng tồn tại với dữ liệu động theo backend/policy. Phải xem cấu hình merge và runtime.

Với networkd, `dhcp4-overrides.use-dns: false` là một cơ chế cần đánh giá nếu chủ đích là không dùng DNS DHCPv4. Không áp dụng nó tùy ý cho mọi máy; phải giữ các chức năng hiện có và hiểu ràng buộc khi bật cả DHCP4/6.

RA IPv6 có cơ chế riêng. Không cho rằng dhcp4-overrides hoặc dhcp6-overrides tự quản lý mọi DNS từ RA. Khóa được hỗ trợ tùy Netplan/systemd đang cài. Xem [Netplan YAML: DHCP Overrides](https://netplan.readthedocs.io/en/stable/netplan-yaml/#dhcp-overrides).

Lab chính tránh nguồn DNS động trên B để tập trung vào policy resolver. Nó không yêu cầu tắt DHCP/RA của một mạng đang dùng.

### 11.4. Global drop-in không phải cách tiện để sửa mọi split DNS

Ví dụ một drop-in global về mặt cấu trúc:

~~~ini
[Resolve]
DNS=10.92.1.53
Domains=~.
~~~

Đây chỉ là ví dụ cú pháp để đọc, không phải cấu hình cần tạo trong lab. Nó có tác động toàn dịch vụ và có thể tương tác với per-link domain; không dùng thay cho một VPN profile thiếu domain đúng.

List options có quy tắc tích lũy/reset và drop-in có thứ tự. Đọc cấu hình hiệu lực theo bản cài trước khi sửa, không chỉ thêm một tệp tên lớn.

Với bản có hỗ trợ, có thể đọc:

~~~bash
systemd-analyze cat-config systemd/resolved.conf
~~~

Lệnh này hỗ trợ xem các nguồn cấu hình; không chứng minh runtime per-link từ manager giống hệt file global.

### 11.5. Restart và reload có giới hạn phiên bản

Một thay đổi persistent ở resolver có thể cần cách áp dụng theo tài liệu bản cài. Không giả định mọi systemd-resolved đều hỗ trợ cùng thao tác reload hoặc cùng tín hiệu.

Lab chính không sửa global file và không restart dịch vụ. Nếu có một bài global config riêng, cần backup, cách áp dụng đúng phiên bản, kiểm chứng resolver/stub và khôi phục. Không dùng restart dịch vụ như bước đầu cho một sai domain per-link.



## 12. Quy trình chẩn đoán từ triệu chứng tới nguyên nhân

### 12.1. Đặt câu hỏi cụ thể

Trước khi thay cấu hình, viết:

~~~text
Ứng dụng nào lỗi?
Tên chính xác, có dấu chấm hay là tên một nhãn?
Cần A, AAAA, PTR hay loại bản ghi nào?
Thời điểm bắt đầu và link/VPN nào vừa thay?
Expected answer là gì, do ai xác nhận?
Ứng dụng dùng NSS, stub hay DNS riêng?
Query nào đã thành công và bằng công cụ nào?
Có thay đổi route, DNS source, cache hoặc đồng hồ không?
~~~

“DNS không chạy” quá rộng để chọn một hành động. Một câu như “resolvectl hỏi A của app.dept.lab.test bị timeout sau khi VPN kết nối” giúp chọn đúng scope và dữ liệu.

### 12.2. Thứ tự kiểm tra hợp lý

~~~text
1. Xác định client path và tên/type
2. Kiểm tra service/stub/NSS liên quan
3. Đọc DNS global/per-link/domain/default-route
4. Đối chiếu policy chọn scope cho tên đó
5. Kiểm tra route IP tới DNS server được chọn
6. Thử query resolved có kiểm soát
7. So upstream trực tiếp nếu có công cụ/ủy quyền
8. Xem cache, lỗi validation/transport, log và thời gian
9. Sửa đúng nguồn rồi kiểm chứng cả trường hợp liên quan
~~~

Không cần làm mọi bước khi một bằng chứng đã xác định rõ vấn đề. Nhưng không bỏ qua tầng giữa rồi quy lỗi cho thành phần gần nhất có thể restart.

### 12.3. Phân loại phản hồi

| Kết quả | Cách hiểu ban đầu | Điều cần phân biệt |
|---|---|---|
| Trả đúng address | Phép phân giải đó đạt | Scope, cache, client path và dịch vụ đích |
| NXDOMAIN | Server/góc nhìn được hỏi nói tên không tồn tại | Sai tên, sai zone/server/policy hoặc dữ liệu negative |
| Không có loại record mong muốn | Tên có thể tồn tại nhưng type đó không có | A khác AAAA/PTR; không gọi mọi trường hợp là NXDOMAIN |
| SERVFAIL | Có lỗi xử lý/validation/upstream ở chuỗi | Không đủ để quy ngay cho DNSSEC |
| Timeout | Không có phản hồi hữu ích trong điều kiện thử | Route, firewall, server, protocol và transport |
| Lỗi kết nối service local | Client không tới được resolver API/service | Khác với upstream không trả lời |
| Kết quả từ hosts/local | Nguồn local trả được tên | Chưa chứng minh truy vấn upstream |
| Query ép link đúng, query thường sai | Scope đó có thể hoạt động khi ràng buộc | Policy tự chọn scope có thể sai |

Đọc thông báo thực tế thay vì ép nó vào một mẫu output duy nhất. Một chương trình có thể diễn đạt lỗi DNS theo thông báo riêng.

### 12.4. Bảng khoanh vùng theo triệu chứng

| Triệu chứng | Đọc trước | Hướng điều tra |
|---|---|---|
| Ping IP được, tên lỗi | Tên/type, resolvectl query, status | Phân giải tên riêng với kết nối IP |
| Resolvectl đúng, getent sai | NSS, hosts, mode resolv.conf | Đường client khác nhau |
| Getent đúng, trình duyệt sai | DoH/proxy/cache/profile của ứng dụng | Không sửa resolver toàn máy ngay |
| DNS nội bộ lỗi khi VPN bật | Domain routing/global/per-link và route DNS | Scope trùng, thiếu domain hoặc server không đạt |
| Tên tổng quát lỗi sau thêm link B | `~.`/best match/default-route của mọi link | Domain quá rộng hoặc nguồn global ngoài ý muốn |
| Tên ngắn lỗi, FQDN đúng | Search domain, client và type option | Route-only không tạo search suffix |
| Tên .local khác kỳ vọng | mDNS/LLMNR và domain policy | Không xem như unicast DNS bình thường |
| DNS B trả NXDOMAIN | Query trực tiếp được phép và dữ liệu zone | Không trông chờ DNS ngoài trả tiếp |
| Chỉ AAAA lỗi | Expected AAAA, family/policy | Không có record khác lỗi kết nối IPv6 |
| Có IP nhưng dịch vụ timeout | Route tới IP, port/service và firewall theo quyền | DNS có thể đã hoàn thành nhiệm vụ |
| Runtime DNS mất sau reconnect | Manager/source và vòng đời link | Runtime override chưa được lưu persistent |
| Flush không đổi kết quả sai | Nguồn dữ liệu/policy và upstream cache | Cache local không phải nguyên nhân duy nhất |

### 12.5. Ca chẩn đoán: domain thiếu trên VPN

Dữ liệu:

~~~text
Tên app.dept.lab.test phải dùng DNS B.
DNS B đã có trong link B.
Query ép B trả đúng 10.92.2.80.
Query bình thường đi scope A và trả NXDOMAIN.
Link B không có dept.lab.test hoặc ~dept.lab.test.
~~~

Kết luận hợp lý: DNS B có thể trả tên khi được chọn; policy tự chọn scope đang thiếu domain liên quan theo dữ liệu đã có.

Sửa ở profile/nguồn quản lý B để công bố domain phù hợp, rồi đọc lại status và query bình thường. Nếu chỉ dùng resolvectl để thử, ghi rõ runtime override và không tuyên bố cấu hình bền vững.

Không thêm DNS B vào global list hoặc đổi DNS A ngoài ý muốn để làm tên này tình cờ trả đúng.

### 12.6. Ca chẩn đoán: current server đổi

Dữ liệu:

~~~text
Một scope có DNS 10.92.2.53 và 10.92.2.54.
Current DNS Server chuyển từ .53 sang .54.
Một tên nội bộ chỉ tồn tại ở .53.
~~~

Cần xem cả khả năng server .53 gặp lỗi lẫn sự tương đương zone của hai server. Nếu .54 không có cùng góc nhìn dữ liệu theo thiết kế, list server trong một scope chưa phù hợp.

Không giải quyết bằng cách liên tục ép current server về .53 qua restart. Cần sửa DNS service/zone/forwarding hoặc tách scope đúng yêu cầu.

### 12.7. Ca chẩn đoán: route tới DNS đúng nhưng query timeout

Dữ liệu:

~~~text
resolvectl status chọn DNS B cho domain dept.
ip route get DNS B trả đúng interface.
Query timeout.
~~~

Có thể kết luận lookup IP local tới server phù hợp với thiết kế. Chưa chứng minh packet/response được chuyển hai chiều.

Tiếp theo kiểm tra address/link/neighbor, điều kiện firewall/server và truy vấn trực tiếp được phép. Nếu log có lỗi validation hoặc TLS, đọc policy/thời gian tương ứng. Không tự mở toàn bộ cổng hoặc tắt DNSSEC trước khi biết nguyên nhân.

DNS có thể dùng UDP hoặc TCP theo nhu cầu của transaction. Một phép ICMP tới server thành công không chứng minh tất cả transport DNS đều được cho phép.

### 12.8. Khi nào thay đổi service là hợp lý?

Một service crash, listener không tồn tại dù nguồn mong muốn đúng, hoặc một thay đổi cấu hình global đã có kế hoạch có thể cần thao tác service theo bản cài.

Trước khi làm, cần:

- Lưu trạng thái và log đủ để không mất nguyên nhân.
- Hiểu ứng dụng nào bị ảnh hưởng trong khoảng resolver gián đoạn.
- Có nguồn cấu hình đúng và cách khôi phục.
- Kiểm tra lại cả API, stub và query sau thao tác.

Bài không yêu cầu thực hiện restart trên máy đang dùng. Đây là tiêu chí để chọn hành động từ bằng chứng, không phải lời mời restart mỗi khi query chậm.

## 13. Ghi cấu hình bền vững có kiểm soát

Phần này mô tả quy trình khi một thay đổi persistent đã được phân công riêng. Nó không apply thêm thay đổi sau lab runtime.

### 13.1. Chốt nguồn và phạm vi

Xác định:

~~~text
File/profile được phép sửa:
Chủ quản lý:
NIC/domain/server cần đổi:
Các trường phải giữ:
Nguồn DHCP/RA/VPN có thể cùng cấp DNS:
Mô hình resolv.conf/NSS:
Tiêu chí runtime và sau reconnect/boot:
Backup và console:
~~~

Một địa chỉ DNS chỉ được sử dụng nếu nó thuộc hạ tầng được phép và có góc nhìn dữ liệu phù hợp. Không dùng một server công cộng như bản thay thế mặc định cho DNS nội bộ.

### 13.2. Backup đúng tài sản

Với Netplan nguồn local, backup nguyên file và metadata ra ngoài các thư mục Netplan, so sánh bản backup trước khi sửa.

Với profile hoặc drop-in khác, dùng phương thức backup/export phù hợp cho tài sản đó. Không đánh đồng một ảnh chụp `resolvectl status` với bản backup cấu hình nguồn.

Không ghi một bản backup `.yaml` vào `/etc/netplan` vì nó có thể trở thành nguồn được merge.

### 13.3. Sửa, kiểm tra và áp theo đúng nguồn

Với thay đổi Netplan được phân công, quy trình thường là:

~~~text
Sửa đúng regular file nguồn
  → đọc lại nội dung và merge
  → netplan --debug generate
  → netplan try có console và thời gian kiểm tra
  → đọc resolvectl status/query và chức năng liên quan
  → xác nhận nếu tiêu chí đạt
~~~

Generate không gửi DNS query để kiểm chứng server. Try không tự bảo đảm mọi domain/VPN đã được thử. Ma trận kiểm tra phải gồm tên nội bộ, tên tổng quát và đường ứng dụng cần dùng.

Nếu dùng NetworkManager/VPN profile, quy trình apply/reconnect phải theo manager đó. Không đổi renderer chỉ để dùng lại một nhóm lệnh đã thuộc.

### 13.4. Kiểm chứng vòng đời phù hợp

Tùy yêu cầu, có thể cần thử reconnect, VPN reconnect hoặc boot có kiểm soát trên fixture riêng. Một runtime query đạt không chứng minh dữ liệu đã lưu persistent.

Đọc lại nguồn và runtime sau sự kiện. Nếu manager đặt lại DNS khác, sửa nguồn manager thay vì lặp resolvectl trong script chạy định kỳ.

Một lần reboot thành công cũng chỉ bao phủ phiên bản/nguồn/sự kiện đã thử, chưa chứng minh mọi tương tác với cloud-init hoặc hotplug.

### 13.5. Hoàn nguyên cả nguồn và runtime

Nếu cấu hình persistent không đạt:

1. Khôi phục đúng nguồn đã backup, kiểm tra không có chỉnh sửa cạnh tranh.
2. Đọc/validate lại theo công cụ phù hợp.
3. Áp baseline theo quy trình manager.
4. Kiểm tra trạng thái resolved, query và chức năng baseline.
5. Ghi phần persistence nào đã hoặc chưa được thử.

Không dùng revert như cách khôi phục một file persistent. Không dùng một DNS tạm runtime để che nguồn sai trên đĩa rồi kết thúc báo cáo.

## 14. Bài tập tự kiểm tra

Làm bài trước khi mở hướng dẫn trả lời ở mục 15.

### Bài 1. Stub hay upstream?

`/etc/resolv.conf` có `nameserver 127.0.0.53`. Điều này có chứng minh DNS sai hoặc upstream là loopback không? Cần đọc thêm hai lớp dữ liệu nào?

### Bài 2. Hai client path

`resolvectl query app.dept.lab.test` thành công nhưng `getent ahosts` thất bại. Nêu ba điểm cần kiểm tra trước khi thay DNS server.

### Bài 3. Route-only và search

Phân biệt `dept.lab.test`, `~dept.lab.test` và `~.` trong domain configuration. Khóa nào tự gán địa chỉ IP cho interface?

### Bài 4. Best matching domain

Có ba scope:

~~~text
A: ~.
B: ~dept.lab.test
C: ~ops.dept.lab.test
~~~

Chọn scope cho `www.general.lab.test`, `app.dept.lab.test` và `db.ops.dept.lab.test` theo giả thiết không có policy khác.

### Bài 5. Hai link cùng domain

B và C cùng có `~dept.lab.test`. Có thể khẳng định B thắng vì interface index nhỏ hơn không? Rủi ro nào cần xem xét khi một scope không nên nhận tên nội bộ?

### Bài 6. Hai default route

`resolvectl default-route enp2s0 no` có xóa default route IP trên NIC đó không? Ngược lại, giảm metric IP default route có tự đổi policy query domain không?

### Bài 7. DNS server list

Trong một scope, server 1 chỉ biết zone nội bộ và server 2 chỉ biết các tên khác. Có nên coi đây là cơ chế split DNS/fallback khi server 1 trả NXDOMAIN không? Nêu thiết kế phù hợp hơn.

### Bài 8. Global và fallback

Phân biệt global DNS với FallbackDNS. Vì sao thấy fallback list trong status chưa chứng minh query vừa rồi đã dùng nó?

### Bài 9. A, AAAA và transport

`resolvectl -4 query app.dept.lab.test` có bắt buộc packet DNS tới server dùng IPv4 không? A thành công nhưng không có AAAA có luôn là lỗi resolver không?

### Bài 10. Search domain và type

Bạn cấu hình search domain `dept.lab.test` nhưng chạy `resolvectl --type=A query printer` không cho kết quả mong muốn. Vì sao phép thử đó chưa chứng minh search domain hỏng? Phép query nào phù hợp hơn cho mục tiêu search?

### Bài 11. DNS local thành công

`resolvectl query localhost` thành công ngay cả khi link ngoài không dùng được. Có được xem đây là kiểm chứng upstream DNS không? Hãy chọn tên kiểm tra phù hợp hơn trong fixture.

### Bài 12. Cache ở đâu?

Sau `flush-caches`, trình duyệt vẫn dùng address cũ. Nêu ít nhất ba khả năng không mâu thuẫn với việc flush resolved đã thành công.

### Bài 13. Revert không phải snapshot

Trong một VPN có DNSSEC/domain/default-route riêng, người vận hành chỉ muốn rút một DNS thử nhưng dùng `resolvectl revert`. Vì sao thao tác có thể rộng hơn mục tiêu? Điều kiện nào làm revert phù hợp trong lab bài này?

### Bài 14. Query ép link

Forced query B đúng nhưng query bình thường đi A và sai. Viết một kết luận theo bằng chứng và nêu dữ liệu policy cần đọc tiếp.

### Bài 15. Route get và timeout

Route get tới DNS B đúng, query vẫn timeout. Hãy nêu điều đã chứng minh, điều chưa chứng minh và ba kiểm tra tiếp theo phù hợp.

### Bài 16. Runtime và persistence

Sau khi dùng resolvectl dns/domain, query đạt; sau reconnect DNS cũ trở lại. Có đủ kết luận systemd-resolved không lưu được cấu hình do lỗi không? Cần sửa nguồn nào?

### Bài 17. Monitor và statistics

Monitor hiển thị một query, statistics tăng nhiều transaction. Hai dữ liệu có nhất thiết mâu thuẫn không? Tại sao không dùng số counter làm packet capture?

### Bài 18. Báo cáo đúng giới hạn

Lập ma trận kiểm tra cho lab A/B và viết ba giới hạn kết luận, kể cả khi query dept, general và getent đều thành công.

## 15. Hướng dẫn trả lời — tách khỏi phần đề

### Đáp án bài 1

Không. `127.0.0.53` có thể là stub local theo mô hình đang dùng. Phải đọc mode/đích resolv.conf, trạng thái service/listener và DNS global/per-link trong resolvectl.

Sau đó thử query tên/type đã biết để xem hành vi. Một dòng nameserver không chứng minh upstream hoạt động hay hỏng.

### Đáp án bài 2

Đọc `hosts:` trong nsswitch, các module NSS/hosts liên quan và mode resolv.conf. Kiểm tra client xử lý search/family như thế nào và có nguồn cache/local khác không.

Resolvectl hỏi resolved, còn getent kiểm tra đường NSS. Có thể hai đường chưa được tích hợp như giả định; đổi upstream ngẫu nhiên không giải quyết bản chất đó.

### Đáp án bài 3

Domain không dấu tilde là search domain và tham gia DNS routing. Route-only domain có tilde chỉ tham gia routing tên theo suffix, không thêm suffix cho tên ngắn. `~.` là route-only root, khớp rộng khi không có miền cụ thể hơn.

Không giá trị nào tự gán address cho NIC hoặc tự tạo IP route tới DNS server.

### Đáp án bài 4

Tên general dùng A, tên dept dùng B, tên ops.dept dùng C theo độ cụ thể suffix/label. Không dùng metric route IP để xếp hạng ba domain này.

Điều kiện quan trọng là DNS server của các scope có thật, route tới chúng phù hợp và không có một policy khác làm thay ví dụ.

### Đáp án bài 5

Không. Khi best match trùng ở nhiều scope, có thể nhiều scope được tham khảo theo cơ chế resolver. Interface index nhỏ không phải hợp đồng ưu tiên.

Cần xem nguy cơ tên đi tới scope không mong muốn và góc nhìn dữ liệu không nhất quán. Sửa domain/source của link hoặc VPN đúng thiết kế, không dựa vào một lần trả lời nhanh hơn.

### Đáp án bài 6

Không xóa IP default route. Nó cấu hình link có phù hợp cho những DNS lookup không có domain cụ thể hơn hay không.

Giảm metric IP route tác động lựa chọn đường packet trong ngữ cảnh routing IP, không tự thay domain routing của resolved. Phải kiểm tra cả policy resolver và route tới server.

### Đáp án bài 7

Không nên. Server trong cùng scope cần có góc nhìn zone tương đương theo thiết kế; NXDOMAIN không phải chỉ thị tự tìm một DNS khác chuyên zone khác.

Nếu các miền cần DNS khác nhau, dùng scope/domain routing phù hợp. Nếu cùng scope cần redundancy, chuẩn bị DNS server với dữ liệu/forwarding tương đương và khả năng thay thế theo yêu cầu.

### Đáp án bài 8

Global DNS là cấu hình server mức toàn dịch vụ và có vai trò trong quy tắc chọn query. FallbackDNS là nguồn dự phòng khi không có thông tin DNS phù hợp theo cơ chế của dịch vụ, khác một backup server được tự dùng cho mọi timeout.

Status có thể liệt kê cấu hình chưa được chọn trong query cụ thể. Cần xem domain, scope, current server và query đúng tên để kết luận trong phạm vi phù hợp.

### Đáp án bài 9

Không. `-4` giới hạn address family được yêu cầu ở phép phân giải tên; nó không là lệnh bắt transport tới upstream dùng IPv4.

Nếu fixture không có AAAA, thiếu AAAA có thể đúng dữ liệu. Cần phân biệt expected record, câu trả lời DNS và khả năng kết nối IPv6 của dịch vụ đích.

### Đáp án bài 10

Chỉ định type đưa công cụ vào lookup record thấp tầng và tắt search logic. Do đó, tên một nhãn trong phép đó chưa kiểm chứng mục tiêu search.

Dùng `resolvectl query printer` trong fixture không có nguồn cạnh tranh, rồi đọc tên/suffix và kết quả. Có thể thử FQDN riêng để kiểm tra zone B.

### Đáp án bài 11

Không. Localhost có thể được trả từ nguồn local/tổng hợp mà không hỏi upstream.

Trong fixture, dùng `app.general.lab.test` để kiểm tra scope A và `app.dept.lab.test` để kiểm tra scope B, với expected record đã được quản lý lab cấp. Ghi khả năng cache và không suy ra dịch vụ đích từ một address trả về.

### Đáp án bài 12

Có thể trình duyệt giữ cache riêng, dùng DoH/DNS riêng, hoặc upstream recursive cache còn dữ liệu cũ. Dữ liệu authoritative/zone chưa đổi cũng có thể khiến câu trả lời không đổi.

Flush resolved không xóa các tầng đó và không đổi domain policy. Cần xác định đường client và nguồn dữ liệu trước khi lặp flush.

### Đáp án bài 13

Revert reset nhóm thiết lập per-link rộng hơn DNS list, gồm các policy khác theo cơ chế lệnh. Nó không tự khôi phục một snapshot của VPN trước buổi thử.

Lab chỉ dùng trên link B được giao riêng, baseline không có runtime override cần giữ và không có manager cạnh tranh. Sau revert vẫn phải đọc lại và đối chiếu baseline. Trên VPN thật nên xử lý qua nguồn/profile và kế hoạch khôi phục phù hợp.

### Đáp án bài 14

Một kết luận phù hợp: “DNS scope B trả được tên khi query bị ràng buộc vào B; query bình thường hiện chọn scope khác hoặc policy không phù hợp mục tiêu.”

Đọc domain/search/route-only của B, A và global, best-match trùng, default-route và DNS server per-link. Không gọi toàn bộ DNS B hỏng chỉ từ query bình thường.

### Đáp án bài 15

Đã chứng minh lookup IP local cho địa chỉ DNS B theo input của route get. Chưa chứng minh packet/response đi hai chiều hoặc server xử lý DNS được.

Ba kiểm tra phù hợp là link/address/neighbor, điều kiện server/firewall/transport của fixture và query trực tiếp được phép hoặc log resolver liên quan. Nếu có lỗi DNSSEC/DoT thì xem policy và thời gian theo manh mối, không tắt hàng loạt bảo vệ.

### Đáp án bài 16

Chưa đủ. Resolvectl runtime không đồng nghĩa đã ghi cấu hình persistent của manager. Reconnect có thể khiến manager công bố lại DNS từ profile, DHCP hoặc VPN.

Xác định chủ quản lý và sửa nguồn được hỗ trợ: Netplan local, NetworkManager profile, VPN profile hoặc nguồn hạ tầng. Sau apply/reconnect phải đọc lại runtime và thử query bình thường. Không dùng cron lặp resolvectl để che nguồn sai.

### Đáp án bài 17

Không nhất thiết mâu thuẫn. Một yêu cầu local có thể dẫn tới A/AAAA, CNAME hoặc nhiều transaction/validation; các client khác cũng có thể hoạt động cùng lúc.

Monitor không tương đương packet capture upstream, còn statistics là counter tổng hợp theo bản cài. Dùng chúng để hỗ trợ giả thuyết, không để suy ra số packet hoặc link chính xác mà không có bằng chứng khác.

### Đáp án bài 18

Ma trận tối thiểu:

| Phép thử | Mục tiêu |
|---|---|
| Status A/B/global | DNS/domain/default-route đúng thiết kế |
| Route get DNS A/B | Đường IP local tới server phù hợp |
| Query bình thường tên dept | Đúng record và scope B theo policy |
| Query bình thường tên general | Đúng record và scope A |
| Forced query B khi cần | Khoanh vùng khả năng scope B |
| Query/getent theo client path | So sánh resolved và NSS |
| Revert rồi đọc baseline | Rút đúng runtime change |
| Đọc sau reconnect/boot nếu có yêu cầu | Kiểm chứng persistence riêng |

Ba giới hạn có thể nêu: chưa chứng minh mọi ứng dụng dùng cùng resolver; chưa chứng minh TCP/TLS/service đích; chưa chứng minh IPv6 hoặc persistence nếu chưa thử. Cũng không thể suy ra không có query nào đi scope khác trong mọi tình huống chỉ từ một số query lab.

## 16. Mẫu ghi nhận kết quả

~~~text
Mục tiêu:
  Tên/domain nào:
  Expected type/answer:
  Expected scope/link:
  Client path cần kiểm chứng:

Môi trường:
  Ubuntu/systemd:
  systemd-resolved active:
  Backend/manager:
  Mode và đích resolv.conf:
  Dòng hosts NSS liên quan:
  Console/snapshot:
  DNS servers/records được cấp:

Baseline:
  Global DNS/domain:
  Per-link A:
  Per-link B:
  DNS default-route:
  Address/route tới server:
  DNSSEC/DoT/LLMNR/mDNS liên quan:
  Statistics trước thử:

Thay đổi:
  Runtime command trên link riêng:
  Giá trị đã đọc lại:
  Có nguồn cạnh tranh không:
  Có sửa persistent source không:
  Backup nguồn nếu có:

Kiểm tra:
  Query dept bình thường:
  Query general bình thường:
  Query ép link nếu dùng:
  Query A/AAAA/PTR theo dữ liệu:
  Getent/NSS:
  Query trực tiếp server nếu dùng:
  Cache/monitor/log liên quan:
  Dịch vụ đích: đã/chưa kiểm tra
  Statistics sau thử:
  Sai khác và bằng chứng:

Trạng thái cuối:
  Giữ runtime / đã revert / đã khôi phục nguồn:
  Baseline được đối chiếu:
  Persistence sau reconnect/boot: đã/chưa kiểm tra
  Giới hạn kết luận:
~~~

Đọc resolvectl như một công cụ quan sát policy và kiểm tra đường phân giải tên. Mỗi kết luận cần gắn với tên/type, client path, scope và sự kiện đã thử; từ đó mới chọn đúng nguồn cấu hình cần thay đổi.

