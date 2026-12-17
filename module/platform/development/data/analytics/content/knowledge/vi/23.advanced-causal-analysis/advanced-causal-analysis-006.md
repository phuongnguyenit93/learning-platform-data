# Khai thác ngưỡng phân bổ bằng hồi quy gián đoạn và kiểm tra thao túng ngưỡng

Trong **DATA_ANALYTICS**, có những chính sách không được phân bổ ngẫu nhiên: khách hàng đủ điểm tín nhiệm được nhận một ưu đãi, tin đăng có điểm rủi ro vượt ngưỡng được chuyển sang luồng xử lý riêng, hoặc cửa hàng đạt quy mô tối thiểu được hỗ trợ chuyên sâu. So sánh trung bình nhóm **trên ngưỡng** với nhóm **dưới ngưỡng** có thể nhầm tác động chính sách với sự khác nhau vốn có về điểm số và đặc điểm người tham gia.

**Regression Discontinuity Design (RDD, thiết kế hồi quy gián đoạn)** tận dụng một **quy tắc phân bổ tại ngưỡng đã biết**: những đơn vị có điểm ngay hai phía của ngưỡng có thể gần nhau về các yếu tố nền, trong khi xác suất nhận can thiệp thay đổi đột ngột. Nếu những giả định nhận dạng phù hợp, **bước nhảy của kết quả ngay tại ngưỡng** có thể giúp ước lượng **tác động nhân quả cục bộ**.

Tuy nhiên, ngưỡng có thể bị **thao túng**: người dùng điều chỉnh hồ sơ để vừa vượt điểm, nhân viên sửa điểm sau khi nhìn thấy kết quả, hoặc hệ thống làm tròn tạo dồn điểm bất thường. Bài thuộc chương **Phân tích nhân quả nâng cao** này tập trung cả hai phần: **ước lượng RDD** và **kiểm tra liệu cơ chế phân bổ có đáng tin quanh ngưỡng hay không**. Các ví dụ Python/R/SQL giúp khám phá dữ liệu, đánh giá giả định, kiểm định độ nhạy và đưa ra khuyến nghị có căn cứ; **không có phép kiểm định đơn lẻ nào tự chứng minh được toàn bộ giả định nhân quả**.

Tất cả số liệu trong bài là **dữ liệu học tập được tạo ra** cho một nền tảng cho thuê giả định, không phải dữ liệu hoặc chính sách đang vận hành của doanh nghiệp thực.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Nhận ra khi nào một **ngưỡng phân bổ** có thể tạo cơ hội nghiên cứu nhân quả, thay vì chỉ là một ranh giới phân loại.
2. Chốt **đơn vị, running variable, cutoff, treatment, outcome, thời điểm và estimand** trước khi phân tích.
3. Phân biệt **sharp RDD** và **fuzzy RDD**, hiểu bước nhảy của xác suất can thiệp và ý nghĩa **tác động cục bộ tại ngưỡng**.
4. Giải thích điều kiện **tính liên tục của potential outcomes**, vai trò của **không sắp xếp chính xác quanh ngưỡng**, các can thiệp đồng thời và sự chồng lấn dữ liệu.
5. Ước lượng bước nhảy tại ngưỡng bằng **hồi quy tuyến tính cục bộ hai phía**, không nhầm với chênh lệch trung bình toàn mẫu.
6. Đánh giá độ nhạy theo **bandwidth, đặc tả mô hình, các quan sát sát ngưỡng, nhóm có điểm trùng nhau** và phương pháp tính sai số chuẩn.
7. Dùng đồ thị mật độ/tần suất và **kiểm tra gián đoạn mật độ** (như ý tưởng kiểm định McCrary) để phát hiện dấu hiệu **bunching/sorting**, đồng thời biết giới hạn khi score bị làm tròn hoặc rời rạc.
8. Kiểm tra **tính liên tục của covariate trước can thiệp, cutoff giả (placebo), outcome giả** và các chính sách khác cùng ngưỡng.
9. Viết mã **pandas/statsmodels, R `lm()`** và SQL đối soát ngưỡng bằng một ví dụ có thể tái lập, tách kết quả minh họa khỏi bằng chứng thật.
10. Báo cáo tác động có đúng **đơn vị, phạm vi cục bộ, bất định, điểm yếu nhận dạng và khả năng suy rộng**.

## 2. Câu hỏi kinh doanh và ngưỡng phân bổ giả định

Giả sử nền tảng cho thuê tính **điểm rủi ro cần kiểm tra bổ sung** cho mỗi tin đăng tại lúc gửi duyệt, ký hiệu `X_i`, trên thang **0–100**. Chính sách mới:

> Tin có **`X_i\ge60`** được chuyển vào **hàng đợi kiểm duyệt ưu tiên**; tin có **`X_i<60`** tiếp tục ở **hàng đợi thông thường**.

Mục tiêu kinh doanh là rút ngắn **thời gian hoàn tất lượt kiểm duyệt đầu tiên**, tính theo **giờ**. Điểm rủi ro lớn hơn có thể vốn gắn với hồ sơ phức tạp và mất nhiều thời gian duyệt; vì thế nhóm trên ngưỡng không nhất thiết có thời gian thấp hơn khi so toàn bộ mẫu.

**Câu hỏi nhân quả:** “Với những tin có điểm **ngay sát 60**, việc được phân sang hàng đợi ưu tiên thay vì hàng đợi thường làm thay đổi thời gian kiểm duyệt đầu tiên bao nhiêu giờ?”

### 2.1. Hợp đồng thiết kế

| Thành phần | Định nghĩa trong bài |
| --- | --- |
| Đơn vị `i` | **Một tin đăng `listing_id`** tại **lần gửi kiểm duyệt đầu tiên** |
| Running variable `X_i` | `risk_score_before_assignment`, điểm rủi ro **đã cố định trước phân luồng**, từ 0–100 |
| Cutoff `c` | **60 điểm** |
| Biến phân bổ `Z_i` | `Z_i=1[X_i\ge60]`; dấu bằng thuộc phía **được ưu tiên** |
| Treatment `D_i` | Thực sự được đưa vào **hàng đợi ưu tiên**; ở ví dụ sharp, `D_i=Z_i` |
| Control | Hàng đợi kiểm duyệt thông thường |
| Outcome `Y_i` | `review_hours` — số giờ từ khi tin được nhận để duyệt đến lúc **hoàn tất lượt đầu tiên** |
| Cửa sổ quan sát | Mọi tin trong ví dụ đều đã hoàn tất; thực tế phải ghi rõ hạn quan sát và xử lý hồ sơ chưa hoàn tất |
| Biến nền kiểm tra | `prior_activity_months` — số tháng hoạt động của người đăng **trước khi gửi tin** |
| Estimand | **Bước nhảy cục bộ tại `X=60`**, tính theo **giờ/tin** |
| Phân tích chính minh họa | Local linear hai phía với `distance=X-60`, intercept và tương tác Treatment×distance |
| Khu vực minh họa | Các điểm `54<X<66`; đánh giá thêm các cửa sổ hẹp |

Đây là **chính sách giả định**. Không được từ tên trường `risk_score` suy ra nền tảng thực đang phân luồng theo điểm rủi ro; để kiểm tra một chính sách thật phải dùng tài liệu assignment, log phiên bản điểm và lịch sử thay đổi quy tắc.

### 2.2. Tại sao phải đóng băng điểm trước treatment?

Running variable phải được xác định **trước khi chính sách có thể tác động tới nó**. Nếu hệ thống tính lại điểm sau khi tin được xử lý nhanh, hoặc người duyệt điều chỉnh điểm để chuyển hàng, score quan sát được có thể là **hậu quả của can thiệp**. Khi đó việc phân tích quanh ngưỡng trên score cuối kỳ có nguy cơ selection bias.

Cần lưu `score_version`, `score_calculated_at`, `assignment_time` và **score gốc dùng để ra quyết định**. Không thay score lịch sử bằng score đã cập nhật trong dashboard.

## 3. Vì sao so trung bình hai nhóm chưa phải RDD?

Nếu `X` là điểm rủi ro, tin có điểm 80 có thể khác rất nhiều so với tin có điểm 20 về giấy tờ, mức độ phức tạp và loại bất động sản. Do đó:

\[
E[Y\mid X\ge60]-E[Y\mid X<60]
\]

trên **toàn bộ** dữ liệu có thể chứa cả **tác động phân luồng** lẫn **khác biệt vốn có theo score**.

RDD không dựa vào việc hai nhóm giống nhau trên toàn dải score. Nó tập trung vào **so sánh giới hạn của kết quả ở hai phía ngay sát cutoff**:

\[
\tau_{\mathrm{RD}}
=\lim_{x\downarrow c}E[Y\mid X=x]
-\lim_{x\uparrow c}E[Y\mid X=x].
\]

Trong đó:

- `x\downarrow c`: tiến tới ngưỡng **từ phía trên** (phía được ưu tiên).
- `x\uparrow c`: tiến tới ngưỡng **từ phía dưới** (phía không ưu tiên).
- `\tau_{\mathrm{RD}}<0` giờ có nghĩa thời gian kiểm duyệt **giảm cục bộ** ở ngưỡng.

**Độ rộng cửa sổ quanh cutoff là quyết định mô hình hóa quan trọng**, vì dữ liệu ở xa ngưỡng ít đáng tin hơn cho giả định tương đồng cục bộ, còn dữ liệu quá gần ngưỡng có thể quá ít để suy luận chính xác.

## 4. Khung potential outcomes: bước nhảy nào có thể là tác động?

Gọi `Y_i(1)` là số giờ kiểm duyệt nếu tin `i` được xử lý ưu tiên; `Y_i(0)` là số giờ nếu cùng tin đó ở hàng thường. Ta chỉ quan sát:

\[
Y_i=D_iY_i(1)+(1-D_i)Y_i(0).
\]

Trong **sharp RDD**:

\[
D_i=1[X_i\ge c].
\]

Đặt `m_0(x)=E[Y_i(0)\mid X_i=x]` và `m_1(x)=E[Y_i(1)\mid X_i=x]`. Nếu **cả hai hàm kỳ vọng potential outcomes liên tục tại `c`**, thì:

\[
\begin{aligned}
\tau_{\mathrm{sharp}}
&=m_1(c)-m_0(c)\\
&=\lim_{x\downarrow c}E[Y\mid X=x]
-\lim_{x\uparrow c}E[Y\mid X=x].
\end{aligned}
\]

**Điểm then chốt:** giả định không phải “outcome quan sát được liên tục tại cutoff” — chính một can thiệp có tác động sẽ khiến outcome quan sát **gián đoạn**. Giả định là **nếu giữ nguyên trạng thái treatment**, diễn biến kỳ vọng của các kết quả tiềm năng sẽ **trơn/liên tục** qua cutoff.

### 4.1. Local Average Treatment Effect tại ngưỡng

Tác động `\tau_{\mathrm{sharp}}` là **tác động trung bình cục bộ** cho các đơn vị có score **ở sát 60**. Nó **không tự bằng ATE trên toàn bộ tin**, và **không nói** việc mở rộng ưu tiên cho tin rủi ro 20 hay 90 sẽ có cùng hiệu quả.

Suy rộng từ vùng cutoff sang toàn bộ người đăng cần giả định hoặc dữ liệu bổ sung; có thể không phù hợp nếu năng lực hàng đợi ưu tiên bị quá tải khi chính sách mở rộng.

### 4.2. Không cần mọi tin ở sát cutoff hoàn toàn giống nhau

RDD không yêu cầu hai phía có cùng từng thuộc tính ở từng dòng. Nó yêu cầu **không có sự thay đổi đột ngột có hệ thống trong kết quả tiềm năng ngay ở c** (cùng các điều kiện hỗ trợ khác), để biến động gần ngưỡng của outcome có thể quy cho treatment.

Vì thế các chẩn đoán về **mật độ score, biến nền, chính sách đồng thời, log và quy trình tính điểm** là trung tâm của một nghiên cứu RDD, không phải phụ lục tùy chọn.

## 5. Sharp RDD và fuzzy RDD

| Đặc điểm | **Sharp RDD** | **Fuzzy RDD** |
| --- | --- | --- |
| Ngưỡng quyết định | `Z=1[X\ge c]` | `Z=1[X\ge c]` |
| Treatment thực nhận | **`D=Z`** cho mọi đơn vị phân tích | Xác suất `P(D=1\mid X)` **nhảy** tại c nhưng không từ 0 lên 1 hoàn toàn |
| Ví dụ | Hệ thống tự động chuyển hàng đúng 100% theo score | Người quản lý có quyền từ chối/ghi đè phân luồng |
| Phương pháp | Chênh giới hạn outcome tại c | Tỷ số bước nhảy outcome / bước nhảy treatment |
| Estimand | Tác động trung bình tại c dưới giả định sharp RD | Tác động cục bộ cho **compliers tại c** dưới giả định IV phù hợp |
| Kiểm tra dữ liệu | Score và assignment phải tuân đúng cutoff | Cần **first stage** đủ rõ và điều kiện nhận dạng bổ sung |

Trong fuzzy RD, gọi:

\[
\Delta_Y=
\lim_{x\downarrow c}E[Y\mid X=x]
-\lim_{x\uparrow c}E[Y\mid X=x],
\]

\[
\Delta_D=
\lim_{x\downarrow c}E[D\mid X=x]
-\lim_{x\uparrow c}E[D\mid X=x].
\]

Nếu `\Delta_D\ne0` và các giả định như **exclusion restriction**, **monotonicity**, liên tục các potential outcomes và không có thay đổi chính sách khác tại ngưỡng phù hợp, tỷ số:

\[
\tau_{\mathrm{fuzzy}}=\frac{\Delta_Y}{\Delta_D}
\]

thường được diễn giải là **LATE tại cutoff cho compliers**. **Không tự chia hai bước nhảy và gọi là ATE toàn bộ**; nếu first stage yếu hoặc ngưỡng còn tác động outcome bằng đường khác ngoài treatment, diễn giải này có thể không hợp lệ.

### 5.1. Ví dụ số học fuzzy riêng

Trong một **kịch bản giả định khác** (không lấy từ bộ 48 tin ở phần sau), nếu xác suất nhận ưu tiên nhảy từ **20% lên 70%** tại c, thì `\Delta_D=0,50`. Nếu thời gian duyệt kỳ vọng nhảy **−2 giờ**, tỷ số là:

\[
\widehat\tau_{\mathrm{fuzzy}}
=\frac{-2}{0,50}=-4\ \text{giờ}.
\]

Đây là **minh họa phép tính**, chưa bao gồm khoảng tin cậy của tỷ số, sai số first stage, sự tuân thủ hay kiểm tra giả định IV. Không dùng một bảng số liệu không theo dõi `D` thực tế để khẳng định fuzzy RD.

## 6. Bộ dữ liệu minh họa: 48 tin ở hai phía điểm 60

Để học kiểm tra từng bước, ta tạo **48 tin**, mỗi mức score có **hai tin**. Chỉ xét score:

\[
54{,}25;\ 54{,}75;\ldots;\ 59{,}75
\quad\text{và}\quad
60{,}25;\ 60{,}75;\ldots;\ 65{,}75.
\]

Tức có **12 vị trí score mỗi phía**, cách nhau 0,5 điểm; mỗi vị trí có **hai tin** với sai lệch thời gian `-1` và `+1` giờ quanh đường kỳ vọng. Không có tin đúng bằng **60,00** trong bộ ví dụ; điều đó **không làm thay đổi quy tắc**: nếu score đúng 60 trong thực tế, tin ấy thuộc nhóm T.

### 6.1. Công thức tạo dữ liệu (chỉ để kiểm tra số học)

Đặt `d_i=X_i-60` và `D_i=1[d_i\ge0]`. Dữ liệu được **chủ động tạo** theo:

\[
\boxed{
Y_i=24+d_i-4D_i+\varepsilon_i,
\quad \varepsilon_i\in\{-1,+1\}.
}
\]

Với mỗi score có đúng một tin `\varepsilon=-1` và một tin `\varepsilon=+1`. Biến nền trước can thiệp cũng được tạo để kiểm tra tính liên tục:

\[
W_i=\text{prior\_activity\_months}
=12+0{,}5d_i+0{,}3\varepsilon_i.
\]

Đây **không phải mô hình xác nhận từ dữ liệu thực**, mà là quy tắc sinh dữ liệu học tập, cố ý có bước nhảy **−4 giờ** ở c trong outcome và **không có bước nhảy** ở biến nền `W`.

### 6.2. Một số dòng để tự tính

| Score `X` | `d=X-60` | `D` | Hai `review_hours` | Trung bình tại score | Trung bình `W` |
| ---: | ---: | ---: | --- | ---: | ---: |
| 54,25 | −5,75 | 0 | 17,25; 19,25 | **18,25** | **9,125** |
| 57,75 | −2,25 | 0 | 20,75; 22,75 | **21,75** | **10,875** |
| 59,75 | −0,25 | 0 | 22,75; 24,75 | **23,75** | **11,875** |
| 60,25 | +0,25 | 1 | 19,25; 21,25 | **20,25** | **12,125** |
| 62,25 | +2,25 | 1 | 21,25; 23,25 | **22,25** | **13,125** |
| 65,75 | +5,75 | 1 | 24,75; 26,75 | **25,75** | **14,875** |

Lưu ý: mọi giá trị `review_hours` đều **dương**; đây là **thời gian đo bằng giờ liên tục**, nên các số thập phân hoàn toàn hợp lệ.

### 6.3. Đối soát toàn bộ tập

| Thành phần | Giá trị |
| --- | ---: |
| Tổng số tin | **48** |
| Score duy nhất | **24 giá trị** |
| Tin dưới ngưỡng | **24** |
| Tin trên ngưỡng | **24** |
| Số tin mỗi giá trị score | **2** |
| Trung bình `d` dưới ngưỡng | **−3,0 điểm** |
| Trung bình `d` trên ngưỡng | **+3,0 điểm** |
| Trung bình thời gian dưới ngưỡng | **21,0 giờ** |
| Trung bình thời gian trên ngưỡng | **23,0 giờ** |
| **Chênh lệch trung bình thô T−C** | **+2,0 giờ** |
| **Bước nhảy theo công thức tại cutoff** | **−4,0 giờ** |

Đây là ví dụ quan trọng: **nhóm được ưu tiên có thời gian trung bình toàn mẫu lâu hơn 2 giờ**, nhưng bước nhảy **tại ngưỡng** có hướng giảm **4 giờ**. Sự khác biệt xảy ra vì **score cao vốn đi cùng thời gian duyệt cao** trong quy tắc sinh dữ liệu.

**Không suy ra “ưu tiên làm chậm 2 giờ” từ trung bình hai nhóm**, và cũng không suy ra “ưu tiên chắc chắn giảm 4 giờ ngoài thực tế” từ dữ liệu được tạo bằng một công thức đặt trước.

## 7. Vẽ sơ đồ trước khi hồi quy

~~~mermaid
flowchart TD
    A["Điểm rủi ro X được cố định trước xử lý"] --> B{"X ≥ 60?"}
    B -->|Không| C["Hàng đợi thường: D = 0"]
    B -->|Có| D["Hàng đợi ưu tiên: D = 1"]
    C --> E["Đo giờ hoàn tất kiểm duyệt lần đầu"]
    D --> E
    F["Đặc điểm tin, thị trường, người đăng"] --> A
    F --> E
    G["Khả năng sửa điểm, ghi đè quy tắc"] --> B
~~~

Sơ đồ nhắc rằng **score có thể dự báo outcome ngay cả khi không có treatment**. RDD không xóa quan hệ đó; nó tìm **bước nhảy** ngoài xu hướng trơn theo score tại c.

### 7.1. Đồ thị nên trình bày những gì?

- Trục x: **`risk_score_before_assignment`**.
- Trục y: `review_hours`, đơn vị **giờ**.
- Đường thẳng đứng rõ tại **c=60**.
- Điểm/binned means ở hai phía **tách biệt**.
- Đường fit cục bộ **riêng** cho bên trái và bên phải; **không** ép một đường trơn xuyên qua c.
- Khoảng tin cậy và số quan sát theo vùng/bandwidth nếu dữ liệu đủ cho suy luận.
- Biểu đồ density/tần suất running variable **riêng** để soi sorting.

**Đồ thị bước nhảy nhìn đẹp không phải bằng chứng đủ của nhân quả.** Phải kiểm tra cơ chế chấm điểm, biến nền và khả năng thao túng ngưỡng.

## 8. Ước lượng local linear hai phía

Đặt `d_i=X_i-c`. Trong cửa sổ bandwidth `h`, ta sử dụng:

\[
c-h\le X_i<c+h.
\]

Với score trong ví dụ, cửa sổ `h=6` gồm khoảng **`54\le X<66`**, bao phủ đủ 48 tin. Mô hình tuyến tính cục bộ, cho phép hai phía có độ dốc khác nhau:

\[
\boxed{
Y_i=\alpha+\tau D_i+\beta_{\mathrm{left}}d_i
+\gamma(D_id_i)+\varepsilon_i.
}
\]

Các hệ số có ý nghĩa:

| Hệ số | Ý nghĩa |
| --- | --- |
| `\alpha` | Giới hạn dự đoán outcome tại c **từ phía dưới** |
| `\tau` | **Bước nhảy T−C ngay tại cutoff** |
| `\beta_left` | Độ dốc phía dưới, giờ / một điểm score |
| `\beta_left+\gamma` | Độ dốc phía trên, giờ / một điểm score |

Với dữ liệu dựng sẵn:

\[
\widehat Y
=24-4D+1d+0(Dd).
\]

Do vậy:

\[
\widehat{Y}(c^-)=24\ \text{giờ},\qquad
\widehat{Y}(c^+)=20\ \text{giờ},
\]

\[
\boxed{\widehat\tau=20-24=-4\ \text{giờ}.}
\]

**Cách đọc đúng:** trong **mô hình cục bộ đã chỉ định** và **dữ liệu tổng hợp**, tin vừa qua điểm 60 có thời gian kiểm duyệt **thấp hơn khoảng 4 giờ so với giá trị phản thực ngay dưới ngưỡng**.

### 8.1. Tại sao không chỉ so hai score sát nhau?

Điểm gần nhất dưới ngưỡng là `59,75` với trung bình **23,75 giờ**; điểm gần nhất trên ngưỡng là `60,25` với trung bình **20,25 giờ**. Chênh:

\[
20{,}25-23{,}75=-3{,}5\ \text{giờ}.
\]

Trong số **−3,5 giờ** có cả:

- **−4 giờ** do bước nhảy ưu tiên theo công thức sinh dữ liệu;
- **+0,5 giờ** do chạy từ score 59,75 lên 60,25 trên xu hướng nền `+1 giờ/điểm`.

Hồi quy cục bộ ngoại suy **hai đường** về **cùng score 60** để tách bước nhảy khỏi xu hướng nền. Nếu chỉ lấy hiệu ở hai điểm gần nhất, ta đang so **hai score khác nhau**, không đúng hoàn toàn với định nghĩa giới hạn của RDD.

### 8.2. Vì sao phải có tương tác `D×d`?

Nếu bỏ `D×d`, mô hình áp đặt **cùng độ dốc hai phía**. Điều đó có thể chấp nhận ở một số ví dụ nhưng là giả định mạnh không cần thiết trong RDD tổng quát. Đặc tả local linear thường cho phép **intercept và slope khác** ở hai phía; hệ số `D` là bước nhảy tại `d=0`.

Trong dữ liệu dựng sẵn, độ dốc hai phía **tình cờ bằng 1**, nên `\gamma=0`. Không nên từ đó áp đặt hai độ dốc bằng nhau trên dữ liệu thực mà không đánh giá.

## 9. Bandwidth: gần ngưỡng hơn hay nhiều dữ liệu hơn?

Một bandwidth nhỏ ưu tiên **tính cục bộ**, nhưng số quan sát và số giá trị score riêng biệt ít hơn. Bandwidth lớn tăng dữ liệu, nhưng có thể đưa vào **xu hướng phi tuyến hoặc khác biệt nền ở xa cutoff**, làm tăng thiên lệch mô hình.

Trong bài này, cửa sổ được định nghĩa thống nhất:

\[
-h\le d<h.
\]

| Bandwidth `h` | Score bên trái | Score bên phải | Số tin mỗi bên | Tổng tin | `\hat\tau` của dữ liệu dựng sẵn |
| ---: | --- | --- | ---: | ---: | ---: |
| **2** | 58,25–59,75 | 60,25–61,75 | **8** | **16** | **−4 giờ** |
| **4** | 56,25–59,75 | 60,25–63,75 | **16** | **32** | **−4 giờ** |
| **6** | 54,25–59,75 | 60,25–65,75 | **24** | **48** | **−4 giờ** |

Vì dữ liệu được tạo đúng theo hai đường tuyến tính cộng residual cân bằng, điểm ước lượng **cố ý bất biến** qua ba cửa sổ. **Không có lý do để giả định dữ liệu thực cũng như vậy.**

### 9.1. Chọn bandwidth trước khi nhìn kết quả

Trong nghiên cứu RDD thực tế, có thể dùng phương pháp chọn bandwidth dựa trên mục tiêu **mean squared error (MSE)** hoặc **coverage error**, và dùng phương pháp suy luận **robust bias-corrected**. Thư viện chuyên dụng như `rdrobust` hỗ trợ các quy trình ấy; không nên tự quyết h bằng cách chạy nhiều cửa sổ rồi **chọn cửa sổ có p-value thấp nhất**.

Một kế hoạch phù hợp có thể quy định:

1. Bandwidth chính theo phương pháp được xác định trước.
2. Một vài bandwidth nhỏ/lớn hơn để **đánh giá độ nhạy**.
3. Cùng loại mô hình và quy ước kernel hoặc lý do rõ nếu thay.
4. Bảng kết quả **đầy đủ**, kể cả trường hợp mất ý nghĩa thống kê.

### 9.2. Kernel weights

Hồi quy cục bộ thường gán trọng số lớn hơn cho tin **gần ngưỡng**; kernel tam giác (*triangular*) là lựa chọn thường gặp trong công cụ RDD chuyên dụng. Ví dụ dần xa c, trọng số giảm. Mã ở phần thực hành dùng **trọng số đều** để minh họa công thức OLS và giúp số học dễ đối soát; nó **không thay thế một quy trình RD chuyên dụng** về chọn h và suy luận.

## 10. Kiểm tra thao túng ngưỡng: vì sao phải xem phân bố score?

Giả định quan trọng là các đơn vị không thể **sắp xếp chính xác** để chỉ nằm ngay một phía cutoff theo những yếu tố tiềm ẩn có liên quan outcome. Nếu nhiều người biết quy tắc và có thể chỉnh score cho vừa đạt 60, nhóm trên và dưới ngưỡng có thể **khác nhau đột ngột ngay tại c**.

Ví dụ:

- Người đăng thêm giấy tờ hoặc sửa khai báo **chỉ đủ để qua 60**.
- Nhân viên sửa score thủ công sau khi biết tin sắp được xử lý ở luồng nào.
- Một loại tin được chấm theo công thức khác và tập trung đúng score 60.
- Hệ thống chỉ lưu score **đã làm tròn**, tạo đống giá trị đúng 60 mà bản gốc khác nhau.
- Chính sách khác cũng bắt đầu tại 60 khiến người đăng thay hành vi trước `t0`.

**Không phải mọi thay đổi mật độ ở c đều chứng minh gian lận**, và **không có chênh lệch mật độ cũng không chứng minh không thao túng**. Mục tiêu là tìm dấu hiệu bất thường, kết hợp log và hiểu biết cơ chế tính score.

### 10.1. Logic kiểm tra mật độ tại cutoff

Trong mô hình continuous running variable lý tưởng, nếu không có sorting chính xác làm đổi phân phối score, mật độ `f_X(x)` thường được kỳ vọng không có **bước nhảy đột ngột** tại cutoff.

Một kiểm định kiểu **McCrary density discontinuity test** xem mật độ bên trái và bên phải cutoff có khác đột ngột không. Các phương pháp local-polynomial hiện đại như `rddensity` cũng phục vụ chẩn đoán này, nhưng:

- Cần chọn binwidth/bandwidth và phương pháp ước lượng thích hợp.
- Nếu score **rời rạc, bị làm tròn, nhiều mass points hoặc có heaping**, giả định mật độ liên tục và phân phối chuẩn xấp xỉ cần được xem xét rất cẩn thận.
- Kiểm định mật độ có **power hữu hạn**; không bác bỏ không chứng minh score không bị thao túng.
- Mật độ có thể nhảy do **quy trình lấy mẫu/ghi log** chứ không nhất thiết người dùng gian lận, nhưng nó vẫn là cảnh báo đối với thiết kế.

### 10.2. Kiểm tra tần suất ngay trong bộ 48 tin

Ở ví dụ, mỗi score có đúng **2 tin**. Trong hai khoảng đối xứng gần c:

| Vùng score | Các score | Số tin |
| --- | --- | ---: |
| **[59;60)** | 59,25; 59,75 | **4** |
| **[60;61)** | 60,25; 60,75 | **4** |

Tần suất không có dồn điểm trong **dữ liệu nhân tạo**, bởi **người dạy cố ý tạo đều**. Đây **không phải bằng chứng thực nghiệm** rằng một chính sách có score thực tế không bị thao túng.

### 10.3. Kịch bản bất thường độc lập

Một mẫu tần suất **hoàn toàn giả định khác**, không thuộc bộ 48 tin:

| Khoảng score | Số tin giả định |
| --- | ---: |
| [58;59) | 48 |
| [59;60) | **26** |
| [60;61) | **92** |
| [61;62) | 51 |

Ít quan sát ngay dưới 60 và nhiều ngay trên 60 là dấu hiệu **bunching** đáng điều tra. Nhưng chỉ từ bốn ô đếm **chưa thể kết luận thao túng**: cần biết số lượng người tham gia, sự thay đổi nguồn traffic, cách score được làm tròn, ngưỡng hiển thị và các quy tắc ghi log.

**Không ghép những con số này vào 48 tin của ví dụ hồi quy.** Chúng là hai tình huống học tập độc lập.

## 11. Kiểm tra thao túng ở mức dữ liệu nguồn

Kiểm định mật độ là một thành phần, không phải toàn bộ cuộc điều tra.

| Câu hỏi điều tra | Dữ liệu/kiểm tra |
| --- | --- |
| Score có công khai cho người đăng trước khi gửi? | Lịch sử UI, trang chính sách, tài liệu trợ giúp |
| Có thể chỉnh lại trường ảnh hưởng score sau khi biết cutoff? | Log sửa tin và `score_before/after` |
| Score gốc có bị ghi đè? | Event-sourced/versioned score tại `assignment_time` |
| Có quyền override? | `override_user`, `override_reason`, `override_time`, số lần theo phía |
| Score có bị làm tròn 1/5/10 điểm? | Phân bố giá trị chính xác, điểm nguyên, mass points |
| Có nhiều lần gửi lại cho cùng tin/người? | `submission_attempt`, `listing_id`, `seller_id`, lần đầu đủ điều kiện |
| Score đến từ các phiên bản thuật toán khác nhau? | `score_model_version`, ngày áp dụng |
| Có ngưỡng chính sách khác cùng mốc 60? | Tài liệu ưu tiên, thu phí, xác minh, hạn mức |
| Có thiếu bản ghi phía dưới vì pipeline khác nhau? | Log assignment, event completeness, tỷ lệ lỗi theo score |

Nếu cùng một người có thể tạo **10 tin thử** để tìm tin vừa đủ 60, số tin gần ngưỡng không độc lập như mười người ngẫu nhiên. Cần xét **đơn vị lựa chọn, tương quan theo người đăng** và liệu cơ chế tạo score có bị chọn lọc.

### 11.1. Manipulation khác noncompliance

- **Manipulation/sorting:** đơn vị **tác động lên running variable hoặc vị trí so với cutoff**, có thể làm potential outcomes đổi đột ngột giữa hai phía.
- **Noncompliance/override:** score không đổi nhưng **treatment thực nhận** không tuân ngưỡng; có thể chuyển sharp RD thành **fuzzy RD**.
- Hai vấn đề có thể **cùng xảy ra**, và cách xử lý **khác nhau**.

Không dùng fuzzy RD như một “cách sửa tự động” cho score bị thao túng. Tỷ số IV của fuzzy RD vẫn cần điều kiện nhận dạng, trong đó tính liên tục quanh cutoff rất quan trọng.

## 12. Kiểm tra covariate trước can thiệp có bước nhảy không?

Những biến có từ **trước** khi xếp hàng ưu tiên — như số tháng hoạt động, loại tin, thị trường, mức độ hoàn tất hồ sơ ban đầu — **không nên tự có bước nhảy do can thiệp** tại cùng cutoff nếu cơ chế phân nhóm đáng tin.

Với `W_i=\text{prior\_activity\_months}` trong dữ liệu dựng sẵn:

\[
W_i=12+0{,}5d_i+0{,}3\varepsilon_i.
\]

Giới hạn kỳ vọng từ cả hai phía tại c đều là **12 tháng**. Một local linear tương tự outcome cho biến nền:

\[
W_i=a+\delta D_i+b d_i+\eta(D_id_i)+u_i
\]

sẽ có hệ số jump minh họa **`\widehat\delta=0` tháng**.

### 12.1. Cần kiểm tra biến nào?

- **`prior_activity_months`** được ghi trước thời điểm phân luồng.
- Loại bất động sản và địa bàn đã chốt trước lúc chấm điểm.
- Mức giá, tình trạng xác minh tài khoản trước `t0` nếu không bị treatment tác động.
- Tỷ lệ thiếu trường dữ liệu hay lỗi tracking **trước can thiệp**.
- Một **negative control outcome** đo trước treatment, nếu có logic rõ ràng.

### 12.2. Những điều không được làm

- Không kiểm tra “số giờ kiểm duyệt” như covariate nền: nó **là outcome**.
- Không dùng “đã nhận nhãn ưu tiên”, “đã nhấp thông báo ưu tiên” hoặc “đã hoàn tất kiểm duyệt” làm biến nền — chúng là **hậu can thiệp**.
- Không tuyên bố tất cả covariates “cân bằng” chỉ vì p-value của vài kiểm định lớn hơn 0,05.
- Không tùy tiện chọn một biến nền bị lệch rồi điều chỉnh hồi quy để “cứu” giả định nhận dạng mà không hiểu nguyên nhân và thời điểm tạo biến.

Một covariate có bước nhảy tại cutoff là **dấu hiệu cảnh báo**: có thể do sorting, do thuật toán score có quy tắc khác tại 60, do chính sách khác, hoặc do sai log. Không có bước nhảy ở covariate đã đo **không bảo đảm** tất cả confounders chưa đo cũng liên tục.

## 13. Placebo cutoff và negative-control outcome

Một kiểm tra độ vững là giả vờ có cutoff tại **một điểm không thật sự đổi chính sách**, rồi xem có bước nhảy tương tự hay không.

Trong dữ liệu dựng sẵn, cutoff thật là **60**. Có thể kiểm tra:

- **Cutoff giả 57**, chỉ dùng quan sát `55\le X<59` — **đều ở dưới ngưỡng 60**.
- **Cutoff giả 63**, chỉ dùng quan sát `61\le X<65` — **đều ở trên ngưỡng 60**.

Vì dữ liệu sinh tuyến tính liên tục trong mỗi phía, **jump tại 57 và 63 đều bằng 0** trong mô hình local linear của ví dụ.

**Không chọn placebo nằm trong một cửa sổ cắt qua cutoff 60**, vì khi đó một bước nhảy thật có thể đi vào kiểm định giả. Nếu cần thử nhiều cutoff, nên định nghĩa tập cutoff và quy tắc đánh giá trước; việc chỉ công bố cutoff giả nào “không significant” làm mất giá trị chẩn đoán.

### 13.1. Negative control trước can thiệp

Nếu có một outcome đã xảy ra **trước khi chính sách ưu tiên có thể tác động**, như thời gian xử lý một hồ sơ cũ, hãy kiểm tra xem biến ấy có gián đoạn tại cutoff hay không, khi giả định so sánh hợp lý. Một bước nhảy bất ngờ ở outcome **trước treatment** gợi ý các nhóm không tương đồng cục bộ, quy trình score khác nhau hoặc dữ liệu ghép sai.

Nhưng **không nên tạo placebo outcome bằng một biến hậu can thiệp** rồi kỳ vọng chắc chắn nó liên tục. Negative control phải được chọn theo **cơ chế nhân quả và thời điểm**.

## 14. Donut RDD: bỏ một vùng sát cutoff

Khi nghi ngờ score đúng ngưỡng hoặc quá sát ngưỡng bị làm tròn/chỉnh sửa, một kiểm tra độ nhạy là **donut RD**: loại một dải nhỏ quanh c rồi ước lượng **giới hạn từ dữ liệu cách cutoff xa hơn**.

Trong ví dụ:

- Phân tích chính minh họa `h=6` dùng 48 tin.
- Donut loại các tin có `|X-60|\le0,25`: bỏ score **59,75 và 60,25**, tổng **4 tin**.
- Giữ **44 tin** còn lại, fit hai đường để **ngoại suy** về c.

Do bộ dữ liệu sinh hoàn toàn tuyến tính, point estimate vẫn là **−4 giờ**. Trong dữ liệu thật, kết quả có thể thay đổi và sai số tăng do loại phần dữ liệu **đáng giá nhất về tính cục bộ**.

**Donut không chữa mọi trường hợp sorting.** Nếu thao túng trải rộng 2–3 điểm score hoặc phân bố covariates không liên tục, bỏ chỉ một vài giá trị có thể không đủ. Ngược lại, loại quá rộng khiến kết quả phụ thuộc vào ngoại suy ở xa c. Cần giải thích **lý do chọn độ rộng donut trước khi xem kết quả** và báo cả phân tích chính.

## 15. Score rời rạc, điểm heaping và đơn vị chính sách

Một RDD trên running variable **thực sự liên tục** có các đơn vị ở khoảng cách ngày càng nhỏ quanh cutoff, giúp hình dung hai giới hạn trái/phải. Nếu score chỉ nhận **0, 5, 10, ... 100** thì không có tin nào ở **59,9** hoặc **60,1**:

- Dữ liệu chỉ có **một vài mass points**, không có quan sát tiến sát c tùy ý.
- Một local linear tại c phụ thuộc vào **giả định dạng hàm/ngoại suy**, không tự nhận dạng giới hạn liên tục chỉ từ dữ liệu hữu hạn.
- Các kiểm định mật độ chuẩn cho **running variable liên tục** có thể không phù hợp nếu nhiều điểm trùng/làm tròn.
- Sai số chuẩn cần lưu ý **số giá trị score riêng biệt** và cấu trúc phụ thuộc, không chỉ tổng số hàng.

Ví dụ của bài có score **cách nhau 0,5 điểm**, hai tin/score để dễ đối soát. Nó vẫn là **một lưới hữu hạn**. Vì vậy, dù mô hình tìm được đúng công thức sinh dữ liệu, **không được coi đây là chứng minh tính nhận dạng phi tham số của ngưỡng**.

### 15.1. Cần làm gì với running variable có mass points?

1. Kiểm tra dữ liệu score gốc chính xác trước làm tròn.
2. Báo **số giá trị score khác nhau** mỗi phía ở từng bandwidth.
3. Xem liệu dữ liệu gần cutoff có đủ giá trị distinct để fit hai độ dốc.
4. Cân nhắc thiết kế theo **local randomization** trong một khoảng có thể biện hộ, hoặc suy luận phù hợp với running variable rời rạc và giả định rõ.
5. Không dùng công thức density test liên tục một cách máy móc và tuyên bố “đã loại trừ manipulation”.

### 15.2. Score đúng bằng cutoff

Quy tắc của bài là **`X\ge60`** nhận ưu tiên; tin có score chính xác **60** thuộc T. Nếu hệ thống thật dùng **`X>60`**, cách gán khác và phải sửa định nghĩa. Trường hợp mass point lớn ở đúng c đòi hỏi đối soát cách làm tròn, timestamp và treatment thực nhận; không coi mọi quan sát đúng c có thể tự rải sang hai phía tùy ý.

## 16. Can thiệp khác cùng ngưỡng: nguy cơ đồng thời

Giả sử tại **score 60**, ngoài ưu tiên kiểm duyệt, nền tảng còn:

- Gắn huy hiệu tin “Đã xác minh” ngay lập tức.
- Mở hạn mức đăng tin cao hơn.
- Yêu cầu bổ sung giấy tờ theo chính sách khác.
- Đổi mô hình phân công nhân viên.

Khi đó bước nhảy outcome có thể phản ánh **tổ hợp chính sách**, chứ **không xác định riêng** tác động của hàng đợi ưu tiên. Chỉ có dữ liệu RDD trên một cutoff chung thường **không đủ để tách các thành phần đồng thời**.

**Giải pháp thực hành:** rà soát tất cả quy tắc có cùng cutoff, lịch đổi chính sách, traffic, hệ thống scoring; nếu không tách được, hãy **định nghĩa treatment là gói can thiệp** hoặc thiết kế một thí nghiệm khác để nhận dạng thành phần cần quyết định.

## 17. Kết quả thiếu, pending và chọn mẫu hoàn tất

Thời gian kiểm duyệt chỉ xác định đầy đủ khi hồ sơ **đã hoàn tất**. Nếu tin rủi ro cao mất nhiều ngày hơn và một số tin vẫn chưa duyệt ở thời điểm chốt, chỉ phân tích **những tin đã hoàn tất** có thể gây **selection bias**:

| Trạng thái | Ý nghĩa | Cách xử lý nguyên tắc |
| --- | --- | --- |
| `COMPLETE` | Có thời gian bắt đầu/kết thúc hợp lệ | Có `review_hours` |
| `PENDING` | Đã bắt đầu nhưng chưa hoàn tất | Không gán thời gian = 0; ghi thời gian theo dõi đến hiện tại |
| `UNKNOWN` | Mất log hoặc thời gian không đáng tin | Điều tra nguồn, không tự loại im lặng |
| `CANCELLED` | Tin bị hủy trước khi duyệt xong | Outcome cạnh tranh/định nghĩa riêng; không tự coi là nhanh |
| `OVERRIDDEN` | Điểm gán thường nhưng thực nhận ưu tiên (hoặc ngược lại) | Kiểm tra sharp/fuzzy, lịch sử override |

Trong ví dụ 48 tin, **mọi outcome đều hoàn tất** nên OLS là minh họa thuận tiện. Trong nghiên cứu thật, nếu có **right censoring**, có thể cần phương pháp survival/event-time có cơ sở nhận dạng và quy tắc RD phù hợp. Chuyển chỉ số sang **“hoàn tất trong 24 giờ: có/không”** là **đổi outcome**, cần nêu rõ và thiết kế lại estimand, không âm thầm thay khi kết quả không thuận lợi.

## 18. Python: tạo bộ dữ liệu RDD tự chứa

Mã dưới đây dùng `pandas`, `NumPy` và `statsmodels`. Toàn bộ dữ liệu được tạo ngay trong mã từ công thức mục 6, không đọc file hay truy cập hệ thống thực. **Không nên dùng các p-value tạo ra từ dữ liệu đồ chơi để quyết định chính sách thật**.

~~~python
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

CUTOFF = 60.0

# 1) 24 giá trị score (12 trái, 12 phải), mỗi giá trị 2 tin.
distances = np.r_[
    np.arange(-5.75, 0, 0.5),
    np.arange(0.25, 6, 0.5)
]
assert len(distances) == 24
assert np.allclose(
    distances[:12], np.arange(-5.75, 0, 0.5)
)
assert np.allclose(
    distances[12:], np.arange(0.25, 6, 0.5)
)

rows = []
for distance in distances:
    score = CUTOFF + distance
    treated = int(score >= CUTOFF)
    for residual in (-1.0, 1.0):
        rows.append({
            "listing_id": f"L{len(rows)+1:03d}",
            "risk_score_before_assignment": score,
            "distance": distance,
            "assigned_priority": treated,
            "actual_priority": treated,  # Sharp RD trong ví dụ.
            "review_hours": 24 + distance - 4*treated + residual,
            "prior_activity_months": (
                12 + 0.5*distance + 0.3*residual
            ),
        })

df = pd.DataFrame(rows)

# 2) Đối soát grain, score và quy tắc phân bổ.
assert len(df) == 48
assert df["listing_id"].is_unique
assert df["risk_score_before_assignment"].nunique() == 24
assert (df.groupby("risk_score_before_assignment").size() == 2).all()
assert df["actual_priority"].equals(df["assigned_priority"])
assert df["review_hours"].gt(0).all()
assert df["prior_activity_months"].ge(0).all()
assert df["distance"].between(-6, 6).all()

by_group = df.groupby("assigned_priority").agg(
    n=("listing_id", "size"),
    mean_hours=("review_hours", "mean"),
    mean_distance=("distance", "mean"),
)
assert by_group["n"].to_dict() == {0: 24, 1: 24}
assert np.allclose(
    by_group["mean_hours"].to_numpy(), [21.0, 23.0]
)
assert np.allclose(
    by_group["mean_distance"].to_numpy(), [-3.0, 3.0]
)
print("RAW GROUP COMPARISON (not causal RD):")
print(by_group)
print("Naive T-C hours:",
      by_group.loc[1, "mean_hours"] - by_group.loc[0, "mean_hours"])
~~~

**Kết quả phải đọc đúng:** mean T−C toàn vùng bằng **+2 giờ**, nhưng đây không phải estimand cục bộ tại điểm 60. Lý do nằm ở phân bố score khác nhau giữa hai phía.

## 19. Python: ước lượng local linear và kiểm tra bandwidth

Tiếp tục sử dụng `df` đã tạo ở mục 18. Dạng `distance * assigned_priority` trong formula gồm **distance, assignment và tương tác**, vì vậy cho phép hai đường có độ dốc khác nhau.

~~~python
# Chạy tiếp sau mục 18.
def fit_local_rd(data, h, outcome="review_hours"):
    if h <= 0:
        raise ValueError("Bandwidth h phải > 0")
    part = data.loc[
        data["distance"].ge(-h) & data["distance"].lt(h)
    ].copy()
    counts = part.groupby("assigned_priority").size()
    unique_scores = part.groupby(
        "assigned_priority"
    )["risk_score_before_assignment"].nunique()
    if set(counts.index) != {0, 1}:
        raise ValueError("Không đủ cả hai phía cutoff")
    if (unique_scores < 2).any():
        raise ValueError("Cần >=2 score khác nhau mỗi phía để fit slope")

    # HC3 giúp minh họa phương sai không đồng nhất, KHÔNG
    # thay thế RD robust bias-corrected inference chuyên dụng.
    fitted = smf.ols(
        f"{outcome} ~ distance * assigned_priority",
        data=part
    ).fit(cov_type="HC3")
    jump = float(fitted.params["assigned_priority"])
    return {
        "h": h,
        "n_total": len(part),
        "n_left": int(counts.loc[0]),
        "n_right": int(counts.loc[1]),
        "unique_left": int(unique_scores.loc[0]),
        "unique_right": int(unique_scores.loc[1]),
        "jump_hours": jump,
        "se_HC3": float(fitted.bse["assigned_priority"]),
        "ci_low_HC3": float(
            fitted.conf_int().loc["assigned_priority", 0]
        ),
        "ci_high_HC3": float(
            fitted.conf_int().loc["assigned_priority", 1]
        ),
        "model": fitted,
    }

fits = [fit_local_rd(df, h) for h in (2, 4, 6)]
results = pd.DataFrame([
    {k: v for k, v in result.items() if k != "model"}
    for result in fits
])
print("\nLOCAL LINEAR SENSITIVITY")
print(results.to_string(index=False))

assert results["n_total"].tolist() == [16, 32, 48]
assert results["n_left"].tolist() == [8, 16, 24]
assert results["n_right"].tolist() == [8, 16, 24]
assert results["unique_left"].tolist() == [4, 8, 12]
assert results["unique_right"].tolist() == [4, 8, 12]
assert np.allclose(results["jump_hours"].to_numpy(), -4.0)

fit_main = fits[-1]["model"]
assert np.isclose(fit_main.params["Intercept"], 24.0)
assert np.isclose(fit_main.params["distance"], 1.0)
assert np.isclose(fit_main.params["assigned_priority"], -4.0)
assert np.isclose(
    fit_main.params["distance:assigned_priority"], 0.0
)

# Hai giới hạn dự đoán tại X=60 tương ứng d=0.
at_cutoff = pd.DataFrame({
    "distance": [0.0, 0.0],
    "assigned_priority": [0, 1],
})
limit_predictions = fit_main.predict(at_cutoff).to_numpy()
assert np.allclose(limit_predictions, [24.0, 20.0])
print("Limits below/above cutoff:", limit_predictions)
~~~

### 19.1. Hiểu đúng kết quả kiểm tra

Tất cả bandwidth của bộ số liệu minh họa có `\hat\tau=-4` giờ vì dữ liệu sinh bằng **hai đường tuyến tính chuẩn xác với phần dư cân bằng trong mỗi score**. Không nên rút ra kết luận rằng **hồi quy cục bộ sẽ cho cùng kết quả bất kể bandwidth trên dữ liệu thật**.

Sai số chuẩn HC3 và khoảng tương ứng trong code giúp người học quan sát bất định **của mô hình OLS đã chỉ định**, không phải mặc nhiên là **robust bias-corrected confidence interval** theo các quy trình RDD hiện đại. Khi phân tích thật, nên dùng phương pháp suy luận chuyên dụng cho cutoff, bandwidth, kernel và running variable, đồng thời xét cluster/mass points.

### 19.2. Vẽ biểu đồ độ nhảy minh họa

Nếu có `matplotlib`, có thể vẽ một đồ thị đơn giản để thấy chênh lệch thô và hai đường:

~~~python
import matplotlib.pyplot as plt

summary_bins = (
    df.groupby("risk_score_before_assignment", as_index=False)
      .agg(mean_hours=("review_hours", "mean"),
           n=("listing_id", "size"))
)

fig, ax = plt.subplots(figsize=(9, 5))
ax.scatter(
    summary_bins["risk_score_before_assignment"],
    summary_bins["mean_hours"],
    label="Mean tại mỗi score"
)

for treated, label in [(0, "Dưới cutoff"), (1, "Trên cutoff")]:
    x = np.linspace(
        54 if treated == 0 else 60,
        60 if treated == 0 else 66,
        120
    )
    lines = pd.DataFrame({
        "distance": x - CUTOFF,
        "assigned_priority": treated
    })
    ax.plot(x, fit_main.predict(lines), label=label)

ax.axvline(CUTOFF, linestyle="--", label="Cutoff = 60")
ax.set_xlabel("Điểm rủi ro trước phân luồng")
ax.set_ylabel("Giờ kiểm duyệt lần đầu")
ax.set_title("Hồi quy gián đoạn: hai đường quanh ngưỡng 60")
ax.legend()
plt.show()
~~~

**Nhận xét:** biểu đồ **nên thể hiện điểm/binned means và hai đường riêng**, không dùng một đường nối trơn qua cutoff để xóa mất bước nhảy. Trong dữ liệu thực, nên kèm biểu đồ mật độ score và kiểm tra số quan sát ở mỗi bin.

## 20. Python: mật độ, covariate, placebo và donut

Các kiểm tra sau **không chứng minh tính nhân quả** nhưng giúp phát hiện dấu hiệu vi phạm. Chúng dùng lại đúng `df` và `fit_local_rd` trong mục 18–19.

~~~python
# 1. Tần suất score gần ngưỡng; dữ liệu dựng sẵn cân đối.
left_near = df.loc[
    df["distance"].ge(-1) & df["distance"].lt(0)
]
right_near = df.loc[
    df["distance"].ge(0) & df["distance"].lt(1)
]
assert len(left_near) == len(right_near) == 4
print("Near-cutoff counts:", len(left_near), len(right_near))

# Kiểm tra TẦN SUẤT chưa phải McCrary/rddensity test.
score_counts = (
    df.groupby("risk_score_before_assignment")
      .size().rename("count")
)
assert (score_counts == 2).all()
print("Score frequency:\n", score_counts.to_string())

# 2. Placebo covariate đo TRƯỚC can thiệp.
baseline_fit = fit_local_rd(
    df, h=6, outcome="prior_activity_months"
)
assert np.isclose(baseline_fit["jump_hours"], 0.0)
print("Pre-treatment covariate jump:",
      baseline_fit["jump_hours"])

# 3. Placebo cutoff trong những cửa sổ KHÔNG cắt qua cutoff thật.
def placebo_jump(data, placebo_c, h=2):
    part = data.loc[
        data["risk_score_before_assignment"].ge(placebo_c - h)
        & data["risk_score_before_assignment"].lt(placebo_c + h)
    ].copy()
    part["fake_distance"] = (
        part["risk_score_before_assignment"] - placebo_c
    )
    part["fake_treated"] = (
        part["risk_score_before_assignment"] >= placebo_c
    ).astype(int)
    if part["fake_treated"].nunique() != 2:
        raise ValueError("Thiếu một phía ở placebo cutoff")
    fit = smf.ols(
        "review_hours ~ fake_distance * fake_treated",
        data=part
    ).fit()
    return float(fit.params["fake_treated"]), len(part)

placebo_57, n57 = placebo_jump(df, 57, h=2)
placebo_63, n63 = placebo_jump(df, 63, h=2)
assert n57 == n63 == 16
assert np.isclose(placebo_57, 0.0)
assert np.isclose(placebo_63, 0.0)
print("Placebo cutoffs 57 and 63:",
      placebo_57, placebo_63)

# 4. Donut: loại hai score sát cutoff là 59.75 và 60.25.
donut_df = df.loc[df["distance"].abs() > 0.25].copy()
assert len(donut_df) == 44
donut = fit_local_rd(donut_df, h=6)
assert np.isclose(donut["jump_hours"], -4.0)
print("Donut RD jump:", donut["jump_hours"],
      "n:", donut["n_total"])
~~~

### 20.1. Đọc từng kiểm tra một cách giới hạn

| Kết quả ví dụ | Điều nó cho thấy | Điều nó **không** chứng minh |
| --- | --- | --- |
| 4 tin phía dưới và 4 phía trên trong ±1 điểm | Không có bất cân đối **đếm số** trong dữ liệu đồ chơi | Không có gian lận score trong dữ liệu thực |
| Baseline covariate jump ≈0 | Biến `prior_activity_months` được tạo trơn tại c | Mọi confounders chưa đo đều trơn |
| Placebo 57/63 jump ≈0 | Không thấy đứt đoạn ngoài cutoff trong chính công thức sinh dữ liệu | Không có thay đổi chính sách khác ngoài c |
| Donut h=6 jump ≈−4 giờ | Ước lượng điểm không đổi khi bỏ 4 tin sát cutoff trong dữ liệu tuyến tính | Donut luôn sửa được sorting |
| h=2/4/6 đều −4 giờ | Hệ số ổn định trong ví dụ lý tưởng | Bandwidth không cần lựa chọn trước trong nghiên cứu thật |

Đừng thử hàng chục kiểm tra rồi chỉ trình bày kiểm tra nào ủng hộ kết luận. **Một bảng robustness đầy đủ** nên ghi cả kết quả thuận và kết quả mâu thuẫn, với lý do hợp lý cho các thay đổi.

## 21. R: mô hình local linear và đối chiếu kết quả

Đoạn R sau **tự chứa**, dùng **base R** để tạo đúng 48 tin, ước lượng cùng phương trình và kiểm tra ba bandwidth. Không bắt buộc cài gói ngoài để chạy phần học tập cơ bản này.

~~~r
cutoff <- 60
distances <- c(
  seq(-5.75, -0.25, by = 0.5),
  seq(0.25, 5.75, by = 0.5)
)
stopifnot(length(distances) == 24L)

# Mỗi score có 2 tin, phần dư lần lượt -1, +1.
rows <- lapply(seq_along(distances), function(k) {
  d <- distances[k]
  errors <- c(-1, +1)
  treated <- as.integer(d >= 0)
  data.frame(
    listing_id = sprintf("L%03d", c(2*k-1, 2*k)),
    risk_score_before_assignment = cutoff + d,
    distance = d,
    assigned_priority = treated,
    actual_priority = treated,
    review_hours = 24 + d - 4*treated + errors,
    prior_activity_months = 12 + 0.5*d + 0.3*errors
  )
})
df <- do.call(rbind, rows)

stopifnot(
  nrow(df) == 48L,
  !anyDuplicated(df$listing_id),
  length(unique(df$risk_score_before_assignment)) == 24L,
  all(df$actual_priority == df$assigned_priority),
  all(df$review_hours > 0)
)

raw_means <- aggregate(
  review_hours ~ assigned_priority,
  data = df,
  FUN = mean
)
stopifnot(isTRUE(all.equal(
  raw_means$review_hours, c(21, 23)
)))
print(raw_means)

local_rd <- function(data, h, outcome = "review_hours") {
  sub <- data[
    data$distance >= -h & data$distance < h,
    , drop = FALSE
  ]
  stopifnot(length(unique(sub$assigned_priority)) == 2L)
  f <- as.formula(
    paste0(outcome, " ~ distance * assigned_priority")
  )
  fit <- lm(f, data = sub)
  c(
    h = h,
    n = nrow(sub),
    left = sum(sub$assigned_priority == 0L),
    right = sum(sub$assigned_priority == 1L),
    jump = unname(coef(fit)["assigned_priority"])
  )
}

results <- do.call(rbind, lapply(
  c(2, 4, 6),
  function(h) local_rd(df, h)
))
print(results)
stopifnot(
  isTRUE(all.equal(unname(results[, "n"]), c(16, 32, 48))),
  isTRUE(all.equal(unname(results[, "jump"]), c(-4, -4, -4)))
)

model <- lm(
  review_hours ~ distance * assigned_priority,
  data = df
)
print(coef(model))
stopifnot(
  isTRUE(all.equal(unname(coef(model)["(Intercept)"]), 24)),
  isTRUE(all.equal(unname(coef(model)["distance"]), 1)),
  isTRUE(all.equal(
    unname(coef(model)["assigned_priority"]), -4
  )),
  abs(unname(coef(model)["distance:assigned_priority"])) < 1e-10
)

# Placebo covariate có từ trước khi ưu tiên.
baseline <- lm(
  prior_activity_months ~ distance * assigned_priority,
  data = df
)
stopifnot(
  abs(unname(coef(baseline)["assigned_priority"])) < 1e-10
)

# Donut: bỏ hai vị trí score sát cutoff, tức 4 tin.
donut_df <- df[abs(df$distance) > 0.25, , drop = FALSE]
stopifnot(nrow(donut_df) == 44L)
print(local_rd(donut_df, 6))
~~~

### 21.1. Khi nào dùng gói RDD chuyên dụng?

Trên dữ liệu đủ lớn và đúng đặc trưng của RDD, có thể xem công cụ:

- `rdrobust`: local polynomial RD, chọn bandwidth, ước lượng và suy luận bias-corrected.
- `rddensity`: kiểm tra mật độ running variable quanh cutoff.
- Các công cụ thiết kế **local randomization** khi có giả định về một cửa sổ gần cutoff mang tính ngẫu nhiên cục bộ.

**Không mặc nhiên chạy các công cụ như “hộp đen”**. Trước hết phải đối soát **cutoff, rule `>=` hay `>`, running variable gốc, số unique score, mass points, treatment compliance, dữ liệu thiếu và cluster**. Với bộ 48 tin lưới hữu hạn của bài, các phương pháp đòi hỏi score liên tục/dữ liệu dày có thể không cho suy luận đáng tin.

### 21.2. Phương pháp RD không phải chỉ là `lm()`

`lm()` với một cửa sổ nhỏ và tương tác giúp người học **nhìn được hệ số jump**, nhưng một nghiên cứu thật cần kế hoạch chọn bandwidth, kernel, điều chỉnh thiên lệch, phân tích mass points, robust inference và đánh giá nhận dạng. Bảng hệ số OLS thông thường **không tự giải quyết** những vấn đề ấy.

## 22. SQL: kiểm tra quy tắc gán, tình trạng override và score

Khi có dữ liệu thật, bước đầu là **đối soát assignment trước khi ước lượng**, không phải chạy hồi quy ngay. Truy vấn PostgreSQL minh họa dưới đây giả sử bảng:

`listing_review_assignments(listing_id, risk_score_before_assignment, score_calculated_at, assignment_time, assigned_priority, actual_priority, review_hours, outcome_status, score_model_version, override_reason)`.

Đây là **schema giả định**, không khẳng định bảng tương ứng tồn tại trong hệ thống nào. Cần kiểm tra **một dòng mỗi tin** trước; nếu có nhiều lần gửi, phải cố định lượt đầu đủ điều kiện trước khi tổng hợp.

~~~sql
-- PostgreSQL. Mẫu kiểm tra, KHÔNG thay cho bảng dữ liệu thật.
WITH base AS (
  SELECT
    listing_id,
    risk_score_before_assignment AS score,
    score_calculated_at,
    assignment_time,
    assigned_priority,
    actual_priority,
    review_hours,
    outcome_status,
    score_model_version,
    override_reason,
    risk_score_before_assignment - 60.0 AS distance,
    CASE WHEN risk_score_before_assignment >= 60
         THEN 1 ELSE 0 END AS should_be_priority
  FROM listing_review_assignments
  WHERE risk_score_before_assignment IS NOT NULL
),
diagnostics AS (
  SELECT
    CASE WHEN score < 60 THEN 'BELOW' ELSE 'ABOVE' END AS side,
    COUNT(*) AS n_listings,
    COUNT(DISTINCT listing_id) AS n_unique_listings,
    COUNT(*) FILTER (
      WHERE assigned_priority IS DISTINCT FROM should_be_priority
    ) AS n_assignment_rule_mismatch,
    COUNT(*) FILTER (
      WHERE actual_priority IS DISTINCT FROM assigned_priority
    ) AS n_actual_treatment_mismatch,
    COUNT(*) FILTER (
      WHERE score_calculated_at > assignment_time
    ) AS n_score_after_assignment,
    COUNT(*) FILTER (
      WHERE outcome_status <> 'COMPLETE'
         OR outcome_status IS NULL
    ) AS n_not_complete,
    AVG(review_hours) FILTER (
      WHERE outcome_status = 'COMPLETE'
    ) AS mean_hours_of_complete_only
  FROM base
  WHERE distance >= -6 AND distance < 6
  GROUP BY CASE WHEN score < 60 THEN 'BELOW' ELSE 'ABOVE' END
)
SELECT *
FROM diagnostics
ORDER BY side;
~~~

**Điểm kiểm tra:**

- `n_unique_listings=n_listings` trong vùng phân tích; nếu không, phải xử lý bản ghi lặp.
- `n_assignment_rule_mismatch=0` nếu hệ thống thực sự chạy **sharp assignment** theo score đã đóng băng.
- `n_actual_treatment_mismatch=0` nếu treatment thực nhận trùng assignment; khác 0 có thể gợi ý **fuzzy/noncompliance**.
- `n_score_after_assignment=0` là một kiểm tra thời điểm quan trọng; score được ghi muộn hơn assignment cần điều tra nguồn.
- `mean_hours_of_complete_only` là chỉ số chẩn đoán trên **người đã hoàn tất**, không tự là ước lượng RD nhân quả nếu có missing/censoring.

Truy vấn không suy ra được **nguyên nhân** mismatch hoặc thao túng chỉ từ tổng số; cần kiểm tra log và phiên bản quy tắc tại thời điểm phân bổ.

### 22.1. SQL kiểm tra lượng dồn score

~~~sql
-- Chẩn đoán score trong hai cửa sổ mỗi bên, không phải
-- kiểm định McCrary và không tự chứng minh thao túng.
SELECT
  CASE
    WHEN risk_score_before_assignment >= 58
     AND risk_score_before_assignment < 59 THEN '[58,59)'
    WHEN risk_score_before_assignment >= 59
     AND risk_score_before_assignment < 60 THEN '[59,60)'
    WHEN risk_score_before_assignment >= 60
     AND risk_score_before_assignment < 61 THEN '[60,61)'
    WHEN risk_score_before_assignment >= 61
     AND risk_score_before_assignment < 62 THEN '[61,62)'
  END AS score_bin,
  COUNT(*) AS n_listings,
  COUNT(DISTINCT listing_id) AS n_unique_listings
FROM listing_review_assignments
WHERE risk_score_before_assignment >= 58
  AND risk_score_before_assignment < 62
GROUP BY 1
ORDER BY 1;
~~~

Với running variable được làm tròn, nên đọc **score gốc chính xác** và biến `score_model_version` trước khi xem số bin. Nếu cutoff thay đổi theo thời gian hoặc nhóm địa bàn, không gộp các chính sách khác nhau vào một cutoff giả định cố định.

## 23. Kiểm định và khoảng tin cậy: tránh lạm dụng p-value

Hệ số jump `\hat\tau` là **ước lượng điểm**. Một báo cáo cần thêm **độ bất định** phù hợp, nhưng suy luận RDD có thách thức riêng:

1. **Bandwidth do dữ liệu gợi ý**: nếu dùng h tối ưu cho MSE rồi áp khoảng OLS thông thường mà không xét bias, độ phủ có thể lệch.
2. **Làm trơn hàm hai phía**: độ cong thực khác mô hình local linear gây bias, đặc biệt khi h lớn.
3. **Mass points**: nhiều tin có cùng score không tạo nhiều giá trị X độc lập; số score distinct hạn chế mức suy luận về giới hạn.
4. **Tương quan theo seller/tòa**: nếu nhiều tin cùng người đăng, SE độc lập theo listing có thể quá nhỏ.
5. **Multiple cutoffs/subgroups/outcomes**: nếu chọn kết quả thuận lợi sau khi nhìn dữ liệu, sai lầm loại I bị ảnh hưởng.
6. **Fuzzy RD**: tỷ số hai bước nhảy và first stage cần phương pháp suy luận phù hợp, đặc biệt khi `\Delta_D` nhỏ.

### 23.1. Robust bias-corrected inference

Trong phương pháp local polynomial RD hiện đại, người phân tích thường báo **ước lượng RD**, **bandwidth**, **kernel**, và **khoảng tin cậy/p-value được hiệu chỉnh thiên lệch phù hợp**. Không trộn **hệ số OLS thô** với p-value từ một đặc tả khác rồi khẳng định chúng cùng một estimand.

Nếu việc kiểm tra density hoặc covariate chỉ có p-value lớn, không được kết luận **“RDD đã vượt tất cả giả định”**. Rủi ro nhận dạng là vấn đề thiết kế, cần kết hợp định lượng với kiểm toán quy trình và hiểu biết nghiệp vụ.

### 23.2. Khi score bị thao túng có thể làm gì?

- **Dừng diễn giải sharp RD là nhân quả** cho tới khi xác định nguyên nhân.
- Kiểm tra phiên bản score trước thay đổi, sửa lỗi log nếu có bằng chứng.
- Thử donut/bandwidth theo giả định có cơ sở **như phân tích độ nhạy**, không phải cách cứu tự động.
- Xem thiết kế khác: ngẫu nhiên hóa trong một vùng cận ngưỡng, phased rollout có đối chứng hoặc một ngưỡng thực thi không thao túng được, nếu khả thi và hợp lệ.
- Nếu không có đối chứng đáng tin, **chỉ báo quan hệ mô tả** và nêu không thể nhận dạng tác động riêng của chính sách.

## 24. Báo cáo robustness và kiểm toán giả định

Một bảng minh họa trên **48 tin tự tạo**:

| Phân tích | Số tin | Giả định/thay đổi | Ước lượng jump | Cách đọc |
| --- | ---: | --- | ---: | --- |
| **Nhóm trên − dưới (thô)** | 48 | Không kiểm soát xu hướng score | **+2 giờ** | **Không phải RD effect** |
| **Local linear h=6** | 48 | Hai độ dốc tự do, trọng số đều | **−4 giờ** | Bước nhảy ở điểm 60 |
| **Local linear h=4** | 32 | Cửa sổ hẹp hơn | **−4 giờ** | Độ nhạy bandwidth minh họa |
| **Local linear h=2** | 16 | Chỉ 8 tin/phía | **−4 giờ** | Điểm ổn định nhưng n rất nhỏ |
| **Donut h=6** | 44 | Bỏ `|d|\le0,25` | **−4 giờ** | Ngoại suy từ xa hơn |
| **Placebo cutoff 57** | 16 | Vùng không chứa cutoff thật | **0 giờ** | Không thấy placebo jump |
| **Placebo cutoff 63** | 16 | Vùng không chứa cutoff thật | **0 giờ** | Không thấy placebo jump |
| **Placebo covariate `W` h=6** | 48 | Biến có trước treatment | **0 tháng** | Covariate tạo trơn tại 60 |
| **Near-cutoff score count** | 8 | 4 tin mỗi phía trong ±1 | **4 và 4** | Không phải kiểm định density chính thức |

**Các con số này được dựng để nhất quán về mặt số học**, không phải thành tích kiểm định của một hệ thống vận hành. Trong dữ liệu thật, một kết quả đổi dấu khi giảm h hoặc một covariate nền có bước nhảy lớn có thể khiến **kết luận nhân quả không đủ vững để sử dụng**; không nên chỉ lấy dòng thuận lợi.

### 24.1. Những trường nên lưu cùng mỗi kết quả

| Trường | Mục đích |
| --- | --- |
| `analysis_id` và `analysis_role` | PRIMARY, PRESPECIFIED_SENSITIVITY, EXPLORATORY |
| `cutoff, assignment_operator` | 60, `>=` hay `>` |
| `score_version, score_time` | Quy trình điểm trước treatment |
| `unit_id, grain` | listing hay seller/cluster |
| `bandwidth, kernel, polynomial_order` | Khả năng tái lập đặc tả |
| `n_left, n_right, n_unique_scores` | Hỗ trợ dữ liệu cục bộ |
| `fuzzy_first_stage` | Nếu treatment thực nhận không hoàn toàn theo rule |
| `tau_hat, effect_unit` | Bước nhảy và thang outcome |
| `ci_low, ci_high, p_value, inference_method` | Bất định và loại suy luận |
| `density_diagnostic, covariate_tests` | Dấu hiệu sorting/thiếu cân bằng |
| `donut_rule, placebo_cutoffs` | Các lựa chọn kiểm tra độ nhạy |
| `missing_status, data_as_of` | Tình trạng outcome và mốc chốt |
| `code_version, population_scope` | Tái lập và giới hạn kết luận |

## 25. Cách biến kết quả RD thành quyết định kinh doanh

Giả sử nền tảng dự kiến mở rộng hàng đợi ưu tiên nếu **giảm ít nhất 2 giờ kiểm duyệt** mà không tăng lỗi phê duyệt. Trên dữ liệu **giả định**, RD point estimate là **−4 giờ** tại score 60, nhưng điều đó **chưa đủ** để triển khai:

- **Độ tin cậy nhận dạng:** score có thể bị chỉnh để qua 60 không? Có chính sách khác cùng ngưỡng không?
- **Độ tin cậy thống kê:** sample sát ngưỡng đủ lớn và có đủ giá trị score khác nhau không? CI có loại trừ hiệu ứng quá nhỏ hoặc bất lợi không?
- **Phạm vi áp dụng:** chính sách sẽ mở rộng cho tin **xa cutoff** hay chỉ giữ gần 60? Local effect có thể không ngoại suy.
- **Tính ổn định hệ thống:** mở rộng ưu tiên có làm hàng đợi mất ý nghĩa hoặc tăng thời gian của nhóm đối chứng không? Có spillover do năng lực kiểm duyệt cố định không?
- **Guardrails:** tỷ lệ kiểm duyệt sai, khiếu nại, gian lận, chi phí nhân sự và trải nghiệm hai phía thị trường có thay đổi không?
- **Chất lượng outcome:** có nhiều tin chưa hoàn tất, mất timestamp hoặc hồ sơ bị hủy khác nhau giữa hai phía không?

Một bước hợp lý là **xác minh quy tắc score và khả năng manipulation, chạy phân tích thật với RD inference phù hợp, theo dõi guardrails và thiết kế một can thiệp bổ sung** nếu mục tiêu là ước lượng tác động trên toàn bộ tin.

### 25.1. Mẫu đoạn kết luận cho quản lý

> “Trong bộ dữ liệu **48 tin giả định** quanh ngưỡng rủi ro 60, so sánh trung bình thô cho thấy nhóm được ưu tiên có thời gian kiểm duyệt **cao hơn 2 giờ**; tuy nhiên, hồi quy gián đoạn tuyến tính cục bộ ước lượng **bước nhảy −4 giờ ngay tại ngưỡng** do xu hướng tăng thời gian theo điểm rủi ro. Ước lượng điểm không đổi trong ba bandwidth minh họa, song dữ liệu được tạo sẵn để có đường tuyến tính và số mẫu nhỏ; các kiểm tra tần suất và covariate trong ví dụ không đủ chứng minh ngưỡng thực tế không bị thao túng. Chỉ nên diễn giải hiệu ứng như tác động nhân quả **cục bộ** nếu xác minh được score trước phân bổ, không có sorting chính xác hoặc chính sách đồng thời, đo outcome đầy đủ và dùng suy luận phù hợp.”

**Không viết:** “Ưu tiên luôn làm nhanh mọi tin 4 giờ”, “không có manipulation vì p-value density lớn” hoặc “mọi tin có score cao phải được ưu tiên ngay”. Chúng vượt quá điều ví dụ và giả định RDD hỗ trợ.

## 26. Những lỗi phổ biến

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| So toàn bộ `X\ge60` với `X<60` rồi gọi là RDD | Trộn xu hướng theo score với bước nhảy | Ước lượng hai giới hạn **tại c**, local modeling |
| Dùng score cuối kỳ thay score lúc phân bổ | Score có thể là hậu quả treatment | Freeze `score_before_assignment`, lưu version |
| Quên dấu bằng trong rule `X\ge60` | Sai treatment của người đúng ngưỡng | Đối soát điều kiện triển khai và log |
| Gọi `D=Z` khi có override | Nhầm sharp và fuzzy RD | Kiểm tra treatment thực nhận và first stage |
| Dùng fuzzy RD để “sửa” score bị thao túng | Giả định liên tục vẫn có thể sai | Điều tra sorting, không tự nhận dạng |
| Cho rằng mọi covariate phải có mean bằng nhau toàn mẫu | RDD chỉ yêu cầu tính trơn cục bộ | Xem bước nhảy và cấu trúc gần cutoff |
| Chọn bandwidth có p nhỏ nhất | Specification searching/p-hacking | Chốt phương pháp chính, báo đầy đủ độ nhạy |
| Fit đa thức bậc rất cao trên toàn miền | Ngoại suy/dao động ở biên, bias | Ưu tiên local polynomial có cơ sở |
| Hồi quy một đường qua cả cutoff | Có thể làm mất hoặc méo bước nhảy | Cho phép intercept/slope riêng hai phía |
| Đếm số tin thay số người đăng khi gán theo seller | SE có thể quá nhỏ | Dùng unit và cluster phù hợp |
| Density test không bác bỏ → kết luận không manipulation | Thiếu power/score rời rạc | Kết hợp đồ thị, log và giả định |
| Density có jump → lập tức kết luận gian lận | Có thể do heaping, thay nguồn, thay scoring | Điều tra cơ chế và timestamps |
| Coi score nguyên/tròn như liên tục vô hạn | Ít mass points, RD giới hạn chưa được hỗ trợ | Báo số unique score và giả định ngoại suy |
| Thêm covariate hậu can thiệp làm “kiểm soát” | Selection/mediation bias | Chỉ dùng biến trước treatment nếu phù hợp |
| Loại mọi hồ sơ chưa hoàn tất | Selection theo outcome và score | Báo pending/censoring, xử lý đúng |
| Bước nhảy ở score = ATE toàn hệ thống | Sai phạm vi suy rộng | Diễn giải **tác động cục bộ tại cutoff** |
| Có nhiều ưu đãi cùng c nhưng quy riêng cho ưu tiên | Confounding do chính sách đồng thời | Định nghĩa treatment gói hoặc thiết kế tách |
| Đổi sang cutoff giả sau khi nhìn kết quả | Chọn lọc robustness | Định trước tập placebo và công bố đầy đủ |

## 27. Bài tập vận dụng

Các bài tập dùng **dữ liệu tổng hợp 48 tin** ở mục 6, trừ khi ghi rõ tình huống độc lập. Không gộp kịch bản fuzzy hay bảng tần suất bất thường vào 48 tin. Hãy tự giải trước khi mở đáp án.

### Bài 1 — Định nghĩa thiết kế RD

Viết **đơn vị**, running variable, cutoff, quy tắc sharp treatment, nhóm control, outcome, mốc thời gian và estimand cho hàng đợi ưu tiên. Nếu một tin có score đúng **60,00**, nó vào nhóm nào?

### Bài 2 — So thô với bước nhảy

Với 24 tin dưới ngưỡng mean **21 giờ** và 24 tin trên ngưỡng mean **23 giờ**, tính chênh trung bình T−C. Từ công thức `Y=24+d-4D+\varepsilon`, hãy tính hai giới hạn tại cutoff và bước nhảy. Tại sao chênh thô và bước nhảy khác dấu?

### Bài 3 — Tính điểm gần cutoff

Hai tin ở score **59,75** có outcome `22,75` và `24,75` giờ; hai tin ở **60,25** có `19,25` và `21,25` giờ. Tính chênh trung bình hai score và giải thích vì sao nó khác `\tau=-4` giờ.

### Bài 4 — Hệ số local linear

Cho mô hình `Y=\alpha+\tau D+\beta d+\gamma Dd+\varepsilon`. Trong dữ liệu dựng sẵn, các hệ số là bao nhiêu? Hệ số nào đại diện cho **bước nhảy cục bộ**? Nếu `\gamma\ne0` trong một bộ dữ liệu khác, chênh T−C ở `d=2` bằng gì?

### Bài 5 — Cửa sổ bandwidth

Với `-h\le d<h` và score cách nhau 0,5 điểm, mỗi score có hai tin, hãy tính tổng số tin và số tin mỗi bên cho `h=2,4,6`. Tại sao không chọn h chỉ theo p-value nhỏ nhất?

### Bài 6 — Cờ manipulation

Ở **bảng tần suất độc lập** mục 10.3, khoảng `[59;60)` có 26 tin và `[60;61)` có 92 tin. Đây là dấu hiệu gì? Nêu **ba nguyên nhân khả dĩ** và **ba loại log/dữ liệu** cần kiểm tra trước khi kết luận thao túng.

### Bài 7 — Placebo covariate

Trong bộ 48 tin, `W=12+0,5d+0,3\varepsilon`. Giới hạn kỳ vọng của `W` ở hai phía cutoff là bao nhiêu? Nếu một biến nền thật sự có jump lớn tại cutoff, nó cảnh báo điều gì? Có chứng minh tất cả assumptions sai chỉ từ một p-value không?

### Bài 8 — Fuzzy RD

Trong **tình huống fuzzy độc lập**, tỷ lệ nhận treatment nhảy từ 20% lên 70% tại ngưỡng; outcome trung bình nhảy `−2` giờ. Tính first stage và tỷ số fuzzy RD. Kết quả này thuộc nhóm compliers gần c hay ATE toàn bộ người dùng? Nêu ít nhất hai giả định bổ sung.

### Bài 9 — Donut

Với `h=6` có 48 tin, loại tất cả tin có `|X-60|\le0,25`. Còn bao nhiêu tin? Vì sao có thể giảm sorting gần cutoff nhưng cũng tăng ngoại suy?

### Bài 10 — Running variable rời rạc

Một hệ thống chỉ lưu `score=50,55,60,65,70`. Tại sao kiểm định mật độ McCrary liên tục và ước lượng giới hạn hai phía có thể không trực tiếp phù hợp? Hãy nêu hai thay đổi trong kế hoạch phân tích.

### Bài 11 — Chính sách đồng thời

Tại score 60, nền tảng vừa ưu tiên kiểm duyệt vừa gắn huy hiệu nổi bật. RDD phát hiện jump trong số liên hệ hợp lệ. Có thể kết luận jump do **riêng ưu tiên kiểm duyệt** không? Cần bổ sung thiết kế hoặc thay đổi estimand thế nào?

### Bài 12 — Tipping point của khuyến nghị

Giả sử muốn giảm ít nhất **2 giờ** và không tăng lỗi kiểm duyệt. Point estimate RD = **−4 giờ** trong dữ liệu đồ chơi. Kể ba điều cần biết trước khi nói chính sách đủ an toàn để mở rộng cho mọi score; nêu vì sao cận khoảng tin cậy và tác động ngoài vùng cutoff quan trọng.

### Bài 13 — Đúng/sai về điều kiện nhận dạng

Đánh giá và giải thích: (a) “Đối chứng trong RDD phải có score trung bình bằng treatment toàn mẫu”; (b) “Nếu density test p>0,05 thì chắc chắn không có sorting”; (c) “Nếu người đăng điều chỉnh score chính xác để qua ngưỡng theo nhu cầu kiểm duyệt, tính liên tục potential outcomes có thể bị đe dọa”; (d) “Fuzzy RD có thể áp dụng mà không cần đo treatment thực nhận”.

### Bài 14 — Viết kết luận cho quản lý

Viết 4–6 câu nêu **ngưỡng, unit, outcome, chênh thô, ước lượng RD cục bộ**, tình trạng **kiểm tra sorting**, một giới hạn của dữ liệu lưới hữu hạn và điều kiện trước khi khuyến nghị áp dụng.

<details>
<summary>Đáp án và hướng tự đối chiếu</summary>

**Bài 1:** Unit là một tin `listing_id` ở lần gửi kiểm duyệt đầu tiên; `X` là điểm rủi ro trước phân bổ; cutoff `c=60`, `D=1[X\ge60]` trong sharp RD; C là hàng thường; T là hàng ưu tiên; outcome là số giờ hoàn tất lượt kiểm duyệt đầu tiên; estimand là **chênh kỳ vọng potential outcomes tại score c**. Score **60,00** thuộc **T** vì dùng `>=`.

**Bài 2:** Chênh thô `23-21=+2` giờ. Giới hạn trái tại `d\to0^-` là **24 giờ**; giới hạn phải tại `d\to0^+` là **20 giờ**; RD jump **−4 giờ**. Nhóm trên ngưỡng có score trung bình **cao hơn 6 điểm** (`+3` so `−3`), vốn gắn với thêm **6 giờ**; sau trừ bước treatment `−4` giờ, chênh thô còn `+2` giờ.

**Bài 3:** Mean dưới score59,75 là `(22,75+24,75)/2=23,75`; mean trên score60,25 là `(19,25+21,25)/2=20,25`; chênh **−3,5 giờ**. Hai score cách nhau **0,5 điểm**, làm tăng outcome nền **+0,5 giờ**. Jump khi đưa hai phía về **cùng c** là **−4 giờ**.

**Bài 4:** `\alpha=24`, `\tau=-4`, `\beta=1` giờ/điểm, `\gamma=0`. `\tau` là chênh tại `d=0`; nếu có tương tác thì chênh tại `d=2` là `\tau+2\gamma`, không chỉ `\tau`.

**Bài 5:** `h=2`: **8 trái+8 phải=16**; `h=4`: **16+16=32**; `h=6`: **24+24=48**. Chọn cửa sổ theo p-value là hậu nghiệm và làm kết quả dễ lệch do chọn lọc. Cần phương pháp chính hợp lý, độ nhạy được công bố và số score distinct mỗi phía.

**Bài 6:** Có **dồn điểm/bunching** phía trên 60 đáng điều tra. Nguyên nhân có thể là người dùng chỉnh hồ sơ, nhân viên override, làm tròn score, đổi công thức hoặc thay nguồn đăng tin. Kiểm tra **score lịch sử/phiên bản**, **log sửa và gửi lại**, **assignment/override timestamps**, phân bố chính xác chưa làm tròn và completeness theo bin.

**Bài 7:** Tại `d=0`, kỳ vọng biến nền ở cả hai phía là **12 tháng**, jump **0**. Jump lớn trong biến trước can thiệp gợi ý sorting, scoring khác phiên bản, chính sách đồng thời hoặc lỗi dữ liệu. Một p-value đơn lẻ không xác minh toàn bộ giả định; cần quy trình và nhiều loại bằng chứng.

**Bài 8:** First stage `0,70-0,20=0,50`. Tỷ số `-2/0,5=-4` giờ. Dưới giả định phù hợp, đó là **hiệu ứng cục bộ trên compliers tại cutoff**, không phải ATE toàn bộ. Cần liên tục potential outcomes, first stage thực sự có, **exclusion restriction**, **monotonicity**, và không có sorting/chính sách đồng thời vi phạm nhận dạng.

**Bài 9:** Bỏ score 59,75 và 60,25, mỗi score hai tin, nên giữ **44/48 tin**. Donut có thể giảm ảnh hưởng của heaping/manipulation rất gần c nhưng buộc hai đường **ngoại suy xa hơn**; bản thân donut không đảm bảo loại hết sorting.

**Bài 10:** Score chỉ có **mass points cách xa**, không có dữ liệu tiến tùy ý sát 60; density test thiết kế cho running variable liên tục có thể sai xấp xỉ. Nên tìm score gốc trước làm tròn, đếm distinct scores, xem thiết kế local randomization/giả định dạng hàm phù hợp và phương pháp suy luận cho rời rạc; không áp McCrary máy móc.

**Bài 11:** Không thể tách riêng tác động của hàng ưu tiên khỏi huy hiệu nếu cả hai đổi tại cùng c và cùng ảnh hưởng outcome. Cần định nghĩa treatment là **gói ưu tiên+huy hiệu**, hoặc thiết kế bổ sung phân bổ tách từng thành phần (thí nghiệm, nhiều ngưỡng khác nhau có cơ sở, v.v.).

**Bài 12:** Cần biết (1) score có thể bị thao túng/mass points ra sao; (2) CI và cỡ mẫu/cụm có hỗ trợ mức giảm **ít nhất 2 giờ** hay không; (3) lỗi kiểm duyệt/guardrails và chính sách đồng thời; (4) tác động khi mở rộng ra score xa 60 và tải hàng đợi. Jump cục bộ −4 trong dữ liệu đồ chơi **không chứng minh** ATE toàn bộ hoặc an toàn vận hành.

**Bài 13:** (a) **Sai:** RDD so giới hạn **cục bộ**, không yêu cầu score trung bình T/C toàn mẫu bằng nhau. (b) **Sai:** không bác bỏ density test không chứng minh không sorting, nhất là khi power nhỏ/score rời rạc. (c) **Đúng:** khả năng sắp xếp chính xác theo cutoff gắn với đặc điểm tiềm ẩn có thể phá tính liên tục potential outcomes. (d) **Sai:** fuzzy RD cần đo **treatment thực nhận** để ước lượng bước nhảy first stage và diễn giải ratio.

**Bài 14:** Mẫu: “Một chính sách **giả định** chuyển tin có điểm rủi ro **≥60** vào hàng kiểm duyệt ưu tiên. Trên **48 tin giả định** có thời gian kiểm duyệt hoàn tất, so trung bình toàn vùng cho nhóm ưu tiên **cao hơn 2 giờ**, nhưng local linear RDD ước lượng **giảm 4 giờ ngay tại ngưỡng** do đã xét xu hướng theo score. Các cửa sổ h=2/4/6 và donut minh họa cho cùng point estimate, song bộ dữ liệu được tạo có chủ đích và score chỉ có 24 giá trị hữu hạn; kiểm tra tần suất không đủ để loại trừ manipulation thực tế. Cần kiểm toán log tính score, override, chính sách đồng thời và dùng suy luận cục bộ phù hợp cùng guardrails trước khi cân nhắc mở rộng.”

</details>

## 28. Checklist triển khai RDD có thể kiểm toán

- [ ] Đã xác định **câu hỏi kinh doanh, đơn vị, dân số, treatment, control, outcome, thời gian** và hiệu ứng cần ước lượng.
- [ ] Running variable là **điểm dùng để phân bổ, cố định trước treatment**, không phải bản cập nhật cuối kỳ.
- [ ] Cutoff, toán tử **`>=` hay `>`**, phiên bản chính sách và lịch hiệu lực được ghi rõ.
- [ ] Đã xác minh treatment thực nhận; phân biệt **sharp** với **fuzzy** và đo first stage nếu fuzzy.
- [ ] Outcome có **đơn vị**, trạng thái complete/pending/unknown/cancelled và chính sách censoring.
- [ ] Đã kiểm tra grain `listing_id` hoặc cluster, **bản ghi trùng** và quan hệ nhiều tin/nhà đăng.
- [ ] Không chỉ so hai nhóm toàn vùng rồi gọi là causal RD.
- [ ] Đã kiểm tra **đồ thị outcome theo X**, hai đường riêng và bước nhảy tại c.
- [ ] Đã xác định bandwidth chính, kernel, order và **phương pháp inference** trước khi chọn kết quả.
- [ ] Đã báo số quan sát và **số score distinct** từng phía cho mọi cửa sổ.
- [ ] Đã xem **mật độ/tần suất score, bunching, rounding và heaping** quanh cutoff.
- [ ] Đã kiểm tra log **sửa score, re-submit, override, phiên bản mô hình tính score**, thời điểm tạo score.
- [ ] Nếu dùng density test, đã đánh giá giả định **score liên tục**, mass points và power của kiểm định.
- [ ] Đã kiểm tra **covariates và negative-control outcomes trước treatment** tại c.
- [ ] Có **placebo cutoffs** hợp lý không cắt qua cutoff thật, công bố kết quả đầy đủ.
- [ ] Có **bandwidth sensitivity** và donut khi có căn cứ, không chọn cách có p-value đẹp nhất.
- [ ] Đã xác minh không có **chính sách khác cùng cutoff**, hoặc định nghĩa treatment là gói chính sách.
- [ ] Không điều chỉnh/lọc theo biến hậu treatment mà không có mục tiêu nhân quả và giả định riêng.
- [ ] Có xét **spillover/capacity effects** nếu ưu tiên tin này làm tin khác chậm đi.
- [ ] Nếu score rời rạc, đã xem **giới hạn nhận dạng và suy luận dành cho mass points**.
- [ ] Báo **jump, đơn vị, CI, phương pháp, h, n mỗi phía, giới hạn cục bộ và robustness**.
- [ ] Khuyến nghị không suy rộng cục bộ thành tác động toàn bộ score nếu thiếu giả định/bằng chứng.
- [ ] Đã kiểm tra guardrails và chi phí, có snapshot `data_as_of`, `code_version` và provenance của score.

## 29. Ghi nhớ

**Hồi quy gián đoạn** khai thác một **ngưỡng phân bổ đã biết** để so **hai giới hạn outcome ngay hai phía cutoff**. Trong **sharp RDD**, việc nhận treatment đổi hoàn toàn ở ngưỡng; trong **fuzzy RDD**, chỉ **xác suất nhận treatment** có bước nhảy và cần thêm giả định cùng first stage để diễn giải tỷ số bước nhảy. **Ước lượng RD là tác động cục bộ tại cutoff**, không mặc nhiên là ATE toàn bộ người dùng hoặc toàn bộ score.

Trong ví dụ **48 tin giả định** với cutoff 60, nhóm trên ngưỡng có **mean thời gian kiểm duyệt 23 giờ**, cao hơn nhóm dưới ngưỡng **21 giờ**. Nhưng local linear ước lượng **bước nhảy −4 giờ tại điểm 60**, vì điểm rủi ro cao vốn đi cùng thời gian kiểm duyệt dài hơn. Sự khác biệt giữa **chênh thô +2 giờ** và **jump −4 giờ** minh họa vì sao không được dùng so sánh nhóm đơn giản thay thế thiết kế nhân quả.

Kết quả chỉ đáng diễn giải nhân quả nếu **score được xác định trước phân bổ, các potential outcomes hợp lý là liên tục tại cutoff, không có sắp xếp chính xác gây mất tương đồng, không có can thiệp đồng thời chưa xử lý, outcome đáng tin và suy luận phù hợp với bandwidth, mass points và cấu trúc phụ thuộc**. Kiểm tra mật độ, covariate, placebo, donut và các phiên bản score giúp tìm **dấu hiệu rủi ro**, chứ không phải bộ máy tự động “chứng nhận” mọi giả định đúng.

Trong **DATA_ANALYTICS**, một nghiên cứu ngưỡng tốt đi từ **câu hỏi kinh doanh → quy tắc phân bổ → dữ liệu trước can thiệp → đối soát score và treatment → ước lượng jump cục bộ → kiểm tra manipulation/robustness → báo giới hạn và khuyến nghị có điều kiện**. Khi không thể bảo vệ các giả định nhận dạng, kết luận có trách nhiệm là **chưa đủ căn cứ nhân quả**, không phải chọn một p-value thuận ý để thay thế.
