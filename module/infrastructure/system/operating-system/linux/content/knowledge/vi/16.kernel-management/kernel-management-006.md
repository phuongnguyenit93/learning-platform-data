# Liệt kê, nạp và gỡ module bằng lsmod, modprobe, modinfo

Một thiết bị chưa hoạt động không đồng nghĩa với việc phải nạp thêm driver. Trước khi thay đổi kernel, cần trả lời ba câu hỏi khác nhau: module có trong kernel đang chạy không, tệp module có sẵn cho đúng kernel không và thiết bị đã được driver tiếp nhận chưa. Bài học này xây dựng quy trình quan sát trước, xem trước kế hoạch rồi mới nạp hoặc gỡ trong một máy ảo phù hợp.

Môi trường minh họa là Ubuntu với Bash và bộ công cụ `kmod`. Tên module dùng trong phần thực hành là `dummy`, một driver thiết bị mạng giả. Phần bắt buộc chỉ đọc thông tin. Phần thay đổi trạng thái là tùy chọn, thực hiện trên máy ảo dùng riêng cho việc học; không cần làm phần này để hoàn thành bài nếu môi trường không đáp ứng điều kiện.

## 1. Mục tiêu và phạm vi

Sau bài học, bạn có thể:

- Phân biệt tính năng được biên dịch sẵn vào kernel với module có thể nạp.
- Đọc `lsmod` và giải thích đúng các cột `Module`, `Size`, `Used by`.
- Dùng `modinfo` để tìm vị trí, tham số và thông tin phụ thuộc của một module.
- Xem trước hành vi của `modprobe`, nhận biết ảnh hưởng của cấu hình và phụ thuộc.
- Nạp, kiểm chứng và gỡ một module thử nghiệm trong phạm vi đã xác định.
- Thu thập bằng chứng khi thao tác thất bại, thay vì ép kernel bỏ qua kiểm tra.

Bài này không cài kernel, biên dịch driver, sửa cấu hình tự nạp khi khởi động hay tạo chính sách blacklist. Các thao tác đó có vòng đời riêng; không cần thực hiện chỉ để học ba công cụ trong tiêu đề.

## 2. Module là mã chạy trong kernel

Kernel có thể được xây dựng theo hai cách đối với một tính năng:

| Cách xây dựng | Đặc điểm | Hệ quả khi quan sát |
|---|---|---|
| Tích hợp sẵn, thường gọi là built-in | Mã là một phần của ảnh kernel | Không xuất hiện như một module được nạp trong `lsmod` |
| Module có thể nạp, thường gọi là loadable module | Mã được lưu riêng, thường dưới dạng tệp `.ko` hoặc biến thể nén | Có thể được nạp vào kernel và xuất hiện trong danh sách module |

Một module không phải tiến trình người dùng. Không tìm PID của module để dùng `kill`; cũng không quản lý module như một dịch vụ bằng `systemctl restart`. Module có thể cung cấp driver phần cứng, hệ thống tệp, tính năng mạng hoặc chức năng khác mà nhiều tiến trình và thiết bị cùng sử dụng.

Cần tách ba loại tên:

| Loại tên | Ví dụ | Ý nghĩa |
|---|---|---|
| Tên module | `dummy` | Tên dùng với công cụ quản lý module |
| Tệp module | Một đường dẫn kết thúc bằng `dummy.ko`, `dummy.ko.xz` hoặc `dummy.ko.zst` | Mã module trên đĩa |
| Tên thiết bị | Chẳng hạn `dummy0` nếu một thiết bị giả đã được tạo | Một đối tượng do driver quản lý |

Nạp driver không nhất thiết tạo ra thiết bị mong muốn. Một driver có thể quản lý nhiều thiết bị, không có thiết bị nào hoặc chưa tìm được phần cứng tương thích. Ngược lại, một thiết bị có thể đang hoạt động nhờ driver built-in dù bạn không thấy tên tương ứng trong `lsmod`.

## 3. Chọn đúng nguồn bằng chứng

| Câu hỏi cần trả lời | Công cụ hoặc nguồn thích hợp | Giới hạn của kết luận |
|---|---|---|
| Module nào đang được nạp? | `lsmod`, `/proc/modules` | Không liệt kê toàn bộ tính năng built-in |
| Module có thông tin gì trên đĩa? | `modinfo` | Không chứng minh module đang được nạp |
| Khi yêu cầu nạp, hệ thống dự định làm gì? | `modprobe -n -v`, `modprobe --show-depends` | Chưa kiểm tra thành công ở thời điểm kernel thực sự nạp |
| Thiết bị đã gắn với driver nào? | Công cụ theo loại thiết bị, ví dụ `lspci -k` cho thiết bị PCI | Không thể dùng một công cụ cho mọi loại thiết bị |
| Tính năng có thực sự hoạt động? | Kiểm tra chức năng phù hợp và log kernel | Cần xác định tiêu chí riêng của tính năng |

Ví dụ: bạn thấy một driver mạng trong `lsmod`. Bằng chứng đó chưa cho biết card mạng nào dùng driver, liên kết vật lý đã lên hay địa chỉ IP đã đúng. Nếu chỉ cần chẩn đoán kết nối, gỡ rồi nạp lại driver ngay có thể làm mất cả phiên SSH đang dùng.

`/proc/modules` là danh sách module đã nạp do kernel cung cấp; `lsmod` trình bày dữ liệu này dưới dạng dễ đọc. Đây là ảnh chụp trạng thái ở thời điểm đọc, có thể thay đổi khi thiết bị hoặc dịch vụ yêu cầu module. Xem [proc_modules(5)](https://man7.org/linux/man-pages/man5/proc_modules.5.html) và [lsmod(8)](https://manpages.debian.org/bookworm/kmod/lsmod.8.en.html).

## 4. Ghi nhận kernel và môi trường trước khi tra cứu

Chạy các lệnh đọc sau trong máy Ubuntu:

~~~bash
uname -r
uname -m
modprobe --version
~~~

- `uname -r` cho biết bản phát hành của kernel đang chạy.
- `uname -m` cho biết kiến trúc mà kernel báo cáo.
- `modprobe --version` giúp xác định phiên bản công cụ khi đối chiếu tài liệu.

Theo quy ước của công cụ, cây module được tìm theo kernel đang chạy, thường tại `/lib/modules/$(uname -r)`. Trên hệ thống có bố trí thư mục hợp nhất, đường dẫn có thể đi qua liên kết sang `/usr/lib`. Không tự chuyển cây module giữa các phiên bản chỉ vì tên tệp giống nhau.

Có thể ghi lại thư mục mục tiêu:

~~~bash
kernel_release=$(uname -r)
printf 'Kernel đang chạy: %s\n' "$kernel_release"
ls -ld "/lib/modules/$kernel_release"
~~~

Nếu thư mục không tồn tại, giữ nguyên lỗi làm bằng chứng. Chưa đủ cơ sở để kết luận kernel hỏng, càng chưa đủ để sao chép một tệp `.ko` từ máy khác sang.

### 4.1. Khác biệt khi ở trong container

Container thông thường dùng chung kernel với máy chủ. `uname -r` bên trong container có thể cho biết kernel máy chủ, trong khi filesystem container không chứa cây module tương ứng. Container cũng thường không có quyền nạp module.

Vì vậy, một lỗi “không tìm thấy module” trong container có thể phản ánh thiếu dữ liệu trên filesystem; một lỗi quyền có thể phản ánh giới hạn của môi trường. Không chuyển container thành privileged để làm phần thực hành này. Hãy hoàn thành phần đọc bằng dữ liệu có sẵn hoặc dùng máy ảo Ubuntu riêng.

### 4.2. Phân biệt kernel đang chạy và kernel đã cài

Sau khi cài thêm một kernel, máy vẫn có thể đang chạy kernel cũ cho tới lần khởi động tiếp theo. Tra cứu module cho một kernel đã cài khác không làm kernel đó trở thành kernel đang chạy.

Trong báo cáo, luôn ghi cả “kernel đang chạy” và “kernel được tra cứu” nếu hai giá trị khác nhau. Chỉ ghi “Ubuntu phiên bản nào” chưa đủ để xác định tập module hiện tại.

## 5. Đọc lsmod đúng mức

~~~bash
lsmod
~~~

Ví dụ minh họa sau được dựng để giải thích cột, không phải kết quả mà mọi Ubuntu phải có:

~~~text
Module                  Size  Used by
lab_front              24576  0
lab_core               40960  1 lab_front
~~~

Trong ví dụ, `lab_front` sử dụng `lab_core`. Các tên `lab_front` và `lab_core` chỉ dùng cho bài tập trên giấy; không thử nạp chúng.

| Cột | Cách đọc | Điều không được suy ra |
|---|---|---|
| `Module` | Tên module trong danh sách đang nạp | Tên thiết bị hoặc tên gói APT |
| `Size` | Số liệu kích thước module do kernel cung cấp | Dung lượng tệp nén trên đĩa hoặc tổng RAM của mọi tài nguyên do driver cấp phát |
| `Used by` | Số tham chiếu và, khi có, tên module sử dụng nó | Danh sách đầy đủ tiến trình đang dùng mọi tài nguyên liên quan |

Ở dòng `lab_core`, tên `lab_front` bên phải giúp nhận biết hướng phụ thuộc. Đọc ngược quan hệ sẽ dẫn tới ý định gỡ sai module.

Giá trị `0` không phải giấy phép gỡ một driver bất kỳ. Trước khi gỡ còn phải biết vai trò của driver, thiết bị do nó quản lý, cấu hình gỡ, phạm vi ảnh hưởng và khả năng phục hồi. Danh sách có thể thay đổi ngay sau khi bạn đọc.

Để tìm đúng tên ở cột đầu:

~~~bash
lsmod | awk '$1 == "dummy" {print}'
~~~

Cách này tránh nhầm một tên chỉ xuất hiện trong phần `Used by`. Nếu không có dòng kết quả, kết luận phù hợp là “không thấy module loadable tên dummy trong ảnh chụp lsmod này”. Chưa thể kết luận “kernel không hỗ trợ dummy”.

Có thể đối chiếu nguồn thô:

~~~bash
cat /proc/modules
~~~

Không cần phân tích địa chỉ bộ nhớ hoặc sao chép toàn bộ đầu ra vào báo cáo. Chọn thông tin liên quan đến câu hỏi, kèm thời điểm quan sát.

## 6. Dùng modinfo để đọc thông tin module

~~~bash
modinfo dummy
~~~

Lệnh tra cứu theo tên, không nạp module. Nếu module không có trong cây đang được tra cứu, lệnh có thể báo lỗi; đây vẫn là một kết quả hữu ích.

Các trường thường gặp:

| Trường | Câu hỏi được hỗ trợ | Giới hạn |
|---|---|---|
| `filename` | Công cụ tìm thấy module ở đâu? | Không chứng minh tệp đó đang chạy trong kernel |
| `description` | Module tự mô tả chức năng gì? | Không phải kiểm thử chức năng |
| `license` | Thông tin giấy phép được khai báo là gì? | Không phải kết luận kiểm toán toàn bộ mã nguồn |
| `alias` | Những bí danh hoặc mẫu thiết bị nào được khai báo? | Không chứng minh một thiết bị cụ thể đã gắn với driver |
| `depends` | Module khai báo phụ thuộc nào? | Không mô tả toàn bộ cấu hình alias, install hoặc softdep |
| `parm` | Module công bố tham số nạp nào? | Không phải giá trị tham số đang có hiệu lực |
| `vermagic` | Thông tin tương thích được gắn với bản dựng là gì? | Không thay thế các kiểm tra của kernel |
| `signer` | Module có khai báo bên ký nào? | Không chứng minh kernel hiện tại tin cậy chữ ký đó |

Một số trường có thể không có, có nhiều giá trị hoặc khác giữa các bản dựng. Không dùng việc thiếu trường `version` để kết luận module không có phiên bản tương thích; nhiều module đi cùng kernel không dùng trường này theo cách người học mong đợi.

Các truy vấn ngắn:

~~~bash
modinfo -n dummy
modinfo -p dummy
modinfo -F depends dummy
modinfo -F vermagic dummy
modinfo -F signer dummy
~~~

`-n` chỉ lấy tên tệp; `-p` lấy danh sách tham số; `-F` chọn trường. Một trường rỗng cần được ghi nhận là rỗng, không tự điền bằng suy đoán. Ví dụ `depends` rỗng không có nghĩa “module an toàn để gỡ trong mọi hoàn cảnh”. Cách tra cứu và tùy chọn được mô tả trong [modinfo(8)](https://manpages.debian.org/bookworm/kmod/modinfo.8.en.html).

### 6.1. Tra cứu cho một kernel khác

Cú pháp sau là mẫu, không chạy nguyên chữ `RELEASE`:

~~~text
modinfo -k RELEASE dummy
~~~

Thay `RELEASE` bằng đúng tên bản kernel đã có dữ liệu trên máy. Lựa chọn này chỉ đổi tập thông tin được đọc. Nó không khởi động kernel khác và không nạp module vào một kernel không chạy.

Nếu `modinfo -k` tìm thấy module cho kernel B nhưng `uname -r` cho biết kernel A, bạn mới có bằng chứng về cây module B. Muốn đánh giá khả năng nạp hiện tại phải quay lại kernel A.

### 6.2. Tham số khai báo và giá trị đang chạy

`modinfo -p` cho biết tên, kiểu hoặc mô tả tham số do module công bố. Nó không truy vấn giá trị runtime.

Một số tham số được xuất hiện trong `/sys/module/TEN_MODULE/parameters/`, tùy cách module khai báo quyền truy cập và khả năng của kernel. Không phải mọi tham số đều có tệp ở đó; thiếu tệp không đồng nghĩa tham số không tồn tại. Trong bài này chỉ đọc các tệp phù hợp khi có quyền, không ghi giá trị vào sysfs.

Đặc biệt, không lấy việc `modinfo` hiển thị tham số `numdummies` làm bằng chứng rằng thư mục sysfs bắt buộc phải cho đọc tham số này. Dữ liệu công bố của tệp module và giao diện runtime phục vụ hai mục đích khác nhau.

## 7. modprobe tổ chức việc nạp và gỡ như thế nào?

`modprobe` là lựa chọn thông thường khi làm việc theo tên module. Công cụ xem cây module, thông tin phụ thuộc và cấu hình trước khi yêu cầu kernel thực hiện thao tác. Trong khi đó, `insmod` làm việc ở mức thấp hơn với một tệp module; tự chỉ định tệp không giúp bạn có đầy đủ cơ chế giải quyết phụ thuộc của `modprobe`.

Với bộ công cụ kmod, dấu gạch ngang và gạch dưới được quy đổi trong tên module. Tuy vậy, khi đọc kết quả và lập báo cáo, nên dùng tên thực tế xuất hiện ở cột `Module` để việc đối chiếu rõ ràng.

### 7.1. Phụ thuộc và thứ tự

Giả sử module giả định `lab_front` cần các chức năng do `lab_core` cung cấp:

~~~text
lab_front  ──cần──>  lab_core
~~~

Khi yêu cầu nạp `lab_front`, hệ thống cần có `lab_core` trước. Khi gỡ, `lab_core` chưa thể bị lấy đi nếu `lab_front` vẫn giữ tham chiếu tới nó.

Thông tin tra cứu phụ thuộc được `depmod` tạo trong cây module, bao gồm `modules.dep.bin` mà `modprobe` sử dụng. Việc cài đặt gói kernel/module thường phối hợp cập nhật những chỉ mục này. Bài đọc cơ bản không cần chạy `depmod` để “làm mới cho chắc”; chỉ cân nhắc sửa chỉ mục sau khi đã xác định lỗi và quy trình quản lý module của hệ thống. Xem [depmod(8)](https://manpages.debian.org/bookworm/kmod/depmod.8.en.html).

Hai nguồn có vai trò khác nhau:

| Nguồn | Điều bạn đang xem |
|---|---|
| `modinfo -F depends dummy` | Phụ thuộc được khai báo trong thông tin module |
| `modprobe --show-depends dummy` | Cách công cụ phân giải module/alias, với những ảnh hưởng cấu hình liên quan |

Không yêu cầu hai đầu ra phải giống hệt về hình thức. Một đầu ra có thể là danh sách tên; đầu kia có thể là các dòng chỉ ra tệp sẽ được dùng.

### 7.2. Xem trước trước khi nạp

~~~bash
modprobe -n -v dummy numdummies=0
modprobe --show-depends dummy
~~~

- `-n`, hay `--dry-run`, không thực hiện nạp/gỡ và không chạy lệnh `install`/`remove` được cấu hình.
- `-v` làm rõ các hành động dự kiến.
- `--show-depends` liệt kê phụ thuộc kể cả module đích; có thể cho thấy một lệnh `install` thay cho đường nạp thông thường mà không thực thi lệnh đó.

Kết quả dạng `insmod ...` trong bản xem trước là mô tả kế hoạch. Không sao chép dòng đó rồi tự chạy `insmod` để bỏ qua công cụ điều phối.

Nếu module đã nạp, đầu ra dry-run có thể không giống tình huống module chưa nạp. Một kế hoạch rỗng cũng cần được giải thích cùng trạng thái hiện tại, không diễn giải thành “không có module nào liên quan”.

Dry-run không đưa mã vào kernel nên chưa thể chứng minh chữ ký được chấp nhận, tham số hợp lệ ở bước khởi tạo hay việc cấp phát tài nguyên sẽ thành công. Đó là lý do cần kiểm tra sau thao tác thật. Các tùy chọn được định nghĩa trong [modprobe(8)](https://manpages.debian.org/bookworm/kmod/modprobe.8.en.html).

### 7.3. Cấu hình có thể thay đổi ý nghĩa của yêu cầu

Đọc cấu hình hiệu lực:

~~~bash
modprobe -c
~~~

Có thể dùng trình xem nếu đầu ra dài:

~~~bash
modprobe -c | less
~~~

Các loại dòng cần nhận diện:

| Chỉ thị | Tác động cần hiểu |
|---|---|
| `alias` | Một tên hoặc mẫu có thể dẫn tới module khác |
| `options` | Bổ sung tham số khi nạp module |
| `softdep` | Bổ sung quan hệ nạp trước/sau theo cấu hình |
| `install` | Có thể thay việc nạp thông thường bằng một lệnh shell |
| `remove` | Có thể thay cách xử lý yêu cầu gỡ bằng một lệnh shell |
| `blacklist` | Ảnh hưởng việc dùng alias nội bộ; không phải lệnh cấm tuyệt đối cho mọi cách nạp |

Đây là lý do cần kiểm tra trước khi thêm `sudo`. Một tên module quen thuộc có thể đang đi qua chính sách riêng của máy. Không dùng tùy chọn bỏ qua cấu hình chỉ để làm bài thực hành đi tiếp.

Ví dụ chỉ để đọc, không tạo tệp cấu hình:

~~~text
options dummy numdummies=2
~~~

Nếu máy có cấu hình tương tự mà bạn định dùng `numdummies=0`, không tự giả định giá trị mong muốn chắc chắn thắng trong mọi cách tổ chức tùy chọn. Hãy đọc cấu hình, dòng lệnh kernel khi liên quan và kế hoạch cuối cùng. Trong phần thực hành tùy chọn của bài này, cấu hình đặc biệt như vậy là điều kiện dừng thay vì điều kiện phải sửa.

Có thể lọc để tìm dòng có từ `dummy`:

~~~bash
modprobe -c | grep -E '(^|[[:space:]])dummy([[:space:]]|$)'
~~~

Bộ lọc này chỉ là điểm bắt đầu. Nó không thay thế việc đọc kế hoạch phân giải: mẫu alias, chuỗi phụ thuộc hoặc tên khác có thể làm phát sinh hành động mà một phép tìm từ đơn lẻ chưa thể hiện đầy đủ.

Định nghĩa của `blacklist` tập trung vào alias nội bộ do module khai báo. Việc một dòng blacklist tồn tại không đủ để kết luận một lệnh nạp trực tiếp nhất định sẽ bị chặn. Không thử các biến thể vượt chính sách trên máy quản trị chung. Xem [modprobe.d(5)](https://manpages.debian.org/bookworm/kmod/modprobe.d.5.en.html).

### 7.4. Thành công của lệnh và thay đổi trạng thái là hai bằng chứng

Thông thường, yêu cầu nạp một module đã có hoặc gỡ một module không có có thể kết thúc thành công mà không làm gì thêm. Vì vậy:

~~~text
Mã thoát 0
    ↓
Lệnh không báo thất bại theo ngữ nghĩa của công cụ
    ↓
Cần kiểm tra riêng: có thay đổi không, trạng thái cuối là gì?
~~~

Để lưu mã thoát, lấy `$?` ngay sau lệnh đang xét. Nếu chạy một lệnh khác trước, `$?` sẽ phản ánh lệnh mới nhất đó.

Trong ví dụ thực hành:

~~~bash
sudo modprobe -v dummy numdummies=0
load_rc=$?
printf 'Mã thoát khi nạp: %s\n' "$load_rc"
~~~

Ba dòng này chỉ thực hiện ở phần tùy chọn sau khi đã thỏa điều kiện. Không chạy ở máy thật chỉ vì chúng xuất hiện trong phần giải thích.

Sau đó phải đối chiếu `lsmod`, log và tiêu chí chức năng. Không có thông báo trên màn hình cũng không thay thế việc kiểm tra mã thoát.

## 8. Gỡ module: xác định phạm vi trước

Cú pháp gỡ theo tên:

~~~text
modprobe -r TEN_MODULE
~~~

Tên `TEN_MODULE` là chỗ giữ chỗ. Không chọn một driver đang quản lý mạng, lưu trữ, hệ thống tệp hay chức năng đang sử dụng để thử.

`modprobe -r` có thể tiếp tục thử gỡ các phụ thuộc không còn được sử dụng. Vì vậy, phạm vi dự kiến có thể rộng hơn một tên được gõ. Trước khi thực hiện, xem:

~~~bash
modprobe -n -v -r dummy
~~~

Đối chiếu từng tên trong kế hoạch với trạng thái trước bài thực hành. Trong bài này, nếu kế hoạch liên quan thêm module mà bạn chưa xác định được vai trò, dừng phần thay đổi.

`rmmod` cung cấp thao tác gỡ đơn giản hơn và không phải công cụ ưu tiên cho việc xử lý phụ thuộc thường ngày. Không chuyển sang `rmmod` chỉ vì `modprobe -r` báo module đang được dùng. Xem [rmmod(8)](https://manpages.debian.org/bookworm/kmod/rmmod.8.en.html).

### 8.1. “Đang được dùng” là thông tin cần điều tra

Nếu thao tác trả về lỗi module đang được dùng:

1. Ghi mã thoát và thông báo nguyên văn.
2. Đọc lại `lsmod` và các module đang giữ tham chiếu.
3. Xác định thiết bị, dịch vụ hoặc chức năng có liên quan.
4. Giữ nguyên trạng thái nếu chưa hiểu tác động.
5. Chỉ lên kế hoạch dừng người dùng của module trong một công việc quản trị riêng, có phạm vi rõ ràng.

Không ép gỡ, không dừng ngẫu nhiên dịch vụ, không unmount tài nguyên để đạt một kết quả bài học. Module chạy trong kernel; việc phá vỡ quan hệ sử dụng có thể làm ảnh hưởng cả máy.

### 8.2. Những việc gỡ module không thực hiện

Gỡ thành công không xóa gói phần mềm chứa module, không xóa tệp `.ko` và không tạo chính sách cho lần khởi động sau. Một yêu cầu thiết bị hoặc cơ chế tự động có thể làm module được nạp lại.

Nếu quan sát thấy module quay lại, không kết luận ngay lệnh gỡ trước đó thất bại. Cần xét mốc thời gian, mã thoát, ảnh chụp ngay sau gỡ và hoạt động phát sinh sau đó.

## 9. Chữ ký, tính tương thích và quyền

Kernel là nơi kiểm tra việc chấp nhận module. Một tệp đọc được bằng `modinfo` vẫn có thể bị từ chối khi nạp.

| Nhóm kiểm tra | Ví dụ điều cần đối chiếu |
|---|---|
| Phiên bản và giao diện kernel | Module có được xây cho kernel/giao diện tương ứng không? |
| Kiến trúc | Có đang dùng nhầm tệp cho kiến trúc khác không? |
| Ký module và chính sách tin cậy | Chữ ký có hợp lệ và được chấp nhận không? |
| Tham số | Tên, kiểu và giá trị tham số có phù hợp không? |
| Quyền và chính sách hệ thống | Môi trường có cho phép thao tác với kernel không? |

Trường `signer` không thay thế xác minh của kernel. Cơ chế ký module kiểm tra chữ ký khi nạp; việc có tên bên ký không tự chứng minh khóa đó được kernel hiện tại tin cậy. Xem [tài liệu ký module của Linux kernel](https://docs.kernel.org/admin-guide/module-signing.html).

Ubuntu có thể thực thi kiểm tra module khi Secure Boot được sử dụng. Khi bị từ chối bởi chính sách chữ ký, ghi nhận lỗi và xử lý theo quy trình quản lý driver của hệ thống. Không tắt Secure Boot hay ép bỏ kiểm tra để làm phần thực hành thành công. Tài liệu nền tảng: [Ubuntu Secure Boot](https://documentation.ubuntu.com/security/security-features/platform-protections/secure-boot/).

Quyền root cũng không bảo đảm mọi thao tác đều được phép: container, cấu hình kernel và chính sách bảo vệ có thể giới hạn việc nạp hoặc gỡ. Thêm nhiều lần `sudo` không sửa được vấn đề tương thích hay chữ ký.

## 10. Thực hành A — khảo sát mà không đổi trạng thái

### 10.1. Yêu cầu và sản phẩm

Bạn cần một terminal Ubuntu có công cụ đang học. Không cần quyền quản trị để thực hiện các truy vấn thông thường. Nếu một nguồn log hoặc tệp bị giới hạn quyền, ghi nhận giới hạn đó; không coi việc thiếu quyền đọc là bằng chứng module không tồn tại.

Sản phẩm là một phiếu khảo sát ngắn: kernel đang chạy, kết quả tra cứu `dummy`, trạng thái nạp, kế hoạch phân giải và các kết luận chưa đủ bằng chứng.

Các lệnh được chia thành nhóm để bạn đọc kết quả giữa các nhóm. Không gộp thành một script nạp/gỡ tự động.

### 10.2. Bước A1 — xác định ngữ cảnh

~~~bash
date -Is
uname -r
uname -m
modprobe --version
~~~

Ghi máy là máy ảo, máy vật lý hay container. Nếu là container, phần này vẫn có giá trị quan sát nhưng không đủ điều kiện làm thực hành B.

### 10.3. Bước A2 — đọc trạng thái và thông tin

~~~bash
lsmod
lsmod | awk '$1 == "dummy" {print}'
modinfo dummy
~~~

Sau đó chọn các trường cần báo cáo:

~~~bash
modinfo -n dummy
modinfo -p dummy
modinfo -F depends dummy
modinfo -F vermagic dummy
modinfo -F signer dummy
~~~

Nếu `modinfo` báo không tìm thấy, không cần lặp lại vô hạn các truy vấn trường. Ghi nguyên văn lỗi, tên kernel và nơi tra cứu. Không cài thêm gói chỉ để buộc mọi dòng trong bài cho kết quả giống nhau.

Phân loại kết quả theo bảng:

| Quan sát | Cách ghi nhận |
|---|---|
| Có dòng `dummy` trong `lsmod` | Module loadable đang có trong ảnh chụp trạng thái |
| Không có dòng, `modinfo` chỉ ra tệp phù hợp | Có thông tin trên đĩa; chưa thấy module trong danh sách nạp |
| Công cụ thể hiện module built-in | Chức năng tích hợp không được quản lý như một module loadable |
| Không có dòng và tra cứu báo không tìm thấy | Chưa tìm được module theo ngữ cảnh tra cứu hiện tại |
| Module đang nạp nhưng không tìm được tệp hiện tại | Có khác biệt giữa trạng thái kernel và dữ liệu trên đĩa; cần điều tra, không tự gỡ |

Dòng cuối có thể gặp khi cây module hoặc gói trên đĩa đã thay đổi trong khi kernel còn chạy. Không biến một lỗi đọc metadata thành yêu cầu thay đổi trạng thái kernel.

### 10.4. Bước A3 — đọc kế hoạch và chính sách liên quan

Nếu tra cứu module phù hợp đã thành công:

~~~bash
modprobe -n -v dummy numdummies=0
modprobe --show-depends dummy
modprobe -c | grep -E '(^|[[:space:]])dummy([[:space:]]|$)'
~~~

Đối chiếu với cấu hình đầy đủ khi cần:

~~~bash
modprobe -c | less
~~~

Đọc thêm dòng lệnh kernel để biết có tham số module hoặc chính sách liên quan không:

~~~bash
cat /proc/cmdline
~~~

Không sửa dòng lệnh kernel. Nếu thông tin sẽ được chia sẻ ra ngoài môi trường học, chỉ đưa phần có liên quan và loại bỏ dữ liệu riêng của máy khi cần.

Câu hỏi ghi vào phiếu:

1. Kế hoạch có chỉ ra tệp module thuộc đúng kernel đang chạy không?
2. Có thêm phụ thuộc, alias hoặc lệnh shell thay thế không?
3. Có cấu hình tham số `dummy` hoặc chính sách mà bạn chưa hiểu không?
4. Có khác biệt nào giữa `modinfo -F depends` và `--show-depends` cần giải thích không?
5. Những phần nào bạn chỉ biết từ tệp trên đĩa, chưa kiểm chứng ở runtime?

Nếu bộ lọc không có dòng, ghi “không thấy dòng chứa từ dummy bằng bộ lọc này”. Đừng nâng kết luận thành “toàn bộ cấu hình hoàn toàn không ảnh hưởng”.

### 10.5. Tiêu chí hoàn thành thực hành A

Bạn hoàn thành khi đưa ra kết luận có giới hạn, ví dụ:

> Trên kernel đang chạy đã ghi nhận, không có dòng dummy trong lsmod. modinfo tìm thấy một tệp trong cây module của kernel này và công bố tham số numdummies. Dry-run chỉ ra kế hoạch nạp thông thường. Chưa nạp module, chưa kiểm tra việc kernel chấp nhận tệp và chưa kiểm tra chức năng thiết bị.

Nếu máy thiếu module, kết luận phù hợp có thể là:

> Không tìm được metadata dummy trong ngữ cảnh hiện tại. Đã ghi kernel, môi trường và lỗi. Chưa có bằng chứng để xác định nguyên nhân thuộc gói module, filesystem container hay lựa chọn kernel. Không thay đổi trạng thái.

Hai báo cáo đều có thể đạt yêu cầu. Điều được đánh giá là khả năng đọc bằng chứng và xác định giới hạn.

## 11. Thực hành B — tùy chọn nạp rồi gỡ dummy trên máy ảo

### 11.1. Vì sao dùng dummy với numdummies=0?

`dummy` cung cấp driver cho thiết bị mạng giả. Tham số `numdummies` quy định số thiết bị giả được tạo lúc khởi tạo. Chọn `0` nhằm nạp driver mà không tạo các interface ban đầu theo tham số này.

Trong mã nguồn Linux tham chiếu, vòng tạo thiết bị chạy theo điều kiện số đếm nhỏ hơn `numdummies`; giá trị `0` bỏ qua vòng đó. Nguồn tham khảo: [dummy.c của Linux v6.8](https://github.com/torvalds/linux/blob/v6.8/drivers/net/dummy.c). Vẫn phải kiểm tra `modinfo -p dummy` trên máy đang học vì bản dựng và cách đóng gói của môi trường có thể khác.

Đây vẫn là thay đổi kernel của máy ảo. Driver được đăng ký không đồng nghĩa một interface đã được tạo; bài này chủ ý kiểm chứng vòng đời module, không kiểm chứng truyền gói qua một interface dummy. Không cần tạo interface, gán IP hay sửa route.

### 11.2. Điều kiện bắt buộc trước khi thay đổi

Chỉ tiếp tục khi **tất cả** các điều sau đúng:

| Điều kiện | Bằng chứng cần có |
|---|---|
| Máy ảo Ubuntu dùng riêng cho học, có quyền quản trị và cách khôi phục | Bạn quản lý máy ảo, không phụ thuộc phiên mạng quan trọng |
| Không phải container | Ngữ cảnh môi trường đã được xác định |
| `dummy` chưa được nạp hoặc sử dụng trước bài | Không có dòng trong `lsmod`, không có dấu hiệu module đã hiện diện và không có interface dummy |
| Module có thể nạp cho kernel đang chạy | `modinfo -n` chỉ tới tệp module phù hợp, không phải kết quả built-in |
| Có tham số `numdummies` phù hợp | Đọc được thông tin bằng `modinfo -p` |
| Kế hoạch chỉ có hành động thông thường đã hiểu | Dry-run và phụ thuộc không đưa thêm phạm vi chưa xác định |
| Không có cấu hình/policy đặc biệt liên quan | Không có hook, tùy chọn xung đột, softdep hoặc blacklist mà bài này phải xử lý |

Nếu `dummy` đã có trước bài, **không gỡ nó để tạo trạng thái sạch**. Bỏ qua phần thay đổi và sử dụng kết quả thực hành A.

Nếu chỉ thấy thông tin built-in hoặc không xác định chắc module loadable, bỏ qua phần nạp/gỡ. Nếu gặp kiểm tra chữ ký hoặc giới hạn quyền, giữ lỗi làm kết quả; không thay chính sách hệ thống để đạt điều kiện.

### 11.3. Bước B1 — chụp trạng thái nền

Đọc lại trạng thái ngay trước khi nạp:

~~~bash
date -Is
lsmod | awk '$1 == "dummy" {print}'
ls -ld /sys/module/dummy
ip -brief link
ip -d link show type dummy
~~~

Khi chưa có module, lệnh `ls -ld /sys/module/dummy` có thể báo không tồn tại. Ghi nhận đó là kết quả mong đợi cho nhánh thực hành này, không tạo thủ công thư mục.

Một thư mục trong `/sys/module` không phải tệp module trên đĩa. Sự hiện diện của nó là lý do cần xét module đã nạp hoặc built-in, không phải lý do xóa thư mục.

Đọc và lưu các interface hiện có để so sánh. Nếu đã có interface dummy hoặc có dấu hiệu một dịch vụ đang sử dụng chức năng này, dừng B.

Đọc kế hoạch một lần nữa:

~~~bash
modinfo -n dummy
modinfo -p dummy
modprobe --show-depends dummy
modprobe -n -v dummy numdummies=0
~~~

Ví dụ kế hoạch theo dạng minh họa:

~~~text
insmod /lib/modules/KERNEL_DANG_CHAY/kernel/drivers/net/dummy.ko.zst numdummies=0
~~~

`KERNEL_DANG_CHAY` là ký hiệu minh họa; đuôi nén và đường dẫn thực tế có thể khác. Không chạy dòng minh họa. Hãy xác nhận kế hoạch thật không thêm module/hook hoặc tham số ngoài dự kiến.

### 11.4. Bước B2 — nạp có kiểm soát

Khi mọi điều kiện đã đạt:

~~~bash
sudo modprobe -v dummy numdummies=0
load_rc=$?
printf 'Mã thoát khi nạp: %s\n' "$load_rc"
~~~

Nếu mã thoát khác `0`, dừng chuỗi thay đổi và chuyển sang thu thập bằng chứng. Không tự động chạy lệnh gỡ tiếp theo vì chưa biết thao tác đã đạt trạng thái nào.

Nếu lệnh thất bại sau khi có hành động phụ, vẫn phải kiểm tra trạng thái hiện tại. Không giả định mọi lỗi đều để hệ thống nguyên vẹn. Với điều kiện bài này, kế hoạch đã được thu hẹp về một module để việc đối chiếu rõ ràng hơn.

### 11.5. Bước B3 — kiểm chứng sau nạp

~~~bash
lsmod | awk '$1 == "dummy" {print}'
ls -ld /sys/module/dummy
ip -brief link
ip -d link show type dummy
~~~

Kết quả dự kiến trong nhánh thành công:

- `lsmod` có dòng tên `dummy`; kích thước cụ thể tùy bản dựng.
- Có giao diện sysfs của module đã nạp.
- Không có interface dummy được tạo ban đầu theo `numdummies=0`.
- Các interface nền không có thay đổi do thao tác của bài.

Nếu trạng thái lệch dự kiến, dừng để ghi nhận. Đặc biệt, không tự xóa một interface bất ngờ: có thể đã xuất hiện người sử dụng khác hoặc môi trường không đúng giả định.

Một module có trong `lsmod` nhưng không có interface dummy là kết quả phù hợp với mục tiêu này. Bạn chưa kiểm tra khả năng truyền nhận của một thiết bị; không ghi báo cáo rằng “mạng dummy đã hoạt động” chỉ từ dòng module.

Nếu cần log, đọc log kernel ở mốc thao tác, chẳng hạn:

~~~bash
journalctl -k -b --since "5 minutes ago" --no-pager
~~~

Có thể cần quyền đọc log phù hợp. Không có thông báo mới liên quan cũng là một quan sát; nạp thành công không bắt buộc phải có một dòng thông báo riêng dễ nhận thấy.

### 11.6. Bước B4 — xem trước và gỡ phần chính mình vừa nạp

Chỉ làm bước này nếu đã xác nhận `dummy` không có trước bài, do bạn vừa nạp thành công và chưa có người sử dụng mới. Đọc lại:

~~~bash
lsmod | awk '$1 == "dummy" {print}'
ip -d link show type dummy
modprobe -n -v -r dummy
~~~

Nếu kế hoạch có hook hoặc module khác chưa xác định, hay đã có thiết bị/người sử dụng phát sinh, dừng và báo cáo thay vì tiếp tục.

Khi kế hoạch đúng phạm vi:

~~~bash
sudo modprobe -r -v dummy
remove_rc=$?
printf 'Mã thoát khi gỡ: %s\n' "$remove_rc"
~~~

Nếu module đang được dùng hoặc kernel không cho gỡ, không ép. Ghi trạng thái dọn dẹp là chưa hoàn tất và sử dụng quy trình khôi phục máy ảo mà bạn quản lý nếu cần. Không ghi “đã dọn xong” chỉ vì đã thử một lệnh gỡ.

### 11.7. Bước B5 — xác minh dọn dẹp

~~~bash
lsmod | awk '$1 == "dummy" {print}'
ls -ld /sys/module/dummy
ip -brief link
ip -d link show type dummy
modinfo -n dummy
~~~

Ở nhánh thành công, không còn dòng `dummy` trong `lsmod` và thư mục module loadable không còn hiện diện. Danh sách interface tương ứng trạng thái nền. `modinfo -n dummy` vẫn có thể tìm thấy tệp: bạn đã gỡ khỏi kernel, chưa gỡ cài đặt.

Ghi một trong ba kết quả:

| Kết quả | Khi sử dụng |
|---|---|
| `HOAN_TAT` | Đã kiểm chứng trạng thái trước, sau nạp và sau gỡ đúng mục tiêu |
| `BO_QUA_CO_LY_DO` | Không thực hiện thay đổi vì thiếu một điều kiện |
| `CHUA_DON_DEP_XONG` | Đã có thay đổi nhưng chưa xác nhận được trạng thái cuối như dự kiến |

Đừng dùng một mã “PASS” duy nhất để che sự khác nhau giữa chưa chạy và đã chạy thành công.

## 12. Khi có lỗi: giữ bằng chứng, thu hẹp nguyên nhân

Một thông báo lỗi thường nêu nhóm vấn đề, chưa nêu đầy đủ nguyên nhân. Đừng biến bảng sau thành bảng “thấy lỗi nào chạy lệnh sửa đó”.

| Dấu hiệu thường gặp | Giả thuyết cần kiểm tra | Bằng chứng đọc tiếp |
|---|---|---|
| `Module ... not found in directory ...` | Tên sai, không có module cho kernel được tra cứu, cây module thiếu hoặc không khớp môi trường | `uname -r`, đường dẫn trong lỗi, `modinfo -n`, loại môi trường |
| `Invalid module format` | Không phù hợp phiên bản/giao diện kernel, kiến trúc hoặc bản dựng | `uname -r`, `uname -m`, `vermagic` và log kernel |
| `Unknown symbol` hoặc thông báo phiên bản symbol | Quan hệ phụ thuộc hoặc giao diện không phù hợp | Metadata phụ thuộc, kế hoạch phân giải, log kernel |
| Thông báo khóa/chữ ký bị từ chối | Chính sách ký và tin cậy không chấp nhận module | Nguồn module, metadata chữ ký, log và quy trình Secure Boot |
| `Operation not permitted` | Thiếu quyền, giới hạn môi trường hoặc chính sách kernel | Máy thật/VM/container, quyền hiện tại, log được phép đọc |
| Tham số không hợp lệ hoặc `Invalid argument` | Sai tên/kiểu/giá trị hoặc lỗi trong bước khởi tạo | `modinfo -p`, tham số cấu hình, lệnh chính xác, log |
| `Module ... is in use` | Module hoặc tài nguyên liên quan vẫn có người sử dụng | `lsmod`, quan hệ phụ thuộc, thiết bị/dịch vụ liên quan |
| Lệnh trả `0` nhưng không thấy thay đổi | Module có sẵn, không có gì để gỡ, hoặc quan sát chưa đúng thời điểm | Ảnh chụp trước/sau, tên chính xác và mốc thời gian |

Những thông báo trên có thể thay đổi theo phiên bản và ngôn ngữ hệ thống. Luôn giữ nguyên văn thông báo thực tế, không sửa thành một câu quen thuộc trong tài liệu.

### 12.1. Đọc log mà không làm mất log

Ưu tiên log kernel của lần khởi động hiện tại:

~~~bash
journalctl -k -b --no-pager
~~~

Để thu hẹp cửa sổ thời gian:

~~~bash
journalctl -k -b --since "5 minutes ago" --no-pager
~~~

Nếu hệ thống không có dữ liệu journal phù hợp, có thể đọc ring buffer theo quyền được cấp:

~~~bash
sudo dmesg
~~~

Chọn một nguồn phù hợp, không cần chạy lặp lại tất cả chỉ để tạo đầu ra. Không xóa log để làm kết quả “sạch”. Tìm các dòng quanh thời điểm thao tác, kể cả thông báo không chứa đúng tên module; lỗi khởi tạo có thể được ghi bởi một thành phần phụ thuộc.

Nếu bị từ chối quyền đọc, ghi “không đọc được log với quyền hiện tại”. Không ghi “kernel không có lỗi” vì chưa thấy log.

### 12.2. Một quy trình chẩn đoán có điểm dừng

1. Ghi lệnh chính xác, tham số và mã thoát.
2. Chụp trạng thái hiện tại bằng nguồn đúng với câu hỏi.
3. Đối chiếu kernel đang chạy với cây module được tra cứu.
4. Đọc metadata và kế hoạch cấu hình/phụ thuộc.
5. Đọc log quanh mốc thao tác nếu có quyền.
6. Phân loại kết luận thành đã xác nhận, giả thuyết và chưa kiểm tra.
7. Dừng phần thay đổi khi chưa biết nguyên nhân hoặc phạm vi khắc phục.

Ví dụ, `modinfo` đọc được một tệp nhưng kernel báo định dạng không hợp lệ. “Đã tìm được tệp” là sự thật; “tệp tương thích” chưa được xác nhận. Không ép bỏ kiểm tra phiên bản để biến giả thuyết thành kết quả thành công.

### 12.3. Không nhầm runtime với giai đoạn khởi động

Một module cần thiết từ rất sớm có thể liên quan tới initramfs. Việc tìm được tệp trong hệ thống đã khởi động chưa chứng minh ảnh initramfs chứa đúng tệp hoặc cấu hình cho giai đoạn đó.

Bài này khảo sát kernel đang chạy. Nếu lỗi chỉ xuất hiện trước khi mount filesystem gốc hoặc trong quá trình khởi động, ghi rõ giai đoạn và chuyển sang quy trình chẩn đoán boot phù hợp. Không tự chạy cập nhật initramfs từ một lỗi `modinfo` chưa được giải thích.

## 13. Mẫu phiếu thực hành

Điền giá trị quan sát thực, không sao chép các dấu `<...>` làm kết quả:

~~~text
Môi trường:
- Loại máy: <VM / vật lý / container>
- Thời điểm:
- Kernel đang chạy:
- Kiến trúc:
- Phiên bản kmod:

Tra cứu:
- Module:
- Kernel được tra cứu:
- Kết quả lsmod trước:
- filename hoặc lỗi modinfo:
- Tham số cần quan tâm:
- depends:
- vermagic:
- signer và giới hạn của kết luận:
- Kế hoạch dry-run:
- Cấu hình/alias/hook/phụ thuộc đáng chú ý:

Thay đổi:
- Chỉ đọc hay có thực hiện nạp/gỡ:
- Nếu bỏ qua: lý do cụ thể:
- Nếu thực hiện: lệnh và mã thoát từng bước:
- Kết quả sau nạp:
- Trạng thái thiết bị/interface:
- Log liên quan và mốc thời gian:
- Những chức năng chưa kiểm tra:

Dọn dẹp:
- Module đã hiện diện trước bài hay do bài vừa nạp:
- Kế hoạch gỡ:
- Mã thoát khi gỡ:
- Trạng thái cuối so với trạng thái nền:
- HOAN_TAT / BO_QUA_CO_LY_DO / CHUA_DON_DEP_XONG:
- Việc còn cần xử lý:
~~~

Một phiếu tốt có thể ngắn. Ví dụ chỉ đọc:

> Tôi đã xác nhận module có metadata cho kernel đang chạy và chưa thấy tên trong lsmod. Chưa thực hiện nạp vì máy là môi trường quản trị dùng chung. Không có thay đổi cần dọn dẹp. Khả năng tương thích tại thời điểm nạp và chức năng thiết bị chưa được kiểm tra.

Không cần dùng từ “an toàn” hoặc “hoạt động tốt” nếu bằng chứng mới chỉ dừng ở tra cứu.

## 14. Bài tập củng cố

Hoàn thành phần này trước khi đọc hướng dẫn trả lời. Các tên module bắt đầu bằng `lab_` là giả định, không phải tên để chạy trên máy.

### Bài 1 — chọn công cụ theo câu hỏi

Chọn công cụ hoặc nguồn đầu tiên phù hợp cho từng yêu cầu:

1. Xem các module loadable hiện đang có trong kernel.
2. Đọc các tham số do module công bố mà chưa nạp.
3. Xem kế hoạch nạp có đi qua lệnh `install` được cấu hình hay không.
4. Kiểm tra một thiết bị PCI đang gắn với driver nào.
5. Tìm lỗi tại thời điểm kernel từ chối nạp module.

Với mỗi câu, nêu một điều công cụ đó chưa chứng minh.

### Bài 2 — suy luận từ lsmod

Cho ảnh chụp giả định:

~~~text
Module                  Size  Used by
lab_front              24576  0
lab_core               40960  1 lab_front
~~~

Trả lời:

1. Module nào sử dụng module nào?
2. Gỡ `lab_core` trước có vấn đề gì?
3. `lab_front` có `Used by = 0` thì có thể kết luận gỡ chắc chắn không ảnh hưởng gì không?
4. Số `24576` có cho biết dung lượng tệp module nén trên đĩa không?

### Bài 3 — metadata có nhưng không thấy trong lsmod

`modinfo dummy` tìm được tệp đúng cây kernel, còn bộ lọc `lsmod` không có dòng.

Một bạn nói: “Driver đã được cài nên chắc chắn đang hoạt động.” Hãy sửa câu kết luận, nêu tối thiểu hai điều còn phải kiểm tra nếu muốn xác nhận hoạt động của một thiết bị thật.

### Bài 4 — tính năng built-in

Một tính năng đang được sử dụng nhưng không có module tương ứng trong `lsmod`. Tài liệu bản dựng cho biết tính năng được tích hợp sẵn.

Có cần dùng `modprobe` liên tục cho đến khi thấy tên trong `lsmod` không? Có thể dùng lệnh gỡ module để lấy phần mã built-in đó khỏi kernel đang chạy không?

### Bài 5 — tra cứu nhầm kernel

`uname -r` cho biết kernel A. Bạn dùng `modinfo -k` để đọc module của kernel B và thấy metadata hợp lệ.

Điều đó đã chứng minh module cho kernel A có thể nạp được chưa? Tùy chọn `-k` có làm máy chuyển sang kernel B không?

### Bài 6 — mã thoát và sự thay đổi

Một module đã được nạp từ trước. Sau lệnh `modprobe`, mã thoát là `0` và không có thông báo.

Hãy nêu hai quan sát cần có trước khi tuyên bố “lệnh vừa nạp một module mới”. Vì sao việc ghi trạng thái trước bài quan trọng với bước dọn dẹp?

### Bài 7 — phát hiện hook

Trong quá trình chuẩn bị thực hành B, dry-run hiển thị một lệnh `install` thay vì đường nạp thông thường. Bạn chưa biết lệnh đó làm gì.

Có nên thêm `sudo` rồi chạy, hoặc dùng tùy chọn bỏ qua hook để tiếp tục không? Hãy ghi kết quả thực hành phù hợp.

### Bài 8 — gỡ thất bại

Bạn đã nạp module thử nghiệm trên VM nhưng trước khi gỡ có người khác tạo đối tượng sử dụng nó. Lệnh gỡ báo đang được dùng.

Bạn cần báo cáo trạng thái dọn dẹp thế nào? Nêu thông tin nên thu thập và một hành động không phù hợp trong phạm vi bài học.

### Bài 9 — chữ ký và quyền

Xét hai tình huống độc lập:

- Có trường `signer` nhưng kernel từ chối chữ ký.
- Trong container, `uname -r` cho biết kernel máy chủ nhưng cây module tương ứng không tồn tại.

Vì sao hai tình huống này không được giải quyết bằng cách sao chép tùy ý một tệp `.ko` rồi chạy với quyền cao hơn?

### Bài 10 — viết kết luận đúng với mục tiêu dummy

Bạn nạp `dummy numdummies=0` thành công, thấy dòng `dummy` trong `lsmod` và không thấy interface dummy mới. Sau đó gỡ thành công, tên module không còn và tệp vẫn đọc được bằng `modinfo`.

Viết một đoạn kết luận gồm: điều đã kiểm chứng, điều chưa kiểm chứng và ý nghĩa của việc tệp module còn tồn tại.

## 15. Hướng dẫn trả lời

### Bài 1

1. `lsmod` hoặc `/proc/modules`: cho biết module đang nạp; không bao gồm mọi tính năng built-in.
2. `modinfo -p`: đọc tham số công bố; không cho biết mọi giá trị runtime.
3. `modprobe -n -v` và khi cần `--show-depends`: đọc kế hoạch; chưa chứng minh kernel sẽ chấp nhận thao tác.
4. `lspci -k` cho thiết bị PCI phù hợp: quan sát driver gắn với thiết bị; không thay thế kiểm thử chức năng đầu cuối.
5. Log kernel theo đúng thời điểm: hỗ trợ nguyên nhân; một dòng log riêng lẻ chưa mô tả toàn bộ trạng thái máy.

Điểm chính là nguồn bằng chứng phải phù hợp câu hỏi. Không dùng `lsmod` để trả lời tất cả.

### Bài 2

`lab_front` sử dụng `lab_core`. `lab_core` đang có tham chiếu từ `lab_front` nên gỡ phần cung cấp trước sẽ không phù hợp với quan hệ đang thấy.

`Used by = 0` của `lab_front` không đủ bảo đảm gỡ vô hại. Cần hiểu chức năng, thiết bị liên quan, cấu hình và phạm vi ảnh hưởng; trạng thái cũng có thể thay đổi sau ảnh chụp.

`Size` không phải dung lượng tệp nén trên đĩa. Không đem số đó so trực tiếp với dung lượng `.ko.zst` để kết luận tệp bị lỗi.

### Bài 3

Câu phù hợp là: “Đã tìm thấy metadata/tệp module trong cây được tra cứu, nhưng chưa thấy module loadable trong ảnh chụp lsmod.”

Nếu muốn xác nhận thiết bị thật, cần xác định driver gắn với thiết bị và kiểm tra trạng thái/chức năng phù hợp, kèm log khi cần. Còn phải xem có sử dụng tính năng built-in hay module khác không. Không có bằng chứng để ghi rằng driver này đang vận hành chỉ từ `modinfo`.

### Bài 4

Không. Built-in không trở thành mục loadable trong `lsmod` bằng cách lặp lại `modprobe`. Phần mã tích hợp không được lấy ra bằng thao tác gỡ module thông thường. Thay đổi cách xây dựng kernel thuộc một công việc khác; không thực hiện để làm cho danh sách hiển thị giống kỳ vọng.

### Bài 5

Chưa. Kết quả thuộc cây module B, còn kernel đang chạy vẫn là A. `-k` đổi ngữ cảnh tra cứu metadata, không khởi động hoặc thay thế kernel. Cần đọc dữ liệu cho A để đánh giá môi trường hiện tại.

### Bài 6

Cần có ảnh chụp cho biết module vắng mặt trước thao tác và hiện diện sau thao tác, cùng mã thoát và lệnh chính xác. Nếu đã có sẵn, lệnh có thể thành công mà không nạp thêm.

Trạng thái trước bài xác định quyền sở hữu việc dọn dẹp trong phạm vi thực hành. Không gỡ module có từ trước chỉ vì chính mình vừa gọi `modprobe` với cùng tên.

### Bài 7

Không tiếp tục chạy hoặc bỏ qua hook khi chưa hiểu chính sách. Dry-run đang cho bằng chứng rằng môi trường không đáp ứng điều kiện đơn giản của thực hành B.

Kết quả phù hợp: `BO_QUA_CO_LY_DO`, nêu rõ hook chưa được phân tích. Phần khảo sát chỉ đọc vẫn có thể hoàn thành.

### Bài 8

Nếu đã có thay đổi và chưa xác nhận dọn xong, ghi `CHUA_DON_DEP_XONG`. Thu thập mã thoát, lỗi, module giữ tham chiếu, đối tượng/thiết bị phát sinh và mốc thời gian.

Ép gỡ hoặc xóa đối tượng của người khác không phù hợp với phạm vi bài học. Cần giữ nguyên bằng chứng và xử lý với người quản lý môi trường; trên VM dùng riêng có thể sử dụng cách khôi phục đã chuẩn bị.

### Bài 9

Trường `signer` chỉ cung cấp metadata; kernel còn phải kiểm tra tính hợp lệ và độ tin cậy. Quyền cao hơn không tự tạo ra chữ ký hợp lệ hay sửa tính tương thích.

Container dùng kernel máy chủ nhưng filesystem của nó có thể không chứa dữ liệu module tương ứng. Sao chép tệp tùy ý không giải quyết đúng ranh giới đó và có thể đưa vào mã không phù hợp. Giữ nguyên giới hạn môi trường hoặc dùng VM đã chuẩn bị cho bài học.

### Bài 10

Một câu trả lời phù hợp:

> Đã quan sát vòng đời loadable của dummy: vắng mặt trước bài, xuất hiện sau lệnh nạp và không còn sau lệnh gỡ. Không có interface ban đầu được tạo trong phạm vi quan sát, phù hợp với numdummies=0. Chưa kiểm thử hoạt động truyền gói của thiết bị dummy vì không tạo thiết bị. Tệp vẫn được modinfo đọc vì gỡ khỏi kernel không phải gỡ cài đặt khỏi đĩa.

Nếu không có ảnh chụp trước bài hoặc không kiểm tra sau gỡ, phải bỏ hoặc giới hạn những khẳng định tương ứng.

## 16. Tự kiểm tra trước khi kết thúc

- Tôi phân biệt được trạng thái nạp, thông tin tệp và hoạt động thiết bị.
- Tôi ghi đúng kernel đang chạy, không nhầm với kernel chỉ được tra cứu.
- Tôi đọc kế hoạch và cấu hình trước khi chạy thao tác có quyền.
- Tôi không dùng `Used by = 0` hay `depends` rỗng làm bảo đảm gỡ vô hại.
- Tôi chỉ gỡ module do bài vừa nạp khi vẫn đúng phạm vi và chưa có người sử dụng khác.
- Tôi ghi chính xác trạng thái dọn dẹp, kể cả khi bỏ qua hoặc chưa hoàn tất.
- Tôi không ép vượt kiểm tra phiên bản, chữ ký hay trạng thái đang được dùng.

Bạn có thể đọc thêm ngay trên máy bằng `man lsmod`, `man modinfo`, `man modprobe`, `man modprobe.d` và `man depmod`. Tài liệu cài cùng máy giúp đối chiếu những tùy chọn thực sự có trong phiên bản công cụ của môi trường đang dùng.
