# Thiết kế thư mục chia sẻ cho nhóm làm việc và dịch vụ

Một thư mục “dùng chung” thường chứa nhiều nhu cầu khác nhau: thành viên nhóm cùng sửa bản nháp, dịch vụ chỉ đọc dữ liệu đã công bố, và dịch vụ tạo kết quả để con người xem. Nếu cấp cùng một bộ quyền cho tất cả các nhu cầu đó, bạn dễ mở nhầm quyền ghi hoặc khiến dịch vụ phụ thuộc vào tài khoản cá nhân.

Bài học thuộc phần **Phân quyền**, sử dụng Ubuntu và hệ thống tệp cục bộ hỗ trợ quyền Linux cùng ACL POSIX. Mục tiêu là thiết kế từ yêu cầu, rồi kiểm chứng bằng đúng danh tính. Phần lab dùng một cây thư mục mới, với các tài khoản thử đã được môi trường cấp sẵn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chuyển yêu cầu cộng tác thành ma trận chủ thể, vùng dữ liệu và thao tác.
- Tách vùng nhóm ghi, vùng dịch vụ đọc và vùng dịch vụ ghi.
- Kết hợp chủ sở hữu, nhóm, setgid và default ACL theo đúng vai trò.
- Kiểm tra quyền trên cả tệp lẫn thư mục chứa và các thư mục cha.
- Phân biệt quyền của tài khoản dịch vụ với môi trường thực thi của tiến trình dịch vụ.
- Thiết kế các phép thử được phép và phải bị từ chối.
- Đánh giá giới hạn của quyền tệp đối với việc công bố dữ liệu và bảo vệ kết quả.

## 1. Bắt đầu bằng yêu cầu thao tác

### 1.1. “Có quyền ghi” chưa phải một yêu cầu đủ rõ

Cần tách ít nhất các thao tác:

| Thao tác | Đối tượng quyền cần quan tâm |
|---|---|
| Đi qua một đường dẫn đã biết | Quyền x của các thư mục trên đường |
| Liệt kê tên trong thư mục | Quyền r và các điều kiện đi kèm của thư mục |
| Đọc nội dung tệp | Quyền r của tệp cùng đường dẫn truy cập |
| Sửa nội dung tệp đã có | Quyền w của tệp cùng đường dẫn truy cập |
| Tạo một tên mới | Quyền w và x của thư mục chứa |
| Xóa hoặc đổi tên một mục | Quyền của thư mục chứa và các điều kiện như sticky bit |
| Đổi chủ sở hữu, ACL hoặc mode | Quyền quản lý metadata phù hợp, không chỉ quyền ghi nội dung |

Một người không ghi được nội dung tệp vẫn có thể xóa tên tệp nếu được ghi vào thư mục chứa và các điều kiện khác cho phép. Vì vậy, thiết kế “kết quả chỉ đọc” phải xét thư mục chứa, không chỉ chmod 440 trên từng tệp.

Quyền đường dẫn và cơ chế xóa tên được mô tả trong [unlink(2)](https://man7.org/linux/man-pages/man2/unlink.2.html).

### 1.2. Xác định các chủ thể độc lập

Một mô hình điển hình có:

- **Quản trị viên:** thiết lập cấu trúc và chính sách.
- **Nhóm biên tập:** những tài khoản người dùng cần cùng sửa dữ liệu.
- **Tài khoản dịch vụ:** danh tính chạy chương trình xử lý.
- **Người ngoài nhóm:** cần bị từ chối trong phạm vi dữ liệu nội bộ.

Không dùng chung tài khoản cá nhân cho cả con người và dịch vụ chỉ để dễ có quyền. Tài khoản dịch vụ cần có vòng đời và phạm vi quyền riêng.

Các phép thử trong bài giả định tiến trình thông thường, không có đặc quyền bỏ qua kiểm tra quyền. Việc root đọc được một tệp không xác nhận chính sách cho nhóm hoặc dịch vụ đã đúng.

### 1.3. Viết ma trận trước khi chọn mode

Ví dụ yêu cầu:

| Vùng | Nhóm biên tập | Dịch vụ báo cáo | Người ngoài |
|---|---|---|---|
| work | Đọc, tạo, cùng sửa, quản lý tên trong vùng | Không truy cập | Không truy cập |
| published | Công bố, đọc và cập nhật dữ liệu | Đọc và đi qua; không ghi | Không truy cập |
| results | Đọc và đi qua; không sửa/xóa kết quả | Tạo, đọc, cập nhật, quản lý kết quả | Không truy cập |
| Thư mục cấu trúc cha | Đọc/đi qua; không thay cấu trúc | Chỉ đi qua đường dẫn cần thiết | Không truy cập |

Ma trận có hai chiều dễ bị bỏ sót:

1. Những thao tác phải thành công.
2. Những thao tác phải bị từ chối.

Nếu chỉ thử “nhóm đọc được” mà không thử “nhóm không xóa được kết quả”, bạn chưa kiểm tra hết thiết kế.

## 2. Tách cấu trúc và quyền theo vùng

### 2.1. Cây minh họa

~~~text
/srv/duan/
├── work/         Nhóm cùng làm bản nháp
├── published/    Nhóm công bố, dịch vụ chỉ đọc
└── results/      Dịch vụ ghi, nhóm chỉ đọc
~~~

Đường dẫn trên là ví dụ thiết kế. Không chạy lệnh sửa lên một thư mục có sẵn cùng tên mà chưa xác định chủ sở hữu và dữ liệu.

Một đường dẫn riêng cho mỗi vùng giúp diễn đạt chính sách rõ hơn việc trộn mọi tệp vào một thư mục rồi cố phân biệt bằng tên.

### 2.2. Mô hình tài khoản và nhóm

Dùng các tên minh họa:

| Tên | Vai trò |
|---|---|
| project-edit | Nhóm biên tập |
| editor-a, editor-b | Hai thành viên thử của nhóm |
| report-svc | Tài khoản dịch vụ; có nhóm chính riêng |
| outsider | Tài khoản thử ngoài nhóm và ngoài dịch vụ |

Dịch vụ **không thuộc project-edit** trong mô hình này. Nếu thêm nó vào nhóm biên tập chỉ để đọc published, nó có thể nhận quyền ghi hoặc truy cập work ngoài yêu cầu.

Quyền đọc published được cấp riêng bằng ACL của tài khoản dịch vụ. Quyền ghi results đến từ việc dịch vụ sở hữu vùng đó.

### 2.3. Đặt quyền cho thư mục cha có chủ đích

Nếu /srv/duan cho project-edit quyền w, nhóm có thể thay đổi tên các vùng con theo các điều kiện quyền liên quan. Khi đó, chỉ bảo vệ nội dung results bằng mode riêng chưa đủ để bảo vệ vị trí của cả vùng.

Vì vậy, thư mục cấu trúc cha thuộc root, nhóm project-edit chỉ có r-x. Dịch vụ được cấp --x trên cha để đi tới published và results theo đường dẫn đã biết.

Không có r trên cha chỉ hạn chế việc liệt kê tên trực tiếp ở đó; nó không phải cơ chế che giấu chắc chắn tên đường dẫn. Quyền của từng vùng con mới quyết định dịch vụ có vào được vùng đó hay không.

### 2.4. Bảng cấu hình dự kiến

| Vùng | Owner | Nhóm sở hữu | Mode phần cơ bản kèm setgid | Bổ sung |
|---|---|---|---:|---|
| duan | root | project-edit | 2750 | Access ACL cho report-svc: --x; mask r-x |
| work | root | project-edit | 2770 | Default ACL cho nhóm rwx; không cấp dịch vụ |
| published | root | project-edit | 2770 | Access/default ACL cho report-svc: r-x |
| results | report-svc | project-edit | 2750 | Default ACL cho nhóm r-x |

Ở các vùng có ACL mở rộng, các bit group của mode có thể biểu diễn mask; phải đọc ACL đầy đủ thay vì chỉ đọc con số.

Bảng này chưa bao gồm bí mật xác thực, mã chương trình hoặc cấu hình nhạy cảm. Chúng cần một phạm vi riêng, không nằm trong vùng mà nhóm có thể sửa chỉ vì cùng thuộc dự án.

## 3. Chọn cơ chế cho đúng nhiệm vụ

### 3.1. Nhóm sở hữu xác định lớp cộng tác

Nhóm project-edit giúp nhiều người nhận quyền theo cùng chính sách mà không phải thêm từng người vào ACL của mọi tệp.

Khi dùng LDAP hoặc Active Directory, cần xác nhận GID thực tế, nguồn phân giải và nhóm trong tiến trình. Tên nhóm giống nhau trên hai máy không tự bảo đảm số GID nhất quán.

Thay đổi thành viên nhóm cũng không tự cập nhật mọi shell và tiến trình đã chạy. Kiểm tra bằng danh tính thực tế của lần truy cập, không chỉ nhìn bản ghi mới trong danh bạ.

### 3.2. Setgid định hướng nhóm cho đối tượng mới

Trên thư mục Linux, setgid giúp đối tượng mới nhận nhóm của thư mục cha; thư mục con mới còn kế thừa bit setgid theo cơ chế liên quan. Xem [mkdir(2)](https://man7.org/linux/man-pages/man2/mkdir.2.html) và [open(2)](https://man7.org/linux/man-pages/man2/open.2.html).

Điều này giúp tệp mới trong work hoặc published tiếp tục thuộc project-edit, thay vì mỗi người tạo ra một nhóm sở hữu khác.

Setgid không tự cấp w. Một tệp thuộc đúng nhóm nhưng chỉ có group r-- vẫn không cho nhóm sửa.

Ở results, thư mục có thể do report-svc sở hữu nhưng mang nhóm project-edit. Dịch vụ ghi bằng quyền owner; nhóm của tệp mới được định hướng bởi thư mục, không cần thêm dịch vụ vào nhóm biên tập chỉ vì mục đích chia sẻ kết quả đọc.

### 3.3. Default ACL định hướng quyền mới tạo

Access ACL áp dụng cho đối tượng hiện tại. Default ACL của thư mục cung cấp mẫu quyền khi tạo đối tượng mới. Hai phần phải được thiết kế riêng. Xem [acl(5)](https://man7.org/linux/man-pages/man5/acl.5.html).

Mẫu mong muốn trong ví dụ:

| Vùng | Quyền thư mục mới | Quyền tệp dữ liệu tạo với mode 0666 |
|---|---|---|
| work | Owner/group rwx, other không có | Owner/group rw, other không có |
| published | Owner/group rwx; dịch vụ r-x | Owner/group rw; dịch vụ r-- |
| results | Dịch vụ rwx; nhóm r-x | Dịch vụ rw; nhóm r-- |

Không đặt x hiệu lực cho mọi tài liệu chỉ để thư mục đi qua được. ACL kế thừa được giới hạn bởi mode mà ứng dụng yêu cầu khi tạo.

### 3.4. Umask là một phần của môi trường tạo

Nếu không có default ACL, umask ảnh hưởng các bit được bật khi tạo mới. Nếu có default ACL, cơ chế tạo dùng ACL kế thừa rồi giới hạn theo mode yêu cầu, thay vì trừ tiếp umask như một lớp độc lập. Xem [umask(2)](https://man7.org/linux/man-pages/man2/umask.2.html).

Các giới hạn thực tế cần kiểm tra:

- Ứng dụng có thể yêu cầu 0600, làm quyền hiệu lực của nhóm hoặc dịch vụ không được mở như mẫu dự kiến.
- Ứng dụng có thể chmod lại sau khi tạo.
- Tệp di chuyển trong cùng hệ thống tệp không nhất thiết được tạo lại để nhận default ACL nơi đến.
- Công cụ sao chép có thể giữ mode hoặc ACL từ nguồn.

Vì vậy, thiết kế cần được thử bằng đúng chương trình tạo dữ liệu, không chỉ bằng touch.

## 4. Những chính sách cần chốt trước khi triển khai

### 4.1. Cộng tác có cho phép xóa tệp của nhau không?

Với work có group rwx và không có sticky bit, thành viên có thể quản lý tên trong thư mục theo các điều kiện áp dụng. Đây là lựa chọn cộng tác, không phải lỗi mặc định.

Nếu cần hạn chế xóa/đổi tên mục của người khác, sticky bit có thể phù hợp trong một số mô hình. Tuy nhiên, nó không ngăn sửa nội dung khi tệp vẫn cho nhóm ghi và có thể làm quy trình biên tập thay thế tệp hoạt động khác dự đoán.

Bài mẫu chọn cộng tác có quyền quản lý tên trong work và published. Nếu tổ chức yêu cầu phê duyệt hoặc công bố chỉ qua một bộ phận riêng, cần tách thêm vùng hoặc danh tính công bố.

### 4.2. Dữ liệu công bố vẫn là dữ liệu nhóm có thể sửa

Quyền dịch vụ chỉ đọc published không có nghĩa dữ liệu bất biến hoặc đã được kiểm tra. Nhóm vẫn có thể sửa nội dung dịch vụ đọc.

Không lấy vùng nhóm được ghi làm nơi đặt chương trình dịch vụ, cấu hình nhạy cảm hoặc mã sẽ được tiến trình có đặc quyền thực thi. Quyền tệp phải phản ánh ranh giới giữa dữ liệu đầu vào và thành phần vận hành chương trình.

Nếu dịch vụ cần nhìn một phiên bản đầy đủ, quy trình công bố phải xử lý việc ghi dở, thay thế tên và kiểm tra dữ liệu. Một thao tác đổi tên trong cùng hệ thống tệp có thể giúp công bố một tên hoàn chỉnh, nhưng còn phải kiểm chứng ACL của tệp được đưa vào và cách ứng dụng đọc nó.

### 4.3. Quyền nhóm chỉ đọc không làm kết quả bất biến với dịch vụ

Dịch vụ sở hữu results nên có thể cập nhật hoặc xóa kết quả của chính nó. Bảng quyền chỉ bảo vệ trước các chủ thể không được cấp quyền, không thay thế sao lưu hoặc cơ chế lưu phiên bản.

Một thành viên sở hữu tệp trong vùng cộng tác cũng thường có thể đổi quyền tệp mình sở hữu. Default ACL là mẫu khởi tạo, không phải cơ chế buộc owner giữ nguyên chính sách mãi mãi.

Nếu cần chính sách công bố không cho tác giả tự đổi, phải có một bước tiếp nhận hoặc quyền sở hữu khác được thiết kế rõ ràng, thay vì dựa vào default ACL đơn lẻ.

## 5. Dịch vụ cần được kiểm tra như một tiến trình riêng

### 5.1. Tài khoản phân giải được chưa phải toàn bộ môi trường chạy

Cần xác nhận:

- User và group chính mà dịch vụ dùng.
- Các nhóm bổ sung thực tế.
- Mode mà ứng dụng yêu cầu khi tạo dữ liệu.
- Những đường dẫn được nhìn thấy trong môi trường chạy.
- Các hạn chế ghi, đọc hoặc thực thi của unit và lớp bảo vệ khác.

Thay đổi nhóm trong cơ sở dữ liệu không tự cập nhật tiến trình đã chạy. Việc áp dụng thay đổi vòng đời dịch vụ cần theo kế hoạch vận hành; bài này không yêu cầu khởi động lại dịch vụ thật.

### 5.2. Một đoạn cấu hình systemd minh họa

~~~ini
[Service]
User=report-svc
Group=report-svc
UMask=0027
ProtectSystem=strict
ReadOnlyPaths=/srv/duan/published
ReadWritePaths=/srv/duan/results
InaccessiblePaths=/srv/duan/work
~~~

Đây chỉ là phần thông số liên quan đến thiết kế quyền, không phải unit hoàn chỉnh để sao chép và khởi chạy. Đường dẫn, nhóm chính và các nhu cầu ghi khác phải theo dịch vụ thực tế.

User=/Group= xác định danh tính; nhóm bổ sung còn có thể đến từ cơ sở dữ liệu và SupplementaryGroups=. UMask= đặt môi trường tạo. Các chỉ thị đường dẫn giới hạn góc nhìn/quyền trong namespace; ReadWritePaths= không tự cấp quyền DAC nếu UID/GID hoặc ACL không cho ghi. Xem [systemd.exec(5)](https://man7.org/linux/man-pages/man5/systemd.exec.5.html).

Trong mô hình mẫu, không thêm project-edit vào nhóm bổ sung của dịch vụ chỉ để “cho chắc”. Điều đó mở thêm đường quyền ngoài ma trận.

### 5.3. Kiểm tra cấu hình và tiến trình thật riêng biệt

Khi được phép xem một dịch vụ đang có:

~~~bash
systemctl show "report.service" \
  -p User -p Group -p SupplementaryGroups -p UMask \
  -p ProtectSystem -p ReadOnlyPaths -p ReadWritePaths -p MainPID
~~~

Tên unit là ví dụ, phải thay bằng dịch vụ thật. Kết quả cấu hình chưa xác nhận mọi tiến trình con có cùng ngữ cảnh hoặc mọi đường dẫn đang truy cập được.

Nếu cần đọc thông tin tiến trình, chọn PID thực sự đã quan sát rồi kiểm tra các trường liên quan trong /proc:

~~~bash
awk '/^(Uid|Gid|Groups):/ { print }' "/proc/$service_pid/status"
~~~

service_pid phải được đặt từ PID hiện có, không đoán số. Nếu không có tiến trình hoặc bị giới hạn quyền đọc, ghi giới hạn đó.

Các thử nghiệm sudo -u ở lab phía dưới kiểm chứng lớp quyền theo danh tính. Chúng không tự tái tạo namespace, AppArmor, môi trường hay mọi hạn chế của unit systemd.

## 6. Chuẩn bị phép kiểm chứng trước khi sửa quyền

### 6.1. Chụp metadata và nguồn danh tính

Với một cây có sẵn, cần ghi lại:

~~~text
Đường dẫn thực và loại hệ thống tệp:
UID/GID chủ sở hữu:
Access ACL:
Default ACL:
Bit setgid/sticky:
Thành viên nhóm và danh tính tiến trình:
Các ứng dụng tạo/di chuyển/công bố dữ liệu:
Những thao tác hiện đã hoạt động:
Những thao tác cần thay đổi:
~~~

Có thể dùng id, getent, stat, getfacl và namei. namei giúp nhìn các thành phần đường dẫn; xem [namei(1)](https://man7.org/linux/man-pages/man1/namei.1.html).

Nếu dữ liệu có sẵn, sao lưu metadata quyền và dữ liệu theo phạm vi cần thiết trước khi đổi. Một bản sao lưu ACL không thay thế bản sao lưu nội dung.

Không dùng chown hoặc chmod đệ quy làm bước khám phá cấu hình. Đó là thay đổi dữ liệu, không phải phép đọc.

### 6.2. Ma trận kiểm thử của ví dụ

| Chủ thể | Thao tác thử | Kết quả mong đợi |
|---|---|---|
| editor-a | Tạo bản nháp trong work | Thành công |
| editor-b | Sửa bản nháp do editor-a tạo | Thành công |
| report-svc | Đọc bản nháp trong work | Bị từ chối |
| editor-a | Tạo dữ liệu trong published | Thành công |
| report-svc | Đọc dữ liệu đã công bố | Thành công |
| report-svc | Ghi vào dữ liệu đã công bố | Bị từ chối |
| report-svc | Tạo kết quả trong results | Thành công |
| editor-b | Đọc kết quả | Thành công |
| editor-a | Sửa hoặc xóa kết quả | Bị từ chối |
| outsider | Đọc dữ liệu của cây dự án | Bị từ chối |

Khi một phép thử phải bị từ chối, hãy xác nhận lỗi thực sự liên quan tới quyền. Tệp không tồn tại, sai tên người dùng hoặc thiếu chương trình không phải bằng chứng chính sách quyền đã đúng.

## 7. Lab: dựng cây dùng chung bằng các danh tính thử đã có

### 7.1. Điều kiện và phạm vi

Lab dành cho máy Ubuntu thực hành mà bạn có quyền quản trị, hệ thống tệp cục bộ hỗ trợ ACL POSIX. Nó cần các danh tính thử sau đã được cấp sẵn; tên trong biến có thể thay theo môi trường:

~~~bash
team_group='project-edit'
editor_a='editor-a'
editor_b='editor-b'
service_user='report-svc'
outside_user='outsider'
~~~

Điều kiện phải xác nhận:

1. Hai editor là hai UID khác nhau, không phải root, đều thuộc team_group.
2. service_user là UID riêng, không phải root, có nhóm chính riêng và không thuộc team_group.
3. outside_user không phải root, không trùng các UID trên và không thuộc team_group.
4. Các tài khoản chỉ phục vụ thử nghiệm hoặc đã được cho phép dùng cho lab.
5. Có sudo cho các thao tác quản trị và mô phỏng danh tính được nêu.
6. Các công cụ getfacl, setfacl, stat, mktemp và các lệnh cơ bản có sẵn.

Kiểm tra:

~~~bash
getent group "$team_group"
id "$editor_a"
id "$editor_b"
id "$service_user"
id "$outside_user"

sudo -u "$editor_a" -- id
sudo -u "$editor_b" -- id
sudo -u "$service_user" -- id
sudo -u "$outside_user" -- id

command -v getfacl setfacl stat mktemp
~~~

So sánh các GID số, không chỉ tên. Nếu điều kiện không đáp ứng, dừng phần dựng cây và làm bài tập tình huống ở cuối. Không sửa tài khoản thật hoặc thêm dịch vụ vào một nhóm ngoài mục tiêu để chạy được ví dụ.

Lab không tạo hoặc sửa user/group, không cài unit và không khởi động dịch vụ. Những thao tác đó thuộc phần chuẩn bị môi trường do người quản trị quyết định.

### 7.2. Tạo thư mục gốc mới, không dùng cây dữ liệu hiện có

~~~bash
if lab_root=$(sudo mktemp -d /srv/share-design.XXXXXX); then
    printf 'Cay thuc hanh: %s\n' "$lab_root"
else
    printf 'Khong tao duoc cay thuc hanh; dung tai day.\n' >&2
fi
~~~

Chỉ tiếp tục khi thành công và đường dẫn được in đúng dưới /srv/share-design. Không thay biến bằng /srv, /home hoặc cây dữ liệu đang được sử dụng.

Đặt đường dẫn con và lấy UID dịch vụ sau khi tra cứu thành công:

~~~bash
work_dir="$lab_root/work"
published_dir="$lab_root/published"
results_dir="$lab_root/results"
service_uid=$(id -u "$service_user")
~~~

Kiểm tra lại biến service_uid là UID dịch vụ đã xác nhận ở bước trước, khác 0.

Tạo các thư mục mới:

~~~bash
sudo mkdir -- "$work_dir" "$published_dir" "$results_dir"

sudo chown "root:$team_group" -- "$lab_root" "$work_dir" "$published_dir"
sudo chown "$service_user:$team_group" -- "$results_dir"

sudo chmod 2750 -- "$lab_root" "$results_dir"
sudo chmod 2770 -- "$work_dir" "$published_dir"
~~~

Các lệnh chỉ nhắm những thư mục mới. Ownership được đặt trước, rồi mode được đặt và kiểm tra sau.

### 7.3. Đặt access ACL chính xác cho cây mới

Đầu tiên bỏ default ACL có thể được môi trường cha truyền vào các thư mục mới của chính lab:

~~~bash
sudo setfacl -k -- "$lab_root" "$work_dir" "$published_dir" "$results_dir"
~~~

Đây là xử lý trong cây thử vừa tạo, không phải hướng dẫn tháo ACL trên /srv hoặc dữ liệu có sẵn.

Đặt toàn bộ access ACL của từng vùng:

~~~bash
sudo setfacl --set "u::rwx,u:$service_uid:--x,g::r-x,m::r-x,o::---" \
  -- "$lab_root"

sudo setfacl --set "u::rwx,g::rwx,o::---" \
  -- "$work_dir"

sudo setfacl --set "u::rwx,u:$service_uid:r-x,g::rwx,m::rwx,o::---" \
  -- "$published_dir"

sudo setfacl --set "u::rwx,g::r-x,o::---" \
  -- "$results_dir"
~~~

--set thay ACL cũ của các đối tượng được chọn. Trong lab, đó là các thư mục mới được kiểm soát; không dùng nguyên cách này trên thư mục đang có những mục ACL cần giữ.

Cú pháp thay ACL và xử lý mask được mô tả trong [setfacl(1)](https://man7.org/linux/man-pages/man1/setfacl.1.html).

Đọc lại cả mode và ACL:

~~~bash
sudo stat -c '%a uid=%u gid=%g %n' \
  -- "$lab_root" "$work_dir" "$published_dir" "$results_dir"

sudo getfacl -n -e \
  -- "$lab_root" "$work_dir" "$published_dir" "$results_dir"
~~~

Dự kiến các bit setgid vẫn có ở thư mục theo cấu hình, và các quyền khớp bảng thiết kế. Nếu mode, UID/GID hoặc ACL khác, xử lý sai lệch trước khi tạo dữ liệu thử.

### 7.4. Đặt default ACL theo vùng

work cho nhóm cộng tác:

~~~bash
sudo setfacl -m "d:u::rwx,d:g::rwx,d:o::---" -- "$work_dir"
~~~

published cho nhóm ghi và dịch vụ đọc:

~~~bash
sudo setfacl -m "d:u::rwx,d:u:$service_uid:r-x,d:g::rwx,d:m::rwx,d:o::---" \
  -- "$published_dir"
~~~

results cho dịch vụ ghi và nhóm đọc:

~~~bash
sudo setfacl -m "d:u::rwx,d:g::r-x,d:o::---" -- "$results_dir"
~~~

Thư mục cấu trúc lab_root không đặt default ACL. Việc dịch vụ có --x ở cha không tự truyền mục đó sang work.

~~~bash
sudo getfacl -d -- "$lab_root" "$work_dir" "$published_dir" "$results_dir"
~~~

Đọc riêng mẫu của từng vùng. Không chỉ kiểm tra có chữ default rồi coi mọi mẫu đều đúng.

### 7.5. Tạo và cùng sửa bản nháp bằng đúng người dùng

~~~bash
draft_file="$work_dir/draft.txt"

sudo -u "$editor_a" -- sh -c \
  'umask 077; printf "%s\n" "ban nhap cua editor-a" > "$1"' \
  sh "$draft_file"

sudo -u "$editor_b" -- sh -c \
  'printf "%s\n" "bo sung cua editor-b" >> "$1"' \
  sh "$draft_file"
~~~

Đổi hướng ghi nằm bên trong shell được chạy với danh tính thử. Không viết sudo echo ... > file rồi cho rằng dấu > cũng đang chạy dưới người dùng đích.

Kiểm tra:

~~~bash
sudo stat -c '%a uid=%u gid=%g %n' -- "$draft_file"
sudo getfacl -n -e -- "$draft_file"
sudo -u "$editor_b" -- cat -- "$draft_file"
~~~

Với thao tác tạo dữ liệu thông thường và chính sách đã đặt, dự kiến tệp có mode 660, owner là editor-a, nhóm là project-edit. editor-b có thể bổ sung nội dung.

Thử đọc bằng dịch vụ:

~~~bash
sudo -u "$service_user" -- cat -- "$draft_file"
~~~

Dự kiến bị từ chối vì work không cấp dịch vụ quyền đi qua. Việc dịch vụ có --x trên lab_root không vượt qua quyền của work.

Không chạy các phép thử tiếp nếu bước được phép đã thất bại hoặc bước phải bị chặn lại thành công mà chưa được giải thích.

### 7.6. Công bố dữ liệu và kiểm tra quyền đọc của dịch vụ

~~~bash
input_file="$published_dir/input.csv"

sudo -u "$editor_a" -- sh -c \
  'umask 077; printf "%s\n" "ngay,gia_tri" "2026-01-10,42" > "$1"' \
  sh "$input_file"

sudo stat -c '%a uid=%u gid=%g %n' -- "$input_file"
sudo getfacl -n -e -- "$input_file"

sudo -u "$service_user" -- cat -- "$input_file"
~~~

Dự kiến tệp thuộc editor-a và nhóm project-edit, mode 660. Mục của dịch vụ có hiệu lực r-- dù mục default ban đầu là r-x. Mode tạo tệp dữ liệu không cấp x hiệu lực.

Thử hai thao tác phải bị chặn:

~~~bash
sudo -u "$service_user" -- sh -c \
  'printf "%s\n" "dong-khong-duoc-phep" >> "$1"' \
  sh "$input_file"

sudo -u "$service_user" -- touch -- "$published_dir/service-should-not-create.txt"
~~~

Lệnh đầu thử sửa tệp đã có; lệnh sau thử tạo tên mới. Dự kiến cả hai bị từ chối do quyền tương ứng của tệp và thư mục.

Mỗi lần thử, đọc đúng lỗi và xác nhận đường dẫn. Nếu một lệnh thành công, ghi nhận đó là lỗi thiết kế/triển khai cần tìm nguyên nhân; không tiếp tục coi ma trận đã đạt.

### 7.7. Dịch vụ tạo kết quả, nhóm đọc kết quả

~~~bash
result_file="$results_dir/report.txt"

sudo -u "$service_user" -- sh -c \
  'umask 077; printf "%s\n" "Ket qua thu: 42" > "$1"' \
  sh "$result_file"

sudo stat -c '%a uid=%u gid=%g %n' -- "$result_file"
sudo getfacl -n -e -- "$result_file"

sudo -u "$editor_b" -- cat -- "$result_file"
~~~

Dự kiến owner là report-svc, nhóm là project-edit và mode 640 trong điều kiện lab. Owner dịch vụ có rw, nhóm có r.

Điểm cần xác nhận là dịch vụ không phải thành viên project-edit nhưng tệp vẫn mang nhóm dự án nhờ thư mục setgid. Dịch vụ ghi bằng lớp owner, nhóm đọc bằng lớp group.

Thử sửa và xóa tệp thử bằng editor-a:

~~~bash
sudo -u "$editor_a" -- sh -c \
  'printf "%s\n" "khong-duoc-sua" >> "$1"' \
  sh "$result_file"

sudo -u "$editor_a" -- rm -- "$result_file"
~~~

Dự kiến cả hai bị từ chối. Lệnh xóa ở đây chỉ nhắm tệp giả do lab vừa tạo; không dùng tệp thật để kiểm tra kiểu này.

Nếu chỉ lệnh ghi bị từ chối nhưng xóa thành công, phải xem lại quyền thư mục chứa, không chỉ quyền tệp.

### 7.8. Thử người ngoài và đường dẫn cha

~~~bash
sudo -u "$outside_user" -- cat -- "$input_file"
sudo -u "$service_user" -- ls -- "$lab_root"
sudo -u "$service_user" -- cat -- "$result_file"
~~~

Dự kiến:

| Phép thử | Kết quả |
|---|---|
| outsider đọc input.csv | Bị từ chối |
| Dịch vụ liệt kê trực tiếp lab_root | Bị từ chối do không có r ở cha |
| Dịch vụ mở report.txt bằng đường dẫn đã biết | Thành công |

Điều này minh họa sự khác biệt giữa liệt kê thư mục cha và đi qua đường dẫn. Nó không bảo đảm tên các vùng con không thể bị biết bằng nguồn khác.

Đọc metadata để đối chiếu:

~~~bash
sudo namei -l -- "$result_file"
sudo getfacl -n -e -- "$lab_root" "$results_dir" "$result_file"
~~~

namei không thay thế việc đọc ACL mở rộng. Kết hợp hai loại dữ kiện giúp giải thích vì sao một đường dẫn đi qua được hoặc bị chặn ở một thành phần.

### 7.9. Ghi kết quả

Mỗi hàng kiểm chứng nên có:

~~~text
Danh tính và các UID/GID thực tế:
Thao tác:
Đường dẫn:
Kết quả mong đợi:
Kết quả thực tế hoặc thông báo lỗi:
Metadata liên quan:
Giải thích:
Đạt/chưa đạt:
~~~

Các bước bị từ chối là phần chủ động của ma trận, không phải lỗi cần dùng sudo để vượt qua. Ngược lại, một lỗi không liên quan tới quyền không được tính là kiểm chứng đạt.

Sau khi lớp quyền tệp đạt, một dịch vụ thật vẫn cần bài chạy thử bằng chính chương trình và unit của nó. Kiểm tra mode tạo, kiểu công bố tệp, đường dẫn trong namespace và thông báo ứng dụng.

### 7.10. Dọn dữ liệu thử khi không cần giữ

Lab không tạo tài khoản hay nhóm, nên không cần xóa các danh tính do môi trường cấp.

Trước khi dọn, kiểm tra biến vẫn trỏ tới cây /srv/share-design đã tạo, rồi xem nội dung:

~~~bash
printf 'Cay sap don: %s\n' "$lab_root"
sudo ls -la -- "$lab_root"
sudo ls -la -- "$work_dir" "$published_dir" "$results_dir"
~~~

Chỉ khi các phép thử đã hoàn tất và nội dung đúng dự kiến, xóa ba tệp đã biết:

~~~bash
sudo rm -- "$draft_file" "$input_file" "$result_file"
sudo rmdir -- "$work_dir" "$published_dir" "$results_dir"
sudo rmdir -- "$lab_root"
~~~

Nếu một phép thử phải bị chặn đã tạo thêm tệp hoặc dữ liệu không còn đúng dự kiến, xem lại và chỉ xử lý các đối tượng đã xác định. Không chuyển sang xóa đệ quy để bỏ qua dấu hiệu cấu hình sai.

## 8. Vận hành thiết kế sau khi triển khai

### 8.1. Kiểm chứng bằng cách ứng dụng thật tạo dữ liệu

Các phép thử shell trong lab là tuần tự và dùng tệp giả. Chúng không chứng minh một trình soạn thảo hoặc dịch vụ xử lý đồng thời sẽ có cùng hành vi.

Cần kiểm tra thêm theo ứng dụng:

- Tạo mới với mode nào?
- Ghi trực tiếp hay tạo tệp tạm rồi đổi tên?
- Sao chép hoặc di chuyển có giữ ACL cũ không?
- Có đổi mode sau khi tạo không?
- Có thể tạo đường dẫn con mang chính sách khác không?
- Có cơ chế khóa hoặc phiên bản để tránh hai người ghi đè nhau không?

Setgid và ACL không phải cơ chế khóa dữ liệu. Hai người cùng có w vẫn cần quy trình cộng tác phù hợp với loại tài liệu.

### 8.2. Đặt quyền riêng cho bí mật và mã chương trình

Mật khẩu, khóa, tệp credentials và cấu hình chỉ dịch vụ cần đọc không nên nằm trong work hoặc published nếu cả nhóm có thể đọc/sửa chúng ngoài yêu cầu.

Tương tự, vùng nhóm có quyền ghi không nên làm nguồn mã được dịch vụ đặc quyền thực thi. Nếu có bước đưa mã hoặc cấu hình vào vận hành, bước đó cần chính sách tiếp nhận và chủ sở hữu riêng.

Nếu systemd quản lý thư mục trạng thái qua StateDirectory= hoặc cơ chế tương tự, cần phối hợp cấu hình unit với quyền chia sẻ. Không để một quy trình chown tự động và một quy trình đặt quyền thủ công liên tục ghi đè thiết kế của nhau.

### 8.3. Thu hồi quyền theo toàn bộ đường cấp quyền

Khi một thành viên rời nhóm hoặc dịch vụ ngừng dùng:

1. Xác định nhóm, named ACL và default ACL có liên quan.
2. Xem các tiến trình/phiên đã chạy và kế hoạch áp dụng thay đổi.
3. Xem dữ liệu con đã nhận quyền từ trước.
4. Kiểm tra lại ma trận với danh tính sau thay đổi.
5. Bảo toàn dữ liệu và metadata cần lưu theo chính sách vận hành.

Bỏ một người khỏi nhóm không xóa các mục ACL trực tiếp dành cho UID đó. Bỏ default ACL ở cha cũng không tự thu hồi access ACL đã có trên các tệp con.

UID/GID là số được lưu trên đối tượng. Không coi việc xóa một tên tài khoản là đã hoàn tất xử lý mọi chủ sở hữu hoặc ACL liên quan.

### 8.4. Bảo trì và khôi phục

Với dữ liệu có sẵn, cần có kế hoạch khôi phục nội dung cùng metadata trước khi thay đổi diện rộng. Việc khôi phục phải xét UID/GID, nhóm, ACL và các bit đặc biệt trong đúng môi trường.

Không chạy định kỳ chmod -R hoặc chown -R như một cách “sửa lệch” mà chưa biết ứng dụng nào tạo lệch và chính sách nào cần giữ. Một thay đổi diện rộng có thể làm mất quyền thực thi, mở quyền đọc hoặc đổi vùng dịch vụ đang sở hữu.

Một thiết kế dễ vận hành là thiết kế có chủ sở hữu trách nhiệm, nơi tạo dữ liệu rõ ràng và ma trận kiểm chứng có thể chạy lại khi ứng dụng hoặc thành viên thay đổi.

## 9. Bài tập tình huống

Các tình huống sau là dữ liệu học tập độc lập với lab. Mọi đường dẫn nằm trên hệ thống tệp Linux cục bộ; tiến trình không có đặc quyền vượt kiểm tra quyền; không có mount chỉ đọc hoặc lớp chính sách khác chặn.

### Ca A — Đối chiếu thiết kế theo vai trò

Có các danh tính:

| Chủ thể | UID | GID liên quan |
|---|---:|---|
| Editor A | 1001 | Có GID 3500 |
| Editor B | 1002 | Có GID 3500 |
| Dịch vụ | 4500 | GID riêng 4500, không thuộc 3500 |
| Người ngoài | 4501 | Không thuộc 3500, không trùng các UID trên |

Cấu trúc:

| Vùng | Owner UID | GID | Quyền |
|---|---:|---:|---|
| Cha | 0 | 3500 | Owner rwx; group r-x; named UID 4500 --x; mask r-x; other --- |
| work | 0 | 3500 | 2770, không có mục ACL khác cho dịch vụ |
| published | 0 | 3500 | Owner/group rwx; named UID 4500 r-x; mask rwx; other ---; có setgid |
| results | 4500 | 3500 | 2750, không có ACL mở rộng |

Tệp input.csv trong published có:

~~~text
Owner UID: 1001
Group GID: 3500
user::rw-
user:4500:r-x
group::rw-
mask::rw-
other::---
~~~

Tệp report.txt trong results thuộc UID 4500, GID 3500, mode 640, không có ACL mở rộng. Các thư mục phía trên vùng cha đều cho phép đi qua.

Yêu cầu:

1. Dịch vụ đọc được input.csv không? Có x hiệu lực trên tệp này không?
2. Dịch vụ có ghi vào input.csv hoặc tạo tên mới trong published được không?
3. Editor B có đọc được report.txt không?
4. Editor A có sửa nội dung hoặc xóa report.txt theo dữ kiện không?
5. Người ngoài có đọc được input.csv không?
6. Vì sao không cần thêm dịch vụ vào GID 3500 để đọc published và ghi results?

### Ca B — Chỉ khóa tệp, để thư mục cha cho nhóm ghi

Một thiết kế khác có:

- Thư mục cha thuộc UID 0, GID 3500, mode 2770.
- results thuộc UID 4500, GID 3500, mode 2750.
- report.txt trong results thuộc UID 4500, mode 440.
- Editor A có GID 3500.
- Không có sticky bit, ACL mở rộng hay cờ bảo vệ khác.

Yêu cầu:

1. Mode 440 của report.txt có ngăn Editor A đổi tên cả thư mục results sang results-cu trong cùng thư mục cha không?
2. Vùng quyền nào cần xem lại nếu yêu cầu là nhóm không được thay cấu trúc các vùng?
3. Bật sticky bit có tự thay thế toàn bộ việc thiết kế các quyền cha/con không?

### Ca C — Ứng dụng tạo tệp chặt hơn dự kiến

results có setgid, nhóm dự án đọc được thư mục và default ACL hướng tới owner rw, group r trên tệp dữ liệu thông thường. Tuy nhiên, ứng dụng dịch vụ tạo một tệp mới bằng mode 0600 và không thay mode sau đó.

Yêu cầu:

1. Có thể khẳng định nhóm đọc được tệp chỉ vì default ACL ở thư mục có quyền đọc không?
2. Cần thu những dữ kiện nào để xác định nguyên nhân?
3. Vì sao mở quyền ghi cho cả nhóm ở results không phải cách sửa đúng cho một lỗi đọc tệp như vậy?

## 10. Hướng dẫn tự đối chiếu

Hãy hoàn thành câu trả lời trước khi đọc phần này.

### 10.1. Ca A

**Câu 1:** Dịch vụ đọc được input.csv theo mục UID 4500. Quyền r-x của mục giao với mask rw- chỉ còn r--; không có x hiệu lực.

**Câu 2:** Không ghi được nội dung vì mục người dùng hiệu lực không có w. Không tạo tên mới vì access ACL của published chỉ cho dịch vụ r-x, không có w.

**Câu 3:** Có. Editor B đi qua cha bằng nhóm, đi qua results bằng nhóm và đọc report.txt theo group r--.

**Câu 4:** Không. Tệp không cho nhóm w; thư mục results cũng không cho nhóm w để xóa tên. Cha không cho nhóm w nên nhóm cũng không có quyền thay tên vùng results trong cùng cha theo dữ kiện.

**Câu 5:** Không. Người ngoài bị chặn tại thư mục cha, nơi other là ---.

**Câu 6:** Dịch vụ đi qua cha nhờ named user --x, đọc published nhờ ACL riêng và ghi results bằng quyền owner. Thêm vào GID 3500 sẽ mở thêm đường quyền, chẳng hạn quyền trên work, ngoài ma trận.

### 10.2. Ca B

**Câu 1:** Không ngăn được việc đổi tên cả results trong cùng cha theo điều kiện đã cho. Editor A có w và x trên cha; mode của tệp report.txt không kiểm soát thao tác đổi tên vùng con đó.

**Câu 2:** Xem lại quyền ghi trên thư mục cấu trúc cha. Nếu chỉ quản trị viên được thay cấu trúc, cha cần được quản lý theo yêu cầu đó, trong khi quyền cộng tác đặt ở vùng con phù hợp.

**Câu 3:** Không. Sticky bit điều chỉnh một số thao tác xóa/đổi tên theo chủ sở hữu, không tự tạo ma trận đọc/ghi của mọi vùng hoặc ngăn ghi nội dung tệp đã cho phép.

### 10.3. Ca C

**Câu 1:** Không. Mode yêu cầu 0600 có thể giới hạn phần quyền nhóm/mask về không có quyền hiệu lực, dù mục kế thừa vẫn xuất hiện.

**Câu 2:** Cần mode và ACL thật của tệp, default ACL của thư mục, UID/GID tiến trình, cách ứng dụng tạo hoặc thay thế tệp và các thay đổi quyền sau tạo. Nếu chỉ dựa trên một kết quả touch, chưa xác nhận hành vi của ứng dụng.

**Câu 3:** Lỗi đang xét là quyền đọc trên tệp. Cấp w trên thư mục mở thêm quyền tạo/xóa/đổi tên và phá yêu cầu nhóm chỉ đọc kết quả, trong khi chưa giải quyết đúng mode tệp mà ứng dụng tạo.

### 10.4. Tiêu chí hoàn thành lab

Bài làm đạt khi:

- Các danh tính thực tế phù hợp điều kiện chuẩn bị.
- Chủ sở hữu, nhóm, setgid, access ACL và default ACL khớp thiết kế.
- Các phép thử được phép thành công với đúng người dùng.
- Các phép thử phải bị từ chối có nguyên nhân quyền đúng dự kiến.
- Có giải thích riêng cho thao tác nội dung và thao tác tên trong thư mục.
- Không dùng kết quả của root để thay cho kiểm chứng người dùng.
- Phân biệt rõ kiểm thử DAC bằng sudo -u với chạy ứng dụng trong unit thật.

## 11. Mẫu bàn giao thiết kế

~~~text
Mục đích dữ liệu:
Các vùng và đường dẫn:
Chủ thể, UID/GID và nguồn danh tính:
Ma trận đọc/ghi/tạo/xóa/đổi tên:
Owner/group của từng vùng:
Mode và bit đặc biệt:
Access ACL:
Default ACL:
Hành vi tạo/công bố dữ liệu của ứng dụng:
Danh tính và hạn chế của dịch vụ:
Phép thử thành công:
Phép thử bị từ chối:
Giới hạn đã xác định:
Cách sao lưu/khôi phục:
Người hoặc bộ phận chịu trách nhiệm duy trì:
~~~

Bản bàn giao cần đủ để người khác kiểm tra lại chính sách khi thành viên, ứng dụng hoặc cách công bố dữ liệu thay đổi. Giữ các số UID/GID và quan hệ quyền nhất quán nếu thay tên nội bộ bằng ký hiệu khi chia sẻ tài liệu.
