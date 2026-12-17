# Quản lý khởi động kép Ubuntu và Windows

## Mục tiêu và phạm vi

Một máy đã cài Ubuntu và Windows vẫn cần được quản lý sau khi cài đặt: chọn hệ điều hành mặc định, giữ thời gian chờ đủ để thao tác, kiểm tra lại sau cập nhật và phân biệt mất menu với mất khả năng khởi động. Bài này tập trung vào những công việc đó trên máy trạm Ubuntu. Với máy chủ, chỉ thực hiện thay đổi khởi động khi có cửa sổ bảo trì và phương tiện truy cập console phù hợp.

Sau bài học, bạn có thể:

- Phân biệt menu của firmware với menu GRUB và Windows Boot Manager.
- Thu thập trạng thái khởi động mà chưa ghi thay đổi lên cấu hình.
- Chỉnh cách hiển thị menu GRUB và kiểm tra kết quả có phương án hoàn tác.
- Chẩn đoán trường hợp Windows không xuất hiện trong GRUB hoặc máy tự vào Windows sau cập nhật.
- Chuẩn bị cho BitLocker, Fast Startup và các tình huống cần phương tiện cứu hộ.

Các ví dụ chính sử dụng Ubuntu và Windows đã hoạt động trên máy UEFI. Không thực hành chia lại phân vùng, chuyển GPT/MBR hoặc cài lại hệ điều hành trong bài này. Máy Legacy BIOS cần quy trình phù hợp với cách cài hiện có; không áp dụng lệnh quản lý biến UEFI cho máy đó.

## 1. Có hai nơi quyết định hệ điều hành sẽ chạy

Trên một máy UEFI điển hình, đường khởi động có thể được hình dung như sau:

```text
Bật máy
  |
  +-- Firmware UEFI chọn một mục khởi động
        |
        +-- ubuntu --> bộ nạp Ubuntu --> GRUB
        |                                |
        |                                +-- Ubuntu
        |                                +-- Windows Boot Manager, nếu có mục tương ứng
        |
        +-- Windows Boot Manager --> Windows
```

Đường đi thực tế phụ thuộc cách cài và chính sách bảo mật. Ubuntu có thể đi qua shim trước GRUB khi dùng Secure Boot. Trọng tâm ở đây là xác định máy đã đi qua nhánh nào, thay vì giả định mọi máy đều có cùng menu.

| Thành phần | Nó quyết định điều gì? | Ví dụ thao tác đúng tầng |
|---|---|---|
| Menu khởi động một lần của firmware | Chọn mục UEFI cho lần bật máy này | Chọn trực tiếp Windows Boot Manager để kiểm tra Windows |
| Thứ tự khởi động của firmware | Mục UEFI nào được thử trước khi khởi động bình thường | Đưa mục Ubuntu đã kiểm chứng lên trước nếu muốn vào GRUB |
| Menu GRUB | Chọn mục trong cấu hình GRUB sau khi GRUB đã chạy | Chọn Ubuntu hoặc chuyển tiếp sang bộ nạp Windows |
| Windows Boot Manager | Thực hiện nhánh khởi động của Windows | Tiếp tục khởi động Windows theo cấu hình của Windows |

Nếu firmware chọn thẳng Windows Boot Manager, đổi `GRUB_TIMEOUT` sẽ không khiến máy hiện GRUB: máy chưa chạy đến GRUB. Ngược lại, nếu GRUB đã xuất hiện nhưng không có Windows, đổi thứ tự firmware không tự tạo một mục Windows trong GRUB.

Ubuntu dùng GRUB để hỗ trợ lựa chọn hệ điều hành và các mục khởi động. Có thể tham khảo mô tả kiến trúc tại [tài liệu About GRUB2 của Ubuntu](https://ubuntu.com/os/docs/latest/explanation/system-management/boot-process/about-grub2/).

### ESP là tài nguyên cần nhận diện, không phải phân vùng để xóa thử

ESP, viết đầy đủ là EFI System Partition, chứa các tệp phục vụ khởi động UEFI. Một ESP có thể chứa thư mục của cả Ubuntu và Microsoft; một máy có nhiều đĩa cũng có thể có nhiều ESP. Không suy ra chỉ có một ESP từ việc nhìn thấy `/boot/efi` trong Ubuntu.

Xóa thư mục `EFI/Microsoft`, định dạng ESP hoặc xóa mục firmware để “dọn menu” có thể làm mất một đường khởi động đang dùng được. Việc không thấy Windows trong GRUB không phải bằng chứng đủ để sửa hoặc xóa ESP.

## 2. Chuẩn bị trước một thay đổi khởi động

Hãy bắt đầu bằng việc xác nhận khả năng quay lại hệ thống:

1. Sao lưu dữ liệu cần giữ trên cả hai hệ điều hành bằng phương tiện độc lập với ổ đang thao tác.
2. Biết cách mở menu khởi động một lần và màn hình cấu hình firmware của đúng mẫu máy. Phím và tên menu khác nhau theo nhà sản xuất.
3. Có phương tiện cứu hộ phù hợp cho Ubuntu và Windows; biết cách khởi động chúng theo cùng chế độ firmware với hệ đã cài.
4. Ghi lại mục đang dùng, thứ tự hiện tại và thay đổi dự định thực hiện.
5. Nếu Windows được mã hóa, kiểm tra khả năng lấy khóa khôi phục trước khi thay đổi đường khởi động hoặc thiết lập bảo mật.

Một bản ghi tối thiểu có thể gồm:

| Dữ kiện | Ví dụ cách ghi |
|---|---|
| Chế độ Ubuntu hiện tại | UEFI, kiểm tra trong hệ đang chạy |
| Chế độ Windows | UEFI, kiểm tra BIOS Mode trong System Information |
| Đường vào Ubuntu đã thử | Menu firmware → ubuntu → Ubuntu |
| Đường vào Windows đã thử | Menu firmware → Windows Boot Manager → Windows |
| Mục mặc định mong muốn | Ubuntu qua GRUB, hoặc Windows trực tiếp |
| Bản sao cấu hình | Đường dẫn bản sao `/etc/default/grub` và thời điểm tạo |
| Cách hoàn tác | Chọn lại mục firmware cũ; khôi phục cấu hình GRUB đã sao lưu |

Không đưa khóa khôi phục, mật khẩu hoặc thông tin đăng nhập vào bản ghi thực hành dùng để chia sẻ.

### BitLocker cần được chuẩn bị riêng

Windows có thể yêu cầu khóa khôi phục BitLocker khi trạng thái bảo mật hoặc phần cứng thay đổi. Trước khi sửa cấu hình có liên quan, xác nhận bạn lấy được khóa từ nơi lưu phù hợp, kể cả khi máy đang thao tác không vào Windows được. Nếu xuất hiện màn hình recovery, dùng key ID trên màn hình để tìm đúng khóa; không chọn một khóa chỉ vì nó nằm trong cùng tài khoản. Hướng dẫn chính thức có tại [Microsoft: tìm khóa khôi phục BitLocker](https://support.microsoft.com/en-us/windows/security/encryption/find-your-bitlocker-recovery-key).

Khóa BitLocker không phải mật khẩu Ubuntu, mật khẩu mã hóa Linux hay mật khẩu đăng ký MOK. Với thiết bị do tổ chức quản lý, thực hiện theo quy trình của tổ chức. Không tắt mã hóa hoặc Secure Boot chỉ để làm menu dễ xử lý hơn.

## 3. Thu thập trạng thái bằng thao tác chỉ đọc

Chạy các lệnh dưới đây trong Ubuntu đã cài trên máy cần khảo sát. Nếu đang dùng USB live, kết quả phản ánh phiên live và các thiết bị đang gắn; `/boot/efi` của phiên đó chưa chắc là ESP mà hệ Ubuntu đã cài sử dụng.

### 3.1. Xác định chế độ khởi động của phiên Ubuntu

```bash
if [ -d /sys/firmware/efi ]; then
    printf 'Phiên Ubuntu hiện tại chạy theo UEFI\n'
else
    printf 'Không thấy môi trường UEFI trong phiên hiện tại\n'
fi
```

Kết quả này mô tả phiên đang chạy, không tự chứng minh Windows đã được cài theo cùng chế độ. Trong Windows, mở System Information bằng `msinfo32` và kiểm tra trường BIOS Mode. Nếu hai hệ dùng hai chế độ khác nhau, dừng việc sửa menu theo ví dụ UEFI này để lập phương án phù hợp; không tự đổi bảng phân vùng hoặc bật tắt CSM như một phép thử.

### 3.2. Nhận diện ổ đĩa và điểm gắn ESP

```bash
lsblk -o NAME,MODEL,SERIAL,SIZE,TYPE,FSTYPE,PARTTYPE,MOUNTPOINTS
findmnt --mountpoint /boot/efi
```

Đối chiếu kích thước, model, số sê-ri, kiểu phân vùng và điểm gắn. Phân vùng NTFS không đồng nghĩa chắc chắn là phân vùng Windows đang dùng; máy có thể có nhiều phân vùng dữ liệu hoặc nhiều bản cài.

Nếu `findmnt` không trả về điểm gắn, ghi nhận điều đó và kiểm tra ngữ cảnh máy. Không tự chọn một phân vùng FAT rồi gắn vào `/boot/efi` để tiếp tục. Nếu cần chia sẻ đầu ra, cân nhắc che số sê-ri thiết bị.

### 3.3. Đọc các mục UEFI

Nếu máy đang chạy UEFI và đã có `efibootmgr`:

```bash
sudo efibootmgr -v
```

Ví dụ minh họa, không dùng các mã này làm đầu vào cho máy thật:

```text
BootCurrent: 0003
BootOrder: 0003,0001,2001
Boot0001* Windows Boot Manager ...
Boot0003* ubuntu ...
Boot2001* EFI USB Device ...
```

`BootCurrent` là mục đã dùng cho phiên hiện tại; `BootOrder` là thứ tự thử các mục. Nếu có `BootNext`, nó chọn mục ưu tiên cho một lần khởi động kế tiếp và được firmware bỏ sau khi dùng. Ý nghĩa các trường và tùy chọn có trong [trang hướng dẫn efibootmgr](https://manpages.debian.org/bookworm/efibootmgr/efibootmgr.8.en.html).

Tên `ubuntu` có thể trùng giữa nhiều bản cài. Đọc thông tin chi tiết của mục và đối chiếu với ổ/phân vùng thực tế trước khi chọn. Nếu lệnh không có hoặc báo không truy cập được EFI variables, không kết luận rằng Windows hay ổ đĩa đã mất. Ghi lại lỗi; kiểm tra chế độ khởi động và môi trường hiện tại trước.

### 3.4. Đọc cấu hình đầu vào của GRUB

```bash
sudo sed -n '1,220p' /etc/default/grub
sudo ls -ld /etc/default/grub.d
```

Nếu thư mục `/etc/default/grub.d` tồn tại, liệt kê và đọc những tệp `.cfg` liên quan đến biến bạn định sửa. Các tệp bổ sung có thể đặt lại giá trị sau cấu hình chính; cần hiểu nguồn thiết lập thay vì chỉ thêm một dòng ở cuối `/etc/default/grub`.

Có thể tìm các biến liên quan bằng:

```bash
sudo grep -nE '^[[:space:]]*GRUB_(DEFAULT|SAVEDEFAULT|TIMEOUT|TIMEOUT_STYLE|DISABLE_OS_PROBER)=' /etc/default/grub
```

Không có kết quả không đồng nghĩa cấu hình hỏng: một giá trị có thể được lấy từ mặc định hoặc một tệp bổ sung. Những dòng bắt đầu bằng `#` là chú thích, không phải phép gán đang có hiệu lực.

## 4. Chọn hệ mặc định ở đúng tầng

### 4.1. Thử menu firmware trước

Trước khi đổi mặc định lâu dài, dùng menu khởi động một lần:

1. Lưu công việc và khởi động lại.
2. Chọn mục Ubuntu đã nhận diện; xác nhận vào được Ubuntu.
3. Khởi động lại, chọn Windows Boot Manager đã nhận diện; xác nhận vào được Windows.
4. Ghi kết quả riêng cho từng đường đi.

Việc Windows vào được trực tiếp là bằng chứng hữu ích để khoanh vùng lỗi menu GRUB. Nó chưa bảo đảm đường chuyển tiếp từ GRUB sang Windows cũng hoạt động; đường đó cần thử riêng nếu bạn muốn sử dụng.

### 4.2. Đặt thứ tự lâu dài

Trong màn hình cấu hình UEFI, đưa mục đã kiểm chứng lên trước theo nhu cầu:

- Muốn mở menu GRUB hằng ngày: ưu tiên mục Ubuntu phù hợp, rồi cấu hình menu GRUB.
- Muốn vào Windows trực tiếp hằng ngày: ưu tiên Windows Boot Manager, dùng menu firmware để chọn Ubuntu khi cần.

Ghi lại thứ tự trước và sau khi đổi. Giữ các mục còn cần cho cứu hộ hoặc khởi động mạng theo chính sách máy. Sau khi lưu, kiểm tra một lần khởi động bình thường để xác nhận firmware thực sự dùng thứ tự mới.

`efibootmgr` cũng có thể ghi `BootNext` bằng tùy chọn `-n` và ghi `BootOrder` bằng `-o`. Đây là thao tác thay đổi biến firmware, cần dùng đúng mã mục trên máy thật. Bài thực hành ưu tiên giao diện firmware; không cần ghi NVRAM chỉ để đạt mục tiêu hiện menu GRUB. Đặc biệt, không dùng mã trong ví dụ minh họa, không xóa mục vì thấy tên trùng và không bỏ các mục khác khỏi thứ tự một cách tùy tiện.

### 4.3. Mặc định của GRUB là một cấu hình khác

Trong GRUB, `GRUB_DEFAULT=0` thường chọn mục đầu tiên, với chỉ số bắt đầu từ 0. Chỉ số của Windows có thể thay đổi khi có thêm kernel hoặc thay đổi menu. Nếu cần chọn một mục cụ thể làm mặc định, dùng ID hoặc tên được xác minh từ menu thực tế và tài liệu phiên bản đang dùng; không tự đoán tên hay sao chép UUID của máy khác.

Cơ chế `saved` còn phụ thuộc khối môi trường của GRUB và các công cụ ghi lựa chọn. Không chỉ đổi thành `GRUB_DEFAULT=saved` rồi giả định menu sẽ tự nhớ mọi lần chọn. Chi tiết các biến có trong [GNU GRUB Manual](https://www.gnu.org/software/grub/manual/grub/grub.pdf).

Đối với người mới, giữ nguyên mục mặc định đang khởi động được, hiện menu để chọn bằng tay và chỉ đổi một yếu tố mỗi lần sẽ dễ kiểm chứng hơn.

## 5. Hiện menu GRUB với thời gian chờ phù hợp

Giả sử firmware đã chạy mục Ubuntu, Ubuntu vào được bình thường, nhưng menu GRUB bị ẩn hoặc trôi quá nhanh. Thay đổi dưới đây chỉ nhằm hiện menu trong 5 giây; nó không sửa phân vùng hay cài lại bộ nạp.

### 5.1. Sao lưu cấu hình

Trong cùng một cửa sổ terminal:

```bash
grub_backup="/etc/default/grub.bak.$(date +%Y%m%d-%H%M%S)"
sudo cp -a --no-clobber /etc/default/grub "$grub_backup"
printf 'Ban sao: %s\n' "$grub_backup"
sudo ls -l -- "$grub_backup"
```

Đảm bảo bản sao tồn tại trước khi sửa. Nếu tên đã tồn tại hoặc lệnh báo lỗi, chọn tên mới và xác nhận lại. Ghi đường dẫn bản sao để còn dùng được sau khi đóng terminal. Nếu cần sửa cả một tệp bổ sung trong `grub.d`, phải sao lưu riêng tệp đó; tốt hơn là thu hẹp lần thực hành này vào cấu hình bạn đã hiểu.

### 5.2. Sửa đúng biến

```bash
sudoedit /etc/default/grub
```

Tìm các phép gán tương ứng và đặt:

```text
GRUB_TIMEOUT_STYLE=menu
GRUB_TIMEOUT=5
```

Sửa dòng hiện có thay vì tạo nhiều phép gán mâu thuẫn. Giữ nguyên các tham số kernel và các thiết lập không liên quan. Nếu tệp bổ sung đặt lại hai biến này, cần xử lý nguồn cấu hình theo quy ước của hệ đang dùng trước khi tiếp tục.

`menu` yêu cầu hiển thị menu; `5` là thời gian chờ, tính bằng giây, trước khi chọn mục mặc định nếu người dùng không thao tác. Có thể xem ví dụ cấu hình tại [Ubuntu Wiki: luôn hiển thị GRUB khi khởi động](https://wiki.ubuntu.com/Always_show_GRUB_at_startup).

### 5.3. Kiểm tra và tạo lại cấu hình sinh ra

Kiểm tra cú pháp shell của tệp đã sửa:

```bash
sudo sh -n /etc/default/grub
```

Chỉ tiếp tục khi lệnh thành công. Kiểm tra này không xác nhận mọi giá trị đều hợp lý hoặc không bị ghi đè. Nếu đã sửa tệp bổ sung, cũng kiểm tra cú pháp tệp đó.

Tạo lại menu:

```bash
sudo update-grub
```

Đọc toàn bộ thông báo, không chỉ dòng cuối. `update-grub` gọi cơ chế sinh cấu hình vào `/boot/grub/grub.cfg`; xem [trang hướng dẫn update-grub](https://manpages.debian.org/bookworm/grub2-common/update-grub.8.en.html). Không sửa trực tiếp tệp sinh ra để thay cho cấu hình nguồn: lần cập nhật sau có thể ghi đè thay đổi đó.

Sau khi sinh thành công:

```bash
sudo grub-script-check /boot/grub/grub.cfg
```

Lệnh này kiểm tra cú pháp script GRUB. Nó không bảo đảm tệp EFI, phân vùng, kernel hay Windows sẽ khởi động được; xem [trang hướng dẫn grub-script-check](https://manpages.debian.org/bookworm/grub-common/grub-script-check.1.en.html).

Nếu bước nào báo lỗi, giữ phiên đang chạy, khôi phục hoặc sửa nguyên nhân rồi chạy lại các bước kiểm tra. Không khởi động lại chỉ vì đã lưu được tệp.

### 5.4. Thử thực tế và hoàn tác

Khi các bước trên thành công và đã sẵn sàng cho việc khởi động lại:

1. Khởi động lại bằng đường Ubuntu đã kiểm chứng.
2. Xác nhận menu xuất hiện và thời gian chờ phù hợp.
3. Cho phép mục mặc định vào Ubuntu một lần.
4. Nếu có mục Windows và muốn dùng nó, thử riêng đường GRUB → Windows.
5. Nếu Windows chưa có trong menu, dùng đường trực tiếp qua firmware và xử lý ở phần tiếp theo.

Để hoàn tác thay đổi trong cùng phiên terminal còn giữ biến `grub_backup`:

```bash
sudo cp -a -- "$grub_backup" /etc/default/grub
sudo sh -n /etc/default/grub
```

Nếu đã mở terminal mới, đặt lại `grub_backup` bằng đúng đường dẫn bản sao đã ghi, kiểm tra tệp rồi mới chép. Sau khi kiểm tra cú pháp thành công, chạy lại `sudo update-grub`, kiểm tra script và thử khởi động. Chỉ chép tệp cũ mà không sinh lại menu thì thay đổi chưa được áp dụng đầy đủ.

## 6. Windows không xuất hiện trong GRUB

Đặt câu hỏi đầu tiên: “Windows có vào được bằng mục firmware riêng không?”. Câu trả lời giúp tránh sửa nhầm tầng.

| Quan sát | Hướng điều tra tiếp |
|---|---|
| Windows vào được trực tiếp, GRUB không có Windows | Kiểm tra cơ chế phát hiện và cấu hình menu GRUB |
| Windows không vào được trực tiếp | Ghi lỗi, kiểm tra mã hóa hoặc quy trình khôi phục Windows; không chỉ sửa GRUB |
| Không thấy mục Windows trong firmware | Kiểm tra trạng thái ổ, chế độ cài, mục UEFI và các tệp khởi động trước khi quyết định phục hồi |
| Có nhiều mục cùng tên | Đối chiếu thiết bị, đường dẫn và kết quả khởi động; không xóa thử |

### os-prober phải được dùng có điều kiện

`os-prober` có thể tìm các hệ điều hành khác để hỗ trợ sinh mục GRUB. Việc tự dò đã được tắt mặc định ở GRUB upstream vì có vấn đề bảo mật liên quan đến dò và tạo mục từ hệ thống khác. Cấu hình do Ubuntu hoặc trình cài đặt thiết lập có thể khác; phải đọc trạng thái thực tế. Xem phần os-prober trong [ghi chú phát hành Debian bookworm](https://www.debian.org/releases/bookworm/amd64/release-notes/ch-information#grub-os-prober).

Chỉ cân nhắc bật khi bạn muốn GRUB dò hệ khác, các thiết bị liên quan đáng tin cậy và chính sách máy cho phép. Trước đó:

- Xác minh cả hai hệ cùng chế độ khởi động phù hợp với phương án đang dùng.
- Cho Windows kết thúc phiên sạch; không ép mở phân vùng đang hibernate.
- Kiểm tra BitLocker và phương án lấy khóa, không giả định bộ dò đọc được mọi volume mã hóa.
- Tháo thiết bị rời không cần thiết khi đã unmount an toàn; không quét các đĩa lạ chỉ để tìm menu.
- Kiểm tra công cụ có sẵn bằng `command -v os-prober`.

Nếu công cụ chưa có và việc cài được cho phép, kiểm tra gói từ kho Ubuntu đã cấu hình rồi cài:

```bash
apt-cache policy os-prober
sudo apt update
sudo apt install os-prober
```

Đây là bước cài gói, có thay đổi hệ thống. Không thêm kho bên ngoài chỉ để có công cụ này. Sau đó sao lưu cấu hình như phần trước, mở `/etc/default/grub` và đặt phép gán có hiệu lực:

```text
GRUB_DISABLE_OS_PROBER=false
```

Kiểm tra cú pháp, chạy `sudo update-grub`, đọc thông báo phát hiện hệ khác và kiểm tra script như quy trình ở phần 5. Nếu vẫn không có Windows, không bật thêm nhiều tùy chọn ngẫu nhiên và không force-mount một volume bị khóa. Ghi kết quả khảo sát để xử lý theo tình trạng cụ thể.

Có mục Windows trong đầu ra sinh cấu hình vẫn chưa đủ: thử đường GRUB → Windows sau khi chuẩn bị recovery. Nếu nhu cầu hiện tại chỉ là dùng được cả hai hệ, menu firmware là đường lựa chọn hợp lệ trong lúc điều tra.

## 7. Fast Startup và việc truy cập dữ liệu Windows

Fast Startup có thể lưu trạng thái kernel Windows bằng cơ chế hibernation dù người dùng nhìn thấy máy đã tắt. Nó không tương đương một lần tắt hoàn toàn. Microsoft giải thích hành vi này trong [tài liệu trạng thái nguồn hệ thống](https://learn.microsoft.com/en-us/windows/win32/power/system-power-states).

Trong môi trường dual boot, không ghi từ Ubuntu vào volume Windows đang hibernate hoặc bị đánh dấu chưa kết thúc sạch. Nếu trình điều khiển từ chối ghi, xem đó là dữ kiện cần xử lý từ Windows; không dùng tùy chọn ép ghi hoặc xóa tệp hibernation để vượt qua.

Trước khi chủ động chuyển sang Ubuntu để làm việc với dữ liệu Windows, lưu tài liệu và kết thúc ứng dụng trong Windows. Khi cần một lần tắt hoàn toàn, có thể chạy trong Windows:

```powershell
shutdown /s /t 0
```

Lệnh có hiệu lực ngay, vì vậy phải lưu công việc trước. Tùy chọn `/hybrid` không được dùng trong ví dụ này. Microsoft cũng nêu rằng Fast Startup không áp dụng cho Restart trong [hướng dẫn về Fast Startup và shutdown](https://learn.microsoft.com/en-us/troubleshoot/windows-client/deployment/fast-startup-causes-system-hibernation-shutdown-fail).

Nếu cần thay đổi thiết lập Fast Startup lâu dài cho quy trình sử dụng chung dữ liệu, cân nhắc nhu cầu và chính sách của máy trước khi đổi. Thay đổi Fast Startup không thay thế việc xử lý BitLocker: trạng thái kết thúc phiên và trạng thái mã hóa là hai điều kiện khác nhau.

## 8. Chẩn đoán sau cập nhật và khi khởi động lỗi

Một lần cập nhật có thể làm thay đổi đường khởi động mặc định hoặc nội dung menu. Hãy mô tả triệu chứng cụ thể trước khi chọn công cụ phục hồi.

| Triệu chứng | Kiểm tra ít thay đổi trước | Khi nào cần hướng phục hồi khác? |
|---|---|---|
| Máy vào Windows ngay sau cập nhật | Chọn Ubuntu bằng menu firmware; so sánh thứ tự hiện tại với bản ghi | Mục Ubuntu không chạy dù đã chọn đúng |
| Ubuntu vào thẳng desktop, không hiện menu | Xác nhận nhánh Ubuntu; đọc timeout/style và nguồn ghi đè | Có thông báo GRUB hoặc kernel thay vì vào desktop |
| GRUB hiện, Windows vắng mặt | Thử Windows trực tiếp; kiểm tra cấu hình phát hiện | Windows trực tiếp cũng thất bại |
| Windows hiện màn hình BitLocker recovery | Đối chiếu key ID, dùng nguồn khóa hợp lệ và xem thay đổi gần nhất | Không có khóa hoặc thiết bị thuộc tổ chức cần hỗ trợ |
| GRUB hiện rồi Ubuntu lỗi | Ghi mục đã chọn, thông báo, kernel; cân nhắc mục kernel cũ có sẵn | Cần cứu hộ hệ tệp, initramfs hay kernel theo lỗi thực tế |
| Không thấy ổ trong firmware | Kiểm tra nhận diện thiết bị và phần cứng | GRUB không thể sửa một ổ không được phát hiện |

### Trình tự xử lý một ca mất đường vào Ubuntu

1. Ghi lại màn hình và thời điểm lỗi, kể cả cập nhật hoặc thay đổi firmware gần nhất.
2. Dùng menu một lần để thử đúng mục Ubuntu đã biết.
3. Nếu vào được Ubuntu, thu thập lại trạng thái và so sánh; chỉ sửa thứ tự nếu bằng chứng cho thấy cần sửa.
4. Nếu mục Ubuntu lỗi nhưng Windows vẫn vào được, giữ lại đường Windows và chuẩn bị USB Ubuntu đúng chế độ.
5. Trong môi trường cứu hộ, xác minh bản cài, root, `/boot` nếu tách riêng và ESP thật trước bất kỳ thao tác ghi nào.
6. Chọn quy trình phục hồi theo Ubuntu, UEFI/Legacy, mã hóa và Secure Boot của máy; ghi lại từng thay đổi.

Không dùng một lệnh cài lại GRUB vào `/dev/sda` cho mọi máy: ổ đích có thể là NVMe, có nhiều đĩa và chế độ khởi động có thể khác. Tương tự, không áp dụng lệnh sửa MBR cho một lỗi chỉ liên quan thứ tự UEFI. Công cụ tự động cũng cần kiểm tra phạm vi tác động trước khi chạy; tên “repair” không chứng minh nó sẽ sửa đúng lỗi đang có.

Phân biệt được lỗi firmware, menu GRUB và lỗi bên trong hệ điều hành giúp giảm phạm vi sửa. Nếu dữ liệu hoặc khóa phục hồi chưa sẵn sàng, dừng ở thu thập thông tin và chọn đường khởi động còn hoạt động.

## 9. Thực hành có kiểm soát

### Điều kiện

Sử dụng máy lab đã có Ubuntu và Windows hoạt động, được phép quản trị, có bản sao dữ liệu và phương án recovery. Có thể dùng máy ảo UEFI đã cài cả hai hệ nếu nền tảng hỗ trợ; menu và biến firmware của máy ảo có thể khác máy vật lý. Không thêm một bản Windows hoặc chia lại đĩa chỉ để làm bài này.

Nếu chỉ có Ubuntu, hoàn thành phần khảo sát phù hợp và giải các tình huống trên giấy; ghi rõ chưa kiểm chứng đường Windows trên thiết bị thực tế.

### Yêu cầu A — Lập hồ sơ hiện trạng

Thu thập và trình bày:

1. Chế độ khởi động của phiên Ubuntu; chế độ Windows nếu có quyền truy cập.
2. Danh sách ổ/phân vùng liên quan và kết quả kiểm tra `/boot/efi`.
3. Các mục UEFI, mục hiện tại và thứ tự khởi động nếu hệ hỗ trợ đọc.
4. Trạng thái những biến GRUB liên quan và nguồn thiết lập bổ sung đã kiểm tra.
5. Đường khởi động Ubuntu và Windows đã thử, ghi thành hai kết quả riêng.

Không ghi khóa recovery vào báo cáo. Nếu có kết quả chưa rõ, đánh dấu “chưa xác minh” thay vì suy đoán.

### Yêu cầu B — Thay đổi nhỏ và kiểm chứng

Nếu điều kiện cho phép, thực hiện một thay đổi: cho GRUB hiện menu trong 5 giây.

- Xác nhận firmware đã chọn nhánh Ubuntu, có bản sao cấu hình và đường recovery.
- Sửa đúng hai biến, kiểm tra cú pháp và sinh lại menu.
- Ghi kết quả kiểm tra script, sau đó thử khởi động thực tế.
- Xác nhận Ubuntu; thử Windows qua đường dự định sử dụng nếu có.
- Khôi phục cấu hình ban đầu và kiểm chứng lại, hoặc ghi rõ cấu hình mới được chủ máy chấp nhận giữ lại.

Không cần đổi BootOrder, bật os-prober hoặc sửa Windows trong cùng lần thực hành. Nếu yêu cầu mới xuất hiện, lập thay đổi riêng để còn xác định tác động của từng bước.

### Yêu cầu C — Giải tình huống

**Tình huống 1:** Sau cập nhật Windows, máy luôn vào Windows. Chọn `ubuntu` trong menu firmware vẫn vào Ubuntu và thấy GRUB như trước. Bạn kiểm tra tầng nào trước? Vì sao chưa cần cài lại GRUB?

**Tình huống 2:** Firmware mặc định vào Ubuntu. GRUB có Ubuntu nhưng không có Windows. Chọn Windows Boot Manager trực tiếp vẫn vào Windows. Bạn cần thu thập gì trước khi bật os-prober?

**Tình huống 3:** Người học đã chỉnh timeout rồi chạy `update-grub`, nhưng công cụ báo lỗi cú pháp. Họ định khởi động lại để xem có áp dụng không. Bạn đề nghị bước tiếp theo nào?

**Tình huống 4:** Sau thay đổi liên quan đường khởi động, Windows hỏi BitLocker recovery. Người học có mật khẩu Ubuntu và một bản khóa recovery của thiết bị khác. Hai thông tin đó có đủ không? Cần kiểm tra gì?

**Tình huống 5:** Ubuntu báo volume Windows đang hibernate và từ chối ghi. Một hướng dẫn trên mạng đề xuất xóa tệp hibernation. Bạn xử lý thế nào để có thể trao đổi dữ liệu giữa hai hệ?

## 10. Hướng dẫn tự đối chiếu

### Đối chiếu hồ sơ và bài thực hành

Một báo cáo đạt yêu cầu cho biết đã kiểm tra cái gì, bằng chứng nào thu được và điều gì còn chưa biết. Nó phải phân biệt “Windows boot trực tiếp thành công” với “Windows boot qua GRUB thành công”. Hai kết quả này không thay thế nhau.

Với thay đổi timeout, cần có đường dẫn bản sao, các giá trị trước/sau, kết quả sinh cấu hình và quan sát sau reboot. Kiểm tra cú pháp thành công là điều kiện hỗ trợ, còn menu và khả năng vào hệ điều hành cần quan sát thực tế. Nếu chưa reboot, ghi “chưa kiểm chứng sau khởi động lại”.

### Gợi ý tình huống

1. **Kiểm tra lựa chọn firmware trước.** Đường Ubuntu và GRUB vẫn chạy cho thấy chưa có bằng chứng cần cài lại bộ nạp. So sánh BootOrder với bản ghi, xác nhận mục cần ưu tiên rồi thử khởi động bình thường sau khi chỉnh.
2. **Kiểm tra cùng chế độ, trạng thái cấu hình và các volume liên quan.** Ghi nguồn cấu hình GRUB, tình trạng os-prober, BitLocker, kết thúc phiên Windows và độ tin cậy của các đĩa. Chỉ bật dò khi điều kiện và chính sách phù hợp; vẫn giữ đường firmware đang hoạt động.
3. **Giữ phiên đang dùng để sửa hoặc hoàn tác.** Đọc lỗi, kiểm tra cấu hình vừa sửa, khôi phục bản sao khi cần; sinh lại và kiểm tra thành công trước khi reboot. Lưu tệp không có nghĩa cấu hình sinh ra đã dùng được.
4. **Cần khóa đúng thiết bị, đúng key ID.** Mật khẩu Ubuntu không mở BitLocker; khóa của máy khác không giải quyết yêu cầu hiện tại. Tìm đúng nguồn lưu khóa hoặc theo quy trình của tổ chức, đồng thời ghi thay đổi vừa thực hiện.
5. **Quay về Windows để kết thúc sạch.** Lưu công việc, tắt hoàn toàn theo quy trình phù hợp rồi kiểm tra lại từ Ubuntu. Không ép ghi hay phá trạng thái hibernation để vượt chặn; nếu chia sẻ dữ liệu thường xuyên, thống nhất cách shutdown và chính sách truy cập.

Người quản trị hoàn thành công việc khi cả đường lựa chọn mong muốn lẫn đường quay lại đã được kiểm chứng, cấu hình được ghi nhận và các thông tin chưa xác minh được nêu rõ.