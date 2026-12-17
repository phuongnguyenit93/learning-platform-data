# Chọn biến, chuẩn hóa và xử lý ngoại lệ trước phân cụm

> **Chương:** Phân khúc dữ liệu  
> **Phạm vi:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Phân cụm bắt đầu từ định nghĩa “khách hàng giống nhau”, không từ thuật toán

Một nền tảng cho thuê muốn nhận diện các nhóm khách để cải thiện onboarding, chăm sóc và đề xuất tài sản. Nhóm phân tích lấy các cột `orders_90d`, `gbv_90d_vnd`, `active_days_90d` và `recency_days`, rồi chạy K-means.

Nếu dùng nguyên giá trị:

- GBV đo bằng **đồng Việt Nam**, có thể hàng triệu hoặc hàng trăm triệu.
- Số đơn chỉ từ **0 đến vài chục**.
- Số ngày hoạt động và số ngày từ tương tác cuối cũng nhỏ hơn nhiều so với đơn vị VND.
- Một tài khoản doanh nghiệp có lượng thuê rất lớn có thể kéo tâm cụm, trong khi đó **không phải dữ liệu sai**.

K-means sử dụng khoảng cách Euclidean. Nếu không xác định **mục tiêu phân khúc, đơn vị phân tích, phép biến đổi, trọng số biến và chính sách ngoại lệ**, kết quả dễ thành “phân nhóm theo số tiền lớn nhất” thay vì nhóm hành vi thuê có thể hành động.

Bài này thực hành chuỗi quyết định:

\[
\boxed{
\text{Câu hỏi kinh doanh}
\rightarrow \text{chọn quần thể và grain}
\rightarrow \text{chọn biến}
\rightarrow \text{kiểm chất lượng}
\rightarrow \text{biến đổi/chuẩn hóa}
\rightarrow \text{xử lý ngoại lệ}
\rightarrow \text{phân cụm và đánh giá}
}
\]

**Mọi khách hàng, số tiền, thời điểm và dữ liệu trong bài đều là giả định phục vụ học tập, không phải dữ liệu người dùng hay kết quả thực của bất kỳ doanh nghiệp nào.**

### Sau bài học, người học có thể

- Chọn biến từ **giả thuyết kinh doanh** thay vì nạp mọi cột có sẵn vào mô hình.
- Phân biệt **đơn vị khách hàng**, **đơn hàng**, **sự kiện tương tác**, **nhãn diễn giải sau phân cụm**.
- Nhận diện **target leakage**, biến hậu kết quả và biến trùng thông tin.
- Dùng **log1p**, StandardScaler, RobustScaler và chính sách weighting đúng mục đích.
- Phân biệt **ngoại lệ thống kê, dữ liệu lỗi và nhóm khách hàng thực sự khác bản chất**.
- Biết vì sao IQR flag không đồng nghĩa “phải xóa”, và vì sao robust scaling không xóa ảnh hưởng của điểm cực đoan.
- Thiết kế pipeline **fit trên quần thể tham chiếu**, lưu version để scoring giai đoạn sau.
- Dùng Python/pandas/scikit-learn, R và PostgreSQL để tái lập ví dụ có kiểm tra.
- Trình bày kết quả kèm tỷ lệ loại mẫu, phân phối cụm, độ ổn định và giới hạn diễn giải.

## 2. Câu hỏi phân khúc phải gắn với quyết định cụ thể

Câu hỏi minh họa:

> “Trong nhóm **khách hàng cá nhân đã đủ 90 ngày quan sát**, có thể tạo các nhóm hành vi từ mức độ sử dụng, số giao dịch và tính gần đây của hoạt động để thiết kế chăm sóc phù hợp không? Những tài khoản doanh nghiệp có quy mô rất khác có nên được gộp vào cùng mô hình khoảng cách hay được phân tích riêng?”

**Quyết định dự kiến** sau khi có bằng chứng:

- Nhóm ít hoạt động/giao dịch: nghiên cứu khó khăn khởi đầu hoặc sản phẩm không phù hợp, **không mặc định spam thông báo**.
- Nhóm đang tương tác nhưng chưa có nhiều đơn: xem hành trình, nguồn cung, chất lượng tìm kiếm.
- Nhóm sử dụng đều: ưu tiên trải nghiệm nhanh, độ sẵn có tài sản, hỗ trợ.
- Nhóm doanh nghiệp: có thể cần **dịch vụ và chỉ số giá trị riêng**, không ép vào persona cá nhân.

Đây chỉ là những **hướng hành động cần kiểm nghiệm**. Một nhãn cụm không tự nói khách hàng “muốn” gì và không chứng minh chương trình chăm sóc có hiệu quả.

### Phân biệt ba mục tiêu thường lẫn nhau

| Mục tiêu | Câu hỏi | Công cụ phù hợp |
| --- | --- | --- |
| **Segmentation / clustering** | Ai có hành vi tương đồng theo đặc trưng đã chốt? | K-means, hierarchical, GMM, HDBSCAN tùy dạng dữ liệu |
| **Prediction** | Ai có khả năng hoàn tất thuê hoặc rời bỏ sau 30 ngày? | Mô hình có outcome, validation theo thời gian |
| **Causal targeting** | Gửi ưu đãi cho ai làm **tăng thêm** giá trị so với không gửi? | A/B, uplift/causal inference với giả định phù hợp |

Không dùng tên cụm do thuật toán tạo để khẳng định khả năng dự báo churn hoặc tác động của khuyến mại.

## 3. Chốt quần thể, thời điểm và mẫu số trước khi chọn đặc trưng

Trong ví dụ:

| Thành phần | Quy tắc |
| --- | --- |
| **Grain** | **Một hàng trên mỗi `user_id`** hợp lệ |
| **Thời điểm chốt đặc trưng** | `window_end = 01/09/2026 00:00+07` |
| **Cửa sổ hành vi** | **90 ngày**: `[03/06/2026 00:00+07, 01/09/2026 00:00+07)` |
| **Thời điểm nguồn hoàn chỉnh** | `data_as_of = 03/09/2026 00:00+07`, giả định ngân sách ingest trễ 48 giờ |
| **Điều kiện đủ thời gian** | `tenure_days >= 90` tại window_end |
| **Khóa giao dịch** | `order_id` hoàn tất hợp lệ, không đếm event gửi lại |
| **Dữ liệu tương tác** | Các event meaningful hợp lệ, khử retry theo `event_id` |
| **Nhóm đăng ký trước khi quan sát** | `account_type = Consumer/Business`, được xác minh từ thuộc tính tài khoản |
| **Mục tiêu phân cụm chính** | **Consumer**; Business được mô tả riêng trong ca này |
| **Kênh** | Organic/Paid gắn ở signup; dùng để **profile/audit**, không là biến khoảng cách mặc định |

Với khách mới đăng ký 20 ngày nhưng được tính 90 ngày hoạt động, họ có ít đơn/ngày chỉ vì **thời gian có cơ hội hoạt động ngắn hơn**. Hoặc loại khỏi cohort 90 ngày theo quy tắc đã công bố, hoặc dùng tốc độ theo **exposure_days**/maturity phù hợp; không trộn mù hai loại mẫu.

**Thời điểm đóng đặc trưng khác thời điểm ingest hoàn chỉnh:** `data_as_of` có thể đến sau `window_end` để nhận late event có `event_at` thuộc cửa sổ, nhưng **không được lấy hành vi thực sự xảy ra sau window_end** làm feature.

## 4. Dữ liệu xuyên suốt: 12 khách hàng giả định và một doanh nghiệp giá trị lớn

Mỗi dòng đã được **tổng hợp sau khi kiểm dedup, đơn vị và cutoff**, không phải raw events. Chỉ 12 người để có thể tự kiểm số, không phải kích cỡ mẫu đủ lớn để đưa K-means vào production.

| User | Account type | Channel | Đơn hoàn tất 90d | GBV 90d (triệu VND) | Ngày hoạt động 90d | Recency (ngày) | Tuổi tài khoản (ngày) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| U01 | Consumer | Paid | **0** | **0,00** | **1** | **35** | 140 |
| U02 | Consumer | Organic | 1 | 0,40 | 3 | 20 | 120 |
| U03 | Consumer | Paid | 1 | 0,65 | 4 | 12 | 140 |
| U04 | Consumer | Organic | 2 | 1,20 | 5 | 9 | 190 |
| U05 | Consumer | Paid | 3 | 2,40 | 9 | 7 | 200 |
| U06 | Consumer | Organic | 4 | 3,00 | 11 | 5 | 210 |
| U07 | Consumer | Paid | 3 | 2,70 | 10 | 8 | 250 |
| U08 | Consumer | Organic | 5 | 4,50 | 14 | 4 | 300 |
| U09 | Consumer | Organic | 7 | 7,00 | 18 | 3 | 340 |
| U10 | Consumer | Paid | 6 | 6,60 | 20 | 2 | 390 |
| U11 | Consumer | Organic | 8 | 8,40 | 22 | 1 | 430 |
| **U12** | **Business** | Paid | **60** | **120,00** | **70** | **0** | 500 |
| **Tổng** | **12 users** | — | **100** | **156,85** | **187** | — | — |

**Một số định nghĩa để không hiểu sai bảng:**

- `orders_90d`: số **đơn COMPLETED duy nhất** trong cửa sổ, không tính mỗi event `rental_completed` mà SDK gửi lại.
- `gbv_90d_vnd`: tổng **gross booking value** của các đơn hoàn tất ở cửa sổ, VND nguyên; không tự gọi đó là lợi nhuận hay doanh thu thuần.
- `active_days_90d`: số **ngày có event meaningful khác nhau**, sau khử retry; một ngày nhiều event chỉ là một ngày active.
- `recency_days`: số **khoảng 24 giờ hoàn chỉnh** kể từ sự kiện meaningful cuối trước `window_end`; giá trị **0** nghĩa hoạt động gần đây dưới 24 giờ.
- `tenure_days`: số ngày tài khoản tồn tại tính tại **window_end**. Mọi dòng đều có ít nhất 90 ngày cơ hội quan sát.
- `account_type` là thuộc tính đăng ký/được xác minh **trước cửa sổ**, không phải nhãn suy ngược từ GBV sau khi thấy dữ liệu.
- `channel` dùng để theo dõi mix/khác biệt coverage, không gán trọng số distance mặc định.

**Dữ liệu ca này đã cố ý không có NULL**. Phần về missingness phía sau bàn cách xử lý tình huống **ngoài 12 dòng này**, không cộng chúng vào kết quả tổng.

## 5. Kiểm tra tổng, trung vị và dấu hiệu phân phối lệch

Từ đúng 12 dòng:

\[
\sum_i\mathrm{orders}_i=\boxed{100},\qquad
\sum_i\mathrm{GBV}_i=\boxed{156.850.000\ \text{VND}}.
\]

U12 có:

\[
60/100=\boxed{60\%}\ \text{tất cả đơn},
\]

\[
120.000.000/156.850.000
\approx\boxed{76,51\%}\ \text{tổng GBV}.
\]

**Trung bình so với trung vị** trên 12 user:

| Biến | Trung bình | Trung vị | Diễn giải |
| --- | ---: | ---: | --- |
| **Đơn 90d** | \(100/12\approx\mathbf{8,33}\) | **3,50** | Mean bị kéo lên do U12 |
| **GBV 90d** | \(156,85/12\approx\mathbf{13,07}\) triệu | **2,85 triệu** | Mean cao hơn rất nhiều median |

Tổng GBV của **11 Consumer** là **36,85 triệu VND**, tổng số đơn **40**. Không được lấy **tỷ lệ 76,51% của U12** rồi kết luận doanh nghiệp này là gian lận; dữ liệu có thể hợp lệ về nghiệp vụ.

**Tín hiệu cần điều tra:** U12 cực lớn trên **đơn, GBV và ngày hoạt động**; U01 có **recency dài** hơn phần lớn người còn lại. Cả hai có thể là những hành vi thật, nhưng theo những lý do hoàn toàn khác.

## 6. Chọn biến bắt đầu từ “gần nhau” nghĩa là gì?

Ví dụ mục tiêu phân cụm Consumer là **mức sử dụng và mức gắn kết** trong 90 ngày. Một bản đồ biến:

| Trục hành vi | Biến có thể dùng | Ý nghĩa | Rủi ro/điều kiện |
| --- | --- | --- | --- |
| **Frequency** | `orders_90d` | Tần suất sử dụng thuê có giao dịch | Có thể trùng thông tin với GBV |
| **Monetary** | `gbv_90d_vnd` | Quy mô giao dịch đã hoàn tất | VND lớn, lệch phải, đơn lớn kéo mạnh |
| **Engagement** | `active_days_90d` | Mức độ quay lại tương tác có ý nghĩa | Cần event taxonomy và dedup tốt |
| **Recency** | `recency_days` | Bao lâu từ hoạt động meaningful cuối | **Giá trị thấp** là gần đây |
| **Tenure** | `tenure_days` | Thời gian tiếp xúc sản phẩm | Dùng **eligibility/audit**, chưa chắc phù hợp làm feature |
| **Acquisition** | `channel` | Kênh marketing ban đầu | Có thể gây cụm chủ yếu theo channel |
| **Account type** | `account_type` | Consumer/Business là cơ chế sử dụng khác nhau | Dùng để **chọn quần thể**, không ép thành khoảng cách số |
| **Định danh** | `user_id` | Khóa ghép và theo dõi | **Không bao giờ** xem số/chuỗi ID là thuộc tính hành vi |
| **Outcome tương lai** | `retained_next_30d`, `next_90d_gbv` | Đánh giá khả năng hữu ích sau này | **Không đưa vào feature nếu đo tại window_end** |

Tiêu chí chọn biến tốt:

1. **Liên quan quyết định:** nhóm khác nhau có thể cần chính sách/chăm sóc khác nhau?
2. **Có sẵn ở thời điểm phân khúc:** nếu vận hành vào 01/09, không dùng GBV tháng 10.
3. **Cùng đơn vị đối tượng:** user features một hàng/user, không trộn đơn hàng và người.
4. **Đủ độ phủ, chất lượng và ổn định:** định nghĩa giữa các nền tảng/phiên bản có đồng nhất?
5. **Không dư thừa quá mức:** thêm ba biến rất tương quan có thể vô tình nhân trọng số một khía cạnh.
6. **Diễn giải và hành động được:** segment có thể truyền đạt và phục vụ sản phẩm.
7. **Tuân thủ quyền riêng tư/công bằng:** không dùng thông tin nhạy cảm hoặc proxy gây bất lợi không có cơ sở.

**Chọn biến là một quyết định mô hình hóa** có thể quan trọng hơn lựa chọn \(k\) của K-means.

## 7. Tránh leakage và “chọn biến bằng hậu quả”

Một phân khúc được chốt tại `01/09` rồi dùng để kiểm tra liệu người dùng có giữ chân trong tháng 9 hay không. Các biến sau **không được** đưa vào X của phân cụm ở `01/09`:

- `retained_d30_after_sep_01`.
- `gbv_completed_after_sep_01`.
- `churn_label_from_september`.
- `last_support_ticket_in_october` nếu dữ liệu chưa xảy ra.
- `campaign_response_after_assignment` khi muốn đánh giá chiến dịch trên các cụm.

Vấn đề gọi là **temporal leakage / look-ahead bias**: sử dụng tương lai để tạo nhóm rồi tuyên bố nhóm ấy “dự báo tốt”.

Một dạng tinh vi hơn: dùng “số lần nhận khuyến mại” làm feature để so xem phân khúc có **độc lập với khuyến mại** hay không; vì đây là biến chịu ảnh hưởng trực tiếp của treatment, cụm có thể chỉ phản ánh ai đã được tác động.

Nếu một biến được dùng làm **nhãn đánh giá bên ngoài** (*external validation*, ví dụ retention tương lai), phải giữ nó ngoài pipeline `fit`, chỉ ghép sau và đánh giá trên thời gian đủ follow-up. Kết quả còn là **association**, không phải bằng chứng nhãn cụm **gây** retention.

## 8. Dữ liệu số lớn không đồng nghĩa biến quan trọng hơn

Khoảng cách Euclidean trên vector \(x_i\):

\[
d(x_i,x_j)=\sqrt{\sum_{p=1}^{P}(x_{ip}-x_{jp})^2}.
\]

Với U02 và U03 từ bảng:

| Biến | U02 | U03 | Chênh tuyệt đối |
| --- | ---: | ---: | ---: |
| Orders | 1 | 1 | **0** |
| GBV (VND) | 400.000 | 650.000 | **250.000** |
| Active days | 3 | 4 | **1** |
| Recency days | 20 | 12 | **8** |

Nếu nạp thẳng tất cả bốn biến số theo đơn vị gốc:

\[
d(U02,U03)=\sqrt{0^2+250.000^2+1^2+8^2}
\approx\boxed{250.000}.
\]

Gần như **toàn bộ khoảng cách** đến từ GBV. Điều này không có nghĩa “khác 250.000 đồng quan trọng gấp 31.250 lần khác 8 ngày”; đây chỉ là **hệ quả đơn vị đo không đồng nhất**.

Đổi GBV từ VND thành triệu VND cũng **chưa đủ**, vì lúc ấy recency 8 ngày có thể lại lớn hơn chênh 0,25 triệu. Cần chọn cách chuẩn hóa sao cho **khoảng cách phản ánh ý nghĩa kinh doanh**, không chỉ giá trị của đơn vị.

## 9. Biến trùng thông tin có thể âm thầm được tính nhiều lần

Trong bộ dữ liệu nhỏ này, số đơn và tổng GBV có xu hướng cùng tăng. Nếu đưa đồng thời:

- `orders_90d`,
- `gbv_90d_vnd`,
- `orders_per_month` suy ra trực tiếp từ `orders_90d/3`,
- `average_order_value` suy từ GBV/order,

thì mô hình có thể cho **trục giao dịch** nhiều quyền quyết định khoảng cách, dù người phân tích nghĩ đã chọn “bốn chiều khác nhau”.

Trước phân cụm, nên:

1. Xem **scatterplot, tương quan Spearman/Pearson và ma trận missing** sau khi đã kiểm grain.
2. Đánh giá ý nghĩa của từng biến: **frequency và monetary** khác nhau về kinh doanh, dù tương quan.
3. Loại biến **bản sao toán học** hoặc cân nhắc trọng số cấp nhóm đặc trưng.
4. Chạy phân tích nhạy cảm **có/không có** monetary, hoặc dùng tổng trọng số cho cả nhóm giao dịch.
5. Nếu dùng PCA/UMAP để giảm chiều, ghi rõ mô hình khoảng cách và khả năng diễn giải bị đổi; không xem các thành phần chính là “lý do khách hàng” tự nhiên.

**Khi monetary và frequency đều quan trọng**, có thể giữ cả hai nhưng áp **trọng số thiết kế trước**, ví dụ frequency \(0,5\), monetary \(0,5\) trong một trục *transaction behavior*, rồi phân bổ ngân sách trọng số cho engagement và recency. Những trọng số cần được đánh giá bằng độ ổn định và mục đích sử dụng, **không thử đến khi cụm trông đẹp**.

## 10. Quy trình chọn và chuẩn hóa: kiểm trước, biến đổi sau

Một pipeline có thể kiểm toán:

~~~mermaid
flowchart TD
    A["Business objective / target population"] --> B["Snapshot 90d đúng grain user"]
    B --> C["Validate timestamps / keys / units"]
    C --> D["Missingness, error, duplicates, exposure"]
    D --> E["Review outliers & account types"]
    E --> F["Choose eligible rows & features"]
    F --> G["Log / cap only by approved policy"]
    G --> H["Fit scaler on reference population"]
    H --> I["Cluster / evaluate / profile"]
    I --> J["Stability & business validity"]
    J --> K["Versioned assignment and monitoring"]
~~~

**Không có một “thứ tự chuẩn mọi trường hợp”**: lỗi nguồn dữ liệu phải xử lý trước; khi nào winsorize và scale còn tùy thiết kế. Nhưng phải tránh **fit scaler trên dữ liệu của tương lai** nếu muốn so cụm qua thời gian.

Ví dụ pipeline cho hành vi có độ lệch phải:

\[
\begin{aligned}
f_{\mathrm{orders}}&=\log(1+\mathrm{orders}_{90d}),\\
f_{\mathrm{gbv}}&=\log(1+\mathrm{GBV}_{90d}/1.000.000),\\
f_{\mathrm{activity}}&=\log(1+\mathrm{activeDays}_{90d}),\\
f_{\mathrm{recency}}&=\log(1+\mathrm{recencyDays}).
\end{aligned}
\]

Sau đó mới áp StandardScaler cho **Consumer reference population**. Đây là **một lựa chọn minh họa**, không phải công thức bắt buộc.

## 11. Log1p: giảm tác động đuôi phải nhưng không loại bỏ ngoại lệ

Với \(x\ge0\):

\[
\mathrm{log1p}(x)=\ln(1+x).
\]

Lý do:

- \(\log(0)\) không xác định nhưng \(\mathrm{log1p}(0)=0\).
- Khi \(x\) lớn, khoảng cách giữa hai giá trị theo **hệ số nhân** được nén hơn so với thang tuyến tính.
- Phù hợp với count, số tiền không âm và các đặc trưng dương lệch phải nếu mục tiêu khoảng cách cho phép.

Ví dụ GBV tính bằng **triệu VND**:

\[
\mathrm{log1p}(8,4)=\ln(9,4)\approx2,241
\]

cho U11, còn:

\[
\mathrm{log1p}(120)=\ln(121)\approx4,796
\]

cho U12. Giá trị log đã **giảm chênh độ lớn**, nhưng U12 vẫn rất khác 11 Consumer.

**Cực kỳ quan trọng về đơn vị:** \(\log(1+\mathrm{GBV\ in\ VND})\) không bằng \(\log(1+\mathrm{GBV\ in\ million\ VND})\). Với **số 0**, cách chọn đơn vị thậm chí làm thay đổi tỷ trọng tương đối giữa các user. Hãy chốt VND → triệu VND **trước** khi log, gắn version của phép biến đổi và giữ nguyên khi scoring.

Log1p **không tự chữa** giá trị âm do hoàn tiền hoặc điều chỉnh. Cần quyết định metric gross/net và logic giá trị âm trước; không âm thầm lấy `abs(x)` hoặc `clip(lower=0)` để né lỗi.
## 12. StandardScaler: so độ lệch so với trung bình, không đảm bảo hết ngoại lệ

Với một biến liên tục \(x\), StandardScaler thường sử dụng:

\[
z_i=\frac{x_i-\bar x}{s},\qquad
s=\sqrt{\frac{1}{n}\sum_{i=1}^{n}(x_i-\bar x)^2}.
\]

Kết quả trên **tập dùng để fit** có trung bình xấp xỉ 0, độ lệch chuẩn theo công thức trên xấp xỉ 1 nếu phương sai khác 0. Đó **không phải** điều kiện phân phối chuẩn hoặc bằng chứng các điểm ở xa đã biến mất.

Đặc biệt:

- U12 có GBV **120 triệu**, kéo cả \(\bar x\) và \(s\) của cột monetary.
- Vì cùng một \(s\) được dùng cho mọi user, chênh GBV giữa các Consumer có thể trở thành khoảng cách chuẩn hóa rất nhỏ khi U12 được fit chung.
- Nếu một biến có **variance = 0**, nó không giúp phân biệt user; scikit-learn có thể giữ biến hằng dưới dạng cột 0 sau chuẩn hóa, nhưng nên **loại khỏi feature list** nếu không có lý do nghiệp vụ.
- Nếu dùng mẫu nhỏ, mean/sd là ước lượng kém ổn định; không xem \(\bar x,s\) là hằng số vĩnh viễn cho mọi kỳ.

Một sai lầm phổ biến là viết: “Đã dùng StandardScaler nên outlier không còn ảnh hưởng đến K-means.” Thực tế, StandardScaler **cũng bị ảnh hưởng bởi outlier**, và K-means tối thiểu hóa **tổng bình phương khoảng cách**, nên điểm xa vẫn có thể ảnh hưởng mạnh tới tâm cụm.

### Fit ở đâu?

Nếu phân cụm **Consumer tại mốc tham chiếu 01/09**, mean/sd phải được **fit chỉ trên Consumer ở reference snapshot** theo chính sách quần thể đó. Khi cần gán cụm cho một kỳ mới, dùng **đúng scaler đã lưu**; không `fit_transform` lại mỗi tháng rồi giả sử các tâm cụm giữ cùng nghĩa.

## 13. MinMaxScaler và RobustScaler: lựa chọn khác, không phải thuốc chữa mọi ca

Hai cách thường gặp:

| Cách | Công thức | Ưu điểm | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| **MinMax** | \((x-\min)/( \max-\min)\) | Giá trị fit thường nằm trong [0,1] | Rất nhạy min/max; dữ liệu mới có thể ngoài [0,1] |
| **Standard** | \((x-\bar x)/s\) | So trên thang độ lệch chuẩn; tiện cho khoảng cách | Mean và sd nhạy ngoại lệ |
| **Robust** | \((x-Q_2)/(Q_3-Q_1)\) | Dựa median/IQR, đỡ bị kéo **tham số thang đo** bởi outlier | Chính outlier vẫn nằm rất xa, có thể chi phối K-means |
| **Log1p + Standard** | Log tiền/count không âm rồi chuẩn hóa | Giảm đuôi phải trước khi scale | Kết quả phụ thuộc đơn vị, giới hạn và cấu trúc dữ liệu |

Với chính 12 giá trị GBV trong bài (đơn vị triệu VND), các phân vị theo **nội suy tuyến tính** là:

\[
Q_1=1,0625;\quad Q_2=2,85;\quad Q_3=6,70,
\]

\[
IQR=6,70-1,0625=\boxed{5,6375\ \text{triệu VND}}.
\]

Robust score của U12 nếu **fit trên cả 12 user**:

\[
\frac{120-2,85}{5,6375}\approx\boxed{20,78}.
\]

U12 vẫn cách tâm rất xa trên thang Robust. **RobustScaler không loại dữ liệu ngoại lệ; nó chỉ thay cách ước lượng tâm và tỷ lệ.** Nếu mục tiêu là phân cụm hành vi cá nhân, cần quyết định **quần thể Business/Consumer** hoặc xem xét thuật toán khác, không chỉ thay scaler.

### Khi nào dùng scaler nào?

- Count/GBV có đuôi phải, không âm: xem **log1p trước**, rồi cân nhắc Standard hoặc Robust trên **quần thể mục tiêu**.
- Distribution tương đối đối xứng, ít outlier và metric có ý nghĩa: Standard có thể đủ.
- Cần so cùng một feature schema trong nhiều kỳ: quan trọng nhất là **fit trên reference và giữ cố định**, dù dùng scaler nào.
- Nếu có hỗn hợp số/categorical/chuỗi: Euclidean thuần trên mã category gán số nguyên **không phù hợp**; dùng cách mã hóa hoặc khoảng cách cho mixed data.

Một scaler có thể thay thứ tự khoảng cách giữa các cặp user. Không có bảo đảm “Robust luôn tốt hơn Standard” hoặc “MinMax luôn an toàn hơn khi tính K-means”.

## 14. Phát hiện ngoại lệ đơn biến bằng IQR: hai câu chuyện khác nhau

Quy tắc **Tukey 1,5×IQR** thường dùng để **đánh dấu cần xem xét**, không phải quyết định xóa:

\[
L=Q_1-1,5(Q_3-Q_1),\qquad
U=Q_3+1,5(Q_3-Q_1).
\]

Một điểm bị flag nếu \(x<L\) hoặc \(x>U\). Với \(n=12\), cách tính phân vị phụ thuộc phương pháp nội suy; bài chọn `pandas.quantile` mặc định **linear**. Không dùng quy tắc này như kiểm định gian lận hay giả định phân phối chuẩn.

### 14.1. GBV: U12 vượt xa ngưỡng trên

Các GBV đã sắp xếp (triệu VND):

\[
0;\ 0,40;\ 0,65;\ 1,20;\ 2,40;\ 2,70;\
3,00;\ 4,50;\ 6,60;\ 7,00;\ 8,40;\ 120,00.
\]

Phân vị:

\[
Q_1=1,0625,\quad Q_3=6,70,\quad IQR=5,6375.
\]

Ngưỡng trên:

\[
U_{\mathrm{GBV}}=6,70+1,5(5,6375)
=\boxed{15,15625\ \text{triệu VND}}.
\]

**U12=120 triệu** vượt ngưỡng nên được flag. Điều đó chỉ nêu “khác thường so với 11 user còn lại”, chưa phân biệt khách enterprise, lỗi nhân 1.000, gian lận, hay một order hợp lệ rất lớn.

### 14.2. Orders: U12 cũng vượt ngưỡng

Các order counts sắp xếp:

\[
0;1;1;2;3;3;4;5;6;7;8;60.
\]

\[
Q_1=1,75;\quad Q_3=6,25;\quad IQR=4,50;
\]

\[
U_{\mathrm{orders}}=6,25+1,5(4,50)
=\boxed{13,00}.
\]

**U12=60** vượt ngưỡng orders. Việc đồng thời bất thường trên **orders và GBV** phù hợp giả thuyết có quy mô sử dụng khác, nhưng chưa chứng minh nguyên nhân.

### 14.3. Active days: U12 có 70 ngày

\[
Q_1=4,75;\quad Q_3=18,50;\quad IQR=13,75;
\]

\[
U_{\mathrm{activeDays}}=18,50+1,5(13,75)
=\boxed{39,125}.
\]

**U12=70** tiếp tục bị flag. Trong khi mọi giá trị **≤90** vẫn hoàn toàn có thể là dữ liệu hợp lệ cho cửa sổ 90 ngày.

### 14.4. Recency: U01 là ngoại lệ *ngủ lâu*, không phải lỗi

Recency được sắp:

\[
0;1;2;3;4;5;7;8;9;12;20;35.
\]

\[
Q_1=2,75;\quad Q_3=9,75;\quad IQR=7;
\]

\[
U_{\mathrm{recency}}=9,75+1,5(7)
=\boxed{20,25\ \text{ngày}}.
\]

**U01=35 ngày** vượt ngưỡng. Nhưng U01 có **1 ngày hoạt động**, **0 đơn** trong 90 ngày — một người ít dùng thật có thể là **persona quan trọng để nghiên cứu**. Xóa U01 chỉ vì recency cao sẽ mất đúng nhóm “đã rời xa sản phẩm” mà nhóm kinh doanh cần hiểu.

**Đây là hai loại outlier khác nhau trong một bảng:** U12 thuộc nhóm nghiệp vụ Business; U01 là Consumer có hành vi ít gần đây. Cùng bị gắn cờ bằng thống kê không có nghĩa phải xử lý giống nhau.

## 15. Ba câu hỏi phải hỏi trước khi sửa một điểm bất thường

### A. Có phải lỗi dữ liệu không?

Ví dụ:

- GBV bị đọc từ **nghìn VND thành VND**, hoặc từ VND thành đồng lẻ khác.
- Một order `COMPLETED` được nhân bởi nhiều event retry/join order–order_items.
- Tính tiền từ nhiều currency mà quên quy đổi.
- `active_days_90d=180` trong cửa sổ chỉ có 90 ngày.
- `recency_days<0`, `tenure_days<0`, thiếu `user_id`.
- Event time thuộc tháng 10 nhưng được cộng vào snapshot 01/09.

**Nếu xác định được lỗi:** sửa upstream hoặc quarantine và ghi lý do; không “cắt” giá trị cho đẹp biểu đồ rồi che lỗi.

### B. Dữ liệu đúng nhưng là nhóm nghiệp vụ khác?

U12 có `account_type=Business` đã được xác minh trước thời điểm chốt, với 60 đơn và 120 triệu GBV; nếu đó là hợp đồng thuê của một đội dự án/công ty, **mức lớn có thể đúng**.

**Nếu mục tiêu là phân cụm Consumer:** đưa Business ra **population riêng theo policy được định nghĩa trước**, chứ không coi họ là “dữ liệu sai”. Báo tỷ lệ và giá trị bị tách khỏi phân tích.

**Nếu mục tiêu là toàn bộ user:** cân nhắc phân cụm phân tầng Consumer/Business hoặc thuật toán/feature phù hợp; không bí mật bỏ Business.

### C. Dữ liệu đúng và thuộc nhóm mục tiêu, nhưng cực đoan?

U01 có recency 35 ngày, 0 đơn. Đây có thể là user mất hứng thú, kẹt onboarding hoặc chỉ thỉnh thoảng thuê. **Nên giữ** để mô tả khác biệt hành vi Consumer. Nếu dùng kỹ thuật capping/robust transform để giảm ảnh hưởng khoảng cách, phải cân nhắc có làm mất ý nghĩa “đã không quay lại lâu” không.

**Chính sách minh họa của bài:** giữ U01 trong Consumer; tách U12 sang báo cáo Business theo `account_type` tiền định, ghi rõ U12 **không bị xóa khỏi số liệu tổng kinh doanh**.

## 16. Quyết định về U12: tách quần thể khác xóa ngoại lệ

| Lựa chọn | Tác động | Khi nào hợp lý? | Rủi ro |
| --- | --- | --- | --- |
| **Gộp cả 12 user** rồi K-means | U12 có thể tạo cụm một người hoặc làm méo tâm | Mục tiêu là toàn bộ account và có thiết kế distance phù hợp | Cụm cá nhân có thể bị che |
| **Chỉ fit Consumer 11 user; profile Business riêng** | Khoảng cách được học từ hành vi Consumer | Mục tiêu hỗ trợ **khách cá nhân** | Không được tuyên bố mô hình đại diện mọi account |
| **Log1p rồi fit cả 12** | Độ lệch phải được nén | Nhóm hành vi có trục đo liên tục giữa account types | Business vẫn có thể xa; giới hạn hoạt động khác |
| **Winsorize theo cap được công bố** | Giảm ảnh hưởng tail trên một số biến | Cap có ý nghĩa nghiệp vụ và mục đích distance rõ | Mất khác biệt tiền lớn, có thể gộp không phù hợp |
| **Dùng medoid/density/hierarchical** | Đổi giả định cụm và độ nhạy outlier | Dạng dữ liệu không hợp spherical K-means | Không tự giải quyết chọn quần thể, mẫu, feature |

Trong bài, chọn **Consumer 11 user** để fit mô hình ví dụ. Giữ dòng Business trong **raw snapshot/QA/reporting** và có thể phát triển segmentation Business riêng khi đủ mẫu.

### Công bố hậu quả của việc tách

Từ 12 user:

\[
\text{Excluded from Consumer fit}=\boxed{1/12=8,33\% \text{ accounts}},
\]

nhưng account đó chiếm:

\[
\boxed{60\% \text{ orders}},\qquad
\boxed{76,51\% \text{ GBV}}.
\]

**Đừng nói “mô hình Consumer bao phủ 91,67% doanh thu”**: 11/12 là tỷ lệ **account**, không phải tỷ lệ tiền. GBV thuộc Consumer chỉ **36,85/156,85≈23,49%** của toàn bộ bảng. Các mẫu số phải được tách.

## 17. Capping / winsorization: biến đổi có chính sách, không phải chữa nhầm đơn vị

**Winsorization** thay các giá trị dưới/ trên ngưỡng bằng giới hạn được chốt trước, thay vì xóa hàng:

\[
x_i^{cap}=\min\{\max(x_i,L),U\}.
\]

Ví dụ giả định nếu mục tiêu đã cho phép **giới hạn feature GBV ở 10 triệu VND** cho khoảng cách Consumer, một user hợp lệ GBV 12 triệu sẽ được mã hóa 10 triệu cho **feature**, nhưng **tổng GBV báo cáo vẫn phải là 12 triệu**. Không ghi đè tiền gốc.

Không được:

- Dùng ngưỡng cap tìm ra bằng cách tối ưu silhouette trên nhiều thử nghiệm rồi giả vờ “policy từ trước”.
- Coi giá trị vượt cap là gian lận hoặc lỗi, khi chỉ là extreme valid.
- Capping **U12 Business** để ép nó “trông như Consumer” nếu bản chất nghiệp vụ khác.
- Áp cap cho biến **recency** mà không kiểm tra liệu 35 ngày rời xa có phải tín hiệu kinh doanh cần giữ.

**Cách làm tái lập:** lưu `original_value`, `feature_value`, `transform_version`, ngưỡng cap, lý do, tỷ lệ bị cap và tác động lên kết quả.

Nếu cap học từ phân vị trên reference, **chỉ fit threshold trên tập reference**, lưu cố định cho giai đoạn scoring; không cập nhật cap theo dữ liệu tương lai mà không version lại model.

## 18. Thiếu dữ liệu: phân biệt số 0 thật với không quan sát được

Cần phân loại missing theo **quy trình tạo biến**, không chỉ gọi `fillna(0)`.

| Trường hợp | Giá trị phù hợp | Vì sao |
| --- | --- | --- |
| User không có đơn hoàn tất trong kỳ, nguồn order đủ | `orders_90d=0`, `gbv_90d_vnd=0` | Zero nghiệp vụ thật |
| User có 0 đơn nên average order value không xác định | `aov_vnd=NULL` + chỉ dấu thiếu | **0/0 không có ý nghĩa** |
| User không có event meaningful, nguồn event đủ | `active_days_90d=0`; `recency_days` không xác định trong window | Không được ghi recency=0, vì 0 nghĩa **rất gần đây** |
| Một ngày pipeline event bị mất | Missing/quality flag, không tự 0 | Thiếu nguồn khác không hoạt động |
| `account_type` chưa được xác minh | Unknown/need resolution | Không tự suy Consumer từ số tiền nhỏ |
| Thiếu kênh signup | Unknown category và monitoring | Không bỏ người khỏi mẫu số khi chỉ dùng channel để profile |
| Thời gian quan sát chưa đủ 90 ngày | Loại theo eligibility hoặc rate/exposure | Không coi thiếu thời gian là không hoạt động |

### Khi recency không xác định: ba cách xử lý có cân nhắc

1. **Biến riêng:** `has_meaningful_activity_90d=0`; mã hóa recency bằng một sentinel được chốt (ví dụ **91 ngày**) và giữ indicator, hiểu rõ 91 là **quy ước kỹ thuật**, không là ngày hoạt động thật.
2. **Nhóm no-activity riêng:** nếu rất nhiều user không hoạt động và mục tiêu hành động khác rõ, có thể phân tầng trước khi cluster.
3. **Imputation theo chính sách:** dùng median của reference nếu giả định thiếu at random hợp lý; phải giữ missing indicator và kiểm tính nhạy cảm.

Trong bộ dữ liệu **12 người chính**, mọi user đều có **≥1 ngày meaningful activity** và `recency_days` được ghi đầy đủ, nên không cần thêm sentinel và **không đổi tổng ở mục 5**.

**Đừng chọn imputation chỉ vì thư viện không nhận NaN.** Thay thế phải tương ứng với nguyên nhân missing, được kiểm trên dữ liệu thật và có logging.

## 19. Biến phân loại: tránh tạo “thứ bậc giả”

Nếu đưa `channel` hay `region` vào K-means, không mã hóa:

~~~text
Organic=1
Paid=2
Referral=3
~~~

và coi khoảng cách \(3-1=2\) lớn gấp đôi \(2-1=1\), vì các category **không có thứ tự khoảng cách** tự nhiên.

Cách tiếp cận:

- **One-hot encoding** có thể biểu diễn danh mục, nhưng một khối gồm nhiều dummy có thể **đè trọng số** của numeric features. Dùng weighting và đánh giá độ ổn định.
- **Gower distance / k-prototypes / distance được thiết kế** có thể phù hợp mixed numeric-categorical hơn, tùy mục tiêu.
- Biến channel có thể dùng **chỉ để profile hậu phân cụm**: xem cụm nào có bao nhiêu Organic/Paid, có phải mô hình chỉ phản ánh marketing mix?
- Các danh mục hiếm nên có chính sách rõ cho `Unknown/Other` và category mới khi scoring.
- Không tự sử dụng thuộc tính nhạy cảm hoặc các proxy khiến người dùng bị đối xử bất công chỉ vì phân cụm.

**Account type trong ví dụ dùng làm eligibility/stratification**, nên **không** nạp `Consumer=0, Business=1` vào vector Euclidean để “sửa” tác động của U12.

## 20. Chuẩn hóa cần đi cùng tư duy về trọng số feature

Sau log/scale, bốn feature có thể có phương sai xấp xỉ 1. Nhưng **bằng nhau về phương sai không có nghĩa bằng nhau về giá trị kinh doanh**.

Ví dụ giả định:

\[
d_w(x_i,x_j)^2
=\sum_p w_p(z_{ip}-z_{jp})^2,\qquad w_p\ge0.
\]

Có thể thiết kế:

| Feature | Trọng số ví dụ | Câu hỏi đằng sau |
| --- | ---: | --- |
| Log orders | 0,25 | Frequency |
| Log GBV | 0,25 | Monetary, cùng họ giao dịch |
| Log active days | 0,25 | Engagement |
| Log recency | 0,25 | Recency |

Hoặc chọn trọng số **0,20 orders, 0,20 GBV, 0,30 activity, 0,30 recency** nếu bài toán ưu tiên hành vi quay lại hơn quy mô giao dịch.

**Hai bộ trên là ví dụ, không phải trọng số tối ưu.** Nếu triển khai trên nhiều cohort, cần tính ổn định phân cụm, khả năng diễn giải và hiệu quả can thiệp kiểm chứng; không chỉ chọn tỷ trọng vì đã “muốn” nhìn thấy một nhóm high-value.

Trong K-means Euclidean, trọng số trong **khoảng cách bình phương** có thể đưa vào bằng **nhân mỗi cột chuẩn hóa với \(\sqrt{w_p}\)**. Nếu nhân trực tiếp với \(w_p\), đóng góp vào bình phương khoảng cách sẽ thành \(w_p^2\), **khác điều đã định nghĩa**.

Với toàn bộ bốn biến có dấu khác nhau:

- Orders/GBV/active lớn thường thể hiện mức sử dụng cao.
- Recency **nhỏ** thường là hành động gần đây.

Có thể giữ recency gốc trên thang log chuẩn hóa và diễn giải “giá trị cao = lâu không quay lại”; đừng đảo dấu rồi quên cập nhật tên feature và logic profiling.

## 21. Thứ tự fit–transform và tránh rò rỉ từ kỳ tương lai

Cách thiết kế an toàn:

~~~text
[Ref snapshot 01/09/2026: Consumer hợp lệ]
           |
    [feature definitions v1]
           |
    [log1p, rule missing/cap]
           |
    [FIT scaler trên Consumer ref]
           |
    [FIT K-means trên transformed ref]
           |
    [lưu scaler + centers + feature order + version]
           |
[Snapshot tháng sau, đủ maturity, cùng schema]
           |
    [TRANSFORM bằng scaler cũ]
           |
    [PREDICT bằng centers cũ]
           |
    [monitor drift, unknown, outliers, assignment stability]
~~~

**Vì sao không fit lại vô thức?** Nếu tái tính mean/scale và tâm cụm mỗi tháng, cụm số `0` có thể đại diện người rất khác tháng trước. So `cluster_0` giữa hai lần fit mà không matching/profile sẽ tạo biến động giả.

Khi cần **refit**, lưu model version mới, giải thích đổi quy tắc, so các profile trên **cùng reference holdout** và thiết kế chuyển tiếp nhãn.

**Không có ground-truth cluster label tự nhiên.** Tên “High Value” là diễn giải hậu huấn luyện, cần được người nghiệp vụ kiểm tra và không được dùng như một nhãn định kiến về người dùng.
## 22. Python/pandas: tạo đúng dữ liệu học tập, kiểm tra grain và đơn vị

Đoạn Python sau **tự chứa**, không cần file ngoài. Cần môi trường Python có `pandas`, `numpy` và `scikit-learn` cho phần mô hình ở các mục sau.

~~~python
import numpy as np
import pandas as pd

rows = [
    # user_id, account_type, channel,
    # orders_90d, gbv_90d_vnd, active_days_90d,
    # recency_days, tenure_days
    ("U01", "Consumer", "Paid",    0,         0,  1, 35, 140),
    ("U02", "Consumer", "Organic", 1,    400000,  3, 20, 120),
    ("U03", "Consumer", "Paid",    1,    650000,  4, 12, 140),
    ("U04", "Consumer", "Organic", 2,   1200000,  5,  9, 190),
    ("U05", "Consumer", "Paid",    3,   2400000,  9,  7, 200),
    ("U06", "Consumer", "Organic", 4,   3000000, 11,  5, 210),
    ("U07", "Consumer", "Paid",    3,   2700000, 10,  8, 250),
    ("U08", "Consumer", "Organic", 5,   4500000, 14,  4, 300),
    ("U09", "Consumer", "Organic", 7,   7000000, 18,  3, 340),
    ("U10", "Consumer", "Paid",    6,   6600000, 20,  2, 390),
    ("U11", "Consumer", "Organic", 8,   8400000, 22,  1, 430),
    ("U12", "Business", "Paid",   60, 120000000, 70,  0, 500),
]

cols = [
    "user_id", "account_type", "channel",
    "orders_90d", "gbv_90d_vnd", "active_days_90d",
    "recency_days", "tenure_days",
]
raw = pd.DataFrame(rows, columns=cols)

# Tiền là VND nguyên; các count/date-differences là số nguyên.
for col in [
    "orders_90d", "gbv_90d_vnd", "active_days_90d",
    "recency_days", "tenure_days",
]:
    raw[col] = raw[col].astype("int64")

assert len(raw) == 12
assert raw["user_id"].is_unique
assert raw["account_type"].value_counts().to_dict() == {
    "Consumer": 11, "Business": 1
}
assert set(raw["channel"]) == {"Organic", "Paid"}
assert (raw["tenure_days"] >= 90).all()
assert (raw["orders_90d"] >= 0).all()
assert (raw["gbv_90d_vnd"] >= 0).all()
assert raw["active_days_90d"].between(0, 90).all()
assert raw["recency_days"].between(0, 90).all()
assert raw[cols].notna().all().all()
assert raw["orders_90d"].sum() == 100
assert raw["gbv_90d_vnd"].sum() == 156_850_000
assert raw["active_days_90d"].sum() == 187

# Đối soát chi tiết người chưa giao dịch và ngoại lệ doanh nghiệp.
assert raw.loc[raw["user_id"] == "U01", "orders_90d"].iat[0] == 0
assert raw.loc[raw["user_id"] == "U01", "gbv_90d_vnd"].iat[0] == 0
assert raw.loc[raw["user_id"] == "U12", "gbv_90d_vnd"].iat[0] == 120_000_000

print(raw)
print("N users:", len(raw))
print("Total completed orders:", raw["orders_90d"].sum())
print("Total GBV VND:", raw["gbv_90d_vnd"].sum())
~~~

**Không đổi định nghĩa `orders` sau khi có kết quả:** 100 là **đơn COMPLETED**, không phải 100 lần click `booking_started`. Nếu hệ thống có order cancellation/revision, phải chốt thế nào là completed hợp lệ tại cutoff trước khi tổng hợp.

## 23. Python: khám phá phân phối và đối soát số mô tả

Tiếp tục dùng `raw` ở mục 22.

~~~python
order_sum = int(raw["orders_90d"].sum())
gbv_sum = int(raw["gbv_90d_vnd"].sum())

assert order_sum == 100
assert gbv_sum == 156_850_000

assert np.isclose(raw["orders_90d"].mean(), 100 / 12)
assert np.isclose(raw["orders_90d"].median(), 3.5)
assert np.isclose(raw["gbv_90d_vnd"].mean(), 156_850_000 / 12)
assert np.isclose(raw["gbv_90d_vnd"].median(), 2_850_000)

consumer = raw.loc[
    raw["account_type"].eq("Consumer")
].copy()
business = raw.loc[
    raw["account_type"].eq("Business")
].copy()

assert len(consumer) == 11
assert len(business) == 1
assert consumer["orders_90d"].sum() == 40
assert consumer["gbv_90d_vnd"].sum() == 36_850_000
assert business["orders_90d"].sum() == 60
assert business["gbv_90d_vnd"].sum() == 120_000_000
assert np.isclose(120_000_000 / gbv_sum, 0.7650621613)

print(raw[[
    "orders_90d", "gbv_90d_vnd",
    "active_days_90d", "recency_days"
]].describe(percentiles=[.25, .5, .75]))

print("Consumer accounts:", len(consumer))
print("Business share of raw GBV:", 100 * 120_000_000 / gbv_sum, "%")
~~~

### Biểu đồ nên quan sát trước thuật toán

- **Histogram/boxplot GBV** theo thang gốc và `log1p(GBV/1e6)`; nhãn tiền phải giữ đơn vị.
- **Scatter orders × GBV**, dùng màu `account_type` để xem U12 thuộc kiểu sử dụng nào.
- **Scatter active days × recency**, xem có user ít hoạt động nhưng vừa quay lại hay không.
- **Tương quan Spearman** sau khi hiểu semantics, tránh quyết định chỉ từ Pearson bị outlier kéo mạnh.
- **Bar missingness** và tỷ lệ không đủ 90 ngày (ở bộ này là 0).
- **Nhóm channel** sau khi đảm bảo account_type đúng, để thấy kênh có làm cụm bị lệch hay không.

Nếu có biểu đồ log, đừng dùng `np.log(x)` trực tiếp với các giá trị 0 của U01; dùng `np.log1p` theo policy.

## 24. Python: đánh dấu IQR, nhưng chưa xóa bất kỳ user nào

~~~python
def iqr_review(frame, col):
    q1 = float(frame[col].quantile(0.25, interpolation="linear"))
    q3 = float(frame[col].quantile(0.75, interpolation="linear"))
    iqr = q3 - q1
    low = q1 - 1.5 * iqr
    high = q3 + 1.5 * iqr
    flags = frame[col].lt(low) | frame[col].gt(high)

    return {
        "column": col, "q1": q1, "q3": q3,
        "iqr": iqr, "lower_fence": low, "upper_fence": high,
        "flagged_users": frame.loc[flags, "user_id"].tolist(),
    }

review = {
    col: iqr_review(raw, col)
    for col in [
        "gbv_90d_vnd", "orders_90d",
        "active_days_90d", "recency_days"
    ]
}

assert np.isclose(review["gbv_90d_vnd"]["q1"], 1_062_500)
assert np.isclose(review["gbv_90d_vnd"]["q3"], 6_700_000)
assert np.isclose(review["gbv_90d_vnd"]["upper_fence"], 15_156_250)
assert review["gbv_90d_vnd"]["flagged_users"] == ["U12"]

assert np.isclose(review["orders_90d"]["upper_fence"], 13)
assert review["orders_90d"]["flagged_users"] == ["U12"]

assert np.isclose(review["active_days_90d"]["upper_fence"], 39.125)
assert review["active_days_90d"]["flagged_users"] == ["U12"]

assert np.isclose(review["recency_days"]["upper_fence"], 20.25)
assert review["recency_days"]["flagged_users"] == ["U01"]

for field, result in review.items():
    print(field, result)
~~~

**Đọc flag theo nghiệp vụ:** U12 được ghi nhận là Business hợp lệ trên giả định; U01 là Consumer ít hoạt động. Không gọi `drop` ở đây. Kết quả IQR chỉ là **danh sách ưu tiên kiểm tra**.

Trong môi trường dữ liệu thật, cần bổ sung nguồn xác minh `account_type`, order lineage, số tiền, currency và log hoạt động. Nếu xác minh không được, trạng thái nên là **unresolved/quarantine** chứ không đoán hợp lệ.

## 25. Python: feature engineering + weighted scaling + K-means minh họa

Ta chủ động fit trên **11 Consumer**, giữ **U01** để mô hình có thể quan sát nhóm ít hoạt động. `channel` và `tenure_days` không dùng làm feature trong ví dụ này; chúng sẽ phục vụ kiểm tra hậu phân cụm.

~~~python
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

FEATURES = [
    "log_orders", "log_gbv_million",
    "log_active_days", "log_recency"
]
FEATURE_WEIGHTS = np.array([.20, .20, .30, .30], dtype=float)
assert np.isclose(FEATURE_WEIGHTS.sum(), 1.0)

def make_features(frame):
    x = pd.DataFrame(index=frame.index)
    x["log_orders"] = np.log1p(frame["orders_90d"].astype(float))
    x["log_gbv_million"] = np.log1p(
        frame["gbv_90d_vnd"].astype(float) / 1_000_000
    )
    x["log_active_days"] = np.log1p(
        frame["active_days_90d"].astype(float)
    )
    x["log_recency"] = np.log1p(
        frame["recency_days"].astype(float)
    )
    return x[FEATURES]

X_consumer = make_features(consumer)
assert X_consumer.shape == (11, 4)
assert np.isfinite(X_consumer.to_numpy()).all()

# Scaler được FIT trên quần thể Consumer tham chiếu.
scaler = StandardScaler()
Z = scaler.fit_transform(X_consumer)

# sqrt(weights) vì mô hình tối thiểu hóa khoảng cách bình phương.
Z_weighted = Z * np.sqrt(FEATURE_WEIGHTS)
assert np.isfinite(Z_weighted).all()

# K=3 chỉ minh họa cơ chế; 11 users quá ít để coi là sản phẩm thật.
model = KMeans(
    n_clusters=3, n_init=20, random_state=42
)
model.fit(Z_weighted)

consumer_scored = consumer.copy()
consumer_scored["cluster_id"] = model.predict(Z_weighted)
assert len(consumer_scored) == 11
assert consumer_scored["cluster_id"].notna().all()
assert consumer_scored["user_id"].is_unique

profile = (
    consumer_scored.groupby("cluster_id", as_index=False)
        .agg(
            n_users=("user_id", "size"),
            median_orders=("orders_90d", "median"),
            median_gbv_vnd=("gbv_90d_vnd", "median"),
            median_active_days=("active_days_90d", "median"),
            median_recency_days=("recency_days", "median"),
            total_gbv_vnd=("gbv_90d_vnd", "sum"),
        )
        .sort_values("median_orders")
)

assert int(profile["n_users"].sum()) == 11
assert int(profile["total_gbv_vnd"].sum()) == 36_850_000

num_labels = consumer_scored["cluster_id"].nunique()
if 1 < num_labels < len(consumer_scored):
    sil = silhouette_score(
        Z_weighted, consumer_scored["cluster_id"].to_numpy()
    )
    print("Silhouette (tiny example only):", sil)

print(consumer_scored[[
    "user_id", "orders_90d", "gbv_90d_vnd",
    "active_days_90d", "recency_days", "cluster_id"
]])
print("Cluster profile:")
print(profile)
~~~

### Những điều code này **không** hứa hẹn

- Không tuyên bố `k=3` tối ưu; 11 user là ví dụ dạy thuật toán, không đủ để đánh giá segmentation dài hạn.
- Không tuyên bố ID `0/1/2` có ý nghĩa cố định; K-means có **hoán vị nhãn tùy run/version**.
- Không khẳng định cluster nào có những ID nào trước khi **chạy trên môi trường cụ thể**; các phiên bản thư viện/khởi tạo có thể tạo nghiệm local khác.
- Không tự xem silhouette cao là nhóm kinh doanh có ích, và không suy ra “mô hình dự báo/giữ chân” từ clustering.
- Không gán **U12 Business** vào một cụm Consumer chỉ để tất cả user đều có nhãn thống nhất.

**Cách đặt tên cụm đúng:** xem profile thực tế rồi đưa tên mô tả như “ít hoạt động, chưa giao dịch” hoặc “sử dụng thường xuyên”. Ghi `model_version` bên cạnh tên, không biến ID `2` thành tên vĩnh viễn.

## 26. Python: phân tích nhạy cảm với việc gộp Business vào mô hình

Mục đích là kiểm tra xem **định nghĩa quần thể** thay đổi thì cấu trúc cụm Consumer có đổi không. Không so trực tiếp số ID cụm giữa hai lần fit; dùng metric **không phụ thuộc hoán vị nhãn** như Adjusted Rand Index (ARI) trên cùng các user Consumer.

~~~python
from sklearn.metrics import adjusted_rand_score

def fit_labels(frame, k=3):
    feats = make_features(frame)
    local_scaler = StandardScaler()
    z = local_scaler.fit_transform(feats)
    zw = z * np.sqrt(FEATURE_WEIGHTS)

    local_kmeans = KMeans(
        n_clusters=k, n_init=20, random_state=42
    )
    y = local_kmeans.fit_predict(zw)
    return y, local_scaler, local_kmeans

# Kịch bản 1: phân cụm Consumer.
labels_consumer, scale_cons, km_cons = fit_labels(consumer, k=3)

# Kịch bản 2: gộp tất cả 12 tài khoản.
labels_all, scale_all, km_all = fit_labels(raw, k=3)

# consumer giữ thứ tự U01..U11 như raw (và dùng cùng row key).
ids_all = raw["user_id"].tolist()
by_id_all = dict(zip(ids_all, labels_all))
labels_all_for_consumer = np.array([
    by_id_all[user_id] for user_id in consumer["user_id"]
])

ari = adjusted_rand_score(
    labels_consumer, labels_all_for_consumer
)
assert -1 <= ari <= 1

print("ARI of Consumer assignments (with vs without Business):", ari)
print("Cluster sizes Consumer-only:",
      np.bincount(labels_consumer))
print("Cluster sizes all 12:", np.bincount(labels_all))
print("U12 cluster in all-accounts fit:",
      by_id_all["U12"])
~~~

**Cách diễn giải:** ARI xấp xỉ 1 nghĩa hai cách chia Consumer khá giống nhau; ARI thấp hoặc âm nghĩa assignment khác rõ hoặc kém hơn ngẫu nhiên theo điều chỉnh của ARI. **Không có ngưỡng ARI phổ quát** quyết định mô hình tốt. Nếu phân tích trên \(n=11\), mọi khác biệt có thể khá nhạy với từng user.

Tại sao so bằng ARI chứ không `cluster_id`?

- Lần fit A có thể gọi một nhóm là cluster 0, lần fit B gọi **cùng nhóm ấy** là cluster 2.
- So trực tiếp `0==2` sẽ kết luận sai là thay đổi.
- ARI so quan hệ **cặp user cùng/khác cụm**, không phụ thuộc số nhãn.

Khi so qua thời gian, cần thêm **tracking account ID, feature distribution, centroid movement và semantic mapping**; ARI chỉ là một góc nhìn.

## 27. Python: scoring kỳ mới dùng transform đã fit, không fit lại

Giả sử một bảng `new_consumer_snapshot` đã qua cùng kiểm QA, exposure và field schema với `consumer`. Không cần tạo thêm bộ dữ liệu giả định mới để giải thích ý tưởng.

~~~python
def predict_consumer_segment(new_consumer_snapshot):
    # Sử dụng scaler/model đã fit ở mục 25.
    assert new_consumer_snapshot["user_id"].is_unique
    assert new_consumer_snapshot["account_type"].eq("Consumer").all()
    assert new_consumer_snapshot["tenure_days"].ge(90).all()
    assert new_consumer_snapshot["gbv_90d_vnd"].ge(0).all()
    assert new_consumer_snapshot["orders_90d"].ge(0).all()
    assert new_consumer_snapshot["recency_days"].between(0, 90).all()

    x_new = make_features(new_consumer_snapshot)
    assert list(x_new.columns) == FEATURES
    assert np.isfinite(x_new.to_numpy()).all()

    z_new = scaler.transform(x_new)  # KHÔNG fit_transform ở đây.
    zw_new = z_new * np.sqrt(FEATURE_WEIGHTS)
    return model.predict(zw_new)

# Ví dụ sanity-check: dự đoán lại chính tập Consumer reference.
replay_labels = predict_consumer_segment(consumer)
assert np.array_equal(
    replay_labels, consumer_scored["cluster_id"].to_numpy()
)
~~~

Trong production, phải lưu đồng bộ `FEATURES` theo **đúng thứ tự**, unit VND, log conversion, `FEATURE_WEIGHTS`, scaler stats, cluster centers, phiên bản thư viện và `model_version`. Một `scaler.transform` thành công **không đảm bảo** dữ liệu mới cùng semantics: nếu `gbv_vnd` trở thành nghìn VND, code vẫn chạy nhưng kết quả vô nghĩa.

### Khi nào cần refit?

- Tỷ lệ out-of-range/unknown hoặc feature drift tăng bất thường.
- Cụm trở nên không ổn định, ít user, profile không có ý nghĩa.
- Product/taxonomy thay đổi khiến feature không còn tương đương.
- Có một nhóm mới thực sự cần segmentation riêng.
- Quyết định kinh doanh đã đổi mục tiêu.

Refit cần **phê duyệt và version mới**; không tự update mỗi tuần chỉ để silhouette đẹp hơn.

## 28. R: kiểm số học, IQR và K-means trên cùng 12 user

Đoạn R dùng **base R**, không đọc file ngoài. `quantile(type=7)` tương ứng với nội suy tuyến tính ở ví dụ Python. Cách ước lượng sd trong `scale()` của base R dùng mẫu \(n-1\), còn scikit-learn StandardScaler mặc định mẫu \(n\); với 11 Consumer, hai độ lệch chuẩn khác nhau khoảng **4,88% theo hệ số tỷ lệ**. Do cùng 11 user được dùng cho mọi cột, chênh lệch này có cùng hệ số trên các chiều, nhưng thuật toán/khởi tạo K-means có thể vẫn cho nghiệm khác. Không đòi cluster ID giống nhau qua hai thư viện.

~~~r
d <- data.frame(
  user_id = sprintf("U%02d", 1:12),
  account_type = c(rep("Consumer", 11), "Business"),
  channel = c(
    "Paid", "Organic", "Paid", "Organic",
    "Paid", "Organic", "Paid", "Organic",
    "Organic", "Paid", "Organic", "Paid"
  ),
  orders_90d = c(0,1,1,2,3,4,3,5,7,6,8,60),
  gbv_90d_vnd = c(
    0,400000,650000,1200000,2400000,3000000,
    2700000,4500000,7000000,6600000,8400000,120000000
  ),
  active_days_90d = c(1,3,4,5,9,11,10,14,18,20,22,70),
  recency_days = c(35,20,12,9,7,5,8,4,3,2,1,0),
  tenure_days = c(140,120,140,190,200,210,250,300,340,390,430,500),
  stringsAsFactors = FALSE
)

stopifnot(
  nrow(d) == 12L,
  !anyDuplicated(d$user_id),
  all(d$tenure_days >= 90),
  all(d$active_days_90d <= 90),
  sum(d$orders_90d) == 100,
  sum(d$gbv_90d_vnd) == 156850000,
  sum(d$active_days_90d) == 187,
  median(d$orders_90d) == 3.5,
  median(d$gbv_90d_vnd) == 2850000
)

iqr_bounds <- function(x) {
  q <- as.numeric(quantile(x, probs = c(.25, .75), type = 7))
  iqr <- q[2] - q[1]
  c(lower = q[1]-1.5*iqr, upper = q[2]+1.5*iqr)
}

gbv_bounds <- iqr_bounds(d$gbv_90d_vnd)
rec_bounds <- iqr_bounds(d$recency_days)
stopifnot(
  isTRUE(all.equal(unname(gbv_bounds["upper"]), 15156250)),
  isTRUE(all.equal(unname(rec_bounds["upper"]), 20.25)),
  identical(d$user_id[d$gbv_90d_vnd > gbv_bounds["upper"]], "U12"),
  identical(d$user_id[d$recency_days > rec_bounds["upper"]], "U01")
)

consumer <- d[d$account_type == "Consumer", , drop = FALSE]
business <- d[d$account_type == "Business", , drop = FALSE]
stopifnot(
  nrow(consumer) == 11, nrow(business) == 1,
  sum(consumer$orders_90d) == 40,
  sum(consumer$gbv_90d_vnd) == 36850000
)

f <- data.frame(
  log_orders = log1p(consumer$orders_90d),
  log_gbv_million = log1p(consumer$gbv_90d_vnd / 1e6),
  log_active_days = log1p(consumer$active_days_90d),
  log_recency = log1p(consumer$recency_days)
)

z <- scale(f)
weights <- c(.20, .20, .30, .30)
zw <- sweep(z, 2, sqrt(weights), "*")
stopifnot(nrow(zw) == 11, ncol(zw) == 4)

set.seed(42)
km <- kmeans(zw, centers = 3, nstart = 20)

profile <- aggregate(
  consumer[c(
    "orders_90d", "gbv_90d_vnd", "active_days_90d", "recency_days"
  )],
  by = list(cluster_id = km$cluster),
  FUN = median
)

stopifnot(sum(tabulate(km$cluster, nbins = 3)) == 11)
print(profile)
print(table(cluster_id = km$cluster))
~~~

**Giới hạn:** bộ 11 Consumer chỉ đủ để minh họa pipeline và đối soát. Không đặt tên chính thức hay so sánh “sản phẩm tăng trưởng” dựa vào cluster fit trên vài người giả định.

## 29. PostgreSQL: xây feature snapshot đúng một hàng/user

Giả sử có ba nguồn **minh họa**:

1. `eligible_user_snapshot(user_id, signup_at, account_type, channel, is_test)` — một hàng/khách hàng, account type và channel được chốt hợp lệ.
2. `canonical_completed_orders(snapshot_id, order_id, user_id, completed_at, gbv_vnd)` — **một hàng/đơn COMPLETED**, GBV VND, đã giải quyết retry/state.
3. `canonical_meaningful_events(snapshot_id, event_id, user_id, event_at)` — event logic hợp lệ, đã khử trùng và kiểm late.

Ví dụ truy vấn PostgreSQL để tạo một bảng feature ở `window_end`:

~~~sql
WITH
params AS (
    SELECT
        TIMESTAMPTZ '2026-06-03 00:00:00+07' AS window_start,
        TIMESTAMPTZ '2026-09-01 00:00:00+07' AS window_end,
        TIMESTAMPTZ '2026-09-03 00:00:00+07' AS data_as_of,
        '2026-09-03T00:00:00+07'::text AS snapshot_id
),
eligible AS (
    SELECT
        u.user_id,
        u.account_type,
        u.channel,
        FLOOR(EXTRACT(EPOCH FROM (
            p.window_end - u.signup_at
        )) / 86400.0)::integer AS tenure_days
    FROM eligible_user_snapshot AS u
    CROSS JOIN params AS p
    WHERE u.is_test = FALSE
      AND u.signup_at <= p.window_start
      AND u.account_type IN ('Consumer', 'Business')
),
user_features AS (
    SELECT
        u.user_id,
        u.account_type,
        u.channel,
        u.tenure_days,
        COALESCE(o.orders_90d, 0) AS orders_90d,
        COALESCE(o.gbv_90d_vnd, 0) AS gbv_90d_vnd,
        COALESCE(e.active_days_90d, 0) AS active_days_90d,
        CASE
            WHEN e.last_meaningful_event_at IS NULL THEN NULL
            ELSE FLOOR(
                EXTRACT(EPOCH FROM (
                    p.window_end - e.last_meaningful_event_at
                )) / 86400.0
            )::integer
        END AS recency_days
    FROM eligible AS u
    CROSS JOIN params AS p
    LEFT JOIN LATERAL (
        SELECT
            COUNT(DISTINCT o.order_id) AS orders_90d,
            COALESCE(SUM(o.gbv_vnd), 0) AS gbv_90d_vnd
        FROM canonical_completed_orders AS o
        WHERE o.user_id = u.user_id
          AND o.snapshot_id = p.snapshot_id
          AND o.completed_at >= p.window_start
          AND o.completed_at < p.window_end
    ) AS o ON TRUE
    LEFT JOIN LATERAL (
        SELECT
            COUNT(DISTINCT (
                e.event_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
            )::date) AS active_days_90d,
            MAX(e.event_at) AS last_meaningful_event_at
        FROM canonical_meaningful_events AS e
        WHERE e.user_id = u.user_id
          AND e.snapshot_id = p.snapshot_id
          AND e.event_at >= p.window_start
          AND e.event_at < p.window_end
    ) AS e ON TRUE
)
SELECT
    user_id, account_type, channel,
    orders_90d, gbv_90d_vnd,
    active_days_90d, recency_days, tenure_days
FROM user_features
ORDER BY user_id;
~~~

### Tại sao dùng LEFT JOIN LATERAL?

- Bảng user là **frame gốc**, nên U01 không có đơn vẫn xuất hiện với **0 orders/0 GBV**, thay vì bị rơi khỏi dữ liệu.
- Order và event được aggregate riêng **trước khi ghép**, tránh phép join trực tiếp nhiều order × nhiều events làm **nhân GBV**.
- `COUNT(DISTINCT order_id)` kiểm số đơn, nhưng `SUM(gbv_vnd)` chỉ đúng vì nguồn `canonical_completed_orders` cam kết **một hàng/đơn** tại snapshot; `COUNT(DISTINCT)` **không chữa** sum bị nhân dòng.
- `recency_days=NULL` khi thật sự không có meaningful event trong cửa sổ. Đây là missing có **ngữ nghĩa**, không phải lỗi tự động.
- SQL tính `active_days` theo **ngày lịch Việt Nam**, còn recency theo **số khoảng 24 giờ hoàn chỉnh**; cần ghi rõ sự khác biệt để người dùng không nhầm.
- `data_as_of` ở `params` dùng để mô tả nguồn đã hoàn chỉnh; điều kiện `snapshot_id` phải trỏ đến **canonical snapshot được tạo đúng cutoff**. Nếu bảng source không có snapshot version, không được dùng data hiện tại để giả lập báo cáo lịch sử mà không kiểm soát backfill/late event.
- `account_type` và `channel` trong dimension phải phản ánh thông tin **đã biết tại window_end hoặc trước đó**, không bị overwrite bởi thay đổi sau ngày chốt.
- Nếu có user sinh đúng `window_start`, cần xác nhận tenure chính xác có đủ **90×24h**, và policy timezone.
- Khi event timestamp bị skew, `recency_days` có thể âm nếu filter/timezone sai; phải fail QA, không âm thầm ép 0.

Nếu hệ thống thật không có `snapshot_id`, cần thiết kế as-of từ raw immutable và materialization có version. **Đây là truy vấn minh họa schema, không khẳng định tồn tại dữ liệu hoặc đảm bảo kết quả 12 dòng**.

## 30. QA feature snapshot trước khi train

Bảng QA có thể lưu **cùng version** với feature vector:

| Kiểm tra | Điều kiện kỳ vọng với bộ ví dụ | Nếu không đạt |
| --- | --- | --- |
| Row uniqueness | **12 user IDs**, không lặp | Điều tra join/identity |
| Exposure | Mọi tenure **≥90 ngày** | Loại theo rule hoặc chuẩn hóa exposure |
| Nonnegative | Orders, gross GBV, active days, recency **≥0** | Quarantine/so nguồn |
| Active days bound | **≤90** | Lỗi count/distinct/timezone |
| Recency coverage | 12/12 có event meaningful, không NULL | Nếu không: policy recency undefined |
| Orders/GBV | **100 orders**, **156,85 triệu VND** | Đối soát order ledger |
| Account type | **11 Consumer + 1 Business** | Kiểm source và áp rule population |
| Consumer scope | **11 user, 40 orders, 36,85 triệu VND** | Không lấy tỷ lệ 11/12 thay GBV share |
| Outlier review | U12 GBV/orders/active, U01 recency | Cần quyết định hợp lệ/lỗi |
| Transform | Log1p finite, scaler không NaN/inf | Kiểm âm, divide by zero, missing |
| Model assignment | 11 Consumer có nhãn phiên bản mô hình | Không tự gán Business vào Consumer |
| Score schema | Unit, feature names/order, reference scaler | Không score nếu version lệch |

**Kiểm tra phân phối còn cần theo kênh:** một nhóm Organic/Paid không được thiếu log có hệ thống. Nếu SDK trên một platform ghi `active_days` thấp do lỗi, cụm “ít dùng” có thể chỉ là **một cụm thiết bị lỗi tracking**.
## 31. Đánh giá cụm: “khoảng cách đẹp” chưa đủ để nhóm có ích

K-means tạo các cụm sao cho tổng bình phương khoảng cách trong cụm nhỏ, nhưng mục tiêu kinh doanh không phải lúc nào cũng trùng với hình học ấy.

### 31.1. Kiểm tra nội tại

- **Silhouette score:** mức độ một điểm gần cụm của mình so với cụm khác; phụ thuộc khoảng cách, scale, k và hình dạng cụm. Không phải chỉ số giá trị thương mại.
- **Inertia (within-cluster sum of squares):** thường giảm khi tăng k, nên **không tự chọn k chỉ bằng inertia nhỏ nhất**.
- **Kích thước cụm:** có một cụm đúng **1 user**? Nếu đó là nhóm doanh nghiệp một người thì nên xem eligibility và chính sách ngoại lệ.
- **Centroid/median profile:** các cụm có khác biệt rõ trên tiêu chí kinh doanh và thống kê không?
- **Stability khi đổi seed/k/snapshot:** assignment có bền hay đổi chỉ vì một người chuyển từ 4 lên 5 đơn?
- **Sensitivity với feature sets và weighting:** cụm có còn nghĩa khi bỏ monetary hoặc đổi trọng số phù hợp?
- **Chênh theo channel/thiết bị/market:** có cụm nào trùng với lỗi dữ liệu nguồn hoặc khác biệt tracking?

Với **11 Consumer**, một thay đổi nhỏ có thể tác động lớn. Không gọi một giá trị silhouette đơn lẻ là “đã kiểm chứng chất lượng” hoặc chọn \(k=3\) như kết luận tối ưu.

### 31.2. Validation ngoài mẫu

Sau khi giữ feature/transform/model cố định, quan sát cohort tương lai và hỏi:

- Người ở các cụm có khác về **tần suất quay lại trong 30 ngày sau snapshot** không?
- Có khác về **GBV/user tương lai** (gồm số 0), hủy đơn, support, chi phí không?
- Những khác biệt đó còn khi xem **channel, account tenure, vùng và nguồn cung** không?
- Cụm có **đủ ổn định** để dùng trong CRM, sản phẩm và phân tích thử nghiệm?

Đây là **external association/utility validation**; nếu các outcome tương lai khác nhau, chưa chứng minh **cụm làm thay đổi outcome**.

### 31.3. So baseline đơn giản

Trước khi đầu tư model clustering, so với một quy tắc dễ hiểu:

~~~text
Đề xuất baseline, cần xác minh trên dữ liệu thật:
- Chưa có đơn: orders_90d = 0
- Mới có giao dịch: orders_90d in [1, 2]
- Có giao dịch lặp: orders_90d >= 3
- Tách account_type Business theo hợp đồng nghiệp vụ
~~~

Nếu baseline đơn giản cho cùng chất lượng hành động và dễ giải thích hơn, mô hình K-means phức tạp có thể **không đáng triển khai**. Đây không phải phê bình thuật toán, mà là đo **chi phí–lợi ích** của segmentation.

## 32. Tên cụm, quyền riêng tư và tính công bằng khi sử dụng

Một cluster do thuật toán trả về có thể là:

- **Ít giao dịch, ít hoạt động, recency dài**.
- **Đang tìm kiếm, tương tác khá nhiều, chưa có nhiều đơn**.
- **Giao dịch thường xuyên và vẫn còn hoạt động**.

Nhưng **đừng đặt tên trước khi xem profile**, và tuyệt đối đừng đặt tên như “kém chất lượng”, “khách phiền phức” hay “khách không đáng chăm sóc”. Mô hình phân nhóm **hành vi đo được trong cửa sổ 90 ngày**, không phán xét nhân cách, sức mua lâu dài hoặc khả năng tài chính.

### Quy tắc dùng đúng mục đích

1. **Minimization:** chỉ đưa dữ liệu phục vụ phân khúc đã chốt; không thêm địa chỉ chính xác, số giấy tờ, nội dung tin nhắn nếu không cần.
2. **Purpose limitation:** không biến mô hình gợi ý UX thành hệ thống từ chối quyền lợi hay giá phân biệt mà không có quy trình đánh giá.
3. **Access controls:** team cần profile có thể dùng số tổng; không tự chia sẻ danh sách user có hành vi nhạy cảm.
4. **Fairness audit:** xem cụm có tương quan không mong muốn với thiết bị cũ, vùng thiếu nguồn cung, khó tiếp cận dịch vụ hay các proxy nhạy cảm.
5. **Correction path:** khi nguồn `order_id`/account_type sai, có thể sửa, tái tính assignment và truy vết version.
6. **Data retention:** không coi snapshot feature là lý do lưu định danh cá nhân mãi mãi.
7. **Human oversight:** quyết định CRM/ưu đãi/ngừng phục vụ không nên dựa đơn độc vào một mã cụm.

### “High-value” nghĩa là giá trị cho ai?

U12 đem lại **76,51% GBV trong bảng giả định**, nhưng không tự có lợi nhuận lớn nếu take-rate, chi phí hỗ trợ, hoàn tiền hoặc chi phí nguồn cung khác. “High GBV” phải được gọi đúng là **quy mô giao dịch**, không phải **lợi nhuận ròng** hay giá trị đạo đức của một khách hàng.

## 33. Những lỗi thường gặp khi chuẩn bị dữ liệu để phân cụm

| Thao tác/kết luận sai | Vì sao sai hoặc rủi ro? | Cách làm phù hợp |
| --- | --- | --- |
| Đưa mọi cột số vào K-means | ID, tenure, giá tiền và trạng thái có nghĩa khác nhau | Chọn biến theo mục tiêu và grain |
| Gọi `gbv_90d_vnd` là lợi nhuận | GBV gross khác contribution | Gắn đơn vị và business definition |
| Standardize rồi mặc định hết outlier | StandardScaler bị mean/sd ảnh hưởng | Kiểm outlier trước, log/stratify/sensitivity |
| Dùng RobustScaler coi U12 đã “bình thường” | Robust score U12 vẫn ≈20,78 | Quyết định quần thể và chính sách ngoại lệ |
| Xóa mọi điểm ngoài 1,5×IQR | Mất U01 inactive hợp lệ và U12 Business hợp lệ | Dùng IQR để **review**, không tự xóa |
| Xóa U12 khỏi tất cả báo cáo | U12 chiếm 76,51% GBV của bảng | Tách khỏi Consumer fit, vẫn báo Business/toàn bộ |
| Dùng channel code Organic=1/Paid=2 như ordinal | Tạo khoảng cách giả | One-hot/metric mixed hoặc chỉ profile |
| Không xử lý 0 đơn trong AOV | Phát sinh 0/0 hoặc chia lỗi | Để undefined và dùng rule missing riêng |
| `fillna(0)` recency khi không có event | 0 nghĩa vừa hoạt động, trái hẳn dữ liệu thiếu | Missing indicator, sentinel/stratify có policy |
| Lấy event rows rồi cộng trực tiếp GBV | Retry/join nhân đơn | Canonical order, aggregate về user |
| Fit scaler trên cả Consumer và Business cho Consumer model | U12 làm scale đổi | Fit trên quần thể mục tiêu đã công bố |
| Fit scaler lại trên dữ liệu scoring mỗi kỳ | Cluster không còn cùng hệ tọa độ | Lưu scaler/centers và version |
| Nhân feature với \(w\) khi muốn trọng số squared-distance \(w\) | Thành \(w^2\) | Nhân với \(\sqrt{w}\) |
| Đánh giá cụm chỉ bằng silhouette | Nội tại không tương đương tác dụng kinh doanh | Stability, segment size, external utility |
| So cluster ID 0 trực tiếp giữa hai lần fit | Label permutation | Profile matching, ARI, version |
| Dùng retention tương lai làm feature mà báo dự báo retention | Temporal leakage | Chỉ ghép outcome sau khi fit |
| Đo hiệu quả khuyến mại bằng mean GBV người đã phản hồi | Selection và confounding | Randomized experiment/ITT nếu cần causal lift |
| Không ghi tỷ lệ người bị loại khỏi fit | Mẫu phân khúc bị hiểu là toàn bộ | Báo 11/12 accounts và **23,49% GBV** |
| Tưởng một cụm nhỏ là anomaly/fraud | Có thể là persona giá trị lớn | Kiểm nghiệp vụ, không gán tội từ khoảng cách |
| Dùng cụm để áp quyết định ảnh hưởng quyền lợi không kiểm fairness | Phân biệt đối xử qua proxy | Privacy/fairness review và human oversight |
| Không ghi `data_as_of` | Feature có thể đổi do late orders/event | Lưu manifest và đối soát backfill |

## 34. Bài tập thực hành: tự chọn biến, scale và quyết định ngoại lệ

**Dùng chính 12 user ở mục 4 và chính sách phân khúc Consumer đã trình bày.** Không tạo thêm user mới cho phần tính số. Các câu hỏi về nguồn missingness được ghi là **tình huống giả định ngoài tập 12 dòng**, không trộn vào phép tổng.

### Phần A — định nghĩa và tính số

1. Vì sao cần xác định `user_id` là grain thay vì `order_id` hoặc raw event ID?
2. Nêu `window_start`, `window_end`, `data_as_of` và vì sao cutoff ingest đến sau window_end.
3. User có `tenure_days=20` nên làm gì nếu feature dùng cửa sổ 90 ngày? Có được gán 70 ngày thiếu thành 0 activity không?
4. Tính tổng số đơn, tổng GBV và tổng active days của 12 user.
5. Tính mean/median của `orders_90d`.
6. Tính mean/median GBV, giữ đơn vị triệu VND.
7. U12 chiếm bao nhiêu phần số đơn và GBV của toàn bộ bảng?
8. Tổng số đơn và GBV của 11 Consumer là bao nhiêu? Chúng chiếm bao nhiêu % GBV toàn bảng?
9. Nêu hai biến không nên đưa vào phân cụm vì là identifier/biến hậu thời điểm phân khúc.
10. Tại sao `channel` nên được xem như biến profiling trước khi quyết định one-hot?

### Phần B — chuẩn hóa và ngoại lệ

11. Với U02/U03, tại sao Euclidean trên `gbv_90d_vnd` gốc gần bằng 250.000 mặc dù chênh recency tới 8 ngày?
12. Tính \(\log(1+\mathrm{GBV}/1.000.000)\) của U11/U12 gần đúng và giải thích log làm gì.
13. Giải thích vì sao `log1p(GBV in VND)` và `log1p(GBV in million VND)` không tương đương.
14. Tính \(Q_1,Q_3,IQR\) và upper fence GBV bằng nội suy tuyến tính đã cho.
15. Tính upper fence của orders và liệt kê user bị flag.
16. Tính upper fence của active days và user bị flag.
17. Tính upper fence của recency và user bị flag.
18. Tại sao U01 bị flag recency không nên bị xóa tự động?
19. Tại sao U12 bị flag cùng lúc trên ba biến không tự chứng minh gian lận?
20. Nêu sự khác nhau giữa **capping** một feature, **quarantine lỗi** và **tách quần thể Business**.
21. Nếu Business là 1/12 account nhưng 120/156,85 triệu GBV, sai lầm nào xảy ra khi báo “mô hình Consumer bao phủ 91,67% giá trị”?
22. Với trọng số khoảng cách \(w=[0,20;0,20;0,30;0,30]\), phải nhân vector z-score với \(w\) hay \(\sqrt w\) để có đúng weighted squared Euclidean?
23. Vì sao StandardScaler và RobustScaler **không tự loại outlier**?
24. Với user không có event meaningful trong 90 ngày, recency phải là 0 hay missing? Nêu một phương án mã hóa phù hợp.

### Phần C — mô hình và quyết định

25. Tại sao mô hình nên được fit trên **11 Consumer** nhưng vẫn giữ U12 trong báo cáo tổng kinh doanh?
26. Sau khi fit một scaler và K-means ở reference, scoring kỳ mới phải gọi `transform` hay `fit_transform`? Vì sao?
27. Hai lần fit cho `cluster_id=0` và `cluster_id=2` với cùng thành viên. Có phải cụm đã thay đổi không? Nên so bằng gì?
28. Vì sao silhouette cao không tự chứng minh phân khúc mang lại giá trị?
29. Nếu cluster “ít hoạt động” có nhiều user dùng phiên bản SDK bị lỗi ghi sự kiện, phải làm gì trước khi chăm sóc họ như nhóm churn?
30. Nêu ba guardrails khi quyết định dùng segment cho chiến dịch giữ chân.
31. Phân biệt “người thuộc cụm A có retention tháng sau cao hơn” với “gửi khuyến mại cho cụm A làm tăng retention”.
32. Viết một đoạn khuyến nghị khoảng **120–180 từ** cho trưởng nhóm sản phẩm, nêu đủ **quần thể, số ngoại lệ, cách xử lý, biến/scale, giới hạn và bước đánh giá tiếp**.

## 35. Tự đối chiếu bài tập

1. **Một user một hàng** phù hợp nhu cầu chăm sóc khách; order/event có nhiều hàng/user và gây nhân trọng số nếu không aggregate.
2. Cửa sổ **[03/06/2026 00:00+07, 01/09/2026 00:00+07)**, as-of **03/09/2026 00:00+07** để nhận bản đến muộn trong ngân sách 48h, không lấy sự kiện xảy ra sau 01/09.
3. User chỉ có 20 ngày exposure chưa đủ 90 ngày: loại khỏi cohort mature 90 ngày hoặc thiết kế rate theo exposure; **không** tự coi 70 ngày chưa đăng ký là 0 activity.
4. **100 orders, 156.850.000 VND, 187 active days** (active-day tổng user có thể cộng, không là distinct ngày của hệ thống).
5. Orders mean **8,33**, median **3,50**.
6. GBV mean **13,0708 triệu VND**, median **2,85 triệu VND**.
7. U12: **60/100 = 60% orders**; \(120/156,85\approx\mathbf{76,51\%}\) GBV.
8. Consumer: **40 đơn, 36,85 triệu VND**, chiếm \(36,85/156,85\approx\mathbf{23,49\%}\) GBV toàn bảng.
9. `user_id` là identifier; `future_gbv`/`next_30d_retained` là outcome hậu snapshot; không đưa vào feature.
10. Channel có thể phản ánh acquisition thay vì hành vi, mã ordinal tạo khoảng cách giả; kiểm profile rồi mới quyết định encoding/weight.
11. Vì chênh **250.000 VND** chi phối tổng bình phương so với chênh orders=0, active=1, recency=8; khoảng cách ≈250.000.
12. \(\ln(1+8,4)\approx\mathbf{2,241}\), \(\ln(1+120)\approx\mathbf{4,796}\). Nén đuôi phải, **không xóa** U12.
13. `log1p` cộng hằng 1 trong **đơn vị đang dùng**, nên cần thống nhất scaling unit trước log, nhất là với giá trị 0.
14. GBV (triệu): \(Q_1=\mathbf{1,0625}\), \(Q_3=\mathbf{6,70}\), \(IQR=\mathbf{5,6375}\), \(U=\mathbf{15,15625}\); **U12** vượt.
15. Orders \(Q_1=1,75, Q_3=6,25,IQR=4,5\), upper fence **13**; **U12=60**.
16. Active days \(Q_1=4,75,Q_3=18,5,IQR=13,75\), upper fence **39,125**; **U12=70**.
17. Recency \(Q_1=2,75,Q_3=9,75,IQR=7\), upper fence **20,25**; **U01=35**.
18. U01 là Consumer có hành vi ít gần đây, có thể **là persona quan trọng**, không phải dữ liệu sai.
19. U12 có account_type Business trước cửa sổ và có thể thuê nhiều thật; cần kiểm order lineage, currency, đơn vị, fraud signal độc lập trước khi kết luận.
20. **Capping** đổi feature dùng cho khoảng cách, không sửa doanh thu gốc; **quarantine** giữ bản nghi lỗi chưa được tính; **stratification** chọn phạm vi model theo nghiệp vụ.
21. 11/12 là **91,67% account**, nhưng Consumer chỉ có **23,49% GBV**. Đánh đồng mẫu số account với monetary là sai.
22. Nhân z-score với **\(\sqrt w\)** để đóng góp vào khoảng cách bình phương là \(w(z_i-z_j)^2\).
23. Standard chỉnh mean/sd, Robust chỉnh median/IQR; **các điểm extreme vẫn nằm trong vector**, không tự biến mất.
24. Nếu nguồn đầy đủ, active days là **0** nhưng recency **undefined/missing**; có thể dùng `no_activity_flag` + sentinel 91 ngày theo chính sách, hoặc nhóm riêng.
25. Mục tiêu cụ thể là Customer Consumer; Business khác cơ chế, nhưng không được xóa 76,51% GBV khỏi thống kê tổng.
26. Dùng **`transform` với scaler đã fit**, sau đó `predict` bằng tâm cụm cũ; refit làm đổi hệ tọa độ và nghĩa nhãn.
27. Không chắc: cluster labels có thể hoán vị. So **ARI trên cùng user, profile matching và version**.
28. Silhouette chỉ đo **cấu trúc theo metric đã chọn**, không đo tính hành động, fairness, giá trị ròng hay ổn định ngoài mẫu.
29. Audit tracking coverage/SDK version, đối soát event server, backfill/repair và tính lại features; không gọi **lỗi log** là churn.
30. Ví dụ: **refund/cancellation**, **support complaints**, **privacy/unwanted contact**, cùng với metric retention/GBV thực và chi phí.
31. Khác biệt giữa cụm và outcome là **association**, có confounding; tác động khuyến mại cần **randomization/causal design**.
32. Memo đạt khi ghi rõ **12 user/11 Consumer/1 Business**, **100 đơn/156,85 triệu VND**, U12 120 triệu hợp lệ Business tách fit, U01 recency35 giữ, `orders/GBV/active/recency` log1p+scale trên Consumer, không khẳng định mô hình 11 user đủ chạy production; đề nghị QA, stability, nhiều cohort và thí nghiệm để đo tác động.

## 36. Checklist trước khi phê duyệt mô hình phân khúc

~~~text
MỤC TIÊU / QUẦN THỂ
[ ] Phân cụm nhằm cải thiện quyết định nào? Khác prediction/causal targeting?
[ ] Grain một user, snapshot và timezone xác định rõ.
[ ] Eligibility có tenure >=90d hay exposure normalization phù hợp.
[ ] Account_type biết trước cửa sổ, không suy ngược từ kết quả.
[ ] Consumer và Business được xét riêng khi có cơ chế hành vi khác.
[ ] Báo số user và tỷ lệ GBV/đơn nằm ngoài training population.

DỮ LIỆU / CHẤT LƯỢNG
[ ] Các đơn đều COMPLETED hợp lệ, dedup theo order ID.
[ ] Meaningful events dedup, taxonomy ổn định, late arrivals có policy.
[ ] Cửa sổ [start,end), data_as_of và snapshot version cố định.
[ ] VND nguyên, currency và definition GBV rõ.
[ ] Một hàng/user và không nhân GBV do join event×order.
[ ] Không coi không có đơn là thiếu dữ liệu nếu nguồn hoàn chỉnh.
[ ] Missing recency không bị tự fill 0.
[ ] Active days trong 0..90, recency không âm, tenure hợp lệ.
[ ] Có check source quality theo device/SDK/channel.
[ ] Không dùng ID số hoặc nhãn outcome tương lai làm feature.

CHỌN BIẾN / SCALE
[ ] Các chiều hành vi có ý nghĩa và không bị trùng trọng số vô tình.
[ ] Tương quan, skew, phân vị, zero inflation được xem trước.
[ ] Log1p áp trên đơn vị cố định và dữ liệu không âm.
[ ] Scaler fit trên reference population, không fit trên tương lai.
[ ] Feature order, dtypes, weights và transform version được lưu.
[ ] Weighted distance dùng sqrt(weights) đúng công thức.
[ ] Categorical encoding không tạo thứ tự giả.
[ ] Raw values không bị ghi đè bởi capped/normalized feature.

NGOẠI LỆ / THIẾU
[ ] IQR chỉ đánh dấu để review, không phải luật gian lận.
[ ] Có lý do rõ để sửa lỗi, quarantine, giữ, cap hoặc stratify.
[ ] U12 Business không bị xóa khỏi tổng GBV/đơn.
[ ] U01 Consumer recency dài được xét theo business need.
[ ] Missingness và structural zero có định nghĩa riêng.
[ ] Có tỷ lệ missing, capped, quarantined và out-of-scope.

ĐÁNH GIÁ / VẬN HÀNH
[ ] Không dùng k=3 và silhouette của 11 user như bằng chứng production.
[ ] So cluster sizes, profile, stability với seed/k/feature/period.
[ ] So baseline hành vi đơn giản trước giải pháp phức tạp.
[ ] Scoring dùng transform/predict với model version cố định.
[ ] Cụm mới/unknown/out-of-distribution có cách xử lý.
[ ] Profile theo channel, app version, source quality và fairness.
[ ] Outcome tương lai chỉ dùng external validation, không leak vào fit.
[ ] Segmentation association khác treatment effect; rollout có thử nghiệm.
[ ] Decision memo nói rõ giả định, giới hạn, hành động và owner.
[ ] Có access control, retention, privacy review và đường sửa dữ liệu.
~~~

## 37. Kết luận: biến được chọn và cách xử lý ngoại lệ quyết định ý nghĩa cụm

Trong bộ dữ liệu giả định **12 khách hàng**, có **100 đơn** và **156,85 triệu VND GBV**. Chỉ một tài khoản Business U12 đóng góp **60 đơn** và **120 triệu VND**, tương đương **60% đơn** và **76,51% GBV**. Nếu đưa GBV nguyên đơn vị VND vào Euclidean distance, mô hình dễ phân nhóm theo giá trị tiền hơn hành vi sử dụng.

Các phép kiểm **IQR** đánh dấu U12 bất thường ở orders/GBV/active days, nhưng đồng thời đánh dấu U01 Consumer có **recency 35 ngày**. **Hai flag có nghĩa khác nhau:** U12 là một loại tài khoản nghiệp vụ khác có thể hoàn toàn hợp lệ; U01 là người cá nhân ít hoạt động có thể cần được giữ để hiểu phân khúc.

Vì mục tiêu của bài là phân cụm **Consumer**, pipeline minh họa fit trên **11 user Consumer**, giữ U01, dùng `log1p` cho orders, GBV theo **triệu VND**, active days và recency, rồi **scale/weight theo quy tắc rõ ràng** trước K-means. U12 vẫn được giữ trong báo cáo Business và thống kê tổng; không được làm “biến mất” 76,51% GBV chỉ vì nó khác thường với nhóm cá nhân.

**Ghi nhớ:** Phân cụm không tự tìm ra “chân lý khách hàng”. Hãy chốt **mục tiêu, population, grain, thời gian, biến có ý nghĩa, đơn vị, missingness và ngoại lệ hợp lệ** trước khi chọn thuật toán. Một kết quả hữu ích phải **tái lập được, ổn định, giải thích được, tôn trọng quyền riêng tư và được kiểm chứng bằng hành động kinh doanh** — không chỉ có hình vẽ cụm đẹp.






