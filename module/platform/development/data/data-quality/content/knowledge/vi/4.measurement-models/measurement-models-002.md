# Xác định tử số, mẫu số và tập bản ghi đủ điều kiện

## Mục tiêu học tập

Trong chương **Mô hình đo lường** của module **DATA_QUALITY**, một tỷ lệ chất lượng chỉ có ý nghĩa khi trả lời đủ ba câu hỏi:

1. **Tập bản ghi đủ điều kiện** gồm những đối tượng nào phải được kiểm tra?
2. **Tử số** đếm điều gì: bản ghi đạt, bản ghi vi phạm, hay đối tượng đã được xác minh?
3. **Mẫu số** đếm điều gì: toàn bộ dữ liệu nhận được, những bản ghi trong phạm vi nghiệp vụ, hay chỉ những bản ghi có thể kiểm tra?

Ví dụ, “95% đơn hàng có mã giao dịch” chưa thể dùng để ra quyết định nếu chưa biết hệ thống có yêu cầu mã giao dịch ở các đơn **chưa thanh toán**, **đơn thử nghiệm** hay **đơn đã hủy** hay không. Thay đổi mẫu số có thể làm tỷ lệ tăng mà không hề cải thiện dữ liệu thực tế.

Sau bài này, người học có thể:

- Định nghĩa chính xác **population**, **grain**, **điều kiện áp dụng**, **loại trừ**, **trạng thái không xác định** và **cửa sổ đánh giá**.
- Viết công thức và mô tả chi tiết **tử số/mẫu số** cho các chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**.
- Phân biệt **đạt**, **vi phạm**, **không thể đánh giá** và **không áp dụng**, đặc biệt khi xuất hiện NULL, thiếu nguồn đối soát hoặc độ trễ.
- Tính chỉ số bằng **PostgreSQL**; đối chiếu kết quả bằng ví dụ **Java 17**.
- Thiết lập báo cáo và giám sát pipeline sao cho việc lọc dữ liệu, trùng bản ghi hoặc backfill không làm méo các chỉ số.

> **Ý chính:** Không nên bắt đầu bằng công thức “số dòng hợp lệ / tổng số dòng”. Trước hết phải xác định **đơn vị đếm** và **đúng tập đối tượng mà quy tắc được áp dụng**.

## 1. Mô hình khái niệm: từ toàn bộ dữ liệu đến phép đo

Một phép đo có thể được mô tả bằng các tập lồng nhau:

~~~mermaid
flowchart TD
    A["U: Bản ghi quan sát được<br/>trong batch/cửa sổ"] --> B["S: Bản ghi thuộc phạm vi<br/>sản phẩm và nghiệp vụ"]
    B --> C["E: Bản ghi đủ điều kiện<br/>áp dụng quy tắc"]
    B --> X["Không áp dụng hoặc chưa xác định<br/>cần đếm riêng"]
    C --> P["PASS: Đạt"]
    C --> F["FAIL: Vi phạm"]
    C --> Q["UNKNOWN: Không đủ bằng chứng"]
    P --> R["Tử số đạt / mẫu số đủ điều kiện"]
    F --> R
    Q --> R
~~~

- **U (universe):** toàn bộ bản ghi quan sát trong nguồn, batch hoặc snapshot được chỉ định. Nếu pipeline bỏ rơi bản ghi trước khi ghi vào đích, cần thêm số đếm từ nguồn để tránh chỉ quan sát “những gì đã tới”.
- **S (in-scope population):** bản ghi thuộc phạm vi nghiệp vụ đã phê duyệt. Ví dụ: đơn bán thật, không gồm đơn thử và đơn bị hủy trong phép đo này.
- **E (eligible set):** tập bản ghi **phải chịu quy tắc cụ thể**. Ví dụ: chỉ đơn có trạng thái **PAID** mới bắt buộc phải có mã tham chiếu thanh toán.
- **PASS:** đã có đủ bằng chứng cho thấy bản ghi thuộc E đáp ứng yêu cầu.
- **FAIL:** có đủ bằng chứng cho thấy bản ghi thuộc E vi phạm yêu cầu.
- **UNKNOWN:** bản ghi thuộc E nhưng thiếu bằng chứng hoặc thông tin cần thiết để xác định đạt/vi phạm, chẳng hạn thiếu thời gian phát sinh sự kiện khi đánh giá độ trễ.
- **NOT_APPLICABLE:** bản ghi thuộc S nhưng quy tắc không áp dụng; **không** được gọi là PASS.
- **UNKNOWN_ELIGIBILITY:** dữ liệu thiếu hoặc không nhận diện được giá trị dùng để quyết định một bản ghi có thuộc E hay không. Phải theo dõi riêng, không âm thầm loại đi.

Ví dụ: một đơn **PENDING** không có mã giao dịch thuộc nhóm **NOT_APPLICABLE** đối với quy tắc “đơn PAID phải có mã giao dịch”. Một đơn có trạng thái thanh toán **NULL** thuộc **UNKNOWN_ELIGIBILITY**, vì chưa thể biết quy tắc có cần áp dụng hay không. Hai trường hợp này khác nhau về ý nghĩa và cách xử lý.

### 1.1. Công thức cơ bản

Khi tập E đã được quyết định rõ, gọi:

- **D = |E|:** số đơn vị đủ điều kiện (mẫu số).
- **P:** số đơn vị thuộc E đạt (tử số đạt).
- **F:** số đơn vị thuộc E vi phạm.
- **Q:** số đơn vị thuộc E chưa thể đánh giá.

Nếu mỗi đơn vị đủ điều kiện được phân loại **đúng một** trong ba trạng thái, phải có:

~~~text
D = P + F + Q

Strict pass rate = P / D
Failure rate     = F / D
Unknown rate     = Q / D

Observed pass rate = P / (P + F)    [chỉ xét các đơn vị đã phân loại được]
~~~

**Strict pass rate** là định nghĩa mặc định hữu ích khi muốn trả lời “bao nhiêu phần trăm các đối tượng bắt buộc đã được chứng minh đạt?”. Trạng thái UNKNOWN vẫn nằm trong mẫu số nhưng **không được tự tính là đạt**. Observed pass rate có thể dùng cho mục đích phân tích hoặc đo độ tin cậy trên tập đã kiểm chứng, nhưng phải ghi nhãn rõ và công bố **Q**; tỷ lệ này có thể đẹp hơn chỉ vì nhiều đơn vị chưa được kiểm chứng.

Không nên gom **FAIL** và **UNKNOWN** vào một mã lỗi duy nhất: tác nhân và cách khắc phục khác nhau. Với quy tắc bắt buộc, chính sách vận hành có thể **chặn cả FAIL lẫn UNKNOWN**, dù chỉ FAIL được gọi là “đã chứng minh vi phạm”.

Nếu **D = 0**, tỷ lệ **không xác định / N/A**, không phải 100% hay 0%. Lúc này cần phân biệt “không có đối tượng thuộc diện phải kiểm tra” với “nguồn hoặc pipeline không phát sinh/nhận được dữ liệu như kỳ vọng”.

### 1.2. Chốt đơn vị đo (grain) trước khi đếm

Ví dụ một đơn có 3 dòng hàng: phép JOIN từ đơn hàng sang dòng hàng có thể tạo 3 dòng dữ liệu. Nếu metric đo **tỷ lệ đơn** thì mẫu số phải đếm **đơn**, không phải 3 dòng hàng. Nếu đo **tỷ lệ dòng hàng** thì phải định nghĩa khóa của dòng hàng, chẳng hạn **(order_id, line_id)**.

| Câu hỏi | Đơn vị đo hợp lý | Nguy cơ nếu chọn sai |
|---|---|---|
| Bao nhiêu đơn PAID có mã thanh toán? | **Một đơn trong snapshot hiện tại** | JOIN dòng hàng làm đơn nhiều mặt hàng có trọng số cao hơn |
| Bao nhiêu sự kiện đến dưới 5 phút? | **Một sự kiện theo event_id** | Gộp sự kiện cùng order_id làm mất lịch sử độ trễ |
| Bao nhiêu khách hàng có email hợp lệ? | **Một khách hàng** ở phiên bản dữ liệu đã chốt | Một khách có nhiều giao dịch bị đếm lặp |
| Bao nhiêu phép đối soát tiền khớp? | **Một giao dịch/khóa đối soát** | Đếm row join nhiều-một làm sai cả tử số lẫn mẫu số |

Làm rõ **khóa nghiệp vụ**, bản ghi lịch sử/snapshot, quy tắc chọn phiên bản và thời điểm chốt. Chỉ dùng **COUNT(DISTINCT order_id)** không luôn chữa được lỗi JOIN: tử số và mẫu số có thể vẫn chọn khác đơn vị, hoặc bản ghi trùng chứa kết quả mâu thuẫn.

## 2. Thiết kế tập đủ điều kiện theo từng quy tắc

Một định nghĩa đo lường có thể lưu như một hợp đồng:

| Thành phần | Cần viết rõ | Ví dụ |
|---|---|---|
| **Tên/version** | Metric ID cố định và phiên bản logic | **PAID_REFERENCE_COMPLETENESS / v1** |
| **Data product** | Bảng/view/API và nguồn tạo dữ liệu | **order_snapshot** |
| **Grain** | Một dòng đại diện cho gì? | **1 order_id** tại snapshot đã chốt |
| **Thời gian** | Sự kiện hay snapshot, múi giờ, kỳ chốt | **snapshot_date = 2026-11-05** |
| **Scope S** | Điều kiện dữ liệu/nghiệp vụ | Chỉ WEB/APP, đơn thật, trạng thái đơn ACTIVE |
| **Eligibility E** | Điều kiện quy tắc áp dụng | **payment_state = 'PAID'** |
| **Tử số P** | Điều kiện được chứng minh đạt | **payment_reference** không NULL và không rỗng sau xử lý dấu cách theo hợp đồng |
| **Mẫu số D** | Số đơn đủ điều kiện sau lọc, trước đánh giá kết quả | Số đơn PAID thuộc S |
| **FAIL/UNKNOWN** | Phân loại, trường hợp ngoại lệ | Thiếu reference là FAIL; trạng thái chưa biết là UNKNOWN_ELIGIBILITY |
| **Owner / tác động** | Chủ nghiệp vụ, ngưỡng, hành động | Đơn chưa đủ bằng chứng phải giữ để xác minh |

**Điều kiện áp dụng không được chứa kết quả cần kiểm tra.** Ví dụ nguy hiểm:

~~~sql
-- SAI: loại ngay bản ghi thiếu reference khỏi mẫu số.
WHERE payment_state = 'PAID'
  AND payment_reference IS NOT NULL
~~~

Nếu đưa điều kiện “có reference” vào mẫu số, mọi đối tượng được tính đều có reference và tỷ lệ thường thành 100%. Thay vào đó, mẫu số phải gồm **mọi đơn PAID hợp lệ về điều kiện áp dụng**, còn tử số mới kiểm tra reference.

### 2.1. Các loại loại trừ phải có lý do

Không áp dụng thường do luật nghiệp vụ, ví dụ:

- Đơn **PENDING/FAILED** chưa thuộc tập bắt buộc có tham chiếu cho giao dịch PAID.
- Đơn **TEST** được loại khỏi báo cáo KPI sản xuất theo định nghĩa được duyệt.
- Đơn **CANCELLED** bị loại khỏi một KPI về giao hàng đang hoạt động; nhưng vẫn có thể thuộc KPI kiểm toán giao dịch đã phát sinh.
- Sự kiện có schema version cũ được đo trong phiên bản chỉ số riêng khi chưa thể áp dụng quy tắc mới.

Loại trừ vì thiếu dữ liệu hoặc vì pipeline không xử lý được thường là **vấn đề chất lượng**, không phải lý do mặc định để thu nhỏ E. Nếu phải loại để bảo đảm chỉ số có thể tính được, cần báo cáo cả **số lượng bị loại và lý do**, đồng thời quản lý phiên bản đo lường.

### 2.2. Những trường hợp “không biết có đủ điều kiện không”

Nếu **payment_state** là NULL hoặc mang giá trị mới như **'SETTLED'** chưa được xác nhận, không nên tự xếp là PENDING và loại khỏi E. Có ít nhất hai lựa chọn được kiểm soát:

1. **Phân loại UNKNOWN_ELIGIBILITY**, báo riêng số lượng/tỷ lệ trên S và yêu cầu xác minh nguồn.
2. Nếu hợp đồng nghiệp vụ quy định trạng thái không nhận diện là **vi phạm một quy tắc bắt buộc riêng**, đo **payment_state_validity** trên toàn S. Không tự gán nó là vi phạm quy tắc reference nếu chưa biết trạng thái có thực sự là PAID.

Từ đó, một báo cáo đầy đủ có cả **tỷ lệ đạt điều kiện reference trong nhóm PAID đã xác định** và **tỷ lệ không nhận diện được trạng thái trong toàn phạm vi S**. Nếu chỉ báo chỉ số đầu, nguy cơ thiếu đơn PAID bị che mất.

## 3. Xác định tử số và mẫu số cho sáu chiều Data Quality

Bảng sau nêu **các ví dụ phép đo**, không phải định nghĩa áp dụng được cho mọi bảng. Mọi phép đo phải gắn với data product, grain và mục đích sử dụng.

| Chiều | Tập đủ điều kiện / mẫu số | Tử số “đạt” minh họa | Lưu ý |
|---|---|---|---|
| **Đầy đủ (Completeness)** | Các đơn PAID trong S bắt buộc có mã tham chiếu | Đơn PAID có mã tham chiếu không NULL, không rỗng | Không đưa đơn không phải PAID vào mẫu số; kiểm tra thiếu **dòng** cần nguồn đếm kỳ vọng |
| **Hợp lệ (Validity)** | Đơn trong S phải có trạng thái theo hợp đồng | Đơn có trạng thái thuộc tập cho phép | NULL là FAIL nếu trạng thái bắt buộc; regex hợp lệ chưa chứng minh dữ liệu chính xác |
| **Chính xác (Accuracy)** | Đơn/giao dịch trong S phải đối soát với nguồn chuẩn | Đối tượng được đối soát và khớp theo quy tắc | Nguồn chưa sẵn sàng là UNKNOWN, không được loại trừ kín đáo |
| **Nhất quán (Consistency)** | Đơn có đủ dữ liệu để áp quy tắc liên bảng | Đơn có tổng tiền khớp tổng dòng hàng theo quy tắc làm tròn | Thiếu dữ liệu thành phần cần quy định FAIL/UNKNOWN theo hợp đồng |
| **Duy nhất (Uniqueness)** | Khóa nghiệp vụ của một bảng snapshot | Khóa chỉ có đúng một bản ghi | Phải nói rõ đo theo **khóa** hay **số dòng dư**; hai mẫu số khác nhau |
| **Kịp thời (Timeliness)** | Sự kiện trong cửa sổ có SLA tiếp nhận bắt buộc | Sự kiện nhận được đúng hạn, timestamp hợp lệ | Missing timestamp ⇒ UNKNOWN hoặc FAIL theo chính sách; cần đối soát sự kiện chưa tới |

### 3.1. Completeness theo trường và theo bản ghi

Một tỷ lệ theo trường có thể được định nghĩa:

~~~text
S = đơn sản xuất đang hoạt động
E = đơn thuộc S có payment_state = PAID

D = số đơn trong E
P = số đơn trong E có payment_reference không NULL và không rỗng

Completeness = P / D
~~~

Nếu một quyết định cần **cả** mã khách hàng và mã thanh toán, có thể định nghĩa **record completeness**: tử số đếm số bản ghi có **đủ cả hai trường bắt buộc**; không lấy trung bình hai tỷ lệ completeness theo trường rồi gọi là tỷ lệ bản ghi hoàn chỉnh.

**Record-level completeness** khác **coverage completeness**: nếu hệ thống nguồn có 1.000 đơn nhưng đích chỉ nhận 900, tỷ lệ trường không NULL trong 900 đơn có thể 100% dù chỉ nhận được 90% số đơn kỳ vọng. Chỉ số bao phủ cần mẫu số là số đối tượng **đáng lẽ phải có** từ danh mục/đếm nguồn đáng tin cậy.

### 3.2. Validity và accuracy không dùng chung mẫu số tùy tiện

Validity có thể dựa vào miền giá trị, giới hạn số và quy tắc tương quan. Accuracy cần một **nguồn kiểm chứng độc lập** hoặc đối soát có phương pháp đã chấp thuận.

Ví dụ có 100 giao dịch cần đối soát, chỉ 80 giao dịch tìm được chứng từ; trong 80 có 78 giao dịch khớp:

- **Verified match rate trên tập đã đối soát**: 78 / 80 = 97,5%.
- **Strict verified accuracy coverage** trên toàn tập bắt buộc: 78 / 100 = 78%.
- **Unknown đối soát**: 20 / 100 = 20%.
- **Sai lệch đã chứng minh**: 2 / 100 = 2%.

Báo cáo chỉ “accuracy 97,5%” có thể gây hiểu nhầm nếu 20% dữ liệu chưa được xác minh; cần gắn tên metric và công bố tất cả mẫu số.

### 3.3. Uniqueness có nhiều cách đo

Giả sử bảng snapshot có sáu dòng với các khóa: **A, A, B, C, C, C**.

| Metric | Tử số / mẫu số | Kết quả |
|---|---|---|
| Tỷ lệ **khóa duy nhất** (mỗi khóa xuất hiện đúng một lần) | 1 khóa sạch (**B**) / 3 khóa (**A, B, C**) | **33,33%** |
| Tỷ lệ **dòng thuộc nhóm khóa không trùng** | 1 dòng của B / 6 dòng | **16,67%** |
| Tỷ lệ **dòng dư do trùng** | (2−1) + (3−1) = 3 dòng dư / 6 dòng | **50%** |

Cả ba đều hợp lệ nếu được đặt tên và định nghĩa rõ; không được gọi chung là “tỷ lệ trùng 50%” mà không giải thích. Với bảng **event history**, khóa duy nhất có thể là **event_id** hoặc **(order_id, event_sequence)**, không phải **order_id**.

### 3.4. Timeliness: đúng cửa sổ, đúng thời điểm

Tùy mục tiêu, mẫu số có thể gồm:

- **Sự kiện đã phát sinh** trong khoảng thời gian quy định, đối chiếu với log nguồn để biết sự kiện bị mất.
- **Sự kiện đã tới pipeline** trong một batch, dùng để phân tích độ trễ của các bản ghi quan sát được; không đo được sự kiện hoàn toàn chưa tới.
- **Bản cập nhật sản phẩm dữ liệu** dự kiến theo lịch; dùng cho SLA freshness ở cấp batch, không phải SLA của từng sự kiện.

Nếu đánh giá “sự kiện nhận trong 5 phút” theo bản ghi:

~~~text
E = các sự kiện bắt buộc có SLA trong kỳ quan sát
P = các sự kiện có event_at và ingested_at hợp lệ,
    0 <= (ingested_at - event_at) <= 5 phút
F = các sự kiện có đủ thời gian nhưng độ trễ âm hoặc > 5 phút
Q = các sự kiện thuộc E thiếu thời gian để kết luận
~~~

Độ trễ âm cần cảnh báo sai đồng hồ/ánh xạ. Nếu nguồn không có thống kê sự kiện phát sinh, tỷ lệ trên bản ghi **đã nhận** phải ghi nhãn đúng, không được quảng bá thành tỷ lệ trên **toàn bộ sự kiện kỳ vọng**.

## 4. Ví dụ dữ liệu và tính tay trước khi viết SQL

Giả định dữ liệu là **snapshot đơn hàng**, mỗi **order_id** có đúng một dòng tại ngày 05/11/2026. Trong ví dụ, người dùng báo cáo muốn đo mức độ sẵn sàng của **đơn sản xuất còn hoạt động** từ kênh WEB và APP.

Quy ước:

- **S:** ngày snapshot 05/11/2026, kênh WEB hoặc APP, **is_test = false**, **order_state = ACTIVE**.
- **E:** trong S, các đơn có **payment_state = PAID**.
- **R1 (Completeness):** đơn PAID phải có **payment_reference** không NULL, không rỗng sau phép trim dấu cách theo hợp đồng.
- **R2 (Timeliness):** đơn PAID phải có **event_at** và **ingested_at**, thời gian nhận chậm không quá 5 phút và không âm.
- Trạng thái **PENDING/FAILED**: không áp dụng R1/R2. Trạng thái NULL hoặc chưa biết: **UNKNOWN_ELIGIBILITY**.

### 4.1. Bộ dữ liệu giả lập

| Đơn | Kênh | Test? | Trạng thái đơn | Thanh toán | Reference | Độ trễ | Kết luận chính |
|---|---|---|---|---|---|---|---|
| O101 | WEB | Không | ACTIVE | PAID | TX101 | 2 phút | Đạt R1, R2 |
| O102 | APP | Không | ACTIVE | PAID | NULL | 3 phút | Vi phạm R1 |
| O103 | WEB | Không | ACTIVE | PENDING | NULL | 4 phút | Không áp dụng |
| O104 | WEB | Không | ACTIVE | PAID | TX104 | 9 phút | Vi phạm R2 |
| O105 | WEB | **Có** | ACTIVE | PAID | NULL | 2 phút | Ngoài scope: đơn thử |
| O106 | APP | Không | **CANCELLED** | PAID | NULL | 2 phút | Ngoài scope: đơn hủy |
| O107 | APP | Không | ACTIVE | PAID | TX107 | 4 phút | Đạt R1, R2 |
| O108 | WEB | Không | ACTIVE | PAID | Chuỗi rỗng | **5 phút** | Vi phạm R1; đạt R2 tại ranh giới |
| O109 | APP | Không | ACTIVE | FAILED | NULL | 3 phút | Không áp dụng |
| O110 | WEB | Không | ACTIVE | PAID | TX110 | Không tính được: thiếu event_at | R1 đạt; R2 UNKNOWN |
| O111 | APP | Không | ACTIVE | PAID | TX111 | 6 phút | Vi phạm R2 |
| O112 | WEB | Không | ACTIVE | **NULL** | TX112 | 1 phút | Không biết có thuộc E hay không |

Từ 12 dòng đầu vào:

- **Ngoài scope:** 2 dòng O105 và O106 ⇒ **|S| = 10**.
- **Không áp dụng R1/R2:** O103, O109 ⇒ **2**.
- **Không biết đủ điều kiện:** O112 ⇒ **1**.
- **Đủ điều kiện E (PAID):** O101, O102, O104, O107, O108, O110, O111 ⇒ **D = 7**.
- **R1:** P = 5 (O101, O104, O107, O110, O111), F = 2 (O102, O108), Q = 0 ⇒ **5/7 = 71,43%**.
- **R2:** P = 4 (O101, O102, O107, O108), F = 2 (O104, O111), Q = 1 (O110) ⇒ **4/7 = 57,14%**.
- **Đạt đồng thời R1 và R2:** O101, O107 ⇒ **2/7 = 28,57%**. O110 không thể coi là đạt cả hai chỉ vì R1 đạt.

Cần theo dõi riêng **1/10 = 10%** bản ghi thuộc S có trạng thái thanh toán chưa xác định. Đây là số đo mức độ rõ ràng của **điều kiện áp dụng**, không phải tỷ lệ lỗi reference.

## 5. Triển khai SQL với tử số, mẫu số và trạng thái rõ ràng

Các truy vấn sử dụng **PostgreSQL**. Mẫu có dữ liệu đủ nhỏ để đối chiếu bằng tay. Dùng bảng tạm để không cần thay đổi hệ thống thật.

### 5.1. Chuẩn bị dữ liệu

~~~sql
CREATE TEMP TABLE order_snapshot (
    order_id           text,
    snapshot_date      date,
    channel            text,
    is_test            boolean,
    order_state        text,
    payment_state      text,
    payment_reference  text,
    event_at           timestamptz,
    ingested_at        timestamptz
);

INSERT INTO order_snapshot VALUES
('O101', DATE '2026-11-05', 'WEB', false, 'ACTIVE', 'PAID',    'TX101',
 TIMESTAMPTZ '2026-11-05 08:00:00+07', TIMESTAMPTZ '2026-11-05 08:02:00+07'),
('O102', DATE '2026-11-05', 'APP', false, 'ACTIVE', 'PAID',    NULL,
 TIMESTAMPTZ '2026-11-05 08:00:00+07', TIMESTAMPTZ '2026-11-05 08:03:00+07'),
('O103', DATE '2026-11-05', 'WEB', false, 'ACTIVE', 'PENDING', NULL,
 TIMESTAMPTZ '2026-11-05 08:00:00+07', TIMESTAMPTZ '2026-11-05 08:04:00+07'),
('O104', DATE '2026-11-05', 'WEB', false, 'ACTIVE', 'PAID',    'TX104',
 TIMESTAMPTZ '2026-11-05 08:00:00+07', TIMESTAMPTZ '2026-11-05 08:09:00+07'),
('O105', DATE '2026-11-05', 'WEB', true,  'ACTIVE', 'PAID',    NULL,
 TIMESTAMPTZ '2026-11-05 08:00:00+07', TIMESTAMPTZ '2026-11-05 08:02:00+07'),
('O106', DATE '2026-11-05', 'APP', false, 'CANCELLED', 'PAID',  NULL,
 TIMESTAMPTZ '2026-11-05 08:00:00+07', TIMESTAMPTZ '2026-11-05 08:02:00+07'),
('O107', DATE '2026-11-05', 'APP', false, 'ACTIVE', 'PAID',    'TX107',
 TIMESTAMPTZ '2026-11-05 08:00:00+07', TIMESTAMPTZ '2026-11-05 08:04:00+07'),
('O108', DATE '2026-11-05', 'WEB', false, 'ACTIVE', 'PAID',    '',
 TIMESTAMPTZ '2026-11-05 08:00:00+07', TIMESTAMPTZ '2026-11-05 08:05:00+07'),
('O109', DATE '2026-11-05', 'APP', false, 'ACTIVE', 'FAILED',  NULL,
 TIMESTAMPTZ '2026-11-05 08:00:00+07', TIMESTAMPTZ '2026-11-05 08:03:00+07'),
('O110', DATE '2026-11-05', 'WEB', false, 'ACTIVE', 'PAID',    'TX110',
 NULL, TIMESTAMPTZ '2026-11-05 08:02:00+07'),
('O111', DATE '2026-11-05', 'APP', false, 'ACTIVE', 'PAID',    'TX111',
 TIMESTAMPTZ '2026-11-05 08:00:00+07', TIMESTAMPTZ '2026-11-05 08:06:00+07'),
('O112', DATE '2026-11-05', 'WEB', false, 'ACTIVE', NULL,      'TX112',
 TIMESTAMPTZ '2026-11-05 08:00:00+07', TIMESTAMPTZ '2026-11-05 08:01:00+07');
~~~

### 5.2. Đánh dấu từng bản ghi trước khi tổng hợp

Một cách triển khai an toàn là **phân loại trạng thái theo quy tắc thành các nhãn loại trừ nhau**, sau đó mới đếm:

~~~sql
WITH scope AS (
    SELECT *
    FROM order_snapshot
    WHERE snapshot_date = DATE '2026-11-05'
      AND channel IN ('WEB', 'APP')
      AND is_test IS FALSE
      AND order_state = 'ACTIVE'
),
classified AS (
    SELECT
        order_id,
        channel,
        CASE
            WHEN payment_state = 'PAID' THEN 'ELIGIBLE'
            WHEN payment_state IN ('PENDING', 'FAILED')
                THEN 'NOT_APPLICABLE'
            ELSE 'UNKNOWN_ELIGIBILITY'
        END AS applicability,
        CASE
            WHEN payment_state <> 'PAID' OR payment_state IS NULL
                THEN NULL
            WHEN payment_reference IS NOT NULL
              AND btrim(payment_reference) <> '' THEN 'PASS'
            ELSE 'FAIL'
        END AS reference_result,
        CASE
            WHEN payment_state <> 'PAID' OR payment_state IS NULL
                THEN NULL
            WHEN event_at IS NULL OR ingested_at IS NULL THEN 'UNKNOWN'
            WHEN ingested_at >= event_at
             AND ingested_at - event_at <= interval '5 minutes'
                THEN 'PASS'
            ELSE 'FAIL'
        END AS timeliness_result
    FROM scope
)
SELECT *
FROM classified
ORDER BY order_id;
~~~

Tại đây **NULL result** là “không xét rule trên bản ghi đó”, không phải “rule đã PASS”. Dữ liệu có **payment_state** ngoài tập cho phép sẽ được xếp **UNKNOWN_ELIGIBILITY**, kể cả khi có reference; không suy diễn trạng thái từ reference.

Ở dữ liệu thật, trường điều kiện scope như **is_test** hoặc **order_state** cũng có thể NULL. Trong ví dụ, **is_test IS FALSE** và **order_state = ACTIVE** sẽ bỏ những bản ghi không rõ scope. Trước khi vận hành, cần thêm phép đo **UNKNOWN_SCOPE** và chính sách xử lý các bản ghi đó thay vì để chúng biến mất trong báo cáo.

### 5.3. Tính đồng thời hai chỉ số

~~~sql
WITH scope AS (
    SELECT *
    FROM order_snapshot
    WHERE snapshot_date = DATE '2026-11-05'
      AND channel IN ('WEB', 'APP')
      AND is_test IS FALSE
      AND order_state = 'ACTIVE'
),
counts AS (
    SELECT
        count(*) AS scope_rows,
        count(*) FILTER (
            WHERE payment_state = 'PAID'
        ) AS eligible_paid,
        count(*) FILTER (
            WHERE payment_state IN ('PENDING', 'FAILED')
        ) AS not_applicable,
        count(*) FILTER (
            WHERE payment_state IS NULL
               OR payment_state NOT IN ('PAID', 'PENDING', 'FAILED')
        ) AS unknown_eligibility,
        count(*) FILTER (
            WHERE payment_state = 'PAID'
              AND payment_reference IS NOT NULL
              AND btrim(payment_reference) <> ''
        ) AS reference_pass,
        count(*) FILTER (
            WHERE payment_state = 'PAID'
              AND (payment_reference IS NULL
                   OR btrim(payment_reference) = '')
        ) AS reference_fail,
        count(*) FILTER (
            WHERE payment_state = 'PAID'
              AND event_at IS NOT NULL
              AND ingested_at IS NOT NULL
              AND ingested_at >= event_at
              AND ingested_at - event_at <= interval '5 minutes'
        ) AS timely_pass,
        count(*) FILTER (
            WHERE payment_state = 'PAID'
              AND event_at IS NOT NULL
              AND ingested_at IS NOT NULL
              AND (ingested_at < event_at
                   OR ingested_at - event_at > interval '5 minutes')
        ) AS timely_fail,
        count(*) FILTER (
            WHERE payment_state = 'PAID'
              AND (event_at IS NULL OR ingested_at IS NULL)
        ) AS timely_unknown
    FROM scope
)
SELECT
    *,
    round(100.0 * reference_pass / nullif(eligible_paid, 0), 2)
        AS reference_pass_pct,
    round(100.0 * timely_pass / nullif(eligible_paid, 0), 2)
        AS timely_strict_pass_pct,
    round(100.0 * timely_unknown / nullif(eligible_paid, 0), 2)
        AS timely_unknown_pct
FROM counts;
~~~

**Kết quả kỳ vọng:**

| scope_rows | eligible_paid | not_applicable | unknown_eligibility | reference_pass | reference_fail | timely_pass | timely_fail | timely_unknown |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 10 | 7 | 2 | 1 | 5 | 2 | 4 | 2 | 1 |

Các tỷ lệ tương ứng là **71,43%** đạt reference, **57,14%** đạt kịp thời theo định nghĩa nghiêm ngặt, **14,29%** chưa thể đánh giá kịp thời. Có thể kiểm tra bất biến:

~~~text
eligible_paid = reference_pass + reference_fail
7             = 5 + 2

eligible_paid = timely_pass + timely_fail + timely_unknown
7             = 4 + 2 + 1

scope_rows = eligible_paid + not_applicable + unknown_eligibility
10         = 7 + 2 + 1
~~~

Nếu bất kỳ đẳng thức nào không đúng, mô hình phân loại đang bỏ sót hoặc đếm trùng đối tượng. Đây là phép kiểm tra hữu ích để phát hiện lỗi **của chính hệ thống đo lường**.

### 5.4. Phân khúc và cách cộng gộp chỉ số

~~~sql
WITH scope AS (
    SELECT *
    FROM order_snapshot
    WHERE snapshot_date = DATE '2026-11-05'
      AND channel IN ('WEB', 'APP')
      AND is_test IS FALSE
      AND order_state = 'ACTIVE'
)
SELECT
    channel,
    count(*) FILTER (WHERE payment_state = 'PAID') AS denominator,
    count(*) FILTER (
        WHERE payment_state = 'PAID'
          AND payment_reference IS NOT NULL
          AND btrim(payment_reference) <> ''
    ) AS numerator,
    round(
        100.0 * count(*) FILTER (
            WHERE payment_state = 'PAID'
              AND payment_reference IS NOT NULL
              AND btrim(payment_reference) <> ''
        )
        / nullif(count(*) FILTER (WHERE payment_state = 'PAID'), 0),
        2
    ) AS pass_pct
FROM scope
GROUP BY channel
ORDER BY channel;
~~~

Kết quả: **APP = 2/3 = 66,67%**; **WEB = 3/4 = 75%**. Tỷ lệ gộp đúng là:

~~~text
Tổng tử số / tổng mẫu số = (2 + 3) / (3 + 4) = 5/7 = 71,43%
~~~

Trung bình số học không trọng số của hai tỷ lệ gốc **2/3** và **3/4** bằng khoảng **70,83%**, **không bằng** tỷ lệ trên toàn bộ đơn. Hãy lưu **tử số, mẫu số và số lượng UNKNOWN**, rồi mới tính tỷ lệ tại cấp dashboard. Không trung bình trực tiếp các phần trăm nếu các phân khúc có quy mô khác nhau.

### 5.5. Trường hợp không có mẫu số

~~~sql
WITH c AS (
    SELECT
        count(*) FILTER (WHERE payment_state = 'PAID') AS d,
        count(*) FILTER (
            WHERE payment_state = 'PAID'
              AND payment_reference IS NOT NULL
              AND btrim(payment_reference) <> ''
        ) AS p
    FROM order_snapshot
    WHERE snapshot_date = DATE '2026-11-06'
)
SELECT p, d,
       round(100.0 * p / nullif(d, 0), 2) AS pass_pct,
       CASE WHEN d = 0 THEN 'N_A_ZERO_ELIGIBLE'
            ELSE 'EVALUATED' END AS metric_state
FROM c;
~~~

Vì mẫu chỉ có snapshot ngày **05/11/2026**, truy vấn ngày **06/11/2026** trả về **P = 0, D = 0, pass_pct = NULL**. Đừng dùng **COALESCE(pass_pct, 100)**; cần kiểm tra xem ngày đó thực sự không có đơn PAID hay pipeline chưa gửi dữ liệu.

## 6. Hiện thực cùng định nghĩa bằng Java 17

Nếu hệ thống Java cần kiểm tra ở ingestion hoặc trước khi giao dữ liệu cho consumer, hãy dùng **cùng điều kiện scope và eligibility** như SQL. Ví dụ dưới đây triển khai hai metric R1/R2 trên các đối tượng đã giải mã từ dữ liệu đầu vào.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Optional;

public final class PaymentQualityMetrics {
    public record Order(
            String orderId,
            boolean isTest,
            String orderState,
            String paymentState,
            String paymentReference,
            Instant eventAt,
            Instant ingestedAt) {}

    public record Results(
            long scope,
            long eligible,
            long notApplicable,
            long unknownEligibility,
            long refPass,
            long refFail,
            long timelyPass,
            long timelyFail,
            long timelyUnknown) {

        public boolean countsConsistent() {
            return scope == eligible + notApplicable + unknownEligibility
                && eligible == refPass + refFail
                && eligible == timelyPass + timelyFail + timelyUnknown;
        }

        public Optional<BigDecimal> refPassPercent() {
            return percent(refPass, eligible);
        }

        public Optional<BigDecimal> timelyPassPercent() {
            return percent(timelyPass, eligible);
        }
    }

    private static Optional<BigDecimal> percent(long pass, long denominator) {
        if (denominator == 0) {
            return Optional.empty(); // N/A; không phải 100%
        }
        return Optional.of(BigDecimal.valueOf(pass)
            .multiply(BigDecimal.valueOf(100))
            .divide(BigDecimal.valueOf(denominator), 2, RoundingMode.HALF_UP));
    }

    public static Results measure(List<Order> rows) {
        long scope = 0;
        long eligible = 0;
        long notApplicable = 0;
        long unknownEligibility = 0;
        long refPass = 0;
        long refFail = 0;
        long timelyPass = 0;
        long timelyFail = 0;
        long timelyUnknown = 0;

        // Giả định rows đã được chọn đúng snapshot_date và channel như SQL.
        for (Order row : rows) {
            if (row.isTest() || !"ACTIVE".equals(row.orderState())) {
                continue;
            }

            scope++;
            if ("PENDING".equals(row.paymentState())
                    || "FAILED".equals(row.paymentState())) {
                notApplicable++;
                continue;
            }
            if (!"PAID".equals(row.paymentState())) {
                unknownEligibility++;
                continue;
            }

            eligible++;
            // Cùng quy ước với btrim(text) mặc định: bỏ dấu cách ASCII ở hai đầu.
            if (row.paymentReference() != null
                    && !row.paymentReference().replaceAll("^ +| +$", "").isEmpty()) {
                refPass++;
            } else {
                refFail++;
            }

            if (row.eventAt() == null || row.ingestedAt() == null) {
                timelyUnknown++;
            } else {
                Duration lag = Duration.between(
                        row.eventAt(), row.ingestedAt());
                if (!lag.isNegative()
                        && lag.compareTo(Duration.ofMinutes(5)) <= 0) {
                    timelyPass++;
                } else {
                    timelyFail++;
                }
            }
        }

        Results result = new Results(
            scope, eligible, notApplicable, unknownEligibility,
            refPass, refFail, timelyPass, timelyFail, timelyUnknown);
        if (!result.countsConsistent()) {
            throw new IllegalStateException("Invalid metric partition");
        }
        return result;
    }
}
~~~

**Giới hạn của ví dụ Java:** Hàm nhận một danh sách đã lọc **ngày snapshot và kênh**; production phải dùng cùng tiêu chí với SQL. Kiểu **boolean isTest** không biểu diễn được “không biết có phải bản ghi thử không”; nếu nguồn cho phép NULL, hãy dùng **Boolean** hoặc một enum ba trạng thái, đo riêng **UNKNOWN_SCOPE**, rồi quyết định chính sách. Tương tự, một **order_id** lặp phải được xử lý theo grain đã phê duyệt trước khi tính metric.

Khi chạy streaming nhiều phân vùng, không cộng các state một cách tùy tiện: cần tránh cộng hai lần sự kiện replay, xác định thời điểm chốt cửa sổ và bảo đảm kết quả theo **metric version**. Java cũng không thể chứng minh trạng thái thanh toán chính xác nếu không đối soát nguồn đáng tin cậy.

## 7. Các bẫy mẫu số thường gặp trong dự án thực tế

| Bẫy | Hệ quả | Cách phòng |
|---|---|---|
| **Chỉ đếm bản ghi parse thành công** | Các dòng sai định dạng biến mất; tỷ lệ đạt tăng giả | Đếm đầu vào, parse fail, quarantine, đầu ra |
| **Chỉ tính bản ghi không NULL** | Completeness mặc nhiên 100% | NULL/blank phải được xét trong E |
| **JOIN một-nhiều rồi đếm hàng** | Đơn nhiều dòng hàng bị nhân trọng số | Chọn grain và tạo bảng trung gian theo khóa đúng |
| **Loại UNKNOWN khỏi mẫu số mà không báo** | Accuracy hoặc timeliness có vẻ tốt khi thiếu dữ liệu | Công bố **P, F, Q, D**, observed và strict rate |
| **Gọi NOT_APPLICABLE là PASS** | Đơn không thuộc quy tắc làm tỷ lệ đạt cao giả | Đếm N/A riêng theo đúng điều kiện |
| **Thay đổi điều kiện scope theo thời gian** | Biểu đồ xu hướng mất tính so sánh | Lưu phiên bản định nghĩa, ghi chú điểm thay đổi |
| **Cộng trung bình tỷ lệ nhiều nhóm** | Sai tỷ lệ tổng; nhóm nhỏ có trọng số ngang nhóm lớn | Cộng tử số/mẫu số rồi mới chia |
| **Đếm trùng bản ghi replay** | Tỷ lệ phụ thuộc số lần pipeline chạy | Idempotency, khóa sự kiện, chính sách dedup |
| **Dùng timestamp nhận thay event time** | Độ trễ bị đo sai; sự kiện đến muộn bị xem là đúng hạn | Hợp đồng timestamp, timezone và clock skew |
| **Xem D = 0 như đã đạt** | Pipeline ngưng vẫn xuất báo cáo “100% chất lượng” | Trạng thái N/A và chỉ số volume/freshness riêng |

### 7.1. Cửa sổ quan sát và dữ liệu đến muộn

Cần công bố rõ phép đo theo **event time**, **ingestion time** hay **snapshot time**. Ví dụ: một sự kiện của ngày 05/11 đến ngày 06/11 làm tăng mẫu số ngày 05/11 nếu đo theo **event time**. Nếu kết quả ngày 05/11 đã phát hành, phải xác định:

- **Watermark/grace period:** chờ thêm bao lâu trước khi chốt?
- **Tạm tính hay chính thức:** dashboard có đánh dấu kỳ chưa hoàn chỉnh không?
- **Backfill/correction:** có cập nhật lại tử số và mẫu số của kỳ cũ không?
- **Tính lại idempotent:** một sự kiện replay có bị đếm nhiều lần không?

Lưu cả **effective window**, **snapshot/build version**, **metric version**, **computed_at** và trạng thái **provisional/final** để người dùng so sánh số liệu cùng nền tảng.

### 7.2. Đo tỷ lệ theo mẫu và tính bất định

Với dữ liệu lớn, có thể profiling theo mẫu. Khi đó tử số/mẫu số là **trên mẫu**, không tự suy ra là tỷ lệ chính xác trên toàn nguồn. Nếu lấy mẫu phân tầng với tỷ lệ lấy mẫu khác nhau, cần cân nhắc **trọng số**, phạm vi suy luận và khoảng tin cậy. Các kiểm soát quan trọng như phát lệnh giao hàng hoặc đối soát tài chính có thể cần kiểm tra toàn bộ từng đối tượng thay vì chỉ dựa trên mẫu.

Đừng dùng cỡ mẫu nhỏ để kết luận một quy tắc “đạt 100%”. Báo cáo nên có **N**, phương pháp chọn mẫu, khoảng thời gian, độ bao phủ và giới hạn.

## 8. Biến phép đo thành chính sách xử lý và giám sát

Một metric chỉ hữu ích khi người vận hành biết **khi nào phải hành động**. Với mỗi quy tắc nên có:

1. **Metric contract:** ID/version, mô tả, consumer, owner, grain, scope S, E, P/F/Q, ngoại lệ và công thức.
2. **Threshold và severity:** ngưỡng theo rủi ro nghiệp vụ. Ví dụ một đơn thiếu xác thực thanh toán có thể phải **giữ ngay**, dù tỷ lệ toàn batch vẫn cao.
3. **Kênh thực thi:** SQL kiểm tra theo lô, Java kiểm tra khi nhận hoặc trước quyết định, đối soát với hệ thống nguồn.
4. **Cơ chế xử lý:** mã lỗi, quarantine, cảnh báo, sửa nguồn, backfill, xác nhận kết quả và phục hồi luồng.
5. **Bằng chứng kiểm toán:** P/F/Q/D, số lượng bị loại và chưa rõ eligibility, nhóm dữ liệu, mốc chốt, phiên bản quy tắc, thay đổi bất thường.

Bảng vận hành nên lưu **tử số, mẫu số và các bucket đếm** thay vì chỉ lưu một số phần trăm:

~~~yaml
metric_id: PAID_REFERENCE_COMPLETENESS
metric_version: 1
data_product: order_snapshot
grain: one_order_per_snapshot
window: "2026-11-05"
scope: "is_test=false AND order_state=ACTIVE AND channel IN (WEB,APP)"
eligibility: "payment_state=PAID"
pass_condition: "payment_reference IS NOT NULL AND not blank"
denominator: 7
numerator_pass: 5
count_fail: 2
count_unknown: 0
count_not_applicable: 2
count_unknown_eligibility: 1
count_out_of_scope: 2
pass_percentage: 71.43
state: EVALUATED
~~~

Đây là **mẫu báo cáo cho dữ liệu ví dụ**, không phải file cấu hình chạy tự động. Không được thay metadata đầu vào của module để mô phỏng định nghĩa metric.

### 8.1. Cần cảnh báo theo cả tỷ lệ và lượng dữ liệu

Ví dụ một pipeline thường nhận 10.000 sự kiện/ngày. Hôm nay chỉ nhận 10 sự kiện, cả 10 đều đúng format. **Pass rate = 100% trên những gì quan sát được** nhưng pipeline có thể đã đánh mất gần như toàn bộ nguồn. Theo dõi thêm:

- **Input count** và **expected count** (nếu có nguồn đáng tin cậy).
- **Scope count, eligible count, excluded count**, unknown eligibility và số ở quarantine.
- **Strict pass/fail/unknown rate** theo từng quy tắc và phân khúc.
- **Freshness, độ trễ, tỷ lệ bản ghi đến sau cửa sổ**, lần chạy thành công cuối cùng.
- **Biến động bất thường** so với cùng giờ, ngày và nguồn; lưu ý seasonality.

Đặt một cảnh báo tỉ lệ 2% nhưng bỏ qua **số lượng** có thể bỏ lỡ một sự cố nghiêm trọng ở quy mô nhỏ hoặc quá ồn ở quy mô lớn. Cần phối hợp với chủ quyết định để định nghĩa ngưỡng theo **giá trị nghiệp vụ và khả năng khắc phục**, không áp cứng một tỷ lệ cho mọi trường.

## 9. Bài tập thực hành

### Bài 1. Chọn đúng mẫu số

Một bảng có 2.000 đơn đã được tiếp nhận. Trong đó có 100 đơn TEST, 200 đơn CANCELLED (không trùng TEST), và trong 1.700 đơn ACTIVE thật có 600 đơn PAID, 1.000 đơn PENDING/FAILED và 100 đơn không rõ trạng thái. Trong 600 đơn PAID, 570 đơn có payment reference không rỗng.

Hãy xác định **scope S**, **eligible E**, tử số, mẫu số và tỷ lệ completeness reference. Giải thích vì sao không dùng mẫu số 2.000 hoặc 1.700 cho phép đo này.

### Bài 2. Khác biệt strict và observed

Một luồng đối soát có 100 giao dịch bắt buộc kiểm tra. Đã xác minh 72 giao dịch khớp và 8 giao dịch lệch; còn 20 giao dịch chưa nhận được bằng chứng. Hãy tính **strict match rate**, **failure rate**, **unknown rate** và **observed match rate**.

### Bài 3. Hai cách đo tính duy nhất

Một tập bản ghi snapshot có các khóa **A, A, B, C, C, C**. Tính tỷ lệ khóa chỉ xuất hiện một lần và tỷ lệ dòng dư do trùng. Nêu khóa và grain cần làm rõ trước khi áp dụng trong bảng lịch sử sự kiện.

### Bài 4. Quy tắc kết hợp

Với 12 đơn ví dụ ở mục 4, có bao nhiêu đơn thuộc diện kiểm tra **đạt cả R1 và R2**? Một đơn R1 đạt nhưng R2 UNKNOWN có được tính là đạt hợp đồng kết hợp không?

### Bài 5. Rà soát SQL lỗi

Hãy sửa tư duy trong truy vấn:

~~~sql
SELECT
    count(*) FILTER (WHERE payment_reference IS NOT NULL)::numeric
    / nullif(count(*), 0) AS completeness
FROM order_snapshot
WHERE payment_reference IS NOT NULL
  AND payment_state = 'PAID';
~~~

Đâu là bộ lọc làm mất bản ghi vi phạm? Còn thiếu những yếu tố nào để báo cáo có thể so sánh theo thời gian?

### Đáp án gợi ý

1. **S = 1.700**, **E = 600**, **P = 570**, **D = 600**, completeness = **95%**; 100 đơn chưa rõ trạng thái phải đo **UNKNOWN_ELIGIBILITY** riêng. Mẫu số 2.000 chứa đối tượng ngoài scope; 1.700 chứa các đơn mà quy tắc reference không áp dụng.
2. **Strict = 72/100 = 72%**; **failure = 8/100 = 8%**; **unknown = 20/100 = 20%**; **observed = 72/80 = 90%**. Chỉ báo 90% mà không nêu 20 chưa xác minh sẽ gây hiểu sai.
3. Tỷ lệ khóa duy nhất **1/3 = 33,33%**; dòng dư do trùng **3/6 = 50%**. Bảng lịch sử cần khóa sự kiện hoặc khóa ghép phù hợp, không tự coi mọi order_id lặp là sai.
4. Chỉ **O101 và O107**, tức **2/7 = 28,57%**. UNKNOWN ở R2 không được coi là đã chứng minh đạt.
5. Truy vấn đưa **payment_reference IS NOT NULL** vào WHERE, nên loại bản ghi lỗi khỏi mẫu số. Cần lọc scope theo snapshot/nghiệp vụ, đặt **payment_state = PAID** trong điều kiện E, đưa kiểm tra reference vào **tử số** (kể cả blank), báo **D, P, F, Q**, phiên bản quy tắc, thời gian và xử lý **D = 0**.

## 10. Checklist cho một phép đo đáng tin cậy

- [ ] Đã xác định **consumer, mục đích sử dụng và quyết định cần bảo vệ**.
- [ ] Đã định nghĩa **sản phẩm dữ liệu, grain, khóa, snapshot/cửa sổ và timezone**.
- [ ] Đã mô tả **scope S** và cách đếm đối tượng ngoài scope.
- [ ] Đã mô tả **điều kiện E** độc lập với kết quả kiểm tra.
- [ ] Đã ghi rõ **tử số, mẫu số, PASS, FAIL, UNKNOWN, NOT_APPLICABLE, UNKNOWN_ELIGIBILITY**.
- [ ] Đã kiểm tra bất biến **D = P + F + Q** và các nhóm scope phân hoạch đầy đủ.
- [ ] Đã định nghĩa **D = 0 là N/A**, không tự thay bằng 100%.
- [ ] Đã phân biệt **bản ghi quan sát được** và **bản ghi kỳ vọng từ nguồn**.
- [ ] Đã xem xét **NULL, chuỗi rỗng, dữ liệu trùng, JOIN nhiều-một, replay và late arrivals**.
- [ ] Đã tổng hợp theo **tổng tử số / tổng mẫu số**, không lấy trung bình phần trăm tùy tiện.
- [ ] Đã lưu **phiên bản phép đo, người sở hữu, ngưỡng, tác động và hành động xử lý**.
- [ ] Đã bổ sung **volume, freshness, unknown và quarantine** vào bảng giám sát để phát hiện việc tỷ lệ “đẹp” do thiếu dữ liệu.

**Kết luận:** Mô hình đo lường DATA_QUALITY bắt đầu từ **đơn vị đếm và tập bản ghi đủ điều kiện**, rồi mới xác định tử số, mẫu số và công thức. Khi công khai cả PASS, FAIL, UNKNOWN, các trường hợp không áp dụng và số bản ghi ngoài phạm vi, kết quả SQL/Java mới có thể được kiểm chứng, so sánh, giám sát và sử dụng an toàn để quyết định xử lý dữ liệu.
