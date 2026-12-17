# Kết hợp dự báo với kịch bản và hiểu biết nghiệp vụ

Một mô hình thống kê dự báo **4.300 yêu cầu dịch vụ trong bốn tuần tới**. Bộ phận khách hàng doanh nghiệp thông báo một khách hàng lớn sắp triển khai, có khả năng tăng thêm lượng yêu cầu; Marketing đang cân nhắc chiến dịch; đội vận hành cảnh báo rủi ro thiếu công suất khi có sự cố. Có nên lấy 4.300 cộng tất cả “dự báo tăng thêm” rồi chuyển thành lịch nhân sự không?

**Không nên.** Mô hình có thể đã phản ánh một phần tác động từ khách hàng mới hoặc chiến dịch trong dữ liệu cũ; lịch triển khai có thể chậm; một chiến dịch chưa được duyệt có thể không xảy ra; sự cố làm **giảm công suất tiếp nhận hoặc xử lý** chứ không tự động làm **nhu cầu** biến mất. Ngay cả khi dự báo demand đúng, **backlog** vẫn phụ thuộc vào thời điểm yêu cầu đến và công suất sẵn có. Phần nghiệp vụ hữu ích nhất không phải một con số “cộng tay” không kiểm chứng, mà là những **giả định có nguồn, người sở hữu, thời hạn hiệu lực, khả năng xảy ra, ràng buộc và hành động tương ứng**.

Trong chương **Dự báo** thuộc module **DATA_ANALYTICS**, bài này hướng dẫn biến câu hỏi kinh doanh thành phương án phân tích: **chốt target và mô hình nền → thu thập tri thức nghiệp vụ → xây cây driver → định nghĩa kịch bản thấp/cơ sở/cao và phụ thuộc giữa các biến → tính kết quả hoạt động và kinh tế cho từng kịch bản → kiểm tra tính nhất quán, độ nhạy, dữ liệu và độ bất định → quyết định có điều kiện → theo dõi sai số và cập nhật giả định**. Python/pandas và SQL minh họa cách tạo, lưu, đối soát và tái lập kết quả.

Bộ dữ liệu xuyên suốt là **giả định cho mục đích học tập**, không phải số liệu thực của doanh nghiệp nào. Tại **15/12/2026 08:00, giờ Việt Nam**, một đơn vị dịch vụ có forecast demand bốn tuần **21/12/2026–17/01/2027** với mức gốc **1.000, 1.050, 1.100, 1.150 yêu cầu/tuần**, tổng **4.300**; công suất hiệu dụng kế hoạch **1.000, 1.080, 1.080, 1.120 lượt xử lý/tuần**, tổng **4.280**, và backlog mở kỳ **80 việc**. Một khách hàng ký hợp đồng được giả định tăng **80 việc ở tuần 3 và 100 việc ở tuần 4** nếu triển khai đúng lịch. Chiến dịch chưa duyệt và sự cố chưa xảy ra **không được tự coi là kết quả chắc chắn**. Bài dùng các điều kiện này để xây ba kịch bản, không nhập lẫn với bất kỳ bộ số học tập khác.

> **Nguyên tắc trung tâm:** **Forecast** mô tả một ước lượng có điều kiện dựa trên thông tin hiện có; **scenario** mô tả một thế giới giả định có driver và ràng buộc cụ thể; **business judgement** giúp điều chỉnh input/giả định khi có bằng chứng và trách nhiệm giải trình; **causal effect** đòi hỏi thiết kế nhận dạng riêng. Không gọi ba kịch bản thấp/cơ sở/cao là khoảng tin cậy 95%, cũng không gắn xác suất chính xác cho chúng nếu chưa có phương pháp hiệu chỉnh.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt dự báo **mô hình gốc**, **dự báo đã điều chỉnh nghiệp vụ**, **kịch bản giả định**, **stress test** và **ước lượng tác động nhân quả**.
2. Chốt **forecast target**, grain, forecast origin, horizon, units, region/segment và thời điểm dữ liệu sẵn có.
3. Thu thập tín hiệu nghiệp vụ từ Sales, Marketing, Operations, Finance, Product và Support dưới dạng **driver có nguồn và trạng thái**.
4. Phát hiện **double counting** khi một sự kiện đã có trong forecast hoặc trong một driver khác.
5. Xây **cây driver** từ nhu cầu cơ sở, tăng trưởng thị trường, triển khai khách hàng, campaign và conversion đến accepted requests.
6. Phân biệt driver **phía cầu** với ràng buộc **phía cung/công suất** và ảnh hưởng do measurement.
7. Tạo kịch bản **low/base/high** có giả định đồng bộ, không chỉ nhân ngẫu nhiên mọi input ±10%.
8. Tính forecast base đã điều chỉnh **4.480**, high **5.030**, low **3.870** yêu cầu và phân rã mức thay đổi.
9. Mô phỏng backlog theo công suất và kiểm tra phương trình bảo toàn cho từng tuần.
10. Giải thích vì sao thiếu công suất làm tăng backlog **không nhất thiết** làm giảm demand thật.
11. So phương án thêm công suất +100 slots ở tuần 3 và +100 slots ở tuần 4, phân biệt backlog giảm với **doanh thu tăng thêm**.
12. Tính chi phí biên/việc xử lý sớm và nhận biết giới hạn của ROI giả định.
13. Hiểu cách trọng số kịch bản chủ quan khác xác suất đã calibration; vì sao tính backlog từ **input trung bình** có thể khác **trung bình backlog kịch bản**.
14. Đọc tornado/sensitivity theo driver, kiểm tra nonlinearities, correlation và tail risks.
15. Thiết kế lịch **as-of**, phiên bản forecast, người duyệt overlay và ngày hết hiệu lực để audit.
16. Đánh giá **forecast with/without judgement** bằng rolling-origin backtest, tránh hindsight leakage.
17. Viết Python/pandas mô phỏng ba kịch bản, tính risk metrics và so phương án công suất.
18. Viết SQL liên kết model forecast với bảng business assumptions **theo khóa và phiên bản**, không nhân dòng.
19. Đặt guardrails về SLA, backlog aging, chi phí, nguồn lực, đạo đức sử dụng dữ liệu và rủi ro dữ liệu.
20. Viết memo đề xuất **hành động có điều kiện, trigger và owner**, thay vì chỉ trình bày một số forecast đơn lẻ.

## 2. Vì sao mô hình thống kê chưa phải câu trả lời cuối cùng?

Mô hình là bản tóm tắt những quy luật học được từ dữ liệu đã biết. Nó có thể dự báo tốt khi các quy luật ổn định nhưng chưa nắm hết:

- **Hợp đồng vừa ký** nhưng doanh thu hoặc nhu cầu chưa phát sinh trong lịch sử.
- **Chính sách mới** sẽ có hiệu lực sau forecast origin.
- **Chiến dịch** chưa từng chạy hoặc có nhắm mục tiêu khác quá khứ.
- **Thay đổi năng lực phục vụ**, giờ mở cửa hoặc quy trình tiếp nhận.
- **Biến cố đột xuất** như lỗi hệ thống, đứt nguồn cung, nghỉ việc hoặc thời tiết cực đoan.
- **Người trong nghiệp vụ** biết về khả năng trì hoãn triển khai, ràng buộc hợp đồng hoặc các quyết định chưa được phê duyệt.

Nhưng hiểu biết nghiệp vụ cũng có thể gây **thiên lệch**: Sales đánh giá quá cao deal, Marketing đánh giá quá cao lift, Operations thêm buffer quá lớn, lãnh đạo muốn con số “hợp ngân sách”. **Một lời dự đoán có uy tín không tự là dữ liệu quan sát hoặc tác động nhân quả.**

Kết hợp tốt nghĩa là **giữ baseline như một mốc đối chiếu**, ghi driver business theo phiên bản, tính nhiều kịch bản và đánh giá về sau **overlay đã giúp hay làm xấu dự báo**.

## 3. Bốn sản phẩm phân tích phải đặt tên khác nhau

| Sản phẩm | Nó trả lời gì? | Cách ghi nhãn |
| --- | --- | --- |
| **Model-only forecast** | Mô hình từ dữ liệu cũ dự báo bao nhiêu, chưa thêm overlay mới? | `forecast_model_only` |
| **Business-adjusted base** | Nếu các giả định cơ sở được chấp thuận/hiện thực thì nhu cầu bao nhiêu? | `scenario_base_adjusted` |
| **Alternative/stress scenarios** | Nếu driver khác hoặc có rủi ro bất lợi, hệ thống ra sao? | `scenario_low`, `scenario_high`, `stress_*` |
| **Causal effect estimate** | Sự kiện/can thiệp gây ra bao nhiêu thay đổi so với không can thiệp? | `incremental_effect` cùng design/CI |

**Không** đổi tên business-adjusted forecast thành “ground truth”. Sau kỳ dự báo, chỉ **actual đã trưởng thành và cùng định nghĩa metric** mới dùng để tính accuracy. Với nhiều kịch bản, nếu thực tế không thuộc kịch bản nào, cập nhật **cây driver**, không ép số actual về kịch bản gần nhất.

## 4. Hợp đồng dữ liệu và mốc thời gian của tình huống

| Thuộc tính | Quy ước được khóa |
| --- | --- |
| **Dịch vụ** | S, một loại yêu cầu dịch vụ giả định. |
| **Target demand** | **Distinct accepted requests** tại ngày tiếp nhận; fixture giả định mỗi request = một việc cần hoàn tất. |
| **Time grain forecast** | Một **tuần lịch địa phương (Thứ Hai–Chủ nhật)**, 4 tuần liên tiếp. |
| **Forecast origin** | **15/12/2026 08:00+07**, không xem dữ liệu sau mốc này là đã biết. |
| **Time zone** | `Asia/Ho_Chi_Minh` (UTC+07:00). |
| **W1** | `[2026-12-21, 2026-12-28)`, 21–27/12/2026. |
| **W2** | `[2026-12-28, 2027-01-04)`, 28/12–03/01/2027. |
| **W3** | `[2027-01-04, 2027-01-11)`, 04–10/01/2027. |
| **W4** | `[2027-01-11, 2027-01-18)`, 11–17/01/2027. |
| **Opening backlog** | **80 việc**, tồn ở thời điểm bắt đầu W1, giả định đã được đo đúng. |
| **Effective capacity** | Lượt xử lý hoàn tất tối đa/tuần, đã trừ downtime và nghỉ theo giả định. |
| **Queue discipline** | Mỗi yêu cầu cần một slot, FIFO, làm hết khả năng khi có việc, không hủy, không rework. |
| **Goal** | Phân ca để kiểm soát backlog/SLA và tránh chi phí năng lực thừa. |
| **Actuals** | Chưa có actual bốn tuần tại origin; mọi demand/scenario dưới đây là **dự báo/giả định**. |

**Không nói “tháng 1” khi thực ra target có cả cuối tháng 12.** Bốn tuần này không phải tháng lịch hay một quý; khi Finance cần hạch toán theo tháng, phải tách đúng ngày target theo tháng và đối soát chuyển kỳ.

### 4.1. Giới hạn của dữ liệu đầu vào

Trong fixture, các forecast model-only đã được **cung cấp như đầu ra mô hình có sẵn**; bài không huấn luyện lại mô hình và không tự nhận chúng đã đạt một ngưỡng accuracy. Khi làm thật, cần kiểm tra **dữ liệu lúc origin, lịch sự kiện, target definition, forecast error theo lead và đối tượng quyết định** trước khi dùng.

## 5. Mức dự báo gốc và công suất kế hoạch

Mô hình hiện tại cho demand từng tuần theo hai vùng không chồng lấn:

| Tuần | Bắc: model-only | Nam: model-only | Tổng demand model-only | Effective capacity kế hoạch |
| --- | ---: | ---: | ---: | ---: |
| **W1** | 600 | 400 | **1.000** | **1.000** |
| **W2** | 630 | 420 | **1.050** | **1.080** |
| **W3** | 660 | 440 | **1.100** | **1.080** |
| **W4** | 690 | 460 | **1.150** | **1.120** |
| **Tổng** | **2.580** | **1.720** | **4.300** | **4.280** |

Hai vùng chỉ được cộng vì trong fixture mỗi request thuộc **đúng một vùng**. `Bắc + Nam = công ty` cho từng tuần và toàn kỳ; khi thực tế một request đổi vùng, phải khóa **region at acceptance** hoặc quy tắc attribution nhất quán.

Tổng demand model-only:

\[
1000+1050+1100+1150=\boxed{4300\text{ requests}}.
\]

Tổng effective capacity:

\[
1000+1080+1080+1120=\boxed{4280\text{ slots}}.
\]

Với backlog mở kỳ **80**, nếu demand đúng bằng model-only và không có idle thì backlog cuối:

\[
80+4300-4280=\boxed{100\text{ việc}}.
\]

Đây mới là **mốc model reference**; chưa thêm thông tin về khách hàng dự kiến triển khai.

## 6. Thu thập hiểu biết nghiệp vụ dưới dạng driver

Một cuộc họp “mọi người dự đoán bao nhiêu?” dễ dẫn đến một tổng cộng tay không có owner. Hãy hỏi:

1. **Sự kiện gì** sẽ thay đổi nhu cầu/công suất?
2. **Đã quyết định, đã ký hay mới đang đề xuất?**
3. **Có hiệu lực ở đâu, khi nào, với nhóm nào?**
4. **Mức ảnh hưởng đo bằng metric/đơn vị nào, từ nguồn nào?**
5. **Forecast nền đã tính một phần ảnh hưởng này chưa?**
6. **Nếu giả định sai**, biểu hiện đầu tiên ở dữ liệu nào và hành động có thể đảo ngược ra sao?

| Driver | Owner/ngồn minh họa | Trạng thái tại origin | Tác động được phép đưa vào |
| --- | --- | --- | --- |
| **Khách hàng doanh nghiệp triển khai** | Account Management, hợp đồng và kế hoạch onboarding | **Đã ký; lịch có thể trễ** | Nếu đúng lịch, **+80 W3, +100 W4**, chỉ với phần **chưa có trong baseline**. |
| **Chiến dịch marketing** | Marketing, proposal + lịch media | **Chưa duyệt** | **Chỉ trong high scenario**, giả định **+120 W3**; chưa coi là uplift nhân quả. |
| **Demand mix từ thị trường** | Analyst, mô hình và thị trường | Bất định | **−10% baseline** trong low; **+10% baseline** trong high. |
| **Sự cố năng lực** | Operations/SRE, risk register | **Chưa xảy ra** | **Chỉ high stress:** **−100 effective slots W3**, không trừ khỏi demand. |
| **Lịch capacity chuẩn** | Operations planning | Planned, subject to staffing constraints | **1.000/1.080/1.080/1.120** slots, không tự nhân thêm do campaign. |

**Không đưa tri thức của tương lai vào forecast origin:** nếu ngày 28/12 một khách thông báo lùi launch, bản forecast phát hành 15/12 **không được sửa quá khứ** để tỏ ra đã biết. Phát hành vintage mới và ghi lý do update.

## 7. Cây driver: tách nguyên nhân, phạm vi và chỉ số

~~~text
                              Total accepted demand
                                       │
                   ┌───────────────────┴───────────────────┐
                   │                                       │
         Model-only baseline                     Business overlay
       4 tuần, Bắc + Nam                         theo điều kiện
                   │                                       │
         ┌─────────┴─────────┐                ┌────────────┼────────────┐
         │                   │                │            │            │
     Week profile        Market mix       Signed launch  Campaign   Other drivers
     /seasonality        uncertainty      W3/W4 only    W3 only    if verified
         │                   │                │            │
         └───────────────────┴────────────────┴────────────┘
                                       │
                               Scenario demand
                                       │
                    Planned capacity ± incident shocks
                                       │
                                 Queue + backlog
                                       │
                              Staffing / SLA / cost
~~~

**Cây driver không chứng minh quan hệ nhân quả.** Nó là hợp đồng **phân rã giả định** để mọi bên biết con số nào đến từ model, con số nào từ hợp đồng, và yếu tố nào chỉ là rủi ro chưa xảy ra.

### 7.1. Công thức tổng quát dùng trong fixture

Với tuần \(w\) và kịch bản \(s\):

\[
\boxed{
D_{s,w}
=D^{\mathrm{model}}_w\,m_s
+L_{s,w}+M_{s,w},
}
\]

trong đó:

- \(m_s\): hệ số thị trường so baseline, giả định **0,9 / 1,0 / 1,1**.
- \(L_{s,w}\): nhu cầu bổ sung của khách đã ký, **nếu triển khai đúng lịch**.
- \(M_{s,w}\): số request tăng thêm giả định từ chiến dịch **nếu được duyệt**, chỉ trong high.

Effective capacity:

\[
\boxed{
K_{s,w}=K_w^{\mathrm{plan}}-\mathrm{Loss}_{s,w}
+\mathrm{ExtraCapacity}_{s,w}.
}
\]

Trong bài, **model baseline chưa chứa account launch này và chưa chứa campaign W3**. Đây là giả định **bắt buộc** để các phép cộng không double count. Khi làm thực tế, cần kiểm chứng qua tính năng mô hình, dữ liệu training và business event ledger.

## 8. Ba kịch bản là ba tập giả định, không phải ba mức làm tròn

**Low — nhu cầu yếu, triển khai khách hàng bị lùi:**

- Demand nền chỉ bằng **90%** model ở mỗi tuần.
- Account launch **chưa diễn ra trong W1–W4**, overlay = 0.
- Campaign không được duyệt, overlay = 0.
- Capacity giữ kế hoạch; không xảy ra outage.

**Base — khách đã ký triển khai đúng lịch:**

- Demand nền bằng model-only **100%**.
- Launch thêm **+80 W3, +100 W4**.
- Campaign chưa được duyệt nên **không cộng +120**.
- Capacity theo kế hoạch, chưa có sự cố.

**High/stress — demand tăng mạnh đồng thời năng lực bị gián đoạn:**

- Demand nền **110%** model ở cả bốn tuần.
- Launch đúng lịch thêm **+80 W3, +100 W4**.
- Giả định campaign được duyệt và tạo thêm **+120 W3** (chưa có causal evidence).
- Giả định outage làm giảm **100 slots hiệu dụng ở W3**.

**Lưu ý:** “high” ở đây nghĩa là **áp lực vận hành cao**, không phải kịch bản doanh thu tốt nhất. Nó có **demand cao hơn và capacity thấp hơn** cùng lúc; dùng tên `high_stress` trong code để không hiểu nhầm.

## 9. Tính demand từng tuần cho ba kịch bản

| Tuần | Model-only | Low \(0,9\times\)model | Base: model + launch | High: \(1,1\times\)model + launch + campaign |
| --- | ---: | ---: | ---: | ---: |
| **W1** | 1.000 | **900** | **1.000** | **1.100** |
| **W2** | 1.050 | **945** | **1.050** | **1.155** |
| **W3** | 1.100 | **990** | **1.180** | **1.410** |
| **W4** | 1.150 | **1.035** | **1.250** | **1.365** |
| **Tổng** | **4.300** | **3.870** | **4.480** | **5.030** |

Các phép tính nổi bật:

\[
\mathrm{BaseDemand}=4300+80+100
=\boxed{4480}.
\]

\[
\begin{aligned}
\mathrm{HighDemand}
&=1{,}1(4300)+80+100+120\\
&=4730+180+120
=\boxed{5030}.
\end{aligned}
\]

\[
\mathrm{LowDemand}=0{,}9(4300)
=\boxed{3870}.
\]

Từ baseline mô hình 4.300, kịch bản base tăng **180** (≈4,19% model-only). High cao hơn base **550** yêu cầu, nhưng **không phải 550 yêu cầu do marketing**: phần này gồm baseline-market tăng **430** so 100%, campaign giả định **120**, còn launch +180 có ở cả base và high.

### 9.1. Không nhầm phần cộng với hiệu ứng nhân quả

Với tình huống thật, `campaign_incremental_requests = 120` chỉ nên dùng khi đã **có giả định được phê duyệt và nguồn ước lượng**; nếu chỉ là dự đoán của marketer, giữ nó trong **stress scenario** và dán nhãn chưa kiểm chứng. Khi nghiên cứu tác động chiến dịch, cần control/experiment hoặc thiết kế suy luận rõ, không lấy “observed sau chiến dịch − forecast” làm sự thật nhân quả.

## 10. Kịch bản demand và kịch bản capacity là hai chiều khác nhau

| Tuần | Planned capacity | Low capacity | Base capacity | High stress capacity |
| --- | ---: | ---: | ---: | ---: |
| **W1** | **1.000** | **1.000** | **1.000** | **1.000** |
| **W2** | **1.080** | **1.080** | **1.080** | **1.080** |
| **W3** | **1.080** | **1.080** | **1.080** | **980** |
| **W4** | **1.120** | **1.120** | **1.120** | **1.120** |
| **Tổng** | **4.280** | **4.280** | **4.280** | **4.180** |

Trong high, outage được giả định giảm **100 slots xử lý**, nên:

\[
4280-100=\boxed{4180\text{ slots}}.
\]

**Không trừ 100 slots khỏi demand.** Khách có thể vẫn cần dịch vụ nhưng không được xử lý ngay; hàng đợi tăng. Nếu thực tế outage chặn cả việc **gửi request**, accepted requests quan sát có thể giảm dù latent demand không giảm. Khi đó phải xây **hai hệ thống đo**: demand latent/attempts và accepted/completions, kèm giả định censoring.

## 11. Từ dự báo demand tới backlog theo công thức bảo toàn

Ký hiệu:

- \(B_{w-1}\): backlog đầu tuần \(w\).
- \(D_w\): demand mới được chấp nhận trong tuần.
- \(K_w\): effective processing capacity.
- \(X_w\): số việc hoàn tất.
- \(C_w\): số việc hủy hợp lệ (fixture **0**).
- \(B_w\): backlog cuối tuần.

Phương trình:

\[
\boxed{B_w=B_{w-1}+D_w-X_w-C_w.}
\]

Với giả định mọi việc như nhau và đội làm hết khả năng khi có việc:

\[
\boxed{X_w=\min(B_{w-1}+D_w,K_w),}
\]

\[
\boxed{B_w=\max(0,B_{w-1}+D_w-K_w),}
\]

\[
\boxed{I_w=K_w-X_w,}
\]

trong đó \(I_w\) là **slots chưa sử dụng**. Backlog là **stock**, không cộng backlog từng tuần để nói “đã phát sinh X việc”; demand, capacity, completed và idle mới là các flow/công suất theo kỳ.

**Điểm quan trọng:** có thể có backlog **0** đồng thời idle **dương** khi demand thấp; và có thể có backlog cao dù tổng capacity cả kỳ gần tổng demand, vì capacity xuất hiện không đúng lúc.

## 12. Chạy queue cho model-only reference

Với backlog mở đầu **80**:

| Tuần | B đầu | Model-only demand | Capacity | Completed | B cuối |
| --- | ---: | ---: | ---: | ---: | ---: |
| W1 | 80 | 1.000 | 1.000 | 1.000 | **80** |
| W2 | 80 | 1.050 | 1.080 | 1.080 | **50** |
| W3 | 50 | 1.100 | 1.080 | 1.080 | **70** |
| W4 | 70 | 1.150 | 1.120 | 1.120 | **100** |

Tổng completed **4.280**, idle **0**, backlog cuối **100**:

\[
80+4300-4280=\boxed{100}.
\]

Vì model-only chưa xét launch theo giả định của bài, con số **100 không phải backlog chắc chắn** khi khách lớn bắt đầu dùng dịch vụ.

## 13. Kịch bản low: hết tồn nhưng còn công suất nhàn rỗi

| Tuần | Backlog đầu | Low demand | Capacity | Completed | Idle | Backlog cuối |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| W1 | 80 | **900** | 1.000 | **980** | **20** | **0** |
| W2 | 0 | **945** | 1.080 | **945** | **135** | **0** |
| W3 | 0 | **990** | 1.080 | **990** | **90** | **0** |
| W4 | 0 | **1.035** | 1.120 | **1.035** | **85** | **0** |
| **Tổng** | — | **3.870** | **4.280** | **3.950** | **330** | **0 cuối** |

Kiểm tra theo demand:

\[
80+3870-3950=\boxed{0\text{ backlog}}.
\]

Kiểm tra theo capacity:

\[
4280-3950=\boxed{330\text{ idle slots}}.
\]

Utilization hiệu dụng:

\[
3950/4280\approx\boxed{92{,}29\%}.
\]

Trong low, có thể **cắt công suất tùy biến/không kích hoạt nhân lực thời vụ**; nhưng nếu phải bảo vệ SLA hoặc duy trì năng lực dự phòng, idle không tự là “lãng phí có thể xóa”. Chi phí cố định và điều kiện hợp đồng của ca làm việc cần được xét.

## 14. Kịch bản base: launch đúng lịch làm tồn tăng

| Tuần | Backlog đầu | Base demand | Capacity | Completed | Idle | Backlog cuối |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| W1 | 80 | 1.000 | 1.000 | 1.000 | 0 | **80** |
| W2 | 80 | 1.050 | 1.080 | 1.080 | 0 | **50** |
| W3 | 50 | **1.180** | 1.080 | 1.080 | 0 | **150** |
| W4 | 150 | **1.250** | 1.120 | 1.120 | 0 | **280** |
| **Tổng** | — | **4.480** | **4.280** | **4.280** | **0** | **280 cuối** |

\[
80+4480-4280=\boxed{280}.
\]

**Ý nghĩa kinh doanh:** so model reference cuối kỳ **100**, chỉ thêm launch 80+100 có thể đẩy backlog base lên **280**, tức **+180**. Đó là hệ quả của queue assumptions; không kết luận backlog aged >48h hoặc p95 waiting time vì mô hình chỉ có số liệu theo **tuần**, chưa có timestamp từng yêu cầu.

## 15. Kịch bản high stress: nhu cầu cao cộng sự cố công suất

| Tuần | Backlog đầu | High demand | Capacity stress | Completed | Backlog cuối |
| --- | ---: | ---: | ---: | ---: | ---: |
| W1 | 80 | **1.100** | 1.000 | 1.000 | **180** |
| W2 | 180 | **1.155** | 1.080 | 1.080 | **255** |
| W3 | 255 | **1.410** | **980** | **980** | **685** |
| W4 | 685 | **1.365** | 1.120 | 1.120 | **930** |
| **Tổng** | — | **5.030** | **4.180** | **4.180** | **930 cuối** |

\[
80+5030-4180=\boxed{930}.
\]

So base:

- Demand tăng **550** requests do baseline +10% và campaign +120.
- Capacity giảm **100** slots do outage.
- Backlog cuối tăng **930−280=650**, đúng **550+100** khi cả hai kịch bản đều dùng hết capacity.

Về quản trị, đây là tình huống cần **contingency plan**, không phải một điểm dự báo có độ tin cậy thống kê đã biết. Không nói xác suất “đặc biệt high sẽ xảy ra” chỉ từ tên kịch bản.

## 16. So sánh kết quả của ba kịch bản

| Metric bốn tuần | Low | Base | High stress |
| --- | ---: | ---: | ---: |
| **Demand mới** | **3.870** | **4.480** | **5.030** |
| **Backlog mở** | 80 | 80 | 80 |
| **Capacity hiệu dụng** | **4.280** | **4.280** | **4.180** |
| **Completed** | **3.950** | **4.280** | **4.180** |
| **Idle** | **330** | **0** | **0** |
| **Ending backlog** | **0** | **280** | **930** |
| **Peak end-week backlog** | **0** | **280** | **930** |
| **Effective utilization** | **92,29%** | **100%** | **100%** |

**Không kết luận utilization 100% là tốt.** Trong base/high đội có thể luôn bận nhưng backlog tích lũy đáng kể; nhân viên quá tải có thể phát sinh rework hoặc lỗi chất lượng mà mô hình fixture chưa tính.

### 16.1. Hai phép đối soát bắt buộc

Từng scenario phải thỏa:

\[
\boxed{B_0+\sum_wD_w=\sum_wX_w+B_4+\sum_wC_w,}
\]

\[
\boxed{\sum_wK_w=\sum_wX_w+\sum_wI_w.}
\]

Low:

\[
80+3870=3950+0,\qquad4280=3950+330.
\]

Base:

\[
80+4480=4280+280,\qquad4280=4280+0.
\]

High:

\[
80+5030=4180+930,\qquad4180=4180+0.
\]

Nếu tổng không khớp, phải kiểm tra **missing event, double counting, đổi đơn vị, backlog đầu kỳ hoặc hủy/rework**. Không tạo mục “other adjustments” vô căn cứ chỉ để làm waterfall khớp.

## 17. Hành động A: thêm capacity W3 và W4

Đội vận hành có phương án thuê thêm **100 slots hiệu dụng vào W3** và **100 slots ở W4** (tổng **200**). Khi đó capacity base thành:

| Tuần | Capacity base | Capacity sau phương án A |
| --- | ---: | ---: |
| W1 | 1.000 | 1.000 |
| W2 | 1.080 | 1.080 |
| W3 | 1.080 | **1.180** |
| W4 | 1.120 | **1.220** |
| **Tổng** | **4.280** | **4.480** |

Giữ **base demand** [1.000, 1.050, 1.180, 1.250] và backlog đầu 80:

| Tuần | Backlog đầu | Demand | Capacity sau A | Completed | Backlog cuối |
| --- | ---: | ---: | ---: | ---: | ---: |
| W1 | 80 | 1.000 | 1.000 | 1.000 | **80** |
| W2 | 80 | 1.050 | 1.080 | 1.080 | **50** |
| W3 | 50 | 1.180 | **1.180** | **1.180** | **50** |
| W4 | 50 | 1.250 | **1.220** | **1.220** | **80** |

Kết quả **backlog base 280 →80** và **completed 4.280 →4.480**, tức thêm **200 việc hoàn tất trong chân trời**. **Không** nói thêm 200 khách mới hay doanh thu tăng tương ứng; 200 việc có thể chỉ được xử lý **sớm hơn kỳ sau**.

### 17.1. Tác dụng với high stress

Nếu high vừa mất 100 slots W3 vì outage vừa mua thêm 100 slots W3 và 100 W4, capacity W3 quay về 1.080, W4 tăng 1.220. Backlog cuối high giảm từ **930 xuống 730** — có cải thiện **200**, nhưng vẫn rất cao. **Phương án A không bảo đảm đáp ứng SLA trong mọi kịch bản.**

## 18. Chi phí phương án A và kinh tế của việc phục vụ sớm

Giả định một **nhân viên-ca thời vụ** cung cấp **20 slots hiệu dụng**, chi phí toàn phần **600.000 VND/ca**:

- W3 thêm 100 slots ⇒ **5 nhân viên-ca**.
- W4 thêm 100 slots ⇒ **5 nhân viên-ca**.
- Tổng **10 ca** ⇒ **200 slots**.

\[
\mathrm{Cost}_A=10\times600000=\boxed{6000000\text{ VND}}.
\]

Trong base, **200 completed tăng thêm** trong chân trời:

\[
\boxed{
\mathrm{CostPerAcceleratedCompletion}_{\mathrm{base}}
=6000000/200=30000\text{ VND/việc}.
}
\]

Trong **low**, backlog đã hết từ W1; việc cộng thêm slots W3/W4 không giúp hoàn tất thêm việc nào trong bốn tuần. Nếu vẫn mua, **6 triệu chi phí tăng** nhưng **0 việc hoàn tất tăng**, nên **cost per extra completion không xác định**, không ghi là 0 VND. Trong high, với queue assumptions, 200 slots tăng đều có việc để xử lý.

**Phải phân biệt:**

- *Accelerated completion*: hoàn tất sớm trong horizon so với phương án không mua.
- *Incremental completed lifetime jobs*: tăng số việc sẽ được hoàn tất **cuối cùng**, có thể thấp hơn nhiều.
- *Incremental revenue/contribution*: giá trị kinh tế thật sau chi phí, hủy, chất lượng và chiết khấu.

Không nhân 200 với giá bán để tuyên bố phương án tạo 200 đơn trả tiền tăng thêm.

## 19. Ngưỡng giá trị và rủi ro mua capacity thừa

Nếu — **chỉ nếu** — mỗi việc được hoàn tất sớm tạo **giá trị biên tăng thêm \(V\)** chưa gồm chi phí ca bổ sung, thì:

\[
\mathrm{NetValue}_A\approx n_{\mathrm{accelerated}}V-6000000.
\]

Trong base/high, \(n_{\mathrm{accelerated}}=200\), nên ngưỡng đơn giản:

\[
V_{\min}=6000000/200=\boxed{30000\text{ VND/việc}}.
\]

Nếu \(V<30000\) và không có lợi ích khác, phương án không hòa vốn theo giả định này; nếu \(V>30000\), **có thể** đáng cân nhắc, nhưng còn điều kiện staffing, chất lượng và tính nhân quả của giá trị tránh mất.

Trong low, mua thêm slots **không tạo thêm completed**; cần phương án **cancelable/flex capacity** hoặc **trigger trước hạn đặt ca**. Không nên mua chắc 200 slots chỉ vì muốn “an toàn” mà không định lượng chi phí của trường hợp demand thấp.

## 20. Gán trọng số kịch bản: chỉ khi hiểu ý nghĩa

Để minh họa **decision under uncertainty**, giả sử hội đồng kế hoạch đưa ra **trọng số chủ quan**:

| Kịch bản | Trọng số minh họa | Demand | Backlog cuối |
| --- | ---: | ---: | ---: |
| Low | **0,20** | 3.870 | 0 |
| Base | **0,60** | 4.480 | 280 |
| High stress | **0,20** | 5.030 | 930 |
| Tổng | **1,00** | — | — |

**Đây không phải xác suất đã calibration.** Trọng số chỉ hữu ích nếu được thảo luận như **giả định quyết định**; không tự gọi low/high là p10/p90 hoặc tuyên bố high có xác suất đúng 20%.

Trung bình có trọng số demand:

\[
\begin{aligned}
\overline D_{\mathrm{weighted}}
&=0{,}2(3870)+0{,}6(4480)+0{,}2(5030)\\
&=774+2688+1006=\boxed{4468}.
\end{aligned}
\]

Trung bình backlog **tính trên kết quả của mỗi kịch bản**:

\[
\begin{aligned}
\overline B_{\mathrm{weighted}}
&=0{,}2(0)+0{,}6(280)+0{,}2(930)\\
&=0+168+186=\boxed{354}.
\end{aligned}
\]

Tổng capacity trọng số:

\[
\overline K_{\mathrm{weighted}}
=0{,}2(4280)+0{,}6(4280)+0{,}2(4180)
=\boxed{4260}.
\]

Trung bình completed trọng số:

\[
0{,}2(3950)+0{,}6(4280)+0{,}2(4180)
=\boxed{4194}.
\]

Trung bình idle trọng số: \(0{,}2(330)=\boxed{66}\) slots. Đối soát **theo giá trị kỳ vọng với cùng bộ trọng số**:

\[
80+4468-4194=\boxed{354},
\]

\[
4260-4194=\boxed{66}.
\]

**Chỉ số weighted là phép tổng hợp của ba kết quả mô phỏng**, không phải dự báo xác suất được chứng minh; nếu trọng số thay đổi, các số này thay đổi theo.

## 21. Vì sao chạy queue trên demand trung bình không ra backlog trung bình?

Ở từng tuần, trung bình có trọng số của **demand** và **capacity** là:

| Tuần | Demand trung bình trọng số | Capacity trung bình trọng số |
| --- | ---: | ---: |
| W1 | **1.000** | **1.000** |
| W2 | **1.050** | **1.080** |
| W3 | **1.188** | **1.060** |
| W4 | **1.230** | **1.120** |

Nếu lấy chuỗi **input trung bình** làm một kịch bản giả rồi chạy queue \(B_0=80\):

- W1: backlog **80**.
- W2: backlog **50**.
- W3: \(50+1188-1060=\boxed{178}\).
- W4: \(178+1230-1120=\boxed{288}\).

**Kết quả 288 khác trung bình backlog kịch bản 354.**

\[
\boxed{
\mathrm{Queue}\bigl(\mathbb E[D],\mathbb E[K]\bigr)
\ne\mathbb E[\mathrm{Queue}(D,K)]
}
\]

trong tình huống này, vì queue có ngưỡng **`max(0, ...)`** và kịch bản low có **idle**: công suất dư trong low không thể chuyển trực tiếp sang high. Đây là một ví dụ **phi tuyến/Jensen-style effect** trong quyết định vận hành. Khi dùng scenario weights, phải tính **outcome từng kịch bản trước rồi mới tổng hợp**, không chỉ đưa average inputs vào simulation.

## 22. Tại sao không giả định mọi driver độc lập?

Một lỗi phổ biến là lấy mỗi driver thấp/base/cao rồi kết hợp ngẫu nhiên với xác suất độc lập:

- Khi demand tăng, Marketing có thể được duyệt thêm ngân sách; campaign và market uplift **có tương quan**.
- Khi demand cao, hệ thống có thể quá tải và **capacity effective giảm**, đặc biệt nếu có lỗi/rework.
- Khi launch khách hàng chậm, các việc onboarding khác cũng có thể chậm, tạo **cùng một common shock**.
- Khi có ngày nghỉ/giờ đóng, accepted requests có thể giảm nhưng latent demand **chuyển sang kỳ sau**.

Kịch bản high trong bài chủ động gộp **baseline +10%, launch đúng lịch, campaign +120 và capacity loss 100** thành một stress chain. Đây là **cấu hình rủi ro hợp lý để kiểm tra**, không có bằng chứng thống kê rằng bốn điều kiện sẽ cùng xảy ra hay độc lập.

**Nếu muốn phân bố xác suất thật**, có thể mô hình hóa **joint distribution** từ lịch sử, dependencies và expert elicitation được hiệu chỉnh, rồi dùng simulation để tìm distribution của backlog/cost. Ba kịch bản họp kế hoạch đơn thuần **không đủ** để suy ra p95.

## 23. Không double count: kiểm tra phần tăng nào baseline đã chứa

Ví dụ mẫu:

- Sales dự báo launch mang về **+180 requests** W3/W4.
- Mô hình có feature `signed_accounts_activating` trong data input, hoặc đã dùng business forecast với chính +180.
- Analyst **cộng tiếp +180** dưới nhãn manual adjustment.

Forecast bị đẩy thêm một lần mà **không có nhu cầu mới**.

Checklist chống double count:

1. Tài khoản/chiến dịch đó có trong dữ liệu huấn luyện hay input model chưa?
2. Model được fit trên **all customers** hay **same-store/continuing customers**?
3. Business driver là **gross new requests** hay **incremental over baseline**?
4. Driver từ Sales và Marketing có nói về **cùng một khách hoặc cùng đợt launch** không?
5. Mức tăng đã trừ **cannibalization**, delay, reactivation, churn hay chỉ là số gross?
6. Các driver có cùng **grain, đơn vị, timezone và thời điểm hiệu lực** không?
7. Có **owner, evidence ID, approval status** và `supersedes_driver_id` khi sửa số không?
8. Có so được forecast **với và không overlay** sau kỳ dự báo để biết adjustment hữu ích không?

Trong fixture, **chỉ vì tác giả đã quy ước baseline chưa chứa launch/campaign**, phép cộng +180/+120 mới hợp lệ như một phép mô phỏng. Khi triển khai thật không được mặc định điều đó.

## 24. Phân biệt uplift cơ học, conversion và tác động nhân quả

Một chiến dịch có thể tạo:

~~~text
Impressions → eligible reach → visits → attempts
                                      ↓
                            accepted requests
                                      ↓
                            completed requests
                                      ↓
                           paid / retained value
                                      ↓
                           net contribution
~~~

Giả sử marketer nói “mang thêm 120 requests”, cần hỏi:

- **120 đã gồm các request vốn sẽ tới không có campaign?**
- Là số **attempts, accepted, qualified hay paid requests**?
- Có phát sinh trong **W3** hay chuyển từ W4 sang sớm?
- Có trừ tỷ lệ **hủy/duplicate/cannibalization**?
- Có phải **ước lượng từ thí nghiệm** hay chỉ từ trước/sau?
- Có rủi ro **không duyệt ngân sách**, thiếu capacity hoặc ảnh hưởng khách khác?

Trong bài, +120 là **một số giả định dành riêng cho high**, không phải causal lift đã đo. **Đánh giá hiệu quả marketing** cần thiết kế holdout/A/B hoặc quasi-experiment phù hợp, outcome và thời gian trưởng thành dữ liệu rõ; không dùng business judgement để thay thế counterfactual.

## 25. Dữ liệu lịch và rủi ro đóng/mở dịch vụ

Bốn tuần mục tiêu bao gồm cuối tháng 12 và đầu năm tiếp theo. Doanh nghiệp cần kiểm tra **lịch nghỉ chính thức phù hợp, lịch nghỉ riêng, chiến dịch đã phê duyệt, giờ làm việc, đối tác và năng lực call center/ops** tại thời điểm forecast; bài **không giả định một ngày kỷ niệm nào mặc nhiên là ngày nghỉ pháp định**.

Một lịch sự kiện có thể có:

| Field | Ý nghĩa cần khóa |
| --- | --- |
| `event_id`, `event_type` | Campaign, customer activation, outage, closure, policy change. |
| `scope` | Vùng/khách/loại dịch vụ chịu ảnh hưởng. |
| `valid_start`, `valid_end` | Khoảng hiệu lực nửa mở, bao gồm cả tác động trễ nếu có căn cứ. |
| `announced_at`, `approved_at` | Khi nào người dự báo **được phép biết** và điều kiện có hiệu lực. |
| `observed_at`/`posted_at` | Khi nào sự kiện thực xảy ra và được đưa vào data source. |
| `status` | Draft, approved, actual, canceled, revised. |
| `unit`, `driver_delta`, `scenario_id` | Mức tác động và đơn vị/giả định thuộc kịch bản nào. |
| `source_id`, `owner`, `revision` | Truy xuất và chịu trách nhiệm. |

**Nếu chỉ có một tuần dữ liệu quá khứ chứa lễ lớn, không thể suy hiệu ứng lễ áp dụng mọi năm.** Holiday/calendar regressors nên được xây theo **địa bàn, năm và thông tin biết tại origin**, rồi backtest theo từng event type. Outage tương lai không thể có `actual_flag=1` trong forecast phát hành trước khi sự cố xảy ra.

## 26. Từ kịch bản đến quyết định có điều kiện

Không phải mọi kịch bản đều dẫn tới cùng hành động:

| Quan sát/điều kiện | Hành động ứng viên | Cần xác minh trước |
| --- | --- | --- |
| **Launch đúng tiến độ** và forecast W3/W4 được xác nhận | Chuẩn bị +100 slots W3/W4 theo option có thể hủy. | Deadline đặt ca, kỹ năng nhân sự, expected workload. |
| **Launch bị lùi**, demand ở vùng low | Hoãn mua capacity biến đổi, giữ tối thiểu SLA buffer. | Điều khoản hủy ca, mức forecast confidence, backlog aging. |
| **Campaign được duyệt**, predicted demand W3 tăng | Tính lại staffing theo peak ngày/skill; cân nhắc throttling. | Incrementality, campaign schedule, customer consent. |
| **Có cảnh báo outage/capacity loss** | Reserve kỹ thuật, contingency staffing, ưu tiên an toàn. | Thời gian khôi phục, critical path, SLA severity. |
| **Backlog có tuổi > mục tiêu** | Tăng năng lực hoặc ưu tiên việc cũ, không chỉ nhìn total. | Timestamp và policy deadline từng request. |

Một quyết định **có trigger** phải nói rõ khi nào trigger được đo, ai được quyền kích hoạt, lead time hành động, budget cap, tiêu chuẩn dừng và điều kiện rollback. **Không** đợi đến cuối W3 mới mua ca cho W3 nếu phải báo nhân viên trước một tuần.

## 27. Quyết định theo mục tiêu vận hành và điều kiện rủi ro

Chọn một tiêu chuẩn quyết định minh họa: **ending backlog W4 không quá 100 việc**, đồng thời không vượt ngân sách thời vụ. **Đây là ngưỡng giả định để học**, không phải SLA thật.

| Trường hợp | Không mua capacity thêm | Mua 200 slots W3/W4 | Đạt mục tiêu backlog ≤100? |
| --- | ---: | ---: | --- |
| **Low** | Backlog cuối 0 | Backlog cuối 0 | Cả hai đạt; mua thêm tốn phí mà không tăng completed. |
| **Base** | **280** | **80** | Chỉ phương án mua thêm đạt. |
| **High stress** | **930** | **730** | **Cả hai không đạt**. |

Khi rủi ro high thực sự đáng quan tâm, mua 200 slots **không phải bảo hiểm đủ**. Nếu muốn kéo high ending backlog từ **930 xuống ≤100**, đội cần ít nhất:

\[
930-100=\boxed{830\text{ slots tăng thêm}}
\]

trong toàn chân trời, với giả định mọi slot bổ sung được dùng hết và có thể triển khai đúng thời điểm. Phương án A đã cung cấp **200**, nên thiếu ít nhất **630 slots** nữa nếu đòi đạt cùng ngưỡng. Nhưng số slot **không đủ** để kết luận SLA đúng giờ, vì vẫn có thể tồn nhiều việc vào giữa kỳ.

**Khuyến nghị không nên là “mua ngay 830 slots”**: phải hỏi chi phí, lead time, kỹ năng, khả năng điều chuyển, priority queue và tail risk. Một quyết định khả thi có thể kết hợp **reserve capacity, giới hạn chiến dịch, điều chỉnh lịch triển khai khách hàng, ưu tiên SLA và plan xử lý backlog**.

## 28. Giá trị của phương án dưới nhiều kịch bản

Để học cách so chi phí, giả định một việc **được hoàn tất sớm hơn trong bốn tuần** mang lại **50.000 VND giá trị biên kỳ vọng đã ước tính riêng**, không phải giá bán hay doanh thu đã ghi nhận. Phương án A chi **6.000.000 VND** bất kể scenario.

| Scenario | Completed tăng khi mua A | Lợi ích giả định (50.000/việc) | Chi phí | Net value giả định |
| --- | ---: | ---: | ---: | ---: |
| Low | **0** | 0 | 6.000.000 | **−6.000.000** |
| Base | **200** | 10.000.000 | 6.000.000 | **+4.000.000** |
| High stress | **200** | 10.000.000 | 6.000.000 | **+4.000.000** |

Nếu tạm dùng **trọng số chủ quan 0,2 / 0,6 / 0,2**, số completed tăng có trọng số:

\[
0{,}2(0)+0{,}6(200)+0{,}2(200)
=\boxed{160}.
\]

Và net value trọng số:

\[
160(50000)-6000000=\boxed{2000000\text{ VND}}.
\]

Giá trị biên hòa vốn trong bài toán weighted:

\[
V_{\min,\mathrm{weighted}}
=6000000/160
=\boxed{37500\text{ VND/việc tăng thêm}}.
\]

**Không coi +2 triệu là expected profit có xác suất được hiệu chỉnh.** Nó chỉ là phép tính **có điều kiện trên trọng số, chi phí và giá trị 50.000 giả định**, còn giá trị thực của hoàn tất sớm cần được đo. Một quyết định risk-averse có thể yêu cầu thêm tail protection thay vì tối đa hóa trọng số kỳ vọng.

## 29. Độ nhạy: thay đổi driver nào làm quyết định đổi?

Trước khi chạy một mô hình phức tạp, nên kiểm tra **one-way sensitivity**:

| Driver | Giá trị base | Phạm vi thử | Điều thay đổi trong mô hình |
| --- | --- | --- | --- |
| **Launch demand** | +80 W3, +100 W4 | 0 tới +180 tổng, có thể lùi kỳ | Backlog và thời điểm mua ca. |
| **Market level** | 100% model | 90–110% | Tổng demand và peak. |
| **Campaign** | 0 ở base | 0 hoặc +120 W3 | Áp lực W3, chi phí phục vụ, chất lượng. |
| **Capacity loss W3** | 0 ở base | 0 tới −100 slots | Completed và backlog W3/W4. |
| **Opening backlog** | 80 | 0, 80, 160 | Khoảng trống cần xử lý từ trước. |
| **Slots/nhân viên-ca** | 20 trong phương án A | 15–25 | Tổng ca và chi phí trên slot. |
| **Value per accelerated job** | 50.000 minh họa | 0 tới 100.000 VND | Lợi ích ròng của A. |

Một **tornado chart** có thể xếp hạng mức biến động của ending backlog/net value khi thay **từng driver**, giữ các driver khác cố định. Nhưng với **các driver tương quan**, một-way sensitivity có thể bỏ lỡ tổ hợp rủi ro; cần bổ sung joint scenarios và kiểm tra điều kiện hành động.

### 29.1. Threshold cho customer launch

Trong base không mua thêm capacity, backlog model reference cuối là **100**. Nếu launch tạo thêm \(x\) requests trong W3/W4, vẫn có việc đủ dùng mọi capacity, thì:

\[
B_{4,\mathrm{base}}=100+x.
\]

Để giữ backlog cuối **≤100** mà không tăng capacity, phải có \(x\le0\) — tức **bất kỳ lượng launch mới dương nào** đều làm vượt ngưỡng trong mô hình này. Đây là hệ quả của giả định **mọi slots model reference đã dùng**, không phải quy tắc chung của mọi sản phẩm.

Nếu đã mua phương án A +200 slots và không có idle:

\[
B_{4,A}=\max(0,100+x-200)
\]

trong phạm vi \(x\) đủ tạo workload và phân bổ như fixture; với \(x=180\), backlog **80**. Nếu \(x\) rất thấp, có thể xuất hiện **idle**, và công thức tổng quát phải quay về **mô phỏng theo tuần**, không tính chỉ một net sum.

## 30. Phân biệt ba khái niệm về độ bất định

**1. Scenario ranges:** các tập giả định do người làm kế hoạch chọn, ví dụ 3.870 / 4.480 / 5.030 requests. Không mang xác suất nếu không được định lượng xác suất.

**2. Statistical prediction interval (PI):** dải có mức **coverage mục tiêu** theo mô hình dự báo và hiệu chỉnh trên dữ liệu kiểm thử thích hợp. Cần xem PI theo horizon, segment và ngày/tuần peak. Không đặt tên **low = p10** hoặc **high = p90** chỉ vì có ba hàng.

**3. Parameter/confidence interval:** mô tả bất định về tham số hay trung bình kỳ vọng trong một mô hình thống kê, không đồng nhất với phạm vi outcome sẽ xảy ra.

Khi không có lịch sử đủ để hiệu chỉnh xác suất, một báo cáo có thể trình bày **scenario table, các giả định và rủi ro**, trung thực hơn một “95% CI” tự đặt.

### 30.1. Rủi ro phụ thuộc vào vị trí trong chuỗi

Một tổng H4-tuần có thể giống nhau nhưng dẫn đến khác biệt backlog: ví dụ dồn thêm 200 requests vào W1 khi capacity đầy có thể làm backlog tồn **bốn tuần**; dồn vào W4 chỉ ảnh hưởng tuần cuối. Vì vậy cần **phân rã theo week/day, không chỉ tổng toàn kỳ** và không đánh đồng “demand tăng 200” với cùng một mức chi phí trong mọi lịch.

## 31. Forecast origin, as-of và kỷ luật không nhìn tương lai

Tại origin `2026-12-15T08:00:00+07:00`, chỉ được dùng:

- **Dự báo mô hình** đã có thể xuất tại origin.
- Hợp đồng khách hàng **đã ký** và lịch dự kiến biết trước origin.
- Chiến dịch **đang đề xuất**, chỉ dưới dạng điều kiện, không tự coi approved.
- Staffing calendar/phương án công suất **đã biết**, không tự xem staffing actual tương lai.
- Lịch nghỉ/sự kiện **đã công bố/được xác minh**.
- Dữ liệu quá khứ có `posted_at <= data_as_of` và đã đạt maturity policy.

Không được dùng:

- Actual campaign uplift chỉ biết sau W3 để “cập nhật” forecast cũ.
- Outage thực tế W3 để làm feature ex ante ở bản 15/12.
- Customer launch date đã bị dời trong tương lai rồi ghi ngược vào bản forecast origin cũ.
- Outcome cuối W4 chưa xảy ra để chọn đúng bộ trọng số từ trước khi forecast.

**Lưu nhiều vintages**: một forecast mới sau khi biết khách trì hoãn launch là **một bản mới**, không ghi đè bản ngày 15/12. Khi đánh giá, chỉ so dự báo từng vintage với actual thuộc đúng kỳ/cùng metric đã trưởng thành.

## 32. Quản trị việc điều chỉnh bằng judgement

Mỗi overlay nên có một **adjustment record**:

| Field | Ý nghĩa |
| --- | --- |
| `adjustment_id` | Khóa duy nhất, có thể liên kết bản bị thay thế. |
| `forecast_issue_id` | Bản forecast đang điều chỉnh. |
| `scenario_id` | Low/base/high hoặc stress type. |
| `driver_type` | Contract launch, campaign, outage, pricing, policy, calendar. |
| `valid_week_start` | Tuần chịu ảnh hưởng, không chỉ ngày record được nhập. |
| `metric`, `unit`, `scope` | Accepted requests hay capacity slots; sản phẩm/vùng tương ứng. |
| `delta_value`, `factor` | Điều chỉnh cộng hoặc nhân, kèm phép áp dụng. |
| `baseline_exclusion_check` | Bằng chứng driver chưa nằm trong model-only. |
| `source_id`, `business_owner` | Hợp đồng/CRM/approval/risk ticket và người chịu trách nhiệm. |
| `announced_at`, `recorded_at`, `as_of` | Kiểm soát thông tin biết trước origin. |
| `approval_status` | Proposed, approved, rejected, canceled, actual. |
| `confidence_label` | High/medium/low **định tính**, khác xác suất thống kê. |
| `reason`, `expiry_at`, `revision_id` | Lý do, ngày hết hiệu lực và lịch sử thay đổi. |

Phê duyệt gồm ít nhất **analyst/data owner**, **business owner**, và **operations/finance** khi driver tác động công suất/ngân sách. Người có động cơ hưởng lợi từ forecast cao không nên đơn phương sửa dữ liệu gốc.

### 32.1. Không sửa target lịch sử để tạo adjustment

Không “sửa” accepted requests tháng trước từ 4.300 thành 4.480 để mô hình tự học launch chưa xảy ra. Giữ riêng:

~~~text
Actual history → model-only forecast (immutable)
                          │
                          └── Approved/conditional driver assumptions
                                             │
                                             ▼
                                    Scenario forecasts
                                             │
                                    Queue / cost simulator
                                             │
                                      Decision memo
~~~

**Actual** là điều đã được ghi nhận/chốt, **forecast** là ước lượng, **scenario input** là điều kiện giả định. Trộn ba nguồn làm mất khả năng đánh giá đúng sai.

## 33. Backtest: judgement có cải thiện hơn model-only không?

Khi kết thúc nhiều kỳ, hãy so hai chuỗi forecast **đã ghi trước actual**:

- `model_only` phát hành tại origin.
- `business_adjusted` từ assumptions có `recorded_at <= origin` và không bị sửa hồi tố.

Đánh giá theo horizon và target grain:

\[
\mathrm{MAE}=\frac1n\sum_i|\widehat y_i-y_i|,
\]

\[
\mathrm{WAPE}=\frac{\sum_i|\widehat y_i-y_i|}{\sum_i y_i},
\qquad\sum_i y_i>0.
\]

Quan sát thêm **bias = mean(forecast−actual)**, peak-day underforecast, interval coverage (nếu có PI), staffing cost và số lần forecast revision dẫn tới đổi kế hoạch. Business judgement có thể **cải thiện trung bình** nhưng làm xấu nhóm demand cao hoặc ngược lại.

### 33.1. Ví dụ backtest nhỏ độc lập

**Bộ số khác, không cộng vào fixture W1–W4:** tại bốn origins quá khứ đã khóa, các weekly actual lần lượt là **950, 1.100, 980, 1.200**. Model-only forecast là **920, 1.080, 1.000, 1.140**; adjusted forecast được ghi đúng as-of là **960, 1.110, 990, 1.170**.

| Origin minh họa | Actual | Model-only | Adjusted | Sai số tuyệt đối model / adjusted |
| --- | ---: | ---: | ---: | ---: |
| P1 | 950 | 920 | 960 | **30 / 10** |
| P2 | 1.100 | 1.080 | 1.110 | **20 / 10** |
| P3 | 980 | 1.000 | 990 | **20 / 10** |
| P4 | 1.200 | 1.140 | 1.170 | **60 / 30** |
| **Tổng** | **4.230** | **4.140** | **4.230** | **130 / 60** |

\[
\mathrm{WAPE}_{\mathrm{model}}=130/4230\approx\boxed{3{,}07\%},
\]

\[
\mathrm{WAPE}_{\mathrm{adjusted}}=60/4230\approx\boxed{1{,}42\%}.
\]

Mẫu này chỉ **minh họa phép đánh giá**, **không chứng minh overlay luôn tốt hơn**. Bốn origins quá ít để suy điều gì về mọi năm/segment; nếu adjustments được chọn bằng hindsight, kết quả **không có giá trị backtest**. Cần rolling-origin, sample đủ lớn, kết quả theo loại adjustment và đo **value of decision**, không chỉ WAPE.

## 34. Python: khai báo baseline và phiên bản kịch bản

Các đoạn Python tiếp theo dùng **pandas/NumPy**, có thể chạy **theo thứ tự** trong cùng một notebook nếu đã cài thư viện. Đây là **code minh họa tự chứa**, chưa được thực thi trong bước biên soạn Knowledge. Tất cả số liệu được tạo trong bộ nhớ, không truy vấn hệ thống thật.

~~~python
import numpy as np
import pandas as pd

TZ = "Asia/Ho_Chi_Minh"
ORIGIN = pd.Timestamp("2026-12-15T08:00:00+07:00")
week_starts = pd.date_range(
    "2026-12-21", periods=4, freq="W-MON", tz=TZ
)
opening_backlog = 80

baseline = pd.DataFrame({
    "week_start": week_starts,
    "week": [1, 2, 3, 4],
    "north_model": [600, 630, 660, 690],
    "south_model": [400, 420, 440, 460],
    "planned_capacity": [1000, 1080, 1080, 1120],
})
baseline["model_demand"] = (
    baseline["north_model"] + baseline["south_model"]
)

assert baseline["week_start"].is_unique
assert baseline["week"].tolist() == [1, 2, 3, 4]
assert baseline["model_demand"].tolist() == [
    1000, 1050, 1100, 1150
]
assert int(baseline["model_demand"].sum()) == 4300
assert int(baseline["planned_capacity"].sum()) == 4280
assert int(baseline["north_model"].sum()) == 2580
assert int(baseline["south_model"].sum()) == 1720
assert baseline["week_start"].min() > ORIGIN
~~~

Trong bảng thật, `model_demand` phải lấy từ **model forecast issue tại origin**, không lấy final actual của bốn tuần chưa xảy ra. Nếu phân đoạn vùng Bắc/Nam chưa rõ mapping, cần khóa scope trước khi tổng.

## 35. Python: xây ba kịch bản từ driver ledger

~~~python
# multiplier chỉ áp lên model baseline; overlays cộng sau.
driver_specs = {
    "low": {
        "market_multiplier": 0.90,
        "launch": [0, 0, 0, 0],
        "campaign": [0, 0, 0, 0],
        "capacity_loss": [0, 0, 0, 0],
    },
    "base": {
        "market_multiplier": 1.00,
        "launch": [0, 0, 80, 100],
        "campaign": [0, 0, 0, 0],
        "capacity_loss": [0, 0, 0, 0],
    },
    "high_stress": {
        "market_multiplier": 1.10,
        "launch": [0, 0, 80, 100],
        "campaign": [0, 0, 120, 0],
        "capacity_loss": [0, 0, 100, 0],
    },
}

case_frames = []
for scenario_id, spec in driver_specs.items():
    t = baseline[[
        "week_start", "week", "model_demand",
        "planned_capacity"
    ]].copy()
    t["scenario_id"] = scenario_id
    model_scaled = np.rint(
        t["model_demand"].to_numpy()
        * spec["market_multiplier"]
    ).astype(int)
    t["demand"] = (
        model_scaled
        + np.array(spec["launch"], dtype=int)
        + np.array(spec["campaign"], dtype=int)
    )
    t["capacity"] = (
        t["planned_capacity"].to_numpy()
        - np.array(spec["capacity_loss"], dtype=int)
    )
    assert (t["demand"] >= 0).all()
    assert (t["capacity"] >= 0).all()
    case_frames.append(t)

cases = pd.concat(case_frames, ignore_index=True)
for name, expected in {
    "low": [900, 945, 990, 1035],
    "base": [1000, 1050, 1180, 1250],
    "high_stress": [1100, 1155, 1410, 1365],
}.items():
    assert cases.loc[
        cases["scenario_id"] == name, "demand"
    ].tolist() == expected

assert int(cases.loc[
    cases["scenario_id"] == "high_stress", "capacity"
].sum()) == 4180
~~~

Ở đây `np.rint` cho số nguyên chính xác vì baseline được chọn sao cho **90% và 110% từng tuần là số nguyên**. Production cần một quy tắc count rounding được phê duyệt, tránh tổng sau rounding khác tổng source/segment; cùng một sự kiện không được nhân vào mỗi vùng trừ khi scope thật sự như thế.

## 36. Python: mô phỏng queue và đối soát ba kịch bản

~~~python
def simulate_queue(demand, capacity, backlog_initial=80):
    """Một job cần một slot, FIFO, không hủy/rework."""
    if len(demand) != len(capacity):
        raise ValueError("Demand và capacity khác số kỳ")
    if backlog_initial < 0:
        raise ValueError("Opening backlog không được âm")
    b = int(backlog_initial)
    out = []
    for week_no, (d, k) in enumerate(
        zip(demand, capacity), start=1
    ):
        d = int(d)
        k = int(k)
        if d < 0 or k < 0:
            raise ValueError("Demand/capacity phải không âm")
        start_b = b
        done = min(start_b + d, k)
        b = start_b + d - done
        idle = k - done
        out.append({
            "week": week_no, "backlog_start": start_b,
            "demand": d, "capacity": k,
            "completed": done, "idle": idle,
            "backlog_end": b,
        })
    return pd.DataFrame(out)

scenario_rows = []
summary_rows = []
for name, group in cases.groupby("scenario_id", sort=False):
    group = group.sort_values("week")
    q = simulate_queue(
        group["demand"].to_numpy(),
        group["capacity"].to_numpy(),
        backlog_initial=opening_backlog,
    )
    q["scenario_id"] = name
    q["week_start"] = group["week_start"].to_numpy()
    scenario_rows.append(q)
    summary_rows.append({
        "scenario_id": name,
        "demand": int(q["demand"].sum()),
        "capacity": int(q["capacity"].sum()),
        "completed": int(q["completed"].sum()),
        "idle": int(q["idle"].sum()),
        "ending_backlog": int(q["backlog_end"].iloc[-1]),
        "peak_end_week_backlog": int(q["backlog_end"].max()),
    })
    assert (
        opening_backlog + q["demand"].sum()
        == q["completed"].sum() + q["backlog_end"].iloc[-1]
    )
    assert q["capacity"].sum() == (
        q["completed"].sum() + q["idle"].sum()
    )

queue_rows = pd.concat(scenario_rows, ignore_index=True)
outcomes = pd.DataFrame(summary_rows).set_index("scenario_id")
assert outcomes.loc["low", "demand"] == 3870
assert outcomes.loc["low", "completed"] == 3950
assert outcomes.loc["low", "idle"] == 330
assert outcomes.loc["low", "ending_backlog"] == 0
assert outcomes.loc["base", "demand"] == 4480
assert outcomes.loc["base", "ending_backlog"] == 280
assert outcomes.loc["high_stress", "demand"] == 5030
assert outcomes.loc["high_stress", "capacity"] == 4180
assert outcomes.loc["high_stress", "ending_backlog"] == 930
print(outcomes)
~~~

Khi áp dụng vào hệ thống thực, mô hình **tuần** chưa có arrival time trong tuần hoặc loại công việc/kỹ năng. Không dùng `peak_end_week_backlog` để suy chính xác peak intraday hoặc SLA P95; phải có request-level timestamps, staffing theo ca và những hủy/rework có thật.

## 37. Python: capacity option, cost và phép lấy trọng số

~~~python
def scenario_arrays(name):
    g = cases.loc[
        cases["scenario_id"] == name
    ].sort_values("week")
    return (
        g["demand"].to_numpy(dtype=int),
        g["capacity"].to_numpy(dtype=int),
    )

extra_slots = np.array([0, 0, 100, 100], dtype=int)
base_d, base_k = scenario_arrays("base")
base_plus = simulate_queue(
    base_d, base_k + extra_slots, opening_backlog
)
assert int(base_plus["completed"].sum()) == 4480
assert int(base_plus["backlog_end"].iloc[-1]) == 80
assert base_plus["backlog_end"].tolist() == [80, 50, 50, 80]

high_d, high_k = scenario_arrays("high_stress")
high_plus = simulate_queue(
    high_d, high_k + extra_slots, opening_backlog
)
assert int(high_plus["backlog_end"].iloc[-1]) == 730

low_d, low_k = scenario_arrays("low")
low_plus = simulate_queue(
    low_d, low_k + extra_slots, opening_backlog
)
assert int(low_plus["completed"].sum()) == 3950

slots_per_shift = 20
vnd_per_shift = 600_000
total_added_slots = int(extra_slots.sum())   # 200
shift_count = total_added_slots // slots_per_shift
option_cost = shift_count * vnd_per_shift
assert (total_added_slots, shift_count, option_cost) == (
    200, 10, 6_000_000
)

# Weights do NOT represent calibrated scenario probabilities.
weights = {"low": 0.2, "base": 0.6, "high_stress": 0.2}
assert np.isclose(sum(weights.values()), 1.0)
weighted_demand = sum(
    weights[s] * outcomes.loc[s, "demand"] for s in weights
)
weighted_backlog = sum(
    weights[s] * outcomes.loc[s, "ending_backlog"] for s in weights
)
assert np.isclose(weighted_demand, 4468)
assert np.isclose(weighted_backlog, 354)

weighted_new_completions = 0.2 * 0 + 0.6 * 200 + 0.2 * 200
value_per_accelerated_job = 50_000
weighted_net_value = (
    weighted_new_completions * value_per_accelerated_job
    - option_cost
)
assert np.isclose(weighted_new_completions, 160)
assert np.isclose(weighted_net_value, 2_000_000)
~~~

Thử tiếp **queue trên các input trung bình**, để thấy tính phi tuyến:

~~~python
weekly_weighted_d = np.zeros(4, dtype=float)
weekly_weighted_k = np.zeros(4, dtype=float)
for name, w in weights.items():
    d, k = scenario_arrays(name)
    weekly_weighted_d += w * d
    weekly_weighted_k += w * k

np.testing.assert_allclose(
    weekly_weighted_d, [1000, 1050, 1188, 1230]
)
np.testing.assert_allclose(
    weekly_weighted_k, [1000, 1080, 1060, 1120]
)
average_input_queue = simulate_queue(
    weekly_weighted_d, weekly_weighted_k,
    backlog_initial=80,
)
assert int(average_input_queue["backlog_end"].iloc[-1]) == 288
assert int(weighted_backlog) == 354
print("queue(mean input) =", 288, "mean(queue outcome) =", 354)
~~~

**Lưu ý kỹ thuật:** `simulate_queue` ở ví dụ này ép `d` và `k` sang `int`, và **các input trung bình của đúng fixture đều là số nguyên**, nên kết quả hợp lệ. Với các trọng số khác, giá trị kỳ vọng theo tuần có thể là **số thập phân**; để tính một kịch bản mean input thì cần hàm cho số thực hoặc policy làm tròn rõ, **không âm thầm ép về integer** như trên.

## 38. SQL: kết nối forecast gốc với business adjustments đúng grain

Giả định có hai bảng đã được kiểm định:

- `model_forecast_weekly`: một dòng/`forecast_issue_id × week_start × service_id × region`, gồm forecast **model-only**, xuất tại origin.
- `business_assumption_versions`: một dòng/`scenario_id × driver_id × week_start × revision`, có `recorded_at`, `status`, `scope`, `unit`, `delta_requests` hoặc `delta_capacity`, và **một version effective** khi đóng snapshot.

Đầu tiên, tổng hợp **Bắc/Nam thành công ty**, rồi mới cộng overlay có scope `ALL` để tránh **+80 W3 bị cộng hai lần**.

~~~sql
-- PostgreSQL: model-only ở đúng issue, 1 row/week toàn dịch vụ S.
WITH params AS (
    SELECT
        'issue_20261215_0800'::text AS issue_id,
        TIMESTAMPTZ '2026-12-15 08:00:00+07' AS as_of
),
model_by_week AS (
    SELECT
        f.week_start,
        SUM(f.point_requests)::numeric AS model_requests
    FROM model_forecast_weekly f CROSS JOIN params p
    WHERE f.forecast_issue_id = p.issue_id
      AND f.issued_at <= p.as_of
      AND f.service_id = 'S'
      AND f.region IN ('Bac', 'Nam')
      AND f.forecast_type = 'point_mean'
    GROUP BY f.week_start
),
candidate_versions AS (
    SELECT
        a.*,
        ROW_NUMBER() OVER (
            PARTITION BY a.scenario_id, a.driver_id, a.week_start
            ORDER BY a.recorded_at DESC, a.revision DESC
        ) AS rn
    FROM business_assumption_versions a CROSS JOIN params p
    WHERE a.recorded_at <= p.as_of
      AND a.scenario_id = 'base_20261215'
      AND a.service_id = 'S'
      AND a.scope = 'ALL'
      AND a.unit = 'accepted_requests'
),
overlay_by_week AS (
    SELECT
        week_start,
        SUM(delta_requests)::numeric AS overlay_requests
    FROM candidate_versions
    WHERE rn = 1 AND status = 'APPROVED'
    GROUP BY week_start
)
SELECT
    m.week_start,
    m.model_requests,
    COALESCE(o.overlay_requests, 0) AS overlay_requests,
    m.model_requests + COALESCE(o.overlay_requests, 0)
        AS scenario_demand
FROM model_by_week m
LEFT JOIN overlay_by_week o USING (week_start)
ORDER BY m.week_start;
~~~

Trong fixture, output `overlay_requests` của base phải là **0, 0, 80, 100**. Nếu source dùng `status = CONFIRMED` thay cho `APPROVED`, phải có **mapping trạng thái được phê duyệt** trước khi sử dụng; không tự sửa dữ liệu thành trạng thái mong muốn. Một `driver_id` nhiều revisions phải chọn **bản mới nhất được biết tại origin**, rồi mới kiểm tra trạng thái; không lấy hai revisions để cộng.

### 38.1. Những điều query không tự đảm bảo

SQL **không thể tự chứng minh** signed account đã bị loại khỏi model baseline, hay marketer +120 là causal. Cần audit `baseline_exclusion_check`, source evidence, calendar và phê duyệt. Với driver scope vùng, phải JOIN đúng vùng; scope `ALL` chỉ được cộng **một lần ở cấp toàn dịch vụ**.

## 39. SQL: dựng queue tuần theo scenario và kiểm tra residual

Khi đã tạo `scenario_weekly_inputs` một dòng/`scenario_id × week_start × service_id`, có `demand_requests`, `capacity_slots`, một tuần đủ dữ liệu và `opening_backlog = 80`, có thể chạy recursive CTE:

~~~sql
-- PostgreSQL: minh họa queue work-conserving, không hủy.
WITH RECURSIVE numbered AS (
    SELECT
        scenario_id,
        week_start,
        demand_requests::bigint AS demand,
        capacity_slots::bigint AS capacity,
        ROW_NUMBER() OVER (
            PARTITION BY scenario_id ORDER BY week_start
        ) AS rn
    FROM scenario_weekly_inputs
    WHERE service_id = 'S'
),
queue AS (
    SELECT
        n.scenario_id, n.rn, n.week_start,
        n.demand, n.capacity,
        80::bigint AS backlog_start,
        LEAST(80::bigint + n.demand, n.capacity) AS completed,
        GREATEST(
            0::bigint, 80::bigint + n.demand - n.capacity
        ) AS backlog_end
    FROM numbered n
    WHERE n.rn = 1

    UNION ALL

    SELECT
        n.scenario_id, n.rn, n.week_start,
        n.demand, n.capacity,
        q.backlog_end AS backlog_start,
        LEAST(q.backlog_end + n.demand, n.capacity) AS completed,
        GREATEST(
            0::bigint, q.backlog_end + n.demand - n.capacity
        ) AS backlog_end
    FROM numbered n
    JOIN queue q
      ON q.scenario_id = n.scenario_id
     AND n.rn = q.rn + 1
)
SELECT
    scenario_id, week_start, demand, capacity,
    backlog_start, completed,
    capacity - completed AS idle_slots, backlog_end
FROM queue
ORDER BY scenario_id, week_start;
~~~

**Data contract quan trọng:** mỗi scenario phải có **đúng bốn tuần liên tiếp**; `week_start` là Thứ Hai theo cùng timezone; capacity/demand không âm; scenario versions được khóa; `scenario_id` là khóa thực sự phân biệt ba đường. Recursive query không tự phát hiện một tuần thiếu, nên phải có **calendar completeness check**, không xem kết quả từ chỉ ba tuần là forecast đủ H4.

## 40. Dashboard, báo cáo và người chịu trách nhiệm

Một trang quản trị forecast-to-decision nên hiển thị đồng thời:

| Thành phần | Ví dụ fixture | Câu hỏi người dùng trả lời |
| --- | --- | --- |
| **Model baseline** | **4.300 requests** | Mô hình thuần nói gì trước overlay? |
| **Assumption log** | Launch +80/+100; campaign proposed +120; outage stress −100 capacity | Ai đưa giả định, đã được duyệt chưa? |
| **Scenario demand** | Low **3.870**, base **4.480**, high **5.030** | Mức cầu theo những điều kiện nào? |
| **Capacity plan** | **4.280 slots**, high **4.180** | Năng lực thực sẽ có là bao nhiêu? |
| **Ending backlog** | **0 / 280 / 930** | Kịch bản nào gây vi phạm mục tiêu? |
| **Option A** | +200 slots, 6 triệu VND | Phương án giải được mục tiêu nào? |
| **Backlog sau A** | Low **0**, base **80**, high **730** | Có cần contingency vượt phương án A không? |
| **Guardrails** | SLA, rework, overtime, fairness, customer cancellations | Có gây hại khi tăng completed? |
| **Data confidence** | Origin, source watermark, model/version, approval | Có tin số này để quyết định không? |
| **Next checkpoint** | Trước deadline đặt ca W3 | Khi nào được kích hoạt/hoãn capacity? |

Với dữ liệu thật, thêm **forecast error lịch sử**, PI calibrated nếu có, queue aging theo request timestamps và chi phí theo pool. Đừng tạo “traffic light” màu xanh chỉ vì baseline báo tăng doanh thu trong khi scenario backlog/SLA đang xấu.

### 40.1. Mẫu memo ngắn cho quản lý

> “Tại origin **15/12/2026 08:00+07**, dự báo model-only cho bốn tuần 21/12–17/01 là **4.300 yêu cầu**, trong khi công suất hiệu dụng dự kiến **4.280 slots** và backlog mở kỳ **80**. Nếu khách hàng đã ký triển khai đúng lịch, base demand tăng thành **4.480** và backlog cuối kỳ theo mô hình queue là **280**; nếu launch lùi và demand thấp 10%, backlog có thể về **0**; trong stress gồm demand nền tăng 10%, campaign giả định +120 và mất 100 slots W3, backlog lên **930**. Một option thêm **100 slots ở W3 và 100 ở W4** chi phí giả định **6 triệu VND**, giảm base backlog còn **80** nhưng high vẫn **730**. Đề nghị giữ option capacity có thể xác nhận/hủy trước thời hạn đặt ca, kiểm tra lịch launch và khả năng triển khai nhân sự, đồng thời lập contingency theo ngưỡng backlog/SLA. Các số chỉ là kịch bản giả định, **không phải xác suất hay hiệu ứng campaign nhân quả đã hiệu chỉnh**; trước khi phê duyệt phải xác minh data quality, forecast error theo horizon và giá trị thực của hoàn tất sớm.”

## 41. Các sai lầm thường gặp

1. **Cộng mọi con số Sales/Marketing đưa ra vào forecast**, không kiểm tra baseline đã chứa một phần.
2. **Gộp demand với capacity**, trừ outage khỏi nhu cầu thật và làm rủi ro hàng đợi biến mất.
3. **Gọi kịch bản high là kịch bản doanh thu tốt nhất**, dù outage khiến backlog rất lớn.
4. **Gọi low/base/high là p10/p50/p90**, không có phương pháp calibration.
5. **Đưa scenario weights chủ quan vào báo cáo như xác suất chính xác**.
6. **Chạy queue với input trung bình** rồi nói backlog trung bình là 288, bỏ kết quả weighted 354.
7. **Chỉ so 4.480 demand với 4.280 capacity** mà quên opening backlog 80.
8. **Cộng backlog từng tuần** như một flow, đếm lại các việc tồn.
9. **Xem utilization 100% là kết quả tối ưu**, bỏ SLA, overtime và rework.
10. **Đếm completed trong horizon tăng 200 là 200 khách mới hoặc 200 đơn bán thêm**.
11. **Tính 6 triệu/0=0 VND chi phí mỗi việc trong low**, thay vì không xác định.
12. **Không mô phỏng phương án mua capacity trong high**, tuyên bố phương án A chắc chắn đạt backlog≤100.
13. **Đánh giá campaign +120 như causal lift**, dù chỉ là giả định.
14. **Cho forecast origin 15/12 biết outage W3 thực tế**, gây leakage.
15. **Chỉnh sửa forecast đã phát hành thay vì tạo vintage mới** khi biết launch trễ.
16. **Đếm cùng account/campaign ở hai driver**, double counting.
17. **JOIN overlay scope ALL với từng vùng rồi SUM**, nhân mức launch +80 thành +160.
18. **Cộng nhiều revisions của một assumption**, thay vì chọn bản mới nhất as-of.
19. **Đánh đồng actual accepted requests với latent demand** khi hệ thống đóng kênh nhận yêu cầu.
20. **Dùng dải ±10% làm PI 95%**, không có kiểm định coverage.
21. **Random split chuỗi thời gian để chứng minh forecast tốt**, tạo leakage.
22. **Backtest manual overlay chỉ trên các kỳ nó thành công**, bỏ selection bias.
23. **Đánh giá forecast bằng một WAPE tổng**, không xem những kỳ high risk/giờ cao điểm.
24. **Mua ca theo forecast sau thời hạn đăng ký nhân sự**, hành động không khả thi.
25. **Tính chi phí 6 triệu là ROI âm/dương chắc chắn**, dù giá trị hoàn tất sớm chưa được đo.
26. **Đưa ngày nghỉ giả định vào lịch như một quy định pháp lý thật**, không xác minh địa bàn/năm.
27. **Không ghi data vintage, owner, status và nguồn evidence**, không tái lập được quyết định.
28. **Không có ngưỡng kích hoạt hoặc rollback**, khiến mọi scenario chỉ để trình bày.

## 42. Bài tập vận dụng

**Bài 1–17** dùng cùng fixture bốn tuần **21/12/2026–17/01/2027**, `model-only = [1000,1050,1100,1150]`, `planned capacity = [1000,1080,1080,1120]`, opening backlog **80**, queue FIFO không hủy; **low = 90% baseline và launch lùi**, **base = baseline +80 W3/+100 W4**, **high = 110% baseline + launch +120 campaign W3 và capacity loss100 W3**. **Bài 18–20** là ví dụ backtest riêng hoặc câu hỏi thiết kế; không cộng số khác vào fixture. Mọi bài tính phải ghi **đơn vị, origin, kịch bản và giả định**.

1. Phân biệt **model-only forecast**, **business-adjusted base**, **stress scenario** và **causal effect estimate**; trường hợp nào dùng để quản lý risk?
2. Nêu target metric, time grain, forecast origin, bốn target weeks và opening backlog của bài.
3. Tính tổng model-only demand theo vùng Bắc/Nam và công ty, cùng tổng effective capacity.
4. Nếu chỉ dùng model-only và queue work-conserving, backlog cuối kỳ là bao nhiêu?
5. Liệt kê driver hợp đồng, campaign và outage; driver nào tác động demand, driver nào tác động capacity?
6. Tính low demand mỗi tuần và tổng bốn tuần.
7. Tính base demand mỗi tuần và tổng bốn tuần; chênh so model-only là bao nhiêu và vì sao?
8. Tính high demand mỗi tuần và tổng, đồng thời capacity high sau outage W3.
9. Tính backlog cuối **từng tuần** của low và total idle; tại sao low không nhất thiết nên thuê thêm người?
10. Tính backlog cuối từng tuần của base và tổng completed.
11. Tính backlog cuối từng tuần high và phân rã mức tăng ending backlog high so base.
12. Nếu thêm 100 slots W3 và 100 W4 cho base, tính backlog từng tuần và ending backlog mới.
13. Với mỗi nhân viên-ca 20 slots, chi phí 600.000 VND/ca, tính số ca, tổng cost và cost/extra completed trong base.
14. Tính ending backlog high khi mua phương án A và lượng slots tăng thêm tối thiểu so high không mua để đưa ending backlog về ≤100.
15. Với trọng số chủ quan low/base/high **0,2/0,6/0,2**, tính weighted demand, weighted ending backlog, weighted capacity và weighted idle.
16. Tính ending backlog nếu chạy queue với **input trung bình theo tuần**, giải thích tại sao khác weighted ending backlog từ các scenario.
17. Với giá trị giả định **50.000 VND/việc hoàn tất sớm**, tính net value base, low, và weighted net value của phương án A, nêu giới hạn ROI.
18. **Bài tập độc lập:** cho actual `[950,1100,980,1200]`, model `[920,1080,1000,1140]`, adjusted `[960,1110,990,1170]` từ bốn origins đã lưu trước actual. Tính WAPE hai cách, nhận xét về khả năng kết luận.
19. Thiết kế ít nhất **sáu kiểm tra QA/governance** cho pipeline forecast + overlay + queue, gồm as-of, source, scope, double-count, scenario alignment và data completeness.
20. Viết memo 5–7 câu cho quản lý: nêu model-only, ba scenario, ending backlog, option A, chi phí, ngưỡng kích hoạt, giới hạn xác suất và bước kiểm chứng.

### Tự đối chiếu

1. **Model-only** là baseline mô hình từ thông tin tại origin; **base-adjusted** là forecast có overlay được quản trị; **stress** là giả định điều kiện bất lợi để kiểm tra khả năng chịu tải; **causal effect** cần đối chứng/thiết kế suy luận. Dùng cả base và stress cho quyết định; không coi stress là một point có xác suất biết chắc.
2. Target **distinct accepted requests/tuần** của dịch vụ S; origin **15/12/2026 08:00+07**; W1 **21–27/12**, W2 **28/12–03/01**, W3 **04–10/01**, W4 **11–17/01**; timezone **Asia/Ho_Chi_Minh**; opening backlog **80 việc**.
3. Model-only Bắc \(600+630+660+690=\boxed{2580}\), Nam \(400+420+440+460=\boxed{1720}\), công ty \(\boxed{4300}\). Capacity \(1000+1080+1080+1120=\boxed{4280}\).
4. Backlog cuối \(80+4300-4280=\boxed{100}\), vì trong reference tất cả slots được dùng; từng tuần backlog **80/50/70/100**.
5. Signed-account launch **+80 W3/+100 W4** vào **demand** nếu đúng lịch; campaign chưa duyệt **+120 W3** chỉ trong high **demand**; outage **−100 slots W3** chỉ vào **effective capacity**. Không trừ outage khỏi latent demand.
6. Low demand \([900,945,990,1035]\), tổng \(\boxed{3870}\), không có launch/campaign theo giả định low.
7. Base demand \([1000,1050,1180,1250]\), tổng \(\boxed{4480}\). Chênh model-only \(\boxed{+180}\) do launch W3 +80 và W4 +100, **với điều kiện baseline chưa chứa launch**.
8. High demand \([1100,1155,1410,1365]\), tổng \(\boxed{5030}\). Capacity high \([1000,1080,980,1120]\), tổng \(\boxed{4180}\); W3 giảm 100.
9. Low backlog cuối tuần \([0,0,0,0]\); completed \([980,945,990,1035]\) tổng \(\boxed{3950}\), idle \([20,135,90,85]\) tổng \(\boxed{330}\). Mua thêm công suất có thể chỉ tăng idle và chi phí.
10. Base backlog cuối tuần \([80,50,150,280]\), total completed \(\boxed{4280}\), idle 0; backlog cuối \(\boxed{280}\).
11. High backlog cuối tuần \([180,255,685,930]\), tổng completed \(\boxed{4180}\), backlog cuối \(\boxed{930}\). High hơn base **650** = **550 nhu cầu cao hơn** + **100 capacity mất do outage** trong mô hình không idle.
12. Capacity base sau A \([1000,1080,1180,1220]\), backlog tuần \([80,50,50,80]\); ending backlog **80** so **280**, giảm **200**, completed **4480** so **4280**.
13. Tổng slots **200**, 20 slots/ca ⇒ **10 ca**, cost \(10\times600000=\boxed{6000000\text{ VND}}\). Trong base extra completed **200**, cost/extra completed \(\boxed{30000\text{ VND/việc}}\).
14. High sau A ending backlog **730**; để high không mua đạt ≤100 cần ít nhất \(930-100=\boxed{830}\) slots hiệu dụng bổ sung đúng thời điểm. Đã mua A 200 thì còn cần ít nhất **630** nữa theo giả định đủ workload và nhân sự.
15. Weighted demand \(0,2(3870)+0,6(4480)+0,2(5030)=\boxed{4468}\). Weighted backlog \(0+168+186=\boxed{354}\); weighted capacity \(\boxed{4260}\), weighted completed \(\boxed{4194}\), idle \(\boxed{66}\). Trọng số là **giả định**, không phải xác suất đã calibration.
16. Input trung bình demand \([1000,1050,1188,1230]\), capacity \([1000,1080,1060,1120]\), backlog tuần \([80,50,178,288]\). Ending \(\boxed{288}\), **khác weighted outcome 354**, vì queue có `max(0, ...)`, low có idle và tính kỳ vọng qua hàm phi tuyến không tương đương hàm trên kỳ vọng.
17. Giá trị \(V=50000\) VND/việc, base \(200\times50000-6000000=\boxed{+4000000\text{ VND}}\), low \(0-6000000=\boxed{-6000000}\). Weighted extra completed 160, net \(160\times50000-6000000=\boxed{+2000000}\). Đây **không** phải ROI thực vì \(V\), trọng số và khả năng hoàn tất sớm đều giả định.
18. Total actual \(950+1100+980+1200=\boxed{4230}\). Model absolute errors **30+20+20+60=130** ⇒ WAPE \(\boxed{130/4230\approx3,07\%}\). Adjusted errors **10+10+10+30=60** ⇒ \(\boxed{60/4230\approx1,42\%}\). Adjusted tốt hơn **trong bốn ví dụ đã cho**, không chứng minh luôn tốt hơn; cần nhiều origins, source as-of và không chọn mẫu hindsight.
19. Ví dụ: **(a)** forecast/assumptions chỉ dùng bản `recorded_at <= origin`; **(b)** model baseline và overlay khác version/source có approval; **(c)** kiểm tra signed deal/campaign chưa có trong baseline; **(d)** driver scope `ALL` chỉ cộng một lần sau sum vùng; **(e)** một revision hiệu lực/driver/tuần/scenario; **(f)** calendar đủ W1–W4 và timezone thống nhất; **(g)** demand khác capacity, hủy/rework riêng; **(h)** queue conservation từng tuần; **(i)** region totals/reconciliation; **(j)** actual đủ maturity; **(k)** scenario probability chỉ được gọi xác suất khi calibration; **(l)** guardrails về backlog age/SLA/overtime và audit version.
20. Ví dụ: “Tại origin 15/12/2026, model-only dự báo **4.300 yêu cầu** cho bốn tuần, trong khi capacity là **4.280 slots** và backlog đầu kỳ **80**. Nếu account launch đúng lịch, base demand **4.480** và ending backlog **280**; nếu demand thấp và launch lùi, backlog về **0**; ở high stress với campaign giả định và thiếu capacity W3, backlog lên **930**. Phương án A mua **200 slots** W3/W4 có chi phí giả định **6 triệu VND**, giảm base backlog còn **80** nhưng high vẫn **730**. Đề nghị giữ option ca có thể xác nhận trước deadline, kích hoạt khi lịch launch và demand/aging cho thấy cần bảo vệ SLA, đồng thời chuẩn bị contingency khi capacity gặp rủi ro. Ba kịch bản và trọng số chưa có xác suất đã hiệu chỉnh, nên không được gọi high là p90 hay số uplift campaign là tác động nhân quả. Trước phê duyệt cần xác minh source as-of, kiểm tra double counting, backtest adjustment và định lượng giá trị kinh tế của hoàn tất sớm.”

## Ghi nhớ

**Kết hợp dự báo với kịch bản và hiểu biết nghiệp vụ không phải cộng tay mọi dự đoán vào một con số duy nhất.** Hãy giữ **model-only** làm mốc, bổ sung các **driver có nguồn/owner/approval/as-of**, khóa scope và kiểm tra **double counting**, sau đó dựng **low/base/high** như ba tập giả định minh bạch về **demand, capacity, calendar và rủi ro**. Trong fixture: model-only **4.300**, low demand **3.870** (ending backlog **0**, idle **330**), base sau launch **4.480** (backlog **280**), high stress **5.030** với cap **4.180** (backlog **930**). Option mua **200 slots với 6 triệu VND giả định** đưa base backlog **280→80**, nhưng high vẫn **730** và low không tăng completed; không gọi đó là incremental revenue nếu chưa đo giá trị xử lý sớm. **Trọng số scenario 0,2/0,6/0,2 chỉ là giả định**: weighted backlog outcomes là **354**, khác **288** khi chạy queue trên inputs trung bình vì hàm tồn đọng phi tuyến. Để ra quyết định có căn cứ, cần **rolling-origin backtest, nguồn dữ liệu trưởng thành, forecast vintage không ghi đè, scenario-specific guardrails, lead time hành động, người duyệt và ngưỡng kích hoạt**. Phân biệt rõ **dự báo**, **kịch bản**, **đo lường tác động nhân quả** và **actual** ở mọi bước.

