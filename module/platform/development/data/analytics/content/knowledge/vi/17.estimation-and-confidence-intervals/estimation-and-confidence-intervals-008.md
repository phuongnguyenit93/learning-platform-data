# Đánh giá độ nhạy với ngoại lệ và giả định phân phối

## Mục tiêu học tập

Một nhóm vận hành nền tảng thuê nhà nhận báo cáo: **“Thời gian phản hồi đầu tiên trung bình là 17,92 phút.”** Nhưng khi xem chi tiết, **11 trong 12 yêu cầu được phản hồi trong 8–15 phút**, còn **một yêu cầu mất 90 phút**. Số trung bình được tính đúng, song nó có thể không phản ánh trải nghiệm “điển hình”; khoảng tin cậy cho trung bình cũng có thể thay đổi mạnh khi chỉ một bản ghi có giá trị cực đoan.

Trong chương **Ước lượng và khoảng tin cậy**, nhiệm vụ không phải tự động xóa “điểm lạ” để có kết quả đẹp hơn. Cần xác định **đại lượng muốn ước lượng (estimand)**, kiểm tra ngoại lệ là dữ liệu thật hay lỗi, hiểu các **giả định phân phối và thiết kế mẫu**, rồi đánh giá kết luận có còn đứng vững dưới những lựa chọn phân tích hợp lý hay không.

Sau bài học, bạn có thể:

1. Phân biệt **ngoại lệ dữ liệu (outlier)**, **lỗi đo lường**, **giá trị cực đoan hợp lệ** và **quan sát có ảnh hưởng lớn (influential observation)**.
2. Tính và so sánh **trung bình, trung vị, phân vị, độ lệch chuẩn, IQR, trimmed mean, winsorized mean**; giải thích các đại lượng này trả lời câu hỏi khác nhau.
3. Đánh giá **độ nhạy** của ước lượng bằng tình huống có/không có một quan sát, **leave-one-out** và kịch bản sửa một lỗi được xác minh.
4. Hiểu điều kiện của **khoảng tin cậy t cho trung bình**, tác động của độ lệch/phân phối đuôi dài, kích thước mẫu và tính độc lập.
5. Triển khai **bootstrap percentile** cho trung bình và trung vị, nhận ra giới hạn của bootstrap với mẫu nhỏ, đuôi hiếm và quan sát phụ thuộc.
6. Viết báo cáo EDA/ước lượng có ghi **mẫu số, đơn vị đo, quy tắc ngoại lệ, phương pháp CI, giả định và giới hạn suy luận** bằng Python hoặc R.

Kiến thức này phục vụ **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó khuyến nghị có căn cứ. Một mức trung bình biến động do đuôi phân phối có thể ảnh hưởng cả KPI vận hành, kết luận A/B test và mô hình dự báo.

## 1. Trước tiên: chúng ta muốn ước lượng điều gì?

### 1.1. Phân biệt dữ liệu quan sát, statistic và estimand

Giả sử mục tiêu là đánh giá **thời gian đến phản hồi đầu tiên**, tính bằng phút, của những yêu cầu thuê **có phản hồi hợp lệ được ghi nhận trong cửa sổ 24 giờ**.

| Thành phần | Định nghĩa trong bài |
|---|---|
| **Đơn vị quan sát** | Một yêu cầu thuê hợp lệ, có `request_id` duy nhất. |
| **Biến đo** | `first_reply_minutes`: số phút từ lúc gửi yêu cầu đến phản hồi đầu tiên hợp lệ. |
| **Tập mục tiêu** | Những yêu cầu đủ tiêu chuẩn, thuộc kỳ/phạm vi đã chốt, có phản hồi được ghi nhận trong 24 giờ. |
| **Mẫu minh họa** | 12 yêu cầu được quan sát, trong đó một yêu cầu mất 90 phút. |
| **Tham số trung bình** | `\mu=E[X]` hoặc trung bình của tổng thể hữu hạn đã định nghĩa. |
| **Statistic trung bình** | `\bar x=\frac1n\sum_i x_i` trên mẫu. |
| **Tham số trung vị** | Giá trị `m` chia phân phối mục tiêu thành hai nửa theo định nghĩa trung vị. |
| **Statistic trung vị** | `\tilde x` tính trên 12 thời gian phản hồi quan sát. |

Nếu **12 yêu cầu là toàn bộ yêu cầu của một kỳ hữu hạn và dữ liệu đầy đủ**, trung bình của chúng là **tham số mô tả chính kỳ đó**; không cần khoảng tin cậy do lấy mẫu cho một tổng thể đã được đo trọn vẹn. Trong bài này, để thực hành **ước lượng và CI**, ta giả định **12 yêu cầu là mẫu từ một tập yêu cầu đủ điều kiện lớn hơn**, được lấy theo cơ chế phù hợp. Muốn suy rộng còn phải kiểm tra **tính đại diện và phụ thuộc giữa các yêu cầu**.

### 1.2. Trung bình và trung vị là hai estimand khác nhau

**Trung bình** trả lời: “Nếu phân bổ tổng số phút chờ cho toàn bộ yêu cầu đủ điều kiện, bình quân mỗi yêu cầu bao nhiêu phút?” Nó nhạy với thời gian chờ rất dài và có thể phù hợp khi tính **tổng tải/chi phí**.

**Trung vị** trả lời: “Mốc thời gian nào chia phân phối thành hai nửa?” Nó ít thay đổi khi độ lớn của **một giá trị cực đoan** tăng mạnh, nên thường hữu ích để mô tả **trải nghiệm điển hình**.

**Phân vị cao** (ví dụ p90/p95) trả lời: “Đuôi chậm của trải nghiệm ra sao?” Trong vận hành, đuôi chậm có thể rất quan trọng dù số trung bình/ trung vị ổn định.

Không có đại lượng nào “luôn tốt hơn”. Nếu mục tiêu kinh doanh là **giảm thời gian chờ của nhóm phản hồi chậm**, chỉ báo cáo trung vị có thể che khuất vấn đề. Nếu mục tiêu là thời gian điển hình, chỉ báo cáo trung bình có thể bị chi phối bởi một số ít trường hợp.

### 1.3. Độ nhạy khác độ chính xác thống kê

- **Độ nhạy với ngoại lệ:** Ước lượng thay đổi **bao nhiêu** khi một quan sát cực đoan được kiểm tra, thay thế theo bằng chứng hoặc bỏ ra trong phân tích chẩn đoán?
- **Độ bất định lấy mẫu:** Ước lượng sẽ dao động thế nào giữa các mẫu giả định được rút theo thiết kế nghiên cứu?
- **Thiên lệch:** Có cơ chế chọn mẫu, mất dữ liệu, đo sai hoặc xử lý khiến kết quả lệch có hệ thống khỏi estimand không?
- **Độ nhạy với giả định phân phối:** Khoảng tin cậy/kết luận có thay đổi nhiều nếu giả định chuẩn, độc lập, không lệch hoặc đuôi mỏng không phù hợp?

Một CI rất hẹp không chứng minh dữ liệu đúng; một estimator rất bền vững với ngoại lệ cũng không chứng minh mẫu đại diện cho tổng thể mục tiêu.

## 2. Bộ dữ liệu thực hành: 12 yêu cầu, một thời gian phản hồi 90 phút

Toàn bộ dữ liệu và tình huống **đều giả định phục vụ học tập**, không phải số liệu thực tế của bất kỳ nền tảng nào.

Giả sử một tập 12 yêu cầu đủ điều kiện đã được lấy mẫu và mỗi yêu cầu có một `first_reply_minutes` hợp lệ:

| request_id | first_reply_minutes | Ghi chú ban đầu |
|---|---:|---|
| Q01 | 8 | Trong khoảng thường gặp |
| Q02 | 9 | Trong khoảng thường gặp |
| Q03 | 10 | Trong khoảng thường gặp |
| Q04 | 10 | Trong khoảng thường gặp |
| Q05 | 11 | Trong khoảng thường gặp |
| Q06 | 11 | Trong khoảng thường gặp |
| Q07 | 12 | Trong khoảng thường gặp |
| Q08 | 12 | Trong khoảng thường gặp |
| Q09 | 13 | Trong khoảng thường gặp |
| Q10 | 14 | Trong khoảng thường gặp |
| Q11 | 15 | Trong khoảng thường gặp |
| **Q12** | **90** | Cần đối soát nguồn, chưa được tự kết luận là lỗi |

Các giả định để học:

- Một dòng = một `request_id` duy nhất; không có bản ghi trùng.
- Đơn vị là **phút**, không trộn giây với phút.
- Cả 12 bản ghi có thời điểm gửi và phản hồi hợp lệ, thời gian không âm, nằm trong cửa sổ 24 giờ.
- `90` có thể là **phản hồi chậm thật**, có thể là **sai đơn vị/sai mốc timestamp**, hoặc do quá trình vận hành khác thường; chưa biết nguyên nhân.
- Mẫu này **không bao gồm các yêu cầu chưa từng nhận phản hồi**. Nếu câu hỏi chuyển thành “mọi yêu cầu kể cả không có phản hồi”, cần định nghĩa lại outcome và xử lý **right censoring/không phản hồi**, không thể tự thay bằng 0 hoặc 1.440 phút.
- Khi xét khoảng tin cậy, tạm giả định các đơn vị được chọn theo thiết kế phù hợp và có thể xem như **độc lập, cùng phân phối** để nêu các công thức cơ sở. Trong dữ liệu thực, giả định đó phải được đánh giá.

### 2.1. Đối soát tổng và vị trí các quan sát

Dãy thời gian đã sắp tăng:

```text
8, 9, 10, 10, 11, 11, 12, 12, 13, 14, 15, 90
```

Các giá trị phục vụ kiểm tra:

- `n=12`.
- Tổng `\sum x_i = 215` phút.
- Tổng bình phương `\sum x_i^2 = 9.565` phút².
- 11 giá trị đầu nằm trong **8–15 phút**, tổng 11 giá trị là **125 phút**.
- Hai giá trị giữa ở vị trí 6 và 7 là **11 và 12**.
- Chỉ một giá trị vượt 15 phút: **90 phút**.

Vì dãy chỉ có 12 quan sát, **một trường hợp** đã chiếm `1/12\approx8{,}33\%` mẫu. Không nên gọi đó là một sự kiện “rất hiếm trong tổng thể” chỉ vì nó hiếm trong **mẫu này**.

## 3. Trung bình, trung vị và mức độ nhạy với ngoại lệ

### 3.1. Trung bình mẫu

\[
\bar x=\frac{\sum x_i}{n}
=\frac{215}{12}
\approx17{,}9167\text{ phút}.
\]

Làm tròn hai chữ số thập phân: **17,92 phút**.

### 3.2. Trung vị mẫu

Với `n=12` chẵn, trung vị là trung bình của hai giá trị giữa:

\[
\tilde x=\frac{x_{(6)}+x_{(7)}}2
=\frac{11+12}{2}=11{,}5\text{ phút}.
\]

Chênh lệch giữa trung bình và trung vị:

\[
\bar x-\tilde x
=17{,}9167-11{,}5
\approx6{,}4167\text{ phút}.
\]

Trung bình **cao hơn trung vị khoảng 6,42 phút**, chủ yếu vì quan sát 90 phút. Đây là dấu hiệu cần xem **phân phối lệch phải và phần đuôi**, không tự động là bằng chứng sai dữ liệu.

### 3.3. Khi bỏ Q12 chỉ để chẩn đoán

Một bài kiểm tra độ nhạy thường gặp là tính lại statistic **sau khi tạm loại một quan sát**:

\[
\bar x_{-Q12}
=\frac{215-90}{11}
=\frac{125}{11}
\approx11{,}3636\text{ phút}.
\]

Trung vị của 11 giá trị còn lại là **11 phút**. So sánh:

| Statistic | Có Q12=90, `n=12` | Tạm loại Q12, `n=11` | Chênh lệch |
|---|---:|---:|---:|
| **Trung bình** | **17,92 phút** | **11,36 phút** | Giảm khoảng **6,55 phút** |
| **Trung vị** | **11,50 phút** | **11,00 phút** | Giảm **0,50 phút** |

**Diễn giải đúng:** Trung bình mẫu **rất nhạy** với Q12; trung vị **ít nhạy hơn** trong ví dụ này.

**Điều không được kết luận:** “Trung bình đúng phải là 11,36 phút.” Nếu Q12 là một phản hồi chậm thật và thuộc quần thể mục tiêu, loại Q12 **thay đổi tập dữ liệu và có thể thay đổi estimand**. Đây là **phân tích chẩn đoán**, không phải lý do tự ý thay báo cáo chính thức.

### 3.4. Nếu Q12 là lỗi nhập liệu đã được xác minh?

Giả sử có **bằng chứng từ log gốc** chứng minh Q12 thực sự là **9 phút**, nhưng được nhập nhầm thành 90 phút. Khi đó **sửa giá trị** 90→9 theo quy trình có nhật ký thay đổi khác với việc xóa Q12:

\[
\bar x_{\text{sửa có chứng cứ}}
=\frac{215-90+9}{12}
=\frac{134}{12}
\approx11{,}1667\text{ phút}.
\]

Trung vị của 12 giá trị đã sửa là **11 phút**. Cách xử lý phù hợp là **sửa dữ liệu nguồn có truy vết**, giữ lại `request_id` và dùng giá trị xác minh. Không nên tự đưa ra giả định “90 chắc là 9” chỉ vì giá trị 90 khác phần còn lại.

### 3.5. Điểm ảnh hưởng cao không nhất thiết bất hợp lệ

Q12=90 ảnh hưởng lớn đến trung bình vì:

\[
\bar x=\frac1n\sum_i x_i.
\]

Mỗi giá trị góp vào tổng, và giá trị càng xa phần còn lại thì thay đổi trung bình khi bỏ hoặc chỉnh sửa nó càng đáng kể. Tuy vậy, **influence (mức ảnh hưởng lên ước lượng)** và **validity (tính hợp lệ của dữ liệu)** là hai thuộc tính khác nhau.

Về vận hành, nếu Q12 thuộc một nhóm yêu cầu khó xử lý, đây có thể chính là vấn đề cần khám phá. Bỏ Q12 sẽ che dấu trải nghiệm chậm của nhóm đó.

## 4. Phát hiện ngoại lệ bằng IQR: cờ cảnh báo, không phải lệnh xóa

### 4.1. IQR và quy tắc 1,5 lần IQR

Với `Q_1` là phân vị 25%, `Q_3` là phân vị 75%:

\[
\operatorname{IQR}=Q_3-Q_1.
\]

Theo phương pháp **nội suy tuyến tính (type 7)** dùng làm mặc định phổ biến trong pandas và `quantile()` của R, dữ liệu này cho:

\[
Q_1=10,\quad Q_3=13{,}25,\quad
\operatorname{IQR}=3{,}25.
\]

**Hàng rào Tukey**:

\[
L=Q_1-1{,}5\operatorname{IQR}
=10-4{,}875=5{,}125,
\]

\[
U=Q_3+1{,}5\operatorname{IQR}
=13{,}25+4{,}875=18{,}125.
\]

Trong mẫu, **90 > 18,125**, nên Q12 bị gắn **cờ ngoại lệ theo quy tắc IQR**; các giá trị 8–15 đều trong hàng rào.

**Lưu ý kỹ thuật:** Các thư viện có **nhiều định nghĩa quantile** cho mẫu hữu hạn, nên `Q_1`/`Q_3` và hàng rào có thể khác ít nhiều nếu dùng phương pháp nội suy khác. Khi đối chiếu Python và R cần khai báo phương pháp. Với mẫu nhỏ, quy tắc 1,5 IQR chỉ là **bộ lọc mô tả**, không phải kiểm định dữ liệu hợp lệ.

### 4.2. Khi IQR không phù hợp để “lọc sạch”?

- **Đuôi dài hợp lệ:** Thời gian chờ, giá trị giao dịch, doanh thu/khách thường có phân phối lệch.
- **Phân phối nhiều nhóm:** Thời gian xử lý tại hai khu vực khác nhau có thể tạo hai cụm; một nhóm cao không nhất thiết là lỗi.
- **Mẫu quá nhỏ:** Phân vị và IQR chưa ổn định.
- **Dữ liệu bị chặn ở 0:** Không thể diễn giải hàng rào âm như thời gian âm hợp lệ.
- **Dữ liệu theo thời gian:** Một spike có thể do thay đổi sản phẩm hoặc sự cố thật; cần phân tích gắn thời điểm.

Thay vì “xóa tất cả điểm ngoài 1,5 IQR”, nên ghi **cờ `is_iqr_outlier`**, đối soát bản ghi và báo thêm kết quả nhạy cảm.

### 4.3. Phân biệt outlier theo dữ liệu và theo mô hình

Một giá trị có thể bình thường trong toàn bộ dữ liệu nhưng bất thường **sau khi đã điều chỉnh theo phân khúc**. Ví dụ 30 phút có thể thường gặp ở nhóm xử lý thủ công nhưng rất chậm trong nhóm tự động. Nếu mô hình hóa theo kênh, địa lý hoặc loại yêu cầu, nên xem **phần dư/residual** và độ biến thiên theo nhóm, không chỉ dùng một ngưỡng toàn bảng.

Không được tạo ngưỡng ngoại lệ **sau khi xem kết quả thử nghiệm** rồi chọn ngưỡng khiến biến thể mong muốn có ý nghĩa thống kê. Ngưỡng cần có lý do nghiệp vụ hoặc được đưa vào kế hoạch phân tích trước khi xem kết quả chính, và nên có phân tích độ nhạy.

## 5. Các lựa chọn robust: trung vị, trimmed mean và winsorized mean

### 5.1. Trung vị: 11,50 phút

Trung vị ít nhạy với **độ lớn** của một giá trị cực đoan. Nếu thay 90 bằng 900 nhưng vẫn là giá trị lớn nhất, trung vị của 12 quan sát vẫn là **11,5 phút**.

Điều này không có nghĩa trung vị luôn ít bất định hoặc phù hợp với mọi mục tiêu. Với mẫu nhỏ và nhiều giá trị trùng, khoảng tin cậy của trung vị cũng có thể **rộng hoặc rời rạc**. Nếu tác động vận hành phát sinh từ **tổng phút chờ**, trung vị không thay thế được trung bình.

### 5.2. Trimmed mean — trung bình sau cắt cân đối hai đuôi

**Trimmed mean** loại một **tỷ lệ đã định ở cả đuôi thấp và đuôi cao** trước khi tính trung bình. Ví dụ quy tắc **trim 10% mỗi đuôi**, với `n=12`:

\[
k=\lfloor0{,}10\times12\rfloor=1.
\]

Loại giá trị nhỏ nhất **8** và giá trị lớn nhất **90**, còn mười giá trị:

```text
9, 10, 10, 11, 11, 12, 12, 13, 14, 15
```

Tổng mười giá trị là `215-8-90=117`, nên:

\[
\bar x_{\text{trim 10\% mỗi đuôi}}
=\frac{117}{10}=\mathbf{11{,}70\text{ phút}}.
\]

**Không nhầm** trimmed mean với việc chỉ bỏ Q12: trim cắt **cân đối cả hai đuôi** theo một quy tắc cố định.

**Estimand thay đổi:** Trung bình sau trim mô tả **phần trung tâm theo quy tắc cắt hai đuôi**, không phải một ước lượng “đã sửa sai” của trung bình gốc. Cần mô tả rõ tỷ lệ trim và cách làm tròn số lượng quan sát bị loại.

### 5.3. Winsorized mean — thay giá trị ở đuôi thay vì bỏ hàng

**Winsorization** đưa các giá trị ở hai đuôi về ngưỡng đã định, nhưng **giữ số quan sát**.

Với quy tắc minh họa **một giá trị ở mỗi đuôi**:

- Thay **8 → 9**, bằng giá trị nhỏ thứ hai.
- Thay **90 → 15**, bằng giá trị lớn thứ hai.
- Giữ nguyên 10 giá trị ở giữa.

Tổng mới:

\[
215-8-90+9+15=141.
\]

Do đó:

\[
\bar x_{\text{winsor một đầu mỗi phía}}
=\frac{141}{12}
=\mathbf{11{,}75\text{ phút}}.
\]

**Không phải mọi phần mềm đều triển khai “winsor 10%” giống nhau:** một số dùng phân vị nội suy làm ngưỡng, một số dùng thống kê thứ tự. Trong bài, quy tắc **thay đúng một giá trị mỗi phía bằng giá trị kế cận** đã được nêu rõ để người học tự tính được 11,75.

Không áp dụng trực tiếp **độ lệch chuẩn mẫu thông thường của dữ liệu winsorized** rồi coi CI t là CI hợp lệ cho trung bình nguyên gốc. Ước lượng trimmed/winsorized và CI của chúng có phương pháp robust riêng; cần xác định đúng **estimand và estimator**.

### 5.4. Bảng so sánh độ nhạy

| Cách trình bày | Số quan sát dùng trực tiếp | Giá trị | Diễn giải đúng |
|---|---:|---:|---|
| Trung bình dữ liệu gốc | 12 | **17,92 phút** | Bình quân của 12 quan sát, có Q12=90. |
| Trung vị dữ liệu gốc | 12 | **11,50 phút** | Mốc trung tâm của phân phối quan sát. |
| Mean tạm bỏ Q12 | 11 | **11,36 phút** | **Chẩn đoán độ ảnh hưởng**, không phải “mean đúng”. |
| Trimmed mean 10% mỗi đuôi | 10 giá trị ở giữa | **11,70 phút** | Trung bình sau cắt 8 và 90 theo quy tắc. |
| Winsorized mean một giá trị mỗi đuôi | 12 giá trị đã điều chỉnh | **11,75 phút** | Trung bình sau thay 8→9 và 90→15. |
| Mean sau sửa lỗi 90→9 **nếu có bằng chứng** | 12 | **11,17 phút** | Tập dữ liệu đã được hiệu chỉnh theo bằng chứng nguồn. |

**Không chọn con số nhỏ nhất hoặc “đẹp nhất” rồi tuyên bố là KPI chính thức.** Kết quả chính phải khớp định nghĩa KPI và quy tắc xử lý dữ liệu đã chốt. Các cột còn lại cho biết **độ nhạy và giới hạn**.

## 6. Leave-one-out: một quan sát có đang chi phối báo cáo?

### 6.1. Ý tưởng

Với mỗi quan sát `i`, tính lại trung bình sau khi **tạm bỏ chính quan sát đó**:

\[
\bar x_{(-i)}
=\frac{\sum_{j\ne i}x_j}{n-1}
=\frac{215-x_i}{11}.
\]

Các giá trị quan trọng:

- Bỏ **Q12=90** → `125/11\approx11{,}36` phút (**trung bình thấp nhất** trong các lần bỏ một dòng).
- Bỏ **Q01=8** → `207/11\approx18{,}82` phút (**trung bình cao nhất** trong các lần bỏ một dòng).
- Trung bình ban đầu → `215/12\approx17{,}92` phút.

Khoảng leave-one-out của trung bình là **11,36–18,82 phút**; độ rộng chủ yếu đến từ Q12.

### 6.2. Điều nên và không nên suy ra

**Nên suy ra:** Kết luận về trung bình có **độ nhạy lớn với một bản ghi**, nên cần đối soát Q12, báo trung vị/phân phối và kiểm tra thêm dữ liệu.

**Không nên suy ra:**

- “Khoảng 11,36–18,82 là CI 95%.” **Không đúng**: đây là dải từ các phép bỏ từng dòng có chủ đích, **không phải phân phối lấy mẫu hay phương pháp xây CI**.
- “Q12 chắc chắn là lỗi.” Không đúng: ảnh hưởng lớn không xác định tính hợp lệ.
- “Cứ bỏ ngoại lệ rồi tính CI t là chính xác hơn.” Chọn cách loại quan sát sau khi xem dữ liệu làm thay đổi phân phối và mục tiêu suy luận.

Leave-one-out trên từng dòng còn có thể **đánh giá sai ảnh hưởng** nếu nhiều dòng thuộc cùng một người dùng/cửa hàng. Trong trường hợp đó, có thể cần **leave-one-user-out hoặc leave-one-cluster-out**.

## 7. Khoảng tin cậy t cho trung bình: công thức và giả định

### 7.1. Khoảng tin cậy của trung bình

Với mẫu `x_1,\ldots,x_n` độc lập và thích hợp cho mô hình một mẫu từ phân phối chuẩn, khoảng tin cậy t hai phía mức 95% cho trung bình:

\[
\bar x\;\pm\;t_{0{,}975;\,n-1}
\frac{s}{\sqrt n},
\]

trong đó

\[
s^2=\frac{\sum_i(x_i-\bar x)^2}{n-1}
\]

là phương sai mẫu và `s/\sqrt n` là **sai số chuẩn ước lượng** theo mô hình iid.

**Giả định then chốt để khoảng t có độ bao phủ chính xác ở mẫu nhỏ:**

1. Các quan sát được lấy theo thiết kế hỗ trợ suy luận và **độc lập** (hoặc mô hình có điều chỉnh đúng phụ thuộc).
2. Chúng có **cùng phân phối** trong mô hình được dùng.
3. Phân phối của biến đo gần **chuẩn** nếu dựa vào t ở `n` nhỏ; không có đuôi cực dài/hỗn hợp chưa xét.
4. Outcome được đo đúng, không mất mẫu có hệ thống hoặc sai đơn vị.

Nếu tổng thể hữu hạn được lấy mẫu **không hoàn lại với tỷ lệ lấy mẫu đáng kể**, có thể cần **finite population correction** hoặc phương pháp theo thiết kế thay cho công thức iid trên. Nếu dữ liệu theo thời gian hoặc nhiều yêu cầu cùng người dùng, cần phương pháp xử lý phụ thuộc. **Một công thức CI không sửa được thiên lệch chọn mẫu.**

### 7.2. Tính CI t cho bộ 12 quan sát

Từ dữ liệu:

\[
\sum x_i=215,\qquad\sum x_i^2=9565,\qquad n=12.
\]

Phương sai mẫu:

\[
s^2
=\frac{\sum x_i^2-\frac{(\sum x_i)^2}{n}}{n-1}
=\frac{9565-\frac{215^2}{12}}{11}
\approx519{,}36\text{ phút}^2.
\]

\[
s\approx22{,}79\text{ phút},\qquad
\widehat{SE}(\bar x)=\frac{s}{\sqrt{12}}
\approx6{,}58\text{ phút}.
\]

Với `df=11`, `t_{0{,}975;11}\approx2{,}201`, nên:

\[
CI_{t,95\%}
\approx17{,}92\pm 2{,}201\times6{,}58
\approx[\mathbf{3{,}44};\mathbf{32{,}40}]
\text{ phút}.
\]

**Đây là CI tính theo công thức t, chưa phải khẳng định CI có độ bao phủ đáng tin trên thực tế.** Mẫu chỉ có 12 quan sát và lệch mạnh do 90 phút; giả định chuẩn cho thời gian chờ là đáng nghi. Sự rộng của CI cũng cho thấy trung bình được xác định kém chính xác trong mẫu minh họa.

### 7.3. Tạm bỏ Q12 thì CI t thế nào?

Chỉ như một **kịch bản độ nhạy, không phải báo cáo chính thức thay thế**:

- `n=11`, `\bar x=125/11\approx11{,}36`.
- `s^2\approx4{,}45` phút²; `s\approx2{,}11` phút.
- `SE\approx0{,}64` phút.
- Dùng `t_{0{,}975;10}\approx2{,}228`: `CI_{t,95\%}\approx[9{,}95;\,12{,}78]` phút.

Khoảng này **hẹp đi mạnh**, nhưng **không thể tuyên bố đã đạt độ chính xác tốt hơn cho trung bình ban đầu**: tập mẫu đã thay đổi theo dữ liệu, ước lượng có thể hướng tới một quần thể bị loại bỏ các trường hợp chậm và việc lựa chọn kịch bản xảy ra sau khi nhìn thấy ngoại lệ.

### 7.4. Phát biểu đúng về “95%”

Theo diễn giải frequentist, nếu lặp lại **quy trình lấy mẫu và tạo CI** rất nhiều lần dưới đúng các giả định, thủ tục 95% sẽ bao phủ **tham số cố định** ở khoảng 95% lần lặp.

Không diễn giải CI của một lần tính là “có xác suất 95% trung bình thực nằm trong khoảng này” theo nghĩa frequentist thông thường. Và nếu giả định mô hình sai, mức **bao phủ thực tế không nhất thiết là 95%**, dù công thức được gọi là “CI 95%”.

## 8. Đánh giá giả định phân phối thay vì kiểm tra một p-value

### 8.1. Quan sát hình dạng

Với dữ liệu dương như thời gian phản hồi:

- Vẽ **histogram** và **dot/strip plot** để thấy từng quan sát.
- Xem **boxplot**, nhưng hiểu rằng hàng rào 1,5 IQR là chẩn đoán.
- Dùng **Q–Q plot chuẩn** để xem lệch khỏi dạng chuẩn; với mẫu 12, cần diễn giải thận trọng.
- So **mean, median, độ lệch chuẩn và phân vị cao**.
- Kiểm tra biến **theo nhóm** (ca làm việc, loại yêu cầu, vùng, kênh) để phát hiện hỗn hợp nhiều phân phối.
- Đối chiếu thời gian với nguồn; dữ liệu đến muộn hoặc sai timezone có thể tạo độ lệch rất lớn.

Trung bình 17,92 cao hơn trung vị 11,50 và có một điểm 90 phút là **bằng chứng mô tả về đuôi phải trong mẫu**, không phải chứng minh hình dạng phân phối tổng thể.

### 8.2. Kiểm định chuẩn tính có giải quyết vấn đề không?

Kiểm định như **Shapiro–Wilk** có thể hỗ trợ khảo sát xem mẫu có mâu thuẫn với giả định phân phối chuẩn hay không. Nhưng:

- `p > 0{,}05` **không chứng minh phân phối chuẩn**; mẫu nhỏ có thể thiếu power.
- `p < 0{,}05` cho thấy dữ liệu mâu thuẫn với giả thuyết chuẩn theo kiểm định, **không nói quan sát nào là lỗi**.
- Kết quả có thể nhạy với số mẫu, ngoại lệ, dữ liệu trùng mức hoặc tập con được chọn.
- Các giả định quan trọng khác như **độc lập, cách chọn mẫu, định nghĩa estimand và dữ liệu thiếu** không được kiểm tra bằng Shapiro–Wilk.

Do vậy, **không thiết kế quy trình** kiểu “Shapiro p>0,05 → dùng t; ngược lại → xóa ngoại lệ hoặc bootstrap, coi mọi vấn đề đã giải quyết”. Hãy phối hợp đồ thị, kiến thức nguồn, thiết kế nghiên cứu, so sánh phương pháp và đánh giá độ nhạy.

### 8.3. Định lý giới hạn trung tâm (CLT) giúp được gì?

Với một số điều kiện như quan sát độc lập/cấu trúc phụ thuộc thích hợp, phương sai hữu hạn và không có vài giá trị chi phối quá mức, **phân phối của trung bình mẫu** có thể xấp xỉ chuẩn khi `n` đủ lớn, **ngay cả khi dữ liệu gốc không chuẩn**.

Nhưng **không có ngưỡng thần kỳ “n≥30 luôn an toàn”**. Đuôi rất nặng, outlier hiếm, phân phối hỗn hợp, dữ liệu cụm hoặc thay đổi theo thời gian có thể khiến xấp xỉ kém. Với `n=12` và giá trị 90 cách rất xa 8–15, **không nên dựa vào CLT để tuyên bố CI t đã đáng tin**.

### 8.4. Thay đổi thang đo và estimand

Thời gian chờ dương đôi khi được mô hình hóa bằng **log**, phân phối lognormal, gamma hoặc mô hình thời gian đến sự kiện. Nhưng:

\[
E[\log X]\ne\log E[X]\quad\text{nói chung}.
\]

Lấy `\exp(\operatorname{mean}(\log X))` tạo **trung bình hình học** (khi xác định), **không phải** trung bình số học `E[X]`. Nếu mục tiêu báo cáo là “phút chờ bình quân”, không thể log-transform rồi back-transform như một cách “làm sạch outlier” mà không giải thích estimand mới hoặc mô hình tái biến đổi có hiệu chỉnh.

Với `X=0`, `\log X` không xác định. Việc cộng hằng số trước log cũng làm thay đổi đại lượng; phải có cơ sở.

## 9. Bootstrap: ước lượng độ bất định mà không giả định chuẩn cho dữ liệu gốc

### 9.1. Bootstrap iid hoạt động thế nào?

**Nonparametric bootstrap** lấy **có hoàn lại** từ mẫu hiện có, tạo nhiều tập bootstrap cùng kích thước `n`, rồi tính statistic trên từng tập:

1. Có dữ liệu quan sát `x_1,\ldots,x_{12}`.
2. Lấy ngẫu nhiên **12 giá trị có hoàn lại** từ chính 12 giá trị đó.
3. Tính mean hoặc median của tập bootstrap.
4. Lặp `B` lần, ví dụ `B=20.000`.
5. Lấy phân vị 2,5% và 97,5% của các statistic bootstrap để có **khoảng percentile bootstrap 95%**.

Ưu điểm: không cần giả định **bản thân dữ liệu gốc là chuẩn**. Nhưng vẫn có **giả định quan trọng**: các đơn vị quan sát có thể tái lấy mẫu theo cách phản ánh cơ chế sinh dữ liệu (thường là iid trong bootstrap cơ bản), mẫu đại diện đủ cho phân phối cần suy luận, và estimator có tính chất phù hợp.

**Bootstrap không tự sửa bias, thiếu nhóm, lỗi đo hoặc quan sát phụ thuộc.**

### 9.2. Vì sao bootstrap cũng nhạy với Q12 ở mẫu nhỏ?

Trong một lần bootstrap 12 giá trị, xác suất **không rút trúng Q12=90 lần nào** là:

\[
P(\text{không có }90)
=\left(\frac{11}{12}\right)^{12}
\approx35{,}2\%.
\]

Vì vậy, khoảng **35%** các tập bootstrap **không có 90 phút**, trong khi các tập khác có thể chứa 90 **một hoặc nhiều lần**. Phân phối bootstrap của mean có thể rất không đối xứng hoặc nhiều cụm, phản ánh **sự bất ổn do một giá trị đuôi**.

Ngay cả `B=100.000` cũng không giải quyết được vấn đề **chỉ có một giá trị 90 trong dữ liệu gốc**: tăng số lần bootstrap giảm nhiễu Monte Carlo của thuật toán, nhưng **không tạo thêm thông tin thật về phân phối đuôi hiếm**.

### 9.3. Bootstrap mean và median khác nhau

Median của mẫu gốc là **11,5 phút**. Bootstrap median có thể ít bị chi phối bởi **độ lớn** của 90, nhưng với dữ liệu nhỏ, nhiều giá trị lặp và các vị trí thứ tự rời rạc, CI percentile median có thể **không đạt đúng độ bao phủ danh nghĩa**.

Với một số dữ liệu/estimand, các phương pháp **BCa, bootstrap-t, khoảng dựa trên thống kê thứ tự** hoặc mô hình được xác định rõ có thể phù hợp hơn. Tuy nhiên, **không có phương pháp nào tự động tốt nhất**. Phải cân nhắc `n`, thiên lệch, phương pháp lấy mẫu và đặc điểm của statistic, rồi nếu có thể đánh giá độ bao phủ bằng mô phỏng theo kịch bản.

### 9.4. Dữ liệu cụm hoặc chuỗi thời gian: không bootstrap từng dòng tùy tiện

Nếu một người dùng gửi nhiều yêu cầu, các thời gian phản hồi có thể tương quan **trong cùng người dùng**. Bootstrap từng request theo iid có thể ước lượng sai biến động. Có thể cần **cluster bootstrap** theo người dùng hoặc phương pháp đúng thiết kế.

Nếu dữ liệu là chuỗi ngày, các điểm liên tiếp có thể phụ thuộc thời gian; bootstrap từng ngày độc lập phá cấu trúc chuỗi. Có thể phải dùng **block bootstrap** hoặc mô hình chuỗi thời gian.

Không dùng bootstrap theo dòng để “chứng minh” hiệu ứng A/B test khi **đơn vị phân ngẫu nhiên là người dùng** nhưng dữ liệu có nhiều sự kiện/phiên mỗi người.

## 10. Thực hành Python/pandas: từ chẩn đoán đến khoảng tin cậy

Đoạn mã tự chứa dưới đây dùng `numpy`, `pandas`, `scipy` và `matplotlib`. Các thư viện được dùng **trong ví dụ**, không phải yêu cầu phải dùng tất cả cho mọi phân tích thực.

### 10.1. Khởi tạo và kiểm tra dữ liệu

```python
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib.pyplot as plt

df = pd.DataFrame({
    "request_id": [f"Q{i:02d}" for i in range(1, 13)],
    "first_reply_minutes": [
        8, 9, 10, 10, 11, 11,
        12, 12, 13, 14, 15, 90
    ]
})

assert len(df) == 12
assert df["request_id"].is_unique
assert not df["first_reply_minutes"].isna().any()
assert df["first_reply_minutes"].ge(0).all()

x = df["first_reply_minutes"].to_numpy(dtype=float)
n = len(x)

assert x.sum() == 215
assert np.square(x).sum() == 9565
assert np.sum(x == 90) == 1
```

### 10.2. Trung tâm, phân tán, IQR và cờ ngoại lệ

```python
mean_raw = float(x.mean())
median_raw = float(np.median(x))
sd_sample = float(x.std(ddof=1))
se_mean = sd_sample / np.sqrt(n)

q1, q3 = np.quantile(x, [0.25, 0.75], method="linear")
iqr = q3 - q1
low_fence = q1 - 1.5 * iqr
high_fence = q3 + 1.5 * iqr

df["is_iqr_outlier"] = (
    (df["first_reply_minutes"] < low_fence)
    | (df["first_reply_minutes"] > high_fence)
)

assert np.isclose(mean_raw, 215/12)
assert median_raw == 11.5
assert np.isclose(q1, 10.0)
assert np.isclose(q3, 13.25)
assert np.isclose(iqr, 3.25)
assert np.isclose(high_fence, 18.125)
assert df.loc[df["is_iqr_outlier"], "request_id"].tolist() == ["Q12"]

print({
    "n": n,
    "mean": round(mean_raw, 4),
    "median": median_raw,
    "sample_sd": round(sd_sample, 4),
    "sample_se_mean": round(se_mean, 4),
    "IQR": iqr,
    "upper_fence": high_fence,
})
```

Để tương thích với NumPy cũ hơn nếu tham số `method="linear"` chưa được hỗ trợ, cần dùng API phù hợp phiên bản và xác nhận kết quả. Trong R, `quantile(x, type=7)` tương ứng cách nội suy tuyến tính dùng ở đây.

### 10.3. So sánh các kịch bản độ nhạy

```python
# Kịch bản chẩn đoán: bỏ Q12; không coi là tự động sửa dữ liệu.
x_without_q12 = df.loc[
    df["request_id"] != "Q12",
    "first_reply_minutes"
].to_numpy(dtype=float)

# Trim 10% mỗi đuôi: với n=12, bỏ 1 giá trị mỗi phía.
trimmed_mean = float(stats.trim_mean(x, proportiontocut=0.1))

# Winsor đúng 1 phần tử mỗi phía, thay bằng giá trị kế cận.
w = np.sort(x.copy())
w[0] = w[1]       # 8 -> 9
w[-1] = w[-2]     # 90 -> 15
winsor_mean = float(w.mean())

# Kịch bản riêng: nếu log chứng minh 90 là 9, SỬA thay vì xóa.
x_corrected = x.copy()
x_corrected[x_corrected == 90] = 9.0

assert np.isclose(x_without_q12.mean(), 125/11)
assert np.median(x_without_q12) == 11.0
assert np.isclose(trimmed_mean, 11.7)
assert np.isclose(winsor_mean, 11.75)
assert np.isclose(x_corrected.mean(), 134/12)
assert np.median(x_corrected) == 11.0

print(pd.Series({
    "mean_raw": mean_raw,
    "median_raw": median_raw,
    "mean_without_q12_diagnostic": x_without_q12.mean(),
    "trimmed_10pct_each_tail": trimmed_mean,
    "winsor_one_each_tail": winsor_mean,
    "mean_if_90_verified_as_9": x_corrected.mean(),
}).round(4))
```

**Không dùng cùng lúc nhiều quy tắc “sửa” rồi gộp thành một thống kê thiếu minh bạch.** Hai kịch bản **tạm bỏ Q12** và **sửa Q12 nếu có bằng chứng 90→9** là hai câu hỏi khác nhau.

### 10.4. Leave-one-out cho toàn bộ yêu cầu

```python
total = x.sum()
df["loo_mean"] = (total - df["first_reply_minutes"]) / (n - 1)
df["change_vs_full"] = df["loo_mean"] - mean_raw

assert np.isclose(df["loo_mean"].min(), 125/11)
assert np.isclose(df["loo_mean"].max(), 207/11)
assert (
    df.loc[df["request_id"].eq("Q12"), "loo_mean"].iloc[0]
    < df.loc[df["request_id"].ne("Q12"), "loo_mean"].min()
)

print(df[[
    "request_id", "first_reply_minutes",
    "is_iqr_outlier", "loo_mean", "change_vs_full"
]])
```

`loo_mean` ở đây là **một diagnostic statistic**, không phải CI và không phải chuỗi các ước lượng độc lập. Với dữ liệu nhiều yêu cầu/một người, cần cân nhắc loại cả cụm nếu muốn đo ảnh hưởng ở cấp người dùng.

### 10.5. Khoảng tin cậy t và giả định

```python
confidence = 0.95

ci_t = stats.t.interval(
    confidence=confidence,
    df=n - 1,
    loc=mean_raw,
    scale=se_mean,
)

ci_t_without_q12 = stats.t.interval(
    confidence=confidence,
    df=len(x_without_q12) - 1,
    loc=x_without_q12.mean(),
    scale=x_without_q12.std(ddof=1) / np.sqrt(
        len(x_without_q12)
    ),
)

print("CI t 95% cho mean dữ liệu gốc:", ci_t)
print("CI t 95% bỏ Q12 (chỉ để so độ nhạy):",
      ci_t_without_q12)

assert np.allclose(ci_t, [3.44, 32.40], atol=0.03)
assert np.allclose(
    ci_t_without_q12, [9.95, 12.78], atol=0.03
)
```

Kết quả kiểm thử xác minh **phép tính**. Nó **không xác minh giả định phân phối** hoặc chất lượng của CI khi có đuôi dài. Không dùng một kiểm tra code thành công làm bằng chứng CI có độ bao phủ thật là 95%.

### 10.6. Bootstrap mean và median

```python
rng = np.random.default_rng(2026)
B = 20_000

# Mỗi hàng là một mẫu bootstrap 12 giá trị, có hoàn lại.
idx = rng.integers(low=0, high=n, size=(B, n))
boot_samples = x[idx]

boot_means = boot_samples.mean(axis=1)
boot_medians = np.median(boot_samples, axis=1)

ci_boot_mean = np.quantile(
    boot_means, [0.025, 0.975]
)
ci_boot_median = np.quantile(
    boot_medians, [0.025, 0.975]
)

fraction_without_90 = np.mean(
    (boot_samples != 90).all(axis=1)
)

print("Bootstrap percentile CI mean:", ci_boot_mean)
print("Bootstrap percentile CI median:", ci_boot_median)
print("Tỷ lệ bootstrap không có 90:", fraction_without_90)

assert boot_samples.shape == (B, n)
assert np.isfinite(ci_boot_mean).all()
assert np.isfinite(ci_boot_median).all()
assert abs(fraction_without_90 - (11/12)**12) < 0.02
```

**Không có một cặp số CI bootstrap cố định cần ghi nhớ:** kết quả Monte Carlo phụ thuộc seed, số lần bootstrap, thư viện và phương pháp phân vị; CI có thể thay đổi khi chạy lại khác seed. Giá trị **`(11/12)^12≈35,2%`** là xác suất lý thuyết quan trọng hơn việc nhớ một cặp phân vị của một lần mô phỏng.

Nếu muốn so hai nhóm trong thử nghiệm, nên bootstrap **đúng đơn vị được phân ngẫu nhiên** và tính statistic chênh lệch trên mỗi lần bootstrap, không tách nhóm/cụm tùy tiện rồi gọi đó là ước lượng tác động nhân quả.

### 10.7. Biểu đồ kiểm tra hình dạng

```python
fig, ax = plt.subplots(figsize=(8, 3))

ax.scatter(
    np.arange(1, n+1), np.sort(x),
    label="Thời gian phản hồi đã sắp"
)
ax.axhline(mean_raw, linestyle="--",
           label=f"Mean = {mean_raw:.2f}")
ax.axhline(median_raw, linestyle=":",
           label=f"Median = {median_raw:.2f}")
ax.set(
    title="Phân phối thời gian phản hồi (dữ liệu giả định)",
    xlabel="Vị trí quan sát khi sắp tăng",
    ylabel="Phút"
)
ax.legend()
plt.tight_layout()
plt.show()

# Q-Q plot là kiểm tra mô tả, không xác minh độc lập.
stats.probplot(x, dist="norm", plot=plt)
plt.title("Q-Q plot chuẩn (mẫu 12 yêu cầu)")
plt.tight_layout()
plt.show()
```

Khi tạo báo cáo cho người quản lý, nên hiển thị đủ **mean, median, n, đuôi chậm, nguồn ngoại lệ và trạng thái kiểm tra**. Không được che Q12 khỏi đồ thị chỉ vì điểm này làm phần còn lại sát đáy.

## 11. Thực hành tương đương bằng R

Đoạn mã sau sử dụng **base R** và tạo đúng bộ 12 yêu cầu để người học có thể tự đối soát kết quả chính.

### 11.1. Khởi tạo, trung tâm và IQR

```r
x <- c(
  8, 9, 10, 10, 11, 11,
  12, 12, 13, 14, 15, 90
)
request_id <- sprintf("Q%02d", seq_along(x))
dat <- data.frame(
  request_id = request_id,
  first_reply_minutes = x
)

n <- length(x)
mean_raw <- mean(x)
median_raw <- median(x)
s <- sd(x)              # Phương sai mẫu: var(x) chia n-1.
se <- s / sqrt(n)

qs <- quantile(x, probs = c(0.25, 0.75), type = 7)
q1 <- unname(qs[1])
q3 <- unname(qs[2])
iqr <- q3 - q1
upper_fence <- q3 + 1.5 * iqr

dat$is_iqr_outlier <- (
  dat$first_reply_minutes > upper_fence
  | dat$first_reply_minutes < q1 - 1.5 * iqr
)

stopifnot(
  n == 12L,
  !anyDuplicated(dat$request_id),
  sum(x) == 215,
  sum(x^2) == 9565,
  isTRUE(all.equal(mean_raw, 215/12)),
  median_raw == 11.5,
  q1 == 10,
  q3 == 13.25,
  iqr == 3.25,
  upper_fence == 18.125,
  identical(dat$request_id[dat$is_iqr_outlier], "Q12")
)
```

### 11.2. Trim, winsor và kiểm tra từng quan sát

```r
# Tạm bỏ Q12 chỉ để chẩn đoán.
x_without_q12 <- x[request_id != "Q12"]

# trim=0.1: floor(0.1*12)=1 mỗi đuôi.
trimmed_mean <- mean(x, trim = 0.1)

# Winsor bằng cách thay một quan sát ở mỗi đầu.
w <- sort(x)
w[1] <- w[2]
w[length(w)] <- w[length(w)-1]
winsor_mean <- mean(w)

# Nếu có log chứng minh 90 nhập nhầm thành 9.
x_corrected <- x
x_corrected[x_corrected == 90] <- 9

# Leave-one-out, không phải khoảng tin cậy.
loo_means <- (sum(x) - x) / (n - 1)

stopifnot(
  isTRUE(all.equal(mean(x_without_q12), 125/11)),
  median(x_without_q12) == 11,
  isTRUE(all.equal(trimmed_mean, 11.7)),
  isTRUE(all.equal(winsor_mean, 11.75)),
  isTRUE(all.equal(mean(x_corrected), 134/12)),
  median(x_corrected) == 11,
  isTRUE(all.equal(min(loo_means), 125/11)),
  isTRUE(all.equal(max(loo_means), 207/11))
)

print(data.frame(
  request_id, original = x, loo_mean = loo_means
))
```

`trim=0.1` không có nghĩa bỏ **10% tổng số** ở một đầu: trong ví dụ R loại `floor(0.1×12)=1` giá trị nhỏ nhất và một giá trị lớn nhất. Với mẫu khác hoặc ngưỡng khác, số quan sát bị bỏ có thể thay đổi theo quy tắc làm tròn.

### 11.3. CI t 95% và bootstrap

```r
# t.test một mẫu cho CI t của mean.
ci_t <- t.test(x, conf.level = 0.95)$conf.int
ci_t_without_q12 <- t.test(
  x_without_q12, conf.level = 0.95
)$conf.int

stopifnot(
  isTRUE(all.equal(as.numeric(ci_t), c(3.44, 32.40),
                   tolerance = 0.03)),
  isTRUE(all.equal(as.numeric(ci_t_without_q12),
                   c(9.95, 12.78), tolerance = 0.03))
)

set.seed(2026)
B <- 20000L
boot_mean <- replicate(
  B, mean(sample(x, size = n, replace = TRUE))
)
boot_median <- replicate(
  B, median(sample(x, size = n, replace = TRUE))
)

ci_boot_mean <- quantile(
  boot_mean, c(0.025, 0.975)
)
ci_boot_median <- quantile(
  boot_median, c(0.025, 0.975)
)

print(list(
  ci_t = ci_t,
  ci_t_without_q12_diagnostic = ci_t_without_q12,
  bootstrap_mean_percentile = ci_boot_mean,
  bootstrap_median_percentile = ci_boot_median
))
```

R và NumPy có thể dùng **bộ sinh số ngẫu nhiên khác nhau**, nên cùng seed 2026 không bảo đảm kết quả bootstrap từng lần giống hệt. So sánh **định nghĩa statistic, quy trình resampling và phương pháp quantile**, không so từng số ngẫu nhiên.

### 11.4. Vẽ đồ thị và đánh giá giả định

```r
plot(
  seq_along(x), sort(x), pch = 19,
  xlab = "Vị trí sau sắp xếp",
  ylab = "Phút phản hồi",
  main = "Thời gian phản hồi (giả định)"
)
abline(h = mean_raw, lty = 2)
abline(h = median_raw, lty = 3)

qqnorm(x, main = "Q-Q plot chuẩn")
qqline(x)

# Kiểm định chỉ là bằng chứng bổ trợ:
shapiro_result <- shapiro.test(x)
print(shapiro_result)
```

Nếu `shapiro.test` cho p-value nhỏ, không suy ra **Q12 chắc chắn là lỗi**; nếu p-value lớn, cũng không suy ra dữ liệu gốc **chắc chắn phân phối chuẩn**. Hai kiểm tra quan trọng khác — **độ độc lập và tính đại diện** — nằm ngoài phạm vi của phép kiểm định này.

## 12. Chọn phương pháp ước lượng theo mục tiêu, không theo kết quả mong muốn

| Câu hỏi kinh doanh | Estimand phù hợp | Phương pháp có thể cân nhắc | Rủi ro cần nói rõ |
|---|---|---|---|
| Bình quân số phút phản hồi trên mọi yêu cầu đủ điều kiện? | **Trung bình số học** `\mu` | Mean, SE/CI theo thiết kế/mô hình; kiểm tra độ nhạy với outlier | Nhạy với đuôi dài; CI t sai độ bao phủ nếu giả định không phù hợp. |
| Một yêu cầu “điển hình” chờ bao lâu? | **Trung vị** | Median và CI phù hợp (bootstrap hoặc order-statistic tùy dữ liệu) | Median không biểu diễn tổng tải; n nhỏ và dữ liệu rời rạc gây khó ước lượng CI. |
| Trường hợp phản hồi chậm nhất của nhóm khách hàng đang ra sao? | **Phân vị cao** hoặc tỷ lệ vượt SLA | Phân vị 90/95, tỷ lệ quá ngưỡng, CI cho tỷ lệ/phân vị | Cần mẫu đủ lớn ở đuôi; một outlier làm phân vị cao bất ổn. |
| Muốn một trung tâm ít bị chi phối bởi ngoại lệ theo quy tắc cố định? | **Trimmed mean** | Trim theo quy tắc đã chốt, CI robust tương ứng | Estimand **khác mean gốc**; có thể bỏ những trường hợp vận hành quan trọng. |
| Muốn giới hạn đóng góp của giá trị cực đoan trong một estimator? | **Winsorized mean** | Winsor theo ngưỡng được định trước, CI robust tương ứng | Cần ghi ngưỡng; không coi giá trị thay thế là dữ liệu thật. |
| Ngoại lệ là lỗi đo đã xác minh? | Đại lượng của dữ liệu **đã sửa đúng** | Sửa nguồn có nhật ký, tính lại toàn bộ KPI | Không được “sửa” theo suy đoán hoặc chỉ vì cần p-value đẹp. |
| Dữ liệu nhiều người dùng/lặp theo thời gian? | Mean/median của **quần thể đã định nghĩa** | Cluster-aware, block bootstrap hoặc mô hình đúng phụ thuộc | Bootstrap iid/t SE thông thường thường không đủ. |
| Một số yêu cầu chưa được phản hồi? | Tỷ lệ phản hồi trước SLA hoặc phân phối thời gian đến sự kiện | Survival analysis/censoring-aware nếu phù hợp | Loại yêu cầu chưa phản hồi có thể tạo selection bias. |

### 12.1. Một checklist thực hành trước khi quyết định xử lý Q12

1. **Kiểm tra timestamp gốc:** Thời điểm gửi và phản hồi có đúng múi giờ, định dạng và đơn vị không?
2. **Kiểm tra trạng thái:** Đây có phải phản hồi đầu tiên hợp lệ, hay event retry/replay/notification không liên quan?
3. **Kiểm tra dữ liệu đến muộn:** Event có bị gán sai kỳ do `ingested_at` thay vì `occurred_at` không?
4. **Kiểm tra quy tắc đủ điều kiện:** Q12 thuộc cùng phân khúc, loại yêu cầu và cửa sổ đo không?
5. **Kiểm tra tính độc lập:** Có nhiều yêu cầu từ cùng người dùng/nhân viên vận hành không?
6. **Phân biệt lỗi và cực trị thật:** Có bằng chứng xác minh sửa/xóa không?
7. **Giữ đối chiếu:** Báo kết quả gốc, trung vị, phân vị cao, chẩn đoán leave-one-out, và kịch bản sửa chỉ khi có chứng cứ.
8. **Đánh giá CI:** Phương pháp nào phù hợp với mẫu, phân phối, thiết kế và estimand? Có cần thêm dữ liệu không?

Một phân tích độ nhạy tốt **không nhất thiết dẫn đến thay đổi dữ liệu**. Có khi kết luận hợp lý là **giữ Q12**, báo trung bình cao hơn trung vị và điều tra nguyên nhân phản hồi chậm.

## 13. Trình bày kết quả cho người ra quyết định

Một bản ghi kết luận EDA/CI nên tách rõ:

### Quan sát

> “Trong 12 yêu cầu giả định đủ tiêu chuẩn, thời gian phản hồi đầu tiên trung bình là **17,92 phút**, trung vị **11,50 phút**. Mười một yêu cầu nằm trong khoảng **8–15 phút**, một yêu cầu ở **90 phút**. Quy tắc 1,5 IQR gắn cờ 90 phút để điều tra.”

### Độ nhạy

> “Nếu **tạm bỏ** yêu cầu 90 phút để chẩn đoán, trung bình thành **11,36 phút**, còn trung vị là **11,00 phút**. Trim 10% mỗi đuôi cho **11,70 phút**; winsor một giá trị mỗi đuôi cho **11,75 phút**. Các đại lượng phản ánh quy tắc/estimand khác nhau, không phải các cách thay thế mặc định cho KPI gốc.”

### Độ bất định và giả định

> “CI t 95% cho mean dữ liệu gốc theo giả định iid và chuẩn ở mẫu nhỏ là khoảng **3,44–32,40 phút**, rất rộng và cần thận trọng vì phân phối có đuôi phải mạnh. Nếu mẫu không độc lập hoặc không đại diện, độ bao phủ danh nghĩa không được bảo đảm. Bootstrap cũng có giới hạn với chỉ một quan sát ở đuôi.”

### Bước tiếp theo

> “Đối soát thời gian phản hồi 90 phút với log gốc; giữ nguyên nếu hợp lệ. Mở rộng mẫu và phân tích theo nhóm yêu cầu/ca vận hành, bổ sung tỷ lệ vượt SLA và phân vị cao. Chọn trước estimand và phương pháp suy luận phù hợp, không loại bản ghi chỉ để làm CI hẹp hơn.”

Không nên kết luận “90 phút chắc chắn là lỗi” hoặc “chỉ số đã cải thiện” nếu chưa có bằng chứng. Trong A/B test, cũng không tuyên bố biến thể thắng chỉ vì một kịch bản loại ngoại lệ tạo p-value nhỏ, khi kịch bản đó chưa được định nghĩa trước và không có lý do đo lường.

## 14. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Xóa outlier chỉ vì nằm ngoài 1,5 IQR | Loại trường hợp thật, tạo bias và che đuôi chậm | IQR là **cờ chẩn đoán**; xác minh nguồn và estimand. |
| Thay 90→9 vì thấy “hợp lý hơn” | Bịa dữ liệu | Chỉ sửa khi có log/bằng chứng và lịch sử chỉnh sửa. |
| Coi mean, median, trimmed mean là cùng một parameter | Diễn giải sai mục tiêu | Định nghĩa estimand trước, công bố khác biệt. |
| Bỏ một dòng rồi gọi dải leave-one-out là CI | Nhầm độ nhạy với độ bất định lấy mẫu | Dùng phương pháp CI theo thiết kế/mô hình. |
| Cho rằng CI t luôn đúng vì phần mềm trả kết quả | Không kiểm tra chuẩn tính, độc lập, dữ liệu thiếu | Rà giả định và mức tin cậy của thủ tục. |
| `n≥30` là đủ cho mọi đuôi phân phối | Có thể sai với đuôi nặng, nhiều cụm hoặc phụ thuộc | Kiểm tra hình dạng, cỡ mẫu hiệu dụng và độ ổn định. |
| Shapiro p>0,05 được hiểu là “đã chứng minh chuẩn” | Suy luận nhị phân quá mức | Kết hợp đồ thị, kiến thức nguồn và thiết kế nghiên cứu. |
| Bootstrap 100.000 lần được coi như có 100.000 quan sát thật | Đánh giá sai thông tin về đuôi hiếm | Hiểu bootstrap resample từ cùng `n` gốc; thêm dữ liệu thật nếu cần. |
| Bootstrap từng event khi người dùng có nhiều event | SE/CI có thể thấp giả do phụ thuộc | Resample ở cấp cụm/đơn vị thiết kế khi phù hợp. |
| Winsor rồi dùng t CI naïve cho mean gốc | Estimand và sai số chuẩn không khớp | Dùng CI robust tương ứng và báo quy tắc winsor. |
| Lấy log rồi exp(mean log) gọi là mean số học | Thực ra là geometric mean nếu không có hiệu chỉnh | Nêu rõ estimand và mô hình tái biến đổi. |
| Chỉ báo median, bỏ qua đuôi SLA | Che nhóm người dùng chờ rất lâu | Báo cùng phân phối, phân vị cao, tỷ lệ vượt SLA. |
| Coi yêu cầu không có phản hồi là thời gian 0 | Biến “không phản hồi” thành “phản hồi ngay” | Xử lý censoring/không phản hồi phù hợp. |
| Chọn ngưỡng loại outlier sau khi xem kết quả A/B | Tăng rủi ro cherry-picking | Định quy tắc trước, báo tất cả kịch bản hợp lý. |
| Gộp dữ liệu nhiều kỳ đã thay đổi tracking | Sai đơn vị/thời điểm và phân phối không đồng nhất | So data contract, version tracking, timezone, snapshot. |

## 15. Bài tập tự luyện

### Bài 1 — Trung bình và trung vị

Cho 12 thời gian phản hồi:

```text
8, 9, 10, 10, 11, 11, 12, 12, 13, 14, 15, 90
```

Hãy tính trung bình, trung vị và chênh lệch trung bình trừ trung vị. Con số nào phù hợp hơn để nói về **tổng phút chờ trên tất cả yêu cầu**? Con số nào thuận tiện hơn để mô tả **trải nghiệm điển hình**? Giải thích lựa chọn theo estimand.

### Bài 2 — Quy tắc IQR

Với phân vị theo cách nội suy tuyến tính `Q_1=10` và `Q_3=13{,}25`, hãy tính IQR, hàng rào dưới/trên với hệ số 1,5 và chỉ ra giá trị bị gắn cờ. “Bị gắn cờ” có đồng nghĩa giá trị sai không?

### Bài 3 — Bỏ dòng và sửa lỗi có bằng chứng

Tính mean/median khi **tạm bỏ 90 phút**. Sau đó giả sử log xác minh 90 thực chất là 9: tính mean/median sau khi **sửa** mà vẫn giữ đủ 12 dòng. Vì sao hai tình huống không được viết chung là “lọc ngoại lệ”?

### Bài 4 — Trimmed và winsorized

Với quy tắc trim **10% ở mỗi đuôi** (lấy `k=\lfloor0{,}1\times12\rfloor=1`), hãy tính trimmed mean. Với winsor **một quan sát ở mỗi đuôi**, thay 8→9 và 90→15, hãy tính winsorized mean. Hai giá trị này có phải là ước lượng mặc định cho **mean gốc** không?

### Bài 5 — Leave-one-out

Viết công thức mean sau khi bỏ quan sát `x_i`. Hãy tính mean nhỏ nhất và lớn nhất trong 12 lần bỏ một quan sát. Có thể gọi khoảng giá trị đó là “CI 95%” không?

### Bài 6 — CI t và giả định

Cho `n=12`, `\bar x=215/12`, `\sum x_i^2=9565` và `t_{0{,}975;11}\approx2{,}201`. Hãy tính `s^2`, `SE` và CI t 95%. Nêu ít nhất ba điều kiện cần kiểm tra trước khi trình bày khoảng này như kết quả suy luận đáng tin.

### Bài 7 — Bootstrap không sinh thêm dữ liệu thật

Nếu bootstrap **12 giá trị có hoàn lại** từ mẫu gốc 12 giá trị chỉ có một số 90, xác suất một mẫu bootstrap **không chứa 90** là bao nhiêu? Vì sao tăng `B` từ 5.000 lên 50.000 lần không giải quyết được thiếu thông tin về đuôi thật?

### Bài 8 — Trung bình sau log

Một đồng nghiệp bảo “Dữ liệu lệch phải nên tính `exp(mean(log(x)))`, rồi gọi đó là thời gian chờ trung bình”. Hãy giải thích đại lượng thực sự được tính và vì sao không thể tự coi nó là `E[X]`.

### Bài 9 — Độc lập và thiết kế lấy mẫu

Trong một bộ lớn hơn, 300 yêu cầu được gửi bởi **30 người dùng**, mỗi người có 10 yêu cầu. Nếu bootstrap 300 dòng như 300 quan sát độc lập, có rủi ro gì? Khi nào nên cân nhắc bootstrap theo người dùng?

### Bài 10 — Đuôi chậm và chính sách vận hành

Nhóm vận hành muốn giảm số yêu cầu **chờ quá 30 phút**. Trong 12 giá trị minh họa, có bao nhiêu yêu cầu vượt 30 phút và tỷ lệ quan sát là bao nhiêu? Nếu chỉ báo trung vị 11,5 phút thì đã mô tả đủ chất lượng SLA chưa?

### Bài 11 — Giá trị 90 phút có hợp lệ

Sau điều tra, nhóm xác nhận Q12=90 do một yêu cầu cần xử lý thủ công, không có lỗi tracking. Bạn sẽ chọn **giữ hay loại** Q12 trong KPI mean cho **mọi yêu cầu đủ điều kiện**? Những chỉ số bổ sung nào giúp quản lý hiểu cả mức trung tâm lẫn đuôi chậm?

### Bài 12 — Viết kết luận với giới hạn

Hãy viết một đoạn ngắn gồm: (i) quan sát có số; (ii) kết quả độ nhạy; (iii) giới hạn của CI; (iv) bước kiểm chứng kế tiếp. Không dùng ngôn ngữ “ngoại lệ chắc chắn sai” hay “CI 95% chắc chắn đúng” khi chưa có bằng chứng.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** `\bar x=215/12\approx17{,}92` phút; median `(11+12)/2=11{,}5` phút; chênh khoảng **6,42 phút**. Mean phản ánh tổng tải bình quân, median mô tả điểm trung tâm ít nhạy với độ lớn của đuôi cao. Cần nêu cả hai nếu mục tiêu kinh doanh gồm tải và trải nghiệm.

**Bài 2.** `IQR=13{,}25-10=3{,}25`; hàng rào dưới `10-4{,}875=5{,}125`, trên `13{,}25+4{,}875=18{,}125`. Q12=90 bị gắn cờ. **Không** suy ra lỗi đo; phải đối soát nguồn.

**Bài 3.** Bỏ Q12: mean `125/11\approx11{,}36`, median **11** phút, `n=11`. Nếu xác minh sửa 90→9: mean `134/12\approx11{,}17`, median **11** phút, `n=12`. Bỏ dòng thay đổi đối tượng phân tích; sửa lỗi có bằng chứng giữ đơn vị và khôi phục giá trị đúng.

**Bài 4.** Trim bỏ 8 và 90, còn tổng 117 trên 10 giá trị → **11,70 phút**. Winsor thay 8→9 và 90→15, tổng 141 trên 12 → **11,75 phút**. Chúng là estimator robust theo quy tắc xác định, không mặc nhiên “mean đúng” của dữ liệu gốc.

**Bài 5.** `\bar x_{(-i)}=(215-x_i)/11`. Nhỏ nhất khi bỏ 90: `125/11\approx11{,}36`; lớn nhất khi bỏ 8: `207/11\approx18{,}82`. Dải này chỉ là **leave-one-out sensitivity**, **không phải CI**.

**Bài 6.** `s^2=(9565-215^2/12)/11\approx519{,}36` phút²; `s\approx22{,}79`, `SE\approx6{,}58`; khoảng t `17{,}92\pm2{,}201\times6{,}58\approx[3{,}44;32{,}40]` phút. Cần xem thiết kế lấy mẫu, tính độc lập, phân phối có quá lệch/đuôi dày không, dữ liệu đo đúng và có thiếu có hệ thống không.

**Bài 7.** `P(\text{không có 90})=(11/12)^{12}\approx35{,}2\%`. Tăng B chỉ giảm **nhiễu do mô phỏng từ mẫu hiện có**, không sinh thêm quan sát độc lập về đuôi thật.

**Bài 8.** `\exp(\operatorname{mean}(\log X))` là **trung bình hình học** của quan sát dương, không nói chung bằng **trung bình số học** `\operatorname{mean}(X)`; phép biến đổi làm thay đổi estimand nếu không có mô hình tái biến đổi phù hợp.

**Bài 9.** Nhiều yêu cầu cùng người có thể có tương quan nội cụm; resample 300 dòng iid có thể làm SE/CI sai. Khi quần thể và đơn vị lấy mẫu là người dùng/cụm, cân nhắc **resample theo người dùng** rồi giữ các yêu cầu thuộc cụm, với phương pháp tính statistic và trọng số phù hợp.

**Bài 10.** Chỉ Q12=90 vượt **30 phút**, tỷ lệ trong 12 dòng là `1/12\approx8{,}33\%`. Median 11,5 không cho biết có một trường hợp chậm lớn; nên báo cả **tỷ lệ vượt SLA, phân vị cao, n và các ca ngoại lệ**.

**Bài 11.** Nếu Q12=90 hợp lệ và thuộc phạm vi KPI mean của mọi yêu cầu đủ điều kiện, **giữ Q12**. Báo mean, median, đuôi/SLA, quy mô mẫu, CI có giả định và phân tích theo loại yêu cầu; nếu cần thay đổi định nghĩa KPI thì phải phê duyệt rõ, không xóa ca chậm vì làm trung bình cao.

**Bài 12.** Ví dụ: “Mẫu 12 yêu cầu có mean 17,92 phút và median 11,50 phút, với một quan sát 90 phút. Nếu tạm loại dòng này để kiểm tra độ nhạy, mean giảm còn 11,36 phút, cho thấy ảnh hưởng lớn của một quan sát. Khoảng t 95% [3,44;32,40] dựa vào giả định có thể không phù hợp với đuôi phải và n nhỏ; cần đối soát bản ghi, xem thiết kế mẫu và mở rộng dữ liệu trước khi suy luận. Nếu 90 phút hợp lệ, tiếp tục giữ nó trong KPI gốc và báo thêm tỷ lệ vượt SLA.”

</details>

## Checklist trước khi công bố ước lượng và khoảng tin cậy

- [ ] Đã định nghĩa **estimand, population, mẫu, grain, đơn vị đo và cửa sổ thời gian**.
- [ ] Phân biệt rõ **dữ liệu ngoại lệ hợp lệ** và **lỗi đã có bằng chứng**.
- [ ] Có số mẫu `n`, khoảng giá trị, mean, median và ít nhất một mô tả đuôi khi phù hợp.
- [ ] Quy tắc IQR hoặc ngưỡng ngoại lệ có định nghĩa; **không tự động xóa theo cờ**.
- [ ] Có kết quả **độ nhạy**, ví dụ leave-one-out, trimmed/winsorized theo quy tắc định trước.
- [ ] Không coi các kịch bản có tập dữ liệu/estimand khác nhau là cùng một mean.
- [ ] Nếu dùng CI t, kiểm tra **phân phối, n, độc lập, sampling design và chất lượng đo**.
- [ ] Nếu dùng bootstrap, chọn **đơn vị resample đúng**; không coi `B` lần lặp là `B` quan sát mới.
- [ ] Ghi rõ **mức tin cậy, phương pháp CI, cách tính và giả định**.
- [ ] Phân biệt độ nhạy với ngoại lệ, sai số chuẩn, bias và CI.
- [ ] Nếu có thay đổi giá trị do lỗi nguồn, giữ **lịch sử chỉnh sửa và bằng chứng xác minh**.
- [ ] Báo **giới hạn suy luận, tính đại diện, mối liên hệ với SLA**, cùng bước điều tra tiếp theo.

## Ghi nhớ

**Một ngoại lệ không tự động là lỗi, và một khoảng tin cậy được tính ra không tự động đáng tin.** Với 12 thời gian phản hồi giả định, mean **17,92 phút** cao hơn median **11,50 phút** vì một ca **90 phút**. Bỏ ca đó để chẩn đoán khiến mean còn **11,36 phút**; trimmed mean **11,70 phút** và winsorized mean **11,75 phút** đều phản ánh **quy tắc/estimand khác**. CI t 95% khoảng **3,44–32,40 phút** phụ thuộc giả định có thể không phù hợp với mẫu nhỏ, lệch phải; bootstrap cũng có giới hạn khi đuôi chỉ có một quan sát. Hãy xác định **đại lượng muốn ước lượng**, đối soát nguồn, kiểm tra độ nhạy, chọn phương pháp suy luận theo thiết kế và báo cáo minh bạch. Đó là nền tảng để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo trong **DATA_ANALYTICS** có căn cứ.
