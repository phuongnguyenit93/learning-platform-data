# React Core — Nền tảng xây dựng giao diện React

React Core tập trung vào mô hình tư duy cốt lõi để xây dựng giao diện người dùng khai báo (declarative UI) bằng React. Thay vì thao tác DOM thủ công theo từng bước, người học tổ chức giao diện thành cây các component độc lập với JSX và props, sau đó để React tự động tính toán và cập nhật DOM mỗi khi trạng thái (state) thay đổi.

Phạm vi của module bao quát từ cách mô tả giao diện thuần khiết, xử lý sự kiện và quản lý state bằng hook, cho đến phân tích cơ chế render–commit, quy tắc giữ hay đặt lại trạng thái theo vị trí cây và `key`. Ở mức ứng dụng thực tế hơn, module còn giúp người học làm chủ `useReducer`, Context, custom hook cũng như cách dùng `useRef` và `useEffect` để đồng bộ an toàn với các hệ thống bên ngoài React.

Module phù hợp với lập trình viên đã có nền tảng JavaScript/TypeScript cơ bản và muốn nắm chắc bản chất hoạt động của React trước khi đi sâu vào các thư viện hệ sinh thái hoặc framework full-stack. Sau khi hoàn thành, bạn có thể thiết kế cấu trúc component rõ ràng, tổ chức luồng dữ liệu và state mạch lạc, nhận diện nguyên nhân re-render hoặc mất state bất ngờ, và xử lý đúng các tương tác với API trình duyệt hay dịch vụ bên ngoài.
