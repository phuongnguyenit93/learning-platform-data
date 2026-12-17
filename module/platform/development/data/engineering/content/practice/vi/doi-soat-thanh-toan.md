---
chapters:
  - "Pipeline Python và Parquet"
lessons:
  - "Bàn giao pipeline thanh toán với sơ đồ từ nguồn đến đích, lệnh chạy lại và bảng kiểm soát từng lô"
  - "Diễn tập xử lý sai lệch doanh thu do bỏ mất lượt thử rồi viết biên bản nguyên nhân và cách phòng ngừa"
  - "Trình bày hồ sơ Data Engineer bằng số liệu chi phí, độ trễ và kết quả phục hồi có thể tái hiện"
---

# Từ CSV đến Parquet và đối soát tiền thực nhận

Hệ thống trả về lịch sử thử thanh toán. Một đơn có thể có nhiều lượt thử. Dùng Python, PyArrow và DuckDB để chứng minh rằng phát lại trang cuối không làm đổi báo cáo.

## Hợp đồng đầu vào

Lưu khối CSV cuối bài thành `12-payments.csv`. Năm cột đều là số nguyên. Mã đơn và số lần thử phải dương. Các khoản tiền dùng cùng đơn vị, không âm, tiền hoàn không vượt khoản đã thu của lượt đó. Mỗi cặp `(order_id, attempt)` xác định một lượt. Hai dòng có cùng khóa mà khác giá trị cần được báo để đối soát.

1. Tạo API giả gồm trang A có 80 dòng dữ liệu đầu, trang B có 30 dòng còn lại. Trả về A, B rồi B một lần nữa. Không tính tiêu đề vào số dòng. Thứ tự tệp chỉ để chia trang.
2. Ghi mỗi lô hợp lệ thành Parquet. Lập danh sách tệp được công bố kèm mã lô, số dòng, tập khóa và tổng từng cột tiền. Mô phỏng dừng sau công bố B nhưng trước khi lưu con trỏ, sau đó chạy lại.
3. Tính tiền thực nhận bằng tổng `captured - refunded - fee`. Đếm đơn thành công nếu có ít nhất một lượt `captured > 0`, kể cả đơn đã hoàn. So với truy vấn DuckDB đọc các tệp được công bố. Xem kế hoạch truy vấn cho trường hợp chỉ đọc mã đơn với điều kiện `captured > 0`.
4. Dựng lại toàn bộ vào thư mục thử khác. So từng cặp khóa và cả ba khoản tiền ở hai chiều. Thử riêng một dòng sai `101,1,100,120,1`, kiểm tra lý do loại và giữ nguyên kết quả hợp lệ.

| Trạng thái | Lượt duy nhất | Đơn | Đơn đã thu | Thu | Hoàn | Phí | Thực nhận |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 80 | 80 | 80 | 8.000 | 200 | 80 | 7.720 |
| Riêng B | 30 | 20 | 6 | 600 | 0 | 30 | 570 |
| A và B | 110 | 100 | 86 | 8.600 | 200 | 110 | 8.290 |
| Sau khi phát lại B | 110 | 100 | 86 | 8.600 | 200 | 110 | 8.290 |

**Diễn tập sự cố.** Bỏ riêng lượt thứ hai của đơn 81. Báo cáo còn 109 lượt, 85 đơn đã thu và 8.191 thực nhận. Nêu vì sao số đơn vẫn là 100. Tìm khóa mất từ bảng kiểm soát, sửa và đối chiếu lại số liệu. Nộp lệnh chạy, sơ đồ nguồn đến đích, báo cáo sai lệch, thời gian xử lý và dung lượng đã đọc.

## 12-payments.csv

```csv
order_id,attempt,captured,refunded,fee
1,1,100,100,1
2,1,100,100,1
3,1,100,0,1
4,1,100,0,1
5,1,100,0,1
6,1,100,0,1
7,1,100,0,1
8,1,100,0,1
9,1,100,0,1
10,1,100,0,1
11,1,100,0,1
12,1,100,0,1
13,1,100,0,1
14,1,100,0,1
15,1,100,0,1
16,1,100,0,1
17,1,100,0,1
18,1,100,0,1
19,1,100,0,1
20,1,100,0,1
21,1,100,0,1
22,1,100,0,1
23,1,100,0,1
24,1,100,0,1
25,1,100,0,1
26,1,100,0,1
27,1,100,0,1
28,1,100,0,1
29,1,100,0,1
30,1,100,0,1
31,1,100,0,1
32,1,100,0,1
33,1,100,0,1
34,1,100,0,1
35,1,100,0,1
36,1,100,0,1
37,1,100,0,1
38,1,100,0,1
39,1,100,0,1
40,1,100,0,1
41,1,100,0,1
42,1,100,0,1
43,1,100,0,1
44,1,100,0,1
45,1,100,0,1
46,1,100,0,1
47,1,100,0,1
48,1,100,0,1
49,1,100,0,1
50,1,100,0,1
51,1,100,0,1
52,1,100,0,1
53,1,100,0,1
54,1,100,0,1
55,1,100,0,1
56,1,100,0,1
57,1,100,0,1
58,1,100,0,1
59,1,100,0,1
60,1,100,0,1
61,1,100,0,1
62,1,100,0,1
63,1,100,0,1
64,1,100,0,1
65,1,100,0,1
66,1,100,0,1
67,1,100,0,1
68,1,100,0,1
69,1,100,0,1
70,1,100,0,1
71,1,100,0,1
72,1,100,0,1
73,1,100,0,1
74,1,100,0,1
75,1,100,0,1
76,1,100,0,1
77,1,100,0,1
78,1,100,0,1
79,1,100,0,1
80,1,100,0,1
81,1,0,0,1
81,2,100,0,1
82,1,0,0,1
82,2,100,0,1
83,1,0,0,1
83,2,100,0,1
84,1,0,0,1
84,2,100,0,1
85,1,0,0,1
85,2,100,0,1
86,1,0,0,1
86,2,100,0,1
87,1,0,0,1
87,2,0,0,1
88,1,0,0,1
88,2,0,0,1
89,1,0,0,1
89,2,0,0,1
90,1,0,0,1
90,2,0,0,1
91,1,0,0,1
92,1,0,0,1
93,1,0,0,1
94,1,0,0,1
95,1,0,0,1
96,1,0,0,1
97,1,0,0,1
98,1,0,0,1
99,1,0,0,1
100,1,0,0,1
```

Nguồn dữ liệu mẫu trong kho học liệu là `temp-module/data-analyst-checks/data/12-payments.csv`.
