# Thư mục home, skeleton, shell mặc định và cấu hình hồ sơ

Khi tạo một tài khoản Linux, bạn đang thiết lập nhiều thành phần có liên hệ với nhau: bản ghi tài khoản chỉ ra thư mục home và shell đăng nhập; công cụ tạo tài khoản có thể dựng thư mục và chép cấu hình mẫu; sau đó shell chọn những tệp khởi động phù hợp với cách nó được gọi. Nhầm một trong các bước này dễ dẫn đến tình huống “đã sửa cấu hình nhưng không có tác dụng”.

Bài học dùng Ubuntu làm môi trường thực hành, tập trung vào Bash. Những quy tắc khởi động của Bash không tự áp dụng cho mọi shell khác. Phần quan sát có thể thực hiện bằng tài khoản hiện có; các bản ghi và cấu hình minh họa được cung cấp đầy đủ để bạn phân tích mà không cần sửa hệ thống.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Tìm home và shell được cấu hình cho một tài khoản, đồng thời phân biệt chúng với trạng thái của phiên hiện tại.
- Giải thích vai trò của `/etc/skel` và thời điểm nội dung mẫu được sao chép.
- Phân biệt login shell với non-login shell, interactive shell với non-interactive shell.
- Chọn đúng vị trí giữa `.profile`, `.bash_profile` và `.bashrc` cho một cấu hình.
- Hiểu sự khác nhau giữa thực thi tệp bằng một shell con và nạp tệp vào shell hiện tại.
- Chẩn đoán những lỗi thông dụng về home, shell mặc định, thứ tự nạp hồ sơ và môi trường kế thừa.

## 1. Home là thư mục được gán cho tài khoản

**Home directory**, thường gọi là thư mục nhà, là vị trí gắn với dữ liệu và cấu hình cá nhân của tài khoản. Người dùng thông thường hay có home tại `/home/<tên>`; root thường dùng `/root`. Đây là cách tổ chức phổ biến, không phải quy tắc bắt buộc cho mọi tài khoản. [hier(7)](https://man7.org/linux/man-pages/man7/hier.7.html)

Ví dụ bản ghi giả định:

```text
lan:x:1001:1001:Lan Nguyen:/home/lan:/bin/bash
```

Trong định dạng bảy trường của bản ghi người dùng:

- Trường thứ sáu, `/home/lan`, là thư mục home được khai báo.
- Trường thứ bảy, `/bin/bash`, là shell đăng nhập được khai báo.

Hai trường này là dữ liệu tài khoản. Chúng không chứng minh thư mục đang tồn tại, shell đang chạy trong terminal là Bash, hoặc tài khoản đã được phép đăng nhập qua mọi dịch vụ. [passwd(5)](https://man7.org/linux/man-pages/man5/passwd.5.html)

Home cũng có thể nằm trên một hệ thống tệp riêng hoặc một nguồn lưu trữ dùng chung. Một tài khoản dịch vụ có thể khai báo đường dẫn dưới `/var/lib`, hoặc một đường dẫn không dùng làm môi trường làm việc tương tác. Vì vậy, hãy tra cứu bản ghi thực tế thay vì ghép chuỗi `/home/` với tên tài khoản để suy ra.

### Phân biệt home, thư mục hiện tại và ký hiệu `~`

Trong một shell:

| Khái niệm | Ý nghĩa | Cách quan sát |
|---|---|---|
| Home trong bản ghi tài khoản | Giá trị được cấu hình trong cơ sở dữ liệu người dùng | `getent passwd "<tên-tài-khoản>"` |
| Biến `HOME` | Giá trị môi trường mà tiến trình hiện tại đang sử dụng | `printf '%s\n' "$HOME"` |
| Thư mục làm việc hiện tại | Nơi các đường dẫn tương đối được xét từ đó | `pwd` |
| `~` trong Bash | Cú pháp được shell mở rộng, thường thành home của người dùng hiện tại khi không kèm tên | `printf '%s\n' ~` |

Di chuyển sang `/tmp` không làm home đổi thành `/tmp`. Tương tự, việc đổi trường home trong dữ liệu tài khoản không tự làm tất cả các tiến trình đang chạy đổi môi trường hoặc thư mục làm việc.

Khi cần đưa đường dẫn home vào một đối số có dấu ngoặc kép, dùng `"$HOME/.profile"`. Chuỗi `"~/.profile"` giữ nguyên dấu `~` trong Bash, nên không phải cách thay thế tương đương.

## 2. Trong home có dữ liệu, cấu hình và trạng thái ứng dụng

Home không chỉ chứa các thư mục tài liệu. Những tên bắt đầu bằng dấu chấm thường bị ẩn trong cách liệt kê mặc định, nhưng vẫn là tệp hoặc thư mục bình thường.

Ví dụ minh họa:

```text
/home/lan/
├── Documents/
├── projects/
├── .profile
├── .bashrc
├── .bash_logout
├── .config/
├── .local/
└── .cache/
```

Không phải máy nào cũng có đúng cây này. Dùng `ls -la` để quan sát các tên ẩn, thay vì kết luận home trống khi chỉ chạy `ls`.

Với ứng dụng tuân theo XDG Base Directory Specification, các vị trí mặc định thường bao gồm `$HOME/.config` cho cấu hình, `$HOME/.local/share` cho dữ liệu và `$HOME/.cache` cho bộ nhớ đệm khi các biến XDG tương ứng chưa được đặt hoặc rỗng. Đây là quy ước của ứng dụng tuân theo đặc tả, không phải lời khẳng định mọi chương trình đều dùng các đường dẫn đó. [XDG Base Directory Specification](https://specifications.freedesktop.org/basedir/latest/)

Các thư mục cấu hình ứng dụng cũng không tự trở thành tệp khởi động shell. Bash không quét toàn bộ home để tìm mọi tệp có chữ “config”; nó đọc những đường dẫn được quy định bởi chế độ khởi động và những lệnh nạp tệp bên trong cấu hình.

### Quyền sở hữu và quyền truy cập của home

Thông thường, tài khoản sử dụng home cần có quyền phù hợp để đọc cấu hình và ghi dữ liệu của mình. Một thư mục có đúng tên nhưng do tài khoản khác sở hữu vẫn có thể gây lỗi khi đăng nhập hoặc khi ứng dụng lưu cấu hình.

Quan sát bằng số giúp tránh nhầm tên:

```bash
id
ls -ldn "$HOME"
stat -c 'path=%n mode=%a uid=%u gid=%g' "$HOME"
```

Không áp dụng suy luận “mọi tệp trong home đều phải có cùng mode”. Quyền của thư mục home, tệp cấu hình, thư mục dữ liệu và tệp thực thi có mục đích khác nhau.

Trong tài liệu `adduser.conf` của Ubuntu 26.04 LTS, `DIR_MODE` cho home mới của người dùng không phải hệ thống mặc định là `0700`. Đây là mặc định của công cụ trong phiên bản đó, có thể được cấu hình; nó không chứng minh mọi home trên máy đang dùng đều là `0700`. [adduser.conf(5), Ubuntu 26.04 LTS](https://manpages.ubuntu.com/manpages/resolute/man5/adduser.conf.5.html)

## 3. Skeleton là mẫu để khởi tạo home

**Skeleton directory** là thư mục chứa bộ tệp mẫu cho home mới. Trên Ubuntu, vị trí thường dùng là `/etc/skel`. Các tệp mẫu thường bao gồm một số dotfile như `.profile` và `.bashrc`.

Khi tạo người dùng thông thường theo cấu hình phù hợp, `adduser` có thể tạo home và chép tệp mẫu từ skeleton. Những tùy chọn như không tạo home, đường dẫn được chỉ định riêng hoặc chế độ tạo tài khoản hệ thống có thể làm hành vi khác đi. [adduser(8), Ubuntu 26.04 LTS](https://manpages.ubuntu.com/manpages/resolute/man8/adduser.8.html)

Sơ đồ vòng đời:

```text
Bộ mẫu tại /etc/skel
        |
        | công cụ chép khi khởi tạo home
        v
Bản sao trong /home/lan
        |
        | người dùng và ứng dụng tiếp tục thay đổi
        v
Cấu hình riêng của tài khoản lan
```

Điểm cần nhớ là **bản sao**, không phải một liên kết đồng bộ bắt buộc với bộ mẫu.

### Thay đổi skeleton không tự cập nhật người dùng đã có

Giả sử:

1. Ngày đầu, `/etc/skel/.profile` có cấu hình phiên bản 1.
2. Quản trị viên tạo home cho Lan từ bộ mẫu đó.
3. Ngày sau, quản trị viên sửa skeleton thành phiên bản 2.
4. Một tài khoản mới được tạo từ bộ mẫu phiên bản 2.

Lan vẫn giữ bản sao cũ, cùng mọi chỉnh sửa riêng đã thực hiện. Việc đăng xuất rồi đăng nhập lại không tự chép đè skeleton lên home của Lan.

Để thay đổi một chính sách cho người dùng đã tồn tại, cần một cơ chế triển khai riêng và xem xét những cấu hình cá nhân đang có. Skeleton chủ yếu giải quyết trạng thái ban đầu, không thay thế quản lý cấu hình sau khi tài khoản đã được sử dụng.

### Quan sát skeleton trên máy

```bash
ls -la /etc/skel
```

Có thể đọc từng tệp mẫu để hiểu cấu hình ban đầu:

```bash
sed -n '1,160p' /etc/skel/.profile
sed -n '1,160p' /etc/skel/.bashrc
```

Nếu một tệp không tồn tại, ghi nhận đúng kết quả. Nội dung và số lượng tệp có thể khác theo phiên bản, gói phần mềm và cấu hình quản trị.

Không dùng mẫu chép `/etc/skel/*` rồi cho rằng đã lấy đủ mọi dotfile: dấu `*` mặc định trong Bash không khớp các tên bắt đầu bằng dấu chấm. Công cụ tạo tài khoản có logic riêng để dựng home; không nên thay thế toàn bộ quy trình bằng một phép chép thủ công thiếu kiểm tra.

## 4. Những mặc định nào quyết định home và shell mới?

Với `adduser` trên Ubuntu, các tùy chọn trong `/etc/adduser.conf` liên quan đến bài này gồm:

| Tùy chọn | Vai trò |
|---|---|
| `DHOME` | Thư mục cơ sở để tạo home |
| `DSHELL` | Shell đăng nhập mặc định cho trường hợp sử dụng tương ứng |
| `SKEL` | Nguồn tệp mẫu |
| `DIR_MODE` | Mode cho home mới của người dùng không phải hệ thống |
| `SKEL_IGNORE_REGEX` | Mẫu tên tệp bị bỏ qua khi chép skeleton |

Tài liệu Ubuntu 26.04 LTS mô tả các mặc định `DHOME=/home`, `DSHELL=/bin/bash` và `SKEL=/etc/skel`. Giá trị thực tế còn phụ thuộc cấu hình và tùy chọn của lần tạo tài khoản. [adduser.conf(5)](https://manpages.ubuntu.com/manpages/resolute/man5/adduser.conf.5.html)

Cần phân biệt ba thời điểm:

| Thay đổi | Thời điểm thường tác động | Điều không tự xảy ra |
|---|---|---|
| Đổi mặc định tạo tài khoản | Những lần tạo tài khoản về sau có sử dụng mặc định đó | Không tự đổi shell hoặc home của mọi tài khoản cũ |
| Đổi bộ skeleton | Những lần khởi tạo home dùng bộ mẫu mới | Không tự ghi đè cấu hình cá nhân đã có |
| Đổi hồ sơ của một người dùng | Lần tệp đó được nạp lại theo đường khởi động phù hợp | Không tự thay môi trường của mọi tiến trình đang chạy |

`adduser` và `useradd` cũng không có mọi hành vi mặc định giống nhau. Với `useradd`, việc có tạo home hay không còn phụ thuộc các cờ như `-m`, `-M` và cấu hình liên quan. Có một bản ghi người dùng không đồng nghĩa home đã được dựng và chép đủ tệp mẫu. [useradd(8)](https://man7.org/linux/man-pages/man8/useradd.8.html)

Tương tự, đổi trường home và di chuyển dữ liệu là hai thao tác cần phân biệt. Tài liệu `usermod` tách việc đặt đường dẫn home mới bằng `-d` khỏi việc di chuyển nội dung đi kèm `-m`. Khi vận hành thật còn phải xét các phiên đang dùng, quyền sở hữu, điểm gắn lưu trữ và đường dẫn ứng dụng. [usermod(8)](https://man7.org/linux/man-pages/man8/usermod.8.html)

Bài này chỉ quan sát và giải thích các lớp cấu hình; không yêu cầu tạo hoặc di chuyển home thật.

## 5. Shell mặc định khác shell đang chạy

**Login shell được cấu hình** là chương trình được ghi trong trường shell của tài khoản. **Shell đang chạy** là tiến trình cụ thể mà bạn đang dùng ở thời điểm quan sát. Hai giá trị có thể khác nhau.

Ví dụ:

- Tài khoản khai báo `/bin/bash`.
- Trong terminal, người dùng chủ động chạy một shell khác đã cài.
- Hoặc ứng dụng terminal được cấu hình để chạy một chương trình cụ thể.
- Hoặc một script chọn trình thông dịch qua dòng shebang và cách gọi script.

Do đó, đổi shell mặc định không biến một tiến trình shell đã chạy thành chương trình khác.

### Kiểm tra dữ liệu tài khoản

```bash
getent passwd "$(id -u)"
```

Đọc trường cuối của kết quả. Ví dụ giả định:

```text
lan:x:1001:1001:Lan Nguyen:/home/lan:/bin/bash
```

### Quan sát tiến trình trong terminal

Trong phiên shell đang sử dụng:

```bash
printf 'SHELL=%s\n' "$SHELL"
printf 'argv0=%s\n' "$0"
ps -p "$$" -o pid=,comm=,args=
```

`$SHELL` thường biểu diễn shell đăng nhập trong môi trường phiên. Nó không phải phép hỏi trực tiếp nhân Linux “tiến trình hiện tại là chương trình nào”. `$0` giúp quan sát cách shell được gọi nhưng cũng không nên dùng một mình như chứng cứ tuyệt đối. Dòng `ps` cung cấp thêm thông tin tiến trình để đối chiếu.

Nếu đang ở Bash, có thể xem phiên bản:

```bash
printf 'BASH_VERSION=%s\n' "$BASH_VERSION"
```

Không chạy các lệnh Bash riêng như `shopt` rồi kết luận máy hỏng nếu shell hiện tại là một chương trình khác.

### Đổi login shell khi có nhu cầu thực tế

Lệnh `chsh` thay đổi shell đăng nhập của tài khoản. Người dùng thông thường chỉ được đổi shell của chính mình theo chính sách hệ thống; đường dẫn shell hợp lệ thường phải có trong `/etc/shells`. [chsh(1), Ubuntu 26.04 LTS](https://manpages.ubuntu.com/manpages/resolute/man1/chsh.1.html)

Quan sát danh sách trước:

```bash
cat /etc/shells
```

Ví dụ cú pháp thao tác, chỉ dùng khi bạn thực sự muốn đổi và đã xác nhận `/bin/bash` là đường dẫn hợp lệ trên máy:

```bash
chsh -s /bin/bash
```

Đây là lệnh thay đổi cấu hình tài khoản, không phải một bước cần thiết của phần thực hành chỉ đọc. Sau thay đổi, tra lại bản ghi và kiểm tra trong một phiên mới phù hợp. Không kỳ vọng terminal cũ tự khởi động lại; cũng không tự thêm đường dẫn không tồn tại vào `/etc/shells` để làm lệnh vượt qua kiểm tra. Vai trò của danh sách shell được mô tả trong [shells(5)](https://manpages.ubuntu.com/manpages/resolute/man5/shells.5.html).

## 6. Bash có hai cặp chế độ độc lập

Có hai câu hỏi riêng:

1. Shell có phải **login shell** không?
2. Shell có phải **interactive shell** không?

**Interactive** nghĩa là shell được chạy theo chế độ tương tác. **Login** là một thuộc tính của cách Bash được gọi, chẳng hạn dùng `--login`; nó không có nghĩa mọi lệnh chỉ được chạy sau một lần gõ mật khẩu.

Ví dụ minh họa:

| Cách khởi chạy | Login? | Interactive? |
|---|---|---|
| `bash` trong terminal đang có đầu vào và đầu ra lỗi gắn với terminal | Không, theo cách gọi thông thường | Có |
| `bash -l` trong terminal tương tác | Có | Có |
| `bash -c 'printf "hello\n"'` | Không | Không |
| `bash --login -c 'printf "hello\n"'` | Có | Không |
| `bash -i -c 'printf "hello\n"'` | Không nếu không yêu cầu login | Có |

Một ứng dụng terminal có thể cấu hình mở login shell. Một kết nối SSH có thể mở phiên tương tác hoặc chạy một lệnh từ xa. Vì vậy, tên ứng dụng hay cách kết nối chưa thay thế được việc kiểm tra chế độ thực tế. Cách Bash nhận biết và khởi tạo shell được mô tả trong [bash(1)](https://man7.org/linux/man-pages/man1/bash.1.html).

### Kiểm tra trong chính phiên Bash đang xét

```bash
case $- in
    *i*) printf '%s\n' 'interactive=yes' ;;
    *)   printf '%s\n' 'interactive=no' ;;
esac

if shopt -q login_shell; then
    printf '%s\n' 'login=yes'
else
    printf '%s\n' 'login=no'
fi
```

Chữ `i` trong `$-` cho biết trạng thái tương tác của Bash. `shopt -q login_shell` kiểm tra trạng thái login của phiên Bash đó.

Hãy chạy đoạn kiểm tra ngay trong phiên cần chẩn đoán. Nếu đặt nó vào một script rồi chạy bằng `bash script.sh`, bạn đang đo shell dùng để chạy script, không còn đo trực tiếp shell cha trong terminal.

## 7. Bash chọn tệp hồ sơ theo cách nào?

Đối với Bash được gọi theo chế độ thông thường, cần phân biệt các nhánh sau. Tệp được nạp có thể tiếp tục dùng lệnh `.` hoặc `source` để nạp tệp khác.

### Login shell: chọn tệp cá nhân đầu tiên phù hợp

Sau `/etc/profile`, Bash tìm lần lượt:

```text
~/.bash_profile
        |
        | nếu không có tệp tồn tại và đọc được ở vị trí trên
        v
~/.bash_login
        |
        | nếu vẫn chưa tìm được
        v
~/.profile
```

Bash đọc tệp cá nhân **đầu tiên tồn tại và đọc được** trong thứ tự đó. Nó không tự ghép cả ba tệp thành một hồ sơ lớn. Quy tắc áp dụng cho interactive login shell và cho Bash non-interactive được gọi với `--login`; `--noprofile` có thể bỏ qua việc tự đọc các profile này. [GNU Bash Reference Manual, Bash Startup Files](https://www.gnu.org/software/bash/manual/bash.pdf)

Ví dụ, nếu `.bash_profile` tồn tại và đọc được, `.profile` không được Bash tự chọn ở nhánh này. Tuy nhiên, chính `.bash_profile` có thể chủ động nạp `.profile` bằng một lệnh bên trong; đó là quan hệ do nội dung tệp tạo ra.

### Interactive non-login shell: nhánh `.bashrc`

Trên Bash được đóng gói cho Ubuntu, nhánh tương tác không phải login đọc cấu hình hệ thống `/etc/bash.bashrc` và cấu hình cá nhân `~/.bashrc` theo hành vi được tài liệu gói mô tả. Các tùy chọn như `--norc` hoặc `--rcfile` có thể thay đổi việc nạp tệp. [bash(1), Ubuntu 26.04 LTS](https://manpages.ubuntu.com/manpages/resolute/man1/bash.1.html)

Đây là lý do alias đặt trong `.bashrc` thường xuất hiện ở terminal mới, còn một thay đổi chỉ nằm trong `.profile` chưa chắc được chạy lại khi chỉ mở thêm một cửa sổ terminal.

### Non-interactive shell thông thường

Khi chạy một script bằng `bash script.sh` theo cách thông thường, đừng kỳ vọng Bash tự đọc `.profile` hoặc `.bashrc` giống terminal. Bash có cơ chế `BASH_ENV` cho khởi động không tương tác. Ngoài ra có những trường hợp đặc biệt, chẳng hạn Bash nhận biết được việc được daemon từ xa gọi và đọc `.bashrc`. Vì vậy, quy tắc “non-interactive không bao giờ đọc bashrc” cũng quá tuyệt đối.

Đối với script và tác vụ tự động, hãy khai báo rõ các giá trị cần thiết hoặc dùng cơ chế môi trường của nơi khởi chạy. Không dựa vào một alias cá nhân chỉ vì lệnh đó chạy được khi bạn gõ trong terminal.

### Tóm tắt nhánh khởi động

| Trường hợp Bash | Đường tự nạp chính cần nhớ |
|---|---|
| Login | `/etc/profile`, rồi tệp cá nhân đầu tiên phù hợp trong ba tệp profile |
| Interactive non-login trên Ubuntu | `/etc/bash.bashrc` và `~/.bashrc`, nếu không bị tùy chọn khởi động thay đổi |
| Non-interactive thông thường | Môi trường được truyền vào; cơ chế `BASH_ENV` nếu áp dụng |
| Tệp được nạp tiếp bằng lệnh bên trong | Phụ thuộc nội dung cấu hình thực tế |

Trên Ubuntu, `/etc/profile` có thể nạp thêm cấu hình khác, chẳng hạn các tệp dưới `/etc/profile.d`. Cần đọc chuỗi lệnh thật trên máy; đừng hiểu rằng Bash có một bước độc lập tự động quét mọi tệp trong `/etc/profile.d` bất kể nội dung `/etc/profile`.

## 8. Chọn vị trí cấu hình theo mục đích

| Nhu cầu | Vị trí thường phù hợp | Điều cần xét |
|---|---|---|
| Biến môi trường cá nhân cho phiên đăng nhập kiểu Bourne | `~/.profile` hoặc hồ sơ login được tổ chức để nạp nó | Có tệp ưu tiên cao hơn làm `.profile` bị bỏ qua không? |
| Alias, hàm tiện ích và giao diện cho Bash tương tác | `~/.bashrc` | Phần cấu hình có chạy trong ngữ cảnh không tương tác không? |
| Khởi tạo login dành riêng cho Bash | `~/.bash_profile` | Có cần chủ động nạp `.profile` để giữ cấu hình đang có không? |
| Mẫu ban đầu cho home mới | Skeleton được công cụ tạo tài khoản cấu hình | Người dùng cũ không tự được cập nhật |
| Chính sách shell ở mức toàn hệ thống | Những tệp hệ thống được chuỗi khởi động thực tế nạp | Phạm vi ảnh hưởng nhiều người dùng |
| Môi trường của dịch vụ hoặc tác vụ tự động | Cấu hình của chính dịch vụ, bộ lập lịch hoặc chương trình chạy tác vụ | Không giả định hồ sơ terminal cá nhân sẽ được đọc |

Các mục như `.profile` và `.bashrc` là mã shell được thực thi khi được nạp. Một lệnh chậm, một phép đọc bàn phím hoặc một lỗi cú pháp trong đó có thể ảnh hưởng mọi lần khởi động theo đường nạp tương ứng.

Đừng dùng `/etc/skel` như nơi sửa gấp cấu hình cho một người dùng đang tồn tại, cũng đừng sửa tệp hệ thống chỉ để thay alias cá nhân. Vị trí cấu hình nên khớp với đối tượng và thời điểm bạn muốn tác động.

## 9. Ví dụ tổ chức hồ sơ cá nhân

Các đoạn sau minh họa cách tổ chức, không phải yêu cầu ghi đè các tệp đang có. Một home thực tế có thể đã chứa nhiều cấu hình cần giữ lại.

### Môi trường đăng nhập trong `.profile`

Một ví dụ đơn giản:

```sh
# ~/.profile
export LEARNING_STAGE='local'

if [ -n "${BASH_VERSION-}" ] && [ -r "$HOME/.bashrc" ]; then
    . "$HOME/.bashrc"
fi
```

Dòng đầu đặt một biến môi trường cho tiến trình hiện tại và các chương trình con được khởi chạy với môi trường đó. Đoạn sau chỉ nạp `.bashrc` khi đang ở Bash và tệp đọc được.

Cách viết `.profile` bằng cú pháp kiểu POSIX giúp hạn chế việc vô tình phụ thuộc vào các tính năng riêng của Bash khi một thành phần khác nạp tệp bằng shell kiểu Bourne. Không đưa mảng Bash hoặc `[[ ... ]]` vào một hồ sơ mà bạn dự định dùng với `sh`.

Đây là một cách tổ chức có chủ đích; không có quy tắc buộc mọi hệ thống phải có đúng nội dung này. Trước khi bổ sung, đọc tệp hiện tại để tránh nạp `.bashrc` hai lần.

### Cấu hình tương tác trong `.bashrc`

Ví dụ:

```bash
# ~/.bashrc
case $- in
    *i*) ;;
    *) return ;;
esac

alias ll='ls -alF'

learning_info() {
    printf 'home=%s\n' "$HOME"
}
```

Guard ở đầu cho phép các cấu hình tương tác phía sau chỉ chạy trong Bash tương tác. Khi tệp được nạp vào một shell không tương tác, `return` kết thúc việc nạp tệp đó. Không thay nó tùy tiện bằng `exit`: `exit` có thể kết thúc chính shell đang nạp cấu hình.

Alias và hàm trên phục vụ thao tác trong terminal. Một script tự động nên gọi lệnh và khai báo hàm cần thiết của riêng mình, thay vì giả định alias cá nhân đã có sẵn.

Vị trí của guard có ý nghĩa. Nếu muốn một đoạn cấu hình nào đó cũng chạy trong một ngữ cảnh không tương tác đặc biệt, cần tổ chức đoạn đó có chủ đích; không chỉ chép thêm dòng xuống cuối tệp rồi cho rằng nó luôn được thực hiện.

### Khi đã dùng `.bash_profile`

Nếu bạn chọn giữ `.profile` làm nơi chứa cấu hình môi trường chung nhưng đã có `.bash_profile`, tệp ưu tiên cao hơn có thể chủ động nạp nó:

```sh
# ~/.bash_profile
if [ -r "$HOME/.profile" ]; then
    . "$HOME/.profile"
fi
```

Khi đó đường nạp trong một phiên Bash login tương tác có thể là:

```text
Bash chọn .bash_profile
        |
        v
.bash_profile chủ động nạp .profile
        |
        v
.profile nhận biết Bash và nạp .bashrc
        |
        v
.bashrc nhận biết interactive và đặt alias/hàm
```

Đừng đồng thời để `.bashrc` nạp ngược lại `.profile` trong cách tổ chức trên. Hai tệp gọi lẫn nhau có thể tạo vòng lặp. Cũng không cần tạo một `.bash_profile` mới chỉ vì nhìn thấy tên đó trong hướng dẫn; một tệp mới nhưng rỗng có thể làm `.profile` đang hoạt động bị bỏ qua ở nhánh tự chọn của Bash.

## 10. Thực thi tệp và nạp tệp là hai việc khác nhau

Giả sử có tệp `profile-demo.sh` chứa:

```sh
export LEARNING_STAGE='demo'
```

So sánh:

| Cách gọi | Nơi mã được thực hiện | Ảnh hưởng đến biến của shell gọi lệnh |
|---|---|---|
| `bash profile-demo.sh` | Một tiến trình Bash con | Không tự sửa môi trường của shell cha |
| `. ./profile-demo.sh` | Ngữ cảnh shell hiện tại | Có thể thay đổi trực tiếp biến và trạng thái shell hiện tại |
| `source ./profile-demo.sh` trong Bash | Tương đương mục đích nạp bằng `.` | Có thể thay đổi trực tiếp shell hiện tại |

Lệnh `.` là cơ chế nạp lệnh từ tệp vào shell hiện tại, được mô tả trong tài liệu shell như [dash(1)](https://man7.org/linux/man-pages/man1/dash.1.html). `source` là cách gọi được Bash hỗ trợ; không phải tên lệnh cần giả định tồn tại trong mọi shell.

Vì tệp được nạp là mã chạy trong phiên hiện tại, nó có thể làm nhiều hơn đặt biến: đổi thư mục làm việc, định nghĩa hàm, sửa alias hoặc kết thúc phiên nếu có lệnh tương ứng. Chỉ nạp tệp có nội dung bạn hiểu và tin cậy.

Với hồ sơ cá nhân đã được kiểm tra, cú pháp nạp lại có thể là:

```bash
. "$HOME/.profile"
```

Hoặc với cấu hình Bash tương tác:

```bash
. "$HOME/.bashrc"
```

Đây là thao tác thực thi cấu hình, không còn là quan sát chỉ đọc. Không chạy hai lệnh liên tiếp một cách máy móc: nếu `.profile` đã nạp `.bashrc` thì lệnh thứ hai có thể làm cùng đoạn cấu hình chạy thêm lần nữa.

### Nạp lại không tương đương một phiên đăng nhập mới

Một hồ sơ có thể bổ sung đường dẫn, khởi động tiến trình hoặc nối thêm nội dung vào biến. Nạp lại nhiều lần có thể tạo tác dụng lặp nếu mã không được thiết kế để chạy lặp an toàn.

Ngoài ra, nạp `.profile` không tự đổi phiên thành login shell. Nó chỉ thực hiện những lệnh nằm trong tệp theo trạng thái shell hiện tại.

Nếu muốn đánh giá chính xác đường khởi động của một phiên mới, hãy mở đúng loại phiên cần thử và quan sát lại. Giữ phiên đang dùng mở trong lúc kiểm tra giúp bạn còn môi trường để sửa hoặc khôi phục cấu hình nếu phiên mới gặp lỗi.

## 11. Môi trường được kế thừa, không được phát đến mọi tiến trình

`export` đưa biến vào môi trường được truyền cho chương trình con. Khi một tiến trình con được tạo, nó nhận bản sao môi trường từ tiến trình cha; nó không có một liên kết môi trường tự đồng bộ về sau. [environ(7)](https://man7.org/linux/man-pages/man7/environ.7.html)

Ví dụ khái niệm:

```text
Phiên đăng nhập đã có LEARNING_STAGE=local
        |
        +--> Terminal A nhận bản sao môi trường
        |        |
        |        +--> Chương trình khởi chạy từ A nhận môi trường của A
        |
        +--> Ứng dụng B nhận bản sao môi trường khác tại lúc được tạo
```

Nếu bạn sửa biến trong Terminal A, ứng dụng B đang chạy không tự nhận giá trị mới. Việc mở một shell con cũng không sửa ngược biến của shell cha.

Điều này giải thích hai tình huống dễ nhầm:

- Script có thể thấy một biến do cha truyền vào dù nó không tự đọc `.profile`.
- Ứng dụng đã mở từ trước có thể giữ giá trị cũ dù bạn vừa nạp lại `.profile` trong một terminal.

Với phiên đồ họa, thành phần quản lý phiên và ứng dụng terminal tham gia vào đường truyền môi trường. Không nên khẳng định mọi ứng dụng đồ họa đều tự đọc `.bashrc`. Cần xác định ứng dụng được khởi chạy từ đâu và phiên đã được tạo trước hay sau thay đổi.

### `/etc/environment` không phải một script Bash

Một cơ chế khác là cấu hình môi trường do PAM xử lý. Tài liệu `pam_env` mô tả `/etc/environment` theo các cặp `KEY=VALUE`, tùy cấu hình có thể được đọc hoặc không. Đừng đặt alias, hàm shell hay lệnh thay thế `$(...)` vào đó rồi kỳ vọng Bash sẽ thực thi chúng. [pam_env(8), Ubuntu 26.04 LTS](https://manpages.ubuntu.com/manpages/resolute/man8/pam_env.8.html)

Tệp này cũng không phải cách tự động thay đổi môi trường của tất cả tiến trình đang chạy. Việc một tệp được dùng khi mở phiên phải được phân biệt với việc dữ liệu đã được truyền đến một tiến trình cụ thể.

Dịch vụ do trình quản lý dịch vụ khởi chạy có cơ chế môi trường riêng. Đặt biến vào hồ sơ của người vận hành không bảo đảm dịch vụ hệ thống nhận được nó; phải cấu hình tại đúng nơi dịch vụ sử dụng.

## 12. Quy trình thay đổi hồ sơ có thể kiểm chứng

Khi có một nhu cầu cấu hình thật, thực hiện theo trình tự sau:

1. Xác định tài khoản, home, shell hiện tại và chế độ của phiên cần tác động.
2. Đọc chuỗi tệp đang được nạp, bao gồm quan hệ nạp thêm bên trong các tệp.
3. Chọn tệp đúng phạm vi; giữ một bản sao riêng có tên không trùng của tệp trước khi chỉnh.
4. Chỉ thay đổi phần cần thiết và kiểm tra cú pháp bằng trình thông dịch tương ứng.
5. Thử trong một phiên mới đúng loại, đồng thời giữ phiên cũ để đối chiếu.
6. Kiểm tra cả giá trị mong muốn và những tác dụng phụ dễ thấy như thông báo lỗi, khởi động chậm hoặc nội dung bị in thêm.

Các lệnh kiểm tra cú pháp, chỉ áp dụng với tệp đang tồn tại:

```bash
bash -n "$HOME/.bashrc"
bash -n "$HOME/.bash_profile"
```

Nếu `.profile` được viết theo cú pháp dùng với `sh`, có thể kiểm tra bằng:

```sh
sh -n "$HOME/.profile"
```

Tùy chọn kiểm tra cú pháp không chứng minh đường nạp sẽ đi qua tệp, biến có giá trị như mong muốn hoặc mọi lệnh bên trong đều chạy thành công. Một tên chương trình chưa cài, một đường dẫn không tồn tại hay một tệp được nạp động vẫn cần được quan sát theo ngữ cảnh thực thi.

### Thử Bash không tự đọc profile và rc

Trong terminal đang dùng, một công cụ hỗ trợ điều tra là:

```bash
bash --noprofile --norc
```

Đây là một Bash con tương tác khi được chạy từ terminal theo cách thông thường, bỏ qua việc tự đọc các profile và rc tương ứng. Có thể dùng nó để phân biệt lỗi trong tệp khởi động với vấn đề khác. Dùng `exit` để rời shell con khi đã xong.

Không gọi đó là “môi trường hoàn toàn sạch”: shell con vẫn kế thừa các biến môi trường từ nơi khởi chạy. Các tùy chọn này cũng không đảo ngược tác dụng của cấu hình đã chạy trong shell cha.

## 13. Thực hành quan sát trên Ubuntu

Mục tiêu của phần này là thu thập bằng chứng, không thay đổi home, shell hoặc hồ sơ thật. Dùng tài khoản hiện tại; không cần `sudo` trong môi trường thông thường.

### Bước 1: đối chiếu dữ liệu tài khoản và trạng thái phiên

```bash
id
getent passwd "$(id -u)"
printf 'HOME=%s\n' "$HOME"
printf 'SHELL=%s\n' "$SHELL"
pwd
ps -p "$$" -o pid=,comm=,args=
```

Ghi lại:

- Home và shell trong bản ghi tài khoản.
- Giá trị `HOME` và `SHELL` của phiên.
- Thư mục làm việc hiện tại.
- Tên và đối số của tiến trình shell.

Nếu các giá trị khác nhau, giữ lại sự khác biệt. Đừng sửa bản ghi tài khoản chỉ để buộc mọi dòng trông giống nhau.

### Bước 2: xác định chế độ nếu đang ở Bash

Chạy ngay trong phiên đó:

```bash
printf 'BASH_VERSION=%s\n' "$BASH_VERSION"

case $- in
    *i*) printf '%s\n' 'interactive=yes' ;;
    *)   printf '%s\n' 'interactive=no' ;;
esac

if shopt -q login_shell; then
    printf '%s\n' 'login=yes'
else
    printf '%s\n' 'login=no'
fi
```

Nếu phiên hiện tại không phải Bash, ghi nhận điều đó và không dùng kết quả từ một Bash khác để thay thế cho trạng thái của phiên đang xét.

### Bước 3: xem những hồ sơ cá nhân nào tồn tại

Trong Bash:

```bash
for profile_file in \
    "$HOME/.bash_profile" \
    "$HOME/.bash_login" \
    "$HOME/.profile" \
    "$HOME/.bashrc" \
    "$HOME/.bash_logout"
do
    if [ -e "$profile_file" ] || [ -L "$profile_file" ]; then
        ls -l -- "$profile_file"
    else
        printf 'missing: %s\n' "$profile_file"
    fi
done
```

Sau khi biết tệp nào có thật, đọc các tệp liên quan. Ví dụ:

```bash
sed -n '1,160p' "$HOME/.profile"
sed -n '1,160p' "$HOME/.bashrc"
```

Nếu tệp dài hơn phạm vi được in, cần đọc tiếp phần còn lại trước khi kết luận về toàn bộ chuỗi nạp. Tìm những lệnh `.` hoặc `source` và guard kiểm tra tương tác. Bước này đọc nội dung tệp; không dùng `source` để “xem” cấu hình.

Nếu có `.bash_profile` hoặc `.bash_login` đọc được, hãy ưu tiên xem nó vì nó có thể đứng trước `.profile` trong nhánh login.

### Bước 4: đối chiếu skeleton và cấu hình riêng

```bash
ls -la /etc/skel
ls -ldn "$HOME"
```

Bạn có thể so sánh một tệp mẫu với bản riêng nếu cả hai tồn tại:

```bash
diff -u -- /etc/skel/.profile "$HOME/.profile"
```

Kết quả khác nhau không tự có nghĩa một bản sai. Người dùng có thể đã sửa cấu hình, bộ mẫu có thể đã thay đổi, hoặc home được dựng bằng nguồn mẫu khác.

### Bước 5: giải thích kết quả bằng đường nạp

Từ các quan sát, trả lời:

1. Phiên đang dùng có thực sự là Bash không?
2. Nó thuộc nhánh login hay non-login, interactive hay non-interactive?
3. Bash sẽ tự chọn tệp cá nhân nào theo các tệp đang có?
4. Tệp đó có nạp thêm `.bashrc` hoặc tệp nào khác không?
5. Giá trị bạn đang thấy có thể được kế thừa từ môi trường cha không?
6. Sự khác nhau giữa skeleton và home có lý do hợp lệ nào?

Hoàn thành khi bạn giải thích được các quan sát bằng cấu hình thực tế của máy, không cần home có đúng các tệp hoặc giá trị như ví dụ.

## 14. Bài tập: tệp ưu tiên làm cấu hình bị bỏ qua

### Dữ kiện

Đây là một tình huống giả định độc lập, không yêu cầu sửa các tệp thật.

Tài khoản Lan có home `/home/lan` và shell `/bin/bash`. Cả ba tệp dưới đây đều tồn tại, đọc được.

`~/.bash_profile`:

```sh
export LEARNING_STAGE='profile-first'
```

`~/.profile`:

```sh
export LEARNING_STAGE='profile-fallback'

if [ -n "${BASH_VERSION-}" ] && [ -r "$HOME/.bashrc" ]; then
    . "$HOME/.bashrc"
fi
```

`~/.bashrc`:

```bash
case $- in
    *i*) ;;
    *) return ;;
esac

alias ll='ls -alF'
```

Để chỉ xét đường nạp cá nhân, giả sử:

- Các tệp hệ thống không đặt `LEARNING_STAGE`, không định nghĩa alias `ll` và không chủ động nạp thêm hồ sơ cá nhân.
- Không đặt `BASH_ENV`; không có cơ chế khởi động từ xa đặc biệt.
- Các trường hợp A và B bắt đầu từ môi trường cha chưa có `LEARNING_STAGE`.
- Không truyền alias qua một cơ chế tùy biến khác.

Các trường hợp:

| Mã | Cách khởi động |
|---|---|
| A | Một Bash login tương tác mới |
| B | Một Bash tương tác non-login mới |
| C | Từ shell A, chạy `bash -c 'printf "%s\n" "$LEARNING_STAGE"'` |
| D | Thay nội dung `.bash_profile` bằng đoạn nạp `.profile` ở phần 9, rồi mở một Bash login tương tác mới |

### Câu hỏi

1. Trường hợp A chọn tệp cá nhân nào đầu tiên? Giá trị `LEARNING_STAGE` là gì? Alias `ll` có được định nghĩa từ cấu hình đã cho không?
2. Trường hợp B có tự chạy `.profile` không? Biến và alias có trạng thái thế nào?
3. Vì sao trường hợp C có thể in được biến dù không tự đọc `.profile`?
4. Ở D, hãy viết đường nạp và xác định giá trị cuối của biến.
5. Tạo một `.bash_profile` rỗng có phải cách sửa phù hợp để `.profile` được Bash tự chọn không?

### Tự đối chiếu

1. A chọn `.bash_profile` vì đó là tệp đầu tiên tồn tại và đọc được. Biến được export với giá trị `profile-first`. Tệp này không nạp `.profile` hoặc `.bashrc`, nên alias `ll` không được định nghĩa bởi dữ kiện đã cho.
2. B tự đi theo nhánh rc của Bash tương tác non-login, không tự chạy `.profile`. `LEARNING_STAGE` chưa được đặt theo giả định môi trường ban đầu; alias `ll` được định nghĩa khi `.bashrc` chạy qua guard tương tác.
3. C nhận biến đã export từ shell cha A, nên in `profile-first`. Việc kế thừa môi trường không chứng minh một hồ sơ vừa được chạy lại.
4. D đi từ `.bash_profile` đến `.profile`, rồi đến `.bashrc`. Giá trị biến là `profile-fallback`; alias được định nghĩa vì phiên tương tác.
5. Không. Một `.bash_profile` rỗng nhưng đọc được vẫn đứng trước `.profile`. Cần tổ chức nội dung hoặc các tệp theo mục đích thực tế, không chỉ tạo thêm tên tệp.

## 15. Bài tập: skeleton không đồng bộ ngược

### Dữ kiện

Tình huống này độc lập với bài tập ở phần 14.

| Thời điểm | Sự kiện |
|---|---|
| T0 | `/etc/skel/.profile` có dòng `export LEARNING_STAGE='v1'` |
| T1 | Home của Lan được tạo từ bộ mẫu T0 |
| T2 | Lan đổi dòng trong `/home/lan/.profile` thành `export LEARNING_STAGE='lan-custom'` |
| T3 | Quản trị viên đổi dòng trong skeleton thành `export LEARNING_STAGE='v2'` |
| T4 | Home của Minh được tạo mới từ bộ mẫu T3 |

Giả sử công cụ tạo tài khoản đã sao chép tệp mẫu đúng theo dữ kiện. Không có công cụ quản lý cấu hình hoặc thao tác nào khác cập nhật các home.

### Câu hỏi

1. Sau T4, dòng trong `.profile` của Lan là gì?
2. Dòng trong `.profile` của Minh là gì?
3. Lan đăng nhập lại sau T4 có tự nhận bản skeleton v2 không?
4. Nếu muốn triển khai một cấu hình cho cả hai người dùng đang có, chỉ sửa skeleton đã đủ chưa?

### Tự đối chiếu

1. Bản của Lan vẫn có `lan-custom`, vì đó là bản sao riêng đã được chỉnh.
2. Bản của Minh có `v2` theo bộ mẫu được dùng lúc khởi tạo home.
3. Không. Nạp hồ sơ khi đăng nhập và sao chép skeleton lúc dựng home là hai thời điểm khác nhau.
4. Chưa đủ. Cần một phương án cập nhật những tài khoản hiện có và xử lý những tùy chỉnh riêng; skeleton chỉ tác động đến những lần khởi tạo về sau có dùng nó.

## 16. Chẩn đoán từ triệu chứng đến đúng lớp cấu hình

| Triệu chứng | Khả năng cần kiểm tra | Bằng chứng nên lấy trước |
|---|---|---|
| Có tài khoản nhưng không có home như dự kiến | Home chưa được tạo, đường dẫn khai báo khác hoặc nguồn lưu trữ chưa sẵn sàng | Bản ghi từ `getent`, đường dẫn thực tế và thông báo truy cập |
| Ứng dụng không ghi được cấu hình cá nhân | Sai quyền sở hữu, quyền truy cập hoặc trạng thái lưu trữ | `id`, `ls -ldn`, metadata của đường dẫn liên quan |
| Sửa `/etc/skel` nhưng người dùng cũ không đổi | Đã hiểu skeleton như cơ chế đồng bộ | Thời điểm dựng home và nội dung bản sao riêng |
| Sửa `.profile` nhưng login Bash không áp dụng | Có `.bash_profile` hoặc `.bash_login` được chọn trước | Danh sách tệp và nội dung tệp ưu tiên |
| Terminal có alias nhưng script không có | Khác chế độ tương tác và đường khởi động | Cách gọi script, trạng thái `$-` và cấu hình rc |
| Đổi shell bằng `chsh` nhưng cửa sổ cũ vẫn như trước | Tiến trình đang chạy không tự được thay thế | Shell trong bản ghi và tiến trình ở cửa sổ đó |
| Nạp lại profile nhưng ứng dụng khác giữ biến cũ | Ứng dụng có môi trường được tạo từ trước | Nguồn khởi chạy và vòng đời tiến trình |
| Mở terminal bị chậm hoặc có thông báo lạ | Tệp khởi động chạy lệnh tốn thời gian, đọc đầu vào hoặc in ra nội dung không mong muốn | Chuỗi nạp thực tế và dòng lệnh trong các hồ sơ |
| Nạp cấu hình nhiều lần làm đường dẫn bị lặp | Mã khởi tạo nối thêm mà không kiểm tra trạng thái đã có | Nội dung đoạn sửa biến và số lần tệp được nạp |
| Sửa hồ sơ gây lỗi khi mở phiên | Lỗi cú pháp hoặc mã không phù hợp với shell đang nạp | Trình thông dịch, kết quả kiểm tra cú pháp và bản sao trước thay đổi |

Đối với mỗi ca, hãy tách rõ bốn câu hỏi: tài khoản khai báo gì, dữ liệu nào đã được sao chép vào home, shell đang chạy được gọi theo chế độ nào, và tiến trình đã nhận môi trường từ đâu. Khi có câu trả lời cho từng câu, bạn có thể chọn đúng tệp cần sửa và kiểm chứng tác động trong đúng phiên.
