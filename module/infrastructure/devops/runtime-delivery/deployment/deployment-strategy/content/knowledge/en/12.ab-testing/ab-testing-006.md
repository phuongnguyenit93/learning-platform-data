# Nhận diện tác động mùa vụ, thay đổi đồng thời và ảnh hưởng giữa các nhóm

**Chương: Thử nghiệm A/B**

Bài học thuộc dịch vụ `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. A/B testing so sánh kết quả giữa nhóm được áp dụng một thay đổi (Treatment) và nhóm giữ hành vi hiện tại (Control). Trong quá trình phát hành, nhóm có thể dùng thử nghiệm để đánh giá thay đổi về giao diện, thuật toán, giá, luồng checkout hoặc cấu hình runtime trước khi mở rộng.

Một chênh lệch giữa hai nhóm chưa chắc do thay đổi đang thử nghiệm tạo ra. Kết quả có thể bị ảnh hưởng bởi mùa vụ, ngày trong tuần, chiến dịch marketing, thay đổi sản phẩm diễn ra đồng thời, hoặc việc người dùng trong nhóm này tác động đến người dùng nhóm kia. Muốn kết luận đáng tin cậy, cần thiết kế phân nhóm và phân tích để nhận diện các nguồn ảnh hưởng đó trước khi mở rộng release.

## 1. Mô hình cơ bản của thử nghiệm A/B

Một thử nghiệm A/B có các thành phần:

- **Đơn vị phân nhóm (randomization unit):** đối tượng được gán vào Control hoặc Treatment, ví dụ user, tenant, cửa hàng, vùng hoặc phiên.
- **Control:** nhóm nhận trải nghiệm hiện tại.
- **Treatment:** nhóm nhận thay đổi cần đánh giá.
- **Exposure:** thời điểm và điều kiện một đơn vị thực sự có cơ hội trải nghiệm treatment.
- **Outcome metric:** chỉ số kết quả như tỷ lệ chuyển đổi, doanh thu, thời gian hoàn tất hoặc tỷ lệ lỗi.
- **Guardrail metric:** chỉ số bảo vệ như crash rate, latency, refund rate, khiếu nại hoặc tải hệ thống.

Luồng cơ bản:

~~~mermaid
flowchart TD
    A["Đủ điều kiện tham gia thử nghiệm"] --> B["Randomize theo đơn vị đã chọn"]
    B --> C["Control"]
    B --> D["Treatment"]
    C --> E["Thu thập outcome và guardrail"]
    D --> E
    E --> F["Kiểm tra chất lượng phân nhóm và dữ liệu"]
    F --> G["Phân tích chênh lệch cùng độ bất định"]
    G --> H["Quyết định tiếp tục, dừng hoặc mở rộng"]
~~~

Nếu randomize theo user, một user nên giữ nguyên nhóm qua các lần truy cập trong suốt thử nghiệm. Nếu gán lại nhóm mỗi request, cùng một người có thể nhìn thấy hai trải nghiệm, gây contamination và làm sai lệch outcome.

Khi phân tích, nên xác định trước estimand (hiệu ứng muốn đo). Một lựa chọn phổ biến là **Intention-to-Treat (ITT)**: phân tích theo nhóm đã được gán ban đầu, kể cả khi một số user không thực sự nhìn thấy tính năng do lỗi tải hoặc không quay lại. ITT giữ lợi ích của randomization; phân tích chỉ những người đã expose có thể bị selection bias nếu exposure phụ thuộc hành vi sau khi được gán.

## 2. Mùa vụ và thay đổi theo thời gian có thể làm sai kết luận

Hành vi người dùng thường biến động theo thời gian. Các nguồn phổ biến:

- Ngày trong tuần và cuối tuần.
- Giờ cao điểm, giờ thấp điểm hoặc múi giờ.
- Ngày nhận lương, ngày đầu/cuối tháng.
- Lễ, Tết, kỳ nghỉ, mùa tựu trường hoặc mùa mua sắm.
- Chiến dịch quảng cáo, khuyến mãi, thông báo hoặc sự kiện truyền thông.
- Chu kỳ thanh toán, gia hạn subscription hoặc lịch chạy batch.
- Thời tiết, sự kiện địa phương hoặc thay đổi nhu cầu theo mùa.
- Xu hướng tăng/giảm tự nhiên của sản phẩm theo thời gian.

Ví dụ, nhóm Treatment được mở vào tuần có chiến dịch giảm giá còn Control được đo ở tuần trước. Nếu Treatment có conversion cao hơn, không thể kết luận toàn bộ chênh lệch đến từ tính năng mới; chiến dịch giảm giá có thể là nguyên nhân.

### 2.1. Tránh so sánh hai giai đoạn thời gian khác nhau

Thiết kế yếu:

~~~text
Tuần 1: toàn bộ user dùng Control
Tuần 2: toàn bộ user dùng Treatment

Chênh lệch = Treatment - Control
~~~

Cách này trộn tác động treatment với xu hướng thời gian. Nếu tuần 2 có kỳ nghỉ, campaign hoặc traffic mix khác, phép so sánh không tách được các yếu tố đó.

Thiết kế tốt hơn là phân nhóm đồng thời:

~~~text
Cùng ngày, cùng khung giờ:
  User được randomize -> Control
  User được randomize -> Treatment

So sánh kết quả trong cùng cửa sổ thời gian
~~~

Khi Control và Treatment cùng hoạt động trong các khoảng thời gian tương đương, cả hai nhóm chịu phần lớn tác động chung của mùa vụ. Điều này giúp giảm confounding do calendar time.

### 2.2. Block randomization và stratification

Nếu outcome khác nhau mạnh theo vùng, nền tảng hoặc loại khách hàng, có thể phân tầng trước khi randomize.

Ví dụ:

| Stratum | Control | Treatment |
|---|---|---|
| Ngày thường, mobile | Randomize trong nhóm | Randomize trong nhóm |
| Ngày thường, web | Randomize trong nhóm | Randomize trong nhóm |
| Cuối tuần, mobile | Randomize trong nhóm | Randomize trong nhóm |
| Cuối tuần, web | Randomize trong nhóm | Randomize trong nhóm |

Trong mỗi stratum, chia đơn vị vào Control/Treatment theo tỷ lệ định trước. Khi phân tích, so sánh trong từng tầng hoặc đưa biến tầng vào mô hình để tăng độ chính xác.

Có thể block theo:

- Region hoặc timezone.
- Platform (web, iOS, Android).
- Loại khách hàng hoặc plan.
- Mức hoạt động trước thử nghiệm.
- Ngày trong tuần hoặc khung giờ nếu phân nhóm theo thời gian là một phần của thiết kế.

Không nên tạo quá nhiều tầng nhỏ khiến mỗi ô chỉ còn rất ít mẫu. Chỉ chọn biến phân tầng được xác định trước và có liên quan đến outcome hoặc thiết kế.

### 2.3. Bao phủ chu kỳ nghiệp vụ

Thời gian chạy thử nghiệm cần đủ để bao phủ chu kỳ có ý nghĩa. Một ứng dụng subscription có thể cần quan sát qua thời điểm gia hạn; sản phẩm bán lẻ có thể cần cả ngày thường và cuối tuần; hệ thống B2B có thể có lưu lượng chủ yếu trong giờ làm việc.

Không có quy tắc chung rằng mọi A/B test phải chạy đúng 7, 14 hoặc 28 ngày. Hãy xác định chu kỳ từ dữ liệu lịch sử và mục tiêu outcome. Đồng thời, tránh kéo dài thử nghiệm vô hạn chỉ để chờ một kết quả thuận lợi.

## 3. Thay đổi đồng thời (concurrent changes)

Trong thực tế, một sản phẩm có thể thay đổi nhiều thứ cùng lúc:

- Phiên bản ứng dụng mới được phát hành.
- Giá hoặc phí vận chuyển thay đổi.
- Marketing chạy chiến dịch mới.
- Thuật toán ranking hoặc recommendation được cập nhật.
- Database, cache hoặc API dependency được nâng cấp.
- Một experiment khác thay đổi cùng trang hoặc cùng luồng.
- Nội dung, thông báo hoặc chính sách sản phẩm được điều chỉnh.

Nếu một thay đổi chỉ tác động đến Treatment, hiệu ứng của nó có thể bị nhầm với treatment chính. Nếu cả hai nhóm cùng chịu một thay đổi, nó thường không tạo bias cho chênh lệch trong thử nghiệm ngẫu nhiên đồng thời, nhưng có thể làm thay đổi baseline, độ lớn hiệu ứng hoặc khả năng khái quát kết quả.

### 3.1. Change log cho từng thử nghiệm

Mỗi thử nghiệm nên có change log với:

| Trường | Nội dung |
|---|---|
| Change ID | Định danh thay đổi |
| Start / end time | Thời điểm bắt đầu và kết thúc |
| Scope | Service, route, user cohort, region hoặc platform |
| Affected group | Control, Treatment hay cả hai |
| Owner | Người hoặc nhóm phụ trách |
| Related release | Release ID, commit hoặc image digest |
| Expected impact | Metric có thể bị ảnh hưởng |
| Experiment overlap | Experiment nào đang chạy cùng thời điểm |

Change log giúp nhóm phân tích xác định một sự kiện có trùng với thay đổi metric hay không. Nó không thay thế randomization, nhưng là bằng chứng quan trọng để điều tra.

### 3.2. Tách experiment khỏi release rollout

Một deployment có thể thay đổi code trong khi feature flag vẫn tắt. A/B test có thể đánh giá hành vi mới thông qua flag trong cùng một version code.

Nên tách rõ:

- **Release version:** phiên bản binary/container đang chạy.
- **Feature flag state:** hành vi nào được bật.
- **Experiment assignment:** user/tenant thuộc Control hay Treatment.
- **Exposure event:** user đã thực sự nhìn thấy hoặc dùng tính năng chưa.

Nếu Treatment luôn chạy trên binary mới còn Control luôn chạy trên binary cũ, khác biệt có thể đến từ cả code release và feature treatment. Để đo riêng tính năng, thường nên deploy code tương thích cho cả hai nhóm rồi chỉ bật hành vi mới theo experiment assignment.

Nếu bắt buộc hai nhóm chạy trên hai release khác nhau, phải xác định estimand là hiệu ứng tổng hợp của cả release, hoặc thiết kế thêm nhóm để tách hiệu ứng version và feature.

## 4. Nhiều thử nghiệm chạy đồng thời

Hai experiment độc lập về mặt cấu hình vẫn có thể tương tác nếu cùng ảnh hưởng một user, route hoặc metric.

Ví dụ:

- Experiment A thay đổi thứ tự sản phẩm.
- Experiment B thay đổi giá hiển thị.
- Cả hai cùng tác động conversion.
- Người dùng được gán vào cả hai Treatment có thể phản ứng khác với người chỉ nhận một thay đổi.

Nếu chỉ so sánh A mà không ghi nhận B, tác động của B có thể làm kết quả A khó diễn giải, đặc biệt nếu phân bổ hai experiment không độc lập hoặc có interaction.

### 4.1. Experiment namespace và mutual exclusion

Có thể tạo các namespace hoặc layer để điều phối experiment:

- **Mutually exclusive layer:** chỉ cho phép một experiment trong nhóm thay đổi cùng vùng sản phẩm.
- **Independent layer:** cho phép nhiều experiment chạy đồng thời khi có cơ sở cho rằng chúng không xung đột.
- **Holdout group:** nhóm không nhận một số thay đổi để đo tác động tổng thể.
- **Factorial experiment:** thiết kế có chủ đích để đo cả hiệu ứng riêng và tương tác giữa các treatment.

Mutual exclusion giúp tránh chồng lấn nhưng làm giảm số experiment chạy song song. Independent layer tăng tốc thử nghiệm nhưng cần kiểm tra interaction và tính độc lập của randomization.

### 4.2. Factorial design khi cần đo tương tác

Nếu có hai thay đổi A và B, có thể tạo thiết kế 2×2:

| Nhóm | Treatment A | Treatment B |
|---|---|---|
| 00 | Off | Off |
| 10 | On | Off |
| 01 | Off | On |
| 11 | On | On |

Thiết kế này cho phép ước lượng:

- Hiệu ứng chính của A.
- Hiệu ứng chính của B.
- Hiệu ứng tương tác A×B: tác động kết hợp có khác tổng của hai hiệu ứng riêng không.

Mô hình minh họa:

~~~text
Outcome = β0 + βA*A + βB*B + βAB*(A×B) + ε
~~~

Nếu `βAB` khác 0 đáng kể về mặt thống kê và thực tiễn, hiệu quả của A phụ thuộc vào việc B có bật hay không.

Để ước lượng interaction, cần đủ mẫu ở cả bốn ô. Hiệu ứng tương tác thường khó phát hiện hơn hiệu ứng chính, nên yêu cầu cỡ mẫu có thể lớn hơn đáng kể. Không nên thêm interaction vào phân tích sau khi xem dữ liệu mà không phân biệt rõ đó là phân tích khám phá.

### 4.3. Kiểm tra tính độc lập của assignment

Nếu hai experiment được randomize độc lập, cần xác minh:

- Mỗi experiment dùng namespace/assignment key riêng.
- Tỷ lệ phân bổ đúng trong từng experiment.
- Không có rule targeting khiến Treatment của experiment A chỉ nhận được Treatment của B.
- Người dùng giữ assignment ổn định.
- Exclusion rule và priority giữa các experiment được ghi nhận.

Nếu experiment B chỉ chạy trên Treatment của A, hai hiệu ứng không thể được diễn giải như hai thử nghiệm độc lập thông thường.

## 5. Ảnh hưởng giữa các nhóm (interference và spillover)

Một giả định phổ biến trong A/B testing là outcome của một đơn vị không bị ảnh hưởng bởi treatment được gán cho đơn vị khác. Giả định này thường được gọi là không có interference giữa các đơn vị.

Trong sản phẩm thực tế, giả định có thể bị vi phạm:

- Người dùng chia sẻ nội dung hoặc lời mời với người thuộc nhóm khác.
- Người bán và người mua cùng tham gia một marketplace.
- Một nhóm nhận khuyến mãi làm thay đổi tồn kho hoặc giá cho nhóm còn lại.
- Thuật toán ranking phân phối tài nguyên chung.
- Một người trong nhóm Treatment tạo nội dung mà người Control nhìn thấy.
- Một tenant dùng chung quota hoặc capacity với tenant khác.
- Người dùng trong cùng gia đình, tổ chức hoặc mạng xã hội tương tác với nhau.

Khi đó, Treatment có thể ảnh hưởng cả Control thông qua một kênh gián tiếp. Chênh lệch quan sát có thể bị kéo nhỏ lại, phóng đại hoặc đổi dấu.

### 5.1. Ví dụ marketplace

Giả sử thử nghiệm một thuật toán tăng hiển thị sản phẩm cho một số người bán. Nếu người bán Treatment nhận thêm lượt hiển thị và bán được nhiều hàng hơn, tồn kho giảm. Người mua thuộc Control cũng có thể thấy sản phẩm hết hàng. Như vậy, outcome của Control đã bị ảnh hưởng bởi treatment ở nhóm khác.

Randomize từng user có thể không phù hợp nếu đơn vị tác động thực tế là thị trường, seller hoặc khu vực.

### 5.2. Chọn randomization unit theo phạm vi tương tác

| Mức tương tác | Đơn vị có thể cân nhắc |
|---|---|
| Trải nghiệm riêng của một người dùng | User hoặc account |
| Nhiều user trong cùng tenant chia sẻ dữ liệu/cấu hình | Tenant hoặc organization |
| Người bán và người mua cùng chịu tác động | Marketplace, market hoặc region |
| Cửa hàng dùng chung tồn kho và nhân viên | Store hoặc store cluster |
| Tác động theo vùng địa lý | Geo cluster |
| Tác động toàn hệ thống theo thời gian | Time block trong switchback design |

Đơn vị randomization nên bao phủ phần lớn các kênh tương tác có thể gây spillover. Randomize theo cluster làm giảm contamination giữa các nhóm nhưng số cluster độc lập có thể ít; cần tính cỡ mẫu và sai số chuẩn theo cluster.

### 5.3. Cluster randomization

Thay vì gán từng user, gán cả nhóm có tương tác vào cùng một variant.

Ví dụ:

- Chia cửa hàng thành các cluster.
- Randomize cluster vào Control hoặc Treatment.
- Mọi user và giao dịch trong cùng cluster nhận cùng chính sách.
- Phân tích outcome ở mức cluster hoặc dùng mô hình có điều chỉnh tương quan nội cụm.

Các điểm cần lưu ý:

- Cluster có kích thước khác nhau có thể làm kết quả bị chi phối bởi nhóm lớn.
- User trong cùng cluster thường có outcome tương quan.
- Sai số chuẩn thông thường ở cấp user có thể quá nhỏ nếu bỏ qua clustering.
- Cần đủ số cluster ở cả hai nhánh; nhiều user trong vài cluster không thay thế được nhiều cluster độc lập.

Một đại lượng thường dùng là intracluster correlation (ICC), biểu diễn mức tương quan outcome giữa các đơn vị trong cùng cluster. Design effect xấp xỉ khi cluster có kích thước trung bình m:

~~~text
Design effect ≈ 1 + (m - 1) × ICC

Cỡ mẫu hiệu dụng ≈ Tổng số quan sát / Design effect
~~~

Ví dụ m = 20 và ICC = 0,05:

~~~text
Design effect = 1 + 19 × 0,05 = 1,95
~~~

Với 1.950 quan sát trong các cluster, cỡ mẫu hiệu dụng gần đúng chỉ khoảng 1.000 quan sát độc lập. Đây là phép xấp xỉ; thiết kế thực tế cần xét số cluster, kích thước không đồng đều và cách phân tích.

## 6. Switchback testing cho hệ thống có ảnh hưởng toàn cục

Khi không thể chia user/tenant thành nhóm độc lập vì treatment ảnh hưởng toàn bộ hệ thống, có thể cân nhắc switchback design: luân phiên bật Control và Treatment theo các khoảng thời gian được xác định trước.

Ví dụ một hệ thống điều phối giao hàng có capacity chung:

~~~text
Block 1: Control
Block 2: Treatment
Block 3: Treatment
Block 4: Control
Block 5: Control
Block 6: Treatment
~~~

Thứ tự block nên được randomize hoặc cân bằng theo lịch, không chọn Treatment chỉ vào giờ thấp điểm.

Switchback phù hợp khi:

- Treatment tác động đến một thị trường hoặc hệ thống dùng chung.
- Spillover giữa user trong cùng thời điểm là khó tránh.
- Trạng thái hệ thống có thể quay về baseline giữa các block.
- Có thể kiểm soát các xu hướng theo giờ/ngày.

Rủi ro:

- Mùa vụ trong ngày hoặc xu hướng thời gian có thể gây confounding.
- Treatment có thể để lại carryover effect sang block tiếp theo.
- Các block gần nhau có thể không độc lập.
- Cần washout period nếu trạng thái cũ không biến mất ngay.
- Số block độc lập, không phải số request, có thể là yếu tố quyết định cỡ mẫu.

Không dùng switchback nếu treatment tạo thay đổi không thể đảo ngược trong mỗi block mà không có cách reset hoặc mô hình hóa carryover.

## 7. Contamination, crossover và carryover effects

Ba hiện tượng này cần phân biệt:

- **Contamination:** một đơn vị thuộc Control tiếp xúc với một phần Treatment, ví dụ chia sẻ link hoặc nhận nội dung từ user Treatment.
- **Crossover:** đơn vị chuyển từ nhánh được gán ban đầu sang nhánh khác, do assignment không ổn định hoặc rule thay đổi.
- **Carryover:** ảnh hưởng của treatment trước đó còn tồn tại sau khi đơn vị đã chuyển về trạng thái khác.

Ví dụ: user đã dùng tính năng tìm kiếm mới trong tuần đầu, sau đó bị chuyển về Control. Hành vi và dữ liệu cá nhân hóa của họ vẫn chịu ảnh hưởng từ tuần đầu, nên tuần sau không còn là Control “sạch”.

Biện pháp:

- Giữ assignment ổn định theo user/tenant trong toàn bộ experiment.
- Không thay targeting rule giữa chừng nếu chưa có kế hoạch phân tích.
- Ghi nhận exposure và crossover event.
- Chọn washout period dựa trên thời gian tác động còn tồn tại.
- Dùng cluster randomization nếu có chia sẻ giữa các thành viên.
- Phân tích ITT theo assignment ban đầu và báo cáo contamination như giới hạn.

Không loại bỏ người dùng khỏi phân tích chỉ vì họ không tuân thủ assignment sau khi được randomize mà không nêu rõ phương pháp. Phân tích theo exposure thực tế có thể hữu ích bổ sung, nhưng dễ bị selection bias.

## 8. Sample Ratio Mismatch và kiểm tra chất lượng phân nhóm

Sample Ratio Mismatch (SRM) xảy ra khi tỷ lệ đơn vị được ghi nhận vào các nhánh khác đáng kể so với tỷ lệ phân bổ dự kiến.

Ví dụ dự kiến 50/50 nhưng dữ liệu có 55.000 Control và 45.000 Treatment. Đây có thể là dấu hiệu:

- Bug trong randomization hoặc targeting.
- Một nhóm bị loại khỏi event logging.
- Assignment key không ổn định.
- Bot hoặc traffic nội bộ được lọc không đồng đều.
- Một nhóm bị lỗi trước khi ghi exposure.
- Join dữ liệu làm mất một nhóm.
- Cấu hình rollout thay đổi trong khi experiment vẫn đang chạy.

Với hai nhánh, có thể dùng kiểm định chi-square goodness-of-fit:

~~~text
χ² = Σ (Observed - Expected)² / Expected
~~~

Với 2 nhánh và không có tham số ước lượng thêm, bậc tự do thường là 1. Cần xác định trước ngưỡng cảnh báo và kiểm tra chất lượng dữ liệu trước khi diễn giải outcome. SRM không chỉ là vấn đề thống kê; nó thường chỉ ra lỗi hệ thống phân nhóm hoặc pipeline dữ liệu.

Kiểm tra SRM nên được thực hiện trên đơn vị randomization, không nhất thiết trên số request. Một user tạo nhiều request không được tính thành nhiều đơn vị assignment độc lập.

## 9. Phân tích outcome khi có mùa vụ hoặc biến đồng thời

Một số phương pháp có thể hỗ trợ phân tích, nhưng không phương pháp nào tự sửa được thiết kế randomization sai.

### 9.1. So sánh đồng thời và điều chỉnh biến nền

Với randomization đúng và hai nhánh chạy cùng thời gian, chênh lệch trung bình giữa Treatment và Control là ước lượng cơ bản:

~~~text
Treatment effect = Mean(Treatment) - Mean(Control)
~~~

Có thể đưa biến nền được xác định trước vào mô hình để tăng độ chính xác:

~~~text
Outcome = β0 + β1*Treatment + β2*Platform
          + β3*Region + β4*PrePeriodMetric + ε
~~~

`β1` là hiệu ứng Treatment trong mô hình này. Biến điều chỉnh nên được đo trước treatment hoặc là biến nền không bị treatment tác động. Điều chỉnh biến hậu treatment có thể gây bias.

### 9.2. Difference-in-differences

Nếu có dữ liệu trước và sau cho cả hai nhóm, có thể xem xét difference-in-differences (DiD):

~~~text
DiD = (Treatment_after - Treatment_before)
      - (Control_after - Control_before)
~~~

DiD hữu ích trong một số thiết kế quasi-experimental hoặc khi cần điều chỉnh xu hướng chung. Tuy nhiên, diễn giải nhân quả phụ thuộc các giả định, đặc biệt là parallel trends: nếu không có treatment, xu hướng của hai nhóm sẽ song song. Cần kiểm tra xu hướng trước treatment và các thay đổi đồng thời khác biệt giữa hai nhóm.

Nếu đã có randomization A/B đúng, phân tích đồng thời theo ITT thường là nền tảng chính; không cần thay bằng DiD chỉ vì dữ liệu có biến động theo thời gian.

### 9.3. Phân tích theo thời gian

Có thể hiển thị hiệu ứng theo ngày/tuần để nhận diện:

- Treatment chỉ hiệu quả vào cuối tuần.
- Một chiến dịch marketing trùng với thời điểm bật treatment.
- Lỗi chỉ xuất hiện sau khi user dùng tính năng nhiều ngày.
- Hiệu ứng ban đầu do novelty giảm dần.
- Metric bị ảnh hưởng bởi một sự cố hạ tầng.

Phân tích theo thời gian nên được xác định trước hoặc ghi rõ là exploratory. Chia dữ liệu thành nhiều cửa sổ rồi chỉ báo cáo cửa sổ thuận lợi sẽ làm tăng nguy cơ kết luận sai do multiple comparisons.

## 10. Novelty, learning và thời gian thích nghi

Một thay đổi giao diện có thể làm user chú ý trong vài ngày đầu, sau đó hiệu ứng giảm. Một thuật toán recommendation có thể cần thời gian học từ hành vi mới. Một thay đổi giá có thể ảnh hưởng đến quyết định mua ở chu kỳ sau.

Cần phân biệt:

- **Novelty effect:** user phản ứng với sự mới lạ, hiệu ứng không duy trì.
- **Learning effect:** user hoặc hệ thống cần thời gian thích nghi, hiệu ứng tăng hoặc thay đổi theo thời gian.
- **Carryover effect:** tác động của trải nghiệm trước vẫn còn sau khi chuyển trạng thái.
- **Delayed outcome:** kết quả chỉ xuất hiện sau một chu kỳ, ví dụ gia hạn hoặc hoàn tiền.

Thiết kế thử nghiệm nên xác định thời gian exposure tối thiểu và cửa sổ outcome phù hợp. Không kết thúc quá sớm nếu metric chính cần thời gian phát sinh; cũng không kéo dài tùy tiện khi đã đạt kế hoạch phân tích.

## 11. Multiple testing và lựa chọn metric sau khi xem kết quả

Khi có nhiều experiment, nhiều metric và nhiều subgroup, xác suất tìm thấy một chênh lệch “có ý nghĩa” chỉ do ngẫu nhiên sẽ tăng.

Ví dụ, một nhóm thử nghiệm 20 metric độc lập ở mức alpha 5% có nguy cơ ít nhất một kết quả dương tính giả cao hơn 5%. Các metric thực tế có thể tương quan, nhưng vấn đề multiple comparisons vẫn cần được quản lý.

Biện pháp:

- Xác định một primary metric trước khi chạy.
- Xác định guardrail metrics và mức dừng.
- Phân biệt confirmatory analysis với exploratory analysis.
- Dùng điều chỉnh multiple testing như Holm hoặc Benjamini-Hochberg khi phù hợp với mục tiêu.
- Không chọn subgroup sau khi xem kết quả rồi trình bày như giả thuyết đã định trước.
- Ghi lại mọi experiment và metric đang chạy trên cùng population.

Nếu có nhiều experiment tương tác, cần cân nhắc factorial design hoặc thiết kế mutual exclusion. Việc chạy nhiều test riêng biệt rồi cộng kết quả mà không kiểm tra interaction có thể dẫn đến kết luận sai.

## 12. Runbook thiết kế A/B test có kiểm soát

**Bước 1 – Xác định câu hỏi và outcome**

- Viết giả thuyết và treatment cụ thể.
- Chọn primary metric, guardrail và cửa sổ đo.
- Xác định MDE và cỡ mẫu dự kiến.
- Chọn đơn vị randomization theo phạm vi ảnh hưởng.

**Bước 2 – Lập bản đồ thời gian và thay đổi**

- Ghi ngày trong tuần, giờ cao điểm, mùa vụ và sự kiện quan trọng.
- Liệt kê release, campaign, pricing change, outage và experiment khác.
- Xác định thay đổi nào ảnh hưởng Control, Treatment hoặc cả hai.
- Tránh lịch chạy khiến một nhánh chỉ xuất hiện trong một giai đoạn thời gian riêng.

**Bước 3 – Chọn thiết kế phân nhóm**

- Randomize đồng thời khi có thể.
- Dùng block/stratification cho biến nền quan trọng.
- Chọn mutual exclusion hoặc factorial design cho experiment chồng lấn.
- Dùng cluster randomization hoặc switchback khi có interference.

**Bước 4 – Xác minh instrumentation**

- Ghi assignment, exposure, timestamp và variant.
- Kiểm tra assignment ổn định.
- Kiểm tra SRM trước khi phân tích outcome.
- Gắn release ID và experiment ID vào logs/metrics/traces.
- Tách bot, internal, synthetic và shadow traffic theo định nghĩa đã chọn.

**Bước 5 – Theo dõi và phân tích**

- Theo dõi primary metric và guardrails.
- Kiểm tra hiệu ứng theo time window đã định trước.
- Kiểm tra spillover, contamination, crossover và carryover.
- Dùng cluster-aware analysis nếu randomize theo cluster.
- Báo cáo effect size, confidence interval và giới hạn của thiết kế.

**Bước 6 – Quyết định release**

- Mở rộng nếu hiệu ứng có ý nghĩa thực tiễn, guardrail đạt và dữ liệu hợp lệ.
- Giữ hoặc kéo dài nếu chưa đủ mẫu theo kế hoạch.
- Dừng nếu có lỗi nghiêm trọng, SRM chưa giải thích hoặc spillover làm thiết kế không còn diễn giải được.
- Ghi quyết định, người phê duyệt và release/flag state.
- Giữ khả năng rollback về hành vi ổn định.

## 13. Bài thực hành: nhận diện mùa vụ và ảnh hưởng giữa nhóm

Thực hiện trong lab hoặc staging với dữ liệu mô phỏng hoặc dữ liệu đã được phép sử dụng. Dùng một thay đổi ví dụ là thuật toán sắp xếp sản phẩm.

**Bước 1 – Tạo dữ liệu baseline**

- Tạo dữ liệu theo ngày, giờ, region và platform.
- Mô phỏng conversion khác nhau giữa ngày thường và cuối tuần.
- Ghi primary metric và guardrail.

**Bước 2 – Thiết kế randomization đồng thời**

- Gán user ổn định vào Control/Treatment.
- Bảo đảm cả hai nhóm có mặt trong cùng time window.
- Phân tầng theo region hoặc platform nếu cần.
- Kiểm tra SRM theo số user được gán.

**Bước 3 – Mô phỏng concurrent change**

- Tạo một campaign chỉ chạy trong một khoảng thời gian.
- Cho campaign tác động đến cả hai nhánh hoặc chỉ một nhánh để so sánh.
- Dùng change log để xác định thời điểm.
- Quan sát chênh lệch có thể bị confound khi phân bổ không cân bằng theo thời gian.

**Bước 4 – Mô phỏng interference**

- Cho user Treatment làm giảm tồn kho dùng chung.
- Quan sát outcome của user Control cũng thay đổi.
- So sánh randomization theo user với randomization theo store/region cluster.
- Tính design effect với ICC giả định.

**Bước 5 – Thử concurrent experiments**

- Tạo hai treatment A và B.
- Chạy factorial 2×2 hoặc cấu hình mutual exclusion.
- Ước lượng hiệu ứng chính và interaction A×B.
- Ghi rõ số mẫu ở từng ô và độ bất định.

**Bước 6 – Phân tích và quyết định**

- So sánh kết quả ITT giữa Control/Treatment.
- Phân tích theo time window đã xác định.
- Kiểm tra SRM, contamination và carryover.
- Ghi rõ các giả định và giới hạn.
- Đưa ra quyết định Pass, Fail hoặc Inconclusive.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Hypothesis | Thay đổi và hiệu ứng kỳ vọng |
| Randomization unit | User, tenant, store, region hoặc time block |
| Primary / guardrail | Metric và định nghĩa |
| Seasonality | Ngày, giờ, sự kiện và chu kỳ đã bao phủ |
| Concurrent changes | Release, campaign, pricing và experiment khác |
| Assignment | Tỷ lệ dự kiến, tỷ lệ thực tế và SRM |
| Interference | Kênh spillover, contamination và cluster |
| Carryover | Thời gian tồn tại và washout |
| Analysis | ITT, stratification, interaction hoặc cluster-aware |
| Effect | Effect size, confidence interval và MDE |
| Quyết định | Pass / Fail / Inconclusive và lý do |

## 14. Tiêu chí hoàn thành

Một A/B test có khả năng phân biệt tác động của treatment với các yếu tố bên ngoài khi nhóm vận hành chứng minh được:

- Đơn vị randomization phù hợp với cách người dùng hoặc hệ thống tương tác.
- Control và Treatment được đo đồng thời trong các cửa sổ thời gian có thể so sánh.
- Mùa vụ, campaign, release và thay đổi đồng thời được ghi nhận.
- Assignment ổn định và SRM được kiểm tra.
- Experiment chồng lấn được quản lý bằng mutual exclusion, independent layers hoặc factorial design phù hợp.
- Spillover và interference được nhận diện; cluster randomization hoặc switchback được cân nhắc khi cần.
- Contamination, crossover, carryover và novelty được xem xét.
- Phân tích theo ITT và dùng phương pháp phù hợp với đơn vị randomization.
- Primary metric, guardrail, cỡ mẫu và quy tắc multiple testing được xác định trước.
- Kết luận báo cáo effect size, độ bất định, giới hạn và bằng chứng đủ để ra quyết định release.

Một kết quả A/B đáng tin cậy không chỉ đến từ việc chia traffic thành hai nhóm. Nhóm thử nghiệm cần bảo đảm hai nhánh có thể so sánh, hiểu những thay đổi diễn ra cùng thời điểm và chọn đơn vị phân nhóm phù hợp với các tương tác trong hệ thống. Khi mùa vụ, concurrent changes và spillover được kiểm soát, chênh lệch quan sát mới có cơ sở để diễn giải là tác động của treatment.
