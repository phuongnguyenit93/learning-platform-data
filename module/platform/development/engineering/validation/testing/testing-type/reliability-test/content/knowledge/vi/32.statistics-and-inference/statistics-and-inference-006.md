# Quan sát bị kết thúc khi chưa xảy ra lỗi và dữ liệu bị kiểm duyệt

## Phạm vi bài học

Bài học thuộc module VALIDATION_TESTING_TYPE_RELIABILITY_TEST — kiểm thử độ tin cậy. Nội dung giải thích cách phân tích những quan sát kết thúc trước khi sự kiện lỗi xảy ra, cách ghi nhận dữ liệu bị kiểm duyệt (censored data) và cách sử dụng chúng đúng trong thống kê độ tin cậy.

Trong kiểm thử chạy dài hạn, nhiều thành phần vẫn hoạt động khi bài thử kết thúc. Ta biết chúng đã sống ít nhất đến thời điểm dừng, nhưng không biết tuổi thọ thực tế sau đó. Nếu chỉ phân tích những thành phần đã hỏng, hoặc coi thời điểm dừng là thời điểm hỏng, kết quả sẽ bị sai lệch. Dữ liệu bị kiểm duyệt cho phép giữ lại thông tin về thời gian hoạt động đã quan sát mà không tự tạo ra một thời điểm lỗi chưa từng xảy ra.

Chủ đề này quan trọng khi đánh giá SLI/SLO theo thời gian, độ tin cậy tại một mốc nhiệm vụ, thời gian tới sự cố, thời gian phục hồi, MTBF và kết quả của các bài thử soak hoặc endurance.

Sau bài học, người học có thể:

- Phân biệt sự kiện lỗi với thời điểm kết thúc quan sát.
- Nhận diện kiểm duyệt phải, kiểm duyệt trái, kiểm duyệt khoảng và delayed entry.
- Giải thích giả định kiểm duyệt độc lập và nhận biết kiểm duyệt có thông tin.
- Tạo dữ liệu thời gian tới sự kiện với trạng thái event/censor rõ ràng.
- Dùng Kaplan–Meier, likelihood có kiểm duyệt và các chỉ số phù hợp để ước lượng độ tin cậy.
- Diễn giải đúng trường hợp không có lỗi trong thời gian thử nghiệm.
- Báo cáo số quan sát còn trong risk set, tỷ lệ kiểm duyệt, khoảng tin cậy và giới hạn suy luận.

## 1. Quan sát thời gian tới lỗi

Trong phân tích độ tin cậy, một đơn vị quan sát có thể là máy chủ, node, ổ đĩa, instance, thiết bị, cluster, request hoặc một quy trình phục hồi. Trước khi thu thập dữ liệu, phải xác định rõ đơn vị quan sát và sự kiện được gọi là lỗi.

Ví dụ, với một node:

- Thời điểm bắt đầu có thể là lúc node được đưa vào tải, lúc bắt đầu phiên bản phần mềm hoặc lúc hoàn thành khởi tạo.
- Sự kiện có thể là node mất khả năng phục vụ vượt ngưỡng, lỗi dữ liệu, crash hoặc vi phạm một invariant đã định.
- Thời gian quan sát là khoảng từ mốc bắt đầu tới lúc xảy ra sự kiện hoặc lúc ngừng theo dõi.

Không phải mọi kết thúc quan sát đều là lỗi. Một node có thể được theo dõi 200 giờ rồi bài soak kết thúc trong khi node vẫn khỏe. Ta biết node đã không gặp sự kiện lỗi trong ít nhất 200 giờ. Ta không biết nó sẽ hỏng ở giờ thứ 201, 500 hay không hỏng trong khoảng nhiệm vụ mà hệ thống quan tâm.

Đó là thông tin có giá trị. Thời gian node đã hoạt động phải được đưa vào phân tích, cùng với trạng thái cho biết sự kiện chưa được quan sát.

### 1.1. Ký hiệu cơ bản

Với mỗi đơn vị i, định nghĩa:

- Tᵢ: thời gian thực từ mốc bắt đầu tới sự kiện quan tâm.
- Cᵢ: thời điểm kết thúc theo dõi.
- Yᵢ = min(Tᵢ, Cᵢ): thời gian quan sát được.
- δᵢ = 1 nếu sự kiện xảy ra và được quan sát; δᵢ = 0 nếu quan sát kết thúc trước khi sự kiện xảy ra.

Khi δᵢ = 1, Yᵢ là thời gian tới lỗi được quan sát. Khi δᵢ = 0, Yᵢ chỉ là giới hạn dưới của thời gian tới lỗi: ta biết Tᵢ lớn hơn Yᵢ, theo quy ước sự kiện và thời điểm dừng của bộ dữ liệu.

| Đơn vị | Thời gian quan sát Yᵢ | Trạng thái | Diễn giải |
|---|---:|---|---|
| Node A | 42 giờ | Event | Lỗi được ghi nhận ở giờ 42 |
| Node B | 100 giờ | Censored | Kết thúc bài thử ở giờ 100, node vẫn hoạt động |
| Node C | 67 giờ | Event | Lỗi được ghi nhận ở giờ 67 |
| Node D | 83 giờ | Censored | Mất nguồn telemetry ở giờ 83; chưa biết lỗi sau đó |
| Node E | 100 giờ | Censored | Bài thử kết thúc theo lịch ở giờ 100 |

Node B và E không phải hai node “hỏng ở giờ 100”. Chúng là hai quan sát phải bị kiểm duyệt tại thời điểm kết thúc. Node D cũng không được tự động tính là lỗi; tuy nhiên, lý do mất telemetry cần được điều tra vì nó có thể liên quan đến trạng thái sức khỏe của node.

## 2. Kiểm duyệt là gì?

Một quan sát bị kiểm duyệt khi ta không quan sát được chính xác thời điểm xảy ra sự kiện, nhưng vẫn biết một phần thông tin về thời gian đó.

Trong kiểm thử độ tin cậy, điều này thường xảy ra vì:

- Bài thử kết thúc theo lịch trước khi thành phần hỏng.
- Một thành phần được rút khỏi môi trường vì lý do vận hành.
- Nhóm kiểm thử ngừng theo dõi hoặc chuyển sang một phiên bản khác.
- Telemetry bị gián đoạn và không xác định được thời điểm lỗi thực.
- Một sự kiện chỉ được phát hiện trong khoảng giữa hai lần kiểm tra.
- Một loại sự kiện khác xảy ra trước và ngăn ta quan sát sự kiện đang nghiên cứu.

Không nên thay thế thời điểm kiểm duyệt bằng một thời điểm lỗi giả định. Cũng không nên xóa quan sát đó chỉ vì chưa có lỗi. Cách làm đúng phụ thuộc vào loại kiểm duyệt và giả định thống kê.

### 2.1. Kiểm duyệt phải (right censoring)

Đây là trường hợp phổ biến nhất trong thử nghiệm độ tin cậy. Đơn vị vẫn chưa gặp sự kiện khi việc theo dõi kết thúc. Ta chỉ biết thời gian tới lỗi dài hơn thời gian quan sát.

Ví dụ:

- Một ổ đĩa chạy 1.000 giờ, không có lỗi, rồi kết thúc chiến dịch thử.
- Một node vẫn khỏe khi nhóm kết thúc bài soak 24 giờ.
- Một hệ thống chưa phục hồi tại thời điểm kết thúc cửa sổ quan sát 10 phút.

Nếu đo thời gian tới lỗi, đơn vị được ghi nhận là right-censored ở thời điểm dừng. Nếu đo thời gian tới phục hồi, hệ thống chưa phục hồi khi kết thúc quan sát cũng có thể là right-censored về thời gian phục hồi. Tuy nhiên, nếu deadline SLO đã bị vượt, đó vẫn là một vi phạm SLO và phải được ghi riêng.

### 2.2. Kiểm duyệt trái (left censoring)

Sự kiện đã xảy ra trước khi bắt đầu quan sát hoặc trước mốc kiểm tra đầu tiên, nhưng thời điểm chính xác không được biết. Ta chỉ biết Tᵢ ≤ c.

Ví dụ, khi bắt đầu kiểm kê một nhóm thiết bị đã chạy từ trước, một số thiết bị đã hỏng nhưng không có timestamp lỗi chính xác. Ta biết chúng đã hỏng trước thời điểm kiểm tra đầu tiên, nhưng không biết thời điểm hỏng.

Kiểm duyệt trái khác với việc một đơn vị bắt đầu tham gia nghiên cứu muộn. Trường hợp vào nghiên cứu sau khi đã sống qua một khoảng thời gian được gọi là delayed entry hoặc left truncation; cần xử lý trong risk set, không được coi là cùng một loại dữ liệu.

### 2.3. Kiểm duyệt khoảng (interval censoring)

Sự kiện xảy ra trong một khoảng giữa hai lần quan sát. Ta biết Lᵢ < Tᵢ ≤ Rᵢ, nhưng không biết thời điểm chính xác.

Ví dụ:

- Health check chạy mỗi 5 phút. Lần kiểm tra lúc 10:00 còn tốt, lần lúc 10:05 phát hiện dịch vụ đã lỗi.
- Kiểm tra định kỳ phát hiện ổ đĩa bị lỗi trong khoảng giữa hai lần kiểm tra.
- Một test harness chỉ lấy mẫu trạng thái theo chu kỳ nên không ghi được timestamp chính xác.

Không nên gán thời điểm lỗi bằng trung điểm khoảng nếu chưa có mô hình hoặc quy tắc đo lường biện minh cho lựa chọn đó. Phân tích interval-censored sử dụng trực tiếp khoảng thời gian đã biết.

### 2.4. Kiểm duyệt hành chính và mất theo dõi

Hai lý do kết thúc quan sát có ý nghĩa khác nhau:

- **Administrative censoring:** kết thúc theo lịch hoặc theo thiết kế, chẳng hạn tất cả node được theo dõi tới ngày thứ 30. Nếu lịch kết thúc được đặt trước và độc lập với tình trạng lỗi, đây thường là dạng kiểm duyệt phải dễ xử lý.
- **Loss to follow-up:** không còn dữ liệu của một đơn vị vì mất telemetry, node rời môi trường, agent bị dừng hoặc không thể kết nối. Nguyên nhân có thể liên quan tới rủi ro lỗi nên cần kiểm tra giả định độc lập.

Hãy lưu lý do kiểm duyệt bằng mã riêng. Gộp mọi trường hợp vào một trạng thái censored mà không lưu nguyên nhân sẽ làm mất thông tin cần thiết để đánh giá thiên lệch.

## 3. Kiểm duyệt không đồng nghĩa với truncation

Hai khái niệm thường bị nhầm lẫn:

- **Censoring:** đơn vị nằm trong dữ liệu; ta biết một phần về thời gian tới sự kiện, nhưng không biết chính xác sự kiện.
- **Truncation:** đơn vị chỉ được đưa vào bộ dữ liệu nếu thời gian hoặc sự kiện của nó thỏa một điều kiện chọn mẫu.

Ví dụ, nếu mọi node đã được đưa vào test run từ lúc bắt đầu và một số node còn sống khi test kết thúc, chúng bị right-censored. Nếu báo cáo chỉ thu thập các node còn hoạt động tại thời điểm một chiến dịch bắt đầu, những node hỏng trước ngày đó có thể không xuất hiện trong mẫu; đây là cơ chế chọn mẫu có thể tạo left truncation.

Với delayed entry ở tuổi aᵢ, đơn vị chỉ bắt đầu đóng góp vào risk set từ thời điểm aᵢ. Không được tính nó là đang được quan sát từ thời điểm 0. Nếu bỏ qua delayed entry, ước lượng có thể bị lệch vì các đơn vị đã phải sống đủ lâu mới được đưa vào mẫu.

## 4. Giả định kiểm duyệt độc lập

Các phương pháp sống còn tiêu chuẩn thường dựa trên giả định rằng thời điểm kiểm duyệt độc lập với thời gian tới sự kiện, ít nhất sau khi đã điều kiện hóa theo các biến giải thích được đưa vào mô hình.

Nói đơn giản, việc một đơn vị bị dừng theo dõi không nên cung cấp thông tin ẩn về khả năng nó sắp gặp lỗi, sau khi đã xét các yếu tố liên quan.

### 4.1. Trường hợp tương đối an toàn

Một chiến dịch soak được lên lịch theo dõi tất cả node trong đúng 72 giờ. Khi hết giờ, nhóm dừng bài thử theo kế hoạch. Nếu thời điểm dừng không phụ thuộc vào tình trạng của từng node, đây thường là administrative censoring phù hợp với giả định độc lập.

### 4.2. Trường hợp có nguy cơ kiểm duyệt mang thông tin

Giả sử nhóm vận hành rút một node khỏi thử nghiệm khi CPU tăng cao và xuất hiện cảnh báo lỗi đĩa. Node được ghi là censored tại thời điểm rút. Nhưng chính các dấu hiệu này có thể cho thấy node có nguy cơ hỏng cao hơn các node còn lại.

Nếu coi thời điểm rút là kiểm duyệt độc lập, mô hình có thể đánh giá độ tin cậy quá lạc quan. Những đơn vị có nguy cơ cao đã rời khỏi risk set sớm hơn.

Các ví dụ khác:

- Dừng một test run vì latency tăng bất thường nhưng ghi toàn bộ quan sát là kết thúc hành chính.
- Mất telemetry do chính hệ thống giám sát bị quá tải trong lúc dịch vụ suy giảm.
- Thay node có cảnh báo phần cứng trước khi nó thực sự phát sinh lỗi.
- Hủy test run khi tỷ lệ lỗi tăng, rồi chỉ phân tích các run còn lại.

### 4.3. Cách xử lý

Khi có nguy cơ kiểm duyệt mang thông tin:

1. Lưu nguyên nhân và timestamp kết thúc riêng cho từng đơn vị.
2. Thu thập các biến trước thời điểm kiểm duyệt: tải, nhiệt độ, latency, error rate, warning và trạng thái tài nguyên.
3. So sánh đặc điểm của nhóm bị kiểm duyệt với nhóm tiếp tục được theo dõi.
4. Xem xét mô hình có điều kiện theo các biến liên quan nếu có đủ dữ liệu.
5. Thực hiện sensitivity analysis với các giả định khác nhau về phần thời gian không quan sát.
6. Ghi rõ kết quả phụ thuộc vào giả định nào.

Inverse probability of censoring weighting (IPCW) có thể được dùng khi xác suất còn được theo dõi có thể mô hình hóa từ các biến đã quan sát, cùng với các giả định như conditional independent censoring và positivity. Phương pháp này không tự sửa được dữ liệu thiếu do một nguyên nhân hoàn toàn không được quan sát. Nếu cơ chế kiểm duyệt chưa hiểu rõ, hãy báo cáo giới hạn thay vì tuyên bố đã loại bỏ thiên lệch.

## 5. Hàm sống còn và hazard

Phân tích sống còn là nền tảng để sử dụng dữ liệu bị kiểm duyệt.

### 5.1. Hàm sống còn

Hàm sống còn (survival function) là:

\[
S(t) = P(T > t)
\]

Trong kiểm thử độ tin cậy, S(t) có thể được hiểu là xác suất một đơn vị chưa gặp sự kiện lỗi trước thời điểm t. Với hệ thống hoặc thành phần có định nghĩa lỗi rõ ràng, hàm này chính là reliability function R(t).

Hàm phân phối thời gian tới lỗi là:

\[
F(t) = P(T \leq t) = 1 - S(t)
\]

Ví dụ, nếu S(100)=0.98, mô hình ước lượng 98% đơn vị còn chưa gặp sự kiện tại mốc 100 giờ, theo quần thể và điều kiện đã xác định. Đây là xác suất theo mô hình, không phải lời đảm bảo mọi đơn vị đều hoạt động ít nhất 100 giờ.

### 5.2. Hazard

Hazard tại thời điểm t mô tả tốc độ xảy ra sự kiện tức thời trong nhóm vẫn chưa gặp sự kiện ngay trước t:

\[
h(t) = \lim_{\Delta t \to 0}
\frac{P(t \leq T < t+\Delta t \mid T \geq t)}{\Delta t}
\]

Hazard không phải xác suất lỗi tích lũy và cũng không nhất thiết là hằng số. Nó có thể tăng theo tuổi, giảm sau giai đoạn lỗi sớm hoặc thay đổi theo tải và điều kiện môi trường.

Trong hệ thống phần mềm, hazard có thể thay đổi khi cache nóng lên, hàng đợi tích lũy, connection leak xuất hiện hoặc dependency bị suy giảm. Vì vậy, không nên mặc định mọi dữ liệu thời gian tới lỗi đều tuân theo phân phối mũ có hazard không đổi.

## 6. Kaplan–Meier với dữ liệu kiểm duyệt phải

Kaplan–Meier là ước lượng phi tham số phổ biến cho hàm sống còn khi có dữ liệu right-censored.

Tại mỗi thời điểm lỗi tⱼ:

- nⱼ: số đơn vị còn trong risk set ngay trước tⱼ.
- dⱼ: số sự kiện lỗi tại tⱼ.

Ước lượng Kaplan–Meier:

\[
\widehat{S}(t) =
\prod_{t_j \leq t}
\left(1-\frac{d_j}{n_j}\right)
\]

Một đơn vị bị kiểm duyệt không làm giảm ước lượng sống còn tại chính thời điểm kiểm duyệt, vì không có sự kiện lỗi được quan sát. Tuy nhiên, sau thời điểm đó, đơn vị rời khỏi risk set và không còn đóng góp cho các thời điểm sau.

### 6.1. Ví dụ với năm node

Giả sử năm node bắt đầu theo dõi cùng thời điểm:

- Node A lỗi ở giờ 2.
- Node B kết thúc quan sát khi vẫn hoạt động ở giờ 3.
- Node C lỗi ở giờ 4.
- Node D kết thúc quan sát khi vẫn hoạt động ở giờ 5.
- Node E kết thúc quan sát khi vẫn hoạt động ở giờ 6.

Bảng risk set:

| Thời điểm | Số còn trong risk set trước thời điểm | Sự kiện lỗi | Kiểm duyệt | Ước lượng sống còn sau thời điểm |
|---:|---:|---:|---:|---:|
| 2 | 5 | 1 | 0 | \(1 \times (1-1/5)=0.800\) |
| 3 | 4 | 0 | 1 | 0.800 |
| 4 | 3 | 1 | 0 | \(0.800 \times (1-1/3)=0.533\) |
| 5 | 2 | 0 | 1 | 0.533 |
| 6 | 1 | 0 | 1 | 0.533 |

Tại giờ 3, Node B bị kiểm duyệt và rời risk set. Ước lượng sống còn không giảm tại giờ 3 vì không có lỗi. Khi Node C lỗi ở giờ 4, risk set chỉ còn ba node, do đó xác suất có điều kiện ở thời điểm này được tính với mẫu số 3.

Ước lượng sau giờ 4 là khoảng 0.533. Đường cong không giảm ở thời điểm kiểm duyệt, nhưng các bước giảm sau đó sử dụng risk set nhỏ hơn.

### 6.2. Cách đọc đường cong

- Bước giảm xảy ra tại thời điểm có sự kiện.
- Dấu kiểm duyệt thường được vẽ trên đường cong để thể hiện thời điểm đơn vị rời theo dõi.
- Số còn trong risk set phải được hiển thị bên dưới trục thời gian.
- Đoạn cuối đường cong có ít đơn vị theo dõi thường có độ bất định lớn.
- Nếu đường cong chưa giảm tới 0.5, median survival time chưa được quan sát hoặc ước lượng trực tiếp từ đường cong mà không cần ngoại suy.

Trong ví dụ trên, S(t) còn khoảng 0.533 sau lỗi cuối cùng. Median time-to-failure không đạt được trong phạm vi quan sát. Không nên báo median bằng cách lấy thời gian lớn nhất là 6 giờ hoặc lấy trung bình các thời gian lỗi.

### 6.3. Khoảng tin cậy

Sai số chuẩn thường được ước lượng bằng công thức Greenwood:

\[
\widehat{\operatorname{Var}}(\widehat{S}(t)) =
\widehat{S}(t)^2
\sum_{t_j \leq t}
\frac{d_j}{n_j(n_j-d_j)}
\]

Khoảng tin cậy cần dùng phương pháp phù hợp với phân phối của ước lượng, chẳng hạn biến đổi log-log cho đường cong Kaplan–Meier. Khi risk set nhỏ hoặc ước lượng gần 0/1, khoảng tin cậy đối xứng đơn giản có thể hoạt động kém.

Luôn báo cáo số đơn vị còn trong risk set và số sự kiện cùng với đường cong. Một đường cong trông ổn định ở cuối thời gian nhưng chỉ còn một đơn vị được theo dõi không phải bằng chứng mạnh về độ tin cậy cao.

## 7. Likelihood có dữ liệu bị kiểm duyệt

Có thể đưa dữ liệu kiểm duyệt trực tiếp vào mô hình tham số hoặc bán tham số.

Với kiểm duyệt phải, đặt δᵢ=1 nếu quan sát được lỗi và δᵢ=0 nếu bị kiểm duyệt. Nếu f(t) là mật độ thời gian tới lỗi và S(t) là hàm sống còn, đóng góp likelihood của đơn vị i là:

\[
L_i = f(Y_i)^{\delta_i} S(Y_i)^{1-\delta_i}
\]

Do đó:

\[
L = \prod_i f(Y_i)^{\delta_i}
S(Y_i)^{1-\delta_i}
\]

Khi đơn vị lỗi, dữ liệu đóng góp mật độ tại thời điểm lỗi. Khi đơn vị bị kiểm duyệt phải, dữ liệu đóng góp xác suất nó sống lâu hơn thời gian đã quan sát. Đây là cách sử dụng đúng thông tin “đã sống ít nhất đến thời điểm này”.

Không được thay S(Yᵢ) bằng f(Yᵢ) cho quan sát bị kiểm duyệt, vì làm vậy tương đương với việc giả vờ rằng lỗi đã xảy ra đúng tại thời điểm dừng.

### 7.1. Ví dụ phân phối Weibull

Weibull thường được dùng để mô hình hóa thời gian tới lỗi. Với tham số hình dạng β và tỷ lệ η:

\[
S(t) = \exp\left[-(t/\eta)^\beta\right]
\]

\[
f(t) =
\frac{\beta}{\eta}
(t/\eta)^{\beta-1}
\exp\left[-(t/\eta)^\beta\right]
\]

Diễn giải thông thường:

- β < 1: hazard giảm theo thời gian trong mô hình Weibull.
- β = 1: hazard không đổi, tương ứng phân phối mũ.
- β > 1: hazard tăng theo thời gian.

Khi ước lượng Weibull bằng dữ liệu có kiểm duyệt, likelihood phải bao gồm cả thành phần mật độ của quan sát lỗi và thành phần sống còn của quan sát bị kiểm duyệt. Không được loại các node còn hoạt động khi kết thúc test khỏi quá trình fit.

Mô hình Weibull không tự động phù hợp với mọi hệ thống. Cần kiểm tra độ phù hợp, residual, hình dạng hazard, ảnh hưởng của tải và các nhóm cấu hình. Nếu dữ liệu có nhiều quần thể hoặc failure mode khác nhau, một Weibull duy nhất có thể che khuất các cơ chế lỗi riêng.

### 7.2. Mô hình Cox

Mô hình proportional hazards của Cox biểu diễn hazard theo biến giải thích:

\[
h(t \mid x) = h_0(t)\exp(\beta^\top x)
\]

Mô hình có thể so sánh các nhóm cấu hình, loại phần cứng, mức tải hoặc phiên bản phần mềm mà không cần chỉ định dạng tham số cho baseline hazard. Tuy nhiên, giả định proportional hazards cần được kiểm tra. Nếu tác động của một biến thay đổi theo thời gian, cần mô hình hóa tương tác với thời gian hoặc dùng phương pháp khác.

## 8. Kiểm duyệt khoảng và trái trong mô hình

Khi sự kiện được biết trong một khoảng (Lᵢ,Rᵢ], xác suất đóng góp vào likelihood là:

\[
P(L_i < T_i \leq R_i) =
F(R_i)-F(L_i) =
S(L_i)-S(R_i)
\]

Nếu kiểm duyệt trái tại Rᵢ, đóng góp là:

\[
P(T_i \leq R_i)=F(R_i)
\]

Nếu kiểm duyệt phải tại Lᵢ, đóng góp là:

\[
P(T_i > L_i)=S(L_i)
\]

Các công thức này cho thấy tại sao việc gán một timestamp giả cho sự kiện trong khoảng có thể làm sai độ chính xác. Nếu chỉ có dữ liệu kiểm tra mỗi 10 phút, ta không biết sự kiện xảy ra ở phút thứ 2 hay phút thứ 9 của khoảng. Mô hình interval-censored giữ nguyên thông tin đó.

Với delayed entry tại aᵢ, đơn vị chỉ được xem là có nguy cơ trong khoảng sau khi tham gia. Phân tích cần điều kiện theo việc đơn vị đã sống tới aᵢ; risk set tại thời điểm t chỉ gồm các đơn vị đã vào nghiên cứu và chưa gặp sự kiện hoặc bị kiểm duyệt trước t.

## 9. Trường hợp không có lỗi trong bài thử

Một kết quả phổ biến của kiểm thử độ tin cậy là không quan sát được lỗi nào. Đây không phải kết quả vô nghĩa, nhưng cũng không chứng minh tỷ lệ lỗi bằng 0 hoặc tuổi thọ vô hạn.

Giả sử N node được chạy trong một bài thử, không node nào gặp lỗi và tổng thời gian phơi nhiễm là T_total. Mỗi node đóng góp thời gian hoạt động đã quan sát tới lúc kết thúc test hoặc bị kiểm duyệt.

Nếu dùng mô hình exponential với hazard không đổi λ, ước lượng hợp lý cực đại khi không có lỗi là λ̂=0. Điều này không có nghĩa hazard thật bằng 0; nó phản ánh rằng dữ liệu chưa quan sát thấy sự kiện để xác định giá trị hữu hạn.

### 9.1. Cận trên cho hazard khi không có lỗi

Với giả định mô hình mũ, các quan sát độc lập và hazard không đổi, khi không có lỗi trong tổng exposure T_total, cận trên một phía mức tin cậy 1−α cho hazard là:

\[
\lambda_{\text{upper}} =
\frac{-\ln(\alpha)}{T_{\text{total}}}
\]

Cận dưới tương ứng cho MTBF là:

\[
MTBF_{\text{lower}} =
\frac{T_{\text{total}}}{-\ln(\alpha)}
\]

Ở mức tin cậy 95%, α=0.05 và −ln(0.05) xấp xỉ 2.996. Đây là cận theo mô hình, không phải bằng chứng rằng hệ thống không thể lỗi.

Ví dụ, nếu 10 node cùng chạy 100 giờ và không có lỗi, tổng exposure là 1.000 node-giờ. Cận trên một phía 95% cho hazard là khoảng 2.996/1000 lỗi trên mỗi node-giờ. Cận dưới cho MTBF là khoảng 1000/2.996, tức 334 node-giờ.

Phép tính chỉ hợp lệ nếu các node có thể xem như những đơn vị độc lập với hazard không đổi và cùng quần thể. Nếu cả 10 node dùng chung một nguồn điện hoặc một dependency, sự cố chung có thể làm các quan sát phụ thuộc; coi 10 node là 10 phép thử độc lập sẽ tạo độ tự tin giả.

### 9.2. Cận dưới cho độ tin cậy tại thời gian nhiệm vụ

Với mô hình exponential, độ tin cậy tại thời gian nhiệm vụ t_m là:

\[
R(t_m)=\exp(-\lambda t_m)
\]

Thay cận trên hazard vào biểu thức này cho cận dưới một phía của độ tin cậy:

\[
R_{\text{lower}}(t_m) =
\exp\left(
-\frac{-\ln(\alpha)}{T_{\text{total}}}t_m
\right)
= \alpha^{t_m/T_{\text{total}}}
\]

Ví dụ với tổng exposure 1.000 node-giờ, cận dưới 95% cho độ tin cậy ở mốc 10 giờ theo mô hình là khoảng 0.05^(10/1000), xấp xỉ 0.970. Kết quả này chỉ áp dụng cho giả định exponential và quần thể đã xác định. Nếu hazard tăng theo tuổi, phép suy luận dựa trên hazard không đổi có thể không phù hợp.

### 9.3. Vì sao phải báo cáo exposure?

Báo cáo “0 lỗi” mà không ghi số đơn vị và tổng thời gian quan sát không cho biết mức bằng chứng. Không lỗi trong 10 node-giờ rất khác không lỗi trong 100.000 node-giờ.

Cần ghi:

- Số đơn vị bắt đầu và số đơn vị kết thúc theo dõi.
- Tổng exposure, đơn vị đo và cách cộng thời gian.
- Số lỗi theo failure mode.
- Số quan sát bị kiểm duyệt và lý do.
- Mô hình và giả định dùng để tính cận tin cậy.
- Mốc mission time mà độ tin cậy được đánh giá.

Không được kết luận “đã chứng minh MTBF vô hạn” hoặc “không có rủi ro lỗi” từ một test run không quan sát thấy lỗi.

## 10. MTBF và tổng thời gian phơi nhiễm

Với mô hình exponential đơn giản, ước lượng hazard từ r sự kiện lỗi trong tổng exposure T_total là:

\[
\widehat{\lambda} = \frac{r}{T_{\text{total}}}
\]

và:

\[
\widehat{MTBF} = \frac{T_{\text{total}}}{r}
\]

Tổng exposure bao gồm thời gian của cả các đơn vị bị lỗi và các đơn vị bị kiểm duyệt, tính tới thời điểm sự kiện hoặc kết thúc quan sát tương ứng. Quan sát bị kiểm duyệt vẫn đóng góp thời gian đã hoạt động.

Cần phân biệt:

- **MTTF:** thời gian trung bình tới lỗi của đơn vị không sửa chữa hoặc tới failure endpoint đã định.
- **MTBF:** thường dùng cho hệ thống có thể sửa chữa, nhưng định nghĩa thực tế cần chỉ rõ khoảng thời gian hoạt động và cách xử lý repair/maintenance.
- **Availability:** tỷ lệ thời gian sẵn sàng, chịu ảnh hưởng cả tần suất lỗi và thời gian sửa chữa.

Với hệ thống có thể sửa chữa và nhiều lần lỗi trên cùng một đơn vị, không nên mặc nhiên dùng mô hình thời gian tới lỗi đầu tiên để mô tả mọi sự kiện lặp lại. Cần xác định mô hình recurrent events hoặc quy trình đếm sự kiện trên tổng thời gian hoạt động.

Công thức MTBF trên dựa trên mô hình hazard không đổi và giả định thích hợp về exposure. Nếu hazard thay đổi theo tuổi hoặc theo trạng thái tải, một con số trung bình có thể che giấu giai đoạn rủi ro cao.

## 11. Cạnh tranh giữa các loại sự kiện

Một đơn vị có thể gặp nhiều loại kết thúc khác nhau. Ví dụ node có thể:

- Hỏng phần cứng.
- Bị dừng vì lỗi phần mềm.
- Bị thay thế do bảo trì.
- Bị loại khỏi test vì vi phạm ngưỡng nhiệt.
- Bị mất telemetry.

Nếu mục tiêu là xác suất lỗi phần cứng, các loại sự kiện khác có thể ngăn việc quan sát lỗi phần cứng sau đó. Chúng được gọi là competing risks khi là những sự kiện loại trừ lẫn nhau đối với kết cục đang nghiên cứu.

Nếu coi một competing event như kiểm duyệt độc lập rồi dùng Kaplan–Meier để ước lượng xác suất tích lũy của lỗi phần cứng trong môi trường thực tế, kết quả có thể bị phóng đại. Cần chọn estimand phù hợp:

- Cause-specific hazard để mô tả tốc độ xảy ra một loại sự kiện trong nhóm chưa gặp bất kỳ competing event nào.
- Cumulative incidence function để ước lượng xác suất một loại sự kiện cụ thể xảy ra trước các loại sự kiện cạnh tranh trong thực tế.
- Aalen–Johansen hoặc phương pháp competing-risks phù hợp để ước lượng cumulative incidence.

Đừng gộp bảo trì chủ động, lỗi phần mềm và lỗi phần cứng vào cùng một event nếu câu hỏi nghiên cứu cần phân biệt chúng. Lưu event_type và censor_reason riêng để chọn phân tích đúng.

## 12. Áp dụng vào kiểm thử độ tin cậy

### 12.1. Bài thử soak/endurance

Trong bài thử chạy dài hạn, mỗi instance có thời điểm bắt đầu và thời điểm kết thúc quan sát. Nếu instance vẫn khỏe khi test kết thúc, nó là right-censored. Nếu instance gặp lỗi được định nghĩa trước, nó là event.

Các câu hỏi có thể phân tích:

- Xác suất một instance không gặp lỗi trước 24 giờ là bao nhiêu?
- Hazard có tăng theo thời gian chạy không?
- Có khác biệt giữa hai build hoặc hai cấu hình không?
- Đoạn cuối của test có đủ số instance trong risk set để hỗ trợ kết luận không?
- Kết quả có bị lệch vì instance có cảnh báo bị rút khỏi thử nghiệm không?

### 12.2. Failover và thời gian phục hồi

Nếu đo thời gian từ lúc fault injection tới lúc dịch vụ phục hồi, mỗi run có thể:

- Phục hồi trước khi kết thúc cửa sổ quan sát: ghi thời gian event.
- Chưa phục hồi khi kết thúc cửa sổ quan sát: ghi right-censored recovery time, đồng thời đánh dấu SLO deadline breach nếu deadline đã qua.
- Bị hủy do runner hoặc telemetry gặp lỗi: ghi censor reason riêng và đánh giá liệu việc kết thúc có liên quan tới trạng thái phục hồi không.

Nếu RTO là 120 giây, một run chưa phục hồi ở giây 120 đã vi phạm mục tiêu RTO. Việc nó được theo dõi tiếp tới giây 300 rồi phục hồi không xóa vi phạm deadline. Có thể phân tích time-to-recovery tới giây 300, nhưng phải báo riêng kết quả đạt/không đạt RTO.

### 12.3. SLI/SLO và cửa sổ quan sát

Cần phân biệt dữ liệu time-to-event với dữ liệu SLI dạng tỷ lệ hoặc chuỗi thời gian. Một node chưa hỏng khi test kết thúc là right-censored cho phân tích thời gian tới lỗi; điều đó không tự động có nghĩa mọi request trong thời gian test đều thành công.

Ví dụ, một dịch vụ có thể chưa crash nhưng đã có 3% request vượt latency objective. Availability, latency và error budget cần được tính từ request hoặc thời gian theo định nghĩa SLI. Phân tích sống còn trả lời một câu hỏi khác: thời gian tới một sự kiện cụ thể.

Không dùng một đường cong Kaplan–Meier để thay thế mọi SLI. Xác định event endpoint trước, sau đó chọn phép đo phù hợp với câu hỏi.

## 13. Thiết kế thu thập dữ liệu

Một bản ghi phân tích sống còn nên giữ ít nhất:

| Trường | Ý nghĩa |
|---|---|
| unit_id | ID ổn định của đơn vị quan sát |
| run_id | ID của test run |
| cohort | Nhóm build, cấu hình, phần cứng hoặc điều kiện tải |
| start_at | Mốc bắt đầu tính thời gian |
| entry_at | Thời điểm đơn vị bắt đầu tham gia risk set nếu có delayed entry |
| stop_at | Thời điểm lỗi hoặc kết thúc theo dõi |
| duration | Thời gian từ mốc phù hợp tới stop |
| event_observed | 1 nếu sự kiện quan tâm được quan sát, 0 nếu bị kiểm duyệt |
| event_type | Loại sự kiện nếu có |
| censor_reason | Lý do kiểm duyệt nếu không có event |
| last_healthy_at | Mốc cuối cùng xác nhận đơn vị còn khỏe |
| telemetry_status | Mức đầy đủ của dữ liệu quan sát |
| workload_profile | Phiên bản hoặc ID profile tải |
| config_version | Phiên bản cấu hình đã chạy |
| environment | Region, zone, host hoặc loại môi trường |
| covariates | Tải, nhiệt độ, latency, phiên bản và biến giải thích khác |

Định nghĩa timestamp phải nhất quán. Với thời lượng, ưu tiên đồng hồ monotonic trong một tiến trình hoặc một nguồn đo được đồng bộ. Timestamp wall clock hữu ích cho đối chiếu sự kiện giữa hệ thống, nhưng có thể bị ảnh hưởng bởi clock adjustment và lệch đồng hồ. Cần ghi rõ timezone và cách tính elapsed duration.

Nếu chỉ biết node còn khỏe ở lần kiểm tra cuối lúc 10:00 và phát hiện lỗi lúc 10:05, sự kiện là interval-censored trong khoảng đó. Không được tự đặt stop_at=10:05 như thể đó là thời điểm lỗi chính xác; hãy lưu last_healthy_at và first_failed_at.

## 14. Kiểm tra chất lượng dữ liệu trước khi phân tích

Trước khi fit mô hình, kiểm tra:

- Thời gian quan sát không âm và có đơn vị thống nhất.
- event_observed chỉ nhận giá trị được quy định.
- Nếu event_observed=1, phải có event type và timestamp sự kiện hợp lệ.
- Nếu event_observed=0, phải có censor reason và timestamp dừng theo dõi.
- Không có thời điểm sự kiện sau thời điểm censor.
- Đơn vị có delayed entry không được đưa vào risk set trước entry_at.
- Không nhân đôi unit_id trong cùng một episode nếu mô hình giả định một quan sát mỗi đơn vị.
- Kiểm tra timestamp sai thứ tự, clock reset và khoảng telemetry bị mất.
- Đối chiếu số event với log sự cố, incident record và dữ liệu monitoring.
- Tách failure mode và competing event nếu câu hỏi yêu cầu.

Một trạng thái censored thiếu lý do không nhất thiết làm dữ liệu vô dụng, nhưng làm giảm khả năng đánh giá giả định kiểm duyệt độc lập. Hãy ghi nhận tỷ lệ không rõ lý do và thực hiện sensitivity analysis.

## 15. Các lỗi phân tích thường gặp

- **Coi censor time là failure time:** làm thời gian tới lỗi bị rút ngắn giả tạo và hazard bị ước lượng sai.
- **Xóa mọi quan sát không có lỗi:** bỏ phí thời gian hoạt động đã quan sát và gây thiên lệch chỉ giữ các đơn vị hỏng.
- **Tính trung bình chỉ trên các đơn vị đã hỏng:** không phản ánh đầy đủ quần thể, đặc biệt khi nhiều đơn vị bị kiểm duyệt.
- **Coi mọi censoring là độc lập:** có thể tạo kết luận lạc quan nếu đơn vị có nguy cơ cao bị rút khỏi test.
- **Không lưu censor reason:** không thể phân biệt kết thúc theo lịch với mất telemetry hoặc rút do cảnh báo.
- **Không hiển thị risk set:** đường cong ở phần đuôi có thể dựa trên rất ít đơn vị.
- **Báo median dù đường cong chưa đạt 0.5:** tạo ra kết quả không được dữ liệu hỗ trợ.
- **Ngoại suy quá xa:** mô hình tham số có thể cho dự đoán xa ngoài thời gian quan sát nhưng độ bất định rất lớn.
- **Dùng Kaplan–Meier cho competing risks mà không nêu estimand:** có thể ước lượng sai xác suất tích lũy của một loại sự kiện.
- **Bỏ qua delayed entry:** tính đơn vị vào risk set trước khi chúng thực sự tham gia.
- **Giả định mọi request độc lập:** hàng triệu request trên một cluster có thể phụ thuộc cùng node, tải và sự cố chung.
- **Đồng nhất “không có lỗi” với “không có rủi ro”:** số lỗi bằng 0 chỉ tạo một cận thống kê theo exposure và giả định mô hình.
- **Gộp nhiều failure mode:** một hazard tổng hợp có thể che mất nguyên nhân cần khắc phục.
- **Bỏ qua dữ liệu telemetry thiếu:** thời điểm mất giám sát có thể không trùng thời điểm kết thúc hoạt động của dịch vụ.

## 16. Quy trình phân tích đề xuất

1. **Định nghĩa câu hỏi:** đo time-to-first-failure, time-to-recovery, reliability tại mission time hay hazard theo tuổi?
2. **Định nghĩa đơn vị:** node, instance, thiết bị, cluster, request hay episode phục hồi?
3. **Định nghĩa event:** xác định ngưỡng lỗi và timestamp có thể kiểm chứng.
4. **Định nghĩa censoring:** nêu rõ khi nào một đơn vị kết thúc quan sát mà chưa có event.
5. **Chọn mốc thời gian:** thời điểm bắt đầu, delayed entry và cách tính duration.
6. **Thu thập censor reason:** tách administrative, loss-to-follow-up, maintenance và telemetry failure.
7. **Kiểm tra giả định:** đánh giá censoring độc lập, competing risks và sự phụ thuộc giữa đơn vị.
8. **Khám phá dữ liệu:** đếm event/censor, vẽ đường cong, hiển thị risk set và kiểm tra phân bố thời gian.
9. **Chọn phương pháp:** Kaplan–Meier, interval-censored, competing-risks, Weibull, Cox hoặc mô hình recurrent events tùy estimand.
10. **Đánh giá bất định:** báo khoảng tin cậy, số quan sát còn lại và sensitivity analysis.
11. **Đối chiếu vận hành:** kiểm tra incident log, SLI/SLO, RTO/RPO và chất lượng telemetry.
12. **Báo cáo giới hạn:** nêu rõ thời gian theo dõi tối đa, tỷ lệ censoring, giả định và phần chưa thể kết luận.

## 17. Mẫu báo cáo kết quả

| Trường | Nội dung cần ghi |
|---|---|
| Test ID | Mã định danh của bài thử |
| Câu hỏi/estimand | Reliability tại thời gian nhiệm vụ, median, hazard hoặc time-to-recovery |
| Đơn vị quan sát | Node, instance, thiết bị, cluster hoặc recovery episode |
| Event definition | Điều kiện và timestamp được xem là lỗi/phục hồi |
| Observation window | Mốc bắt đầu và thời điểm kết thúc theo dõi |
| Số đơn vị | Số bắt đầu, số event, số censored và số delayed entry |
| Exposure | Tổng thời gian quan sát và đơn vị |
| Censoring | Tỷ lệ, lý do và đánh giá tính độc lập |
| Phương pháp | Kaplan–Meier, Weibull, Cox hoặc phương pháp khác |
| Kết quả | Ước lượng, khoảng tin cậy, risk table và số event |
| Giả định | Phân phối, hazard, independence, competing risks |
| SLO/RTO/RPO | Kết quả theo deadline và định nghĩa vận hành |
| Sensitivity analysis | Kết quả dưới các giả định kiểm duyệt khác nhau |
| Hạn chế | Theo dõi ngắn, risk set nhỏ, telemetry thiếu hoặc phụ thuộc giữa đơn vị |

Báo cáo cần phân biệt ba trạng thái:

- **PASS:** dữ liệu hợp lệ và các assertion đã định đạt.
- **FAIL:** phép thử hợp lệ nhưng hệ thống vi phạm một assertion hoặc mục tiêu.
- **INCONCLUSIVE/INSUFFICIENT EVIDENCE:** dữ liệu không đủ để ước lượng hoặc kết luận mục tiêu, chẳng hạn risk set quá nhỏ, thời gian theo dõi quá ngắn hoặc cơ chế censoring chưa rõ.

Không nên biến “không quan sát thấy lỗi” thành PASS nếu mục tiêu yêu cầu một cận độ tin cậy hoặc mức tin cậy mà dữ liệu chưa đạt.

## 18. Checklist trước khi kết luận

**Thiết kế và thu thập**

- [ ] Đã xác định đơn vị quan sát và event endpoint.
- [ ] Đã xác định mốc bắt đầu, thời điểm dừng và cách tính duration.
- [ ] Đã phân biệt event, right censoring, left/interval censoring và delayed entry.
- [ ] Đã lưu censor reason cho từng quan sát.
- [ ] Đã giữ lại các đơn vị chưa gặp lỗi thay vì loại bỏ chúng.
- [ ] Đã kiểm tra telemetry và timestamp.

**Phân tích**

- [ ] Đã đánh giá giả định censoring độc lập.
- [ ] Đã xem xét competing risks và phụ thuộc giữa các đơn vị.
- [ ] Đã chọn phương pháp phù hợp với loại censoring.
- [ ] Đã hiển thị risk set, số event và khoảng tin cậy.
- [ ] Đã tránh báo median hoặc percentile chưa được quan sát hỗ trợ.
- [ ] Đã tính cận khi không có lỗi theo giả định được nêu rõ.
- [ ] Đã thực hiện sensitivity analysis khi có nguy cơ informative censoring.

**Báo cáo**

- [ ] Đã ghi tổng exposure và thời gian theo dõi.
- [ ] Đã nêu mô hình, giả định và giới hạn ngoại suy.
- [ ] Đã tách kết quả time-to-event khỏi SLI dạng tỷ lệ/chuỗi thời gian.
- [ ] Đã đánh giá deadline SLO/RTO riêng với trạng thái censoring.
- [ ] Đã kết luận PASS, FAIL hoặc INCONCLUSIVE dựa trên tiêu chí có thể kiểm chứng.

## Kết luận

Khi một bài kiểm thử kết thúc trước khi lỗi xảy ra, dữ liệu không bị mất giá trị. Quan sát đó cho biết đơn vị đã hoạt động ít nhất tới thời điểm kết thúc và cần được giữ lại dưới dạng kiểm duyệt. Phân tích đúng phải phân biệt thời điểm lỗi với thời điểm dừng quan sát, xác định loại censoring, lưu nguyên nhân và kiểm tra giả định độc lập.

Kaplan–Meier và likelihood có kiểm duyệt cho phép sử dụng cả đơn vị đã lỗi lẫn đơn vị chưa lỗi. Khi không có lỗi, tổng exposure vẫn tạo bằng chứng thống kê và có thể dùng để tính cận theo một mô hình đã nêu rõ. Kết luận cần kèm risk set, khoảng tin cậy, tỷ lệ kiểm duyệt, giả định và giới hạn theo dõi. Trong kiểm thử độ tin cậy, cách báo cáo này giúp nhóm tránh khẳng định quá mức, đánh giá SLI/SLO và phục hồi chính xác hơn, đồng thời thiết kế được các bài chạy dài hạn có bằng chứng đáng tin cậy.
