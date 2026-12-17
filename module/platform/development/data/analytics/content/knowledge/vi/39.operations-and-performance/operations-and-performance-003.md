# Nhận diện nút thắt theo công đoạn và nhóm đối tượng

Một nền tảng cho thuê thiết bị ghi nhận **500 yêu cầu đặt thuê** trong một đợt tiếp nhận. Đến ngày chốt theo dõi, **366 yêu cầu đã hoàn tất quy trình**, **95 yêu cầu kết thúc không thành công** và **39 yêu cầu còn chờ**. Nhìn vào tổng tỷ lệ hoàn tất **73,2%**, người quản lý có thể cho rằng mọi bước vận hành đều cần cải thiện như nhau. Nhưng khi tách theo công đoạn và nhóm khách hàng, vấn đề hiện ra khác: khâu **xác minh danh tính** có số trường hợp không hoàn tất lớn; khâu **đối tác phê duyệt** có thời gian chờ kéo dài, đặc biệt với khách mới ở khu vực ngoại thành.

Làm sao xác định **đâu là nút thắt ưu tiên**, thay vì tối ưu sai công đoạn, nhầm yêu cầu còn chờ thành thất bại hoặc quy trách nhiệm cho một nhóm khách hàng chỉ vì số liệu tổng hợp? Bài học này xây dựng phương pháp đo **dòng chảy yêu cầu qua quy trình**, so sánh **đầu vào–đầu ra–trạng thái**, thời gian **chờ và xử lý**, backlog, độ trễ phần đuôi, sau đó **phân rã theo nhóm đối tượng** để tìm nơi cần điều tra và thử can thiệp.

Bài **“Nhận diện nút thắt theo công đoạn và nhóm đối tượng”** thuộc chương **Vận hành và hiệu suất**, học phần **DATA_ANALYTICS**. Học phần hướng tới chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Trọng tâm bài này là **process funnel × operational latency × phân khúc**, không chỉ vẽ một funnel tổng hợp.

**Toàn bộ tên quy trình, vùng, yêu cầu, thời điểm, tỷ lệ, năng lực và mã dữ liệu trong bài là tình huống mô phỏng phục vụ học tập; không phải quy trình, hiệu suất hoặc chính sách đang vận hành thực tế của Rental App.** Mô hình cố ý đơn giản hóa thành **năm bước bắt buộc, không quay vòng, không bỏ bước**. Hệ thống thật có thể có xác minh tùy trường hợp, ngoại lệ, nhiều lần bổ sung hồ sơ, nhiều nhà cung cấp hoặc nhiều nhánh song song; khi ấy cần mở rộng mô hình sự kiện và denominator thay vì ép mọi yêu cầu vào một đường thẳng.

**Thông điệp chính:** một “nút thắt” phải được định nghĩa theo **mục tiêu**. Bước có **nhiều trường hợp thất bại nhất**, bước có **p90 chờ lâu nhất**, bước có **backlog đang tồn đọng cao nhất**, và bước **hạn chế throughput cuối cùng** có thể là các bước **khác nhau**. Phân đoạn theo khách và khu vực giúp phát hiện điểm yếu bị che bởi tỷ lệ tổng, nhưng sự khác biệt quan sát được **không tự là bằng chứng về nguyên nhân hay sự bất công**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô hình hóa một quy trình nhiều công đoạn bằng **đơn vị yêu cầu duy nhất** và **một bản ghi cho mỗi lần đi qua một công đoạn**.
2. Phân biệt trạng thái **entered, completed, failed, pending** và hiểu vì sao pending không đồng nghĩa failed.
3. Tính tỷ lệ hoàn tất có điều kiện, tỷ lệ thất bại, tỷ lệ tồn đọng và tỷ lệ hoàn tất cuối quy trình.
4. Đối soát phương trình **entered = completed + failed + pending** cho từng công đoạn/nhóm.
5. Kiểm tính liên tục của dòng chảy **completed ở bước trước = entered ở bước kế tiếp** khi mô hình yêu cầu tuyến tính.
6. Đo riêng **queue waiting time**, **active service time** và **stage elapsed time**.
7. Tính median và p90 của các quan sát đã xử lý, nêu giới hạn do **right censoring**.
8. Phân biệt backlog tại thời điểm chốt với throughput, arrival rate và work-in-progress.
9. Nhận diện công đoạn có nhiều thất bại, công đoạn chờ lâu và nhóm đối tượng chịu ảnh hưởng tập trung.
10. Phân tích các nhóm **khách mới/quay lại × nội thành/ngoại thành** mà không gộp mất tương tác.
11. Tránh **Simpson's paradox** và thay đổi cơ cấu nhóm làm sai cách đọc tỷ lệ tổng.
12. Phân biệt tỷ lệ toàn hành trình với tỷ lệ **có điều kiện trên các yêu cầu đã tới bước**.
13. Thiết kế cohort, mốc chốt dữ liệu và nguyên tắc trưởng thành để so sánh công bằng.
14. Chọn sample size, confidence intervals và ngưỡng cảnh báo phù hợp thay vì suy chắc chắn từ số nhỏ.
15. Tạo bộ dữ liệu sự kiện mô phỏng tự chứa trong Python/pandas và kiểm các bất biến.
16. Viết SQL tính stage funnel, backlog và độ trễ, xử lý đúng grain và trạng thái chờ.
17. Đề xuất hướng kiểm tra năng lực, quy tắc phân công việc, hồ sơ lỗi và sự khác biệt vùng.
18. Biết khi nào cần thử nghiệm hoặc đánh giá nhân quả trước khi khẳng định cải tiến làm tăng hoàn tất.
19. Viết memo/đặc tả dashboard cho người điều hành, chỉ rõ bằng chứng, giả thuyết, ưu tiên và rủi ro.

## 2. Định nghĩa “nút thắt” trước khi truy dữ liệu

Trong vận hành, “bottleneck” có ít nhất bốn nghĩa thường bị gộp:

| Góc nhìn | Câu hỏi cần trả lời | Thước đo gợi ý |
|---|---|---|
| **Năng lực/throughput** | Công đoạn nào giới hạn tốc độ xử lý hoàn tất của toàn hệ thống? | Arrival rate, service capacity, throughput, utilization nếu đo được |
| **Độ trễ/queue** | Người dùng chờ lâu nhất ở đâu? | Median/p90 wait, queue age, SLA breach, WIP |
| **Tỷ lệ không hoàn tất** | Yêu cầu thất bại/tồn đọng nhiều ở đâu? | Failed/entered, pending/entered, completed/entered |
| **Nhóm chịu ảnh hưởng** | Vấn đề tập trung ở nhóm khách hoặc khu vực nào? | Stage metrics × customer_type × region, cùng cohort |

Một công đoạn có thời gian chờ p90 cao nhưng ít thất bại là **nút thắt thời gian**; một bước có nhiều từ chối là **điểm rò rỉ funnel**; cả hai có thể cùng ảnh hưởng end-to-end completion nhưng cần **hành động khác nhau**.

**Không suy throughput bottleneck chỉ từ số yêu cầu đi qua ít nhất**: công đoạn cuối tất nhiên có ít lượt hơn vì các bước trước đã loại một số yêu cầu. Cần đo **năng lực, dòng vào, dòng ra và tồn đọng** trong cửa sổ thời gian hợp lý.

### 2.1. Câu hỏi kinh doanh có thể kiểm chứng

Một mục tiêu có cấu trúc:

> “Trong cohort yêu cầu tiếp nhận đầu tháng 11/2026, công đoạn nào làm chậm phê duyệt/hoàn tất, và khách mới ngoại thành khác các nhóm còn lại thế nào? Với định nghĩa trạng thái đồng nhất, hãy phân biệt số **đã thất bại**, số **đang chờ** và số **đã xong**, rồi đề xuất thí nghiệm cải tiến có guardrail.”

Không dùng câu hỏi chung chung “đơn vị nào làm việc chậm” khi chưa biết bước, SLA, số trường hợp và điều kiện đầu vào.

## 3. Đơn vị phân tích: yêu cầu, công đoạn và episode

### 3.1. Ba grain cần tách

| Bảng | Khóa | Nội dung |
|---|---|---|
| **requests** | `request_id` | Một yêu cầu đặt thuê, thời điểm vào cohort, loại khách, khu vực |
| **stage_episodes** | `(request_id, stage_id, attempt_no)` | Một lần bước xử lý được mở, bắt đầu xử lý, kết thúc hoặc còn chờ |
| **stage_daily_metrics** | `(date, stage_id, group)` | Thống kê dòng vào/ra/backlog theo ngày; phải tính từ event grain |

Trong dữ liệu mô phỏng, **mỗi request tối đa một episode/stage** vì không có retry/rework, nên khóa tạm là `(request_id, stage_id)`. Nhưng ở quy trình thật, cùng request có thể quay lại bổ sung hồ sơ, nên cần `attempt_no`, `episode_id` và quy tắc tính **first-pass success** khác **eventual success**.

### 3.2. Không lấy event row làm “số khách hàng”

Một request có thể đi qua năm bước, tạo **năm episode rows**. Đếm `COUNT(*)` trên stage events là **số lần đi qua công đoạn**, không phải số booking/khách duy nhất.

Trong case có **500 yêu cầu** nhưng **2.243 stage episodes**. Cộng tất cả 2.243 rồi gọi là “2.243 yêu cầu” là sai đơn vị.

### 3.3. Nhóm đối tượng phải được gắn tại thời điểm thích hợp

Hai dimension chính:

- `customer_type` = `new` hoặc `returning`: trạng thái được **đóng băng tại lúc request được tiếp nhận**, không thay đổi theo kết quả sau.
- `region` = `urban` hoặc `remote`: khu vực phục vụ theo contract giả định, không dùng vị trí chính xác của khách.

Nếu customer_type được xác định **sau** khi bước xác minh thành công, nhóm “returning” có thể bị chọn lọc bởi kết quả, khiến so sánh sai. Nếu một người có nhiều requests, các quan sát cũng có thể **tương quan theo user**, không coi từng request độc lập khi ước lượng sai số.

## 4. Định nghĩa công đoạn và trạng thái

Quy trình tuyến tính mô phỏng gồm:

~~~mermaid
flowchart LR
    A["S1\nTiếp nhận"] --> B["S2\nXác minh"]
    B --> C["S3\nGhép thiết bị"]
    C --> D["S4\nĐối tác duyệt"]
    D --> E["S5\nThanh toán & bàn giao"]
    E --> F["Hoàn tất"]
    B -. "Thất bại/chờ" .-> G["Chưa sang bước sau"]
    C -. "Thất bại/chờ" .-> G
    D -. "Thất bại/chờ" .-> G
~~~

| Stage ID | Công đoạn | Khi vào bước | Khi tính completed |
|---|---|---|---|
| **S1** | Tiếp nhận và kiểm yêu cầu | Request hợp lệ được tạo | Đã kiểm thông tin ban đầu, chuyển S2 |
| **S2** | Xác minh hồ sơ/danh tính | S1 completed | Được xác minh đủ điều kiện, chuyển S3 |
| **S3** | Ghép thiết bị/nguồn cung | S2 completed | Tìm được phương án cung cấp, chuyển S4 |
| **S4** | Đối tác phê duyệt | S3 completed | Đối tác xác nhận, chuyển S5 |
| **S5** | Thanh toán và xác nhận bàn giao | S4 completed | Hoàn tất nghĩa vụ của quy trình học tập |

Trong mô phỏng, mọi khách **đều đi qua S2**, kể cả returning, để mẫu số không mơ hồ. Đây **không phải** khuyến nghị xác minh lại khách quay lại trong sản phẩm thật.

### 4.1. Trạng thái tại thời điểm chốt

- `completed`: bước có `completed_at` và chuyển sang bước kế.
- `failed`: bước có `closed_at`, yêu cầu dừng do không đáp ứng/không thể thực hiện; **không sang bước kế**.
- `pending`: bước đã `entered_at` nhưng chưa có kết thúc tại snapshot; **không tự gọi thất bại**.
- `not_entered`: request chưa tới bước; **không nằm trong mẫu số stage entry**.

Mỗi episode tại snapshot thuộc **đúng một** trong ba trạng thái completed/failed/pending. Nếu chuyển stage phải có business event hoàn tất tương ứng; không dùng “đã mở màn hình” làm completed nếu policy yêu cầu xác nhận server.

### 4.2. Phương trình bảo toàn trạng thái

Với một stage \(s\) và nhóm \(g\) ở một snapshot:

\[
\boxed{E_{s,g}=C_{s,g}+F_{s,g}+P_{s,g}},
\]

trong đó \(E\) là số request **đã vào bước**, \(C\) hoàn tất, \(F\) kết thúc thất bại, \(P\) còn chờ.

Trong mô hình tuyến tính không retry, không skip:

\[
\boxed{E_{s+1,g}=C_{s,g}}.
\]

Nếu có rework/skip/parallel stages, đồng nhất thức tuyến tính này **không còn bắt buộc đúng**; cần flow graph hoặc cohort transitions phù hợp, không coi chênh là lỗi máy móc.

## 5. Cửa sổ cohort và mốc chốt dữ liệu

### 5.1. Cohort mô phỏng

- Request được tạo từ **03/11/2026 09:00 đến 05/11/2026** theo giờ Việt Nam, cách nhau 7 phút trong dữ liệu sinh.
- Tất cả thuộc **cohort tiếp nhận đầu tháng 11**, không phải “tất cả yêu cầu từng tồn tại trong tháng 11”.
- Snapshot theo dõi: **30/11/2026 23:59:59 +07:00**.
- Người đang pending chưa chuyển trạng thái tại snapshot; được coi là **backlog đang chờ** trong phiên bản học tập.
- Các yêu cầu resolved (completed/failed) đều có event timestamp trước snapshot, với service time dương.
- Bài không giả định đủ 100% event ingestion của một hệ thống thật; mốc và completeness ở đây là **giả định kiểm thử**.

### 5.2. Vì sao phải phân biệt cohort và period throughput?

**Cohort view** hỏi: “500 yêu cầu **vào hệ thống trong các ngày đầu tháng 11**, đến snapshot đã đi tới đâu?”

**Period operations view** hỏi: “Trong cả tháng 11, đội xử lý **bao nhiêu** yêu cầu, kể cả những yêu cầu bắt đầu từ tháng 10?”

Hai cách có **mẫu số khác nhau**. Không lấy 500 cohort entries làm mẫu số cho *tháng 11 throughput* nếu chưa gom tất cả nguồn việc đến từ những kỳ trước. Bài tập trung vào cohort view và báo **snapshot backlog**, không suy daily steady-state arrivals từ mô phỏng.

### 5.3. Chờ lâu ≠ đã thất bại

Nếu một request mới đi vào S4 nhưng chưa được đối tác duyệt tại snapshot, nó thuộc pending, không cộng vào failed. Có thể đo:

\[
\mathrm{PendingAgeHours}
=\mathrm{as\_of}-\mathrm{entered\_at}
\]

cho những episode đang pending. Nhưng không dùng tuổi hiện tại của pending như **thời gian hoàn tất cuối cùng**, vì chưa biết khi nào xong.

## 6. Dữ liệu nhóm giả định: 500 yêu cầu

Bốn phân khúc được hình thành từ hai dimension đóng băng ở lúc yêu cầu xuất hiện:

| Nhóm | `customer_type` | `region` | Requests đầu vào |
|---|---|---|---:|
| **G1** | new | urban | **120** |
| **G2** | new | remote | **80** |
| **G3** | returning | urban | **180** |
| **G4** | returning | remote | **120** |
| **Tổng** | — | — | **500** |

`new/returning` trong ví dụ là trạng thái người sử dụng, `urban/remote` là nhãn vùng **mô phỏng**, không mô tả nhóm người ngoài đời hay chất lượng của họ. Không lấy giá trị mô phỏng này làm cơ sở từ chối khách theo khu vực.

### 6.1. Bảng đầu vào–kết quả theo stage: G1 và G2

Mỗi ô có thứ tự **entered / completed / failed / pending**.

| Stage | G1: new × urban | G2: new × remote |
|---|---|---|
| **S1** | **120 / 118 / 2 / 0** | **80 / 78 / 2 / 0** |
| **S2** | **118 / 100 / 15 / 3** | **78 / 61 / 12 / 5** |
| **S3** | **100 / 92 / 5 / 3** | **61 / 48 / 10 / 3** |
| **S4** | **92 / 83 / 7 / 2** | **48 / 34 / 11 / 3** |
| **S5** | **83 / 80 / 2 / 1** | **34 / 31 / 2 / 1** |

Ví dụ G2 ở S4 có **48 request vào**, **34 hoàn tất**, **11 thất bại** và **3 còn chờ**. Không được viết “14 khách thất bại” khi **3 trong 14 vẫn pending**.

### 6.2. Bảng cho G3 và G4

| Stage | G3: returning × urban | G4: returning × remote |
|---|---|---|
| **S1** | **180 / 180 / 0 / 0** | **120 / 119 / 1 / 0** |
| **S2** | **180 / 176 / 2 / 2** | **119 / 116 / 2 / 1** |
| **S3** | **176 / 170 / 4 / 2** | **116 / 108 / 5 / 3** |
| **S4** | **170 / 166 / 2 / 2** | **108 / 94 / 8 / 6** |
| **S5** | **166 / 164 / 1 / 1** | **94 / 91 / 2 / 1** |

**Đối soát cho từng nhóm:** completed tại S1 đúng bằng entered tại S2; tương tự S2→S3, S3→S4 và S4→S5. Ví dụ G4: **119→116→108→94→91** là các số **completed** của từng bước và entered của bước kế; số đã hoàn tất toàn hành trình là **91**.

### 6.3. Bảng kết quả cuối mỗi nhóm

| Nhóm | Total requests | Hoàn tất S5 | Thất bại dọc hành trình | Còn pending dọc hành trình | Tỷ lệ hoàn tất toàn hành trình |
|---|---:|---:|---:|---:|---:|
| G1 new × urban | 120 | **80** | 31 | 9 | **66,67%** |
| G2 new × remote | 80 | **31** | 37 | 12 | **38,75%** |
| G3 returning × urban | 180 | **164** | 9 | 7 | **91,11%** |
| G4 returning × remote | 120 | **91** | 18 | 11 | **75,83%** |
| **Tổng** | **500** | **366** | **95** | **39** | **73,20%** |

Kiểm từng nhóm: \(80+31+164+91=366\), \(31+37+9+18=95\), \(9+12+7+11=39\); tổng \(366+95+39=\boxed{500}\).

**Đây là tỷ lệ đã hoàn tất tại snapshot, không phải xác suất cuối cùng sẽ hoàn tất**: 39 yêu cầu pending có thể chuyển sang completed hoặc failed sau ngày chốt.

## 7. Phân tích theo từng công đoạn trên toàn bộ 500 yêu cầu

| Stage | Entered | Completed | Failed | Pending | Completed / Entered |
|---|---:|---:|---:|---:|---:|
| **S1** Tiếp nhận | **500** | **495** | **5** | **0** | **99,00%** |
| **S2** Xác minh | **495** | **453** | **31** | **11** | **91,52%** |
| **S3** Ghép thiết bị | **453** | **418** | **24** | **11** | **92,27%** |
| **S4** Đối tác duyệt | **418** | **377** | **28** | **13** | **90,19%** |
| **S5** Thanh toán/bàn giao | **377** | **366** | **7** | **4** | **97,08%** |

Tổng **số episode** bằng tổng entered:

\[
500+495+453+418+377=\boxed{2.243\text{ episodes}},
\]

**không phải** 2.243 requests độc lập. Mỗi request có thể xuất hiện ở nhiều stages.

### 7.1. Đối soát dòng chảy

\[
E_{S2}=495=C_{S1},
\quad E_{S3}=453=C_{S2},
\]

\[
E_{S4}=418=C_{S3},
\quad E_{S5}=377=C_{S4}.
\]

\[
\mathrm{FinalCompleted}=C_{S5}=\boxed{366}.
\]

\[
\sum_s F_s=5+31+24+28+7=\boxed{95},
\]

\[
\sum_s P_s=0+11+11+13+4=\boxed{39}.
\]

Vì mỗi request dừng ở **một điểm cuối tại snapshot**, \(500=366+95+39\).

### 7.2. Hai “điểm xấu nhất” khác nhau

- **S2** có tổng **42 request không hoàn tất bước tại snapshot** (=31 failed+11 pending), nhiều nhất nếu chỉ xét **số trường hợp**.
- **S4** có **tỷ lệ completed có điều kiện thấp nhất**: 377/418≈**90,19%**, so với S2≈91,52%.
- **S4** sẽ còn là công đoạn có **p90 chờ dài nhất** theo ví dụ thời gian ở phần sau.
- **S5** có số entered ít hơn không tự là nút thắt; đó là hệ quả của các request chưa qua bốn bước trước.

Không dùng một bảng funnel để suy **năng lực đội nào thiếu**. Cần biết tốc độ đến, tốc độ phục vụ, hàng chờ, loại từ chối và SLA.

## 8. Tỷ lệ có điều kiện khác tỷ lệ toàn hành trình

### 8.1. Conditional stage completion

\[
\mathrm{StageCompletionRate}_s
=\frac{C_s}{E_s}.
\]

S4:

\[
\frac{377}{418}\approx\boxed{90,19\%}.
\]

Tỷ lệ này chỉ xét những request **đã vào S4**. Nó không phải tỷ lệ của **toàn bộ 500 yêu cầu**.

### 8.2. End-to-end completion

\[
\mathrm{EndToEndRate}
=\frac{C_{S5}}{E_{S1}}
=\frac{366}{500}
=\boxed{73,2\%}.
\]

Trong chuỗi tuyến tính không skip/retry:

\[
\prod_{s=1}^{5}\frac{C_s}{E_s}
=
\frac{495}{500}
\frac{453}{495}
\frac{418}{453}
\frac{377}{418}
\frac{366}{377}
=
\frac{366}{500}.
\]

Đây là **đồng nhất thức rút gọn mẫu số**, **không phải giả định các bước độc lập**. Nếu có rework, multiple paths hay người được skip S2, tích năm tỷ lệ thô không còn đảm bảo là end-to-end.

### 8.3. Pending không nên giấu dưới nhãn “conversion drop”

Với S4:

\[
\mathrm{FailRate}=\frac{28}{418}\approx6,70\%,
\]

\[
\mathrm{PendingRate}=\frac{13}{418}\approx3,11\%.
\]

Tổng **không completed** tại snapshot là 41/418≈9,81%, nhưng **không phải tất cả đã fail**. Với quyết định cải tiến, cần phân biệt **từ chối/hủy thực sự** và **đang chờ, có khả năng hoàn tất sau**.

## 9. So stage S4 theo từng nhóm

S4 là công đoạn có **tỷ lệ completed chung thấp nhất** và có pattern thời gian chờ đặc biệt trong case.

| Nhóm | Entered S4 | Completed | Failed | Pending | Completion/Entered |
|---|---:|---:|---:|---:|---:|
| G1 new × urban | 92 | 83 | 7 | 2 | **90,22%** |
| **G2 new × remote** | **48** | **34** | **11** | **3** | **70,83%** |
| G3 returning × urban | 170 | 166 | 2 | 2 | **97,65%** |
| G4 returning × remote | 108 | 94 | 8 | 6 | **87,04%** |
| **Tổng** | **418** | **377** | **28** | **13** | **90,19%** |

Với G2, **11/48≈22,92% thất bại** tại S4 và **3/48=6,25% còn chờ**; so với G3 chỉ **2/170≈1,18% thất bại** và **2/170≈1,18% còn chờ**.

**Không kết luận “khách ngoại thành gây chậm” hoặc “đối tác thiên vị”** chỉ từ bảng này. Hai nhóm có thể khác nguồn cung, loại thiết bị, availability, số ngày thuê, thời điểm trong tuần và quy trình đối tác. Chênh lệch là **tín hiệu cần điều tra**, có thể kèm câu hỏi về công bằng tiếp cận dịch vụ.

### 9.1. Gộp theo loại khách

- **Khách mới:** S4 vào **140** (=92+48), completed **117**, failed **18**, pending **5**; completion ≈**83,57%**.
- **Khách quay lại:** S4 vào **278**, completed **260**, failed **10**, pending **8**; completion ≈**93,53%**.

Nhưng so hai tỷ lệ này **chưa điều chỉnh sự khác biệt cơ cấu vùng** trong hai nhóm. Cần hiển thị bảng **2×2** ở trên, không chỉ average theo một dimension.

### 9.2. Gộp theo vùng

- **Urban:** S4 vào 92+170=**262**, completed 83+166=**249**, completion ≈**95,04%**.
- **Remote:** S4 vào 48+108=**156**, completed 34+94=**128**, completion ≈**82,05%**.

**Từ phân khúc không chuyển thẳng sang can thiệp:** chỉ nên đặt giả thuyết về coverage nhà cung cấp, chế độ phê duyệt, loại tài sản và lịch trực, rồi kiểm số liệu tương ứng.

## 10. Đếm thất bại, tồn đọng và thời gian chờ là ba phép đo khác nhau

Khi lựa chọn ưu tiên:

- **Mất cơ hội đã đóng:** số/tỷ lệ `failed` theo stage; nên phân theo **failure reason**.
- **Cơ hội chưa xử lý xong:** số/tỷ lệ `pending` và **tuổi queue** tại snapshot; chưa phải tổn thất vĩnh viễn.
- **Chậm khi đã xử lý:** phân bố `wait_hours` trên các episode có `started_at` hợp lệ, không bỏ qua độ trễ phần đuôi.
- **Tổng thời gian end-to-end:** từ `request_created_at` đến completed S5, chỉ có cho request đã hoàn tất; các case khác bị censor hoặc failed.

Một công đoạn có 13 pending chưa chắc “nhỏ hơn” công đoạn có 11 pending: phải xét **tuổi backlog, số nhân lực, capacity, SLA và nhu cầu đầu vào**.

### 10.1. Tại sao trung bình chưa đủ?

Nếu hầu hết S4 được duyệt trong 8 giờ nhưng 10% mất 100 giờ, mean có thể che trải nghiệm nhóm chậm. Dùng cả:

- **Median (p50)**: thời gian chờ điển hình.
- **p90/p95**: tình huống chậm trong nhóm đã xử lý.
- **SLA breach fraction**: phần vượt ngưỡng đã phê duyệt, có denominator rõ.
- **Pending age p90**: backlog chưa xử lý tại snapshot.
- **Share aged beyond policy threshold**: ví dụ pending quá 48 giờ.

**Không dùng p90 completed wait làm p90 toàn cohort nếu pending chiếm tỷ lệ lớn**. Đó là ước lượng trên nhóm đã bắt đầu xử lý, có thể chịu selection/survivorship bias.

## 11. Cấu trúc thời gian trong một stage

Một episode có thể có:

- `entered_at`: khi request vào queue.
- `service_started_at`: khi người/đối tác bắt đầu xử lý.
- `closed_at`: khi bước completed hoặc failed.
- `as_of`: mốc snapshot nếu vẫn pending.

Với episode đã resolved:

\[
\mathrm{WaitHours}
=\mathrm{service\_started\_at}-\mathrm{entered\_at},
\]

\[
\mathrm{ServiceHours}
=\mathrm{closed\_at}-\mathrm{service\_started\_at},
\]

\[
\mathrm{ElapsedHours}
=\mathrm{WaitHours}+\mathrm{ServiceHours}.
\]

Với pending còn **chờ chưa bắt đầu xử lý** trong mô phỏng:

\[
\mathrm{PendingAgeHours}
=\mathrm{as\_of}-\mathrm{entered\_at}.
\]

Không giả định `closed_at=as_of` rồi đưa pending vào phân bố completed latency: đó là **thời gian quan sát chưa trọn**, không phải thời gian hoàn tất.

### 11.1. Một quy tắc SLA giả định

Ví dụ chính có **ngưỡng chờ tham khảo** cho mỗi stage:

| Stage | Ngưỡng p90 chờ **trong các completed** |
|---|---:|
| S1 | ≤4 giờ |
| S2 | ≤24 giờ |
| S3 | ≤36 giờ |
| S4 | ≤24 giờ |
| S5 | ≤6 giờ |

Đây là **ngưỡng minh họa**, không phải SLA chính thức. “p90 wait among completed” là một **chỉ báo chẩn đoán**; nếu muốn kiểm SLA theo từng yêu cầu, cần nói rõ pending, failed và deadline. Một stage có p90 nhanh trên các yêu cầu đã hoàn tất nhưng tồn rất nhiều pending **không được coi là đáp ứng SLA**.

## 12. Dữ liệu thời gian giả định: công thức để tái lập

Trong thực hành, mỗi request nhận `ordinal` nguyên từ 0 đến \(n_g-1\) **trong nhóm**. Số giờ chờ của một episode đã được giải quyết được tạo theo stage và nhóm, bằng công thức xác định dưới đây; không có random sampling.

Với `k=ordinal`, dùng ký hiệu \(k\bmod n\) là phần dư nguyên:

| Stage | new × urban | new × remote | returning × urban | returning × remote |
|---|---|---|---|---|
| **S1** | \(1+0,5(k\bmod4)\) | Cùng S1 | Cùng S1 | Cùng S1 |
| **S2** | \(8+2(k\bmod5)\) | \(12+3(k\bmod6)\) | \(2+(k\bmod5)\) | \(5+2(k\bmod5)\) |
| **S3** | \(6+3(k\bmod7)\) | \(18+5(k\bmod7)\) | \(4+2(k\bmod7)\) | \(12+4(k\bmod7)\) |
| **S4** | \(18+5(k\bmod7)\) | \(40+10(k\bmod7)\) | \(8+3(k\bmod7)\) | \(24+8(k\bmod7)\) |
| **S5** | \(1+(k\bmod4)\) | \(2+(k\bmod4)\) | \(1+(k\bmod3)\) | \(2+(k\bmod4)\) |

Thời gian **xử lý tích cực cố định cho bài**:

| Stage | Service time |
|---|---:|
| S1 | 0,50 giờ |
| S2 | 0,75 giờ |
| S3 | 1,00 giờ |
| S4 | 0,50 giờ |
| S5 | 0,25 giờ |

**Tại sao dữ liệu này có chủ đích nhưng không phải bằng chứng nhân quả?** Phép sinh cố ý làm S4 và nhóm G2 chậm hơn để người học nhận ra dấu hiệu. Trong thực tế, duration phụ thuộc nhiều yếu tố khó đo, và không thể kết luận nguyên nhân chỉ vì bảng mô phỏng được tạo như vậy.

### 12.1. Chỉ tính thời gian chờ của episode thật sự bắt đầu xử lý

Trong bài, `failed` và `completed` đều là **resolved** và có `service_started_at`. `pending` vẫn chờ chưa bắt đầu, nên:

- Đo median/p90 `wait_hours` trên **completed-only** nếu cần so “những người đi qua bước”.
- Có thể đo trên **resolved (completed+failed)** nhưng phải ghi mẫu số khác.
- Với pending, chỉ có **age at snapshot**; không gán số giờ chờ giả định từ công thức vào quan sát khi chưa xảy ra.

### 12.2. Vì sao không so completed latency giữa nhóm mà quên pending?

Một nhóm có 30% pending chưa được bắt đầu xử lý có thể hiển thị p90 wait “đẹp” trên 70% completed được xử lý nhanh. Nhóm có 95% completed lại có p90 cao hơn vì đã giải quyết cả hồ sơ khó. **Completed-only latency có selection bias**. Cần báo song song **completion, pending, pending age và sample size**.

## 13. So thời gian chờ từng stage: toàn bộ cohort

Trong dữ liệu mô phỏng, sau khi dùng quy tắc trên để tạo timestamps rồi chỉ lấy episodes có `status=completed`, ta có:

| Stage | Số completed | Mean wait (giờ) | Median wait (giờ) | p90 wait (giờ) | Số completed chờ **trên 24 giờ** |
|---|---:|---:|---:|---:|---:|
| **S1** | 495 | 1,74 | 1,5 | **2,5** | 0 |
| **S2** | 453 | 9,10 | 8 | **16** | 10 |
| **S3** | 418 | 17,22 | 15 | **32,3** | 79 |
| **S4** | 377 | **32,75** | **26** | **64** | **196** |
| **S5** | 366 | 2,60 | 3 | **4** | 0 |

Đây là **descriptive completed-only wait**, không phải ước lượng SLA population không bị censor. S4 rõ ràng nổi bật về **time bottleneck**: p90 **64 giờ**, cao hơn ngưỡng minh họa 24 giờ.

**196/377≈51,99%** S4 completed từng chờ **trên 24 giờ** (theo định nghĩa queue wait ở bài). Nhưng nếu tính trên **418 entered**, có cả 28 failed và 13 pending, nên không được viết 51,99% là tỷ lệ “toàn bộ S4 entrants vi phạm SLA” khi chưa có policy SLA cho pending/failed.

### 13.1. Phân tích chờ S4 theo nhóm

| Nhóm | S4 completed | Median wait | p90 wait | Mean wait | Completed đã chờ >24h |
|---|---:|---:|---:|---:|---:|
| G1 new × urban | 83 | 33 giờ | **48 giờ** | 32,82 giờ | 59 |
| **G2 new × remote** | **34** | **70 giờ** | **97 giờ** | **69,12 giờ** | **34** |
| G3 returning × urban | 166 | 17 giờ | **26 giờ** | 16,91 giờ | 23 |
| G4 returning × remote | 94 | 48 giờ | **72 giờ** | 47,49 giờ | 80 |

p90 của G2 **97 giờ** là nội suy quantile trên **34 completed observations**, không phải “97% khách chờ 97 giờ”. Phân phối được sinh theo mẫu xác định; thực tế cần kiểm confidence interval/tail stability.

G2 vừa có **completion ở S4 thấp (34/48=70,83%)**, vừa có **completed-only p90 wait cao (97 giờ)**. Đây là **ứng viên ưu tiên điều tra**, không phải một kết luận rằng khu vực là nguyên nhân.

### 13.2. Các stage khác có nút thắt theo phân khúc dù tổng đạt ngưỡng

- **S2** toàn hệ thống p90 wait =16 giờ, dưới ngưỡng 24; nhưng **G2 S2 p90=27 giờ**, vượt ngưỡng cục bộ.
- **S3** toàn hệ thống p90≈32,3 giờ, dưới ngưỡng 36; nhưng **G2 S3 p90=48 giờ**.
- **S4** cả tổng và G1/G2/G4 đều chậm đáng kể, trong khi G3 có median 17 giờ và p90 26 giờ.
- **S1/S5** có thời gian chờ completed-only thấp trong cấu trúc ví dụ.

Cần vừa **nhìn tổng**, vừa **nhìn từng phân khúc**. Không dùng giá trị p90 tổng như giá trị p90 của tất cả nhóm.

## 14. Chỉ số nào được ưu tiên cho bài toán bottleneck?

Một bảng quyết định:

| Mục tiêu | Metric chính | Metric bổ sung | Điều tránh |
|---|---|---|---|
| Tăng số yêu cầu hoàn tất | Completed S5 / cohort entrants | Failed reasons, pending, downstream rates | Gọi pending là fail |
| Giảm thời gian chờ | p90 wait, % queue age vượt ngưỡng | Pending ages, completed n, service time | Chỉ nhìn mean |
| Giảm sai sót hồ sơ | Failed / entered ở S2 | Reason codes, rework, fraud/quality guardrails | Hạ tiêu chuẩn xác minh để “đẹp số” |
| Tăng tốc phê duyệt đối tác | S4 completions, pending, p90, arrivals/throughput | Vendor/time-of-day, constraints | Quy hết cho region |
| Tối ưu năng lực | Arrival rate vs service capacity, WIP, queue length | Shift schedules, batch policies | Suy utilization từ một cohort |
| Giảm bất bình đẳng trải nghiệm | Outcome by same eligibility cohort and strata | Supply mix, severity, conditional controls | Dùng group như causal explanation |

Một **dashboard đơn độc về conversion funnel** thường trả lời tốt “yêu cầu dừng ở đâu”, nhưng để gọi “bottleneck năng lực” phải có **thời gian phục vụ, arrival pattern và phân tích queue/capacity**.

## 15. Vấn đề cơ cấu nhóm và Simpson's paradox

### 15.1. Tổng hợp có trọng số theo entrants

Ví dụ S4:

\[
\mathrm{OverallCompletion}
=\frac{\sum_g C_{S4,g}}{\sum_g E_{S4,g}}
=\frac{377}{418}\approx90,19\%.
\]

Không được tính:

\[
\frac{90,22+70,83+97,65+87,04}{4}
\]

và gọi là tỷ lệ S4 toàn cohort, vì nhóm có 48 entrants **khác trọng số** với nhóm có 170 entrants.

### 15.2. Thay cơ cấu nhóm có thể đổi tỷ lệ tổng dù chất lượng từng nhóm không đổi

Giả sử hai kỳ có tỷ lệ hoàn tất **theo nhóm cố định**:

- G1=90%, G2=70%, G3=98%, G4=87%.

Kỳ A giả định phân bổ 100 yêu cầu mới tới S4: G1=10, G2=10, G3=70, G4=10. Tỷ lệ hoàn tất kỳ vọng:

\[
0,1\times90\%+0,1\times70\%
+0,7\times98\%+0,1\times87\%
=\boxed{93,3\%}.
\]

Kỳ B giả định 100 yêu cầu mới: G1=10, G2=40, G3=20, G4=30. Tỷ lệ kỳ vọng:

\[
0,1\times90\%+0,4\times70\%
+0,2\times98\%+0,3\times87\%
=\boxed{82,7\%}.
\]

**Mọi tỷ lệ theo nhóm vẫn giống hệt**, nhưng tổng từ **93,3% xuống 82,7%** vì **mix dịch sang nhóm có baseline thấp**. Đây là ví dụ **thay đổi cơ cấu**; Simpson's paradox đầy đủ còn có thể đảo chiều các so sánh khi gộp nhóm. Hai kỳ giả định này **không thuộc bộ 500 yêu cầu chính**, không cộng vào total.

### 15.3. Khi so hai kỳ thật

Hãy kiểm:

1. Cùng định nghĩa customer_type/region hay không.
2. Cùng mức độ trưởng thành của cohort.
3. Có thay đổi tỷ trọng nhóm không.
4. Tỷ lệ có điều kiện theo nhóm có cải thiện không.
5. Nếu cần, standardize tỷ trọng nhóm về một population tham chiếu.
6. Có seasonality/capacity thay đổi theo giờ hoặc theo vendor không.
7. Sample size của nhóm nhỏ có đủ để đọc p90/failed không.

Không so S4 G2 tuần này với S4 G2 tuần trước khi một bên **chỉ có 5 entrants** rồi tuyên bố thay đổi lớn là chắc chắn.

## 16. Hàng chờ, WIP và Little's law

Trong một hệ thống gần **trạng thái ổn định** (steady state), khi định nghĩa arrivals, departures và WIP nhất quán, có quan hệ:

\[
\boxed{L=\lambda W},
\]

trong đó:

- \(L\): số yêu cầu trung bình đang ở hệ thống/công đoạn.
- \(\lambda\): throughput trung bình trên một đơn vị thời gian.
- \(W\): thời gian trung bình ở công đoạn, **bao gồm chờ và service**.

Đây là **Little's law**, hữu ích để kiểm điều kiện quy mô hàng chờ; nhưng nó yêu cầu **đúng grain, phù hợp khoảng quan sát và các điều kiện của dòng chảy ổn định**. Không được lấy 13 pending S4 ở một snapshot, chia cho 377 completions của một cohort trong nhiều tuần rồi gọi đó là “thời gian chờ Little's law”: hai mẫu số không tương thích.

### 16.1. Tình huống Little's law độc lập

Giả sử một công đoạn có throughput thực sự ổn định **40 yêu cầu/ngày** và thời gian trung bình trong bước (queue + service) là **1,5 ngày**, khi các giả định phù hợp:

\[
L\approx40\times1,5=\boxed{60\text{ yêu cầu}}.
\]

Nếu công đoạn có trung bình chỉ **20 yêu cầu WIP** ở throughput 40/ngày, thì \(W\approx0,5\) ngày theo giả định. Không suy từ đó service-time variance hay SLA p95 mà chưa có phân phối.

### 16.2. Một stage có thể chậm mà không do thiếu nhân lực

Thời gian stage gồm:

- **Chờ trước xử lý** do xếp hàng, thiếu nhân lực/đối tác, batching, time zone.
- **Thời gian xử lý tích cực** để đọc hồ sơ/duyệt.
- **Chờ phản hồi ngoài hệ thống** từ khách/nhà cung cấp.
- **Lỗi dữ liệu/cần bổ sung**, có thể tạo rework.
- **Policy hold** (fraud, compliance, giờ hoạt động).
- **Thời gian phát sự kiện** chậm, event ingestion lag.

Cần phân loại chờ theo **owner và reason**, tránh kết luận “cứ tăng người sẽ giảm p90” khi phần lớn thời gian chờ đến từ phản hồi của một đối tác hoặc SLA ngoài phạm vi kiểm soát.

### 16.3. Khái niệm utilization và saturation

Nếu tốc độ đến \(\lambda\) gần hoặc vượt năng lực phục vụ \(\mu\) kéo dài, hàng chờ có thể tăng mạnh. Tuy nhiên:

- Chỉ số \(\lambda/\mu\) cần **đo thật capacity/arrival**, không tự lấy completed/entered.
- Capacity có thể biến động theo ca trực, nghỉ lễ, vendor và loại case.
- Một cohort kết thúc với 13 pending S4 không đủ để định lượng \(\mu\).
- Người xử lý có thể ưu tiên hồ sơ dễ; p90 completed giảm nhưng backlog của hồ sơ khó tăng.
- Nếu đẩy nhiều request qua S4 nhanh hơn, S5 có thể thành nút thắt mới; cần đo downstream.

## 17. Quality, failure reasons và điều kiện đánh đổi

### 17.1. Hai số đếm giống nhau có thể cần giải pháp khác

Ở S4 có **28 failed**:

- Nếu phần lớn là **nguồn cung không đủ**, cần cải thiện availability, nhà cung cấp và geolocation coverage.
- Nếu phần lớn là **hồ sơ chưa đủ**, vấn đề có thể nằm ở S2/S3 và format chuyển tiếp.
- Nếu nhiều **timeout** không có response, cần xem kênh thông báo, thời gian phản hồi, ca trực, reassign và escalation.
- Nếu từ chối vì **an toàn/tuân thủ**, không được hạ chuẩn để cải thiện rate.

**Chưa có reason codes** trong bộ dữ liệu chính nên không được khẳng định tỷ lệ 28 failed thuộc nguyên nhân nào. Bài đưa giả thuyết và kế hoạch thu thập dữ liệu, không tự bịa lý do đã quan sát.

### 17.2. Guardrails khi cải tiến

Một cải tiến “S4 duyệt nhanh hơn” cần kiểm đồng thời:

- Accuracy của phê duyệt và tỷ lệ hủy sau phê duyệt.
- Số request có vấn đề fraud/an toàn/không đủ điều kiện.
- Chất lượng, sẵn có và thời gian bàn giao thiết bị.
- Khiếu nại/hoàn tiền và chất lượng hỗ trợ.
- Chi phí xử lý mỗi request và năng lực đối tác.
- Tác động lên các nhóm khác khi ưu tiên G2, tránh làm backlog G1/G3/G4 tăng.
- Khả năng tiếp cận và công bằng theo chính sách, không dùng segment làm nhãn đánh giá cá nhân.

**Đừng tối ưu conversion bằng cách bỏ kiểm cần thiết.** Tỷ lệ completed tăng nhưng safety và refunds xấu đi có thể khiến hiệu quả thật giảm.

## 18. Quy trình lựa chọn ứng viên nút thắt

~~~mermaid
flowchart TD
    A["Chốt cohort, process và snapshot"] --> B["Đối soát entered = completed + failed + pending"]
    B --> C["So tỷ lệ stage và final completion"]
    C --> D["Tách chờ vs xử lý, p50/p90, backlog tuổi"]
    D --> E["Phân nhóm customer_type × region"]
    E --> F["Kiểm mix, sample size, censoring và data quality"]
    F --> G{"Vấn đề loại nào?"}
    G --> H["Nhiều failed\nXem reason/eligibility"]
    G --> I["Chậm & backlog\nXem queue/capacity/vendor"]
    G --> J["Khác biệt nhóm\nXem supply, confounders & fairness"]
    H --> K["Giả thuyết + owner + guardrails"]
    I --> K
    J --> K
    K --> L["Thử thay đổi và đánh giá outcome"]
~~~

Định hướng đầu tiên cho **dữ liệu mô phỏng**:

- Ưu tiên điều tra **S4** về queue wait (p90=64 giờ toàn bộ completed; G2=97 giờ), conditional completion (90,19% tổng; G2=70,83%) và 13 pending.
- Đồng thời kiểm **S2**, nơi 31 failed +11 pending =42 trường hợp chưa qua bước.
- Để không quy sai nguyên nhân, kiểm **mix tài sản, vùng, đối tác, demand, policy, lỗi dữ liệu và age backlog**; không chỉ tổng số thất bại.

Các ưu tiên này là **đề xuất kiểm tra**, **chưa phải khẳng định can thiệp vào S4 là tối ưu nhất về giá trị kinh doanh**.

## 19. Python/pandas: xây dựng bộ dữ liệu 500 yêu cầu tự chứa

Các khối mã từ mục 19 đến 25 là **một notebook liên tục**. Chúng chỉ dùng pandas, NumPy và thư viện Python cơ bản; không cần file ngoài, không đọc dữ liệu thật. Kết quả mong đợi đã được kiểm tay theo các bảng trong bài.

### 19.1. Khai báo stages và cấu hình trạng thái theo nhóm

~~~python
import numpy as np
import pandas as pd

STAGES = ["S1", "S2", "S3", "S4", "S5"]

STAGE_NAMES = {
    "S1": "Tiep nhan",
    "S2": "Xac minh",
    "S3": "Ghep thiet bi",
    "S4": "Doi tac duyet",
    "S5": "Thanh toan va ban giao",
}

SERVICE_HOURS = {
    "S1": .50,
    "S2": .75,
    "S3": 1.00,
    "S4": .50,
    "S5": .25,
}

# Dữ liệu là giả định, không suy từ tệp/nguồn thật.
# Mỗi tuple kết quả: (completed, failed, pending).
SPECS = {
    ("new", "urban"): {
        "n": 120,
        "outcomes": [
            (118, 2, 0),
            (100, 15, 3),
            (92, 5, 3),
            (83, 7, 2),
            (80, 2, 1),
        ],
    },
    ("new", "remote"): {
        "n": 80,
        "outcomes": [
            (78, 2, 0),
            (61, 12, 5),
            (48, 10, 3),
            (34, 11, 3),
            (31, 2, 1),
        ],
    },
    ("returning", "urban"): {
        "n": 180,
        "outcomes": [
            (180, 0, 0),
            (176, 2, 2),
            (170, 4, 2),
            (166, 2, 2),
            (164, 1, 1),
        ],
    },
    ("returning", "remote"): {
        "n": 120,
        "outcomes": [
            (119, 1, 0),
            (116, 2, 1),
            (108, 5, 3),
            (94, 8, 6),
            (91, 2, 1),
        ],
    },
}

START = pd.Timestamp(
    "2026-11-03T09:00:00+07:00"
)

AS_OF = pd.Timestamp(
    "2026-11-30T23:59:59+07:00"
)

assert len(STAGES) == 5
assert sum(v["n"] for v in SPECS.values()) == 500
~~~

**Cách đọc status specs:** với một nhóm có 48 entrants tại S4 và outcome tuple `(34,11,3)`, 34 request sẽ hoàn tất bước, 11 failed và 3 pending. Phân bố này được xác định trước để học; **không mô phỏng một hệ thống queueing stochastic thực tế**.

### 19.2. Sinh đúng 500 request IDs

~~~python
request_rows = []
global_index = 0

for (customer_type, region), spec in SPECS.items():
    for ordinal in range(spec["n"]):
        created_at = (
            START
            + pd.Timedelta(
                minutes=7*global_index
            )
        )

        request_rows.append({
            "request_id": (
                f"REQ-{global_index+1:04d}"
            ),
            "customer_type": customer_type,
            "region": region,
            "ordinal": ordinal,
            "created_at": created_at,
        })

        global_index += 1

requests = pd.DataFrame(request_rows)

assert len(requests) == 500
assert requests["request_id"].is_unique
assert requests["created_at"].max() < AS_OF
assert requests["created_at"].min() >= START
assert (
    requests["customer_type"].value_counts()
    .to_dict()
) == {"returning": 300, "new": 200}
assert (
    requests["region"].value_counts()
    .to_dict()
) == {"urban": 300, "remote": 200}
~~~

Trong mô phỏng mỗi request có một định danh duy nhất; ngoài đời một user có thể tạo nhiều requests. **Không được dùng request_id như user_id** khi tính tỷ lệ người dùng duy nhất hoặc bootstrap độ bất định theo người.

## 20. Sinh thời gian chờ và episode timestamps

### 20.1. Hàm thời gian chờ xác định, không dùng random seed

~~~python
def synthetic_wait_hours(stage, customer_type,
                         region, ordinal):
    k = int(ordinal)

    if stage == "S1":
        return 1 + .5*(k % 4)

    if stage == "S2":
        rules = {
            ("new", "urban"): (
                8, 2, 5
            ),
            ("new", "remote"): (
                12, 3, 6
            ),
            ("returning", "urban"): (
                2, 1, 5
            ),
            ("returning", "remote"): (
                5, 2, 5
            ),
        }

    elif stage == "S3":
        rules = {
            ("new", "urban"): (
                6, 3, 7
            ),
            ("new", "remote"): (
                18, 5, 7
            ),
            ("returning", "urban"): (
                4, 2, 7
            ),
            ("returning", "remote"): (
                12, 4, 7
            ),
        }

    elif stage == "S4":
        rules = {
            ("new", "urban"): (
                18, 5, 7
            ),
            ("new", "remote"): (
                40, 10, 7
            ),
            ("returning", "urban"): (
                8, 3, 7
            ),
            ("returning", "remote"): (
                24, 8, 7
            ),
        }

    elif stage == "S5":
        rules = {
            ("new", "urban"): (
                1, 1, 4
            ),
            ("new", "remote"): (
                2, 1, 4
            ),
            ("returning", "urban"): (
                1, 1, 3
            ),
            ("returning", "remote"): (
                2, 1, 4
            ),
        }

    else:
        raise ValueError("Unknown stage")

    base, step, modulus = rules[
        (customer_type, region)
    ]

    return base + step*(k % modulus)


assert synthetic_wait_hours(
    "S4", "new", "remote", 6
) == 100

assert synthetic_wait_hours(
    "S4", "returning", "urban", 3
) == 17
~~~

### 20.2. Xây dựng sự kiện theo đúng thứ tự giai đoạn

Với mỗi nhóm, danh sách `active` ban đầu là mọi request. Ở mỗi stage, danh sách active được xếp theo request ID/ordinal ổn định; **first `completed_n`** được cho hoàn tất, **next `failed_n`** thất bại và phần còn lại pending. Chỉ các request completed mới đi vào stage tiếp theo.

Mô hình tạo `service_started_at` và `closed_at` cho completed/failed; pending **không có hai timestamp này**. Số giờ chờ “được sinh” chỉ gắn vào row resolved, không bịa completion time cho pending.

~~~python
episode_rows = []

for (customer_type, region), spec in SPECS.items():
    group_cases = (
        requests.loc[
            requests["customer_type"].eq(customer_type)
            & requests["region"].eq(region)
        ]
        .sort_values("ordinal")
        .to_dict("records")
    )

    active = group_cases

    for stage_number, stage in enumerate(
        STAGES, start=1
    ):
        done_n, failed_n, pending_n = (
            spec["outcomes"][stage_number-1]
        )

        assert len(active) == (
            done_n + failed_n + pending_n
        )

        next_active = []

        for pos, case in enumerate(active):
            if pos < done_n:
                status = "completed"
            elif pos < done_n + failed_n:
                status = "failed"
            else:
                status = "pending"

            entered_at = case.get(
                "next_entered_at",
                case["created_at"],
            )

            if status == "pending":
                service_started_at = pd.NaT
                closed_at = pd.NaT
                queue_wait_h = np.nan
                service_h = np.nan

            else:
                queue_wait_h = synthetic_wait_hours(
                    stage,
                    customer_type,
                    region,
                    case["ordinal"],
                )

                service_h = SERVICE_HOURS[stage]

                service_started_at = (
                    entered_at
                    + pd.Timedelta(
                        hours=queue_wait_h
                    )
                )

                closed_at = (
                    service_started_at
                    + pd.Timedelta(
                        hours=service_h
                    )
                )

            episode_rows.append({
                "request_id": case["request_id"],
                "customer_type": customer_type,
                "region": region,
                "stage_id": stage,
                "stage_number": stage_number,
                "status": status,
                "entered_at": entered_at,
                "service_started_at": (
                    service_started_at
                ),
                "closed_at": closed_at,
                "queue_wait_hours": queue_wait_h,
                "active_service_hours": service_h,
            })

            if status == "completed":
                next_active.append({
                    **case,
                    "next_entered_at": closed_at,
                })

        active = next_active

episodes = pd.DataFrame(episode_rows)

assert len(episodes) == 2243
assert episodes["request_id"].nunique() == 500
assert not episodes.duplicated(
    ["request_id", "stage_id"]
).any()

assert set(episodes["status"]) == {
    "completed", "failed", "pending"
}

resolved = episodes.loc[
    episodes["status"].isin(
        ["completed", "failed"]
    )
]

pending = episodes.loc[
    episodes["status"].eq("pending")
]

assert resolved["closed_at"].notna().all()
assert pending["closed_at"].isna().all()
assert pending["service_started_at"].isna().all()
assert resolved["closed_at"].max() < AS_OF
assert episodes["entered_at"].max() < AS_OF
~~~

**Không nhầm cách sinh dữ liệu với quy trình thật:** việc chọn “first completed, then failed, then pending” trong từng segment chỉ nhằm tạo số lượng chính xác. Nó có thể tạo quan hệ không tự nhiên giữa ordinal/arrival order và outcome; **không được rút ra kết luận vận hành về quy tắc ưu tiên FIFO từ bộ giả lập này**.

## 21. Đối soát số request theo công đoạn và nhóm

### 21.1. Tổng theo trạng thái

~~~python
counts = (
    episodes.groupby(
        ["stage_id", "status"]
    )
    .size()
    .unstack(fill_value=0)
    .reindex(STAGES)
)

counts["entered"] = (
    counts["completed"]
    + counts["failed"]
    + counts["pending"]
)

counts["completion_rate"] = (
    counts["completed"]/counts["entered"]
)

counts["failed_rate"] = (
    counts["failed"]/counts["entered"]
)

counts["pending_rate"] = (
    counts["pending"]/counts["entered"]
)

EXPECTED_COUNTS = {
    "S1": (500, 495, 5, 0),
    "S2": (495, 453, 31, 11),
    "S3": (453, 418, 24, 11),
    "S4": (418, 377, 28, 13),
    "S5": (377, 366, 7, 4),
}

for stage in STAGES:
    expected = EXPECTED_COUNTS[stage]
    observed = (
        int(counts.loc[stage, "entered"]),
        int(counts.loc[stage, "completed"]),
        int(counts.loc[stage, "failed"]),
        int(counts.loc[stage, "pending"]),
    )
    assert observed == expected

for i in range(len(STAGES)-1):
    current = STAGES[i]
    next_stage = STAGES[i+1]

    assert (
        counts.loc[current, "completed"]
        == counts.loc[next_stage, "entered"]
    )

print(counts.to_string())
~~~

**Lưu ý:** dòng `S4 completed=377` không phải **377 người cuối cùng hoàn tất**, vì còn S5. Stage completed nghĩa là **đã qua một bước**; final completed phải là S5 completed **366**.

### 21.2. Snapshot của từng request

~~~python
last_episode = (
    episodes.sort_values(
        ["request_id", "stage_number"]
    )
    .groupby("request_id")
    .tail(1)
)

assert len(last_episode) == 500

final_counts = (
    last_episode["status"]
    .value_counts()
    .to_dict()
)

assert final_counts == {
    "completed": 366,
    "failed": 95,
    "pending": 39,
}

assert last_episode.loc[
    last_episode["status"].eq("completed"),
    "stage_id",
].eq("S5").all()

print(final_counts)
~~~

Nếu pipeline thật có **completed S3 nhưng sau đó quay về S2**, phép “last stage number” không còn diễn đạt state machine. Khi có retry/rework, cần **event order + transition rules + attempts**; dữ liệu mô phỏng cố ý không có vòng quay.

### 21.3. Tính end-to-end theo hai dimension

~~~python
request_outcomes = requests.merge(
    last_episode[[
        "request_id", "stage_id", "status",
    ]],
    on="request_id",
    how="left",
    validate="one_to_one",
)

assert request_outcomes["status"].notna().all()

group_final = (
    request_outcomes.groupby(
        ["customer_type", "region"]
    )
    .agg(
        requests=("request_id", "nunique"),
        completed=(
            "status",
            lambda s: int(s.eq("completed").sum()),
        ),
        failed=(
            "status",
            lambda s: int(s.eq("failed").sum()),
        ),
        pending=(
            "status",
            lambda s: int(s.eq("pending").sum()),
        ),
    )
)

group_final["rate"] = (
    group_final["completed"]
    / group_final["requests"]
)

assert group_final.loc[
    ("new", "remote"), "completed"
] == 31

assert group_final.loc[
    ("new", "remote"), "requests"
] == 80

assert group_final.loc[
    ("returning", "urban"), "completed"
] == 164

assert int(group_final["completed"].sum()) == 366

print(group_final.to_string())
~~~

Đừng chia 31 completions của G2 cho 48 entrants tại S4 rồi gọi “end-to-end G2”: **31/80=38,75%** là end-to-end; **34/48=70,83%** là completion có điều kiện tại S4.

## 22. Độ trễ p50/p90 trên các episode completed

### 22.1. Stage-level wait distribution

~~~python
completed_ep = episodes.loc[
    episodes["status"].eq("completed")
].copy()

wait_summary = (
    completed_ep.groupby("stage_id")
    .agg(
        completed_n=("request_id", "nunique"),
        mean_wait_h=(
            "queue_wait_hours", "mean"
        ),
        median_wait_h=(
            "queue_wait_hours", "median"
        ),
        p90_wait_h=(
            "queue_wait_hours",
            lambda x: x.quantile(.9),
        ),
        completed_wait_gt24=(
            "queue_wait_hours",
            lambda x: int(x.gt(24).sum()),
        ),
    )
    .reindex(STAGES)
)

assert wait_summary["completed_n"].tolist() == [
    495, 453, 418, 377, 366
]

assert np.isclose(
    wait_summary.loc["S2", "p90_wait_h"],
    16,
)

assert np.isclose(
    wait_summary.loc["S3", "p90_wait_h"],
    32.3,
)

assert np.isclose(
    wait_summary.loc["S4", "p90_wait_h"],
    64,
)

assert np.isclose(
    wait_summary.loc["S4", "median_wait_h"],
    26,
)

assert int(
    wait_summary.loc[
        "S4", "completed_wait_gt24"
    ]
) == 196

print(wait_summary.to_string())
~~~

Pandas `.quantile(.9)` mặc định dùng **nội suy tuyến tính** giữa hai quan sát khi vị trí phần trăm không trùng index, phù hợp các số p90 được ghi trong ví dụ (S3≈32,3; G2 S4=97). Nếu một dashboard dùng **nearest rank**, giá trị p90 có thể khác. Cần khóa *quantile method* khi so giữa Python, SQL và BI.

### 22.2. Stage S4 × customer_type × region

~~~python
s4_completed = completed_ep.loc[
    completed_ep["stage_id"].eq("S4")
]

s4_latency = (
    s4_completed.groupby(
        ["customer_type", "region"]
    )
    .agg(
        completed_n=("request_id", "nunique"),
        median_wait_h=(
            "queue_wait_hours", "median"
        ),
        p90_wait_h=(
            "queue_wait_hours",
            lambda x: x.quantile(.90),
        ),
        mean_wait_h=(
            "queue_wait_hours", "mean"
        ),
        completed_wait_gt24=(
            "queue_wait_hours",
            lambda x: int(x.gt(24).sum()),
        ),
    )
)

assert s4_latency.loc[
    ("new", "remote"), "completed_n"
] == 34

assert np.isclose(
    s4_latency.loc[
        ("new", "remote"), "median_wait_h"
    ],
    70,
)

assert np.isclose(
    s4_latency.loc[
        ("new", "remote"), "p90_wait_h"
    ],
    97,
)

assert s4_latency.loc[
    ("new", "remote"), "completed_wait_gt24"
] == 34

assert np.isclose(
    s4_latency.loc[
        ("returning", "urban"), "median_wait_h"
    ],
    17,
)

assert np.isclose(
    s4_latency.loc[
        ("returning", "urban"), "p90_wait_h"
    ],
    26,
)

print(s4_latency.to_string())
~~~

**Kết luận mô tả có điều kiện:** trong 34 episode S4 đã completed của G2, median chờ 70 giờ và p90 97 giờ. Không được thay 34 bằng **48 entrants** nếu muốn giữ đúng nghĩa completed-only latency.

### 22.3. Thời gian xử lý và thời gian trong bước

~~~python
completed_ep["elapsed_hours"] = (
    completed_ep["closed_at"]
    - completed_ep["entered_at"]
).dt.total_seconds()/3600

completed_ep["service_reconstructed"] = (
    completed_ep["closed_at"]
    - completed_ep["service_started_at"]
).dt.total_seconds()/3600

assert np.allclose(
    completed_ep["elapsed_hours"],
    completed_ep["queue_wait_hours"]
    + completed_ep["active_service_hours"],
)

for stage, expected_service in SERVICE_HOURS.items():
    stage_values = completed_ep.loc[
        completed_ep["stage_id"].eq(stage),
        "service_reconstructed",
    ]

    assert np.allclose(
        stage_values,
        expected_service,
    )
~~~

Trong case, service time được **đặt cố định** theo stage. Thực tế cần xem service time distribution, multi-agent handoffs, interruptions và offline waits; không dùng chênh `closed_at - entered_at` rồi gọi tất cả là “thời gian xử lý tích cực”.

## 23. Backlog pending tại snapshot và cảnh báo censoring

### 23.1. Tính tuổi yêu cầu còn chờ

~~~python
episodes["pending_age_hours"] = np.where(
    episodes["status"].eq("pending"),
    (
        AS_OF - episodes["entered_at"]
    ).dt.total_seconds()/3600,
    np.nan,
)

backlog = (
    episodes.loc[
        episodes["status"].eq("pending")
    ]
    .groupby("stage_id")
    .agg(
        pending_n=("request_id", "nunique"),
        median_age_h=("pending_age_hours", "median"),
        p90_age_h=(
            "pending_age_hours",
            lambda x: x.quantile(.90),
        ),
        oldest_age_h=("pending_age_hours", "max"),
        older_than_48h=(
            "pending_age_hours",
            lambda x: int(x.gt(48).sum()),
        ),
    )
    .reindex(STAGES, fill_value=0)
)

assert backlog["pending_n"].tolist() == [
    0, 11, 11, 13, 4
]

assert int(backlog["pending_n"].sum()) == 39

assert backlog.loc[
    "S4", "older_than_48h"
] == 13

print(backlog.to_string())
~~~

Tại snapshot mô phỏng, các pending đã tồn rất lâu, nên **13 S4 pending đều có tuổi trên 48 giờ**. Điều này **không** có nghĩa mọi pending ngoài đời đều tồn nhiều ngày; bộ dữ liệu được thiết kế để thấy tín hiệu tồn đọng.

Nếu stage không có pending, `reindex(..., fill_value=0)` cho ra 0 ở các cột tuổi, nhưng **0 giờ** không phải median age quan sát được khi **không có ai chờ**. Trong dashboard production, nên đặt age metrics **N/A** khi `pending_n=0`; code dùng 0 để tiện assert số pending theo stage, không phải khuyến nghị báo cáo median=0 khi mẫu rỗng.

### 23.2. Tỷ lệ chưa hoàn tất: pending vẫn khác failed

~~~python
s4 = counts.loc["S4"]

assert int(s4["entered"]) == 418
assert int(s4["completed"]) == 377
assert int(s4["failed"]) == 28
assert int(s4["pending"]) == 13

s4_not_completed = int(
    s4["failed"] + s4["pending"]
)

assert s4_not_completed == 41

s4_failed_rate = 28/418
s4_pending_rate = 13/418

assert np.isclose(
    s4_failed_rate, .06698564593301436
)
assert np.isclose(
    s4_pending_rate, .03110047846889952
)
~~~

Trong một **cohort đã đủ horizon**, pending có thể là SLA breaches hoặc censored outcomes cần điều tra. Nếu dữ liệu event còn backfill, pending có thể chứa cả những bước đã xong nhưng chưa ghi nhận. Cần kiểm **watermark và status event reconciliation** trước khi dùng pending làm đánh giá của một nhóm.

### 23.3. Lượng việc chờ và ước lượng năng lực là hai thứ khác nhau

Con số **13 pending S4** ở snapshot không tiết lộ:

- Tháng 11 có bao nhiêu arrivals vào S4 từ **các cohort tháng trước**.
- Bao nhiêu người/đối tác cùng xử lý, ca làm việc và năng suất.
- Có bao nhiêu case đang được xử lý nhưng chưa xong.
- Chế độ ưu tiên có làm pending khó bị bỏ quên.
- Có bao nhiêu case đang chờ phản hồi của khách thay vì đối tác.

Muốn tính **capacity shortfall**, cần dữ liệu **arrivals/departures theo thời gian, available service hours, active WIP và reason codes**. Không suy năng lực tối đa \(\mu\) chỉ từ tỷ lệ 377/418.

## 24. Xem nhóm bị dồn vào một stage và vấn đề composition

### 24.1. Bảng stage × nhóm từ episodes

~~~python
segment_counts = (
    episodes.groupby(
        [
            "stage_id", "customer_type",
            "region", "status"
        ]
    )
    .size()
    .unstack(fill_value=0)
)

segment_counts["entered"] = (
    segment_counts["completed"]
    + segment_counts["failed"]
    + segment_counts["pending"]
)

segment_counts["completion_rate"] = (
    segment_counts["completed"]
    / segment_counts["entered"]
)

g2_s4 = segment_counts.loc[
    ("S4", "new", "remote")
]

assert int(g2_s4["entered"]) == 48
assert int(g2_s4["completed"]) == 34
assert int(g2_s4["failed"]) == 11
assert int(g2_s4["pending"]) == 3

g3_s4 = segment_counts.loc[
    ("S4", "returning", "urban")
]

assert int(g3_s4["entered"]) == 170
assert int(g3_s4["completed"]) == 166

print(
    segment_counts.loc["S4"].to_string()
)
~~~

Vì mỗi stage có nhiều nhóm, `overall rate` là **tỷ lệ có trọng số theo entrants**, không phải trung bình cộng các group rates:

~~~python
s4_groups = segment_counts.loc["S4"]

weighted_rate = (
    s4_groups["completed"].sum()
    / s4_groups["entered"].sum()
)

unweighted_rate = (
    s4_groups["completion_rate"].mean()
)

assert np.isclose(
    weighted_rate, 377/418
)

assert not np.isclose(
    weighted_rate, unweighted_rate
)

print(
    "S4 weighted:", weighted_rate,
    "unweighted:", unweighted_rate,
)
~~~

Một nhóm nhỏ có completion kém kéo **unweighted average** thấp hơn tổng weighted, nhưng cũng có thể xảy ra hướng ngược lại tùy mix. Không chọn cách lấy trung bình có lợi cho câu chuyện; **mẫu số quyết định công thức**.

### 24.2. Kiểm bản đồ tương tác 2×2

Thay vì chỉ so “new vs returning”, xuất bảng riêng:

~~~python
s4_matrix = (
    s4_groups.reset_index()
    .pivot_table(
        index="customer_type",
        columns="region",
        values="completion_rate",
        aggfunc="first",
    )
)

print(s4_matrix.to_string())
~~~

Bảng 2×2 giúp thấy **new × remote** khác các nhóm khác; tuy nhiên không tự giải thích vì sao. Có thể cần phân tầng theo **thiết bị, mức giá, mức độ khó, đối tác, ca trực, giờ vào bước** để đánh giá chênh lệch tương đương điều kiện.

## 25. Kiểm dữ liệu đầu vào và tính hợp lệ của time ordering

Một báo cáo operational có thể hoàn toàn sai nếu event timestamps không có quan hệ trước–sau.

### 25.1. Các bất biến chính

~~~python
# Một request tối đa một lần mỗi stage ở mô hình này.
assert not episodes.duplicated(
    ["request_id", "stage_id"]
).any()

assert episodes["entered_at"].notna().all()
assert episodes["entered_at"].le(AS_OF).all()

assert resolved["service_started_at"].notna().all()

assert (
    resolved["service_started_at"]
    >= resolved["entered_at"]
).all()

assert (
    resolved["closed_at"]
    >= resolved["service_started_at"]
).all()

assert (
    resolved["closed_at"]
    <= AS_OF
).all()

assert pending["closed_at"].isna().all()

# Mọi request phải có stage S1.
s1_requests = set(
    episodes.loc[
        episodes["stage_id"].eq("S1"),
        "request_id",
    ]
)

assert s1_requests == set(
    requests["request_id"]
)

# Stages không được tự xuất hiện sau bước bị failed/pending.
for stage_before, stage_after in zip(
    STAGES[:-1], STAGES[1:]
):
    entrants_after = set(
        episodes.loc[
            episodes["stage_id"].eq(stage_after),
            "request_id",
        ]
    )

    completed_before = set(
        episodes.loc[
            episodes["stage_id"].eq(stage_before)
            & episodes["status"].eq("completed"),
            "request_id",
        ]
    )

    assert entrants_after == completed_before
~~~

### 25.2. Nếu có rework trong hệ thống thật

Giả sử request `R42`:

1. S2 attempt 1: yêu cầu bổ sung.
2. S2 attempt 2: completed.
3. S3: completed.

Nếu đếm hai episodes S2 như **hai yêu cầu**, denominators tăng giả. Cần một **contract**:

- `request_id` duy nhất.
- `stage_id` và `attempt_no` hoặc `episode_id`.
- `status_event_at` để tái dựng trạng thái as-of.
- `first_pass_completed` vs `eventual_completed`.
- **Thời gian chờ** cộng các attempts hay đo từ first entry đến final exit?
- **Quality**: rework rate, escalation và request complexity.

Không tự xóa rework để khiến stage nhanh hơn. Nhưng cũng không cộng mọi retry vào mẫu số **unique requests**.

### 25.3. Nếu thực tế có bước bỏ qua

Khách quay lại có thể được phép **skip** một bước xác minh theo chính sách thật. Khi đó:

- Skip không phải completed theo tiêu chuẩn “đã xử lý” nếu bước không xảy ra.
- Có thể dùng `not_applicable`/`skipped_by_policy` với rule rõ.
- Bảng stage funnel phải báo **eligible entrants** của từng bước, không ép skipped thành failure.
- Muốn so nhóm new/returning, cần thiết kế **comparability**; không so raw S2 completion rates trên populations hoàn toàn khác nhau mà không giải thích path rules.

Các nội dung này không làm thay đổi **bộ năm bước bắt buộc** của ví dụ chính.

## 26. SQL PostgreSQL: tính funnel và trạng thái theo nhóm

Tên bảng giả định (không phải schema thật):

- `ops.requests`: `request_id, customer_type, region, created_at`.
- `ops.stage_episodes_snapshot`: một hàng cho `(request_id,stage_id)` ở snapshot cố định, gồm `status, entered_at, service_started_at, closed_at, as_of`.
- `ops.stage_definitions` nếu có: mapping tên và thứ tự bước (query minh họa dùng VALUES thay).

**Quan trọng:** bảng `stage_episodes_snapshot` được giả định đã được xây dựng từ event history **tại đúng AS_OF**. Nếu chỉ dùng `status` hiện tại của episode sau snapshot, số liệu pending/failed ở 30/11 sẽ bị đổi ngược theo thời gian.

### 26.1. Cùng cohort, lưới stage × nhóm đầy đủ

~~~sql
WITH cohort AS (
    SELECT
        request_id,
        customer_type,
        region
    FROM ops.requests
    WHERE created_at >=
          TIMESTAMPTZ '2026-11-03 09:00:00+07'
      AND created_at <
          TIMESTAMPTZ '2026-11-06 00:00:00+07'
),
stage_dim(stage_number, stage_id) AS (
    VALUES
      (1, 'S1'),
      (2, 'S2'),
      (3, 'S3'),
      (4, 'S4'),
      (5, 'S5')
),
group_dim AS (
    SELECT DISTINCT
        customer_type, region
    FROM cohort
),
grid AS (
    SELECT
        s.stage_number,
        s.stage_id,
        g.customer_type,
        g.region
    FROM stage_dim s
    CROSS JOIN group_dim g
),
stage_events AS (
    SELECT
        c.request_id,
        c.customer_type,
        c.region,
        e.stage_id,
        e.status,
        e.entered_at,
        e.service_started_at,
        e.closed_at
    FROM cohort c
    JOIN ops.stage_episodes_snapshot e
      ON e.request_id = c.request_id
    WHERE e.as_of =
      TIMESTAMPTZ '2026-11-30 23:59:59+07'
)
SELECT
    g.stage_number,
    g.stage_id,
    g.customer_type,
    g.region,
    COUNT(e.request_id) AS entered,
    COUNT(e.request_id) FILTER (
        WHERE e.status = 'completed'
    ) AS completed,
    COUNT(e.request_id) FILTER (
        WHERE e.status = 'failed'
    ) AS failed,
    COUNT(e.request_id) FILTER (
        WHERE e.status = 'pending'
    ) AS pending,
    100.0*COUNT(e.request_id) FILTER (
        WHERE e.status = 'completed'
    ) / NULLIF(COUNT(e.request_id), 0)
      AS completion_pct
FROM grid g
LEFT JOIN stage_events e
  ON e.stage_id = g.stage_id
 AND e.customer_type = g.customer_type
 AND e.region = g.region
GROUP BY
    g.stage_number, g.stage_id,
    g.customer_type, g.region
ORDER BY
    g.stage_number, g.customer_type, g.region;
~~~

Trước khi chạy, hệ thống phải **QA unique key và completeness** của episode snapshots. Nếu một request có hai attempt rows cho một stage trong bảng snapshot nhưng query không chọn đúng logical state, `COUNT` sẽ lớn hơn số requests. Không dùng `COUNT(DISTINCT request_id)` để âm thầm che lỗi quy trình nhiều attempt khi cần phân tích rework.

### 26.2. Không biến thiếu stage row thành 0 “thật”

Lưới `grid` trả một hàng 0 nếu một nhóm không có stage events. Nhưng **0 có thể là**:

- Nhóm thật sự chưa ai tới bước.
- Dữ liệu ingestion thiếu.
- Event name/tag khác.
- Snapshot chưa materialize.
- Một path skip hợp lệ.
- Filter cohort sai.

Cần validation **flow conservation**, coverage và mapping stage trước khi coi 0 là hoạt động không phát sinh.

## 27. SQL PostgreSQL: p90 waiting và pending tuổi queue

### 27.1. Chờ trong các bước completed

~~~sql
WITH cohort AS (
    SELECT request_id, customer_type, region
    FROM ops.requests
    WHERE created_at >=
          TIMESTAMPTZ '2026-11-03 09:00:00+07'
      AND created_at <
          TIMESTAMPTZ '2026-11-06 00:00:00+07'
),
stage_data AS (
    SELECT
        c.customer_type,
        c.region,
        e.stage_id,
        e.status,
        e.entered_at,
        e.service_started_at,
        e.closed_at
    FROM cohort c
    JOIN ops.stage_episodes_snapshot e
      ON e.request_id = c.request_id
    WHERE e.as_of =
      TIMESTAMPTZ '2026-11-30 23:59:59+07'
)
SELECT
    stage_id,
    customer_type,
    region,
    COUNT(*) FILTER (
        WHERE status = 'completed'
    ) AS completed_n,
    PERCENTILE_CONT(0.5) WITHIN GROUP (
        ORDER BY EXTRACT(
            EPOCH FROM
            (service_started_at-entered_at)
        )/3600.0
    ) FILTER (
        WHERE status = 'completed'
    ) AS median_completed_wait_h,
    PERCENTILE_CONT(0.9) WITHIN GROUP (
        ORDER BY EXTRACT(
            EPOCH FROM
            (service_started_at-entered_at)
        )/3600.0
    ) FILTER (
        WHERE status = 'completed'
    ) AS p90_completed_wait_h,
    COUNT(*) FILTER (
        WHERE status = 'completed'
          AND service_started_at-entered_at >
              INTERVAL '24 hours'
    ) AS completed_wait_gt24
FROM stage_data
GROUP BY stage_id, customer_type, region
ORDER BY stage_id, customer_type, region;
~~~

SQL ordered-set percentile trong PostgreSQL có thể nội suy tuyến tính giống pandas `.quantile(0.9)` trên các quan sát chính xác; các hệ thống BI khác có thể dùng approximated percentile hoặc nearest-rank, nên ghi **method/version**.

**Đặc biệt:** `service_started_at` của pending =NULL ở mô phỏng. Không thay bằng `as_of` trong truy vấn completed percentile, vì sẽ biến tuổi queue đang chờ thành một **duration đã hoàn tất** không tồn tại.

### 27.2. Backlog pending tại as-of

~~~sql
SELECT
    e.stage_id,
    r.customer_type,
    r.region,
    COUNT(*) AS pending_n,
    MAX(
        EXTRACT(
            EPOCH FROM
            (e.as_of-e.entered_at)
        )/3600.0
    ) AS max_pending_age_hours,
    COUNT(*) FILTER (
        WHERE e.as_of-e.entered_at >
              INTERVAL '48 hours'
    ) AS pending_older_than_48h
FROM ops.stage_episodes_snapshot e
JOIN ops.requests r
  ON r.request_id = e.request_id
WHERE e.as_of =
      TIMESTAMPTZ '2026-11-30 23:59:59+07'
  AND r.created_at >=
      TIMESTAMPTZ '2026-11-03 09:00:00+07'
  AND r.created_at <
      TIMESTAMPTZ '2026-11-06 00:00:00+07'
  AND e.status = 'pending'
GROUP BY e.stage_id, r.customer_type, r.region
ORDER BY e.stage_id, r.customer_type, r.region;
~~~

Bảng này là **backlog của cohort** tại snapshot, **không phải toàn bộ queue hệ thống**. Muốn quản lý ca trực và capacity, cần nhìn cả các request từ các cohort cũ đang chờ trong cùng stage.

## 28. Độ bất định, cỡ mẫu và phân khúc nhỏ

### 28.1. Vì sao không khẳng định tỷ lệ 70,83% là “quy luật cố định”?

G2 S4 có **34 completed/48 entrants**. Tỷ lệ quan sát:

\[
\widehat p=\frac{34}{48}\approx70,83\%.
\]

Mẫu 48 entrants nhỏ hơn 170 entrants của G3; ước lượng có thể biến động mạnh giữa các tuần. Ngoài ra:

- Dữ liệu không được randomize theo nhóm.
- Pending chưa cho outcome cuối.
- Các request cùng vendor/khách có thể tương quan.
- Customer_type và region có thể là proxy cho supply/mix khác.
- Các entrants đã vượt S1–S3 là một **population đã được chọn qua các bước trước**.

Với **dữ liệu thật**, nên báo interval ước lượng tỷ lệ (ví dụ Wilson CI) và số pending, nhưng không tự áp interval nhị thức độc lập nếu requests bị cluster theo vendor/user hoặc nếu chỉ tiêu đang censor theo thời gian. Trong case mô phỏng, đừng coi CI là bằng chứng thống kê về một quần thể ngoài đời.

### 28.2. p90 của nhóm 34 completed không rất ổn định

p90 của G2 S4 =97 giờ chỉ là một **thống kê mô tả của 34 durations được quan sát**. Một số case rất chậm hoặc một thay đổi trong trạng thái pending có thể làm p90 dịch. Có thể:

- Báo `n_completed` cạnh p90.
- Cung cấp median, các quantiles và từng bin độ trễ.
- Theo dõi qua nhiều cohort **cùng định nghĩa**.
- Dùng bootstrap với unit/cluster phù hợp để thể hiện bất định khi dữ liệu thật đủ điều kiện.
- Cân nhắc survival analysis hoặc cumulative incidence khi có nhiều pending và competing failure reasons, thay vì chỉ completed-only p90.

Không tạo p-value bằng cách coi mỗi event row là một khách độc lập, vì một request tạo nhiều stage episodes và có thể một khách tạo nhiều requests.

## 29. Kịch bản cải tiến có điều kiện — không là dự báo chắc chắn

Giả sử đội vận hành **đề xuất** giảm backlog/thất bại ở **G2 tại S4**, và đặt mục tiêu **có thêm năm yêu cầu S4 completed** trong cùng nhóm, từ **34 lên 39**, với tổng entrants S4 giữ nguyên **48**. Đây là **giả định can thiệp để làm sensitivity**, không phải kết quả đã quan sát.

\[
\mathrm{NewStageCompletion}
=\frac{39}{48}
=\boxed{81,25\%}
\]

so với 34/48=70,83% trước đó. Số tăng **5** có thể là từ việc khôi phục một số case failed/pending, nhưng thực tế cần chính sách xác minh, không tự đổi failed thành completed.

Nếu **giả định rất mạnh** rằng năm yêu cầu bổ sung có xác suất hoàn tất S5 tương đương với các trường hợp G2 trước đây đã qua S4, tức:

\[
p_{\mathrm{S5|S4,G2}}=\frac{31}{34}\approx91,18\%,
\]

thì số hoàn tất S5 **kỳ vọng bổ sung**:

\[
5\times\frac{31}{34}
=\boxed{4,56\text{ request kỳ vọng}}.
\]

Với tất cả nhóm khác không đổi, end-to-end count kỳ vọng của toàn cohort:

\[
366+4,56\approx370,56,
\]

tỷ lệ kỳ vọng:

\[
\frac{370,56}{500}\approx\boxed{74,11\%}
\]

so với 73,20% ban đầu, **tăng khoảng 0,91 điểm phần trăm**. Số 4,56 là **kỳ vọng toán học**, không phải “có 0,56 người”; một thử nghiệm thực chỉ có số completed nguyên.

**Không xem đây là forecast đã kiểm định:** các case được cứu có thể khó hơn case đã được duyệt, S5 có thể nghẽn do tăng lượng vào, cost/quality có thể thay đổi, và việc cải thiện S4 có thể tiêu tốn nguồn lực từ nhóm khác. Cần mô hình/can thiệp có dữ liệu xác nhận.

### 29.1. Những guardrails cho một pilot

- Không tăng lỗi phê duyệt/không đủ điều kiện.
- Không tăng hủy/hoàn tiền sau bàn giao.
- Không kéo p90 của G1/G3/G4 xấu đi quá mức.
- Không chuyển queue từ S4 sang S5 rồi che bằng conversion ratio.
- Theo dõi chi phí giờ xử lý, vendor availability và tổng lead time.
- Có cảnh báo quality/fraud, privacy và kiểm tra quyền tiếp cận theo policy.
- Định nghĩa outcome theo **intention-to-treat** nếu randomize.

**Mục tiêu cải thiện phải được đặt cùng cách đo** trước khi nhìn số liệu sau pilot.

## 30. Thiết kế thử nghiệm xác định liệu thay đổi quy trình có hiệu quả

### 30.1. Một can thiệp minh họa

Giả thuyết: “Gửi bộ hồ sơ **chuẩn hóa tự động** cho đối tác trước khi yêu cầu duyệt ở S4 sẽ giảm thời gian chờ và tăng tỷ lệ hoàn tất, không tăng sai sót.”

Một thiết kế thích hợp:

1. **Eligibility:** những request đi vào S4 thuộc nhóm có đủ quyền và tài liệu phù hợp.
2. **Randomization:** theo request hoặc vendor clusters nếu nguy cơ nhiễm chéo và capacity sharing.
3. **Treatment:** nhận bộ hồ sơ chuẩn hóa và reminder workflow.
4. **Control:** quy trình hiện tại, cùng chính sách xác minh và phê duyệt.
5. **Primary outcome:** ví dụ S4 completed trong **72 giờ từ entered_at** trên mọi units được gán, không chỉ đã completed.
6. **Secondary:** wait/elapsed distribution dùng phương pháp xử lý pending; end-to-end S5 trong horizon đủ trưởng thành.
7. **Guardrails:** tỷ lệ sai hồ sơ, hủy sau duyệt, khiếu nại, vendor workload, quality và downstream S5 backlog.
8. **Analysis:** ITT theo assignment, theo dõi sample ratio mismatch, age/maturity và cluster nếu có.
9. **Power/MDE:** tính trước theo baseline đúng population và đơn vị độc lập, không dùng 48 G2 entrants duy nhất để mặc định đủ power.
10. **Equity/privacy:** không lấy dữ liệu nhạy cảm trái quyền, không gây ưu tiên thiếu công bằng cho nhóm đối chứng.
11. **Operating constraints:** xác nhận đối tác có thể xử lý thêm mà không tăng queue của bên khác.
12. **Report:** hiệu ứng tuyệt đối, uncertainty, chi phí, guardrails và điều kiện có thể triển khai.

**Tách outcome khỏi conditioning sau điều trị:** Nếu chỉ so p90 trong những case **đã được hoàn tất** ở hai nhánh, một can thiệp làm thêm case khó được duyệt có thể khiến p90 completed tăng, mặc dù throughput/số completed trong 72 giờ tốt hơn. Chỉ tiêu chính nên dựa trên **tất cả assigned entrants** và một horizon rõ; thời gian tới hoàn tất có thể dùng survival/competing risks với giả định thích hợp.

### 30.2. Khi không thể randomize

Có thể xem xét rollout theo vendor/địa bàn, matched baseline, DiD hay interrupted time series **nếu** dữ liệu hỗ trợ parallel trends/assumptions và không có thay đổi đồng thời khác. Trước khi kết luận, cần kiểm:

- Các vendor nhận rollout có được chọn vì performance đang xấu?
- Có thay đổi nhu cầu/thiết bị và lịch làm việc không?
- Có mùa vụ và ngày nghỉ không?
- Cohort đã đủ horizon cho pending chuyển outcome chưa?
- Mỗi nhóm được đo trên cùng flow/stage definition không?
- Có spillover từ việc thay phân công nhân viên sang nhóm control không?

Tỷ lệ G2 khác G3 trong bảng mô phỏng không đáp ứng điều kiện nhân quả. **Không suy giảm nhân quả chỉ bằng một phép chia tỷ lệ hai nhóm quan sát**.

## 31. Dashboard xác định nút thắt ở cả ba tầng

Một dashboard vận hành nên có **bảng cohort và cảnh báo data quality trước**, rồi mới tới các biểu đồ. Không chỉ xếp các stage theo p90 hoặc tỷ lệ hoàn tất: cần nhìn **trạng thái, số lượng, phân nhóm và thời gian** cùng lúc.

### 31.1. Khối chỉ số chính

| Thành phần | Giá trị ví dụ | Chú thích bắt buộc |
|---|---:|---|
| Cohort entrants | **500** | Request created từ 03–05/11/2026 |
| Final completed | **366** | Đã hoàn tất S5 tại snapshot |
| End-to-end completion | **73,20%** | 366/500, **không phải eventual rate** |
| Failed terminal | **95** | Failed ở một trong năm stages |
| Pending terminal | **39** | Còn đang chờ, chưa coi failed |
| Stage episodes | **2.243** | Không phải 2.243 khách |
| S2 failed / pending | **31 / 11** | Điểm có **42** chưa hoàn tất bước |
| S4 failed / pending | **28 / 13** | 41 chưa hoàn tất S4 |
| S4 conditional completion | **90,19%** | 377/418 entrants S4 |
| S4 completed-only p90 wait | **64 giờ** | Có selection do pending/failed |
| S4 G2 completed-only p90 | **97 giờ** | n=34 completed của G2 |
| S4 G2 conditional completion | **70,83%** | 34/48, cùng snapshot |
| As-of | **30/11/2026 23:59:59 +07:00** | Không thay giữa các cards |

**Không gọi 39 pending là “39 đơn hàng mất”**; cũng không cộng 366 completed với 95 failed rồi lấy 461 làm mẫu số mà bỏ 39 chờ nếu câu hỏi là trạng thái toàn cohort tại snapshot.

### 31.2. Nên có bốn góc nhìn

1. **Funnel theo stage:** entered/completed/failed/pending cho năm bước; tooltip ghi đúng denominator.
2. **Heatmap stage × segment:** conditional completion và số entrants; ô có n nhỏ được đánh dấu.
3. **Latency distribution:** p50/p90 waiting, completed count, pending age và % quá ngưỡng; không ghép các denominator mơ hồ.
4. **Operational flow:** arrival/departure/WIP theo giờ/ngày của **toàn bộ queue** nếu có đủ nguồn, phân theo vendor/shift và service type.

Heatmap tỷ lệ 70% với n=10 và 70% với n=1.000 **không có cùng độ ổn định**. Dashboard cần hiển thị **n**, không chỉ phần trăm được tô màu.

### 31.3. Biểu đồ funnel bằng Python

~~~python
import matplotlib.pyplot as plt

plot_counts = counts.loc[
    STAGES,
    ["completed", "failed", "pending"]
]

fig, ax = plt.subplots(figsize=(9, 5))

plot_counts.plot(
    kind="bar",
    stacked=True,
    ax=ax,
    rot=0,
)

ax.set_xlabel("Công đoạn")
ax.set_ylabel("Yêu cầu đã vào công đoạn")
ax.set_title(
    "Entered = completed + failed + pending "
    "(cohort mô phỏng)"
)

ax.legend(
    title="Trạng thái tại snapshot"
)

plt.tight_layout()
plt.show()
~~~

**Cách đọc:** tổng chiều cao thanh S2 là **495**, thanh S3 là **453**, vì chỉ request completed S2 mới sang S3. Thanh S5 là **377**, không phải 500. Các phần “failed/pending” là trạng thái của **episode tại bước đó**, không phải tỷ lệ end-to-end.

### 31.4. Biểu đồ p90 chờ theo stage

~~~python
fig, ax = plt.subplots(figsize=(9, 5.2))

wait_summary["p90_wait_h"].plot(
    kind="bar",
    ax=ax,
    rot=0,
)

ax.axhline(
    24,
    linestyle="--",
    label="24 giờ: mốc so chiếu, không phải SLA chung"
)

ax.set_ylabel("p90 waiting hours, completed-only")
ax.set_xlabel("Stage")
ax.set_title(
    "Công đoạn nào có phần đuôi thời gian chờ lớn?"
)
ax.legend()

plt.tight_layout()
plt.show()
~~~

Dấu 24 giờ chỉ dùng làm **mốc tham khảo chung**. Ngưỡng minh họa theo từng stage khác nhau (S1=4, S2=24, S3=36, S4=24, S5=6); không nên dùng một đường 24h để chính thức kết luận mọi stage “đạt/trượt SLA”.

### 31.5. Heatmap completion ratio 2×2 cho S4

~~~python
fig, ax = plt.subplots(figsize=(7, 4.5))

heat = ax.imshow(
    s4_matrix.loc[
        ["new", "returning"],
        ["urban", "remote"],
    ].to_numpy(),
    aspect="auto",
    vmin=0,
    vmax=1,
)

ax.set_xticks([0, 1], ["urban", "remote"])
ax.set_yticks([0, 1], ["new", "returning"])

for row_i, customer_type in enumerate(
    ["new", "returning"]
):
    for col_i, region in enumerate(
        ["urban", "remote"]
    ):
        value = s4_matrix.loc[
            customer_type, region
        ]
        ax.text(
            col_i, row_i,
            f"{100*value:.1f}%",
            ha="center",
            va="center",
        )

ax.set_title(
    "S4 conditional completion theo nhóm "
    "(mô phỏng)"
)
ax.set_xlabel("Region")
ax.set_ylabel("Customer type")

fig.colorbar(
    heat, ax=ax,
    label="Completed / entered S4"
)

plt.tight_layout()
plt.show()
~~~

Trong biểu đồ thực tế, hãy đặt **n_entered** cạnh tỷ lệ, hoặc xuất bảng kèm theo; heatmap chỉ hiển thị tỷ lệ dễ làm người đọc quên **mẫu số G2=48** khác **G3=170**.

## 32. Bộ cảnh báo và ưu tiên điều tra

### 32.1. Alert phải có denominator và thời gian đủ trưởng thành

Ví dụ chính sách cảnh báo **giả định**, không áp làm SLA thật:

| Tín hiệu | Điều kiện minh họa | Phản ứng |
|---|---|---|
| Stage flow mismatch | S2 entrants khác S1 completed ngoài path rules | Chặn report, QA event/identity |
| Stage state mismatch | Entered ≠ completed+failed+pending | Chặn report |
| S4 waiting p90 | >24 giờ **ở completed** với n đủ | Điều tra queues/partner staffing |
| S4 pending age | Có pending >48 giờ | Triage case backlog, không tự đổi failed |
| G2 S4 conditional completion | Dưới baseline trong nhiều cohort đủ horizon | Kiểm asset/vendormix, reason codes |
| Invalid timestamp | Started trước entered hoặc closed trước started | Quarantine |
| Data watermark | Ingestion lag vượt contract | Báo “data incomplete”, không báo cải thiện |
| Quality guardrail | Hủy sau duyệt hoặc incidents tăng | Dừng/pause pilot theo policy |

Ngưỡng chỉ có ý nghĩa khi được **phê duyệt và thống nhất**. Cảnh báo p90 cần minimum sample size và ngăn nhiều alert trùng từ các nhóm chồng lấn. Với tỷ lệ nhỏ, nên có interval hoặc rule theo số đếm tối thiểu.

### 32.2. Ưu tiên dựa trên cả impact và khả năng can thiệp

Một khung đánh giá nội bộ:

\[
\mathrm{Priority}
\approx
\mathrm{AffectedVolume}
\times
\mathrm{BusinessImpactPerCase}
\times
\mathrm{EvidenceConfidence}
\times
\mathrm{Feasibility},
\]

đây là **heuristic khái niệm**, không phải công thức xác suất được hiệu chuẩn. Từng yếu tố cần định nghĩa và dữ liệu nguồn:

- **Affected volume**: số request thật, phân biệt failed/pending, không double count.
- **Business impact**: contribution trên booking hay customer outcome nếu đã xác định; không giả định mọi request đáng giá như nhau.
- **Evidence**: độ tin của timestamps, sample size, maturity, causal identification.
- **Feasibility**: quyền kiểm soát vendor, công sức triển khai, constraints và guardrails.

Không cho một nhóm n=48 luôn xếp ưu tiên cao chỉ vì tỷ lệ thấp; cũng không bỏ nhóm nhỏ có vấn đề nghiêm trọng liên quan an toàn/chất lượng.

### 32.3. Ghi owner và hành động xác minh

| Cơ hội điều tra | Owner chức năng giả định | Dữ liệu cần lấy | Quyết định sau xác minh |
|---|---|---|---|
| S2 nhiều failed/pending | Identity/Operations | Failure reasons, rework, documents | Chỉnh trải nghiệm/kiểm chứng hồ sơ |
| S4 queue wait p90 cao | Partner Operations | Vendor staffing, timestamps, queues | Phân tuyến/nhắc việc/pilot workflow |
| G2 S4 n=48, rate 70,83% | Supply/Analytics | Asset mix, vendor coverage, SLA | Kiểm nguyên nhân và công bằng dịch vụ |
| S3 remote p90 cao | Matching/Supply | Inventory, region, utilization | Kiểm availability và routing |
| Backlog pending quá 48h | On-call Operations | Pending owner, age, escalation | Triage tồn đọng theo policy |
| Cảnh báo downstream S5 | Payments/Operations | Arrival spike, payment failures | Bảo đảm cải tiến upstream không tạo nghẽn mới |

**Owner là người chịu trách nhiệm làm rõ và quyết định**, không phải người bị kết luận gây lỗi từ thống kê.

## 33. Quality assurance cho sự kiện vận hành

### 33.1. QA dữ liệu gốc

- `request_id` là định danh duy nhất của một yêu cầu, không dùng chung với `user_id`.
- Có `created_at` từ nguồn có thẩm quyền, timezone/UTC conversion rõ.
- Customer type và region được chốt tại thời điểm có ý nghĩa, không dùng thuộc tính “hiện tại” khi hồi tố.
- `stage_id` chuẩn hóa với `stage_definition_version`, không trộn “approve_pending” với “approved”.
- Mỗi episode có `entered_at`; completed/failed có `closed_at`, pending chưa có kết thúc.
- Timestamp không đi ngược thời gian; clock skew và event ingestion được theo dõi.
- Có event UUID/idempotency để dedupe retry, không xóa những attempt thật.
- Có `attempt_no` nếu rework và `transition_type` nếu skip.
- Lưu actor/vendor/process version khi được phép.
- Có `failure_reason` có chất lượng, không tự gán “khách từ chối” từ NULL.
- Có snapshot/watermark để tái dựng trạng thái tại ngày bất kỳ.

### 33.2. QA tổng hợp

- Một request có đúng **một trạng thái cuối** tại snapshot.
- Mỗi stage/group thỏa entered=completed+failed+pending.
- Trong mô hình tuyến tính, entrants step n+1 đúng bằng completed step n.
- Sum final statuses = total cohort request IDs.
- Không SUM tất cả stage entered rồi gọi là unique requests.
- Pending không được gộp vào failed hoặc completed.
- Đúng denominator khi báo conditional completion và end-to-end.
- Stage p90 tính trên loại thời gian đã nêu, không thay wait bằng elapsed.
- Pending age chỉ trên pending và không gọi final resolution duration.
- Có số mẫu cạnh p90 và tỷ lệ.
- Group rates được tổng hợp **trọng số theo entered**.
- Snapshot same as-of và pipeline version trong mọi chart.
- Nếu cohort có short follow-up, không dùng incomplete end-to-end rate làm eventual completion.
- Quality, safety, refund, cost và downstream capacity được đo cùng outcome.

### 33.3. Nếu số liệu trái nhau

Ví dụ S4 tổng vào 418 nhưng bốn nhóm cộng được 417:

1. Có request thiếu customer_type/region không?
2. Mapping group có thay đổi trong kỳ không?
3. Một request có hai episodes hoặc bị dedupe nhầm không?
4. S4 được khai báo trước/ sau một event không thống nhất không?
5. Có stage events đến trễ hoặc cập nhật hồi tố không?
6. Cohort filters ở bảng request và stage có khác nhau không?
7. Có nhóm “unknown” bị drop khỏi `GROUP BY`/pivot không?
8. Có timezone đổi lúc gán ngày không?

Không sửa bằng cách gán 1 request vào một nhóm thuận tiện cho tổng đẹp. **Báo lỗi coverage, tìm source và sửa theo contract**.

## 34. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| Cộng stage rows thành số khách | 500 thành 2.243 | Unique request_id |
| Không có stage state model | Pending bị xem failed | Entered/completed/failed/pending |
| Pending lâu được auto tính completed | Conversion giả | State transition bắt buộc |
| Đếm mọi stage events cả retry | Fanout request | Unique episode/attempt contract |
| Một request nhiều lần S2 được coi nhiều khách | Sai denominator | First-pass vs eventual success |
| S5 entered ít => S5 nghẽn nhất | Nhầm funnel với capacity | Arrivals/throughput/queue/service |
| Stage có failed nhiều nhất = wait cao nhất | Trộn loại nút thắt | Metric theo mục tiêu |
| Gộp failed+pending rồi gọi failed | Overstate mất cơ hội | Tách closed failure và open backlog |
| Dùng 366/377 làm end-to-end của 500 | Sai denominator | S5 completed / S1 entrants |
| Xem 34/48 là G2 end-to-end | Sai grain | 31/80 |
| Nhân stage rates với giả định độc lập | Sai logic khi có skip/rework | Flow consistency + path model |
| Trung bình 4 group rates để ra total | Không weighted | Sum completed/sum entered |
| Chỉ xem new vs returning mà bỏ region | Che tương tác | Bảng 2×2 và standardization |
| Có khác biệt remote => region gây ra | Confounding/supply mix | Kiểm asset/vendor/complexity |
| p90 completed cao = final outcome mọi request chậm | Censoring | Pending ages/survival |
| p90 completed thấp = đáp ứng SLA | Pending có thể còn nhiều | SLA horizon + toàn entrants |
| Lấy pending age làm completed wait | Time chưa kết thúc | Censor đúng |
| Lấy `closed_at-entered_at` làm active service | Trộn queue và work | started_at riêng |
| Dùng received_at làm occurred_at | Clock/ingestion lag | Event timestamp QA |
| Filter chỉ người đã hoàn tất để tính tỷ lệ hoàn tất | Tautology | Đếm tất cả entered |
| Không chốt as-of | Số lịch sử thay | Snapshot version |
| Cohort mới chưa đủ ngày so cohort cũ | Immature follow-up | Horizon matching |
| Dùng snapshot WIP với cohort throughput để áp Little | Không tương thích | Mean WIP, stable flow |
| Suy utilization từ completed/entered | Không phải capacity metric | Staff/service capacity |
| “Sửa S4” không đo S5 | Dồn nghẽn xuống dưới | Downstream guardrails |
| Tối ưu rate bằng giảm kiểm soát an toàn | Rủi ro chất lượng | Safety/compliance guardrails |
| Lọc A/B theo completed sau assignment | Post-treatment selection | ITT theo assigned entrants |
| Đặt ngưỡng cảnh báo sau khi thấy lỗi | Metric gaming | Threshold/version trước |
| Nhìn % mà thiếu số mẫu | Nhóm nhỏ quá biến động | n cùng CI nếu phù hợp |
| Lấy 500 requests như 500 users độc lập | Correlation | Cluster theo user/vendor |
| Gọi mô phỏng thành KPI công ty | Sai nguồn | Ghi rõ fictional case |
| Không kiểm failure reason | Điều tra không có chứng cứ | Reason taxonomy & audit |

## 35. Bài tập thực hành

### Đề bài

Dùng **bộ 500 requests, 5 stages, 4 nhóm và timestamps mô phỏng** ở mục 6–13. Trường hợp Little's law, ví dụ mix A/B và pilot +5 S4 là **các tình huống riêng**, không cộng vào 500 requests đã quan sát. Khi tính tỷ lệ, hãy ghi rõ **mẫu số** và trạng thái; khi tính thời gian, ghi rõ **giờ**, **mẫu completed hay pending**, và **as-of**.

1. Nêu ít nhất ba định nghĩa khác nhau của bottleneck trong vận hành.
2. Khóa grain của bảng requests và stage_episodes; vì sao 2.243 episodes khác 500 requests?
3. Nêu năm công đoạn S1–S5 của quy trình mô phỏng.
4. Phân biệt entered, completed, failed và pending của một stage.
5. Viết hai bất biến flow của mô hình tuyến tính không retry/skip.
6. Một request failed ở S3 có được đưa vào entrants của S4 không?
7. Khi một episode còn pending, có thể lấy `as_of-entered_at` làm completed duration không?
8. Tính tổng entrants, completions, failed, pending ở S1.
9. Tính completion conditional và noncompleted count của S2.
10. Tính completed/entered của S3, làm tròn hai chữ số sau dấu phẩy.
11. Tính S4 completed/entered, failed/entered và pending/entered.
12. Tính S5 completed/entered, phân biệt với end-to-end.
13. Đối soát số lượt stage episodes của toàn bộ cohort.
14. Tính số request kết thúc completed/failed/pending và tổng cohort.
15. Tính end-to-end completion rate của toàn cohort.
16. Chứng minh tích các tỷ lệ completed/entered của năm bước bằng 366/500 trong case.
17. Tính end-to-end rates của G1, G2, G3, G4.
18. Tính số terminal failed/pending của G2.
19. Vì sao G2 S4 34/48 không phải tỷ lệ hoàn tất toàn hành trình của G2?
20. Tính số request chưa completed ở S2 và S4 tại snapshot.
21. Nếu xếp theo **số không completed**, stage nào nhiều nhất: S2 hay S4?
22. Nếu xếp theo **tỷ lệ completed/entered**, stage nào thấp hơn: S2 hay S4?
23. Tính S4 conditional completion và fail rate của G2.
24. Tính S4 conditional completion của G3.
25. Gộp theo `customer_type`, tính S4 completion của new và returning.
26. Gộp theo `region`, tính S4 completion của urban và remote.
27. Vì sao không lấy trung bình đơn giản bốn tỷ lệ S4 theo nhóm?
28. Tính tổng end-to-end completion của new và returning, dùng mẫu số đúng.
29. Tính tổng end-to-end completion của urban và remote.
30. Định nghĩa queue wait, active service và elapsed time với timestamps.
31. Từ bảng giả định, p90 wait completed-only của S1–S5 là bao nhiêu?
32. Theo p90 wait completed-only và ngưỡng mô phỏng từng stage, bước nào không đạt?
33. S4 có bao nhiêu completed từng chờ >24 giờ? Tỷ lệ trên **completed S4** là bao nhiêu?
34. G2 S4 có median và p90 wait bao nhiêu giờ; cỡ mẫu bao nhiêu?
35. Vì sao completed-only p90 của nhóm nhiều pending có thể gây hiểu lầm?
36. Vì sao S2/G2 và S3/G2 cần kiểm dù p90 tổng các bước thấp hơn ngưỡng mô phỏng?
37. Số pending theo từng stage là gì? S4 chiếm bao nhiêu pending?
38. Tại sao backlog của cohort tại snapshot không bằng toàn bộ WIP công ty?
39. Với 40 completions/ngày và mean time in system 1,5 ngày ổn định, Little's law cho mean WIP bao nhiêu?
40. Vì sao không áp Little's law trực tiếp bằng 13 pending S4 / 377 completions cohort?
41. Trong ví dụ mix riêng, tỷ lệ tổng kỳ A và kỳ B khác nhau thế nào dù từng group rate không đổi?
42. Nếu cùng user có ba request, dùng request_id hay user_id để tính unique requests và unit cluster thống kê?
43. Một request đi qua S2 hai lần do rework, cần khóa nào và phân biệt metric nào?
44. Nếu returning được skip S2 theo policy khác trong sản phẩm thật, điều chỉnh mẫu số ra sao?
45. Nêu ít nhất sáu data QA assertions trước khi xuất dashboard vận hành.
46. Nếu `service_started_at < entered_at`, cần xử lý thế nào?
47. Nếu thiếu region của một request S4, vì sao tổng theo nhóm có thể không bằng tổng stage?
48. Với pilot giả định nâng G2 S4 completed từ 34 lên 39/48, tính completion rate mới.
49. Với giả định downstream giữ 31/34, tính số S5 completions kỳ vọng tăng và end-to-end rate kỳ vọng toàn 500.
50. Vì sao không dùng dự báo câu 49 để tuyên bố pilot tạo thêm 4–5 booking?
51. Nêu một thiết kế thử nghiệm đo tác động cải tiến S4 gồm unit, primary outcome, horizon và guardrails.
52. Tại sao chỉ so thời gian chờ của những yêu cầu **đã completed** trong treatment và control dễ sai?
53. Nêu ba nguyên nhân có thể gây chậm S4 ngoài việc thiếu nhân sự.
54. Nêu ba yếu tố confounding cần kiểm trước khi nói vùng remote là nguyên nhân.
55. Viết memo 7–9 câu nêu số tổng, hai loại bottleneck, nhóm chịu ảnh hưởng, giới hạn và hướng điều tra.

## 36. Gợi ý tự đối chiếu và đáp án

Đây là đáp án cho **bộ dữ liệu học tập giả định**, không phải đo lường hay đánh giá thực tế của doanh nghiệp.

1. **Bottleneck throughput** giới hạn công suất/dòng hoàn tất; **bottleneck thời gian chờ** có queue/p90 cao; **điểm rò rỉ funnel** có failed/pending hoặc conditional completion thấp; **nhóm bị ảnh hưởng** có vấn đề tập trung theo segment.
2. Requests ở `request_id`; episodes ở `(request_id,stage_id,attempt_no)`. 500 yêu cầu có thể qua tối đa 5 stages; tổng **2.243 episodes** là số **lượt qua công đoạn**, không phải unique requests.
3. S1 tiếp nhận, S2 xác minh, S3 ghép thiết bị, S4 đối tác duyệt, S5 thanh toán và xác nhận bàn giao.
4. Entered là đã vào stage; completed là qua stage; failed là dừng thất bại; pending là chưa giải quyết tại snapshot. Một episode vào stage mang đúng **một trạng thái cuối** tại snapshot.
5. \(E_s=C_s+F_s+P_s\); trong pipeline tuyến tính không skip/rework, \(E_{s+1}=C_s\).
6. **Không**. Failed ở S3 là terminal trong mô hình, nên không vào S4; chỉ completed S3 mới tới S4.
7. **Không.** Đó là **tuổi pending ở thời điểm chốt**, không phải duration hoàn tất. Cần xử lý censoring.
8. S1: entered **500**, completed **495**, failed **5**, pending **0**.
9. S2: entered **495**, completed **453**, failed **31**, pending **11**. Completion \(453/495≈\boxed{91,52\%}\); chưa completed **42**.
10. S3: \(418/453≈\boxed{92,27\%}\).
11. S4: \(377/418≈\boxed{90,19\%}\); failed \(28/418≈\boxed{6,70\%}\); pending \(13/418≈\boxed{3,11\%}\).
12. S5 conditional \(366/377≈\boxed{97,08\%}\). End-to-end là \(366/500=\boxed{73,20\%}\), khác denominator.
13. \(500+495+453+418+377=\boxed{2.243}\) episode rows, với mô hình một episode/stage/request.
14. Final completed **366**, failed **95**, pending **39**; \(366+95+39=\boxed{500}\).
15. \(366/500=\boxed{73,20\%}\) completed tại snapshot.
16. \((495/500)(453/495)(418/453)(377/418)(366/377)=366/500\) do tử/mẫu trung gian triệt tiêu; không cần giả định xác suất các stage độc lập.
17. G1 \(80/120=\boxed{66,67\%}\), G2 \(31/80=\boxed{38,75\%}\), G3 \(164/180≈\boxed{91,11\%}\), G4 \(91/120≈\boxed{75,83\%}\).
18. G2 failed **37**, pending **12** trên 80 requests. 31+37+12=80.
19. 34/48 chỉ là **S4 completed trên số đã tới S4**. Toàn hành trình là **31/80**.
20. S2 failed+pending = **31+11=42**; S4 = **28+13=41**.
21. **S2** có 42 chưa completed, so S4 có 41.
22. **S4** conditional completion 90,19% thấp hơn S2 91,52%.
23. G2 S4 completed \(34/48≈\boxed{70,83\%}\), failed \(11/48≈\boxed{22,92\%}\); pending 3/48=6,25%.
24. G3 S4 \(166/170≈\boxed{97,65\%}\).
25. New S4 \((83+34)/(92+48)=117/140≈\boxed{83,57\%}\); returning \(260/278≈\boxed{93,53\%}\).
26. Urban S4 \(249/262≈\boxed{95,04\%}\); remote \(128/156≈\boxed{82,05\%}\).
27. Bốn nhóm có **khác số entrants** (92,48,170,108); tỷ lệ tổng =\(\sum completed/\sum entered\), không phải average rate có trọng số bằng nhau.
28. New end-to-end \((80+31)/(120+80)=111/200=\boxed{55,50\%}\); returning \((164+91)/(180+120)=255/300=\boxed{85,00\%}\).
29. Urban \((80+164)/(120+180)=244/300≈\boxed{81,33\%}\); remote \((31+91)/(80+120)=122/200=\boxed{61,00\%}\).
30. Wait = service_started−entered; service = closed−service_started; elapsed = closed−entered = wait+service, trên resolved episodes. Pending chỉ biết age as-of−entered.
31. Completed-only p90 wait: **S1 2,5 giờ; S2 16 giờ; S3 32,3 giờ; S4 64 giờ; S5 4 giờ**.
32. So ngưỡng minh họa S1 4, S2 24, S3 36, S4 24, S5 6, **chỉ S4 không đạt** xét p90 completed-only **toàn bộ**.
33. S4 có **196 completed** chờ >24 giờ, trên 377 completed: \(196/377≈\boxed{51,99\%}\). Không tự gọi đó là violation rate trên mọi 418 entrants.
34. G2 S4 có **34 completed**, median **70 giờ**, p90 **97 giờ**, đều completed-only.
35. Các hồ sơ khó có thể còn pending hoặc failed và không nằm trong completed durations; p90 của những case completed có thể lệch so với thời gian tất cả entrants, chưa biết final latency của pending.
36. **G2 S2 p90 27 giờ >24**, **G2 S3 p90 48 giờ >36**, dù p90 tổng tương ứng 16 và 32,3. Vấn đề tập trung theo segment bị trung bình tổng che.
37. Pending **S1=0, S2=11, S3=11, S4=13, S5=4**; tổng **39**; S4 có **13/39≈33,33%** pending của cohort.
38. Cohort chỉ gồm requests tạo 03–05/11; toàn queue snapshot có thể còn các yêu cầu từ tháng 10 hoặc nguồn khác, nên cohort backlog **không phải WIP hệ thống**.
39. \(L=\lambda W=40×1,5=\boxed{60\text{ yêu cầu WIP trung bình}}\), với các giả định flow ổn định và cùng hệ thống.
40. 13 là **snapshot pending của một cohort**, 377 là **completed trong stage của cùng cohort qua nhiều ngày**, không phải throughput steady-state theo ngày; không cùng unit/time basis.
41. Kỳ A **93,3%**, kỳ B **82,7%** dù rates mỗi nhóm không đổi; mix chuyển sang nhóm có baseline thấp. Không cộng hai kỳ giả định vào 500.
42. Dùng `request_id` để đếm **unique requests**; nếu ba requests thuộc một user, khi ước lượng uncertainty có thể cần cluster theo `user_id`, không coi cả ba hoàn toàn độc lập.
43. Dùng `(request_id,stage_id,attempt_no)` hoặc episode_id; phân biệt **first-pass completion**, **eventual completion**, rework count và elapsed tổng có policy rõ.
44. Dùng **eligible entrants theo path rule**; skip là trạng thái riêng, không gộp thành failed. Muốn so new/returning phải công bố path comparability và mẫu số.
45. Ví dụ request unique, stage episode unique theo attempt, timestamps monotonic, status hợp lệ, as-of consistent, entered=completed+failed+pending, next entrants=prior completed nếu tuyến tính, final statuses=cohort total, known group coverage, no missing clocks, ingestion watermark, retry dedup.
46. Quarantine/kiểm event ordering, timezone, source clock skew và ingestion; **không tự lấy absolute time difference** hoặc âm thầm sửa thành 0.
47. Khi groupby hai dimension, request thiếu region có thể bị drop khỏi các nhóm trong pivot; phải kiểm missing/unknown coverage và group sums, không gán nhóm tùy tiện.
48. \(39/48=\boxed{81,25\%}\), tăng từ 34/48=70,83% nếu năm case chuyển sang completed theo giả định.
49. Kỳ vọng thêm \(5×31/34≈\boxed{4,56}\) S5 completions; tổng kỳ vọng ≈370,56/500≈\(\boxed{74,11\%}\), tăng ≈0,91 pp từ 73,20%. **Kỳ vọng không phải số người nguyên quan sát được**.
50. Các case được “cứu” có thể khó hơn trước, S5 có thể bị nghẽn, cần thêm chi phí và có tradeoff quality; không có randomization/counterfactual, nên đây chỉ là kịch bản nhạy cảm giả định.
51. Ví dụ randomize S4 eligible entrants hoặc vendor clusters; treatment nhận hồ sơ chuẩn hóa, control quy trình hiện tại; primary completed trong **72 giờ trên tất cả assigned entrants**, ITT; guardrails fraud/quality, hủy sau duyệt, cost, S5 backlog và impacts các nhóm.
52. Completed là **kết quả sau treatment**; nếu treatment giúp hoàn tất thêm các case khó/chậm, composition của completed thay đổi và p90 có thể tăng dù treatment hiệu quả. Dùng outcome trên tất cả assigned entrants và xử lý censoring.
53. Có thể là **đối tác chưa phản hồi**, **không sẵn nguồn cung**, **thời gian ca trực/giờ hoạt động**, **thiếu tài liệu** hoặc **fraud/quality hold**; cần reason/event evidence.
54. Asset type/mix, supply density, vendor SLA/capacity, booking value, loại khách, thời điểm trong ngày/tuần, mức độ khó hồ sơ, seasonality và selection qua stages trước.
55. Ví dụ: “Trong cohort giả định **500 yêu cầu**, tại snapshot có **366 hoàn tất, 95 thất bại, 39 chờ**, end-to-end completed **73,20%**. S2 có **42** chưa qua bước (31 failed, 11 pending), nhiều nhất về số lượng trong một stage. S4 có conditional completion thấp nhất **377/418=90,19%** và p90 chờ của completed **64 giờ**. Riêng nhóm **new×remote** tới S4 có **34/48=70,83% completed**, **11 failed**, **3 pending**, với p90 completed-only **97 giờ** trên n=34. Đây là tín hiệu cần điều tra, không chứng minh khu vực là nguyên nhân. Cần kiểm nguồn cung, vendor/shift, failure reasons, độ trưởng thành của pending và quality guardrails. Chỉ sau khi QA dữ liệu, nên pilot cải tiến S4 có đối chứng/ITT và đo cả S5, không chỉ p90 của completed. Không gọi con số mô phỏng là KPI thực tế.”

## 37. Checklist trước khi kết luận nút thắt

### 37.1. Cohort và sự kiện

- [ ] Đã định nghĩa rõ **yêu cầu, user, booking và stage episode** khác grain.
- [ ] Có `request_id`, stage ID, attempt/version cho rework nếu cần.
- [ ] Stage được định nghĩa bằng **sự kiện nghiệp vụ có thẩm quyền**, không bằng page views.
- [ ] Customer type/region được gắn ở thời điểm đúng, không dùng thông tin sau outcome.
- [ ] Cohort entry period và timezone/cutoff rõ ràng.
- [ ] Snapshot/as-of cố định, có kiểm ingestion/backfill và trạng thái closed.
- [ ] Không so cohort mới chưa đủ follow-up với cohort cũ đủ thời gian.
- [ ] Mỗi episode có trạng thái completed/failed/pending rõ tại snapshot.
- [ ] Pending không bị chuyển thành failure vì đã chờ lâu.
- [ ] Với skip/rework, có path/attempt logic riêng; không ép tuyến tính sai.
- [ ] Kiểm unique keys, retries, invalid event ordering và missing group mapping.
- [ ] Xác nhận mọi bước bắt buộc/không bắt buộc theo phiên bản quy trình.

### 37.2. Chỉ số và đối soát

- [ ] Mọi stage/group thỏa `entered=completed+failed+pending`.
- [ ] Trong path tuyến tính, `next entered=prior completed`.
- [ ] Toàn cohort thỏa `final_completed+final_failed+final_pending=500` (với case mô phỏng).
- [ ] Không SUM 2.243 episodes thành 2.243 unique requests.
- [ ] Completion stage có mẫu số **entrants đúng stage**.
- [ ] End-to-end completion có mẫu số **cohort đầu quy trình**.
- [ ] Group rates được tổng hợp trọng số đúng theo entrants, không average đơn giản.
- [ ] Failed và pending được báo riêng, cả count lẫn rate.
- [ ] Time dùng `occurred_at` đáng tin; không dùng ingestion timestamp tùy tiện.
- [ ] Đã tách queue waiting, active service và total elapsed.
- [ ] Completed-only p90 được ghi **mẫu completed và quantile method**.
- [ ] Pending có tuổi backlog riêng, không gộp vào completed duration.
- [ ] p90 stage có số mẫu và kiểm tail/uncertainty.
- [ ] Với SLA toàn entrants, đã định nghĩa horizon và cách xử lý pending/failed.
- [ ] Có pending age, backlog counts và stage-level guardrails.
- [ ] Daily arrivals/throughput/WIP không bị trộn cohort-snapshot với period-flow.
- [ ] Little's law chỉ dùng khi period/rate/steady-state đủ phù hợp.
- [ ] Có stage-level flow integrity và audit nguồn.

### 37.3. Phân nhóm và giải thích

- [ ] Có bảng kết hợp **customer_type × region**, không chỉ mỗi dimension riêng.
- [ ] Đã kiểm thay đổi mix và nguy cơ Simpson's paradox.
- [ ] Có số entrants của từng nhóm cạnh mọi tỷ lệ.
- [ ] Nhóm nhỏ có cảnh báo uncertainty, không overclaim.
- [ ] Không quy chênh giữa nhóm cho region/customer type khi chưa kiểm confounding.
- [ ] Có thông tin asset mix, vendor, shift, failure reasons nếu muốn giải thích.
- [ ] Không dùng nhãn nhóm để đánh giá phẩm chất hoặc hạn chế dịch vụ của cá nhân.
- [ ] Có kiểm tính công bằng và quyền riêng tư theo dữ liệu được phép.
- [ ] Phân biệt **bottleneck time**, **funnel loss** và **throughput capacity**.
- [ ] Không coi stage ít entrants nhất là bottleneck chỉ vì nằm cuối quy trình.
- [ ] Không đánh đồng số failed với số pending.
- [ ] Biết một cải tiến upstream có thể dồn nghẽn tới downstream.
- [ ] Nếu can thiệp, đo cả conversion, duration, cost và chất lượng.
- [ ] Nếu nói tác động, có experimental/quasi-experimental design và giả định rõ.
- [ ] Không condition outcome primary trên completed sau randomization.
- [ ] Có owner, action log, threshold và thời điểm đánh giá.
- [ ] Mọi số liệu mô phỏng đều được ghi là dữ liệu học tập, không phải KPI thật.

## 38. Tổng kết kiến thức

Một quy trình cần được phân tích bằng **ít nhất ba lớp thông tin song song**:

1. **Flow state:** mỗi request đã vào bước nào, completed/failed/pending ra sao và có qua bước kế không?
2. **Time and capacity:** thời gian chờ/tác nghiệp, p90, backlog tuổi, arrival/throughput và năng lực xử lý được đo đúng kỳ.
3. **Group interactions:** chỉ số khác nhau theo loại khách, vùng, nguồn cung, đối tác và các yếu tố liên quan như thế nào?

Trên **500 yêu cầu mô phỏng**, có **366 completed, 95 failed, 39 pending** tại mốc chốt. **S2 có 42 yêu cầu chưa qua bước**, nhưng **S4 có completed-only p90 chờ 64 giờ, completion conditional thấp nhất 90,19%**, và riêng **khách mới ngoại thành tới S4** có **34/48 completed, p90 chờ 97 giờ**. Các số này giúp **ưu tiên kiểm tra** S4 và S2 theo đúng loại vấn đề, **không xác định nguyên nhân nhân quả**.

**Ghi nhớ cuối bài:** đừng gọi một công đoạn là “nút thắt” khi chưa nói rõ đang tối ưu **throughput, thời gian chờ, tỷ lệ thất bại, backlog hay trải nghiệm của nhóm nào**. Hãy khóa cohort và snapshot, đối soát trạng thái, so đúng denominator, tách pending khỏi failed, kiểm phần đuôi thời gian và xem bảng phân nhóm với cỡ mẫu. Khi đã có dữ liệu đủ tin cậy, mới kiểm giả thuyết về capacity/quy trình và đánh giá cải tiến bằng outcome cùng guardrails — thay vì chỉ tối ưu một tỷ lệ đẹp trên dashboard.
