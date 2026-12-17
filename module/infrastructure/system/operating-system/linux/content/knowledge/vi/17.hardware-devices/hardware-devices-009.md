# Chẩn đoán GPU, âm thanh, Bluetooth và thiết bị ngoại vi trên Ubuntu

“Màn hình ngoài không lên”, “loa không có tiếng” và “tai nghe đã kết nối nhưng không phát được” đều có thể được mô tả là lỗi phần cứng. Tuy nhiên, mỗi triệu chứng có nhiều lớp nguyên nhân: thiết bị chưa được nhận, driver chưa khởi tạo, firmware thiếu, dịch vụ không hoạt động, profile chưa phù hợp hoặc ứng dụng đang chọn sai đích.

Bài này xây dựng một quy trình chẩn đoán trên Ubuntu bằng bằng chứng có phạm vi. Các nhánh GPU, âm thanh, Bluetooth và ngoại vi cùng dùng một khung điều tra, nhưng có công cụ và giới hạn kết luận riêng.

Phần thực hành bắt buộc chỉ đọc trạng thái hiện tại. Không cần có đủ mọi loại phần cứng hoặc tự tạo một sự cố. Các phép thử chức năng tùy chọn chỉ thực hiện trên thiết bị bạn quản lý và khi không làm gián đoạn công việc.

## 1. Mục tiêu và kết quả mong muốn

Sau bài học, bạn có thể:

- Viết một mô tả triệu chứng đủ cụ thể để kiểm tra.
- Phân biệt máy thật, guest VM, phiên desktop, SSH và phiên remote.
- Đối chiếu nhận diện thiết bị, driver, firmware và trạng thái chức năng.
- Đọc các lớp GPU/display, ALSA/PipeWire và BlueZ bằng công cụ phù hợp.
- Phân biệt lỗi profile/route/quyền ứng dụng với lỗi nhận diện thiết bị.
- Thu thập log theo đúng thời điểm thay vì kết luận từ một dòng rời.
- Đề xuất bước kiểm tra tiếp theo có căn cứ, chưa cần thay đổi hàng loạt.

Kết quả tốt không nhất thiết là “đã sửa xong”. Trong phạm vi bài, kết quả có thể là đã thu hẹp tới một lớp, xác định được dữ liệu còn thiếu và giữ nguyên trạng thái để công việc sửa tiếp theo có thể xem xét.

## 2. Bắt đầu bằng một triệu chứng đo được

Tránh mô tả chung như “GPU lỗi” hoặc “Bluetooth không ổn”. Dùng cấu trúc:

~~~text
Thiết bị/chức năng:
Hành động gây triệu chứng:
Kết quả mong muốn:
Kết quả thực tế:
Thời điểm và tần suất:
Phạm vi ứng dụng/người dùng:
Thay đổi gần nhất đã biết:
~~~

Ví dụ:

> Trên phiên desktop cục bộ, màn hình ngoài cắm qua dock không có hình; màn hình trong vẫn hoạt động. Bảng Displays không hiện màn hình ngoài. Lỗi xuất hiện sau resume, chưa biết có xảy ra khi khởi động mới hay không.

Mô tả này tạo ra câu hỏi cụ thể: đường màn hình qua dock có được phát hiện sau resume không? Nó chưa gán nguyên nhân cho driver GPU.

Một ví dụ âm thanh:

> Loa laptop phát được âm thanh từ một ứng dụng, nhưng cuộc gọi trong trình duyệt không thu được micro. Chỉ trình duyệt này có triệu chứng.

Ở đây chưa có cơ sở cài lại toàn bộ ALSA hoặc PipeWire. Trước hết kiểm tra nguồn input và quyền của ứng dụng.

### 2.1. Ghi những gì đã thay đổi, không suy từ thời gian

Nếu lỗi xuất hiện “sau cập nhật”, ghi các phiên bản đã biết và thời điểm. Mối liên hệ thời gian là đầu mối, chưa xác nhận gói nào gây lỗi.

Đừng cùng lúc đổi kernel, firmware, profile và cấu hình ứng dụng. Khi mọi thứ đổi, bạn khó biết thay đổi nào có tác dụng hoặc gây tác dụng phụ.

## 3. Khung chẩn đoán chung

~~~text
Đúng môi trường và đúng thiết bị?
              │
              ▼
Thiết bị có được nhận diện?
              │
              ▼
Driver/firmware có khởi tạo?
              │
              ▼
Dịch vụ và phiên người dùng có thấy thiết bị?
              │
              ▼
Đúng profile, đích, nguồn và quyền?
              │
              ▼
Chức năng cụ thể có đạt?
~~~

| Lớp | Câu hỏi điển hình | Bằng chứng |
|---|---|---|
| Môi trường | Đang quan sát host hay guest, local hay remote? | Kernel, loại máy, phiên |
| Nhận diện | Có thiết bị trên bus không? | PCI/USB/sysfs |
| Driver/firmware | Có binding và kết quả khởi tạo không? | Driver in use, log kernel |
| Dịch vụ | Stack tương ứng có hoạt động đúng phạm vi không? | Dịch vụ hệ thống hoặc user |
| Chính sách/cấu hình | Đúng nguồn, đích, profile, quyền chưa? | Settings, graph, properties |
| Chức năng | Bài kiểm tra mục tiêu thành công không? | Kết quả tái hiện có kiểm soát |

“Có thiết bị trên bus”, “có module trong lsmod” và “chức năng hoạt động” là ba kết luận khác nhau. Không dùng một lệnh liệt kê thay cho toàn bộ sơ đồ.

## 4. Ghi đúng ngữ cảnh trước khi dùng công cụ

~~~bash
date -Is
cat /etc/os-release
uname -r
uname -m
printf 'Session type được môi trường báo: %s\n' "$XDG_SESSION_TYPE"
~~~

Biến session type là đầu mối về phiên hiện tại, không phải phép xác minh độc lập mọi trạng thái. Nếu trống trong SSH hoặc terminal khác, ghi trống; không tự điền Wayland hay X11.

### 4.1. Máy thật, VM và container

| Môi trường | Điều dễ nhầm |
|---|---|
| Máy thật | Tên thương mại không đủ nhận diện mọi biến thể phần cứng |
| VM | Guest thường thấy GPU, sound card hoặc USB do hypervisor trình bày |
| Container | Có thể dùng chung kernel nhưng không thấy đầy đủ bus, node, dịch vụ hoặc log host |
| Desktop remote | Thiết bị/rendering/audio có thể thuộc đường remote thay vì phần cứng cục bộ |
| SSH | Không mặc nhiên truy cập đúng phiên đồ họa hoặc user audio đang gặp lỗi |

Một guest có GPU ảo không được điều khiển GPU thật của host chỉ vì host có GPU đó. Một phiên remote dùng renderer phần mềm không tự chứng minh desktop cục bộ bị hỏng.

Nếu chẩn đoán âm thanh cho người đang đăng nhập desktop, chạy công cụ user-session từ đúng tài khoản và phiên đó. Thêm `sudo` có thể chuyển ngữ cảnh sang root, khiến kết quả không đại diện phiên cần điều tra.

### 4.2. Công cụ thiếu là giới hạn, không phải lỗi thiết bị

Không phải mọi Ubuntu đều cài `glxinfo`, `wpctl`, `bluetoothctl` hoặc `v4l2-ctl`. Server tối giản và desktop khác phiên bản có bộ công cụ khác nhau.

Nếu lệnh không có, ghi “thiếu công cụ”. Chưa có cơ sở ghi “không có GPU”, “không có âm thanh” hoặc cài cả stack để làm bài. Việc bổ sung công cụ cần theo quy trình gói của môi trường, tách khỏi phần quan sát.

## 5. Bộ bằng chứng nền tối thiểu

Chọn lệnh phù hợp phần cứng hiện có:

~~~bash
lspci -Dnnk
lsusb
lsusb -t
~~~

- PCI: giữ địa chỉ đầy đủ và mã vendor/device.
- USB: giữ vendor/product, vị trí hiện tại và chức năng/interface liên quan.
- `Kernel driver in use` thể hiện driver đang tiếp nhận thiết bị PCI.
- `Kernel modules` là danh sách ứng viên, không phải bằng chứng mọi module đó đang dùng.

Tham khảo cách đọc [lspci(8)](https://man7.org/linux/man-pages/man8/lspci.8.html) và [lsusb(8)](https://man7.org/linux/man-pages/man8/lsusb.8.html).

Không cần đọc sâu thanh ghi PCI, reset USB hoặc quét thiết bị với chế độ can thiệp cho bài cơ bản.

### 5.1. Driver, firmware và phần mềm người dùng

| Thành phần | Vai trò |
|---|---|
| Driver kernel | Tiếp nhận và điều khiển thiết bị ở phía Linux |
| Firmware/dữ liệu thiết bị | Có thể cần để thiết bị hoặc driver khởi tạo |
| Thư viện/dịch vụ user-space | Nối ứng dụng với chức năng hệ thống |
| Cấu hình/profile/route | Chọn cách dùng thiết bị cho nhu cầu cụ thể |

Một module được nạp chưa chứng minh thiết bị hoàn tất khởi tạo. Một tệp firmware có trên đĩa chưa chứng minh đã được dùng. Một dịch vụ active chưa chứng minh nó chọn đúng thiết bị.

Nếu gặp lỗi module do chữ ký, đó là câu hỏi chấp nhận mã driver. Đừng sửa bằng cách tải blob firmware ngẫu nhiên hoặc tắt Secure Boot. Nếu gặp lỗi firmware, đọc tên yêu cầu, lựa chọn dự phòng và kết quả cuối trong log.

## 6. Đọc log theo một lần tái hiện

Ví dụ, ngay sau triệu chứng trong một phép thử được cho phép:

~~~bash
journalctl -k -b --since "10 minutes ago" --no-pager
~~~

Đối với sự kiện xảy ra từ lúc boot:

~~~bash
journalctl -k -b --no-pager
~~~

Nếu dữ liệu journal không phù hợp và có quyền, có thể đọc `dmesg`. Không xóa log. Nếu không có quyền, ghi giới hạn đó; “không đọc được” không phải “không có lỗi”.

Cần nối bốn dữ liệu:

~~~text
Mốc thời gian
    + thiết bị/địa chỉ
    + hành động đã làm
    + kết quả cuối của hành động
~~~

Một warning cũ có thể không liên quan triệu chứng mới. Một lần yêu cầu firmware thất bại có thể được theo sau bởi lần tải lựa chọn khác thành công. Đọc cả chuỗi và đối chiếu chức năng.

Với sự cố chỉ xuất hiện sau suspend/resume hoặc cắm dock, ghi chính xác giai đoạn. Không trộn log của hai lần boot rồi coi đó là một phiên thử.

## 7. Nhánh GPU: tách rendering, màn hình và ứng dụng

“Đồ họa không ổn” ít nhất có các nhóm:

| Triệu chứng | Lớp cần bắt đầu |
|---|---|
| Không có hình ngay sau boot | Giai đoạn boot, driver/display và đường truy cập thay thế |
| Có desktop nhưng 3D chậm | Renderer, thư viện và GPU ứng dụng thực dùng |
| Màn hình ngoài không được nhận | Connector, dock/cáp và cấu hình display |
| Chỉ một ứng dụng lỗi | Backend/API, sandbox và cấu hình ứng dụng |
| Chỉ lỗi qua remote | Đường remote và renderer của phiên đó |
| Chỉ lỗi sau resume | Log chuyển trạng thái nguồn, thiết bị và compositor |

Không mặc định cài một driver mới cho mọi nhóm.

### 7.1. Nhận diện GPU và driver

Trong `lspci -Dnnk`, đọc các chức năng liên quan VGA/display/3D và địa chỉ của chúng. Với laptop nhiều GPU, ghi từng GPU riêng.

Dùng địa chỉ thật để đọc lại, ví dụ mẫu:

~~~text
lspci -Dnnk -s DIA_CHI_PCI_DA_XAC_DINH
~~~

Chỗ giữ chỗ phải được thay trước khi chạy. Một GPU hiện trên bus chưa nói màn hình nào nối với nó hoặc ứng dụng nào đang render bằng nó.

Có thể quan sát node và connector do DRM trình bày:

~~~bash
ls -l /dev/dri
ls -l /sys/class/drm
~~~

Không coi các số `card0`, `card1` là danh tính bất biến giữa mọi lần boot. Node có mặt cũng không phải bài kiểm thử tăng tốc.

### 7.2. Phiên Wayland/X11 và giới hạn công cụ

Trên phiên Wayland, ứng dụng X11 có thể đi qua Xwayland. Dữ liệu từ một công cụ X11 không tự đại diện toàn bộ cấu hình màn hình do compositor Wayland quản lý. Kiến trúc được mô tả trong [X11 Application Support của Wayland](https://wayland.freedesktop.org/docs/book/Xwayland.html).

Vì vậy, đừng dùng `xrandr` như công cụ duy nhất để kết luận màn hình vật lý không tồn tại trên Wayland. Quan sát Settings → Displays của phiên cục bộ và nối thêm dữ liệu driver/connector.

Đừng đổi loại phiên hoặc sửa boot parameters chỉ để một công cụ cho kết quả quen thuộc. Nếu thử một phiên khác trong công việc riêng, ghi đó là thay đổi môi trường của phép so sánh.

### 7.3. Quan sát renderer nếu công cụ đã có

Trong đúng phiên đồ họa gặp lỗi, nếu `glxinfo` đã cài:

~~~bash
glxinfo -B
~~~

Đọc renderer và thông tin API mà công cụ truy vấn. Trên Wayland, đây thường là đường GLX/Xwayland của chương trình đó; không phải phép đo mọi backend hay mọi ứng dụng.

Nếu dùng Vulkan và công cụ phù hợp đã có:

~~~bash
vulkaninfo --summary
~~~

Kết quả OpenGL và Vulkan trả lời các câu hỏi theo API khác nhau. Một API hoạt động không chứng minh mọi API đều hoạt động. Lỗi “không mở được display” từ SSH cũng không tự là lỗi driver GPU.

`llvmpipe` là renderer phần mềm của Mesa. Nếu nó xuất hiện ngoài dự kiến trên desktop cục bộ cần tăng tốc, đây là đầu mối điều tra. Nó không tự chứng minh GPU vật lý hỏng; môi trường remote/VM hoặc lựa chọn runtime cũng cần xem xét. Nguồn: [LLVMpipe của Mesa](https://docs.mesa3d.org/drivers/llvmpipe.html).

Không dùng một điểm benchmark làm chẩn đoán đầu tiên. Trước khi đo hiệu năng, xác nhận chương trình thực sự dùng renderer nào trong phiên nào.

### 7.4. Màn hình ngoài và dock

Ghi sơ đồ kết nối thật:

~~~text
Cổng máy
  → cáp/adapter
  → dock nếu có
  → cáp màn hình
  → input được chọn trên màn hình
~~~

Hình dạng cổng chưa đủ mô tả khả năng và đường tín hiệu của cả chuỗi. Cần biết model dock/adapter, chuẩn kết nối được hỗ trợ và giới hạn mode mà thiết bị công bố.

Trong Settings → Displays, chỉ quan sát:

- Có tên màn hình ngoài không?
- Nó đang được bật, nhân bản hay mở rộng theo trạng thái hiện tại?
- Độ phân giải, refresh rate và vị trí đang là gì?
- Lỗi ở mọi màn hình hay một cổng cụ thể?
- Màn hình có chọn đúng input không?

Không ghi đè cấu hình Xorg hoặc chạy lệnh đổi mode chưa được xác định. Một màn hình có trong danh sách nhưng không có hình là nhánh khác với hoàn toàn không được phát hiện.

Nếu cần đọc trạng thái connector sysfs hiện có:

~~~bash
for status_file in /sys/class/drm/card*-*/status; do
    [ -r "$status_file" ] || continue
    printf '%s: ' "$status_file"
    cat "$status_file"
done
~~~

Trạng thái `connected` chỉ cho biết mức phát hiện tương ứng, không bảo đảm mode đã áp dụng, màn hình đã hiện ảnh hoặc đường cáp đạt băng thông. Tên connector cần nối đúng card và sơ đồ kết nối.

Một phép so sánh bằng cáp/cổng khác chỉ có ý nghĩa khi biết thay yếu tố nào. Thực hiện trên thiết bị học tập khi không gián đoạn công việc, rồi ghi kết quả trước/sau; không thay cả dock, GPU và kernel cùng lúc.

### 7.5. Máy có nhiều GPU và trường hợp NVIDIA

Trên laptop hybrid, GPU render, GPU điều khiển một cổng và GPU mà công cụ quản lý liệt kê có thể không cùng một vai trò.

Nếu hệ thống đã dùng driver NVIDIA cùng công cụ tương ứng, `nvidia-smi` cung cấp dữ liệu của đường driver NVIDIA được hỗ trợ. Nó không phải công cụ chung cho mọi GPU và không chứng minh màn hình đang được điều khiển hoặc một ứng dụng OpenGL đang render đúng bằng GPU đó.

Nếu công cụ không kết nối được driver, đọc lỗi, driver đang dùng, module cho kernel hiện tại và log. Không dùng ngay lệnh gỡ sạch mọi gói đồ họa.

Ubuntu cung cấp công cụ và gói quản lý driver; nên theo hướng dẫn đúng phiên bản thay vì trộn trình cài ngoài với bộ gói đang dùng. Tham khảo [Install NVIDIA drivers](https://ubuntu.com/desktop/docs/en/latest/how-to/graphics/install-nvidia-drivers/). Bài này chưa cài hoặc đổi nhánh driver.

### 7.6. Kết luận vừa đủ cho GPU

Ví dụ:

> GPU đã được nhận trên PCI và có driver đang gắn. Trong phiên local đang xét, chương trình GLX báo renderer phần mềm. Chưa xác định nguyên nhân lựa chọn renderer và chưa kiểm tra backend Vulkan. Không có thay đổi driver.

Hoặc:

> Màn hình ngoài chưa xuất hiện trong trạng thái Displays sau resume, trong khi màn hình trong hoạt động. Đã ghi sơ đồ dock và log cùng thời điểm. Chưa đủ cơ sở kết luận GPU vật lý hỏng.

## 8. Nhánh âm thanh: từ ALSA tới nguồn và đích của ứng dụng

Một đường phát thường gặp:

~~~text
Ứng dụng
    → sound server / chính sách phiên
    → thiết bị và route được chọn
    → driver/hardware
    → loa hoặc tai nghe
~~~

Đường thu đi chiều ngược lại qua micro và nguồn capture. Một ứng dụng có thể dùng API/đường riêng, nên cần ghi cách dùng thực tế khi khác mô hình.

Ubuntu Desktop có các phiên bản dùng PipeWire và lớp tương thích cho ứng dụng PulseAudio/JACK; các bản hoặc cấu hình khác có thể dùng stack khác. Đừng cài hai stack song song để thử khi chưa xác định stack hiện tại. Tài liệu nền: [Audio on Ubuntu](https://wiki.ubuntu.com/Audio_on_Ubuntu).

### 8.1. Bắt đầu từ phạm vi triệu chứng

| Triệu chứng | Câu hỏi đầu tiên |
|---|---|
| Mọi ứng dụng đều im | Đích output, mute, route và thiết bị của phiên |
| Chỉ một ứng dụng im | Stream, output riêng và cấu hình ứng dụng |
| Loa được, HDMI không | Sink/profile/port HDMI và đường display |
| Phát được nhưng không thu | Source/input, mute micro, quyền và profile |
| Chỉ tai nghe Bluetooth lỗi | Kết nối Bluetooth cộng lớp âm thanh/profile |
| Sau resume mới mất tiếng | Trạng thái dịch vụ, route và log chuyển nguồn |

Đừng dùng “có card trong ALSA” làm câu trả lời cho câu hỏi trình duyệt có quyền dùng micro hay không.

### 8.2. Đọc thiết bị ALSA

Nếu công cụ có sẵn:

~~~bash
cat /proc/asound/cards
aplay -l
arecord -l
~~~

`aplay -l` liệt kê thiết bị phát phần cứng qua ALSA; `arecord -l` liệt kê thiết bị thu. Chúng không ghi âm khi có `-l`. `-L` là truy vấn PCM logic, không cùng ý nghĩa với `-l`. Xem [aplay/arecord(1)](https://manpages.debian.org/bookworm/alsa-utils/aplay.1.en.html).

Lưu ý:

- Một thiết bị có thể chỉ phát hoặc chỉ thu.
- Số card/device có thể đổi; đừng mặc định card `0` là loa laptop.
- Tai nghe Bluetooth có thể được trình bày qua sound server mà không là một sound card ALSA kiểu PCI/USB trong danh sách này.
- Thiếu quyền hoặc môi trường VM có thể làm dữ liệu khác kỳ vọng.

Không chạy `arecord` không giới hạn để “xem có micro không”. Phần quan sát chỉ cần truy vấn danh sách và trạng thái.

### 8.3. Đọc dịch vụ đúng phiên người dùng

Nếu môi trường dùng PipeWire/WirePlumber:

~~~bash
systemctl --user status pipewire pipewire-pulse wireplumber --no-pager
~~~

Chạy bằng tài khoản của phiên gặp lỗi, không thêm `sudo`. Nếu một unit không có, ghi rõ; có thể stack/phiên bản không dùng unit đó.

Dịch vụ active không chứng minh có đúng sink/source. Dịch vụ failed là đầu mối cần đọc log, chưa phải lý do xóa mọi cấu hình.

Log đúng phiên:

~~~bash
journalctl --user -u pipewire -u pipewire-pulse -u wireplumber \
    -b --since "10 minutes ago" --no-pager
~~~

Nếu không có user bus/session từ SSH, đừng diễn giải lỗi kết nối như âm thanh desktop đã chết. Quay lại câu hỏi đang truy vấn ai và phiên nào. WirePlumber có hướng dẫn đọc trạng thái/log trong [Getting started](https://pipewire.pages.freedesktop.org/wireplumber/daemon/getting_started.html).

### 8.4. Đọc graph và mute

Nếu `wpctl` có sẵn:

~~~bash
wpctl status
wpctl get-volume @DEFAULT_AUDIO_SINK@
wpctl get-volume @DEFAULT_AUDIO_SOURCE@
~~~

`Sink` là đích nhận âm thanh phát; `Source` là nguồn cấp âm thanh thu. Xem node, nguồn/đích mặc định và mute được báo. Nếu chưa có default, giữ lỗi làm bằng chứng.

Để tìm thông tin của một object, lấy ID từ kết quả hiện tại rồi dùng mẫu:

~~~text
wpctl inspect ID_VUA_DOC
~~~

Không chạy nguyên `ID_VUA_DOC`. ID là dữ liệu runtime; đừng copy số từ ảnh hướng dẫn hoặc dùng lại số sau khi dịch vụ khởi động lại mà chưa đối chiếu.

Các chức năng đọc `status`, `inspect` và `get-volume` được mô tả trong [wpctl(1)](https://pipewire.pages.freedesktop.org/wireplumber/man/wpctl.html). Không dùng các lệnh `set-*` hoặc reset trong phần khảo sát.

### 8.5. Khi có công cụ pactl

Có thể đọc đường tương thích PulseAudio:

~~~bash
pactl info
pactl list short sinks
pactl list short sources
~~~

Một server tương thích PipeWire có thể trả lời API này. Vì vậy, việc `pactl` chạy được không chứng minh daemon PulseAudio gốc đang được dùng. Đọc trường server và dịch vụ thực tế.

Danh sách nguồn có thể có monitor của một sink. Monitor không phải micro vật lý; chọn nhầm nó có thể thu âm thanh playback thay vì giọng nói. Lệnh list là truy vấn, chưa chứng minh ứng dụng đã nối đúng stream. Tham khảo [pactl(1)](https://manpages.debian.org/bookworm/pulseaudio-utils/pactl.1.en.html).

### 8.6. Profile, port và stream

| Lựa chọn | Ví dụ câu hỏi |
|---|---|
| Profile thiết bị | Thiết bị đang cung cấp kiểu chức năng nào? |
| Port/route | Loa, jack, HDMI hay một đường vật lý nào đang được chọn? |
| Sink/source mặc định | Ứng dụng mới sẽ được định tuyến theo chính sách nào? |
| Stream ứng dụng | Ứng dụng đang chạy thực sự nối tới đâu? |
| Mute/volume | Mức của thiết bị và của từng stream ra sao? |

Một đích mặc định mới không nhất thiết chuyển mọi stream đang tồn tại. Một ứng dụng cũng có lựa chọn riêng.

Trong Settings → Sound, quan sát output, input, profile được hiển thị và mức mute. Trong ứng dụng, quan sát tên nguồn/đích đã chọn và quyền dùng micro. Ghi trước khi thay đổi.

Nếu một ứng dụng khác dùng được micro, đó là dữ liệu giúp thu hẹp phạm vi, không phải chứng minh mọi đường audio đều hoàn hảo. So sánh cùng nguồn, cùng thời điểm và cùng điều kiện.

### 8.7. Phép thử chức năng tùy chọn

Chỉ khi được phép và không ảnh hưởng cuộc gọi/phát trực tiếp:

- Dùng một đoạn âm thanh ngắn quen thuộc, mức âm lượng phù hợp, để xác nhận đúng đích.
- Với micro, quan sát chỉ báo input của nguồn đã chọn nếu môi trường cho phép; không ghi dữ liệu riêng của người khác.
- Nếu cần một bản ghi ngắn cho công việc cụ thể, xác định trước nguồn, thời lượng và nơi lưu; đây là bước riêng, không bắt buộc của bài.

Không phát test tone lớn hoặc đổi mọi output cùng lúc. Không restart stack âm thanh trong khi đang dùng nó để trao đổi quan trọng.

## 9. Nhánh Bluetooth: controller, kết nối và profile

Bluetooth có ít nhất hai đối tượng phải tách:

- **Controller/adapter của máy**: phần cứng và stack cục bộ.
- **Thiết bị từ xa**: tai nghe, chuột, bàn phím hoặc thiết bị khác.

Tai nghe không có trong một danh sách không có nghĩa adapter bị mất. Adapter có mặt không có nghĩa tai nghe đã ghép đôi, kết nối và có profile cần thiết.

### 9.1. Đọc radio và dịch vụ

~~~bash
rfkill list
systemctl status bluetooth --no-pager
~~~

Đây là truy vấn. Không chạy `rfkill unblock all` chỉ để thử.

Soft block là trạng thái chặn bằng phần mềm; hard block cần xét công tắc/phím/chính sách phần cứng tương ứng. Bỏ soft block không bảo đảm vượt hard block. Xem [rfkill(8)](https://man7.org/linux/man-pages/man8/rfkill.8.html).

Dịch vụ Bluetooth là dịch vụ hệ thống, khác với dịch vụ âm thanh của user. Active chưa chứng minh có controller dùng được; unit không có cũng cần giải thích theo môi trường, không kết luận ngay phần cứng chết.

### 9.2. Đọc controller mà chưa ghép đôi

Nếu công cụ đã có:

~~~bash
bluetoothctl list
bluetoothctl show
bluetoothctl devices
~~~

`list` đọc controller; `show` đọc thông tin controller được chọn hoặc mặc định; `devices` đọc các đối tượng thiết bị công cụ biết. Đây không phải một cuộc quét mới bảo đảm liệt kê mọi thiết bị xung quanh.

Nếu có nhiều controller, dùng địa chỉ controller thật với `show` để tránh đọc nhầm adapter. Giữ địa chỉ đầy đủ trong phiếu nội bộ khi cần nối dữ liệu, nhưng không chia sẻ địa chỉ hoặc tên riêng không cần thiết.

Cách dùng lệnh đọc và các lệnh có thay đổi được mô tả trong [bluetoothctl(1)](https://manpages.debian.org/trixie/bluez/bluetoothctl.1.en.html).

Không chạy `pair`, `remove`, `trust`, `power` hay `scan on` trong phần khảo sát. Các thao tác đó có mục tiêu và tác động riêng; đặc biệt ghép đôi lại có thể thay thông tin ghép đôi hiện tại.

### 9.3. Đọc đúng thiết bị từ xa

Với địa chỉ thực đã có trong dữ liệu thiết bị:

~~~text
bluetoothctl info DIA_CHI_THIET_BI_DA_XAC_DINH
~~~

Đọc các trạng thái mà phiên bản công cụ cung cấp:

| Thuộc tính | Cách hiểu giới hạn |
|---|---|
| Paired/Bonded | Có thông tin ghép đôi/bond tương ứng; không có nghĩa đang kết nối |
| Trusted | Chính sách tin cậy đã đặt; không chứng minh chức năng đang hoạt động |
| Connected | Có kết nối ở mức được báo; chưa đảm bảo mọi profile/media |
| UUID/dịch vụ | Khả năng/dịch vụ được biết; chưa phải kiểm thử chức năng |
| Powered của controller | Adapter đang ở trạng thái nguồn được báo; chưa phải kết nối với remote |

Không thấy một field trong phiên bản công cụ không đồng nghĩa field đó có giá trị “no”. Ghi thông tin thực có.

Một thiết bị đã paired có thể đang tắt, ở xa hoặc đang dùng kết nối khác. Không xóa pairing trước khi biết triệu chứng và mục tiêu; thao tác xóa có thể làm mất đường vào bằng bàn phím/chuột Bluetooth.

### 9.4. Log hai phía của đường cục bộ

~~~bash
journalctl -u bluetooth -b --since "10 minutes ago" --no-pager
journalctl -k -b --since "10 minutes ago" --no-pager
~~~

Log dịch vụ giúp xem BlueZ và kết nối; log kernel giúp xem adapter, firmware và bus. Với tai nghe, còn cần log và graph âm thanh của **đúng user đang active**.

Một lỗi firmware trên adapter khác hoặc trước một lần fallback thành công không đủ giải thích hiện tượng tai nghe mới. Nối đúng địa chỉ/controller, mốc thời gian và kết quả cuối.

### 9.5. Tai nghe connected nhưng không có tiếng

Đường cần nối:

~~~text
Adapter cục bộ sẵn sàng
    → thiết bị từ xa đã kết nối
    → profile/dịch vụ audio được dùng
    → PipeWire/WirePlumber của user tạo node
    → ứng dụng nối đúng sink/source
    → volume/mute và thiết bị đích phù hợp
~~~

Nếu BlueZ báo connected nhưng `wpctl status` của phiên đúng không thấy node audio, điều tra tích hợp BlueZ–audio và chính sách phiên trước khi cài lại driver USB.

WirePlumber có cơ chế quản lý Bluetooth theo dịch vụ BlueZ và phiên người dùng, với các profile/codec khác nhau. Tài liệu: [Bluetooth configuration của WirePlumber](https://pipewire.pages.freedesktop.org/wireplumber/daemon/configuration/bluetooth.html).

### 9.6. Profile nghe nhạc và đàm thoại

Tai nghe Bluetooth có thể dùng các profile khác nhau cho phát media và đàm thoại. Một profile ưu tiên chất lượng phát không nhất thiết cung cấp đường micro giống profile đàm thoại. Tên/profile thực và khả năng phụ thuộc thiết bị, adapter và stack.

Khi ứng dụng mở micro, profile có thể đổi theo chính sách; chất lượng nghe thay đổi không tự là lỗi firmware. Với LE Audio và các codec khác, không áp tuyệt đối một kết luận dành cho tai nghe Bluetooth Classic cũ.

Ghi profile trước/sau khi ứng dụng dùng micro, nguồn thu thực được chọn và kết quả chức năng. Không ép codec hoặc chép cấu hình WirePlumber của phiên bản khác vào máy chỉ vì muốn giữ một tên profile.

## 10. Nhánh ngoại vi: chọn theo chức năng và bus

“Thiết bị USB không hoạt động” cần nêu rõ: không xuất hiện trên bus, có trên bus nhưng không có node, có node nhưng không có quyền hay chỉ một ứng dụng không dùng được?

Một ngoại vi có thể là thiết bị composite gồm camera, micro và nút điều khiển. Một chức năng tốt chưa chứng minh mọi interface tốt; một interface lỗi chưa chứng minh toàn thiết bị không có driver.

### 10.1. Cây USB và chuỗi kết nối

~~~bash
lsusb
lsusb -t
~~~

Ghi port/hub, vendor/product và interface/driver liên quan. Số bus/device có thể đổi khi cắm lại; cần thêm nhận diện nếu so sánh qua nhiều lần.

Khi lỗi qua hub/dock:

- Có lỗi ở mọi thiết bị sau hub hay một thiết bị?
- Thiết bị có nguồn phụ hoặc yêu cầu nguồn nào?
- Lỗi xảy ra ngay khi cắm, sau một thời gian hay sau resume?
- Cắm trực tiếp có được thử trong phạm vi cho phép không?
- Có thay đổi một yếu tố mỗi lần không?

Không reset hub đang phục vụ bàn phím, ổ đĩa và mạng để làm bài. Một phép thử bằng cổng khác cần được lên phạm vi, nhất là với thiết bị đang ghi dữ liệu.

### 10.2. Camera và các node video

Nếu `v4l2-ctl` đã có:

~~~bash
v4l2-ctl --list-devices
~~~

Sau khi xác định đúng node và được phép truy vấn:

~~~text
v4l2-ctl --device=NODE_VIDEO_DA_XAC_DINH --info
~~~

Các lệnh này đọc danh sách/capability, không yêu cầu stream hình. Không tự chạy lệnh capture để chứng minh camera có node.

Một camera có thể tạo nhiều node cho video, metadata hoặc chức năng khác. `/dev/video0` không được coi là camera duy nhất hoặc node capture đúng trong mọi máy. Các node còn có thể thuộc thiết bị codec/ảo.

Nếu ứng dụng báo không dùng được camera, kiểm tra:

- camera được liệt kê theo loại nào;
- node và capability phù hợp;
- shutter/công tắc riêng tư;
- quyền của ứng dụng hoặc browser site;
- portal/sandbox khi liên quan;
- có ứng dụng khác đang sử dụng;
- log lúc ứng dụng mở thiết bị.

Một số camera tích hợp có đường media phức tạp, không chỉ USB UVC; không dùng danh sách USB trống để kết luận không có camera. Tham khảo khả năng truy vấn của [v4l2-ctl(1)](https://manpages.debian.org/bookworm/v4l-utils/v4l2-ctl.1.en.html).

### 10.3. Bàn phím, chuột và thiết bị nhập

Phân biệt:

- không có thiết bị trên bus;
- có thiết bị nhưng không có sự kiện input;
- sự kiện có nhưng layout/tốc độ hoặc ứng dụng xử lý khác;
- chỉ lỗi trong remote hoặc một phiên desktop.

Không thu mọi sự kiện bàn phím để làm bài khảo sát. Các công cụ theo dõi input có thể thấy dữ liệu gõ; chỉ dùng trong công việc có phạm vi và tránh mật khẩu/nội dung riêng.

Với bàn phím/chuột Bluetooth đang là đường điều khiển duy nhất, không tắt radio, xóa pairing hoặc restart toàn stack mà chưa có cách điều khiển thay thế.

### 10.4. Thiết bị serial, lưu trữ và máy in

| Loại | Câu hỏi phân biệt |
|---|---|
| USB–serial | Có node tty đúng chiếc, quyền mở, cấu hình serial và ứng dụng đích không? |
| Lưu trữ | Thiết bị được nhận khác với có partition/filesystem và đã mount |
| Máy in | Nhận thiết bị khác với queue, driver/filter và trạng thái job |
| Dock đa chức năng | Từng chức năng có thể đi theo đường bus/driver khác nhau |

Không format, mount ghi hoặc chạy kiểm tra ghi trên ổ chỉ để xác định nó có mặt. Không gửi chuỗi ngẫu nhiên vào cổng serial vì phía sau có thể là thiết bị điều khiển.

Với máy in, không hủy mọi job hoặc cài lại hệ thống in khi dữ liệu mới chỉ cho biết cáp đang được nhận. Mỗi loại ngoại vi cần bài kiểm tra chức năng riêng theo nhu cầu.

## 11. Các sự cố đi qua nhiều nhánh

### 11.1. HDMI có hình nhưng không tiếng

Có hình xác nhận được một phần đường display, chưa chứng minh sink âm thanh HDMI đang được chọn.

Đọc card/thiết bị ALSA phù hợp, sink/profile/port của phiên và input/volume của màn hình. Một màn hình không có loa hoặc đường phát tương ứng cần được xét theo thiết kế thiết bị.

Không cài lại driver GPU chỉ từ việc ứng dụng vẫn đang phát tới loa trong.

### 11.2. Dock mất màn hình, USB vẫn chạy

USB data hoạt động không chứng minh đường video của dock đang tốt. Ghi từng chức năng, model dock/cáp và trạng thái connector. Cần hiểu đường video của cấu hình đó, không chỉ nhìn hình dạng USB-C.

Ngược lại, màn hình hoạt động không chứng minh mọi cổng USB của dock có đủ nguồn hoặc driver cho ngoại vi.

### 11.3. Tai nghe nghe được, micro không có

Có thể profile hiện tại chỉ cung cấp đường media mong muốn, ứng dụng chọn sai source hoặc quyền bị chặn. Cần đọc trạng thái BlueZ, graph audio và cấu hình ứng dụng cùng lúc.

Không kết luận phần micro vật lý hỏng chỉ vì nó không xuất hiện trong danh sách ALSA hoặc đang không có source phù hợp ở profile hiện tại.

### 11.4. Chỉ lỗi sau suspend/resume

Chụp trước/sau nếu có thể thực hiện trong phạm vi máy học tập. Giữ thời điểm, thiết bị, route/profile và log. Không thay gói ngay sau một lần resume thất bại rồi mất khả năng tái hiện điều kiện cũ.

Nếu triệu chứng ảnh hưởng dữ liệu, mạng hoặc khả năng điều khiển, dừng phép thử lặp và chuyển sang kế hoạch bảo trì. Bài học không yêu cầu suspend nhiều lần để có một log đẹp.

## 12. Thực hành — khoanh vùng một triệu chứng mà chưa sửa hệ thống

### 12.1. Chọn phạm vi

Chọn **một** trong bốn nhánh:

1. GPU hoặc màn hình.
2. Âm thanh phát/thu.
3. Bluetooth.
4. Một ngoại vi cụ thể.

Không cần chạy mọi lệnh của bài. Chọn câu hỏi và dữ liệu liên quan. Nếu máy không có triệu chứng, mô tả chức năng hiện đang hoạt động và xác định các bằng chứng đã có, chưa có.

Phần bắt buộc:

- không cài hoặc gỡ gói;
- không sửa boot parameters/config;
- không nạp/gỡ driver;
- không reset stack hoặc xóa state;
- không ghép đôi, xóa pairing hoặc quét Bluetooth mới;
- không ghi âm, chụp camera hay đọc nội dung riêng;
- không rút/cắm thiết bị đang phục vụ công việc.

Các phép thử chức năng có tác động được giữ ở nhánh tùy chọn với phạm vi rõ ràng.

### 12.2. Bước A1 — viết mô tả và giả thuyết

Viết triệu chứng theo mẫu phần 2. Tạo tối đa ba giả thuyết ban đầu và ghi bằng chứng có thể phân biệt:

~~~text
Giả thuyết 1:
Bằng chứng đọc sẽ hỗ trợ hoặc làm yếu nó:

Giả thuyết 2:
Bằng chứng đọc sẽ hỗ trợ hoặc làm yếu nó:

Giả thuyết 3:
Bằng chứng đọc sẽ hỗ trợ hoặc làm yếu nó:
~~~

Ví dụ với mất âm thanh HDMI:

| Giả thuyết | Bằng chứng đọc |
|---|---|
| Phiên đang chọn loa trong | Sink/route và stream hiện tại |
| Chưa có đường audio HDMI phù hợp | Thiết bị ALSA, sink/profile và log |
| Màn hình hoặc ứng dụng đang mute/chọn khác | Trạng thái thiết bị đích và ứng dụng |

Không đánh dấu một giả thuyết là nguyên nhân chỉ vì nó dễ sửa.

### 12.3. Bước A2 — xác định đúng môi trường

Ghi OS, kernel, máy thật/VM, local/remote và người dùng gặp lỗi. Với nhánh âm thanh hoặc rendering, ghi công cụ được chạy từ đúng phiên hay không.

Nếu đang SSH vào máy desktop, có thể hoàn thành dữ liệu hệ thống và ghi rằng chưa quan sát phiên local. Không dùng `sudo` để ép công cụ user-session truy cập một server khác rồi so sánh như cùng môi trường.

### 12.4. Bước A3 — đọc nhận diện và driver

Dùng PCI/USB phù hợp, chọn đúng địa chỉ hoặc interface. Không chép danh sách tất cả thiết bị nếu chỉ cần một đối tượng.

Ghi riêng:

~~~text
Có bằng chứng thiết bị hiện diện:
Driver đang gắn:
Module ứng viên:
Thông tin firmware/khởi tạo:
Nguồn dữ liệu và thời điểm:
~~~

Nếu không thấy đối tượng, quay lại ngữ cảnh host/guest, kết nối và phạm vi truy cập trước khi đi tìm gói driver.

### 12.5. Bước A4 — đọc stack tương ứng

| Nhánh | Truy vấn gợi ý |
|---|---|
| GPU | Driver PCI, node DRM, connector, renderer đúng phiên nếu có |
| Âm thanh | ALSA, dịch vụ user hiện tại, wpctl/pactl đọc graph và mute |
| Bluetooth | rfkill, dịch vụ hệ thống, controller và info remote đã biết |
| Ngoại vi | Bus/interface, node/capability và quyền của ứng dụng |

Một lệnh bị thiếu, không có quyền hoặc không kết nối được là dữ kiện riêng. Ghi giới hạn và tiếp tục dữ liệu không phụ thuộc nếu có ích.

### 12.6. Bước A5 — nối log đúng thời điểm

Chọn cửa sổ thời gian theo triệu chứng đã có. Ghi dòng liên quan cùng ngữ cảnh kết quả, không chỉ copy mọi dòng chứa “error”.

Nếu không tái hiện trong bài, ghi “chưa tái hiện”; không cần gây gián đoạn để có log mới. Log cũ vẫn dùng được nếu biết thời điểm và phạm vi, nhưng giới hạn kết luận phải rõ.

### 12.7. Bước A6 — kết luận ba cột

| Đã xác nhận | Giả thuyết còn lại | Chưa kiểm tra |
|---|---|---|
| Sự thật từ dữ liệu cụ thể | Giải thích chưa đủ bằng chứng | Bước cần điều kiện hoặc quyền khác |

Ví dụ:

> Đã xác nhận card âm thanh được ALSA liệt kê và PipeWire của user đang chạy. Sink mặc định hiện là HDMI trong khi người dùng muốn loa laptop. Chưa kiểm tra stream của ứng dụng đang phát và chưa thử thay route. Chưa có bằng chứng cần cài lại driver.

Không cần tuyên bố “nguyên nhân chắc chắn” nếu mới biết một cấu hình có thể liên quan.

### 12.8. Bước A7 — đề xuất đúng một bước tiếp theo

Đề xuất cần có:

~~~text
Câu hỏi sẽ trả lời:
Hành động/nguồn dữ liệu:
Phạm vi đối tượng:
Điều kiện để thực hiện:
Kết quả nào ủng hộ giả thuyết:
Kết quả nào khiến đổi hướng:
Nếu có thay đổi, cách quay lại:
~~~

Bài kết thúc khi đề xuất đủ cụ thể để người quản lý máy đánh giá. Không biến phần đề xuất thành một script tổng hợp tự cài gói, khởi động lại và xóa cấu hình.

## 13. Phép so sánh chức năng tùy chọn

Một phép thử có ích giữ phần lớn điều kiện giống nhau và thay một yếu tố:

| Cặp so sánh | Có thể giúp thu hẹp | Giới hạn |
|---|---|---|
| Hai ứng dụng, cùng nguồn micro | Lỗi riêng ứng dụng/quyền | Phải thực sự dùng cùng nguồn |
| Loa trong và HDMI, cùng nội dung | Đường output/route | Khác phần cứng đích |
| Cùng ngoại vi trực tiếp và qua hub | Đường hub/cáp/nguồn | Không tự chỉ ra thành phần nào trong hub |
| Trước và sau resume | Chuyển trạng thái nguồn | Cần log và trạng thái cùng phiên |
| Local và remote | Đường phiên/render/audio | Không coi hai phiên tương đương |
| Kernel đã biết tốt và bản mới trong kế hoạch bảo trì | Liên quan thay đổi kernel | Vẫn khác module, firmware hoặc cấu hình có thể cần ghi |

Chỉ thực hiện những ca nằm trong quyền quản lý và không ảnh hưởng hoạt động khác. Không cần chạy tất cả.

Đặt tiêu chí dừng: nếu phép thử làm mất khả năng điều khiển, ảnh hưởng dữ liệu hoặc gây lỗi tăng dần, dừng và giữ bằng chứng. Không tiếp tục đổi nhiều thứ để lấy một kết quả thành công duy nhất.

## 14. Khi nào chuyển từ khảo sát sang sửa?

Chỉ chuyển khi đã xác định một thay đổi cụ thể có căn cứ, chẳng hạn:

- chọn lại đúng nguồn/đích hoặc profile đã có;
- xử lý quyền của một ứng dụng;
- bổ sung đúng gói theo nguồn được hỗ trợ;
- xử lý lỗi xây module cho kernel hiện tại;
- áp dụng bản sửa được xác định cho một lỗi đã khoanh vùng.

Trước thay đổi, ghi trạng thái và cách quay lại. Sau thay đổi, lặp đúng bài kiểm tra từng gây triệu chứng và đọc trạng thái/log tương ứng.

Không gọi một thay đổi là khắc phục nếu nó chỉ làm lỗi im tạm thời. Ví dụ, restart dịch vụ có thể giúp hoạt động trở lại nhưng chưa giải thích nguyên nhân. Ghi “phục hồi tạm thời sau restart” nếu đó là bằng chứng thực.

### 14.1. Các cách sửa rộng cần tránh như bước đầu

| Hành động | Vì sao chưa phù hợp khi thiếu chẩn đoán |
|---|---|
| Cài driver từ script ngoài | Có thể thay bộ gói và tạo thêm biến số |
| Tắt Secure Boot | Không trả lời nguyên nhân firmware/profile/route |
| Xóa toàn bộ cấu hình audio | Làm mất state hữu ích và có thể ảnh hưởng thiết lập khác |
| Xóa mọi pairing Bluetooth | Mất quan hệ đang dùng, chưa giải thích lỗi controller/profile |
| chmod rộng cây thiết bị | Mở truy cập quá phạm vi và che vấn đề chính sách |
| Restart display manager | Có thể kết thúc phiên và làm mất công việc |
| Reset mọi USB hoặc trigger toàn bộ udev | Ảnh hưởng nhiều thiết bị không liên quan |
| Flash firmware ngay | Là thay đổi bền vững riêng, cần xác định đúng mục tiêu |

Những công cụ đó có thể có vai trò trong công việc quản trị được lập kế hoạch. Bài học yêu cầu bằng chứng và phạm vi trước khi dùng.

### 14.2. Hồ sơ để trao đổi hỗ trợ

Chọn thông tin giúp người khác tái hiện:

- mô tả triệu chứng và phạm vi;
- Ubuntu, kernel, phần cứng nhận diện bằng mã;
- local/remote/VM và phiên người dùng;
- driver, firmware hoặc phiên bản stack liên quan;
- bước tái hiện, mốc thời gian và log ngắn có ngữ cảnh;
- kết quả so sánh;
- thay đổi đã thực hiện;
- dữ liệu chưa có quyền hoặc chưa kiểm tra.

Không gửi dump toàn bộ chứa địa chỉ, tên thiết bị riêng, lịch sử ứng dụng hoặc dữ liệu thu âm/hình ảnh khi không cần. Không che mất trường quan trọng cho việc nối thiết bị trong bản ghi nội bộ; khi chia sẻ ra ngoài, thay bằng nhãn nhất quán nếu cần bảo vệ thông tin.

## 15. Bài tập tình huống

Các ca độc lập, không cộng dồn thành một máy. Các tên và kết quả được giản lược để học cách suy luận.

### Bài 1 — SSH và renderer

Bạn SSH vào một laptop, chạy công cụ GLX và nhận lỗi không mở được display. Desktop local vẫn đang hiện.

1. Đã có bằng chứng GPU hỏng chưa?
2. Cần xác minh ngữ cảnh nào?
3. Bước đọc tiếp phù hợp là gì?

### Bài 2 — llvmpipe trên remote

Một phiên remote báo renderer llvmpipe. Người dùng kết luận GPU thật đã hỏng và muốn thay driver ngay.

1. llvmpipe cho biết điều gì về đường đang được truy vấn?
2. Vì sao chưa kết luận phần cứng?
3. Phải so sánh gì trước khi thay đổi?

### Bài 3 — hai GPU

Laptop có hai GPU trong PCI. Một công cụ quản lý liệt kê GPU rời, còn ứng dụng báo renderer của GPU tích hợp.

1. Có phải hai công cụ mâu thuẫn không?
2. Cần tách các vai trò nào?
3. Một lệnh liệt kê GPU có chứng minh ứng dụng đang render trên nó không?

### Bài 4 — có hình HDMI, không tiếng

Màn hình ngoài hiển thị tốt. Âm thanh vẫn ra loa trong. PipeWire có sink HDMI nhưng stream ứng dụng đang nối tới loa trong.

1. Những lớp nào đã có bằng chứng?
2. Có cơ sở cài lại driver GPU chưa?
3. Bước tiếp theo nên tập trung vào đâu?

### Bài 5 — ALSA thấy card

`aplay -l` thấy sound card. `wpctl` của một phiên SSH không kết nối được PipeWire. Người học nói “âm thanh kernel tốt, PipeWire chắc chắn chết”.

1. Khẳng định nào vượt bằng chứng?
2. Cần truy vấn đúng phạm vi nào?
3. Card ALSA có chứng minh âm thanh tới đúng loa không?

### Bài 6 — nguồn monitor

Ứng dụng thu được âm thanh đang phát trên máy nhưng không thu giọng. Nguồn được chọn là monitor của một sink.

1. Có thể giải thích triệu chứng mà chưa kết luận micro hỏng không?
2. Cần quan sát gì ở source và ứng dụng?
3. Có cần ghi âm dài để xác minh danh sách nguồn không?

### Bài 7 — paired nhưng không connected

Tai nghe hiện paired/trusted, connected là no.

1. Hai trạng thái đầu đã chứng minh điều gì?
2. Có đủ bằng chứng tai nghe đang truyền audio không?
3. Vì sao không xóa pairing như bước đầu?

### Bài 8 — connected nhưng không có node audio

BlueZ báo tai nghe connected. Trong graph âm thanh của user active không có node tương ứng. Driver controller không có lỗi mới.

1. Nên điều tra lớp nào tiếp?
2. Có cơ sở thay driver USB hoặc flash firmware ngay không?
3. Dữ liệu phiên nào cần giữ?

### Bài 9 — chất lượng đổi khi dùng micro

Tai nghe phát nhạc tốt. Khi cuộc gọi mở micro, profile thay đổi và chất lượng nghe khác.

1. Đây có luôn là hỏng firmware không?
2. Cần ghi những trạng thái trước/sau nào?
3. Vì sao không áp một tên profile tuyệt đối cho mọi tai nghe/stack?

### Bài 10 — hard block

rfkill báo Bluetooth hard blocked, soft blocked là no.

1. Có thể chỉ dùng phần mềm bỏ soft block để bảo đảm thiết bị sẵn sàng không?
2. Cần kiểm tra yếu tố nào?
3. Có nên chạy unblock all để chữa cả hệ thống không?

### Bài 11 — camera có nhiều node

Camera tạo hai node video. Ứng dụng chọn node không có capability capture phù hợp. Một node khác có capability cần dùng.

1. Số video0 có đủ định danh chức năng không?
2. Có thể kết luận thiếu driver camera chưa?
3. Cần nối dữ liệu gì?

### Bài 12 — dock có USB nhưng mất màn hình

Chuột qua dock hoạt động, màn hình ngoài không được nhận. Người học nói cổng USB-C tốt nên GPU chắc chắn lỗi.

1. Kết luận đó thiếu lớp nào?
2. USB data hoạt động đã chứng minh đường video chưa?
3. Nêu một phép so sánh có kiểm soát nếu được phép.

### Bài 13 — một dòng firmware lỗi

Log có một yêu cầu firmware không tìm thấy, sau đó tải một phiên bản khác và khởi tạo thành công. Triệu chứng hiện tại chỉ xảy ra trong một ứng dụng.

1. Có thể kết luận từ dòng đầu không?
2. Cần đọc kết quả và phạm vi nào?
3. Bước sửa rộng nào chưa có cơ sở?

### Bài 14 — thiết bị host không có trong VM

Máy chủ có Bluetooth và camera. Guest không thấy chúng, chỉ thấy card đồ họa và sound card ảo.

1. Guest đang điều tra phần cứng nào?
2. Cài driver thiết bị host có tự trình bày thiết bị cho guest không?
3. Báo cáo giới hạn thế nào?

### Bài 15 — reset làm hết triệu chứng

Sau restart dịch vụ âm thanh, loa hoạt động lại. Chưa có log hoặc trạng thái trước restart.

1. Có thể ghi đã xác định nguyên nhân chưa?
2. Kết quả nào đã quan sát được?
3. Lần tái hiện sau cần giữ dữ liệu gì trước khi can thiệp?

## 16. Hướng dẫn trả lời

### Bài 1

Chưa có bằng chứng GPU hỏng. Công cụ có thể không truy cập được display của phiên local từ SSH.

Xác định người dùng, phiên, biến môi trường và nơi chạy công cụ. Đọc nhận diện/driver hệ thống và, khi phù hợp, chạy truy vấn rendering trong đúng phiên local. Không đặt biến display tùy ý để giả định đã vào đúng phiên.

### Bài 2

Đường đồ họa mà công cụ truy vấn đang dùng renderer phần mềm. Remote có thể có đường khác desktop local.

So sánh đúng phiên local, API và ứng dụng trước khi đổi driver. Tên renderer chưa chỉ ra nguyên nhân vì sao nó được chọn.

### Bài 3

Không nhất thiết mâu thuẫn. Máy có thể có nhiều GPU với vai trò render, scanout/cổng và quản lý khác nhau.

Cần biết công cụ đang hỏi GPU nào và ứng dụng thực dùng backend/GPU nào. Liệt kê một GPU không chứng minh workload chạy trên nó.

### Bài 4

Có bằng chứng đường video hoạt động và sink HDMI tồn tại, nhưng stream đang tới loa trong. Chưa có cơ sở cài lại driver GPU.

Tập trung vào lựa chọn output/route/stream theo nhu cầu, ghi trạng thái trước rồi thay đổi có kiểm chứng trong công việc được cho phép.

### Bài 5

Card có trong ALSA mới là bằng chứng về danh sách thiết bị ở lớp đó. Lỗi kết nối PipeWire từ SSH không chứng minh server của desktop user đã dừng.

Truy vấn đúng user-session gặp lỗi và đối chiếu dịch vụ/graph. Card hiện diện chưa chứng minh route, mute, loa đích hoặc chức năng phát.

### Bài 6

Monitor giải thích việc thu playback thay vì micro. Cần đọc source vật lý/logical đúng, nguồn ứng dụng chọn và quyền dùng micro.

Không cần thu dài để xác minh tên nguồn. Chỉ thử capture khi có mục tiêu, phạm vi, thời lượng và sự đồng ý phù hợp.

### Bài 7

Paired/trusted cho biết thông tin quan hệ/chính sách được lưu. Chúng không thay thế trạng thái kết nối hoặc profile audio.

Xóa pairing làm thay đổi bằng chứng và có thể gây mất quan hệ đang dùng. Trước hết xác định thiết bị đang bật, controller và lỗi kết nối theo dữ liệu.

### Bài 8

Đi tiếp ở tích hợp BlueZ–audio, chính sách/session active và profile/node của đúng user. Giữ log user và hệ thống cùng mốc thời gian.

Chưa có bằng chứng phải flash hoặc đổi driver. Controller hoạt động không bảo đảm media node, nhưng cũng không phải lý do loại bỏ mọi khả năng phần cứng chỉ từ một lần đọc.

### Bài 9

Không luôn là firmware lỗi. Profile đàm thoại và media có khả năng, hướng âm thanh và chính sách khác nhau.

Ghi profile, source/sink, ứng dụng dùng micro và kết quả thực. Khả năng Bluetooth Classic/LE Audio, codec và stack khác nhau nên phải dựa vào cấu hình thực tế.

### Bài 10

Không bảo đảm. Hard block cần xem công tắc/phím phần cứng, chế độ máy và chính sách liên quan.

Không thay toàn bộ radio bằng unblock all chỉ để thử. Trước khi thay một trạng thái cần biết đúng thiết bị và quyền quản lý.

### Bài 11

Số node không đủ mô tả capability. Có nhiều node không có nghĩa thiếu driver.

Nối node với thiết bị, capability, nguồn ứng dụng chọn và quyền. Chọn đúng chức năng trong phép thử được phép, không dùng số 0 như tiêu chuẩn.

### Bài 12

Thiếu hiểu biết về đường video, cáp/adapter, dock, connector và khả năng cấu hình. USB data không xác nhận mọi đường chức năng khác.

Có thể so sánh cùng màn hình/cáp với kết nối trực tiếp được hỗ trợ hoặc đổi đúng một cáp đã biết tốt. Ghi điều kiện và kết quả, không đổi nhiều yếu tố.

### Bài 13

Không kết luận từ dòng đầu khi có fallback thành công. Đọc toàn chuỗi và kiểm tra triệu chứng của ứng dụng đúng thời điểm.

Chưa có cơ sở tải blob tùy ý, cài lại mọi driver hoặc giảm chính sách bảo vệ. Khả năng lỗi riêng ứng dụng cần được kiểm tra.

### Bài 14

Guest thấy tập thiết bị được hypervisor trình bày. Không tự suy ra có quyền trực tiếp với Bluetooth/camera thật.

Cài driver không tự cấu hình passthrough. Báo “guest chưa thấy thiết bị host; chưa đánh giá driver cho thiết bị vật lý đó trong guest” và tiếp tục với đối tượng ảo đang có nếu phù hợp.

### Bài 15

Chưa xác định nguyên nhân. Đã quan sát phục hồi sau restart, có thể là giải pháp tạm thời.

Lần sau giữ mốc tái hiện, graph, route/profile, mute, trạng thái dịch vụ và log trước can thiệp. Không cần lặp restart chỉ để chứng minh một kết quả từng xảy ra.

## 17. Phiếu báo cáo ngắn

~~~text
Triệu chứng:
- Thiết bị/chức năng:
- Bước tái hiện:
- Mong muốn và thực tế:
- Thời điểm/tần suất:
- Phạm vi ứng dụng/người dùng:

Môi trường:
- Ubuntu/kernel:
- Máy thật/VM/container:
- Local/remote/SSH:
- Phiên/user được truy vấn:
- Công cụ thiếu hoặc giới hạn quyền:

Bằng chứng:
- Mã/địa chỉ thiết bị:
- Driver đang gắn:
- Firmware/khởi tạo:
- Stack/dịch vụ:
- Renderer hoặc graph/profile/route liên quan:
- Trạng thái quyền, mute, nguồn/đích:
- Log cùng thời điểm:
- Kết quả so sánh chức năng:

Đánh giá:
- Đã xác nhận:
- Giả thuyết:
- Chưa kiểm tra:
- Bước tiếp theo có phạm vi:
- Thay đổi đã thực hiện và cách quay lại:
~~~

Một báo cáo có thể kết thúc ở “chưa kiểm tra được đúng phiên local” hoặc “chưa có thiết bị được trình bày cho VM”. Đừng lấp chỗ trống bằng suy đoán.

Khi kết thúc, bạn cần giải thích được công cụ nào trả lời câu hỏi nào và phần kết luận dừng ở đâu. Chính sự liên kết giữa triệu chứng, thiết bị, phiên, thời điểm và kết quả giúp một công việc sửa sau đó có phạm vi rõ ràng.
