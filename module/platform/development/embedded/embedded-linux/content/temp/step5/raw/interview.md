Khi khởi động một bo mạch ARM từ eMMC, bạn sẽ mô tả trách nhiệm và thứ tự chuyển giao giữa Boot ROM, SPL, U-Boot, Linux kernel và tiến trình init như thế nào?
Nếu Boot ROM hỗ trợ cả SD và eMMC nhưng bo mạch luôn thử SD trước, bạn sẽ xác định cấu hình boot source và bằng chứng trên cổng UART để kiểm chứng thứ tự khởi động ra sao?
Khi SPL khởi chạy nhưng hệ thống treo trước khi U-Boot hiển thị, bạn sẽ phân tích vai trò khởi tạo DDR, clock và nguồn điện trong giai đoạn đầu như thế nào?
Nếu U-Boot đọc được kernel image nhưng dừng ở bước giải nén hoặc nhảy vào kernel, bạn sẽ lần theo địa chỉ nạp, định dạng ảnh và tham số khởi động ra sao?
Khi cùng một image Linux chạy được trên bản bo mạch A nhưng không chạy trên bản B, bạn sẽ kiểm tra khác biệt bootloader, device tree và phần cứng theo thứ tự nào?
Nếu bootloader chọn đúng rootfs nhưng kernel báo không tìm thấy thiết bị chứa phân vùng root, bạn sẽ kiểm tra bootargs, driver lưu trữ và thời điểm nhận thiết bị như thế nào?
Khi root filesystem được đặt trên eMMC và thiết bị có thể đổi thứ tự tên mmcblk giữa các bản kernel, bạn sẽ chọn cách định danh phân vùng ổn định trong bootargs ra sao?
Nếu Linux báo kernel panic vì không khởi tạo được tiến trình init, bạn sẽ đối chiếu cấu trúc rootfs, đường dẫn init, quyền thực thi và thư viện động như thế nào?
Khi sản phẩm cần khởi động vào chế độ cứu hộ không phụ thuộc rootfs chính, bạn sẽ xác định vai trò của initramfs và quy trình chuyển sang rootfs hoạt động ra sao?
Nếu kernel khởi động nhưng console không hiển thị dù ứng dụng vẫn chạy, bạn sẽ kiểm tra lựa chọn UART, tham số console và earlycon như thế nào?
Khi bo mạch chỉ ghi được log U-Boot nhưng không có bất kỳ log kernel nào, bạn sẽ phân biệt lỗi kernel thật với lỗi cấu hình cổng console bằng cách nào?
Đối với yêu cầu khởi động trong giới hạn vài giây, bạn sẽ đo thời gian riêng của firmware, bootloader, kernel, init và ứng dụng đầu tiên như thế nào?
Khi sửa cấu hình U-Boot để bỏ qua một bước kiểm tra phần cứng, bạn sẽ đánh giá rủi ro phát hiện lỗi muộn và ảnh hưởng đến khả năng phục hồi thiết bị ra sao?
Nếu một biến môi trường U-Boot bị ghi hỏng sau khi mất điện, bạn sẽ thiết kế bản mặc định và cơ chế dự phòng để thiết bị vẫn boot được như thế nào?
Khi hệ thống dùng hai phân vùng boot A/B, bạn sẽ xác định điều kiện đánh dấu một lần boot thành công và hành vi khi hệ điều hành chưa khởi động hoàn chỉnh ra sao?
Nếu sản phẩm phải giữ đồng bộ phiên bản bootloader, kernel và rootfs, bạn sẽ lập ma trận tương thích và quy tắc chọn bộ ảnh khởi động như thế nào?
Trong hệ thống có xác minh chữ ký boot, bạn sẽ giải thích cách hình thành chuỗi tin cậy từ mã khởi động bất biến tới kernel và device tree ra sao?
Khi RTC của thiết bị chưa có giờ chính xác lúc khởi động, bạn sẽ xử lý yêu cầu kiểm tra thời hạn chứng chỉ và đồng bộ thời gian của các dịch vụ mạng như thế nào?
Nếu rootfs được gắn chỉ đọc nhưng ứng dụng cần lưu cấu hình và log, bạn sẽ bố trí vùng dữ liệu ghi được và quy tắc khôi phục khi dữ liệu bị hỏng ra sao?
Khi thiết bị khởi động lại liên tục sau một lỗi ứng dụng, bạn sẽ phân biệt vòng lặp khởi động ở bootloader, kernel và user space dựa trên log cùng dấu hiệu nào?
Khi chuyển một BSP từ nhà cung cấp SoC sang phiên bản kernel mới, bạn sẽ đánh giá những patch đặc thù bo mạch, driver ngoài cây và rủi ro bảo trì dài hạn như thế nào?
Đối với hai bo mạch cùng SoC nhưng khác chip nhớ và ngoại vi, bạn sẽ tổ chức cấu hình kernel và mô tả phần cứng để tránh nhân đôi toàn bộ BSP ra sao?
Khi phiên bản bo mạch thay IC quản lý nguồn, bạn sẽ xác định những phần nào cần cập nhật ở driver, regulator node và trình tự cấp nguồn như thế nào?
Nếu một chân SoC vừa có thể làm GPIO vừa có thể làm SPI, bạn sẽ phân tích pin multiplexing và trạng thái pinctrl để giải quyết xung đột giữa các thiết bị ra sao?
Khi một thiết bị I2C có mặt trên sơ đồ mạch nhưng không xuất hiện sau boot, bạn sẽ kiểm tra node device tree, bus address, nguồn điện và driver binding như thế nào?
Nếu hai node device tree khai báo cùng địa chỉ trên một bus I2C, bạn sẽ nhận diện nguyên nhân và kiểm tra ánh xạ địa chỉ thiết bị thật ra sao?
Đối với một cảm biến SPI không trả dữ liệu đúng, bạn sẽ phối hợp kiểm tra mode CPOL/CPHA, chip select, tần số xung và cấu hình device tree như thế nào?
Khi UART có tín hiệu vật lý nhưng nhận các ký tự sai, bạn sẽ kiểm tra baud rate, clock nguồn, pinmux và điều khiển luồng như thế nào?
Nếu driver ngoại vi được biên dịch vào kernel nhưng không chạy probe, bạn sẽ kiểm tra compatible string và cơ chế ghép thiết bị từ device tree như thế nào?
Khi kernel báo probe defer cho một thiết bị, bạn sẽ lần theo các phụ thuộc regulator, clock, reset và thiết bị cung cấp tài nguyên ra sao?
Đối với node device tree có thuộc tính reg và interrupts, bạn sẽ xác minh address-cells, size-cells và cách ánh xạ IRQ theo tài liệu SoC như thế nào?
Nếu một GPIO active-low bị khai báo sai cực tính, bạn sẽ phân tích triệu chứng khi điều khiển reset hoặc enable và kiểm thử tín hiệu phần cứng ra sao?
Khi cùng thiết kế bo mạch có hai revision nối ngược chân enable, bạn sẽ tổ chức dữ liệu device tree hoặc overlay để chọn đúng cấu hình theo revision như thế nào?
Đối với thiết bị cần nhiều trạng thái chân ở hoạt động và sleep, bạn sẽ cấu hình pinctrl mặc định và tiết kiệm điện để tránh tiêu hao hoặc chập bus ra sao?
Nếu không có clock cấp cho ngoại vi dù node được bật, bạn sẽ kiểm tra clock tree và các thuộc tính clocks, clock-names cùng điều kiện enable như thế nào?
Khi SoC có nhiều miền reset và nguồn, bạn sẽ xác định trình tự giải phóng reset so với bật nguồn để driver khởi tạo thiết bị một cách ổn định ra sao?
Đối với cảm biến có dữ liệu hiệu chuẩn riêng từng bo mạch, bạn sẽ phân biệt giá trị phần cứng bất biến, cấu hình device tree và dữ liệu nạp từ bộ nhớ riêng như thế nào?
Nếu một overlay device tree được nạp thành công nhưng ngoại vi không hoạt động, bạn sẽ kiểm tra node đích, phandle, phụ thuộc driver và trạng thái phần cứng ra sao?
Khi device tree compiler báo warning về địa chỉ hoặc cấu trúc node nhưng image vẫn build xong, bạn sẽ xác định warning nào ảnh hưởng trực tiếp đến cách kernel duyệt thiết bị như thế nào?
Đối với bo mạch có nguồn cấp và chân nối được thay đổi theo lô sản xuất, bạn sẽ xác định bộ bằng chứng đối chiếu giữa schematic, bảng chân và device tree trước phát hành ra sao?
Khi nhận BSP có nhiều cấu hình kernel từ nhà sản xuất, bạn sẽ xác định defconfig cơ sở và chiến lược lưu thay đổi để bảo đảm các bản build có thể tái lập như thế nào?
Nếu một bản vá kernel cần giữ qua nhiều lần nâng cấp BSP, bạn sẽ quản lý patch, điểm áp dụng và phép kiểm thử hồi quy theo hướng nào?
Khi kernel dùng module driver ngoài cây, bạn sẽ kiểm tra sự tương thích phiên bản, cấu hình kernel và module ABI khi cập nhật ảnh hệ thống như thế nào?
Đối với driver thiết bị đang dùng trong hệ thống thực, bạn sẽ xác định khi nào sửa BSP hoặc device tree và khi nào thay đổi logic user space để tránh vượt ranh giới trách nhiệm ra sao?
Khi một board có nhiều chip Ethernet PHY khả dụng, bạn sẽ thiết kế quy tắc mô tả PHY, bus MDIO và kiểm tra link negotiation theo hardware revision như thế nào?
Nếu hệ thống nhận sai lượng bộ nhớ RAM sau khi boot, bạn sẽ kiểm tra khai báo vùng nhớ, reserved-memory và vùng firmware chiếm giữ như thế nào?
Trong trường hợp DMA có thể truy cập vùng nhớ không liên tục, bạn sẽ xác định yêu cầu IOMMU, vùng nhớ dành riêng và tính nhất quán bộ nhớ theo kiến trúc SoC ra sao?
Nếu bo mạch có một bộ điều khiển ngoại vi chỉ tồn tại trên một biến thể sản phẩm, bạn sẽ cấu hình status của node và cách kiểm tra biến thể boot cho từng image như thế nào?
Khi cần tạo image cho nhiều SKU cùng dòng sản phẩm, bạn sẽ tổ chức thông tin machine, cấu hình package và biến thể phần cứng để tránh lẫn driver giữa các SKU ra sao?
Đối với sản phẩm cần build rootfs tinh gọn, bạn sẽ so sánh Buildroot và Yocto dựa trên khả năng tùy biến, tái lập, quản lý gói và vòng đời bảo trì như thế nào?
Khi chọn một Yocto layer do bên thứ ba cung cấp, bạn sẽ kiểm tra độ tương thích release, phụ thuộc layer và chiến lược ghim phiên bản theo dự án ra sao?
Nếu một recipe Yocto tự tải mã nguồn từ nhánh đang thay đổi, bạn sẽ kiểm soát SRCREV, checksum và nguồn lưu trữ để tránh hai bản build khác nhau ngoài ý muốn như thế nào?
Khi cần sửa recipe của BSP vendor mà không chỉnh trực tiếp layer gốc, bạn sẽ tổ chức bbappend và mức ưu tiên layer để bản sửa dễ theo dõi như thế nào?
Đối với thư viện C dùng trong ứng dụng nhúng, bạn sẽ kiểm tra kiến trúc CPU, sysroot và tương thích glibc hoặc musl trước khi đưa vào rootfs ra sao?
Khi cross-compile thành công nhưng binary không chạy trên bo mạch do thiếu thư viện động, bạn sẽ phân tích interpreter ELF, ABI và dependencies của rootfs như thế nào?
Nếu một thư viện phụ thuộc gói phát triển nhưng image sản phẩm chỉ cần runtime, bạn sẽ phân tách package build-time và runtime trong hệ thống build như thế nào?
Khi rootfs tăng thêm 80 MB sau khi bổ sung dịch vụ nhỏ, bạn sẽ xác định chuỗi dependency, gói thừa và ảnh hưởng thư viện dùng chung để tối ưu dung lượng ra sao?
Đối với image lưu trên eMMC có giới hạn tuổi thọ, bạn sẽ chọn cấu trúc phân vùng và filesystem để cân đối cập nhật, khôi phục và số lần ghi như thế nào?
Nếu rootfs dùng SquashFS còn dữ liệu cấu hình phải thay đổi trong vận hành, bạn sẽ thiết kế vùng overlay hoặc phân vùng dữ liệu độc lập ra sao?
Khi cân nhắc ext4, SquashFS và định dạng filesystem chỉ đọc khác, bạn sẽ so sánh khả năng ghi, dung lượng, tốc độ boot và khôi phục lỗi theo nhu cầu thiết bị như thế nào?
Đối với kernel, dtb và rootfs được tạo từ các pipeline riêng, bạn sẽ định nghĩa manifest phiên bản để phát hiện việc lắp ghép các artifact không tương thích như thế nào?
Khi nhiều người build image trên các máy khác nhau cho kết quả checksum khác, bạn sẽ truy tìm thời gian build, thứ tự đóng gói và nguồn phụ thuộc không cố định ra sao?
Nếu license của một gói mới không phù hợp chính sách phân phối sản phẩm, bạn sẽ tổ chức kiểm tra license manifest và SBOM ở khâu tạo ảnh như thế nào?
Khi bo mạch không có mạng tại nhà máy sản xuất, bạn sẽ thiết kế ảnh hệ thống và quy trình cài đặt offline sao cho đúng gói, cấu hình và dữ liệu khởi tạo ra sao?
Đối với ứng dụng cập nhật độc lập rootfs, bạn sẽ xác định yêu cầu quản lý package, độ ổn định giao diện hệ thống và sự khác biệt so với cập nhật nguyên image như thế nào?
Nếu image production cần loại công cụ debug và tài khoản mặc định, bạn sẽ quản lý biến thể development và release trong cấu hình build để tránh phát hành nhầm ra sao?
Khi thiết bị lưu nhiều ảnh boot và dữ liệu lớn trong eMMC, bạn sẽ thiết kế bảng phân vùng, căn chỉnh và khoảng trống an toàn trước khi đóng gói image như thế nào?
Đối với hệ thống tạo ảnh có nhiều tầng cache, bạn sẽ kiểm tra nguy cơ sử dụng artifact cũ sau khi thay đổi cấu hình kernel hoặc device tree như thế nào?
Nếu bootloader được cập nhật ít thường xuyên hơn rootfs, bạn sẽ quản lý ma trận khả năng tương thích và ranh giới của các gói cập nhật như thế nào?
Khi pipeline CI build thành công nhưng image không khởi động trên thiết bị thực, bạn sẽ bổ sung những kiểm tra từ cấu trúc phân vùng đến boot thử trên phần cứng như thế nào?
Đối với sản phẩm có yêu cầu tái lập bản phát hành sau một năm, bạn sẽ lưu manifest nguồn, toolchain, layer, checksum và tham số build nào?
Khi muốn tích hợp một cảm biến chưa có driver phù hợp, bạn sẽ xác định phần xử lý cần ở kernel và phần có thể triển khai an toàn trong user space như thế nào?
Nếu driver được khởi tạo từ device tree nhưng user space không thấy thiết bị, bạn sẽ theo dõi quá trình tạo device node, udev và quyền truy cập như thế nào?
Khi ứng dụng cần điều khiển một chân GPIO trên Linux hiện đại, bạn sẽ lựa chọn libgpiod và giao diện character device thay vì giao diện sysfs cũ theo tiêu chí nào?
Đối với chip I2C trả dữ liệu không ổn định, bạn sẽ phân biệt lỗi tín hiệu bus, địa chỉ slave, clock stretching và xử lý timeout trong driver như thế nào?
Nếu SPI trao đổi được vài byte đầu nhưng hỏng khi tăng độ dài frame, bạn sẽ xác định ảnh hưởng của DMA, chip select và giới hạn bộ đệm controller ra sao?
Khi một IRQ của cảm biến phát liên tục dù không có sự kiện thật, bạn sẽ kiểm tra polarity, trigger edge, cấu hình chân và cơ chế xác nhận ngắt như thế nào?
Đối với nút bấm cơ học tạo nhiều xung ngắt gần nhau, bạn sẽ đánh giá debounce nên đặt ở phần cứng, driver hay ứng dụng dựa trên yêu cầu thời gian phản ứng như thế nào?
Khi một driver đọc bộ đệm DMA nhưng dữ liệu bị cũ trên một kiến trúc CPU, bạn sẽ kiểm tra cache coherency và thao tác đồng bộ bộ nhớ như thế nào?
Đối với driver character device có ioctl phục vụ ứng dụng lâu dài, bạn sẽ thiết kế hợp đồng ABI và quy tắc mở rộng struct để tránh phá tương thích như thế nào?
Nếu hai tiến trình user space cùng mở cùng thiết bị và ra lệnh xung đột, bạn sẽ xác định ranh giới khóa đồng bộ ở driver và cơ chế cấp quyền sử dụng như thế nào?
Khi cần theo dõi giá trị trạng thái driver, bạn sẽ phân biệt sysfs, debugfs và character device dựa trên tính ổn định giao diện và yêu cầu bảo mật ra sao?
Đối với dữ liệu cảm biến có tần suất cao, bạn sẽ lựa chọn phương thức truyền dữ liệu từ kernel sang user space để hạn chế copy và mất mẫu như thế nào?
Nếu ứng dụng dùng poll hoặc epoll chờ dữ liệu cảm biến nhưng CPU vẫn cao, bạn sẽ kiểm tra điều kiện readiness, wakeup và chiến lược buffering như thế nào?
Khi driver hoạt động tốt sau boot nhưng lỗi sau suspend và resume, bạn sẽ phân tích vòng đời nguồn, clock, IRQ và phục hồi trạng thái phần cứng ra sao?
Đối với USB ngoại vi có thể tháo nóng trong lúc ứng dụng đang đọc, bạn sẽ xử lý vòng đời thiết bị và lỗi I/O để ứng dụng không giữ file descriptor không hợp lệ ra sao?
Nếu nhiều USB-to-serial đổi tên ttyUSB theo thứ tự cắm, bạn sẽ thiết kế tên thiết bị ổn định dựa trên thuộc tính udev như thế nào?
Khi một camera dùng V4L2 có tốc độ frame không ổn định, bạn sẽ kiểm tra định dạng pixel, buffer queue, timestamp và băng thông của luồng như thế nào?
Đối với âm thanh qua I2S và ALSA, bạn sẽ xác định vai trò clock, codec, sample rate và buffer underrun khi âm thanh bị ngắt quãng ra sao?
Nếu giao tiếp Ethernet đôi lúc mất link sau khi hệ thống resume, bạn sẽ kiểm tra tương thích giữa MAC driver, PHY, nguồn và cấu hình power management như thế nào?
Khi Wi-Fi nhận diện phần cứng nhưng không kết nối được, bạn sẽ phân biệt vấn đề firmware blob, kernel module, regulatory domain và user-space network manager ra sao?
Đối với kernel báo oops sau khi mở thiết bị nhiều lần, bạn sẽ dùng stack trace và lịch sử cấp phát tài nguyên để khoanh vùng lỗi vòng đời của driver như thế nào?
Nếu một driver cần đóng góp trở lại upstream kernel, bạn sẽ tổ chức việc loại bỏ giả định chỉ đúng trên một bo mạch và kiểm thử API kernel hiện hành ra sao?
Khi ứng dụng thu thập dữ liệu từ nhiều ngoại vi qua Linux, bạn sẽ thiết kế tiến trình user space, hàng đợi và ranh giới lỗi để một cảm biến hỏng không làm sập toàn hệ thống như thế nào?
Đối với dịch vụ phụ thuộc thiết bị I2C chỉ sẵn sàng sau khi driver probe, bạn sẽ cấu hình systemd unit và điều kiện khởi chạy để tránh vòng lặp restart như thế nào?
Nếu ứng dụng ghi trạng thái vào đĩa rồi mất điện bất ngờ, bạn sẽ lựa chọn ghi nguyên tử, fsync và cơ chế journal để tránh dữ liệu cấu hình bị dở dang như thế nào?
Khi ứng dụng chạy dưới systemd bị crash liên tục, bạn sẽ phân biệt chiến lược Restart, giới hạn số lần khởi động và trạng thái thiết bị an toàn ra sao?
Đối với dịch vụ xử lý dữ liệu thời gian thực mềm, bạn sẽ đo độ trễ scheduling và xác định khi nào cần PREEMPT_RT thay vì chỉ tăng độ ưu tiên tiến trình như thế nào?
Nếu một thread ưu tiên cao chiếm CPU khiến tiến trình giám sát không chạy được, bạn sẽ đánh giá chính sách scheduling, priority inversion và giới hạn tài nguyên ra sao?
Khi ứng dụng lấy thời gian cho chu kỳ điều khiển, bạn sẽ phân biệt đồng hồ monotonic với wall clock để không bị nhảy thời gian sau đồng bộ NTP như thế nào?
Đối với dữ liệu cảm biến được đóng dấu thời gian ở driver và user space, bạn sẽ căn chỉnh hai mốc ghi để xác định độ trễ đầu cuối của chuỗi xử lý như thế nào?
Nếu thiết bị không có mạng nhiều ngày, bạn sẽ tổ chức hàng đợi dữ liệu offline, kiểm soát dung lượng và quy tắc gửi lại không trùng khi kết nối phục hồi ra sao?
Khi hệ thống log liên tục xuống eMMC làm tăng số lần ghi, bạn sẽ bố trí log lưu tạm, rotation và mức độ chi tiết phù hợp với chẩn đoán lỗi như thế nào?
Đối với dịch vụ dùng socket nội bộ giữa tiến trình thu thập và tiến trình điều khiển, bạn sẽ thiết kế hợp đồng thông điệp và phát hiện phiên kết nối bị mất như thế nào?
Nếu một ứng dụng nhúng cần truy cập GPIO nhưng không cần quyền root, bạn sẽ cấu hình ownership thiết bị, udev rules và quyền tối thiểu như thế nào?
Khi sản phẩm chạy nhiều ứng dụng cùng tranh RAM, bạn sẽ theo dõi peak memory, OOM killer và giới hạn tài nguyên để tránh lỗi khó tái hiện ra sao?
Đối với chương trình C/C++ cross-compile cho Linux nhúng, bạn sẽ kiểm tra binary compatibility và lựa chọn phương thức tạo crash dump trong môi trường dung lượng hạn chế như thế nào?
Khi cập nhật ứng dụng thay đổi định dạng tệp cấu hình đã lưu, bạn sẽ lập chiến lược migration và rollback để không làm thiết bị mất khả năng khởi động dịch vụ như thế nào?
Nếu thiết bị mất mạng khi đang tải bản cập nhật OTA, bạn sẽ bảo đảm ảnh đang chạy còn nguyên và xác minh tính đầy đủ của gói tải lại như thế nào?
Khi cập nhật OTA đang ghi phân vùng dự phòng thì mất điện, bạn sẽ thiết kế giao thức đánh dấu slot và điều kiện chuyển boot để tránh chọn ảnh chưa hoàn chỉnh ra sao?
Đối với cơ chế cập nhật A/B, bạn sẽ xác định health check ở user space và quy tắc bootloader tự quay về phiên bản cũ nếu bản mới không hoạt động như thế nào?
Nếu gói cập nhật có kernel mới nhưng driver module cũ, bạn sẽ kiểm tra tương thích phiên bản và quy định gói artifact nào phải cập nhật nguyên tử như thế nào?
Khi xác minh gói cập nhật ký số, bạn sẽ quản lý khóa tin cậy, phiên bản manifest và cơ chế chống hạ cấp về bản có lỗ hổng như thế nào?
Đối với thiết bị được triển khai ở nơi khó tiếp cận vật lý, bạn sẽ thiết kế recovery image, watchdog và kênh cập nhật dự phòng để tránh thiết bị mất khả năng vận hành ra sao?
Nếu một bản nâng cấp rootfs thành công nhưng phân vùng dữ liệu không tương thích với ứng dụng cũ, bạn sẽ xác định điều kiện rollback và cách bảo vệ dữ liệu lâu dài như thế nào?
Khi bootloader không xác minh device tree nhưng kernel đã ký, bạn sẽ đánh giá rủi ro thay đổi cấu hình phần cứng trong chuỗi boot tin cậy như thế nào?
Đối với thiết bị có secret và chứng chỉ riêng, bạn sẽ phân biệt định danh cấp tại nhà máy, khóa phần cứng và cấu hình chung của image phân phối như thế nào?
Nếu thiết bị dùng cùng một mật khẩu mặc định cho mọi bo mạch, bạn sẽ thiết kế bước provision riêng từng thiết bị và kiểm tra trước xuất xưởng ra sao?
Khi sản phẩm có giao diện debug UART mở trên bo mạch thương mại, bạn sẽ đánh giá quyền truy cập bootloader, shell và khả năng trích xuất dữ liệu nhạy cảm như thế nào?
Đối với root filesystem chỉ đọc kết hợp vùng dữ liệu ghi được, bạn sẽ lựa chọn cơ chế xác minh toàn vẹn và xử lý khi vùng dữ liệu bị sửa ngoài ý muốn như thế nào?
Nếu thiết bị cần bảo vệ dữ liệu lưu trên eMMC trước truy cập vật lý, bạn sẽ đánh giá lợi ích và giới hạn của mã hóa lưu trữ so với secure boot như thế nào?
Khi phát hiện CVE trong thư viện OpenSSL dùng ở rootfs, bạn sẽ lần theo phiên bản nguồn, các phụ thuộc runtime và kế hoạch kiểm thử bản cập nhật như thế nào?
Đối với sản phẩm có vòng đời hỗ trợ năm năm, bạn sẽ thiết kế quy trình theo dõi phiên bản kernel LTS, BSP vendor và bản vá bảo mật theo chu kỳ như thế nào?
Nếu ứng dụng cần kết nối TLS ngay khi boot nhưng thời gian RTC chưa đúng, bạn sẽ thiết kế bước đồng bộ thời gian và xử lý kết nối thất bại an toàn ra sao?
Khi reset thiết bị về mặc định nhà máy, bạn sẽ phân định dữ liệu nào cần xóa và dữ liệu nào phải bảo toàn như định danh phần cứng hoặc thông tin hiệu chuẩn như thế nào?
Nếu cấu hình firewall thay đổi trong bản cập nhật, bạn sẽ đánh giá ảnh hưởng tới các dịch vụ quản trị và khả năng khôi phục kết nối từ xa như thế nào?
Khi kernel có nhiều module driver không sử dụng trong sản phẩm, bạn sẽ đánh giá cách giảm bề mặt tấn công đồng thời bảo toàn khả năng nhận thiết bị cần thiết ra sao?
Đối với một thiết bị Linux nhúng bị treo sau ba ngày vận hành, bạn sẽ tổ chức thu thập dmesg, journal, trạng thái bộ nhớ và dấu hiệu watchdog để khoanh vùng lỗi như thế nào?
Nếu lỗi xuất hiện khi cắm rút thiết bị liên tục nhưng không tái hiện trong một lần thử, bạn sẽ xây dựng kịch bản stress và thu thập dấu vết vòng đời thiết bị ra sao?
Khi một quá trình ghi eMMC bị chậm bất thường sau nhiều tháng, bạn sẽ phân tích độ hao mòn, lỗi I/O, filesystem và mức ghi của ứng dụng bằng bằng chứng nào?
Đối với thiết bị ngoài trời gặp sự cố chỉ khi nhiệt độ cao, bạn sẽ đo thermal throttling, lỗi nguồn và hành vi các tiến trình để xác định điểm gây suy giảm như thế nào?
Nếu hệ thống mất nguồn trong khi đang ghi dữ liệu, bạn sẽ thiết kế kiểm thử cắt nguồn lặp lại tại các giai đoạn boot, ghi filesystem và cập nhật OTA như thế nào?
Khi một cảm biến trả dữ liệu sai chỉ trong vài giờ đầu sau boot, bạn sẽ đo thời gian ổn định nguồn, trình tự khởi tạo driver và dữ liệu hiệu chuẩn như thế nào?
Đối với lỗi kernel xuất hiện sau khi tăng tốc độ lấy mẫu ngoại vi, bạn sẽ sử dụng ftrace, tracepoints và đo IRQ latency để tìm nút thắt như thế nào?
Nếu một bus I2C lỗi không đều theo chiều dài dây cáp, bạn sẽ phối hợp log kernel và phép đo logic analyzer để phân biệt lỗi timing với lỗi điện như thế nào?
Khi thời gian boot vượt mục tiêu sau khi thêm hai dịch vụ systemd, bạn sẽ đo critical chain, thời gian chờ phụ thuộc và cơ hội chạy song song các dịch vụ ra sao?
Đối với kiểm thử tự động trên bo mạch thật, bạn sẽ thiết kế bộ test hardware-in-the-loop bao phủ flash image, boot, giao tiếp ngoại vi và kịch bản mất điện như thế nào?
Nếu các lô bo mạch có revision khác nhau, bạn sẽ tổ chức ma trận thử nghiệm theo revision, image, kernel và peripheral để phát hiện hồi quy phần cứng như thế nào?
Khi một ứng dụng chạy đúng trên QEMU nhưng lỗi trên thiết bị thật, bạn sẽ phân định phần được mô phỏng chính xác với clock, DMA, IRQ và hành vi ngoại vi không được mô phỏng ra sao?
Đối với hệ thống điều khiển có giới hạn jitter, bạn sẽ thiết kế phép đo p95, p99 và trường hợp trễ cực đại dưới tải CPU, I/O và network như thế nào?
Nếu một bo mạch có RAM 256 MB nhưng ứng dụng chỉ lỗi ở tình huống cực tải, bạn sẽ tạo cấu hình stress bộ nhớ và phân tích page cache, swap cùng OOM như thế nào?
Khi cần xác minh ảnh release cuối cùng thay vì bản build phát triển, bạn sẽ thiết kế phép kiểm tra checksum, chữ ký, cấu hình bảo mật và chức năng thiết bị sau flash ra sao?
Đối với hệ thống nhúng có yêu cầu hoạt động không giám sát, bạn sẽ xác định tiêu chí nghiệm thu về uptime, khởi động lại, phục hồi mạng và mất điện trên thiết bị thật như thế nào?
Nếu một bản cập nhật ứng dụng làm tăng tiêu thụ điện ở chế độ chờ, bạn sẽ đo mức dùng CPU, wakeup, trạng thái suspend và chu kỳ hoạt động ngoại vi để tìm nguyên nhân ra sao?
Khi một watchdog reset thiết bị nhưng không lưu đủ bằng chứng lỗi, bạn sẽ thiết kế vùng lưu crash reason và quy tắc trích xuất log sau khi khởi động lại như thế nào?
Nếu bản release mới đi qua thử nghiệm ngắn hạn nhưng xuất hiện lỗi filesystem sau nhiều tuần, bạn sẽ bổ sung kiểm thử endurance và tiêu chí theo dõi sức khỏe lưu trữ như thế nào?
Khi cần giảm cả thời gian boot và dung lượng rootfs mà không bỏ khả năng cập nhật an toàn, bạn sẽ xây dựng tiêu chí đánh đổi và bộ số liệu kiểm chứng ở mức hệ thống ra sao?
