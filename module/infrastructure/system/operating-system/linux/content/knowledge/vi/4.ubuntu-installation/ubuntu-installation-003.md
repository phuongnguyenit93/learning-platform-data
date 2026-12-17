# Tạo USB khởi động và chọn chế độ UEFI hoặc BIOS

Một USB chứa tệp ISO chưa chắc là USB có thể khởi động. Bạn cần dùng công cụ ghi ảnh đúng cách, chọn chính xác thiết bị sẽ bị ghi lại và khởi động nó theo chế độ firmware phù hợp với máy đích. Ba việc này liên quan với nhau nhưng cần được kiểm tra riêng.

Trong module **OPERATING_SYSTEM_LINUX**, Ubuntu là môi trường thực hành để học cài đặt, quản trị và chẩn đoán Linux trên máy trạm và máy chủ. Bài này thuộc chương **Cài đặt Ubuntu**, chuẩn bị phương tiện khởi động trước khi phân vùng và cài hệ điều hành, đồng thời tạo nền tảng để hiểu các bài kernel, khởi động và phục hồi sau này.

## 1. Mục tiêu và phạm vi bài thực hành

Sau bài học, bạn có thể:

- Phân biệt việc sao chép ISO với việc ghi ảnh tạo USB boot.
- Nhận diện USB bằng nhiều dấu hiệu trước khi xác nhận ghi.
- Tạo phương tiện Ubuntu bằng công cụ phù hợp trên Windows hoặc Ubuntu.
- Phân biệt UEFI, Legacy BIOS, GPT, MBR và Secure Boot.
- Chọn mục boot phù hợp và kiểm tra chế độ mà phiên Ubuntu thực sự đã dùng.
- Dừng ở môi trường dùng thử hoặc trình cài đặt mà chưa ghi thay đổi lên ổ hệ thống.

Bài thực hành **ghi lại USB được chọn**, nên dữ liệu hiện có trên USB đó phải được sao lưu hoặc được xác định không cần giữ. Bài không yêu cầu xóa, định dạng hoặc thay đổi các phân vùng trên ổ trong của máy đích.

Nếu đang học hoàn toàn trong máy ảo, có thể gắn trực tiếp ISO làm ổ quang ảo theo bài môi trường thực hành. USB vật lý chủ yếu cần khi bạn muốn khởi động một máy thật từ phương tiện ngoài.

## 2. Những thành phần tham gia vào quá trình boot

| Thành phần | Vai trò | Không nên nhầm với |
|---|---|---|
| ISO Ubuntu | Ảnh chứa các thành phần để cài hoặc dùng thử theo thiết kế | Một ứng dụng Windows cần mở để cài Ubuntu |
| Công cụ ghi ảnh | Tạo bố cục và nội dung khởi động trên thiết bị đích | Thao tác kéo tệp ISO vào một thư mục USB |
| USB | Phương tiện chứa bộ cài sau khi được ghi | Ổ đĩa nơi bạn sẽ cài hệ điều hành lâu dài |
| Firmware UEFI hoặc BIOS | Khởi tạo nền tảng và chuyển điều khiển cho thành phần khởi động | Bảng phân vùng GPT hoặc MBR |
| Bootloader | Nạp các thành phần tiếp theo để chạy hệ điều hành | Toàn bộ hệ điều hành Ubuntu |
| Chế độ boot của phiên hiện tại | Cách hệ thống đã khởi động ở lần đó | Mọi khả năng mà firmware có hỗ trợ |

Luồng giản lược:

```text
Firmware của máy đích
          |
Chọn phương tiện và chế độ boot
          |
Thành phần khởi động trên USB
          |
Nhân và môi trường Ubuntu từ ảnh
          |
Dùng thử / trình cài đặt / công cụ chẩn đoán
```

Một USB có thể được ghi theo cách hỗ trợ nhiều đường boot, tùy ảnh và công cụ. Khi đó, lựa chọn trong boot menu vẫn quyết định đường mà bạn đang sử dụng. Không thể chỉ nhìn tên USB rồi kết luận phiên hiện tại chạy UEFI hay Legacy.

## 3. UEFI, Legacy BIOS và CSM

**UEFI** là giao diện firmware hiện đại. **Legacy BIOS** chỉ phương thức khởi động truyền thống trên PC. Một số firmware UEFI có chế độ tương thích gọi là **CSM** để phục vụ đường boot cũ; một số máy không có lựa chọn này.

Với một máy mới cài độc lập và có hỗ trợ phù hợp, UEFI thường là hướng cần đánh giá trước. Nếu muốn cài song song với một hệ điều hành đang có, cần xác định chế độ hệ điều hành đó đang sử dụng và lập kế hoạch nhất quán, thay vì chuyển firmware qua lại để thấy USB xuất hiện.

### Khả năng firmware khác chế độ đang dùng

Một máy có firmware UEFI vẫn có thể từng được cấu hình boot theo Legacy nếu nó có CSM. Vì vậy, câu “máy hỗ trợ UEFI” và câu “phiên Windows hoặc Linux hiện tại đã boot UEFI” không phải cùng một dữ kiện.

Trên Windows, có thể mở **System Information** bằng `msinfo32` và đọc trường BIOS Mode để khảo sát chế độ của hệ thống hiện tại. Trên Linux thông thường, kiểm tra thông tin EFI trong phiên đang chạy như hướng dẫn ở phần sau.

Ghi lại thiết lập trước khi thay đổi bất kỳ lựa chọn firmware nào. Nếu máy đang có hệ điều hành và dữ liệu cần giữ, không đổi chế độ boot chỉ để thử nghiệm mà chưa biết cách trở lại.

## 4. GPT và MBR không phải tên chế độ firmware

GPT và MBR là các dạng bảng phân vùng. Chúng mô tả cách tổ chức phân vùng trên một thiết bị lưu trữ. UEFI và BIOS nói về giao diện hoặc đường khởi động của nền tảng.

Trong triển khai PC thông dụng, UEFI thường gắn với bố cục đĩa hệ thống GPT, còn BIOS cũ thường xuất hiện cùng MBR. Tuy nhiên, đây không phải quan hệ đồng nhất cho mọi loại thiết bị và phương tiện boot.

Đặc biệt, cần tách hai đĩa:

1. USB chứa phương tiện cài đặt.
2. Ổ trong hoặc đĩa ảo sẽ chứa Ubuntu sau khi cài.

Bảng phân vùng mà công cụ tạo trên USB không tự đổi bảng phân vùng của ổ trong. Cũng không nên lấy việc USB có MBR để khẳng định máy nhất định đã boot theo Legacy. Hãy đọc tùy chọn hệ thống đích của công cụ và kiểm tra phiên đã boot.

### Khi công cụ có tùy chọn GPT / UEFI

Một công cụ như Rufus có thể cung cấp lựa chọn liên quan đến partition scheme và target system. Trên máy chỉ dùng UEFI và không có CSM, có thể cần chọn cấu hình GPT với UEFI phù hợp theo hướng dẫn của phiên bản công cụ và ảnh. Không tự áp dụng cùng một tổ hợp cho mọi máy BIOS cũ.

Khi ghi trực tiếp một ảnh đĩa theo thiết kế của ảnh, một số công cụ không cho bạn chọn bảng phân vùng riêng; bố cục đi theo nội dung được ghi. Điều đó không tự biểu thị thiếu tính năng hoặc ghi sai.

## 5. Chuẩn bị ISO và USB trước khi ghi

### 5.1. ISO đúng cho máy đích

Chuẩn bị ISO Ubuntu Desktop hoặc Server đúng bản phát hành và kiến trúc. Một ảnh `amd64` dành cho môi trường x86-64 tương thích; ảnh `arm64` cần nền tảng ARM64 phù hợp. Máy dùng để tạo USB có thể khác kiến trúc máy đích.

Đối chiếu checksum và nguồn phát hành theo bài xác minh bộ cài. Giữ ISO trên một ổ khác với USB sắp bị ghi lại để không vô tình chọn chính USB làm cả nơi chứa nguồn lẫn đích.

### 5.2. Dung lượng và tình trạng USB

Chọn USB có dung lượng đáp ứng ảnh và công cụ ghi hiện tại. Một USB 16 GB là ví dụ thuận tiện cho nhiều bài lab, nhưng vẫn phải kiểm tra kích thước thực tế của ISO và yêu cầu được công bố. Không lấy mức dung lượng trong một hướng dẫn nhiều năm trước làm bảo đảm cho mọi bản Ubuntu mới.

Kiểm tra USB không chứa bản duy nhất của dữ liệu cần giữ. Việc ghi ảnh thường thay bố cục phân vùng và hệ thống tệp hiện có; sao chép vài tệp quan trọng sang một thư mục khác trên cùng USB không bảo vệ được chúng.

Đóng những ứng dụng đang đọc hoặc ghi USB. Nếu thuận tiện, tháo các ổ lưu trữ ngoài không liên quan để danh sách chọn đích ngắn hơn; vẫn phải nhận diện thiết bị thực tế trước khi xác nhận.

### 5.3. Nhận diện bằng nhiều dấu hiệu

Không chỉ dựa vào nhãn ổ hoặc thứ tự xuất hiện. Đối chiếu ít nhất dung lượng, model và việc thiết bị xuất hiện sau khi cắm USB.

Trên Ubuntu, có thể đọc danh sách thiết bị:

```bash
lsblk -o NAME,PATH,SIZE,MODEL,TRAN,TYPE,MOUNTPOINTS
```

Lệnh này chỉ quan sát. Tên như `/dev/sdb` là ví dụ thường thấy, không phải định danh cố định cho USB. Sau khi tháo và cắm lại, thứ tự tên có thể khác; tuyệt đối không dùng một tên thiết bị đã nhớ từ máy khác để ghi.

Trên Windows, có thể đối chiếu thông tin thiết bị trong Disk Management hoặc giao diện công cụ ghi. Ký tự ổ như `E:` là một manh mối, không đại diện đầy đủ cho toàn bộ thiết bị, đặc biệt khi USB có nhiều phân vùng.

## 6. Nhánh Windows: dùng Rufus

Tải Rufus từ nguồn của dự án và chọn phiên bản hỗ trợ Windows đang dùng. Ubuntu có hướng dẫn tạo USB với Rufus; các tên nút và mặc định có thể khác theo phiên bản, nên đọc chúng trong ngữ cảnh ảnh đã chọn. [Hướng dẫn USB boot Ubuntu](https://ubuntu.com/desktop/docs/en/latest/how-to/create-a-bootable-usb-stick/).

Thực hiện lần lượt:

1. Mở Rufus và chọn đúng USB ở trường thiết bị.
2. Chọn ISO Ubuntu đã kiểm tra ở phần boot selection.
3. Đọc lại tên ISO, dung lượng USB và hệ thống đích được công cụ hiển thị.
4. Chọn cấu hình boot phù hợp với máy mục tiêu; giữ các mặc định không cần thay đổi theo hướng dẫn cho ảnh.
5. Bắt đầu ghi và đọc hộp xác nhận xóa dữ liệu trước khi đồng ý.
6. Nếu công cụ hỏi chế độ ghi cho ảnh hybrid, dùng chế độ được hướng dẫn cho ảnh đó; tuyến Ubuntu thông thường mô tả chế độ ISO Image.
7. Chờ hoàn tất và không tháo thiết bị trong lúc ghi.

Hộp xác nhận là điểm kiểm tra quan trọng: USB nào sẽ bị ghi lại, tệp nào là nguồn và mọi dữ liệu cần giữ đã được chuyển ra khỏi USB hay chưa. Nếu một thông số không giống dự kiến, hủy ở đó để kiểm tra lại.

Sau khi công cụ báo hoàn tất, đóng chương trình và dùng thao tác tháo thiết bị phù hợp của Windows. Nếu Windows đề nghị định dạng một phân vùng không nhận diện được sau khi ghi, không chấp nhận chỉ để “sửa USB”: bố cục của phương tiện boot có thể khác với một USB lưu tệp thông thường.

Bài không yêu cầu chỉnh tính năng persistence. Một môi trường live không được cấu hình lưu bền vững không phải nơi bảo đảm giữ lại các tệp và thay đổi sau mỗi lần khởi động.

## 7. Nhánh Ubuntu: dùng Disks để ghi ảnh

Nếu Ubuntu Desktop có ứng dụng **Disks**, có thể chọn USB, dùng chức năng **Restore Disk Image**, chỉ định ISO và xác nhận ghi. Đây là thao tác ghi ảnh vào toàn thiết bị, không phải chức năng khôi phục tệp cá nhân đã xóa. [Tạo phương tiện trong quy trình cài Ubuntu Desktop](https://ubuntu.com/desktop/docs/en/latest/tutorial/install-ubuntu-desktop/).

Quy trình lab:

1. Mở Disks rồi cắm USB cần dùng.
2. Chọn thiết bị ở thanh bên và đối chiếu model, dung lượng với USB thực tế.
3. Đóng các cửa sổ hoặc ứng dụng đang dùng tệp trên USB.
4. Mở menu thao tác của ổ và chọn Restore Disk Image.
5. Chọn đúng ISO Ubuntu ở trường nguồn ảnh.
6. Kiểm tra lại thiết bị đích, xác nhận ghi và cung cấp quyền quản trị khi được yêu cầu.
7. Chờ tiến trình kết thúc, xem thông báo lỗi nếu có rồi eject thiết bị.

Nếu ứng dụng báo thiết bị đang bận, xác định tác vụ đang sử dụng nó và giải quyết theo ngữ cảnh. Không cưỡng ép tháo ổ đang phục vụ một tác vụ quan trọng chỉ để tiếp tục nhanh hơn.

Không cần định dạng trước thành một kiểu hệ thống tệp tùy ý khi đang dùng tuyến ghi ảnh theo hướng dẫn. Công cụ sẽ ghi cấu trúc ảnh theo phương thức của nó. Việc định dạng lại sau đó có thể làm mất nội dung boot vừa tạo.

Có những công cụ ghi ảnh khác trên Ubuntu hoặc macOS. Quy tắc vẫn giữ nguyên: nguồn ISO đúng, thiết bị đích được nhận diện, dữ liệu USB đã được xử lý và kết quả ghi được kiểm tra. Không dùng một quy trình dành cho loại máy khác mà bỏ qua điều kiện phần cứng.

## 8. Chọn USB trong boot menu của máy đích

### 8.1. Dùng menu boot một lần

Lưu công việc trong hệ điều hành hiện tại, cắm USB và khởi động lại. Mở menu boot bằng phím do nhà sản xuất quy định. Các phím như F12, Esc hoặc những phím khác xuất hiện trên nhiều máy, nhưng không có một phím chung cho mọi model.

Menu boot một lần giúp chọn phương tiện cho lần khởi động đó mà không nhất thiết thay thứ tự boot lâu dài. Nó khác với menu cấu hình firmware, dù hai giao diện có thể liên kết với nhau.

### 8.2. Khi có hai mục cho cùng một USB

Một ví dụ minh họa:

```text
UEFI: USB Flash Device
USB Flash Device
```

Nếu bài và máy đích yêu cầu UEFI, chọn mục UEFI tương ứng. Mục không có nhãn UEFI có thể là đường Legacy trong firmware có hỗ trợ, nhưng cách đặt tên tùy nhà sản xuất. Kiểm tra sau khi Ubuntu khởi động thay vì chỉ tin tên menu.

Với máy cài song song, lựa chọn phải nhất quán với kế hoạch boot của các hệ điều hành đang có. Nếu vô tình khởi động sai chế độ, hãy thoát, khởi động lại đúng mục và kiểm tra lại trước khi cài; không tiếp tục phân vùng để hy vọng bộ cài tự giải quyết mọi khác biệt.

### 8.3. Firmware không liệt kê USB

Kiểm tra tuần tự:

- ISO và kiến trúc có phù hợp máy đích không?
- Công cụ đã báo hoàn tất, có lỗi ghi hoặc kiểm tra không?
- USB có được cắm trực tiếp và nhận diện không?
- Menu đã chọn có phải menu thiết bị boot không?
- Cấu hình UEFI/Legacy và bố cục phương tiện có tương thích không?
- Firmware có chính sách giới hạn boot từ thiết bị ngoài không?

Đổi cổng hoặc thử một USB khác là cách thu thập thêm bằng chứng. Không nên thay nhiều thiết lập firmware cùng lúc, vì khi kết quả khác đi sẽ khó biết thay đổi nào có tác dụng.

## 9. Secure Boot là một cơ chế riêng

Secure Boot là cơ chế xác minh các thành phần khởi động theo khóa tin cậy, không phải tên khác của UEFI và không phải tính năng chỉ dành cho Windows. Ubuntu có các thành phần khởi động được ký cho những kiến trúc và quy trình được hỗ trợ. [UEFI Secure Boot trên Ubuntu](https://documentation.ubuntu.com/security/security-features/platform-protections/secure-boot/).

Vì vậy, không mặc định phải tắt Secure Boot trước khi thử bộ cài Ubuntu chính thức. Nếu có lỗi xác minh, ghi đúng thông báo, kiểm tra ảnh, phiên bản, trạng thái khóa hoặc chính sách firmware và hướng dẫn của nền tảng.

Driver hoặc kernel tự xây dựng có thể cần quy trình ký và đăng ký khóa riêng. Đó là vấn đề khác với việc USB chưa có trong menu hoặc ảnh sai kiến trúc; không giải quyết mọi lỗi bằng cùng một thay đổi Secure Boot.

Nếu máy đang dùng BitLocker hoặc cơ chế bảo vệ đĩa liên quan firmware, một số thay đổi boot hoặc firmware có thể khiến lần khởi động sau yêu cầu khóa phục hồi. Trước khi thay đổi những thiết lập đó, xác nhận bạn có phương án phục hồi và làm theo quy trình quản trị của máy. [Các điều kiện phục hồi BitLocker](https://learn.microsoft.com/en-us/windows/security/operating-system-security/data-protection/bitlocker/faq).

## 10. Kiểm tra chế độ thực sự đã boot

Trên phiên Ubuntu live hoặc môi trường cài đặt đầy đủ của **máy đích**, mở terminal hoặc shell phù hợp và chạy:

```bash
if [ -d /sys/firmware/efi ]; then
    printf '%s\n' 'Phiên hiện tại có giao diện firmware EFI'
else
    printf '%s\n' 'Không thấy giao diện EFI trong phiên hiện tại'
fi
```

Trong một phiên Linux khởi động thông thường trên PC, sự hiện diện của thư mục này là bằng chứng hệ thống đã boot theo UEFI. Nếu không có, kiểm tra lại ngữ cảnh và đường Legacy đã chọn. Đây là phép kiểm tra **phiên đang chạy**, không kết luận mọi khả năng mà phần cứng có. [Giải thích EFI trong tài liệu cộng đồng Ubuntu](https://help.ubuntu.com/community/ManualFullSystemEncryption/BasicsEFI).

Không dùng phép kiểm tra này từ WSL hoặc một container rồi suy chế độ boot của máy vật lý đang chuẩn bị cài. Nếu ở trong máy ảo, kết quả phản ánh firmware mà guest được cung cấp.

Nếu có `mokutil` trong môi trường và cần đọc trạng thái Secure Boot, có thể dùng:

```bash
mokutil --sb-state
```

Kết quả này trả lời câu hỏi về Secure Boot, khác với khả năng UEFI. Một phiên UEFI có thể có Secure Boot bật hoặc tắt. Nếu công cụ không có sẵn, bài không bắt buộc cài thêm chỉ để hoàn thành phần nhận diện chế độ boot.

## 11. Xác nhận USB hoạt động mà chưa cài lên ổ trong

Với ảnh Desktop phù hợp, chọn chế độ dùng thử khi giao diện cung cấp. Với ảnh Server, có thể quan sát trình cài và môi trường của nó; không nhầm trình cài Server với một desktop live.

Mục tiêu kiểm tra gồm:

1. USB đưa máy tới đúng môi trường Ubuntu.
2. Phiên bản và kiến trúc phù hợp ảnh đã chọn.
3. Chế độ boot được xác nhận theo kế hoạch.
4. Bạn chưa xác nhận phân vùng, định dạng hoặc cài lên ổ trong.
5. Máy có thể tắt đúng cách, tháo USB và quay về hệ thống cũ nếu đang có.

Có thể dùng các lệnh chỉ đọc khi môi trường cung cấp:

```bash
cat /etc/os-release
uname -m
lsblk -o NAME,SIZE,MODEL,TYPE,MOUNTPOINTS
```

Dùng danh sách đĩa để quan sát, không chọn một đĩa làm đích cài trong bài này. Việc nhìn thấy ổ trong từ phiên live cũng không có nghĩa nó tự được sửa hoặc cài lại.

Nếu chạy được môi trường live, hãy kiểm tra các phần cứng cần thiết trước khi quyết định cài lâu dài. Đồng thời, không xem một lần boot thành công là bảo đảm mọi driver hoặc tác vụ sau cài sẽ hoạt động như mong muốn.

## 12. Tình huống luyện tập

### Đề bài

Một máy PC có firmware UEFI và đang chạy Windows theo chế độ UEFI. Bạn tạo USB Ubuntu từ ISO đã kiểm tra. Boot menu hiển thị hai mục cho USB. Sau khi chọn một mục, Ubuntu mở được; trong phiên live không thấy `/sys/firmware/efi`.

Hãy trả lời:

1. USB boot được có chứng minh bạn đã chọn đúng chế độ cho kế hoạch cài song song không?
2. Nên làm gì trước khi tới màn hình phân vùng?
3. Có thể chỉ dựa vào bảng phân vùng của USB để kết luận cách Windows đang boot không?
4. Nếu sau khi ghi USB, Windows đề nghị format một phân vùng của USB, có nên đồng ý để chuẩn bị cài không?

### Tự đối chiếu

1. Chưa đủ. Dữ kiện về phiên live gợi ý cần kiểm tra đường boot; một lần khởi động thành công không tự xác nhận UEFI.
2. Thoát và khởi động lại bằng mục UEFI phù hợp, sau đó kiểm tra phiên mới. Cần nhất quán với kế hoạch của hệ điều hành đang có trước khi cài.
3. Không. USB và ổ hệ thống là hai thiết bị khác nhau, còn bảng phân vùng và chế độ firmware là hai lớp thông tin khác nhau.
4. Không nên format phương tiện vừa tạo chỉ để làm mất thông báo. Việc đó có thể phá nội dung boot; hãy đọc bố cục và dùng thao tác tháo thiết bị phù hợp.

## 13. Hồ sơ hoàn thành bài

| Nội dung | Kết quả cần ghi |
|---|---|
| Máy tạo USB và hệ điều hành | ... |
| Máy đích và kiến trúc | ... |
| ISO, nguồn và kết quả checksum | ... |
| USB: model, dung lượng và dấu hiệu nhận diện | ... |
| Công cụ ghi và phiên bản | ... |
| Cách ghi hoặc lựa chọn hệ thống đích | ... |
| Mục đã chọn trong boot menu | ... |
| Bằng chứng chế độ boot của phiên Ubuntu | ... |
| Kết quả quay về hệ thống cũ, nếu có | ... |
| Điều còn cần kiểm tra trước khi cài | ... |

Bài đạt mục tiêu khi bạn không chỉ có một USB mở được Ubuntu mà còn giải thích được ảnh nguồn, thiết bị đã ghi và chế độ boot thực tế. Những dữ kiện này giúp bước cài đặt tiếp theo diễn ra trên đúng phương tiện và đúng điều kiện firmware.