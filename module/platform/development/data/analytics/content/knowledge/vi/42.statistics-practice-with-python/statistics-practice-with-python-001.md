# Chọn biến và đơn vị quan sát trước khi chuyển dữ liệu từ pandas sang SciPy

Giả sử một nhóm phân tích muốn so sánh thời gian hoàn thành một yêu cầu đặt thuê giữa hai phiên bản quy trình **A** và **B**. Bảng sự kiện ban đầu có **48 dòng**, trông có vẻ đủ để gọi ngay `scipy.stats.ttest_ind`. Nhưng 48 dòng thực chất chỉ là **hai sự kiện cho mỗi yêu cầu**, 24 yêu cầu thuộc **12 người dùng**, và mỗi người có hai yêu cầu. Nếu một phiên bản quy trình được gắn ở **cấp người dùng**, thì 48 event rows không phải 48 quan sát độc lập. Ngay cả 24 yêu cầu cũng không đương nhiên độc lập vì các yêu cầu của cùng một người có liên quan.

Sai từ bước chọn **đơn vị quan sát** sẽ kéo theo sai mẫu số, sai loại biến, sai standard error, sai p-value và cuối cùng là một khuyến nghị thiếu cơ sở. Trong khoa học dữ liệu thực tế, câu hỏi “đưa cột nào từ pandas sang SciPy?” luôn phải đi sau câu hỏi **“mỗi giá trị ứng với đơn vị gì, đại diện cho ai, được chọn từ quần thể nào, và các quan sát có độc lập hoặc ghép cặp không?”**.

Bài **“Chọn biến và đơn vị quan sát trước khi chuyển dữ liệu từ pandas sang SciPy”** thuộc chương **Thực hành thống kê với Python**, học phần **DATA_ANALYTICS**. Học phần hướng tới chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Bài này tập trung vào **thiết kế đơn vị phân tích, xác định biến, kiểm tra bảng pandas và truyền mảng đúng nghĩa vào các hàm SciPy** — không chỉ ghi nhớ một dòng gọi hàm thống kê.

**Tất cả mã bảng, người dùng, phiên bản A/B, thời điểm và số liệu trong bài đều là ví dụ hư cấu phục vụ học tập; không phải dữ liệu nội bộ, thiết kế thử nghiệm hoặc KPI thực tế của Rental App.** Bộ ví dụ chính được tạo hoàn toàn trong bộ nhớ: **12 người, 24 yêu cầu, 48 event rows**, với hai nhóm A và B gồm sáu người mỗi nhóm. Các mini-case ghép cặp, tỷ lệ nhị phân và số yêu cầu không cân bằng được đánh dấu **độc lập** và **không cộng** vào bộ số chính.

**Thông điệp chính:** trước một lệnh như `ttest_ind`, `ttest_rel`, `fisher_exact` hay `spearmanr`, phải giải quyết được **grain → biến → đơn vị độc lập/ghép cặp → quần thể → giả thuyết → làm sạch → mảng đầu vào → phép kiểm định → diễn giải**. Không có phép kiểm định nào trong SciPy tự sửa được lỗi logic của một DataFrame sai grain.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **business question**, **estimand**, **outcome**, **predictor/grouping variable** và **covariate**.
2. Xác định grain của các bảng **users**, **requests**, **events** và bảng đưa vào thống kê.
3. Phân biệt **đơn vị được đo**, **đơn vị được randomize**, **đơn vị lấy mẫu** và **đơn vị độc lập để suy luận**.
4. Giải thích vì sao số **event rows** không đồng nghĩa với số **unique requests** hay **users**.
5. Nhận diện pseudoreplication khi nhiều record từ cùng một người, thiết bị, vendor hoặc cụm.
6. Chọn biến liên tục, nhị phân, danh mục, thứ bậc và thời gian đúng cách.
7. Không nhầm `customer_id` là biến định lượng chỉ vì nó có kiểu integer.
8. Xây mô hình dữ liệu hư cấu 48 events → 24 request durations → 12 user means bằng pandas.
9. Kiểm uniqueness, join cardinality, missing, timestamp ordering và unit của durations.
10. Tính hiệu số trung bình B−A tại **cấp người dùng** và hiểu giá trị âm là nhanh hơn.
11. So độ lệch chuẩn/standard error khi nhầm 24 requests là quan sát độc lập.
12. Dùng SciPy `ttest_ind` đúng cho hai nhóm độc lập theo **unit đã chọn**.
13. Hiểu Welch t-test, df, confidence interval, assumptions và giới hạn nhóm nhỏ.
14. Dùng `permutation_test` theo unit phù hợp và giải thích điều kiện exchangeability.
15. Biết khi nào cần `ttest_rel` với **cặp trước–sau hoặc matched pairs**.
16. Xử lý đúng pairing keys và tránh hai mảng được sắp xếp độc lập.
17. Chọn `mannwhitneyu`, `wilcoxon` hoặc bootstrap khi estimand/assumptions phù hợp.
18. Tạo bảng đếm nhị phân rõ denominator rồi dùng `fisher_exact` thay vì nhầm counts với proportions.
19. Dùng `pearsonr`/`spearmanr` trên cặp biến cùng đơn vị và cùng khóa.
20. Tách `NaN`, `None`, 0 và dữ liệu không hợp lệ trước khi dùng `nan_policy`.
21. Chuyển pandas Series sang mảng NumPy bằng `to_numpy(dtype=float)` với kiểm finite, shape và thứ tự.
22. Nhận diện leakage, post-treatment variables, selection bias và confounding trong so sánh nhóm.
23. Trình bày effect size, confidence interval và p-value mà không đánh đồng statistical significance với causal effect.
24. Lập checklist có thể tái dùng trước mọi phép thống kê từ pandas sang SciPy.

## 2. Một phép kiểm định bắt đầu bằng câu hỏi nghiên cứu, không bằng hàm

Câu hỏi tổng quát:

> “Trong tập người dùng đủ điều kiện của một đợt theo dõi hư cấu, thời gian hoàn thành **trung bình theo người dùng** có khác giữa nhóm A và B không?”

Để trả lời, phải xác định:

| Khái niệm | Quy ước trong case chính | Nếu mơ hồ có thể sai gì? |
|---|---|---|
| **Quần thể mục tiêu** | Người dùng đủ điều kiện trong phạm vi quan sát giả định | Kết quả không đại diện cho mọi khách |
| **Đơn vị phân tích** | **Một người dùng**, sau khi tổng hợp hai yêu cầu | Pseudoreplication khi đếm requests |
| **Outcome** | Trung bình thời gian hoàn thành yêu cầu của người đó | Nhầm total time với average time |
| **Đơn vị outcome** | **Phút/yêu cầu**, tính trung bình ở cấp người | Nhầm giây với phút |
| **Grouping variable** | `variant ∈ {"A","B"}` | Nhóm không rõ hoặc giá trị không hợp lệ |
| **Hướng hiệu số** | \(\mu_B-\mu_A\) | Đảo dấu khi báo cáo |
| **Estimand mô tả** | Chênh trung bình của phân phối **user means** | Dùng request-weighted estimand khác |
| **Giả thuyết kiểm định** | \(H_0:\mu_B-\mu_A=0\) | Dùng loại phép kiểm không ăn khớp |
| **Phụ thuộc** | Mỗi người xuất hiện hai yêu cầu, nhưng chỉ một user mean trong phân tích chính | SE quá nhỏ nếu coi hai request độc lập |
| **Assumptions** | Hai nhóm users độc lập; gần đúng cho Welch khi hợp lý | p-value/CI không đáng tin |
| **Causal status** | Chỉ là **so sánh mô tả có kiểm định** trong dữ liệu dựng | Tự gọi tác động do B gây ra |

### 2.1. Estimand là gì?

Một **estimand** là đại lượng mà nghiên cứu thực sự muốn ước lượng, được xác định trước khi nhìn kết quả. Ví dụ:

\[
\Delta_{\mathrm{user}}
=E\left[\overline{\mathrm{duration}}_{\mathrm{user}}\mid B\right]
-
E\left[\overline{\mathrm{duration}}_{\mathrm{user}}\mid A\right].
\]

Đây là **chênh trung bình thời gian theo người dùng**. Nếu thay bằng:

\[
\Delta_{\mathrm{request}}
=E[\mathrm{duration}_{\mathrm{request}}\mid B]
-
E[\mathrm{duration}_{\mathrm{request}}\mid A],
\]

ta đang hỏi về **một yêu cầu lấy ngẫu nhiên** từ quần thể requests, không phải **một người dùng lấy ngẫu nhiên**. Hai estimands có thể khác, nhất là khi người dùng có số requests không bằng nhau.

Không có một đơn vị “đúng tuyệt đối” cho mọi câu hỏi. **Đơn vị đúng là đơn vị ăn khớp với estimand, thiết kế thu thập và giả định phụ thuộc.**

### 2.2. Biến nào là outcome, biến nào là mã định danh?

| Tên cột | Vai trò | Kiểu phân tích | Điều nên tránh |
|---|---|---|---|
| `user_id` | ID để nhóm/ghép | Nominal identifier | Chạy mean, Pearson trên mã số |
| `request_id` | ID yêu cầu | Nominal identifier | Gọi số lượng IDs là sample size độc lập |
| `event_id` | ID sự kiện/dedup | Nominal identifier | Dùng như predictor numeric |
| `variant` | Group A/B | Binary nominal | Diễn giải "B lớn hơn A" theo trị số |
| `occurred_at` | Thời gian sự kiện | Datetime | Lấy mean timestamp thay duration |
| `duration_minutes` | Outcome request-level | Quantitative continuous-ish | So 60 giây với 60 phút |
| `user_mean_minutes` | Outcome user-level đã tổng hợp | Quantitative | Nói đây là tổng phút của người |
| `completed_flag` | Trạng thái nhị phân | Binary indicator | Coi completed-only là toàn entrants |
| `region` | Categorical strata | Nominal | Xem mã vùng integer như lượng |
| `age_days` | Exposure/tenure nếu hợp lệ | Numeric | Đưa biến post-treatment vào adjustment |

Trong pandas, một cột có dtype `int64` **chưa đủ xác định** là biến định lượng. `user_id=1009` lớn hơn `1008` không có nghĩa “nhiều người dùng hơn một đơn vị”.

## 3. Bốn loại đơn vị thường bị trộn lẫn

| Loại | Câu hỏi | Case chính |
|---|---|---|
| **Measurement unit** | Mỗi phép đo thời gian thuộc thực thể nào? | Một **request** hoàn tất |
| **Event-log unit** | Một row dữ liệu nguyên thủy ghi điều gì? | Một **request event** |
| **Assignment unit** | Nhóm A/B được gán ở cấp nào? | **User**, giống nhau cho cả hai requests của một user |
| **Independent inference unit** | Những quan sát nào được xem độc lập cho phép kiểm cơ bản? | **12 users**, mỗi người đóng góp một mean |

Cần phân biệt cả **sampling unit** và **cluster**. Nếu 12 users được lấy trong cùng một nhóm bạn bè, vendor hoặc hộ gia đình, **các users cũng có thể tương quan**; chỉ lấy một mean/user chưa chắc đủ độc lập. Cần hiểu thiết kế sampling và cân nhắc cluster-robust inference/hierarchical models.

### 3.1. Pseudoreplication là gì?

**Pseudoreplication** xảy ra khi các quan sát có liên quan (ví dụ nhiều requests từ cùng người) bị đối xử như các mẫu độc lập để tính sai số chuẩn, tạo cảm giác có thêm thông tin thống kê hơn thực tế.

Ví dụ mỗi user có hai yêu cầu:

- **12 users** tạo **24 request durations**.
- Mỗi request có `request_created` và `request_completed`: **48 raw event rows**.
- Nếu gộp thời gian từ hai event làm duration, còn **24 đo lường request-level**.
- Nếu estimand là mean per user và người dùng là unit độc lập, còn **12 user-level observations**.

Số event lớn không tạo thêm 48 người dùng ngẫu nhiên. Hai lần đo của một user có thể giúp **ước lượng mean của user chính xác hơn**, nhưng không thay việc chỉ có **6 người trong từng nhóm**.

### 3.2. Minh họa dòng chảy dữ liệu

~~~mermaid
flowchart TD
    A["48 request events\n24 created + 24 completed"] --> B["Kiểm event key, trạng thái và timestamps"]
    B --> C["Pivot events theo request_id"]
    C --> D["24 request durations\nphút/yêu cầu"]
    D --> E["Join user_id + variant\nkiểm cardinality"]
    E --> F["Aggregate mean theo user_id"]
    F --> G["12 user means\n6 A và 6 B"]
    G --> H["SciPy Welch t-test /\npermutation_test trên user units"]
    D -. "Không dùng requests như 24 users" .-> I["Pseudoreplication"]
    A -. "Không dùng event rows như samples" .-> I
~~~

Thứ tự hợp lý là **thiết kế đơn vị → tái dựng outcome ở đúng grain → QA → phân tích thống kê**. Cách làm ngược, “cứ gọi t-test trên cột `duration_minutes` có sẵn rồi xem p-value”, là nguồn sai lầm rất khó phát hiện qua biểu đồ đẹp.

## 4. Grain và khóa của ba bảng nguồn

### 4.1. Bảng assignments: một user một variant

| user_id | variant | user mean định sẵn (phút) | Requests dự kiến |
|---|---|---:|---:|
| U01 | A | 20 | 2 |
| U02 | A | 21 | 2 |
| U03 | A | 22 | 2 |
| U04 | A | 23 | 2 |
| U05 | A | 24 | 2 |
| U06 | A | 25 | 2 |
| U07 | B | 16 | 2 |
| U08 | B | 17 | 2 |
| U09 | B | 18 | 2 |
| U10 | B | 19 | 2 |
| U11 | B | 20 | 2 |
| U12 | B | 21 | 2 |
| **Tổng** | **6 A + 6 B** | **12 user means** | **24** |

Cột “user mean định sẵn” chỉ là **quy tắc sinh dữ liệu** mà người học được phép xem để kiểm toán; analyst thực tế phải **tính ra từ các request durations**.

### 4.2. Bảng requests: một request, một người sở hữu

Một request có:

- `request_id` duy nhất.
- `user_id` tham chiếu một user hợp lệ.
- `requested_at` là timestamp có timezone.
- Một request của user U01 có thể là `REQ-01-1` và `REQ-01-2`.

Một user có **hai requests**, vì vậy join `requests → assignments` là **many-to-one**, không phải one-to-one.

### 4.3. Bảng events: hai event cho mỗi request

Mỗi request trong mô phỏng có:

- Một `request_created` tại `requested_at`.
- Một `request_completed` tại `requested_at + duration_minutes`.
- Một `event_id` duy nhất cho mỗi event row.

Số rows:

\[
12\ \mathrm{users}\times2\ \mathrm{requests/user}
\times2\ \mathrm{events/request}
=\boxed{48\ \mathrm{events}}.
\]

Tổng requests:

\[
12\times2=\boxed{24\ \mathrm{requests}}.
\]

**Dùng `COUNT(*)` của bảng events để tính “số người tham gia” là sai** ngay cả khi SQL/pandas trả số hợp lệ.

## 5. Outcome thời gian được tạo từ hai timestamp

Giả sử request U01-1 bắt đầu lúc 09:00, completed lúc 09:19 thì:

\[
duration_{\mathrm{minutes}}
=\frac{completed\_at-created\_at}{60\ \mathrm{seconds/minute}}
=\boxed{19\text{ phút}}.
\]

Cùng user U01 có request thứ hai dài **21 phút**, nên:

\[
\overline{duration}_{U01}=(19+21)/2
=\boxed{20\text{ phút}}.
\]

Trong case, hai request của user có durations **mean−1** và **mean+1**. Ví dụ:

| user_id | variant | Request 1 | Request 2 | Mean theo user |
|---|---|---:|---:|---:|
| U01 | A | 19 | 21 | 20 |
| U02 | A | 20 | 22 | 21 |
| U03 | A | 21 | 23 | 22 |
| U06 | A | 24 | 26 | 25 |
| U07 | B | 15 | 17 | 16 |
| U08 | B | 16 | 18 | 17 |
| U12 | B | 20 | 22 | 21 |

Tất cả durations trong bảng có đơn vị **phút**. Không coi elapsed time này tự động là **thời gian làm việc tích cực của nhân viên**: nó có thể bao gồm queue, chờ người dùng, chờ đối tác hoặc thời gian hệ thống. Cần metric contract nếu muốn nói về productivity.

### 5.1. Hai cột timestamp không tự cho biết cùng request

Nếu có 24 timestamps `created_at` và 24 timestamps `completed_at` nhưng sắp xếp **mỗi cột độc lập**, phép trừ theo vị trí dòng có thể ghép completion của request A vào creation của request B. Phải **join/pivot theo `request_id`** và kiểm mỗi cặp đúng business meaning.

Nếu request có retry/completion nhiều lần, không được chọn `min(completed_at)` chỉ vì tiện. Phải định nghĩa first completed, final completed, reopen hay một attempt với khóa `attempt_no`.

## 6. Biến định lượng, phân loại và thứ bậc

### 6.1. Không chọn test chỉ dựa trên dtype

| Mục tiêu | Outcome | Predictor/group | Ví dụ phép phân tích khả dĩ |
|---|---|---|---|
| Chênh **mean** thời gian giữa 2 nhóm độc lập | Numeric | Binary nominal A/B | Welch `ttest_ind` |
| Chênh **mean của cặp** trước–sau | Numeric | Paired timepoints | `ttest_rel` trên cặp hợp lệ |
| Khác vị trí/rank giữa hai nhóm độc lập | Numeric/ordinal | A/B | `mannwhitneyu` nếu estimand phù hợp |
| Thay đổi có hướng theo cặp | Numeric/ordinal | Before/after matched | `wilcoxon` cho paired differences |
| Tỷ lệ thành công theo nhóm | Binary | A/B | `fisher_exact` cho 2×2 nhỏ |
| Liên hệ tuyến tính giữa hai biến số | Numeric × numeric | Không nhất thiết group | `pearsonr` |
| Liên hệ đơn điệu/rank | Ordinal/numeric × ordinal/numeric | Không nhất thiết group | `spearmanr` |

Đây là **bản đồ hướng chọn hàm**, không thay kiểm giả định. Ví dụ `mannwhitneyu` không mặc nhiên là “kiểm median” khi phân phối có hình dạng khác nhau; `pearsonr` không chứng minh quan hệ nhân quả; `fisher_exact` với bảng tỷ lệ ghép cặp là không đúng thiết kế.

### 6.2. Outcome continuous nhưng bị censored

Nếu chỉ thu thập thời gian của request **đã completed**, còn những request chưa completed không có duration, việc bỏ pending có thể tạo **survivorship/selection bias**. Bài chính giả định **24 requests đều completed** để tập trung vào grain. Trong một bài toán thực có pending, cần xác định horizon, time-to-event, competing failures và cân nhắc survival analysis hoặc estimand phù hợp; không gọi `dropna(duration)` là chọn mẫu vô tư.

### 6.3. Vì sao giá trị 0 có thể hợp lệ?

- `duration_minutes=0`: có thể là xử lý tức thì hoặc lỗi độ phân giải timestamp, phải kiểm.
- `completed_flag=0`: thất bại/không completed theo policy, **khác missing**.
- `cost=0`: có thể hợp lệ nếu khoản chi không phát sinh.
- `NaN` của duration: chưa hoàn tất, thiếu timestamp hoặc nguồn lỗi, cần phân biệt.

Không thay mọi `NaN` bằng 0 rồi gửi SciPy. Việc này có thể làm mean giảm giả và thay đổi sample composition của nhóm.

## 7. Chọn population và điều kiện đưa vào mẫu

Một nghiên cứu nghiêm túc cần ghi:

1. **Ai đủ điều kiện?** Người dùng có hai yêu cầu completed trong đợt quan sát hư cấu.
2. **Ai không được đưa vào và vì sao?** Không có trong mô phỏng; ngoài đời phải kê số excluded và lý do.
3. **Tại mốc nào group label được khóa?** Trước requests, tại assignment cấp user.
4. **Một người có thể đổi nhóm giữa các request không?** Trong case **không**.
5. **Có nhiều người dùng cùng household/vendor không?** Không được mô tả trong case; ngoài đời cần kiểm cluster cao hơn.
6. **Có users không tạo request không?** Trong case **không**; ngoài đời có thể cần intention-to-treat trên mọi assigned users.
7. **Kết quả có đại diện cho toàn quần thể không?** Không tự suy; dữ liệu là 12 người được đặt sẵn.

**Điều kiện “có hai requests completed” là post-outcome selection nếu dùng để đánh giá một A/B thật**: nhóm B có thể làm số request và xác suất completed thay đổi, khiến chỉ phân tích users có completed requests dẫn tới bias. Trong bài này đó là **quy tắc dựng dataset mô tả**. Nếu triển khai thực nghiệm, estimand và denominator phải dựa trên assignment/eligibility được xác định trước, đồng thời báo không tham gia/không completed, tránh condition on post-treatment behavior.

## 8. Đường đi từ business question đến SciPy

~~~mermaid
flowchart TD
    A["Business question"] --> B["Estimand + outcome + unit"]
    B --> C["Assignment / pairing / cluster design"]
    C --> D["Xác định source table & grain"]
    D --> E["Kiểm IDs, join cardinality, time semantics"]
    E --> F["Aggregate đúng analysis unit"]
    F --> G["Kiểm numeric dtype, missing, finite, sample size"]
    G --> H{"Thiết kế quan sát?"}
    H --> I["2 nhóm user độc lập\nWelch / permutation"]
    H --> J["Cùng unit trước–sau\nttest_rel / paired methods"]
    H --> K["Bảng nhị phân\nFisher theo đúng denominator"]
    H --> L["Hai biến cùng row/unit\nPearson / Spearman"]
    I --> M["Effect + uncertainty + assumptions"]
    J --> M
    K --> M
    L --> M
    M --> N["Interpretation & data-quality report"]
~~~

**SciPy không biết gì về `user_id` hoặc randomization** khi nhận hai NumPy arrays. Nó chỉ tính trên các số đã đưa vào. Trách nhiệm giữ nguyên ý nghĩa dữ liệu nằm ở phần thiết kế và tiền xử lý pandas.

## 9. Quy tắc đặt tên và kiểm data contract

Nên tạo một **analysis-ready table** có đúng:

- `user_id`: duy nhất trên mỗi row.
- `variant`: A/B, một variant trên mỗi user.
- `user_mean_minutes`: số thực finite, non-negative.
- `n_requests`: số requests đã góp vào mean.
- `data_snapshot`: nếu làm với data thật, phải lưu as-of và định nghĩa.
- Thông tin eligibility, sampling, holdout và nguyên nhân missing nếu có.

Ví dụ:

~~~text
user_id  variant  n_requests  user_mean_minutes
U01      A        2           20.0
U02      A        2           21.0
...
U06      A        2           25.0
U07      B        2           16.0
...
U12      B        2           21.0
~~~

Một table có 12 hàng như trên là input **phù hợp với estimand user-average** của case, với điều kiện users đủ độc lập. Bảng 24 requests cũng có thể được dùng trong mô hình **mixed effects/GEE/cluster-robust** nếu mục tiêu là request-level nhưng phụ thuộc theo user được xử lý đúng; không nhất thiết luôn bỏ các request rows.

## 10. Tính tóm tắt của bộ case trước khi kiểm định

Sau khi tổng hợp đúng user:

| Nhóm | n_users | User means (phút) | Mean | Sample SD | Sample variance |
|---|---:|---|---:|---:|---:|
| **A** | **6** | 20, 21, 22, 23, 24, 25 | **22,5** | **≈1,871** | **3,5** |
| **B** | **6** | 16, 17, 18, 19, 20, 21 | **18,5** | **≈1,871** | **3,5** |

Chênh định nghĩa **B−A**:

\[
\widehat\Delta_{\mathrm{user}}
=\overline Y_B-\overline Y_A
=18,5-22,5=\boxed{-4,0\text{ phút}}.
\]

Giá trị âm nghĩa **trung bình theo user ở B nhanh hơn 4 phút trong bộ dữ liệu đã dựng**, không chứng minh B gây ra cải thiện. Trung bình toàn 12 user means là \((135+111)/12=\boxed{20,5}\) phút.

### 10.1. SD khác SE

**Sample SD** mô tả độ phân tán của **user means** trong một nhóm:

\[
s^2=\frac{\sum_i(y_i-\overline y)^2}{n-1}.
\]

A và B có \(s^2=3,5\), \(s\approx1,871\) phút. **SE của hiệu hai trung bình** nếu hai nhóm users độc lập và dùng Welch:

\[
SE(\overline Y_B-\overline Y_A)
=\sqrt{\frac{s_B^2}{n_B}+\frac{s_A^2}{n_A}}
=\sqrt{\frac{3,5}{6}+\frac{3,5}{6}}
=\boxed{1,0801\text{ phút}}.
\]

**SD** không phải **SE**. Không chia SD theo căn số events 48, vì đơn vị độc lập phân tích chính là user. SE phụ thuộc cả **thiết kế chọn mẫu/phụ thuộc**, không chỉ số dòng.

### 10.2. Kết quả Welch chỉ có ý nghĩa trong giả định cụ thể

Welch t-statistic:

\[
t=\frac{(\overline Y_B-\overline Y_A)-0}
{\sqrt{s_B^2/n_B+s_A^2/n_A}}
=\frac{-4}{1,0801}
\approx\boxed{-3,7033}.
\]

Vì hai nhóm có n=6 và sample variances bằng nhau trong case, Welch–Satterthwaite df = **10**. Dùng \(t_{0,975;\,10}\approx2,2281\), 95% interval xấp xỉ:

\[
-4\pm2,2281(1,0801)
\approx\boxed{[-6,407;\,-1,593]\text{ phút}}.
\]

Khoảng và p-value suy luận dựa trên **giả định về sampling, independence và phân phối/độ bền của test**. Với sáu users mỗi nhóm, **độ chắc chắn về assumptions thấp**; không biến phép tính trên 12 số hư cấu thành bằng chứng về hiệu quả sản phẩm thật.

## 11. Khi giả định độc lập bị vi phạm: con số “n=12 mỗi nhóm”

Hai requests per user có duration xấp xỉ mean±1. Nếu sai lầm chuyển thẳng **12 request durations của A và 12 của B** vào `ttest_ind` và giả định **24 requests độc lập**, ta vẫn tính được hiệu mean B−A =−4 phút, nhưng SE **không đúng thiết kế**.

Trong đúng case:

- Group A có 12 request durations, sample variance ≈**4,2727**.
- Group B có 12 request durations, sample variance ≈**4,2727**.
- SE naive =\(\sqrt{4,2727/12+4,2727/12}\approx\boxed{0,8439}\) phút.
- t naive ≈\(-4/0,8439=\boxed{-4,7401}\).

So với SE user-level **1,0801** và t **−3,7033**, t naive có độ lớn quá cao vì giả định n=12 independent mỗi nhóm. **Không phải mọi dataset có clusters đều tạo t naive lớn hơn**; hướng sai lệch còn phụ thuộc within-cluster correlation, group sizes và phân bố. Nhưng ở đây kết quả cho thấy vì sao chọn sai analysis unit có thể làm **độ tin cậy bị thổi phồng**.

**Không sửa bằng cách “randomly drop 1 request của mỗi user” khi estimand yêu cầu mean user**: cách đúng là tính per-user mean có rule rõ, hoặc dùng phương pháp thống kê biết rõ cấu trúc clustered requests.

## 12. Khi số request mỗi user không đều: estimand thay đổi

**Mini-case độc lập**, không cộng vào 12 users chính:

- User X có **một request** mất 10 phút.
- User Y có **ba requests** đều mất 30 phút.

Nếu lấy trung bình **trên requests**:

\[
\overline Y_{\mathrm{request}}
=\frac{10+30+30+30}{4}
=\boxed{25\text{ phút}}.
\]

Nếu lấy **user mean, rồi trung bình hai users trọng số bằng nhau**:

\[
\overline Y_{\mathrm{user}}
=\frac{10+30}{2}
=\boxed{20\text{ phút}}.
\]

Cả hai phép tính đều đúng cho **hai estimands khác nhau**. Sai là khi tính 25 nhưng gọi “thời gian trung bình mỗi người dùng”, hoặc tính 20 rồi mô tả “trung bình một yêu cầu bất kỳ”.

Một phân tích business phải quyết định trước muốn tối ưu **trải nghiệm người dùng điển hình** hay **tốc độ xử lý yêu cầu điển hình**; hai đại lượng có thể dẫn tới quyết định khác khi power users phát sinh nhiều giao dịch.

## 13. Kiểu dữ liệu và dạng bảng sau khi xác định unit

### 13.1. Dữ liệu long

~~~text
request_id  user_id  variant  duration_minutes
REQ-01-1    U01      A        19.0
REQ-01-2    U01      A        21.0
REQ-02-1    U02      A        20.0
REQ-02-2    U02      A        22.0
...
~~~

Dạng **long**: một hàng/request, tốt để tóm tắt distributions, model clustered data, kiểm outliers và counts. Chưa phải input trực tiếp cho **Welch user-level** nếu mỗi user có hai requests.

### 13.2. Dữ liệu unit-ready

~~~text
user_id  variant  n_requests  user_mean_minutes
U01      A        2           20.0
U02      A        2           21.0
U03      A        2           22.0
...
U12      B        2           21.0
~~~

Dạng **unit-ready**: mỗi row là một user. Đây là bảng thích hợp để tách hai nhóm và tạo mảng `a,b` cho Welch.

### 13.3. Dữ liệu paired-wide

~~~text
user_id  before_minutes  after_minutes
P01      25.0            22.0
P02      30.0            25.0
...
~~~

Dạng **wide một hàng/cặp** giúp đảm bảo `before[i]` và `after[i]` cùng user khi chuyển sang `ttest_rel`. Nếu hai Series được `.sort_values()` độc lập rồi `.to_numpy()`, mảng có thể mất pairing mà không có lỗi Python.

## 14. Câu hỏi kiểm định phải định nghĩa cả chiều hiệu số

Trước khi chuyển dữ liệu sang SciPy, ghi rõ:

\[
H_0:\mu_B-\mu_A=0,
\]

\[
H_1:\mu_B-\mu_A\ne0
\]

nếu mục tiêu **hai phía**.

Nếu có cơ sở chọn **một phía trước khi xem dữ liệu**, ví dụ “B làm giảm thời gian”, thì:

\[
H_1:\mu_B-\mu_A<0.
\]

Không nhìn thấy mean B thấp hơn A rồi đổi từ two-sided sang one-sided để nhận p nhỏ hơn. Ngay cả khi p-value thấp, câu hỏi **B có gây giảm duration?** còn đòi assignment, eligibility, attrition, adherence và interference được kiểm soát.

Trong ví dụ, ta cố tình gán IDs A/B theo thứ tự và durations tương ứng, **không mô phỏng một thử nghiệm randomization thực sự**. Chỉ nên đọc kết quả như **bài tập minh họa kỹ thuật**.

## 15. Notebook: tạo 12 users, 24 requests và 48 events bằng pandas

Các đoạn code từ mục 15 trở đi tạo bảng **trong bộ nhớ**, không kết nối hệ thống công ty, không cần CSV. Người học nên chạy tuần tự trong một notebook có **pandas, NumPy và SciPy**. Tất cả kết quả thời gian tính theo phút và thời gian sự kiện theo timestamp có timezone rõ.

### 15.1. Khai báo bảng assignment chỉ một row/user

~~~python
import numpy as np
import pandas as pd
from scipy import stats

user_ids = [
    f"U{i:02d}" for i in range(1, 13)
]

variants = ["A"]*6 + ["B"]*6

# Các mean đặt sẵn chỉ để SINH dữ liệu hư cấu.
oracle_means = [
    20, 21, 22, 23, 24, 25,  # A
    16, 17, 18, 19, 20, 21,  # B
]

assignments_oracle = pd.DataFrame({
    "user_id": user_ids,
    "variant": variants,
    "oracle_mean_minutes": oracle_means,
})

assert len(assignments_oracle) == 12
assert assignments_oracle["user_id"].is_unique
assert assignments_oracle["variant"].isin(
    ["A", "B"]
).all()

assert (
    assignments_oracle["variant"]
    .value_counts()
    .to_dict()
) == {"A": 6, "B": 6}

# Bảng có thể dùng khi phân tích: bỏ oracle target.
assignments = assignments_oracle[
    ["user_id", "variant"]
].copy()

assert assignments["user_id"].is_unique
~~~

**Vì sao cần tách `oracle_means`?** Chúng ta dùng mean đặt sẵn để sinh synthetic timestamps, nhưng analyst chỉ được **tái tính durations từ event records**. Nếu lấy `oracle_mean_minutes` làm input test rồi gọi đó là suy ra từ dữ liệu thực, người học sẽ bỏ qua công việc đo lường và QA.

### 15.2. Sinh request và hai sự kiện với ID độc lập

~~~python
base = pd.Timestamp(
    "2026-10-01T09:00:00+07:00"
)

request_rows = []
event_rows = []

for user_index, row in (
    assignments_oracle.reset_index(drop=True)
    .iterrows()
):
    user_id = row["user_id"]
    mu = float(row["oracle_mean_minutes"])

    for j, offset in enumerate((-1, +1), start=1):
        request_id = (
            f"REQ-{user_index+1:02d}-{j}"
        )

        created_at = (
            base
            + pd.Timedelta(
                days=2*user_index+j-1
            )
        )

        duration_minutes = mu+offset

        completed_at = (
            created_at
            + pd.Timedelta(
                minutes=duration_minutes
            )
        )

        request_rows.append({
            "request_id": request_id,
            "user_id": user_id,
            "requested_at": created_at,
        })

        event_rows.append({
            "event_id": (
                f"EV-{len(event_rows)+1:03d}"
            ),
            "request_id": request_id,
            "event_name": "request_created",
            "occurred_at": created_at,
        })

        event_rows.append({
            "event_id": (
                f"EV-{len(event_rows)+1:03d}"
            ),
            "request_id": request_id,
            "event_name": "request_completed",
            "occurred_at": completed_at,
        })

requests = pd.DataFrame(request_rows)
events = pd.DataFrame(event_rows)

assert len(requests) == 24
assert len(events) == 48
assert requests["request_id"].is_unique
assert events["event_id"].is_unique

assert requests["user_id"].nunique() == 12
assert events["request_id"].nunique() == 24
~~~

**Tại sao chọn ngày 01–24/10/2026?** Để các timestamps nằm trong một đợt theo dõi mô phỏng có thứ tự rõ. Không nên dùng `.dt.day` hay vị trí row làm ID; trong thực tế request IDs và event IDs do hệ thống sinh, có thể đến không theo thứ tự thời gian.

### 15.3. Đối soát số liệu theo grain

~~~python
events_per_request = (
    events.groupby("request_id")
    .size()
)

requests_per_user = (
    requests.groupby("user_id")
    .size()
)

assert events_per_request.eq(2).all()
assert requests_per_user.eq(2).all()

assert (
    events["event_name"]
    .value_counts()
    .to_dict()
) == {
    "request_created": 24,
    "request_completed": 24,
}

print(
    "users:", assignments["user_id"].nunique(),
    "requests:", requests["request_id"].nunique(),
    "events:", len(events),
)
~~~

Expected output về số lượng: **users=12, requests=24, events=48**. Đừng nhận thấy events=48 rồi “nâng n của t-test lên 48” mà chưa kiểm grain.

## 16. Kiểm event trước khi tính duration

### 16.1. Một request có đúng một created và một completed

~~~python
assert events["event_id"].notna().all()
assert events["request_id"].notna().all()
assert events["occurred_at"].notna().all()

assert events["event_name"].isin([
    "request_created",
    "request_completed",
]).all()

assert not events.duplicated([
    "request_id", "event_name"
]).any()

assert set(events["request_id"]) == set(
    requests["request_id"]
)

assert events["occurred_at"].dt.tz is not None
~~~

Trong dữ liệu thật, **một request có thể có retries/reopened/failed/partial events**; quy tắc “một created, một completed” chỉ là contract của case. Nếu có 2 completed event rows do message retry, cần `event_id` idempotency và business state semantics trước khi quyết định có một hay nhiều episode.

### 16.2. Pivot bằng khóa nghiệp vụ, không căn theo row position

~~~python
wide_events = events.pivot(
    index="request_id",
    columns="event_name",
    values="occurred_at",
)

assert set(wide_events.columns) == {
    "request_created",
    "request_completed",
}

assert len(wide_events) == 24
assert not wide_events.isna().any().any()

duration_series = (
    wide_events["request_completed"]
    - wide_events["request_created"]
).dt.total_seconds()/60.0

assert duration_series.notna().all()
assert duration_series.ge(0).all()

request_measurements = (
    duration_series
    .rename("duration_minutes")
    .reset_index()
)

assert request_measurements["request_id"].is_unique
assert len(request_measurements) == 24
~~~

`.pivot()` **thất bại khi một request có nhiều giá trị cho cùng event_name**, giúp lộ dữ liệu cần xét. Ngược lại, dùng `pivot_table(aggfunc="first")` trước QA có thể **giấu duplicates** bằng cách lấy hàng đầu tiên tùy ý.

### 16.3. Ghép request metadata theo cardinality đúng

~~~python
requests_with_duration = requests.merge(
    request_measurements,
    on="request_id",
    how="left",
    validate="one_to_one",
    indicator=True,
)

assert requests_with_duration[
    "_merge"
].eq("both").all()

requests_with_duration = (
    requests_with_duration.drop(
        columns="_merge"
    )
)

assert len(requests_with_duration) == 24

assert np.isfinite(
    requests_with_duration[
        "duration_minutes"
    ].to_numpy(dtype=float)
).all()
~~~

Nếu `validate="one_to_one"` báo lỗi, không tắt validation chỉ để query chạy. Phải kiểm **duplicated request IDs** hoặc join keys sai. Nếu merge làm 24 requests thành 48 rows, `duration_minutes` có thể bị đếm đôi khi tổng hợp.

## 17. Gắn variant theo user nhưng không nhân bản group assignment

### 17.1. Join many-to-one vào requests

~~~python
request_level = requests_with_duration.merge(
    assignments,
    on="user_id",
    how="left",
    validate="many_to_one",
    indicator=True,
)

assert len(request_level) == 24

assert request_level[
    "_merge"
].eq("both").all()

request_level = request_level.drop(
    columns="_merge"
)

assert request_level["variant"].isin(
    ["A", "B"]
).all()

assert request_level[
    ["request_id", "user_id"]
].duplicated().sum() == 0

assert request_level["duration_minutes"].ge(
    0
).all()
~~~

**Tại sao many-to-one?** Mỗi request thuộc một user; một user có nhiều requests. Bảng assignments phải có đúng một variant trên mỗi user. Nếu assignments có hai rows/user, một `merge()` có thể nhân bản request rows thành dữ liệu giả mà không có exception nếu không dùng `validate`.

### 17.2. Biến phân nhóm phải được xác lập trước outcome

Trong case, variant gắn ở bảng assignments, có trước hai requests. Trong A/B thật, phải có `assigned_at` và `assignment_version` để kiểm các events chỉ diễn ra **sau assignment** khi protocol đòi hỏi. Nếu variant được suy từ việc user **đã completed nhanh**, label bị phụ thuộc outcome và so sánh là vô nghĩa.

Ngoài ra, nếu một người bị **cross-over** giữa A và B, việc chỉ dùng `mode(variant)` để gán họ vào một nhóm có thể che protocol deviation; cần phân tích theo assignment gốc (ITT) hoặc thiết kế cross-over có paired/carryover rules.

## 18. Tạo đúng unit-ready table cho SciPy

### 18.1. Tổng hợp mean trong từng user

~~~python
user_level = (
    request_level.groupby(
        ["user_id", "variant"],
        as_index=False,
    )
    .agg(
        n_requests=(
            "request_id", "nunique"
        ),
        user_mean_minutes=(
            "duration_minutes", "mean"
        ),
        user_median_minutes=(
            "duration_minutes", "median"
        ),
    )
    .sort_values("user_id")
    .reset_index(drop=True)
)

assert len(user_level) == 12
assert user_level["user_id"].is_unique
assert user_level["n_requests"].eq(2).all()

assert set(user_level["variant"]) == {"A", "B"}

assert user_level["user_mean_minutes"].notna().all()
assert np.isfinite(
    user_level[
        "user_mean_minutes"
    ].to_numpy(dtype=float)
).all()

print(user_level.to_string(index=False))
~~~

Tổng hợp theo `(user_id, variant)` đảm bảo một mean/user ở đúng nhóm. Tuy nhiên, trong production, nên kiểm `user_id → variant` là **functional dependency** trước khi group, không để một user có hai variants rồi tạo hai hàng giả như hai người.

### 18.2. Kiểm bảng mean đã tái dựng trùng case specification

~~~python
a_users = user_level.loc[
    user_level["variant"].eq("A")
].sort_values("user_id")

b_users = user_level.loc[
    user_level["variant"].eq("B")
].sort_values("user_id")

a = a_users[
    "user_mean_minutes"
].to_numpy(dtype=float)

b = b_users[
    "user_mean_minutes"
].to_numpy(dtype=float)

assert a.shape == (6,)
assert b.shape == (6,)

assert np.array_equal(
    a,
    np.array(
        [20, 21, 22, 23, 24, 25],
        dtype=float,
    ),
)

assert np.array_equal(
    b,
    np.array(
        [16, 17, 18, 19, 20, 21],
        dtype=float,
    ),
)

assert np.isclose(a.mean(), 22.5)
assert np.isclose(b.mean(), 18.5)
assert np.isclose(
    b.mean()-a.mean(), -4.0,
)
~~~

Từ bước này, hai mảng `a,b` là **sáu user means mỗi nhóm**, không phải request events. Đó là input thích hợp cho **Welch ở cấp user nếu các users độc lập và thiết kế sampling phù hợp**.

## 19. Kiểm kiểu, missing và finite trước khi gọi scipy.stats

### 19.1. Không để SciPy vô tình nhận dtype object/string

~~~python
numeric = pd.to_numeric(
    user_level["user_mean_minutes"],
    errors="raise",
)

assert pd.api.types.is_numeric_dtype(
    numeric
)

assert numeric.notna().all()

values = numeric.to_numpy(
    dtype=np.float64
)

assert values.shape == (12,)
assert np.isfinite(values).all()
~~~

`errors="raise"` giúp lộ chuỗi không chuyển được, ví dụ `"n/a"`, `"20 minutes"` hoặc ký tự phân cách thập phân không nhất quán. Dùng `errors="coerce"` có thể hữu ích để **audit các rows lỗi**, nhưng nếu ngay sau đó dùng `.dropna()` không ghi số lượng excluded, phân tích có thể bị bias.

### 19.2. Phân biệt NaN/None/inf

~~~python
bad_example = pd.Series(
    [18.0, None, np.nan, np.inf, -np.inf]
)

is_missing = bad_example.isna()
is_finite = np.isfinite(
    bad_example.to_numpy(dtype=float)
)

assert is_missing.sum() == 2
assert is_finite.sum() == 1
~~~

**NaN** là giá trị thiếu, **inf** là giá trị vô cực/không hữu hạn, **0** là số hợp lệ có nghĩa tùy metric. Mặc định một số SciPy functions có `nan_policy="propagate"` hoặc cách xử lý đặc thù; không có hàm nào biết liệu NaN là **chưa hoàn tất, không quan sát hay lỗi ETL**.

Nếu quyết định bỏ missing, phải báo **n ban đầu, n loại, lý do, và khả năng missingness liên quan outcome/variant**. Với paired data, luôn drop theo **cặp**, không loại riêng từng mảng rồi căn theo vị trí.

### 19.3. Một hàm kiểm array đầu vào

~~~python
def strict_numeric_array(series, name):
    numeric = pd.to_numeric(
        series, errors="raise"
    )

    array = numeric.to_numpy(
        dtype=np.float64
    )

    if array.ndim != 1:
        raise ValueError(
            f"{name}: expected a 1D array"
        )

    if array.size < 2:
        raise ValueError(
            f"{name}: need at least 2 values"
        )

    if not np.isfinite(array).all():
        raise ValueError(
            f"{name}: non-finite values"
        )

    return array


a = strict_numeric_array(
    a_users["user_mean_minutes"], "A"
)

b = strict_numeric_array(
    b_users["user_mean_minutes"], "B"
)

assert a.size == 6
assert b.size == 6
~~~

Đây là **hàng rào kỹ thuật**, không kiểm được independence, sampling protocol hoặc causality. Trước khi viết một hàm dùng chung cho mọi outcome, cần biết 0, missing, negative values và unit có hợp lệ cho metric không.

## 20. Welch t-test trên 12 user-level observations

### 20.1. Gọi SciPy với thứ tự mang nghĩa rõ

~~~python
welch = stats.ttest_ind(
    b,
    a,
    equal_var=False,
    alternative="two-sided",
)

mean_difference_B_minus_A = (
    float(b.mean()-a.mean())
)

assert np.isclose(
    mean_difference_B_minus_A, -4.0
)

assert np.isclose(
    float(welch.statistic),
    -3.7032803990902057,
    atol=1e-10,
)

print(
    "B minus A (minutes):",
    mean_difference_B_minus_A,
)

print(
    "Welch t-statistic:",
    float(welch.statistic),
)

print(
    "Welch p-value:",
    float(welch.pvalue),
)
~~~

**Thứ tự arrays có ý nghĩa:** `ttest_ind(b,a)` cho statistic có dấu theo **mean(b)−mean(a)**. Nếu đổi `ttest_ind(a,b)`, p-value two-sided thường không đổi nhưng t-statistic **đổi dấu**; báo effect không nhất quán sẽ khiến người đọc hiểu ngược “B nhanh/chậm”.

### 20.2. Tính standard error và Welch degrees of freedom bằng tay

~~~python
n_a, n_b = len(a), len(b)

var_a = float(np.var(a, ddof=1))
var_b = float(np.var(b, ddof=1))

se = np.sqrt(
    var_b/n_b + var_a/n_a
)

numerator_df = (
    var_b/n_b + var_a/n_a
)**2

denominator_df = (
    (var_b/n_b)**2/(n_b-1)
    + (var_a/n_a)**2/(n_a-1)
)

welch_df = (
    numerator_df/denominator_df
)

t_manual = (
    mean_difference_B_minus_A/se
)

assert np.isclose(var_a, 3.5)
assert np.isclose(var_b, 3.5)

assert np.isclose(
    se, 1.0801234497346435
)

assert np.isclose(
    welch_df, 10.0
)

assert np.isclose(
    t_manual,
    float(welch.statistic),
)
~~~

Dùng `ddof=1` cho **sample variance**, không phải population variance. Với hai nhóm n nhỏ, ước lượng var có bất định đáng kể; không dùng một p-value như bằng chứng mạnh về khả năng áp dụng cho mọi user ngoài sample.

### 20.3. 95% interval cho B−A theo Welch

~~~python
alpha = 0.05

t_critical = stats.t.ppf(
    1-alpha/2,
    df=welch_df,
)

ci_low = (
    mean_difference_B_minus_A
    - t_critical*se
)

ci_high = (
    mean_difference_B_minus_A
    + t_critical*se
)

assert np.isclose(
    ci_low,
    -6.406665023272158,
    atol=1e-7,
)

assert np.isclose(
    ci_high,
    -1.5933349767278426,
    atol=1e-7,
)

print(
    f"95% Welch CI for B-A: "
    f"[{ci_low:.3f}, {ci_high:.3f}] minutes"
)
~~~

Khoảng xấp xỉ **[−6,407; −1,593] phút** mô tả uncertainty theo **mô hình lấy mẫu/độc lập/assumptions** của Welch. Không nói “95% xác suất hiệu quả thật nằm trong khoảng này” theo frequentist interpretation; cũng không suy ra nhân quả từ nonzero interval trong dữ liệu được gán cố định/hư cấu.

### 20.4. Về p-value và effect

- Effect quan sát = **−4 phút** user mean của B so A.
- SE = **1,080 phút**, t≈**−3,703**, df=**10**.
- P-value từ SciPy đo mức bất thường của statistic dưới \(H_0\) và assumptions, **không phải xác suất \(H_0\) đúng**.
- Không được biến mean difference thành “B giảm **4 phút do quy trình mới**” khi chưa có randomization/counterfactual.
- Một chênh 4 phút có đáng để triển khai không còn phụ thuộc baseline duration, năng lực/chi phí, chất lượng phục vụ và nhóm nào bị ảnh hưởng.
- CI cho hiệu trung bình user không tương đương prediction interval cho thời gian của **một user mới**.

## 21. Permutation test: hoán đổi nhãn ở đúng cấp user

Nếu thiết kế cho phép **exchangeability** của nhãn nhóm ở cấp user theo null, có thể kiểm phân bố giả thuyết của mean difference bằng hoán đổi nhãn users. Với 12 users chia 6/6 có:

\[
\binom{12}{6}
=\boxed{924}
\]

cách chia nhãn vị trí (các user IDs là đơn vị phân biệt, dù một số giá trị bằng nhau).

### 21.1. SciPy permutation_test

~~~python
def difference_in_means(x, y):
    return float(
        np.mean(x)-np.mean(y)
    )


permutation = stats.permutation_test(
    (b, a),
    statistic=difference_in_means,
    permutation_type="independent",
    n_resamples=np.inf,
    alternative="two-sided",
    vectorized=False,
)

assert np.isclose(
    permutation.statistic, -4.0
)

assert np.isclose(
    permutation.pvalue,
    10/924,
    atol=1e-12,
)

print(
    "Exact user-label permutation p-value:",
    float(permutation.pvalue),
)
~~~

Ở đúng bộ số dựng này, phép hoán đổi nhãn 12 user units cho two-sided p-value **10/924≈0,01082** (theo quy tắc đếm hai phía tương ứng của SciPy). **Đây không phải p-value từ một randomized trial thực.** Hoán đổi nhãn có ý nghĩa như randomization test chỉ khi cách gán nhãn thật tương thích với tập phép hoán đổi; trong một nghiên cứu quan sát, cần điều kiện phân phối/exchangeability khác để diễn giải.

### 21.2. Tuyệt đối không hoán đổi 24 request labels độc lập

Hai requests của cùng user thuộc **cùng variant assignment**. Nếu permutation riêng từng request, nhiều phép hoán đổi sẽ đặt request1 của user vào A và request2 vào B — một trường hợp **không thể xảy ra** dưới thiết kế assignment cấp user. P-value từ một null distribution như vậy không phù hợp.

Tương tự, nếu randomization ở cấp **vendor/household**, phải hoán đổi toàn bộ cluster tại assignment unit đó, không từng user nhỏ hơn. Khi sample clusters quá ít, randomization inference cũng có giới hạn và cần báo rõ.

### 21.3. Sự khác biệt với Welch

- Welch dùng statistic t và phân bố tham chiếu t với assumptions về độc lập và đặc tính phân phối/sample.
- Permutation dùng phân bố null qua nhãn được hoán đổi; trong thiết kế randomized phù hợp, có thể có diễn giải dựa trên randomization.
- Hai p-values không nhất thiết giống nhau vì cách tạo null distribution khác.
- Permutation không tự chữa **confounding, selection bias hay repeated measures** khi unit/assignment được xác định sai.
- Với n nhỏ, kết quả có tính rời rạc và cần chú ý quy tắc two-sided/ties.
- Luôn báo **effect + CI + assumptions**; không chỉ p-value.

## 22. Demonstration: t-test sai trên 24 request durations

Mục này cố ý tính **một phép làm sai**, để giải thích nguy cơ. Không dùng kết quả làm inference chính.

~~~python
request_a = request_level.loc[
    request_level["variant"].eq("A"),
    "duration_minutes",
].to_numpy(dtype=float)

request_b = request_level.loc[
    request_level["variant"].eq("B"),
    "duration_minutes",
].to_numpy(dtype=float)

assert request_a.size == 12
assert request_b.size == 12

bad_welch = stats.ttest_ind(
    request_b,
    request_a,
    equal_var=False,
)

bad_se = np.sqrt(
    np.var(request_b, ddof=1)/len(request_b)
    + np.var(request_a, ddof=1)/len(request_a)
)

assert np.isclose(
    bad_se,
    0.8438727464026861,
    atol=1e-10,
)

assert np.isclose(
    bad_welch.statistic,
    -4.740051171283173,
    atol=1e-9,
)

print(
    "Incorrect request-independent SE:",
    bad_se,
    "vs correct user-level SE:",
    se,
)
~~~

Điều cần ghi vào báo cáo:

> “Phép Welch trên **24 request rows** giả định các requests độc lập nên không phù hợp với assignment ở cấp user. Kết quả chính được tính trên **12 user means**, sáu mỗi nhóm. Nếu estimand cần giữ request-level observations, phải dùng phương pháp xử lý clustering/phụ thuộc và nêu giả định cụ thể.”

**Không chỉ sửa bằng `equal_var=False`.** Welch giải quyết giả định **phương sai hai nhóm không nhất thiết bằng nhau**, **không giải quyết correlation giữa hai requests của cùng user**.

## 23. Một mini-case độc lập: phép kiểm định trước–sau phải ghép cặp

Giả sử có **8 người**, mỗi người được đo một lần **trước** và một lần **sau** một thay đổi giả định. Dataset này **không liên quan tới 12 users/24 requests chính**, và không dùng để tuyên bố thay đổi gây ra kết quả.

| user_id | Before (phút) | After (phút) | Difference after−before |
|---|---:|---:|---:|
| P01 | 25 | 22 | −3 |
| P02 | 30 | 25 | −5 |
| P03 | 20 | 19 | −1 |
| P04 | 24 | 21 | −3 |
| P05 | 27 | 25 | −2 |
| P06 | 32 | 28 | −4 |
| P07 | 28 | 24 | −4 |
| P08 | 26 | 25 | −1 |

Các differences:

\[
d=(-3,-5,-1,-3,-2,-4,-4,-1),
\qquad \bar d=\boxed{-2,875}.
\]

Nếu hypothesis là **mean paired difference=0**, dùng `ttest_rel(after,before)`, không `ttest_ind(after,before)`.

### 23.1. Bảng long → paired-wide theo user_id

~~~python
paired_rows = []

paired_before = [
    25, 30, 20, 24, 27, 32, 28, 26
]

paired_after = [
    22, 25, 19, 21, 25, 28, 24, 25
]

for i, (before, after) in enumerate(
    zip(paired_before, paired_after),
    start=1,
):
    key = f"P{i:02d}"

    paired_rows.extend([
        {
            "user_id": key,
            "period": "before",
            "minutes": before,
        },
        {
            "user_id": key,
            "period": "after",
            "minutes": after,
        },
    ])

paired_long = pd.DataFrame(paired_rows)

assert len(paired_long) == 16
assert not paired_long.duplicated(
    ["user_id", "period"]
).any()

paired_wide = paired_long.pivot(
    index="user_id",
    columns="period",
    values="minutes",
)

paired_wide = (
    paired_wide[["before", "after"]]
    .sort_index()
)

assert len(paired_wide) == 8
assert paired_wide.notna().all().all()
~~~

Nếu một user thiếu after measurement, `.dropna()` **trên paired-wide** sẽ loại **nguyên cặp**, không chỉ after. Nhưng nếu missing vì người bỏ giữa chừng hoặc không đáp ứng, paired complete-case analysis có thể có attrition bias; không xem xóa cặp là giải pháp cho nhân quả.

### 23.2. ttest_rel và confidence interval cho mean difference

~~~python
before = paired_wide[
    "before"
].to_numpy(dtype=float)

after = paired_wide[
    "after"
].to_numpy(dtype=float)

difference = after-before

assert len(difference) == 8

assert np.array_equal(
    difference,
    np.array([
        -3, -5, -1, -3, -2, -4, -4, -1
    ]),
)

paired_test = stats.ttest_rel(
    after,
    before,
    alternative="two-sided",
)

mean_paired_diff = float(
    difference.mean()
)

paired_var = float(
    difference.var(ddof=1)
)

paired_se = float(
    difference.std(ddof=1)
    / np.sqrt(len(difference))
)

paired_df = len(difference)-1

paired_critical = stats.t.ppf(
    .975,
    df=paired_df,
)

paired_interval = (
    mean_paired_diff-paired_critical*paired_se,
    mean_paired_diff+paired_critical*paired_se,
)

assert np.isclose(
    mean_paired_diff, -2.875
)

assert np.isclose(
    paired_var, 2.125
)

assert np.isclose(
    paired_test.statistic,
    -5.578319375835658,
)

assert np.allclose(
    paired_interval,
    [-4.093699443971256, -1.656300556028744],
    atol=1e-7,
)

print(
    "Paired after-before:", mean_paired_diff,
    "95% CI:", paired_interval,
)
~~~

**Paired t-test kiểm mean của differences**, không kiểm median mặc định. Các assumptions liên quan **các cặp độc lập với nhau** và phân phối differences/độ bền small-sample. Một thay đổi trước–sau thiếu đối chứng vẫn có thể phản ánh lịch, học hỏi, seasonality hoặc regression to the mean; không mặc định là tác động nhân quả.

### 23.3. Vì sao không được sắp xếp before/after độc lập?

Sai về nguyên tắc:

~~~python
# KHÔNG DÙNG để phân tích:
wrong_before = np.sort(before)
wrong_after = np.sort(after)

# Dữ liệu đầu vào vẫn cùng độ dài,
# nhưng cặp i thường KHÔNG còn cùng user_id.
# stats.ttest_rel(wrong_after, wrong_before) sẽ
# trả số mà không biết pairing đã bị phá hủy.
~~~

**Đúng:** tạo `paired_wide` bằng user ID, kiểm one-to-one cho mỗi user×period, rồi lấy hai cột **từ cùng một bảng** với cùng thứ tự dòng.

## 24. Những phép thay thế phổ biến và giới hạn của chúng

### 24.1. Mann–Whitney U không phải “t-test không cần nghĩ”

~~~python
mw = stats.mannwhitneyu(
    b,
    a,
    alternative="two-sided",
    method="auto",
)

print(
    "Mann-Whitney statistic:",
    mw.statistic,
    "p-value:",
    mw.pvalue,
)
~~~

Mann–Whitney đánh giá phân bố thứ bậc theo thiết kế hai nhóm độc lập; với các hình dạng phân phối khác nhau, không thể gọi một p-value bất kỳ là “kiểm median difference” mà không có assumptions bổ sung. Nghiên cứu chọn mean difference vẫn nên ưu tiên **Welch/robust mean methods** phù hợp với estimand. Với ties/n nhỏ, chọn exact/asymptotic method cần chú ý SciPy xử lý ties ra sao.

### 24.2. Wilcoxon signed-rank cho paired differences

~~~python
signed_rank = stats.wilcoxon(
    difference,
    alternative="two-sided",
    zero_method="wilcox",
    method="auto",
)

print(
    "Wilcoxon signed-rank statistic:",
    signed_rank.statistic,
)
~~~

Wilcoxon signed-rank có giả định về distribution của **paired differences**, đặc biệt tính đối xứng khi diễn giải kiểm “center=0”; nó không luôn là kiểm median difference không điều kiện. Zero differences/ties cần được xử lý rõ. Nếu chỉ muốn kiểm dấu biến đổi và ít giả định hơn, có thể xem **sign test** (ví dụ phân phối nhị thức của signs) với power tradeoff.

### 24.3. Không chọn phương pháp sau khi nhìn p-values

Sai: chạy Welch, Mann–Whitney, permutation, Wilcoxon, bootstrap và chỉ báo phương pháp cho p nhỏ nhất. Đây là **multiple testing/model selection bias**. Chọn estimand, design và analysis plan trước; các phương pháp còn lại có thể là **sensitivity analyses**, phải công bố cùng kết quả và lý do.

## 25. Mini-case nhị phân độc lập: khi nào dùng Fisher exact?

**Tình huống phụ**, không liên quan 24 completed requests chính. Giả sử **12 user units độc lập**, 6 trong mỗi nhóm, outcome là **có ít nhất một yêu cầu được hoàn tất trong cửa sổ theo dõi**.

| Nhóm | Completed=yes | Completed=no | Tổng users |
|---|---:|---:|---:|
| **A** | 3 | 3 | 6 |
| **B** | 5 | 1 | 6 |

Tỷ lệ quan sát theo user: A \(3/6=\boxed{50\%}\), B \(5/6\approx\boxed{83,33\%}\), chênh B−A ≈**+33,33 điểm phần trăm**.

### 25.1. SciPy Fisher exact trên bảng 2×2 số đếm

~~~python
# Đặt B hàng trước, A hàng sau;
# cột thứ nhất success, thứ hai failure.
table = np.array([
    [5, 1],  # B
    [3, 3],  # A
], dtype=int)

assert table.shape == (2, 2)
assert table.sum() == 12
assert table.sum(axis=1).tolist() == [6, 6]

fisher = stats.fisher_exact(
    table,
    alternative="two-sided",
)

assert np.isclose(
    fisher.statistic, 5.0
)

print(
    "Fisher odds ratio:",
    fisher.statistic,
    "p-value:",
    fisher.pvalue,
)
~~~

`fisher_exact` cần **cell counts**, không phải bảng tỷ lệ [0,83; 0,17]. Trong bảng 2×2 này, sample odds ratio mô tả thứ tự hàng/cột đã chọn và bằng \( (5×3)/(1×3)=\boxed{5}\). Odds ratio **không phải risk ratio**: risk ratio B/A là \((5/6)/(3/6)=\boxed{1,667}\).

**Nếu outcomes được đo trước–sau trên cùng users**, bảng 2×2 là **paired binary**, không dùng Fisher độc lập như trên; cần McNemar/discordant-pair test và design phù hợp. Nếu dữ liệu binary ở request-level với nhiều requests/user, lại phải giải quyết clustering/estimand.

### 25.2. Vì sao không dùng t-test cho mọi boolean?

Một biến 0/1 có mean bằng proportion, nhưng **mô hình nhị thức, cỡ mẫu nhỏ, clustering và boundary** làm suy luận khác so với mean of continuous measurements. T-test trên cột 0/1 không tự mang nghĩa đúng của odds ratio, exact sampling hoặc confidence interval cho proportion. Chọn phép kiểm theo **question, unit và sampling**, không theo việc pandas có thể ép boolean thành integer.

## 26. Hai biến numeric cùng đơn vị quan sát: Pearson và Spearman

Để tính tương quan, mỗi hàng phải cung cấp **hai giá trị đo trên cùng user**. Ví dụ thêm biến giả định `tenure_days` cho đúng 12 người dùng trong bộ case chính, không cần tạo thêm users.

### 26.1. Join đúng khóa và dùng cùng hàng cho x/y

~~~python
tenure_metadata = pd.DataFrame({
    "user_id": [
        f"U{i:02d}" for i in range(1, 13)
    ],
    "tenure_days": [
        30, 60, 90, 120, 150, 180,
        35, 65, 95, 125, 155, 185,
    ],
})

correlation_table = user_level.merge(
    tenure_metadata,
    on="user_id",
    how="inner",
    validate="one_to_one",
)

assert len(correlation_table) == 12

x = correlation_table[
    "tenure_days"
].to_numpy(dtype=float)

y = correlation_table[
    "user_mean_minutes"
].to_numpy(dtype=float)

assert x.shape == y.shape == (12,)
assert np.isfinite(x).all()
assert np.isfinite(y).all()

pearson = stats.pearsonr(x, y)
spearman = stats.spearmanr(x, y)

print(
    "Pearson r:", pearson.statistic,
    "Spearman rho:", spearman.statistic,
)
~~~

Nếu tách `tenure_days.sort_values()` và `user_mean_minutes.sort_values()` thành hai arrays độc lập, sẽ ghép người **theo vị trí chứ không theo ID**, tạo tương quan giả ngay cả khi hàm SciPy không báo lỗi.

### 26.2. Phân biệt ý nghĩa hai hệ số

- **Pearson r** là association tuyến tính, có thể nhạy outliers và giả định khi kiểm p.
- **Spearman rho** là association dựa trên ranks, hữu ích với quan hệ đơn điệu, có xử lý ties và giới hạn sample nhỏ.
- Cả hai không tự điều chỉnh `variant` hoặc confounders. Trong ví dụ này tenure tăng có chủ đích theo user index trong từng nhóm, nên correlation có thể phản ánh **nhóm/thiết kế synthetic** chứ không phải mối quan hệ thật giữa tenure và duration.
- Correlation **không chứng minh** tenure khiến xử lý nhanh/chậm.
- Nếu tất cả values ở một cột giống nhau, correlation **không xác định**; phải kiểm variability trước.
- Nếu nhiều observations/user thay vì một row/user, cần model lặp/hierarchical nếu muốn inference.

## 27. Xây bảng báo cáo có thể kiểm toán

Một kết quả thống kê hữu ích không chỉ ghi `p<0.05`. Nên công bố:

| Trường báo cáo | Kết quả hoặc yêu cầu cho case chính |
|---|---|
| Business question | Mean duration theo user A vs B |
| Unit | **12 users** (không 24 requests/48 events) |
| Outcome unit | Phút/yêu cầu, trung bình mỗi user |
| Assignment level | User, nhãn A/B mô phỏng, **không chứng minh randomization** |
| n | A=6 users, B=6 users; 2 requests/user |
| Means | A=22,5; B=18,5 phút |
| Effect direction | \(\overline Y_B-\overline Y_A=-4,0\) phút |
| Sample SD | A/B≈1,871 phút |
| SE | Welch≈1,080 phút |
| t/df | t≈−3,703; df=10 |
| 95% CI Welch | **[−6,407; −1,593] phút** |
| p-value | Lấy từ SciPy; không xem là causal proof |
| Exact permutation | 10/924≈0,01082 nếu user-label exchangeability thích hợp |
| Key QA | 48 events→24 requests→12 users, không duplicate |
| Missing | Không có trong case, nhưng production cần audit |
| Scope | Dữ liệu giả định, không đại diện tất cả users |
| Causal caveat | Chưa có randomized design/eligibility/attrition audit |
| Decision guardrails | Quality, fraud, complaints, cost, user experience |

**Một câu kết phù hợp:** “Trong bộ mô phỏng, mean request duration theo user ở B thấp hơn A **4 phút**. Nếu coi sáu users mỗi nhóm là độc lập và giả định Welch phù hợp, CI cho B−A khoảng **[−6,41; −1,59] phút**. Các số này chỉ chứng minh quy trình tính thống kê từ dữ liệu dựng; không xác nhận B gây ra cải tiến hay kết quả sẽ áp dụng cho quần thể thật.”

## 28. Kiểm tra input contract có thể tái sử dụng

Trước một phép kiểm định SciPy, quy trình pandas nên đảm bảo:

~~~python
def audit_groups(unit_table, id_col,
                 group_col, value_col):
    required = {
        id_col, group_col, value_col
    }

    if not required.issubset(
        unit_table.columns
    ):
        raise ValueError(
            "Missing required analysis columns"
        )

    if unit_table[id_col].isna().any():
        raise ValueError(
            "Missing unit IDs"
        )

    if unit_table[id_col].duplicated().any():
        raise ValueError(
            "More than one row per analysis unit"
        )

    if unit_table[group_col].isna().any():
        raise ValueError(
            "Missing group assignment"
        )

    group_values = set(
        unit_table[group_col].unique()
    )

    if group_values != {"A", "B"}:
        raise ValueError(
            f"Unexpected group labels: {group_values}"
        )

    numeric = pd.to_numeric(
        unit_table[value_col],
        errors="raise",
    ).to_numpy(dtype=float)

    if not np.isfinite(numeric).all():
        raise ValueError(
            "Non-finite outcome"
        )

    counts = (
        unit_table.groupby(group_col)[id_col]
        .nunique()
    )

    if (counts < 2).any():
        raise ValueError(
            "Insufficient units per group"
        )

    return counts.to_dict()


audit_summary = audit_groups(
    user_level,
    id_col="user_id",
    group_col="variant",
    value_col="user_mean_minutes",
)

assert audit_summary == {
    "A": 6, "B": 6
}
~~~

Hàm này **chỉ áp cho independent A/B unit-ready table** của bài. Đừng dùng nguyên nó cho paired-wide (một row/user với hai outcomes), multi-arm experiments, cluster randomized trials hoặc survival outcomes. Cũng đừng coi `n>=2` nghĩa là có đủ power và assumptions đã được đáp ứng.

## 29. Phân biệt exploratory và confirmatory analysis

**Exploratory analysis** hữu ích để phát hiện:

- Durations skewed, outliers, missing.
- Số requests/user không đều.
- Tỷ lệ hoàn tất, eligibility thay đổi theo variant.
- Vùng/vender tạo clusters chưa được xử lý.
- Biến metric cần transform hay đổi estimand.
- Dữ liệu có timestamp hoặc unit conversion sai.

**Confirmatory analysis** cần:

1. Hypothesis và outcome/estimand xác định trước.
2. Unit/randomization/cluster được xác minh từ design.
3. Sample size/power và horizon đúng.
4. Inclusion/exclusion cùng nhóm control/treatment.
5. Statistic, test, correction và confidence level đã định.
6. Multiple-testing plan nếu có nhiều outcomes/segments.
7. Báo cả negative/null results, không chỉ kết quả tốt.
8. Phân biệt causal effect với association khi assignment không randomized.

Trong bộ 12 users dựng sẵn, có thể tính Welch/permutation để học thao tác. **Không gọi đó là confirmatory product experiment** vì thiếu random assignment, protocol và dữ liệu thật.

## 30. Dùng thống kê mô tả để phát hiện vấn đề trước kiểm định

Trước `ttest_ind`, nên nhìn phân bố **trên bảng đúng analysis unit**.

### 30.1. Thống kê mô tả theo user-level variant

~~~python
summary = (
    user_level.groupby("variant")[
        "user_mean_minutes"
    ]
    .agg(
        n_users="size",
        mean="mean",
        median="median",
        sd="std",
        min_value="min",
        max_value="max",
    )
)

assert summary.loc["A", "n_users"] == 6
assert summary.loc["B", "n_users"] == 6

assert np.isclose(
    summary.loc["A", "mean"], 22.5
)

assert np.isclose(
    summary.loc["B", "mean"], 18.5
)

assert np.isclose(
    summary.loc["A", "median"], 22.5
)

assert np.isclose(
    summary.loc["B", "median"], 18.5
)

print(summary.to_string())
~~~

Các giá trị n và summary ở đây được tính từ **12 unit-ready rows**. Một thống kê mô tả cũng phải có sample unit rõ; median duration trên requests và median của user mean durations không phải đại lượng giống nhau khi số request mỗi user khác nhau.

### 30.2. Boxplot/strip plot theo user, không trộn events

~~~python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(8, 4.6))

ax.boxplot(
    [a, b],
    tick_labels=["A", "B"],
)

ax.scatter(
    np.repeat(1.0, len(a)),
    a,
    alpha=.7,
)

ax.scatter(
    np.repeat(2.0, len(b)),
    b,
    alpha=.7,
)

ax.set_title(
    "User-level mean durations — dữ liệu giả định"
)
ax.set_ylabel("Phút/yêu cầu (mean theo user)")
ax.set_xlabel("Variant")
ax.grid(axis="y", alpha=.25)

plt.tight_layout()
plt.show()
~~~

**Lưu ý tương thích:** trong một số phiên bản matplotlib cũ, tên tham số của `boxplot` là `labels` thay vì `tick_labels`; có thể đổi tương ứng theo version. Kết quả thống kê không nên phụ thuộc vào việc một biểu đồ vẽ được hay không.

Có 6 điểm mỗi nhóm nên boxplot chỉ tóm tắt một sample rất nhỏ; **nên hiển thị điểm riêng lẻ**, không lấy boxplot đẹp làm bằng chứng normality.

### 30.3. Một kiểm tra lệch unit bằng cách đối chiếu tổng

~~~python
# Trong case, mỗi user đúng 2 requests,
# nên request mean và mean of user means trùng
# về GIÁ TRỊ. Điều đó KHÔNG khôi phục độc lập.

request_overall_mean = float(
    request_level[
        "duration_minutes"
    ].mean()
)

user_overall_mean = float(
    user_level[
        "user_mean_minutes"
    ].mean()
)

assert np.isclose(
    request_overall_mean, 20.5
)

assert np.isclose(
    user_overall_mean, 20.5
)

assert request_level.shape[0] == 24
assert user_level.shape[0] == 12
~~~

Đây là một bẫy: **mean đúng có thể che SE sai**. Khi mỗi user có số requests bằng nhau, trung bình trên request rows có thể trùng với trung bình user means, nhưng giả định độc lập cho sample size vẫn sai.

## 31. Một lệnh SciPy không tự kiểm paired, clustered, sampled hay causal

SciPy nhận những mảng số, không nhận thiết kế nghiên cứu. Ví dụ:

~~~python
# Hàm này không biết user_id, assignment,
# requests/user hay sampling design.
result = stats.ttest_ind(
    b,
    a,
    equal_var=False,
)
~~~

Người viết pipeline phải tự đảm bảo:

1. **Array A/B thuộc hai groups đúng tên.**
2. **Một giá trị đại diện cho đơn vị đã chọn.**
3. **Đơn vị của outcome đồng nhất** (phút, không trộn giây).
4. **Trạng thái missing/zero/inf rõ** và không drop tùy tiện.
5. **Không có group overlap/cross-over** trái protocol.
6. **Các units độc lập hoặc mô hình/test có xử lý phụ thuộc.**
7. **Không chọn sample theo biến kết quả sau assignment** nếu muốn ITT causal inference.
8. **Đủ sample size** để việc sử dụng reference distribution có ý nghĩa.
9. **Chiều estimand đã khóa**: B−A, không đảo dấu qua các hàm.
10. **Các inference assumptions không vượt dữ liệu**.

Trong production, có thể cần cluster-robust standard errors, generalized estimating equations, mixed-effects regression, randomization inference ở cấp cluster hoặc hierarchical bootstrap — thường qua thư viện khác hoặc code riêng. **Không dùng một t-test sai unit chỉ vì scipy.stats không yêu cầu nhập cluster ID.**

## 32. Confounding, multiple comparisons và interpretation

### 32.1. Quan sát thấy B nhanh hơn có thể do khác population

Trong dữ liệu thật, B có thể có nhiều người dùng cũ, yêu cầu đơn giản hơn, giờ làm việc khác hoặc vendor khác. Các yếu tố này làm mean B thấp hơn A **kể cả khi quy trình B không có tác động riêng**.

- Với **thử nghiệm randomized ở cấp user** và protocol đúng, assignment độc lập với potential outcomes theo cơ chế ngẫu nhiên, hỗ trợ causal interpretation.
- Với **nhóm quan sát không randomized**, cần mô hình điều chỉnh các confounders trước outcome và assumptions rõ; chỉ Welch không đủ.
- Với **before–after trên cùng người**, pairing giảm nhiễu giữa người nhưng không loại time trend, learning effects và external shocks.
- Với **cluster randomization**, inference cần tôn trọng assignment cluster và số clusters, không chỉ hàng users/requests.
- Với **outcome bị censored**, complete-case mean có thể không phản ánh trải nghiệm chung.
- Với **nhiều hypotheses** (theo vùng, thiết bị, lịch, nhóm), cần điều chỉnh multiplicity/confirmatory plan.

### 32.2. Statistically significant ≠ practically significant

Một thay đổi **−0,2 phút** có thể có p nhỏ với sample cực lớn nhưng tác động vận hành không đáng kể. Ngược lại, **−4 phút** có thể rất hữu ích nếu mỗi phút chờ làm giảm conversion, nhưng cần:

- Số request hoặc user bị ảnh hưởng trong production.
- Tỷ lệ lỗi/hủy và chất lượng vận hành.
- Chi phí triển khai và hỗ trợ khách hàng.
- Tính công bằng giữa các phân khúc.
- Rủi ro đảo chiều theo mùa hoặc vendor.
- Khả năng duy trì sau rollout.

**Đừng đặt threshold p=0,05 như điều kiện quyết định duy nhất.** Hãy báo effect, CI, baseline, business value và uncertainty.

### 32.3. Không suy từ CI sang tính chắc chắn cho cá nhân

95% Welch CI **[−6,407; −1,593] phút** là interval cho **hiệu trung bình của hai quần thể theo model assumptions**, không cho biết thời gian của một user cụ thể. Dữ liệu mỗi user có thể có khác biệt lớn; một user mới còn chịu ảnh hưởng request mix, ngày, vendor, thiết bị và queue.

## 33. Bảng lỗi thường gặp và cách tự kiểm

| Sai lầm | Biểu hiện | Khắc phục |
|---|---|---|
| Đếm 48 events là 48 users | n bị thổi phồng ×4 | Đếm distinct user_id |
| Đếm 24 requests là 24 independent users | SE quá nhỏ | Aggregate user hoặc cluster-aware model |
| Coi `user_id` là numeric feature vì int64 | Tương quan giả | ID nominal |
| Coi variant A/B là thứ tự số lượng | Sai ý nghĩa | Categorical labels |
| Lấy mean time của created/completed event rows | NaN và double-count | Pivot theo request_id trước |
| Trừ hai cột timestamp đã sort độc lập | Ghép sai request | Join theo khóa |
| `pivot_table(first)` giấu duplicates | Data lỗi nhưng số nhìn hợp lý | QA uniqueness rồi pivot |
| Join requests với assignment nhiều dòng/user | Nhân bản durations | `validate="many_to_one"` |
| Xóa group label missing mà không báo | Sample selection | Report missing coverage |
| Trộn giây và phút | Effect phình 60 lần | Data dictionary + type/unit QA |
| Ép missing duration thành 0 | Mean thấp giả | Unknown vs true zero |
| Để `np.inf` vào SciPy | Statistic sai hoặc NaN | Finite check |
| Dùng n của request cho SE user | Pseudoreplication | Unit independent |
| Dùng `equal_var=False` để sửa clustering | Welch không xử lý cluster | Cluster design/method |
| Làm `ttest_ind` cho before/after cùng người | Bỏ pairing | `ttest_rel` |
| Sort before và after riêng | Sai cặp dù n khớp | Pivot/join theo pair ID |
| Ghép cặp nhưng drop missing từng cột riêng | Pair alignment sai | Complete pairs |
| Dùng Fisher độc lập cho paired binary | Null distribution sai | Matched binary method |
| Đưa percentages vào `fisher_exact` | Không phải cell counts | Bảng nguyên số đếm |
| Coi OR là risk ratio | Sai độ lớn so sánh | Báo odds/risk khác nhau |
| Dùng Mann–Whitney gọi “median test” mặc định | Sai giả định | Xác định distribution/estimand |
| Chạy nhiều test rồi chọn p nhỏ nhất | P-hacking | Preregister/adjust/sensitivity |
| Đổi one-sided sau khi biết dấu | Type-I error inflation | Khóa alternative trước |
| Bootstrap từng request khi cluster theo user | CI sai | Bootstrap user clusters |
| Hoán đổi permutation theo request dù assignment user | Null distribution bất hợp lý | Permute whole user labels |
| Gọi p-value là \(P(H_0\mid data)\) | Diễn giải sai | p theo null/model |
| Gọi 95% CI là 95% xác suất parameter nằm trong | Diễn giải frequentist sai | Coverage theo lặp lại nghiên cứu |
| Chỉ xem p mà bỏ effect | Không trả lời business | Estimate+CI+cost |
| Dùng group sau khi hoàn tất mới xác định | Post-treatment classification | Assignment pre-outcome |
| Chỉ xét completed users khi treatment làm completion đổi | Selection bias | ITT/all eligible outcome |
| Không lưu snapshot/timezone | Reproducibility kém | Version/mốc as-of |
| Nối metadata không kiểm missing | Mất user khỏi phân tích | Left join+coverage check |
| Dùng correlation trên hai arrays sort độc lập | Correlation giả | Same-row alignment |
| Gọi association là causation | Confounding | Design causal riêng |
| Tự lấy số mô phỏng thành KPI nội bộ | Sai nguồn | Ghi rõ fictional case |

## 34. Bài tập thực hành

### Đề bài

Dùng **case chính 12 users/24 requests/48 events** ở mục 4–22, trừ các câu nêu rõ **mini-case độc lập**. Với mọi kết quả, ghi **đơn vị**, **sample unit**, **hướng hiệu số B−A hoặc after−before**, và nếu dùng SciPy hãy nêu **tên phép kiểm cùng assumptions tối thiểu**. Không cộng 8 users paired, 12 users binary và 2 users request-weighting phụ vào case chính.

1. Định nghĩa grain của bảng `assignments`, `requests`, `events`.
2. Trong case, số unique users, unique requests và event rows là bao nhiêu?
3. Vì sao 48 event rows không thể làm n=48 independent samples cho Welch A/B?
4. Đơn vị đo thời gian gốc và đơn vị inference chính khác nhau thế nào?
5. Variant A/B được gắn ở cấp nào? Nếu cùng user đổi variant qua hai requests thì sao?
6. Viết estimand mean B−A ở **cấp user** và phân biệt với request-weighted estimand.
7. Nêu outcome numeric, grouping categorical và ít nhất hai ID không được xem là numeric predictors.
8. `duration_minutes` được tính từ timestamp nào và dùng phép chia nào?
9. Với U01 có requests 19 và 21 phút, mean user là bao nhiêu?
10. Với U07 có requests 15 và 17 phút, mean user là bao nhiêu?
11. Vì sao `events.groupby("variant").mean()` không có nghĩa nếu variant không tồn tại trong event grain?
12. Hãy nêu lý do dùng `pivot` theo `request_id` thay vì ghép hai Series bằng vị trí.
13. `events.pivot` sẽ làm gì nếu có hai `request_completed` cho cùng request?
14. Tại sao `pivot_table(aggfunc="first")` trước QA có thể nguy hiểm?
15. Join requests→assignments nên đặt `validate` là gì? Vì sao?
16. Join request durations vào requests nên dùng cardinality nào trong case?
17. Có bao nhiêu requests của A và bao nhiêu requests của B?
18. User-level outcome gồm bao nhiêu hàng mỗi nhóm và tại sao?
19. Tính mean user-level ở nhóm A và B.
20. Tính mean toàn 12 users.
21. Tính hiệu B−A và giải thích dấu âm.
22. Tính sample variance và sample SD của user means ở A.
23. Tính sample variance và sample SD của user means ở B.
24. Tính Welch SE của B−A từ hai sample variances/n.
25. Tính Welch t statistic của B−A khi null difference=0.
26. Tính Welch degrees of freedom trong case có hai variances và n bằng nhau.
27. Tính 95% Welch CI cho B−A, dùng \(t_{0,975;10}\approx2,2281\).
28. Vì sao CI này không là prediction interval cho duration của một user mới?
29. Vì sao một p-value nhỏ không khẳng định B gây ra kết quả?
30. Với A n=6 và B n=6, có bao nhiêu cách hoán đổi nhãn 6/6 trên 12 users?
31. Trong permutation test của case, p exact two-sided bằng bao nhiêu?
32. Vì sao permutation ở cấp request không phù hợp nếu assignment ở cấp user?
33. So số request rows và số user rows trong hai hàm Welch minh họa.
34. Tính sample variance của 12 durations request-level trong mỗi nhóm.
35. Tính SE naive khi giả định 12 requests/nhóm độc lập.
36. Tính t naive và so với t user-level. Điều gì sai?
37. `equal_var=False` có sửa được dependence giữa requests cùng user không?
38. Nếu có nhiều requests/user không đều, khi nào request mean và user mean khác?
39. **Mini-case độc lập:** user X có một request 10 phút, Y có ba request 30 phút; tính request-weighted mean.
40. Cùng mini-case câu 39, tính mean of user means.
41. Một `user_id` kiểu int64 có phải biến định lượng phù hợp Pearson không? Vì sao?
42. Vì sao phải kiểm `NaN`, `None`, `inf` và zero riêng?
43. Nếu group B có 1 duration missing và ta drop row, cần báo những điều gì?
44. SciPy nhận `pd.Series` hay NumPy arrays như thế nào? Hàm `to_numpy(dtype=float)` giúp gì?
45. **Mini-case paired:** nêu cặp khóa và loại test phù hợp cho 8 users before/after.
46. Tính d=after−before của 8 users theo bảng.
47. Tính trung bình và sample variance của paired differences.
48. Tính paired SE và t statistic của mean diff so với 0.
49. Tính 95% paired t CI với df=7; kết luận đúng mức độ.
50. Vì sao `ttest_ind(after,before)` làm mất thiết kế paired?
51. Nếu before/after được sort độc lập, SciPy có phát hiện sai pairing không?
52. Nếu user P08 thiếu after, xử lý cặp ra sao và rủi ro gì?
53. Mann–Whitney U có luôn là kiểm median difference không?
54. Wilcoxon signed-rank áp cho loại dữ liệu nào và cần chú ý giả định gì?
55. **Mini-case nhị phân độc lập:** A 3/6 users completed, B 5/6; tính risk difference B−A.
56. Cùng mini-case, lập 2×2 counts theo thứ tự hàng B,A và cột completed,not completed.
57. Tính odds ratio và risk ratio B/A của mini-case, giải thích chúng khác nhau.
58. Khi nào `fisher_exact` không phù hợp với outcome nhị phân cùng user trước/sau?
59. Tại sao `fisher_exact` không nhận bảng tỷ lệ như bảng số đếm?
60. Khi tính `pearsonr`/`spearmanr`, vì sao hai arrays phải align theo user ID?
61. Pearson và Spearman đo kiểu quan hệ nào? Có chứng minh causation không?
62. **Mini-case khác:** nếu cùng một biến numeric là hằng số cho tất cả users, correlation có xác định không?
63. Nếu randomization thực ở cấp vendor, tại sao hoán đổi users độc lập trong permutation test là sai?
64. Vì sao condition trên “có hai completed requests” có thể tạo post-treatment selection trong A/B thật?
65. Nêu ít nhất tám QA checks trước khi đưa pandas data sang SciPy.
66. Một kết quả B−A=−4 phút có phải tự động đáng triển khai? Cần các yếu tố business nào?
67. Khi chạy nhiều tests/segments rồi chỉ báo p nhỏ nhất, rủi ro gì và cách khắc phục?
68. Nếu missing request duration chỉ xảy ra ở B vì hệ thống log lỗi, tại sao `nan_policy="omit"` có thể gây bias?
69. Hãy phân biệt descriptive comparison, statistical inference và causal inference bằng case này.
70. Viết memo 8–10 câu nêu grain, phép chuyển đổi event→request→user, effect, test/CI, dependence, giới hạn nhân quả và hành động kiểm chứng.

## 35. Gợi ý tự đối chiếu và đáp án

Phần đáp án tách riêng đề bài để người học tự tính trước. Các con số mang **tính minh họa**, không phải đo hiệu quả thực tế của bất kỳ quy trình hay sản phẩm nào.

1. `assignments`: **1 row/user_id**; `requests`: **1 row/request_id**; `events`: **1 row/event_id**. Một user có hai requests, mỗi request hai events.
2. **12 users, 24 requests, 48 events**; các giá trị đều được quy tắc sinh đặt sẵn.
3. Một event không phải một user; hai events của cùng request cùng thuộc một người. Coi 48 events độc lập là pseudoreplication và còn có dòng không phải duration quan sát.
4. Measurement unit là **một request duration (phút)**. Independent inference unit chính là **một user** với mean hai requests; assignment cũng ở cấp user.
5. Variant ở **user**. Nếu đổi giữa requests, cần đánh giá cross-over/protocol/ITT và có thể thiết kế paired/repeated model; không tự tạo hai users từ cùng ID.
6. \(\Delta_{\rm user}=E[\bar Y_{\rm user}\mid B]-E[\bar Y_{\rm user}\mid A]\); request estimand trọng số requests khác khi request count/user không đều.
7. Outcome `user_mean_minutes` numeric, group `variant` categorical; `user_id, request_id, event_id` là nominal identifiers, không phải numeric magnitudes.
8. \((request\_completed\_at-request\_created\_at)\) tính **giây**, rồi chia 60 để thành **phút**. Cùng request_id và time ordering hợp lệ.
9. \((19+21)/2=\boxed{20\text{ phút}}\).
10. \((15+17)/2=\boxed{16\text{ phút}}\).
11. Events không chứa variant; phải join đúng nguồn assignment qua request→user. Ngay cả sau join, mean trên event rows không đúng grain outcome nếu chưa pivot duration.
12. Pivot theo `request_id` bảo đảm created/completed thuộc cùng yêu cầu, không bị lệch do order/sort độc lập.
13. `pivot()` sẽ báo lỗi duplicate index-column; đó là tín hiệu cần kiểm retry/reopen/idempotency, không được bỏ lỗi vô điều kiện.
14. `pivot_table(first)` có thể chọn bản ghi tùy ý và **giấu duplicates**, dẫn tới thời gian sai mà không cảnh báo.
15. `validate="many_to_one"`, vì nhiều requests thuộc một user, nhưng assignments có một variant/user.
16. Requests và duration table đều một row/request, nên `validate="one_to_one"` là phù hợp.
17. Mỗi nhóm có **6 users×2 requests=12 requests**; tổng24.
18. **6 hàng A, 6 hàng B** vì mỗi user cho một mean; tổng 12 independent user units theo giả định.
19. A \((20+21+22+23+24+25)/6=\boxed{22,5}\) phút; B \((16+17+18+19+20+21)/6=\boxed{18,5}\).
20. Tổng 12 user means \(135+111=246\), mean \(246/12=\boxed{20,5}\) phút.
21. B−A \(18,5-22,5=\boxed{-4}\) phút; B có mean thấp hơn A trong sample, không tự là hiệu ứng nhân quả.
22. A sample variance **3,5 phút²**, SD \(\sqrt{3,5}\approx\boxed{1,871\text{ phút}}\), dùng denominator n−1.
23. B cũng **variance3,5**, SD≈**1,871 phút**, do dãy B là dãy A dịch đi −4.
24. \(SE=\sqrt{3,5/6+3,5/6}=\sqrt{7/6}\approx\boxed{1,0801\text{ phút}}\).
25. \(t=(-4)/1,0801\approx\boxed{-3,7033}\).
26. Với var và n hai nhóm bằng nhau, Welch df là **10**; có thể tính bằng công thức Welch–Satterthwaite.
27. \(-4\pm2,2281×1,0801≈\boxed{[-6,407;\,-1,593]\text{ phút}}\). Đây là interval cho mean difference dưới assumptions, không phải probability statement cho một parameter cố định.
28. CI mô tả uncertainty của **hiệu mean quần thể**, không mô tả phân phối thời gian của một user mới; prediction interval phải tính cả individual variability và model khác.
29. Nhóm A/B được dựng cố định, không có bằng chứng randomization/exchangeability/eligibility/attrition, nên p nhỏ chỉ là tính toán dưới giả định, không chứng minh B gây giảm.
30. \(\binom{12}{6}=\boxed{924}\) cách chia **12 user IDs** thành hai nhóm sáu.
31. Two-sided exact permutation p trong case là \(\boxed{10/924≈0,01082}\), theo quy tắc đếm hai phía khi nhãn exchangeable ở cấp user.
32. Hoán đổi request labels sẽ có cùng user xuất hiện ở cả A/B, không có trong assignment design; null distribution không phù hợp.
33. **Sai**: 12 request rows/nhóm (24 tổng); **đúng cho user estimand**: 6 user means/nhóm (12 tổng). Đều có thể cho mean difference −4 nhưng SE/p khác.
34. Trong mỗi nhóm, sample variance của **12 request durations** là \(47/11≈\boxed{4,2727\text{ phút}^2}\).
35. \(SE_{\rm naive}=\sqrt{(47/11)/12+(47/11)/12}≈\boxed{0,8439\text{ phút}}\), không hợp lệ theo user independence.
36. \(t_{\rm naive}=-4/0,8439≈\boxed{-4,7401}\), độ lớn cao hơn user-level t≈−3,7033; do pseudoreplication, không dùng inference này.
37. **Không.** Welch `equal_var=False` xử lý unequal variances giữa groups, **không** sửa within-user dependence.
38. Khi request counts khác nhau, request mean cho **mỗi request trọng số bằng nhau**, còn user mean cho **mỗi user trọng số bằng nhau**; chúng có thể lệch.
39. \((10+30+30+30)/4=\boxed{25\text{ phút}}\) theo một request bất kỳ.
40. \((10+30)/2=\boxed{20\text{ phút}}\) theo một user bất kỳ.
41. **Không.** User ID là nhãn định danh, thứ tự/hiệu số giữa IDs không mang nghĩa đo lường để dùng Pearson.
42. `None/NaN` là missing, `inf` không hữu hạn, **0** có thể hợp lệ tùy metric; tự gộp chúng hoặc ép missing→0 làm thay đổi outcome.
43. Báo n và lý do missing theo nhóm, loại trừ cases nào, pattern theo outcome/variant, có bias không, sensitivity/imputation nếu phù hợp; không chỉ `dropna()`.
44. SciPy có thể nhận array-like nhưng pandas DataFrame/Series dtypes, index, missing dễ gây hành vi ngoài ý định. `.to_numpy(dtype=float)` giúp kiểm 1D numeric array; **không tự sửa pairing/grain**.
45. Khóa ghép là **user_id**, một before và một after mỗi user; `ttest_rel(after,before)` cho paired mean differences, nếu assumptions phù hợp.
46. \(d=(-3,-5,-1,-3,-2,-4,-4,-1)\) phút.
47. \(\bar d=(-23)/8=\boxed{-2,875\text{ phút}}\); sample variance \(s_d^2=\boxed{2,125\text{ phút}^2}\).
48. \(SE_d=\sqrt{2,125/8}\approx\boxed{0,5154}\); \(t=\bar d/SE_d\approx\boxed{-5,5783}\).
49. Với df=7, \(t_{0,975}\approx2,3646\), CI \( -2,875\pm2,3646×0,5154≈\boxed{[-4,094;\,-1,656]}\) phút. Không suy causal từ before–after chưa đối chứng.
50. `ttest_ind` coi before và after là hai nhóm độc lập; bỏ covariance trong cặp và không trả lời paired difference đúng thiết kế.
51. **Không.** SciPy chỉ thấy hai arrays cùng chiều dài; nó không biết từng giá trị thuộc user nào. Pivot/join theo khóa trước.
52. Loại **nguyên cặp** khi làm paired complete-case analysis, báo n còn lại và missing reason. Nếu mất after liên quan outcome, attrition bias có thể nghiêm trọng.
53. **Không luôn.** Mann–Whitney là phân tích rank/distribution cho hai nhóm độc lập; median interpretation cần giả định hình dạng/shift phù hợp.
54. Wilcoxon signed-rank áp cho **paired differences**, cần chú ý symmetry/zero/ties khi diễn giải và chọn method.
55. Risk difference B−A \(5/6-3/6=2/6=\boxed{+33,33\text{ điểm phần trăm}}\).
56. Bảng \(\begin{bmatrix}5&1\\3&3\end{bmatrix}\), hàng B,A; cột completed yes/no. Bảng dùng **counts nguyên**, không phải tỷ lệ.
57. OR \(=(5×3)/(1×3)=\boxed{5}\); RR \(=(5/6)/(3/6)=\boxed{1,667}\). OR là ratio odds, RR là ratio probabilities, không đồng nhất.
58. Khi cùng users đo binary trước–sau, observations **paired**, cần McNemar/discordant pairs hoặc method phù hợp, không dùng Fisher cho independent groups.
59. Fisher exact dựa trên **cell counts và conditional sampling distribution**, không phải bốn percentages. Percentages làm mất sample size.
60. `pearsonr(x,y)`/`spearmanr(x,y)` ghép theo **vị trí array**; phải join cùng user ID rồi lấy hai cột từ cùng rows. Sort riêng tạo cặp giả.
61. Pearson đo liên hệ **tuyến tính**; Spearman đo liên hệ **rank/đơn điệu**. Không chứng minh causation và có thể chịu confounding.
62. Không; biến không có variation → correlation undefined. Cần check `nunique()` và finite trước.
63. Vendor là **assignment cluster**; hoán đổi users trong vendor có thể tạo assignments không từng xảy ra theo design. Phải permute ở cấp vendor/cluster phù hợp, cần đủ clusters.
64. Nếu treatment làm thay đổi số yêu cầu hoặc xác suất completed, chỉ chọn người **đã có hai completed requests** là condition trên biến sau treatment; groups còn lại bị chọn lọc, ITT estimand bị sai.
65. Ví dụ unit/grain và unique ID; key mapping; event ordering; join cardinality; group coverage; numeric dtype; same units; missing vs zero; finite values; sample sizes; pairing; independence/cluster; eligibility/as-of; outlier; test assumptions.
66. Không tự động. Kiểm chi phí triển khai, chất lượng, cancellations, complaints, risk/fraud guardrails, users bị ảnh hưởng, uncertainty, sample representativeness và causal design.
67. P-hacking/multiple comparisons tăng xác suất false discoveries. Khóa hypotheses trước, điều chỉnh multiplicity khi cần, báo đầy đủ cả các kết quả không thuận lợi và sensitivity.
68. `nan_policy="omit"` loại B rows lỗi có thể không missing-at-random; phân phối B sau drop bị chọn lọc, mean/CI không còn đại diện. Cần sửa logging, kiểm ảnh hưởng và nghiên cứu missingness.
69. **Mô tả**: trong sample, user mean B thấp hơn A 4 phút; **inference**: Welch/CI/p theo assumptions suy về quần thể; **causal**: cần assignment design đáng tin hoặc identification assumptions, không suy chỉ từ hai nhóm dựng sẵn.
70. Ví dụ memo: “Tập dữ liệu **giả định** có **48 event rows** nhưng chỉ **24 requests thuộc 12 users**. Chúng tôi ghép created/completed theo `request_id` để tính 24 durations, sau đó tính một mean cho mỗi user. Do variant gắn theo người dùng, phép so sánh chính dùng **6 user means ở A và 6 ở B**, không coi 24 requests độc lập. Mean A **22,5 phút** và mean B **18,5 phút**, hiệu B−A là **−4,0 phút**. Welch trên user units cho SE≈**1,080**, t≈**−3,703**, df=10 và 95% CI≈**[−6,407;−1,593] phút** dưới assumptions thích hợp. Nếu sai lầm dùng 12 requests mỗi nhóm, naive SE giảm giả xuống **0,844 phút**. Vì assignment và outcomes là dữ liệu hư cấu không xác nhận randomization, chúng tôi **không tuyên bố** B gây ra giảm 4 phút. Trước khi thử một quy trình thật, cần xác định eligibility, randomization unit, attrition, missing data và QA timestamps. Quyết định rollout phải xem quality, chi phí và độ ổn định theo nhóm, chứ không chỉ p-value.”

## 36. Checklist trước khi chuyển pandas sang SciPy

### 36.1. Câu hỏi, population, estimand

- [ ] Đã xác định rõ **business question** và outcome chính.
- [ ] Đã ghi outcome unit: **phút**, **VND**, **người**, **request**, **giờ** hoặc tỷ lệ.
- [ ] Đã xác định quần thể mục tiêu và thời kỳ/eligibility.
- [ ] Estimand là **per-user**, **per-request**, **per-vendor** hay **per-episode**?
- [ ] Cột group A/B là assignment sẵn có, không được suy từ outcome.
- [ ] Chiều hiệu số (B−A hoặc after−before) được khóa.
- [ ] Một phía/hai phía được xác định trước khi xem kết quả.
- [ ] Biết thiết kế là independent, paired, cross-over hay clustered.
- [ ] Có kiểm chọn mẫu post-treatment hoặc complete-case selection.
- [ ] Biết kết quả là mô tả, inferential hay causal theo thiết kế.

### 36.2. Grain, IDs, joins

- [ ] Đã kiểm grain của từng bảng nguồn.
- [ ] `event_id` unique, retry/idempotency được xử lý theo contract.
- [ ] `request_id` tham chiếu đúng user và business object.
- [ ] `user_id` không bị xem là numeric continuous predictor.
- [ ] Các business timestamps được ghép cùng request trước khi tính duration.
- [ ] Có kiểm timestamp order và timezone/seconds→minutes conversion.
- [ ] `pivot()` hoặc bước chọn event có kiểm duplicate trước.
- [ ] `merge(validate=...)` dùng đúng one_to_one/many_to_one.
- [ ] Đã kiểm rows trước/sau merge, không nhân bản hay rơi mất sample.
- [ ] Functional dependency user→variant đúng theo assignment.
- [ ] Không tạo hai independent users từ hai requests của cùng user.
- [ ] Với paired data, hai biến lấy từ **cùng một bảng theo pair ID**.
- [ ] Với grouped data, unit được aggregate đúng rule trước t-test.
- [ ] Request-weighted mean và user-weighted mean không bị tráo nghĩa.
- [ ] Nếu clusters sâu hơn user, đã ghi cluster và method.

### 36.3. Numeric inputs và assumptions

- [ ] Outcome numeric với đơn vị nhất quán, không trộn float/string/timezone.
- [ ] `NaN/None/inf` và true zero được phân biệt.
- [ ] Missing/exclusions được báo theo group, reason và thời điểm.
- [ ] Không drop missing sau outcome rồi gọi là ITT nếu không phù hợp.
- [ ] `.to_numpy(dtype=float)` có shape 1D như mong đợi.
- [ ] `np.isfinite()` và sample size check đạt.
- [ ] Có kiểm summary, outlier, variability và reasonable value ranges.
- [ ] Independent t-test chỉ khi independent units/assumptions hợp lý.
- [ ] Welch không bị nhầm là giải pháp cluster correlation.
- [ ] Paired t-test có đúng cặp, đủ n và differences được xem xét.
- [ ] Permutation hoán đổi đúng assignment/exchangeability unit.
- [ ] Fisher exact nhận bảng số đếm nguyên ở đúng independent unit.
- [ ] Pearson/Spearman nhận hai biến aligned theo cùng observation unit.
- [ ] Alternative, missing policy và method/correction được ghi rõ.
- [ ] Với sample nhỏ, không đồng nhất p>0,05 với chứng minh “không khác”.
- [ ] Với nhiều outcomes/segments, có multiplicity/confirmatory plan.

### 36.4. Report và quyết định

- [ ] Báo số **users/requests/events** riêng, không gộp.
- [ ] Có n của từng nhóm cùng mean/median/SD theo **đơn vị đã chọn**.
- [ ] Effect size, standard error/CI và p-value có đúng chiều và đơn vị.
- [ ] Không trình bày p-value như xác suất \(H_0\) đúng.
- [ ] Không gọi CI cho mean là prediction interval cho cá nhân.
- [ ] Có câu giới hạn independence, sampling, normality/robustness.
- [ ] Không suy quan hệ nhân quả nếu assignment/design không hỗ trợ.
- [ ] Có kiểm consistency giữa pandas summary và SciPy inputs.
- [ ] Cấu hình package/scipy version, run/snapshot có thể tái lập.
- [ ] Nếu thấy SE thay mạnh khi aggregate, đã kiểm pseudoreplication.
- [ ] Chất lượng, privacy, fraud, fairness và cost được xem cùng outcome.
- [ ] Đã tách **dữ kiện quan sát → thống kê mô tả → suy luận có điều kiện → hành động**.
- [ ] Mọi số liệu giả định được ghi rõ, không gọi là KPI hay experiment thực tế.

## 37. Tổng kết

**Một lần gọi SciPy chỉ đáng tin khi bảng pandas đã mang đúng ý nghĩa quan sát.** Từ một bảng thô **48 event rows**, bộ dữ liệu giả định cho **24 durations của requests**, rồi **12 mean durations của users**. Vì mỗi user có hai requests và nhóm A/B được gắn ở cấp người, phân tích chính có **n=6 users ở A và n=6 ở B**. Chênh B−A là **−4 phút**, Welch SE≈**1,080**, 95% CI≈**[−6,407;−1,593] phút** nếu assumptions được đáp ứng; dùng 24 requests như independent samples sẽ tạo **naive SE≈0,844**, minh họa pseudoreplication.

Một mini-case **before–after trên cùng tám users** phải dùng `ttest_rel` sau khi ghép đúng pair key; một ví dụ **outcome nhị phân hai nhóm độc lập** có thể dùng `fisher_exact` với bảng counts; tương quan Pearson/Spearman chỉ hợp lệ trên **hai biến aligned theo cùng đơn vị quan sát**. Các lựa chọn đó trả lời **các estimands khác nhau**, không phải các hàm hoán đổi được cho cùng một cột dữ liệu.

**Ghi nhớ cuối bài:** hãy viết câu “**mỗi dòng cuối cùng đại diện cho ai/cái gì?**” và “**đơn vị nào độc lập hoặc được ghép cặp?**” trước khi gọi `scipy.stats`. Kiểm khóa join, tính hợp lệ của biến, missing, thời gian, denominator, assumptions và uncertainty; sau đó mới dùng kiểm định và viết khuyến nghị. Không có p-value nào bù được việc chọn sai đơn vị quan sát hoặc biến kết quả.
