# Giới thiệu cấu hình, biên dịch kernel và giới hạn hỗ trợ khi tùy biến

Tự biên dịch kernel giúp kiểm tra một bản vá, học cơ chế hệ thống hoặc tạo một cấu hình chuyên biệt. Tuy nhiên, việc lệnh build kết thúc thành công chưa chứng minh kernel mới có thể khởi động trên máy, chạy đủ thiết bị hay tiếp tục nhận cập nhật như kernel Ubuntu được phân phối chính thức.

Bài này giới thiệu quy trình từ chọn mã nguồn, tạo cấu hình, build đến đánh giá điều kiện triển khai. Phần thực hành dừng ở sản phẩm trong thư mục build của máy ảo; không cài kernel, không thay bootloader và không khởi động lại. Các bước sau build được giải thích để bạn biết còn thiếu gì trước một công việc thử boot riêng.

## 1. Mục tiêu và cách chọn phạm vi

Sau bài học, bạn có thể:

- Phân biệt mã nguồn upstream, mã nguồn kernel Ubuntu và các gói headers.
- Đọc ý nghĩa cơ bản của tùy chọn Kconfig, nhất là `y`, `m` và tắt tính năng.
- Sử dụng các target cấu hình và giữ kết quả build trong thư mục riêng.
- Ghi nguồn, cấu hình, toolchain và log để người khác hiểu sản phẩm đã được tạo như thế nào.
- Phân biệt build, đóng gói, cài đặt, boot và kiểm thử.
- Nhận biết trách nhiệm cập nhật, chẩn đoán và giới hạn hỗ trợ của kernel tùy biến.

Trước một yêu cầu “tôi cần kernel mới”, hãy làm rõ mục tiêu:

| Mục tiêu | Hướng cần cân nhắc trước |
|---|---|
| Cần bản vá bảo mật cho máy Ubuntu đang vận hành | Theo dòng kernel và cập nhật được hỗ trợ của Ubuntu |
| Cần hỗ trợ phần cứng | Xem dòng kernel/flavour phù hợp và hướng dẫn của bản Ubuntu |
| Muốn kiểm tra một lỗi có còn trên upstream | Một bản thử được xác định rõ, có kế hoạch so sánh |
| Muốn học Kconfig và build | Máy ảo, build trong thư mục riêng, chưa cài |
| Muốn chạy cấu hình chuyên biệt lâu dài | Cần cả quy trình bảo trì và kiểm thử, không chỉ một lần build |

Không có mục tiêu đo được thì chưa biết cấu hình nào là “tối ưu”. Một kernel nhỏ hơn có thể thiếu thiết bị ít khi dùng; một kernel mới hơn có thể không tương thích module ngoài cây.

## 2. Năm kết quả khác nhau trong một quy trình

~~~text
Nguồn đã xác định
    → cấu hình đã giải quyết phụ thuộc
    → build tạo sản phẩm
    → đóng gói/cài vào hệ thống đích
    → boot đúng sản phẩm và kiểm thử
~~~

| Giai đoạn | Bằng chứng phù hợp | Chưa chứng minh |
|---|---|---|
| Chọn nguồn | Bản phát hành/tag/commit, bản vá và cách xác minh nguồn | Chưa có cấu hình phù hợp máy |
| Cấu hình | Tệp `.config` cuối, các thay đổi và phụ thuộc | Chưa biên dịch thành công |
| Build | Mã thoát, log, ảnh kernel và các sản phẩm cần thiết | Chưa boot, chưa có bảo đảm thiết bị |
| Cài | Đúng gói/tệp, module, initramfs và mục boot theo quy trình | Chưa chắc kernel mới đang chạy |
| Kiểm thử runtime | `uname -r`, log và kiểm tra chức năng | Chưa tự có quy trình bảo trì lâu dài |

Sau khi chạy `make`, `uname -r` vẫn báo kernel đang chạy của máy build. Đây là điều bình thường. Lệnh không chuyển kernel mới vào máy đang hoạt động.

Một tệp tên `vmlinuz` hoặc một gói `.deb` cũng chưa nói ai đã kiểm thử hay ai sẽ cung cấp bản vá tiếp theo. Nguồn gốc và tên gói là hai loại bằng chứng khác nhau.

## 3. Chọn đúng loại mã nguồn

### 3.1. Upstream và Ubuntu

| Loại nguồn | Đặc điểm | Phù hợp khi |
|---|---|---|
| Upstream Linux | Mã của dự án Linux tại một bản phát hành/tag/commit xác định | Học hệ thống build, thử bản vá hoặc so sánh lỗi upstream |
| Kernel Ubuntu | Có cấu hình, bản vá và quy trình đóng gói của Ubuntu | Tái dựng hoặc điều tra một thay đổi trong kernel Ubuntu |
| Nguồn của một nhà cung cấp | Có thể thêm bản vá, driver và quy trình riêng | Có tài liệu và nhu cầu cụ thể cho thiết bị/sản phẩm đó |

Cùng ghi một số phiên bản nền không có nghĩa hai cây nguồn giống nhau. Kernel Ubuntu có thể mang các bản vá và lựa chọn cấu hình khác upstream. Tài liệu [About mainline kernel builds của Ubuntu](https://canonical-kernel-docs.readthedocs-hosted.com/explanation/about-mainline-builds/) giải thích vai trò chẩn đoán của việc so sánh hai nguồn này.

Không trộn một hướng dẫn đóng gói Ubuntu với cây upstream rồi sửa lỗi ngẫu nhiên cho đến khi lệnh chạy. Trước hết, xác định đang theo đường build nào.

### 3.2. Headers không phải toàn bộ mã nguồn

Các gói headers phục vụ việc xây module ngoài cây cho kernel phù hợp. Có headers cho kernel đang chạy không đồng nghĩa có toàn bộ nguồn và quy trình cần để xây lại ảnh kernel Ubuntu đó.

Tương tự, đường dẫn `/lib/modules/RELEASE/build` thường giúp một dự án module tìm dữ liệu build của kernel đích. Nó không phải lời mời sửa mọi tệp dưới đó để tạo kernel mới.

Nếu mục tiêu chỉ là xây một module ngoài cây, công việc có thể nhỏ hơn nhiều so với xây toàn bộ kernel. Khi đó cần đúng headers, cấu hình và sản phẩm liên quan của kernel đích. `modules_prepare` không thay thế toàn bộ build trong mọi trường hợp, nhất là nhu cầu thông tin versioning. Tham khảo [Building External Modules](https://docs.kernel.org/kbuild/modules.html).

### 3.3. Ghi phiên bản cụ thể và xác minh nguồn

Phiếu nguồn tối thiểu:

~~~text
Nguồn phát hành:
Bản phát hành/tag/commit:
Kiến trúc đích:
Danh sách bản vá bổ sung:
Cách xác minh tải về:
Trạng thái thay đổi cục bộ:
Tài liệu build tương ứng:
~~~

Không dùng nhánh `master` thay đổi liên tục làm định danh duy nhất cho một kết quả đã thử. Nếu dùng Git, ghi commit; nếu dùng tarball, ghi bản phát hành và dữ liệu xác minh tương ứng.

kernel.org cung cấp chữ ký phát hành. Cần xác minh với khóa được nhận diện đúng, không chỉ tính checksum của tệp vừa tải. Lưu ý chữ ký tarball của kernel.org áp dụng cho bản `.tar` chưa nén; không đem trực tiếp `.tar.xz` so với chữ ký đó rồi kết luận nguồn sai. Xem [Linux kernel releases PGP signatures](https://www.kernel.org/signature.html).

Bài thực hành giả định bạn đã có một cây nguồn đáng tin cậy, được chuẩn bị trong thư mục làm việc riêng. Không cần tải “phiên bản mới nhất” để học các khái niệm.

## 4. Cấu hình build không phải cấu hình runtime

Tệp `.config` điều khiển những thành phần và lựa chọn được đưa vào sản phẩm build.

Điều này khác với:

- tham số boot truyền khi khởi động;
- các giá trị runtime như một số thiết lập `sysctl`;
- tùy chọn nạp module;
- cấu hình dịch vụ người dùng.

Ví dụ, tắt hẳn một tính năng khi build có thể khiến bạn không còn giao diện runtime để bật tính năng đó. Đổi một giá trị runtime không tự biên dịch thêm driver đã bị loại khỏi kernel.

Chọn đúng lớp trước khi quyết định phải build lại. Nếu nhu cầu đã được đáp ứng bằng một tùy chọn được hỗ trợ ở runtime, tự thay kernel có thể làm tăng việc bảo trì mà không thêm lợi ích cần thiết.

## 5. Đọc Kconfig và các giá trị thường gặp

Một số tùy chọn là kiểu boolean, một số là tristate, một số nhận chuỗi hoặc số. Không phải mọi symbol đều hỗ trợ cả ba giá trị.

Với tùy chọn tristate:

| Giá trị | Cách hiểu cơ bản | Hệ quả quan sát |
|---|---|---|
| `y` | Đưa phần chức năng tương ứng vào kernel theo cách built-in | Không cần một tệp module riêng cho phần đó |
| `m` | Xây thành module có thể nạp khi cấu hình và phụ thuộc cho phép | Cần module phù hợp và cơ chế nạp khi dùng |
| `n` hoặc dòng biểu diễn “not set” | Không bật tùy chọn này trong cấu hình | Không thể giả định chức năng còn được cung cấp theo cùng cách |

Ví dụ minh họa, không phải cấu hình khuyên dùng:

~~~text
CONFIG_SAMPLE_FEATURE=y
CONFIG_SAMPLE_DRIVER=m
# CONFIG_SAMPLE_DEBUG is not set
~~~

Các tên `SAMPLE_*` trên chỉ là tên giả định để đọc cú pháp.

Trong `menuconfig`, một tùy chọn bật built-in thường hiển thị `[*]` hoặc `<*>`; module thường là `<M>`. Đọc phần Help của mục cụ thể để hiểu tác động.

Kconfig có phụ thuộc và ràng buộc; việc bạn ghi một dòng mong muốn vào `.config` không bảo đảm giá trị cuối giữ nguyên. Một symbol có thể không hiện trong menu vì kiểu, kiến trúc, phụ thuộc hoặc cách nó được định nghĩa. Xem [Kconfig Language](https://docs.kernel.org/kbuild/kconfig-language.html).

### 5.1. Phụ thuộc là phần của cấu hình

Giả sử driver A cần hạ tầng B. Không thể coi hai mục là hai công tắc độc lập. Thay B có thể thay giá trị hợp lệ của A.

Cách làm phù hợp khi không tìm thấy một mục:

1. Tìm symbol bằng chức năng tìm kiếm của giao diện.
2. Đọc kiểu, phụ thuộc và phần Help.
3. Kiểm tra nguồn/kiến trúc hiện tại có mục đó không.
4. Đọc lại `.config` sau khi lưu và giải quyết phụ thuộc.

Không thêm hàng loạt dòng vào cuối `.config` để ép một cấu hình không hợp lệ. Kết quả được hệ thống build sử dụng mới là cấu hình cần ghi nhận.

### 5.2. Built-in hay module đối với thành phần cần để boot?

Một thành phần cần để truy cập filesystem gốc phải sẵn sàng ở đúng giai đoạn. Nếu xây nó thành module, hệ thống có thể cần đưa module cùng phụ thuộc vào initramfs.

Ví dụ, chuyển driver lưu trữ hoặc filesystem gốc từ built-in sang module mà không xử lý initramfs có thể khiến kernel không tiếp cận được root filesystem. Build vẫn có thể thành công vì trình biên dịch không biết bố trí ổ đĩa và kế hoạch boot của máy đích.

Đừng học ý nghĩa `m` bằng cách đổi driver lưu trữ của máy đang dùng. Bài này thay đổi một chuỗi nhận diện bản build, không cắt các thành phần boot.

## 6. Các target cấu hình thường gặp

| Target | Mục đích | Điểm cần nhớ |
|---|---|---|
| `defconfig` | Tạo cấu hình mặc định cho kiến trúc theo cây nguồn | Không phải cấu hình hoàn chỉnh của máy Ubuntu hiện tại |
| `menuconfig` | Chỉnh cấu hình bằng giao diện terminal | Cần thư viện/phụ thuộc cho giao diện |
| `oldconfig` | Chuyển cấu hình cũ sang nguồn hiện tại và hỏi mục mới khi cần | Cần đọc lựa chọn mới |
| `olddefconfig` | Dùng mặc định cho các mục mới chưa có trong cấu hình | Không chứng minh máy sẽ hoạt động như trước |
| `listnewconfig` | Liệt kê symbol mới đối với cấu hình đầu vào | Giúp xem trước thay đổi giữa nguồn và cấu hình |
| `localmodconfig` | Thu gọn dựa trên thông tin module đang được sử dụng | Có thể bỏ tính năng không được dùng trong thời gian quan sát |

Dùng `make help` trong đúng cây nguồn để xem target có sẵn. Tên và hành vi chi tiết cần đối chiếu phiên bản. Tham khảo [Configuration targets and editors](https://docs.kernel.org/kbuild/kconfig.html).

Một cấu hình từ kernel khác là điểm bắt đầu để phân tích, không phải chứng chỉ tương thích. Các symbol có thể thay đổi tên, mặc định hoặc phụ thuộc giữa phiên bản.

`localmodconfig` đặc biệt dễ gây hiểu nhầm: máy chưa cắm webcam hoặc chưa dùng VPN trong phiên hiện tại không có nghĩa các tính năng đó không cần trong tương lai. Tài liệu [quickly build a trimmed kernel](https://docs.kernel.org/admin-guide/quickly-build-trimmed-linux.html) nêu rõ giới hạn này. Bài thực hành không dùng target đó để tự động cắt cấu hình.

## 7. Chuẩn bị môi trường build

Build kernel tiêu thụ CPU, RAM, dung lượng đĩa và thời gian. Không có một con số thời gian đúng cho mọi nguồn, cấu hình và máy.

Bài thực hành cấu hình/build dùng máy ảo Ubuntu cùng kiến trúc với sản phẩm định xây, ví dụ Ubuntu amd64 trên VM x86-64. Chưa học cross-compilation trong lần thực hành này.

### 7.1. Các nhóm phụ thuộc

| Nhóm | Ví dụ | Khi nào cần |
|---|---|---|
| Công cụ build cơ bản | GCC hoặc toolchain được hỗ trợ, make, binutils | Biên dịch và liên kết |
| Công cụ xử lý đầu vào | flex, bison, bc và các tiện ích theo yêu cầu nguồn | Các bước sinh dữ liệu/build |
| Giao diện cấu hình | Thư viện ncurses phát triển | `menuconfig` |
| Chứng thư/chữ ký | OpenSSL và thư viện phát triển tương ứng | Khi cấu hình sử dụng các chức năng liên quan |
| Thông tin debug/BTF | pahole và công cụ tương ứng | Khi cấu hình bật các chức năng này |
| Đóng gói | Công cụ Debian/Ubuntu theo quy trình | Khi xây gói, không chỉ ảnh upstream |

Danh sách tối thiểu và phiên bản thay đổi theo nhánh kernel. Đọc `Documentation/process/changes.rst` trong cây đã chọn hoặc [Minimal requirements to compile the Kernel](https://docs.kernel.org/process/changes.html). Không dùng một bảng phiên bản của nhánh khác làm bảo đảm cho mọi nguồn.

Trên VM Ubuntu học tập, các gói hay gặp gồm `build-essential`, `flex`, `bison`, `bc`, `libncurses-dev`, `libssl-dev` và `libelf-dev`. Đây là ví dụ các nhóm phụ thuộc, không phải danh sách trọn vẹn cho mọi cấu hình. Nếu bật BTF hoặc dùng toolchain khác, cần kiểm tra thêm.

Việc cài gói cần theo quy trình APT của máy. Không thêm kho lạ hoặc tải compiler ngẫu nhiên chỉ để vượt một lỗi build.

### 7.2. Kiểm tra tài nguyên trước

~~~bash
uname -r
uname -m
free -h
df -h .
gcc --version
make --version
~~~

Ghi lại phiên bản toolchain thật sự dùng. Nếu chọn Clang/LLVM, xác định rõ cách bật và bộ công cụ cần thiết; không thay lẫn GCC và Clang giữa các lần build mà không ghi nhận.

Tăng số job có thể giảm thời gian nhưng làm tăng nhu cầu bộ nhớ. `nproc` không cho biết có đủ RAM cho bấy nhiêu tác vụ build. Khởi đầu với số job nhỏ phù hợp VM, rồi chỉ điều chỉnh khi có bằng chứng.

### 7.3. Build bằng người dùng thường

Quá trình cấu hình và build không cần quyền root trong một cây nguồn/thư mục output thuộc quyền của bạn. Không đặt `sudo` trước `make` để chữa lỗi quyền do đã trộn các lần build khác chủ sở hữu.

Mã nguồn và build script vẫn là mã được thực thi. Chỉ dùng nguồn đã được xác minh. Việc build bằng người dùng thường giúp giới hạn phạm vi ghi của quy trình nhưng không thay thế kiểm tra nguồn.

## 8. Tách cây nguồn và thư mục output

Nếu không chỉ định, nhiều sản phẩm được đặt cùng cây nguồn. Với `O=`, bạn chọn thư mục output riêng, bao gồm `.config` và các sản phẩm build.

Ví dụ bố trí:

~~~text
thu-muc-hoc/
├── linux-source/          # cây nguồn đã xác định
└── kernel-lab.ABC123/
    ├── build/             # output của một cấu hình
    ├── config.before
    ├── config.after
    └── build.log
~~~

Tùy chọn `O=` phải được dùng nhất quán cho các lệnh cấu hình và build của lần thực hành. Đừng chỉnh `.config` ở thư mục nguồn trong khi build lại dùng một `.config` khác ở thư mục output. Cơ chế output được mô tả trong [Kbuild](https://docs.kernel.org/kbuild/kbuild.html).

Một thư mục output mới giúp tránh nhầm các sản phẩm cũ với kết quả lần này. Không dùng một thư mục output cho hai build chạy đồng thời.

### 8.1. Không dọn cây bằng lệnh mạnh theo phản xạ

Các target như `clean` và `mrproper` có phạm vi xóa khác nhau; `mrproper` có thể xóa cả cấu hình và dữ liệu đã chuẩn bị. Không chạy trước khi lưu cấu hình và biết đúng cây đích.

Bài này dùng cây nguồn sạch được chuẩn bị riêng cùng output mới. Nếu kbuild báo cây nguồn chưa sạch, giữ lỗi, xác định nguồn dữ liệu cũ hoặc chuẩn bị cây sạch khác. Không biến một lỗi build thành lệnh xóa hàng loạt trên thư mục chưa kiểm tra.

## 9. Thực hành A — tạo cấu hình và nhận diện bản build

### 9.1. Điều kiện đầu vào

Cần:

- VM Ubuntu dành cho học và tài nguyên phù hợp.
- Cây nguồn upstream đã xác minh, phiên bản được ghi rõ, chưa dùng làm một cây build lẫn lộn.
- Toolchain và phụ thuộc theo nguồn đó.
- Thư mục làm việc nằm ngoài cây nguồn, thuộc quyền người dùng thường.

Nếu môi trường chưa đáp ứng, hoàn thành phần đọc cấu hình và bài tập. Không phải mọi người học đều cần build toàn bộ kernel ngay trong lần đầu.

Các lệnh dưới đây dành cho Bash. Thay đường dẫn mẫu bằng đường dẫn thật trước khi chạy; không cần quyền root.

### 9.2. Bước A1 — xác định cây nguồn

~~~bash
src_dir='/duong/dan/tuyet/doi/linux-source'
printf 'Cây nguồn: %s\n' "$src_dir"
ls -ld "$src_dir"
ls -l "$src_dir/Makefile"
~~~

Chỉ tiếp tục khi đã thay `src_dir`, xác nhận đúng cây nguồn và đứng ở thư mục làm việc ngoài cây đó. Một thư mục có Makefile chưa đủ chứng minh đúng nguồn; vẫn cần phiếu nguồn ở phần 3.

Không dùng `/lib/modules/$(uname -r)/build` làm cây nguồn thực hành này. Đó có thể là dữ liệu headers của kernel đang chạy.

Nếu nguồn được lấy bằng Git, có thể đọc commit và thay đổi cục bộ:

~~~bash
git -C "$src_dir" rev-parse HEAD
git -C "$src_dir" status --short
~~~

Nếu nguồn là tarball không có metadata Git, ghi “nguồn tarball” thay vì coi lỗi Git là lỗi kernel.

### 9.3. Bước A2 — tạo output mới

Tại thư mục làm việc đã chọn:

~~~bash
lab_root=$(mktemp -d "$PWD/kernel-lab.XXXXXX")
build_dir="$lab_root/build"
mkdir "$build_dir"
printf 'Thư mục bài thực hành: %s\n' "$lab_root"
printf 'Thư mục output: %s\n' "$build_dir"
~~~

Nếu một bước báo lỗi, dừng và ghi nhận. Không tiếp tục với biến rỗng hoặc một đường dẫn khác do tự suy đoán.

Giữ lại giá trị đường dẫn trong phiếu. Nếu mở terminal mới, các biến không tự tồn tại; cần đặt lại theo đúng thư mục đã tạo.

### 9.4. Bước A3 — xem target rồi tạo cấu hình

~~~bash
make -C "$src_dir" O="$build_dir" help
make -C "$src_dir" O="$build_dir" defconfig
~~~

Kiểm tra và lưu bản ban đầu:

~~~bash
ls -l "$build_dir/.config"
cp "$build_dir/.config" "$lab_root/config.before"
~~~

`defconfig` ở đây phục vụ học và build cho kiến trúc đã chọn. Nó không được coi là cấu hình đã đủ driver, filesystem, bảo vệ và tích hợp cho máy Ubuntu hiện tại. Không cài sản phẩm từ cấu hình này như một bước mặc định của bài.

### 9.5. Bước A4 — thay đổi một chuỗi nhận diện

~~~bash
make -C "$src_dir" O="$build_dir" menuconfig
~~~

Trong giao diện:

1. Dùng tìm kiếm để tìm symbol `LOCALVERSION`.
2. Đọc Help và vào mục chuỗi phiên bản cục bộ tương ứng.
3. Đặt giá trị `-lab01`.
4. Không thay các lựa chọn driver, filesystem hoặc bảo vệ.
5. Lưu và thoát.

Nếu không tìm thấy mục, kiểm tra symbol và tài liệu của nguồn. Không sửa hàng chục lựa chọn để làm giao diện giống ảnh từ một phiên bản khác.

Sau đó giải quyết các mục còn lại theo mặc định của nguồn hiện tại:

~~~bash
make -C "$src_dir" O="$build_dir" olddefconfig
cp "$build_dir/.config" "$lab_root/config.after"
diff -u "$lab_root/config.before" "$lab_root/config.after"
~~~

`diff` thường trả mã `1` khi có khác biệt; điều này không tự là lỗi. Hãy đọc nội dung thay đổi. Mục tiêu là thấy chuỗi nhận diện đã được lưu và nhận biết bất kỳ thay đổi khác phát sinh do hệ thống cấu hình.

Có thể đọc riêng:

~~~bash
grep '^CONFIG_LOCALVERSION=' "$build_dir/.config"
make -s -C "$src_dir" O="$build_dir" kernelrelease
~~~

Tên release có thể chứa thêm hậu tố do trạng thái nguồn hoặc cấu hình. Đọc kết quả thật; không tự gán một tên mong đợi cho sản phẩm.

Một hậu tố riêng giúp phân biệt bản thử. Nó không biến sản phẩm thành một bản phát hành được Ubuntu hỗ trợ, cũng không thay thế quy tắc đặt phiên bản/ABI trong quy trình đóng gói Ubuntu.

### 9.6. Điều kiện hoàn thành A

Bạn có:

- định danh nguồn;
- đường dẫn source/output rõ ràng;
- cấu hình trước và sau;
- giá trị release dự kiến từ hệ thống build;
- giải thích được việc `uname -r` vẫn không đổi;
- chưa cài sản phẩm vào hệ thống.

Nếu chỉ hoàn thành tới đây, ghi “cấu hình hoàn tất, chưa build”. Không ghi kernel mới đã được biên dịch.

## 10. Thực hành B — build tùy chọn, chưa cài đặt

### 10.1. Bước B1 — chọn mức song song

Sau khi kiểm tra RAM và dung lượng, ví dụ chọn hai job cho VM nhỏ:

~~~bash
build_jobs=2
make -C "$src_dir" O="$build_dir" -j"$build_jobs" \
    >"$lab_root/build.log" 2>&1
build_rc=$?
printf 'Mã thoát build: %s\n' "$build_rc"
~~~

Số `2` là ví dụ học tập, không bảo đảm phù hợp mọi VM. Không dùng số job rất lớn chỉ vì muốn rút thời gian.

Lệnh ghi cả stdout và stderr vào log của lần build này. Nó không cài kernel, không nạp module và không đổi kernel đang chạy.

Có thể xem log từ terminal khác sau khi đặt đúng đường dẫn:

~~~bash
tail -n 60 "$lab_root/build.log"
~~~

Nếu theo dõi bằng `tail -f`, cần thoát tiến trình theo dõi khi đã xem xong. Việc thoát theo dõi không phải kết luận build đã kết thúc.

### 10.2. Bước B2 — đánh giá kết quả

Mã thoát khác `0`: đọc log, xác định lỗi gốc và không ghi build thành công.

Mã thoát `0`: kiểm tra sản phẩm tương ứng với mục tiêu và cấu hình:

~~~bash
ls -lh "$build_dir/vmlinux"
make -s -C "$src_dir" O="$build_dir" kernelrelease
make -s -C "$src_dir" O="$build_dir" image_name
~~~

`vmlinux` là sản phẩm kernel dạng ELF; ảnh dùng để boot có đường dẫn và định dạng theo kiến trúc. Trên x86 thường gặp `arch/x86/boot/bzImage`. `image_name` giúp hỏi hệ thống build về ảnh phù hợp khi target có trong nguồn đang dùng.

Nếu cấu hình có module, kiểm tra các sản phẩm module và dữ liệu liên quan trong output. Đừng yêu cầu mọi cấu hình đều phải sinh cùng số lượng `.ko`.

Không dùng kích thước của một tệp duy nhất làm bằng chứng kernel “nhanh hơn” hoặc “ít dùng RAM hơn”. Debug symbols, kiểu nén và cấu hình ảnh hưởng mạnh tới số liệu.

### 10.3. Bước B3 — giữ lại bằng chứng

Lưu trong phiếu:

~~~text
Nguồn và commit/tag:
Cấu hình cuối:
Toolchain:
Lệnh build:
Số job:
Mã thoát:
Đường dẫn log:
Release từ hệ thống build:
Ảnh kernel được xác định:
Sản phẩm module liên quan:
Điểm chưa kiểm tra:
~~~

Không cài đặt trong bài này. Kết quả là “đã tạo sản phẩm build”, còn boot và kiểm thử runtime vẫn chưa được thực hiện.

Nếu không đủ tài nguyên hoặc build thất bại, một báo cáo có lỗi rõ ràng vẫn đáp ứng phần chẩn đoán. Không giảm chính sách bảo vệ hoặc bỏ các thành phần chưa hiểu chỉ để lấy mã thoát `0`.

## 11. Nếu mục tiêu là xây gói kernel Ubuntu

Thực hành upstream vừa làm không phải toàn bộ quy trình đóng gói của Ubuntu.

Trong quy trình Ubuntu, cấu hình có thể được quản lý qua dữ liệu của gói, công cụ chỉnh cấu hình, flavour và kiến trúc. Chỉ sửa một `.config` tạm rồi chạy lại target đóng gói có thể không đưa thay đổi vào cấu hình cuối như bạn nghĩ.

Một sơ đồ riêng:

~~~text
Nguồn Ubuntu đúng bản/nhánh
    → phụ thuộc build của gói
    → thay đổi phiên bản và cấu hình theo quy trình gói
    → build gói
    → kiểm tra bộ gói tạo ra
    → lập kế hoạch cài và thử boot riêng
~~~

### 11.1. Lấy nguồn và ghi đúng phiên bản

Trên môi trường đã bật kho nguồn phù hợp, tài liệu Ubuntu minh họa việc lấy nguồn bằng `apt source`, ví dụ với gói ảnh unsigned tương ứng. Tuy nhiên, nguồn trong archive có thể mới hơn kernel đang chạy. Muốn tái dựng một bản cụ thể cần xác định đúng phiên bản/tag.

Do đó, “tôi đã chạy apt source” chưa đủ làm định danh. Ghi tên source package, phiên bản, nhánh/tag/commit và trạng thái bản vá.

Không dùng `sudo` cho việc tải/giải nén source vào thư mục học thuộc quyền người dùng. Cài phụ thuộc là thao tác khác và cần quyền phù hợp.

### 11.2. Cấu hình và build theo dữ liệu gói

Ví dụ các target có thể gặp trong tài liệu Ubuntu:

~~~text
fakeroot debian/rules editconfigs
fakeroot debian/rules binary
~~~

Đây là minh họa để nhận diện đường build, không phải bước tiếp theo chạy trong cây upstream ở thực hành A.

Cần theo đúng hướng dẫn của bản Ubuntu/flavour đang xây, gồm chuẩn bị, đặt phiên bản/ABI riêng và những biến hoặc target theo phiên bản. Không áp một ABI minh họa cho mọi nhánh.

Sản phẩm có thể gồm ảnh kernel, modules và nhiều gói headers. Không chỉ lấy một tệp ảnh rồi bỏ qua modules vì thấy đã có `vmlinux` trong thư mục.

Tài liệu chính thức [How to build an Ubuntu Linux kernel](https://canonical-kernel-docs.readthedocs-hosted.com/how-to/develop-customise/build-kernel/) mô tả quy trình và lưu ý các bản build theo hướng phát triển này không nhằm dùng cho production. Đọc phiên bản tài liệu tương ứng thay vì ghép lệnh từ nhiều đời Ubuntu.

### 11.3. Đóng gói không tự tạo trạng thái hỗ trợ

Một gói `.deb` giúp hệ thống quản lý cài/gỡ và tích hợp qua quy trình gói. Nó không tự chứng minh:

- nguồn và cấu hình giống bản Canonical phát hành;
- đã được kiểm thử trên tập phần cứng cần thiết;
- được ký bằng khóa chính thức;
- sẽ nhận bản vá tự động cho lần tự build đó;
- được dịch vụ hỗ trợ hoặc Livepatch chấp nhận.

Giữ cả dữ liệu cấu hình của gói và cấu hình thực tế dùng để build. Khi nghi ngờ thay đổi bị bỏ qua, kiểm tra đầu vào và sản phẩm thay vì chỉ đọc màn hình menuconfig một lần.

## 12. Những lớp còn thiếu trước khi thử boot

Phần này giúp đánh giá sự sẵn sàng. Không thực hiện cài đặt trong bài thực hành.

| Lớp cần xử lý | Câu hỏi cần trả lời |
|---|---|
| Phiên bản và đường dẫn | Có tên release/phiên bản riêng, tránh đè sản phẩm đang dùng không? |
| Ảnh kernel | Đúng kiến trúc và định dạng boot không? |
| Modules | Đã có bộ module phù hợp release và cấu hình không? |
| Module ngoài cây | Có thể xây lại và được chấp nhận cho kernel mới không? |
| Firmware thiết bị | Có đủ tệp firmware và cơ chế cung cấp khi cần không? |
| Initramfs | Có đủ driver, phụ thuộc và công cụ cho giai đoạn sớm không? |
| Chữ ký/chính sách | Ảnh boot và module có được chấp nhận không? |
| Bootloader | Có mục boot đúng ảnh, initramfs và tham số không? |
| Khôi phục | Có thể chọn lại kernel đã biết tốt qua console không? |
| Bảo trì | Ai theo dõi bản vá và xây lại khi cần? |

### 12.1. make install không phải hợp đồng tích hợp chung

Các target cài đặt có thể gọi công cụ hoặc hook của hệ thống. Không giả định mọi bản phân phối đều tự tạo initramfs, cập nhật bootloader và xử lý chữ ký theo cùng cách.

Nếu chọn quy trình gói, kiểm tra hook và kết quả thực tế của gói đó. Nếu chọn cài trực tiếp từ upstream, cần hiểu chính xác cách tích hợp trên hệ thống đích. Không chạy `make install` với root chỉ vì build vừa thành công.

Trong bài này, việc dừng trước install là điểm kết thúc đã xác định. Thử boot cần một kế hoạch riêng với dữ liệu của máy đích.

### 12.2. Module, firmware và initramfs

Driver được bật trong `.config` chưa bảo đảm thiết bị có mọi firmware cần thiết. Nếu driver được xây thành module, nó còn cần được cài cho đúng release và có thể cần hiện diện trong initramfs ở giai đoạn sớm.

Chẳng hạn, đường đi tới filesystem gốc có thể gồm controller lưu trữ, lớp mã hóa, thiết bị ánh xạ và filesystem. Thiếu một mắt xích có thể ngăn boot dù ảnh kernel tự nó hợp lệ.

Một initramfs của kernel khác không được coi là thay thế tương đương. Luôn xét bộ ảnh kernel, module, initramfs và cấu hình boot cùng nhau.

### 12.3. Secure Boot: ảnh kernel và module là hai đối tượng

Một ảnh kernel tùy biến cần được chấp nhận ở chuỗi boot. Module loadable cũng cần được kernel chấp nhận theo chính sách. Đăng ký một chứng thư dùng cho module không mặc nhiên ký ảnh kernel hoặc cho phép nó boot.

Bài build không yêu cầu tắt Secure Boot. Trước một lần thử boot có chính sách này, cần kế hoạch ký và tin cậy phù hợp cho từng đối tượng. Không giảm kiểm tra để che việc chưa chuẩn bị chuỗi xác minh.

Tham khảo [Secure Boot của Ubuntu](https://documentation.ubuntu.com/security/security-features/platform-protections/secure-boot/) để hiểu mô hình của Ubuntu; không coi cách tích hợp đó là bảo đảm cho mọi kernel tự dựng.

### 12.4. Giữ một kernel đã biết tốt

Một kế hoạch thử boot cần:

- giữ kernel và bộ module cũ còn dùng được;
- biết cách chọn mục cũ tại console;
- có đường truy cập khi mạng/đồ họa của bản thử hỏng;
- biết chính xác sản phẩm nào thuộc bản thử để xử lý sau;
- không đặt bản thử làm lựa chọn duy nhất trước khi kiểm tra.

Không xóa kernel đang chạy để “lấy chỗ” cho bản thử. Nếu thiếu dung lượng, giải quyết dung lượng trước khi triển khai.

Sau thử boot, `uname -r` phải được đối chiếu với release đã ghi. Một máy boot thành công nhưng vẫn chạy kernel cũ chưa kiểm thử sản phẩm mới. Ngược lại, đúng release chưa có nghĩa mọi thiết bị và chức năng đã đạt.

## 13. Giới hạn hỗ trợ và trách nhiệm bảo trì

### 13.1. Tùy biến có thể thay đổi điều kiện chẩn đoán

Khi thay nguồn, cấu hình hoặc module, bạn có thêm biến số so với kernel được phát hành. Đội hỗ trợ có thể cần bạn tái hiện trên kernel Ubuntu được hỗ trợ hoặc một cấu hình xác định để khoanh vùng.

Điều này không có nghĩa mọi phần của hệ điều hành lập tức mất mọi hình thức hỗ trợ. Cần xét sản phẩm, kernel, nguồn lỗi và phạm vi dịch vụ cụ thể. Không tự hứa một bản build cá nhân sẽ được nhà cung cấp xử lý giống gói chính thức.

Một bộ bằng chứng tốt giúp việc trao đổi rõ ràng:

~~~text
Trên kernel chính thức: lỗi có/không
Trên bản tùy biến: lỗi có/không
Nguồn và patch khác nhau:
Cấu hình khác nhau:
Module ngoài cây:
Các bước tái hiện:
Log và kết quả kiểm tra:
~~~

### 13.2. Mainline build không phải dòng cập nhật production của Ubuntu

Các bản mainline do Ubuntu Kernel Team công bố phục vụ so sánh/chẩn đoán upstream. Theo tài liệu Ubuntu, chúng không được hỗ trợ như kernel production và bản build đó không nhận cập nhật bảo mật qua một vòng đời gói được duy trì.

Cần phân biệt:

| Khái niệm | Không đồng nghĩa với |
|---|---|
| Upstream có nhánh stable/longterm đang bảo trì | Tệp mainline đã cài tự được cập nhật |
| Gói mainline có đuôi `.deb` | Gói production được Ubuntu hỗ trợ |
| Bản tùy biến bắt nguồn từ Ubuntu | Sản phẩm vẫn giống bản phát hành chính thức |
| Đã có một bản build mới hơn | Máy đã được cài, boot và kiểm thử bản đó |

Nguồn: [About mainline kernel builds](https://canonical-kernel-docs.readthedocs-hosted.com/explanation/about-mainline-builds/).

Không giữ một bản thử cũ chạy lâu dài chỉ vì chưa nhìn thấy lỗi. Nếu tự duy trì một kernel, bạn phải có đường cập nhật nguồn/bản vá, build lại, thử lại và triển khai phù hợp.

### 13.3. APT và Livepatch không tự bảo trì mọi kernel tự build

APT vẫn có thể cập nhật các gói chính thức đã cài trên máy. Việc đó không tự thay thế sản phẩm tùy biến mang phiên bản riêng mà bạn đang boot.

Tương tự, có một Livepatch client đang chạy không chứng minh kernel hiện tại được cung cấp bản vá. Livepatch có phạm vi kernel được hỗ trợ và bản vá gắn với các bản kernel cụ thể. Đối chiếu [danh sách kernel được Livepatch bao phủ](https://ubuntu.com/security/livepatch/docs/client/reference/platform/supported-kernels/) và [giới hạn cập nhật Livepatch](https://ubuntu.com/security/livepatch/docs/client/explanation/architecture/what-kind-of-updates-are-not-provided-by-livepatch/).

Không sao chép tên release của bản chính thức để làm một bản tùy biến trông như được bao phủ. Tên giống nhau không tạo ra tính tương đương về mã, cấu hình hay giao diện.

### 13.4. Taint là dữ liệu chẩn đoán

Có thể đọc:

~~~bash
cat /proc/sys/kernel/tainted
~~~

Giá trị là một tập cờ, không phải điểm đánh giá chất lượng. Module ngoài cây, module độc quyền hoặc một số sự kiện lỗi có thể để lại cờ liên quan. Gỡ module gây taint không nhất thiết xóa dấu vết đó trong phiên kernel hiện tại.

Tự build không tự động đồng nghĩa mọi cờ đều bật; giá trị `0` cũng không chứng minh bản dựng được hỗ trợ hoặc không có lỗi. Giữ thông tin taint trong báo cáo khi điều tra sự cố. Xem [Tainted kernels](https://docs.kernel.org/admin-guide/tainted-kernels.html).

## 14. Chẩn đoán lỗi build mà không sửa ngẫu nhiên

| Dấu hiệu | Nhóm kiểm tra trước | Hướng không phù hợp |
|---|---|---|
| Compiler/tool không tìm thấy hoặc quá cũ | Yêu cầu của đúng nguồn, PATH, phiên bản công cụ | Chèn sudo hoặc tải tool từ nguồn lạ |
| `menuconfig` thiếu thư viện | Phụ thuộc của giao diện | Thay hàng loạt cấu hình kernel |
| Thiếu công cụ BTF/debug | Lựa chọn debug, pahole/toolchain và yêu cầu nguồn | Tắt mọi bảo vệ chỉ để build qua |
| Đường dẫn chứng thư không tồn tại | Cấu hình được sao chép từ distro và nguồn chứng thư | Xóa trống mọi thiết lập chữ ký không phân tích |
| `No space left on device` | Dung lượng/inode ở output và nơi tạm | Xóa kernel đang chạy |
| Tiến trình compiler bị killed | Bộ nhớ, log hệ thống, mức song song | Mặc định kết luận lỗi mã nguồn |
| Lỗi liên kết/symbol | Nguồn, patch, cấu hình và toolchain | Ép bỏ mọi cảnh báo/kiểm tra |
| Kbuild báo cây chưa sạch | Output cũ, cây nguồn đã có sản phẩm | Chạy lệnh xóa mạnh trước khi lưu dữ liệu |

Trong build song song, dòng cuối “Error 2” thường chỉ cho biết một target thất bại. Tìm lỗi cụ thể ở phía trước trong log và đọc ngữ cảnh. Dòng đầu tiên chứa chữ “error” cũng cần phân tích; không dùng một phép tìm từ thay cho việc hiểu bước đang lỗi.

Một quy trình ngắn:

1. Giữ nguyên log của lần lỗi.
2. Ghi nguồn, cấu hình, toolchain và lệnh.
3. Xác định bước lỗi cụ thể.
4. Chỉ thay một yếu tố có căn cứ.
5. Ghi thay đổi rồi build lại trong ngữ cảnh đã biết.
6. Không ghi thành công nếu mã thoát hoặc sản phẩm chưa đạt.

Nếu giảm số job để kiểm tra thiếu RAM, đó là thay đổi môi trường build; không nên đồng thời đổi hàng loạt config vì sẽ mất khả năng so sánh.

## 15. Giữ đủ dữ liệu để tái dựng và so sánh

Để điều tra một sản phẩm build, ít nhất cần giữ:

| Dữ liệu | Tác dụng |
|---|---|
| Định danh nguồn và patch | Biết mã nào đã được xây |
| Cấu hình cuối | Biết những lựa chọn thực sự được sử dụng |
| Toolchain và công cụ liên quan | Đối chiếu yêu cầu và khác biệt môi trường |
| Lệnh/biến build quan trọng | Hiểu kiến trúc, output và mức song song |
| Log và mã thoát | Xác định kết quả và lỗi |
| Release và đường dẫn sản phẩm | Tránh nhầm với sản phẩm cũ |
| Kết quả thử runtime nếu có | Phân biệt biên dịch được và vận hành được |

Hai lần build cùng source và config chưa chắc cho ra tệp giống từng byte. Timestamp, tên người dùng/máy build, đường dẫn debug, trạng thái nguồn hoặc vật liệu ký có thể ảnh hưởng sản phẩm. Tài liệu [Reproducible builds](https://docs.kernel.org/kbuild/reproducible-builds.html) mô tả những yếu tố cần kiểm soát khi mục tiêu là tái lập ở mức nhị phân.

Bài này chỉ yêu cầu nhận diện và lặp lại quy trình có kiểm soát, không tuyên bố đã đạt build tái lập từng byte.

Không chia sẻ cả thư mục build theo phản xạ. Một quy trình có ký có thể tạo hoặc sử dụng khóa riêng. Chọn dữ liệu cần thiết cho chẩn đoán và bảo vệ bí mật của quy trình ký.

## 16. Bài tập tình huống

Các ca sau độc lập. Đọc đề và tự trả lời trước phần hướng dẫn.

### Bài 1 — mục tiêu có cần build không?

Một máy Ubuntu đang vận hành cần bản vá bảo mật thông thường. Người quản trị muốn tải source mới nhất rồi tắt nhiều driver “cho nhẹ”.

1. Những yêu cầu nào cần làm rõ?
2. Hướng nào nên kiểm tra trước?
3. Vì sao “source mới nhất” chưa đủ làm kế hoạch bảo trì?

### Bài 2 — đọc giá trị cấu hình

Xét đoạn minh họa:

~~~text
CONFIG_LAB_STORAGE=y
CONFIG_LAB_NETWORK=m
# CONFIG_LAB_DEBUG is not set
~~~

Các tên `LAB_*` là giả định.

1. Phần nào được chọn built-in?
2. Phần nào được chọn làm module?
3. Phần nào bị tắt?
4. Có thể dùng `sysctl` để tự tạo lại mã của mục đã bị tắt không?
5. Giá trị `m` có bảo đảm module đã được cài và đang nạp không?

### Bài 3 — cấu hình có nhưng không có hiệu lực

Bạn chỉnh `.config` ở thư mục nguồn, còn các lệnh build luôn dùng `O=/duong/dan/build-A`. Sản phẩm không phản ánh thay đổi.

1. Sai lệch có thể nằm ở đâu?
2. Cần xem tệp cấu hình nào?
3. Cần làm gì để so sánh một lần build có ý nghĩa?

### Bài 4 — build thành công, uname không đổi

Lệnh build trả `0`, có `vmlinux` và ảnh kernel. `uname -r` vẫn báo kernel Ubuntu cũ.

1. Có mâu thuẫn không?
2. Điều gì đã đạt?
3. Điều gì chưa đạt?
4. Có nên reboot ngay để “hoàn tất” khi chưa lập kế hoạch cài/boot không?

### Bài 5 — localmodconfig trên máy ít thiết bị

Bạn chạy target thu gọn khi chưa cắm ổ USB, chưa dùng VPN và chưa khởi động phần mềm ảo hóa. Kernel mới build được nhưng một số công việc không còn hoạt động.

1. Vì sao danh sách module trong một phiên không phản ánh mọi nhu cầu?
2. Build thành công có phát hiện được thiếu tính năng đó không?
3. Cần ghi lại điều gì trước khi thay tiếp cấu hình?

### Bài 6 — sao chép cấu hình Ubuntu sang upstream

Bạn chép cấu hình của một kernel Ubuntu sang nguồn upstream khác phiên bản. Build báo thiếu tệp chứng thư ở một đường dẫn mang tính phân phối.

1. Điều đó có chứng minh upstream hỏng không?
2. Vì sao cấu hình cũ không phải đầu vào độc lập với môi trường?
3. Có nên xóa trống mọi thiết lập chữ ký ngay không?
4. Đối với bài giới thiệu build-only, có thể chọn baseline nào rõ ràng hơn?

### Bài 7 — có headers nên tưởng có đủ nguồn

Một người thấy đường dẫn `/lib/modules/RELEASE/build` và cho rằng chỉ cần sửa vài tệp ở đó rồi build toàn bộ kernel Ubuntu.

1. Đường dẫn này thường phục vụ mục đích gì?
2. Cần phân biệt công việc xây module với xây cả kernel thế nào?
3. Dữ liệu nào phải xác định nếu muốn tái dựng đúng bản Ubuntu?

### Bài 8 — compiler bị killed

VM có ít RAM. Với nhiều job, build thất bại và log có dấu hiệu tiến trình compiler bị killed. Người học muốn tắt bảo vệ kernel, thay compiler và áp patch cùng lúc.

1. Nên kiểm tra nhóm nguyên nhân nào trước?
2. Vì sao không đổi nhiều yếu tố đồng thời?
3. Hãy đề xuất một lần thử tiếp theo có phạm vi rõ ràng.

### Bài 9 — một gói .deb tự build

Bạn tạo gói thành công từ nguồn Ubuntu đã sửa cấu hình. Gói có thể cài bằng công cụ Debian. Bạn nói “vì là .deb nên Canonical Livepatch sẽ cập nhật bản này”.

1. Kết luận nào đang vượt bằng chứng?
2. Đóng gói giúp gì?
3. Cần kiểm tra gì về cập nhật và hỗ trợ?

### Bài 10 — chuyển driver root filesystem sang module

Trong bản thử, driver cần để truy cập filesystem gốc được chuyển từ built-in sang module. Build thành công. Kế hoạch triển khai chỉ có ảnh kernel và không xét initramfs.

1. Vì sao có rủi ro không boot?
2. Những lớp nào cần được xét cùng nhau?
3. Giữ một kernel cũ trên đĩa đã đủ cho khả năng khôi phục chưa?

### Bài 11 — lỗi chỉ có trên bản tùy biến

Một lỗi không tái hiện trên kernel Ubuntu chính thức, nhưng có trên bản đã thêm patch và thay cấu hình.

1. Kết quả so sánh gợi ý điều gì?
2. Có được kết luận ngay một patch cụ thể là thủ phạm không?
3. Bộ dữ liệu nào giúp người hỗ trợ khoanh vùng?

### Bài 12 — giá trị taint bằng 0

Một bản tự build báo `/proc/sys/kernel/tainted` bằng `0`. Người học cho rằng như vậy kernel chắc chắn được hỗ trợ và không có lỗi.

1. Vì sao kết luận này sai?
2. Taint giúp cho việc gì?
3. Cần bằng chứng nào khác khi báo cáo một lỗi?

## 17. Hướng dẫn trả lời

### Bài 1

Cần biết lỗi hoặc yêu cầu cụ thể, bản Ubuntu, dòng kernel/flavour đang dùng, phần cứng, module ngoài cây và tiêu chí kiểm tra.

Với mục tiêu bản vá bảo mật thông thường, xem đường cập nhật kernel được hỗ trợ trước. Tự lấy source mới nhất tạo thêm trách nhiệm lựa chọn patch, build, ký, thử nghiệm và triển khai. Một lần tải mới không xác định ai sẽ duy trì bản đã cài sau đó.

### Bài 2

`LAB_STORAGE` được chọn built-in, `LAB_NETWORK` được chọn làm module, `LAB_DEBUG` bị tắt.

Runtime không tự sinh phần mã đã không được xây. Giá trị `m` chỉ mô tả lựa chọn build; còn phải build, cài và nạp module phù hợp, rồi xác nhận chức năng.

### Bài 3

Khi dùng `O=`, cấu hình của build nằm trong output tương ứng. Cần xem `/duong/dan/build-A/.config` và dữ liệu cuối sau khi hệ thống cấu hình giải quyết phụ thuộc.

Giữ source, output, cấu hình, lệnh và log của cùng một lần build. Không lấy cấu hình ở một nơi để giải thích sản phẩm ở nơi khác.

### Bài 4

Không mâu thuẫn. Kernel mới được tạo dưới dạng sản phẩm, chưa thay kernel đang chạy.

Đã đạt bước build nếu mã thoát và sản phẩm đúng. Chưa chứng minh cài, boot hoặc runtime. Reboot ngay mà không biết mục boot, modules, initramfs và cơ chế quay lại không phải bước hoàn tất hợp lệ của bài này.

### Bài 5

Nhiều module chỉ được yêu cầu khi một công việc hoặc thiết bị phát sinh. Một phiên quan sát có thể thiếu những nhu cầu không thường xuyên.

Trình biên dịch không biết bạn sẽ cần VPN hay thiết bị nào trong tương lai. Cần giữ cấu hình baseline, cấu hình đã thu gọn, dữ liệu module dùng để thu gọn và danh sách chức năng cần kiểm tra. Sửa lại dựa trên chức năng thiếu đã xác định.

### Bài 6

Chưa có bằng chứng upstream hỏng. Cấu hình Ubuntu có thể tham chiếu dữ liệu, chứng thư hoặc cách tích hợp của quy trình Ubuntu mà cây upstream không có.

Không xóa chính sách chữ ký theo phản xạ. Cần hiểu lựa chọn và quy trình đích. Với lab chỉ học build, `defconfig` của đúng nguồn/kiến trúc là baseline dễ nhận diện hơn, nhưng vẫn không được coi là cấu hình sẵn sàng để boot máy Ubuntu đang dùng.

### Bài 7

Đường dẫn đó thường hướng tới dữ liệu build/headers để xây module ngoài cây cho một kernel nhất định. Nó không mặc nhiên là toàn bộ nguồn và dữ liệu đóng gói Ubuntu.

Muốn tái dựng đúng kernel cần source package hoặc Git đúng phiên bản, bản vá, cấu hình/flavour/kiến trúc và công cụ/quy trình đóng gói liên quan. Không sửa headers của kernel đang dùng để thay cho một cây nguồn riêng.

### Bài 8

Kiểm tra RAM/swap, log hệ thống và mức song song trước khi suy luận lỗi mã. “Killed” là dấu hiệu cần điều tra, chưa phải kết luận duy nhất.

Đổi nhiều yếu tố cùng lúc khiến kết quả không chỉ ra điều gì đã khắc phục. Có thể giữ nguồn/cấu hình/toolchain, giảm số job phù hợp tài nguyên rồi thử lại và ghi log riêng. Nếu bằng chứng chỉ ra nguyên nhân khác, xử lý nguyên nhân đó thay vì giữ giả thuyết thiếu RAM.

### Bài 9

Đuôi `.deb` không bảo đảm được Livepatch bao phủ hoặc thuộc vòng đời kernel chính thức.

Đóng gói giúp quản lý cài/gỡ và tích hợp theo cơ chế gói. Cần xác định nguồn/cấu hình, phiên bản, chữ ký, dòng cập nhật, phạm vi dịch vụ và người chịu trách nhiệm xây lại. Kiểm tra hỗ trợ theo sản phẩm thực tế, không theo hình thức tên tệp.

### Bài 10

Module cần để truy cập filesystem gốc phải sẵn có trước khi sử dụng được filesystem chứa bộ module thông thường. Nếu không có trong initramfs hoặc thiếu phụ thuộc cần thiết, máy có thể không tới được root filesystem.

Cần xét ảnh kernel, module, firmware khi liên quan, initramfs, tham số và mục boot. Có kernel cũ trên đĩa chưa đủ nếu không thể chọn nó qua console hoặc bộ module/initramfs tương ứng đã bị mất.

### Bài 11

Kết quả gợi ý xem xét khác biệt của bản tùy biến. Nó chưa chỉ ra patch nào vì nhiều yếu tố có thể thay đổi cùng lúc.

Cần định danh hai nguồn, patch, cấu hình, toolchain, module ngoài cây, log, taint khi liên quan và các bước tái hiện giống nhau. Dùng những so sánh có kiểm soát để thu hẹp, không kết luận từ một nhãn “custom”.

### Bài 12

Taint chỉ ghi nhận các loại sự kiện/trạng thái được kernel theo dõi. Không có cờ không phải bằng chứng hỗ trợ dịch vụ hoặc chứng minh không có bug.

Khi báo lỗi vẫn cần nguồn, cấu hình, phiên bản, module liên quan, log và cách tái hiện. Nếu có cờ taint, ghi và giải thích thay vì giấu hoặc cố xóa dấu vết.

## 18. Phiếu báo cáo bài thực hành

~~~text
Mục tiêu:
- Điều cần học hoặc giả thuyết cần kiểm tra:
- Tiêu chí đạt:
- Phạm vi: cấu hình / build / chưa cài

Môi trường:
- Loại máy:
- Kernel đang chạy:
- Kiến trúc máy build và kiến trúc đích:
- Toolchain:
- Tài nguyên và số job:

Nguồn:
- Upstream / Ubuntu / nguồn khác:
- Bản phát hành/tag/commit:
- Cách xác minh nguồn:
- Bản vá hoặc thay đổi cục bộ:

Cấu hình:
- Baseline:
- Đường dẫn source:
- Đường dẫn output:
- Cấu hình trước/sau:
- Thay đổi có chủ ý:
- Thay đổi do giải quyết phụ thuộc:
- Release mà hệ thống build báo:

Build:
- Lệnh thực hiện:
- Mã thoát:
- Log:
- Sản phẩm xác định được:
- Nếu lỗi: bước lỗi cụ thể và bằng chứng:
- Nếu sửa: chỉ thay yếu tố nào:

Giới hạn:
- Chưa cài sản phẩm:
- Chưa boot:
- Chưa kiểm thử runtime:
- Chưa đánh giá hỗ trợ/cập nhật cho triển khai:
- Việc còn cần làm:
~~~

Nếu chỉ cấu hình, ghi rõ chưa chạy build. Nếu build thất bại, ghi lỗi và trạng thái sản phẩm; không điền “đạt” chỉ vì có một tệp cũ nằm trong thư mục.

Một kết luận phù hợp với nhánh thành công của bài này:

> Đã xác định nguồn, tạo cấu hình riêng, thêm chuỗi nhận diện và build với mã thoát 0. Đã đối chiếu release cùng sản phẩm trong output của lần này. Kernel đang chạy không thay đổi. Chưa cài, boot hoặc kiểm thử thiết bị; chưa coi sản phẩm là kernel production được hỗ trợ.

Một kết luận phù hợp với nhánh chưa build:

> Đã hoàn thành cấu hình và ghi nhận khác biệt. Chưa build vì môi trường chưa đủ tài nguyên. Không có thay đổi tới kernel đang chạy.

## 19. Các câu hỏi tự kiểm tra cuối bài

- Tôi đang dùng đúng loại nguồn cho mục tiêu hay đang trộn upstream với quy trình Ubuntu?
- Tôi có biết cấu hình cuối ở đâu và giải thích được các thay đổi không?
- Tôi phân biệt được chọn `m` với việc module đã được cài/nạp chưa?
- Tôi có log, mã thoát và sản phẩm của cùng một lần build không?
- Tôi có đang dùng kích thước hoặc tốc độ build làm thay cho kiểm thử runtime không?
- Nếu thử boot trong một nhiệm vụ sau, ai chuẩn bị initramfs, chữ ký và fallback?
- Ai theo dõi bản vá và chịu trách nhiệm cho lần build tiếp theo?
- Tôi có mô tả đúng giới hạn hỗ trợ thay vì suy ra từ tên gói hay giá trị taint không?

Tự build là một công cụ hữu ích khi mục tiêu và bằng chứng rõ ràng. Với máy học, điểm đạt đầu tiên là hiểu và kiểm soát được quá trình tạo sản phẩm. Việc vận hành sản phẩm đó cần thêm một quy trình triển khai, kiểm thử và bảo trì tương xứng.
