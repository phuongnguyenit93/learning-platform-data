# Generic Host và Worker trong .NET

Một dịch vụ đồng bộ có thể bị dừng sau khi ghi dữ liệu nhưng trước khi lưu vị trí đã xử lý. Bạn sẽ dùng Generic Host để quản lý vòng đời dịch vụ, tách phạm vi của từng lượt chạy và theo dõi kết quả bằng nhật ký có cấu trúc.

Dự án thực hành kết hợp cấu hình đã kiểm tra, giới hạn số việc chạy đồng thời và cơ chế thử lại. Với đồng hồ mô phỏng, bạn có thể kiểm tra cách worker xử lý một lượt chạy quá hạn, nhận yêu cầu dừng và tiếp tục từ vị trí đã xác nhận mà không ghi trùng.
