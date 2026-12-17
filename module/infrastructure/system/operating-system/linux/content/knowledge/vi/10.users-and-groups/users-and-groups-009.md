# Kiểm tra người đăng nhập và lịch sử đăng nhập

Khi quản trị Ubuntu, câu hỏi “ai đang dùng máy?” thường xuất hiện cùng câu hỏi “tài khoản này đã đăng nhập lúc nào?”. Hai câu hỏi cần các nguồn dữ liệu khác nhau. Danh sách phiên hiện tại là ảnh chụp tại một thời điểm; lịch sử là những sự kiện còn được lưu; lần đăng nhập gần nhất chỉ là một mốc của mỗi tài khoản.

Bài này thuộc phần **Người dùng và nhóm** của nội dung quản trị hệ điều hành Linux. Môi trường minh họa là máy trạm hoặc máy chủ Ubuntu. Các thao tác tập trung vào quan sát, đối chiếu và diễn giải kết quả, không thay đổi tài khoản hay cấu hình xác thực.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt danh tính của tiến trình, phiên đăng nhập và sự kiện xác thực.
- Sử dụng các công cụ có sẵn để xem phiên hiện tại và lịch sử.
- Chọn đúng công cụ đọc cho nguồn dữ liệu truyền thống hoặc cơ sở dữ liệu mới.
- Đối chiếu thời điểm, tài khoản, terminal và nguồn kết nối mà không suy diễn quá dữ kiện.
- Thực hiện một bài quan sát phiên của chính mình và viết báo cáo có giới hạn rõ ràng.

## 1. Xác định câu hỏi trước khi chạy lệnh

### 1.1. Một tài khoản có thể liên quan đến nhiều đối tượng

Giả sử tài khoản anh đăng nhập SSH hai lần, mỗi lần có một terminal. Máy có thể ghi hai phiên cùng tên anh. Trong một phiên, người dùng chạy một lệnh bằng sudo; tiến trình đó có thể mang UID của root, trong khi phiên gốc vẫn thuộc anh.

Cần tách ba lớp:

| Lớp quan sát | Câu hỏi | Ví dụ |
|---|---|---|
| Danh tính tiến trình | Shell hoặc lệnh đang chạy với UID nào? | whoami, id |
| Phiên hiện tại | Nguồn quản lý phiên đang ghi nhận những phiên nào? | who, w, loginctl |
| Sự kiện trong quá khứ | Nguồn lịch sử đã lưu sự kiện gì? | last, wtmpdb last, nhật ký dịch vụ |

Tên tài khoản không đồng nghĩa với một người vật lý. Hai người có thể cùng dùng một tài khoản dùng chung; một người có thể có nhiều tài khoản. Vì vậy, nên viết “hai phiên của tài khoản anh” thay vì “hai người đăng nhập”.

Một shell con, một cửa sổ terminal mới, một tiến trình nền và một lần xác thực mới cũng không mặc nhiên là cùng một loại sự kiện.

### 1.2. Chọn nguồn theo điều cần biết

| Điều cần biết | Điểm bắt đầu | Giới hạn cần ghi nhớ |
|---|---|---|
| Danh tính của shell hiện tại | whoami và id | Không liệt kê mọi phiên trên máy |
| Các phiên đang được ghi nhận | who, w, loginctl list-sessions | Phạm vi tùy công cụ và cấu hình |
| Những lượt đăng nhập còn trong lịch sử | last hoặc wtmpdb last phù hợp với máy | Phụ thuộc nguồn ghi và thời gian lưu |
| Lần đăng nhập gần nhất của một tài khoản | lastlog hoặc lastlog2 | Không phải toàn bộ dòng thời gian |
| Các lần thử đăng nhập thất bại | lastb nếu được hỗ trợ, nhật ký xác thực | Không phải mọi dịch vụ đều ghi cùng một nguồn |
| Diễn biến xác thực của một dịch vụ | journalctl hoặc nhật ký dịch vụ được cấu hình | Cần chọn đúng dịch vụ, thời gian và quyền đọc |

Không dùng một kết quả duy nhất để trả lời tất cả các hàng trong bảng. Ví dụ, lastlog có một dòng cho anh không chứng minh rằng tài khoản ấy chỉ đăng nhập một lần.

## 2. Ghi nhận môi trường và kiểm tra công cụ

Thực hiện trên máy Ubuntu bạn được phép quan sát:

~~~bash
hostname
date -u '+%Y-%m-%d %H:%M:%S UTC'
whoami
id
tty
command -v who w loginctl last lastb lastlog wtmpdb lastlog2 journalctl
~~~

Ghi lại tên máy, thời điểm thu thập, tài khoản quan sát và đường dẫn các công cụ tìm thấy. Một số tên có thể không xuất hiện trong kết quả command -v. Đó là thông tin về môi trường; không kết luận rằng máy chưa từng có đăng nhập.

Nếu tty báo rằng đầu vào không phải terminal, lệnh có thể đang chạy trong tác vụ tự động hoặc kết nối không cấp PTY. Kết quả ấy không tự chứng minh rằng xác thực đã thất bại.

Trước một tùy chọn chưa quen, đọc trợ giúp hoặc trang man của đúng công cụ đã cài, chẳng hạn:

~~~bash
who --help
loginctl --help
man last
~~~

Chỉ chạy ví dụ tương ứng khi công cụ tồn tại. Nếu man cũng chưa có, dùng trợ giúp sẵn có hoặc tài liệu đúng phiên bản; không cần cài thêm gói để hoàn thành phần quan sát.

Bài học dùng các tên anh và admin trong tình huống giả định. Khi thực hành, thay tên minh họa bằng tài khoản thật được phép kiểm tra. Các địa chỉ 198.51.100.x trong ví dụ là dữ liệu tài liệu, không phải đích để kết nối.

## 3. Quan sát phiên hiện tại với who và w

### 3.1. Đọc who theo từng bản ghi

~~~bash
who
who -H
who -u
who am i
~~~

who -H thêm tiêu đề; who -u cung cấp dạng thông tin người dùng mở rộng. who am i tương ứng với cách gọi -m, tìm thông tin đăng nhập gắn với đầu vào chuẩn. Nó không thay thế whoami. Bản GNU truyền thống mặc định đọc /var/run/utmp khi không chỉ định tệp. Xem [tài liệu who(1)](https://manpages.debian.org/bookworm/coreutils/who.1.en.html).

Ví dụ giả định:

~~~text
anh      pts/0        2026-01-10 09:00 (198.51.100.10)
anh      pts/1        2026-01-10 09:15 (198.51.100.11)
~~~

Diễn giải phù hợp là: “Nguồn này đang liệt kê hai bản ghi cho anh, gắn với pts/0 và pts/1”. Có một tên tài khoản khác nhau, nhưng chưa có căn cứ xác định số người thực tế.

Terminal pts/0 là tên thiết bị terminal giả, không phải UID. Trường nguồn kết nối giúp đối chiếu phiên; trường trống cần được ghi nhận đúng như vậy thay vì tự điền “localhost”.

### 3.2. Dùng w để thêm ngữ cảnh hoạt động

~~~bash
w
w anh
~~~

Các cột thường gặp gồm:

| Cột | Ý nghĩa khái quát |
|---|---|
| USER | Tên đăng nhập |
| TTY | Terminal liên quan |
| FROM | Nguồn kết nối, nếu được hiển thị |
| LOGIN@ | Thời điểm đăng nhập |
| IDLE | Thời gian nhàn rỗi theo cách công cụ xác định |
| JCPU | Thời gian CPU của các tiến trình gắn với terminal theo phạm vi công cụ |
| PCPU | Thời gian CPU của tiến trình hiện tại được chọn |
| WHAT | Dòng lệnh của tiến trình hiện tại được chọn |

Cách trình bày và nguồn thu thập có thể khác giữa phiên bản. Bản procps được mô tả trong [w(1)](https://manpages.debian.org/bookworm/procps/w.1.en.html) sử dụng thông tin phiên và tiến trình để tạo màn hình này.

WHAT là quan sát ở thời điểm chạy lệnh. Nếu nó hiển thị một trình soạn thảo, bạn không thể suy ra mọi lệnh người dùng đã chạy trước đó. IDLE dài cũng chưa đủ để kết luận một người đã rời máy: hãy nêu đúng chỉ số và thời điểm đo.

Không gửi nguyên màn hình w vào nơi công khai khi dòng lệnh có tên dự án, đường dẫn nội bộ hoặc tham số nhạy cảm.

### 3.3. Vì sao who có thể rỗng dù bạn vẫn đang làm việc?

Không phải mọi chương trình đều ghi utmp; nguồn này có thể không phản ánh toàn bộ hoạt động trên hệ thống. Đây là giới hạn được nêu trong [utmp(5)](https://man7.org/linux/man-pages/man5/utmp.5.html).

Ví dụ, một shell trong container, môi trường tối giản hoặc một đường truy cập không ghi nhận phiên theo cơ chế truyền thống có thể không xuất hiện như bạn dự đoán. Cách xử lý là xác nhận môi trường rồi so sánh với nguồn quản lý phiên đang dùng. Không tạo tệp utmp hoặc chỉnh dữ liệu chỉ để làm kết quả giống hình minh họa.

## 4. Quan sát phiên bằng loginctl

Trên máy sử dụng systemd-logind:

~~~bash
loginctl list-sessions --no-pager
~~~

Chọn một ID phiên thực sự xuất hiện trong đầu ra. Không dùng UID, PID hoặc chuỗi pts/0 thay cho ID phiên. Để tránh chạy với giá trị trống, có thể nhập và kiểm tra như sau:

~~~bash
read -r -p 'Nhập ID phiên vừa quan sát: ' session_id
if [ -n "$session_id" ]; then
    loginctl session-status "$session_id" --no-pager
    loginctl show-session "$session_id" \
      -p Id -p Name -p User -p Type -p Class -p Service \
      -p TTY -p Remote -p RemoteHost -p State -p Timestamp \
      --no-pager
fi
~~~

list-sessions liệt kê phiên hiện tại; session-status trình bày trạng thái để con người đọc; show-session lấy các thuộc tính. Xem [loginctl(1)](https://manpages.debian.org/bookworm/systemd/loginctl.1.en.html).

Đối chiếu kết quả với câu hỏi cụ thể:

- Name và User giúp xác định tên tài khoản và UID được ghi nhận.
- Type, Class và Service giúp phân biệt ngữ cảnh của phiên.
- TTY, Remote và RemoteHost là dữ kiện hỗ trợ ghép phiên.
- State là trạng thái do bộ quản lý phiên báo cáo, không phải phép đo người đang gõ bàn phím.

Không buộc số dòng loginctl phải bằng số dòng who. Hãy xem hai nguồn đang mô tả đối tượng nào: phiên đồ họa, phiên SSH, màn hình đăng nhập hoặc loại phiên khác. Một dịch vụ chạy theo người dùng cũng có thể tồn tại ngoài thời gian đăng nhập khi môi trường được cấu hình cho phép.

Nếu loginctl báo không kết nối được bus hoặc không có bộ quản lý phù hợp, ghi lại giới hạn đó. Việc có tệp thực thi loginctl chưa đủ chứng minh systemd-logind đang hoạt động trong môi trường hiện tại.

Trong bài này, chỉ dùng thao tác xem. Các lệnh kết thúc phiên hay người dùng không cần thiết cho việc thu thập bằng chứng.

## 5. Xác định nguồn lịch sử trước khi truy vấn

### 5.1. Không giả định mọi Ubuntu dùng cùng một cơ chế

Phiên bản Ubuntu, các gói được cài và cách tích hợp đăng nhập quyết định dữ liệu nào có sẵn. Một máy có thể còn dùng bộ công cụ truyền thống; máy khác có công cụ dựa trên cơ sở dữ liệu. Một môi trường tối giản có thể thiếu cả hai.

Phân biệt ba việc độc lập:

1. **Có công cụ đọc:** lệnh được tìm thấy trên máy.
2. **Có dữ liệu:** nguồn tương ứng tồn tại, đúng định dạng và đọc được.
3. **Có thành phần ghi:** đường đăng nhập đang dùng thực sự cập nhật nguồn ấy.

Chỉ kiểm tra mục 1 chưa đủ xác nhận mục 2 và 3. Cài công cụ hôm nay không tự tái tạo những sự kiện đã không được lưu từ trước.

Dùng trợ giúp và tài liệu của gói cài trên máy để xác định backend, tức nguồn lưu trữ mà công cụ sẽ đọc. Không chỉ dựa vào tên tệp gần giống nhau. Đặc biệt, một tệp nhị phân wtmp truyền thống và một cơ sở dữ liệu SQLite không thể hoán đổi cho nhau trong lệnh đọc.

### 5.2. Lịch sử truyền thống với last

Khi máy có last truyền thống và nguồn wtmp phù hợp:

~~~bash
last -n 10
last -F -n 10 anh
last --time-format iso -n 10 anh
last -x -n 10
last reboot
~~~

Trong triển khai này, last đọc /var/log/wtmp; tên tài khoản là bộ lọc. -n giới hạn số dòng, -F hiển thị thời gian đầy đủ, định dạng iso kèm múi giờ; -x thêm sự kiện hệ thống. reboot là tên đặc biệt cho sự kiện khởi động. Các tùy chọn cần được đối chiếu với bản cài trên máy. Xem [last(1) và lastb(1)](https://manpages.debian.org/bookworm/util-linux/last.1.en.html).

Một kết quả minh họa giản lược:

~~~text
anh   pts/1   198.51.100.11   ...09:15...   still logged in
anh   pts/0   198.51.100.10   ...09:00... - ...09:20...
~~~

Đây là dữ liệu giả định để học cách đọc, không phải khuôn định dạng đầu ra bắt buộc. Hãy giữ nguyên năm, ngày và múi giờ trong kết quả thật khi lập báo cáo.

Câu kết luận cần chỉ rõ nguồn: “last đang hiển thị một bản ghi bắt đầu lúc 09:15 với trạng thái still logged in”. Sau đó, so sánh với ảnh chụp phiên hiện tại. Một bản ghi chưa có kết thúc không tự chứng minh rằng một người vẫn đang tương tác với máy.

Nếu xuất hiện mô tả liên quan đến crash hoặc thiếu thời điểm đăng xuất, hãy ghi đúng hiện tượng. Không biến một nhãn của trình đọc thành kết luận về nguyên nhân sự cố hay hành vi xâm nhập khi chưa có dữ liệu bổ sung.

### 5.3. Nguồn đã luân chuyển và phạm vi thời gian

Nhật ký có thể được luân chuyển: nguồn đang đọc chứa phần dữ liệu mới hơn; dữ liệu cũ có thể được giữ ở nguồn khác hoặc đã hết hạn lưu. Vì vậy, “không thấy trong 10 dòng mới nhất” khác với “không có trong toàn bộ lịch sử còn lưu”.

Nếu đã xác nhận /var/log/wtmp.1 là **tệp wtmp truyền thống chưa nén**, có thể đọc riêng:

~~~bash
last -f /var/log/wtmp.1 -F -n 10
~~~

-f chọn nguồn khác theo tài liệu last đã dẫn. Không truyền một tệp .gz hay cơ sở dữ liệu wtmpdb vào ví dụ này. Nếu dữ liệu lưu trữ cần một quy trình đọc khác, dùng công cụ phù hợp và ghi rõ nguồn; không thử bằng cách sửa hoặc đổi tên dữ liệu gốc.

Dòng thông báo thời điểm bắt đầu dữ liệu ở cuối kết quả chỉ liên quan đến phạm vi nguồn được đọc. Nó không phải ngày máy được mua, ngày hệ điều hành được cài hay bằng chứng rằng trước đó không có đăng nhập.

Khi so sánh dữ liệu trước và sau nâng cấp, hãy kiểm tra xem nguồn hoặc thành phần ghi có thay đổi hay không. Hai khoảng trống nằm ở hai backend khác nhau cần được báo cáo như hai phạm vi riêng.

### 5.4. Khi máy sử dụng wtmpdb

wtmpdb dùng SQLite và có lệnh con last để đọc lịch sử đăng nhập, đăng xuất và khởi động. Chỉ khi công cụ cùng nguồn dữ liệu tương ứng đã được xác nhận, sử dụng:

~~~bash
wtmpdb last -n 10
wtmpdb last -F -n 10 anh
~~~

Đường dẫn cơ sở dữ liệu và tùy chọn cần theo gói đang cài. Tài liệu gói có thể nêu /var/log/wtmp.db; không lấy đường dẫn đó làm giả định chung cho mọi máy. Xem [wtmpdb(8)](https://manpages.debian.org/unstable/wtmpdb/wtmpdb.8.en.html).

Không dùng các lệnh con ghi, nhập hay luân chuyển dữ liệu trong bài quan sát. Nếu cơ sở dữ liệu chưa có bản ghi, ghi nhận kết quả và kiểm tra phạm vi với người quản trị. Không thay đổi PAM hoặc cơ chế ghi lịch sử để buộc bài thực hành có dữ liệu.

Ví dụ cách ghi nhận trung thực:

> Máy có wtmpdb nhưng truy vấn cho tài khoản đang xét không trả bản ghi trong nguồn hiện tại. Chưa xác nhận đường đăng nhập này đã được tích hợp ghi vào nguồn đó, nên chưa thể kết luận tài khoản chưa từng đăng nhập.

## 6. Xem lần đăng nhập gần nhất với lastlog hoặc lastlog2

### 6.1. lastlog truyền thống

Nếu máy có lastlog:

~~~bash
lastlog -u anh
~~~

Nếu bị từ chối quyền đọc và bạn có quyền quản trị phù hợp, có thể chạy lại cùng truy vấn với sudo. lastlog đọc thông tin lần đăng nhập gần nhất được lưu cho tài khoản, không liệt kê từng lần đăng nhập. Thông báo Never logged in phải được hiểu trong phạm vi nguồn này. Xem [lastlog(8)](https://man7.org/linux/man-pages/man8/lastlog.8.html).

Ví dụ tự dựng:

| Tài khoản | Mốc gần nhất được nguồn ghi nhận |
|---|---|
| anh | 2026-01-10 09:15 UTC |
| dichvu | Không có mốc đăng nhập trong nguồn |

Từ bảng này, bạn không biết anh đã đăng nhập tổng cộng bao nhiêu lần. Với dichvu, bạn cũng chưa biết tài khoản có chạy một tiến trình dịch vụ hay không. Câu hỏi về hoạt động tiến trình cần nguồn quan sát khác.

Tệp lastlog truyền thống có thể là sparse file: kích thước logic nhìn bằng ls -l có thể lớn hơn nhiều dung lượng thực chiếm trên đĩa. Không xóa, cắt ngắn hoặc luân chuyển nó để “sửa” một con số kích thước; đặc điểm này được giải thích trong tài liệu lastlog đã dẫn.

### 6.2. lastlog2

Nếu môi trường dùng lastlog2 và nguồn của nó đã được cấu hình:

~~~bash
lastlog2 -u anh
~~~

lastlog2 cũng phục vụ câu hỏi về lần đăng nhập gần nhất, nhưng dùng cơ sở dữ liệu SQLite. Xem [lastlog2(8)](https://manpages.debian.org/unstable/lastlog2/lastlog2.8.en.html).

Hai công cụ không phải hai phép kiểm tra độc lập cho cùng một cơ sở dữ liệu. Nếu cả hai đều có trên máy, hãy xác định nguồn nào được đường đăng nhập thực tế cập nhật trước khi so sánh.

Chỉ dùng chế độ hiển thị trong bài. Một số tùy chọn của bộ công cụ lastlog có thể xóa hoặc đặt lại bản ghi; đó là thao tác thay đổi bằng chứng, không phải truy vấn.

## 7. Quan sát đăng nhập thất bại

Trên hệ thống có lastb truyền thống và nguồn btmp tương ứng, người có quyền phù hợp có thể chạy:

~~~bash
sudo lastb -n 10
~~~

Theo [tài liệu lastb](https://manpages.debian.org/bookworm/util-linux/last.1.en.html), nguồn mặc định của công cụ truyền thống này là /var/log/btmp. Nếu lệnh hoặc nguồn không có, ghi lại điều đó rồi dùng nhật ký xác thực đã được cấu hình trên máy.

Ví dụ có một lần thử tên admin từ 198.51.100.55. Những điều có thể ghi trong báo cáo là tên đã được thử, thời điểm, nguồn kết nối và kết quả mà nhật ký mô tả. Không suy ra rằng:

- Hệ thống chắc chắn có tài khoản cục bộ tên admin.
- Xác thực thất bại đã tạo một phiên đăng nhập thành công.
- Địa chỉ IP xác định duy nhất một con người.
- Không thấy trong btmp nghĩa là mọi dịch vụ đều không có lỗi xác thực.

Một kết nối có thể đi qua NAT, VPN hoặc máy trung gian. Một dịch vụ có thể ghi sự kiện ở nguồn riêng. Những yếu tố đó giải thích vì sao phải gắn kết luận với phạm vi dữ liệu cụ thể.

Không cố tình nhập sai mật khẩu nhiều lần để tạo dữ liệu thực hành. Hãy dùng bản ghi sẵn có hoặc tình huống giả định của bài, tránh gây khóa tài khoản hay tạo nhiễu cho người vận hành.

## 8. Đối chiếu với nhật ký xác thực

### 8.1. Truy vấn một khoảng thời gian có chủ đích

Trên máy dùng systemd journal, xem các lần khởi động còn có nhật ký:

~~~bash
sudo journalctl --list-boots --no-pager
~~~

Chỉ dùng sudo khi đã được phép đọc nhật ký hệ thống. Cảnh báo không đủ quyền có thể đồng nghĩa kết quả chỉ phản ánh phần bạn được thấy; không bỏ qua cảnh báo rồi coi kết quả là đầy đủ.

Ví dụ sau dành cho máy đã xác nhận dịch vụ SSH ghi vào unit ssh.service:

~~~bash
sudo journalctl -u ssh.service \
  --since '2026-01-10 09:00:00 UTC' \
  --until '2026-01-10 09:30:00 UTC' \
  --utc -o short-iso --no-pager
~~~

Thay khoảng thời gian minh họa bằng khoảng thực tế cần kiểm tra và dùng đúng unit của máy. --since và --until lấy từ mốc bắt đầu trở đi, đến mốc kết thúc trở về trước; hai biên được tính. --utc chuẩn hóa cách hiển thị. Tham khảo [journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

Không thêm -b theo thói quen nếu đang tìm sự kiện trước lần khởi động hiện tại. Danh sách --list-boots chỉ cho biết các lần khởi động còn dữ liệu trong journal đang đọc.

### 8.2. Đọc loại sự kiện thay vì chỉ tìm tên tài khoản

Cùng một tên tài khoản có thể xuất hiện trong nhiều thông điệp:

| Nội dung sự kiện | Câu hỏi cần đặt tiếp |
|---|---|
| Xác thực được chấp nhận | Dịch vụ nào chấp nhận, cho tài khoản nào, từ đâu? |
| Mở phiên | Có thể ghép với sự kiện xác thực hoặc phiên đang xét không? |
| Đóng phiên | Có cùng định danh và ngữ cảnh với phiên đã mở không? |
| Chạy lệnh qua sudo | Đây có phải thay đổi quyền trong một phiên đang có không? |
| Xác thực thất bại | Tên được thử có tồn tại không, và dịch vụ báo kết quả gì? |

Không cộng tất cả các dòng chứa tên anh để đếm số lần đăng nhập. Một lượt truy cập có thể tạo nhiều thông điệp ở các giai đoạn khác nhau.

Cũng không chỉ lọc journal theo UID của tài khoản đích rồi cho rằng đã lấy đủ nhật ký SSH: sự kiện có thể do tiến trình dịch vụ chạy bằng tài khoản khác phát ra. Chọn nguồn dịch vụ và khoảng thời gian trước, sau đó đọc các trường và nội dung liên quan.

Một số máy còn có /var/log/auth.log khi hệ thống ghi nhật ký được cấu hình như vậy. Tệp này có thể không tồn tại. Nếu có, cần xét cả việc luân chuyển, quyền đọc và cách ghi thời gian; không coi sự vắng mặt của riêng tệp đó là sự vắng mặt của mọi nhật ký xác thực.

### 8.3. Chuẩn hóa thời gian khi ghép dữ kiện

Trước khi ghép hai dòng, hãy kiểm tra:

1. Chúng thuộc cùng máy hoặc cùng môi trường cần xét không?
2. Ngày, năm và múi giờ có rõ ràng không?
3. Khoảng thời gian có giao nhau hợp lý không?
4. Tài khoản, terminal, nguồn kết nối hoặc ID liên quan có hỗ trợ phép ghép không?
5. Có khả năng dữ liệu thiếu do giới hạn lưu trữ hoặc quyền đọc không?

Nếu một nguồn ghi giờ địa phương còn báo cáo dùng UTC, cần chuyển đổi có ghi chú. Không chỉ so hai chuỗi “09:15” rồi khẳng định đó là cùng một thời điểm.

Khi đồng hồ hệ thống từng thay đổi, thứ tự hiển thị theo thời gian cũng cần được diễn giải thận trọng. Ghi nhận sự không chắc chắn và tìm thêm ngữ cảnh thay vì tự điều chỉnh các bản ghi gốc.

## 9. Thực hành: theo dõi một phiên của chính mình

### 9.1. Điều kiện và phạm vi

Dùng máy thực hành hoặc máy mà bạn được phép kiểm tra. Cần một tài khoản thông thường đang có và một đường đăng nhập đã hoạt động, chẳng hạn console hoặc SSH đã được cấu hình. Không cần tạo tài khoản, thay đổi nhóm, mở cổng hay sửa cấu hình xác thực.

Giữ một phiên quan sát ổn định nếu phải dùng máy từ xa. Không đóng kết nối quản trị duy nhất. Nếu môi trường không cho mở thêm phiên, thực hiện phần ảnh chụp hiện tại rồi chuyển sang tình huống ở mục 10.

Bài thực hành không yêu cầu cài wtmpdb, tạo tệp wtmp, đổi PAM, bật lưu journal lâu dài hoặc tạo đăng nhập thất bại. Mục tiêu là hiểu dữ liệu đang có.

### 9.2. Bước 1 — Ghi ảnh chụp ban đầu

Chạy:

~~~bash
date -u '+%Y-%m-%d %H:%M:%S UTC'
id
tty
who -H
w
~~~

Nếu loginctl hoạt động, bổ sung:

~~~bash
loginctl list-sessions --no-pager
~~~

Lập bảng ghi chép:

| Thời điểm UTC | Nguồn quan sát | Tài khoản | TTY hoặc ID phiên | Nguồn kết nối | Nhận xét |
|---|---|---|---|---|---|
| Điền từ máy | who hoặc loginctl | Điền từ kết quả | Điền từ kết quả | Giữ đúng dữ kiện có sẵn | Ví dụ: phiên quan sát ban đầu |

Không cần đưa mọi tài khoản của máy vào báo cáo chia sẻ. Chỉ ghi phần liên quan đến bài tập và che dữ liệu cá nhân khi cần.

### 9.3. Bước 2 — Xác định nhánh lịch sử có thể dùng

Từ kết quả kiểm kê công cụ và tài liệu trên máy, chọn nhánh phù hợp:

- last truyền thống và wtmp đúng định dạng.
- wtmpdb last cùng cơ sở dữ liệu đang dùng.
- Chỉ có nhật ký dịch vụ hoặc nguồn quan sát hiện tại.
- Chưa đủ thông tin để xác định backend.

Ghi rõ lý do chọn nhánh. Ở nhánh đã xác định, xem một mẫu nhỏ của tài khoản thực hành trước khi mở phiên mới. Nếu có lastlog hoặc lastlog2 phù hợp, ghi mốc gần nhất trước thử nghiệm.

Không chạy đồng loạt các công cụ rồi chọn kết quả đẹp nhất. Một công cụ không đọc được nguồn phải được ghi nhận bằng lỗi hoặc giới hạn của nó.

### 9.4. Bước 3 — Mở một phiên đăng nhập riêng khi điều kiện cho phép

Dùng đường đăng nhập thông thường đã được cho phép để mở thêm một phiên của chính tài khoản thực hành. Ghi thời điểm mở và chạy trong phiên thử:

~~~bash
date -u '+%Y-%m-%d %H:%M:%S UTC'
whoami
tty
~~~

Từ phiên quan sát, chạy lại who, w và loginctl nếu có. Chọn phiên phù hợp trong danh sách rồi xem chi tiết bằng ID thực.

Đối chiếu bằng nhiều dữ kiện: tài khoản, thời gian, terminal và nguồn kết nối. Không yêu cầu ID logind phải trùng tên terminal.

Mở thêm cửa sổ terminal trong cùng desktop có thể chỉ tạo một PTY trong phiên đồ họa đang tồn tại. Tương tự, dùng sudo -iu để lấy shell với quyền tài khoản khác không chứng minh một lần đăng nhập từ bên ngoài đã xảy ra. Nếu bạn chỉ thực hiện các thao tác ấy, hãy ghi đúng loại thao tác thay vì gọi đó là một lần đăng nhập mới đã được xác nhận.

### 9.5. Bước 4 — Kết thúc đúng phiên thử và quan sát lại

Trong chính shell thử, khi không có công việc cần giữ, thoát bình thường:

~~~bash
exit
~~~

Trở lại phiên quan sát và chụp lại danh sách phiên. Sau đó kiểm tra lịch sử theo nhánh đã xác định. Nếu có mốc mới, đối chiếu nó với thời gian bạn đã ghi.

Kết quả học tập không phụ thuộc vào việc mọi công cụ đều tăng đúng một dòng. Điều cần giải thích là:

- Nguồn nào đã thấy phiên thử?
- Nguồn nào không thấy hoặc không có dữ liệu?
- Sau khi thoát, nguồn hiện tại thay đổi ra sao?
- Nguồn lịch sử có thể hiện thời điểm bắt đầu và kết thúc không?
- Nếu lần đăng nhập gần nhất thay đổi, mốc ấy có còn sau khi phiên đã kết thúc không?

Nếu kết quả chưa rõ, ghi “chưa xác định” kèm bằng chứng đã có. Không xóa bản ghi, chạy lại hàng loạt phiên hay thay đổi hệ thống để tạo đầu ra mong muốn.

### 9.6. Bước 5 — Viết nhận xét có thể kiểm chứng

Một nhận xét tốt có dạng:

> Tại thời điểm thu thập đã ghi trong bảng, nguồn quản lý phiên liệt kê một phiên của tài khoản thực hành phù hợp với TTY và thời gian vừa mở. Sau khi thoát shell thử, nguồn này không còn liệt kê phiên đó. Nguồn lịch sử đang dùng có/không có bản ghi tương ứng; giới hạn quan sát được mô tả riêng.

Thay các lựa chọn bằng kết quả thật. Không chép câu mẫu như thể mọi máy đều cho cùng kết quả.

Nếu không mở được phiên riêng, bạn vẫn hoàn thành phần kiểm kê, ảnh chụp và giới hạn. Dùng tình huống tiếp theo để luyện phân biệt dữ liệu hiện tại với dữ liệu lịch sử.

## 10. Bài tập tình huống

Các dữ kiện dưới đây là giả định độc lập với máy thực hành. Toàn bộ thời gian đã được chuẩn hóa sang UTC. Không kết nối đến các địa chỉ trong tình huống.

Tại thời điểm chụp **2026-01-10 09:30 UTC**, bộ dữ liệu học tập cho tài khoản anh gồm đúng hai bản ghi phiên đăng nhập thành công:

| Nhãn phiên trong bài | Tài khoản | Terminal | Nguồn kết nối | Bắt đầu | Kết thúc theo bản ghi |
|---|---|---|---|---|---|
| A | anh | pts/0 | 198.51.100.10 | 09:00 UTC cùng ngày | 09:20 UTC cùng ngày |
| B | anh | pts/1 | 198.51.100.11 | 09:15 UTC cùng ngày | Chưa có bản ghi kết thúc |

Các nhãn A và B chỉ là ký hiệu trong đề bài, không phải ID để truyền vào loginctl.

Dữ kiện bổ sung:

- Ảnh chụp nguồn phiên hiện tại lúc 09:30 chỉ liệt kê phiên B cho tài khoản anh. Bỏ qua phiên của người quan sát khi trả lời các câu đếm.
- Nhật ký xác thực có một lần thử thất bại lúc 09:24, dùng tên admin, từ 198.51.100.55.
- Nguồn lần đăng nhập gần nhất của anh hiển thị 09:15 UTC cùng ngày.
- Đề không cung cấp thông tin về việc tài khoản admin có tồn tại hay không, lịch sử trước ngày này hoặc danh tính người điều khiển kết nối.

### Yêu cầu

1. Trong bộ dữ liệu thành công của đề, có bao nhiêu phiên và bao nhiêu tên tài khoản khác nhau?
2. Ảnh chụp hiện tại cho biết có bao nhiêu phiên của anh lúc 09:30?
3. Khoảng thời gian từ 09:15 đến trước 09:20 cho thấy điều gì về hai bản ghi thành công?
4. Có thể dùng dòng mốc 09:15 trong nguồn lần đăng nhập gần nhất để kết luận anh chỉ đăng nhập một lần không?
5. Lần thử admin lúc 09:24 có làm tăng số phiên thành công không? Nó chứng minh điều gì về sự tồn tại của tài khoản admin?
6. Có thể khẳng định hai địa chỉ của anh là hai người khác nhau không?
7. Nếu chỉ được thấy bản ghi B chưa có kết thúc, nhưng thiếu ảnh chụp hiện tại, bạn phải giảm mức khẳng định như thế nào?
8. Viết một đoạn báo cáo tối đa bốn câu, nêu thời điểm, số phiên đang được ghi nhận, lịch sử trong đề và một giới hạn.

## 11. Hướng dẫn tự đối chiếu

Phần này tách khỏi đề bài. Hãy hoàn thành câu trả lời trước khi đọc.

### 11.1. Đối chiếu bài quan sát trên máy

Không có một bộ số dòng cố định cho mọi môi trường Ubuntu. Bài làm đạt yêu cầu khi bạn:

1. Ghi được thời điểm, máy và tài khoản quan sát.
2. Phân biệt được danh tính shell với danh sách phiên.
3. Chỉ ra công cụ có sẵn và nguồn nào thực sự đã đọc.
4. Nếu mở phiên riêng, ghép phiên dựa trên dữ kiện quan sát thay vì đoán ID.
5. Mô tả riêng kết quả trước, trong và sau phiên thử.
6. Nêu giới hạn khi nguồn không có, không đủ quyền hoặc chưa xác định cơ chế ghi.

Nếu lastlog vẫn giữ mốc đăng nhập sau khi bạn thoát, điều đó phù hợp với câu hỏi “lần gần nhất được ghi nhận là khi nào”. Nó không có nghĩa nguồn ấy đang xác nhận một phiên còn mở.

Nếu một terminal mới không tạo thêm phiên logind, hãy giải thích quan hệ giữa terminal và phiên trong môi trường đã quan sát. Không đánh dấu bài thất bại chỉ vì số dòng không tăng theo dự đoán.

### 11.2. Đáp án tình huống

**Câu 1:** Có hai bản ghi phiên thành công, A và B, cùng một tên tài khoản anh. Con số này chỉ áp dụng cho bộ dữ liệu đề đã cho, không phải tổng số lần đăng nhập trong suốt thời gian tồn tại của tài khoản.

**Câu 2:** Ảnh chụp lúc 09:30 ghi nhận một phiên của anh: B. Kết luận này có thời điểm và nguồn xác định.

**Câu 3:** Hai khoảng thời gian phiên giao nhau từ 09:15 đến trước 09:20. Theo dữ kiện lịch sử, tài khoản anh có hai phiên cùng tồn tại trong khoảng đó. Đây vẫn là số phiên của tài khoản, chưa phải số người.

**Câu 4:** Không. Nguồn lần đăng nhập gần nhất chỉ giữ mốc mới nhất theo chức năng của nó. Mốc 09:15 không phủ định bản ghi A lúc 09:00.

**Câu 5:** Không tăng số phiên thành công. Đề chỉ cho biết có một lần thử thất bại với tên admin; chưa có căn cứ kết luận tài khoản ấy tồn tại hoặc đăng nhập thành công.

**Câu 6:** Không. Hai nguồn kết nối khác nhau là hai dữ kiện mạng, chưa đủ ánh xạ tới hai con người.

**Câu 7:** Chỉ nên nói nguồn lịch sử chưa ghi nhận kết thúc của B hoặc trình đọc đang biểu diễn B là chưa kết thúc. Muốn khẳng định hiện tại còn phiên nào, cần ảnh chụp nguồn phiên hiện tại và thời điểm quan sát.

**Câu 8 — ví dụ báo cáo:**

> Tại 2026-01-10 09:30 UTC, ảnh chụp nguồn phiên hiện tại trong đề ghi nhận một phiên của tài khoản anh, tại pts/1. Bộ dữ liệu lịch sử có hai phiên thành công của anh, trong đó phiên A kết thúc lúc 09:20. Nhật ký còn có một lần thử thất bại với tên admin lúc 09:24, không được tính là phiên thành công. Các dữ kiện này chưa xác định số người thực tế hoặc toàn bộ lịch sử trước khoảng được cung cấp.

## 12. Các lỗi diễn giải thường gặp

| Cách kết luận vội | Cách diễn giải có căn cứ hơn |
|---|---|
| whoami in root nên phiên gốc thuộc root | Lệnh đang chạy với danh tính root; cần xem riêng thông tin phiên |
| Có ba dòng nên có ba người | Có ba bản ghi trong nguồn đang đọc; cần phân biệt phiên, tài khoản và người |
| who rỗng nên không ai truy cập | Nguồn của who không liệt kê bản ghi trong lần đọc này; cần kiểm tra phạm vi |
| last không có nên máy chưa từng đăng nhập | Công cụ không có sẵn; chưa có kết luận về lịch sử |
| last -n 10 không thấy tên nên tên đó chưa từng dùng | Không thấy trong mẫu giới hạn này; cần xét bộ lọc và thời gian lưu |
| lastlog có một dòng nên có một lần đăng nhập | Dòng đó là lần gần nhất được nguồn ghi nhận |
| still logged in chắc chắn là người còn ngồi máy | Cần đối chiếu nguồn phiên hiện tại; bản ghi chưa kết thúc chưa đo được hoạt động con người |
| Không có auth.log nên không có nhật ký xác thực | Cần xác định journal hoặc nơi dịch vụ được cấu hình ghi |
| Một IP lạ chứng minh bị xâm nhập | Cần đối chiếu nguồn kết nối với bối cảnh và các sự kiện khác |
| Lọc tên tài khoản trong mọi dòng rồi đếm | Cần phân loại sự kiện và ghép các dòng thuộc cùng lượt truy cập |

Các công cụ ở bài này hỗ trợ vận hành và chẩn đoán; một nguồn cục bộ riêng lẻ không chứng minh toàn bộ hoạt động của hệ thống. Thiếu quyền đọc, hết hạn lưu, cấu hình ghi khác nhau hoặc nguồn đã bị thay đổi đều ảnh hưởng đến mức kết luận có thể đưa ra.

Trong quá trình tìm hiểu, không sửa cơ sở dữ liệu đăng nhập, xóa log, cắt ngắn tệp hoặc dọn journal. Những thao tác bảo trì đó là công việc khác với việc quan sát một tình huống.

## 13. Mẫu báo cáo kết quả

Có thể dùng mẫu ngắn sau:

~~~text
Máy/môi trường:
Thời điểm thu thập và múi giờ:
Tài khoản quan sát, quyền đọc:
Câu hỏi cần trả lời:
Công cụ, phiên bản và nguồn dữ liệu:
Bộ lọc tài khoản/dịch vụ/thời gian:
Phạm vi dữ liệu còn lưu hoặc chưa xác định:
Phiên hiện tại được ghi nhận:
Lịch sử thành công liên quan:
Sự kiện thất bại liên quan:
Dữ kiện đã đối chiếu:
Kết luận trong phạm vi quan sát:
Điều chưa thể xác định:
~~~

Chỉ đưa vào báo cáo những trường phục vụ mục đích đã được cho phép. Khi chia sẻ, thay tên tài khoản, địa chỉ mạng hoặc dòng lệnh nhạy cảm bằng ký hiệu nhất quán, đồng thời giữ nguyên quan hệ giữa các phiên và các mốc thời gian để người đọc vẫn kiểm tra được lập luận.
