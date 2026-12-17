Khi phát hành CLI cho Linux và Windows, cách nào giảm khác biệt xử lý tham số?
A. Phân nhánh cú pháp theo shell và không kiểm thử chéo
B. Dùng alias có sẵn của shell làm giao diện chung
C. Chuẩn hóa parser tham số và kiểm thử ở cả hai hệ
D. Đọc tham số qua chuỗi lệnh do shell tự phân tách
Đáp án đúng: C

Trước khi script cập nhật tác động lên nhiều máy, preflight nào cần thiết nhất?
A. Chỉ xác nhận phiên bản gói đã tải từ kho phát hành
B. Kiểm tra quyền ghi, dung lượng và phiên bản phụ thuộc
C. Chạy thử lệnh cập nhật và bỏ qua kiểm tra trước
D. Kiểm tra tên máy, sau đó cập nhật trên mọi máy
Đáp án đúng: B

Khi chạy lại script cấu hình trên cùng máy, hành vi nào thể hiện tính idempotent?
A. Lần hai giữ nguyên đích khi đã đạt trạng thái mong muốn
B. Lần hai phát sinh lại cùng các mục cấu hình cũ
C. Lần hai bỏ qua luôn việc kiểm tra trạng thái đích
D. Mỗi lần chạy tạo một thư mục đích có tên khác
Đáp án đúng: A

Với script thay đổi cấu hình, chế độ `--dry-run` nên thực hiện gì?
A. Hiển thị thay đổi dự kiến mà không ghi vào đích
B. Ghi thay đổi thật rồi hoàn nguyên khi kết thúc
C. Chạy cập nhật trên một máy và giữ nguyên máy khác
D. Bỏ qua xác thực đầu vào để rút ngắn thời gian
Đáp án đúng: A

Khi CLI được pipeline gọi, quy ước exit code nào giúp pipeline quyết định kết quả?
A. Trả 0 khi lệnh đã chạy, kể cả có thao tác thất bại
B. Trả 0 khi thành công, khác 0 cho trường hợp lỗi
C. Trả 1 khi thành công, mã 0 khi có lỗi xử lý
D. Trả mã thoát theo số bản ghi đã được cập nhật
Đáp án đúng: B

Trong Bash, cách nào kiểm soát lỗi tại bước cập nhật quan trọng?
A. Chỉ thêm `set -e` rồi bỏ qua kiểm tra các lệnh ghép
B. Ghi stderr vào log nhưng không kiểm tra exit code
C. Dùng `|| true` cho bước quan trọng để script tiếp tục
D. Kiểm tra mã thoát bước trọng yếu và dừng có kiểm soát
Đáp án đúng: D

Khi cmdlet PowerShell báo lỗi không kết thúc, cách nào biến lỗi thành ngoại lệ để bắt?
A. Đặt `-ErrorAction Stop` và xử lý qua `try/catch`
B. Kiểm tra `$?` một lần ở cuối chuỗi nhiều cmdlet
C. Đặt `$ErrorActionPreference` thành `SilentlyContinue`
D. Đọc `$LASTEXITCODE` cho tất cả lỗi từ cmdlet
Đáp án đúng: A

Khi script PowerShell nhận đường dẫn có khoảng trắng và dấu ngoặc vuông, cách nào an toàn?
A. Tách đường dẫn bằng khoảng trắng trước khi xử lý
B. Thay dấu ngoặc vuông thành ký tự đại diện
C. Dùng `-LiteralPath` với đối số đường dẫn đầy đủ
D. Ghép đường dẫn vào chuỗi `Invoke-Expression`
Đáp án đúng: C

Hai lần chạy đồng thời cùng cập nhật một file cấu hình. Cách nào tránh ghi đè lẫn nhau?
A. Giữ khóa độc quyền trong suốt chu kỳ đọc-sửa-ghi
B. Cho mỗi tiến trình đọc file trước khi nhận tham số
C. Dùng tên log khác nhau cho từng tiến trình chạy
D. Tăng timeout để các tiến trình ít đụng nhau hơn
Đáp án đúng: A

Trong cập nhật theo đợt, điều kiện nào nên đạt trước khi chuyển sang đợt tiếp theo?
A. Chuyển đợt khi health check của đợt hiện tại đạt
B. Chuyển đợt khi toàn bộ lệnh được gửi đi thành công
C. Chuyển đợt theo bộ đếm thời gian đã cấu hình
D. Chuyển đợt khi số tệp tải xuống đủ số máy
Đáp án đúng: A

Sau đợt cập nhật cấu hình, health check thất bại. Quy trình rollback nào phù hợp?
A. Gỡ bản mới rồi cài bản mới lại từ kho phát hành
B. Đợi health check kế tiếp mà không thay đổi hệ thống
C. Khởi chạy lại toàn bộ lô để đồng bộ cấu hình
D. Khôi phục bản cấu hình đã lưu và chạy lại hậu kiểm
Đáp án đúng: D

Sau khi CLI trả exit code 0, cách nào xác minh cập nhật thực sự thành công?
A. Kết luận thành công vì lệnh kết thúc với exit code 0
B. Kết luận thành công vì log không chứa chữ `error`
C. Đọc trạng thái thực tế và so với tiêu chí hậu kiểm
D. Đọc timestamp ghi file mới nhất trong thư mục
Đáp án đúng: C

Một lần cập nhật 200 máy bị ngắt giữa chừng. Cách resume nào an toàn nhất?
A. Chạy lại toàn lô và bỏ qua trạng thái từng máy
B. Đọc checkpoint rồi đối chiếu trạng thái trước khi chạy lại
C. Đánh dấu máy có log cũ là đã cập nhật thành công
D. Bắt đầu tại máy tiếp theo dựa vào thứ tự đầu vào
Đáp án đúng: B

CLI gọi API quản trị nhận HTTP 429, chiến lược retry nào phù hợp?
A. Retry liên tục ngay lập tức cho đến khi hết lỗi
B. Tăng đồng thời số request để giảm thời gian chờ
C. Tôn trọng `Retry-After` và dùng backoff có giới hạn
D. Đổi lỗi 429 thành warning rồi tiếp tục như thành công
Đáp án đúng: C

Khi log triển khai được gom từ nhiều múi giờ, cách ghi nào dễ đối chiếu?
A. Chỉ dùng giờ cục bộ, không ghi timezone trong bản log
B. Ghi timestamp UTC và request/run ID nhất quán
C. Ghi thời gian bằng số phút kể từ lúc script chạy
D. Ghi tên người vận hành thay vì định danh lần chạy
Đáp án đúng: B

Pipeline dùng token API để phát hành công cụ. Cách quản lý nào hợp lý?
A. In token vào log rồi đặt quyền đọc log thật chặt
B. Đưa token vào URL để dễ tái tạo yêu cầu khi lỗi
C. Ghi token vào file cấu hình rồi commit cùng script
D. Đọc token từ secret store và che giá trị trong log
Đáp án đúng: D

Trước khi chạy gói script vừa tải, cách nào xác minh tính toàn vẹn nội dung?
A. So khớp tên tệp giữa máy nguồn và máy đích
B. So số dòng script giữa hai gói phát hành
C. So dấu thời gian tải tệp với thời điểm phát hành
D. Đối chiếu hash với checksum lấy từ nguồn tin cậy
Đáp án đúng: D

Để rollback đúng gói CLI đã triển khai, quy ước phát hành nào hữu ích?
A. Đặt cùng tên `latest` cho mọi lần phát hành
B. Ghi đè script đích sau khi phát hành mới
C. Gắn mã phiên bản cố định cho từng gói phát hành
D. Chỉ lưu gói mới nhất để tránh lệch phiên bản
Đáp án đúng: C

Script Bash tạo trên Windows báo `/bin/bash^M: bad interpreter` khi chạy ở Linux. Cách sửa?
A. Đổi shebang từ Bash sang PowerShell trên Linux
B. Chuyển mã hóa UTF-8 sang UTF-16 cho script Bash
C. Thêm đường dẫn Bash vào `PATH` của người dùng
D. Chuyển line ending CRLF thành LF trong script Bash
Đáp án đúng: D

Với biến Bash `TARGET` chứa dấu cách, cách nào truyền nguyên đường dẫn vào lệnh?
A. Gọi `tool $TARGET` để shell tự tách tham số
B. Gọi `tool "$TARGET"` để giữ một đối số
C. Gọi `tool '$TARGET'` để nội suy giá trị biến
D. Gọi `eval "tool $TARGET"` để ghép đối số
Đáp án đúng: B

Trong PowerShell, lệnh native `tool.exe` vừa kết thúc. Biến nào cho mã thoát của lệnh?
A. Đọc `$Error.Count` sau lệnh native vừa chạy
B. Đọc `$PSVersionTable` để suy ra lỗi thực thi
C. Đọc `$LASTEXITCODE` ngay sau lệnh native vừa chạy
D. Đọc `$ErrorActionPreference` sau khi lệnh kết thúc
Đáp án đúng: C

Trước khi sửa file cấu hình có phân quyền riêng, bản sao nào giúp rollback chính xác?
A. Lưu cấu hình cũ và metadata quyền truy cập
B. Ghi đè cấu hình cũ rồi tạo backup từ bản mới
C. Chỉ giữ checksum của cấu hình trước khi cập nhật
D. Lưu log cập nhật thay cho nội dung cấu hình cũ
Đáp án đúng: A

Script dọn file nhận đường dẫn từ input. Kiểm tra nào chặn xóa ngoài phạm vi?
A. Cho phép xóa khi đường dẫn tồn tại trên ổ đĩa
B. Chặn xóa khi thư mục đã tồn tại trước lần chạy
C. Cho phép xóa khi tham số không chứa ký tự đại diện
D. Chặn xóa khi đích là root hoặc ngoài allowlist
Đáp án đúng: D

Khi phát hành bộ CLI Linux/Windows, gate nào phát hiện lỗi khác biệt nền tảng?
A. Kiểm thử các lệnh CLI trên runner Linux hiện có
B. Chạy smoke test chức năng trên runner của cả hai OS
C. Chạy lint shell script trên runner Linux duy nhất
D. Kiểm thử cú pháp và help text trên máy Windows
Đáp án đúng: B
