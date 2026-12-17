# Biên tập tệp cấu hình bằng nano hoặc Vim

Chỉnh sửa cấu hình Linux là thao tác thay đổi văn bản có ảnh hưởng tới hành vi của chương trình. Điều cần đạt không chỉ là nhập được nội dung mới, mà còn là mở đúng tệp, giữ đúng cú pháp, ghi đúng nơi và xác nhận phần thay đổi trước khi một dịch vụ sử dụng nó.

Bài học hướng dẫn hai lựa chọn trên Ubuntu: nano phù hợp khi muốn thao tác trực tiếp và có gợi ý phím trên màn hình; Vim có các chế độ chỉnh sửa và các lệnh điều hướng mạnh. Bạn có thể chọn một lộ trình thực hành trước. Cả hai đều dùng cùng dữ liệu giả trong thư mục tạm, không sửa cấu hình đang được hệ thống nạp.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt nội dung trong bộ đệm của trình soạn thảo với dữ liệu đã ghi trên đĩa.
- Mở, tìm, sửa, lưu và thoát một tệp bằng nano hoặc Vim.
- Hủy các thay đổi chưa lưu mà không nhầm với khôi phục một bản đã ghi.
- Chuẩn bị bản trước thay đổi và dùng `diff` để kiểm tra phạm vi chỉnh sửa.
- Nhận biết lỗi quyền, mở nhầm tệp mới và cảnh báo phiên chỉnh sửa khác.
- Phân biệt lưu tệp với kiểm tra cú pháp và nạp lại cấu hình dịch vụ.

## 1. Hiểu vòng đời của một lần chỉnh sửa

```text
Xác định đúng tệp và ngữ cảnh
            ↓
Lưu bản trước thay đổi
            ↓
Mở tệp vào bộ đệm, sửa nội dung
            ↓
Ghi xuống đĩa và kiểm tra kết quả
            ↓
Kiểm tra cú pháp bằng công cụ của ứng dụng, nếu có
            ↓
Nạp lại theo cơ chế được ứng dụng hỗ trợ và kiểm tra hành vi
```

Bài thực hành dừng ở việc ghi và đối chiếu nội dung, vì tệp giả không được dịch vụ nào nạp. Với cấu hình thật, các bước kiểm tra và kích hoạt phía sau phải dựa trên tài liệu của chính ứng dụng.

### Bộ đệm không phải dữ liệu trên đĩa

Khi mở tệp, trình soạn thảo làm việc với một bộ đệm chứa nội dung đang chỉnh. Gõ thêm ký tự có thể chỉ làm bộ đệm đổi; tệp trên đĩa chưa đổi cho tới khi lưu thành công.

Từ đó có ba tình huống riêng:

| Tình huống | Trạng thái cần hiểu |
|---|---|
| Đã sửa nhưng chưa lưu | Thay đổi chủ yếu ở bộ đệm; thoát và bỏ thay đổi có thể làm mất phần chưa ghi |
| Đã lưu nhưng vẫn mở trình soạn thảo | Tệp trên đĩa đã có phiên bản được ghi; tiếp tục sửa tạo thêm phần chưa lưu |
| Đã lưu rồi thoát | Phiên chỉnh sửa kết thúc; dịch vụ có thể vẫn dùng cấu hình đã nạp trước đó |

“Thoát không lưu” không quay ngược những lần bạn đã lưu trước đó. Nếu đã ghi sai lên đĩa, cần hoàn tác rồi lưu lại hoặc khôi phục từ bản trước thay đổi phù hợp.

## 2. Chuẩn bị trước khi mở cấu hình

### 2.1. Chọn công cụ đã có

```bash
command -v nano
command -v vim
```

Lệnh không tìm được một công cụ không có nghĩa hệ thống lỗi; ảnh Ubuntu tối giản có thể cung cấp tập phần mềm khác máy trạm. Chỉ cần một công cụ đã có để thực hiện lộ trình tương ứng của bài. Nếu cần cài thêm trong công việc thực tế, dùng quy trình quản lý gói phù hợp; không tự giả định `vi` luôn trỏ tới cùng một biến thể Vim.

Thông tin phiên bản:

```bash
nano --version
vim --version
```

Phím tắt và khả năng hiển thị có thể bị tùy chỉnh bởi tệp cấu hình của trình soạn thảo. Luôn đọc lời nhắc đang hiện; đừng chỉ bấm theo trí nhớ khi lời nhắc khác ví dụ.

### 2.2. Xác định đúng đường dẫn

Trước khi sửa một tệp thực, kiểm tra đường dẫn, loại đối tượng và chủ sở hữu bằng những thao tác phù hợp như:

```text
ls -l -- /duong-dan/tep-cau-hinh
stat -- /duong-dan/tep-cau-hinh
realpath -e -- /duong-dan/tep-cau-hinh
```

Đường dẫn trên là ký hiệu minh họa cần thay bằng tệp được giao quản trị. Nếu một tệp được cho là đã tồn tại nhưng trình soạn thảo hiện `New File` hoặc `New Buffer`, dừng và kiểm tra chính tả, thư mục hiện tại, đường dẫn tương đối và symlink.

Một tệp cấu hình có thể được ứng dụng lấy từ nhiều nguồn: tệp chính, thư mục chứa các phần cấu hình hoặc tham số dòng lệnh. Sửa đúng tên trong `/etc` chưa chắc là sửa nguồn đang có hiệu lực nếu chưa xác định cách ứng dụng nạp nó.

### 2.3. Giữ bản trước thay đổi

Trong thư mục thực hành, một bản sao với tên rõ ràng giúp đối chiếu và phục hồi. Với cấu hình hệ thống, còn cần giữ quyền, chủ sở hữu và các thuộc tính phù hợp; dữ liệu nhạy cảm trong bản sao phải được bảo vệ như tệp gốc.

Không đặt tùy tiện tệp sao lưu có phần mở rộng mà ứng dụng cũng sẽ nạp vào một thư mục cấu hình quét tự động. Một “bản cũ” trong thư mục đó có thể trở thành một nguồn cấu hình thứ hai. Chọn vị trí và cách đặt tên theo quy ước của ứng dụng.

## 3. Nano: nhập văn bản trực tiếp và theo dõi lời nhắc

Mở một tệp:

```text
nano -l -w -- /duong-dan/tep-cau-hinh
```

Trong ví dụ:

- `-l` bật số dòng để dễ tham chiếu.
- `-w` tránh tự ngắt cứng dòng dài, hữu ích khi một dòng cấu hình phải được giữ nguyên.
- `--` kết thúc tùy chọn trước đường dẫn.

Các tùy chọn cần được đối chiếu với `nano --help` trên máy. Việc một dòng dài được hiển thị qua nhiều hàng màn hình không nhất thiết có nghĩa tệp đã chứa thêm ký tự xuống hàng; cần phân biệt cách cuộn hoặc bọc hiển thị với việc thực sự ngắt dòng.

### 3.1. Đọc ký hiệu phím

Trong giao diện nano:

- `^O` nghĩa là `Ctrl+O`, không phải nhập ký tự `^` rồi O.
- `M-U` thường nghĩa là `Alt+U`; trên nhiều terminal có thể dùng Esc rồi U.
- Dòng dưới cùng hiển thị các thao tác có ý nghĩa trong màn hình hoặc lời nhắc hiện tại.

Các chữ mô tả có thể được dịch theo locale. Một số chế độ nano còn dùng bộ phím khác. Các thao tác dưới đây dùng ánh xạ nano thông thường, không bật bộ phím hiện đại thay thế.

### 3.2. Những thao tác cơ bản

| Thao tác | Phím thông thường |
|---|---|
| Di chuyển | Phím mũi tên, Home, End, Page Up, Page Down |
| Nhập, xóa ký tự | Gõ trực tiếp; Backspace hoặc Delete ở vị trí cần sửa |
| Mở trợ giúp | `Ctrl+G` |
| Tìm chuỗi | `Ctrl+W`; nano từ 8.0 còn có `Ctrl+F` cho tìm xuôi |
| Cắt dòng hoặc vùng đang chọn | `Ctrl+K` theo chế độ và thiết lập hiện tại |
| Chèn lại phần đã cắt | `Ctrl+U` |
| Hoàn tác | `Alt+U` |
| Làm lại thao tác đã hoàn tác | `Alt+E` |
| Mở lời nhắc ghi tệp | `Ctrl+O` |
| Đóng bộ đệm, thoát khi không còn bộ đệm | `Ctrl+X` |

`Ctrl+K` có thể cắt nguyên dòng trong cấu hình mặc định; nếu đã chọn vùng hoặc bật chế độ cắt từ con trỏ, phạm vi sẽ khác. Đối với một giá trị ngắn, di chuyển và xóa đúng các ký tự thường dễ kiểm soát hơn cắt cả dòng.

Phím cắt/chèn của nano dùng bộ nhớ cắt của trình soạn thảo, không mặc định đồng nghĩa với clipboard đồ họa. Phím sao chép hoặc dán của terminal, chẳng hạn `Ctrl+Shift+C` và `Ctrl+Shift+V` ở một số ứng dụng, thuộc lớp terminal và có thể khác giữa môi trường. Các phím cơ bản được tổng hợp trong [bảng phím nano chính thức](https://www.nano-editor.org/dist/latest/cheatsheet.html).

### 3.3. Tìm rồi sửa một giá trị

Quy trình điển hình:

1. Nhấn `Ctrl+W`, gõ tên khóa đủ đặc trưng rồi Enter.
2. Đọc cả dòng để phân biệt khóa đang có hiệu lực với một dòng ví dụ hoặc chú thích.
3. Di chuyển tới giá trị, sửa đúng phần cần đổi.
4. Đọc lại dấu phân cách, dấu nháy và các dòng lân cận.

nano có chức năng thay thế tương tác, nhưng với vài khóa cấu hình, sửa từng vị trí thường giúp kiểm tra được ngữ cảnh. Không chọn thay tất cả chỉ vì một chuỗi xuất hiện nhiều lần: cùng chuỗi có thể nằm trong chú thích, đường dẫn hoặc khối cấu hình khác.

### 3.4. Lưu, thoát và bỏ thay đổi

Để lưu với tên hiện tại theo thao tác phổ biến:

1. Nhấn `Ctrl+O` để mở lời nhắc tên tệp.
2. Kiểm tra đầy đủ đường dẫn đang hiện.
3. Nhấn Enter để xác nhận tên và ghi.
4. Đọc thông báo ghi thành công hoặc lỗi.
5. Nhấn `Ctrl+X` khi đã hoàn tất.

Nếu còn thay đổi chưa ghi lúc thoát, nano sẽ yêu cầu bạn quyết định. Nhiều bản thường gặp trên Ubuntu hiển thị lựa chọn như Yes, No và Cancel; phiên bản mới hoặc bộ phím tùy chỉnh có thể trình bày khác. Chọn theo nhãn hiện trên màn hình: lưu thay đổi, bỏ phần chưa lưu hoặc hủy thao tác thoát. Không mặc định một chữ cái có cùng ý nghĩa ở mọi locale và phiên bản.

Nếu chọn lưu, vẫn phải xác nhận đúng tên khi được hỏi và đọc trạng thái ghi. Nếu chọn bỏ thay đổi, chỉ phần chưa ghi bị bỏ. Giao diện, chức năng ghi và các khả năng tùy chỉnh được mô tả trong [GNU nano manual](https://www.nano-editor.org/dist/latest/nano.html).

## 4. Vim: xác định chế độ trước khi bấm phím

Mở một tệp trong terminal:

```text
vim -- /duong-dan/tep-cau-hinh
```

Vim thường mở ở Normal mode. Trong chế độ đó, nhiều phím chữ là lệnh điều khiển, không phải văn bản để chèn. Gõ một đoạn cấu hình khi còn ở Normal có thể vô tình thực hiện các lệnh thay đổi bộ đệm.

| Chế độ | Mục đích | Cách vào hoặc thoát cơ bản |
|---|---|---|
| Normal | Điều hướng, xóa, sao chép và gọi các lệnh chỉnh sửa | Nhấn Esc để trở về |
| Insert | Nhập văn bản vào bộ đệm | Từ Normal nhấn `i`; Esc để kết thúc |
| Command-line | Nhập lệnh như ghi tệp hoặc thoát | Từ Normal nhấn `:`, gõ lệnh, Enter để thực hiện |

Khi không chắc đang ở đâu, nhấn Esc rồi quan sát. Dấu `:` chỉ mở dòng lệnh của Vim khi bạn đang ở chế độ phù hợp; nếu đang Insert, nó có thể chỉ được chèn vào nội dung.

Các nền tảng về chế độ và thao tác đầu tiên được trình bày trong [Vim User Manual, chương 02](https://vimhelp.org/usr_02.txt.html).

### 4.1. Điều hướng và tìm dòng cấu hình

Các phím sau dùng từ Normal mode:

| Phím hoặc lệnh | Tác dụng |
|---|---|
| `h`, `j`, `k`, `l` | Trái, xuống, lên, phải |
| `gg` | Đến đầu tệp |
| `G` | Đến cuối tệp |
| `0`, `$` | Đầu hoặc cuối dòng |
| `:4` rồi Enter | Đến dòng 4 |
| `:set number` rồi Enter | Bật số dòng hiển thị |
| `/chuoi` rồi Enter | Tìm xuôi theo mẫu |
| `n` | Tìm tiếp theo hướng của lần tìm trước |
| `N` | Tìm theo hướng ngược lại |

Tìm kiếm của Vim dùng mẫu biểu thức chính quy, không mặc định là chuỗi nguyên văn với mọi ký tự. Các ký hiệu như `.` có thể có nghĩa đặc biệt. Nếu mới học, tìm một tên khóa đơn giản như `log_level` và đọc ngữ cảnh của kết quả. Xem [Vim User Manual, phần tìm kiếm và di chuyển](https://vimhelp.org/usr_03.txt.html).

### 4.2. Chỉnh sửa vừa đủ cho cấu hình

| Thao tác từ Normal mode | Ý nghĩa |
|---|---|
| `i` | Vào Insert trước con trỏ |
| `A` | Vào Insert ở cuối dòng |
| `o` | Mở một dòng mới bên dưới và vào Insert |
| `x` | Xóa ký tự tại con trỏ |
| `dd` | Xóa dòng hiện tại và đưa vào register tương ứng |
| `yy` | Sao chép dòng hiện tại vào register tương ứng |
| `p` | Đặt nội dung register sau vị trí/dòng hiện tại theo loại dữ liệu |
| `u` | Hoàn tác một thay đổi |
| `Ctrl+R` | Làm lại thay đổi đã hoàn tác |

Trong Vim, `yy` và `p` không bảo đảm dùng clipboard hệ điều hành; các register và khả năng clipboard phụ thuộc bản dựng, cấu hình và cách chọn register. Đừng dán từ terminal khi còn ở Normal nếu bạn định chèn văn bản: bảo đảm vào Insert và kiểm tra kết quả trước khi lưu.

Với một dòng cần thay toàn bộ, `cc` từ Normal sẽ thay nội dung dòng và vào Insert. Đây là thao tác thuận tiện trong bài thực hành, nhưng có thể giữ hoặc tạo thụt lề theo thiết lập của Vim. Dùng trên đúng dòng sau khi quan sát số dòng và nội dung.

### 4.3. Ghi và thoát

Trước các lệnh bên dưới, nhấn Esc. Sau khi gõ lệnh bắt đầu bằng `:`, nhấn Enter.

| Lệnh | Tác dụng trong phiên một tệp cơ bản |
|---|---|
| `:w` | Ghi bộ đệm ra tệp hiện tại, tiếp tục chỉnh sửa |
| `:q` | Đóng cửa sổ; từ chối nếu việc thoát làm mất thay đổi chưa lưu theo điều kiện hiện tại |
| `:wq` | Ghi tệp rồi đóng cửa sổ tương ứng |
| `:q!` | Đóng và bỏ phần thay đổi chưa lưu của bộ đệm theo ngữ cảnh hiện tại |

Trong một phiên mở một tệp và một cửa sổ như bài thực hành, đóng cửa sổ cuối thường kết thúc Vim. Với nhiều cửa sổ hoặc bộ đệm, phạm vi thoát phức tạp hơn; không suy rộng `:q!` thành khôi phục mọi tệp hoặc đóng mọi thứ.

Dấu `!` trong `:q!` cho phép bỏ thay đổi khi thoát. `:w!` cũng không tạo quyền ghi của hệ điều hành nếu tài khoản không được phép; nó chỉ ép một số điều kiện do Vim quản lý. Đọc lỗi ghi thay vì thêm dấu `!` liên tục. Các lệnh lưu và thoát được tóm tắt trong [Vim quick reference](https://vimhelp.org/quickref.txt.html).

## 5. Định dạng cấu hình quan trọng hơn màu tô cú pháp

Một tệp trông đẹp trong trình soạn thảo vẫn có thể không được ứng dụng chấp nhận. Các điểm thường cần giữ:

- Đúng tên khóa, dấu phân cách và cách viết giá trị.
- Đúng khối hoặc mục cấu hình, nhất là khi cùng khóa xuất hiện ở nhiều phần.
- Đúng thụt lề khi định dạng có ý nghĩa về khoảng trắng, chẳng hạn YAML.
- Dùng dấu nháy ASCII theo cú pháp, tránh vô tình dán dấu nháy cong từ tài liệu soạn thảo.
- Không thêm xuống hàng thật vào giữa một giá trị vốn phải nằm trên một dòng.
- Giữ kiểu kết thúc dòng và encoding phù hợp với công cụ sử dụng tệp.

Không mặc định ký tự `#` luôn bắt đầu chú thích trong mọi định dạng hoặc mọi vị trí. Một số định dạng dùng `;`, có quy tắc riêng cho chú thích cùng dòng hoặc không chấp nhận chú thích. Đọc tài liệu định dạng trước khi “tạm tắt” một dòng bằng dấu tùy ý.

Trong Vim có thể quan sát:

```vim
:set list
:set fileformat?
:set fileencoding?
```

`list` giúp nhận biết một số ký tự trắng theo cách hiển thị được cấu hình. Hai lệnh có dấu `?` hỏi giá trị đang dùng; chúng không yêu cầu đổi định dạng. Khi không cần hiển thị ký tự trắng nữa, dùng `:set nolist`.

Tô màu cú pháp là hỗ trợ đọc. Nó không kiểm tra đầy đủ tên khóa, giá trị hợp lệ hoặc khả năng dịch vụ sử dụng cấu hình. Với tệp thật, chạy công cụ kiểm tra của ứng dụng theo đúng phiên bản đang dùng.

## 6. Sửa tệp cần quyền quản trị

Tệp thuộc `/etc` thường không cho tài khoản thường ghi trực tiếp. Được mở đọc trong nano hoặc Vim không có nghĩa lần lưu sau sẽ thành công.

Khi cần chỉnh một tệp được giao quản trị, `sudoedit` là lựa chọn đáng cân nhắc nếu bản cài và chính sách hỗ trợ. Nó chuẩn bị bản tạm để trình soạn thảo chạy dưới tài khoản người gọi, rồi cập nhật tệp đích khi hoàn tất. Ví dụ về cú pháp, với đường dẫn phải được thay đúng trước khi dùng:

```text
SUDO_EDITOR=nano sudoedit -- /etc/demo-app/demo.conf
SUDO_EDITOR=vim sudoedit -- /etc/demo-app/demo.conf
```

Hai dòng trên là hai lựa chọn thay thế nhau. `demo-app` không phải dịch vụ được bài yêu cầu cài hoặc cấu hình.

Chính sách có thể giới hạn editor, tệp được phép và việc đi qua symlink hoặc thư mục có quyền ghi. Nếu bị từ chối, xác định nguyên nhân; không tắt các giới hạn hoặc tự sửa chính sách chỉ để câu lệnh chạy. Mô hình chỉnh bản tạm và lựa chọn editor được mô tả trong [hướng dẫn sudo-rs trên Ubuntu](https://manpages.ubuntu.com/manpages/resolute/man8/sudo-rs.8.html) và [sudoers, phần secure editing](https://manpages.ubuntu.com/manpages/noble/man5/sudoers.5.html).

Một số quy trình dùng `sudo nano` hoặc `sudo vim`; khi đó cả trình soạn thảo chạy trong ngữ cảnh đặc quyền. Chỉ chọn khi đúng phạm vi được cấp và cần thiết. Không dùng việc mở shell quản trị lâu dài để thay cho xác định chính xác một tệp cần sửa.

Các Ubuntu khác nhau có thể dùng `sudo.ws` hoặc `sudo-rs`, với mức hỗ trợ tùy chọn khác nhau. Xem trợ giúp của bản đang cài khi áp dụng vào môi trường thật. Phần thực hành tiếp theo dùng tệp do bạn sở hữu nên không cần `sudoedit` hoặc `sudo`.

## 7. Thực hành: sửa hai giá trị rồi đối chiếu

### 7.1. Dữ kiện và mục tiêu

Bạn được cung cấp một tệp INI giả phục vụ luyện soạn thảo. Không có dịch vụ nào đọc tệp này. Mục tiêu duy nhất:

- Đổi `port` từ `8080` thành `9090`.
- Đổi `log_level` từ `info` thành `debug`.
- Giữ địa chỉ `127.0.0.1`, tên mục `[server]` và dòng chú thích.
- Không tạo thêm bản khai báo trùng khóa.

Tạo dữ liệu trong Bash trên Ubuntu:

```bash
if thu_muc_lab=$(mktemp -d); then
    cat > "$thu_muc_lab/demo.conf" <<'EOF'
# Tep thuc hanh, khong duoc dich vu nap
[server]
listen_address = 127.0.0.1
port = 8080
log_level = info
EOF
    cp -- "$thu_muc_lab/demo.conf" "$thu_muc_lab/demo.conf.before"
    printf 'Thu muc thuc hanh: %s\n' "$thu_muc_lab"
else
    printf '%s\n' 'Khong tao duoc thu muc tam' >&2
fi
```

Chỉ tiếp tục nếu tạo và sao chép tệp không báo lỗi. Giữ biến trong cùng phiên shell. Chọn **một** trong hai lộ trình dưới đây; nếu muốn luyện cả hai, hoàn tất, kiểm tra rồi chủ động đưa `demo.conf` về dữ liệu ban đầu từ bản `.before` trước lượt sau.

### 7.2. Lộ trình A: nano

Mở tệp với cấu hình phím mặc định thay vì cấu hình nano cá nhân:

```bash
nano -I -l -w -- "$thu_muc_lab/demo.conf"
```

`-I` yêu cầu bỏ qua các tệp cấu hình nano trong phiên này. Nếu bản nano đang dùng không hỗ trợ tùy chọn, kiểm tra `nano --help`; phần thao tác có thể thực hiện với ánh xạ hiện hành, nhưng cần đọc gợi ý trên màn hình.

Thực hiện:

1. Nhấn `Ctrl+W`, tìm `port = 8080`, Enter.
2. Đọc dòng được tìm và đến cuối dòng bằng End.
3. Xóa đúng bốn chữ số `8080`, nhập `9090`.
4. Tìm `log_level = info`, đến cuối dòng, xóa `info` và nhập `debug`.
5. Đọc lại toàn bộ năm dòng của tệp, kiểm tra không đổi các phần còn lại.
6. Nhấn `Ctrl+O`, kiểm tra đường dẫn `demo.conf`, Enter và đọc kết quả ghi.
7. Nhấn `Ctrl+X` sau khi ghi thành công.

Nếu nhập sai trước khi lưu, dùng hoàn tác hoặc sửa lại rồi đọc nội dung. Đừng thoát bằng cách đóng cửa sổ terminal khi chưa biết phần nào đã được ghi.

### 7.3. Lộ trình B: Vim

Mở tệp:

```bash
vim -- "$thu_muc_lab/demo.conf"
```

Thực hiện từ Normal mode; nhấn Esc trước mỗi chuỗi khi chưa chắc chế độ:

1. Gõ `:set number`, Enter để dễ quan sát dòng.
2. Gõ `:4`, Enter. Đối chiếu dòng hiện tại phải là `port = 8080`.
3. Nhấn `cc`, nhập `port = 9090`, rồi Esc.
4. Gõ `:5`, Enter. Đối chiếu dòng hiện tại phải là `log_level = info`.
5. Nhấn `cc`, nhập `log_level = debug`, rồi Esc.
6. Gõ `gg` để về đầu tệp và đọc lại năm dòng.
7. Gõ `:w`, Enter, kiểm tra thông báo ghi.
8. Gõ `:q`, Enter để thoát khi không còn thay đổi chưa lưu.

Các chuỗi như `:4` và `:w` là lệnh bên trong Vim, không gõ tại dấu nhắc Bash. Những từ `Esc` hoặc `Enter` trong hướng dẫn biểu thị phím bấm, không phải nội dung cần nhập vào tệp.

Nếu tệp trong môi trường của bạn có thêm dòng so với dữ liệu đã tạo, hãy tìm theo khóa bằng `/port` hoặc `/log_level` thay vì thay thế một dòng chỉ theo số thứ tự. Trong mọi trường hợp, xác nhận nội dung trước `cc`.

### 7.4. Kiểm tra ngoài trình soạn thảo

Trở về shell, xem tệp và phần chênh lệch:

```bash
cat -- "$thu_muc_lab/demo.conf"
diff -u -- "$thu_muc_lab/demo.conf.before" "$thu_muc_lab/demo.conf"
ma_diff=$?
printf 'Ma diff: %d\n' "$ma_diff"
```

Nội dung đích mong đợi:

```ini
# Tep thuc hanh, khong duoc dich vu nap
[server]
listen_address = 127.0.0.1
port = 9090
log_level = debug
```

Trong kết quả `diff -u`, các dòng nội dung thay đổi cần có dạng:

```diff
-port = 8080
-log_level = info
+port = 9090
+log_level = debug
```

Các dòng đầu chứa tên tệp, thời gian và các dòng ngữ cảnh cũng xuất hiện, không cần giống hệt giữa mọi máy. Dấu `-` chỉ nội dung phía bản trước, dấu `+` chỉ nội dung phía bản sau; chúng không phải ký tự được thêm vào `demo.conf`.

`diff` thường trả `0` khi không có khác biệt, `1` khi có khác biệt và giá trị lớn hơn `1` khi có lỗi. Trong bài này, có đúng thay đổi là điều mong đợi, nên mã `1` không phải thất bại chỉnh sửa. Nội dung chênh lệch mới cho biết thay đổi có đúng yêu cầu hay không. Quy ước này được nêu trong [hướng dẫn GNU diff](https://www.gnu.org/software/diffutils/manual/html_node/Invoking-diff.html).

### 7.5. Luyện bỏ thay đổi chưa lưu

Mở lại cùng tệp bằng editor đã chọn. Thêm một dòng thử nghiệm, chẳng hạn `temporary = yes`, nhưng **không ghi tệp**.

- Với nano, yêu cầu thoát rồi chọn thao tác bỏ thay đổi theo nhãn hiện trên màn hình. Nếu vô tình đi vào lời nhắc ghi, hủy lời nhắc trước khi chọn lại ý định đúng.
- Với Vim ở phiên một tệp này, nhấn Esc rồi `:q!`, Enter.

Sau khi trở về shell, chạy lại `cat` hoặc `diff`. Tệp phải vẫn ở trạng thái đã lưu với `port = 9090`, `log_level = debug`, không có dòng `temporary`. Nếu bạn đã lưu dòng thử, thao tác thoát không lưu sẽ không tự bỏ nó khỏi đĩa; cần chỉnh sửa hoặc phục hồi có chủ đích.

### 7.6. Dọn dữ liệu thực hành

Đóng editor trước. Khi biến còn trỏ đúng thư mục của bài:

```bash
rm -- "$thu_muc_lab/demo.conf" "$thu_muc_lab/demo.conf.before"
rmdir -- "$thu_muc_lab"
```

`rmdir` không xóa thư mục chứa thêm dữ liệu. Nếu editor tạo tệp sao lưu hoặc tệp khôi phục, kiểm tra tên và trạng thái phiên trước khi xử lý; không dùng xóa đệ quy để bỏ qua việc kiểm tra.

## 8. Xử lý các tình huống thường gặp

### Mở nhầm tệp mới

Một đường dẫn sai có thể đưa bạn vào bộ đệm trống với tên mới thay vì báo rằng “đây không phải cấu hình mong muốn”. Đừng dán toàn bộ cấu hình rồi ghi ngay. Kiểm tra đường dẫn, kiểu đối tượng và vị trí cấu hình có hiệu lực.

### Ghi thất bại vì quyền hoặc dung lượng

Thông báo như `Permission denied` hoặc không đủ không gian có nghĩa lần ghi chưa hoàn tất theo dự định. Giữ phiên editor nếu vẫn cần bảo toàn phần chỉnh, đọc lỗi và xác định cách lưu phù hợp. Nếu cần lưu phần công việc ra một tệp khác để tránh mất dữ liệu, chọn nơi có quyền ghi và bảo vệ nội dung nhạy cảm tương ứng.

`:w!` không vượt qua quyền hệ điều hành. Mở lại bằng quyền cao hơn cũng không phải câu trả lời mặc định cho mọi lỗi: tệp có thể thuộc hệ thống chỉ đọc, nằm sai mount hoặc không phải tệp được giao sửa.

### Vim báo có swap file

Cảnh báo swap có thể là dấu hiệu một phiên khác đang chỉnh cùng tệp hoặc một phiên trước kết thúc bất thường. Kiểm tra tên người dùng, máy và thông tin tiến trình trong cảnh báo. Đừng xóa swap trước khi biết có công việc chưa được khôi phục hay phiên đang hoạt động.

Khi cần khôi phục, Vim có cơ chế như `vim -r ten-tep`. Sau khôi phục, đọc lại và có thể ghi ra tên riêng để so sánh trước khi thay tệp chính. Tệp swap hỗ trợ khôi phục, không thay thế bản sao trước thay đổi. Xem [Vim recovery documentation](https://vimhelp.org/recover.txt.html).

### Dán văn bản làm sai thụt lề hoặc cấu trúc

Một đoạn dán có thể chứa Tab, khoảng trắng không mong muốn, ký tự xuống hàng hoặc dấu nháy khác định dạng. Xem diff sau khi lưu; nếu thay đổi nhiều hơn yêu cầu, sửa trước khi nạp vào ứng dụng. Không chuyển đổi toàn bộ encoding, kiểu xuống hàng hoặc thụt lề chỉ để giải quyết một ký tự sai.

### Có nhiều người hoặc công cụ cùng sửa

Trình soạn thảo có thể báo tệp đã đổi trên đĩa. Nếu tự động hóa quản lý cấu hình cũng sở hữu tệp, thao tác thủ công có thể bị ghi đè hoặc xung đột. Kiểm tra nguồn quản lý và các thay đổi khác trước khi ghi lại bộ đệm cũ lên phiên bản mới.

## 9. Từ tệp đã lưu đến cấu hình có hiệu lực

Với một tệp cấu hình thật, hoàn tất editor mới chỉ là một phần công việc. Cần xác định công cụ kiểm tra cú pháp của ứng dụng, nguồn cấu hình được kiểm tra và cơ chế nạp lại được hỗ trợ.

Một kết quả kiểm tra cú pháp thành công chưa bảo đảm dịch vụ sẽ có đúng hành vi nghiệp vụ: đường dẫn chứng chỉ có thể sai, địa chỉ chưa tồn tại hoặc quyền truy cập của tài khoản dịch vụ có thể thiếu. Vì vậy, sau bước kích hoạt phù hợp còn phải quan sát trạng thái và nhật ký liên quan.

Không mặc định mọi thay đổi cần `systemctl daemon-reload`. Lệnh đó liên quan việc systemd đọc lại cấu hình quản lý unit; nó không phải thao tác chung để mọi ứng dụng nạp lại tệp cấu hình của chính mình. `reload` và `restart` của một dịch vụ cũng khác nhau và còn phụ thuộc hỗ trợ của dịch vụ. Với hệ thống thật, chọn hành động dựa trên tài liệu và phạm vi đã được giao.

Nếu kiểm tra thất bại, giữ lại thông báo, xác định dòng sai và sửa trước khi kích hoạt. Nếu cấu hình đã được áp dụng nhưng gây lỗi, khôi phục bản phù hợp rồi kiểm tra và nạp lại theo cùng cơ chế. Một bản trước thay đổi, diff nhỏ và khả năng thoát editor rõ ràng giúp việc biên tập cấu hình trở thành thao tác có thể kiểm chứng và phục hồi.
