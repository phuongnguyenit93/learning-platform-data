# Tham số kernel trong GRUB và cách áp dụng cấu hình an toàn

Khi Ubuntu khởi động, bootloader có thể truyền cho nhân một chuỗi tham số để chọn thiết bị gốc, điều chỉnh log hoặc thay đổi hành vi của thành phần phần cứng. Một tham số có ích khi chẩn đoán cũng có thể gây lỗi nếu được giữ lâu dài, áp dụng sai kernel hoặc làm mất thông tin cần cho khởi động.

Bài học thuộc chương Khởi động hệ thống của module OPERATING_SYSTEM_LINUX. Nội dung dùng Ubuntu có GRUB để thực hành hai cấp thay đổi: thử một lần từ menu, sau đó lưu cấu hình nguồn và tạo lại cấu hình GRUB khi đã có căn cứ. Mục tiêu là kiểm chứng được tham số đang dùng và luôn có đường hoàn tác.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt tham số trên dòng nạp kernel với thiết lập giao diện GRUB.
- Thử tham số cho một lần boot mà không sửa cấu hình lưu trên đĩa.
- Sửa đúng nguồn cấu hình và dùng `update-grub` trên Ubuntu.
- Đối chiếu cấu hình nguồn, cấu hình đã sinh và `/proc/cmdline`.
- Hoàn tác một tham số gây lỗi mà không thay đổi bảng phân vùng hoặc cài lại bootloader ngoài nhu cầu.

## 1. Tham số đi từ đâu tới đâu?

Trong một mục GRUB thông thường, có lệnh nạp ảnh kernel và các đối số đi kèm. Sau đó bootloader nạp initramfs theo mục tương ứng và chuyển điều khiển cho nhân.

Ví dụ khái niệm:

```text
linux /boot/vmlinuz-... root=UUID=... ro quiet splash
      │                 └───────── các đối số đi kèm ───┘
      └─ ảnh kernel được nạp
```

Dòng thực tế có thể dùng đường dẫn hoặc tên lệnh khác theo nền tảng. Những đoạn `...` chỉ minh họa, không được nhập vào cấu hình thật.

Một số đối số được kernel xử lý trực tiếp; một số được initramfs hoặc thành phần không gian người dùng đọc. Vì vậy, gọi chung là “kernel command line” không có nghĩa mọi từ trên dòng đó đều do cùng một bộ phận xử lý.

```text
Nguồn cấu hình trên đĩa
      → công cụ sinh cấu hình GRUB
      → mục boot được chọn
      → chỉnh sửa tạm tại menu nếu có
      → chuỗi tham số của lần boot hiện tại
```

Khi cần đọc chuỗi của lần boot đang chạy:

```bash
cat /proc/cmdline
```

Đây là nơi Linux cung cấp các đối số khởi động, không phải một tệp để sửa rồi mong lần boot hiện tại thay đổi. [Hướng dẫn proc_cmdline(5)](https://man7.org/linux/man-pages/man5/proc_cmdline.5.html).

## 2. Đọc một số tham số theo đúng phạm vi

| Dạng tham số | Vai trò cần hiểu |
| --- | --- |
| `root=...` | Chỉ định đích gốc để quá trình boot sử dụng theo cơ chế tương ứng |
| `ro` hoặc `rw` | Liên quan trạng thái gắn hệ thống tệp gốc trong luồng khởi động |
| `quiet` | Giảm phần lớn thông báo kernel khi boot |
| `loglevel=...` | Điều chỉnh ngưỡng log kernel hiển thị trên console |
| `printk.time=1` | Yêu cầu kèm thông tin thời gian trong dòng log printk theo hỗ trợ của kernel |
| `ten_module.tham_so=...` | Tham số cho thành phần/module tương ứng khi được hỗ trợ |

Cú pháp, giá trị và khả năng hỗ trợ phải được tra theo đúng kernel/thành phần. Tham khảo [danh mục tham số kernel Linux](https://docs.kernel.org/admin-guide/kernel-parameters.html).

`splash` thường liên quan màn hình khởi động đồ họa trong hệ Ubuntu, không phải cùng cơ chế với `quiet`. Gỡ hai từ để quan sát log không đồng nghĩa đã sửa nguyên nhân máy boot chậm.

Không coi mọi tham số có thể thay nhau hoặc có hiệu lực trên mọi máy. Một lựa chọn dành cho driver chưa được sử dụng có thể không thay đổi triệu chứng. Một tham số không được hỗ trợ có thể bị bỏ qua hoặc được thành phần khác diễn giải; nó hiện trong `/proc/cmdline` chưa tự chứng minh đã tác động như mong muốn.

### Tránh tích lũy các mẹo không rõ mục đích

Không thêm đồng loạt những lựa chọn như tắt ACPI, tắt cơ chế bảo vệ hoặc vô hiệu hóa driver chỉ vì một bài diễn đàn từng khắc phục máy khác. Một lần thử nên có một giả thuyết, một thay đổi nhỏ và một tiêu chí kiểm tra.

Đặc biệt, không sửa `root=`, UUID hoặc các đối số mở khóa mã hóa trong bài học về hiển thị log. Đó là dữ kiện thiết yếu của luồng boot; thay nhầm có thể khiến máy không tìm thấy hệ thống gốc.

Không đặt mật khẩu hoặc token trong kernel command line. Chuỗi có thể xuất hiện trong tệp trạng thái, log và báo cáo hỗ trợ.

## 3. Thử một lần và lưu lâu dài khác nhau

| Cách thay đổi | Có lưu vào cấu hình nguồn không? | Khi nào dùng? |
| --- | --- | --- |
| Sửa mục tại menu GRUB | Không, chỉ áp dụng lần boot được sửa | Thử nghiệm hoặc bỏ tạm một tham số gây lỗi |
| Sửa nguồn rồi chạy `update-grub` | Có, cho những mục được sinh từ nguồn đó | Cấu hình đã được kiểm chứng và có lý do giữ |
| Sửa trực tiếp `/boot/grub/grub.cfg` | Dễ bị lần sinh cấu hình sau ghi lại | Không phải cách quản lý thông thường của bài này |

Ubuntu sử dụng cấu hình sinh tự động cho GRUB, với các tệp nguồn và script xây dựng mục boot. Biết tệp nào là đầu vào giúp thay đổi còn tồn tại qua các lần cập nhật phù hợp. [Giới thiệu GRUB2 của Ubuntu](https://ubuntu.com/os/docs/latest/explanation/system-management/boot-process/about-grub2/).

Trong bài này, không chạy `grub-install` để đổi một đối số. Tạo lại menu từ cấu hình nguồn và cài lại bootloader là hai nhiệm vụ khác nhau.

## 4. Chuẩn bị trước một lần thử

Dùng VM Ubuntu lab có GRUB, console truy cập được và snapshot đã kiểm chứng. Nếu thực hành trên máy thật, cần biết cách vào boot menu, giữ thông tin mở khóa đĩa và có đường phục hồi phù hợp.

Ghi nền:

```bash
hostname
uname -r
cat /proc/cmdline
```

Ghi thêm mục GRUB sẽ chọn, triệu chứng muốn quan sát và kết quả mong đợi. Giữ bản ghi ở nơi không mất khi quay snapshot.

Kiểm tra rằng môi trường thực sự dùng GRUB theo luồng của bài. Một số ảnh cloud hoặc hệ có bootloader khác không lấy cấu hình từ `/etc/default/grub`; trong trường hợp đó phải dùng quy trình của môi trường, không tạo tệp mới để ép nó giống ví dụ.

Nếu menu bị ẩn, cách gọi menu phụ thuộc firmware và cấu hình. Trên Ubuntu PC thông thường có thể thử giữ Shift ở đường BIOS hoặc nhấn Esc vào thời điểm phù hợp ở đường UEFI. Trong VM, bàn phím cần được chuyển vào console trước giai đoạn đó. Không có một phím và một thời điểm bảo đảm cho mọi nền tảng.

Nếu menu được bảo vệ bằng mật khẩu, dùng tài khoản được cấp quyền hoặc môi trường lab riêng. Bài không yêu cầu vô hiệu hóa bảo vệ menu.

## 5. Thử một lần từ menu GRUB

### Chọn thay đổi ít ảnh hưởng để học cơ chế

Bài thực hành dùng `printk.time=1`, chỉ liên quan cách hiển thị thời gian của log kernel. Đây không phải tham số sửa hiệu năng hoặc phần cứng. Trước tiên xem `/proc/cmdline` và ghi nếu tham số đã hiện diện.

Nếu nó đã có giá trị mong muốn, không thêm bản thứ hai; có thể quan sát quy trình sẵn có hoặc dùng thử việc bỏ `quiet` trong một lần boot khi từ đó có mặt. Tránh tạo nhiều giá trị trùng tên rồi đoán giá trị nào sẽ thắng.

### Các bước thao tác

1. Khởi động lại VM và hiện menu GRUB.
2. Chọn mục Ubuntu bình thường sẽ thử, chưa bấm Enter để boot.
3. Nhấn `e` để mở phần chỉnh sửa của mục.
4. Tìm dòng bắt đầu bằng lệnh nạp Linux, thường là `linux`. Dòng dài có thể xuống hàng hiển thị; cần giữ nguyên các nội dung gốc.
5. Thêm một dấu cách và `printk.time=1` vào phần đối số của dòng đó, nếu chưa có lựa chọn trùng cần xử lý.
6. Giữ nguyên dòng `initrd` và các đối số xác định đĩa gốc.
7. Dùng phím boot được hướng dẫn ở cuối màn hình, thường là Ctrl+X hoặc F10.

Đây là sửa đổi trong bộ nhớ của mục được chọn. Thoát bằng Esc trước khi boot thường giúp quay lại menu và bỏ chỉnh sửa tạm; luôn đọc hướng dẫn phím trên màn hình đang dùng.

### Sau khi vào Ubuntu

```bash
uname -r
cat /proc/cmdline
```

Tìm `printk.time=1` trong chuỗi. Sau đó xem log kernel để quan sát:

```bash
sudo journalctl -k -b --no-pager
```

Giao diện journal có định dạng riêng, còn kernel cũng có thể đã bật thời gian log theo mặc định. Vì vậy, không thấy một khác biệt hình thức rõ rệt chưa đủ để nói tham số chưa được truyền. Tách việc “chuỗi có đối số” với “tác dụng hiển thị quan sát được”.

Khởi động lại lần nữa và chọn cùng mục mà **không sửa**. Đối chiếu `/proc/cmdline` với nền đã ghi. Đối số chỉ được thêm tại menu không trở thành cấu hình vĩnh viễn.

## 6. Đọc nguồn cấu hình GRUB trên Ubuntu

Các vị trí thường liên quan:

| Vị trí | Vai trò |
| --- | --- |
| `/etc/default/grub` | Thiết lập nguồn ở dạng biến cho quá trình sinh menu |
| `/etc/default/grub.d/*.cfg` nếu có | Cấu hình bổ sung có thể ảnh hưởng hoặc ghi đè một số giá trị |
| `/etc/grub.d/` | Các script sinh mục và cấu trúc menu |
| `/boot/grub/grub.cfg` | Kết quả được sinh để GRUB sử dụng theo bố cục hệ thống |

Quan sát các khai báo đang có:

```bash
grep -n '^GRUB_CMDLINE_LINUX' /etc/default/grub
```

Nếu có thư mục bổ sung, xem danh sách trước:

```bash
ls -l /etc/default/grub.d
```

Không thấy thư mục này có thể là bình thường trên một bản cài. Nếu tồn tại các tệp cấu hình, đọc giá trị có liên quan trước khi sửa vì một khai báo ở nơi khác có thể làm kết quả khác với dòng bạn vừa thay.

### Hai biến thường gặp

| Biến | Phạm vi cơ bản |
| --- | --- |
| `GRUB_CMDLINE_LINUX` | Đối số được thêm cho các mục Linux được tạo theo cơ chế tương ứng |
| `GRUB_CMDLINE_LINUX_DEFAULT` | Đối số bổ sung cho mục Linux bình thường; thường không áp dụng cùng cách cho recovery |

Các script và bản GRUB thực tế quyết định chi tiết mục được sinh. Đối với thay đổi hiển thị thử nghiệm của bài này, không cần đưa nó vào mọi mục recovery. [Các biến cấu hình đơn giản trong tài liệu GRUB](https://www.gnu.org/software/grub/manual/grub/grub.pdf).

Các lựa chọn `GRUB_TIMEOUT` hoặc `GRUB_DEFAULT` điều khiển hành vi menu và lựa chọn mặc định; chúng không tự là tham số của kernel. Không đặt chúng vào dòng `linux` để mong đổi thời gian chờ GRUB.

## 7. Lưu cấu hình sau khi đã thử thành công

Phần này chỉ dành cho VM lab muốn kiểm chứng thay đổi qua nhiều lần khởi động. Trên máy vận hành, chỉ lưu khi còn nhu cầu thực sự và đã đánh giá tác động.

### Bước 1: sao lưu nguồn và ghi đường dẫn

```bash
grub_backup="/etc/default/grub.backup-$(date +%Y%m%d-%H%M%S)"
sudo cp -a -- /etc/default/grub "$grub_backup"
printf 'Ban sao nguon: %s\n' "$grub_backup"
```

Ghi đường dẫn vừa in ra hồ sơ ngoài phiên shell. Biến `grub_backup` không tự tồn tại sau khi khởi động lại. Không dùng một tên backup cố định rồi ghi đè bản duy nhất của trạng thái gốc nhiều lần.

Nếu thay đổi liên quan tệp bổ sung, sao lưu cả đúng tệp đó và ghi nhận vai trò của nó. Không sao chép một cấu hình từ máy khác lên máy hiện tại để thay cho việc sửa có mục đích.

### Bước 2: chỉnh đúng dòng nguồn

```bash
sudoedit /etc/default/grub
```

Giữ nguyên các đối số hiện có; chỉ thêm tham số đã thử vào giá trị phù hợp. Ví dụ **chỉ khi giá trị ban đầu đúng là `quiet splash`**:

```text
Trước: GRUB_CMDLINE_LINUX_DEFAULT="quiet splash"
Sau:   GRUB_CMDLINE_LINUX_DEFAULT="quiet splash printk.time=1"
```

Hai dòng trên là minh họa trước/sau, không phải hai khai báo cần cùng ghi vào tệp. Trên Ubuntu Server hoặc máy có tùy biến, giá trị ban đầu có thể khác; không thay toàn bộ bằng chuỗi của ví dụ.

Dùng dấu nháy thẳng và giữ cú pháp biến hợp lệ. Không để dấu nháy cong được sao chép từ tài liệu định dạng hoặc tạo một khai báo thứ hai trùng biến ở cuối tệp.

### Bước 3: kiểm tra cú pháp nguồn và thay đổi

```bash
sudo sh -n /etc/default/grub
```

Lệnh kiểm tra cú pháp shell mà không thực thi tệp. Nếu báo lỗi, sửa hoặc phục hồi nguồn trước khi làm tiếp. Kết quả không lỗi chỉ nói cú pháp nguồn hợp lệ; nó không chứng minh tham số kernel đúng ý nghĩa.

Dùng bản backup đã ghi để đối chiếu chỉ thay điều dự định. Không chạy `source /etc/default/grub` như một phép thử cần thiết của bài.

### Bước 4: tạo lại cấu hình

```bash
sudo update-grub
```

Trên Ubuntu dùng luồng GRUB này, lệnh là lớp gọi việc tạo cấu hình bằng `grub-mkconfig` vào `/boot/grub/grub.cfg`. [Hướng dẫn update-grub(8)](https://manpages.debian.org/bookworm/grub2-common/update-grub.8.en.html).

Đọc toàn bộ kết quả và xác nhận thao tác hoàn tất. Nếu báo lỗi cú pháp hoặc không thể ghi cấu hình, không coi việc sửa nguồn là thành công và không reboot theo thói quen.

Có thể kiểm tra cú pháp GRUB đã sinh:

```bash
sudo grub-script-check /boot/grub/grub.cfg
```

Công cụ kiểm tra cú pháp script GRUB, không kiểm tra thiết bị có tồn tại, driver có tương thích hoặc kernel có boot được. [Hướng dẫn grub-script-check(1)](https://manpages.debian.org/bookworm/grub-common/grub-script-check.1.en.html).

### Bước 5: khởi động lại và đối chiếu

Sau khi các bước tạo cấu hình thành công và có đường phục hồi, reboot rồi chọn mục đã dự định. Trong Ubuntu:

```bash
uname -r
cat /proc/cmdline
```

Đối chiếu đối số và phép kiểm tra chức năng. Một cấu hình đã xuất hiện trong tệp nguồn chưa phải bằng chứng kernel hiện tại đã nhận nó; phải khởi động qua mục mới để xác minh.

## 8. Hoàn tác thay đổi

### Khi hệ vẫn khởi động được

Mở lại đúng nguồn đã sửa, bỏ riêng đối số thêm cho bài hoặc khôi phục đúng bản backup đã ghi nếu không có thay đổi khác cần giữ. Kiểm tra lại cú pháp, chạy `update-grub`, kiểm tra kết quả rồi reboot.

Không phục hồi toàn bộ tệp từ bản cũ nếu sau mốc đó đã có các thay đổi hợp lệ khác mà bạn vẫn cần giữ. Khi đó, chỉnh có chọn lọc và đối chiếu từng phần.

Sau boot, xem `/proc/cmdline` để xác nhận đối số thử đã mất hoặc trở về giá trị nền. Giữ hồ sơ hoàn tác và kết quả kiểm tra.

### Khi tham số lưu lâu dài làm máy không vào hệ

Nếu vẫn vào được GRUB:

1. Chọn mục cần boot và nhấn `e`.
2. Bỏ tạm chính đối số gây lỗi trên dòng `linux`, giữ các dữ kiện gốc khác.
3. Boot một lần bằng các phím được hướng dẫn.
4. Sau khi vào hệ, sửa nguồn lưu lâu dài và chạy lại `update-grub`.

Sửa tạm tại menu giúp vượt qua một lần boot; nếu quên sửa nguồn, lần sau lỗi có thể trở lại. Nếu thay đổi nằm trong `GRUB_CMDLINE_LINUX`, recovery cũng có thể mang đối số đó; không mặc định recovery luôn miễn nhiễm với mọi sửa đổi.

Nếu GRUB hoặc đĩa không còn truy cập được, đây có thể là lỗi ngoài một đối số. Dùng snapshot VM hoặc quy trình phục hồi phù hợp đã chuẩn bị. Không format ESP hay chuyển GPT/MBR để xử lý một tham số kernel.

## 9. Khi tham số không xuất hiện hoặc không có tác dụng

| Hiện tượng | Hướng kiểm tra |
| --- | --- |
| Nguồn đã sửa nhưng `/proc/cmdline` chưa đổi | Đã chạy `update-grub`, đã reboot và chọn đúng mục chưa? |
| Chạy `update-grub` thành công nhưng vẫn khác dự kiến | Tệp bổ sung ghi đè, menu tùy chỉnh, boot từ ổ khác hoặc bootloader khác |
| Tham số hiện hai lần | Có khai báo trùng trong nhiều nguồn hoặc vừa lưu vừa thêm ở menu |
| Đối số có trong chuỗi nhưng triệu chứng không đổi | Tham số có được kernel/thành phần hỗ trợ, đúng thiết bị và đúng giá trị không? |
| Chỉ có tác dụng ở một lần boot | Có thể mới chỉnh tạm trong menu |
| `sh -n` đạt nhưng `update-grub` lỗi | Cần xem script sinh cấu hình, trạng thái mount, dung lượng hoặc lỗi được báo |

Đừng giả định “tham số sau luôn thắng” cho mọi loại. Quy tắc xử lý phụ thuộc thành phần; loại bỏ trùng và tham khảo tài liệu thay vì dựa vào thứ tự một cách máy móc.

Không chuyển sang thay đổi hàng loạt driver khi phép kiểm tra đầu tiên cho thấy máy đang boot một kernel hoặc mục GRUB khác với dự định. Xác định đúng chuỗi thực thi trước giúp thu hẹp điều cần sửa.

## 10. Tự luyện và tự đối chiếu

### Đề bài

Xét ba trường hợp độc lập:

1. Người học sửa `GRUB_CMDLINE_LINUX_DEFAULT`, không chạy `update-grub`, rồi reboot và không thấy đối số mới.
2. Một tham số được thêm bằng phím `e` làm máy boot được. Người học kết luận nó sẽ tồn tại sau cập nhật kernel.
3. Sau khi thêm một lựa chọn phần cứng, máy không vào hệ. Người học bỏ nó tại menu, vào được Ubuntu rồi chỉ đăng xuất.

Với mỗi trường hợp, giải thích trạng thái hiện tại và bước còn thiếu. Sau đó viết một phiếu thay đổi cho bài log gồm đối số thử, lý do, nền ban đầu, phép kiểm tra và cách hoàn tác.

### Gợi ý tự đối chiếu

1. Nguồn chưa được đưa vào cấu hình GRUB đã sinh theo luồng thông thường. Cần kiểm tra nguồn, tạo cấu hình thành công rồi boot qua mục tương ứng.
2. Chỉnh tại menu chỉ có hiệu lực cho lần boot đó. Muốn giữ phải sửa đúng nguồn, tạo lại cấu hình và kiểm chứng qua lần khởi động sau.
3. Nguồn trên đĩa vẫn có lựa chọn gây lỗi, nên lần boot tiếp theo có thể lỗi lại. Cần bỏ đối số khỏi nguồn, tạo lại menu và xác minh.

Phiếu thay đổi tốt nêu được một giả thuyết và một cách quay về. `/proc/cmdline` chứng minh đầu vào của lần boot, còn phép kiểm tra chức năng chứng minh tác động thực tế. Dùng cả hai trước khi quyết định giữ một tham số trong cấu hình Ubuntu lâu dài.