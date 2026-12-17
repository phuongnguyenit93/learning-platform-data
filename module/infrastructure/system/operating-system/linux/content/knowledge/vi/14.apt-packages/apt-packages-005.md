# Liệt kê tệp trong gói và xác định gói sở hữu một tệp

Khi gặp một chương trình trong `/usr/bin`, một tệp cấu hình trong `/etc` hoặc một thư viện, bạn thường cần trả lời hai câu hỏi ngược nhau: “Gói này cung cấp những đường dẫn nào?” và “Đường dẫn này được gói nào quản lý?”. Trả lời đúng giúp tìm tài liệu, xác định phạm vi ảnh hưởng và gửi thông tin chẩn đoán chính xác.

Trong hệ quản lý gói Ubuntu, APT phụ trách tìm và giải quyết quan hệ giữa các gói, còn dpkg lưu trạng thái gói cục bộ. Vì vậy thao tác tra tệp của gói thường dùng `dpkg-query` hoặc các dạng viết ngắn thông qua `dpkg`. Với gói chưa cài, cần nguồn dữ liệu khác.

## Mục tiêu và môi trường

Sau bài học, bạn có thể:

- Liệt kê đường dẫn được ghi nhận cho một gói bằng `dpkg-query -L`.
- Tìm gói quản lý một đường dẫn bằng `dpkg-query -S`.
- Phân biệt gói cung cấp tệp với tài khoản sở hữu tệp.
- Đọc đúng kết quả khi có liên kết tượng trưng, thư mục dùng chung hoặc nhiều kiến trúc.
- Dùng `apt-file` hoặc xem tệp `.deb` khi câu hỏi nằm ngoài cơ sở dữ liệu gói hiện tại.
- Ghi một kết luận có phạm vi rõ ràng, không suy ra tính toàn vẹn chỉ từ tên gói.

Môi trường là Ubuntu với Bash. Phần thực hành chính dùng các lệnh truy vấn có sẵn và không cần cài/gỡ/nâng gói. Ví dụ lấy gói `apt` và đường dẫn `/usr/bin/apt` làm đối tượng; nếu môi trường của bạn khác, chọn một tệp thật từ chính danh sách được truy vấn.

Các tên `demo-tools`, `demo-worker`, `example.deb` và đường dẫn chứa `demo` trong bài tập là dữ kiện giả định. Không cần tìm chúng trên Internet. Đầu ra minh họa được rút gọn; bản Ubuntu, kiến trúc, phiên bản gói và ngôn ngữ terminal có thể làm kết quả thực tế khác.

## 1. Trước hết, xác định bạn đang hỏi về loại “sở hữu” nào

Từ “owner” trong quản trị Linux dễ gây nhầm lẫn.

| Câu hỏi | Loại thông tin | Công cụ phù hợp |
|---|---|---|
| Tài khoản và nhóm nào sở hữu tệp? | Quyền trên hệ thống tệp | `ls -l` hoặc `stat` |
| Gói nào ghi nhận đường dẫn này? | Quan hệ đường dẫn–gói trong dpkg | `dpkg-query -S` |
| Gói đang cài ghi nhận những đường dẫn nào? | Danh sách tệp cục bộ của gói | `dpkg-query -L` |
| Gói nào trong kho có thể cung cấp đường dẫn? | Chỉ mục nội dung kho | `apt-file search` |
| Một tệp `.deb` cụ thể chứa gì? | Nội dung archive đang có | `dpkg-deb --contents` |

Ví dụ:

~~~bash
ls -l /usr/bin/apt
dpkg-query -S /usr/bin/apt
~~~

Lệnh đầu có thể cho thấy tài khoản và nhóm `root root`. Điều đó liên quan tới quyền truy cập, không phải tên gói. Lệnh sau có thể cho kết quả:

~~~text
apt: /usr/bin/apt
~~~

Cách đọc là: cơ sở dữ liệu dpkg của môi trường đang truy vấn ghi nhận đường dẫn này thuộc gói `apt`. Hai lệnh trả lời hai câu hỏi khác nhau, không thay thế nhau.

Một tệp có thể thuộc tài khoản `root` nhưng không do gói Debian nào quản lý, chẳng hạn một chương trình do người quản trị chép riêng. Ngược lại, việc dpkg ghi nhận đường dẫn không tự xác nhận nội dung hiện tại của nó còn giống nội dung gói ban đầu.

### 1.1. Ba lớp bằng chứng cần giữ riêng

Giả sử có đường dẫn `/usr/bin/demo-worker`:

1. **Bản ghi gói:** dpkg ghi tên gói và danh sách đường dẫn.
2. **Hệ thống tệp:** tại thời điểm kiểm tra, đường dẫn có thể là tệp thường, symlink, hoặc không còn tồn tại.
3. **Nguồn phân phối:** một phiên bản gói trong kho hoặc một archive `.deb` có nội dung riêng.

Ba lớp thường liên quan nhưng không phải lúc nào cũng trùng khớp. Gói có thể đã được nâng; tệp có thể được sửa tại chỗ; archive đang xem có thể là phiên bản khác; đường dẫn gọi lệnh có thể là một symlink.

Mục tiêu của bài là chọn đúng bằng chứng cho câu hỏi. Nếu thiếu một lớp, ghi rõ giới hạn thay vì lấp chỗ trống bằng suy đoán.

## 2. Từ tên gói tới danh sách đường dẫn

### 2.1. Cú pháp cơ bản

~~~bash
dpkg-query -L apt
~~~

Dạng thường gặp tương đương cho thao tác này:

~~~bash
dpkg -L apt
~~~

Chữ `L` là chữ hoa. Đầu ra minh họa, chỉ trích một số dòng:

~~~text
/.
/usr
/usr/bin
/usr/bin/apt
/usr/bin/apt-cache
/usr/share
/usr/share/doc
/usr/share/doc/apt
...
~~~

Danh sách có thể chứa thư mục, tệp thường, symlink, tài liệu và trang hướng dẫn. Một dòng là một đường dẫn được ghi nhận; không phải dòng nào cũng là một tệp thực thi.

`dpkg-query -L` đọc thông tin từ cơ sở dữ liệu dpkg, không phải duyệt toàn bộ đĩa để tìm tên liên quan. Lệnh cũng không liệt kê đầy đủ những tệp phụ được maintainer script sinh ra hoặc các liên kết alternatives. [Tham khảo dpkg-query(1)](https://manpages.debian.org/bookworm/dpkg/dpkg-query.1.en.html).

### 2.2. Kiểm tra trạng thái và phiên bản của gói

Trước khi gọi một gói là “đang cài”, nên ghi cả trạng thái:

~~~bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' apt
~~~

Ví dụ định dạng:

~~~text
apt    X.Y.Z    installed
~~~

`X.Y.Z` là ký hiệu cho phiên bản thực tế, không phải giá trị phải xuất hiện. Nếu trạng thái là `config-files`, `unpacked` hoặc trạng thái khác, không mô tả nó như một gói đã cài và cấu hình hoàn chỉnh. Một bản ghi còn trong cơ sở dữ liệu có thể phản ánh trạng thái khác `installed`. [Các trạng thái gói dpkg](https://manpages.debian.org/bookworm/dpkg/dpkg.1.en.html).

Dấu nháy đơn trong định dạng giữ nguyên các trường `${...}` để công cụ xử lý. `\t` là tab, `\n` là xuống dòng. Truy vấn này bổ sung ngữ cảnh phiên bản cho danh sách tệp, không phải phép kiểm tra nội dung từng tệp.

### 2.3. Danh sách gói không phải phép kiểm kê hiện trạng

Nếu một đường dẫn xuất hiện trong `dpkg-query -L apt`, kết luận phù hợp là “đường dẫn có trong danh sách của gói được ghi nhận”. Muốn biết nó còn tồn tại không và là loại gì, kiểm tra riêng:

~~~bash
ls -ld -- /usr/bin/apt
~~~

`-d` khiến `ls` hiển thị chính đối tượng đường dẫn khi đối tượng là thư mục, thay vì liệt kê các mục con. Nếu đối tượng là symlink, `ls -l` giúp thấy đích ghi trong liên kết.

Danh sách có thể vẫn ghi đường dẫn ngay cả khi một tệp đã bị xóa thủ công. Điều ngược lại cũng có thể xảy ra: máy có tệp sinh ra khi chạy ứng dụng nhưng nó không có trong danh sách payload của gói.

Không xóa tệp hệ thống để thử tình huống này. Sự khác nhau giữa “bản ghi” và “hiện trạng” có thể được học bằng ví dụ và các lệnh đọc.

### 2.4. Tìm nhanh nhóm đường dẫn cần quan tâm

Nếu đầu ra dài, có thể đọc qua pager khi `less` đã có:

~~~bash
dpkg-query -L apt | less
~~~

Nhấn `q` để thoát. Hoặc lọc một nhóm để đọc:

~~~bash
dpkg-query -L apt | grep -F '/usr/share/doc/apt'
~~~

Đây là bộ lọc để tìm dòng có chuỗi đã cho, không còn là toàn bộ danh sách. Khi báo cáo “gói có N tệp”, không lấy số dòng sau bộ lọc hoặc số dòng toàn bộ rồi gọi tất cả là tệp thường: đầu ra có thể chứa thư mục và thông tin diversion.

Để tra trang hướng dẫn hay ví dụ cấu hình, thường chỉ cần tìm đúng đường dẫn và kiểm tra nó. Không cần sao chép tất cả tệp vào một thư mục khác.

### 2.5. Phân biệt chữ hoa và chữ thường

| Lệnh | Đối tượng trả về |
|---|---|
| `dpkg -l` | Danh sách gói và trạng thái dạng bảng |
| `dpkg -L TEN_GOI` | Danh sách đường dẫn của gói |
| `dpkg -s TEN_GOI` | Thông tin trạng thái của gói |
| `dpkg -S DUONG_DAN` | Gói có đường dẫn khớp truy vấn |

`TEN_GOI` và `DUONG_DAN` là chỗ giữ chỗ, cần thay bằng dữ kiện thật. Sai hoa/thường có thể biến câu hỏi “gói chứa những tệp gì?” thành “gói có trạng thái gì?”.

## 3. Từ đường dẫn tới tên gói

### 3.1. Tra bằng đường dẫn đầy đủ

~~~bash
dpkg-query -S /usr/bin/apt
~~~

Hoặc:

~~~bash
dpkg -S /usr/bin/apt
~~~

Với đầu ra:

~~~text
apt: /usr/bin/apt
~~~

Phần trước dấu phân tách chỉ tên gói; phần sau là đường dẫn khớp. Đường dẫn đầy đủ giúp tránh việc tên tệp xuất hiện ở nhiều thư mục.

Nếu dùng biến Bash, giữ dấu nháy:

~~~bash
file_path='/usr/bin/apt'
dpkg-query -S "$file_path"
~~~

Dấu nháy bảo toàn một đối số nếu đường dẫn có dấu cách hoặc ký tự đặc biệt. Bài học ưu tiên đường dẫn tuyệt đối, bắt đầu bằng `/`, để người đọc biết rõ đối tượng đang được hỏi.

### 3.2. Tìm rộng bằng mẫu có chủ đích

~~~bash
dpkg-query -S '*/bin/apt'
~~~

Dấu `*` trong mẫu được chính `dpkg-query` xử lý. Đặt mẫu trong nháy để shell không mở rộng nó trước. Đây không phải cách hỏi duy nhất một đường dẫn cố định.

Một chuỗi không có tiền tố đường dẫn, chẳng hạn:

~~~bash
dpkg-query -S apt
~~~

có thể khớp rất nhiều đường dẫn có chuỗi `apt`. Kết quả như vậy hữu ích để tìm ứng viên, nhưng không đủ để nói bạn đã xác định gói của một tệp cụ thể. Quay lại đường dẫn đầy đủ trước khi kết luận.

Không đồng nhất glob với biểu thức chính quy. Mẫu `'*/bin/apt'` của dpkg và mẫu regex dùng với một công cụ khác có quy tắc khác nhau.

### 3.3. Kết quả có thể có nhiều tên gói

Một thư mục dùng chung có thể được nhiều gói ghi nhận:

~~~bash
dpkg-query -S /usr/share/doc
~~~

Không có lý do phải có đúng một tên gói cho mọi đường dẫn. Đặc biệt, kết quả sở hữu một thư mục không cho phép suy ra mọi tệp nằm bên trong đều thuộc cùng gói đó. Hãy tra chính đường dẫn tệp cần biết.

Tên gói cũng có thể có hậu tố kiến trúc, ví dụ `libdemo:amd64`. Đây là dạng tên hợp lệ. Không tách mọi dấu `:` trong đầu ra rồi giả định phần đầu tiên luôn đủ để nhận diện gói. Với đầu ra nhiều chủ sở hữu hoặc diversion, cần đọc toàn bộ dòng và xác minh lại gói được chọn.

### 3.4. Ghi mã thoát cùng thông báo khi không tìm thấy

~~~bash
dpkg-query -S /duong/dan/can/kiem/tra
query_rc=$?
printf 'dpkg-query exit=%s\n' "$query_rc"
~~~

Đường dẫn trên chỉ minh họa; thay bằng đường dẫn đang điều tra. Đọc mã ngay sau lệnh và giữ thông báo lỗi/không khớp. Không coi mọi kết quả không có tên gói là cùng một nguyên nhân: không có mẫu khớp khác với lỗi truy cập cơ sở dữ liệu hoặc lỗi cú pháp.

Nếu gộp nhiều đường dẫn trong một lệnh, có thể vừa có kết quả cho đường dẫn này vừa có thông báo không tìm thấy cho đường dẫn khác. Đối với người mới, tra từng đường dẫn sẽ dễ gắn kết quả với đối tượng hơn.

## 4. Có tên lệnh chưa chắc đã có đúng đường dẫn

Bạn biết lệnh `apt`, nhưng câu hỏi “gói nào sở hữu apt?” vẫn thiếu một bước: Bash đang hiểu tên lệnh đó là gì?

~~~bash
type -a apt
~~~

Kết quả có thể cho thấy tệp ngoài shell, alias hoặc function tùy môi trường. Nếu có nhiều chương trình cùng tên trong các thư mục của `PATH`, cần xác định đường dẫn bạn thực sự đang điều tra.

Ví dụ giả định:

~~~text
demo-worker is /usr/local/bin/demo-worker
demo-worker is /usr/bin/demo-worker
~~~

Giả sử một bản chép riêng trong `/usr/local/bin` đang được ưu tiên trước bản đóng gói. Việc tra `/usr/bin/demo-worker` và nhận tên gói chỉ giải thích bản ở `/usr/bin`. Nó không chứng minh bản chép riêng cũng do cùng gói quản lý.

Quy trình phù hợp:

1. Xác định cách shell phân giải tên.
2. Chọn đường dẫn cụ thể.
3. Kiểm tra đường dẫn và symlink nếu có.
4. Tra dpkg cho đúng đối tượng đó.

Không đưa đầu ra `command -v` vào `dpkg-query -S` một cách máy móc khi chưa biết nó có phải đường dẫn tệp ngoài shell không. Alias và builtin không phải mỗi cái đều có một tệp riêng tương ứng. [Mô tả lệnh type trong Bash](https://manpages.debian.org/testing/bash/bash.1.en.html).

## 5. Symlink: hỏi về liên kết hay về tệp đích?

### 5.1. Giữ cả đường dẫn ban đầu và đường dẫn đích

Giả định:

~~~text
/usr/bin/demo-view -> /opt/demo/bin/view
~~~

Bạn có hai đối tượng để hỏi:

- `/usr/bin/demo-view`: đường dẫn của liên kết.
- `/opt/demo/bin/view`: đích mà liên kết dẫn tới.

Chúng có thể có các quan hệ quản lý khác nhau. Không được thay đường dẫn đầu bằng đích rồi trình bày như thể chỉ có một câu hỏi.

Dùng:

~~~bash
file_path='/usr/bin/apt'
ls -ld -- "$file_path"
readlink -e -- "$file_path"
~~~

Với tệp thông thường, đường dẫn chuẩn hóa có thể vẫn là chính nó. Với symlink, `readlink -e` lần theo các thành phần và yêu cầu toàn bộ đường dẫn tồn tại. Nếu lệnh không trả kết quả hoặc trả lỗi, giữ thông báo để phân biệt đường dẫn thiếu, liên kết hỏng hoặc vấn đề truy cập. [Tham khảo readlink(1)](https://manpages.debian.org/bookworm/coreutils/readlink.1.en.html).

Khi đã nhận được đích hợp lệ, truy vấn riêng cả đường dẫn gốc và đích:

~~~bash
dpkg-query -S /duong/dan/ban/dau
dpkg-query -S /duong/dan/dich
~~~

Đây là cú pháp mẫu; thay hai đường dẫn bằng kết quả thực tế. Không dùng một chuỗi rỗng do chuẩn hóa thất bại để gọi truy vấn tiếp theo.

### 5.2. Merged-/usr: một tệp có thể được truy cập qua tên khác

Trên hệ thống có bố cục merged-/usr, các đường dẫn như `/bin` có thể là symlink tới `/usr/bin`. Vì vậy `/bin/ten-lenh` và `/usr/bin/ten-lenh` có thể đi tới cùng một tệp.

Cơ sở dữ liệu gói vẫn ghi nhận đường dẫn cụ thể. Một truy vấn theo tên đường dẫn khác với tên đã lưu có thể không khớp, dù hệ thống tệp cho phép truy cập qua tên đó. [Bố cục merged-/usr](https://wiki.debian.org/UsrMerge), [lưu ý của nhóm dpkg về truy vấn đường dẫn](https://wiki.debian.org/Teams/Dpkg/MergedUsr).

Khi gặp tình huống này:

~~~bash
ls -ld -- /bin /usr/bin
dpkg-query -L bash
dpkg-query -S /bin/bash
dpkg-query -S /usr/bin/bash
~~~

`bash` là ví dụ quan sát, không phải yêu cầu kết quả cố định. Trên máy cụ thể, một hoặc cả hai truy vấn có thể cho kết quả phù hợp với phiên bản và danh sách đường dẫn được ghi.

Điều cần làm là đối chiếu đường dẫn trong `-L` với đường dẫn đã hỏi trong `-S`. Đừng mặc định rằng chỉ chuẩn hóa bằng `readlink` là sẽ tìm ra mọi bản ghi: đích chuẩn hóa cũng có thể khác cách đường dẫn được lưu trong cơ sở dữ liệu của môi trường đó.

Không tự chuyển bố cục thư mục hay tạo symlink để làm cho truy vấn khớp. Đây là bài tra cứu, không phải bài di chuyển hệ thống tệp.

### 5.3. Alternatives: tên chung dẫn tới một lựa chọn

Một số lệnh chung được quản lý bằng hệ thống alternatives. Ví dụ thường gặp là `editor`, nếu nhóm đó tồn tại trên máy.

~~~bash
update-alternatives --query editor
~~~

Đây là thao tác đọc. Kết quả có thể cho biết trạng thái lựa chọn, giá trị đang dùng và các phương án. Tên chung có thể dẫn qua `/etc/alternatives/` rồi mới tới tệp thực thi cụ thể. [Cơ chế update-alternatives](https://manpages.debian.org/bookworm/dpkg/update-alternatives.1.en.html).

Trong tình huống này, một `dpkg-query -S` không khớp tên chung chưa đủ để nói công cụ đích được cài thủ công. Hãy đọc chuỗi liên kết, xác định đích và tra gói của đích.

Không dùng `--config`, `--set` hay `--auto` để hoàn thành việc tra cứu: các tùy chọn đó có thể đổi lựa chọn. Nếu nhóm `editor` không có trên máy, ghi nhận rằng ví dụ không áp dụng; không cần cài thêm trình soạn thảo.

### 5.4. Diversion: đường dẫn được chuyển hướng trong quản lý gói

Diversion cho phép một đường dẫn đóng gói được xử lý tại vị trí khác. Nếu `dpkg-query` in thêm dòng “diversion ...”, đừng bỏ dòng đó khi lập báo cáo.

Có thể đọc thông tin:

~~~bash
dpkg-divert --list
~~~

Hoặc hỏi một đường dẫn cụ thể khi đang điều tra:

~~~bash
dpkg-divert --listpackage /duong/dan/can/kiem/tra
dpkg-divert --truename /duong/dan/can/kiem/tra
~~~

`--listpackage` có thể cho tên gói thực hiện diversion hoặc `LOCAL` với diversion cục bộ; đó không phải cùng ý nghĩa với “gói chứa tệp gốc”. `--truename` cho tên được diversion áp dụng. [Tham khảo dpkg-divert(1)](https://manpages.debian.org/bookworm/dpkg/dpkg-divert.1.en.html).

Bài này chỉ cần nhận biết và đọc. Không thêm, xóa hoặc đổi tên diversion để làm kết quả đơn giản hơn.

## 6. Khi không có gói nào khớp

Không tìm thấy là một quan sát có phạm vi, không phải phán quyết về nguồn gốc hoặc mức an toàn của tệp.

| Khả năng | Bước đọc tiếp theo |
|---|---|
| Hỏi sai đường dẫn hoặc dùng tên tương đối | Xác nhận đường dẫn đầy đủ, phân biệt hoa/thường |
| Đường dẫn đi qua symlink hoặc alias thư mục | Xem `ls -ld`, chuẩn hóa và đối chiếu danh sách gói |
| Tên chung do alternatives tạo | Đọc nhóm alternatives và tra tệp đích |
| Tệp do chương trình hoặc script sinh ra | Xem chức năng, vị trí và tài liệu của ứng dụng liên quan |
| Chương trình được chép riêng hoặc do công cụ khác quản lý | Kiểm tra quy trình cài của môi trường đó |
| Đang tra nhầm môi trường | Xác định terminal đang ở host, container, chroot hay máy khác |
| Cơ sở dữ liệu hoặc câu lệnh gặp lỗi | Giữ mã thoát và thông báo, xử lý đúng lỗi trước |

### 6.1. Tệp được tạo sau khi cài

Một dịch vụ có thể tự tạo cache, log hoặc dữ liệu trong quá trình chạy. Ví dụ giả định `/var/log/demo-worker/requests.log` có thể không nằm trong danh sách tệp do gói đóng sẵn.

Không tìm thấy log trong `dpkg-query -S` không đồng nghĩa với log không liên quan tới dịch vụ. Cũng không có nghĩa bạn được phép xóa nó. Quan hệ “do ứng dụng tạo” khác quan hệ “là đường dẫn payload được dpkg ghi nhận”.

Tương tự, một thư mục trong `/var/lib` có thể được quản lý hoặc tạo theo cách khác với các tệp dữ liệu phát sinh bên trong. Tra thư mục không thay thế cho việc hiểu dữ liệu của dịch vụ.

### 6.2. Phần mềm ngoài hệ gói Debian

Snap, môi trường Python riêng, công cụ ngôn ngữ, chương trình tự biên dịch và bản cài thủ công có mô hình quản lý riêng. Một tệp thuộc các cơ chế đó có thể không có bản ghi sở hữu trong dpkg.

Đừng suy ra ngay rằng tệp “đáng ngờ” hoặc “rác” chỉ từ kết quả không khớp. Cần xác định phương pháp cài thực tế. Ngược lại, tên gói hiện ra cũng chưa chứng minh nội dung tệp đáng tin cậy hoặc còn nguyên vẹn.

### 6.3. Cơ sở dữ liệu thuộc môi trường nào?

Nếu chạy `dpkg-query` trên host để hỏi một đường dẫn nằm bên trong cây thư mục của container, mặc định bạn vẫn đang hỏi cơ sở dữ liệu của host. Kết quả không thể đại diện tự động cho gói bên trong container.

Đối với bài thực hành cơ bản, chạy truy vấn trong đúng môi trường đang quan sát và ghi tên môi trường vào báo cáo. Không tự đổi `--root`, `--admindir` hoặc các biến môi trường điều hướng cơ sở dữ liệu nếu chưa hiểu đầy đủ phạm vi của chúng.

## 7. Gói chưa cài: dùng apt-file để hỏi kho có thể cung cấp gì

`dpkg-query` không phải công cụ tìm mọi tệp của mọi gói trong kho. Nếu máy thiếu một tệp và bạn muốn tìm gói có thể cung cấp nó, `apt-file` là công cụ phù hợp hơn.

### 7.1. Chuẩn bị là bước riêng

Nếu `apt-file` đã có và metadata phù hợp đã được tải, phần tìm kiếm không cần quyền root. Nếu công cụ chưa có, việc cài và làm mới chỉ mục là thay đổi riêng, chỉ thực hiện trên môi trường cho phép:

~~~bash
sudo apt update
sudo apt install apt-file
sudo apt-file update
~~~

Không cần chạy các lệnh chuẩn bị này để hoàn thành phần thực hành chính. Không thêm `-y`; đọc kế hoạch cài công cụ trước khi xác nhận.

Lần làm mới sau khi cài giúp lấy các chỉ mục Contents mà cấu hình của `apt-file` yêu cầu. Tùy phiên bản/cấu hình, `apt-file update` gọi thao tác cập nhật APT tương ứng. Nếu gặp cảnh báo, chưa có dữ liệu hoặc không có quyền, giữ thông báo và ghi giới hạn.

### 7.2. Hai hướng truy vấn tương tự dpkg nhưng nguồn dữ liệu khác

~~~bash
apt-file list apt
apt-file search 'usr/bin/apt'
~~~

Lệnh đầu hỏi danh sách nội dung được kho ghi cho gói. Lệnh thứ hai tìm mẫu đường dẫn trong các chỉ mục Contents hiện có. Tìm kiếm mặc định là theo chuỗi con; có thể trả nhiều kết quả hơn đối tượng bạn muốn.

Nếu cần ràng buộc cả đường dẫn, có thể dùng regex:

~~~bash
apt-file -x search '^usr/bin/apt$'
~~~

Ở đây `^` và `$` neo đầu/cuối chuỗi; dấu `/` phân tách thư mục. Chỉ mục Contents thông thường lưu tên đường dẫn không có dấu `/` đầu, vì vậy mẫu dùng `usr/bin/apt`. Không bê nguyên mẫu glob `'*/bin/apt'` từ dpkg sang chế độ regex rồi mong cùng ý nghĩa. [Cách tìm kiếm và các lưu ý của apt-file](https://manpages.debian.org/bookworm/apt-file/apt-file.1.en.html).

### 7.3. Đọc đúng phạm vi của kết quả kho

Ví dụ minh họa:

~~~text
apt: /usr/bin/apt
~~~

Kết luận là chỉ mục đang được tìm có bản ghi gói cung cấp đường dẫn này. Không được kết luận từ đó rằng:

- Gói đã được cài trên máy.
- Tệp hiện tại trên đĩa do đúng bản gói trong chỉ mục cung cấp.
- Danh sách kho đang đại diện cho phiên bản đã cài.
- Tất cả kho hoặc kiến trúc có thể có trên Internet đều đã được tìm.

Hãy đối chiếu nguồn, suite, kiến trúc và độ mới của metadata khi thông tin đó ảnh hưởng câu hỏi. Một số kho không cung cấp Contents hoặc chỉ mục chưa được tải; “không có kết quả” không có nghĩa không gói nào ở bất cứ đâu chứa tệp.

Có thể dùng `apt-file list-indices` để đọc các chỉ mục được công cụ biết tới và trạng thái của chúng, nếu phiên bản đang dùng hỗ trợ. Đầu ra này phục vụ người đọc, không nên coi là định dạng ổn định cho script.

Chỉ mục Contents cũng không phải danh sách mọi tệp sẽ được ứng dụng tạo sau khi chạy, và không chứa thư mục như một bản kiểm kê cây thư mục đầy đủ. Vì thế đừng dùng nó để thay thế kiểm tra hiện trạng.

## 8. Có sẵn tệp .deb: xem archive mà không cài

Đôi khi bạn có một tệp `.deb` trong thư mục tải xuống hoặc được cung cấp trong môi trường thực hành. Câu hỏi lúc này là “archive này chứa gì?”, không phải “máy đang cài gì?”.

Giả sử bạn biết chính xác đường dẫn và nguồn gốc của archive:

~~~bash
deb_path='/duong/dan/toi/example.deb'
dpkg-deb --field "$deb_path" Package Version Architecture
dpkg-deb --contents "$deb_path"
~~~

`example.deb` là chỗ giữ chỗ; thay bằng tệp thật. Không tải một archive bất kỳ chỉ để có dữ liệu cho bài. Các lệnh trên đọc thông tin và danh sách nội dung, không thực hiện thao tác cài gói.

`--contents` có thể in tên dạng `./usr/bin/demo-worker` kèm quyền, tài khoản/nhóm, kích thước và các thông tin khác của archive. Tiền tố `./` thuộc cách biểu diễn đường dẫn trong archive; không phải bằng chứng tệp đang nằm dưới thư mục làm việc hiện tại. [Tham khảo dpkg-deb(1)](https://manpages.debian.org/bookworm/dpkg/dpkg-deb.1.en.html).

### 8.1. Đối chiếu archive với gói đang cài

Nếu định so sánh archive với máy, cần đối chiếu:

| Trường | Vì sao cần |
|---|---|
| Package | Tên tệp `.deb` không phải bằng chứng duy nhất về tên gói bên trong |
| Version | Hai phiên bản có thể đổi vị trí hoặc tập tệp |
| Architecture | Gói cho kiến trúc khác có thể có nội dung khác |
| Trạng thái trên máy | Có thể chưa cài hoặc chỉ còn cấu hình |
| Phạm vi danh sách | Archive payload khác với tệp sinh ra sau cài/chạy |

Ví dụ giả định: archive là `demo-tools` bản 3, máy đang cài bản 2. Archive có `/usr/bin/demo-new` nhưng `dpkg-query -L demo-tools` trên máy không có. Điều đó chưa phải dấu hiệu cơ sở dữ liệu hỏng; trước hết bạn đang so hai phiên bản khác nhau.

Tương tự, `apt-file list` có thể phản ánh nội dung từ kho hiện tại, trong khi máy còn cài một phiên bản cũ hoặc phiên bản từ nguồn khác.

### 8.2. Không cần giải nén vào hệ thống để xem danh sách

Không dùng `dpkg -i` để trả lời câu hỏi chỉ cần liệt kê archive. Việc cài có thể chạy script và thay đổi máy. Cũng không giải nén archive vào `/` để “kiểm tra thử”.

Ngay cả giải nén dữ liệu không tương đương với một cài đặt hoàn chỉnh do dpkg quản lý. Trong bài này, chỉ dùng `--field` và `--contents` là đủ để xác định nội dung archive đã chọn.

Thông tin bên trong archive không tự xác thực nguồn gốc của nó. “Đọc được danh sách” không có nghĩa “đã kiểm chứng archive là bản chính thức” hoặc “được phép thực thi mọi thứ trong archive”.

## 9. Tra được gói chưa đủ để kết luận điều gì?

### 9.1. Không phải kiểm tra toàn vẹn

Giả sử `dpkg-query -S /usr/bin/demo-worker` trả tên gói. Nếu ai đó sửa nội dung tệp tại chỗ, quan hệ đường dẫn trong cơ sở dữ liệu có thể vẫn như trước.

Vì vậy câu “dpkg tìm thấy tên gói nên tệp chắc chắn nguyên bản” không có cơ sở. Kiểm tra toàn vẹn cần quy trình riêng với nguồn dữ liệu so sánh và giới hạn của phép kiểm tra. Bài này không thay thế quy trình đó bằng một hàm băm được tạo từ chính tệp đang bị nghi ngờ.

Ngay cả trạng thái `installed` cũng không phải chứng nhận rằng mọi tệp còn nguyên vẹn hoặc mọi dịch vụ đang hoạt động đúng. Nó mô tả trạng thái quản lý gói được ghi nhận.

### 9.2. Không phải hướng dẫn xóa tệp

Tìm được gói giúp bạn biết đầu mối quản lý. Nó không tự trả lời “có thể xóa tệp này không?”.

Ví dụ, một thư viện có thể được nhiều chương trình cần tới. Xóa tệp thủ công có thể làm cơ sở dữ liệu gói và hệ thống tệp lệch nhau. Nếu công việc cần gỡ phần mềm, phải dùng quy trình quản lý gói và đánh giá phụ thuộc phù hợp; không biến danh sách `-L` thành danh sách để xóa.

Đường dẫn không khớp dpkg cũng không phải “tệp thừa”. Nó có thể là dữ liệu người dùng, tệp được dịch vụ tạo hoặc phần mềm ngoài APT.

### 9.3. Không chứng minh nguồn cài ban đầu

`dpkg-query -S` giúp xác định quan hệ cục bộ với tên gói. Chỉ từ kết quả đó chưa xác định được archive ban đầu đã tải từ URL nào hay mọi lần thay đổi sau đó.

Nếu yêu cầu điều tra nguồn gốc, cần thêm phiên bản, nguồn cấu hình, lịch sử giao dịch và chính sách triển khai của môi trường. Đừng ghi URL nguồn chỉ bằng cách đoán từ tên gói.

### 9.4. Không chứng minh ứng dụng đang dùng đúng bản được tra

Máy có thể có một bản trong `/usr/bin`, một bản trong `/usr/local/bin` và một wrapper trong môi trường riêng. Tra đúng gói của bản thứ nhất không chứng minh lệnh đang gọi là bản thứ nhất.

Tương tự, việc một thư viện tồn tại trên đĩa không xác nhận tiến trình đang nạp nó. Bài này xác định gói và đường dẫn, chưa kiểm tra toàn bộ hành vi thời gian chạy.

## 10. Quy trình tra cứu gọn nhưng đủ căn cứ

Dùng trình tự sau khi hỗ trợ một máy Ubuntu:

1. **Xác định câu hỏi.** Muốn tìm tệp của gói đang cài, gói của một đường dẫn, nhà cung cấp trong kho hay nội dung archive?
2. **Ghi môi trường.** Terminal đang ở máy nào, container nào; thời điểm và phiên bản công cụ là gì?
3. **Xác định đối tượng.** Tên gói cụ thể hoặc đường dẫn tuyệt đối; nếu từ tên lệnh, kiểm tra cách shell phân giải.
4. **Chọn nguồn dữ liệu.** `-L`/`-S` cho dpkg cục bộ, `apt-file` cho chỉ mục kho, `dpkg-deb` cho archive.
5. **Kiểm tra hiện trạng.** Nếu câu hỏi liên quan tệp hiện tại, xem sự tồn tại, loại tệp và symlink.
6. **Xử lý trường hợp đặc biệt.** Đường dẫn alias, alternatives, diversion hoặc nhiều kiến trúc.
7. **Ghi kết luận và giới hạn.** Chép tên/phiên bản gói, đường dẫn khớp và điều chưa được xác nhận.

Mẫu diễn đạt tốt:

> Trong môi trường M lúc T, dpkg ghi nhận đường dẫn P thuộc gói G phiên bản V, trạng thái S. Đường dẫn hiện tại là tệp thường/symlink tới Q. Chưa thực hiện kiểm tra toàn vẹn hoặc thay đổi gói.

Nếu không khớp:

> Không thấy bản ghi dpkg khớp đường dẫn P trong môi trường M. Đã kiểm tra cách viết và liên kết .... Chưa xác định cơ chế tạo/quản lý tệp; không kết luận tệp là thừa.

Khi nguồn là kho, thay “dpkg ghi nhận” bằng “chỉ mục Contents đã tải có bản ghi”. Khi nguồn là archive, ghi tên và metadata archive. Những cụm này giúp người đọc biết mức bằng chứng của kết luận.

## 11. Thực hành chính: tra hai chiều trên máy đang có

### 11.1. Chuẩn bị và yêu cầu nộp

Dùng Ubuntu và một terminal Bash. Không cần `sudo` cho các truy vấn thông thường trong phần này. Nếu bị từ chối đọc thông tin nào, ghi chính xác lỗi; không đổi quyền trên dữ liệu hệ thống để làm bài.

Nộp một bảng gồm:

- Môi trường, thời điểm và phiên bản `dpkg-query`.
- Tên/phiên bản/trạng thái gói quan sát.
- Một số đường dẫn trong danh sách gói.
- Loại hiện tại của một đường dẫn được chọn.
- Kết quả tìm gói theo đúng đường dẫn.
- Một kết luận về điều đã xác nhận và điều chưa xác nhận.

Không yêu cầu tìm một tệp bị mất, tạo xung đột hay thay đổi gói.

### 11.2. Bước 1 — Ghi ngữ cảnh

~~~bash
date -u '+%Y-%m-%d %H:%M:%S UTC'
cat /etc/os-release
dpkg-query --version
~~~

Ghi rõ nếu terminal ở trong container. Không dùng kết quả của máy này để mô tả gói của một máy khác.

### 11.3. Bước 2 — Truy vấn gói và danh sách

~~~bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' apt
dpkg-query -L apt
~~~

Từ đầu ra, chọn:

1. Một đường dẫn chương trình.
2. Một đường dẫn tài liệu nếu có.
3. Một đường dẫn thư mục.

Nếu `/usr/bin/apt` có trong kết quả, dùng nó làm đường dẫn chương trình. Nếu không, chọn một tệp thật từ danh sách thay vì sửa máy để khớp ví dụ.

Điền bảng:

| Gói | Phiên bản | Trạng thái | Đường dẫn | Nhóm/loại dự kiến |
|---|---|---|---|---|
| ... | ... | ... | ... | Chương trình |
| ... | ... | ... | ... | Tài liệu |
| ... | ... | ... | ... | Thư mục |

“Loại dự kiến” dựa trên vị trí và tên; bước sau mới kiểm tra loại hiện tại. Không cần đọc nội dung nhị phân bằng `cat`.

### 11.4. Bước 3 — Kiểm tra hiện trạng đường dẫn chương trình

Giả sử đường dẫn đã chọn là `/usr/bin/apt`:

~~~bash
file_path='/usr/bin/apt'
ls -ld -- "$file_path"
readlink -e -- "$file_path"
~~~

Ghi:

- Có tồn tại và truy cập được không?
- `ls` thể hiện tệp thường, symlink hay loại khác?
- Đường dẫn chuẩn hóa là gì?
- Có cảnh báo hoặc lỗi nào không?

Nếu chọn một đường dẫn khác, thay biến cho đúng. Nếu đường dẫn chuẩn hóa không trả được, không tự gán một đường dẫn đoán rồi gọi đó là đích.

### 11.5. Bước 4 — Tìm gói theo đường dẫn ban đầu

~~~bash
dpkg-query -S "$file_path"
query_rc=$?
printf 'dpkg-query exit=%s\n' "$query_rc"
~~~

Chép nguyên kết quả liên quan, gồm cả tên có kiến trúc và dòng diversion nếu xuất hiện. Sau đó đối chiếu với gói ở bước 2.

Nếu ban đầu chọn từ `dpkg-query -L apt`, thông thường truy vấn ngược sẽ giúp thấy lại quan hệ đó. Nếu khác kỳ vọng, kiểm tra từng nguyên nhân: mẫu truy vấn, cách viết đường dẫn, môi trường và thông báo. Không coi “đầu ra lạ” là lý do sửa dữ liệu dpkg bằng tay.

Nếu có đích symlink khác, truy vấn riêng đích bằng một lệnh khác và ghi hai kết quả ở hai dòng báo cáo.

### 11.6. Bước 5 — Đọc một truy vấn rộng hơn

~~~bash
dpkg-query -S '*/bin/apt'
~~~

So sánh với truy vấn đầy đủ ở bước 4:

- Có bao nhiêu đường dẫn khác nhau hiển thị?
- Tại sao mẫu được đặt trong dấu nháy?
- Kết quả nào trả lời chính xác câu hỏi về đường dẫn bạn đã chọn?

Không cần cố có nhiều kết quả. Một kết quả vẫn đủ để giải thích khác biệt giữa một mẫu tìm kiếm và một đường dẫn cụ thể.

### 11.7. Bước 6 — Tách quyền sở hữu với quan hệ gói

Dựa trên `ls -ld` và `dpkg-query -S`, hoàn thành hai câu khác nhau:

~~~text
Tài khoản/nhóm của đối tượng theo ls:
Gói ghi nhận đường dẫn theo dpkg:
~~~

Nêu vì sao không thể thay tên gói bằng `root` trong kết luận. Nếu đường dẫn là symlink, ghi rõ `ls` đang mô tả liên kết; không lấy thuộc tính của liên kết để khẳng định thuộc tính của tệp đích.

### 11.8. Bước 7 — Viết kết luận

Mẫu báo cáo:

~~~text
Môi trường:
Thời điểm UTC:
Phiên bản công cụ:

Gói quan sát:
Phiên bản gói:
Trạng thái:

Đường dẫn được chọn từ -L:
Đường dẫn ban đầu:
Loại đối tượng hiện tại:
Đường dẫn đích/chuẩn hóa nếu có:
Kết quả -S đường dẫn ban đầu:
Kết quả -S đường dẫn đích nếu có:
Thông báo/mã thoát cần lưu ý:

Đã xác nhận:
Chưa xác nhận:
Có thay đổi gói hoặc tệp hệ thống không:
~~~

Một báo cáo hợp lệ không cần có symlink hay lỗi. Điểm đạt là dùng đúng công cụ và không tuyên bố quá phạm vi dữ liệu.

## 12. Thực hành mở rộng trong thư mục tạm

Phần này minh họa một tệp do người dùng tạo và một symlink trỏ tới tệp đóng gói. Không cần quyền quản trị. Bỏ qua phần này nếu môi trường không cho tạo thư mục tạm.

### 12.1. Tạo đúng hai đối tượng học tập

Chạy trong cùng một phiên Bash:

~~~bash
lab_dir=$(mktemp -d /tmp/apt-owner-lab.XXXXXXXX)
~~~

Chỉ tiếp tục nếu lệnh thành công và biến có đường dẫn thư mục tạm mới. Nếu lỗi, dừng phần mở rộng; không thay bằng một thư mục hệ thống có sẵn.

~~~bash
printf 'Thu muc thuc hanh: %s\n' "$lab_dir"
printf 'Du lieu do nguoi hoc tao.\n' > "$lab_dir/note.txt"
ln -s /usr/bin/apt "$lab_dir/apt-link"
~~~

Nếu đường dẫn chương trình đã chọn trong thực hành chính khác `/usr/bin/apt`, dùng đường dẫn tồn tại đó làm đích liên kết.

### 12.2. Quan sát trước khi đọc đáp án

~~~bash
ls -l -- "$lab_dir/note.txt" "$lab_dir/apt-link"
dpkg-query -S "$lab_dir/note.txt"
dpkg-query -S "$lab_dir/apt-link"
readlink -e -- "$lab_dir/apt-link"
dpkg-query -S /usr/bin/apt
~~~

Tra từng lệnh, không nối các truy vấn bằng điều kiện “lệnh trước phải thành công”: không có kết quả khớp là một trong các quan sát cần học.

Trả lời:

1. dpkg có ghi nhận hai đường dẫn mới trong thư mục tạm không?
2. Symlink trỏ tới tệp có gói quản lý có tự trở thành đường dẫn thuộc gói đó không?
3. Kết quả tra đường dẫn liên kết khác tra tệp đích như thế nào?
4. Có thể kết luận `note.txt` là tệp nguy hiểm chỉ vì không có gói khớp không?

### 12.3. Dọn đúng các đối tượng vừa tạo

Khi hoàn thành, trong cùng phiên Bash và với biến `lab_dir` còn giữ đúng đường dẫn đã in:

~~~bash
rm -- "$lab_dir/note.txt" "$lab_dir/apt-link"
rmdir -- "$lab_dir"
~~~

Lệnh `rm` ở đây chỉ nhắm đúng hai tên đã tạo; xóa symlink không xóa tệp đích `/usr/bin/apt`. `rmdir` chỉ bỏ thư mục nếu đã rỗng.

Không dùng xóa đệ quy để dọn một đường dẫn chưa xác nhận. Nếu không còn biết giá trị biến hoặc thư mục có thêm dữ liệu khác, dừng dọn và kiểm tra lại thay vì thay bằng mẫu rộng.

## 13. Bài tập tình huống

Làm các bài trước khi đọc phần tự đối chiếu. Các tình huống độc lập và sử dụng tên gói giả. Không thực hiện cài đặt hay xóa tệp thật để tái tạo đề.

### Bài 1 — Chọn đúng công cụ

Chọn công cụ và nêu nguồn dữ liệu cho từng yêu cầu:

a. Gói `demo-tools` đã cài; cần tìm vị trí tài liệu được gói ghi nhận.

b. Có đường dẫn `/usr/bin/demo-worker` trên máy; cần biết gói nào ghi nhận nó.

c. Máy chưa cài chương trình, nhưng cần tìm gói trong các kho đã cấu hình có thể cung cấp `usr/bin/demo-worker`.

d. Có archive `demo-tools_3_amd64.deb`, chỉ cần xem nội dung mà không cài.

e. Cần biết tài khoản/nhóm của tệp `/usr/bin/demo-worker`.

### Bài 2 — Một tên tệp xuất hiện nhiều nơi

Một truy vấn rộng trả:

~~~text
demo-cli: /usr/bin/demo
demo-doc: /usr/share/doc/demo/examples/demo
~~~

Người hỗ trợ cần xác định gói của `/usr/bin/demo`.

a. Đầu ra đã có hai đường dẫn khác nhau hay cùng một đường dẫn có hai gói?

b. Nên dùng truy vấn nào để làm rõ đối tượng?

c. Có thể gọi `demo-doc` là gói sở hữu chương trình `/usr/bin/demo` từ dữ liệu này không?

### Bài 3 — Có trong danh sách nhưng không tồn tại

Giả định:

~~~text
dpkg-query -L demo-tools
...
/usr/bin/demo-worker
...
~~~

Trong khi:

~~~text
ls: cannot access '/usr/bin/demo-worker': No such file or directory
~~~

a. Hai kết quả có mâu thuẫn về mặt logic không?

b. Viết một kết luận đúng với hai nguồn bằng chứng.

c. Để hoàn thành bài, có nên xóa thêm một tệp hệ thống rồi tra lại không?

### Bài 4 — Có trên đĩa nhưng không khớp dpkg

Giả định `/usr/local/bin/demo-worker` tồn tại. Truy vấn đường dẫn đầy đủ không tìm được gói và không có lỗi cơ sở dữ liệu.

a. Nêu hai khả năng hợp lý mà không kết luận ngay khả năng nào đã xảy ra.

b. Điều gì cần xác minh tiếp theo?

c. Có thể xóa tệp chỉ dựa vào kết quả không khớp không?

### Bài 5 — Symlink và alternatives

Giả định chuỗi liên kết đang tồn tại:

~~~text
/usr/bin/demo-editor -> /etc/alternatives/demo-editor
/etc/alternatives/demo-editor -> /usr/bin/demo-editor-a
~~~

`dpkg-query -S /usr/bin/demo-editor` không khớp, còn:

~~~text
demo-editor-a: /usr/bin/demo-editor-a
~~~

là kết quả tra đích cuối.

a. “Không có gói nào cung cấp trình soạn thảo” có phải kết luận đúng không?

b. Cần ghi những đường dẫn nào trong báo cáo?

c. Có cần thay lựa chọn alternatives để tìm tên gói không?

### Bài 6 — Quyền sở hữu khác sở hữu gói

`ls -l` cho:

~~~text
-rwxr-xr-x 1 root root ... /usr/bin/demo-worker
~~~

`dpkg-query -S` cho:

~~~text
demo-tools: /usr/bin/demo-worker
~~~

Một người nói: “Tệp thuộc gói root”. Hãy sửa câu này và nêu hai loại thông tin đang bị trộn.

### Bài 7 — Phiên bản archive khác máy

Giả định máy có `demo-tools` bản 2, trạng thái `installed`. Archive đang xem có metadata `Package: demo-tools`, `Version: 3`, `Architecture: amd64`. Archive chứa thêm `./usr/bin/demo-new` nhưng danh sách `-L` trên máy không có đường dẫn này.

a. Dữ liệu có đủ để nói dpkg bị hỏng không?

b. Nên đối chiếu trường nào trước khi so hai danh sách?

c. Dùng `dpkg -i` chỉ để xem tệp có phải cách phù hợp không?

### Bài 8 — Nhiều kiến trúc và thư mục dùng chung

Giả định đầu ra:

~~~text
libdemo:amd64: /usr/lib/x86_64-linux-gnu/libdemo.so.1
demo-doc, demo-tools: /usr/share/doc
~~~

a. Tên gói ở dòng đầu là `libdemo` hay cần giữ cả `libdemo:amd64` trong báo cáo?

b. Dòng thứ hai có nghĩa mọi tệp dưới `/usr/share/doc` đều thuộc cả hai gói không?

c. Nếu muốn biết gói của một tệp cụ thể trong thư mục đó, cần hỏi đối tượng nào?

### Bài 9 — Kết quả từ kho

`apt-file` trả tên gói chứa đường dẫn yêu cầu. Một người kết luận “tệp đã được cài trên máy”.

a. Kết luận vượt quá dữ liệu ở điểm nào?

b. Hai truy vấn cục bộ nào có thể bổ sung bằng chứng về gói và đường dẫn?

c. Nếu `apt-file` không có kết quả, có đủ để nói không kho phần mềm nào chứa tệp đó không?

### Bài 10 — Tự đánh giá kết luận

Đánh dấu đúng/sai và sửa câu sai:

1. Có tên gói trong `dpkg-query -S` chứng minh nội dung tệp chưa bị sửa.
2. Danh sách `-L` có thể chứa cả thư mục và symlink.
3. Tra gói sở hữu thư mục là đủ để biết gói của mọi tệp con.
4. Một tệp do dịch vụ sinh ra có thể không có trong danh sách payload của gói.
5. Cần dùng `sudo` cho mọi truy vấn liệt kê tệp gói.
6. Ghi môi trường và đường dẫn chính xác giúp kết luận có thể kiểm chứng lại.

## 14. Hướng dẫn tự đối chiếu

### Bài 1

| Yêu cầu | Công cụ | Nguồn dữ liệu |
|---|---|---|
| a | `dpkg-query -L demo-tools` | Danh sách đường dẫn trong dpkg cục bộ |
| b | `dpkg-query -S /usr/bin/demo-worker` | Quan hệ đường dẫn–gói trong dpkg cục bộ |
| c | `apt-file search` với mẫu phù hợp | Chỉ mục Contents đã tải từ kho |
| d | `dpkg-deb --contents` và `--field` | Archive `.deb` cụ thể |
| e | `ls -l` hoặc `stat` | Thuộc tính hệ thống tệp hiện tại |

Các công cụ không thể hoán đổi chỉ vì cùng hiển thị tên giống nhau. Một tên gói có trong chỉ mục kho chưa phải gói đã cài; một đường dẫn có trong archive chưa phải đường dẫn đã tồn tại trên máy.

### Bài 2

a. Có hai đường dẫn khác nhau. Cả hai cùng có tên cuối `demo` nhưng nằm trong các vị trí khác nhau.

b. Dùng:

~~~bash
dpkg-query -S /usr/bin/demo
~~~

c. Không. Dữ liệu cho thấy `demo-doc` có đường dẫn trong khu vực tài liệu. Cần giữ nguyên đường dẫn khi gắn tên gói với đối tượng.

### Bài 3

a. Không nhất thiết mâu thuẫn. Một lệnh đọc danh sách gói đã ghi, lệnh còn lại kiểm tra đường dẫn hiện tại.

b. Kết luận phù hợp:

> Cơ sở dữ liệu dpkg ghi đường dẫn /usr/bin/demo-worker trong gói demo-tools. Tại thời điểm kiểm tra, ls không tìm thấy đường dẫn này. Chưa xác định nguyên nhân khác biệt.

Có thể cần kiểm tra phiên bản/trạng thái gói, đường dẫn alias, môi trường hoặc lịch sử thay đổi. Không suy ra ngay một nguyên nhân từ hai dòng.

c. Không. Tình huống trên giấy đủ để giải thích mô hình; xóa tệp thật tạo thêm một thay đổi không cần thiết.

### Bài 4

a. Ví dụ hai khả năng: tệp được cài/chép theo quy trình thủ công, hoặc được một công cụ ngoài dpkg quản lý. Cũng cần xét khả năng đường dẫn đang hỏi là symlink hay wrapper.

b. Xem loại tệp, cách shell chọn chương trình, nguồn triển khai và tài liệu/quy trình của máy. Giữ đường dẫn đầy đủ và môi trường trong mọi bước.

c. Không. Không khớp dpkg không chứng minh tệp thừa, vô dụng hoặc nguy hiểm. Tệp có thể phục vụ công việc quan trọng.

### Bài 5

a. Không. Dữ liệu đã cho thấy tệp đích cuối được `demo-editor-a` ghi nhận. Đường dẫn tên chung không khớp trực tiếp có thể do cơ chế alternatives.

b. Ghi đường dẫn tên chung, đường dẫn trung gian trong `/etc/alternatives` và đích cuối, kèm kết quả truy vấn tương ứng. Có thể bổ sung đầu ra đọc nhóm bằng `update-alternatives --query demo-editor` trong hệ thống giả định đó.

c. Không. Chỉ cần đọc thông tin và theo dõi liên kết. Thay lựa chọn sẽ đổi trạng thái máy mà không cần cho câu hỏi.

### Bài 6

Sửa thành hai câu:

> Thuộc tính hệ thống tệp cho thấy tài khoản root và nhóm root sở hữu tệp. Cơ sở dữ liệu dpkg ghi nhận đường dẫn thuộc gói demo-tools.

Đang bị trộn quyền sở hữu theo UID/GID với quan hệ quản lý gói. `root` trong `ls` không phải tên gói được suy ra từ dòng đó.

### Bài 7

a. Chưa đủ. Bạn đang so archive bản 3 với gói bản 2. Việc tập tệp thay đổi giữa hai phiên bản là khả năng phải xét trước.

b. Đối chiếu tên gói nhị phân, phiên bản và kiến trúc; kiểm tra trạng thái máy. Tên archive không thay thế metadata bên trong.

c. Không. `dpkg -i` thực hiện cài, có thể chạy script và thay đổi máy. Dùng `dpkg-deb --contents` để liệt kê mà không cài.

### Bài 8

a. Giữ `libdemo:amd64` vì kiến trúc giúp định danh chính xác bản ghi. Khi truy vấn tiếp, dùng tên có kiến trúc nếu cần phân biệt.

b. Không. Dòng thứ hai ghi quan hệ đối với đường dẫn thư mục `/usr/share/doc`, không phân phối quyền sở hữu xuống mọi tệp con.

c. Tra đúng đường dẫn đầy đủ của tệp con. Không lấy chủ sở hữu thư mục làm đại diện cho toàn bộ nội dung.

### Bài 9

a. `apt-file` đang trả lời về nội dung có trong các chỉ mục kho được tìm, không xác nhận hiện trạng máy.

b. Có thể dùng `dpkg-query -W` để xem phiên bản/trạng thái gói và `dpkg-query -S` để tra bản ghi đường dẫn. Muốn biết tệp có tồn tại và là loại gì, bổ sung `ls -ld`. Mỗi phép đọc thêm một loại bằng chứng.

c. Không. Phạm vi tìm bị giới hạn bởi nguồn, kiến trúc, chỉ mục đã tải và các hạn chế khác. Có kho không cung cấp Contents; có thể metadata chưa đủ hoặc mẫu tìm chưa phù hợp.

### Bài 10

| Câu | Đáp án | Giải thích |
|---|---|---|
| 1 | Sai | Quan hệ đường dẫn–gói không kiểm tra nội dung tệp hiện tại |
| 2 | Đúng | Không phải mọi dòng đều là tệp thường hay chương trình |
| 3 | Sai | Cần tra chính tệp con |
| 4 | Đúng | Dữ liệu sinh khi cài/chạy khác với danh sách payload |
| 5 | Sai | Truy vấn thông thường có thể chạy bằng tài khoản thường; xử lý lỗi quyền theo trường hợp cụ thể |
| 6 | Đúng | Kết quả chỉ có ý nghĩa khi gắn với đúng máy/môi trường và đối tượng |

### Tự đối chiếu phần thư mục tạm

Hai đường dẫn mới do bạn tạo trong thư mục tạm thông thường không có bản ghi đường dẫn trong dpkg. Symlink trỏ tới tệp được đóng gói không làm chính đường dẫn symlink mới trở thành một thành phần của gói đó.

Khi tra đích cuối, bạn đang hỏi một đối tượng khác. Nếu đích là `/usr/bin/apt` và dpkg ghi nhận nó trong gói `apt`, kết quả đó chỉ áp dụng cho đích. Ghi rõ “liên kết do bài thực hành tạo” và “tệp đích do gói ghi nhận” là cách mô tả đầy đủ.

`note.txt` là tệp do bạn chủ động tạo. Nó minh họa rằng “không có gói khớp” là thông tin về phạm vi quản lý, không phải đánh giá tệp có nguy hiểm hay không.

## 15. Những câu hỏi kiểm tra trước khi kết thúc

Trước khi gửi kết quả tra cứu cho người khác, tự hỏi:

- Tôi đang mô tả gói cục bộ, chỉ mục kho hay archive?
- Đường dẫn trong kết luận có đúng là đường dẫn được truy vấn không?
- Có nhầm tên lệnh, alias, symlink hoặc tệp đích với nhau không?
- Tôi đã ghi phiên bản/trạng thái/kiến trúc cần thiết chưa?
- Tôi có biến “không thấy bản ghi” thành kết luận xóa tệp không?
- Tôi có gọi việc tra gói là phép kiểm tra toàn vẹn không?

Kỹ năng cốt lõi là đi đúng hai chiều: từ gói tới đường dẫn và từ đường dẫn tới bản ghi gói, đồng thời giữ riêng hiện trạng của tệp. Khi câu hỏi vượt khỏi cơ sở dữ liệu cục bộ, chuyển sang đúng nguồn dữ liệu và nêu rõ giới hạn của nguồn đó.

