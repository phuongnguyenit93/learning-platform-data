# Thiết lập quyền bằng chmod theo ký hiệu và hệ bát phân

chmod thay đổi các bit quyền của tệp hoặc thư mục. Trên Ubuntu, bạn có thể mô tả thay đổi bằng ký hiệu như g+w, hoặc đặt một mẫu quyền bằng số bát phân như 640. Hai cách cùng tác động đến mode, nhưng phù hợp với hai kiểu yêu cầu khác nhau: sửa một phần quyền đang có, hoặc đưa quyền về một cấu hình xác định.

Bài học thuộc phần **Phân quyền** trong quản trị Linux. Các ví dụ thực hành dùng đối tượng do chính bạn tạo trong một thư mục riêng. Không cần sudo, không đổi quyền của tệp hệ thống và không áp dụng đệ quy lên thư mục làm việc thật.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Đọc ba lớp owner, group, other và các quyền r, w, x.
- Viết lệnh chmod bằng u/g/o/a kết hợp với +, - và =.
- Chuyển đổi giữa quyền ký hiệu và các chữ số bát phân.
- Chọn x hoặc X theo loại đối tượng và mục đích.
- Kiểm chứng quyền trước/sau bằng ls và stat.
- Nhận biết giới hạn liên quan đến thư mục cha, ACL, bit đặc biệt và hệ thống tệp.

## 1. Đọc quyền trước khi thay đổi

### 1.1. Ba lớp quyền

Một kết quả giản lược của ls -l:

~~~text
-rw-r----- 1 linh duan ... baocao.txt
~~~

Tách phần đầu thành:

~~~text
- | rw- | r-- | ---
    u     g     o
~~~

| Thành phần | Ý nghĩa |
|---|---|
| Ký tự đầu | Loại đối tượng; ở đây là tệp thường |
| u | Người sở hữu tệp, không phải lúc nào cũng là người đang chạy lệnh |
| g | Lớp nhóm của tệp |
| o | Những người không thuộc các trường hợp phía trước theo cơ chế kiểm tra quyền |
| r | Đọc |
| w | Ghi |
| x | Thực thi với tệp; tìm kiếm/đi qua với thư mục |
| - trong bộ ba | Bit tương ứng chưa được bật |

Dòng trên biểu diễn: owner có rw, group có r, other không có quyền trong ba bộ bit cơ bản.

Không đọc dấu gạch đầu tiên của một tệp thường thành một quyền bị thiếu. Nó là ký hiệu loại đối tượng, đứng trước chín vị trí quyền.

### 1.2. Quyền trên tệp và thư mục không có cùng ý nghĩa thao tác

| Quyền | Tệp thường | Thư mục |
|---|---|---|
| r | Đọc nội dung | Đọc danh sách tên trong thư mục |
| w | Ghi nội dung theo các điều kiện truy cập khác | Tạo, xóa hoặc đổi tên mục bên trong khi có điều kiện đi kèm |
| x | Cho phép yêu cầu thực thi trực tiếp | Tìm kiếm/đi qua để truy cập một tên bên trong |

Với thao tác tạo tên mới trong thư mục, thường cần cả w và x trên thư mục. Đọc một tệp còn đòi hỏi đi qua được các thư mục cha. Xóa tệp cũng không đơn giản phụ thuộc vào bit w trên chính tệp; quyền thư mục chứa và các điều kiện khác có vai trò.

Do đó, 640 có thể phù hợp với một tài liệu nhưng thường không phù hợp để làm mode của một thư mục cần đi vào.

### 1.3. Ghi trạng thái bằng ls và stat

~~~bash
ls -ld -- "baocao.txt"
stat -c '%a %A %n' -- "baocao.txt"
~~~

Trong định dạng stat:

- %a hiển thị mode dạng bát phân.
- %A hiển thị dạng ký hiệu.
- %n hiển thị tên đối tượng.

Ví dụ:

~~~text
640 -rw-r----- baocao.txt
~~~

Chụp trạng thái trước khi chạy chmod giúp bạn phân biệt được quyền nào đã thay đổi. Chụp lại sau lệnh xác nhận kết quả thực tế, thay vì chỉ suy từ câu lệnh vừa gõ.

Nếu có liên kết tượng trưng hoặc ACL, cần đọc thêm ngữ cảnh ở các mục sau; một dòng mode chưa phải toàn bộ chính sách quyền.

## 2. Cú pháp chmod bằng ký hiệu

### 2.1. Cấu trúc cơ bản

~~~text
chmod [lớp][toán_tử][quyền] -- đường_dẫn
~~~

Ba thành phần được viết liền nhau. Ví dụ:

~~~bash
chmod g+w -- "baocao.txt"
~~~

Ý định của lệnh là thêm bit w cho lớp group, giữ các bit quyền thông thường khác đang có.

Theo [tài liệu GNU chmod(1)](https://man7.org/linux/man-pages/man1/chmod.1.html), phần lớp có thể là u, g, o, a; toán tử cơ bản là +, - và =. Các mệnh đề có thể ghép bằng dấu phẩy.

### 2.2. Chọn lớp u, g, o hoặc a

| Ký hiệu | Lớp được chọn | Ví dụ về ý định |
|---|---|---|
| u | Owner | Cho người sở hữu chạy một script |
| g | Group | Cho nhóm cùng sửa một tài liệu |
| o | Other | Bỏ quyền đọc của những người còn lại |
| a | Cả u, g và o | Bật một bit cho cả ba lớp khi chính sách yêu cầu |
| ug | Owner và group | Thay đổi hai lớp cùng lúc |
| go | Group và other | Thu hồi quyền ngoài owner |

a không phải một tài khoản tên “all”. u cũng không có nghĩa “người dùng bất kỳ đang đăng nhập”.

Khi viết hướng dẫn cần kết quả ổn định, nên chỉ rõ lớp. Sự khác nhau giữa +x và a+x sẽ được thực hành ở mục về umask.

### 2.3. Ba toán tử

| Toán tử | Tác động lên các quyền được chọn |
|---|---|
| + | Thêm các bit nêu ra |
| - | Bỏ các bit nêu ra |
| = | Đặt các quyền được nêu và bỏ quyền thông thường không được nêu của lớp đích |

Các ví dụ sau là các trường hợp độc lập trên tệp thường, không có bit đặc biệt:

| Mode ban đầu | Lệnh | Mode sau | Điều thay đổi |
|---:|---|---:|---|
| 640 | chmod g+w baocao.txt | 660 | Thêm w cho group |
| 764 | chmod g-w baocao.txt | 744 | Bỏ w của group; các bit khác giữ nguyên |
| 764 | chmod g=r baocao.txt | 744 | Group được đặt về chỉ r |
| 764 | chmod o= baocao.txt | 760 | Xóa cả r, w, x của other |
| 640 | chmod u+x baocao.txt | 740 | Thêm x cho owner |
| 640 | chmod a+r baocao.txt | 644 | Bật r cho mọi lớp |

Một điểm cần chú ý: ví dụ g-w ở mode 764 cho kết quả 744 vì group ban đầu là rw-, không phải rwx. Hãy đọc từng chữ số thay vì suy từ tên toán tử.

Nếu group ban đầu là rwx, g-w sẽ để lại r-x. Vì vậy, g-w và g=r chỉ tình cờ cho cùng kết quả ở một số trạng thái ban đầu.

### 2.4. Ghép nhiều thay đổi bằng dấu phẩy

~~~bash
chmod u=rw,g=r,o= -- "baocao.txt"
~~~

Với tệp thường không có bit đặc biệt, lệnh đặt chín bit cơ bản thành rw-r-----, tương ứng 640.

Ví dụ sửa có chọn lọc:

~~~bash
chmod u+x,go-w -- "kiem-tra.sh"
~~~

Lệnh thêm x cho owner và bỏ w của group cùng other. Nó không đặt toàn bộ tệp thành 755; các bit đọc hoặc thực thi khác được giữ theo trạng thái trước đó.

Có thể chọn nhiều lớp trong cùng mệnh đề:

~~~bash
chmod ug+rw,o-rwx -- "dulieu.txt"
~~~

Đọc thành hai hành động: thêm r và w cho owner cùng group; bỏ r, w, x của other. Nếu owner hoặc group đã có x, lệnh này không xóa x của họ.

### 2.5. Sao chép các bit quyền giữa các lớp

Một dạng ký hiệu khác là:

~~~bash
chmod g=u -- "dulieu.txt"
~~~

Trong phạm vi quyền cơ bản, group nhận mẫu r/w/x đang có của owner. Chẳng hạn, tệp 640 trở thành 660; tệp 750 trở thành 770.

Cách này diễn đạt quan hệ “group có cùng các quyền cơ bản như owner”. Nếu yêu cầu là một mode cố định, hãy viết rõ g=rw hoặc dùng bát phân để người đọc không phải tra trạng thái trước đó.

Không nhầm sao chép quyền với đổi chủ sở hữu hoặc nhóm sở hữu. chmod không thay UID/GID của đối tượng.

## 3. Cú pháp chmod bằng bát phân

### 3.1. Một chữ số cho mỗi bộ ba quyền

Mỗi bit trong một lớp có trọng số:

| Bit | Giá trị |
|---|---:|
| r | 4 |
| w | 2 |
| x | 1 |

Cộng các giá trị của bit được bật:

| Chữ số | Quyền | Phép cộng |
|---:|---|---|
| 0 | --- | Không có bit |
| 1 | --x | 1 |
| 2 | -w- | 2 |
| 3 | -wx | 2 + 1 |
| 4 | r-- | 4 |
| 5 | r-x | 4 + 1 |
| 6 | rw- | 4 + 2 |
| 7 | rwx | 4 + 2 + 1 |

Mode 640 được đọc theo vị trí:

~~~text
6     4     0
u     g     o
rw-   r--   ---
~~~

Không cộng 6 + 4 + 0 để ra một “tổng quyền”. Mỗi chữ số mô tả một lớp khác nhau.

chmod hiểu đối số mode số theo hệ bát phân. Với dạng cơ bản, 640 và 0640 biểu diễn cùng chín bit; không cần thêm số 0 chỉ để yêu cầu chmod hiểu là bát phân. Chỉ dùng chữ số từ 0 đến 7.

### 3.2. Các ví dụ thường gặp và phạm vi dùng

| Mode | Dạng r/w/x | Ý định thường gặp |
|---:|---|---|
| 600 | rw------- | Tệp riêng, owner đọc và ghi |
| 640 | rw-r----- | Tệp owner sửa, group đọc |
| 644 | rw-r--r-- | Tệp có thể được đọc rộng hơn |
| 660 | rw-rw---- | Tệp owner và group cùng sửa |
| 700 | rwx------ | Thư mục riêng hoặc chương trình chỉ owner chạy |
| 750 | rwxr-x--- | Thư mục/chương trình cho owner và group |
| 755 | rwxr-xr-x | Cho phép đọc/thực thi hoặc đi qua rộng hơn |
| 770 | rwxrwx--- | Thư mục dùng chung cho owner và group |

Đây là các mẫu để phân tích, không phải quy định áp cho mọi tệp. Ví dụ, 644 không phù hợp với tệp chứa thông tin chỉ owner được đọc. 755 cũng không biến nội dung bất kỳ thành một chương trình hợp lệ.

### 3.3. Đặt một mode cố định

~~~bash
chmod 640 -- "baocao.txt"
chmod 750 -- "thu-muc-du-an"
~~~

Ở ví dụ cơ bản không có ACL mở rộng hoặc bit đặc biệt cần giữ, lệnh đầu đưa tệp về rw-r-----; lệnh sau đưa thư mục về rwxr-x---.

Đặt bát phân có thể thay nhiều bit cùng lúc. Nếu tệp ban đầu là 660, chmod 640 bỏ quyền ghi của group; nếu ban đầu là 600, cùng lệnh ấy lại thêm quyền đọc của group.

Trước khi dùng số cố định, hãy hỏi: “Tôi muốn đặt lại toàn bộ chín bit, hay chỉ muốn thêm/bỏ một bit?”. Với yêu cầu chỉ thêm quyền chạy cho owner, u+x thường thể hiện ý định rõ hơn việc chọn một số làm thay đổi cả group và other.

## 4. Chọn ký hiệu hay bát phân

| Yêu cầu | Cách viết phù hợp | Lý do |
|---|---|---|
| Chỉ thêm w cho group | chmod g+w | Giữ phần quyền còn lại |
| Chỉ bỏ mọi quyền của other | chmod o= | Không phải tính lại owner và group |
| Đặt tệp về owner rw, group r, other không có | chmod 640 hoặc u=rw,g=r,o= | Mô tả cấu hình đầy đủ |
| Cho owner quyền chạy mà giữ quyền đọc/ghi hiện tại | chmod u+x | Không vô tình đặt lại các lớp khác |
| Giữ cấu trúc quyền chạy có điều kiện trong cây hỗn hợp | Cân nhắc X và kiểm tra phạm vi | Tệp dữ liệu và thư mục có nhu cầu khác nhau |

Cùng một yêu cầu có thể có nhiều lệnh đúng. Tiêu chí là câu lệnh phải thể hiện rõ quyền được giữ, được thêm và được bỏ trong ngữ cảnh đã biết.

## 5. Phân biệt x và X

### 5.1. x thêm quyền thực thi hoặc đi qua trực tiếp

~~~bash
chmod u+x -- "kiem-tra.sh"
~~~

Lệnh bật x của owner trên đối tượng được chỉ định. chmod không kiểm tra nội dung có phải script đúng cú pháp hay không.

Một script còn cần trình thông dịch phù hợp, đường dẫn truy cập được và điều kiện thực thi của hệ thống tệp. Nếu chạy trực tiếp vẫn lỗi, không lập tức thêm quyền cho group và other.

### 5.2. X là thực thi/đi qua có điều kiện

Với X viết hoa, thao tác quyền thực thi/đi qua chỉ áp dụng khi đối tượng là thư mục hoặc đã có ít nhất một bit thực thi được bật. Quy tắc này được trình bày trong [GNU Coreutils, phần quyền tệp](https://www.gnu.org/software/coreutils/manual/coreutils.pdf#page=258).

Các ví dụ sau độc lập, chỉ xét chín bit quyền cơ bản:

| Đối tượng | Mode ban đầu | Lệnh | Mode sau |
|---|---:|---|---:|
| Tệp dữ liệu | 640 | chmod u+X tep.txt | 640 |
| Tệp đã có owner x | 740 | chmod g+X chuongtrinh | 750 |
| Thư mục | 640 | chmod u+X thumuc | 740 |
| Tệp dữ liệu | 640 | chmod a+x tep.txt | 751 |

Hai hàng cuối cho thấy x và X không tương đương. X có ích khi muốn bổ sung khả năng đi qua thư mục mà không tự biến mọi tệp dữ liệu chưa có x thành tệp thực thi.

X cũng không biết tệp nào “nên là chương trình”. Một tệp dữ liệu đã bị bật x từ trước có thể thỏa điều kiện X. Cần kiểm kê trạng thái trước nếu chính sách yêu cầu phân biệt dữ liệu với chương trình.

Các mệnh đề được xử lý theo trình tự. Đừng bỏ mọi x rồi mong một mệnh đề +X ở sau khôi phục được lịch sử quyền thực thi của tệp; dữ kiện x trước đó có thể đã bị xóa.

## 6. Khi bỏ phần lớp, umask có thể ảnh hưởng kết quả

### 6.1. +x không luôn giống a+x

Xem umask hiện tại:

~~~bash
umask
~~~

Nếu bỏ phần u/g/o/a trong một mode ký hiệu, các bit được umask che sẽ không bị tác động. Khi chỉ rõ lớp, chẳng hạn a+x, quy tắc lọc theo umask đó không áp dụng. Xem [GNU Coreutils, Umask and Protection](https://www.gnu.org/software/coreutils/manual/coreutils.pdf#page=259).

Ví dụ giả định trên tệp thường ban đầu là 640:

| Umask trong tiến trình chạy chmod | Mode ký hiệu | Kết quả |
|---:|---|---:|
| 027 | +x | 750 |
| 027 | a+x | 751 |
| 077 | +x | 740 |
| 077 | u+x | 740 |

Với umask 027, bit x của owner và group không bị che, nhưng x của other bị che. Vì thế +x không bật x cho other. a+x thì chỉ rõ cả ba lớp nên bật thêm x cho cả other.

Điều này giải thích vì sao một lệnh chmod +x có thể cho kết quả khác giữa hai phiên có umask khác nhau.

### 6.2. Đặt bát phân không phải tính mode tạo mới

chmod 640 đặt mode số được yêu cầu; không lấy 640 trừ tiếp theo umask như cách bạn có thể đang suy về tạo tệp mới.

Đừng đồng nhất:

- Quyền ban đầu khi ứng dụng tạo một đối tượng.
- Thay đổi mode của đối tượng đã tồn tại bằng chmod.

Với bài tập cần kết quả rõ ràng, sử dụng lớp tường minh hoặc mode số. Nếu muốn minh họa umask, đặt thay đổi umask trong shell con để không vô tình đổi môi trường shell đang dùng.

## 7. Chọn đúng đối tượng và kiểm chứng thao tác

### 7.1. Dùng dấu nháy và dấu kết thúc tùy chọn

~~~bash
chmod 640 -- "bao cao thang.txt"
~~~

Dấu nháy giữ tên chứa khoảng trắng thành một đối số. -- kết thúc phần tùy chọn trước danh sách đối tượng.

Với một tên bắt đầu bằng dấu gạch ngang, có thể dùng:

~~~bash
chmod 600 -- "-ghi-chu.txt"
~~~

Không bỏ dấu nháy quanh biến đường dẫn:

~~~bash
chmod u+x -- "$script_path"
~~~

Biến phải được đặt tới một đường dẫn đã xác nhận. Dấu nháy ngăn tách từ, nhưng không bảo đảm biến đang trỏ đúng đối tượng.

### 7.2. Ai được đổi mode?

Thông thường, người sở hữu hoặc tiến trình có đặc quyền thích hợp mới đổi được mode. Có quyền ghi nội dung không tự đồng nghĩa được chmod. Điều kiện của lời gọi hệ thống được mô tả trong [chmod(2)](https://man7.org/linux/man-pages/man2/chmod.2.html).

Ví dụ, owner có thể bỏ quyền ghi của chính mình trên tệp rồi đặt lại quyền ghi, vì quyền đổi mode không được quyết định chỉ bằng bit w của tệp.

Khi nhận lỗi Operation not permitted, hãy kiểm tra chủ sở hữu, danh tính hiện tại và hệ thống tệp. Không thêm sudo một cách máy móc. Với bài thực hành do bạn tự tạo trên hệ thống tệp hỗ trợ quyền Linux, quyền quản trị không cần thiết.

### 7.3. Quan sát trước và sau

~~~bash
stat -c '%a %A %n' -- "baocao.txt"
chmod -v g+w -- "baocao.txt"
stat -c '%a %A %n' -- "baocao.txt"
~~~

-v cho biết đối tượng được xử lý; stat cho mode cuối cùng có thể đối chiếu. Đầu ra chi tiết có thể thay đổi theo phiên bản hoặc ngôn ngữ hệ thống, nên hãy tập trung vào đối tượng, lỗi và con số mode.

Nếu cần lưu mã thoát trong shell tương tác, đọc ngay sau lệnh:

~~~bash
chmod g+w -- "baocao.txt"
chmod_rc=$?
printf 'Ma thoat chmod: %s\n' "$chmod_rc"
~~~

Một lệnh tác động nhiều đối tượng có thể đã thay đổi một số tệp trước khi gặp lỗi ở tệp khác. Mã lỗi không có nghĩa tự động khôi phục toàn bộ thao tác.

Không dùng tùy chọn che lỗi trong lúc học hoặc chẩn đoán; thông báo lỗi giúp xác định phạm vi chưa được xử lý.

### 7.4. Sao chép mode từ đối tượng mẫu

Khi có một đối tượng mẫu đã được xác minh:

~~~bash
chmod --reference="mau.txt" -- "dich.txt"
~~~

Đây là sao chép mode, không phải sao chép nội dung, UID/GID hoặc toàn bộ chính sách ACL của đối tượng mẫu. Nếu đối tượng mẫu có bit đặc biệt, cần nhận biết điều đó trước khi áp dụng.

Với một thay đổi nhỏ, viết g+w thường dễ kiểm tra ý định hơn việc dựa vào một tệp mẫu chưa rõ trạng thái.

## 8. Thận trọng với đệ quy và cây có cả tệp lẫn thư mục

### 8.1. Một mode không phù hợp với mọi loại đối tượng

-R yêu cầu chmod xử lý đệ quy. Ví dụ, đặt 644 cho toàn bộ một cây có thể làm các thư mục thiếu x. Đặt 755 cho cả cây lại thêm x cho nhiều tệp dữ liệu.

Trước khi đệ quy, cần biết:

- Đường dẫn gốc đã đúng chưa?
- Cây có chương trình, dữ liệu và thư mục với nhu cầu khác nhau không?
- Có liên kết tượng trưng hoặc mount khác trong phạm vi không?
- Có quyền hoặc bit đặc biệt cần giữ không?
- Có thể giới hạn thay đổi theo loại đối tượng không?

Đây là các câu hỏi để xác định phạm vi thao tác, không phải lý do phải dùng đệ quy cho mọi lần sửa quyền.

### 8.2. Hai cách tiếp cận trong cây thực hành riêng

Nếu mục tiêu là bổ sung quyền của owner mà vẫn phân biệt đối tượng cần x, có thể dùng X. Chỉ trên cây riêng đã kiểm kê, một ví dụ là:

~~~bash
chmod -R u+rwX,go-rwx -- "$lab_dir/tree"
~~~

Lệnh này phục vụ một chính sách riêng: owner có thể đọc/ghi, có x theo điều kiện X; group và other bị bỏ quyền. Nó không phải cấu hình chung cho thư mục cộng tác.

Nếu cây đã xác định chỉ chứa thư mục và tệp dữ liệu, không có chương trình cần x, có thể tách theo loại:

~~~bash
find -P "$lab_dir/tree" -type d -exec chmod 750 -- {} +
find -P "$lab_dir/tree" -type f -exec chmod 640 -- {} +
~~~

Các lệnh này đặt mode cố định và sẽ bỏ x trên các tệp thường được chọn. Không áp dụng cho cây chứa chương trình cần chạy mà chưa phân loại.

Trong ví dụ, find -P không đi theo liên kết tượng trưng; nó không tạo một ảnh chụp bất biến của cây. Các ví dụ chỉ dùng cây riêng, không bị tiến trình khác sửa đổi trong lúc làm bài.

### 8.3. Liên kết tượng trưng cần được xem riêng

Trên Linux, mode hiển thị trên một liên kết tượng trưng không phải cách thông thường để kiểm soát quyền của tệp đích. Truyền đường dẫn liên kết cho chmod có thể làm thay đổi đối tượng mà liên kết trỏ tới, tùy cách gọi và phiên bản.

Vì vậy, hãy xác định đối tượng đích trước. Đừng dựa vào một mode rwxrwxrwx của liên kết để kết luận tệp đích cho phép mọi người truy cập.

Đọc trợ giúp của đúng chmod được cài nếu thao tác có liên quan đến liên kết hoặc đệ quy. Bài thực hành chính dưới đây không tạo liên kết để tránh trộn hai khái niệm.

## 9. Bit đặc biệt và ACL ảnh hưởng cách đọc mode

### 9.1. Nhận biết chữ số thứ tư

Ngoài chín bit r/w/x, mode có thể có các bit đặc biệt:

| Giá trị ở vị trí đặc biệt | Tên thường dùng |
|---:|---|
| 4 | setuid |
| 2 | setgid |
| 1 | sticky |

Ví dụ, 2770 có setgid cùng các quyền cơ bản 770. Chữ s/S hoặc t/T trong chuỗi quyền cũng là dấu hiệu cần đọc thêm; chữ hoa cho biết bit x tương ứng không được bật.

Bài này không dùng việc bật setuid trên chương trình để thực hành. Khi gặp mode đặc biệt, phải giữ ngữ cảnh của nó thay vì tự xóa bằng một mẫu số quen tay.

### 9.2. Ngoại lệ quan trọng của GNU chmod trên thư mục

GNU chmod có quy tắc giữ các bit setuid/setgid của thư mục khi chúng không được yêu cầu thay đổi rõ ràng. Do đó, với một thư mục đang là 2770, chmod 750 có thể đưa phần r/w/x về 750 nhưng vẫn giữ setgid, kết quả 2750. Quy tắc được nêu trong [chmod(1), phần setuid và setgid](https://man7.org/linux/man-pages/man1/chmod.1.html).

Nếu mục tiêu đã được xác nhận là bỏ setgid, có thể diễn đạt rõ bằng g-s. Đừng cho rằng viết 0750 thay cho 750 luôn giải quyết được trường hợp này. Dạng numeric có thêm số 0 theo quy tắc GNU, chẳng hạn 00750, có thể dùng để yêu cầu xóa rõ các bit đó; luôn kiểm tra lại mode.

Vì có ngoại lệ này, câu “mode số luôn đặt lại mọi bit ở mọi đối tượng” là quá rộng. Trong các bảng chuyển đổi cơ bản của bài, đối tượng đã được giả định không có bit đặc biệt.

### 9.3. chmod và ACL POSIX

Nếu tệp có ACL mở rộng, các bit group trong mode có thể tương ứng với ACL mask. Đổi quyền group bằng chmod có thể làm thay đổi mask và quyền hiệu lực của các mục ACL được mask giới hạn. Xem [acl(5)](https://man7.org/linux/man-pages/man5/acl.5.html).

Ví dụ tự dựng: một mục người dùng được chỉ định có rw-, nhưng mask đang r--. Khi mask tăng thành rw-, quyền ghi của mục ấy có thể bắt đầu có hiệu lực, dù bạn đang nghĩ mình chỉ đổi một bộ ba group.

Khi gặp dấu hiệu ACL, xem thêm nếu công cụ có sẵn:

~~~bash
getfacl -- "baocao.txt"
~~~

Không giả định chmod 640 xóa mọi mục ACL bổ sung. Mode đúng dự kiến vẫn cần được diễn giải trong chính sách ACL thực tế.

### 9.4. Mode không phải lớp kiểm tra duy nhất

Ngay cả khi chmod thành công, thao tác đọc/ghi/chạy còn có thể chịu ảnh hưởng của:

- Quyền các thư mục cha.
- Hệ thống tệp chỉ đọc hoặc cấm thực thi.
- Chính sách bảo vệ của hệ thống hay của ứng dụng.
- Cơ chế quyền của máy chủ khi đường dẫn là chia sẻ mạng.

Một mount FAT hoặc SMB cũng có thể trình bày hay xử lý mode khác hệ thống tệp Linux cục bộ. Nếu mode không thay đổi hoặc thay đổi mà không giải thích được hành vi, xác định loại hệ thống tệp trước khi lặp lại chmod.

## 10. Thực hành trong một thư mục riêng

### 10.1. Điều kiện

Thực hành trong Bash trên Ubuntu, bằng tài khoản thông thường. Môi trường minh họa là hệ thống tệp cục bộ hỗ trợ quyền Linux, không có ACL mở rộng hoặc bit đặc biệt ảnh hưởng các đối tượng thử.

Các mode dự kiến dưới đây dùng để đối chiếu trong điều kiện đó. Nếu kết quả khác, ghi lại và xác định nguồn khác biệt; không thử trên tệp hệ thống để tìm một đầu ra giống mẫu.

Giữ nguyên biến lab_dir trong cùng phiên shell. Mọi đường dẫn cần thay đổi ở bài này đều nằm dưới thư mục do mktemp tạo.

### 10.2. Tạo dữ liệu thử

~~~bash
if lab_dir=$(mktemp -d /tmp/chmod-lab.XXXXXX); then
    printf 'Thu muc thuc hanh: %s\n' "$lab_dir"
else
    printf 'Khong tao duoc thu muc; dung bai thuc hanh tai day.\n' >&2
fi
~~~

Chỉ tiếp tục khi mktemp thành công và đã in ra đường dẫn thực tế dưới /tmp/chmod-lab. Thư mục này do bạn vừa tạo; không thay biến bằng một thư mục đang chứa công việc khác.

~~~bash
mkdir -- "$lab_dir/sub"
printf '%s\n' 'Du lieu thu chmod' > "$lab_dir/note.txt"
printf '%s\n' '#!/bin/sh' 'printf "%s\n" "chmod lab"' > "$lab_dir/check.sh"
printf '%s\n' 'Du lieu thu umask' > "$lab_dir/umask-demo.txt"

chmod 600 -- "$lab_dir/note.txt" "$lab_dir/check.sh" "$lab_dir/umask-demo.txt"
chmod 700 -- "$lab_dir/sub"

stat -c '%a %A %n' -- "$lab_dir" "$lab_dir/sub" \
  "$lab_dir/note.txt" "$lab_dir/check.sh" "$lab_dir/umask-demo.txt"
~~~

Nếu một lệnh tạo dữ liệu báo lỗi, dừng và đọc lỗi trước khi chạy phần tiếp theo. Không dùng sudo để vượt qua vấn đề của thư mục thực hành riêng.

Thư mục gốc do mktemp tạo thường giới hạn truy cập cho owner. Vì vậy, việc bật quyền group/other trên một tệp con trong bài chỉ minh họa mode của tệp; nó chưa chứng minh người khác đi qua được thư mục gốc.

### 10.3. Quan sát +, - và =

Bắt đầu với note.txt ở mode 600. Chạy từng cặp lệnh và ghi kết quả trước khi sang cặp tiếp:

~~~bash
chmod g+r -- "$lab_dir/note.txt"
stat -c '%a %A %n' -- "$lab_dir/note.txt"

chmod g+w -- "$lab_dir/note.txt"
stat -c '%a %A %n' -- "$lab_dir/note.txt"

chmod g-w -- "$lab_dir/note.txt"
stat -c '%a %A %n' -- "$lab_dir/note.txt"

chmod u=rw,g=r,o= -- "$lab_dir/note.txt"
stat -c '%a %A %n' -- "$lab_dir/note.txt"
~~~

Dự kiến:

| Bước | Mode |
|---|---:|
| Ban đầu | 600 |
| Sau g+r | 640 |
| Sau g+w | 660 |
| Sau g-w | 640 |
| Sau u=rw,g=r,o= | 640 |

Bước cuối không đổi con số vì trạng thái đã phù hợp. Nó vẫn thể hiện một yêu cầu đặt quyền rõ ràng.

Tự thử giải thích trước khi chạy một biến thể: nếu thay g-w bằng g=, group sẽ còn những quyền gì?

### 10.4. Đặt mode bằng số

~~~bash
chmod 644 -- "$lab_dir/note.txt"
stat -c '%a %A %n' -- "$lab_dir/note.txt"

chmod 600 -- "$lab_dir/note.txt"
stat -c '%a %A %n' -- "$lab_dir/note.txt"
~~~

Hãy chỉ ra các bit được thêm khi chuyển 640 thành 644 và các bit bị bỏ khi chuyển 644 thành 600.

Không giải thích 600 là “chỉ một người trên máy có thể đọc trong mọi hoàn cảnh”. Đây là mode cho owner; đặc quyền, ACL và các lớp khác vẫn cần được xét khi đưa ra kết luận truy cập thực tế.

### 10.5. So sánh X trên tệp và thư mục

Thư mục sub đang rỗng nên có thể tạm bỏ x của owner mà không làm gián đoạn dữ liệu bên trong:

~~~bash
chmod 600 -- "$lab_dir/sub"
chmod u+X -- "$lab_dir/note.txt" "$lab_dir/sub"
stat -c '%a %A %n' -- "$lab_dir/note.txt" "$lab_dir/sub"
~~~

Dự kiến note.txt vẫn là 600, còn sub trở lại 700. Cùng một mode u+X nhưng điều kiện loại đối tượng làm kết quả khác nhau.

Tiếp tục trên script:

~~~bash
chmod u+x -- "$lab_dir/check.sh"
chmod g+X -- "$lab_dir/check.sh"
stat -c '%a %A %n' -- "$lab_dir/check.sh"
~~~

Dự kiến check.sh là 710. Owner có rwx; group chỉ được thêm x, không được tự thêm r. Điều đó cũng cho thấy X không có nghĩa “thêm quyền đọc và chạy”.

Bài chỉ cần kiểm chứng bit bằng stat. Nếu muốn thử thực thi, phải xét thêm trình thông dịch, quyền đọc và tùy chọn mount; không coi mọi lỗi chạy chương trình là lỗi chmod.

### 10.6. Quan sát ảnh hưởng của umask trong shell con

~~~bash
chmod 640 -- "$lab_dir/umask-demo.txt"
(
    umask 027
    chmod +x -- "$lab_dir/umask-demo.txt"
)
stat -c '%a %A %n' -- "$lab_dir/umask-demo.txt"
~~~

Dự kiến mode là 750.

Đặt lại cùng điểm bắt đầu rồi chỉ rõ lớp:

~~~bash
chmod 640 -- "$lab_dir/umask-demo.txt"
(
    umask 027
    chmod a+x -- "$lab_dir/umask-demo.txt"
)
stat -c '%a %A %n' -- "$lab_dir/umask-demo.txt"

chmod 600 -- "$lab_dir/umask-demo.txt"
~~~

Dự kiến lần kiểm tra thứ hai là 751. Lệnh cuối đưa tệp thử về 600 sau khi đã quan sát.

Ngoặc tròn tạo shell con cho phần đổi umask, nên umask của shell bên ngoài không bị đổi bởi hai khối này.

### 10.7. Thử đối tượng mẫu

Ở thời điểm này note.txt là 600. Sao chép mode của nó sang check.sh:

~~~bash
chmod --reference="$lab_dir/note.txt" -- "$lab_dir/check.sh"
stat -c '%a %A %n' -- "$lab_dir/note.txt" "$lab_dir/check.sh"
~~~

Trong điều kiện bài thử, cả hai là 600. Script mất các bit x vừa được thêm vì bạn đã yêu cầu lấy mode của tệp mẫu.

Nội dung hai tệp không đổi thành giống nhau. Đây là khác biệt giữa sao chép mode và sao chép nội dung.

### 10.8. Ghi kết quả và dọn dữ liệu nếu không cần giữ

Ghi một bảng ngắn:

| Đối tượng | Mode trước | Lệnh đã dùng | Mode sau | Giải thích |
|---|---:|---|---:|---|
| note.txt | Điền theo bước | Điền lệnh | Điền từ stat | Bit nào thay đổi? |
| sub | Điền theo bước | Điền lệnh | Điền từ stat | Vì sao X có hiệu lực? |
| check.sh | Điền theo bước | Điền lệnh | Điền từ stat | Vì sao --reference bỏ x? |

Bạn có thể giữ thư mục để người hướng dẫn xem. Nếu muốn dọn, trước hết kiểm tra biến vẫn là đúng thư mục vừa tạo:

~~~bash
printf 'Doi tuong sap don: %s\n' "$lab_dir"
ls -ld -- "$lab_dir"
ls -la -- "$lab_dir"
~~~

Chỉ khi đường dẫn và nội dung đúng với bài thử, xóa các tệp đã biết rồi dùng rmdir cho thư mục rỗng:

~~~bash
rm -- "$lab_dir/note.txt" "$lab_dir/check.sh" "$lab_dir/umask-demo.txt"
rmdir -- "$lab_dir/sub"
rmdir -- "$lab_dir"
~~~

Không cần xóa đệ quy. Nếu rmdir báo còn nội dung, kiểm tra lại thay vì dùng một lệnh mạnh hơn để xóa những đối tượng chưa xác định.

## 11. Bài tập tự luyện

Các câu tính mode dưới đây độc lập, không phải một chuỗi thay đổi liên tiếp. Giả định tệp thường không có ACL mở rộng hoặc bit đặc biệt, trừ khi câu hỏi nêu khác.

### Bài 1 — Chuyển đổi biểu diễn

Đổi sang bát phân:

1. rw-r-----
2. rwxr-x---
3. rw-rw----
4. rwx------
5. r--r-----

Đổi 751 sang ba bộ quyền u/g/o.

### Bài 2 — Phân biệt thêm với đặt

Một tệp có mode 754. Tính mode sau từng lệnh độc lập:

1. chmod g+w
2. chmod g=w
3. chmod o-r
4. chmod u=rw,g=r,o=

Với câu 1 và 2, giải thích vì sao toán tử khác nhau dẫn đến kết quả khác nhau.

### Bài 3 — Chỉ thay đổi một bit

Tệp đang có mode 660. Yêu cầu là chỉ thêm quyền thực thi cho owner, giữ nguyên group và other.

1. Viết một mode ký hiệu phù hợp.
2. Tính mode sau.
3. Vì sao chmod 755 không đáp ứng yêu cầu giữ nguyên phần còn lại?

### Bài 4 — Tệp và thư mục

Một tệp dữ liệu và một thư mục cùng có mode 640. Nếu áp dụng u+X riêng cho từng đối tượng, mode sau là bao nhiêu?

Sau đó, cần cho group đi qua và đọc danh sách tên của thư mục, giữ nguyên quyền owner và other. Viết một lệnh ký hiệu phù hợp.

### Bài 5 — Umask

Một tệp thường có mode 640. Trong tiến trình có umask 027:

1. +x cho mode nào?
2. a+x cho mode nào?
3. chmod 640 có bị umask biến thành 600 không?

### Bài 6 — ACL

Một tệp có mục ACL người dùng được chỉ định là rw-, nhưng quyền hiệu lực hiện chỉ r-- do mask.

Trước khi dùng chmod g+w để “chỉ thêm ghi cho group”, cần kiểm tra điều gì? Vì sao cách diễn đạt ấy có thể bỏ sót tác động?

### Bài 7 — Phân loại trước khi đệ quy

Một cây thực hành riêng đã được xác nhận chỉ có thư mục và tệp dữ liệu, không có liên kết, chương trình hoặc bit đặc biệt cần giữ. Chính sách mong muốn là thư mục 750 và tệp 640.

Viết hai lệnh dựa trên find để chọn theo loại. Giải thích vì sao đặt 640 bằng một lệnh đệ quy cho cả cây không phù hợp.

### Bài 8 — Xử lý lỗi

Bạn có thể sửa nội dung một tệp qua quyền nhóm nhưng chmod báo Operation not permitted.

1. Có mâu thuẫn không?
2. Cần kiểm tra những dữ kiện nào trước?
3. Có nên mặc định chạy lại bằng sudo không?

## 12. Hướng dẫn tự đối chiếu

Hãy hoàn thành các câu trả lời trước khi đọc phần này.

### Bài 1

| Dạng ký hiệu | Bát phân |
|---|---:|
| rw-r----- | 640 |
| rwxr-x--- | 750 |
| rw-rw---- | 660 |
| rwx------ | 700 |
| r--r----- | 440 |

751 tương ứng owner rwx, group r-x, other --x. Chữ số 1 ở other chỉ biểu diễn x, không có r.

### Bài 2

Tệp bắt đầu từ 754 trong từng câu:

| Lệnh | Mode sau | Giải thích |
|---|---:|---|
| g+w | 774 | Group từ r-x thành rwx |
| g=w | 724 | Group chỉ còn -w- |
| o-r | 750 | Other từ r-- thành --- |
| u=rw,g=r,o= | 640 | Đặt lại cả ba lớp quyền cơ bản |

+ giữ các bit không được nêu; = đặt lớp đích về mẫu được nêu. Hai toán tử không thể dùng thay nhau chỉ vì cùng có chữ w.

### Bài 3

Mode ký hiệu là u+x. Từ 660, kết quả là 760.

755 đồng thời làm group từ rw- thành r-x và other từ --- thành r-x. Nó thay nhiều bit ngoài yêu cầu, dù cũng bật x cho owner.

### Bài 4

- Tệp 640 không có bit x nào, nên u+X giữ nguyên 640.
- Thư mục 640 thỏa điều kiện X, nên owner được thêm x, kết quả 740.

Sau bước đó, có thể dùng g=rx trên thư mục để đặt group thành r-x, kết quả 750. Cũng có thể dùng g+rx trong trạng thái đã biết, nhưng = thể hiện rõ mẫu quyền mong muốn cho group.

### Bài 5

+x cho 750; a+x cho 751. Khác biệt nằm ở bit x của other bị umask 027 che khi bỏ phần lớp.

chmod 640 không bị umask trừ tiếp thành 600. Nó đang thay mode của đối tượng đã có bằng một đối số số.

### Bài 6

Cần xem ACL đầy đủ và mask, cùng các mục đang bị mask giới hạn. Việc thay các bit group bằng chmod có thể thay mask và làm quyền ghi của mục người dùng được chỉ định có hiệu lực.

Không thể chỉ xem tên group trong ls rồi kết luận phạm vi tác động chỉ có những thành viên của nhóm sở hữu.

### Bài 7

Trong đúng cây riêng và các giả định của đề:

~~~bash
find -P "$lab_dir/tree" -type d -exec chmod 750 -- {} +
find -P "$lab_dir/tree" -type f -exec chmod 640 -- {} +
~~~

Đặt 640 cho cả cây sẽ làm các thư mục thiếu x, cản trở đi qua. Đặt hai mode theo loại đối tượng thể hiện đúng chính sách đã cho.

Hai lệnh không phù hợp để áp nguyên vào một cây thực có chương trình cần chạy hoặc ACL cần giữ.

### Bài 8

Không mâu thuẫn. Quyền ghi nội dung và quyền đổi mode là hai điều kiện khác nhau.

Kiểm tra danh tính hiện tại, UID sở hữu tệp, đường dẫn thực và loại hệ thống tệp; đọc nguyên thông báo lỗi. Nếu có yếu tố đặc biệt như mount chỉ đọc hoặc chính sách máy chủ, cần xác minh thêm.

Không mặc định dùng sudo. Bước tiếp theo phải dựa trên quyền quản trị đã có và mục tiêu thay đổi đã xác định, đặc biệt khi tệp thuộc người khác.

## 13. Các lỗi thường gặp khi dùng chmod

| Cách làm hoặc cách hiểu | Vấn đề cần sửa |
|---|---|
| Dùng 777 cho mọi lỗi truy cập | Mở nhiều bit không cần thiết và chưa xác định lớp gây lỗi |
| Nghĩ u là tài khoản đang gõ lệnh | u là lớp owner của đối tượng |
| Dùng g=w khi chỉ muốn thêm w | = có thể bỏ r và x đang có |
| Nghĩ +x luôn như a+x | Khi bỏ lớp, umask có thể lọc bit được tác động |
| Dùng 644 cho cả thư mục và tệp | Thư mục cần x cho thao tác đi qua |
| Dùng X để tự nhận diện mọi script | X chỉ xét loại đối tượng và bit thực thi hiện có |
| Nghĩ 750 luôn xóa setgid trên thư mục GNU | Phải xét quy tắc giữ bit đặc biệt và kiểm tra mode sau |
| Nghĩ chmod đổi luôn chủ sở hữu | UID/GID thuộc thao tác quản lý sở hữu khác |
| Chỉ xem mode mà bỏ ACL và thư mục cha | Chưa đủ dữ kiện kết luận truy cập thực tế |
| Thấy một lỗi rồi coi mọi đối tượng chưa bị đổi | Thao tác nhiều đối tượng có thể đã hoàn tất một phần |

Một thay đổi có thể kiểm tra được cần có đường dẫn đúng, mode trước, câu lệnh thể hiện đúng ý định và mode sau. Với hệ thống thực, bổ sung ngữ cảnh ACL, bit đặc biệt và nơi kiểm tra quyền trước khi mở rộng phạm vi thay đổi.
