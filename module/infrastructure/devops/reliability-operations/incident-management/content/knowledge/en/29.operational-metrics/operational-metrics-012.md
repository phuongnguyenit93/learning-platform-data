# Giải thích sai lệch do dữ liệu thiếu, thay đổi phân cấp và mẫu quá nhỏ

> **Chương:** Đo lường vận hành  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

**Tình huống mở đầu.** Dashboard cho thấy tỷ lệ lỗi API giảm từ 2,4% xuống 0,6% sau một đợt thay đổi cấu hình. Đội vận hành chuẩn bị kết luận rằng dịch vụ đã ổn định. Khi kiểm tra kỹ, một collector ở region có nhiều lỗi đã ngừng gửi metric; tên một nhóm endpoint vừa được đổi và được gom vào một nhóm khác; lượng request trong giờ thấp điểm chỉ còn vài chục. Tỷ lệ trên dashboard trông tốt hơn, nhưng dữ liệu không đủ để chứng minh chất lượng dịch vụ đã cải thiện.

Một chỉ số vận hành không chỉ là con số. Nó là kết quả của một định nghĩa, một tập quan sát, một cách phân loại và một phép tổng hợp. Dữ liệu thiếu có thể làm mất các lỗi; thay đổi phân cấp có thể chuyển sự kiện giữa nhóm; mẫu quá nhỏ có thể làm tỷ lệ dao động mạnh. Nếu không nhận diện các sai lệch này, đội ứng phó có thể đánh giá sai severity, đóng incident quá sớm, bỏ sót regression hoặc ưu tiên nhầm service.

Trong DEVOPS_INCIDENT_MANAGEMENT, metric cần hỗ trợ phát hiện, phân cấp, điều phối, xác nhận phục hồi và cải tiến. Vì vậy, người đọc phải biết dữ liệu đến từ đâu, đại diện cho phần nào của hệ thống, có đầy đủ và mới hay không, được phân loại theo phiên bản nào, và độ bất định của con số lớn đến đâu.

**Kết quả học tập:** Sau bài này, người học có thể:

1. Phân biệt giá trị bằng 0, dữ liệu thiếu, dữ liệu stale, không áp dụng và bị loại khỏi báo cáo.
2. Nhận diện các cơ chế gây thiếu dữ liệu và cách chúng làm sai lệch metric.
3. Đánh giá completeness, freshness, coverage và sampling.
4. Xác định numerator, denominator, đơn vị quan sát, cohort và time window.
5. Giải thích tác động của thay đổi taxonomy, hierarchy, service ownership và grouping.
6. Quản lý version của metric definition và mapping lịch sử.
7. Tổng hợp tỷ lệ có trọng số đúng cách và tránh average-of-averages.
8. Nhận diện Simpson's paradox và thay đổi thành phần cohort.
9. Diễn giải metric khi sample nhỏ hoặc sự kiện hiếm.
10. Dùng confidence interval và ngưỡng tối thiểu một cách phù hợp.
11. Phân biệt thay đổi thực của dịch vụ với thay đổi của hệ thống đo lường.
12. Viết dashboard/update có cảnh báo chất lượng dữ liệu và giới hạn kết luận.

## 1. Ba nguồn sai lệch thường gặp

Ba nhóm vấn đề trong bài này có thể xuất hiện riêng lẻ hoặc cùng lúc:

- **Dữ liệu thiếu:** một phần sự kiện, metric hoặc nhãn không được thu thập, chuyển tiếp, lưu hoặc hiển thị.
- **Thay đổi phân cấp:** cách nhóm service, endpoint, region, tenant, severity hoặc loại incident thay đổi theo thời gian.
- **Mẫu quá nhỏ:** số quan sát trong một cửa sổ hoặc cohort quá ít để tỷ lệ ổn định hoặc đại diện.

### 1.1. Vì sao phải tách ba nguồn này?

Một tỷ lệ lỗi giảm có thể do lỗi thực sự giảm, nhưng cũng có thể do collector mất dữ liệu, endpoint lỗi bị đổi nhãn, hoặc traffic của cohort lỗi giảm mạnh. Cách điều tra cho mỗi trường hợp khác nhau:

| Dấu hiệu | Câu hỏi đầu tiên |
| --- | --- |
| Tổng số sự kiện giảm bất thường | Có giảm traffic thật hay dữ liệu bị mất? |
| Một nhóm biến mất khỏi dashboard | Nhóm đã hết hoạt động hay taxonomy/mapping thay đổi? |
| Tỷ lệ tăng/giảm mạnh ở cohort nhỏ | Có đủ mẫu và thời gian quan sát không? |
| Tổng và các nhóm con không khớp | Có missing labels, double count hoặc thay đổi hierarchy? |
| Dashboard xanh nhưng customer reports tăng | Telemetry có đại diện cho user outcome không? |

### 1.2. Không kết luận từ màu sắc

Màu xanh, đỏ hoặc trạng thái pass chỉ là cách trình bày. Trước khi kết luận, kiểm tra định nghĩa, nguồn, phạm vi, completeness, freshness, denominator và các thay đổi trong cách phân loại.

## 2. Định nghĩa metric trước khi diễn giải

Mỗi metric cần có một contract đủ rõ để hai người tính từ cùng dữ liệu sẽ nhận được cùng kết quả.

### 2.1. Các thành phần tối thiểu

- **Tên và mục đích:** metric dùng để trả lời câu hỏi nào?
- **Đơn vị quan sát:** request, logical operation, user, host, incident, message hay phút gián đoạn?
- **Numerator:** sự kiện nào được đếm?
- **Denominator:** tập nào tạo thành mẫu số?
- **Population/cohort:** service, region, tenant, operation hoặc user group nào?
- **Time window:** cửa sổ thời gian, timezone và quy tắc bucket?
- **Inclusion/exclusion:** sự kiện nào bị loại và vì sao?
- **Source:** telemetry, event store, log, ledger hay provider report?
- **Freshness/completeness:** dữ liệu mới đến đâu và bao phủ bao nhiêu?
- **Classification version:** taxonomy/hierarchy/metric definition phiên bản nào?

### 2.2. Ví dụ định nghĩa error rate

Một định nghĩa có thể là:

\[
\text{Error rate} =
\frac{\text{Logical operations kết thúc bằng lỗi thuộc nhóm đã định}}
{\text{Tổng logical operations đủ điều kiện}}
\]

Định nghĩa phải chỉ rõ timeout UNKNOWN có được tính là lỗi hay không, cancellation do client có được loại trừ không, và một operation có nhiều attempts được tính một lần hay nhiều lần.

### 2.3. Không đổi đơn vị quan sát giữa các kỳ

So sánh request error rate của tuần này với logical-operation failure rate của tuần trước là so sánh hai metric khác nhau. Ghi rõ version và thời điểm thay đổi định nghĩa.

## 3. Phân biệt zero, missing, stale và not applicable

Đây là một trong những quy tắc quan trọng nhất khi đọc dashboard.

| Trạng thái | Ý nghĩa | Ví dụ | Cách trình bày |
| --- | --- | --- | --- |
| **Zero** | Đã quan sát đầy đủ, không có sự kiện | 0 alert trong cửa sổ có telemetry đầy đủ | Hiển thị 0 |
| **Missing** | Không có giá trị quan sát được | Collector không gửi metric | Hiển thị N/A/unknown, không thay bằng 0 |
| **Stale** | Có giá trị nhưng quá cũ | Dashboard giữ mẫu cuối từ 20 phút trước | Hiển thị stale cùng thời điểm mẫu |
| **Not applicable** | Metric không áp dụng cho đối tượng | Service không có queue | Hiển thị N/A có lý do |
| **Suppressed** | Giá trị bị ẩn theo policy | Cohort quá nhỏ hoặc dữ liệu nhạy cảm | Hiển thị suppressed, giữ metadata cần thiết |
| **Partial** | Chỉ một phần dữ liệu có mặt | 3/5 regions gửi metric | Hiển thị coverage và phần thiếu |
| **Late** | Sự kiện đến sau thời điểm tổng hợp | Event timestamp 10:02 đến lúc 10:10 | Ghi late arrival và quy tắc cập nhật |

### 3.1. Không thay missing bằng zero

Nếu collector ngừng gửi, số lỗi quan sát được có thể bằng 0 trong khi số lỗi thực tế chưa biết. Gán missing thành zero khiến dashboard có xu hướng trông tốt hơn.

### 3.2. Zero chỉ có ý nghĩa khi biết coverage

“0 timeout” chỉ có giá trị nếu request population đã được đo, collector hoạt động và bộ lọc không loại bỏ timeout. Luôn kiểm tra coverage trước khi diễn giải zero.

### 3.3. N/A không phải lỗi dữ liệu

Một metric không áp dụng cho service không có queue là khác với metric queue bị mất. Dùng trạng thái riêng để người đọc không nhầm thiếu instrumentation với không có khái niệm đó.

## 4. Các cơ chế gây thiếu dữ liệu

Thiếu dữ liệu không phải lúc nào cũng ngẫu nhiên. Lý do thiếu có thể liên quan trực tiếp tới điều đang được đo.

### 4.1. MCAR — thiếu hoàn toàn ngẫu nhiên

Việc mất quan sát không liên quan tới giá trị metric hoặc nhóm quan sát, ví dụ một collector bị restart ngắn do lỗi phần cứng độc lập. Đây vẫn là dữ liệu thiếu và cần được ghi nhận.

### 4.2. MAR — thiếu có điều kiện quan sát được

Khả năng thiếu liên quan tới một biến đã biết, ví dụ một phiên bản agent cũ không gửi một trường metric. Có thể phân tích theo version nếu có đủ metadata.

### 4.3. MNAR — thiếu liên quan tới chính giá trị không quan sát

Khả năng thiếu phụ thuộc vào trạng thái cần đo, ví dụ service quá tải khiến telemetry exporter bị nghẽn đúng lúc lỗi tăng. Đây là trường hợp nguy hiểm: dữ liệu thiếu có thể tập trung vào giai đoạn xấu nhất.

### 4.4. Hệ quả

Không thể mặc định phần dữ liệu thiếu đại diện cho phần còn lại. Khi missingness có liên quan tới lỗi, tỷ lệ tính trên phần quan sát được có thể bị thiên lệch đáng kể.

## 5. Nguồn mất dữ liệu trong pipeline telemetry

Điều tra theo đường đi của dữ liệu thay vì chỉ nhìn dashboard cuối.

### 5.1. Các điểm có thể mất dữ liệu

- Instrumentation không phát event;
- Agent/exporter bị crash hoặc quá tải;
- Scrape interval bỏ lỡ spike ngắn;
- Network buffer/drop;
- Collector queue đầy;
- Sampling hoặc tail-based sampling loại trace;
- Cardinality limit loại label;
- Filter/transform làm rơi record;
- Schema mismatch khi ingest;
- Storage retention/compaction;
- Join không tìm thấy dimension;
- Dashboard query timeout hoặc filter sai;
- Event đến muộn sau khi bucket đã đóng.

### 5.2. Kiểm tra theo chuỗi

Đối chiếu số lượng ở từng boundary: producer, agent, collector, transport, storage, query và visualization. Nếu có sequence ID hoặc source counter, dùng chúng để tìm đoạn bị hụt.

### 5.3. Phân biệt ingest time và event time

Event timestamp nói khi sự kiện xảy ra; ingest timestamp nói khi hệ thống nhận được. Chênh lệch giữa hai thời điểm giúp phát hiện dữ liệu đến muộn hoặc pipeline bị tắc.

## 6. Completeness, freshness và coverage

Một metric chỉ đáng tin khi dữ liệu đủ đầy, đủ mới và bao phủ đúng population.

### 6.1. Completeness

Tỷ lệ dữ liệu nhận được so với lượng dự kiến hoặc số nguồn đáng lẽ phải gửi.

Ví dụ: 9/10 collectors đang gửi heartbeat. Có thể báo coverage collector là 90%, nhưng không được suy ra 90% request đã được quan sát nếu các collector có traffic khác nhau.

### 6.2. Freshness

Độ trễ giữa event time và thời điểm dữ liệu có thể dùng. Freshness cần được đo theo percentile hoặc ngưỡng phù hợp, không chỉ nhìn lần cập nhật gần nhất.

### 6.3. Coverage

Tỷ lệ service, region, tenant, host, endpoint hoặc operation được đo. Phải nêu rõ mẫu số coverage là gì.

### 6.4. Data quality panel

Dashboard vận hành nên có panel về:

- Expected sources và active sources;
- Last successful ingest;
- Event-time lag;
- Dropped/sampled records;
- Parse/schema errors;
- Missing dimensions;
- Query failures;
- Coverage theo region/cohort.

### 6.5. Không dùng completeness đơn lẻ làm hệ số hiệu chỉnh

Nếu biết 90% event đã đến, không có nghĩa có thể chia count cho 0,9 để ước tính count thực. Phần thiếu có thể tập trung vào cohort hoặc thời điểm có failure rate khác biệt.

## 7. Sampling và telemetry có lấy mẫu

Sampling có thể cần thiết để kiểm soát chi phí, nhưng ảnh hưởng tới khả năng diễn giải.

### 7.1. Phân biệt head-based và tail-based sampling

- Head-based sampling quyết định lấy mẫu sớm, trước khi biết toàn bộ kết quả trace.
- Tail-based sampling có thể giữ trace dựa trên điều kiện sau khi quan sát, ví dụ giữ trace lỗi hoặc latency cao.

Hai cách này tạo ra population được quan sát khác nhau.

### 7.2. Không tính error rate từ trace sample như thể đó là toàn bộ traffic

Nếu sampling ưu tiên trace lỗi, tỷ lệ lỗi trong trace sample sẽ cao hơn thực tế. Nếu sampling ngẫu nhiên, vẫn cần biết sampling rate và cách tính estimator.

### 7.3. Metrics và traces có mục đích khác nhau

Metrics thường được aggregate để theo dõi tỷ lệ/tổng; traces giúp điều tra đường đi của một request. Đừng lấy số trace được giữ lại làm denominator của request rate nếu sampling không đại diện.

### 7.4. Ghi sampling metadata

Lưu sampling policy/version, sample rate, sampling reason và population được lấy mẫu. Khi policy đổi, đánh dấu điểm gãy hoặc tính lại bằng dữ liệu gốc nếu có.

## 8. Denominator và đơn vị quan sát

Nhiều sai lệch xuất phát từ mẫu số không nhất quán.

### 8.1. Những denominator thường bị nhầm

- HTTP attempts;
- Logical operations;
- Unique users;
- Active sessions;
- Messages delivered;
- Messages acknowledged;
- Eligible transactions;
- Total eligible time;
- Number of monitored hosts;
- Number of incidents in scope.

### 8.2. Ví dụ retry làm phình mẫu số

Một logical payment operation tạo 4 HTTP attempts, trong đó 3 timeout và 1 thành công. Request-level error rate có thể là 75%, trong khi logical-operation outcome là thành công nếu attempt cuối thực sự hoàn tất và business state đã xác minh. Hai metric trả lời hai câu hỏi khác nhau.

### 8.3. Nêu rõ denominator trong dashboard

Không ghi “Error rate 2%” một mình. Ghi “20 logical operations lỗi / 1.000 logical operations đủ điều kiện trong 5 phút” và mô tả exclusions.

### 8.4. Đừng loại bỏ denominator khó quan sát

Nếu số request không đến được gateway hoặc một client cohort không gửi telemetry, denominator cũng có thể thiếu. Nêu rõ phần population chưa quan sát.

## 9. Tổng hợp tỷ lệ: dùng trọng số đúng

Tỷ lệ tổng cần được tính từ tổng numerator chia tổng denominator, nếu các nhóm có cùng định nghĩa.

### 9.1. Ví dụ hai region

| Region | Lỗi | Tổng operation | Error rate |
| --- | ---: | ---: | ---: |
| A | 10 | 100 | 10% |
| B | 9 | 900 | 1% |
| Tổng | 19 | 1.000 | 1,9% |

Trung bình cộng hai tỷ lệ là 5,5%, nhưng tỷ lệ tổng đúng theo số operation là 1,9%.

### 9.2. Công thức

\[
\text{Pooled rate} =
\frac{\sum_i \text{errors}_i}{\sum_i \text{eligible operations}_i}
\]

Chỉ gộp khi numerator, denominator, time window, eligibility và metric definition tương thích.

### 9.3. Average-of-averages

Không lấy trung bình các tỷ lệ đã aggregate nếu mỗi nhóm có denominator khác nhau. Nếu cần tổng hợp percentile, latency distribution hoặc average của các aggregate khác, cần phương pháp phù hợp với dữ liệu gốc; không áp công thức pooled rate cho mọi metric.

## 10. Thay đổi thành phần cohort và Simpson's paradox

Một metric tổng có thể thay đổi theo hướng ngược với mọi nhóm con nếu tỷ trọng population thay đổi.

### 10.1. Ví dụ

Giả sử đo tỷ lệ thành công của hai nhóm độ khó khác nhau:

| Nhóm | Hệ thống A | Hệ thống B |
| --- | ---: | ---: |
| Giao dịch dễ | 90/100 = 90% | 10/10 = 100% |
| Giao dịch khó | 20/100 = 20% | 21/100 = 21% |
| Tổng | 110/200 = 55% | 31/110 ≈ 28,2% |

Trong từng nhóm, B có tỷ lệ thành công cao hơn A. Nhưng tỷ lệ tổng của B thấp hơn vì phần lớn quan sát của B nằm ở nhóm khó, còn A có tỷ trọng nhóm dễ lớn hơn.

### 10.2. Điều cần kết luận

Không kết luận B kém hơn chỉ từ tỷ lệ tổng. Cần so sánh trong cohort tương đồng, xem thành phần population và nêu rõ đây là thay đổi composition.

### 10.3. Không phải lúc nào cũng nên điều chỉnh để làm biến mất khác biệt

Nếu mục tiêu là đo tổng trải nghiệm thực tế, tỷ lệ tổng vẫn quan trọng. Nếu mục tiêu là so sánh chất lượng giữa service/team, cần phân tầng hoặc chuẩn hóa theo population phù hợp. Báo cáo cả metric tổng lẫn phân tầng khi chúng trả lời các câu hỏi khác nhau.

## 11. Thay đổi phân cấp và taxonomy

Hierarchy là cách nhóm các đơn vị thành cấp lớn hơn: endpoint thuộc service, service thuộc domain, region thuộc geography, team thuộc ownership group, incident thuộc severity/category.

### 11.1. Các thay đổi phổ biến

- Tách một service thành nhiều service;
- Gộp nhiều endpoint vào một API group;
- Chuyển endpoint sang owner team khác;
- Đổi tên hoặc mã region;
- Chia/ghép tenant tier;
- Đổi taxonomy severity hoặc incident type;
- Đổi cách group alert;
- Thay đổi mapping giữa component và business journey.

### 11.2. Vì sao gây sai lệch?

Một nhóm có thể giảm count chỉ vì record được chuyển sang nhóm khác. Tổng toàn hệ thống có thể giữ nguyên trong khi từng nhóm thay đổi mạnh. Nếu hierarchy mới không tương thích với lịch sử, trend theo nhóm sẽ có điểm gãy.

### 11.3. Giữ raw dimension và mapping version

Lưu giá trị gốc, canonical ID, mapping version và thời điểm hiệu lực. Không ghi đè raw label cũ bằng tên mới mà không giữ lịch sử.

## 12. Version hóa taxonomy và metric definition

Mỗi lần thay đổi phân cấp hoặc công thức cần có version và effective time.

### 12.1. Metadata nên lưu

- Taxonomy version;
- Hierarchy version;
- Metric definition version;
- Effective from/to;
- Owner/approver;
- Change reason;
- Mapping/crosswalk reference;
- Có thể tính lại lịch sử hay không.

### 12.2. Metric version và taxonomy version là hai thứ khác nhau

Công thức error rate có thể không đổi nhưng nhóm endpoint thay đổi. Ngược lại, taxonomy giữ nguyên nhưng định nghĩa timeout/error được sửa. Ghi riêng cả hai version.

### 12.3. Đánh dấu điểm gãy chuỗi

Nếu không thể ánh xạ lịch sử chính xác, thêm annotation trên dashboard/report. Không nối hai chuỗi như thể định nghĩa không thay đổi.

## 13. Mapping lịch sử khi hierarchy thay đổi

Không phải thay đổi nào cũng có thể quy đổi ngược.

### 13.1. Trường hợp có thể quy đổi

Nếu raw data còn đủ dimension chi tiết và mapping mới có quan hệ xác định, có thể tính lại cả kỳ trước và kỳ sau theo cùng taxonomy.

### 13.2. Trường hợp chỉ có thể so sánh ở cấp cha

Nếu service cũ bị tách thành hai service mới nhưng lịch sử chỉ lưu số tổng của service cũ, không thể chia ngược count chính xác cho hai service con. Có thể so sánh ở cấp cha nếu mapping đầy đủ.

### 13.3. Split và merge không đối xứng

Gộp hai nhóm thường có thể tính lại tổng nếu raw counts và định nghĩa tương thích. Tách một nhóm cần dữ liệu chi tiết; không thể suy ra phân bổ từ tổng cũ.

### 13.4. Unknown/unmapped bucket

Giữ một nhóm unmapped/unknown để phát hiện record chưa có mapping. Không âm thầm bỏ chúng khỏi báo cáo.

## 14. Thay đổi severity và incident classification

Severity là taxonomy có ảnh hưởng tới thống kê incident, response time, escalation và SLA.

### 14.1. Khi định nghĩa severity thay đổi

Ví dụ tổ chức đổi từ SEV1–SEV4 sang Critical/High/Medium/Low, hoặc sửa tiêu chí ảnh hưởng khách hàng. So sánh số incident theo severity trước/sau có thể không còn tương đương.

### 14.2. Cần lưu cả giá trị gốc và canonical classification

Lưu severity tại thời điểm incident, taxonomy version, mapping sang taxonomy hiện hành và lý do override nếu có. Không viết lại lịch sử như thể incident luôn được phân loại theo chuẩn mới.

### 14.3. Phân biệt reclassification với thay đổi incident thực tế

Một incident được đổi severity sau khi có thêm evidence là thay đổi hiểu biết về incident. Một taxonomy đổi tên hoặc tiêu chí là thay đổi định nghĩa. Hai trường hợp cần audit và annotation khác nhau.

### 14.4. Báo cáo so sánh theo hai góc nhìn

Có thể trình bày:

- As-classified-at-the-time: đúng cách đội đã phân cấp khi incident xảy ra;
- Restated-to-current-taxonomy: dữ liệu lịch sử được ánh xạ theo chuẩn hiện hành, kèm giới hạn.

Không trộn hai góc nhìn trong cùng một chuỗi mà không ghi nhãn.

## 15. Thay đổi ownership và service boundaries

Chuyển service giữa team, đổi domain hoặc tái cấu trúc platform có thể làm thay đổi metric theo owner.

### 15.1. Tách service identity khỏi team ownership

Service ID nên ổn định qua thay đổi team nếu service vẫn là cùng một đơn vị vận hành. Team owner là dimension có thời điểm hiệu lực.

### 15.2. Tránh quy kết xu hướng cho team mới

Nếu team nhận service vào giữa kỳ, số incident lịch sử của service không phải toàn bộ là incident do team mới sở hữu. Dùng effective dates và phân biệt service-level với team-period metrics.

### 15.3. Service split/merge

Khi boundaries thay đổi, cập nhật dependency graph, SLI ownership và mapping. Nêu rõ phần nào của trend có thể so sánh ở cấp cũ/cấp mới.

## 16. Mẫu quá nhỏ và tỷ lệ dao động

Khi denominator nhỏ, một vài sự kiện có thể làm tỷ lệ thay đổi mạnh.

### 16.1. Ví dụ

- 1 lỗi trên 10 operation = 10%;
- 2 lỗi trên 10 operation = 20%;
- 1 lỗi trên 100 operation = 1%;
- 2 lỗi trên 100 operation = 2%.

Thêm một lỗi làm tỷ lệ ở mẫu 10 tăng 10 điểm phần trăm, nhưng ở mẫu 100 chỉ tăng 1 điểm phần trăm.

### 16.2. Báo cáo count cùng rate

Không chỉ ghi “error rate tăng 100%”. Nêu số lỗi, denominator, baseline và cửa sổ quan sát. Tăng từ 1 lên 2 lỗi là tăng tương đối 100%, nhưng chỉ thêm một lỗi.

### 16.3. Phân biệt percentage point và percent change

Từ 1% lên 2% là tăng 1 percentage point và tăng tương đối 100%. Từ 40% lên 41% là tăng 1 percentage point nhưng tăng tương đối 2,5%. Ghi đúng cách để tránh phóng đại.

## 17. Độ bất định và confidence interval

Một tỷ lệ quan sát được từ sample là ước lượng cho population, không phải giá trị chắc chắn.

### 17.1. Confidence interval

Với tỷ lệ nhị thức, có thể dùng Wilson interval hoặc exact binomial interval, đặc biệt khi sample nhỏ hoặc số lỗi gần 0. Tránh dùng xấp xỉ normal đơn giản khi count nhỏ.

### 17.2. Ví dụ diễn giải

Nếu 0 lỗi trong 5 request, điều đó không chứng minh xác suất lỗi bằng 0. Mẫu quá nhỏ nên khoảng bất định còn rộng. Cần thêm dữ liệu hoặc bằng chứng khác trước khi kết luận service không còn lỗi.

### 17.3. Đừng chỉ báo một điểm ước lượng

Khi so sánh cohort nhỏ, báo count, denominator, rate và interval hoặc đánh dấu “insufficient sample”. Nếu không tính được interval đáng tin cậy, nói rõ giới hạn.

### 17.4. Confidence interval không sửa được bias

Interval mô tả bất định lấy mẫu theo giả định của phương pháp. Nó không tự khắc phục missing data có hệ thống, taxonomy sai, denominator không phù hợp hoặc sampling bias.

## 18. Ngưỡng mẫu tối thiểu và cách dùng

Tổ chức có thể đặt minimum sample threshold để tránh alert hoặc ranking dựa trên dữ liệu quá ít.

### 18.1. Ngưỡng cần gắn với mục tiêu

Ngưỡng cho dashboard trend, SLO burn alert, experiment hoặc public ranking có thể khác nhau. Xác định theo risk, baseline, desired sensitivity và false-positive cost.

### 18.2. Không dùng ngưỡng để che lỗi nghiêm trọng

Một lỗi data corruption hoặc security event có thể cần escalation ngay cả khi chỉ có một trường hợp. Minimum sample phù hợp cho suy luận tỷ lệ, không phải điều kiện bỏ qua sự kiện nghiêm trọng.

### 18.3. Khi sample chưa đủ

- Hiển thị count và denominator;
- Đánh dấu insufficient sample;
- Mở rộng time window nếu không làm trộn population khác nhau;
- Gộp cohort chỉ khi định nghĩa tương thích;
- Dùng leading indicators hoặc evidence bổ sung;
- Không xếp hạng hoặc kết luận mạnh.

## 19. Rare events và zero-event windows

Sự kiện hiếm như data loss, duplicate charge, security breach hoặc split brain cần cách diễn giải khác với latency trung bình.

### 19.1. Không thấy sự kiện không có nghĩa là không có rủi ro

Nếu exposure nhỏ, zero observed events có thể chỉ phản ánh ít cơ hội xảy ra.

### 19.2. Dùng exposure denominator

Đối với rare event, ghi số logical operations, host-hours, deployment count hoặc opportunity count phù hợp. Một tuần không có lỗi trên 100 operations khác với một tuần không có lỗi trên 10 triệu operations.

### 19.3. Dùng leading indicators

Theo dõi near misses, retries, saturation, stale telemetry, failed invariants và guardrail activations để phát hiện nguy cơ trước khi rare event xảy ra.

### 19.4. Không gộp rare events khác cơ chế

Gộp timeout, data corruption và authorization failure thành một “incident rate” có thể che giấu rủi ro cụ thể. Phân loại theo failure mode có ý nghĩa.

## 20. Time window và temporal aggregation

Metric có thể thay đổi chỉ vì cách chọn cửa sổ.

### 20.1. Fixed window và rolling window

Fixed window chia thời gian thành bucket rời nhau; rolling window trượt liên tục. Chúng có thể cho tín hiệu khác nhau ở ranh giới bucket.

### 20.2. Event time và processing time

Late-arriving events có thể làm bucket cũ thay đổi sau khi dashboard đã hiển thị. Quy định watermark, lateness allowance và liệu historical bucket có được cập nhật.

### 20.3. Timezone và daylight saving

Dùng UTC cho aggregation kỹ thuật nếu phù hợp; khi báo cáo theo giờ địa phương, ghi timezone và xử lý daylight saving rõ ràng. Không so sánh ngày có độ dài khác nhau mà không chuẩn hóa.

### 20.4. Không chọn cửa sổ chỉ vì nó làm metric đẹp

Window cần phù hợp với traffic pattern, SLO và thời gian phản ứng. Ghi rõ thay đổi window là thay đổi phương pháp đo.

## 21. Phân biệt thay đổi thực với thay đổi đo lường

Khi metric đổi đột ngột, điều tra song song hai giả thuyết: hệ thống thay đổi và hệ thống đo thay đổi.

### 21.1. Dấu hiệu thay đổi thực

- Customer reports/synthetic tests cùng hướng;
- Business outcomes thay đổi;
- Independent telemetry xác nhận;
- Deployment/config/dependency change phù hợp timeline;
- Các cohort được đo đầy đủ cùng cho thấy xu hướng.

### 21.2. Dấu hiệu thay đổi đo lường

- Collector/agent version thay đổi;
- Event count hoặc ingest lag đổi bất thường;
- Label cardinality hoặc taxonomy đổi;
- Dashboard query/filter đổi;
- Sampling policy đổi;
- Một nguồn mất trong đúng thời điểm metric cải thiện;
- Tổng không khớp với tổng nhóm con.

### 21.3. Dùng nguồn độc lập

Đối chiếu application metrics với business ledger, synthetic monitoring, customer reports, provider references hoặc một pipeline độc lập. Hai nguồn dùng chung collector không thực sự độc lập.

## 22. Phân tích tổng và nhóm con

Khi tổng không khớp, kiểm tra:

- Có nhóm unknown/unmapped không?
- Có record được tính ở nhiều nhóm không?
- Có filter/exclusion khác nhau giữa tổng và nhóm con không?
- Parent/child mapping có đầy đủ không?
- Các bucket có cùng time window không?
- Late events có cập nhật một bên nhưng chưa cập nhật bên kia?
- Có dimension null bị loại khi group-by không?

### 22.1. Reconciliation equation

Nếu hierarchy được thiết kế mutually exclusive và exhaustive:

\[
\text{Parent total} =
\sum \text{Child totals} + \text{Unknown/unmapped}
\]

Nếu child groups chồng lấn, không được cộng chúng như partition độc lập.

### 22.2. Kiểm tra conservation

Với một event population, tổng số event trước và sau mapping cần được đối chiếu. Nếu mapping làm tăng/giảm count, giải thích đó là deduplication, exclusion hay data loss.

## 23. Cách trình bày dashboard đáng tin cậy

Một dashboard tốt giúp người đọc nhìn thấy cả metric và giới hạn của metric.

### 23.1. Mỗi chart nên có

- Metric definition/version;
- Numerator/denominator;
- Time window/timezone;
- Scope/cohort;
- Data freshness;
- Coverage/completeness;
- Taxonomy/hierarchy version;
- Minimum sample marker;
- Annotation cho deploy, incident và schema change.

### 23.2. Dùng trạng thái dữ liệu rõ ràng

Hiển thị healthy, partial, stale, missing, suppressed hoặc insufficient sample bằng nhãn có nghĩa. Không chỉ dựa vào màu sắc.

### 23.3. Hiển thị count và rate

Với tỷ lệ, cho phép xem numerator/denominator. Với percentile, hiển thị sample count và population. Với rare event, hiển thị exposure.

### 23.4. Không nhồi quá nhiều cohort

Cardinality cao có thể làm dashboard khó đọc và tạo rủi ro lộ thông tin. Chọn dimension phục vụ quyết định; giữ đường dẫn drill-down có kiểm soát.

## 24. Template ghi nhận sai lệch metric

~~~text
METRIC INTERPRETATION NOTE
Metric:
Metric definition version:
Taxonomy / hierarchy version:
Time window and timezone:
Scope / cohort:

OBSERVED VALUE:
Numerator:
Denominator:
Rate / percentile / count:
Sample size:

DATA QUALITY:
Completeness:
Coverage:
Freshness / event-time lag:
Sampling policy:
Missing / stale / suppressed groups:

CLASSIFICATION CHANGES:
Previous mapping:
Current mapping:
Effective time:
Historical comparability:

POSSIBLE BIAS:
Missingness mechanism:
Cohort composition change:
Small-sample uncertainty:
Aggregation caveat:

INTERPRETATION:
What is confirmed:
What remains unknown:
What cannot be concluded:

NEXT ACTION:
Owner:
Evidence needed:
Next review:
~~~

## 25. Ví dụ A — Tỷ lệ lỗi giảm khi collector mất dữ liệu

### 25.1. Quan sát

Error rate trên dashboard giảm từ 2,4% xuống 0,6%. Đồng thời, collector ở region có traffic cao nhất không gửi heartbeat trong 12 phút.

### 25.2. Diễn giải đúng

Không thể kết luận lỗi giảm. Metric hiện tại chỉ phản ánh phần traffic còn được quan sát. Cần khôi phục telemetry, xác định event bị mất, đối chiếu business outcome và đánh dấu khoảng thời gian thiếu dữ liệu.

### 25.3. Hành động

- Hiển thị coverage giảm và trạng thái partial;
- Đối chiếu gateway request count với collector count;
- Kiểm tra queue/drop counters;
- Không dùng bucket thiếu dữ liệu để xác nhận SLO recovery;
- Tính lại nếu dữ liệu gốc có thể replay an toàn.

## 26. Ví dụ B — Severity taxonomy đổi giữa hai quý

### 26.1. Quan sát

Báo cáo quý trước có 8 incident SEV1. Quý này có 2 incident Critical. Trong kỳ, tổ chức đã đổi taxonomy và sửa tiêu chí severity.

### 26.2. Diễn giải đúng

Không so sánh 8 với 2 như cùng một lớp. Kiểm tra taxonomy version, effective date, raw incident classifications và mapping. Nếu đủ evidence, tạo restated view theo taxonomy mới; nếu không, đánh dấu break in series.

### 26.3. Hành động

- Giữ classification tại thời điểm incident;
- Ghi mapping version;
- Công bố bảng crosswalk;
- Báo cáo cả as-classified và restated view nếu hữu ích;
- Không sửa âm thầm lịch sử.

## 27. Ví dụ C — Tỷ lệ lỗi tăng mạnh ở tenant ít traffic

### 27.1. Quan sát

Tenant A có 1 lỗi trên 5 operation (20%). Tenant B có 40 lỗi trên 10.000 operation (0,4%).

### 27.2. Diễn giải đúng

Tenant A có tỷ lệ quan sát cao nhưng mẫu rất nhỏ; một lỗi thêm sẽ làm rate thay đổi mạnh. Tenant B có số lỗi tuyệt đối lớn hơn. Cần xem cả count, rate, customer impact, exposure và khoảng bất định.

### 27.3. Hành động

- Không xếp hạng tenant chỉ theo rate;
- Kiểm tra xem lỗi A có phải critical single-customer impact không;
- Xem time window dài hơn nếu population ổn định;
- Giữ alert cho critical event bất kể sample size;
- Ghi insufficient sample khi phù hợp.

## 28. Ví dụ D — Tổng metric đi ngược các nhóm con

### 28.1. Quan sát

Tỷ lệ thành công tổng giảm dù từng cohort đều cải thiện. Traffic chuyển nhiều hơn sang cohort có độ khó cao.

### 28.2. Diễn giải đúng

Kiểm tra cohort composition và tính tỷ lệ theo từng cohort. Đây có thể là Simpson's paradox; tỷ lệ tổng vẫn phản ánh population thực tế nhưng không đủ để so sánh chất lượng có điều kiện.

### 28.3. Hành động

- Báo cáo tổng và phân tầng;
- So sánh cùng cohort/time window;
- Nếu chuẩn hóa, công bố trọng số chuẩn hóa;
- Không thay metric tổng bằng metric đã chuẩn hóa mà không giải thích mục tiêu.

## 29. Ví dụ E — Service split làm trend theo team sai lệch

### 29.1. Quan sát

Một service được tách thành API và worker. Dashboard mới cho thấy incident của team API giảm mạnh nhưng incident worker tăng.

### 29.2. Diễn giải đúng

Có thể chỉ là thay đổi ownership/hierarchy. Nếu lịch sử chỉ có service-level data, không thể chia chính xác incident cũ cho API và worker.

### 29.3. Hành động

- Giữ service ID cũ và mapping effective date;
- So sánh ở cấp service cha trong kỳ chuyển đổi;
- Bắt đầu child-level trend từ khi có instrumentation phù hợp;
- Ghi rõ break in series.

## 30. Quy trình điều tra khi metric thay đổi bất thường

1. Xác nhận metric definition, version, numerator, denominator và window.
2. Kiểm tra data freshness, completeness, coverage và sampling.
3. So sánh producer/collector/storage/query counts.
4. Kiểm tra null, missing, stale, late và unmapped dimensions.
5. Kiểm tra taxonomy, hierarchy, ownership và filter changes.
6. So sánh cohort composition và denominator.
7. Đánh giá sample size và uncertainty.
8. Tính lại aggregation từ numerator/denominator gốc nếu có thể.
9. Đối chiếu nguồn độc lập và business outcomes.
10. Ghi kết luận, giới hạn, owner và next review.

~~~mermaid
flowchart TD
    A["Metric changes unexpectedly"] --> B{"Data complete and fresh?"}
    B -->|"No"| C["Mark missing or partial; investigate telemetry"]
    B -->|"Yes"| D{"Definition and hierarchy stable?"}
    D -->|"No"| E["Version mapping; restate or mark break in series"]
    D -->|"Yes"| F{"Sample adequate and cohorts comparable?"}
    F -->|"No"| G["Report counts and uncertainty; avoid ranking"]
    F -->|"Yes"| H["Compare rates, trends and independent outcomes"]
    C --> I["State limits and next evidence"]
    E --> I
    G --> I
    H --> J["Operational conclusion with owner"]
    I --> J
~~~

## 31. Nguyên tắc cảnh báo và SLO

Data quality là một phần của khả năng đo SLO.

### 31.1. Không đánh giá SLO khi dữ liệu thiếu mà không ghi chú

Nếu denominator hoặc numerator không đầy đủ, SLI có thể không đại diện. Đánh dấu data quality issue và xử lý theo policy của SLO owner.

### 31.2. Dùng alert riêng cho telemetry health

Theo dõi exporter heartbeat, ingest lag, dropped samples, missing partitions và query errors. Một alert báo dữ liệu không đáng tin cần được phân biệt với alert báo service lỗi.

### 31.3. Alert rate cần sample guard

Với tỷ lệ dựa trên traffic thấp, có thể yêu cầu minimum event count hoặc duration để tránh noise. Nhưng không áp guard cho các event critical có impact lớn.

### 31.4. Không để telemetry failure làm burn rate về zero

Nếu dữ liệu ngừng đến, hệ thống đánh giá SLO phải biểu diễn unknown/unavailable hoặc áp dụng policy dự phòng đã thống nhất, không mặc định coi không có lỗi.

## 32. Governance và ownership

| Thành phần | Owner thường gặp |
| --- | --- |
| Metric definition và SLI | Service/SLO owner |
| Instrumentation và exporter | Service/platform team |
| Telemetry pipeline | Observability/platform team |
| Taxonomy/hierarchy | Architecture/service catalog owner |
| Severity policy | Incident management owner |
| Dashboard/query | Metric consumer và observability owner |
| Data quality alert | Telemetry pipeline owner |
| Historical restatement | Metric owner cùng data owner |

### 32.1. Thay đổi cần review

Metric formula, label, sampling, hierarchy, retention, query filter và ownership mapping đều có thể làm đứt chuỗi so sánh. Thay đổi cần version, effective time, owner và annotation.

### 32.2. Không để dashboard tự định nghĩa metric

Định nghĩa chuẩn nên được quản lý tập trung hoặc version hóa trong code/config có review. Nhiều dashboard tự viết cùng metric dễ tạo ra các phiên bản không thống nhất.

## 33. Tabletop: metric có vẻ cải thiện nhưng dữ liệu không đáng tin

### 33.1. Kịch bản 40 phút

| Mốc | Inject | Kỳ vọng |
| --- | --- | --- |
| 00:00 | Error rate giảm 70% | Kiểm tra numerator/denominator |
| 00:05 | Collector region có traffic cao mất heartbeat | Đánh dấu partial/missing |
| 00:10 | Một nhóm endpoint được đổi tên | Kiểm tra hierarchy version |
| 00:15 | Cohort chỉ có 8 request | Báo count và small-sample caveat |
| 00:20 | Tỷ lệ tổng đi ngược từng cohort | Kiểm tra composition/Simpson's paradox |
| 00:25 | Severity taxonomy vừa đổi | Đánh dấu break in series/crosswalk |
| 00:30 | Late events đến sau khi bucket đóng | Kiểm tra watermark và restatement |
| 00:35 | Quản lý yêu cầu xếp hạng team | Nêu giới hạn comparability và risk adjustment |

### 33.2. Tiêu chí PASS

- Phân biệt zero với missing/stale;
- Đánh giá completeness, freshness và coverage;
- Nêu numerator/denominator và unit;
- Nhận diện taxonomy/hierarchy change;
- Không so sánh series không tương thích;
- Báo count và uncertainty cho sample nhỏ;
- Dùng pooled rate có trọng số đúng;
- Ghi rõ điều gì chưa thể kết luận.

## 34. Checklist nghiệm thu diễn giải metric

- [ ] Metric có definition/version và mục đích rõ.
- [ ] Unit of observation, numerator, denominator và time window được nêu.
- [ ] Zero, missing, stale, partial, suppressed và not applicable được phân biệt.
- [ ] Completeness, freshness và coverage được theo dõi.
- [ ] Sampling policy và sample population được ghi nhận.
- [ ] Event time và ingest time được phân biệt.
- [ ] Không thay missing bằng zero.
- [ ] Denominator nhất quán giữa các kỳ và cohort.
- [ ] Rate tổng được tính từ tổng numerator/tổng denominator khi phù hợp.
- [ ] Không dùng average-of-averages cho tỷ lệ có trọng số khác nhau.
- [ ] Cohort composition được kiểm tra khi tổng và nhóm con đi ngược nhau.
- [ ] Taxonomy/hierarchy/ownership mapping có version và effective time.
- [ ] Split/merge lịch sử chỉ được restate khi raw data cho phép.
- [ ] Unknown/unmapped bucket không bị âm thầm loại bỏ.
- [ ] Severity reclassification được phân biệt với taxonomy change.
- [ ] Sample size và uncertainty được trình bày cùng rate.
- [ ] Percentage point được phân biệt với relative percent change.
- [ ] Minimum sample threshold không che giấu critical events.
- [ ] Rare-event metrics có exposure denominator phù hợp.
- [ ] Timezone, window, watermark và late-arrival policy rõ.
- [ ] Dashboard có data quality panel và annotations.
- [ ] SLO/alert không coi telemetry missing là healthy hoặc zero burn.
- [ ] Có owner và quy trình review metric/taxonomy changes.
- [ ] Kết luận nêu rõ facts, unknowns và điều không thể suy ra.

**Ghi nhớ:** Trước khi diễn giải một metric, hãy kiểm tra dữ liệu có đầy đủ, mới và đại diện không; numerator/denominator có cùng định nghĩa không; hierarchy có thay đổi không; và sample có đủ lớn không. Missing không phải zero. Tỷ lệ tổng cần trọng số theo denominator. Thay đổi taxonomy có thể tạo điểm gãy chuỗi. Sample nhỏ cần đi kèm count và độ bất định. Khi dữ liệu không đủ để kết luận, hãy ghi rõ giới hạn và điều tra nguồn đo trước khi thay đổi quyết định vận hành.
