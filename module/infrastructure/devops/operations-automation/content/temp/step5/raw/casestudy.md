Trên máy chủ Ubuntu 22.04 mới bàn giao, công cụ CLI vận hành được sao chép từ máy build nhưng lệnh kiểm tra môi trường dừng vì thiếu tiện ích hệ thống; nhóm cần xác định điều kiện tiên quyết trước khi triển khai hàng loạt.
Hệ thống có cả Ubuntu 22.04 và AlmaLinux 9; cùng một script cài đặt dịch vụ nhưng cách quản lý gói và tên dịch vụ khác nhau khiến kết quả giữa hai nhóm máy không đồng nhất.
Đội vận hành dùng cùng bộ lệnh PowerShell trên Windows Server 2019 có PowerShell 5.1 và máy quản trị có PowerShell 7; một bước xử lý tệp cấu hình chỉ thất bại trên máy chủ cũ.
Một công cụ dòng lệnh mới được phát hành cho Windows Server nhưng script khởi chạy bị chính sách thực thi PowerShell của máy đích chặn, trong khi chạy thủ công trên máy phát triển vẫn thành công.
Người dùng cài bộ script trong thư mục Windows có khoảng trắng và ký tự tiếng Việt; thao tác kiểm tra đường dẫn hoạt động khi chạy trực tiếp nhưng thất bại khi gọi qua tác vụ tự động.
Trên máy Linux, tài khoản dịch vụ không có quyền ghi thư mục cấu hình hệ thống; script đã tạo được tệp tạm nhưng dừng giữa chừng khi cập nhật cấu hình chính, để lại trạng thái khó đánh giá.
Trong đợt cấu hình Windows, nhân viên chạy CLI bằng phiên đăng nhập thông thường; một số thao tác tệp thành công nhưng thay đổi dịch vụ và Registry đòi quyền nâng cao nên trạng thái cuối không đầy đủ.
Mạng sản xuất chỉ cho phép truy cập qua proxy, còn một số máy ở vùng cách ly không có Internet; bộ cài CLI hiện cố tải phụ thuộc lúc chạy và thất bại khác nhau giữa các môi trường.
Một máy chủ Linux dùng kho chứng chỉ CA nội bộ, khiến bước tải gói qua HTTPS báo lỗi xác minh chứng chỉ; đội cần phân biệt sai lệch môi trường với gói phát hành bị lỗi.
Gói script Bash được đóng gói trên Windows rồi chuyển sang Linux; ký tự xuống dòng trong tệp làm trình thông dịch báo lỗi ngay khi cron thực thi, dù nội dung lệnh đã được xem xét.
Script kiểm tra dung lượng chạy đúng trong terminal của kỹ sư Linux nhưng thất bại khi được cron gọi ban đêm vì biến môi trường và đường dẫn tìm chương trình không giống phiên tương tác.
Tác vụ Windows chạy thành công khi kỹ sư đăng nhập nhưng không đọc được dữ liệu trên ổ mạng ánh xạ khi chạy bằng Task Scheduler dưới tài khoản dịch vụ.
Một script tạo Scheduled Task trên Windows được chạy lại sau khi người vận hành tưởng lần đầu bị treo; hệ thống xuất hiện hai tác vụ gần giống nhau và cả hai cùng kích hoạt mỗi đêm.
Script Linux thêm một dòng cấu hình mỗi lần thực thi; sau ba lần chạy lại để xử lý lỗi mạng, dịch vụ có nhiều mục cấu hình trùng nhau và hành vi khởi động thay đổi.
Quá trình cập nhật công cụ dừng sau khi sao lưu cấu hình nhưng trước khi khởi động lại dịch vụ; lần chạy tiếp theo không biết máy đang ở bước nào nên có nguy cơ ghi đè bản sao lưu hợp lệ.
Hai kỹ sư ở các ca trực đồng thời chạy lệnh nâng cấp trên cùng máy chủ; cả hai đọc cùng phiên bản ban đầu và ghi vào cùng thư mục phát hành, dẫn đến kết quả khó truy vết.
Trong buổi bảo trì, nhóm cần xem trước tác động của script dọn tệp nhật ký cũ trên Linux; chế độ xem trước hiện hiển thị danh sách khác với phạm vi xóa khi lệnh chạy thật.
Đợt cập nhật gồm 80 máy Linux ở hai trung tâm dữ liệu; sau nhóm đầu tiên thành công, một nhóm tiếp theo mất kết nối SSH giữa chừng và đội chưa xác định được máy nào đã áp dụng thay đổi.
Nhóm triển khai phiên bản CLI mới theo lô thử nghiệm gồm cả Windows và Linux; máy thử nghiệm báo đạt nhưng lô tiếp theo có cấu hình dịch vụ khác và phát sinh lỗi chỉ trên một hệ điều hành.
Đội nâng cấp dịch vụ Windows theo từng đợt, nhưng một số máy đang chờ khởi động lại từ bản vá trước; kết quả kiểm tra phiên bản ngay sau khi cài đặt chưa phản ánh trạng thái sau reboot.
Trong đợt cập nhật Linux, một số máy còn rất ít dung lượng ở phân vùng chứa bản sao lưu; script đủ chỗ tải gói nhưng không đủ chỗ giữ bản cũ để phục hồi khi có sự cố.
Sau khi script cập nhật dịch vụ Linux, systemd hiển thị trạng thái active nhưng endpoint kiểm tra sức khỏe của ứng dụng liên tục thất bại; báo cáo tự động vẫn đánh dấu máy đã nâng cấp thành công.
Trên Windows Server, Service Control Manager cho biết dịch vụ đang Running nhưng cổng phục vụ nghiệp vụ chưa sẵn sàng sau khi thay binary; lô kế tiếp vẫn được kích hoạt quá sớm.
Danh sách máy đích được xuất từ hệ thống quản lý tài sản từ tuần trước; một số máy đã đổi vai trò hoặc bị loại khỏi cụm nhưng vẫn xuất hiện trong kế hoạch cập nhật hàng loạt.
Khi cập nhật theo đợt bị lỗi ở bước xác minh, nhóm muốn quay về bản CLI và cấu hình trước đó nhưng kho nội bộ đã dọn gói cũ, trong khi máy đích không được phép truy cập Internet.
Một bản cập nhật thay cả tệp cấu hình lẫn thiết lập quyền của Windows Service; khi gói mới khởi động lỗi, việc phục hồi riêng tệp thực thi không đưa dịch vụ về hành vi trước thay đổi.
Trên máy Linux, script đổi liên kết tượng trưng current sang thư mục phát hành mới trước khi kiểm tra toàn bộ tệp phụ trợ; phiên làm việc bị ngắt khiến liên kết trỏ tới bản chưa hoàn chỉnh.
Công cụ CLI trả mã thoát thành công cho hệ thống điều phối dù một trong nhiều bước cập nhật máy chủ đã lỗi; bảng tổng hợp tiến độ và nhật ký chi tiết đang đưa ra hai kết luận khác nhau.
Nhân viên hỗ trợ bật chế độ log chi tiết để chẩn đoán lỗi tải gói; tham số dòng lệnh và bản ghi đầu ra vô tình chứa token truy cập kho phát hành dùng chung.
Một script phân tích kết quả lệnh hệ thống hoạt động trên Windows cài tiếng Anh nhưng không nhận diện được trạng thái dịch vụ trên máy cài tiếng Việt do thông điệp đầu ra đã được bản địa hóa.
Gói CLI tải về từ máy chủ nội bộ có dung lượng đúng nhưng giá trị kiểm tra toàn vẹn khác bản được phê duyệt; nhóm cần đánh giá phạm vi ảnh hưởng trước khi phát hành cho thêm máy.
Nhóm phụ trách máy chủ ở Việt Nam và châu Âu dùng chung lịch tự động chạy cập nhật; thời gian bảo trì hiển thị theo giờ địa phương khiến hai nhóm hiểu khác nhau về thời điểm bắt đầu.
Sau đợt cập nhật 200 máy hỗn hợp Linux và Windows, nhật ký chỉ nằm rải rác trên từng máy; báo cáo không ghép được phiên bản trước và sau, thời điểm chạy và nguyên nhân thất bại cho từng máy.
Một bản phát hành CLI thay đổi ý nghĩa của tùy chọn truyền vào nhưng script tự động cũ vẫn gọi theo quy ước trước đó; kết quả có vẻ hợp lệ nhưng phạm vi tác động khác dự kiến.
