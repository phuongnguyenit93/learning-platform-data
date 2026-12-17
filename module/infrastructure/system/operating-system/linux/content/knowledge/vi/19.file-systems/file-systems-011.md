# Thiết kế bố trí dữ liệu cho log, ứng dụng và thư mục dùng chung

## 1. Mục tiêu: bố trí theo vòng đời và phạm vi ảnh hưởng

Một máy Ubuntu có thể chứa binary ứng dụng, cấu hình, cơ sở dữ liệu, log, cache, tệp tạm và dữ liệu nhiều người cùng sử dụng. Nếu gom tất cả vào một nơi mà không có giới hạn, một đợt log tăng mạnh hoặc một người chép tệp lớn có thể làm ảnh hưởng cả hệ điều hành.

Thiết kế bố trí dữ liệu cần trả lời đồng thời:

- Loại dữ liệu nào cần lưu lâu dài, loại nào có thể tạo lại?
- Ai ghi, ai đọc và ai được xóa?
- Dữ liệu tăng nhanh đến đâu, có chỗ cho cập nhật/khôi phục không?
- Nếu đầy, mất mount hoặc lỗi thiết bị thì thành phần nào bị ảnh hưởng?
- Backup, restore và chuyển sang máy khác cần giữ những gì?

Sau bài này, bạn có thể lập một sơ đồ đường dẫn, bảng dung lượng, ma trận quyền và kế hoạch vận hành có thể kiểm chứng. Môi trường tham chiếu là Ubuntu 24.04 LTS; đường dẫn thực của gói/ứng dụng phải được ưu tiên theo tài liệu và cấu hình đang dùng.

Bài thiên về thiết kế và khảo sát chỉ đọc. Không yêu cầu chia lại ổ, di chuyển /var/log, đổi quyền đệ quy, tạo user/group trên máy thật hoặc sửa cấu hình dịch vụ. Các khối cấu hình là **bản thiết kế minh họa**, không được chép vào production khi chưa điều chỉnh và thử trong môi trường riêng.

## 2. Phân loại dữ liệu trước khi chọn đường dẫn

Đầu tiên lập danh mục theo tính chất, không theo tên thư mục đang quen dùng.

| Loại dữ liệu | Ví dụ | Mất thì sao? | Cách xử lý chính |
|---|---|---|---|
| Chương trình phát hành | Binary, thư viện và tài nguyên đi kèm phiên bản. | Có thể cài lại nếu giữ artifact/phiên bản. | Chủ sở hữu triển khai, ứng dụng thường chỉ đọc. |
| Cấu hình | Tham số dịch vụ, kết nối và chính sách. | Dịch vụ có thể không chạy đúng. | Quản lý thay đổi, backup và bảo vệ bí mật. |
| Trạng thái bền vững | Database, hàng đợi bền, metadata ứng dụng. | Có thể mất dữ liệu/nghiệp vụ. | Backup nhất quán, quyền riêng và dung lượng dự báo. |
| Nội dung dùng chung | Tài liệu nhóm, tệp được phục vụ cho người dùng. | Người dùng mất nội dung làm việc. | Quyền theo vai trò, quota/retention và restore. |
| Log | Nhật ký vận hành, truy cập, lỗi. | Giảm khả năng chẩn đoán/đối chiếu. | Rotate, giới hạn dung lượng, chuyển tiếp nếu cần. |
| Cache | Dữ liệu tải/biên dịch có thể tạo lại. | Có thể chậm hoặc cần tài nguyên tái tạo. | Giới hạn, chính sách dọn và đánh giá chi phí rebuild. |
| Tệp tạm/runtime | Socket, PID, file trung gian trong một lần chạy. | Có thể phải tạo lại sau restart/boot. | Không coi là nơi lưu dữ liệu duy nhất. |
| Backup | Bản có thể khôi phục từ thời điểm trước. | Mất đường phục hồi nếu nguồn gặp sự cố. | Tách phạm vi lỗi, quyền và kiểm thử restore. |

Một tệp do ứng dụng tạo chưa chắc là cache. Nếu xóa nó làm mất dữ liệu người dùng hoặc không thể tạo lại, nó thuộc trạng thái bền vững.

Cũng không coi mọi dữ liệu có thể cài lại là miễn phí: cache lớn hoặc artifact từ bên ngoài có thể cần thời gian/mạng để tái tạo. Ghi rõ thời gian phục hồi được chấp nhận.

## 3. Chọn đường dẫn có ý nghĩa

### 3.1. Bố trí tham chiếu cho ứng dụng tùy biến

Ví dụ tên ứng dụng giả định là lessonapp, không ám chỉ ứng dụng đã cài trên máy:

```text
/opt/lessonapp/releases/<version>/   Bản chương trình do quy trình triển khai quản lý
/opt/lessonapp/current              Tham chiếu bản đang dùng nếu quy trình chọn cách này
/etc/lessonapp/                     Cấu hình hệ thống của ứng dụng
/var/lib/lessonapp/                 Trạng thái bền vững riêng của ứng dụng
/var/cache/lessonapp/               Cache có thể tạo lại theo hợp đồng ứng dụng
/var/log/lessonapp/                 Log dạng file nếu chọn cơ chế này
/run/lessonapp/                     Socket/PID/runtime không bền qua boot
/srv/lessonshare/                   Nội dung dùng chung theo thiết kế của đơn vị
```

Đây là một bố trí có thể lựa chọn cho ứng dụng do quản trị viên tự triển khai. Ứng dụng cài từ APT có thể đặt binary trong các đường dẫn của gói dưới /usr và dữ liệu theo quy ước gói. Không di chuyển file do gói quản lý sang /opt chỉ để ép mọi ứng dụng giống sơ đồ.

Vai trò các nhánh hệ thống được giải thích trong [hier(7)](https://man7.org/linux/man-pages/man7/hier.7.html) và [file-hierarchy của systemd](https://www.freedesktop.org/software/systemd/man/255/file-hierarchy.html).

### 3.2. Không gắn dữ liệu thay đổi vào thư mục release

Nếu database, upload hoặc log nằm bên trong thư mục phiên bản:

- Dọn release cũ có thể xóa dữ liệu còn cần.
- Rollback binary có thể trỏ về một cây dữ liệu cũ/khác.
- Cấp quyền ghi cho service vào release làm mờ ranh giới giữa chạy ứng dụng và sửa chương trình.
- Backup khó tách artifact có thể tải lại khỏi state phải giữ.

Tách binary và state giúp cập nhật/rollback có phạm vi rõ. Tuy nhiên rollback binary vẫn phải tương thích schema dữ liệu; đổi symlink current không tự đảo migration database.

### 3.3. /srv không tự tạo một dịch vụ chia sẻ

Đặt tên /srv/lessonshare chỉ thể hiện ý nghĩa tổ chức. Nó không tự cấu hình SMB/NFS, không tạo quyền cho mọi người và không làm nội dung có mặt trên máy khác.

Nếu cung cấp qua mạng, thiết kế thêm giao thức, ánh xạ danh tính, quyền share và quyền filesystem. Máy khách Windows truy cập qua SMB không bắt buộc ổ máy chủ phải dùng exFAT.

Với chia sẻ local nhiều người trên Linux, dùng filesystem có ngữ nghĩa quyền/ACL phù hợp. Một tên thư mục dùng chung không thay cho kế hoạch quyền.

### 3.4. Dữ liệu tạm cần hợp đồng rõ

/Run dùng cho runtime, thường không bền qua boot. /Tmp và /var/tmp có chính sách vòng đời/dọn khác nhau theo hệ thống; không đặt dữ liệu duy nhất vào đó chỉ vì ứng dụng cần một chỗ ghi.

Tệp trung gian phải được ghi nhận: kích thước tối đa, ai dọn, sau bao lâu, có thể xóa khi ứng dụng đang chạy không và có cần nằm cùng filesystem với đích cuối không.

Nếu ứng dụng hoàn tất upload bằng atomic rename, việc đặt staging và đích ở hai filesystem khác nhau có thể làm thao tác rename không thực hiện như mong đợi. Chọn đường tạm theo hành vi ứng dụng, không chỉ theo thư mục nào còn trống.

## 4. Thư mục, filesystem và volume là ba quyết định

### 4.1. Tách tên không tự tách dung lượng

Hai thư mục /var/lib/lessonapp và /var/log/lessonapp có thể cùng nằm trên root. Khi đó log tăng vẫn dùng chung dung lượng và inode với hệ điều hành, trừ khi có cơ chế giới hạn phù hợp.

Dùng findmnt để chứng minh chúng nằm ở đâu; không suy ra từ tên.

### 4.2. Các cách tạo ranh giới

| Cách bố trí | Có thể đạt | Chi phí/giới hạn |
|---|---|---|
| Nhiều thư mục trong cùng filesystem | Dễ triển khai, chia sẻ phần trống linh hoạt. | Không tự giới hạn dung lượng từng nhóm dữ liệu. |
| Quota theo người/nhóm/project | Giới hạn sử dụng theo cơ chế được hỗ trợ. | Cần đúng feature, accounting và chính sách xử lý vượt hạn mức. |
| Subvolume Btrfs | Tách cây/snapshot và một số chính sách theo thiết kế. | Không mặc nhiên có pool dung lượng riêng; cần quota nếu muốn giới hạn tương ứng. |
| Filesystem riêng trên LV/phân vùng | Ranh giới dung lượng, mount và một số tùy chọn riêng. | Phải dự báo, theo dõi từng nguồn và thiết kế dependency. |
| Thiết bị/storage độc lập | Có thể tách tải và một số phạm vi lỗi. | Tùy hạ tầng; tăng chi phí và công việc vận hành. |

Bốn LV trên cùng một SSD có thể hạn chế việc log làm đầy root về mặt dung lượng, nhưng vẫn chia sẻ lỗi thiết bị, controller và tài nguyên I/O. Đừng viết “tách LV nên database không bị log ảnh hưởng hiệu năng” khi chưa có kiểm soát/đo tải.

Bind mount đổi cách nhìn đường dẫn, không tự tạo thêm capacity hoặc bản sao an toàn.

### 4.3. Tách đúng mức

Máy học tập nhỏ có thể dùng một filesystem với đường dẫn rõ, log bounded và backup phù hợp. Không cần tạo hàng chục phân vùng chỉ để mọi nhánh có mount riêng.

Máy dịch vụ có log tăng biến động, state quan trọng và thư mục nhiều người ghi có thể cần ranh giới mạnh hơn. Quyết định dựa trên hậu quả khi đầy và cách vận hành, không dựa vào số lượng thư mục.

## 5. Tình huống thiết kế xuyên suốt

Các số dưới đây là **dữ kiện giả định cho bài tập**, không phải dung lượng khuyến nghị mặc định cho mọi máy Ubuntu.

Một máy Ubuntu nội bộ có:

- Một service lessonapp chạy bằng tài khoản riêng.
- Một nhóm người biên tập nội dung chung; một nhóm khác chỉ đọc.
- Service chỉ cần đọc nội dung chung, không được sửa chương trình hoặc tệp của nhóm.
- Một vùng LVM thick có **200 GiB có thể phân bổ ròng** sau các phần đã dành ngoài phạm vi bài. Không tính /boot, swap hoặc overhead VG vào 200 GiB lần nữa.
- Cần lập kế hoạch cho 12 tuần, theo đơn vị GiB.
- Backup phục hồi nằm ở nơi độc lập, không chiếm dung lượng trong 200 GiB này.

Dữ liệu dự báo:

| Hạng mục | Dữ kiện |
|---|---|
| Root và thành phần hệ thống | Đang dùng 14 GiB; cần 6 GiB cho cập nhật, 4 GiB hoạt động khác và 8 GiB dự phòng. |
| State lessonapp | Đang dùng 24 GiB; tăng 1,5 GiB/tuần trong 12 tuần; cần thêm 6 GiB tạm trong tác vụ nặng. |
| File log lessonapp | 7 ngày log đã xoay, dự toán 1,2 GiB/ngày; active log tối đa dự kiến 2 GiB; burst thêm 3 GiB. |
| Thư mục chung | Hiện 16 GiB; dự báo tăng thêm tổng 12 GiB; đợt export cần thêm 8 GiB. |

Áp dụng headroom **25% của mức sử dụng đỉnh đã tính** cho state, log ứng dụng và thư mục chung, rồi làm tròn dung lượng đề xuất lên mức thuận tiện. Root đã có khoản dự phòng riêng 8 GiB nên không nhân thêm 25% trong tình huống này.

Log lessonapp dạng file là một kênh cần tính riêng. Journal hệ thống được đặt ngân sách trong root; không cộng cùng một file log hai lần hoặc giả định chuyển stdout sang journal sẽ xóa ngay các file cũ.

Không giả định tỷ lệ nén log: dùng 1,2 GiB/ngày như dung lượng phải dự toán cho phần lưu đã xoay theo đề.

## 6. Tính dung lượng và phần dự trữ

### 6.1. State ứng dụng

```text
Tăng trưởng 12 tuần = 1,5 × 12 = 18 GiB
State dự kiến = 24 + 18 = 42 GiB
Đỉnh có tác vụ tạm = 42 + 6 = 48 GiB
Headroom = 48 × 25% = 12 GiB
Nhu cầu có headroom = 60 GiB
Đề xuất cấp = 64 GiB
```

Sáu GiB tạm ở đây thuộc workload state của đề. Nếu ứng dụng thực tạo thêm một bản backup/export trên cùng volume, phải đưa dung lượng đó vào mô hình; không mặc định nó đã được tính.

### 6.2. Log ứng dụng

```text
Log đã xoay = 7 × 1,2 = 8,4 GiB
Đỉnh = 8,4 + 2 + 3 = 13,4 GiB
Có headroom = 13,4 × 1,25 = 16,75 GiB
Đề xuất cấp = 24 GiB
```

Bảy ngày đã xoay trong đề tách khỏi active log 2 GiB. Đây là cách đếm giả định để tránh nhầm retention bao gồm hay không bao gồm tệp đang ghi.

Giới hạn active/burst là giả định phải được kiểm chứng bằng cơ chế logging và tần suất rotate thực. Một log tăng không giới hạn sẽ làm mô hình không còn đúng.

### 6.3. Nội dung chung

```text
Nội dung dự kiến = 16 + 12 = 28 GiB
Đỉnh khi export = 28 + 8 = 36 GiB
Có headroom = 36 × 1,25 = 45 GiB
Đề xuất cấp = 48 GiB
```

Mười hai GiB là tăng trưởng tổng của kỳ theo đề, không phải 12 GiB mỗi tuần. Export 8 GiB là phần phát sinh có thể đồng thời tồn tại với dữ liệu gốc.

### 6.4. Bảng phân bổ đề xuất

| Nguồn | Đường mount dự kiến | Cấp ban đầu |
|---|---|---:|
| Root | / | 32 GiB |
| State | /var/lib/lessonapp | 64 GiB |
| Log file lessonapp | /var/log/lessonapp | 24 GiB |
| Nội dung chung | /srv/lessonshare | 48 GiB |
| Chưa cấp LV, giữ trong VG | Không phải một mountpoint | 32 GiB |
| **Tổng** | | **200 GiB** |

Kiểm tra: 32 + 64 + 24 + 48 + 32 = 200 GiB.

Headroom đã nằm trong các LV được cấp. Phần VG free 32 GiB là dự trữ ở lớp khác, có thể dùng khi tăng một LV theo kế hoạch; không tính nó như phần trống tự động sẵn có cho mọi filesystem.

Bảng là thiết kế thick LV, không dùng thin provisioning nên không giả định overcommit. Trên hệ thống thật, chọn filesystem và kích thước phải tính overhead, tính năng và đơn vị công cụ, không dựa vào dung lượng quảng cáo của ổ.

## 7. Chọn filesystem và ranh giới vận hành

Một phương án đơn giản cho tình huống là ext4 cho các nguồn cần quyền Linux. Nó phù hợp khi chưa có yêu cầu snapshot/nén tích hợp bắt buộc và đội ngũ đã có quy trình kiểm tra/backup.

XFS hoặc Btrfs cũng có thể được cân nhắc nếu có yêu cầu cụ thể, nhưng phải thay đổi kế hoạch vận hành tương ứng:

- XFS phù hợp với nhiều workload Linux, nhưng không dựa vào thu nhỏ tùy ý trên nền Ubuntu 24.04 để bù một quyết định cấp quá lớn.
- Btrfs có snapshot/subvolume, nhưng không coi mỗi subvolume là một dung lượng độc lập hoặc snapshot là backup ngoài máy.
- FAT/exFAT không là lựa chọn mặc định cho state và thư mục nhiều người dùng cần lưu quyền Linux.

Không có yêu cầu tạo filesystem mới trong bài. Phương án này là tài liệu để đánh giá; triển khai phân vùng/LV/mount cần một nhiệm vụ thay đổi riêng có backup và console.

Đối với log, mục tiêu tách 24 GiB là giới hạn ảnh hưởng khi tăng dung lượng. Nó không bảo đảm ứng dụng sẽ tiếp tục chạy tốt khi log đầy; hành vi đó phải được thiết kế và thử riêng.

## 8. Thiết kế quyền: ai được sửa dữ liệu nào?

### 8.1. Ma trận vai trò cho tình huống

Tên tài khoản/nhóm dưới đây là giả định để thiết kế, chưa được tạo trên máy:

| Vị trí | Người triển khai/root | Service lessonapp | Nhóm lesson-edit | Nhóm lesson-read |
|---|---|---|---|---|
| Binary/release | Cập nhật theo quy trình. | Đọc/chạy cần thiết, không ghi. | Không ghi. | Không cần truy cập. |
| Cấu hình | Sửa và quản lý bí mật. | Chỉ đọc phần cần thiết. | Không mặc định được đọc. | Không truy cập. |
| State riêng | Backup/khôi phục có kiểm soát. | Đọc/ghi theo ứng dụng. | Không truy cập. | Không truy cập. |
| File log | Quản trị/rotate theo cơ chế. | Ghi theo kênh đã chọn. | Không mặc định được đọc. | Không mặc định được đọc. |
| Nội dung chung | Quản trị và phục hồi. | Chỉ đọc theo yêu cầu đề. | Đọc/ghi cộng tác. | Chỉ đọc/tìm kiếm thư mục. |
| Runtime | Quản trị khi cần. | Tạo/dùng theo service. | Không truy cập nếu không có nhu cầu. | Không truy cập. |

Quyền quản trị không có nghĩa mọi thao tác nên chạy root. Tài khoản service phải có đúng vùng ghi cần thiết, giúp một lỗi ứng dụng không tự trở thành quyền sửa release hoặc toàn bộ nội dung nhóm.

Bí mật trong cấu hình, log và backup cần được xét riêng. Một nhóm chỉ đọc nội dung chung không nên tự động được đọc token, chuỗi kết nối hoặc log chứa dữ liệu người dùng.

### 8.2. Mode và chủ sở hữu là điểm bắt đầu

Ví dụ thiết kế, không phải lệnh thay quyền trên máy:

| Đối tượng | Chủ sở hữu/nhóm dự kiến | Quyền định hướng |
|---|---|---|
| Thư mục release | root và nhóm triển khai theo quy trình | Service không có quyền ghi. |
| Cấu hình nhạy cảm | root:lessonapp | Thư mục 0750, file bí mật 0640 nếu đáp ứng ứng dụng. |
| State riêng | lessonapp:lessonapp | Thư mục 0700 hoặc hẹp theo nhu cầu tiến trình. |
| Log file riêng | lessonapp và nhóm đọc log được thiết kế | File thường 0640, thư mục có quyền traverse phù hợp. |
| Thư mục cộng tác | root:lesson-edit | Setgid, nhóm có rwx; thêm quyền đọc bằng ACL nếu cần. |

Đây không là bộ mode áp dụng cho mọi gói. Một database có user riêng, một log collector cần mở tệp hoặc một ứng dụng dùng sandbox có thể yêu cầu thiết kế khác.

Không sửa permission đệ quy lên toàn bộ /var/lib hay /srv để giải một lỗi cụ thể. Trước hết xác định tệp, thư mục cha và danh tính tiến trình đang bị từ chối.

### 8.3. Setgid không tự bảo đảm mọi file đều group-writable

Setgid trên thư mục giúp đối tượng mới kế thừa nhóm theo quy tắc Linux phù hợp. Nhưng quyền file còn phụ thuộc mode mà chương trình yêu cầu, umask, default ACL và các thay đổi sau khi tạo.

Do đó thư mục mode 2770 không tự bảo đảm mọi file do editor tạo sẽ có group write. Một ứng dụng cố tạo file 0600 có thể làm người khác không sửa được, dù thư mục cha hợp lệ.

Default ACL là cách định nghĩa quyền ban đầu cho đối tượng mới trong thư mục. ACL mask giới hạn quyền hiệu lực của owning group/named entries; cần đọc effective permissions, không chỉ dòng chứa tên nhóm. Xem [acl(5)](https://man7.org/linux/man-pages/man5/acl.5.html).

### 8.4. Một ACL mẫu để phân tích

Giả sử thư mục /srv/lessonshare/projects do root sở hữu, owning group là lesson-edit. Mẫu metadata dự kiến:

```text
user::rwx
user:lessonapp:r-x
group::rwx
group:lesson-read:r-x
mask::rwx
other::---

default:user::rwx
default:user:lessonapp:r-x
default:group::rwx
default:group:lesson-read:r-x
default:mask::rwx
default:other::---
```

Mẫu thể hiện service chỉ đọc, editor cộng tác và reader chỉ đọc. Nó chưa là chứng minh ứng dụng tạo file với quyền đúng; phải thử các cách tạo/copy/upload thật. Default ACL không tự thêm quyền thực thi cho một file thường nếu mode tạo không cho phép.

Đường dẫn cha cũng phải cho phép traverse phù hợp. Có quyền trên file cuối nhưng không đi qua được một thư mục cha vẫn có thể bị từ chối.

Nếu thay ACL bằng công cụ, cần biết thao tác sửa entry khác thay toàn bộ ACL và cách tính lại mask. Đừng chép một mẫu ACL lên cây hiện có làm mất quyền hợp lệ khác. Cơ chế công cụ được mô tả trong [setfacl](https://man7.org/linux/man-pages/man1/setfacl.1.html).

### 8.5. Ai được xóa tệp của ai?

Quyền xóa/đổi tên thường liên quan quyền ghi và tìm kiếm của thư mục cha, không chỉ quyền ghi vào tệp. Trong thư mục cộng tác có group write, một editor có thể có khả năng xóa tệp của editor khác theo chính sách đã chọn.

Nếu yêu cầu “mọi người cùng tạo nhưng chỉ được xóa tệp của mình”, cần thiết kế khác, chẳng hạn sticky bit hoặc các thư mục riêng; đồng thời kiểm tra workflow. Sticky bit không là cơ chế lịch sử/backup và có thể cản cộng tác mong muốn.

Không thêm sticky bit như một quy tắc chung cho mọi share. Trước hết quyết định đây là thư mục cộng tác, inbox nộp tệp, kho chỉ đọc hay không gian riêng của từng người.

## 9. Log: chọn kênh và giới hạn cả vòng đời

### 9.1. Journal hay file log?

Một service có thể ghi stdout/stderr vào journal, dùng file riêng, hoặc có nhu cầu nhiều kênh khác nhau. Cần biết kênh nào giữ bản chính, ai đọc và nơi nào chịu dung lượng.

Nếu vừa ghi file ứng dụng vừa thu cùng nội dung vào journal/collector, phải tính chi phí trùng và thời gian giữ ở từng nơi. Đừng cộng file dự báo rồi quên journal, hoặc cắt một kênh mà chưa xác minh bên điều tra cần gì.

Tình huống của bài cấp 24 GiB riêng cho log file lessonapp. Journal mặc định hệ thống vẫn là phần ngân sách root; mount /var/log/lessonapp không chuyển /var/log/journal sang volume đó.

### 9.2. Retention cần cả thời gian và dung lượng

Một chính sách log cần mô tả:

- Giữ tối thiểu/tối đa bao lâu theo mục tiêu vận hành.
- Lượng log bình thường và burst.
- Kích thước file active, số bản xoay và chi phí nén tạm.
- Tần suất tác vụ thực sự kiểm tra điều kiện rotate.
- Hành vi ứng dụng khi log không ghi được.
- Ai được đọc và ai được thay đổi/xóa.
- Có chuyển log ra nơi độc lập không và khi mạng đứt thì buffer ở đâu.

“Daily, rotate 7” không tự là giới hạn cứng theo byte. Nếu log tăng nhanh giữa hai lần chạy, nó vẫn có thể vượt dự báo. Các tiêu chí size/maxsize cũng chỉ được xem xét khi logrotate được thực thi theo lịch.

Nén không nên được tính như một tỷ lệ tiết kiệm chắc chắn nếu chưa đo dữ liệu. Có thể còn bản chưa nén và vùng tạm trong quá trình nén.

### 9.3. Rotate cần ứng dụng hợp tác

Đổi tên file active rồi tạo file mới không bắt buộc tiến trình đang mở file cũ chuyển sang file mới. Ứng dụng cần có cơ chế reopen log hoặc cơ chế logging phù hợp được tài liệu hỗ trợ.

Copytruncate giữ inode của file đang ghi nhưng có khoảng thời gian có thể làm mất bản ghi giữa copy và truncate. Nó không là lựa chọn an toàn mặc định cho mọi log.

Không đoán tín hiệu HUP luôn có nghĩa reopen; một số tiến trình có hành vi khác. Dùng cấu hình/tài liệu đúng ứng dụng. Giới hạn và các lựa chọn rotate được mô tả trong [logrotate](https://man7.org/linux/man-pages/man8/logrotate.8.html).

Không xóa thẳng file log đang mở để chữa đầy: tên có thể mất trong khi tiến trình vẫn giữ dung lượng. Xác định nguồn tăng và phương án rotate/reopen theo quy trình.

### 9.4. Journal có giới hạn và cách tính riêng

Journald có chính sách lưu persistent/volatile và các giới hạn như SystemMaxUse, SystemKeepFree hoặc các lựa chọn Runtime tương ứng. Persistent thường dùng nhánh /var/log/journal; volatile dùng /run/log/journal theo cấu hình.

Đặt một con số giới hạn không có nghĩa toàn filesystem được journald bảo vệ khỏi mọi nguồn khác ghi. Giới hạn file active/archived và dung lượng đã tồn tại cũng cần được hiểu đúng. Xem [journald.conf 255](https://www.freedesktop.org/software/systemd/man/255/journald.conf.html).

Với đề bài, ngân sách journal trên root là một phần thiết kế phải được kiểm chứng, chẳng hạn mục tiêu khoảng 2 GiB trong khoản root đã dự toán; đây không là mặc định Ubuntu được khẳng định cho mọi máy.

Bài không sửa journald hoặc chạy vacuum. Xóa lịch sử log là thay đổi retention riêng, không được suy ra từ nhu cầu lập bố trí.

### 9.5. Log đầy thì service làm gì?

Tách volume log giúp root còn chỗ, nhưng ứng dụng có thể:

- Tiếp tục phục vụ nhưng mất log.
- Giảm chức năng hoặc chặn thao tác cần audit.
- Dừng theo chính sách khi không ghi được log bắt buộc.
- Chuyển sang kênh dự phòng có giới hạn.

Không có một hành vi đúng cho mọi dịch vụ. Phải thống nhất yêu cầu rồi thử trong staging bằng một nguồn riêng có thể tạo lại; không cố làm đầy volume production để kiểm chứng.

## 10. Dịch vụ phải phụ thuộc đúng vào nguồn dữ liệu

### 10.1. Thư mục tồn tại không có nghĩa mount đúng

Nếu /var/lib/lessonapp là mountpoint nhưng mount không có mặt, thư mục nền vẫn có thể tồn tại trên root. Ứng dụng có quyền ghi có thể tạo một cây state mới ở đó, dẫn tới hai bộ dữ liệu hoặc làm đầy root.

Tương tự, service có thể phục vụ một share trống khi mount sai/thiếu. Đây là lỗi thiết kế cần xử lý từ dependency và kiểm chứng source.

Policy boot có thể cho máy vẫn lên để quản trị, đồng thời chặn ứng dụng cần dữ liệu. “Máy boot được” không đồng nghĩa service được phép chạy với thư mục nền.

### 10.2. Dependency mount trong systemd

Mẫu phần cấu hình để phân tích, chưa phải một service hoàn chỉnh:

```ini
[Unit]
RequiresMountsFor=/var/lib/lessonapp /var/log/lessonapp /srv/lessonshare
```

RequiresMountsFor tạo yêu cầu/thứ tự với các mount cần để truy cập đường dẫn. Nó không tự xác nhận một UUID bạn dự kiến nếu cấu hình mount chưa đúng hoặc đường dẫn chỉ nằm trong root. Cần có mount unit/fstab đúng và phép đối chiếu source thực tế. Xem [systemd.unit 255](https://www.freedesktop.org/software/systemd/man/255/systemd.unit.html).

Nếu cần ngừng dịch vụ khi nguồn biến mất sau start, phải thiết kế thêm coupling và hành vi lỗi phù hợp, không chỉ kiểm tra lúc bắt đầu. Ứng dụng vẫn cần xử lý I/O error.

### 10.3. Các thư mục do service manager quản lý

Một mẫu [Service] riêng để đọc ý nghĩa:

```ini
[Service]
User=lessonapp
Group=lessonapp

StateDirectory=lessonapp
StateDirectoryMode=0700

CacheDirectory=lessonapp
CacheDirectoryMode=0700

LogsDirectory=lessonapp
LogsDirectoryMode=0750

RuntimeDirectory=lessonapp
RuntimeDirectoryMode=0750
```

Trong system service với môi trường phù hợp, các lựa chọn này liên hệ tới /var/lib, /var/cache, /var/log và /run tương ứng, đồng thời có cơ chế tạo/quản lý directory, ownership và dependency. Chúng không phân vùng, tạo LV hoặc cấp quota.

Nếu đã có dữ liệu/ownership khác, cần hiểu hành vi trước khi thêm lựa chọn vào service; không coi đây là một thay đổi chỉ trang trí. Những cơ chế như DynamicUser, RootDirectory, sandbox hoặc namespace còn có điều kiện riêng. Xem [systemd.exec 255](https://www.freedesktop.org/software/systemd/man/255/systemd.exec.html).

Mẫu không có ExecStart, tài khoản thực hay cấu hình ứng dụng nên không được triển khai nguyên văn. Ứng dụng cũng phải được cấu hình dùng đúng đường dẫn đã chọn.

### 10.4. Quyền filesystem chưa phải toàn bộ quyền truy cập

Một service có thể bị hạn chế bởi ProtectSystem, ReadWritePaths, AppArmor, namespace hoặc root filesystem riêng. Chuyển dữ liệu sang /srv mới có thể cần điều chỉnh chính sách đúng phạm vi.

Không tắt toàn bộ sandbox hoặc AppArmor để làm đường dẫn mới hoạt động. Đọc denial và cấu hình thực, rồi đánh giá phần quyền cần mở. Phép thử bằng root không chứng minh service với danh tính/hạn chế thật truy cập được.

## 11. Quota, cảnh báo và thời gian phản ứng

### 11.1. Quota có thể bảo vệ nhóm dữ liệu nào?

Quota theo user/group/project có thể giới hạn số block/inode được tính theo cơ chế cụ thể của filesystem. Cần xác định nó phù hợp với workload:

- Nhiều người dùng chung một service account có thể không được tách theo ý muốn bởi user quota.
- Project quota cần đúng cách gán phạm vi/kế thừa và feature.
- Di chuyển dữ liệu, hard link hoặc workflow tạo tệp phải được kiểm chứng.
- Soft/hard limit và grace period có ý nghĩa riêng.
- Một quota chưa bật accounting/enforcement không tạo ranh giới thật.

Nếu dùng LV/filesystem riêng, vẫn có thể cần quota trong share để một người không dùng hết phần dành cho cả nhóm. Ngược lại, quota trên một filesystem chung không tạo thiết bị lỗi độc lập.

### 11.2. Ngưỡng cảnh báo cần gắn với tốc độ tăng

Không dùng duy nhất “80% là cảnh báo” cho mọi volume. Cần biết số byte còn trống và thời gian đến khi đầy.

Ví dụ riêng: một volume log 24 GiB hiện dùng 18 GiB, còn khoảng 6 GiB theo mô hình đơn giản. Nếu nó tăng ròng 3 GiB/ngày thì khoảng thời gian dự kiến còn là:

```text
6 / 3 = 2 ngày
```

Đây là ước tính theo tốc độ không đổi, chưa tính overhead, retention hoặc burst. Nếu đội vận hành cần 3 ngày để can thiệp, ngưỡng hiện tại đã quá muộn dù phần trăm mới là 75%.

Theo dõi cả dung lượng, inode và xu hướng. Với Btrfs/thin pool còn cần chỉ số phân bổ/metadata phù hợp; df của guest không đủ mô tả toàn storage.

### 11.3. Dự trữ cần có chủ sở hữu và bước dùng

Phần VG free 32 GiB trong tình huống không tự giải quyết volume đầy. Cần cảnh báo, người chịu trách nhiệm và quy trình cấp thêm rồi grow filesystem theo khả năng.

Không dùng việc “VG còn chỗ” để trì hoãn xử lý log tăng vô hạn. Cấp thêm chỉ kéo dài thời gian; vẫn cần sửa nguyên nhân hoặc policy retention.

Mỗi ranh giới nên có một hành động rõ: cảnh báo ai, giảm tải gì, dọn bằng cơ chế nào, khi nào chặn ghi, khi nào chuyển sang phục hồi.

## 12. Khảo sát máy Ubuntu bằng lệnh chỉ đọc

Mục tiêu là thu dữ kiện phục vụ thiết kế, không tạo ngay bố trí của tình huống.

### 12.1. Đọc bản đồ mount và dung lượng

```bash
cat /etc/os-release
lsblk -o NAME,PATH,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS
findmnt -o SOURCE,TARGET,FSTYPE,OPTIONS
df -hT
df -i
```

Ghi root, các volume dữ liệu, kiểu filesystem và nơi còn dung lượng/inode. Df báo filesystem chứa đường dẫn hoặc các nguồn đang mount, không là bảng cấp phát toàn VG. Xem [df](https://man7.org/linux/man-pages/man1/df.1.html).

Nếu có LVM và công cụ đã cài, đọc thêm:

```bash
command -v vgs lvs
sudo vgs -o vg_name,vg_size,vg_free
sudo lvs -o vg_name,lv_name,lv_size,segtype
```

Chỉ dùng trên môi trường LVM phù hợp. Không có LVM không làm bài thiết kế thất bại; ghi đúng giới hạn.

Thin volume cần thêm thông tin pool/accounting riêng trước khi tính dung lượng thật. Không cộng kích thước logic mọi thin LV rồi coi đó là dung lượng vật lý đã có.

### 12.2. Đường dẫn nào cùng nguồn?

Bắt đầu với các thư mục có sẵn:

```bash
findmnt --target /var/log -o SOURCE,TARGET,FSTYPE,OPTIONS
findmnt --mountpoint /var/log -o SOURCE,TARGET,FSTYPE,OPTIONS
findmnt --target /var/lib -o SOURCE,TARGET,FSTYPE,OPTIONS
findmnt --target /srv -o SOURCE,TARGET,FSTYPE,OPTIONS
```

--target trả filesystem chứa đường dẫn; --mountpoint hỏi chính đường đó có phải mountpoint không. Nếu /srv không tồn tại, ghi nhận thay vì tạo nó chỉ để đủ bảng.

Một đường dẫn có thể là symlink hoặc bind mount. Cần biết ứng dụng và công cụ backup nhìn thấy đường nào, không chỉ đọc tên từ sơ đồ.

### 12.3. Đo phân bố dữ liệu trong phạm vi nhỏ

```bash
sudo du -x -h --max-depth=1 /var
sudo du -x -h --max-depth=1 /var/log
```

Du tạo I/O đọc, có thể mất thời gian trên cây lớn; chọn phạm vi và thời điểm phù hợp. -x tránh đi sang filesystem khác. Vì vậy một volume state/log mount riêng có thể không được cộng vào kết quả từ cây cha; phải đo chính target riêng khi cần.

Du và df không nhất thiết bằng nhau do đối tượng còn mở sau xóa, metadata, snapshot, shared extent và cách tính. Đừng xóa dữ liệu để làm hai số bằng nhau. Các lựa chọn phân bố theo cây và ranh giới filesystem được mô tả trong [du](https://man7.org/linux/man-pages/man1/du.1.html).

Ghi số tệp/inode nếu workload có nhiều đối tượng nhỏ. Một share ảnh thumbnail có thể chạm giới hạn khác với kho video cùng tổng byte.

### 12.4. Đọc quyền trên đúng cây cần dùng

Chọn một thư mục hiện có mà bạn được phép khảo sát:

```bash
layout_target='<THU_MUC_HIEN_CO_CAN_KHAO_SAT>'
stat --format='%A %a %U:%G %n' "$layout_target"
namei -l "$layout_target"
getfacl -p "$layout_target"
```

Thay placeholder trước khi chạy. Các truy vấn giúp đọc mode, chủ sở hữu, thư mục cha và ACL nếu công cụ/nguồn hỗ trợ. Không dùng getfacl đệ quy trên toàn hệ thống chỉ để thu một mẫu.

Ghi rõ ai là người tạo tệp, chế độ ứng dụng yêu cầu và danh tính khi truy cập qua mạng. Quyền hiển thị từ filesystem chưa tự mô tả toàn bộ ACL của share SMB/NFS hoặc sandbox của service.

### 12.5. Khảo sát kênh log

```bash
journalctl --disk-usage
systemctl cat logrotate.timer
systemctl status logrotate.timer --no-pager
```

Không phải máy nào cũng dùng cùng timer. Nếu unit không tồn tại, ghi nhận và tìm cơ chế scheduling theo môi trường được phép khảo sát.

Có thể kiểm tra cách logrotate phân tích cấu hình hiện tại bằng debug:

```bash
sudo logrotate --debug /etc/logrotate.conf
```

Debug không xoay log và không cập nhật state file của logrotate theo chế độ này. Nó cũng chưa chứng minh ứng dụng reopen log đúng trong một lần rotate thật. Đọc cảnh báo; không đổi thành --force để “kiểm tra mạnh hơn” trên máy đang vận hành.

Journalctl --disk-usage không tự phân chia ngân sách chính xác cho riêng lessonapp. Muốn đo kênh cụ thể phải biết log namespace, file/kênh và phạm vi thật. Không công bố nội dung log/cấu hình chứa bí mật trong báo cáo thiết kế.

### 12.6. Khảo sát service thật nếu có

Sau khi xác định một unit được phép đọc:

```bash
app_unit='<TEN_SERVICE_THAT_DA_XAC_NHAN>'
systemctl cat "$app_unit"
systemctl show "$app_unit"   -p User -p Group -p StateDirectory -p CacheDirectory   -p LogsDirectory -p RuntimeDirectory   -p ProtectSystem -p ReadWritePaths
```

Không nhập lessonapp.service nếu nó chỉ là tên trong đề. Cấu hình unit có thể chứa thông tin riêng; chỉ đưa các thuộc tính cần thiết đã xử lý phù hợp vào báo cáo.

Đối chiếu đường ứng dụng thực sự dùng với sơ đồ dự kiến. Không kết luận chỉ từ WorkingDirectory rằng tất cả state nằm ở đó.

## 13. Backup và restore theo nhóm dữ liệu

### 13.1. Không backup mọi thứ theo cùng một cách

| Nhóm | Câu hỏi phục hồi cần trả lời |
|---|---|
| Binary | Lấy lại đúng phiên bản từ đâu, có artifact độc lập không? |
| Cấu hình/bí mật | Khôi phục tham số và quyền thế nào, ai được mở bản backup? |
| Database/state | Dùng backup API/dump/quiesce nào để có trạng thái nhất quán? |
| Nội dung chung | Khôi phục tệp, quyền, ACL và phiên bản người dùng cần thế nào? |
| Log | Giữ khoảng thời gian nào, tìm kiếm/đối chiếu ở đâu khi máy mất? |
| Cache/runtime | Có thể bỏ để tạo lại không, mất bao lâu và cần nguồn bên ngoài nào? |

Một bản chép file database đang thay đổi không tự là backup nhất quán. Cần hợp đồng ứng dụng, trình tự dừng/flush hoặc công cụ backup đúng loại.

Backup state và nội dung chung ở hai thời điểm khác nhau có thể tạo tham chiếu không khớp. Nếu chúng liên quan nghiệp vụ, cần một điểm nhất quán hoặc thủ tục khôi phục phối hợp.

### 13.2. Quyền là dữ liệu phải khôi phục

Nội dung byte đúng chưa đủ nếu restore làm mọi tệp thành root:root, mất ACL hoặc executable bit. Backup phải giữ các thuộc tính ứng dụng/nhóm thực sự cần, và nơi đích phải hỗ trợ.

Ví dụ rsync -a không bao gồm mọi loại metadata mở rộng: hard link, ACL và xattr có lựa chọn riêng. Không suy “archive mode” là một cam kết giữ mọi thứ; phải đọc công cụ và thử restore. Xem [rsync](https://man7.org/linux/man-pages/man1/rsync.1.html).

Numeric UID/GID cũng phải được ánh xạ đúng trên máy khôi phục. Giữ nguyên số không tự đúng nếu danh tính trên máy mới khác; đổi theo tên cũng cần chính sách nhất quán.

### 13.3. Mục tiêu phục hồi phải đo được

Ghi:

- **RPO:** có thể chấp nhận mất dữ liệu mới tối đa bao lâu.
- **RTO:** cần khôi phục dịch vụ trong bao lâu.
- Phạm vi sự cố: xóa nhầm tệp, volume lỗi, mất máy hay bị chiếm quyền.
- Nơi giữ khóa/bí mật và cách truy cập khi máy nguồn không còn.
- Tần suất restore thử và bằng chứng đạt.

Một bản backup trên cùng SSD với các LV của đề không đáp ứng sự cố mất SSD đó. Snapshot cục bộ có thể hỗ trợ phục hồi nhanh nhưng không thay bản độc lập theo phạm vi sự cố.

Giữ backup cần quyền riêng với service ghi dữ liệu; nếu ứng dụng có thể xóa cả lịch sử backup, một lỗi hoặc sự cố bảo mật có thể ảnh hưởng cả nguồn lẫn đường phục hồi.

## 14. Di chuyển dữ liệu đang có: làm thành một thay đổi riêng

Bố trí mới trên giấy không cho phép chạy ngay mv hoặc mount đè lên thư mục cũ.

### 14.1. Trình tự có thể kiểm chứng

1. Kiểm kê đường dẫn, mount, quyền, cấu hình service và phụ thuộc hiện tại.
2. Tạo backup độc lập, thử restore phần đại diện và giữ mốc cấu hình.
3. Chuẩn bị nguồn đích, filesystem và mount tạm theo kế hoạch riêng.
4. Chép ban đầu bằng công cụ giữ đúng thuộc tính; nguồn đang thay đổi chưa được coi là bản cuối.
5. Đến cửa sổ chuyển, dừng/đồng bộ ứng dụng theo phương thức đảm bảo nhất quán.
6. Chép phần chênh cuối nếu cách này phù hợp dữ liệu và công cụ.
7. Kiểm chứng số liệu, nội dung, quyền, liên kết và source đích.
8. Cập nhật mount/cấu hình/dependency có phạm vi, nạp lại theo cơ chế tương ứng.
9. Chạy nghiệm thu bằng danh tính service và người dùng thật.
10. Giữ nguồn cũ theo thời gian rollback; chỉ dọn khi đã đạt điều kiện.

Database không được xử lý như một cây tài liệu tĩnh nếu nó cần cơ chế backup/restore riêng. Dịch vụ container cũng phải được kiểm tra volume mapping của nó; sửa một thư mục trên host có thể chưa đổi nơi ứng dụng nhìn thấy.

### 14.2. Mount có thể che nội dung cũ

Mount filesystem mới lên /var/lib/lessonapp có thể làm nội dung nền không còn nhìn thấy qua đường dẫn đó. Điều này không chứng minh dữ liệu cũ đã được chép hoặc xóa.

Nếu sau đó mount biến mất, dữ liệu nền lại xuất hiện, có thể bị hiểu nhầm là “mất dữ liệu mới” hoặc “rollback tự xảy ra”. Vì vậy cần ghi rõ dữ liệu ở source nào và trạng thái mount tại từng mốc.

Không kiểm tra bằng tên thư mục duy nhất. Đối chiếu findmnt, UUID và dữ liệu đại diện.

### 14.3. Rollback cần tính các lần ghi mới

Nếu service đã ghi vào đích mới sau cutover, quay về nguồn cũ có thể mất hoặc phân kỳ dữ liệu. Một symlink quay lại không giải quyết đồng bộ nghiệp vụ.

Kế hoạch phải có điểm dừng, điều kiện rollback, người quyết định và cách xử lý lần ghi mới. Nếu dữ liệu không thể đảo schema, rollback binary cũng cần phương án tương ứng.

Không xóa nguồn cũ ngay sau một lần start thành công. Bằng chứng đạt phải gồm dữ liệu, quyền, mount, logging và chức năng phục hồi cần thiết.

## 15. Nghiệm thu thiết kế trong môi trường thử

Không làm đầy, tháo mount hoặc thay quyền trên production để chạy các phép dưới đây. Đây là kế hoạch nghiệm thu trên staging/VM riêng có thể tạo lại, sau khi nguồn/dữ liệu đã được bảo vệ.

| Phép thử | Kết quả cần quan sát |
|---|---|
| Service khởi động với các mount đúng | Đọc source/UUID và state đúng, không tạo dữ liệu nền ngoài dự kiến. |
| Thiếu mount state trong VM thử | Service không chạy với một cây state mới trên root. |
| Thiếu mount share | Hành vi đúng chính sách: chặn tính năng/service hoặc báo lỗi rõ, không giả thành dữ liệu trống hợp lệ. |
| Log đến giới hạn trong nguồn thử | Root vẫn có ngân sách; ứng dụng xử lý theo chính sách đã thống nhất. |
| Editor tạo/copy tệp bằng công cụ thật | Nhóm kế thừa, quyền hiệu lực và workflow cộng tác đúng. |
| Reader truy cập | Đọc/list/traverse phần được phép, không sửa/tạo/xóa ngoài quyền. |
| Service truy cập share | Đọc được phần cần, không ghi nội dung nhóm. |
| Rotate thật trong staging | Tệp mới có quyền đúng; ứng dụng chuyển đúng file; bản ghi tiếp tục xuất hiện. |
| Restart/reboot môi trường thử | Runtime được tạo lại, state giữ nguyên, dependency đúng. |
| Restore tệp và state đại diện | Nội dung, quyền và chức năng nghiệp vụ khớp mục tiêu. |
| Đợt import/export lớn | Không vượt ngân sách, không đẩy file tạm vào volume sai. |

Phép test -w có thể hữu ích để đọc một phần quyền nhưng chưa thay thao tác thật của ứng dụng, ACL mạng hoặc sandbox. Cần kiểm tra cả trường hợp được phép và bị từ chối.

Báo cáo “service start được bằng root” không thay cho chạy bằng tài khoản service. Tương tự, một user nằm trong cả nhóm editor và reader không đại diện cho reader thuần trong phép kiểm quyền.

## 16. Những lỗi bố trí thường gặp

| Lựa chọn thiếu điều kiện | Hậu quả có thể xảy ra | Cách thiết kế lại |
|---|---|---|
| Log, cache và state cùng root, không giới hạn | Một nguồn tăng làm cả máy hết chỗ. | Giới hạn/retention, cảnh báo hoặc ranh giới dung lượng phù hợp. |
| Tách từng thư mục thành filesystem quá nhỏ | Còn chỗ ở nơi khác nhưng nguồn cần dùng vẫn đầy. | Dự báo theo workload, giữ dự trữ và giảm số ranh giới không cần. |
| Chương trình được service ghi vào | Lỗi ứng dụng có thể sửa binary/release. | Tách quyền triển khai khỏi quyền chạy, giữ state ở vùng riêng. |
| State nằm trong release cũ | Dọn bản phát hành làm mất dữ liệu. | Tách state bền và xác định quy trình upgrade/rollback. |
| Share mở ghi cho mọi user | Sai phạm vi truy cập và xóa dữ liệu của người khác. | Ma trận vai trò, group/ACL và test theo danh tính. |
| Chỉ setgid, không test mode tạo | File mới có thể không sửa được theo nhóm. | Kiểm tra umask/default ACL và hành vi ứng dụng. |
| Dùng default ACL như sửa toàn cây | Đối tượng cũ không tự có quyền mong muốn. | Đánh giá migration quyền riêng, không chỉnh đệ quy theo phỏng đoán. |
| Mount vắng nhưng thư mục còn writable | Service ghi vào root hoặc cây dữ liệu khác. | Dependency và kiểm chứng đúng source trước phục vụ. |
| Rotation không có reopen phù hợp | Tiến trình tiếp tục ghi file cũ. | Dùng cơ chế của ứng dụng và thử trong staging. |
| Log nén được nên dự toán rất ít | Burst hoặc nội dung khó nén làm đầy nguồn. | Dựa số đo/giả định bảo thủ và có phần dự trữ. |
| Backup cùng ổ được coi độc lập | Mất ổ làm mất cả nguồn và backup. | Tách phạm vi lỗi và thử khôi phục. |
| Nhiều LV cùng SSD được coi tách hiệu năng | Workload vẫn cạnh tranh I/O và cùng lỗi thiết bị. | Đo, kiểm soát tải và chọn hạ tầng theo yêu cầu thực. |

Không cần giải quyết mọi hàng bằng tạo thêm partition. Một phương án đủ dùng, được giới hạn và có người vận hành thường tốt hơn một sơ đồ phức tạp chưa được kiểm thử.

## 17. Hồ sơ thiết kế để người khác có thể triển khai

```text
Bối cảnh:
- Dịch vụ/người dùng và môi trường:
- Phạm vi được thiết kế, phần nằm ngoài:
- Dữ liệu bền, log, cache, runtime, share:
- Dữ kiện/giả định và khoảng thời gian dự báo:

Bố trí:
- Đường dẫn logic:
- Filesystem/LV/source tương ứng:
- Dung lượng cấp, headroom và phần chưa cấp:
- Lý do tách hoặc dùng chung:
- Tăng trưởng và cách mở rộng:

Quyền:
- Tài khoản service/nhóm theo vai trò:
- Owner/group/mode/ACL dự kiến:
- Ai được tạo, sửa, xóa:
- Danh tính qua mạng/sandbox liên quan:

Vận hành:
- Mount/dependency và hành vi khi thiếu nguồn:
- Log channel, rotate/reopen/retention:
- Quota/cảnh báo và người phản hồi:
- Cache/tmp cleanup và peak workspace:

Phục hồi:
- Backup, RPO/RTO:
- Metadata cần giữ:
- Phạm vi độc lập và khóa/bí mật:
- Restore/cutover/rollback:

Nghiệm thu:
- Các phép thử được phép/bị từ chối:
- Đầy nguồn, thiếu mount, reboot staging:
- Kết quả, giới hạn và điều chưa thử:
```

Hồ sơ cần nêu rõ đây là phương án dự kiến hay bố trí đã triển khai. Một bảng đã tính đúng dung lượng chưa chứng minh quyền/mount thực tế đã có trên máy.

## 18. Bài tập tự thực hiện

Dùng dữ kiện tình huống ở phần 5, không lấy dung lượng của máy cá nhân để thay khi chưa được yêu cầu.

1. Tính dung lượng state có headroom trước khi làm tròn. Vì sao 6 GiB tạm phải được tính trước khi nhân 1,25 theo quy ước của đề?
2. Tính nhu cầu log và share có headroom. Bảy ngày log đã xoay trong đề có bao gồm active log không?
3. Với phương án root 32, state 64, log 24 và share 48 GiB, VG còn bao nhiêu GiB chưa cấp? Đây có phải phần trống tự động dùng được trong mọi filesystem không?
4. Nếu log và state chỉ là hai thư mục trong cùng root, điều gì xảy ra khi log dùng hết phần dung lượng chung? Đổi tên thư mục có ngăn được không?
5. Bạn dùng bốn LV trên cùng SSD. Có thể cam kết lỗi SSD và tải I/O đã được tách độc lập chưa?
6. Tại sao tài khoản lessonapp không nên có quyền ghi vào release, dù nó cần đọc/chạy chương trình?
7. Thư mục share mode 2770 nhưng một chương trình tạo file 0600. Setgid đã đủ cho editor khác sửa file chưa? Cần kiểm chứng điều gì?
8. Reader có quyền r trên file nhưng không có x ở một thư mục cha. Có thể đọc file qua đường dẫn đó không? Vì sao?
9. Service vẫn start khi mount state thiếu và tạo dữ liệu trong thư mục nền. Nêu hai lớp thiết kế/kiểm tra cần bổ sung.
10. Logrotate đổi tên tệp active nhưng service giữ file descriptor cũ. Vì sao log mới có thể không tăng? Copytruncate có phải lựa chọn không rủi ro không?
11. Volume log 24 GiB đang dùng 18 GiB, tăng ròng 3 GiB/ngày. Theo mô hình đơn giản còn bao lâu đến đầy? Nếu cần 3 ngày để phản hồi thì chính sách cảnh báo hiện tại có đủ sớm không?
12. Một bản chép database đang chạy và một snapshot share được tạo ở thời điểm khác nhau có chắc là bộ restore nhất quán không?
13. Sau cutover, đích mới đã có giao dịch. Vì sao rollback bằng cách trỏ lại nguồn cũ có thể sai?
14. Hãy đề xuất một biến thể đơn giản hơn cho VM học tập ít dữ liệu và nêu điều kiện khiến bạn cần tách filesystem riêng sau này.

## 19. Gợi ý tự đối chiếu

1. 24 + 1,5 × 12 + 6 = 48 GiB ở đỉnh; 48 × 1,25 = 60 GiB trước làm tròn. Đề quy ước headroom tính trên cả workload đỉnh, nên phần tạm phải có mặt trước phép nhân.
2. Log: (7 × 1,2 + 2 + 3) × 1,25 = 16,75 GiB. Share: (16 + 12 + 8) × 1,25 = 45 GiB. Theo dữ kiện, bảy ngày đã xoay tách khỏi active log; không bỏ 2 GiB active.
3. Đã cấp 168 GiB, còn 32 GiB. Đó là VG free ở lớp volume; cần thao tác mở rộng LV/filesystem phù hợp mới đưa vào nguồn cần dùng.
4. Log có thể làm filesystem chung hết chỗ, ảnh hưởng state và hệ điều hành. Tách tên không tách dung lượng; cần giới hạn/retention, quota hoặc ranh giới filesystem theo yêu cầu.
5. Chưa. Các LV vẫn có thể cùng lỗi SSD/controller và cạnh tranh I/O. Ranh giới dung lượng khác với phạm vi lỗi và hiệu năng.
6. Quyền chạy không đòi quyền sửa chương trình. Tách quyền giúp lỗi ứng dụng không sửa release và giúp triển khai/rollback rõ nguồn chương trình với state.
7. Chưa. Group inheritance không tự cấp group write. Cần thử mode tạo, umask/default ACL, mask hiệu lực và các cách copy/upload thực của workflow.
8. Thường không đi tới file được theo quyền đó vì cần traverse thư mục cha. Phải kiểm tra toàn đường dẫn và các cơ chế quyền khác liên quan.
9. Cần dependency/chính sách không chạy khi nguồn bắt buộc vắng, đồng thời kiểm chứng mount/source/UUID đúng; thư mục tồn tại hoặc RequiresMountsFor với cấu hình chưa đúng chưa đủ chứng minh đúng dữ liệu.
10. File descriptor vẫn trỏ inode cũ. Cần reopen theo cơ chế ứng dụng; copytruncate có cửa sổ có thể mất bản ghi, không là đáp án mặc định không rủi ro.
11. Còn 6/3 = 2 ngày theo giả định tốc độ không đổi. Nếu cần 3 ngày, cảnh báo ở mốc này đã muộn; nên kết hợp thời gian đến đầy với byte/inode và burst.
12. Không chắc. Database cần cơ chế backup nhất quán và dữ liệu liên quan phải được đồng bộ theo một phương án phục hồi; hai bản sao ở thời điểm khác có thể có tham chiếu không khớp.
13. Nguồn cũ chưa chứa giao dịch mới, có thể gây mất hoặc phân kỳ dữ liệu. Cần điểm dừng, đồng bộ/restore tương thích và tiêu chí rollback rõ.
14. Có thể dùng một filesystem với đường dẫn tách rõ, tài khoản service riêng, log/cache bounded và backup phù hợp. Cần đánh giá tách thêm khi tăng trưởng/tác động khi đầy, nhiều người ghi, yêu cầu mount policy hoặc bảo trì vượt mức kiểm soát của bố trí chung.

## 20. Tiêu chí hoàn thành

Bạn hoàn thành bài khi có thể:

- Phân loại dữ liệu và chọn đường dẫn phù hợp vòng đời.
- Phân biệt ranh giới thư mục, quota, filesystem, LV và thiết bị.
- Tính dung lượng có giả định rõ, không đếm đôi và không bỏ peak workspace.
- Thiết kế quyền theo vai trò, gồm quyền xóa, ACL và hành vi file mới.
- Giới hạn log theo cả thời gian/dung lượng và kiểm chứng cơ chế reopen.
- Chặn ứng dụng dùng dữ liệu nền khi nguồn bắt buộc vắng.
- Có cảnh báo, người xử lý và đường mở rộng/khôi phục.
- Lập nghiệm thu bằng danh tính và workflow thật trong môi trường thử.
- Ghi rõ phần nào là đề xuất, phần nào đã quan sát và phần nào chưa triển khai.

Một bố trí tốt không chỉ có cây thư mục gọn. Nó cho thấy dữ liệu được giữ ở đâu, giới hạn nào có hiệu lực và hệ thống sẽ làm gì khi một giả định không còn đúng.
