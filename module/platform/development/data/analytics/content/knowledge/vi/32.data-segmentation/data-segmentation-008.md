# Xây dựng hồ sơ nhóm bằng phân phối và biến phân biệt

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **hồ sơ phân khúc (segment profile)** là gì và vì sao nó phải mô tả **cả phân phối của biến**, không chỉ trung bình hoặc một nhãn persona.
2. Phân biệt rõ **biến dùng để tạo nhóm**, **biến dùng để mô tả nhóm** và **biến dùng để kiểm chứng giá trị/hiệu quả phân khúc**, tránh tự xác nhận bằng chính dữ liệu đã tạo nhóm.
3. Tạo bảng profile gồm **cỡ nhóm, tỷ trọng, mean/median, quantiles, tỷ lệ bằng 0, nhóm giá trị cao, thành phần biến phân loại** và mẫu số rõ ràng.
4. Xác định **biến phân biệt nhóm** bằng độ chênh, tỷ lệ so với baseline, khoảng cách phân phối, độ chồng lắp và tính ổn định; không gọi một biến là “nguyên nhân” chỉ vì nó tách nhóm tốt.
5. Nhận diện các bẫy: **outlier, zero-inflation, skewness, group size nhỏ, leakage, double dipping, missingness, Simpson's paradox, sampling/selection bias, gán nhãn chủ quan**.
6. Lập profile tái lập bằng **Python/pandas** hoặc **R**, có kiểm tra khóa, đơn vị phân tích, thời gian, quy tắc nhóm và kết quả số.
7. Trình bày phân khúc bằng **bảng, box/violin/ECDF, stacked composition và heatmap chuẩn hóa** mà không che độ bất định hay làm sai mẫu số.
8. Chuyển kết quả phân khúc thành **giả thuyết hành động và kế hoạch kiểm chứng** bằng nghiên cứu người dùng hoặc A/B test có đơn vị ngẫu nhiên hóa rõ ràng.

Trong chương **Phân khúc dữ liệu** của module **DATA_ANALYTICS**, người phân tích cần biến câu hỏi kinh doanh thành kế hoạch phân tích, dùng **Python hoặc R** để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Bài này tập trung vào giai đoạn **sau khi đã có các nhãn nhóm**:

> **Những nhóm này thực sự khác nhau ở hành vi nào, khác về mức điển hình hay ở phần đuôi phân phối, khác do cấu trúc khách hàng hay do cách đo lường — và sự khác biệt đó hữu ích cho quyết định nào?**

**Nguyên tắc:** Một segment profile tốt phải trả lời **“bao nhiêu người, khác thế nào, khác với ai, khác ở mức nào, có đáng tin không và có thể làm gì tiếp?”**; không chỉ đặt tên nhóm theo trực giác.

> **Phạm vi ví dụ:** Tất cả số liệu và tình huống nền tảng tìm chỗ thuê trong bài là **dữ liệu tổng hợp giả định dành riêng cho học tập**; không phải dữ liệu thực, cấu trúc sản phẩm hay hiệu suất của bất kỳ công ty nào.

## 1. Phân khúc khác với hồ sơ phân khúc

### 1.1. Ba công việc phải tách nhau

| Công việc | Câu hỏi | Ví dụ | Sản phẩm đầu ra |
| --- | --- | --- | --- |
| **Segmentation** | Ai thuộc nhóm nào, theo quy tắc nào? | Gán user vào G1, G2, G3 theo mô hình hoặc tiêu chí đã định | Một segment_id cho mỗi đơn vị hợp lệ |
| **Profiling** | Nhóm có phân phối hành vi/bối cảnh như thế nào? | G1 có bao nhiêu người không lưu tin? G3 có phổ lượt tìm kiếm ra sao? | Bảng phân phối, mô tả, khác biệt so baseline |
| **Validation** | Cách chia này có ổn định, có ý nghĩa và hỗ trợ quyết định không? | Nhóm có được tái tạo ở cohort mới? Giải pháp được đề xuất có tăng kết quả thật? | Bằng chứng ngoài mẫu, audit, nghiên cứu, thí nghiệm |

Các bước có liên quan nhưng **không được đánh đồng**. Ví dụ thuật toán K-means dùng **số lần tìm kiếm** làm feature; việc sau đó tìm thấy ba nhóm có trung bình tìm kiếm khác nhau **chủ yếu phản ánh quy tắc thuật toán**, chưa chứng minh phân khúc là hữu ích cho kinh doanh.

### 1.2. Một câu mô tả đủ cơ sở

Mô tả yếu:

> “G3 là khách hàng tốt nhất, thích sản phẩm hơn và sẽ mang lại nhiều doanh thu.”

Mô tả có căn cứ hơn:

> “Trong **cohort giả định có 24 người dùng** (8 người/nhóm), G3 có **median 11 lượt tìm kiếm trong 30 ngày**, so với G1 median 2 và G2 median 5. G3 có **7/8 người đạt first-value event trong 7 ngày** và **6/8 người quay lại ngày 14–20**. Các tỷ lệ dựa trên n=8/nhóm, còn bất định cao; chưa có bằng chứng G3 có giá trị kinh tế cao hơn hoặc rằng tăng tìm kiếm sẽ gây tăng retention.”

Hồ sơ thứ hai **nêu đơn vị, thời gian, phân phối, kích cỡ, giới hạn và thứ có thể kiểm chứng**.

### 1.3. Grain và membership

Nếu một user có 8 phiên hoặc 30 events, **đơn vị profile là user** thì người ấy vẫn chỉ góp **một bản ghi** vào một phân khúc. Nếu mục tiêu là doanh nghiệp B2B:

- **User segment**: mỗi user một nhóm; xem hành vi cá nhân.
- **Account segment**: mỗi account một nhóm; aggregate đúng account trước khi phân cụm/profile.
- **Customer segment**: một khách có thể có nhiều account; không dùng n_account làm n_customer.
- **Session segment**: mỗi phiên là đơn vị, dễ thay đổi khi sessionization đổi; không đại diện trực tiếp cho người dùng.

Tử số, mẫu số và biểu đồ **phải nhất quán với grain**. Một bảng có 24 user nhưng 1.000 event log không được lấy n=1.000 để báo tỷ lệ **người dùng**.

### 1.4. Phân đoạn cứng và thành viên mềm

Trong **hard segmentation**, mỗi user thuộc một nhóm: G1, G2 hoặc G3. Với **soft/probabilistic segmentation**, một user có thể có:

\[
P(G1\mid x)=0{,}2,\quad
P(G2\mid x)=0{,}6,\quad
P(G3\mid x)=0{,}2.
\]

Nếu làm profile theo **hard label**, phải nêu cách chọn nhóm lớn nhất và ngưỡng tin cậy. Nếu làm profile theo **membership weights**, n hiệu dụng, weighted means và CI phải được thiết kế riêng; **không coi user có trọng số 0,6 là 0,6 lần quan sát độc lập**. Bài này tập trung vào **hard segment** cố định để minh họa minh bạch.

## 2. Chốt hợp đồng phân khúc trước khi đọc profile

Một metric/profile contract nên ghi:

| Trường | Định nghĩa trong ví dụ |
| --- | --- |
| **Population** | 24 user tìm thuê hợp lệ, đăng ký tại 01/10/2026 trong tình huống giả định |
| **Entity grain** | **user_id**, một hàng/người |
| **Segment membership** | G1, G2, G3, gán tại signup theo một quy tắc baseline đã cố định |
| **Model/rule version** | DEMO-SEG-v1, không đổi trong giai đoạn quan sát |
| **Observation window** | Hành vi trong \([signup, signup+30\,days)\), UTC |
| **Early milestone** | Đạt first-value event trong \([signup,signup+7\,days)\) |
| **Downstream milestone** | Có meaningful session trong \([signup+14d,signup+21d)\) |
| **Categorical attributes** | acquisition_channel, device_at_signup, urgency_at_signup |
| **Missing/exclusions** | Không thiếu trong bộ dữ liệu dạy học; dữ liệu thật phải có missing bucket và QC |
| **Data cutoff** | 01/11/2026 00:00 UTC, đủ 30 ngày kể từ signup |
| **Denominator** | **8 user ở từng nhóm**, **24 user toàn bộ cohort** |
| **Purpose** | Profile và khám phá; không tự suy hiệu ứng nhân quả |

**Lưu ý về quy tắc gán nhóm:** Nhãn G1–G3 được cung cấp **trước giai đoạn hành vi 30 ngày** trong ví dụ, không được học lại từ các outcome sau đó. Cách gán cụ thể là dữ kiện dạy học giả định, **không phải mô hình đã được kiểm chứng**. Trong phân tích thật, phải lưu đầy đủ **rule/features/fit period/assignment timestamp**; kiểm tra cẩn thận liệu bất kỳ biến đang dùng profile có nằm trong rule tạo nhóm hay không.

### 2.1. Định nghĩa khái niệm “biến phân biệt”

Một biến có thể tách nhóm trên nhiều góc:

- **Khác về vị trí phân phối:** median tìm kiếm G3 cao hơn G1.
- **Khác về hình dạng:** hai nhóm cùng mean nhưng một nhóm có nhiều số 0 và đuôi dài.
- **Khác về tỷ lệ thuộc một loại:** kênh paid xuất hiện 62,5% ở G1 nhưng chỉ 25% ở G3.
- **Khác về độ biến thiên:** một nhóm đồng đều, nhóm kia gồm một số ít user cực lớn.
- **Khác về outcome về sau:** meaningful retention khác nhau, nhưng cần kiểm tra cohort, leakage và confounding.

“Phân biệt tốt” không có nghĩa **“gây ra”**, **“mọi người trong nhóm đều như vậy”** hoặc **“cần nhắm quảng cáo vào nhóm ấy”**. Cần đọc cả độ chồng lắp và độ tin cậy.

### 2.2. Ba lớp biến không nên trộn

**Lớp A — Input tạo nhóm:** chẳng hạn hành vi ở kỳ trước, thuộc tính baseline, embedding. Nếu chính biến đó dùng để chia nhóm, khác biệt nội bộ dễ là **hệ quả của thiết kế**.

**Lớp B — Descriptors:** biến mô tả được đo đáng tin cậy và phù hợp mục tiêu giải thích, có thể cùng nguồn với input nhưng phải dán nhãn “đã dùng để tạo nhóm” nếu trùng.

**Lớp C — External validation:** outcome đo sau khi gán nhóm, không dùng khi fit/tune hoặc đặt tên nhóm; ví dụ activation, retention, conversion, satisfaction hay net revenue. **Dùng holdout/out-of-time** để hạn chế double dipping.

Nếu segment được tạo từ **retention_30d**, rồi trình bày tỷ lệ retention khác nhau là bằng chứng “phân khúc dự báo retention”, đó là **target leakage/tautology**. Một phép kiểm chứng có giá trị hơn cần nhãn nhóm chốt tại thời điểm ra quyết định **trước outcome**.

## 3. Case study: 24 người dùng, ba nhóm G1–G3

Giả sử một ứng dụng tìm thuê muốn hiểu nhu cầu và mức tương tác của người dùng mới. Các nhãn **G1, G2, G3** đã được chốt tại signup. Ba nhóm không có hàm ý tốt/xấu; chỉ là **định danh trung tính**.

### 3.1. Các trường dữ liệu

- **search_30d**: số lượt tìm kiếm hợp lệ trong 30 ngày.
- **save_30d**: số lượt lưu tin hợp lệ trong 30 ngày.
- **contact_30d**: số yêu cầu liên hệ hợp lệ trong 30 ngày.
- **activated_7d**: có ít nhất một lần chủ động xem chi tiết tin phù hợp trong 7 ngày, 1/0.
- **retained_14_20d**: có meaningful session trong ngày 14–20 sau signup, 1/0.
- **paid_channel**: user đến từ acquisition channel có trả phí tại signup, 1/0.
- **mobile_signup**: thiết bị tại đăng ký là mobile, 1/0.
- **high_urgency**: đã chủ động chọn mức độ cần tìm chỗ ở “gấp” tại signup, 1/0. Đây là câu trả lời khảo sát trong ví dụ, **không phải đặc tính nhạy cảm hoặc suy đoán cá nhân**.

Cả ba biến đếm đều là **số sự kiện trong cửa sổ giống nhau**, đơn vị **lượt/user/30 ngày**, nhưng **mỗi user được đếm một lần trong thống kê phân phối**. Không có bản ghi thiếu, tài khoản thử nghiệm hoặc event bot trong fixture.

### 3.2. Dữ liệu thô tóm tắt theo nhóm

Thứ tự các phần tử trong từng mảng tương ứng với **user 01–08 của nhóm**, không phải tám thời điểm của một người:

| Biến | G1 — 8 user | G2 — 8 user | G3 — 8 user |
| --- | --- | --- | --- |
| **search_30d** | 1, 1, 2, 2, 2, 3, 3, 4 | 3, 4, 4, 5, 5, 6, 6, 7 | 7, 8, 9, 10, 12, 14, 16, 20 |
| **save_30d** | 0, 0, 0, 0, 0, 0, 2, 6 | 0, 1, 1, 1, 1, 1, 1, 2 | 2, 3, 3, 4, 4, 5, 7, 12 |
| **contact_30d** | 0, 0, 0, 0, 0, 0, 0, 1 | 0, 0, 0, 1, 1, 1, 2, 2 | 0, 1, 1, 2, 2, 3, 3, 5 |
| **activated_7d** | 0, 0, 0, 0, 1, 0, 0, 0 | 1, 0, 1, 1, 1, 0, 1, 0 | 1, 1, 1, 1, 1, 1, 1, 0 |
| **retained_14_20d** | 0, 0, 0, 1, 0, 0, 0, 0 | 0, 1, 0, 1, 1, 0, 1, 0 | 1, 1, 1, 0, 1, 1, 0, 1 |
| **paid_channel** | 1, 1, 1, 1, 1, 0, 0, 0 | 1, 1, 1, 0, 0, 0, 0, 0 | 1, 1, 0, 0, 0, 0, 0, 0 |
| **mobile_signup** | 1, 1, 1, 1, 1, 1, 0, 0 | 1, 1, 1, 1, 0, 0, 0, 0 | 1, 1, 0, 0, 0, 0, 0, 0 |
| **high_urgency** | 0, 0, 0, 0, 0, 0, 0, 0 | 0, 0, 1, 0, 1, 0, 0, 1 | 1, 1, 1, 1, 1, 0, 1, 0 |

**Cách đọc:** User G1-08 có **4 search, 6 save và 1 contact**; một người có save nhiều dù đa số G1 không lưu tin. User G2-01 có **0 save** nhưng **đạt activation 7d** — qualified view không buộc phải lưu tin. Nhờ nêu rõ như vậy, người học không vô tình ép tất cả hành vi vào một funnel tuyến tính không có trong dữ liệu.

**Các tổng đối soát:** 24 user; search 18+40+96=**154**, save 8+8+40=**56**, contact 1+7+17=**25**, activated 1+5+7=**13**, retained 1+4+6=**11**, paid-channel 5+3+2=**10**, mobile 6+4+2=**12**, urgency cao 0+3+6=**9**.

### 3.3. Bảng profile đầu tiên — đủ cả quy mô và hình dạng

| Chỉ số | **G1** | **G2** | **G3** | **Toàn cohort** |
| --- | ---: | ---: | ---: | ---: |
| **Số user** | **8** | **8** | **8** | **24** |
| **Tỷ trọng user** | **33,33%** | **33,33%** | **33,33%** | **100%** |
| **Search mean / user** | **2,25** | **5,00** | **12,00** | **6,42** |
| **Search median / user** | **2** | **5** | **11** | **5** |
| **Save mean / user** | **1,00** | **1,00** | **5,00** | **2,33** |
| **Save median / user** | **0** | **1** | **4** | **1** |
| **Save P75 / user** | **0,5** | **1** | **5,5** | — |
| **Không save (count=0)** | **6/8=75,00%** | **1/8=12,50%** | **0/8=0%** | **7/24=29,17%** |
| **Contact mean / user** | **0,125** | **0,875** | **2,125** | **1,042** |
| **Ít nhất một contact** | **1/8=12,50%** | **5/8=62,50%** | **7/8=87,50%** | **13/24=54,17%** |
| **Activated trong 7d** | **1/8=12,50%** | **5/8=62,50%** | **7/8=87,50%** | **13/24=54,17%** |
| **Retained ngày 14–20** | **1/8=12,50%** | **4/8=50,00%** | **6/8=75,00%** | **11/24=45,83%** |
| **Paid acquisition channel** | **5/8=62,50%** | **3/8=37,50%** | **2/8=25,00%** | **10/24=41,67%** |
| **Mobile at signup** | **6/8=75,00%** | **4/8=50,00%** | **2/8=25,00%** | **12/24=50,00%** |
| **Urgency cao tại signup** | **0/8=0%** | **3/8=37,50%** | **6/8=75,00%** | **9/24=37,50%** |

**Quan trọng:** Con số n=8/nhóm rất nhỏ. Các tỷ lệ 12,5%, 62,5%, 87,5% tăng theo từng user; đây là **dữ liệu minh họa để học kỹ thuật**, không phải đủ bằng chứng để ra quyết định cá nhân hóa hay triển khai toàn hệ thống.

### 3.4. Nhận xét profile có căn cứ

- **G1:** tương tác tìm kiếm thấp hơn; median save=0, nhưng **một user lưu 6 tin**, nên không thể gọi tất cả G1 là “không quan tâm”.
- **G2:** search median 5, save mean=1 như G1 nhưng **7/8 user có ít nhất một save**, mô tả nhóm có hành vi lưu tin **phân bố đều hơn**.
- **G3:** search median 11, save median 4 và 7/8 user contact ít nhất một lần, nhưng vẫn có **một người 0 contact** và **hai người không retained** trong kỳ.
- **Kênh/thiết bị/urgency** có thành phần khác theo nhóm, vì thế tổng quan khác biệt về engagement có thể chịu ảnh hưởng của **cơ cấu nhóm, intent và cơ hội dùng sản phẩm**, không nhất thiết do cách đặt tên nhóm.
- **Activation/retention** xuất hiện sau thời điểm gán nhóm và hữu ích cho kiểm chứng ngoài logic tạo nhóm, **nếu** segment_id được chốt thực sự trước outcome, dữ liệu đủ kỳ và không có leakage.

## 4. Tại sao mean thôi chưa đủ?

### 4.1. Hai nhóm có mean bằng nhau nhưng người dùng điển hình khác nhau

G1 có save:

\[
(0,0,0,0,0,0,2,6),\qquad
\bar{x}_{G1}=\frac{8}{8}=1.
\]

G2 có save:

\[
(0,1,1,1,1,1,1,2),\qquad
\bar{x}_{G2}=\frac{8}{8}=1.
\]

Nếu bảng chỉ có **mean=1**, bạn sẽ tưởng hai nhóm giống nhau. Nhưng:

| Thước đo | G1 | G2 |
| --- | ---: | ---: |
| **Mean** | 1 | 1 |
| **Median** | **0** | **1** |
| **P25–P75** (quy tắc nội suy tuyến tính) | **0–0,5** | **1–1** |
| **P90** | **3,2** | **1,3** |
| **P(save=0)** | **75,00%** | **12,50%** |
| **P(save≥1)** | **25,00%** | **87,50%** |
| **Max** | **6** | **2** |

**Diễn giải:** Ở G1, mean được kéo lên bởi một người có 6 saves và một người có 2; G2 có 6 người save đúng một lần. **Giá trị trung bình giống nhau nhưng trải nghiệm và cơ hội can thiệp khác nhau**.

Đối với dữ liệu count không âm, thường cần ít nhất:

- \(n\), số missing.
- Mean và median.
- P25, P75, có thể P90/P95 nếu n đủ lớn.
- Tỷ lệ bằng 0.
- Tỷ lệ vượt một ngưỡng **có ý nghĩa nghiệp vụ** được định nghĩa trước.
- Max/outlier count, nhưng không lạm dụng max như đại diện một nhóm.

### 4.2. Quantile của dữ liệu rời rạc cần biết quy ước

Trong bảng trên, **P75 của G1 = 0,5** dù không user nào có “nửa lượt lưu”. Đây là kết quả từ **nội suy giữa quan sát có thứ tự** theo quy tắc mặc định của pandas và R (type=7), không phải một hành vi nửa lần.

Nếu metric đòi quantile phải là giá trị thực đã quan sát, có thể dùng **nearest-rank quantile**; khi so sánh qua các nhóm, phải **giữ cùng phương pháp**. Với n=8, P90/P95 rất nhạy một cá thể, nên luôn kèm n và biểu đồ điểm thực.

### 4.3. Zero-inflation và hai câu hỏi tách biệt

Đối với hành vi có rất nhiều số 0 như saves hoặc contacts, hai câu hỏi khác nhau:

1. **Có tham gia hành vi không?** \(P(X>0)\).
2. **Nếu đã tham gia, cường độ bao nhiêu?** \(E[X\mid X>0]\).

Trong G1:

\[
P(\mathrm{save}>0)=2/8=25\%,\quad
E[\mathrm{save}\mid \mathrm{save}>0]=(2+6)/2=4.
\]

Trong G2:

\[
P(\mathrm{save}>0)=7/8=87{,}5\%,\quad
E[\mathrm{save}\mid \mathrm{save}>0]=8/7\approx1{,}14.
\]

G1 có ít người lưu nhưng hai người đó lưu nhiều; G2 có nhiều người lưu nhưng mỗi người lưu ít hơn. Vì vậy **chiến lược tăng số người bắt đầu lưu** khác với **chiến lược giúp người đã lưu quản lý nhiều lựa chọn**.

### 4.4. Outlier không đồng nghĩa dữ liệu sai

User G3-08 save 12 tin, so với median nhóm là 4. Có thể là:

- Người thật sự đang tìm nhiều lựa chọn.
- Một người có nhiệm vụ tìm giúp gia đình.
- Retry/duplicate event chưa loại.
- Bot hoặc automation.

**Không xóa vì “nhìn cao”**. Nên xác minh event_id, user identity, cap rule, measurement window; báo **cả bản chuẩn và sensitivity analysis** nếu có lý do QC hợp lý. Không tự bỏ một người rồi kết luận nhóm G3 đồng nhất hơn.

### 4.5. Độ chồng lắp quan trọng hơn tên nhóm

G1 search từ **1 đến 4**, G2 **3 đến 7**, G3 **7 đến 20**. Có chồng lắp ở search=3,4 giữa G1/G2 và search=7 giữa G2/G3. Vì vậy không viết “mọi G3 đều tìm nhiều hơn mọi G2” khi G3 min=7 và G2 max=7 (có tie); càng không khẳng định mọi biến trong nhóm đều phân biệt hoàn toàn.

Một profile tốt nên nêu cả:

- **Typical separation:** median, mean, quantile shift.
- **Distribution overlap:** box/violin/ECDF/histogram.
- **Within-segment heterogeneity:** phương sai, IQR, zero share, tails.
- **Size và uncertainty:** n, missing, cấu trúc phụ thuộc.

## 5. Biến phân biệt nhóm: so với ai và theo thước đo nào?

### 5.1. Chọn một reference population minh bạch

Ba baseline thường dùng:

1. **Segment so với toàn cohort**: dễ hiểu để làm index/lift.
2. **Segment so với phần còn lại**: hữu ích khi muốn biết nhóm có khác “không thuộc nhóm” không.
3. **So với segment mục tiêu cụ thể**: G3 với G2 nếu ra quyết định chuyển đổi hành vi hoặc thiết kế journey.

**Không được âm thầm đổi reference** giữa các biến. G3 so với toàn cohort có G3 nằm trong mẫu số, nên mức chênh bị kéo về trung bình; so G3 với phần còn lại không có tính chất này. Hai phép so có mục đích khác nhau.

### 5.2. Chênh lệch tuyệt đối đối với biến nhị phân

Ví dụ **high urgency tại signup**:

- G3: \(6/8=75\%\).
- G1+G2: \((0+3)/(8+8)=3/16=18{,}75\%\).

Chênh lệch:

\[
\boxed{
\Delta_{G3\;vs\;rest}
=75\%-18{,}75\%=56{,}25\text{ điểm phần trăm}.
}
\]

**Đúng:** “Tỷ lệ self-reported urgency cao của G3 lớn hơn phần còn lại **56,25 pp** trong dữ liệu giả định.” **Sai:** “G3 được phân khúc vì urgency gây ra 56,25% thay đổi hành vi.” Không có phép suy nhân quả hay phần trăm biến thiên nào được xác định từ chênh lệch tỷ lệ này.

### 5.3. Index/lift so với baseline toàn cohort

Với một biến nhị phân \(X\), có thể tính:

\[
\mathrm{Index}_{g}(X)
=\frac{P(X=1\mid G=g)}{P(X=1)}.
\]

Ví dụ **paid acquisition channel**:

- Toàn cohort: \(10/24=41{,}67\%\).
- G1: \(5/8=62{,}5\%\).

\[
\mathrm{PaidChannelIndex}_{G1}
=\frac{0{,}625}{10/24}
=\boxed{1{,}50}.
\]

Nghĩa là tỷ lệ paid-channel trong G1 bằng **1,5 lần tỷ lệ toàn cohort**. Đây là **composition index**, không phải tỷ lệ chuyển đổi hay “hiệu quả quảng cáo cao hơn 50%”. Nếu \(P(X=1)=0\), index không xác định; không chia cho 0 hoặc tự viết vô cực rồi xếp hạng.

Ví dụ **high urgency** ở G3:

\[
\mathrm{UrgencyIndex}_{G3}
=\frac{6/8}{9/24}
=\boxed{2{,}00}.
\]

Điều này giúp nhận diện đặc điểm nào “over-index” trong nhóm, **nhưng ở n=8 một cá thể thay đổi tỷ lệ 12,5 pp**, nên không vội triển khai chính sách.

### 5.4. Chênh lệch mean/median đối với biến count

G3 search mean = \(96/8=12\).

G1+G2 search mean = \((18+40)/16=3{,}625\).

\[
\boxed{
\Delta_{\mathrm{search\ mean}}
=12-3{,}625
=8{,}375\;\mathrm{lượt/user/30d}.
}
\]

**So median:** G3 median 11, G2 median 5, G1 median 2. Khi dữ liệu lệch đuôi, median/IQR có thể đáng tin hơn mean để mô tả một user điển hình; nhưng mean vẫn hữu ích cho tính **tổng volume** và capacity.

**Không biến mean của count thành phần trăm conversion**: 12 searches/user là giá trị đếm, có thể lớn hơn 1, không phải xác suất 1.200%.

### 5.5. Khoảng cách phân phối

Với hai hàm phân phối thực nghiệm \(F_{G1}(x),F_{G2}(x)\), thống kê khoảng cách Kolmogorov–Smirnov:

\[
\boxed{
D_{KS}=\sup_x\left|F_{G1}(x)-F_{G2}(x)\right|.
}
\]

Trong phân phối **save_30d** G1/G2, tại \(x=0\):

\[
F_{G1}(0)=6/8=0{,}75,\qquad
F_{G2}(0)=1/8=0{,}125,
\]

do đó:

\[
\boxed{D_{KS}=0{,}625}.
\]

Tức khác biệt lớn nhất giữa hai ECDF là **62,5 điểm phần trăm** trong bộ số nhỏ giả định. Đây là **thước đo hình dạng mẫu**, không phải “62,5% người chắc chắn thuộc nhóm khác”, và một p-value của KS với **ties/giá trị đếm rời rạc** cần rất thận trọng vì nhiều công thức chuẩn giả định biến liên tục.

Các lựa chọn khác tùy dữ liệu:

| Thước đo | Khi nào hữu ích | Cảnh báo |
| --- | --- | --- |
| **Mean/median difference** | Dễ giải thích bằng đơn vị gốc | Có thể bỏ qua phân phối đa đỉnh/đuôi |
| **IQR, zero share, P90** | Count lệch, nhiều số 0 | P90 không ổn định khi n nhỏ |
| **KS distance / ECDF** | Tìm khác biệt toàn hình dạng | Ties và n nhỏ, không tự suy causal |
| **Wasserstein distance** | So phân phối trên cùng thang định lượng | Nhạy thang đo; cần quan tâm unit |
| **Standardized mean difference (SMD)** | So mức chênh bằng đơn vị độ lệch chuẩn | Không thể hiện hết shape, n nhỏ dễ dao động |
| **Cramér's V** | Liên hệ nhóm với biến categorical nhiều mức | Không có chiều tác động; expected counts nhỏ |
| **Information gain / mutual information** | Xếp biến phân biệt theo dependency phi tuyến | Dễ bias do nhiều mức/estimation, cần validation |

Không có một bảng xếp hạng “biến tốt nhất” khách quan nếu mỗi thước đo ưu tiên tính chất khác nhau. Định nghĩa trước **mục tiêu ra quyết định**, rồi chọn metric phù hợp.

### 5.6. Một biến có thể phân biệt nhưng không hành động được

Ví dụ **channel** và **device** khác nhau theo nhóm. Điều đó có thể giúp kiểm tra **mix** hoặc trải nghiệm khác giữa mobile/web, nhưng:

- Không nên suy “đổi thiết bị của user sẽ làm họ chuyển sang nhóm G3”.
- Không nên coi kênh paid là đặc tính nội tại của người dùng.
- Không nên dùng nhóm để suy đặc điểm nhạy cảm hoặc áp đặt điều kiện bất lợi.
- Nên xem **cơ hội tiếp cận tính năng, chất lượng tracking và khả năng thực hiện hành vi** theo thiết bị.

Một biến chỉ hữu ích cho quyết định khi nó **được đo đáng tin, có thể diễn giải, không gây rủi ro công bằng/riêng tư và liên quan đến một giả thuyết can thiệp hợp lý**.

## 6. Đọc hình dạng phân phối bằng biểu đồ phù hợp

### 6.1. Bảng mean không thay thế biểu đồ điểm

Trong một nhóm chỉ có **8 user**, biểu đồ phù hợp nhất để thấy tính khác nhau ở đuôi là **strip/dot plot** hoặc **ECDF** có n rõ. Boxplot vẫn hữu ích nhưng có thể giấu việc một nhóm có **6 người bằng 0**. Violin plot nội suy mật độ từ n=8 có thể làm người xem tưởng dữ liệu mịn hơn thực tế.

| Câu hỏi | Biểu đồ đề xuất | Cần hiển thị |
| --- | --- | --- |
| Ai có nhiều/little saves? | Strip + boxplot theo segment | Các điểm user, median, P25–P75, trục 0–12 |
| Hai nhóm cùng mean có khác distribution không? | ECDF saves của G1/G2 | Trục x số saves, trục y tỷ lệ user tích lũy |
| Thành phần paid/organic khác nhau? | Stacked bars 100% hoặc dot proportions | n=8 và tử số mỗi loại, không chỉ phần trăm |
| Nhóm nào over-index baseline high urgency? | Dot plot theo tỷ lệ + đường baseline | 0/8,3/8,6/8, baseline 9/24 |
| Biến nào khác so với reference? | Heatmap có thước đo chuẩn hóa và chú giải | Đơn vị/loại metric, index scale, minimum n |
| Profile có ổn định qua cohort? | Small multiples theo tuần signup | n mỗi tuần, median/zero share, CI/bands phù hợp |

### 6.2. ECDF diễn giải dễ hơn histogram với count nhỏ

Empirical cumulative distribution function:

\[
\widehat F_g(x)
=\frac{1}{n_g}\sum_{i:G_i=g}\mathbb 1(X_i\le x).
\]

**G1 save:** 6/8 user có save ≤0, 7/8 ≤2, 8/8 ≤6.  
**G2 save:** 1/8 user ≤0, 7/8 ≤1, 8/8 ≤2.

Vì thế chỉ cần nhìn đoạn nhảy ở x=0, ta đã thấy khác biệt **75% so với 12,5% không lưu tin**; trong khi mean của cả hai vẫn là 1.

Không cần chọn số bins tùy tiện như histogram. Nhưng với **count rời rạc**, ECDF có các bước nhảy và nhiều ties; đó là đặc điểm dữ liệu thật, không phải lỗi vẽ.

### 6.3. Nhãn về đơn vị và thời gian

Trong biểu đồ phân phối nên ghi:

- **X:** số lần lưu tin hợp lệ **trên một user** trong 30 ngày kể từ signup.
- **Y:** user count hoặc fraction of users, không phải tổng events bị nhân bởi session.
- **Group:** segment_id chốt ở đầu kỳ, n từng nhóm.
- **Time window:** \([signup,signup+30d)\), đủ thời gian quan sát.
- **Missing:** có bao nhiêu user thiếu event do tracking và cách xử lý.
- **Source/version:** định nghĩa save event và segment_model_version.

Ví dụ caption:

> “Phân phối số lần lưu tin trong 30 ngày kể từ signup; mỗi điểm là **một user**, G1/G2/G3 **n=8/nhóm**; dữ liệu hoàn toàn giả định. G1 và G2 cùng mean=1 nhưng tỷ lệ save=0 là 75% so với 12,5%. Quantile dùng nội suy tuyến tính (pandas/R type 7).”

### 6.4. Không dùng màu/ngôn từ thay cho số

Các nhãn “tiềm năng”, “lười”, “giá trị thấp” dễ mang tính đánh giá chủ quan và gây hiệu ứng định kiến. Trước khi gán persona name, hãy dùng tên trung tính **G1/G2/G3** với **một hồ sơ giải thích có kiểm chứng**. Nếu đặt tên nghiệp vụ, cần công bố:

1. Tên phản ánh **hành vi quan sát**, không gán bản chất người dùng.
2. Người trong cùng nhóm vẫn khác nhau.
3. Có ngưỡng/phiên bản nào khiến người dùng chuyển nhóm theo thời gian.
4. Tên nhóm không biến thành nhãn để hạn chế quyền tiếp cận dịch vụ hoặc ưu đãi một cách không công bằng.

## 7. Từ mô tả khác biệt đến chọn biến nổi bật

### 7.1. Không xếp hạng thẳng các biến khác đơn vị

Nếu xem:

- Search difference G3 vs rest = **+8,375 lượt/user**.
- High urgency difference = **+56,25 điểm phần trăm**.
- Paid-channel index G1 = **1,50 lần baseline**.
- KS distance saves G1/G2 = **0,625**.

thì không thể so **8,375 với 56,25 với 1,50 với 0,625** để quyết định biến “mạnh nhất”. Thang đo và estimand khác nhau. Cần một trong hai cách:

**Cách A — bảng nhiều thước đo:** giữ nguyên đơn vị, thêm n, reference, missing, ý nghĩa kinh doanh và hạn chế.

**Cách B — ranking theo thước đo thống nhất:** ví dụ SMD cho continuous variables hoặc Cramér's V cho categorical (với lưu ý các thước đo này cũng khác nhau), báo rằng đây chỉ là **descriptive separation score**, không phải feature importance của causal mechanism.

Một quy trình tốt thường ưu tiên **tính diễn giải và tính hữu ích** thay vì xếp hạng theo một score bí ẩn.

### 7.2. Standardized mean difference (SMD)

Với hai nhóm độc lập G và R, một cách chuẩn hóa là:

\[
\mathrm{SMD}
=\frac{\bar X_G-\bar X_R}
{\sqrt{(s_G^2+s_R^2)/2}},
\]

với \(s_G,s_R\) là độ lệch chuẩn mẫu. **Đây là chuẩn hóa mô tả**, không phải phép biến đổi cho phép suy nguyên nhân. Nếu mẫu rất nhỏ hoặc cả hai phương sai gần 0, SMD bất ổn/không xác định. Đối với dữ liệu rất lệch hoặc nhiều số 0, nên báo thêm **median, IQR, ECDF, zero share**.

Nếu feature dùng để tạo các cluster, SMD lớn không phải bằng chứng phân khúc có **predictive validity**; nó có thể chỉ là dấu vết của thuật toán. Xếp hạng feature cần xét **train/test separation** và cách thuật toán gán nhãn.

### 7.3. Tỷ lệ nhóm khác toàn cohort do selection/mix

Trong fixture:

| Biến categorical | G1 | G2 | G3 | Toàn cohort |
| --- | ---: | ---: | ---: | ---: |
| **Paid channel** | **5/8** | **3/8** | **2/8** | **10/24** |
| **Mobile signup** | **6/8** | **4/8** | **2/8** | **12/24** |
| **High urgency** | **0/8** | **3/8** | **6/8** | **9/24** |

Với **paid channel**, G1 over-index trong traffic paid (index 1,50), G3 under-index (index 0,60). Với **high urgency**, G3 over-index (index 2,00), G1 có 0 observations. Tuy vậy, với n=8, **không có high urgency ở G1 trong mẫu** không chứng minh xác suất thật sự bằng 0 ở quần thể. Cần quan tâm khoảng bất định và thiết kế lấy mẫu.

### 7.4. Vì sao biến “phân biệt nhóm” không tự là feature nên can thiệp

Nếu high urgency khác nhau, không có nghĩa ta có thể **tăng urgency** để làm user thuộc G3 hay tăng retention. Ý định tìm thuê là tình trạng/ngữ cảnh của người dùng, không phải một nút của sản phẩm nên ép người dùng thay đổi.

Tương tự, nếu paid channel khác nhau, lời giải không phải “đổi nhãn organic thành paid”. Có thể cần:

- Kiểm tra **kỳ vọng và lời hứa quảng cáo** ở kênh paid.
- Kiểm tra **cơ hội thấy nguồn cung phù hợp** theo vùng/thiết bị.
- Thiết kế **onboarding phù hợp với intent do user khai báo**, không suy đoán nhu cầu từ nhãn segment một cách cứng nhắc.
- Thử nghiệm thay đổi UX ở cấp randomization phù hợp; đo outcome và guardrails.

**Nhóm là một cách mô tả và tổ chức hành động**, không phải bằng chứng rằng ta tìm được nguyên nhân của hành vi.

## 8. Tính tin cậy: small n, sự không ổn định và multiple comparisons

### 8.1. Vì sao tỷ lệ 7/8 chưa đủ kết luận?

G3 activation = **7/8 = 87,5%**. Nhưng nếu chỉ một user đổi trạng thái, tỷ lệ thành **6/8 = 75%**, thay đổi **12,5 pp**. Nếu nhóm phát triển lên 8.000 người và tỷ lệ vẫn tương tự, sai số lấy mẫu sẽ khác rất nhiều.

Với một biến nhị phân có các user độc lập Bernoulli và nguồn mẫu phù hợp, có thể dùng **Wilson interval** thay vì chỉ hiển thị điểm ước lượng. Ví dụ:

\[
\widehat p=7/8,\quad n=8,\quad
\mathrm{WilsonCI}_{95\%}
\]

sẽ có độ rộng lớn; các công thức có sẵn trong phần mã sau. **Không suy 95% xác suất tham số nằm trong CI** theo diễn giải frequentist; quy trình có coverage khoảng 95% trong repeated sampling theo các giả định.

Nếu nhiều users thuộc cùng household/account, cần xét **cluster dependence**. Không lấy 8 sessions của một user làm n=8 Bernoulli độc lập.

### 8.2. Bootstrap ở đúng grain

Để minh họa bất định của **chênh lệch tỷ lệ save>0 G2−G1**, resample **user-level records** có hoàn lại *bên trong từng group* khi membership fixed. Điểm:

\[
\widehat p_{G2}-\widehat p_{G1}
=7/8-2/8
=\boxed{62{,}5\text{ pp}}.
\]

Bootstrap percentile CI có thể được tính từ các mẫu user lặp lại (xem code), nhưng:

- N=8/nhóm nên CI xấp xỉ và nhạy mẫu.
- Nếu segmentation **được fit lại** khi thu thêm dữ liệu, bootstrap fixed labels **không phản ánh uncertainty của bước tạo cluster**.
- Nếu membership được tạo từ chính các features dùng để chọn kết quả, bootstrap phân phối conditional không chữa **post-selection bias**.
- Nếu có accounts/hộ chứa nhiều users, cần **cluster bootstrap** ở cấp độc lập thật.

### 8.3. Multiple comparisons và “chọn người thắng”

Một nhóm phân tích có thể có **100 features, 12 segments, 20 outcomes**. Nếu chỉ công bố những chênh lệch có p-value nhỏ nhất, rất dễ gặp **false discoveries**.

Quy trình:

1. Chọn **một số biến phân biệt và outcome chính** từ câu hỏi kinh doanh trước khi xem kết quả.
2. Dán nhãn **exploratory** cho các phát hiện phát sinh sau khi quét nhiều biến.
3. Nếu cần inference confirmatory, công bố **family of tests, correction** (Holm/FDR tùy mục tiêu) và giữ cả effect size/CI.
4. Kiểm chứng ở **holdout cohort/time window** độc lập, không chỉ cùng dữ liệu chọn nhóm.
5. Không dùng các p-values ngây thơ giữa các cluster **được tối ưu hóa trên chính features ấy** để tuyên bố tồn tại cấu trúc mới đã được chứng minh.

### 8.4. Group stability và drift

Một segment profile có ích khi còn nhận diện được ở cohort kế tiếp:

- **Size drift:** 33%→5% của một nhóm có thể do nguồn traffic hoặc cách gán đổi.
- **Feature drift:** median search G2 thay đổi dù size giữ nguyên.
- **Outcome drift:** activation/retention trong G2 giảm nhưng profile baseline vẫn giống nhau.
- **Mapping drift:** model refit khiến nhãn “G1” tuần sau thực ra tương ứng “G3” tuần trước.
- **Instrument drift:** event save đổi schema, mobile SDK mất log, paid channel attribution khác.

Cần ghi **model_version, assignment_cutoff, population, missing rate, schema versions** và dùng cùng baseline khi so. Khi model refit, cluster IDs có thể **bị hoán vị**; so distribution/prototypes, có thể căn chỉnh nhãn qua matching thay vì so trực tiếp ký tự G1.

**Stability không đồng nghĩa causal validity.** Một nhóm được phân nhất quán qua thời gian vẫn có thể vô dụng cho quyết định kinh doanh.

### 8.5. Miêu tả phân khúc không phải dự đoán cá nhân chính xác

Ngay cả khi G3 có 75% retained trong 8 người, điều đó **không có nghĩa một user G3 cụ thể chắc chắn retained**. Profile cung cấp thông tin **ở mức nhóm**, có chồng lắp, không nên dùng để suy đoán cứng nhắc về một cá nhân, đặc biệt ở các quyết định nhạy cảm hoặc mang tính loại trừ.

## 9. Selection bias, missingness và fairness

### 9.1. Cohort không đầy đủ thời gian quan sát

Bộ số minh họa có signup ngày 01/10/2026 và cutoff 01/11/2026, đủ 30 ngày cho mỗi user. Nhưng trong dashboard theo ngày:

- User đăng ký hôm qua chưa thể được xếp 30d save=0 **final**.
- Nếu tính người mới 1 ngày cùng người đã 30 ngày trong một phân phối count, nhóm mới sẽ trông ít tương tác hơn.
- Nếu retention ngày 14–20 chưa đến, không được gán “not retained”.

Chọn **mature cohort** hoặc dùng exposure/time-at-risk và phương pháp event history đúng mục tiêu. Nếu dùng per-active-day rate, cần nêu **denominator ngày có cơ hội**, không thay mặc định cho count/30d vì user có nhiều/ít ngày quan sát.

### 9.2. Missing ≠ 0

Nếu ứng dụng mobile SDK không ghi sự kiện save trong một phiên bản, người dùng có 0 observed saves có thể:

- Không lưu gì thực sự.
- Đã lưu nhưng sự kiện bị mất do tracking.
- Lưu ở một thiết bị khác chưa nối identity.

Không tự fill missing tất cả thành 0 rồi kết luận G1 “thiếu engagement” nếu G1 có tỷ lệ mobile cao hơn nhóm khác. Cần kiểm tra **event coverage theo device/version**, xác minh backend source of truth và làm **sensitivity analysis**.

### 9.3. Khác hành vi có thể chỉ là khác cơ hội

G3 có nhiều searches; điều này có thể do:

- Cần so sánh nhiều listing hơn.
- Nhu cầu gấp khiến họ quay lại thường xuyên.
- Nguồn cung trong khu vực không khớp, họ phải tìm lại nhiều.
- Kết quả search kém dẫn tới thao tác lặp, chưa chắc hài lòng hơn.
- Người dùng đã biết rõ sản phẩm nên thao tác nhanh hơn/khác nhóm.

**Số thao tác cao không luôn là tín hiệu tốt.** Nên xem **task success, qualified match, contact quality, complaint, latency và mức hài lòng**, không chỉ clicks hoặc counts.

### 9.4. Simpson's paradox và trọng số

Nếu trong tuần tiếp theo kênh paid tăng mạnh, profile tổng thể có thể đổi vì **cơ cấu người dùng đầu vào**, dù phân phối **trong từng kênh** không đổi.

Tỷ lệ một tính chất X của nhóm:

\[
P(X\mid G)
=\sum_cP(X\mid G,c)\,P(c\mid G).
\]

Vì G1 có paid=5/8 còn G3 paid=2/8, các phép so tổng có thể chịu **confounding by acquisition channel** nếu kênh liên quan đến outcome. Phân tích theo channel baseline, điều chỉnh theo biến trước treatment khi có lý do, so mix cố định và kiểm tra **positivity/overlap**. Với 24 người, phân tầng G×channel dẫn tới ô n rất nhỏ; kết luận cần thận trọng.

### 9.5. Privacy, tính công bằng và nhóm quá nhỏ

Đối với môi trường sản phẩm thật:

- Không đưa bảng user_id thật, địa chỉ cụ thể hoặc lịch sử hành vi cá nhân vào báo cáo ngoài phạm vi được phép.
- Tránh xây nhóm từ thuộc tính nhạy cảm hoặc proxies khi chưa có cơ sở pháp lý/đạo đức và sự cần thiết.
- Với nhóm nhỏ, áp dụng **minimum cell size**, suppression hoặc aggregation; không xuất nhiều biến chéo dễ tái định danh.
- Kiểm tra liệu segment label có dẫn tới **hạn chế quyền tiếp cận thông tin/cơ hội** không phù hợp.
- Bất kỳ mô hình được dùng cho quyết định nhạy cảm cần governance, giải thích, giám sát và cơ chế phản hồi.

**24 người và n=8/nhóm chỉ có thể công bố trong bài học này vì toàn bộ dữ liệu là giả lập.** Trong thực tế, con số n=8 có thể quá nhỏ để hiển thị ở bảng cắt theo nhiều thuộc tính có khả năng nhận dạng.

## 10. Hợp đồng dữ liệu: tạo profile một hàng/user

Một pipeline đáng tin cần phân biệt các nguồn:

| Bảng nguồn | Grain | Khóa | Vai trò |
| --- | --- | --- | --- |
| **eligible_users** | Một user thuộc cohort | user_id | Denominator và time zero |
| **segment_assignments** | Một user × model version × time | user_id, assigned_at, model_version | Nhãn đã frozen trước profile window |
| **events** | Một event hợp lệ | event_id | Search/save/contact, event_at, dedup |
| **sessions** | Một session | session_id | Meaningful retention, sessionization |
| **user_baseline** | Một user/attr tại signup | user_id và snapshot time | Channel, device, urgency |
| **user_profile** | **Một user × cohort × segment_version** | user_id (trong cohort/version) | Count features + outcomes, mẫu số profile |

### 10.1. Những điều kiện kiểm tra tối thiểu

1. Mỗi **user_id** thuộc eligible cohort chỉ có **một segment_id** ở **phiên bản được chốt**; không có duplicate grain.
2. Assignment timestamp **≤ thời điểm bắt đầu** outcome cần validate.
3. Query logic chỉ nhận **search/save/contact events trong [signup,+30d)**, đúng event definition và dedup event_id.
4. Phân biệt **event_count** với **distinct user count**.
5. Nếu dùng **left join** từ eligible_users sang events, không làm **mất user không có hành vi**.
6. Không JOIN search events với save events trực tiếp theo user_id trước khi tổng hợp (many-to-many multiplication).
7. Đủ **maturity** cho first value 7d, retention ngày 14–20 và count 30d.
8. Missing logging và true zero được phân biệt qua data quality rules, đặc biệt theo device/app_version.
9. Ngày/timestamp UTC và half-open windows được ghi rõ, không cộng nhầm event đúng biên.
10. Đã đối soát **24 user = 8+8+8**, tổng search=154, save=56, contact=25 và các cờ outcome.

### 10.2. JOIN explosion dễ làm profile sai

Giả sử một user có **4 searches và 3 saves**. Nếu JOIN hai event tables chỉ theo user_id trước khi aggregate, bạn có thể có:

\[
4\times3=\boxed{12\text{ hàng}},
\]

dẫn đến count search=12 và count save=12 thay vì 4 và 3.

**Cách đúng:** 

1. Tính số search **một hàng/user**.
2. Tính số save **một hàng/user**.
3. Left join hai bảng đã aggregate vào eligible_users theo user_id, với kiểm tra uniqueness.
4. Chỉ fill 0 nếu nguồn logging được **xác nhận đầy đủ** và “không có event” có nghĩa là user không thực hiện hành vi.

### 10.3. Công thức profile giữ đúng numerator/denominator

Với nhóm g gồm \(n_g\) user có dữ liệu hợp lệ:

\[
\overline X_g=\frac{1}{n_g}\sum_{i:G_i=g}X_i.
\]

Tỷ lệ không thực hiện hành vi:

\[
\boxed{
\mathrm{ZeroShare}_g
=\frac{\sum_{i:G_i=g}\mathbb 1(X_i=0)}{n_g}.
}
\]

Tỷ lệ đạt outcome Y:

\[
\boxed{
\widehat p_{g,Y}
=\frac{\sum_{i:G_i=g}\mathbb 1(Y_i=1)}{n_g}.
}
\]

**Nếu Y bị missing**, phải nêu rõ denominator của outcome là **n quan sát hợp lệ** hay vẫn là **all eligible users với phương pháp missingness riêng**. Không dùng mặc định n ở biến đếm mà bỏ những người chưa đủ theo dõi khỏi outcome denominator một cách âm thầm.

Với soft group membership weights \(w_{ig}\), descriptive weighted mean:

\[
\overline X_g^{(w)}
=\frac{\sum_i w_{ig}X_i}{\sum_iw_{ig}},
\]

nhưng uncertainty và effective sample size không tự bằng \(\sum_iw_{ig}\); phải xác định weights có nguồn gốc từ **sampling design** hay **posterior cluster membership** trước khi chọn phép suy luận.

## 11. Thực hành Python: tạo bảng 24 user có segment cố định

Các đoạn code dùng **Python 3, NumPy, pandas, Matplotlib**; riêng phần KS tính trực tiếp theo ECDF nên **không cần SciPy**. Dữ liệu được khai báo trong code, không lấy từ web hay nội bộ. Chạy các khối **theo thứ tự**, dùng cùng một DataFrame tên **users**. Các giả định về event validity và complete observation đã được cung cấp ở mục 2.

### 11.1. Khởi tạo một hàng/user, không trộn entity grain

~~~python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

GROUPS = ["G1", "G2", "G3"]
SPEC = {
    "G1": {
        "search_30d": [1, 1, 2, 2, 2, 3, 3, 4],
        "save_30d": [0, 0, 0, 0, 0, 0, 2, 6],
        "contact_30d": [0, 0, 0, 0, 0, 0, 0, 1],
        "activated_7d": [0, 0, 0, 0, 1, 0, 0, 0],
        "retained_14_20d": [0, 0, 0, 1, 0, 0, 0, 0],
        "paid_channel": [1, 1, 1, 1, 1, 0, 0, 0],
        "mobile_signup": [1, 1, 1, 1, 1, 1, 0, 0],
        "high_urgency": [0, 0, 0, 0, 0, 0, 0, 0],
    },
    "G2": {
        "search_30d": [3, 4, 4, 5, 5, 6, 6, 7],
        "save_30d": [0, 1, 1, 1, 1, 1, 1, 2],
        "contact_30d": [0, 0, 0, 1, 1, 1, 2, 2],
        "activated_7d": [1, 0, 1, 1, 1, 0, 1, 0],
        "retained_14_20d": [0, 1, 0, 1, 1, 0, 1, 0],
        "paid_channel": [1, 1, 1, 0, 0, 0, 0, 0],
        "mobile_signup": [1, 1, 1, 1, 0, 0, 0, 0],
        "high_urgency": [0, 0, 1, 0, 1, 0, 0, 1],
    },
    "G3": {
        "search_30d": [7, 8, 9, 10, 12, 14, 16, 20],
        "save_30d": [2, 3, 3, 4, 4, 5, 7, 12],
        "contact_30d": [0, 1, 1, 2, 2, 3, 3, 5],
        "activated_7d": [1, 1, 1, 1, 1, 1, 1, 0],
        "retained_14_20d": [1, 1, 1, 0, 1, 1, 0, 1],
        "paid_channel": [1, 1, 0, 0, 0, 0, 0, 0],
        "mobile_signup": [1, 1, 0, 0, 0, 0, 0, 0],
        "high_urgency": [1, 1, 1, 1, 1, 0, 1, 0],
    },
}

rows = []
signup = pd.Timestamp("2026-10-01T00:00:00Z")
cutoff = pd.Timestamp("2026-11-01T00:00:00Z")

for group in GROUPS:
    spec = SPEC[group]
    assert set(spec) == {
        "search_30d", "save_30d", "contact_30d",
        "activated_7d", "retained_14_20d",
        "paid_channel", "mobile_signup", "high_urgency",
    }
    assert all(len(values) == 8 for values in spec.values())

    for i in range(8):
        row = {
            "user_id": f"{group}-{i+1:02d}",
            "segment": group,
            "signup_at": signup,
            "assigned_at": signup,  # Segment frozen at baseline.
            "segment_version": "DEMO-SEG-v1",
        }
        row.update({
            key: int(values[i])
            for key, values in spec.items()
        })
        rows.append(row)

users = pd.DataFrame(rows)
COUNT_COLS = ["search_30d", "save_30d", "contact_30d"]
BINARY_COLS = [
    "activated_7d", "retained_14_20d",
    "paid_channel", "mobile_signup", "high_urgency",
]

assert len(users) == 24
assert users["user_id"].is_unique
assert users["segment"].value_counts().to_dict() == {
    "G1": 8, "G2": 8, "G3": 8
}
assert users[COUNT_COLS].ge(0).all().all()
assert (users[COUNT_COLS] % 1 == 0).all().all()
assert users[BINARY_COLS].isin([0, 1]).all().all()
assert not users[COUNT_COLS + BINARY_COLS].isna().any().any()
assert (users["assigned_at"] <= users["signup_at"]).all()
assert (users["signup_at"] +
        pd.Timedelta(days=30) <= cutoff).all()
print(users.head(8).to_string(index=False))
~~~

**Vì sao dùng user grain:** Mọi count được tính **một hàng/user**, không tạo 154 dòng search để rồi lấy chúng làm 154 người. Trong production, phải aggregate raw events có event_id hợp lệ theo user và cửa sổ trước bước này.

### 11.2. Kiểm tra tổng và tỷ lệ

~~~python
expected_totals = {
    "search_30d": 154,
    "save_30d": 56,
    "contact_30d": 25,
    "activated_7d": 13,
    "retained_14_20d": 11,
    "paid_channel": 10,
    "mobile_signup": 12,
    "high_urgency": 9,
}

for col, expected in expected_totals.items():
    observed = int(users[col].sum())
    assert observed == expected, (col, observed, expected)

assert np.isclose(users["save_30d"].mean(), 56 / 24)
assert np.isclose(users["activated_7d"].mean(), 13 / 24)
assert np.isclose(users["retained_14_20d"].mean(), 11 / 24)
assert int(users["save_30d"].eq(0).sum()) == 7
~~~

Một lỗi phổ biến là **count của các event** được lấy trên 24 user, nhưng tỷ lệ activation/retention lại chia cho 154 lượt search; như vậy **tử số/mẫu số sai đơn vị**. Trong code này các tỷ lệ nhị phân đều có denominator đúng là **số user**.

## 12. Thực hành Python: profile bằng mean, quantile và zero share

### 12.1. Summary table theo nhóm

~~~python
def positive_share(values):
    return float((values > 0).mean())

def zero_share(values):
    return float((values == 0).mean())

profile = (
    users.groupby("segment", sort=True)
    .agg(
        n=("user_id", "nunique"),
        search_total=("search_30d", "sum"),
        search_mean=("search_30d", "mean"),
        search_median=("search_30d", "median"),
        save_total=("save_30d", "sum"),
        save_mean=("save_30d", "mean"),
        save_median=("save_30d", "median"),
        save_q25=("save_30d", lambda s: s.quantile(0.25)),
        save_q75=("save_30d", lambda s: s.quantile(0.75)),
        save_p90=("save_30d", lambda s: s.quantile(0.90)),
        save_zero_share=("save_30d", zero_share),
        save_positive_share=("save_30d", positive_share),
        contact_total=("contact_30d", "sum"),
        contact_mean=("contact_30d", "mean"),
        contact_positive_share=(
            "contact_30d", positive_share
        ),
        activation_rate=("activated_7d", "mean"),
        retention_rate=("retained_14_20d", "mean"),
        paid_share=("paid_channel", "mean"),
        mobile_share=("mobile_signup", "mean"),
        urgency_share=("high_urgency", "mean"),
    )
)
profile["user_share"] = profile["n"] / len(users)
print(profile.T.round(4).to_string())

assert profile["n"].to_dict() == {
    "G1": 8, "G2": 8, "G3": 8
}
assert profile["search_total"].tolist() == [18, 40, 96]
assert profile["save_total"].tolist() == [8, 8, 40]
assert profile["contact_total"].tolist() == [1, 7, 17]
assert np.allclose(
    profile["search_mean"], [2.25, 5.0, 12.0]
)
assert np.allclose(
    profile["save_mean"], [1.0, 1.0, 5.0]
)
assert np.allclose(
    profile["save_median"], [0.0, 1.0, 4.0]
)
assert np.allclose(
    profile["save_q75"], [0.5, 1.0, 5.5]
)
assert np.allclose(
    profile["save_p90"], [3.2, 1.3, 8.5]
)
~~~

**Quan trọng:** Pandas quantile mặc định dùng **linear interpolation**, tương ứng R quantile **type=7** trong phần sau. Cần xác định trước phương pháp này nếu đưa P75/P90 vào report qua nhiều ngôn ngữ hoặc công cụ BI.

### 12.2. Zero share, contact và outcomes

~~~python
assert np.allclose(
    profile["save_zero_share"], [0.75, 0.125, 0.0]
)
assert np.allclose(
    profile["save_positive_share"], [0.25, 0.875, 1.0]
)
assert np.allclose(
    profile["contact_positive_share"],
    [0.125, 0.625, 0.875]
)
assert np.allclose(
    profile["activation_rate"], [0.125, 0.625, 0.875]
)
assert np.allclose(
    profile["retention_rate"], [0.125, 0.50, 0.75]
)
assert np.allclose(
    profile["paid_share"], [0.625, 0.375, 0.25]
)
assert np.allclose(
    profile["mobile_share"], [0.75, 0.50, 0.25]
)
assert np.allclose(
    profile["urgency_share"], [0.0, 0.375, 0.75]
)
~~~

Ở mỗi nhóm chỉ có **8 người**, nên profile dùng để **đọc cấu trúc**, không phải phân loại người dùng ngoài mẫu với độ chắc chắn được kiểm chứng. Đặc biệt, **G3 retention 75%** chỉ dựa trên sáu người, và mọi so sánh retention giữa segment là **association**, không phải tác động nhân quả của segment.

### 12.3. Bổ sung cường độ trong những người có hành vi

~~~python
positive_save = (
    users.loc[users["save_30d"].gt(0)]
    .groupby("segment")["save_30d"]
    .agg(["size", "mean", "median"])
    .reindex(GROUPS)
)
positive_save.columns = [
    "users_with_save", "mean_given_save", "median_given_save"
]
print(positive_save.round(4))

assert positive_save["users_with_save"].tolist() == [
    2, 7, 8
]
assert np.allclose(
    positive_save["mean_given_save"],
    [4.0, 8/7, 5.0]
)
~~~

Hai tham số:

\[
\mathrm{E}[X]
=P(X>0)\,\mathrm{E}[X\mid X>0]
\]

trong dữ liệu đếm không âm với X=0 ở nhóm không tham gia hành vi. G1: **0,25×4=1**. G2: **0,875×(8/7)=1**. Đây là minh họa rằng **một mean chung có thể đến từ hai cơ chế tham gia khác nhau**.

## 13. Thực hành Python: biến phân biệt và độ chồng lắp

### 13.1. Categorical composition và index

~~~python
binary_features = [
    "paid_channel", "mobile_signup", "high_urgency"
]
baseline_shares = users[binary_features].mean()
segment_shares = users.groupby("segment")[
    binary_features
].mean()

index_vs_baseline = segment_shares.div(
    baseline_shares.replace(0, np.nan),
    axis=1
)
print("Baseline share:\n", baseline_shares)
print("Segment share:\n", segment_shares)
print("Composition index:\n", index_vs_baseline.round(3))

assert np.isclose(baseline_shares["paid_channel"], 10/24)
assert np.isclose(baseline_shares["high_urgency"], 9/24)
assert np.isclose(
    index_vs_baseline.loc["G1", "paid_channel"], 1.5
)
assert np.isclose(
    index_vs_baseline.loc["G3", "paid_channel"], 0.6
)
assert np.isclose(
    index_vs_baseline.loc["G3", "high_urgency"], 2.0
)
~~~

**Diễn giải:** Index=2 của urgency G3 là **tỷ lệ đặc tính cao gấp đôi baseline**, không phải **hiệu quả tăng gấp đôi** của một hoạt động marketing. Baseline được lấy từ **toàn bộ 24 user trong ví dụ**; nếu sample phân tầng hoặc weighted, cần dùng cách tính tỷ trọng đúng thiết kế.

### 13.2. G3 so với phần còn lại

~~~python
is_g3 = users["segment"].eq("G3")
g3 = users.loc[is_g3]
rest = users.loc[~is_g3]

urgency_diff = (
    g3["high_urgency"].mean() -
    rest["high_urgency"].mean()
)
search_mean_diff = (
    g3["search_30d"].mean() -
    rest["search_30d"].mean()
)

assert len(g3) == 8
assert len(rest) == 16
assert np.isclose(urgency_diff, 0.5625)
assert np.isclose(search_mean_diff, 8.375)

print({
    "G3-vs-rest urgency difference, pp": urgency_diff*100,
    "G3-vs-rest search mean difference": search_mean_diff,
})
~~~

**Reference ở đây là rest G1+G2**, không phải toàn cohort. Không trộn urgency difference 56,25 pp với index G3=2,0 rồi nói cả hai là “mức tác động”.

### 13.3. Khoảng cách ECDF: G1 và G2 saves

~~~python
save_g1 = users.loc[
    users["segment"].eq("G1"), "save_30d"
].to_numpy()
save_g2 = users.loc[
    users["segment"].eq("G2"), "save_30d"
].to_numpy()

support = np.unique(np.concatenate([save_g1, save_g2]))
cdf_g1 = np.array([
    (save_g1 <= x).mean() for x in support
])
cdf_g2 = np.array([
    (save_g2 <= x).mean() for x in support
])
ks_distance = float(np.max(np.abs(cdf_g1 - cdf_g2)))

assert len(save_g1) == len(save_g2) == 8
assert np.isclose((save_g1 == 0).mean(), 0.75)
assert np.isclose((save_g2 == 0).mean(), 0.125)
assert np.isclose(ks_distance, 0.625)

print(pd.DataFrame({
    "saves_threshold": support,
    "ECDF_G1": cdf_g1,
    "ECDF_G2": cdf_g2,
    "absolute_difference": np.abs(cdf_g1 - cdf_g2),
}))
print("Descriptive KS distance:", ks_distance)
~~~

**Đây là thống kê KS mô tả trên dữ liệu discrete/tied**, không tạo p-value và không khẳng định mô hình hai mẫu độc lập liên tục. Nó cho thấy **hình dạng phân phối khác nhau** dù hai mean bằng nhau.

### 13.4. SMD cho search mean G3 vs rest

~~~python
def smd_continuous(a, b):
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    if len(a) < 2 or len(b) < 2:
        return np.nan
    pooled_sd = np.sqrt(
        (np.var(a, ddof=1) + np.var(b, ddof=1)) / 2
    )
    if pooled_sd == 0:
        return np.nan
    return (a.mean() - b.mean()) / pooled_sd

smd_search_g3_rest = smd_continuous(
    g3["search_30d"],
    rest["search_30d"]
)
print("SMD, G3 vs rest for search:", smd_search_g3_rest)

assert smd_search_g3_rest > 0
assert np.isfinite(smd_search_g3_rest)
~~~

SMD giúp trình bày chênh lệch search với thang đo chuẩn hóa, nhưng không xem SMD lớn là **“độ quan trọng nhân quả”**. Với n nhỏ và outlier search=20, cần báo **median, IQR và sensitivity analysis** bên cạnh.

## 14. Thực hành Python: trực quan hóa phân phối và thành phần

### 14.1. Boxplot kèm từng user

~~~python
save_arrays = [
    users.loc[users["segment"].eq(g), "save_30d"].to_numpy()
    for g in GROUPS
]
rng_jitter = np.random.default_rng(2026)

fig, ax = plt.subplots(figsize=(9, 4.5))
ax.boxplot(save_arrays, labels=GROUPS, showmeans=True)

for group_index, values in enumerate(save_arrays, start=1):
    jitter_x = rng_jitter.normal(
        loc=group_index, scale=0.04, size=len(values)
    )
    ax.scatter(
        jitter_x, values, s=34, alpha=0.8,
        label=f"{GROUPS[group_index-1]}: n={len(values)}"
    )

ax.set_ylim(-0.7, 13)
ax.set_xlabel("Segment frozen tại signup")
ax.set_ylabel("Saves / user trong 30 ngày")
ax.set_title(
    "G1 và G2 cùng mean=1 nhưng phân phối khác nhau"
)
ax.legend()
ax.grid(axis="y", alpha=0.25)
fig.tight_layout()
plt.show()
~~~

**Vì sao thêm điểm:** G1 có sáu điểm đúng 0, G2 có sáu điểm đúng 1, còn G3 có một điểm 12. Nếu chỉ có boxplot, n nhỏ và outlier có thể bị diễn giải quá mức. **Jitter chỉ thay vị trí ngang để nhìn điểm**, không thay giá trị số saves.

### 14.2. ECDF của G1 và G2

~~~python
all_x = np.arange(
    0, int(max(save_g1.max(), save_g2.max())) + 1
)
fig, ax = plt.subplots(figsize=(9, 4))

for group_name, values in [("G1", save_g1), ("G2", save_g2)]:
    ecdf_y = np.array([
        np.mean(values <= x) for x in all_x
    ])
    ax.step(
        all_x, ecdf_y, where="post",
        label=f"{group_name} (n={len(values)})"
    )
    ax.scatter(all_x, ecdf_y, s=20)

ax.set_xlim(-0.5, 6.5)
ax.set_ylim(0, 1.05)
ax.set_xlabel("Tối đa số lần save / user trong 30 ngày")
ax.set_ylabel("Tỷ lệ user có save ≤ x")
ax.set_title("ECDF saves — G1 vs G2, khoảng cách KS=0,625")
ax.legend()
ax.grid(alpha=0.25)
fig.tight_layout()
plt.show()
~~~

**Cách đọc:** Ở ngưỡng **x=0**, G1 có **75%** user lưu 0 lần, G2 chỉ **12,5%**. Khoảng cách theo trục y bằng **62,5 pp**. Đường ECDF không phát biểu điều gì về **động cơ cá nhân** hoặc tính nhân quả.

### 14.3. Biến categorical với mẫu số user đúng

~~~python
category_counts = users.groupby("segment")[
    ["paid_channel", "mobile_signup", "high_urgency"]
].sum()
category_counts["n"] = users.groupby("segment").size()

fig, ax = plt.subplots(figsize=(9, 4))
group_positions = np.arange(len(GROUPS))
width = 0.24
for offset, feature in [
    (-width, "paid_channel"),
    (0, "mobile_signup"),
    (width, "high_urgency"),
]:
    shares = [
        100 * category_counts.loc[g, feature] /
        category_counts.loc[g, "n"]
        for g in GROUPS
    ]
    ax.bar(
        group_positions + offset, shares,
        width=width, label=feature
    )

ax.set_xticks(group_positions)
ax.set_xticklabels([f"{g} (n=8)" for g in GROUPS])
ax.set_ylim(0, 105)
ax.set_ylabel("User share, %")
ax.set_title(
    "Tỷ trọng thuộc tính baseline theo phân khúc"
)
ax.legend()
fig.tight_layout()
plt.show()
~~~

**Không dùng các cột làm thành phần 100% của cùng một biến**: paid channel, mobile và urgency là **ba đặc tính khác nhau có thể cùng xảy ra ở một user**, nên tổng của ba cột trong một nhóm **không cần bằng 100%**. Nếu vẽ stacked bars 100%, phải stack **các mức loại trừ nhau của cùng một categorical feature** (ví dụ mobile/web), không stack ba biến binary độc lập.

### 14.4. Heatmap: cần chú giải một hệ thang chuẩn hóa

~~~python
features = ["paid_channel", "mobile_signup", "high_urgency"]
index_heatmap = index_vs_baseline[features].reindex(GROUPS)

fig, ax = plt.subplots(figsize=(8, 3.5))
image = ax.imshow(
    index_heatmap.to_numpy(),
    aspect="auto", vmin=0, vmax=2.5
)
ax.set_xticks(np.arange(len(features)))
ax.set_xticklabels(features, rotation=20, ha="right")
ax.set_yticks(np.arange(len(GROUPS)))
ax.set_yticklabels([f"{g} (n=8)" for g in GROUPS])
ax.set_title("Composition index vs toàn cohort (1,0 = baseline)")

for row in range(len(GROUPS)):
    for col in range(len(features)):
        val = index_heatmap.iloc[row, col]
        label = "N/A" if np.isnan(val) else f"{val:.2f}x"
        ax.text(col, row, label, ha="center", va="center")

fig.colorbar(image, ax=ax, label="Tỷ lệ nhóm / tỷ lệ toàn cohort")
fig.tight_layout()
plt.show()
~~~

Chú giải đúng: **index=1** bằng baseline, **>1** là over-index, **<1** under-index. Với đặc tính có baseline 0, index **N/A**; không thay bằng 0 rồi tô màu như không có thuộc tính. Đừng phối index này với **search_mean/median/raw count** trên cùng color scale khi chưa chuẩn hóa thang có ý nghĩa.

## 15. Thực hành Python: uncertainty và kiểm tra độ bền

### 15.1. Wilson 95% interval cho tỷ lệ nhóm

~~~python
from statistics import NormalDist
from math import sqrt

Z95 = NormalDist().inv_cdf(0.975)

def wilson_interval(x, n, z=Z95):
    """Wilson score interval cho tỷ lệ với n Bernoulli độc lập."""
    if n <= 0 or x < 0 or x > n:
        raise ValueError("Cần 0 <= x <= n và n > 0")
    p = x / n
    den = 1 + z**2 / n
    center = (p + z**2 / (2*n)) / den
    half = (
        z * sqrt(p*(1-p)/n + z**2/(4*n*n))
    ) / den
    return center-half, center+half

wilson_rows = []
for g in GROUPS:
    x = int(users.loc[
        users["segment"].eq(g), "activated_7d"
    ].sum())
    n = int(users["segment"].eq(g).sum())
    low, high = wilson_interval(x, n)
    wilson_rows.append({
        "segment": g,
        "activated_users": x,
        "n": n,
        "rate": x/n,
        "wilson_low": low,
        "wilson_high": high,
    })

uncertainty = pd.DataFrame(wilson_rows)
print(uncertainty.round(4).to_string(index=False))
assert uncertainty["activated_users"].tolist() == [1, 5, 7]
assert uncertainty["n"].tolist() == [8, 8, 8]
assert (uncertainty["wilson_low"] <= uncertainty["rate"]).all()
assert (uncertainty["rate"] <= uncertainty["wilson_high"]).all()
assert uncertainty["wilson_low"].ge(0).all()
assert uncertainty["wilson_high"].le(1).all()
~~~

**Giới hạn:** Wilson giả định các user Bernoulli độc lập trong một cơ chế sampling thích hợp. Nó không xử lý selection bias, tracking loss, model assignment uncertainty hoặc hiệu ứng của việc **chọn các nhóm/biến sau khi nhìn outcome**. Đây không phải CI cho causal effect của nhóm.

### 15.2. Bootstrap user-level cho chênh lệch zero share

~~~python
rng = np.random.default_rng(2026)
n_boot = 5000

def positive_share_array(arr):
    return float(np.mean(np.asarray(arr) > 0))

observed_diff = (
    positive_share_array(save_g2) -
    positive_share_array(save_g1)
)
boot_diff = np.empty(n_boot)

for i in range(n_boot):
    draw_g1 = rng.choice(save_g1, size=len(save_g1),
                         replace=True)
    draw_g2 = rng.choice(save_g2, size=len(save_g2),
                         replace=True)
    boot_diff[i] = (
        positive_share_array(draw_g2) -
        positive_share_array(draw_g1)
    )

ci = np.quantile(boot_diff, [0.025, 0.975])
print({
    "observed_G2_minus_G1_positive_save_pp":
        observed_diff * 100,
    "bootstrap_percentile_low_pp": ci[0] * 100,
    "bootstrap_percentile_high_pp": ci[1] * 100,
})

assert np.isclose(observed_diff, 0.625)
assert len(boot_diff) == n_boot
assert ci[0] <= ci[1]
~~~

**Không ghi trước một khoảng CI cố định cho bootstrap nếu chưa chạy mã**; kết quả phụ thuộc seed, bootstrap count và sample. Đây là minh họa **độ bất định conditional trên nhãn nhóm đã chốt**. Khi refit model phân khúc, cần xem liệu có phải bootstrap **toàn quy trình fit+assign+profile** hay không.

### 15.3. Sensitivity với người save rất nhiều

~~~python
g1_saves = users.loc[
    users["segment"].eq("G1"), "save_30d"
].to_numpy()

mean_all = float(np.mean(g1_saves))
median_all = float(np.median(g1_saves))
mean_without_max = float(
    np.mean(np.delete(g1_saves, np.argmax(g1_saves)))
)

assert np.isclose(mean_all, 1.0)
assert np.isclose(median_all, 0.0)
assert np.isclose(mean_without_max, 2/7)

print({
    "G1_mean_all": mean_all,
    "G1_median_all": median_all,
    "G1_mean_excluding_max_for_sensitivity": mean_without_max,
})
~~~

G1 mean giảm từ **1 xuống 2/7≈0,286** nếu bỏ người có 6 saves; median vẫn bằng **0**. Không được xóa người ấy khỏi bộ dữ liệu chính chỉ vì điểm quá cao. Hãy điều tra log, kiểm tra duplicate, xác định **trước** tiêu chí xử lý và báo sensitivity minh bạch.

### 15.4. Kiểm tra lỗi JOIN nở dòng trên ví dụ riêng

~~~python
# TÌNH HUỐNG RIÊNG, không cộng vào fixture 24 users.
searches = pd.DataFrame({
    "user_id": ["EX"] * 4,
    "search_event_id": ["s1", "s2", "s3", "s4"],
})
saves = pd.DataFrame({
    "user_id": ["EX"] * 3,
    "save_event_id": ["v1", "v2", "v3"],
})

bad_join = searches.merge(saves, on="user_id")
assert len(bad_join) == 12  # 4 searches x 3 saves.

search_counts = searches.groupby("user_id").size().rename(
    "search_count"
)
save_counts = saves.groupby("user_id").size().rename(
    "save_count"
)
correct = pd.concat([search_counts, save_counts], axis=1)

assert correct.loc["EX", "search_count"] == 4
assert correct.loc["EX", "save_count"] == 3
assert len(correct) == 1
~~~

**Cách làm đúng:** aggregate về grain **một user** trước khi join. Nếu chỉ gọi COUNT(*) sau bad_join, bạn nhận **12 dòng giả** cho cả số search và số save. Điều này có thể làm **mọi biến phân biệt nhóm** bị méo, nhất là nhóm có người dùng hoạt động nhiều.

## 16. Thực hành Python: báo cáo profile dùng cho quyết định

### 16.1. Tạo bảng ngắn, không chọn biến “đẹp” hậu nghiệm

~~~python
profile_card = (
    profile[[
        "n", "user_share",
        "search_median",
        "save_mean", "save_median", "save_zero_share",
        "contact_positive_share",
        "activation_rate", "retention_rate",
        "paid_share", "urgency_share",
    ]]
    .copy()
)

profile_card = profile_card.rename(columns={
    "n": "eligible_users",
    "user_share": "share_of_cohort",
    "search_median": "median_search_30d",
    "save_zero_share": "no_save_share",
    "contact_positive_share": "any_contact_share",
})
print(profile_card.round(4).to_string())

assert profile_card["eligible_users"].sum() == 24
assert np.isclose(profile_card["share_of_cohort"].sum(), 1.0)
~~~

Đây là **profile mô tả**, không phải score xếp hạng người dùng. Người phụ trách sản phẩm cần thêm định nghĩa giá trị đích, business constraints, chất lượng nguồn cung, khả năng can thiệp và nghiên cứu định tính trước khi chuyển thành chính sách.

### 16.2. Chuẩn bị một bảng phân biệt tính chất và outcome

~~~python
comparison = pd.DataFrame([
    {
        "metric": "G1 vs baseline: paid channel index",
        "value": index_vs_baseline.loc["G1", "paid_channel"],
        "unit": "x",
        "kind": "baseline composition",
    },
    {
        "metric": "G3 vs rest: urgency share difference",
        "value": 100 * urgency_diff,
        "unit": "pp",
        "kind": "baseline composition",
    },
    {
        "metric": "G3 vs rest: search mean difference",
        "value": search_mean_diff,
        "unit": "searches/user/30d",
        "kind": "behavioral descriptor",
    },
    {
        "metric": "G1 vs G2: save ECDF KS",
        "value": ks_distance,
        "unit": "ECDF maximum gap, 0-1",
        "kind": "distributional descriptor",
    },
    {
        "metric": "G3: 14-20d retained share",
        "value": profile.loc["G3", "retention_rate"],
        "unit": "share of G3 users",
        "kind": "downstream validation candidate",
    },
])

print(comparison.to_string(index=False))
assert len(comparison) == 5
~~~

**Không tạo một cột “impact” chứa cả x, pp, counts, KS và retention share** rồi sort giảm dần. Bảng cần **unit, reference, timing và mục đích** để người đọc không nhầm association với causal effect.

## 17. Thực hành R: dựng đúng cùng bộ dữ liệu

Các đoạn R sử dụng **base R**; chạy theo thứ tự và **không cần file bên ngoài**. Danh sách record và phương pháp quantile **type=7** được đối soát với Python. Không dùng tập dữ liệu mới để thay con số ví dụ.

### 17.1. Một hàng/user, nhãn segment frozen

~~~r
GROUP_SPEC <- list(
  G1 = list(
    search_30d = c(1, 1, 2, 2, 2, 3, 3, 4),
    save_30d = c(0, 0, 0, 0, 0, 0, 2, 6),
    contact_30d = c(0, 0, 0, 0, 0, 0, 0, 1),
    activated_7d = c(0, 0, 0, 0, 1, 0, 0, 0),
    retained_14_20d = c(0, 0, 0, 1, 0, 0, 0, 0),
    paid_channel = c(1, 1, 1, 1, 1, 0, 0, 0),
    mobile_signup = c(1, 1, 1, 1, 1, 1, 0, 0),
    high_urgency = c(0, 0, 0, 0, 0, 0, 0, 0)
  ),
  G2 = list(
    search_30d = c(3, 4, 4, 5, 5, 6, 6, 7),
    save_30d = c(0, 1, 1, 1, 1, 1, 1, 2),
    contact_30d = c(0, 0, 0, 1, 1, 1, 2, 2),
    activated_7d = c(1, 0, 1, 1, 1, 0, 1, 0),
    retained_14_20d = c(0, 1, 0, 1, 1, 0, 1, 0),
    paid_channel = c(1, 1, 1, 0, 0, 0, 0, 0),
    mobile_signup = c(1, 1, 1, 1, 0, 0, 0, 0),
    high_urgency = c(0, 0, 1, 0, 1, 0, 0, 1)
  ),
  G3 = list(
    search_30d = c(7, 8, 9, 10, 12, 14, 16, 20),
    save_30d = c(2, 3, 3, 4, 4, 5, 7, 12),
    contact_30d = c(0, 1, 1, 2, 2, 3, 3, 5),
    activated_7d = c(1, 1, 1, 1, 1, 1, 1, 0),
    retained_14_20d = c(1, 1, 1, 0, 1, 1, 0, 1),
    paid_channel = c(1, 1, 0, 0, 0, 0, 0, 0),
    mobile_signup = c(1, 1, 0, 0, 0, 0, 0, 0),
    high_urgency = c(1, 1, 1, 1, 1, 0, 1, 0)
  )
)

make_group <- function(g) {
  spec <- GROUP_SPEC[[g]]
  stopifnot(all(vapply(spec, length, integer(1)) == 8L))

  data.frame(
    user_id = paste0(g, "-", sprintf("%02d", 1:8)),
    segment = rep(g, 8),
    signup_at = as.Date("2026-10-01"),
    assigned_at = as.Date("2026-10-01"),
    segment_version = "DEMO-SEG-v1",
    search_30d = spec$search_30d,
    save_30d = spec$save_30d,
    contact_30d = spec$contact_30d,
    activated_7d = spec$activated_7d,
    retained_14_20d = spec$retained_14_20d,
    paid_channel = spec$paid_channel,
    mobile_signup = spec$mobile_signup,
    high_urgency = spec$high_urgency,
    stringsAsFactors = FALSE
  )
}

users <- do.call(rbind, lapply(names(GROUP_SPEC), make_group))
rownames(users) <- NULL
COUNT_COLS <- c(
  "search_30d", "save_30d", "contact_30d"
)
BINARY_COLS <- c(
  "activated_7d", "retained_14_20d",
  "paid_channel", "mobile_signup", "high_urgency"
)

stopifnot(
  nrow(users) == 24L,
  !anyDuplicated(users$user_id),
  identical(
    as.integer(table(users$segment)), c(8L, 8L, 8L)
  ),
  all(as.matrix(users[, COUNT_COLS]) >= 0),
  all(unlist(users[, BINARY_COLS]) %in% c(0, 1)),
  !anyNA(users[, c(COUNT_COLS, BINARY_COLS)]),
  all(users$assigned_at <= users$signup_at),
  all(users$signup_at + 30 <= as.Date("2026-11-01"))
)
print(head(users, 8))
~~~

**Đúng grain:** 24 dòng tức 24 user, **không phải 24 event hoặc 24 sessions**. Mỗi event count là số hành động đã tổng hợp theo user trong cửa sổ 30 ngày giả định.

### 17.2. Các tổng kiểm thử

~~~r
EXPECTED_TOTALS <- c(
  search_30d = 154,
  save_30d = 56,
  contact_30d = 25,
  activated_7d = 13,
  retained_14_20d = 11,
  paid_channel = 10,
  mobile_signup = 12,
  high_urgency = 9
)

for (col in names(EXPECTED_TOTALS)) {
  stopifnot(sum(users[[col]]) == EXPECTED_TOTALS[[col]])
}
stopifnot(
  abs(mean(users$save_30d) - 56/24) < 1e-12,
  abs(mean(users$activated_7d) - 13/24) < 1e-12,
  sum(users$save_30d == 0) == 7
)
~~~

## 18. Thực hành R: profile với quantile, zero share và categorical mix

### 18.1. Bảng profile bằng split/lapply

~~~r
by_group <- split(users, users$segment)

make_profile <- function(dat) {
  data.frame(
    segment = dat$segment[[1]],
    n = nrow(dat),
    search_total = sum(dat$search_30d),
    search_mean = mean(dat$search_30d),
    search_median = median(dat$search_30d),
    save_total = sum(dat$save_30d),
    save_mean = mean(dat$save_30d),
    save_median = median(dat$save_30d),
    save_q25 = as.numeric(quantile(
      dat$save_30d, 0.25, type = 7
    )),
    save_q75 = as.numeric(quantile(
      dat$save_30d, 0.75, type = 7
    )),
    save_p90 = as.numeric(quantile(
      dat$save_30d, 0.90, type = 7
    )),
    save_zero_share = mean(dat$save_30d == 0),
    save_positive_share = mean(dat$save_30d > 0),
    contact_total = sum(dat$contact_30d),
    contact_mean = mean(dat$contact_30d),
    contact_positive_share = mean(dat$contact_30d > 0),
    activation_rate = mean(dat$activated_7d),
    retention_rate = mean(dat$retained_14_20d),
    paid_share = mean(dat$paid_channel),
    mobile_share = mean(dat$mobile_signup),
    urgency_share = mean(dat$high_urgency),
    stringsAsFactors = FALSE
  )
}

profile <- do.call(rbind, lapply(by_group, make_profile))
rownames(profile) <- NULL
profile$user_share <- profile$n / nrow(users)
print(profile)

stopifnot(
  identical(profile$segment, c("G1", "G2", "G3")),
  identical(as.integer(profile$n), c(8L, 8L, 8L)),
  identical(
    as.integer(profile$search_total), c(18L, 40L, 96L)
  ),
  identical(
    as.integer(profile$save_total), c(8L, 8L, 40L)
  ),
  abs(profile$save_mean[1] - 1) < 1e-12,
  abs(profile$save_mean[2] - 1) < 1e-12,
  abs(profile$save_mean[3] - 5) < 1e-12,
  all(abs(profile$save_median - c(0, 1, 4)) < 1e-12),
  all(abs(profile$save_q75 - c(.5, 1, 5.5)) < 1e-12),
  all(abs(profile$save_p90 - c(3.2, 1.3, 8.5)) < 1e-12)
)
~~~

### 18.2. Chênh lệch mean và tỷ lệ nhị phân

~~~r
stopifnot(
  all(abs(profile$save_zero_share -
          c(.75, .125, 0)) < 1e-12),
  all(abs(profile$contact_positive_share -
          c(.125, .625, .875)) < 1e-12),
  all(abs(profile$activation_rate -
          c(.125, .625, .875)) < 1e-12),
  all(abs(profile$retention_rate -
          c(.125, .50, .75)) < 1e-12),
  all(abs(profile$paid_share -
          c(.625, .375, .25)) < 1e-12),
  all(abs(profile$mobile_share -
          c(.75, .50, .25)) < 1e-12),
  all(abs(profile$urgency_share -
          c(0, .375, .75)) < 1e-12)
)

g1 <- by_group[["G1"]]
g2 <- by_group[["G2"]]
g3 <- by_group[["G3"]]

rest <- users[users$segment != "G3", ]
urgency_difference_pp <- 100 * (
  mean(g3$high_urgency) - mean(rest$high_urgency)
)
search_mean_difference <- (
  mean(g3$search_30d) - mean(rest$search_30d)
)
paid_index_g1 <- (
  mean(g1$paid_channel) / mean(users$paid_channel)
)
urgency_index_g3 <- (
  mean(g3$high_urgency) / mean(users$high_urgency)
)

stopifnot(
  abs(urgency_difference_pp - 56.25) < 1e-12,
  abs(search_mean_difference - 8.375) < 1e-12,
  abs(paid_index_g1 - 1.5) < 1e-12,
  abs(urgency_index_g3 - 2.0) < 1e-12
)

print(c(
  urgency_diff_G3_vs_rest_pp = urgency_difference_pp,
  search_mean_diff_G3_vs_rest = search_mean_difference,
  paid_index_G1 = paid_index_g1,
  urgency_index_G3 = urgency_index_g3
))
~~~

**Các tham số có ý nghĩa khác nhau:** **56,25 pp** là chênh tỷ lệ urgency (G3 vs rest), **8,375** có đơn vị searches/user, còn **1,5× và 2,0×** là composition index so toàn cohort. Không lấy chúng cộng hoặc sort chung thành “điểm quan trọng” không định nghĩa.

## 19. Thực hành R: ECDF, Wilson, bootstrap và đồ thị

### 19.1. ECDF và KS distance mô tả

~~~r
x_grid <- sort(unique(c(g1$save_30d, g2$save_30d)))
F1 <- ecdf(g1$save_30d)
F2 <- ecdf(g2$save_30d)
ks_descriptive <- max(abs(F1(x_grid) - F2(x_grid)))
print(data.frame(
  threshold = x_grid,
  G1_ecdf = F1(x_grid),
  G2_ecdf = F2(x_grid)
))

stopifnot(
  abs(F1(0) - .75) < 1e-12,
  abs(F2(0) - .125) < 1e-12,
  abs(ks_descriptive - .625) < 1e-12
)

plot(
  F1,
  main = "ECDF số saves/user — G1 và G2",
  xlab = "Số saves trong 30 ngày",
  ylab = "Tỷ lệ tích lũy",
  xlim = c(0, 6),
  do.points = TRUE,
  verticals = TRUE
)
lines(F2, lty = 2, do.points = TRUE, verticals = TRUE)
legend(
  "bottomright", legend = c("G1 (n=8)", "G2 (n=8)"),
  lty = c(1, 2), bty = "n"
)
~~~

Đây là **ECDF từ đúng các giá trị count**, có nhiều ties. Không đọc KS=0,625 như “mức tăng 62,5% retention” hoặc bằng chứng nhân quả về lưu tin.

### 19.2. Boxplot kèm điểm quan sát

~~~r
boxplot(
  save_30d ~ segment,
  data = users,
  ylim = c(-0.5, 13),
  xlab = "Segment",
  ylab = "Số saves / user / 30 ngày",
  main = "Cùng mean không có nghĩa cùng phân phối"
)
stripchart(
  save_30d ~ segment,
  data = users,
  vertical = TRUE,
  method = "jitter",
  add = TRUE,
  pch = 19,
  cex = 0.8
)
~~~

Ở G1, median=0 và có người save=6; ở G2 median=1 và phần lớn bằng 1; ở G3 median=4. Các điểm giúp tránh hiểu nhầm boxplot là phân phối mượt và đại diện quần thể lớn.

### 19.3. Wilson interval của tỷ lệ activation

~~~r
wilson <- function(x, n, z = qnorm(.975)) {
  stopifnot(n > 0, x >= 0, x <= n)
  p <- x/n
  den <- 1 + z^2/n
  center <- (p + z^2/(2*n))/den
  radius <- z * sqrt(
    p*(1-p)/n + z^2/(4*n^2)
  )/den
  c(low = center-radius, high = center+radius)
}

intervals <- do.call(rbind, lapply(by_group, function(d) {
  x <- sum(d$activated_7d)
  n <- nrow(d)
  limits <- wilson(x, n)
  data.frame(
    segment = d$segment[1],
    x = x, n = n,
    rate = x/n,
    low = limits[["low"]],
    high = limits[["high"]]
  )
}))
rownames(intervals) <- NULL
print(intervals)

stopifnot(
  all(intervals$x == c(1, 5, 7)),
  all(intervals$n == 8),
  all(intervals$low <= intervals$rate),
  all(intervals$rate <= intervals$high),
  all(intervals$low >= 0),
  all(intervals$high <= 1)
)
~~~

**CI không sửa được việc nhóm được chọn theo outcome**. Wilson giả định cơ chế Bernoulli độc lập và mẫu phù hợp; ở đây nó chỉ minh họa mức bất định do n=8 nhỏ. Mô tả từ 24 user không phải estimation nhân quả.

### 19.4. Bootstrap chênh share của user có save

~~~r
set.seed(2026)
n_boot <- 5000L
boot_diff <- replicate(n_boot, {
  draw_g1 <- sample(
    g1$save_30d, size = nrow(g1), replace = TRUE
  )
  draw_g2 <- sample(
    g2$save_30d, size = nrow(g2), replace = TRUE
  )
  mean(draw_g2 > 0) - mean(draw_g1 > 0)
})

observed_diff <- (
  mean(g2$save_30d > 0) - mean(g1$save_30d > 0)
)
percentile_ci <- quantile(
  boot_diff, probs = c(.025, .975), type = 7
)
print(c(
  observed_diff_pp = 100 * observed_diff,
  low_pp = 100 * percentile_ci[[1]],
  high_pp = 100 * percentile_ci[[2]]
))

stopifnot(
  length(boot_diff) == n_boot,
  abs(observed_diff - .625) < 1e-12,
  percentile_ci[[1]] <= percentile_ci[[2]]
)
~~~

Kết quả bootstrap **không phải một con số học thuật cố định** nếu chưa chạy mã. Chúng ta không phát biểu p-value hoặc causal effect từ việc profile phân khúc.

### 19.5. Sensitivity với một người có số save lớn

~~~r
mean_all <- mean(g1$save_30d)
median_all <- median(g1$save_30d)
mean_without_max <- mean(
  g1$save_30d[-which.max(g1$save_30d)]
)

stopifnot(
  abs(mean_all - 1) < 1e-12,
  abs(median_all - 0) < 1e-12,
  abs(mean_without_max - 2/7) < 1e-12
)
print(c(
  original_mean = mean_all,
  original_median = median_all,
  sensitivity_mean_without_max = mean_without_max
))
~~~

Đây là **sensitivity**, không phải hướng dẫn xóa outlier. Nếu dữ liệu xác nhận user G1-08 thật sự lưu 6 tin, hãy giữ trong kết quả chính và thảo luận độ không đồng đều, thay vì làm phẳng nhóm để tên persona nghe hợp lý.

## 20. Biến các phân phối thành hồ sơ nhóm có thể hành động

Một hồ sơ để trao đổi với Product, Growth và Data cần có: **số người, hành vi điển hình, phân phối, đặc điểm nổi bật so reference, kết quả downstream, độ tin cậy và câu hỏi cần xác minh**.

### 20.1. Hồ sơ G1 — ít tương tác điển hình nhưng có đuôi dài

| Thành phần | Quan sát trong ví dụ |
| --- | --- |
| **Quy mô** | 8/24 = **33,33% user** |
| **Search** | Mean **2,25**, median **2** lần/30d |
| **Saves** | Mean **1**, median **0**; **6/8 không save**, một người save 6 |
| **Contact** | **1/8 user** có contact ≥1 lần |
| **Activated/retained** | **1/8** activated 7d, **1/8** retained 14–20d |
| **Baseline mix** | **6/8 mobile**, **5/8 paid channel**, **0/8 urgency cao** |
| **Nhận định thận trọng** | Nhiều người chưa đi đến bước lưu/chọn, nhưng chưa rõ do nhu cầu, nguồn cung, UX hay tracking |
| **Kiểm chứng ưu tiên** | Event coverage trên mobile; search results hữu ích; lý do không thấy lựa chọn phù hợp |

**Giả thuyết hành động:** Có thể thử một hướng dẫn chọn nhu cầu/lọc nguồn cung phù hợp **cho người dùng đang gặp khó khăn thực sự**, và đo qualified view, contact quality, satisfaction và latency. **Không ép người dùng lưu tin** chỉ để tăng KPI và không suy mọi G1 đều ít quan tâm.

### 20.2. Hồ sơ G2 — save phân bố đều hơn G1

| Thành phần | Quan sát trong ví dụ |
| --- | --- |
| **Quy mô** | 8/24 = **33,33% user** |
| **Search** | Mean **5**, median **5** |
| **Saves** | Mean **1**, median **1**; **7/8 đã save** |
| **Contact** | **5/8 user** có contact ≥1 |
| **Activated/retained** | **5/8** activated 7d, **4/8** retained 14–20d |
| **Baseline mix** | **3/8 paid**, **4/8 mobile**, **3/8 urgency cao** |
| **Điểm phân biệt** | Cùng mean save với G1 nhưng zero share **12,5% vs 75%** |
| **Kiểm chứng ưu tiên** | User lưu tin có tìm được thông tin để so sánh/liên hệ hiệu quả không? |

**Giả thuyết hành động:** Thử cải thiện khả năng **so sánh tin đã lưu**, xác thực thông tin và đường đi từ save đến contact. Nhưng nếu nhiều người lưu chỉ vì sản phẩm khó tìm lại kết quả, tăng số saves có thể **không tương đương tăng giá trị**.

### 20.3. Hồ sơ G3 — cường độ tìm kiếm cao, không đồng nhất hoàn toàn

| Thành phần | Quan sát trong ví dụ |
| --- | --- |
| **Quy mô** | 8/24 = **33,33% user** |
| **Search** | Mean **12**, median **11**, max **20** |
| **Saves** | Mean **5**, median **4**, max **12** |
| **Contact** | **7/8 user** có contact ≥1 |
| **Activated/retained** | **7/8** activated 7d, **6/8** retained 14–20d |
| **Baseline mix** | **2/8 paid**, **2/8 mobile**, **6/8 urgency cao** |
| **Điểm phân biệt** | Urgency cao **75%**, gấp **2 lần** tỷ lệ 37,5% của cohort |
| **Kiểm chứng ưu tiên** | Search nhiều là chủ động so sánh hay phải tìm lại do kết quả kém chất lượng? |

**Giả thuyết hành động:** Nếu người dùng đang cần thông tin đáng tin nhanh, có thể thử nâng chất lượng kết quả, tính sẵn có và thông tin liên hệ. **Không gọi G3 là “giá trị cao” theo doanh thu**, vì fixture không hề có giao dịch/MRR. Không suy user G3 chắc chắn sẽ retained hoặc không khiếu nại.

### 20.4. Bảng hành động có mốc kiểm chứng

| Quan sát | Câu hỏi cần xác minh | Can thiệp thử được | Outcome/guardrail |
| --- | --- | --- | --- |
| G1 zero-save share 75% | Không có tin phù hợp, không thấy chức năng save hay không cần lưu? | Cải thiện matching và khả năng nắm bắt giá trị đầu | Qualified view, successful contact, satisfaction, latency |
| G2 có nhiều người lưu ≥1 nhưng cường độ thấp | Save là dấu hiệu giá trị hay chỉ là bookmark? | Cải thiện so sánh tin đã lưu | Contact quality, decision success, complaints |
| G3 tìm nhiều và urgency cao | Search nhiều do nhu cầu cao hay thất bại tìm kiếm? | Cải thiện độ tin cậy nguồn cung và ranking | Search success, time-to-value, valid contacts |
| G1 mobile cao hơn G3 | Khác biệt dùng app hay lỗi logging theo thiết bị? | Audit SDK và UX, sửa instrumentation trước | Event completeness, crash/error rate |

**Trình tự:** phát hiện → kiểm tra chất lượng dữ liệu → nghiên cứu người dùng → thiết kế can thiệp → thí nghiệm/đánh giá → quyết định. Không chuyển ngay mọi phân biệt mô tả thành quy tắc targeting.

## 21. Kiểm chứng rằng phân khúc thực sự hữu ích

### 21.1. Đánh giá ngoài mẫu (out-of-time)

Với mô hình phân khúc dùng để ra quyết định:

1. Chốt **model/rules và các features sẵn có tại decision time**.
2. Gán segment cho **cohort sau** mà không nhìn outcome tương lai.
3. Đo cùng bộ descriptors, n, missing và outcome sau cùng một cửa sổ.
4. So **segment sizes**, phân phối biến nổi bật, và tính nhất quán của những nhận định quan trọng.
5. Nếu refit, dùng cách **align cluster labels** trước khi so “G1 tháng trước vs G1 tháng sau”.
6. Kiểm tra whether phân khúc có thêm thông tin ngoài **baseline channel, urgency, cohort tenure hoặc nguồn cung**.
7. Nếu phân khúc không ổn định hoặc không dẫn tới quyết định tốt hơn, cân nhắc **ít nhóm hơn** hoặc dùng một **biến trạng thái trực tiếp** thay vì persona phức tạp.

Phân khúc K=3 không mặc nhiên tốt hơn K=2/4 chỉ vì bảng câu chuyện có vẻ đẹp. Cần xem stability, interpretability, segment sizes, false positives và impact thực tiễn.

### 21.2. Không đánh giá trên chính features đã tạo cluster

Nếu clustering train trên search/save/contact rồi profile cũng trên search/save/contact:

- Bạn có thể mô tả **cluster centers và phân phối** để giải thích thuật toán.
- Nhưng không gọi khác biệt ấy là **independent predictive validation**.
- Để kiểm tra usefulness, cần **external outcomes** hoặc dữ liệu ở kỳ khác, không dùng khi fit/tune.
- Nếu chọn chính external outcome để **chọn K/đặt tên/điều chỉnh cluster nhiều lần**, nó dần trở thành dữ liệu được tối ưu; lại cần một holdout mới.

### 21.3. A/B test nên đánh giá một can thiệp, không “treatment=segment”

Một cách kiểm chứng hoạt động:

**Câu hỏi:** “Gợi ý tin phù hợp hơn cho người dùng có dấu hiệu chưa đạt giá trị đầu có giúp họ nhận lựa chọn hữu ích sớm hơn không?”

- Randomize **user** (hoặc **account/household** nếu users liên quan có thể chia sẻ treatment), **trước khi** các outcome xảy ra.
- **Primary ITT:** tỷ lệ user đạt qualified view trong 7 ngày, trên **all eligible randomized users**.
- **Secondary:** contact quality, retention phù hợp chu kỳ, time-to-value.
- **Guardrails:** lỗi search, reported misleading listings, latency, notification load.
- **Segmentation heterogeneity:** nếu định trước, đo **treatment × segment interaction**; không chỉ xem một nhóm có p<0,05 còn nhóm kia không rồi kết luận treatment khác nhau.
- Chốt **eligibility, sample size/power/MDE, alpha, stopping rule, SRM và multiple testing** trước.
- Đọc kết quả ở **đơn vị randomization**, không coi sessions/events trong cùng user là các lần phân bổ độc lập.

**Không dùng dữ liệu sau treatment để tái phân nhóm rồi so kết quả A/B theo nhóm mới** nếu mục tiêu là ITT subgroup analysis. Segment assignment cho việc đọc heterogeneity phải là **baseline variable** hoặc thiết kế causal rõ ràng.

### 21.4. Vì sao retention G3=75% không phải nhân quả?

Trong fixture, G3 có nhiều người urgency cao, kênh và thiết bị khác, có thể khác điều kiện nguồn cung. G3 không được randomize như một treatment: không thể yêu cầu người dùng “trở thành G3” như một thao tác rõ ràng và xác định.

Vì vậy:

- **Đúng:** “Trong mẫu nhỏ, G3 retained 6/8, G1 1/8.”
- **Chưa đúng:** “Tăng search từ median 2 lên 11 sẽ làm retention từ 12,5% lên 75%.”
- **Đúng hướng kiểm chứng:** thử nghiệm một cải tiến có thể thực hiện (như chất lượng matching), sau đó đo activation/retention và guardrails theo thiết kế hợp lệ.

### 21.5. Khi nào nên bỏ hoặc gộp nhóm?

Có thể bỏ/gộp một phân khúc nếu:

- Có quá ít đơn vị để đo hay hành động, kể cả qua nhiều kỳ.
- Profile **chồng lắp quá mạnh** và tên nhóm không giúp phân biệt quyết định.
- Khác biệt chỉ đến từ **tracking/schema drift hoặc train features**, không có giá trị ngoài mẫu.
- Người dùng bị gán nhóm không ổn định theo các biến nhiễu, gây trải nghiệm thay đổi thất thường.
- Nhóm làm tăng rủi ro privacy/fairness mà không có lợi ích tương ứng.
- Một rule đơn giản, có thể giải thích và kiểm chứng **tốt ngang hoặc tốt hơn** segmentation phức tạp.

Đừng giữ “ba persona” chỉ vì kế hoạch truyền thông từng yêu cầu đúng ba nhóm.

## 22. Mẫu báo cáo tóm tắt cho nhà quản lý

> **Mục tiêu:** Mô tả các nhóm người dùng mới theo phân phối hành vi tìm thuê, kiểm tra biến phân biệt và xác định những câu hỏi cần xác minh trước khi can thiệp.
>
> **Cohort và grain:** **24 user** giả định đăng ký 01/10/2026, chốt nhãn G1/G2/G3 tại signup, **8 user/nhóm**, có đủ 30 ngày theo dõi. Các biến đếm theo user trong cửa sổ 30 ngày; activation trong 7 ngày và retention meaningful ngày 14–20.
>
> **Khác biệt chính:** G1/G2 đều **mean 1 save/user**, nhưng G1 **6/8 user save=0 (75%)**, G2 **1/8 (12,5%)**. G3 search median **11**, so với G1 **2** và G2 **5**; 6/8 G3 tự báo urgency cao so với 9/24 toàn cohort.
>
> **Outcome dùng để kiểm chứng:** Activation 7 ngày của G1/G2/G3 là **1/8, 5/8, 7/8**; meaningful retention ngày 14–20 là **1/8, 4/8, 6/8**. Đây là **liên hệ mô tả, không phải causal effect**.
>
> **Hạn chế:** n=8/nhóm rất nhỏ; nhãn nhóm chưa qua validation ngoài mẫu; count actions có thể chịu ảnh hưởng nguồn cung, intent và tracking; không có dữ liệu revenue. Không thể kết luận G3 “giá trị cao” hay mô hình dự báo tốt từ một cohort.
>
> **Đề xuất tiếp:** Đối chiếu event health theo device, đánh giá câu trả lời “đã tìm thấy lựa chọn phù hợp chưa?”, kiểm chứng profile trên cohort độc lập và thử nghiệm một cải tiến matching/onboarding với activation, contact quality và guardrails.

Một bản tóm tắt có số lượng, denominator và caveats sẽ hữu ích hơn một danh sách tên nhóm đẹp nhưng không biết **có bao nhiêu user trong nhóm** hoặc **tính ổn định của đặc điểm**.

## 23. Những lỗi thường gặp

| Lỗi | Tác hại | Cách sửa |
| --- | --- | --- |
| Chỉ báo mean cho từng nhóm | Che zero inflation và outlier | Thêm median, P25–P75, zero rate, điểm dữ liệu |
| G1/G2 cùng mean=1 nên coi giống nhau | Không thấy 75% vs 12,5% user save=0 | Dùng ECDF và positive share |
| Dùng n_events làm n_users | Cùng user tạo nhiều event | Aggregate đúng user grain trước |
| Join search và save raw theo user | Tạo 4×3=12 hàng giả | Aggregate nguồn riêng rồi join 1:1 |
| Nhãn “giá trị cao” chỉ vì search nhiều | Search có thể là friction, không có revenue | Xem task success, outcomes và phản hồi |
| Báo G1 không có user urgency cao nên xác suất thật bằng 0 | n=8 chưa đủ để khẳng định | Báo n/CI, không suy quần thể chắc chắn |
| Dùng KS distance như phần trăm chuyển đổi | KS là khoảng cách ECDF | Ghi đúng thang 0–1 và biến |
| So khác nhau bằng các số trên thang không cùng unit | Ranking vô nghĩa | Chỉ xếp theo metric được chuẩn hóa/định nghĩa |
| Dùng feature tạo cluster làm “bằng chứng” cluster hữu ích | Circular validation | Dùng external holdout outcome |
| Dùng retention tương lai làm feature gán nhóm tại signup | Target leakage | Point-in-time feature cutoff |
| Tuyên bố nhóm gây tăng retention | Segment không phải treatment randomize | Thử nghiệm can thiệp có thể thực hiện |
| So outcome nhưng không xét channel/urgency | Confounding/mix | Phân tầng baseline hoặc điều chỉnh phù hợp |
| Tính P90 khi n=8 và đưa kết luận chắc chắn | Một người làm P90 đổi mạnh | Thêm điểm thực và sensitivity |
| Coi missing log=0 saves | Lỗi SDK như người không lưu | Data quality/unknown bucket, backfill có cơ sở |
| Lấy user chưa đủ 30 ngày vào profile 30d | Right censoring làm count thấp giả | Mature cohort hoặc exposure-aware method |
| Dùng quantile pandas và một BI engine không cùng quy tắc | P75/P90 khác chỉ do nội suy | Ghi quantile definition |
| Trộn paid_channel và urgency thành stacked 100% | Hai binary features không loại trừ nhau | Stack các mức **cùng một biến** |
| So cluster ID sau khi refit mà không align | Label switching khiến profile drift giả | Compare prototypes, align model versions |
| Chọn 100 biến rồi chỉ báo p nhỏ nhất | Multiple comparisons và double dipping | Prespecify, correction, holdout |
| Resample sessions khi group theo user | Pseudoreplication, CI sai | Bootstrap user hoặc cluster độc lập |
| Áp tên nhóm như nhãn đánh giá cá nhân | Bias/định kiến và nguy cơ quyền lợi | Tên trung tính, governance, giải thích |
| Xuất n=3 của một ô chéo ra báo cáo khách hàng | Dễ nhận dạng cá nhân | Minimum cell size/suppression |
| Dùng profile làm personalization vĩnh viễn | Người dùng có thể đổi trạng thái | Segment version/refresh policy/feedback |

## 24. Checklist trước khi công bố profile

### 24.1. Grain và thời gian

- [ ] Mỗi dòng đại diện **một user/account/đơn vị rõ ràng**, khóa là duy nhất.
- [ ] Segment đã **frozen đúng thời điểm**, có version, assignment timestamp và rule.
- [ ] Population và **mẫu số n từng nhóm** được công bố.
- [ ] Các hành vi trong cùng cửa sổ và đủ follow-up; chưa mature không bị điền 0.
- [ ] Không gộp event-level count thành user count sau JOIN nhiều-nhiều.
- [ ] Missing, duplicate, identity và device/version differences đã được kiểm tra.

### 24.2. Phân phối và biến phân biệt

- [ ] Với count liên tục/rời rạc: mean, median, P25/P75, zero share và outlier/sensitivity phù hợp.
- [ ] Với biến categorical: numerator/denominator và tỷ lệ từng mức, không chỉ top label.
- [ ] Có **baseline/reference** công khai (overall/rest/nhóm khác).
- [ ] Có thang đo đúng: %, pp, lượt/user, index x, KS 0–1, SMD.
- [ ] Không gọi biến phân biệt là **nguyên nhân** hoặc feature nên thay đổi tự động.
- [ ] Không chỉ nhìn mean khi dữ liệu bị zero inflation hoặc lệch đuôi.
- [ ] Có biểu đồ phù hợp cho n nhỏ; giữ các điểm quan sát và n.

### 24.3. Độ tin cậy và ứng dụng

- [ ] Có phân biệt features **đã dùng tạo cluster** với **external validation features**.
- [ ] Có holdout/out-of-time check và chính sách align labels khi refit.
- [ ] Có n, CI/uncertainty phù hợp thiết kế, không overclaim từ n nhỏ.
- [ ] Có kế hoạch chống multiple testing và double dipping.
- [ ] Có kiểm tra bias do source/channel/device/region/supply và khả năng overlap.
- [ ] Có governance privacy, minimum cell size và công bằng khi quyết định.
- [ ] Đề xuất can thiệp nêu **outcome, guardrails và randomization unit**, không chỉ “tăng count”.
- [ ] Có thể giải thích cho người quản lý **điểm khác biệt, độ chắc chắn và bước tiếp theo** trong vài câu rõ ràng.

## 25. Bài tập thực hành

**Bài A–E** dùng đúng bộ dữ liệu giả định **24 user, G1/G2/G3 mỗi nhóm 8 người** ở mục 3. **Bài F–G** là các tình huống **độc lập**, không được cộng số liệu vào bộ 24 user chính. Mục tiêu là tính đúng phân phối, giải thích được biến phân biệt và nhận diện kết luận vượt quá bằng chứng.

### Bài A — Hai nhóm cùng mean, có thực sự giống nhau?

Saves trong 30 ngày:

- G1: **0, 0, 0, 0, 0, 0, 2, 6**.
- G2: **0, 1, 1, 1, 1, 1, 1, 2**.

1. Tính **n, tổng số saves, mean** của mỗi nhóm.
2. Tính **median**, P25 và P75 theo nội suy tuyến tính/type 7.
3. Tính tỷ lệ **save=0** và **save≥1** ở mỗi nhóm.
4. Tính mean saves **chỉ trong những người có save≥1**.
5. Nhóm nào có hành vi save phổ biến hơn? Nhóm nào có **mean cường độ save conditional on having saved** lớn hơn?
6. Giải thích bằng hai câu vì sao chỉ nhìn mean=1 ở cả hai nhóm sẽ gây hiểu nhầm.

### Bài B — Biến phân biệt cần reference

Trong một cohort giả định **24 người**:

| Chỉ số | G1 | G2 | G3 |
| --- | ---: | ---: | ---: |
| n | 8 | 8 | 8 |
| Paid channel | 5 | 3 | 2 |
| High urgency | 0 | 3 | 6 |
| Mobile signup | 6 | 4 | 2 |
| Tổng searches | 18 | 40 | 96 |

1. Tính paid share của toàn cohort.
2. Tính **paid index của G1** so toàn cohort.
3. Tính **urgency index của G3** so toàn cohort.
4. Tính chênh lệch **urgency G3−(G1+G2)** theo điểm phần trăm.
5. Tính chênh lệch **mean searches của G3−(G1+G2)** theo lượt/user/30d.
6. Vì sao không được xếp “56,25 pp > 8,375 lượt” thành một ranking mức độ quan trọng?

### Bài C — ECDF, KS và câu hỏi giá trị

1. Tính \(F_{G1}(0)\) và \(F_{G2}(0)\) cho saves.
2. Xác định **KS distance mô tả** giữa hai ECDF từ đúng các giá trị quan sát.
3. KS=0,625 có nghĩa “G2 chắc chắn tốt hơn G1 62,5%” không?
4. Vì sao p-value hai mẫu KS chuẩn có thể không đáng tin nếu biến là count rời rạc với nhiều ties và n nhỏ?
5. Nếu người dùng save nhiều do **khó tìm lại tin** chứ không do hài lòng, nên bổ sung hai chỉ số giá trị nào để không tối ưu nhầm số saves?

### Bài D — Thời gian, dữ liệu thiếu và leakage

Giả sử cùng mô hình phân khúc được dùng trong một dashboard mới:

1. Có 100 user đăng ký **hôm qua** nhưng chưa có saves. Có thể ghi họ có **save_30d=0 final** không?
2. Một SDK mobile mất 40% save logs; G1 có nhiều mobile hơn G3. Có thể kết luận G1 tự nhiên ít save hơn nếu chưa kiểm tra tracking không?
3. Mô hình gán nhãn “G3” tại signup bằng biến **retained_14_20d**. Đây là loại sai lệch gì?
4. Một user có 4 search events và 3 save events. JOIN trực tiếp theo user_id tạo mấy hàng? Count search/save đúng là bao nhiêu?
5. Sau khi K-means train trên search_30d và save_30d, nhóm có mean search rất khác. Điều đó đã chứng minh **predictive validity** chưa?
6. Cần lưu tối thiểu ba trường metadata nào để tái lập profile theo thời gian?

### Bài E — Đánh giá giả thuyết hành động bằng dữ liệu

Trong fixture chính:

- G1 activated 1/8, retained 1/8.
- G2 activated 5/8, retained 4/8.
- G3 activated 7/8, retained 6/8.
- G3 high urgency 6/8, G1 high urgency 0/8.

1. Tính tỷ lệ retained của G1, G2, G3.
2. Có thể kết luận **tăng search lên mức của G3 sẽ gây tăng retention lên 75%** không?
3. Nêu ít nhất **ba yếu tố nhiễu/cơ hội** có thể tạo khác biệt.
4. Đề xuất một **thử nghiệm cụ thể** cải thiện trải nghiệm tìm kiếm; ghi primary metric, hai guardrails và đơn vị randomization.
5. Vì sao không chọn p-value nhỏ nhất trong nhiều subgroup rồi công bố “tác động chỉ có ở G3”?
6. Nếu gán lại segment **sau treatment**, phân tích subgroup ITT có thể gặp vấn đề gì?

### Bài F — Tình huống độc lập về grain và soft segmentation

Một sản phẩm B2B có:

- Account A có **10 user**, trong đó **2 user** hoàn tất onboarding.
- Account B có **1 user**, người đó hoàn tất onboarding.

1. Tính **user-level onboarding rate** trên tất cả user đủ điều kiện.
2. Tính **any-member account onboarding rate** trên hai account.
3. Vì sao hai tỷ lệ khác rất mạnh?
4. Nếu phân khúc được gán theo **account**, có được dùng 11 users như 11 account độc lập để tính CI không?
5. Với một user có membership weights G1=0,2; G2=0,6; G3=0,2, giải thích tại sao không nên tự tính đây là **0,6 người độc lập** trong G2.

### Bài G — Phản biện một báo cáo phân khúc

Tình huống độc lập:

> “G1 có 50.000 search events, G2 có 40.000, G3 có 30.000 nên G1 là nhóm lớn nhất. Chúng tôi xóa mọi user có hơn 10 searches vì outlier. Mọi người không có save event được điền 0, dù mobile SDK có outage. Sau đó chọn biến có p-value nhỏ nhất trong 200 biến để đặt tên nhóm, và dùng chính retention_30d đã đưa vào K-means để chứng minh nhóm dự báo retention. Dashboard chỉ hiện mean và đặt tên G3 là ‘khách hàng giá trị thấp’. Chúng tôi khuyến nghị không hiển thị các tin tốt cho G3.”

Hãy:

1. Chỉ ra ít nhất **tám lỗi hoặc giả định thiếu**.
2. Viết một **metric contract** cho hồ sơ user-level hợp lệ.
3. Nêu bảng profile tối thiểu cần hiển thị, kể cả missing.
4. Đề xuất một cách **kiểm chứng ngoài mẫu**.
5. Sửa khuyến nghị để không gây bất công hoặc sử dụng nhãn phân khúc vượt mục tiêu đo lường.

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A.** Mỗi nhóm n=8, tổng saves **8**, mean **1**. G1 median **0**, P25 **0**, P75 **0,5**; G2 median **1**, P25 **1**, P75 **1** (nội suy linear/type=7). G1 save=0 **6/8=75%**, save≥1 **2/8=25%**; G2 save=0 **1/8=12,5%**, save≥1 **7/8=87,5%**. Mean trên positive users: G1 \((2+6)/2=4\); G2 \(8/7≈1,14\). G2 có **tỷ lệ tham gia hành vi save phổ biến hơn**; G1 có **mean cường độ cao hơn trong chỉ hai người đã save**. Mean chung bằng 1 che sự khác biệt về **zero share, median, đuôi và mức độ tập trung**.

**Bài B.** Paid toàn cohort \((5+3+2)/24=10/24≈41,67\%\). Paid index G1 \((5/8)/(10/24)=1,50\). High urgency toàn cohort \((0+3+6)/24=9/24=37,5\%\), G3 index \((6/8)/(9/24)=2,00\). Rest G1+G2 high urgency \(3/16=18,75\%\), G3 \(6/8=75\%\), chênh **+56,25 pp**. Search G3 mean \(96/8=12\), rest mean \((18+40)/16=3,625\); chênh **+8,375 lượt/user/30d**. Không so các số này trực tiếp vì **đơn vị và reference khác nhau**. Đây là descriptive association, không phải impact.

**Bài C.** \(F_{G1}(0)=6/8=0,75\), \(F_{G2}(0)=1/8=0,125\), chênh **0,625**. Kiểm tra toàn bộ support \(\{0,1,2,6\}\) cho thấy khoảng cách lớn nhất đúng **KS=0,625**. KS là khoảng cách **giữa hai phân phối thực nghiệm**, không phải uplift, xác suất thắng hay tác động nhân quả. Với discrete count/ties và n=8, phân phối null của test chuẩn có thể không theo giả định liên tục; nếu cần inference nên dùng thủ tục phù hợp thiết kế/độ rời rạc và validation. Đo thêm **successful contacts/verified listing quality, time-to-value, task completion hoặc satisfaction**, để phân biệt save là giá trị hay hệ quả UX kém.

**Bài D.** (1) User mới hôm qua **chưa mature** cho 30d, không gán final=0. (2) SDK outage có thể tạo **differential missingness** theo device, cần audit nguồn/coverage và không suy từ observed zero như true zero. (3) Dùng retained ngày 14–20 để gán nhãn tại signup là **future leakage/target leakage**. (4) JOIN tạo \(4\times3=12\) hàng; đúng **4 search, 3 save**, aggregate theo user trước. (5) Khác biệt mean của biến đã dùng để train cluster là **in-sample separation**, không chứng minh external/predictive validity. (6) Metadata tối thiểu: **segment_version, assigned_at, feature cutoffs, source schema version, cohort eligibility, observation cutoff/timezone**; ít nhất ba trường trong số đó phải đủ để tái lập.

**Bài E.** Retained G1 **1/8=12,5%**, G2 **4/8=50%**, G3 **6/8=75%**. Không kết luận tăng search **gây** tăng retention; segment không phải treatment, nhiều khác biệt về **urgency/intention, paid channel, device, supply availability, tracking, tenure**. Ví dụ thử **tối ưu kết quả tin còn khả dụng, đúng khu vực/ngân sách** trên user được randomize trước onboarding; primary **qualified view 7d trên toàn bộ assigned eligible users**, guardrails **reports invalid listing, latency** (thêm contact quality/retention làm secondary). Randomize theo user nếu độc lập; nếu household/account chia sẻ hành vi, xem randomization/cluster phù hợp. Không chọn subgroup p nhỏ nhất vì multiple testing; khác biệt p-values giữa các nhóm cũng không chứng minh **interaction**. Reassign segment sau treatment tạo **post-treatment selection/collider bias**, làm lệch subgroup ITT.

**Bài F.** User-level completion **(2+1)/(10+1)=3/11≈27,27%**. Any-member account-level completion **2/2=100%**, vì mỗi account có ít nhất một người hoàn thành. Hai kết quả khác vì **mẫu số và điều kiện thành công khác**; A có nhiều user chưa hoàn thành, nhưng vẫn là account activated. Account randomization có **n=2 account** trong ví dụ, không tự biến thành 11 quan sát độc lập qua users. Soft membership weights 0,2/0,6/0,2 là **phân bổ trọng số của cùng một user**, không phải ba người khác nhau hoặc 0,6 lần rút mẫu độc lập; CI phải phản ánh model/assignment và thiết kế.

**Bài G.** Có nhiều lỗi: (1) dùng search events đo group size thay distinct users; (2) thiếu cohort/denominator và grain; (3) cắt outliers hậu nghiệm không kiểm tra nguyên nhân, làm profile méo; (4) missing SDK thành zero gây bias; (5) chọn p nhỏ nhất trong 200 features làm multiple comparisons/selection; (6) retention được dùng train rồi dùng validate là **circular validation/leakage**; (7) mean không đủ khi zero-inflated/skewed; (8) tên “giá trị thấp” là đánh giá không có outcome kinh tế; (9) khuyến nghị hạn chế nguồn cung có rủi ro **fairness/harm** và không giải quyết nguyên nhân; (10) thiếu group sizes, uncertainty, drift, holdout, event versions; (11) không xem account/user dependence; (12) không có guardrails. Contract sửa: **eligible users tại signup; unique user_id; segment frozen theo rule/version tại signup; hành vi trong [signup,+30d); outcomes sau assignment; dữ liệu missing/known zero riêng; mature cohort; source timestamps và event dedup**. Profile tối thiểu: **n, % cohort, mean/median/IQR/P90/zero share, categorical composition với tử/mẫu, missing count, outcome và CI/caveats**. Kiểm chứng trên **cohort ngoài mẫu/thời gian khác** bằng outcome không dùng train/tune và review định tính. Khuyến nghị thay thế: **xác minh chất lượng search, sửa logging và thử cải thiện matching cho người có nhu cầu**, đo task success/retention/guardrails, không giảm cơ hội xem tin theo nhãn đánh giá.

</details>

## 26. Ghi nhớ

- **Segment profile không phải chỉ là tên nhóm hoặc mean.** Cần **n, mẫu số, phân phối đầy đủ, zero share, tails và độ chồng lắp**.
- **G1 và G2 cùng mean 1 save/user**, nhưng **75% G1** so với **12,5% G2** không lưu tin lần nào; median và ECDF cho thấy khác biệt mà mean bỏ qua.
- **Biến phân biệt** phải có **reference rõ**: G3 high urgency **75%** vs rest **18,75%** = **+56,25 pp**; G1 paid-channel index **1,50** so baseline cohort.
- **Các chỉ số khác đơn vị không cộng/rank tùy tiện**: pp khác lượt/user, khác composition index, SMD và KS distance.
- **Biến tạo cluster khác biến mô tả, khác biến kiểm chứng**. Khác biệt trên features dùng để train không chứng minh predictive usefulness.
- **Đơn vị phân tích là user** trong fixture 24 người; không dùng số events/sessions hoặc JOIN nở dòng làm mẫu số user.
- **Small n, outlier, missing, incomplete follow-up, channel mix và multiple comparisons** có thể làm profile gây hiểu nhầm; cần đối soát, sensitivity, CI thích hợp và holdout.
- **Phân khúc không gây ra outcome**. Segment label là mô tả/assignment; muốn biết can thiệp nào giúp người dùng thì phải thiết kế nghiên cứu hoặc A/B test phù hợp.
- **Nhãn nhóm nên trung tính, có version, không xâm phạm quyền riêng tư hay tạo đối xử bất công**. Phân khúc hữu ích khi dẫn tới câu hỏi có thể kiểm chứng và cải thiện giá trị thực.

Trước khi chia sẻ hồ sơ nhóm, hãy hỏi: **“Nếu người xem chỉ thấy một giá trị trung bình và một cái tên, họ có nhìn được những người bằng 0, những người ngoại lệ, độ lớn nhóm, điểm giao giữa các phân phối và độ chắc chắn của khuyến nghị không?”**






