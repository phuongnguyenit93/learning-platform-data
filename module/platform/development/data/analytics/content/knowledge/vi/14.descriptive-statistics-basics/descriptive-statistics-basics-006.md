# Phân tích tỷ trọng, đóng góp và mức độ tập trung

> **Chương:** Thống kê mô tả cơ bản  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu. Dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** tính và diễn giải tỷ trọng của từng nhóm trong tổng thể; phân biệt đóng góp vào **quy mô hiện tại** với đóng góp vào **biến động qua hai kỳ**; đo mức độ tập trung bằng CRk, HHI và biểu đồ Pareto; nhận biết sai lầm về mẫu số, trọng số và giới hạn của thống kê mô tả.

## 1. Ba câu hỏi kinh doanh dễ bị nhầm với nhau

Nhà quản lý có bảng doanh thu theo nhóm sản phẩm. Ba câu hỏi sau nghe gần giống nhưng yêu cầu những phép tính khác nhau:

1. **Tỷ trọng:** “Tháng 11, nhóm A chiếm bao nhiêu phần trăm doanh thu toàn bộ?”
2. **Đóng góp biến động:** “Từ tháng 10 sang tháng 11, nhóm nào làm doanh thu tăng, nhóm nào kéo giảm và mỗi nhóm góp bao nhiêu vào mức thay đổi?”
3. **Mức độ tập trung:** “Doanh nghiệp đang phụ thuộc vào một vài nhóm lớn hay doanh thu phân bố tương đối đều?”

Ví dụ, nhóm A có thể chiếm **40% doanh thu tháng 11** nhưng đóng góp **+8 điểm phần trăm** vào mức tăng trưởng tổng tính trên doanh thu tháng 10. Hai con số không cùng mẫu số và **không thể thay thế cho nhau**.

| Khái niệm | Đơn vị thường thấy | Mẫu số/phép tính | Điều cần chú ý |
|:--|:--|:--|:--|
| **Tỷ trọng quy mô** (*share*) | % | Doanh thu nhóm / tổng doanh thu **cùng kỳ**. | Định nghĩa tổng thể và bảo đảm các nhóm không bị cộng trùng. |
| **Thay đổi tuyệt đối** (*delta*) | VND, triệu VND | Doanh thu kỳ sau − kỳ trước. | Có thể âm, bằng 0 hoặc dương. |
| **Đóng góp vào tốc độ tăng trưởng** | **Điểm phần trăm** của doanh thu kỳ gốc | Chênh lệch doanh thu nhóm / **tổng doanh thu kỳ trước** × 100. | Các đóng góp có dấu cộng lại thành tốc độ tăng trưởng gộp, nếu nhóm đủ và cùng phạm vi. |
| **Đóng góp vào thay đổi ròng** | % của **chênh lệch toàn bộ** | Chênh lệch nhóm / chênh lệch tổng. | Không xác định khi chênh lệch tổng bằng 0; có thể âm hoặc trên 100%. |
| **Mức độ tập trung** | CRk (%), HHI (0–1 hoặc 0–10.000) | Từ **phân bố tỷ trọng** của các nhóm. | Cần so sánh trên cùng định nghĩa nhóm và kỳ báo cáo. |

**Đặc biệt:** “doanh thu nhiều nhất” không đồng nghĩa “tăng trưởng mạnh nhất”, “đóng góp vào tăng trưởng lớn nhất” càng không tự có nghĩa “lợi nhuận lớn nhất”. Muốn phân tích lợi nhuận hoặc tỷ suất lợi nhuận phải có thêm dữ liệu chi phí thích hợp.

## 2. Chuẩn hóa dữ liệu và định nghĩa tổng thể

**Tình huống giả định:** một doanh nghiệp bán hàng thuộc sáu **nhóm sản phẩm loại trừ nhau**, ký hiệu A đến F. Nhóm kinh doanh muốn so hai tháng đã chốt sổ: **10/2026** và **11/2026**.

Hợp đồng dữ liệu dùng trong bài:

- Mỗi dòng là **một nhóm sản phẩm**, với hai cột là **doanh thu thuần đã được xác nhận** trong tháng 10 và tháng 11. Đây là **bảng tổng hợp ở grain nhóm × kỳ**, không phải bảng từng đơn hàng.
- Sáu nhóm A–F là danh mục **đầy đủ, không giao nhau** trong cả hai kỳ. Không có giao dịch bị thiếu, phân loại “Khác” ẩn, nhóm được đổi tên hoặc khoản doanh thu bị phân vào nhiều nhóm.
- Doanh thu đều tính bằng **triệu VND**, không âm; hai kỳ có cùng quy tắc ghi nhận, xử lý hoàn tiền và múi giờ báo cáo.
- Doanh thu kỳ gốc lớn hơn 0, nên tỷ lệ tăng trưởng theo doanh thu kỳ trước có mẫu số hợp lệ.
- Đây là **dữ liệu học tập tự tạo**, không phải số liệu thực của bất kỳ doanh nghiệp nào.

| Nhóm sản phẩm | Doanh thu 10/2026 (triệu VND) | Doanh thu 11/2026 (triệu VND) |
|:--|--:|--:|
| A | **320** | **400** |
| B | **240** | **300** |
| C | **180** | **150** |
| D | **120** | **100** |
| E | **80** | **40** |
| F | **60** | **10** |
| **Tổng** | **1.000** | **1.000** |

Đối soát trước khi tính:

```text
Tháng 10 = 320 + 240 + 180 + 120 + 80 + 60 = 1.000 triệu VND.
Tháng 11 = 400 + 300 + 150 + 100 + 40 + 10 = 1.000 triệu VND.
```

Doanh thu **toàn bộ không đổi** giữa hai tháng: `(1.000 − 1.000) / 1.000 = 0%`. Nhưng “tổng không đổi” **không có nghĩa** các nhóm cũng không đổi hoặc rủi ro phụ thuộc vào nhóm lớn không thay đổi.

## 3. Tỷ trọng: nhóm nào chiếm phần lớn doanh thu?

### 3.1. Công thức và kết quả

Với nhóm `i` trong tháng `t`:

\[
\text{Tỷ trọng}_{i,t} = \frac{R_{i,t}}{\sum_{j=1}^{k} R_{j,t}}\times100\%
\]

Trong đó `R` là doanh thu nhóm, còn mẫu số là **tổng doanh thu của đúng những nhóm thuộc phạm vi báo cáo cùng kỳ**.

| Nhóm | Tỷ trọng tháng 10 | Tỷ trọng tháng 11 | Thay đổi tỷ trọng |
|:--|--:|--:|--:|
| A | **32%** | **40%** | **+8 điểm %** |
| B | **24%** | **30%** | **+6 điểm %** |
| C | **18%** | **15%** | **−3 điểm %** |
| D | **12%** | **10%** | **−2 điểm %** |
| E | **8%** | **4%** | **−4 điểm %** |
| F | **6%** | **1%** | **−5 điểm %** |
| **Tổng** | **100%** | **100%** | **0 điểm %** |

Ví dụ, tỷ trọng A tháng 11 = `400/1.000 = 40%`; tháng 10 = `320/1.000 = 32%`. Tỷ trọng của A tăng **8 điểm phần trăm**, không nên viết “tăng 8%” nếu muốn phân biệt thay đổi **tương đối** với thay đổi **điểm phần trăm**.

**Lưu ý quan trọng:** tỷ trọng A tăng từ 32% lên 40%, tức tăng **25% tương đối so với tỷ trọng cũ** (`8/32`). Doanh thu A cũng tình cờ tăng 25% (`80/320`) vì **tổng doanh thu hai kỳ bằng nhau**; trong dữ liệu có tổng tăng hoặc giảm, hai tỷ lệ này thường khác nhau.

### 3.2. Tỷ trọng doanh thu khác tỷ trọng đơn hàng

Nếu nhóm A chiếm 40% **tiền** nhưng chỉ 15% **đơn hàng**, điều đó có thể phản ánh giá trị đơn bình quân cao hơn các nhóm còn lại. Tuy nhiên muốn kiểm tra, phải có **số đơn và quy tắc phân bổ đơn cho nhóm**. Không thể suy ra tỷ trọng theo đơn chỉ từ bảng tiền.

Một đơn chứa nhiều nhóm sản phẩm có thể gây lỗi nếu gán toàn bộ doanh thu đơn cho mỗi nhóm: tổng sau phân loại vượt doanh thu gốc. Với dữ liệu chi tiết, phải dùng **doanh thu dòng hàng được gán đúng một nhóm** hoặc một quy tắc phân bổ đã xác nhận trước khi tính share.

## 4. Đóng góp: vì sao tổng đứng yên dù nhóm lớn tăng mạnh?

### 4.1. Biến động tuyệt đối và tốc độ tăng của từng nhóm

```text
Chênh lệch nhóm = doanh thu tháng 11 − doanh thu tháng 10.
Tăng trưởng của nhóm (%) = chênh lệch nhóm / doanh thu tháng 10 của nhóm × 100.
```

| Nhóm | Chênh lệch (triệu VND) | Tăng trưởng riêng của nhóm | Đóng góp vào tăng trưởng toàn bộ, theo **tổng tháng 10** |
|:--|--:|--:|--:|
| A | **+80** | **+25,00%** | **+8 điểm %** |
| B | **+60** | **+25,00%** | **+6 điểm %** |
| C | **−30** | **−16,67%** | **−3 điểm %** |
| D | **−20** | **−16,67%** | **−2 điểm %** |
| E | **−40** | **−50,00%** | **−4 điểm %** |
| F | **−50** | **−83,33%** | **−5 điểm %** |
| **Tổng** | **0** | **0% của tổng** | **0 điểm %** |

Đối soát:

```text
Phần tăng của A và B       = +80 + 60 = +140 triệu VND.
Phần giảm của C, D, E và F = −30 −20 −40 −50 = −140 triệu VND.
Thay đổi ròng              = +140 − 140 = 0 triệu VND.

Các đóng góp tính trên doanh thu tháng 10
= +8 + 6 − 3 − 2 − 4 − 5
= 0 điểm phần trăm tăng trưởng toàn bộ.
```

Doanh thu toàn bộ không đổi là **kết quả của hai chuyển động đối nghịch cùng độ lớn**, không phải tín hiệu mọi nhóm ổn định.

### 4.2. Ba cách nói “đóng góp” có mẫu số khác nhau

Với nhóm A:

1. **Đóng góp vào quy mô hiện tại:** A chiếm **400/1.000 = 40%** doanh thu tháng 11.
2. **Đóng góp vào tốc độ tăng trưởng tổng:** tăng **80/1.000 = +8 điểm phần trăm**, lấy **tổng doanh thu tháng 10** làm mẫu số.
3. **Tỷ trọng trong tổng phần tăng dương:** A góp **80/140 ≈ 57,14%** của **140 triệu VND tăng thêm ở những nhóm có chênh lệch dương**. B góp **60/140 ≈ 42,86%**. Đây là cơ cấu của **phần tăng dương**, không phải tỷ trọng doanh thu hoặc đóng góp vào tăng trưởng ròng.

Đối với các nhóm giảm, tổng độ lớn phần giảm là **140 triệu VND**: C chiếm `30/140 ≈ 21,43%`, D `20/140 ≈ 14,29%`, E `40/140 ≈ 28,57%` và F `50/140 ≈ 35,71%` của **phần giảm xét theo trị tuyệt đối**.

**Không thể** tính “phần trăm đóng góp vào **thay đổi ròng**” bằng `80/0` cho A: khi thay đổi toàn bộ bằng 0, phép chia ấy **không xác định**. Không thay mẫu số 0 bằng một số nhỏ tùy tiện để tạo tỷ lệ rất lớn. Nên báo **triệu VND chênh lệch**, **điểm phần trăm theo doanh thu kỳ gốc** và **phần tăng/giảm gộp riêng**.

### 4.3. Nếu thay đổi toàn bộ khác 0 thì sao?

Giả sử trong **một tình huống độc lập** chỉ có hai bộ phận: X tăng **60 triệu**, Y giảm **20 triệu**; cả doanh nghiệp tăng ròng **40 triệu**. Nếu định nghĩa đóng góp vào mức thay đổi ròng là `delta_i / delta_total` thì:

```text
X: +60 / +40 = +150%.
Y: −20 / +40 = −50%.
Tổng đóng góp vào thay đổi ròng = 100%.
```

Một đóng góp lớn hơn 100% **không nhất thiết sai** nếu có thành phần đóng góp ngược dấu. Nhưng báo cáo phải ghi rõ đó là **tỷ trọng trong thay đổi ròng**, không phải tỷ trọng doanh thu. Khi tổng thay đổi bằng 0, chỉ số này không có nghĩa.

## 5. Mức độ tập trung: doanh thu phụ thuộc vào vài nhóm đến đâu?

Tỷ trọng cho biết cấu trúc từng nhóm; chỉ số tập trung gói cấu trúc đó thành một vài số để **theo dõi sự thay đổi**. Không nên dùng một chỉ số đơn độc để đánh giá toàn bộ rủi ro kinh doanh.

### 5.1. CRk — tổng tỷ trọng của k nhóm lớn nhất

**Concentration Ratio** ở mức `k` là tổng tỷ trọng của **k nhóm có doanh thu cao nhất trong đúng kỳ được xét**.

```text
CR2 tháng 10 = 32% + 24% = 56%.
CR2 tháng 11 = 40% + 30% = 70%.
Mức thay đổi CR2 = +14 điểm phần trăm.

CR3 tháng 10 = 32% + 24% + 18% = 74%.
CR3 tháng 11 = 40% + 30% + 15% = 85%.
Mức thay đổi CR3 = +11 điểm phần trăm.
```

| Chỉ số | Tháng 10 | Tháng 11 | Chênh lệch |
|:--|--:|--:|--:|
| **CR1** — nhóm lớn nhất | 32% | 40% | **+8 điểm %** |
| **CR2** — hai nhóm lớn nhất | 56% | 70% | **+14 điểm %** |
| **CR3** — ba nhóm lớn nhất | 74% | 85% | **+11 điểm %** |

Tháng 11, **A và B** tạo ra **70% doanh thu**, dù chúng chỉ là **2/6 = 33,33% số nhóm**. Ba nhóm A, B và C tạo ra **85% doanh thu**, tương ứng **3/6 = 50% số nhóm**.

Khi có nhiều nhóm cùng doanh thu tại vị trí cắt `k`, **CRk vẫn có cùng giá trị** nếu chỉ thay đổi thứ tự giữa các nhóm có tỷ trọng bằng nhau, nhưng **danh sách tên** “top k” có thể khác; phải nói rõ quy tắc xử lý hòa. Chỉ số CR2 không nói 70% đó chia đều 35–35 hay lệch 60–10.

### 5.2. HHI — dùng toàn bộ tỷ trọng, không chỉ top k

**Herfindahl–Hirschman Index (HHI)** là tổng **bình phương tỷ trọng** của tất cả nhóm:

\[
\mathrm{HHI}=\sum_{i=1}^{k}s_i^2
\]

Trong đó `s_i` là tỷ trọng theo **đơn vị từ 0 đến 1**, và tổng các `s_i` bằng 1. Nếu dùng tỷ trọng theo phần trăm từ 0 đến 100, giá trị HHI sẽ ở thang **0 đến 10.000**; không được trộn hai thang khi so sánh.

**Tháng 10:**

```text
HHI (0–1)
= 0,32² + 0,24² + 0,18² + 0,12² + 0,08² + 0,06²
= 0,1024 + 0,0576 + 0,0324 + 0,0144 + 0,0064 + 0,0036
= 0,2168.

Thang 0–10.000: 2.168.
```

**Tháng 11:**

```text
HHI (0–1)
= 0,40² + 0,30² + 0,15² + 0,10² + 0,04² + 0,01²
= 0,1600 + 0,0900 + 0,0225 + 0,0100 + 0,0016 + 0,0001
= 0,2842.

Thang 0–10.000: 2.842.
HHI tăng 0,0674 điểm ở thang 0–1, hay tăng 674 điểm ở thang 0–10.000.
```

| Chỉ số | Tháng 10 | Tháng 11 | Diễn giải |
|:--|--:|--:|:--|
| HHI 0–1 | **0,2168** | **0,2842** | Doanh thu tập trung hơn vào vài nhóm ở tháng 11. |
| HHI 0–10.000 | **2.168** | **2.842** | Cùng chỉ số, chỉ đổi thang bằng cách nhân 10.000. |
| `1/HHI` (số nhóm cân bằng tương đương, xấp xỉ) | **4,61** | **3,52** | Đo mức đa dạng hiệu dụng; **không phải** số nhóm thực, vốn luôn là 6 trong mẫu. |

Với đúng `k` nhóm có tỷ trọng dương và tổng bằng 1, HHI nhỏ nhất khi các nhóm bằng nhau (`1/k`) và lớn dần khi một nhóm chiếm phần lớn. Giá trị `1/HHI` là phép diễn giải hỗ trợ, không thay thế cấu trúc tỷ trọng chi tiết.

**Quan trọng:** ở đây HHI chỉ đo **mức độ tập trung doanh thu trong danh mục sản phẩm**. Không nên lấy ngưỡng HHI từ một lĩnh vực pháp lý/cạnh tranh rồi áp tùy tiện để kết luận doanh nghiệp này “nguy hiểm” hay thị trường “độc quyền”. Rủi ro cần thêm thông tin như biên lợi nhuận, tính tương quan giữa các nhóm, khách hàng lớn, nguồn cung, tính thay thế sản phẩm và mục tiêu đa dạng hóa.

### 5.3. CRk và HHI bổ sung cho nhau

- **CR2/CR3** dễ giải thích bằng câu “mấy nhóm lớn nhất tạo ra bao nhiêu phần trăm”.
- **HHI** nhạy với **toàn bộ phân bố** và mức bất cân bằng giữa các nhóm, kể cả trường hợp CR2 không đổi.
- Muốn so giữa kỳ phải dùng **cùng đơn vị, cùng định nghĩa nhóm và phạm vi ghi nhận**. Nếu tháng 11 tách A thành A1/A2 thì HHI có thể giảm chỉ vì đổi taxonomy, dù bản chất kinh doanh không đổi.

Một doanh nghiệp có **ít nhóm** cũng có HHI tối thiểu cao hơn doanh nghiệp có nhiều nhóm; đừng so tuyệt đối mà không nhắc số nhóm và cấu trúc phân loại.

## 6. Biểu đồ Pareto và tỷ trọng tích lũy

Để xác định bao nhiêu nhóm tạo nên phần lớn doanh thu, sắp **giảm dần theo doanh thu tháng 11**, rồi cộng dồn tỷ trọng.

| Thứ tự tháng 11 | Nhóm | Doanh thu (triệu VND) | Tỷ trọng | Tỷ trọng cộng dồn |
|--:|:--|--:|--:|--:|
| 1 | A | 400 | 40% | **40%** |
| 2 | B | 300 | 30% | **70%** |
| 3 | C | 150 | 15% | **85%** |
| 4 | D | 100 | 10% | **95%** |
| 5 | E | 40 | 4% | **99%** |
| 6 | F | 10 | 1% | **100%** |

Đường cộng dồn vượt ngưỡng **80% lần đầu ở nhóm thứ ba**: cần A, B, C để bao phủ **85% doanh thu**. Nghĩa là **3/6 = 50% số nhóm** tạo ít nhất 80% tiền trong mẫu này.

**Không nên gọi đây là “quy tắc 80/20 đã được chứng minh”.** Nguyên tắc Pareto 80/20 là một mẫu hình hay được nhắc tới, **không phải quy luật bắt buộc**. Ở đây thực tế là **50% nhóm tạo 85% doanh thu**, không phải 20% nhóm tạo 80%.

Biểu đồ Pareto nên có:

1. Các cột doanh thu **sắp giảm dần** theo một kỳ đã chọn.
2. Đường tỷ trọng **cộng dồn** tính trên cùng mẫu số và đơn vị.
3. Nhãn tổng số nhóm, ngưỡng quan tâm (nếu có) và ghi rõ **tháng phân tích**.

Không cộng dồn tỷ trọng tháng 10 theo **thứ tự tháng 11** rồi gọi đó là đường Pareto của tháng 10 nếu các thứ hạng khác nhau; phải xác nhận mình đang so **cùng danh mục cố định** hay **top nhóm của từng kỳ**.

## 7. Ví dụ thực hành với Python/pandas

Đoạn Python sau tạo **đúng sáu dòng dữ liệu minh họa**; nó có các phép kiểm tra để người học đối chiếu kết quả khi chạy trong môi trường có `pandas`. Đây là **mã mẫu**, không phải bằng chứng đã chạy trên dữ liệu thực.

```python
import pandas as pd
from math import isclose

# Một dòng = một nhóm sản phẩm có doanh thu theo hai kỳ.
df = pd.DataFrame(
    [
        ("A", 320, 400),
        ("B", 240, 300),
        ("C", 180, 150),
        ("D", 120, 100),
        ("E", 80, 40),
        ("F", 60, 10),
    ],
    columns=["product_group", "rev_oct_m", "rev_nov_m"],
)

# 1. Chốt grain, đơn vị và dữ liệu đầu vào.
assert len(df) == 6
assert df["product_group"].is_unique
assert df[["rev_oct_m", "rev_nov_m"]].notna().all().all()
assert df[["rev_oct_m", "rev_nov_m"]].ge(0).all().all()

oct_total = int(df["rev_oct_m"].sum())
nov_total = int(df["rev_nov_m"].sum())
assert oct_total == 1000
assert nov_total == 1000

# 2. Tỷ trọng theo đúng tổng của từng tháng.
df["share_oct"] = df["rev_oct_m"] / oct_total
df["share_nov"] = df["rev_nov_m"] / nov_total
df["share_change_pp"] = (
    (df["share_nov"] - df["share_oct"]) * 100
)
assert isclose(df["share_oct"].sum(), 1.0)
assert isclose(df["share_nov"].sum(), 1.0)
assert isclose(df["share_change_pp"].sum(), 0.0, abs_tol=1e-10)

# 3. Thay đổi tuyệt đối và đóng góp vào tăng trưởng toàn bộ.
df["delta_m"] = df["rev_nov_m"] - df["rev_oct_m"]
df["growth_pct"] = 100 * df["delta_m"] / df["rev_oct_m"]
df["growth_contribution_pp"] = 100 * df["delta_m"] / oct_total

positive_change = int(df["delta_m"].clip(lower=0).sum())
negative_magnitude = int(-df["delta_m"].clip(upper=0).sum())
net_change = int(df["delta_m"].sum())
assert positive_change == 140
assert negative_magnitude == 140
assert net_change == nov_total - oct_total == 0
assert isclose(df["growth_contribution_pp"].sum(), 0.0)

# Không tính delta_i / net_change vì net_change = 0.
df["share_of_positive_change"] = pd.NA
pos = df["delta_m"] > 0
df.loc[pos, "share_of_positive_change"] = (
    df.loc[pos, "delta_m"] / positive_change
)

# 4. CRk và HHI: trong từng kỳ, dùng toàn bộ nhóm như nhau.
def concentration(shares):
    ranked = shares.sort_values(ascending=False)
    return {
        "CR2": float(ranked.head(2).sum()),
        "CR3": float(ranked.head(3).sum()),
        "HHI": float((shares ** 2).sum()),
    }

oct_metrics = concentration(df["share_oct"])
nov_metrics = concentration(df["share_nov"])
assert isclose(oct_metrics["CR2"], 0.56)
assert isclose(nov_metrics["CR2"], 0.70)
assert isclose(oct_metrics["CR3"], 0.74)
assert isclose(nov_metrics["CR3"], 0.85)
assert isclose(oct_metrics["HHI"], 0.2168)
assert isclose(nov_metrics["HHI"], 0.2842)

# 5. Bảng Pareto tháng 11: giảm dần và tính cộng dồn.
pareto = df.sort_values(
    ["rev_nov_m", "product_group"],
    ascending=[False, True],
).copy()
pareto["cumulative_share"] = pareto["share_nov"].cumsum()
assert pareto["product_group"].tolist() == list("ABCDEF")
assert isclose(pareto.iloc[2]["cumulative_share"], 0.85)
assert isclose(pareto.iloc[-1]["cumulative_share"], 1.0)

print(df[[
    "product_group", "share_oct", "share_nov",
    "delta_m", "growth_pct", "growth_contribution_pp",
]])
print("CRk/HHI tháng 10:", oct_metrics)
print("CRk/HHI tháng 11:", nov_metrics)
print(pareto[["product_group", "share_nov", "cumulative_share"]])
```

**Cách kiểm chứng mã:**

- Hai tổng doanh thu **phải đều bằng 1.000 triệu VND**; tổng các tỷ trọng trong mỗi kỳ **phải bằng 1** (cho phép sai số dấu phẩy động rất nhỏ).
- `net_change = 0` nhưng `positive_change = negative_magnitude = 140`. Không được kết luận từ 0 rằng các nhóm không đổi.
- `growth_contribution_pp` lấy `oct_total` làm mẫu số; tổng chỉ số này bằng **0 điểm phần trăm**, tương đương tăng trưởng chung.
- `CR2`, `CR3` và `HHI` phải khớp phép tính tay ở mục 5; bảng Pareto kết thúc ở **100%**, không tăng vượt 100%.

### 7.1. Trực quan hóa cơ cấu doanh thu

Có thể vẽ **hai biểu đồ cột độc lập** cho cơ cấu từng tháng, hoặc biểu đồ nhóm với hai cột cho từng nhóm, để thấy phần dịch chuyển từ C–F sang A/B.

```python
import matplotlib.pyplot as plt

plot_df = df.set_index("product_group")
ax = (100 * plot_df[["share_oct", "share_nov"]]).plot(
    kind="bar",
    title="Tỷ trọng doanh thu theo nhóm sản phẩm",
)
ax.set_xlabel("Nhóm sản phẩm")
ax.set_ylabel("Tỷ trọng doanh thu (%)")
ax.legend(["Tháng 10/2026", "Tháng 11/2026"])
plt.xticks(rotation=0)
plt.tight_layout()
plt.show()
```

Biểu đồ **tỷ trọng** cần đọc kèm **biểu đồ số tiền tuyệt đối** hoặc bảng tiền. Khi tổng doanh thu qua hai kỳ khác nhau, một nhóm có tỷ trọng giảm vẫn có thể tăng tiền thực; chỉ nhìn phần trăm không đủ để đánh giá đóng góp tăng trưởng.

## 8. Sai lầm thường gặp khi báo cáo tỷ trọng và tập trung

| Sai lầm | Hệ quả | Biện pháp kiểm soát |
|:--|:--|:--|
| Không chốt tổng thể, kênh, khu vực hoặc kỳ | Tỷ trọng mỗi nhóm dùng mẫu số khác nhau nên không cộng được 100%. | Định nghĩa mẫu số, lọc dữ liệu và đối soát tổng. |
| Một giao dịch thuộc nhiều nhóm nhưng cộng toàn bộ tiền vào từng nhóm | Tổng các nhóm cao hơn doanh thu thật. | Đưa tiền về grain dòng hàng hoặc phân bổ không trùng theo hợp đồng. |
| Lấy trung bình không trọng số của các tỷ lệ cửa hàng | Có thể khác tỷ lệ doanh thu gộp khi quy mô cửa hàng khác nhau. | Cộng tử số và mẫu số trước khi chia; dùng trọng số phù hợp. |
| Gọi thay đổi `40% − 32%` là “tăng 8%” | Nhầm **điểm phần trăm** và **phần trăm tương đối**. | Ghi “+8 điểm phần trăm”; nếu muốn phần trăm tương đối, nêu mẫu số 32%. |
| Chia `delta_i` cho `delta_total = 0` | Tỷ lệ vô nghĩa hoặc lỗi chia 0. | Báo chênh lệch tuyệt đối và đóng góp trên tổng kỳ gốc. |
| Dùng doanh thu để kết luận nhóm đóng góp lợi nhuận nhiều nhất | Bỏ qua chi phí/biên lợi nhuận. | Tách doanh thu với lợi nhuận, dùng KPI đúng mục tiêu. |
| So HHI khi thay đổi taxonomy nhóm | Chỉ số thay đổi do tách/gộp nhóm chứ không hẳn do hoạt động kinh doanh. | Dùng danh mục thống nhất hoặc lập bảng đối chiếu phân loại. |
| Trộn HHI thang 0–1 và 0–10.000 | Đánh giá sai mức chênh tới 10.000 lần. | Nêu rõ thang và cách chuyển đổi. |
| Cho rằng doanh thu tập trung cao luôn xấu | Có thể phụ thuộc chiến lược, biên lợi nhuận, khả năng thay thế và biến động nhu cầu. | Xem thêm rủi ro, đơn hàng, lợi nhuận, xu hướng và kịch bản. |
| Khẳng định 80/20 từ một biểu đồ chưa kiểm tra | Dán nhãn quy luật không đúng với dữ liệu. | Đọc tỷ trọng tích lũy thực tế và số nhóm cần đạt ngưỡng. |

### Tỷ trọng và đóng góp khác với tác động nhân quả

Một nhóm tăng **80 triệu VND** không có nghĩa một chiến dịch quảng cáo đã **gây ra** toàn bộ mức tăng ấy. Mức thay đổi mô tả có thể chịu ảnh hưởng mùa vụ, giá, cơ cấu sản phẩm, các lần ghi nhận muộn hoặc thay đổi danh mục. Muốn đưa ra khuyến nghị đầu tư dựa trên quan hệ nguyên nhân, cần kế hoạch thử nghiệm hoặc phương pháp phân tích nhân quả phù hợp, không chỉ bảng phân rã tăng trưởng.

## 9. Quy trình trình bày kết quả cho người ra quyết định

Một trang phân tích ngắn nhưng đầy đủ có thể đi theo thứ tự:

1. **Phạm vi và nguồn:** hai tháng đã chốt, doanh thu thuần triệu VND, danh mục A–F nhất quán.
2. **Tổng thể:** cả hai kỳ đều **1.000 triệu VND**; tăng trưởng ròng **0%**.
3. **Động lực biến động:** A/B tăng tổng **140 triệu**, C–F giảm tổng **140 triệu**, triệt tiêu nhau.
4. **Dịch chuyển cơ cấu:** tỷ trọng A/B từ **56% lên 70%**, tăng **14 điểm phần trăm**.
5. **Tập trung:** CR3 từ **74% lên 85%** và HHI từ **2.168 lên 2.842** trên thang 0–10.000.
6. **Hệ quả cần điều tra:** doanh nghiệp ngày càng phụ thuộc doanh thu vào A/B; nên theo dõi tính ổn định của nhu cầu, biên lợi nhuận, nguyên nhân C–F giảm và rủi ro danh mục.
7. **Giới hạn:** những chỉ số là **mô tả**, chưa chứng minh yếu tố nào gây ra biến động; không tự suy ra lợi nhuận hay mức rủi ro tài chính khi thiếu dữ liệu bổ sung.

Đây là cách DATA_ANALYTICS chuyển một bảng nhiều dòng thành **những phát hiện có thể đối soát**. Khi cần kiểm định giả thuyết, phân khúc hoặc dự báo, bước tiếp theo là đặt giả thuyết có thể kiểm tra, bổ sung thời gian/dữ liệu liên quan và dùng Python hoặc R theo kế hoạch thích hợp.

## 10. Bài tập tự kiểm tra

**Tình huống độc lập:** một doanh nghiệp khác có bốn nhóm sản phẩm, doanh thu đơn vị **triệu VND**. Hai kỳ sử dụng cùng định nghĩa doanh thu và nhóm không giao nhau:

| Nhóm | Kỳ trước | Kỳ này |
|:--|--:|--:|
| P | 200 | 150 |
| Q | 100 | 150 |
| R | 100 | 100 |
| S | 100 | 100 |
| **Tổng** | **500** | **500** |

Hãy tự trả lời trước khi đọc đáp án:

1. Tính tỷ trọng của P/Q/R/S **ở cả hai kỳ** và chỉ ra nhóm nào thay đổi tỷ trọng.
2. Tính thay đổi doanh thu tuyệt đối của từng nhóm, tăng trưởng tổng và đóng góp của mỗi nhóm vào tốc độ tăng trưởng tổng theo doanh thu kỳ trước.
3. Tính **CR2** cho cả hai kỳ. Khi có các nhóm cùng doanh thu, có cần cố định quy tắc xếp tên top 2 không?
4. Tính **HHI** trên thang 0–1 và 0–10.000 ở cả hai kỳ. Tập trung tăng hay giảm?
5. Vì sao trường hợp **CR2 không đổi nhưng HHI thay đổi** không mâu thuẫn? Được dùng dữ liệu này để kết luận lợi nhuận tăng không?

### Đáp án tự đối chiếu

**1. Tỷ trọng:**

| Nhóm | Kỳ trước | Kỳ này | Thay đổi |
|:--|--:|--:|--:|
| P | 40% | 30% | −10 điểm % |
| Q | 20% | 30% | +10 điểm % |
| R | 20% | 20% | 0 điểm % |
| S | 20% | 20% | 0 điểm % |

**2. Biến động và đóng góp:** P giảm **50 triệu**, Q tăng **50 triệu**, R/S không đổi; doanh thu tổng **500 → 500**, tăng trưởng ròng **0%**. Theo mẫu số **500 triệu kỳ trước**, đóng góp P **−10 điểm phần trăm**, Q **+10 điểm phần trăm**, R/S **0**. Không được tính `delta_i/delta_total` khi tổng thay đổi bằng 0.

**3. CR2:** kỳ trước `(200+100)/500 = 60%`; kỳ này `(150+150)/500 = 60%`. Khi kỳ trước Q/R/S cùng có 100, tên nhóm đứng vị trí thứ hai có thể được chọn theo quy tắc sắp xếp nhất quán, nhưng **giá trị CR2 vẫn 60%**.

**4. HHI:**

```text
HHI kỳ trước = 0,40² + 0,20² + 0,20² + 0,20²
             = 0,16 + 0,04 + 0,04 + 0,04
             = 0,28 = 2.800 trên thang 0–10.000.

HHI kỳ này  = 0,30² + 0,30² + 0,20² + 0,20²
             = 0,09 + 0,09 + 0,04 + 0,04
             = 0,26 = 2.600 trên thang 0–10.000.
```

Mức tập trung **giảm 200 điểm HHI** ở thang 0–10.000, dù **CR2 không đổi**.

**5. Giải thích:** CR2 chỉ quan tâm **tổng tỷ trọng của hai nhóm lớn nhất**, trong khi HHI dùng bình phương **mọi tỷ trọng** và nhạy với độ lệch giữa các nhóm. Kỳ này P/Q cân bằng hơn (30%/30%) so với kỳ trước (40%/20%). Không có dữ liệu chi phí hoặc biên lợi nhuận nên **không thể kết luận lợi nhuận tăng**.

## 11. Checklist trước khi công bố phân tích

- [ ] Đã chốt **thời gian, chỉ số tiền, đơn vị, grain, tổng thể và quy tắc phân loại**.
- [ ] Đã kiểm tra **tổng nhóm bằng tổng toàn bộ**, không cộng trùng hoặc bỏ sót nhóm.
- [ ] Đã báo rõ **tỷ trọng kỳ hiện tại** khác **đóng góp vào thay đổi**.
- [ ] Đã dùng **triệu VND**, **%** và **điểm phần trăm** đúng ngữ cảnh.
- [ ] Khi biến động ròng bằng 0, đã tránh chia cho 0 và mô tả **phần tăng dương/phần giảm âm** riêng.
- [ ] Đã tính CRk và HHI trên **cùng danh mục, cùng phạm vi** và ghi rõ thang HHI.
- [ ] Đã đối chiếu các tỷ trọng cộng dồn đến **100%** trong bảng Pareto.
- [ ] Đã nêu **giới hạn thống kê mô tả**, không nhầm doanh thu với lợi nhuận hoặc tương quan với nhân quả.

**Ghi nhớ:** Tỷ trọng trả lời **“ai đang chiếm bao nhiêu phần?”**; đóng góp biến động trả lời **“ai kéo tổng tăng hoặc giảm?”**; mức độ tập trung trả lời **“tổng thể đang phụ thuộc vào bao nhiêu nhóm?”**. Ba góc nhìn bổ sung cho nhau, không thay thế nhau. Một kết quả DATA_ANALYTICS đáng tin phải có **mẫu số rõ, đối soát tổng chính xác và cách diễn giải phù hợp với câu hỏi kinh doanh** trước khi chuyển sang kiểm định, phân khúc, thử nghiệm hoặc dự báo bằng Python/R.
