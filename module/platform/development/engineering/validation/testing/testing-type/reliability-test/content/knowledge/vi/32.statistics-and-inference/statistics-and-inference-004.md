# Giả định cần kiểm tra trước khi dùng mô hình xác suất

Mô hình xác suất giúp nhóm định lượng những điều có thể xảy ra trong kiểm thử độ tin cậy: xác suất một request thất bại, số lỗi xuất hiện trong một cửa sổ, thời gian chờ đến lần lỗi tiếp theo hoặc khả năng phục hồi trong giới hạn RTO. Tuy nhiên, kết quả tính toán chỉ có ý nghĩa khi mô hình phản ánh đúng cách dữ liệu được tạo ra. Nếu giả định về đơn vị thử, tính độc lập, phân bố, tải hoặc cách ghi nhận không đúng, một con số có vẻ chính xác vẫn có thể dẫn đến quyết định sai.

Reliability testing thường có dữ liệu phụ thuộc theo thời gian, theo node, theo tenant hoặc theo đợt sự cố. Request trong cùng một run không nhất thiết là những phép thử độc lập. Tải, phiên bản, topology và dependency cũng có thể thay đổi trong lúc đo. Vì vậy, trước khi áp dụng phân phối nhị thức, Poisson, mũ, chuẩn, Weibull hoặc mô hình khác, cần mô tả quá trình sinh dữ liệu và kiểm tra các giả định tương ứng.

Bài học này thuộc chương **Thống kê và suy luận** của module **kiểm thử độ tin cậy**. Mục tiêu là xác định đúng câu hỏi và đơn vị phân tích, nhận diện giả định của mô hình xác suất, kiểm tra chúng bằng dữ liệu và thiết kế, rồi diễn giải kết quả cùng giới hạn phù hợp với SLI/SLO, RTO/RPO và rủi ro vận hành.

## 1. Bắt đầu từ câu hỏi và quá trình tạo dữ liệu

Không nên chọn một phân phối trước rồi tìm dữ liệu phù hợp với nó. Hãy bắt đầu bằng câu hỏi cần trả lời và cách quan sát được tạo ra.

Ví dụ:

- “Tỷ lệ request lỗi trong giờ peak là bao nhiêu?” cần xác định request nào thuộc mẫu số, khoảng thời gian nào và lỗi nào được tính.
- “Xác suất một lần failover vượt RTO là bao nhiêu?” cần định nghĩa một lần failover độc lập hoặc cụm điều kiện tương ứng, cùng cách xử lý run bị hủy.
- “Số timeout trong mỗi phút có tăng bất thường không?” cần xác định cửa sổ một phút, traffic exposure và liệu tốc độ lỗi có ổn định trong cửa sổ đó.
- “Thời gian đến khi process crash tiếp theo là bao lâu?” cần xác định thời điểm bắt đầu theo dõi, sự kiện crash và những lần quan sát chưa có crash khi kết thúc test.

Trước khi mô hình hóa, hãy ghi rõ:

1. **Population (tổng thể):** hệ thống, loại request, tenant, node, vùng hoặc khoảng vận hành mà kết luận hướng đến.
2. **Sample (mẫu):** dữ liệu thực sự thu thập được và cách chọn mẫu.
3. **Unit of analysis (đơn vị phân tích):** request, transaction, run, failover event, node-hour hay cửa sổ thời gian.
4. **Outcome (kết quả):** biến cần đo, ví dụ success/failure, latency, số lỗi hoặc thời gian phục hồi.
5. **Exposure (mức phơi nhiễm):** số request, thời gian chạy, số node hoặc số cơ hội xảy ra sự kiện.
6. **Observation window (cửa sổ quan sát):** thời điểm bắt đầu, kết thúc và cách chia cửa sổ.
7. **Estimand (đại lượng cần ước lượng):** xác suất, tỷ lệ, trung bình, phân vị, hazard hoặc số sự kiện trên đơn vị thời gian.
8. **Decision threshold (ngưỡng quyết định):** SLO, RTO, RPO hoặc mức rủi ro dùng để đánh giá kết quả.

Đơn vị phân tích đặc biệt quan trọng. Một lần failover có thể tạo ra 20.000 request, nhưng 20.000 request đó cùng chịu một sự kiện chung. Nếu câu hỏi là xác suất failover vượt RTO, đơn vị gần với câu hỏi hơn là lần failover, không phải từng request.

## 2. Kiểm tra tính độc lập của các quan sát

Nhiều mô hình cơ bản giả định các quan sát độc lập. Hai quan sát độc lập khi biết kết quả của quan sát này không làm thay đổi xác suất hoặc phân bố của quan sát kia theo mô hình đang xét.

Trong hệ thống thực tế, các quan sát thường có phụ thuộc:

- Request trong cùng một phút cùng chịu một đợt quá tải.
- Nhiều request cùng gọi một database đang chậm.
- Các run liên tiếp dùng chung cache, queue, connection pool hoặc trạng thái cluster.
- Nhiều node trong một zone cùng chịu một sự cố mạng.
- Một lần retry được tạo ra bởi lần timeout trước.
- Một lỗi ở leader gây lỗi cho nhiều follower hoặc nhiều transaction.
- Một tenant có workload đặc thù khiến các request của tenant đó tương quan.

Nếu xem các quan sát có phụ thuộc như độc lập, sai số chuẩn thường bị đánh giá thấp và khoảng tin cậy có thể hẹp giả tạo. Mức tự tin thể hiện trên báo cáo sẽ cao hơn bằng chứng thực tế.

### 2.1. Phụ thuộc theo cụm (clustering)

Giả sử một run có 1.000 request. Khi dependency bị ngắt trong run đó, 300 request lỗi; 700 request thành công. Một run khác không có fault thì gần như tất cả request thành công.

Nếu câu hỏi là tỷ lệ request lỗi dưới điều kiện fault, có thể phân tích request-level nhưng phải tính đến việc request cùng run chia sẻ một trạng thái. Nếu câu hỏi là xác suất một run bị ảnh hưởng nghiêm trọng, hãy dùng run làm đơn vị phân tích.

Các cách xử lý:
- Tổng hợp metric theo run hoặc theo block trước khi so sánh.
- Dùng cluster-robust standard errors hoặc mô hình phân cấp khi phù hợp.
- Bootstrap theo run/cluster thay vì lấy mẫu lại từng request độc lập.
- Dùng generalized estimating equations hoặc mixed-effects model nếu có cấu trúc lặp và đủ dữ liệu.
- Thiết kế nhiều run độc lập hơn thay vì chỉ tăng request trong một run.

Không cần dùng mô hình phức tạp nếu mục tiêu chỉ là mô tả một run. Nhưng phải tránh tuyên bố suy luận ở cấp request khi dữ liệu thực sự chỉ có một vài đơn vị thử độc lập.

### 2.2. Tự tương quan theo thời gian (autocorrelation)

Metric ở phút này thường liên quan đến phút tiếp theo. Queue backlog, memory, CPU, latency và replication lag có thể duy trì trạng thái từ cửa sổ trước. Đây là tự tương quan theo thời gian.

Dấu hiệu:
- Chuỗi metric tăng/giảm chậm thay vì dao động ngẫu nhiên quanh mức nền.
- Một đợt lỗi kéo dài nhiều cửa sổ.
- Các điểm liên tiếp có giá trị gần nhau hơn các điểm cách xa.
- Residual hoặc sai số của mô hình còn mẫu hình theo thời gian.

Cách kiểm tra có thể gồm biểu đồ time series, autocorrelation function (ACF), partial autocorrelation hoặc kiểm tra residual theo thời gian. Nếu có tự tương quan, không nên áp dụng công thức sai số chuẩn cho mẫu độc lập một cách máy móc. Có thể dùng mô hình time-series, block bootstrap hoặc phân tích theo cửa sổ/episode phù hợp.

### 2.3. Khi nào có thể coi quan sát gần độc lập?

Chỉ nên dùng giả định độc lập khi thiết kế tạo ra các lần thử đủ tách biệt hoặc khi phụ thuộc còn lại không ảnh hưởng đáng kể đến mục tiêu. Ví dụ, các run được reset trạng thái, phân bố qua các thời điểm và failure domain độc lập hơn có thể gần độc lập hơn các request liên tiếp trong cùng một run.

Tuy nhiên, reset không tự động bảo đảm độc lập. Các run vẫn có thể cùng chịu một deployment, cùng một nhà cung cấp hoặc cùng một sự cố vùng. Hãy ghi nhận yếu tố chung và chọn đơn vị phân tích đúng.

## 3. Kiểm tra tính đồng nhất và ổn định theo thời gian

Một số mô hình giả định mỗi quan sát đến từ cùng một phân phối hoặc xác suất sự kiện không đổi. Điều này có thể hợp lý trong một cửa sổ vận hành ổn định, nhưng không đúng khi workload, phiên bản hoặc topology thay đổi.

Những thay đổi có thể làm phân phối đổi:
- Traffic tăng từ normal load sang peak.
- Operation mix chuyển từ đọc sang ghi.
- Deployment thay đổi code hoặc cấu hình.
- Autoscaling làm số replica và phân phối tải khác đi.
- Một zone bị mất hoặc database chuyển primary.
- Cache chuyển từ cold sang warm.
- Dependency đổi quota hoặc latency.
- Batch job, backup hoặc maintenance bắt đầu.
- Data set lớn dần hoặc phân bố key thay đổi.

Đây là **non-stationarity (không dừng)** hoặc **distribution shift (dịch chuyển phân phối)**. Nếu gộp các giai đoạn khác nhau thành một mẫu duy nhất, kết quả có thể không đại diện cho bất kỳ giai đoạn nào.

### 3.1. Kiểm tra stationarity theo câu hỏi

Stationarity không phải lúc nào cũng cần cho mọi mô hình. Với mô hình Poisson đồng nhất, tốc độ sự kiện thường được giả định không đổi trong cửa sổ; với mô hình latency, phân phối có thể thay đổi theo tải. Hãy xác định giả định cụ thể của mô hình thay vì hỏi chung chung dữ liệu có “ổn định” hay không.

Kiểm tra:
- Vẽ metric theo thời gian và đánh dấu deployment/fault/load changes.
- So sánh mean, median, variance và percentiles giữa các cửa sổ.
- So sánh arrival rate và operation mix.
- Kiểm tra change point hoặc step change.
- Phân tầng theo version, zone, tenant, load level hoặc dependency state.
- Xem residual có còn xu hướng hoặc cấu trúc chu kỳ không.

Nếu phân phối thay đổi có lý do, có thể phân tích riêng từng regime hoặc đưa biến giải thích vào mô hình. Đừng ép dữ liệu thành một phân phối đồng nhất chỉ để có một con số tổng hợp.

### 3.2. Phân biệt thay đổi xác suất với thay đổi exposure

Số lỗi tăng không nhất thiết có nghĩa xác suất lỗi tăng. Nếu traffic tăng gấp đôi, số lỗi có thể tăng dù tỷ lệ lỗi không đổi.

Ví dụ:
- Cửa sổ A có 100.000 request và 100 lỗi: error rate 0,1%.
- Cửa sổ B có 200.000 request và 200 lỗi: error rate vẫn 0,1%.

Số lỗi tăng gấp đôi, nhưng tỷ lệ lỗi trên mỗi request không đổi. Vì vậy, mô hình đếm cần exposure phù hợp (số request hoặc thời gian hoạt động), còn mô hình xác suất cần đúng mẫu số.

## 4. Kiểm tra giả định của mô hình Bernoulli và nhị thức

Mô hình Bernoulli mô tả một phép thử có hai kết quả, thường mã hóa success/failure. Phân phối nhị thức mô tả số lần thành công hoặc thất bại trong một số phép thử cố định.

Với X là số lần thất bại trong n phép thử, mô hình nhị thức cơ bản có dạng:

\[
X \sim \operatorname{Binomial}(n,p)
\]

Các giả định quan trọng:

1. Số phép thử n được xác định.
2. Mỗi phép thử có hai trạng thái theo định nghĩa outcome.
3. Xác suất lỗi p giống nhau cho các phép thử trong mô hình.
4. Các phép thử độc lập.
5. Outcome được ghi nhận nhất quán và mẫu số đầy đủ.

Ví dụ reliability: đếm số request timeout trong 10.000 request. Mô hình nhị thức có thể phù hợp nếu mỗi request là một phép thử có cùng xác suất timeout và độc lập theo điều kiện đã định. Nếu 10.000 request được gửi trong một đợt database outage, xác suất lỗi thay đổi theo thời gian và các request phụ thuộc vào cùng sự kiện; giả định cơ bản có thể không phù hợp.

### 4.1. Các dấu hiệu vi phạm giả định nhị thức

- Error rate khác nhau rõ giữa node, zone hoặc tenant.
- Request trong cùng cửa sổ có tương quan.
- Tỷ lệ lỗi thay đổi theo tải hoặc theo thời gian.
- Có nhiều loại request với xác suất lỗi khác nhau.
- Request bị retry nhưng vẫn được đếm như phép thử mới mà không định nghĩa.
- Request bị hủy hoặc thiếu telemetry khiến mẫu số không đầy đủ.

Cách xử lý:
- Phân tầng theo loại request hoặc điều kiện tải.
- Mô hình hóa xác suất lỗi theo covariates như load, version, zone.
- Dùng beta-binomial hoặc mô hình phân cấp khi có overdispersion và cấu trúc nhóm.
- Dùng logistic regression nếu outcome nhị phân và cần xét yếu tố giải thích.
- Phân tích theo run/cluster khi lỗi cùng chịu một sự kiện chung.

Không nên coi beta-binomial hoặc logistic regression là cách tự động sửa mọi vấn đề. Chúng vẫn cần giả định riêng và đủ dữ liệu.

## 5. Kiểm tra giả định của mô hình Poisson

Phân phối Poisson thường được dùng để mô hình hóa số sự kiện trong một khoảng thời gian hoặc exposure cố định:

\[
X \sim \operatorname{Poisson}(\lambda t)
\]

Trong đó lambda là tốc độ sự kiện trên một đơn vị exposure và t là độ dài cửa sổ hoặc mức exposure tương ứng.

Mô hình Poisson đồng nhất thường dựa trên các giả định:
- Sự kiện xảy ra độc lập trong các khoảng không chồng lấn (independent increments).
- Tốc độ trung bình lambda không đổi trong cửa sổ đang xét.
- Xác suất có nhiều hơn một sự kiện trong một khoảng rất nhỏ là không đáng kể trong giới hạn của mô hình.
- Cách ghi nhận sự kiện không bỏ sót hoặc đếm trùng.

Ví dụ, số process crash mỗi ngày có thể được mô hình hóa bằng Poisson nếu hệ thống tương đối ổn định và crash xảy ra với tốc độ gần như không đổi theo exposure. Nhưng nếu crash tăng trong giờ peak, sau deployment hoặc khi memory tiến gần giới hạn, một tốc độ duy nhất có thể không phù hợp.

### 5.1. Kiểm tra overdispersion và underdispersion

Với Poisson lý tưởng, kỳ vọng và phương sai của số đếm bằng nhau:

\[
E[X] = \operatorname{Var}(X) = \lambda t
\]

Nếu phương sai lớn hơn trung bình đáng kể, có thể có **overdispersion** do clustering, rate thay đổi, nhiều nhóm khác nhau hoặc các đợt sự cố. Nếu phương sai nhỏ hơn trung bình, có thể có **underdispersion** do giới hạn số sự kiện, lịch kiểm tra hoặc cơ chế điều tiết.

Có thể bắt đầu bằng cách chia dữ liệu thành các cửa sổ có exposure tương đương, tính mean/variance và xem residual. Đây là chẩn đoán sơ bộ, không phải bằng chứng duy nhất. Nếu có overdispersion, cân nhắc negative binomial, Poisson regression với biến giải thích hoặc mô hình phân cấp. Nếu rate thay đổi theo thời gian, mô hình hóa lambda theo thời gian hoặc chia regime có ý nghĩa.

### 5.2. Số lỗi cần chuẩn hóa theo exposure

So sánh 5 lỗi trong một giờ với 5 lỗi trong 10.000 request là không có ý nghĩa nếu không biết exposure. Chọn exposure phù hợp:
- Request hoặc transaction count.
- Node-hour hoặc instance-hour.
- Database query count.
- Message processing attempts.
- Số lần failover được thực hiện.

Báo cáo rõ rate, ví dụ lỗi trên một triệu request hoặc crash trên một nghìn node-hour. Không đổi exposure giữa các nhóm mà không đưa vào mô hình.

## 6. Kiểm tra giả định của phân phối mũ và hazard

Phân phối mũ thường mô tả thời gian chờ đến sự kiện tiếp theo trong một quá trình Poisson đồng nhất. Một đặc tính quan trọng là **memoryless**: với mô hình lý tưởng, xác suất sự kiện xảy ra trong khoảng tiếp theo không phụ thuộc vào thời gian đã chờ.

Hàm sống còn và hazard của phân phối mũ:

\[
S(t)=e^{-\lambda t}, \qquad h(t)=\lambda
\]

Hazard không đổi theo thời gian là giả định mạnh. Trong reliability, nó có thể không phù hợp:
- Thiết bị hoặc process có nguy cơ lỗi tăng theo tuổi.
- Memory leak làm nguy cơ crash tăng dần theo thời gian chạy.
- Sau deploy, lỗi có thể tập trung ở giai đoạn khởi động.
- Một thành phần có thể có nguy cơ lỗi cao ở giai đoạn burn-in rồi ổn định.
- Một dependency có thể suy giảm theo chu kỳ tải.

Nếu hazard thay đổi theo thời gian, Weibull hoặc mô hình survival khác có thể phù hợp hơn. Weibull cho phép hazard tăng, giảm hoặc giữ không đổi tùy shape parameter; nhưng cần kiểm tra fit và không chọn chỉ vì tên phân phối phổ biến.

### 6.1. Dữ liệu censored

Trong một bài test kết thúc sau 100 giờ, một số process có thể chưa crash. Ta biết chúng đã sống ít nhất 100 giờ, nhưng không biết thời gian đến crash cuối cùng. Đây là **right-censoring**.

Không nên bỏ các process chưa crash rồi chỉ tính trung bình thời gian của những process đã crash. Cách đó tạo survivorship bias và thường đánh giá tuổi thọ sai lệch.

Survival analysis có thể xử lý right-censored observations nếu giả định censoring phù hợp. Cần ghi rõ:
- Thời điểm bắt đầu theo dõi.
- Thời điểm xảy ra failure hoặc kết thúc quan sát.
- Trạng thái event/censored.
- Lý do dừng quan sát.
- Các yếu tố có thể liên quan cả đến censoring và failure.

Nếu test bị dừng vì hệ thống quá tải, việc dừng có thể liên quan trực tiếp đến rủi ro cần đo; không thể xem đó là censoring ngẫu nhiên mà không phân tích.

## 7. Kiểm tra giả định của phân phối chuẩn

Phân phối chuẩn thường được dùng cho sai số, trung bình hoặc một số biến liên tục. Không nên mặc định latency, thời gian phục hồi hoặc kích thước queue có phân phối chuẩn.

Latency thường:
- Không âm.
- Lệch phải.
- Có đuôi dài.
- Có nhiều mode do cache hit/miss hoặc nhiều loại request.
- Có spike do GC, retry hoặc dependency.

Do đó, histogram latency có thể không phù hợp với phân phối chuẩn. Trung bình và độ lệch chuẩn có thể bị chi phối bởi outlier, trong khi p95/p99 mới phản ánh trải nghiệm tail latency.

### 7.1. Khi nào định lý giới hạn trung tâm hữu ích?

Định lý giới hạn trung tâm (CLT) nói rằng trong những điều kiện nhất định, phân phối lấy mẫu của trung bình có thể gần chuẩn khi cỡ mẫu đủ lớn. Nó không nói rằng dữ liệu gốc phải chuẩn, cũng không sửa được phụ thuộc mạnh hoặc mẫu không đại diện.

Nếu các quan sát có đuôi rất nặng, phụ thuộc hoặc variance không hữu hạn, điều kiện CLT thông thường có thể không áp dụng. Cần kiểm tra đơn vị độc lập và cấu trúc lấy mẫu trước khi dựa vào xấp xỉ chuẩn.

### 7.2. Chọn thống kê robust

Với latency hoặc thời gian restore lệch phải, có thể báo cáo:
- Median và các percentile.
- Interquartile range (IQR).
- p95/p99 theo từng run.
- Bootstrap confidence interval phù hợp với đơn vị lấy mẫu.
- Log transformation khi mô hình và diễn giải cho phép.

Không nên biến đổi log rồi diễn giải trực tiếp hệ số như mức thay đổi tuyệt đối. Cần chuyển đổi kết quả về thang đo phù hợp và giải thích rõ.

## 8. Kiểm tra lấy mẫu và tính đại diện

Mô hình có thể đúng về mặt toán học nhưng mẫu không đại diện cho tổng thể. Ví dụ, chỉ thử một region, một tenant lớn hoặc một loại request rồi suy rộng cho toàn bộ hệ thống.

Các dạng bias thường gặp:

- **Selection bias:** mẫu được chọn theo cách liên quan đến outcome.
- **Survivorship bias:** chỉ giữ node/run còn sống đến cuối test, bỏ các trường hợp đã lỗi sớm.
- **Convenience sampling:** chọn các request hoặc thời điểm dễ lấy dữ liệu.
- **Coverage bias:** thiếu nhóm tenant, zone, loại request hoặc failure mode.
- **Instrumentation bias:** một số lỗi không được ghi nhận hoặc log mất khi process crash.
- **Reporting bias:** chỉ báo cáo run thành công hoặc chỉ chọn cửa sổ đẹp.

Cần xác định tổng thể mà kết luận muốn áp dụng và kiểm tra mẫu bao phủ các nhóm quan trọng. Nếu traffic production có phân bố theo tenant, region và endpoint, workload test nên mô tả được các nhóm đó hoặc nêu rõ phạm vi không bao phủ.

### 8.1. Lấy mẫu theo tầng

Khi các nhóm có xác suất lỗi khác nhau, có thể phân tầng theo:
- Normal/peak/near-limit load.
- Region hoặc availability zone.
- Endpoint/operation type.
- Version/configuration.
- Tenant class hoặc workload class.
- Dependency state.

Sau đó báo cáo từng tầng và tổng hợp có trọng số phù hợp với phân bố tổng thể. Không lấy trung bình đơn giản các tầng nếu tỷ trọng traffic thực tế khác nhau.

## 9. Kiểm tra dữ liệu thiếu, lỗi đo và định nghĩa outcome

Dữ liệu bị thiếu có thể không ngẫu nhiên. Process crash có thể làm mất log cuối; collector quá tải có thể bỏ metric đúng lúc hệ thống xấu nhất; request timeout có thể không ghi được completion event.

Cần phân biệt:
- **Missing completely at random:** thiếu dữ liệu không liên quan đến biến quan sát hoặc outcome.
- **Missing at random conditional on observed data:** thiếu có thể giải thích bằng các biến đã quan sát.
- **Missing not at random:** khả năng thiếu phụ thuộc vào chính giá trị chưa quan sát hoặc sự kiện lỗi.

Nếu log bị mất nhiều hơn khi process crash, chỉ phân tích log còn lại sẽ đánh giá thấp failure. Cần đối chiếu nguồn độc lập như broker delivery record, database audit, client-side probe hoặc platform event.

Định nghĩa outcome cũng phải rõ:
- Timeout có được tính là failure không?
- Client cancellation có thuộc phạm vi reliability không?
- Retry thành công có được tính là request thành công hay vẫn ghi nhận lần thử đầu thất bại?
- Một transaction tạo hai side effect nhưng response trả success được tính thế nào?
- Một lần failover bị hủy vì stop condition có được tính là failed run không?

Không thay đổi định nghĩa giữa các cửa sổ hoặc phiên bản mà không ghi lại.

## 10. Kiểm tra giả định về measurement và instrumentation

Mô hình xác suất chỉ tốt khi phép đo phản ánh đúng sự kiện.

Các điểm cần xác minh:
- Timestamp dùng UTC/offset nhất quán và đồng hồ được đồng bộ phù hợp.
- Latency đo bằng monotonic clock trong cùng clock domain.
- Metric histogram có bucket đủ chi tiết cho tail latency.
- Counter không reset hoặc wrap mà không được xử lý.
- Sampling rate của trace không thay đổi theo trạng thái lỗi ngoài dự kiến.
- Log có Run ID, request ID và failure-domain label.
- Retry không bị đếm thành request gốc hoặc ngược lại.
- Denominator bao gồm đúng số cơ hội xảy ra outcome.
- Metric bị drop hoặc scrape fail được đánh dấu.

Nếu instrumentation thay đổi giữa các phiên bản, trend có thể phản ánh thay đổi cách đo chứ không phải thay đổi reliability. Cần version hóa metric definition và dashboard query.

## 11. Kiểm tra confounding và biến giải thích

Confounder là biến liên quan đến cả điều kiện thử và outcome, có thể làm mối liên hệ quan sát bị hiểu sai.

Ví dụ, nhóm so sánh version A chạy ở normal load vào buổi sáng và version B chạy ở peak load buổi chiều. Error rate của B cao hơn, nhưng khác biệt có thể do tải chứ không phải phiên bản.

Các confounder thường gặp:
- Arrival rate và concurrency.
- Operation mix và payload.
- Cache warm/cold.
- Số replica và autoscaling.
- Region, host type và network path.
- Database size, index và replication lag.
- Background job, backup và maintenance.
- Dependency version/quota.
- Thời điểm trong ngày và traffic seasonality.

Cách giảm confounding:
1. Thiết kế A/B trong cùng điều kiện hoặc block tương đương.
2. Randomize thứ tự chạy khi có thể.
3. Giữ tải, dữ liệu và topology cố định nếu chúng không phải biến thử.
4. Ghi nhận biến giải thích trong run manifest.
5. Phân tầng hoặc điều chỉnh trong mô hình nếu có đủ dữ liệu.
6. Chạy sensitivity analysis để xem kết luận có thay đổi khi giả định thay đổi không.

Điều chỉnh thống kê không thể bù hoàn toàn cho biến quan trọng chưa được đo. Nếu thiếu thông tin về workload hoặc trạng thái dependency, hãy nêu giới hạn thay vì khẳng định nguyên nhân.

## 12. Kiểm tra giả định về retry, duplicate và sự kiện phụ thuộc

Reliability test thường có retry, redelivery và recovery. Các lần thử sau có thể được tạo ra bởi lỗi trước đó, nên không thể coi chúng là những sự kiện độc lập.

Ví dụ:
- Một request timeout tạo hai retry.
- Mỗi retry lại timeout và tạo thêm request.
- Một message được redeliver sau khi worker crash.
- Một transaction được client gửi lại do response bị mất.
- Một node restart tạo thêm health check và reconnect traffic.

Nếu đếm mọi attempt như một request độc lập, tỷ lệ lỗi có thể bị khuếch đại hoặc mẫu số bị hiểu sai. Cần lưu cả:
- Logical operation ID.
- Attempt number.
- Retry reason.
- Original request/transaction ID.
- Outcome cuối cùng của logical operation.
- Side effect đã commit hay chưa.

Có thể phân tích riêng attempt-level reliability và logical-operation reliability. Ví dụ, 3 attempt thất bại rồi attempt thứ tư thành công là bốn attempt có ba failure, nhưng một logical operation cuối cùng hoàn tất. Hai metric trả lời hai câu hỏi khác nhau.

## 13. Kiểm tra giả định bằng dữ liệu như thế nào?

Không có một phép kiểm tra duy nhất chứng minh mọi giả định. Kết hợp hiểu biết hệ thống, thiết kế thí nghiệm, biểu đồ và chẩn đoán thống kê.

| Giả định | Cách kiểm tra | Dấu hiệu cảnh báo | Hướng xử lý |
|---|---|---|---|
| Độc lập | Xem thiết kế run, ACF, cluster pattern | Lỗi tập trung theo run/zone/time | Cluster analysis, block hoặc mô hình phụ thuộc |
| Cùng xác suất/phân phối | So sánh theo version, load, tenant, zone | Error rate/latency khác rõ giữa nhóm | Stratify hoặc thêm covariates |
| Rate không đổi | Plot count/rate theo cửa sổ | Trend, seasonality, change point | Poisson regression theo thời gian hoặc chia regime |
| Poisson mean≈variance | So mean/variance, residual | Overdispersion/underdispersion | Negative binomial hoặc mô hình phù hợp |
| Normality | Histogram, Q-Q plot, residual | Skew, heavy tail, multimodality | Robust statistics hoặc phân phối khác |
| Censoring phù hợp | Kiểm tra lý do kết thúc theo dõi | Dừng test do chính failure | Survival model và phân tích censoring |
| Mẫu đại diện | So sánh sample với traffic/population | Thiếu tenant/region/endpoint quan trọng | Stratified sampling, nêu phạm vi |
| Đo lường đầy đủ | Đối chiếu log, client, broker, database | Mất event khi crash/overload | Nguồn audit độc lập, đánh dấu missing |

Kiểm định thống kê có thể giúp phát hiện sai lệch, nhưng p-value lớn không chứng minh giả định đúng. Với mẫu nhỏ, kiểm định có thể thiếu power. Hãy kết hợp kiểm tra đồ thị, hiểu biết về cơ chế sinh dữ liệu và đánh giá mức độ sai lệch có ảnh hưởng đến kết luận không.

## 14. Ví dụ: có nên dùng mô hình nhị thức cho error rate?

Một nhóm gửi 100.000 request qua một service và quan sát 500 lỗi, error rate là 0,5%. Nhóm muốn tính khoảng tin cậy cho xác suất lỗi.

Trước khi dùng mô hình nhị thức, hãy hỏi:

1. 100.000 request có cùng loại và cùng điều kiện tải không?
2. Các request có độc lập hay cùng chịu một số đợt dependency outage?
3. Có request retry được tính như attempt riêng không?
4. Có mất log khi process crash hoặc timeout không?
5. Tỷ lệ lỗi có thay đổi giữa các cửa sổ thời gian không?
6. Có nhiều tenant hoặc zone với tỷ lệ lỗi khác nhau không?
7. Kết luận hướng đến request trong profile này hay mọi request production?

Giả sử 500 lỗi tập trung trong ba đợt outage, còn các thời điểm khác gần như không có lỗi. Mô hình nhị thức với một p cố định và độc lập có thể đánh giá thấp biến động và cho khoảng tin cậy quá hẹp. Có thể phân tích theo outage episode, load window hoặc run; mô hình hóa theo thời gian và điều kiện dependency; hoặc dùng phương pháp cluster-aware.

Nếu 500 lỗi phân bố rải rác trong nhiều request độc lập hơn, cùng profile và không có biến đổi lớn, mô hình nhị thức có thể là một xấp xỉ hợp lý. Dù vậy, cần báo cáo mẫu số, khoảng thời gian, định nghĩa lỗi và phạm vi workload.

## 15. Ví dụ: dùng Poisson cho số lần crash

Một cụm có 20 node được quan sát trong 30 ngày. Nhóm ghi nhận 6 lần process crash và muốn báo cáo crash rate.

Nếu mỗi node hoạt động đủ 30 ngày, exposure là 600 node-day. Rate quan sát là 6/600 = 0,01 crash/node-day. Nhưng trước khi dùng Poisson, cần kiểm tra:
- Các node có cùng loại, cấu hình và workload không?
- Crash có tập trung ở một node hoặc một deployment không?
- Một crash có tạo ra crash khác do restart loop không?
- Node có thời gian ngừng hoạt động khác nhau không?
- Sự kiện crash có được ghi đầy đủ không?
- Có thay đổi version hoặc tải trong 30 ngày không?

Nếu 6 crash đều xảy ra trong một đợt deploy, giả định rate không đổi và independent increments có thể không phù hợp. Nên phân tích theo version/deployment hoặc episode. Nếu exposure khác nhau, dùng node-time thực tế thay vì lấy số ngày lịch nhân số node danh nghĩa.

## 16. Khi giả định không đúng: chọn cách xử lý

Không phải mọi vi phạm giả định đều buộc phải bỏ mô hình. Mức độ ảnh hưởng phụ thuộc câu hỏi và mục đích quyết định.

Các lựa chọn:
- **Redefine the unit:** đổi từ request sang run, episode, node-hour hoặc logical operation.
- **Stratify:** phân tích riêng normal/peak, version, zone, tenant hoặc dependency state.
- **Add covariates:** đưa tải, version, topology hoặc thời gian vào mô hình.
- **Use clustered methods:** điều chỉnh phụ thuộc theo run/host/zone.
- **Model time variation:** dùng rate thay đổi theo thời gian, survival model hoặc time-series.
- **Use robust/non-parametric methods:** khi phân phối lệch hoặc có outlier hợp lệ.
- **Collect better data:** bổ sung exposure, audit, timestamp, run ID hoặc instrumentation.
- **Limit the claim:** thu hẹp kết luận đúng với workload và thời gian đã quan sát.

Không nên chọn mô hình chỉ vì nó cho khoảng tin cậy đẹp hoặc kết luận pass. Mục tiêu là mô tả bất định trung thực để hỗ trợ quyết định reliability.

## 17. Mẫu checklist giả định trước khi phân tích

~~~yaml
analysis_id: REL-STAT-ASSUMPTIONS-004
question: Estimate request failure probability under peak workload

target:
  population: peak-workload requests for checkout journey
  sample_window: "2026-12-10T02:00:00Z/2026-12-10T04:00:00Z"
  unit_of_analysis: logical_request
  outcome: failed_or_timed_out
  denominator: eligible_logical_requests
  exposure: request_count

candidate_model:
  family: binomial
  parameter: failure_probability

assumptions:
  binary_outcome:
    checked: true
    evidence: "Success/failure mapping reviewed"
  independent_units:
    checked: false
    evidence: "Requests may cluster within outage episodes"
  common_probability:
    checked: false
    evidence: "Need stratification by zone and dependency state"
  stable_workload:
    checked: true
    evidence: "Arrival rate and operation mix monitored"
  complete_measurement:
    checked: false
    evidence: "Client and server timeout events not fully reconciled"

diagnostics:
  time_series_review: pending
  autocorrelation_review: pending
  cluster_review: pending
  denominator_reconciliation: pending
  sensitivity_analysis: pending

decision:
  model_approved: false
  limitations:
    - "Do not treat attempts as independent logical requests"
    - "Reconcile missing client timeout records"
  next_action: "Stratify by outage episode and verify event completeness"
~~~

Đây là mẫu quản lý giả định, không phải cấu hình chạy tự động. Chỉ đánh dấu checked: true khi đã có bằng chứng cụ thể. Nếu chưa kiểm tra, giữ trạng thái pending/false và ghi giới hạn.

## 18. Những sai lầm thường gặp

- **Chọn phân phối trước câu hỏi:** mô hình không khớp đơn vị phân tích hoặc quá trình sinh dữ liệu.
- **Coi mọi request là độc lập:** bỏ qua clustering theo run, zone, dependency và thời gian.
- **Gộp normal và peak:** xác suất lỗi khác nhau theo workload nhưng bị che trong một tỷ lệ tổng.
- **Dùng Poisson khi rate thay đổi mạnh:** số đếm và khoảng dự báo không còn phù hợp.
- **Dùng exponential cho mọi thời gian đến lỗi:** hazard có thể tăng theo tuổi hoặc thay đổi theo version.
- **Giả định latency chuẩn:** phân phối lệch phải và tail latency bị mô tả sai.
- **Bỏ qua right-censoring:** chỉ phân tích process đã crash, bỏ process còn sống khi test kết thúc.
- **Bỏ qua missing data khi crash:** log có thể mất đúng lúc failure nghiêm trọng nhất.
- **Đếm retry như logical request mới:** sai cả mẫu số và ý nghĩa error rate.
- **Dựa vào p-value để chứng minh giả định:** không bác bỏ giả định không có nghĩa giả định đã đúng.
- **Tăng số request trong một run để thay thế nhiều run độc lập:** không khắc phục phụ thuộc theo cluster.
- **Không ghi giới hạn suy luận:** kết quả của một profile bị suy rộng sang mọi tải và topology.

## 19. Checklist trước khi dùng mô hình xác suất

- [ ] Câu hỏi, population và estimand được định nghĩa rõ.
- [ ] Đơn vị phân tích khớp với câu hỏi: request, logical operation, run, episode hay node-time.
- [ ] Outcome, denominator và exposure được xác định nhất quán.
- [ ] Đã xem xét phụ thuộc theo thời gian, run, node, zone và dependency.
- [ ] Đã kiểm tra tính ổn định của workload, version, topology và rate.
- [ ] Đã xem xét clustering, autocorrelation và common-cause failure.
- [ ] Giả định của phân phối được liệt kê cụ thể.
- [ ] Đã kiểm tra overdispersion/underdispersion nếu dùng mô hình đếm.
- [ ] Đã kiểm tra skew, tail và censoring nếu phân tích latency hoặc time-to-failure.
- [ ] Mẫu đại diện cho population hoặc giới hạn suy rộng được ghi rõ.
- [ ] Missing data, sampling và instrumentation bias đã được đánh giá.
- [ ] Retry, redelivery và duplicate được phân biệt ở attempt-level và logical-operation level.
- [ ] Confounders và biến thay đổi theo thời gian được ghi nhận.
- [ ] Chẩn đoán dùng biểu đồ, residual và hiểu biết hệ thống, không chỉ p-value.
- [ ] Có sensitivity analysis hoặc phương án thay thế khi giả định không vững.
- [ ] Kết luận gắn với SLI/SLO, RTO/RPO và nêu rõ bất định.

## 20. Ghi nhớ

Mô hình xác suất chỉ đáng tin khi giả định phù hợp với cách hệ thống tạo ra dữ liệu. Trước khi tính toán, hãy xác định population, đơn vị phân tích, outcome, denominator, exposure và cửa sổ quan sát. Kiểm tra tính độc lập, cùng phân phối, ổn định theo thời gian, tính đại diện, dữ liệu thiếu và chất lượng đo lường.

Request trong cùng run, node hoặc outage episode thường có phụ thuộc; workload và xác suất lỗi có thể thay đổi theo tải, version và topology. Chọn mô hình theo câu hỏi, kiểm tra giả định bằng thiết kế và diagnostics, rồi điều chỉnh đơn vị, phân tầng hoặc phương pháp khi cần. Nếu bằng chứng chưa đủ, hãy giới hạn kết luận thay vì trình bày một con số chính xác giả tạo.
