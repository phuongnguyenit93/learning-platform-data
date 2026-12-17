# Quy trình xác định triệu chứng, phạm vi, thay đổi gần nhất và giả thuyết

## Mục tiêu và môi trường

Sau bài này, bạn có thể chuyển một phản ánh như “máy Linux bị lỗi” thành một vấn đề đo được; khoanh vùng phần bị ảnh hưởng; dựng dòng thời gian thay đổi; và chọn phép kiểm tra có thể xác nhận hoặc bác bỏ từng giả thuyết.

Môi trường minh họa là Ubuntu có systemd trên máy ảo hoặc máy chủ do bạn được phép quản trị. Các lệnh được dùng để chẩn đoán hệ thống được ủy quyền, không phải dò tìm máy khác. Với container hoặc môi trường không chạy systemd làm trình quản lý hệ thống, phải dùng công cụ tương ứng thay vì mặc định rằng mọi lệnh `systemctl` đều áp dụng.

Đây là bài về **cách lập luận**, không phải danh sách lệnh sửa mọi lỗi. Cùng quy trình có thể áp dụng cho máy trạm mất âm thanh, máy chủ không khởi động được dịch vụ, lỗi cài gói APT/Snap, cấu hình Netplan hoặc sự cố sau nâng cấp LTS.

> Nguyên tắc: ghi nhận trước khi thay đổi; phân biệt điều đã quan sát với điều suy đoán; mỗi phép thử phải trả lời một câu hỏi.

## 1. Phân biệt triệu chứng, ảnh hưởng, giả thuyết và nguyên nhân

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Triệu chứng | Ta trực tiếp thấy điều gì khác kỳ vọng? | Truy cập trang báo cáo nhận HTTP 502 |
| Ảnh hưởng | Người dùng hoặc công việc nào bị gián đoạn? | Nhân viên không xem được báo cáo, các trang khác vẫn dùng được |
| Phạm vi | Lỗi xuất hiện và không xuất hiện ở đâu? | Chỉ dịch vụ báo cáo trên `app-01`; SSH vào máy vẫn được |
| Giả thuyết | Cơ chế nào có thể tạo ra những quan sát đó? | Tiến trình API không khởi động vì đường dẫn làm việc sai |
| Nguyên nhân được xác nhận | Có bằng chứng nối cơ chế lỗi với triệu chứng và kết quả kiểm chứng không? | Cấu hình trỏ đến thư mục không tồn tại; sửa đúng đường dẫn giúp dịch vụ và đường truy cập ban đầu hoạt động lại |

“HTTP 502” là dữ kiện đầu vào, chưa phải bằng chứng Linux bị hỏng. “Vừa nâng cấp nên chắc do kernel” là giả thuyết, chưa phải kết luận.

Cũng cần tách ba kết quả:

- **Giảm ảnh hưởng:** đưa người dùng sang một máy còn tốt.
- **Khôi phục:** đưa dịch vụ đang lỗi trở lại trạng thái sử dụng được.
- **Ngăn tái diễn:** sửa quy trình hoặc điều kiện đã làm lỗi lọt vào hệ thống.

Một lần khởi động lại có thể khôi phục dịch vụ mà chưa giải thích được nguyên nhân.

## 2. Quy trình làm việc tổng thể

~~~text
Xác nhận quyền và mức ảnh hưởng
              |
              v
Mô tả triệu chứng bằng dữ kiện
              |
              v
Khoanh vùng lỗi / vùng còn tốt
              |
              v
Dựng dòng thời gian và rà thay đổi
              |
              v
Lập giả thuyết có dự đoán
              |
              v
Chọn một phép thử ít rủi ro, có khả năng phân biệt
              |
              v
Đối chiếu kết quả với dự đoán
     | chưa đủ                 | đủ bằng chứng
     v                         v
Cập nhật giả thuyết       Khắc phục có kiểm soát
                               |
                               v
                  Kiểm chứng, theo dõi, ghi nhận
~~~

Quy trình không nhất thiết tuyến tính. Một log mới có thể buộc bạn điều chỉnh phạm vi hoặc dòng thời gian. Điều quan trọng là cập nhật ghi chép, không âm thầm đổi giả thuyết rồi nhớ nhầm rằng mình đã biết từ đầu.

Nếu ảnh hưởng lớn, ưu tiên phương án khôi phục đã được phê duyệt và có thể hoàn tác. Có thể điều tra sâu sau, nhưng nên giữ lại trạng thái và bằng chứng cần thiết trước khi khởi động lại hoặc triển khai lại.

## 3. Bước 1: Viết một mô tả triệu chứng có thể kiểm chứng

### 3.1. Bộ câu hỏi tối thiểu

1. Thao tác nào thất bại? Với đầu vào nào?
2. Kết quả đúng phải là gì?
3. Kết quả thực tế là gì? Giữ nguyên thông báo lỗi, mã trạng thái hoặc mã thoát.
4. Quan sát xảy ra lúc nào, theo múi giờ nào?
5. Lỗi luôn xảy ra hay thỉnh thoảng? Tần suất được đo hay chỉ ước lượng?
6. Lần cuối biết chắc còn tốt là lúc nào?
7. Có cách tái hiện an toàn không?

Mô tả yếu:

> Server chậm từ sáng, chắc thiếu RAM.

Mô tả tốt hơn:

> Từ 09:10 đến 09:20 UTC, ba lần tải trang báo cáo trên app-01 đều mất hơn 10 giây, trong khi trước đó tác vụ thường hoàn thành dưới 2 giây. Các trang không truy vấn báo cáo vẫn phản hồi bình thường. Chưa xác định thành phần gây chậm.

Các số đo trong ví dụ là dữ kiện giả định của tình huống, không phải ngưỡng chuẩn cho mọi ứng dụng.

### 3.2. Tái hiện không được làm lỗi nghiêm trọng hơn

Chọn thao tác chỉ đọc, dữ liệu thử và số lần thử nhỏ. Không tái hiện lỗi thanh toán bằng giao dịch thật hoặc lặp một tác vụ ghi dữ liệu nếu chưa biết tác vụ có thể tạo bản ghi trùng hay không.

Nếu chưa có phép thử an toàn, dùng log và số liệu đã thu thập. Ghi “chưa tái hiện chủ động” thay vì suy ra “không có lỗi”.

## 4. Bước 2: Khoanh vùng bằng các đối chứng

Đừng chỉ hỏi “cái gì hỏng?”. Hãy hỏi thêm “cái gì giống nó nhưng vẫn tốt?”.

| Trục so sánh | Đối chứng có ích | Điều cần thận trọng |
|---|---|---|
| Máy | Cùng dịch vụ trên máy A lỗi, máy B tốt | Hai máy có thật sự cùng phiên bản và cấu hình không? |
| Người dùng | Một tài khoản lỗi, tài khoản khác tốt | Có khác quyền, nhóm hoặc dữ liệu đầu vào không? |
| Dịch vụ | API báo cáo lỗi, SSH và dịch vụ khác tốt | SSH hoạt động không chứng minh API hoặc ổ dữ liệu khỏe |
| Đường truy cập | Kiểm tra ngay trên máy và từ phía người dùng | Hai phép thử có cùng giao thức, cổng và yêu cầu không? |
| Thời gian | Trước thay đổi tốt, sau thay đổi lỗi | Cùng thời điểm còn sự kiện nào khác? |
| Đầu vào | Một loại tệp lỗi, tệp nhỏ khác không lỗi | Khác biệt nằm ở kích thước, định dạng hay nội dung? |

### 4.1. Chỉ thay một yếu tố trong mỗi đối chứng

Nếu vừa đổi máy, đổi tài khoản và đổi phiên bản ứng dụng, kết quả tốt hơn không chỉ ra yếu tố nào quan trọng.

Ví dụ với một dịch vụ mạng:

~~~text
Phía người dùng -> tên miền -> đường mạng -> proxy -> API -> dữ liệu
~~~

Chọn một ranh giới để kiểm tra:

- Nếu API trả lời đúng ngay trên máy nhưng đường truy cập qua proxy thất bại, ưu tiên kiểm tra phần đường đi khác nhau.
- Nếu API cũng không trả lời ngay trên máy, ưu tiên tiến trình, cổng và các phụ thuộc cục bộ.
- Nếu chỉ một thao tác lỗi nhưng các thao tác khác tốt, thu hẹp thêm theo chức năng và đầu vào.

Đây là hướng ưu tiên, không phải luật kết luận tự động. Một phép thử cục bộ có thể bỏ qua TLS, xác thực hoặc một phụ thuộc mà yêu cầu thật cần dùng.

### 4.2. Ghi cả giới hạn của kết luận

Thay vì viết “mạng bình thường”, hãy viết:

> SSH từ máy quản trị đến app-01 thành công lúc 09:05 UTC. Chưa kiểm tra đường truy cập HTTPS từ mạng người dùng.

Thay vì viết “chỉ một máy lỗi”, hãy viết:

> Đã kiểm tra app-01 và app-02; chỉ app-01 tái hiện lỗi. Các máy còn lại chưa kiểm tra.

## 5. Bước 3: Dựng dòng thời gian và rà thay đổi gần nhất

### 5.1. Phân biệt thời điểm xảy ra và thời điểm phát hiện

Cần ít nhất ba mốc:

- **Lần cuối xác nhận tốt:** có bằng chứng dịch vụ còn hoạt động.
- **Lần đầu xác nhận lỗi:** có bằng chứng lỗi đã xuất hiện.
- **Thời điểm nhận cảnh báo:** lúc hệ thống giám sát hoặc người dùng báo.

Nếu lần cuối tốt là 08:55, lần đầu thấy lỗi là 09:01 và nhận cảnh báo lúc 09:03, chỉ có thể nói lỗi bắt đầu trong khoảng sau 08:55 đến 09:01. Không được lấy 09:03 làm thời điểm phát sinh chỉ vì đó là lúc bạn biết chuyện.

Ghi múi giờ hoặc độ lệch UTC. Nếu đồng hồ các máy lệch nhau, đánh dấu độ không chắc chắn trước khi ghép log.

Một số lệnh quan sát bối cảnh:

~~~bash
date -Is
timedatectl status
hostnamectl
cat /etc/os-release
uname -r
~~~

Chúng giúp xác nhận máy, hệ điều hành, kernel đang chạy và cách ghi thời gian. Không dùng số phiên bản để tự kết luận rằng một bản cập nhật đã gây lỗi.

### 5.2. Rà cả thay đổi chủ động lẫn tự động

Các nhóm thay đổi đáng hỏi đến:

- Phiên bản ứng dụng, unit systemd, biến môi trường hoặc tệp cấu hình.
- Quyền sở hữu, nhóm của tài khoản dịch vụ, thư mục và liên kết tượng trưng.
- Gói APT, cập nhật Snap, kernel và lần khởi động lại.
- Địa chỉ, route, DNS, cấu hình Netplan hoặc quy tắc lọc lưu lượng.
- Dung lượng dữ liệu, mức tải, chứng chỉ hết hạn, phụ thuộc bên ngoài.

Đọc đúng phần lịch sử có liên quan, chẳng hạn nhật ký triển khai hoặc lịch sử quản lý gói của khoảng nghi vấn. Không mặc định rằng mọi thay đổi đều có trong lịch sử shell.

`mtime` của một tệp chỉ là một dấu vết, không phải bản diff hay danh tính người sửa. Lấy cấu hình đang có so với bản được xác nhận tốt trong hệ thống quản lý cấu hình sẽ có giá trị hơn chỉ nhìn ngày sửa.

### 5.3. Đọc log có giới hạn

Ví dụ sau dùng tên dịch vụ minh họa. Thay bằng unit thực tế được phép kiểm tra:

~~~bash
systemctl status report-api.service --no-pager --full

sudo journalctl -u report-api.service -b \
  --since "2025-05-12 08:55:00 UTC" \
  --until "2025-05-12 09:05:00 UTC" \
  --utc -o short-iso --no-pager
~~~

`-u` lọc theo unit, `-b` giới hạn ở lần khởi động hiện tại; `--since` và `--until` xác định cửa sổ thời gian. `--utc` thống nhất cách hiển thị thời gian. Nếu sự cố thuộc lần khởi động trước, phải chọn boot tương ứng thay vì giữ `-b` mặc định. Xem [tài liệu journalctl chính thức](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

Không có log phù hợp chưa chứng minh không có sự kiện: có thể lọc sai máy, sai boot, sai thời gian, thiếu quyền đọc hoặc dữ liệu đã không còn được lưu. Dùng `sudo` chỉ khi quyền quản trị của bạn cho phép.

Đừng chỉ lọc dòng “error”. Những dòng khởi động, dừng dịch vụ hoặc nạp cấu hình ngay trước lỗi có thể giải thích chuỗi sự kiện tốt hơn một thông báo lỗi đứng riêng.

## 6. Bước 4: Tạo giả thuyết có khả năng bị bác bỏ

Một giả thuyết tốt có dạng:

> Nếu cơ chế X gây ra triệu chứng Y, trong điều kiện Z ta dự đoán sẽ thấy A. Phép kiểm tra B cho kết quả C sẽ làm giả thuyết yếu đi.

Ví dụ:

> Nếu API không khởi động vì thư mục làm việc sai, log khởi động sẽ báo không chuyển được thư mục và cấu hình sẽ trỏ tới một đường dẫn không dùng được. Nếu tiến trình đang phục vụ đúng trên cổng dự kiến trong cùng thời điểm, giả thuyết này không giải thích đầy đủ sự cố.

Lập một bảng nhỏ, không cần liệt kê hàng chục khả năng:

| Giả thuyết | Bằng chứng hiện có | Dự đoán phân biệt | Phép kiểm tra đầu tiên |
|---|---|---|---|
| Unit dùng sai đường dẫn | Sự cố xuất hiện sau thay cấu hình dịch vụ | Log chỉ ra lỗi chuẩn bị môi trường; đường dẫn mới không dùng được | Đọc log, cấu hình và kiểm tra đúng đường dẫn |
| Dịch vụ đã đổi cổng | Đầu cuối cũ không trả lời | Tiến trình vẫn chạy và có listener ở cổng khác | Đọc cấu hình và danh sách socket trên máy |
| Lỗi chỉ ở đường truy cập bên ngoài | Người dùng không mở được trang | API cục bộ vẫn đáp ứng | Gọi đầu cuối kiểm tra cục bộ, so với đường đi thật |

### 6.1. Ưu tiên phép thử bằng giá trị thông tin và rủi ro

Nên chọn phép thử:

1. Phù hợp với phạm vi đã quan sát.
2. Có kết quả dự kiến rõ ràng.
3. Phân biệt được ít nhất hai khả năng.
4. Nhanh, ít tải và không cần sửa hệ thống.
5. Có quyền thực hiện.

Đọc log của một unit thường có ích hơn khởi động lại cả máy khi chỉ unit đó lỗi.

Chưa đủ bằng chứng thì ghi “chưa loại trừ”. Không được biến “không thấy trong một mẫu nhỏ” thành “chắc chắn không xảy ra”.

### 6.2. Mỗi phép thử phải có một bản ghi

~~~text
Câu hỏi:
Giả thuyết đang kiểm tra:
Máy / tài khoản / thời gian / đầu vào:
Lệnh hoặc cách quan sát:
Kết quả dự đoán:
Kết quả thực tế:
Kết luận: ủng hộ / làm yếu / chưa phân biệt được
Bước tiếp theo:
~~~

Nếu kết quả trái dự đoán, sửa giả thuyết. Không tiếp tục sửa hệ thống để ép nó giống điều mình mong đợi.

## 7. Ví dụ xuyên suốt: Dịch vụ báo cáo lỗi sau triển khai cấu hình

### 7.1. Đề bài và giả định

Đây là dữ liệu mô phỏng để luyện lập luận, không phải kết quả chạy trên máy người học.

- Máy `app-01` chạy Ubuntu 24.04 LTS với systemd.
- Một proxy nhận yêu cầu người dùng rồi chuyển đến API tại `127.0.0.1:8080` trên cùng máy.
- API là phần mềm nội bộ, được quản lý bằng `report-api.service` và chạy dưới tài khoản `report`.
- API có đầu cuối chỉ đọc `/health`; khi khỏe phải trả HTTP 200 và nội dung `ok`.
- Thư mục làm việc đúng là `/srv/report-api/current`.
- Unit không dùng `RootDirectory=`, `RootImage=` hoặc cơ chế cô lập làm thay đổi cách nhìn đường dẫn trong ca này; không cấu hình tự khởi động lại liên tục.
- Lúc 08:55 UTC ngày 12/05/2025, kiểm tra qua proxy thành công.
- Lúc 09:00 UTC, triển khai cấu hình unit và khởi động lại API.
- Lúc 09:01 UTC, kiểm tra trang báo cáo nhận HTTP 502; cảnh báo đến lúc 09:03 UTC.
- SSH vào máy và một ứng dụng khác trên cùng máy vẫn hoạt động.

Mục tiêu: xác định giả thuyết nào được dữ kiện ủng hộ, rồi đề xuất thay đổi nhỏ nhất có thể kiểm chứng.

Không cần cài phần mềm hay tạo unit giả trên máy sản xuất để theo ví dụ. Nếu không có dịch vụ này, hãy phân tích các đầu ra bên dưới.

### 7.2. Chuẩn hóa vấn đề và phạm vi

Mô tả ban đầu:

> Trang báo cáo qua proxy trên app-01 trả HTTP 502 từ lần kiểm tra 09:01 UTC, sau một lần triển khai cấu hình lúc 09:00 UTC. Ứng dụng đối chứng và SSH vẫn dùng được. Chưa biết API có chạy không.

Điều đã biết không đủ để kết luận proxy hỏng, toàn bộ mạng lỗi hoặc kernel có vấn đề.

Phép kiểm tra cục bộ, thực hiện đúng trên `app-01`:

~~~bash
curl --noproxy '*' --max-time 3 -sS \
  -o /dev/null -w 'http=%{http_code}\n' \
  http://127.0.0.1:8080/health
printf 'curl_exit=%s\n' "$?"
~~~

`--noproxy '*'` bỏ qua proxy cho phép gọi này; `--max-time 3` giới hạn thời gian; `-sS` vẫn hiện lỗi. Đọc cả HTTP và mã thoát: mặc định curl có thể hoàn tất truyền tải dù máy chủ trả HTTP lỗi. `000` không phải mã HTTP mà máy chủ trả về. Xem [hướng dẫn curl](https://curl.se/docs/manpage.html).

Kết quả mô phỏng:

~~~text
curl: (7) Failed to connect to 127.0.0.1 port 8080 ...
http=000
curl_exit=7
~~~

Kết luận tạm: phép thử API cục bộ cũng thất bại. Giả thuyết “chỉ có lỗi DNS ở phía người dùng” không giải thích được toàn bộ dữ kiện. Tuy nhiên, một lần bị từ chối kết nối chưa tự nó chứng minh ứng dụng crash.

### 7.3. Đọc trạng thái, log và cấu hình

Dùng lệnh `systemctl status` và cửa sổ `journalctl` ở phần trước. Trích kết quả mô phỏng liên quan:

~~~text
Active: failed (Result: exit-code)
Process: ... ExecStart=/usr/local/bin/report-api
         (code=exited, status=200/CHDIR)

2025-05-12T09:00:04+00:00 ... Changing to the requested working directory failed: No such file or directory
2025-05-12T09:00:04+00:00 ... Failed at step CHDIR spawning /usr/local/bin/report-api: No such file or directory
~~~

Theo systemd, `200/CHDIR` chỉ lỗi chuyển sang thư mục làm việc, không phải HTTP 200. Mã này chưa tự phân biệt đường dẫn thiếu với quyền truy cập không phù hợp; phải đọc thông báo và kiểm tra thêm. Xem [systemd.exec, phần mã thoát và WorkingDirectory](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html).

Giả thuyết về đường dẫn lúc này mạnh hơn giả thuyết về cổng hoặc DNS. Kiểm tra:

~~~bash
systemctl show report-api.service \
  -p WorkingDirectory -p User -p FragmentPath -p DropInPaths

systemctl cat report-api.service --no-pager
~~~

Kết quả mô phỏng từ `show`:

~~~text
User=report
WorkingDirectory=/srv/report-api/curent
FragmentPath=/etc/systemd/system/report-api.service
DropInPaths=/etc/systemd/system/report-api.service.d/20-workdir.conf
~~~

Trích phần liên quan trong đầu ra `cat`:

~~~ini
# /etc/systemd/system/report-api.service.d/20-workdir.conf
[Service]
WorkingDirectory=/srv/report-api/curent
~~~

`status` phục vụ việc đọc trạng thái; `show` cho thuộc tính; `cat` cho các tệp nguồn và drop-in. Nội dung trên đĩa có thể khác cấu hình systemd đã nạp nếu vừa sửa unit mà chưa nạp lại. Vì vậy cần đối chiếu cả hai, không chỉ mở một tệp. Xem [tài liệu systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

Kiểm tra chính xác hai đường dẫn và khả năng chuyển vào thư mục đúng dưới tài khoản dịch vụ:

~~~bash
ls -ld /srv/report-api/curent /srv/report-api/current

sudo -u report -- /bin/sh -c 'cd /srv/report-api/current && pwd'
~~~

Kết quả mô phỏng:

~~~text
ls: cannot access '/srv/report-api/curent': No such file or directory
drwxr-xr-x ... /srv/report-api/current
/srv/report-api/current
~~~

Nhật ký triển khai cho thấy thay đổi duy nhất của drop-in:

~~~diff
-WorkingDirectory=/srv/report-api/current
+WorkingDirectory=/srv/report-api/curent
~~~

### 7.4. Nối bằng chứng thành một cơ chế

~~~text
Triển khai cấu hình gõ thiếu chữ r
               |
               v
WorkingDirectory trỏ đến đường dẫn không tồn tại
               |
               v
systemd thất bại ở bước CHDIR
               |
               v
API không khởi động để phục vụ cổng dự kiến
               |
               v
Kiểm tra cục bộ thất bại, đường truy cập qua proxy cũng lỗi
~~~

Không chỉ có tương quan về thời gian. Ta có cấu hình sai cụ thể, kiểm tra đường dẫn, thông báo tương ứng và cơ chế dẫn đến triệu chứng.

Bằng chứng chưa cho phép khẳng định mọi phụ thuộc khác đều khỏe. Nó đủ để chọn sửa đường dẫn trước, thay vì thay DNS hoặc cập nhật kernel.

### 7.5. Khắc phục nhỏ nhất và hoàn tác

Chỉ thực hiện trên môi trường được phép, theo quy trình triển khai của hệ thống. Trước khi sửa, lưu bản cấu hình đang lỗi và diff vào hồ sơ sự cố được bảo vệ; xác nhận bản trước đó là bản tốt. Không sao chép bí mật từ cấu hình vào nơi công khai.

Phương án của ca này: đưa đúng dòng `WorkingDirectory` trong drop-in về `/srv/report-api/current` bằng hệ thống quản lý cấu hình. Nếu là máy thực hành không có công cụ triển khai, có thể sửa đúng tệp bằng:

~~~bash
sudoedit /etc/systemd/system/report-api.service.d/20-workdir.conf
~~~

Nội dung phần liên quan sau sửa:

~~~ini
[Service]
WorkingDirectory=/srv/report-api/current
~~~

Sau khi kiểm tra bản sửa chỉ có thay đổi mong muốn, nạp lại unit:

~~~bash
sudo systemctl daemon-reload
~~~

Chỉ khi lệnh trên thành công, đối chiếu `WorkingDirectory` rồi khởi động lại đúng dịch vụ:

~~~bash
systemctl show report-api.service -p WorkingDirectory
sudo systemctl restart report-api.service
~~~

`daemon-reload` nạp lại cấu hình của systemd; nó không tự khởi động lại API. `restart` dừng rồi khởi động unit nên cần tính đến gián đoạn. Xem [systemctl: daemon-reload và restart](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

Nếu bất kỳ bước nào lỗi, dừng và đọc kết quả, không tiếp tục chạy cả chuỗi một cách mù quáng. Không tạo một thư mục rỗng có tên sai chỉ để hết lỗi CHDIR: ứng dụng còn có thể cần dữ liệu trong thư mục đúng.

Nếu sửa không đạt tiêu chí kiểm chứng, ghi nhận kết quả và hoàn nguyên thay đổi thử theo quy trình đã chuẩn bị. Khôi phục bản đang lỗi chỉ là hoàn tác thao tác, không phải phương án đảm bảo phục vụ; khi cần duy trì dịch vụ, dùng bản tốt hoặc phương án dự phòng đã được phê duyệt.

### 7.6. Kiểm chứng từ trong ra ngoài

Không dừng ở việc lệnh `restart` thành công.

1. Kiểm tra trạng thái API sau khi khởi động và sau khoảng quan sát đã chọn.
2. Gọi lại `/health` cục bộ: phải có HTTP 200, nội dung `ok` và curl hoàn tất thành công.
3. Kiểm tra trang báo cáo qua đúng đường truy cập ban đầu bằng thao tác chỉ đọc.
4. Xem log mới của khoảng sau khắc phục, không nhầm lỗi lịch sử với lỗi tái diễn.
5. Kiểm tra ứng dụng đối chứng vẫn hoạt động.

Để xem cả header và nội dung của đầu cuối kiểm tra:

~~~bash
curl --noproxy '*' --max-time 3 -sS -i \
  http://127.0.0.1:8080/health
printf 'curl_exit=%s\n' "$?"
~~~

Tiêu chí học tập cho ca này: ba lần kiểm tra cách nhau 30 giây đều đạt, API không chuyển lại sang failed trong 5 phút, trang báo cáo và ứng dụng đối chứng dùng được. Đây là tiêu chí minh họa; hệ thống có tác vụ theo giờ hoặc lỗi dưới tải cần thời gian và điều kiện kiểm chứng tương ứng.

Nguyên nhân trực tiếp được xác nhận sau kiểm chứng: drop-in triển khai sai đường dẫn làm việc. Hành động phòng ngừa hợp lý là bổ sung kiểm tra đường dẫn dưới tài khoản dịch vụ và kiểm tra sau triển khai. Không kết luận đơn giản là “do người thao tác bất cẩn” rồi bỏ qua điều kiện quy trình đã để cấu hình sai được áp dụng.

## 8. Cách chọn nhánh điều tra khi dữ kiện khác ví dụ

Không bê nguyên cách sửa của ca trước sang một triệu chứng trông giống nhau.

| Dữ kiện mới | Câu hỏi kế tiếp | Tránh kết luận vội |
|---|---|---|
| Dịch vụ đang chạy nhưng yêu cầu chậm | Chậm ở thao tác nào, thời điểm nào, phụ thuộc nào? | Trạng thái active không đảm bảo chức năng khỏe |
| Chỉ một tài khoản không đọc được tệp | Tài khoản, nhóm và quyền trên từng thành phần đường dẫn có khác không? | Không mở rộng quyền cho tất cả để thử |
| Ứng dụng báo không ghi được dữ liệu | Đúng filesystem còn chỗ và inode không; có lỗi quyền hoặc chỉ đọc không? | Dung lượng trống của `/` chưa nói lên tình trạng ổ dữ liệu khác |
| Lỗi sau khởi động lại | Cấu hình nào đã nằm sẵn trên đĩa nhưng chỉ có hiệu lực sau boot? | Thay đổi gần nhất không nhất thiết diễn ra ngay trước cảnh báo |
| Một lần kiểm tra tốt, một lần lỗi | Có khác máy đích, tài khoản, đầu vào hoặc thời gian không? | Một mẫu tốt không loại trừ lỗi gián đoạn |

Chỉ mở rộng thu thập khi có câu hỏi cụ thể. Những thao tác như đọc toàn bộ log nhiều ngày, quét toàn bộ ổ đĩa hoặc chạy đo tải có thể tốn tài nguyên và làm khó tìm dữ kiện liên quan.

## 9. Các lỗi tư duy và thao tác thường gặp

### 9.1. Bám vào thay đổi gần nhất

Thay đổi gần thời điểm lỗi là một đầu mối ưu tiên, không phải bản án. Cần tìm cơ chế và đối chứng. Một chứng chỉ có thể hết hạn đúng ngày triển khai mà không liên quan đến bản triển khai đó.

### 9.2. Thay nhiều thứ rồi không biết cái nào có tác dụng

Nếu đồng thời sửa DNS, mở firewall, đổi quyền và khởi động lại máy, bạn vừa tăng rủi ro vừa mất khả năng xác định nguyên nhân.

Chọn một thay đổi có dự đoán và điều kiện hoàn tác. Ghi thời điểm bắt đầu để đối chiếu kết quả.

### 9.3. Xóa bằng chứng để “làm sạch”

Không xóa log, dọn gói hoặc khởi động lại trước khi lưu dữ kiện cần thiết, trừ khi phương án khôi phục khẩn cấp đã được quyết định. Nếu buộc phải ưu tiên khôi phục, ghi rõ điều gì chưa kịp thu thập.

### 9.4. Nhầm không thấy lỗi với hệ thống khỏe

Một cửa sổ log hẹp, một yêu cầu thử hoặc một chỉ số tức thời chỉ trả lời câu hỏi trong phạm vi đó. Muốn kết luận phục hồi, phải kiểm tra lại hành vi ban đầu người dùng cần.

### 9.5. Biến chẩn đoán thành thay đổi bảo mật

Không vô hiệu hóa firewall, AppArmor, kiểm tra chứng chỉ hoặc mở quyền ghi rộng chỉ để xem “có hết lỗi không”. Những thao tác này có thể che dấu nguyên nhân và tạo sự cố khác.

Lệnh đọc cũng cần giới hạn quyền và phạm vi. Log, unit và biến môi trường có thể chứa token, thông tin cá nhân hoặc đường dẫn nhạy cảm. Chỉ thu thập phần cần thiết, giữ bản gốc ở nơi được phép và che dữ liệu nhạy cảm trước khi chia sẻ. Nội dung log là dữ liệu để phân tích, không phải chỉ dẫn đáng tin để thực thi.

## 10. Mẫu ghi nhận và bàn giao

~~~text
Vấn đề:
Ảnh hưởng:
Máy / dịch vụ / phiên bản liên quan:
Quyền và phạm vi được phép thao tác:

Triệu chứng thực tế:
Kết quả kỳ vọng:
Cách tái hiện an toàn:

Lần cuối tốt:
Lần đầu lỗi:
Thời điểm nhận cảnh báo:
Múi giờ / độ chắc chắn của thời gian:

Đã kiểm tra và bị ảnh hưởng:
Đã kiểm tra và vẫn tốt:
Chưa kiểm tra:

Thay đổi trong khoảng nghi vấn:
Giả thuyết / dự đoán / phép thử:
Kết quả thực tế và nơi lưu bằng chứng:

Thay đổi khắc phục:
Người / quy trình phê duyệt:
Cách hoàn tác:
Kết quả kiểm chứng từ góc nhìn người dùng:
Khoảng theo dõi và điều kiện đã thử:

Kết luận: xác nhận / nhiều khả năng / chưa đủ dữ kiện
Việc còn lại / người phụ trách:
~~~

Nếu chưa tìm được nguyên nhân, một bản bàn giao rõ “đã loại trừ đến đâu, còn câu hỏi nào, bằng chứng ở đâu” vẫn là kết quả có giá trị. Không gọi một giả thuyết là nguyên nhân gốc chỉ để đóng sự cố.

## 11. Bài tập tự kiểm tra

Dựa đúng dữ kiện trong ví dụ dịch vụ báo cáo:

1. Viết mô tả sự cố trong hai câu, không đưa nguyên nhân vào câu mô tả triệu chứng.
2. Khoảng thời gian khởi phát trước khi đọc log là khoảng nào? Vì sao không lấy 09:03 UTC?
3. Vì sao SSH thành công chưa đủ để kết luận “hệ thống không có vấn đề”?
4. Vì sao `200/CHDIR` chưa tự nó chứng minh thư mục không tồn tại?
5. Nêu phép thử làm giả thuyết “chỉ lỗi DNS người dùng” yếu đi.
6. Nêu một hành động khôi phục nhỏ nhất và hai điều phải kiểm chứng sau đó.

### Gợi ý tự đối chiếu

1. Câu đầu ghi trang báo cáo trả 502 và mốc quan sát; câu sau ghi phạm vi đã kiểm tra, chưa khẳng định lỗi proxy hay kernel.
2. Sau 08:55 đến 09:01 UTC; 09:03 là thời điểm nhận cảnh báo, không phải bằng chứng khởi phát.
3. SSH và API là các chức năng khác nhau, có cấu hình và phụ thuộc khác nhau.
4. Nó chỉ ra bước chuyển thư mục thất bại; thông báo cụ thể và kiểm tra đường dẫn/quyền mới phân biệt cơ chế trong trường hợp đang xét.
5. Gọi API bằng địa chỉ loopback ngay trên máy cũng thất bại, không cần phân giải tên miền người dùng.
6. Đưa đúng dòng đường dẫn về bản tốt theo quy trình; kiểm tra API cục bộ và trang báo cáo qua đường truy cập ban đầu, rồi theo dõi tính ổn định.

## 12. Checklist trước khi kết luận

- [ ] Mô tả triệu chứng bằng quan sát, không bằng suy đoán.
- [ ] Có kết quả kỳ vọng, thời điểm và cách tái hiện an toàn.
- [ ] Ghi rõ vùng lỗi, vùng tốt và vùng chưa kiểm tra.
- [ ] Phân biệt lần cuối tốt, lần đầu lỗi và lúc nhận cảnh báo.
- [ ] Kiểm tra thay đổi bằng bằng chứng, không chỉ trí nhớ.
- [ ] Mỗi giả thuyết có dự đoán và phép kiểm tra phân biệt.
- [ ] Không thay nhiều yếu tố hoặc xóa bằng chứng vô cớ.
- [ ] Thay đổi khắc phục có quyền thực hiện và cách hoàn tác.
- [ ] Kiểm chứng cả thành phần và hành vi người dùng cần.
- [ ] Ghi rõ mức chắc chắn, khoảng theo dõi và việc còn lại.

Tài liệu upstream được liên kết ở các phần sử dụng. Với Ubuntu đang thực hành, đối chiếu thêm `man systemctl`, `man journalctl`, `man systemd.exec` và `man curl` trên chính máy đó vì tài liệu trực tuyến có thể mô tả phiên bản mới hơn.
