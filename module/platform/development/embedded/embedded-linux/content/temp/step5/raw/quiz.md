Câu 1: Sau khi reset, Boot ROM cần tìm thành phần nào trên thiết bị khởi động đã chọn?
A. Ảnh bootloader giai đoạn đầu theo bố cục SoC
B. Ứng dụng đầu tiên do systemd cấu hình chạy
C. Cây thư mục gói phần mềm trong vùng dữ liệu
D. Kernel module được cài trong phân vùng rootfs
Đáp án đúng: A

Câu 2: Bo mạch có DRAM chưa sẵn sàng ngay sau reset. SPL thường đảm nhiệm gì?
A. Đọc log từ ứng dụng user space lúc đăng nhập
B. Khởi tạo DRAM trước khi nạp bootloader đầy đủ
C. Tải gói cập nhật từ repository khi kernel chạy
D. Khởi tạo mọi service sau khi rootfs được mount
Đáp án đúng: B

Câu 3: Trong một chuỗi U-Boot thông dụng, bước ngay trước khi kernel chạy là gì?
A. Gọi trình quản lý gói để cài mọi kernel driver
B. Mount phân vùng dữ liệu vào cây thư mục /home
C. Nạp kernel và DTB vào RAM rồi chuyển quyền chạy
D. Chạy systemd để dựng các service trong rootfs
Đáp án đúng: C

Câu 4: Kernel log không xuất hiện trên UART dù bootloader vẫn in được. Cần kiểm tra gì?
A. Cấu hình timezone trong ứng dụng giao diện
B. Đường dẫn package feed của hệ thống cập nhật
C. Tham số console và thiết lập UART của kernel
D. Phiên bản thư viện đồ họa trong user space
Đáp án đúng: C

Câu 5: Kernel báo không mount được rootfs trên eMMC. Mục nào cần xác minh trước?
A. root= và driver lưu trữ hay filesystem cần thiết
B. Địa chỉ máy chủ cập nhật gói của bản build
C. Tên user đăng nhập ở service khởi tạo mạng
D. Cổng TCP mà ứng dụng điều khiển đang mở
Đáp án đúng: A

Câu 6: Kernel đã mount rootfs nhưng báo không chạy được init. Nên kiểm tra gì?
A. Bố cục phân vùng chứa bản sao dự phòng OTA
B. Giá trị số hiệu phiên bản của ảnh bootloader
C. Đường dẫn init, quyền chạy và ABI của binary
D. Tốc độ truyền dữ liệu trên các giao diện SPI
Đáp án đúng: C

Câu 7: Tại sao initramfs được dùng khi rootfs chính nằm trên thiết bị khó truy cập lúc đầu?
A. Chứa toàn bộ dịch vụ đồ họa chạy sau đăng nhập
B. Bỏ qua hoàn toàn quá trình khởi động kernel Linux
C. Thay thế mọi phân vùng rootfs trong toàn bộ vòng đời
D. Chuẩn bị driver và thao tác trước khi mount root thật
Đáp án đúng: D

Câu 8: Trong máy ARM dùng FDT, U-Boot thường chuyển gì cho kernel cùng ảnh khởi động?
A. Bảng các file đang mở của tiến trình khởi tạo
B. Danh sách tất cả thư viện sẽ nạp bằng linker
C. Địa chỉ RAM chứa blob device tree cho kernel
D. Danh sách PID của các chương trình đang chạy
Đáp án đúng: C

Câu 9: Giá trị bootargs trên thiết bị khác cấu hình đã build và kernel boot nhầm phân vùng. Nên kiểm tra gì?
A. Thứ tự file mà ứng dụng ghi vào bộ nhớ đệm
B. Biến U-Boot và lệnh tạo tham số bootargs
C. Danh sách các dịch vụ tương thích với glibc
D. Quy tắc đặt tên các user trong /etc/passwd
Đáp án đúng: B

Câu 10: Muốn hạn chế kernel giả mạo được nạp từ U-Boot, kiểm soát nào phù hợp?
A. Xác minh chữ ký ảnh trước khi chuyển quyền chạy
B. Tính checksum khi ứng dụng đã chạy xong hoàn toàn
C. Chỉ đổi tên tệp boot mỗi lần sản xuất bo mạch
D. Chỉ ẩn file kernel khỏi trình quản lý gói hệ thống
Đáp án đúng: A

Câu 11: Bo mạch khởi động từ eMMC nhưng ảnh bootloader bị ghi vào vùng không được ROM đọc. Cần so gì?
A. Cách ánh xạ hostname sang địa chỉ IP trong mạng
B. Thứ tự khởi chạy các ứng dụng của systemd
C. Bố cục vùng boot với yêu cầu nạp ảnh của SoC
D. Kích thước thư mục log khi hệ thống chạy đủ ngày
Đáp án đúng: C

Câu 12: Muốn xem log kernel trước khi driver console thông thường sẵn sàng, dùng gì khi được hỗ trợ?
A. Tham số ip= để cấp phát mọi bộ đệm kernel
B. Tham số quiet để buộc kernel in nhiều log hơn
C. Tham số earlycon và UART khởi tạo sớm phù hợp
D. Tham số init= để vô hiệu toàn bộ bộ nạp kernel
Đáp án đúng: C

Câu 13: Bộ nạp thông báo đã khởi chạy kernel nhưng màn hình im lặng. Cách khoanh vùng nào đúng?
A. Đổi phiên bản widget đồ họa trong image
B. Đổi cổng mạng của ứng dụng phục vụ người dùng
C. Gỡ kernel module âm thanh khỏi gói rootfs
D. Kiểm tra early log, console và mốc dừng boot
Đáp án đúng: D

Câu 14: Muốn xác định phần thời gian boot nằm ở bootloader hay user space, cần đo ra sao?
A. Chỉ đo thời gian từ đăng nhập đến mở ứng dụng
B. Chỉ đếm tổng số file cấu hình trong rootfs
C. Chỉ lấy thời điểm kết thúc tác vụ tạo image
D. Đo timestamp chuyển giữa các giai đoạn boot
Đáp án đúng: D

Câu 15: Khi U-Boot có nhiều boot target, thiết bị chạy sai nguồn lưu trữ. Nên kiểm tra gì?
A. Giá trị độ phân giải màn hình lúc khởi động
B. Danh sách ứng dụng cài sẵn trong vùng /usr/bin
C. Thứ tự boot target và quy tắc fallback
D. Tên network interface do systemd tạo ra
Đáp án đúng: C

Câu 16: Driver eMMC cần thiết để mount rootfs nhưng chỉ được build thành module lưu trên rootfs đó. Cách sửa phù hợp?
A. Build driver vào kernel hoặc cung cấp trong initramfs
B. Thay quyền truy cập thư mục /home khi tạo image
C. Chỉ đặt thêm service systemd chạy trước mount root
D. Tăng số tiến trình user space trong ảnh hệ thống
Đáp án đúng: A

Câu 17: Thiết bị reset giữa boot và thông tin reset reason cho thấy watchdog. Bước phân tích nào hữu ích?
A. Đối chiếu reset reason và log theo mốc boot
B. Chỉ xóa bộ nhớ đệm trình quản lý gói sau reset
C. Chỉ thay icon ứng dụng trên màn hình khởi động
D. Chỉ đổi hostname để mỗi lần boot có tên khác
Đáp án đúng: A

Câu 18: Trong cấu trúc chuỗi boot, thành phần nào thường khởi chạy PID 1 sau khi mount rootfs?
A. SPL kích hoạt service systemd bằng lệnh khởi tạo
B. Kernel thực thi chương trình init được cấu hình
C. Boot ROM trực tiếp chạy shell trên phân vùng rootfs
D. Device tree tự tạo tiến trình đầu tiên của user space
Đáp án đúng: B

Câu 19: Trong device tree, thuộc tính compatible thường dùng để làm gì?
A. Xác định quyền sudo của người truy cập phần cứng
B. Ghép node phần cứng với driver có bảng match tương ứng
C. Chỉ định tập tin ứng dụng dùng thiết bị trong rootfs
D. Quy định kích thước tối đa của file module kernel
Đáp án đúng: B

Câu 20: Node UART khai báo reg với các ô địa chỉ và kích thước. Số ô phụ thuộc đâu?
A. Tổng số cổng serial có trong ảnh hệ thống hiện hành
B. Số luồng xử lý trên bộ xử lý chính của bo mạch
C. #address-cells và #size-cells của bus cha chứa node
D. Số phần tử của bảng môi trường bootloader đang lưu
Đáp án đúng: C

Câu 21: Thuộc tính interrupts trong device tree cần được diễn giải theo ngữ cảnh nào?
A. Thông số tốc độ baud của UART trên console boot
B. Danh sách ứng dụng user space có thể mở thiết bị
C. Đường dẫn thư viện dùng nạp module vào tiến trình
D. Node điều khiển ngắt được chỉ bởi interrupt-parent
Đáp án đúng: D

Câu 22: Trong device tree, phandle được dùng chủ yếu để làm gì?
A. Tham chiếu các node cấp tài nguyên cho thiết bị
B. Đặt mật khẩu đăng nhập cho dịch vụ serial console
C. Gán số phiên bản ABI cho từng ứng dụng được build
D. Tạo ký hiệu nhận dạng từng gói phần mềm trong image
Đáp án đúng: A

Câu 23: Một chân SoC bị cấu hình GPIO thay vì chức năng SPI. Cần sửa nhóm cấu hình nào?
A. Kernel command line chỉ định tên phân vùng root
B. Danh sách gói rootfs do hệ thống build cài vào
C. Quy tắc udev tạo nhóm người dùng ứng dụng
D. pinctrl và pinmux theo sơ đồ nối dây của bo
Đáp án đúng: D

Câu 24: Driver cần clock từ bộ điều khiển xung và không probe đúng. Trong DT cần xem gì?
A. Tên module trong danh sách kernel command line
B. Thuộc tính clocks tới clock provider đúng
C. Mục target của tiến trình khởi tạo systemd
D. Tên biến môi trường lưu chế độ mạng của U-Boot
Đáp án đúng: B

Câu 25: Thiết bị ngoại vi cần nguồn riêng do regulator cấp. Mô tả trong device tree cần gì?
A. Chỉ thêm package regulator vào bản rootfs dùng thử
B. Liên kết thuộc tính *-supply tới regulator phù hợp
C. Chỉ khai báo dung lượng bộ nhớ dành cho initramfs
D. Chỉ dùng thuộc tính label để tự bật nguồn thiết bị
Đáp án đúng: B

Câu 26: Một node device tree có status = "disabled". Hành vi Linux thông dụng là gì?
A. Tự bật node khi ứng dụng user space mở lần đầu
B. Vẫn buộc driver bind vì compatible đã được khai báo
C. Luôn ghi log lỗi fatal rồi không khởi động kernel
D. Không tạo platform device từ node đang bị tắt
Đáp án đúng: D

Câu 27: Khi cần bật một phần cứng chỉ có trên biến thể board B, cách quản lý DT phù hợp?
A. Dùng cùng DTB và ép ứng dụng tự nhận chân SoC
B. Thay kernel image theo giờ chạy của từng board
C. DTB riêng của board B hoặc overlay tương ứng
D. Sửa tay file DTB trên phân vùng rootfs sau boot
Đáp án đúng: C

Câu 28: Lệnh dtc thường phục vụ bước nào trong chuỗi build device tree?
A. Biên dịch mã C của toàn bộ kernel thành ELF ứng dụng
B. Chạy kiểm thử tự động cho các service systemd
C. Biên dịch nguồn DTS thành blob DTB cho kernel
D. Đóng gói thư viện libc vào rootfs theo kiến trúc
Đáp án đúng: C

Câu 29: Trong cây nguồn Linux, file .dtsi thường giúp gì?
A. Chứa danh sách các gói ứng dụng trong Buildroot
B. Tái sử dụng mô tả phần cứng giữa các file DTS
C. Lưu cấu hình riêng của tiến trình khởi tạo PID 1
D. Tạo thư mục mount cho phân vùng dữ liệu ghi log
Đáp án đúng: B

Câu 30: Một bản DT overlay tham chiếu nhãn thiết bị có sẵn. Cần kiểm tra điều gì trước khi áp dụng?
A. Địa chỉ máy chủ NTP mà ứng dụng dự kiến truy cập
B. Tốc độ biên dịch của công cụ host khi tạo image
C. Tên người dùng root của thiết bị trong image cuối
D. Symbol của DTB gốc và thời điểm áp overlay
Đáp án đúng: D

Câu 31: Driver không bind dù module đã nạp. DTB trên thiết bị khác bản nguồn dự kiến. Cần làm gì?
A. Thay thứ tự service systemd để ép driver nạp sớm
B. Xóa mọi thông báo trong dmesg để thử lại driver
C. So compatible với DTB thực tế kernel đang dùng
D. Chuyển driver sang thư viện liên kết của ứng dụng
Đáp án đúng: C

Câu 32: Bản board revision 2 đổi chân reset của cảm biến. Thay đổi thuộc lớp tích hợp nào?
A. Cấu hình BSP và device tree riêng theo revision
B. Cấu hình DNS dùng chung cho tất cả hệ thống
C. Logic giao diện người dùng ở ứng dụng quản trị
D. Bảng tài khoản truy cập user space trên thiết bị
Đáp án đúng: A

Câu 33: Khi tích hợp Linux lên bo mạch mới, một BSP thường gồm thành phần nào?
A. Chỉ danh sách service chạy sau khi người dùng login
B. Bootloader, kernel, DT và cấu hình cho board
C. Chỉ nhật ký hệ thống xuất từ từng mẫu bo mạch
D. Chỉ bộ thư viện GUI cài vào phân vùng rootfs
Đáp án đúng: B

Câu 34: Tại sao mô tả phần cứng bằng DT không thay thế mã driver?
A. DT mô tả phần cứng, driver triển khai thao tác điều khiển
B. DT triển khai giao thức truyền thông thay cho driver
C. DT thay thế bộ scheduler của nhân Linux khi được nạp
D. DT tự tạo toàn bộ system call cho tiến trình ứng dụng
Đáp án đúng: A

Câu 35: Trong dự án Buildroot, menuconfig chủ yếu thay đổi thành phần nào?
A. Nội dung từng lần giao dịch do thiết bị gửi về
B. Bản scan phần cứng đo trực tiếp từ thiết bị thật
C. Cấu hình build toolchain, package và ảnh hệ thống
D. Trạng thái runtime của mọi tiến trình đã khởi chạy
Đáp án đúng: C

Câu 36: Trong Yocto, một recipe .bb chủ yếu mô tả gì?
A. Danh sách địa chỉ IP đã cấp phát cho các board
B. Mỗi lệnh shell người dùng đã chạy trên thiết bị
C. Nguồn, phụ thuộc và task build của recipe
D. Trạng thái mount của phân vùng sau khi đã boot
Đáp án đúng: C

Câu 37: Muốn điều chỉnh recipe Yocto từ layer riêng mà không sửa recipe upstream, dùng gì?
A. File /etc/passwd đặt trong thư mục ứng dụng
B. File .bbappend tương ứng recipe cần mở rộng
C. Tệp DTB đã biên dịch trong phân vùng boot
D. Biến bootargs của U-Boot khi nạp image hệ thống
Đáp án đúng: B

Câu 38: Trong cấu hình Yocto, biến MACHINE biểu thị điều gì?
A. Máy đích và các đặc điểm phần cứng gắn với BSP
B. Chế độ chạy dịch vụ sau khi người dùng đăng nhập
C. Danh sách người dùng được phép nạp kernel module
D. Giờ chuẩn hệ thống dùng đồng bộ log từ thiết bị
Đáp án đúng: A

Câu 39: Biến DISTRO trong Yocto thường dành cho mục đích nào?
A. Chính sách phân phối và lựa chọn tính năng phần mềm
B. Chỉ định từng thanh ghi của driver SPI trong DT
C. Chỉ định thứ tự chân GPIO trên từng board revision
D. Chọn kênh UART làm console khi Boot ROM bắt đầu
Đáp án đúng: A

Câu 40: Trong image recipe của Yocto, IMAGE_INSTALL dùng để làm gì?
A. Chọn file DTB được Boot ROM đọc trực tiếp từ flash
B. Chọn chân được điều khiển qua bộ pinmux của SoC
C. Chọn memory bank làm nơi nạp kernel lúc boot
D. Chọn package được đưa vào ảnh rootfs khi build
Đáp án đúng: D

Câu 41: Khi build lại Yocto mà nguồn và cấu hình không đổi, sstate cache có ích gì?
A. Tự tải cấu hình mạng mới vào thiết bị đang chạy
B. Tái dùng kết quả task hợp lệ từ các lần build
C. Tự thay đổi địa chỉ thiết bị phần cứng trong DT
D. Tự bỏ mọi bước kiểm tra chữ ký khi cập nhật OTA
Đáp án đúng: B

Câu 42: Trong recipe Yocto, do_install thường đảm nhiệm việc gì?
A. Chép đầu ra vào thư mục staging dùng đóng gói package
B. Ghi image trực tiếp lên phân vùng eMMC thiết bị đích
C. Khởi động systemd để kích hoạt service trên board
D. Biên dịch toàn bộ kernel Linux từ source với GCC host
Đáp án đúng: A

Câu 43: Một app được build trên PC x86 nhưng chạy trên ARM báo Exec format error. Kiểm tra gì?
A. Nội dung file /etc/hostname sau khi cập nhật image
B. Giá trị baud rate của console UART khi nạp kernel
C. Dữ liệu cảm biến trên bus I2C trong lần đọc trước
D. Định dạng ELF và kiến trúc target của file thực thi
Đáp án đúng: D

Câu 44: Một chương trình cross-compile lỡ liên kết thư viện /usr/lib của host. Nên dùng cơ chế nào?
A. Bootloader U-Boot làm nơi lưu các header chuẩn C
B. Thư mục /home của host thay cho rootfs build ra
C. Bộ file DTB của target để thay thư viện runtime
D. Sysroot của target cho header và thư viện liên kết
Đáp án đúng: D

Câu 45: Ứng dụng được liên kết cho glibc nhưng rootfs chỉ có musl. Lỗi nào cần nghi ngờ?
A. Không tương thích tốc độ ghi của phân vùng log
B. Không tương thích dynamic loader và libc trên target
C. Không tương thích bộ điều khiển ngắt của UART console
D. Không tương thích schema node cảm biến trong DTB
Đáp án đúng: B

Câu 46: Bản Buildroot dùng defconfig nhưng dự án muốn tái lập kết quả qua thời gian. Còn cần quản lý gì?
A. Nhiệt độ SoC được ghi vào log lúc hệ thống chạy
B. Phiên bản source, toolchain và cấu hình phụ thuộc
C. Số lượng file tạm tạo sau mỗi lần build gần nhất
D. Chỉ số PID của service ở lần boot trước trên board
Đáp án đúng: B

Câu 47: Rootfs SquashFS hữu ích khi yêu cầu ảnh nhỏ và bất biến nhờ thuộc tính nào?
A. Tự sửa lỗi mọi dữ liệu sau khi mất điện đột ngột
B. Thay kernel module động trong bộ nhớ lúc chạy
C. Ghi ngẫu nhiên vào từng sector không cần mount
D. Nén dữ liệu và mount dưới dạng chỉ đọc
Đáp án đúng: D

Câu 48: Thiết bị có rootfs chỉ đọc nhưng ứng dụng cần ghi cấu hình. Thiết kế nào phù hợp?
A. Dùng lớp ghi OverlayFS hoặc vùng dữ liệu riêng
B. Thêm module thiết bị SPI để cho phép ghi rootfs
C. Cài lại toàn bộ kernel mỗi lần thay một file config
D. Chuyển file cấu hình thành kernel bootargs duy nhất
Đáp án đúng: A

Câu 49: Tại sao BusyBox hay được dùng trong rootfs Linux nhúng tối giản?
A. Tự xây mọi phần mềm đồ họa bằng hardware ROM
B. Thay thế bootloader bằng lệnh shell khi reset bo
C. Thay thế Linux kernel bằng trình điều khiển user space
D. Cung cấp nhiều tiện ích qua một bộ binary gọn
Đáp án đúng: D

Câu 50: Một ứng dụng chạy trên bản image phát triển nhưng lỗi thiếu .so trên image sản xuất. Cần kiểm tra gì?
A. Dữ liệu thanh ghi I2C sau lần quét thiết bị gần nhất
B. Các thư viện runtime và cơ chế đóng gói phụ thuộc
C. Nội dung giá trị bootcmd của Boot ROM trong SoC
D. Thứ tự pin GPIO theo schematic của bo sản xuất
Đáp án đúng: B

Câu 51: Trong Kconfig Linux, CONFIG_DRIVER=y có ý nghĩa gì?
A. Driver chỉ nạp sau khi user chạy modprobe
B. Driver chỉ tồn tại ở file device tree trên flash
C. Driver được chạy bằng systemd trong user space
D. Driver được liên kết trực tiếp vào ảnh kernel
Đáp án đúng: D

Câu 52: Trong Kconfig Linux, CONFIG_DRIVER=m có ý nghĩa gì?
A. Driver được build thành kernel module có thể nạp
B. Driver được tạo thành dịch vụ user space riêng
C. Driver được liên kết cố định trong boot ROM của SoC
D. Driver được lưu chỉ trong cấu hình DTB của kernel
Đáp án đúng: A

Câu 53: Kernel module build từ một phiên bản kernel khác không nạp được. Cần đối chiếu gì?
A. Thứ tự service khởi động trong systemd target
B. Tên hostname và DNS của board khi chạy mạng
C. Vermagic, cấu hình và ABI với kernel đang chạy
D. Cấu hình giao diện đồ họa trong file rootfs
Đáp án đúng: C

Câu 54: Sau khi chép kernel module vào /lib/modules, cần tạo thông tin phụ thuộc module bằng gì?
A. mkfs trên toàn bộ phân vùng dữ liệu ứng dụng
B. depmod trên cây module phù hợp kernel đang chạy
C. dtc trên các file thiết lập trong thư mục rootfs
D. udevadm trên danh sách package của Yocto
Đáp án đúng: B

Câu 55: Platform driver có of_match_table nhưng chưa chạy probe. Cần kiểm tra gì?
A. Phiên bản của gói shell công cụ trong image release
B. Đường truyền SSH từ máy build tới bo mạch đang chạy
C. Tên tiến trình GUI sử dụng bus ngoại vi trong rootfs
D. Node DT có compatible khớp và trạng thái khả dụng
Đáp án đúng: D

Câu 56: Ứng dụng muốn giao tiếp I2C qua node /dev/i2c-1. Thành phần kernel nào cần có?
A. Driver Wi-Fi cùng giao diện netdev đã được bật
B. Bộ nạp module đồ họa cùng giao diện DRM đã bật
C. Adapter I2C và interface i2c-dev đã được bật
D. Driver âm thanh và ALSA PCM đã được cấu hình
Đáp án đúng: C

Câu 57: Khi tạo giao diện SPI user space qua /dev/spidev*, điều kiện nào cần đúng?
A. Cần chỉ định root= của phân vùng chứa cấu hình
B. Kernel chỉ cần bật giao thức I2C ở mức adapter
C. Thiết bị SPI được khai báo và bind với spidev phù hợp
D. Cần vô hiệu bộ điều khiển pinmux trước khi truyền
Đáp án đúng: C

Câu 58: Sau khi thêm driver thiết bị, file thuộc tính hiện trong /sys/bus/... dùng cho mục đích nào?
A. Bộ nhớ flash trực tiếp dùng nạp bootloader trước reset
B. File cấu hình máy đích dùng chọn target trong Yocto
C. Ảnh filesystem chứa dữ liệu thư viện libc của ứng dụng
D. Giao diện sysfs trình bày thuộc tính thiết bị và driver
Đáp án đúng: D

Câu 59: Ứng dụng mở console serial nhưng board dùng /dev/ttyAMA0 thay vì /dev/ttyS0. Nên dựa vào gì?
A. Mọi tên cổng serial của các SoC phải giống nhau
B. Ánh xạ device node của UART driver trên board
C. Giá trị USER trong shell của máy host đang build
D. Tên tệp DTSi được chọn trong dự án Buildroot
Đáp án đúng: B

Câu 60: Driver làm DMA với buffer CPU cache, nguy cơ nào cần xử lý?
A. Nhất quán cache khi map và đồng bộ buffer DMA
B. Dữ liệu locale dùng format ngày của ứng dụng
C. Khác biệt tên thiết bị USB khi cắm lại vào bo
D. Trùng số PID giữa các service systemd liên tục
Đáp án đúng: A

Câu 61: Trong hard IRQ handler của Linux, thao tác nào cần tránh?
A. Ghi nhận ngắt đã đến theo cách không sleep
B. Đọc cờ trạng thái thanh ghi được map sẵn
C. Báo thức luồng xử lý tiếp phần việc trì hoãn
D. Chờ ngủ bằng mutex hay thao tác có thể sleep
Đáp án đúng: D

Câu 62: Driver cần xử lý ngắt với thao tác có thể ngủ. Cơ chế phù hợp là gì?
A. Tăng thời gian chờ bận trong hard IRQ handler
B. Hard IRQ handler giữ khóa và ngủ chờ thiết bị
C. Threaded IRQ để chuyển phần việc sang luồng xử lý
D. Tắt mọi ngắt trước khi gọi thao tác có thể ngủ
Đáp án đúng: C

Câu 63: Một driver kernel gây oops trên board nhưng app chỉ báo lỗi I/O. Nguồn chẩn đoán nào nên xem?
A. Kernel log và call trace quanh thời điểm oops
B. Chỉ output stdout của app không có quyền kernel
C. Chỉ file thông tin distro khi rootfs được tạo
D. Chỉ cache package của host trong lần build trước
Đáp án đúng: A

Câu 64: Ứng dụng cần tự chạy sau boot và khởi động lại nếu crash. Với systemd, nên cấu hình gì?
A. Device tree node có compatible là tên ứng dụng
B. Boot ROM script gọi app trước khi khởi tạo DRAM
C. Unit service với ExecStart và Restart phù hợp
D. Kernel bootargs để chạy app như một IRQ handler
Đáp án đúng: C

Câu 65: Ứng dụng phải chờ mạng sẵn sàng trước khi kết nối server. systemd nên dùng gì?
A. Chỉ After với basic.target để mạng luôn sẵn sàng
B. Wants và After đối với network-online.target phù hợp
C. Chỉ đặt tên service sau networkd theo thứ tự chữ
D. Chỉ Restart mà không cần quan hệ target mạng
Đáp án đúng: B

Câu 66: Ứng dụng native crash sau nhiều giờ chạy, dữ liệu nào hữu ích nhất?
A. Coredump và symbol đúng phiên bản binary đã chạy
B. Danh sách package dự kiến tải ở bản nâng cấp sau
C. File DTB vừa biên dịch ở máy host chưa deploy
D. Ảnh bootloader của lần build phát triển đầu tiên
Đáp án đúng: A

Câu 67: Log runtime biến mất sau khi thiết bị mất điện. Nếu dùng journald, cần xem gì?
A. Lệnh nạp DTB của Boot ROM trong lần đầu sản xuất
B. Danh sách ký hiệu pinmux khai báo trong DTS của board
C. Tên biến MACHINE trên máy CI tạo package release
D. Cấu hình lưu log bền vững và vùng lưu cho phép ghi
Đáp án đúng: D

Câu 68: Thiết bị dùng hai phân vùng rootfs A/B để cập nhật OTA. Bố trí nào hạn chế mất điện?
A. Ghi image vào slot không hoạt động rồi chuyển boot
B. Ghi chồng trực tiếp slot đang chạy trước khi kiểm tra
C. Xóa cả hai slot trước khi tải gói cập nhật mới
D. Đổi kernel trên RAM rồi bỏ qua rootfs bản mới
Đáp án đúng: A

Câu 69: Sau OTA, kernel mới không boot được tới ứng dụng kiểm tra sức khỏe. Cơ chế nào hữu ích?
A. Bỏ kiểm tra trạng thái boot khi chuyển sang slot mới
B. Rollback về slot cũ dựa trên bộ đếm và health check
C. Xóa bản image cũ trước khi kernel mới khởi động
D. Xem slot mới thành công ngay khi file vừa được ghi
Đáp án đúng: B

Câu 70: Cần ngăn ảnh cập nhật firmware bị thay thế khi truyền đến thiết bị. Phương án nào phù hợp?
A. Kiểm chữ ký và integrity trước khi cập nhật
B. Chỉ dựa vào tên file có chữ release trong thư mục
C. Chỉ so dung lượng file với lần cập nhật gần nhất
D. Chỉ ẩn đường dẫn tải trong cấu hình ứng dụng
Đáp án đúng: A

Câu 71: Sau nâng cấp kernel, driver không còn probe dù phần cứng không đổi. Cần đối chiếu gì?
A. Số vòng thử kết nối mạng trong ứng dụng
B. Độ sáng màn hình của giao diện người dùng
C. Tên nhóm quản trị viên dùng SSH từ máy build
D. Đối chiếu kernel, module và DTB đang chạy
Đáp án đúng: D

Câu 72: Thiết bị phải ghi log liên tục nhưng nguồn có thể mất đột ngột. Nên đánh giá gì?
A. Filesystem và chính sách flush khi mất nguồn
B. Chỉ tăng tần suất vẽ đồ thị trong ứng dụng
C. Đổi toàn bộ driver từ built-in sang module sau mỗi boot
D. Cài thêm các package host vào thư mục rootfs
Đáp án đúng: A

Câu 73: Ứng dụng cần mở GPIO nhưng image release không cho tiến trình chạy root. Cách cấp quyền phù hợp?
A. Vô hiệu toàn bộ phân quyền của kernel trong lúc boot
B. Chạy mọi ứng dụng hệ thống bằng root cho tiện tích hợp
C. Dùng quyền thiết bị tối thiểu qua udev và nhóm phù hợp
D. Cho mọi người dùng quyền ghi toàn bộ vùng /sys và /dev
Đáp án đúng: C

Câu 74: Rootfs đang chạy thiếu dung lượng sau khi thêm package. Trước khi giảm kích thước ảnh nên làm gì?
A. Chỉ thay kích thước DTB dù rootfs chiếm phần lớn
B. Đo dung lượng và rà các package không cần
C. Chỉ giảm tần suất ngắt của mọi driver ngoại vi
D. Chỉ tăng tốc độ UART để boot nhanh hơn và nhẹ
Đáp án đúng: B

Câu 75: Hai lần build cùng commit cho image khác nhau vì toolchain và source tải thay đổi. Để tái lập cần gì?
A. Chỉ xóa log trên thiết bị sau khi nạp firmware
B. Chốt phiên bản toolchain, source và cấu hình
C. Chỉ đổi hostname board để tạo image thống nhất
D. Chỉ khởi động lại U-Boot trước mỗi lần build
Đáp án đúng: B
