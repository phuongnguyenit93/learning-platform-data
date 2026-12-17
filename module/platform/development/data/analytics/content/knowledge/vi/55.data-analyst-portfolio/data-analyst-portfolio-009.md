# Trình bày dự án trong năm phút và trả lời phản biện về mẫu số, sai lệch và nhân quả

Một dự án Data Analyst có giá trị trong portfolio khi người xem hiểu được ba điều: bạn giải quyết quyết định kinh doanh nào, bạn tạo ra bằng chứng đáng tin cậy ra sao, và bằng chứng đó cho phép đội ngũ hành động đến mức nào. Trong buổi phỏng vấn, bạn thường chỉ có vài phút để kể câu chuyện ấy. Sau phần trình bày, người phỏng vấn có thể hỏi sâu về mẫu số, selection bias, survivorship bias, confounding hoặc liệu kết quả có chứng minh quan hệ nhân quả hay không.

Bài này cung cấp một cách chuẩn bị và trình bày dự án trong năm phút, cùng một bộ khung để trả lời câu hỏi phản biện. Trọng tâm là diễn đạt chính xác metric, giải thích giới hạn của dữ liệu và bảo vệ kết luận bằng evidence có thể kiểm tra. Mục tiêu không phải ghi nhớ một bài nói cứng; bạn cần hiểu lựa chọn phân tích của mình đủ sâu để trả lời câu hỏi tiếp theo.

Bài **“Trình bày dự án trong năm phút và trả lời phản biện về mẫu số, sai lệch và nhân quả”** thuộc chương **Hồ sơ năng lực Data Analyst** của học phần **DATA_ANALYTICS**. Học phần chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Vì vậy, một portfolio tốt cần thể hiện cả tư duy kinh doanh, năng lực dữ liệu, phương pháp phân tích và khả năng chuyển kết quả thành khuyến nghị có giới hạn rõ ràng.

## 1. Mục tiêu của phần trình bày portfolio

Sau khi hoàn thành bài này, bạn có thể:

1. Chọn một dự án phù hợp với vị trí và năng lực cần chứng minh.
2. Tóm tắt dự án trong năm phút theo mạch business question → evidence → decision.
3. Nêu rõ population, unit of analysis, numerator, denominator và time window.
4. Giải thích vì sao mẫu số phù hợp với câu hỏi kinh doanh.
5. Phân biệt step conversion, end-to-end conversion, rate và count.
6. Phát hiện selection bias, survivorship bias, measurement bias và confounding.
7. Phân biệt kết quả mô tả, tương quan, dự báo và causal effect.
8. Trả lời câu hỏi phản biện bằng định nghĩa, bằng chứng và giới hạn.
9. Trình bày uncertainty mà không làm người nghe hiểu nhầm độ chính xác.
10. Chuyển insight thành đề xuất có owner, next step và cách kiểm chứng.
11. Thể hiện phần việc cá nhân, quyết định kỹ thuật và cách tái lập kết quả.
12. Xây dựng portfolio an toàn, không tiết lộ dữ liệu hoặc thông tin nội bộ.

## 2. Chọn dự án để trình bày

Không phải dự án lớn nhất luôn là dự án phù hợp nhất. Hãy chọn dự án cho phép bạn giải thích rõ câu hỏi, dữ liệu, quyết định phân tích và kết quả. Một dự án nhỏ nhưng có metric contract rõ và kiểm tra dữ liệu tốt thường thuyết phục hơn một dashboard nhiều biểu đồ nhưng không giải thích được mẫu số.

### 2.1. Tiêu chí chọn dự án

| Tiêu chí | Câu hỏi tự kiểm tra |
|---|---|
| Business relevance | Dự án hỗ trợ quyết định nào? Ai sử dụng kết quả? |
| Ownership | Bạn trực tiếp làm phần nào? Có thể chỉ ra quyết định của mình? |
| Analytical depth | Có câu hỏi định lượng, giả thuyết hoặc trade-off cần giải quyết? |
| Data quality | Bạn hiểu nguồn, grain, missingness, duplicate và giới hạn dữ liệu? |
| Reproducibility | Có thể tái lập bảng kết quả từ query/notebook? |
| Communication | Có một insight và một hành động cụ thể để trình bày? |
| Honesty | Có thể nói rõ điều gì chưa biết hoặc chưa chứng minh? |

### 2.2. Chọn theo vai trò

- **Junior Data Analyst:** chọn dự án SQL/Excel/Python có metric rõ, data cleaning, kiểm tra dữ liệu và dashboard.
- **Product Analyst:** chọn funnel, activation, retention, feature adoption hoặc experiment.
- **Marketing Analyst:** chọn channel performance, attribution, campaign lift hoặc lead conversion.
- **Operations Analyst:** chọn SLA, utilization, cancellations, supply-demand hoặc process efficiency.
- **Business Analyst:** chọn KPI definition, business case, segmentation và decision memo.

Đừng cố trình bày tất cả kỹ năng trong một dự án. Một dự án chính thể hiện chiều sâu; các dự án phụ trong portfolio chứng minh độ rộng.

### 2.3. Kiểm tra quyền sử dụng dữ liệu

Trước khi đưa dự án lên portfolio công khai:
- Chỉ dùng dữ liệu bạn có quyền chia sẻ.
- Loại bỏ tên khách hàng, email, số điện thoại, địa chỉ, booking IDs và các định danh có thể truy ngược.
- Không công khai credentials, connection strings, API keys hoặc query chứa thông tin nhạy cảm.
- Không tự ý đưa schema, KPI nội bộ, hợp đồng, chiến lược hoặc số liệu kinh doanh chưa được phép công bố.
- Nếu không thể chia sẻ dữ liệu gốc, hãy tạo synthetic data có cấu trúc tương tự và ghi rõ dữ liệu đã được mô phỏng.
- Không sửa số liệu để làm kết quả đẹp hơn; synthetic example phải được ghi nhãn rõ.

## 3. Câu chuyện năm phút: cấu trúc và thời lượng

Hãy giới hạn phần trình bày chính trong năm phút. Một cấu trúc thực dụng gồm bảy phần. Thời lượng có thể thay đổi theo dự án, nhưng tổng vẫn phải nằm trong năm phút.

| Thời gian | Phần | Người nghe cần hiểu |
|---|---|---|
| 0:00–0:30 | Business context | Vấn đề nào đáng giải quyết? |
| 0:30–1:00 | Question and metric | Bạn đo điều gì, trên population nào? |
| 1:00–1:45 | Data and quality | Dữ liệu đến từ đâu, có giới hạn gì? |
| 1:45–2:45 | Method | Bạn phân tích như thế nào và vì sao? |
| 2:45–3:45 | Findings | Hai hoặc ba kết quả quan trọng nhất là gì? |
| 3:45–4:30 | Recommendation | Đội ngũ nên làm gì tiếp theo? |
| 4:30–5:00 | Limitations and ownership | Điều gì chưa được chứng minh, bạn đóng góp gì? |

### 3.1. 0:00–0:30 — Mở bằng quyết định kinh doanh

Bắt đầu bằng vấn đề, không bắt đầu bằng danh sách công cụ.

Cấu trúc câu:
> Đội ngũ cần quyết định **[quyết định]** vì **[vấn đề/tác động]**. Tôi thực hiện dự án này để xác định **[điều cần đo hoặc so sánh]**.

Ví dụ:
> Đội sản phẩm muốn biết người dùng mới rời khỏi hành trình đặt dịch vụ ở bước nào để quyết định nên ưu tiên nghiên cứu trải nghiệm nào. Tôi phân tích funnel từ phiên truy cập đủ điều kiện đến giao dịch hoàn tất, đồng thời kiểm tra retention sau lần kích hoạt đầu tiên.

### 3.2. 0:30–1:00 — Nêu câu hỏi và metric

Trình bày một primary metric và tối đa hai supporting metrics. Nói rõ:
- Population: ai hoặc đối tượng nào đủ điều kiện?
- Unit of analysis: user, session, order, account hay transaction?
- Numerator: điều kiện nào được tính là thành công?
- Denominator: tập hợp đủ điều kiện nào tạo thành mẫu số?
- Time window: kết quả được quan sát trong bao lâu?
- Snapshot: dữ liệu được chốt đến thời điểm nào?

Không chỉ đọc tên KPI. Người nghe cần biết metric thực sự chia cái gì cho cái gì.

### 3.3. 1:00–1:45 — Giải thích dữ liệu và chất lượng

Chọn các chi tiết ảnh hưởng trực tiếp đến độ tin cậy:
- Nguồn dữ liệu và thời gian quan sát.
- Grain và cách nối bảng.
- Deduplication và identity resolution.
- Missing data, late events, status updates hoặc censoring.
- Các kiểm tra reconciliation đã chạy.

Không cần liệt kê toàn bộ schema. Chỉ nêu vấn đề dữ liệu có thể làm thay đổi kết quả và cách bạn xử lý.

### 3.4. 1:45–2:45 — Trình bày phương pháp và lý do chọn

Kể phương pháp theo câu hỏi mà nó trả lời:
- SQL tạo dataset ở grain phù hợp.
- Python/R kiểm tra phân phối, segment, trend hoặc uncertainty.
- Statistical test/experiment/causal design nếu câu hỏi cần so sánh tác động.
- Dashboard hoặc memo đưa kết quả đến người ra quyết định.

Nói rõ một lựa chọn quan trọng và một lựa chọn bạn cân nhắc nhưng không dùng. Ví dụ: “Tôi dùng user-level funnel vì quyết định liên quan đến người dùng mới; session-level funnel sẽ trả lời một câu hỏi khác và có thể đếm lặp người dùng.”

### 3.5. 2:45–3:45 — Chỉ trình bày insight quan trọng

Mỗi insight nên có bốn thành phần:
1. Observation: con số hoặc pattern quan sát được.
2. Comparison: so với nhóm, thời kỳ hoặc baseline nào?
3. Uncertainty/limitation: sample, interval hoặc bias nào có thể ảnh hưởng?
4. Implication: điều này thay đổi ưu tiên ra sao?

Không đọc mọi hàng trong dashboard. Chọn insight có khả năng làm thay đổi quyết định.

### 3.6. 3:45–4:30 — Đề xuất hành động có thể kiểm chứng

Một recommendation nên trả lời:
- Làm gì?
- Nhắm vào population/segment nào?
- Vì sao evidence ủng hộ bước tiếp theo?
- Ai sở hữu hành động?
- Metric chính và guardrails nào sẽ theo dõi?
- Khi nào review?

Nếu dữ liệu chỉ mô tả khác biệt, đề xuất nên là nghiên cứu thêm hoặc chạy thử nghiệm; đừng nhảy thẳng đến rollout toàn bộ.

### 3.7. 4:30–5:00 — Nêu giới hạn và phần việc của bạn

Kết thúc bằng một giới hạn có ý nghĩa và một đóng góp cá nhân cụ thể:
> Kết quả hiện tại cho thấy **[observation]**, nhưng chưa chứng minh **[causal claim]** vì **[limitation]**. Tôi trực tiếp phụ trách **[phần việc]** và bước tiếp theo là **[validation/action]**.

Câu kết như vậy thể hiện bạn hiểu bằng chứng đến đâu và biết phải làm gì tiếp theo.

## 4. Chuẩn bị một metric contract trước khi lên slide

Mọi câu hỏi về mẫu số đều quay lại metric contract. Hãy tạo một trang ngắn định nghĩa metric trước khi thiết kế chart.

### 4.1. Các trường bắt buộc

| Trường | Nội dung cần ghi |
|---|---|
| Metric name/ID | Tên ổn định và version |
| Business purpose | Metric hỗ trợ quyết định nào |
| Population | Đối tượng đủ điều kiện |
| Unit/grain | User/session/order/transaction |
| Numerator | Điều kiện đạt outcome |
| Denominator | Tập hợp đủ điều kiện |
| Inclusion/exclusion | Điều kiện đưa vào hoặc loại ra |
| Time window | Khoảng thời gian quan sát |
| Event ordering | Nếu đo journey/funnel |
| Dedup/identity | Logical key và identity rule |
| Snapshot/as-of | Mốc dữ liệu đã hoàn chỉnh |
| Missing/censoring | Missing được xử lý ra sao |
| Owner/source | Người sở hữu và lineage |

### 4.2. Công thức phải nhất quán với grain

Với conversion rate:

\[
Conversion =
\frac{\text{Số đơn vị trong denominator đạt outcome}}
{\text{Tổng số đơn vị đủ điều kiện trong denominator}}
\]

Numerator phải là tập con của denominator, cùng unit và cùng phạm vi thời gian. Nếu denominator là users nhưng numerator là events, tỷ lệ không còn ý nghĩa như user conversion.

Ví dụ:
- User conversion: số users hoàn tất / số eligible users.
- Session conversion: số sessions có giao dịch / số eligible sessions.
- Order refund rate: số orders có ít nhất một refund / số eligible orders.
- Refund amount rate: tổng tiền refund / tổng captured amount.

Hai metric cuối cùng có thể cùng mang tên “refund rate” trong báo cáo thiếu chuẩn hóa nhưng đo hai đại lượng khác nhau. Portfolio cần ghi rõ định nghĩa.

### 4.3. Ví dụ contract: first booking conversion

Giả sử dự án nghiên cứu người dùng mới trong một marketplace giả lập:

| Thành phần | Định nghĩa minh họa |
|---|---|
| Population | Users có first eligible session trong tháng1 |
| Unit | User |
| Denominator | Unique eligible users trong cohort |
| Numerator | Users có first booking completed trong vòng7 ngày từ entry |
| Window | 7×24 giờ sau entry |
| Exclusion | Internal/test accounts, bot traffic theo rule đã duyệt |
| Dedup | Một user một lần trong denominator và numerator |
| Snapshot | Chỉ cohort đủ ít nhất7 ngày follow-up |
| Missing | Không có event chỉ được tính là không đạt khi tracking completeness đã xác nhận |

Nếu có10.000 eligible users và1.428 users hoàn tất booking trong7 ngày:

\[
Conversion = \frac{1.428}{10.000} = 14,28\%
\]

Mẫu số10.000 là eligible users, không phải số sessions, listing views hoặc số người còn hoạt động vào cuối tuần.

### 4.4. Khi nào cần mẫu số khác?

- Câu hỏi “bao nhiêu người mới kích hoạt?” → denominator là eligible new users.
- Câu hỏi “mỗi session có khả năng chuyển đổi thế nào?” → denominator là eligible sessions.
- Câu hỏi “mỗi booking start hoàn tất bao nhiêu?” → denominator là eligible booking starts.
- Câu hỏi “tỷ lệ hoàn trên các đơn đã thanh toán?” → denominator là orders hoặc captured amount tùy metric.
- Câu hỏi “retention trong nhóm đã activation?” → denominator là activated users đủ maturity.
- Câu hỏi “churn trong nhóm có nguy cơ rời đi?” → denominator là population at risk theo định nghĩa churn.

Không chọn denominator chỉ vì bảng có sẵn cột để chia. Hãy bắt đầu từ câu hỏi và unit của quyết định.


## 5. Trả lời phản biện về mẫu số

Người phỏng vấn thường hỏi mẫu số để kiểm tra bạn có hiểu population và measurement hay chỉ nhớ con số trên dashboard. Câu trả lời tốt bắt đầu bằng định nghĩa, sau đó giải thích vì sao định nghĩa phù hợp với business question.

### 5.1. Khung trả lời bốn bước

Khi được hỏi “Vì sao bạn dùng mẫu số này?”, hãy trả lời theo thứ tự:

1. **Decision:** metric hỗ trợ quyết định nào?
2. **Eligible population:** ai/cái gì có cơ hội tạo outcome?
3. **Unit and window:** đo theo user/session/order và trong khoảng thời gian nào?
4. **Alternative:** nếu dùng mẫu số khác thì câu hỏi thay đổi ra sao?

Ví dụ:
> Tôi dùng unique eligible users làm mẫu số vì câu hỏi là tỷ lệ người dùng mới hoàn tất booking, mỗi người chỉ được tính một lần. Tôi lấy users có first eligible session trong cohort và theo dõi outcome trong7 ngày. Nếu dùng sessions làm mẫu số, metric sẽ đo xác suất chuyển đổi của một session; một người có nhiều sessions sẽ có trọng số lớn hơn. Đó là một metric hữu ích khác, nhưng không trả lời câu hỏi user activation.

### 5.2. Những câu hỏi mẫu số thường gặp

| Câu hỏi phản biện | Điều người phỏng vấn muốn kiểm tra | Điểm cần trả lời |
|---|---|---|
| Vì sao không dùng sessions? | Unit of analysis | Business question ở user hay session grain |
| Có tính user nhiều lần không? | Dedup/identity | Stable user key, anonymous-to-known merge, retry |
| Vì sao loại test accounts? | Eligibility | Rule xác định trước và áp dụng nhất quán |
| Người chưa đủ7 ngày có được tính không? | Maturity/right censoring | Chỉ so cohort đủ follow-up hoặc dùng phương pháp phù hợp |
| Không có event có nghĩa là không convert? | Missingness | Chỉ kết luận không convert khi tracking complete |
| Có tính người đã convert trước khi vào cohort? | Entry condition | First conversion vs repeat conversion |
| Mẫu số thay đổi theo tháng vì sao? | Population stability | Eligibility, channel mix, source coverage, seasonality |
| Có cộng các rate của từng segment không? | Aggregation | Dùng tổng numerator/tổng denominator, không cộng tỷ lệ |

### 5.3. Phân biệt count, rate và weighted rate

Giả sử hai channel có kết quả:

| Channel | Converted users | Eligible users | Conversion |
|---|---:|---:|---:|
| Organic | 90 | 100 | 90% |
| Paid | 20 | 50 | 40% |
| **Total** | **110** | **150** | **73,3%** |

Overall conversion:

\[
\frac{90+20}{100+50}=\frac{110}{150}=73,3\%
\]

Không lấy trung bình đơn giản của90% và40% thành65%, vì hai channel có denominator khác nhau. Trung bình không trọng số chỉ trả lời câu hỏi về “trung bình của hai tỷ lệ channel”, không phải tỷ lệ conversion của toàn bộ users.

### 5.4. Simpson's paradox và mix shift

Tỷ lệ tổng có thể đảo chiều khi composition của các segment thay đổi. Ví dụ minh họa:

| Version | Segment high-intent | Segment low-intent | Overall |
|---|---:|---:|---:|
| A | 9/10 = 90% | 18/90 = 20% | 27/100 = 27% |
| B | 72/90 = 80% | 1/10 = 10% | 73/100 = 73% |

A có tỷ lệ cao hơn B trong cả hai segment, nhưng overall thấp hơn vì A có nhiều low-intent users hơn, còn B có phần lớn high-intent users. Đây là hiệu ứng composition, không phải phép chứng minh A kém hơn.

Khi thấy overall thay đổi bất ngờ:
- So sánh denominator và tỷ trọng từng segment.
- Tính rate trong các segment được xác định trước.
- Dùng weighted aggregate theo population thực.
- Nếu cần so sánh đã điều chỉnh, nêu rõ model/standardization và population chuẩn.
- Không chọn segment sau khi nhìn kết quả chỉ để tạo câu chuyện thuận lợi.

### 5.5. Mẫu số cho retention và churn

Retention cần xác định:
- Cohort anchor, ví dụ ngày activation đầu tiên.
- Eligible users trong cohort.
- Return event có ý nghĩa, không dùng event vô nghĩa chỉ để tăng retention.
- Period definition, ví dụ W1 từ ngày7 đến trước ngày14.
- Cohort maturity và late-arrival cutoff.
- Classic, rolling hay unbounded retention.

Với W4 classic retention:

\[
W4 =
\frac{\text{Users trong cohort có return event ở tuần4}}
{\text{Users trong cohort đủ điều kiện và đủ maturity}}
\]

Người chưa đủ follow-up không được mặc định là churned. Nếu đưa cohort chưa mature vào denominator, tỷ lệ có thể bị thấp giả tạo.

### 5.6. Mẫu số khi có nhiều lần giao dịch hoặc hoàn tiền

- Order conversion: denominator là eligible orders/booking starts, không phải unique users nếu một user có thể tạo nhiều orders.
- Refund incidence: numerator là số orders có ít nhất một successful refund; denominator là eligible paid orders.
- Refund amount rate: numerator là tổng successful refund amount; denominator là captured amount.
- Repeat purchase rate: cần xác định user cohort và thời hạn quan sát; không lấy số repeat orders chia cho số users rồi gọi là tỷ lệ users repeat.

Hãy gọi đúng tên metric. “Tỷ lệ hoàn đơn” và “tỷ lệ giá trị tiền hoàn” không thể thay thế nhau.

## 6. Nhận diện và giải thích bias

Bias là cơ chế khiến dữ liệu quan sát hoặc quy trình thu thập làm kết quả lệch khỏi đại lượng bạn muốn hiểu. Đừng chỉ liệt kê tên bias. Hãy nói nó có thể tác động vào population, measurement, comparison hoặc interpretation ở đâu.

### 6.1. Bảng bias thường gặp

| Bias | Dấu hiệu trong dự án | Cách kiểm tra/giảm thiểu |
|---|---|---|
| Selection bias | Chỉ phân tích users tự chọn tham gia hoặc đã qua một bước | So sánh included/excluded; xác định population trước |
| Survivorship bias | Chỉ giữ users còn hoạt động hoặc records còn tồn tại | Giữ cả cohort ban đầu và outcome của người rời đi |
| Non-response bias | Người trả lời survey khác người không trả lời | So sánh response rate theo segment; weighting/sensitivity |
| Measurement bias | Event không được log nhất quán giữa device/version | Audit instrumentation, schema và source coverage |
| Confounding | Nhóm khác nhau về channel, intent, region, promotion | Stratification, adjustment hoặc thiết kế causal phù hợp |
| Time/seasonality bias | Hai giai đoạn có holidays, campaigns hoặc supply khác nhau | So sánh cùng calendar periods, trend và control |
| Attrition bias | Mất follow-up khác nhau giữa nhóm | Theo dõi missing follow-up, bounds/sensitivity |
| Data leakage | Feature chứa thông tin chỉ có sau outcome | Chốt prediction time; loại future information |
| Post-treatment bias | Điều chỉnh theo biến bị tác động bởi treatment | Xác định causal graph/estimand trước khi chọn covariates |

### 6.2. Selection bias

Ví dụ: bạn muốn hiểu retention của toàn bộ người đăng ký nhưng chỉ phân tích users đã hoàn tất booking đầu tiên. Nhóm đã activation thường có intent, nhu cầu và trải nghiệm khác với nhóm chưa activation.

Cách nói đúng:
> Phân tích này mô tả retention trong nhóm users đã activation. Nó không đại diện trực tiếp cho tất cả signups. Để trả lời câu hỏi về toàn bộ signups, tôi sẽ giữ signup cohort làm population và đo activation cùng retention theo lifecycle.

Không thể “sửa” selection bias chỉ bằng cách tăng sample size. Sample lớn hơn có thể làm ước lượng chính xác hơn cho population bị chọn sai.

### 6.3. Survivorship bias

Ví dụ: phân tích chi tiêu chỉ trên customers còn active tại thời điểm trích xuất sẽ bỏ người đã churn. Average spend của nhóm còn lại có thể cao hơn mức của cohort ban đầu.

Cách kiểm tra:
- Đối chiếu số cohort entrants với số records còn lại.
- Xác định lý do record biến mất: churn, deletion, account merge hay data pipeline.
- Giữ cohort membership độc lập với việc user còn active.
- Báo rõ snapshot và cách xử lý deleted/merged identities.

### 6.4. Measurement bias và instrumentation gaps

Nếu event tracking trên iOS thiếu một event nhưng Android log đầy đủ, funnel comparison giữa hai device có thể phản ánh tracking coverage thay vì behavior.

Kiểm tra:
- Event volume theo app version/device/source.
- Missing/null rate của required fields.
- Event schema changes và rollout date.
- Reconciliation với backend/source-of-truth.
- Tỷ lệ duplicate, late-arriving và out-of-order events.

Không dùng missing event làm bằng chứng user không thực hiện hành động nếu tracking chưa đáng tin.

### 6.5. Confounding và mix shift

Một biến confounder liên quan cả group/exposure và outcome. Ví dụ, paid campaign có thể tập trung ở region có supply thấp; retention paid thấp hơn organic có thể phản ánh region mix, không phải channel tự gây ra retention thấp.

Nên:
1. Liệt kê các yếu tố có thể ảnh hưởng cả group và outcome.
2. Kiểm tra sự khác nhau về composition.
3. So sánh trong segment có common support.
4. Chọn adjustment strategy dựa trên causal question và thời điểm biến được đo.
5. Báo cả raw và adjusted result, cùng assumptions.

Adjustment không bảo đảm xóa được confounding do biến không quan sát hoặc đo lường sai.

### 6.6. Trả lời khi chưa đo được bias

Đừng nói “không có bias” chỉ vì chưa thấy vấn đề. Có thể trả lời:
> Tôi đã kiểm tra các nguồn bias có thể quan sát được gồm [A, B, C]. Dữ liệu hiện tại chưa cho phép loại trừ [D]. Vì vậy, tôi giới hạn kết luận ở [scope] và đề xuất [additional validation]. Đây là rủi ro còn lại, không phải điều tôi đã chứng minh là không tồn tại.

## 7. Phân biệt mô tả, dự báo và nhân quả

Một portfolio cần cho thấy bạn biết loại bằng chứng nào hỗ trợ loại phát biểu nào.

### 7.1. Thang mức độ kết luận

| Loại phân tích | Câu hỏi | Cách diễn đạt phù hợp |
|---|---|---|
| Descriptive | Điều gì đã xảy ra? | “Tỷ lệ quan sát được là…” |
| Diagnostic | Khác biệt đi cùng yếu tố nào? | “Nhóm A có rate thấp hơn; khác biệt đi cùng…” |
| Predictive | Có thể dự báo điều gì? | “Model dự báo…, với validation…” |
| Causal | Can thiệp có làm outcome thay đổi? | “Ước lượng tác động là…, dưới thiết kế/assumptions…” |

Correlation, feature importance hoặc model accuracy không tự chứng minh causality.

### 7.2. Khi nào có thể nói về causal effect?

**Randomized experiment** có thể hỗ trợ kết luận nhân quả khi:
- Treatment/control được randomize đúng đơn vị.
- Assignment và exposure được ghi nhận chính xác.
- Không có interference nghiêm trọng giữa units.
- Attrition và missing outcome không làm lệch comparison.
- Phân tích tuân theo estimand đã định trước.
- Sample size, stopping rule và multiple testing được xử lý hợp lý.

Thông thường, báo cáo intention-to-treat (ITT) theo nhóm được randomize. Không chỉ so sánh những người thực sự sử dụng feature, vì compliance là hành vi sau randomization và có thể tạo selection bias.

**Quasi-experiment/observational causal design** cần assumptions cụ thể:
- Difference-in-differences: parallel trends hợp lý, không có shock khác biệt cùng lúc, composition ổn định.
- Regression discontinuity: cutoff không bị thao túng, units gần cutoff đủ comparable.
- Matching/weighting: đo được confounders quan trọng, common support/positivity và model specification được kiểm tra.
- Interrupted time series: đủ điểm trước/sau, trend/seasonality và các thay đổi đồng thời được xem xét.

Một kỹ thuật thống kê không biến dữ liệu observational thành randomized data. Cần nói rõ estimand, assumptions và sensitivity checks.

### 7.3. Ngôn ngữ kết luận an toàn

| Tránh nói | Nên nói |
|---|---|
| “Feature làm retention tăng” khi chỉ so sánh trước/sau | “Retention tăng sau rollout; chưa tách được ảnh hưởng seasonality/campaign.” |
| “Paid channel gây churn” từ cohort comparison | “Paid cohort có retention thấp hơn; mix và selection có thể giải thích một phần.” |
| “Model chứng minh nguyên nhân” | “Model tìm thấy association/predictive signal; causal effect cần thiết kế khác.” |
| “A/B test chắc chắn chứng minh” | “Randomized estimate hỗ trợ causal interpretation nếu randomization, measurement và assumptions đạt.” |
| “Không có bias” | “Các checks đã chạy không phát hiện [loại cụ thể]; rủi ro còn lại là…” |

### 7.4. Trả lời câu hỏi “Bạn chứng minh nhân quả bằng cách nào?”

Cấu trúc:
1. Nêu thiết kế: randomized experiment hay observational.
2. Nêu treatment, control, unit of assignment và outcome.
3. Nêu estimand, ví dụ ITT difference.
4. Nêu checks: randomization balance, sample ratio mismatch, tracking, attrition, guardrails.
5. Nêu assumptions/limitations.
6. Nói điều gì sẽ khiến bạn đổi kết luận.

Nếu chỉ có dữ liệu quan sát:
> Tôi chưa chứng minh causal effect. Phân tích hiện tại cho thấy association trong dữ liệu quan sát. Tôi đã điều chỉnh/stratify theo [measured factors], nhưng vẫn có thể còn unobserved confounding. Để xác định tác động, bước tiếp theo là randomized test hoặc quasi-experimental design với assumptions có thể kiểm tra.

## 8. Khung trả lời câu hỏi khó trong phỏng vấn

Khi bị hỏi phản biện, tránh trả lời dài theo cảm tính. Dùng cấu trúc **Direct answer → Definition → Evidence → Limitation/next check**.

1. **Direct answer:** trả lời thẳng có/không hoặc nêu quyết định.
2. **Definition:** nhắc lại metric, population, grain hoặc design.
3. **Evidence:** đưa số liệu/check cụ thể.
4. **Limitation/next check:** nêu điều chưa biết và cách kiểm tra tiếp.

Ví dụ:
> Có, tôi đã loại duplicate transactions khỏi metric. Logical key là transaction_id; tôi kiểm payload fields trước khi deduplicate. Sample có một key TX-204 lặp cùng payload, nên giữ một logical transaction và lưu audit count. Nếu cùng ID nhưng amount/status khác nhau, tôi quarantine thay vì chọn ngẫu nhiên.

Nếu không nhớ một con số, đừng đoán. Nói bạn cần kiểm tra source/query và nêu logic bạn biết. Trung thực về một chi tiết chưa nhớ tốt hơn một con số bịa.

## 9. Ví dụ bài trình bày năm phút

Case sau là **minh họa hoàn toàn bằng dữ liệu synthetic**, không phải kết quả vận hành của doanh nghiệp thật. Hãy dùng nó để luyện cấu trúc, sau đó thay bằng dự án bạn thực sự đã làm.

### 9.1. Brief dự án

**Business question:** Trong hành trình đặt dịch vụ đầu tiên, users rơi rụng ở bước nào để Product biết nơi cần nghiên cứu trải nghiệm?

**Population:** 10.000 users mới có first eligible session trong kỳ nghiên cứu.

**Unit:** Unique user.

**Window:** Strict ordered funnel trong7 ngày từ entry.

**Stages:**

| Stage | Unique users | Step conversion |
|---|---:|---:|
| Eligible entry | 10.000 | 100% |
| Search submitted | 7.000 | 70% |
| Listing viewed | 5.600 | 80% |
| Booking started | 2.800 | 50% |
| Booking confirmed | 1.680 | 60% |
| Booking completed | 1.428 | 85% |

End-to-end completion:

\[
\frac{1.428}{10.000}=14,28\%
\]

Các stage dùng unique users, event order và một window cố định. Step conversion chia users ở stage sau cho users ở stage ngay trước đó. End-to-end completion chia completed users cho eligible entrants.

### 9.2. Bài nói mẫu

> Đội sản phẩm muốn biết người dùng mới rời khỏi hành trình đặt dịch vụ ở đâu để quyết định nên ưu tiên nghiên cứu trải nghiệm nào. Tôi xây dựng một strict funnel từ first eligible session đến booking completed, với cửa sổ bảy ngày.
>
> Population gồm10.000 users mới đủ điều kiện; unit là unique user. Một user chỉ được tính một lần ở mỗi stage, và event ở stage sau phải xảy ra sau stage trước. Tôi dùng completed users chia cho eligible entrants làm end-to-end metric. Kết quả là1.428 trên10.000, tương đương14,28%.
>
> Tôi chuẩn hóa event IDs, kiểm tra duplicate delivery, identity keys, timestamp order và tracking coverage. Sau đó tôi tạo user-level journey table bằng SQL, rồi dùng Python để đối soát counts và trực quan hóa conversion từng bước. Cách làm này tránh việc một user có nhiều sessions làm phồng denominator.
>
> Bước listing viewed sang booking started có conversion50%; 2.800 trong5.600 users không tiến tới booking start trong window. Đây là điểm rơi rụng lớn nhất theo cả count và rate trong case. Tuy nhiên, funnel chỉ cho thấy nơi hành trình dừng lại; nó chưa cho biết nguyên nhân. Người dùng có thể thiếu thông tin, giá không phù hợp, không có slot, hoặc event tracking chưa ghi nhận đầy đủ.
>
> Tôi đề xuất kiểm tra instrumentation và phân tích thêm theo device, region và availability; tiếp theo phỏng vấn hoặc usability test users dừng ở listing. Nếu tìm được một thay đổi cụ thể có cơ chế hợp lý, đội có thể thử nghiệm với primary metric là booking-start conversion và guardrails như cancellation, failed payment và complaint rate.
>
> Một scenario tăng listing-to-start conversion từ50% lên55% tương ứng280 booking starts bổ sung. Nếu downstream rates60% và85% giữ nguyên, phép tính cho khoảng143 completed bookings. Đây là scenario arithmetic, không phải causal estimate hay forecast. Tôi phụ trách metric definition, SQL journey model và validation; giới hạn chính là dữ liệu funnel quan sát chưa xác định lý do users rời đi. Bước tiếp theo là xác minh nguyên nhân trước khi quyết định rollout.

### 9.3. Vì sao bài nói này có thể bảo vệ được?

- **Mẫu số rõ:** 10.000 eligible unique users, không phải tổng sessions.
- **Numerator rõ:** 1.428 users có booking completed trong7 ngày.
- **Grain rõ:** một user một lần ở mỗi stage.
- **Order rõ:** event stage sau xảy ra sau stage trước.
- **Window rõ:** 7×24 giờ từ entry.
- **Finding cụ thể:** listing→start conversion50%, drop-off2.800 users.
- **Causal language đúng:** gọi là observed drop-off, không gọi là nguyên nhân.
- **Recommendation kiểm chứng được:** instrumentation, research, rồi experiment.
- **Scenario có điều kiện:** downstream rates giữ nguyên; không hứa kết quả.

## 10. Bộ câu hỏi phản biện và cách trả lời

### 10.1. Mẫu số và metric

**Hỏi: “Tại sao mẫu số là10.000 users?”**

> Vì câu hỏi là tỷ lệ người dùng mới hoàn tất booking. Tôi xác định population bằng first eligible session, dùng unique user làm unit và chỉ đưa users đủ điều kiện vào denominator. Nếu câu hỏi là session conversion, tôi sẽ dùng eligible sessions và đặt tên metric khác.

**Hỏi: “Nếu một user có nhiều sessions thì sao?”**

> Với user-level metric, identity resolution gom các sessions của cùng user vào một journey theo rule đã định. User chỉ được tính một lần. Tôi vẫn có thể phân tích session-level conversion riêng, nhưng không trộn hai grain trong cùng một tỷ lệ.

**Hỏi: “Vì sao numerator không phải số bookings?”**

> Vì metric này đo tỷ lệ users có ít nhất một booking completed. Nếu dùng số bookings, một user có nhiều bookings có thể đóng góp nhiều lần và numerator không còn cùng unit với denominator. Tôi sẽ tạo booking-level conversion riêng nếu business question cần đo booking attempts.

**Hỏi: “Có bao gồm người đã convert trước khi vào cohort không?”**

> Không, nếu mục tiêu là first booking conversion. Tôi xác định first-time eligibility và loại users đã có completed booking trước entry. Nếu đo repeat booking, tôi dùng một population và event definition khác.

**Hỏi: “Người chưa đủ bảy ngày follow-up được tính thế nào?”**

> Họ chưa mature cho metric seven-day conversion. Tôi loại khỏi denominator của cohort report đã chốt hoặc đánh dấu pending theo snapshot policy. Không mặc định họ là non-converters.

**Hỏi: “Không có event thì có nghĩa là không xảy ra?”**

> Chỉ khi tracking coverage và source completeness đã được xác nhận. Nếu event ingestion thiếu hoặc trễ, absence of event là unknown, không phải bằng chứng hành động không xảy ra.

**Hỏi: “Vì sao không lấy trung bình các conversion rates theo channel?”**

> Overall rate là tổng numerator chia tổng denominator. Trung bình không trọng số của segment rates trả lời một câu hỏi khác và có thể sai khi segment sizes khác nhau.

### 10.2. Bias và tính đại diện

**Hỏi: “Bạn kiểm tra selection bias như thế nào?”**

> Tôi so sánh population included và excluded theo các đặc điểm quan sát được, kiểm tra eligibility rules và xác định rõ scope của kết luận. Nếu chỉ phân tích activated users, tôi không khái quát kết quả sang toàn bộ signups.

**Hỏi: “Bạn có thể loại trừ survivorship bias không?”**

> Tôi kiểm tra cohort entrants so với users còn trong extract, lý do records biến mất và cách account merge/deletion được xử lý. Tôi không thể khẳng định loại trừ mọi survivorship bias nếu source không giữ lịch sử đầy đủ; giới hạn đó cần được ghi trong report.

**Hỏi: “Có thể so sánh Paid và Organic trực tiếp không?”**

> Có thể mô tả raw rates, nhưng không diễn giải channel là nguyên nhân. Tôi sẽ kiểm tra campaign, region, device, intent, promotion và calendar mix; nếu cần, báo adjusted comparison kèm assumptions hoặc thiết kế holdout/experiment.

**Hỏi: “Bạn xử lý Simpson's paradox ra sao?”**

> Tôi kiểm tra segment composition và so sánh rates trong các strata được xác định theo business logic. Tôi báo cả overall weighted rate và segment rates; nếu standardize, tôi nêu population weights được dùng. Không chọn segment sau khi nhìn kết quả để tạo một kết luận mong muốn.

**Hỏi: “Bạn biết tracking không làm lệch kết quả bằng cách nào?”**

> Tôi kiểm tra event volume theo app version/device, required fields, schema changes, duplicate và late events; đồng thời reconcile với backend source-of-truth. Nếu coverage khác nhau giữa groups, tôi giới hạn kết luận hoặc sửa instrumentation trước.

### 10.3. Nhân quả và experiment

**Hỏi: “Funnel cho thấy listing là nguyên nhân làm users rời đi phải không?”**

> Không. Funnel xác định điểm drop-off quan sát được, không xác định nguyên nhân. Tôi dùng nó để chọn nơi nghiên cứu; cần qualitative research hoặc experiment để kiểm tra mechanism.

**Hỏi: “Retention tăng sau rollout, vậy feature có hiệu quả?”**

> Chưa thể kết luận chỉ từ before/after. Campaign, seasonality, acquisition mix, supply hoặc tracking có thể thay đổi cùng thời điểm. Tôi cần control group hoặc causal design phù hợp.

**Hỏi: “Nếu A/B test có p-value dưới0,05 thì sao?”**

> Tôi sẽ xem effect size và confidence interval, primary metric có được đăng ký trước không, randomization và sample ratio mismatch, missing outcomes, multiple testing và guardrails. Statistical significance không đồng nghĩa business significance.

**Hỏi: “Bạn có thể phân tích theo users đã thực sự dùng feature không?”**

> Có thể làm descriptive adoption analysis, nhưng so sánh adopters với non-adopters có selection bias vì adoption xảy ra sau assignment. Với randomized test, primary causal estimate thường là ITT theo nhóm được randomize.

**Hỏi: “Điều gì khiến bạn đổi kết luận?”**

> Nếu reconciliation cho thấy denominator thiếu, tracking coverage lệch giữa groups, confidence interval còn bao gồm các effect trái chiều quan trọng, hoặc mutation test làm lộ lỗi dedup/join, tôi sẽ rút lại hoặc giới hạn kết luận và chạy lại analysis.

### 10.4. Ownership và reproducibility

**Hỏi: “Bạn trực tiếp làm phần nào?”**

> Tôi tách rõ phần mình sở hữu: [metric contract/SQL model/data QA/statistical analysis/dashboard]. Những phần do teammate hoặc stakeholder cung cấp được ghi riêng. Tôi có thể mở query/notebook và giải thích các quyết định chính.

**Hỏi: “Nếu chạy lại ngày mai kết quả thay đổi?”**

> Tôi kiểm tra snapshot, late-arriving events, source restatement, identity merge và model version. Báo cáo cần lưu as-of date, query/notebook version và data lineage để giải thích thay đổi.

**Hỏi: “Bạn đã thử cách nào nhưng không dùng?”**

> Tôi nêu phương án, lý do không phù hợp với câu hỏi hoặc assumptions, và trade-off. Ví dụ, session-level funnel có thể hữu ích cho UX diagnostics nhưng không phù hợp làm primary metric khi quyết định là user activation.

## 11. Cách xử lý khi không biết câu trả lời ngay

Người phỏng vấn không mong bạn biết mọi thứ thuộc lòng. Họ muốn thấy bạn không bịa và biết cách điều tra.

Dùng ba câu:
1. “Tôi chưa có con số đó trong phần trình bày, nên tôi không muốn đoán.”
2. “Tôi sẽ kiểm tra [bảng/query/definition] vì nó quyết định [metric/assumption].”
3. “Nếu kết quả là [A], cách diễn giải là [X]; nếu là [B], tôi sẽ [Y].”

Ví dụ:
> Tôi chưa nhớ chính xác số users bị loại vì missing identity. Tôi sẽ kiểm tra identity-resolution audit table theo cùng snapshot với funnel. Nếu missingness tập trung ở một device hoặc acquisition source, conversion có thể bị lệch; khi đó tôi sẽ báo coverage và giới hạn comparison trước khi kết luận.

Nếu người phỏng vấn chỉ ra lỗi thực sự:
- Xác nhận phần họ chỉ ra là hợp lý.
- Nói rõ ảnh hưởng có thể có đến kết quả.
- Đề xuất cách sửa và kiểm tra lại.
- Không cố bảo vệ một con số đã biết là sai.

## 12. Đóng gói dự án để người xem kiểm tra được

Một portfolio không chỉ là slide đẹp. Người xem cần có đường đi từ business question đến kết quả có thể tái lập.

### 12.1. Cấu trúc project page

| Thành phần | Nội dung |
|---|---|
| Project summary | Business problem, audience, decision |
| Scope | Population, period, geography/product scope |
| Metric contract | Unit, numerator, denominator, window, exclusions |
| Data sources | Source descriptions, lineage, synthetic/public status |
| Data quality | Duplicate, missingness, reconciliation, limitations |
| Method | SQL, Python/R, statistical approach and rationale |
| Findings | 2–3 findings, uncertainty, segment context |
| Recommendation | Action, owner, expected validation |
| Limitations | Bias, causal boundaries, coverage |
| Reproducibility | Run steps, package versions, query/notebook references |

### 12.2. Gợi ý cấu trúc thư mục

~~~text
project/
  README.md
  docs/
    business-brief.md
    metric-contract.md
    data-dictionary.md
    methodology.md
    limitations.md
  sql/
    01_source_checks.sql
    02_model.sql
    03_metrics.sql
  notebooks/
    01_quality_checks.ipynb
    02_analysis.ipynb
  outputs/
    figures/
    summary-tables/
  presentation/
    five-minute-deck.pdf
~~~

Không cần dùng đúng cấu trúc này nếu project nhỏ. Điều quan trọng là README chỉ dẫn cách hiểu kết quả và cách tái lập; notebook không nên là nơi duy nhất chứa định nghĩa metric.

### 12.3. README mở đầu nên trả lời

- Vấn đề kinh doanh là gì?
- Người dùng kết quả là ai?
- Metric chính được định nghĩa ra sao?
- Dataset là public, synthetic hay được phép chia sẻ?
- Cần môi trường/package nào để chạy?
- Chạy query/notebook theo thứ tự nào?
- Expected output và validation checks là gì?
- Giới hạn quan trọng nhất là gì?

### 12.4. Bằng chứng ownership

Dùng câu chủ động và cụ thể:
- “Tôi định nghĩa metric contract và review với Product owner.”
- “Tôi viết SQL để tạo user-level dataset và kiểm tra join cardinality.”
- “Tôi dùng pandas để reconcile numerator/denominator với source table.”
- “Tôi thiết kế chart và memo cho quyết định ưu tiên.”
- “Tôi đề xuất bước experiment, nhưng không trực tiếp triển khai rollout.”

Tránh ghi “chúng tôi làm tất cả” nếu người phỏng vấn cần hiểu contribution của bạn. Cũng không nhận phần việc teammate làm là của mình.

## 13. Thiết kế slide cho phần trình bày năm phút

Năm phút thường chỉ cần năm slide. Mỗi slide nên có một headline mang thông điệp; phần giải thích chi tiết nằm trong speaker notes hoặc appendix.

| Slide | Headline mẫu | Nội dung |
|---|---|---|
| 1. Decision | “Cần xác định điểm rơi rụng lớn nhất trong first booking journey” | Business context, decision owner |
| 2. Metric | “14,28% eligible new users hoàn tất booking trong7 ngày” | Population, grain, numerator/denominator, window |
| 3. Method | “Strict user-level funnel được kiểm tra thứ tự và tracking coverage” | Source, dedup, quality checks, method |
| 4. Finding | “Listing→booking start có conversion50%” | Funnel counts/rates, uncertainty/limitations |
| 5. Action | “Nghiên cứu friction rồi thử nghiệm thay đổi có guardrails” | Recommendation, scenario, causal limit, next step |

### 13.1. Quy tắc thiết kế biểu đồ

- Ghi rõ đơn vị và denominator ngay trên chart hoặc caption.
- Hiển thị counts cùng rates khi volume quan trọng.
- Không dùng trục bị cắt làm chênh lệch nhỏ trông lớn.
- Dùng chung scale khi so sánh các cohort/segment.
- Ghi thời gian, timezone, snapshot và metric version.
- Không dùng màu sắc như bằng chứng significance.
- Với estimate, hiển thị confidence interval hoặc uncertainty phù hợp.
- Chỉ đưa một thông điệp chính lên mỗi chart.
- Tránh dashboard screenshot quá nhỏ hoặc chữ không đọc được.
- Không để người xem tự đoán sample size.

### 13.2. Appendix để trả lời câu hỏi sâu

Chuẩn bị sẵn các slide phụ nhưng không trình bày trong năm phút trừ khi được hỏi:
1. Metric contract và denominator logic.
2. Data model/grain và join diagram.
3. Data quality checks và reconciliation.
4. Segment rates, sample sizes và confidence intervals.
5. Bias audit và causal assumptions.
6. SQL/notebook links và reproducibility steps.

Appendix giúp trả lời câu hỏi mà không làm phần mở đầu quá dài.

## 14. Luyện tập và quản lý thời gian

### 14.1. Ba vòng rehearsal

**Vòng1 — Kể câu chuyện:** trình bày không nhìn slide. Nếu không thể nói business question và primary metric trong một phút, project scope còn quá rộng.

**Vòng2 — Dùng slide:** bấm giờ thật, ghi âm hoặc quay video. Cắt phần mô tả công cụ nếu không giúp người nghe hiểu quyết định hoặc bằng chứng.

**Vòng3 — Phản biện:** nhờ người khác hỏi về denominator, bias, causality, missing data, ownership và cách tái lập. Trả lời trong30–60 giây rồi mở appendix khi cần.

### 14.2. Cách phân bổ thời gian khi bị ngắt

Nếu interviewer đặt câu hỏi ở phút thứ ba:
- Trả lời trực tiếp câu hỏi.
- Không cố nói hết script đã chuẩn bị.
- Tóm tắt phần còn lại bằng một insight, một recommendation và một limitation.
- Hỏi xem họ muốn đi sâu vào metric, method hay result nào.

Khả năng điều chỉnh theo người nghe quan trọng hơn việc đọc hết từng slide.

### 14.3. Tự chấm sau mỗi lần luyện

- Tôi có nói business decision trong30 giây đầu không?
- Tôi có nói chính xác numerator và denominator không?
- Người nghe có phân biệt được count với rate không?
- Tôi có trình bày ít nhất một data quality check không?
- Tôi có phân biệt observation với causal claim không?
- Recommendation có gắn với evidence và next step không?
- Tôi có nói rõ phần việc của mình không?
- Tôi có kết thúc trong năm phút không?

## 15. Những lỗi làm phần trình bày kém thuyết phục

| Lỗi | Vì sao gây vấn đề | Cách sửa |
|---|---|---|
| Mở đầu bằng “Tôi dùng Python, SQL, Tableau…” | Công cụ chưa cho biết business value | Mở bằng quyết định cần hỗ trợ |
| Nêu conversion mà không nói mẫu số | Không thể đánh giá metric | Nêu population, unit, numerator, denominator |
| Trộn user và session counts | Rate không cùng grain | Chọn unit và dedup trước khi tính |
| Chỉ đưa phần trăm, không đưa counts | Che sample size và volume | Hiển thị n/N bên cạnh rate |
| Lấy trung bình các segment rates | Có thể sai overall rate | Aggregate numerator/denominator |
| Loại người inactive khỏi denominator | Survivorship bias | Giữ cohort entrants đủ điều kiện |
| Gọi correlation là nguyên nhân | Overclaim | Dùng ngôn ngữ association hoặc thiết kế causal |
| Nói “không có bias” | Không có kiểm tra nào chứng minh mọi bias bằng0 | Nêu bias đã kiểm và rủi ro còn lại |
| Đưa quá nhiều chart | Người nghe không nhớ insight | Chọn tối đa ba findings |
| Nhận toàn bộ công việc nhóm | Ownership không rõ | Tách phần cá nhân và phần phối hợp |
| Giấu limitation | Làm giảm độ tin cậy khi bị hỏi | Chủ động nêu một limitation và next check |
| Scenario được nói như forecast | Giả định bị hiểu là cam kết | Gọi rõ là scenario arithmetic và nêu điều kiện |

## 16. Template một trang để chuẩn bị trước phỏng vấn

Điền template sau cho dự án thật của bạn:

**Tên dự án:** [Tên ngắn, mô tả outcome]

**Business decision:** [Ai cần quyết định điều gì?]

**Primary question:** [Một câu hỏi phân tích có thể trả lời]

**Population and unit:** [Ai đủ điều kiện? Đếm theo user/session/order?]

**Primary metric:** [Tên metric]

**Numerator:** [Điều kiện đạt outcome]

**Denominator:** [Tập hợp đủ điều kiện]

**Window and snapshot:** [Khoảng quan sát, as-of date]

**Data sources and quality:** [Nguồn, grain, dedup, missingness, reconciliation]

**Method:** [SQL/Python/R/statistical design và lý do]

**Finding 1:** [Observation + comparison + n/N]

**Finding 2:** [Observation + uncertainty/limitation]

**Recommendation:** [Action + owner + next validation]

**Bias risks:** [Hai rủi ro lớn nhất và cách kiểm tra]

**Causal boundary:** [Điều gì chưa thể kết luận?]

**My contribution:** [Phần việc cá nhân có bằng chứng]

**Reproducibility:** [README/query/notebook/run steps]

**One-minute answer to “why this denominator?”:** [Population + unit + numerator/denominator + alternative]

**One-minute answer to “is this causal?”:** [Design + evidence + assumptions + limit]

## 17. Rubric tự đánh giá

Chấm mỗi tiêu chí từ0 đến4: 0 = không thể giải thích; 1 = nói chung chung; 2 = có định nghĩa nhưng thiếu bằng chứng; 3 = rõ và có evidence; 4 = rõ, có thể tái lập và nêu được trade-off.

| Tiêu chí | Điểm tối đa |
|---|---:|
| Business question và decision context | 4 |
| Population, grain và denominator | 4 |
| Data quality và reproducibility | 4 |
| Phương pháp và lý do lựa chọn | 4 |
| Findings, counts, rates và uncertainty | 4 |
| Bias awareness | 4 |
| Causal interpretation | 4 |
| Recommendation và next step | 4 |
| Ownership và communication | 4 |
| Thời lượng và cấu trúc | 4 |
| **Tổng** | **40** |

Gợi ý diễn giải:
- **34–40:** Có thể trình bày; luyện thêm các câu hỏi bất ngờ.
- **27–33:** Câu chuyện tương đối rõ; cần củng cố một vài phần metric, bias hoặc evidence.
- **18–26:** Cần làm rõ scope, denominator và logic kết luận trước khi luyện nói.
- **0–17:** Quay lại business question và metric contract; chưa nên đầu tư thời gian vào slide.

Điểm số chỉ là công cụ tự phản hồi, không phải tiêu chuẩn tuyển dụng phổ quát.

## 18. Bài tập luyện trình bày và phản biện

### Phần A — Trình bày trong năm phút

1. Chọn một dự án bạn thực sự đã làm. Viết business question thành một câu gắn với quyết định.
2. Xác định primary metric, population, unit, numerator, denominator và window.
3. Viết phần mở đầu30 giây, không nhắc công cụ.
4. Tóm tắt data quality thành hai checks có ảnh hưởng trực tiếp đến metric.
5. Chọn hai findings; mỗi finding phải có count/rate và comparison.
6. Viết một recommendation với owner, next step và validation metric.
7. Viết câu limitation trong20 giây, không phủ nhận toàn bộ giá trị phân tích.
8. Ghi rõ ba phần việc cá nhân và hai phần việc do người khác sở hữu.
9. Chuyển bài nói thành năm slide, mỗi slide chỉ có một headline.
10. Ghi âm và hoàn thành phần trình bày trong năm phút.

### Phần B — Phản biện mẫu số

11. Một report có1.000 sessions và200 users. Bạn cần đo user conversion; denominator nào phù hợp và vì sao?
12. Có100 eligible users, 20 completed bookings; 10 users chưa đủ follow-up7 ngày. Bạn sẽ báo cáo thế nào?
13. Hai channel có90/100 và20/50 converted users. Tính overall rate và giải thích vì sao không lấy trung bình hai tỷ lệ.
14. Một user tạo ba booking starts, một booking completed. Nếu metric là user conversion và booking conversion, hai mẫu số khác nhau thế nào?
15. Một dashboard tính refund rate bằng số refund records chia số orders. Hãy nêu câu hỏi cần hỏi trước khi chấp nhận metric.

### Phần C — Bias và nhân quả

16. Retention được tính chỉ trên users còn active ở cuối kỳ. Bias nào có thể xuất hiện và denominator cần sửa ra sao?
17. Paid cohort có conversion thấp hơn Organic; Paid campaign tập trung ở region có supply thấp. Những kiểm tra nào cần chạy?
18. Retention tăng sau rollout notification và đồng thời có campaign lớn. Vì sao before/after chưa đủ?
19. Một A/B test có p-value0,03 nhưng cancellation tăng. Bạn có khuyến nghị rollout không? Nêu cách đánh giá.
20. Bạn phát hiện tracking event ở iOS bị thiếu trong hai tuần. Cách phản hồi và giới hạn kết luận thế nào?

## 19. Gợi ý đáp án và tiêu chí tự đối chiếu

1. Câu hỏi phải nêu đối tượng, outcome và quyết định; ví dụ “Xác định bước nào trong first-booking journey cần ưu tiên nghiên cứu để tăng completed bookings.”
2. Mọi thành phần phải cùng unit. Numerator là tập con denominator; window và eligibility phải xác định trước.
3. Nói về vấn đề và quyết định; công cụ chỉ xuất hiện sau khi người nghe hiểu câu hỏi.
4. Ví dụ: kiểm duplicate logical event và timestamp order; hoặc reconcile completed booking với backend ledger.
5. Mỗi finding có n/N, rate, comparison group/time và limitation.
6. Action cần gắn evidence; owner và validation metric phải rõ.
7. Nêu một giới hạn cụ thể, ảnh hưởng đến kết luận và bước kiểm chứng tiếp theo.
8. Dùng động từ có thể kiểm chứng: define, query, validate, analyze, visualize, present; không nhận phần việc teammate.
9. Mỗi slide một thông điệp; định nghĩa và sensitivity checks để trong appendix.
10. Dùng đồng hồ; nếu quá giờ, bỏ chi tiết công cụ hoặc supporting chart, không bỏ denominator/limitation.
11. Dùng100 unique eligible users nếu business question là user conversion. 1.000 sessions chỉ phù hợp session conversion.
12. Chỉ tính users đã mature cho seven-day outcome hoặc báo mature denominator riêng và nêu10 pending users. Không coi họ là non-converters.
13. Overall=\((90+20)/(100+50)=110/150=73,3\%\). Trung bình không trọng số65% không phản ánh tổng users vì denominators khác nhau.
14. User conversion: users có ít nhất một completed booking / eligible users. Booking conversion: completed booking IDs / eligible booking-start IDs, với lifecycle mapping theo booking_id.
15. Hỏi numerator có phải orders có ít nhất một successful refund hay refund records? Denominator là paid orders hay tất cả orders? Có tính partial/multiple refunds? Nếu đo amount rate, dùng total refund amount / captured amount.
16. Survivorship bias. Giữ toàn bộ eligible cohort entrants đủ maturity trong denominator, kể cả người không còn active; xử lý deletion/identity merge theo policy.
17. So sánh region, campaign, device, promotion, intent và supply; kiểm overlap/common support, raw và adjusted rates; tránh gọi channel là nguyên nhân nếu chỉ observational.
18. Campaign và các thay đổi đồng thời có thể giải thích một phần lift. Cần control group hoặc causal design; kiểm pre-trends nếu dùng DiD.
19. Không quyết định chỉ từ p-value. Xem effect size, CI, primary metric, pre-registered guardrails, cancellation impact và business trade-off. Nếu guardrail breach có ý nghĩa, không rollout theo primary metric đơn lẻ.
20. Báo instrumentation gap, xác định population/device/time affected, reconcile với backend và không diễn giải missing events thành non-conversion. Recompute nếu có thể; nếu không, giới hạn kỳ và segment comparison.

## 20. Checklist cuối cùng trước buổi phỏng vấn

- [ ] Dự án trả lời một business decision rõ ràng.
- [ ] Tôi có thể mô tả scope trong một câu.
- [ ] Tôi biết population, unit/grain, numerator và denominator.
- [ ] Tôi biết vì sao mẫu số này phù hợp hơn các lựa chọn khác.
- [ ] Numerator và denominator cùng unit, window và eligibility.
- [ ] Tôi biết cách xử lý duplicate, identity, missing và immature observations.
- [ ] Tôi có ít nhất một data quality check có thể trình bày.
- [ ] Tôi phân biệt count, rate, weighted aggregate và segment mix.
- [ ] Tôi đã xem xét selection, survivorship, measurement và confounding.
- [ ] Tôi không gọi association là causal effect.
- [ ] Nếu là experiment, tôi hiểu assignment, ITT, primary metric và guardrails.
- [ ] Tôi có hai hoặc ba findings có evidence và uncertainty.
- [ ] Recommendation có owner và next validation.
- [ ] Tôi phân biệt phần việc cá nhân với phần việc của nhóm.
- [ ] Query/notebook và metric contract có thể tái lập.
- [ ] Dữ liệu trong portfolio được phép chia sẻ hoặc đã synthetic/anonymized đúng cách.
- [ ] Tôi có appendix cho denominator, bias và causal assumptions.
- [ ] Tôi đã luyện trả lời câu hỏi khó trong30–60 giây.
- [ ] Bài nói kết thúc trong năm phút.

## 21. Tổng kết

Một phần trình bày portfolio mạnh bắt đầu bằng quyết định kinh doanh, không bắt đầu bằng danh sách công cụ. Trong năm phút, người nghe cần hiểu câu hỏi, population, metric, dữ liệu, phương pháp, hai hoặc ba findings, recommendation và giới hạn quan trọng nhất. Các chi tiết kỹ thuật sâu hơn nên có trong appendix để bạn có thể mở ra khi được hỏi.

Câu hỏi về mẫu số kiểm tra bạn có hiểu đơn vị đo và population hay không. Câu hỏi về bias kiểm tra bạn có nhận ra cơ chế khiến dữ liệu lệch hay không. Câu hỏi về nhân quả kiểm tra bạn có phân biệt observation với causal evidence hay không. Hãy trả lời bằng định nghĩa, evidence và limitation cụ thể; nếu chưa biết, nêu cách kiểm tra thay vì đoán.

Với ví dụ synthetic trong bài, 1.428/10.000 eligible users hoàn tất booking trong7 ngày, tương đương14,28%. Listing→booking start có conversion50% và drop-off2.800 users. Kết quả giúp xác định điểm cần nghiên cứu, nhưng không tự chứng minh nguyên nhân. Scenario tăng5 percentage points cho khoảng143 completed bookings nếu downstream rates giữ nguyên; đây là phép tính giả định, không phải causal estimate hay forecast.

**Nguyên tắc cuối:** nói đúng điều dữ liệu cho phép, chỉ nhận phần việc mình thực hiện, và luôn biết bước kiểm chứng tiếp theo. Đó là cách biến một dự án trong portfolio thành bằng chứng về năng lực phân tích và khả năng ra quyết định.
