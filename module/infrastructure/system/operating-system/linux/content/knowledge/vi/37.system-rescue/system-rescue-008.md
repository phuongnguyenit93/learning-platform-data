# Đặt lại mật khẩu quản trị khi có quyền truy cập console hợp lệ

## Mục tiêu và phạm vi

Trong chương **Cứu hộ hệ thống** của học phần **OPERATING_SYSTEM_LINUX**, bài này thực hành một tình huống có giới hạn rõ ràng: tài khoản quản trị cục bộ trên Ubuntu bị quên mật khẩu, nhưng một quản trị viên độc lập vẫn đăng nhập và xác thực hợp lệ được.

Sau bài học, bạn có thể:

- Phân biệt quyền sử dụng console với quyền thay đổi tài khoản.
- Xác nhận đúng máy, đúng tài khoản và đúng phạm vi được giao trước khi thay đổi.
- Đặt mật khẩu mới bằng công cụ quản trị tiêu chuẩn trong một phiên đã xác thực.
- Kiểm chứng đăng nhập mới, bàn giao và ghi nhận kết quả không chứa bí mật.
- Dừng và chuyển cấp khi thiếu quyền, thiếu thông tin xác thực hoặc gặp lớp bảo vệ ngoài phạm vi.

**Toàn bộ ví dụ chỉ dành cho máy ảo Ubuntu 24.04 LTS dùng một lần, do người học sở hữu.** Không áp dụng trực tiếp lên máy sản xuất. Bài không hướng dẫn vượt xác thực, sửa đường khởi động để lấy quyền, vô hiệu hóa Secure Boot hoặc vượt mã hóa ổ đĩa.

## 1. Hiểu đúng ba lớp quyền

| Lớp | Điều cần xác minh | Điều chưa thể suy ra |
|---|---|---|
| Quyền truy cập console | Bạn được phép mở màn hình/bàn phím của đúng VM | Bạn được phép đổi mọi tài khoản trong VM |
| Xác thực hệ điều hành | Bạn đăng nhập bằng tài khoản của mình và hoàn thành yêu cầu xác thực | Bạn được phép chạy mọi lệnh đặc quyền |
| Ủy quyền quản trị | Chính sách và người phụ trách cho phép đổi mật khẩu đúng tài khoản | Bạn được phép mở khóa tài khoản bị đình chỉ, thay đổi quyền hay thu hồi phiên |

Console có thể là màn hình của phần mềm máy ảo, console quản lý máy chủ hoặc serial console của nhà cung cấp. Ở đây, ta dùng console của VM riêng. Một cửa sổ console đang mở hoặc một phiên đăng nhập bị bỏ quên không phải là bằng chứng ủy quyền.

Ubuntu thường thực hiện công việc quản trị qua `sudo`, thay vì đăng nhập trực tiếp bằng mật khẩu `root`. Bài thực hành giữ mô hình này và không kích hoạt đăng nhập `root`. [Ubuntu Server: User management](https://ubuntu.com/server/docs/how-to/security/user-management/)

### Đặt lại mật khẩu ảnh hưởng đến đâu?

Thao tác trong bài chỉ nhắm đến mật khẩu đăng nhập của **một tài khoản cục bộ**. Không coi việc hoàn thành thao tác này là xác nhận rằng mọi phương thức truy cập, mọi ứng dụng và mọi lớp bảo vệ đều đã được xử lý.

Đặc biệt, mã hóa toàn đĩa có cơ chế khóa riêng. Bài giả định VM đã khởi động bình thường và ổ hệ thống đã được mở bằng phương thức hợp lệ. Nếu máy đang yêu cầu bí mật mở khóa đĩa mà bạn không có, dừng ở đó và chuyển đến người giữ khóa hoặc quy trình khôi phục đã phê duyệt. Không thử thay đổi cấu hình mã hóa để tiếp tục. [Ubuntu Security: Full disk encryption](https://documentation.ubuntu.com/security/security-features/storage/encryption-full-disk/)

## 2. Môi trường thực hành và điều kiện bắt đầu

### 2.1. Hai tài khoản hoàn toàn tách biệt

Ví dụ dùng các tên giả sau:

| Thành phần | Giá trị trong bài | Vai trò |
|---|---|---|
| Máy ảo | `ubuntu-rescue-lab` | VM dùng một lần, không chứa dữ liệu thật |
| Quản trị viên thực hiện | `rescue-admin` | Tài khoản riêng đã được cấp quyền sudo từ trước; vẫn biết mật khẩu |
| Tài khoản cần hỗ trợ | `lab-admin` | Tài khoản quản trị tổng hợp trong lab, giả định quên mật khẩu |
| Nguồn danh tính | Tài khoản cục bộ | Không có AD, LDAP, SSSD hoặc tài khoản doanh nghiệp trùng tên |
| Chính sách xác thực lab | Mật khẩu cá nhân | Sudo yêu cầu mật khẩu của người gọi; không cấu hình NOPASSWD |

Không đổi mật khẩu `rescue-admin` trong bài. Tài khoản này là đường quản trị dự phòng đã được xác thực, phải giữ hoạt động trong suốt quá trình kiểm chứng.

Trong hệ thống thật, việc nhìn thấy một người dùng thuộc nhóm quản trị chưa thay thế cho yêu cầu phê duyệt tác vụ. Cần có người chịu trách nhiệm xác nhận tài khoản đích, lý do, phạm vi và thời điểm được phép thay đổi.

### 2.2. Chuẩn bị trước khi giả lập sự cố

Chủ VM tạo sẵn `rescue-admin` với quyền quản trị trong quá trình cài đặt và kiểm tra đăng nhập console của tài khoản này. Không bắt đầu nếu bạn không thể tự xác thực tài khoản quản trị độc lập đó.

Nếu `lab-admin` chưa tồn tại, chủ VM có thể tạo tài khoản thử **trong giai đoạn chuẩn bị**, từ phiên `rescue-admin` đã được phê duyệt:

```bash
sudo adduser lab-admin
sudo usermod -aG sudo lab-admin
```

`adduser` hỏi mật khẩu tương tác. Không dùng mật khẩu của bất kỳ tài khoản thật nào. Lệnh `usermod -aG` bổ sung nhóm phụ, giữ các nhóm phụ đang có; ở đây chỉ dùng để chuẩn bị tài khoản quản trị giả trên VM riêng. Đây không phải bước cấp thêm quyền trong lúc cứu hộ. [Ubuntu Server: User management](https://ubuntu.com/server/docs/how-to/security/user-management/), [Ubuntu Manual: usermod(8)](https://manpages.ubuntu.com/manpages/noble/man8/usermod.8.html)

Nếu tên đã tồn tại nhưng không đúng tài khoản thử do bạn tạo, dừng và kiểm tra lại VM. Không ghi đè một tài khoản chỉ vì trùng tên.

Trước buổi thực hành:

1. Xác nhận VM không gắn ổ dữ liệu thật, không giữ khóa hay thông tin đăng nhập doanh nghiệp.
2. Tạo snapshot lab theo cách thông thường của nền tảng ảo hóa nếu cần quay lại.
3. Kiểm tra một lần rằng `lab-admin` đăng nhập và sử dụng quyền quản trị đúng dự kiến.
4. Đăng xuất phiên `lab-admin`, rồi giả định người dùng không còn nhớ mật khẩu đó.
5. Giữ mật khẩu `rescue-admin` riêng, không đưa vào bài nộp hoặc ảnh chụp.

Snapshot này chỉ là điểm quay lại của bài tập. Không coi snapshot chứa trạng thái xác thực cũ là phương án quản lý mật khẩu cho hệ thống vận hành.

## 3. Chọn đúng hướng xử lý

```text
Có yêu cầu được phê duyệt cho đúng VM và đúng tài khoản?
  Không -> Dừng, xin xác minh phạm vi.
  Có
   |
Có quản trị viên độc lập đăng nhập, xác thực và được phép thực hiện?
  Không -> Chuyển cấp theo quy trình khôi phục của chủ hệ thống.
  Có
   |
Tài khoản đích là tài khoản cục bộ đang hoạt động, chỉ quên mật khẩu?
  Không / chưa rõ -> Chuyển đến đơn vị quản lý danh tính hoặc chủ hệ thống.
  Có -> Thực hiện quy trình trong bài, rồi kiểm chứng bằng đăng nhập mới.
```

Một tài khoản bị khóa do chính sách, nghỉ việc hoặc nghi ngờ bị chiếm quyền không thuộc giả định “chỉ quên mật khẩu”. Không tự mở lại tài khoản đó.

## 4. Ví dụ hoàn chỉnh trên console đã xác thực

### Bước 1: Nhận diện đúng phiên

Mở console của `ubuntu-rescue-lab`, đăng nhập bình thường bằng `rescue-admin`. Trong shell của tài khoản này:

```bash
hostname
id -un
date -Is
```

Đối chiếu tên máy với VM và thông tin bài tập. `id -un` phải là `rescue-admin`. Tên máy là một dấu hiệu để đối chiếu, không phải bằng chứng duy nhất về danh tính tài sản. Nếu máy hoặc tài khoản không khớp, chưa chạy lệnh thay đổi.

### Bước 2: Xác thực quyền quản trị hiện có

Chạy lần lượt, kiểm tra kết quả sau từng lệnh:

```bash
sudo -k
sudo -v
sudo -l
```

Trong cấu hình lab, nhập mật khẩu của **rescue-admin** khi được hỏi. `-k` vô hiệu hóa thông tin xác thực sudo lưu tạm của phiên; `-v` xác thực/làm mới mà chưa chạy lệnh quản trị; `-l` liệt kê quyền. Nếu bị từ chối, dừng. Xác thực thành công không đồng nghĩa mọi lệnh đều được phép. [Ubuntu Manual: sudo(8)](https://manpages.ubuntu.com/manpages/noble/man8/sudo.8.html)

Không sửa sudoers, không tìm đường cấp thêm quyền và không dùng phiên đặc quyền không rõ chủ sở hữu để vượt bước này.

### Bước 3: Xác định chính xác tài khoản đích

```bash
getent -s files passwd lab-admin
getent passwd lab-admin
id lab-admin
```

Lệnh đầu giới hạn tra cứu vào nguồn `files`; lệnh thứ hai tra cứu theo cấu hình Name Service Switch của hệ thống. Đối chiếu tên, UID, thư mục home và shell với tài khoản lab đã chuẩn bị. Không có kết quả cục bộ hoặc kết quả không nhất quán thì dừng. [Ubuntu Manual: getent(1)](https://manpages.ubuntu.com/manpages/noble/man1/getent.1.html)

Không sao chép cả danh bạ người dùng vào hồ sơ sự cố. Bài chỉ cần bản ghi của `lab-admin`. Trường `x` trong bản ghi không phải mật khẩu.

Xem trạng thái của đúng tài khoản:

```bash
sudo passwd -S lab-admin
sudo chage -l lab-admin
```

Với `passwd -S`, `P` nghĩa là có mật khẩu dùng được, `L` là mật khẩu bị khóa, `NP` là không có mật khẩu. `P` chưa chứng minh đăng nhập thành công. Nếu thấy `L` hoặc `NP`, dừng vì khác giả định lab. [Ubuntu Manual: passwd(1)](https://manpages.ubuntu.com/manpages/noble/man1/passwd.1.html)

`chage -l` hiển thị thông tin tuổi mật khẩu và hạn tài khoản từ dữ liệu cục bộ, không phản ánh đầy đủ chính sách của nguồn danh tính bên ngoài. Nếu tài khoản đã hết hạn hoặc có chính sách không hiểu rõ, chuyển người quản lý xác nhận, không tự bỏ thời hạn. [Ubuntu Manual: chage(1)](https://manpages.ubuntu.com/manpages/noble/man1/chage.1.html)

### Bước 4: Đặt mật khẩu mới cho tài khoản thử

Chỉ khi các bước trước phù hợp:

```bash
sudo passwd lab-admin
```

Nhập mật khẩu mới hai lần theo lời nhắc, không đưa mật khẩu vào dòng lệnh. Nếu sudo hỏi xác thực, đó là mật khẩu `rescue-admin` theo cấu hình lab; lời nhắc của `passwd` tiếp theo dành cho mật khẩu mới của `lab-admin`. [Ubuntu Manual: sudo(8)](https://manpages.ubuntu.com/manpages/noble/man8/sudo.8.html), [Ubuntu Manual: passwd(1)](https://manpages.ubuntu.com/manpages/noble/man1/passwd.1.html)

Màn hình có thể hiển thị:

```text
New password:
Retype new password:
passwd: password updated successfully
```

Thông báo có thể khác theo ngôn ngữ. Kiểm tra mã thoát ngay sau lệnh:

```bash
echo $?
```

`0` là thành công của lệnh, chưa phải hoàn tất kiểm chứng. Không chạy `sudo passwd` thiếu tên: đích khi đó khác với tài khoản thử đang xử lý. [Ubuntu Manual: passwd(1)](https://manpages.ubuntu.com/manpages/noble/man1/passwd.1.html)

Trong lab, người học tự nhập bí mật mới. Khi hỗ trợ một người khác, ưu tiên cách bàn giao bí mật theo chính sách của tổ chức, tránh để mật khẩu đi vào email, ticket hoặc nội dung ghi hình.

### Bước 5: Kiểm chứng bằng một lần đăng nhập mới

**Giữ nguyên phiên rescue-admin.** Mở màn hình đăng nhập console thứ hai của VM nếu nền tảng hỗ trợ, hoặc dùng một TTY đăng nhập độc lập. Đăng nhập qua lời nhắc bình thường bằng `lab-admin` và mật khẩu mới.

Trong phiên mới:

```bash
id -un
sudo -k
sudo -v
sudo -l
```

Kết quả cần đạt:

- Tên người dùng của phiên mới là `lab-admin`.
- Đăng nhập bằng mật khẩu mới thành công.
- Trong chính sách lab đã mô tả, sudo chấp nhận mật khẩu mới và quyền vẫn đúng như trước.

Không sửa cấu hình để ép kết quả giống bài. Nếu VM dùng MFA hoặc chính sách xác thực khác, thực hiện yêu cầu hợp lệ đó; không coi “không hỏi mật khẩu” là bằng chứng đã kiểm tra mật khẩu mới.

Không dùng việc chuyển sang người dùng đích từ một phiên đã có đặc quyền để thay thế phép thử đăng nhập. Phép thử cần đi qua luồng đăng nhập bình thường của tài khoản cần khôi phục.

### Bước 6: Kết thúc có kiểm soát

Trong phiên `lab-admin`, kết thúc quyền sudo lưu tạm và đăng xuất khi đã ghi nhận đủ kết quả:

```bash
sudo -k
exit
```

Quay lại phiên `rescue-admin`, ghi nhận tài khoản đích, thời điểm và kết quả kiểm chứng. Không ghi mật khẩu hoặc giá trị băm. Sau khi hoàn tất:

```bash
sudo -k
exit
```

Không cần khởi động lại chỉ để đổi mật khẩu. Không đóng đường quản trị dự phòng trước khi có bằng chứng lần đăng nhập mới hoạt động.

## 5. Khi chính sách yêu cầu người dùng tự chọn lại mật khẩu

Đây là nhánh tùy chọn, chỉ thực hiện nếu đã được phê duyệt và có thể bàn giao trực tiếp. Ví dụ, quản trị viên đặt mật khẩu tạm rồi yêu cầu chủ tài khoản đổi nó khi đăng nhập:

```bash
sudo chage -d 0 lab-admin
```

Giá trị `0` yêu cầu đổi mật khẩu ở lần đăng nhập kế tiếp. Người dùng cần hoàn thành lời nhắc qua luồng đăng nhập hỗ trợ đổi mật khẩu. Không áp dụng tùy tiện cho tài khoản dịch vụ hoặc tiến trình tự động. [Ubuntu Manual: chage(1)](https://manpages.ubuntu.com/manpages/noble/man1/chage.1.html)

Trong nhánh này, tiêu chí hoàn tất gồm hai giai đoạn: người dùng vào được bằng mật khẩu tạm, sau đó tự chọn và kiểm tra mật khẩu cuối cùng. Không đóng ticket ngay sau khi đặt mật khẩu tạm.

Nếu người dùng chưa thể tiếp nhận hoặc nền tảng không hỗ trợ luồng đổi mật khẩu, ghi nhận trạng thái chờ bàn giao. Không tắt chính sách để làm cho bài thử “thành công”.

## 6. Chẩn đoán theo dấu hiệu, không thay đổi mù

| Dấu hiệu | Quyết định an toàn |
|---|---|
| Không đăng nhập được `rescue-admin` | Dừng quy trình này. Không còn đường quản trị độc lập đáp ứng điều kiện bài |
| Sudo từ chối tài khoản hoặc lệnh | Chuyển quản trị viên phụ trách quyền; không sửa quyền để tự tiếp tục |
| Không tìm thấy `lab-admin` trong nguồn cục bộ | Kiểm tra tài sản và tên được giao; không tạo tài khoản thay thế trong giai đoạn cứu hộ |
| Bản ghi nguồn cục bộ khác kết quả tra cứu chung | Chưa đổi mật khẩu; nhờ đơn vị quản lý danh tính xác định tài khoản đang được sử dụng |
| Thấy mật khẩu bị khóa hoặc tài khoản hết hạn | Xác minh lý do với người có thẩm quyền; không tự chuyển trạng thái |
| Hai lần nhập mật khẩu mới không khớp | Đọc thông báo, nhập lại tương tác cẩn thận nếu còn trong phạm vi được phép |
| Mật khẩu mới bị chính sách từ chối | Chọn bí mật đáp ứng chính sách, không giảm yêu cầu bảo vệ |
| `Authentication token manipulation error` hoặc lỗi ghi | Không kết luận ngay là sai mật khẩu; ghi nguyên thông báo và chuyển kiểm tra sức khỏe hệ thống |
| Có thông báo thành công nhưng đăng nhập mới thất bại | Giữ phiên quản trị, kiểm tra đúng tên máy/tài khoản, bố cục bàn phím và chính sách xác thực |
| Yêu cầu khóa giải mã trước khi vào hệ điều hành | Dừng và dùng kênh người giữ khóa/quy trình hỗ trợ đã phê duyệt |

Bảng trên là cách phân loại và chọn điểm dừng, không phải kết luận nguyên nhân. Ví dụ, một lỗi ghi có thể cần đội lưu trữ hoặc hệ điều hành đánh giá. Không sửa trực tiếp cơ sở dữ liệu xác thực, xóa tệp khóa hoặc vô hiệu hóa PAM để thử vận may.

Nếu còn một phiên làm việc quan trọng chưa kiểm chứng được khả năng đăng nhập lại, không chủ động khởi động lại hoặc kết thúc phiên đó chỉ để “thử lại từ đầu”.

## 7. Không có quản trị viên hợp lệ: chuyển cấp thế nào?

Khi không còn tài khoản quản trị độc lập có thể xác thực, quy trình lệnh trong bài **không áp dụng**. Chủ hệ thống cần chọn tuyến khôi phục đã được thiết lập, chẳng hạn hỗ trợ của đội hạ tầng, người quản lý danh tính hoặc nhà cung cấp có xác minh quyền sở hữu.

Một hồ sơ chuyển cấp tối thiểu có thể viết:

```text
Tài sản: VM ubuntu-rescue-lab, mã tài sản do chủ VM xác nhận
Người yêu cầu và người phê duyệt: ...
Tài khoản đích: lab-admin
Phạm vi: đặt lại mật khẩu cục bộ; không thay đổi quyền
Tình trạng: chưa có tài khoản quản trị độc lập xác thực được
Console: truy cập được / chưa truy cập được
Lớp đang chặn: đăng nhập OS / xác thực sudo / mở khóa đĩa / chưa rõ
Các kiểm tra đã làm: ...
Các thay đổi đã thực hiện: không có / mô tả chính xác
Dữ liệu cần bảo toàn và ảnh hưởng dịch vụ: ...
Bước tiếp theo: chờ đơn vị có thẩm quyền xác nhận tuyến khôi phục
```

Không gửi mật khẩu, khóa khôi phục, mã MFA hoặc ảnh chứa bí mật vào hồ sơ. Nếu phải cung cấp bí mật cho một quy trình hợp lệ, dùng kênh chuyên dụng do tổ chức quy định.

Khi không có cả đường quản trị lẫn phương án khôi phục được chấp thuận, ghi rõ là **bị chặn**, không hứa chắc lấy lại quyền truy cập hoặc dữ liệu. Việc triển khai lại từ nguồn tin cậy hoặc phục hồi từ bản sao lưu là quyết định riêng của chủ hệ thống, cần đánh giá dữ liệu và phê duyệt trước.

## 8. Tiêu chí hoàn tất và bằng chứng

Một bản ghi “đã chạy lệnh thành công” chưa đủ. Với bài tập chính, đánh dấu hoàn tất khi đủ các mục:

- [ ] Có phạm vi được phê duyệt cho đúng VM và `lab-admin`.
- [ ] `rescue-admin` được xác thực độc lập và có quyền cần thiết từ trước.
- [ ] Xác định đúng tài khoản cục bộ; không phát hiện trạng thái khóa/hết hạn ngoài giả định.
- [ ] Chỉ thay đổi mật khẩu của tài khoản đích.
- [ ] Lệnh cập nhật thành công và có lần đăng nhập mới bằng mật khẩu mới.
- [ ] Quyền quản trị của tài khoản thử được kiểm tra trong phiên mới.
- [ ] Nếu dùng nhánh mật khẩu tạm, chủ tài khoản đã hoàn thành đổi mật khẩu cuối cùng.
- [ ] Hồ sơ có thời điểm, người thực hiện, kết quả và phần còn vướng; không chứa bí mật.

Nếu có nghi ngờ tài khoản bị chiếm quyền, báo theo quy trình sự cố. Đặt lại mật khẩu trong bài không thay thế điều tra hoặc một kế hoạch thu hồi truy cập toàn diện.

Sau buổi học, loại bỏ VM dùng một lần hoặc trả về trạng thái lab theo kế hoạch đã định. Không để tài khoản thử có quyền quản trị trở thành tài khoản bỏ quên trên hệ thống dùng lâu dài.

## 9. Bài tập tự kiểm tra

### Đề bài

Trên VM riêng đáp ứng mục 2, giả định `lab-admin` quên mật khẩu. Bạn vẫn xác thực được `rescue-admin`. Hãy:

1. Thực hiện quy trình đặt lại và kiểm chứng qua đăng nhập mới.
2. Nộp bản ghi ngắn với tên tài khoản thực hiện, tài khoản đích, kết quả kiểm chứng và phạm vi thay đổi.
3. Giải thích vì sao không đóng phiên `rescue-admin` ngay sau thông báo cập nhật.
4. Nêu hành động tiếp theo nếu chính `rescue-admin` cũng không xác thực được.
5. Nêu điểm dừng nếu tài khoản đích không có bản ghi cục bộ.

Không đưa mật khẩu hay ảnh chụp lúc nhập bí mật vào bài nộp.

### Tự đối chiếu

Kết quả đúng phải cho thấy **hai tài khoản tách biệt** và **một lần đăng nhập mới thực sự**. Phiên dự phòng được giữ để tránh tự khóa đường xử lý khi kiểm chứng chưa xong. Nếu không còn quản trị viên hợp lệ hoặc không xác định được nguồn danh tính, đáp án đúng là dừng và chuyển cấp, không tìm cách vượt lớp bảo vệ.

## Tài liệu chính thức

Các ví dụ lệnh được giới hạn cho Ubuntu 24.04 LTS. Khi áp dụng vào một hệ thống được phép quản trị khác, đọc trang hướng dẫn tương ứng với phiên bản đã cài và chính sách tại chỗ.

- [Ubuntu Server: User management](https://ubuntu.com/server/docs/how-to/security/user-management/): mô hình quản trị và tài khoản cục bộ.
- [Ubuntu Manual: sudo(8), Noble](https://manpages.ubuntu.com/manpages/noble/man8/sudo.8.html): xác thực, quyền và thông tin xác thực lưu tạm.
- [Ubuntu Manual: passwd(1), Noble](https://manpages.ubuntu.com/manpages/noble/man1/passwd.1.html): cập nhật và xem trạng thái mật khẩu.
- [Ubuntu Manual: getent(1), Noble](https://manpages.ubuntu.com/manpages/noble/man1/getent.1.html): tra cứu nguồn danh tính.
- [Ubuntu Manual: usermod(8), Noble](https://manpages.ubuntu.com/manpages/noble/man8/usermod.8.html): chuẩn bị nhóm cho tài khoản lab.
- [Ubuntu Manual: chage(1), Noble](https://manpages.ubuntu.com/manpages/noble/man1/chage.1.html): thời hạn và yêu cầu đổi mật khẩu.
- [Ubuntu Security: Full disk encryption](https://documentation.ubuntu.com/security/security-features/storage/encryption-full-disk/): lớp bảo vệ dữ liệu lưu trữ.

