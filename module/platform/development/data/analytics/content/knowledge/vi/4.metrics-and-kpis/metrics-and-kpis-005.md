# Diễn giải tỷ lệ chuyển đổi tăng từ 4% lên 5% theo phần trăm và điểm phần trăm

Trong **DATA_ANALYTICS**, một trong những nhiệm vụ phổ biến là chuyển câu hỏi kinh doanh thành chỉ số đo lường, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, đánh giá thử nghiệm, phân khúc hay dự báo, rồi giải thích kết quả để hỗ trợ quyết định. Trước cả những kỹ thuật phức tạp, người phân tích cần diễn đạt **độ lớn của thay đổi** chính xác. Một câu như “tỷ lệ chuyển đổi tăng từ 4% lên 5%” có ít nhất hai cách mô tả đúng, nhưng chúng **không đồng nghĩa**:

- **Tăng 1 điểm phần trăm (percentage point, viết tắt: pp hoặc điểm %).**
- **Tăng 25% tương đối so với mức ban đầu** (relative percentage increase).

Bài thuộc chương **Chỉ số và KPI** và tập trung vào cách tính, cách chọn cách diễn đạt phù hợp, cách trình bày số lượng chuyển đổi thật cùng mẫu số, và cách tránh suy luận quá mức về tác động kinh doanh hoặc quan hệ nhân quả.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Định nghĩa **tỷ lệ chuyển đổi**, phân biệt tử số, mẫu số và đơn vị quan sát.
2. Tính đúng **chênh lệch tuyệt đối theo điểm phần trăm**, **mức thay đổi tương đối theo phần trăm**, và **hệ số tỷ lệ** khi KPI từ 4% lên 5%.
3. Chuyển mức tăng của tỷ lệ thành **số chuyển đổi tăng thêm** dưới giả định quy mô mẫu số cố định.
4. Viết câu báo cáo không gây nhầm lẫn giữa “tăng 1%”, “tăng 1 điểm phần trăm”, “tăng 25%” và “đạt 125% mức cũ”.
5. Kiểm tra khả năng so sánh dữ liệu và giới hạn suy luận trước khi quy kết thay đổi KPI cho một chiến dịch hay tính năng.

## 2. Tỷ lệ chuyển đổi là gì?

**Tỷ lệ chuyển đổi (conversion rate)** là tỷ trọng các đơn vị đủ điều kiện thực hiện hành động mục tiêu trong một phạm vi và khoảng thời gian đã định nghĩa.

\[
\text{Conversion Rate} =
\frac{\text{Số đơn vị thực hiện chuyển đổi}}{\text{Tổng số đơn vị đủ điều kiện}}\times 100\%.
\]

Ví dụ: trên một website cho thuê, hành động chuyển đổi có thể là **gửi thành công một yêu cầu liên hệ**. Nếu chọn **phiên truy cập** làm đơn vị, ta có thể định nghĩa một phiên được chuyển đổi khi phiên đó gửi ít nhất một yêu cầu liên hệ hợp lệ; mỗi phiên được đếm tối đa một lần trong tử số.

| Thành phần | Ví dụ định nghĩa | Câu hỏi cần trả lời |
| --- | --- | --- |
| Tử số | Số phiên hợp lệ có **ít nhất một** yêu cầu liên hệ thành công | Sự kiện thế nào là “thành công”? Đã loại yêu cầu thử nghiệm và trùng lặp chưa? |
| Mẫu số | Tổng số phiên truy cập hợp lệ trong cùng kỳ | Loại bot, phiên nội bộ, phiên lỗi bằng quy tắc nào? |
| Đơn vị | Phiên (`session_id`) | Một người có nhiều phiên có được đếm nhiều lần không? Có, nếu KPI được định nghĩa theo phiên. |
| Thời gian | Chẳng hạn cùng 7 ngày theo múi giờ đã thống nhất | Có so sánh đủ kỳ, cùng múi giờ và đủ độ trễ ghi nhận không? |
| Phạm vi | Cùng sản phẩm, thị trường và tiêu chí hợp lệ | Có thay đổi nguồn truy cập, nhóm người dùng hay cách tracking không? |

**Không trộn lẫn đơn vị:** số người dùng chuyển đổi chia cho tổng **phiên** thường không phải là tỷ lệ chuyển đổi theo người dùng hay theo phiên như mong muốn. Nếu KPI theo **người dùng**, cả tử và mẫu phải là số người dùng duy nhất và phải xác định cửa sổ chuyển đổi phù hợp; nếu theo **phiên**, dùng phiên ở cả hai vế.

## 3. Ví dụ gốc: từ 4% lên 5%

Giả sử có hai giai đoạn hoặc hai nhóm được đo theo **cùng định nghĩa**: mỗi nhóm gồm 10.000 phiên hợp lệ. Đây là **dữ liệu giả định để học**, chưa phải kết quả thử nghiệm có bằng chứng nhân quả.

| Chỉ số | Giai đoạn A (ban đầu) | Giai đoạn B (sau) |
| --- | ---: | ---: |
| Phiên hợp lệ | 10.000 | 10.000 |
| Phiên có chuyển đổi | 400 | 500 |
| Tỷ lệ chuyển đổi | 400 / 10.000 = **4%** | 500 / 10.000 = **5%** |
| Viết dưới dạng số thập phân | 0,04 | 0,05 |

Quan sát chính: B có **100 phiên chuyển đổi nhiều hơn** A với cùng quy mô 10.000 phiên. Từ đó ta tính hai thước đo thay đổi khác nhau.

### 3.1. Chênh lệch tuyệt đối: tăng 1 điểm phần trăm

**Điểm phần trăm (percentage point)** là đơn vị cho phép lấy **hiệu giữa hai giá trị đang được biểu diễn bằng phần trăm**.

\[
\begin{aligned}
\Delta_{\mathrm{pp}}
&= p_{\text{sau}} - p_{\text{trước}}\\
&= 5\% - 4\%\\
&= \boxed{+1\ \text{điểm phần trăm}}.
\end{aligned}
\]

Diễn đạt bằng số thập phân: `0,05 - 0,04 = 0,01`, tức **0,01 đơn vị tỷ lệ = 1 điểm phần trăm**. Ký hiệu `+1 pp` thể hiện rõ ta đang nói đến *khoảng cách giữa hai tỷ lệ*.

Không nên viết “tăng 1%” để thay cho “tăng 1 điểm phần trăm”, bởi người đọc có thể hiểu **tăng 1% tương đối** trên nền 4%, khi đó tỷ lệ mới chỉ là `4% × 1,01 = 4,04%`.

### 3.2. Mức tăng tương đối: tăng 25%

**Thay đổi tương đối** lấy chênh lệch chia cho **giá trị ban đầu**; câu hỏi được trả lời là “mức tăng chiếm bao nhiêu phần của mức cũ?”.

\[
\begin{aligned}
\text{Mức tăng tương đối}
&= \frac{p_{\text{sau}} - p_{\text{trước}}}{p_{\text{trước}}}\times 100\%\\
&= \frac{5\%-4\%}{4\%}\times100\%\\
&= \frac{1}{4}\times100\%\\
&= \boxed{+25\%}.
\end{aligned}
\]

Cách diễn đạt: **“Tỷ lệ chuyển đổi tăng 25% so với mức ban đầu 4%.”** Mức tăng **25%** ở đây là **mức tăng của KPI theo tỷ lệ tương đối**, không phải tỷ lệ chuyển đổi sau cùng bằng 25% và cũng không phải tăng 25 điểm phần trăm.

### 3.3. Hệ số giữa hai tỷ lệ: bằng 1,25 lần

\[
\text{Hệ số tỷ lệ} = \frac{5\%}{4\%}=1{,}25.
\]

Nói “tỷ lệ sau bằng **1,25 lần mức trước**” hoặc “bằng **125% mức trước**” là đúng. **Bằng 125% mức cũ** đồng nghĩa **tăng 25%**, chứ không phải **tăng 125%**. Hệ số này đôi khi gọi là *relative risk* hoặc *risk ratio* khi tỷ lệ là xác suất sự kiện trong hai nhóm được so sánh; không nên tự đồng nhất nó với **odds ratio**, vốn là thước đo khác.

| Thước đo | Phép tính | Kết quả đúng | Trả lời câu hỏi |
| --- | --- | --- | --- |
| Chênh lệch điểm phần trăm | `5% - 4%` | **+1 điểm phần trăm** | Hai tỷ lệ cách nhau bao nhiêu điểm? |
| Tăng tương đối | `(5% - 4%) / 4% × 100%` | **+25%** | Mức tăng so với nền cũ lớn bao nhiêu? |
| Hệ số tỷ lệ | `5% / 4%` | **1,25 lần** | Mức mới gấp bao nhiêu lần mức cũ? |
| Giá trị mới theo mức cũ | `1,25 × 100%` | **125% mức cũ** | Mức mới chiếm bao nhiêu phần của mức cũ? |

> **Câu trả lời mẫu:** “Tỷ lệ chuyển đổi tăng từ **4% lên 5%**, tương đương **tăng 1 điểm phần trăm** hoặc **tăng 25% tương đối so với mức ban đầu**.”

## 4. Trực giác qua 100, 1.000 và 10.000 cơ hội chuyển đổi

Nếu mức tỷ lệ thật sự thay đổi từ 4% lên 5% trong **cùng quy mô cơ hội** và cùng định nghĩa KPI, thì:

| Số cơ hội đủ điều kiện | Chuyển đổi ở 4% | Chuyển đổi ở 5% | Chênh lệch |
| ---: | ---: | ---: | ---: |
| 100 | 4 | 5 | +1 |
| 1.000 | 40 | 50 | +10 |
| 10.000 | 400 | 500 | +100 |
| 100.000 | 4.000 | 5.000 | +1.000 |

**Một điểm phần trăm = thêm 1 chuyển đổi trên mỗi 100 cơ hội**, hoặc thêm 10 trên mỗi 1.000 cơ hội, **nếu mẫu số không đổi**. Đây là cách diễn đạt giúp nhóm kinh doanh hiểu quy mô thực tế của thay đổi.

Với mẫu số khác nhau, không được lấy hiệu số chuyển đổi thô để kết luận hiệu suất tốt hơn hay kém hơn. Ví dụ, A có 10.000 phiên và 400 chuyển đổi (4%); B chỉ có 6.000 phiên và 300 chuyển đổi (5%). Khi đó **B có tỷ lệ cao hơn 1 điểm phần trăm, nhưng có ít hơn 100 chuyển đổi thực tế**. Số chuyển đổi có thể tăng hay giảm do cả **lưu lượng** lẫn **tỷ lệ** thay đổi.

Một phép tính dự kiến theo tỷ lệ tham chiếu giúp tách riêng hai phần: nếu B có 6.000 phiên, giữ mức 4% của A thì dự kiến `6.000 × 4% = 240` chuyển đổi; B thực tế có 300, tức **60 chuyển đổi cao hơn mức tham chiếu trên cùng 6.000 phiên**. Đây là so sánh số học với một mốc tham chiếu, **không tự chứng minh 60 chuyển đổi được tạo thêm bởi một tính năng**.

## 5. Khi nào ưu tiên phần trăm, khi nào ưu tiên điểm phần trăm?

Hai cách đo phục vụ mục đích khác nhau và nên xuất hiện **cùng nhau** trong báo cáo quan trọng.

| Ngữ cảnh giao tiếp | Nên nhấn mạnh | Ví dụ |
| --- | --- | --- |
| So sánh hai tỷ lệ ở hai kỳ hoặc hai nhóm | **Điểm phần trăm**, kèm mức gốc và mức mới | “Chuyển đổi tăng từ 4% lên 5%, thêm 1 điểm phần trăm.” |
| Nói về quy mô cải thiện **so với nền ban đầu** | **Phần trăm tương đối**, phải nói rõ nền so sánh | “Tỷ lệ tăng 25% so với mức 4%.” |
| Đánh giá tác động quy mô vận hành | **Số tuyệt đối**, giả định lưu lượng tương ứng | “Với 10.000 phiên cùng điều kiện, chênh lệch là 100 phiên chuyển đổi.” |
| Tổng kết KPI cho người ra quyết định | **Mức trước → sau + pp + % tương đối + tử/mẫu** | “400/10.000 (4%) lên 500/10.000 (5%): +1 pp, +25% tương đối.” |

Hai bộ KPI cùng “tăng 1 điểm phần trăm” có thể khác nhau rất lớn về tỷ lệ tương đối:

| Mức trước → sau | Chênh lệch điểm phần trăm | Tăng tương đối |
| --- | ---: | ---: |
| 1% → 2% | +1 pp | +100% |
| **4% → 5%** | **+1 pp** | **+25%** |
| 20% → 21% | +1 pp | +5% |
| 50% → 51% | +1 pp | +2% |

Do đó, chỉ viết “tăng 1 điểm phần trăm” là đúng nhưng chưa cho biết mức tăng **lớn đến đâu so với nền**; chỉ viết “tăng 25%” cũng dễ làm người đọc đánh giá quá mức nếu không thấy tỷ lệ gốc chỉ 4%.

## 6. Chiều giảm và những trường hợp đặc biệt

Phần trăm thay đổi tương đối phụ thuộc **mốc gốc**; đổi chiều so sánh sẽ đổi mẫu số.

- **Từ 4% lên 5%:** tăng `+1 pp` và tăng `(5-4)/4 = +25%` tương đối.
- **Từ 5% xuống 4%:** giảm `-1 pp` và thay đổi `(4-5)/5 = -20%` tương đối.

Vì vậy, **tăng 25% rồi giảm 20%** trên cùng mức KPI đưa ta về nền cũ. Không thể kết luận hai bước triệt tiêu nhau bằng phép cộng `25% - 20%`.

Với tỷ lệ ban đầu **0%**, chênh lệch điểm phần trăm vẫn tính được, ví dụ `0% → 1%` là **+1 điểm phần trăm**. Nhưng công thức tăng tương đối yêu cầu chia cho 0, nên **không xác định**; không được tự ghi “tăng vô hạn phần trăm” hay một tỷ lệ tương đối hữu hạn. Khi nền quá nhỏ, phần trăm tương đối có thể rất lớn dù số chuyển đổi tăng thêm rất ít; càng cần kèm mẫu số và chênh lệch pp.

Với tỷ lệ ban đầu **100%**, không thể tăng thêm về tỷ lệ chuyển đổi nếu cùng định nghĩa KPI. Nếu báo cáo KPI vượt 100%, hãy kiểm tra xem tử số và mẫu số có dùng cùng đơn vị hay sự kiện chuyển đổi đã bị đếm lặp.

## 7. Lập phép tính tái tạo bằng Python và R

Khi diễn giải KPI trong phân tích dữ liệu, hãy lưu cả **tử số, mẫu số, thời kỳ và định nghĩa**; không chỉ lưu tỷ lệ đã được làm tròn. Những đoạn mã sau tính toán trên dữ liệu giả định của mục 3. Chúng kiểm tra mẫu số hợp lệ, đồng thời giữ nguyên số thập phân cho các phép tính trước khi hiển thị.

### 7.1. Python

```python
# Hai nhóm giả định, cùng định nghĩa "phiên có ít nhất một chuyển đổi".
before_conversions, before_sessions = 400, 10_000
after_conversions, after_sessions = 500, 10_000

assert before_sessions > 0 and after_sessions > 0
assert 0 <= before_conversions <= before_sessions
assert 0 <= after_conversions <= after_sessions

p_before = before_conversions / before_sessions  # 0.04
p_after = after_conversions / after_sessions    # 0.05

diff_pp = (p_after - p_before) * 100  # 1.0 pp
relative_pct = (p_after / p_before - 1) * 100 if p_before > 0 else None
ratio = p_after / p_before if p_before > 0 else None

print(f"Tỷ lệ: {p_before:.1%} -> {p_after:.1%}")
print(f"Chênh lệch: {diff_pp:+.1f} điểm phần trăm")
print(f"Tăng tương đối: {relative_pct:+.1f}%")
print(f"Tỷ lệ sau / trước: {ratio:.2f} lần")
print(f"Chênh lệch số chuyển đổi: {after_conversions - before_conversions:+d}")

# Tỷ lệ: 4.0% -> 5.0%
# Chênh lệch: +1.0 điểm phần trăm
# Tăng tương đối: +25.0%
# Tỷ lệ sau / trước: 1.25 lần
# Chênh lệch số chuyển đổi: +100
```

Trong trường hợp KPI ban đầu bằng 0, biến `relative_pct` và `ratio` được đặt là `None` vì phép chia không có nghĩa. Khi viết hàm dùng chung, hãy thể hiện rõ tình huống này trên báo cáo, thay vì tự thay 0 bằng một số rất nhỏ để ép kết quả.

### 7.2. R

```r
before_conversions <- 400
before_sessions <- 10000
after_conversions <- 500
after_sessions <- 10000

stopifnot(before_sessions > 0, after_sessions > 0)
stopifnot(before_conversions >= 0, before_conversions <= before_sessions)
stopifnot(after_conversions >= 0, after_conversions <= after_sessions)

p_before <- before_conversions / before_sessions
p_after <- after_conversions / after_sessions

diff_pp <- (p_after - p_before) * 100
relative_pct <- if (p_before > 0) (p_after / p_before - 1) * 100 else NA_real_
ratio <- if (p_before > 0) p_after / p_before else NA_real_

cat(sprintf("Tỷ lệ: %.1f%% -> %.1f%%\n", p_before * 100, p_after * 100))
cat(sprintf("Chênh lệch: %+.1f điểm phần trăm\n", diff_pp))
cat(sprintf("Tăng tương đối: %+.1f%%\n", relative_pct))
cat(sprintf("Tỷ lệ sau / trước: %.2f lần\n", ratio))

# Tỷ lệ: 4.0% -> 5.0%
# Chênh lệch: +1.0 điểm phần trăm
# Tăng tương đối: +25.0%
# Tỷ lệ sau / trước: 1.25 lần
```

**Lưu ý hiển thị:** các biểu thức như `(5 - 4) / 4 = 0,25` và `(0,05 - 0,04) / 0,04 = 0,25` là tương đương về toán học. Tuy nhiên, trong mã nguồn, cần **nhất quán thang đo**: tỷ lệ lưu `0.04`, `0.05` thì phải nhân 100 mới thành số điểm phần trăm; không cộng thêm ký hiệu `%` vào một số chưa đổi thang đo.

## 8. Cùng một con số có thể dẫn đến kết luận sai nếu thiếu bối cảnh

### 8.1. Mẫu số, thời gian và cơ cấu người dùng

Trước khi so sánh 4% và 5%, hãy kiểm tra các điều kiện sau:

1. **Định nghĩa chỉ số không đổi:** hai nhóm đều đếm cùng loại chuyển đổi, cùng đơn vị và quy tắc loại trừ.
2. **Cửa sổ quan sát tương đương:** không so sánh người mới có 1 ngày theo dõi với người đã có 7 ngày nếu mục tiêu yêu cầu chuyển đổi trong 7 ngày.
3. **Dữ liệu ghi nhận đầy đủ:** phiên bản ứng dụng mới không làm mất sự kiện, hệ thống không ghi trùng và dữ liệu chưa bị chậm cập nhật.
4. **Mẫu số đủ rõ:** 4% được tính từ `40/1.000` khác với `4/100` về độ chính xác thống kê dù tỷ lệ bằng nhau.
5. **Cơ cấu lưu lượng:** kênh quảng cáo, khách quay lại, thiết bị và thị trường có thể thay đổi tỷ trọng; cần xem cả tỷ lệ tổng và tỷ lệ trong các nhóm quan trọng.

Ví dụ, tỷ lệ tổng tăng vì có thêm nhiều phiên từ một kênh vốn chuyển đổi cao, dù tỷ lệ trong từng kênh không tăng. Nếu bỏ qua thay đổi cơ cấu, câu “kênh A giúp tăng chuyển đổi” có thể không được dữ liệu hỗ trợ. Khi kết luận liên quan đến ưu tiên kinh doanh, hãy cân nhắc phân khúc hoặc chuẩn hóa cơ cấu trên một mốc tham chiếu hợp lý.

### 8.2. Ý nghĩa thống kê và ý nghĩa kinh doanh là hai câu hỏi

Con số 4% → 5% **chưa đủ** để xác nhận sự thay đổi có ý nghĩa thống kê. Cần biết **số quan sát**, cách lấy mẫu, mức độ độc lập của các quan sát, cách thu thập và các giả định của phương pháp ước lượng.

Xét trường hợp giả định 1.000 phiên độc lập trong **mỗi nhóm**, tỷ lệ lần lượt là `40/1.000 = 4%` và `50/1.000 = 5%`. Chênh lệch quan sát là **+1 điểm phần trăm**. Nếu dùng xấp xỉ chuẩn thông thường cho hiệu hai tỷ lệ độc lập, sai số chuẩn xấp xỉ:

\[
SE(\hat p_B-\hat p_A)
=\sqrt{\frac{0{,}04\,(1-0{,}04)}{1000}+\frac{0{,}05\,(1-0{,}05)}{1000}}
\approx 0{,}00927.
\]

Khoảng tin cậy 95% **xấp xỉ** theo công thức trên cho chênh lệch là:

\[
0{,}01\pm1{,}96\times0{,}00927
\approx [-0{,}0082;\ 0{,}0282],
\]

tức khoảng **−0,82 đến +2,82 điểm phần trăm**. Khoảng này bao gồm 0, nên với ví dụ và phương pháp xấp xỉ đã nêu, ta **chưa đủ bằng chứng** để khẳng định có cải thiện khác 0 ở mức tin cậy tương ứng. Kết quả có thể khác nếu kích thước mẫu hoặc thiết kế lấy mẫu khác; các phiên từ cùng một người dùng cũng có thể không độc lập. Ví dụ chỉ nhằm minh họa **độ bất định**, không phải quy tắc chọn công thức kiểm định cho mọi bộ dữ liệu.

**Ý nghĩa kinh doanh** lại là câu hỏi khác: nếu mức tăng 1 điểm phần trăm duy trì trên 100.000 phiên cùng điều kiện thì tương ứng khoảng **1.000 phiên chuyển đổi tăng thêm so với mốc tỷ lệ 4%**. Nhưng lợi ích ròng còn phụ thuộc chất lượng chuyển đổi, đơn hàng thực sự hoàn tất, giá trị và chi phí để đạt được cải thiện. Mức tăng có thể có ý nghĩa thống kê mà không đáng đầu tư, hoặc có ý nghĩa vận hành nhưng dữ liệu hiện tại chưa đủ để kết luận đáng tin cậy.

### 8.3. Không tự chuyển quan sát thành kết luận nhân quả

Nếu KPI từ 4% lên 5% sau khi sửa giao diện, báo cáo **không được tự động kết luận** “sửa giao diện làm tăng tỷ lệ chuyển đổi 25%”. Đồng thời có thể có thay đổi quảng cáo, giá, nguồn truy cập, mùa vụ hoặc cách đo sự kiện. Để đánh giá tác động của giao diện, nên cân nhắc **A/B test được thiết kế và vận hành đúng** hoặc một phương pháp nhân quả phù hợp với giả định có thể bảo vệ; phải kiểm tra ngẫu nhiên hóa, độ phủ, đơn vị phân tích và các tác động ngoài dự kiến.

Tỷ lệ **trước** và **sau** mô tả biến động theo thời gian. Tỷ lệ **A** và **B** trong một thử nghiệm hợp lệ có thể hỗ trợ suy luận về tác động của biến thể, nhưng vẫn cần xác định quần thể, bất định và điều kiện áp dụng. **Cùng công thức +1 pp, +25% tương đối** không quyết định mức độ chắc chắn về nhân quả.

## 9. Cách viết câu báo cáo cho các đối tượng khác nhau

| Người nhận | Câu báo cáo phù hợp |
| --- | --- |
| Lãnh đạo kinh doanh | “Tỷ lệ chuyển đổi tăng từ **4% lên 5%**, tức **+1 điểm phần trăm** hay **+25% tương đối**. Với 10.000 phiên đủ điều kiện ở mỗi kỳ, số phiên chuyển đổi tăng từ 400 lên 500. Cần kiểm tra tính tương đương của nguồn lưu lượng trước khi quy kết nguyên nhân.” |
| Nhóm sản phẩm | “KPI phiên có yêu cầu liên hệ hợp lệ tăng **4% → 5%**; cần đối soát event, nền tảng, phân khúc và xác nhận các thay đổi cùng thời điểm.” |
| Nhóm phân tích / thử nghiệm | “`p_A = 400/10.000 = 0,04`; `p_B = 500/10.000 = 0,05`; observed difference `+0,01` hay `+1 pp`; relative lift `+25%`. Kết luận suy luận phụ thuộc thiết kế thử nghiệm và ước lượng bất định.” |

**Mẫu câu nên dùng:**

> “Trong [khoảng thời gian] và với [định nghĩa + đơn vị KPI], tỷ lệ chuyển đổi từ **4% (400/10.000)** lên **5% (500/10.000)**, tương đương **tăng 1 điểm phần trăm**, hay **tăng 25% tương đối so với mức gốc**. [Nêu giới hạn so sánh và mức bằng chứng về nguyên nhân nếu có].”

**Các cách diễn đạt nên sửa:**

| Cách nói | Vấn đề | Cách viết rõ ràng |
| --- | --- | --- |
| “Tỷ lệ chuyển đổi tăng 1%.” | Không rõ tăng tương đối hay theo điểm phần trăm. | “Tăng **1 điểm phần trăm**: 4% → 5%.” |
| “Tăng 25 điểm phần trăm.” | Sai phép tính: chênh lệch chỉ 1 điểm phần trăm. | “Tăng **25% tương đối** so với 4%.” |
| “Tỷ lệ chuyển đổi đạt 25%.” | Nhầm **mức tăng tương đối** với **giá trị KPI**. | “Tỷ lệ mới là **5%**, cao hơn mức 4% trước đó.” |
| “Tỷ lệ mới tăng 125%.” | 125% là **mức mới so với mức cũ**, không phải phần tăng. | “Bằng **125% mức cũ**, tương đương tăng **25%**.” |
| “Thêm 100 đơn hàng nhờ tính năng mới.” | Từ ví dụ chỉ biết thêm 100 **phiên chuyển đổi**, chưa xác định đơn hàng hay nguyên nhân. | “Trong cùng 10.000 phiên, số phiên chuyển đổi ghi nhận tăng 400 → 500; nguyên nhân chưa được xác lập.” |

## 10. Bài tập áp dụng

Hãy tự làm trước khi mở phần đối chiếu. Mọi số liệu trong bài tập là **giả định**; trừ khi đề bài nói rõ, không mặc định đây là kết quả thử nghiệm ngẫu nhiên.

### Bài 1 — Công thức cơ bản

Một chỉ số tăng từ **4% lên 5%**. Tính (a) chênh lệch điểm phần trăm, (b) tăng tương đối, (c) hệ số mức mới/mức cũ, và (d) tỷ lệ mới bằng bao nhiêu phần trăm mức cũ. Viết một câu báo cáo đầy đủ.

### Bài 2 — Nền khác nhau

Hai KPI đều tăng 1 điểm phần trăm: KPI X tăng **2% → 3%**, KPI Y tăng **20% → 21%**. KPI nào tăng tương đối nhiều hơn? Hãy tính và giải thích vì sao không thể gọi cả hai là “tăng 1%”.

### Bài 3 — Mẫu số thay đổi

Kỳ A có 10.000 phiên, 400 phiên chuyển đổi. Kỳ B có 6.000 phiên, 300 phiên chuyển đổi. Hãy tính tỷ lệ từng kỳ, mức tăng pp, tăng tương đối, chênh lệch chuyển đổi thực tế và số chuyển đổi của kỳ B cao hơn bao nhiêu so với mốc 4% nếu giữ mẫu số 6.000.

### Bài 4 — Kiểm tra câu kết luận

Một người viết: “Sau khi triển khai tính năng X, chuyển đổi tăng 25%, chứng minh tính năng này hoạt động. Số người dùng cũng tăng 25%.” Chỉ biết tỷ lệ phiên chuyển đổi từ 4% lên 5%, không có dữ liệu khác. Hãy chỉ ra ít nhất ba chỗ cần sửa hoặc bổ sung.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1:** (a) `5% - 4% = +1 pp`; (b) `(5-4)/4 × 100% = +25%`; (c) `5/4 = 1,25 lần`; (d) `125% mức cũ`. Câu mẫu: “Tỷ lệ tăng từ 4% lên 5%, tương đương +1 điểm phần trăm hoặc +25% tương đối so với nền 4%.”

**Bài 2:** X tăng `(3-2)/2 = 50%` tương đối; Y tăng `(21-20)/20 = 5%` tương đối. Cả hai có chênh lệch `+1 pp`, nhưng nền ban đầu khác nhau. “Tăng 1%” không nói được đang dùng cách tính nào.

**Bài 3:** A `400/10.000 = 4%`; B `300/6.000 = 5%`; chênh lệch `+1 pp`, tăng `+25%` tương đối. Số phiên chuyển đổi quan sát giảm `300-400 = -100`. Nếu giữ tỷ lệ tham chiếu 4% trên 6.000 phiên, số dự kiến là 240; B cao hơn mốc này `300-240 = 60` phiên chuyển đổi. Chưa đủ căn cứ kết luận nguyên nhân của phần chênh lệch 60.

**Bài 4:** (1) Phải ghi rõ tăng 25% **tương đối của tỷ lệ chuyển đổi theo phiên**, còn chênh lệch là 1 pp; (2) thiếu tử số, mẫu số, thời gian và mức bất định; (3) trước–sau không tự chứng minh tác động của X vì còn yếu tố nhiễu; (4) tỷ lệ chuyển đổi theo phiên tăng không có nghĩa số **người dùng** tăng 25%.

</details>

## 11. Checklist trước khi công bố thay đổi tỷ lệ chuyển đổi

- [ ] Ghi đầy đủ **mức gốc, mức mới, chênh lệch điểm phần trăm** và **thay đổi tương đối**.
- [ ] Chỉ rõ **tử số, mẫu số, đơn vị**, tiêu chí chuyển đổi và thời kỳ.
- [ ] Phân biệt số chuyển đổi thực tế với số chuyển đổi *dự kiến* trên cùng quy mô mẫu số.
- [ ] Kiểm tra định nghĩa KPI, tracking, mẫu số và cơ cấu người dùng có so sánh được không.
- [ ] Nêu kích thước mẫu và độ bất định khi kết quả được dùng để suy luận cho quần thể.
- [ ] Tránh dùng “gây ra”, “chứng minh” nếu thiết kế dữ liệu không đủ để suy luận nhân quả.
- [ ] Liên hệ quy mô thay đổi với **giá trị kinh doanh thực** và chi phí, thay vì chỉ dựa vào một tỷ lệ tăng tương đối đẹp.

## 12. Ghi nhớ

Khi tỷ lệ chuyển đổi tăng từ **4% lên 5%**, **cả hai phát biểu sau đều đúng**:

1. **Chênh lệch tuyệt đối là +1 điểm phần trăm:** `5% - 4% = 1 pp`.
2. **Mức tăng tương đối là +25% so với mức ban đầu:** `(5% - 4%) / 4% = 25%`.

Cùng một dữ kiện cũng cho hệ số **1,25 lần**, nghĩa là mức mới bằng **125% mức cũ**. Một báo cáo đáng tin cậy cần trình bày **4% → 5%**, **+1 pp**, **+25% tương đối**, cùng **tử/mẫu và điều kiện so sánh**. Cách diễn giải này giúp chuyển phép tính KPI thành thông tin có thể dùng cho kế hoạch phân tích, phân khúc, thử nghiệm và khuyến nghị kinh doanh mà không gây nhầm lẫn về quy mô hay nguyên nhân.
