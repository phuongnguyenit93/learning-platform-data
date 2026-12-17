# Lập trình bất đồng bộ trong JavaScript

Trong cùng một luồng JavaScript, mã đồng bộ chạy đến khi hoàn tất hoặc nhường quyền điều khiển. Môi trường chạy có thể cung cấp cả API đồng bộ và bất đồng bộ. Chẳng hạn, trong Node.js, `readFileSync` chặn luồng gọi trong lúc đọc tệp, còn `fs.promises.readFile` trả về một Promise để chương trình có thể tiếp tục xử lý công việc khác. Module này hệ thống hóa cách vòng lặp sự kiện (*event loop*), hàng đợi tác vụ (*task queue*) và hàng đợi vi tác vụ (*microtask queue*) điều phối thứ tự chạy mã, đồng thời trang bị kỹ năng làm chủ `Promise`, `async/await`, bộ lặp bất đồng bộ (`AsyncIterator`, `for await...of`) và tín hiệu hủy (`AbortController`).

Thay vì viết mã bất đồng bộ theo cảm tính hoặc phỏng đoán khi gặp lỗi thứ tự, tư duy cốt lõi của module là suy luận trực tiếp dựa trên mô hình thực thi của runtime: biết mã nào chạy ngay trên Call Stack, điểm nào nhường quyền điều khiển và điều gì xảy ra khi nhiều tác vụ hoàn tất lệch thời điểm. Cách tiếp cận này giúp ngăn ngừa những lỗi thực tế phổ biến như nghẽn luồng chính, bỏ sót ngoại lệ bất đồng bộ hoặc ghi đè trạng thái do phản hồi cũ đến muộn.

Module phù hợp với lập trình viên JavaScript hoặc TypeScript đã nắm vững hàm, *closure* và cấu trúc điều khiển cơ bản, muốn xử lý các luồng mạng, tệp hoặc giao diện một cách tin cậy. Sau khi hoàn thành, bạn có thể:

- Xác định phần thứ tự được bảo đảm giữa mã đồng bộ, phản ứng Promise, `queueMicrotask` và timer trong từng môi trường.
- Phối hợp `Promise`, `async/await` và bộ lặp bất đồng bộ để giới hạn độ đồng thời và xử lý dữ liệu theo luồng.
- Thiết kế cơ chế hủy tác vụ, xử lý lỗi có cấu trúc và loại bỏ kết quả đến sai thứ tự.
