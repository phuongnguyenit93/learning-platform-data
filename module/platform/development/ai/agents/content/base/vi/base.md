# Tác tử AI

Trong một workflow, mã chương trình định trước các bước xử lý chính. Tác tử AI dùng mô hình để chọn bước tiếp theo và gọi công cụ theo diễn biến nhiệm vụ. Module này giúp bạn chọn cách giải quyết phù hợp rồi xây tác tử từ một công cụ tra cứu chỉ đọc. Người đã biết lập trình và gọi API mô hình sẽ học cách xây tác tử gọi công cụ và kiểm chứng kết quả.

Bạn sẽ xây agent harness, lớp chương trình quản lý ngữ cảnh, thực thi công cụ và kiểm soát vòng làm việc. Quyền hạn, ngân sách và điều kiện dừng được xác định trước khi tác tử hành động. Model Context Protocol (MCP) giúp kết nối các công cụ theo giao thức chung, còn bộ nhớ và điểm kiểm tra giúp giữ tiến độ qua các phiên. Khi cần nhiều tác tử, bạn sẽ dùng công cụ tra cứu có sẵn để thực hành chia việc, bàn giao và hợp nhất bằng chứng.

Agent Skills đóng gói chỉ dẫn cùng tài nguyên và được nạp theo nhu cầu nhiệm vụ. Với tác tử lập trình, bạn sẽ giới hạn phạm vi sửa mã, chạy kiểm thử và xem diff trước khi bàn giao. Kết quả được đánh giá bằng cả chuỗi hành động và trạng thái thực tế sau thực thi, kèm thời gian và chi phí. Với một lỗi trong mã, kiểm thử tái hiện lỗi phải chuyển từ thất bại sang đạt sau khi sửa, còn bản diff phải cho thấy mọi thay đổi đều nằm trong phạm vi được giao.
