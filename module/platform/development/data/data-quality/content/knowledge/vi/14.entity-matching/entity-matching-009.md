# Đánh giá độ chính xác và độ bao phủ của kết quả đối sánh

## Mục tiêu học tập

Trong chương **Đối sánh thực thể** của module **DATA_QUALITY**, mục tiêu không đơn thuần là tìm các chuỗi gần giống nhau. Hệ thống cần xác định các bản ghi từ CRM, website, ứng dụng, đối tác hoặc kho dữ liệu có đang nói về **cùng một khách hàng, sản phẩm, doanh nghiệp hay giao dịch** hay không. Một cặp ghép nhầm có thể hợp nhất hai người khác nhau, trong khi một cặp bị bỏ sót có thể tạo hai hồ sơ cho một người.

Sau khi tạo kết quả entity matching, câu hỏi quan trọng là: **Có bao nhiêu cặp được nối là đúng? Bao nhiêu quan hệ đúng bị bỏ sót? Bao nhiêu bản ghi và thực thể kỳ vọng thực sự được xem xét?** Một tỷ lệ đúng cao trên các cặp đã ghép **chưa chứng minh** hệ thống tìm được đầy đủ thực thể hoặc không có lỗi ghép cụm.

Bài này đặt việc đánh giá entity matching trong phạm vi **DATA_QUALITY**: kiểm soát **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** thay vì chỉ kiểm tra định dạng; dùng data profiling, tập nhãn tham chiếu, thiết kế quy tắc/chỉ số, phát hiện bất thường, xử lý bản ghi lỗi và giám sát pipeline bằng **PostgreSQL và Java 17**.

Sau bài học, người học có thể:

1. Phân biệt **độ chính xác của cặp ghép (precision)**, **khả năng tìm đủ cặp đúng (recall)** và **F1**, không đánh đồng chúng với accuracy trên mọi cặp có thể có.
2. Phân biệt **candidate recall của blocking**, **recall sau chấm điểm**, **độ bao phủ quyết định**, **độ bao phủ bản ghi** và **độ bao phủ thực thể**.
3. Giải thích **false positive/false merge**, **false negative/false split**, vùng **REVIEW/UNKNOWN** và hậu quả khi nối các cặp thành cụm bắc cầu.
4. Thiết kế tập tham chiếu (gold labels), tập đủ điều kiện, tử số/mẫu số và quy tắc chốt phiên bản để đánh giá công bằng.
5. Dùng **PostgreSQL** tính chỉ số trên bộ dữ liệu giả lập 12 bản ghi, 8 cặp ứng viên và hai kiểu đầu ra: **cặp MATCH trực tiếp** và **cụm đã hợp nhất**.
6. Dùng **Java 17** tái hiện cùng phép đo, tính phần trăm an toàn và kiểm tra tính đúng đắn của các số đếm.
7. Đề xuất ngưỡng ghép, manual review, cảnh báo drift, bảo vệ dữ liệu nhạy cảm và quy trình sửa lỗi có thể kiểm toán.

> **Nguyên tắc trọng tâm:** **Precision trả lời “những gì đã ghép có đúng không?”, recall trả lời “những gì lẽ ra phải ghép đã tìm được bao nhiêu?”, coverage trả lời “ta đã xét và xử lý được phần nào của tập dữ liệu kỳ vọng?”.** Đây là những phép đo khác nhau.

## 1. Xác định đúng đơn vị đánh giá

### 1.1. Bản ghi, cặp và cụm

Ba đơn vị thường gặp:

| Đơn vị | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|
| **Record** | R01 là hồ sơ khách hàng tại CRM | Hồ sơ này có thuộc tập kỳ vọng và đã được xem xét không? |
| **Pair** | (R01, R02) | Hai bản ghi có cùng thực thể thật không? |
| **Entity cluster** | {R01, R02, R03} | Nhóm bản ghi đã hợp nhất có đúng là cùng một thực thể không? |

Một bản ghi có thể có nhiều biểu diễn ở các nguồn. Nếu ba dòng R01, R02, R03 nói về cùng một khách hàng, số **cặp đúng** là:

~~~text
(R01,R02), (R01,R03), (R02,R03)

Số cặp đúng = C(3,2) = 3
~~~

Nếu đánh giá **cặp**, một thực thể có 20 bản ghi đóng góp tới 190 cặp dương tính. Nếu đánh giá **thực thể**, nó chỉ là **một** thực thể. Không nên lấy một tỷ lệ pairwise rồi đổi tên thành “tỷ lệ khách hàng đối sánh đúng”.

### 1.2. Khóa và tập phạm vi

Trước khi đo, phải xác nhận:

- **record_id** xác định duy nhất một **bản ghi nguồn** trong scope và snapshot đang xét.
- **gold_entity_id** là **ID thẩm quyền dùng để đánh giá**; không được tạo bằng chính thuật toán đang được kiểm thử.
- Hai đầu cặp đều thuộc cùng phạm vi hợp lệ: tenant, khu vực, loại entity, thời điểm hiệu lực, quyền và chính sách matching.
- Nếu thực thể thay đổi theo thời gian (đổi tên, chia tách công ty, tái cấp ID), quan hệ “cùng thực thể” phải có **time semantics**.
- Không dùng cặp (A, B) và (B, A) như hai quan sát khác nhau. Với quan hệ đối sánh đối xứng, phải có **thứ tự khóa chuẩn** và kiểm soát trùng cặp.
- Một cặp được gán MATCH phải có **bằng chứng có thể truy vết**, ví dụ score, rule_id, model_version và nguồn dữ liệu liên quan.

Trong bài dùng **record_id dạng R01 … R12**, và luôn giữ **left_id nhỏ hơn right_id** theo thứ tự từ điển để có một hàng cho mỗi cặp.

### 1.3. Không phải mọi chuỗi giống nhau đều là một thực thể

Ví dụ hai khách hàng cùng tên **Nguyễn Văn An** nhưng có mã định danh đã xác minh khác nhau. Việc bỏ dấu, lowercase và so độ giống tên có thể đưa họ vào cùng nhóm **ứng viên**. Nhưng chỉ vì tên giống nhau không có nghĩa họ cùng người.

Ngược lại, cùng một khách hàng có thể dùng tên viết tắt, địa chỉ mới hoặc hai số điện thoại khác nhau. Nếu quy tắc yêu cầu tên giống tuyệt đối, hệ thống sẽ bỏ sót quan hệ đúng.

Vì vậy, **accuracy của kết quả matching** cần dựa vào **bằng chứng độc lập về danh tính**, không chỉ dựa vào mức giống chuỗi hoặc sự hợp lệ của các thuộc tính.

## 2. Confusion matrix cho đối sánh từng cặp

Một cặp chỉ được gọi là **thật sự trùng thực thể** khi tập tham chiếu đã xác nhận hai record_id có cùng gold_entity_id.

| Sự thật đối chiếu | Dự đoán MATCH | Dự đoán NON_MATCH |
|---|---|---|
| **Cùng thực thể** | **TP** – ghép đúng | **FN** – bỏ sót cặp đúng |
| **Khác thực thể** | **FP** – ghép nhầm | **TN** – không ghép đúng |

Trong hệ thống có nhãn **REVIEW**, kết quả chưa được quyết định tự động. REVIEW cần được **đếm riêng**, không được âm thầm coi là TN hoặc loại khỏi mọi chỉ số.

Khi đánh giá đầu ra MATCH đang được thực thi tại thời điểm chốt, các cặp dương tính thật **chưa được MATCH** (vì bị chặn ở blocking, bị từ chối hoặc đang REVIEW) vẫn là **chưa được thu hồi** trong phép tính **end-to-end recall**. Tuy nhiên, nguyên nhân các nhóm FN phải được phân tách để sửa đúng stage.

### 2.1. Các chỉ số cặp quan trọng

Đặt P là số **true positive**, F là **false positive**, N là **false negative** trong phần công thức:

\[
\text{Precision} = \frac{TP}{TP+FP}
\]

\[
\text{Recall} = \frac{TP}{TP+FN}
\]

\[
F_1 = \frac{2TP}{2TP+FP+FN}
    = \frac{2\cdot\text{Precision}\cdot\text{Recall}}
           {\text{Precision}+\text{Recall}}
\]

- **Precision cao**: phần lớn các cặp đã ghép đúng, nhưng có thể bỏ sót nhiều bản ghi.
- **Recall cao**: tìm được phần lớn cặp đúng, nhưng có thể nối nhầm nhiều cặp khác thực thể.
- **F1** cân bằng precision/recall trong một con số, nhưng **không thể thay thế** việc quan sát FP và FN có tác động khác nhau.

Nếu **TP+FP = 0**, precision **không được xác định (N/A)**; không tự coi 100% chỉ vì chưa có cặp nào được ghép. Nếu tập nhãn chuẩn **không có cặp dương tính**, recall là **N/A**, không tự gán 100%.

### 2.2. Vì sao accuracy trên tất cả cặp dễ gây hiểu lầm?

Với 10.000 bản ghi, có gần **50 triệu cặp khả dĩ**. Số cặp cùng thực thể có thể rất nhỏ so với số cặp khác thực thể. Một hệ thống luôn trả **NON_MATCH** sẽ có rất nhiều TN và có thể đạt accuracy toàn cặp cực cao, trong khi **recall = 0**.

Do đó, khi phân tích entity matching hiếm-dương-tính:

- Đừng lấy **(TP + TN) / tất cả cặp** làm chỉ số duy nhất.
- Ưu tiên **precision, recall, F1** và số lượng FP/FN thật.
- Khi cần đánh giá toàn bộ vũ trụ cặp, phải xác định tập âm tính và cơ chế chọn mẫu đủ đại diện.
- Với quyết định ghép tài khoản, một **FP có thể gây hậu quả lớn hơn nhiều FN**; cần báo riêng **false merge cost** và áp chính sách ngưỡng phù hợp.

### 2.3. Phân biệt false merge và false split

- **False merge:** ghép hai thực thể khác nhau thành một. Ví dụ đơn hàng của hai người bị hợp nhất hồ sơ, tạo nguy cơ lộ dữ liệu hoặc sai giao dịch.
- **False split:** cùng thực thể bị chia thành nhiều hồ sơ. Ví dụ một khách hàng nhận hai email hoặc có số liệu mua hàng bị tách ở hai hệ thống.

Ở mức cặp, false merge tương ứng với **FP**, false split tương ứng **FN**. Nhưng sau khi hợp cụm, **một FP cạnh** có thể tạo ra **nhiều FP suy ra** vì liên kết bắc cầu. Không nên dùng nguyên số cặp MATCH trực tiếp để thay cho chất lượng của cụm cuối cùng.

## 3. Mỗi giai đoạn có một “độ bao phủ” khác nhau

Quy trình thường gồm:

~~~mermaid
flowchart LR
    A["Tập record kỳ vọng<br/>từ registry/manifest"] --> B["Kiểm tra nguồn và chuẩn hóa"]
    B --> C["Blocking / tạo candidate pairs"]
    C --> D["Scoring + ngưỡng quyết định"]
    D --> E["MATCH / NON_MATCH / REVIEW"]
    E --> F["Ghép cụm / hợp nhất thực thể"]
    F --> G["Kiểm định và công bố"]
    A -. "Source coverage" .-> C
    C -. "Candidate recall" .-> D
    E -. "Pairwise precision/recall" .-> G
    F -. "Cluster precision/recall" .-> G
~~~

### 3.1. Candidate recall: blocking có đưa đủ cặp đúng vào vòng đánh giá?

Nếu tập nhãn chuẩn có **G** cặp cùng thực thể, và blocking đưa **C_true** cặp trong số đó vào tập ứng viên:

\[
\text{Candidate recall} = \frac{C_{\text{true}}}{G}
\]

Đây là phép đo chất lượng của **bước tạo ứng viên**, không phải precision của model. Một cặp đúng không xuất hiện trong candidate set thì **model chấm điểm cặp trực tiếp** không có cơ hội MATCH cặp đó. Tuy nhiên thuật toán **nối cụm bắc cầu** có thể suy ra quan hệ giữa hai bản ghi qua các cạnh khác; không lấy candidate recall làm giới hạn tuyệt đối cho mọi metric cụm.

### 3.2. Recall trong số ứng viên và recall đầu cuối

\[
\text{Candidate-stage recovery} =
  \frac{\text{TP trực tiếp trong candidates}}
       {\text{Cặp thật trong candidates}}
\]

\[
\text{End-to-end direct-pair recall} =
  \frac{\text{TP trực tiếp}}
       {\text{Tất cả cặp thật thuộc scope}}
\]

Hai tỷ lệ này trả lời hai câu hỏi khác nhau. Chỉ đo recall trên những ứng viên mà blocking đã tạo sẽ **che giấu FN bị mất ở blocking**.

### 3.3. Decision coverage: hệ thống đã đưa ra quyết định bao nhiêu ứng viên?

\[
\text{Decision coverage} =
\frac{\#MATCH+\#NON\_MATCH}
     {\#MATCH+\#NON\_MATCH+\#REVIEW}
\]

REVIEW là cặp cần con người kiểm tra hoặc hệ thống khác bổ sung bằng chứng. Một hệ thống **tăng decision coverage bằng cách tự MATCH tất cả** có thể tăng FP; decision coverage cao **không chứng minh** ghép đúng.

Nếu chưa đủ dữ liệu để chấm điểm, cần thêm trạng thái **UNKNOWN_INPUT/UNSCORED** vào mẫu số ứng viên kỳ vọng, không chỉ đếm những cặp đã có score.

### 3.4. Record participation và entity coverage

Các tỷ lệ khác cũng hữu ích:

| Metric | Tử số | Mẫu số | Điều không được kết luận |
|---|---|---|---|
| **Candidate record participation** | Record xuất hiện trong ≥1 candidate pair | Mọi record kỳ vọng | Không có candidate không đồng nghĩa sai nếu record là singleton |
| **Matched record participation** | Record là đầu mút của ≥1 cặp MATCH | Mọi record kỳ vọng | Record tham gia MATCH vẫn có thể bị ghép nhầm |
| **Gold-matchable entity coverage** | Nhóm thực thể có ≥2 record mà ít nhất một cặp trực tiếp được MATCH đúng | Các gold entity có ≥2 record | Chạm được một cặp đúng chưa chứng minh cả cluster đã đúng |
| **Source/scope coverage** | Record từ các nguồn/phân vùng kỳ vọng đã xuất hiện | Registry/manifest kỳ vọng | Không xác minh độ chính xác đối sánh |
| **Resolved review coverage** | Cặp REVIEW đã có quyết định đã thẩm định | Cặp REVIEW phải xử lý | Không chứng minh toàn bộ kết quả MATCH chính xác |

**Không đưa singleton vào mẫu số “có cặp đúng cần tìm”** rồi gọi mọi singleton chưa được ghép là FN. Singleton có thể **đúng là không cần liên kết**. Nhưng vẫn giữ singleton trong metric **source/record coverage** khi cần xác nhận toàn bộ nguồn đã đi qua pipeline.

### 3.5. Khả năng đánh giá cũng có coverage

Trong production, không phải mọi record đều có **gold_entity_id** đã xác minh. Vì thế nên có riêng:

~~~text
Label coverage =
  số record/pair có nhãn tham chiếu tin cậy
  / số record/pair thuộc tập cần đánh giá

Unresolved label rate =
  số cặp thiếu bằng chứng hoặc đang tranh chấp
  / số cặp thuộc tập kiểm định
~~~

Khi nhãn thiếu, kết quả là **UNKNOWN_GROUND_TRUTH**, không được tự coi dự đoán là đúng. Một hệ thống có precision 98% trên **những cặp dễ dán nhãn** có thể kém trên vùng khó mà chưa được kiểm định.

## 4. Xây tập nhãn chuẩn (gold standard) đáng tin

### 4.1. Nhãn phải độc lập với thuật toán được thử

Gold standard có thể đến từ:

- Định danh đã được **nguồn quản lý danh tính thẩm quyền** xác minh.
- Tập cặp đã được **chuyên gia nghiệp vụ** gán nhãn theo hướng dẫn rõ ràng, có kiểm soát bất đồng.
- Quan hệ định danh được đối soát bằng bằng chứng đủ quyền truy cập.
- Snapshot lịch sử có **ngày hiệu lực**, chủ sở hữu và mức độ tin cậy xác định.

Không lấy output của chính thuật toán matching làm “gold”. Làm như vậy sẽ khiến các dự đoán sai có thể tự được tính đúng, nhất là khi dùng **normalized name** làm cả khóa dự đoán và nguồn tham chiếu.

### 4.2. Thiết kế tập đánh giá không thiên lệch

Nếu chỉ lấy các cặp điểm cao để nhờ người gán nhãn, precision có thể bị thổi phồng; nếu chỉ lấy các cặp gần ngưỡng, kết quả không đại diện cho toàn bộ traffic.

Một thiết kế có kiểm soát:

1. Tạo mẫu theo **source pair, thị trường, ngôn ngữ, loại entity, ngày, mức score, MATCH/NON_MATCH/REVIEW**.
2. Bổ sung **hard negatives**: tên giống nhưng thực thể khác; **hard positives**: cùng người nhưng đổi tên, địa chỉ hoặc định danh phụ.
3. Lấy mẫu từ **toàn bộ tập nguồn/không gian pair** hoặc từ một quy trình đối soát độc lập để ước lượng **FN bị blocking bỏ qua**.
4. Nếu oversample các vùng hiếm, lưu **sampling probability / trọng số** để ước lượng metric đại diện cho production.
5. Giữ **train/validation/test** tách biệt theo thực thể, thời gian hoặc nguồn phù hợp để tránh lộ thông tin giữa các bản ghi gần như trùng.
6. Gán nhãn mù với score/decision của model khi phù hợp; có **hướng dẫn, double review, adjudication, tỷ lệ bất đồng**.
7. Lưu **label_version, reviewer, evidence reference, effective_at** và các sửa đổi.

Bộ dữ liệu giả lập bên dưới **có nhãn đầy đủ** để tính tay. Không nên suy rằng hệ thống thật luôn biết gold entity cho mọi dòng.

### 4.3. Thay đổi theo thời gian

Một số quan hệ cần đánh giá **as-of time**: công ty được sáp nhập, tài khoản được hợp nhất, tổ chức tách công ty, số điện thoại được cấp lại. Nếu dùng label hiện tại để đánh giá matching tại thời điểm quá khứ mà không xem hiệu lực của nhãn, kết quả có thể sai.

Vì thế lưu **scope, snapshot, model_version, blocking_version, threshold_version, gold_version, evaluated_at và effective_at**. Khi label được sửa, tạo **revision** cho metric; không âm thầm xóa kết quả đã công bố.

## 5. Bộ dữ liệu xuyên suốt: 12 bản ghi, 7 thực thể thật

Giả định một hệ thống cần đối sánh hồ sơ khách hàng nhận từ CRM, WEB, APP và POS. Bộ dữ liệu mẫu có **12 record**, được người sở hữu định danh đối soát thành **7 thực thể thật**. Các mã gold chỉ dùng cho đánh giá ngoại tuyến, **không đưa vào đặc trưng model**.

### 5.1. Sổ bản ghi và gold entity

| Record | Nguồn | Gold entity | Ghi chú |
|---|---|---|---|
| R01 | CRM | C01 | Khách hàng C01 tại CRM |
| R02 | WEB | C01 | Cùng C01 |
| R03 | APP | C01 | Cùng C01 |
| R04 | CRM | C02 | Khách hàng C02 |
| R05 | WEB | C02 | Cùng C02 |
| R06 | CRM | C03 | Khách hàng C03 |
| R07 | POS | C03 | Cùng C03 |
| R08 | APP | C04 | **Khác C02** dù có thông tin gần giống |
| R09 | APP | C05 | Khách hàng C05 |
| R10 | POS | C05 | Cùng C05 nhưng cách viết khác |
| R11 | CRM | C06 | Khách hàng riêng |
| R12 | WEB | C07 | Khách hàng riêng, không có candidate trong ví dụ |

**Các gold clusters**:

~~~text
C01 = {R01, R02, R03}  => 3 true pairs
C02 = {R04, R05}       => 1 true pair
C03 = {R06, R07}       => 1 true pair
C04 = {R08}            => 0 true pairs (singleton)
C05 = {R09, R10}       => 1 true pair
C06 = {R11}            => 0 true pairs (singleton)
C07 = {R12}            => 0 true pairs (singleton)

Tổng record = 12
Gold entities = 7
Gold-positive pairs = 3+1+1+1 = 6
Tất cả cặp khác nhau = 12*11/2 = 66
Gold-negative pairs = 66-6 = 60
~~~

**66 cặp** là toàn bộ cặp không có thứ tự từ 12 record. Đây là một universe đủ nhỏ để tính tay; production thường không thể chấm điểm mọi cặp vì độ phức tạp gần \(O(n^2)\).

### 5.2. Tám cặp do blocking tạo ra

Model trả **score** từ 0 tới 1 như một tín hiệu xếp hạng. Trong bài này, score **chưa được chứng minh là xác suất đã hiệu chuẩn**. Quy tắc quyết định minh họa: **MATCH nếu score ≥ 0,85; NON_MATCH nếu score < 0,75; REVIEW nếu 0,75 ≤ score < 0,85**.

| Cặp | Score | Nhãn thực | Quyết định | Đánh giá |
|---|---:|---|---|---|
| R01–R02 | 0,98 | Cùng C01 | MATCH | **TP** |
| R01–R03 | 0,91 | Cùng C01 | MATCH | **TP** |
| R04–R05 | 0,94 | Cùng C02 | MATCH | **TP** |
| R06–R07 | 0,89 | Cùng C03 | MATCH | **TP** |
| R09–R10 | 0,72 | Cùng C05 | NON_MATCH | **FN tại stage scoring** |
| R05–R08 | 0,93 | Khác C02/C04 | MATCH | **FP – false merge** |
| R10–R11 | 0,15 | Khác C05/C06 | NON_MATCH | **TN trong candidates** |
| R03–R04 | 0,79 | Khác C01/C02 | REVIEW | **Chưa tự quyết định** |

Một cặp đúng khác **R02–R03** **không có trong candidate set**, nên không thể được MATCH trực tiếp ở giai đoạn scoring. Cặp đó là **FN do blocking đối với phép đo direct-pair**.

Trong bài mẫu, nhãn thực của cả tám ứng viên đã biết để đánh giá. Khi triển khai thật, REVIEW có thể là nhãn **chưa xác minh**; phải xử lý bằng nguồn chuyên gia, không được tự giả định “REVIEW = negative”.

### 5.3. Phân rã lỗi theo giai đoạn

~~~text
Gold-positive pairs có trong scope: 6

Có trong candidates: 5
  R01-R02, R01-R03, R04-R05, R06-R07, R09-R10

Không vào candidates: 1
  R02-R03                   -> lỗi bỏ sót ở blocking

Trong 5 candidate true positives:
  MATCH đúng: 4
  NON_MATCH sai: 1 (R09-R10)

Trong những cặp MATCH trực tiếp:
  MATCH đúng: 4
  MATCH sai:  1 (R05-R08)

Trong 8 candidates:
  MATCH: 5
  NON_MATCH: 2
  REVIEW: 1
~~~

Nhờ phân tách này, nhóm vận hành biết cần sửa **blocking** để đưa R02–R03 vào vòng đối sánh và cần xem lại **scoring/threshold** để không bỏ sót R09–R10. Cặp FP R05–R08 cần điều tra đặc trưng, dữ liệu nguồn và chính sách ngăn false merge.

## 6. Tính tay precision, recall và coverage

### 6.1. Chất lượng các liên kết MATCH trực tiếp

Từ mục 5:

- **TP = 4**.
- **FP = 1**.
- **FN end-to-end = 6 − 4 = 2**: một FN do blocking và một FN do scoring.

\[
\text{Precision}=\frac{4}{4+1}=\frac45=\mathbf{80,00\%}
\]

\[
\text{End-to-end direct recall}=\frac{4}{6}=\mathbf{66,67\%}
\]

\[
F_1=\frac{2\times4}{2\times4+1+2}
=\frac8{11}\approx\mathbf{72,73\%}
\]

Báo cáo chỉ có precision **80%** sẽ không cho thấy hai trong sáu quan hệ thật chưa được MATCH trực tiếp.

### 6.2. Đo riêng blocking và scoring

\[
\text{Candidate recall}=\frac{5}{6}=\mathbf{83,33\%}
\]

\[
\text{Recovery trong candidates}=\frac45=\mathbf{80,00\%}
\]

Ở đây **80% recovery trong candidate** khác **80% precision của MATCH** dù giá trị số tình cờ giống nhau:

- Recovery denominator = **5 cặp thật mà blocking đã đưa vào**.
- Precision denominator = **5 cặp mà model đã MATCH**.

Trong các bộ dữ liệu khác, hai tỷ lệ có thể rất khác nhau.

### 6.3. Độ bao phủ quyết định và bản ghi

| Phép đo | Kết quả | Giải thích |
|---|---|---|
| **Decision coverage** | (5 MATCH + 2 NON_MATCH) / 8 = **87,50%** | Một candidate chưa được quyết định tự động |
| **REVIEW rate** | 1/8 = **12,50%** | Cần kiểm tra thêm nếu policy yêu cầu |
| **Candidate record participation** | 11/12 = **91,67%** | R12 không xuất hiện ở bất kỳ candidate nào |
| **Matched record participation** | 8/12 = **66,67%** | Có tám record ở đầu mút ít nhất một cặp MATCH |
| **Gold-matchable entity coverage** | 3/4 = **75,00%** | Có liên kết TP ở C01, C02, C03; C05 chưa có |
| **Correct-link participation trên record có đối tác thật** | 7/9 = **77,78%** | Bảy trong chín record thuộc gold cluster nhiều thành viên tham gia ≥1 TP trực tiếp |

**Cần phân biệt:** R08 thuộc tám record có MATCH nhưng liên kết đó **sai**. Vì thế 8/12 là **tỷ lệ tham gia ghép**, không phải 8/12 “được ghép chính xác”.

Ba singleton C04, C06, C07 **không có cặp thật cần tìm**. Không coi họ là FN chỉ vì họ chưa được ghép; riêng R08 còn là **ví dụ ghép sai singleton vào thực thể khác**.

## 7. Khi nối cụm, kết quả có thể khác chỉ số cặp trực tiếp

Hầu hết hệ thống entity resolution cuối cùng xuất ra **nhóm bản ghi** hoặc **canonical entity ID**, không chỉ danh sách cạnh MATCH. Nếu thuật toán xem quan hệ MATCH là liên kết bắc cầu:

~~~text
MATCH(R01,R02) + MATCH(R01,R03)
    => cụm {R01,R02,R03}
    => suy ra R02 và R03 thuộc cùng cụm
       dù cặp này không có trong candidate set.

MATCH(R04,R05) + MATCH(R05,R08)
    => cụm {R04,R05,R08}
    => suy ra cả R04-R08 và R05-R08 cùng thực thể.
~~~

Ở cụm thứ hai, R08 thuộc **C04**, còn R04/R05 thuộc **C02**. Một cạnh MATCH sai đã tạo ra **hai cặp sai trong cụm**, dù chỉ có **một FP trực tiếp**.

### 7.1. So sánh các cụm dự đoán và cụm tham chiếu

| Cụm dự đoán | Tình trạng |
|---|---|
| {R01,R02,R03} | Đúng, khôi phục cả ba cặp C01 |
| {R04,R05,R08} | Sai vì R08 khác thực thể; hai quan hệ trong cụm là FP |
| {R06,R07} | Đúng C03 |
| {R09} | Chưa ghép C05 |
| {R10} | Chưa ghép C05; false split |
| {R11} | Singleton đúng |
| {R12} | Singleton đúng |

Số cụm dự đoán tình cờ là **7**, bằng số gold entity **7**, nhưng kết quả vẫn có **false merge và false split**. **Đếm số cụm bằng nhau không chứng minh clustering đúng.**

### 7.2. Pairwise metrics sau khi mở rộng liên kết cụm

Khi coi **mọi cặp cùng cụm dự đoán là cùng thực thể**:

~~~text
Cụm C01: 3 cặp đúng
Cụm {R04,R05,R08}: 1 cặp đúng + 2 cặp sai
Cụm C03: 1 cặp đúng

TP_closure = 5
FP_closure = 2
FN_closure = 6 - 5 = 1    (R09-R10)
Predicted same-cluster pairs = 7
~~~

\[
\text{Cluster-induced pair precision}=\frac57=\mathbf{71,43\%}
\]

\[
\text{Cluster-induced pair recall}=\frac56=\mathbf{83,33\%}
\]

\[
F_{1,\text{closure}}=\frac{10}{10+2+1}
=\frac{10}{13}=\mathbf{76,92\%}
\]

Lưu ý: precision **giảm** từ 80% xuống khoảng 71,43% vì lỗi bắc cầu, trong khi recall **tăng** từ 66,67% lên 83,33% vì cụm C01 suy ra R02–R03. **F1 tăng không có nghĩa cụm chắc chắn an toàn hơn**: tác hại hợp nhất nhầm R08 có thể rất lớn.

### 7.3. Các metric cụm khác

Ngoài pairwise precision/recall sau closure, một sản phẩm dữ liệu có thể đo:

- **Exact cluster match rate**: tỷ lệ cụm trùng hoàn toàn với gold cluster trên một tập có nhãn đủ.
- **B-cubed precision/recall**: đo độ thuần nhất/bao phủ của cụm theo từng record rồi tổng hợp.
- **Cluster purity / inverse purity**, **ARI**, **variation of information**: thích hợp cho một số tác vụ clustering nhưng có giả định và cách cân khác nhau.
- **False merge severity**: số thực thể/cá nhân bị nối nhầm, phạm vi dữ liệu bị lộ hoặc số giao dịch ảnh hưởng.
- **False split cost**: số hồ sơ phân mảnh, tỷ lệ khách hàng bị gửi thông báo trùng, sai lệch báo cáo tổng hợp.

Không trộn **pairwise edge precision** với **pairwise cluster precision** trong cùng một chuỗi metric; phải ghi rõ **output stage** được đo.

## 8. Thực hành PostgreSQL: tái tạo các kết quả

Ví dụ dùng **PostgreSQL** và **bảng tạm**, không sửa dữ liệu sản xuất. Tập gold label ở đây là dữ liệu giả lập đã xác minh; nó chỉ thuộc **môi trường đánh giá**, không làm feature cho model.

### 8.1. Tạo bảng record tham chiếu

~~~sql
CREATE TEMP TABLE match_gold_records (
    record_id      text PRIMARY KEY,
    source_system  text NOT NULL,
    gold_entity_id text NOT NULL
);

INSERT INTO match_gold_records
    (record_id, source_system, gold_entity_id)
VALUES
    ('R01', 'CRM', 'C01'),
    ('R02', 'WEB', 'C01'),
    ('R03', 'APP', 'C01'),
    ('R04', 'CRM', 'C02'),
    ('R05', 'WEB', 'C02'),
    ('R06', 'CRM', 'C03'),
    ('R07', 'POS', 'C03'),
    ('R08', 'APP', 'C04'),
    ('R09', 'APP', 'C05'),
    ('R10', 'POS', 'C05'),
    ('R11', 'CRM', 'C06'),
    ('R12', 'WEB', 'C07');
~~~

Không lấy **gold_entity_id** ở bảng này để huấn luyện hoặc suy đoán trực tiếp trong cùng phép đánh giá. Trong vận hành thật, cần tách **label store** khỏi bảng feature và kiểm soát quyền.

### 8.2. Tạo candidate set và quyết định model

~~~sql
CREATE TEMP TABLE match_candidates (
    left_id   text NOT NULL REFERENCES match_gold_records(record_id),
    right_id  text NOT NULL REFERENCES match_gold_records(record_id),
    score     numeric(4,3) NOT NULL CHECK (score BETWEEN 0 AND 1),
    decision  text NOT NULL CHECK (
        decision IN ('MATCH', 'NON_MATCH', 'REVIEW')
    ),
    CHECK (left_id < right_id),
    PRIMARY KEY (left_id, right_id)
);

INSERT INTO match_candidates
    (left_id, right_id, score, decision)
VALUES
    ('R01', 'R02', 0.98, 'MATCH'),
    ('R01', 'R03', 0.91, 'MATCH'),
    ('R04', 'R05', 0.94, 'MATCH'),
    ('R06', 'R07', 0.89, 'MATCH'),
    ('R09', 'R10', 0.72, 'NON_MATCH'),
    ('R05', 'R08', 0.93, 'MATCH'),
    ('R10', 'R11', 0.15, 'NON_MATCH'),
    ('R03', 'R04', 0.79, 'REVIEW');
~~~

**Không thêm R02–R03**, để mô phỏng một cặp thật bị blocking bỏ sót. Mỗi cặp luôn có một hàng, nên việc JOIN và COUNT không bị nhân đôi vì đảo thứ tự trái/phải.

Nếu pipeline thật cho phép đối sánh theo **hai chiều có định hướng** (ví dụ cha–con), không được máy móc áp quy tắc sắp xếp cặp; phải định nghĩa grain và label phù hợp quan hệ đó. Bài này chỉ xét **same-entity symmetric matching**.

### 8.3. Tạo bảng đánh giá ứng viên

~~~sql
CREATE TEMP VIEW evaluated_candidates AS
SELECT
    c.left_id,
    c.right_id,
    c.score,
    c.decision,
    left_gold.gold_entity_id AS left_gold_entity,
    right_gold.gold_entity_id AS right_gold_entity,
    (left_gold.gold_entity_id = right_gold.gold_entity_id)
        AS is_true_match,
    CASE
        WHEN c.decision = 'MATCH'
          AND left_gold.gold_entity_id = right_gold.gold_entity_id
            THEN 'TP'
        WHEN c.decision = 'MATCH'
            THEN 'FP'
        WHEN c.decision = 'NON_MATCH'
          AND left_gold.gold_entity_id = right_gold.gold_entity_id
            THEN 'FN_WITHIN_CANDIDATES'
        WHEN c.decision = 'NON_MATCH'
            THEN 'TN_WITHIN_CANDIDATES'
        ELSE 'REVIEW_NOT_DECIDED'
    END AS pair_audit
FROM match_candidates AS c
JOIN match_gold_records AS left_gold
  ON left_gold.record_id = c.left_id
JOIN match_gold_records AS right_gold
  ON right_gold.record_id = c.right_id;
~~~

~~~sql
SELECT
    left_id, right_id, score, decision,
    is_true_match, pair_audit
FROM evaluated_candidates
ORDER BY left_id, right_id;
~~~

Kỳ vọng: **4 TP, 1 FP, 1 FN trong candidate, 1 TN trong candidate, 1 REVIEW**. Đừng nhầm FN trong candidate (**1**) với FN end-to-end (**2**).

### 8.4. Đếm toàn bộ gold-positive pairs

Với gold cluster của từng record, một **self-join** liệt kê tất cả các cặp thật:

~~~sql
SELECT
    a.record_id AS left_id,
    b.record_id AS right_id,
    a.gold_entity_id
FROM match_gold_records AS a
JOIN match_gold_records AS b
  ON a.gold_entity_id = b.gold_entity_id
 AND a.record_id < b.record_id
ORDER BY left_id, right_id;
~~~

Kỳ vọng sáu cặp:

~~~text
R01-R02
R01-R03
R02-R03
R04-R05
R06-R07
R09-R10
~~~

**Không giới hạn danh sách gold-positive chỉ còn những cặp có trong candidates** nếu muốn đo end-to-end recall. Làm vậy sẽ loại R02–R03 khỏi mẫu số, tạo recall cao giả.

### 8.5. Tổng hợp precision, recall, blocking recall và F1

~~~sql
WITH gold_pairs AS (
    SELECT
        a.record_id AS left_id,
        b.record_id AS right_id
    FROM match_gold_records AS a
    JOIN match_gold_records AS b
      ON a.gold_entity_id = b.gold_entity_id
     AND a.record_id < b.record_id
),
counts AS (
    SELECT
        count(*) AS candidate_count,
        count(*) FILTER (
            WHERE is_true_match
        ) AS candidate_true_count,
        count(*) FILTER (
            WHERE decision = 'MATCH'
        ) AS predicted_positive_count,
        count(*) FILTER (
            WHERE decision = 'MATCH' AND is_true_match
        ) AS tp,
        count(*) FILTER (
            WHERE decision = 'MATCH' AND NOT is_true_match
        ) AS fp,
        count(*) FILTER (
            WHERE decision = 'NON_MATCH' AND is_true_match
        ) AS fn_within_candidates,
        count(*) FILTER (
            WHERE decision = 'REVIEW'
        ) AS review_count,
        count(*) FILTER (
            WHERE decision <> 'REVIEW'
        ) AS decided_count
    FROM evaluated_candidates
),
totals AS (
    SELECT
        c.*,
        (SELECT count(*) FROM gold_pairs) AS gold_true_count
    FROM counts AS c
)
SELECT
    candidate_count,
    gold_true_count,
    candidate_true_count,
    tp, fp,
    gold_true_count - tp AS fn_end_to_end,
    fn_within_candidates,
    review_count, decided_count,
    round(
        100.0 * tp / nullif(tp + fp, 0), 2
    ) AS pair_precision_pct,
    round(
        100.0 * tp / nullif(gold_true_count, 0), 2
    ) AS end_to_end_direct_recall_pct,
    round(
        100.0 * candidate_true_count /
          nullif(gold_true_count, 0), 2
    ) AS candidate_recall_pct,
    round(
        100.0 * tp / nullif(candidate_true_count, 0), 2
    ) AS candidate_stage_recovery_pct,
    round(
        100.0 * decided_count / nullif(candidate_count, 0), 2
    ) AS decision_coverage_pct,
    round(
        100.0 * (2 * tp) /
        nullif(2 * tp + fp + (gold_true_count - tp), 0), 2
    ) AS pair_f1_pct
FROM totals;
~~~

Kết quả mong đợi:

| Cặp ứng viên | Gold đúng | Gold trong candidates | TP | FP | FN tất cả | Review |
|---:|---:|---:|---:|---:|---:|---:|
| **8** | **6** | **5** | **4** | **1** | **2** | **1** |

| Precision | Direct recall | Candidate recall | Candidate-stage recovery | Decision coverage | F1 |
|---:|---:|---:|---:|---:|---:|
| **80,00%** | **66,67%** | **83,33%** | **80,00%** | **87,50%** | **72,73%** |

**NULLIF** giúp những phép chia có mẫu số bằng 0 trả NULL/**N/A**; không biến mẫu số 0 thành tỷ lệ 100%.

### 8.6. Độ bao phủ bản ghi

Đếm bản ghi xuất hiện trong candidate set:

~~~sql
WITH participants AS (
    SELECT left_id AS record_id FROM match_candidates
    UNION
    SELECT right_id FROM match_candidates
)
SELECT
    count(*) AS participating_records,
    (SELECT count(*) FROM match_gold_records) AS expected_records,
    round(
        100.0 * count(*) /
        nullif((SELECT count(*) FROM match_gold_records), 0),
        2
    ) AS candidate_record_coverage_pct
FROM participants;
~~~

Kết quả **11/12 = 91,67%**. R12 không có candidate, nhưng vì R12 là singleton đúng nên **không có cặp dương tính cần tìm cho R12**.

Đếm record tham gia cặp MATCH:

~~~sql
WITH matched_record_ids AS (
    SELECT left_id AS record_id
    FROM match_candidates WHERE decision = 'MATCH'
    UNION
    SELECT right_id
    FROM match_candidates WHERE decision = 'MATCH'
)
SELECT
    count(*) AS matched_record_count,
    round(
        100.0 * count(*) /
        nullif((SELECT count(*) FROM match_gold_records), 0),
        2
    ) AS matched_record_participation_pct
FROM matched_record_ids;
~~~

Kết quả **8/12 = 66,67%**. Giá trị này chỉ đo **đã tham gia liên kết MATCH**, không phải tám record đã được ghép đúng; R08 nằm trong nhóm tám nhưng bị nối nhầm.

### 8.7. Gold-matchable entity coverage

Chỉ những gold entity có ít nhất **hai bản ghi nguồn** mới có một cặp thật cần tìm. Đếm số entity thuộc nhóm đó có ít nhất một **cặp MATCH đúng**:

~~~sql
WITH gold_entity_sizes AS (
    SELECT gold_entity_id, count(*) AS record_count
    FROM match_gold_records
    GROUP BY gold_entity_id
),
matchable AS (
    SELECT gold_entity_id
    FROM gold_entity_sizes
    WHERE record_count >= 2
),
touched_correctly AS (
    SELECT DISTINCT left_gold_entity AS gold_entity_id
    FROM evaluated_candidates
    WHERE decision = 'MATCH' AND is_true_match
)
SELECT
    count(*) AS matchable_entities,
    count(t.gold_entity_id) AS entities_with_true_link,
    round(
        100.0 * count(t.gold_entity_id) /
        nullif(count(*), 0), 2
    ) AS matchable_entity_coverage_pct
FROM matchable AS m
LEFT JOIN touched_correctly AS t
  ON t.gold_entity_id = m.gold_entity_id;
~~~

Kết quả **3/4 = 75%**: C01, C02 và C03 có ít nhất một liên kết TP, còn C05 chưa có. **Đây không phải exact-cluster accuracy** vì C02 đồng thời bị nối nhầm với C04.

### 8.8. Thử thay đổi ngưỡng MATCH

Giả sử bỏ vùng review và quyết định MATCH cho mọi candidate có **score ≥ threshold**. Đây là **phân tích độ nhạy ngưỡng trên bộ nhãn thử**, không phải chỉnh trực tiếp pipeline đang chạy.

~~~sql
WITH thresholds(threshold) AS (
    VALUES (0.95::numeric),
           (0.85::numeric),
           (0.70::numeric)
),
counts AS (
    SELECT
        t.threshold,
        count(*) FILTER (
            WHERE c.score >= t.threshold
              AND c.is_true_match
        ) AS tp,
        count(*) FILTER (
            WHERE c.score >= t.threshold
              AND NOT c.is_true_match
        ) AS fp
    FROM thresholds AS t
    CROSS JOIN evaluated_candidates AS c
    GROUP BY t.threshold
)
SELECT
    threshold, tp, fp,
    round(100.0 * tp / nullif(tp + fp, 0), 2)
        AS precision_pct,
    round(100.0 * tp / 6, 2)
        AS direct_recall_pct
FROM counts
ORDER BY threshold DESC;
~~~

| MATCH threshold | TP | FP | Precision | Direct recall |
|---:|---:|---:|---:|---:|
| **0,95** | 1 | 0 | **100,00%** | **16,67%** |
| **0,85** | 4 | 1 | **80,00%** | **66,67%** |
| **0,70** | 5 | 2 | **71,43%** | **83,33%** |

Ngưỡng **0,95** tạo precision 100% **trên đúng một cặp được ghép** nhưng recall chỉ 16,67%. Không được nói model tốt nhất chỉ vì precision đạt 100%.

Ngưỡng 0,70 đưa R09–R10 vào MATCH, nhưng cũng đưa cặp R03–R04 (vốn là REVIEW trong chính sách ban đầu) vào MATCH sai. Cần đánh giá **chi phí FP/FN**, nguồn dữ liệu và năng lực review thay vì chọn ngưỡng chỉ theo một metric.

### 8.9. Đánh giá cụm sau khi nối các cạnh MATCH

Truy vấn đệ quy sau lấy các cạnh MATCH như một **đồ thị vô hướng**, tìm thành phần liên thông và đánh giá mọi cặp trong cùng cụm. Ví dụ có 12 record nên cách làm dễ hiểu; production đồ thị lớn thường cần một thành phần connected-components chuyên biệt và giới hạn tài nguyên.

~~~sql
WITH RECURSIVE
edges AS (
    SELECT left_id AS src, right_id AS dst
    FROM match_candidates WHERE decision = 'MATCH'
    UNION ALL
    SELECT right_id AS src, left_id AS dst
    FROM match_candidates WHERE decision = 'MATCH'
),
reach(seed, node) AS (
    SELECT record_id, record_id
    FROM match_gold_records
    UNION
    SELECT r.seed, e.dst
    FROM reach AS r
    JOIN edges AS e ON e.src = r.node
),
clusters AS (
    SELECT node AS record_id, min(seed) AS cluster_id
    FROM reach
    GROUP BY node
),
closure_pairs AS (
    SELECT
        a.record_id AS left_id,
        b.record_id AS right_id,
        (ga.gold_entity_id = gb.gold_entity_id) AS actual_same
    FROM clusters AS a
    JOIN clusters AS b
      ON a.cluster_id = b.cluster_id
     AND a.record_id < b.record_id
    JOIN match_gold_records AS ga
      ON ga.record_id = a.record_id
    JOIN match_gold_records AS gb
      ON gb.record_id = b.record_id
)
SELECT
    count(*) AS predicted_same_cluster_pairs,
    count(*) FILTER (WHERE actual_same) AS cluster_tp,
    count(*) FILTER (WHERE NOT actual_same) AS cluster_fp,
    6 - count(*) FILTER (WHERE actual_same) AS cluster_fn,
    round(
        100.0 * count(*) FILTER (WHERE actual_same) /
        nullif(count(*), 0), 2
    ) AS cluster_pair_precision_pct,
    round(
        100.0 * count(*) FILTER (WHERE actual_same) / 6, 2
    ) AS cluster_pair_recall_pct
FROM closure_pairs;
~~~

Kỳ vọng **7 predicted same-cluster pairs, 5 TP, 2 FP, 1 FN, precision 71,43%, recall 83,33%**.

**Cảnh báo thực tế:** ghép theo thành phần liên thông có thể khuếch đại một false edge thành cụm sai rất lớn. Nếu mô hình matching không bảo đảm quan hệ tương đương, cần quy tắc cụm, constraint không-ghép, review ở cạnh nối hai cụm lớn và kiểm soát lineage trước khi cập nhật canonical ID.

## 9. Thực hành Java 17: tính metrics và kiểm tra ảnh hưởng của cụm

Ví dụ Java dưới đây lặp lại dữ liệu 12 record và tám ứng viên. Trong mã, **gold_entity_id chỉ để đánh giá**, không được truyền vào thuật toán chấm điểm trong production.

### 9.1. Chương trình kiểm định

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.stream.Collectors;

public final class EntityMatchQualityInspector {
    enum Decision { MATCH, NON_MATCH, REVIEW }

    record SourceRecord(String recordId, String goldId, String source) {}

    record Candidate(
        String left, String right, double score, Decision decision
    ) {}

    static Optional<BigDecimal> pct(long numerator, long denominator) {
        if (denominator == 0) return Optional.empty();
        return Optional.of(
            BigDecimal.valueOf(numerator)
                .multiply(BigDecimal.valueOf(100))
                .divide(BigDecimal.valueOf(denominator),
                        2, RoundingMode.HALF_UP)
        );
    }

    static String key(String a, String b) {
        if (a.equals(b)) throw new IllegalArgumentException("Self pair");
        return a.compareTo(b) < 0 ? a + "|" + b : b + "|" + a;
    }

    static final class UnionFind {
        private final Map<String, String> parent = new HashMap<>();

        void add(String id) {
            parent.putIfAbsent(id, id);
        }

        String find(String id) {
            String p = parent.get(id);
            if (p == null) throw new IllegalArgumentException(id);
            if (!p.equals(id)) parent.put(id, find(p));
            return parent.get(id);
        }

        void union(String a, String b) {
            String ra = find(a);
            String rb = find(b);
            if (!ra.equals(rb)) {
                if (ra.compareTo(rb) < 0) parent.put(rb, ra);
                else parent.put(ra, rb);
            }
        }
    }

    public static void main(String[] args) {
        List<SourceRecord> rows = List.of(
            new SourceRecord("R01", "C01", "CRM"),
            new SourceRecord("R02", "C01", "WEB"),
            new SourceRecord("R03", "C01", "APP"),
            new SourceRecord("R04", "C02", "CRM"),
            new SourceRecord("R05", "C02", "WEB"),
            new SourceRecord("R06", "C03", "CRM"),
            new SourceRecord("R07", "C03", "POS"),
            new SourceRecord("R08", "C04", "APP"),
            new SourceRecord("R09", "C05", "APP"),
            new SourceRecord("R10", "C05", "POS"),
            new SourceRecord("R11", "C06", "CRM"),
            new SourceRecord("R12", "C07", "WEB")
        );

        List<Candidate> candidates = List.of(
            new Candidate("R01", "R02", .98, Decision.MATCH),
            new Candidate("R01", "R03", .91, Decision.MATCH),
            new Candidate("R04", "R05", .94, Decision.MATCH),
            new Candidate("R06", "R07", .89, Decision.MATCH),
            new Candidate("R09", "R10", .72, Decision.NON_MATCH),
            new Candidate("R05", "R08", .93, Decision.MATCH),
            new Candidate("R10", "R11", .15, Decision.NON_MATCH),
            new Candidate("R03", "R04", .79, Decision.REVIEW)
        );

        Map<String, SourceRecord> byId = rows.stream().collect(
            Collectors.toMap(SourceRecord::recordId, r -> r)
        );

        // Tạo tất cả các cặp thật từ gold; không chỉ lấy candidates.
        Set<String> goldPairs = new HashSet<>();
        Map<String, Integer> goldSizes = new HashMap<>();
        for (SourceRecord r : rows) {
            goldSizes.merge(r.goldId(), 1, Integer::sum);
        }
        for (int i = 0; i < rows.size(); i++) {
            for (int j = i + 1; j < rows.size(); j++) {
                if (rows.get(i).goldId().equals(rows.get(j).goldId())) {
                    goldPairs.add(key(
                        rows.get(i).recordId(), rows.get(j).recordId()));
                }
            }
        }

        int trueCandidates = 0, tp = 0, fp = 0;
        int reviews = 0, decided = 0;
        Set<String> seenPairs = new HashSet<>();
        Set<String> candidateEndpoints = new HashSet<>();
        Set<String> matchedEndpoints = new HashSet<>();
        Set<String> trueLinkedEntities = new HashSet<>();

        UnionFind clusters = new UnionFind();
        for (SourceRecord r : rows) clusters.add(r.recordId());

        for (Candidate c : candidates) {
            if (!byId.containsKey(c.left()) || !byId.containsKey(c.right())) {
                throw new IllegalArgumentException("Missing record");
            }
            if (!seenPairs.add(key(c.left(), c.right()))) {
                throw new IllegalArgumentException("Duplicate pair");
            }

            candidateEndpoints.add(c.left());
            candidateEndpoints.add(c.right());
            boolean truth = goldPairs.contains(key(c.left(), c.right()));
            if (truth) trueCandidates++;

            if (c.decision() == Decision.REVIEW) {
                reviews++;
            } else {
                decided++;
                if (c.decision() == Decision.MATCH) {
                    matchedEndpoints.add(c.left());
                    matchedEndpoints.add(c.right());
                    clusters.union(c.left(), c.right());
                    if (truth) {
                        tp++;
                        trueLinkedEntities.add(byId.get(c.left()).goldId());
                    } else {
                        fp++;
                    }
                }
            }
        }

        // Gold clusters có >=2 record mới có quan hệ đúng cần tìm.
        long matchableEntities = goldSizes.values().stream()
            .filter(n -> n >= 2).count();

        // Tính mọi cặp cùng cluster sau bắc cầu, không chỉ cạnh trực tiếp.
        int closurePairs = 0, clusterTp = 0, clusterFp = 0;
        for (int i = 0; i < rows.size(); i++) {
            for (int j = i + 1; j < rows.size(); j++) {
                SourceRecord a = rows.get(i), b = rows.get(j);
                if (clusters.find(a.recordId())
                        .equals(clusters.find(b.recordId()))) {
                    closurePairs++;
                    if (a.goldId().equals(b.goldId())) clusterTp++;
                    else clusterFp++;
                }
            }
        }

        int goldPositive = goldPairs.size();
        int directFn = goldPositive - tp;
        int clusterFn = goldPositive - clusterTp;

        if (rows.size() != 12 || goldPositive != 6
                || candidates.size() != 8 || trueCandidates != 5
                || tp != 4 || fp != 1 || directFn != 2
                || reviews != 1 || decided != 7
                || candidateEndpoints.size() != 11
                || matchedEndpoints.size() != 8
                || matchableEntities != 4
                || trueLinkedEntities.size() != 3
                || closurePairs != 7 || clusterTp != 5
                || clusterFp != 2 || clusterFn != 1) {
            throw new AssertionError("Sai phép đo entity matching");
        }

        System.out.println(
            "Direct precision=" + pct(tp, tp + fp));
        System.out.println(
            "Direct recall=" + pct(tp, goldPositive));
        System.out.println(
            "Candidate recall=" + pct(trueCandidates, goldPositive));
        System.out.println(
            "Decision coverage=" + pct(decided, candidates.size()));
        System.out.println(
            "Matched record participation="
            + pct(matchedEndpoints.size(), rows.size()));
        System.out.println(
            "Matchable entity coverage="
            + pct(trueLinkedEntities.size(), matchableEntities));
        System.out.println(
            "Closure precision=" + pct(clusterTp, closurePairs));
        System.out.println(
            "Closure recall=" + pct(clusterTp, goldPositive));
    }
}
~~~

Kết quả kỳ vọng:

~~~text
Direct precision=Optional[80.00]
Direct recall=Optional[66.67]
Candidate recall=Optional[83.33]
Decision coverage=Optional[87.50]
Matched record participation=Optional[66.67]
Matchable entity coverage=Optional[75.00]
Closure precision=Optional[71.43]
Closure recall=Optional[83.33]
~~~

### 9.2. Giới hạn và mở rộng thực tế

- **Map goldId** trong chương trình chỉ dành cho kiểm định ngoại tuyến. Không đưa nó vào model feature hoặc scoring.
- **Double score** chỉ biểu diễn điểm xếp hạng đã có. Nếu điểm được dùng như xác suất, phải có **calibration** và kiểm tra định kỳ; không suy score 0,93 nghĩa là có đúng 93% xác suất cùng người.
- **UnionFind** mô phỏng thành phần liên thông, không thay chính sách hợp cụm production có constraint, quy tắc không-ghép hoặc ưu tiên nguồn.
- Đếm gold pairs bằng vòng lặp hai cấp phù hợp 12 bản ghi; với dữ liệu lớn, dùng **blocking, distributed evaluation hoặc sampling** có kiểm soát.
- Nếu gold labels thiếu/không chắc chắn, cần thêm trạng thái **UNKNOWN_GOLD**, không tự dùng gold ID rỗng như một cụm chung.
- Các bản ghi có thể đến từ cùng một nguồn; chính sách có cho phép một entity có nhiều dòng trong cùng nguồn hay không phải được xác định trước khi tạo cụm.
- Phần trăm trả **Optional.empty()** khi mẫu số bằng 0 để phản ánh **N/A**, không gán 100%.
- Lớp kiểm định cần nhận **source snapshot, model_version, threshold_version, blocking_version, cluster_version** từ hợp đồng thay vì hardcode như bài tập.

## 10. Thiết kế ngưỡng ghép và hàng đợi REVIEW

Một hệ thống có thể dùng ba vùng:

~~~text
score >= T_match:
    Tự động MATCH nếu các constraint an toàn cũng đạt.

score < T_nonmatch:
    NON_MATCH (không nối).

T_nonmatch <= score < T_match:
    REVIEW / UNKNOWN nếu thiếu bằng chứng.
~~~

Trong ví dụ: **T_nonmatch = 0,75** và **T_match = 0,85**.

### 10.1. Chọn ngưỡng theo tác động nghiệp vụ

| Kịch bản | Rủi ro nổi bật | Hướng kiểm soát |
|---|---|---|
| Hợp nhất hồ sơ khách hàng có dữ liệu nhạy cảm | **FP/false merge** rất nghiêm trọng | Ngưỡng MATCH cao, constraint cứng, review và audit |
| Tìm ứng viên khách hàng trùng để nhân viên rà soát | FN khiến bỏ sót cơ hội kiểm tra | Blocking recall cao, ứng viên rộng hơn, human review |
| Tìm sản phẩm tương đồng cho gợi ý | Có thể chấp nhận một số nhầm gần giống | Đánh giá impact cùng metric ngoại tuyến |
| Đối soát hóa đơn có ID doanh nghiệp chuẩn | Ghép nhầm tiền/bên thanh toán | Ưu tiên ID tham chiếu, kiểm soát một-một |
| Ghép địa chỉ từ nhiều nguồn | Nhiều người cùng địa chỉ | Không dùng địa chỉ giống làm bằng chứng cùng người |

Một threshold cố định không xử lý hết: có cặp bị model cho score cao nhưng **xung đột căn cước**, hoặc một ID đã được xác nhận mà tên bị viết khác. Cần **hard constraints** và quy trình xử lý ngoại lệ.

### 10.2. REVIEW phải đo được và có thời hạn

Đối với vùng REVIEW, theo dõi:

- Số cặp chờ, tỷ lệ chờ và tuổi của hàng đợi.
- Tỷ lệ được reviewer xác nhận MATCH/NON_MATCH.
- Tỷ lệ bất đồng giữa reviewer và tỷ lệ cần adjudication.
- Tỷ lệ quyết định bị đảo sau khi có bằng chứng mới.
- SLA review theo mức độ rủi ro và sự ưu tiên nguồn.
- Tác động của việc trì hoãn review lên completeness và timeliness của sản phẩm dữ liệu.

Không âm thầm biến REVIEW thành NON_MATCH chỉ để hạ số FP trên dashboard. Nếu sản phẩm chỉ phát các liên kết MATCH **đã được duyệt**, phải nói rõ rằng cặp REVIEW **chưa được thu hồi**, đồng thời báo riêng **abstention rate**.

### 10.3. Không tối ưu trên tập test cuối

Có thể thử nhiều threshold trên tập **validation** và chọn theo cost, yêu cầu precision tối thiểu hoặc năng lực review. Sau khi chọn, cần đánh giá một lần trên **hold-out test** độc lập.

Nếu liên tục chọn threshold để tối đa F1 trên chính tập test rồi công bố F1 đó là hiệu suất tương lai, kết quả sẽ lạc quan. Đặc biệt, nếu các bản ghi cùng entity bị rải qua cả train và test, model có thể ghi nhớ tên/định danh và làm rò rỉ nhãn.

## 11. Thiết kế metric contract và tập đủ điều kiện

Một chỉ số matching dùng trong DATA_QUALITY cần định nghĩa nhiều hơn tên và tỷ lệ.

### 11.1. Mẫu hợp đồng đo lường

~~~yaml
metric_id: ENTITY_MATCH_DIRECT_PAIR_PRECISION
metric_version: 1
scope:
  entity_type: customer
  sources: [CRM, WEB, APP, POS]
  snapshot_id: sample-2026-11-05
  decision_stage: direct_pair_match
grain: unordered_record_pair
truth_source: adjudicated_gold_entity_id
truth_version: gold-v1
model_version: matcher-v1
blocking_version: block-v1
threshold_version: threshold-v1
numerator: MATCH pairs with same authoritative gold entity
denominator: all released MATCH pairs with known gold truth
unknown_handling: separately_report_unlabeled_pairs
zero_denominator: NA
owner: data-quality-owner
~~~

Đây là một **ví dụ hợp đồng**, không phải metadata mới của file YAML bài học. Mỗi metric khác phải có định nghĩa riêng: **end-to-end recall**, **candidate recall**, **decision coverage**, **record participation** và **cluster precision** không thể được suy ra chỉ từ phần trăm precision.

### 11.2. Phải công bố số lượng gốc

Một dashboard có thể gồm:

| Nhóm | Chỉ số nên công bố |
|---|---|
| **Population** | Expected records, observed records, source coverage, số gold entity |
| **Blocking** | Candidate count, candidate record coverage, candidate recall trên gold positives |
| **Scoring** | MATCH/NON_MATCH/REVIEW count, score distribution, decision coverage |
| **Direct pair quality** | TP, FP, FN toàn scope, precision, recall, F1 |
| **Cluster quality** | Số cluster, singleton, false merges/splits, cluster-induced pair metrics |
| **Label quality** | Gold coverage, unresolved labels, disagreement, label version |
| **Operations** | Review backlog, time-to-adjudicate, pipeline freshness, rejected records |
| **Change control** | Model/blocking/threshold version, evaluation run, publication revision |

Tỷ lệ đẹp mà **không có TP/FP/FN, mẫu số và coverage** rất khó kiểm toán. Nếu một nguồn ngừng gửi dữ liệu, precision trên phần còn lại có thể không thay đổi trong khi entity coverage giảm mạnh.

### 11.3. PASS/FAIL/UNKNOWN không phải chỉ một chiều

Một cặp có thể đồng thời:

- **PASS của rule format**: dữ liệu có ID hợp lệ.
- **FAIL của rule matching accuracy**: MATCH nhầm khác gold ID.
- **UNKNOWN của rule label**: chưa đủ bằng chứng gold.
- **PENDING của rule review**: con người chưa ra quyết định.

Nếu muốn một trạng thái tổng cho dashboard, cần định nghĩa **thứ tự ưu tiên, lý do và policy rõ ràng**, nhưng vẫn lưu **toàn bộ verdict thành phần**. Không gộp mọi UNKNOWN vào TN.

## 12. Phát hiện bất thường và xử lý bản ghi ghép lỗi

### 12.1. Những lỗi thường gặp

| Tình huống | Dấu hiệu | Hướng điều tra |
|---|---|---|
| **Candidate recall giảm** | Gold positives không còn lọt vào blocking | Kiểm tra khóa blocking, locale, chuẩn hóa, dữ liệu thiếu |
| **Precision giảm, FP tăng** | Nhiều cặp score cao nhưng khác entity | Kiểm tra đặc trưng, nhãn, ngưỡng, shared identifiers |
| **Recall giảm nhưng precision giữ cao** | Model quá bảo thủ, review nhiều | Kiểm tra threshold, candidate generation và capacity review |
| **False merge ở cụm lớn** | Một cạnh nối hai cụm khác nhau | Xem edge lineage, constraint không-ghép và ảnh hưởng bắc cầu |
| **False split tăng** | Một thực thể thật có nhiều cụm | Kiểm tra thuộc tính thay đổi, nguồn mới và blocking gaps |
| **Một kênh biến mất** | Vẫn có precision cao nhưng source coverage giảm | Đối soát manifest/registry, connector, partition |
| **Số MATCH tăng bất thường** | Threshold/mapping thay đổi, duplicate/replay | Kiểm tra version, candidate counts, idempotency |
| **Gold coverage giảm** | Nhãn không còn theo kịp dữ liệu mới | Lập kế hoạch adjudication, sampling và nguồn chuẩn |
| **Review backlog tăng** | Vùng score không chắc chắn mở rộng | Ưu tiên theo rủi ro, giám sát SLA review |
| **Latency tăng sau blocking mới** | Candidate pairs quá nhiều | Đo pair explosion, CPU/IO, queue và freshness |

### 12.2. Quarantine và phục hồi

Khi phát hiện một **FP có tác động nghiệp vụ**, không nên chỉ xóa cạnh MATCH khỏi báo cáo rồi tính lại precision. Một quy trình an toàn:

1. **Giữ raw và evidence:** record IDs, nguồn, snapshot, candidate pair, score, features được phép lưu, các rule/model version.
2. **Đánh giá ảnh hưởng:** canonical IDs nào đã merge, consumer nào đã nhận dữ liệu gộp, bản ghi nào đã được suy ra qua transitive closure.
3. **Đóng băng tác động nguy hiểm** khi cần: không tiếp tục phát hành cụm hoặc chia sẻ dữ liệu nhạy cảm dựa trên liên kết nghi ngờ.
4. **Adjudicate bằng nguồn thẩm quyền**; phân biệt lỗi model, lỗi nhãn, sai nguồn hoặc thay đổi identity theo thời gian.
5. **Sửa cạnh và tái tạo cụm** từ log có version; không chỉ sửa một cột trong bảng cuối vì cluster còn các liên kết bắc cầu.
6. **Replay/backfill idempotent** và tái kiểm tra số bản ghi, canonical ID, FP/FN và consumer impacts.
7. **Tạo evaluation run mới** với provenance, liên kết revision và giữ kết quả đã công bố cũ để kiểm toán.

Khi xử lý **FN**, cần xác định nó thuộc **blocking**, **scoring** hay **review chưa hoàn tất**. Nếu bỏ sót từ blocking, chỉ thay threshold scorer có thể không giúp gì vì cặp chưa từng được chấm điểm.

### 12.3. Bảo vệ dữ liệu cá nhân

Entity matching thường kết hợp tên, điện thoại, email, địa chỉ hoặc thuộc tính định danh nhạy cảm. Cần giới hạn **quyền truy cập**, lưu dữ liệu thử đã được cho phép, dùng mã tham chiếu thay vì đưa PII vào log/câu cảnh báo, và có thời hạn lưu phù hợp.

**Hash một trường đơn lẻ không bảo đảm ẩn danh** nếu đầu vào có miền đoán được; tokenization và pseudonymization cần chính sách bảo mật riêng. Người review cũng chỉ nên thấy những trường cần thiết để ra quyết định và có audit.

## 13. Đánh giá qua lịch sử vận hành và phát hành phiên bản

Một lần đánh giá phải có tối thiểu:

~~~text
evaluation_run_id
population_snapshot_id
scope / entity_type / source_pair
gold_label_version
blocking_version
model_version
threshold_version
cluster_policy_version
evaluated_at / as_of
TP, FP, FN, REVIEW, UNKNOWN
record_count / candidate_count / matched_record_count
metric_id / metric_version
publication_state / revision / supersedes_run_id
~~~

### 13.1. So sánh các bản model công bằng

Muốn biết model-v2 cải thiện model-v1 hay không, phải so trên **cùng snapshot và gold labels**, hoặc giải thích sự khác biệt nếu dùng dữ liệu mới. Cần:

- Cùng **population, grain, scope và điều kiện label**.
- Cùng **định nghĩa MATCH và cluster policy**, hoặc tách chỉ số thành chuỗi khác.
- Báo **precision/recall/coverage**, không chỉ F1.
- Theo dõi **ảnh hưởng theo nguồn, ngôn ngữ, thị trường và nhóm khó**.
- Kiểm tra **nguồn mới, thay đổi model feature, blocking recall, score calibration và review backlog**.

Một model có precision tăng từ 80% lên 90% nhưng matched record participation giảm từ 66% xuống 10% có thể không phù hợp với mục tiêu tìm đủ các hồ sơ cần đối soát.

### 13.2. Tách chất lượng matching khỏi độ kịp thời pipeline

Hệ thống matching có thể đúng trên những bản ghi đã xử lý nhưng mất nhiều giờ trước khi đưa kết quả tới data product. Timeliness cần có **event_at, received_at, matched_at, published_at**, deadline và watermark riêng.

Ngược lại, một job ghép rất nhanh nhưng false merge cao không thể xem là chất lượng tốt. Theo dõi đồng thời các chiều DQ và giữ lịch sử để giải thích biến động sau cập nhật model.

## 14. Bài tập tình huống

### Bài 1 — Tính precision, recall và F1

Trong 12 record của ví dụ, có 6 gold-positive pairs. Model MATCH 5 cặp, trong đó đúng 4. Hãy tính TP, FP, FN, precision, recall và F1. Vì sao không dùng accuracy toàn bộ 66 cặp làm thước đo duy nhất?

### Bài 2 — Phân biệt blocking và scoring

Blocking đưa được 5 trong 6 cặp thật vào candidates. Scorer MATCH đúng 4 trong 5 cặp đó. Tính **candidate recall**, **recovery trong candidates** và **end-to-end direct recall**. Nếu cần sửa FN R02–R03 thì nên kiểm tra stage nào?

### Bài 3 — Độ bao phủ bản ghi

Trong 12 record, có 11 tham gia ít nhất một candidate, 8 tham gia ít nhất một MATCH và 3 trong 4 gold entity có nhiều record có một liên kết TP. Tính ba tỷ lệ và giải thích vì sao cả ba khác nhau.

### Bài 4 — Độ bao phủ quyết định

Trong tám candidates: 5 MATCH, 2 NON_MATCH, 1 REVIEW. Tính decision coverage và REVIEW rate. Có được đánh giá hệ thống đã “xử lý đúng 87,5% cặp” không?

### Bài 5 — Bắc cầu của cụm

Dựa vào các cạnh MATCH, liệt kê cụm chứa R04, R05 và R08. Tính số cặp đúng/sai trong cụm đó. Vì sao FP trực tiếp R05–R08 tạo thêm hậu quả ở cặp R04–R08?

### Bài 6 — Chọn ngưỡng

So sánh threshold 0,95; 0,85; 0,70 trên bộ dữ liệu, tính precision/recall. Một hệ thống hợp nhất hồ sơ nhạy cảm nên cân nhắc thêm điều gì ngoài F1?

### Bài 7 — Gold labels không đầy đủ

Chỉ 60% ứng viên có label đáng tin, phần còn lại chủ yếu từ một thị trường mới. Có thể công bố precision trên 60% là precision toàn bộ production không? Hãy thiết kế cách lấy mẫu/đối soát để giảm thiên lệch.

### Bài 8 — Lỗi coverage bị che

Connector POS dừng nhận dữ liệu từ 08:00, nhưng các cặp MATCH từ CRM/WEB vẫn có precision cao. Những metric nào cần báo để phát hiện thiếu dữ liệu mà precision không thể cho thấy?

### Bài 9 — Phân biệt false merge và false split

Một nhân viên hợp nhất nhầm hồ sơ hai người có cùng họ tên; đồng thời hệ thống để một khách hàng có hai hồ sơ vì khác số điện thoại. Đây là hai loại lỗi nào? Hậu quả và cách khắc phục khác nhau ra sao?

### Bài 10 — Đánh giá hai bản model

Model A: precision 95%, recall 40%. Model B: precision 85%, recall 80%. Không có thông tin về chi phí FP/FN, label coverage hoặc source participation. Có thể kết luận model nào tốt hơn cho mọi sản phẩm dữ liệu không? Bạn cần thêm thông tin gì?

### Bài 11 — SQL kiểm tra missing gold pairs

Viết truy vấn tìm các cặp cùng gold_entity_id **không có trong match_candidates**. Với ví dụ, cặp nào xuất hiện? Nếu có REVIEW ở một cặp thật, nên gọi nó là gì trong báo cáo direct-pair recall?

### Bài 12 — Quy tắc theo thời gian

Một doanh nghiệp tách thành hai pháp nhân sau ngày 01/12. Snapshot gold ngày 20/11 và 10/12 có thể định nghĩa quan hệ thực thể khác nhau. Cần lưu metadata gì để không dùng nhãn hiện tại chấm điểm sai model lịch sử?

### Đáp án và gợi ý

1. **TP=4, FP=1, FN=2**; precision **80%**, direct recall **66,67%**, F1 **72,73%**. Tổng 66 cặp có 60 negative, nên accuracy dễ bị TN làm đẹp.
2. Candidate recall **5/6=83,33%**, recovery **4/5=80%**, direct recall **4/6=66,67%**. R02–R03 bị **blocking bỏ sót**; threshold scorer không thể MATCH trực tiếp cặp chưa có trong candidates.
3. Candidate participation **11/12=91,67%**, matched participation **8/12=66,67%**, matchable entity coverage **3/4=75%**. Các tỷ lệ đo những đối tượng/mẫu số khác nhau; R08 được MATCH sai vẫn nằm trong matched participation.
4. Decision coverage **7/8=87,5%**, REVIEW rate **1/8=12,5%**. Chúng đo **tiến độ quyết định**, không đo đúng/sai.
5. Cụm **{R04,R05,R08}**; trong ba cặp suy ra chỉ **R04–R05** là đúng, còn **R04–R08** và **R05–R08** đều sai. Một cạnh FP có thể tăng số lỗi nhờ transitive closure.
6. 0,95: **100%/16,67%**; 0,85: **80%/66,67%**; 0,70: **71,43%/83,33%** (precision/recall). Cần rủi ro false merge, hard constraints, review capacity, label quality và tính kịp thời.
7. **Không**. Cần công bố label coverage/unknown, lấy mẫu phân tầng từ cả vùng dễ/khó, nguồn mới, negative và cặp không vào blocking; xác minh bằng nguồn thẩm quyền, dùng trọng số nếu sampling không đều.
8. Theo dõi **expected vs observed records** từ registry/manifest, source participation theo kênh, freshness/watermark, candidate count theo source pair, review backlog và tỷ lệ nguồn mất dữ liệu.
9. Ghép hai người khác nhau là **false merge/FP**; tách một người thành hai hồ sơ là **false split/FN**. Sửa false merge cần kiểm tra ảnh hưởng dữ liệu đã hợp nhất; sửa false split cần bổ sung bằng chứng liên kết và kiểm tra không tạo FP khác.
10. **Không**. Cần mục đích sử dụng, chi phí FP/FN, coverage, số lượng gốc, độ tin cậy nhãn, kết quả theo phân khúc, review SLA và cluster quality.
11. Dùng self-join của bảng gold theo record_id nhỏ hơn, rồi **LEFT JOIN** candidates theo hai đầu và lọc candidate NULL. Kết quả thiếu **R02–R03**. REVIEW ở cặp thật là **chưa MATCH được trong direct-pair recall**, đồng thời phải báo riêng REVIEW/UNKNOWN, không mặc định TN.
12. Lưu **gold_version, valid_from/valid_to, evaluated_at, as_of, identity policy version, source snapshot** và audit thay đổi; tránh dùng nhãn không đúng thời điểm hiệu lực.

## 15. Checklist trước khi công bố chất lượng đối sánh

- [ ] Đã xác định **entity type, record grain, pair grain và cluster policy**.
- [ ] Có **tập record kỳ vọng độc lập** với bảng kết quả MATCH.
- [ ] Có **gold labels đã xác minh**, nguồn, độ tin cậy và phiên bản.
- [ ] Đã loại cặp trùng đảo chiều và kiểm tra **self pair, orphan ID, duplicate candidate**.
- [ ] Phân biệt **TP, FP, FN, TN và REVIEW/UNKNOWN**, không biến nhãn thiếu thành negative.
- [ ] Có **pairwise precision, end-to-end recall, F1** với đúng mẫu số.
- [ ] Đo **candidate recall** để phát hiện FN ở blocking.
- [ ] Đo **decision coverage và REVIEW backlog**, không gọi coverage là accuracy.
- [ ] Đo **record participation, matchable entity coverage và source coverage**.
- [ ] Đã đánh giá **false merge/false split và tác động bắc cầu** ở output cluster.
- [ ] Không dùng **accuracy toàn cặp** làm chỉ số duy nhất khi positive pairs hiếm.
- [ ] Có **hold-out labels, hard positives/negatives và sampling theo phân khúc**.
- [ ] Thử ngưỡng theo **chi phí FP/FN và nhu cầu consumer**, không chỉ tối đa F1.
- [ ] Có **manual adjudication, quarantine, provenance và audit sửa cluster**.
- [ ] Có **model/blocking/threshold/label/cluster version**, source snapshot và lịch sử evaluation run.
- [ ] Theo dõi **PII access, source completeness, pipeline freshness, drift và SLA review**.
- [ ] Không coi kết quả matching tốt là bằng chứng dữ liệu đã **đầy đủ, hợp lệ, chính xác ở mọi thuộc tính, nhất quán, duy nhất hay kịp thời**.

**Kết luận:** Đánh giá kết quả đối sánh cần đo **cái đúng trong những cặp đã ghép**, **cái bị bỏ sót trong toàn bộ những quan hệ thật**, và **phần dữ liệu thực sự đã được xem xét và quyết định**. Precision, recall, F1, blocking recall, decision/record/entity coverage và cluster quality trả lời những câu hỏi khác nhau. Khi dùng tập nhãn thẩm quyền, kiểm định PostgreSQL/Java, giám sát false merge/false split, giữ lịch sử model và kết quả review, nhóm **DATA_QUALITY** có thể tạo bản ghi thực thể đáng tin hơn mà không che lỗi bằng tỷ lệ đẹp trên một tập dữ liệu thiếu bao phủ.
