# Secure Boot, chữ ký module và quy trình đăng ký MOK

Sau khi cài một driver, bạn có thể gặp tình huống: quá trình biên dịch hoàn tất, tệp module tồn tại nhưng kernel vẫn từ chối nạp. Khi máy Ubuntu dùng Secure Boot, cần kiểm tra cả nguồn driver, bản kernel, chữ ký và khóa được tin cậy. Chạy lại trình cài đặt hoặc thêm `sudo` chưa chắc giải quyết đúng vấn đề.

Bài học trình bày chuỗi kiểm chứng đó và quy trình đăng ký Machine Owner Key, viết tắt là MOK. Phần thực hành bắt buộc chỉ đọc. Phần đăng ký khóa dành cho máy Ubuntu UEFI mà bạn quản lý, đã có driver cần thiết và chứng thư đúng nguồn; không phải bài yêu cầu thêm một khóa bất kỳ để quan sát màn hình màu xanh.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vai trò của Secure Boot, shim, chữ ký module và MOK.
- Phân biệt khóa riêng, chứng thư công khai và mật khẩu xác nhận đăng ký.
- Đọc trạng thái Secure Boot, metadata module và trạng thái yêu cầu MOK.
- Xác định khi nào cần đăng ký chứng thư, khi nào cần xử lý lỗi biên dịch hoặc tương thích.
- Thực hiện quy trình chuẩn bị, gửi yêu cầu, xác nhận qua MokManager và kiểm chứng sau khởi động lại.
- Bảo quản khóa ký và ghi nhận thay đổi để lần cập nhật kernel tiếp theo không trở thành một sự cố khó truy nguyên.

Không có một driver cụ thể được ấn định cho mọi người học. Nếu máy không có module bên thứ ba cần sử dụng, bạn vẫn hoàn thành phần khảo sát và bài tập tình huống. Không cài thêm driver không cần thiết để tạo ra nhu cầu đăng ký MOK.

## 2. Secure Boot bảo vệ một chuỗi thực thi

Trên hệ thống Ubuntu UEFI thông thường, có thể hình dung:

~~~text
UEFI firmware
    │ xác minh thành phần khởi động được tin cậy
    ▼
shim
    │ hỗ trợ chuỗi xác minh của bản phân phối
    ▼
bootloader
    │ nạp kernel được chấp nhận
    ▼
kernel
    │ kiểm tra module theo chính sách hiện hành
    ▼
module được nạp
~~~

Đây là sơ đồ về các vai trò, không phải cam kết mọi tệp của hệ điều hành đều được xác minh bằng cùng một cơ chế. Cấu hình boot thực tế có thể khác; bài này tập trung vào Ubuntu sử dụng shim.

Ubuntu sử dụng shim và các thành phần đã ký để nối chính sách tin cậy của firmware với thành phần do bản phân phối cung cấp. Module ngoài kernel cũng phải được chấp nhận theo chính sách của kernel. Xem [tài liệu Secure Boot của Ubuntu](https://documentation.ubuntu.com/security/security-features/platform-protections/secure-boot/).

Secure Boot không phải mã hóa ổ đĩa, không phải phần mềm chống mọi mã độc và không bảo đảm driver không có lỗi. Nó giúp trả lời câu hỏi về tính toàn vẹn và nguồn ký được cho phép trong chuỗi tương ứng. Việc quyết định tin cậy một bên ký vẫn cần cơ sở.

Ví dụ: một module đã ký đúng nhưng được viết sai vẫn có thể làm hệ thống hoạt động không ổn định. “Có chữ ký” không thay thế đánh giá nguồn driver, nhu cầu cài đặt hoặc kiểm tra chức năng.

## 3. Firmware db, MOK và keyring của kernel không phải một danh sách

Các tên sau thường bị gọi chung là “khóa Secure Boot”:

| Thành phần | Vai trò cần biết trong bài |
|---|---|
| `PK`, `KEK` | Thuộc cơ chế quản lý chính sách và cập nhật cơ sở dữ liệu của firmware |
| `db` | Cơ sở dữ liệu cho phép của firmware |
| `dbx` | Cơ sở dữ liệu thu hồi/cấm của firmware |
| MOK | Cơ sở dữ liệu do hệ sinh thái shim quản lý để người quản lý máy bổ sung tin cậy |
| Các keyring của kernel | Cấu trúc kernel dùng trong quyết định xác minh theo bản dựng và chính sách |

Đăng ký MOK không phải thao tác thay Platform Key, cũng không đồng nghĩa sửa `db` của firmware. Không vào chế độ quản lý khóa firmware và xóa khóa có sẵn chỉ vì một module không nạp.

shim có các biến lưu trạng thái MOK và bản thể hiện cho runtime; việc chuyển thông tin tin cậy tới kernel phụ thuộc chuỗi boot và bản dựng. Vì vậy, không áp dụng kết luận của Ubuntu với shim cho mọi kernel tùy biến hoặc môi trường khởi động khác. Tài liệu kỹ thuật về các biến: [MokVars của shim](https://github.com/rhboot/shim/blob/main/MokVars.txt).

Một trạng thái “khóa đã có trong MOK” là bằng chứng quan trọng nhưng vẫn cần kiểm tra module thực tế. Nó chưa chứng minh module được ký bởi khóa đó, tương thích với kernel hoặc đang hoạt động.

## 4. Ba thứ cần phân biệt khi ký và đăng ký

| Thành phần | Dùng để làm gì? | Có đưa vào yêu cầu MOK không? |
|---|---|---|
| Khóa riêng, ví dụ tệp `.priv` hoặc vật liệu trong thiết bị ký | Tạo chữ ký cho module | Không |
| Chứng thư X.509 chứa khóa công khai, thường có tệp `.der` hoặc `.pem` | Nhận diện khóa công khai và phục vụ xác minh | Dùng đúng chứng thư ở định dạng yêu cầu |
| Mật khẩu xác nhận đăng ký | Xác nhận yêu cầu tại MokManager trong lần xử lý tương ứng | Nhập qua lời nhắc; không phải khóa ký |

Đuôi tệp chỉ là quy ước đặt tên. `MOK.der` cần thực sự là chứng thư DER; không đổi đuôi một khóa riêng thành `.der` rồi import.

Khóa riêng không được đưa vào phiếu thực hành, kho mã, ticket hoặc tin nhắn hỗ trợ. Không dùng lệnh `cat` để “xem thử” nội dung khóa riêng. Chứng thư công khai có thể được dùng để đối chiếu, nhưng thông tin chủ thể và tên máy trong chứng thư vẫn nên được chia sẻ có mục đích.

Mật khẩu của yêu cầu MOK không phải mật khẩu đăng nhập Ubuntu, không phải mật khẩu khóa riêng và không phải fingerprint. Chọn mật khẩu riêng cho bước xác nhận; không ghi mật khẩu trong dòng lệnh, ảnh chụp hay báo cáo.

### 4.1. Ký module khác với tin cậy bên ký

~~~text
Khóa riêng + module đã xây dựng
             │ ký
             ▼
       Module có chữ ký

Chứng thư công khai
             │ đăng ký và xác nhận
             ▼
    Khóa được chấp nhận theo chính sách

Hai nhánh gặp nhau khi kernel xác minh module lúc nạp.
~~~

Có thể tồn tại một trong các tình huống:

| Module | Chứng thư liên quan | Nhận định |
|---|---|---|
| Chưa ký | Đã đăng ký | Đăng ký không tự thêm chữ ký vào tệp |
| Đã ký bằng khóa A | Chỉ khóa B đã đăng ký | Chưa có bằng chứng bên ký A được tin cậy |
| Đã ký phù hợp | Khóa phù hợp được tin cậy | Vẫn cần kiểm tra tương thích và kết quả nạp |
| Đã ký nhưng tệp bị thay đổi sau ký | Khóa đã đăng ký | Chữ ký có thể không còn xác minh được |

Kernel kiểm tra chữ ký khi nạp module. Tệp chứa metadata về bên ký không tự chứng minh chữ ký hợp lệ. Khóa riêng và khóa công khai có vai trò khác nhau trong quá trình này. Xem [cơ chế ký module của Linux](https://docs.kernel.org/admin-guide/module-signing.html).

## 5. Bắt đầu bằng khảo sát chỉ đọc

Trước khi chạm tới yêu cầu đăng ký, ghi ngữ cảnh:

~~~bash
date -Is
uname -r
uname -m
mokutil --version
~~~

Nếu `mokutil` chưa có, ghi nhận thiếu công cụ. Việc cài một gói bằng APT là thao tác riêng cần phù hợp môi trường; không tải một chương trình mang tên mokutil từ trang ngẫu nhiên.

### 5.1. Máy có đang khởi động bằng UEFI không?

~~~bash
if [ -d /sys/firmware/efi ]; then
    printf 'Có giao diện EFI trong môi trường hiện tại\n'
else
    printf 'Không thấy giao diện EFI trong môi trường hiện tại\n'
fi
~~~

Trong hệ thống Ubuntu bình thường, quan sát này giúp nhận biết môi trường boot. Trong container hoặc môi trường cứu hộ hạn chế, sự vắng mặt có thể phản ánh giới hạn truy cập; không dùng nó để suy luận toàn bộ cấu hình firmware máy chủ.

Không thể biến một phiên boot Legacy thành chuỗi Ubuntu UEFI/shim chỉ bằng việc tạo tệp chứng thư. Nếu môi trường không phù hợp, hoàn thành phần lý thuyết và dừng trước import.

### 5.2. Đọc trạng thái Secure Boot và MOK

~~~bash
mokutil --sb-state
mokutil --list-enrolled
mokutil --list-new
~~~

Các lệnh trên lần lượt hỗ trợ đọc trạng thái Secure Boot, các khóa đã đăng ký và các khóa đang chờ đăng ký. `--import` tạo yêu cầu từ chứng thư DER; không hoàn tất bước xác nhận. `--test-key` hỗ trợ kiểm tra một chứng thư cụ thể. Định nghĩa tùy chọn: [mokutil(1)](https://manpages.debian.org/trixie/mokutil/mokutil.1.en.html).

Không dùng một dòng `SecureBoot enabled` làm báo cáo trọn vẹn. Cần đọc toàn bộ đầu ra vì công cụ có thể nêu thêm trạng thái liên quan. Nếu biết shim validation đã bị thay đổi, phải ghi rõ; trạng thái firmware và chế độ xác minh ở lớp shim là hai điều cần xem xét riêng.

Một lỗi kiểu “EFI variables are not supported” không phải thông báo chứng thư sai. Kiểm tra chế độ boot, môi trường và quyền truy cập trước.

### 5.3. Ghi nhận chính sách kernel khi có dữ liệu

Nếu giao diện sau tồn tại và được phép đọc:

~~~bash
cat /sys/kernel/security/lockdown
~~~

Kết quả giúp bổ sung ngữ cảnh chính sách. Nếu tệp không có hoặc bị từ chối quyền, ghi giới hạn. Không kết luận “mọi module đều được phép” từ việc không đọc được tệp.

Không chỉnh tham số boot, không tắt validation và không thay đổi Secure Boot trong phần khảo sát. Nếu chính sách hiện tại khác mong muốn, cần xử lý như một thay đổi cấu hình riêng.

## 6. Xác định đúng module và đúng kernel

Lỗi chữ ký chỉ có ý nghĩa khi đang xét đúng tệp.

Dùng tên module thực tế mà driver của bạn cung cấp; `TEN_MODULE` trong mẫu sau là chỗ giữ chỗ, không phải tên để chạy:

~~~text
modinfo -n TEN_MODULE
modinfo -F vermagic TEN_MODULE
modinfo -F signer TEN_MODULE
modinfo -F sig_key TEN_MODULE
modinfo -F sig_hashalgo TEN_MODULE
modprobe -n -v TEN_MODULE
~~~

`modinfo` đọc metadata; `-n` lấy vị trí; `-F` chọn trường. Một số trường có thể rỗng hoặc không tồn tại. `modinfo -k RELEASE` đọc cho kernel khác mà không thay kernel đang chạy. Xem [modinfo(8)](https://manpages.debian.org/bookworm/kmod/modinfo.8.en.html).

Cần kiểm tra:

- Đường dẫn thuộc cây của kernel đang chạy hay một kernel khác?
- Có nhiều bản module với cùng tên không?
- Tệp do gói bản phân phối, gói nhà cung cấp hay DKMS quản lý?
- Metadata bên ký có thay đổi sau một lần xây dựng lại không?
- Kế hoạch `modprobe` có đi qua cấu hình/hook hoặc phụ thuộc khác không?

Dry-run không thực sự nạp nên chưa kiểm tra chữ ký ở kernel. Metadata `signer` cũng không phải một phép xác minh mật mã hoàn chỉnh. Chỉ dùng tên subject giống nhau để nối module và chứng thư là chưa đủ: hai khóa khác nhau có thể mang cùng tên dễ đọc.

Nếu máy vừa cập nhật kernel nhưng chưa reboot, phân biệt bản đang chạy và bản đã cài. Một module được xây cho kernel B không trở thành phù hợp với kernel A nhờ đăng ký thêm MOK.

## 7. Kiểm tra chứng thư trước khi yêu cầu tin cậy

Bạn cần xác định chứng thư do quy trình cài đặt hoặc quản lý driver nào tạo ra. Không chọn một tệp chỉ vì tên là `MOK.der`.

Trên một số cấu hình Ubuntu, chứng thư dùng cho module nằm ở:

~~~text
/var/lib/shim-signed/mok/MOK.der
~~~

DKMS có thể dùng vị trí khác, chẳng hạn dưới `/var/lib/dkms`, hoặc vị trí do quản trị viên cấu hình. Đường dẫn trong bài là ví dụ để tra cứu, không phải quy tắc bắt buộc. Cần dựa vào tài liệu của gói, log xây dựng và cấu hình quản lý khóa thực tế.

### 7.1. Đọc danh tính và fingerprint

Nếu đã xác định đúng chứng thư DER hiện có, có thể đặt biến Bash:

~~~bash
cert_path=/var/lib/shim-signed/mok/MOK.der
test -f "$cert_path"
printf 'Mã kiểm tra tệp tồn tại: %s\n' "$?"
~~~

Nếu không có tệp, dừng nhánh dùng đường dẫn này. Không tạo tệp trống, không lấy chứng thư từ một máy khác rồi tiếp tục.

Đọc thông tin công khai:

~~~bash
openssl x509 -inform DER -in "$cert_path" -noout \
    -subject -issuer -serial -dates
openssl x509 -inform DER -in "$cert_path" -noout \
    -fingerprint -sha256
~~~

OpenSSL hỗ trợ đọc định dạng chứng thư, hiển thị chủ thể, bên phát hành, thời hạn và fingerprint. Tham khảo [openssl-x509](https://docs.openssl.org/3.0/man1/openssl-x509/).

Fingerprint SHA-256 là dấu vân tay của chứng thư, không phải mật khẩu và không phải nội dung khóa riêng. Để xác nhận chứng thư đúng nguồn, so sánh với thông tin được ghi nhận từ quy trình đã tin cậy. Tự tính fingerprint của một tệp vừa tải chỉ nhận diện tệp đó; chưa chứng minh ai đã cung cấp nó.

Ví dụ về lỗi suy luận:

> “Tên CN có chữ Ubuntu nên chắc đây là khóa của Ubuntu.”

Tên chủ thể có thể được người tạo chứng thư đặt tùy ý. Cần xem nguồn tệp và đối chiếu nhận diện, không chỉ đọc tên dễ hiểu.

### 7.2. So sánh cùng thuật toán

Một giao diện có thể hiển thị fingerprint theo thuật toán khác. Nếu MokManager hiển thị SHA-1 còn phiếu chuẩn bị ghi SHA-256, hai chuỗi khác nhau là điều bình thường; không kết luận ngay chứng thư đã bị đổi.

Nếu cần đối chiếu với giao diện chỉ hiển thị SHA-1, tính thêm từ **chính chứng thư đã xác định**:

~~~bash
openssl x509 -inform DER -in "$cert_path" -noout \
    -fingerprint -sha1
~~~

Việc này phục vụ so sánh nhận diện với giao diện, không chọn SHA-1 làm thuật toán ký module. Nên lưu cả tên thuật toán bên cạnh fingerprint để tránh so nhầm. Các phiên bản MokManager có thể trình bày thông tin khác nhau; tham khảo cách hiển thị trong [mã nguồn MokManager](https://github.com/rhboot/shim/blob/main/MokManager.c).

Không coi việc tên subject và issuer giống nhau là bằng chứng đủ rằng module được ký bằng chứng thư đang xem. Cũng không đồng nhất `sig_key` của module với fingerprint toàn bộ chứng thư: các trường này có thể là những định danh khác nhau.

### 7.3. Kiểm tra trạng thái của đúng chứng thư

~~~bash
mokutil --test-key "$cert_path"
test_key_rc=$?
printf 'Mã thoát kiểm tra khóa: %s\n' "$test_key_rc"
~~~

Đọc cả thông báo lẫn mã thoát. Nếu công cụ không truy cập được dữ liệu EFI hoặc không đọc được chứng thư, không diễn giải như một kết luận chắc chắn “chưa đăng ký”.

So sánh với:

~~~bash
mokutil --list-new
mokutil --list-enrolled
~~~

Ba trạng thái nên ghi riêng:

| Trạng thái | Ý nghĩa cho bước tiếp theo |
|---|---|
| Chưa tìm thấy đăng ký và không có yêu cầu liên quan | Có thể cần tạo yêu cầu nếu chứng thư đã được xác minh và thực sự cần dùng |
| Có yêu cầu chờ cho đúng chứng thư | Chuẩn bị xử lý yêu cầu hiện tại; không tạo thêm một khóa khác |
| Đã đăng ký | Không import lại chỉ để chữa mọi lỗi module; kiểm tra chữ ký thực tế và tương thích |

## 8. Chọn việc cần làm theo bằng chứng

~~~text
Driver có thực sự cần cho máy này?
    ├─ Chưa rõ → xác định nhu cầu và nguồn driver
    └─ Có
        │
        ▼
Module đã được xây/cài cho kernel mục tiêu?
    ├─ Chưa → xử lý quy trình xây/cài
    └─ Rồi
        │
        ▼
Module có chữ ký theo quy trình đáng tin?
    ├─ Chưa → xử lý bước ký trong quy trình gói/DKMS
    └─ Có
        │
        ▼
Chứng thư cần dùng đã được chấp nhận?
    ├─ Chưa → chuẩn bị yêu cầu MOK nếu môi trường hỗ trợ
    └─ Rồi → kiểm tra nạp, log và chức năng
~~~

Sơ đồ không có nhánh “thất bại thì tắt Secure Boot”. Mục tiêu là tìm khâu còn thiếu, giữ chính sách bảo vệ được yêu cầu và thu hẹp phạm vi thay đổi.

Một số module do bản phân phối cung cấp đã được ký và tin cậy theo chuỗi có sẵn. Chúng không yêu cầu mỗi người dùng tạo MOK riêng. Ngược lại, một driver xây cục bộ có thể cần khóa của quy trình cục bộ.

Nếu nhà cung cấp driver đã có cơ chế ký được hỗ trợ, ưu tiên làm theo cơ chế đó. Không tự tạo cặp khóa mới ở mỗi lần có lỗi; điều này làm tăng số bên ký và gây khó xác định module nào cần tin khóa nào.

## 9. Vai trò của DKMS và quy trình gói Ubuntu

DKMS giúp xây module bên thứ ba cho các kernel phù hợp. Trạng thái xây dựng có thể đọc bằng:

~~~bash
dkms status
~~~

Một dòng trạng thái DKMS không chứng minh đầy đủ rằng module đã được kernel hiện tại chấp nhận. Cần tách:

~~~text
đã có mã nguồn
   → đã xây thành công
   → đã ký
   → đã cài vào cây module đúng kernel
   → khóa được chấp nhận
   → nạp thành công
   → thiết bị/chức năng hoạt động
~~~

Trong các phiên bản DKMS có hỗ trợ ký tự động, khóa và chứng thư có thể do DKMS tạo hoặc được chỉ định trong cấu hình. DKMS ký module trong quy trình xây dựng trước bước nén. Đường dẫn khóa có thể cấu hình; không áp một vị trí cho mọi bản Ubuntu. Xem [tài liệu DKMS về ký module](https://github.com/dkms-project/dkms/blob/main/README.md#module-signing).

Ubuntu có cơ chế phối hợp gói, ký và yêu cầu đăng ký MOK. Nếu trình cài đã tạo một yêu cầu, tiếp tục xác minh yêu cầu đó thay vì vừa chạy quy trình tự động vừa import một chứng thư khác. Sau khi kernel cập nhật, cần module được xây và ký cho kernel mới; MOK không thay thế việc xây lại.

### 9.1. Khi trình cài hỏi tạo mật khẩu đăng ký

Đọc thông báo để xác định:

1. Gói nào đang được cài hoặc cấu hình?
2. Module nào sẽ được xây?
3. Chứng thư nào được dùng để ký?
4. Có cần xác nhận tại màn hình boot sau không?
5. Máy có console để hoàn tất bước đó không?

Nếu đã đặt mật khẩu trong quy trình gói và `--list-new` cho thấy đúng chứng thư đang chờ, không cần import trùng theo hướng dẫn thủ công chỉ để “chắc hơn”.

Một công cụ như `update-secureboot-policy` có thể xuất hiện trong quy trình Ubuntu. Không chạy công cụ đó không tham số từ một bài hướng dẫn cũ khi chưa đọc cách dùng của phiên bản cài trên máy. Bài này dùng `mokutil` để trình bày rõ trạng thái yêu cầu; không thay thế quản lý khóa của gói bằng một cặp khóa tự tạo.

### 9.2. Tại sao không ký thủ công mọi tệp trong /lib/modules?

Tệp có thể thuộc gói hoặc cây DKMS và sẽ được thay thế khi cập nhật. Một vòng lặp ký tất cả tệp không giải thích được nguồn module, khóa cần dùng hay tác động đối với tính toàn vẹn của gói.

Nếu module cần được ký lại sau mỗi lần xây, đưa việc ký vào quy trình xây/cài được hỗ trợ. Không dùng một script chỉnh hàng loạt các module của hệ thống để chữa một lỗi chưa được phân loại.

## 10. Quy trình đăng ký MOK có điểm kiểm chứng

Phần này mô tả thao tác quản trị có thay đổi trạng thái. Chỉ thực hiện khi có nhu cầu driver cụ thể, đúng chứng thư đã được kiểm tra và bạn quản lý máy. Đọc trọn quy trình trước khi tạo yêu cầu.

### 10.1. Chuẩn bị trước khi import

| Điều kiện | Vì sao cần |
|---|---|
| Hệ thống Ubuntu UEFI đi qua shim phù hợp | Cần đường xử lý MokManager |
| Chứng thư được xác minh nguồn và fingerprint | Đăng ký là quyết định mở rộng tin cậy |
| Biết module nào dùng khóa này | Có tiêu chí kiểm chứng sau thay đổi |
| Biết trạng thái chờ hiện tại | Tránh xử lý nhầm yêu cầu của công việc khác |
| Có console boot và bàn phím | SSH không thao tác được màn hình trước hệ điều hành |
| Có thời gian reboot và cách khôi phục | Việc xác nhận diễn ra ngoài phiên desktop hiện tại |
| Khóa riêng được bảo vệ theo quy trình ký | Không để việc thêm tin cậy đi kèm lộ khả năng ký |

Đối với máy ảo, cần console hiển thị màn hình firmware/MokManager, không chỉ terminal SSH. Không phải mọi VM đều có UEFI Secure Boot được cấu hình; không thay toàn bộ kiểu boot của VM chỉ để làm bài.

Đối với máy dùng chung, phối hợp thời điểm khởi động lại và quản lý yêu cầu đang chờ. Không có thao tác tự động reboot trong một script đọc trạng thái.

### 10.2. Ghi trạng thái trước

~~~bash
uname -r
mokutil --sb-state
mokutil --list-new
mokutil --test-key "$cert_path"
~~~

Biến `cert_path` phải đang trỏ tới chứng thư đã xác minh, không phải đường dẫn lấy từ ví dụ một cách máy móc.

Nếu đã có các chứng thư chờ không thuộc công việc hiện tại, dừng trước thay đổi để xác định chủ sở hữu. Không ghi đè hoặc hủy yêu cầu của người khác.

Nếu chứng thư đã đăng ký, không cần làm bước import. Chuyển sang kiểm tra module và chức năng.

### 10.3. Gửi yêu cầu cho chứng thư đã xác định

Chỉ trong nhánh cần đăng ký:

~~~bash
sudo mokutil --import "$cert_path"
import_rc=$?
printf 'Mã thoát gửi yêu cầu: %s\n' "$import_rc"
~~~

Nhập mật khẩu xác nhận tại lời nhắc và nhập lại theo yêu cầu. Đừng đưa mật khẩu thành đối số, biến trong script hoặc ghi vào phiếu thực hành.

Nếu lệnh báo lỗi, giữ nguyên thông báo và dừng. Không lặp lại bằng nhiều chứng thư khác nhau để xem cái nào “vào được”.

Nếu lệnh thành công, đọc:

~~~bash
mokutil --list-new
~~~

Đối chiếu chứng thư/fingerprint với phiếu chuẩn bị. Ghi trạng thái là **đã tạo yêu cầu chờ**, không phải **đã đăng ký xong**.

### 10.4. Khởi động lại và xác nhận qua MokManager

Lưu công việc và khởi động lại theo kế hoạch của máy. Tại console, trình tự thông thường là:

1. Vào màn hình quản lý MOK khi có lời nhắc.
2. Chọn `Enroll MOK` cho yêu cầu đăng ký.
3. Dùng `View key` hoặc mục xem thông tin tương ứng để đối chiếu chứng thư và fingerprint.
4. Khi đúng chứng thư và đúng yêu cầu, tiếp tục và xác nhận.
5. Nhập mật khẩu đã đặt khi tạo yêu cầu.
6. Chọn khởi động lại khi MokManager yêu cầu.

Tên mục, thứ tự màn hình và cách hiện fingerprint có thể khác theo phiên bản. Không nhấn theo một chuỗi phím cố định nếu thông tin trên màn hình không khớp. Hướng dẫn về import và xác nhận qua MokManager: [Ubuntu — How to sign things for Secure Boot](https://ubuntu.com/blog/how-to-sign-things-for-secure-boot).

Đây là xác nhận tại console trước khi hệ điều hành hoạt động đầy đủ. Mật khẩu ở bước `sudo` không thay thế xác nhận này.

Nếu không nhận ra chứng thư, chọn hủy hoặc tiếp tục boot mà không đăng ký khóa đó. Nếu nhớ sai mật khẩu, không đổi sang chức năng tắt validation. Khi vào lại Ubuntu, kiểm tra yêu cầu hiện tại và chuẩn bị lại đúng quy trình.

### 10.5. Khi không thấy màn hình MokManager

Không kết luận ngay máy đã tự hoàn tất. Sau khi vào Ubuntu, kiểm tra:

- Yêu cầu còn trong `--list-new` không?
- `--test-key` báo gì với đúng chứng thư?
- Máy đã boot qua đường Ubuntu/shim dự kiến chưa?
- Console VM có hiển thị đúng màn hình trước boot không?
- Bạn có bỏ qua lời nhắc hoặc đã xử lý yêu cầu khác không?

Chỉ đọc và xác định nguyên nhân. Không đổi BootOrder, xóa boot entry hoặc tắt Secure Boot từ một giả thuyết chưa kiểm chứng.

## 11. Kiểm chứng sau khi xác nhận

### 11.1. Xác minh đăng ký và chính sách

Sau khi vào lại Ubuntu:

~~~bash
uname -r
mokutil --sb-state
mokutil --test-key "$cert_path"
mokutil --list-new
~~~

Nếu đang mở terminal mới, cần đặt lại `cert_path` về **đúng chứng thư đã kiểm tra**. Biến shell của phiên cũ không tự tồn tại sau reboot.

Tiêu chí của nhánh đăng ký thành công:

- Công cụ xác nhận đúng chứng thư đã đăng ký.
- Yêu cầu tương ứng không còn nằm trong danh sách chờ.
- Trạng thái Secure Boot và xác minh vẫn phù hợp mục tiêu.
- Không dựa vào việc màn hình MokManager từng xuất hiện để kết luận.

Nếu danh sách chờ rỗng nhưng khóa chưa đăng ký, có thể yêu cầu đã bị hủy hoặc quá trình chưa hoàn tất như dự kiến. “Không còn pending” và “đã enrolled” phải được kiểm tra riêng.

### 11.2. Xác minh module cho kernel đang chạy

Đọc lại đường dẫn và metadata vì sau reboot có thể đã chuyển kernel:

~~~text
modinfo -n TEN_MODULE
modinfo -F vermagic TEN_MODULE
modinfo -F signer TEN_MODULE
modprobe -n -v TEN_MODULE
~~~

Thay `TEN_MODULE` bằng module đã được chọn trong kế hoạch driver. Đừng dùng một tên bất kỳ chỉ để tạo ảnh chụp thành công.

Nếu cần nạp và thao tác đó phù hợp phạm vi máy:

~~~text
sudo modprobe TEN_MODULE
~~~

Lưu mã thoát ngay sau lệnh thật. Sau đó kiểm tra danh sách module và trạng thái thiết bị. Một module đã tự nạp trong quá trình boot có thể làm yêu cầu `modprobe` thành công mà không có thay đổi mới. Cách hiểu dry-run và hành vi khi đã nạp được nêu trong [modprobe(8)](https://manpages.debian.org/bookworm/kmod/modprobe.8.en.html).

Không gỡ một driver đang dùng chỉ để tái tạo lỗi chữ ký. Nếu phiên bản trên đĩa mới được thay nhưng bản cũ vẫn đang nạp, ghi rõ giới hạn này và dùng kế hoạch khởi động lại/bảo trì của driver.

### 11.3. Đọc log và kiểm tra chức năng

Ví dụ đọc log kernel của lần boot hiện tại:

~~~bash
journalctl -k -b --no-pager
~~~

Hoặc thu hẹp theo mốc thao tác:

~~~bash
journalctl -k -b --since "10 minutes ago" --no-pager
~~~

Nếu không có dữ liệu journal phù hợp và được cấp quyền, có thể đọc `dmesg`. Không xóa log và không giả định chỉ một chuỗi “key” sẽ tìm thấy mọi lỗi liên quan.

Chọn tiêu chí chức năng theo driver:

| Nhóm driver | Ví dụ điều cần xác nhận thêm |
|---|---|
| Mạng | Thiết bị gắn đúng driver, liên kết và chức năng mạng theo bài kiểm tra của máy |
| Đồ họa | Thiết bị dùng đúng driver, phiên hiển thị hoặc tính toán hoạt động theo nhu cầu |
| Phần mềm ảo hóa | Module cần thiết và chức năng khởi động VM được hỗ trợ |
| Thiết bị ngoại vi | Thiết bị được nhận và chức năng đích hoạt động |

Tên module xuất hiện trong `lsmod` chưa đủ để kết luận thiết bị tốt. Tương tự, một thiết bị hoạt động nhờ driver khác không chứng minh driver mục tiêu đã nạp.

Một báo cáo chính xác có thể là:

> Đã xác nhận chứng thư dự kiến được đăng ký và chính sách Secure Boot vẫn như kế hoạch. Module cho kernel đang chạy được nạp mà không gặp lỗi chữ ký. Chưa hoàn thành kiểm thử chức năng thiết bị.

Đừng nâng phần chưa kiểm thử thành kết quả đạt.

## 12. Ký thủ công: hiểu đúng để không áp dụng nhầm

Quy trình dùng gói/DKMS đã hỗ trợ ký nên tiếp tục qua cơ chế đó. Ký thủ công chỉ phù hợp khi bạn đang quản lý một module tùy biến và hiểu toàn bộ quy trình xây, ký, cài và cập nhật.

Bài này không yêu cầu tạo khóa mới hoặc sửa module hệ thống. Cú pháp sau là mẫu để hiểu công cụ, không phải lệnh chạy nguyên trạng:

~~~text
DUONG_DAN_SIGN_FILE sha256 KHOA_RIENG CHUNG_THU MODULE_CHUA_NEN.ko
~~~

Trong đó:

| Vị trí | Nội dung phải được xác định |
|---|---|
| `DUONG_DAN_SIGN_FILE` | Công cụ `scripts/sign-file` phù hợp quy trình xây kernel |
| `sha256` | Thuật toán được hỗ trợ bởi môi trường mục tiêu |
| `KHOA_RIENG` | Khóa riêng do quy trình ký quản lý |
| `CHUNG_THU` | Chứng thư tương ứng với khóa riêng |
| `MODULE_CHUA_NEN.ko` | Sản phẩm module đúng kernel, đã hoàn tất các thay đổi nội dung trước ký |

`sign-file` thay đổi tệp module bằng việc gắn chữ ký. Không chạy trên một tệp do gói quản lý nếu chưa có kế hoạch xử lý quyền sở hữu, cập nhật và phục hồi.

Thứ tự khái niệm:

~~~text
Xây module đúng kernel
    → hoàn tất xử lý nội dung cần thiết
    → ký module
    → nén nếu quy trình yêu cầu
    → cài/đăng ký qua quy trình quản lý module
    → kiểm tra việc nạp
~~~

Không đưa trực tiếp một tệp `.ko.zst` hoặc `.ko.xz` vào cú pháp ký cho tệp module chưa nén. Không sửa hoặc strip nội dung đã ký rồi coi chữ ký cũ vẫn hợp lệ. Tham khảo phần ký thủ công và giới hạn sau ký trong [tài liệu module signing của kernel](https://docs.kernel.org/admin-guide/module-signing.html).

### 12.1. Không nhầm công cụ ký EFI với công cụ ký module

Một bootloader EFI hoặc ảnh kernel EFI và một loadable module `.ko` không phải cùng loại đối tượng. Các ví dụ ký EFI bằng công cụ dành cho PE/EFI không tự áp dụng cho `.ko`.

Cũng không giả định một MOK dùng cho module có thể dùng để tin mọi thành phần boot. Chứng thư do quy trình Ubuntu tạo có thể có giới hạn mục đích sử dụng. Nếu nhiệm vụ là ký kernel hoặc bootloader tùy biến, phải theo tài liệu riêng cho đối tượng đó.

### 12.2. Khi nào cần ký lại?

Cần xét lại chữ ký khi sản phẩm module thay đổi, chẳng hạn sau khi xây cho kernel mới. Đăng ký chứng thư không phải thao tác ký lại mọi tệp.

Ngược lại, nếu quy trình tiếp tục dùng cùng khóa đã đăng ký, không nhất thiết đăng ký MOK lại sau mỗi lần xây. Kiểm tra danh tính khóa thực tế thay vì dựa vào tên tệp: việc tạo lại khóa có thể giữ nguyên tên `MOK.der` nhưng sinh ra khóa khác.

## 13. Phân loại lỗi trước khi chọn cách xử lý

| Dấu hiệu | Điều nên kiểm tra | Không nên suy ra ngay |
|---|---|---|
| Module không có cho kernel hiện tại | Kết quả xây/cài, phiên bản kernel đang chạy | “Phải thêm MOK” |
| `Invalid module format` | Kiến trúc, phiên bản/giao diện, log | “Mọi lỗi đều là Secure Boot” |
| Khóa/chữ ký bị từ chối | Tệp thực tế, nguồn ký, chứng thư và trạng thái tin cậy | “Có signer nên kernel phải chấp nhận” |
| `modinfo` có bên ký nhưng vẫn lỗi | Đúng tệp chưa, chữ ký hợp lệ chưa, kernel tin khóa nào | “Tên subject giống nhau là đủ” |
| `--import` thành công, driver vẫn bị chặn | Yêu cầu đã được xác nhận chưa | “Import là enrolled” |
| `--test-key` xác nhận đăng ký nhưng driver lỗi | Module có ký bằng khóa tương ứng, đúng kernel và đúng quy trình không | “Đăng ký thành công là driver chắc chắn tốt” |
| Không thấy MokManager | Pending, đường boot, console, thao tác trước đó | “Máy không hỗ trợ Secure Boot” |
| Không truy cập được EFI variables | Chế độ boot, môi trường, quyền truy cập | “Chứng thư hỏng” |
| Không đọc được log | Quyền và nguồn log | “Kernel không có lỗi” |

Thông báo chính xác thay đổi theo phiên bản. Ghi nguyên văn kết quả thật thay vì ép nó vào một ví dụ có sẵn.

### 13.1. Một câu “verification failed” có thể chưa đủ kết luận

Hãy đọc cả dòng log và trạng thái cuối. Một cảnh báo ở chế độ chính sách này không nhất thiết có cùng hệ quả với một lỗi từ chối ở chế độ khác. Cần có mã thoát, trạng thái module và ngữ cảnh chính sách.

Nếu kernel đang thực thi lockdown, các hạn chế có thể ảnh hưởng thao tác dù người dùng có quyền root. Tài liệu [kernel_lockdown(7)](https://man7.org/linux/man-pages/man7/kernel_lockdown.7.html) giúp giải thích lớp chính sách này.

Không lặp một lệnh nạp với tùy chọn ép bỏ kiểm tra. Việc vượt kiểm tra phiên bản hoặc giảm chính sách không xác nhận module đúng.

### 13.2. Tình huống sau cập nhật kernel

Giả sử:

~~~text
Trước cập nhật:
- Kernel A
- Module được xây cho A
- Ký bằng khóa K
- Chứng thư K đã đăng ký
- Chức năng hoạt động

Sau cập nhật:
- Kernel B đang chạy
- DKMS báo xây module cho B thất bại
- Chứng thư K vẫn đã đăng ký
~~~

Vấn đề đang có bằng chứng là thiếu bản module xây thành công cho B. Import lại chứng thư K không sửa lỗi biên dịch, không tạo các symbol tương thích và không tự cài module vào cây B.

Bước tiếp theo là đọc trạng thái/log xây dựng của đúng gói cho B rồi xử lý theo quy trình driver. Không tạo khóa K2 chỉ vì hệ thống vừa cập nhật.

## 14. Quản lý vòng đời khóa và yêu cầu

### 14.1. Chứng thư còn trên đĩa không đồng nghĩa đã đăng ký

Xóa tệp chứng thư công khai khỏi filesystem không rút tin cậy đã lưu trong MOK. Ngược lại, chứng thư có trên đĩa không chứng minh đã đăng ký.

Mật khẩu đăng ký hết vai trò sau quá trình xác nhận tương ứng không làm khóa riêng tự biến mất. Khóa riêng cần chính sách lưu trữ và quyền truy cập riêng.

### 14.2. Hủy yêu cầu chờ và gỡ khóa đã đăng ký là hai việc

`mokutil` phân biệt hủy yêu cầu import hiện tại với tạo yêu cầu xóa chứng thư đã đăng ký. Không dùng lệnh reset danh sách để dọn bài thực hành.

Nếu lỡ gửi một yêu cầu và chưa xác nhận, trước hết đọc `--list-new`. Chỉ cân nhắc hủy khi đã biết toàn bộ yêu cầu hiện tại thuộc công việc của mình. Một thao tác hủy có thể ảnh hưởng cả yêu cầu chờ, không phải chỉ tệp bạn đang nghĩ tới.

Bài này không yêu cầu gỡ một MOK đã đăng ký để “trả máy về sạch”. Một khóa có thể đang được nhiều module sử dụng, bao gồm module cần cho lần boot sau. Mọi thay đổi thu hồi phải có danh sách đối tượng phụ thuộc và cách khôi phục.

### 14.3. Khóa riêng bị mất và khóa riêng bị lộ

| Sự kiện | Hệ quả cần nghĩ tới |
|---|---|
| Mất khóa riêng, chứng thư vẫn đã đăng ký | Module cũ còn chữ ký có thể vẫn dùng được; quy trình không còn khả năng tạo chữ ký mới bằng khóa đó |
| Lộ khóa riêng | Người giữ khóa có khả năng tạo chữ ký tương ứng; cần quy trình xử lý và thay khóa |
| Tạo khóa mới cùng tên tệp | Không phải cùng danh tính mật mã |
| Xóa khóa trên máy A | Không tự thu hồi tin cậy trên máy B |

Không giữ bản sao khóa riêng trong thư mục dự án chia sẻ chỉ để thuận tiện cho lần cập nhật sau. Nếu dùng dịch vụ hoặc thiết bị ký, bảo vệ quyền sử dụng nó theo quy trình quản trị.

### 14.4. Ghi nhận để cập nhật lần sau

Tối thiểu cần biết: khóa thuộc quy trình nào, chứng thư/fingerprint, người quản lý, module/gói liên quan, vị trí quản lý khóa và quy trình ký lại. Không cần ghi khóa riêng hay mật khẩu.

Với máy ảo, snapshot đĩa không phải lúc nào cũng bao gồm toàn bộ trạng thái UEFI/NVRAM. Trước khi coi snapshot là phương án quay lại trạng thái khóa, kiểm tra khả năng cụ thể của nền tảng ảo hóa.

## 15. Thực hành A — lập phiếu khảo sát chỉ đọc

### 15.1. Phạm vi

Thực hiện trên máy Ubuntu bạn được phép quan sát. Không tạo khóa, không import, không reboot và không nạp/gỡ module trong phần này.

Nếu môi trường là container, Legacy boot hoặc thiếu công cụ, ghi nhận rõ giới hạn. Bạn vẫn có thể hoàn thành bài bằng việc phân tích tình huống ở phần sau.

### 15.2. Các bước

**Bước A1 — ghi ngữ cảnh:**

~~~bash
date -Is
uname -r
uname -m
mokutil --version
mokutil --sb-state
~~~

Ghi máy vật lý/VM/container và kết quả quan sát EFI.

**Bước A2 — phân biệt danh sách hiện tại:**

~~~bash
mokutil --list-enrolled
mokutil --list-new
~~~

Không cần chép mọi chứng thư công khai vào bài nộp. Chọn thông tin liên quan, nhưng không bỏ qua việc có yêu cầu chờ ngoài công việc của mình.

**Bước A3 — chọn module có nhu cầu thực tế nếu có:**

Tra đường dẫn, `vermagic` và các trường chữ ký bằng mẫu ở phần 6. Nếu không có driver bên thứ ba đang quản lý, ghi “không chọn module để thay đổi” và không tự cài thêm.

**Bước A4 — đọc chứng thư nếu đã xác định nguồn:**

Dùng OpenSSL đọc chứng thư công khai và tính fingerprint. Chỉ sử dụng `--test-key` với đúng chứng thư đó. Nếu chưa biết nguồn, dừng tại ghi nhận đường dẫn chưa xác minh; không đưa nó vào yêu cầu tin cậy.

**Bước A5 — viết kết luận theo ba mức:**

| Mức kết luận | Ví dụ |
|---|---|
| Đã quan sát | Công cụ báo Secure Boot enabled; chứng thư đã xác định có trạng thái đăng ký tương ứng |
| Giả thuyết cần kiểm tra | Lỗi module có thể liên quan đến chữ ký nhưng chưa có log đúng thời điểm |
| Chưa thực hiện | Chưa import, chưa reboot, chưa xác minh việc nạp mới |

Không chấm một bài chỉ đọc là thất bại vì chưa có thay đổi. Ngược lại, không ghi “đã hoàn tất MOK enrollment” khi mới đọc trạng thái.

### 15.3. Tiêu chí hoàn thành

Phiếu cần trả lời được:

1. Đang khảo sát môi trường và kernel nào?
2. Secure Boot và thông tin xác minh đọc được là gì?
3. Có yêu cầu chờ không; nó có thuộc công việc hiện tại không?
4. Nếu có chứng thư mục tiêu, đã xác minh nguồn và fingerprint bằng cách nào?
5. Có bằng chứng nào liên hệ module với quy trình ký của chứng thư đó?
6. Chưa đủ dữ liệu ở điểm nào?
7. Có thay đổi nào được thực hiện không?

Một câu trả lời “không đủ điều kiện đăng ký vì không có nhu cầu driver và chưa có chứng thư đã xác minh” là kết quả phù hợp.

## 16. Thực hành B — áp dụng quy trình khi thật sự cần đăng ký

Phần này tùy chọn. Không cần hoàn thành để đạt phần lý thuyết.

Chỉ làm khi bạn quản lý một máy Ubuntu UEFI phù hợp, có driver cần thiết được lấy từ nguồn đã kiểm tra và có chứng thư do đúng quy trình ký quản lý. Cần có console và kế hoạch reboot.

### 16.1. Sản phẩm cần ghi nhận

Dùng quy trình ở phần 10–11 và ghi các mốc:

| Mốc | Bằng chứng |
|---|---|
| Trước yêu cầu | Kernel, trạng thái chính sách, chứng thư/fingerprint, trạng thái đăng ký và pending |
| Sau import hoặc sau quy trình gói | Mã thoát hoặc thông báo quy trình, đúng yêu cầu chờ |
| Tại MokManager | Đã xem đúng chứng thư và kết quả xác nhận; không ghi mật khẩu |
| Sau boot | Đúng chứng thư được xác nhận đăng ký, trạng thái chính sách |
| Kiểm tra module | Tệp cho kernel hiện tại, chữ ký, mã thoát hoặc trạng thái tự nạp, log |
| Kiểm tra chức năng | Kết quả bài kiểm tra thiết bị phù hợp |
| Kết thúc | Khóa còn được giữ tin cậy vì nhu cầu nào; việc gì chưa hoàn tất |

Nếu khóa đã đăng ký từ trước, không tạo yêu cầu giả. Ghi nhánh “không cần import” và chỉ làm các kiểm tra phù hợp.

### 16.2. Điểm dừng

Dừng nhánh thay đổi khi gặp một trong các trường hợp:

- Chưa xác minh được chứng thư hoặc quy trình ký.
- Có yêu cầu chờ không rõ chủ sở hữu.
- Máy không có đường boot/console phù hợp.
- Không có kế hoạch reboot cho máy đang được sử dụng.
- Fingerprint tại màn hình xác nhận không khớp sau khi đã đối chiếu cùng thuật toán.
- Lỗi thuộc biên dịch hoặc tương thích nhưng chưa được xử lý.
- Bước xác nhận không hoàn tất hoặc kết quả sau boot chưa khớp.

Báo cáo rõ đang dừng ở mốc nào. Không dùng nhãn “thành công” cho toàn quy trình khi mới hoàn tất một đoạn.

## 17. Tình huống tự giải

Các dữ kiện dưới đây là ví dụ độc lập. Không cộng gộp chúng thành một máy có mọi lỗi cùng lúc. Hãy trả lời trước khi đọc phần hướng dẫn.

### Tình huống 1 — import rồi vẫn lỗi

Một người quản trị chạy import thành công. `--list-new` hiển thị đúng chứng thư. Chưa reboot, người đó thử driver và nhận lỗi khóa không được chấp nhận.

1. Đã xác nhận được điều gì?
2. Bước nào còn thiếu?
3. Có nên tạo thêm khóa mới ngay không?

### Tình huống 2 — cùng tên, khác khóa

Hai tệp chứng thư đều có subject `CN=Lab Module Signing`. Fingerprint SHA-256 khác nhau. Module được xây theo quy trình dùng tệp A, nhưng chỉ chứng thư B được đăng ký.

1. Tên subject giống nhau có giải quyết việc tin cậy không?
2. Cần đối chiếu gì trước khi đăng ký thêm?
3. Có nên thay tệp A bằng B chỉ vì B đã đăng ký không?

### Tình huống 3 — cập nhật kernel

Kernel B đang chạy. DKMS báo lỗi xây driver cho B. Chứng thư dùng ở kernel A vẫn được `--test-key` xác nhận đã đăng ký.

1. Vấn đề nào đang có bằng chứng trực tiếp?
2. Import lại MOK có sửa được không?
3. Nêu nhóm dữ liệu nên đọc tiếp.

### Tình huống 4 — hai chuỗi fingerprint khác nhau

Phiếu chuẩn bị ghi fingerprint SHA-256. MokManager hiển thị fingerprint SHA-1. Người học thấy chuỗi khác nhau và cho rằng tệp đã bị tráo.

1. Kết luận đó đã đủ cơ sở chưa?
2. Làm sao đối chiếu đúng?
3. Tính SHA-1 để so với giao diện có đổi thuật toán ký module không?

### Tình huống 5 — môi trường container

Trong container, `uname -r` trả kernel máy chủ. `mokutil` không truy cập được EFI variables. Một hướng dẫn đề nghị bật privileged và import khóa từ container.

1. Môi trường có đáp ứng thực hành enrollment không?
2. Có thể kết luận chứng thư hỏng không?
3. Kết quả thực hành nên ghi thế nào?

### Tình huống 6 — khóa đã đăng ký, tệp chưa ký

Chứng thư K đã đăng ký. Module đích không có bằng chứng đã được ký bởi quy trình dùng K. Một bạn cho rằng việc enrollment sẽ tự ký module lúc `modprobe`.

1. Nhầm lẫn nằm ở đâu?
2. Cần xử lý bước nào?
3. Vì sao không nên ký hàng loạt mọi module trên máy?

### Tình huống 7 — không có pending, khóa chưa đăng ký

Sau reboot, `--list-new` rỗng. Khi kiểm tra đúng chứng thư, công cụ không xác nhận nó đã đăng ký. Người học chỉ nhớ đã thấy màn hình MokManager.

1. Có thể ghi enrollment thành công chưa?
2. Nêu những điều cần xác minh.
3. Vì sao “pending rỗng” không đủ?

### Tình huống 8 — dọn bài thực hành

Một khóa được đăng ký để dùng driver mạng và driver ảo hóa trên cùng máy. Sau bài học, người học muốn xóa khóa để “trả về nguyên trạng”.

1. Vì sao không nên làm như một bước dọn mặc định?
2. Xóa tệp `MOK.der` trên đĩa có rút tin cậy đã đăng ký không?
3. Cần thông tin gì trước khi lập kế hoạch thu hồi?

### Tình huống 9 — nạp thành công nhưng thiết bị chưa tốt

Đã xác nhận chứng thư, module nạp không lỗi chữ ký và có tên trong `lsmod`. Thiết bị vẫn chưa thực hiện được chức năng đích.

1. Những lớp nào đã được kiểm chứng?
2. Lớp nào chưa đạt?
3. Có cơ sở tạo MOK mới không?

### Tình huống 10 — chọn đúng bí mật

Bạn có một khóa riêng, một chứng thư công khai DER và mật khẩu enrollment.

1. Thành phần nào dùng để tạo chữ ký?
2. Thành phần nào đưa vào import?
3. Thành phần nào dùng tại MokManager?
4. Những gì không đưa vào phiếu bài tập?

## 18. Hướng dẫn trả lời và tự đối chiếu

### Tình huống 1

Đã tạo được yêu cầu chờ cho chứng thư mục tiêu. Chưa có bằng chứng hoàn tất đăng ký. Cần reboot theo kế hoạch, xác nhận đúng chứng thư qua MokManager rồi kiểm tra lại.

Không tạo thêm khóa mới chỉ từ lỗi trước khi hoàn tất quy trình. Điều đó sẽ làm phát sinh một nhánh tin cậy khác trong khi bước hiện tại còn thiếu.

### Tình huống 2

Tên subject không phải danh tính mật mã duy nhất. Cần đối chiếu fingerprint, nguồn chứng thư, cấu hình/log quy trình ký và tệp module thực tế.

Không thay tệp A bằng B theo tên. Nếu muốn dùng khóa B cho các bản xây sau, phải thay cả quy trình ký có quản lý và kiểm chứng sản phẩm; thay riêng tệp chứng thư không tạo chữ ký bằng khóa riêng tương ứng.

### Tình huống 3

Bằng chứng trực tiếp là bản driver cho kernel B chưa xây thành công. Enrollment của chứng thư không sửa việc biên dịch.

Đọc trạng thái DKMS, log xây dựng cho đúng gói/kernel, phiên bản driver và các yêu cầu xây dựng phù hợp. Chưa cần mở rộng tin cậy bằng khóa mới.

### Tình huống 4

Chưa đủ cơ sở vì đang so hai thuật toán khác nhau. Tính fingerprint cùng thuật toán từ chứng thư đã xác minh, rồi so với giao diện.

Fingerprint phục vụ nhận diện chứng thư. Tính SHA-1 cho mục đích đối chiếu đó không tự thay thuật toán đã dùng để ký module.

### Tình huống 5

Container không phải môi trường phù hợp cho phần đăng ký của bài này. Lỗi truy cập EFI variables chưa chứng minh chứng thư sai.

Ghi khảo sát có giới hạn và bỏ qua enrollment. Dùng máy hoặc VM UEFI với console phù hợp khi thật sự cần; không thêm đặc quyền cho container để làm bài.

### Tình huống 6

Đăng ký bổ sung tin cậy, còn ký tạo chữ ký trên sản phẩm module. `modprobe` không tự biến mọi module chưa ký thành module có chữ ký của K.

Cần xử lý bước ký trong quy trình xây/cài của đúng driver. Ký hàng loạt không xác định được nguồn và phạm vi, có thể sửa tệp do gói quản lý mà không giải quyết nguyên nhân.

### Tình huống 7

Chưa thể ghi thành công. Cần kiểm tra đúng chứng thư, kết quả công cụ, hành động đã chọn ở MokManager và đường boot. Có thể yêu cầu đã bị hủy hoặc xử lý khác dự định.

Danh sách chờ rỗng chỉ cho biết không còn yêu cầu trong danh sách đó tại thời điểm đọc; không thay thế kiểm tra khóa đã đăng ký.

### Tình huống 8

Khóa có thể phục vụ nhiều module đang cần và các lần cập nhật sau. Thu hồi có thể làm các module không được chấp nhận ở lần nạp hoặc boot tiếp theo.

Xóa tệp công khai không xóa tin cậy đã lưu. Trước thu hồi cần biết mọi đối tượng dùng khóa, khóa thay thế, cách ký lại, kế hoạch cập nhật và phương án khôi phục. Không thực hiện như thao tác dọn bài mặc định.

### Tình huống 9

Đã có bằng chứng về đăng ký và việc kernel chấp nhận nạp module trong điều kiện quan sát. Chức năng thiết bị chưa đạt.

Cần chẩn đoán việc thiết bị gắn driver, firmware thiết bị, cấu hình và log phù hợp. Chưa có bằng chứng tạo MOK mới sẽ giải quyết vấn đề.

### Tình huống 10

Khóa riêng dùng để ký; chứng thư DER dùng cho yêu cầu import; mật khẩu enrollment dùng để xác nhận qua MokManager.

Không đưa nội dung khóa riêng hoặc mật khẩu vào bài nộp. Phiếu có thể ghi định danh công khai, fingerprint kèm thuật toán và kết quả quan sát cần thiết.

## 19. Phiếu báo cáo hoàn tất

~~~text
Ngữ cảnh:
- Loại máy và quyền quản lý:
- Kernel đang chạy:
- Chế độ boot/EFI đã quan sát:
- Trạng thái Secure Boot và xác minh đọc được:
- Có console boot hay không:

Driver/module:
- Nhu cầu thực tế:
- Tên module và gói/quy trình quản lý:
- Kernel mục tiêu:
- Đường dẫn tệp được tra cứu:
- Kết quả xây/cài:
- Metadata chữ ký và giới hạn của kết luận:

Chứng thư:
- Nguồn và quy trình tạo/quản lý:
- Đường dẫn chứng thư công khai:
- Subject/issuer cần thiết:
- Fingerprint kèm thuật toán:
- Cách xác minh liên hệ với quy trình ký:
- Trạng thái đăng ký trước:
- Yêu cầu chờ trước:

Thao tác:
- Chỉ đọc / có tạo yêu cầu / dùng yêu cầu do gói tạo:
- Mã thoát hoặc thông báo:
- Yêu cầu chờ sau:
- Có xác nhận đúng chứng thư tại MokManager:
- Kết quả sau boot:
- Trạng thái chính sách sau:

Kiểm chứng:
- Đăng ký chứng thư: đạt / chưa đạt / chưa kiểm tra
- Module được chấp nhận: đạt / chưa đạt / chưa kiểm tra
- Chức năng thiết bị: đạt / chưa đạt / chưa kiểm tra
- Log và thời điểm liên quan:
- Việc còn thiếu:
- Vai trò tiếp tục của khóa đã đăng ký:
~~~

Không điền bí mật vào mẫu. Nếu bỏ qua enrollment, ghi lý do và những phần vẫn hoàn thành được.

Một kết luận đầy đủ phải nói rõ kết quả ở từng lớp. Ví dụ:

> Đã hoàn tất đăng ký đúng chứng thư và giữ chính sách Secure Boot theo kế hoạch. Module của driver đã được nạp cho kernel hiện tại, chức năng đích đã kiểm tra theo tiêu chí ghi trong phiếu. Khóa tiếp tục được dùng bởi quy trình DKMS của driver, không thu hồi như bước dọn bài.

Hoặc:

> Chỉ hoàn tất khảo sát. Chưa xác minh nguồn chứng thư nên không tạo yêu cầu MOK. Chưa kiểm tra khả năng nạp và chức năng driver.

Cả hai cách ghi đều rõ ràng hơn một chữ “xong” không có bằng chứng. Khi cần đối chiếu tùy chọn, đọc `man mokutil` và tài liệu của gói driver trên đúng phiên bản Ubuntu đang quản lý.
