# Vào recovery mode, emergency target và rescue target

## Mục tiêu và phạm vi

Khi Ubuntu không lên được màn hình đăng nhập, điều cần làm trước tiên không phải là cài lại hệ điều hành, mà là xác định máy đã dừng ở giai đoạn nào và chọn môi trường chẩn đoán phù hợp. Bài này thuộc chương **Cứu hộ hệ thống** của module **OPERATING_SYSTEM_LINUX**, tập trung vào máy trạm và máy chủ Ubuntu dùng systemd.

Sau bài học, bạn có thể:

- Phân biệt menu recovery của Ubuntu với hai target cứu hộ của systemd.
- Chọn cách vào môi trường bảo trì từ GRUB hoặc từ hệ thống đang chạy.
- Kiểm tra target, trạng thái mount và nhật ký trước khi sửa.
- Trở về khởi động bình thường và xác minh kết quả.

Bài thực hành dùng một VM Ubuntu LTS do bạn sở hữu, chỉ quan sát, không cố tình làm hỏng hệ thống. Không có hướng dẫn đặt lại mật khẩu hay vượt qua xác thực.

## 1. Xác định đúng lớp đang gặp sự cố

Chuỗi khởi động có thể nhìn đơn giản như sau:

```text
Firmware → GRUB → kernel + initramfs → filesystem gốc → systemd → dịch vụ/đăng nhập
```

Bootloader nạp kernel và initramfs; sau khi filesystem gốc được tìm thấy, quyền điều khiển chuyển sang trình quản lý hệ thống trên filesystem đó. Vì vậy, shell của bootloader, shell trong initramfs và shell bảo trì của hệ thống chính không phải cùng một môi trường. [Tài liệu systemd về quá trình boot](https://www.freedesktop.org/software/systemd/man/255/bootup.html)

| Màn hình đang thấy | Cách hiểu ban đầu |
| --- | --- |
| `grub>` hoặc `grub rescue>` | Chưa vào hệ thống Ubuntu chính; không thể dùng quy trình `systemctl` của bài này |
| `(initramfs)` | Đang ở môi trường khởi động sớm; cần chẩn đoán riêng việc tìm hoặc mount root |
| Menu recovery Ubuntu | Đã vào giao diện công cụ cứu hộ do Ubuntu cung cấp |
| Thông báo emergency hoặc rescue của systemd | Đang ở nhánh bảo trì của systemd; còn phải hoàn tất xác thực nếu được yêu cầu |

Nếu không chắc đang ở đâu, ghi lại nguyên văn thông báo và các dòng lỗi trước đó. Không nhập lệnh sửa ổ đĩa theo một ảnh chụp lỗi trông “gần giống”.

## 2. Ba khái niệm cần phân biệt

### 2.1. Recovery mode của Ubuntu

Recovery mode là lựa chọn khởi động trong GRUB, thường dẫn tới menu hỗ trợ bảo trì của Ubuntu. Đây là **đường vào và giao diện công cụ**, không phải tên đồng nghĩa chính xác của `rescue.target`.

Tên tùy chọn và hành vi có thể khác giữa bản Ubuntu, kernel và cách cài đặt. Tài liệu Canonical mô tả đường đi qua **Advanced options for Ubuntu**, chọn kernel có **recovery mode**, rồi chọn **drop to root shell prompt** khi cần shell chẩn đoán. [Hướng dẫn recovery của Canonical](https://ubuntu.com/docs/authd/stable-docs/howto/enter-recovery-mode/)

Không chọn công cụ chỉ vì nó có trong menu. Chẳng hạn, một mục sửa gói hay kiểm tra filesystem có thể thay đổi hệ thống; đó không còn là bước quan sát.

### 2.2. Target của systemd

Target là unit dùng để gom các unit và tạo mốc phụ thuộc trong quá trình khởi động. Một target hoạt động không có nghĩa là mọi dịch vụ trên máy đều đã chạy thành công. Các target linh hoạt hơn mô hình runlevel cũ. [Tài liệu systemd.target](https://www.freedesktop.org/software/systemd/man/255/systemd.target.html)

| Đặc điểm | `rescue.target` | `emergency.target` |
| --- | --- | --- |
| Mức tối giản | Có hệ thống nền tảng và shell cứu hộ | Tối giản hơn, mở shell trên console chính |
| Dịch vụ và mount | Kéo vào các dịch vụ cơ bản và các mount thuộc tiến trình nền tảng | Không tự kéo thêm dịch vụ hoặc mount khác |
| Khi cân nhắc | Cần bảo trì với nền hệ thống cơ bản còn hoạt động | Quá trình boot nền tảng hoặc mount bị lỗi, cần quan sát với ít phụ thuộc |
| Có bảo đảm mạng/SSH không? | Không | Không |
| Root luôn chỉ đọc không? | Phải kiểm tra | Không; có thể `ro` hoặc `rw` tùy đường đi vào |

Đặc biệt, emergency **không tự remount root thành chỉ đọc**. Nếu chuyển vào từ hệ thống đang chạy, root có thể vẫn ghi được. Rescue yêu cầu nhiều thành phần nền tảng hơn nên cũng có thể vướng chính lỗi mount đang cản boot. Đây là khác biệt về phụ thuộc, không phải sự bảo đảm rằng một chế độ sẽ sửa được lỗi. [Tài liệu systemd.special](https://www.freedesktop.org/software/systemd/man/255/systemd.special.html)

## 3. Điều kiện an toàn trước khi vào

Chỉ thực hiện trên máy của bạn hoặc hệ thống có ủy quyền bảo trì rõ ràng.

1. **Có console trực tiếp.** Với VM, mở console của hypervisor trước; không chỉ dựa vào SSH.
2. **Có phương án quay lui.** Sao lưu dữ liệu cần thiết; với VM thực hành, tạo snapshot khi VM đã tắt sạch.
3. **Chấp nhận gián đoạn.** Dừng công việc đang ghi dữ liệu, thông báo người dùng và dùng cửa sổ bảo trì đã thống nhất.
4. **Có quyền xác thực hợp lệ.** Chuẩn bị thông tin quản trị, quyền GRUB nếu có bảo vệ và khóa giải mã đĩa nếu được yêu cầu.
5. **Biết điểm dừng.** Nếu không có quyền, không giải mã được đĩa hoặc không xác thực được, dừng và nhờ quản trị viên theo quy trình của tổ chức.

Ubuntu mặc định không cung cấp mật khẩu root dùng được để đăng nhập trực tiếp; tài khoản quản trị thường dùng `sudo`. Đừng mặc định rằng mật khẩu của tài khoản có `sudo` cũng là mật khẩu root. [Quản lý người dùng trong Ubuntu Server](https://ubuntu.com/server/docs/how-to/security/user-management/)

Shell bảo trì có thể dùng `sulogin` và yêu cầu mật khẩu root tùy cấu hình. Nếu gặp thông báo tài khoản root bị khóa, không sửa unit xác thực, không thay đổi tham số để bỏ qua đăng nhập và không mở khóa root chỉ để làm bài. Hãy dừng tại đó. [Tài liệu sulogin của util-linux](https://raw.githubusercontent.com/util-linux/util-linux/v2.39.3/login-utils/sulogin.8.adoc)

> Chế độ cứu hộ không thay thế quyền quản trị, không giải mã dữ liệu thay bạn và không phải biện pháp bảo vệ chống truy cập vật lý trái phép.

## 4. Vào recovery mode từ GRUB

Thực hiện trên console đã được phép sử dụng:

1. Khởi động lại bằng quy trình bình thường của máy.
2. Hiện menu GRUB. Ubuntu Wiki hướng dẫn giữ **Shift** với BIOS, hoặc nhấn **Esc** với UEFI trong giai đoạn chuyển vào GRUB. Phím có thể bị firmware hay hypervisor bắt trước, nên cần đưa bàn phím vào đúng console.
3. Chọn **Advanced options for Ubuntu**.
4. Chọn mục của kernel cần dùng có hậu tố **(recovery mode)**.
5. Trong menu recovery, chọn chức năng phù hợp. Nếu chỉ cần quan sát bằng lệnh, chọn mục **root / Drop to root shell prompt**, nhưng chỉ tiếp tục khi chính sách máy cho phép và mọi yêu cầu xác thực đã được đáp ứng. [Hướng dẫn hiện menu và chọn recovery của Ubuntu](https://wiki.ubuntu.com/RecoveryMode)

Nếu không có mục recovery, không tự suy rằng máy bị hỏng. Image tối giản, cách cung cấp bootloader hoặc cấu hình quản trị có thể không cung cấp menu này. Không sửa cấu hình GRUB lâu dài chỉ để hoàn thành bài thực hành.

Khi có shell, kiểm tra môi trường trước. Không mặc định mọi phân vùng đã mount, root đã ghi được hay mạng đã sẵn sàng. Trong shell có quyền root hợp lệ, lệnh quản trị không cần thêm `sudo`.

## 5. Vào rescue hoặc emergency từ hệ thống đang chạy

Chỉ dùng ở **console**, trong phiên quản trị đã xác thực và sau khi hoàn tất chuẩn bị. Đây là các lựa chọn riêng biệt, không phải một chuỗi để dán chạy liên tiếp:

```bash
# Lựa chọn A: chuyển sang rescue
sudo systemctl rescue
```

```bash
# Lựa chọn B: chuyển sang emergency
sudo systemctl emergency
```

Hai lệnh tương ứng với `systemctl isolate rescue.target` và `systemctl isolate emergency.target`. Việc isolate có thể dừng dịch vụ và phiên làm việc không thuộc môi trường đích, kể cả phiên đang dùng để gọi lệnh. `systemctl start rescue.target` không thể được coi là thao tác tương đương isolate. [Ngữ nghĩa lệnh trong systemctl](https://www.freedesktop.org/software/systemd/man/255/systemctl.html)

Nếu màn hình chuyển sang lời nhắc bảo trì, làm theo yêu cầu xác thực hợp lệ của máy. Lệnh được tài khoản `sudo` cho phép gọi không có nghĩa là bạn chắc chắn sẽ đăng nhập được shell bảo trì sau đó.

Không thử chuyển target trên máy chủ sản xuất chỉ để xem kết quả. Trong nhiều ca, đọc log từ phiên quản trị bình thường là đủ và ít gián đoạn hơn.

## 6. Yêu cầu target ngay ở lần boot tiếp theo

Khi không vào được phiên quản trị nhưng GRUB còn dùng được, người được phép sửa mục boot có thể yêu cầu systemd khởi động vào target bảo trì.

1. Trong menu GRUB, chọn mục Ubuntu thông thường và nhấn **e** để sửa tạm.
2. Tìm dòng nạp kernel, thường bắt đầu bằng `linux`.
3. Giữ nguyên đường dẫn kernel, tham số root, giải mã và các tham số khác. Thêm **một** lựa chọn sau ở cuối dòng:
   - `systemd.unit=rescue.target`
   - hoặc `systemd.unit=emergency.target`
4. Nếu đã có `systemd.unit=`, thay giá trị của đúng tham số đó thay vì thêm nhiều bản trùng nhau.
5. Nhấn **Ctrl+x** để boot mục đã sửa; nếu không muốn tiếp tục, dùng **Esc** quay lại menu.

Thao tác sửa mục trong giao diện này áp dụng cho lần khởi động đó, không phải việc lưu cấu hình GRUB lâu dài. Nếu GRUB yêu cầu quyền quản trị mà bạn không có, dừng. [Giao diện sửa mục boot trong GNU GRUB Manual](https://www.gnu.org/software/grub/manual/grub/grub.pdf#page=72)

`systemd.unit=` chọn unit khởi động của **hệ thống chính**. Tham số có tiền tố `rd.` chỉ dành cho môi trường initrd dùng systemd; không hoán đổi hai dạng này. Các yêu cầu xác thực và giải mã vẫn áp dụng. [Tham số khởi động của systemd](https://www.freedesktop.org/software/systemd/man/latest/systemd.html)

Không đổi sang một chương trình shell làm init, không xóa cơ chế đăng nhập và không sửa file cấu hình bảo mật. Mục tiêu ở đây là chọn môi trường bảo trì được hệ thống hỗ trợ.

## 7. Quan sát trước khi sửa

### 7.1. Kiểm tra mount thực tế

Trong shell được cấp quyền hợp lệ:

```bash
findmnt --target / --output TARGET,SOURCE,FSTYPE,OPTIONS
findmnt --mountpoint /home --output TARGET,SOURCE,FSTYPE,OPTIONS
```

Đọc các cột:

- `SOURCE`: nguồn chứa filesystem; có thể là thiết bị logic, không nhất thiết là một phân vùng vật lý đơn giản.
- `FSTYPE`: loại filesystem.
- `OPTIONS`: tìm `ro` hoặc `rw` để biết quyền ghi hiện tại.

`--target /home` tìm filesystem **chứa** đường dẫn đó, còn `--mountpoint /home` chỉ tìm mountpoint khớp chính xác. Vì vậy, lệnh thứ hai không có dòng kết quả không chứng minh dữ liệu `/home` đã mất; nó có thể không phải mount riêng hoặc chưa được mount. [Tài liệu findmnt của util-linux](https://raw.githubusercontent.com/util-linux/util-linux/v2.39.3/misc-utils/findmnt.8.adoc)

Đừng ghi thử một file để “xem có ghi được không”. Trạng thái mount đã cung cấp thông tin cần thiết mà không cần thay đổi dữ liệu.

### 7.2. Kiểm tra trạng thái systemd

```bash
systemctl is-system-running
systemctl list-units --type=target --state=active --no-pager
systemctl --failed --no-pager
```

`maintenance` là trạng thái hệ thống có rescue hoặc emergency target hoạt động, không phải bằng chứng về một lỗi mới do bạn gây ra. Lệnh đầu có thể trả mã thoát khác 0 trong trạng thái này. Nhiều target có thể cùng active; đừng tìm một “target duy nhất” như thể đó là tên chế độ độc quyền.

Menu recovery và danh sách target có thể không trùng theo suy đoán ban đầu. Hãy ghi nhận kết quả thực tế, không sửa trạng thái chỉ để nó giống ảnh minh họa.

### 7.3. Đọc log đúng lần boot

```bash
journalctl -b -p warning --no-pager
journalctl -b -k --no-pager
journalctl --list-boots
```

- `-b`: giới hạn vào lần boot hiện tại.
- `-p warning`: lấy mức warning và các mức nghiêm trọng hơn.
- `-k`: tập trung vào thông điệp kernel.
- `--list-boots`: xem những lần boot mà journal còn lưu.

Nếu danh sách có lần boot trước, có thể đọc bằng `journalctl -b -1 --no-pager`. Không có lịch sử không đồng nghĩa lần boot trước không lỗi; dữ liệu có thể không được lưu bền vững hoặc chưa truy cập được trong môi trường hiện tại. [Tài liệu journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html)

Bắt đầu từ lỗi có liên quan đến triệu chứng: mount thất bại, thiết bị không xuất hiện hoặc dịch vụ nền tảng lỗi. Không mặc định mọi warning đều là nguyên nhân. Trước khi chia sẻ log, che thông tin nhạy cảm và chỉ gửi phần cần thiết.

## 8. Khi nào mới cho phép thay đổi?

Chế độ cứu hộ chỉ cung cấp môi trường làm việc. Nó không tự xác định nguyên nhân và cũng không tự sửa đúng lỗi.

Trước một thay đổi, phải trả lời được:

- Bằng chứng nào chỉ ra nguyên nhân?
- File, filesystem hoặc dịch vụ nào sẽ bị ảnh hưởng?
- Dữ liệu đã được bảo vệ bằng cách nào?
- Tiêu chí xác minh và cách quay lui là gì?

Nếu filesystem đang chỉ đọc vì nghi lỗi I/O hay hỏng dữ liệu, **không ép ghi để thử sửa cấu hình**. Nếu đã xác minh filesystem khỏe, có sao lưu và có kế hoạch sửa được duyệt, quản trị viên có thể cân nhắc remount phù hợp; remount là thay đổi trạng thái mount chứ không phải sửa filesystem. [Tài liệu mount của util-linux](https://raw.githubusercontent.com/util-linux/util-linux/v2.39.3/sys-utils/mount.8.adoc)

`fsck` là giao diện gọi công cụ kiểm tra theo loại filesystem. Không chạy sửa filesystem đang được mount sử dụng; với root, thường cần môi trường cứu hộ ngoại tuyến thích hợp. Không chạy một lệnh sửa ổ đĩa hàng loạt từ bài hướng dẫn chung. [Tài liệu fsck của util-linux](https://raw.githubusercontent.com/util-linux/util-linux/v2.39.3/disk-utils/fsck.8.adoc)

Tương tự, không dùng `apt upgrade`, nâng cấp LTS, sửa Netplan hoặc thay kernel như một “bước cứu hộ mặc định”. Mỗi hướng sửa cần bằng chứng và quy trình riêng. Bài này chỉ dạy cách vào, quan sát và ra khỏi môi trường bảo trì.

## 9. Trở về hoạt động bình thường

Sau khi đã ghi nhận thông tin và không còn thao tác đang ghi dữ liệu:

- Nếu chỉ cần tiếp tục vào target khởi động mặc định, dùng `systemctl default` trong shell root hợp lệ.
- Nếu cần kiểm chứng lại toàn bộ đường boot, dùng `systemctl reboot` để khởi động lại bình thường.
- Trong phiên người dùng quản trị, thêm `sudo` cho lệnh thay đổi trạng thái.
- Không thêm `--force` và không tắt nguồn cưỡng bức để kết thúc bài thực hành.

Không dùng `set-default rescue.target` hay `set-default emergency.target` cho một lần bảo trì: đó là thay đổi đích khởi động được lưu, không phải thao tác thoát.

Sau khi đăng nhập lại, kiểm tra target mặc định bằng `systemctl get-default`, xem `systemctl --failed` và thử chức năng thực tế cần phục hồi. Máy trạm cần kiểm tra đăng nhập và ứng dụng; máy chủ cần kiểm tra dịch vụ, truy cập mạng và kiểm tra sức khỏe ứng dụng. Một màn hình đăng nhập hiện ra chưa đủ chứng minh sự cố đã được xử lý.

Nếu cùng lỗi lại đưa máy về emergency, dừng vòng lặp reboot và đối chiếu log với thay đổi vừa thực hiện.

## 10. Một bài thực hành VM an toàn

### Đề bài

Bạn có một VM Ubuntu LTS dùng GRUB, do bạn sở hữu. VM đang boot bình thường, không có dữ liệu quan trọng, đã tắt sạch để tạo snapshot. Bạn có console hypervisor, quyền quản trị và các thông tin xác thực cần thiết theo chính sách VM.

**Nhiệm vụ:** vào recovery mode, quan sát trạng thái thực tế rồi boot lại bình thường. Không tạo lỗi giả, không sửa tài khoản, không sửa cấu hình, không cài gói và không chạy công cụ sửa filesystem.

### Các bước thực hiện

1. Mở console, bật VM và vào menu GRUB theo mục 4.
2. Chọn **Advanced options for Ubuntu**, rồi chọn kernel tương ứng có **(recovery mode)**.
3. Chọn shell root chỉ khi được phép. Hoàn tất mọi yêu cầu xác thực hoặc giải mã. Nếu bị từ chối, dừng bài và ghi lại thông báo; không tìm cách vượt qua.
4. Chạy các lệnh quan sát trong mục 7. Không thêm lệnh remount, mount hàng loạt hoặc lệnh sửa dữ liệu.
5. Ghi kết quả vào ghi chép bên ngoài VM:

| Cần ghi | Giá trị quan sát |
| --- | --- |
| Kernel đã chọn | Tên mục trong GRUB |
| Root filesystem | SOURCE, FSTYPE, có `ro` hay `rw` |
| `/home` có mount riêng không? | Có dòng mount khớp chính xác hay không |
| Trạng thái hệ thống và các target active | Kết quả thực tế, không đoán trước |
| Unit lỗi hoặc log đáng chú ý | Tên/thông báo, hoặc ghi không phát hiện |
| Có sửa dữ liệu/cấu hình không? | Phải là không |

6. Từ shell root hợp lệ, chạy `systemctl reboot`.
7. Để VM boot bằng mục Ubuntu thông thường, đăng nhập lại và xác minh hoạt động như trước.

### Tự đối chiếu

- **Đạt:** đã nhận diện đúng môi trường, ghi được trạng thái mount và target, không sửa dữ liệu/cấu hình, VM boot lại bình thường.
- **Dừng an toàn:** không vào được vì thiếu quyền hay xác thực. Đây không phải lý do để hạ mức bảo mật.
- **Không kết luận máy hỏng:** một kết quả khác dự đoán, chẳng hạn root đang `rw`, cần được giải thích từ đường vào và cấu hình thực tế.
- **Không khẳng định không có ghi đĩa:** boot và ghi log vẫn có thể tạo dữ liệu; “chỉ quan sát” ở đây nghĩa là người học không chủ động sửa dữ liệu hay cấu hình.

Bài thực hành chỉ dùng recovery mode. Hai cách vào target ở mục 5 và 6 là kiến thức lựa chọn cho tình huống bảo trì có ủy quyền, không phải yêu cầu phải thử tiếp trên cùng VM.

## 11. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách xử lý đúng |
| --- | --- |
| Recovery luôn chính là rescue target | Phân biệt đường vào của Ubuntu và trạng thái systemd thực tế |
| Emergency luôn bảo vệ đĩa bằng chế độ chỉ đọc | Kiểm tra mount; không suy từ tên chế độ |
| Còn SSH thì cứ chuyển target từ xa | Chuẩn bị console và chấp nhận mất phiên trước |
| Mật khẩu sudo chắc chắn đăng nhập được shell bảo trì | Tuân theo cơ chế xác thực của máy; dừng khi không được phép |
| Không thấy `/home` mount riêng nghĩa là dữ liệu bị mất | Kiểm tra cấu trúc mount và nguồn dữ liệu trước khi kết luận |
| Vào được shell tức là đã sửa xong | Chẩn đoán, sửa có kiểm soát và kiểm chứng chức năng sau boot |
| Máy cứ quay về emergency thì reboot tiếp | Thu thập lỗi nền tảng còn tồn tại, không lặp lại vô ích |

## Kết luận

Chọn recovery khi cần lối vào công cụ cứu hộ của Ubuntu; chọn rescue khi cần nền hệ thống cơ bản; chọn emergency khi cần môi trường ít phụ thuộc hơn. Dù đi đường nào, quy trình vẫn là: **có ủy quyền → có console và phương án quay lui → xác thực hợp lệ → quan sát trạng thái thực tế → sửa đúng phạm vi nếu cần → boot lại và kiểm chứng**.

