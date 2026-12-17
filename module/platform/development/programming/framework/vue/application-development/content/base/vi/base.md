# Phát triển ứng dụng Vue

Học phần dành cho người đã nắm Vue 3 và muốn tổ chức ứng dụng theo tính năng. Trong dự án đăng ký khóa học, bạn dùng Vue Router để mở lại danh sách theo bộ lọc và số trang trên URL. Pinia lưu bước nhập hiện tại, IndexedDB giữ bản nháp khi mất mạng, còn TanStack Vue Query quản lý dữ liệu từ API Express. Bạn có thể mô phỏng API theo cùng hợp đồng OpenAPI khi thực hành riêng phần giao diện.

Bạn xây dựng biểu mẫu nhiều bước với vee-validate và Zod, hiển thị lỗi theo trường bằng Vue I18n và giữ dữ liệu đã nhập khi đổi ngôn ngữ. Khi chuyển một trang sang kết xuất phía máy chủ (SSR), bạn cần tách trạng thái giữa các yêu cầu và bảo đảm ngôn ngữ trên trình duyệt khớp với HTML ban đầu.

Trước khi đóng gói bằng Vite, hãy dùng Vitest và Playwright để kiểm tra kết quả khi hai phản hồi tìm kiếm về sai thứ tự và khi tải lại trang lúc mất mạng. Danh sách cần khớp với URL và hồ sơ phải khôi phục đúng bước. Nếu cùng một sự kiện xét duyệt đến hai lần qua SSE, số hồ sơ chờ duyệt chỉ thay đổi một lần.
