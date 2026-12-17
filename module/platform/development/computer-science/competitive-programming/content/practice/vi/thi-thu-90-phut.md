---
chapters:
  - "Thi thử và phỏng vấn"
lessons:
  - "Hoàn thiện hồ sơ một bài thi với mã nguồn, bộ sinh, phản ví dụ và hai phương án đã đo"
  - "Bảo vệ lựa chọn thuật toán khi giới hạn bộ nhớ giảm một nửa hoặc dữ liệu chuyển sang cập nhật trực tuyến"
---

# Thi thử 90 phút và phỏng vấn truy vấn

Dành riêng ba đề chưa đọc lời giải. Nếu đã giải một bài, nhờ người cùng học thay bằng đề chưa xem có độ khó tương đương và ghi mã thay thế trước khi bấm giờ.

| Bài | Trang đề | Điểm tự chấm |
|---|---|---:|
| A | [CSES 1094](https://cses.fi/problemset/task/1094) | 1 |
| B | [CSES 1634](https://cses.fi/problemset/task/1634) | 1 |
| C | [CSES 1667](https://cses.fi/problemset/task/1667) | 1 |

## Trong lượt thi

Bắt đầu tính giờ khi mở đề đầu tiên. Tự phân bổ 90 phút, ghi thời điểm chuyển bài và lý do. Chỉ tính một điểm cho mỗi bài có lần nộp được chấp nhận trong thời gian thi. Lượt làm ngoại tuyến ghi riêng là “chưa chấm”. Không gộp kết quả sau thời hạn vào điểm thi.

Sao chép hàng tiêu đề sau và thêm một dòng cho mỗi lần nộp. Ghi phút tính từ lúc bắt đầu thi. Với bài chưa nộp, ghi lại thời điểm dừng và vướng mắc.

```csv
problem,opened_min,idea_min,submitted_min,verdict,first_error,next_action
```

## Sau lượt thi

1. Chốt số bài đúng trong 90 phút. Tính thời gian từ mở đề đến ý tưởng đầu tiên và từ ý tưởng đến lần nộp đúng. Khi có chuyển bài, trừ thời gian dành cho bài khác theo nhật ký.
2. Với từng bài bỏ dở, tự dựng lời giải trước khi xem gợi ý. Ghi lại một ca nhỏ bác bỏ phương án sai. Nếu đã xem lời giải, đánh dấu có trợ giúp.
3. Phỏng vấn theo cặp với bài tổng đoạn từ buổi luyện. Người giải làm rõ giới hạn, quy ước chỉ số và phép cập nhật. Người phản biện lần lượt giảm ngân sách bộ nhớ một nửa rồi yêu cầu cập nhật trực tuyến. Đổi vai và trình bày bất biến cùng độ phức tạp của phương án mới.
4. Sau bảy ngày, làm lại từ tệp trống. Ghi số bài tự giải trên số bài đã thử và thời gian đến lần nộp đúng theo từng chủ đề. Phân biệt làm lại đề đã biết với giải đề mới.

Nộp nhật ký, mã nguồn, bộ sinh, một phản ví dụ đã rút gọn và bảng đo hai phương án trên cùng đầu vào. Ghi rõ đâu là kết quả tự kiểm tra và đâu là kết quả từ hệ thống chấm.
