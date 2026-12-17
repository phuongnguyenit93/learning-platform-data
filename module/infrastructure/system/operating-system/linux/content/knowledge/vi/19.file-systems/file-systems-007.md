# Thiết lập quota dung lượng và inode cho người dùng hoặc nhóm

## 1. Quota giải quyết vấn đề gì?

Một filesystem dùng chung có thể bị một người dùng hoặc một tác vụ tiêu thụ hết block hay inode. Khi đó, những dịch vụ khác cũng không còn tạo hoặc mở rộng tệp được. Quota đặt giới hạn tài nguyên cho từng phạm vi sử dụng trên filesystem, giúp quản trị viên kiểm soát mức dùng của người dùng, nhóm hoặc dự án.

Ví dụ trên một máy chủ Ubuntu:

~~~text
Filesystem dữ liệu dùng chung
  ├─ UID của An:   giới hạn dung lượng và inode riêng
  ├─ UID của Bình: giới hạn dung lượng và inode riêng
  └─ GID của nhóm biên tập: giới hạn tổng cho các tệp mang GID đó
~~~

Một người có thể chạm quota dù filesystem toàn cục còn rất nhiều chỗ. Ngược lại, còn quota cá nhân không bảo đảm filesystem hoặc lớp lưu trữ bên dưới còn tài nguyên thực.

Sau bài này, bạn có thể:

- Chọn đúng filesystem, UID/GID và loại tài nguyên cần giới hạn.
- Phân biệt soft limit, hard limit và grace period.
- Đọc trạng thái quota, đặt hạn mức block/inode và kiểm chứng bằng tài khoản thường.
- Hiểu hai đường tích hợp ext4 và khác biệt với XFS.
- Chẩn đoán tình huống đã có hạn mức nhưng không bị chặn, hoặc bị chặn sớm hơn dự kiến.
- Thu hồi đúng thay đổi của bài thực hành mà không tắt quota cho toàn máy.

Bài lấy Ubuntu làm môi trường thực hành. Phần thiết kế và quan sát phù hợp cả máy trạm lẫn máy chủ. Lab thay đổi hạn mức chỉ dành cho VM riêng, filesystem dữ liệu thử đã được chuẩn bị và hai tài khoản thử không có đặc quyền. Không bật quota hoặc chạy quét sửa quota trên filesystem gốc trong bài này.

## 2. Quota gắn với filesystem và định danh số

### 2.1. Một chính sách trên một filesystem

User quota thông thường gắn với cặp:

~~~text
filesystem + UID
~~~

Group quota gắn với:

~~~text
filesystem + GID
~~~

Vì vậy, đặt quota cho UID 1500 trên filesystem A không tự đặt cùng hạn mức trên filesystem B. Hai thư mục khác nhau cùng nằm trên A có thể đóng góp vào cùng một bộ đếm của UID đó.

| Dữ liệu | Nằm trên | Owner/GID | Phạm vi bị tính |
|---|---|---|---|
| `/srv/shared/a.bin` | Filesystem A | UID 1500, GID 2500 | User 1500 trên A và group 2500 trên A |
| `/srv/shared/team/b.bin` | Filesystem A | UID 1500, GID 2600 | Cùng user 1500 trên A, group 2600 trên A |
| `/home/an/c.bin` | Filesystem B | UID 1500, GID 2500 | Bộ đếm trên B, độc lập với A |

Quota hệ thống Linux có các phạm vi user, group và project theo filesystem. Cơ chế và giới hạn được mô tả ở [quotactl(2)](https://man7.org/linux/man-pages/man2/quotactl.2.html).

Tên tài khoản giúp con người đọc cấu hình; định danh số mới là thứ cần đối chiếu với owner. Khi đổi tên user nhưng giữ UID, đừng cho rằng mức dùng tự thuộc về một người khác. Khi tái sử dụng UID cũ, các tệp còn mang UID ấy có thể tiếp tục ảnh hưởng bộ đếm.

### 2.2. User quota không phải “giới hạn thư mục home”

Giả sử user `an` có home `/home/an` nhưng còn sở hữu tệp trong `/srv/cache` trên cùng filesystem. Mức dùng có thể bao gồm cả hai nơi.

Một phép `du /home/an` nhỏ không chứng minh quota user phải còn nhiều. Cần xem mọi đối tượng thuộc UID trên filesystem áp dụng, kể cả dữ liệu ngoài home và tệp đã xóa tên nhưng còn được giữ mở.

Nếu mục tiêu thực là giới hạn một cây thư mục bất kể user nào sở hữu nội dung, user quota hoặc group quota thông thường có thể không khớp yêu cầu. Project quota là cơ chế khác cần thiết kế và hỗ trợ filesystem tương ứng; không biến một thư mục thành project chỉ bằng cách đặt group owner.

### 2.3. Group quota tính theo GID của đối tượng

Một user thuộc nhóm `editors` không có nghĩa mọi tệp của user đó tự được tính vào quota `editors`. Cần xem GID của tệp/thư mục.

~~~text
User An thuộc editors và backup
Tệp X có GID=editors → tính vào quota group editors
Tệp Y có GID=backup  → tính vào quota group backup
~~~

Nhóm bổ sung quyết định quyền truy cập ở một số tình huống; nó không làm một tệp bị tính đồng thời vào quota của mọi nhóm mà user là thành viên.

Ở một thư mục dùng chung có bit setgid, tệp mới thường kế thừa GID của thư mục theo cơ chế filesystem Linux. Đây là cách giúp giữ GID nhất quán cho dữ liệu nhóm. Tuy vậy, phải kiểm chứng owner/group thật sau khi ứng dụng tạo tệp; đừng suy ra từ tên thư mục hoặc danh sách thành viên.

### 2.4. User và group có thể cùng chặn một thao tác

Nếu cả user quota lẫn group quota được thực thi, thao tác cần đáp ứng các giới hạn liên quan ở cả hai phạm vi.

Ví dụ:

~~~text
User An:
  còn 2 GiB trước hard limit

Group editors của tệp sắp tạo:
  chỉ còn 100 MiB trước hard limit
~~~

Một lần ghi cần cấp phát 500 MiB có thể bị quota nhóm từ chối dù quota cá nhân còn nhiều. Hạn mức nhóm không được chia đều thành “phần riêng” cho mỗi thành viên. Một người dùng có thể tiêu thụ phần lớn ngân sách nhóm nếu không có giới hạn bổ sung.

### 2.5. Quota không thay quyền truy cập

Có quota không tự cấp quyền ghi. Một user vẫn cần quyền tìm qua đường dẫn, quyền tạo mục trong thư mục và các quyền liên quan.

Tương tự, đặt quota nhóm không tạo nhóm, không thêm thành viên, không đổi GID của tệp cũ và không sửa ACL. Thiết kế quota phải phối hợp với mô hình ownership/quyền, nhưng các việc đó là các thao tác riêng.

## 3. Hai tài nguyên: dung lượng và inode

### 3.1. Block quota giới hạn phần sử dụng lưu trữ được tính

Dung lượng bị tính quota không nhất thiết bằng tổng `ls -l` của các tệp. Sparse file, cấp phát, metadata được tính theo filesystem và thời điểm ghi có thể làm con số khác độ dài logic.

Ví dụ:

- Tệp thưa có logic size 10 GiB nhưng chưa được cấp phát tương ứng toàn bộ.
- Nhiều tệp 1 byte có tổng logic nhỏ nhưng mỗi tệp có chi phí cấp phát/metadata.
- Ứng dụng tạo bản tạm trước khi thay tệp cũ có thể cần quota cho cả hai trong một khoảng thời gian.
- Tệp còn mở sau unlink có thể tiếp tục giữ tài nguyên, dù `du` đi theo cây không thấy tên ấy.

Khi kiểm chứng, dùng báo cáo quota làm bộ đếm của chính sách, đồng thời dùng `stat`/`du` để giải thích đối tượng. Không dùng sparse file để chứng minh đã thực sự chạm hạn mức dung lượng.

### 3.2. Inode quota giới hạn số đối tượng được tính

Một tệp rỗng vẫn cần inode. Giới hạn inode giúp kiểm soát workload tạo rất nhiều tệp nhỏ như session, cache, thư điện tử hoặc artifact build.

Số inode bị tính không chỉ là số tệp dữ liệu thường trong một thư mục. Thư mục và symlink cũng có thể đóng góp. Hai hard link tới cùng một inode không tạo hai đối tượng dữ liệu độc lập để nhân đôi bộ đếm inode đó.

Vì vậy, khi thử giới hạn nhỏ, phải biết baseline của user/group đã bao gồm những đối tượng nào. Một thư mục do user sở hữu đã có thể dùng một inode trước khi người đó tạo tệp đầu tiên.

### 3.3. Còn quota không phải đã được dành sẵn chỗ

Giả sử 20 user được đặt hard limit 10 GiB trên filesystem có 100 GiB. Tổng hard limit là 200 GiB; đây có thể là chính sách overcommit, không phải 200 GiB lưu trữ được tạo ra.

Quota là giới hạn, không phải reservation mặc định. Nếu nhiều user đồng thời tăng mức dùng, filesystem có thể hết block trước khi từng người đạt hard limit.

Cần theo dõi cả:

~~~text
Tài nguyên filesystem: block available, inode free, metadata
Tài nguyên theo quota: mức dùng/soft/hard/grace của user hoặc group
Tài nguyên lớp dưới: volume, thin pool, backing store nếu có
~~~

## 4. Soft limit, hard limit và grace period

### 4.1. Bốn con số cho mỗi phạm vi

Một cấu hình user/group thường có:

| Hạn mức | Ý nghĩa |
|---|---|
| Block soft | Ngưỡng dung lượng bắt đầu cơ chế vượt tạm theo grace |
| Block hard | Ngưỡng dung lượng không được cấp phát vượt khi enforcement có hiệu lực |
| Inode soft | Ngưỡng số inode được vượt tạm theo grace |
| Inode hard | Ngưỡng số inode không được vượt khi enforcement có hiệu lực |

Nếu cả soft và hard khác 0, thiết kế thông thường đặt soft ≤ hard. Chọn khoảng cách đủ cho người dùng xử lý cảnh báo và cho tác vụ hoàn tất, thay vì hai giá trị gần như trùng nhau mà không có mục đích.

Hard limit không có nghĩa dữ liệu hiện có bị xóa khi vượt. Nếu quản trị viên hạ hạn mức xuống thấp hơn mức dùng hiện tại, cần dự kiến các cấp phát tiếp theo có thể bị chặn; đây không phải thao tác tự thu gom dữ liệu.

### 4.2. Grace là thời gian vượt soft có điều kiện

Một ví dụ trên giấy:

~~~text
Block soft:  1 GiB
Block hard:  1,25 GiB
Grace:       24 giờ
~~~

Trình tự:

1. Mức dùng dưới soft: chưa ở trạng thái vượt soft.
2. Mức dùng tăng vượt soft: thời hạn grace được thiết lập theo cơ chế quota.
3. Trong grace: có thể tăng tiếp nhưng vẫn không được vượt hard.
4. Hết grace khi còn vượt soft: cấp phát tiếp bị giới hạn theo soft như một ngưỡng bắt buộc.
5. Giảm mức dùng xuống dưới soft: điều kiện vượt được gỡ theo cơ chế; một lần vượt mới có thể bắt đầu thời hạn mới.

Block grace và inode grace là hai thời hạn riêng. Không dùng timer block để suy ra timer inode.

Grace không phải lịch xóa tự động, cũng không phải thời gian chờ sau khi đã chạm hard. Nếu một lần ghi vượt hard ngay trong phút đầu của grace, hard limit vẫn có thể chặn.

Cách giải thích soft/hard và việc soft trở thành giới hạn bắt buộc sau grace được nêu trong [edquota(8)](https://man7.org/linux/man-pages/man8/edquota.8.html).

### 4.3. Giá trị 0 thường có nghĩa bỏ hạn mức tương ứng

Trong quota-tools được dùng ở bài, `0` ở một trường hạn mức có nghĩa không áp hạn mức đó, không phải cấm dùng byte hoặc inode.

~~~text
block soft=0, block hard=0
  → không giới hạn dung lượng theo hai trường này

inode soft=0, inode hard=0
  → không giới hạn inode theo hai trường này
~~~

User vẫn có thể bị giới hạn bởi group quota, project quota, tài nguyên filesystem hoặc một cơ chế khác. Đặt cả bốn trường bằng 0 cho một user không có nghĩa tắt toàn bộ hệ thống quota.

Đây là điểm cần đặc biệt chú ý khi thiết kế cleanup: khôi phục giá trị ban đầu, không mặc định “mọi thứ về 0” trên một user đang vận hành.

### 4.4. Cảnh báo không thay một quy trình thông báo

Có soft limit không bảo đảm người dùng sẽ nhận email hay thấy cảnh báo trong giao diện ứng dụng. Cần cơ chế theo dõi, báo cáo và thông báo được triển khai riêng nếu tổ chức muốn chủ động cảnh báo.

Ứng dụng cũng phải xử lý lỗi ghi một cách đúng: báo thất bại, không công bố tệp xuất chưa hoàn chỉnh và không retry vô hạn tạo thêm đối tượng.

## 5. Đơn vị trong quota-tools

### 5.1. Block quota không dùng trực tiếp đơn vị block của ext4

Trong dạng `setquota` của bài, các số block không có hậu tố được hiểu theo KiB, mỗi đơn vị là 1024 byte. Các số inode là số lượng đối tượng.

| Mục tiêu | Số truyền vào trường block theo KiB |
|---|---:|
| 8 MiB | 8192 |
| 12 MiB | 12288 |
| 1 GiB | 1048576 |
| 1,25 GiB = 1280 MiB | 1310720 |
| 4 GiB | 4194304 |
| 5 GiB | 5242880 |

Đây không phải số data block 4096 byte của ext4. Truyền số byte vào một trường đang hiểu là KiB làm hạn mức lớn hơn dự kiến 1024 lần.

Phiên bản quota-tools có thể hỗ trợ hậu tố đơn vị; bài dùng số KiB tường minh để dễ đối chiếu và tránh lẫn với hậu tố đếm inode. Ý nghĩa số và giá trị 0 được mô tả trong [setquota(8)](https://man7.org/linux/man-pages/man8/setquota.8.html).

### 5.2. MB và MiB khác nhau

~~~text
1 MB  = 1.000.000 byte
1 MiB = 1.048.576 byte
1 GiB = 1.073.741.824 byte
~~~

Chính sách nên ghi rõ đơn vị. Một báo cáo có chữ “blocks” cũng cần đọc theo công cụ đang dùng; không suy ra từ chữ đó rằng đơn vị phải là block filesystem.

Đầu ra human-readable giúp xem nhanh nhưng có làm tròn. Khi kiểm tra một hạn mức cụ thể, giữ cả bản số không làm tròn và bản `-s` nếu cần.

## 6. Chuẩn bị hệ thống quota đúng loại filesystem

### 6.1. Tách hỗ trợ, accounting và enforcement

Ba câu hỏi cần được trả lời riêng:

~~~text
Kernel/filesystem có hỗ trợ loại quota cần dùng không?
        ↓
Accounting có đang ghi nhận mức dùng theo UID/GID không?
        ↓
Enforcement có đang chặn cấp phát vượt hạn mức không?
~~~

Cài công cụ không tự trả lời ba câu hỏi trên. Nhìn thấy một dòng hạn mức trong báo cáo cũng chưa chứng minh một tiến trình thường sẽ bị chặn đúng lúc.

Accounting là ghi nhận tài nguyên. Enforcement là áp dụng chính sách giới hạn. Trên một số filesystem, hai trạng thái có thể được điều khiển hoặc kích hoạt khác nhau. Cần đọc đúng trạng thái thay vì chỉ dùng từ “bật quota” chung chung.

### 6.2. Nhận diện filesystem và mount thật

Với đường dẫn mục tiêu đã tồn tại:

~~~bash
findmnt --target /duong/dan-muc-tieu -o SOURCE,TARGET,FSTYPE,OPTIONS
df -hT -- /duong/dan-muc-tieu
df -i -- /duong/dan-muc-tieu
~~~

Nếu thiết kế yêu cầu một filesystem riêng tại `/srv/quota-lab`, xem thêm:

~~~bash
findmnt --mountpoint /srv/quota-lab -o SOURCE,TARGET,FSTYPE,OPTIONS
~~~

Nếu exact mount không có, đường dẫn có thể đang nằm trên root. Không thực hiện setquota chỉ vì thư mục có tên giống trong hướng dẫn.

Các bind mount, subvolume, network filesystem và container có thể làm phạm vi khó nhìn hơn. Đừng lấy một thư mục con bất kỳ làm “filesystem độc lập” khi quota thực sự áp trên nơi chứa nó.

### 6.3. Công cụ trên Ubuntu

Kiểm tra các lệnh cần dùng:

~~~bash
command -v quota
command -v setquota
command -v repquota
command -v quotaon
~~~

Nếu VM học tập chưa có quota-tools, kiểm tra gói `quota` từ kho APT của phiên bản Ubuntu đang dùng và cài qua quy trình quản lý gói của máy. XFS dùng thêm công cụ trong `xfsprogs` nếu đi theo nhánh XFS.

Không cần cài công cụ từ script không rõ nguồn. Đối chiếu `man setquota`, `man quotaon`, `man repquota` và tài liệu của filesystem với phiên bản thực tế.

### 6.4. ext4 có quota metadata nội bộ

ext4 có filesystem feature `quota` để lưu thông tin quota bằng inode ẩn được ghi nhận trong superblock. Với đường tích hợp đó, quota metadata không nhất thiết là các tệp `aquota.user`/`aquota.group` nhìn thấy trong thư mục gốc.

Tài liệu [ext4(5)](https://man7.org/linux/man-pages/man5/ext4.5.html) mô tả quota feature và việc tích hợp journaled quota. Việc không thấy tệp aquota không đủ để kết luận quota đang tắt.

Quy trình triển khai cần:

1. Xác minh filesystem và công cụ/kernel tương thích.
2. Xác nhận quota feature và các loại user/group đã được chuẩn bị theo thiết kế.
3. Mount theo cấu hình phù hợp.
4. Đọc trạng thái từng loại quota.
5. Đặt hạn mức và kiểm chứng enforcement bằng tài khoản thường.
6. Kiểm tra lại sau remount/boot trong giai đoạn có kế hoạch riêng.

Đối với một thiết bị ext4 đã nhận diện chắc chắn, quản trị viên có thể đọc thông tin bằng `tune2fs -l`. Đây là chế độ liệt kê; các tùy chọn khác của công cụ có thể thay đổi filesystem nên không được thêm tùy tiện. Xem [tune2fs(8)](https://man7.org/linux/man-pages/man8/tune2fs.8.html).

Bài thực hành dùng filesystem đã được người chuẩn bị VM kích hoạt đúng cơ chế. Không chuyển feature của filesystem đang vận hành, không chạy fsck và không định dạng lại chỉ để đáp ứng điều kiện lab.

### 6.5. ext4 dùng quota file bên ngoài là đường khác

Bạn có thể gặp hệ thống cũ hoặc cấu hình ext dùng các tệp quota nhìn thấy như `aquota.user` và `aquota.group`. Đường đó có thể cần tạo/kiểm tra cơ sở dữ liệu mức dùng, mount option tương ứng và bước bật quota.

`quotacheck` không chỉ đọc trạng thái: nó quét filesystem và có thể tạo, sửa dữ liệu quota. Mức dùng thay đổi trong lúc quét có thể làm kết quả không nhất quán. Công cụ cố remount chỉ đọc trong quy trình của nó; ép bỏ bảo vệ đó là một quyết định riêng. Tài liệu [quotacheck(8)](https://man7.org/linux/man-pages/man8/quotacheck.8.html) khuyến nghị quota tắt và tránh quét một filesystem đang có hoạt động ghi.

Không chép công thức `quotacheck -...` cho quota file bên ngoài vào một filesystem dùng quota inode nội bộ. Không tạo tệp quota bằng `touch`, không xóa aquota và không dùng các cờ ép để vượt lỗi remount trên máy đang phục vụ.

Khi cần triển khai đường external quota thật, lập cửa sổ bảo trì, dừng nguồn ghi, bảo vệ cấu hình/quota metadata và làm theo tài liệu đúng phiên bản. Đó là công việc chuẩn bị filesystem, khác việc chỉnh bốn hạn mức của một user.

### 6.6. Cấu hình mount lâu dài

Một dòng `fstab` minh họa cho ext4 có thể có dạng:

~~~text
# Mẫu thiết kế; thay UUID và xác minh cơ chế quota trước khi áp dụng.
UUID=UUID_FILESYSTEM_DU_LIEU /srv/quota-lab ext4 defaults,nodev,nosuid,usrquota,grpquota 0 2
~~~

Mẫu này thể hiện ý định dùng user/group quota, không bảo đảm mọi ext4 bất kỳ đã có metadata quota phù hợp. Cần phối hợp với feature, cách lưu quota và quy trình kích hoạt của máy.

Khi sửa cấu hình thật, chỉ sửa dòng của đúng filesystem, giữ bản sao để đối chiếu, kiểm tra fstab và reload manager nếu dùng systemd. Reload không tự thay đổi mọi mount đang chạy, không quét lại quota và không chứng minh lần boot sau đã được kiểm thử.

Trong lab chính, filesystem đã mount và quota đang hoạt động; không sửa `fstab`. Phần áp dụng lâu dài cần được xem như một giai đoạn triển khai riêng có console và khả năng khôi phục.

### 6.7. XFS có cách kích hoạt và công cụ riêng

XFS giữ quota trong metadata filesystem. Accounting cần được kích hoạt tại mount theo thiết kế; enforcement có thể được điều khiển sau khi accounting đã có. Các trạng thái như accounting-only cần được phân biệt với enforcement.

Chỉ khi đã xác nhận filesystem đích là XFS, có thể quan sát:

~~~bash
sudo xfs_quota -x -c 'state -u -g' /diem-gan-xfs-da-xac-minh
sudo xfs_quota -x -c 'report -u -g -b -i' /diem-gan-xfs-da-xac-minh
~~~

Đây là các lệnh báo cáo trong ví dụ. `xfs_quota` có cú pháp hạn mức riêng; không mang nguyên thứ tự bốn số của `setquota` sang lệnh `limit`. Đọc [xfs_quota(8)](https://man7.org/linux/man-pages/man8/xfs_quota.8.html) và [quotaon(8)](https://man7.org/linux/man-pages/man8/quotaon.8.html) về yêu cầu mount/accounting.

Không dùng `quotacheck` kiểu external aquota để khởi tạo lại metadata XFS. Lab của bài giữ một nhánh ext4 để việc đối chiếu không trộn hai cơ chế.

## 7. Đọc trạng thái và đặt chính sách

### 7.1. Kiểm tra trạng thái không làm thay đổi

Sau khi đã xác minh điểm gắn, dùng:

~~~bash
sudo quotaon -p -u /srv/quota-lab
sudo quotaon -p -g /srv/quota-lab
~~~

`-p` chỉ in trạng thái; thiếu `-p` làm câu lệnh có ý nghĩa thay đổi trạng thái. Cần xác nhận cả loại user và group nếu chính sách dùng cả hai.

Khi một quy trình chuẩn bị đã có đúng metadata nhưng enforcement chưa hoạt động, lệnh kích hoạt phải nhắm đúng filesystem và loại quota được hỗ trợ. Không dùng một lệnh `quotaon -a` như phép dò tìm: `-a` mở rộng phạm vi sang nhiều filesystem được cấu hình.

Nếu công cụ báo không hỗ trợ hoặc không tìm thấy quota, dừng để xác định cơ chế, không tự khởi tạo/xóa metadata.

### 7.2. Xem một user hoặc group

~~~bash
sudo quota -v -u ten_user
sudo quota -v -g ten_group
~~~

`quota` hiển thị mức dùng và hạn mức của chủ thể, có thể trên nhiều filesystem. Luôn tìm đúng dòng filesystem mục tiêu trong đầu ra. Để xem nhanh có thể thêm `-s`, nhưng giữ bản chưa làm tròn khi đối chiếu con số.

Người dùng thường có thể xem thông tin phù hợp quyền của mình. `quota -s` chạy bằng tài khoản quản trị cá nhân không thay thế việc xem user của dịch vụ bị lỗi. Các phạm vi và tùy chọn báo cáo được mô tả trong [quota(1)](https://man7.org/linux/man-pages/man1/quota.1.html).

### 7.3. Báo cáo toàn bộ trên một filesystem

~~~bash
sudo repquota -u /srv/quota-lab
sudo repquota -g /srv/quota-lab
sudo repquota -u -n /srv/quota-lab
~~~

Bản `-n` dùng ID số để đối chiếu khi tên không phân giải được hoặc có thay đổi NSS. Đầu ra thường có:

~~~text
Chủ thể | mức dùng block | soft | hard | grace | mức dùng inode/files | soft | hard | grace
~~~

Tên cột và cách trình bày phụ thuộc phiên bản. Dấu `+` hoặc dấu hiệu vượt giới hạn cần được đọc theo header/tài liệu; nó không tự nói filesystem toàn cục hết tài nguyên. Xem [repquota(8)](https://man7.org/linux/man-pages/man8/repquota.8.html).

Không dùng `repquota -a` khi chỉ muốn xem một volume thử. Một báo cáo có nhiều filesystem dễ dẫn tới sửa nhầm dòng hoặc nhầm chủ thể.

### 7.4. Đặt bốn hạn mức bằng setquota

Cấu trúc:

~~~text
setquota -u USER BLOCK_SOFT BLOCK_HARD INODE_SOFT INODE_HARD FILESYSTEM
setquota -g GROUP BLOCK_SOFT BLOCK_HARD INODE_SOFT INODE_HARD FILESYSTEM
~~~

Ví dụ thiết kế, không áp dụng lên tài khoản thật:

~~~bash
sudo setquota -u an 1048576 1310720 80000 100000 /srv/du-lieu
sudo setquota -g editors 4194304 5242880 300000 400000 /srv/du-lieu
~~~

Ý nghĩa:

| Chủ thể | Block soft | Block hard | Inode soft | Inode hard |
|---|---:|---:|---:|---:|
| User an | 1 GiB | 1,25 GiB | 80.000 | 100.000 |
| Group editors | 4 GiB | 5 GiB | 300.000 | 400.000 |

Trước khi đặt, ghi lại giá trị cũ và mức dùng. Sau khi đặt, đọc lại báo cáo; không coi mã thoát 0 của lệnh chỉnh là phép kiểm chứng đầy đủ về chính sách.

Tham số cuối phải là filesystem đúng phạm vi, thường dùng điểm gắn đã xác minh. Không thay bằng `-a` để “cho chắc”.

### 7.5. Chỉnh bằng edquota

Một lựa chọn tương tác là:

~~~bash
sudo edquota -u -f /srv/du-lieu an
sudo edquota -g -f /srv/du-lieu editors
~~~

Trình soạn thảo hiển thị cả usage và limit. Các trường usage là thông tin; chỉnh soft/hard phù hợp, không sửa usage để giả vờ đã giải phóng tài nguyên. Đọc lại bằng quota/repquota sau khi lưu.

Khi dùng prototype để sao chép chính sách giữa tài khoản, cần biết chính sách nào được sao chép và filesystem nào được nhắm. Không dùng tài khoản mẫu có hạn mức không được kiểm chứng.

### 7.6. Thiết lập grace là thay đổi khác với bốn hạn mức

Ví dụ trên giấy, đặt grace mặc định cho user trên một filesystem:

~~~bash
sudo setquota -u -t 86400 43200 /srv/du-lieu
~~~

Trong dạng lệnh này:

~~~text
86400 giây = 24 giờ cho block
43200 giây = 12 giờ cho inode
~~~

Phạm vi là grace mặc định của loại quota trên filesystem, không phải chỉ một user tên `an`. Dạng `-T` cho thời hạn của một chủ thể có ngữ nghĩa khác; không thay `-t` bằng `-T` chỉ vì ký tự giống nhau.

Việc đổi mặc định không nên được diễn giải rằng mọi countdown đang chạy tự khởi đầu lại. Đọc thời hạn hiện tại trong báo cáo và quy trình của công cụ. Trong lab, grace đã có giá trị dương phù hợp; không đổi timer hoặc chỉnh đồng hồ máy để mô phỏng hết hạn.

## 8. Thực hành A — thiết kế chính sách trước khi thay đổi

### 8.1. Lập phiếu phạm vi

Trước một lệnh chỉnh hạn mức, điền:

~~~text
Máy/VM:
Filesystem và UUID:
Điểm gắn chính xác:
Loại filesystem/cơ chế quota:
User quota đang hoạt động:
Group quota đang hoạt động:
UID/GID cần áp dụng:
Mức dùng hiện tại:
Bốn hạn mức cũ:
Bốn hạn mức mới và đơn vị:
Grace và trạng thái vượt hiện tại:
Cách kiểm chứng bằng tài khoản thường:
Cách quay lại giá trị cũ:
~~~

Nếu mục tiêu là một nhóm, thêm câu trả lời: “Ứng dụng tạo tệp mang GID nào?”. Nếu mục tiêu là một thư mục, giải thích vì sao user/group quota theo toàn filesystem phù hợp, hoặc xác định cần cơ chế khác.

### 8.2. Bài thiết kế trên giấy

Cho dữ liệu minh họa độc lập:

~~~text
Filesystem dữ liệu: /srv/team-data
User: an
Group: editors
User soft/hard: 1 GiB / 1,25 GiB; 80.000 / 100.000 inode
Group soft/hard: 4 GiB / 5 GiB; 300.000 / 400.000 inode
Grace mặc định user: 24 giờ block, 12 giờ inode
~~~

Hãy viết các lệnh dự thảo theo `setquota`, đổi dung lượng sang KiB và giải thích phạm vi từng lệnh. Đánh dấu “chưa áp dụng”; không tạo user hoặc sửa một filesystem thật chỉ vì có ví dụ.

Bài thiết kế vẫn hoàn chỉnh nếu bạn chưa có VM phù hợp. Nhánh B cần điều kiện cụ thể dưới đây và không yêu cầu người học tự chuyển đổi một đĩa đang dùng sang quota.

## 9. Thực hành B — đặt hạn mức và kiểm chứng trên VM thử

### 9.1. Điều kiện phải có sẵn

Người chuẩn bị VM cung cấp:

- VM Ubuntu riêng, quyền sudo quản trị và một filesystem ext4 dữ liệu dùng riêng cho lab, mount chính xác tại `/srv/quota-lab`.
- Filesystem không phải root, boot, home dùng chung hoặc nơi chứa dịch vụ thật; còn ít nhất 128 MiB và 128 inode trống.
- Cơ chế quota ext4 đã được chuẩn bị, user và group quota đều hoạt động; không cần quotacheck, đổi feature hoặc remount trong lab.
- Hai user thường `qlaba` và `qlabb`, cùng group thử `qlabg`; UID/GID khác 0, không có đặc quyền vượt quota.
- Hai UID và GID đó chưa sở hữu dữ liệu trên filesystem thử, mức dùng ban đầu bằng 0 và cả bốn hạn mức ban đầu bằng 0.
- Grace mặc định dương, ít nhất một giờ cho các loại được thử; không có countdown quá hạn từ dữ liệu cũ.
- Không có tiến trình khác ghi dữ liệu bằng hai UID/GID thử trong lúc thực hành.

Tài khoản có thể đã tồn tại trong VM nhưng không được dùng cho công việc khác. Nếu bất kỳ điều kiện nào không đúng, làm phần A và quan sát; không gỡ hạn mức của một tài khoản đang vận hành để ép nó về baseline.

Lab này không sửa `fstab`, không bật/tắt quota của filesystem và không thay grace. Chính sách ban đầu của ba chủ thể là dữ kiện để khôi phục chính xác.

### 9.2. Xác nhận phạm vi và định danh

Đặt biến theo thông tin VM đã chuẩn bị:

~~~bash
quota_mount='/srv/quota-lab'
quota_user_a='qlaba'
quota_user_b='qlabb'
quota_group='qlabg'
~~~

Xem trạng thái:

~~~bash
findmnt --mountpoint "$quota_mount" -o SOURCE,TARGET,FSTYPE,OPTIONS
df -B1 -- "$quota_mount"
df -i -- "$quota_mount"
id "$quota_user_a"
id "$quota_user_b"
getent group "$quota_group"
sudo quotaon -p -u "$quota_mount"
sudo quotaon -p -g "$quota_mount"
~~~

Nếu exact mountpoint không tồn tại, filesystem khác ext4 hoặc quota chưa hoạt động, dừng nhánh B. Không chạy setquota trên root thay thế.

Kiểm tra thông tin thực thi của tài khoản thử:

~~~bash
sudo -u "$quota_user_a" -g "$quota_group" -- id
sudo -u "$quota_user_b" -g "$quota_group" -- id
~~~

Lệnh `id` hiển thị danh tính của tiến trình được chạy, khác với việc chỉ nhìn tên user trong một tệp cấu hình. Các trường UID/GID của công cụ được mô tả ở [id(1)](https://man7.org/linux/man-pages/man1/id.1.html).

Tài khoản quản trị dùng sudo để đặt chính sách; thao tác ghi kiểm chứng sẽ chạy bằng hai user thường. Không thay các lệnh ghi bằng `sudo dd` chạy với root.

### 9.3. Lưu báo cáo ban đầu

~~~bash
quota_report_dir=$(mktemp -d)
sudo repquota -u -n "$quota_mount" > "$quota_report_dir/users.before.txt"
sudo repquota -g -n "$quota_mount" > "$quota_report_dir/groups.before.txt"
sudo quota -v -u "$quota_user_a"
sudo quota -v -u "$quota_user_b"
sudo quota -v -g "$quota_group"
printf '%s\n' "$quota_report_dir"
~~~

Đọc đúng dòng filesystem lab. Xác nhận usage và bốn limit của hai user cùng group đều bằng 0 trước khi tạo thư mục.

Báo cáo là bản đối chiếu văn bản, không phải bản sao thay thế quota metadata. Nếu không khớp baseline hoặc việc ghi báo cáo thất bại, không tiếp tục chỉnh.

### 9.4. Tạo thư mục thử mới và giữ GID nhất quán

Tạo một thư mục tên ngẫu nhiên trên filesystem thử:

~~~bash
quota_lab_root=$(sudo mktemp -d "$quota_mount/quota-demo.XXXXXX")
printf '%s\n' "$quota_lab_root"
~~~

Chỉ tiếp tục khi đường dẫn nằm trực tiếp dưới điểm gắn đã xác minh và lệnh thành công. Cấp quyền đi qua thư mục gốc lab, rồi tạo hai thư mục con:

~~~bash
sudo chown root:root "$quota_lab_root"
sudo chmod 0755 "$quota_lab_root"
quota_user_dir="$quota_lab_root/user"
quota_group_dir="$quota_lab_root/group"
sudo install -d -o root -g "$quota_group" -m 2770 "$quota_user_dir" "$quota_group_dir"
ls -ldn -- "$quota_lab_root" "$quota_user_dir" "$quota_group_dir"
~~~

Hai thư mục con thuộc root và GID thử, có setgid. Tệp được hai user tạo bên trong sẽ được kiểm tra là mang GID thử. Hai thư mục này có thể đóng góp một lượng nhỏ block/inode vào group usage, còn user usage của hai tài khoản vẫn cần bằng 0 trước phép thử.

Quyền trên là cấu hình của thư mục lab riêng, không áp dụng cho một cây dữ liệu có sẵn. Không dùng `chmod -R` hoặc `chown -R` trên điểm gắn.

### 9.5. Phép thử 1 — quota dung lượng của user A

Đặt user A soft 8 MiB, hard 12 MiB; bỏ giới hạn inode ở phép thử này:

~~~bash
sudo setquota -u "$quota_user_a" 8192 12288 0 0 "$quota_mount"
sudo quota -v -u "$quota_user_a"
sudo quota -v -g "$quota_group"
~~~

Group và user B vẫn có limit bằng 0 theo baseline; group quota vẫn hoạt động nhưng chưa có hạn mức hữu hạn. Đây là cách cô lập yếu tố cần thử, không phải tắt group quota.

Ghi 6 MiB bằng user A:

~~~bash
sudo -u "$quota_user_a" -g "$quota_group" -- dd if=/dev/zero of="$quota_user_dir/u-first.bin" bs=1M count=6 conv=excl,fsync status=none
~~~

Đọc lại quota, sau đó ghi thêm 3 MiB vào tệp mới:

~~~bash
sudo quota -v -u "$quota_user_a"
sudo -u "$quota_user_a" -g "$quota_group" -- dd if=/dev/zero of="$quota_user_dir/u-second.bin" bs=1M count=3 conv=excl,fsync status=none
sudo quota -v -u "$quota_user_a"
~~~

Tổng nội dung dự kiến khoảng 9 MiB. Trên ext4 thử, quota block có thể có chi tiết cấp phát riêng; đối chiếu bộ đếm thật. Nếu hai lệnh đã thất bại trước giai đoạn dự kiến, dừng phép thử để xem quota/grace/quyền thay vì tiếp tục tạo dữ liệu.

`conv=excl` yêu cầu tệp đầu ra chưa tồn tại; `fsync` yêu cầu đồng bộ dữ liệu/metadata trước khi kết thúc. Không có `conv=sparse` để tránh biến các byte 0 thành hole theo tùy chọn dd. Các toán hạng được mô tả trong [dd(1)](https://man7.org/linux/man-pages/man1/dd.1.html).

Khi còn trong grace và đã vượt soft nhưng chưa chạm hard, thử ghi thêm tối đa 4 MiB:

~~~bash
sudo -u "$quota_user_a" -g "$quota_group" -- dd if=/dev/zero of="$quota_user_dir/u-over.bin" bs=1M count=4 conv=excl,fsync status=none
quota_write_rc=$?
printf 'dd_exit=%s\n' "$quota_write_rc"
sudo quota -v -u "$quota_user_a"
df -hT -- "$quota_mount"
~~~

Thao tác dự kiến không thể hoàn thành đủ 4 MiB vì tổng cấp phát sẽ vượt hard của user A. Nó có thể để lại tệp đầu ra rỗng hoặc một phần; một lần ghi thất bại không có nghĩa không có đối tượng mới.

Ghi lại thông báo lỗi gốc và mã thoát. `Disk quota exceeded` trong khi filesystem còn nhiều chỗ là bằng chứng cần tìm. Ranh giới từ chối có thể chịu ảnh hưởng cấp phát/đồng bộ, nên không yêu cầu tệp một phần luôn có cùng kích thước trên mọi máy.

Nếu lệnh hoàn thành và usage vượt hard theo báo cáo, dừng nhánh thay đổi để kiểm tra enforcement, UID, filesystem và đơn vị. Không tăng `count` để thử cho đến khi hết chỗ thật.

### 9.6. Thu hồi tệp dung lượng trước khi thử inode

Xem đúng các tệp của phép thử:

~~~bash
ls -ln -- "$quota_user_dir"
sudo quota -v -u "$quota_user_a"
~~~

Chỉ sau khi đối chiếu đường dẫn lab, xóa đúng ba tên có thể đã tạo:

~~~bash
sudo rm -f -- "$quota_user_dir/u-first.bin" "$quota_user_dir/u-second.bin" "$quota_user_dir/u-over.bin"
sudo quota -v -u "$quota_user_a"
~~~

`-f` ở đây cho phép một tên vắng mặt sau lần tạo thất bại; danh sách vẫn là các tên tường minh trong lab, không có xóa đệ quy.

Cần thấy user A không còn usage do phép thử. Nếu mức dùng vẫn còn, kiểm tra tệp khác hoặc tham chiếu đang mở; không sửa usage bằng edquota và không chạy quotacheck để ép bộ đếm về 0.

### 9.7. Phép thử 2 — quota inode của user A

Khi usage user A đã về baseline:

~~~bash
sudo setquota -u "$quota_user_a" 0 0 4 6 "$quota_mount"
sudo quota -v -u "$quota_user_a"
~~~

Block quota của user A được bỏ giới hạn trong phép thử này, còn inode soft=4 và hard=6. Thư mục cha thuộc root nên chưa tiêu thụ inode của user A theo thiết kế lab.

Tạo tối đa bảy tên mới, dừng ngay khi một lần tạo thất bại:

~~~bash
for quota_n in 01 02 03 04 05 06 07; do
  sudo -u "$quota_user_a" -g "$quota_group" -- touch -- "$quota_user_dir/empty-$quota_n" || break
done
sudo quota -v -u "$quota_user_a"
ls -lin -- "$quota_user_dir"
df -i -- "$quota_mount"
~~~

Với baseline đã xác nhận và grace còn hiệu lực, sáu đối tượng riêng có thể đạt hard inode; đối tượng mới tiếp theo bị từ chối. Nếu số lượng khác dự kiến, xem baseline, quota group, timer, owner và các đối tượng khác của UID trên cùng filesystem.

Mục tiêu là chứng minh inode quota riêng lẻ, không làm cạn inode filesystem. `df -i` vẫn cần cho thấy filesystem có tài nguyên trống.

Thu hồi đúng bảy tên khả dĩ:

~~~bash
for quota_n in 01 02 03 04 05 06 07; do
  sudo rm -f -- "$quota_user_dir/empty-$quota_n"
done
sudo quota -v -u "$quota_user_a"
sudo setquota -u "$quota_user_a" 0 0 0 0 "$quota_mount"
~~~

Việc về 0 ở bốn limit là khôi phục baseline đã biết của user thử, không phải công thức cleanup cho một user bất kỳ.

### 9.8. Phép thử 3 — quota nhóm dùng chung cho hai user

Xác nhận user A và B đều không có limit hữu hạn và không còn dữ liệu từ các phép thử trước. Sau đó đặt quota group soft 8 MiB, hard 12 MiB; không giới hạn inode trong bước này:

~~~bash
sudo quota -v -u "$quota_user_a"
sudo quota -v -u "$quota_user_b"
sudo setquota -g "$quota_group" 8192 12288 0 0 "$quota_mount"
sudo quota -v -g "$quota_group"
~~~

Hai thư mục con của lab đã dùng một ít tài nguyên của group, vì vậy đừng yêu cầu group counter bắt đầu bằng 0 ở bước này. Tổng phải còn xa soft trước khi tạo tệp.

User A ghi 6 MiB, user B ghi 3 MiB:

~~~bash
sudo -u "$quota_user_a" -g "$quota_group" -- dd if=/dev/zero of="$quota_group_dir/g-a.bin" bs=1M count=6 conv=excl,fsync status=none
sudo -u "$quota_user_b" -g "$quota_group" -- dd if=/dev/zero of="$quota_group_dir/g-b.bin" bs=1M count=3 conv=excl,fsync status=none
ls -ln -- "$quota_group_dir"
sudo quota -v -g "$quota_group"
sudo quota -v -u "$quota_user_a"
sudo quota -v -u "$quota_user_b"
~~~

Kiểm tra hai tệp có owner khác nhau nhưng cùng GID thử. Group usage phải phản ánh cả hai cùng với phần metadata được tính; user usage chỉ phản ánh đối tượng của từng UID.

Trong khoảng grace còn hiệu lực, user B thử ghi thêm tối đa 4 MiB:

~~~bash
sudo -u "$quota_user_b" -g "$quota_group" -- dd if=/dev/zero of="$quota_group_dir/g-over.bin" bs=1M count=4 conv=excl,fsync status=none
quota_group_write_rc=$?
printf 'dd_exit=%s\n' "$quota_group_write_rc"
sudo quota -v -g "$quota_group"
sudo quota -v -u "$quota_user_b"
df -hT -- "$quota_mount"
~~~

Dự kiến thao tác không hoàn thành đủ vì hard group. Việc user B chưa có limit cá nhân không làm mất giới hạn group của tệp. Đây cũng không phải một phép “chia 12 MiB thành 6 MiB cho mỗi user”: ai ghi trước có thể dùng trước phần ngân sách chung.

Nếu kết quả khác kỳ vọng, dừng và đối chiếu GID thật, trạng thái group quota, đơn vị và grace. Không tạo thêm dữ liệu để tìm một ngưỡng khác.

### 9.9. Thu hồi và khôi phục baseline

Quan sát lại đường dẫn lab và chỉ xóa ba tên của phép thử group:

~~~bash
printf '%s\n' "$quota_lab_root"
ls -ln -- "$quota_group_dir"
sudo rm -f -- "$quota_group_dir/g-a.bin" "$quota_group_dir/g-b.bin" "$quota_group_dir/g-over.bin"
sudo quota -v -g "$quota_group"
~~~

Khôi phục các limit ban đầu đã xác nhận:

~~~bash
sudo setquota -u "$quota_user_a" 0 0 0 0 "$quota_mount"
sudo setquota -u "$quota_user_b" 0 0 0 0 "$quota_mount"
sudo setquota -g "$quota_group" 0 0 0 0 "$quota_mount"
~~~

Đảm bảo các thư mục con rỗng rồi dùng `rmdir`:

~~~bash
sudo rmdir -- "$quota_user_dir" "$quota_group_dir"
sudo rmdir -- "$quota_lab_root"
~~~

Nếu còn tệp hoặc thư mục đang dùng, `rmdir` thất bại. Kiểm tra nguyên nhân, không chuyển sang xóa đệ quy. Không xóa hai user/group đã được chuẩn bị vì bài chỉ sở hữu dữ liệu và limit của lab.

Đọc trạng thái cuối:

~~~bash
sudo quota -v -u "$quota_user_a"
sudo quota -v -u "$quota_user_b"
sudo quota -v -g "$quota_group"
sudo quotaon -p -u "$quota_mount"
sudo quotaon -p -g "$quota_mount"
~~~

Kỳ vọng usage của hai UID/GID trở lại baseline sau khi tài nguyên được thu hồi, cả bốn limit của mỗi chủ thể về 0, quota user/group vẫn hoạt động như trước. Không chạy `quotaoff` để dọn bài: điều đó đổi chính sách của toàn filesystem, không chỉ các chủ thể thử.

Giữ báo cáo ban đầu và kết quả đối chiếu. Lab không kiểm thử remount hoặc boot; không ghi kết luận về khả năng duy trì enforcement qua boot khi chưa có phép kiểm chứng đó.

### 9.10. Nếu lab bị ngắt giữa chừng

Đọc báo cáo và xác định bước cuối đã hoàn thành trước khi tiếp tục. Có thể tồn tại tệp một phần hoặc hạn mức đang còn thấp.

Thu hồi theo ba câu hỏi:

1. Đường dẫn nào thực sự do lab tạo?
2. UID/GID nào đang giữ usage và limit nào đã được đổi?
3. Giá trị ban đầu đã được ghi nhận là gì?

Không chạy lại toàn bộ phần tạo ở một thư mục cũ, không nâng hạn mức một user khác và không tắt quota toàn volume để làm các lệnh dọn chạy được. Nếu không thể xác minh quyền sở hữu phạm vi, dừng thay đổi và giữ bằng chứng cho người chuẩn bị VM.

## 10. Chẩn đoán khi kết quả không như dự kiến

### 10.1. Đã đặt hạn mức nhưng vẫn ghi vượt

Kiểm tra theo thứ tự:

| Điểm kiểm tra | Bằng chứng cần có |
|---|---|
| Đúng filesystem | Exact mountpoint và nguồn thực của đường ghi |
| Đúng chủ thể | UID/GID của tệp vừa tạo, không chỉ tên user đăng nhập |
| Đúng đơn vị | Bốn số đọc lại từ báo cáo khớp KiB và số inode dự kiến |
| Enforcement hoạt động | Trạng thái đúng loại user/group, không chỉ accounting |
| Thực sự cấp phát | Tệp không chỉ là sparse với logic size lớn |
| Đúng trạng thái soft/grace | Vượt soft trong grace còn có thể hợp lệ |
| Tiến trình không có đặc quyền vượt | Phép ghi chạy bằng tài khoản thường phù hợp |
| Không có layer/namespace khác | Ứng dụng và công cụ quan sát cùng góc nhìn lưu trữ |

Đặc quyền có thể làm phép thử sai mục tiêu. Linux có capability `CAP_SYS_RESOURCE` cho phép vượt disk quota trong những kiểm tra liên quan. Vì vậy, `sudo dd` chạy bằng root không phải bằng chứng đủ để kết luận hạn mức của user thường không có hiệu lực. Xem [capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html).

Đồng thời, một root shell viết tệp rồi `chown` sang user không tương đương user đó tự tạo/ghi. Thao tác đổi ownership còn có ảnh hưởng accounting và có thể bị giới hạn riêng; không dùng cách này để kiểm chứng luồng ghi thông thường.

### 10.2. Bị chặn dù mức dùng cá nhân còn thấp

Các khả năng thường gặp:

- Group quota của GID tệp đã đạt hard hoặc hết grace.
- Project quota hoặc giới hạn của môi trường áp dụng đồng thời.
- Inode quota đã hết dù block quota còn.
- Mức dùng có ở nơi khác trên cùng filesystem.
- Ứng dụng tạo tệp tạm hoặc giữ phiên bản cũ trước khi thay thế.
- Cần dự trữ cấp phát theo filesystem, nên ngưỡng một thao tác không trùng phép cộng logic size đơn giản.
- Filesystem toàn cục hoặc lớp bên dưới cạn tài nguyên dù quota cá nhân còn.

Ví dụ, một ứng dụng muốn thay tệp 6 GiB có thể tạo bản tạm 6 GiB trước khi rename. Hạn mức 10 GiB không bảo đảm quy trình đó hoàn thành khi tệp cũ vẫn còn. Dung lượng cuối cùng mong muốn là 6 GiB, nhưng đỉnh sử dụng trong thao tác có thể lớn hơn.

Không nâng quota ngay khi thấy lỗi mà chưa biết chủ thể hay tài nguyên nào đã chặn. Nếu group là giới hạn chung, tăng user limit không sửa nguyên nhân.

### 10.3. Thay thành viên nhóm không sửa GID của tệp cũ

Một quản trị viên thêm user vào nhóm `editors` rồi kỳ vọng toàn bộ dữ liệu cũ của user được tính vào quota `editors`. Điều đó không tự xảy ra.

Cần phân biệt:

~~~text
Danh sách nhóm của tiến trình → ảnh hưởng quyền và lựa chọn GID khi tạo
GID lưu trên đối tượng       → quyết định group accounting của đối tượng
~~~

Các tiến trình đang chạy có thể còn dùng danh sách nhóm cũ cho tới khi được tạo lại theo cơ chế đăng nhập/dịch vụ. Dùng `id` trong đúng ngữ cảnh và kiểm tra `ls -ln`/`stat` sau tạo.

Không dùng chgrp đệ quy trên toàn bộ dữ liệu để chữa nhầm quota. Việc chuyển GID là thay đổi ownership có thể đổi quyền và chuyển accounting giữa các nhóm, cần kế hoạch riêng.

### 10.4. Xóa dữ liệu nhưng quota chưa giảm

Trước tiên kiểm tra đã xóa tên nào, còn hard link nào không và tiến trình có giữ mở đối tượng không. Một tệp đã unlink nhưng còn được mở có thể vẫn giữ dung lượng được tính.

Sau đó đối chiếu phạm vi: `du` ở một thư mục nhỏ không liệt kê mọi dữ liệu của UID/GID trên filesystem. Nếu có snapshot, cơ chế chia sẻ hoặc một filesystem khác, cần công cụ phù hợp.

Không chỉnh số usage trong editor, xóa quota metadata hoặc chạy quotacheck trên live filesystem để “làm mới” chỉ vì báo cáo chưa giống kỳ vọng. Bộ đếm là thông tin về tài nguyên, không phải một giá trị người quản trị tự đặt lại cho đẹp.

### 10.5. Phân biệt các nhóm lỗi

| Lỗi/triệu chứng | Hướng xem trước |
|---|---|
| `Disk quota exceeded` / `EDQUOT` | User/group/project quota, block/inode, hard và grace |
| `No space left on device` / `ENOSPC` | Tài nguyên filesystem/layer, đồng thời giữ ngữ cảnh quota thực tế |
| `Permission denied` | Quyền đường dẫn, owner/group, ACL, cơ chế bảo vệ khác |
| `Read-only file system` | Trạng thái mount và lỗi filesystem |
| Công cụ báo không hỗ trợ quota | Kernel, filesystem, cơ chế metadata và mount |
| User báo cáo khác user dịch vụ | UID thực thi, namespace và ánh xạ định danh |
| Không thấy aquota trên ext4 | Xác minh quota inode nội bộ trước khi kết luận |
| Còn limit trong report nhưng không chặn | Enforcement, đặc quyền, đúng filesystem và cấp phát thực |

Ứng dụng có thể diễn giải hoặc gộp lỗi khác nhau. Ghi thông báo gốc, mã thoát, thời điểm và thao tác. Một tệp đầu ra có thể đã được tạo một phần sau lỗi; không coi sự tồn tại của tên là dấu hiệu export/upload đã hoàn chỉnh.

### 10.6. Quan sát có mục tiêu

Với một filesystem và user đã xác minh:

~~~bash
findmnt --target /duong/dan-ghi-that -o SOURCE,TARGET,FSTYPE,OPTIONS
df -hT -- /duong/dan-ghi-that
df -i -- /duong/dan-ghi-that
sudo quota -v -u ten_user-dich-vu
sudo quota -v -g ten_group-cua-tep
sudo repquota -u -n /diem-gan-da-xac-minh
sudo repquota -g -n /diem-gan-da-xac-minh
~~~

Các tên là placeholder và phải thay bằng dữ liệu thật. Có thể xem kernel log trong khoảng thời gian của lỗi nếu cần:

~~~bash
sudo journalctl -b -k --since "10 minutes ago" --no-pager
~~~

Log kernel không nhất thiết có một dòng cho mọi lần quota từ chối. Báo cáo quota và lỗi của tiến trình vẫn là bằng chứng chính của phép thử.

Không quét toàn máy hoặc đăng toàn bộ báo cáo user/group ra ngoài khi chỉ cần một volume. UID, tên tài khoản, đường dẫn và sơ đồ dung lượng có thể là thông tin hạ tầng cần giữ trong phạm vi phù hợp.

## 11. Đưa chính sách vào vận hành

### 11.1. Kiểm tra mức dùng trước khi hạ hạn mức

Một user đang dùng 15 GiB nhưng được đặt hard 10 GiB sẽ không tự có dữ liệu giảm xuống 10 GiB. Những thao tác cấp phát tiếp có thể bị chặn, bao gồm tạo tệp tạm phục vụ chỉnh sửa hoặc xuất dữ liệu để tự dọn.

Trước khi hạ:

1. Xác nhận chủ thể và dữ liệu thuộc phạm vi nào.
2. Trao đổi ngưỡng, thời điểm hiệu lực và cách thu hồi.
3. Dự kiến đỉnh dung lượng của tác vụ đang chạy.
4. Ghi giá trị cũ và khả năng khôi phục.
5. Kiểm chứng ứng dụng bằng luồng phù hợp.

Không dùng giới hạn rất nhỏ trên tài khoản dịch vụ thật để học hành vi lỗi.

### 11.2. Grace mặc định và countdown hiện tại cần được ghi riêng

Một báo cáo chính sách nên có:

~~~text
Giới hạn soft/hard
Grace mặc định theo loại quota trên filesystem
Chủ thể nào hiện đang vượt soft
Deadline/countdown hiện tại của từng tài nguyên
~~~

Chỉ ghi “grace 7 ngày” chưa cho biết một user đang còn 6 ngày hay đã quá hạn. Chỉ ghi “user còn grace” cũng chưa cho biết inode và block đang ở trạng thái nào.

Nếu cần gia hạn cho một trường hợp, dùng đúng chức năng và phạm vi đã chọn. Không đổi grace toàn filesystem để giải quyết một user mà bỏ qua các chủ thể khác.

### 11.3. Thay đổi ownership, di chuyển và sao chép ảnh hưởng accounting

- Đổi UID/GID của đối tượng có thể chuyển usage giữa các bộ đếm.
- Đổi tên hoặc di chuyển trong cùng filesystem, không đổi ownership, thường không tạo một bản dữ liệu độc lập.
- Di chuyển qua filesystem có thể cần sao chép trước rồi mới bỏ nguồn; quota ở đích có thể chặn giữa chừng.
- Hard link thêm tên cho cùng inode, không tạo nội dung sao lưu độc lập.
- Sao chép có thể tăng usage và inode ở đích, kể cả khi tên ở nguồn chưa được xóa.

Do đó, kế hoạch chuyển dữ liệu cần xét quota ở đích và trạng thái sau thất bại. Không xóa nguồn trước khi xác minh bản đích hoàn chỉnh.

### 11.4. Kiểm chứng sau boot khác phép thử runtime

Limit được lưu trong quota metadata không phải cấu hình tạm của một process. Tuy nhiên, lần mount sau vẫn cần đúng filesystem, cơ chế accounting/enforcement và đường khởi động phù hợp.

Một phép thử qua boot cần kế hoạch riêng trên môi trường thử:

~~~text
Mount đúng nguồn tại đúng điểm gắn
  → user/group quota ở trạng thái mong muốn
  → hạn mức đọc lại khớp
  → phép ghi của tài khoản thường bị cho phép/chặn đúng
  → ứng dụng xử lý lỗi đúng
~~~

Không reboot máy cung cấp dịch vụ chỉ để kiểm tra một bài học. Runtime PASS của lab không bao gồm bằng chứng boot PASS.

### 11.5. Theo dõi quota cùng capacity và retention

Cần theo dõi đồng thời mức dùng toàn filesystem và mức dùng của từng chủ thể. Soft limit có ích khi kèm hành động: chủ thể biết phải làm gì, trong bao lâu và liên hệ ai khi workload hợp lệ cần tăng.

Chính sách tốt còn xác định:

- Giới hạn số inode cho workload nhiều tệp nhỏ.
- Hạn mức dung lượng cho dữ liệu lớn và vùng tạm.
- Retention và cơ chế dọn của ứng dụng.
- Cảnh báo trước hết grace hoặc chạm hard.
- Cách xử lý tài khoản/nhóm không còn dùng và UID/GID cũ.
- Khả năng phục hồi hạn mức cùng dữ liệu sau di chuyển hoặc khôi phục máy.

Quota không thay thế sao lưu và không tự sửa một job tạo dữ liệu vô hạn.

## 12. Bài tập tự luyện

Các tình huống sau độc lập, dùng để thiết kế và suy luận. Không áp dụng tên hoặc hạn mức lên hệ thống thật.

### Bài 1 — Chọn đúng phạm vi

UID 1500 sở hữu 2 GiB trong `/home/an` và 3 GiB trong `/srv/cache/an`. Cả hai nằm trên filesystem A. UID đó còn sở hữu 4 GiB trên filesystem B.

User quota trên A nên được đối chiếu với 2, 5 hay 9 GiB theo mô hình không xét chi phí khác? Vì sao?

### Bài 2 — Thành viên nhóm và GID

An là thành viên nhóm `editors` và `archive`. An tạo tệp X mang GID `editors`, tệp Y mang GID `archive` trên cùng filesystem.

Tệp Y có tự được tính vào quota `editors` vì An là thành viên không? Cần kiểm tra gì khi muốn dữ liệu mới trong một thư mục chung mang GID `editors`?

### Bài 3 — Đổi đơn vị

Viết bốn số hạn mức cho một user:

~~~text
Block soft: 512 MiB
Block hard: 1 GiB
Inode soft: 10.000
Inode hard: 12.000
~~~

Dùng đơn vị số KiB của `setquota` và không dùng hậu tố.

### Bài 4 — Hiểu giá trị 0

Một quản trị viên chạy lệnh có bốn limit bằng 0 và nghĩ user đã bị cấm dùng dung lượng.

Giải thích ý nghĩa thật. User có còn bị group quota hoặc filesystem đầy chặn không?

### Bài 5 — Grace và hard

Giả sử:

~~~text
Block soft: 1 GiB
Block hard: 1,25 GiB
Grace: 24 giờ
Lần vượt soft bắt đầu: 10:00 ngày 1
Mức dùng lúc 11:00 ngày 1: 1,1 GiB
~~~

Tất cả mốc cùng múi giờ, bỏ qua thay đổi khác.

1. Lúc 11:00 ngày 1, có thể tăng thêm nếu chưa vượt hard và còn tài nguyên không?
2. Grace có cho phép ghi tới 1,5 GiB trong ngày 1 không?
3. Sau 10:00 ngày 2, nếu vẫn trên soft, điều gì xảy ra với cấp phát thêm?
4. Grace có tự xóa dữ liệu không?

### Bài 6 — Hai loại quota cùng áp dụng

User A còn 2 GiB trước hard cá nhân. Group GID của tệp chỉ còn 100 MiB trước hard. Một thao tác cần cấp phát mới 500 MiB.

Vì sao có thể bị chặn? Tăng hard cá nhân thêm 1 GiB có đủ sửa nguyên nhân không?

### Bài 7 — Inode không phải byte

User có block usage thấp nhưng inode hard=100 và đã dùng đủ 100 inode. Một chương trình muốn tạo một tệp rỗng mới.

Vì sao quota có thể từ chối? Xóa một tệp 10 GiB hay một tệp rỗng có ý nghĩa gì đối với số inode nếu mỗi tệp là một đối tượng riêng, không còn link/tham chiếu khác sau khi xóa?

### Bài 8 — Quyền quản trị làm sai phép thử

Quản trị viên đặt limit cho `qlaba` rồi chạy `sudo dd` không có `-u`, sau đó đổi owner tệp. Lệnh ghi thành công và người đó kết luận quota không hoạt động.

Nêu hai lý do phép thử không xác nhận được enforcement đối với user thường.

### Bài 9 — Sai công cụ theo cơ chế

Một ext4 dùng quota inode nội bộ không có tệp aquota nhìn thấy. Người học muốn tạo aquota bằng `touch` và chạy quotacheck có cờ ép trên filesystem đang ghi.

Vì sao không nên tiếp tục? Nêu các thông tin cần xác minh trước.

### Bài 10 — Giới hạn thấp hơn mức dùng hiện tại

User đang dùng 15 GiB. Hard được hạ xuống 10 GiB. User hỏi liệu hệ thống sẽ tự xóa 5 GiB hoặc cắt bớt tệp không.

Trả lời và nêu tác động có thể gặp khi user tạo bản tạm để chỉnh sửa dữ liệu cũ.

### Bài 11 — Lệnh grace có phạm vi nào?

Giải thích:

~~~bash
sudo setquota -u -t 86400 43200 /srv/data
~~~

Có phải chỉ đặt grace cho một user tên `data` không? Hai số mang đơn vị nào? Có nên dùng lệnh này để gia hạn một user mà không xem phạm vi không?

### Bài 12 — Group lab có baseline

Hai thư mục root:qlabg đã tồn tại trước phép thử group quota. Người học kỳ vọng group inode usage=0 vì chưa có tệp dữ liệu do hai user tạo.

Vì sao kỳ vọng đó chưa đúng? Vì sao lab dùng thư mục thuộc root để dễ cô lập user inode quota nhưng vẫn phải tính baseline group?

### Bài 13 — Báo cáo không giống du

`quota` của UID 1500 trên A báo mức dùng lớn hơn `du /home/an`. Chỉ từ chênh lệch đó có thể kết luận quota metadata hỏng không?

Nêu ít nhất ba điều cần kiểm tra trước khi nghĩ tới quét sửa.

### Bài 14 — Hoàn tất và thu hồi

Sau lab, user/group ban đầu đều có bốn limit bằng 0. Có đề xuất chạy `quotaoff -a` để trở lại bình thường.

Vì sao cách đó vượt phạm vi cleanup? Nêu các điều kiện để báo runtime PASS và các bước khôi phục phù hợp.

## 13. Hướng dẫn trả lời và tự đối chiếu

### Bài 1

Theo mô hình đã cho, đối chiếu user usage trên A với 5 GiB. Cả hai cây trên cùng A có dữ liệu thuộc UID 1500. B có bộ đếm riêng, không cộng 4 GiB của B vào limit của A.

Thực tế cần dùng báo cáo quota và xét cấp phát/chi phí được tính, không chỉ cộng logic size.

### Bài 2

Không. Group accounting dựa vào GID đối tượng, không phải cộng mọi dữ liệu của từng thành viên cho mọi nhóm người đó tham gia.

Kiểm tra GID thư mục, setgid, danh tính tiến trình tạo và GID tệp mới. Group membership hoặc tên thư mục đơn lẻ chưa đủ. Không tự đổi GID đệ quy của dữ liệu cũ.

### Bài 3

Bốn số:

~~~text
524288 1048576 10000 12000
~~~

512 MiB bằng 524.288 KiB; 1 GiB bằng 1.048.576 KiB. Hai số cuối là số inode, không nhân với 1024.

### Bài 4

Bốn giá trị 0 bỏ các hạn mức tương ứng của chủ thể trên filesystem được chọn. Chúng không có nghĩa cấm dùng 0 byte.

Group/project quota liên quan và tài nguyên filesystem vẫn có thể chặn. Trạng thái quota của toàn filesystem cũng không bị tắt chỉ từ việc một record có limit bằng 0.

### Bài 5

1. Có thể tăng trong grace, nếu không vượt hard, không chạm giới hạn khác và còn tài nguyên.
2. Không. Hard 1,25 GiB vẫn có hiệu lực.
3. Soft trở thành ngưỡng bắt buộc cho cấp phát tiếp khi vẫn còn vượt soft theo tình huống; cần giảm usage xuống dưới soft hoặc xử lý chính sách phù hợp.
4. Không. Grace không phải cơ chế tự xóa.

Mốc thời hạn thuộc lần vượt trong giả định. Không dùng một con số grace mặc định để suy ra deadline hiện tại khi chưa xem báo cáo.

### Bài 6

Group hard có thể chặn vì cấp phát dự kiến 500 MiB lớn hơn phần 100 MiB còn lại của group. User vẫn cần đáp ứng cả giới hạn liên quan.

Tăng user limit không tăng ngân sách group. Cần xem dữ liệu nhóm và chính sách nhóm, không chỉnh một limit không phải nguyên nhân.

### Bài 7

Tạo tệp rỗng vẫn cần inode mới. Block usage thấp không làm mất inode hard.

Với giả định mỗi đối tượng riêng và thu hồi hoàn tất, xóa mỗi tệp trả một inode; tệp 10 GiB còn có thể trả nhiều block hơn. Khi mục tiêu là inode, kích thước lớn không tự đồng nghĩa giải phóng nhiều inode.

### Bài 8

Phép ghi chạy bằng danh tính root, không phải UID của user cần thử. Đặc quyền có thể vượt quota nên kết quả không phản ánh hành vi user thường.

Đổi ownership sau ghi là thao tác khác, có ảnh hưởng accounting/giới hạn riêng và không mô phỏng đúng quá trình user tự tạo/cấp phát. Cần chạy phép ghi bằng user/GID phù hợp từ đầu, rồi kiểm tra owner và báo cáo.

### Bài 9

Quota inode nội bộ là cơ chế khác với external aquota; không có tệp nhìn thấy không chứng minh thiếu dữ liệu quota. `touch` không tạo một cơ sở dữ liệu quota hợp lệ.

Cần xác định filesystem/feature, trạng thái user/group, mount và công cụ/kernel. Quét sửa trên filesystem đang ghi còn có nguy cơ không nhất quán; không ép bỏ các bước bảo vệ của công cụ.

### Bài 10

Không có hành vi tự xóa/cắt tệp chỉ vì hạ hard trong mô hình này. User đang ở trên hạn mức mới và các nhu cầu cấp phát thêm có thể bị từ chối.

Tạo bản tạm cho chỉnh sửa cần dung lượng/inode mới nên có thể thất bại dù mục tiêu cuối là giảm dữ liệu. Cần kế hoạch thu hồi và thay đổi limit, không đột ngột hạ mà không xét workflow.

### Bài 11

Lệnh chỉnh grace mặc định cho loại user quota trên filesystem `/srv/data`. Không có tên user trong dạng lệnh này.

Các số là giây: 24 giờ block và 12 giờ inode. Thay đổi phạm vi này có thể ảnh hưởng chính sách cho nhiều user; không dùng nó để gia hạn riêng một người mà chưa xem đúng công cụ/ngữ nghĩa và deadline đang có.

### Bài 12

Thư mục cũng là đối tượng inode và có GID qlabg, nên group counter đã có baseline. Nó còn có thể dùng block được tính.

Các thư mục thuộc UID root giúp không tiêu thụ inode của qlaba trong phép thử user, nhưng GID thử vẫn khiến chúng đóng góp vào group accounting. Hai phạm vi không có cùng baseline.

### Bài 13

Chưa thể kết luận hỏng. Cần xem dữ liệu của UID ở nơi khác trên A, tệp đã unlink còn mở, hard link, phạm vi/permission của du, apparent so với allocated, thời điểm đo và cơ chế filesystem.

`du /home/an` chỉ đi qua một cây, còn user quota có phạm vi toàn filesystem A. Quét sửa không phải thao tác refresh báo cáo thông thường.

### Bài 14

`quotaoff -a` thay đổi trạng thái nhiều filesystem/loại quota theo phạm vi công cụ, vượt việc khôi phục ba record thử. Nó có thể ảnh hưởng các user khác và chính sách đang vận hành.

Runtime PASS cần đúng mount, UID/GID, hạn mức đọc lại đúng, phép ghi hữu hạn được cho phép/chặn vì đúng tài nguyên và filesystem vẫn còn chỗ. Sau đó chỉ xóa tệp/thư mục lab, bảo đảm tham chiếu đã đóng, khôi phục limit cũ đã ghi, đọc lại usage/trạng thái. User/group quota của filesystem vẫn hoạt động như ban đầu.

Kết quả đó chưa bao gồm kiểm thử boot hoặc remount. Cần một phép thử có kế hoạch riêng nếu mục tiêu triển khai yêu cầu khả năng duy trì qua các giai đoạn ấy.

## 14. Tiêu chí hoàn thành

Bạn hoàn thành bài khi có thể chỉ rõ quota áp trên filesystem nào, cho UID/GID nào, với bốn hạn mức dùng đơn vị gì; đọc được trạng thái soft/hard/grace và kiểm chứng enforcement bằng chủ thể thường.

Một cấu hình có thể giải thích được phải nối đủ các phần: filesystem hỗ trợ đúng cơ chế, accounting đúng chủ thể, enforcement hoạt động, ownership phù hợp và phép thử có bằng chứng. Khi lỗi xảy ra, dùng dữ kiện để xác định user, group, inode, block hay giới hạn khác trước khi thay đổi chính sách.

Với lab, ghi số liệu thật và khôi phục đúng phạm vi đã thay. Với hệ thống thật, kết hợp quota với capacity, retention, giám sát và khả năng khôi phục dữ liệu.

