# Phát hiện cơ hội mua kèm mà không suy luận thành tác động nhân quả

Một dashboard cho biết khách mua **sản phẩm A** có xu hướng mua **sản phẩm bổ sung B** cao hơn khách không mua A. Đội kinh doanh muốn đề xuất B cho tất cả khách đang có A và dự báo doanh số sẽ tăng tương ứng. Lập luận này có vẻ hợp lý nhưng bỏ qua một khoảng cách rất quan trọng: **hai sản phẩm thường xuất hiện cùng nhau** không có nghĩa **lời đề xuất mua B làm khách mua thêm**. Khách vốn có nhu cầu lớn có thể tự mua B dù không nhận đề xuất; người được liên hệ có thể được lựa chọn chính vì có xác suất mua cao; thậm chí hai sản phẩm có thể chỉ cùng xuất hiện trong đơn hàng vì thuộc một gói bán sẵn.

Trong chương **Giá trị khách hàng** của module **DATA_ANALYTICS**, bài này giúp người học biến câu hỏi “có cơ hội mua kèm nào đáng thử?” thành một kế hoạch phân tích có căn cứ. Ta sẽ dùng **phân tích giỏ hàng**, **tỷ lệ mua theo phân khúc**, **điều kiện đủ để được đề xuất**, **ước lượng giá trị kinh tế** và **thiết kế đối chứng** để phân biệt tín hiệu đáng điều tra với tác động đã được nhận diện.

Bài sử dụng **ba tình huống minh họa giả định, độc lập về dữ liệu**: (D1) 10.000 đơn hàng để nghiên cứu liên hệ giữa A và B; (D2) 4.000 khách có A nhưng chưa có B để xem một chiến dịch lịch sử được nhắm chọn không ngẫu nhiên; và (D3) 2.400 khách thuộc **cohort thử nghiệm riêng**, được phân bổ ngẫu nhiên để ước lượng tác động của đề xuất. **Không cộng số khách của D2 với D3, cũng không suy kết quả của D1 trực tiếp sang D2/D3**.

> **Giới hạn:** mọi số liệu và đơn vị tiền tệ trong bài đều được tạo cho mục đích học tập, không phải kết quả sản xuất hay dữ liệu thật của doanh nghiệp. Mã Python/SQL là ví dụ minh họa phương pháp. Phân tích liên hệ có thể đưa ra **giả thuyết và danh sách ứng viên**; muốn khẳng định một đề xuất làm tăng doanh thu cần đánh giá nhân quả phù hợp và kiểm tra giá trị thực sau chi phí, hoàn trả và các tác dụng phụ.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **mua kèm**, **bán nâng cấp**, **bán gộp** và **mua lặp lại**, vì mỗi quyết định có quần thể và KPI khác nhau.
2. Biến câu hỏi “A đi với B” thành định nghĩa **đơn vị giao dịch**, quần thể đủ điều kiện, thời gian quan sát và hành động khả thi.
3. Tính **support, confidence, lift**, và phân biệt lift của luật kết hợp với **risk ratio** hay **odds ratio**.
4. Đọc bảng **2×2** về sản phẩm A/B và nhận biết **giỏ hàng cùng kỳ không chứng minh trình tự mua**.
5. Lập danh sách khách có thể mua kèm dựa trên **trạng thái sở hữu, quyền tiếp cận, tính tương thích và nhu cầu**.
6. Nhận biết **selection bias**, khác biệt cơ cấu, mùa vụ, khuyến mại, thời điểm tiếp xúc và biến gây nhiễu chưa quan sát.
7. Phân biệt **purchase propensity** (xác suất mua) với **incremental uplift** (thay đổi xác suất do đề xuất).
8. Tính chênh lệch quan sát thô và chênh lệch chuẩn hóa theo phân khúc mà **không tự diễn giải thành hiệu ứng nhân quả**.
9. Đề xuất một thử nghiệm **randomized holdout**, chọn KPI chính, cửa sổ đo và guardrail.
10. Tính ví dụ **risk difference, relative lift, khoảng bất định và đóng góp biên sau chi phí**, có kiểm tra giả định.
11. Dùng **Python/pandas** hoặc SQL để dựng bảng giao dịch, kiểm tra mẫu số, chuẩn hóa theo phân khúc và đối soát outcome.
12. Viết khuyến nghị hành động có mức độ bằng chứng rõ ràng, không gây spam, nhắm khách không phù hợp hoặc suy luận quá mức.

## 2. Mua kèm là loại quyết định nào?

**Mua kèm (*cross-sell*)** là gợi ý một sản phẩm hoặc dịch vụ **bổ sung** cho sản phẩm khách đang có hay đang cân nhắc. Phân biệt:

| Khái niệm | Ví dụ giả định | Quyết định phân tích |
| --- | --- | --- |
| **Cross-sell** | Khách đã mua A, cân nhắc add-on B tương thích. | Ai đủ điều kiện nhận đề xuất B? B mang lại giá trị bổ sung nào? |
| **Up-sell** | Nâng gói A Basic lên A Pro. | Khách nào cần năng lực gói cao hơn, không trùng chức năng? |
| **Bundle** | Mua A+B cùng đơn với giá gói. | Giá gói có tăng lợi nhuận biên hay chỉ đổi cách ghi nhận đơn hàng? |
| **Repeat purchase** | Mua lại A sau khi sử dụng hết. | Tần suất mua lại và vòng đời tiêu thụ là gì? |
| **Recommendation ranking** | Xếp B, C, D theo thứ tự hiển thị. | Xếp hạng có làm tăng kết quả so với thứ tự đối chứng không? |

Người mua B nhiều không nhất thiết là người **đáng được gửi thêm đề xuất**. Một khách đã sở hữu B, không thể dùng B với gói của họ, hoặc đang có khiếu nại chưa giải quyết có thể là trường hợp **không nên tiếp cận**, dù mô hình dự báo xác suất mua cao.

### 2.1. Câu hỏi đủ cụ thể để hành động

Ví dụ một mục tiêu:

> “Trong các tài khoản đang sở hữu sản phẩm A nhưng **chưa sở hữu B tại thời điểm t0**, đã đủ điều kiện sử dụng B và được phép nhận thông tin phù hợp, việc hiển thị một đề xuất B đúng ngữ cảnh có làm tăng **số đơn B hợp lệ trong 30 ngày** và **đóng góp biên ròng** so với không hiển thị không?”

Một kế hoạch phải trả lời **ai, lúc nào, đề xuất gì, so với điều gì, tác động tới kết quả nào và có rủi ro gì**.

## 3. Ba tầng câu hỏi: liên hệ, dự báo và tác động

Ba mệnh đề sau **không tương đương**:

1. **Liên hệ:** “Khách có A thường mua B.”
2. **Dự báo:** “Dựa trên dữ liệu trước quyết định, khách này có xác suất mua B cao.”
3. **Nhân quả:** “Nếu gửi đề xuất B cho khách này thay vì không gửi, xác suất mua B sẽ tăng.”

Có thể viết:

\[
\begin{aligned}
\text{Liên hệ:}&\quad P(B=1\mid A=1),\\
\text{Dự báo:}&\quad P(Y=1\mid X=x),\\
\text{Tác động:}&\quad
\mathbb E[Y(1)-Y(0)\mid X=x].
\end{aligned}
\]

Ở đây \(Y(1)\) và \(Y(0)\) là hai kết quả tiềm năng của **cùng một khách** nếu nhận hoặc không nhận đề xuất. Ta không thể quan sát đồng thời cả hai trên cùng khách tại cùng thời điểm; điều đó tạo ra **bài toán phản thực (*counterfactual*)**.

| Tầng | Ví dụ dữ liệu | Hữu ích cho | Giới hạn |
| --- | --- | --- | --- |
| **Association** | A/B cùng xuất hiện trong đơn hàng. | Sàng lọc cặp sản phẩm để điều tra. | Không chứng minh thứ tự mua hoặc hiệu ứng đề xuất. |
| **Propensity** | Dự báo mua B từ hành vi trước t0. | Ước lượng nhu cầu/chọn nội dung có liên quan. | Dự báo cao không có nghĩa uplift cao. |
| **Uplift** | Đối chứng ngẫu nhiên giữa có/không đề xuất. | Quyết định nên hiển thị đề xuất cho ai. | Cần thiết kế, công suất và kiểm tra tác dụng phụ. |

**Quy tắc:** một tín hiệu association có thể tạo **giả thuyết thử nghiệm**, nhưng không được chuyển thẳng thành một **cam kết doanh thu tăng thêm**.

## 4. Chọn grain và thời điểm trước khi khai thác dữ liệu

Khi phân tích giỏ hàng, đơn vị thường là **`order_id`**. Khi đánh giá đề xuất cho khách, đơn vị thường là **`customer_id` hoặc `account_id`**. Đó là hai grain khác nhau.

| Câu hỏi | Grain | Mẫu số đúng |
| --- | --- | --- |
| A và B cùng xuất hiện trong bao nhiêu đơn? | **Đơn hàng** | Tất cả đơn đủ điều kiện trong thời kỳ. |
| Bao nhiêu khách có A đã từng mua B? | **Khách hàng** | Khách có A trong cohort, dedup theo customer ID. |
| Bao nhiêu người đã mua B sau đề xuất? | **Khách được phân bổ** | Mọi khách đủ điều kiện được gán ở thời điểm t0. |
| Bao nhiêu người đã mở đề xuất? | **Khách / exposure** tùy metric | Không tự dùng làm mẫu số KPI nhân quả chính. |
| Có thêm bao nhiêu B orders? | **Order B hợp lệ** | Có thể nhiều đơn/khách; cần định nghĩa khác purchase incidence. |

Nếu một đơn có ba dòng B do số lượng ba sản phẩm, luật giỏ hàng vẫn đếm **một order có B**, không phải ba giỏ. Nếu một khách đặt bốn đơn, chỉ số **khách mua B trong 30 ngày** vẫn đếm một khách đạt outcome.

### 4.1. Nơi thời gian làm thay đổi kết luận

Một người có thể mua B trước rồi mới mua A. Cặp A/B cùng xuất hiện trong **lịch sử khách hàng** không mặc định nghĩa là khách **sau khi mua A đã được mua kèm B**.

Để đánh giá đề xuất:

- Khóa **eligibility và feature** ở **t0**, trước can thiệp.
- Loại khách **đã sở hữu B tại t0** nếu mục tiêu là **first attach of B**.
- Outcome là mua B **trong [t0, t0+30 ngày)**, đã xác nhận và đủ điều kiện.
- Tránh tính **đơn đã đặt trước t0** hoặc hoàn thành thanh toán sau t0 nhưng quyết định mua đã diễn ra trước t0 như kết quả do đề xuất.
- Đặt chính sách rõ cho đơn bị hủy, hoàn tiền, đổi gói và mua qua kênh không được tracking.

Nếu không tách **biến trước quyết định** với **kết quả sau quyết định**, báo cáo có thể mắc **data leakage và reverse causality**.

## 5. Tình huống D1: 10.000 đơn hàng dùng để tìm cặp sản phẩm

D1 là bộ dữ liệu **độc lập** gồm **10.000 đơn đủ điều kiện**, mỗi đơn có hoặc không có A, B. Hai sản phẩm có thể xuất hiện cùng lúc trong một giỏ; chưa có thông tin về **khách đã sở hữu gì trước đó** hoặc đã nhận lời đề xuất nào.

| Đơn hàng | **Có B** | **Không B** | **Tổng** |
| --- | ---: | ---: | ---: |
| **Có A** | **1.600** | **2.400** | **4.000** |
| **Không A** | **1.200** | **4.800** | **6.000** |
| **Tổng** | **2.800** | **7.200** | **10.000** |

Đối soát:

\[
1600+2400+1200+4800
=\boxed{10000}.
\]

Ta có:

\[
P(A)=4000/10000=40\%,\qquad
P(B)=2800/10000=28\%,
\]

\[
P(A\cap B)=1600/10000=16\%.
\]

**Đây là quan hệ theo đơn hàng**, không phải tỷ lệ chuyển đổi của khách sau khi nhận tiếp thị.

## 6. Support, confidence và lift của luật A→B

### 6.1. Support: cặp xuất hiện thường đến đâu?

\[
\boxed{
\mathrm{support}(A\rightarrow B)
=P(A\cap B)
=\frac{1600}{10000}
=16{,}00\%.
}
\]

Support cho biết cặp có **đủ phổ biến để đáng điều tra** hay không. Một cặp có lift lớn nhưng chỉ có ba đơn có thể là nhiễu hoặc nhóm quá nhỏ, khó triển khai ở quy mô có ý nghĩa.

### 6.2. Confidence: trong đơn có A, B xuất hiện bao nhiêu?

\[
\boxed{
\mathrm{confidence}(A\rightarrow B)
=P(B\mid A)
=\frac{1600}{4000}
=40{,}00\%.
}
\]

Diễn giải đúng: **40% số đơn chứa A cũng chứa B**. Không viết “đề xuất B cho khách mua A sẽ khiến 40% mua thêm B”, vì bảng không ghi nhận hiệu ứng đề xuất.

### 6.3. Lift: so với mức phổ biến nền của B

\[
\boxed{
\begin{aligned}
\mathrm{lift}(A\rightarrow B)
&=\frac{P(B\mid A)}{P(B)}\\
&=\frac{0{,}40}{0{,}28}\\
&\approx1{,}43.
\end{aligned}
}
\]

Lift xấp xỉ **1,43** nghĩa là B xuất hiện trong đơn có A **thường hơn 1,43 lần mức xuất hiện chung của B trên toàn 10.000 đơn**.

| Giá trị lift | Ý nghĩa mô tả theo đơn |
| --- | --- |
| **>1** | Cặp cùng xuất hiện nhiều hơn nếu lấy xác suất nền làm chuẩn. |
| **≈1** | Gần mức xuất hiện kỳ vọng khi xét sự độc lập đơn giản. |
| **<1** | Cặp cùng xuất hiện ít hơn mức chuẩn độc lập. |

**Lift >1 không phải “tăng doanh số 43% do đề xuất”.** Đây là một tỷ lệ liên hệ từ dữ liệu không có can thiệp, và có thể chịu ảnh hưởng của phân khúc, giá, mùa vụ hoặc cách đóng gói sản phẩm.

### 6.4. Chiều ngược B→A có confidence khác

\[
\mathrm{confidence}(B\rightarrow A)
=\frac{1600}{2800}
\approx57{,}14\%.
\]

Support của hai chiều bằng nhau; lift của hai chiều bằng nhau dưới cùng phân phối chung; nhưng **confidence thay đổi vì mẫu số khác**. Không dùng confidence B→A để báo xác suất B trong đơn có A.

## 7. Phân biệt lift của association rule, risk ratio và odds ratio

Ở cùng bảng D1:

\[
P(B\mid A)=1600/4000=\boxed{40{,}00\%},
\]

\[
P(B\mid\neg A)=1200/6000=\boxed{20{,}00\%}.
\]

**Risk ratio** so hai tập đơn có và không có A:

\[
\mathrm{RR}_{A/\neg A}
=\frac{40\%}{20\%}
=\boxed{2{,}00}.
\]

**Odds ratio** của bảng 2×2:

\[
\mathrm{OR}
=\frac{1600\times4800}{2400\times1200}
\approx\boxed{2{,}67}.
\]

| Chỉ số D1 | Kết quả | Mẫu so sánh |
| --- | ---: | --- |
| `confidence(A→B)` | **40,00%** | Đơn **có A**. |
| `lift(A→B)` | **1,43** | B trong đơn có A so với **B ở mọi đơn**. |
| `RR(A vs no A)` | **2,00** | B trong đơn có A so với **đơn không có A**. |
| `OR` | **2,67** | Tỷ số odds B của hai tập đơn. |

**Lift 1,43 không bằng RR 2,00.** Cùng một bộ dữ liệu, việc chọn sai mẫu so sánh có thể dẫn đến báo cáo nhầm mức độ liên hệ. Không chỉ ghi “khả năng tăng gấp hai” mà không nêu **xác suất, odds hay chỉ số nào**.

### 7.1. Quan hệ hướng và đơn vị

Một đơn có A+B cung cấp tín hiệu **đồng xuất hiện**, không chứng minh:

- A được mua trước B.
- B là sản phẩm **bổ sung có giá trị** chứ không phải điều kiện bắt buộc của gói.
- Người mua B sẽ không mua nếu thiếu lời đề xuất.
- Khách hàng chưa sở hữu B và được phép tiếp thị.
- Hai sản phẩm có lợi nhuận biên dương khi bán kèm.

Vì vậy D1 chỉ được dùng để **tạo shortlist sản phẩm** và nêu giả thuyết cần nghiên cứu.

## 8. Nguồn gây liên hệ giả hoặc liên hệ không thể hành động

Một DAG đơn giản:

~~~text
        Nhu cầu thực tế / loại khách / mùa vụ (U)
                    /                \
                   v                  v
              Mua sản phẩm A      Mua sản phẩm B

                 A  ←  U  →  B
~~~

Nếu một loại khách thường cần cả A lẫn B, cả hai cùng tăng khi **U** tăng, dù A không “gây ra” B. Một campaign được nhắm vào khách có nhu cầu cao lại tạo đường gây nhiễu khác giữa **được đề xuất** và **mua B**.

Các tình huống cần kiểm tra:

- **Bundle bắt buộc:** nhiều đơn có A+B vì B đã được đóng trong gói, không phải quyết định mua kèm riêng.
- **Khuyến mại chung:** A và B cùng giảm giá theo chiến dịch.
- **Mùa vụ:** một nhóm sản phẩm chỉ được mua cùng vào đợt cao điểm.
- **Khác biệt tệp khách:** doanh nghiệp lớn dùng cả hai, cá nhân dùng một.
- **Giá và tồn kho:** B được phân phối/hiển thị khác nhau giữa khu vực.
- **Thứ tự sự kiện:** B được mua trước A hoặc cả hai trong một lần thanh toán.
- **Tracking:** sai `product_id`, đơn trùng hoặc hoàn trả chưa được loại.
- **Nhiều phép thử:** tìm hàng nghìn cặp sản phẩm sẽ xuất hiện lift cao ngẫu nhiên nếu không kiểm soát.

**Hành động đúng sau D1** là kiểm tra **tính bổ trợ, nhu cầu, eligibility, cỡ mẫu và khả năng can thiệp**, không dùng lift làm hệ số nhân doanh thu.

## 9. Chuyển từ “cặp thường mua” sang danh sách khách đủ điều kiện

Cho một đề xuất B tại thời điểm \(t_0\), nên chốt điều kiện:

1. Khách **đang có A** và có quyền sử dụng B.
2. Khách **chưa sở hữu B** nếu KPI là *first attachment*.
3. B tương thích với gói, tài khoản và khu vực của khách.
4. B có thể được cung cấp ở thời điểm can thiệp; giá/hàng tồn hợp lệ.
5. Khách có quyền tiếp nhận thông tin theo kênh đã định, không nằm trong danh sách không liên hệ.
6. Không có tình huống cần miễn tiếp thị: ticket nhạy cảm đang mở, đã liên hệ quá nhiều lần, khiếu nại hoặc rủi ro an toàn.
7. Các feature phân nhóm đều được tính **trước t0**.
8. Định nghĩa **outcome** (mua B đầu tiên, đơn hợp lệ, không hoàn trả trong cửa sổ chính sách) được khóa từ trước.

**Membership khác reachability:** một khách thuộc tập “có A, chưa có B” không đồng nghĩa được phép gửi email. Cần lưu `eligible_for_product` và `eligible_for_contact` riêng với nhãn hành vi.

### 9.1. Tránh “negative targeting”

Không gửi thêm đề xuất chỉ vì dữ liệu phân nhóm gọi khách là “chưa mua B” nếu:

- Hệ thống fulfillment đã ghi B nhưng warehouse chưa cập nhật.
- Khách đã từ chối hoặc đã hoàn trả B do sản phẩm không phù hợp.
- Khách có hạn mức tài chính hoặc chính sách sản phẩm khiến B không phù hợp.
- Khách đã ở trạng thái **đơn B đang xử lý**, chưa hoàn tất, gây mua trùng.

Đối soát inventory/entitlement và tôn trọng tín hiệu **không muốn tiếp cận** là phần của chất lượng quyết định, không chỉ KPI.

## 10. Tình huống D2: chiến dịch lịch sử trên 4.000 khách đủ điều kiện

D2 **không phải tập 10.000 đơn D1**. Đây là **4.000 khách khác trong một cohort giả định**, tại \(t_0\) đã có A nhưng chưa có B, đều đủ điều kiện sản phẩm. Một đội marketing trước đây chọn khách để gửi đề xuất B **theo mục tiêu nội bộ, không ngẫu nhiên**.

- **Unit:** một `customer_id` duy nhất.
- **t0:** `2026-09-01T00:00:00Z`.
- **Outcome:** khách có **ít nhất một đơn B mới hợp lệ** trong `[t0, t0+30 ngày)`.
- **Contact flag:** quyết định lịch sử tiếp thị đã được cố định ở t0; người được ghi là “liên hệ” được gửi thông điệp theo quy trình, **không chọn dựa trên việc họ đã mua B sau đó**.
- **Hai phân khúc đã biết trước t0:** `Power` và `Standard`, mỗi nhóm 2.000 khách.
- **Khác biệt quan trọng:** marketing chủ động ưu tiên khách Power, nên contact và hành vi mua B **không độc lập trước can thiệp**.

| Phân khúc tại t0 | Liên hệ? | Khách | Khách mua B trong 30 ngày | Tỷ lệ mua B |
| --- | --- | ---: | ---: | ---: |
| **Power** | **Có** | **1.200** | **360** | **30,00%** |
| Power | **Không** | **800** | **200** | **25,00%** |
| **Standard** | **Có** | **300** | **30** | **10,00%** |
| Standard | **Không** | **1.700** | **102** | **6,00%** |
| **Tổng** | — | **4.000** | **692** | **17,30%** |

Đối soát:

\[
1200+800=2000\text{ Power},\quad
300+1700=2000\text{ Standard},
\]

\[
360+200+30+102
=\boxed{692\text{ khách mua B}}.
\]

**Các tỷ lệ quan sát trên không phải hiệu ứng của lời đề xuất**, vì nhóm được liên hệ không được chọn ngẫu nhiên.

## 11. Chênh lệch thô có thể phóng đại cơ hội mua kèm

Gộp tất cả khách có và không được liên hệ:

| Tiếp thị lịch sử | Khách | Mua B | Tỷ lệ |
| --- | ---: | ---: | ---: |
| **Được liên hệ** | **1.500** | **390** | **26,00%** |
| **Không được liên hệ** | **2.500** | **302** | **12,08%** |

Chênh lệch:

\[
\boxed{
\Delta_{\mathrm{crude}}
=\frac{390}{1500}-\frac{302}{2500}
=26{,}00\%-12{,}08\%
=13{,}92\text{ điểm phần trăm}.
}
\]

Câu mô tả hợp lệ:

> “Trong dữ liệu D2, nhóm được liên hệ có tỷ lệ mua B quan sát là 26%, còn nhóm không được liên hệ là 12,08%, chênh 13,92 điểm phần trăm.”

Câu **không hợp lệ** khi chưa có nhận diện nhân quả:

> “Chiến dịch đã làm tỷ lệ mua B tăng 13,92 điểm phần trăm.”

Nếu lấy \(13{,}92\%\times1500\approx208{,}8\) để báo **209 khách mua thêm do chiến dịch**, đó chỉ là **phép nội suy không có cơ sở nhân quả**, không phải 209 khách tăng thêm đã được xác định. Có thể viết phép tính nhằm minh họa lỗi, nhưng **không đưa vào dự báo doanh thu**.

### 11.1. Nguồn sai lệch hiển nhiên: cơ cấu nhóm

Trong 1.500 khách được liên hệ:

\[
1200/1500=\boxed{80\%\text{ là Power}}.
\]

Trong 2.500 khách không được liên hệ:

\[
800/2500=\boxed{32\%\text{ là Power}}.
\]

Power vốn có tỷ lệ mua B cao hơn Standard ở cả hai trạng thái liên hệ. Chênh cơ cấu 80% so với 32% góp phần làm **chênh lệch thô lớn**.

## 12. Kiểm tra theo phân khúc và chuẩn hóa thô

Trong từng nhóm tại t0:

\[
\begin{aligned}
\Delta_{\mathrm{Power,obs}}
&=360/1200-200/800\\
&=30\%-25\%
=\boxed{+5{,}00\text{ pp}},\\
\Delta_{\mathrm{Standard,obs}}
&=30/300-102/1700\\
&=10\%-6\%
=\boxed{+4{,}00\text{ pp}}.
\end{aligned}
\]

Vì **Power và Standard mỗi nhóm 50% trong quần thể 4.000**, chuẩn hóa với cùng trọng số 50/50:

\[
p_{\mathrm{contact,std}}
=0{,}5(30\%)+0{,}5(10\%)
=\boxed{20{,}00\%},
\]

\[
p_{\mathrm{no\ contact,std}}
=0{,}5(25\%)+0{,}5(6\%)
=\boxed{15{,}50\%}.
\]

Chênh lệch sau chuẩn hóa theo **một biến quan sát**:

\[
\boxed{
\Delta_{\mathrm{standardized,obs}}
=20{,}00\%-15{,}50\%
=4{,}50\text{ điểm phần trăm}.
}
\]

**13,92 pp thô** và **4,50 pp chuẩn hóa** là hai đại lượng mô tả khác nhau. Chuẩn hóa cho thấy tác động của **cơ cấu phân khúc quan sát được** lên phép so sánh, nhưng **không chứng minh** rằng 4,50 pp còn lại do lời đề xuất. Trong Power vẫn có thể có khác biệt nhu cầu, ý định mua, mức chi trả hoặc những điều kiện marketing biết mà kho dữ liệu không ghi nhận.

### 12.1. Điều kiện cần để chuẩn hóa dùng cho suy nhân quả

Muốn gắn chuẩn hóa với một ước lượng causal effect, cần ít nhất:

- **Consistency:** mỗi trạng thái “được đề xuất” có ý nghĩa can thiệp đủ rõ.
- **Conditional exchangeability:** sau điều kiện hóa tập biến trước điều trị, việc được liên hệ không còn liên quan đến outcome tiềm năng, một giả định **không thể tự kiểm chứng từ bảng**.
- **Positivity:** trong các nhóm có liên quan, có xác suất nhận và không nhận can thiệp.
- **Temporal order:** thông tin điều kiện đã tồn tại trước quyết định tiếp thị.
- **Không can thiệp chéo đáng kể:** một khách không bị ảnh hưởng mạnh bởi việc người khác được gửi đề xuất, hoặc có thiết kế xử lý.
- **Outcome đáng tin:** không thiếu đơn mua B khác nhau theo kênh, thiết bị hoặc nhóm.

Chỉ có bảng Power/Standard **không đủ** để xác nhận các giả định trên. Vì vậy bài này gọi 4,50 pp là **chênh lệch đã chuẩn hóa theo phân khúc**, không gọi là **ATE**.

## 13. DAG về lựa chọn tiếp thị và ý định mua

~~~text
Power/Standard (S) ──→ Được liên hệ (T)
       │                       │
       └─────────────────→ Mua B (Y)

Nhu cầu chưa đo (U) ──→ T
       │
       └─────────────────→ Y

T ──?──→ Y   (hiệu ứng cần kiểm chứng)
~~~

Nếu người có nhu cầu cao được marketing chọn gửi đề xuất, ta có đường gây nhiễu:

\[
T\leftarrow U\rightarrow Y.
\]

Kiểm soát phân khúc **S** chưa chắc đóng được đường qua **U**. Thậm chí nếu thấy trong mọi nhóm tỷ lệ mua của khách được liên hệ đều cao hơn, **selection bias vẫn có thể tồn tại trong từng nhóm**.

### 13.1. Những sai lệch ngoài confounding

- **Immortal time / timing bias:** nếu chỉ đánh dấu “exposed” khi khách mở thông điệp sau nhiều ngày, nhóm exposed mặc nhiên phải tồn tại/hoạt động đủ lâu để mở; đây không còn so sánh cùng mốc t0.
- **Post-treatment selection:** chỉ phân tích khách đã click đề xuất; click có thể chịu tác động của đề xuất và của nhu cầu.
- **Concurrent campaigns:** nhóm được liên hệ cũng nhận coupon hoặc CS call khác.
- **Outcome measurement bias:** đơn mua B từ kênh offline chỉ được ghi nhận ở một nhóm.
- **Regression to the mean:** khách được nhắm chọn vì hoạt động bất thường có thể tự quay về mức nền.
- **Reverse causality:** khách đã có ý định mua/đã thêm B vào giỏ được hệ thống kích hoạt đề xuất.

Đọc các tỷ lệ theo nhóm có thể phát hiện **cơ cấu không cân**, nhưng không loại bỏ được mọi bias.

## 14. Propensity cao không đồng nghĩa uplift cao

Giả sử ở một thời điểm khác, hai nhóm có hành vi lịch sử như sau:

| Nhóm giả định | Xác suất mua B nếu không được đề xuất | Xác suất nếu được đề xuất | Uplift thật giả định |
| --- | ---: | ---: | ---: |
| **H — có nhu cầu mạnh** | 60% | 62% | **+2 pp** |
| **M — cần hướng dẫn** | 15% | 25% | **+10 pp** |

Đây là **một ví dụ cấu trúc giả định**, không phải kết quả D2 hay thí nghiệm D3. Nhóm H có propensity mua B **cao nhất**, nhưng nhóm M có **lợi ích tăng thêm từ đề xuất lớn hơn** trong kịch bản này.

\[
\mathrm{Propensity}(x)=P(Y=1\mid X=x)
\]

khác với:

\[
\mathrm{Uplift}(x)
=E[Y(1)-Y(0)\mid X=x].
\]

Nếu hệ thống chỉ tối ưu gửi cho khách có propensity cao, có thể tốn chi phí để **nhắc khách vốn sẽ tự mua**, hoặc bỏ qua khách cần lời giải thích để bắt đầu sử dụng B.

### 14.1. Bốn nhóm quyết định thường dùng để nghĩ về uplift

| Nhóm logic | Nếu không đề xuất | Nếu đề xuất | Hướng xử lý |
| --- | --- | --- | --- |
| **Persuadable** | Không mua | Mua | Có khả năng tạo giá trị tăng thêm. |
| **Sure thing** | Mua | Mua | Có thể tránh chi phí liên hệ không cần thiết. |
| **Lost cause** | Không mua | Không mua | Can thiệp có thể không hiệu quả. |
| **Do-not-disturb / negative responder** | Mua | Không mua | Tránh can thiệp gây tác động âm. |

Bốn loại là cách **suy nghĩ về hai kết quả tiềm năng**, không phải nhãn có thể quan sát trực tiếp trên từng khách. Không gắn chắc chắn một customer_id vào loại “persuadable” chỉ từ lịch sử của chính khách đó.

## 15. Xác định cơ hội theo giá trị, không chỉ theo số khách có thể mua

Một cơ hội mua kèm đáng triển khai phải có:

1. **Product fit:** B giải quyết vấn đề bổ sung có thật, tương thích gói hiện tại.
2. **Reachable eligible population:** khách chưa có B, được phép tiếp cận và không bị loại vì policy.
3. **Incremental response:** chênh xác suất mua B **do can thiệp**, không phải xác suất mua tự nhiên.
4. **Contribution margin:** giá trị đóng góp biên của **đơn tăng thêm**, sau chi phí biến đổi phù hợp.
5. **Contact cost:** tiền quảng cáo, incentives, CS và vận hành.
6. **Guardrails:** hoàn tiền, khiếu nại, spam, mất khách, cannibalization, tải vận hành.
7. **Uncertainty:** khoảng bất định, nhóm nhỏ và tính ổn định giữa các thời kỳ.

Một biểu thức đơn giản:

\[
\boxed{
\mathrm{IncrementalNetValue}
\approx N_{\mathrm{treated}}\times
\Delta p_{\mathrm{causal}}\times
m_{\mathrm{incremental}}
-C_{\mathrm{campaign}}.
}
\]

Trong đó **\(\Delta p_{\mathrm{causal}}\)** phải đến từ thiết kế phù hợp hoặc giả định được biện minh rõ. **Không thay** \(\Delta p_{\mathrm{causal}}\) bằng 13,92 pp thô của D2 hay lift 1,43 của D1.

### 15.1. Có thể chưa hành động

Không gửi đề xuất có thể là lựa chọn tốt khi:

- Khách đã được chăm sóc hoặc vừa từ chối B.
- Chưa có bằng chứng B phù hợp nhu cầu.
- Một cách bán gộp bắt buộc có nguy cơ giảm sự tin tưởng.
- Xác suất mua tự nhiên cao nhưng uplift không rõ.
- Chi phí tiếp cận lớn hoặc rủi ro hoàn tiền/churn cao.
- Thí nghiệm hiện tại chưa đủ kỳ theo dõi hoặc sự kiện mua bị thiếu.

Mục tiêu phân tích không phải tối đa hóa **số thông điệp gửi**, mà là tăng **giá trị thực** một cách phù hợp.

## 16. Python: tái tạo giỏ hàng D1 và kiểm tra phép đếm

Các ví dụ Python dưới đây sử dụng **pandas/NumPy**; chúng tạo dữ liệu giả định ngay trong bộ nhớ. Những khối mã được thiết kế để chạy **theo thứ tự trong cùng một notebook**, nhưng bài không yêu cầu thực thi mã trong quá trình soạn nội dung.

### 16.1. Tạo đúng 10.000 order và bảng 2×2

~~~python
import numpy as np
import pandas as pd

basket_patterns = [
    # has_a, has_b, số đơn
    (True,  True,  1600),
    (True,  False, 2400),
    (False, True,  1200),
    (False, False, 4800),
]

orders = []
counter = 0
for has_a, has_b, n_orders in basket_patterns:
    for _ in range(n_orders):
        counter += 1
        orders.append({
            "order_id": f"ord_{counter:05d}",
            "has_a": has_a,
            "has_b": has_b,
        })

basket = pd.DataFrame(orders)
assert len(basket) == 10000
assert basket["order_id"].is_unique
assert int(basket["has_a"].sum()) == 4000
assert int(basket["has_b"].sum()) == 2800
assert int((basket["has_a"] & basket["has_b"]).sum()) == 1600

cross_tab = pd.crosstab(
    basket["has_a"], basket["has_b"]
)
assert int(cross_tab.loc[True, True]) == 1600
assert int(cross_tab.loc[True, False]) == 2400
assert int(cross_tab.loc[False, True]) == 1200
assert int(cross_tab.loc[False, False]) == 4800
print(cross_tab)
~~~

Fixture này sinh **mỗi order một dòng đã nhị phân hóa sản phẩm**. Dữ liệu thực thường có **nhiều dòng/order**; trước khi tính confidence hoặc support, phải tạo `has_a`, `has_b` ở **grain order_id**, không dùng `COUNT(*)` của order lines làm số đơn.

### 16.2. Tính association metrics từ order-grain

~~~python
n_orders = len(basket)
has_a = basket["has_a"]
has_b = basket["has_b"]

p_a = has_a.mean()
p_b = has_b.mean()
p_both = (has_a & has_b).mean()
p_b_given_a = has_b.loc[has_a].mean()
p_b_given_not_a = has_b.loc[~has_a].mean()

support = p_both
confidence = p_b_given_a
lift = confidence / p_b
risk_ratio = p_b_given_a / p_b_given_not_a

a = int((has_a & has_b).sum())
b = int((has_a & ~has_b).sum())
c = int((~has_a & has_b).sum())
d = int((~has_a & ~has_b).sum())
odds_ratio = (a * d) / (b * c)

assert np.isclose(p_a, 0.40)
assert np.isclose(p_b, 0.28)
assert np.isclose(support, 0.16)
assert np.isclose(confidence, 0.40)
assert np.isclose(lift, 10 / 7)
assert np.isclose(risk_ratio, 2.0)
assert np.isclose(odds_ratio, 8 / 3)
print({
    "support": support,
    "confidence_A_to_B": confidence,
    "lift": lift,
    "risk_ratio_A_vs_not_A": risk_ratio,
    "odds_ratio": odds_ratio,
})
~~~

**Cần giữ riêng tên chỉ số.** Dù lift và RR đều có thể lớn hơn một, chúng dùng **mẫu chuẩn khác nhau**. Một báo cáo chỉ hiển thị “x1,43” mà không nói đó là lift có thể bị hiểu nhầm là **doanh số tăng 43%**.

## 17. SQL: tính giỏ hàng theo đúng grain và lọc trạng thái

Một bộ dữ liệu thường có `order_lines` nhiều dòng/order và `orders` chứa trạng thái. Khung SQL gần cú pháp PostgreSQL:

~~~sql
-- Khung truy vấn minh họa, thay tên bảng/cột theo data contract.
WITH valid_orders AS (
    SELECT order_id
    FROM orders
    WHERE placed_at >= TIMESTAMPTZ '2026-06-01 00:00:00+00'
      AND placed_at <  TIMESTAMPTZ '2026-07-01 00:00:00+00'
      AND status = 'completed'
      AND is_test_order = FALSE
),
order_flags AS (
    SELECT
        o.order_id,
        MAX(CASE WHEN l.product_id = 'A' THEN 1 ELSE 0 END) AS has_a,
        MAX(CASE WHEN l.product_id = 'B' THEN 1 ELSE 0 END) AS has_b
    FROM valid_orders o
    LEFT JOIN order_lines l
      ON o.order_id = l.order_id
     AND l.line_status = 'fulfilled'
    GROUP BY o.order_id
)
SELECT
    COUNT(*) AS all_orders,
    SUM(has_a) AS orders_with_a,
    SUM(has_b) AS orders_with_b,
    SUM(has_a * has_b) AS orders_with_both
FROM order_flags;
~~~

**Không** tự coi `SUM(has_a*has_b)` là số khách mua kèm: đó là **số đơn có cả hai**. Cần xác minh đơn được trả lại toàn bộ, split order, trạng thái hoàn thành, chuyển tiền và quyền gộp dữ liệu theo sản phẩm.

### 17.1. Phép đối chiếu chất lượng

- `COUNT(*)` của `order_flags` phải bằng số `order_id` hợp lệ.
- `orders_with_both ≤ min(orders_with_a, orders_with_b)`.
- Không dùng order lines nhân bản sau JOIN nhiều bảng campaign.
- Kiểm tra mapping SKU → product family nhất quán qua thời gian.
- Giá bundle, discount và refund cần tính riêng khi chuyển sang **đóng góp tài chính**.

## 18. SQL: dựng cohort đủ điều kiện tại t0 cho D2

Ví dụ pseudocode gần PostgreSQL để làm rõ **thời gian và mẫu số**. Các bảng `customer_entitlement_asof`, `customer_marketing_decisions`, `valid_product_orders` được giả định đã có **khóa, lịch sử as-of và QA** phù hợp:

~~~sql
-- D2: một hàng / customer đủ điều kiện tại t0.
WITH params AS (
    SELECT TIMESTAMPTZ '2026-09-01 00:00:00+00' AS t0
),
eligible AS (
    SELECT
        e.customer_id,
        e.segment_at_t0
    FROM customer_entitlement_asof e
    CROSS JOIN params p
    WHERE e.as_of_at = p.t0
      AND e.has_a = TRUE
      AND e.has_b = FALSE
      AND e.can_use_b = TRUE
      AND e.is_test_customer = FALSE
),
marketing_decision AS (
    SELECT customer_id, was_selected_for_contact
    FROM customer_marketing_decisions
    CROSS JOIN params p
    WHERE decision_at = p.t0
),
first_b_order AS (
    SELECT
        o.customer_id,
        MIN(o.placed_at) AS first_b_at
    FROM valid_product_orders o
    CROSS JOIN params p
    WHERE o.product_id = 'B'
      AND o.placed_at >= p.t0
      AND o.placed_at < p.t0 + INTERVAL '30 days'
      AND o.is_valid_order = TRUE
    GROUP BY o.customer_id
),
customer_outcomes AS (
    SELECT
        e.customer_id,
        e.segment_at_t0,
        COALESCE(m.was_selected_for_contact, FALSE) AS contacted,
        CASE WHEN b.first_b_at IS NOT NULL
             THEN 1 ELSE 0 END AS purchased_b_30d
    FROM eligible e
    LEFT JOIN marketing_decision m USING (customer_id)
    LEFT JOIN first_b_order b USING (customer_id)
)
SELECT
    segment_at_t0,
    contacted,
    COUNT(*) AS eligible_customers,
    SUM(purchased_b_30d) AS b_buyers_30d
FROM customer_outcomes
GROUP BY segment_at_t0, contacted
ORDER BY segment_at_t0, contacted;
~~~

**Cảnh báo triển khai:** trong dữ liệu thật, việc thiếu dòng `marketing_decision` chưa chắc nghĩa là **đã quyết định không liên hệ**; có thể hệ thống ghi nhận lỗi. Chỉ dùng `COALESCE(FALSE)` nếu data contract xác nhận thiếu dòng chính là quyết định đối chứng. Nếu không, cần một trạng thái **unknown** và điều tra trước khi tính tỷ lệ.

Nếu khách được gửi đề xuất vào nhiều thời điểm trong 30 ngày, cần xác định rõ **quyết định đầu tiên tại t0** và lịch tiếp xúc; không gắn ngược contact vì đơn B xuất hiện sau đó.

## 19. Python: tái tạo D2 và quan sát chênh lệch thô

### 19.1. Bảng theo phân khúc với mẫu số rõ ràng

~~~python
observed = pd.DataFrame([
    # segment, contacted, customers, bought_B
    ("Power",    True,  1200, 360),
    ("Power",    False,  800, 200),
    ("Standard", True,   300,  30),
    ("Standard", False, 1700, 102),
], columns=["segment", "contacted", "customers", "buyers_b"])

observed["purchase_rate"] = (
    observed["buyers_b"] / observed["customers"]
)

assert observed["customers"].sum() == 4000
assert observed["buyers_b"].sum() == 692
assert (
    observed.groupby("segment")["customers"].sum()
      .to_dict() == {"Power": 2000, "Standard": 2000}
)

by_contact = observed.groupby("contacted")[
    ["customers", "buyers_b"]
].sum()
by_contact["rate"] = (
    by_contact["buyers_b"] / by_contact["customers"]
)
assert by_contact.loc[True, "customers"] == 1500
assert by_contact.loc[True, "buyers_b"] == 390
assert by_contact.loc[False, "customers"] == 2500
assert by_contact.loc[False, "buyers_b"] == 302

raw_gap = by_contact.loc[True, "rate"] - by_contact.loc[False, "rate"]
assert np.isclose(raw_gap, 0.1392)
print("Observed raw difference, pp:", 100 * raw_gap)
~~~

Kết quả `13.92` là **điểm phần trăm chênh lệch quan sát**, **không phải “campaign uplift”**. Chỉ thay tên biến `raw_gap` thành `treatment_effect` sẽ không tạo ra tính nhân quả.

### 19.2. Chuẩn hóa theo trọng số phân khúc của toàn cohort

~~~python
segment_weights = (
    observed.groupby("segment")["customers"].sum()
    / observed["customers"].sum()
)
assert np.isclose(segment_weights["Power"], 0.5)
assert np.isclose(segment_weights["Standard"], 0.5)

rates_by_segment = observed.pivot(
    index="segment",
    columns="contacted",
    values="purchase_rate",
)

std_contact = float(
    (segment_weights * rates_by_segment[True]).sum()
)
std_no_contact = float(
    (segment_weights * rates_by_segment[False]).sum()
)
std_gap = std_contact - std_no_contact

assert np.isclose(std_contact, 0.20)
assert np.isclose(std_no_contact, 0.155)
assert np.isclose(std_gap, 0.045)
assert np.isclose(
    rates_by_segment.loc["Power", True]
    - rates_by_segment.loc["Power", False],
    0.05,
)
assert np.isclose(
    rates_by_segment.loc["Standard", True]
    - rates_by_segment.loc["Standard", False],
    0.04,
)
print({
    "observed_crude_pp": 100 * raw_gap,
    "observed_standardized_pp": 100 * std_gap,
})
~~~

**Diễn giải:** chuẩn hóa cho thấy một nguồn biến động do **cơ cấu Power/Standard**, chứ không xóa được các yếu tố gây nhiễu **trong từng nhóm**. Ngay cả khi thuật toán matching/propensity score/IPW được dùng, suy luận nhân quả vẫn cần giả định về **các yếu tố đủ được quan sát và positivity**, không tự có được từ mô hình.

## 20. Từ tín hiệu tới quyết định ưu tiên: một bảng hợp đồng hành động

| Ứng viên | Căn cứ ban đầu | Giả thuyết cần kiểm chứng | Việc làm trước pilot | KPI chính | Guardrail |
| --- | --- | --- | --- | --- | --- |
| Đề xuất **B khi khách có A** | D1: confidence 40%, lift ≈1,43 | B có bổ trợ nhu cầu A và gợi ý đúng lúc tạo thêm đơn B | Kiểm tra tương thích, tồn kho, product fit, eligibility | **Khách mua B hợp lệ trong 30 ngày / khách được gán** | Refund, complaint, doanh thu biên, spam |
| Đề xuất **B cho Power** | D2: Power mua B thường xuyên hơn Standard | Một phần Power được lợi từ giải thích giá trị B | Kiểm tra ai đã định mua, trial, lịch sử contact | ITT mua B mới và đóng góp ròng theo Power | Frequency cap, ticket, opt-out |
| Hướng dẫn **B cho Standard** | D2: Standard có mức mua nền thấp hơn | Thiếu kiến thức về B có thể hạn chế trải nghiệm | Nghiên cứu định tính, eligibility, sample size | ITT mua B mới và sử dụng B có ý nghĩa | Khách không có nhu cầu, chi phí hỗ trợ |
| **Không gửi** cho một số khách | Chưa rõ fit/đã từ chối/đã có B | Tiếp thị có thể gây hại | Rà soát entitlement/consent/complaint | Guardrail và hiệu quả của chính sách miễn contact | Không bỏ sót nhu cầu tự nguyện |

**Đừng đặt “Power có xác suất mua B cao” đồng nghĩa “Power đáng nhận nhiều tin nhất”.** Cần kiểm tra **incremental benefit**, chi phí, khả năng tiếp cận, trải nghiệm và rủi ro áp lực bán hàng.

### 20.1. Xếp hạng ứng viên khi ngân sách giới hạn

Một cách ưu tiên đúng là ước lượng:

\[
\mathrm{Score}(g)
=N_{\mathrm{reachable},g}
\times \Delta p_g
\times m_g-C_g,
\]

kèm **độ bất định**, rủi ro và khả năng triển khai. Nếu \(\Delta p_g\) chưa được nhận diện, hãy gọi đây là **điểm giả định/sensitivity**, không biến các giá trị từ D1/D2 thành một con số ROI chắc chắn.

## 21. Tình huống D3: thử nghiệm ngẫu nhiên riêng trên 2.400 khách

Để kiểm tra xem một đề xuất B có tạo thêm mua B hay không, thiết kế **một pilot giả định độc lập với D2**:

- **Cohort:** 2.400 khách đang có A, chưa có B, đủ điều kiện sản phẩm và chính sách tại thời điểm phân bổ.
- **Đơn vị phân bổ:** `customer_id` (hoặc cấp account nếu nhiều user trong một account có thể ảnh hưởng lẫn nhau).
- **Treatment:** hiển thị một đề xuất B rõ giá trị, không gây ép buộc.
- **Control:** không hiển thị đề xuất B mới; trải nghiệm hiện tại tiếp tục như thường.
- **Randomization:** **1.200 treatment / 1.200 control** trước khi outcome phát sinh.
- **Outcome chính:** có **ít nhất một đơn B hợp lệ trong 30 ngày kể từ phân bổ**, theo toàn bộ tập được phân bổ (*intention-to-treat*).
- **Cả hai nhánh** được quan sát đầy đủ 30 ngày và giả định event/backfill đã chốt.

| Nhánh D3 | Khách được gán | Khách mua B hợp lệ trong 30 ngày | Tỷ lệ |
| --- | ---: | ---: | ---: |
| **Treatment** | **1.200** | **300** | **25,00%** |
| **Control** | **1.200** | **240** | **20,00%** |
| **Chênh treatment − control** | — | — | **+5,00 điểm phần trăm** |

**Chú ý phân biệt:** D3 có **2.400 khách của pilot riêng**, không phải 2.400 khách nào trong bảng D1 hay 2.400 khách nằm trong D2. Không cộng 300/240 vào 692 người mua B của D2.

### 21.1. Tác động trung bình theo phân bổ trong tình huống ngẫu nhiên

\[
\widehat{\Delta}_{\mathrm{ITT}}
=\frac{300}{1200}-\frac{240}{1200}
=25\%-20\%
=\boxed{+5{,}00\text{ điểm phần trăm}}.
\]

Uplift tương đối:

\[
\frac{25\%-20\%}{20\%}
=\boxed{+25{,}00\%}.
\]

**+5 pp** và **+25% tương đối** cùng mô tả một chênh lệch; không được cộng chúng hay gọi +25 pp.

Nếu phân bổ ngẫu nhiên hợp lệ, không có can thiệp chéo đáng kể, outcome đo chính xác và phân tích đúng theo thiết kế, chênh lệch là **ước lượng hiệu ứng của việc được gán đề xuất** trên quần thể D3, **không phải hiệu ứng của việc thật sự nhìn/click**.

## 22. Khoảng bất định của D3 và kết luận có giới hạn

Với xấp xỉ hai tỷ lệ Bernoulli độc lập:

\[
SE(\widehat{\Delta})
\approx\sqrt{
\frac{0{,}25(1-0{,}25)}{1200}
+
\frac{0{,}20(1-0{,}20)}{1200}
}
\approx0{,}01702.
\]

Khoảng Wald 95% minh họa:

\[
\begin{aligned}
0{,}05\pm1{,}96(0{,}01702)
&\approx[0{,}01665;\ 0{,}08335]\\
&=\boxed{[+1{,}66;\ +8{,}34]\text{ điểm phần trăm}}.
\end{aligned}
\]

Khoảng không chứa 0 trong **tình huống giả định**, nhưng:

- Không biến phép minh họa thành một kết quả thí nghiệm thực tế đã chạy.
- Xấp xỉ trên không xử lý sẵn **clustering, can thiệp chéo, multiple comparisons, đo outcome sai hoặc attrition**.
- Không chứng minh mọi phân khúc đều có tác động +5 pp.
- Không kết luận rằng **doanh thu ròng hoặc trải nghiệm** đã tăng đủ tốt để mở rộng.

### 22.1. KPI chính phải đi cùng outcome thực chất

Một pilot có thể làm **số click đề xuất** tăng mạnh nhưng **không tăng đơn B hợp lệ**. Một pilot khác tăng đơn B nhưng cũng tăng hoàn tiền hoặc làm giảm mua sản phẩm khác. Vì thế cần đồng thời:

1. **Primary:** khách mua B hợp lệ trong 30 ngày trên mọi khách được gán.
2. **Secondary:** đơn B, sử dụng B sau mua, time-to-purchase, giá trị gói.
3. **Guardrail:** refund/cancel, spam complaint, opt-out, support ticket, latency, tỷ lệ khách bị nhắm sai.
4. **Economic outcome:** đóng góp biên ròng tính cả chi phí, khuyến mại và cannibalization.

## 23. Giá trị kinh tế của D3: dùng **mua tăng thêm**, không dùng mọi đơn

Giả định **chỉ để luyện tính** trong D3:

- Mỗi **khách mua B tăng thêm** tương ứng một đơn B được chấp nhận, có **đóng góp biên 200.000 VND/đơn** sau các chi phí biến đổi liên quan tới cung cấp B, **chưa** trừ chi phí gửi đề xuất.
- Chi phí gửi/hiển thị và vận hành của can thiệp là **5.000 VND cho mỗi khách được gán treatment**, kể cả khách không mua.
- Không có cannibalization, khách mua nhiều đơn B, phản ứng tiêu cực hoặc hiệu ứng dài hạn khác trong phép tính này. Đây là **giả định mạnh cần kiểm tra thực tế**.

Trong 1.200 khách được gán treatment, nếu tỷ lệ control 20% đại diện counterfactual dưới thiết kế đúng, số khách mua B tăng thêm ước lượng:

\[
1200(25\%-20\%)
=\boxed{60\text{ khách}}.
\]

Đóng góp biên trước chi phí đề xuất:

\[
60\times200000
=\boxed{12.000.000\text{ VND}}.
\]

Chi phí can thiệp:

\[
1200\times5000
=\boxed{6.000.000\text{ VND}}.
\]

Giá trị ròng tăng thêm ước lượng:

\[
\boxed{
12.000.000-6.000.000
=6.000.000\text{ VND}.
}
\]

**Không tính** \(300\times200.000\) là đóng góp **do can thiệp**, vì phần lớn khách treatment **có thể vẫn mua B khi không nhận đề xuất**.

### 23.1. Ngưỡng hòa vốn

Uplift tối thiểu để bù chi phí can thiệp trên mỗi khách:

\[
\Delta p_{\mathrm{break-even}}
=\frac{5000}{200000}
=\boxed{2{,}50\text{ điểm phần trăm}}.
\]

Ước lượng điểm của D3 là +5 pp, cao hơn ngưỡng này. **Nhưng cận dưới khoảng bất định +1,66 pp thấp hơn +2,50 pp**; do đó **chưa thể khẳng định giá trị ròng dương với cùng mức tin cậy xấp xỉ 95%** theo phép tính đơn giản. Quyết định rollout cần cân nhắc rủi ro, giá trị dài hạn, quy mô và guardrail.

### 23.2. Tính nhạy cảm trước hoàn trả và thay đổi margin

Nếu margin sau hoàn trả thực tế chỉ còn **100.000 VND/đơn tăng thêm** thay vì 200.000, ngưỡng hòa vốn tăng lên:

\[
5000/100000=\boxed{5{,}00\text{ điểm phần trăm}}.
\]

Khi đó uplift điểm +5 pp **chỉ vừa hòa vốn trong mô hình đơn giản**, chưa kể chi phí khác. Điều này cho thấy một đề xuất có thể tăng conversion nhưng **không tạo giá trị ròng đáng kể**.

## 24. Python: tính D3 và kiểm tra ngưỡng kinh tế

~~~python
pilot = pd.DataFrame({
    "arm": ["treatment", "control"],
    "assigned": [1200, 1200],
    "buyers_b": [300, 240],
})
pilot["rate"] = pilot["buyers_b"] / pilot["assigned"]

p_t = float(pilot.loc[pilot["arm"] == "treatment", "rate"].iloc[0])
p_c = float(pilot.loc[pilot["arm"] == "control", "rate"].iloc[0])
n_t = 1200
n_c = 1200

diff = p_t - p_c
relative_uplift = diff / p_c
se = np.sqrt(
    p_t * (1 - p_t) / n_t
    + p_c * (1 - p_c) / n_c
)
ci = (diff - 1.96 * se, diff + 1.96 * se)

margin_vnd = 200_000
cost_per_treated_vnd = 5_000
incremental_buyers_est = n_t * diff
incremental_margin_est = incremental_buyers_est * margin_vnd
total_contact_cost = n_t * cost_per_treated_vnd
incremental_net_est = incremental_margin_est - total_contact_cost
break_even_diff = cost_per_treated_vnd / margin_vnd

assert np.isclose(p_t, 0.25)
assert np.isclose(p_c, 0.20)
assert np.isclose(diff, 0.05)
assert np.isclose(relative_uplift, 0.25)
assert np.isclose(se, 0.017017, atol=0.0001)
assert np.isclose(ci[0], 0.01665, atol=0.0001)
assert np.isclose(ci[1], 0.08335, atol=0.0001)
assert np.isclose(incremental_buyers_est, 60)
assert np.isclose(incremental_net_est, 6_000_000)
assert np.isclose(break_even_diff, 0.025)
assert ci[0] < break_even_diff < diff

print({
    "ITT_difference_pp": 100 * diff,
    "relative_uplift_pct": 100 * relative_uplift,
    "approx_95ci_pp": (100 * ci[0], 100 * ci[1]),
    "estimated_incremental_buyers": incremental_buyers_est,
    "estimated_net_contribution_vnd": incremental_net_est,
    "break_even_uplift_pp": 100 * break_even_diff,
})
~~~

**Cần nhớ:** code tính đúng số học **không xác nhận** A/B có ngẫu nhiên hóa hợp lệ hoặc khoảng tin cậy phù hợp với thiết kế production. Các giả định về margin, refund, vận hành và tác động dài hạn cần có người phụ trách tài chính/vận hành xác nhận trước khi đưa vào quyết định.

## 25. Thiết kế A/B đáng tin cho cơ hội mua kèm

Một kế hoạch đánh giá nên chốt **trước khi xem outcome**:

| Thành phần | Quy định đề xuất |
| --- | --- |
| **Population** | Khách có A, chưa B, đủ product fit tại t0, phân biệt account và user. |
| **Randomization unit** | Customer/account ổn định; cân nhắc cluster nếu thành viên cùng tổ chức tác động lẫn nhau. |
| **Treatment** | Một đề xuất B đúng ngữ cảnh, giá/điều kiện minh bạch. |
| **Control** | Chính sách/UX hiện tại, không nhận đề xuất B thử nghiệm. |
| **Primary** | Có **first valid B purchase** trong 30 ngày trên **mọi người được gán đủ điều kiện**. |
| **Secondary** | Purchase frequency, sử dụng B sau mua, time-to-value và khách mua sản phẩm khác. |
| **Guardrail** | Refund, complaint, spam, opt-out, cancel, latency, contact burden, rủi ro tư vấn sai. |
| **Maturity** | Đủ 30 ngày quan sát từ gán cho mọi khách, cộng SLA event/backfill. |
| **QA** | Sample ratio mismatch, trùng assignment, exposure contamination, đối soát thanh toán. |
| **Analysis** | ITT theo phân bổ ban đầu, risk difference/CI, báo heterogeneity như phân tích định trước hoặc exploratory. |

### 25.1. Giữ nhãn phân khúc ở thời điểm gán

Nếu treatment làm khách **chuyển từ Standard thành Power** trong 30 ngày, việc lọc phân khúc **ở cuối thí nghiệm** rồi so hiệu quả sẽ điều kiện hóa trên biến có thể chịu tác động của treatment. Cần lưu `segment_at_assignment`, phân tích **trong nhóm baseline định trước** nếu quan tâm dị biệt hiệu ứng.

### 25.2. SRM và tính toàn vẹn phân bổ

Trước khi tin kết quả:

- Kiểm tra số lượng phân bổ so tỷ lệ dự kiến và **sample ratio mismatch (SRM)**.
- Không để một khách vào cả treatment và control do đổi thiết bị hoặc account merge.
- Không lọc treatment chỉ còn những người đã **xem hoặc click** đề xuất để tính primary ITT.
- Kiểm tra tính tương thích và consent theo chính sách, nhưng **đừng thay đổi định nghĩa eligibility sau khi biết kết quả**.
- Theo dõi deliverability/contamination để hiểu tại sao ITT khác kỳ vọng, không dùng chúng làm điều kiện lọc hậu điều trị khi báo primary.

### 25.3. Phân khúc nào nên ưu tiên để thử?

Có thể chọn một **tập eligible cụ thể trước gán**, rồi randomize trong tập đó. Nếu muốn so uplift Power với Standard:

1. Định nghĩa Power/Standard bằng dữ liệu **trước gán**.
2. Randomize trong mỗi nhóm hoặc bảo đảm phân bổ đủ cân bằng.
3. Ước lượng ITT ở từng nhóm kèm cỡ mẫu và khoảng bất định.
4. Kiểm định tương tác/khác biệt hiệu ứng theo kế hoạch, không chỉ nói “nhóm này p<0,05, nhóm kia p>0,05 nên hiệu ứng khác”.
5. Điều chỉnh số phép kiểm tra nếu thử nhiều sản phẩm, nhóm và thông điệp.

Không lấy **lịch sử liên hệ không ngẫu nhiên D2** thay thế thí nghiệm.

## 26. Khi không thể A/B: phương án thay thế và giả định

Trong một số sản phẩm, không thể giữ đối chứng vì yêu cầu pháp lý, an toàn hoặc thực tế triển khai. Có thể cân nhắc:

- **Khuyến khích ngẫu nhiên (*randomized encouragement*):** thay đổi xác suất hiển thị/gửi lời đề xuất, nhưng muốn suy hiệu ứng trên người thực sự nhìn cần thêm giả định; ITT của khuyến khích thường rõ hơn.
- **Difference-in-differences:** so biến động trước/sau với nhóm so sánh khi có cơ sở cho giả định **xu hướng song song** và không có can thiệp trùng.
- **Regression discontinuity:** nếu có ngưỡng eligibility cố định đủ sắc nét và không bị thao túng; tác động thường chỉ cục bộ gần ngưỡng.
- **Matching/propensity weighting:** điều chỉnh khác biệt **quan sát được**, không giải quyết yếu tố gây nhiễu chưa đo.
- **Interrupted time series:** theo dõi chuỗi đủ dài và mô hình hóa mùa vụ/biến động đồng thời, không tự coi cú gãy là tác động can thiệp.
- **Negative controls/sensitivity analyses:** phát hiện một số nguồn bias, không “chứng minh mọi confounder đã hết”.

Phương án nào cũng cần trình bày **estimand**, tập khách, thời điểm, giả định và giới hạn. Nếu không có thiết kế đủ tin cậy, kết luận trung thực là **cơ hội đáng thử nhưng chưa định lượng được uplift**.

## 27. Quản lý nhiều cặp sản phẩm và nhiều phép thử

Nếu có 1.000 sản phẩm, số cặp có thứ tự tiềm năng là:

\[
1000\times999=\boxed{999000}.
\]

Ngay cả khi chọn ngưỡng lift cao, sẽ có những cặp trông hấp dẫn do **số mẫu nhỏ, sản phẩm hiếm hoặc nhiều phép so sánh**. Nên:

1. **Đặt support/count tối thiểu** trước khi xếp hạng.
2. Dùng khoảng bất định cho confidence/lift khi phù hợp.
3. Xác định **tập sản phẩm bổ trợ về nghiệp vụ** trước khi xét tất cả cặp.
4. Chia dữ liệu **theo thời gian**: dùng giai đoạn trước để tạo ứng viên, giai đoạn sau để xác nhận tín hiệu mô tả.
5. Kiểm tra độ ổn định theo vùng, ngành, gói và mùa vụ.
6. Áp dụng nguyên tắc điều chỉnh **multiple testing / false discovery** khi nghiên cứu nhiều giả thuyết.
7. Chỉ thử nghiệm **một số ứng viên khả thi** theo mục tiêu và năng lực vận hành.

### 27.1. Không “chọn winner” bằng cùng dữ liệu rồi báo chắc chắn

Nếu dùng cùng bộ 10.000 đơn để tìm cặp lift cao nhất, rồi dùng chính nó để khẳng định đây là cặp “đáng tin nhất”, có **selection bias do tìm kiếm nhiều giả thuyết**. Một phân tích out-of-time giúp kiểm tra **ổn định tín hiệu**, nhưng vẫn không làm nó thành hiệu ứng nhân quả.

## 28. Dashboard nên tách tín hiệu cơ hội và kết quả tăng thêm

Một báo cáo hữu ích có thể gồm ba lớp:

### 28.1. Candidate discovery

- Cặp A/B, support, confidence A→B, lift, số đơn của cặp.
- Loại bundle bắt buộc, sản phẩm không tương thích, cặp có n nhỏ.
- Dữ liệu theo kỳ, nguồn đơn, hoàn trả và thay đổi danh mục sản phẩm.

### 28.2. Reachability và baseline

- Số khách **có A, chưa B, đủ product fit tại t0**.
- Tỷ lệ contact được phép, giới hạn tần suất và nguồn khách.
- Baseline mua B theo phân khúc, đồng thời nêu rõ **có/không có selection**.
- Thời gian từ A tới B, nhưng chỉ trên khách có trình tự hợp lệ, có chú thích censoring.

### 28.3. Incremental experiment results

- Tỷ lệ B purchase theo **treatment/control trên mẫu được gán**, chênh pp, CI.
- Đơn B tăng thêm, **incremental contribution** và chi phí thực.
- Refund, complaints, opt-out, tỷ lệ mua sản phẩm khác và trải nghiệm.
- Thời điểm cohort đã trưởng thành, tỷ lệ missing và trạng thái QA.

**Không trình bày lift giỏ hàng bên cạnh risk difference A/B như thể cùng một estimand**. Nên gắn nhãn **“association-only”** hoặc **“causal evaluation”** rõ ràng.

## 29. Chất lượng dữ liệu và quyền riêng tư

| Kiểm tra | Vì sao quan trọng | Hậu quả nếu bỏ qua |
| --- | --- | --- |
| **Order grain** | Một `order_id` có nhiều line/SKU. | Đếm dư support/confidence. |
| **Customer grain** | Một khách có nhiều order/user/device. | Đếm nhiều khách mua B. |
| **Product taxonomy** | Mã SKU thay đổi, bundle chứa B. | Liên hệ giả hoặc nhầm sản phẩm. |
| **Order status** | Hủy, đổi, refund, pending. | Doanh số và outcome ảo. |
| **As-of entitlement** | Khách có A, chưa B tại t0. | Nhắm người đã mua B. |
| **Time boundary** | Cửa sổ nửa mở, UTC, deal được tạo trước t0. | Leakage/reverse causality. |
| **Contact log** | Decision, assignment, delivery, click là các bước khác nhau. | Selection/immortal time bias. |
| **External channels** | Đơn offline hoặc reseller có đủ không? | Sai tỷ lệ mua theo nhóm. |
| **Randomization** | Không trùng gán, SRM, không can thiệp chéo. | Causal inference suy yếu. |
| **Watermark** | Đủ dữ liệu 30 ngày và backfill. | Người chưa đủ thời gian bị coi không mua. |
| **Privacy/consent** | Không dùng PII trái phép, có opt-out. | Rủi ro khách hàng và tuân thủ. |
| **Small cells** | Một phân khúc chỉ vài khách. | Tỷ lệ dao động, suy ra danh tính. |
| **Business value** | Margin, refund, cannibalization, cost. | Conversion tăng nhưng lợi ích ròng âm. |

### 29.1. Đừng tự động hóa đề xuất không có giám sát

Một hệ thống mua kèm có thể tạo trải nghiệm không phù hợp nếu hiển thị B liên tục cho người đã từ chối, đang khó khăn về ngân sách hoặc cần hỗ trợ lỗi. Nên có **frequency cap, loại trừ theo chính sách, kiểm toán nội dung đề xuất và đường phản hồi của khách**. Mục tiêu là tăng giá trị thực cho khách, không ép mua.

## 30. Những sai lầm thường gặp

1. **Thấy lift >1 rồi gọi là hiệu quả chiến dịch**, dù chỉ là liên hệ giỏ hàng.
2. **Nhầm lift 1,43 thành RR 2,00** hoặc gọi odds ratio là risk ratio.
3. **Đếm order lines thay vì order** trong support/confidence.
4. **Gộp nhiều đơn cùng khách để tính xác suất khách**, nhưng không dedup customer ID.
5. **Nhầm A+B cùng đơn thành B được mua sau A**.
6. **Bỏ bundle, khuyến mại và sản phẩm bắt buộc đi kèm**, tạo cơ hội giả.
7. **Nhắm khách đã sở hữu B**, vì chỉ nhìn A/B co-occurrence.
8. **Gọi contact group có 26% mua và uncontacted 12,08% là +13,92 pp do chiến dịch**.
9. **Bỏ qua 80% Power ở contact và 32% Power ở uncontact**, tạo so sánh khác cơ cấu.
10. **Chuẩn hóa theo Power/Standard rồi gọi 4,50 pp là causal effect**, dù U chưa quan sát.
11. **Lấy kết quả contact opened/clicked làm điều kiện phân tích chính**, gây post-treatment selection.
12. **Dùng đơn phát sinh trước t0 hoặc dữ liệu sau t0 để quyết định eligibility**, gây leakage.
13. **Xếp hạng theo purchase propensity và mặc định uplift cũng cao**, không xét sure things.
14. **Lấy số khách treatment mua B làm toàn bộ khách tăng thêm**, bỏ counterfactual control.
15. **Báo +5 pp bằng +5% tương đối**, dù D3 có +25% tương đối.
16. **Dùng uplift điểm và bỏ qua khoảng bất định**, đặc biệt khi cận dưới gần hoặc dưới ngưỡng hòa vốn.
17. **Bỏ refund, chi phí liên hệ và giá trị biên**, dẫn đến conversion tốt nhưng đóng góp ròng thấp.
18. **Quên sample ratio mismatch, contamination hoặc cross-device IDs** trong thử nghiệm.
19. **Thử nhiều cặp, nhiều phân khúc rồi chỉ báo winner đẹp nhất**, không kiểm soát multiple testing.
20. **Lấy hiệu quả của một cohort thí nghiệm áp cho mọi thời kỳ/địa bàn/nhóm**, không kiểm tra ngoại suy.
21. **Ép liên hệ mọi khách có A**, bỏ product fit, consent và dấu hiệu không muốn nhận tin.
22. **Gọi quan hệ mô tả là nguyên nhân** mà không nói giả định và giới hạn.

## 31. Bài tập vận dụng

**Bài 1–6** dùng bảng giỏ hàng **D1: 10.000 đơn**. **Bài 7–12** dùng cohort **D2: 4.000 khách**. **Bài 13–18** dùng thí nghiệm giả định riêng **D3: 2.400 khách**. **Bài 19–20** là câu hỏi thiết kế tổng hợp. Không cộng ba bộ dữ liệu vào cùng mẫu số.

1. D1 có bao nhiêu đơn chứa A, chứa B, chứa cả A+B và **không có A lẫn B**? Vì sao chúng không phải số khách?
2. Tính `support(A→B)` và `confidence(A→B)`.
3. Tính \(P(B)\) và lift A→B. Lift này có nói được mức tăng doanh thu do đề xuất không?
4. Tính confidence B→A; vì sao khác confidence A→B?
5. Tính \(P(B\mid\neg A)\), RR và OR của bảng D1. Vì sao RR khác lift?
6. Nêu bốn nguồn khiến A+B cùng xuất hiện nhưng đề xuất B **không tạo thêm nhu cầu**.
7. Trong D2, tổng khách Power, Standard, liên hệ và không liên hệ là bao nhiêu?
8. Tính tỷ lệ mua B của nhóm liên hệ và không liên hệ ở D2, cùng chênh lệch thô theo pp.
9. Trong nhóm liên hệ D2, bao nhiêu phần trăm là Power? Trong nhóm không liên hệ, bao nhiêu phần trăm là Power? Tại sao điều này quan trọng?
10. Tính chênh lệch mua B giữa contact/uncontact trong riêng Power và Standard.
11. Chuẩn hóa hai tỷ lệ liên hệ/không liên hệ theo trọng số 50/50 Power–Standard. Chênh chuẩn hóa là bao nhiêu? Nó có phải ATE không?
12. Một nhà quản lý nhân \(13,92\%\times1500\) và kết luận có khoảng 209 người mua tăng thêm do chiến dịch. Giải thích lỗi.
13. D3 có bao nhiêu khách mỗi nhánh, mua B mỗi nhánh và tỷ lệ mua tương ứng?
14. Tính risk difference theo điểm phần trăm và uplift tương đối từ D3.
15. Khoảng Wald 95% minh họa cho chênh D3 xấp xỉ bao nhiêu? Cần giả định gì để diễn giải như tác động phân bổ?
16. Với margin **200.000 VND/đơn tăng thêm**, cost **5.000 VND/khách treatment**, tính số khách tăng thêm ước lượng, margin tăng thêm, chi phí và đóng góp ròng.
17. Tính ngưỡng uplift hòa vốn trong D3. Vì sao cận dưới của CI tác động khiến kết luận về lợi ích ròng chưa chắc chắn?
18. Nếu margin sau hoàn trả chỉ còn 100.000 VND/đơn tăng thêm, ngưỡng hòa vốn là bao nhiêu pp?
19. Thiết kế một A/B đề xuất B: quần thể, eligibility, đơn vị randomize, primary KPI, secondary, guardrail và cách tránh data leakage.
20. Viết báo cáo 4–6 câu cho quản lý tách rõ **association D1, selection D2, causal pilot D3 và giới hạn giá trị kinh tế**.

### Tự đối chiếu

1. D1 có **4.000 đơn có A**, **2.800 đơn có B**, **1.600 đơn có cả A+B**, **4.800 đơn không có cả A lẫn B**. Đơn là **order_id**, một khách có thể có nhiều đơn.
2. Support \(1600/10000=\boxed{16,00\%}\), confidence A→B \(1600/4000=\boxed{40,00\%}\).
3. \(P(B)=2800/10000=28\%\). Lift \(0,40/0,28\approx\boxed{1,43}\). Không: lift chỉ là **liên hệ trong đơn**, không phải uplift do đề xuất.
4. Confidence B→A \(1600/2800\approx\boxed{57,14\%}\). Mẫu số là **đơn có B**, không phải đơn có A.
5. \(P(B\mid\neg A)=1200/6000=\boxed{20\%}\). RR \(40\%/20\%=\boxed{2,00}\); OR \((1600\times4800)/(2400\times1200)\approx\boxed{2,67}\). Lift so với **28% mức nền B trên mọi đơn**, RR so với **20% B trong đơn không A**.
6. Ví dụ: bundle bắt buộc, khuyến mại chung, khách có nhu cầu lớn vốn mua cả hai, mùa vụ, hàng tồn, SKU mapping sai, B mua trước A.
7. Power **2.000**, Standard **2.000**; liên hệ **1.500**, không liên hệ **2.500**; tổng **4.000**.
8. Liên hệ \(390/1500=\boxed{26,00\%}\); không liên hệ \(302/2500=\boxed{12,08\%}\); chênh thô \(\boxed{+13,92\text{ pp}}\), chưa là tác động.
9. Liên hệ: Power \(1200/1500=\boxed{80\%}\). Không liên hệ: Power \(800/2500=\boxed{32\%}\). Cơ cấu khác nhau; Power vốn mua B nhiều hơn.
10. Power: \(360/1200-200/800=30\%-25\%=\boxed{+5,00\text{ pp}}\). Standard: \(30/300-102/1700=10\%-6\%=\boxed{+4,00\text{ pp}}\).
11. Được liên hệ chuẩn hóa \(0,5(30\%+10\%)=\boxed{20,00\%}\). Không liên hệ chuẩn hóa \(0,5(25\%+6\%)=\boxed{15,50\%}\). Chênh \(\boxed{+4,50\text{ pp}}\). **Không là ATE đã nhận diện**, vì có thể còn gây nhiễu trong từng nhóm.
12. \(0,1392\times1500=208,8\) là phép nhân từ **chênh quan sát có selection**, không phải số người tăng thêm so với counterfactual. Không dùng làm 209 đơn được tạo ra bởi chiến dịch.
13. D3 có **1.200 khách/nhánh**; treatment **300/1200 = 25,00%**; control **240/1200 = 20,00%**.
14. Risk difference \(25\%-20\%=\boxed{+5,00\text{ pp}}\). Relative uplift \(5/20=\boxed{+25,00\%}\).
15. CI Wald 95% minh họa khoảng **[+1,66; +8,34] pp**. Muốn diễn giải là ITT cần ngẫu nhiên hóa đúng, theo dõi đầy đủ, outcome đáng tin, không can thiệp chéo đáng kể và phân tích đúng thiết kế.
16. Tăng thêm \(1200\times0,05=\boxed{60}\) khách mua B. Margin \(60\times200000=\boxed{12.000.000\text{ VND}}\). Cost \(1200\times5000=\boxed{6.000.000\text{ VND}}\). Net tăng thêm ước lượng \(\boxed{6.000.000\text{ VND}}\) theo giả định đơn giản.
17. \(5000/200000=\boxed{2,50\text{ pp}}\). CI tác động có cận dưới **+1,66 pp <2,50 pp**, nên dù uplift điểm dương, giá trị ròng dương **chưa chắc ở mức tin cậy tương ứng**.
18. \(5000/100000=\boxed{5,00\text{ pp}}\); uplift điểm của D3 chỉ đạt hòa vốn theo mô hình đơn giản, chưa tính tác động khác.
19. Ví dụ: randomize **customer_id** có A/chưa B/đủ tương thích tại t0; primary **first valid B purchase trong 30 ngày / tất cả khách được gán**; secondary sử dụng B, số đơn hợp lệ; guardrail refund/complaint/opt-out và đóng góp ròng. Khóa feature/eligibility trước gán, chờ cohort đủ 30 ngày và phân tích ITT; không chỉ chọn người đã click.
20. Ví dụ: “Ở bộ đơn giả định D1, **A và B cùng xuất hiện ở 16% đơn**, với **confidence A→B 40% và lift khoảng 1,43**; đây là tín hiệu sản phẩm liên quan, chưa chứng minh hiệu quả mua kèm. Trong cohort marketing quan sát D2, chênh tỷ lệ mua B giữa khách được và không được liên hệ là **13,92 pp**, nhưng nhóm được liên hệ có nhiều Power hơn và còn có thể bị selection bias. Một pilot A/B **giả định độc lập** D3 cho chênh ITT **+5,00 pp**, CI Wald xấp xỉ **[+1,66; +8,34] pp** khi giả định thiết kế hợp lệ. Với margin và cost giả định, đóng góp ròng tăng thêm ước lượng **6 triệu VND**, nhưng cận dưới CI về uplift còn thấp hơn ngưỡng hòa vốn. Vì vậy cần xác thực tính tương thích, consent, dữ liệu mua/hoàn và đánh giá thí nghiệm thực tế trước khi mở rộng.”

## Ghi nhớ

**Phát hiện cơ hội mua kèm không đồng nghĩa chứng minh tác động nhân quả.** Dữ liệu giỏ hàng cho biết **support, confidence, lift** và giúp tìm cặp sản phẩm đáng kiểm tra; dữ liệu khách hàng cho biết **eligibility, nhu cầu và propensity**; nhưng **incremental uplift** đòi hỏi một đối chứng đáng tin hoặc các giả định nhận diện được biện minh rõ. Trong ví dụ, lift A→B là **1,43**, chênh liên hệ quan sát của D2 **+13,92 pp**, chênh chuẩn hóa **+4,50 pp** và ITT giả định của D3 **+5,00 pp** — đó là **những đại lượng khác nhau trên các bộ dữ liệu độc lập**, không thể tráo tên hay cộng số. Khi đề xuất hành động, luôn khóa **grain, thời điểm quyết định, quần thể chưa sở hữu B, tính tương thích, consent, KPI và guardrail**; chỉ định lượng giá trị tăng thêm bằng **hiệu ứng được nhận diện**, cùng margin, chi phí, độ bất định và trải nghiệm khách hàng.
