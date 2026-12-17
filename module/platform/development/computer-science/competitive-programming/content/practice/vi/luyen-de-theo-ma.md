---
chapters:
  - "C++ và Python khi thi đấu"
  - "Luyện đề theo mã bài"
lessons:
  - "Tách bộ sinh, lời giải chậm và chương trình cần kiểm tra để chạy lại đúng seed gây lỗi"
  - "Kiểm thử giao diện thư viện cây và đồ thị cá nhân qua nhiều bộ dữ liệu liên tiếp"
---

# Luyện đề từ ca nhỏ đến hệ thống chấm

Các ca dưới đây được biên soạn riêng để kiểm tra cục bộ. Đọc định dạng chuẩn và giới hạn trên trang của từng đề trước khi nộp. Lưu phiên bản trình biên dịch hoặc trình thông dịch, lệnh chạy và bộ nhớ tối đa.

## Truy vấn tĩnh và động

Giải [CSES 1646](https://cses.fi/problemset/task/1646) trong C++ và Python. Dùng chỉ số bắt đầu từ 1 và tính cả hai đầu đoạn.

```text
5 4
1000000000 1000000000 1000000000 7 2
1 1
5 5
1 3
2 5
```

Kết quả lần lượt là 1.000.000.000, 2, 3.000.000.000 và 2.000.000.009. Giải thích tại sao phải kiểm tra kiểu của phép cộng trung gian. So tổng tiền tố với phép cộng trực tiếp từng phần tử.

Sang [CSES 1648](https://cses.fi/problemset/task/1648), thêm phép gán tại một vị trí. Dùng cùng mảng ban đầu.

```text
5 7
1000000000 1000000000 1000000000 7 2
2 1 3
1 2 4
2 1 3
1 2 4
2 2 2
1 5 10
2 4 5
```

Kết quả lần lượt là 3.000.000.000, 2.000.000.004, 4 và 17. Phép gán cùng giá trị hai lần không được làm tổng thay đổi. Đối chiếu cây Fenwick với bản duyệt trực tiếp sau từng truy vấn.

Tách bộ sinh khỏi hai lời giải. Dùng seed 17 để sinh 100 bộ nhỏ, mỗi bộ có từ 1 đến 30 phần tử và 60 thao tác. Lưu chính đầu vào đã sinh để hai ngôn ngữ đọc cùng dữ liệu. Nếu lệch, lưu chỉ số truy vấn sai đầu tiên rồi rút gọn ca trước khi sửa. Với dữ liệu lớn, ghi riêng thời gian đọc, thời gian xử lý và bộ nhớ. Chạy nhiều bộ liên tiếp để phát hiện cấu trúc còn dữ liệu cũ.

## Năm lượt luyện tiếp theo

| Đề | Ca tự kiểm tra | Điều cần chứng minh |
|---|---|---|
| [Codeforces 4A](https://codeforces.com/problemset/problem/4/A) | 2, 4 và 7 được thử riêng. Kết quả lần lượt NO, YES, NO | Nêu phản ví dụ nhỏ nhất cho điều kiện chỉ xét chẵn |
| [AtCoder DP A](https://atcoder.jp/contests/dp/tasks/dp_a) | Độ cao 5, 12, 6, 9. Chi phí nhỏ nhất 4 qua các vị trí 1, 3, 4 | Kiểm tra chi phí từng bước, so với vét cạn trên dãy ngắn |
| [CSES 1635](https://cses.fi/problemset/task/1635) và [1636](https://cses.fi/problemset/task/1636) | Tiền 1, 2, 3 và tổng 4 cho lần lượt 7 và 4 cách | Liệt kê bằng tay và xác định khi nào hai cách đổi thứ tự được tính riêng |
| [CSES 1193](https://cses.fi/problemset/task/1193) | Lưới ba hàng `A..`, `.#.`, `..B` có hai đường ngắn nhất dài 4 | Bộ chấm phải chấp nhận cả RRDD và DDRR, phát hiện đường đi xuyên tường, vượt biên hoặc sai đích |
| [CSES 1666](https://cses.fi/problemset/task/1666) | Sáu đỉnh, ba cạnh (1,2), (2,3), (4,5). Thêm hai cạnh là đủ | Kiểm tra cả tính liên thông sau khi thêm và số cạnh tối thiểu |

Thử riêng đường thẳng 100.000 đỉnh để so sánh cách duyệt đệ quy với ngăn xếp tường minh. Ghi lại giới hạn môi trường. Mỗi lượt lưu mã đề, ca biên, kết quả chấm thực tế nếu có, nguyên nhân lần sai đầu và quyết định cần thử lại.
