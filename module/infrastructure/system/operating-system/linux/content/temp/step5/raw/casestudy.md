Doanh nghiệp chuẩn bị triển khai 40 máy trạm và 12 máy chủ Linux, nhưng nhóm vận hành chưa thống nhất chọn Ubuntu LTS, Debian Stable hay Fedora vì chu kỳ hỗ trợ, độ mới của gói và kỹ năng bảo trì khác nhau.
Trung tâm đào tạo cần cài Ubuntu đồng nhất cho 25 máy tính phòng thực hành, trong khi thiết bị có cả UEFI, Legacy BIOS và ổ đĩa dung lượng khác nhau, khiến quy trình cài đặt thủ công thường cho kết quả không nhất quán.
Sau khi cài Ubuntu Desktop trên laptop mới, hệ thống vào được màn hình đăng nhập nhưng không nhận bộ điều hợp Wi-Fi, trong khi máy vẫn kết nối Internet bình thường khi khởi động hệ điều hành cũ.
Máy trạm chạy song song Windows và Ubuntu không còn hiện lựa chọn khởi động Linux sau khi cập nhật firmware UEFI; dữ liệu trên phân vùng Ubuntu vẫn còn nhưng người dùng chỉ vào được Windows.
Máy chủ Ubuntu lưu log của nhiều dịch vụ tại phân vùng /var đang gần đầy, khiến ứng dụng không ghi được dữ liệu dù phân vùng chứa thư mục cá nhân còn rất nhiều dung lượng.
Quản trị viên đã tăng dung lượng ổ ảo của máy chủ Ubuntu trên nền tảng ảo hóa, nhưng hệ điều hành vẫn báo phân vùng gốc gần đầy và dịch vụ cơ sở dữ liệu tiếp tục dừng vì thiếu không gian.
Sau lần cập nhật kernel Ubuntu, máy chủ không thể khởi động bình thường; nhân cũ vẫn khởi động được từ menu GRUB và hệ thống cần duy trì khả năng phục vụ trong khi xác định nguyên nhân.
Một card mạng USB dùng driver ngoài hoạt động trên nhân Linux cũ nhưng biến mất sau khi nâng cấp kernel; lệnh quản lý mạng không còn thấy giao diện dù phần cứng vẫn được nhận ở mức USB.
Máy trạm Ubuntu dùng card đồ họa NVIDIA và bật Secure Boot bị mất khả năng tăng tốc đồ họa sau khi cập nhật kernel, trong khi trình điều khiển được cài trước đó vẫn có trong danh sách gói.
Máy ảo Ubuntu chạy tác vụ sao lưu có thời gian phản hồi tăng mạnh dù CPU không quá tải; chỉ số chờ I/O cao và nhóm vận hành chưa xác định nghẽn nằm ở hệ điều hành khách, ổ ảo hay máy chủ vật lý.
Nhóm học viên cần cài gói phần mềm trên các máy Ubuntu trong phòng lab chỉ có mạng nội bộ, còn kho APT mặc định cần Internet và mỗi lần chuẩn bị buổi học lại phát sinh lỗi thiếu phụ thuộc.
Máy chủ Ubuntu có thể truy cập các trang web công khai nhưng APT thường báo hết thời gian khi tải chỉ mục từ mirror đã cấu hình, khiến bản vá bảo mật bị chậm dù mạng tổng thể vẫn hoạt động.
Để cài phiên bản mới của một công cụ, quản trị viên đã thêm nhiều PPA vào Ubuntu; từ đó APT báo xung đột phụ thuộc giữa các phiên bản thư viện và một dịch vụ đang chạy ổn định không thể nâng cấp.
Một kho phần mềm bên thứ ba trên Ubuntu bắt đầu bị APT từ chối sau khi khóa ký gói hết hạn; nhóm vận hành cần đánh giá độ tin cậy của nguồn cung trước khi tiếp tục cập nhật gói từ kho này.
Máy Ubuntu mất điện khi đang cài gói qua APT, sau khi khởi động lại trình quản lý gói báo trạng thái cấu hình dở dang và những lần cài phần mềm tiếp theo đều không hoàn tất.
Hệ thống giám sát cho biết máy chủ Ubuntu thiếu bản vá bảo mật mặc dù lịch nâng cấp APT vẫn chạy; một số gói đang bị giữ phiên bản và chưa rõ ràng buộc nào cản trở việc cập nhật.
Hai nhân viên cùng dùng Ubuntu nhưng mở một ứng dụng lại thấy giao diện và phiên bản khác nhau, vì máy này cài bằng APT còn máy kia cài bằng Snap; nhóm hỗ trợ cần thống nhất cách phân phối và cập nhật.
Ứng dụng cài qua Snap trên máy trạm Ubuntu chạy được nhưng không truy cập được tệp dự án trên ổ ngoài đã gắn kết, dù cùng người dùng có thể đọc tệp đó từ trình quản lý tệp thông thường.
Trong giờ đào tạo trực tuyến, một ứng dụng Snap tự làm mới và khởi động lại làm gián đoạn phiên làm việc; bộ phận IT cần đánh giá cách quản lý lịch cập nhật trên máy trạm dùng chung.
Máy chủ Ubuntu được cấu hình địa chỉ IPv4 tĩnh bằng Netplan để phục vụ hệ thống nội bộ, nhưng sau lần khởi động lại không thể truy cập qua SSH dù cáp mạng và cổng switch vẫn hoạt động.
Máy chủ Ubuntu có hai card mạng nối vào mạng quản trị và mạng ứng dụng; từ khi khai báo cả hai gateway trong Netplan, kết nối SSH thỉnh thoảng đứt và lưu lượng trả về đi sai đường.
Một máy chủ Ubuntu chuyển từ DHCP sang địa chỉ tĩnh trong Netplan, sau đó vẫn ping được máy khác bằng địa chỉ IP nhưng không phân giải được tên máy nội bộ và tên miền Internet.
Máy chủ Ubuntu dùng Netplan để nối một VLAN riêng đến hệ thống lưu trữ, nhưng giao diện VLAN báo có địa chỉ trong khi các máy ở cùng mạng không liên lạc được; switch vừa được thay đổi cấu hình cổng trunk.
Quản trị viên sửa tệp Netplan trên máy ảo Ubuntu do nhà cung cấp cloud khởi tạo, nhưng các thay đổi DNS và địa chỉ IP biến mất sau mỗi lần khởi động lại vì cấu hình mạng được sinh tự động.
Máy trạm Ubuntu Desktop đổi cấu hình Wi-Fi bằng giao diện đồ họa nhưng các thay đổi tương ứng trong Netplan không có hiệu lực ổn định; hệ thống có cả thành phần NetworkManager và dịch vụ quản lý mạng khác.
Nhân viên kết nối VPN từ Ubuntu truy cập được máy chủ bằng IP nhưng một số tên miền nội bộ chỉ phân giải khi ngắt VPN, gây lỗi khi dùng ứng dụng doanh nghiệp từ nhà.
Một ứng dụng cũ hoạt động ổn định trên Ubuntu 22.04 LTS nhưng ngừng khởi động sau khi nâng cấp lên 24.04 LTS; máy còn dùng các kho APT bên thứ ba và gói hệ thống đã thay đổi phiên bản.
Doanh nghiệp có 60 laptop Ubuntu LTS cần chuyển sang bản LTS mới trong nhiều đợt, nhưng mức dung lượng trống, phiên bản driver Wi-Fi và Snap cài đặt không giống nhau, làm tăng rủi ro gián đoạn học tập và làm việc.
Máy chủ Ubuntu LTS đang phục vụ khách hàng phải nâng cấp hệ điều hành để tiếp tục nhận hỗ trợ, trong khi ứng dụng phụ thuộc driver thiết bị lưu trữ và thư viện cũ, còn thời gian ngừng dịch vụ được phép rất ngắn.
Một máy chủ Ubuntu mới có thể SSH từ mạng văn phòng nhưng truy cập từ mạng ngoài luôn hết thời gian, dù địa chỉ IP công khai đúng; đường đi qua tường lửa hệ điều hành, router và chính sách mạng chưa được xác minh.
Dịch vụ do nhóm phát triển tự tạo chạy bình thường khi khởi động thủ công trên Ubuntu, nhưng không tự lên sau reboot; nhật ký systemd cho thấy tiến trình kết thúc sớm khi chạy bằng tài khoản dịch vụ.
Máy chủ Ubuntu chạy tác vụ xử lý dữ liệu bị tăng CPU định kỳ vào cùng khung giờ mỗi ngày; log cho thấy có nhiều tác vụ theo lịch cùng khởi động và người vận hành chưa xác định tác vụ nào gây tranh chấp tài nguyên.
Ứng dụng phân tích trên Ubuntu bị hệ thống chấm dứt đột ngột khi tải cao; nhật ký nhân ghi nhận thiếu bộ nhớ dù đĩa còn trống, còn nhóm vận hành chưa rõ vai trò của RAM, swap và giới hạn dịch vụ.
Nhóm phát triển cần chia sẻ thư mục dự án trên máy chủ Ubuntu cho nhiều tài khoản, nhưng tệp do người này tạo thường ngăn người khác chỉnh sửa; quản trị viên phải cân nhắc quyền nhóm và trách nhiệm sở hữu dữ liệu.
Một máy Ubuntu có đồng hồ lệch nhiều phút sau thời gian dài không kết nối mạng; quá trình xác thực HTTPS thất bại và tác vụ theo lịch chạy không đúng giờ dù các dịch vụ ứng dụng khác vẫn hoạt động.
Sau khi máy chủ Ubuntu mất điện bất ngờ, phân vùng lưu dữ liệu ứng dụng được gắn kết ở chế độ chỉ đọc và phát sinh thông báo lỗi hệ thống tệp; ưu tiên hàng đầu là xác định mức độ hư hỏng và bảo toàn dữ liệu.
