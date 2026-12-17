# So sánh tỷ lệ trên tổng với trung bình tỷ lệ của các cửa hàng khác quy mô

> **Chương:** Chỉ số và KPI  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** phân biệt tỷ lệ tính trên toàn bộ dữ liệu với trung bình tỷ lệ theo cửa hàng; chọn đúng cách tổng hợp dựa trên câu hỏi kinh doanh; kiểm tra ảnh hưởng của quy mô và cơ cấu cửa hàng.

## 1. Một KPI, hai cách tính và hai câu trả lời khác nhau

Giả sử người quản lý hỏi: **“Tỷ lệ chuyển đổi của toàn chuỗi cửa hàng trong tháng này là bao nhiêu?”** Nhân viên phân tích có tỷ lệ chuyển đổi của từng cửa hàng và phải tổng hợp thành một số duy nhất.

Có hai phép tính dễ bị nhầm:

1. **Tỷ lệ trên tổng (*pooled rate*):** lấy tổng số phiên mua hàng thành công chia cho tổng số phiên truy cập hợp lệ ở tất cả cửa hàng.
2. **Trung bình cộng tỷ lệ cửa hàng (*unweighted mean of store rates*):** tính tỷ lệ riêng cho mỗi cửa hàng rồi cộng các tỷ lệ đó và chia cho số cửa hàng.

Hai phép tính chỉ trùng nhau trong một số trường hợp, chẳng hạn khi tất cả cửa hàng có **mẫu số bằng nhau**. Khi quy mô chênh lệch lớn, việc lấy trung bình đơn giản có thể khiến cửa hàng nhỏ tác động lên kết quả ngang cửa hàng lớn.

**Nguyên tắc:** chọn phép tính theo **đối tượng mà KPI cần đại diện**. Nếu muốn xác suất chuyển đổi của một phiên được chọn từ tất cả phiên của chuỗi, dùng tỷ lệ trên tổng. Nếu muốn tỷ lệ chuyển đổi trung bình của **một cửa hàng được chọn với xác suất bằng nhau**, dùng trung bình tỷ lệ cửa hàng. Cả hai có ý nghĩa, nhưng trả lời hai câu hỏi khác nhau.

## 2. Tình huống minh họa: ba cửa hàng khác quy mô

Tất cả số liệu dưới đây là **giả định để học tập**, không phải số liệu của doanh nghiệp thực tế. Trong tháng 10/2026, hệ thống đo các **phiên truy cập** vào trang bán hàng của ba cửa hàng. Một phiên được tính là chuyển đổi nếu phát sinh **ít nhất một đơn hàng thành công** trong phiên; một phiên chỉ được tính một lần, kể cả khi có nhiều đơn.

| Cửa hàng | Phiên hợp lệ | Phiên có chuyển đổi | Tỷ lệ chuyển đổi từng cửa hàng |
|:--|--:|--:|--:|
| A — nhỏ | 80 | 16 | `16 / 80 = 20,00%` |
| B — vừa | 920 | 46 | `46 / 920 = 5,00%` |
| C — lớn | 4.000 | 160 | `160 / 4.000 = 4,00%` |
| **Toàn chuỗi** | **5.000** | **222** | **Cần chọn cách tổng hợp phù hợp** |

Để so sánh hợp lệ, ví dụ giả định mỗi phiên thuộc **đúng một cửa hàng**, các cửa hàng đo chuyển đổi theo cùng định nghĩa và thời gian báo cáo, không có phiên trùng khi gộp. Trong dữ liệu thực, những điều kiện đó phải được kiểm tra.

### Cách 1 — Tính tỷ lệ trên tổng

Gọi `n_i` là số phiên hợp lệ của cửa hàng `i`, `c_i` là số phiên có chuyển đổi. Tỷ lệ trên tổng là:

\[
R_{\text{chuỗi}} = \frac{\sum_i c_i}{\sum_i n_i}
= \frac{16+46+160}{80+920+4\,000}
= \frac{222}{5\,000} = 4{,}44\%.
\]

**Diễn giải:** Trong toàn bộ 5.000 phiên hợp lệ của chuỗi, có 222 phiên chuyển đổi; tỷ lệ chuyển đổi của các phiên trong tháng là **4,44%**.

### Cách 2 — Trung bình cộng tỷ lệ các cửa hàng

Gọi `r_i = c_i / n_i` là tỷ lệ của cửa hàng `i`. Trung bình cộng không trọng số là:

\[
\overline{r}_{\text{cửa hàng}}
= \frac{20{,}00\% + 5{,}00\% + 4{,}00\%}{3}
= 9{,}67\% \quad \text{(làm tròn)}.
\]

**Diễn giải:** Nếu coi **mỗi cửa hàng có một tiếng nói ngang nhau**, tỷ lệ chuyển đổi trung bình của ba cửa hàng là khoảng **9,67%**. Chỉ số này không mô tả tỷ lệ của tất cả phiên truy cập cộng lại.

| Câu hỏi cần trả lời | Chỉ số đúng theo câu hỏi | Kết quả |
|:--|:--|--:|
| Trong **tất cả phiên** của chuỗi, bao nhiêu phần trăm có chuyển đổi? | Tổng phiên chuyển đổi / tổng phiên hợp lệ | **4,44%** |
| Nếu chọn ngẫu nhiên **một cửa hàng** với xác suất bằng nhau, tỷ lệ chuyển đổi trung bình của cửa hàng là bao nhiêu? | Trung bình cộng các tỷ lệ cửa hàng | **9,67%** |

Chênh lệch là khoảng **5,23 điểm phần trăm** (`9,67 − 4,44` sau khi làm tròn), không phải 5,23%. Không dùng 9,67% để phát biểu rằng cứ 100 phiên trên toàn chuỗi thì gần 10 phiên chuyển đổi.

## 3. Vì sao tỷ lệ trên tổng thực chất là trung bình có trọng số?

Mỗi cửa hàng đóng góp số phiên khác nhau. Với `N = Σ n_i`, đặt trọng số `w_i = n_i / N`. Khi đó:

\[
R_{\text{chuỗi}}
= \frac{\sum_i c_i}{\sum_i n_i}
= \sum_i \left(\frac{n_i}{N}\right)r_i
= \sum_i w_i r_i.
\]

Trong ví dụ:

| Cửa hàng | Tỷ trọng số phiên (`w_i`) | Tỷ lệ của cửa hàng (`r_i`) | Đóng góp vào tỷ lệ chung |
|:--|--:|--:|--:|
| A | `80 / 5.000 = 1,6%` | 20,0% | `1,6% × 20,0% = 0,32 điểm %` |
| B | `920 / 5.000 = 18,4%` | 5,0% | `18,4% × 5,0% = 0,92 điểm %` |
| C | `4.000 / 5.000 = 80,0%` | 4,0% | `80,0% × 4,0% = 3,20 điểm %` |
| **Tổng** | **100%** | — | **4,44 điểm % = 4,44%** |

Cửa hàng A đạt tỷ lệ cao nhất nhưng chỉ có **1,6%** tổng phiên, nên không thể chi phối tỷ lệ chung. Trong trung bình không trọng số, cửa hàng A lại chiếm **1/3 trọng số**, tương đương cửa hàng C có 4.000 phiên.

> **Lưu ý:** Trọng số đúng cho *tỷ lệ chuyển đổi theo phiên* là **số phiên hợp lệ**. Không tự thay bằng doanh thu, số nhân viên, diện tích hoặc số cửa hàng nếu câu hỏi vẫn là tỷ lệ chuyển đổi của tất cả phiên. Mỗi chỉ số có mẫu số và đơn vị phân tích riêng.

### Điều kiện để hai cách cho cùng kết quả

Nếu mọi cửa hàng có số phiên bằng nhau `n_i = n`, khi đó `w_i = 1/k` với `k` cửa hàng, nên tỷ lệ gộp bằng trung bình cộng tỷ lệ các cửa hàng. Ngoài trường hợp mẫu số bằng nhau, hai kết quả **cũng có thể tình cờ trùng nhau**, ví dụ khi mọi cửa hàng có cùng tỷ lệ chuyển đổi; không thể suy từ hai số trùng nhau rằng quy mô các cửa hàng bằng nhau.

## 4. Chọn KPI theo quyết định kinh doanh

| Quyết định hoặc mục tiêu | KPI chính phù hợp | Lý do |
|:--|:--|:--|
| Đánh giá trải nghiệm chung của toàn bộ lượt truy cập chuỗi | Tỷ lệ trên tổng số phiên | Mỗi phiên có trọng số ngang nhau. |
| Ước lượng hiệu quả của một cửa hàng điển hình nếu mỗi cửa hàng được xem trọng như nhau | Trung bình tỷ lệ cửa hàng | Mỗi cửa hàng có trọng số ngang nhau. |
| Theo dõi chất lượng vận hành giữa các cửa hàng | Phân bố tỷ lệ cửa hàng; trung vị; số cửa hàng dưới ngưỡng | Một số trung bình có thể che khuất cửa hàng hoạt động kém. |
| Phân tích đóng góp của các cửa hàng vào kết quả toàn chuỗi | Tỷ lệ gộp **kèm** quy mô và tỷ lệ từng cửa hàng | Phân biệt vấn đề tập trung ở cửa hàng lớn với vấn đề ở nhiều cửa hàng nhỏ. |
| Đánh giá cải thiện giữa các tháng khi cơ cấu lưu lượng thay đổi | Tỷ lệ gộp theo tháng **và** tỷ lệ/qui mô từng cửa hàng; cân nhắc chuẩn hóa cơ cấu | Tránh diễn giải biến động cơ cấu thành cải thiện hoặc suy giảm hiệu suất trong từng cửa hàng. |

Không có một con số tổng hợp nào thay thế được câu hỏi **“đang gán trọng số ngang nhau cho đối tượng nào?”**. Cần ghi rõ mẫu số, cửa hàng được đưa vào tính toán, kỳ đo và cách xử lý nhóm không có phiên.

## 5. Bẫy khi so sánh theo thời gian: cơ cấu thay đổi

Ngay cả khi tỷ lệ ở **mọi cửa hàng đều cải thiện**, tỷ lệ toàn chuỗi vẫn có thể giảm nếu phần lớn lưu lượng dịch chuyển về cửa hàng vốn có tỷ lệ thấp. Đây là một biểu hiện của **nghịch lý Simpson**: xu hướng ở dữ liệu gộp có thể khác xu hướng trong từng nhóm do trọng số nhóm thay đổi.

Xem **ví dụ độc lập** với bảng ở phần 2:

| Thời kỳ | Cửa hàng | Phiên | Phiên chuyển đổi | Tỷ lệ cửa hàng |
|:--|:--|--:|--:|--:|
| Kỳ 1 | X | 100 | 10 | 10% |
| Kỳ 1 | Y | 1.000 | 200 | 20% |
| **Kỳ 1** | **Tổng** | **1.100** | **210** | **19,09%** |
| Kỳ 2 | X | 1.000 | 110 | 11% |
| Kỳ 2 | Y | 100 | 21 | 21% |
| **Kỳ 2** | **Tổng** | **1.100** | **131** | **11,91%** |

Ở từng cửa hàng, chuyển đổi **tăng 1 điểm phần trăm** (`X: 10% → 11%`, `Y: 20% → 21%`). Trung bình tỷ lệ cửa hàng tăng từ **15% lên 16%**. Nhưng tỷ lệ toàn chuỗi giảm từ khoảng **19,09% xuống 11,91%** vì phần lớn phiên ở kỳ 2 chuyển sang X, cửa hàng vốn có tỷ lệ thấp hơn Y.

Điều này không làm phép tính gộp sai. Nó cho thấy **câu hỏi cần tách thành hai phần**: tỷ lệ thực của toàn chuỗi thay đổi thế nào, và hiệu suất trong từng cửa hàng thay đổi thế nào khi giữ cơ cấu tương đương?

Để kiểm tra tác động cơ cấu, nhà phân tích có thể tính **tỷ lệ chuẩn hóa** bằng cách giữ cố định tỷ trọng phiên của một kỳ tham chiếu. Ví dụ giữ trọng số kỳ 1 (`X = 100/1.100`, `Y = 1.000/1.100`), tỷ lệ chuẩn hóa của kỳ 2 là:

\[
R_{2\mid w_1}
= \frac{100}{1\,100}\cdot 11\%
+ \frac{1\,000}{1\,100}\cdot 21\%
= \frac{221}{1\,100}
= 20{,}09\%.
\]

Với cơ cấu giữ như kỳ 1, tỷ lệ chuẩn hóa tăng từ **19,09% lên 20,09%**. Đây là phép **chuẩn hóa mô tả** để tách thay đổi cơ cấu khỏi thay đổi tỷ lệ trong nhóm; tự nó **không chứng minh nguyên nhân** khiến chất lượng chuyển đổi thay đổi.

## 6. Tái lập phép tính bằng Python

Đoạn mã sau dùng **thư viện chuẩn** Python, tái lập phép tính ở phần 2 và kiểm tra mẫu số trước khi chia. Trong công việc thực, Python/pandas hoặc R có thể tự động nhóm cửa hàng rồi tính các chỉ số tương tự.

```python
# Mỗi dòng: (cửa hàng, số phiên hợp lệ, số phiên chuyển đổi)
stores = [
    ("A", 80, 16),
    ("B", 920, 46),
    ("C", 4_000, 160),
]

assert all(sessions > 0 for _, sessions, _ in stores)
assert all(0 <= converted <= sessions for _, sessions, converted in stores)

total_sessions = sum(sessions for _, sessions, _ in stores)
total_converted = sum(converted for _, _, converted in stores)

# Tỷ lệ trên tổng: trả lời câu hỏi về mọi phiên của toàn chuỗi.
pooled_rate = total_converted / total_sessions

# Trung bình tỷ lệ: trả lời câu hỏi về cửa hàng trung bình.
store_rates = [converted / sessions for _, sessions, converted in stores]
unweighted_rate = sum(store_rates) / len(store_rates)

# Tái lập tỷ lệ gộp qua trọng số là tỷ trọng phiên.
weighted_rate = sum(
    (sessions / total_sessions) * (converted / sessions)
    for _, sessions, converted in stores
)

assert abs(pooled_rate - weighted_rate) < 1e-12
print(f"Tổng: {total_converted}/{total_sessions} = {pooled_rate:.2%}")
print(f"Trung bình cửa hàng: {unweighted_rate:.2%}")
print(f"Trung bình có trọng số theo phiên: {weighted_rate:.2%}")
# Kết quả: 4.44%, 9.67%, 4.44%
```

Một lỗi lập trình phổ biến là lấy `mean(store_rates)` khi cần `sum(converted) / sum(sessions)`. Trước khi viết công thức, hãy viết thành lời câu hỏi nghiệp vụ và xác nhận **mẫu số**. Trong SQL, phép tổng hợp đúng theo phiên tương ứng với `SUM(converted_sessions) * 1.0 / SUM(sessions)`, sau khi đã bảo đảm mỗi cửa hàng có một dòng trong kỳ và tổng phiên khác 0.

## 7. Những điều phải kiểm tra trong dữ liệu thực

- **Đơn vị đếm có nhất quán không?** Phiên truy cập, người dùng, giao dịch và đơn hàng là các đối tượng khác nhau. Không lấy tổng đơn hàng chia tổng người dùng rồi gọi là tỷ lệ chuyển đổi phiên.
- **Có trùng lặp khi gộp không?** Nếu một phiên được ghi nhận ở hai cửa hàng, tổng mẫu số và tử số không còn đại diện đúng cho tập phiên duy nhất. Xác định quy tắc gán phiên trước khi cộng.
- **Tử số có thuộc mẫu số không?** Mỗi phiên chuyển đổi phải là phiên hợp lệ thuộc kỳ và cửa hàng tương ứng. Một phiên nhiều đơn chỉ được tính một lần nếu KPI được định nghĩa là “phiên có chuyển đổi”.
- **Mẫu số bằng 0 xử lý thế nào?** Cửa hàng có 0 phiên có tỷ lệ riêng **không xác định**, không được tự gán là 0%. Khi tính trung bình cửa hàng phải nêu rõ có loại khỏi tập cửa hàng hoạt động hay không; tỷ lệ gộp chỉ tính được nếu tổng mẫu số lớn hơn 0.
- **Định nghĩa và thời gian có đồng nhất không?** Cùng múi giờ, phiên hợp lệ, điều kiện đơn thành công, khoảng thời gian và mốc chốt dữ liệu. Việc thay đổi tracking có thể tạo chênh lệch giả.
- **Có cửa hàng hoặc nhóm bị bỏ sót không?** Nếu dữ liệu chỉ gồm cửa hàng có hệ thống đo hoạt động, tỷ lệ gộp phản ánh các cửa hàng có dữ liệu, chưa chắc phản ánh toàn chuỗi. Cần kiểm tra độ phủ.
- **Cỡ mẫu nhỏ có làm tỷ lệ dao động mạnh không?** Tỷ lệ 20% của A dựa trên 80 phiên kém ổn định hơn tỷ lệ 4% của C dựa trên 4.000 phiên trong nhiều cách lấy mẫu. Khi suy luận cho tương lai hoặc tổng thể rộng hơn, cần ước lượng độ bất định phù hợp thay vì chỉ xếp hạng theo tỷ lệ quan sát.

Nếu mục tiêu là **đo chất lượng từng cửa hàng công bằng**, ngoài trung bình tỷ lệ có thể cần phân nhóm theo loại cửa hàng, so sánh trong nhóm có điều kiện tương tự và cân nhắc mô hình có điều chỉnh cho đặc điểm lưu lượng. Việc chia trọng số theo phiên trả lời câu hỏi về toàn chuỗi nhưng **không tự sửa mọi khác biệt** về đối tượng khách hàng hay cách vận hành.

## 8. Bài tập tự kiểm tra

Một chuỗi khác có dữ liệu hợp lệ trong cùng kỳ, cùng định nghĩa chuyển đổi:

| Cửa hàng | Phiên | Phiên chuyển đổi |
|:--|--:|--:|
| P | 25 | 10 |
| Q | 975 | 39 |

Hãy tự trả lời trước khi xem lời giải:

1. Tính tỷ lệ chuyển đổi của P và Q.
2. Tính **tỷ lệ chuyển đổi trên tổng số phiên** của cả chuỗi.
3. Tính **trung bình cộng tỷ lệ của hai cửa hàng**.
4. Nếu người quản lý hỏi “Trong 1.000 phiên của chuỗi, bao nhiêu phần trăm chuyển đổi?”, bạn báo chỉ số nào? Vì sao?

### Đáp án tự đối chiếu

- P: `10 / 25 = 40%`; Q: `39 / 975 = 4%`.
- Tỷ lệ gộp: `(10 + 39) / (25 + 975) = 49/1.000 = 4,9%`.
- Trung bình tỷ lệ cửa hàng: `(40% + 4%) / 2 = 22%`.
- Với câu hỏi về **1.000 phiên của toàn chuỗi**, báo **4,9%** vì mỗi phiên có trọng số như nhau. Chỉ số 22% mô tả trung bình của hai tỷ lệ cửa hàng khi cho mỗi cửa hàng trọng số 50%.

Nếu ra 22% cho câu hỏi thứ tư, hãy kiểm tra lại: bạn vừa vô tình cho cửa hàng P có 25 phiên cùng ảnh hưởng như Q có 975 phiên.

## 9. Ghi nhớ khi trình bày KPI

Khi báo cáo, nên ghi đầy đủ: **tên KPI, tử số, mẫu số, đơn vị phân tích, kỳ đo, phạm vi cửa hàng, cách gán trọng số và cách xử lý dữ liệu thiếu hoặc mẫu số bằng 0**. Nếu so sánh kỳ này với kỳ trước, kèm số phiên và tỷ lệ ở cấp cửa hàng để thấy thay đổi cơ cấu.

**Kết luận của ví dụ:** Với dữ liệu ba cửa hàng A–C, **4,44%** là tỷ lệ chuyển đổi của tất cả phiên trên toàn chuỗi; **9,67%** là trung bình không trọng số của các tỷ lệ cửa hàng. Chọn chỉ số nào phụ thuộc vào câu hỏi kinh doanh cần trả lời. Đây là một bước nền tảng của DATA_ANALYTICS: định nghĩa đúng KPI và cách tổng hợp trước khi dùng Python/R để khám phá, kiểm định, phân khúc, dự báo hoặc đề xuất can thiệp.
