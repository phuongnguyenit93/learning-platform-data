# Quản lý mật khẩu, thời hạn mật khẩu và khóa tài khoản

## Mục tiêu và phạm vi

Khi người dùng không đăng nhập được Ubuntu, nguyên nhân có thể là mật khẩu sai, mật khẩu hết hạn, mật khẩu bị khóa, tài khoản hết hạn hoặc chính sách của dịch vụ. Những trạng thái này không thay thế nhau. Quản trị đúng bắt đầu từ xác định tài khoản thuộc nguồn nào và thao tác nào thật sự đáp ứng yêu cầu.

Sau bài học, bạn có thể:

- Đổi hoặc đặt lại mật khẩu bằng passwd theo đúng quyền.
- Đọc trạng thái mật khẩu và các trường tuổi mật khẩu mà không xem hash.
- Phân biệt hạn mật khẩu, khoảng cảnh báo, khoảng inactivity và hạn tài khoản.
- Dùng chage để cấu hình, buộc đổi mật khẩu và bỏ một giới hạn đã được xác nhận.
- Khóa/mở khóa mật khẩu mà hiểu giới hạn đối với SSH key và phiên đang chạy.
- Kiểm chứng và hoàn tác thay đổi trên tài khoản lab riêng.

Bài tập trung tài khoản cục bộ dùng cơ chế mật khẩu Unix trên Ubuntu. LDAP, Active Directory hoặc hệ thống xác thực khác cần quản lý tại nguồn tương ứng. Chage không phải công cụ nhìn thấy mọi chính sách từ xa hoặc mọi quy tắc PAM của máy.

Những thao tác quản trị trong bài cần quyền đã được cấp. Dùng máy ảo Ubuntu và một tài khoản lab mới, giữ riêng tài khoản quản trị cùng đường console phục hồi. Không thử khóa hoặc đặt hết hạn tài khoản duy nhất đang dùng để quản trị.

## 1. Phân biệt những trạng thái trước khi chọn lệnh

| Trạng thái | Câu hỏi nó trả lời | Không tự có nghĩa là |
|---|---|---|
| Mật khẩu đã được đặt | Có thông tin mật khẩu sử dụng được theo cơ chế cục bộ không? | Đăng nhập chắc chắn thành công qua mọi dịch vụ |
| Mật khẩu bị khóa | Việc xác thực bằng mật khẩu cục bộ đã bị chặn theo cơ chế khóa chưa? | Mọi SSH key, token và phiên đang chạy đều bị thu hồi |
| Mật khẩu hết hạn | Người dùng có cần thay mật khẩu theo tuổi đã đặt không? | Tài khoản đã bị xóa |
| Inactivity sau hạn mật khẩu | Đã vượt bao nhiêu ngày sau khi mật khẩu hết hạn? | Người dùng không đăng nhập trong từng ấy ngày |
| Tài khoản hết hạn | Đã đến ngày tài khoản không còn được phép dùng theo kiểm tra tương ứng chưa? | Tiến trình đang chạy tự kết thúc ngay |
| Bị khóa do đăng nhập sai nhiều lần | Cơ chế chống thử sai có đang chặn không? | Trường khóa mật khẩu trong shadow nhất thiết đã đổi |

Ví dụ, một quản trị viên đã đặt lại mật khẩu nhưng tài khoản vẫn có ngày hết hạn trong quá khứ. Mật khẩu mới không tự xóa ngày hết hạn đó. Ngược lại, bỏ ngày hết hạn không tự mở khóa mật khẩu hoặc khôi phục một SSH key đã bị thu hồi.

Các lớp xác thực và kiểm tra trạng thái tài khoản có thể được phối hợp bằng PAM. Mô-đun pam_unix phân biệt việc kiểm tra mật khẩu với trạng thái tài khoản/tuổi mật khẩu; xem [pam_unix manual page](https://manpages.debian.org/bookworm/libpam-modules/pam_unix.8.en.html).

## 2. Xác định đúng tài khoản và ghi hiện trạng

Trước khi thay đổi:

~~~bash
getent passwd labage01
getent -s files passwd labage01
id labage01
~~~

Getent truy vấn theo hệ thống Name Service Switch; lựa chọn nguồn files trên Ubuntu cho phép đối chiếu bản ghi cục bộ. Nếu tên có ở nguồn tập trung mà không có ở files, không tự tạo một tài khoản cục bộ cùng tên để xử lý lỗi đăng nhập.

Nếu máy có nguồn danh tính từ xa và tra cứu đang thất bại, cần giải quyết hoặc xác định tình trạng nguồn đó. “Không nhận kết quả” không luôn đồng nghĩa tên có thể dùng an toàn cho tài khoản mới.

Đọc trạng thái mà không xem hash:

~~~bash
sudo passwd -S labage01
sudo chage -l labage01
~~~

Ghi ngày giờ kiểm tra, tên và UID, nguồn tài khoản, trạng thái trước thay đổi và hành động dự định thực hiện. Không chép nội dung shadow hoặc mật khẩu vào ticket hay báo cáo học tập.

Thời hạn phụ thuộc ngày hệ thống. Kiểm tra đồng hồ khi kết quả ngày hết hạn không hợp lý:

~~~bash
date -u '+%Y-%m-%d %H:%M:%S UTC'
~~~

Nếu đồng hồ sai, cần xử lý theo cơ chế thời gian của máy; không sửa hàng loạt tài khoản để làm thông báo ngày tháng biến mất.

## 3. Đổi và đặt lại mật khẩu bằng passwd

### 3.1. Người dùng đổi mật khẩu của chính mình

~~~bash
passwd
~~~

Người dùng thông thường thường được hỏi mật khẩu hiện tại rồi nhập mật khẩu mới hai lần. Chính sách PAM, tuổi tối thiểu hoặc cơ chế danh tính có thể làm việc đổi bị từ chối.

Khi gõ mật khẩu trong terminal, có thể không thấy ký tự hay dấu sao hiện lên. Đó là hành vi thông thường của nhập bí mật, không phải lý do gõ mật khẩu ra một lệnh khác để kiểm tra.

### 3.2. Quản trị viên đặt lại cho tài khoản được xác nhận

~~~bash
sudo passwd labage01
~~~

Đây là thay thông tin mật khẩu của tài khoản đích, không phải tìm lại mật khẩu cũ. Dùng quy trình xác minh người yêu cầu và bàn giao phù hợp khi thao tác tài khoản thật.

Một lần đổi mật khẩu thành công thường cập nhật ngày đổi gần nhất. Nó không tự chứng minh mọi lớp khóa, hạn tài khoản hoặc phương thức truy cập khác đã được xử lý.

Không đặt mật khẩu rõ trong đối số lệnh, lịch sử shell, mã script hoặc log. Không dùng tùy chọn nhận hash rồi coi đó là nơi nhập mật khẩu rõ; hash cũng là dữ liệu nhạy cảm cần được bảo vệ.

### 3.3. Mật khẩu mạnh và tuổi mật khẩu là hai vấn đề

Passwd và PAM có thể kiểm tra những yêu cầu của máy, nhưng việc công cụ chấp nhận không thay thế chính sách chọn và quản lý bí mật. Dùng mật khẩu riêng biệt, đủ dài và không tái sử dụng giữa các dịch vụ; trình quản lý mật khẩu có thể hỗ trợ khi được phép.

Có khả năng cấu hình đổi định kỳ không có nghĩa nên đặt cùng chu kỳ cho mọi tài khoản. Trong phạm vi xác thực mà nó quy định, NIST SP 800-63B không yêu cầu đổi mật khẩu định kỳ tùy tiện và yêu cầu đổi khi có bằng chứng bị lộ. Đây là một cơ sở tham khảo để xây chính sách theo bối cảnh, không phải chỉ thị tự bỏ yêu cầu đang được tổ chức áp dụng. Xem [NIST SP 800-63B, phần Password Verifiers](https://pages.nist.gov/800-63-4/sp800-63b.html#passwordver).

Các con số 30, 7 hoặc 5 trong lab chỉ minh họa trường dữ liệu và cách kiểm chứng, không phải chính sách mặc định nên áp dụng cho máy thật.

## 4. Đọc trạng thái bằng passwd -S

Ví dụ minh họa:

~~~text
labage01 P 2026-12-15 0 30 7 5
~~~

Hình thức ngày có thể khác theo phiên bản và locale. Các trường thường gồm:

| Vị trí | Nội dung | Cách diễn giải |
|---|---|---|
| 1 | Login | Tài khoản được hỏi |
| 2 | P, L hoặc NP | Trạng thái mật khẩu |
| 3 | Ngày đổi gần nhất | Mốc cho tuổi mật khẩu |
| 4 | Tuổi tối thiểu | Số ngày tối thiểu giữa các lần đổi |
| 5 | Tuổi tối đa | Số ngày mật khẩu hợp lệ theo cơ chế tuổi |
| 6 | Cảnh báo | Số ngày báo trước hết hạn |
| 7 | Inactivity | Khoảng sau khi mật khẩu hết hạn |

Ý nghĩa mã:

- P: có thông tin mật khẩu sử dụng được theo cơ chế được công cụ báo.
- L: mật khẩu bị khóa.
- NP: không có mật khẩu theo trạng thái được công cụ báo.

P không phải chứng nhận tài khoản đăng nhập được: ngày hết hạn tài khoản, chính sách dịch vụ hoặc nguyên nhân khác vẫn có thể chặn.

NP không phải trạng thái khóa an toàn để thay cho L. Mật khẩu rỗng có thể bị dịch vụ từ chối hoặc được cho phép tùy cấu hình. Không dùng passwd -d như một cách khóa: tùy chọn đó xóa mật khẩu, tạo trạng thái passwordless.

Trạng thái và các tùy chọn của passwd có tại [passwd manual page](https://manpages.debian.org/bookworm/passwd/passwd.1.en.html). Không cần đọc hash để phân biệt các trường trên.

## 5. Tuổi mật khẩu bằng chage

### 5.1. Đọc trước, sửa đúng trường

~~~bash
sudo chage -l labage01
~~~

Đầu ra liệt kê các trường như ngày đổi, ngày hết hạn mật khẩu, ngày bắt đầu không còn được chấp nhận sau inactivity, ngày hết hạn tài khoản và những khoảng ngày liên quan.

Thông tin từ chage phản ánh cơ sở shadow mà công cụ đọc, không phải bản tổng hợp mọi nguồn LDAP hay mọi quyết định xác thực. Đọc trong ngữ cảnh đường đăng nhập đang kiểm tra.

### 5.2. Bảng tùy chọn chính

| Tùy chọn chage | Trường được thay | Ví dụ cơ chế |
|---|---|---|
| -m | Tuổi tối thiểu | -m 0 cho phép đổi mà không phải đợi số ngày tối thiểu |
| -M | Tuổi tối đa | -M 30 đặt khoảng tuổi tối đa 30 ngày |
| -W | Cảnh báo trước hạn | -W 7 đặt khoảng cảnh báo 7 ngày |
| -I | Inactivity sau hết hạn mật khẩu | -I 5 đặt khoảng 5 ngày tính từ hết hạn mật khẩu |
| -E | Ngày hết hạn tài khoản | Dùng ngày cụ thể theo chính sách |
| -d | Ngày đổi mật khẩu gần nhất | -d 0 yêu cầu thay ở lần đăng nhập phù hợp kế tiếp |
| -l | Chỉ liệt kê | Không đặt giá trị mới |

Tham khảo mô tả chính xác tại [chage manual page](https://manpages.debian.org/bookworm/passwd/chage.1.en.html).

Chữ hoa và chữ thường có ý nghĩa: chage -I là inactivity, còn một số phiên bản có -i để định dạng ngày hiển thị ISO. Không đoán tùy chọn từ chữ đầu tiếng Anh; kiểm tra trợ giúp đúng máy.

### 5.3. Các mốc có quan hệ khác nhau

Mô hình cơ chế:

~~~text
Ngày đổi mật khẩu gần nhất
       |
       +-- tuổi tối thiểu: khi nào người dùng thường được đổi tiếp
       |
       +------------------ tuổi tối đa ------------------+
                                               hết hạn mật khẩu
                                                    |
                                                    +-- inactivity --+
                                                      sau hạn mật khẩu

Ngày hết hạn tài khoản: một mốc độc lập theo chính sách
~~~

Cảnh báo nằm trước hạn mật khẩu. Nó không kéo dài thời gian sử dụng mật khẩu. Inactivity ở đây không phải số ngày kể từ lần người dùng đăng nhập cuối.

Ví dụ cấu hình lab:

~~~bash
sudo chage -m 0 -M 30 -W 7 -I 5 labage01
sudo chage -l labage01
~~~

Nếu không đổi ngày gần nhất, việc đổi maxdays có thể làm một mật khẩu vốn đã cũ lập tức nằm ngoài hạn mới. Không áp dụng hàng loạt mà chưa xem ngày đổi và tác động thực tế.

Tránh đặt tuổi tối thiểu lớn hơn tuổi tối đa. Một yêu cầu buộc thay mật khẩu cũng cần xét khả năng người dùng thực hiện đổi qua dịch vụ đang dùng và những giới hạn tuổi liên quan.

### 5.4. Cơ chế này không cấu hình timeout phiên

Các trường trên liên quan mật khẩu và tài khoản. Chúng không đặt thời gian tự đăng xuất terminal, thời hạn cookie ứng dụng hoặc timeout của một phiên SSH đã mở. Những tài nguyên đó cần quy trình riêng.

## 6. Buộc đổi mật khẩu và phân biệt hạn tài khoản

### 6.1. Yêu cầu thay mật khẩu ở lần đăng nhập phù hợp tiếp theo

Hai cách thông dụng cần hiểu:

~~~bash
sudo passwd -e labage01
~~~

hoặc:

~~~bash
sudo chage -d 0 labage01
~~~

Mỗi lệnh đều có thể được dùng để yêu cầu thay theo cơ chế tuổi mật khẩu; không cần chạy cả hai chỉ để chắc hơn. Đây không phải đổi mật khẩu thành một chuỗi mới và cũng không tự kết thúc mọi phiên đang tồn tại.

Đường đăng nhập cần hỗ trợ quy trình đổi mật khẩu. Một chương trình không tương tác có thể thất bại thay vì hiện hộp thoại. Trước khi áp dụng cho tài khoản tự động hóa, phải biết ứng dụng nào sẽ bị ảnh hưởng và có cơ chế quản lý bí mật phù hợp.

Không đặt lại ngày đổi gần nhất về hôm nay chỉ để làm cảnh báo biến mất nếu người dùng chưa đổi bí mật theo yêu cầu. Thay metadata ngày không tương đương thay mật khẩu đã bị lộ.

### 6.2. Ngày hết hạn tài khoản là mốc riêng

Ví dụ tài khoản dự kiến kết thúc vào một ngày đã được xác nhận:

~~~text
sudo chage -E YYYY-MM-DD LOGIN
~~~

Đây là sơ đồ cú pháp: thay bằng ngày và tên thật sau khi xác định chính sách. Không sao chép nguyên chuỗi YYYY-MM-DD làm giá trị.

Ngày hết hạn tài khoản dùng cho kiểm tra quyền dùng tài khoản theo cơ chế tương ứng. Một mật khẩu mới vẫn không làm tài khoản vượt qua hạn tài khoản độc lập đó.

Nếu cần bỏ ngày hết hạn theo yêu cầu đã được chấp nhận:

~~~bash
sudo chage -E -1 labage01
~~~

Không dùng số 0 để đoán rằng nghĩa là không hết hạn; trường này có cách diễn giải lịch sử không nên dựa vào. Với chage, -1 là cách bỏ ngày hết hạn được tài liệu mô tả.

### 6.3. Một ngày đã qua để vô hiệu hóa theo cơ chế tuổi

Trong lab tài khoản riêng, chage -E 1 đặt ngày hết hạn rất xa trong quá khứ theo số ngày từ epoch. Nó không phải “hết hạn sau một ngày kể từ bây giờ”.

Để khóa theo cơ chế hạn tài khoản trong bài, có thể dùng:

~~~bash
sudo chage -E 1 labage01
sudo chage -l labage01
~~~

Việc kiểm tra account của dịch vụ phải thực thi trạng thái này. Nó không hủy những tiến trình hoặc phiên đã tồn tại và không thu hồi token ngoài hệ thống mật khẩu cục bộ.

## 7. Khóa và mở khóa mật khẩu

### 7.1. Khóa

~~~bash
sudo passwd -l labage01
sudo passwd -S labage01
~~~

Usermod cũng có tùy chọn khóa mật khẩu tương ứng:

~~~bash
sudo usermod -L labage01
~~~

Chỉ cần dùng một công cụ phù hợp cho yêu cầu. Cơ chế khóa mật khẩu không tự vô hiệu mọi phương thức truy cập khác; xem [usermod manual page](https://manpages.debian.org/bookworm/passwd/usermod.8.en.html).

Nếu cần thu hồi rộng hơn, phải xác định phương thức đăng nhập, kiểm tra account của dịch vụ, key/token, phiên, tiến trình và công việc nền. Không báo “khóa toàn bộ” chỉ vì passwd -S hiện L.

### 7.2. Mở lại

~~~bash
sudo passwd -u labage01
sudo passwd -S labage01
sudo chage -l labage01
~~~

Chỉ mở khi trạng thái trước khóa đã có mật khẩu phù hợp và việc mở được phép. Nếu tài khoản không có mật khẩu hợp lệ để khôi phục, công cụ có thể từ chối thao tác tạo trạng thái không an toàn. Đừng xóa trường mật khẩu để vượt qua; xác định mục đích và đặt mật khẩu mới bằng quy trình phù hợp nếu cần.

Mở khóa mật khẩu không tự bỏ ngày hết hạn tài khoản. Ngược lại, bỏ ngày hết hạn tài khoản không tự gỡ L.

### 7.3. Tham số bỏ giới hạn có phạm vi riêng

Trong chage:

| Giá trị | Tác động được dùng trong bài |
|---|---|
| -M -1 | Bỏ kiểm tra tuổi tối đa mật khẩu theo cơ chế này |
| -I -1 | Bỏ giới hạn inactivity sau hạn mật khẩu |
| -E -1 | Bỏ ngày hết hạn tài khoản |
| -m 0 | Không yêu cầu đợi số ngày tối thiểu giữa các lần đổi |

Chúng không mở khóa do thử sai của một mô-đun khác, không khôi phục token và không cấp lại nhóm bị thu hồi. Hoàn tác phải quay về đúng giá trị trước đó; không đặt mọi tài khoản thành “không giới hạn” như một mẹo sửa lỗi đăng nhập.

## 8. Chính sách mặc định và tài khoản đã có

Một số cấu hình như PASS_MAX_DAYS, PASS_MIN_DAYS hoặc PASS_WARN_AGE trong login.defs được các công cụ sử dụng khi tạo tài khoản theo cơ chế của chúng. Sửa mặc định không tự cập nhật mọi bản ghi đã có.

Tương tự, chất lượng mật khẩu, lịch sử mật khẩu hoặc giới hạn thử sai có thể được các mô-đun PAM và nguồn danh tính quyết định, không chỉ ba trường tuổi này. Vai trò của login.defs được mô tả tại [login.defs manual page](https://man7.org/linux/man-pages/man5/login.defs.5.html).

Trong bài, thay chage theo một tài khoản lab để quan sát tác động. Không sửa toàn hệ thống hoặc PAM chỉ để một bài thử thành công. Một dòng cấu hình hợp lệ về cú pháp cũng có thể làm thay đổi đường quản trị quan trọng nếu áp dụng sai phạm vi.

### Hồ sơ thay đổi cần có gì?

- Tài khoản, UID và nguồn danh tính.
- Trạng thái mật khẩu trước/sau theo passwd -S.
- Các trường tuổi và hạn tài khoản trước/sau theo chage.
- Đường đăng nhập đã kiểm thử, thời điểm và kết quả.
- Những phương thức khác chưa được kiểm chứng.
- Giá trị cần phục hồi và người chịu trách nhiệm giữ tài khoản lab hoặc thu hồi.

Không lưu mật khẩu hoặc hash trong hồ sơ đó.

## 9. Thực hành trên một tài khoản lab mới

### 9.1. Điều kiện và tạo tài khoản

Dùng máy ảo được phép quản trị, một tài khoản quản trị riêng và console hoặc phương tiện phục hồi. Không dùng tài khoản đang mở kết nối quản trị làm mục tiêu.

Kiểm tra tên trước:

~~~bash
whoami
sudo -v
getent passwd labage01
getent group labage01
sudo ls -ld -- /home/labage01
~~~

Nếu bất kỳ tài nguyên nào đã có hoặc nguồn danh tính chưa rõ, chọn tên mới nhất quán; không xóa đối tượng cũ để lấy tên lab. Không coi lỗi tra cứu dịch vụ từ xa là bằng chứng tên trống.

Tạo mới:

~~~bash
sudo adduser labage01
~~~

Nhập mật khẩu lab đủ yêu cầu qua lời nhắc. Không thêm nhóm quản trị, không mở SSH mới và không sử dụng dữ liệu thật trong home tài khoản này.

Kiểm tra và ghi hiện trạng:

~~~bash
getent -s files passwd labage01
id labage01
sudo passwd -S labage01
sudo chage -l labage01
~~~

Các bước kế tiếp chỉ áp dụng khi đây đúng là tài khoản mới do bạn tạo và có một mật khẩu sử dụng được, không phải tài khoản có sẵn của người khác.

### 9.2. Thiết lập trạng thái lab đã biết

Đối với đúng tài khoản lab mới, đặt trạng thái tuổi cơ sở để các lần thử dễ đối chiếu:

~~~bash
sudo chage -m 0 -M -1 -W 7 -I -1 -E -1 labage01
sudo chage -l labage01
~~~

Đây là trạng thái cơ sở của bài thử: không đặt tuổi tối đa, không inactivity theo hạn mật khẩu và không hạn tài khoản, có giá trị cảnh báo được lưu. Khi không có hạn tối đa, trường cảnh báo không tự tạo một thời điểm hết hạn.

Nó không phải cấu hình khuyến nghị cho mọi tài khoản thật. Nếu bài được điều chỉnh để dùng tài khoản có trước, phải phục hồi theo hiện trạng đã ghi thay vì dùng bộ giá trị lab này.

### 9.3. Đặt tuổi mật khẩu và đối chiếu

~~~bash
sudo chage -m 0 -M 30 -W 7 -I 5 labage01
sudo chage -l labage01
sudo passwd -S labage01
~~~

Xác nhận các trường 0, 30, 7 và 5 theo mô tả công cụ. Ngày hết hạn tài khoản vẫn độc lập, chưa được đặt bởi lệnh này.

Không cần đợi 30 ngày hoặc đổi ngày hệ thống để làm lab. Hãy đọc mốc mà chage tính và giải thích quan hệ giữa ngày đổi, maxdays, cảnh báo và inactivity.

### 9.4. Khóa rồi mở mật khẩu

Với trạng thái trước khóa đã được xác nhận là P:

~~~bash
sudo passwd -l labage01
sudo passwd -S labage01
sudo chage -l labage01
~~~

Mong đợi trạng thái mật khẩu L. Các trường tuổi không phải vì thế tự chuyển thành một chính sách thu hồi toàn diện.

Mở lại đúng tài khoản này:

~~~bash
sudo passwd -u labage01
sudo passwd -S labage01
~~~

Mong đợi trở về P nếu bí mật trước khóa có thể được khôi phục theo cơ chế công cụ. Nếu không như vậy, dừng và đọc thông báo, không sử dụng mật khẩu rỗng như cách sửa.

### 9.5. Đặt hạn tài khoản trong quá khứ rồi bỏ

~~~bash
sudo chage -E 1 labage01
sudo chage -l labage01
sudo passwd -S labage01
~~~

Quan sát Account expires là một ngày trong quá khứ, còn mã mật khẩu có thể vẫn P. Hai điều đó không mâu thuẫn.

Vì trạng thái cơ sở lab đã xác nhận không có ngày hết hạn, phục hồi:

~~~bash
sudo chage -E -1 labage01
sudo chage -l labage01
~~~

Không dùng giá trị này cho tài khoản thật nếu trước đó có thời hạn hợp lệ cần giữ.

### 9.6. Yêu cầu đổi mật khẩu lần tiếp theo

Đảm bảo min days của lab vẫn là 0 và tài khoản không còn bị khóa mật khẩu/hết hạn tài khoản theo các bước trước:

~~~bash
sudo chage -d 0 labage01
sudo chage -l labage01
~~~

Quan sát trạng thái yêu cầu đổi. Không cần chạy tiếp passwd -e vì đó sẽ chỉ minh họa cùng mục tiêu lần nữa.

Nếu máy lab có console/đường đăng nhập tương tác được cấu hình phù hợp, có thể kiểm thử bằng một phiên đăng nhập mới của labage01, giữ phiên quản trị riêng. Ghi xem người dùng được yêu cầu thay hay bị dịch vụ từ chối do không hỗ trợ hội thoại.

Chạy một lệnh dưới danh tính khác qua đặc quyền quản trị, chẳng hạn sudo -u, không thay cho việc kiểm thử mật khẩu của người dùng trên đường xác thực đích. Không cấu hình SSH mới chỉ để có một bài thử mật khẩu.

Để kết thúc trạng thái buộc đổi trong tài khoản lab nếu chưa kiểm thử hội thoại, quản trị viên đặt một mật khẩu lab mới qua tương tác:

~~~bash
sudo passwd labage01
sudo chage -l labage01
~~~

Kiểm tra ngày đổi mới và chính sách tuổi vẫn phù hợp. Đây là một thay mật khẩu thật cho tài khoản lab, không phải phục hồi mật khẩu cũ. Không sửa metadata ngày để giả lập rằng bí mật đã được thay.

### 9.7. Phục hồi trạng thái tuổi lab và bàn giao

Nếu giữ tài khoản lab cho lần học tiếp, trở về trạng thái cơ sở đã quy định:

~~~bash
sudo chage -m 0 -M -1 -W 7 -I -1 -E -1 labage01
sudo passwd -S labage01
sudo chage -l labage01
~~~

Xác nhận mật khẩu không còn khóa theo bài thử và không còn yêu cầu đổi do last-day=0. Nếu đã đổi bí mật, giữ bí mật mới theo cách phù hợp, không đưa vào báo cáo.

Không tự xóa tài khoản hoặc home trong bài này. Nếu không còn nhu cầu giữ, xử lý vòng đời theo quy trình riêng đã xác định; việc đặt tuổi cơ sở không thay cho thu hồi một tài khoản không còn được phép tồn tại.

## 10. Chẩn đoán trước khi mở khóa hoặc bỏ hạn

Khi một người dùng báo bị khóa, thu thập đúng thông báo và đường truy cập:

| Quan sát | Câu hỏi tiếp |
|---|---|
| Passwd -S báo L | Có chủ ý khóa mật khẩu không; phương thức khác ra sao? |
| Mật khẩu P nhưng đăng nhập bị từ chối | Account expiry, PAM, nhóm, shell, dịch vụ hoặc nguồn danh tính có ảnh hưởng không? |
| Yêu cầu đổi mật khẩu nhưng không có hộp thoại | Dịch vụ có hỗ trợ hội thoại thay mật khẩu không? |
| Chage báo hết hạn tài khoản | Mốc đó còn đúng yêu cầu nghiệp vụ không? |
| Hết inactivity | Nó phát sinh sau hạn mật khẩu nào; quy trình khôi phục được phép là gì? |
| Nhiều lần thử sai | Có mô-đun/tầng chống thử sai độc lập không? |
| Đổi xong nhưng phiên cũ vẫn chạy | Chính sách với phiên/tiến trình hiện có là gì? |
| Chỉ tài khoản từ xa lỗi | Có cần kiểm tra nguồn danh tính thay vì sửa local không? |

Không giải quyết bằng cách xóa mật khẩu, gỡ mọi giới hạn hoặc bỏ mô-đun PAM mà chưa biết nguyên nhân. Một thay đổi khôi phục cần giữ những ràng buộc hợp lệ và được kiểm chứng trên đường truy cập liên quan.

Nếu quản trị viên đặt mật khẩu cho người dùng khác, việc passwd báo thành công chỉ xác nhận tác vụ ở phạm vi công cụ đó. Kiểm tra lại trạng thái và đường sử dụng, không mặc định đã xử lý mọi khóa.

## 11. Bài tập tự giải

### Câu 1 — Phân biệt ba mốc

Giải thích khác nhau giữa thời hạn mật khẩu 30 ngày, inactivity 5 ngày và ngày hết hạn tài khoản cụ thể. Inactivity có nghĩa là không đăng nhập trong 5 ngày không?

### Câu 2 — Hai trạng thái đồng thời

Passwd -S báo P nhưng chage cho thấy Account expires trong quá khứ. Có mâu thuẫn không? Đặt mật khẩu mới có tự xử lý mọi nguyên nhân từ chối không?

### Câu 3 — Dùng sai tùy chọn

Vì sao passwd -d không phải cách khóa mật khẩu? Trạng thái NP cần được hiểu theo dịch vụ thế nào?

### Câu 4 — Buộc đổi và tài khoản tự động

Một job dùng tài khoản không tương tác. Quản trị viên áp dụng chage -d 0 như cho người dùng console. Tác vụ có thể gặp vấn đề gì và cần xác định trước điều gì?

### Câu 5 — Khóa chưa thu hồi phiên

Sau passwd -l, một phiên đã mở còn hoạt động. Vì sao không nên kết luận lệnh khóa thất bại? Những tài nguyên nào còn nằm ngoài phạm vi khóa mật khẩu?

### Câu 6 — Phục hồi đúng phạm vi

Tài khoản vừa có L vừa có ngày hết hạn hợp lệ do hợp đồng. Một yêu cầu chỉ cho phép mở lại mật khẩu. Có nên dùng luôn chage -E -1 không? Vì sao?

### Câu 7 — Giá trị đặc biệt

Phân biệt chage -d 0, chage -E 1 và chage -E -1. Những số đó có cùng nghĩa là “một số ngày tính từ hôm nay” không?

### Câu 8 — Chính sách và thao tác

Có nên đặt mặc định cùng chu kỳ đổi mật khẩu cho mọi tài khoản chỉ vì công cụ có -M không? Điều gì phân biệt học cơ chế với quyết định chính sách?

## 12. Hướng dẫn tự đối chiếu

### Bảng kiểm chứng lab

| Bước | Kết quả cần kiểm tra |
|---|---|
| Tạo tài khoản riêng | Nguồn files, UID thật, không trùng tài nguyên cũ |
| Trạng thái cơ sở | Mật khẩu P, không hạn tối đa/inactivity/hạn tài khoản theo bộ lab |
| Đặt 0/30/7/5 | Các trường đúng, hạn tài khoản chưa tự đổi |
| Khóa mật khẩu | L, dữ liệu tuổi vẫn được đọc độc lập |
| Mở mật khẩu | P nếu trạng thái trước khóa phù hợp |
| Đặt -E 1 | Hạn tài khoản trong quá khứ, mã mật khẩu không nhất thiết đổi |
| Đặt -E -1 | Bỏ hạn tài khoản theo trạng thái cơ sở lab |
| Đặt -d 0 | Có yêu cầu đổi ở lần phù hợp tiếp theo |
| Đổi mật khẩu tương tác | Có bí mật mới/ngày đổi mới, không coi là khôi phục bí mật cũ |
| Kết thúc | Tuổi cơ sở lab được phục hồi và không còn khóa thử nghiệm chưa xử lý |

Các trạng thái P/L không mô tả trọn vẹn đăng nhập. Báo cáo phải chỉ rõ đã thử đường nào và còn phương thức nào chưa kiểm chứng.

### Gợi ý đáp án

**Câu 1.** Maxdays tính tuổi từ ngày đổi; inactivity là khoảng sau khi mật khẩu hết hạn; account expiry là một mốc độc lập. Inactivity ở đây không đo ngày kể từ lần đăng nhập cuối.

**Câu 2.** Không mâu thuẫn. P mô tả mật khẩu còn sử dụng được theo trường trạng thái, không xóa account expiry hoặc chính sách khác. Đặt mới cần được tách khỏi quyết định bỏ ngày hết hạn.

**Câu 3.** Tùy chọn đó xóa mật khẩu, tạo trạng thái không có mật khẩu. Dịch vụ có thể từ chối hoặc cho phép tùy chính sách; nó không tương đương khóa bằng -l.

**Câu 4.** Job có thể không trả lời được yêu cầu đổi và thất bại. Cần biết cơ chế xác thực, kiểm tra account, phương thức quản lý bí mật và quy trình thay phù hợp cho tự động hóa.

**Câu 5.** Phiên đã xác thực không tự bị kết thúc bởi đổi trường khóa. SSH key, token, phiên và tiến trình hiện có cần đánh giá theo phạm vi riêng; không dùng một kết quả L làm chứng nhận thu hồi toàn bộ.

**Câu 6.** Không. Bỏ hạn tài khoản là một thay đổi khác với yêu cầu mở mật khẩu và có thể phá ràng buộc hợp đồng. Mở đúng lớp rồi kiểm chứng trong phạm vi được phép.

**Câu 7.** D đầu 0 buộc thay mật khẩu lần phù hợp tới; E 1 đặt hạn tài khoản theo epoch trong quá khứ; E -1 bỏ hạn tài khoản. Các giá trị đặc biệt không đồng nghĩa số ngày kể từ hôm nay.

**Câu 8.** Khả năng cấu hình không tự là yêu cầu áp dụng. Quyết định chính sách cần loại tài khoản, rủi ro, phương thức xác thực và yêu cầu tổ chức; giá trị lab chỉ giúp nhìn cơ chế và cách kiểm chứng.

Quản lý mật khẩu có căn cứ cần biết nguồn tài khoản, trạng thái bí mật, từng mốc thời hạn và đường truy cập chịu tác động. Mỗi thay đổi chỉ nên được coi là hoàn thành sau khi kiểm tra lại đúng lớp đã điều chỉnh và giữ được các ràng buộc còn hiệu lực.
