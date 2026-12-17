# Quản lý tài khoản dịch vụ và thu hồi quyền khi bàn giao

Một ứng dụng cần tiếp tục chạy khi người cài đặt ban đầu đổi nhóm hoặc rời tổ chức. Để làm được điều đó, danh tính chạy dịch vụ, quyền vận hành của con người và thông tin xác thực mà ứng dụng sử dụng cần có vòng đời rõ ràng. Nếu cả ba cùng phụ thuộc vào một tài khoản cá nhân, việc thu hồi quyền có thể làm dịch vụ ngừng hoạt động; nếu chỉ đổi mật khẩu, nhiều đường truy cập cũ có thể vẫn còn.

Bài học dùng Ubuntu làm môi trường minh họa, với một dịch vụ giả định tên `catalog-api` được systemd quản lý. Các lệnh quan sát và các ví dụ thay đổi được ghi rõ phạm vi. Bạn không cần tạo hoặc vô hiệu hóa tài khoản thật để giải các bài tập.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Tách tài khoản chạy dịch vụ khỏi tài khoản của người vận hành và danh tính truy cập hệ thống bên ngoài.
- Thiết kế quyền sở hữu mã chương trình, cấu hình và dữ liệu theo nhu cầu của dịch vụ.
- Lập danh sách các đường truy cập cần chuyển giao hoặc thu hồi.
- Phân biệt khóa mật khẩu, giới hạn đăng nhập, thu hồi nhóm, kết thúc phiên và thu hồi bí mật.
- Giải thích vì sao dữ liệu tài khoản mới chưa làm mọi tiến trình cũ mất quyền ngay.
- Thực hiện quy trình bàn giao có bằng chứng và kế hoạch xử lý tài khoản ngừng sử dụng.

## 1. Ba lớp danh tính cần quản lý riêng

Xét Catalog API:

| Lớp | Ví dụ | Mục đích |
|---|---|---|
| Tài khoản người vận hành | `nam`, `linh` | Xác định người thực hiện thao tác và quyền được ủy quyền |
| Tài khoản hệ điều hành chạy dịch vụ | `catalog-api` với UID/GID riêng | Gắn tiến trình và quyền truy cập tài nguyên cục bộ với ứng dụng |
| Danh tính truy cập tài nguyên bên ngoài | Người dùng cơ sở dữ liệu, token API, khóa triển khai | Xác thực và phân quyền tại hệ thống mà ứng dụng hoặc quy trình triển khai kết nối đến |

Tài khoản Linux `catalog-api` không tự là tài khoản cùng tên trong cơ sở dữ liệu. Xóa tài khoản Linux cũng không tự thu hồi token đã cấp tại một dịch vụ bên ngoài.

Một mô hình vận hành dễ bàn giao là:

```text
Nam hoặc Linh đăng nhập bằng danh tính cá nhân
        |
        | dùng quyền vận hành đã được cấp
        v
Trình quản lý dịch vụ chạy Catalog API
        |
        | tiến trình dùng UID/GID catalog-api
        v
Dữ liệu cục bộ và các tài nguyên được ứng dụng sử dụng
```

Trong mô hình này, việc thay Nam bằng Linh không đòi hỏi thay UID của Catalog API. Cần chuyển quyền vận hành, tài liệu và trách nhiệm quản lý, đồng thời thu hồi các quyền hoặc bí mật Nam không còn được giữ.

**Chủ sở hữu về trách nhiệm** và **chủ sở hữu tệp trong hệ điều hành** cũng là hai khái niệm khác nhau. Nhóm Platform có thể chịu trách nhiệm về dịch vụ trong khi tệp dữ liệu vẫn có UID sở hữu là `catalog-api`. Không cần đổi toàn bộ dữ liệu sang UID của người tiếp nhận để chứng minh đã bàn giao.

## 2. Hồ sơ quản lý tối thiểu cho một tài khoản dịch vụ

Trước khi cấp quyền, ghi lại tài khoản này phục vụ việc gì. Một hồ sơ có thể dùng cấu trúc:

| Trường | Ví dụ giả định |
|---|---|
| Tên dịch vụ và môi trường | Catalog API, môi trường thử nghiệm |
| Nhóm chịu trách nhiệm | Platform |
| Người điều phối hiện tại | Linh |
| Danh tính chạy | `catalog-api`; ghi lại UID/GID thực tế |
| Nguồn tạo tài khoản | Gói phần mềm hoặc quy trình triển khai do nhóm quản lý |
| Unit và tác nhân khởi chạy | `catalog-api.service`; kiểm tra timer/socket/cron liên quan |
| Mã chương trình | `/usr/local/libexec/catalog-api` |
| Cấu hình | `/etc/catalog-api/` |
| Dữ liệu cần ghi | `/var/lib/catalog-api/` |
| Đường truy cập vận hành | Nhóm vận hành, chính sách ủy quyền, hệ thống triển khai |
| Bí mật liên quan | Chỉ ghi định danh, vị trí quản lý và người chịu trách nhiệm; không ghi giá trị |
| Phương án thu hồi | Những nơi phải chặn khi người vận hành hoặc dịch vụ kết thúc vòng đời |
| Bằng chứng gần nhất | Thời điểm kiểm tra và kết quả |

Đường dẫn trong bảng là thiết kế của ví dụ. Chúng không chứng minh máy của bạn đang cài ứng dụng tương ứng.

Một tài khoản không có người chịu trách nhiệm, không biết dịch vụ nào sử dụng và không có lịch xem xét dễ trở thành tài khoản tồn tại lâu hơn nhu cầu. Tuy nhiên, “chưa nhận ra tên” chưa phải lý do đủ để xóa. Cần xác minh nguồn tạo và những thành phần phụ thuộc trước.

## 3. Chọn và khởi tạo tài khoản chạy dịch vụ

### Ưu tiên dùng đúng cơ chế triển khai của phần mềm

Nếu gói phần mềm đã tạo một tài khoản dịch vụ, hãy kiểm tra và dùng tài khoản theo tài liệu gói. Không tạo thêm một tài khoản gần giống tên chỉ để khắc phục lỗi quyền chưa rõ nguyên nhân.

Tra cứu qua nguồn danh tính hệ thống:

```bash
getent passwd catalog-api
getent group catalog-api
id catalog-api
```

`getent` hữu ích khi danh tính có thể đến từ NSS hoặc dịch vụ thư mục, thay vì chỉ các tệp cục bộ. Không có kết quả cần được điều tra theo nguồn danh tính; đừng tự tạo bản ghi trùng tên làm phương án dự phòng mà chưa xác minh.

### Ví dụ tạo một tài khoản cục bộ mới

Chỉ xét một máy thực hành nơi tên tài khoản và tên nhóm chưa được sử dụng, ứng dụng tự triển khai và cần một danh tính tĩnh riêng:

```bash
sudo adduser --system --group \
    --home /var/lib/catalog-api \
    --no-create-home \
    --shell /usr/sbin/nologin \
    catalog-api
```

Ý nghĩa:

- `--system` chọn chế độ tạo tài khoản hệ thống của công cụ.
- `--group` yêu cầu nhóm riêng theo cách công cụ hỗ trợ.
- `--home` khai báo đường dẫn home.
- `--no-create-home` để việc dựng thư mục cho cơ chế triển khai khác thực hiện.
- `--shell` khai báo shell không dành cho đăng nhập tương tác.

Trên Ubuntu, `adduser --system` không đặt mật khẩu và không chép các tệp skeleton như một tài khoản người dùng thông thường. Đường dẫn home được khai báo không tự chứng minh nó đã được tạo. [adduser(8), Ubuntu 26.04 LTS](https://manpages.ubuntu.com/manpages/resolute/man8/adduser.8.html)

Không cố định một UID tùy ý trong ví dụ chỉ để các máy có cùng con số. Nếu cần đồng nhất ID giữa nhiều máy hoặc bộ lưu trữ, phải có kế hoạch cấp phát và ánh xạ riêng.

### Tài khoản dịch vụ thường không cần đăng nhập bằng mật khẩu

Một dịch vụ do systemd khởi chạy trực tiếp không cần người nhập mật khẩu của tài khoản chạy. `nologin` là shell thường dùng để từ chối đường đăng nhập thông qua shell đó; nó không làm UID mất khả năng sở hữu tiến trình. [nologin(8)](https://man7.org/linux/man-pages/man8/nologin.8.html)

Người vận hành nên đăng nhập bằng danh tính cá nhân rồi dùng quyền được ủy quyền. Chia sẻ mật khẩu của `catalog-api` cho cả nhóm làm việc khó xác định ai đã thao tác và khiến mỗi lần bàn giao phải xử lý một bí mật dùng chung.

Một số dịch vụ dùng danh tính được cấp động, chẳng hạn `DynamicUser=` của systemd. Không chuyển một tài khoản đang có sang cơ chế đó chỉ vì muốn “dọn tài khoản”; cần thiết kế lại vòng đời dữ liệu và cách truy cập. Ca thực hành trong bài dùng tài khoản tĩnh để việc đối chiếu UID/GID rõ ràng.

## 4. Tách quyền ghi dữ liệu khỏi quyền sửa chương trình

Với thiết kế Catalog API:

| Tài nguyên | Quyền cần cho dịch vụ | Quyền sửa thuộc về ai trong ví dụ |
|---|---|---|
| Chương trình thực thi | Đọc và thực thi | Quy trình triển khai được kiểm soát |
| Unit systemd và script quản trị | Đọc khi cần; không được tùy ý ghi | Quản trị viên hoặc quy trình triển khai |
| Cấu hình thông thường | Đọc | Nhóm được giao quản lý cấu hình |
| Bí mật ứng dụng | Chỉ quyền sử dụng cần thiết | Cơ chế quản lý bí mật |
| Thư mục trạng thái | Đọc, tạo, cập nhật dữ liệu theo nhu cầu | Dịch vụ trong phạm vi đã chỉ định |

Nếu dịch vụ bị khai thác mà có quyền sửa chính chương trình hoặc script được một tiến trình đặc quyền chạy, hậu quả có thể vượt xa một tệp dữ liệu bị sửa. Vì vậy, không dùng cách giải quyết tổng quát “cho tài khoản dịch vụ sở hữu toàn bộ thư mục ứng dụng” khi thư mục đó trộn lẫn mã và dữ liệu.

Tương tự, người chỉ được xem nhật ký không nhất thiết cần đọc mọi bí mật. Người chỉ được restart một unit không nhất thiết cần sửa unit, chạy shell với UID của dịch vụ hoặc thực thi lệnh tùy ý dưới root.

Quyền vận hành phải được mô tả bằng hành động và tài nguyên, chẳng hạn “xem trạng thái Catalog API” hoặc “restart unit này”, thay vì chỉ ghi “có quyền nhóm vận hành”. Cần xem chính sách thực tế của nhóm đó có cho phép nhiều hơn dự định không.

### Ví dụ khai báo danh tính trong systemd

Đoạn sau minh họa thiết kế cho một chương trình chạy foreground đã được triển khai sẵn; đây không phải bộ unit đầy đủ để cài một ứng dụng chưa tồn tại:

```ini
[Service]
Type=exec
User=catalog-api
Group=catalog-api
ExecStart=/usr/local/libexec/catalog-api
StateDirectory=catalog-api
StateDirectoryMode=0750
NoNewPrivileges=yes
```

`User=` và `Group=` xác định danh tính thực thi. `StateDirectory=` để systemd quản lý thư mục trạng thái tương ứng; các nhóm bổ sung cũng phải được xem xét từ cơ sở dữ liệu và cấu hình unit. `NoNewPrivileges=` là một lớp giới hạn, không thay thế kiểm soát quyền tệp hoặc bí mật. [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html)

`Type=exec` giúp systemd phát hiện lỗi thiết lập hoặc không thực thi được chương trình trước khi coi bước khởi động đã qua. Nó không chứng minh API đã sẵn sàng xử lý yêu cầu nghiệp vụ. [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html)

Các tùy chọn tăng cường khác phải phù hợp hành vi ứng dụng. Không chép một tập tùy chọn rồi cho rằng dịch vụ an toàn hoặc hoạt động đúng mà chưa kiểm chứng đường đọc, đường ghi và kết nối cần thiết.

## 5. Kiểm kê trước khi bàn giao

Mục tiêu của kiểm kê là biết các quyền hiện có, ai đang dùng và quyền nào phải tiếp tục tồn tại sau bàn giao.

| Nhóm thông tin | Câu hỏi cần trả lời |
|---|---|
| Tài khoản và nguồn danh tính | Cục bộ hay tập trung? Có tài khoản trùng hoặc đường xác thực dự phòng không? |
| Nhóm | Nhóm chính và các nhóm bổ sung nào cấp quyền vận hành hoặc đọc dữ liệu? |
| Ủy quyền | Có chính sách theo nhóm, theo người dùng hoặc theo hệ thống bên ngoài không? |
| SSH | Khóa nào được chấp nhận, từ nguồn nào, gắn với ai? Có chứng thư SSH không? |
| Dữ liệu | Ai sở hữu mã, cấu hình, bí mật, bản sao lưu và thư mục trạng thái? Có ACL không? |
| Tác vụ tự động | Cron, timer, user service, runner triển khai nào phụ thuộc tài khoản cá nhân? |
| Trạng thái đang sống | Phiên đăng nhập, tiến trình nền, kết nối chuyển tiếp và phiên ứng dụng nào còn hiệu lực? |
| Tài nguyên bên ngoài | Token, người dùng cơ sở dữ liệu, registry, kho mã, hệ thống bí mật, nền tảng triển khai |
| Trách nhiệm vận hành | Ai nhận cảnh báo, có tài liệu xử lý sự cố và có quyền khôi phục? |

Một báo cáo chỉ ghi “đã xóa khỏi nhóm sudo” chưa trả lời được phần lớn câu hỏi trong bảng.

### Lệnh quan sát theo đối tượng đã biết

Giả sử đã xác nhận người bàn giao là `nam`, người nhận là `linh` và unit là `catalog-api.service`:

```bash
getent passwd nam
id nam
getent passwd linh
id linh
getent passwd catalog-api
id catalog-api
```

Với quyền quản trị phù hợp, xem metadata tài khoản mà không in dữ liệu shadow:

```bash
sudo passwd -S nam
sudo chage -l nam
```

Trạng thái mật khẩu không thay thế kiểm tra phương thức SSH hoặc các nguồn xác thực khác. Nó chỉ trả lời một phần về tài khoản đang được công cụ quản lý.

Quan sát cấu hình unit chọn lọc:

```bash
systemctl show catalog-api.service \
    -p User -p Group -p SupplementaryGroups \
    -p MainPID -p ActiveState -p SubState \
    -p FragmentPath -p DropInPaths
```

Sau đó đọc unit và drop-in có liên quan khi cần xác định cấu hình đầy đủ. Nội dung unit, crontab hoặc nhật ký có thể chứa dữ liệu nội bộ; bằng chứng bàn giao cần lưu thông tin đủ đối chiếu, không chép giá trị bí mật vào báo cáo.

Với các đường dẫn đã xác định thuộc dịch vụ:

```bash
ls -ldn /etc/catalog-api /var/lib/catalog-api
getfacl -p /etc/catalog-api /var/lib/catalog-api
```

`getfacl` hiển thị quyền ACL, bao gồm ACL mặc định của thư mục nếu có. Chỉ xem mode bằng `ls` có thể chưa đủ để biết mọi quyền được cấp trực tiếp. [getfacl(1)](https://man7.org/linux/man-pages/man1/getfacl.1.html)

Các lệnh trên không khẳng định những đường dẫn ví dụ phải có trên mọi Ubuntu. Nếu đang học trên máy không cài Catalog API, dùng dữ kiện của ca thực hành ở cuối bài.

## 6. Chọn đúng nhánh bàn giao

Có ba tình huống khác nhau:

| Tình huống | Cách xử lý chính |
|---|---|
| Người vận hành đổi vai trò, dịch vụ vẫn chạy | Giữ danh tính dịch vụ; cấp quyền cho người nhận; thu hồi quyền theo vai trò của người cũ |
| Người vận hành rời tổ chức | Xử lý toàn bộ danh tính và đường truy cập của người đó theo phạm vi quản lý, kể cả ngoài máy Linux |
| Dịch vụ chấm dứt hoạt động | Dừng tác nhân khởi chạy, tiến trình, thông tin xác thực và phụ thuộc; lưu giữ hoặc xử lý dữ liệu rồi mới xét xóa tài khoản |

Không áp dụng thao tác dành cho người nghỉ việc lên tài khoản chạy dịch vụ chỉ vì người tạo tài khoản đó rời đi. Ngược lại, không giữ một tài khoản cá nhân tiếp tục chạy tác vụ quan trọng mà không có kế hoạch chuyển sang danh tính được quản lý.

Trước thời điểm thu hồi, người nhận cần có đường quản trị độc lập đã được kiểm tra. Nếu toàn bộ công việc vẫn chỉ thực hiện được qua phiên của người sắp bị khóa, quá trình bàn giao chưa sẵn sàng.

Với bàn giao theo kế hoạch, có thể chuyển phụ thuộc và kiểm chứng người nhận trước khi cắt quyền cũ. Nếu đang xử lý sự cố cần chặn quyền ngay, ưu tiên cô lập theo phạm vi được xác định; không trì hoãn việc thu hồi chỉ để hoàn thành một đợt chuyển giao thuận tiện.

## 7. Một thao tác khóa không bao phủ mọi lớp quyền

| Biện pháp | Tác động trực tiếp | Những việc cần kiểm tra riêng |
|---|---|---|
| Khóa mật khẩu | Ngăn dùng mật khẩu đang bị khóa theo cơ chế liên quan | Khóa SSH, nguồn xác thực khác, phiên đã mở |
| Đặt ngày hết hạn tài khoản | Giới hạn tài khoản tại những đường đăng nhập có kiểm tra trạng thái đó | Nguồn tập trung, ứng dụng riêng, tiến trình đang chạy |
| Đặt shell `nologin` | Từ chối đường truy cập có chạy shell đó | Service manager chạy trực tiếp, phương thức dịch vụ không dùng shell |
| Xóa khỏi nhóm | Thay đổi dữ liệu thành viên nhóm | Nhóm của tiến trình cũ, ACL trực tiếp, chính sách theo tên |
| Thu hồi khóa SSH | Chặn xác thực mới bằng khóa tại nguồn đã xử lý | Nguồn khóa khác, chứng thư, kết nối đã xác thực |
| Kết thúc phiên | Dừng các tài nguyên thuộc phạm vi phiên bị kết thúc | Tác vụ tự động ngoài phiên, dịch vụ hệ thống, thông tin xác thực đã sao chép |
| Xóa tài khoản | Xóa bản ghi theo công cụ và tùy chọn được dùng | Dữ liệu mang UID cũ, bí mật bên ngoài, nhật ký, hệ thống khác |

Tài liệu `passwd` nêu rõ khóa mật khẩu không tự vô hiệu hóa tài khoản; phương thức khác như khóa SSH vẫn có thể được sử dụng. [passwd(1)](https://man7.org/linux/man-pages/man1/passwd.1.html)

Không có một dòng lệnh duy nhất thay thế được việc kiểm kê các lớp quyền này.

## 8. Thu hồi quyền của người bàn giao

Các lệnh thay đổi bên dưới là ví dụ cho một tài khoản cục bộ tên `nam` trong tình huống đã xác định phải thu hồi. Chúng không phải chuỗi cần chạy nguyên khối trên máy cá nhân.

### Bước 1: ngăn đường truy cập mới tại đúng nguồn

Nếu Nam rời tổ chức và tài khoản cục bộ phải ngừng dùng, có thể khóa mật khẩu và đặt ngày hết hạn đã qua theo cơ chế quản trị tài khoản cục bộ:

```bash
sudo usermod --lock --expiredate 1 nam
```

Giá trị `1` biểu diễn ngày đã qua theo cách `usermod` xử lý số ngày từ mốc epoch. Sau thao tác, kiểm tra trạng thái bằng công cụ phù hợp. Đây không phải lệnh kết thúc tiến trình hoặc thu hồi mọi credential. [usermod(8)](https://man7.org/linux/man-pages/man8/usermod.8.html)

Nếu Nam chỉ đổi nhóm nhưng vẫn cần đăng nhập để làm công việc khác, không khóa toàn bộ tài khoản theo mẫu này. Chỉ thu hồi những quyền và bí mật thuộc vai trò cũ.

Với tài khoản hoặc nhóm do dịch vụ thư mục quản lý, thực hiện ở nguồn có thẩm quyền và kiểm tra cả đường dự phòng cục bộ. Ubuntu lưu ý cần xử lý cả danh tính bên ngoài và cục bộ khi có cơ chế xác thực tập trung. [Ubuntu: User management](https://ubuntu.com/server/docs/how-to/security/user-management/)

### Bước 2: thu hồi SSH theo cấu hình thật

Cần xác định khóa được chấp nhận từ đâu. `~/.ssh/authorized_keys` là vị trí thường gặp, nhưng OpenSSH cho phép nhiều tệp, chương trình tra cứu khóa và cơ chế chứng thư/CA. Xóa một dòng tại một tệp chưa chứng minh mọi đường SSH đã bị chặn. [sshd_config(5)](https://man.openbsd.org/sshd_config)

Đối với khóa cá nhân:

1. Xác định dấu vân tay, tài khoản đích và những máy đang tin khóa đó.
2. Gỡ hoặc thu hồi đúng khóa tại các nguồn đã xác minh.
3. Nếu dùng chứng thư hoặc dịch vụ cấp quyền tập trung, xử lý quyền cấp/chấp nhận và thu hồi theo cơ chế đó.
4. Kiểm tra lần xác thực mới qua đúng đường truy cập thực tế.
5. Xử lý kết nối đã xác thực ở bước kết thúc phiên.

Đừng xóa cả thư mục SSH của một tài khoản dùng chung khi chưa biết trong đó có khóa triển khai hoặc cấu hình cần giữ. Với ca bàn giao dịch vụ đang hoạt động, mục tiêu là thu hồi thông tin xác thực của người cũ và giữ các đường tự động hóa còn được phép.

Nếu phải sửa cấu hình daemon SSH, kiểm tra cú pháp và kiểm chứng một đường quản trị độc lập trước khi áp dụng thay đổi. Không dùng việc “mình vẫn đang có một cửa sổ SSH mở” làm bằng chứng rằng đăng nhập mới còn hoạt động.

### Bước 3: thu hồi nhóm và các quyền được ủy quyền

Với nhóm cục bộ `catalog-ops` mà Nam không còn được giữ:

```bash
sudo gpasswd -d nam catalog-ops
id nam
getent group catalog-ops
```

`gpasswd -d` xóa thành viên được chỉ định; công cụ này quản lý dữ liệu nhóm cục bộ, không sửa nhóm LDAP hoặc NIS. [gpasswd(1)](https://man7.org/linux/man-pages/man1/gpasswd.1.html)

Ngoài nhóm, kiểm tra chính sách cấp theo tên `nam`, theo vai trò tập trung và theo các nhóm khác. Quyền có thể được cấp qua nhiều đường; mất một đường chưa đủ nếu còn đường khác dẫn đến cùng hành động.

Với `sudo`, người quản trị có thể dùng chức năng liệt kê chính sách cho tài khoản khác khi bản triển khai và quyền hiện tại hỗ trợ:

```bash
sudo -l -U nam
```

Đối chiếu cả chính sách theo cá nhân lẫn theo nhóm, sau đó kiểm chứng hành động theo ngữ cảnh cần thu hồi. Chức năng liệt kê và quyền thực thi được mô tả trong [sudo(8)](https://www.man7.org/linux/man-pages/man8/sudo.8.html). Đọc `man sudo` trên máy để dùng đúng bản triển khai; không sửa policy bằng cách xóa tệp theo tên suy đoán.

Thu hồi quyền gọi lệnh mới không kết thúc một shell root đã được mở trước đó. Nếu Nam từng có quyền sửa tùy ý hệ thống, cần đánh giá những quyền, bí mật hoặc cơ chế tự động mà quyền đó đã cho phép tạo ra; không kết luận sạch quyền chỉ từ một lần kiểm tra nhóm.

### Bước 4: thu hồi ACL và quyền sửa đường thực thi

Kiểm tra các mục cấp trực tiếp cho Nam trên thư mục hoặc tệp của dịch vụ. Ví dụ đã xác định một ACL access cấp cho `nam` tại `/srv/catalog-export` và cần bỏ:

```bash
sudo setfacl -x u:nam /srv/catalog-export
getfacl -p /srv/catalog-export
```

Nếu còn một default ACL riêng cấp cho Nam trên thư mục đó, cần xử lý riêng sau khi xác nhận:

```bash
sudo setfacl -x d:u:nam /srv/catalog-export
getfacl -p /srv/catalog-export
```

`setfacl -x` gỡ mục được chỉ định; nó không phải phép xóa mọi quyền của người đó trên toàn bộ hệ thống. [setfacl(1)](https://www.man7.org/linux/man-pages/man1/setfacl.1.html)

Gỡ default ACL không sửa những ACL đã được các tệp con kế thừa trước đó. Gỡ một ACL cũng không lấy đi quyền đến từ chủ sở hữu, nhóm khác hoặc quyền dành cho mọi người. Cần kiểm tra phạm vi dữ liệu đã được xác định, không chạy xóa ACL đệ quy trên một cây lớn chỉ để “làm sạch”.

Đặc biệt, rà soát khả năng ghi vào chương trình, script triển khai, cấu hình được tiến trình đặc quyền đọc và unit/drop-in. Một người đã mất quyền restart trực tiếp nhưng vẫn sửa được mã được hệ thống tự chạy có thể vẫn tác động đến dịch vụ.

### Bước 5: xử lý phiên và tiến trình đã có

Quan sát trước:

```bash
loginctl user-status nam
loginctl show-user nam -p Sessions -p Linger
ps -U nam -u nam -o pid=,ppid=,uid=,euid=,comm=
```

Việc thay đổi thành viên nhóm không cập nhật ngược danh sách nhóm đã được lưu trong mọi tiến trình. Tiến trình Linux mang các ID và nhóm bổ sung trong trạng thái của nó; tiến trình con kế thừa bản sao danh tính theo cơ chế tạo tiến trình. [credentials(7)](https://man7.org/linux/man-pages/man7/credentials.7.html)

Khi đã xác định những phiên của Nam cần kết thúc và đã chuyển hoặc dừng tác vụ hợp lệ, ví dụ:

```bash
sudo loginctl terminate-user nam
```

Nếu còn user service được duy trì nhờ lingering và không còn được phép, xử lý trạng thái đó theo quyết định vòng đời, chẳng hạn:

```bash
sudo loginctl disable-linger nam
```

`terminate-user` kết thúc các phiên và tài nguyên gắn với người dùng theo phạm vi logind quản lý. Lingering cho phép user manager tồn tại ngoài thời gian đăng nhập. Các thao tác này được mô tả trong [loginctl](https://www.freedesktop.org/software/systemd/man/latest/loginctl.html).

Không coi đó là bằng chứng mọi tiến trình từng được Nam tạo đều đã biến mất. Một tiến trình có thể chạy trong system unit, đã đổi danh tính hoặc thuộc cơ chế khởi chạy khác. Cần kiểm tra theo unit, cgroup, tác vụ và lịch sử hoạt động đã xác định.

Tương tự, tìm theo UID của Nam không thấy một tiến trình root có nguồn gốc từ phiên trước không có nghĩa tiến trình đó không tồn tại. Thu hồi cần gắn với nguồn khởi chạy, không chỉ tên hiển thị ở hiện tại.

### Bước 6: chuyển tác vụ tự động khỏi tài khoản cá nhân

Những tác vụ có thể tiếp tục hoạt động gồm:

- Cron cá nhân hoặc cron hệ thống gọi script trong home của Nam.
- Timer và user service.
- Runner hoặc agent triển khai.
- Tác vụ sao lưu có khóa nằm trong tài khoản cá nhân.
- Script hoặc cấu hình tham chiếu đường dẫn `/home/nam`.

Với quyền phù hợp, có thể đọc crontab của tài khoản đã xác định:

```bash
sudo crontab -u nam -l
```

Lệnh `-l` liệt kê, không xóa lịch. Chức năng này được mô tả trong [crontab(1)](https://man7.org/linux/man-pages/man1/crontab.1.html).

Nếu một job vẫn cần chạy, chuyển sang cơ chế được nhóm quản lý, cập nhật quyền và bí mật rồi kiểm tra một lần chạy thực tế. Chỉ sao chép nội dung crontab chưa đủ nếu job còn dùng đường dẫn home, biến môi trường hoặc credential của Nam.

Sau chuyển giao, vô hiệu hóa lịch cũ và kiểm tra không có hai bản job chạy song song. Đừng xóa tác vụ trước khi biết nó làm gì, cũng đừng giữ mãi tác vụ mang danh tính cá nhân chỉ vì nó vẫn đang chạy.

## 9. Luân chuyển và thu hồi bí mật ứng dụng

Đổi mật khẩu Linux không đổi mật khẩu cơ sở dữ liệu, token API hoặc khóa truy cập registry. Cần lập danh sách **bí mật mà người cũ đã có khả năng đọc hoặc sử dụng**, không chỉ những bí mật họ nói đang dùng.

Với dịch vụ vẫn hoạt động, một trình tự bàn giao theo kế hoạch là:

1. Tạo thông tin xác thực thay thế theo đúng phạm vi cần thiết.
2. Cấp cho quy trình triển khai hoặc dịch vụ qua cơ chế quản lý đã chọn.
3. Cập nhật thành phần tiêu thụ và nạp lại hoặc khởi động lại theo hành vi ứng dụng.
4. Kiểm tra tác vụ thực tế dùng credential mới.
5. Thu hồi credential cũ ở phía phát hành.
6. Xử lý các phiên hoặc kết nối đã được xác thực bằng credential cũ theo cơ chế của hệ thống đích.
7. Kiểm chứng credential cũ bị từ chối và ghi định danh kết quả vào hồ sơ.

Một số hệ thống hỗ trợ hai credential cùng tồn tại trong khoảng chuyển đổi; số khác yêu cầu một khoảng gián đoạn được lên kế hoạch. Không giả định đổi giá trị trong tệp cấu hình đồng nghĩa tiến trình đã đọc lại nó.

Thu hồi mật khẩu hoặc token mới dùng để mở kết nối cũng chưa chắc đóng một kết nối đã xác thực từ trước. Cơ sở dữ liệu, proxy và ứng dụng có cách quản lý phiên riêng; phải kiểm tra bên phát hành và bên tiêu thụ.

Báo cáo chỉ cần mã credential, phiên bản hoặc dấu vân tay, nơi đã triển khai và thời điểm thu hồi. Không ghi giá trị bí mật vào tài liệu bàn giao, dòng lệnh hoặc đầu ra chụp lại.

Kế hoạch quay lui nên dùng một phiên bản cấu hình hợp lệ và credential còn được quản lý. Sau thời điểm đã phải chặn người cũ, việc khôi phục credential họ còn giữ làm mất mục tiêu thu hồi; cần thiết kế cách phục hồi dịch vụ mà không mở lại đường đó.

## 10. Kiểm chứng phải bao gồm cả quyền bị chặn và chức năng còn chạy

Một kiểm tra tốt cần nêu rõ danh tính, nguồn truy cập, hành động, thời điểm và kết quả mong đợi.

| Mục tiêu | Phép kiểm tra phù hợp |
|---|---|
| Nam không mở được truy cập mới đã bị thu hồi | Thử xác thực mới có kiểm soát qua đúng đường và đối chiếu nhật ký từ chối |
| Nam không giữ quyền vận hành cũ | Kiểm tra policy, nhóm, ACL và hành động liên quan trong ngữ cảnh được kiểm soát |
| Phiên cũ đã được xử lý | Kiểm tra logind, unit/cgroup, kết nối và tiến trình đã được kiểm kê |
| Credential cũ mất hiệu lực | Kiểm chứng ở hệ thống phát hành; xét riêng phiên đang tồn tại |
| Linh vận hành được | Dùng danh tính riêng của Linh thực hiện hành động đã được bàn giao |
| Catalog API vẫn phục vụ | Kiểm tra tiến trình, hành vi ứng dụng và kết nối đến tài nguyên cần thiết |
| Tác vụ định kỳ vẫn chạy đúng | Quan sát lần chạy sau chuyển giao và xác minh không chạy trùng |

Không yêu cầu người đã mất quyền gửi lại khóa riêng để thử. Dùng phương án kiểm thử được tổ chức quản lý hoặc bằng chứng phía hệ thống đủ chứng minh mục tiêu; nếu chưa kiểm tra được, ghi rõ phần chưa xác minh.

Với unit đã biết, quan sát:

```bash
systemctl is-active catalog-api.service
systemctl show catalog-api.service -p MainPID -p User -p Group
```

Trạng thái `active` là một dữ kiện về unit, không chứng minh API xử lý được nghiệp vụ. Cần một phép kiểm tra ứng dụng cụ thể, chẳng hạn yêu cầu đọc được tài nguyên thử và cập nhật được dữ liệu thử trong phạm vi cho phép.

Dùng phiên mới của người nhận để kiểm tra quyền mới. Một phiên cũ có thể còn nhóm cũ hoặc thiếu nhóm vừa được cấp, làm kết quả không phản ánh đúng quá trình thiết lập quyền sau bàn giao.

## 11. Khi dịch vụ thực sự ngừng hoạt động

Ngừng dịch vụ là một nhánh riêng, không phải phần bắt buộc của bàn giao người vận hành.

### Dừng mọi tác nhân có thể khởi chạy lại

Kiểm tra service, timer, socket, path unit, cron, bộ điều phối bên ngoài và hệ thống triển khai. Nếu chỉ dừng service nhưng timer hoặc socket còn hoạt động, dịch vụ có thể được kích hoạt lại.

Phân biệt:

- `stop` tác động đến trạng thái chạy hiện tại.
- `disable` xử lý các liên kết enablement, không tự dừng tiến trình khi không đi kèm lựa chọn dừng.
- `mask` ngăn unit được kích hoạt theo cơ chế systemd bằng cách che định nghĩa unit; cần dùng có chủ đích.

Các khác biệt được mô tả trong [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

Ví dụ chỉ dành cho trường hợp đã xác nhận phải ngừng các unit tương ứng:

```bash
sudo systemctl disable --now catalog-refresh.timer
sudo systemctl stop catalog-api.service
```

Unit trong ví dụ phải được thay bằng tập tác nhân thực tế đã kiểm kê. Không dừng hàng loạt unit có tên gần giống để thay thế bước xác định phụ thuộc.

Khi dừng service, xem cách nó xử lý tiến trình con. `KillMode=control-group` là mặc định systemd thông dụng để xử lý các tiến trình còn lại trong cgroup; cấu hình `process` hoặc `none` có thể để sót tiến trình. [systemd.kill](https://www.freedesktop.org/software/systemd/man/latest/systemd.kill.html)

### Xử lý dữ liệu và thông tin xác thực trước khi xóa bản ghi

Trước khi quyết định xóa tài khoản dịch vụ:

1. Xác nhận không còn unit, job hoặc hệ thống khác cần danh tính đó.
2. Thu hồi credential và kết nối bên ngoài theo kế hoạch ngừng dịch vụ.
3. Ghi lại UID/GID và danh sách vị trí dữ liệu liên quan.
4. Lưu giữ dữ liệu, cấu hình và bằng chứng cần thiết theo thời hạn đã xác định.
5. Chuyển quyền sở hữu có chủ đích đối với dữ liệu cần giữ.
6. Chỉ xóa tài khoản khi không còn phụ thuộc chưa được xử lý.

Có thể khảo sát bằng UID trong những cây dữ liệu đã xác định thuộc phạm vi, ví dụ với UID giả định `998`:

```bash
find /var/lib/catalog-api -xdev -uid 998 -print
```

Phạm vi trên chỉ kiểm tra một cây và không đi sang hệ thống tệp khác; nó không chứng minh không còn tệp ở vị trí khác. Cần đưa các điểm lưu trữ liên quan vào kế hoạch kiểm kê.

Xóa tài khoản không xóa tự động mọi tệp mang UID đó. Tùy chọn xóa home của công cụ cũng không bao phủ mọi vị trí dữ liệu bên ngoài home. [userdel(8)](https://man7.org/linux/man-pages/man8/userdel.8.html)

Nếu UID được tái sử dụng khi dữ liệu cũ vẫn giữ số sở hữu đó, một danh tính mới có thể được đối chiếu như chủ cũ. Giữ bản ghi UID/GID giúp điều tra và xử lý dữ liệu trước khi tái cấp số.

Với tài khoản do gói phần mềm quản lý, kiểm tra quy trình gỡ hoặc giữ tài khoản của gói. Không xóa thủ công một danh tính mà gói hoặc quy trình triển khai vẫn cần dùng lại.

## 12. Ca thực hành: bàn giao Catalog API từ Nam sang Linh

### Dữ kiện ban đầu

Đây là tình huống giả định, không phải yêu cầu thực hiện thao tác trên hệ thống thật. Các số, tên và quan hệ bên dưới chỉ áp dụng cho ca này.

Catalog API phải tiếp tục phục vụ sau khi Nam rời tổ chức tại thời điểm T. Linh là người tiếp nhận. Tài khoản dịch vụ không chấm dứt vòng đời.

Thông tin tài khoản:

```text
catalog-api:x:998:998:Catalog API:/var/lib/catalog-api:/usr/sbin/nologin
nam:x:1004:1004:Nam Nguyen:/home/nam:/bin/bash
linh:x:1008:1008:Linh Tran:/home/linh:/bin/bash
```

Trạng thái trước bàn giao:

| Thành phần | Dữ kiện |
|---|---|
| Tài khoản và nhóm | Đều do máy quản lý cục bộ |
| Nhóm `catalog-ops` | GID `2500`; Nam đang là thành viên; Linh chưa là thành viên |
| Quyền của nhóm vận hành | Được ủy quyền xem trạng thái và restart đúng `catalog-api.service` |
| Các quyền ủy quyền khác | Không có trong phạm vi ca; Nam không có quyền root tùy ý hoặc phiên root |
| Unit | System unit, khai báo `User=catalog-api`, `Group=catalog-api` |
| Tiến trình dịch vụ | PID giả định `4200`, UID/GID `998`, độc lập với phiên của Nam |
| Mã và unit | Do root quản lý; Nam không có quyền sửa trực tiếp |
| Dữ liệu trạng thái | `/var/lib/catalog-api`, do UID/GID `998` sở hữu |
| Dữ liệu xuất | `/srv/catalog-export` có ACL cấp trực tiếp `user:nam:r-x`; không có default ACL cho Nam |
| SSH của Nam | Khóa `K-NAM` được chấp nhận tại tệp đã xác định cho tài khoản `nam` |
| Nguồn SSH khác | Không có nguồn khóa khác, chứng thư hoặc xác thực ngoài nào trong ca |
| Phiên đang mở | Nam có một phiên SSH với tiến trình `5100`; nhóm tiến trình vẫn chứa GID `2500` |
| Job sao lưu | Crontab của Nam gọi script trong `/home/nam` lúc 02:00 |
| Bí mật sao lưu | Credential `BACKUP-OLD` mà Nam biết |
| Bí mật cơ sở dữ liệu | Credential `DB-OLD` mà Nam đã đọc được |
| Kết nối cơ sở dữ liệu | `CONN-77` của dịch vụ đã xác thực bằng `DB-OLD` |
| Hành vi cơ sở dữ liệu trong ca | Thu hồi `DB-OLD` chặn xác thực mới, nhưng không tự đóng `CONN-77` |
| Đường quản trị | Một quản trị viên khác có tài khoản độc lập còn hoạt động |
| Phạm vi còn lại | Không có quyền, job hay credential khác ngoài dữ kiện đã cho |

Nhóm Platform vẫn chịu trách nhiệm dịch vụ. Dữ liệu và nhật ký phải được giữ để đối chiếu sau bàn giao.

### Đề bài

Hãy lập một kế hoạch đáp ứng đồng thời:

1. Catalog API tiếp tục chạy bằng UID `998`.
2. Linh có quyền vận hành theo vai trò đã cho.
3. Sau T, Nam không còn quyền đăng nhập, vận hành hoặc đọc dữ liệu theo các đường đã nêu.
4. Job sao lưu vẫn chạy nhưng không còn phụ thuộc `/home/nam` và credential cũ.
5. Credential mà Nam biết không còn tạo được quyền sử dụng tài nguyên.
6. Bằng chứng đủ để người khác biết đã kiểm tra những gì.

Trả lời thêm các câu hỏi:

- Có cần xóa `catalog-api` hoặc đổi chủ `/var/lib/catalog-api` sang Linh không?
- Sau khi xóa Nam khỏi `catalog-ops`, tiến trình `5100` có tự mất GID `2500` không?
- Chỉ gỡ `K-NAM` có đóng phiên SSH cũ không?
- Chỉ thu hồi `DB-OLD` có xử lý xong kết nối `CONN-77` không?
- Nếu `systemctl is-active` trả `active`, đã đủ nghiệm thu chưa?

### Gợi ý tự đối chiếu: chuyển giao trước thời điểm T

Một phương án bàn giao theo kế hoạch:

1. Ghi UID/GID, unit, đường dữ liệu, policy, ACL, khóa, job và định danh credential vào hồ sơ.
2. Cấp Linh đúng vai trò `catalog-ops`; kiểm tra từ phiên mới của Linh rằng các thao tác được giao thực hiện được.
3. Giữ `catalog-api` cùng UID/GID `998` và quyền dữ liệu hiện có, vì đây vẫn là danh tính chạy ứng dụng.
4. Chuyển script và lịch sao lưu sang cơ chế nhóm quản lý, ngoài home của Nam; cấu hình quyền tối thiểu phù hợp cho job mới.
5. Cấp credential sao lưu thay thế, chạy thử bản mới và vô hiệu hóa lịch cũ để tránh chạy trùng.
6. Tạo credential cơ sở dữ liệu thay thế, cập nhật nơi ứng dụng nhận bí mật và thực hiện cách nạp lại được ứng dụng hỗ trợ.
7. Kiểm tra một kết nối cơ sở dữ liệu mới dùng credential thay thế; không chỉ quan sát truy vấn thành công trên `CONN-77`.
8. Xác định cách kết thúc `CONN-77` và những kết nối tương tự trong phạm vi ca mà không làm mất dữ liệu cần giữ.

Trình tự chính xác của lần chuyển credential phụ thuộc khả năng ứng dụng nạp lại và khả năng hệ thống đích cho hai credential cùng tồn tại. Kế hoạch phải nêu khoảng gián đoạn nếu không hỗ trợ chuyển đổi liền mạch.

### Gợi ý tự đối chiếu: tại thời điểm T

Tại điểm cắt quyền đã xác định:

- Chặn tài khoản cá nhân Nam tại nguồn cục bộ bằng biện pháp phù hợp và xác minh trạng thái.
- Thu hồi `K-NAM` tại nguồn chấp nhận đã cho.
- Xóa Nam khỏi `catalog-ops` và gỡ mục ACL trực tiếp trên `/srv/catalog-export`.
- Kết thúc phiên của Nam và xác minh tiến trình `5100` đã được xử lý.
- Thu hồi `DB-OLD` và `BACKUP-OLD` tại hệ thống phát hành.
- Đóng `CONN-77` theo cơ chế quản lý phiên của cơ sở dữ liệu trong ca; xác minh dịch vụ dùng kết nối hợp lệ mới.
- Xác nhận crontab cũ không còn tạo tác vụ và quy trình triển khai không dựng lại quyền cũ.

Không xóa tài khoản dịch vụ. Không đổi chủ dữ liệu ứng dụng sang Linh chỉ vì Linh nhận trách nhiệm. Những thay đổi đó không phục vụ mục tiêu thu hồi quyền của Nam trong ca này.

### Gợi ý tự đối chiếu: nghiệm thu sau T

| Mục kiểm tra | Kết quả cần có |
|---|---|
| Đăng nhập mới bằng `K-NAM` | Bị từ chối tại đường đã kiểm kê |
| Trạng thái tài khoản Nam | Được chặn theo chính sách của ca |
| Nhóm và ACL | Không còn đường cấp quyền cũ cho Nam |
| Phiên và tiến trình `5100` | Đã kết thúc; không dùng kết quả tra cứu nhóm để thay cho kiểm tra này |
| Vận hành bằng Linh | Thực hiện được đúng các hành động đã bàn giao |
| PID và danh tính dịch vụ | Dịch vụ đang chạy với danh tính dự kiến; PID có thể đổi nếu đã restart |
| Kết nối cơ sở dữ liệu mới | Xác thực thành công bằng credential thay thế |
| `DB-OLD`, `BACKUP-OLD` | Bị thu hồi, không dùng được cho xác thực mới |
| `CONN-77` | Đã đóng theo yêu cầu của ca |
| Sao lưu | Bản mới chạy thành công, không phụ thuộc home Nam và không chạy trùng lịch cũ |
| Dữ liệu và nhật ký | Còn nguyên theo yêu cầu lưu giữ |

Câu trả lời cho các câu hỏi phụ:

1. **Không cần xóa tài khoản dịch vụ hoặc đổi chủ dữ liệu sang Linh.** Trách nhiệm vận hành chuyển người; danh tính ứng dụng vẫn có vòng đời riêng.
2. **Tiến trình cũ không tự nhận danh sách nhóm mới.** GID `2500` của `5100` cần được xét như trạng thái đang sống.
3. **Gỡ khóa không tự đóng kết nối đã xác thực.** Cần xử lý phiên cũ.
4. **Thu hồi `DB-OLD` chưa xử lý hết `CONN-77` theo dữ kiện.** Phải đóng kết nối cũ và kiểm chứng kết nối thay thế.
5. **`active` chưa đủ.** Cần cả hành vi ứng dụng, quyền người nhận, quyền người cũ và tác vụ định kỳ.

## 13. Mẫu biên bản bàn giao có thể đối chiếu

Một biên bản ngắn nhưng có bằng chứng có thể theo mẫu:

```text
Dịch vụ:
Môi trường và các máy trong phạm vi:
Nhóm chịu trách nhiệm:
Người bàn giao:
Người tiếp nhận:
Thời điểm cắt quyền và múi giờ:

Danh tính chạy dịch vụ:
- Tên, UID/GID, nguồn quản lý
- Unit và các tác nhân khởi chạy
- Đường mã, cấu hình, dữ liệu

Quyền người tiếp nhận:
- Vai trò được cấp
- Thời điểm kiểm tra bằng phiên mới
- Hành động được kiểm tra và kết quả

Các đường quyền đã thu hồi:
- Đăng nhập và nguồn danh tính
- Khóa/chứng thư SSH theo định danh
- Nhóm, policy, ACL và quyền ghi
- Phiên, tiến trình và tác vụ tự động

Credential:
- Định danh credential thay thế và phiên bản triển khai
- Credential cũ đã thu hồi tại đâu, lúc nào
- Kết nối/phiên cũ đã được xử lý thế nào

Kiểm tra dịch vụ:
- Trạng thái unit và danh tính tiến trình
- Kết quả kiểm tra chức năng
- Kết quả tác vụ sao lưu hoặc job liên quan

Dữ liệu và bằng chứng:
- Vị trí lưu giữ
- Người có quyền truy cập
- Thời hạn hoặc quyết định xử lý tiếp

Phần chưa xác minh:
- Nội dung còn thiếu
- Người chịu trách nhiệm
- Thời hạn hoàn tất
```

Không ghi “đã thu hồi hoàn toàn” khi vẫn còn một credential chưa xác định, một job chưa chuyển hoặc một kết nối cũ chưa được xử lý. Báo cáo cần phân biệt việc đã làm với kết quả đã kiểm chứng.

Nếu sau bàn giao phát hiện một đường quyền mới, bổ sung kiểm kê, xử lý và kiểm chứng đường đó. Mục tiêu là trạng thái truy cập thực tế phù hợp với trách nhiệm mới, cùng khả năng vận hành liên tục của dịch vụ cần giữ.

## 14. Những lỗi khiến bàn giao chưa hoàn tất

| Cách làm | Vấn đề còn lại |
|---|---|
| Chỉ đổi mật khẩu tài khoản cá nhân | Khóa SSH, token, phiên và quyền khác có thể vẫn còn |
| Chỉ đặt `nologin` | Dịch vụ hoặc tác vụ tự động vẫn có thể dùng danh tính; các đường không chạy shell cần xét riêng |
| Chỉ xóa khỏi nhóm | Tiến trình cũ, ACL trực tiếp hoặc policy khác vẫn có thể cấp quyền |
| Xóa tài khoản người cũ ngay từ đầu | Có thể làm gián đoạn job hoặc mất mốc UID trước khi kiểm kê |
| Xóa tài khoản dịch vụ vì người tạo nó rời đi | Tác động sai vòng đời và có thể làm dịch vụ không khởi động được |
| Giao người nhận mật khẩu của người cũ | Không tạo được ranh giới danh tính và bằng chứng trách nhiệm rõ ràng |
| Đổi mọi dữ liệu sang UID của người tiếp nhận | Buộc ứng dụng phụ thuộc một tài khoản cá nhân khác |
| Sửa credential trong tệp nhưng không kiểm tra nạp lại | Tiến trình vẫn có thể dùng giá trị đã đọc trước đó |
| Thu hồi credential nhưng bỏ qua phiên đã xác thực | Kết nối cũ có thể tiếp tục theo cơ chế hệ thống đích |
| Chỉ kiểm tra unit `active` | Chưa chứng minh ứng dụng, job và quyền bàn giao hoạt động đúng |
| Dừng service nhưng bỏ tác nhân kích hoạt | Dịch vụ có thể được khởi chạy lại |
| Phục hồi bằng credential cũ sau điểm cắt quyền | Mở lại chính đường truy cập cần thu hồi |

Quản lý tài khoản dịch vụ hiệu quả đòi hỏi biết danh tính nào đang thực hiện công việc, quyền đến từ đâu và trạng thái nào còn sống sau khi dữ liệu cấu hình thay đổi. Bàn giao hoàn tất khi các quyền được chuyển đúng người, các đường cũ bị thu hồi theo phạm vi đã xác định và chức năng cần giữ được kiểm chứng.
