# Cài driver bổ sung và xử lý yêu cầu Secure Boot

Ubuntu nhận diện được phần cứng không có nghĩa mọi chức năng của thiết bị đã hoạt động tối ưu. Một GPU hoặc card Wi-Fi có thể cần driver, firmware hoặc thư viện bổ sung. Khi Secure Boot đang bật, một mô-đun nhân cài thành công ở mức gói vẫn có thể không được nạp nếu chưa đáp ứng điều kiện chữ ký và tin cậy.

Bài học thuộc chương Cài đặt Ubuntu của module OPERATING_SYSTEM_LINUX. Nội dung hướng dẫn kiểm tra thiết bị trước, chọn nguồn driver phù hợp, xử lý đăng ký MOK khi cần và xác minh chức năng sau khởi động lại. NVIDIA được dùng làm ví dụ cụ thể; không giả định máy nào cũng cần driver NVIDIA hoặc mô-đun ngoài nhân.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt driver nhân, firmware và thư viện trong không gian người dùng.
- Kiểm tra phần cứng, driver đang dùng và trạng thái Secure Boot.
- Cài driver được Ubuntu đề xuất bằng Additional Drivers hoặc `ubuntu-drivers`.
- Giải thích mô-đun ký sẵn, DKMS và vai trò của Machine Owner Key.
- Chẩn đoán trường hợp gói đã cài nhưng mô-đun không được nạp.

## 1. Không phải driver nào cũng phải cài thêm

Nhiều driver đã nằm trong nhân Ubuntu hoặc được phân phối cùng các gói của hệ thống. Một số thiết bị cần firmware riêng; một số chức năng GPU cần kết hợp mô-đun nhân và thư viện ứng dụng.

| Thành phần | Vai trò | Ví dụ loại vấn đề |
| --- | --- | --- |
| Driver/mô-đun nhân | Điều khiển thiết bị và kết nối với các hệ con trong nhân | Không có driver gắn với thiết bị hoặc mô-đun bị từ chối |
| Firmware thiết bị | Mã được nạp cho thiết bị theo thiết kế của nó | Log báo thiếu tệp firmware |
| Thư viện/công cụ người dùng | Giao diện đồ họa, API tính toán, tiện ích quản trị | Thư viện không khớp driver đang chạy |
| Cấu hình dịch vụ/ứng dụng | Chọn thiết bị hoặc cách sử dụng nó | Driver hoạt động nhưng ứng dụng chọn sai GPU |

Additional Drivers không phải danh mục mọi driver có trong Linux. Danh sách rỗng có thể chỉ có nghĩa không có lựa chọn bổ sung phù hợp đang được đề xuất trong cấu hình hiện tại.

Trong VM thông thường, guest nhìn thấy GPU/card mạng ảo, không phải toàn bộ phần cứng thật của host. Có NVIDIA trên host không đồng nghĩa phải cài NVIDIA driver trong guest nếu GPU đó chưa được cung cấp cho guest theo một cơ chế hỗ trợ.

## 2. Khảo sát trước khi thay đổi

### Ghi nền tảng và phần cứng

```bash
cat /etc/os-release
uname -r
lspci -nnk
lsusb
```

Với thiết bị PCI, tìm ID nhà sản xuất/thiết bị và hai mục dễ nhầm:

| Dòng trong `lspci -k` | Ý nghĩa |
| --- | --- |
| `Kernel driver in use` | Driver đang gắn với thiết bị được báo cáo |
| `Kernel modules` | Các mô-đun có khả năng xử lý thiết bị, chưa đồng nghĩa đang được dùng |

Tùy thiết bị và quyền quan sát, kết quả có thể không hiển thị đầy đủ mọi trường. [Hướng dẫn lspci(8)](https://man7.org/linux/man-pages/man8/lspci.8.html).

Ghi chính xác ID thiết bị quan trọng khi tìm khả năng hỗ trợ. Tên thương mại “Wi-Fi AC” hoặc tên dòng laptop chưa đủ để chọn đúng gói vì cùng một dòng máy có thể dùng chip khác nhau.

### Ghi triệu chứng có thể kiểm tra lại

Ví dụ: không thấy card Wi-Fi; có màn hình nhưng thiếu độ phân giải; GPU không hiện trong công cụ tính toán; mất màn hình sau khi cập nhật kernel. Mỗi triệu chứng cần phép kiểm tra tương ứng, không chỉ một danh sách gói.

Lưu cấu hình và kết quả nền, chuẩn bị console hoặc cách vào máy khi đồ họa/mạng bị ảnh hưởng. Với VM lab, tạo mốc trước thay đổi; với máy thật, có backup và đường phục hồi phù hợp.

## 3. Secure Boot kiểm tra điều gì?

Secure Boot xác minh chuỗi thành phần được phép chạy khi khởi động. Ubuntu dùng các thành phần đã ký trong chuỗi boot và thực thi kiểm tra chữ ký mô-đun trong cấu hình tương ứng. Mục tiêu là ngăn mã chưa được tin cậy đi vào chuỗi thực thi đặc quyền. [Secure Boot trong Ubuntu](https://documentation.ubuntu.com/security/security-features/platform-protections/secure-boot/).

Vì vậy, ba câu sau khác nhau:

1. Gói driver đã được trình quản lý gói cài.
2. Mô-đun driver có sẵn cho kernel đang chạy.
3. Kernel chấp nhận và đã nạp mô-đun đó cho thiết bị.

Một chữ ký có trong tệp cũng chưa đủ: khóa ký cần được hệ thống tin cậy và mô-đun phải phù hợp kernel. [Cơ chế ký mô-đun của nhân Linux](https://www.kernel.org/doc/html/latest/admin-guide/module-signing.html).

### Kiểm tra trạng thái thay vì đoán

```bash
mokutil --sb-state
```

Công cụ có thể báo enabled, disabled hoặc không truy cập được biến EFI trong môi trường không hỗ trợ. Lỗi truy cập EFI không tự tương đương với kết luận “Secure Boot đang tắt”. `mokutil` còn có các truy vấn khóa đang đăng ký và đang chờ đăng ký. [Hướng dẫn mokutil(1)](https://manpages.debian.org/bookworm/mokutil/mokutil.1.en.html).

Nếu lệnh chưa có, ghi nhận công cụ còn thiếu và kiểm tra theo phương tiện được hỗ trợ của hệ thống. Không đổi firmware chỉ để làm cho lệnh trả về một trạng thái mong muốn.

Không mặc định tắt Secure Boot để cài driver. Trước tiên dùng driver ký sẵn hoặc hoàn thành quy trình ký và tin cậy phù hợp. Thay thiết lập firmware còn có thể ảnh hưởng cơ chế mở khóa đĩa; cần biết đường phục hồi của máy trước một thay đổi như vậy.

## 4. Hai cách cung cấp mô-đun nhân

### Mô-đun xây sẵn và đã ký

Nhà phân phối có thể cung cấp gói mô-đun đã biên dịch cho dòng kernel phù hợp. Nếu chữ ký được hệ thống tin cậy và các phiên bản khớp, không cần biên dịch lại cục bộ để sử dụng.

Đây là nhánh nên kiểm tra trước với driver do Ubuntu quản lý. Công cụ Additional Drivers và `ubuntu-drivers` dùng logic lựa chọn chung để tìm gói phù hợp; tài liệu Ubuntu ưu tiên nhánh driver được đóng gói và ký sẵn cho trường hợp thông thường. [Cài NVIDIA driver trên Ubuntu Desktop](https://ubuntu.com/desktop/docs/en/latest/how-to/graphics/install-nvidia-drivers/).

### DKMS xây mô-đun theo kernel

DKMS giúp tổ chức việc xây mô-đun ngoài cây nhân cho từng kernel. Nó hữu ích khi cần một mô-đun chưa có bản xây sẵn phù hợp. Build có thể phụ thuộc kernel headers, công cụ biên dịch và khả năng tương thích của mã driver. [Hướng dẫn dkms(8)](https://manpages.debian.org/bookworm/dkms/dkms.8.en.html).

Trong môi trường yêu cầu chữ ký, mô-đun DKMS còn cần được ký bằng khóa được tin cậy. Build thành công chưa đồng nghĩa đã hoàn tất bước tin cậy này. Ubuntu có thể hướng dẫn tạo/đăng ký khóa khi cài gói DKMS phù hợp. [Quy trình NVIDIA DKMS của Ubuntu](https://ubuntu.com/desktop/docs/en/latest/how-to/graphics/build-your-own-nvidia-modules-using-the-dkms-package/).

Không cần cài DKMS chỉ vì nghe đây là phương án “nâng cao”. Nếu mô-đun ký sẵn đáp ứng đúng phần cứng và kernel, tránh tạo thêm một quy trình build không cần thiết trong bài cơ bản.

## 5. Chọn nguồn và nhánh driver

Dùng nguồn Ubuntu được hỗ trợ cho bản đang chạy trước khi cân nhắc nguồn ngoài. Một trình cài `.run` hoặc script tải ngẫu nhiên có thể thay các tệp thư viện do APT quản lý và làm khó việc cập nhật hoặc hoàn tác.

Với NVIDIA, không chọn số nhánh chỉ vì nó lớn nhất trong một bài viết. Phần cứng, kernel và mục đích desktop hoặc tính toán có thể cần lựa chọn khác. Các gói mang hậu tố `-server`, các biến thể mô-đun open và các thư viện liên quan không phải những tên có thể trộn tùy ý.

Tài liệu Ubuntu Server phân biệt nhu cầu đồ họa thông thường với GPU tính toán và hướng dẫn lựa chọn qua `ubuntu-drivers`, kể cả chế độ `--gpgpu`. [Hướng dẫn driver NVIDIA cho Ubuntu Server](https://ubuntu.com/server/docs/how-to/graphics/install-nvidia-drivers/).

Trong bài này, luồng cài chính là máy trạm có phần cứng được nhận diện. Máy không có phần cứng phù hợp chỉ thực hiện khảo sát và phân tích kết quả; không cài một driver không liên quan để có cùng ảnh chụp với ví dụ.

## 6. Cài bằng Additional Drivers hoặc dòng lệnh

### Chuẩn bị hệ thống

Xác nhận nguồn APT thuộc đúng bản Ubuntu và có thể truy cập. Hoàn tất cập nhật nền cần thiết, xử lý yêu cầu khởi động lại và ghi `uname -r` sau đó. Đừng đồng thời đổi kernel, thêm nhiều kho và chuyển nhiều nhánh driver nếu chưa cần thiết.

Làm mới chỉ mục là một thao tác có dùng mạng và ghi dữ liệu cache:

```bash
sudo apt update
```

Nếu nguồn lỗi, xử lý nguyên nhân trước khi chấp nhận một kết quả lựa chọn dựa trên metadata không đầy đủ.

### Cách đồ họa

Mở Additional Drivers, thường được truy cập từ ứng dụng Software & Updates hoặc tìm trực tiếp trong menu. Chờ việc phát hiện hoàn tất, đọc thiết bị và lựa chọn được đề xuất.

Chọn driver phù hợp đã được kiểm tra, áp dụng thay đổi và theo dõi thông báo. Nếu có yêu cầu chuẩn bị đăng ký MOK, làm tiếp phần MOK bên dưới. Sau khi cài xong, khởi động lại theo yêu cầu.

Không áp dụng một lựa chọn chỉ vì nó có nhãn proprietary hoặc open. Cần hiểu thiết bị, nhánh và trạng thái hỗ trợ được công cụ trình bày cho đúng máy.

### Cách dòng lệnh cho nhánh NVIDIA được hỗ trợ

Trước tiên xem lựa chọn:

```bash
ubuntu-drivers devices
sudo ubuntu-drivers list
```

Nếu không có `ubuntu-drivers`, xác minh gói cung cấp công cụ theo bản Ubuntu trước khi cài thêm. Nếu không có thiết bị phù hợp hoặc danh sách rỗng, dừng phần cài và điều tra bằng ID phần cứng.

Khi danh sách và mục tiêu đã khớp, nhánh cài tự động thông thường là:

```bash
sudo ubuntu-drivers install
```

Lệnh có thay đổi hệ thống và có thể thay driver đang xung đột với lựa chọn mới. Đọc kết quả, giữ thông báo lỗi và không khởi động lại giữa một giao dịch chưa hoàn tất.

Lựa chọn số nhánh cụ thể hoặc `--gpgpu` là quyết định riêng theo nhu cầu và danh sách của máy. Không thay các số phiên bản từ một máy khác vào lệnh chỉ để “cài cho giống”.

## 7. Hiểu và hoàn thành yêu cầu MOK

### MOK là gì?

Machine Owner Key là cơ chế bổ sung khóa tin cậy trong luồng Ubuntu/shim. Đăng ký chứng chỉ công khai cho phép hệ thống nhận diện chữ ký của những thành phần tương ứng. Khóa riêng dùng để ký phải được bảo vệ; không đăng công khai khóa riêng chỉ vì chứng chỉ công khai được đăng ký.

Mật khẩu được yêu cầu để xác nhận thao tác MOK ở lần khởi động không phải mật khẩu tài khoản Linux hay passphrase mở đĩa. Nó gắn với yêu cầu quản lý khóa đã chuẩn bị. [Vai trò MokManager trong Secure Boot Ubuntu](https://documentation.ubuntu.com/security/security-features/platform-protections/secure-boot/).

### Khi gói cài yêu cầu đặt mật khẩu đăng ký

1. Xác nhận yêu cầu phát sinh từ gói driver bạn chủ động cài và nguồn đã chấp nhận.
2. Đặt mật khẩu xác nhận theo yêu cầu; nhớ cách nhập với layout bàn phím trước đăng nhập.
3. Chờ quá trình cài/build hoàn tất thành công.
4. Lưu công việc rồi khởi động lại khi có console để thao tác.

Yêu cầu này có thể không xuất hiện khi dùng mô-đun ký sẵn hoặc khóa đã được đăng ký. Không tạo một khóa mới chỉ để ép máy hiện màn hình giống ví dụ.

### Tại màn hình quản lý MOK

Tùy phiên bản shim/MokManager, tên mục có thể khác nhẹ. Một luồng thường gặp:

```text
Perform MOK management
    → Enroll MOK
    → xem thông tin khóa/chứng chỉ nếu cần
    → Continue
    → xác nhận Yes
    → nhập mật khẩu đã đặt cho yêu cầu đăng ký
    → Reboot
```

Chỉ đăng ký khóa mà bạn xác định đúng nguồn và đúng yêu cầu. Chọn Continue Boot có thể tiếp tục khởi động nhưng chưa hoàn thành việc tin cậy khóa cần cho driver. Không chọn các mục tắt validation hay reset toàn bộ danh sách khóa để thay bước đăng ký.

### Kiểm tra yêu cầu và khóa

Trong Ubuntu, có thể xem:

```bash
mokutil --list-new
mokutil --list-enrolled
```

Nếu đã biết đường dẫn chứng chỉ công khai thực tế dùng để ký mô-đun, dùng `mokutil --test-key` với đúng tệp theo tài liệu của gói. Đường dẫn khóa có thể khác giữa các phiên bản và cách cấu hình DKMS; không giả định luôn ở một vị trí cố định.

Quên mật khẩu hoặc bỏ qua màn hình MOK là lý do kiểm tra lại yêu cầu đang chờ và thực hiện lại quy trình đăng ký được gói hỗ trợ. Không xóa khóa đang dùng của hệ thống để xử lý một yêu cầu mới chưa hoàn tất.

## 8. Xác minh sau khi khởi động lại

### Xác minh chung

```bash
uname -r
mokutil --sb-state
lspci -nnk
```

Đối chiếu kernel đang chạy, trạng thái bảo mật và `Kernel driver in use` cho đúng thiết bị.

Nếu môi trường có DKMS và driver được cài theo nhánh đó:

```bash
dkms status
```

Phải xem bản ghi cho đúng kernel đang chạy. Không thấy driver trong DKMS là bình thường khi máy dùng mô-đun xây sẵn hoặc driver tích hợp; lệnh không phải bảng toàn bộ driver của hệ thống.

### Đọc thông tin mô-đun

Với mô-đun NVIDIA nếu máy thực sự dùng nó:

```bash
modinfo -F filename nvidia
modinfo -F signer nvidia
lsmod | grep '^nvidia'
```

`modinfo` đọc metadata của mô-đun tìm được trên đĩa theo kernel được chọn mặc định; nó không tự chứng minh mô-đun đang được nạp. `lsmod` bổ sung góc nhìn mô-đun đã nạp. Một driver tích hợp trực tiếp trong nhân cũng không bắt buộc xuất hiện như một module trong `lsmod`. [Hướng dẫn modinfo(8)](https://man7.org/linux/man-pages/man8/modinfo.8.html).

### Kiểm tra NVIDIA theo chức năng

```bash
cat /proc/driver/nvidia/version
nvidia-smi
```

Chỉ chạy trên máy có phần cứng/driver tương ứng và công cụ sẵn có. Đọc phiên bản và GPU được báo, sau đó thử chức năng cần thiết như xuất màn hình hoặc tác vụ tính toán đã xác định.

`nvidia-smi` không thay phép kiểm tra toàn bộ desktop, Wi-Fi hoặc một API ứng dụng cụ thể. Ngược lại, không cài thêm một gói `nvidia-utils` ngẫu nhiên theo gợi ý khi lỗi có thể nằm ở nhánh driver hoặc mô-đun chưa nạp.

Với Wi-Fi, kiểm tra card có xuất hiện, driver gắn đúng và có kết nối mạng thực tế; với màn hình, thử độ phân giải và cổng xuất cần dùng. Tiêu chí đạt phải liên hệ thiết bị ban đầu, không chỉ “APT không báo lỗi”.

## 9. Chẩn đoán trường hợp đã cài nhưng chưa hoạt động

Đọc log kernel của lần boot hiện tại:

```bash
sudo journalctl -k -b --no-pager
```

Có thể lọc để tìm hướng ban đầu:

```bash
sudo journalctl -k -b --no-pager | grep -Ei 'nvidia|nouveau|firmware|verification|key|lockdown'
```

Bản lọc có thể bỏ mất ngữ cảnh; khi báo lỗi cụ thể, xem cả các dòng lân cận trong log đầy đủ.

| Dấu hiệu | Hướng xác minh |
| --- | --- |
| `Key was rejected by service` hoặc từ chối chữ ký | Chữ ký, khóa được tin cậy, MOK đã hoàn tất và đúng mô-đun |
| `Module ... not found` | Gói mô-đun cho kernel đang chạy và đúng flavor |
| `Invalid module format` | Tính tương thích module/kernel, thông tin build và phiên bản |
| DKMS build lỗi | Log build, headers, compiler và hỗ trợ của driver |
| `NVRM` hoặc thư viện/driver lệch phiên bản | Nhân đang dùng, mô-đun đã nạp, thư viện người dùng và yêu cầu reboot |
| Log báo thiếu firmware | ID thiết bị, tệp được yêu cầu và gói firmware phù hợp |
| Có module nhưng không gắn với thiết bị | ID hỗ trợ, cấu hình, xung đột và trạng thái phần cứng |

Một dòng “tainted” trong kernel không tự chứng minh máy bị xâm nhập. Nhân dùng các cờ này để ghi các điều kiện có ích khi điều tra, chẳng hạn mô-đun độc quyền hoặc ngoài cây nhân. [Tài liệu tainted kernels](https://docs.kernel.org/admin-guide/tainted-kernels.html).

### Nếu không có giao diện đồ họa

Thử truy cập console/TTY phù hợp; trên nhiều máy có thể dùng tổ hợp Ctrl+Alt+F3, nhưng phím có thể khác theo môi trường. Nếu còn một kernel trước đã biết hoạt động, dùng mục khởi động phù hợp để thu thập dữ kiện và thực hiện phục hồi theo kế hoạch.

Không xóa hàng loạt mọi gói có chuỗi `nvidia` hoặc thay nhiều thiết lập boot cùng lúc. Trước hết ghi trạng thái, xác định nhánh đã cài và đọc kế hoạch gỡ/chuyển của APT. Một thao tác gỡ rộng có thể kéo theo thành phần ngoài dự định.

Nếu có snapshot trước thay đổi trên VM, có thể dùng nó sau khi giữ log cần học. Với máy thật, phục hồi phải theo dữ liệu và phương tiện đã chuẩn bị, không coi snapshot của một máy khác là phương án thay thế.

## 10. Sau cập nhật kernel hoặc nâng cấp LTS

Driver ngoài nhân liên quan chặt với kernel. Sau cập nhật, có thể cần mô-đun xây sẵn cho ABI mới hoặc DKMS build lại. Kiểm tra giao dịch cập nhật đã hoàn tất trước khi khởi động vào kernel mới, rồi xác minh driver và chức năng thiết bị.

Nếu quy trình dùng một khóa ký được quản lý ổn định, không nhất thiết cần đăng ký MOK lại sau mọi cập nhật. Nếu khóa thay đổi hoặc yêu cầu mới xuất hiện, kiểm tra nguồn thay đổi và hoàn tất đúng quy trình.

Trước nâng cấp LTS, đối chiếu phần cứng và nguồn driver; driver cài từ nguồn ngoài hoặc trình cài riêng có thể cần kế hoạch chuyển đổi. Giữ một đường truy cập console và thông tin phục hồi mã hóa khi các bước boot có thể thay đổi.

## 11. Tự luyện và tự đối chiếu

### Đề bài

Xét ba tình huống độc lập:

1. Máy Ubuntu đã cài gói DKMS thành công, Secure Boot enabled, nhưng người học chọn Continue Boot thay cho Enroll MOK. Sau đó module bị từ chối vì khóa.
2. Một VM không được passthrough GPU nhưng host có NVIDIA. Người học muốn cài driver NVIDIA vào guest vì Additional Drivers không hiển thị GPU thật.
3. Sau cập nhật kernel, `dkms status` có một bản ghi installed cho kernel cũ; người học coi đó là bằng chứng driver đã sẵn sàng cho kernel mới.

Với mỗi ca, nêu bước xác minh và cách xử lý hợp lý. Sau đó lập bảng kết quả trước/sau cho một thiết bị của máy thực hành.

### Gợi ý tự đối chiếu

1. Kiểm tra yêu cầu MOK, chứng chỉ dùng ký và hoàn thành đăng ký qua quy trình của gói. Build thành công không thay thế việc tin cậy khóa; không mặc định tắt Secure Boot.
2. Kiểm tra phần cứng mà guest thực sự thấy bằng `lspci`. Không có GPU được cung cấp cho guest thì cài driver host không giải quyết được việc đó; dùng driver/guest integration của thiết bị ảo phù hợp.
3. So `uname -r` và bản ghi cho đúng kernel. Driver cho kernel cũ chưa chứng minh có mô-đun tương thích cho kernel mới.

Bảng thực hành nên ghi ID thiết bị, driver trước/sau, phiên bản kernel, nguồn gói, trạng thái Secure Boot/MOK và phép thử chức năng. Không đưa mật khẩu MOK hay khóa riêng vào báo cáo. Bài hoàn tất khi thiết bị hoạt động theo yêu cầu và chuỗi cài gói–mô-đun–tin cậy được giải thích bằng kết quả thực tế.