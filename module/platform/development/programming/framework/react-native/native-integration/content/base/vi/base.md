# Tích hợp React Native với Android và iOS

React Native cho phép xây dựng giao diện di động bằng JavaScript, nhưng nhiều tính năng phần cứng, SDK nhà cung cấp hoặc yêu cầu tối ưu hiệu năng vẫn đòi hỏi kết nối trực tiếp với mã gốc của Android và iOS. Học phần này trang bị kiến thức có hệ thống để bạn mở rộng ứng dụng vượt ra ngoài phạm vi API JavaScript sẵn có, từ thiết kế mô-đun gốc, thành phần giao diện tùy chỉnh cho tới kiểm soát quyền, tác vụ nền và phát hành bản dựng chính thức lên các kho ứng dụng.

Tư duy cốt lõi khi tích hợp gốc là hiểu rõ ranh giới giữa môi trường JavaScript và hai hệ điều hành đích. Thay vì xem mã gốc là lớp vá tạm thời, người học sẽ tiếp cận theo kiến trúc mới với JSI, Codegen, TurboModules và Fabric để bảo đảm an toàn kiểu dữ liệu, gọi đồng bộ hoặc bất đồng bộ đúng luồng và hạn chế nghẽn cổ chai giao diện. Song song đó, mọi đánh giá hiệu năng và kiểm thử phát hành đều dựa trên bản dựng Release thực tế, tuân thủ quy chuẩn vòng đời, tiết kiệm pin và bảo mật của từng nền tảng.

Học phần phù hợp với lập trình viên đã quen thuộc với React Native và muốn làm chủ tầng nền tảng Android/iOS trong dự án thực tế. Sau khi hoàn thành, bạn có thể tự tin:

- Xây dựng TurboModule và thành phần UI Fabric kết nối mã Kotlin/Java và Objective-C++/Swift với JavaScript.
- Xử lý quyền truy cập, thay đổi trạng thái vòng đời ứng dụng và tác vụ chạy nền đúng chuẩn hệ điều hành.
- Đo lường, khoanh vùng nút thắt CPU, bộ nhớ và khung hình trực tiếp trên thiết bị thật bằng công cụ chuyên sâu.
- Cấu hình Gradle, Xcode, chữ ký số, biến thể môi trường và phát hành ứng dụng lên Google Play lẫn Apple App Store.
