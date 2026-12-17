# Giải quyết phụ thuộc hỏng, gói cấu hình dở và lỗi khóa APT

Một lần cài package có thể dừng ở bước tải, giải nén, cấu hình hoặc xử lý trigger. Một lệnh APT khác cũng có thể chưa bắt đầu vì package manager đang bận. Những hiện tượng này thường xuất hiện cùng nhau nhưng không có cùng nguyên nhân.

Một quy trình phục hồi cần trả lời ba câu hỏi:

```text
Hiện có ai đang thay đổi package database không?
                         |
Package nào đang ở trạng thái chưa hoàn tất và vì sao?
                         |
Kế hoạch nào khôi phục tính nhất quán mà giữ đúng chức năng cần có?
```

Bài học dùng Ubuntu với APT và dpkg. Những package có tiền tố lab-, PID và log trong tình huống là dữ liệu giả định. Các lệnh phục hồi thật được giải thích theo điều kiện áp dụng; phần thực hành không cố làm hỏng package database, không ngắt một giao dịch APT đang chạy và không cài/gỡ package.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt lock contention, lỗi quyền, phụ thuộc chưa thỏa và gói cấu hình chưa xong.
- Xác định tiến trình hoặc tác vụ tự động liên quan trước khi phát lệnh phục hồi.
- Giải thích vì sao không xóa lock file để lấy quyền chạy đồng thời.
- Đọc trạng thái dpkg, audit và log theo đúng thời điểm.
- Phân biệt chức năng của dpkg --configure --pending với APT --fix-broken.
- Xem kế hoạch mô phỏng, nhận ra removal ngoài ý định và giới hạn của mô phỏng.
- Điều tra lỗi maintainer script thay vì che lỗi bằng cách sửa database.
- Khôi phục có kiểm chứng ở cấp package và chức năng ứng dụng.

## 1. Phân loại thông báo trước khi chọn lệnh

| Thông báo hoặc dấu hiệu | Nhóm vấn đề | Câu hỏi cần trả lời |
|---|---|---|
| Could not get lock; đang có PID giữ | Giao dịch khác đang dùng vùng quản lý | Đó là tác vụ nào, có tiến độ không? |
| Permission denied khi mở lock/database | Quyền hoặc môi trường truy cập | Có đang thực hiện thao tác quản trị bằng danh tính phù hợp không? |
| dpkg was interrupted | Có công việc dpkg chưa hoàn tất | Trạng thái nào còn pending, điều kiện thực thi đã sẵn sàng chưa? |
| Unmet dependencies | Các ràng buộc package chưa được thỏa | Version/architecture/policy nào gây xung đột? |
| post-installation script returned error | Bước cấu hình package trả lỗi | Lỗi cụ thể phía trên là gì? |
| No space left on device | Thiếu block, inode hoặc tài nguyên liên quan | Filesystem nào thiếu và đang làm bước gì? |
| Read-only file system hoặc I/O error | Lỗi tầng lưu trữ/quyền mount | Có thể tiếp tục ghi an toàn không? |
| Sub-process /usr/bin/dpkg returned an error code | Thông báo tổng kết từ frontend | Dpkg hoặc script đã báo lỗi nào trước đó? |

Đừng lấy câu cuối cùng của toàn giao dịch làm nguyên nhân duy nhất. Nó thường chỉ báo một subprocess đã không hoàn tất.

### Không có một chuỗi lệnh đúng cho mọi lỗi

Một chuỗi cố định như “update, configure, fix-broken, autoremove” có thể:

- Đụng lock của công việc đang chạy.
- Chạy lại cùng script lỗi mà chưa sửa điều kiện.
- Thay candidate khi nguồn/policy thay đổi.
- Gỡ package mà bạn còn cần.
- Tạo thêm log khiến lỗi đầu tiên khó thấy hơn.

Thay vào đó, phân loại rồi chọn bước giải quyết đúng điều kiện hiện tại.

### Phục hồi package có thể làm thay đổi dịch vụ

Những bước configure/install có thể chạy maintainer scripts, xử lý trigger, xây dữ liệu hệ thống hoặc khởi động lại dịch vụ theo package và cấu hình máy.

Đó không phải truy vấn chỉ đọc. Trên máy chủ, cần hiểu chức năng bị tác động và chọn thời điểm vận hành phù hợp.

Việc một lệnh mang chữ fix không làm nó thành một phép kiểm tra không có tác dụng phụ.

## 2. APT và dpkg đảm nhiệm phần nào?

Mô hình giản lược:

```text
Yêu cầu cài/nâng/gỡ
       |
APT xét policy và dependency, chuẩn bị package
       |
dpkg thực hiện unpack/configure/remove theo những bước liên quan
       |
Maintainer scripts và triggers thực hiện phần việc của package
       |
Kết quả package cùng trạng thái ứng dụng cần được kiểm tra
```

### Các trạng thái trung gian là dữ kiện

| Trạng thái dpkg | Cách hiểu |
|---|---|
| installed | Package đã được unpack và configure theo trạng thái dpkg |
| unpacked | File package đã được giải nén nhưng chưa hoàn tất configure |
| half-configured | Bước configure đã bắt đầu nhưng chưa hoàn tất |
| half-installed | Quá trình cài chưa hoàn tất theo trạng thái được ghi |
| triggers-awaited | Đang chờ trigger do package khác xử lý |
| triggers-pending | Có trigger chờ được xử lý |
| config-files | Package đã được gỡ ở mức tương ứng, còn cấu hình/dữ liệu quản lý liên quan |

Trạng thái trung gian trong lúc một giao dịch còn hoạt động chưa tự là lỗi cần một frontend khác sửa. Hãy đợi giao dịch đạt trạng thái kết thúc trước khi đánh giá phục hồi.

Sau một sự cố, các trạng thái này giúp xác định công việc còn lại. Các định nghĩa và thao tác pending được mô tả trong [dpkg(1)](https://manpages.debian.org/trixie/dpkg/dpkg.1.en.html).

### Dependency hỏng khác file chương trình bị hỏng

Một package phụ thuộc lab-core >= 2.0 nhưng máy chỉ có 1.9 là lỗi ràng buộc package. Một binary bị thay nội dung hoặc không chạy vì dữ liệu cấu hình sai là câu hỏi khác.

APT --fix-broken tập trung vào tính thỏa của quan hệ package và công việc package liên quan. Nó không tự sửa mọi file ứng dụng, lỗi mạng, dữ liệu người dùng hoặc script có bug.

### Installed cũng chưa chứng minh ứng dụng khỏe

Package database nhất quán là một mốc cần có. Sau đó vẫn cần kiểm tra dịch vụ, phiên bản được sử dụng, endpoint hoặc công việc ứng dụng.

Không dừng ở kết luận “dpkg không báo gì nên mọi dữ liệu đều đúng”.

## 3. Hiểu lỗi khóa APT trước khi đụng package state

Package manager dùng lock để phối hợp, ngăn những thao tác không tương thích cùng sửa dữ liệu.

Những đường dẫn thông dụng:

| Đường dẫn | Vùng công việc liên quan |
|---|---|
| /var/lib/dpkg/lock-frontend | Phối hợp frontend dùng dpkg |
| /var/lib/dpkg/lock | Khóa vùng quản trị dpkg |
| /var/lib/apt/lists/lock | Công việc trên chỉ mục APT |
| /var/cache/apt/archives/lock | Vùng package archive cache |

Đọc đúng đường dẫn được thông báo. Một lock ở vùng lists không tự nói dpkg đang cấu hình package; ngược lại, lỗi khóa dpkg có thể liên quan một giao dịch cài thật.

### File còn đó không nghĩa lock đang bị giữ

Khóa là trạng thái do tiến trình và nhân phối hợp trên đối tượng file, không đơn giản là “có tên lock trên đĩa”.

Khi tiến trình giữ khóa kết thúc, khóa tương ứng được giải phóng theo cơ chế hệ thống. File có thể vẫn tồn tại bình thường.

Không xóa /var/lib/dpkg/lock hoặc lock-frontend để sửa contention, kể cả khi không còn thấy một process trong lần đọc vừa rồi. Xóa tên không thực hiện quy trình kết thúc của process và có thể phá phối hợp giữa các tác vụ.

Dpkg team giải thích rõ cơ chế này trong [Dpkg FAQ — lock handling](https://wiki.debian.org/Teams/Dpkg/FAQ).

### Lock contention không đồng nghĩa treo

Một công việc có thể đang:

- Tải package qua đường truyền chậm.
- Chạy script cấu hình.
- Chờ một prompt ở terminal hoặc giao diện phần mềm.
- Xử lý initramfs, boot data hoặc trigger khác.
- Hoạt động bình thường ở một bước ít đầu ra.
- Thật sự mắc lỗi hoặc chờ tài nguyên không phản hồi.

Không chọn một số phút cố định rồi kết thúc tiến trình chỉ vì vượt mốc đó. Cần có bằng chứng phù hợp loại công việc.

### Permission denied khác có process giữ khóa

Nếu bạn phát một lệnh cài bằng tài khoản thường và không có quyền ghi database, lỗi mở lock có thể đến từ quyền, không phải một lock bị bỏ quên.

Dùng luồng quản trị đã được cấp quyền nếu thao tác thực sự cần ghi hệ thống. Không chmod vùng dpkg hoặc lock file thành world-writable để làm lệnh chạy.

Trong container/chroot hoặc filesystem chỉ đọc, còn phải xác định môi trường có cho phép package transaction hay không. Không cứ thêm sudo là sửa được một mount chỉ đọc.

## 4. Xác định tác vụ đang giữ hoặc dùng vùng khóa

Trước hết đọc PID và tên chương trình mà APT báo, nếu có. Xác nhận PID ở thời điểm hiện tại; đừng gửi tín hiệu theo số chép từ một lỗi cũ.

Ví dụ với biến holder_pid đã được gán bằng PID dương thật:

```bash
ps -p "$holder_pid" -o pid,ppid,user,lstart,etime,stat,args
```

Đọc thời điểm bắt đầu, cha và toàn lệnh để biết đúng lần chạy.

### Tìm process đang truy cập lock file

Nếu fuser có sẵn:

```bash
sudo fuser -v /var/lib/dpkg/lock-frontend /var/lib/dpkg/lock
```

Hoặc dùng lsof khi đã có:

```bash
sudo lsof /var/lib/dpkg/lock-frontend /var/lib/dpkg/lock
```

Đây là các truy vấn quan sát. Không thêm -k vào fuser để “xem kỹ hơn”: tùy chọn đó có tác động gửi tín hiệu.

Fuser/lsof cho biết process truy cập file; riêng việc mở file chưa phải phép chứng minh mọi loại lock đang do process ấy giữ. Đối chiếu thông báo APT, kernel locks và cây process khi cần. [fuser(1)](https://manpages.debian.org/trixie/psmisc/fuser.1.en.html)

### Xem khóa nhân khi công cụ hỗ trợ

```bash
sudo lslocks --output COMMAND,PID,TYPE,MODE,PATH
```

Đối chiếu đúng đường dẫn và process. Những giới hạn về quyền, namespace hoặc thông tin đường dẫn có thể làm đầu ra không đầy đủ.

Lslocks có mục đích trình bày file locks hiện tại; cách hiển thị và cột hỗ trợ có thể khác theo phiên bản. [lslocks(8)](https://manpages.debian.org/trixie/util-linux/lslocks.8.en.html)

Một lần đọc trống không giữ được quyền chạy ở thời điểm tiếp theo. Tác vụ khác có thể bắt đầu giữa kiểm tra và hành động; để chính package manager lấy lock, không cố bỏ cơ chế phối hợp.

### Xem cha và con của giao dịch

Frontend APT có thể đợi dpkg; dpkg có thể đợi một maintainer script; script lại có process con.

Khi pstree có sẵn:

```bash
pstree -ap "$holder_pid"
```

Nếu không có công cụ đó, kết hợp PPID từ ps và những dữ kiện đã biết. Không cài thêm công cụ chỉ để điều tra lock trong khi package manager khác còn giữ quyền làm việc.

CPU thấp ở frontend không chứng minh toàn giao dịch treo: phần đang làm việc có thể ở một child.

## 5. Tác vụ tự động là một nguồn contention bình thường

Trên Ubuntu, những timer như apt-daily.timer và apt-daily-upgrade.timer có thể kích hoạt công việc cập nhật tự động. Sau khi boot, lịch bù cùng độ trễ ngẫu nhiên cũng có thể làm chúng chạy gần lúc bạn đăng nhập.

Quan sát:

```bash
systemctl status apt-daily.service apt-daily-upgrade.service --no-pager
systemctl list-timers --all apt-daily.timer apt-daily-upgrade.timer
journalctl -b -u apt-daily.service -u apt-daily-upgrade.service \
  -n 80 --no-pager
```

Nếu unit không có trên image, ghi nhận đúng môi trường; không coi mọi bản Ubuntu đều cài cùng chính sách.

### Đối chiếu log tự động

Những log dưới /var/log/unattended-upgrades có thể giúp biết package hoặc bước đang xử lý, khi thành phần này có mặt.

Một lệnh đọc khi file thật có trên máy:

```bash
sudo tail -n 80 /var/log/unattended-upgrades/unattended-upgrades.log
```

Log, trạng thái service và cây process cùng giúp phân biệt đang tiến triển với một công việc mắc ở bước cụ thể.

Không tắt cập nhật bảo mật vĩnh viễn chỉ để tránh một lần chờ lock. Nếu lịch thường xuyên xung đột với bảo trì, điều phối lịch/chính sách là một công việc quản trị riêng.

Cách timer và unattended-upgrades phối hợp được mô tả trong [Ubuntu Server — Automatic updates](https://ubuntu.com/server/docs/how-to/software/automatic-updates/).

### Dừng timer không đồng nghĩa dừng công việc đang chạy

Một timer quyết định lần kích hoạt; một service đã được kích hoạt có vòng đời riêng.

Nếu một đợt bảo trì cần ngăn lần chạy mới, phải hiểu nguồn kích hoạt và trạng thái hiện tại. Đừng dừng timer rồi suy rằng dpkg bên dưới đã không còn hoạt động.

Mục tiêu đầu tiên khi gặp contention thông thường là đợi công việc hợp lệ hoàn tất hoặc kết thúc frontend theo giao diện của nó khi thích hợp.

## 6. Chỉ xử lý tiến trình mắc kẹt khi đã có bằng chứng

Nếu log vẫn tiến triển hoặc có prompt cần trả lời, giải quyết công việc đang có trước. Đừng mở thêm terminal rồi cho một package manager khác chạy song song.

Khi nghi giao dịch bị treo, cần phân biệt:

- Frontend đang chờ bạn xác nhận trong cửa sổ khác.
- Frontend đang chờ dpkg hoặc một script con vẫn chạy.
- Process chờ I/O do lưu trữ hoặc mạng.
- Một lỗi đã được xác định khiến công việc không thể tiến triển.

Ghi thời điểm, PID, thời điểm bắt đầu và bước cuối cùng quan sát được. Đối chiếu lại sau một khoảng phù hợp với công việc, thay vì suy “CPU 0% nghĩa là đã chết”.

### Ưu tiên cơ chế kết thúc của ứng dụng

Nếu giao diện cho phép hủy có kiểm soát, dùng cơ chế đó và chờ nó kết thúc. Với công việc do service quản lý, phải xem cách unit quản lý các process, hành vi dừng và phần việc package đang chạy; không coi thao tác dừng service là vô hại cho mọi thời điểm.

Không có một lệnh dừng chung phù hợp cho toàn bộ cây APT → dpkg → script → chương trình con.

Kết thúc bằng tín hiệu là phương án sau khi người quản trị đã xác định công việc không thể hoàn tất và chấp nhận cần phục hồi trạng thái package. Nếu cần gửi TERM tới đúng process đã xác nhận, dạng lệnh là:

```bash
sudo kill -TERM -- "$holder_pid"
```

Đoạn này **không thuộc bài thực hành**. Trước khi dùng, `holder_pid` phải là PID dương cụ thể của đúng lần chạy hiện tại; kiểm tra lại danh tính và thời điểm bắt đầu ngay trước thao tác. Không dùng số 0, số âm, biến rỗng hoặc PID lấy từ một log cũ.

Không dùng lệnh giết theo tên toàn hệ thống. Không mở đầu bằng SIGKILL. TERM cũng không bảo đảm package sẽ đạt trạng thái hoàn tất.

### Gửi tín hiệu xong vẫn chưa được chạy sửa ngay

Sau yêu cầu dừng:

1. Xác nhận process đích đã thoát hay còn đang xử lý tín hiệu.
2. Quan sát cây công việc và các process con có liên quan.
3. Kiểm tra lại vùng lock cần dùng.
4. Chỉ bắt đầu phục hồi khi không còn một giao dịch package đang ghi.

Không suy từ việc frontend biến mất rằng dpkg hoặc script con cũng đã kết thúc. Cũng không tự động giết từng child chỉ để làm cây process trống.

Nếu process mắc ở I/O không phản hồi, ưu tiên chẩn đoán tầng lưu trữ và tình trạng hệ thống. Thêm tín hiệu hoặc xóa lock file không sửa được thiết bị đang lỗi.

[Dpkg FAQ](https://wiki.debian.org/Teams/Dpkg/FAQ) đặt việc đợi, kết thúc frontend và xử lý process thật sự mắc kẹt trước bước hoàn tất cấu hình pending; việc xóa lock file không phải bước phục hồi.

## 7. Đọc trạng thái package và log sau khi giao dịch đã dừng

Một ảnh trạng thái trong lúc giao dịch đang chạy có thể thay đổi ngay sau khi đọc. Các kết luận phục hồi bên dưới áp dụng khi công việc ghi đã kết thúc và bạn đang điều phối để tránh tác vụ khác bắt đầu cùng lúc.

### Audit toàn bộ trạng thái chưa hoàn tất

```bash
sudo dpkg --audit
```

Đọc danh sách package cùng mô tả công việc còn lại. Không chuyển ngay từ “có dòng audit” sang “cần cài lại mọi package”.

Audit không kiểm tra toàn bộ chức năng ứng dụng. Không có đầu ra chỉ có nghĩa truy vấn này không tìm thấy vấn đề thuộc phạm vi kiểm tra hiện tại.

### Truy vấn chính xác package được báo lỗi

Với package thật có tên `apt`, có thể xem:

```bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${Architecture}\t${Status}\n' apt
dpkg-query -l apt
```

Khi điều tra, thay `apt` bằng tên package thực tế trong thông báo; nếu lỗi có tên kiến trúc như `package:amd64`, giữ đúng định danh cần kiểm tra.

Đặt format trong dấu nháy đơn để shell không mở rộng các biểu thức `${...}`. Trường `Status` đầy đủ giúp tránh suy đoán từ cột phiên bản.

Ví dụ **giả định**, sau khi giao dịch đã kết thúc:

```text
lab-web   2.0   amd64   install ok half-configured
lab-core  1.9   amd64   install ok installed
```

Kết luận được phép: lab-web chưa hoàn tất cấu hình; lab-core đang có trạng thái installed ở version 1.9.

Chưa thể kết luận: lab-web thiếu lab-core. Muốn biết điều đó phải đọc ràng buộc phụ thuộc và lỗi cụ thể.

### Đọc ba vị trí trạng thái của dpkg-query -l

Ba vị trí đầu lần lượt biểu diễn ý định, trạng thái hiện tại và cờ lỗi. Một khoảng trắng ở vị trí lỗi vẫn là thông tin.

| Dạng thường gặp | Cách đọc theo từng vị trí |
|---|---|
| `ii ` | Chọn install; hiện installed; không có cờ lỗi ở vị trí thứ ba |
| `iU ` | Chọn install; hiện unpacked |
| `iF ` | Chọn install; hiện half-configured |
| `rc ` | Chọn remove; hiện còn config-files |
| Có `R` ở vị trí thứ ba | Có cờ reinst-required, cần điều tra riêng |

`rc` không có nghĩa phần mềm vẫn đang được cài đầy đủ. Chữ `i` ở vị trí đầu cũng không đủ chứng minh package đã installed; đó là ý định.

Cách diễn giải và format truy vấn được quy định trong [dpkg-query(1)](https://manpages.debian.org/trixie/dpkg/dpkg-query.1.en.html).

### Dùng ba loại log cho ba câu hỏi

Khi các file tương ứng tồn tại và bạn có quyền đọc:

```bash
sudo tail -n 100 /var/log/dpkg.log
sudo tail -n 100 /var/log/apt/term.log
sudo tail -n 80 /var/log/apt/history.log
```

| Nguồn | Dữ kiện thường hữu ích |
|---|---|
| dpkg.log | Mốc xử lý package và chuyển trạng thái |
| apt/term.log | Đầu ra của công việc dpkg/script trong giao dịch APT |
| apt/history.log | Lệnh và thay đổi package được APT ghi nhận |
| Journal của unit ứng dụng | Nguyên nhân một service không start/reload được |

Chọn khoảng thời gian của sự cố. Một lỗi lúc 09:10 không được giải thích bằng một giao dịch khác lúc 11:30 chỉ vì cả hai cùng nhắc tên package.

Log có thể đã rotate; `tail` trên file hiện tại không bảo đảm bao phủ sự cố. Trong image tối giản, log có thể thiếu hoặc chính sách lưu khác. Một lần chạy dpkg trực tiếp cũng không nhất thiết có mục giao dịch tương ứng trong history của APT.

Tìm **thông báo nguyên nhân sớm nhất có ý nghĩa** trong lần thất bại đang xét, chẳng hạn sai dòng cấu hình hoặc thiếu không gian. Đừng chỉ sao chép dòng cuối “returned an error code”.

Khi gửi log để nhờ hỗ trợ, giữ tên package, version, timestamp và lỗi liên quan; loại bỏ mật khẩu, token, địa chỉ nội bộ hoặc dữ liệu nhạy cảm không cần thiết.

## 8. Kiểm tra điều kiện ghi trước khi chạy lại

Phục hồi cần chỗ cho metadata, file tạm, package mới và các tác vụ cấu hình. Filesystem đầy có thể làm một lỗi trông giống “package cấu hình dở” tái xuất hiện dù dependency đã đúng.

### Block và inode là hai giới hạn khác nhau

```bash
df -h / /var /boot
df -i / /var /boot
findmnt --target /var/lib/dpkg
```

Đọc filesystem thực sự chứa đường dẫn, không chỉ tên mount bạn đoán. Nếu /var không tách riêng, nó có thể dùng cùng filesystem với /. Các dòng lặp cùng thiết bị không phải nhiều dung lượng độc lập.

`df -h` còn trống không loại trừ hết inode. Ngược lại, inode còn nhiều không giải quyết được thiếu block.

Nếu lỗi liên quan vùng khác như /tmp hoặc mount chứa dữ liệu ứng dụng, kiểm tra chính vùng đó. `findmnt` cho biết mount và tùy chọn liên quan; đối chiếu thông báo read-only hoặc I/O error với log hệ thống.

### Giải phóng đúng dữ liệu, không phá database

Nếu đã xác định package archive cache chiếm phần dung lượng cần thu hồi, có thể cân nhắc `sudo apt-get clean` trong một thời điểm không còn giao dịch package. Lệnh này xóa cache các gói đã tải; nó không hoàn tất cấu hình đang dở và có thể làm lần cài sau phải tải lại.

Không xem “clean” là bước bắt buộc trước mọi lần sửa. Chẳng hạn /boot đầy trong khi archive cache ở filesystem khác thì dọn cache có thể không giải quyết thiếu chỗ ở /boot.

Không tự xóa kernel, file boot hoặc initramfs bằng mẫu tên suy đoán. Cần giữ khả năng khởi động và dùng quy trình quản lý kernel phù hợp.

Không xóa `/var/lib/dpkg/info`, `/var/lib/dpkg/status` hoặc nội dung quản trị trong `/var/lib/dpkg/updates` để làm audit im lặng. Những dữ liệu ấy phục vụ việc theo dõi và xử lý package.

### Read-only và I/O error cần được giải quyết ở tầng đúng

Nếu filesystem chuyển read-only vì sự cố, lặp lại configure không sửa được nguyên nhân. Cần xác định tình trạng thiết bị/filesystem và kế hoạch phục hồi lưu trữ trước khi tiếp tục ghi.

Không thêm tùy chọn force cho dpkg để đi xuyên qua lỗi lưu trữ. Cũng không tự remount đọc-ghi khi chưa hiểu vì sao mount đang chỉ đọc.

### Sao lưu phải có phạm vi và thời điểm rõ ràng

Trước một phục hồi quan trọng, dùng cơ chế backup/snapshot đã được vận hành kiểm chứng. Bản sao dữ liệu quản trị package cần được tạo khi các writer đã dừng để tránh chụp đúng lúc nhiều file đang đổi trạng thái.

Sao lưu riêng `status` không bao gồm toàn bộ file đã cài, maintainer scripts, cấu hình dịch vụ và dữ liệu ứng dụng. Khôi phục một bản status cũ trong khi filesystem chứa package mới có thể làm hai bên lệch nhau.

Một snapshot hệ điều hành cũng cần được xét cùng database ứng dụng, volume bên ngoài và tác vụ đang chạy. “Có backup” chỉ hữu ích nếu biết nó bao phủ gì và cách khôi phục có tạo trạng thái nhất quán hay không.

## 9. Hoàn tất cấu hình đang dở bằng dpkg

Khi không còn writer khác, lưu trữ ổn định và package đã unpack nhưng còn chưa configure, lệnh liên quan là:

```bash
sudo dpkg --configure --pending
```

Dạng thường được thông báo tương đương:

```bash
sudo dpkg --configure -a
```

Đây là **hai cách viết của cùng phạm vi pending**, không phải hai bước phải chạy liên tiếp.

Lệnh thực sự chạy phần cấu hình và trigger liên quan. Nó có thể gọi script và tác động service. Đọc đầu ra trong terminal; xử lý prompt dựa trên cấu hình đang sử dụng và yêu cầu vận hành.

Ý nghĩa thao tác configure được mô tả trong [dpkg(1)](https://manpages.debian.org/trixie/dpkg/dpkg.1.en.html).

### Dpkg không tự tìm và tải dependency còn thiếu

Giả sử log nói lab-web cần lab-core >= 2.0 nhưng lab-core chưa có version đáp ứng. Chạy configure nhiều lần không làm dpkg tự liên hệ repository tải version mới.

Khi đó cần xác định nguồn/version và một kế hoạch APT giải được ràng buộc, thay vì tiếp tục lặp nguyên lệnh configure.

Ngược lại, nếu mọi package cần thiết đã có và lần trước chỉ bị gián đoạn trước khi cấu hình xong, configure pending có thể là đúng phần việc còn lại.

### Phạm vi một package và phạm vi toàn bộ pending

Có thể cấu hình một package đã xác định bằng tên:

```bash
sudo dpkg --configure lab-web
```

`lab-web` chỉ là tên minh họa; không chạy trên máy thật nếu package đó không tồn tại. Chọn tên riêng không bảo đảm tách khỏi mọi dependency hoặc trigger liên quan. Còn `--pending` có thể xử lý nhiều package ngoài tên xuất hiện trong dòng lỗi cuối.

`dpkg-reconfigure` phục vụ việc cấu hình lại một package đã được cấu hình, thường qua cơ chế debconf của package. Nó không phải tên khác của bước hoàn tất mọi package pending.

### Nếu thất bại, dừng để đọc nguyên nhân

Một lần configure có thể bộc lộ nhiều package bị chặn theo dây chuyền. Ưu tiên lỗi gốc trước; package phụ thuộc có thể chỉ đang chờ package nền hoàn tất.

Nếu cùng lỗi cấu hình xuất hiện lại, ghi package, version và lỗi cụ thể, rồi chuyển sang điều tra ở mục maintainer script. Không chạy lặp chỉ để hy vọng lần sau tự khác.

## 10. Sửa dependency bằng kế hoạch APT đã đọc trước

Khi vấn đề là quan hệ package chưa thỏa, hãy để solver trình bày cách nó dự kiến đưa hệ thống về trạng thái hợp lệ:

```bash
apt-get --simulate --fix-broken install
```

Không thêm tên package ở lần khảo sát này để APT có thể suy ra giải pháp cho trạng thái hỏng hiện tại. Khi bạn chỉ định tên, yêu cầu ấy trở thành một phần của bài toán.

`--fix-broken` có thể dẫn tới cài thêm, nâng cấp hoặc gỡ package; chữ “fix” không cam kết giữ nguyên mọi phần mềm. `--simulate` không chạy giao dịch thật. Ký hiệu `Inst` là bước unpack/install, `Conf` là configure và `Remv` là remove; `Conf` không có nghĩa conflict. [apt-get(8)](https://manpages.debian.org/trixie/apt/apt-get.8.en.html)

### Đọc mục tiêu và tác động, không chỉ số lượng

Ví dụ **giả định, rút gọn**:

```text
The following NEW packages will be installed:
  lab-core
0 upgraded, 1 newly installed, 0 to remove and 0 not upgraded.
1 not fully installed or removed.
Inst lab-core (2.0 LabRepo [amd64])
Conf lab-core (2.0 LabRepo [amd64])
Conf lab-web (2.0 LabRepo [amd64])
```

Bạn cần đối chiếu:

- lab-core có đúng là dependency đang thiếu không?
- Version 2.0 có đáp ứng ràng buộc đã đọc không?
- Nguồn LabRepo có đúng nguồn dự định và đáng tin cậy không?
- lab-web được configure có đúng package đang dở không?
- Việc cấu hình hai package có ảnh hưởng chức năng đang phục vụ không?

Ví dụ khác:

```text
The following packages will be REMOVED:
  lab-web
0 upgraded, 0 newly installed, 1 to remove.
Remv lab-web [2.0]
```

Solver có thể làm quan hệ package nhất quán bằng cách bỏ bên đang yêu cầu dependency. Nhưng người quản trị cần lab-web phục vụ người dùng thì đây chưa phải kế hoạch phù hợp.

“Chỉ gỡ một package” không thể hiện mức độ ảnh hưởng. Một package điều khiển đường truy cập quản trị có thể quan trọng hơn nhiều package tài liệu.

### Giới hạn của mô phỏng

Mô phỏng không thi hành postinst, không chứng minh cấu hình ứng dụng hợp lệ và không kiểm tra được kết quả khởi động service.

APT cũng không giữ lock trong mô phỏng; trạng thái có thể đổi. Chạy dưới user thường có thể không đọc được đầy đủ cấu hình mà lần chạy quản trị sử dụng. Khi cần so sánh cùng quyền đọc và cấu hình, có thể dùng `sudo apt-get --simulate --fix-broken install`, vẫn giữ tùy chọn mô phỏng. [apt-get(8)](https://manpages.debian.org/trixie/apt/apt-get.8.en.html)

Vì vậy, kế hoạch đã chụp hôm qua không phải quyền thực hiện một kế hoạch khác hôm nay. Nếu nguồn, policy, package state hoặc thời điểm đã thay đổi, đọc lại kế hoạch.

Nếu mô phỏng báo dpkg bị gián đoạn và yêu cầu hoàn tất cấu hình trước, ghi nhận giới hạn đó. Không phải mọi trạng thái lỗi đều cho phép solver đi thẳng tới một kế hoạch đầy đủ.

### Chỉ thực hiện sau khi hiểu kế hoạch

Trong nhánh phục hồi thật mà kế hoạch phù hợp và không cần gỡ package, một rào chắn có ích là:

```bash
sudo apt-get --no-remove --fix-broken install
```

`--no-remove` khiến APT từ chối kế hoạch có removal. Nó vẫn cho phép những thay đổi khác và vẫn có thể chạy script, trigger hoặc tác động dịch vụ. [apt-get(8)](https://manpages.debian.org/trixie/apt/apt-get.8.en.html)

Không thêm `-y` vào một lệnh được sao chép trong lúc chưa đọc kế hoạch. Đọc chính đầu ra của lần chạy thật trước khi chấp thuận.

Nếu rào chắn từ chối vì solver muốn gỡ package, quay lại xem dependency, nguồn và mục tiêu chức năng. Không tự bỏ `--no-remove` chỉ để lệnh thoát thành công.

Có tình huống gỡ một package cài sai là phương án đúng, nhưng phải đánh giá chức năng, dữ liệu và đường khôi phục của chính package đó. Không dùng remove hoặc purge làm phần đuôi mặc định của mọi ca phục hồi.

### Hai nhầm lẫn thường gặp

`--fix-missing` liên quan xử lý package không tải được hoặc lỗi kiểm tra sau tải; nó khác mục tiêu dependency của `--fix-broken`. [apt-get(8)](https://manpages.debian.org/trixie/apt/apt-get.8.en.html)

`apt-get update` cập nhật chỉ mục nguồn. Nếu nguyên nhân là metadata cũ hoặc nguồn đã sửa, việc làm mới chỉ mục có thể cần thiết. Nhưng nó không tự hoàn tất postinst đang lỗi. Trước khi update cũng cần điều phối lock và kiểm tra lỗi nguồn, thay vì coi đó là phép sửa vạn năng.

## 11. Khi solver không tìm được kế hoạch phù hợp

Đừng tăng mức force ngay. Xác định vì sao version cần có chưa được chọn hoặc không có trong tập dữ liệu APT hiện tại.

### So sánh installed, candidate và ràng buộc

Với tên package thực tế từ lỗi, dùng các truy vấn tương ứng. Ví dụ tên minh họa:

```bash
apt-cache policy lab-web lab-core
apt-cache show lab-web
apt-cache depends lab-web
```

Khi muốn đọc metadata của đúng version đã biết và version đó có trong cache:

```bash
apt-cache show lab-web=2.0
```

Đừng lấy Depends của một version khác rồi kết luận cho version đang lỗi.

`policy` giúp đối chiếu installed, candidate, nguồn và ưu tiên; `show` trình bày metadata. Cache có thể cũ và việc có tên package trong cache không bảo đảm tải được hay cài được lúc này. [apt-cache(8)](https://manpages.debian.org/trixie/apt/apt-cache.8.en.html)

Ví dụ giả định:

```text
lab-web 2.0: Depends: lab-core (>= 2.0)
lab-core: Installed 1.9; Candidate 1.9
```

Dữ kiện này giải thích vì sao chỉ configure lab-web sẽ không đủ. Nhưng chưa chỉ ra vì sao candidate là 1.9: cần xem nguồn, suite, component, kiến trúc, ưu tiên và trạng thái chỉ mục liên quan.

### Hold là một giả thuyết phải kiểm tra

```bash
apt-mark showhold
```

Lệnh hiển thị những package được đánh dấu hold. Nếu package liên quan có trong danh sách, tìm lý do quản trị đã giữ nó trước khi cân nhắc thay đổi. [apt-mark(8)](https://manpages.debian.org/trixie/apt/apt-mark.8.en.html)

Câu tổng kết kiểu “held broken packages” không phải bằng chứng đầy đủ rằng có một hold thủ công. Nếu showhold trống, vẫn phải điều tra những nguyên nhân khác.

Không unhold hàng loạt: có thể máy đang giữ một version để đáp ứng ứng dụng hoặc tránh một vấn đề đã biết.

### Pinning có thể làm thay đổi candidate

APT có thể chọn version theo ưu tiên cấu hình, chứ không đơn giản lấy số version cao nhất thấy ở bất kỳ kho nào. Một pin không phù hợp có thể khiến tập package không cài được. Trộn các release cũng có thể tạo tổ hợp chưa được kiểm thử cùng nhau. [apt_preferences(5)](https://manpages.debian.org/trixie/apt/apt_preferences.5.en.html)

Nếu policy chỉ tới pinning, cần đọc và sửa đúng cấu hình gây ra ưu tiên đó theo chủ đích vận hành. Không đặt ưu tiên rất cao cho toàn bộ kho để ép solver đi tiếp mà chưa hiểu ảnh hưởng.

### Kiến trúc và nguồn cũng là một phần của định danh

Các truy vấn kiến trúc:

```bash
dpkg --print-architecture
dpkg --print-foreign-architectures
```

Đối chiếu package có hậu tố kiến trúc, ràng buộc và version của các biến thể liên quan. Đừng đổi kiến trúc hoặc tải một file .deb ngẫu nhiên vì tên package gần giống.

Nếu chỉ mục thiếu version cần thiết, kiểm tra cấu hình nguồn hợp lệ cho đúng bản Ubuntu, thành phần cần dùng và lỗi cập nhật chỉ mục. Sau khi sửa nguyên nhân và update thành công, xem lại policy rồi mô phỏng.

Không thêm kho của một bản phân phối khác chỉ để có version cao hơn. Không tắt xác thực kho để vượt qua lỗi chữ ký. Một kế hoạch phụ thuộc giải được bằng nguồn sai vẫn có thể tạo hệ thống khó bảo trì hoặc không đáng tin cậy.

## 12. Maintainer script lỗi: sửa điều kiện, không che trạng thái thất bại

Xét đầu ra **giả định**:

```text
Setting up lab-web (2.0) ...
lab-web: configuration error at line 18: unknown directive
dpkg: error processing package lab-web (--configure):
 installed lab-web package post-installation script subprocess returned error exit status 1
```

Dòng chỉ vị trí cấu hình là dữ kiện hành động. Dòng dpkg tiếp theo cho biết bước nào thất bại và package nào chưa hoàn tất.

Nếu bạn chạy fix-broken và kế hoạch chỉ có `Conf lab-web`, giao dịch thật vẫn có thể đi vào cùng lỗi ở dòng 18. Solver đã tìm được quan hệ package hợp lệ nhưng không tự sửa nội dung cấu hình ứng dụng.

### Hiểu vai trò script

Package có thể có preinst, postinst, prerm và postrm, được package manager gọi ở những giai đoạn khác nhau. Trạng thái thoát của script giúp quyết định bước xử lý có thành công hay không. Các quy tắc này được mô tả trong [Debian Policy — Maintainer scripts](https://www.debian.org/doc/debian-policy/ch-maintainerscripts.html).

Không xem postinst như một file văn bản phụ có thể bỏ đi. Nó có thể là phần thực hiện những điều kiện cần để ứng dụng hoạt động đúng.

### Điều tra theo thông báo thực tế

| Lỗi cụ thể | Hướng điều tra |
|---|---|
| Sai cú pháp hoặc tùy chọn cấu hình không còn hỗ trợ | Kiểm tra cấu hình bằng công cụ của ứng dụng; đối chiếu thay đổi version |
| Service không khởi động | Đọc trạng thái và journal của đúng unit |
| Không tạo được file | Kiểm tra mount, dung lượng, inode, quyền và đường dẫn |
| Thiếu lệnh/file mà script gọi | Xác định package cung cấp, dependency và tính toàn vẹn liên quan |
| Chờ tài nguyên ngoài máy | Kiểm tra chính tài nguyên đó và cách script xử lý lỗi |
| Bug ở bản package | Tìm bản sửa từ nguồn tin cậy hoặc báo lỗi kèm bằng chứng |

Với unit thật đã xác định:

```bash
systemctl status ten-unit.service --no-pager
journalctl -b -u ten-unit.service -n 80 --no-pager
```

`ten-unit.service` là chỗ thay bằng tên thực tế, không phải tên cần cài thêm. Package và unit không nhất thiết có cùng tên; một package cũng có thể không cung cấp service.

Nếu có lệnh kiểm tra cấu hình của ứng dụng, dùng đúng tài liệu cho ứng dụng và version ấy. Không giả định mọi service đều có một tùy chọn test chung.

### Đọc script để hiểu, không chạy thủ công

Khi cần xem script mà package thực sự có:

```bash
dpkg-query --control-list lab-web
dpkg-query --control-show lab-web postinst
```

Các lệnh này chỉ phù hợp khi thay bằng package thật và file control tương ứng tồn tại. Giao diện truy vấn control được mô tả trong [dpkg-query(1)](https://manpages.debian.org/trixie/dpkg/dpkg-query.1.en.html).

Không chạy trực tiếp postinst bằng đối số phỏng đoán. Các nhánh install, upgrade, abort và trạng thái cũ/mới có ngữ cảnh riêng do package manager cung cấp.

Không sửa script thành `exit 0`, xóa script lỗi hoặc sửa `Status` trong database để đánh dấu installed. Làm vậy có thể che việc cấu hình chưa thực hiện, khiến lần quản trị sau dựa vào thông tin sai.

### Sau khi sửa nguyên nhân, thử lại trong phạm vi rõ ràng

Nếu lỗi do cấu hình địa phương, sao lưu và sửa đúng cấu hình theo công cụ ứng dụng. Sau đó chọn lại configure hoặc kế hoạch APT phù hợp với trạng thái hiện tại.

Nếu lỗi thuộc chính bản package, dùng bản sửa từ nguồn tin cậy có thể là hướng đúng. Cần xét đường nâng cấp và các thay đổi kèm theo; không mặc định reinstall sẽ giải quyết mọi trường hợp.

Cài lại cùng một bản package có thể gọi lại cùng script trên cùng cấu hình sai. Các tùy chọn force, bỏ dependency hoặc gỡ cưỡng bức cũng không thay thế được việc xác định nguyên nhân.

## 13. Kiểm chứng sau một bước phục hồi thật

Sau khi công việc đã kết thúc, cần kiểm tra cả package state lẫn chức năng bạn muốn giữ.

### Package database và dependency

```bash
sudo dpkg --audit
sudo apt-get check
```

`apt-get check` là phép chẩn đoán dependency; nó có thể cập nhật cache nội bộ, không phải yêu cầu cài/gỡ package. Nó khác việc tải lại chỉ mục bằng update. [apt-get(8)](https://manpages.debian.org/trixie/apt/apt-get.8.en.html)

Đọc đầu ra và mã thoát của từng lệnh. Nếu cần xem mã thoát trong shell, xem ngay sau đúng lệnh:

```bash
sudo apt-get check
printf 'exit=%s\n' "$?"
```

Không dùng mã thoát của một lệnh khác để đại diện cho lần kiểm tra vừa quan tâm.

Tiếp tục truy vấn lại đúng các package đã xử lý. Ví dụ một package đã dự định giữ lại phải đạt trạng thái thích hợp; không chỉ biến mất khỏi thông báo lỗi vì đã bị gỡ ngoài ý định.

### Đối chiếu kế hoạch và kết quả

So sánh danh sách cài thêm, nâng cấp, gỡ và configure thực tế với kế hoạch đã chấp nhận. Xem log của lần phục hồi, nhất là các thông báo ở cuối script hoặc trigger.

Có thể mô phỏng fix-broken lại để xem còn đề xuất sửa dependency không. Nếu kế hoạch mới khác đáng kể, dừng để giải thích sự khác biệt trước khi thực hiện thêm.

### Kiểm tra ứng dụng

Tùy chức năng thực tế, kiểm tra:

- Unit liên quan có hoạt động theo thiết kế không.
- Cấu hình có qua phép kiểm tra của ứng dụng không.
- Đường truy cập quản trị hoặc endpoint cần thiết có còn dùng được không.
- Công việc ứng dụng có đọc/ghi dữ liệu đúng không.
- Có yêu cầu restart hoặc reboot cần lập lịch không.

Một service được thiết kế để chạy theo yêu cầu không cần bị ép chạy thường trực chỉ để có chữ active.

Audit trống và check thành công không chứng minh mọi ứng dụng khỏe, mọi file đúng hoặc không cần reboot. Ngược lại, một ứng dụng lỗi nghiệp vụ không nhất thiết đồng nghĩa dependency package bị hỏng.

Sau khi đạt mốc phục hồi, xử lý các đợt nâng cấp hay dọn package khác như một kế hoạch riêng có mục tiêu. Không tự nối autoremove hoặc full-upgrade vào phần kiểm chứng.

## 14. Thực hành quan sát và mô phỏng trên máy Ubuntu

Mục tiêu của phần này là đọc bằng chứng và giải thích kế hoạch. Không tạo lỗi package thật. Không ngắt APT để tạo bài tập, không giữ lock nhân tạo và không chỉnh database.

Dùng máy học tập hoặc môi trường mà bạn được phép quan sát. Kết quả “không có lỗi” là một kết quả hợp lệ.

### Bước 1: Ghi ngữ cảnh và xác nhận không có giao dịch đang ghi

Ghi thời điểm, môi trường máy thật/VM/container và lỗi bạn đang điều tra nếu có.

Quan sát các nguồn liên quan đã có trên máy:

```bash
systemctl status apt-daily.service apt-daily-upgrade.service --no-pager
systemctl list-timers --all apt-daily.timer apt-daily-upgrade.timer
ps -eo pid,ppid,user,etime,stat,args
```

Danh sách ps có thể dài; tìm công việc APT/dpkg và đối chiếu giao diện phần mềm, PID từ thông báo, unit, lock như phần trên. Chỉ tên process chưa nói nó đang thực hiện bước ghi nào.

Nếu một giao dịch đang hoạt động, quan sát hoặc chờ theo quy trình của máy rồi dừng bài tại đây. Không kết thúc process để làm bài tập tiếp.

Không có unit trên image cũng là dữ kiện. Không cài bổ sung công cụ hoặc package trong bài thực hành này.

### Bước 2: Đọc audit và một package nền

Khi không còn giao dịch đang ghi:

```bash
dpkg --audit
dpkg-query -W -f='${binary:Package}\t${Version}\t${Architecture}\t${Status}\n' apt
dpkg-query -l apt
```

Đây là các truy vấn. Nếu môi trường không cho đọc đầy đủ, ghi nhận giới hạn quyền và chỉ dùng quyền quản trị khi đã được cấp. Không thay quyền trên database.

Trả lời:

1. Audit có dòng nào không? Nếu có, package và công việc còn lại là gì?
2. Package apt ở trạng thái đầy đủ nào?
3. Vị trí thứ nhất và thứ hai của cột trạng thái viết tắt khác nhau thế nào?
4. Từ các dữ kiện này, có thể kết luận ứng dụng riêng của bạn đang phục vụ tốt chưa?

Không chuyển từ bước audit sang configure thật trong bài này.

### Bước 3: Đọc policy và hold

```bash
apt-cache policy apt
apt-mark showhold
```

Ghi installed, candidate và nguồn được hiển thị. Nếu installed khác candidate, chỉ giải thích đó là hai khái niệm khác nhau; không nâng cấp để làm chúng giống nhau.

Nếu showhold không có đầu ra, ghi “không thấy hold trong truy vấn này”. Không kết luận mọi kiểu ràng buộc version đều đã được loại trừ.

### Bước 4: Mô phỏng sửa dependency

```bash
apt-get --simulate --fix-broken install
```

Giữ nguyên `--simulate`. Không bỏ tùy chọn để kiểm chứng dự đoán bằng một giao dịch thật.

Đọc toàn bộ phần đề xuất và trả lời:

- Có package mới, nâng cấp, gỡ hoặc configure không?
- Có hành động nào ngoài ý định của bạn không?
- Có đủ dữ liệu để đánh giá tác động service chưa?
- Mô phỏng có cảnh báo về quyền đọc cấu hình không?
- Có lỗi ngăn solver trình bày kế hoạch không?

Một máy lành có thể cho kết quả không cần thay đổi. Không cố tạo dependency hỏng để có đầu ra thú vị hơn.

Nếu mô phỏng bị chặn vì dpkg interrupted, đó là kết quả cần báo cáo: bạn đã xác định bước tiền đề chưa được thỏa. Không tự thực hiện configure trong phạm vi bài tập.

### Bước 5: Viết nhận xét, không ghi thay đổi package

Một kết quả đạt yêu cầu có thể là:

```text
Không thấy giao dịch package đang hoạt động ở thời điểm quan sát.
Audit không có đầu ra.
apt có trạng thái install ok installed.
Mô phỏng không đề xuất cài, gỡ hay configure.
Chưa thực hiện bất kỳ lệnh phục hồi thật nào.
Các truy vấn trên chưa kiểm tra chức năng ứng dụng.
```

Hoặc một báo cáo hợp lệ khác:

```text
Có công việc unattended-upgrades đang tiến triển theo log và cây process.
Dừng phần khảo sát phục hồi; chưa chạy giao dịch package thứ hai.
Cần quan sát lại trạng thái sau khi công việc hiện tại hoàn tất.
```

Các kết luận phải đi cùng phạm vi và thời điểm. Không ghi “APT không bao giờ lỗi” từ một lần mô phỏng sạch.

## 15. Tình huống tự giải

Các ca sau độc lập, dùng tên và số liệu giả định. Không cộng trạng thái của ca trước vào ca sau.

### Ca A: Lock ngay sau boot

APT báo PID 4210 đang giữ lock. PID hiện tại khớp thông báo, thuộc đợt cập nhật tự động. Log lúc 08:31 ghi cấu hình một package, lúc 08:32 tiếp tục sang trigger; có process con hoạt động.

**Câu hỏi:** Có đủ căn cứ để dừng process chưa? Lệnh phục hồi package nào nên chạy ngay?

### Ca B: Có file lock nhưng không có contention

Bạn nhìn thấy /var/lib/dpkg/lock-frontend trên đĩa. Không có lỗi khóa từ package manager, không có công việc package đang hoạt động, và truy vấn lock hiện tại không cho thấy holder liên quan.

**Câu hỏi:** Có nên xóa file đó để “dọn lock cũ” không?

### Ca C: Package đã unpack nhưng thiếu version phụ thuộc

lab-web 2.0 ở trạng thái unpacked. Nó cần lab-core >= 2.0; máy đang có lab-core 1.9. Policy cho thấy candidate lab-core 2.0 từ nguồn đúng. Giao dịch trước đã kết thúc.

**Câu hỏi:** Dpkg configure có tự tải 2.0 không? Cần xem kế hoạch nào trước khi thay đổi thật?

### Ca D: Solver chỉ đề xuất configure lại

lab-web ở trạng thái half-configured. Lỗi đầu tiên là sai cú pháp cấu hình dòng 18. Mô phỏng fix-broken chỉ hiển thị Conf lab-web; không thêm dependency.

**Câu hỏi:** Vì sao mô phỏng thành công chưa chứng minh lần phục hồi thật sẽ thành công?

### Ca E: Dung lượng block còn, inode hết

Lệnh cấu hình báo No space left on device. Filesystem chứa /var còn 12 GiB theo df -h, nhưng df -i hiển thị IUse% 100%.

**Câu hỏi:** Vì sao không thể loại trừ vấn đề lưu trữ? Chạy fix-broken lặp có tạo thêm inode không?

### Ca F: Kế hoạch gỡ phần mềm còn cần

Solver đề xuất gỡ lab-web, một ứng dụng mà nhóm vận hành vẫn yêu cầu giữ. Không có package mới được đề xuất.

**Câu hỏi:** Có thể gọi đây là phục hồi đạt mục tiêu chỉ vì dependency sau gỡ sẽ nhất quán không?

### Ca G: Permission denied

Một user thường chạy yêu cầu cài package và nhận lỗi không mở được lock vì Permission denied. Không có thông tin process khác giữ lock.

**Câu hỏi:** Nhóm nguyên nhân đầu tiên cần xem là gì? Có nên chmod lock file không?

### Ca H: Frontend đã thoát nhưng còn child

Sau một lần hủy công việc, cửa sổ phần mềm đóng. Tuy nhiên, dpkg và script con của giao dịch vẫn còn hoạt động.

**Câu hỏi:** Đã đủ điều kiện chạy configure pending từ terminal khác chưa?

## 16. Gợi ý tự đối chiếu

### Ca A

Chưa có bằng chứng treo; các mốc mới và công việc con cho thấy tiến triển. Tiếp tục quan sát hoặc chờ công việc hợp lệ kết thúc. Không chạy một giao dịch sửa package song song và không xóa lock.

### Ca B

Không xóa. Sự tồn tại của file lock là bình thường và khác trạng thái khóa đang được giữ. Một lần kiểm tra không thấy holder cũng không ngăn process khác bắt đầu sau đó; package manager vẫn phải tự lấy lock khi chạy.

### Ca C

Dpkg configure không phải downloader hoặc dependency solver. Xem policy đã đúng, rồi mô phỏng `apt-get --simulate --fix-broken install`. Đọc xem lab-core được cài/nâng lên đúng version, lab-web được cấu hình và có tác động ngoài ý định hay không. Không suy từ candidate hợp lệ rằng kế hoạch thật chắc chắn chỉ có hai package đó.

### Ca D

Mô phỏng không chạy script kiểm tra cấu hình. Conf chỉ biểu diễn dự định configure. Cần giải quyết nguyên nhân ở cấu hình theo công cụ của ứng dụng, rồi thử lại qua package manager trong phạm vi thích hợp.

### Ca E

Filesystem còn block nhưng hết inode vẫn không tạo được file mới. Phải tìm nguyên nhân và giải phóng/mở rộng tài nguyên phù hợp trước khi lặp cấu hình. Sửa dependency không tự bổ sung inode và có thể vẫn cần tạo file.

### Ca F

Chưa đạt mục tiêu chức năng. Dừng để xem nguồn, version, hold/pinning và phương án giữ ứng dụng. Rào chắn --no-remove giúp từ chối removal, nhưng không tự tạo ra một phương án giữ ứng dụng có thể thực hiện.

### Ca G

Xem quyền thực hiện thao tác quản trị và hạn chế môi trường trước. Permission denied không tự chứng minh contention. Không mở quyền ghi database hoặc lock cho mọi user; dùng quy trình quản trị được cấp quyền nếu đúng là công việc cần làm.

### Ca H

Chưa. Phải xác nhận công việc ghi liên quan đã thực sự kết thúc và kiểm tra lại lock/trạng thái. Sự biến mất của frontend không đại diện cho vòng đời toàn bộ transaction.

## 17. Bảng chọn bước theo bằng chứng

| Bằng chứng hiện tại | Bước tiếp theo phù hợp | Điều chưa được suy ra |
|---|---|---|
| Holder hợp lệ, có tiến độ | Chờ hoặc xử lý giao diện công việc hiện tại | Công việc treo chỉ vì phải chờ |
| Không đủ quyền mở database | Kiểm tra danh tính, quyền và môi trường | Có lock “cũ” cần xóa |
| Giao dịch đã dừng, package pending, điều kiện sẵn sàng | Xem phạm vi rồi configure phần việc liên quan | Mọi dependency sẽ được tải tự động |
| Thiếu dependency/version | Đối chiếu policy, mô phỏng solver | Kế hoạch solver luôn giữ ứng dụng cần có |
| Cùng lỗi postinst lặp lại | Sửa nguyên nhân script/ứng dụng đã chỉ ra | Thêm force sẽ làm cấu hình đúng |
| Thiếu block/inode hoặc I/O error | Giải quyết tài nguyên/lưu trữ trước | Lặp lệnh package sẽ sửa tầng lưu trữ |
| Mô phỏng đề xuất removal ngoài mục tiêu | Dừng và đánh giá lại kế hoạch | Ít package bị gỡ đồng nghĩa ít ảnh hưởng |
| Audit và dependency check đạt | Kiểm tra chức năng và đối chiếu thay đổi | Mọi dịch vụ/dữ liệu đều đã khỏe |

Khi ghi biên bản vận hành, nên giữ những dữ kiện đủ để người sau tiếp tục:

```text
Thời điểm và môi trường:
Thông báo lỗi ban đầu:
Writer/holder đã xác minh và kết quả điều phối:
Package, version, architecture và state:
Lỗi cụ thể đầu tiên trong log:
Điều kiện lưu trữ/quyền liên quan:
Kế hoạch đã đọc và tác động đã chấp nhận:
Thao tác thực tế và kết quả:
Audit/dependency check sau cùng:
Chức năng đã kiểm tra và phần còn cần theo dõi:
```

Không để mật khẩu hoặc token trong biên bản. Không ghi “đã chạy fix” thay cho tên thao tác và kết quả có thể kiểm chứng.

## 18. Câu hỏi tự kiểm tra

1. Vì sao file lock còn tồn tại sau khi package manager thoát là điều bình thường?
2. Vì sao lsof thấy một process mở file chưa tự đủ chứng minh process đó đang giữ lock cần xét?
3. Vì sao CPU thấp ở APT không chứng minh dpkg hoặc script con đã ngừng tiến triển?
4. Trường hợp nào configure pending phù hợp, và trường hợp nào phải giải dependency bằng APT?
5. Vì sao Conf trong mô phỏng không chứng minh postinst sẽ chạy thành công?
6. --no-remove ngăn được tác động nào, và còn cho phép những tác động nào?
7. Vì sao câu “held broken packages” cần kiểm tra thêm thay vì unhold mọi package?
8. Vì sao sửa database thành installed có thể tạo trạng thái giả?
9. Vì sao bản sao status không phải bản rollback đầy đủ của máy?
10. Sau audit trống và dependency check thành công, bạn còn phải kiểm tra gì để xác nhận mục tiêu phục hồi?

Một câu trả lời tốt nối **bằng chứng → nguyên nhân có căn cứ → thao tác có phạm vi → kết quả kiểm chứng**. Khi chưa biết nguyên nhân, điều đúng cần giữ là trạng thái có thể chẩn đoán, thay vì cố làm cho mọi thông báo biến mất.
