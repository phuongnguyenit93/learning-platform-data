# Thiết lập module tự nạp, blacklist và tham số module

Một module có thể được nạp vì thiết bị xuất hiện, vì module khác cần nó, vì danh sách nạp tĩnh hoặc vì một lệnh quản trị gọi trực tiếp. Muốn thay đổi hành vi lâu dài, bạn phải biết **nguồn yêu cầu nạp**, **thời điểm nạp** và **cấu hình nào được đọc ở thời điểm ấy**.

Ba mục tiêu thường gặp cần tách:

```text
Muốn có module khi khởi động?
    → Xét tự nhận diện thiết bị hoặc danh sách modules-load.d.

Muốn tránh chọn một module qua alias?
    → Xét blacklist trong modprobe.d và nguồn yêu cầu nạp.

Muốn module dùng một giá trị khi được nạp?
    → Xét options của modprobe hoặc tham số boot/runtime phù hợp.
```

Bài học lấy Ubuntu làm môi trường thực hành. Các module lab_filter, lab_conflict và tham số poll_ms, debug trong ví dụ là giả định; chúng không phải module/tham số có sẵn để chép lên máy.

Phần thực hành chỉ đọc metadata, cấu hình hiện có và mô phỏng bằng dry-run. Bài không yêu cầu blacklist driver mạng/lưu trữ, gỡ module đang dùng, sửa bootloader hoặc reboot máy thật.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định các đường khiến module được nạp.
- Phân biệt module rời, driver built-in và khả năng tương thích theo kernel.
- Chọn modules-load.d hay modprobe.d theo mục tiêu.
- Viết đúng dạng danh sách nạp, blacklist và options trong tình huống giả định.
- Giải thích giới hạn blacklist đối với alias, lời gọi trực tiếp và module đã nạp.
- Phân biệt metadata tham số với giá trị runtime.
- Nhận ra tác động của initramfs và kernel command line.
- Kiểm tra cấu hình bằng công cụ đọc/dry-run và biết điều mô phỏng chưa chứng minh.
- Lập kế hoạch áp dụng, kiểm chứng và hoàn tác có phạm vi.

## 1. Module được nạp bằng những đường nào?

Mô hình khái quát:

```text
Thiết bị/bus xuất hiện ── alias và cơ chế phát hiện ─┐
Danh sách nạp tĩnh lúc boot ───────────────────────┤
Module A cần module B ── dependency ──────────────┤
Ứng dụng/kernel yêu cầu chức năng ────────────────┤
Lệnh modprobe gọi trực tiếp tên ─────────────────┤
                                                 v
                               Công cụ/cơ chế nạp và policy
                                                 |
                                       Kernel kiểm tra/nạp
```

Sơ đồ giúp tìm nguồn, không khẳng định mọi đường nạp đi qua cùng một chương trình với cùng tùy chọn.

Nếu chỉ thêm blacklist mà vẫn có một danh sách tĩnh hoặc script gọi tên module trực tiếp, kết quả có thể khác điều bạn mong đợi.

### Driver không đồng nghĩa module rời

Driver có thể được build trực tiếp trong kernel hoặc nằm trong một module rời.

Lsmod liệt kê module đang nạp; nó không liệt kê mọi driver built-in. Một thư mục /sys/module có thể thuộc thành phần đã build-in hoặc module rời đang được kernel biểu lộ.

Vì vậy, “không thấy trong lsmod” chưa đủ kết luận driver không tồn tại hay không hoạt động.

### Module gắn với kernel cụ thể

Modprobe thông thường tìm module theo kernel đang chạy, cùng cơ sở dependency tương ứng. Không lấy một file .ko của kernel khác rồi coi nó là thay thế tương đương.

Cấu hình tự nạp không tự cài module còn thiếu, không build DKMS và không giải quyết chữ ký hoặc firmware. Những điều kiện ấy phải được xác minh riêng.

Cách modprobe tìm module và xử lý dependency được mô tả trong [modprobe(8)](https://man7.org/linux/man-pages/man8/modprobe.8.html).

### Tự nạp theo phần cứng thường là lựa chọn sẵn có

Nhiều driver đã khai báo alias theo PCI ID, USB ID hoặc định danh phù hợp. Hệ thống dùng thông tin đó để chọn module khi thiết bị xuất hiện.

Không cần thêm mọi driver đang thấy vào một file tự nạp. Làm vậy tạo thêm nguồn yêu cầu nạp và có thể làm chẩn đoán về sau phức tạp.

Modules-load.d phù hợp khi có nhu cầu nạp tĩnh rõ ràng mà cơ chế tự động hiện có chưa đáp ứng. [modules-load.d(5)](https://man7.org/linux/man-pages/man5/modules-load.d.5.html)

## 2. Ba mục tiêu, hai nhóm file

| Mục tiêu | Nhóm cấu hình chính | Dạng nội dung |
|---|---|---|
| Yêu cầu nạp module tĩnh lúc boot | /etc/modules-load.d/*.conf | Tên module, mỗi tên một dòng |
| Cung cấp tham số cho lần nạp qua modprobe | /etc/modprobe.d/*.conf | options tên_module tham_số=giá_trị |
| Bỏ qua internal alias của module theo blacklist | /etc/modprobe.d/*.conf | blacklist tên_module |

Đừng dùng tên thư mục gần giống nhau làm lý do đặt cùng nội dung ở cả hai.

### Modules-load.d không phải file command shell

Một file minh họa:

```conf
# /etc/modules-load.d/70-lab-filter.conf
lab_filter
```

File không chứa sudo, modprobe hoặc một shell script. Nó cũng không chứa options theo cú pháp modprobe.d.

Các dòng trống và comment theo định dạng được hỗ trợ được bỏ qua; tên file cần có đuôi .conf.

### Modprobe.d mô tả hành vi nạp

Một file minh họa khác:

```conf
# /etc/modprobe.d/70-lab-filter.conf
options lab_filter poll_ms=200 debug=0
```

Khi có yêu cầu nạp qua modprobe phù hợp, cấu hình options cung cấp tham số. File này **không tự tạo yêu cầu nạp lab_filter tại boot**.

Một cấu hình đầy đủ cho tình huống cần cả tự nạp lẫn options có thể dùng một file mỗi nhóm, mỗi file giữ đúng vai trò.

### Không nhầm với sysctl hoặc systemd unit

Sysctl quản lý các tham số kernel được cung cấp qua giao diện sysctl tương ứng, thường có tên như nhóm trong /proc/sys. Nó không phải cú pháp thay thế chung cho options module.

Systemctl daemon-reload đọc lại định nghĩa unit của systemd. Nó không làm một module đã nạp nhận lại options trong modprobe.d.

Không chạy daemon-reload, depmod và reboot như một bộ ba bắt buộc sau mỗi lần sửa một dòng options. Mỗi công cụ có một mục đích riêng.

## 3. Xác định module và kernel trước khi sửa cấu hình

Các truy vấn nền:

```bash
uname -r
modprobe --version
lsmod
```

Ghi loại môi trường: máy thật, VM hay container. Một container có thể không có quyền hoặc không phải tầng chịu trách nhiệm nạp module host; không tìm cách vượt giới hạn ấy để làm bài.

### Tên module, tên thiết bị và tên package khác nhau

Tên interface mạng không nhất thiết là tên driver; tên package APT cũng không nhất thiết là tên module.

Dùng thông tin thiết bị/driver thực tế và công cụ đã có để nối chúng. Nếu chưa có bằng chứng, đừng blacklist theo tên đoán từ nhãn thương mại.

Modprobe coi dấu gạch ngang và gạch dưới trong tên module theo cơ chế chuẩn hóa của nó. Tuy nhiên, các đường dẫn sysfs và trường kernel có thể trình bày tên chuẩn hóa; đọc tên thật trước khi ghép đường dẫn.

### Đọc metadata của module

Với tên module thật đã xác định, dùng biến trong shell:

```bash
module_name='ten_module_da_xac_minh'
modinfo "$module_name"
modinfo -p "$module_name"
modinfo -F depends "$module_name"
modinfo -F alias "$module_name"
```

Thay chuỗi giữ chỗ trước khi chạy. Modinfo đọc metadata; nó không nạp module.

Các trường như filename, depends, alias và parm cung cấp ngữ cảnh. Metadata có thể không có đủ ở một số module/built-in hoặc theo cách đóng gói, nên cần đọc giới hạn thay vì tự suy “không có parameter”.

Giao diện truy vấn được mô tả trong [modinfo(8)](https://man7.org/linux/man-pages/man8/modinfo.8.html).

### Metadata trên disk không phải trạng thái runtime

Modinfo -p giúp biết tên/mô tả tham số trong bản module được tìm thấy. Nó không phải lệnh đọc giá trị hiện đang được module trong kernel sử dụng.

Nếu đang chuẩn bị kernel khác đã cài, dùng -k với release đích để đọc đúng metadata:

```bash
modinfo -k 'release-kernel-dich-da-xac-minh' -p "$module_name"
```

Không dùng release string giả định làm mục tiêu thật. Cũng không coi modinfo cho kernel đích thành công là chứng minh module đã nạp hoặc chữ ký đã được kernel chấp nhận.

### Kiểm tra phạm vi ảnh hưởng

Trước cấu hình nạp/gỡ/blacklist, cần biết module có liên quan:

- Root filesystem, controller lưu trữ hoặc disk mã hóa.
- Mạng đang giữ phiên quản trị.
- GPU/màn hình, input hoặc console phục hồi.
- Hypervisor/VM integration.
- Module khác phụ thuộc.
- Dịch vụ hoặc dữ liệu đang hoạt động.

Used by trong lsmod có thể hữu ích nhưng không là bản đánh giá đầy đủ về thiết bị, mọi tham chiếu hoặc tác động gỡ module. Không chọn driver “có số dùng bằng 0” để thử trên máy thật theo cách máy móc.

## 4. Thiết lập danh sách nạp tĩnh với modules-load.d

Trong tình huống giả định, lab_filter đã có đúng cho kernel, được phép nạp và cần xuất hiện lúc boot dù không có trigger phần cứng tự động.

Nội dung do quản trị viên dự định lưu:

```conf
# /etc/modules-load.d/70-lab-filter.conf
# Nạp cho workload phòng lab; đã xác minh không thuộc đường lưu trữ/mạng thiết yếu.
lab_filter
```

Đây là ví dụ nội dung, không phải yêu cầu tạo file trên máy thật trong bài thực hành.

### Quy tắc quan trọng

- Mỗi tên module nằm trên một dòng.
- Không thêm hậu tố .ko vào tên thông thường.
- Không đặt options hoặc câu lệnh shell vào danh sách.
- Dùng .conf và comment rõ mục tiêu.
- Kiểm tra module có trong kernel/module tree phù hợp.
- Chỉ khai báo những module thật sự cần nạp tĩnh.

Systemd-modules-load là một service early boot đọc danh sách/cấu hình liên quan để yêu cầu nạp module. Nó không biến một dòng sai tên thành driver có sẵn. [systemd-modules-load.service(8)](https://man7.org/linux/man-pages/man8/systemd-modules-load.service.8.html)

### Đặt options ở đâu?

Nếu lab_filter cần poll_ms=200, phần đó thuộc modprobe.d:

```conf
# /etc/modprobe.d/70-lab-filter.conf
options lab_filter poll_ms=200
```

Cặp file giữ hai yêu cầu riêng: muốn nạp và muốn truyền tham số. Không viết:

```text
lab_filter poll_ms=200
```

vào modules-load.d rồi coi đó là cú pháp chung hợp lệ để truyền tham số.

### Lưu file không nạp lại service/module ngay

Một file mới tạo tồn tại không chứng minh module đã được nạp trong kernel hiện tại.

Không restart systemd-modules-load.service như phép thử mặc định trên máy có nhiều danh sách: service có thể xử lý nhiều mục ngoài mục bạn vừa thêm.

Trong một công việc thật, chọn cách áp dụng có phạm vi đã đánh giá: một lần nạp riêng khi phù hợp hoặc một boot có kiểm soát. Phần thực hành bài này chỉ mô phỏng/đọc.

## 5. Nguồn cấu hình và thứ tự đọc

Cấu hình có thể đến từ /etc, /run, vùng file do package cung cấp dưới /usr/lib hoặc /lib tùy bố cục hệ thống, và các vị trí được công cụ phiên bản đó hỗ trợ.

File quản trị cục bộ nên thuộc /etc theo quy trình máy. /run có vòng đời tạm; sửa file do package sở hữu có thể bị thay khi cập nhật.

Đọc man của chính công cụ đang cài khi cần biết đầy đủ danh sách và mức ưu tiên; bố cục merged-/usr có thể làm hai đường dẫn trỏ cùng nơi.

### Cùng basename khác thư mục

Một file cục bộ có cùng tên với file ở thư mục ưu tiên thấp hơn có thể thay thế file đó theo quy tắc parser.

Đây khác với “mọi dòng trong /etc luôn tự xóa mọi dòng cùng module từ tất cả file khác”. File khác tên vẫn có thể được đọc.

Khi điều tra, ghi tên file, vị trí và nội dung có hiệu lực, không chỉ xem một file vừa sửa.

### Thứ tự tên không phải quy tắc last-wins chung cho mọi directive

Các file thường được sắp theo tên theo quy tắc của công cụ. Nhưng ý nghĩa nhiều directive trùng nhau không thể rút thành “99- luôn thắng mọi thứ”.

Đặc biệt, modprobe có thể cộng các option từ module, alias và dòng lệnh. Nếu cùng tham số được khai báo nhiều lần, kết quả còn liên quan cách tham số được xử lý.

Cách sạch hơn là xác định và loại bỏ mâu thuẫn ở đúng nguồn theo mục tiêu, thay vì thêm một file số lớn hơn rồi bỏ mặc các giá trị cũ.

Cơ chế file và việc options được kết hợp được mô tả trong [modprobe.d(5)](https://man7.org/linux/man-pages/man5/modprobe.d.5.html).

### Một danh sách nạp không phủ định danh sách khác bằng dòng âm

Modules-load.d là danh sách tên module cần nạp. Không có cú pháp chung “-lab_filter” để hủy một tên xuất hiện ở file khác.

Nếu một file do vendor cung cấp cần bị vô hiệu hóa, dùng cơ chế override/mask file được modules-load.d hỗ trợ, có xét basename và việc bản sao còn nằm trong initramfs.

Không tự thêm blacklist rồi mặc định đã xóa yêu cầu nạp tĩnh. Hai nhóm file có vai trò khác nhau. [modules-load.d(5)](https://man7.org/linux/man-pages/man5/modules-load.d.5.html)

### Những nguồn cũ và nguồn tùy biến vẫn cần xem

Trên Ubuntu có thể gặp /etc/modules, cấu hình initramfs hoặc script/service riêng. Đừng chỉ nhìn thư mục .d mới rồi kết luận đã tìm mọi nguồn yêu cầu.

Không cần chuyển toàn bộ cấu hình cũ sang một định dạng mới để giải một ca. Mục tiêu là hiểu file nào được máy thật đọc và thay đúng phần thuộc phạm vi công việc.

### Lỗi tên file là lỗi phạm vi parser

Một file tên 70-lab.conf.txt có thể không được đọc như .conf dù nội dung trông đúng.

Một dòng options đặt trong thư mục modules-load.d cũng không tự trở thành cấu hình modprobe đúng chỉ vì file có đuôi .conf.

Không dùng “file tồn tại” làm kiểm chứng cuối. Cần xem cấu hình hiệu lực và kết quả khi module được nạp ở thời điểm thích hợp.

## 6. Blacklist: ngăn lựa chọn qua alias, không gỡ module đang chạy

Ví dụ nội dung dự định:

```conf
# /etc/modprobe.d/70-lab-conflict.conf
blacklist lab_conflict
```

Blacklist yêu cầu bỏ qua những internal alias của module đó theo cơ chế modprobe. Trường hợp thường gặp là tránh một driver nhận thiết bị qua alias khi muốn dùng lựa chọn khác.

Nó không có nghĩa xóa module khỏi disk, sửa kernel build hay gỡ module đã ở trong kernel. [modprobe.d(5) — blacklist](https://man7.org/linux/man-pages/man5/modprobe.d.5.html)

### Module đã nạp vẫn tiếp tục tồn tại

Nếu lab_conflict đã nạp trước lúc bạn lưu file, blacklist không tự chạy unload. Thiết bị đang gắn với nó cũng không tự chuyển sang driver khác vì một dòng văn bản vừa xuất hiện.

Lsmod còn thấy module sau khi tạo blacklist chưa đủ chứng minh parser bỏ qua file; có thể đơn giản module đã nạp từ trước.

Phải phân biệt:

1. Quy tắc mới có được đọc trong đường nạp tương lai không?
2. Trạng thái module hiện tại có được thay đổi bằng một thao tác riêng không?

Đừng dùng force unload để làm trạng thái ngay lập tức khớp quy tắc trong file.

### Gọi tên trực tiếp có thể không bị blacklist chặn

Một lệnh modprobe yêu cầu trực tiếp tên module không nhất thiết bị dòng blacklist từ chối. Cờ --use-blacklist/-b yêu cầu áp blacklist cho cả tên trong đường modprobe tương ứng; các chương trình gọi libkmod có thể chọn cách áp policy của chúng.

Vì vậy, một service/script gọi trực tiếp lab_conflict hoặc đường dependency cần được kiểm tra riêng. Không dùng một câu “đã blacklist” để bảo đảm mọi đường nạp đều bị cấm. [modprobe(8) — --use-blacklist](https://man7.org/linux/man-pages/man8/modprobe.8.html)

Không bỏ nguồn nạp trực tiếp khỏi kế hoạch chỉ vì mục tiêu của bạn vốn xuất phát từ autoload phần cứng.

### Blacklist không làm driver built-in biến mất

Nếu chức năng đã được build trực tiếp vào kernel, không có một lần insert module rời qua modprobe để dòng blacklist tác động theo mô hình ấy.

Tham số vô hiệu hóa thiết bị/chức năng nếu có phải theo tài liệu kernel/driver và đường boot phù hợp. Không sáng tạo một tham số disable=1 cho mọi driver.

Nếu thật sự phải loại một built-in driver khỏi kernel, đó có thể là lựa chọn kernel build/dòng khác, vượt ra ngoài việc viết blacklist file.

### Không tự thay blacklist bằng install /bin/false

Trên Internet có thể gặp cấu hình install để thay hành động nạp bằng một shell command trả lỗi. Đó là cơ chế khác và có thể ảnh hưởng dependency, initramfs, thông báo lỗi cùng đường gọi công cụ.

Một số phiên bản kmod mới cung cấp cơ chế mạnh hơn như mask; máy đang dùng có thể chưa hỗ trợ. Không chép directive mới từ tài liệu mới nhất lên mọi Ubuntu mà không đọc man/modprobe --version của máy.

Bài không yêu cầu dựng một cơ chế cấm tuyệt đối. Nếu mục tiêu là policy bảo mật chặn mọi nạp, phải thiết kế theo khả năng phiên bản và tầng kernel/boot liên quan; một dòng blacklist không phải ranh giới bảo mật đầy đủ.

### Driver thay thế không tự sẵn sàng

Blacklist driver A không tự cài hoặc gắn driver B. Cần xác nhận thiết bị được B hỗ trợ, module/firmware sẵn có, không có xung đột và khả năng phục hồi kết nối.

Nếu A điều khiển mạng quản trị hoặc root filesystem, thay policy có thể làm máy không truy cập hoặc không boot. Chuẩn bị console/đường phục hồi tương ứng trước công việc thật.

## 7. Tham số module: metadata, giá trị và thời điểm

Ví dụ giả định lab_filter có:

```text
poll_ms: khoảng kiểm tra, số nguyên theo đơn vị ms
debug:   bật thông báo chẩn đoán, giá trị 0 hoặc 1 theo mô tả
```

Chỉ sử dụng tên/giá trị nếu metadata và tài liệu của **bản module thật** có chúng. Các tên trên không phải cờ chung cho mọi module.

### Options trong modprobe.d

```conf
# /etc/modprobe.d/70-lab-filter.conf
options lab_filter poll_ms=200 debug=0
```

Ý định: khi module được insert qua đường modprobe có đọc cấu hình này, cung cấp các option tương ứng.

Options áp cả khi module được yêu cầu như một dependency qua cơ chế ấy. Alias có thể cung cấp thêm option; dòng lệnh cũng có thể cung cấp option.

Đừng khai báo cùng tham số nhiều nơi rồi dựa vào một quy tắc thứ tự đoán. Ghi một nguồn chủ đích rõ và kiểm tra cấu hình thực.

### Tham số có kiểu, đơn vị và giới hạn riêng

Một số tham số là boolean, integer, string, danh sách hoặc bitmask. Cùng giá trị 1 có thể mang ý nghĩa khác nhau giữa hai module.

Tài liệu có thể quy định ms, giây, số buffer, lượng byte hoặc số lần thử. Không đổi đơn vị theo tên suy đoán.

Một giá trị được parser nhận không tự chứng minh nó phù hợp hiệu năng/độ ổn định. Giá trị mặc định thường đã có mục đích; thay đổi cần một vấn đề và tiêu chí đo/kiểm tra cụ thể.

### File options không cập nhật module đã nạp

Nếu runtime hiện có poll_ms=100, lưu options poll_ms=200 không tự đổi nó.

Chạy modprobe lab_filter lần nữa khi module đã có cũng thường thành công mà không thực hiện insert lại hay thay mọi parameter. Mã thoát 0 chưa chứng minh tham số mới đã được áp dụng.

Cần chọn một trong các đường thật sự được module hỗ trợ:

- Thay runtime qua giao diện được công bố, nếu có và phù hợp.
- Unload/reload có kiểm soát khi đủ điều kiện.
- Boot lại theo kế hoạch với cấu hình đúng ở thời điểm nạp.
- Với built-in, cung cấp tham số boot phù hợp.

Không phải mọi lựa chọn đều dùng được trên mọi máy.

### Giá trị runtime trong sysfs

Khi module/kernel biểu lộ tham số:

```bash
ls -l "/sys/module/$module_name/parameters"
```

Sau khi biết tên tham số thật, đọc đúng file tương ứng. Ví dụ chỉ có trong tình huống lab_filter giả định:

```bash
cat /sys/module/lab_filter/parameters/poll_ms
```

Có thể cần quyền đọc được cấp. Không thay quyền chỉ để đọc cho tiện.

Một số parameter không được expose; một số chỉ đọc; một số có thể ghi runtime. Không có một file parameter không tự chứng minh modinfo sai hoặc cấu hình không có tác dụng.

### Có quyền ghi file chưa đủ hiểu tác dụng thay đổi

Tham số writable có thể có hàm xử lý runtime, nhưng tác dụng thực còn do driver định nghĩa. Một giá trị có thể chỉ ảnh hưởng lần khởi tạo thiết bị tiếp theo hoặc một phần hành vi.

Bài không yêu cầu echo giá trị vào sysfs. Nếu công việc thật cần đổi runtime, dùng đúng tài liệu, giá trị và điều kiện của module; giữ đường hoàn tác và kiểm tra chức năng.

Runtime write và cấu hình persistent là hai lớp. Đổi runtime thành 200 chưa tự làm boot sau cũng là 200; ghi options persistent cũng chưa làm runtime hiện tại đổi.

### Built-in và kernel command line

Tham số cho module build-in cần được đưa theo giao diện kernel command line thích hợp; dạng thường là:

```text
lab_filter.poll_ms=200
```

Đây chỉ là minh họa cú pháp. Không thêm vào bootloader của máy thật nếu lab_filter/tham số không tồn tại hoặc mục tiêu chưa được xác nhận.

Kernel command line cũng có thể cung cấp module option cho module rời khi công cụ nạp đọc nó. Vì vậy, xem /proc/cmdline là một phần điều tra nếu giá trị không giống dự đoán từ file .conf. [Linux — The kernel's command-line parameters](https://docs.kernel.org/admin-guide/kernel-parameters.html)

Không sửa grub.cfg được sinh trực tiếp để thử. Việc lưu tham số boot phải theo bootloader/nền tảng thật, rồi kiểm chứng sau boot; đây là thay đổi riêng có thể ảnh hưởng khả năng khởi động.

## 8. Early boot và initramfs: cấu hình phải có đúng thời điểm

Một driver có thể được nạp trong initramfs trước khi hệ thống chuyển sang root filesystem chính. Ở thời điểm đó, file /etc/modprobe.d bạn vừa sửa trên root filesystem chưa chắc là file đang được công cụ early boot nhìn thấy.

Mô hình:

```text
Kernel khởi động
      |
Initramfs: công cụ, cấu hình và module đã đưa vào image
      |
Tìm/mở root filesystem
      |
Chuyển sang hệ thống chính
      |
Các service, udev và cấu hình trên root filesystem chính
```

Đây là lý do một blacklist/options ở root có thể có hiệu lực với một lần modprobe về sau nhưng không giải thích lần nạp đã xảy ra sớm.

### Những tình huống cần xét initramfs

- Module đã nạp trước khi hệ thống chính sẵn sàng.
- Muốn thay cách chọn driver cho storage/thiết bị early boot.
- Cấu hình vendor đã được copy vào image cũ.
- Module cần có trong image, không chỉ có trên root disk.
- Đã thay file nhưng sau reboot vẫn thấy hành vi cũ ở giai đoạn sớm.

Không kết luận “phải rebuild mọi image” chỉ vì sửa bất kỳ options nào. Nếu module chỉ được nạp sau khi root chính hoạt động, có thể không cần đưa cấu hình vào initramfs; phải xác định đường thực tế.

### Có module trong image khác có policy đúng trong image

Một image có chứa file .ko chưa chứng minh nó sẽ được nạp. Một blacklist file có trong image cũng chưa chứng minh mọi nguồn yêu cầu nạp đều áp dụng nó.

Cần xét cả nội dung, công cụ nạp, danh sách yêu cầu, command line và thời điểm.

Với Dracut, add_drivers đưa kernel driver vào image; force_drivers còn yêu cầu thử nạp sớm; omit_drivers liên quan việc không đưa driver vào image. Các mục này khác các thành phần tạo initramfs gọi là “Dracut modules”. Không nhầm chúng với nhau. [dracut.conf(5)](https://manpages.debian.org/trixie/dracut-core/dracut.conf.5.en.html)

Không bỏ một driver khỏi image chỉ để giảm kích thước khi chưa biết nó có phục vụ root filesystem hoặc console không.

### Chọn đúng generator của máy

Ubuntu mới có các môi trường dùng Dracut; initramfs-tools vẫn có máy đang sử dụng theo dòng/cấu hình được hỗ trợ.

Không thay generator chỉ để áp một hướng dẫn, và không chạy cả hai công cụ để “cho chắc”.

Trong một công việc thật, xác nhận:

1. Kernel release nào và boot entry nào sẽ được dùng.
2. Initramfs nào gắn với entry ấy.
3. Generator cùng cấu hình/hook của máy.
4. Phạm vi file/module cần đưa vào hoặc thay trong image.
5. Dung lượng, backup/đường fallback và cách kiểm tra kết quả.

### Ví dụ cập nhật image có điều kiện

Nếu đã xác nhận máy dùng initramfs-tools, image đích đã tồn tại và kernel_release được gán release thật cần sửa:

```bash
sudo update-initramfs -u -k "$kernel_release"
```

Đây là thao tác ghi image boot, không thuộc bài thực hành chỉ đọc. Không dùng -k all như phản xạ để thay mọi image, gồm cả đường phục hồi.

Với một máy đã xác nhận dùng Dracut và lưu image tách rời đúng ở /boot/initrd.img-<release>, dạng lệnh ghi đè minh họa là:

```bash
sudo dracut --force "/boot/initrd.img-$kernel_release" "$kernel_release"
```

Chỉ dùng sau khi đường dẫn/release/boot flow và khả năng phục hồi đã được xác minh. --force ở đây ghi đè image, không phải cờ bỏ kiểm tra tương thích module.

Nếu máy dùng vị trí image hoặc kiểu artifact khác, lệnh ví dụ này không áp dụng nguyên xi. Không tự ghi một image khác chỗ rồi coi boot đã được cập nhật.

Các giao diện được mô tả trong [update-initramfs(8)](https://manpages.debian.org/trixie/initramfs-tools/update-initramfs.8.en.html) và [dracut(8)](https://manpages.debian.org/trixie/dracut-core/dracut.8.en.html).

### Đọc image bằng công cụ phù hợp

Khi công cụ có sẵn và đã biết đường dẫn đúng:

```bash
lsinitrd "/boot/initrd.img-$kernel_release"
```

Hoặc trong môi trường dùng công cụ phù hợp:

```bash
lsinitramfs "/boot/initrd.img-$kernel_release"
```

Đây là các lệnh xem danh mục theo khả năng công cụ. Không thêm tùy chọn unpack vào bài khảo sát; không cần tạo một cây file mới.

Danh mục giúp kiểm tra thành phần hiện diện. Muốn biết nội dung file policy cụ thể, dùng tính năng đọc file trong image của công cụ hoặc quy trình kiểm tra phù hợp, có giới hạn dữ liệu.

Một image liệt kê được chưa phải bằng chứng boot sẽ thành công; nó chỉ là một mốc kiểm tra.

## 9. Dry-run: kiểm tra đường nạp mà chưa insert/remove

Với module thật đã xác minh:

```bash
modprobe -n -v "$module_name"
```

-n/--dry-run không thực hiện insert/delete module và không chạy install/remove command như một thao tác thật; -v giúp thấy hành động dự định. [modprobe(8)](https://man7.org/linux/man-pages/man8/modprobe.8.html)

Không bỏ -n khi mục tiêu là khảo sát.

### Xem cấu hình modprobe hiệu lực

```bash
modprobe --show-config
```

Đầu ra có thể dài và chứa cấu hình nhiều module. Chỉ giữ những directive liên quan trong báo cáo; không sửa những mục khác để làm kết quả gọn.

Show-config giúp thấy cấu hình được parser đọc, nhưng không tự thay thế việc xem kernel command line, initramfs, script/service và trạng thái runtime.

Nếu dùng -C hoặc biến môi trường thay cấu hình, phải ghi ngữ cảnh ấy. Một dry-run với bộ cấu hình riêng không đại diện mặc định cho boot thật.

### So đường có áp blacklist

Khi cần so hành vi của đường modprobe có cờ -b:

```bash
modprobe -n -v --use-blacklist "$module_name"
```

Đối chiếu với dry-run trực tiếp và trợ giúp phiên bản. Không áp một mẫu đầu ra cố định cho mọi trường hợp module đã nạp hoặc parser khác phiên bản.

Không coi cờ -b trong lệnh bạn vừa thử chứng minh mọi chương trình khác trên máy đều gọi cùng cờ.

### Những điều dry-run không chứng minh

- Kernel sẽ chấp nhận chữ ký, symbol và định dạng module.
- Firmware/thiết bị thực sẵn sàng.
- Parameter có tác động chức năng đúng sau khi khởi tạo.
- Cấu hình ở root chính đã có trong image early boot.
- Bootloader sẽ chọn đúng image/kernel.
- Ứng dụng hoặc đường mạng sẽ tiếp tục phục vụ.

Nếu module đã nạp, mô phỏng có thể không in một hành động insert mới. Không dùng kết quả ấy làm phép kiểm tra duy nhất xem tham số ở lần boot tới sẽ là gì.

### Không dùng depmod làm phép nạp lại options

Depmod xây cơ sở thông tin dependency/alias của module theo kernel tree. Nó không thay parameter của một module đang chạy.

Sửa một dòng options hoặc blacklist không có nghĩa cần tự chạy depmod nếu module/package database không thay. Đừng thêm thao tác không liên quan để tạo cảm giác đã “apply”.

## 10. Áp dụng có kiểm soát trong công việc thật

Phần này mô tả điều kiện cho một công việc đã được giao, không phải chuỗi thực hành.

### Lập đường cơ sở

Ghi trước:

- Kernel release và phiên bản công cụ.
- Module rời hay built-in, trạng thái đang có.
- Thiết bị/workload và dependency liên quan.
- Giá trị runtime đã biết.
- File policy có hiệu lực và command line liên quan.
- Image early boot nếu có.
- Đường truy cập console và cách hoàn tác.

Không tự blacklist/gỡ driver root disk, mạng quản trị, console hoặc input cần để phục hồi khi chưa có phương án thích hợp.

### Thay ít và đúng nguồn

Với tình huống lab_filter giả định, thay đổi có thể gồm:

```conf
# /etc/modules-load.d/70-lab-filter.conf
lab_filter
```

```conf
# /etc/modprobe.d/70-lab-filter.conf
options lab_filter poll_ms=200
```

Nếu mục tiêu còn tránh driver lab_conflict qua alias, ghi một quy tắc riêng với lý do đã xác minh:

```conf
# /etc/modprobe.d/70-lab-conflict.conf
blacklist lab_conflict
```

Không tự tạo đủ cả ba file cho mọi ca. Một mục tiêu chỉ đổi parameter không cần thêm một blacklist hay danh sách nạp mới.

### Từ cấu hình tới runtime

Với module chưa nạp, một lần modprobe thật có thể insert module cùng dependency và bắt đầu tác động thiết bị.

Với module đã nạp, muốn nhận load-time options mới có thể cần một lần unload/reload được phép hoặc boot. Unload có thể bị chặn vì đang sử dụng; điều đó là dữ kiện về vòng đời, không phải lý do thêm cờ force.

Không dùng force rmmod/modprobe hoặc bỏ kiểm tra version để làm thử thành công. Nếu không thể dừng dependency/workload an toàn, chọn cửa sổ boot/phương án khác phù hợp.

### Kiểm chứng sau áp dụng hoặc sau boot

Đọc theo lớp:

1. Cấu hình được parser đọc đúng.
2. Boot/kernel và image đúng đối tượng dự kiến.
3. Module/trạng thái driver đúng mục tiêu.
4. Giá trị runtime đúng nếu có giao diện đọc.
5. Thiết bị và chức năng ứng dụng đạt tiêu chí.
6. Log không có lỗi mới liên quan trong khoảng cần xét.

Ví dụ truy vấn:

```bash
uname -r
lsmod
systemctl status systemd-modules-load.service --no-pager
journalctl -b -u systemd-modules-load.service -n 80 --no-pager
journalctl -k -b -n 100 --no-pager
```

Một service modules-load đã hoàn tất có thể active (exited) hoặc trạng thái phù hợp loại unit; nó không cần là daemon chạy liên tục để chứng minh từng module khỏe.

Nếu công cụ/đường log bị giới hạn quyền, ghi giới hạn. Không dọn log hoặc reset failed trước khi đọc nguyên nhân.

### Kiểm tra mục tiêu blacklist có phải mục tiêu đã định không

Không thấy module trong lsmod chỉ xác nhận một phần trạng thái hiện tại. Nó chưa chứng minh mọi lần yêu cầu tương lai sẽ bị chặn, hoặc chức năng thay thế đã hoạt động.

Nếu mục tiêu là tránh alias tự nạp, kiểm tra nguồn autoload, cấu hình và thiết bị theo quy trình được phép. Không gọi trực tiếp modprobe thật chỉ để “thử phá” quy tắc trên máy đang phục vụ.

## 11. Hoàn tác theo cùng các lớp đã thay

Một thay đổi persistent có thể ảnh hưởng nhiều lớp:

| Lớp đã thay | Phần hoàn tác cần xét |
|---|---|
| File modules-load.d cục bộ | Bỏ đúng yêu cầu tự nạp hoặc phục hồi nội dung cũ |
| File modprobe.d cục bộ | Bỏ đúng blacklist/options do công việc tạo |
| Tham số runtime | Trả về giá trị trước bằng giao diện được hỗ trợ hoặc vòng đời phù hợp |
| Initramfs | Tạo lại đúng image cần áp sau khi phục hồi policy |
| Kernel command line | Phục hồi cấu hình boot theo cơ chế nền tảng |
| Workload/service | Đưa về trạng thái vận hành đã được xác nhận |

Không xóa toàn bộ /etc/modprobe.d hoặc /etc/modules-load.d để hoàn tác một file. Nếu file dùng chung có cấu hình khác, chỉ phục hồi đúng phần thuộc công việc.

### Bỏ blacklist không tự nạp lại module

Xóa/quay lại một dòng blacklist thay đổi policy tương lai. Module đang vắng không tự xuất hiện chỉ vì một file được sửa.

Ngược lại, bỏ file tự nạp không gỡ module đã chạy. Cần kiểm tra runtime và quyết định vòng đời riêng.

### Boot kernel cũ chưa chắc bỏ policy mới

Kernel cũ và kernel mới có thể cùng đọc /etc/modprobe.d trên root chính. Nếu image cũ cũng đã được tạo lại với policy mới, chọn kernel cũ vẫn có thể gặp chính lỗi cấu hình ấy.

Một đường fallback phải xét cả kernel, initramfs, command line và file trên root, không chỉ giữ một image cũ.

### Khi máy không vào được hệ thống chính

Dùng console/rescue/boot flow đã chuẩn bị của nền tảng để phục hồi đúng cấu hình. Đây là công việc khôi phục boot có phạm vi riêng, không giải bằng cách gõ ngẫu nhiên những lệnh unload ở môi trường emergency.

Giữ bản cấu hình trước và thông tin image đã sửa giúp xác định đường hoàn tác. Không lưu passphrase/recovery secret trong một biên bản chia sẻ.

## 12. Thực hành quan sát và dry-run trên Ubuntu

Mục tiêu là xác định đúng nguồn cấu hình và kiểm tra giới hạn của nó. Bài không tạo file trong /etc, không nạp/gỡ module, không viết sysfs, không tạo lại initramfs và không reboot.

Dùng máy học tập hoặc môi trường được phép đọc trạng thái. Nếu đang trong container không có module tree/quyền host, ghi nhận giới hạn và dùng tình huống giả định ở phần sau.

### Bước 1: Ghi môi trường và trạng thái hiện tại

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
uname -r
modprobe --version
lsmod
```

Chọn một module **thật đã thấy**, trong phạm vi được phép đọc. Không chọn để nạp/gỡ, chỉ để truy vấn metadata.

Nếu lsmod không có dữ liệu trong môi trường hiện tại, không cài hoặc nạp một module chỉ để tạo đầu ra.

### Bước 2: Đọc metadata của cùng module

Gán tên thật đã xác minh:

```bash
module_name='ten_module_thuc_te'
modinfo "$module_name"
modinfo -p "$module_name"
modinfo -F depends "$module_name"
modinfo -F alias "$module_name"
```

Đọc tên trong module tree của kernel đang chạy. Không dùng một tên từ bài như lab_filter nếu module ấy không tồn tại.

Ghi:

- Filename/metadata theo công cụ.
- Module có khai báo parameter nào.
- Có dependency hoặc alias liên quan không.
- Metadata có đủ cho câu hỏi đang xét không.
- Module thuộc thiết bị/chức năng nào đã được xác minh, hoặc còn chưa rõ.

Không suy từ modinfo thành công rằng module chưa nạp sẽ nạp được dưới mọi điều kiện.

### Bước 3: Phân biệt metadata và runtime

Quan sát /sys/module với tên chuẩn hóa thực tế kernel đang trình bày. Không ghép một tên khác dấu gạch theo phỏng đoán rồi kết luận không tồn tại.

Nếu đúng module có thư mục parameters, liệt kê metadata các file:

```bash
ls -l "/sys/module/$module_name/parameters"
```

Nếu không có hoặc không được phép đọc, ghi điều ấy. Không chmod, không thêm sudo ngoài quyền đã được giao và không tạo thư mục.

Chọn đúng một file parameter thật có thể đọc, rồi dùng cat trên đường dẫn đã xác định. Ghi rằng giá trị này thuộc runtime hiện tại, còn modinfo -p mô tả giao diện tham số của module trên disk.

Không ghi một giá trị mới để thử khả năng writable.

### Bước 4: Xem cấu hình hiệu lực và file hiện có

```bash
modprobe --show-config
ls -l /etc/modprobe.d
ls -l /etc/modules-load.d
```

Nếu thư mục không có trong image tối giản, ghi trạng thái. Không tạo thư mục/file trong bài thực hành.

Tìm những directive thật liên quan module đang xét trong đầu ra show-config. Sau đó chỉ đọc những file cấu hình liên quan đã xác định theo phạm vi cho phép.

Bản ghi nên tách:

```text
Danh sách nạp tĩnh có nhắc module:
Options modprobe liên quan:
Blacklist/alias/softdep hoặc lệnh thay hành vi liên quan:
Nguồn file và khả năng override:
Nguồn kernel command line/initramfs còn cần xác minh:
```

Không có dòng options liên quan không chứng minh runtime parameter không có giá trị. Module vẫn có thể dùng mặc định hoặc nhận từ đường khác.

### Bước 5: Mô phỏng mà không nạp

Giữ nguyên -n:

```bash
modprobe -n -v "$module_name"
modprobe -n -v --use-blacklist "$module_name"
```

Nếu module đã nạp, công cụ có thể không đưa ra một insert mới. Nếu có dòng options/insmod/install dự định, đọc đúng ý nghĩa của chúng; -n không chạy các hành động ấy.

Trả lời:

1. Lệnh đang thử đường gọi tên trực tiếp hay đường alias?
2. Có yêu cầu áp blacklist cho tên không?
3. Có module dependency được công cụ nêu không?
4. Tham số trong kế hoạch có thể đến từ những nguồn nào?
5. Vì sao kết quả dry-run không kiểm chứng firmware, thiết bị hoặc boot?
6. Có một cấu hình install/remove command nào làm đường nạp khác mặc định không?

Không bỏ -n để tạo một khác biệt dễ quan sát.

### Bước 6: Đọc log nạp tĩnh theo nhu cầu

Trên máy dùng systemd và có dữ liệu journal:

```bash
systemctl status systemd-modules-load.service --no-pager
journalctl -b -u systemd-modules-load.service -n 80 --no-pager
```

Không restart service. Nếu truy vấn trạng thái trả nonzero vì unit failed/inactive, đó là dữ kiện; không nối nó với một hành động sửa tự động.

Log chỉ của service này không phải danh sách toàn bộ mọi module được nạp bởi mọi nguồn. Module có thể đến từ udev, dependency, initramfs hoặc lời gọi khác.

### Bước 7: Lập đề xuất, chưa áp dụng

Mẫu báo cáo:

```text
Kernel và phiên bản công cụ:
Môi trường/giới hạn quyền:
Module và chức năng đã xác minh:
Metadata parameter/dependency/alias:
Trạng thái module hiện tại:
Giá trị runtime đã đọc nếu có:
Nguồn cấu hình có hiệu lực:
Kết quả dry-run và phạm vi đường gọi:
Early boot/initramfs đã biết hoặc chưa biết:
Mục tiêu thay đổi nếu có:
Cấu hình dự kiến và cách kiểm chứng:
Đường hoàn tác cần chuẩn bị:
Thay đổi thực hiện trong bài: không có
```

Một kết quả tốt có thể là “chưa cần tự nạp vì driver đã có cơ chế autoload”, hoặc “chưa đủ dữ kiện để blacklist vì chưa biết driver đang giữ đường quản trị”.

Không bắt buộc phải đề xuất thêm file cấu hình để hoàn thành bài.

## 13. Tình huống tổng hợp: ba lớp chưa đồng bộ

Các dữ kiện sau giả định và độc lập với máy bạn đang thực hành.

### Bối cảnh

Một VM Ubuntu học tập có hai module rời:

- lab_filter cung cấp chức năng lọc của bài lab.
- lab_conflict cũng có alias khớp thiết bị của bài lab.
- Hai module đã có đúng cho kernel của VM; lỗi chữ ký/firmware không thuộc ca.
- Người quản trị có console và đường phục hồi đã kiểm chứng.
- Không module nào trong ca điều khiển root disk, mạng quản trị hoặc console.

Module lab_filter có tham số poll_ms hợp lệ ở load time. Giá trị mặc định là 100; runtime biểu lộ giá trị qua /sys/module/lab_filter/parameters/poll_ms. Tham số này trong ca **không writable runtime**.

Mục tiêu của lần bảo trì:

1. Nạp lab_filter tĩnh khi boot.
2. Dùng poll_ms=200 khi lab_filter được nạp.
3. Tránh autoload lab_conflict qua internal alias.
4. Không đặt một policy cấm mọi đường gọi tên trực tiếp.

### Trạng thái ban đầu

- Lab_filter đã được nạp từ initramfs và đang dùng poll_ms=100.
- Initramfs hiện có cấu hình cũ; nó chưa có options 200 mới.
- Root filesystem chính có một script lab-direct-load gọi trực tiếp modprobe lab_conflict.
- Bản cấu hình cũ được giữ để hoàn tác.
- Chưa xác minh generator và image boot đích trong lượt thao tác này.

Người học lưu các nội dung sau trên root filesystem chính:

```conf
# /etc/modules-load.d/70-lab-filter.conf
lab_filter
```

```conf
# /etc/modprobe.d/70-lab-filter.conf
options lab_filter poll_ms=200
blacklist lab_conflict
```

Ngay sau đó:

- Lsmod vẫn có lab_filter.
- Runtime poll_ms vẫn là 100.
- Dry-run cho thấy options 200 ở đường insert tương lai phù hợp.
- Script lab-direct-load vẫn có khả năng yêu cầu tên lab_conflict trực tiếp theo cơ chế không áp blacklist cho tên của ca.

### Câu hỏi cần giải trước khi đọc đáp án

1. Hai file đã đặt đúng vai trò cho mục tiêu tự nạp và options chưa?
2. Runtime 100 ngay sau lưu file có chứng minh cú pháp options sai không?
3. Chạy modprobe lab_filter lần nữa khi nó đã nạp có chắc đổi poll_ms thành 200 không?
4. Blacklist có phủ định nguồn gọi trực tiếp lab_conflict trong ca không?
5. Có thể kết luận chỉ cần reboot là mọi mục tiêu sẽ đạt khi initramfs còn cũ chưa?
6. Cần xác định những gì trước khi tạo lại image?
7. Có nên thêm một cơ chế cấm tuyệt đối chỉ vì script trực tiếp vẫn tồn tại không?
8. Khi hoàn tác, chỉ xóa file trên root chính đã đủ trong mọi trường hợp chưa?
9. Sau lần áp dụng có kiểm soát, cần bằng chứng nào cho từng mục tiêu?

## 14. Tự đối chiếu tình huống tổng hợp

### File đúng vai trò chưa đồng nghĩa runtime đã đổi

Modules-load.d đặt yêu cầu nạp tĩnh; modprobe.d đặt options và blacklist theo mục tiêu. Về phân loại vai trò, chúng phù hợp với ba ý định đã nêu.

Nhưng lab_filter đã nạp từ trước với 100. File mới không tự đổi tham số load-time của module hiện tại.

Dry-run thấy 200 là một bằng chứng về cấu hình cho đường xử lý được mô phỏng, chưa phải bằng chứng kernel hiện đang dùng 200.

### Một lần modprobe lặp không tạo một lần insert mới bắt buộc

Khi module đã có, modprobe có thể thành công mà không nạp lại. Không dùng mã 0 làm xác nhận poll_ms đã đổi.

Ca đã quy định parameter không writable runtime, nên không có đường ghi sysfs để đổi ngay. Cần một vòng đời nạp mới phù hợp, bằng unload/reload được đánh giá hoặc boot có kiểm soát với cấu hình đúng. Không force unload để rút ngắn phần đánh giá.

### Blacklist và script gọi tên là hai nguồn cần tách

Mục tiêu chỉ là tránh autoload qua internal alias. Blacklist đáp ứng một cơ chế ở lớp đó, không trở thành cấm tuyệt đối đối với đường gọi trực tiếp đã mô tả.

Cần xem script còn phục vụ mục tiêu gì, nó có thuộc phạm vi thay đổi không và có mâu thuẫn với kế hoạch vận hành không. Không mở rộng sang policy cấm tuyệt đối khi yêu cầu hiện tại đã nói không đặt mục tiêu ấy.

Nếu người quản trị muốn thay yêu cầu thành cấm mọi đường, đó là một thay đổi mục tiêu cần thiết kế riêng theo công cụ/kernel thật, không đạt chỉ bằng đổi tên file blacklist.

### Initramfs cũ có thể nạp trước với giá trị cũ

Nếu boot tiếp tục dùng image cũ để nạp lab_filter với 100, một lần xử lý modules-load.d về sau có thể chỉ gặp module đã tồn tại. Nó không bắt buộc thay giá trị thành 200.

Cần xác định đúng generator, kernel release, image và entry sẽ boot; chuẩn bị dung lượng/fallback; cập nhật policy/image theo quy trình thích hợp rồi kiểm tra nội dung liên quan.

Không tạo lại mọi image, kể cả fallback, theo một lệnh hàng loạt mà chưa đánh giá phạm vi.

### Kiểm chứng từng mục tiêu riêng

Sau áp dụng có kiểm soát:

| Mục tiêu | Bằng chứng cần có |
|---|---|
| Nạp lab_filter tĩnh | Cấu hình đúng, log/status nguồn nạp và module/chức năng hiện tại |
| Poll_ms=200 | Module được nạp với cấu hình đúng, runtime đọc ra 200 và chức năng đạt |
| Tránh alias lab_conflict | Policy blacklist đúng trong đường cần áp, nguồn autoload được xét và trạng thái thiết bị phù hợp |
| Không chặn mọi lời gọi trực tiếp | Không tự thêm policy vượt mục tiêu; ghi rõ giới hạn blacklist |
| Giữ khả năng phục hồi | Các file/image/command line đã thay có mapping và đường hoàn tác |

Không thể thay toàn bộ bảng bằng “lsmod có lab_filter”.

### Hoàn tác phải theo lớp thực đã đổi

Nếu đã cập nhật initramfs hoặc kernel command line, phục hồi file root thôi chưa chắc loại thay đổi khỏi lần boot tới.

Ngược lại, nếu chỉ thay file root và chưa áp runtime/boot artifact, hoàn tác có thể hẹp hơn. Cần hồ sơ thực tế, không thực hiện mọi bước hoàn tác giả định khi chúng chưa từng được thay.

## 15. Các ca ngắn độc lập

### Ca A: Options đặt nhầm thư mục

Một người lưu options lab_filter poll_ms=200 trong modules-load.d.

**Câu hỏi:** Vì sao đây không phải cách chung để truyền tham số?

**Tự đối chiếu:** Modules-load.d đọc danh sách tên module, còn cú pháp options thuộc modprobe.d. Phải tách yêu cầu nạp khỏi tham số khi nạp.

### Ca B: Blacklist xong module vẫn có trong lsmod

Module đã nạp trước khi file blacklist được tạo.

**Câu hỏi:** Đầu ra lsmod có đủ chứng minh blacklist không được đọc không?

**Tự đối chiếu:** Không. Blacklist không unload module hiện có. Kiểm tra policy hiệu lực và đường nạp tương lai riêng với runtime.

### Ca C: Direct load vẫn thành công

Một lời gọi modprobe trực tiếp theo tên không dùng cơ chế áp blacklist cho tên; file blacklist đã có.

**Câu hỏi:** Điều gì bị hiểu nhầm nếu báo blacklist hỏng?

**Tự đối chiếu:** Blacklist internal alias không đồng nghĩa chặn mọi đường nạp. Cần xác định caller, tùy chọn và mục tiêu policy thật.

### Ca D: Driver built-in

Một driver không phải module rời. Người học thêm blacklist rồi mong driver biến mất khỏi kernel sau boot.

**Câu hỏi:** Vì sao cách suy này không phù hợp?

**Tự đối chiếu:** Không có bước insert module qua modprobe theo mô hình ấy. Cần tài liệu built-in/parameter boot/khả năng vô hiệu hóa đúng của driver, không bịa tham số chung.

### Ca E: Modinfo chỉ mô tả parameter

Modinfo -p hiện poll_ms, nhưng runtime đang dùng 100. File options mới đặt 200.

**Câu hỏi:** Nguồn nào nói kiểu/mô tả và nguồn nào nói giá trị hiện tại?

**Tự đối chiếu:** Modinfo đọc metadata bản module trên disk. Sysfs parameter nếu có là giao diện runtime. File options là chủ đích cho lần nạp theo đường đọc nó, không tự cập nhật runtime.

### Ca F: Dry-run đạt nhưng kernel từ chối chữ ký

Modprobe -n -v cho kế hoạch phù hợp; lần nạp thật sau đó bị từ chối vì chữ ký theo policy của máy.

**Câu hỏi:** Hai kết quả có mâu thuẫn không?

**Tự đối chiếu:** Không. Dry-run không thực hiện kiểm tra nạp thật trong kernel. Cần giải điều kiện chữ ký theo quy trình phù hợp, không force hoặc tắt bảo vệ như phản xạ.

### Ca G: Có trong image nhưng không được nạp

Danh mục initramfs chứa module; sau boot không có module trong lsmod.

**Câu hỏi:** Có đủ bằng chứng boot bị lỗi không?

**Tự đối chiếu:** Chưa. Hiện diện trong image và yêu cầu nạp là hai điều khác nhau; còn cần device trigger, policy, dependency và kết quả thực tế.

### Ca H: File 99- không giải quyết option trùng

Một tham số được khai báo trong nhiều file/alias/command line. Người quản trị thêm 99-local.conf và mặc định mọi dòng cũ mất hiệu lực.

**Câu hỏi:** Vì sao cần xem lại toàn bộ nguồn?

**Tự đối chiếu:** Modprobe có thể kết hợp option từ nhiều nơi; thứ tự file không là last-wins chung cho mọi trường hợp. Loại mâu thuẫn theo ý định và kiểm chứng giá trị thật.

### Ca I: Xóa file tự nạp rồi mong module unload

Người học bỏ tên module khỏi modules-load.d nhưng module vẫn chạy trong kernel hiện tại.

**Câu hỏi:** Có bất thường không?

**Tự đối chiếu:** Không. Thay yêu cầu boot tương lai không tự gỡ trạng thái hiện tại. Vòng đời runtime cần một quyết định riêng có phạm vi.

### Ca J: Boot kernel cũ vẫn có lỗi policy

Cả initramfs cũ và mới đã được tạo lại với một options sai; root chính cũng còn file ấy.

**Câu hỏi:** Chọn kernel cũ có bảo đảm bỏ lỗi cấu hình không?

**Tự đối chiếu:** Không. Fallback cần xét image, command line và root policy. Giữ một kernel cũ chưa đủ nếu mọi lớp cấu hình liên quan cùng mang lỗi.

### Ca K: Muốn driver tự nhận nhưng thêm danh sách tĩnh

Driver đã có alias đúng thiết bị và tự nạp thành công. Không có yêu cầu khác.

**Câu hỏi:** Có cần thêm vào modules-load.d để đạt mục tiêu không?

**Tự đối chiếu:** Chưa có lý do. Có thể giữ cơ chế tự động hiện tại và ghi bằng chứng; thêm nguồn nạp không tự làm hệ thống tốt hơn.

### Ca L: Gỡ module đang giữ mạng SSH

Người quản trị chỉ có SSH, chưa có console và muốn unload/reload driver quản lý đường mạng ấy để đổi tham số.

**Câu hỏi:** Điều kiện nào còn thiếu?

**Tự đối chiếu:** Phải có kế hoạch tác động mạng, đường truy cập phục hồi và thời điểm phù hợp. Không dựa vào việc phiên SSH đang hoạt động để bảo đảm có thể quản trị sau unload.

## 16. Biên bản cấu hình module

```text
Mục tiêu cụ thể:
Kernel release, công cụ và môi trường:
Module/built-in, thiết bị và workload liên quan:
Nguồn nạp đã xác định:
Metadata tham số và giá trị/đơn vị cần dùng:
Giá trị runtime trước:
File chính xác, nội dung trước/sau:
Nguồn policy khác, alias/dependency và command line:
Kernel/image/initramfs liên quan:
Kết quả show-config và dry-run:
Phạm vi áp dụng thật:
Kết quả module/parameter/runtime sau:
Chức năng đã kiểm chứng và log:
Đường hoàn tác cùng lớp artifact:
Giới hạn hoặc công việc cần theo dõi:
```

Không lưu secret hoặc thông tin nhạy cảm không cần thiết trong bản ghi. Không viết “đã apply” thay cho giá trị runtime, log và phép kiểm tra chức năng cụ thể.

## 17. Câu hỏi tự kiểm tra

1. Khi nào nên để driver tự nạp theo thiết bị thay vì thêm danh sách tĩnh?
2. Modules-load.d và modprobe.d khác nhau về vai trò/cú pháp ra sao?
3. Vì sao options không tự làm module được nạp lúc boot?
4. Vì sao blacklist không tự unload module?
5. Blacklist internal alias khác chặn direct load như thế nào?
6. Vì sao modinfo -p không phải lệnh đọc giá trị runtime?
7. Khi module đã nạp, vì sao một modprobe thành công chưa chứng minh options mới có hiệu lực?
8. Khi nào phải xét initramfs thay vì chỉ file trên root chính?
9. Có module trong image đã đủ chứng minh nó sẽ được nạp chưa?
10. Những điều nào dry-run không thử thay bạn?
11. Vì sao thứ tự 99- không giải quyết mọi option trùng?
12. Một đường hoàn tác cần theo những lớp nào nếu đã thay cả boot và runtime?

Cấu hình module chỉ rõ ràng khi nối được **nguồn yêu cầu → policy được đọc → thời điểm nạp → trạng thái thực tế → chức năng**. Giữ các lớp ấy tách biệt giúp bạn thay đúng hành vi, kiểm tra được kết quả và phục hồi đúng phần đã thay.
