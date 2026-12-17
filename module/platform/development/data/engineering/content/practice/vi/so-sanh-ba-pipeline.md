---
lessons:
  - "Ánh xạ bài giao dịch từ Cloud Storage và BigQuery sang S3, Glue Data Catalog và Athena"
  - "Lập phương án nạp tăng dần với Azure Data Factory và kiểm tra kết quả trên Synapse"
  - "So sánh chi phí quét, dữ liệu di chuyển và cách chạy lại cùng kỳ trên ba phương án đám mây"
---

# So sánh ba cách nạp cùng một kỳ thanh toán

Dùng cùng hai lô trong bài đối soát thanh toán. Lô A có 80 lượt, thu 8.000, hoàn 200 và phí 80. Lô B có 30 lượt, thu 600, không hoàn và phí 30. Khóa lượt gồm mã đơn và số lần thử. Lô B được gửi lại một lần.

| Phương án | Việc cần thể hiện trên sơ đồ |
|---|---|
| Google Cloud | Đường đi từ Cloud Storage đến bảng hoặc nguồn ngoài trong BigQuery |
| AWS | Đường dẫn tệp trên S3, thông tin bảng trong Glue Data Catalog và truy vấn Athena |
| Azure | Nguồn tệp, lần nạp do Data Factory điều phối, đích truy vấn trong Synapse và vị trí lưu mốc đọc |

Với mỗi phương án, chỉ ra nơi giữ tệp, nơi lưu trạng thái, khóa nhận biết lần nạp lại và cách công bố kết quả. Sau A phải có 7.720 thực nhận. Sau B và sau lần phát lại đều có 110 lượt và 8.290 thực nhận.

**Bài tính giả lập.** Một lượt truy vấn quét 12 GiB khi đọc cả kỳ và 3 GiB khi lọc đúng phân vùng. Với 20 lượt giống nhau, mức đọc lần lượt là 240 và 60 GiB, giảm 180 GiB. Ghi riêng dung lượng truyền giữa vùng, dung lượng lưu và thời gian máy chạy. Không suy ra phần trăm giảm hóa đơn từ số byte quét.

Nộp ba sơ đồ, bảng đối soát và kịch bản chạy lại khi mất phản hồi sau công bố. Nếu chưa triển khai thực tế, ghi rõ giả định về vùng, đơn vị tính và ngày tham khảo giá. Không cần tạo tài nguyên trả phí để hoàn thành bài thiết kế.
