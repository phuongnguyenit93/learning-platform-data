# Kiểm tra vùng chồng lấn trước khi ghép cặp bằng điểm xu hướng

## Mục tiêu học tập

Một nhóm phân tích muốn biết **gửi thông báo nhắc hoàn tất yêu cầu thuê** có làm tăng tỷ lệ đặt thuê trong bảy ngày hay không. Nhóm đã có dữ liệu những người **được gửi** và **không được gửi**, nhưng quyết định gửi không ngẫu nhiên: người có lịch sử hoạt động khác nhau có xác suất nhận thông báo khác nhau.

Một đề xuất thường gặp là: “Ước lượng **propensity score**, ghép mỗi người được gửi với một người không được gửi có score gần nhất, rồi so tỷ lệ đặt thuê.” Cách làm này **chưa đủ**. Nếu ở một vùng đặc điểm người dùng hầu như **không có nhóm đối chứng**, việc ghép cặp có thể phải chọn một người rất khác, ngoại suy, hoặc loại một phần đáng kể population. Ngay cả khi điểm xu hướng giữa các cặp rất gần, **những biến nền quan trọng vẫn có thể mất cân bằng**.

Bài học tập trung vào câu hỏi cần giải **trước khi tin kết quả propensity score matching (PSM)**:

> **Có vùng chồng lấn (overlap/common support) đủ tốt để so sánh treatment và control không; nếu có, ghép cặp xong các đặc điểm trước điều trị đã cân bằng chưa?**

Sau bài học, bạn có thể:

1. Định nghĩa **propensity score** `e(X)=P(T=1\mid X)`, phân biệt nó với xác suất chuyển đổi `P(Y=1\mid X)` và tác động nhân quả.
2. Giải thích **positivity** ở population, **common support** quan sát được trong mẫu và **empirical overlap** giữa hai phân phối propensity score.
3. Kiểm tra histogram/density, khoảng giá trị theo nhóm, đuôi phân phối, những người không có đối chứng gần và **khoảng cách theo logit**.
4. Xác định vùng hỗ trợ chung bằng một quy tắc minh bạch; tính số người bị loại và tác động tới **population/estimand**.
5. Thực hiện ghép cặp gần nhất **1:1 không hoàn lại**, có **caliper** và quy tắc ưu tiên đã định trước; hiểu tại sao thuật toán, thứ tự và giới hạn khoảng cách có thể đổi mẫu được ghép.
6. Dùng **standardized mean difference (SMD)** và bảng cân bằng để đánh giá các biến trước điều trị **cả trước và sau ghép cặp**.
7. Phát hiện tình huống **score rất gần nhưng covariate balance vẫn kém**, từ đó quyết định dừng, cải thiện thiết kế hoặc chuyển estimand.
8. Viết mã **Python/pandas** và **R** tái lập toàn bộ ví dụ, bao gồm kiểm thử cặp ghép, không lặp control, giữ đúng đơn vị và báo giới hạn.

Bài thuộc chương **Phân tích nhân quả nâng cao** trong **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. **Dữ liệu, điểm xu hướng, outcome và kết quả dưới đây hoàn toàn giả định để học tập**, không phải số liệu doanh nghiệp thực tế.

## 1. Phân biệt ba khái niệm: điều kiện nhận diện, vùng hỗ trợ, phép ghép cặp

### 1.1. Positivity là giả định về cơ hội nhận treatment

Gọi:

- `T_i=1` nếu người dùng `i` được chỉ định gửi thông báo tại thời điểm `t_0`; `T_i=0` nếu không gửi.
- `Y_i` là outcome quan sát: có ít nhất một đặt thuê hợp lệ trong **bảy ngày sau `t_0`**.
- `X_i` là vector các **biến nền đo trước `t_0`** được chọn vì vai trò trong cơ chế nhận treatment và outcome.
- `e(X_i)=P(T_i=1\mid X_i)` là **propensity score thật** theo cơ chế gán.
- `\hat e(X_i)` là **propensity score được ước lượng** từ dữ liệu/mô hình.

Với mục tiêu **ATE trên population** và tập biến `X` đã xác định, điều kiện positivity thường được viết:

\[
0<P(T=1\mid X=x)<1
\]

cho mọi giá trị `x` có xác suất dương trong population mục tiêu.

Điều này nói rằng ở mỗi kiểu người dùng quan trọng thuộc population, **cả gửi lẫn không gửi đều có thể xảy ra**. Nếu chính sách **luôn** gửi cho mọi người ở một nhóm, dữ liệu quan sát trong nhóm ấy không có đối chứng tương ứng; việc ngoại suy một outcome phản thực từ nhóm khác cần **giả định mới**, không phải một phép matching thần kỳ.

Đối với **ATT** — tác động trên những người thật sự nhận treatment — điều kiện cần cho việc ước lượng outcome phản thực của treated là: tại các `x` xuất hiện trong **nhóm treated**, phải có khả năng quan sát **control**, tức `P(T=0\mid X=x)>0`. Yêu cầu hỗ trợ có thể khác khi estimand đổi từ ATE sang ATT hoặc population overlap.

### 1.2. Common support là vùng có dữ liệu so sánh được

Trong dữ liệu mẫu, ta có thể quan sát:

- Khoảng `\hat e` của nhóm treated.
- Khoảng `\hat e` của nhóm control.
- Vùng mà **cả hai nhóm có quan sát** và mức độ phân phối đủ dày để so gần.

Một phép tính đơn giản là **giao hai khoảng min–max**:

\[
S_{\mathrm{range}}=
[\max(\min\hat e_1,\min\hat e_0),
\ \min(\max\hat e_1,\max\hat e_0)].
\]

Trong đó `\hat e_1` và `\hat e_0` là điểm xu hướng quan sát của treated/control.

**Cảnh báo:** Giao hai khoảng chỉ là **bước sàng lọc mô tả**. Nó không chứng minh positivity của population; một khoảng liên tục từ 0,2 đến 0,8 có thể vẫn có **rất ít control quanh 0,7**. Ta phải kiểm tra **mật độ, số lượng và khoảng cách cặp ghép** chứ không chỉ hai đầu mút.

### 1.3. Ghép cặp là thủ tục thiết kế mẫu đối chứng

**Propensity score matching (PSM)** cố gắng tìm người control có điểm xu hướng **gần** người treated. Một thiết kế điển hình quy định:

- Tỷ lệ ghép **1:1**, **1:k** hay biến đổi theo số control sẵn có.
- **Có hoàn lại** hay **không hoàn lại** đối chứng.
- Khoảng cách theo **`\hat e`**, **logit(`\hat e`)**, Mahalanobis hay phối hợp.
- **Caliper** — khoảng cách tối đa cho phép giữa hai người.
- Có bắt buộc ghép **exact** theo thị trường/nhóm thiết bị, hoặc dùng **common support** trước không.
- Thứ tự matching, giải quyết hòa, cách tối ưu toàn cục và người sẽ bị loại.

**Matching không tạo ra dữ liệu phản thực đã thiếu.** Nó chọn hoặc tái trọng số những quan sát có thể so sánh theo các biến đã đo; kết quả chỉ có thể mang diễn giải nhân quả dưới những giả định nhận diện phù hợp.

### 1.4. Ba lớp đánh giá không được bỏ qua

| Lớp | Câu hỏi | Nếu không đạt |
|---|---|---|
| **Design/identification** | Treatment, thời gian, `X`, estimand và no unmeasured confounding có hợp lý không? | Kết quả có thể chỉ là association dù ghép rất đẹp. |
| **Overlap/matchability** | Có đủ control gần các treated cần suy luận không? | Cần giới hạn population, đổi thiết kế, hoặc thu thêm dữ liệu. |
| **Balance sau ghép** | Các biến nền quan trọng có cân bằng đủ không, kể cả những biến không được score phản ánh tốt? | Không nên chấp nhận thiết kế chỉ vì score gần hoặc match rate cao. |

## 2. Ước lượng propensity score đúng vai trò

### 2.1. Score mô hình hóa cơ chế nhận thông báo, không phải đặt thuê

Một mô hình điểm xu hướng học:

\[
\hat e(X)=\widehat P(T=1\mid X).
\]

**Biến mục tiêu của mô hình propensity là `T`**, không phải `Y`. Ví dụ các đặc điểm trước khi gửi nhắc có thể gồm:

- Số phiên truy cập trong **bảy ngày trước `t_0`**.
- Số lần xem listing trước `t_0`.
- Loại thiết bị, kênh đăng ký, thị trường và loại nhu cầu thuê tại thời điểm `t_0`.
- Thời gian kể từ đăng ký, lịch sử booking trước `t_0`.
- Những biến nền khác được DAG/kiến thức nghiệp vụ chỉ ra là cần để xử lý confounding.

Không đưa vào mô hình propensity những biến chỉ phát sinh **sau treatment** như `opened_reminder`, số click sau nhắc, thời gian ở màn hình mới hoặc booking 7 ngày. Các biến này có thể là **mediator/descendant of treatment** và tạo post-treatment bias.

### 2.2. Propensity là balancing score khi được xác định đúng

Theo định lý propensity score, với propensity thật và những điều kiện thích hợp:

\[
T\perp X\mid e(X).
\]

Nói cách khác, nếu **score được xác định đúng**, trong cùng mức `e(X)` thì phân phối các biến nền `X` cân bằng giữa treated và control **ở mức population/theoretical**.

Nhưng thực hành chỉ có **`\hat e`**, mô hình có thể sai đặc tả, covariate thiếu, mẫu hữu hạn và caliper còn sai khác. Vì vậy:

> **Không được thay kiểm tra cân bằng thực tế bằng câu “tôi đã ghép theo propensity score rồi”.**

Với một mô hình propensity bỏ sót biến gây nhiễu, hai người có score giống nhau vẫn có thể rất khác về biến bị bỏ sót.

### 2.3. Mục tiêu học score không giống mục tiêu dự báo treatment thật tốt bằng mọi giá

Không chọn propensity model chỉ vì:

- **Accuracy/AUC** phân loại `T` cao.
- Pseudo-`R^2` cao.
- Mô hình dùng rất nhiều biến.
- Đầu ra gần 0 hoặc 1 làm dự báo treatment “rõ ràng”.

AUC rất cao đôi khi báo rằng **treatment và control quá dễ phân biệt**, tức **overlap kém**. Một model có AUC vừa phải vẫn có thể tạo cân bằng covariate tốt hơn khi dùng để matching. Cần kiểm tra **covariate balance** và hỗ trợ theo mục tiêu nhân quả, không tối ưu duy nhất độ chính xác phân loại.

Mô hình logistic là một lựa chọn phổ biến; có thể cân nhắc biến phi tuyến, interaction, splines hoặc thuật toán linh hoạt nếu hợp lý. Mục tiêu không phải “để score đẹp”, mà là tạo thiết kế so sánh **không bị nhiễu bởi các biến nền đã biết**, trong vùng có hỗ trợ.

### 2.4. DAG cho vai trò của những biến trước treatment

```mermaid
flowchart LR
    S["Phiên trước t0"] --> T["T: Được nhắc"]
    S --> Y["Y: Booking sau t0"]
    M["Thiết bị trước t0"] --> T
    M --> Y
    U["Yếu tố chưa đo U"] -.-> T
    U -.-> Y
    T --> Y
```

`X` có thể chứa **phiên trước `t_0` và thiết bị trước `t_0`**. Nếu chỉ dùng số phiên khi tạo score mà bỏ thiết bị, matched pairs có thể **lệch thiết bị**; chính ví dụ ở phần sau cố ý minh họa điều này.

Đường `T\leftarrow U\rightarrow Y` vẫn không bị chặn nếu `U` là confounder **chưa đo**, dù mọi biến có trong tập dữ liệu đều có SMD bằng 0.

## 3. Bộ dữ liệu giả định: 20 người, 10 treated và 10 control

### 3.1. Thiết kế dữ liệu

Mỗi dòng là **một người dùng đủ điều kiện** tại thời điểm `t_0`. Ta có:

| Biến | Định nghĩa và thời điểm |
|---|---|
| `user_id` | Khóa duy nhất của người dùng trong kỳ phân tích. |
| `treated` | `1` nếu được **chỉ định gửi thông báo**, `0` nếu không; **không ngẫu nhiên**. |
| `prior_sessions` | Số phiên trong cửa sổ trước `t_0`, được đo **trước treatment**. |
| `is_mobile` | `1` nếu thiết bị của người dùng tại `t_0` là mobile, `0` nếu không; là biến nền. |
| `e_hat` | Điểm xu hướng **giả định có sẵn** từ một mô hình ban đầu nhấn mạnh `prior_sessions`; chưa được chứng minh đặc tả đúng. |
| `booked_7d` | `1` nếu có booking hợp lệ trong bảy ngày sau `t_0`, ngược lại `0` với cửa sổ đã trưởng thành. |

**Quan trọng về tính tái lập:** Các giá trị `e_hat` được **ấn định để thực hành overlap/matching**, **không phải** kết quả chạy `glm()` hoặc `sklearn` trực tiếp từ 20 dòng. Chúng được xem như đầu ra của một propensity model giả định ở bước trước, có thể chưa xét đúng `is_mobile`. Bài không sử dụng chúng để khẳng định một model propensity thực tế đã được fit/calibrate tốt. Python và R sẽ **dùng chính bảng điểm đã cho**, không thay score bằng mô hình khác rồi mong ra cùng các cặp.

### 3.2. Dữ liệu chi tiết

| user_id | treated `T` | prior_sessions | is_mobile | `\hat e` | booked_7d |
|---|---:|---:|---:|---:|---:|
| T01 | 1 | 1 | 1 | **0,15** | 0 |
| T02 | 1 | 2 | 1 | **0,22** | 0 |
| T03 | 1 | 3 | 1 | **0,31** | 0 |
| T04 | 1 | 4 | 1 | **0,41** | 1 |
| T05 | 1 | 5 | 1 | **0,48** | 1 |
| T06 | 1 | 6 | 0 | **0,56** | 1 |
| T07 | 1 | 7 | 0 | **0,65** | 1 |
| T08 | 1 | 8 | 0 | **0,74** | 1 |
| T09 | 1 | 9 | 0 | **0,85** | 0 |
| T10 | 1 | 10 | 0 | **0,94** | 1 |
| C01 | 0 | 0 | 0 | **0,06** | 0 |
| C02 | 0 | 1 | 0 | **0,16** | 0 |
| C03 | 0 | 2 | 0 | **0,24** | 0 |
| C04 | 0 | 3 | 0 | **0,33** | 0 |
| C05 | 0 | 4 | 0 | **0,42** | 1 |
| C06 | 0 | 5 | 0 | **0,50** | 1 |
| C07 | 0 | 6 | 1 | **0,57** | 0 |
| C08 | 0 | 7 | 1 | **0,66** | 1 |
| C09 | 0 | 8 | 1 | **0,75** | 1 |
| C10 | 0 | 9 | 1 | **0,83** | 1 |

Trong thực tế, **trước khi mở cột `booked_7d` để so kết quả**, nên chốt thiết kế matching theo `T,X,\hat e` và kiểm tra cân bằng trên biến **trước treatment**. Bài hiển thị outcome để người học có thể tính lại các thống kê sau khi hoàn tất thiết kế.

### 3.3. Đối soát số người và outcome gốc

- **Treated:** 10 người, **6** người booking → `6/10=60\%`.
- **Control:** 10 người, **5** người booking → `5/10=50\%`.
- Chênh lệch **quan sát chưa điều chỉnh** là:

\[
\widehat\Delta_{\mathrm{raw}}
=0{,}60-0{,}50=\mathbf{+0{,}10=+10\text{ điểm phần trăm}}.
\]

**Chỉ là association trong mẫu** vì treatment không được phân ngẫu nhiên. Mục đích tiếp theo là kiểm tra **có thể hình thành các nhóm tương đồng để so sánh hay không**, chứ không mặc nhiên xem chênh lệch thô là tác động.

## 4. Kiểm tra overlap theo điểm xu hướng

### 4.1. Xác định hai khoảng score quan sát

Nhóm treated:

\[
\hat e_T\in[0{,}15;\,0{,}94].
\]

Nhóm control:

\[
\hat e_C\in[0{,}06;\,0{,}83].
\]

Giao hai khoảng min–max:

\[
S_{\mathrm{range}}
=[\max(0{,}15,0{,}06),
\min(0{,}94,0{,}83)]
=\boxed{[0{,}15;\,0{,}83]}.
\]

Với quy tắc **giữ cả hai đầu mút**:

- Treated **T09** có score 0,85 và **T10** có score 0,94 → **ngoài common support theo min–max**.
- Control **C01** có score 0,06 → ngoài vùng.
- **8 treated còn lại** T01–T08 và **9 control còn lại** C02–C10 nằm trong vùng.

| Trạng thái sau sàng lọc min–max | Treated | Control | Tổng |
|---|---:|---:|---:|
| Ban đầu | **10** | **10** | **20** |
| Ngoài `[0,15;0,83]` | **2** | **1** | **3** |
| Trong `[0,15;0,83]` | **8** | **9** | **17** |

**Tỷ lệ giữ theo nhóm:** treated `8/10=80\%`; control `9/10=90\%`. Báo cả **số người và phần trăm**, không chỉ một câu “đã lọc outlier”.

### 4.2. Vì sao cắt theo min–max không phải quy tắc duy nhất?

Trong bảng, T09=0,85 nằm **ngoài** vùng min–max vì control cao nhất chỉ 0,83, dù **khoảng cách tới C10 là 0,02**. Một phương án **caliper matching trực tiếp** có thể vẫn xem cặp ấy là gần theo score.

Điều này nhắc rằng:

1. **Trimming min–max**, **caliper** và **điều kiện positivity của population** là ba khái niệm **không tương đương**.
2. Loại T09 trước là **quy tắc thiết kế được lựa chọn**, không phải bằng chứng T09 “không bao giờ có đối chứng”.
3. Nếu dùng quy tắc khác, **số người giữ lại, các cặp, estimand và kết quả** có thể khác.

Trong bài, ta **chủ động chọn** sàng lọc min–max **trước** matching để minh họa các bước một cách rõ ràng. Với nghiên cứu thật, cần chọn quy tắc dựa trên mục tiêu suy luận, sự thưa thớt ở đuôi, bối cảnh và phân tích độ nhạy, thay vì dựa vào kết quả outcome sau ghép.

### 4.3. Kiểm tra phân phối và độ dày, không chỉ min/max

Những nội dung nên xem:

- Histogram/density `\hat e` của treated và control trên **cùng trục 0–1**, có thể bổ sung rug plot để thấy từng điểm.
- Đuôi gần **0 hoặc 1**; một số người có xác suất nhận treatment gần như chắc chắn hoặc gần như bằng không.
- Số control khả dụng **quanh từng treated**, không chỉ có một control ở đầu khoảng.
- Nếu nhiều người treated cùng cần một control, matching **không hoàn lại** có thể thiếu đối chứng dù mỗi người có một score tương đối gần control nào đó.
- Biến nền **`X`** và các tổ hợp quan trọng: cùng score gần nhau có thực sự đại diện cho người dùng tương đồng?
- Định nghĩa population/ATT hay ATE; ai bị loại và đối tượng cuối cùng là ai.

**Không có ngưỡng chung** “điểm từ 0,1 đến 0,9 là overlap đủ tốt”. Một tỷ lệ control rất nhỏ trong khoảng này vẫn có thể gây **practical positivity violation**.

### 4.4. Khi phân phối score không chồng lấn

Ví dụ cực đoan độc lập với bảng chính:

- Mọi treated có `\hat e\in[0{,}85;0{,}99]`.
- Mọi control có `\hat e\in[0{,}01;0{,}15]`.

Hai khoảng **không giao nhau**. Ghép nearest neighbor vẫn có thể tìm một control “gần nhất” nhưng khoảng cách **rất lớn**, làm so sánh phụ thuộc mạnh vào **ngoại suy**. Cần cân nhắc thu thêm đối chứng phù hợp, thay đổi thiết kế hoặc **không ước lượng hiệu ứng cho population đang xét** từ dữ liệu này.

Không được biến thiếu overlap thành câu “cứ chọn k gần nhất rồi tăng số match đến đủ n”.

## 5. Matching 1:1 có caliper: cách thực hiện và giới hạn

### 5.1. Thiết kế minh họa đã chốt

Sau khi giữ điểm trong `[0{,}15;0{,}83]`:

1. Xét **treated theo thứ tự score tăng dần**.
2. Với mỗi treated, tìm **control chưa dùng** có `|\hat e_T-\hat e_C|` nhỏ nhất.
3. Nếu khoảng cách nhỏ nhất **không quá 0,025 trên thang xác suất** thì chấp nhận cặp.
4. Nếu không có control trong caliper thì treated **không ghép được**.
5. Mỗi control được dùng **tối đa một lần** (matching 1:1 **không hoàn lại**).
6. Nếu hòa khoảng cách, ưu tiên `e_hat` nhỏ hơn rồi `user_id` theo thứ tự chữ cái; đây là **quy tắc tái lập**, không phải phương pháp tối ưu toàn cục.

**Caliper `0,025` ở đây là lựa chọn sư phạm**, không phải mức tối ưu hoặc khuyến nghị mặc định cho mọi nghiên cứu. Chênh lệch score 0,025 = **2,5 điểm phần trăm về xác suất nhận treatment theo mô hình**, **không phải** chênh lệch 2,5 pp của outcome.

### 5.2. Kết quả ghép đúng theo quy tắc

| Cặp | Treated, score | Control, score | `|\hat e_T-\hat e_C|` | Trong caliper? |
|---|---|---|---:|---|
| 1 | T01 — 0,15 | C02 — 0,16 | **0,01** | Có |
| 2 | T02 — 0,22 | C03 — 0,24 | **0,02** | Có |
| 3 | T03 — 0,31 | C04 — 0,33 | **0,02** | Có |
| 4 | T04 — 0,41 | C05 — 0,42 | **0,01** | Có |
| 5 | T05 — 0,48 | C06 — 0,50 | **0,02** | Có |
| 6 | T06 — 0,56 | C07 — 0,57 | **0,01** | Có |
| 7 | T07 — 0,65 | C08 — 0,66 | **0,01** | Có |
| 8 | T08 — 0,74 | C09 — 0,75 | **0,01** | Có |

Kết quả:

- **8/8 treated đủ support được ghép**, tương đương **8/10=80% treated gốc**.
- Sử dụng **8 control**, không dùng lại người nào.
- **C10** nằm trong common support nhưng **không được ghép** do không có treated còn phù hợp/thuật toán đã hoàn tất.
- Chênh lệch score lớn nhất trong cặp là **0,02**, nhỏ hơn caliper **0,025**.
- Chênh lệch score trung bình:

\[
\frac{5\times0{,}01+3\times0{,}02}{8}
=\frac{0{,}11}{8}
=\mathbf{0{,}01375}.
\]

**Đây là “ghép thành công theo distance rule”, chưa phải “thiết kế nhân quả thành công”.** Phải kiểm tra cân bằng của **các covariate `X`** và điều kiện nhận diện.

### 5.3. Nếu thay caliper thì sao?

Với cùng vùng support, thứ tự greedy và **caliper `0,015`** trên `\hat e`:

- Giữ cặp có khoảng cách **0,01**: T01–C02, T04–C05, T06–C07, T07–C08, T08–C09.
- Những cặp có khoảng cách **0,02** không đạt caliper.
- Còn **5 cặp** (5 treated), tương đương **50% treated gốc**.

Caliper hẹp hơn có thể giúp các cặp gần nhau hơn theo score nhưng **giảm số người có thể suy luận** và chưa chắc cải thiện **mọi covariate**. Tương tự, caliper rộng hơn có thể giữ thêm người nhưng chấp nhận những cặp kém tương đồng.

**Không chọn caliper bằng cách thử hàng loạt giá trị rồi lấy caliper cho kết quả booking thuận lợi nhất.** Có thể dùng cân bằng trên biến **trước treatment**, tỷ lệ giữ mẫu và mục tiêu suy luận để thiết kế; nên chốt thiết kế trước khi xem outcome.

### 5.4. Vì sao có người dùng logit propensity?

Logit của score:

\[
\operatorname{logit}(\hat e)
=\log\frac{\hat e}{1-\hat e}.
\]

Cùng độ chênh `0{,}02` trên thang xác suất có thể tương ứng **khoảng cách log-odds khác nhau** ở vùng giữa và vùng sát 0/1. Một thực hành thường gặp là caliper khoảng **0,2 lần độ lệch chuẩn của logit propensity** trong một số thiết kế; đây là **heuristic**, không phải định luật hoặc bảo đảm balance.

Điều quan trọng là ghi:

- Caliper dùng **thang score hay logit**.
- Độ lệch chuẩn và tập dữ liệu nào dùng để xác định caliper nếu scale theo SD.
- Matching **optimal** hay **greedy**, hoàn lại hay không, thứ tự và tie-break.
- Mục tiêu giữ lại bao nhiêu treated và **các kiểm tra balance** sau ghép.

Đổi từ score sang logit mà vẫn dùng cùng con số **0,025** là đổi **ý nghĩa ngưỡng**.

## 6. Kiểm tra covariate balance: điểm gần nhau chưa đủ

### 6.1. Standardized mean difference (SMD)

Với biến nền liên tục `X` ở hai nhóm treated/control:

\[
\operatorname{SMD}(X)
=\frac{\bar X_T-\bar X_C}
{\sqrt{(s_T^2+s_C^2)/2}}.
\]

Trong đó `s_T^2,s_C^2` là phương sai trong từng nhóm theo quy ước đã công bố. Dấu dương nghĩa mean treated cao hơn; khi đánh giá mức độ lệch thường xét `|\operatorname{SMD}|`.

Với biến nhị phân và tỷ lệ `p_T,p_C`, dùng cách chuẩn hóa minh họa:

\[
\operatorname{SMD}_{binary}
=\frac{p_T-p_C}
{\sqrt{\{p_T(1-p_T)+p_C(1-p_C)\}/2}}.
\]

Có tài liệu/phần mềm dùng **mẫu số tham chiếu cố định từ dữ liệu trước matching** khi so SMD trước/sau; có phần mềm cập nhật theo dữ liệu sau. Vì vậy, **không so SMD từ hai công cụ nếu chưa kiểm tra định nghĩa mẫu số**. Trong phần số học dưới đây, ta tính lại pooled spread **trên tập đang xét ở từng giai đoạn**, để có thể kiểm tra bằng tay.

Nếu mẫu số chuẩn hóa bằng 0, không được âm thầm chia cho 0; cần ghi biến hằng hoặc khác biệt hoàn toàn, và xử lý theo quy ước kiểm tra balance.

### 6.2. Cân bằng `prior_sessions` trước ghép

Trong bảng:

- Treated có `prior_sessions=1,2,\ldots,10` → mean **5,5**.
- Control có `prior_sessions=0,1,\ldots,9` → mean **4,5**.
- Hai dãy có phương sai mẫu bằng `55/6\approx9{,}167`, SD khoảng **3,028**.

\[
SMD_{\mathrm{sessions,pre}}
=\frac{5{,}5-4{,}5}{\sqrt{55/6}}
\approx\mathbf{+0{,}330}.
\]

Sau ghép:

- Treated T01–T08 có sessions **1–8**.
- Control C02–C09 cũng có sessions **1–8**.

Vì hai mean bằng nhau (**4,5**), `SMD_{\mathrm{sessions,post}}=\mathbf{0}`.

Với **biến số phiên**, matching đã cải thiện cân bằng rất rõ trong bộ minh họa.

### 6.3. Nhưng cân bằng `is_mobile` trở nên tệ hơn

Trước matching:

- Treated mobile = **5/10=50%**.
- Control mobile = **4/10=40%**.

\[
SMD_{\mathrm{mobile,pre}}
=\frac{0{,}5-0{,}4}
{\sqrt{\{0{,}5(0{,}5)+0{,}4(0{,}6)\}/2}}
=\frac{0{,}1}{\sqrt{0{,}245}}
\approx\mathbf{+0{,}202}.
\]

Sau matching theo score:

- Treated T01–T08 có **5 người mobile trên 8** → **62,5%**.
- Control C02–C09 có **3 người mobile trên 8** → **37,5%**.

\[
SMD_{\mathrm{mobile,post}}
=\frac{0{,}625-0{,}375}
{\sqrt{\{0{,}625(0{,}375)+0{,}375(0{,}625)\}/2}}.
\]

\[
=\frac{0{,}25}{\sqrt{0{,}234375}}
\approx\boxed{\mathbf{+0{,}516}}.
\]

**Đây là phát hiện chính của bài:** dù tám cặp có khoảng cách propensity chỉ **0,01–0,02** và sessions cân bằng hoàn toàn, **thiết bị vẫn mất cân bằng đáng kể**, thậm chí **tệ hơn trước**.

### 6.4. Bảng chẩn đoán tổng hợp

| Biến trước `t_0` | Trước: treated | Trước: control | SMD trước | Sau: treated | Sau: control | SMD sau |
|---|---:|---:|---:|---:|---:|---:|
| **prior_sessions**, trung bình | **5,5** | **4,5** | **+0,330** | **4,5** | **4,5** | **0,000** |
| **is_mobile**, tỷ lệ | **50,0%** | **40,0%** | **+0,202** | **62,5%** | **37,5%** | **+0,516** |

Một số dự án dùng ngưỡng kinh nghiệm `|SMD|<0{,}1` để gắn cờ “cân bằng tương đối tốt”; ngưỡng này **không phổ quát** và **không chứng minh không còn bias**. Với `is_mobile` ở mức **0,516**, có lý do rõ ràng để **không chấp nhận thiết kế hiện tại là đủ cân bằng** nếu mobile là biến nền quan trọng.

**Vấn đề không chỉ là một p-value “chưa có ý nghĩa” của biến mobile.** Kiểm định chênh lệch baseline dễ phụ thuộc cỡ mẫu và có thể đánh giá sai trong mẫu ghép. SMD giúp mô tả **độ lớn mất cân bằng**; cần xem thêm phân phối, biến tương tác và hiểu biết nghiệp vụ.

### 6.5. Vì sao điều này có thể xảy ra?

Trong dữ liệu:

- Treated có số phiên thấp (T01–T05) **đều mobile**, nhưng control ở các mức phiên tương ứng (C02–C06) **đều non-mobile**.
- Treated số phiên cao (T06–T08) **non-mobile**, còn control tương ứng (C07–C09) **mobile**.

Điều đó cho thấy **score gần nhau không đồng nghĩa giống nhau về thiết bị**. Bảng `\hat e` ban đầu có thể bỏ sót vai trò của thiết bị, mô hình bị sai hoặc dữ liệu thiếu overlap trên **tổ hợp** phiên × thiết bị.

Với một số tổ hợp `(prior_sessions,is_mobile)` trong 20 người, **không có control quan sát đúng cùng tổ hợp**. Điều này không chứng minh population thật vi phạm positivity tại mọi tổ hợp — mẫu rất nhỏ — nhưng là **cảnh báo mạnh về hỗ trợ dữ liệu thực tế**. Không nên thay xác minh bằng câu “mọi người đều nằm trong `[0,15;0,83]` nên không còn confounding”.

### 6.6. Phải kiểm tra tất cả covariate quan trọng

Ngoài mean và tỷ lệ, bảng balance nên xét:

- **SMD trước/sau** cho mỗi biến nền quan trọng và mức của categorical variables.
- **Variance ratio**, khác biệt phân phối, quantile và ECDF cho biến liên tục.
- Những **tương tác/cấu trúc phi tuyến** quan trọng theo DAG, ví dụ số phiên × thiết bị.
- Số treated/control theo tầng, đặc biệt vùng `\hat e` rất thấp/cao.
- Balance ở cấp **population mục tiêu của estimand**, không chỉ trung bình toàn bộ.
- Các biến định nghĩa điều kiện eligibility và thời điểm `t_0`.

Nếu một số biến còn mất cân bằng, nên **xem lại mô hình propensity, cấu trúc match, exact matching theo biến nền quan trọng hoặc population đích**; không chạy thẳng kiểm định outcome để tìm cách “cứu” kết quả.

## 7. Có nên báo kết quả booking sau matching không?

### 7.1. Tính toán mô tả khi đã có tám cặp

Trong tám người treated được ghép:

- T01–T08 có **5 booking/8 người = 62,5%**.
- Đối chứng C02–C09 có **4 booking/8 người = 50,0%**.

Hiệu số trong mẫu ghép:

\[
\widehat\Delta_{\mathrm{matched,observed}}
=\frac58-\frac48
=\boxed{\mathbf{+0{,}125=+12{,}5\text{ pp}}}.
\]

Với matching 1:1 không hoàn lại, mỗi cặp có cùng trọng số, hiệu số này cũng bằng trung bình của **tám chênh lệch outcome theo cặp**.

So với chênh lệch gộp ban đầu `+10` pp, số sau matching là `+12{,}5` pp. Nhưng **không được kết luận matching làm “tác động tăng 2,5 pp”**: ta đã **đổi tập người dùng**, chọn người dựa vào `\hat e` và còn mất cân bằng mobile.

### 7.2. Không được gọi ngay đây là ATT

Trong mô hình nhân quả:

\[
\operatorname{ATT}
=E[Y(1)-Y(0)\mid T=1].
\]

Khi đã loại T09/T10 và giữ tám treated, estimand khả dĩ **không còn là ATT của toàn bộ 10 treated**. Nếu có nhận diện phù hợp, kết quả hướng tới **ATT trên nhóm treated được giữ trong vùng support và được ghép**, hoặc một estimand overlap khác phụ thuộc quy tắc thiết kế.

Nhưng trong ví dụ, `is_mobile` **chưa cân bằng** và có thể còn confounder chưa đo. Vì vậy **+12,5 pp chỉ được trình bày như mô tả của mẫu ghép**, **không phải ước lượng nhân quả đáng tin**.

### 7.3. Nếu matching loại nhiều treated thì báo thế nào?

Một báo cáo phải công khai:

- Số treated **ban đầu**, **trong support**, **ghép được**, **không ghép được**.
- Đặc điểm **những người bị loại** so với những người giữ lại.
- Chênh lệch phân phối covariates trước/sau và ngưỡng cân bằng.
- Population/estimand **đã thay đổi hay chưa**.
- Các khu vực chưa đủ control và không thể suy rộng.

Không thể gọi kết quả chỉ trên nhóm dễ ghép là “tác động cho toàn bộ thị trường” nếu những người khó ghép khác đáng kể về ý định thuê, địa lý hoặc giá trị đơn.

### 7.4. Uncertainty phải phù hợp với cấu trúc cặp

Sau matching, các outcome trong cặp được dùng như **một thiết kế có ghép**, không phải 16 quan sát hoàn toàn tự do. Một sai số chuẩn thông thường cho hai mẫu độc lập có thể không phù hợp.

Tùy estimator, có thể cần:

- Phương pháp suy luận cho **matched pairs** hoặc theo thiết kế.
- Xử lý **control tái sử dụng** nếu matching có hoàn lại.
- Robust/cluster-robust variance hoặc phương pháp thích hợp với cấu trúc ghép.
- Phương pháp variance cho **nearest-neighbor matching** có tính đến việc ghép được ước lượng.
- Bootstrap theo đúng đơn vị thiết kế và thủ tục; bootstrap naïve không được bảo đảm đúng cho mọi estimator nearest-neighbor không trơn.

**Bài học chưa chạy Content QA chuyên môn hay xây CI chính thức cho tám cặp.** Với tám cặp và mất cân bằng mobile, việc in p-value có thể tạo cảm giác chính xác giả. Bước đúng là sửa **thiết kế**, không phải tìm kiểm định cho con số +12,5 pp.

## 8. Quy trình thực hành: thiết kế trước, outcome sau

### 8.1. Trình tự đề xuất

1. **Định nghĩa câu hỏi và estimand.** ATE toàn population, ATT trên treated, hay tác động trên nhóm overlap?
2. **Chốt treatment và mốc `t_0`.** Chỉ định gửi, thực nhận hay mở thông báo? Outcome bảy ngày tính từ mốc nào?
3. **Làm dữ liệu đúng grain.** Một người/một thời điểm gán, bản ghi trùng, delayed events, eligibility và missing.
4. **Lập DAG.** Xác định biến trước treatment ảnh hưởng treatment và outcome; tránh mediator/collider.
5. **Ước lượng `\hat e(X)`** từ `T` và các biến nền thích hợp; tránh `Y` hoặc biến sau treatment làm input.
6. **Chẩn đoán overlap trước matching.** Xem phân phối, đuôi, số control theo vùng và phương án positivity/trim.
7. **Chốt thiết kế matching.** Đơn vị, tỷ lệ, caliper/thang đo, hoàn lại hay không, exact constraints, thuật toán.
8. **Ghép mà không xem outcome.** Ghi người bị loại, cặp được tạo, khoảng cách và tỷ lệ giữ.
9. **Kiểm tra balance.** SMD, variance ratio, ECDF, interaction và hỗ trợ theo nhóm; nếu kém thì **xem lại thiết kế** dựa trên biến nền.
10. **Chỉ khi thiết kế đủ chấp nhận được**, mở outcome, ước lượng đúng estimand và uncertainty theo cấu trúc matching.
11. **Báo sensitivity analysis.** Caliper, replacement, propensity model, population, covariate sets, khả năng confounding chưa đo.
12. **Khuyến nghị thận trọng**, không biến association thành causal chỉ vì dùng PSM.

```mermaid
flowchart TD
    A["Câu hỏi + estimand + thời điểm t0"] --> B["DAG + chỉ covariate trước treatment"]
    B --> C["Ước lượng propensity score e(X)"]
    C --> D["Kiểm tra overlap/common support"]
    D --> E{"Có control đủ gần cho population mục tiêu?"}
    E -->|Không| F["Đổi estimand / thu thêm dữ liệu / thiết kế khác"]
    E -->|Có| G["Chốt thuật toán, caliper, replacement"]
    G --> H["Ghép cặp, CHƯA xem outcome"]
    H --> I["SMD + phân phối X + tương tác"]
    I --> J{"Balance chấp nhận được?"}
    J -->|Không| K["Cải thiện mô hình/matching hoặc giới hạn suy luận"]
    K --> D
    J -->|Có| L["Ước lượng outcome + uncertainty đúng thiết kế"]
    L --> M["Báo kết quả, population, hạn chế"]
```

### 8.2. Tại sao không dùng outcome khi chọn caliper?

Nếu chạy matching với caliper 0,01; 0,02; 0,05 rồi chọn giá trị làm hiệu số booking lớn nhất hoặc p-value nhỏ nhất, thì **quy trình thiết kế phụ thuộc vào kết quả nghiên cứu**. Điều này có thể gây **selection bias/cherry-picking** và làm độ bất định công bố không phản ánh các lần thử thiết kế.

Có thể cải thiện score/matching dựa trên:

- Các **covariate trước treatment** và vai trò trong DAG.
- Overlap và chất lượng các cặp.
- Tỷ lệ giữ mẫu so với estimand mong muốn.
- Quy tắc đã được ghi lại và có lý do.

**Không** tối ưu thiết kế bằng outcome rồi trình bày như phân tích xác nhận duy nhất.

## 9. Khi overlap kém: lựa chọn phương pháp và estimand

### 9.1. Đổi population đích có nghĩa là đổi câu hỏi

Với ATE:

\[
\operatorname{ATE}
=E[Y(1)-Y(0)].
\]

Với ATT:

\[
\operatorname{ATT}
=E[Y(1)-Y(0)\mid T=1].
\]

Nếu chỉ giữ một vùng hỗ trợ `S`:

\[
\operatorname{ATT}_{S}
=E[Y(1)-Y(0)\mid T=1,X\in S].
\]

Và nếu chỉ một phần treated trong `S` ghép được theo caliper/thuật toán, đối tượng thực tế **còn có thể hẹp hơn**.

Không coi `ATT_S` là `ATT` của mọi treated. Nếu nhóm bị loại có nhu cầu thuê cao, tần suất hoạt động lớn hoặc khu vực khác, mức hiệu ứng trên nhóm giữ lại **không tự suy rộng** sang nhóm bị loại.

### 9.2. Matching có hoàn lại

**Matching with replacement** cho phép một control được ghép nhiều treated. Phương án này có thể tăng khả năng ghép khi ít control phù hợp, nhưng:

- Một số control mang **trọng số rất lớn**.
- Độ bất định phải phản ánh **tái sử dụng control**.
- Nếu chỉ có một control cho một nhóm treated rất khác nhau, vẫn không thể bảo đảm balance.

**Không hoàn lại** như bài học đơn giản hơn về việc đếm cặp, nhưng kết quả phụ thuộc **thứ tự greedy** nếu không dùng optimal matching.

### 9.3. Optimal matching, exact matching và Mahalanobis

- **Optimal matching** chọn tổ hợp cặp để tối ưu tổng khoảng cách theo tiêu chí được định nghĩa; có thể cho cặp khác greedy.
- **Exact matching** theo biến quan trọng như thị trường hoặc thiết bị có thể tránh ghép những người khó so trực tiếp; nếu không còn control trong từng lớp, sẽ **loại mẫu hoặc không thể ghép**.
- **Mahalanobis matching trong một propensity caliper** có thể giúp ghép gần hơn trên các covariate quan trọng khi score gần nhau, nhưng vẫn cần kiểm tra balance.
- **Coarsened exact matching** hoặc stratification có thể hữu ích khi exact theo giá trị liên tục không khả thi.

**Đặc biệt trong dữ liệu toy:** exact matching đồng thời theo **`prior_sessions` và `is_mobile`** sẽ gặp thiếu quan sát ở nhiều tổ hợp. Đây là **thông tin thiết kế hữu ích**, không phải lỗi thuật toán cần che đi bằng cách nới caliper vô hạn.

### 9.4. Overlap weighting

Một lựa chọn thay matching có thể là **overlap weights**:

\[
w_i=
\begin{cases}
1-\hat e(X_i),&T_i=1,\\
\hat e(X_i),&T_i=0.
\end{cases}
\]

Khi propensity đúng và các điều kiện nhận diện phù hợp, loại trọng số này nhấn mạnh nơi **cả hai phương án đều có khả năng được gán**, thường hướng tới **average treatment effect in overlap population (ATO)**, **không phải ATE/ATT tự động**.

Với những người `\hat e≈0{,}99` ở treated, trọng số overlap `1-\hat e≈0{,}01` rất nhỏ, nên họ ít ảnh hưởng hơn trong estimand overlap. **Điểm đổi chác:** khả năng so sánh tốt hơn ở vùng overlap nhưng **population đích khác**.

### 9.5. IPW có thể nổ trọng số khi positivity kém

Inverse probability weighting cho ATE thường dùng:

\[
w_i^{ATE}
=\frac{T_i}{\hat e(X_i)}
+\frac{1-T_i}{1-\hat e(X_i)}.
\]

Nếu một control có `\hat e=0{,}99` thì trọng số `1/(1-0{,}99)=100`; nếu một treated có `\hat e=0{,}01` thì trọng số cũng bằng 100. Một vài người có thể chi phối estimator, variance cao và độ nhạy lớn.

Trimming/capping weights hoặc overlap weighting có thể giảm sự bất ổn, nhưng **thay đổi estimator, bias/variance và có thể thay estimand**. Cần báo sự thay đổi thay vì mặc nhiên xem đây là “làm sạch outlier”.

### 9.6. Khi nào nên dừng suy luận?

Có thể cần nói **“dữ liệu hiện có không hỗ trợ ước lượng nhân quả cho population này”** nếu:

- Không có control cho một nhóm treated quan trọng.
- Balance không đạt dù đã thử các thiết kế hợp lý trên covariate nền.
- Outcome hoặc mốc thời gian đo khác nhau giữa treatment/control.
- Có confounding chưa đo nghiêm trọng và không có thiết kế khác để xử lý.
- Chỉ giữ được nhóm quá nhỏ hoặc quá khác population cần quyết định.

**Báo giới hạn trung thực có giá trị hơn đưa ra một con số causal effect dựa trên ngoại suy không thể kiểm chứng.**

## 10. Chẩn đoán trước và sau matching: không chỉ nhìn một SMD

### 10.1. Love plot và bảng cân bằng

Một **love plot** đặt `|SMD|` của từng biến trước và sau matching lên cùng biểu đồ. Nên:

- Dùng **quy ước mẫu số thống nhất** để so trước/sau.
- Đánh dấu mức quan tâm (ví dụ `0{,}1`) như **heuristic**, không phải ngưỡng chứng minh causal.
- Nêu **chiều lệch** khi cần hiểu nhóm nào nhiều/ít hơn.
- Thể hiện cả biến nền không được dùng trong propensity model nhưng được xác định trước là quan trọng cho outcome.

Trong ví dụ, love plot sẽ cho thấy `prior_sessions` từ khoảng **0,330→0**, nhưng `is_mobile` từ **0,202→0,516**: **không thể chỉ khoe phần cải thiện**.

### 10.2. Kiểm tra phân phối, không chỉ trung bình

Hai nhóm có thể cùng mean số phiên nhưng:

- Một nhóm tập trung ở giá trị thấp và cao, nhóm kia tập trung ở giữa.
- Phân phối thị trường hoặc loại nhu cầu thuê khác.
- Có tương tác `sessions×device` không trùng nhau.

Vì vậy có thể bổ sung:

- Histogram/ECDF từng biến nền theo nhóm trước và sau.
- Phân vị `p10,p50,p90` và variance ratio.
- SMD cho biến đã biến đổi: `sessions^2`, spline, interaction có cơ sở.
- Bảng mức của các biến phân loại.
- Số control ứng viên mỗi treated theo các lớp `\hat e`.

**Balance trên propensity score không thay thế balance trên covariates.**

### 10.3. P-value kiểm định baseline không phải mục tiêu

Sau matching, mục đích chẩn đoán là **độ lớn mất cân bằng còn lại**, không phải xem kiểm định baseline `p>0{,}05` rồi kết luận cân bằng. P-value phụ thuộc cỡ mẫu:

- Cỡ mẫu nhỏ có thể có mất cân bằng đáng kể về mặt nhân quả nhưng không “significant”.
- Cỡ mẫu lớn có thể làm một chênh lệch nhỏ thành significant.
- Sau matching, cấu trúc cặp khiến các kiểm định độc lập thông thường có thể không còn phù hợp.

**SMD, phân phối, hiểu biết nghiệp vụ và positivity** thường hữu ích hơn để quyết định có chấp nhận thiết kế matching hay không.

## 11. Thực hành Python/pandas: kiểm tra support và ghép 1:1

Đoạn mã **tự chứa**, sử dụng `numpy`, `pandas`. Các điểm `e_hat` có sẵn trong dữ liệu giả định để bảo đảm người học tái tạo chính xác phép tính; bài này **không tập trung vào fit một mô hình propensity mới từ 20 người**.

### 11.1. Dựng dữ liệu và xác minh grain

```python
import numpy as np
import pandas as pd

df = pd.DataFrame({
    "user_id": (
        [f"T{i:02d}" for i in range(1, 11)]
        + [f"C{i:02d}" for i in range(1, 11)]
    ),
    "treated": [1]*10 + [0]*10,
    "prior_sessions": list(range(1, 11)) + list(range(0, 10)),
    "is_mobile": (
        [1]*5 + [0]*5
        + [0]*6 + [1]*4
    ),
    "e_hat": (
        [0.15, 0.22, 0.31, 0.41, 0.48,
         0.56, 0.65, 0.74, 0.85, 0.94]
        + [0.06, 0.16, 0.24, 0.33, 0.42,
           0.50, 0.57, 0.66, 0.75, 0.83]
    ),
    "booked_7d": (
        [0, 0, 0, 1, 1, 1, 1, 1, 0, 1]
        + [0, 0, 0, 0, 1, 1, 0, 1, 1, 1]
    ),
})

assert len(df) == 20
assert df["user_id"].is_unique
assert df["treated"].sum() == 10
assert df["booked_7d"].sum() == 11
assert df[["treated", "is_mobile", "booked_7d"]].isin(
    [0, 1]
).all().all()
assert df["e_hat"].between(0, 1, inclusive="neither").all()
assert df[["treated", "prior_sessions", "is_mobile"]].notna().all().all()

# Outcome sẽ được dùng SAU khi chốt thiết kế ghép.
baseline_cols = ["prior_sessions", "is_mobile"]
```

**Tự kiểm tra:** Treated có 6 booking, control 5 booking → tổng **11**, và outcome có một cờ 0/1 trên mỗi `user_id`. Nếu dữ liệu thật là bảng sự kiện, trước tiên phải dựng **một dòng/user** và kiểm tra cửa sổ bảy ngày.

### 11.2. Tìm common support theo min–max

```python
treated_scores = df.loc[
    df["treated"].eq(1), "e_hat"
]
control_scores = df.loc[
    df["treated"].eq(0), "e_hat"
]

support_low = max(
    treated_scores.min(), control_scores.min()
)
support_high = min(
    treated_scores.max(), control_scores.max()
)

assert support_low <= support_high, (
    "Hai khoảng score không có giao min-max"
)

df["in_support"] = df["e_hat"].between(
    support_low, support_high, inclusive="both"
)

assert np.isclose(support_low, 0.15)
assert np.isclose(support_high, 0.83)

retained = df.loc[df["in_support"]]
excluded = df.loc[~df["in_support"]]

assert retained["treated"].sum() == 8
assert len(retained) - retained["treated"].sum() == 9
assert set(excluded["user_id"]) == {"T09", "T10", "C01"}

print({
    "support_range": (support_low, support_high),
    "n_treated_retained": 8,
    "n_control_retained": 9,
    "excluded_ids": sorted(excluded["user_id"].tolist()),
})
```

Đây là **quy tắc sàng lọc khoảng điểm** có thể tái lập. Không gọi nó là một kiểm định positivity đã đạt.

### 11.3. Hàm ghép gần nhất không hoàn lại

Hàm sau hoạt động **trên các dòng trong support**, duyệt treated theo `e_hat` tăng, tìm control gần nhất còn lại và kiểm tra caliper trên **thang xác suất**.

```python
def greedy_match_no_replacement(data, caliper):
    tr = (
        data.loc[data["in_support"] & data["treated"].eq(1)]
        .sort_values(["e_hat", "user_id"])
    )
    pool = (
        data.loc[data["in_support"] & data["treated"].eq(0)]
        .copy()
    )
    pairs = []

    for _, trow in tr.iterrows():
        if pool.empty:
            break

        candidates = pool.copy()
        candidates["distance"] = (
            candidates["e_hat"] - trow["e_hat"]
        ).abs()
        candidates = candidates.sort_values(
            ["distance", "e_hat", "user_id"]
        )
        best = candidates.iloc[0]

        if best["distance"] <= caliper + 1e-12:
            pairs.append({
                "treated_id": trow["user_id"],
                "control_id": best["user_id"],
                "score_t": trow["e_hat"],
                "score_c": best["e_hat"],
                "distance": best["distance"],
            })
            pool = pool.drop(index=best.name)

    return pd.DataFrame(pairs)

pairs = greedy_match_no_replacement(df, caliper=0.025)

assert len(pairs) == 8
assert pairs["treated_id"].is_unique
assert pairs["control_id"].is_unique
assert pairs["distance"].max() <= 0.025 + 1e-12
assert np.isclose(pairs["distance"].mean(), 0.01375)

expected_pairs = list(zip(
    [f"T{i:02d}" for i in range(1, 9)],
    [f"C{i:02d}" for i in range(2, 10)],
))
actual_pairs = list(zip(
    pairs["treated_id"], pairs["control_id"]
))
assert actual_pairs == expected_pairs

print(pairs.round(4))
```

**Lưu ý thuật toán:** Đây là **greedy nearest-neighbor** chứ không phải optimal matching. Đổi thứ tự treated hoặc thay quy tắc tie-break có thể cho cặp khác trong một dataset khác. Trên dữ liệu lớn, có thể dùng thư viện matching phù hợp nhưng phải xác định đúng **tỷ lệ ghép, caliper, replacement và estimand**.

### 11.4. Thử caliper hẹp hơn — không xem outcome để lựa chọn

```python
pairs_tight = greedy_match_no_replacement(
    df, caliper=0.015
)

assert len(pairs_tight) == 5
assert pairs_tight["treated_id"].tolist() == [
    "T01", "T04", "T06", "T07", "T08"
]
assert pairs_tight["distance"].max() <= 0.015 + 1e-12

print({
    "pairs_caliper_0p025": len(pairs),
    "pairs_caliper_0p015": len(pairs_tight),
    "treated_retention_0p025": len(pairs) / 10,
    "treated_retention_0p015": len(pairs_tight) / 10,
})
```

Caliper 0,015 chỉ giữ **50% treated gốc** trong ví dụ. Đừng tự động kết luận caliper nhỏ hơn là tốt hơn: **mất người dùng cũng làm thay đổi population/estimand**.

### 11.5. SMD số phiên trước và sau matching

```python
def smd_continuous(treated_values, control_values):
    a = np.asarray(treated_values, dtype=float)
    b = np.asarray(control_values, dtype=float)
    pooled_sd = np.sqrt(
        (a.var(ddof=1) + b.var(ddof=1))/2
    )
    if pooled_sd == 0:
        return 0.0 if np.isclose(a.mean(), b.mean()) else np.inf
    return float((a.mean() - b.mean()) / pooled_sd)

# Lấy từng người của cặp theo đúng thứ tự hàng trong pairs.
by_id = df.set_index("user_id")
matched_t = by_id.loc[
    pairs["treated_id"].tolist()
].reset_index()
matched_c = by_id.loc[
    pairs["control_id"].tolist()
].reset_index()

pre_t = df.loc[df["treated"].eq(1)]
pre_c = df.loc[df["treated"].eq(0)]

smd_sessions_pre = smd_continuous(
    pre_t["prior_sessions"], pre_c["prior_sessions"]
)
smd_sessions_post = smd_continuous(
    matched_t["prior_sessions"],
    matched_c["prior_sessions"]
)

assert np.isclose(smd_sessions_pre, 0.330289, atol=1e-5)
assert np.isclose(smd_sessions_post, 0)
assert matched_t["prior_sessions"].tolist() == list(range(1,9))
assert matched_c["prior_sessions"].tolist() == list(range(1,9))

print({
    "SMD_sessions_before": smd_sessions_pre,
    "SMD_sessions_after": smd_sessions_post,
})
```

Nếu nghiên cứu thật cần so pre/post trong một báo cáo chuẩn, hãy thống nhất **mẫu số SD dùng để chuẩn hóa SMD**. Ở đây SMD post bằng 0 nên hai cách phổ biến đều chỉ ra hai nhóm có **mean sessions bằng nhau**.

### 11.6. SMD mobile trước/sau — bài kiểm tra thất bại

```python
def smd_binary(treated_values, control_values):
    pt = float(np.mean(treated_values))
    pc = float(np.mean(control_values))
    pooled = np.sqrt(
        (pt * (1-pt) + pc * (1-pc))/2
    )
    if pooled == 0:
        return 0.0 if np.isclose(pt, pc) else np.inf
    return (pt - pc)/pooled

smd_mobile_pre = smd_binary(
    pre_t["is_mobile"], pre_c["is_mobile"]
)
smd_mobile_post = smd_binary(
    matched_t["is_mobile"], matched_c["is_mobile"]
)

assert np.isclose(smd_mobile_pre, 0.202031, atol=1e-5)
assert np.isclose(smd_mobile_post, 0.516398, atol=1e-5)
assert np.isclose(matched_t["is_mobile"].mean(), 5/8)
assert np.isclose(matched_c["is_mobile"].mean(), 3/8)

balance = pd.DataFrame({
    "covariate": ["prior_sessions", "is_mobile"],
    "SMD_before": [smd_sessions_pre, smd_mobile_pre],
    "SMD_after": [smd_sessions_post, smd_mobile_post],
})

print(balance.round(4))

# Cảnh báo thiết kế: matching e không cân bằng tốt mobile.
balance_issue = bool(
    balance["SMD_after"].abs().max() > 0.1
)
assert balance_issue is True
```

**Không tuyên bố “PSM PASS” vì có 8 cặp.** Với mục tiêu giải thích nhân quả và mobile có vai trò quan trọng, đây là **thiết kế cần rà soát lại**. `0,1` trong đoạn mã chỉ là **ngưỡng cảnh báo minh họa**, không phải kiểm định hợp lệ tuyệt đối.

### 11.7. Xem outcome chỉ sau phần thiết kế

Phần dưới chỉ minh họa **số học của mẫu ghép đã cố định**, **không** chuyển kết quả thành ước lượng causal được chấp thuận.

```python
raw_treated_rate = pre_t["booked_7d"].mean()
raw_control_rate = pre_c["booked_7d"].mean()
raw_diff = raw_treated_rate - raw_control_rate

matched_treated_rate = matched_t["booked_7d"].mean()
matched_control_rate = matched_c["booked_7d"].mean()
paired_differences = (
    matched_t["booked_7d"].to_numpy()
    - matched_c["booked_7d"].to_numpy()
)
matched_diff = paired_differences.mean()

assert np.isclose(raw_treated_rate, 0.6)
assert np.isclose(raw_control_rate, 0.5)
assert np.isclose(raw_diff, 0.1)
assert np.isclose(matched_treated_rate, 5/8)
assert np.isclose(matched_control_rate, 4/8)
assert np.isclose(matched_diff, 1/8)

print({
    "raw_association_pp": 100*raw_diff,
    "matched_observed_difference_pp": 100*matched_diff,
    "matched_pairs": len(pairs),
    "balance_issue": balance_issue,
})
```

**Kết quả đúng theo phép tính:** **+10 pp** trước ghép và **+12,5 pp** trong tám cặp. **Kết luận đúng về nghiên cứu:** **chưa đủ căn cứ gọi +12,5 pp là tác động nhân quả**, vì mobile mất cân bằng và có nguy cơ còn confounder chưa đo.

### 11.8. Đồ thị overlap và balance

```python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(8, 4))

ax.hist(
    pre_t["e_hat"], bins=np.linspace(0, 1, 11),
    alpha=0.55, label="Treated"
)
ax.hist(
    pre_c["e_hat"], bins=np.linspace(0, 1, 11),
    alpha=0.55, label="Control"
)
ax.axvline(support_low, linestyle="--",
           label="Cận dưới support")
ax.axvline(support_high, linestyle=":",
           label="Cận trên support")
ax.set(
    xlim=(0, 1),
    xlabel="Propensity score giả định",
    ylabel="Số người",
    title="Overlap trước matching — mẫu 20 người"
)
ax.legend()
plt.tight_layout()
plt.show()

# Love plot đơn giản bằng SMD của 2 biến trước t0.
fig, ax = plt.subplots(figsize=(7, 3.5))
yy = np.arange(len(balance))
ax.scatter(
    balance["SMD_before"].abs(), yy,
    label="Trước ghép"
)
ax.scatter(
    balance["SMD_after"].abs(), yy,
    label="Sau ghép"
)
ax.axvline(0.1, linestyle="--",
           label="Mốc cảnh báo 0,1")
ax.set(
    yticks=yy, yticklabels=balance["covariate"],
    xlabel="|SMD|",
    title="Balance — không chỉ xem propensity"
)
ax.legend()
plt.tight_layout()
plt.show()
```

Đừng chỉ nhìn hình histogram `\hat e` rồi cho rằng hai phân phối đã cân bằng covariates. Phải kiểm tra **bảng SMD và các cấu trúc nền** theo mục tiêu nghiên cứu.

## 12. Thực hành R base: cùng một vùng support và tám cặp

Đoạn mã sau tự chứa, **không cần package matching bổ sung**. Mục tiêu là kiểm chứng logic của bài: **giao min–max → ghép 1:1 không hoàn lại → SMD trước/sau**. Những gói matching chuyên dụng có thể dùng thuật toán, xử lý tie và tiêu chuẩn khác; không mặc định đầu ra phải bằng bộ ghép toy này.

### 12.1. Dựng dữ liệu và xác định common support

```r
dat <- data.frame(
  user_id = c(
    sprintf("T%02d", 1:10),
    sprintf("C%02d", 1:10)
  ),
  treated = c(rep(1L, 10), rep(0L, 10)),
  prior_sessions = c(1:10, 0:9),
  is_mobile = c(
    rep(1L, 5), rep(0L, 5),
    rep(0L, 6), rep(1L, 4)
  ),
  e_hat = c(
    0.15, 0.22, 0.31, 0.41, 0.48,
    0.56, 0.65, 0.74, 0.85, 0.94,
    0.06, 0.16, 0.24, 0.33, 0.42,
    0.50, 0.57, 0.66, 0.75, 0.83
  ),
  booked_7d = c(
    0, 0, 0, 1, 1, 1, 1, 1, 0, 1,
    0, 0, 0, 0, 1, 1, 0, 1, 1, 1
  ),
  stringsAsFactors = FALSE
)

stopifnot(
  nrow(dat) == 20L,
  !anyDuplicated(dat$user_id),
  sum(dat$treated) == 10L,
  sum(dat$booked_7d) == 11L,
  all(dat$e_hat > 0 & dat$e_hat < 1)
)

t_scores <- dat$e_hat[dat$treated == 1L]
c_scores <- dat$e_hat[dat$treated == 0L]
support_low <- max(min(t_scores), min(c_scores))
support_high <- min(max(t_scores), max(c_scores))

stopifnot(support_low <= support_high)

dat$in_support <- (
  dat$e_hat >= support_low
  & dat$e_hat <= support_high
)

stopifnot(
  isTRUE(all.equal(support_low, 0.15)),
  isTRUE(all.equal(support_high, 0.83)),
  sum(dat$in_support & dat$treated == 1L) == 8L,
  sum(dat$in_support & dat$treated == 0L) == 9L,
  setequal(
    dat$user_id[!dat$in_support],
    c("T09", "T10", "C01")
  )
)

print(dat[!dat$in_support, c("user_id","treated","e_hat")])
```

### 12.2. Ghép greedy 1:1 không hoàn lại, caliper thang e

```r
greedy_match <- function(dat, caliper = 0.025) {
  tr <- dat[dat$in_support & dat$treated == 1L, ]
  co <- dat[dat$in_support & dat$treated == 0L, ]

  tr <- tr[order(tr$e_hat, tr$user_id), ]
  pairs <- list()

  for (i in seq_len(nrow(tr))) {
    if (nrow(co) == 0L) break

    gaps <- abs(co$e_hat - tr$e_hat[i])
    idx <- order(gaps, co$e_hat, co$user_id)[1]

    if (gaps[idx] <= caliper + 1e-12) {
      pairs[[length(pairs) + 1L]] <- data.frame(
        treated_id = tr$user_id[i],
        control_id = co$user_id[idx],
        score_t = tr$e_hat[i],
        score_c = co$e_hat[idx],
        distance = gaps[idx],
        stringsAsFactors = FALSE
      )
      co <- co[-idx, , drop = FALSE]
    }
  }

  if (length(pairs) == 0L) {
    return(data.frame(
      treated_id = character(), control_id = character(),
      score_t = numeric(), score_c = numeric(),
      distance = numeric()
    ))
  }

  do.call(rbind, pairs)
}

pairs <- greedy_match(dat, 0.025)

stopifnot(
  nrow(pairs) == 8L,
  !anyDuplicated(pairs$treated_id),
  !anyDuplicated(pairs$control_id),
  all(pairs$distance <= 0.025 + 1e-12),
  isTRUE(all.equal(mean(pairs$distance), 0.01375)),
  identical(pairs$treated_id, sprintf("T%02d", 1:8)),
  identical(pairs$control_id, sprintf("C%02d", 2:9))
)

print(pairs)

pairs_tight <- greedy_match(dat, 0.015)
stopifnot(
  nrow(pairs_tight) == 5L,
  identical(
    pairs_tight$treated_id,
    c("T01", "T04", "T06", "T07", "T08")
  )
)
```

### 12.3. SMD trước/sau

```r
pre_t <- dat[dat$treated == 1L, ]
pre_c <- dat[dat$treated == 0L, ]

matched_t <- dat[
  match(pairs$treated_id, dat$user_id), ,
  drop = FALSE
]
matched_c <- dat[
  match(pairs$control_id, dat$user_id), ,
  drop = FALSE
]

smd_numeric <- function(a, b) {
  den <- sqrt((var(a) + var(b))/2)
  if (den == 0) {
    return(if (isTRUE(all.equal(mean(a),mean(b)))) 0 else Inf)
  }
  (mean(a) - mean(b))/den
}

smd_binary <- function(a, b) {
  pt <- mean(a)
  pc <- mean(b)
  den <- sqrt((pt*(1-pt) + pc*(1-pc))/2)
  if (den == 0) {
    return(if (isTRUE(all.equal(pt,pc))) 0 else Inf)
  }
  (pt-pc)/den
}

smd_sessions_pre <- smd_numeric(
  pre_t$prior_sessions, pre_c$prior_sessions
)
smd_sessions_post <- smd_numeric(
  matched_t$prior_sessions,
  matched_c$prior_sessions
)
smd_mobile_pre <- smd_binary(
  pre_t$is_mobile, pre_c$is_mobile
)
smd_mobile_post <- smd_binary(
  matched_t$is_mobile, matched_c$is_mobile
)

stopifnot(
  abs(smd_sessions_pre-0.330289) < 1e-5,
  abs(smd_sessions_post) < 1e-10,
  abs(smd_mobile_pre-0.202031) < 1e-5,
  abs(smd_mobile_post-0.516398) < 1e-5
)

balance <- data.frame(
  covariate = c("prior_sessions", "is_mobile"),
  SMD_before = c(smd_sessions_pre, smd_mobile_pre),
  SMD_after = c(smd_sessions_post, smd_mobile_post)
)

print(balance)
```

**Kết quả trọng tâm:** SMD sessions từ `0,330` xuống `0`, nhưng SMD mobile từ `0,202` lên `0,516`. **Không đạt một thiết kế đủ cân bằng trên biến nền thiết bị nếu nó quan trọng**.

### 12.4. Outcome sau thiết kế: chỉ là thống kê mô tả

```r
raw_diff <- mean(pre_t$booked_7d) - mean(pre_c$booked_7d)
pair_diff <- mean(
  matched_t$booked_7d - matched_c$booked_7d
)

stopifnot(
  isTRUE(all.equal(raw_diff, 0.1)),
  sum(matched_t$booked_7d) == 5L,
  sum(matched_c$booked_7d) == 4L,
  isTRUE(all.equal(pair_diff, 1/8))
)

print(list(
  raw_association_pp = 100*raw_diff,
  matched_observed_difference_pp = 100*pair_diff,
  mobile_balance_problem = abs(smd_mobile_post) > 0.1
))
```

Không dùng output `12,5` pp như một ước lượng tác động đã nhận diện. Nó là **chênh lệch mẫu ghép**, và trong chính bài học **mobile chưa cân bằng**.

## 13. Áp dụng dữ liệu thật: điều gì phải xác minh trước PSM?

### 13.1. Mốc thời gian và exposure

Phải phân biệt:

- `eligible_at`: thời điểm người dùng đủ điều kiện.
- `assigned_at`: thời điểm quyết định gửi/không gửi.
- `sent_at`: hệ thống đã gửi thực tế hay chưa.
- `opened_at`: người dùng đã mở sau can thiệp hay chưa.
- `booked_at`: thời điểm có booking hợp lệ.
- `ingested_at`: thời điểm event được ghi vào kho dữ liệu.

Nếu so người **đã mở thông báo** với người **không mở**, ta đang chọn nhóm theo hành vi **sau treatment**, có thể tạo selection/collider bias. Nếu câu hỏi là tác động của **chính sách gán gửi**, treatment chính nên phản ánh **nhóm được gán**, với outcome đo đúng cửa sổ.

### 13.2. Cửa sổ đo biến nền

Biến như `prior_sessions` chỉ được tính từ sự kiện **trước `t_0`**. Nếu tính số phiên “trong tuần” mà tuần đó có các ngày **sau thông báo**, biến có thể đã bị treatment ảnh hưởng.

Các lỗi thường gặp:

- Dùng lịch sử đặt thuê **cả sau thời điểm gửi** làm covariate.
- Dùng số click thông báo làm biến “mức độ quan tâm ban đầu”.
- Đưa outcome booking vào mô hình propensity.
- Dùng trạng thái người dùng được cập nhật bởi chính chiến dịch làm điều kiện eligibility hồi tố.

**Score không thể sửa rò rỉ thời gian.** Một model dự đoán treatment rất tốt trên dữ liệu post-treatment có thể làm bài toán nhân quả tệ hơn.

### 13.3. Thiếu dữ liệu, cân bằng và đo lường

- Nêu cách xử lý missing, không biến thiếu dữ liệu thành category “0” mà không có lý do.
- So tỷ lệ missing theo treatment, trước và sau match.
- Nếu nhiều tài khoản của cùng người hoặc nhiều người cạnh tranh cùng tài sản, xét **dependence/interference**.
- Xem dữ liệu booking **đã đủ 7 ngày** và trạng thái hủy/hoàn được xử lý giống nhau.
- Nếu propensity ước lượng trên **một population** nhưng áp vào **population khác**, cần đánh giá transportability và khả năng score calibration.

### 13.4. Nếu đủ overlap trên score nhưng không đủ theo biến quan trọng

Trong ví dụ, score gần nhau nhưng mobile mất cân bằng. Một quy trình cải thiện có thể:

1. Quay lại DAG, xem **mobile** có cần đưa vào propensity hay exact matching không.
2. Kiểm tra dạng quan hệ và **interaction mobile × prior_sessions** nếu có cơ sở.
3. Vẽ overlap theo **từng nhóm mobile**.
4. Thử matching exact theo mobile **có caliper score** nếu vẫn có đối chứng; nếu mất nhiều treated, báo rõ.
5. Cân nhắc **overlap population** hoặc không ước lượng một nhóm không có đối chứng.
6. Nếu vẫn không cân bằng, tìm nguồn dữ liệu đối chứng hoặc thiết kế thực nghiệm/giả thực nghiệm khác.

**Không** được điều chỉnh hết mọi biến *sau* khi matching rồi mặc định hết bias: còn phải bảo vệ giả định không có confounder chưa đo và tính đúng uncertainty của thủ tục kết hợp.

## 14. Các lỗi thường gặp và cách xử lý

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| “Có thể tính score là có overlap” | Score không tạo đối chứng cho khu vực thiếu dữ liệu | Xem phân phối, support và số control theo vùng. |
| Chỉ nhìn min/max rồi tuyên bố positivity | Khoảng có thể giao nhưng mật độ control cực thấp | Kiểm tra local density, nearest gaps, strata. |
| Chọn caliper tùy ý dựa trên p-value outcome | Cherry-picking thiết kế | Chốt dựa trên `X`, balance, retention và estimand trước outcome. |
| Caliper 0,02 trên `e` bị gọi là 0,02 trên logit | Sai thang khoảng cách | Ghi phép biến đổi và đơn vị caliper. |
| Score gần nhau nên bỏ qua SMD covariate | Có thể mất cân bằng mạnh như mobile ở ví dụ | Báo SMD/ECDF/variance ratio trước và sau. |
| Chỉ xét mean sessions, không xét thiết bị | Bỏ sót confounder | Kiểm tra mọi biến nền quan trọng và interaction. |
| SMD <0,1 được coi là bằng chứng causal | Balance quan sát không loại unmeasured confounding | Bảo vệ DAG và giả định nhận diện riêng. |
| Chỉ báo % cặp ghép, không báo người bị loại | Che thay đổi population/estimand | Báo n và đặc điểm matched/unmatched treated. |
| Ghép một control nhiều lần nhưng coi là independent | Sai trọng số/uncertainty | Xử lý replacement và reuse controls. |
| Ghép theo outcome hoặc biến post-treatment | Tạo selection/mediator bias | Khóa design trên pre-treatment features. |
| Ước lượng propensity từ `Y` thay vì `T` | Không còn score cơ chế gán treatment | Mô hình `P(T=1\mid X)`, không phải `P(Y=1\mid X)`. |
| Cho rằng propensity AUC càng cao càng tốt | AUC cao có thể phản ánh thiếu overlap | Ưu tiên common support/balance hơn AUC. |
| Làm min–max trim rồi gọi là ATT toàn treated | Đã loại treated khó ghép | Định nghĩa lại ATT trên vùng support/matched. |
| Đánh dấu người bị loại là outlier vô giá trị | Người bị loại có thể chính là nhóm chính sách quan trọng | Báo đặc điểm và giới hạn tổng quát hóa. |
| Chọn greedy không báo thứ tự | Có thể cho cặp khác trong các lần chạy | Công bố order, tie-break, replacement, seed nếu có. |
| Dùng t-test độc lập naïve trên các cặp | Bỏ qua phụ thuộc/ước lượng matching | Dùng inference phù hợp estimator và cấu trúc ghép. |
| Dùng propensity ước lượng ở cohort chưa trưởng thành | Outcome hoặc eligibility có thể chưa ổn định | Chốt cửa sổ t0/7 ngày, ingestion lag và data contract. |
| Coi máy học linh hoạt sẽ tự xử lý confounding chưa đo | Không có biến U thì model không tự tạo thông tin | Dùng thiết kế/nguồn dữ liệu phù hợp và sensitivity. |
| Chỉ xem kết quả nhóm overlap rồi khuyên rollout toàn thị trường | Ngoại suy sang người không có support | Gắn kết luận với population đích thực sự. |

## 15. Bài tập tự luyện

Các bài 1–10 sử dụng đúng **bảng 20 người giả định ở mục 3** và quy tắc matching ở mục 5. Các bài 11–14 là tình huống phương pháp riêng; **không gộp dữ liệu của chúng vào bảng 20 người**.

### Bài 1 — Tính vùng giao min–max

Treated có score nhỏ nhất 0,15, lớn nhất 0,94; control có score nhỏ nhất 0,06, lớn nhất 0,83. Hãy tính vùng giao hai khoảng, ghi **đúng ba `user_id` bị loại** và tỷ lệ treated/control còn lại.

### Bài 2 — Số control có thể ghép

Với quy tắc giữ cả hai đầu vùng support, có bao nhiêu treated và control đủ điều kiện trước matching? Trong số control đủ support, tại sao C10 vẫn không được ghép ở quy tắc 1:1 greedy của bài?

### Bài 3 — Danh sách cặp với caliper 0,025

Hãy ghép tám treated T01–T08 với control gần nhất, **không hoàn lại** và theo thứ tự score tăng. Viết tám cặp, khoảng cách từng cặp, khoảng cách lớn nhất và khoảng cách trung bình.

### Bài 4 — Thay đổi caliper 0,015

Với cùng vùng support và thuật toán, các cặp nào còn được giữ nếu caliper trên score giảm từ 0,025 xuống 0,015? Có thể kết luận thiết kế mới tốt hơn chỉ vì khoảng cách nhỏ không?

### Bài 5 — SMD số phiên

Trước matching, treated có sessions 1–10, control 0–9. Tính mean, SD mẫu và SMD. Sau matching, cả hai nhóm có sessions 1–8. SMD sau bằng bao nhiêu?

### Bài 6 — SMD mobile

Trước matching, treated mobile 5/10 và control mobile 4/10. Sau matching, treated 5/8 và control 3/8. Dùng công thức SMD nhị phân đã cho tính hai giá trị. Vì sao **score gần nhau** không chứng minh balance?

### Bài 7 — Kết quả quan sát và kết luận nhân quả

Trong 10 treated gốc có 6 booking, 10 control gốc có 5 booking. Trong tám cặp ghép, treated có 5 booking và control có 4 booking. Tính chênh lệch tỷ lệ trước/sau; kết quả sau có được gọi là **ATT nhân quả** không? Vì sao?

### Bài 8 — Estimand sau trimming

T09 và T10 bị loại trước matching. Nếu mục tiêu ban đầu là ATT của **10 treated**, estimand được hỗ trợ trực tiếp bởi tám cặp khác gì ATT ban đầu? Cần bổ sung thông tin gì trước khi suy rộng?

### Bài 9 — Common support và positivity

Vì sao chỉ có giao min–max `[0,15;0,83]` chưa thể xác nhận positivity trong population? Phân biệt **thiếu overlap trong mẫu** với **vi phạm positivity trong population**.

### Bài 10 — Thiết kế lại khi mobile mất cân bằng

Một đồng nghiệp nói “SMD sessions đã bằng 0 nên cứ dùng +12,5 pp”. Hãy đề xuất ít nhất bốn kiểm tra hoặc thay đổi thiết kế hợp lý **trước khi sử dụng outcome** và nêu khi nào nên dừng suy luận.

### Bài 11 — Propensity model có biến hậu treatment

Một nhóm đưa `clicked_reminder_after_t0` vào propensity model vì biến này dự đoán rất tốt việc nhận thông báo. Nêu sai lầm và giải thích tại sao predictive accuracy cao của treatment không tự làm mô hình phù hợp cho causal matching.

### Bài 12 — Thang caliper

Một nhóm chọn “caliper = 0,2 × SD(logit `\hat e`)”, nhóm khác chọn “chênh lệch tuyệt đối score ≤0,02”. Hai ngưỡng có giống nhau không? Cần ghi những chi tiết gì trong báo cáo matching?

### Bài 13 — IPW và overlap weights

Viết trọng số ATE IPW cho treated/control và overlap weights cho treated/control. Vì sao một control có `\hat e=0,99` tạo vấn đề lớn với IPW? Khi dùng overlap weighting, estimand có còn là ATE toàn population không?

### Bài 14 — Báo cáo sàng lọc trước matching

Viết một đoạn 6–8 câu cho nhóm sản phẩm gồm: (i) n ban đầu; (ii) vùng support; (iii) số bị loại; (iv) cặp ghép và caliper; (v) SMD sessions và mobile; (vi) vì sao chưa kết luận nhân quả; (vii) bước khắc phục và cách báo population.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Giao `[\max(0,15;0,06),\min(0,94;0,83)]=[0,15;0,83]`. Bị loại **T09=0,85**, **T10=0,94**, **C01=0,06**. Còn **8/10 treated (80%)**, **9/10 control (90%)**.

**Bài 2.** Có **8 treated** và **9 control** đủ support. C10=0,83 tuy trong support nhưng không là control gần nhất cho một trong tám treated dưới caliper 0,025 và thuật toán đã chốt; sau khi tám cặp hình thành, **C10 không được dùng**. Điều này khác với bị loại do common support.

**Bài 3.** Các cặp: **T01–C02 (0,01)**; **T02–C03 (0,02)**; **T03–C04 (0,02)**; **T04–C05 (0,01)**; **T05–C06 (0,02)**; **T06–C07 (0,01)**; **T07–C08 (0,01)**; **T08–C09 (0,01)**. Max **0,02**; mean `(5\times0,01+3\times0,02)/8=0,01375`.

**Bài 4.** Còn **5 cặp** có gap 0,01: T01–C02, T04–C05, T06–C07, T07–C08, T08–C09. Không thể kết luận tốt hơn chỉ từ score gap vì số treated giữ lại còn **5/10**, population thay đổi, và vẫn phải đánh giá covariate balance.

**Bài 5.** Mean treated `5,5`, control `4,5`. Hai nhóm có phương sai mẫu `55/6≈9,167` và SD `\sqrt{55/6}≈3,028`. SMD trước `1/3,028≈+0,330`; sau matching cả hai dãy sessions 1–8, nên **SMD=0**.

**Bài 6.** Trước: `(0,5-0,4)/\sqrt{[0,5(0,5)+0,4(0,6)]/2}≈+0,202`. Sau: `(0,625-0,375)/\sqrt{0,234375}≈+0,516`. Các cặp gần nhau theo một scalar score vẫn lệch mạnh về mobile.

**Bài 7.** Raw treated `6/10=60\%`, control `5/10=50\%` → **+10 pp**. Ghép: treated `5/8=62,5\%`, control `4/8=50\%` → **+12,5 pp**. Chưa gọi là causal ATT vì **mobile SMD≈0,516**, treatment không random và có thể còn confounder chưa đo; tập treated cũng đã bị giới hạn.

**Bài 8.** Tám cặp chỉ có thể hỗ trợ một mục tiêu như **ATT trên treated được giữ và ghép** nếu các điều kiện nhận diện thỏa; **không còn đại diện mặc định cho T09/T10**. Cần so đặc điểm bị loại, cơ chế chọn mẫu và external validity trước khi suy rộng ATT toàn treated.

**Bài 9.** Giao khoảng số chỉ nói tồn tại điểm hai nhóm ở cùng **dải min–max**, không chứng minh có đối chứng **đủ dày quanh từng kiểu `X`** hoặc `0<e(X)<1` trong population. **Mẫu nhỏ không thấy một nhóm** chưa đủ kết luận positivity population bị vi phạm, nhưng làm suy luận thực nghiệm thiếu hỗ trợ.

**Bài 10.** Kiểm tra lại DAG và thời điểm biến; đưa mobile và interaction hợp lý vào propensity nếu phù hợp; xem overlap **theo device** và sessions; thử exact matching theo mobile cùng caliper; xem balance cho các covariate và phân phối; báo người bị loại; cân nhắc thay đổi population/estimand hoặc thu thêm control. Nếu không có đối chứng đủ gần/cân bằng, **không tuyên bố hiệu ứng nhân quả**.

**Bài 11.** `clicked_reminder_after_t0` là hành vi **sau treatment**, có thể là mediator hoặc kết quả của treatment. Đưa vào score gây post-treatment bias. Propensity cần mô hình `P(T=1\mid X_{\mathrm{pre}})`, không chỉ tối ưu dự đoán T bất kể thời điểm.

**Bài 12.** Không giống nhau: một ngưỡng ở **log-odds scale** được nhân SD, ngưỡng kia ở **probability scale**. Cần ghi thang, SD tham chiếu, caliper, matching algorithm, order/tie-break, replacement, ratio, trimming và độ giữ mẫu.

**Bài 13.** ATE IPW: treated `1/e`, control `1/(1-e)`. Overlap weights: treated `1-e`, control `e`. Với control `e=0,99`, IPW control `1/(1-0,99)=100`, dễ tạo cực trị. Overlap weighting thường đổi trọng tâm sang **population nơi cả hai phương án khả dĩ (ATO)**, không mặc nhiên là ATE/ATT.

**Bài 14.** Ví dụ: “Từ 20 người dùng giả định (10 treated, 10 control), điểm xu hướng của treated nằm trong 0,15–0,94 và control 0,06–0,83. Theo quy tắc giao min–max đã định, vùng hỗ trợ là [0,15;0,83], loại T09, T10 và C01. Còn 8 treated và 9 control trong support; thuật toán 1:1 không hoàn lại với caliper 0,025 tạo được 8 cặp, gap cao nhất 0,02. SMD số phiên giảm từ +0,330 xuống 0. Tuy nhiên, SMD mobile tăng từ +0,202 lên +0,516, nên **thiết kế chưa cân bằng đầy đủ trên biến nền quan trọng**. Chênh lệch booking trong mẫu ghép chỉ là mô tả và chưa được gọi là nhân quả. Cần kiểm tra cơ chế gán, xem overlap theo thiết bị, điều chỉnh thiết kế hoặc giới hạn population trước khi báo một hiệu ứng.”

</details>

## 16. Checklist trước khi chấp nhận propensity score matching

- [ ] Đã định nghĩa câu hỏi nhân quả, **population, ATT/ATE/ATO**, chiều có lợi và cửa sổ outcome.
- [ ] Treatment, đối chứng, thời điểm `t_0` và **grain user** đã được xác minh.
- [ ] Biến nền được đo **trước treatment**, chọn theo DAG/kiến thức nghiệp vụ.
- [ ] Không có outcome/mediator/collider hậu treatment bị đưa sai vào propensity model.
- [ ] `\hat e(X)` mô hình hóa **xác suất nhận treatment**, không phải xác suất booking.
- [ ] Kiểm tra **min/max, histogram/density, đuôi và local control availability**.
- [ ] Nếu dùng min–max support, đã ghi **cả hai đầu mút** và sự khác biệt với caliper.
- [ ] Báo số treated/control **ban đầu, ngoài support, trong support, ghép được, không ghép được**.
- [ ] Đã chốt **distance scale, caliper, matching ratio, replacement, thuật toán, order, tie-break**.
- [ ] Các cặp không vi phạm caliper và control không bị dùng lại nếu thiết kế không hoàn lại.
- [ ] Balance theo **SMD mọi biến nền quan trọng**, không chỉ theo `\hat e`.
- [ ] Kiểm tra thêm phân phối, variance ratio, interaction và overlap theo nhóm nhạy cảm.
- [ ] Nếu balance kém, **không nhảy thẳng đến kết luận outcome**, mà xem lại thiết kế.
- [ ] Đã xác định **estimand sau trimming/matching** và giới hạn suy rộng sang nhóm bị loại.
- [ ] Nếu có effect estimate, uncertainty phản ánh **matched pairs/reuse/design** phù hợp.
- [ ] Không dùng p-value hay `|SMD|<0,1` để tuyên bố đã loại mọi unmeasured confounding.
- [ ] Mọi đề xuất rollout dựa trên **giả định nhận diện, giới hạn dữ liệu và guardrails**, không chỉ dựa vào con số matching.

## Ghi nhớ

**Điểm xu hướng gần nhau không đồng nghĩa đã có đối chứng nhân quả phù hợp.** Trước khi ghép cặp, phải xác định **positivity**, kiểm tra **common support**, mật độ control và đối tượng bị loại. Trong bộ 20 người giả định, giao min–max của hai nhóm là **[0,15;0,83]**, loại **T09, T10, C01**; matching 1:1 không hoàn lại với caliper **0,025** tạo **8 cặp**. Nhưng dù SMD của số phiên giảm từ **+0,330 xuống 0**, SMD mobile tăng từ **+0,202 lên +0,516**, nghĩa là **thiết kế còn mất cân bằng quan trọng**. Chênh lệch booking **+12,5 pp** trên mẫu ghép vì thế **chưa được phép gọi là tác động nhân quả**. Muốn dùng PSM trong **DATA_ANALYTICS**, hãy **chốt estimand, kiểm tra vùng chồng lấn, thiết kế matching không nhìn outcome, đo balance, đánh giá giả định nhân quả và công bố giới hạn suy luận** trước khi khuyến nghị kinh doanh.
