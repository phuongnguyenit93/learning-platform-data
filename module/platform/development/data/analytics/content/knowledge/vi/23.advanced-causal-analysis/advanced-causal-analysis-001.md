# Chọn nhóm so sánh và xác định tác động cần ước lượng khi không thể ngẫu nhiên hóa

Một nền tảng cho thuê thiết bị triển khai **quy trình nhắc khách xác nhận đơn** ở một số điểm nhận/trả thiết bị trước, trong khi những điểm còn lại chưa được triển khai. Sau một tháng, các điểm có quy trình mới ghi nhận **nhiều đơn được xác nhận hơn**. Nhóm vận hành hỏi: **“Quy trình nhắc mới đã làm số đơn xác nhận tăng bao nhiêu?”**

Không thể lấy trung bình điểm đã triển khai trừ trung bình điểm chưa triển khai rồi coi đó là **tác động nhân quả**. Những điểm được chọn có thể đã có lưu lượng cao, đội ngũ tốt hơn hoặc đang tăng trưởng nhanh hơn trước khi nhận chính sách. Cũng không thể lấy số đơn sau trừ số đơn trước trong riêng nhóm triển khai: mùa vụ, quảng cáo và nhu cầu chung có thể đã thay đổi.

Bài học **“Chọn nhóm so sánh và xác định tác động cần ước lượng khi không thể ngẫu nhiên hóa”** thuộc chương **Phân tích nhân quả nâng cao** của học phần **DATA_ANALYTICS**. Học phần hướng đến việc chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

Trọng tâm ở đây là **thiết kế nghiên cứu quan sát**: xác định chính xác *tác động của can thiệp nào, đối với ai, ở thời điểm nào, so với phương án không can thiệp nào*, sau đó xây dựng **nhóm đối chứng có khả năng đại diện cho kết quả phản thực tế**. Ta sử dụng một bộ số liệu giả định gồm 12 điểm nhận/trả, trình bày so sánh thô, **difference-in-differences có điều chỉnh theo nhóm nền (conditional DiD)**, trọng số cho **ATT**, kiểm tra cân bằng, kiểm tra tiền xu hướng và các giới hạn không thể kiểm chứng chỉ bằng dữ liệu.

**Thông điệp cốt lõi:** khi không thể ngẫu nhiên hóa, **chọn được nhóm chưa can thiệp không đồng nghĩa đã có nhóm đối chứng hợp lệ**. Kết luận nhân quả cần định nghĩa estimand, xác định cơ chế lựa chọn can thiệp và bảo vệ các giả định nhận dạng bằng bằng chứng về bối cảnh, thời gian và dữ liệu tiền can thiệp.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **tương quan**, **chênh lệch quan sát** và **tác động nhân quả**.
2. Đặt câu hỏi nhân quả bằng các thành phần: **đơn vị, can thiệp, phương án đối chứng, thời điểm bắt đầu, kết quả, thời hạn theo dõi, quần thể đích**.
3. Giải thích **kết quả tiềm năng** `Y(1)`, `Y(0)` và vì sao không thể quan sát cả hai trên cùng đơn vị trong cùng tình huống.
4. Phân biệt **ATE, ATT và ATC**; chọn **ATT** khi quyết định là đánh giá chính sách đối với **những điểm đã triển khai**.
5. Nhận diện **selection bias, confounder, mediator, collider, spillover, anticipation**, hồi quy về trung bình và thay đổi cơ cấu mẫu.
6. Xây tiêu chí chọn nhóm so sánh từ **các biến có trước can thiệp**, kiểm **độ chồng lấn (overlap/positivity)** và tránh nhóm không đủ tương đồng.
7. Tính chênh lệch sau can thiệp, DiD gộp và **DiD có điều chỉnh cơ cấu nhóm** bằng số liệu và pandas.
8. Hiểu điều kiện **xu hướng song song có điều kiện (conditional parallel trends)** cùng giới hạn của kiểm tra tiền xu hướng.
9. Phân biệt mục đích của **matching, propensity-score weighting, regression adjustment, synthetic control, regression discontinuity và instrumental variables**.
10. Viết một **analysis plan** và kết luận không phóng đại, trong đó nêu rõ giả định nào có bằng chứng hỗ trợ và giả định nào chưa được kiểm chứng.

## 2. Từ câu hỏi kinh doanh đến câu hỏi nhân quả có thể kiểm tra

### 2.1. Câu hỏi rộng thường thiếu phương án đối chứng

“Nhắc khách có hiệu quả không?” có ít nhất năm nghĩa:

- Có làm **nhiều đơn được xác nhận hơn** trong tháng tiếp theo không?
- Có giảm **thời gian từ tạo đơn đến xác nhận** không?
- Có làm thay đổi **tỷ lệ hoàn thành đơn**, sau khi loại đơn không đủ thời gian theo dõi không?
- Có tạo thêm **đơn mới cho toàn nền tảng**, hay chỉ chuyển đơn từ điểm chưa triển khai sang điểm đã triển khai?
- Có cải thiện cho **mọi điểm**, hay chỉ với những điểm vận hành bận rộn đã được chọn triển khai?

Muốn nghiên cứu nhân quả, phải xác định **một câu hỏi chính**; không đổi từ số đơn sang doanh thu sau khi thấy metric nào có kết quả đẹp hơn.

### 2.2. Đặc tả can thiệp của ví dụ

Tình huống **mô phỏng hoàn toàn**:

| Thành phần | Định nghĩa của bài |
|---|---|
| **Đơn vị** | Một **điểm nhận/trả thiết bị** (*hub*) |
| **Can thiệp `D=1`** | Bật **quy trình nhắc xác nhận đơn mới** từ **01/09/2026** |
| **Đối chứng `D=0`** | Không bật quy trình đó trong kỳ nghiên cứu |
| **Thời điểm bắt đầu** | 01/09/2026, không có triển khai thử sớm |
| **Kết quả `Y`** | **Số đơn thuê được xác nhận bình quân mỗi tuần tại một hub**, được đo nhất quán |
| **Tiền can thiệp** | Tháng 7 và 8/2026 |
| **Hậu can thiệp** | Tháng 9/2026 |
| **Quần thể tham chiếu** | 12 hub đủ điều kiện trong ví dụ, gồm 6 đã triển khai và 6 chưa triển khai |
| **Câu hỏi ưu tiên** | Trung bình mỗi **hub đã triển khai** có thêm bao nhiêu đơn xác nhận/tuần nhờ can thiệp trong tháng 9? |
| **Tác động mục tiêu** | **ATT**: Average Treatment Effect on the Treated |
| **Đơn vị của tác động** | **Đơn xác nhận/tuần/hub**, không phải tỷ lệ phần trăm hoặc tổng doanh thu |

Trong dữ liệu thật, phải xác minh định nghĩa **“xác nhận”**, nguồn sự kiện, đơn bị hủy/đảo trạng thái, múi giờ, độ trễ và cách quy đổi số đơn của các tháng thành **bình quân theo tuần**. Bài giả định tất cả đã đo nhất quán. Không suy diễn rằng quy trình hoặc số liệu này đang tồn tại trên sản phẩm thực tế.

### 2.3. Can thiệp cần đủ xác định để có nghĩa nhân quả

Nếu mỗi hub “được nhắc” theo một cách khác nhau — nơi gửi SMS, nơi gọi điện, nơi đổi luồng thanh toán — thì `D=1` trộn nhiều **phiên bản can thiệp**. Khi đó cần:

- Ghi rõ hành động nào được triển khai và ở hub nào.
- Xác định **ngày bắt đầu thực tế**, có chạy thử sớm hay không.
- Theo dõi mức **tuân thủ/fidelity**: chỉ được gắn nhãn triển khai hay đã thực thi đủ?
- Chọn estimand theo **được phân công triển khai**, **thực sự triển khai**, hay **tiếp xúc thực tế của khách**.

Các estimand đó khác nhau. Nếu chính sách triển khai một phần hoặc khách ở hub đối chứng cũng nhận nhắc, cách gắn `D=1/0` sẽ không còn phản ánh một can thiệp rõ ràng.

## 3. Vì sao tác động nhân quả không quan sát trực tiếp?

### 3.1. Kết quả tiềm năng

Với hub `i` trong tháng 9, định nghĩa:

- `Y_i(1)`: số đơn xác nhận/tuần **nếu hub đó được triển khai**.
- `Y_i(0)`: số đơn xác nhận/tuần **nếu chính hub đó không triển khai**.

Tác động riêng tại hub:

\[
\tau_i=Y_i(1)-Y_i(0).
\]

Nhưng trong cùng tháng 9, hub chỉ trải qua **một trạng thái triển khai**. Ta quan sát:

\[
Y_i^{\mathrm{obs}}=D_iY_i(1)+(1-D_i)Y_i(0).
\]

Với hub được triển khai, ta thấy `Y_i(1)` nhưng **không thấy `Y_i(0)`**. Với hub không triển khai, ta thấy `Y_i(0)` nhưng không thấy `Y_i(1)`. Phần còn thiếu là **counterfactual (kết quả phản thực tế)**, chính là vấn đề nền tảng của suy luận nhân quả.

**Nhóm so sánh** là nỗ lực dùng dữ liệu của những đơn vị không can thiệp để **ước lượng phần phản thực tế** cho đơn vị có can thiệp. Nhóm đó phải đại diện hợp lý cho điều gì sẽ xảy ra **nếu nhóm được can thiệp không được can thiệp**.

### 3.2. Các estimand cơ bản

| Đại lượng | Biểu thức | Trả lời câu hỏi |
|---|---|---|
| **ATE** – tác động trung bình toàn quần thể | \(\mathrm{E}[Y(1)-Y(0)]\) | Nếu áp dụng can thiệp cho **một đơn vị ngẫu nhiên thuộc quần thể đích**, tác động trung bình là bao nhiêu? |
| **ATT** – tác động trung bình ở nhóm đã triển khai | \(\mathrm{E}[Y(1)-Y(0)\mid D=1]\) | Chính **những hub đã triển khai** hưởng/lỗ trung bình bao nhiêu so với nếu chúng không triển khai? |
| **ATC** – tác động trung bình ở nhóm chưa triển khai | \(\mathrm{E}[Y(1)-Y(0)\mid D=0]\) | Nếu đem chính sách tới **những hub chưa triển khai**, tác động trung bình ở họ là bao nhiêu? |

Khi tác động **khác nhau giữa các hub**, ATE, ATT và ATC thường **không bằng nhau**.

**Trong ví dụ này**, nhóm quản lý đang đánh giá rollout **đã diễn ra**, vì vậy **ATT** là câu hỏi chính. Nếu muốn **mở rộng chính sách tới các hub còn lại**, ATT của nhóm sớm triển khai **không tự** trả lời tác động ở nhóm chưa triển khai; khi ấy cần cân nhắc **ATC** hoặc ATE đối với quần thể triển khai tương lai.

### 3.3. Estimand phải đi với cửa sổ thời gian

Có thể có:

\[
\mathrm{ATT}_{\mathrm{Sep}}
=
\mathrm{E}[Y_{\mathrm{Sep}}(1)-Y_{\mathrm{Sep}}(0)\mid D=1].
\]

Tác động sau **một tháng** không nhất thiết bằng sau **sáu tháng**. Những hiệu ứng học quy trình, khách quen dần, thay đổi mùa vụ hoặc cạnh tranh có thể làm tác động thay đổi theo thời gian. Không gọi một ATT tháng 9 là **tác động vĩnh viễn** của chính sách.

## 4. Tại sao chọn nhóm đối chứng là vấn đề khó?

### 4.1. Lựa chọn triển khai không ngẫu nhiên

Giả sử nhóm vận hành ưu tiên rollout cho hub **nhiều đơn, nhiều nhân viên hoặc tỷ lệ khách dùng app cao**. Những đặc điểm ấy cũng có thể ảnh hưởng kết quả tháng 9.

Ký hiệu:

- `D`: hub được triển khai từ tháng 9.
- `X`: nhóm nhu cầu **cao/thấp trước tháng 9**.
- `Y`: số đơn tháng 9.
- `U`: yếu tố khó quan sát như năng lực quản lý hoặc chiến dịch địa phương.

Một sơ đồ trực giác:

~~~mermaid
flowchart LR
    X["Nhu cầu nền X (trước triển khai)"] --> D["Triển khai D"]
    X --> Y["Đơn xác nhận tháng 9, Y"]
    D --> Y
    U["Yếu tố không quan sát U"] --> D
    U --> Y
    D --> M["Mở/tương tác thông báo, M"]
    M --> Y
~~~

Nếu chỉ so `Y` giữa `D=1` và `D=0`, những đường `D←X→Y` hoặc `D←U→Y` tạo **confounding**. Một phần chênh lệch có thể đến từ **cách hub được chọn triển khai**, không phải tác động chính sách.

### 4.2. Bốn sai lầm chọn nhóm thường gặp

1. **Chọn nhóm dễ lấy dữ liệu nhất**, dù khác quần thể mục tiêu về nhu cầu, lịch mở cửa, loại thiết bị và địa bàn.
2. **Chọn theo kết quả hậu can thiệp**, ví dụ chỉ lấy hub chưa triển khai nhưng tháng 9 vẫn tăng rất mạnh để “so cho công bằng”. Việc này đã sử dụng kết quả muốn giải thích để quyết định nhóm so sánh.
3. **Kiểm soát biến sau can thiệp**, ví dụ số lượt khách mở thông báo hoặc số nhân viên tăng thêm nhờ chính sách, có thể chặn một phần tác động hoặc tạo collider bias.
4. **Dùng nhóm bị ảnh hưởng gián tiếp**, ví dụ khách chuyển từ hub chưa triển khai sang hub đã triển khai, khiến nhóm đối chứng không còn phản ánh trạng thái “không chính sách”.

Vì vậy **chọn nhóm so sánh phải dựa trên cơ chế can thiệp, tập đủ điều kiện và dữ liệu tiền can thiệp**, chứ không dựa trên kết quả nào cho hiệu ứng lớn hoặc p-value nhỏ.

### 4.3. Nhóm đối chứng tốt không nhất thiết “giống hệt”

Hai hub có thể khác số đơn trước triển khai nhưng **xu hướng thay đổi** của kết quả phản thực tế vẫn tương đương sau khi điều chỉnh đúng. Ngược lại, hai hub có cùng mức kết quả tháng 8 nhưng **xu hướng và cú sốc tháng 9 khác hẳn** vẫn là nhóm đối chứng kém.

**Cần phân biệt:**

- **Tương đồng về mức (levels)**.
- **Tương đồng về xu hướng trước can thiệp (pre-trends)**.
- **Cùng chịu những cú sốc theo thời gian nếu không có can thiệp**.
- **Có khả năng quan sát một nhóm không can thiệp thực sự** (*overlap*).

Không có chỉ số đơn lẻ nào bảo đảm tất cả những điều này.

## 5. Checklist chọn nhóm so sánh theo thiết kế nghiên cứu

### 5.1. Bắt đầu từ tập đủ điều kiện

Thay vì so 6 hub triển khai với **mọi hub còn lại**, lập danh sách những hub **thực sự có thể nhận chính sách** vào 01/09/2026:

| Tiêu chí | Câu hỏi cần kiểm tra | Lý do |
|---|---|---|
| **Đủ điều kiện kỹ thuật** | Hub có cùng luồng xác nhận đơn và có thể bật tính năng? | Không so với nơi không có cùng quá trình nghiệp vụ |
| **Khả năng nhận chính sách** | Có hub nào hoàn toàn không thể được chọn? | Tránh chênh lệch cấu trúc không thể điều chỉnh |
| **Thời điểm** | Có rollout trước 01/09 hoặc được thông báo trước làm đổi hành vi không? | Tránh anticipation/contamination |
| **Đo lường** | Đơn xác nhận có được ghi bằng cùng quy tắc? | Tránh khác biệt do tracking |
| **Hoạt động ổn định** | Có đóng/mở cửa, di dời, thiếu log, đổi địa điểm trong kỳ? | Thay đổi tập hub và exposure |
| **Tương đồng rủi ro** | Hub cùng khu vực có khách dịch chuyển qua lại? | Kiểm interference/spillover |
| **Tiền can thiệp** | Có đủ lịch sử kết quả, nhân sự, nhu cầu, mức giá? | Kiểm balance và xu hướng |
| **Không nhận can thiệp khác** | Có cùng lúc thay giá, quảng cáo, quy trình thanh toán? | Tránh nhiễu thay đổi theo thời gian |

Đôi khi không có nhóm nào thỏa điều kiện đủ tốt. Khi đó kết quả đúng là **không thể ước lượng ATT đáng tin bằng thiết kế nhóm đối chứng sẵn có**; cần phương án nghiên cứu khác hoặc nói rõ giới hạn.

### 5.2. Các loại nhóm so sánh có thể cân nhắc

| Nhóm ứng viên | Ưu điểm | Rủi ro |
|---|---|---|
| **Never-treated** – chưa bao giờ triển khai trong khoảng nghiên cứu | Có thể quan sát dài hạn | Có thể khác vì lý do có hệ thống, không bao giờ đủ điều kiện |
| **Not-yet-treated** – sẽ triển khai nhưng sau tháng nghiên cứu | Gần hơn về khả năng nhận chính sách | Ngày rollout có thể do nhu cầu; dễ có anticipation |
| **Đơn vị cùng khu vực nhưng không triển khai** | Cùng cú sốc khu vực | Dễ **spillover**, cạnh tranh và dịch chuyển khách |
| **Đơn vị tương đồng nhưng ở khu vực khác** | Giảm spillover trực tiếp | Khác mùa vụ, hành vi, marketing, chính sách |
| **Đơn vị ghép theo lịch sử (matched controls)** | Cải thiện balance biến tiền can thiệp | Không xử lý được yếu tố không quan sát |
| **Tổ hợp đối chứng tổng hợp** | Khớp lịch sử trước triển khai cho một vài đơn vị xử lý | Cần donor pool đủ dài, ít chịu ảnh hưởng, giả định ngoại suy |

**Không nên chọn nhóm chỉ vì tên phương pháp.** Matching, DiD, weighting hoặc synthetic control đều cần một logic *vì sao dữ liệu đối chứng đại diện cho Y(0)*.

## 6. Bộ dữ liệu giả định: 12 hub, hai mức nhu cầu, hai thời kỳ chính

Để học cách chọn nhóm, xét 12 hub **giả định**. Bốn trong sáu hub triển khai có nhu cầu cao trước rollout; chỉ hai trong sáu hub đối chứng có nhu cầu cao. Đây là ví dụ **lựa chọn triển khai có lệch cơ cấu**, không phải mẫu ngẫu nhiên.

- `treated=1`: triển khai từ 01/09/2026.
- `treated=0`: không triển khai trong tháng 9.
- `segment=high/low`: mức nhu cầu đã xác định từ dữ liệu **trước tháng 9**.
- `jul`, `aug`, `sep`: số **đơn xác nhận bình quân/tuần** ở từng tháng.
- Trong bảng nhân tạo, xu hướng từ tháng 8 đến 9 **nếu không triển khai** tăng **15 đơn/tuần** cho `high` và **6 đơn/tuần** cho `low`. Can thiệp cộng thêm **10 đơn/tuần/hub** ở những hub thực sự triển khai. Cấu trúc này chỉ để đối soát phép tính; trong nghiên cứu quan sát thực, các giá trị `Y(0)` hậu kỳ **không thể biết sẵn**.

| Hub | Nhóm nền | Triển khai? | Tháng 7 | Tháng 8 | Tháng 9 |
|---|---|---:|---:|---:|---:|
| H01 | high | 1 | 93 | 100 | 125 |
| H02 | high | 1 | 103 | 110 | 135 |
| H03 | high | 1 | 113 | 120 | 145 |
| H04 | high | 1 | 123 | 130 | 155 |
| H05 | high | 0 | 98 | 105 | 120 |
| H06 | high | 0 | 118 | 125 | 140 |
| L01 | low | 1 | 37 | 40 | 56 |
| L02 | low | 1 | 57 | 60 | 76 |
| L03 | low | 0 | 32 | 35 | 41 |
| L04 | low | 0 | 42 | 45 | 51 |
| L05 | low | 0 | 52 | 55 | 61 |
| L06 | low | 0 | 62 | 65 | 71 |

**Các bất cân đối có chủ ý:**

- Nhóm triển khai gồm **4 high + 2 low**.
- Nhóm chưa triển khai gồm **2 high + 4 low**.
- Mức trước can thiệp khác nhau; cả hai nhóm đều có **ít nhất một hub high và low**, tức có **chồng lấn theo `segment`** trong bảng này.
- Phản thực tế đã được thiết kế theo `segment`; người phân tích chỉ nhìn thấy các cột **quan sát** trong bảng, chứ không có cột kết quả `Y(0)` tháng 9 cho hub đã triển khai.

**Không suy dữ liệu minh họa thành số liệu của bất kỳ doanh nghiệp nào.** Không có hồ sơ vận hành, thiết kế lấy mẫu hay dữ liệu thực nghiệm bổ sung được cung cấp cho bài học này.

## 7. Chênh lệch quan sát: ba phép tính trả lời ba câu hỏi khác nhau

### 7.1. So mức sau can thiệp: sai nếu gọi là tác động

Trung bình tháng 9 của 6 hub triển khai:

\[
\bar Y_{\mathrm{Sep},D=1}
=\frac{125+135+145+155+56+76}{6}
=\frac{692}{6}
\approx115.33.
\]

Trung bình tháng 9 của 6 hub chưa triển khai:

\[
\bar Y_{\mathrm{Sep},D=0}
=\frac{120+140+41+51+61+71}{6}
=\frac{484}{6}
\approx80.67.
\]

Chênh lệch sau kỳ:

\[
115.33-80.67\approx\boxed{34.67
\text{ đơn/tuần/hub}}.
\]

**34,67 không phải ATT** vì nhóm rollout có nhiều hub nhu cầu cao hơn.

### 7.2. Trước–sau chỉ trong nhóm triển khai

Trung bình tháng 8 của nhóm triển khai:

\[
\frac{100+110+120+130+40+60}{6}
=\frac{560}{6}
\approx93.33.
\]

Mức tăng quan sát ở nhóm triển khai:

\[
115.33-93.33=\boxed{22\text{ đơn/tuần/hub}}.
\]

**22 cũng không phải ATT**: ngay cả khi không có nhắc khách, số đơn có thể vẫn tăng do nhu cầu nền trong tháng 9.

### 7.3. DiD gộp chưa điều chỉnh: còn lệch cơ cấu

Trung bình tháng 8 của nhóm chưa triển khai:

\[
\frac{105+125+35+45+55+65}{6}
=\frac{430}{6}
\approx71.67.
\]

Mức tăng ở đối chứng:

\[
80.67-71.67=\boxed{9}.
\]

Difference-in-differences **gộp hai nhóm** là:

\[
\widehat{\mathrm{DiD}}_{\mathrm{pooled}}
=(115.33-93.33)-(80.67-71.67)
=22-9
=\boxed{13}.
\]

**13 vẫn không bằng ATT theo cơ chế giả định của ví dụ.** Lý do: nhóm triển khai có nhiều `high`, với tăng trưởng nền **15**; nhóm đối chứng có nhiều `low`, với tăng trưởng nền **6**. DiD gộp đang dùng **sai mức thay đổi phản thực tế** cho nhóm đã triển khai.

| Phép so sánh | Kết quả | Vì sao chưa thể gọi là ATT? |
|---|---:|---|
| Mức tháng 9: triển khai − chưa triển khai | **34,67** | Khác nhu cầu và cơ cấu nền |
| Tháng 9 − tháng 8 chỉ trong triển khai | **22,00** | Chứa xu hướng chung khi không triển khai |
| DiD hai nhóm gộp | **13,00** | Nhóm có thành phần high/low khác nhau, xu hướng nền khác nhau |
| **DiD cân theo cơ cấu nhóm triển khai** | **10,00** | Là **ước lượng ATT theo giả định conditional parallel trends**, không phải chứng cứ tự động đúng trong thực tế |

**Bài học:** DiD **không tự loại mọi confounding**. Nếu các xu hướng phản thực tế phụ thuộc vào đặc điểm tiền can thiệp, cần thiết kế đối chứng hoặc điều chỉnh sao cho **xu hướng phù hợp với nhóm đang được hỏi**.

## 8. Chọn estimand ATT và xây đối chứng theo nhóm tiền can thiệp

### 8.1. Conditional parallel trends

Đặt:

\[
\Delta Y_i=Y_{i,\mathrm{Sep}}-Y_{i,\mathrm{Aug}}.
\]

Giả định nhận dạng chính trong thiết kế này là, với mỗi nhóm nền `X=x` (`high` hoặc `low`):

\[
\mathrm{E}[
Y_{\mathrm{Sep}}(0)-Y_{\mathrm{Aug}}(0)
\mid D=1,X=x]
=
\mathrm{E}[
Y_{\mathrm{Sep}}(0)-Y_{\mathrm{Aug}}(0)
\mid D=0,X=x].
\]

Nói đơn giản: **trong từng nhóm nhu cầu nền**, nếu không rollout, các hub được triển khai và không triển khai sẽ có **thay đổi trung bình từ tháng 8 sang tháng 9 như nhau**.

Đây là giả định về **kết quả phản thực tế không quan sát được ở hub triển khai**. Không thể kiểm chứng trực tiếp chỉ với số liệu quan sát. Dữ liệu nhiều tháng trước can thiệp giúp xem giả định **có hợp lý không**, nhưng không chứng minh chắc chắn.

Ngoài conditional parallel trends, cần:

- **Không có anticipation:** hành vi trong tháng 8 không bị ảnh hưởng bởi việc biết trước rollout.
- **Không có spillover/interference đáng kể:** can thiệp tại hub này không thay đổi kết quả của hub đối chứng theo cách chưa mô hình hóa.
- **Tính nhất quán can thiệp và đo lường:** `D=1` là cùng chính sách rõ nghĩa.
- **Có overlap:** trong mỗi `segment` có cả treated và control đủ dùng.
- **Không có thành phần mẫu thay đổi khác biệt** hoặc số hub đóng/mở làm sai phép so sánh.
- **Không có cú sốc thay đổi theo thời gian khác biệt giữa treated/control trong cùng segment** chưa được xử lý.

### 8.2. Tính chênh lệch trong từng nhóm high và low

| Nhóm nền | Treated: tăng Aug→Sep | Control: tăng Aug→Sep | DiD trong nhóm |
|---|---:|---:|---:|
| **high** | `25` | `15` | **10** |
| **low** | `16` | `6` | **10** |

Trong high, 4 hub triển khai đều tăng **25**, còn 2 hub đối chứng tăng **15**. Trong low, 2 hub triển khai tăng **16**, còn 4 hub đối chứng tăng **6**.

Vì câu hỏi là **ATT**, cần lấy trung bình các ước lượng **theo cơ cấu nhóm đã triển khai**, không theo cơ cấu đối chứng:

\[
P(X=\mathrm{high}\mid D=1)=4/6,\qquad
P(X=\mathrm{low}\mid D=1)=2/6.
\]

\[
\begin{aligned}
\widehat{\mathrm{ATT}}_{\mathrm{stratified\ DiD}}
&=\frac46(25-15)+\frac26(16-6)\\
&=\boxed{10\text{ đơn/tuần/hub}}.
\end{aligned}
\]

Trong bộ dữ liệu **được tạo có chủ đích**, hiệu ứng thêm +10 ở mỗi hub triển khai, nên ước lượng khớp cơ chế sinh dữ liệu. Với dữ liệu quan sát thật, ta **không biết hiệu ứng thực**; con số tương tự chỉ là **ước lượng dưới các giả định**.

### 8.3. Công thức tổng quát của ATT có điều kiện

Với covariate tiền can thiệp `X` có các mức `x`:

\[
\widehat{\mathrm{ATT}}
=
\underbrace{
\widehat{\mathrm{E}}[\Delta Y\mid D=1]
}_{\text{mức thay đổi của nhóm được triển khai}}
-
\underbrace{
\sum_x
\widehat P(X=x\mid D=1)
\widehat{\mathrm{E}}[\Delta Y\mid D=0,X=x]
}_{\text{mức tăng phản thực tế được xây từ đối chứng}}.
\]

Ở bảng này:

\[
\widehat{\mathrm{E}}[\Delta Y\mid D=1]
=\frac{4\cdot25+2\cdot16}{6}
=\frac{132}{6}
=\boxed{22}.
\]

Mức tăng đối chứng được chuẩn hóa theo **tỷ trọng treated**:

\[
\frac46\cdot15+\frac26\cdot6
=\boxed{12}.
\]

Do đó:

\[
\boxed{\widehat{\mathrm{ATT}}=22-12=10}.
\]

**Không mặc định dùng tỷ trọng 2/6 high và 4/6 low của đối chứng** để tính phản thực tế cho treated. Đó là lỗi chọn sai **quần thể đích của estimand**.

## 9. Tạo dữ liệu và kiểm phép tính bằng pandas

### 9.1. Tạo bộ dữ liệu tự chứa

Đoạn code sau dùng **pandas/NumPy**; không cần CSV, truy cập hệ thống hoặc dữ liệu bên ngoài. Mỗi dòng là **một hub**, có hai quan sát chính tháng 8 và 9, và thêm tháng 7 cho kiểm tra placebo.

~~~python
import numpy as np
import pandas as pd

rows = [
    ("H01", "high", 1, 100, 125),
    ("H02", "high", 1, 110, 135),
    ("H03", "high", 1, 120, 145),
    ("H04", "high", 1, 130, 155),
    ("H05", "high", 0, 105, 120),
    ("H06", "high", 0, 125, 140),
    ("L01", "low",  1,  40,  56),
    ("L02", "low",  1,  60,  76),
    ("L03", "low",  0,  35,  41),
    ("L04", "low",  0,  45,  51),
    ("L05", "low",  0,  55,  61),
    ("L06", "low",  0,  65,  71),
]

hubs = pd.DataFrame(
    rows,
    columns=[
        "hub_id", "segment", "treated",
        "pre_aug", "post_sep",
    ],
)

# Tiền kỳ giả định: xu hướng Jul->Aug high +7, low +3.
hubs["pre_jul"] = hubs["pre_aug"] - np.where(
    hubs["segment"].eq("high"), 7, 3
)

hubs["change"] = (
    hubs["post_sep"] - hubs["pre_aug"]
)
hubs["pretrend_change"] = (
    hubs["pre_aug"] - hubs["pre_jul"]
)

assert len(hubs) == 12
assert hubs["hub_id"].is_unique
assert set(hubs["treated"]) == {0, 1}
assert set(hubs["segment"]) == {"high", "low"}
assert hubs[["pre_jul", "pre_aug",
             "post_sep"]].notna().all().all()

print(hubs.to_string(index=False))
~~~

### 9.2. Đối soát nhóm và so sánh thô

~~~python
summary = (
    hubs.groupby("treated")
    .agg(
        n=("hub_id", "size"),
        august=("pre_aug", "mean"),
        september=("post_sep", "mean"),
        change=("change", "mean"),
    )
)

print(summary)
# treated=0: n=6, Aug=71.6667, Sep=80.6667, change=9
# treated=1: n=6, Aug=93.3333, Sep=115.3333, change=22

naive_post_difference = (
    summary.loc[1, "september"]
    - summary.loc[0, "september"]
)
pooled_did = (
    summary.loc[1, "change"]
    - summary.loc[0, "change"]
)

assert np.isclose(naive_post_difference, 34 + 2/3)
assert np.isclose(pooled_did, 13.0)
~~~

### 9.3. Tính ATT theo phân tầng nhu cầu nền

~~~python
treated = hubs.loc[hubs["treated"].eq(1)].copy()
controls = hubs.loc[hubs["treated"].eq(0)].copy()

treated_share = (
    treated["segment"]
    .value_counts(normalize=True)
    .sort_index()
)

control_change_by_segment = (
    controls.groupby("segment")["change"]
    .mean()
    .reindex(treated_share.index)
)

# Đơn vị đối chứng thay đổi theo cơ cấu của treated.
counterfactual_change = (
    treated_share * control_change_by_segment
).sum()

observed_treated_change = treated["change"].mean()
att_stratified = (
    observed_treated_change - counterfactual_change
)

print("Tăng observed treated:", observed_treated_change)
print("Tăng counterfactual theo strata:", counterfactual_change)
print("ATT:", att_stratified)

assert np.isclose(treated_share.loc["high"], 4/6)
assert np.isclose(treated_share.loc["low"], 2/6)
assert np.isclose(counterfactual_change, 12)
assert np.isclose(observed_treated_change, 22)
assert np.isclose(att_stratified, 10)
~~~

**Chú ý:** phép tính chỉ đại diện cho **ATT trong những hub treated có overlap theo `segment`**, dưới conditional parallel trends. Nó không cung cấp SE/CI đáng tin chỉ từ 12 hub và một quy tắc tổng hợp; cũng không xác minh các giả định nhân quả.

## 10. Dùng trọng số để xây nhóm đối chứng cho ATT

### 10.1. Trọng số đối chứng theo tỷ trọng treated

Ta muốn phân phối `segment` của nhóm đối chứng **sau cân** giống nhóm được triển khai:

\[
w(x)=
\frac{P(X=x\mid D=1)}
{P(X=x\mid D=0)}.
\]

Trong dữ liệu:

| Segment | Tỷ trọng treated | Tỷ trọng control | Trọng số mỗi control |
|---|---:|---:|---:|
| high | 4/6 | 2/6 | **2,0** |
| low | 2/6 | 4/6 | **0,5** |

Hai hub đối chứng high đóng tổng trọng số `2×2=4`; bốn hub đối chứng low đóng `4×0.5=2`. Sau chuẩn hóa, đối chứng có cơ cấu **4/6 high, 2/6 low**, giống treated.

**Trọng số này là để nhắm ATT, không phải trọng số lấy mẫu của doanh nghiệp hoặc hệ số chứng minh không có confounding.** Trọng số thay đổi mức đóng góp của các hub **đang quan sát**, không tạo ra hub không tồn tại.

### 10.2. Weighted DiD và kiểm cân bằng

~~~python
control_share = (
    controls["segment"]
    .value_counts(normalize=True)
    .reindex(treated_share.index)
)

assert (control_share > 0).all()  # overlap trong hai strata

weight_by_segment = (
    treated_share / control_share
).to_dict()

controls["att_weight"] = (
    controls["segment"].map(weight_by_segment)
    .astype(float)
)

weighted_pre = np.average(
    controls["pre_aug"],
    weights=controls["att_weight"],
)
weighted_post = np.average(
    controls["post_sep"],
    weights=controls["att_weight"],
)
weighted_change = np.average(
    controls["change"],
    weights=controls["att_weight"],
)

att_weighted_did = (
    treated["change"].mean() - weighted_change
)

print("Trọng số:", weight_by_segment)
# {'high': 2.0, 'low': 0.5}
print("Đối chứng sau cân Aug:", weighted_pre)
print("Đối chứng sau cân Sep:", weighted_post)
print("Tăng đối chứng sau cân:", weighted_change)
print("ATT weighted DiD:", att_weighted_did)

assert np.isclose(
    weighted_pre, treated["pre_aug"].mean()
)
assert np.isclose(weighted_change, 12.0)
assert np.isclose(att_weighted_did, 10.0)
~~~

**Tại sao `weighted_pre` cũng cân bằng đúng trong ví dụ?** Vì mỗi nhóm high và low đã có **cùng mức pre trung bình giữa treated và control**. Đây là thuộc tính **có chủ ý của dữ liệu mô phỏng**, không phải đảm bảo tự động khi chỉ cân một biến high/low.

### 10.3. Liên hệ với propensity score

**Propensity score** là xác suất đơn vị nhận can thiệp có điều kiện trên biến **đã tồn tại trước can thiệp**:

\[
e(X)=P(D=1\mid X).
\]

Với ví dụ đơn giản, tỷ lệ treated trong mỗi segment của **12 hub mẫu** là:

\[
e(\mathrm{high})=\frac{4}{4+2}=\frac23,
\quad
e(\mathrm{low})=\frac{2}{2+4}=\frac13.
\]

Đối với ATT, một dạng trọng số cho nhóm đối chứng là **odds**:

\[
w_i^{\mathrm{ATT}}
=\frac{e(X_i)}{1-e(X_i)}
\quad\text{nếu }D_i=0,
\]

còn treated có trọng số 1. Ta có:

- high: `(2/3)/(1/3)=2`.
- low: `(1/3)/(2/3)=0.5`.

Vì mẫu được minh họa có **cùng 6 treated và 6 control**, trọng số này trùng đúng `2.0` và `0.5` ở trên. Trong thiết kế/mẫu khác, việc chuẩn hóa hoặc hệ số tỷ lệ chung có thể khác, nhưng **tỷ số có trọng số vẫn nhất quán** khi chuẩn hóa thích hợp.

**Đừng coi `e(X)` tính bằng tỷ lệ của mẫu 12 hub là propensity thực tế của một tổ chức.** Nó chỉ phục vụ ví dụ. Ở dữ liệu thật, cần hiểu cơ chế rollout, tập đủ điều kiện và lựa chọn mô hình propensity phù hợp; propensity gần 0 hoặc 1 làm trọng số rất lớn và ước lượng bất ổn.

### 10.4. Overlap là điều kiện nhận dạng, không chỉ yêu cầu code

Giả sử **mọi hub high đều được triển khai** và **không có high control**. Khi ấy:

\[
P(D=0\mid X=\mathrm{high})=0.
\]

Không thể ước lượng xu hướng `Y(0)` của hub treated high bằng dữ liệu high control vì **không có dữ liệu ấy**. Không được:

- Điền trọng số rất lớn rồi xem như có đối chứng.
- Ghép high với low cực khác và gọi đó là “comparable”.
- Chạy hồi quy ngoại suy mà không nêu giả định.
- Xóa high khỏi phân tích rồi vẫn gọi kết quả là **ATT của toàn bộ treated**.

Nếu phải giới hạn vào vùng overlap, **estimand thay đổi**: ví dụ ATT **trên phần treated có hỗ trợ dữ liệu**, không còn ATT toàn nhóm đã triển khai. Phải nêu rõ ai bị loại.

## 11. Kiểm tra cân bằng và xu hướng trước can thiệp

### 11.1. Cân bằng là công cụ chẩn đoán, không phải bằng chứng nhân quả

Trước và sau khi matching/weighting, kiểm:

- Phân phối `segment`, kích thước hub, tỷ lệ khách mới, lưu lượng, khu vực, lịch mở cửa **đo trước tháng 9**.
- Mức kết quả trước can thiệp và **nhiều điểm thời gian tiền kỳ**, không chỉ một giá trị.
- Độ phủ nguồn dữ liệu, thiếu log và thời điểm cập nhật.
- Trọng số lớn nhất/nhỏ nhất và mức tập trung trọng số.
- Số hub còn lại sau giới hạn overlap.

Với biến liên tục `X`, **standardized mean difference (SMD)** thường được dùng:

\[
\mathrm{SMD}
=\frac{\bar X_T-\bar X_C}
{\sqrt{(s_T^2+s_C^2)/2}},
\]

với `s_T,s_C` là SD tiền can thiệp của hai nhóm. Sau weighting, cần tính trung bình và độ phân tán phù hợp trọng số, so với mục tiêu. SMD gần 0 nghĩa là **cân bằng trên biến đã đo đó**, không bảo đảm không còn biến gây nhiễu không quan sát.

Các ngưỡng SMD như `0.1` có thể dùng làm **heuristic** kiểm tra trong một số lĩnh vực, **không phải giấy chứng nhận cân bằng đủ tốt** cho mọi quyết định. Xét cả độ khác biệt phân phối/đuôi và những biến có ý nghĩa nghiệp vụ.

### 11.2. Bằng chứng tiền kỳ phải có trước khi tin conditional DiD

Bộ dữ liệu có thêm tháng **7**; trong từng segment, từ tháng 7 đến tháng 8:

- high tăng **7** đơn/tuần/hub, cho cả treated lẫn control.
- low tăng **3** đơn/tuần/hub, cho cả treated lẫn control.

Sau khi cân theo cơ cấu treated, mức tăng tiền kỳ **giống nhau**:

\[
\frac46\cdot7+\frac26\cdot3
=\frac{34}{6}\approx5.67.
\]

Trong khi nếu gộp chưa điều chỉnh, nhóm treated có tiền xu hướng **5,67** còn đối chứng là:

\[
\frac26\cdot7+\frac46\cdot3
=\frac{26}{6}\approx4.33.
\]

**Placebo DiD gộp** tiền kỳ sẽ là `5.67−4.33≈1.33`, còn placebo DiD sau cân là **0**, đúng với cách mô phỏng.

~~~python
treated_pretrend = treated["pretrend_change"].mean()

control_pretrend_raw = (
    controls["pretrend_change"].mean()
)
control_pretrend_weighted = np.average(
    controls["pretrend_change"],
    weights=controls["att_weight"],
)

placebo_did_raw = (
    treated_pretrend - control_pretrend_raw
)
placebo_did_weighted = (
    treated_pretrend - control_pretrend_weighted
)

print("Placebo DiD gộp:", placebo_did_raw)
print("Placebo DiD đã cân:", placebo_did_weighted)

assert np.isclose(placebo_did_raw, 4/3)
assert np.isclose(placebo_did_weighted, 0)
~~~

**Không suy rằng placebo bằng 0 chứng minh xu hướng song song tháng 9.** Ở đây tháng 7 và 8 đã được **sinh ra có chủ ý theo cấu trúc song song trong strata**. Trong đời thực, các cú sốc mới vào tháng 9 có thể phá giả định; một hoặc vài điểm tiền kỳ chỉ cung cấp bằng chứng hỗ trợ, **không phải kiểm định trực tiếp kết quả phản thực tế tương lai**.

### 11.3. Nhiều tiền kỳ hữu ích hơn một tiền kỳ

Nên kiểm:

- **Mức và xu hướng** ít nhất vài kỳ trước rollout, nếu có.
- Có cú sốc đặc biệt ngay trước rollout khiến một nhóm sụt rồi hồi về trung bình không?
- Có **pre-trend discontinuity** hoặc can thiệp đã được thông báo và làm thay đổi hành vi trước 01/09 không?
- Có nhóm hub cùng bị chiến dịch marketing, thiếu hàng, thay giá trong tháng 9 không?
- Nếu dùng event study, các hệ số **lead** trước can thiệp có nhất quán với 0 không, và khoảng tin cậy có đủ hẹp để phát hiện vi phạm quan trọng không?

Việc **không bác bỏ kiểm định tiền xu hướng** không chứng minh rằng các xu hướng song song: kiểm định có thể thiếu power, nhất là khi rất ít hub.

## 12. Matching: chọn cặp/tập đối chứng không làm mất mục tiêu ATT

### 12.1. Matching giải quyết vấn đề gì?

**Matching** tìm hub chưa triển khai có đặc điểm tiền can thiệp tương đồng với hub đã triển khai, ví dụ:

- Nhóm nhu cầu high/low.
- Quy mô đơn và xu hướng vài tháng trước rollout.
- Thời gian hoạt động, số nhân viên hoặc công suất thiết bị trước rollout.
- Khu vực và kênh sử dụng nếu không gây interference.
- Các yếu tố thật sự tham gia quyết định rollout và đồng thời ảnh hưởng Y.

Các cách ghép gồm:

- **Exact matching:** chỉ ghép hub cùng nhóm nhu cầu.
- **Nearest-neighbor matching:** tìm hub gần theo một metric tiền kỳ.
- **Propensity-score matching:** ghép theo xác suất rollout dự kiến từ dữ liệu trước can thiệp.
- **Mahalanobis distance/optimal matching:** dùng khoảng cách đa biến và ràng buộc phân phối.
- **Coarsened exact matching:** ghép trong các khoảng đã chia có lý do.

**Chọn phương pháp ghép để tạo so sánh hợp lệ, không để tối đa số cặp bằng mọi giá.**

### 12.2. Ví dụ lựa chọn nhóm high

Trong bảng, có **4 treated high nhưng chỉ 2 control high**. Nếu ghép 1–1 **không hoàn lại**, sẽ **không thể ghép cả bốn treated high** với control high. Các lựa chọn:

1. **Ghép có hoàn lại**: cùng một control high có thể được dùng cho nhiều treated; phải tính đúng trọng số/độ phụ thuộc ở bước SE.
2. **Ghép nhiều–một** hoặc weighting: dùng thông tin đối chứng high nhưng không giả định đó là bốn hub độc lập mới.
3. **Giảm tập treated**: nếu chỉ giữ hai treated high, **estimand và quần thể được suy luận thay đổi**.
4. **Thu thập thêm hub đối chứng phù hợp** hoặc tìm một thiết kế khác.

Không được lặp hai dòng control high thành bốn dòng rồi gọi đó là **bốn quan sát độc lập**. Việc sao chép đối chứng có thể làm CI quá hẹp.

### 12.3. Chỉ ghép theo biến có trước can thiệp

**Không dùng:**

- Số đơn được xác nhận trong tháng 9.
- Tỷ lệ mở thông báo sau rollout.
- Số nhân viên được thêm do chính sách.
- Quy mô tồn kho thay đổi sau khi quyết định rollout.
- Điểm rủi ro tính bằng kết quả tháng 9.

Các biến sau can thiệp có thể là **mediator** hoặc **collider**. Conditioning vào chúng có thể làm sai total effect cần ước lượng.

### 12.4. Matching không xử lý yếu tố ẩn

Hai hub có cùng lịch sử đơn nhưng một hub có quản lý mới và ngân sách marketing tăng đột ngột tháng 9 thì phản thực tế vẫn có thể khác. Matching trên biến quan sát được không loại được **unobserved confounding**. Cần kết hợp hiểu quy trình ra quyết định, lịch sử và phân tích độ nhạy.

## 13. Phân biệt các thiết kế quan sát trước khi chọn nhóm so sánh

| Thiết kế | Câu hỏi/kiểu dữ liệu phù hợp | Điều kiện chính cần biện minh | Khi không nên dùng máy móc |
|---|---|---|---|
| **So sánh có điều chỉnh hồi quy** | Outcome cùng kỳ và nhiều covariate tiền can thiệp | **Conditional exchangeability**, overlap, mô hình đúng đủ | Không có thông tin yếu tố chọn rollout |
| **Matching/weighting theo propensity** | Treated/control cùng thời điểm, nhiều biến nền | Không còn confounding **sau khi điều kiện vào X đo được**, positivity | Propensity gần 0/1, thiếu X quan trọng |
| **Difference-in-differences** | Có nhóm đã/không can thiệp và nhiều kỳ trước/sau | **Parallel trends** (có thể có điều kiện), không anticipation, không spillover | Hai nhóm có xu hướng khác vì cú sốc địa phương |
| **Synthetic control** | Một/ít đơn vị được triển khai, nhiều kỳ tiền can thiệp và donor pool | Donor ghép được quỹ đạo phản thực tế, không nhiễm can thiệp | Thiếu lịch sử, donor khác cơ chế, spillover |
| **Regression discontinuity** | Triển khai dựa trên **ngưỡng liên tục đã xác định** | Không thao túng quanh ngưỡng, tính liên tục của kết quả tiềm năng | Không có ngưỡng hay đơn vị tự điều chỉnh qua ngưỡng |
| **Instrumental variables** | Có biến ảnh hưởng việc nhận can thiệp nhưng chỉ ảnh hưởng Y qua D | Relevance, exclusion, điều kiện thiết kế khác; thường LATE | Công cụ có tác động trực tiếp lên Y hoặc không có cơ sở độc lập |
| **Interrupted time series** | Một hệ thống đổi chính sách tại mốc rõ, chuỗi dài | Không có thay đổi đồng thời, mô hình xu hướng/seasonality hợp lý | Có cú sốc khác trùng thời điểm |
| **Staggered DiD/event study** | Nhiều đơn vị rollout vào các thời điểm khác nhau | Nhóm đối chứng hợp lệ theo thời điểm, xử lý **tác động không đồng nhất** | Dùng công thức two-way fixed effects cổ điển không xem trọng số/tác động dị biệt |

**Không có phương pháp nào tự tạo được ngẫu nhiên hóa**. Nếu thiết kế theo một **ngưỡng luật định** hoặc một thay đổi triển khai mang tính ngoại sinh, có thể có cơ hội nhận dạng mạnh hơn một nghiên cứu ghép cặp thường; vẫn phải kiểm giả định riêng.

### 13.1. Cần làm gì khi treatment thay đổi theo thời gian?

Nếu hub H05 nhận can thiệp vào **15/09** thay vì không nhận cả tháng, việc mã hóa `D=0` cho toàn tháng 9 là sai. Khi triển khai theo đợt:

- Xây bảng **hub × thời gian** với ngày rollout thực.
- Phân biệt **never-treated**, **not-yet-treated** và **already-treated** ở mỗi kỳ.
- Không mặc định dùng những đơn vị **đã nhận treatment trước đó** làm “control” cho nhóm được triển khai muộn khi tác động có thể thay đổi theo thời gian.
- Xác định estimand theo **cohort rollout × thời điểm tác động** nếu muốn biết động học.
- Cân nhắc phương pháp DiD hiện đại phù hợp với **treatment effect heterogeneity** thay vì chỉ chạy một mô hình TWFE mặc định rồi giải thích hệ số như ATT chung.

Ví dụ chính của bài cố định trạng thái từ 01/09 để tập trung vào **chọn nhóm và estimand**, không đại diện cho mọi rollout theo thời gian.

## 14. Hồi quy điều chỉnh và doubly robust: lợi ích và giới hạn

### 14.1. Hồi quy không thể thay định nghĩa counterfactual

Với kết quả chênh lệch `\Delta Y_i` và chỉ báo rollout `D_i`, có thể mô hình hóa:

\[
\Delta Y_i
=\beta_0+\tau D_i+\gamma^\top X_i+\varepsilon_i.
\]

Nếu mô hình tuyến tính, cách tương tác, tính ổn định và assumptions phù hợp, `\tau` có thể ước lượng một số hiệu ứng đã xác định. Nhưng **không phải mọi hệ số `D` đều đúng ATT** khi treatment effect khác theo X hoặc mẫu không có overlap.

Một phương pháp trực giác hơn cho ATT là **outcome modeling phía đối chứng**:

1. Fit `\widehat m_0(X)=\mathrm{E}[\Delta Y\mid D=0,X]` trên controls.
2. Dự đoán `\widehat m_0(X_i)` cho **từng treated**.
3. Tính trung bình `\Delta Y_i-\widehat m_0(X_i)` trong treated.

\[
\widehat{\mathrm{ATT}}_{\mathrm{outcome}}
=\frac1{n_T}\sum_{i:D_i=1}
\left[\Delta Y_i-\widehat m_0(X_i)\right].
\]

Trong ví dụ hai strata, `\widehat m_0(\mathrm{high})=15`, `\widehat m_0(\mathrm{low})=6`; ước lượng **10**, đúng với chuẩn hóa theo nhóm.

### 14.2. Doubly robust không có nghĩa chắc chắn đúng

Các ước lượng **doubly robust (DR)** kết hợp:

- Mô hình xu hướng/outcome `m_0(X)`, và
- Mô hình xác suất điều trị `e(X)`,

để giảm lệ thuộc vào một dạng mô hình, theo điều kiện lý thuyết: **nếu một trong hai nuisance model được đặc tả phù hợp và giả định nhận dạng nền tảng đúng**, ước lượng có thể nhất quán. Nhưng:

- DR **không chữa unmeasured confounding**.
- DR **không chữa thiếu overlap**.
- DR không tự xử lý spillover, anticipation hoặc đo kết quả sai.
- Với mẫu nhỏ và trọng số cực đoan, variance vẫn có thể lớn.
- Machine learning trong nuisance models cần **cross-fitting phù hợp thiết kế** để giảm overfit/bias trong một số bài toán.

Không coi “doubly robust” là lý do bỏ qua câu hỏi **vì sao controls phản ánh Y(0) của treated**.

## 15. Thống kê suy luận: không lấy con số 10 làm bằng chứng chắc chắn

### 15.1. Vì sao chưa báo CI hay p-value trong ví dụ?

Bộ dữ liệu chỉ có **12 hub**, 6 treated và 6 control, với **2 control high**. Một ATT tính được **10** trong dữ liệu mô phỏng **không cho biết chính xác mức bất định** của estimand ở quần thể thật. Thêm nữa, trong mô phỏng các thay đổi được dựng đồng nhất trong từng segment, khiến một số công thức variance đơn giản có thể tạo ảo giác SE bằng 0.

**Không báo “p<0.05” hay CI 95%** nếu chưa có:

- Cơ chế lấy mẫu/rollout và **quần thể muốn suy rộng**.
- Đơn vị độc lập hoặc **cụm** đúng.
- Số hub và số thời kỳ thực tế.
- Mô hình sai số, dữ liệu tiền kỳ và thiết kế xử lý phụ thuộc.
- Phương pháp variance phù hợp với weighting/matching/DiD.
- Phân tích độ nhạy giả định nhân quả.

Trong nghiên cứu thật, **SE nhỏ không chứng minh parallel trends**. CI hẹp quanh một ước lượng bị confounding vẫn có thể **rất chắc chắn về một con số sai**.

### 15.2. Phụ thuộc theo hub và theo thời gian

Nếu có **12 tháng dữ liệu mỗi hub**, đó không phải **144 hub độc lập**. Kết quả qua các tháng trong cùng hub thường tương quan, nên sai số chuẩn cần xử lý theo **đơn vị hub**, hoặc cấu trúc phân cấp/chuỗi thời gian phù hợp. Khi chỉ có **ít cụm**, cluster-robust SE thông thường có thể thiếu độ tin cậy; có thể cần phương pháp hiệu chỉnh mẫu nhỏ, randomization inference **chỉ khi cơ chế phân bổ hợp lệ và biết được**, hoặc thiết kế với nhiều cụm hơn.

Nếu nhiều hub cùng một vùng chịu chung chiến dịch quảng cáo, còn có **cụm theo vùng** hoặc shocks tương quan chéo. Chọn cluster theo **cơ chế phụ thuộc/assignment**, không chọn theo cách làm p-value nhỏ nhất.

### 15.3. Định nghĩa mẫu đích quyết định trọng số

Nếu kết quả của hub là **đơn/tuần/hub**, ATT đang là trung bình **mỗi hub treated một trọng số bằng nhau**. Nếu thay câu hỏi thành **số đơn được tạo thêm tính trên mỗi khách đủ điều kiện**, hub lớn sẽ đóng góp nhiều khách hơn. Khi đó cần dữ liệu exposure và **estimand khác**.

Không tự đổi trung bình hub sang trung bình đơn hoặc trung bình khách bằng cách tăng trọng số cho hub lớn mà vẫn gọi là **cùng một ATT**. Cũng không suy tổng **60 đơn/tuần** cho sáu hub treated (`6×10`) thành **60 đơn mới của toàn thành phố** khi khách có thể dịch chuyển giữa các hub hoặc giữa các tuần.

## 16. Các nguy cơ làm nhóm so sánh không còn hợp lệ

### 16.1. Spillover và interference

Nếu một khách chuyển từ hub chưa triển khai sang hub đã triển khai để nhận thông báo thuận tiện hơn, rollout có thể làm:

- `Y(1)` của hub treated tăng.
- `Y(0)` của hub control giảm do **mất khách**.

DiD có thể **phóng đại tác động thêm đơn thật** cho hệ thống vì đối chứng cũng đã bị ảnh hưởng. Lúc đó giả định **no interference** không phù hợp.

Cách giảm: xem bản đồ quan hệ thị trường/catchment, chọn hub cách biệt khi thích hợp, đo chuyển dịch khách, hoặc xác định lại estimand về **tác động ròng toàn khu vực** với một thiết kế khác. **Không loại mọi control gần treated chỉ để kết quả đẹp**; việc chọn dựa vào cơ chế và phải được mô tả từ trước.

### 16.2. Anticipation

Nếu hub biết sẽ rollout ngày 01/09 và tăng gọi điện nhắc khách ngay từ tháng 8, **tháng 8 không còn là tiền kỳ chưa chịu can thiệp**. So Aug→Sep có thể đánh giá thiếu hoặc sai hiệu ứng.

Cần rà log triển khai và lịch truyền thông; cân nhắc dùng tiền kỳ **trước thời điểm thông báo** hoặc định nghĩa treatment bắt đầu khi hành vi thực sự thay đổi.

### 16.3. Cú sốc riêng theo nhóm

Tháng 9 có chiến dịch quảng cáo chỉ ở hub high đã triển khai. Khi đó:

\[
\Delta Y(0)\text{ của high treated}
\]

có thể lớn hơn `15` dù không rollout. Conditional DiD dựa trên `segment` đơn thuần **không xử lý được** cú sốc đó.

Cần ghi **chiến dịch/giá/nhân sự/công suất** tiền và hậu kỳ, hiểu chúng là confounder tiền kỳ, mediator hay can thiệp đồng thời; không thêm biến hậu kỳ vào hồi quy mà không xác định vai trò nhân quả.

### 16.4. Regression to the mean

Nếu chọn hub để rollout vì **tháng 8 vừa sụt rất mạnh bất thường**, tháng 9 có thể phục hồi tự nhiên. So trước–sau sẽ thấy hiệu ứng tích cực giả, ngay cả khi chính sách không thay đổi gì.

Cần xem **nhiều tháng tiền kỳ** và cơ chế chọn thời điểm; nếu chọn vì giá trị cực đoan ngay trước điều trị, matching theo một tháng có thể chưa đủ.

### 16.5. Collider và selection bias do lọc mẫu

Giả sử phân tích “thời gian xử lý của **các đơn đã xác nhận**” nhưng can thiệp làm thay đổi **xác suất đơn được xác nhận**. Điều kiện “đã xác nhận” có thể là **hậu quả của điều trị và nhu cầu khách**, khiến hai tập đơn được so sánh không còn tương đương. Đây là một dạng **selection/collider bias**.

Nếu muốn tác động tới thời gian xử lý, cần định nghĩa outcome cho **tập đơn ban đầu**, cách xử lý đơn chưa xác nhận và kiểm duyệt, hoặc xác định estimand khác có giả định phù hợp. Không đơn giản xóa hết đơn chưa xác nhận rồi suy rộng cho mọi khách.

## 17. Phân tích độ nhạy và kiểm chứng bổ trợ

Sau khi chọn được controls và tính hiệu ứng, câu hỏi quan trọng không phải chỉ “hệ số là bao nhiêu?” mà còn **“có kịch bản hợp lý nào khiến kết luận đổi đáng kể không?”**

### 17.1. Placebo về thời gian

Giả sử đặt “ngày rollout giả” vào tháng 8, chỉ dùng dữ liệu trước rollout thật (ví dụ tháng 7→8). Nếu ước lượng placebo đã rất lớn, thiết kế có thể đang nhặt xu hướng khác nhau chứ không phải tác động chính sách. Trong bảng minh họa, **placebo conditional DiD = 0** theo cấu trúc sinh dữ liệu.

**Không chứng minh nhân quả** chỉ vì placebo bằng 0: vi phạm parallel trends có thể bắt đầu đúng tháng 9.

### 17.2. Negative-control outcome

Chọn một outcome mà chính sách **không thể tác động theo cơ chế nghiệp vụ**, nhưng chịu các confounder tương tự, nếu có thể. Ví dụ một chỉ số giao nhận **đã hoàn tất trước khi khách nhận thông báo**. Nếu “treatment effect” xuất hiện ở negative-control outcome, có thể còn confounding hoặc lỗi đo.

**Không chọn outcome không liên quan đến các nguồn nhiễu** rồi coi kết quả 0 là xác thực thiết kế.

### 17.3. Sensitivity đối với hidden bias

Có thể đặt câu hỏi:

- Một thay đổi marketing chưa đo phải **lớn đến đâu** để giải thích ATT 10?
- Kết quả có ổn định nếu bỏ một hub outlier không?
- Khi chia nhóm high/low chi tiết hơn hoặc theo khu vực, số hub hỗ trợ còn đủ không?
- Khi thay **định nghĩa outcome** từ đơn/tuần/hub sang tỷ lệ trên lượt yêu cầu, ý nghĩa có đổi không?
- Có kết quả tương tự ở nhiều tiền kỳ/hậu kỳ không?

Trong matching, có thể tham khảo **Rosenbaum bounds** cho độ nhạy với hidden bias khi điều kiện phương pháp phù hợp. Với DiD, có các khung **robustness to parallel-trends violations**. Các phương pháp này yêu cầu tham số nhạy cảm có nghĩa, không phải dùng để “chứng minh không còn thiên lệch”.

### 17.4. Pre-registration và nhiều thử nghiệm

Nếu thử 30 loại nhóm đối chứng, 20 cutoff, 15 outcome rồi chỉ giữ hiệu ứng lớn nhất, CI/p-value cuối thường **quá lạc quan**. Nên chốt:

- Outcome và estimand chính.
- Tập hub đủ điều kiện, ngày cutoff và rules loại trừ.
- Covariate dùng để cân/ghép **trước can thiệp**.
- Phương pháp chính, cách tính CI và kiểm định.
- Các phân tích nhạy cảm **được ghi riêng** là thăm dò.

Báo cáo cả trường hợp không đạt hoặc không hỗ trợ giả định, thay vì chỉ báo phép phân tích thuận lợi.

## 18. Quy trình thực hành để thiết kế một nghiên cứu quan sát

### Bước 1 — Xác định quyết định cần hỗ trợ

Ví dụ: “Có nên **mở rộng quy trình nhắc xác nhận** sang các hub chưa triển khai?” Nếu câu hỏi là mở rộng, phải xem liệu **ATT ở hub sớm triển khai** có gần với tác động tại hub chưa triển khai hay không. Có thể cần nghiên cứu **ATC** cho nhóm định mở rộng, không chỉ ATT.

### Bước 2 — Đặc tả quần thể và can thiệp

Ghi rõ đơn vị hub, điều kiện có thể rollout, chính sách cụ thể, mốc bắt đầu, phiên bản tính năng, mức tuân thủ, khả năng lan truyền giữa hub.

### Bước 3 — Chọn estimand trước kết quả

Ví dụ:

\[
\mathrm{ATT}_{\mathrm{Sep}}
=\mathrm{E}[Y_{\mathrm{Sep}}(1)-Y_{\mathrm{Sep}}(0)\mid D=1].
\]

Ghi **đơn vị đơn/tuần/hub**, thời điểm một tháng hậu kỳ và câu hỏi tại **những hub đã triển khai**.

### Bước 4 — Kiểm cơ chế chọn treatment

Trao đổi người quyết định rollout: họ chọn theo nhu cầu, năng lực IT, khách hàng, chi nhánh, giá hay thí điểm? Những biến nào vừa quyết định rollout vừa ảnh hưởng outcome?

**Nếu không thể giải thích vì sao đơn vị nhận chính sách**, rất khó bảo vệ nhóm đối chứng.

### Bước 5 — Xây tập đối chứng khả dĩ trước khi phân tích Y hậu kỳ

Loại nơi không đủ điều kiện; nhận diện nơi bị spillover, nhận triển khai sớm hoặc chịu can thiệp khác; ghi lý do loại trừ trước khi thấy kết quả hậu kỳ.

### Bước 6 — Kiểm overlap và balance

Cân/ghép theo biến tiền kỳ có cơ sở; xem phân phối, SMD, xu hướng, trọng số cực đoan, số đối chứng hiệu dụng và ai bị loại. Nếu mất overlap, **thay đổi thiết kế hoặc quần thể đích** thay vì ép tính.

### Bước 7 — Chọn phép nhận dạng và mô hình hóa

- Nếu dựa trên **parallel trends**, thiết kế conditional DiD/event study.
- Nếu dựa trên **unconfoundedness**, xác định tập covariate kiểm soát/propensity/outcome modeling.
- Nếu có **ngưỡng chính sách**, xem RD.
- Nếu có **cú sốc ngoại sinh hợp lệ** hoặc công cụ, xem IV nhưng kiểm exclusion.
- Với một ít đơn vị và lịch sử dài, cân nhắc synthetic control.

### Bước 8 — Tính ước lượng và bất định

Báo ATT điểm, CI hợp lệ nếu thiết kế/dữ liệu cho phép, số đơn vị độc lập, phương pháp SE/cluster/trọng số. Nếu giả định yếu hoặc mẫu quá nhỏ, **không tạo CI mang vẻ chính xác giả**.

### Bước 9 — Kiểm phản bác và độ nhạy

Tiền xu hướng, placebo, negative control, nhóm donor thay thế có căn cứ, cú sốc trùng thời điểm, spillover, missing và độ ổn định theo đặc tính tiền kỳ.

### Bước 10 — Viết khuyến nghị có điều kiện

Ví dụ: “Trong nhóm hub đã triển khai và dưới giả định xu hướng song song có điều kiện theo nhu cầu nền, ước lượng ATT là **+10 đơn xác nhận/tuần/hub** trong bộ dữ liệu mô phỏng. Số này không chứng minh ảnh hưởng nhân quả trong hệ thống thực. Trước quyết định mở rộng cần kiểm dữ liệu vận hành, tác động lan truyền và khả năng áp dụng cho hub chưa triển khai.”

Không dùng cụm **“đã chứng minh tăng 10 đơn cho mọi hub”** từ một bài toán quan sát nhỏ.

## 19. Những sai lầm phổ biến và cách sửa

| Sai lầm | Vì sao sai? | Cách sửa |
|---|---|---|
| Treated có Y sau cao hơn control nên rollout “gây tăng” | Selection bias do mức nhu cầu khác nhau | Định nghĩa counterfactual và chọn controls hợp lệ |
| So trước–sau của treated rồi gọi ATT | Chứa cú sốc thời gian chung | Dùng đối chứng và giả định nhận dạng phù hợp |
| Dùng DiD gộp dù high/low có xu hướng nền khác | Cơ cấu nhóm làm vi phạm parallel trends gộp | Conditional DiD/standardization theo treated |
| Cân controls theo tỷ trọng của **control** khi muốn ATT | Sai quần thể của estimand | Cân theo phân phối `X` trong **treated** |
| Chọn biến để match từ tháng hậu kỳ | Biến có thể là mediator/collider | Chỉ dùng biến trước can thiệp, có logic nhân quả |
| Có 0 control high nhưng vẫn ước lượng ATT cho high | Không có overlap; ngoại suy không được hỗ trợ | Thu thêm controls hoặc thu hẹp estimand minh bạch |
| Trọng số lớn được xem là “nhiều quan sát hơn” | Không tạo đơn vị độc lập mới | Báo effective sample/độ tập trung và phương sai đúng |
| Exact match xong coi mọi confounding đã hết | Chỉ cân được các biến đã đo | Kiểm hidden bias, cơ chế chọn rollout |
| Không bác bỏ pretrend nên tuyên bố parallel trends đúng | Kiểm định có thể thiếu power | Xem quỹ đạo, bối cảnh và độ nhạy |
| Dùng control chịu spillover | Kết quả đối chứng bị điều trị gián tiếp | Xem interference và thay thiết kế |
| Gọi mọi điểm chưa rollout là đối chứng | Có điểm không đủ điều kiện hoặc đã anticipation | Xây tập eligibility và rollout thực tế |
| Không phân biệt ATT, ATC, ATE | Kết luận cho sai quần thể | Chốt estimand theo quyết định |
| Đổi trung bình hub sang trung bình khách mà giữ kết luận | Trọng số và đơn vị thay đổi | Định nghĩa lại outcome/estimand |
| Dùng CI hẹp để nói không có confounding | CI chỉ phản ánh bất định theo mô hình | Thảo luận giả định nhận dạng riêng |
| Có 12 hub nhưng coi mọi dòng tháng là iid | Bỏ tương quan trong hub | Dùng phân tích cụm/chuỗi phù hợp |
| Chỉ giữ hub hoạt động tốt tháng 9 | Chọn mẫu theo outcome | Điều kiện mẫu chốt trước, xử lý attrition |
| Dùng `post-treatment` staffing làm control | Có thể chặn một phần tác động hoặc collider bias | Phân loại vai trò thời gian của biến |
| Tổng kết quả tăng ở treated = tăng ròng toàn thành phố | Có thể chỉ chuyển khách giữa hub | Đo spillover và tổng tác động thị trường |
| Dùng TWFE mặc định với rollout nhiều đợt | Hệ số khó diễn giải khi hiệu ứng không đồng nhất | Chọn nhóm chưa điều trị hợp lệ, ước lượng cohort-time |
| Chạy nhiều tổ hợp rồi chỉ báo số đẹp | Nghiên cứu bị chọn hậu nghiệm | Chốt kế hoạch và báo độ nhạy |
| “Không thể ngẫu nhiên” nên “không thể nói gì” | Vẫn có thể mô tả và thiết kế nhận dạng có giả định | Tách mô tả, giả định và phạm vi suy luận |

## 20. Bài tập thực hành

### Đề bài

Dùng **bộ dữ liệu mô phỏng 12 hub** tại mục 6 và các quy tắc của bài; không cần lấy thêm file. Đây là dữ liệu học tập với treatment tại 01/09/2026.

1. Viết một câu hỏi nhân quả gồm **đơn vị, treatment, control, outcome, thời gian và quần thể**.
2. Định nghĩa `Y_i(1)`, `Y_i(0)` ở tháng 9 và giải thích tại sao mỗi hub thiếu một kết quả phản thực tế.
3. Phân biệt **ATT** với **ATE/ATC**. Với câu hỏi “chính sách tác động thế nào lên những hub đã được triển khai?”, nên chọn đại lượng nào?
4. Nếu muốn **mở rộng sang những hub chưa triển khai**, vì sao ATT chưa chắc là đại lượng chính cho quyết định mới?
5. Tính trung bình outcome tháng 9 của treated và control; tính chênh lệch gộp. Có được gọi đây là tác động không?
6. Tính trung bình outcome tháng 8 của hai nhóm và mức tăng trước–sau của riêng treated.
7. Tính DiD gộp Aug→Sep, giải thích vì sao kết quả **13** vẫn không phải ATT **10** trong cấu trúc dữ liệu.
8. Tính thay đổi Aug→Sep trong high treated, high control, low treated và low control.
9. Dùng cơ cấu **4 high và 2 low trong treated**, tính mức tăng phản thực tế và conditional ATT.
10. Tính trọng số control high/low để cơ cấu controls sau cân giống treated. Trọng số thuộc về **control** hay **treated** trong phép ATT chuẩn hóa?
11. Kiểm trung bình `pre_aug` sau cân của controls và so với treated; có bảo đảm tất cả confounder đã cân bằng không?
12. Tính propensity `e(high)`, `e(low)` từ bảng mẫu và đối chiếu odds trọng số `e/(1−e)`.
13. Giả sử không có **control high** nhưng vẫn có treated high. Điều kiện nào hỏng và có thể làm gì thay vì ngoại suy im lặng?
14. Từ dữ liệu tháng 7/8, tính placebo DiD **gộp** và **có cân nhóm**. Placebo bằng 0 có chứng minh chắc parallel trends tháng 9 không?
15. Đề xuất bốn **biến tiền can thiệp** đáng thu thập thêm để chọn đối chứng; nêu một **biến hậu can thiệp không nên đưa vào match**.
16. Nếu khách chuyển đơn từ control sang treated sau rollout, ATT đo tại từng hub có bị sai lệch như thế nào so với mục tiêu tăng ròng toàn hệ thống?
17. Nếu mọi hub rollout vào ngày khác nhau, tại sao không còn đủ dùng một cột `treated` cố định và một kỳ pre/post?
18. Khi nào hợp lý thử **matching/weighting**, **DiD**, **synthetic control** hoặc **RD**? Nêu giả định chủ đạo của từng phương pháp.
19. Vì sao không nên báo p-value nhân quả đáng tin từ đúng 12 hub này nếu chưa có thiết kế suy luận và cách tính phụ thuộc?
20. Viết kết luận 4–6 câu về ATT mô phỏng, gồm **ước lượng, điều kiện nhận dạng, giới hạn không quan sát, rủi ro spillover và việc cần làm trước rollout thực**.

### Gợi ý tự đối chiếu

1. Ví dụ: “Trong các hub đủ điều kiện đã bật nhắc xác nhận từ 01/09/2026, rollout làm số đơn xác nhận bình quân/tuần/hub trong tháng 9 thay đổi bao nhiêu so với nếu các hub đó không bật tính năng?”
2. `Y_i(1)` là outcome nếu triển khai; `Y_i(0)` nếu không. Một hub tháng 9 chỉ ở một trạng thái nên không quan sát trực tiếp hiệu ứng riêng.
3. **ATT** là trung bình hiệu ứng ở hub `D=1`; ATE trên quần thể đích; ATC ở hub `D=0`. Nên dùng **ATT**.
4. Các hub chưa triển khai có thể khác về năng lực, nhu cầu và hiệu ứng. Quyết định mở rộng quan tâm **ATC** hoặc ATE ở quần thể triển khai, cần dữ liệu/giả định bổ sung.
5. Treated `692/6≈115.33`, control `484/6≈80.67`, chênh `≈34.67`. Không phải ATT vì khác cơ cấu high/low trước can thiệp.
6. Treated tháng 8 `560/6≈93.33`, control `430/6≈71.67`; tăng treated `115.33−93.33=22`.
7. Control tăng `80.67−71.67=9`; DiD gộp `22−9=13`. Treated có nhiều high, xu hướng tăng tự nhiên high lớn hơn low.
8. High treated `+25`, high control `+15`, low treated `+16`, low control `+6` đơn/tuần/hub.
9. Tăng phản thực tế `(4/6)×15+(2/6)×6=12`; tăng treated `22`; ATT `22−12=10`.
10. Control high `(4/6)/(2/6)=2`; control low `(2/6)/(4/6)=0.5`. Treated được lấy theo cơ cấu nguyên, các weights này đặt cho **controls**.
11. Trung bình weighted control Aug `(4×115+2×50)/6≈93.33`, bằng treated Aug; chỉ chứng minh balance của đại lượng đang kiểm trong bộ mô phỏng, không loại ẩn confounding.
12. `e(high)=4/6=2/3`, `e(low)=2/6=1/3`. Odds high `2`, low `0.5`.
13. **Positivity/overlap** hỏng ở high; có thể thu thêm controls high, đổi thiết kế hoặc công khai thu hẹp estimand, không giả vờ nhận dạng ATT toàn treated.
14. Treated tiền kỳ tăng `(4/6)×7+(2/6)×3=5.667`; control gộp tăng `(2/6)×7+(4/6)×3=4.333`; placebo gộp `1.333`; sau cân placebo **0**. Không chứng minh phản thực tế tháng 9.
15. Ví dụ: số đơn/lượt trước rollout, năng lực nhân sự, giá/cơ cấu thiết bị, khu vực, lịch sử thiếu hàng, tỷ lệ khách mới. **Không match trên lượt mở thông báo tháng 9** hoặc nhân viên được tăng sau rollout.
16. Control có thể mất khách, treated có thể nhận đơn dịch chuyển; DiD giữa hub có thể **phóng đại số đơn mới ròng** toàn hệ thống. Cần xem can thiệp gián tiếp và estimand thị trường.
17. Treatment là hàm của **hub và thời gian**; need đúng ngày bắt đầu, not-yet-treated, không dùng already-treated làm control máy móc, xử lý hiệu ứng dị biệt theo cohort.
18. Matching/weighting khi có nhiều confounder tiền kỳ đo được và overlap; DiD khi có pre/post và parallel trends; synthetic control khi ít treated và chuỗi tiền kỳ dài/donor phù hợp; RD khi rollout theo cutoff không bị thao túng và giả định liên tục.
19. Chỉ 12 hub, hai control high; không có cấu trúc lỗi, sampling frame, cách cluster hay kiểm tra giả định đủ. SE/CI không tự giải quyết confounding và có thể không tin cậy với ít cụm.
20. Ví dụ: “Trong 12 hub giả định, chênh lệch tháng 9 giữa treated/control là 34,67 nhưng không thể xem là nhân quả. Dùng nhóm nhu cầu nền và giả định conditional parallel trends, ATT tháng 9 được ước lượng là +10 đơn xác nhận/tuần/hub. Giả định về Y(0) không được quan sát trực tiếp, kiểm tiền xu hướng không đủ chứng minh, và spillover có thể làm sai tác động ròng. Cần thu thêm tiền kỳ, cơ chế chọn rollout, kiểm đối chứng chịu ảnh hưởng, dữ liệu nguồn và phương pháp suy luận theo hub trước khi quyết định mở rộng.”

## 21. Checklist trước khi công bố nghiên cứu nhân quả không ngẫu nhiên

- [ ] Câu hỏi kinh doanh đã được viết lại thành **câu hỏi can thiệp và phản thực tế** rõ ràng.
- [ ] Có định nghĩa treatment, control, đơn vị, ngày rollout, outcome, horizon và tập đủ điều kiện.
- [ ] Đã chọn **ATE, ATT, ATC** hoặc estimand khác trước khi xem kết quả.
- [ ] Không suy nhân quả từ chênh lệch hậu kỳ hoặc thay đổi trước–sau đơn thuần.
- [ ] Có giải thích bằng nghiệp vụ **vì sao những đơn vị nhận rollout trước**.
- [ ] Nhóm controls **có khả năng nhận chính sách**, đo bằng cùng data contract, không chịu can thiệp trực tiếp.
- [ ] Đã xem rủi ro **spillover**, di chuyển khách và anticipation.
- [ ] Biến để matching/weighting là **tiền can thiệp**, không là mediator/collider hậu kỳ.
- [ ] Có **overlap/positivity** theo các đặc điểm quan trọng; không ngoại suy im lặng ngoài vùng hỗ trợ.
- [ ] Nếu nhắm ATT, đối chứng được chuẩn hóa theo **phân phối treated**, không tùy tiện chọn trọng số.
- [ ] Đã kiểm **balance theo mức, phân phối và tiền xu hướng**, không chỉ một p-value.
- [ ] Conditional parallel trends hoặc conditional exchangeability được **nêu rõ và biện minh**, không tuyên bố đã chứng minh từ dữ liệu.
- [ ] Các cú sốc khác biệt theo nhóm và theo thời gian được nhận diện, đặc biệt giá, chiến dịch và năng lực.
- [ ] Có quy tắc xử lý hub đóng/mở, dữ liệu mất và thay đổi định nghĩa chỉ số.
- [ ] Không nhầm trung bình **per hub** với trung bình **per customer** hoặc tác động ròng cả thị trường.
- [ ] Với rollout nhiều thời điểm, đã chọn nhóm đối chứng đúng **cohort/time**, không tự dùng TWFE cổ điển không xem dị biệt hiệu ứng.
- [ ] Sai số chuẩn/khoảng tin cậy xét **đơn vị lấy mẫu, cụm và số lượng hub thực tế**.
- [ ] Không dùng CI hẹp để thay bằng chứng về giả định không confounding.
- [ ] Có ít nhất một phân tích **placebo/negative control/sensitivity** phù hợp khi dữ liệu cho phép.
- [ ] Các thiết kế/loại trừ/metric chính được đặt trước hoặc ghi rõ thăm dò.
- [ ] Kết luận tách **quan sát**, **ước lượng phụ thuộc giả định**, **giới hạn** và **hành động cần xác minh**.
- [ ] Số liệu minh họa chỉ được dùng để học phương pháp, **không được báo như kết quả rollout thật**.

**Ghi nhớ:** khi không thể ngẫu nhiên hóa, bước khó nhất không phải chạy một hàm thống kê mà là **xác định điều gì cần ước lượng và vì sao nhóm so sánh phản ánh điều sẽ xảy ra với nhóm can thiệp nếu không có chính sách**. Chênh lệch sau kỳ, thay đổi trước–sau và DiD gộp có thể cùng cho những con số khác nhau. Việc xác định **ATT/ATE/ATC**, chọn nhóm có **overlap**, cân bằng đặc điểm tiền can thiệp và nêu rõ **conditional parallel trends hoặc điều kiện nhận dạng khác** mới cho phép diễn giải ước lượng như tác động **có điều kiện trên giả định**, đồng thời giữ trung thực về điều chưa thể biết từ dữ liệu quan sát.
