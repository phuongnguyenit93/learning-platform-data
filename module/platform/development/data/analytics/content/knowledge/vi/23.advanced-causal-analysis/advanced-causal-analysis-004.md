# Ước lượng tác động bằng phương pháp khác biệt trong khác biệt

Trong **DATA_ANALYTICS**, câu hỏi “Sau khi triển khai một chính sách, KPI tăng bao nhiêu?” **không đồng nghĩa** câu hỏi “Chính sách ấy đã gây ra mức tăng bao nhiêu?”. Số booking có thể tăng vì mùa vụ, chiến dịch toàn hệ thống, quy mô khách hàng hay điều kiện thị trường, kể cả khi không triển khai chính sách.

**Khác biệt trong khác biệt** (*Difference-in-Differences*, viết tắt **DiD** hoặc **DID**) là một cách tiếp cận suy luận nhân quả sử dụng sự thay đổi của **nhóm chịu can thiệp** và **nhóm đối chứng** qua **trước/sau can thiệp**. Ý tưởng cốt lõi là trừ đi phần thay đổi mà nhóm đối chứng cũng trải qua, nhằm ước lượng **phần thay đổi bổ sung** có thể quy cho can thiệp **nếu các giả định nhận diện được đáp ứng**.

Bài thuộc chương **Phân tích nhân quả nâng cao** hướng dẫn một quy trình đầy đủ: xác định câu hỏi kinh doanh; thiết kế nhóm và kỳ quan sát; tính DiD bằng bảng 2×2; diễn giải thông qua kết quả tiềm năng (*potential outcomes*); kiểm tra xu hướng trước can thiệp; ước lượng bằng hồi quy có hiệu ứng cố định; đánh giá độ bất định và độ nhạy; sau cùng chuyển kết quả thành khuyến nghị có điều kiện. Các bước sử dụng Python/pandas/statsmodels để hỗ trợ mục tiêu DATA_ANALYTICS: **khám phá dữ liệu, kiểm định giả thuyết, phân khúc, phân tích thử nghiệm và đưa ra khuyến nghị có căn cứ**.

**Mọi quận, ngày, số booking, chi phí và lợi nhuận trong tài liệu là dữ liệu giả định do bài học tạo ra.** Không có dữ liệu thực của doanh nghiệp nào được sử dụng. Mã Python chỉ để người học tự chạy; lượt viết bài không thực thi Python hay Content QA chuyên môn.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **thay đổi trước/sau**, **chênh lệch giữa nhóm tại một thời điểm** và **ước lượng DiD**.
2. Nêu được đại lượng nhân quả đích **ATT** cùng ý nghĩa của kết quả tiềm năng \(Y(1)\) và \(Y(0)\).
3. Tính DiD 2×2 từ bốn trung bình và xây dựng **đối chứng phản thực tế (counterfactual)** cho nhóm được can thiệp.
4. Phát biểu và đánh giá tính hợp lý của các giả định **parallel trends, không anticipation, không spillover, tính ổn định thành phần và đo lường**.
5. Dựng dữ liệu panel theo đơn vị × thời điểm, tính trung bình nhóm và ước lượng hệ số DiD bằng hồi quy có hiệu ứng cố định đơn vị/thời gian.
6. Đọc **biểu đồ xu hướng trước can thiệp**, phép **placebo trước kỳ can thiệp**, kiểm tra sự nhạy cảm khi thay nhóm hoặc giả định xu hướng.
7. Hiểu vì sao suy luận độ bất định cần xét **phụ thuộc trong đơn vị theo thời gian** và vì sao chỉ **8 cụm** là một giới hạn nghiêm trọng.
8. Nhận diện các trường hợp **TWFE truyền thống có thể sai mục tiêu** khi can thiệp triển khai so le và hiệu ứng khác nhau giữa cohort/thời điểm.
9. Chuyển ATT sang ước lượng booking tăng thêm và giá trị kinh tế **với giả định và độ bất định rõ ràng**.
10. Viết kết luận đúng mức: **ước lượng có điều kiện**, không coi một phép trừ là chứng minh nhân quả chắc chắn.

## 2. Phân biệt ba kiểu so sánh thường bị nhầm

Giả sử một thay đổi trong quy trình xác nhận booking được triển khai ở một số quận, còn các quận khác tiếp tục dùng quy trình cũ.

| Cách so sánh | Công thức minh họa | Vấn đề |
| --- | --- | --- |
| **Trước–sau của nhóm can thiệp** | \(\overline Y_{T,post}-\overline Y_{T,pre}\) | Gộp tác động chính sách với xu hướng chung và biến cố cùng kỳ |
| **Chênh tại kỳ sau** | \(\overline Y_{T,post}-\overline Y_{C,post}\) | Hai nhóm có thể khác mức nền từ trước |
| **Khác biệt trong khác biệt** | \((\overline Y_{T,post}-\overline Y_{T,pre})-(\overline Y_{C,post}-\overline Y_{C,pre})\) | Loại chênh mức nền cố định và xu hướng chung **nếu giả định phù hợp** |

Trong công thức, \(T\) là treated (được can thiệp), \(C\) là control, `pre` là trước khi áp dụng và `post` là sau khi áp dụng.

**Điểm mấu chốt:** DiD không biến hai nhóm bất kỳ thành tương đương. Nó chỉ có ý nghĩa nhân quả khi **diễn biến không có can thiệp của nhóm treated** có thể được nhóm control phản ánh đủ tốt sau khi xét các giả định và dữ liệu hỗ trợ.

## 3. Ví dụ xuyên suốt: chính sách ở bốn quận

Giả sử ngày **27/07/2026**, một tính năng vận hành mới được bật đồng thời ở **4 quận thí điểm**, trong khi **4 quận đối chứng** chưa bật tính năng trong khoảng quan sát.

Dữ liệu giả định được theo dõi **16 tuần liên tiếp**:

- **8 tuần trước:** từ tuần bắt đầu **01/06/2026** đến tuần bắt đầu **20/07/2026**.
- **8 tuần sau:** từ tuần bắt đầu **27/07/2026** đến tuần bắt đầu **14/09/2026**.
- Nhóm treated: các quận `T1, T2, T3, T4`.
- Nhóm control: các quận `C1, C2, C3, C4`.

### 3.1. Hợp đồng dữ liệu

| Trường | Định nghĩa trong bài |
| --- | --- |
| `district_id` | Khóa của một trong 8 quận giả định |
| `week_start` | Ngày thứ Hai đầu tuần; các quận có cùng lịch |
| `week_id` | Chỉ số tuần chung, từ 0 đến 15 |
| `rel_week` | Tuần so với ngày can thiệp: **−8…−1** trước, **0…7** sau |
| `treated` | 1 nếu quận thuộc nhóm áp dụng chính sách, 0 nếu thuộc đối chứng |
| `post` | 1 nếu tuần bắt đầu từ 27/07/2026, 0 nếu trước đó |
| `treated_post` | `treated × post`; chỉ bằng 1 ở quận được áp dụng trong giai đoạn sau |
| `confirmed_bookings` | Số booking có trạng thái **confirmed** trong quận và tuần |
| **Grain** | Chính xác một hàng cho **một quận × một tuần** |
| **Đơn vị outcome** | **Booking/quận-tuần**; không phải khách hàng hay phiên truy cập |

Để ví dụ gọn, giả định **không có booking bị đếm vào hai quận**, quy tắc gán quận/confirmed không đổi và dữ liệu mọi tuần đã chốt đầy đủ. Trong hệ thống thật cần kiểm tra khóa booking, timestamp, timezone, dữ liệu đến muộn, việc sửa trạng thái và tính duy nhất sau JOIN.

### 3.2. Kết quả tổng hợp giả định

| Nhóm | Trước chính sách: TB booking/quận-tuần | Sau chính sách: TB booking/quận-tuần | Thay đổi |
| --- | ---: | ---: | ---: |
| **Control** | **100** | **112** | **+12** |
| **Treated** | **110** | **136** | **+26** |

Kết quả 2×2 đã được thiết kế để người học đối soát chính xác. Mức trước của treated **cao hơn control 10 booking/quận-tuần**; điều đó tự nó **không làm DiD sai**, bởi DiD có thể xử lý chênh lệch **mức nền cố định** khi các giả định về xu hướng không can thiệp hợp lý.

Nếu chỉ báo “treated tăng từ 110 lên 136, nên chính sách tạo +26 booking”, kết luận đã bỏ qua việc control cũng tăng +12 **dù không được áp dụng tính năng**.

### 3.3. Tính DiD bằng tay

Tăng trưởng theo nhóm:

\[
\Delta_T=136-110=+26,
\qquad
\Delta_C=112-100=+12.
\]

Ước lượng DiD:

\[
\boxed{
\widehat\tau_{DiD}
=(136-110)-(112-100)
=26-12
=+14\text{ booking/quận-tuần}.
}
\]

Cách viết tương đương:

\[
\widehat\tau_{DiD}
=(136-112)-(110-100)
=24-10=+14.
\]

DiD có thể nhìn như **“chênh lệch treated–control ở kỳ sau” trừ “chênh lệch treated–control ở kỳ trước”**.

Trong số liệu minh họa, hai cách tính cho cùng một kết quả **+14 booking/quận-tuần**. Tuy nhiên, con số này chỉ được diễn giải là **ATT** khi các giả định nhận diện nhân quả hợp lý.

### 3.4. Xây dựng phản thực tế

Nếu **không** có tính năng và nhóm treated trải qua cùng mức tăng chung với control, dự đoán phản thực tế cho treated sau can thiệp là:

\[
\widehat Y_{T,post}(0)
=\overline Y_{T,pre}+
(\overline Y_{C,post}-\overline Y_{C,pre})
=110+12
=\boxed{122}.
\]

Trong khi treated sau can thiệp quan sát được **136**:

\[
136-122=\boxed{+14}.
\]

**122 là giá trị phản thực tế được suy ra từ giả định**, **không phải số booking đã quan sát** ở quận treated sau khi chính sách có hiệu lực. Đây chính là nội dung nhận diện nhân quả cần bảo vệ.

## 4. Khung kết quả tiềm năng: ATT mà ta muốn ước lượng

### 4.1. Hai kết quả tiềm năng cho cùng một đơn vị

Gọi \(Y_{it}(1)\) là số booking của quận \(i\) tại tuần \(t\) **nếu chịu can thiệp**; \(Y_{it}(0)\) là số booking **nếu không chịu can thiệp**.

Tại cùng một thời điểm, một quận không thể vừa bật vừa không bật chính sách trong **cùng điều kiện**, nên thông thường chỉ quan sát một trong hai kết quả tiềm năng. Đây là **vấn đề phản thực tế nền tảng của suy luận nhân quả**.

Đại lượng mục tiêu trong giai đoạn sau là **Average Treatment Effect on the Treated (ATT)**:

\[
\boxed{
ATT
=E\big[Y_{it}(1)-Y_{it}(0)
\mid i\in T,\ t\in post\big].
}
\]

Trong panel cân bằng và các quận treated được coi có trọng số ngang nhau, đó là **tác động trung bình trên một quận treated trong một tuần sau can thiệp**. Đơn vị là booking/quận-tuần.

### 4.2. Chứng minh nhận diện bằng giả định xu hướng song song

Khi không có anticipation trước chính sách:

\[
Y_{it}=Y_{it}(0)
\quad \text{ở giai đoạn pre cho cả hai nhóm}.
\]

Giả định **parallel trends của kết quả tiềm năng không can thiệp**:

\[
\boxed{
E\big[\overline Y_{post}(0)-\overline Y_{pre}(0)\mid T=1\big]
=
E\big[\overline Y_{post}(0)-\overline Y_{pre}(0)\mid T=0\big].
}
\]

Nếu còn có tính ổn định đo lường, không can thiệp sang nhóm control và các điều kiện cần khác, thay đổi ở control có thể dùng làm ước lượng **xu hướng phản thực tế** của treated. Khi đó:

\[
E[\widehat\tau_{DiD}]=ATT
\]

theo thiết kế/giả định phù hợp, với các lưu ý về cách lấy mẫu và suy luận. Đây là **kết quả dưới giả định**, không phải khẳng định dữ liệu quan sát có thể tự xác minh sự song song sau chính sách.

### 4.3. Parallel trends không yêu cầu mức nền bằng nhau

Trong ví dụ trước chính sách:

\[
\overline Y_{T,pre}=110,
\quad
\overline Y_{C,pre}=100.
\]

Chênh mức nền **10 booking** được phép tồn tại. Giả định cần bảo vệ không phải:

\[
E[Y_{pre}\mid T]=E[Y_{pre}\mid C],
\]

mà là **khi không có can thiệp, hai nhóm sẽ có mức thay đổi kỳ vọng giống nhau** theo thời gian quan tâm.

Hai nhóm có thể chênh mức nền vì dân số, nhu cầu hoặc đặc điểm quận **ổn định theo thời gian**. Nhưng nếu nhu cầu ở treated **tự tăng nhanh hơn** ngay trước/sau chính sách, DiD có thể gán nhầm phần tăng ấy cho chính sách.

### 4.4. Tại sao xu hướng sau không thể được kiểm chứng trực tiếp?

Ta **không nhìn thấy** \(Y_{T,post}(0)\) của các quận đã bật chính sách. Vì thế, ta không quan sát được xu hướng **không can thiệp** của treated sau thời điểm áp dụng. Có thể kiểm tra xu hướng **trước can thiệp** để đánh giá tính hợp lý, nhưng không thể chứng minh giả định hậu kỳ chỉ bằng một biểu đồ pre.

Một giả định hữu ích khác là **không có khác biệt dự đoán được trong xu hướng ngay trước can thiệp vì sự chuẩn bị/anticipation**: nếu khách hoặc nhân viên biết chính sách từ trước và thay đổi hành vi trước 27/07, kỳ pre bị “nhiễm” chính sách.

## 5. Các giả định nhận diện và kiểm tra cần làm

| Điều kiện | Ý nghĩa | Rủi ro trong bài toán booking | Kiểm tra/biện pháp |
| --- | --- | --- | --- |
| **Parallel trends** | Không có chính sách, thay đổi trung bình của treated tương đương control | Treated đang có nhu cầu tăng nhanh hơn | Vẽ nhiều tuần pre, kiểm tra biến dẫn dắt xu hướng, làm sensitivity |
| **No anticipation** | Chưa có phản ứng với chính sách trước ngày bật | Truyền thông, đào tạo, thông báo sớm | Xác minh ngày công bố, rollout kỹ thuật, event-time |
| **No interference / spillover** | Chính sách ở treated không đổi outcome của control | Booking dịch chuyển giữa quận, khách đi qua quận khác | Đánh giá vùng giáp ranh, traffic, spillover/market share |
| **Nhóm/định nghĩa ổn định** | Cấu phần và cách đo của panel không đổi bất thường | Chuyển quận, đổi phân loại booking, thiếu log | Đối soát khóa, coverage, định nghĩa trạng thái và timezone |
| **Không có can thiệp đồng thời khác biệt** | Không có sự kiện riêng nhóm trùng ngày làm sai phản thực tế | Khuyến mại đặc biệt, thay đổi nhân sự, mở tuyến vận tải | Lịch sự kiện, ngân sách, chính sách khác; đối chiếu nhóm |
| **Overlap/khả năng so sánh** | Control đủ tương tự về những yếu tố ảnh hưởng xu hướng | Chỉ chọn quận trung tâm nhiều tăng trưởng vào treated | So xu hướng và đặc điểm nền, chọn/matching có lý do |
| **Đơn vị và phương sai phù hợp** | Sự phụ thuộc trong quận, theo tuần được xét khi suy luận | 16 tuần cùng quận không là 16 quận độc lập | Cluster theo cấp can thiệp, mô hình/phương pháp phù hợp |

**Chênh trung bình ở pre không phải lý do tự động loại DiD.** Ngược lại, **pre-trend p-value lớn hơn 0,05 không tự chứng minh parallel trends**: đặc biệt với chỉ vài quận và 8 tuần trước, kiểm định có thể có **power thấp**.

### 5.1. Hệ quả của spillover

Nếu khách ở quận treated chuyển booking từ quận control sang treated, control có thể giảm booking **vì chính sách**, tức nhóm “chưa được can thiệp” thực ra **bị tác động gián tiếp**. Khi đó DiD có thể **phóng đại tác động tạo booking ròng cho toàn hệ thống**.

Nếu KPI là booking/địa bàn, cần phân biệt:

- booking **tạo thêm thật** cho toàn bộ thị trường;
- booking **dịch chuyển** từ quận khác;
- booking được **ghi nhận khác quận** do thay đổi mapping.

Một chiến lược có thể là chọn cụm địa lý đủ tách biệt, thiết kế đo toàn thị trường hoặc định nghĩa lại estimand để tính cả spillover — nhưng cần bằng chứng dữ liệu.

### 5.2. Vấn đề quy mô và exposure

Hai quận có dân số khách đủ điều kiện rất khác nhau. KPI **booking/quận-tuần** có thể tăng do số khách tiếp cận tăng, không phải cải thiện xác suất chuyển đổi của mỗi khách.

Nếu mục tiêu là **tỷ lệ chuyển đổi khách**:

\[
\text{conversion rate}
=\frac{\text{số khách có booking confirmed}}
{\text{số khách đủ điều kiện}},
\]

thì phải dùng **một estimand và phương pháp thích hợp với tỷ lệ**, giữ nguyên grain và denominator. **Không** lấy DiD trên count rồi gọi kết quả là tăng **điểm phần trăm** conversion. Ngược lại, nếu mục tiêu là quy mô booking, DiD trên count có thể hợp lý nhưng cần kiểm tra thay đổi exposure theo khu vực.

## 6. Hai cách ước lượng: bảng 2×2 và hồi quy

### 6.1. Bảng 2×2: minh bạch nhất

Với hai nhóm, hai giai đoạn và panel cân bằng, ước lượng:

\[
\widehat\tau
=(\overline Y_{T,post}-\overline Y_{T,pre})
-(\overline Y_{C,post}-\overline Y_{C,pre}).
\]

Dữ liệu ví dụ cho **+14 booking/quận-tuần**. Đây là **ước lượng điểm**, chưa kèm sai số chuẩn hoặc khoảng tin cậy.

Có thể tính tổng booking tăng thêm giả định trên 4 quận treated trong 8 tuần post:

\[
\widehat B_{\mathrm{incremental}}
=14\times4\times8
=\boxed{448\text{ booking tăng thêm ước lượng}}.
\]

**Không viết “đã tạo chính xác 448 booking mới”**: 448 là phép ngoại suy ATT điểm trên 32 quận-tuần treated, cần các giả định nhận diện, không spillover, tác động ổn định và cách đếm đúng.

### 6.2. Hồi quy DiD đơn giản

Nếu chỉ có hai nhóm và hai kỳ, dạng hồi quy:

\[
Y_{it}
=\beta_0+\beta_1 T_i+\beta_2 Post_t
+\tau(T_i\times Post_t)+\varepsilon_{it}.
\]

Ở đây:

- \(\beta_0\): mức trung bình control trước can thiệp.
- \(\beta_1\): chênh mức nền treated–control trước can thiệp.
- \(\beta_2\): thay đổi chung của control từ pre sang post.
- \(\tau\): **ước lượng DiD**.

Với bảng của bài:

\[
\widehat\beta_0=100,\quad
\widehat\beta_1=10,\quad
\widehat\beta_2=12,\quad
\boxed{\widehat\tau=14}.
\]

**Ưu điểm:** nhìn ngay cấu trúc của phép trừ hai lần. **Giới hạn:** nếu có nhiều tuần và nhiều quận, nên xét biến thiên theo quận và theo tuần, độ phụ thuộc và các cú sốc không quan sát.

### 6.3. Hai chiều hiệu ứng cố định (TWFE) trong một cohort áp dụng đồng thời

Với panel nhiều quận và tuần nhưng **tất cả quận treated áp dụng cùng ngày** và control không áp dụng trong toàn kỳ:

\[
Y_{it}
=\alpha_i+\lambda_t+\tau(T_i\times Post_t)+u_{it}.
\]

Trong đó:

- \(\alpha_i\): **district fixed effects**, hấp thụ đặc điểm cố định của mỗi quận (mức nền khác nhau).
- \(\lambda_t\): **week fixed effects**, hấp thụ cú sốc chung của mỗi tuần.
- \(T_i\times Post_t\): chỉ báo chính sách đang hoạt động ở quận treated.
- \(\tau\): chênh lệch do tương tác được nhận diện từ biến thiên giữa nhóm qua thời gian.

Trong **panel cân bằng cùng trọng số của ví dụ**, ước lượng \(\widehat\tau\) ở mô hình TWFE này khớp DiD 2×2 bằng **+14**, vì các quận treated được can thiệp cùng lúc và không có nhóm được can thiệp vào ngày khác.

**Không đồng nghĩa TWFE luôn đúng với mọi thiết kế DiD.** Khi các nhóm bắt đầu nhận can thiệp ở **nhiều thời điểm khác nhau** và hiệu ứng khác nhau theo cohort hoặc thời gian kể từ can thiệp, hệ số TWFE truyền thống có thể trộn so sánh không phù hợp và có trọng số không mong muốn. Phần 9 trình bày cách tránh suy rộng sai.

## 7. Xu hướng trước can thiệp: kiểm tra nhưng không “chứng minh”

### 7.1. Vẽ trung bình nhóm theo từng tuần

Thay vì chỉ dùng bảng 2×2, với 8 tuần pre ta nên vẽ:

- trung bình booking/quận-tuần của nhóm control theo `rel_week`;
- trung bình của nhóm treated cùng lịch;
- ngày bắt đầu can thiệp ở `rel_week=0`;
- có thể vẽ thêm **khoảng cách treated–control theo tuần**.

Nếu trước can thiệp hai nhóm có đường tương đối song song, giả định có vẻ **đáng cân nhắc** hơn. Nhưng hai đường tương đối song song có thể do mẫu nhỏ hoặc sự trùng hợp, **không đủ chứng minh** xu hướng phản thực tế sau thời điểm triển khai.

### 7.2. Placebo trước ngày can thiệp

Một phép kiểm tra minh họa là **giả vờ chính sách bắt đầu ở giữa giai đoạn pre**, ví dụ tại `rel_week=-4`, chỉ dùng **8 tuần trước can thiệp thật**:

\[
\widehat\tau_{\mathrm{placebo}}
=
(\overline Y_{T,pre\_late}-\overline Y_{T,pre\_early})
-(\overline Y_{C,pre\_late}-\overline Y_{C,pre\_early}).
\]

Nếu placebo lớn, đây là lý do nghi ngờ tồn tại **xu hướng khác biệt hoặc biến cố trước chính sách**. Nhưng placebo gần 0 **không chứng minh** giả định parallel trends ở giai đoạn post.

Trong dữ liệu giả định dưới đây, placebo được tạo thành **+1 booking/quận-tuần**, nhỏ hơn ước lượng chính +14. Con số này chỉ là ví dụ đối soát, **không có khoảng tin cậy/kiểm định độ chính xác để gọi là “không có pretrend”**.

### 7.3. Event study và các hệ số lead/lag

Với một cohort và control không can thiệp, có thể dùng event-study:

\[
Y_{it}=\alpha_i+\lambda_t+
\sum_{k\ne-1}\delta_k
\bigl(T_i\times\mathbf 1\{rel\_week=k\}\bigr)
+u_{it}.
\]

Lấy tuần **−1** làm mốc tham chiếu. Các \(\delta_k\) trước can thiệp (lead) giúp mô tả sự thay đổi khoảng cách treated–control so với tuần −1; các \(\delta_k\) sau can thiệp (lag) giúp xem hiệu ứng có động theo thời gian hay không.

**Lưu ý nhận diện:** hệ số lead không lớn **không tự xác nhận** parallel trends; kiểm định nhiều lead đồng thời cần xét multiplicity và power. Khi có triển khai so le và hiệu ứng không đồng nhất, phải dùng các phương pháp event-study phù hợp theo cohort, **không tự động dùng TWFE event-study cổ điển**.

## 8. Độ bất định: vì sao cần suy luận theo cấp quận?

### 8.1. Không có 128 quan sát độc lập hoàn toàn

Panel gồm:

\[
8\text{ quận}\times16\text{ tuần}=\boxed{128\text{ dòng}}.
\]

Nhưng can thiệp được gán ở **cấp quận** và cùng quận được quan sát nhiều tuần. Nhiễu cùng quận có thể tương quan theo thời gian, nên **128 dòng không tương đương 128 đơn vị can thiệp độc lập**.

Nếu dùng OLS thường và giả định các phần dư độc lập theo từng dòng, sai số chuẩn có thể **quá nhỏ**, CI quá hẹp và p-value quá lạc quan.

### 8.2. Cluster-robust SE theo quận

Một lựa chọn thường gặp là **cluster-robust standard errors theo cấp phân bổ can thiệp**, tức `district_id`. Cách này cho phép tương quan phần dư trong cùng quận qua các tuần dưới điều kiện tiệm cận phù hợp.

**Nhưng ví dụ chỉ có 8 quận, gồm 4 treated + 4 control.** Đây là **rất ít cụm** cho xấp xỉ cluster-robust thông thường:

- p-value hoặc CI tiệm cận từ phần mềm có thể không có mức bao phủ danh nghĩa tốt.
- Không được gắn nhãn kết quả là “có ý nghĩa thống kê chắc chắn” chỉ vì `p<0,05`.
- Có thể cần **wild cluster bootstrap**, randomization inference **chỉ khi thiết kế phân bổ thật sự hỗ trợ**, hoặc thu thập thêm cụm/đơn vị áp dụng.
- Khi có cú sốc phụ thuộc giữa quận trong cùng tuần, còn phải xem cấu trúc phụ thuộc chéo (ví dụ nguồn khuyến mại chung) chứ không chỉ cluster theo quận.

**Trong bài này, giá trị +14 là trọng tâm**, còn kết quả SE/CI từ 8 cụm chỉ phục vụ **minh họa thao tác**, không được dùng để khẳng định độ chắc chắn của tác động ở một hệ thống thật.

### 8.3. Không tự biến dữ liệu panel thành thí nghiệm

Nếu bốn quận treated được chọn vì doanh số tăng mạnh, trung bình cao hoặc có quản lý giỏi, thiết kế là **quan sát theo chính sách**, không phải ngẫu nhiên. Có thể dùng DiD, nhưng suy luận nhân quả phụ thuộc mạnh vào **counterfactual parallel trends**, không được gọi kết quả là một **RCT**.

### 8.4. Không chỉ nhìn p-value

Một báo cáo cần ít nhất:

| Thành phần | Điều cần ghi |
| --- | --- |
| **ATT ước lượng điểm** | +14 booking/quận-tuần |
| **Đơn vị/đối tượng** | 4 quận treated, 8 tuần post, so với 4 quận control |
| **Thiết kế** | Đồng thời áp dụng 27/07/2026; 8 tuần pre và 8 tuần post |
| **Giả định nhân quả** | Parallel trends khi không can thiệp, no anticipation, no spillover, cấu phần ổn định |
| **Phương sai** | Theo cấp quận nếu có suy luận theo thiết kế phù hợp |
| **Cảnh báo** | Chỉ 8 cụm; CI tiệm cận khó tin cậy |
| **Kiểm tra bổ sung** | Pretrend, placebo, sensitivity về xu hướng khác biệt, nhóm đối chứng |
| **Giá trị kinh tế** | Tách booking ước lượng khỏi doanh thu/lợi nhuận thật |

## 9. Tình huống DiD không còn đơn giản

### 9.1. Can thiệp triển khai so le

Ở ví dụ chính, các quận treated bật cùng ngày và control chưa bật trong kỳ. Nhưng nếu:

- cohort A bật tháng 7;
- cohort B bật tháng 8;
- cohort C bật tháng 9;
- một số quận **chưa bao giờ** bật;

thì cấu trúc là **staggered adoption**. Trong bối cảnh hiệu ứng có thể khác nhau theo cohort/thời gian, một hệ số TWFE duy nhất có thể sử dụng **nhóm đã được can thiệp** làm đối chứng cho nhóm mới được can thiệp và tạo các **trọng số không mong muốn, thậm chí âm** trong một số phân rã.

Khi đó cần xác định **group-time ATT** và xem các phương pháp hiện đại phù hợp, ví dụ:

- **Callaway–Sant’Anna:** ước lượng ATT theo nhóm thời điểm bắt đầu và thời gian; so với never-treated hoặc not-yet-treated theo thiết kế.
- **Sun–Abraham:** xây event-study tương tác theo cohort để tránh một số vấn đề của TWFE event-study thông thường.
- **Borusyak–Jaravel–Spiess (imputation DiD)** hoặc các phương pháp khác theo điều kiện dữ liệu.

Không chuyển mô hình TWFE của bài này sang một rollout nhiều cohort rồi mặc định hệ số `treated_post` vẫn là ATT đơn giản.

### 9.2. Hiệu ứng thay đổi theo thời gian

Một chính sách có thể cải thiện mạnh tuần đầu nhưng yếu dần do học hỏi, bão hòa hoặc thay đổi cách sử dụng. ATT sau can thiệp là **trung bình trên các tuần đã chọn**; nó có thể che **hiệu ứng động**.

Cần xác định **mục tiêu**: tác động tuần đầu, tác động trung bình 8 tuần hay tác động tích lũy 6 tháng. Nếu lập kế hoạch nhân rộng, không áp dụng hiệu ứng trung bình 8 tuần cho cả năm mà không có giả định và kiểm tra thêm.

### 9.3. Nhóm control cũng nhận chính sách sau này

Control chỉ là **“chưa nhận điều trị” trong cửa sổ đã xác định**. Nếu đến tháng 10 các quận control cũng bật, giai đoạn sau đó không còn là untreated control cho same-candidate DiD. Phải cập nhật thiết kế/cohort; không âm thầm giữ trạng thái control=0 cho mọi tuần.

### 9.4. Biến điều chỉnh và matching

Có thể ghép quận theo mức booking, quy mô khách hoặc xu hướng trước, rồi mới áp dụng DiD có điều kiện, nếu **biến dùng matching được đo trước chính sách** và thiết kế hợp lý.

**Không matching theo outcome sau can thiệp** để “làm các nhóm cân bằng”: điều đó dùng biến bị chính sách tác động và có thể tạo bias. Các covariate thay đổi theo thời gian, nhất là biến có thể chịu tác động của chính sách, cũng cần xem là **mediator/collider** trước khi đưa vào hồi quy.

### 9.5. Regression discontinuity hoặc synthetic control?

DiD không phải công cụ duy nhất:

- **Interrupted time series** dùng chuỗi thời gian dài và cần xử lý mùa vụ/sốc đồng thời; thiếu đối chứng có thể yếu hơn.
- **Synthetic control** xây một đối chứng tổng hợp từ nhiều đơn vị chưa can thiệp, hữu ích trong một số bài toán ít đơn vị treated, cần dữ liệu pre dài và donor pool phù hợp.
- **Regression discontinuity** dựa vào ngưỡng phân bổ rõ ràng và giả định liên tục gần ngưỡng; trả lời estimand khác.
- **Randomized rollout** hoặc thí nghiệm cụm thường mạnh hơn về nhận diện nếu khả thi và hợp lệ.

Chọn thiết kế theo **cơ chế phân bổ chính sách**, không theo việc thuật toán nào cho kết quả đẹp nhất.

## 10. Thực hành Python: panel, DiD, pretrend và độ nhạy

Ví dụ dùng **NumPy, pandas, statsmodels, matplotlib**. Dữ liệu được tạo hoàn toàn trong bài, **không có file tải về**, không cần mạng. Mọi booking là **số nguyên không âm**; các thành phần tạo dữ liệu được cân bằng theo nhóm/kỳ để **tổng hợp 2×2 cho đúng 100, 112, 110, 136**, đồng thời vẫn có dao động giữa quận và tuần.

**Mã dành cho người học tự thực hành; ở lượt viết bài này chưa chạy code hoặc kiểm thử chuyên môn STEP 6.**

### Ô 1 — Tạo panel 8 quận × 16 tuần

~~~python
import numpy as np
import pandas as pd

start_policy = pd.Timestamp("2026-07-27")
relative_weeks = list(range(-8, 8))

# Sai khác mức nền giữa quận, tổng mỗi nhóm bằng 0.
district_offsets = [-6, -2, 2, 6]

# Dao động chung của từng tuần bên trong mỗi giai đoạn.
# Mỗi mảng 8 tuần có tổng bằng 0.
common_week_pattern = [-7, -5, -3, -1, 1, 3, 5, 7]
within_week_pattern = [-2, -1, 1, 2, -2, -1, 1, 2]
district_slopes = [-2, -1, 1, 2]

# Shock riêng của treated theo từng tuần, mỗi giai đoạn tổng 0.
treated_week_shocks = {
    0: [-3, 0, 1, 0, 3, 0, -1, 0],
    1: [-2, 0, 1, 0, 3, -1, -1, 0],
}

# Sai khác theo quận trong giai đoạn sau, tổng theo nhóm bằng 0.
post_district_shocks = {
    0: [-4, -1, 2, 3],
    1: [-3, 1, -2, 4],
}

rows = []
for treated in [0, 1]:
    prefix = "T" if treated == 1 else "C"
    for j, district_offset in enumerate(district_offsets):
        district_id = f"{prefix}{j + 1}"

        for rel_week in relative_weeks:
            post = int(rel_week >= 0)
            within = rel_week + 8 if post == 0 else rel_week

            base = (
                100
                + 10 * treated
                + 12 * post
                + 14 * treated * post
            )
            bookings = (
                base
                + district_offset
                + common_week_pattern[within]
                + district_slopes[j] * within_week_pattern[within]
                + treated * treated_week_shocks[post][within]
                + post * post_district_shocks[treated][j]
            )

            rows.append({
                "district_id": district_id,
                "treated": treated,
                "week_start": start_policy + pd.Timedelta(
                    days=7 * rel_week
                ),
                "rel_week": rel_week,
                "week_id": rel_week + 8,
                "post": post,
                "treated_post": treated * post,
                "confirmed_bookings": int(bookings),
            })

panel = pd.DataFrame(rows).sort_values(
    ["district_id", "week_start"],
    ignore_index=True,
)

assert panel.shape == (128, 8)
assert not panel.duplicated(
    ["district_id", "week_start"]
).any()
assert not panel.isna().any().any()
assert panel["district_id"].nunique() == 8
assert panel["week_start"].nunique() == 16
assert panel["confirmed_bookings"].ge(0).all()
assert panel.groupby("district_id").size().eq(16).all()
assert panel["treated_post"].eq(
    panel["treated"] * panel["post"]
).all()

print(panel.head(12).to_string(index=False))
~~~

Bộ dữ liệu được thiết kế có **sự khác nhau cố định giữa quận**, tuần cao/thấp chung và phần dao động riêng. Không được xem đây là bằng chứng thực nghiệm: **tham số +14 đã được gắn trong cơ chế tạo dữ liệu**, vì vậy phép ước lượng có cơ hội khôi phục nó nếu tính đúng.

### Ô 2 — Kiểm tra lịch, khóa và tính ổn định phân nhóm

~~~python
assert panel["week_start"].min() == pd.Timestamp("2026-06-01")
assert panel["week_start"].max() == pd.Timestamp("2026-09-14")

assert panel.loc[
    panel["post"].eq(0), "rel_week"
].between(-8, -1).all()

assert panel.loc[
    panel["post"].eq(1), "rel_week"
].between(0, 7).all()

# Trong ví dụ một quận không đổi nhóm giữa các tuần.
assert panel.groupby("district_id")["treated"].nunique().eq(1).all()

treated_districts = (
    panel.loc[panel["treated"].eq(1), "district_id"]
    .nunique()
)
control_districts = (
    panel.loc[panel["treated"].eq(0), "district_id"]
    .nunique()
)

assert treated_districts == 4
assert control_districts == 4

assert panel.groupby(["treated", "post"]).size().to_dict() == {
    (0, 0): 32,
    (0, 1): 32,
    (1, 0): 32,
    (1, 1): 32,
}
~~~

Mỗi ô nhóm × kỳ có **32 quận-tuần**, vì mỗi nhóm có 4 quận và mỗi kỳ có 8 tuần. Kiểm tra trước khi fit giúp tránh **mất tuần, trùng hàng hoặc quận đổi phân nhóm không được giải thích**.

### Ô 3 — DiD từ bảng 2×2, đối soát phản thực tế

~~~python
cell_means = (
    panel.groupby(["treated", "post"])["confirmed_bookings"]
    .mean()
    .unstack("post")
    .sort_index()
)

control_pre = float(cell_means.loc[0, 0])
control_post = float(cell_means.loc[0, 1])
treated_pre = float(cell_means.loc[1, 0])
treated_post = float(cell_means.loc[1, 1])

control_change = control_post - control_pre
treated_change = treated_post - treated_pre
did_estimate = treated_change - control_change

counterfactual_treated_post = treated_pre + control_change
post_gap = treated_post - control_post
pre_gap = treated_pre - control_pre

np.testing.assert_allclose(
    [control_pre, control_post, treated_pre, treated_post],
    [100, 112, 110, 136],
)

assert np.isclose(control_change, 12)
assert np.isclose(treated_change, 26)
assert np.isclose(did_estimate, 14)
assert np.isclose(counterfactual_treated_post, 122)
assert np.isclose(post_gap - pre_gap, did_estimate)

print(cell_means)
print(f"Control change: {control_change:+.1f}")
print(f"Treated change: {treated_change:+.1f}")
print(f"DiD estimate: {did_estimate:+.1f} bookings / district-week")
print("Estimated treated post without policy:",
      counterfactual_treated_post)
~~~

**Diễn giải:** mô hình phản thực tế cho treated sau chính sách là 122 booking/quận-tuần và giá trị quan sát là 136; chênh +14. Không gọi **+26** của before–after là “tác động chính sách”.

### Ô 4 — Biểu đồ nhóm theo tuần và khoảng cách treated–control

~~~python
import matplotlib.pyplot as plt

weekly_means = (
    panel.groupby(["rel_week", "treated"], as_index=False)
    ["confirmed_bookings"].mean()
)

wide_week = (
    weekly_means.pivot(
        index="rel_week",
        columns="treated",
        values="confirmed_bookings",
    )
    .sort_index()
)
wide_week.columns = ["control", "treated"]
wide_week["gap_treated_minus_control"] = (
    wide_week["treated"] - wide_week["control"]
)

assert len(wide_week) == 16
assert np.isclose(
    wide_week.loc[-8:-1, "gap_treated_minus_control"].mean(),
    10.0,
)
assert np.isclose(
    wide_week.loc[0:7, "gap_treated_minus_control"].mean(),
    24.0,
)

fig, ax = plt.subplots(figsize=(10, 4))
ax.plot(wide_week.index, wide_week["control"],
        marker="o", label="Control")
ax.plot(wide_week.index, wide_week["treated"],
        marker="s", label="Treated")
ax.axvline(-0.5, linestyle="--", label="Policy starts")
ax.set_xlabel("Week relative to policy")
ax.set_ylabel("Confirmed bookings / district-week")
ax.set_title("Illustrative pre/post group trajectories")
ax.legend()
plt.tight_layout()
plt.show()
~~~

Nhìn đường trước can thiệp chỉ giúp **đánh giá tính hợp lý** của giả định parallel trends; với 8 tuần pre và 4 quận mỗi nhóm, khả năng phát hiện một xu hướng lệch nhỏ là hạn chế.

### Ô 5 — Phân tích khoảng cách theo từng tuần

~~~python
gap_series = wide_week[["gap_treated_minus_control"]].copy()

pre_gap_mean = float(
    gap_series.loc[-8:-1, "gap_treated_minus_control"].mean()
)
gap_series["gap_minus_pre_mean"] = (
    gap_series["gap_treated_minus_control"] - pre_gap_mean
)

# Event-time mô tả: lấy tuần -1 làm mốc.
reference_gap = float(
    gap_series.loc[-1, "gap_treated_minus_control"]
)
gap_series["gap_relative_to_week_minus_1"] = (
    gap_series["gap_treated_minus_control"] - reference_gap
)

assert np.isclose(pre_gap_mean, 10)
assert np.isclose(reference_gap, 10)
assert np.isclose(
    gap_series.loc[0:7, "gap_minus_pre_mean"].mean(),
    14,
)

print(gap_series.round(2).to_string())
~~~

`gap_relative_to_week_minus_1` là **tương phản mô tả** khoảng cách treated–control theo tuần với mốc −1 trong panel cân bằng này, chưa phải kết quả **event-study được suy luận độ bất định đúng theo cấp quận**. Không tự thêm dấu sao hoặc p-value cho từng tuần khi chưa xây mô hình và phương sai phù hợp.

### Ô 6 — Placebo trước can thiệp

~~~python
pre = panel.loc[panel["post"].eq(0)].copy()

# Fake post là 4 tuần pre muộn nhất, rel_week -4 đến -1.
pre["fake_post"] = pre["rel_week"].ge(-4).astype(int)

placebo_cells = (
    pre.groupby(["treated", "fake_post"])["confirmed_bookings"]
    .mean()
    .unstack("fake_post")
)

placebo_did = (
    (placebo_cells.loc[1, 1] - placebo_cells.loc[1, 0])
    - (placebo_cells.loc[0, 1] - placebo_cells.loc[0, 0])
)

assert pre["rel_week"].between(-8, -1).all()
assert np.isclose(placebo_did, 1.0)

print("Pre-period placebo DiD:", round(placebo_did, 2))
print(placebo_cells)
~~~

**Placebo +1 booking/quận-tuần** không phải bằng chứng đã “vượt qua kiểm định xu hướng song song”: chưa có CI, kiểm tra định lượng sức mạnh thống kê hay bằng chứng về những sự kiện chỉ xảy ra sau chính sách.

### Ô 7 — TWFE: fixed effects theo quận và theo tuần

~~~python
import statsmodels.formula.api as smf

twfe = smf.ols(
    "confirmed_bookings ~ treated_post "
    "+ C(district_id) + C(week_id)",
    data=panel,
).fit()

twfe_estimate = float(twfe.params["treated_post"])

assert np.isclose(twfe_estimate, did_estimate, atol=1e-8)
assert np.isclose(twfe_estimate, 14.0, atol=1e-8)

print(
    "TWFE coefficient on treated_post:",
    round(twfe_estimate, 5),
)
print("Number of observations:", int(twfe.nobs))
print("Train-style R2:", round(float(twfe.rsquared), 4))
~~~

Trong panel **cân bằng** và chỉ **một cohort treated cùng ngày**, TWFE khôi phục **+14**, giống phép 2×2. `R²` của mô hình này không phải chứng minh nhân quả: nó có thể cao vì các hiệu ứng cố định hấp thụ chênh mức nền và cú sốc tuần.

### Ô 8 — Cluster-robust SE theo quận, kèm cảnh báo cụm ít

~~~python
twfe_cluster = smf.ols(
    "confirmed_bookings ~ treated_post "
    "+ C(district_id) + C(week_id)",
    data=panel,
).fit(
    cov_type="cluster",
    cov_kwds={"groups": panel["district_id"]},
)

clustered_effect = float(
    twfe_cluster.params["treated_post"]
)
clustered_se = float(
    twfe_cluster.bse["treated_post"]
)
clustered_ci = (
    twfe_cluster.conf_int()
    .loc["treated_post"]
    .to_numpy(dtype=float)
)

assert np.isclose(clustered_effect, 14.0, atol=1e-8)
assert np.isfinite(clustered_se)
assert clustered_se >= 0
assert np.isfinite(clustered_ci).all()

print("DiD effect:", clustered_effect)
print("Cluster-robust SE:", clustered_se)
print("Approximate CI from software:", clustered_ci)
print("Number of clusters:", panel["district_id"].nunique())
~~~

**Không dùng CI/p-value này để chốt tính có ý nghĩa thống kê trong bài toán thật.** Chỉ có **8 cụm, 4 treated + 4 control**, nên xấp xỉ theo cụm thông thường có thể sai độ bao phủ. Cần quy trình suy luận cho **few clusters** và cấu trúc phân bổ thích hợp, chẳng hạn wild cluster bootstrap hoặc randomization inference khi có **thiết kế randomization thực sự**.

### Ô 9 — Nhạy cảm với việc bỏ một quận

~~~python
def compute_simple_did(frame):
    cells = (
        frame.groupby(["treated", "post"])[
            "confirmed_bookings"
        ].mean().unstack("post")
    )
    if cells.shape != (2, 2):
        raise ValueError("Cần đủ hai nhóm và hai kỳ")
    return float(
        (cells.loc[1, 1] - cells.loc[1, 0])
        - (cells.loc[0, 1] - cells.loc[0, 0])
    )

leave_one_out = pd.DataFrame([
    {
        "excluded_district": district,
        "did_without_district": compute_simple_did(
            panel.loc[panel["district_id"].ne(district)]
        ),
    }
    for district in sorted(panel["district_id"].unique())
])

assert len(leave_one_out) == 8
assert np.isfinite(
    leave_one_out["did_without_district"]
).all()

print(leave_one_out.round(3).to_string(index=False))
print(
    "Range:",
    leave_one_out["did_without_district"].min(),
    leave_one_out["did_without_district"].max(),
)
~~~

Nếu bỏ một quận mà ATT nhảy mạnh, ước lượng có thể bị chi phối bởi một địa bàn. Nhưng ngay cả khi kết quả leave-one-out khá ổn, **không chứng minh parallel trends hoặc không có spillover**; kiểm tra này chỉ xem độ nhạy đối với một phần của cấu trúc mẫu.

### Ô 10 — Phân tích kịch bản vi phạm parallel trends

Giả sử xu hướng tăng booking **không có chính sách** ở treated thực tế cao hơn control thêm \(\delta\) booking/quận-tuần giữa pre và post. Khi đó:

\[
\boxed{
ATT(\delta)=\widehat\tau_{DiD}-\delta.
}
\]

- Nếu \(\delta=0\), DiD giữ nguyên **14**.
- Nếu \(\delta=4\), tác động điều chỉnh còn **10**.
- Nếu \(\delta=8\), còn **6**.
- Nếu \(\delta=14\), chênh quan sát có thể được giải thích **toàn bộ bởi xu hướng phản thực tế khác biệt**, ATT điều chỉnh bằng 0.

**Không được coi \(\delta\) là tham số quan sát được sau can thiệp.** Đây là **giả định sensitivity** về phần xu hướng chưa nhìn thấy, dùng để đánh giá kết luận mạnh/yếu ra sao.

~~~python
differential_trend_scenarios = pd.DataFrame({
    "extra_untreated_trend_in_treated": [-4, 0, 4, 8, 14],
})

differential_trend_scenarios["adjusted_att"] = (
    did_estimate
    - differential_trend_scenarios[
        "extra_untreated_trend_in_treated"
    ]
)

np.testing.assert_allclose(
    differential_trend_scenarios["adjusted_att"],
    [18, 14, 10, 6, 0],
)

print(
    differential_trend_scenarios
    .to_string(index=False)
)
~~~

Việc lựa chọn dãy \(\delta\) nên được gắn với thông tin nghiệp vụ **trước can thiệp**, thị trường tương tự, biến xu hướng dự báo hoặc giả định của nghiên cứu, không chỉ chọn một giá trị tạo kết luận mong muốn.

### Ô 11 — Từ ATT sang tác động tích lũy và kịch bản kinh tế

Giả sử, chỉ để minh họa:

- Có **4 quận treated**, mỗi quận có 8 tuần post.
- Mỗi booking tăng thêm thực sự có **80.000 VND lãi đóng góp biên**.
- Chi phí triển khai và vận hành chính sách trong 4 quận/8 tuần là **20.000.000 VND**.
- Không có spillover, cannibalization, thay đổi chi phí khác, hiệu ứng theo tuần hay sai số đo — **những giả định rất mạnh**.

Tổng booking tăng thêm **ước lượng**:

\[
\widehat N_{\mathrm{incremental}}
=14\times4\times8=\boxed{448}.
\]

Tổng lãi đóng góp tăng thêm giả định:

\[
448\times80.000
=\boxed{35.840.000\text{ VND}}.
\]

Lợi ích ròng giả định:

\[
35.840.000-20.000.000
=\boxed{15.840.000\text{ VND}}.
\]

~~~python
treated_units = 4
post_weeks = 8
contribution_per_extra_booking_vnd = 80_000
policy_cost_vnd = 20_000_000

estimated_incremental_bookings = (
    did_estimate * treated_units * post_weeks
)
estimated_incremental_contribution_vnd = (
    estimated_incremental_bookings
    * contribution_per_extra_booking_vnd
)
estimated_net_vnd = (
    estimated_incremental_contribution_vnd
    - policy_cost_vnd
)

assert np.isclose(estimated_incremental_bookings, 448)
assert np.isclose(
    estimated_incremental_contribution_vnd, 35_840_000
)
assert np.isclose(estimated_net_vnd, 15_840_000)

# Lợi nhuận sau điều chỉnh một giả định differential trend.
differential_trend_scenarios["scenario_net_vnd"] = (
    differential_trend_scenarios["adjusted_att"]
    * treated_units * post_weeks
    * contribution_per_extra_booking_vnd
    - policy_cost_vnd
)

print(
    "Estimated incremental bookings:",
    estimated_incremental_bookings,
)
print("Scenario net VND:", estimated_net_vnd)
print(
    differential_trend_scenarios.round(1)
    .to_string(index=False)
)
~~~

**Điểm ra quyết định:** nếu \(\delta=8\), ATT điều chỉnh còn **6 booking/quận-tuần**, lãi đóng góp \(6\times32\times80.000=15.360.000\) VND, **lợi ích ròng âm 4.640.000 VND** sau chi phí 20 triệu. Một kết luận “có lợi” có thể thay đổi chỉ vì một sai lệch xu hướng tương đối nhỏ so với ATT điểm.

Đây là phân tích **kịch bản**, không phải CI hay phân phối xác suất của lợi ích ròng. Muốn đưa ra khuyến nghị chính thức cần kiểm tra margin, cost, độ ổn định ATT và phương sai; không chỉ dựa vào phép nhân 448 booking.

### Ô 12 — Bảng bàn giao có giả định và cảnh báo

~~~python
handoff = pd.DataFrame([{
    "estimand": "ATT on treated district-weeks in post",
    "outcome_unit": "confirmed bookings per district-week",
    "n_treated_districts": treated_units,
    "n_control_districts": control_districts,
    "n_pre_weeks": 8,
    "n_post_weeks": post_weeks,
    "did_point_estimate": did_estimate,
    "pre_placebo_estimate": float(placebo_did),
    "estimated_incremental_bookings": (
        estimated_incremental_bookings
    ),
    "estimated_scenario_net_vnd": estimated_net_vnd,
    "main_identification_assumption": "parallel trends in Y(0)",
    "inference_limitation": "only 8 clusters; standard CI unreliable",
    "causal_claim_unconditional": False,
}])

assert handoff.shape == (1, 13)
assert handoff.loc[0, "did_point_estimate"] == 14
assert handoff.loc[0, "n_treated_districts"] == 4
assert handoff.loc[0, "n_pre_weeks"] == 8
assert not handoff.loc[0, "causal_claim_unconditional"]

print(handoff.to_string(index=False))
~~~

Một báo cáo có thể tái lập cần kèm thêm **nguồn dữ liệu, ngày chốt, định nghĩa eligibility/confirmed, lịch áp dụng chính sách, cách chọn nhóm control, đồ thị pretrend, kết quả nhạy cảm, cấu trúc cụm, phiên bản mã và người chịu trách nhiệm giả định kinh tế**.

## 11. Diễn giải kết quả theo ba lớp

### 11.1. Lớp mô tả: sự thật trong dữ liệu ví dụ

- Control tăng từ **100 lên 112 booking/quận-tuần**.
- Treated tăng từ **110 lên 136 booking/quận-tuần**.
- Chênh thay đổi là **+14 booking/quận-tuần**.

Đây là các **phép tính mô tả đúng dữ liệu minh họa**.

### 11.2. Lớp nhân quả: điều kiện cần để gọi +14 là ATT

Để đọc +14 như tác động trung bình của chính sách lên quận treated trong kỳ post cần lập luận có chứng cứ rằng:

- không có chính sách thì treated sẽ tăng theo xu hướng giống control;
- không có phản ứng trước thời điểm áp dụng;
- không có spillover/cannibalization giữa nhóm làm sai đối chứng;
- không có chiến dịch, cú sốc hay thay đổi định nghĩa outcome riêng nhóm cùng lúc;
- các quận và tuần được quan sát đủ, không thay đổi thành phần theo cách liên quan outcome;
- phân tích và độ bất định phù hợp với cấp quận.

**Những giả định này không thể “được chứng minh” chỉ bởi kết quả \(\widehat\tau=14\).** Pretrend và placebo chỉ là bằng chứng hỗ trợ một phần.

### 11.3. Lớp quyết định: điều kiện cần để nói chính sách đáng triển khai

Ngay cả khi ATT thật sự dương:

- chi phí chuyển đổi nhân sự và hệ thống có thể lớn;
- booking tăng có thể có giá trị biên thấp hoặc bị hủy nhiều hơn;
- lợi ích tại quận thí điểm có thể không lặp lại ở quận mới;
- rủi ro vận hành/tỷ lệ lỗi có thể vượt guardrail;
- tác động có thể giảm sau giai đoạn đầu.

Vì vậy, cần **so ATT với ngưỡng lợi ích và mức rủi ro**; không dùng đơn độc một dấu dương hay p-value để quyết định.

## 12. Mẫu báo cáo gửi người ra quyết định

Một đoạn báo cáo có thể viết:

> Trong dữ liệu **giả định** gồm 8 quận, theo dõi 8 tuần trước và 8 tuần sau khi 4 quận áp dụng thay đổi ngày **27/07/2026**, số booking confirmed bình quân của nhóm áp dụng tăng từ **110 lên 136** booking/quận-tuần; nhóm đối chứng tăng từ **100 lên 112**. Ước lượng **Difference-in-Differences** là **+14 booking/quận-tuần**, tương ứng **448 booking tăng thêm ước lượng** trên 4 quận × 8 tuần post. Diễn giải nhân quả phụ thuộc vào giả định **parallel trends của kết quả không chịu can thiệp**, không anticipation/spillover và độ ổn định định nghĩa booking. Dữ liệu chỉ có **8 cụm quận**, nên CI tiệm cận theo cụm không đủ tin cậy để kết luận mạnh về thống kê. Phân tích nhạy cảm cho thấy nếu xu hướng phản thực tế treated tự tăng thêm 8 booking/quận-tuần so với control, ATT điều chỉnh còn **6**, và lợi ích ròng trong kịch bản chi phí/lãi biên giả định trở thành **âm 4,64 triệu VND**. Cần kiểm tra lý do lựa chọn quận, xu hướng pre, chiến dịch đồng thời, spillover và dữ liệu tài chính trước quyết định nhân rộng.

**Không nên viết:**

> “Chính sách chắc chắn tạo 448 booking, lợi nhuận 15,84 triệu VND; nên triển khai ngay.”

Câu đó biến **ước lượng có điều kiện** thành **khẳng định chắc chắn**, bỏ qua cả giả định nhận diện lẫn độ bất định tài chính.

## 13. Những sai lầm phổ biến khi làm DiD

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Báo treated tăng **+26** rồi gọi là tác động | Quên xu hướng chung **+12** | Tính đúng cả hai khác biệt |
| Chỉ so treated 136 với control 112 | Bỏ qua chênh mức nền **10** | Dùng cùng thiết kế trước/sau |
| Buộc hai nhóm có mức pre bằng nhau | Hiểu sai giả định parallel trends | Kiểm tra xu hướng, không chỉ mức |
| Thấy pretrend p>0,05 rồi tuyên bố chắc chắn song song | Kiểm định pre có power thấp | Biểu đồ, thiết kế nhóm, sensitivity và kiến thức nghiệp vụ |
| Không kiểm tra anticipation | Pre bị ảnh hưởng bởi chính sách | Xác minh ngày thông báo/đào tạo |
| Bỏ qua dịch chuyển booking giữa quận | “Tăng” có thể chỉ là cannibalization | Đo spillover và tổng thị trường |
| Có chiến dịch marketing riêng nhóm cùng ngày rollout | DiD gộp nhiều can thiệp | Kiểm tra sự kiện đồng thời, nhóm/thiết kế khác |
| Dùng dữ liệu 128 quận-tuần như 128 cụm độc lập | SE quá nhỏ | Suy luận theo cấp quận và few-cluster methods |
| Dùng cluster SE thông thường với **8 quận** rồi tin ngay p-value | CI có thể không đúng bao phủ | Nêu hạn chế, phương pháp few-cluster/thiết kế mạnh hơn |
| Coi TWFE luôn trả ATT đúng khi áp dụng so le | Có thể dùng so sánh đã-treated và trọng số sai | Group-time ATT/cohort-aware estimator |
| Thay đổi thành phần quận/khách mà không phát hiện | Outcome không còn đo cùng đối tượng | Kiểm tra panel balance, exposure và mapping |
| Dùng post-treatment covariate để “điều chỉnh cho chắc” | Có thể điều chỉnh mediator/collider | Thiết kế DAG, chỉ chọn covariate theo estimand |
| DiD count rồi gọi là +14 điểm phần trăm CVR | Nhầm đơn vị và mẫu số | Định nghĩa KPI và phương pháp theo đúng grain |
| Bỏ một quận có outcome xấu để được ATT đẹp | Lựa chọn sau khi xem kết quả | Báo đầy đủ sensitivity, có quy tắc định trước |
| Lấy ATT điểm nhân cả năm | Ngoại suy hiệu ứng ngắn hạn quá xa | Ước lượng dynamic effects và điều kiện mở rộng |
| Trình bày 448 là booking đã kiểm đếm do chính sách | Phản thực tế không quan sát được | Gắn nhãn **ước lượng tăng thêm** |
| Biến lãi đóng góp giả định thành lợi nhuận chắc chắn | Chưa xác minh margin/cost | Kịch bản tài chính và guardrail |

## 14. Bài tập thực hành

**Bài 1 — So sánh ba cách.** Với control pre=100, post=112 và treated pre=110, post=136, tính (a) thay đổi treated; (b) chênh giữa nhóm ở post; (c) DiD. Vì sao chỉ (c) có thể là ước lượng ATT dưới giả định thích hợp?

**Bài 2 — Phản thực tế.** Tính số booking/quận-tuần của treated **ở post nếu không có chính sách** theo parallel trends. Giá trị này có quan sát được không? ATT điểm là bao nhiêu?

**Bài 3 — Đọc estimand.** Viết ATT bằng \(Y(1)\), \(Y(0)\). Nó nói về toàn bộ quận của thành phố, quận treated, tất cả các tháng hay chỉ giai đoạn post đã định nghĩa?

**Bài 4 — Mức nền khác nhau.** Nhóm treated có 110 booking trước, control có 100. Điều đó có tự vi phạm parallel trends không? Nêu ví dụ khi mức nền khác mà DiD vẫn hợp lý và một trường hợp chênh xu hướng khiến DiD sai.

**Bài 5 — Placebo pre.** Trong bài, placebo ở 8 tuần pre ra **+1**. Vì sao không thể coi kết quả ấy chứng minh parallel trends? Có thể bổ sung những loại kiểm tra/bằng chứng nào?

**Bài 6 — TWFE.** Trong panel 8 quận × 16 tuần, mô hình có `C(district_id)`, `C(week_id)` và `treated_post`. Mỗi phần hấp thụ sự khác biệt nào? Vì sao trong thiết kế một cohort cân bằng này hệ số tương tác khớp +14?

**Bài 7 — Độ bất định.** Có 128 dòng panel nhưng chỉ 8 quận. Vì sao SE OLS hàng độc lập có thể sai? Vì sao cluster-robust thông thường vẫn có vấn đề khi chỉ có 4 quận treated và 4 quận control?

**Bài 8 — Phân tích độ nhạy.** Nếu xu hướng không can thiệp của treated tự tăng hơn control \(\delta=4\) hoặc \(\delta=8\) booking/quận-tuần, ATT điều chỉnh là bao nhiêu? Với \(\delta=14\) thì sao?

**Bài 9 — Giá trị kinh tế.** Với ATT=14 booking/quận-tuần, 4 quận, 8 tuần post, lãi đóng góp biên 80.000 VND/booking và tổng chi phí 20 triệu VND, tính booking tăng thêm, lãi đóng góp tăng thêm và lợi ích ròng **theo kịch bản**.

**Bài 10 — Spillover.** Nếu policy làm khách ở quận control chuyển booking sang quận treated, giả định nào bị vi phạm? Tác động ước lượng đối với booking **toàn hệ thống** có thể bị phóng đại như thế nào?

**Bài 11 — Rollout so le.** A bật tháng 7, B bật tháng 8, C bật tháng 9, và hiệu ứng tăng dần theo thời gian. Vì sao một hệ số TWFE cổ điển có thể khó diễn giải như ATT chung? Kể tên một hướng tiếp cận theo cohort.

**Bài 12 — Đề xuất kiểm tra bổ sung.** Nếu khu vực treated có chương trình marketing khác đúng ngày rollout, có thể kết luận nhân quả từ DiD không? Đề xuất ít nhất ba loại bằng chứng/biện pháp điều tra.

**Bài 13 — Câu hỏi về KPI.** Nếu quản lý thực sự muốn biết “tính năng có làm **tỷ lệ khách có booking** tăng không?” thì outcome count booking/quận-tuần trong bài có trả lời trực tiếp không? Cần thay đổi định nghĩa dữ liệu như thế nào?

**Bài 14 — Viết báo cáo.** Soạn đoạn 5–7 câu có ATT, phản thực tế, giới hạn eight clusters, parallel trends, spillover và kịch bản kinh tế; không dùng từ “chắc chắn” cho phần không thể quan sát.

### Đáp án tự đối chiếu

1. **Bài 1:** (a) Treated +26; (b) post gap \(136-112=24\); (c) \((136-110)-(112-100)=\boxed{+14}\). Phương án (c) loại bớt thay đổi chung và chênh mức nền dưới **parallel trends**, không tự chứng minh giả định.
2. **Bài 2:** Phản thực tế treated post \(110+(112-100)=\boxed{122}\). Không quan sát trực tiếp được sau can thiệp; ATT ước lượng \(136-122=\boxed{14}\).
3. **Bài 3:** \(ATT=E[Y(1)-Y(0)\mid treated,\ post]\). Trong ví dụ là **bốn quận được áp dụng** trong **tám tuần sau**, đơn vị booking/quận-tuần, không tự áp dụng cho toàn thành phố hoặc nhiều năm.
4. **Bài 4:** **Không tự vi phạm.** Hai nhóm có thể khác mức nền cố định 10 booking nhưng tăng như nhau khi không can thiệp. Nếu nhu cầu treated tự tăng nhanh hơn control sau rollout, DiD có thể **đánh giá cao tác động**.
5. **Bài 5:** Placebo gần 0 chưa chứng minh counterfactual sau chính sách, nhất là với mẫu nhỏ/power thấp. Cần pretrend theo tuần, nguyên nhân chọn quận, sự kiện đồng thời, outcome đối chứng âm, thay control và sensitivity.
6. **Bài 6:** FE quận hấp thụ đặc điểm quận cố định, FE tuần hấp thụ sốc tuần chung; `treated_post` nắm thay đổi riêng treated sau rollout. Với một cohort và panel cân bằng/đều trọng số, coefficient khớp DiD 2×2.
7. **Bài 7:** Nhiều tuần trong quận tương quan, nên dòng không độc lập. **8 cụm** quá ít cho xấp xỉ cluster-robust thông thường; cần phương pháp few-cluster/thêm cụm và không phóng đại CI/p-value.
8. **Bài 8:** \(\widehat\tau(\delta)=14-\delta\). Khi \(\delta=4\): **10**; \(\delta=8\): **6**; \(\delta=14\): **0** booking/quận-tuần.
9. **Bài 9:** \(14\times4\times8=\boxed{448}\) booking ước lượng; \(448\times80.000=\boxed{35.840.000}\) VND lãi đóng góp; trừ 20 triệu còn \(\boxed{15.840.000}\) VND **theo giả định**, không phải lãi đã đo.
10. **Bài 10:** Vi phạm **no interference/spillover**. Nhóm control có thể giảm vì policy làm dịch chuyển booking, khiến DiD đánh giá “tác động” lớn trong khi booking ròng toàn hệ thống không tăng tương ứng.
11. **Bài 11:** TWFE có thể so cohort mới với cohort đã treated và trộn hiệu ứng khác nhau với trọng số không mong muốn. Cân nhắc **Callaway–Sant’Anna**, **Sun–Abraham** hoặc group-time ATT khác phù hợp.
12. **Bài 12:** Không thể tách riêng policy và marketing chỉ từ DiD thô. Cần lịch campaign, ngân sách, tác động theo quận/tuần, control thay thế, khu vực tương tự không nhận campaign, hoặc thiết kế rollout/experiment tốt hơn.
13. **Bài 13:** **Không trực tiếp.** Cần dữ liệu **khách đủ điều kiện** và cờ **mỗi khách có ít nhất một booking confirmed**, tính tỷ lệ theo quận/tuần với mẫu số và cấu phần ổn định; chọn estimator phù hợp tỷ lệ và thiết kế DiD.
14. **Bài 14:** Có thể viết “Trong panel giả định 8 quận × 16 tuần, DiD ước lượng +14 booking/quận-tuần. Phản thực tế treated sau policy theo xu hướng control là 122, thấp hơn 136 quan sát. Để gọi đó là ATT cần giả định parallel trends và không anticipation/spillover. Tập dữ liệu chỉ có 8 cụm nên độ bất định ước lượng bằng cluster-robust thông thường chưa đáng tin. Ước lượng 448 booking tăng thêm và lợi ích ròng 15,84 triệu VND phụ thuộc giả định nhận diện cùng chi phí/lãi biên. Cần kiểm tra xu hướng pre, yếu tố đồng thời và khả năng mở rộng trước quyết định.”

## 15. Checklist trước khi dùng kết quả DiD cho quyết định

- [ ] Xác định **chính sách**, ngày bắt đầu, quận treated/control và thời điểm control có thể nhận policy.
- [ ] Chốt **estimand**: ATT trên đơn vị nào, trong các tuần nào, với outcome nào.
- [ ] Chốt **đơn vị đo**: booking, khách, phiên hay tỷ lệ; không trộn số đếm với phần trăm.
- [ ] Kiểm tra khóa **đơn vị × tuần**, trùng dòng, missing, trạng thái confirmed, timezone và dữ liệu chốt đủ độ chín.
- [ ] Xác minh **panel cân bằng** hoặc nêu rõ cách xử lý panel không cân bằng/mất mẫu.
- [ ] So sánh đặc điểm nền và lý do phân bổ quận treated/control.
- [ ] Vẽ **pretrend nhiều tuần**, không chỉ 1 trung bình trước; không coi p-value lớn là chứng minh song song.
- [ ] Kiểm tra thời điểm **thông báo/đào tạo**, xác nhận no anticipation.
- [ ] Kiểm tra **spillover, booking dịch chuyển, chiến dịch đồng thời và thay đổi mapping**.
- [ ] Tính DiD 2×2 minh bạch và đối soát bằng hồi quy nếu thiết kế phù hợp.
- [ ] Khi dùng FE, chọn cấu trúc phù hợp với **cohort và thời gian**, không máy móc TWFE cho staggered adoption.
- [ ] Suy luận phương sai đúng **cấp áp dụng chính sách**, chú ý small number of clusters và phụ thuộc chéo.
- [ ] Báo ATT điểm, độ bất định nếu phương pháp đáng tin, biểu đồ pre, placebo và sensitivity.
- [ ] Không điều chỉnh biến **chịu tác động bởi policy** một cách tự động.
- [ ] Tính kinh tế với **lãi đóng góp biên, chi phí, spillover và guardrail** đã xác minh.
- [ ] Tách **ước lượng tăng thêm** khỏi booking thật đã kiểm đếm và tác động có thể nhân rộng.
- [ ] Lưu phiên bản dữ liệu/mã, ngày chốt, giả định và người chịu trách nhiệm kết luận.

## Ghi nhớ

- **DiD = thay đổi treated − thay đổi control**, không chỉ là trước–sau hay so hai nhóm tại kỳ sau.
- **ATT yêu cầu phản thực tế**. Với ví dụ, treated post không chính sách được ước lượng là **122**, so với **136** quan sát, tạo **+14 booking/quận-tuần**.
- **Parallel trends của kết quả tiềm năng không can thiệp** là giả định nhận diện cốt lõi; **không đòi mức nền bằng nhau**.
- **Pretrend đẹp hoặc placebo nhỏ không chứng minh** xu hướng phản thực tế hậu kỳ đúng; phải xét cơ chế phân bổ, sự kiện đồng thời và spillover.
- **FE quận và FE tuần** hữu ích trong một cohort cân bằng, nhưng không tự chữa sai thiết kế hoặc omitted time-varying confounder.
- **128 quận-tuần không phải 128 quận độc lập**; chỉ 8 cụm là cảnh báo rất lớn khi báo CI/p-value.
- **TWFE truyền thống không tự là ATT đúng** khi rollout so le và tác động dị biệt; cần estimator theo cohort/thời gian phù hợp.
- **Tác động điểm dương không đồng nghĩa lợi ích chắc chắn**: kịch bản giá trị, chi phí, mức độ bất định và khả năng nhân rộng phải được kiểm tra.

Tư duy **“chốt chính sách và estimand → dựng nhóm/cửa sổ đúng → kiểm tra giả định phản thực tế → tính hai khác biệt → đối soát hồi quy → đánh giá xu hướng, phương sai và độ nhạy → chuyển sang giá trị kinh doanh có điều kiện”** giúp người làm DATA_ANALYTICS biến một biến động KPI thành một phân tích nhân quả minh bạch, có thể kiểm chứng và có giới hạn rõ ràng.
