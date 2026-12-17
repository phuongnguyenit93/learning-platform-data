# Kiểm định một phía, hai phía và cách lựa chọn trước phân tích

> **Chương:** Kiểm định giả thuyết cơ bản  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu. Dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** phân biệt kiểm định một phía và hai phía; đặt đúng giả thuyết không và giả thuyết đối; hiểu p-value theo hướng kiểm định; **chọn chiều kiểm định, mức ý nghĩa và quy tắc quyết định trước khi xem kết quả**; so sánh khoảng tin cậy tương ứng; nhận diện việc đổi phía sau phân tích, xem dữ liệu nhiều lần và nhầm ý nghĩa thống kê với tác động kinh doanh.

## 1. Câu hỏi kinh doanh quyết định loại kiểm định

Nhóm vận hành thử một quy trình giao hàng mới. Người quản lý có thể hỏi hai câu khác nhau:

1. **Câu hỏi có hướng:** “Quy trình mới có giúp **giảm** thời gian giao trung bình xuống dưới 30 phút không?”
2. **Câu hỏi không định hướng:** “Quy trình mới có làm thời gian giao trung bình **khác** 30 phút không, bất kể tăng hay giảm?”

Cả hai cùng sử dụng thời gian giao hàng, nhưng **không phải cùng một giả thuyết thống kê**. Câu đầu tiên quan tâm **một hướng giảm**; câu thứ hai quan tâm **hai hướng**. Một kết quả có thể đạt ngưỡng trong kiểm định một phía nhưng chưa đạt trong kiểm định hai phía mà **không có mâu thuẫn toán học**, vì tiêu chuẩn và tập kết quả được xem là bằng chứng mạnh đã khác nhau.

**Nguyên tắc quan trọng nhất:** quyết định kiểm định một phía hay hai phía **dựa trên câu hỏi, rủi ro và kế hoạch phân tích trước khi nhìn dữ liệu kiểm định**. Không được xem kết quả trước rồi chọn phía cho p-value nhỏ hơn.

## 2. Đặt giả thuyết H0 và H1 theo tham số thật

Gọi `\mu` là **thời gian giao hàng trung bình trong tổng thể mục tiêu khi áp dụng quy trình mới**, tính bằng phút. Giả sử **30 phút** là mốc chuẩn đã được xác định có căn cứ trước phân tích.

| Mục tiêu | Giả thuyết không `H_0` | Giả thuyết đối `H_1` | Loại kiểm định |
|:--|:--|:--|:--|
| Tìm bằng chứng thời gian **giảm** | `\mu \ge 30` | `\mu < 30` | **Một phía trái** (*left-tailed*). |
| Tìm bằng chứng thời gian **tăng** | `\mu \le 30` | `\mu > 30` | **Một phía phải** (*right-tailed*). |
| Tìm bằng chứng có **thay đổi bất kỳ** | `\mu = 30` | `\mu \ne 30` | **Hai phía** (*two-sided*). |

Trong các kiểm định một phía này, p-value được tính ở **ranh giới `\mu_0=30`** của giả thuyết không; đây là điểm khiến dữ liệu cực đoan theo hướng đối dễ xuất hiện nhất trong lớp giả thuyết không, dưới mô hình minh họa sẽ dùng.

Một kiểm định **không thể đồng thời là “hai phía cho cả thay đổi” và “chỉ báo thành công khi giảm” mà không định nghĩa quy tắc rõ**. Doanh nghiệp có thể theo dõi **một chỉ tiêu chính một phía** về cải thiện và đồng thời dùng **chỉ tiêu an toàn** để phát hiện suy giảm ở những mặt khác; nhưng các quyết định này phải được lập kế hoạch, không thêm tùy tiện sau khi đã thấy dữ liệu.

### 2.1. Đừng nhầm H0 với “chắc chắn không có tác động”

`H_0` là mô hình/tập giá trị được dùng để **đánh giá mức bất thường của dữ liệu**. Bác bỏ `H_0` ở ngưỡng đã chọn có nghĩa dữ liệu cung cấp đủ bằng chứng chống lại `H_0` theo mô hình, **không phải chứng minh chắc chắn `H_1` đúng**.

Ngược lại, **không bác bỏ `H_0` không chứng minh `H_0` đúng**, càng không đủ để nói hai quy trình “giống nhau”, “tương đương” hoặc “an toàn”. Muốn xác nhận tương đương hoặc không kém hơn cần **biên thực tiễn, giả thuyết và thiết kế kiểm định riêng**.

## 3. Phía của kiểm định quyết định p-value như thế nào?

Giả sử mô hình kiểm định dùng thống kê `Z` có phân bố chuẩn tắc khi `H_0` ở ranh giới và quan sát được giá trị `z_{\mathrm{obs}}`. Gọi `\Phi` là hàm phân phối tích lũy chuẩn tắc.

| Kiểm định | p-value đối với số liệu quan sát | “Cực đoan” nghĩa là gì? |
|:--|:--|:--|
| Một phía trái, `H_1:\mu<\mu_0` | `p_{\text{trái}}=\Phi(z_{\mathrm{obs}})` | Kết quả **nhỏ như hoặc nhỏ hơn** số quan sát. |
| Một phía phải, `H_1:\mu>\mu_0` | `p_{\text{phải}}=1-\Phi(z_{\mathrm{obs}})` | Kết quả **lớn như hoặc lớn hơn** số quan sát. |
| Hai phía, `H_1:\mu\ne\mu_0` | `p_{\text{hai}}=2\Phi(-|z_{\mathrm{obs}}|)` | Độ lệch **lớn tương đương theo cả hai hướng** của phân bố chuẩn đối xứng. |

Trong ví dụ phân bố chuẩn đối xứng, `p_{\text{hai}}` bằng **hai lần p-value một phía theo hướng của kết quả quan sát**. Đây **không phải công thức áp dụng máy móc cho mọi kiểm định**: kiểm định rời rạc hoặc thống kê có phân bố không đối xứng có thể định nghĩa p-value hai phía theo cách khác.

**Giả sử kết quả thực tế nghiêng về giảm** (thống kê âm): p-value cho giả thuyết “giảm” nhỏ hơn p-value cho “tăng”. Nếu đã chốt kiểm định theo hướng **tăng**, không được tự đổi sang kiểm định “giảm” chỉ vì dữ liệu giảm.

### 3.1. p-value không phải những điều sau

- Không phải **xác suất `H_0` là đúng**.
- Không phải xác suất kết quả “chỉ do ngẫu nhiên”, không điều kiện.
- Không phải tỷ lệ phần trăm **tác động thực tế** hoặc mức cải thiện.
- Không phải xác suất lần thử nghiệm tiếp theo sẽ có cùng dấu.

Định nghĩa phù hợp: **nếu mô hình và giả thuyết không đúng**, p-value là xác suất thấy một thống kê kiểm định **cực đoan ít nhất như quan sát theo tiêu chuẩn đã định trước**. Nó phụ thuộc cả **phía của kiểm định**, mô hình và thiết kế thu thập dữ liệu.

## 4. Ví dụ số: một phía đạt ngưỡng, hai phía chưa đạt

**Đây là dữ liệu giả định độc lập để học tập**, không phải số đo thực tế của đội giao hàng.

Nhóm vận hành xác định **trước khi quan sát mẫu**:

- **Tổng thể:** đơn giao hàng thuộc một quy trình mới trong khung giờ và khu vực đã xác định, theo một kỳ đánh giá đã chốt.
- **Tham số quan tâm:** `\mu` = thời gian giao trung bình (phút/đơn) của tổng thể đó.
- **Mốc chuẩn cố định:** `\mu_0=30` phút; giả định mốc này đã được xác định độc lập và **không có sai số ước lượng cần cộng vào SE**. Nếu 30 phút chỉ là trung bình ước lượng từ một mẫu lịch sử, cần dùng phương pháp so sánh **hai mẫu/thiết kế thích hợp**, không coi nó là hằng số chắc chắn.
- **Cỡ mẫu:** `n=64` đơn chọn theo một cách cho phép coi các quan sát độc lập và cùng phân bố phù hợp với mục tiêu; không có việc nhiều đơn cùng tài xế/ca tạo tương quan chưa xử lý.
- **Độ lệch chuẩn tổng thể được biết:** `\sigma=8` phút từ một cơ sở độc lập được giả định đáng tin và ổn định. Đây là **giả định sư phạm mạnh** để dùng z-test. Trong dữ liệu thực, `\sigma` thường **không biết**, lúc đó cần t-test hoặc phương pháp mô hình/thiết kế phù hợp.
- **Trung bình mẫu quan sát:** `\bar x=28,2` phút.
- **Ngưỡng quyết định:** `\alpha=0,05`, chốt trước và chỉ xem mẫu một lần theo kế hoạch.
- **Câu hỏi chính đã đăng ký trước:** “Có bằng chứng thời gian **giảm** dưới 30 phút?” → `H_1:\mu<30`.

**Thống kê kiểm định z** dưới giả thuyết tại ranh giới:

\[
SE(\bar X)=\frac{\sigma}{\sqrt n},\qquad
z_{\mathrm{obs}}=\frac{\bar x-\mu_0}{\sigma/\sqrt n}.
\]

```text
SE = 8 / sqrt(64) = 8/8 = 1 phút.
z  = (28,2 − 30) / 1 = −1,8.
Chênh lệch quan sát = −1,8 phút/đơn.
```

### 4.1. Ba phép kiểm định trên **cùng** thống kê

| Câu hỏi/giả thuyết đối | p-value minh họa | So với `\alpha=0,05` | Kết luận theo quy tắc |
|:--|--:|:--|:--|
| **Một phía trái:** `\mu<30` | `\Phi(-1,8)≈0,0359` | **0,0359 < 0,05** | **Bác bỏ `H_0:\mu\ge30`** theo phương án đã chốt; có bằng chứng trung bình dưới 30. |
| **Một phía phải:** `\mu>30` | `1-\Phi(-1,8)≈0,9641` | **0,9641 > 0,05** | Không bác bỏ `H_0:\mu\le30`; không có bằng chứng theo hướng tăng. |
| **Hai phía:** `\mu\ne30` | `2\Phi(-1,8)≈0,0719` | **0,0719 > 0,05** | Không bác bỏ `H_0:\mu=30` ở mức hai phía 5%. |

**Điều cần hiểu:** số liệu mẫu, `z=-1,8` và SE **không thay đổi**. Khác biệt là **tập kết quả được tính là bất thường dưới `H_0`**. Nếu câu hỏi chính đã chốt là giảm, kết luận của phép kiểm định một phía trái có thể được báo đúng như trên. Nhưng nếu ban đầu nhóm cần phát hiện **bất cứ thay đổi nào**, không được đổi thành một phía sau khi thấy `\bar x=28,2` để “đạt p < 0,05”.

**Không được nói:** “Kiểm định hai phía chứng minh quy trình không thay đổi.” Kết quả `p≈0,0719` chỉ là **chưa đủ bằng chứng bác bỏ** ở mức 5% theo kế hoạch hai phía và giả định của ví dụ.

### 4.2. Sự khác biệt 1,8 phút có đủ lớn để triển khai không?

Hiệu ứng quan sát là **giảm 1,8 phút/đơn**, tương đương giảm `1,8/30=6%` so với mốc 30 phút trong ví dụ. Đây là **mức chênh lệch quan sát**, chưa phải kết luận chắc chắn về cải thiện bền vững hoặc lợi ích tài chính.

Giả sử doanh nghiệp yêu cầu **cải thiện ít nhất 2 phút/đơn** mới đáng đầu tư. Câu hỏi cần chứng minh **cải thiện hơn 2 phút** có thể viết:

```text
H0: μ ≥ 28 phút.
H1: μ < 28 phút.
```

Tính tại ranh giới 28:

```text
z = (28,2 − 28) / 1 = +0,2.
p một phía trái = Φ(0,2) ≈ 0,5793.
```

Không bác bỏ `H_0` ở mức 5%; dữ liệu **không đủ bằng chứng** rằng trung bình **dưới 28 phút**, tức đã cải thiện **hơn 2 phút**. Câu hỏi “có giảm so với 30?” và “có giảm đủ 2 phút?” là **hai mục tiêu khác nhau**, phải lựa chọn và kiểm soát việc kiểm định nhiều mục tiêu trước khi phân tích.

Với quyết định vận hành, cần cân nhắc **chi phí triển khai, mức cải thiện tối thiểu có ý nghĩa, ảnh hưởng đuôi phân bố thời gian và rủi ro ở các khu vực**. `p<0,05` cho một câu hỏi thống kê không tự cho biết ROI hay tính khả thi.

## 5. Khoảng tin cậy phải tương ứng với câu hỏi và chiều kiểm định

Từ ví dụ `n=64`, `\bar x=28,2`, `SE=1`, giả sử mô hình z phù hợp:

### 5.1. Khoảng tin cậy 95% **hai phía**

\[
\bar x \pm z_{0.975}SE
\]

Với `z_{0.975}≈1,95996`:

```text
95% CI hai phía
= 28,2 ± 1,95996 × 1
≈ [26,24; 30,16] phút.
```

Khoảng này **chứa 30**, nhất quán với việc kiểm định **hai phía** mức 5% **không bác bỏ** `H_0:\mu=30`.

### 5.2. Cận trên tin cậy 95% **một phía** cho câu hỏi giảm

Khi muốn kiểm tra `\mu<30`, thông tin tương ứng là **cận trên một phía**:

\[
\mu \le U,\qquad U=\bar x+z_{0.95}SE.
\]

Với `z_{0.95}≈1,64485`:

```text
95% cận trên một phía U
= 28,2 + 1,64485 × 1
≈ 29,845 phút.
```

Vì **29,845 < 30**, cận trên một phía nằm dưới mốc 30, nhất quán với kiểm định **một phía trái** `p≈0,0359 < 0,05`.

Một **cận trên một phía 95% không giống một khoảng hai phía 95%**. Dưới mô hình chuẩn đối xứng, cận trên 95% có cùng điểm cắt phía trên với **khoảng hai phía 90%**, nhưng không được thay nhãn một cách tùy tiện. Báo cáo cần ghi rõ **một phía/hai phía, độ tin cậy, đơn vị và phương pháp**.

### 5.3. Khoảng tin cậy không phải dự báo từng đơn

Khoảng trên dành cho **trung bình tổng thể `\mu`**, không có nghĩa 95% các **đơn giao hàng riêng lẻ** sẽ hoàn tất trong khoảng 26,24–30,16 phút. Khoảng dự đoán cho một đơn mới phải phản ánh **biến thiên giữa các đơn**, vốn lớn hơn bất định của trung bình mẫu.

**Diễn giải tần suất học:** nếu lặp quy trình lấy mẫu và dựng khoảng theo thiết kế phù hợp nhiều lần, khoảng được tính đúng sẽ bao phủ tham số cố định ở tỷ lệ mục tiêu (ví dụ 95%). Không diễn giải rằng sau khi đã quan sát dữ liệu, tham số cố định ngẫu nhiên có “95% xác suất” nằm trong khoảng theo nghĩa suy luận tần suất học.

## 6. Chọn một phía hay hai phía **trước khi phân tích**

### 6.1. Khi kiểm định hai phía thường phù hợp

- Câu hỏi là **“có thay đổi hay không?”**, cả tăng và giảm đều có thể quan trọng.
- Kết quả bất lợi theo hướng ngược lại **cũng sẽ dẫn đến hành động kinh doanh**, ví dụ thời gian giao tăng phải được phát hiện.
- Chưa có cơ sở khoa học/nghiệp vụ để tuyên bố chỉ một hướng mới có ý nghĩa.
- Cần phân tích kiểm chứng chung, trong đó kết quả hai hướng đều được xem là bằng chứng chống lại mốc chuẩn.

### 6.2. Khi kiểm định một phía có thể có căn cứ

- Giả thuyết có **hướng rõ và có lý do trước khi nhìn dữ liệu**.
- Nhà phân tích thực sự chỉ muốn xác nhận **một tiêu chuẩn theo hướng đó**, không “thưởng” thêm bằng chứng nếu dữ liệu đổi hướng.
- Mức ý nghĩa, mẫu, thước đo, tiêu chuẩn loại trừ, thời điểm dừng và cách xử lý kết quả **ngược hướng** được quy định trước.
- Cách xử lý **tác hại** được ghi trong chỉ số an toàn hoặc kế hoạch khác khi phù hợp; một kiểm định cải thiện một phía **không xác nhận độ an toàn toàn diện**.

Ví dụ, một quy trình mới chỉ được triển khai nếu có đủ bằng chứng thời gian giao **thấp hơn mốc** với cùng tiêu chuẩn đo. Khi đó kiểm định một phía trái là lựa chọn hợp lý **nếu đã được chốt trước**. Nhưng nếu dữ liệu bất ngờ cho thấy thời gian **cao hơn rất nhiều**, kiểm định một phía trái sẽ có p-value gần 1: không được suy rằng “không có vấn đề”; phải báo ước lượng, khoảng tin cậy, chỉ số an toàn và đánh giá ảnh hưởng ngược hướng theo kế hoạch.

### 6.3. Bảng lựa chọn trước phân tích

| Câu hỏi cần chốt | Lựa chọn phải ghi trước khi xem kết quả |
|:--|:--|
| Đối tượng và KPI nào? | Ví dụ **phút/đơn**, từ lúc nhận đơn đến giao thành công; đơn hoàn tất trong kỳ. |
| Tham số mục tiêu (*estimand*) là gì? | Trung bình `\mu` của tổng thể nào, đơn vị nào độc lập? |
| Mốc `\mu_0` lấy từ đâu? | Mức mục tiêu đã ký duyệt, quy chuẩn nghiệp vụ hay số ước lượng lịch sử? |
| Hướng nghiên cứu? | Giảm, tăng hay **bất kỳ thay đổi**; `H_0/H_1` chính xác. |
| Ngưỡng ý nghĩa và mức cải thiện đáng kể? | `\alpha=0,05` và ngưỡng thực tiễn (ví dụ cải thiện ít nhất 2 phút). |
| Thiết kế đo và cỡ mẫu? | Cách chọn đơn, phân tầng/cụm, số mẫu dự định, giả định biến thiên và power. |
| Có nhiều KPI hoặc nhiều lần xem dữ liệu? | Kế hoạch điều chỉnh multiplicity và quy tắc dừng/đọc kết quả. |
| Khi nào kết luận và triển khai? | Quy tắc hành động kèm chi phí, độ tin cậy, an toàn và giới hạn. |

**Trước khi phân tích** không nhất thiết phải là một thủ tục đăng ký chính thức cho mọi phân tích nội bộ, nhưng tối thiểu phải có **bản kế hoạch có thời điểm, phiên bản và khả năng kiểm tra** được chốt trước khi kết quả chính được xem. Khi đây là một thử nghiệm quan trọng, việc đăng ký trước hoặc phê duyệt kế hoạch phân tích giúp giảm lựa chọn tùy tiện sau khi thấy số liệu.

## 7. Những thực hành làm p-value mất ý nghĩa danh nghĩa

### 7.1. Đổi chiều kiểm định sau khi đã thấy dấu

Tình huống sai:

```text
Trước: “Chúng ta muốn biết thời gian có thay đổi không.”
Sau khi thấy 28,2: “Vì kết quả giảm nên chuyển sang một phía trái.”
Kết quả trình bày: p=0,0359 thay vì p=0,0719, không ghi việc đổi mục tiêu.
```

Đây là **chọn kiểm định theo dữ liệu** (*post-hoc switching*). Nếu cho phép lựa chọn phía tốt nhất sau khi quan sát, xác suất phát hiện “có ý nghĩa” khi giả thuyết không đúng có thể **cao hơn mức đã công bố**, vì quy tắc đã được thay đổi ngầm.

**Cách báo cáo trung thực:** giữ kiểm định chính như đã chốt; nếu muốn phân tích một hướng phát sinh sau khi xem dữ liệu, ghi **phân tích khám phá/hậu nghiệm**, nêu lý do và cân nhắc xác nhận bằng dữ liệu mới theo kế hoạch. Không sửa lịch sử kế hoạch để tạo cảm giác giả thuyết được đặt trước.

### 7.2. Xem dữ liệu liên tục rồi dừng lúc p < 0,05

Nếu cứ thêm đơn và xem p-value nhiều lần, dừng ngay lần đầu vượt ngưỡng nhưng vẫn áp kiểm định cố định `\alpha=0,05`, **tỷ lệ báo động giả trong cả quá trình** có thể vượt 5%.

**Cần làm:** chốt số lần phân tích và thời điểm dừng, hoặc dùng thiết kế tuần tự/hệ phương pháp `alpha-spending` hay kiểm định tuần tự hợp lệ. Không gọi mọi kết quả kiểm tra nhiều lần là kiểm định cố định một lần.

### 7.3. Kiểm định nhiều KPI, nhóm hoặc giả thuyết

Nếu kiểm định cùng lúc 20 phân khúc ở `\alpha=0,05` mà không có kế hoạch điều chỉnh, xác suất xuất hiện một vài kết quả có vẻ đáng kể **dù không có hiệu ứng thật** có thể tăng. Ví dụ dưới **giả định lý tưởng 20 kiểm định độc lập** và tất cả giả thuyết không đúng:

\[
P(\text{ít nhất một dương tính giả})
=1-(1-0{,}05)^{20}
\approx 64{,}15\%.
\]

Đây là ví dụ về **family-wise error rate**, không phải con số đúng cho mọi tập kiểm định có tương quan. Có thể dùng kế hoạch với KPI chính định trước, Bonferroni/Holm, kiểm soát FDR hoặc các phương pháp thích hợp khác tùy mục tiêu. Không dùng các phương pháp này như cách “sửa” một phép kiểm định sai thiết kế.

### 7.4. Chọn sai đơn vị độc lập hoặc sai mô hình

Nếu 64 đơn đến từ **8 tài xế** với nhiều đơn mỗi tài xế, hoặc cùng một khu vực/ca, kết quả có thể tương quan. Khi đó `SE=8/\sqrt{64}` theo giả định độc lập **không tự còn đúng**; cần phương pháp xét cụm hoặc thiết kế lặp phù hợp.

Nếu `\sigma=8` được **ước lượng từ đúng 64 đơn** mà không thực sự biết từ trước, không nên tự gọi đó là z-test với `\sigma` đã biết; cân nhắc **t-test** với `s` mẫu, kiểm tra phân bố và giả định. Nếu mốc 30 phút đến từ **một mẫu lịch sử hữu hạn**, cần cộng bất định của nhóm đối chứng/chuẩn theo thiết kế phù hợp.

**Kiểm định một hay hai phía là lựa chọn về giả thuyết, không phải cách chữa sai số chuẩn, nhiễu, chọn mẫu hoặc lỗi đo.**

## 8. Mức ý nghĩa, loại sai lầm và sức mạnh kiểm định

| Khái niệm | Ý nghĩa | Điều không nên suy |
|:--|:--|:--|
| **`\alpha` (mức ý nghĩa)** | Giới hạn xác suất **bác bỏ sai `H_0`** theo kế hoạch và mô hình, tại các điều kiện null thích hợp. | Không phải “5% xác suất `H_0` đúng”. |
| **Lỗi loại I** | Kết luận có bằng chứng bác bỏ khi `H_0` thực tế đúng. | Không chỉ xuất hiện khi p-value nhỏ vì lỗi chương trình. |
| **Lỗi loại II (β)** | Không bác bỏ `H_0` khi một phương án cụ thể trong `H_1` thực sự đúng. | Không bác bỏ không chứng minh không có hiệu ứng. |
| **Power (`1-\beta`)** | Xác suất bác bỏ `H_0` khi hiệu ứng theo một giá trị `H_1` cụ thể là thật. | Không thể xác định chỉ bằng p-value quan sát sau nghiên cứu. |
| **Hiệu ứng tối thiểu có ý nghĩa** | Mức thay đổi đủ quan trọng để ra quyết định, ví dụ giảm ≥2 phút. | Không đồng nghĩa với mốc `p<0,05`. |

Với **cùng `\alpha`**, một kiểm định một phía thường có **power cao hơn để phát hiện hiệu ứng theo đúng hướng** so với hai phía trong cùng mô hình; đổi lại, nó **không có vùng bác bỏ ở hướng ngược**. Vì vậy không thể tuyên bố một phía luôn “tốt hơn”. Hãy xác định **chi phí của lỗi loại I, lỗi loại II, chiều hiệu ứng quan trọng và cỡ mẫu cần có** trước.

Ở tình huống chỉ được triển khai khi có **cải thiện thực tiễn ≥2 phút**, nên thiết kế power quanh **mốc cải thiện có ý nghĩa** và phương sai kỳ vọng, không chỉ hỏi liệu trung bình khác 30 phút một lượng rất nhỏ có p < 0,05 hay không.

## 9. Ví dụ Python: cùng dữ liệu, ba p-value và hai cách khoảng

Đoạn sau sử dụng `scipy` và `math`. Nó tính **từ thống kê tóm tắt đã cho**, không tạo một bộ 64 giao dịch giả rồi nói đó là dữ liệu thật. Đây là **mã mẫu để người học tự thực thi**; tài liệu không khẳng định đã chạy trong môi trường sản xuất.

```python
from math import sqrt, isclose
from scipy.stats import norm

# Đầu vào cố định: ví dụ Z-test với sigma TỔNG THỂ được giả định biết.
mu0 = 30.0            # Mốc chuẩn (phút)
n = 64                # Số đơn giả định độc lập
sigma = 8.0           # Độ lệch chuẩn tổng thể, giả định biết
xbar = 28.2           # Trung bình mẫu
alpha = 0.05          # Đã chốt trước khi xem kết quả

se = sigma / sqrt(n)
z = (xbar - mu0) / se

# Các p-value này trả lời ba CÂU HỎI KHÁC NHAU.
p_left = norm.cdf(z)            # H1: mu < 30
p_right = norm.sf(z)            # H1: mu > 30
p_two = 2.0 * norm.sf(abs(z))   # H1: mu != 30; chuẩn đối xứng

assert isclose(se, 1.0)
assert isclose(z, -1.8)
assert isclose(p_left, 0.0359303, abs_tol=1e-6)
assert isclose(p_right, 0.9640697, abs_tol=1e-6)
assert isclose(p_two, 0.0718606, abs_tol=1e-6)

reject_left = p_left < alpha
reject_right = p_right < alpha
reject_two = p_two < alpha
assert reject_left and not reject_right and not reject_two

# Hai phía 95% cho trung bình tổng thể
z_two_crit = norm.ppf(1 - alpha / 2)
ci_two = (
    xbar - z_two_crit * se,
    xbar + z_two_crit * se,
)

# Cận trên một phía 95% cho H1: mu < 30
upper_one_sided = xbar + norm.ppf(1 - alpha) * se
assert 26.23 < ci_two[0] < 26.25
assert 30.15 < ci_two[1] < 30.17
assert 29.84 < upper_one_sided < 29.85
assert ci_two[0] < mu0 < ci_two[1]
assert upper_one_sided < mu0

# Minh họa tiêu chuẩn thực tiễn: giảm HƠN 2 phút (mu < 28).
mu_business = 28.0
p_more_than_2_min = norm.cdf((xbar - mu_business) / se)
assert isclose(p_more_than_2_min, 0.5792597, abs_tol=1e-6)

print(f"z={z:.2f}, SE={se:.2f} phút")
print(f"p trái={p_left:.4f}, p phải={p_right:.4f}, p hai={p_two:.4f}")
print("CI hai phía 95%:", ci_two)
print(f"Cận trên một phía 95%: {upper_one_sided:.3f} phút")
print(f"p cho cải thiện hơn 2 phút: {p_more_than_2_min:.4f}")
```

### 9.1. Cần kiểm tra gì nếu dùng dữ liệu đơn hàng thật?

- Định nghĩa **thời gian giao**: bắt đầu từ lúc nào, kết thúc khi nào, có loại đơn thất bại/hủy không, có bị loại những đơn giao quá lâu?
- **Grain**: một dòng/đơn hay nhiều sự kiện cập nhật trạng thái; có đơn trùng hoặc dữ liệu đến muộn không?
- **Mục tiêu suy rộng**: đơn thuộc vùng, khung giờ, mùa vụ và người giao nào?
- **Tương quan**: nhiều đơn của cùng tài xế/cửa hàng/ca có làm mô hình độc lập sai không?
- **Độ lệch chuẩn và mốc chuẩn**: thực sự đã biết từ nguồn độc lập hay là ước lượng có sai số?
- **Phân bố**: ngoại lệ, lệch phải mạnh và tính phù hợp của xấp xỉ cho trung bình;
- **Kế hoạch thử nghiệm**: có đổi KPI, cỡ mẫu, chiều kiểm định hoặc thời điểm dừng sau khi thấy dữ liệu không?

Một hàm trả về p-value **không** thay thế những kiểm tra trên.

## 10. Ví dụ R: đối chiếu cùng kết quả

Đoạn sau dùng **base R** và hàm phân phối chuẩn `pnorm()` / `qnorm()` trên đúng dữ kiện giả định:

```r
mu0 <- 30
n <- 64
sigma <- 8
xbar <- 28.2
alpha <- 0.05

se <- sigma / sqrt(n)
z <- (xbar - mu0) / se

p_left <- pnorm(z)
p_right <- pnorm(z, lower.tail = FALSE)
p_two <- 2 * pnorm(-abs(z))

ci_two <- c(
  xbar - qnorm(1 - alpha/2) * se,
  xbar + qnorm(1 - alpha/2) * se
)
upper_one <- xbar + qnorm(1 - alpha) * se

stopifnot(
  abs(se - 1) < 1e-12,
  abs(z - (-1.8)) < 1e-12,
  abs(p_left - 0.0359303) < 1e-6,
  abs(p_right - 0.9640697) < 1e-6,
  abs(p_two - 0.0718606) < 1e-6,
  p_left < alpha,
  p_two >= alpha,
  ci_two[1] < mu0,
  ci_two[2] > mu0,
  upper_one < mu0
)

print(c(
  z = z, p_trai = p_left, p_phai = p_right,
  p_hai = p_two, upper_one = upper_one
))
print(ci_two)
```

**Lưu ý:** cùng một công thức và cùng số đầu vào thì Python/R chỉ là **hai cách triển khai tính toán**, không phải hai lần thử nghiệm độc lập. Nếu hai kết quả khác nhau, kiểm tra cách định nghĩa đuôi `lower.tail`, dấu của thống kê, ngưỡng, sigma, cỡ mẫu và quy tắc làm tròn trước khi kết luận.

## 11. Mẫu kế hoạch phân tích nên chốt trước khi nhìn dữ liệu

Một bản kế hoạch ngắn có thể viết rõ như sau; ví dụ này **không được xem là một kế hoạch đã thực sự đăng ký**:

```text
Tên phân tích: Kiểm tra thời gian giao của quy trình mới.
Phiên bản kế hoạch: v1, chốt trước khi xem dữ liệu kết quả chính.

Tổng thể: Đơn hoàn tất trong vùng/khung giờ đã chỉ định,
          đủ điều kiện theo quy tắc chốt trước.
Đơn vị quan sát: Một đơn giao hàng duy nhất.
KPI chính: Trung bình phút từ nhận đơn đến giao thành công.
Tham số: μ của tổng thể nêu trên.
Giả thuyết chính: H0: μ >= 30; H1: μ < 30.
Phía kiểm định: Một phía trái.
Mức ý nghĩa: α = 0,05.
Điều kiện phương pháp: Sigma tổng thể thực sự biết = 8 phút,
                       các đơn độc lập và đủ điều kiện xấp xỉ z.
Chỉ số thực tiễn: Mức giảm trung bình quan sát và tiêu chuẩn
                  có ý nghĩa kinh doanh >= 2 phút.
Cỡ mẫu và dừng: 64 đơn đủ điều kiện, xem kết quả một lần
                khi đã hết cửa sổ thu thập/đồng bộ.
Đo lường: Quy tắc start/end timestamp, timezone, lọc đơn,
           xử lý trùng, dữ liệu mất/đến muộn đã định trước.
Phân tích phụ: Hai phía hoặc các phân khúc chỉ là khám phá,
               không thay thế giả thuyết chính.
Ra quyết định: Xem xét đồng thời p-value, khoảng tin cậy,
               mức chênh thực tiễn, chi phí và chỉ số an toàn.
```

Trong môi trường thực, kế hoạch cần điều chỉnh theo thiết kế có sẵn: `sigma` thường chưa biết; nếu dùng thử nghiệm A/B hoặc so với nhóm lịch sử phải dùng phương pháp phù hợp; nếu có nhiều lần đọc dữ liệu thì cần quy tắc tuần tự; nếu nhóm được phân bổ theo cửa hàng/tài xế phải xử lý tương quan cụm.

**Một phân tích khám phá được làm sau khi thấy dữ liệu vẫn hữu ích** để phát hiện câu hỏi mới. Tuy nhiên phải ghi nhãn là **khám phá** và cân nhắc xác nhận lại bằng dữ liệu độc lập; không trình bày như kiểm định đã được ấn định trước.

## 12. Bài tập tự kiểm tra

**Tình huống độc lập với thời gian giao hàng:** bộ phận hỗ trợ muốn biết một quy trình mới có làm **tăng điểm chất lượng hỗ trợ trung bình** so với **mốc chuẩn cố định 50 điểm** hay không. Điểm cao hơn là tốt hơn; cả hai hướng đều có thể được theo dõi, nhưng trong bài tập, nhóm **đã chốt trước khi thu thập** câu hỏi chính là “tăng trên 50”.

Giả sử có `n=100` phiếu độc lập được đo theo thang điểm phù hợp; độ lệch chuẩn **tổng thể biết trước** `\sigma=10` điểm, trung bình mẫu `\bar x=51,75` điểm. Dùng z-test, mức ý nghĩa `\alpha=0,05`. Đây là **dữ liệu giả định** để luyện phép tính và quyết định phía, không phải khảo sát thật.

**Yêu cầu — làm trước khi xem đáp án:**

1. Viết `H_0` và `H_1` cho kiểm định chính **một phía phải**. Nếu câu hỏi thay thành “có bất kỳ thay đổi nào”, viết lại kiểm định **hai phía**.
2. Tính `SE`, thống kê `z`, `p_{\text{phải}}`, `p_{\text{trái}}` và `p_{\text{hai}}`. Có thể dùng `\Phi(1,75)≈0,95994`.
3. So từng p-value với `0,05`. Giải thích tại sao kết luận một phía và hai phía có thể khác mà không mâu thuẫn.
4. Tính khoảng tin cậy 95% hai phía với `z_{0.975}≈1,96` và cận dưới 95% một phía với `z_{0.95}≈1,645`; kiểm tra tính nhất quán với quyết định chính.
5. Nếu yêu cầu **tăng nhiều hơn 2 điểm** (vượt mốc 52), có đủ bằng chứng ở mức một phía 5% không? Dùng `\Phi(0,25)≈0,5987`.
6. Nếu ban đầu doanh nghiệp đã chốt câu hỏi **hai phía**, có được đổi thành một phía phải sau khi thấy `\bar x=51,75` để công bố `p<0,05` không? Cần báo kết quả và đề xuất gì?

### Đáp án tự đối chiếu

**1. Giả thuyết:**

- Một phía phải (đã chốt): `H_0:\mu\le50`; `H_1:\mu>50`.
- Hai phía: `H_0:\mu=50`; `H_1:\mu\ne50`.

**2. Thống kê và p-value:**

```text
SE = 10/sqrt(100) = 1 điểm.
z  = (51,75−50)/1 = +1,75.

p phải = 1 − Φ(1,75) ≈ 0,04006.
p trái = Φ(1,75) ≈ 0,95994.
p hai  = 2 × (1 − Φ(1,75)) ≈ 0,08012.
```

**3. Kết luận:** `p_{\text{phải}}≈0,0401<0,05` nên **bác bỏ `H_0` cho câu hỏi tăng đã chốt**; `p_{\text{hai}}≈0,0801>0,05` nên **không bác bỏ `H_0`** ở kiểm định hai phía 5%. Hai quyết định trả lời hai câu hỏi khác nhau. `p_{\text{trái}}≈0,9599` không cung cấp bằng chứng theo hướng giảm.

**4. Khoảng tin cậy:**

```text
95% hai phía = 51,75 ± 1,96 × 1
             ≈ [49,79; 53,71] điểm, chứa 50.

95% cận dưới một phía = 51,75 − 1,645 × 1
                      ≈ 50,105 điểm, cao hơn 50.
```

Các khoảng phù hợp với quyết định ở câu 3 theo đúng phía và mức ý nghĩa.

**5. Điều kiện cải thiện hơn 2 điểm:** `H_0:\mu\le52`, `H_1:\mu>52`. `z=(51,75−52)/1=-0,25`. Vì `p_{\text{phải}}=1-\Phi(-0,25)=\Phi(0,25)≈0,5987` nên **không đủ bằng chứng** rằng trung bình cao hơn 52 điểm.

**6. Không được đổi phía sau khi thấy kết quả** và vẫn gọi là kiểm định xác nhận theo kế hoạch ban đầu. Nếu câu hỏi đã chốt là hai phía, báo trung thực `p≈0,0801` cùng ước lượng `+1,75` điểm, CI hai phía `[49,79;53,71]` và kết luận **chưa đủ bằng chứng ở mức 5%**. Có thể ghi phân tích hướng tăng như một gợi ý **khám phá**, rồi lên kế hoạch thu thập dữ liệu xác nhận độc lập, tính power và đánh giá mức tăng có ý nghĩa kinh doanh.

## 13. Checklist khi sử dụng kiểm định một phía và hai phía

- [ ] Đã định nghĩa **đơn vị phân tích, tổng thể mục tiêu, KPI, kỳ quan sát, mẫu số và mốc đối chiếu**.
- [ ] Đã viết **H0 và H1 bằng ký hiệu tham số**, phân biệt giảm, tăng và thay đổi bất kỳ.
- [ ] Đã **chốt phía kiểm định trước khi xem dữ liệu chính**, có căn cứ về câu hỏi và rủi ro theo hướng ngược.
- [ ] Đã chốt **`\alpha`, cỡ mẫu, phương pháp, giả định, quy tắc dừng và số lần xem dữ liệu**.
- [ ] Đã kiểm tra **độc lập/cụm, sự phù hợp phân bố, cách ước lượng sigma và tính cố định của mốc chuẩn**.
- [ ] Đã chọn p-value theo **đúng hướng đã chốt**; không đổi một/hai phía để lấy p-value nhỏ hơn.
- [ ] Đã báo **ước lượng hiệu ứng, đơn vị, CI đúng phía và mức tin cậy**, không chỉ “có ý nghĩa/không”.
- [ ] Đã phân biệt **ngưỡng thống kê** với **mức tác động tối thiểu có ý nghĩa kinh doanh**.
- [ ] Đã xem xét **nhiều KPI, nhiều phân nhóm và nhiều lần nhìn dữ liệu**, cùng phương pháp kiểm soát nếu cần.
- [ ] Đã tách **kiểm định xác nhận** khỏi kết quả **khám phá/hậu nghiệm** và ghi rõ giới hạn nhân quả.
- [ ] Đã lưu kế hoạch, phiên bản dữ liệu, cách lọc, phép tính và các thay đổi để **tái chạy/kiểm toán**.

**Ghi nhớ:** Kiểm định một phía tập trung bằng chứng vào **một chiều đã xác định**, còn kiểm định hai phía xem xét **cả chiều tăng và giảm**. P-value và khoảng tin cậy phải được diễn giải theo **câu hỏi, thiết kế và phía đã chốt trước phân tích**. Chọn một phía sau khi xem dấu hiệu ứng không biến một kết quả khám phá thành bằng chứng xác nhận. Trong DATA_ANALYTICS, kết luận chỉ đáng dùng cho quyết định khi đi cùng kích thước hiệu ứng, độ bất định, ý nghĩa thực tiễn và giới hạn của dữ liệu.
