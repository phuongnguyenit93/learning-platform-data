# Chuyển phát hiện khám phá thành giả thuyết cần xác nhận

## Mục tiêu học tập

Trong chương **Khám phá dữ liệu** của module **DATA_ANALYTICS**, khám phá dữ liệu (*exploratory data analysis — EDA*) có vai trò phát hiện mẫu hình, trường hợp bất thường và những câu hỏi đáng nghiên cứu. Tuy nhiên, một khác biệt nhìn thấy trên biểu đồ không tự trở thành bằng chứng thống kê, càng không tự chứng minh quan hệ nhân quả.

Bài này hướng dẫn cách chuyển từ câu **“Tôi thấy một điều đáng chú ý trong dữ liệu”** sang câu **“Tôi có một giả thuyết được định nghĩa rõ và một kế hoạch kiểm chứng phù hợp”**. Đây là cầu nối giữa khám phá bằng Python hoặc R và các bước kiểm định giả thuyết, phân tích thử nghiệm, phân khúc, dự báo và đưa ra khuyến nghị có căn cứ.

Sau khi học, bạn có thể:

1. Tách **quan sát EDA**, **cách giải thích khả dĩ**, **giả thuyết thống kê**, **giả thuyết nhân quả** và **quyết định kinh doanh**.
2. Viết một giả thuyết **cụ thể, có thể bị bác bỏ**, kèm quần thể, đơn vị phân tích, biến kết quả, mẫu số, thời gian, hướng so sánh và đại lượng đích (*estimand*).
3. Nhận biết các bẫy **chọn mẫu, nhiều lần so sánh, rò rỉ dữ liệu, kiểm định sau khi xem kết quả** và nhiễu do khác biệt cơ cấu nhóm.
4. Thiết kế kế hoạch xác nhận bằng **mẫu giữ lại độc lập (holdout)**, nghiên cứu quan sát phù hợp hoặc **thử nghiệm ngẫu nhiên**, tùy câu hỏi.
5. Tính và diễn giải ước lượng chênh lệch tỷ lệ, khoảng tin cậy và giá trị p trên một bộ dữ liệu giả lập; biết khi nào **chưa đủ bằng chứng** chứ không kết luận “không có tác động”.
6. Trình bày kết quả EDA và xác nhận theo cách minh bạch, gồm giới hạn, mức độ bất định và bước thu thập bằng chứng tiếp theo.

> **Nguyên tắc cốt lõi:** Dữ liệu dùng để **gợi ra giả thuyết** không tự động là bằng chứng **độc lập để xác nhận cùng giả thuyết ấy**. Nếu đã xem hàng loạt biểu đồ và chọn điều thú vị nhất, việc kiểm định trên chính những dòng dữ liệu đó sẽ dễ lạc quan quá mức.

## 1. Phân biệt phát hiện, giả thuyết và kết luận

Giả sử nhóm sản phẩm nhìn dashboard và thấy:

> “Trong tập người dùng được theo dõi, tỷ lệ hoàn tất booking của App cao hơn Web.”

Đây là **một quan sát mô tả**. Nó chưa trả lời tại sao, mức chênh lệch có ổn định không, hay chuyển người dùng sang App có cải thiện tỷ lệ hoàn tất hay không.

| Tầng lập luận | Câu nói minh họa | Bằng chứng tối thiểu |
| --- | --- | --- |
| **Quan sát EDA** | Tỷ lệ hoàn tất của App trong mẫu cao hơn Web | Bảng đếm đúng mẫu số, biểu đồ, kiểm tra chất lượng |
| **Giải thích khả dĩ** | App có nhiều người dùng quay lại hơn | Phân tích cơ cấu người dùng mới/quay lại |
| **Giả thuyết mô tả/thống kê** | Trong một quần thể tương lai xác định, tỷ lệ hoàn tất 7 ngày của App và Web khác nhau | Kế hoạch so sánh, dữ liệu kiểm chứng độc lập, độ bất định |
| **Giả thuyết nhân quả** | Một thay đổi cụ thể ở giao diện đặt chỗ làm tăng xác suất hoàn tất booking | Thiết kế nhận dạng tác động, thường là thử nghiệm ngẫu nhiên |
| **Khuyến nghị** | Có nên đầu tư vào cải thiện trải nghiệm của một nhóm người dùng? | Quy mô tác động, chi phí, rủi ro, độ tin cậy và mục tiêu kinh doanh |

Không nên nhảy từ **dòng 1** đến **dòng 5**. Ngay cả khi chênh lệch được xác nhận lặp lại, một so sánh quan sát giữa các kênh do người dùng tự chọn vẫn chưa chứng minh **kênh gây ra** chênh lệch.

### Hai câu hỏi khác nhau

**Câu hỏi dự đoán/mô tả:** “Người có phiên truy cập đầu tiên trong kỳ qua App có tỷ lệ hoàn tất booking trong bảy ngày khác Web không?”

**Câu hỏi nhân quả:** “Nếu cùng một người đủ điều kiện được gán một giao diện đặt chỗ mới thay vì giao diện hiện tại, xác suất hoàn tất booking trong bảy ngày thay đổi bao nhiêu?”

Câu thứ nhất có thể được khảo sát bằng dữ liệu quan sát và xác nhận trên mẫu mới. Câu thứ hai đòi hỏi giải thích **can thiệp là gì** và thiết kế cho phép so sánh các kết quả tiềm năng. Không thay câu thứ hai bằng phép so sánh App/Web chỉ vì có sẵn dữ liệu đó.

## 2. Tình huống giả lập: phát hiện tỷ lệ chuyển đổi khác nhau

Một nền tảng cho thuê có câu hỏi vận hành:

> “Tỷ lệ người dùng hoàn tất ít nhất một booking trong bảy ngày sau lần truy cập đủ điều kiện đầu tiên có khác nhau giữa Web và App không?”

Để không trộn mẫu số, ta xác định:

- **Đơn vị quan sát:** một **user_id duy nhất**, không phải một lần truy cập hay một booking.
- **Thời điểm gốc:** lần truy cập đủ điều kiện đầu tiên của người đó trong kỳ; kênh được gán theo **first eligible visit**.
- **Kết quả nhị phân:** **converted_7d = 1** nếu người dùng hoàn tất **ít nhất một booking** trong vòng **[t0, t0 + 7 ngày)**; nếu không là 0.
- **Mẫu số:** tất cả người dùng đủ điều kiện đã có **đủ bảy ngày theo dõi**, kể cả người **không tạo booking**.
- **Biến nhóm:** **channel_at_entry** = Web hoặc App; người dùng có thể sử dụng kênh khác về sau nhưng chỉ thuộc **một nhóm tại thời điểm gốc**.
- **Biến nền:** **user_type** = new hoặc returning, dựa trên lịch sử **trước t0**.
- **Dữ liệu giả lập:** không có người dùng trùng giữa các nhóm trong mỗi mẫu, không có dữ liệu thiếu của biến kết quả, và các booking đã được định nghĩa là hoàn tất theo cùng một quy tắc.

Tất cả con số dưới đây là **ví dụ giảng dạy**, không phải dữ liệu thực, không phải kết quả nghiên cứu đã được triển khai.

### 2.1. Mẫu khám phá (*discovery sample*)

Giả sử tập khám phá gồm các người dùng có thời điểm gốc từ **01/10 đến 20/10/2026**, tất cả đã được theo dõi đủ bảy ngày trước khi tính chỉ số.

| channel_at_entry | user_type | Người dùng đủ điều kiện | Người chuyển đổi trong 7 ngày | Tỷ lệ |
| --- | --- | ---: | ---: | ---: |
| Web | new | 180 | 27 | **15,00%** |
| Web | returning | 60 | 21 | **35,00%** |
| App | new | 80 | 16 | **20,00%** |
| App | returning | 120 | 44 | **36,67%** |
| **Tổng** | | **440** | **108** | **24,55%** |

Nếu chỉ xem theo kênh:

| Kênh | Số người | Số chuyển đổi | Tỷ lệ chuyển đổi |
| --- | ---: | ---: | ---: |
| Web | 240 | 48 | **20,00%** |
| App | 200 | 60 | **30,00%** |

Chênh lệch mô tả:

\[
\widehat{\Delta}_{EDA}
=\frac{60}{200}-\frac{48}{240}
=0{,}30-0{,}20
=\boxed{0{,}10=10\text{ điểm phần trăm}}.
\]

App cao hơn Web **10 điểm phần trăm (pp)** trong mẫu khám phá. Nếu mô tả bằng mức thay đổi tương đối:

\[
\frac{0{,}30-0{,}20}{0{,}20}=50\%.
\]

**10 điểm phần trăm khác 50% tăng tương đối.** Cần nêu rõ thước đo; việc tráo hai cách biểu đạt làm mức chênh lệch bị hiểu sai.

### 2.2. Chưa xem đủ cơ cấu thì chưa hiểu phát hiện

App có **120/200 = 60%** người dùng quay lại, còn Web chỉ có **60/240 = 25%**. Người dùng quay lại lại có tỷ lệ chuyển đổi cao ở **cả hai kênh**.

Trong từng lớp người dùng:

- **New:** Web 15%, App 20%; chênh lệch **5 pp**.
- **Returning:** Web 35%, App khoảng 36,67%; chênh lệch khoảng **1,67 pp**.

Mức chênh lệch gộp **10 pp** vì vậy không chỉ phản ánh khác biệt tỷ lệ trong từng lớp; nó còn liên quan đến **cơ cấu new/returning rất khác nhau**.

Điều này nhắc ta: một mối liên hệ quan sát có thể chịu ảnh hưởng của **biến gây nhiễu (confounding)** hoặc các cơ chế chọn nhóm. Với kênh do người dùng tự lựa chọn, người dùng App/Web có thể khác nhau về mức độ quen thuộc với nền tảng, mục đích thuê, mức giá, địa phương hoặc sản phẩm.

## 3. Quy trình sáu bước để chuyển EDA thành giả thuyết

Một quy trình đủ chặt nên đi theo thứ tự:

~~~mermaid
flowchart TD
  A["1. Quan sát mẫu hình EDA"] --> B["2. Kiểm tra chất lượng và cơ cấu"]
  B --> C["3. Nêu các giải thích cạnh tranh"]
  C --> D["4. Định nghĩa giả thuyết, estimand, ngưỡng"]
  D --> E["5. Chốt thiết kế xác nhận và cách phân tích"]
  E --> F["6. Phân tích dữ liệu độc lập và ra quyết định"]
  F --> G["Báo kết quả, bất định, hạn chế"]
~~~

Bước tiếp theo không nhất thiết phải là một giá trị p. Một phát hiện có thể chỉ đủ mạnh để đề xuất **làm sạch dữ liệu**, **thu thập thêm biến** hoặc **thiết kế thử nghiệm**, thay vì kiểm định ngay.

### Bước 1 — Ghi phát hiện dưới dạng mô tả có thể kiểm tra

Một ghi chú EDA tốt cho ví dụ:

> “Trong 440 người dùng đủ điều kiện của mẫu khám phá tháng 10/2026, tỷ lệ hoàn tất booking trong 7 ngày sau lần truy cập đầu tiên là 30% ở App (60/200) và 20% ở Web (48/240). Mẫu có tỷ lệ người dùng quay lại khác nhau giữa hai kênh. Đây là quan sát khám phá, chưa được xác nhận trên mẫu độc lập.”

Ghi đủ **nguồn, kỳ, đơn vị quan sát, tử số, mẫu số và điều kiện lọc**. Một ảnh chụp biểu đồ không có những thông tin này chưa đủ để người khác tái hiện.

### Bước 2 — Tìm cách bác bỏ ngay phát hiện dữ liệu

Trước khi kết luận chênh lệch đáng nghiên cứu, hãy hỏi:

- Có người dùng bị đếm nhiều lần do **JOIN booking và visit** không?
- Người không hoàn tất booking có nằm trong **mẫu số** không?
- Một người truy cập Web rồi App có bị tính vào **cả hai kênh** không?
- Kỳ khám phá có người chưa đủ **7 ngày theo dõi** không?
- Định nghĩa **completed** có thống nhất giữa hai kênh và theo ngày chốt không?
- Những người không có **user_type** có bị loại một cách bất đối xứng không?
- Có khác biệt khu vực, sản phẩm, mùa vụ hay chiến dịch giữa Web và App không?
- Có thay đổi theo thời gian khiến mẫu App chủ yếu nằm ở những ngày nhu cầu cao không?

Không khắc phục các vấn đề này bằng cách tăng mức ý nghĩa thống kê. **Một truy vấn sai cấp dữ liệu có thể cho giá trị p rất nhỏ nhưng kết luận vẫn sai.**

### Bước 3 — Viết ít nhất hai giải thích cạnh tranh

Với phát hiện App 30% và Web 20%, có thể đặt:

- **Giải thích A — cơ cấu người dùng:** App có nhiều người quay lại, vốn dễ hoàn tất hơn.
- **Giải thích B — trải nghiệm sản phẩm:** luồng thao tác trên App có thể phù hợp hơn.
- **Giải thích C — chọn kênh theo nhu cầu:** người có nhu cầu gấp chủ động dùng App.
- **Giải thích D — đo lường:** sự kiện completed ở một kênh ghi nhận đầy đủ hơn.
- **Giải thích E — nhiễu thời gian/chiến dịch:** hai kênh có tập người dùng khác nhau theo ngày hoặc nguồn quảng cáo.

Chúng là **các cơ chế có thể xảy ra**, chưa phải phát hiện đã xác nhận. Việc nêu giải thích cạnh tranh giúp thiết kế bước kiểm chứng phân biệt được các khả năng.

### Bước 4 — Viết giả thuyết và đại lượng đích

Một giả thuyết đủ rõ cho **khác biệt quan sát trong mẫu tương lai**:

> “Trong quần thể người dùng đủ điều kiện mới được ghi nhận ở một kỳ độc lập, tỷ lệ hoàn tất ít nhất một booking trong bảy ngày sau lần truy cập đầu tiên khác nhau giữa nhóm có kênh đầu là App và nhóm có kênh đầu là Web.”

Các thành phần phải có:

| Thành phần | Xác định cho ví dụ |
| --- | --- |
| **Population** | Người dùng đủ điều kiện được xác định trước ở kỳ kiểm chứng, không trùng tập khám phá |
| **Unit** | Một người dùng duy nhất |
| **Exposure / nhóm** | Kênh tại lần truy cập đủ điều kiện đầu tiên: App hoặc Web |
| **Outcome** | Có ít nhất một booking completed trong 7 ngày sau t0 |
| **Window** | [t0, t0 + 7 ngày), đủ theo dõi |
| **Estimand mô tả** | Chênh lệch tỷ lệ chuyển đổi App trừ Web trong quần thể kiểm chứng |
| **Hướng kiểm định** | Hai phía nếu chưa có căn cứ hợp lý để chốt hướng trước khi xem dữ liệu mới |
| **Ngưỡng thực tiễn** | Ví dụ chênh lệch **5 pp** là mức đáng cân nhắc, do chủ sở hữu nghiệp vụ chốt trước |
| **Điều kiện dữ liệu** | Kênh duy nhất theo user_id, trạng thái booking nhất quán, theo dõi đầy đủ |

Định nghĩa toán học:

\[
p_A = P(Y=1\mid C=App),\qquad
p_W = P(Y=1\mid C=Web).
\]

\[
\Delta=p_A-p_W.
\]

Đây là **chênh lệch xác suất có điều kiện quan sát**, không phải tự động là hiệu ứng can thiệp nếu chọn kênh không được ngẫu nhiên hóa.

Một giả thuyết thống kê thông dụng:

\[
H_0:\ p_A-p_W=0,
\qquad
H_1:\ p_A-p_W\ne0.
\]

**H0** (giả thuyết không) và **H1** (giả thuyết đối) không phải hai lời khẳng định về nguyên nhân. Chúng là mô tả **tham số của quần thể theo định nghĩa**, cần một thiết kế lấy mẫu và mô hình thống kê đủ phù hợp mới có thể kiểm định.

### Bước 5 — Chốt kế hoạch xác nhận trước khi nhìn dữ liệu mới

Kế hoạch cần được viết ra **trước khi mở nhãn kết quả của tập xác nhận**:

1. **Tập kiểm chứng:** các user_id không trùng mẫu khám phá, được thu thập theo tiêu chuẩn cố định ở kỳ tiếp theo; đủ thời gian theo dõi.
2. **Một chỉ số chính:** converted_7d, tỷ lệ theo user_id; không đổi sang “số booking/người” vì kết quả đầu tiên không như mong đợi.
3. **Một so sánh chính:** App trừ Web, kiểm định hai phía, mức \(\alpha=0{,}05\).
4. **Ước lượng kèm độ bất định:** chênh lệch **điểm phần trăm**, khoảng tin cậy 95% và giá trị p, không chỉ ghi “có ý nghĩa” hoặc “không”.
5. **Điểm phân tích quan trọng đã định trước:** new/returning có thể là biến phân tầng hoặc biến điều chỉnh; nếu thay đổi estimand từ gộp sang chuẩn hóa, phải ghi trước điều đó.
6. **Mức chênh lệch đáng kể về kinh doanh:** ví dụ tối thiểu 5 pp, không đồng nghĩa với ngưỡng p.
7. **Xử lý thiếu dữ liệu và sự kiện muộn:** quy tắc được chốt trước; báo tỷ lệ thiếu theo kênh.
8. **Khi nào phân tích:** chỉ mở kết quả sau thời hạn dữ liệu đầy đủ; nếu xem liên tục, cần thiết kế tuần tự phù hợp.

Nếu thử hàng chục KPI, nhóm và cửa sổ thời gian rồi giữ kết quả đẹp nhất, xác suất tìm thấy một chênh lệch ngẫu nhiên **tăng lên**. Nên chốt một **primary outcome**, đánh dấu phần còn lại là thăm dò, hoặc áp dụng phương pháp xử lý **multiple comparisons** khi cần.

### Bước 6 — Ra quyết định dựa trên bằng chứng và giới hạn

Một kết quả xác nhận tốt cần trả lời đồng thời:

- **Ước lượng là bao nhiêu?** Điểm ước lượng và đơn vị.
- **Bất định lớn đến đâu?** Khoảng tin cậy.
- **Có hợp với ngưỡng kinh doanh không?** Tương quan với mức 5 pp, chi phí và rủi ro.
- **Kết quả trả lời câu hỏi gì?** Mối liên hệ hay tác động nhân quả?
- **Giới hạn nào còn lại?** Chọn mẫu, sai lệch đo lường, thiếu biến và tính khái quát.

Không quyết định chỉ theo quy tắc **p < 0,05**. Một hiệu ứng rất nhỏ có thể “có ý nghĩa thống kê” trong mẫu lớn nhưng không đáng chi phí triển khai; ngược lại, một nghiên cứu nhỏ có thể chưa đủ độ chính xác dù điểm ước lượng có ý nghĩa kinh doanh.

## 4. Ví dụ Python: tái tạo quan sát EDA và kiểm tra cơ cấu

Đoạn code dưới đây dùng **chính bốn dòng dữ liệu tổng hợp giả lập** của mục 2. Nó tính các tỷ lệ mô tả, **không biến EDA thành kiểm định xác nhận**.

~~~python
import numpy as np
import pandas as pd

pilot = pd.DataFrame({
    "channel": ["Web", "Web", "App", "App"],
    "user_type": ["new", "returning", "new", "returning"],
    "eligible_users": [180, 60, 80, 120],
    "converted_users": [27, 21, 16, 44],
})

assert (pilot["eligible_users"] >= pilot["converted_users"]).all()
assert (pilot["converted_users"] >= 0).all()
assert pilot[["channel", "user_type"]].duplicated().sum() == 0

pilot["rate"] = pilot["converted_users"] / pilot["eligible_users"]

by_channel = (
    pilot.groupby("channel", as_index=False)
         .agg(
             users=("eligible_users", "sum"),
             conversions=("converted_users", "sum"),
         )
)

by_channel["conversion_rate"] = (
    by_channel["conversions"] / by_channel["users"]
)

print(by_channel)

r = by_channel.set_index("channel")["conversion_rate"]
delta = r["App"] - r["Web"]

print(f"Chênh lệch gộp: {100 * delta:.2f} điểm phần trăm")
# Chênh lệch gộp: 10.00 điểm phần trăm

assert np.isclose(r["Web"], 0.20)
assert np.isclose(r["App"], 0.30)
assert np.isclose(delta, 0.10)
~~~

Cảnh báo: bộ dữ liệu trên có **các đếm tổng hợp**. Nếu muốn khảo sát phân phối theo từng người, kiểm tra trùng user_id hoặc xây mô hình hồi quy ở cấp cá nhân, phải dùng **bảng ở cấp user_id** đã được thu thập và làm sạch. Không giả vờ rằng bốn dòng tổng hợp tương đương 440 quan sát độc lập trong mọi phương pháp thống kê.

### 4.1. Chuẩn hóa cơ cấu new/returning để hiểu phát hiện

Trong mẫu khám phá, trọng số của các lớp người dùng trên **toàn bộ 440 người** là:

\[
w_{new}=\frac{180+80}{440}=\frac{260}{440},
\qquad
w_{returning}=\frac{60+120}{440}=\frac{180}{440}.
\]

Một phép **chuẩn hóa mô tả** dùng cùng bộ trọng số này cho cả hai kênh:

\[
p^{std}_c
=w_{new}p_{c,new}
+w_{returning}p_{c,returning}.
\]

Từ số liệu đã cho:

\[
p^{std}_{Web}
=\frac{260}{440}(0{,}15)
+\frac{180}{440}(0{,}35)
\approx23{,}18\%.
\]

\[
p^{std}_{App}
=\frac{260}{440}(0{,}20)
+\frac{180}{440}\left(\frac{44}{120}\right)
\approx26{,}82\%.
\]

\[
\Delta^{std}\approx26{,}82\%-23{,}18\%
=\boxed{3{,}64\text{ pp}}.
\]

Chênh lệch chuẩn hóa **3,64 pp** nhỏ hơn chênh lệch gộp **10 pp**. Điều này cho thấy **thành phần new/returning quan trọng đối với mức chênh lệch quan sát**, chứ không chứng minh thành phần đó là nguyên nhân duy nhất.

~~~python
# Dùng dữ liệu 'pilot' ở trên.
weights = pilot.groupby("user_type")["eligible_users"].sum()
weights = weights / weights.sum()

standardized_rate = {}

for channel, group in pilot.groupby("channel"):
    rates = group.set_index("user_type")["rate"]
    standardized_rate[channel] = float((rates * weights).sum())

std_delta = standardized_rate["App"] - standardized_rate["Web"]

print(standardized_rate)
# {'App': khoảng 0.26818, 'Web': khoảng 0.23182}

print(f"Chênh lệch chuẩn hóa: {100 * std_delta:.2f} pp")
# Chênh lệch chuẩn hóa: 3.64 pp

assert np.isclose(std_delta, 0.03636363636363635)
~~~

**Giới hạn:** phép chuẩn hóa này chỉ xử lý khác biệt thành phần **của biến user_type đã quan sát**. Kết quả vẫn có thể chịu ảnh hưởng của các biến không đo được; đồng thời chọn kênh Web/App không ngẫu nhiên. **Không gọi chênh lệch 3,64 pp là hiệu ứng nhân quả đã điều chỉnh.**

Đối với một nghiên cứu thực tế, cần xác định liệu muốn ước lượng chênh lệch **gộp** trong quần thể hay chênh lệch **chuẩn hóa** theo một cơ cấu cố định. Đây là **hai estimand khác nhau**; không tùy ý chuyển giữa chúng sau khi xem p-value.

## 5. Xác nhận trên mẫu độc lập: điều gì xảy ra khi hiệu ứng nhỏ hơn?

Giả sử một mẫu độc lập gồm người dùng **khác mẫu tháng 10** được thu thập theo cùng hợp đồng dữ liệu trong **01–20/11/2026**, và đã được theo dõi đầy đủ đến sau ngày 27/11/2026.

**Dữ liệu xác nhận giả lập**:

| Kênh tại t0 | Người dùng đủ điều kiện | Người chuyển đổi trong 7 ngày | Tỷ lệ |
| --- | ---: | ---: | ---: |
| Web | 300 | 63 | **21,00%** |
| App | 300 | 78 | **26,00%** |
| **Tổng** | **600** | **141** | **23,50%** |

Điểm ước lượng chênh lệch:

\[
\widehat{\Delta}_{confirm}
=\frac{78}{300}-\frac{63}{300}
=0{,}26-0{,}21
=\boxed{0{,}05=5\text{ pp}}.
\]

Đây là chênh lệch nhỏ hơn mức EDA 10 pp. Việc **hiệu ứng khám phá suy giảm khi xác nhận** không hiếm gặp: phát hiện được chọn vì trông nổi bật có thể được hưởng lợi từ dao động mẫu, khác biệt cơ cấu hoặc hiện tượng hồi quy về trung bình.

### 5.1. Ví dụ kiểm định hai tỷ lệ độc lập

Nếu **mỗi người chỉ xuất hiện ở một nhóm**, mẫu đủ điều kiện được xác định trước, và có cơ sở dùng phép xấp xỉ chuẩn, một kiểm định z hai tỷ lệ có thể minh họa:

\[
\hat p_A=0{,}26,\qquad \hat p_W=0{,}21,\qquad
\hat p_{pool}=\frac{78+63}{600}=0{,}235.
\]

Sai số chuẩn dưới \(H_0\):

\[
SE_{H_0}
=\sqrt{
\hat p_{pool}(1-\hat p_{pool})
\left(\frac{1}{n_A}+\frac{1}{n_W}\right)
}.
\]

\[
z=\frac{\hat p_A-\hat p_W}{SE_{H_0}}
\approx1{,}44.
\]

Kiểm định hai phía cho **p khoảng 0,15**, lớn hơn mức \(\alpha=0{,}05\).

### 5.2. Khoảng tin cậy của chênh lệch

Để minh họa đơn giản, khoảng tin cậy **Wald xấp xỉ** 95% của chênh lệch tỷ lệ là:

\[
(\hat p_A-\hat p_W)
\pm1{,}96
\sqrt{
\frac{\hat p_A(1-\hat p_A)}{n_A}
+
\frac{\hat p_W(1-\hat p_W)}{n_W}
}.
\]

Với số liệu ví dụ, khoảng tương ứng xấp xỉ:

\[
\boxed{[-1{,}8;\ 11{,}8]\text{ điểm phần trăm}}.
\]

Diễn giải đúng:

- Điểm ước lượng của App cao hơn Web **5 pp**.
- Khoảng tin cậy xấp xỉ vẫn bao gồm **0** và cả giá trị âm: dữ liệu mới **chưa cho bằng chứng đủ mạnh để bác bỏ H0** ở mức hai phía 5%.
- Khoảng cũng chứa những mức chênh lệch dương đáng chú ý; **không kết luận rằng hai kênh tương đương**, “không có khác biệt” hoặc “App chắc chắn không giúp gì”.
- Đối với dữ liệu quan sát, kể cả khi chênh lệch có ý nghĩa thống kê, vẫn **không chứng minh App gây ra** khác biệt.

**Chú ý phương pháp:** Khoảng Wald và kiểm định z ở trên là **minh họa phép xấp xỉ**; trong nghiên cứu chính thức cần chọn phương pháp khoảng tin cậy phù hợp với cỡ mẫu/ước lượng (ví dụ các phương pháp điểm số), cách lấy mẫu, cụm phụ thuộc, phân tầng và thiết kế. Việc công thức dễ tính không thay thế kiểm tra giả định.

### 5.3. Code Python tái hiện phép tính xác nhận

~~~python
import numpy as np
from scipy.stats import norm

n_web, converted_web = 300, 63
n_app, converted_app = 300, 78

p_web = converted_web / n_web
p_app = converted_app / n_app
delta = p_app - p_web

# z-test hai tỷ lệ độc lập dưới H0: p_app = p_web.
pooled = (converted_web + converted_app) / (n_web + n_app)
se_null = np.sqrt(
    pooled * (1 - pooled) * (1 / n_web + 1 / n_app)
)

z = delta / se_null
p_value = 2 * norm.sf(abs(z))

# Khoảng Wald xấp xỉ của chênh lệch hai tỷ lệ.
se_unpooled = np.sqrt(
    p_app * (1 - p_app) / n_app +
    p_web * (1 - p_web) / n_web
)

ci_low = delta - 1.96 * se_unpooled
ci_high = delta + 1.96 * se_unpooled

print(f"Web: {100 * p_web:.2f}%")
print(f"App: {100 * p_app:.2f}%")
print(f"Chênh lệch: {100 * delta:.2f} pp")
print(f"z = {z:.2f}, p-value ≈ {p_value:.3f}")
print(f"CI 95% ≈ [{100 * ci_low:.2f}; {100 * ci_high:.2f}] pp")

assert np.isclose(delta, 0.05)
assert ci_low < 0 < ci_high
~~~

Phép kiểm định từ **số đếm tổng hợp** chỉ phù hợp với giả định những quan sát người dùng độc lập theo thiết kế và không có sự phụ thuộc bổ sung cần mô hình hóa. Nếu một user_id bị đếm hai lần, người dùng thuộc nhiều nhóm, hoặc đơn vị random hóa theo cụm, **không dùng trực tiếp công thức trên**.

### 5.4. Ví dụ tương đương bằng R

~~~r
n_web <- 300
y_web <- 63

n_app <- 300
y_app <- 78

p_web <- y_web / n_web
p_app <- y_app / n_app
delta <- p_app - p_web

pooled <- (y_app + y_web) / (n_app + n_web)
se_null <- sqrt(
  pooled * (1 - pooled) * (1 / n_app + 1 / n_web)
)

z <- delta / se_null
p_value <- 2 * pnorm(-abs(z))

se_unpooled <- sqrt(
  p_app * (1 - p_app) / n_app +
  p_web * (1 - p_web) / n_web
)

ci <- delta + c(-1, 1) * 1.96 * se_unpooled

cat("Chênh lệch:", round(100 * delta, 2), "pp\n")
cat("p-value:", round(p_value, 3), "\n")
cat("CI xấp xỉ:", round(100 * ci, 2), "pp\n")

stopifnot(delta == 0.05)
stopifnot(ci[1] < 0, ci[2] > 0)
~~~

Các kết quả là **kiểm tra phương pháp trên dữ liệu giả lập**, không phải phép kiểm định một chương trình sản phẩm thật đã triển khai.

## 6. Khi nào dùng dữ liệu mới, khi nào cần thử nghiệm?

Một phát hiện EDA có thể dẫn đến nhiều **phương án xác nhận**. Chọn phương án dựa trên câu hỏi chứ không dựa trên công cụ thuận tiện.

| Mục tiêu | Thiết kế xác nhận có thể phù hợp | Kết luận được hỗ trợ |
| --- | --- | --- |
| Xem khác biệt App/Web **có lặp lại không** | Mẫu người dùng mới, quy tắc đo lường cố định | Xác nhận hoặc chưa xác nhận **mối liên hệ mô tả** |
| Kiểm tra chênh lệch sau khi xét new/returning | Mẫu mới có biến nền đủ chất lượng, chuẩn hóa/phân tầng định trước | Khác biệt **đã điều chỉnh theo các biến đo được**, vẫn cần thận trọng |
| Kiểm tra một thay đổi giao diện **gây tăng chuyển đổi không** | A/B test gán ngẫu nhiên người dùng vào hai phiên bản | Có thể ước lượng **tác động của can thiệp được ngẫu nhiên hóa** nếu thiết kế và đo lường đạt yêu cầu |
| Dự báo tỷ lệ hoàn tất của kỳ tới | Train/validation/test chia theo thời gian, đo sai số ngoài mẫu | Khả năng **dự báo** trong điều kiện kiểm tra, không phải bằng chứng nhân quả |
| Kiểm tra một cơ chế khó random hóa | Thiết kế quan sát có chiến lược nhận dạng phù hợp, phân tích độ nhạy | Kết luận phụ thuộc giả định nhận dạng và chất lượng dữ liệu |

### 6.1. Một giả thuyết nhân quả phát sinh từ EDA

Từ phát hiện **người dùng mới chuyển đổi thấp hơn người dùng quay lại**, nhóm sản phẩm có thể đặt giả thuyết về **khả năng cải thiện hướng dẫn ban đầu**:

> “Đối với người dùng Web mới, một luồng hướng dẫn đặt chỗ mới sẽ làm thay đổi xác suất hoàn tất ít nhất một booking trong vòng bảy ngày so với giao diện hiện tại.”

Ở đây **can thiệp** được xác định: **giao diện mới B** so với **giao diện hiện tại A**. Đơn vị random hóa là **user_id**, không phải từng click hoặc từng booking.

Một kế hoạch A/B tối thiểu:

1. **Eligibility:** chỉ người dùng Web mới được xác định trước khi gán nhóm; mỗi user_id vào thử nghiệm đúng một lần.
2. **Randomization:** gán cố định A/B ở cấp user_id, xác nhận tỷ lệ gán và log exposure.
3. **Outcome:** converted_7d, đo từ thời điểm phân nhóm; người không booking vẫn ở mẫu số.
4. **Primary estimand:** chênh lệch xác suất chuyển đổi theo **nhóm được gán** (*intention-to-treat, ITT*) giữa B và A.
5. **Sample size và power:** dựa trên tỷ lệ nền có thể tái lập, mức tác động đáng quan tâm, \(\alpha\), power và thiết kế; không đơn thuần lấy số booking.
6. **Guardrail:** theo dõi tỷ lệ lỗi, hủy booking, khiếu nại hoặc chi phí phục vụ nếu phù hợp.
7. **Phân tích:** chốt trước thời điểm đọc kết quả, quy tắc đối phó missing và có cần xử lý nhiều KPI không.

Một phép so sánh ngẫu nhiên tốt có thể hỗ trợ câu hỏi **“giao diện B gây thay đổi bao nhiêu?”**. Nó không trực tiếp kiểm tra câu **“App tốt hơn Web vì sao?”**, vì **can thiệp B/A khác với kênh Web/App**. Không đánh đồng hai estimand.

### 6.2. Mức tác động đáng kể và cỡ mẫu

Giả sử người ra quyết định coi **tăng tuyệt đối 5 pp** ở tỷ lệ chuyển đổi nền khoảng **20%** là mức đáng nghiên cứu. Với kiểm định hai phía \(\alpha=0{,}05\), power 80%, phân nhóm cân bằng và các giả định độc lập đơn giản, một xấp xỉ tính cỡ mẫu cho hai tỷ lệ 20% và 25% sẽ cần **khoảng 1.100 người mỗi nhóm**.

Đây chỉ là **ước lượng sơ bộ minh họa**, không phải chỉ tiêu đã chốt. Kích thước thực tế còn phụ thuộc bỏ cuộc, biến động hành vi, tỷ lệ đủ theo dõi, randomization theo cụm, covariates và kế hoạch phân tích. Ví dụ kiểm chứng 300 người/kênh ở mục 5 có thể **không đủ độ chính xác** để phân biệt mức tăng nhỏ với 0.

Không sử dụng “p-value không nhỏ” làm lý do tự ý dừng thử nghiệm sớm, đổi ngưỡng hoặc đổi outcome. Khi cần xem dữ liệu liên tục, phải xác định **thiết kế tuần tự / alpha spending** phù hợp từ trước.

## 7. Những lỗi biến EDA thành kết luận giả

### 7.1. HARKing: giả thuyết hình thành sau khi biết kết quả

**HARKing** (*hypothesizing after results are known*) xảy ra khi người phân tích khảo sát hàng loạt dữ liệu, rồi viết báo cáo như thể giả thuyết thắng cuộc đã được đưa ra **từ trước**.

Ví dụ:

- Đã xem 30 phân khúc và 8 chỉ số.
- Chỉ nhóm “App/returning/cuối tuần” có p-value nhỏ.
- Báo cáo như thể ngay từ đầu chỉ quan tâm đúng nhóm này.

Giá trị p đó không còn mang ý nghĩa xác nhận đơn giản như một phép kiểm định định trước duy nhất. Cách xử lý là **thành thật gắn nhãn khám phá**, lưu số phép so sánh đã làm, rồi kiểm chứng ở mẫu mới hoặc dùng phương pháp suy luận có tính đến bước lựa chọn.

### 7.2. Multiple testing: thử nhiều giả thuyết

Nếu thử \(m\) kiểm định độc lập ở mức 5% trong điều kiện các giả thuyết không đều đúng, xác suất có ít nhất một kết quả dương tính giả sẽ tăng theo số phép thử. Với **20 kiểm định độc lập đều có H0 đúng**, xác suất có **ít nhất một p < 0,05** là:

\[
1-(1-0{,}05)^{20}\approx64{,}2\%.
\]

Con số trên là **minh họa dưới giả định độc lập và H0 đúng**, không phải công thức áp dụng cho mọi dashboard. Các kiểm định trên cùng người dùng thường **có tương quan**, nên xác suất thực phụ thuộc cấu trúc dữ liệu.

Có thể dùng **Bonferroni**, các phương pháp **kiểm soát FDR**, phân cấp giả thuyết hoặc mẫu độc lập. Lựa chọn phải phù hợp mục tiêu quyết định và được xác định trước; không dùng điều chỉnh chỉ khi thấy kết quả bất lợi.

### 7.3. Data leakage và chọn thông tin từ tương lai

Các lỗi điển hình:

- Xác định **user_type = returning** bằng số lần quay lại **sau t0**, dù đó là thông tin tương lai.
- Dùng giá trị “tổng số booking trong 30 ngày” làm biến dự báo kết quả **booking trong 7 ngày**.
- Chia train/test theo dòng booking khiến **cùng user_id** xuất hiện ở cả hai tập.
- Dùng cùng mẫu để chọn ngưỡng phân khúc, chọn đặc trưng rồi báo kết quả test như dữ liệu chưa từng thấy.

Dữ liệu xác nhận độc lập không chỉ là dữ liệu có **tên tệp khác**. Nó phải tránh **trùng đối tượng, trùng sự kiện** và **quyết định chọn mô hình sau khi xem kết quả xác nhận**; ranh giới thời gian cũng phải ngăn thông tin chưa tồn tại tại thời điểm dự đoán.

### 7.4. Chọn mẫu và điều kiện hóa trên hậu quả

Nếu chỉ lấy **người đã hoàn tất booking** để so tần suất kênh, ta **không còn mẫu số gồm người chưa hoàn tất**. Không thể suy ra tỷ lệ chuyển đổi từ bảng booking thành công.

Tương tự, nếu tính “tỷ lệ chuyển đổi 7 ngày” từ người truy cập hôm qua, phần lớn chưa đủ thời gian theo dõi. Cần chờ hoàn thành cửa sổ theo dõi, dùng phương pháp thời gian đến sự kiện phù hợp hoặc có quy tắc censoring rõ.

Nếu ngẫu nhiên hóa giao diện nhưng chỉ phân tích những người **đã click vào tính năng mới**, bạn đã điều kiện hóa trên một hành vi có thể chịu ảnh hưởng của chính can thiệp. Khi mục tiêu là ITT, phải phân tích theo **nhóm được gán**, kể cả người không click.

### 7.5. Sai đơn vị phân tích và phụ thuộc quan sát

Nếu một người có năm booking, việc coi năm booking đó là năm người độc lập có thể làm sai số chuẩn quá nhỏ. Dùng:

- **Một dòng/user_id** khi outcome là người dùng có chuyển đổi hay không.
- Phương pháp **cluster-robust**, mô hình phân cấp hoặc phương pháp khác phù hợp nếu phân tích ở cấp booking mà có nhiều booking/người.
- Cùng một định nghĩa kênh và cửa sổ giữa các nhóm.

Không tự dùng kiểm định hai tỷ lệ độc lập trên số **đơn hàng** nếu giả thuyết thực sự về tỷ lệ **người dùng**.

### 7.6. Thiếu phân biệt ý nghĩa thống kê và ý nghĩa thực tiễn

Bảng diễn giải:

| Kết quả | Điều có thể nói | Điều không nên nói |
| --- | --- | --- |
| p nhỏ; khoảng tin cậy hẹp quanh chênh lệch nhỏ | Có bằng chứng khác 0 theo phương pháp và giả định | Chắc chắn đáng đầu tư |
| p lớn; khoảng tin cậy rất rộng | Chưa có bằng chứng đủ mạnh để bác H0 | Hai nhóm bằng nhau |
| Ước lượng lớn; dữ liệu ít hoặc thiếu | Có tín hiệu để kiểm tra thêm | Đã xác nhận tác động lớn |
| Khoảng tin cậy nằm hoàn toàn trong vùng tác động quá nhỏ về kinh doanh | Có thể chưa đạt mức quan trọng thực tiễn theo ngưỡng đã chốt | Mọi tác động đều chính xác bằng 0 |
| Tác động thay đổi theo phân khúc được xem sau kết quả | Đó là phát hiện khám phá về dị biệt | Phân khúc đã được xác nhận độc lập |

**Kiểm định tương đương** hoặc **không thua kém** là thiết kế khác, phải có biên tương đương/không thua kém được xác định trước. Một kết quả “p > 0,05” của kiểm định khác biệt không tự tạo bằng chứng tương đương.

## 8. Hồ sơ giả thuyết có thể bàn giao cho nhóm phân tích

Một phát hiện EDA đáng triển khai nên được lưu thành **hồ sơ ngắn có cấu trúc**, đủ để nhóm khác kiểm tra mà không phải đoán ý.

| Trường | Ví dụ cho bài này |
| --- | --- |
| **Discovery ID** | EDA-CONVERSION-01 (mã minh họa) |
| **Quan sát** | App 30% (60/200), Web 20% (48/240) trong mẫu khám phá |
| **Nguồn và kỳ** | Dữ liệu giả lập, người dùng tháng 10/2026, đủ theo dõi 7 ngày |
| **Grain** | Một người dùng, kênh theo lần truy cập đủ điều kiện đầu |
| **Điều kiện đủ dữ liệu** | Có user_id, t0, channel, outcome completed_7d; không trùng nhóm |
| **Điều đã kiểm tra** | Mẫu số, trùng khóa, theo dõi đủ, tỷ lệ theo new/returning |
| **Cơ chế có thể xảy ra** | Cơ cấu người dùng, nhu cầu, UI, campaign, đo lường |
| **Giả thuyết** | Tỷ lệ converted_7d khác nhau giữa App và Web ở quần thể kiểm chứng |
| **Estimand** | Chênh lệch tỷ lệ App − Web trong quần thể độc lập |
| **Kế hoạch xác nhận** | Mẫu độc lập; hai phía; alpha=0,05; chênh lệch và CI 95% |
| **Biến điều chỉnh dự kiến** | user_type được đo trước t0; định rõ estimand nếu chuẩn hóa |
| **Ngưỡng kinh doanh** | Chênh lệch ít nhất 5 pp đáng cân nhắc, cần xác nhận chi phí |
| **Giới hạn nhân quả** | Kênh không được phân nhóm ngẫu nhiên |
| **Kết quả kiểm chứng giả lập** | App 26%, Web 21%; ước lượng +5 pp; CI xấp xỉ [-1,8; 11,8] pp |
| **Bước tiếp theo** | Bổ sung dữ liệu nền hoặc thiết kế thử nghiệm can thiệp rõ |

Có thể dùng mẫu này trong tài liệu kế hoạch phân tích, issue theo dõi hoặc biên bản báo cáo. Những con số dùng cho ví dụ phải được ghi rõ là **giả lập**, không đưa vào dashboard vận hành như số thật.

### Mẫu câu viết giả thuyết

> **Trong [quần thể và kỳ dữ liệu], [đại lượng kết quả được định nghĩa] có [chênh lệch/mối liên hệ] giữa [các nhóm có quy tắc phân loại rõ]. Ước lượng chính là [estimand] tại [đơn vị phân tích], đo trong [cửa sổ thời gian], sẽ được xác nhận bằng [thiết kế độc lập], với [thước đo bất định và ngưỡng quyết định] được chốt trước.**

Đối với giả thuyết nhân quả, phải thay **nhóm quan sát tự chọn** bằng **can thiệp cụ thể, so sánh đối chứng và thiết kế nhận dạng**.

## 9. Từ khám phá đến khuyến nghị trong DATA_ANALYTICS

Đích đến của mô-đun không phải sản xuất nhiều biểu đồ hoặc nhiều p-value, mà là chuyển câu hỏi kinh doanh thành phân tích và khuyến nghị có căn cứ.

Có thể chia quyết định thành ba mức:

**Mức 1 — Hành động về chất lượng dữ liệu:** nếu số user_id, sự kiện completed hoặc định nghĩa channel chưa tin cậy, ưu tiên sửa pipeline, làm rõ hợp đồng dữ liệu và đối soát KPI. Không nên kiểm định dữ liệu chưa đạt chất lượng.

**Mức 2 — Thu thập bằng chứng độc lập:** nếu EDA gợi ý khác biệt nhưng còn nhiều yếu tố gây nhiễu, mở mẫu xác nhận với kế hoạch trước, phân tích theo biến nền và công bố sai số. Một mẫu mới giúp đánh giá khả năng lặp lại, dù chưa tự loại hết confounding.

**Mức 3 — Thử can thiệp có kiểm soát:** nếu mục tiêu là cải thiện conversion, thử nghiệm **một thay đổi sản phẩm cụ thể** trên nhóm được phân ngẫu nhiên. So kết quả với chi phí triển khai và chỉ số bảo vệ chất lượng, thay vì tối ưu một chỉ số mà bỏ qua tác dụng phụ.

Trong cả ba mức, lưu lại **phát hiện ban đầu, giả thuyết được chốt, dữ liệu đã dùng, các quyết định điều chỉnh và kết quả đầy đủ**. Không chỉ báo cáo những phát hiện thành công; những giả thuyết không được xác nhận cũng giúp giảm lãng phí nguồn lực.

### Bảng kiểm trước khi tuyên bố giả thuyết đã được xác nhận

1. **Khác nhau rõ chưa?** Quan sát EDA, giả thuyết và kết luận có được trình bày riêng?
2. **Tập người dùng đúng chưa?** Mẫu số có cả người chưa chuyển đổi; một user_id thuộc một nhóm?
3. **Cửa sổ hợp lệ chưa?** Mọi người đã đủ thời gian quan sát sau t0?
4. **Giả thuyết xác định trước chưa?** Outcome, nhóm, hướng kiểm định, alpha và ngưỡng kinh doanh có được khóa trước dữ liệu xác nhận?
5. **Độc lập thật chưa?** Người dùng hoặc sự kiện có trùng giữa discovery/holdout không?
6. **Nhiều phép thử?** Số lượng so sánh và cách xử lý multiple testing có minh bạch?
7. **Ước lượng và bất định?** Có cả chênh lệch, khoảng tin cậy, p-value và cỡ mẫu?
8. **Đúng loại kết luận?** Dữ liệu quan sát chỉ cho liên hệ hay có thiết kế nhận dạng tác động?
9. **Đơn vị và dữ liệu đầy đủ?** Số user, booking, %, điểm phần trăm không bị trộn; missing/duplicates đã được kiểm tra?
10. **Quyết định có đáng làm?** Lợi ích kỳ vọng, guardrail, chi phí và giới hạn đã được nêu?

## 10. Bài tập thực hành

Các bài tập chỉ sử dụng **dữ liệu giả lập trong bài này**; không cộng dồn với tình huống từ bài khác.

### Bài 1 — Chuyển quan sát thành câu hỏi kiểm chứng

Một nhà phân tích nói: “App có 30% chuyển đổi còn Web có 20%, nên App chắc chắn dễ sử dụng hơn.”

Hãy tách câu nói thành **quan sát đúng**, **giải thích chưa được chứng minh** và **một giả thuyết thống kê có thể kiểm định trên mẫu mới**. Nêu đơn vị phân tích, mẫu số và thời gian theo dõi.

### Bài 2 — Tính chênh lệch gộp và theo nhóm

Dùng bốn dòng của tập khám phá:

- Web new: 180 người, 27 chuyển đổi.
- Web returning: 60 người, 21 chuyển đổi.
- App new: 80 người, 16 chuyển đổi.
- App returning: 120 người, 44 chuyển đổi.

Tính tỷ lệ Web/App gộp, chênh lệch điểm phần trăm và chênh lệch trong hai nhóm new/returning. Giải thích vì sao cần xem cơ cấu người dùng trước khi diễn giải.

### Bài 3 — Đặt H0, H1 và estimand

Nhóm nghiên cứu muốn kiểm tra **khác biệt tỷ lệ chuyển đổi 7 ngày App/Web trong một quần thể tương lai**. Hãy đặt H0, H1 cho kiểm định hai phía, viết công thức chênh lệch cần ước lượng và giải thích vì sao đây chưa phải **hiệu ứng nhân quả của việc chuyển người dùng sang App**.

### Bài 4 — Kiểm tra giá trị p và khoảng tin cậy

Mẫu độc lập có Web **63/300** và App **78/300**. Tính điểm ước lượng chênh lệch; nếu khoảng tin cậy 95% xấp xỉ là **[-1,8; 11,8] pp** và p khoảng **0,15**, chọn diễn giải đúng:

- (a) Không có tác động và hai nhóm hoàn toàn tương đương.
- (b) Chưa đủ bằng chứng bác bỏ chênh lệch bằng 0 ở mức hai phía 5%; còn bất định đáng kể.
- (c) App chắc chắn làm tăng tỷ lệ chuyển đổi 5 pp cho mọi người dùng.

Giải thích vì sao các lựa chọn còn lại sai.

### Bài 5 — Rủi ro nhiều lần kiểm định

Một người xem **20 phân khúc độc lập** khi H0 ở tất cả phân khúc đều đúng, mỗi kiểm định dùng alpha 5%. Xấp xỉ xác suất có ít nhất một kiểm định “có ý nghĩa” do ngẫu nhiên là bao nhiêu? Nếu hai mươi phân khúc không độc lập, con số minh họa có áp dụng nguyên xi được không?

### Bài 6 — Chọn thiết kế đúng loại câu hỏi

Nhóm sản phẩm muốn xác định **màn hình hướng dẫn mới B có gây tăng converted_7d cho người dùng Web mới so với màn hình A hiện tại hay không**. Hãy mô tả đối tượng đủ điều kiện, cách gán nhóm, đơn vị ngẫu nhiên, outcome chính, phân tích ITT và một chỉ số bảo vệ chất lượng.

Vì sao so sánh sẵn có giữa App và Web không trả lời được câu hỏi này?

### Bài 7 — Phát hiện rò rỉ dữ liệu

Một mô hình dự báo khả năng chuyển đổi trong bảy ngày dùng **số booking completed trong chính bảy ngày đó** làm đặc trưng; một thử nghiệm khác chỉ phân tích người đã bấm vào nút mới, bỏ người được gán nhóm nhưng không bấm.

Hai ví dụ sai ở đâu? Cần thay đổi thiết kế hoặc dữ liệu đầu vào như thế nào?

### Bài 8 — Viết quyết định có giới hạn

Từ mẫu khám phá App cao hơn Web **10 pp**, trong khi mẫu độc lập chỉ cao hơn **5 pp** với khoảng tin cậy bao gồm 0. Viết một khuyến nghị ngắn cho người quản lý, gồm: phát hiện, mức chắc chắn, một việc cần kiểm tra tiếp theo và một điều **chưa thể kết luận**.

### Gợi ý tự đối chiếu

1. **Bài 1:** Quan sát đúng là **30% (60/200) App so với 20% (48/240) Web** trong **mẫu khám phá**. “Dễ sử dụng hơn” chỉ là một giải thích chưa được kiểm định. Giả thuyết xác nhận có thể là \(\Delta=p_A-p_W\ne0\) ở quần thể mới, với **một user_id** làm đơn vị, mẫu số gồm người đủ điều kiện kể cả chưa booking, theo dõi **bảy ngày sau t0**.
2. **Bài 2:** Web **48/240=20%**, App **60/200=30%**, chênh **10 pp**. New: **20% − 15% = 5 pp**; returning: **44/120 − 21/60≈1,67 pp**. App có tỷ lệ returning **60%**, Web chỉ **25%**, nên thành phần nhóm giúp giải thích một phần chênh lệch gộp. Chuẩn hóa theo cơ cấu mẫu chung trong mục 4 cho khoảng **3,64 pp**.
3. **Bài 3:** \(H_0:p_A-p_W=0\); \(H_1:p_A-p_W\ne0\), estimand là chênh lệch **xác suất chuyển đổi 7 ngày có điều kiện theo kênh đầu**. Kênh do người dùng chọn; những đặc điểm khác nhau có thể gây nhiễu, nên đây chưa phải tác động của một can thiệp.
4. **Bài 4:** Điểm ước lượng **26%−21%=5 pp**. Đáp án **(b)**. Khoảng chứa 0 nên chưa đủ bằng chứng bác H0 ở mức 5%; nó cũng chứa nhiều giá trị khác 0 nên không chứng minh tương đương. Chưa có randomization cho kênh nên không thể diễn giải nhân quả.
5. **Bài 5:** \(1-0{,}95^{20}\approx64{,}2\%\) trong **điều kiện các kiểm định độc lập và tất cả H0 đúng**. Với kiểm định tương quan, xác suất thực thay đổi; không áp dụng nguyên con số đó.
6. **Bài 6:** Randomize **user_id Web mới** vào A hoặc B trước khi exposure; giữ nhóm gán ổn định; outcome **có ít nhất một booking hoàn tất trong 7 ngày**; phân tích ITT trên tất cả người được gán đủ điều kiện; guardrail ví dụ tỷ lệ lỗi đặt chỗ hoặc hủy. So sánh App/Web là quan sát giữa các kênh, không phải A/B ngẫu nhiên của giao diện mới.
7. **Bài 7:** Đặc trưng dùng booking trong tương lai gây **data leakage**. Chỉ dùng thông tin có trước thời điểm dự báo. Chỉ giữ người đã click tạo **chọn mẫu sau can thiệp**, làm sai estimand ITT; phải phân tích theo nhóm được gán và theo dõi đủ người trong mẫu.
8. **Bài 8:** Một câu trả lời hợp lệ: “Mẫu khám phá cho thấy App cao hơn 10 pp, nhưng mẫu độc lập chỉ ước lượng cao hơn 5 pp với khoảng tin cậy xấp xỉ [-1,8; 11,8] pp. Chưa đủ bằng chứng để khẳng định chênh lệch ổn định hay tác động nhân quả. Ưu tiên đối soát cơ cấu new/returning, thu thập thêm dữ liệu nền và thiết kế thử nghiệm cho một thay đổi giao diện cụ thể trước khi phân bổ lại ngân sách.”

## Kết luận

**EDA tạo ra câu hỏi tốt, không tự xác nhận câu trả lời.** Để biến một mẫu hình thành giả thuyết đáng kiểm tra, hãy ghi rõ quan sát và chất lượng dữ liệu, nêu các cơ chế cạnh tranh, xác định **quần thể, đơn vị quan sát, outcome, mẫu số, estimand, H0/H1, mức độ quan trọng thực tiễn**, sau đó chốt thiết kế xác nhận trước khi mở dữ liệu mới. Diễn giải kết quả qua **ước lượng, độ bất định và giới hạn nhân quả**, tránh biến p-value thành quyết định tự động.

Cách tiếp cận này giúp DATA_ANALYTICS chuyển phát hiện ban đầu thành kế hoạch phân tích có thể tái lập, kết nối khám phá bằng Python hoặc R với kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, cuối cùng đưa ra **khuyến nghị kinh doanh có căn cứ**.
