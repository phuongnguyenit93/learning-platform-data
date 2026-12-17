# Xác định can thiệp, kết quả, đơn vị và nhóm đối chứng

Trong **DATA_ANALYTICS**, người phân tích không chỉ mô tả *đã xảy ra điều gì* mà còn thường được hỏi: **“Nếu chúng ta thay đổi sản phẩm hoặc chính sách, kết quả kinh doanh sẽ khác đi bao nhiêu?”**. Đây là câu hỏi nhân quả. Muốn trả lời có căn cứ, trước cả khi mở Python/R hay chạy một mô hình, cần xác định rõ **can thiệp (treatment)**, **kết quả (outcome)**, **đơn vị (unit)** và **nhóm đối chứng (control/comparison group)**.

Nếu bốn yếu tố này không khớp, một phân tích có thể chạy thành công, có hàng triệu dòng và cho p-value rất nhỏ nhưng vẫn trả lời **sai câu hỏi**. Ví dụ: phân giao diện theo *người* nhưng phân tích theo *lượt nhấp*; gọi “đã nhấp nút” là nhóm can thiệp; so người được nhắm quảng cáo với người không được nhắm mà không xét khác biệt có sẵn; hoặc gắn người mới tham gia thử nghiệm hôm qua thành “không chuyển đổi trong bảy ngày”.

Bài thuộc chương **Cơ sở suy luận nhân quả** này đi từ câu hỏi kinh doanh đến một thiết kế phân tích có thể kiểm toán. Ví dụ xuyên suốt là **một nền tảng cho thuê giả định** thay đổi giao diện gửi yêu cầu liên hệ. Các số liệu, mã người dùng và giả thuyết chỉ là **dữ liệu học tập tổng hợp**, không phải kết quả thí nghiệm hay thông tin nội bộ thực tế.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt câu hỏi **mô tả**, **dự báo** và **nhân quả**, không coi tương quan là tác động.
2. Viết định nghĩa can thiệp đủ cụ thể: **ai nhận gì, vào lúc nào, so với phiên bản nào**.
3. Xác định **đơn vị đủ điều kiện**, **đơn vị phân ngẫu nhiên/chọn can thiệp**, **đơn vị quan sát**, **đơn vị phân tích** và mức độ phụ thuộc giữa các đơn vị.
4. Định nghĩa outcome cùng **grain, cửa sổ, thời điểm bắt đầu, mẫu số, trạng thái thiếu và nguồn sự kiện**.
5. Chọn nhóm đối chứng hợp lý, tránh so sánh người dùng **tự chọn** can thiệp với người không tự chọn mà bỏ qua yếu tố gây nhiễu.
6. Diễn giải **potential outcomes**, **phản thực (counterfactual)**, **ATE** và **ITT**, đồng thời hiểu vì sao không quan sát được hai kết quả tiềm năng của cùng người trong cùng điều kiện.
7. Nêu các điều kiện nhận dạng nhân quả như **exchangeability**, **positivity**, **consistency**, hạn chế can thiệp chéo và sự đầy đủ của outcome.
8. Phân biệt thiết kế A/B ngẫu nhiên với so sánh quan sát; hiểu rủi ro **confounding, selection bias, attrition** và biến hậu can thiệp.
9. Dùng mã Python/pandas, R và SQL để chuẩn bị, đối soát một thiết kế giả định và diễn giải hiệu số tỷ lệ đúng đơn vị.
10. Viết một **causal analysis contract** và báo cáo kết quả có phạm vi suy luận, bất định và giới hạn rõ ràng.

## 2. Một câu hỏi kinh doanh, ba loại câu trả lời khác nhau

Giả sử nhóm sản phẩm cân nhắc thay nút **“Gửi yêu cầu liên hệ”** bằng một giao diện mới có chỉ dẫn rõ hơn và ít bước hơn.

| Kiểu câu hỏi | Phát biểu | Phương pháp điển hình | Điều chưa được bảo đảm |
| --- | --- | --- | --- |
| **Mô tả** | “Người đã thấy giao diện mới có tỷ lệ gửi liên hệ là bao nhiêu?” | Tổng hợp tỷ lệ theo nhóm | Không chứng minh giao diện gây ra tỷ lệ ấy |
| **Dự báo** | “Người nào có khả năng gửi liên hệ trong bảy ngày tới?” | Hồi quy/mô hình dự báo | Một biến dự báo mạnh chưa chắc là đòn bẩy can thiệp |
| **Nhân quả** | “Nếu cùng một người đủ điều kiện được **gán giao diện mới thay vì cũ**, xác suất gửi liên hệ trong bảy ngày sẽ thay đổi thế nào?” | Thiết kế ngẫu nhiên hoặc chiến lược nhận dạng nhân quả phù hợp | Cần giả định rõ, đo lường đúng và đối chứng đáng tin |

Câu hỏi nhân quả chứa một **so sánh giữa hai thế giới có thể xảy ra**: thế giới một người nhận giao diện mới và thế giới chính người đó nhận giao diện cũ trong cùng hoàn cảnh đủ điều kiện. Ta không thể quan sát đồng thời cả hai thế giới cho người ấy; vì vậy cần thiết kế đối chứng để **ước lượng kết quả phản thực**.

**Câu hỏi định hướng:** “Nếu không triển khai giao diện mới, những người được triển khai sẽ có kết quả gì?” Nhóm đối chứng được xây dựng để hỗ trợ trả lời câu hỏi này, không chỉ để cung cấp một mẫu số khác.

## 3. Bốn yếu tố phải chốt cùng nhau

| Yếu tố | Câu hỏi cần trả lời | Ví dụ được chọn cho bài |
| --- | --- | --- |
| **Can thiệp (T)** | Thay đổi gì? Nhận từ khi nào? Khác nhóm C ở đâu? | Được **phân giao diện liên hệ mới** tại lần truy cập tìm thuê đủ điều kiện đầu tiên |
| **Kết quả (Y)** | Đo thành công/thất bại cụ thể nào, trong bao lâu? | Có **ít nhất một yêu cầu liên hệ hợp lệ** trong **7 ngày kể từ thời điểm phân nhóm** |
| **Đơn vị (i)** | Ai có thể được nhận một phiên bản? Ai đóng góp một outcome? | Một **`user_id` đủ điều kiện**; **một dòng mỗi người** trong phân tích |
| **Nhóm đối chứng (C)** | Điều gì xảy ra thay cho can thiệp? Cơ hội và cách đo có tương đồng không? | Cùng người đủ điều kiện nhưng được **phân giao diện hiện tại**, theo dõi cùng quy tắc |

Chỉ khi bốn câu trả lời nhất quán, ta mới có thể xác định **đại lượng cần ước lượng (estimand)** và chọn kiểm định/ước lượng phù hợp.

### 3.1. Bảng “hợp đồng phân tích” tối thiểu

| Thuộc tính | Quy tắc minh họa |
| --- | --- |
| `eligible_user` | Người có tài khoản hợp lệ, truy cập trang tìm thuê và có quyền gửi liên hệ tại thời điểm chọn mẫu |
| `t0` | **Thời điểm xác định đủ điều kiện và phân nhóm**, trước khi giao diện mới có thể tác động |
| `assignment` | C hoặc T, gán một lần theo người và **giữ ổn định** trong suốt cửa sổ |
| `treatment_version` | T = nút + hướng dẫn mới; C = giao diện hiện tại, ngoài khác biệt chỉ định phải giữ các điều kiện triển khai đã thống nhất |
| `outcome` | `converted_7d=1` nếu có ≥1 sự kiện `valid_contact_submitted` được xác minh có thời gian sự kiện trong `[t0, t0+7 ngày)` |
| `follow_up` | Cần quan sát đầy đủ **7 ngày** sau `t0` và có đủ log trước khi gắn `0` |
| `unit_of_analysis` | **Một người**, dù họ có nhiều phiên hoặc nhiều tin xem |
| `estimand` | Chênh lệch tỷ lệ outcome khi được **phân T thay vì C**, trên tập đủ điều kiện lúc `t0` |
| `primary_analysis` | Theo **nhóm đã được gán** (*intention-to-treat*, ITT); không tự loại người không nhấp |
| `baseline_factors` | `prior_activity` (new/active) được đo **trước `t0`**, để kiểm tra cân bằng và phân tầng nếu có kế hoạch |

**Lưu ý:** mức “đủ điều kiện” ở đây là quy tắc đặt cho bài học, không có nghĩa nền tảng thực đang sử dụng quy tắc đó. Khi triển khai thật, phải chốt chi tiết tài khoản thử nghiệm/bot, thị trường, quốc gia, quy tắc gộp tài khoản và thời gian, cùng các trường hợp loại trừ.

## 4. Can thiệp phải là một hành động có thể mô tả và thực hiện

Trong suy luận nhân quả, một **treatment** tốt là một lựa chọn có thể hình dung rõ **nếu áp dụng cho cùng một đơn vị**. Tại đây:

- **`T=1`:** hệ thống gán người dùng giao diện mới gồm nút gửi và chỉ dẫn thao tác theo đặc tả phiên bản `contact_cta_v2`.
- **`T=0`:** hệ thống gán giao diện hiện tại `contact_cta_v1`.
- Cả hai đều bắt đầu từ thời điểm `t0` và được duy trì trên các phiên thuộc cửa sổ theo dõi.
- Tất cả người dùng hợp lệ có cơ hội được gán vào cả hai nhóm theo cơ chế thử nghiệm đã định.

Định nghĩa **“người đã nhấp nút”** là nhóm điều trị **không tương đương** với “người được gán giao diện mới”: nhấp xảy ra **sau khi can thiệp đã tác động** và có thể phản ánh mức quan tâm sẵn có của người dùng. Nhóm những người đã nhấp khác hẳn nhóm không nhấp ngay cả khi giao diện không có tác động.

### 4.1. Những câu hỏi làm rõ phiên bản can thiệp

1. Giao diện mới chỉ đổi **nhãn nút**, hay đồng thời đổi **vị trí, số bước, hình ảnh, thông báo**?
2. Người có hai thiết bị có luôn nhận cùng phiên bản không?
3. Có người từng thấy bản mới trước `t0` hoặc dùng nhiều tài khoản không?
4. Có chính sách marketing, thông báo đẩy, ưu đãi hay thuật toán xếp hạng nào thay đổi **đồng thời chỉ ở nhóm T** không?
5. Nhân viên hỗ trợ/người cho thuê có biết ai thuộc T và thay đổi cách phục vụ không?
6. Phiên bản có được thay giữa thời gian thử nghiệm không?

Nếu T thực tế là **một gói nhiều thay đổi**, estimand có thể là tác động của **cả gói**; không tự kết luận phần tăng chuyển đổi đến từ **riêng màu nút** hoặc **riêng dòng hướng dẫn** nếu chưa có thiết kế tách thành phần.

### 4.2. “Có can thiệp” không phải một nhãn đủ rõ

Các biến như `is_treated`, `feature_used` hoặc `campaign_exposed` trong dữ liệu có thể biểu diễn:

- **Được gán (`assigned`)**;
- **Thực sự hiển thị (`exposed`)**;
- **Tự quyết định sử dụng (`used`)**;
- **Hoàn tất thao tác (`completed`)**.

Bốn biến khác nhau và có thể có cơ chế nhân quả khác nhau. Trước khi chạy mô hình, hãy hỏi trường dữ liệu đại diện **quyết định trước outcome** hay **hành vi/điều kiện phát sinh sau assignment**.

## 5. Kết quả phải có định nghĩa đo lường kiểm chứng được

Một cụm từ như “tăng engagement” không đủ để làm outcome nhân quả. Ta phải xác định **hành vi**, **mẫu số**, **thời điểm** và **cách xử lý dữ liệu thiếu**.

### 5.1. Outcome nhị phân ở grain người

Định nghĩa:

\[
Y_i=
\begin{cases}
1,&\text{nếu người }i\text{ gửi ≥1 liên hệ hợp lệ trong 7 ngày},\\
0,&\text{nếu đủ 7 ngày, log hoàn chỉnh và không có sự kiện ấy}.
\end{cases}
\]

Một người gửi **5 yêu cầu** vẫn có `Y_i=1`, không phải 5. Người xem 30 trang nhưng không gửi yêu cầu có `Y_i=0` **nếu** đã đủ quan sát bảy ngày. Người chưa đủ ngày theo dõi hoặc mất log phải được gắn **`PENDING`/**`UNKNOWN`**, không điền 0.

Tỷ lệ chuyển đổi của nhóm `g`:

\[
\widehat p_g
=\frac{\#\{\text{người được gán nhóm }g\text{ có }Y_i=1\}}
{\#\{\text{người được gán nhóm }g\text{ đủ điều kiện phân tích}\}}.
\]

Trong ví dụ chính, kết quả đã được quan sát đầy đủ, nên mọi người đủ điều kiện đều có `Y_i∈\{0,1\}`. Với dữ liệu thật bị thiếu, **không** được lặng lẽ loại người thiếu mà vẫn gọi mẫu còn lại là toàn bộ ITT.

### 5.2. Gốc thời gian phải xảy ra trước outcome

**`t0` là thời điểm phân nhóm**, được xác định từ sự kiện đủ điều kiện. Không dùng thời điểm “người đầu tiên nhấp vào nút mới” làm gốc so nhóm T với C, vì sự kiện ấy xảy ra **sau can thiệp**, có thể không bao giờ xảy ra với một số người và có thể tạo **immortal-time/selection bias**.

Khi xây bảng:

- `assignment_time` ≤ `event_time` cho outcome hợp lệ.
- `event_time` nằm trong khoảng `[assignment_time, assignment_time + 7 ngày)`.
- `data_as_of` đủ muộn để hoàn tất cửa sổ và thời gian backfill cần thiết.
- Bản ghi sửa/xóa hoặc sự kiện đến trễ phải có chính sách rõ ràng.

### 5.3. Guardrails không thay outcome chính

Tăng số liên hệ có thể đi cùng tăng **spam, liên hệ sai đối tượng, khiếu nại** hoặc giảm chất lượng tin. Hãy định nghĩa **primary outcome** và một số **guardrails** có cơ sở trước khi xem kết quả. Đừng đổi primary từ “liên hệ hợp lệ 7 ngày” sang “lượt nhấp 24 giờ” chỉ vì kết quả chỉ số sau đẹp hơn.

## 6. Đơn vị: một người, một tin hay một cụm?

Trong một phân tích nhân quả, có ít nhất bốn khái niệm phải phân biệt:

| Khái niệm | Ý nghĩa | Trong ví dụ |
| --- | --- | --- |
| **Đơn vị đủ điều kiện** | Ai có thể tham gia thiết kế? | Người dùng đủ điều kiện tại `t0` |
| **Đơn vị gán can thiệp** | Cơ chế chọn T/C hoạt động ở cấp nào? | `user_id` |
| **Đơn vị đo outcome** | Kết quả được ghi nhận ở cấp nào? | Từ event → cờ **mỗi người** |
| **Đơn vị phân tích/suy luận** | Quan sát nào được đưa vào so sánh và tính SE? | **Người** được gán |

Một người có nhiều tin đã xem hoặc nhiều lần mở app, nhưng **không** được nhân số người lên theo số phiên. Nếu dùng `COUNT(*)` của bảng event sau `JOIN` để làm mẫu số, người hoạt động nhiều sẽ có trọng số quá lớn.

### 6.1. Khi cần ngẫu nhiên hóa theo cụm

Giả sử người cho thuê quản lý nhiều tin và có thể chia sẻ một giao diện chung cho nhân viên. Nếu phân phiên bản **theo tin** nhưng người quản lý phản ứng chung, can thiệp tại một tin có thể ảnh hưởng các tin khác (**spillover/interference**). Khi ấy có thể phải phân nhóm **theo người cho thuê hoặc tòa nhà**, rồi phân tích với **cụm là đơn vị phân nhóm chính**, tính sai số chuẩn đúng thiết kế.

**400 tin từ 20 tòa được phân theo tòa không tự tương đương 400 quan sát độc lập.** Số cụm và tương quan trong cụm ảnh hưởng đáng kể đến power và bất định.

### 6.2. Nếu người đăng có nhiều tài khoản?

Một người có hai `user_id` có thể thấy cả C lẫn T. Nếu đó là vấn đề thực tế, phải có quy tắc đơn vị và ghép nhận dạng **trước randomization**, hoặc đánh giá can thiệp chéo theo thiết kế. Không tùy ý xóa những ID không theo kỳ vọng **sau khi biết outcome**.

## 7. Nhóm đối chứng: “điều gì sẽ xảy ra nếu không đổi?”

**Nhóm đối chứng** nhằm mô phỏng phân phối kết quả của người được can thiệp **nếu thay vào đó họ nhận điều kiện so sánh**. Trong A/B:

- T = **giao diện mới**.
- C = **giao diện hiện tại** (*active control*).
- C và T cùng tập tiêu chí đủ điều kiện, cùng quy tắc đo, khoảng thời gian, mức chất lượng log và khả năng tiếp cận hành động.
- Sự khác biệt có chủ đích chính là phiên bản giao diện được gán.

Nhóm đối chứng không nhất thiết là **“không có gì”**: nó có thể là quy trình hiện tại, chính sách chuẩn, placebo phù hợp hay một phiên bản sản phẩm khác. Cần xác định **so sánh cụ thể nào phục vụ quyết định**.

### 7.1. Đối chứng tốt cần điều gì?

1. **Cùng quần thể đủ điều kiện** trước khi biết nhóm.
2. **Khả năng được nhận cả hai điều kiện**: không có tầng người buộc phải thuộc một nhóm (trừ thiết kế có lý do riêng).
3. **Cơ chế phân nhóm minh bạch**, lý tưởng là ngẫu nhiên khi khả thi và phù hợp đạo đức.
4. **Cùng định nghĩa outcome và thời gian theo dõi**; không đo T trong 7 ngày nhưng C trong 1 ngày.
5. **Không chọn mẫu theo hành vi hậu can thiệp**.
6. **Theo dõi sự khác biệt không mong muốn** về thời gian triển khai, thiết bị, thị trường, log và chính sách.

### 7.2. Vì sao không dùng người “chưa từng nhấp nút” làm đối chứng?

Không nhấp nút có thể do ít nhu cầu thuê, ít thời gian, giao diện khó dùng hoặc không nhìn thấy nút. Đây đều là yếu tố liên quan đến outcome. So “người đã nhấp” với “người chưa nhấp” trộn **tác động giao diện** với **sự tự lựa chọn/khả năng tiếp cận**.

**Đối chứng ở đây phải là nhóm được gán giao diện cũ**, không phải nhóm tình cờ không dùng giao diện mới.

## 8. Kết quả tiềm năng và vấn đề phản thực

Trong khung **potential outcomes**, với mỗi người `i`:

- `Y_i(1)`: kết quả nếu người ấy **được gán T**.
- `Y_i(0)`: kết quả nếu **cùng người ấy được gán C**.
- `\tau_i=Y_i(1)-Y_i(0)`: tác động cá nhân của việc được gán T, với định nghĩa điều kiện cố định.

Nhưng ta chỉ quan sát **một** trong hai kết quả:

\[
Y_i=A_iY_i(1)+(1-A_i)Y_i(0),
\]

trong đó `A_i=1` nếu được phân T và `A_i=0` nếu được phân C.

### 8.1. Một ví dụ bốn người để nhìn phần không quan sát

Bảng sau là **thí nghiệm tưởng tượng**: người dạy biết cả hai kết quả tiềm năng để kiểm tra số học, còn nhà phân tích thật chỉ thấy **cột quan sát được**.

| Người | `Y_i(0)` giả định | `Y_i(1)` giả định | Nhóm được gán | Outcome quan sát | `Y_i(1)-Y_i(0)` trong thế giới mô phỏng |
| --- | ---: | ---: | --- | ---: | ---: |
| U01 | 0 | 1 | T | **1** | +1 |
| U02 | 0 | 0 | T | **0** | 0 |
| U03 | 1 | 1 | C | **1** | 0 |
| U04 | 0 | 1 | C | **0** | +1 |

Trong thế giới mô phỏng, trung bình tác động cá nhân:

\[
\mathrm{ATE}=\frac{1+0+0+1}{4}=0{,}5,
\]

tức **+50 điểm phần trăm** cho bốn người nếu so đầy đủ hai kết quả tiềm năng. Nhưng **chênh lệch trung bình outcome quan sát** giữa T và C ở lần phân nhóm cực nhỏ này là:

\[
\frac{1+0}{2}-\frac{1+0}{2}=0.
\]

Vậy một lần phân nhóm ngẫu nhiên có thể tình cờ cho chênh lệch mẫu **khác tác động trung bình thật** dù cơ chế ngẫu nhiên hóa hợp lệ. Trên nhiều lần phân nhóm theo thiết kế hợp lệ, ước lượng hiệu số trung bình có tính chất tốt **theo kỳ vọng**; một lần chạy không được bảo đảm trùng ATE.

**Không quan sát được đồng thời `Y_i(1)` và `Y_i(0)` của cùng người trong cùng lần ra quyết định** chính là **fundamental problem of causal inference**. Nhóm đối chứng và giả định nhận dạng giúp xây một cách ước lượng phần không quan sát, chứ không làm phản thực trở thành một event log có thật.

## 9. Estimand: ATE, ATT và ITT không phải tên gọi thay thế nhau

**Estimand** trả lời “Tác động **của can thiệp nào**, trên **dân số nào**, đo **outcome nào**, theo **thước đo nào**?”.

### 9.1. Average Treatment Effect (ATE)

\[
\mathrm{ATE}
=E[Y(1)-Y(0)].
\]

Đây là tác động trung bình của T so với C trên **dân số mục tiêu đã xác định**. Nếu outcome nhị phân, ATE là **chênh lệch xác suất**.

### 9.2. Average Treatment Effect on the Treated (ATT)

\[
\mathrm{ATT}
=E[Y(1)-Y(0)\mid A=1].
\]

ATT hỏi về tác động trung bình trên **những người thực sự thuộc nhóm can thiệp theo định nghĩa `A`**. Trong nghiên cứu quan sát tự chọn dùng giao diện, ATT trên người tự chọn **khác mục tiêu** với ATE toàn bộ người đủ điều kiện.

**Cần nói rõ `A` là assignment hay treatment uptake.** Trong thử nghiệm sản phẩm, một người **được gán** T chưa chắc đã thực sự xem hay dùng tính năng. Vì vậy ATT “trên người đã sử dụng tính năng” không tự bằng ITT “trên người được gán”.

### 9.3. Intention-to-treat (ITT)

Với thí nghiệm ngẫu nhiên hóa giao diện, **ITT** thường là tác động của **việc được gán T thay vì C**, giữ người đúng nhóm phân ban đầu, dù họ có mở giao diện, nhấp hay tuân thủ hoàn toàn hay không.

\[
\mathrm{ITT}
=E[Y\mid A=1]-E[Y\mid A=0]
\]

là **hiệu số quan sát có thể ước lượng tác động nhân quả của assignment** trong thiết kế ngẫu nhiên hợp lệ với các điều kiện cần thiết. Không nên chuyển người không nhấp sang Control rồi vẫn gọi đó là ITT.

Khi mọi người được gán T đều nhận cùng can thiệp như dự kiến và không có vấn đề tuân thủ, ATE của **chế độ assignment** và tác động của việc nhận can thiệp có thể gần nhau về nội dung. Nhưng nếu có noncompliance/crossover, chúng là **những đại lượng khác**; muốn ước lượng tác động khi thực nhận có thể cần thêm giả định/phương pháp như instrumental variables, không chỉ lọc theo người dùng tính năng.

## 10. Thiết kế A/B giả định: phân nhóm theo người, đo theo người

Để minh họa đối chứng ngẫu nhiên, giả sử có **400 người đủ điều kiện**:

- **200 người thuộc nhóm `new`**: chưa từng gửi yêu cầu liên hệ trước `t0`.
- **200 người thuộc nhóm `active`**: đã gửi yêu cầu liên hệ trước `t0`.
- Phân nhóm ngẫu nhiên theo người trong **từng tầng baseline** để có **100 C và 100 T** ở mỗi tầng.
- Tổng **200 C** và **200 T**.
- Mọi người có đủ **7 ngày outcome** và log đã được xác minh, không có can thiệp chéo trong tình huống mô phỏng.

**Lưu ý về tính xác thực:** bảng dưới đây là **số đếm được tạo ra để học tính toán**, không phải kết quả của việc chạy một thuật toán ngẫu nhiên thực tế. Ta **giả định thiết kế assignment hợp lệ**, rồi quan sát một bảng outcome phù hợp với thiết kế; bản thân việc đặt số 100/100 không chứng minh một hệ thống thực đã randomize đúng.

| prior_activity trước `t0` | Assignment | Người đã gán | Có ≥1 liên hệ hợp lệ | Không có | Tỷ lệ |
| --- | --- | ---: | ---: | ---: | ---: |
| **new** | C | 100 | 10 | 90 | **10%** |
| **new** | T | 100 | 18 | 82 | **18%** |
| **active** | C | 100 | 30 | 70 | **30%** |
| **active** | T | 100 | 38 | 62 | **38%** |
| **Tổng** | **C** | **200** | **40** | **160** | **20%** |
| **Tổng** | **T** | **200** | **56** | **144** | **28%** |

Đối soát: tổng outcome **96 người có chuyển đổi**, **304 người không chuyển đổi**; `96+304=400`. Mỗi người đúng một nhóm, và phân bố `prior_activity` giữa C/T được cân bằng theo thiết kế.

### 10.1. Tác động ITT ước lượng từ bảng

\[
\widehat p_C=\frac{40}{200}=20\%,\quad
\widehat p_T=\frac{56}{200}=28\%.
\]

\[
\widehat\Delta_{\mathrm{ITT}}
=\widehat p_T-\widehat p_C
=0{,}28-0{,}20
=0{,}08.
\]

**Ước lượng chênh lệch là +8 điểm phần trăm**. So tương đối với Control: `0,08/0,20=40\%` **tăng tương đối**. Hai đơn vị này không được dùng lẫn lộn.

Ở cả hai tầng baseline:

- `new`: `18\%-10\%=+8` điểm phần trăm.
- `active`: `38\%-30\%=+8` điểm phần trăm.

Trong ví dụ này, chênh lệch theo hai tầng **tình cờ giống nhau**; nó không có nghĩa giao diện thật sẽ tác động đồng nhất ở mọi người hoặc mọi thị trường.

### 10.2. Chênh lệch quan sát không phải tác động thật đã biết chính xác

Ngay cả khi randomization hợp lệ, `+8` điểm phần trăm là **ước lượng** từ 400 người. Nó có **sai số lấy mẫu/phân nhóm**. Một khoảng Wald hai phía 95% minh họa cho chênh lệch:

\[
\begin{aligned}
SE_{\widehat\Delta}
&=\sqrt{\frac{0{,}20(0{,}80)}{200}
+\frac{0{,}28(0{,}72)}{200}}\\
&\approx0{,}04252,\\
\widehat\Delta\pm1{,}96SE
&\approx[-0{,}0033;\ 0{,}1633].
\end{aligned}
\]

Đổi thành **điểm phần trăm**, khoảng gần đúng từ **−0,33 đến +16,33 điểm phần trăm**, chứa **0**. Kiểm định z hai tỷ lệ gộp hai phía cho `p≈0,061` nếu dùng giả định độc lập như ví dụ.

**Không viết “giao diện chắc chắn tăng 8 điểm phần trăm”.** Nên viết: **“Mẫu ghi nhận tăng +8 điểm phần trăm, nhưng còn bất định lớn; với kiểm định và khoảng xấp xỉ minh họa, chưa bác bỏ `H_0` ở mức 5%.”**

**Giới hạn công thức:** khoảng Wald và kiểm định z dùng ở đây để học. Khi triển khai thật, dùng phương pháp phù hợp với phân tầng ngẫu nhiên, trọng số nếu có, cỡ mẫu, phụ thuộc cụm và kế hoạch đã đăng ký. Một thí nghiệm đã cân bằng theo tầng có thể phân tích theo block đúng thiết kế để cải thiện độ chính xác; công thức gộp giản lược không phải cách duy nhất.

## 11. Vì sao ngẫu nhiên hóa hữu ích, nhưng không thần kỳ?

**Random assignment** làm việc được phân T/C độc lập với nhiều đặc điểm đã có trước assignment **trong kỳ vọng của cơ chế thiết kế**. Khi cơ chế hợp lệ, sự khác nhau giữa hai nhóm không còn do người dùng tự quyết định vào nhóm nào.

Tuy nhiên, ngẫu nhiên hóa:

- **Không bảo đảm** mỗi đặc điểm nền cân bằng chính xác trong **một lần** rút, trừ khi có ràng buộc/chặn riêng.
- **Không tự sửa** lỗi ghi outcome, người đổi nhóm, sự kiện đến muộn, người trùng ID hoặc can thiệp chéo.
- **Không ngăn** việc nhà phân tích chọn lọc nhiều KPI, thay cửa sổ hoặc chỉ giữ nhóm có kết quả đẹp.
- **Không tự đại diện** cho người dùng ngoài quần thể đủ điều kiện tại `t0`.
- **Không biến** một hiệu ứng có p-value lớn thành chứng minh “không có tác động”.

Randomization tăng khả năng **nhận dạng tác động của assignment** trong quần thể thử nghiệm. **Hiệu lực nội tại** và **khả năng suy rộng** vẫn là hai câu hỏi riêng.

### 11.1. Kiểm tra sample ratio mismatch (SRM)

Nếu mục tiêu gán 50:50 nhưng số người phân nhóm ghi nhận chênh rất mạnh, cần điều tra cấu hình assignment, nhận diện user, điều kiện log và tiêu chí loại. Kiểm tra SRM có thể cảnh báo sai sót nhưng không tự chứng minh từng lần rút phải đúng 200/200. Trong ví dụ, 200/200 là **kết quả được thiết kế cân bằng**, không phải bằng chứng duy nhất cho phân nhóm hợp lệ.

## 12. Sơ đồ nhân quả: trước và sau can thiệp là hai loại biến khác nhau

Giả sử `prior_activity` biểu thị mức sử dụng **trước `t0`**; `button_click` là hành vi **sau** khi nhận giao diện; `converted_7d` là outcome.

### 12.1. Khi người dùng tự chọn giao diện mới

~~~mermaid
flowchart LR
    X["Mức hoạt động trước t0"] --> T["Tự chọn giao diện mới"]
    X --> Y["Có liên hệ hợp lệ trong 7 ngày"]
    T --> Y
~~~

Nếu người hoạt động nhiều vừa **dễ chọn giao diện mới** vừa **dễ gửi liên hệ**, đường `T ← X → Y` là một **đường gây nhiễu (backdoor/confounding path)**. Chỉ so tỷ lệ T/C thô sẽ trộn tác động cần nghiên cứu với khác biệt về mức hoạt động trước đó.

### 12.2. Khi ngẫu nhiên gán và có hành vi hậu can thiệp

~~~mermaid
flowchart LR
    A["Phân nhóm ngẫu nhiên C/T"] --> M["Nhấp / dùng tính năng sau t0"]
    A --> Y["Có liên hệ hợp lệ"]
    U["Nhu cầu thuê và thời gian rảnh"] --> M
    U --> Y
    M --> Y
~~~

Nếu lọc **chỉ người đã nhấp `M=1`**, ta chọn dựa trên biến bị assignment và nhu cầu người dùng cùng ảnh hưởng. Sự so sánh sau lọc có thể bị **selection/collider bias**, không còn trực tiếp là ITT. Nếu `M` là một phần con đường tác động, điều chỉnh nó còn có thể **chặn một phần tác động** muốn đo.

**Quy tắc thực hành:** kiểm tra mốc thời gian tạo biến trước khi đưa vào mô hình điều chỉnh hay điều kiện lọc. “Biến dự báo mạnh” không có nghĩa “biến thích hợp để kiểm soát trong phân tích nhân quả”.

## 13. Nghiên cứu quan sát: nhóm tự chọn không phải đối chứng ngẫu nhiên

Xét một **bộ dữ liệu giả định khác và độc lập**, trong đó người dùng **tự chọn** dùng giao diện mới; không có random assignment. Có **320 người**, gồm 160 `active` và 160 `new`.

| Baseline trước can thiệp | Nhóm tự chọn | Số người | Gửi liên hệ | Tỷ lệ |
| --- | --- | ---: | ---: | ---: |
| active | T | 120 | 48 | **40%** |
| active | C | 40 | 12 | **30%** |
| new | T | 40 | 4 | **10%** |
| new | C | 120 | 12 | **10%** |
| **Tổng** | **T** | **160** | **52** | **32,5%** |
| **Tổng** | **C** | **160** | **24** | **15,0%** |

**Đây không phải bảng A/B của mục 10**; đừng cộng hai bộ dữ liệu hoặc coi chúng là hai lần đo của cùng dân số.

### 13.1. So thô tạo ra chênh lệch lớn

\[
\widehat p_T^{\mathrm{raw}}=\frac{52}{160}=32{,}5\%,\qquad
\widehat p_C^{\mathrm{raw}}=\frac{24}{160}=15\%.
\]

\[
\widehat\Delta_{\mathrm{raw}}=32{,}5\%-15\%
=\textbf{+17{,}5 điểm phần trăm}.
\]

Nhưng T có **120/160 = 75% người active**, còn C chỉ có **40/160 = 25% người active**. Vì nhóm active có tỷ lệ chuyển đổi nền cao hơn, chênh lệch thô trộn **khác biệt thành phần người dùng** với khác biệt có điều kiện.

### 13.2. Chuẩn hóa theo cùng cơ cấu baseline

Trong tổng thể 320 người của tình huống quan sát:

- **160 active**, trọng số mục tiêu `w_{\mathrm{active}}=0{,}5`.
- **160 new**, trọng số mục tiêu `w_{\mathrm{new}}=0{,}5`.

Nếu áp tỷ lệ quan sát trong từng tầng vào **cùng cơ cấu 50:50**:

\[
\begin{aligned}
\widehat p_T^{\mathrm{std}}
&=0{,}5\times0{,}40+0{,}5\times0{,}10
=0{,}25,\\
\widehat p_C^{\mathrm{std}}
&=0{,}5\times0{,}30+0{,}5\times0{,}10
=0{,}20,\\
\widehat\Delta_{\mathrm{std}}
&=0{,}25-0{,}20
=\textbf{+5 điểm phần trăm}.
\end{aligned}
\]

**Phân biệt:** `+17{,}5` điểm phần trăm là chênh lệch **thô** trên hai nhóm có cơ cấu khác nhau; `+5` điểm phần trăm là chênh lệch **chuẩn hóa theo prior_activity** trên cơ cấu mục tiêu 50:50.

### 13.3. +5 điểm phần trăm đã là tác động nhân quả chưa?

**Chưa chắc.** Chuẩn hóa xử lý chênh lệch của **một biến baseline quan sát được**. Nhóm tự chọn có thể khác nhau về nhu cầu thuê, ngân sách, thiết bị, thị trường hoặc sự sẵn sàng liên hệ **chưa đo đủ**. Để diễn giải chuẩn hóa là nhân quả cần các giả định nhận dạng phù hợp, đặc biệt **không có confounder chưa đo có liên quan sau khi điều kiện hóa**.

**Không viết “đã kiểm soát một biến nên causal”.** Cần nêu phương pháp, dân số đích, các biến baseline, overlap, cách đo và rủi ro confounding còn lại.

## 14. Điều kiện nhận dạng: khi nào đối chứng hỗ trợ suy luận nhân quả?

Trong bài toán quan sát với outcome tiềm năng `Y(1)` và `Y(0)`:

### 14.1. Consistency — can thiệp và outcome có nghĩa nhất quán

Nếu người `i` thực sự nhận phiên bản `a` được định nghĩa thì outcome quan sát phải trùng với `Y_i(a)` theo định nghĩa của can thiệp ấy. Điều này đòi hỏi các **phiên bản của treatment** đủ rõ; “giao diện mới” có nhiều biến thể không ghi nhận có thể vi phạm tính nhất quán của cách diễn giải đơn giản.

### 14.2. Exchangeability — các nhóm so sánh về kết quả phản thực

Trong thí nghiệm ngẫu nhiên đúng, `A` độc lập với potential outcomes **do cơ chế assignment** (theo phân phối thiết kế, không nhất thiết cân bằng tuyệt đối ở một lần).

Trong quan sát, cần một giả định mạnh hơn, thường viết:

\[
\{Y(0),Y(1)\}\perp A\mid X,
\]

với `X` là tập **confounders trước can thiệp** đã đo đủ. Điều này nói **sau khi điều kiện hóa trên `X`**, lựa chọn T/C không còn liên quan đến potential outcomes. Giả định này **không thể được kiểm chứng hoàn toàn chỉ bằng dữ liệu quan sát**.

### 14.3. Positivity/overlap — mỗi điều kiện có cơ hội nhận cả T/C

\[
0<P(A=1\mid X=x)<1
\]

với các mức `x` có liên quan trong quần thể cần suy rộng. Nếu một thị trường **chỉ** nhận giao diện mới, không có người đối chứng cùng điều kiện để ước lượng chênh lệch từ dữ liệu ấy mà không cần ngoại suy mạnh.

Trong ví dụ quan sát mục 13, mỗi tầng `active/new` đều có **ít nhất một người ở cả T và C**, nên overlap theo **biến `prior_activity`** là có. Nhưng điều đó **không chứng minh overlap** theo mọi biến khác hoặc bảo đảm không còn nhiễu.

### 14.4. Interference và SUTVA

Nếu kết quả người A phụ thuộc giao diện được gán cho người B, ví dụ họ cùng trao đổi với một người đăng tin có thời gian phản hồi hữu hạn, giả định **không ảnh hưởng chéo giữa các đơn vị** có thể không đúng. SUTVA là cách nhắc tới các điều kiện như **phiên bản can thiệp được xác định rõ** và **không có can thiệp chéo** trong khung đơn giản.

Nếu kỳ vọng có spillover, cần **định nghĩa lại đơn vị/treatment**, cân nhắc randomization theo cụm hoặc ước lượng tác động trực tiếp và gián tiếp có thiết kế phù hợp. Không coi spillover là một lỗi nhỏ có thể bỏ qua bằng cách tăng số hàng sự kiện.

### 14.5. Điều kiện đo lường và follow-up

Ngay cả khi bốn điều kiện trên hợp lý, outcome **mất log có hệ thống**, thời gian theo dõi không đồng đều, hoặc tiêu chí loại phụ thuộc group/outcome vẫn có thể làm sai ước lượng. Đo lường không phải việc hậu cần tách rời nhận dạng.

## 15. Matching, weighting và hồi quy không tự tạo đối chứng hợp lệ

Trong nghiên cứu quan sát, các công cụ có thể giúp **cân bằng phân bố biến baseline đã đo**:

- **Stratification/standardization:** tính kết quả trong mỗi tầng baseline và tổng hợp theo một phân bố mục tiêu như mục 13.
- **Matching:** ghép người T/C có đặc điểm **trước can thiệp** tương đồng, nếu có đủ overlap.
- **Inverse probability weighting (IPW):** trọng số theo xác suất được xử lý ước lượng từ biến baseline, với điều kiện về mô hình và positivity.
- **Outcome regression/g-computation:** mô hình hóa outcome theo T và covariates, rồi dự đoán hai chế độ trên cùng quần thể mục tiêu.
- **Doubly robust methods:** kết hợp mô hình treatment và outcome với các tính chất nhất định khi điều kiện nhận dạng và đặc tả phù hợp.

**Điểm chung:** tất cả đều phụ thuộc **estimand đúng**, thời điểm đo covariate, chất lượng dữ liệu, overlap và giả định về nhiễu chưa đo. Một mô hình có AUC/R² cao **không chứng minh** ước lượng tác động nhân quả đúng.

**Điểm quan trọng:** không dùng biến hậu can thiệp như `clicked_cta` hoặc `sessions_after_t0` làm một biến matching thông thường chỉ để “hai nhóm trông cân bằng”.

## 16. Selection bias: loại người sau assignment có thể đổi luôn câu hỏi

Giả sử ở nhóm T có 40 người **không bao giờ nhấp nút mới**, còn C có 60 người **không nhấp nút cũ**. Người phân tích quyết định **chỉ giữ những người đã nhấp** rồi đo tỷ lệ gửi liên hệ.

Vấn đề:

1. **Nhấp là hành vi sau assignment**, có thể do giao diện ảnh hưởng.
2. Người có nhu cầu thuê cao thường dễ nhấp và cũng dễ gửi liên hệ.
3. Nhóm “đã nhấp” T/C không còn là hai nhóm ngẫu nhiên đầy đủ ban đầu.
4. Estimand trở thành một đại lượng **có điều kiện trên nhấp**; không tự là ITT.

Một **per-protocol** hoặc **as-treated analysis** có thể có câu hỏi hữu ích khác, nhưng cần thêm phương pháp và giả định để diễn giải nhân quả. Không nên gọi việc lọc theo hành vi là “làm sạch dữ liệu” nếu nó xóa một phần tác động muốn đo.

### 16.1. Những loại loại trừ có bản chất khác nhau

| Quy tắc | Thời điểm xác định | Tác động đến phân tích |
| --- | --- | --- |
| Loại tài khoản QA đã định danh trước `t0` | **Trước can thiệp** | Có thể định nghĩa quần thể đủ điều kiện, nếu chốt trước |
| Sửa `user_id` trùng do ETL | Lỗi kỹ thuật, phải xác minh khóa thật | Khôi phục grain; không phải chọn theo kết quả |
| Loại người không nhấp sau gán | **Sau can thiệp** | Có nguy cơ selection bias, đổi estimand |
| Loại người chỉ theo dõi được 2/7 ngày | Vấn đề **follow-up chưa hoàn tất** | Cần chờ hoặc kế hoạch xử lý censoring/missing |
| Loại người có outcome thấp | **Dựa trên kết quả** | Có nguy cơ thiên lệch nghiêm trọng/p-hacking |

Không xếp mọi loại loại trừ vào một nhãn “outlier cleaning”.

## 17. Thiếu outcome và can thiệp không tuân thủ

Trong thử nghiệm thực, `assigned_group`, `actual_exposure` và `converted_7d` có thể không đầy đủ. Cần phân biệt:

| Trạng thái | Ý nghĩa | Xử lý nguyên tắc |
| --- | --- | --- |
| `Y=0` | Đã đủ 7 ngày và có log tin cậy xác nhận không có liên hệ | Một outcome hợp lệ |
| `Y=1` | Có ≥1 yêu cầu hợp lệ trong cửa sổ | Một outcome hợp lệ |
| `PENDING` | Người chưa kết thúc 7 ngày | Chưa gán 0, cần đợi mốc chốt phù hợp |
| `UNKNOWN` | Thiếu log, lỗi ghép ID, dữ liệu chưa đối soát | Không tự điền 0; điều tra và phân tích độ nhạy |
| `assigned=T, exposed=0` | Được gán T nhưng chưa thấy/không dùng T | Giữ trong nhóm **T** cho ITT, ghi tuân thủ riêng |
| `assigned=C, exposed=T` | Có crossover/contamination | Giữ assignment cho ITT, điều tra tác động chéo |

Nếu missing khác nhau giữa nhóm, việc chỉ tính trung bình trên outcome có mặt có thể mất tính đại diện. Hướng xử lý phụ thuộc mục tiêu và giả định: hoàn thiện log, giữ denominator assignment, phân tích giới hạn outcome nhị phân, mô hình missingness thích hợp hoặc báo không thể kết luận.

**Tăng cỡ mẫu không tự chữa missing không ngẫu nhiên.** Một báo cáo hiệu ứng chỉ đáng tin khi có chất lượng đo và giả định rõ ràng.

## 18. Python/pandas: tái tạo dữ liệu A/B đúng grain người

Mã dưới đây là ví dụ **tự chứa** về xử lý và phân tích một bảng kết quả A/B giả định. Các outcome được **sắp đặt từ số đếm để người học đối soát**, không phải do bộ sinh ngẫu nhiên tạo bằng chứng thực tế. Chỉ có **một dòng mỗi người**, vì treatment được gán theo `user_id`.

~~~python
import numpy as np
import pandas as pd
from scipy.stats import norm

# 1) Mỗi ô của bảng A/B: baseline, assignment, N, conversions.
cells = [
    ("new", "C", 100, 10),
    ("new", "T", 100, 18),
    ("active", "C", 100, 30),
    ("active", "T", 100, 38),
]

records = []
for activity, group, n, converted_count in cells:
    for i in range(1, n + 1):
        records.append({
            "user_id": f"{activity}_{group}_{i:03d}",
            "prior_activity": activity,  # Đã biết TRƯỚC t0.
            "assignment": group,
            "converted_7d": int(i <= converted_count),
            "outcome_complete": True,
        })

users = pd.DataFrame(records)

# 2) Kiểm tra grain, nhãn, số lượng, completeness.
assert len(users) == 400
assert users["user_id"].is_unique
assert users["user_id"].notna().all()
assert set(users["assignment"]) == {"C", "T"}
assert set(users["prior_activity"]) == {"new", "active"}
assert users["converted_7d"].isin([0, 1]).all()
assert users["outcome_complete"].all()

balance = users.groupby(
    ["prior_activity", "assignment"]
).size()
assert balance.to_dict() == {
    ("active", "C"): 100, ("active", "T"): 100,
    ("new", "C"): 100, ("new", "T"): 100,
}

# 3) ITT theo nhóm ĐƯỢC GÁN, không lọc theo click/exposure.
summary = users.groupby("assignment").agg(
    assigned_users=("user_id", "size"),
    converted_users=("converted_7d", "sum")
)
summary["conversion_rate"] = (
    summary["converted_users"] / summary["assigned_users"]
)
assert summary.loc["C", "assigned_users"] == 200
assert summary.loc["T", "assigned_users"] == 200
assert summary.loc["C", "converted_users"] == 40
assert summary.loc["T", "converted_users"] == 56

pc = float(summary.loc["C", "conversion_rate"])
pt = float(summary.loc["T", "conversion_rate"])
itt_rd = pt - pc
assert np.isclose(pc, 0.20)
assert np.isclose(pt, 0.28)
assert np.isclose(itt_rd, 0.08)

# 4) Khoảng Wald minh họa và p-value z hai phía.
# Công thức giản lược hai nhóm độc lập; kiểm định chính thức
# phải phản ánh thiết kế phân tầng/cụm và analysis plan thực tế.
nc, nt = 200, 200
se_unpooled = np.sqrt(
    pc * (1 - pc) / nc + pt * (1 - pt) / nt
)
critical = norm.ppf(0.975)
ci = (
    itt_rd - critical * se_unpooled,
    itt_rd + critical * se_unpooled,
)
pooled = (40 + 56) / (nc + nt)
se_null = np.sqrt(pooled * (1 - pooled) * (1/nc + 1/nt))
z = itt_rd / se_null
pvalue = float(2 * norm.sf(abs(z)))
assert ci[0] < 0 < ci[1]
assert 0.055 < pvalue < 0.065

print("A/B summary by assignment:")
print(summary.to_string())
print("Observed ITT risk difference (pp):", itt_rd * 100)
print("Approx 95% CI (pp):", (ci[0] * 100, ci[1] * 100))
print("Approx two-sided p-value:", pvalue)

# 5) Các tầng baseline là dữ liệu trước can thiệp.
by_activity = users.groupby(
    ["prior_activity", "assignment"]
)["converted_7d"].mean().unstack("assignment")
by_activity["difference_T_minus_C"] = (
    by_activity["T"] - by_activity["C"]
)
assert np.allclose(
    by_activity["difference_T_minus_C"].to_numpy(), 0.08
)
print("\nEffect estimates by PRE-treatment activity:")
print(by_activity.to_string())
~~~

### 18.1. Vì sao không gọi kết quả +8 điểm phần trăm là “đã chứng minh tác động”?

Đoạn mã tạo bảng theo đúng số lượng, sau đó **ước lượng** chênh lệch. Nó không mô phỏng các hai kết quả tiềm năng cũng không tự xác minh randomization thực. Trong một thử nghiệm thật, tính nhân quả phụ thuộc **cơ chế assignment, định nghĩa can thiệp, đầy đủ outcome và hạn chế can thiệp chéo**.

Kết quả quan sát `+8` điểm phần trăm cũng có **bất định**; khoảng minh họa vẫn bao gồm 0. Kết quả không đủ để nói chắc giao diện mới tốt hơn trên mọi người dùng hoặc mọi giai đoạn.

### 18.2. Khi có event-level data

Để làm bảng `users` ngoài đời, cần:

1. Bảng assignment một hàng mỗi `user_id`, có `assignment_time`.
2. Bảng event nhiều dòng mỗi người, có `event_time`, `event_type`, `validity_status`.
3. Quy tắc chỉ lấy event hợp lệ trong cửa sổ **tính từ assignment**.
4. Tổng hợp `MAX(valid_contact_flag)` về **mỗi người** rồi **left join** vào assignment, không bỏ người không event.
5. Chỉ đặt 0 khi trạng thái follow-up hoàn tất và nguồn log đủ tin cậy; trường hợp còn lại là missing/pending.

## 19. Python: chuẩn hóa nghiên cứu quan sát và xem confounding

Đoạn Python **độc lập** sau tạo **bộ dữ liệu quan sát 320 người** của mục 13. T ở đây là **nhóm tự chọn giao diện**, **không** phải assignment ngẫu nhiên của mục 10.

~~~python
import numpy as np
import pandas as pd

obs_cells = [
    # Baseline, nhóm tự chọn, số người, số chuyển đổi.
    ("active", "T", 120, 48),
    ("active", "C",  40, 12),
    ("new",    "T",  40,  4),
    ("new",    "C", 120, 12),
]

rows = []
for activity, choice, n, successes in obs_cells:
    for i in range(1, n + 1):
        rows.append({
            "user_id": f"{activity}_{choice}_{i:03d}",
            "prior_activity": activity,
            "self_selected_group": choice,
            "converted_7d": int(i <= successes),
        })
observational = pd.DataFrame(rows)

assert len(observational) == 320
assert observational["user_id"].is_unique

naive = observational.groupby(
    "self_selected_group"
)["converted_7d"].mean()
naive_diff = naive.loc["T"] - naive.loc["C"]
assert np.isclose(naive.loc["C"], 0.15)
assert np.isclose(naive.loc["T"], 0.325)
assert np.isclose(naive_diff, 0.175)

# Standardization: áp cả hai nhóm vào CÙNG cơ cấu prior_activity.
stratum_rates = observational.groupby(
    ["prior_activity", "self_selected_group"]
)["converted_7d"].mean().unstack("self_selected_group")

target_weights = (
    observational["prior_activity"]
    .value_counts(normalize=True)
    .reindex(stratum_rates.index)
)
assert np.isclose(target_weights.sum(), 1.0)
assert np.allclose(target_weights.to_numpy(), 0.5)
assert stratum_rates.notna().all().all()  # Overlap theo biến này.

std_control = float(
    (stratum_rates["C"] * target_weights).sum()
)
std_treatment = float(
    (stratum_rates["T"] * target_weights).sum()
)
std_diff = std_treatment - std_control

assert np.isclose(std_control, 0.20)
assert np.isclose(std_treatment, 0.25)
assert np.isclose(std_diff, 0.05)

print("Raw association (pp):", 100 * naive_diff)   # +17.5
print("Standardized contrast (pp):", 100 * std_diff)  # +5.0
print("Rates within baseline strata:")
print(stratum_rates.to_string())
print("Target population weights:", target_weights.to_dict())

# Không dùng std_diff để khẳng định tác động nhân quả nếu
# conditional exchangeability, positivity và consistency
# chưa được biện hộ với các confounder thực tế.
~~~

**Ý nghĩa:** sau khi đưa hai nhóm tự chọn về cùng cơ cấu `prior_activity`, chênh lệch chuyển từ **+17,5 xuống +5 điểm phần trăm**. Đây là minh họa **confounding do biến nền đã đo**, không chứng minh còn lại đúng 5 điểm phần trăm tác động nhân quả. Các biến nền chưa đo có thể tiếp tục gây nhiễu.

## 20. R: kết quả A/B và chuẩn hóa quan sát bằng `aggregate()`

Ví dụ **base R** dưới đây tự chứa hai bảng **độc lập**. Nó tính đúng các tỷ lệ ở mục 10 và 13 mà không cần cài thêm gói.

~~~r
# 1) Dữ liệu A/B giả định theo 4 ô, phân theo baseline.
ab <- data.frame(
  prior_activity = c("new", "new", "active", "active"),
  assignment = c("C", "T", "C", "T"),
  n = c(100L, 100L, 100L, 100L),
  converted = c(10L, 18L, 30L, 38L)
)
stopifnot(sum(ab$n) == 400L, sum(ab$converted) == 96L)

by_assignment <- aggregate(
  cbind(n, converted) ~ assignment, data = ab, FUN = sum
)
by_assignment$rate <- (
  by_assignment$converted / by_assignment$n
)
print(by_assignment)

pc <- by_assignment$rate[by_assignment$assignment == "C"]
pt <- by_assignment$rate[by_assignment$assignment == "T"]
rd <- unname(pt - pc)
stopifnot(isTRUE(all.equal(rd, 0.08)))
cat("A/B risk difference (pp):", 100 * rd, "\n")

# Kiểm định hai tỷ lệ gần đúng với correct=FALSE.
# Chỉ minh họa độc lập; phân tích thực cần xét thiết kế block.
test <- prop.test(
  x = c(40, 56), n = c(200, 200),
  alternative = "two.sided", correct = FALSE
)
stopifnot(test$p.value > 0.055, test$p.value < 0.065)
cat("Approx two-sided p-value:", test$p.value, "\n")

# 2) BỘ DỮ LIỆU KHÁC: người dùng tự chọn, không ngẫu nhiên hóa.
obs <- data.frame(
  prior_activity = c("active", "active", "new", "new"),
  choice = c("T", "C", "T", "C"),
  n = c(120L, 40L, 40L, 120L),
  converted = c(48L, 12L, 4L, 12L)
)
obs$rate <- obs$converted / obs$n

raw_group <- aggregate(
  cbind(n, converted) ~ choice, data = obs, FUN = sum
)
raw_group$rate <- raw_group$converted / raw_group$n
raw_c <- raw_group$rate[raw_group$choice == "C"]
raw_t <- raw_group$rate[raw_group$choice == "T"]
raw_diff <- unname(raw_t - raw_c)
stopifnot(isTRUE(all.equal(raw_diff, 0.175)))

# Chuẩn hóa theo cơ cấu 160 active / 160 new của toàn bộ 320 người.
target_weights <- c(active = 0.5, new = 0.5)
std_rate <- function(choice_name) {
  sub <- obs[obs$choice == choice_name, , drop = FALSE]
  sum(
    target_weights[sub$prior_activity] * sub$rate
  )
}
std_c <- std_rate("C")
std_t <- std_rate("T")
std_diff <- std_t - std_c
stopifnot(
  isTRUE(all.equal(std_c, 0.20)),
  isTRUE(all.equal(std_t, 0.25)),
  isTRUE(all.equal(std_diff, 0.05))
)

cat("Observational raw contrast (pp):",
    100 * raw_diff, "\n")
cat("Observational standardized contrast (pp):",
    100 * std_diff, "\n")
~~~

**Chú ý:** `prop.test()` dùng một kiểm định score/Pearson gần đúng và báo khoảng theo quy ước riêng; nếu đọc hiệu số từ bảng C rồi T, phải ghi đúng **T−C**. Nó không tự kiểm tra assignment hợp lệ, outcome đã đủ 7 ngày hay biến đo có bị log thiếu. Mã R chỉ xác minh phép tính của **bài học giả định**.

## 21. SQL: xây bảng outcome một dòng mỗi người từ assignment

Trong kho dữ liệu thực, bảng assignment thường tách khỏi bảng event. Đoạn SQL **PostgreSQL minh họa** dưới đây là **mẫu truy vấn dành cho các bảng giả định**:

- `experiment_assignments(user_id, assigned_group, assignment_time, eligible_at_assignment, prior_activity)`.
- `contact_events(user_id, event_time, event_type, is_valid)`.
- `outcome_completeness(user_id, outcome_logging_complete, data_as_of)`.

Các bảng này **không tồn tại trong bài học**; cần ánh xạ vào schema và chính sách tracking thực tế trước khi chạy.

~~~sql
-- PostgreSQL: một người được phân nhóm một lần, cửa sổ 7 ngày.
-- Kiểm tra uniqueness và completeness trước khi dùng SELECT này.
WITH eligible AS (
  SELECT
    a.user_id,
    a.assigned_group,
    a.assignment_time,
    a.prior_activity
  FROM experiment_assignments AS a
  WHERE a.eligible_at_assignment = TRUE
    AND a.assigned_group IN ('C', 'T')
),
event_flag AS (
  SELECT
    e.user_id,
    MAX(
      CASE WHEN c.event_type = 'valid_contact_submitted'
             AND c.is_valid = TRUE
             AND c.event_time >= e.assignment_time
             AND c.event_time < e.assignment_time + INTERVAL '7 days'
           THEN 1 ELSE 0 END
    ) AS event_converted
  FROM eligible AS e
  LEFT JOIN contact_events AS c
    ON e.user_id = c.user_id
  GROUP BY e.user_id
),
user_outcomes AS (
  SELECT
    e.user_id,
    e.assigned_group,
    e.prior_activity,
    CASE
      WHEN e.assignment_time + INTERVAL '7 days' > NOW()
        THEN 'PENDING'
      WHEN oc.outcome_logging_complete IS NOT TRUE
        THEN 'UNKNOWN'
      WHEN oc.data_as_of IS NULL
        OR oc.data_as_of < e.assignment_time + INTERVAL '7 days'
        THEN 'UNKNOWN'
      ELSE 'COMPLETE'
    END AS outcome_status,
    CASE
      WHEN e.assignment_time + INTERVAL '7 days' <= NOW()
       AND oc.outcome_logging_complete = TRUE
       AND oc.data_as_of >= e.assignment_time + INTERVAL '7 days'
        THEN f.event_converted
      ELSE NULL
    END AS converted_7d
  FROM eligible AS e
  LEFT JOIN event_flag AS f
    ON e.user_id = f.user_id
  LEFT JOIN outcome_completeness AS oc
    ON e.user_id = oc.user_id
)
SELECT
  assigned_group,
  outcome_status,
  COUNT(*) AS n_assigned_users,
  COUNT(converted_7d) AS n_known_outcomes,
  SUM(converted_7d) AS n_known_converted
FROM user_outcomes
GROUP BY assigned_group, outcome_status
ORDER BY assigned_group, outcome_status;
~~~

### 21.1. Các tiền đề bắt buộc trước khi dùng SQL trên dữ liệu thật

- **`experiment_assignments` đúng một dòng mỗi `user_id`**; nếu có nhiều phiên assignment, phải giải quyết phiên bản/crossover trước.
- **`outcome_completeness` đúng một dòng mỗi user**, hoặc bước JOIN sẽ nhân bản dòng; tùy hệ thống cần theo dõi completeness **theo khoảng thời gian và nhóm nguồn**, không chỉ một cờ đơn giản.
- **`data_as_of` đủ muộn** so với `t0+7 ngày` và độ trễ ingestion; `NOW()` chỉ kiểm tra cửa sổ thời gian, **không bảo đảm log hoàn chỉnh**.
- **`event_flag=0` chỉ là “không thấy event trong dữ liệu có mặt”**; chỉ công bố `converted_7d=0` khi completeness đáng tin.
- Query dùng `MAX` trên event nhưng vẫn **một dòng mỗi người**; không nhân bản các lần gửi thành nhiều người.
- Các sự kiện liên hệ có thể được cập nhật, hủy, phát hiện spam; định nghĩa “hợp lệ” phải gắn với **quy tắc nghiệp vụ** và mốc chốt thống nhất.
- Nên dùng **mốc `as_of` cố định** làm tham số phân tích thay vì `NOW()` khi cần tái lập báo cáo lịch sử, và lưu snapshot nguồn.

**Không coi truy vấn là một triển khai production hoàn chỉnh.** Nó minh họa các lớp cần có và lý do phải giữ trạng thái `PENDING/UNKNOWN`. Sau khi đã xác minh đầy đủ và xử lý mọi ngoại lệ, bảng outcome mới nên được dùng để ước lượng ITT.

## 22. Quy trình thiết kế trước khi tính toán

| Bước | Câu hỏi | Sản phẩm bàn giao |
| --- | --- | --- |
| **1. Chốt quyết định kinh doanh** | Thay đổi gì, ngưỡng lợi ích/chi phí nào? | Decision statement |
| **2. Viết treatment/control** | T và C khác chính xác điều gì? | Treatment specification và version |
| **3. Chọn unit** | Ai được phân T/C, ai được đo? | Unit/identity contract |
| **4. Chốt eligibility** | Ai đủ điều kiện **trước khi can thiệp**? | Population và luật loại trừ |
| **5. Định nghĩa t0/outcome** | Gốc thời gian, window, event hợp lệ, missing? | Metric contract |
| **6. Chọn estimand** | ATE hay ITT, tác động trên ai, thang gì? | Estimand statement |
| **7. Xây đối chứng** | Ngẫu nhiên hóa được không? Nếu không, confounders nào? | Assignment/identification plan |
| **8. Dự kiến phụ thuộc** | Cluster, spillover, hai tài khoản, nhiều phiên? | Analysis unit và phương pháp SE |
| **9. Chốt phân tích** | Hiệu số, CI, kiểm định, power, guardrails, subgroup? | Pre-analysis plan |
| **10. Kiểm tra dữ liệu** | Missing, SRM, duplication, contamination, backfill? | Data QA report |
| **11. Ước lượng & đánh giá độ nhạy** | Hiệu ứng có đổi khi giả định hợp lý thay đổi? | Effect table + sensitivity |
| **12. Báo cáo quyết định** | Bằng chứng cho điều gì, chưa biết điều gì? | Khuyến nghị có điều kiện |

Làm đúng thứ tự giúp hạn chế **cherry-picking**: thay cửa sổ outcome, chỉ chọn nhóm có p nhỏ, hoặc loại một số người sau khi nhìn kết quả chỉ để có kết luận mong muốn.

## 23. Những thiết kế thay thế khi không thể A/B trực tiếp

Không phải mọi can thiệp đều có thể phân ngẫu nhiên vì chi phí, đạo đức, ràng buộc hệ thống hoặc yêu cầu triển khai chính sách. Khi đó phải lựa chọn **chiến lược đối chứng** phù hợp với dữ liệu:

| Thiết kế | Nhóm so sánh thường dùng | Giả định trọng yếu/điểm cần lưu ý |
| --- | --- | --- |
| **Randomized controlled experiment** | Người/cụm được gán C/T ngẫu nhiên | Assignment hợp lệ, đo outcome đầy đủ, spillover được kiểm soát |
| **Matched/weighted observational study** | Người tự chọn T/C nhưng tương đồng biến baseline đã đo | Không có confounder chưa đo sau điều kiện hóa; positivity, mô hình phù hợp |
| **Difference-in-differences** | Nhóm áp chính sách vs nhóm không áp qua trước/sau | **Parallel trends** của kết quả phản thực, không có cú sốc lệch nhóm không xử lý |
| **Regression discontinuity** | Đơn vị sát hai phía một **ngưỡng phân bổ** | Không thao túng ngưỡng và các điều kiện liên tục gần ngưỡng |
| **Instrumental variables** | Dùng biến ảnh hưởng khả năng nhận can thiệp | Giả định về instrument, exclusion/monotonicity tùy estimand; thường là hiệu ứng cục bộ |
| **Interrupted time series** | Xu hướng trước can thiệp làm tham chiếu sau can thiệp | Xu hướng nền, tính mùa vụ, cú sốc đồng thời và độ dài chuỗi |

**Không chọn thiết kế chỉ vì có thể chạy lệnh trong phần mềm.** Trước tiên xem liệu có **đối chứng cho kết quả phản thực** và liệu các giả định nhận dạng có đủ đáng tin cho quyết định đang xét.

### 23.1. Đối chứng trước/sau không tương đương đối chứng đồng thời

Nếu tỷ lệ gửi liên hệ tăng từ 20% tháng trước lên 28% tháng sau khi đổi giao diện, chênh +8 điểm phần trăm có thể do **mùa cao điểm, marketing, giá thuê, nguồn traffic, thay đổi hệ thống log** hoặc xu hướng đã diễn ra trước đó. Chỉ so trước/sau **không tự tách** tác động giao diện. Một nhóm đối chứng đồng thời đáng tin hoặc thiết kế quasi-experimental phù hợp có thể giúp kiểm tra các xu hướng chung, nhưng vẫn cần giả định riêng.

## 24. Mẫu báo cáo nhân quả có giới hạn

Một báo cáo tốt phải ghi **đại lượng ước lượng** và **điều kiện để gọi đó là nhân quả**.

| Trường | Ví dụ cho tình huống A/B giả định |
| --- | --- |
| Câu hỏi | Việc được gán giao diện mới có thay đổi chuyển đổi 7 ngày so với giao diện cũ? |
| Treatment | `contact_cta_v2` được gán tại `t0` |
| Control | `contact_cta_v1` được gán tại `t0` |
| Unit | Một `user_id` đủ điều kiện, theo dõi đủ 7 ngày |
| Dân số | 400 người đủ điều kiện ở thời điểm thử nghiệm |
| Outcome | Có ≥1 liên hệ hợp lệ trong `[t0,t0+7 ngày)` |
| Estimand | **ITT của assignment**, hiệu số xác suất T−C |
| Thiết kế | Giả định ngẫu nhiên phân trong baseline `new/active` |
| Chuyển đổi | C: **40/200=20%**; T: **56/200=28%** |
| Chênh lệch | **+8 điểm phần trăm** |
| Bất định | Wald gần đúng 95% **−0,33 đến +16,33 điểm phần trăm** |
| Kiểm định minh họa | Hai phía, p≈**0,061**; **không bác bỏ ở mức 5%** |
| Giới hạn | Mẫu đồ chơi, giả định log đủ, không có interference, không suy rộng ngoài tập đủ điều kiện |

**Mẫu diễn giải dành cho người ra quyết định:**

> “Với một thử nghiệm A/B **giả định** có **400 người dùng đủ điều kiện**, được phân phiên bản giao diện tại thời điểm bắt đầu theo dõi, tỷ lệ có ít nhất một yêu cầu liên hệ hợp lệ trong bảy ngày là **20% ở Control** và **28% ở Treatment**. Ước lượng ITT của việc được gán giao diện mới là **+8 điểm phần trăm**. Khoảng tin cậy Wald gần đúng 95% từ **−0,33 đến +16,33 điểm phần trăm**, nên dữ liệu còn bất định và chưa bác bỏ giả thuyết hiệu ứng bằng 0 ở mức 5% theo kiểm định minh họa. Diễn giải nhân quả chỉ có cơ sở nếu cơ chế phân nhóm, phiên bản can thiệp, đầy đủ outcome và các điều kiện thiết kế đã được xác minh; ví dụ này không phải bằng chứng triển khai thực tế.”

**Không dùng** ví dụ quan sát với +17,5 điểm phần trăm làm “bằng chứng mạnh hơn” chỉ vì trị số lớn hơn. Đó là **một nghiên cứu khác**, có khả năng confounding do tự chọn và ước lượng sau chuẩn hóa chỉ còn +5 điểm phần trăm dưới giả định đã nêu.

## 25. Các lỗi thường gặp khi thiết kế câu hỏi nhân quả

| Lỗi | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Gọi “đã nhấp” là treatment của A/B | Chọn theo hành vi hậu can thiệp | Dùng **assignment** cho ITT; đo nhấp là mediator/secondary |
| So người tự chọn T/C rồi gọi là causal | Confounding do mức quan tâm sẵn có | Ngẫu nhiên hóa hoặc nhận dạng quan sát với giả định rõ |
| Dùng mỗi phiên như một người | Sai grain, phụ thuộc và mẫu số bị nhân | Một dòng mỗi `user_id` khi phân theo người |
| Chọn `t0` khi có nhấp đầu tiên | Cần sống sót/đã nhấp mới vào phân tích, gây selection bias | Chọn `t0` tại eligibility/assignment trước hành vi |
| Coi PENDING/UNKNOWN là 0 | Sai outcome và tỷ lệ nhóm | Theo dõi đủ cửa sổ, có completeness và backfill |
| Đổi outcome từ gửi liên hệ sang click khi p không nhỏ | Chọn lọc kết quả, đổi estimand | Chốt primary và secondary trước |
| Đổi C từ giao diện cũ sang “người không thấy T” | Đổi câu hỏi và chọn mẫu hậu can thiệp | Cùng eligibility, assignment C rõ |
| Loại người không dùng tính năng | Mất ITT, selection/collider bias | Giữ nhóm đã gán và báo noncompliance riêng |
| Bỏ qua biến baseline trong nghiên cứu tự chọn | Chênh lệch thô bị confounding | Thiết kế adjustment + sensitivity, không gọi chắc causal |
| Dùng biến sau can thiệp như confounder | Chặn tác động hoặc mở đường giả | Chỉ điều chỉnh biến phù hợp với DAG và thời điểm |
| Cho rằng randomization đảm bảo mọi thứ | Có thể lỗi log, crossover, spillover | Kiểm tra thực tế assignment, tracking, attrition |
| Ngẫu nhiên theo tòa nhưng SE theo tin độc lập | Sai số chuẩn có thể quá nhỏ | Phương sai/suy luận theo đơn vị cụm |
| Không ghi ai thuộc tổng thể mục tiêu | Suy rộng vượt phạm vi | Chốt eligibility, thời gian và khả năng đại diện |
| Kết luận nhân quả từ p-value nhỏ | Significance không cứu sai thiết kế | Đặt nhận dạng trước kiểm định |
| Coi p>0,05 là “không có tác động” | Bỏ qua bất định và power | Báo hiệu ứng, CI và giới hạn |
| Coi kiểm soát một biến là loại hết confounding | Confounders chưa đo còn tồn tại | Lập DAG, thu biến baseline, kiểm tra giả định/sensitivity |

## 26. Bài tập vận dụng

Các bài tập dùng **hai tình huống độc lập**: A/B giả định 400 người ở mục 10 và nghiên cứu quan sát 320 người ở mục 13. **Không gộp số người hoặc chuyển đổi giữa hai tình huống.** Hãy thử giải trước khi mở đáp án.

### Bài 1 — Viết câu hỏi nhân quả

Viết lại câu hỏi “Người đã nhấp nút mới gửi nhiều liên hệ hơn?” thành câu hỏi về **việc được gán giao diện mới**. Nêu treatment, control, outcome và cửa sổ.

### Bài 2 — Chọn đúng unit

Một người được gán giao diện T, có 12 phiên, gửi 3 yêu cầu hợp lệ trong 7 ngày. Nếu outcome là “người có ≥1 yêu cầu hợp lệ”, họ đóng góp **bao nhiêu đơn vị**, **bao nhiêu chuyển đổi** và thuộc nhóm nào? Vì sao không dùng 12 làm cỡ mẫu?

### Bài 3 — Gốc thời gian

Một người được gán T lúc 9 giờ ngày thứ Hai, chỉ nhấp CTA vào thứ Tư. Nên lấy `t0` lúc nào trong hợp đồng này? Điều gì có thể sai nếu T lấy thứ Tư còn C lấy thứ Hai?

### Bài 4 — Potential outcomes

Trong bảng bốn người ở mục 8, tính ATE tưởng tượng từ bốn hiệu ứng cá nhân; tính chênh lệch tỷ lệ quan sát T−C. Vì sao hai con số có thể khác nhau dù assignment có thể được thực hiện ngẫu nhiên?

### Bài 5 — Tính ITT của A/B

Trong A/B, C có **40/200** người gửi liên hệ, T có **56/200**. Tính tỷ lệ nhóm, hiệu số **điểm phần trăm**, thay đổi tương đối và diễn giải sự bất định khi CI gần đúng 95% là **−0,33 đến +16,33 điểm phần trăm**.

### Bài 6 — Theo tầng baseline

Tầng new: C **10/100**, T **18/100**; active: C **30/100**, T **38/100**. Tính chênh lệch theo tầng và chênh gộp khi tầng được phân bổ cân bằng. Có thể suy từ hai tầng có cùng chênh lệch rằng mọi cá nhân có tác động bằng nhau không?

### Bài 7 — Quan sát tự chọn và confounding

Tự chọn giao diện: active T **48/120**, active C **12/40**; new T **4/40**, new C **12/120**. Tính tỷ lệ gộp T/C, chênh thô, và chênh **chuẩn hóa 50% active + 50% new**. Nêu vì sao +5 điểm phần trăm vẫn chưa tự là nhân quả.

### Bài 8 — Kiểm tra positivity

Một thị trường chỉ được bật giao diện mới, còn các thị trường khác chỉ dùng cũ. Nếu thị trường tác động mạnh đến outcome, có thể ước lượng hiệu ứng của giao diện trong **chính thị trường đó** bằng so người T/C quan sát cùng điều kiện không? Vì sao?

### Bài 9 — Lọc theo click

Một phân tích chỉ giữ `clicked_cta=1` rồi so T/C. Hãy nêu ít nhất **hai đường gây thiên lệch** và đề xuất phân tích phù hợp hơn nếu mục tiêu vẫn là ITT.

### Bài 10 — Missing và cửa sổ kết quả

Trong dữ liệu thật, 15 người mới tham gia chỉ theo dõi được 2/7 ngày, 10 người khác thiếu log. Có nên gắn cả 25 người `converted_7d=0` không? Cần những trạng thái và kiểm tra nào trước khi công bố?

### Bài 11 — Đối chứng và ngoại suy

Đội sản phẩm muốn triển khai giao diện cho cả người thuê và người đăng tin, nhưng thử nghiệm chỉ gồm **người tìm thuê đã đăng nhập**. Kết quả ITT trong mẫu có đủ để kết luận tác động trên **mọi người dùng** không? Cần kiểm tra gì về dân số và khả năng có spillover?

### Bài 12 — Viết một causal analysis contract

Viết 5–8 dòng hoặc một bảng ngắn cho đề xuất thử nghiệm giao diện gồm: **treatment, control, eligibility, t0, đơn vị ngẫu nhiên hóa, outcome và cửa sổ, estimand, primary analysis**, cộng một rủi ro nhận dạng/đo lường.

<details>
<summary>Đáp án và hướng tự đối chiếu</summary>

**Bài 1:** Ví dụ: “Trên những người đủ điều kiện tại lần truy cập tìm thuê đầu tiên, việc **được gán giao diện CTA mới** so với **giao diện CTA hiện tại** làm xác suất gửi **ít nhất một liên hệ hợp lệ trong bảy ngày tính từ assignment** thay đổi bao nhiêu?” Treatment = assignment T; control = assignment C; outcome nhị phân 7 ngày theo người.

**Bài 2:** **Một đơn vị là người**, **một chuyển đổi** vì có ≥1 yêu cầu, nhóm **T theo assignment**. 12 phiên và 3 liên hệ là sự kiện phát sinh của cùng người, không phải 12 hoặc 3 người độc lập.

**Bài 3:** `t0` là **thứ Hai lúc 9 giờ khi assignment diễn ra**, không phải thứ Tư. Chọn t0 từ nhấp chỉ ở T tạo mẫu người đã sống tới/đã thực hiện nhấp, làm lệch cửa sổ giữa nhóm và có nguy cơ immortal-time/selection bias.

**Bài 4:** ATE trong thế giới tưởng tượng `(1+0+0+1)/4=0,5` = **+50 điểm phần trăm**. Quan sát T `1/2=50\%` và C `1/2=50\%`, hiệu số **0 điểm phần trăm**. Một lần phân nhóm nhỏ có dao động ngẫu nhiên và chỉ quan sát một potential outcome mỗi người; không bảo đảm trùng ATE.

**Bài 5:** `p_C=20\%`, `p_T=28\%`, hiệu **+8 điểm phần trăm**, tăng tương đối `8/20=40\%`. CI minh họa chứa 0, nên chưa thể khẳng định chắc hiệu ứng dương theo tiêu chuẩn 95% của khoảng xấp xỉ; không coi 8 là tác động thật đã biết chính xác.

**Bài 6:** New: `18\%-10\%=+8` điểm phần trăm; active: `38\%-30\%=+8` điểm phần trăm. Vì mỗi nhóm có 100 new và 100 active, hiệu gộp cũng **+8 điểm phần trăm**. Tác động trung bình bằng nhau theo hai tầng **không chứng minh mọi cá nhân có cùng tác động**.

**Bài 7:** T tổng `52/160=32,5\%`, C `24/160=15\%`, chênh thô **+17,5 điểm phần trăm**. Chuẩn hóa: T `0,5×40\%+0,5×10\%=25\%`; C `0,5×30\%+0,5×10\%=20\%`; chênh **+5 điểm phần trăm**. Vẫn cần giả định **không còn confounding chưa đo**, consistency và overlap phù hợp trước khi diễn giải là causal.

**Bài 8:** Không có nhóm C **cùng thị trường** để làm đối chứng quan sát, nên thiếu overlap/positivity theo thị trường. Không thể ước lượng trực tiếp hiệu ứng trong thị trường đó bằng so sánh cùng điều kiện nếu không có dữ liệu/thiết kế bổ sung hoặc giả định ngoại suy mạnh.

**Bài 9:** Nhấp vừa chịu tác động của assignment vừa liên quan nhu cầu người dùng; lọc theo nhấp có thể gây **selection/collider bias** và bỏ qua phần tác động của giao diện thông qua việc thay đổi xác suất nhấp. Muốn ITT, giữ **tất cả người được gán**, theo nhóm assignment ban đầu, xử lý outcome missing tách biệt.

**Bài 10:** **Không.** 15 người là **PENDING** vì chưa đủ 7 ngày; 10 người là **UNKNOWN** vì log không đầy đủ. Cần kiểm tra mốc `t0`, cửa sổ, `event_time`, ingestion/backfill, completeness, tỷ lệ missing theo C/T và có kế hoạch xử lý/sensitivity; chỉ gắn 0 khi đã có bằng chứng đủ.

**Bài 11:** **Không tự động.** Đối tượng thử nghiệm chỉ là **người tìm thuê đã đăng nhập** và đủ điều kiện; người đăng tin hay người không đăng nhập có hành vi/cơ hội can thiệp khác. Phải xác định dân số triển khai, khả năng đại diện, sự khác nhau về trải nghiệm và spillover qua người đăng tin/tòa nhà.

**Bài 12:** Ví dụ: Treatment = `contact_cta_v2`; Control = `contact_cta_v1`; eligibility = người tìm thuê hợp lệ tại `t0`; t0 = thời điểm xác định đủ điều kiện và gán C/T; unit = `user_id`; outcome = có ≥1 `valid_contact_submitted` trong `[t0,t0+7 ngày)`; estimand = ITT chênh xác suất T−C trên người đủ điều kiện; primary analysis = một dòng/người, giữ nhóm assignment; rủi ro = người dùng nhiều thiết bị thấy lẫn phiên bản, hoặc log chưa đủ 7 ngày.

</details>

## 27. Checklist trước khi triển khai hoặc nghiệm thu suy luận nhân quả

- [ ] Tôi đã phân biệt rõ câu hỏi **mô tả, dự báo và nhân quả**.
- [ ] Treatment có **phiên bản, thời điểm, điều kiện nhận và cơ chế triển khai** rõ ràng.
- [ ] Control là **điều kiện so sánh thực tế có ý nghĩa**, không chỉ là nhóm tình cờ không hành động.
- [ ] **Eligibility** được xác định bằng thông tin trước can thiệp, không bằng outcome sau đó.
- [ ] `t0` nằm **trước khi can thiệp ảnh hưởng**, không phải thời điểm người dùng tự nhấp.
- [ ] Outcome có **grain, công thức, nguồn sự kiện, cửa sổ, mẫu số và trạng thái thiếu**.
- [ ] Đơn vị phân nhóm, đo outcome và phân tích thống kê đã được phân biệt rõ.
- [ ] Nếu gán theo người, bảng phân tích có **một dòng mỗi `user_id`**; không nhân bản bởi log sự kiện.
- [ ] Có một **estimand** rõ: ATE/ATT/ITT, dân số mục tiêu, thang hiệu ứng.
- [ ] Đã kiểm tra assignment, tỷ lệ phân nhóm, biến baseline và những rủi ro crossover.
- [ ] Không lọc/điều chỉnh vô cớ theo biến **hậu can thiệp** khi muốn ITT.
- [ ] Đã xét **confounding, exchangeability, positivity, consistency, interference** cho thiết kế đã chọn.
- [ ] Nếu quan sát tự chọn, mô hình adjustment/matching/weighting có **giả định đủ rõ**, không gọi chắc causal.
- [ ] Nếu phân theo cụm, dùng phương pháp bất định **đúng cấp cụm**, không coi mọi tin/phiên độc lập.
- [ ] Đã phân biệt **0 thật, PENDING, UNKNOWN**, xét dữ liệu đến muộn và missing không ngẫu nhiên.
- [ ] Đã xác định primary metric, guardrails, kế hoạch kiểm định/power và cách xử lý nhiều phép thử.
- [ ] Báo cáo có **n, tỷ lệ C/T, hiệu số điểm phần trăm, CI, p-value nếu phù hợp và phạm vi suy rộng**.
- [ ] Không khẳng định nhân quả chỉ vì một hệ số hồi quy có ý nghĩa thống kê.
- [ ] Không khẳng định “không có hiệu ứng” chỉ vì một thử nghiệm chưa bác bỏ `H_0`.
- [ ] Có **snapshot khung đủ điều kiện, assignment log, outcome logic, data_as_of, phiên bản code** để tái lập.
- [ ] Khuyến nghị kinh doanh phản ánh **độ bất định, mức lợi ích thực tế, rủi ro và giới hạn nhận dạng**.

## 28. Ghi nhớ

Muốn trả lời câu hỏi nhân quả, trước tiên phải định nghĩa đủ bốn thành phần: **can thiệp là gì**, **kết quả đo thế nào**, **đơn vị nào có thể nhận can thiệp**, và **nhóm đối chứng đại diện cho kịch bản không can thiệp ra sao**. Sau đó mới xác định **estimand**, cơ chế phân nhóm, biến baseline, phương pháp ước lượng và độ bất định.

Trong ví dụ A/B **giả định 400 người**, nhóm C có **40/200 = 20%** chuyển đổi và nhóm T có **56/200 = 28%**, tạo chênh lệch quan sát **+8 điểm phần trăm**. Ngẫu nhiên hóa đúng giúp phép so sánh có cơ sở nhân quả cho **tác động của assignment**, nhưng mẫu vẫn có sai số và cần đo outcome đủ bảy ngày. Trong nghiên cứu quan sát **độc lập 320 người**, người dùng **tự chọn** T/C tạo chênh lệch thô **+17,5 điểm phần trăm**; khi chuẩn hóa cùng cơ cấu baseline, chênh còn **+5 điểm phần trăm**, nhưng **vẫn chưa chắc là tác động nhân quả** vì có thể còn nhiễu chưa đo.

Khi thực hành **DATA_ANALYTICS**, hãy đặt **câu hỏi nhân quả và thiết kế đối chứng trước mã nguồn**, giữ **đơn vị–thời gian–mẫu số** nhất quán, kiểm tra các giả định nhận dạng và báo cáo trung thực **điều dữ liệu hỗ trợ cũng như điều chưa thể suy ra**.
