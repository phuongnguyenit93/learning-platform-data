# Đánh giá cỡ mẫu, thời gian quan sát và sai lệch phân bổ nhóm

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, thử nghiệm A/B giúp so sánh hai biến thể của một hành vi hoặc trải nghiệm bằng cách phân bổ đối tượng đủ điều kiện vào nhóm đối chứng và nhóm thử nghiệm. Kết quả chỉ đáng tin khi nhóm chọn cỡ mẫu phù hợp, quan sát đủ lâu để bao phủ chu kỳ nghiệp vụ và phân bổ người dùng công bằng giữa các nhóm.

Một thử nghiệm có thể cho thấy biến thể B có tỷ lệ chuyển đổi cao hơn A chỉ vì nhóm B nhận nhiều người dùng có ý định mua hàng hơn, chạy đúng vào ngày cao điểm hoặc ghi nhận dữ liệu tốt hơn. Ngược lại, thử nghiệm có thể bỏ lỡ một cải thiện thực sự vì số mẫu quá ít hoặc kết thúc trước khi người dùng hoàn tất hành trình. Do đó, cần thiết kế phương pháp đo trước khi bật flag và không điều chỉnh quy tắc theo kết quả đang quan sát.

Bài học này trình bày cách xác định metric chính, baseline, mức cải thiện tối thiểu có ý nghĩa (MDE), mức ý nghĩa thống kê và statistical power; ước lượng số mẫu cho từng nhóm; chuyển cỡ mẫu thành thời gian quan sát; nhận diện sample ratio mismatch (SRM) và các nguồn sai lệch phân bổ; đồng thời thiết kế thử nghiệm phù hợp với feature flag, Canary và progressive delivery.

## 1. Xác định câu hỏi và đơn vị thử nghiệm

Trước khi tính cỡ mẫu, cần xác định rõ câu hỏi mà thử nghiệm muốn trả lời. Ví dụ: “Phiên bản checkout mới có làm tăng tỷ lệ thanh toán thành công không?” là câu hỏi cụ thể hơn “Phiên bản mới có tốt hơn không?”.

Một kế hoạch A/B cần xác định:

- **Giả thuyết:** thay đổi nào được kỳ vọng tạo ra kết quả gì và vì sao?
- **Biến thể A (control):** trải nghiệm hoặc hành vi hiện tại làm mốc so sánh.
- **Biến thể B (treatment):** trải nghiệm hoặc hành vi mới cần đánh giá.
- **Đối tượng đủ điều kiện:** người dùng, tenant, phiên hoặc request nào được phép tham gia.
- **Đơn vị phân bổ (randomization unit):** đơn vị được gán vào nhóm, thường là user ID, account ID, tenant ID hoặc session ID.
- **Đơn vị phân tích:** đơn vị được dùng để tính metric; cần phù hợp với đơn vị phân bổ hoặc có phương pháp xử lý tương quan.
- **Metric chính:** một kết quả chính dùng để trả lời giả thuyết, ví dụ conversion rate hoặc tỷ lệ thanh toán thành công.
- **Guardrail:** chỉ số bảo vệ như error rate, latency, refund rate hoặc tỷ lệ khiếu nại.
- **Thời gian quy đổi kết quả:** cửa sổ attribution để một đối tượng có đủ thời gian hoàn thành hành động sau khi được tiếp xúc.

Đơn vị phân bổ cần phản ánh cách người dùng trải nghiệm sản phẩm. Nếu một người đăng nhập trên nhiều thiết bị, phân bổ theo session có thể khiến cùng người đó thấy cả A và B. Nếu các nhân viên trong cùng tenant dùng chung quy trình hoặc dữ liệu, phân bổ theo user có thể tạo nhiễm chéo giữa nhóm; phân bổ theo tenant có thể phù hợp hơn.

## 2. Chọn metric và baseline

### 2.1. Metric chính và guardrail

Metric chính phải đo trực tiếp kết quả của giả thuyết. Không nên chọn một chỉ số dễ tăng nhưng không phản ánh giá trị thật. Ví dụ, thay đổi trang thanh toán có thể tăng số lần nhấn nút nhưng không tăng số giao dịch hoàn tất.

| Mục tiêu | Metric chính có thể dùng | Guardrail cần theo dõi |
|---|---|---|
| Cải thiện checkout | Tỷ lệ thanh toán thành công trên user đủ điều kiện | Tỷ lệ lỗi thanh toán, latency, refund và đơn hàng trùng |
| Cải thiện tìm kiếm | Tỷ lệ tìm thấy kết quả hữu ích hoặc tỷ lệ click có ý nghĩa | Latency tìm kiếm, zero-result rate, tải search backend |
| Tăng mức sử dụng tính năng | Tỷ lệ user hoàn thành hành động mục tiêu | Crash rate, error rate, tỷ lệ bỏ dở và khiếu nại |
| Thay đổi quy trình onboarding | Tỷ lệ hoàn thành onboarding trong cửa sổ định trước | Thời gian hoàn thành, lỗi xác thực và tỷ lệ bỏ cuộc |

Nên xác định một metric chính trước khi chạy. Nếu chọn nhiều metric chính rồi chỉ báo cáo metric có kết quả tốt, nguy cơ dương tính giả tăng lên. Các metric phụ vẫn hữu ích để giải thích cơ chế và theo dõi tác động, nhưng cần ghi rõ vai trò của chúng.

### 2.2. Baseline

Baseline là mức hiện tại của metric trên nhóm đối tượng tương tự và trong điều kiện tương đương. Với metric chuyển đổi nhị phân, baseline có thể là tỷ lệ user hoàn tất hành động:

\[
p_0=\frac{\text{Số user hoàn tất hành động}}{\text{Số user đủ điều kiện}}
\]

Ví dụ, nếu 10.000 user đủ điều kiện có 1.000 user thanh toán thành công, baseline conversion rate là 10%.

Baseline nên lấy từ dữ liệu gần đây, có chất lượng và phản ánh mùa vụ, phân khúc, nền tảng cùng điều kiện vận hành của thử nghiệm. Nếu baseline thay đổi mạnh theo ngày hoặc chiến dịch, cần dùng dữ liệu dài hơn hoặc phân tầng theo các nhóm đã định trước.

Không dùng baseline tổng thể khi đối tượng thử nghiệm khác đáng kể với toàn bộ traffic. Ví dụ, thử nghiệm chỉ áp dụng cho người dùng mới trên mobile thì baseline cần gần với người dùng mới trên mobile, không phải toàn bộ user desktop và mobile.

## 3. MDE, mức ý nghĩa và statistical power

### 3.1. Minimum Detectable Effect (MDE)

MDE là mức thay đổi nhỏ nhất mà nhóm muốn có khả năng phát hiện bằng thử nghiệm. MDE phải có ý nghĩa thực tế về sản phẩm hoặc kinh doanh, không chỉ là một con số thuận tiện để giảm cỡ mẫu.

Nếu baseline là 10%:

- MDE tuyệt đối 1 điểm phần trăm nghĩa là phát hiện thay đổi từ 10% lên 11%.
- MDE tương đối 10% nghĩa là phát hiện thay đổi từ 10% lên 11% (mức tăng tương đối 10%).
- MDE tuyệt đối 0,5 điểm phần trăm nghĩa là phát hiện thay đổi từ 10% lên 10,5%.

Luôn ghi rõ MDE là chênh lệch tuyệt đối hay tương đối. Hai cách diễn đạt có thể gây nhầm lẫn khi baseline nhỏ.

MDE nhỏ hơn thường cần nhiều mẫu hơn. Không nên chọn MDE lớn chỉ để hoàn tất thử nghiệm nhanh nếu mức cải thiện nhỏ hơn vẫn có giá trị đáng kể.

### 3.2. Significance level (alpha)

Alpha là xác suất chấp nhận rủi ro dương tính giả theo thiết kế kiểm định khi giả thuyết không có khác biệt thực sự vẫn đúng. Mức thường dùng là 0,05 cho kiểm định hai phía, nhưng có thể cần điều chỉnh khi kiểm tra nhiều metric, nhiều biến thể hoặc nhiều phân khúc.

Alpha 0,05 không có nghĩa kết quả có 95% xác suất đúng. Nó là đặc tính của quy trình kiểm định dưới các giả định thống kê, không phải xác suất trực tiếp rằng giả thuyết sản phẩm là đúng.

### 3.3. Statistical power (1 - beta)

Power là xác suất phát hiện được hiệu ứng ở mức MDE đã chọn nếu hiệu ứng đó thực sự tồn tại. Mức thường dùng là 80% hoặc 90%. Power thấp làm tăng nguy cơ bỏ lỡ cải thiện thật (false negative).

Power cao hơn cần cỡ mẫu lớn hơn. Khi quyết định power, cân nhắc chi phí bỏ lỡ một cải thiện, thời gian thu thập traffic và chi phí vận hành thử nghiệm.

### 3.4. Kiểm định một phía hay hai phía

Kiểm định hai phía thường phù hợp khi cả tăng và giảm đều quan trọng: phiên bản mới có thể tốt hơn hoặc tệ hơn. Kiểm định một phía chỉ phù hợp khi hướng còn lại thực sự không liên quan đến câu hỏi và quy tắc đã được xác định trước. Không đổi từ hai phía sang một phía sau khi nhìn thấy kết quả để làm p-value nhỏ hơn.

## 4. Ước lượng cỡ mẫu cho metric chuyển đổi

Với hai nhóm độc lập có tỷ lệ chuyển đổi, một công thức xấp xỉ thường dùng cho cỡ mẫu mỗi nhóm là:

\[
n\approx\frac{\left[z_{1-\alpha/2}\sqrt{2\bar p(1-\bar p)}+z_{1-\beta}\sqrt{p_A(1-p_A)+p_B(1-p_B)}\right]^2}{(p_B-p_A)^2}
\]

Trong đó:

- `p_A` là tỷ lệ chuyển đổi kỳ vọng của nhóm control.
- `p_B` là tỷ lệ chuyển đổi kỳ vọng của nhóm treatment tại mức MDE.
- `p̄ = (p_A + p_B) / 2`.
- `α` là mức ý nghĩa thống kê; `β` là xác suất bỏ lỡ hiệu ứng.
- `z` là phân vị của phân phối chuẩn tương ứng với alpha và power.
- `n` là số đơn vị phân tích cần có trong mỗi nhóm.

Công thức giả định hai nhóm độc lập, phân bổ gần cân bằng và quan sát một metric nhị phân theo cách nhất quán. Đây là ước lượng lập kế hoạch; khi triển khai thực tế, nên dùng công cụ thống kê phù hợp với thiết kế, phương pháp kiểm định và điều chỉnh cho dữ liệu không độc lập hoặc mất mẫu.

### 4.1. Ví dụ tính cỡ mẫu

Giả sử checkout hiện có baseline 10%. Nhóm muốn phát hiện mức tăng tuyệt đối 1 điểm phần trăm, từ 10% lên 11%, với:

- Alpha hai phía: 0,05.
- Power: 80%.
- Phân bổ: 50% control, 50% treatment.

Các giá trị gần đúng: `z(1 - alpha/2) = 1,96` và `z(1 - beta) = 0,84`. Thay vào công thức cho kết quả xấp xỉ 14.700 user đủ điều kiện trong mỗi nhóm.

| Thành phần | Giá trị ví dụ |
|---|---:|
| Baseline control | 10% |
| Tỷ lệ treatment tại MDE | 11% |
| MDE tuyệt đối | 1 điểm phần trăm |
| Alpha hai phía | 0,05 |
| Power | 80% |
| Cỡ mẫu mỗi nhóm (xấp xỉ) | 14.700 |
| Tổng cỡ mẫu | 29.400 |

Nếu dự kiến 10% đối tượng bị loại do dữ liệu thiếu hoặc không đủ điều kiện phân tích, cần tăng số lượng tuyển vào. Ước lượng đơn giản là `14.700 / 0,90 ≈ 16.334` đối tượng mỗi nhóm. Tuy nhiên, không nên loại đối tượng sau khi phân bổ tùy theo kết quả; tiêu chí loại phải được xác định trước và báo cáo minh bạch.

### 4.2. Metric liên tục

Với metric liên tục như giá trị đơn hàng trung bình hoặc thời gian xử lý, có thể dùng công thức xấp xỉ cho hai nhóm có phương sai tương đương:

\[
n\approx\frac{2\sigma^2(z_{1-\alpha/2}+z_{1-\beta})^2}{\delta^2}
\]

Trong đó `σ` là độ lệch chuẩn của metric và `δ` là chênh lệch tối thiểu muốn phát hiện. Metric có phân phối lệch mạnh, nhiều giá trị ngoại lệ hoặc nhiều số 0 có thể cần phương pháp khác, biến đổi dữ liệu hoặc bootstrap. Không áp dụng công thức cho metric liên tục nếu giả định của nó không phù hợp.

### 4.3. Phân bổ không cân bằng

Phân bổ 50/50 thường cho hiệu quả thống kê tốt nhất khi hai nhóm có chi phí và phương sai tương tự. Chia 90/10 có thể giảm số người tiếp xúc với biến thể mới, phù hợp với Canary hoặc thử nghiệm rủi ro cao, nhưng để đạt cùng power thường cần tổng mẫu lớn hơn và thời gian dài hơn.

Nếu nhóm treatment chỉ chiếm tỷ lệ `r`, cần tính cỡ mẫu theo tỷ lệ phân bổ thực tế, không dùng kết quả của thiết kế 50/50 rồi kỳ vọng vẫn đủ power. Với các thử nghiệm theo tenant hoặc cluster, còn phải điều chỉnh cho tương quan giữa các đơn vị trong cùng cluster.

## 5. Cỡ mẫu phải tính theo đơn vị phân bổ và mức độ tương quan

Nếu phân bổ theo user nhưng mỗi user tạo nhiều session hoặc nhiều request, các quan sát trong cùng user thường không độc lập. Đếm từng request như một mẫu độc lập có thể làm cỡ mẫu trông lớn hơn thực tế và khiến sai số chuẩn bị đánh giá thấp.

Một số tình huống:

- **Phân bổ theo user:** metric nên được tổng hợp theo user hoặc dùng mô hình xử lý nhiều quan sát trong cùng user.
- **Phân bổ theo account/tenant:** số tenant mới là số đơn vị độc lập gần đúng; hàng nghìn user trong vài tenant không tương đương hàng nghìn tenant.
- **Phân bổ theo cluster** như cửa hàng, vùng hoặc nhóm nhân viên: cần tính tương quan nội cụm (intracluster correlation).
- **Phân bổ theo session:** cùng một user có thể vào cả hai nhóm ở các session khác nhau; điều này có thể làm nhiễm chéo nếu hành vi kéo dài giữa session.

Với thiết kế cluster, một hệ số thiết kế thường dùng để điều chỉnh cỡ mẫu là:

\[
DE=1+(m-1)\rho
\]

Trong đó `m` là kích thước cluster trung bình và `ρ` là hệ số tương quan nội cụm. Cỡ mẫu cần thiết có thể được nhân với `DE` để phản ánh lượng thông tin ít hơn do các quan sát trong cùng cluster tương quan với nhau. Đây là công thức đơn giản; cluster có kích thước khác nhau hoặc thiết kế phức tạp cần phương pháp tính chuyên biệt.

## 6. Tính thời gian quan sát từ lưu lượng thực tế

Cỡ mẫu cho biết cần bao nhiêu đơn vị; thời gian quan sát phụ thuộc tốc độ thu thập đơn vị đủ điều kiện ở từng nhóm.

\[
T_{sample}=\frac{n_{per\ group}}{U_{per\ group\ per\ day}}
\]

Trong đó `U` là số đơn vị đủ điều kiện mỗi ngày được phân bổ vào một nhóm. Thời gian thử nghiệm tối thiểu cần đáp ứng cả yêu cầu cỡ mẫu và yêu cầu bao phủ chu kỳ nghiệp vụ:

\[
T_{test}\geq\max(T_{sample},T_{business\ cycle})
\]

Ví dụ, cần 14.700 user mỗi nhóm; hệ thống có 10.000 user đủ điều kiện mỗi ngày và chia 50/50, tức khoảng 5.000 user mỗi nhóm mỗi ngày. Thời gian để đạt cỡ mẫu là `14.700 / 5.000 ≈ 2,94 ngày`. Tuy nhiên, nếu hành vi thay đổi theo ngày trong tuần, nhóm nên chạy ít nhất một chu kỳ đủ bảy ngày, miễn là không có guardrail bị vi phạm.

| Yếu tố | Cần xem xét |
|---|---|
| Lưu lượng đủ điều kiện | Dùng user/tenant/session đủ điều kiện, không dùng tổng request của toàn hệ thống |
| Tỷ lệ phân bổ | Tính số mẫu riêng cho từng nhóm theo split thực tế |
| Ngày trong tuần | Bao phủ ngày làm việc và cuối tuần nếu hành vi khác nhau |
| Chu kỳ lương, chiến dịch, mùa vụ | Tránh kết thúc trước khi có các giai đoạn có ảnh hưởng đáng kể |
| Attribution window | Chờ đủ thời gian để hành động xảy ra sau khi user được phân bổ |
| Độ trễ dữ liệu | Chờ pipeline analytics cập nhật trước khi kết luận |
| Tính mới lạ | Theo dõi hiệu ứng novelty khi người dùng mới tiếp xúc giao diện hoặc hành vi mới |

Không kéo dài thử nghiệm chỉ để chờ một kết quả thuận lợi và cũng không kết thúc sớm chỉ vì dashboard tạm thời cho thấy khác biệt. Thời gian và tiêu chí kết thúc cần được xác định trước.

## 7. Sai lệch phân bổ nhóm (allocation bias)

Sai lệch phân bổ xảy ra khi nhóm control và treatment khác nhau có hệ thống trước khi chịu tác động của biến thể, hoặc khi cơ chế gán nhóm khiến một số loại đối tượng có xác suất vào nhóm không như thiết kế. Khi đó, chênh lệch kết quả có thể đến từ thành phần nhóm thay vì tính năng.

### 7.1. Ngẫu nhiên hóa không đúng hoặc không ổn định

Các lỗi thường gặp:

- Dùng `random()` mỗi lần request khiến cùng một user luân phiên giữa A và B.
- Dùng thời gian, IP hoặc thứ tự request làm key phân bổ không ổn định.
- Gán nhóm sau khi đã biết kết quả hành vi, ví dụ chỉ phân bổ user hoàn thành bước đầu.
- Chỉ một số server/region có cấu hình flag khác nhau.
- Hash key có phân phối lệch hoặc bucket không đều.

Nên dùng phép gán ngẫu nhiên có thể tái lập bằng experiment ID và stable subject ID. Ví dụ, hash `experiment_id + user_id` thành bucket 0–9.999 rồi ánh xạ bucket vào control hoặc treatment theo tỷ lệ đã định. Giữ assignment ổn định trong suốt thử nghiệm và lưu lại experiment ID, variant, timestamp cùng đơn vị phân bổ.

### 7.2. Sample Ratio Mismatch (SRM)

SRM là hiện tượng tỷ lệ mẫu quan sát được khác đáng kể tỷ lệ phân bổ kỳ vọng. Ví dụ thiết kế 50/50 nhưng dữ liệu ghi nhận 56% control và 44% treatment. Đây là tín hiệu cảnh báo về randomization, logging, eligibility hoặc exposure; không nên bỏ qua và tiếp tục diễn giải lift như bình thường.

Với hai nhóm, có thể kiểm tra sơ bộ bằng thống kê chi-square:

\[
\chi^2=\sum_i\frac{(O_i-E_i)^2}{E_i}
\]

Trong đó `O_i` là số quan sát thực tế và `E_i` là số kỳ vọng theo tỷ lệ phân bổ. Với nhiều nhóm, bậc tự do thường là số nhóm trừ một. Dùng kiểm định phù hợp và ngưỡng cảnh báo đã xác định trước; không chỉ nhìn tỷ lệ phần trăm bằng mắt.

Ví dụ thiết kế 50/50 với 100.000 user đủ điều kiện thì kỳ vọng mỗi nhóm 50.000. Nếu quan sát 52.000 control và 48.000 treatment:

\[
\chi^2=\frac{(52.000-50.000)^2}{50.000}+\frac{(48.000-50.000)^2}{50.000}=160
\]

Giá trị này là dấu hiệu lệch rất lớn so với split kỳ vọng trong một kiểm định chi-square một bậc tự do. Nhóm cần điều tra trước khi phân tích hiệu quả tính năng.

### 7.3. Assignment khác exposure

Assignment là thời điểm một đơn vị được gán vào variant. Exposure là thời điểm đơn vị thực sự nhìn thấy hoặc sử dụng hành vi đang thử nghiệm. Hai sự kiện này khác nhau.

Nếu chỉ ghi nhận exposure khi user tương tác với tính năng, nhưng nhóm treatment có giao diện dễ tương tác hơn, phân tích chỉ những người đã exposure có thể tạo selection bias. Để đánh giá tác động theo thiết kế phân bổ ban đầu, thường cần phân tích theo **intention-to-treat (ITT)**: giữ đối tượng trong nhóm đã được gán, bất kể họ có thực sự sử dụng tính năng hay không. Có thể báo cáo thêm phân tích theo exposure như kết quả phụ, nhưng cần nêu rõ giới hạn nhân quả.

Ghi nhận assignment ngay khi đối tượng đủ điều kiện được phân bổ; ghi exposure riêng khi điều kiện hiển thị hoặc sử dụng thực sự xảy ra. Không ghi assignment chỉ sau khi có hành vi thành công.

## 8. Các nguồn sai lệch phổ biến và cách giảm thiểu

| Nguồn sai lệch | Ví dụ | Cách giảm thiểu |
|---|---|---|
| Khác biệt nền tảng | Treatment có nhiều mobile, control có nhiều desktop | Randomize trên toàn bộ population hoặc stratify theo platform đã định trước |
| Khác biệt địa lý/thời gian | Một nhóm nhận nhiều traffic từ khu vực có conversion cao | Phân bổ ngẫu nhiên trong từng strata và so sánh cùng cửa sổ |
| Bot/internal traffic | Nhóm có nhiều automation hoặc nhân viên nội bộ | Xác định tiêu chí loại trước khi randomize và áp dụng giống nhau |
| User nhiều thiết bị | Một người thấy cả A và B | Dùng account/user ID ổn định hoặc quy tắc identity resolution rõ ràng |
| Tenant dùng chung | User trong cùng tenant trao đổi hoặc chia sẻ dữ liệu | Randomize theo tenant/cluster nếu có interference |
| Exposure logging lệch | Một variant ghi event đầy đủ, variant kia mất event | Kiểm thử instrumentation đối xứng và so sánh assignment với exposure |
| Eligibility sau phân bổ | Chỉ tính user đã hoàn thành bước bị ảnh hưởng bởi treatment | Xác định eligibility trước khi assignment; phân tích ITT |
| Thay đổi split giữa chừng | Từ 50/50 sang 90/10 nhưng gộp dữ liệu không phân biệt giai đoạn | Ghi lại allocation version và phân tích theo thiết kế đã định |
| Nhiễm chéo giữa thử nghiệm | Cùng user tham gia hai experiment ảnh hưởng lẫn nhau | Dùng mutual exclusion hoặc thiết kế factorial có chủ đích |

Stratification (phân tầng) có thể giúp cân bằng các đặc điểm quan trọng như platform hoặc region. Tuy nhiên, không nên tạo quá nhiều strata nhỏ khiến mỗi ô có quá ít mẫu. Chỉ phân tầng theo các biến đã xác định trước và có lý do rõ ràng.

## 9. Kiểm soát peeking, multiple testing và stopping rule

### 9.1. Peeking — xem kết quả liên tục rồi dừng khi thuận lợi

Nếu nhóm kiểm tra p-value mỗi giờ và dừng ngay khi p-value nhỏ hơn 0,05, xác suất dương tính giả tổng thể có thể cao hơn mức alpha đã chọn. Quy tắc kiểm định thông thường giả định kế hoạch phân tích và thời điểm kết thúc được xác định trước.

Cách thực hành an toàn:

- Xác định trước cỡ mẫu hoặc thời gian kết thúc.
- Theo dõi guardrail vận hành liên tục để bảo vệ người dùng, nhưng không dùng p-value thông thường để tùy ý quyết định thắng sớm.
- Nếu cần quyết định tuần tự, dùng phương pháp sequential testing hoặc alpha-spending được thiết kế trước.
- Không đổi metric chính, MDE hoặc nhóm phân tích sau khi xem kết quả mà không ghi nhận đó là phân tích khám phá.

### 9.2. Multiple testing

Kiểm tra nhiều biến thể, nhiều metric hoặc nhiều phân khúc làm tăng xác suất tìm thấy một kết quả có vẻ có ý nghĩa chỉ do ngẫu nhiên. Có thể dùng điều chỉnh như Bonferroni cho các kiểm định xác nhận đơn giản, hoặc phương pháp phù hợp hơn với cấu trúc thử nghiệm. Cần phân biệt phân tích confirmatory đã đăng ký trước với phân tích exploratory dùng để hình thành giả thuyết mới.

### 9.3. Quy tắc dừng vì an toàn

Không cần chờ đủ cỡ mẫu nếu xuất hiện sự cố nghiêm trọng. Dừng hoặc tắt variant khi có dữ liệu sai, lộ thông tin, giao dịch sai, error rate vượt hard guardrail hoặc latency làm vi phạm SLO. Đây là quyết định bảo vệ vận hành, không phải kết luận thống kê rằng giả thuyết đã bị bác bỏ.

## 10. Phân bổ nhóm trong feature flag và progressive delivery

Feature flag có thể dùng để phân bổ user vào A/B. Để kết quả có ý nghĩa:

- Dùng assignment ổn định theo user/account/tenant phù hợp.
- Giữ nguyên variant cho cùng đơn vị trong suốt thử nghiệm.
- Lưu assignment và exposure event riêng biệt.
- Đảm bảo control và treatment đi qua cùng hạ tầng, instrumentation và điều kiện eligibility.
- Không để traffic routing vô tình thay đổi thành phần nhóm theo region hoặc backend.
- Tách mục tiêu A/B khỏi mục tiêu Canary vận hành.

Canary thường trả lời câu hỏi “phiên bản mới có an toàn về kỹ thuật khi nhận traffic không?”; A/B trả lời “biến thể nào tạo kết quả sản phẩm tốt hơn cho đối tượng được phân bổ?”. Canary có thể dùng tỷ lệ traffic nhỏ để kiểm soát rủi ro; A/B cần randomization và cỡ mẫu đủ để suy luận nhân quả. Một thử nghiệm có thể kết hợp hai cách nhưng phải tách metric vận hành và metric sản phẩm.

Trong module này, Recreate, Rolling Update, Blue-Green và Canary mô tả cách thay phiên bản hoặc chuyển traffic; A/B testing mô tả cách phân bổ đối tượng để đo tác động của biến thể. Có thể triển khai cùng một thử nghiệm A/B trên nền Rolling Update hoặc Blue-Green, nhưng cần giữ assignment ổn định khi backend thay đổi. Không dùng số Pod của Canary làm đơn vị phân bổ A/B, vì số instance không bảo đảm nhóm người dùng ngẫu nhiên và cân bằng.

## 11. Ví dụ thực hành: A/B cho trang checkout mới

Giả sử nhóm muốn kiểm tra giao diện checkout mới có tăng tỷ lệ thanh toán thành công không.

**Thiết kế:**

- Đối tượng: user mới đủ điều kiện thanh toán trên web và mobile.
- Đơn vị phân bổ: account ID để một người đăng nhập nhiều thiết bị vẫn thấy cùng variant.
- Control A: checkout hiện tại.
- Treatment B: checkout mới.
- Metric chính: tỷ lệ account đủ điều kiện có ít nhất một thanh toán thành công trong attribution window 24 giờ.
- Guardrail: error rate thanh toán, p95 latency, refund rate và tỷ lệ đơn hàng trùng.
- Split: 50/50.

**Cỡ mẫu:** baseline 10%, MDE tăng lên 11%, alpha hai phía 0,05 và power 80%. Ước lượng cần khoảng 14.700 account mỗi nhóm.

**Thời gian:** có 10.000 account đủ điều kiện mỗi ngày, khoảng 5.000 account mỗi nhóm. Cần gần ba ngày để đạt cỡ mẫu; nhóm chọn ít nhất bảy ngày để bao phủ cả ngày làm việc và cuối tuần, sau đó chờ attribution window 24 giờ cùng độ trễ dữ liệu trước khi khóa kết quả.

**Kiểm tra phân bổ:** sau khi phân bổ, nhóm kỳ vọng gần 50.000 account control và 50.000 treatment nếu tổng có 100.000 account. Dashboard kiểm tra SRM, tỷ lệ assignment theo platform/region, tỷ lệ exposure, event missing và số user duy nhất.

**Phân tích:** giữ tất cả account theo nhóm được gán ban đầu (ITT), so sánh conversion rate và khoảng tin cậy; đồng thời kiểm tra guardrail. Nếu SRM xuất hiện, dừng diễn giải kết quả và điều tra assignment/logging trước. Nếu guardrail nghiêm trọng bị vi phạm, tắt treatment ngay cả khi cỡ mẫu chưa đạt.

## 12. Checklist trước khi khởi chạy A/B

### Thiết kế thống kê

- [ ] Giả thuyết, control, treatment và metric chính đã được xác định.
- [ ] Baseline lấy từ population tương tự và dữ liệu đáng tin cậy.
- [ ] MDE được ghi rõ theo điểm phần trăm tuyệt đối hoặc phần trăm tương đối.
- [ ] Alpha, power và loại kiểm định đã được chọn trước.
- [ ] Cỡ mẫu được tính cho từng nhóm theo split thực tế.
- [ ] Đã điều chỉnh cho cluster, repeated measures hoặc phân bổ không cân bằng khi cần.

### Thời gian và dữ liệu

- [ ] Lưu lượng đủ điều kiện mỗi ngày được ước lượng theo từng nhóm.
- [ ] Thời gian chạy bao phủ chu kỳ tuần/mùa vụ phù hợp.
- [ ] Attribution window và độ trễ pipeline đã được tính đến.
- [ ] Assignment và exposure được ghi riêng.
- [ ] Metric được tính trên cùng định nghĩa và cùng cửa sổ cho cả hai nhóm.

### Phân bổ và vận hành

- [ ] Randomization key ổn định và phù hợp đơn vị trải nghiệm.
- [ ] Có kiểm tra SRM và cảnh báo khi split lệch.
- [ ] Eligibility, bot/internal traffic và tiêu chí loại đã được định nghĩa trước.
- [ ] Có kiểm tra cân bằng theo platform, region và phân khúc quan trọng.
- [ ] Không thay split, metric hoặc stopping rule tùy theo kết quả đang xem.
- [ ] Có guardrail và kill switch để dừng treatment khi gây hại.
- [ ] Có người sở hữu thử nghiệm, kế hoạch phân tích và cách ghi nhận quyết định.

Một thử nghiệm A/B đáng tin cần đủ mẫu để phát hiện mức cải thiện có ý nghĩa, đủ thời gian để bao phủ hành vi thực tế và cơ chế phân bổ không tạo khác biệt có hệ thống giữa các nhóm. Nếu sample ratio mismatch hoặc instrumentation không đáng tin, hãy sửa vấn đề trước khi diễn giải lift; kết quả đẹp từ một phép phân bổ sai không phải bằng chứng cho quyết định phát hành.
