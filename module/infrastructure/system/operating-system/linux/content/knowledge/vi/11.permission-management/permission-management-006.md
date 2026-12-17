# ACL với getfacl, setfacl và quyền kế thừa

Ba lớp quyền owner, group và other đáp ứng nhiều nhu cầu quản trị Linux. Khi cần cho một người hoặc một nhóm bổ sung truy cập một đối tượng mà không đổi nhóm sở hữu, ACL giúp mô tả quyền chi tiết hơn. Hai công cụ chính là getfacl để đọc và setfacl để thay đổi ACL.

Bài học thuộc phần **Phân quyền**, sử dụng Ubuntu làm môi trường minh họa. Nội dung tập trung vào ACL POSIX trên hệ thống tệp hỗ trợ loại ACL này. ACL của NFSv4 hoặc máy chủ SMB có mô hình riêng; không coi các lệnh trong bài là công cụ chung cho mọi kiểu ACL.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Đọc các mục owner, named user, owning group, named group, mask và other.
- Tính quyền hiệu lực thay vì chỉ nhìn quyền được ghi trong một dòng.
- Thêm, sửa và bỏ một mục ACL có chủ đích.
- Phân biệt access ACL với default ACL.
- Giải thích quyền kế thừa khi tạo tệp và thư mục.
- Sao lưu, xem trước và khôi phục ACL trong một phạm vi đã xác định.
- Kiểm chứng thay đổi bằng dữ liệu trước/sau trên thư mục thực hành riêng.

## 1. ACL giải quyết bài toán nào?

Giả sử linh sở hữu một tài liệu và nhóm duan được đọc tài liệu đó. Bạn cần cho minh cùng sửa một tệp, nhưng không muốn cấp quyền ghi cho toàn bộ nhóm duan hoặc mở quyền cho other.

ACL có thể thêm một mục dành riêng cho minh. Tuy vậy, việc thêm mục chưa đủ để kết luận minh sửa được: còn phải xét mask, danh tính thực tế, quyền đi qua đường dẫn và các lớp kiểm tra khác.

Hai loại ACL cần tách riêng:

| Loại | Tác dụng | Đối tượng có thể có |
|---|---|---|
| Access ACL | Quyết định quyền truy cập đối với chính đối tượng hiện tại | Tệp và thư mục |
| Default ACL | Cung cấp mẫu khởi tạo ACL cho đối tượng mới được tạo bên trong | Thư mục |

Default ACL không phải một danh sách quyền bổ sung cho việc đi vào chính thư mục. Một người có thể xuất hiện trong default ACL mà vẫn không vào được thư mục đó vì access ACL không cho phép.

Các định nghĩa và mối quan hệ giữa ACL với mode được mô tả trong [acl(5)](https://man7.org/linux/man-pages/man5/acl.5.html).

## 2. Đọc cấu trúc một ACL

### 2.1. Các mục cơ bản và mục mở rộng

Ví dụ tự dựng cho một tệp:

~~~text
# file: tai-lieu.txt
# owner: 1001
# group: 2000
user::rw-
user:2001:rw-
group::---
group:3000:r--
mask::r--
other::---
~~~

Các số chỉ là dữ liệu tình huống; chúng không xác định tài khoản thật trên máy của bạn.

| Mục | Ý nghĩa |
|---|---|
| user::rw- | Quyền của owner |
| user:2001:rw- | Mục dành cho UID 2001 |
| group::--- | Quyền của nhóm sở hữu đối tượng |
| group:3000:r-- | Mục dành cho GID 3000 |
| mask::r-- | Giới hạn quyền hiệu lực của các mục thuộc lớp chịu mask |
| other::--- | Quyền cho các trường hợp không khớp các lớp trước |

Hai dấu hai chấm liền nhau trong user:: hoặc group:: không phải lỗi thiếu tên. Chúng biểu thị owner hoặc nhóm sở hữu, khác với một mục có UID/GID cụ thể.

ACL mở rộng có mục named user hoặc named group cần mask hợp lệ. Công cụ thường bổ sung hoặc tính lại mask theo quy tắc của nó, nên phải đọc kết quả sau khi sửa.

### 2.2. Quyền được ghi và quyền hiệu lực

Đối với một mục chịu mask:

~~~text
Quyền hiệu lực = quyền trong mục ∩ mask
~~~

Phép giao chỉ giữ bit có ở cả hai phía:

| Quyền trong mục | Mask | Quyền hiệu lực |
|---|---|---|
| rwx | r-x | r-x |
| rw- | r-- | r-- |
| r-x | rw- | r-- |
| -w- | r-- | --- |
| rwx | rwx | rwx |

Trong ví dụ ở trên, UID 2001 có mục rw- nhưng mask r-- làm quyền hiệu lực chỉ còn r--. GID 3000 có r-- nên không bị giảm thêm.

Mask áp dụng cho named user, nhóm sở hữu và named group. Nó không giới hạn mục owner hoặc mục other. Vì vậy, mask::--- không có nghĩa mọi người đều mất quyền; owner vẫn được xét theo user::.

### 2.3. Vì sao ls có thể gây hiểu nhầm?

Với ACL mở rộng có mask, các bit group trong mode tương ứng mask. Chúng không nhất thiết là quyền của riêng mục group::.

ACL ví dụ có user::rw-, mask::r--, other::--- nên mode cơ bản hiển thị là 640, dù group:: là ---.

Dấu + thường thấy sau chuỗi quyền trong ls -l là dấu hiệu cần xem ACL, nhưng không đủ để biết ai được quyền gì. Hãy đọc getfacl và giữ các UID/GID số khi cần đối chiếu danh tính.

### 2.4. ACL không phải phép cộng tất cả quyền của một người

Trong bối cảnh kiểm tra quyền thông thường:

- Nếu danh tính là owner, xét mục owner.
- Nếu khớp named user, xét mục ấy cùng mask.
- Nếu thuộc lớp nhóm phù hợp, xét quyền các mục nhóm khớp theo quy tắc ACL, cùng mask.
- Nếu không khớp các lớp trên, mới xét other.

Đặc biệt, một named user thiếu w không tự lấy thêm w từ một nhóm chỉ vì người đó cũng thuộc nhóm ấy. Tương tự, khớp một lớp nhưng thiếu quyền không có nghĩa được rơi xuống other để lấy quyền rộng hơn.

Khi nhiều mục nhóm khớp, phải áp dụng đúng thuật toán: một mục nhóm khớp phải chứa các quyền đang được yêu cầu và mask cũng phải cho phép chúng. Không tự ghép các bit từ những dòng khác nhau để khẳng định một yêu cầu đồng thời nhiều quyền chắc chắn được đáp ứng.

Các ví dụ sau giả định tiến trình không có đặc quyền vượt kiểm tra quyền và không có lớp chính sách khác can thiệp.

## 3. Đọc ACL bằng getfacl

### 3.1. Kiểm tra công cụ và môi trường

~~~bash
command -v getfacl setfacl
getfacl --version
setfacl --version
~~~

Nếu công cụ chưa có, trên máy Ubuntu thực hành được phép cài gói, gói acl cung cấp các công cụ này. Xác nhận quyền cài đặt của môi trường trước khi thực hiện thao tác quản trị đó. Việc công cụ được cài không tự chứng minh hệ thống tệp đích hỗ trợ ACL POSIX.

Một getfacl chỉ hiển thị ba mục cơ bản cũng chưa đủ để kết luận loại ACL mở rộng đang hoạt động. Cần xem loại hệ thống tệp và thử một thay đổi có kiểm chứng trong phạm vi thực hành được phép.

### 3.2. Chọn cách hiển thị

Với một đường dẫn đã xác định, dùng:

~~~bash
getfacl -- "tai-lieu.txt"
getfacl -n -e -- "tai-lieu.txt"
~~~

-n giữ UID/GID dạng số; -e hiển thị các chú thích quyền hiệu lực. Với thư mục, có thể tách phần cần xem:

~~~bash
getfacl -a -- "thu-muc-du-an"
getfacl -d -- "thu-muc-du-an"
~~~

-a lấy access ACL; -d lấy default ACL. getfacl -p giữ đường dẫn tuyệt đối trong phần tên khi cần tạo bản sao lưu. Xem [getfacl(1)](https://man7.org/linux/man-pages/man1/getfacl.1.html).

Một dòng có thể được trình bày như sau:

~~~text
user:2001:rw-                 #effective:r--
~~~

Đừng bỏ qua chú thích sau dấu # khi đánh giá quyền. Nó giải thích chênh lệch giữa mục được đặt và giới hạn đang áp dụng.

### 3.3. Đọc cùng danh tính và đường dẫn

ACL lưu định danh số; tên hiển thị phụ thuộc phân giải tài khoản tại máy đang đọc. Khi phân tích quyền thực tế, bổ sung:

~~~bash
id
getent passwd 2001
getent group 3000
namei -l -- "thu-muc-du-an/tai-lieu.txt"
~~~

Các truy vấn số trên chỉ là ví dụ. Dùng số thật từ đối tượng bạn đang kiểm tra.

id không đối số cho biết thông tin của tiến trình hiện tại; id theo tên là truy vấn tài khoản. Đừng nhầm nhóm được tra cứu cho một tài khoản với tập nhóm của một ứng dụng đã chạy từ trước.

Một tệp có ACL cho phép đọc vẫn có thể không truy cập được nếu thiếu x ở thư mục cha. Default ACL trên thư mục cha không thay thế quyền đi qua hiện tại.

## 4. Thêm, sửa và bỏ mục bằng setfacl

Các lệnh trong mục này minh họa cú pháp. Chỉ chạy với đối tượng thử của chính bạn hoặc tài nguyên đã được phép sửa.

### 4.1. Thêm hoặc sửa một mục

~~~bash
setfacl -m u:minh:rw- -- "tai-lieu.txt"
setfacl -m g:kiemtoan:r-- -- "tai-lieu.txt"
~~~

-m sửa các mục được nêu. Nếu tên không phân giải được, lệnh có thể thất bại; không tự tạo tài khoản chỉ để chạy được ví dụ. Có thể dùng UID/GID số khi đã xác định đúng danh tính.

Cũng có thể ghép nhiều mục bằng dấu phẩy:

~~~bash
setfacl -m u:2001:rw-,g:3000:r--,m::rw- -- "tai-lieu.txt"
~~~

Việc nêu mask rw- là một quyết định cho toàn bộ các mục chịu mask, không chỉ cho UID 2001. Phải đọc các mục đã có trước khi mở mask.

Cú pháp sửa, xóa và các quy tắc tính mask được mô tả trong [setfacl(1)](https://man7.org/linux/man-pages/man1/setfacl.1.html).

### 4.2. Tính lại mask và giữ mask là hai lựa chọn khác nhau

Mặc định, khi không nêu mask rõ ràng, setfacl thường tính lại mask từ các quyền của nhóm sở hữu, named user và named group. Điều đó có thể làm một mục cũ bớt bị hạn chế.

Ví dụ, trước thao tác có:

~~~text
user:2001:rw-
group::r--
mask::r--
~~~

Nếu một thay đổi làm mask được tính lại thành rw-, UID 2001 có thể bắt đầu ghi được. Vì vậy, “tôi chỉ thêm một mục đọc” chưa mô tả hết tác động nếu mask cũng đổi.

Để không yêu cầu tính lại mask trong một sửa đổi có chủ đích:

~~~bash
setfacl -n -m u:2001:rw- -- "tai-lieu.txt"
~~~

-n không có nghĩa quyền được cấp chắc chắn có hiệu lực. Nếu mask vẫn r-- thì mục rw- vẫn chỉ hiệu lực r--.

Một cách khác là nêu mask rõ ràng trong cùng thay đổi sau khi đã xác định chính sách mong muốn. Không chọn một mask rộng chỉ để hết chú thích effective.

### 4.3. Xem trước rồi kiểm tra kết quả

~~~bash
setfacl --test -m u:2001:rw-,m::rw- -- "tai-lieu.txt"
~~~

--test trình bày ACL dự kiến mà không ghi thay đổi. Nó giúp xem tác động cấu trúc, nhưng không thay thế kiểm thử truy cập của danh tính thật hoặc xác nhận quyền trên thư mục cha.

Sau thao tác thật, đọc lại:

~~~bash
getfacl -n -e -- "tai-lieu.txt"
stat -c '%a %A %n' -- "tai-lieu.txt"
~~~

Nếu setfacl báo lỗi, không bỏ qua thông báo. Ở hệ thống tệp không hỗ trợ, một phần quyền mode có thể bị xử lý theo khả năng của công cụ mà ACL yêu cầu vẫn không được đặt đầy đủ.

### 4.4. Bỏ mục không đồng nghĩa phủ định mọi quyền

Để bỏ mục named user nhưng giữ mask đang có:

~~~bash
setfacl -n -x u:2001 -- "tai-lieu.txt"
~~~

-x nhận tên mục không kèm trường quyền.

Sau khi bỏ mục, danh tính có thể được xét bằng nhóm hoặc other theo cấu trúc còn lại. Nếu trước đó một named user bị hạn chế, xóa mục ấy thậm chí có thể làm danh tính được hưởng quyền nhóm rộng hơn.

Do đó, thu hồi quyền phải được kiểm tra trên toàn bộ các đường quyền có thể áp dụng. ACL POSIX không phải một danh sách các luật deny/allow tùy ý giống mọi hệ thống ACL khác.

## 5. Default ACL và quyền kế thừa

### 5.1. Một thư mục có hai câu hỏi quyền riêng

Với thu-muc-du-an:

- Access ACL trả lời ai được truy cập chính thư mục này.
- Default ACL trả lời ACL ban đầu của đối tượng mới bên trong được hình thành thế nào.

Một mẫu default ACL đầy đủ có thể là:

~~~text
default:user::rwx
default:user:2001:rwx
default:group::---
default:mask::rwx
default:other::---
~~~

Các mục default không thay thế các mục access đứng phía trên chúng trong đầu ra getfacl.

Có thể đặt mẫu trên bằng tiền tố d: của setfacl:

~~~bash
setfacl -m d:u::rwx,d:u:2001:rwx,d:g::---,d:m::rwx,d:o::--- \
  -- "thu-muc-du-an"
~~~

Đây là cú pháp minh họa. Nó tạo chính sách kế thừa cụ thể cho UID 2001, không phải một cấu hình mặc định phù hợp mọi dự án.

### 5.2. Chỉ tác động tới việc tạo mới

Đặt default ACL không sửa ngược ACL của những tệp đã tồn tại.

| Đối tượng | Có tự nhận mẫu vừa đặt không? |
|---|---|
| Tệp có sẵn từ trước | Không |
| Thư mục con đã tồn tại từ trước | Không tự đổi chỉ vì default ACL của cha đổi |
| Tệp mới tạo bên trong | Access ACL được khởi tạo theo default ACL và mode yêu cầu |
| Thư mục mới tạo bên trong | Có access ACL khởi tạo và có thể tiếp tục mang default ACL kế thừa |

Muốn xử lý dữ liệu cũ và đặt chính sách cho dữ liệu mới là hai phạm vi thay đổi riêng. Không dùng một lệnh đệ quy cho cả hai chỉ vì cùng có tên người dùng.

### 5.3. Default ACL vẫn bị giới hạn bởi mode ứng dụng yêu cầu

Khi có default ACL của cha, việc tạo đối tượng dùng ACL kế thừa và giới hạn theo mode của lời gọi tạo. Không tiếp tục áp umask như một lớp trừ độc lập trong bước đó. Cơ chế này được nêu trong [umask(2)](https://man7.org/linux/man-pages/man2/umask.2.html).

Với default ACL ở ví dụ và không có bit đặc biệt:

| Đối tượng và mode ứng dụng yêu cầu | Mode kết quả dự kiến | Hiệu lực của mục UID 2001 |
|---|---:|---|
| Tệp được tạo với 0666 | 660 | rw- |
| Thư mục được tạo với 0777 | 770 | rwx |
| Tệp được tạo với 0600 | 600 | --- do mask bị giới hạn |

Một tệp mới tạo với 0666 không tự có quyền thực thi hiệu lực chỉ vì mục default:user:2001:rwx chứa x. Giới hạn mode sẽ loại x khỏi phần quyền hiệu lực tương ứng.

Với tệp 0600, một mục named user có thể vẫn xuất hiện trong ACL nhưng bị mask giới hạn về ---. “Có tên trong ACL” và “có quyền hiệu lực” là hai việc khác nhau.

### 5.4. Vì sao ứng dụng khác nhau tạo kết quả khác nhau?

Một ứng dụng có thể yêu cầu 0666 khi tạo tệp dữ liệu; một công cụ tạo tệp riêng có thể yêu cầu chỉ owner đọc/ghi. Ứng dụng cũng có thể đổi mode sau khi tạo.

Ngoài ra:

- Di chuyển trong cùng hệ thống tệp thường giữ đối tượng cùng ACL của nó, không tạo lại quyền từ default ACL nơi nhận.
- Sao chép có giữ thuộc tính có thể mang theo ACL hoặc mode của nguồn.
- Trình soạn thảo có thể tạo tệp tạm rồi thay thế tên cũ.
- Sao chép giữa hai hệ thống tệp khác mô hình ACL có thể không bảo toàn đầy đủ.

Các tùy chọn giữ quyền của công cụ sao chép phải được kiểm tra riêng; [tài liệu GNU Coreutils về sao chép](https://www.gnu.org/software/coreutils/manual/coreutils.pdf#page=122) lưu ý sự phụ thuộc hệ thống và định dạng ACL.

Vì vậy, muốn kiểm chứng chính sách cho một ứng dụng, hãy tạo dữ liệu thử bằng đúng ứng dụng và quan sát kết quả. Một thử nghiệm touch không chứng minh mọi chương trình sẽ tạo cùng ACL.

### 5.5. Default ACL và setgid không cùng chức năng

| Cơ chế | Điều nó chủ yếu giúp kiểm soát |
|---|---|
| Setgid trên thư mục | Nhóm sở hữu được kế thừa theo cơ chế hệ thống tệp |
| Default ACL | Mẫu quyền ban đầu cho đối tượng mới |
| Access ACL | Quyền trên đối tượng hiện tại |

Một thư mục dự án có thể cần cả setgid và default ACL, nhưng bật một cơ chế không tự tạo cơ chế kia. Một nhóm được kế thừa đúng vẫn có thể thiếu quyền ghi; một named user được cấp quyền không có nghĩa nhóm sở hữu đã đổi.

Bài thực hành dưới đây không bật setgid để giữ việc quan sát mode và mask đơn giản.

### 5.6. Bỏ default ACL không thu hồi quyền đã kế thừa

~~~bash
setfacl -k -- "thu-muc-du-an"
~~~

-k bỏ default ACL trên đúng thư mục được chỉ định. Các tệp đã có và default ACL đã nằm trên thư mục con cần được xem riêng.

Nếu một thư mục con vẫn có default ACL, nó có thể tiếp tục truyền quyền cho đối tượng mới bên trong, kể cả sau khi cha của nó đã bị bỏ default ACL.

Đây là lý do một yêu cầu “ngừng cấp quyền cho người này từ nay về sau” phải xác định phạm vi các thư mục tạo dữ liệu, không chỉ sửa một thư mục gốc rồi coi như đã thu hồi toàn bộ.

## 6. Quan hệ với chmod, phạm vi đệ quy và hệ thống tệp

### 6.1. chmod có thể đổi mask

Với access ACL mở rộng, thao tác thay các bit group bằng chmod có thể thay mask. Chẳng hạn, chmod g-w có thể làm nhiều named user hoặc named group mất quyền ghi hiệu lực cùng lúc.

Ngược lại, chmod g+w có thể mở lại quyền ghi của một mục đã ghi rw- nhưng bị mask chặn. Hãy xem ACL trước và sau một thay đổi chmod trên đối tượng có ACL.

Không coi chmod 640 là lệnh xóa mọi ACL bổ sung. Cũng không coi việc thêm named user là hoàn toàn tách khỏi mode.

### 6.2. Không cấp x đồng loạt chỉ để thư mục đi được

Tệp dữ liệu và thư mục có nhu cầu khác nhau. setfacl hỗ trợ X cho quyền thực thi/tìm kiếm có điều kiện; tuy nhiên, nó không tự biết nội dung nào là chương trình.

Trong cây đã được kiểm kê, có thể cân nhắc chọn riêng loại đối tượng hoặc dùng X khi chính sách phù hợp. Không áp rwx đệ quy lên mọi dữ liệu để khắc phục một thư mục cha thiếu x.

Một thao tác đệ quy còn phải xác định liên kết, mount khác và những đối tượng được người khác tạo trong cây. Bài này không cần sửa ACL đệ quy trên dữ liệu thật.

### 6.3. Có công cụ không đồng nghĩa nguồn đích hỗ trợ

Nếu có thông báo Operation not supported hoặc ACL không được giữ, xác định:

1. Loại hệ thống tệp và mount đang chứa đường dẫn.
2. Loại ACL mà máy chủ hoặc hệ thống tệp hỗ trợ.
3. Quyền của người thực hiện.
4. Thông báo lỗi và các thay đổi thực tế đã xảy ra.

Không dùng một kết quả getfacl ba dòng để tự khẳng định máy chủ SMB đang dùng đúng ACL POSIX đó. Với chia sẻ mạng, quyền thực tế có thể còn được quyết định ở máy chủ.

## 7. Sao lưu, xem trước và khôi phục

### 7.1. Lưu trạng thái có đủ đường dẫn

Với một tệp thử đã xác định:

~~~bash
getfacl -p -n -- "$target_file" > "$acl_backup"
~~~

-p giữ đường dẫn tuyệt đối; -n giữ số định danh. Đặt tệp sao lưu ngoài tập đối tượng mà bạn đang thay đổi ACL.

Đây là sao lưu metadata quyền, không phải sao lưu nội dung. Nó không khôi phục một tệp đã bị xóa, tên đã bị đổi hoặc dữ liệu đã bị ghi đè.

### 7.2. Xem trước rồi khôi phục đúng phạm vi

~~~bash
setfacl --test --restore="$acl_backup"
setfacl --restore="$acl_backup"
~~~

Chỉ chạy khôi phục thật sau khi đã xác nhận bản sao lưu chứa đúng đường dẫn và quyền cần khôi phục. Đường dẫn tuyệt đối không tự trở nên an toàn nếu tệp sao lưu không thuộc phạm vi bạn định xử lý.

--restore có thể cố khôi phục owner/group từ phần chú thích và xử lý các bit đặc biệt từ thông tin flags. Vì thế, đây không phải một phép nhập “chỉ vài dòng named user”. Hành vi được mô tả trong tài liệu setfacl đã dẫn.

Sau khôi phục, đọc lại từng đối tượng liên quan. Một lỗi giữa chừng không có nghĩa các thay đổi trước lỗi đã tự được hoàn tác.

### 7.3. Phân biệt sửa mục với tháo bỏ ACL mở rộng

setfacl -x xử lý mục được chỉ định. Tùy chọn -b dùng để bỏ các mục ACL mở rộng, giữ các mục cơ bản theo chức năng của công cụ.

Tháo bỏ ACL mở rộng không đồng nghĩa khôi phục trạng thái trước một lần sửa. Nếu cần quay về trạng thái đã chụp, sử dụng bản sao lưu đã xác nhận thay vì đoán một bộ ba quyền ban đầu.

Default ACL có thao tác bỏ riêng bằng -k. Luôn đọc lại cả access và default ACL theo đúng mục tiêu của công việc.

## 8. Thực hành: quan sát access ACL và kế thừa

### 8.1. Chuẩn bị một phạm vi riêng

Thực hiện bằng tài khoản thông thường trên Ubuntu với hệ thống tệp cục bộ hỗ trợ ACL POSIX. Cần có getfacl, setfacl, stat, mktemp, mkdir và touch.

Bài dùng một UID số làm nhãn minh họa để quan sát ACL; không yêu cầu tạo hoặc đăng nhập tài khoản mang UID đó. Nếu muốn thử quyền bằng danh tính thật, cần một tài khoản thử khác owner đã tồn tại và được phép sử dụng, cùng đường dẫn cho phép đi qua. Phần lab chính chỉ kiểm chứng cấu trúc metadata.

Tạo thư mục ngoài dữ liệu đang làm việc:

~~~bash
if lab_dir=$(umask 077; mktemp -d /tmp/acl-lab.XXXXXX); then
    printf 'Thu muc thuc hanh: %s\n' "$lab_dir"
else
    printf 'Khong tao duoc thu muc; dung tai day.\n' >&2
fi
~~~

Chỉ tiếp tục nếu lệnh thành công và đường dẫn đúng dưới /tmp/acl-lab. Giữ nguyên biến trong cùng shell.

Đọc ACL của thư mục mới trước khi tiếp tục:

~~~bash
getfacl -n -e -- "$lab_dir"
~~~

Các kết quả dự kiến trong lab giả định thư mục gốc không nhận default ACL hoặc các mục ACL mở rộng khác từ môi trường cha. Nếu có, ghi lại và chọn phạm vi thực hành phù hợp; không tự tháo ACL ngoài bài để ép kết quả.

Chọn nhãn UID khác UID owner hiện tại:

~~~bash
lab_uid=60001
if [ "$(id -u)" = "$lab_uid" ]; then
    lab_uid=60002
fi
printf 'UID minh hoa trong ACL: %s\n' "$lab_uid"
~~~

UID này có thể có hoặc không có tên trên máy. Không suy ra người dùng thực tế từ con số giả định. Thư mục gốc riêng của bài vẫn giới hạn đi qua, nên ACL trên tệp con chưa tự mở truy cập cho người khác từ bên ngoài.

### 8.2. Tạo tệp và thêm access ACL

~~~bash
target_file="$lab_dir/item.txt"
acl_backup="$lab_dir/item.before.acl"

printf '%s\n' 'Du lieu thu ACL' > "$target_file"
chmod 600 -- "$target_file"
getfacl -n -e -- "$target_file"

setfacl --test -m "u:$lab_uid:rw-,m::rw-" -- "$target_file"
setfacl -m "u:$lab_uid:rw-,m::rw-" -- "$target_file"

getfacl -n -e -- "$target_file"
stat -c '%a %A %n' -- "$target_file"
~~~

Dự kiến phần access ACL có:

~~~text
user::rw-
user:<UID minh họa>:rw-
group::---
mask::rw-
other::---
~~~

Mode là 660. Hai chữ số 6 đầu không chứng minh nhóm sở hữu được rw: group:: vẫn ---, còn các bit group trong mode đang phản ánh mask.

Nếu setfacl báo lỗi, dừng phần sửa tại đây và ghi lại môi trường. Không bỏ qua lỗi rồi tiếp tục giải thích kết quả như thể ACL đã được đặt.

### 8.3. Lưu trạng thái rồi hạn chế mask

~~~bash
getfacl -p -n -- "$target_file" > "$acl_backup"

setfacl -m m::r-- -- "$target_file"
getfacl -n -e -- "$target_file"
stat -c '%a %A %n' -- "$target_file"
~~~

Dự kiến mode là 640. Mục UID minh họa vẫn rw- nhưng quyền hiệu lực chỉ r--.

Thử sửa mục mà không tính lại mask:

~~~bash
setfacl -n -m "u:$lab_uid:rwx" -- "$target_file"
getfacl -n -e -- "$target_file"
~~~

Mục được ghi thành rwx nhưng vẫn chỉ hiệu lực r--. Đây là một phép quan sát mask, không phải minh chứng rằng tài khoản thật đã thực hiện được thao tác đọc.

### 8.4. Khôi phục bản sao lưu của đúng tệp thử

~~~bash
setfacl --test --restore="$acl_backup"
setfacl --restore="$acl_backup"

getfacl -n -e -- "$target_file"
stat -c '%a %A %n' -- "$target_file"
~~~

Trong điều kiện bài thử, mục UID minh họa trở lại rw-, mask trở lại rw- và mode trở lại 660. Nội dung tệp không phải đối tượng được khôi phục bởi thao tác này.

### 8.5. Đặt access ACL và default ACL trên thư mục thử

Tạo một tệp trước khi đặt mẫu kế thừa:

~~~bash
shared_dir="$lab_dir/shared"
mkdir -- "$shared_dir"
chmod 700 -- "$shared_dir"

printf '%s\n' 'Tep co truoc default ACL' > "$shared_dir/old.txt"
chmod 600 -- "$shared_dir/old.txt"
~~~

Thêm access ACL của chính thư mục, rồi đặt mẫu default riêng:

~~~bash
setfacl -m "u:$lab_uid:rwx,m::rwx" -- "$shared_dir"

setfacl -m "d:u::rwx,d:u:$lab_uid:rwx,d:g::---,d:m::rwx,d:o::---" \
  -- "$shared_dir"

getfacl -n -e -- "$shared_dir"
getfacl -n -e -- "$shared_dir/old.txt"
~~~

Ở shared, có cả các mục access và default. old.txt vẫn giữ trạng thái trước, không tự nhận named user mới.

Việc thư mục con có access ACL cho UID minh họa chưa vượt qua thư mục gốc riêng của bài. Không dùng lab này để tuyên bố đã kiểm thử truy cập từ một tài khoản khác.

### 8.6. Tạo các loại đối tượng mới

~~~bash
(
    umask 077
    touch "$shared_dir/new.txt"
    mkdir -- "$shared_dir/newdir"
)

private_file=$(umask 077; mktemp "$shared_dir/private.XXXXXX")
~~~

mktemp tạo tệp theo mẫu quyền riêng cho owner, khác với tạo tệp dữ liệu thông thường. Đặc điểm này được mô tả trong [mktemp(1)](https://man7.org/linux/man-pages/man1/mktemp.1.html).

Chỉ tiếp tục nếu các lệnh tạo thành công và private_file chứa đường dẫn tệp vừa tạo. Sau đó:

~~~bash
getfacl -n -e -- "$shared_dir/old.txt" "$shared_dir/new.txt" \
  "$shared_dir/newdir" "$private_file"

stat -c '%a %A %n' -- "$shared_dir/old.txt" "$shared_dir/new.txt" \
  "$shared_dir/newdir" "$private_file"
~~~

Dự kiến trong điều kiện lab:

| Đối tượng | Mode | Điều cần thấy |
|---|---:|---|
| old.txt | 600 | Không được sửa hồi tố |
| new.txt | 660 | Mục UID minh họa có hiệu lực rw-, không có x hiệu lực |
| newdir | 770 | Access ACL cho thư mục và default ACL kế thừa |
| Tệp private do mktemp tạo | 600 | Mục named user có thể còn, nhưng mask không cấp quyền cho nó |

Hãy nhìn cả giá trị của mục và chú thích effective. Trên new.txt, dòng named user có thể vẫn ghi rwx trong khi hiệu lực là rw-. Trên tệp private, mask có thể là ---.

Umask 077 trong thử nghiệm không tự làm new.txt thành 600 khi default ACL và mode tạo 0666 đang quyết định kết quả. Tệp private khác vì mode tạo của công cụ đã giới hạn chặt hơn.

### 8.7. Bỏ default ACL ở cha và quan sát thư mục con

~~~bash
setfacl -k -- "$shared_dir"
getfacl -d -- "$shared_dir"
getfacl -d -- "$shared_dir/newdir"
~~~

shared không còn các mục default, nhưng newdir vẫn có default ACL đã kế thừa.

Tạo dữ liệu ở hai mức:

~~~bash
(
    umask 077
    touch "$shared_dir/after.txt"
    touch "$shared_dir/newdir/grandchild.txt"
)

getfacl -n -e -- "$shared_dir/after.txt" \
  "$shared_dir/newdir/grandchild.txt"

stat -c '%a %A %n' -- "$shared_dir/after.txt" \
  "$shared_dir/newdir/grandchild.txt"
~~~

Dự kiến after.txt là 600, còn grandchild.txt là 660. Hai tệp được tạo sau cùng một thời điểm nhưng ở hai thư mục có mẫu kế thừa khác nhau.

Các tệp new.txt, old.txt và tệp private không tự đổi ACL vì thao tác -k trên shared.

### 8.8. Ghi nhận kết quả và dọn phạm vi thử

Lập bảng:

| Thời điểm/thao tác | Đối tượng | Access ACL/mask | Default ACL | Mode |
|---|---|---|---|---:|
| Sau khi thêm named user | item.txt | Điền từ getfacl | Không áp dụng | Điền từ stat |
| Sau khi giới hạn mask | item.txt | Điền từ getfacl | Không áp dụng | Điền từ stat |
| Sau khôi phục | item.txt | Điền từ getfacl | Không áp dụng | Điền từ stat |
| Sau đặt default ACL | shared | Điền từ getfacl | Điền từ getfacl | Điền từ stat |
| Sau tạo mới | new.txt/newdir | Điền riêng từng đối tượng | Phân biệt tệp và thư mục | Điền từng mode |
| Sau bỏ default của cha | after.txt/grandchild.txt | Điền riêng | Nêu nguồn kế thừa | Điền từng mode |

Không cần xóa ACL trước khi xóa các đối tượng thử. Nếu không giữ lab, kiểm tra lại các biến và đường dẫn đã in; chỉ dọn khi chúng vẫn trỏ đúng phạm vi bạn vừa tạo.

~~~bash
printf 'Thu muc sap don: %s\n' "$lab_dir"
ls -la -- "$lab_dir"
ls -la -- "$shared_dir"
~~~

Xóa những tệp đã biết rồi dùng rmdir với các thư mục rỗng:

~~~bash
rm -- "$target_file" "$acl_backup" "$shared_dir/old.txt" \
  "$shared_dir/new.txt" "$shared_dir/after.txt" \
  "$shared_dir/newdir/grandchild.txt" "$private_file"

rmdir -- "$shared_dir/newdir"
rmdir -- "$shared_dir"
rmdir -- "$lab_dir"
~~~

Nếu có lỗi hoặc nội dung ngoài dự kiến, dừng để kiểm tra. Không thay bằng xóa đệ quy những đối tượng chưa xác định.

## 9. Bài tập tình huống

Các ca sau độc lập và dùng dữ liệu giả định. Mọi tiến trình được xét đều không có đặc quyền vượt kiểm tra quyền; các thư mục cha cho phép đi qua; hệ thống tệp cho phép thao tác và không có lớp chính sách khác chặn.

### Ca A — Mục rw- nhưng không ghi được

Tệp có owner UID 1001, nhóm sở hữu GID 2000 và access ACL:

~~~text
user::rw-
user:2001:rw-
group::rw-
mask::r--
other::---
~~~

Tiến trình của minh có UID 2001, GID chính 2000.

Yêu cầu:

1. minh có quyền đọc và ghi hiệu lực nào?
2. Owner UID 1001 có bị mask r-- làm mất w không?
3. Mode cơ bản của tệp là bao nhiêu?
4. Nếu chỉ đổi mask thành rw-, những lớp nào có thể được mở thêm quyền ghi?

### Ca B — Xóa mục có thể làm quyền rộng hơn

Một tệp khác có owner UID 1001, nhóm sở hữu GID 2000:

~~~text
user::rw-
user:2001:r--
group::rw-
mask::rw-
other::---
~~~

minh vẫn có UID 2001 và thuộc GID 2000.

Yêu cầu:

1. Trước khi sửa, minh có ghi được theo ACL này không?
2. Nếu bỏ mục user:2001 và giữ mask rw-, quyền của minh được xét theo lớp nào tiếp theo?
3. Việc bỏ mục này có phải cách thu hồi mọi quyền của minh không?
4. Vì sao không thể lấy quyền ghi của group cộng vào mục named user ngay từ đầu?

### Ca C — Kế thừa và phạm vi thời gian

Một thư mục có access ACL đủ cho các thao tác cần thiết và default ACL:

~~~text
default:user::rwx
default:user:2001:rwx
default:group::---
default:mask::rwx
default:other::---
~~~

Không có setgid hoặc bit đặc biệt khác. Một tệp old.txt đã có trước khi đặt default ACL, mode 600 và không có ACL mở rộng.

Sau khi đặt mẫu, các đối tượng được tạo mới bằng lời gọi thông thường, không có chmod hay khôi phục thuộc tính sau đó:

| Đối tượng | Mode mà ứng dụng yêu cầu |
|---|---:|
| normal.txt | 0666 |
| child | 0777, là thư mục |
| secret.txt | 0600 |

Umask của tiến trình tạo là 077.

Yêu cầu:

1. Mode dự kiến của từng đối tượng mới là bao nhiêu?
2. UID 2001 có x hiệu lực trên normal.txt không?
3. secret.txt có mục named user thì có đồng nghĩa người đó đọc được không?
4. old.txt có tự đổi vì mẫu kế thừa mới không?
5. Sau khi bỏ default ACL ở thư mục cha, child có tự mất default ACL đã nhận không?
6. Nêu thêm một dữ kiện cần kiểm tra trước khi kết luận UID 2001 thực sự mở được normal.txt từ một đường dẫn thực.

## 10. Hướng dẫn tự đối chiếu

Hãy hoàn thành các câu trả lời trước khi đọc phần này.

### 10.1. Ca A

**Câu 1:** Mục UID 2001 là rw- nhưng giao với mask r-- chỉ còn r--. minh không được ghi theo ACL đã cho.

**Câu 2:** Không. Owner được xét bằng user::rw-; mask không giới hạn mục owner. Với các giả định của ca, owner vẫn có w.

**Câu 3:** Mode là 640: owner rw-, lớp group trong mode phản ánh mask r--, other ---.

**Câu 4:** Named user UID 2001 và nhóm sở hữu có mục rw- đều có thể nhận w hiệu lực. Mở mask không chỉ tác động riêng minh.

### 10.2. Ca B

**Câu 1:** Không. UID 2001 khớp named user r--; dù mask cho rw-, mục này không có w.

**Câu 2:** Khi không còn mục named user và không phải owner, danh tính được xét theo các nhóm phù hợp. GID 2000 khớp nhóm sở hữu, mục group::rw- cùng mask rw- cho quyền ghi.

**Câu 3:** Không. Trong chính ca này, bỏ mục lại mở ra đường quyền nhóm cho phép ghi.

**Câu 4:** Named user đã khớp là lớp được xét trước nhóm. Không được lấy các bit từ nhóm để bù quyền thiếu của mục người dùng đã khớp.

### 10.3. Ca C

**Câu 1:** normal.txt dự kiến 660; child dự kiến 770; secret.txt dự kiến 600. Kết quả được khởi tạo từ default ACL rồi giới hạn bởi mode ứng dụng yêu cầu, không bị umask 077 trừ thêm như một lớp độc lập.

**Câu 2:** Không. Mode tạo 0666 không có x; mục named user có thể còn ghi rwx nhưng mask của tệp chỉ cho rw-.

**Câu 3:** Không. Với mode yêu cầu 0600, lớp mask bị giới hạn về ---, nên mục named user không có quyền hiệu lực từ ACL này.

**Câu 4:** Không. Default ACL không áp dụng hồi tố lên old.txt.

**Câu 5:** Không. child giữ default ACL đã kế thừa, trừ khi có thao tác khác sửa trực tiếp nó. Các đối tượng tạo bên trong child còn phải xét mẫu của chính child.

**Câu 6:** Cần kiểm tra UID thực tế, các lớp đường dẫn và quyền x trên thư mục cha, hoặc chính sách/máy chủ nếu là chia sẻ mạng. Có ACL phù hợp trên tệp chưa đủ xác nhận toàn bộ đường truy cập.

### 10.4. Đối chiếu bài lab

Bài làm đạt yêu cầu khi bạn:

- Ghi đúng phạm vi thư mục thử và điều kiện hệ thống tệp.
- Phân biệt quyền trong mục với quyền sau mask.
- Quan sát được mode thay đổi cùng mask, không nhầm các bit group với riêng group::.
- Xem access và default ACL như hai phần riêng.
- Giải thích được tệp mới 0666, thư mục mới 0777 và tệp riêng 0600.
- Không coi bản sao lưu ACL là bản sao lưu nội dung.
- Ghi giới hạn rõ ràng nếu không thực hiện thử truy cập bằng một danh tính thật.

Nếu máy không hỗ trợ ACL POSIX hoặc thiếu công cụ, phần tính toán tình huống vẫn giúp kiểm tra kiến thức. Kết quả đó không được ghi như một lần thay đổi ACL thành công trên máy.

## 11. Các lỗi thường gặp

| Cách hiểu hoặc thao tác | Cách kiểm tra đúng |
|---|---|
| Có tên trong ACL thì chắc chắn truy cập được | Xem mask, lớp được chọn, đường dẫn và danh tính thật |
| rwx ở một dòng nghĩa là luôn có đủ rwx hiệu lực | Tính giao với mask nếu mục chịu mask |
| Mask hạn chế cả owner | Owner và other không chịu mask |
| Nhóm trong ls chính là group:: | Khi có mask, các bit group trong mode phản ánh mask |
| Default ACL cho phép vào thư mục hiện tại | Xem access ACL của thư mục và x trên các thư mục cha |
| Đặt default sẽ sửa cả tệp cũ | Xử lý dữ liệu đã có như phạm vi riêng |
| Umask 077 luôn ép mọi tệp mới thành 600 | Kiểm tra default ACL và mode ứng dụng yêu cầu |
| Bỏ default ở cha sẽ thu hồi mọi quyền con cháu | Kiểm tra ACL đã có trên từng phạm vi cần thu hồi |
| Bỏ named user nghĩa là người đó mất mọi quyền | Xem nhóm và other sau khi không còn mục người dùng |
| setfacl thêm một mục không ảnh hưởng mục cũ | Kiểm tra mask có được tính lại không |
| chmod không liên quan ACL | Xem tương ứng mode và mask |
| Khôi phục ACL sẽ lấy lại nội dung đã mất | ACL backup chỉ chứa metadata quyền liên quan |

## 12. Mẫu ghi chép khi thay đổi ACL

~~~text
Máy, thời điểm và người thực hiện:
Đường dẫn cùng loại hệ thống tệp:
Mục tiêu quyền cụ thể:
UID/GID được xác nhận:
Access ACL trước:
Default ACL trước:
Mask và quyền hiệu lực trước:
Bản sao lưu và phạm vi đường dẫn trong đó:
Thao tác hoặc kết quả xem trước:
Access/default ACL sau:
Mode sau:
Phép kiểm chứng đã thực hiện:
Giới hạn còn lại:
Cách khôi phục đã xác định:
~~~

Chỉ lưu và chia sẻ dữ liệu định danh cần thiết. Khi thay tên nội bộ bằng ký hiệu, giữ nhất quán UID/GID và quan hệ giữa các mục để người đọc vẫn kiểm tra được phép tính quyền hiệu lực và phạm vi kế thừa.
