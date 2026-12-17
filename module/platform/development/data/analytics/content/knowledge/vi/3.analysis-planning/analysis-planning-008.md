# Phân biệt phân tích xác nhận giả thuyết với phân tích khám phá

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác biệt giữa **phân tích khám phá** (*exploratory data analysis*, EDA) và **phân tích xác nhận giả thuyết** (*confirmatory analysis*) về mục tiêu, câu hỏi, kế hoạch và cách diễn giải kết quả.
2. Nhận diện thời điểm một phát hiện từ dữ liệu mới chỉ là **giả thuyết được gợi ý**, chưa phải một kết luận đã được kiểm chứng độc lập.
3. Thiết kế kế hoạch phân tích xác nhận với giả thuyết, chỉ số chính, đối tượng, phương pháp kiểm định, mức độ bất định và quy tắc ra quyết định được xác định trước khi xem kết quả.
4. Kết hợp khám phá và xác nhận trong công việc **DATA_ANALYTICS** để chuyển câu hỏi kinh doanh thành khuyến nghị có căn cứ, tránh lựa chọn kết quả thuận lợi sau khi đã xem dữ liệu.

Trong phần **Kế hoạch phân tích**, việc chọn Python hay R, vẽ biểu đồ hay chạy kiểm định đều diễn ra sau một quyết định quan trọng hơn: **ta đang tìm hiểu dữ liệu để hình thành câu hỏi, hay đang kiểm tra một dự đoán đã xác định trước?** Hai mục tiêu đều cần thiết, nhưng bằng chứng mà chúng tạo ra có ý nghĩa khác nhau.

## 1. Hai cách phân tích trả lời hai loại câu hỏi

**Phân tích khám phá (EDA)** là quá trình chủ động quan sát, tóm tắt, trực quan hóa, phân khúc và kiểm tra dữ liệu nhằm hiểu cấu trúc, chất lượng, phân bố, mẫu hình bất thường và các mối liên hệ có thể đáng nghiên cứu. Câu hỏi có thể thay đổi khi người phân tích học thêm từ dữ liệu.

**Phân tích xác nhận giả thuyết** là quá trình đánh giá một câu hỏi, giả thuyết hoặc dự đoán **đã được xác định trước khi quan sát kết quả dùng để kiểm tra nó**, theo phương pháp phân tích và tiêu chí đánh giá phù hợp. Kết quả có thể hỗ trợ, không hỗ trợ hoặc chưa phân định rõ giả thuyết.

| Tiêu chí | Phân tích khám phá | Phân tích xác nhận giả thuyết |
| --- | --- | --- |
| **Mục đích** | Tìm vấn đề, cấu trúc, phân khúc, mẫu hình và giả thuyết mới. | Đánh giá giả thuyết cụ thể hoặc ước lượng một tác động/tham số đã định trước. |
| **Câu hỏi** | Mở: “Điều gì đang xảy ra? Có điểm nào khác thường?” | Cụ thể: “Giả thuyết H có được dữ liệu kiểm tra hỗ trợ không?” |
| **Thời điểm chốt kế hoạch** | Kế hoạch linh hoạt, cập nhật theo phát hiện. | Chốt phần suy luận chính trước khi biết kết quả kiểm tra. |
| **Kỹ thuật thường dùng** | Thống kê mô tả, biểu đồ, phân khúc, phát hiện ngoại lệ, tương quan, khám phá đặc trưng. | Ước lượng khoảng tin cậy, kiểm định giả thuyết, thử nghiệm A/B, mô hình và đánh giá định trước. |
| **Cách xử lý nhiều phép thử** | Có thể thử nhiều cách nhìn để tìm manh mối; cần ghi rõ tính khám phá. | Kiểm soát các phép thử, chỉ số và nhóm được chọn để suy luận; xử lý bài toán so sánh nhiều lần nếu có. |
| **Đầu ra phù hợp** | Danh sách phát hiện, câu hỏi mới, giả thuyết và kế hoạch kiểm chứng. | Ước lượng hiệu ứng, mức bất định, giới hạn, quyết định hoặc khuyến nghị dựa trên thiết kế. |
| **Rủi ro điển hình** | Nhìn thấy mẫu hình ngẫu nhiên rồi coi là quy luật. | Kế hoạch bị thay đổi sau khi thấy kết quả nhưng vẫn được trình bày như đã định trước. |

Điểm phân biệt quan trọng nhất **không phải tên thuật toán**. Cùng một phép kiểm định t hoặc mô hình hồi quy có thể được dùng để dò tìm nhiều mối liên hệ trong EDA hoặc để kiểm tra một giả thuyết định trước. Ngược lại, biểu đồ và thống kê mô tả vẫn có vai trò trong phân tích xác nhận, chẳng hạn để kiểm tra sự cân bằng giữa các nhóm trước khi ước lượng tác động.

Hai phương pháp cũng **không đối lập**: khám phá giúp đặt câu hỏi tốt hơn; xác nhận giúp biết một phát hiện có tái lập hoặc có bằng chứng đủ mạnh để làm căn cứ quyết định hay không.

## 2. Từ câu hỏi kinh doanh đến câu hỏi khám phá và xác nhận

Giả sử đội sản phẩm của một nền tảng trực tuyến hỏi:

> “Vì sao người dùng ít hoàn tất đăng ký dùng thử và có nên đơn giản hóa biểu mẫu trên điện thoại?”

Yêu cầu này chứa hai nhiệm vụ:

1. **Khám phá:** kiểm tra tỷ lệ hoàn tất đăng ký theo thiết bị, nguồn truy cập, phiên bản ứng dụng và từng bước của phễu; tìm nơi mất người dùng, lỗi ghi nhận và những thay đổi theo thời gian.
2. **Xác nhận:** sau khi có giả thuyết cụ thể, đánh giá liệu việc dùng biểu mẫu đơn giản hơn có **làm tăng tỷ lệ đăng ký** trong nhóm người dùng di động mục tiêu hay không.

Một quy trình hợp lý:

~~~text
Câu hỏi và quyết định kinh doanh
            |
            v
Xác định định nghĩa chỉ số, nguồn dữ liệu, chất lượng đo lường
            |
            v
EDA: tìm phân khúc, điểm nghẽn, giả thuyết
            |
            v
Ưu tiên một giả thuyết và thiết kế phép kiểm tra
            |
            v
Chốt kế hoạch, dữ liệu/nhóm kiểm tra và quy tắc đánh giá
            |
            v
Phân tích xác nhận trên bằng chứng phù hợp
            |
            v
Diễn giải hiệu ứng, bất định, chi phí và rủi ro
            |
            v
Ra quyết định, theo dõi và tạo dữ liệu cho vòng học tiếp theo
~~~

Nếu EDA phát hiện dữ liệu bị ghi nhận sai, bước tiếp theo là **sửa đo lường** trước khi kiểm định hành vi. Nếu EDA phát hiện một lỗi hệ thống có thể tái hiện rõ và gây hại trực tiếp, có thể cần khắc phục ngay theo quy trình vận hành; không nên hiểu rằng mọi xử lý sự cố đều phải chờ A/B test.

## 3. Ví dụ dữ liệu: khám phá giúp hình thành giả thuyết

Xét bộ số liệu **giả định dành cho học tập** về đăng ký dùng thử trong hai tuần, với cùng quy tắc tính người dùng đủ điều kiện. Mỗi người được đếm một lần trong bảng và thuộc đúng một nhóm thiết bị:

| Thiết bị | Người dùng đủ điều kiện | Người hoàn tất đăng ký | Tỷ lệ hoàn tất |
| --- | ---: | ---: | ---: |
| Di động | 4.000 | 320 | 8,0% |
| Máy tính | 2.000 | 240 | 12,0% |
| **Tổng** | **6.000** | **560** | **9,33%** |

Nhìn từ số liệu, tỷ lệ hoàn tất trên di động thấp hơn máy tính **4 điểm phần trăm**. Đây là **phát hiện mô tả**. Người phân tích có thể tiếp tục khám phá:

- Tỷ lệ giảm mạnh nhất ở bước nhập thông tin, xác minh OTP hay xác nhận hoàn tất?
- Chênh lệch tập trung ở iOS, Android, một số trình duyệt hoặc phiên bản ứng dụng?
- Tốc độ tải trang, mã lỗi, phương thức đăng nhập và nguồn truy cập có khác nhau?
- Có sự kiện bị thiếu, ghi trùng hoặc thay đổi định nghĩa “hoàn tất đăng ký” giữa các nền tảng?
- Người dùng di động và máy tính có khác về nhu cầu, loại chiến dịch, thời gian sử dụng hoặc mức độ quen thuộc với sản phẩm?

Từ đó, đội sản phẩm có thể hình thành giả thuyết:

> **H:** “Với người dùng di động đủ điều kiện, biểu mẫu đơn giản hơn sẽ tăng khả năng hoàn tất đăng ký trong vòng 7 ngày kể từ khi được phân nhóm.”

**Điều chưa được xác nhận:** dữ liệu 8% so với 12% **không chứng minh** biểu mẫu là nguyên nhân. Sự khác biệt giữa thiết bị có thể gắn với cơ cấu người dùng, nguồn truy cập hoặc nhiều yếu tố khác. Hơn nữa, nếu cùng một tập dữ liệu được dùng để thử hàng chục phân khúc rồi lựa chọn chênh lệch lớn nhất, kết quả được chọn có nguy cơ bị thổi phồng do may rủi.

Phát hiện trong bảng là **đầu vào cho kế hoạch xác nhận**, không phải bằng chứng trực tiếp rằng sửa biểu mẫu sẽ tạo ra mức tăng 4 điểm phần trăm.

## 4. Thiết kế phân tích xác nhận: chốt điều gì từ trước?

Khi chuyển sang xác nhận, cần viết một **kế hoạch phân tích** đủ cụ thể để một người khác có thể làm theo mà không phải quyết định lại sau khi xem kết quả.

### 4.1. Viết giả thuyết và kết quả cần đo

Giả sử đội sản phẩm muốn kiểm tra một biểu mẫu đăng ký mới trên di động bằng thử nghiệm A/B:

- **Đối tượng:** người dùng di động mới, đủ điều kiện nhận lời mời dùng thử, thuộc phạm vi thử nghiệm.
- **Can thiệp:** biểu mẫu đơn giản hơn (**B**) so với biểu mẫu hiện tại (**A**).
- **Đơn vị phân nhóm:** định danh người dùng ổn định; một người chỉ được phân vào một nhóm trong suốt thử nghiệm.
- **Chỉ số chính:** tỷ lệ **người được phân nhóm** hoàn tất đăng ký trong vòng 7 ngày, tính cả người không thấy/không mở biểu mẫu sau khi phân nhóm (nguyên tắc *intention-to-treat*).
- **Hiệu ứng quan tâm:** chênh lệch tuyệt đối \(p_B-p_A\), trong đó \(p_B\) và \(p_A\) là xác suất hoàn tất ở hai nhóm trong cùng quần thể mục tiêu.

Có thể phát biểu:

\[
H_0: p_B-p_A=0,\qquad H_1:p_B-p_A\ne0.
\]

Đây là kiểm định **hai phía**, phù hợp khi muốn đánh giá khả năng cải thiện hoặc xấu đi. Nếu mục tiêu kinh doanh và lý do khoa học đòi hỏi giả thuyết một phía, cần chốt lựa chọn đó **trước khi xem kết quả**; không đổi hướng vì dấu của hiệu ứng thuận lợi.

### 4.2. Khóa các quyết định ảnh hưởng đến suy luận

| Thành phần của kế hoạch | Nội dung cần quy định trước |
| --- | --- |
| **Câu hỏi và giả thuyết chính** | So sánh gì, theo chiều nào và trên quần thể nào? |
| **Cách phân nhóm/thiết kế** | Ngẫu nhiên hóa theo người dùng, phương án xử lý người quay lại và tránh nhiễm chéo giữa nhóm. |
| **Chỉ số chính** | Định nghĩa sự kiện hoàn tất, tử số, mẫu số, cửa sổ 7 ngày và nguồn xác thực. |
| **Chỉ số bảo vệ** | Ví dụ: lỗi biểu mẫu, tỷ lệ khiếu nại, đăng ký không hợp lệ hoặc ảnh hưởng doanh thu; không diễn giải như kết quả đã đo nếu chưa có dữ liệu. |
| **Cỡ mẫu và thời gian** | Xác định dựa trên tỷ lệ nền, mức cải thiện tối thiểu có ý nghĩa kinh doanh, mức sai lầm loại I và power; đủ thời gian theo dõi toàn bộ cửa sổ 7 ngày. |
| **Phép phân tích chính** | Ví dụ: chênh lệch hai tỷ lệ, khoảng tin cậy 95%, kiểm định hai phía mức \(\alpha=0{,}05\). |
| **Quy tắc dữ liệu** | Điều kiện hợp lệ, dữ liệu thiếu, trùng, đối soát tracking, ngoại lệ và kế hoạch xử lý khi lỗi ghi nhận. |
| **Phân tích bổ sung** | Các phân khúc, chỉ số phụ và phép kiểm tra độ nhạy được phân biệt với kiểm định chính. |
| **Quy tắc đánh giá** | Tiêu chí triển khai, theo dõi thêm, dừng hoặc điều tra tiếp, tính đến tác động, bất định và chỉ số bảo vệ. |

Việc ghi nhận kế hoạch trước khi mở dữ liệu kết quả (*pre-specification*, hoặc đăng ký trước kế hoạch khi phù hợp) giúp người phân tích tránh việc thay đổi giả thuyết, mẫu số, nhóm hay phép thử để lấy ra một kết luận đẹp.

Đối với nghiên cứu quan sát, vẫn có thể **xác nhận một giả thuyết về mối liên hệ** theo kế hoạch đặt trước. Tuy nhiên, một kiểm định có ý nghĩa thống kê trong dữ liệu quan sát **không tự chứng minh quan hệ nhân quả**. Muốn ước lượng tác động can thiệp, cần thiết kế và giả định nhận dạng nhân quả phù hợp, hoặc dùng thử nghiệm ngẫu nhiên khi khả thi.

## 5. Phân tích ví dụ xác nhận trên dữ liệu thử nghiệm độc lập

Giả sử sau giai đoạn khám phá, nhóm thử nghiệm biểu mẫu mới trong **một đợt dữ liệu khác** với giai đoạn lịch sử ở mục 3. Đối tượng là người dùng di động được phân nhóm ngẫu nhiên; bảng sau là dữ liệu **giả định**, độc lập với bảng dùng để khám phá. Mỗi người có đủ thời gian quan sát 7 ngày:

| Nhóm thử nghiệm | Số người được phân nhóm | Số người hoàn tất trong 7 ngày | Tỷ lệ |
| --- | ---: | ---: | ---: |
| A — Biểu mẫu hiện tại | 2.000 | 200 | 10,0% |
| B — Biểu mẫu mới | 2.000 | 280 | 14,0% |

Hiệu ứng quan sát được:

\[
\hat p_B-\hat p_A=\frac{280}{2.000}-\frac{200}{2.000}
=0{,}14-0{,}10=0{,}04.
\]

Tức là **tăng 4 điểm phần trăm**, tương đương **40% tương đối** so với mức 10% ở nhóm A. “Tăng 40%” ở đây là mức tăng tương đối, **không phải 40 điểm phần trăm**.

Với các giả định chuẩn của phép so sánh hai tỷ lệ độc lập, sai số chuẩn ước lượng không gộp xấp xỉ:

\[
\mathrm{SE}(\hat p_B-\hat p_A)
=\sqrt{\frac{0{,}14(1-0{,}14)}{2.000}
+\frac{0{,}10(1-0{,}10)}{2.000}}
\approx0{,}01026.
\]

Khoảng tin cậy 95% xấp xỉ theo công thức Wald:

\[
0{,}04\pm1{,}96\times0{,}01026
\approx[0{,}0199;\ 0{,}0601].
\]

Nói theo đơn vị dễ hiểu: hiệu ứng quan sát **+4 điểm phần trăm**, khoảng tin cậy xấp xỉ **+2,0 đến +6,0 điểm phần trăm**. Kiểm định hai phía về chênh lệch bằng không, dùng tỷ lệ gộp dưới \(H_0\), cho giá trị \(p\) xấp xỉ **0,0001**. Các phép tính này nhằm minh họa, với mẫu đủ lớn để xấp xỉ chuẩn tương đối phù hợp.

**Cách diễn giải:** trong phạm vi quần thể được ngẫu nhiên hóa và giả sử việc phân nhóm, đo lường, theo dõi được thực hiện đúng kế hoạch, dữ liệu hỗ trợ kết luận biểu mẫu B cải thiện tỷ lệ hoàn tất 7 ngày so với A. Cần tiếp tục kiểm tra chỉ số bảo vệ, lỗi thực thi, chất lượng đăng ký và chi phí trước khi quyết định triển khai rộng.

Không nên diễn giải:

- “Xác suất giả thuyết không đúng là 99,99%”: \(p\)-value **không phải** xác suất giả thuyết \(H_0\) đúng/sai.
- “Có 95% xác suất hiệu ứng thật nằm trong khoảng vừa tính”: với cách diễn giải tần suất học cổ điển, **phương pháp tạo khoảng** có mức bao phủ dài hạn 95% dưới các giả định, không gán xác suất 95% cho một tham số cố định sau khi đã thấy dữ liệu.
- “Đây là mức tăng chắc chắn ở mọi quốc gia, thiết bị và mọi thời điểm”: kết quả ngoại suy cần xét khác biệt quần thể và bối cảnh.

Lưu ý: tỷ lệ 10% ở nhóm A của thử nghiệm không bắt buộc bằng 8% ở nhóm di động của dữ liệu khám phá vì **giai đoạn, đối tượng và điều kiện quan sát có thể khác nhau**. Không gộp hai bộ số liệu này thành cùng một thí nghiệm.

### 5.1. Minh họa bằng Python

Đoạn mã dưới đây mô tả hai pha riêng biệt: tính tỷ lệ mô tả để **tìm giả thuyết** và tính chênh lệch/khoảng tin cậy/kiểm định cho **giả thuyết đã chốt**. Các số đều là dữ liệu giả định được nêu ở trên.

~~~python
import pandas as pd
from scipy.stats import norm

# Pha 1 — khám phá dữ liệu lịch sử: chưa suy ra nhân quả.
history = pd.DataFrame([
    {"device": "mobile", "users": 4000, "completed": 320},
    {"device": "desktop", "users": 2000, "completed": 240},
])
assert (history["completed"] <= history["users"]).all()
history["rate"] = history["completed"] / history["users"]
print(history[["device", "rate"]])

# Pha 2 — xác nhận trên dữ liệu thử nghiệm ĐỘC LẬP.
# Quy tắc phân tích, cửa sổ quan sát và alpha đã chốt từ trước.
ab = pd.DataFrame([
    {"group": "A", "assigned": 2000, "completed_7d": 200},
    {"group": "B", "assigned": 2000, "completed_7d": 280},
]).set_index("group")
assert (ab["completed_7d"] <= ab["assigned"]).all()

n_a, n_b = int(ab.loc["A", "assigned"]), int(ab.loc["B", "assigned"])
x_a = int(ab.loc["A", "completed_7d"])
x_b = int(ab.loc["B", "completed_7d"])
p_a, p_b = x_a / n_a, x_b / n_b
effect = p_b - p_a

# Khoảng tin cậy Wald (xấp xỉ chuẩn, SE không gộp).
se_ci = (p_a * (1 - p_a) / n_a + p_b * (1 - p_b) / n_b) ** 0.5
ci_low = effect - 1.96 * se_ci
ci_high = effect + 1.96 * se_ci

# Kiểm định z hai tỷ lệ, dùng tỷ lệ gộp dưới H0.
pooled = (x_a + x_b) / (n_a + n_b)
se_h0 = (pooled * (1 - pooled) * (1 / n_a + 1 / n_b)) ** 0.5
z_stat = effect / se_h0
p_value = 2 * norm.sf(abs(z_stat))

print(f"Difference: {effect * 100:.2f} percentage points")
print(f"Approx. 95% CI: [{ci_low * 100:.2f}, {ci_high * 100:.2f}] pp")
print(f"Two-sided p-value: {p_value:.6f}")
~~~

Trong một phân tích thực tế, có thể dùng khoảng tin cậy có tính chất thống kê tốt hơn cho chênh lệch hai tỷ lệ (ví dụ phương pháp Newcombe) và xử lý cấu trúc dữ liệu, phân tầng hoặc phân cụm nếu thiết kế yêu cầu. Đoạn mã này **không thực hiện bước chọn giả thuyết từ thử nghiệm** và không thể thay thế kiểm tra thực thi ngẫu nhiên hóa.

## 6. Vì sao chọn giả thuyết sau khi thấy dữ liệu gây sai lệch?

Trong EDA, thử nhiều phép so sánh là bình thường. Vấn đề xuất hiện khi nhà phân tích **chỉ công bố phép có kết quả thuận lợi** rồi dùng kết quả đó như thể phép thử đã được định trước.

Giả sử dưới giả thuyết không, mỗi kiểm định độc lập có xác suất **5%** cho kết quả dương tính giả ở ngưỡng \(0{,}05\). Nếu chạy 20 kiểm định độc lập, xác suất có **ít nhất một** dương tính giả là:

\[
1-(1-0{,}05)^{20}\approx64{,}2\%.
\]

Con số 64,2% chỉ áp dụng cho ví dụ giả định **20 kiểm định độc lập**, tất cả giả thuyết không đều đúng và các điều kiện kiểm định được thỏa mãn. Trong phân tích kinh doanh, các phép thử thường có tương quan nên không thể dùng đúng con số này cho mọi trường hợp. Điểm cần hiểu là **số cơ hội tìm thấy kết quả “đẹp” càng nhiều, nguy cơ nhầm nhiễu thành phát hiện càng cao**.

Các biểu hiện thường gặp:

| Hành vi | Vấn đề | Cách xử lý |
| --- | --- | --- |
| **p-hacking**: đổi mẫu, ngưỡng, mô hình hoặc phép thử đến khi \(p<0{,}05\) | Mức sai lầm danh nghĩa không còn phản ánh toàn bộ quá trình chọn kết quả. | Khóa phép phân tích chính từ trước; ghi nhận mọi thay đổi và phân loại là hậu nghiệm. |
| **HARKing**: phát biểu giả thuyết sau khi biết kết quả nhưng viết như đã có từ trước | Che giấu bước chọn giả thuyết dựa trên dữ liệu. | Nêu rõ giả thuyết phát sinh sau EDA và kiểm tra lại ở dữ liệu độc lập. |
| **Săn phân khúc** | So sánh quá nhiều nhóm rồi công bố nhóm có mức tăng lớn nhất. | Phân biệt nhóm định trước và nhóm khám phá; kiểm soát nhiều phép thử hoặc xác nhận lại. |
| **Nhìn kết quả liên tục rồi dừng khi đạt ngưỡng** | Quy tắc dừng tùy dữ liệu làm tăng nguy cơ dương tính giả khi dùng phép kiểm định cố định thông thường. | Chốt thời gian/cỡ mẫu, hoặc dùng phương pháp giám sát tuần tự được thiết kế phù hợp. |
| **Chọn chỉ số sau khi xem kết quả** | Kết quả dễ được tô đẹp bằng cách thay KPI chính. | Khóa chỉ số chính và các chỉ số bảo vệ, báo cáo cả kết quả không thuận lợi. |

Nếu có nhiều giả thuyết xác nhận, cần xác định **họ phép kiểm định** và cách kiểm soát lỗi phù hợp. Chẳng hạn, phương pháp Holm có thể kiểm soát tỷ lệ sai lầm theo họ (*family-wise error rate*), còn Benjamini–Hochberg thường được dùng để kiểm soát tỷ lệ phát hiện sai kỳ vọng (*false discovery rate*) trong điều kiện áp dụng phù hợp. Không có một phương pháp chỉnh nhiều phép thử đúng cho mọi mục tiêu; lựa chọn phải gắn với chi phí đưa ra kết luận sai và cơ chế chọn kiểm định.

### Phát hiện sau EDA có thể được kiểm chứng thế nào?

Có ba cách thường gặp:

1. **Dữ liệu độc lập:** dùng giai đoạn, mẫu hoặc quần thể mới để kiểm tra giả thuyết đã hình thành ở tập khám phá. Định nghĩa và phương pháp kiểm tra được chốt trước khi xem kết quả mới.
2. **Tách tập dữ liệu trước khi khám phá:** dùng tập *discovery* để đề xuất giả thuyết, giữ tập *holdout* không xem cho bước xác nhận. Cần giữ độc lập thực chất, tránh rò rỉ người dùng, thời gian hoặc các lần thử lặp lại trên holdout.
3. **Phương pháp suy luận điều chỉnh cho chọn mô hình/kiểm định:** áp dụng kỹ thuật được thiết kế cho kiểm định nhiều lần hoặc lựa chọn mô hình, khi bài toán và giả định cho phép.

Không có nghĩa mọi khám phá đều phải có kiểm định p-value. Nhiều phát hiện EDA dùng để **ưu tiên điều tra**, sửa lỗi dữ liệu, lựa chọn phân khúc hoặc đặt câu hỏi cho cuộc phỏng vấn khách hàng. Khi ra quyết định lớn dựa trên tuyên bố về tác động, nhu cầu kiểm chứng độc lập trở nên cao hơn.

## 7. Đặt EDA và xác nhận vào một kế hoạch phân tích đầy đủ

Đối với một yêu cầu kinh doanh, có thể trình bày kế hoạch hai pha:

| Nội dung | Pha khám phá | Pha xác nhận |
| --- | --- | --- |
| **Quyết định cần hỗ trợ** | Tìm nguyên nhân khả dĩ khiến đăng ký dùng thử thấp. | Quyết định có triển khai biểu mẫu đơn giản hơn cho người dùng di động không. |
| **Dữ liệu** | Log sự kiện, phễu đăng ký, phiên bản, phân khúc, chất lượng tracking. | Nhóm ngẫu nhiên A/B hoặc thiết kế đánh giá có khả năng nhận dạng tác động. |
| **Đầu ra** | Bản đồ điểm nghẽn, mức độ ảnh hưởng, các giả thuyết ưu tiên. | Ước lượng chênh lệch tỷ lệ hoàn tất 7 ngày và độ bất định theo kế hoạch đã chốt. |
| **Tiêu chí hoàn thành** | Mô tả đủ rõ vấn đề và có giả thuyết có thể kiểm chứng. | Có kết quả kiểm định, kiểm tra chất lượng thử nghiệm, chỉ số bảo vệ và khuyến nghị có điều kiện. |
| **Thông điệp gửi người ra quyết định** | “Có dấu hiệu X; cần kiểm chứng cơ chế Y.” | “Dưới thiết kế và giả định Z, thay đổi B có hiệu ứng ước lượng K, với khoảng bất định và giới hạn L.” |

Một số nguyên tắc thực hành:

- **Theo dõi nguồn gốc giả thuyết:** ý tưởng từ phỏng vấn, kinh nghiệm chuyên gia, dữ liệu lịch sử hay một lần quét nhiều nhóm?
- **Duy trì nhật ký quyết định phân tích:** ghi phạm vi, phiên bản dữ liệu, lý do thay đổi, thời điểm đóng băng kế hoạch và các phân tích đã thử.
- **Phân biệt bằng chứng cho mô tả, dự báo và nhân quả:** mô hình dự báo đạt độ chính xác cao không chứng minh một biến đầu vào là nguyên nhân; thử nghiệm can thiệp cũng không tự đảm bảo dự báo tốt ngoài quần thể đã nghiên cứu.
- **Đánh giá tác động thực tế:** sự khác biệt có ý nghĩa thống kê chưa chắc đủ lớn để bù chi phí phát triển, vận hành hoặc rủi ro.
- **Tránh nhầm “không có ý nghĩa thống kê” với “không có tác động”:** nếu khoảng tin cậy còn rộng, dữ liệu có thể chưa đủ để phân biệt không có tác động và có tác động đáng kể.

Trong các nhiệm vụ khác của **DATA_ANALYTICS**, nguyên tắc này vẫn có ích. Với **phân khúc**, dùng EDA tìm nhóm và kiểm tra độc lập các tuyên bố về hiệu quả chương trình. Với **dự báo**, khám phá mùa vụ/ngoại lệ trên tập huấn luyện rồi đánh giá quy trình dự báo ở dữ liệu tương lai chưa dùng để chọn mô hình. Với **kiểm định giả thuyết**, chốt trước đơn vị quan sát, câu hỏi, kiểm định và tiêu chí suy luận. Với **thử nghiệm**, chốt can thiệp, ngẫu nhiên hóa, KPI và quy tắc dừng trước khi xem kết quả.

## 8. Các nhầm lẫn cần tránh

| Phát biểu | Vì sao chưa chính xác? | Cách nói phù hợp hơn |
| --- | --- | --- |
| “EDA không được tính toán kiểm định.” | EDA có thể dùng các phép tính thống kê để khám phá; vấn đề là không được diễn giải kiểm định được chọn hậu nghiệm như một xác nhận định trước. | “Các kết quả kiểm định trong EDA có tính gợi ý và cần xét việc lựa chọn giả thuyết.” |
| “Đã có \(p<0{,}05\), giả thuyết chắc chắn đúng.” | p-value phụ thuộc thiết kế, giả định, quy tắc chọn phép thử và không cho xác suất giả thuyết đúng. | “Kết quả không phù hợp với giả thuyết không ở mức quy định, nếu các giả định và kế hoạch hợp lệ.” |
| “Chúng ta chạy A/B là đủ để chắc chắn có nhân quả.” | Ngẫu nhiên hóa có thể bị triển khai sai; dữ liệu thiếu, nhiễm chéo hoặc đo lường lỗi làm sai kết luận. | “A/B được thực hiện đúng tạo cơ sở mạnh để ước lượng tác động trong phạm vi thử nghiệm.” |
| “Không thấy khác biệt có ý nghĩa, tức hai phương án tương đương.” | Không bác bỏ \(H_0\) không chứng minh tương đương. | “Nếu muốn khẳng định tương đương, cần thiết kế kiểm định tương đương với biên đã xác định trước.” |
| “Khám phá trên dữ liệu rồi kiểm định lại ngay trên dữ liệu đó là xác nhận độc lập.” | Dữ liệu đã tham gia chọn giả thuyết; kiểm định thông thường có thể lạc quan. | “Cần tập kiểm tra độc lập hoặc phương pháp suy luận tính đến quá trình lựa chọn.” |
| “Hệ số tương quan xác nhận chiến dịch gây tăng doanh thu.” | Liên hệ thống kê không đủ loại trừ biến gây nhiễu và nguyên nhân ngược. | “Muốn đo tác động của chiến dịch, cần thiết kế nhận dạng nhân quả phù hợp.” |

## 9. Bài tập thực hành

### Tình huống

Một nhóm dữ liệu phân tích **30 phân khúc khách hàng** trong dữ liệu lịch sử và nhận thấy một phân khúc có tỷ lệ mua hàng cao bất thường khi nhận thông báo khuyến mãi. Từ đó, nhóm muốn tuyên bố “thông báo khiến phân khúc này mua nhiều hơn”, rồi áp dụng cho toàn bộ người dùng.

Nhóm cũng dự định thực hiện thử nghiệm ngẫu nhiên riêng cho phân khúc đó. Các quyết định ban đầu còn mở: chọn tỷ lệ nhấp hay tỷ lệ mua làm KPI chính, kết thúc thử nghiệm vào ngày cố định hay “khi đạt p-value đẹp”, và có cho phép loại bỏ người không mở thông báo khỏi phân tích hay không.

Hãy trả lời:

1. Phát hiện trên 30 phân khúc thuộc **khám phá** hay **xác nhận**? Vì sao?
2. Đâu là **giả thuyết** có thể kiểm tra trong thử nghiệm mới? Viết KPI chính với tử số, mẫu số và cửa sổ thời gian.
3. Trước khi thu thập kết quả thử nghiệm, cần khóa những quyết định nào để kết quả xác nhận có giá trị?
4. Tại sao không nên chỉ phân tích người đã mở thông báo nếu mục tiêu là đo tác động của việc **gửi thông báo**?
5. Nếu kiểm định KPI chính không đạt ngưỡng ý nghĩa đã chốt nhưng một trong 15 chỉ số phụ có \(p<0{,}05\), nên trình bày kết luận như thế nào?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. **Khám phá.** Phân khúc được chọn sau khi kiểm tra nhiều nhóm; phát hiện có thể phản ánh khác biệt về hành vi nền hoặc dao động ngẫu nhiên. Chưa thể suy ra tác động nhân quả của thông báo.
2. Ví dụ: “Trong những người đủ điều kiện thuộc phân khúc được xác định trước, ngẫu nhiên hóa gửi thông báo và không gửi làm thay đổi tỷ lệ người thực hiện ít nhất một giao dịch hợp lệ trong 7 ngày kể từ lúc phân nhóm hay không?”. **Tử số:** số người được phân nhóm có giao dịch hợp lệ trong 7 ngày. **Mẫu số:** toàn bộ người được phân nhóm hợp lệ; so sánh theo nhóm được chỉ định.
3. Cần chốt đối tượng và cách ngẫu nhiên hóa, nội dung can thiệp, KPI chính và chỉ số bảo vệ, nguồn sự kiện, cách xử lý thiếu/trùng, cửa sổ 7 ngày, phương pháp phân tích, mức ý nghĩa, cỡ mẫu theo power và mức hiệu ứng đáng quan tâm, quy tắc dừng và các phép phân tích phụ.
4. Việc **mở thông báo** xảy ra sau khi được phân nhóm và có thể liên quan đến mức quan tâm mua hàng. Chỉ giữ người mở sẽ phá vỡ tính so sánh ban đầu, tạo sai lệch chọn mẫu; phân tích theo phân nhóm được chỉ định phù hợp hơn để đánh giá tác động của chính sách gửi.
5. Không nên tuyên bố thử nghiệm đã xác nhận hiệu quả chính. Báo cáo kết quả KPI chính cùng hiệu ứng và khoảng tin cậy; nêu chỉ số phụ như **phát hiện khám phá**, kèm số phép thử và cách xử lý so sánh nhiều lần (nếu có), rồi đề xuất kiểm chứng riêng trước khi ra quyết định lớn.

</details>

## Ghi nhớ

- **Phân tích khám phá** giúp tìm mẫu hình, vấn đề và giả thuyết. Tính linh hoạt là ưu điểm, miễn là công khai quá trình khám phá.
- **Phân tích xác nhận** đánh giá giả thuyết và tiêu chí đã định trước trên bằng chứng phù hợp; phải tính đến thiết kế, độ bất định và quá trình lựa chọn phép thử.
- **Dùng cùng dữ liệu để chọn và xác nhận một phát hiện mà không điều chỉnh** dễ làm mức tin cậy bị thổi phồng.
- **Kết luận hữu ích cho kinh doanh** cần diễn giải hiệu ứng, phạm vi áp dụng, độ bất định, chỉ số bảo vệ và chi phí trước khi quyết định hành động.

Một nhà phân tích giỏi biết lúc nào cần **mở rộng câu hỏi để khám phá** và lúc nào phải **khóa câu hỏi để kiểm chứng**. Khả năng chuyển đổi đúng giữa hai pha là nền tảng để đưa ra khuyến nghị dữ liệu đáng tin cậy.
