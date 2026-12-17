# Đo thời gian tới lần đầu nhận giá trị khi một số người chưa kích hoạt

Một báo cáo sản phẩm ghi nhận rằng **6 trong 12 khách đã có booking confirmed**, với thời gian trung bình của sáu người đó là **3,83 ngày kể từ đăng ký**. Người đọc có thể vội kết luận: “Người dùng mất khoảng bốn ngày để nhận giá trị đầu tiên”. Nhưng **sáu người còn lại chưa kích hoạt tại ngày chốt dữ liệu**: một người chỉ vừa đăng ký hai ngày, người khác đã có 18 ngày theo dõi. Nếu chỉ tính thời gian của người đã kích hoạt, ta bỏ qua những người còn đang chờ; nếu gán tất cả người chưa kích hoạt là **“không bao giờ kích hoạt”**, ta lại coi một quá trình chưa quan sát đủ là kết quả cuối cùng.

Đây là bài toán **time-to-first-value (TTFV)** với **kiểm duyệt phải (right censoring)**. Một cách tiếp cận phù hợp là phân tích thời gian đến sự kiện (*survival/time-to-event analysis*): phân biệt **đã xảy ra sự kiện** và **chưa quan sát được sự kiện đến thời điểm theo dõi cuối**, rồi ước lượng xác suất còn **chưa đạt giá trị** theo thời gian bằng **Kaplan–Meier** trong các điều kiện phù hợp.

Bài thuộc chương **Kích hoạt và tương tác** của module **DATA_ANALYTICS**, nơi người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và đưa ra khuyến nghị có căn cứ. Trọng tâm không phải chỉ vẽ một đường cong: còn phải **chọn đúng “giá trị đầu tiên”, mốc bắt đầu, thời gian theo dõi, định nghĩa censoring, nguồn event, nhóm so sánh và giới hạn nhân quả**.

**Dữ liệu, người dùng, booking, ngày tháng và kết quả số học trong bài đều là ví dụ giả định để học phương pháp.** Code Python dành cho người học tự thực hành; bước soạn tài liệu này **không thực thi Python hoặc chạy Content QA chuyên môn STEP 6**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Định nghĩa **time zero** (mốc bắt đầu) và **first meaningful value event**, không đánh đồng đăng ký, login, click và giá trị thực.
2. Phân biệt **chưa kích hoạt**, **đã kích hoạt**, **không đủ điều kiện**, **mất dữ liệu sự kiện** và **right-censored**.
3. Tính thời gian từ đăng ký đến booking đầu tiên, lấy đúng **event time**, không dùng thứ tự ingestion làm thời gian hành vi.
4. Giải thích vì sao **chỉ lấy trung bình của người đã kích hoạt** tạo ra một câu hỏi khác và thường gây lệch khi các cửa sổ theo dõi khác nhau.
5. Định nghĩa tỷ lệ đạt giá trị trong 7 ngày và 10 ngày với **mẫu số, thời gian trưởng thành của cohort và cutoff** rõ ràng.
6. Xây **risk set** tại từng thời điểm và tính Kaplan–Meier, kể cả khi event và censor xảy ra ở cùng thời lượng.
7. Đọc \(S(t)\) là xác suất **chưa đạt giá trị đến t**, đọc \(1-S(t)\) là xác suất **đã đạt giá trị theo thời gian** dưới giả định cần thiết.
8. Giải thích **median TTFV**, trường hợp **median chưa xác định được** và **restricted mean waiting time** trong một khoảng thời gian chốt trước.
9. Nhận diện giả định **independent/non-informative censoring**, hiểu tại sao censoring do khách rời sản phẩm hoặc mất tracking có thể làm sai Kaplan–Meier.
10. Vẽ đường Kaplan–Meier, chỉ số at-risk, mốc 7/10 ngày và khoảng bất định với Python.
11. Phân biệt so nhóm theo cohort/channel với suy luận nhân quả; biết khi nào cần log-rank, Cox, competing risks hoặc thiết kế A/B.
12. Viết kế hoạch theo dõi và bàn giao các chỉ số kích hoạt mà người khác có thể tái lập, gồm cảnh báo dữ liệu đến muộn và sai lệch theo lịch đăng ký.

## 2. Định nghĩa “lần đầu nhận giá trị”: phải bắt đầu từ câu hỏi sản phẩm

### 2.1. Một hành vi đo được không nhất thiết là giá trị

Với ứng dụng thuê chỗ ở, một số mốc có thể là:

| Mốc hành trình | Dễ đo? | Có nên gọi là “đã nhận giá trị”? |
| --- | --- | --- |
| Tạo tài khoản | Có | Thường chỉ là **bắt đầu đo** |
| Mở ứng dụng lần đầu | Có | Chưa nhất thiết tạo giá trị |
| Xem tin cho thuê | Có | Tín hiệu khám phá; có thể dùng cho *early engagement* |
| Lưu tin yêu thích | Có | Có thể là **leading indicator**, chưa chắc giá trị cốt lõi |
| Gửi yêu cầu đặt | Có | Hành động có ý định cao nhưng có thể thất bại |
| **Booking được xác nhận** | Có, từ backend | **Proxy giá trị đầu tiên** được chọn cho bài |
| Hoàn thành kỳ lưu trú thành công | Có thể đo muộn | Gần giá trị thực hơn trong một số mô hình kinh doanh |
| Đặt rồi hủy hoặc hoàn tiền toàn bộ | Có | Cần guardrail và quy tắc đánh giá lại proxy |

**Định nghĩa của bài:**

> **First value event = booking đầu tiên của khách được chuyển sang trạng thái confirmed hợp lệ**, phát sinh sau thời điểm khách đủ điều kiện và được ghi nhận bằng hệ thống booking có khóa nghiệp vụ.

Đây là **proxy giá trị được chốt để học**, không có nghĩa mọi booking confirmed đều đồng nghĩa khách thực sự trải nghiệm lưu trú tốt. Nếu doanh nghiệp muốn đo “giá trị đã thực nhận”, cần một mốc khác và thời gian theo dõi dài hơn, cùng chính sách hủy/hoàn đã định nghĩa.

### 2.2. Time zero (t₀) và population

**Time zero:** thời điểm tài khoản được tạo và đủ điều kiện bắt đầu sử dụng luồng booking của ví dụ, biểu diễn bằng `signup_at_utc`.

**Population:** tất cả khách đủ điều kiện có time zero trong cửa sổ tuyển vào cohort, bao gồm người chưa kích hoạt. Không chỉ lấy **khách có booking** làm cohort, vì như vậy định nghĩa mẫu dựa trên chính outcome cần nghiên cứu.

Mỗi khách được đưa vào **một lần tại t₀**. Nếu có nhiều thiết bị hoặc phiên xem tin, vẫn chỉ có một mốc đăng ký và một **booking confirmed đầu tiên** trên tài khoản đã định danh phù hợp.

### 2.3. Câu hỏi cần trả lời

Ba câu hỏi phổ biến nhưng khác nhau:

1. **Trong vòng 7 ngày, bao nhiêu phần trăm khách đã nhận giá trị?** — \(F(7)\), tỷ lệ tích lũy tới mốc đã định.
2. **Mốc thời gian nào 50% khách đã nhận giá trị?** — median của phân phối thời gian đến sự kiện, nếu dữ liệu đủ để xác định.
3. **Trong 10 ngày đầu, trung bình mỗi khách còn phải chờ bao nhiêu ngày trước khi có giá trị hoặc hết hạn 10 ngày?** — *restricted mean time to event* \(E[\min(T,10)]\).

Không thay câu hỏi thứ ba bằng “trung bình thời gian của những ai đã booking”; đó là một estimand khác.

## 3. Phân biệt event, censoring và dữ liệu thiếu

### 3.1. Hai thông tin tối thiểu trên mỗi khách

Gọi \(T_i\) là **thời gian thực** từ t₀ đến first value event của khách \(i\). Khi khách chưa được theo dõi đủ lâu, ta không biết \(T_i\).

Gọi \(C_i\) là thời gian theo dõi khả dụng kể từ t₀, chẳng hạn từ đăng ký đến cutoff hành chính. Ta quan sát:

\[
\boxed{
X_i=\min(T_i,C_i),\qquad
\delta_i=\mathbf{1}\{T_i\le C_i\}.
}
\]

Trong đó:

- \(X_i\) là **thời lượng quan sát** (ngày, giờ hoặc phút).
- \(\delta_i=1\) nếu đã quan sát được first value event đúng quy tắc.
- \(\delta_i=0\) nếu **chưa quan sát first value event trước khi hết theo dõi** — tức **right-censored**.

Nếu hệ thống dùng cửa sổ **[signup, cutoff)** với cutoff phải mở, event xảy ra **đúng cutoff** sẽ không được tính trong snapshot; code cần thống nhất quy ước biên này. Mô hình thời gian liên tục thường xem các trùng thời điểm chính xác có xác suất nhỏ, nhưng với dữ liệu làm tròn ngày cần quy ước tie rõ ràng.

### 3.2. Ba tình huống rất dễ bị gộp sai

**Trường hợp A — đã nhận giá trị:** khách đăng ký 01/11, booking confirmed 04/11, thời gian \(T=3\) ngày, `event=1`.

**Trường hợp B — censoring hành chính:** khách đăng ký 18/11, data cutoff 20/11, chưa có booking; chỉ biết \(T>2\) ngày theo quy tắc quan sát, gắn `duration=2, event=0`. **Không nói khách sẽ không bao giờ booking.**

**Trường hợp C — event có thật nhưng pipeline mất dữ liệu:** booking được confirmed 18/11 nhưng event không về warehouse trước cutoff 20/11. Khách bị gắn `event=0` dù đã có outcome. Đây là **data quality/late ingestion problem**, **không phải chỉ một right-censoring hợp lệ** có thể giải quyết tự động bằng Kaplan–Meier.

### 3.3. Sự kiện cạnh tranh khác censoring thông thường

Một khách có thể **đóng tài khoản vĩnh viễn trước booking**. Nếu việc đóng tài khoản **ngăn khả năng kích hoạt trong tương lai**, đó có thể là một **competing event**, không đơn giản là censoring độc lập.

- Nếu coi đóng tài khoản như censoring và dùng \(1-S_{\mathrm{KM}}(t)\) cho booking, ta có thể **ước lượng quá cao cumulative incidence của booking** trong hiện diện competing risks.
- Nếu mất theo dõi do lỗi log và lỗi này liên quan tới việc khách không thành công, giả định censoring không phụ thuộc outcome có thể thất bại.
- Nếu chỉ “khách không mở app nữa” nhưng tài khoản vẫn có thể quay lại, cần mô tả đúng **cơ chế quan sát** trước khi gọi đó là competing event.

Tùy câu hỏi, cân nhắc **cumulative incidence function (CIF)** với competing risks, phân tích đa trạng thái hoặc mô hình phù hợp, không ép mọi kết thúc quan sát thành một loại censor.

## 4. Một bộ dữ liệu giả định gồm 12 khách và các mốc theo dõi khác nhau

Giả sử snapshot phân tích được **khóa tại 20/11/2026 00:00 UTC**. Các khách được đăng ký từ **01/11 đến 18/11**, nên không có cùng số ngày theo dõi. Mốc first value là booking confirmed đầu tiên.

### 4.1. Dữ liệu đủ để kiểm tra bằng tay

| Khách | Kênh lúc đăng ký | Đăng ký (UTC) | Ngày đến first booking nếu có | Số ngày quan sát \(X_i\) | Event \(\delta_i\) |
| --- | --- | --- | ---: | ---: | ---: |
| u01 | organic | 01/11 | **1** | 1 | **1** |
| u02 | organic | 01/11 | **2** | 2 | **1** |
| u03 | organic | 02/11 | **3** | 3 | **1** |
| u04 | organic | 02/11 | — | **18** | **0** |
| u05 | organic | 03/11 | **5** | 5 | **1** |
| u06 | paid | 04/11 | — | **16** | **0** |
| u07 | organic | 08/11 | **4** | 4 | **1** |
| u08 | paid | 09/11 | — | **11** | **0** |
| u09 | paid | 10/11 | **8** | 8 | **1** |
| u10 | paid | 13/11 | — | **7** | **0** |
| u11 | paid | 16/11 | — | **4** | **0** |
| u12 | paid | 18/11 | — | **2** | **0** |
| **Tổng** | 6 organic, 6 paid | | **6 first bookings** | | **6 event + 6 censored** |

**Quy ước ngày:** thời điểm đăng ký được giả định là **00:00 UTC** trong bảng, first booking xảy ra tại đúng t₀ + số ngày nguyên đã nêu. Thời gian quan sát ở người chưa có booking bằng **cutoff − signup**; sự kiện ở đúng cutoff phải mở sẽ được xem là chưa ghi nhận cho snapshot.

Không có cá nhân nào được ghi “không kích hoạt vĩnh viễn”. Sáu người `event=0` chỉ mới được quan sát đến các thời lượng 18, 16, 11, 7, 4 và 2 ngày.

### 4.2. Đối soát sự kiện trước khi tính survival

Sáu first bookings ở thời lượng:

\[
\{1,\ 2,\ 3,\ 4,\ 5,\ 8\}\text{ ngày}.
\]

Sáu mốc censor:

\[
\{2,\ 4,\ 7,\ 11,\ 16,\ 18\}\text{ ngày}.
\]

Nhìn thấy **cùng số 2 và 4** ở cả danh sách event và censor, nhưng đó là **các khách khác nhau** và các ngày lịch khác nhau. Khi xây bảng Kaplan–Meier theo **thời lượng kể từ signup**, cần xử lý **event và censor trùng thời lượng** theo convention đã chốt: người bị censor ở thời lượng \(t\) vẫn thuộc tập nguy cơ **ngay trước t**, các event ở \(t\) được tính rồi mới loại người bị censor khỏi tập nguy cơ cho các mốc sau.

### 4.3. Vì sao mốc calendar cutoff tạo ra nhiều thời lượng?

- u04 đăng ký 02/11, chưa booking đến 20/11 → theo dõi **18 ngày**.
- u10 đăng ký 13/11, chưa booking đến 20/11 → theo dõi **7 ngày**.
- u12 đăng ký 18/11, chưa booking đến 20/11 → theo dõi **2 ngày**.

Nếu gán cả ba là **“0 booking trong 7 ngày”**, u12 chưa có đủ 7 ngày để được đánh giá; điều này làm tỷ lệ kích hoạt 7 ngày của cohort đăng ký muộn bị giảm giả tạo.

## 5. Ba cách tính đơn giản và khác nhau

### 5.1. Đếm thô trên tất cả khách đến ngày chốt

Có **5 khách** quan sát được first booking **trong 7 ngày** kể từ signup: u01, u02, u03, u05, u07. u09 booking ở **ngày 8**, không thuộc chỉ số 7 ngày.

Nếu tính:

\[
\frac{5}{12}
=\boxed{41{,}67\%},
\]

đó là **tỷ lệ sự kiện 7 ngày đã nhìn thấy trên toàn bộ 12 khách ở cutoff**. Nhưng trong mẫu số có u11 mới có 4 ngày và u12 chỉ có 2 ngày theo dõi: chưa thể xem họ là **“đã thất bại trong 7 ngày”**.

### 5.2. Chỉ lấy cohort đã đủ 7 ngày

Nếu chỉ giữ khách có:

\[
t_{\mathrm{signup}}+7\text{ ngày}\le t_{\mathrm{cutoff}},
\]

ta có **10 khách** từ u01 đến u10. Trong số họ vẫn có **5 người** booking trong 7 ngày:

\[
\frac{5}{10}
=\boxed{50{,}00\%}.
\]

Đây là cách tính **complete 7-day cohort rate** dễ giải thích nếu dữ liệu event đã đầy đủ và mọi khách trong mẫu đều đủ cửa sổ. Nhưng nó chỉ mô tả **10 khách đăng ký sớm hơn**, không tự đại diện chính xác cho mọi 12 khách nếu hành vi khác nhau theo ngày đăng ký, kênh acquisition hoặc chiến dịch.

### 5.3. Chỉ lấy những ai đã kích hoạt để tính thời gian trung bình

Thời gian của sáu khách đã có first booking:

\[
\bar t_{\mathrm{observed\ activators}}
=\frac{1+2+3+5+4+8}{6}
=\frac{23}{6}
=\boxed{3{,}83\text{ ngày}}.
\]

Đây chỉ là **trung bình thời gian trong số người đã kích hoạt và được quan sát**. Nó bỏ hoàn toàn sáu khách còn đang chờ, bao gồm u04 đã chờ 18 ngày. Vì vậy **không được gọi 3,83 ngày là TTFV trung bình của toàn bộ cohort**.

Ba con số **41,67%**, **50,00%** và **3,83 ngày** không mâu thuẫn: chúng trả lời **ba câu hỏi với mẫu số và điều kiện khác nhau**. Để dùng thông tin theo dõi chưa hoàn chỉnh có hệ thống, ta chuyển sang Kaplan–Meier.

## 6. Kaplan–Meier: tỷ lệ chưa nhận giá trị theo thời gian

### 6.1. Định nghĩa đúng hướng của survival

Gọi \(T\) là thời gian đến **lần đầu nhận giá trị**, không phải thời gian đến tử vong hay churn. Survival function là:

\[
\boxed{S(t)=P(T>t)}.
\]

Ở bài này, \(S(t)\) là xác suất **chưa đạt first booking đến thời điểm t** theo định nghĩa của mô hình; do đó:

\[
\boxed{F(t)=1-S(t)=P(T\le t)}
\]

là xác suất tích lũy **đã nhận giá trị trong vòng t ngày**, dưới giả định và quy ước sự kiện phù hợp.

**Đừng đọc \(S(t)\) là retention của ứng dụng.** Trong time-to-value, “chưa xảy ra event” có thể là khách **chưa kích hoạt**, không đồng nghĩa khách còn tương tác hoặc còn sử dụng sản phẩm.

### 6.2. Tập nguy cơ (*risk set*)

Tại thời lượng \(t_j\):

- \(n_j\): số khách còn **đang được quan sát và chưa có first booking ngay trước \(t_j\)**;
- \(d_j\): số khách có **first booking** tại \(t_j\);
- \(c_j\): số khách **bị censor** tại \(t_j\).

Ước lượng Kaplan–Meier:

\[
\boxed{
\widehat S(t)=
\prod_{t_j\le t}\left(1-\frac{d_j}{n_j}\right).
}
\]

Tại thời điểm chỉ có censor \((d_j=0)\), \(\widehat S\) **không nhảy xuống**; censor chỉ làm giảm \(n_j\) tại các mốc sau.

### 6.3. Bảng risk set của bộ dữ liệu 12 khách

| Thời lượng \(t\) (ngày) | \(n_j\) ngay trước t | Event \(d_j\) | Censored \(c_j\) | \(\widehat S(t)\) | \(1-\widehat S(t)\) |
| --- | ---: | ---: | ---: | ---: | ---: |
| **1** | 12 | 1 | 0 | 0,91667 | 8,33% |
| **2** | 11 | 1 | 1 | 0,83333 | 16,67% |
| **3** | 9 | 1 | 0 | 0,74074 | 25,93% |
| **4** | 8 | 1 | 1 | 0,64815 | 35,19% |
| **5** | 6 | 1 | 0 | 0,54012 | **45,99%** |
| **7** | 5 | 0 | 1 | 0,54012 | **45,99%** |
| **8** | 4 | 1 | 0 | 0,40509 | **59,49%** |
| **11** | 3 | 0 | 1 | 0,40509 | 59,49% |
| **16** | 2 | 0 | 1 | 0,40509 | 59,49% |
| **18** | 1 | 0 | 1 | 0,40509 | 59,49% |

Đây là một bảng **số học đã dựng sẵn**. Đừng hiểu đuôi đường cong nằm ngang ở 59,49% là “vĩnh viễn sẽ chỉ 59,49% người dùng kích hoạt”: sau thời gian cuối, **không còn khách at risk để có thông tin mới**. KM không tự chứng minh điều gì về ngày 30, 60 hay 90 khi dữ liệu không đủ theo dõi.

### 6.4. Tính từng bước tại các mốc có sự kiện

Ban đầu \(S(0)=1\). Ngày 1 có 1 event trên 12 khách:

\[
\widehat S(1)=1\times\frac{11}{12}
=\boxed{0{,}91667}.
\]

Ngày 2 có 1 event, 1 censor, cùng risk set 11 **ngay trước ngày 2**:

\[
\widehat S(2)
=\frac{11}{12}\times\frac{10}{11}
=\boxed{\frac{5}{6}\approx0{,}83333}.
\]

Sau ngày 2, khách censored tại ngày 2 không còn trong risk set; vì thế ngày 3 bắt đầu với **9 khách**, không phải 10:

\[
\widehat S(3)
=\frac{5}{6}\times\frac{8}{9}
=\boxed{\frac{20}{27}\approx0{,}74074}.
\]

Ngày 4: 1 event và 1 censor trên risk set 8, tính event trước rồi loại censor:

\[
\widehat S(4)
=\frac{20}{27}\times\frac78
=\boxed{\frac{35}{54}\approx0{,}64815}.
\]

Ngày 5: risk set 6 có 1 event:

\[
\widehat S(5)
=\frac{35}{54}\times\frac56
=\boxed{\frac{175}{324}\approx0{,}54012}.
\]

Ngày 7 chỉ censor nên \(S(7)=S(5)\). Ngày 8 có 1 event trên risk set 4:

\[
\widehat S(8)
=\frac{175}{324}\times\frac34
=\boxed{\frac{175}{432}\approx0{,}40509}.
\]

### 6.5. Hai KPI thực dụng từ KM

**Xác suất đã kích hoạt trong 7 ngày:**

\[
\boxed{
\widehat F(7)=1-\frac{175}{324}
=\frac{149}{324}
\approx45{,}99\%.
}
\]

**Xác suất đã kích hoạt trong 10 ngày:**

\[
\boxed{
\widehat F(10)=1-\frac{175}{432}
=\frac{257}{432}
\approx59{,}49\%.
}
\]

Tại ngày 10, đường cong giữ giá trị sau event ngày 8. Đây là **ước lượng Kaplan–Meier có xét các điểm censor**, không phải tỷ lệ booking được quan sát chia toàn bộ 12 khách.

**Giới hạn chính:** các ước lượng chỉ có diễn giải xác suất population khi giả định censoring phù hợp (chẳng hạn không phụ thuộc thời gian đến sự kiện sau khi điều kiện hóa trên thông tin cần thiết) và cách lấy mẫu đo lường đúng. Với 12 khách, bất định rất lớn; không dùng tỷ lệ tới hai chữ số thập phân như một cam kết chính xác.

## 7. Giả định censoring độc lập quan trọng đến mức nào?

### 7.1. Tại sao chỉ “có dữ liệu ngày cuối” chưa đủ?

Kaplan–Meier dựa trên giả định rằng, **với những người còn có cơ hội quan sát ở thời điểm t**, người bị censor tại thời điểm đó có rủi ro first event tương đương với người còn theo dõi theo các điều kiện của mô hình. Thường gọi là **independent/non-informative censoring**.

Với cutoff hành chính, nhiều khách được censor vì **đăng ký muộn hơn**, không nhất thiết vì họ khó có booking. Nếu tỷ lệ booking thay đổi theo tuần đăng ký do chiến dịch, mùa vụ, nguồn traffic hoặc trạng thái sản phẩm, thì “đăng ký muộn” **có thể liên quan tới phân phối TTFV**. Vì vậy **administrative censoring không tự bảo đảm hoàn toàn không informative** nếu cohort effect tồn tại.

Cần kiểm tra hoặc điều chỉnh theo:

- ngày/tuần signup và mùa vụ;
- nguồn acquisition và market;
- thiết bị và phiên bản app;
- phân khúc khách có từ trước;
- mức đủ điều kiện sử dụng tính năng;
- các thay đổi tracking và chính sách booking.

### 7.2. Khi nào KM có thể đánh lừa?

- Khách khó thành công thường **rời ứng dụng/mất theo dõi**, nên censor liên quan trực tiếp tới TTFV.
- Khách từ một kênh paid đến trễ, vừa có **ít thời gian theo dõi** vừa có hành vi khác organic.
- Event booking của một nền tảng bị log thiếu, được ghi `event=0`.
- Tài khoản đổi user ID, làm mất các booking sau đổi.
- Đơn vị event là phiên, nhưng mẫu phân tích lại một khách/phiên, khiến người tương tác nhiều được đếm nhiều lần.
- Đóng tài khoản là sự kiện cạnh tranh ngăn kích hoạt vĩnh viễn, bị nhầm là censor độc lập.

**Không có công thức Kaplan–Meier nào sửa được định nghĩa event sai hoặc mapping danh tính sai.** Trước khi dùng kết quả, phải kiểm tra tracking và giả định quan sát.

### 7.3. Censoring khác missing hoàn toàn

Nếu không có `signup_at`, không thể xác định time zero. Nếu không có ID để join booking, thiếu event không nhất thiết là censor. Những trường hợp này nên được **quarantine, báo thiếu dữ liệu và xử lý theo contract**, không tự gán duration bằng 0 hoặc event=0.

## 8. Median TTFV và trường hợp “chưa đạt median”

### 8.1. Median được đọc từ đường KM

Median survival time theo outcome first-value là:

\[
\widehat t_{0{,}5}
=\inf\{t:\widehat S(t)\le0{,}5\}.
\]

Trong dữ liệu 12 khách:

- tại ngày 7: \(\widehat S(7)\approx0{,}54012>0{,}5\);
- tại ngày 8: \(\widehat S(8)\approx0{,}40509\le0{,}5\).

Do đó:

\[
\boxed{\widehat t_{0{,}5}=8\text{ ngày}}.
\]

**Không nói “mọi người mất tám ngày”.** Median là mốc mà ước lượng tích lũy đã đạt ít nhất 50%, không phải thời gian của từng khách.

### 8.2. Vì sao một nhóm có thể không ước lượng được median?

Chia thử thành:

- **Organic (6 khách):** u01, u02, u03, u04, u05, u07. Có **5 event** ở ngày 1, 2, 3, 4, 5 và một censor ở ngày 18; median KM **3 ngày**.
- **Paid (6 khách):** u06, u08, u09, u10, u11, u12. Chỉ có **1 event** ở ngày 8; các censor ở ngày 2, 4, 7, 11, 16. Sau ngày 8, \(\widehat S_{\mathrm{paid}}=2/3\), không xuống dưới 0,5; median **not reached/not estimable** từ dữ liệu này.

**Không thay “not reached” bằng 0 ngày, 16 ngày hay vô hạn.** Chỉ có nghĩa dữ liệu/quan sát hiện có **chưa đủ để xác định mốc 50%**, không chứng minh nhóm paid không bao giờ kích hoạt.

Các nhóm trên khác nhau theo **kênh acquisition và cả lịch signup** trong dữ liệu dựng. Không kết luận organic **gây** kích hoạt nhanh hơn: kênh không được randomize, confounding và censoring có thể khác nhau.

### 8.3. Báo cáo median phải có bối cảnh

Nên đi kèm:

- số khách, số event và số censored;
- mốc cutoff, time zero;
- thời điểm dài nhất còn at-risk;
- tỷ lệ kích hoạt ở các horizon đã chốt;
- **CI/độ bất định**, cảnh báo nhóm quá ít mẫu;
- phân biệt median chưa đạt với median không tồn tại trong giả định population.

## 9. Restricted mean: cách báo thời gian chờ khi chưa ai quan sát vô hạn

### 9.1. Vì sao trung bình không điều kiện khó ước lượng?

Thời gian trung bình đến first value trong population có thể rất lớn, **không xác định** nếu một phần người dùng sẽ không bao giờ có event, hoặc không thể ước lượng khi theo dõi ngắn và nhiều censor.

Một đại lượng hữu dụng là **restricted mean time without first value** đến horizon \(\tau\):

\[
\boxed{
\operatorname{RMST}(\tau)
=\int_0^\tau S(t)\,dt
=E[\min(T,\tau)]
}
\]

theo định nghĩa thời gian đến event phù hợp, với \(T\) có thể dài hơn \(\tau\) hoặc vô hạn. Khi người chưa đạt giá trị đến \(\tau\), họ đóng góp **\(\tau\) ngày** vào đại lượng này. Đây là **thời gian chưa có first value bị chặn ở \(\tau\)**, không phải “thời gian trung bình trong số người đã kích hoạt”.

### 9.2. Ví dụ \(\tau=10\) ngày

Sử dụng KM từ bảng:

| Khoảng thời gian (ngày) | \(S(t)\) dùng trong khoảng | Diện tích đóng góp |
| --- | ---: | ---: |
| [0, 1) | 1 | 1,00000 |
| [1, 2) | 11/12 | 0,91667 |
| [2, 3) | 5/6 | 0,83333 |
| [3, 4) | 20/27 | 0,74074 |
| [4, 5) | 35/54 | 0,64815 |
| [5, 8) | 175/324 | 1,62037 |
| [8, 10) | 175/432 | 0,81019 |
| **Tổng** | | **6,56944 ngày** |

Do đó:

\[
\boxed{
\widehat{\operatorname{RMST}}(10)
\approx6{,}57\text{ ngày chưa đạt first value trong 10 ngày đầu}.
}
\]

Ý nghĩa: theo ước lượng đường KM và giả định censoring thích hợp, trung bình **thời gian chờ được chặn ở mốc 10 ngày** là khoảng 6,57 ngày cho population đích.

**Không so 6,57 ngày với 3,83 ngày rồi kết luận dữ liệu mâu thuẫn**: 3,83 chỉ tính sáu người đã có booking và không chặn ở cùng horizon; 6,57 tích hợp xác suất chưa có booking của toàn population cho đến mốc 10 ngày.

### 9.3. RMST phù hợp khi median không đạt

Nếu một nhóm chưa đạt mốc 50%, có thể vẫn ước lượng **RMST trong một horizon đủ hỗ trợ quan sát** (ví dụ 7 hoặc 10 ngày), nhưng cần kiểm tra số khách còn at-risk, censoring và độ tin cậy ở cuối horizon. Chọn \(\tau\) **trước khi xem kết quả** và đủ ngắn so với hỗ trợ theo dõi của các nhóm cần so.

Không lấy RMST đến 30 ngày chỉ vì dashboard cho phép vẽ trục 30 ngày khi đa số khách mới được theo dõi vài ngày.

## 10. Thiết kế event tracking để TTFV có thể tái lập

### 10.1. Event contract và khóa dữ liệu

| Field | Bắt buộc ở đâu | Quy ước |
| --- | --- | --- |
| `user_id` | Cohort và booking | Khóa khách đã được xác thực hoặc pseudonymous ID theo chính sách |
| `signup_at_utc` | Bảng eligible cohort | Time zero; có nguồn chuẩn và không đổi sau backfill |
| `booking_id` | Booking | Khóa booking nghiệp vụ, không trùng logic |
| `booking_confirmed_at_utc` | Booking | **Event time** trạng thái confirmed có hiệu lực, không dùng click |
| `received_at_utc` | Log event | Thời điểm warehouse nhận log, để kiểm tra lateness |
| `booking_status` | Booking | Chỉ confirmed hợp lệ theo rule, ghi cách xử lý hủy/hoàn |
| `event_id` | Event stream | Idempotency cho retry; khác `booking_id` |
| `cohort_join_key` | Eligible users | Mapping account/identity và lịch sử thay đổi |
| `channel_at_signup` | Cohort | Channel được chốt **trước outcome**, dùng phân tầng mô tả |
| `experiment_assignment` | Nếu A/B | Nhóm đã được randomize tại/ trước time zero |
| `cutoff_at_utc` | Mọi báo cáo | Event-time cutoff và ingestion watermark có version |
| `metric_version` | Bảng/báo cáo | Để truy vết thay đổi time zero, event hoặc attribution |

Trong pipeline, một tài khoản có thể có nhiều booking; lấy **booking confirmed hợp lệ đầu tiên sau signup**. Cần phân biệt:

- event bị retry nhiều lần, giữ cùng event ID;
- một booking có nhiều status updates khác nhau;
- nhiều booking IDs hợp lệ của cùng khách;
- booking confirmed trước time zero do lỗi join;
- booking bị hủy/hoàn sau cutoff.

### 10.2. Chuỗi xử lý dữ liệu

~~~text
Eligible cohort (user_id, signup_at)
       |
       +-------------------------------+
       |                               |
       v                               v
Booking source: confirmed status    Identity/eligibility QA
       |                               |
Deduplicate booking_id / status      Stable user mapping
       |                               |
First qualifying confirmed event     No post-outcome eligibility
       |                               |
       +---------------+---------------+
                       |
                       v
                 LEFT JOIN cohort
                       |
                       v
       event-time check + administrative cutoff
                       |
                       v
        observed duration + event indicator
                       |
                       v
        at-risk table / KM / horizon / RMST
                       |
                       v
      report with cutoff, n, events, censor, CI
~~~

**LEFT JOIN từ cohort** là thiết yếu. Nếu dùng INNER JOIN bảng booking, những khách chưa kích hoạt biến mất và KPI “time-to-value” chỉ còn trên người đã kích hoạt — chính lỗi bài này cần tránh.

### 10.3. Maturity, cutoff và dữ liệu đến muộn

Nếu báo cáo F(7) theo cách **complete 7-day cohort**:

\[
t_{\mathrm{signup}}+7\text{ ngày}
\le t_{\mathrm{cutoff}}.
\]

Nếu dùng Kaplan–Meier, người chỉ có 2 ngày theo dõi được đóng góp thông tin **đến ngày 2** và censor sau đó, dưới giả định cần thiết; họ **không bị gắn “0 sau 7 ngày”**.

Hai thời điểm cần phân biệt:

- **event-time cutoff:** booking xảy ra trước thời điểm nào mới được coi nằm trong snapshot;
- **ingestion watermark/cutoff:** những event xảy ra trước đó nhưng đến warehouse muộn có được tái xử lý không.

Một booking đến muộn có thể đổi một dòng từ `event=0, duration=10` thành `event=1, duration=8`. Không thể xem đó đơn giản là hiệu quả sản phẩm tự tăng sau hai ngày. Báo cáo phải ghi **data version và cutoff**.

## 11. Thực hành Python: dựng dữ liệu, Kaplan–Meier và các KPI

Các ô dưới đây dùng **pandas**, **NumPy**, **SciPy** và **matplotlib**. Không cần file ngoài hoặc truy cập mạng. Để người học kiểm tra được phép tính tay, ta viết một hàm Kaplan–Meier dựa trên risk set; **production có thể dùng thư viện survival chuyên dụng như lifelines hoặc scikit-survival**, nhưng phải đối chiếu tie conventions, censoring và đúng metric.

**Mã minh họa chưa được thực thi trong lượt viết Markdown này.** Các assertion thể hiện kết quả kỳ vọng và nên được chạy khi thực hành/QA chuyên môn; với dữ liệu thực cần thêm validation về đồng hồ, định danh và event source.

### Ô 1 — Chốt metric contract và cutoff

~~~python
import numpy as np
import pandas as pd
from scipy.stats import norm

CUTOFF_UTC = pd.Timestamp("2026-11-20T00:00:00Z")
HORIZON_7D = 7
HORIZON_10D = 10

METRIC_PLAN = {
    "metric_name": "first_confirmed_booking_ttfv_v1",
    "population": "eligible signed-up accounts",
    "unit": "user_id",
    "time_zero": "signup_at_utc",
    "event": "first qualifying booking_confirmed",
    "event_time_rule": "event_at >= signup_at and event_at < cutoff",
    "outcome_windows_days": [7, 10],
    "cutoff_utc": str(CUTOFF_UTC),
    "censor_type": "administrative at analytic cutoff",
    "time_unit": "days since signup (24-hour durations)",
    "cohort_join": "LEFT JOIN eligible users to first booking",
    "method": "Kaplan-Meier under independent censoring",
}

assert METRIC_PLAN["unit"] == "user_id"
assert HORIZON_7D < HORIZON_10D
assert CUTOFF_UTC.tzinfo is not None

print(pd.Series(METRIC_PLAN).to_string())
~~~

**Ngày** trong bài nghĩa là **24 giờ kể từ signup**, không phải “số nhãn ngày lịch” nếu người dùng đăng ký lúc 23:59. Đơn vị này phải thống nhất với dashboard, event timestamp và phép tính maturity.

### Ô 2 — Tạo 12 khách, ngày đăng ký và first booking

~~~python
records = [
    # user_id, channel, signup UTC date, first value delay days
    ("u01", "organic", "2026-11-01", 1),
    ("u02", "organic", "2026-11-01", 2),
    ("u03", "organic", "2026-11-02", 3),
    ("u04", "organic", "2026-11-02", None),
    ("u05", "organic", "2026-11-03", 5),
    ("u06", "paid",    "2026-11-04", None),
    ("u07", "organic", "2026-11-08", 4),
    ("u08", "paid",    "2026-11-09", None),
    ("u09", "paid",    "2026-11-10", 8),
    ("u10", "paid",    "2026-11-13", None),
    ("u11", "paid",    "2026-11-16", None),
    ("u12", "paid",    "2026-11-18", None),
]

users = pd.DataFrame(records, columns=[
    "user_id", "channel_at_signup", "signup_date",
    "first_booking_delay_days",
])

users["signup_at_utc"] = pd.to_datetime(
    users["signup_date"], utc=True,
)
users["first_booking_at_utc"] = (
    users["signup_at_utc"]
    + pd.to_timedelta(
        users["first_booking_delay_days"], unit="D",
    )
)

assert len(users) == 12
assert users["user_id"].is_unique
assert users["signup_at_utc"].notna().all()
assert users["channel_at_signup"].value_counts().to_dict() == {
    "organic": 6, "paid": 6
}

print(users[[
    "user_id", "channel_at_signup",
    "signup_at_utc", "first_booking_at_utc"
]].to_string(index=False))
~~~

Ở hệ thống thật, `first_booking_at_utc` cần được lấy từ **booking source** bằng khóa user/booking và quy tắc trạng thái, không phải cột delay được tác giả nhập sẵn như ví dụ.

### Ô 3 — Tính event indicator và observed duration

~~~python
users["has_observed_first_value"] = (
    users["first_booking_at_utc"].notna()
    & users["first_booking_at_utc"].ge(
        users["signup_at_utc"]
    )
    & users["first_booking_at_utc"].lt(CUTOFF_UTC)
)

users["available_followup_days"] = (
    (CUTOFF_UTC - users["signup_at_utc"])
    .dt.total_seconds() / 86_400
)

event_duration = (
    (users["first_booking_at_utc"] - users["signup_at_utc"])
    .dt.total_seconds() / 86_400
)

users["duration_days"] = np.where(
    users["has_observed_first_value"],
    event_duration,
    users["available_followup_days"],
)
users["event"] = users[
    "has_observed_first_value"
].astype(int)

assert users["available_followup_days"].ge(0).all()
assert users["duration_days"].ge(0).all()
assert users["event"].isin([0, 1]).all()
assert int(users["event"].sum()) == 6
assert int((users["event"] == 0).sum()) == 6

expected_durations = [1, 2, 3, 18, 5, 16, 4, 11, 8, 7, 4, 2]
np.testing.assert_allclose(
    users["duration_days"].to_numpy(),
    expected_durations,
)

print(users[[
    "user_id", "duration_days", "event",
    "available_followup_days"
]].to_string(index=False))
~~~

Tại cutoff chưa có booking, duration = **thời gian theo dõi đã có**, **không phải thời gian cuối cùng đến booking**. Cờ `event=0` là trạng thái censored theo snapshot, không phải chứng minh không có giá trị trong tương lai.

### Ô 4 — Đối chiếu ba phép tính đơn giản

~~~python
observed_7d = (
    users["event"].eq(1)
    & users["duration_days"].le(HORIZON_7D)
)

naive_all_users_7d = observed_7d.mean()

users["mature_for_7d"] = (
    users["available_followup_days"] >= HORIZON_7D
)

matured_cohort = users.loc[users["mature_for_7d"]]
matured_7d = (
    matured_cohort["event"].eq(1)
    & matured_cohort["duration_days"].le(HORIZON_7D)
).mean()

mean_activated_only = float(
    users.loc[users["event"].eq(1), "duration_days"].mean()
)

assert observed_7d.sum() == 5
assert np.isclose(naive_all_users_7d, 5 / 12)
assert int(users["mature_for_7d"].sum()) == 10
assert np.isclose(matured_7d, 5 / 10)
assert np.isclose(mean_activated_only, 23 / 6)

print("Naive event count / all users:", naive_all_users_7d)
print("Matured 7d cohort rate:", matured_7d)
print("Mean among observed activators:", mean_activated_only)
~~~

Không dùng trung bình 3,83 ngày như “TTFV của tất cả khách”. Cũng không nên ép tỷ lệ cohort matured 50% bằng tỷ lệ KM: **cách lấy tập và giả định khác nhau**, đặc biệt khi ngày signup/kênh acquisition thay đổi theo thời gian.

### Ô 5 — Hàm Kaplan–Meier với event/censor trùng thời lượng

~~~python
def km_table(frame, duration_col="duration_days", event_col="event"):
    """
    Kaplan-Meier với thời lượng >=0, event=1 hoặc 0.
    Censor ở cùng thời lượng t vẫn ở trong risk set ngay trước t;
    tính event tại t rồi mới loại censor cho các mốc sau.
    """
    durations = frame[duration_col].to_numpy(dtype=float)
    event = frame[event_col].to_numpy(dtype=int)

    if len(durations) == 0:
        raise ValueError("Không thể ước lượng KM trên cohort rỗng")
    if not np.isfinite(durations).all():
        raise ValueError("Duration phải hữu hạn")
    if np.any(durations < 0) or not np.isin(event, [0, 1]).all():
        raise ValueError("Duration hoặc event indicator không hợp lệ")

    survival = 1.0
    rows = []
    for t in np.sort(np.unique(durations)):
        at_risk = int(np.sum(durations >= t))
        n_event = int(np.sum((durations == t) & (event == 1)))
        n_censored = int(np.sum((durations == t) & (event == 0)))

        if n_event > at_risk:
            raise ValueError("Event lớn hơn risk set")

        if n_event:
            survival *= 1 - n_event / at_risk

        rows.append({
            "time_days": float(t),
            "n_at_risk": at_risk,
            "n_event": n_event,
            "n_censored": n_censored,
            "survival": survival,
            "activation_cdf": 1 - survival,
        })

    return pd.DataFrame(rows)

km = km_table(users)

assert int(km["n_event"].sum()) == 6
assert int(km["n_censored"].sum()) == 6
assert km["survival"].between(0, 1).all()
assert km["survival"].diff().fillna(0).le(1e-12).all()

print(km.round(5).to_string(index=False))
~~~

Đây là một **ước lượng product-limit** theo dữ liệu quan sát, không phải phép chia số booking cho số khách ban đầu tại mọi thời điểm. Mỗi event làm thay đổi survival theo risk set còn lại; censor làm risk set ở các mốc sau nhỏ đi.

### Ô 6 — Kiểm tra risk set, ties và các phân số KM

~~~python
by_time = km.set_index("time_days")

expected_risk = {
    1.0: 12,
    2.0: 11,
    3.0: 9,
    4.0: 8,
    5.0: 6,
    7.0: 5,
    8.0: 4,
    11.0: 3,
    16.0: 2,
    18.0: 1,
}

for t, expected in expected_risk.items():
    assert int(by_time.loc[t, "n_at_risk"]) == expected

assert int(by_time.loc[2.0, "n_event"]) == 1
assert int(by_time.loc[2.0, "n_censored"]) == 1
assert int(by_time.loc[4.0, "n_event"]) == 1
assert int(by_time.loc[4.0, "n_censored"]) == 1

assert np.isclose(by_time.loc[1.0, "survival"], 11 / 12)
assert np.isclose(by_time.loc[2.0, "survival"], 5 / 6)
assert np.isclose(by_time.loc[3.0, "survival"], 20 / 27)
assert np.isclose(by_time.loc[4.0, "survival"], 35 / 54)
assert np.isclose(by_time.loc[5.0, "survival"], 175 / 324)
assert np.isclose(by_time.loc[8.0, "survival"], 175 / 432)
assert np.isclose(
    by_time.loc[7.0, "survival"],
    by_time.loc[5.0, "survival"],
)

print("All risk-set / tie checks: PASS")
~~~

Lưu ý ở t=2, một khách có event và một khách khác censored **cùng thời lượng**. Cả hai thuộc risk set ngay trước thời điểm đó. Nếu loại censor **trước khi tính sự kiện cùng t**, mẫu số sẽ nhỏ hơn và dẫn tới đường KM khác.

### Ô 7 — Hàm đọc \(S(t)\) và tỷ lệ đã kích hoạt theo horizon

~~~python
def km_survival_at(km_frame, horizon_days):
    if horizon_days < 0:
        raise ValueError("Horizon không âm")
    past = km_frame.loc[
        km_frame["time_days"].le(horizon_days)
    ]
    if past.empty:
        return 1.0
    return float(past["survival"].iloc[-1])

def km_activation_at(km_frame, horizon_days):
    return 1.0 - km_survival_at(km_frame, horizon_days)

activation_7d = km_activation_at(km, HORIZON_7D)
activation_10d = km_activation_at(km, HORIZON_10D)

assert np.isclose(activation_7d, 149 / 324)
assert np.isclose(activation_10d, 257 / 432)
assert activation_10d >= activation_7d

print(f"KM activation by 7d: {activation_7d:.2%}")
print(f"KM activation by 10d: {activation_10d:.2%}")
~~~

Hàm trả về **ước lượng KM ở horizon được hỏi**, không ngoại suy tăng trưởng sau mốc quan sát. Khi horizon nằm sau thời điểm risk set đã về 0, việc trả đường phẳng **không có nghĩa đã học được xác suất dài hạn**; cần kiểm tra hỗ trợ theo dõi.

### Ô 8 — Vẽ đường chưa nhận giá trị và mốc 7/10 ngày

~~~python
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

plot_x = np.r_[0.0, km["time_days"].to_numpy()]
plot_s = np.r_[1.0, km["survival"].to_numpy()]
plot_f = 1.0 - plot_s

fig, ax = plt.subplots(figsize=(9, 5))
ax.step(
    plot_x, plot_f, where="post",
    label="Estimated activation F(t) = 1 - KM S(t)",
)
ax.axvline(7, linestyle="--", label="Day 7")
ax.axvline(10, linestyle=":", label="Day 10")
ax.scatter(
    [7, 10], [activation_7d, activation_10d],
    zorder=3,
)

ax.yaxis.set_major_formatter(PercentFormatter(xmax=1))
ax.set_xlim(0, 18)
ax.set_ylim(0, 1)
ax.set(
    xlabel="Ngày kể từ signup (24 giờ/ngày)",
    ylabel="Ước lượng tích lũy đã nhận first value",
    title="First booking confirmed: Kaplan–Meier (12 khách giả định)",
)
ax.legend()
plt.tight_layout()
plt.show()
~~~

Đường \(F(t)=1-S(t)\) **tăng khi có booking**, không tăng tại thời điểm chỉ có censor. Với 12 người, đường bước có ít bậc và một event ở cuối có thể khiến tỷ lệ nhảy lớn; hãy thêm bảng n-at-risk và CI khi trình bày cho stakeholder.

### Ô 9 — Median TTFV và kiểm tra “not reached”

~~~python
def km_median(km_frame):
    reached = km_frame.loc[
        km_frame["survival"].le(0.5)
    ]
    if reached.empty:
        return np.nan
    return float(reached["time_days"].iloc[0])

median_ttfv_days = km_median(km)
assert median_ttfv_days == 8.0

at_7 = km_survival_at(km, 7)
at_8 = km_survival_at(km, 8)
assert at_7 > 0.5
assert at_8 <= 0.5

print("Estimated KM median TTFV:", median_ttfv_days, "days")
~~~

Hàm trả `np.nan` nếu đường chưa xuống 50%; khi báo cáo hiển thị **“chưa đạt median”**, không biến `NaN` thành 0. Median phụ thuộc dữ liệu và time zero đã chốt, không phải “tốc độ của mọi khách”.

### Ô 10 — Tính restricted mean waiting time đến ngày 10

~~~python
def km_restricted_mean(km_frame, tau_days):
    """Tích phân step function S(t) từ 0 tới tau."""
    if tau_days <= 0:
        raise ValueError("tau cần dương")

    previous_t = 0.0
    s_previous = 1.0
    area = 0.0

    for row in km_frame.itertuples(index=False):
        t = float(row.time_days)
        if t > tau_days:
            break
        area += (t - previous_t) * s_previous
        previous_t = t
        s_previous = float(row.survival)

    area += (tau_days - previous_t) * s_previous
    return float(area)

rmst_10d = km_restricted_mean(km, tau_days=10)

assert np.isclose(rmst_10d, 6.569444444444445)
assert 0 <= rmst_10d <= 10
assert rmst_10d > mean_activated_only

print("Restricted mean waiting time by 10d:", rmst_10d)
~~~

Hàm tích phân **độ cao S trước mỗi lần nhảy** trên khoảng tương ứng; nếu event đúng tại một đầu mút, điểm đơn không ảnh hưởng diện tích. Kết quả **6,57 ngày** không phải “mean conditional on activation” — đây là **thời gian chưa đạt first value, bị chặn ở 10 ngày**.

### Ô 11 — Đối chiếu ba tỷ lệ và hai loại “thời gian trung bình”

~~~python
comparison = pd.DataFrame([
    {
        "metric": "7d raw observed events / all signups",
        "value": float(naive_all_users_7d),
        "unit": "share",
    },
    {
        "metric": "7d mature-only cohort conversion",
        "value": float(matured_7d),
        "unit": "share",
    },
    {
        "metric": "KM activation by day 7",
        "value": float(activation_7d),
        "unit": "share",
    },
    {
        "metric": "Mean observed time among activators",
        "value": float(mean_activated_only),
        "unit": "days",
    },
    {
        "metric": "Restricted mean waiting time by day 10",
        "value": float(rmst_10d),
        "unit": "days",
    },
])

assert comparison.shape == (5, 3)
assert set(comparison["unit"]) == {"share", "days"}
assert np.isclose(comparison.loc[0, "value"], 5 / 12)
assert np.isclose(comparison.loc[1, "value"], 0.5)
assert np.isclose(comparison.loc[2, "value"], 149 / 324)

print(comparison.round(4).to_string(index=False))
~~~

**Cảnh báo về đơn vị:** không vẽ 0,46 (tỷ lệ) và 6,57 (ngày) trên cùng trục Y rồi diễn giải mức cao/thấp. Những đại lượng này **khác estimand và khác đơn vị**.

### Ô 12 — Greenwood và khoảng tin cậy gần đúng cho KM

Với các mốc có event và \(n_j>d_j\), công thức Greenwood cho phương sai survival:

\[
\widehat{\operatorname{Var}}\{\widehat S(t)\}
=\widehat S(t)^2
\sum_{t_j\le t}
\frac{d_j}{n_j(n_j-d_j)}.
\]

Một cách dựng CI thường dùng là biến đổi **log–log**, rồi chuyển ngược về survival. Với cohort chỉ 12 khách, đây vẫn là **xấp xỉ với độ bất định lớn**, không thay thế suy luận chính xác trong mọi tình huống.

~~~python
zcrit = float(norm.ppf(0.975))

km_ci = km.copy()
terms = np.where(
    km_ci["n_event"].to_numpy() > 0,
    km_ci["n_event"].to_numpy()
    / (
        km_ci["n_at_risk"].to_numpy()
        * (
            km_ci["n_at_risk"].to_numpy()
            - km_ci["n_event"].to_numpy()
        )
    ),
    0.0,
)
# Dữ liệu bài không có lần nào n_at_risk == n_event > 0.
assert np.isfinite(terms).all()
km_ci["greenwood_sum"] = np.cumsum(terms)

valid = (
    km_ci["survival"].gt(0)
    & km_ci["survival"].lt(1)
)
km_ci["survival_ci_lower"] = np.nan
km_ci["survival_ci_upper"] = np.nan

s_vals = km_ci.loc[valid, "survival"].to_numpy()
g_vals = km_ci.loc[valid, "greenwood_sum"].to_numpy()

loglog = np.log(-np.log(s_vals))
se_loglog = np.sqrt(g_vals) / np.abs(np.log(s_vals))

# Survival lower/upper đảo chiều của khoảng biến đổi.
km_ci.loc[valid, "survival_ci_lower"] = np.exp(
    -np.exp(loglog + zcrit * se_loglog)
)
km_ci.loc[valid, "survival_ci_upper"] = np.exp(
    -np.exp(loglog - zcrit * se_loglog)
)

assert km_ci.loc[valid, "survival_ci_lower"].le(
    km_ci.loc[valid, "survival"]
).all()
assert km_ci.loc[valid, "survival_ci_upper"].ge(
    km_ci.loc[valid, "survival"]
).all()

# Đổi sang CI cho activation F=1-S: đảo hai đầu.
km_ci["activation_ci_lower"] = (
    1 - km_ci["survival_ci_upper"]
)
km_ci["activation_ci_upper"] = (
    1 - km_ci["survival_ci_lower"]
)

print(km_ci[[
    "time_days", "n_at_risk", "survival",
    "survival_ci_lower", "survival_ci_upper",
]].round(4).to_string(index=False))
~~~

**Điểm kỹ thuật:** công thức trên không xử lý tự động trường hợp \(\widehat S=0\) hoặc \(=1\), và CI thường rộng/bất ổn khi risk set nhỏ. Khi dùng thư viện survival ở production, kiểm tra cách tính CI, ties, number-at-risk và quy tắc ngoại suy; không tự áp dụng CI Wald thường trực tiếp lên F ở đuôi đường cong mà không suy xét.

### Ô 13 — Kaplan–Meier theo kênh, phát hiện median chưa đạt

~~~python
channel_km = {
    channel: km_table(group)
    for channel, group in users.groupby("channel_at_signup")
}

channel_summary = pd.DataFrame([
    {
        "channel": channel,
        "n_users": len(users.loc[
            users["channel_at_signup"].eq(channel)
        ]),
        "n_activated": int(users.loc[
            users["channel_at_signup"].eq(channel), "event"
        ].sum()),
        "km_activation_10d": km_activation_at(curve, 10),
        "km_median_days": km_median(curve),
    }
    for channel, curve in channel_km.items()
])

organic = channel_summary.set_index("channel").loc["organic"]
paid = channel_summary.set_index("channel").loc["paid"]

assert organic["n_users"] == 6
assert paid["n_users"] == 6
assert organic["n_activated"] == 5
assert paid["n_activated"] == 1
assert organic["km_median_days"] == 3.0
assert pd.isna(paid["km_median_days"])

print(channel_summary.round(4).to_string(index=False))
~~~

Nhóm paid có **1 sự kiện** và nhiều khách còn ít ngày theo dõi: median chưa đạt. Không biến điều đó thành “khách paid không nhận được giá trị”. **Kênh không được randomize** và trong dữ liệu ví dụ kênh liên quan lịch signup, nên so khác biệt mô tả **không tự là tác động nhân quả của kênh**.

### Ô 14 — Vẽ đường theo kênh và bảng risk set

~~~python
fig, ax = plt.subplots(figsize=(9, 5))

for channel, curve in sorted(channel_km.items()):
    xx = np.r_[0.0, curve["time_days"].to_numpy()]
    ff = np.r_[0.0, curve["activation_cdf"].to_numpy()]
    ax.step(
        xx, ff, where="post",
        label=f"{channel}: n=6 (descriptive)",
    )

ax.axvline(7, linestyle="--", label="Day 7")
ax.set(
    xlabel="Ngày kể từ signup",
    ylabel="KM cumulative first booking",
    title="Hai kênh: mô tả, không so sánh nhân quả",
)
ax.set_xlim(0, 18)
ax.set_ylim(0, 1)
ax.yaxis.set_major_formatter(PercentFormatter(1))
ax.legend()
plt.tight_layout()
plt.show()

# Bảng số còn theo dõi ngay trước ngày 7 và ngày 10
# được đọc từ dữ liệu/sự kiện đã phiên hóa theo thời lượng.
def at_risk_at(frame, t):
    return int((frame["duration_days"] >= t).sum())

for channel, group in users.groupby("channel_at_signup"):
    print(
        channel,
        "n_at_risk_before_7=", at_risk_at(group, 7),
        "n_at_risk_before_10=", at_risk_at(group, 10),
    )
~~~

Nếu vẽ hai đường, phải nói rõ **kênh thu hút khách** có thể đi kèm khác biệt mix, mùa vụ và tracking. Khi các nhóm có lịch tuyển khác nhau, giả định censoring theo nhóm cần được đánh giá; đường cong đẹp không thay thế điều đó.

### Ô 15 — Sự kiện booking đến muộn có thể thay đổi cả KM

Giả sử first booking của u09 **xảy ra ngày 18/11 (8 ngày sau đăng ký)** nhưng warehouse chỉ **nhận event ngày 21/11**, tức **sau cutoff báo cáo 20/11**. Nếu snapshot dùng dữ liệu đã ingest đến ngày 20/11 mà không có cơ chế xử lý late events, u09 có thể bị nhận nhầm là **chưa kích hoạt trong 10 ngày**.

~~~python
late_snapshot = users.copy()

# u09 thật sự có first booking tại day 8 (Nov 18),
# nhưng event đến warehouse Nov 21 > data cutoff Nov 20.
late_booking_received_at = pd.Timestamp(
    "2026-11-21T00:00:00Z"
)
assert late_booking_received_at > CUTOFF_UTC

u09_mask = late_snapshot["user_id"].eq("u09")
assert int(u09_mask.sum()) == 1

# Mô phỏng snapshot KHÔNG CÓ event u09.
late_snapshot.loc[u09_mask, "event"] = 0
late_snapshot.loc[
    u09_mask, "duration_days"
] = late_snapshot.loc[
    u09_mask, "available_followup_days"
]

km_late_snapshot = km_table(late_snapshot)
late_activation_10d = km_activation_at(
    km_late_snapshot, 10
)

assert np.isclose(
    late_activation_10d, 149 / 324
)
assert late_activation_10d < activation_10d

print("Complete event data F(10):", round(activation_10d, 4))
print("Late-event-missing snapshot F(10):",
      round(late_activation_10d, 4))
~~~

Đây là **lỗi completeness của nguồn dữ liệu**, không phải “một phương pháp censoring thay thế hợp lệ”. Khi u09 được backfill, chỉ số F(10) trong ví dụ chuyển từ khoảng **45,99%** về **59,49%**. Cần watermark, nguồn booking authoritative, tỷ lệ event đến muộn và version snapshot; **không diễn giải thay đổi do backfill thành tăng trưởng sản phẩm**.

### Ô 16 — Bảng bàn giao kết quả với cảnh báo phương pháp

~~~python
handoff = pd.DataFrame([{
    "metric_version": METRIC_PLAN["metric_name"],
    "population": METRIC_PLAN["population"],
    "first_value_event": METRIC_PLAN["event"],
    "time_zero": METRIC_PLAN["time_zero"],
    "cutoff_utc": str(CUTOFF_UTC),
    "n_users": int(len(users)),
    "n_observed_events": int(users["event"].sum()),
    "n_right_censored": int(users["event"].eq(0).sum()),
    "naive_7d_observed": float(naive_all_users_7d),
    "matured_cohort_7d": float(matured_7d),
    "km_activation_7d": float(activation_7d),
    "km_activation_10d": float(activation_10d),
    "km_median_ttfv_days": float(median_ttfv_days),
    "rmst_waiting_10d_days": float(rmst_10d),
    "assumption": "independent censoring + event completeness",
    "business_claim": "descriptive; no causal attribution",
}])

assert handoff.shape == (1, 16)
assert handoff.loc[0, "n_users"] == 12
assert handoff.loc[0, "n_observed_events"] == 6
assert handoff.loc[0, "n_right_censored"] == 6
assert np.isclose(
    handoff.loc[0, "km_activation_7d"], 149 / 324
)
assert np.isclose(
    handoff.loc[0, "km_activation_10d"], 257 / 432
)
assert np.isclose(
    handoff.loc[0, "rmst_waiting_10d_days"],
    6.569444444444445,
)

print(handoff.round(4).to_string(index=False))
~~~

Báo cáo production cần thêm **số ở risk set theo horizon**, đường KM và CI, tỷ lệ missing/late events, nguồn booking, chính sách hủy, số người đủ điều kiện, nhóm khách, loại censoring và kiểm tra tính ổn định theo cohort. Không dùng một tỷ lệ đẹp như 59,49% mà thiếu cutoff và dữ liệu theo dõi.

## 12. So sánh các cohort và phân khúc mà không đánh đồng sự khác biệt

### 12.1. So các kênh là quan sát, không phải randomization

Nếu organic có đường TTFV nhanh hơn paid, có thể do:

- khác đặc điểm khách và ý định đặt phòng;
- khác chương trình khuyến mãi và loại tin được xem;
- khác tuần đăng ký, mùa cao điểm/thấp điểm;
- khác phiên bản UI và tỷ lệ lỗi tracking;
- khác thời gian theo dõi hoặc xác suất rời hệ thống.

**Không nói:** “Chi tiền cho organic sẽ làm khách nhận giá trị nhanh hơn”. Organic/paid là một phân nhóm quan sát; causal effect của channel không được nhận diện chỉ bằng KM.

### 12.2. Log-rank test trả lời câu hỏi nào?

**Log-rank** so sánh hai đường survival dưới giả định phù hợp về **independent censoring, risk sets và cấu trúc quan sát**. Nó thường nhạy với chênh lệch hazard tích lũy theo thời gian; hiệu năng và diễn giải phụ thuộc cách hazard khác nhau.

- Log-rank p-value nhỏ **không xác nhận** một effect causal nếu kênh không randomize.
- Không chỉ dùng p-value; phải báo **đường, at-risk, effect size** và cửa sổ.
- Nếu đường survival **giao nhau**, proportional hazards không phù hợp và log-rank có thể không tóm được khác biệt hữu ích; cân nhắc RMST tại horizon chốt trước, weighted log-rank có kế hoạch, hoặc phương pháp khác.
- Với **12 khách**, kiểm định nhiều phân khúc có độ bất định lớn và dễ bị cách xử lý ties chi phối; bài không dùng p-value subgroup làm kết luận.

### 12.3. Cox proportional hazards có ý nghĩa gì?

Mô hình Cox cho hazard first event:

\[
h(t\mid X)=h_0(t)\exp(\beta^\top X).
\]

Hazard ở đây là **tốc độ tức thời xảy ra first booking trong những khách chưa booking ngay trước t** theo mô hình, không phải xác suất booked trong 7 ngày.

Một hazard ratio \(>1\) có thể được diễn giải như **hazard first booking cao hơn** theo giả định proportional hazards, **không phải xác suất kích hoạt cao hơn cùng một tỷ lệ tương đối**. Cần kiểm tra giả định PH, calendar cohort, các biến đo trước time zero và clustering. Nếu dùng biến thời gian thay đổi, phải xử lý đúng để tránh immortal time và post-treatment bias.

### 12.4. Khi so biến thể A/B

Với A/B randomize theo user, muốn biết tính năng tăng tốc first value:

1. Dùng đúng cohort đã được randomize và eligible, giữ ITT.
2. Time zero là **assignment** hoặc mốc trước treatment được chốt, thống nhất hai nhánh; không chọn “lần đầu nhìn tính năng” hậu assignment làm điểm bắt đầu nếu dễ selection.
3. Xác định first value event **độc lập với biến thể**.
4. Đo đủ event-time, watermark, cohort maturity và cơ chế censoring theo nhánh.
5. Chốt estimand: **F(7) khác nhau**, **RMST(14) khác nhau** hay hazard ratio? Chúng không tương đương.
6. Dùng phương pháp và CI thích hợp với phân bổ/censoring/cluster, lịch nhìn và multiple testing.
7. Xem guardrail: booking hủy, lỗi thanh toán, crash, complaint, chất lượng kỳ lưu trú.
8. Báo uncertainty và kiểm tra giả định censoring nếu variant làm thay đổi khả năng theo dõi.

**Không đổi primary metric A/B từ user-level conversion sang “trung bình ngày của riêng người converted”** chỉ vì số đó giảm; subset converted là một nhóm **được xác định bởi outcome hậu randomization** và có thể chịu selection.

## 13. Những vấn đề nâng cao: competing risks, interval censoring, left truncation

### 13.1. Competing risks và user churn

Nếu trạng thái “tài khoản bị đóng vĩnh viễn” khiến booking không thể xảy ra, đó có thể là competing event. Đối với tỷ lệ booking trước ngày 30, **cumulative incidence** của booking trong bối cảnh sự kiện cạnh tranh thường phù hợp hơn \(1-S_{\mathrm{KM}}\) nếu ta coi competing event như censor.

Cần thống nhất: tài khoản đóng có thể được khôi phục hay không, vẫn có booking hợp lệ sau đó hay không, sự kiện nào thực sự **ngăn** booking và event nào chỉ là dấu hiệu disengagement.

### 13.2. Interval censoring

Nếu chỉ biết khách đã có booking **giữa hai lần đồng bộ**, không có event time chính xác, TTFV có thể được xác định trong một **khoảng** chứ không phải tại một ngày. Việc tự dùng ngày sync làm event time sẽ gây sai lệch. Cần phương pháp **interval-censored survival** hoặc nguồn event chính xác hơn.

### 13.3. Left truncation/delayed entry

Nếu hệ thống chỉ bắt đầu theo dõi sau khi tài khoản đã hoạt động một thời gian, hoặc chỉ lấy khách đã từng mở App vào một ngày sau đăng ký, cohort có thể bị **left truncation/selection**. Người đã kích hoạt trước lúc bắt đầu quan sát có thể bị loại, khiến phân phối time-to-value được ước lượng trên người sống sót/đủ điều kiện vào muộn, không phải population signup ban đầu.

Không gán thời điểm bắt đầu theo dõi bằng signup khi **log trước signup thực tế không đầy đủ**, rồi dùng KM như thể mọi người đều được quan sát từ t₀.

### 13.4. Recurrent events và second value

First booking là một sự kiện xảy ra **tối đa một lần cho mỗi user**. Những booking tiếp theo có thể phân tích bằng:

- thời gian tới **booking thứ hai**;
- số booking trong 30 ngày;
- frequency/repeat conversion;
- recurrent event models hoặc multi-state model.

Đó là câu hỏi **engagement/retention sau kích hoạt**, không phải first-time activation. Tách milestone để tránh “TTFV lần đầu” bị reset mỗi khi khách quay lại.

### 13.5. Không có giá trị bao giờ là một khả năng thật

Trong một số sản phẩm, có một phần account **sẽ không bao giờ** có first value, kể cả nếu theo dõi rất lâu. Khi đó đường survival có thể có plateau thực hoặc thời gian đến event có mass ở \(T=\infty\). Với dữ liệu chỉ 18 ngày, một plateau của KM **không đủ** để khẳng định cure fraction; cần follow-up dài hơn và mô hình thích hợp nếu muốn ước lượng tỷ lệ không bao giờ kích hoạt.

## 14. Các bẫy diễn giải thường gặp

| Cách làm hoặc phát biểu | Vì sao nguy hiểm? | Cách đúng hơn |
| --- | --- | --- |
| Chỉ lấy trung bình ngày của khách đã kích hoạt | Bỏ người còn chờ, đổi estimand | Báo F(t), median KM, RMST với censoring |
| Coi mọi event=0 là chưa bao giờ nhận giá trị | Chưa đủ theo dõi không phải thất bại vĩnh viễn | Right censoring đúng |
| Gán khách mới 2 ngày là “không activated trong 7 ngày” | Window chưa mature | Cohort mature hoặc KM với giả định |
| Lấy `signup_at` khác định nghĩa giữa các nền tảng | Time zero không thống nhất | Chốt event source và eligibility |
| Coi click hoặc page view là “giá trị đầu tiên” vì dễ đo | Proxy có thể quá yếu | Milestone meaningful và guardrail |
| Quên booking hủy/hoàn | “Confirmed” chưa đồng nghĩa giá trị thực | Chốt trạng thái/định nghĩa và sensitivity |
| Dùng INNER JOIN bảng booking | Loại toàn bộ khách chưa kích hoạt | LEFT JOIN eligible cohort |
| Không chống trùng booking/event | Một khách có nhiều status/retry bị đếm sai | First qualifying booking per user |
| Dùng received time thay event time | Log đến muộn tạo TTFV dài giả | Event-time + ingestion watermark |
| Coi booking không về kho là censoring hợp lệ | Đây là missing data/source failure | QA và reprocess/backfill |
| Đọc 1−KM như xác suất booking khi churn là competing event | Có thể overestimate cumulative incidence | Competing-risk CIF phù hợp |
| Lấy đường KM sau khi risk set=0 để dự báo ngày 90 | Không còn thông tin | Chỉ báo horizon có support |
| Không báo số at risk ở cuối đường | Đuôi cong có thể dựa trên vài khách | Bảng risk set, CI, censor marks |
| Gọi median not reached là 0 ngày hoặc vô hạn | Không xác định được từ dữ liệu | Ghi “chưa đạt median” |
| So paid/organic rồi kết luận channel gây hiệu quả | Observational confounding | Chỉnh biến hoặc thí nghiệm nếu nhận diện |
| Trong A/B chọn time zero sau exposure | Hậu randomization selection/immortal time | ITT time zero đã chốt |
| Thấy hazard ratio 1,3 và báo tỷ lệ 7 ngày tăng 30% | HR khác RR của F(7) | Trình bày đúng estimand |
| Xem nhiều lần rồi đổi horizon cho F(t) đẹp | Multiple testing/peeking | Pre-specify horizon và analysis plan |
| “RMST 6,57 nghĩa sáu người mất 6,57 ngày” | RMST tính cả người chưa activated đến τ | Ghi “waiting time bị chặn ở 10 ngày” |
| Không kiểm tra calendar signup/kênh | Administrative censoring có thể liên quan outcome | Stratification/sensitivity và giả định |
| Đọc 59,49% như con số chính xác | 12 khách, CI rộng và nhiều censor | Báo uncertainty và kích thước mẫu |

## 15. Bài tập tự thực hành

**Bài 1 — First value và time zero.** Trong ứng dụng thuê chỗ ở, hãy chọn một mốc first value và một mốc t₀ rõ ràng. Vì sao `page_view` hoặc tạo tài khoản có thể không đủ để chứng minh khách đã nhận giá trị?

**Bài 2 — Censoring.** Khách đăng ký 18/11, cutoff 20/11, chưa booking. Duration, event indicator bằng bao nhiêu ngày và giá trị? Có thể kết luận khách sẽ không booking trong 7 ngày không?

**Bài 3 — Ba phép tính khác nhau.** Với 12 khách trong bài, tính (a) first booking trong 7 ngày đã quan sát / 12, (b) tỷ lệ ở những khách đã mature đủ 7 ngày, (c) trung bình duration ở sáu người đã booked. Giải thích vì sao ba số không cùng estimand.

**Bài 4 — Risk set tại ngày 2.** Ban đầu 12 khách; ngày 1 có 1 event. Ngày 2 có 1 event và 1 censor. Risk set ngay trước ngày 2 là bao nhiêu? Sau ngày 2 còn bao nhiêu người trong risk set cho ngày 3?

**Bài 5 — Tính Kaplan–Meier.** Dùng bảng risk set, tính \(S(1)\), \(S(2)\), \(S(3)\), \(S(4)\), \(S(5)\). Tại sao censor ngày 4 không làm \(S\) giảm thêm một bậc?

**Bài 6 — KPI theo horizon.** Từ \(S(7)=175/324\) và \(S(8)=175/432\), tính F(7) và F(10). Tại sao F(10) bằng F(8) trong dữ liệu này?

**Bài 7 — Median.** Vì sao median KM của toàn cohort bằng 8 ngày? Nếu đường KM của một nhóm không xuống ≤0,5, cần báo median như thế nào?

**Bài 8 — RMST.** Tính diện tích dưới S(t) từ 0 đến 10 ngày theo các khoảng [0,1), [1,2), [2,3), [3,4), [4,5), [5,8), [8,10). So với trung bình của người đã kích hoạt 3,83 ngày.

**Bài 9 — Kênh acquisition.** Trong nhóm organic có 5 event/6 khách và median KM=3 ngày; nhóm paid có 1 event/6 khách và median chưa đạt. Có được nói chạy quảng cáo paid gây chậm nhận giá trị không? Nêu ít nhất ba confounder/missingness concern.

**Bài 10 — Log đến muộn.** Booking của u09 xảy ra ngày 18/11 nhưng event đến warehouse 21/11, sau cutoff 20/11. Nếu tạm gán u09 event=0 và duration=10, điều gì xảy ra với F(10)? Đây có phải censoring độc lập đúng nghĩa không?

**Bài 11 — Cạnh tranh với churn.** Một tài khoản bị đóng vĩnh viễn ngày 3 trước khi booking; đóng tài khoản chặn booking tương lai. Nếu chỉ xem đóng account như right censoring trong Kaplan–Meier, chỉ số \(1-S(t)\) có thể bị sai theo hướng nào? Phương pháp nào đáng cân nhắc?

**Bài 12 — Cox và hazard ratio.** Nếu mô hình Cox ước lượng HR=1,3 cho nhóm A so B, có được viết “tỷ lệ có first booking trong 7 ngày của A cao hơn B 30%” không? Vì sao?

**Bài 13 — Outcome và user identity.** Một account có booking confirmed vào ngày 2 và ngày 9, đồng thời cùng booking ngày 2 gửi retry hai lần. KPI first value nên lấy event nào? Cần những khóa nào để chống trùng và gắn đúng account?

**Bài 14 — Tạo báo cáo.** Liệt kê ít nhất tám trường metadata/QA phải có khi bàn giao TTFV, gồm cohort, event, t₀, cutoff, số event/censor, at-risk, assumption và source.

**Bài 15 — Thiết kế A/B.** A/B randomize theo account nhưng nhóm treatment thúc đẩy khách mở màn hình nhanh hơn. Vì sao không nên định nghĩa time zero là **lần đầu exposure** khi phân tích ITT, rồi chỉ tính TTFV ở nhóm exposed? Nêu phương án hợp lý.

**Bài 16 — Viết kết luận.** Soạn đoạn 5–7 câu cho quản lý với 12 khách, 6 event/6 censored, naive 7-day 41,67%, matured 50%, KM F(7)=45,99%, F(10)=59,49%, median 8 ngày và RMST(10)=6,57 ngày. Nêu rõ tính giả định, giới hạn cỡ mẫu và không suy nhân quả.

### Đáp án tự đối chiếu

1. **Bài 1:** Có thể chọn **first qualifying booking confirmed** từ backend, t₀ là **signup/eligible timestamp**. Page view/đăng ký có thể chỉ là hành vi chuẩn bị và không phản ánh giá trị cốt lõi; cần guardrail về hủy/hoàn.
2. **Bài 2:** Duration **2 ngày**, `event=0` (right-censored tại cutoff). **Không** thể kết luận thất bại trong 7 ngày vì chưa đủ quan sát.
3. **Bài 3:** Raw observed \(5/12=\boxed{41{,}67\%}\); matured cohort \(5/10=\boxed{50{,}00\%}\); mean observed activators \(23/6\approx\boxed{3{,}83\text{ ngày}}\). Khác mẫu số và khác loại đại lượng, không so trực tiếp.
4. **Bài 4:** Risk set ngay trước ngày 2 là **11**. Ngày 2 có 1 event và 1 censor, nên sau ngày 2 còn **9** khách at-risk cho ngày 3.
5. **Bài 5:** \(S(1)=11/12\), \(S(2)=5/6\), \(S(3)=20/27\), \(S(4)=35/54\), \(S(5)=175/324\). Censor làm giảm risk set về sau, **không phải một first booking event** nên không tạo bậc giảm S ngay.
6. **Bài 6:** \(F(7)=1-175/324=149/324\approx\boxed{45{,}99\%}\). \(F(10)=1-175/432=257/432\approx\boxed{59{,}49\%}\). Sau event ngày 8 đến ngày 10 **không có event**, nên \(F(10)=F(8)\).
7. **Bài 7:** \(S(7)>0{,}5\), \(S(8)<0{,}5\), nên median là **8 ngày**. Khi không xuống 0,5, ghi **“median chưa đạt/không ước lượng được từ dữ liệu”**.
8. **Bài 8:** Tổng diện tích \(1+11/12+5/6+20/27+35/54+3(175/324)+2(175/432)=\boxed{6{,}56944\text{ ngày}}\). Đây là **thời gian chờ bị chặn ở 10 ngày**, khác 3,83 ngày trung bình riêng trên observed activators.
9. **Bài 9:** **Không kết luận nhân quả**; kênh acquisition, ngày signup, loại khách, nhu cầu, sản phẩm, sự đầy đủ tracking, thời gian theo dõi và conversion intent đều có thể khác.
10. **Bài 10:** Thiếu first booking u09 làm \(F(10)\) của snapshot xuống khoảng **45,99%** thay vì **59,49%**. Đây là **lỗi lateness/completeness**, không thể chỉ dùng KM để sửa mà không bổ sung event.
11. **Bài 11:** Nếu một competing event thực sự ngăn booking và bị censor như thể độc lập, \(1-S_{\mathrm{KM}}\) có thể **ước lượng cao quá xác suất booking thực tế** khi có competing events. Cân nhắc **cumulative incidence function**, đa trạng thái.
12. **Bài 12:** **Không**. HR mô tả **tỷ lệ hazard tức thời có điều kiện** trong risk set theo mô hình; khác risk ratio của xác suất tích lũy F(7), và không tự có diễn giải nhân quả khi dữ liệu quan sát.
13. **Bài 13:** Lấy **booking confirmed hợp lệ ngày 2**, không lấy ngày 9; retry cùng booking không thành first booking thứ hai. Cần user ID/identity mapping, booking ID, event ID, status, event-time và idempotency.
14. **Bài 14:** Chẳng hạn: metric version; eligibility/cohort; time zero; first value definition; authoritative booking source; user/booking keys; cutoff/watermark; event window; n users/events/censored; n-at-risk at 7/10; estimation method/CI; independent censoring check; late events; các subgroup đã xem; guardrail.
15. **Bài 15:** Exposure là biến **hậu randomization**; lọc exposed và dùng exposure làm t₀ có thể tạo selection/immortal time và thay estimand. Giữ **ITT assigned cohort**, chốt time zero ở assignment/mốc tiền treatment, so F(t) hoặc RMST theo phương pháp censoring phù hợp.
16. **Bài 16:** Ví dụ: “Trong cohort giả định 12 khách, sáu khách có first booking confirmed và sáu khách chưa có sự kiện tại cutoff 20/11/2026, được xử lý right-censored. Tỷ lệ first booking trong 7 ngày quan sát thô là 5/12=41,67%; trong 10 khách đã đủ 7 ngày theo dõi là 5/10=50,00%. Kaplan–Meier có xét thời gian censor cho ước lượng F(7)=45,99% và F(10)=59,49% theo giả định censoring phù hợp. Median TTFV khoảng 8 ngày, còn thời gian chờ trung bình bị chặn ở 10 ngày khoảng 6,57 ngày. Đây là dữ liệu nhỏ dựng sẵn nên độ bất định lớn; cần kiểm tra cohort, event completeness, calendar signup và late events. Những kết quả này mô tả time-to-first-value, **không chứng minh một thay đổi sản phẩm gây kích hoạt nhanh hơn**.”

## 16. Checklist triển khai một metric TTFV có thể tin cậy

### Trước khi định nghĩa chỉ số

- [ ] Có **first meaningful value event** gắn với giá trị sản phẩm, không chọn proxy chỉ vì dễ log.
- [ ] Chốt **user/grain** và eligibility trước outcome; giữ khách chưa booking trong population.
- [ ] Chốt **time zero**, chuẩn UTC và quy tắc khách đã có booking trước time zero.
- [ ] Chốt **horizon** 7/10/14/30 ngày theo câu hỏi kinh doanh, không đổi sau khi xem kết quả.
- [ ] Chốt cách xử lý **booking hủy/hoàn**, tài khoản bị đóng, competing events và người không thể kích hoạt.
- [ ] Chốt calendar cutoff, ingestion watermark và chính sách event đến muộn.

### Khi xây dữ liệu và KM

- [ ] Cohort có **một hàng/user**, `signup_at` đầy đủ và không ở tương lai so cutoff.
- [ ] Booking source authoritative, có `booking_id`, `event_id` và trạng thái confirmed hợp lệ.
- [ ] FIRST qualifying event sau t₀ được lấy đúng; retry/multiple bookings không nhân đôi first value.
- [ ] LEFT JOIN cohort với booking, không mất khách chưa kích hoạt.
- [ ] `duration=min(T,C)` và `event` 0/1, không âm, thống nhất ngày 24 giờ.
- [ ] Đối soát số khách = số event + số censored, risk set giảm đúng từng thời điểm.
- [ ] Khi event/censor trùng duration, tie convention được ghi và kiểm tra.
- [ ] \(\widehat S(t)\) không tăng; \(\widehat F(t)\) không giảm; tỷ lệ nằm [0,1].
- [ ] F(7)/F(10) và median được đọc đúng; median **not reached** không bị ép bằng 0.
- [ ] RMST chỉ được tính trong horizon **được theo dõi đủ** và giải thích đúng là thời gian chờ bị chặn.
- [ ] Có số **at risk**, số event/censor và CI/uncertainty, không chỉ đường cong màu.
- [ ] Điều tra independent censoring, cohort calendar effects và missing/late data.

### Khi so nhóm hoặc làm A/B

- [ ] Các nhóm dùng cùng event, time zero, cutoff logic và eligibility.
- [ ] Có bảng ngày signup/maturity/late event theo nhóm.
- [ ] Nếu so kênh quan sát, nêu confounding và không khẳng định causal effect.
- [ ] Nếu A/B randomize theo user, giữ ITT và không lọc exposed-only.
- [ ] Có alpha/power, lịch nhìn, multiple testing và guardrails theo analysis plan.
- [ ] Nếu dùng log-rank/Cox, kiểm tra assumptions và diễn giải hazard đúng.
- [ ] Nếu có competing risks, không dùng \(1-S_{\mathrm{KM}}\) tùy tiện như incidence tuyệt đối.
- [ ] Nếu event xảy ra trước khi bắt đầu quan sát hoặc chỉ biết trong khoảng, đánh giá left truncation/interval censoring.

### Khi báo cáo và vận hành

- [ ] Báo đúng metric version, nguồn dữ liệu, ngày chốt và cách xử lý backfill.
- [ ] Tách **raw observed**, **matured cohort**, **KM** thành các phương pháp khác nhau.
- [ ] Không gọi mean observed activators là mean TTFV toàn cohort.
- [ ] Nêu giới hạn của CI, size nhỏ, censoring assumptions và độ ổn định theo nhóm.
- [ ] Không đọc plateau của đường KM sau risk set=0 thành tỷ lệ không kích hoạt vĩnh viễn.
- [ ] Bàn giao code và QA kiểm tra đầu vào, time zero, event, duration, censoring và kết quả.

## Ghi nhớ

- **TTFV là thời gian từ một time zero được chốt trước đến first meaningful value event.** Proxy có thể là booking confirmed, nhưng phải ghi rõ nguồn và giới hạn giá trị kinh doanh.
- **Chưa kích hoạt tại cutoff không đồng nghĩa “không bao giờ kích hoạt”.** Người mới đăng ký cần được right-censor đúng thay vì gán outcome 7 ngày bằng 0 khi chưa đủ quan sát.
- **Kaplan–Meier ước lượng \(S(t)=P(T>t)\)**; với event là first booking, **\(1-S(t)\)** là xác suất tích lũy đã booking theo thời gian dưới giả định phù hợp.
- Trong ví dụ 12 khách, **6 event, 6 censored**, KM cho **F(7)≈45,99%**, **F(10)≈59,49%** và **median 8 ngày**.
- **RMST(10)≈6,57 ngày** là thời gian chờ first value **bị chặn ở 10 ngày**, không phải mean của sáu khách đã booking (**3,83 ngày**).
- **Median có thể chưa đạt** nếu đường KM chưa xuống 50%; không ép 0 hoặc vô hạn.
- **Independent censoring, event completeness và time zero đúng** là điều kiện cốt lõi. Booking đến muộn hoặc sự kiện cạnh tranh có thể khiến KM bị dùng sai.
- **Kênh acquisition và lịch signup** có thể ảnh hưởng cả activation và thời gian theo dõi, nên không biến chênh đường cong thành kết luận nhân quả.
- **Báo horizon, at-risk, CI, cutoff, metric version, late-event policy và guardrail** để người khác hiểu và kiểm tra được kết quả.

Tư duy **“chọn first value có ý nghĩa → định nghĩa time zero và cohort đủ điều kiện → ghi rõ event/censor/cutoff → kiểm tra tracking và lịch tuyển → ước lượng Kaplan–Meier, median và RMST ở horizon phù hợp → kiểm tra giả định, phân khúc và bất định → báo cáo có giới hạn”** giúp người làm DATA_ANALYTICS đo tốc độ nhận giá trị thực chất, thay vì nhầm người chưa có đủ thời gian quan sát với người sẽ không bao giờ kích hoạt.
