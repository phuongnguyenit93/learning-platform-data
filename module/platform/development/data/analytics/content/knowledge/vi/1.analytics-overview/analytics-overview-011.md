# Tự kiểm tra kiến thức đầu vào bằng một bảng đơn hàng và một câu hỏi về doanh thu

> **Chương:** Tổng quan phân tích  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Thời lượng gợi ý:** 10–15 phút. **Yêu cầu đầu vào:** đọc bảng dữ liệu và thực hiện phép tính cơ bản; không bắt buộc biết lập trình.

## Mục tiêu tự kiểm tra

Trong phân tích dữ liệu, một câu hỏi ngắn như “Doanh thu tuần này là bao nhiêu?” chỉ có thể trả lời chính xác khi biết **doanh thu được định nghĩa như thế nào**, dữ liệu đang ở cấp độ nào và cần lọc những bản ghi nào. Bài này giúp bạn tự đánh giá khả năng:

1. Chuyển câu hỏi kinh doanh thành một phép tính có quy tắc rõ ràng.
2. Nhận diện **một dòng hàng** và **một đơn hàng**, tránh cộng thiếu hoặc cộng trùng.
3. Áp dụng đúng khoảng thời gian, trạng thái đơn và mức giảm giá.
4. Diễn giải một kết quả tính toán để người ra quyết định có thể kiểm tra lại.

## Đề bài: Bảng đơn hàng

Bạn là người phân tích dữ liệu cho một cửa hàng trực tuyến. Nhóm kinh doanh cung cấp bảng sau. **Mỗi dòng là một mặt hàng trong đơn**, vì vậy một mã đơn có thể xuất hiện ở nhiều dòng. Các trạng thái là trạng thái của **toàn bộ đơn** tại thời điểm chốt dữ liệu; trong bài không có hoàn tiền một phần.

| Mã dòng | Mã đơn | Ngày đặt (YYYY-MM-DD) | Trạng thái đơn | Số lượng | Đơn giá (nghìn đồng/sản phẩm) | Giảm giá dòng (nghìn đồng) |
|:--|:--|:--|:--|--:|--:|--:|
| D01 | O001 | 2026-11-01 | Hoàn tất | 2 | 120 | 20 |
| D02 | O001 | 2026-11-01 | Hoàn tất | 1 | 80 | 0 |
| D03 | O002 | 2026-11-02 | Hoàn tất | 1 | 250 | 25 |
| D04 | O003 | 2026-11-03 | Đã hủy | 3 | 90 | 0 |
| D05 | O004 | 2026-11-04 | Hoàn tất | 2 | 150 | 30 |
| D06 | O005 | 2026-11-04 | Đang xử lý | 1 | 400 | 0 |
| D07 | O006 | 2026-11-05 | Đã hoàn tiền | 1 | 200 | 0 |
| D08 | O007 | 2026-11-06 | Hoàn tất | 1 | 300 | 50 |
| D09 | O008 | 2026-11-07 | Hoàn tất | 4 | 70 | 40 |
| D10 | O008 | 2026-11-07 | Hoàn tất | 2 | 50 | 0 |
| D11 | O009 | 2026-10-31 | Hoàn tất | 1 | 100 | 0 |
| D12 | O010 | 2026-11-08 | Hoàn tất | 1 | 180 | 0 |

**Quy ước nghiệp vụ cho riêng bài tập này:**

- Kỳ báo cáo gồm các đơn có **ngày đặt từ 2026-11-01 đến hết 2026-11-07** (bao gồm cả hai ngày).
- Chỉ tính những dòng của đơn có trạng thái **Hoàn tất**. Loại các đơn **Đã hủy**, **Đang xử lý** và **Đã hoàn tiền**.
- **Doanh thu thuần của một dòng** = `Số lượng × Đơn giá − Giảm giá dòng`. Giảm giá dòng là số tiền giảm cho **toàn bộ dòng**, không phải mức giảm cho mỗi sản phẩm.
- Giá và giảm giá trong bảng đều có đơn vị **nghìn đồng**. Không tính phí vận chuyển, thuế hay các khoản thu khác vì bảng không cung cấp dữ liệu đó.
- Đây là định nghĩa **doanh thu theo đơn hàng cho mục tiêu thực hành**, dựa trên ngày đặt và trạng thái chốt dữ liệu; không mặc nhiên là cách ghi nhận doanh thu kế toán.

### Một câu hỏi cần trả lời

**Theo các quy ước trên, tổng doanh thu thuần từ các đơn đặt trong giai đoạn 01–07/11/2026 là bao nhiêu đồng?**

Hãy tự tính trước khi đọc phần đáp án. Câu trả lời tốt gồm **một con số**, phép tính có thể kiểm tra lại và một câu giải thích cách chọn dữ liệu. Bạn có thể tính bằng giấy, bảng tính, Python hoặc R.

---

## Tự đối chiếu đáp án

### Bước 1: Chọn đúng các dòng

Lọc theo **ngày đặt** và **trạng thái Hoàn tất**. Giữ các dòng `D01`, `D02`, `D03`, `D05`, `D08`, `D09`, `D10` — tổng cộng **7 dòng hàng thuộc 5 đơn hàng** (`O001`, `O002`, `O004`, `O007`, `O008`).

Loại `D04` vì đơn đã hủy, `D06` vì đang xử lý, `D07` vì đã hoàn tiền; loại `D11` và `D12` vì nằm ngoài kỳ báo cáo. Đặc biệt, **không loại `D02` hoặc `D10` chỉ vì mã đơn đã xuất hiện ở dòng khác**: đó là các mặt hàng khác của cùng đơn.

### Bước 2: Tính doanh thu của từng dòng hợp lệ

| Mã dòng | Phép tính (nghìn đồng) | Doanh thu thuần (nghìn đồng) |
|:--|:--|--:|
| D01 | `2 × 120 − 20` | 220 |
| D02 | `1 × 80 − 0` | 80 |
| D03 | `1 × 250 − 25` | 225 |
| D05 | `2 × 150 − 30` | 270 |
| D08 | `1 × 300 − 50` | 250 |
| D09 | `4 × 70 − 40` | 240 |
| D10 | `2 × 50 − 0` | 100 |
| **Tổng** | **`220 + 80 + 225 + 270 + 250 + 240 + 100`** | **1.385** |

Có thể kiểm tra chéo bằng cách cộng **doanh thu trước giảm giá = 1.550 nghìn đồng** rồi trừ **tổng giảm giá = 165 nghìn đồng**.

**Đáp án: 1.385.000 đồng** (`1.385 × 1.000`). Theo định nghĩa của bài, đó là tổng doanh thu thuần của 5 đơn hoàn tất được đặt trong kỳ đã cho.

### Kiểm tra lại bằng Python (tùy chọn)

Đoạn mã sau dùng thư viện chuẩn Python và chứa chính các bản ghi trong bảng, nên có thể chạy độc lập. Nếu dùng R hoặc bảng tính, hãy áp dụng cùng hai điều kiện lọc và cùng công thức dòng.

```python
# Mỗi tuple: (mã dòng, mã đơn, ngày đặt, trạng thái, số lượng,
#             đơn giá nghìn đồng, giảm giá dòng nghìn đồng)
order_lines = [
    ("D01", "O001", "2026-11-01", "Hoàn tất", 2, 120, 20),
    ("D02", "O001", "2026-11-01", "Hoàn tất", 1, 80, 0),
    ("D03", "O002", "2026-11-02", "Hoàn tất", 1, 250, 25),
    ("D04", "O003", "2026-11-03", "Đã hủy", 3, 90, 0),
    ("D05", "O004", "2026-11-04", "Hoàn tất", 2, 150, 30),
    ("D06", "O005", "2026-11-04", "Đang xử lý", 1, 400, 0),
    ("D07", "O006", "2026-11-05", "Đã hoàn tiền", 1, 200, 0),
    ("D08", "O007", "2026-11-06", "Hoàn tất", 1, 300, 50),
    ("D09", "O008", "2026-11-07", "Hoàn tất", 4, 70, 40),
    ("D10", "O008", "2026-11-07", "Hoàn tất", 2, 50, 0),
    ("D11", "O009", "2026-10-31", "Hoàn tất", 1, 100, 0),
    ("D12", "O010", "2026-11-08", "Hoàn tất", 1, 180, 0),
]

eligible = [
    line for line in order_lines
    if "2026-11-01" <= line[2] <= "2026-11-07"
    and line[3] == "Hoàn tất"
]
revenue_thousand = sum(line[4] * line[5] - line[6] for line in eligible)
revenue_vnd = revenue_thousand * 1_000

print(len(eligible))                 # 7 dòng hàng
print(len({line[1] for line in eligible}))  # 5 đơn hàng
print(f"{revenue_vnd:,} VND")          # 1,385,000 VND
```

Vì ngày trong ví dụ được viết thống nhất theo dạng `YYYY-MM-DD`, so sánh chuỗi cho kết quả đúng thứ tự ngày. Với dữ liệu thực, cần chuyển cột ngày thành kiểu ngày/giờ và xác nhận múi giờ cùng thời điểm chốt báo cáo.

## Tự đánh giá sau khi làm bài

Tự chấm **1 điểm cho mỗi tiêu chí** dưới đây:

| Tiêu chí | Điều kiện đạt |
|:--|:--|
| Hiểu cấp độ dữ liệu | Biết mỗi hàng là một dòng sản phẩm và vẫn cộng đủ hai dòng của `O001` và `O008`. |
| Lọc đúng thời gian | Giữ cả 01/11 và 07/11, loại 31/10 và 08/11. |
| Lọc đúng trạng thái | Chỉ lấy `Hoàn tất`, không cộng đơn đã hủy, đang xử lý hoặc hoàn tiền. |
| Tính đúng số tiền | Dùng `số lượng × đơn giá − giảm giá dòng`, giữ đúng đơn vị. |
| Diễn giải được kết quả | Nêu **1.385.000 đồng** và quy ước nghiệp vụ đi kèm. |

Nếu đạt **5/5**, bạn đã có nền tảng ban đầu để chuyển một câu hỏi kinh doanh thành phép tính có thể tái lập. Nếu chưa đạt, xác định tiêu chí còn thiếu và thử tính lại **trước khi xem đáp án**. Trong những bài phân tích tiếp theo, cùng cách tư duy này sẽ được dùng để xác định KPI, kiểm tra chất lượng dữ liệu, phân nhóm và đưa ra kết luận có bằng chứng.

### Những lỗi dễ gặp

- **Cộng mọi dòng trong kỳ:** làm doanh thu bị đội lên vì gồm cả đơn hủy, đang xử lý và đã hoàn tiền.
- **Chỉ giữ một dòng mỗi mã đơn:** làm thiếu doanh thu ở các đơn có nhiều sản phẩm.
- **Quên giảm giá hoặc giảm giá theo từng sản phẩm:** làm sai công thức vì mức giảm trong bảng áp dụng một lần cho cả dòng.
- **Không ghi kỳ, đơn vị hoặc trạng thái được tính:** khiến người khác không thể xác nhận ý nghĩa con số dù phép cộng chính xác.

**Ghi nhớ:** Một kết quả phân tích đáng tin cậy bắt đầu từ định nghĩa chỉ số, bộ lọc, cấp độ dữ liệu và phép tính rõ ràng; công cụ Python/R giúp lặp lại quy trình nhưng không thay thế những quyết định nghiệp vụ đó.
