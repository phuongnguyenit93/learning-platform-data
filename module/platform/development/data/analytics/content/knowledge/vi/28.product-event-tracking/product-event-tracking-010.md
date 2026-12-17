# Ước lượng phần hành trình không quan sát được do giới hạn thu thập

Trong phân tích hành vi sản phẩm, **không nhìn thấy một sự kiện** không đồng nghĩa sự kiện ấy **không xảy ra**. Một người tìm thuê có thể xem chi tiết tin đăng, mở biểu mẫu liên hệ hoặc gửi yêu cầu thành công nhưng một phần sự kiện phía trình duyệt không đến hệ thống phân tích vì không đồng ý thu thập, chặn tracker, mất mạng, đóng ứng dụng quá sớm, lỗi SDK, đổi thiết bị hoặc thời gian đồng bộ. Nếu coi mọi bước không được ghi nhận là **“người dùng rời hành trình”**, biểu đồ funnel và khuyến nghị tối ưu sản phẩm có thể sai lệch.

Chương **Theo dõi sự kiện sản phẩm** của **DATA_ANALYTICS** không chỉ dạy đặt tên event: người phân tích cần chuyển câu hỏi kinh doanh thành **kế hoạch đo lường với vùng mù rõ ràng**, dùng Python hoặc R để lượng hóa độ bao phủ, phân tích độ nhạy, kiểm tra giả định và trình bày **khoảng giá trị có thể xảy ra** thay vì tự tạo một chuỗi click không có bằng chứng.

Bài tập trung vào câu hỏi:

> **“Trong một tập hành trình có mẫu số được biết từ một nguồn hợp lệ, chúng ta nhìn thấy bao nhiêu bước, còn bao nhiêu bước có thể đã xảy ra nhưng không được ghi nhận, và mức độ chắc chắn của ước lượng đến đâu?”**

Toàn bộ số liệu dưới đây là **dữ liệu học tập tự tạo của một nền tảng cho thuê giả định**, không phải log nội bộ hay bằng chứng về mức thất thoát tracking tại bất kỳ doanh nghiệp nào. Các kỹ thuật suy luận chỉ được dùng trên dữ liệu mà tổ chức **có quyền thu thập và xử lý**; “lấp vùng mù” không có nghĩa tìm cách né consent, fingerprint hay theo dõi cá nhân đã chọn không tham gia.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **hành trình thực**, **hành trình được ghi nhận** và **phần hoàn toàn chưa biết**.
2. Tách **không phát sinh hành vi**, **không instrument**, **không thu thập được**, **không đủ thời gian**, **chưa đồng bộ** và **không được phép thu thập**.
3. Định nghĩa **đơn vị**, **tập đủ điều kiện**, **cửa sổ quan sát**, **nguồn mẫu số**, **khóa sự kiện** và **trạng thái completeness**.
4. Tính **coverage theo thiết bị/kênh**, so số event phía client với kết quả phía server và nhận diện thiên lệch chọn lọc.
5. Tạo **cận dưới–cận trên** cho tỷ lệ đi qua một bước khi biết có một tập hành trình chưa quan sát được.
6. Ước lượng theo giả định **MCAR/MAR**, trọng số nghịch xác suất quan sát (**IPW**) và biết khi nào giả định **MNAR** khiến một số tham số không nhận dạng được.
7. Dùng **biến neo quan sát đáng tin** (*anchor*, ví dụ kết quả server-side) để kiểm tra giả định về dữ liệu thiếu, nhưng không tự coi anchor là bản ghi đầy đủ mọi bước.
8. Phân biệt **đếm event**, **đếm người/hành trình**, **đường đi**, **funnel có thứ tự** và tỷ lệ chuyển đổi của tập có đủ telemetry.
9. Trình bày kịch bản, độ nhạy, điều kiện riêng cho phân khúc và giới hạn khi **mẫu số toàn bộ vũ trụ cũng không biết**.
10. Viết phân tích minh họa bằng **pandas/NumPy**, **base R** và mẫu **SQL** bảo toàn các trạng thái unknown.
11. Bảo vệ quyền riêng tư: suy luận tổng hợp hợp pháp, không dùng dữ liệu bị từ chối thu thập để tái dựng hành trình từng người.
12. Chuyển kết quả thành **quyết định sản phẩm có điều kiện**, chỉ khẳng định điều mà bằng chứng hỗ trợ.

## 2. Bản đồ khái niệm: thực tế, sự kiện và vùng mù

Gọi `J_i` là **hành trình thực** của đơn vị `i`, gồm các hoạt động có thể xảy ra trên sản phẩm. Gọi `O_i` là **phần quan sát được**, tạo bởi các event mà hệ thống thu thập và ghép được đúng đơn vị, thời điểm. Thường:

\[
O_i \subseteq J_i
\]

theo nghĩa các event hợp lệ chỉ là **một phần** hành vi thật. Tuy nhiên, cũng phải xét **event trùng, client retry, bot traffic và lỗi gắn danh tính**, vì chúng có thể tạo **false positives**: sự kiện được ghi nhận nhưng **không tương ứng** một hành vi/người hợp lệ.

Một công cụ tracking có thể trả về một mảng event đầy đủ về mặt kỹ thuật, nhưng vẫn không biết:

- Có bao nhiêu người **không hề tạo được event đầu tiên**?
- Bao nhiêu người thấy chi tiết tin nhưng event `listing_detail_viewed` bị chặn?
- Bao nhiêu sự kiện đã phát sinh nhưng **đến muộn** so với mốc chốt báo cáo?
- Bao nhiêu người chuyển ứng dụng/thiết bị và tạo **ID mới**?
- Bao nhiêu người **chủ động từ chối analytics** nên không thuộc phạm vi được phép quan sát?
- Bao nhiêu đơn vị không có **dấu vết server đầu vào** và vì thế **không nằm trong mẫu số**?

**Bài học chính:** một sự vắng mặt trong bảng event có thể mang nhiều ý nghĩa. Không quyết định **“drop-off”** chỉ bằng câu `WHERE event_name IS NULL`.

### 2.1. Chuỗi hành trình mục tiêu (giản lược)

Giả sử một luồng liên hệ có thể diễn ra như sau:

~~~mermaid
flowchart LR
    A["Server nhận request đầu tiên: tạo journey_id"] --> B["search_results_seen (client)"]
    B --> C["listing_detail_viewed (client)"]
    C --> D["contact_flow_opened (client)"]
    D --> E["contact_submit_clicked (client)"]
    E --> F["valid_contact_confirmed (server)"]
    G["Consent, trình duyệt, SDK, mạng, delivery"] -.-> B
    G -.-> C
    G -.-> D
    G -.-> E
~~~

Sơ đồ là **đường đi chủ đạo để học funnel**, không tuyên bố mọi giao dịch thật đều theo một đường cố định. Ví dụ, một người có thể mở tin từ liên kết đã lưu hoặc gửi yêu cầu qua một bề mặt sản phẩm khác. Trong dữ liệu thật, nếu không xác minh có **một protocol bắt buộc**, không được suy ngược “đã submit thì chắc chắn đã có đúng bốn event client này”.

### 2.2. Nơi mất khả năng nhìn thấy

| Lớp | Điều có thể xảy ra | Hậu quả |
| --- | --- | --- |
| **Instrumentation** | Không gắn event ở một phiên bản UI hoặc nhánh sản phẩm | Hành vi có thật, event không tồn tại |
| **Consent/chính sách** | Không được thu analytics hoặc không được liên kết định danh | Không được phép cố tái dựng dấu vết cá nhân |
| **Client runtime** | Ad blocker, SDK crash, script load lỗi, offline | Event mất từng bước hoặc toàn phiên |
| **Delivery** | Buffer chưa flush, retry trùng, gửi trễ, lỗi queue | Thiếu tạm thời hoặc đếm trùng |
| **Identity** | Cookie reset, đổi thiết bị, đăng nhập sau | Một hành trình bị tách hoặc nhiều hành trình gộp sai |
| **Join/data model** | Sai timezone, window, session key, join nhân hàng | Cả coverage và funnel có thể sai |
| **Server anchor** | Kết quả giao dịch server ghi nhận bằng đường khác | Có thể nhìn thấy **outcome** nhưng không thấy các bước trước |
| **Ngoài phạm vi quan sát** | Người chưa tạo bất kỳ request được phép đo nào | Không biết mẫu số nếu thiếu nguồn bên ngoài |

Phân tích phải **ghi nguồn** và **cửa sổ** cho từng loại event. Cùng tên “conversion” giữa client và server không bảo đảm có cùng định nghĩa và cơ sở pháp lý.

## 3. Các trạng thái không được gộp thành “không có event”

Một cột Boolean `event_seen` không đủ cho mọi trường hợp. Nên lưu tối thiểu:

| Trạng thái | Định nghĩa | Có thể kết luận event không xảy ra? |
| --- | --- | --- |
| `OBSERVED_TRUE` | Có event hợp lệ, đúng khóa và thời gian | **Có bằng chứng event xảy ra** theo định nghĩa |
| `VERIFIED_FALSE` | Được thu đầy đủ cho loại event/cửa sổ; không có event | **Có căn cứ** nói không xảy ra trong phạm vi theo dõi |
| `UNKNOWN_NO_COVERAGE` | Không có telemetry đáng tin cho cửa sổ | **Không** |
| `UNKNOWN_PARTIAL_COVERAGE` | Có vài event, nhưng không bảo đảm mọi bước được ghi | **Không** cho bước vắng mặt |
| `PENDING_WINDOW` | Chưa đủ thời gian theo dõi hoặc dữ liệu đang đến | **Không** |
| `LATE_OR_UNRESOLVED` | Có dữ liệu đến trễ/chưa khử trùng lặp | **Chưa** |
| `NOT_INSTRUMENTED` | Phiên bản/tính năng không phát loại event đó | **Không** |
| `NOT_COLLECTED_BY_POLICY` | Không có cơ sở cho phép thu thập | **Không được cố phục hồi ở cấp cá nhân** |

Trong tình huống học tập dưới đây, để minh họa được **cận định lượng**, ta giả định có thể xác minh **900 hành trình có telemetry client đầy đủ cho bốn loại sự kiện trong toàn cửa sổ**. Đây là một **giả định nhân tạo và mạnh**; thực tế có heartbeat **không đủ** để chứng minh từng event chưa được thấy là không xảy ra.

### 3.1. “Không thấy heartbeat” có phải một session chưa được tracking?

Không chắc. Một heartbeat vắng mặt có thể do không đủ quyền tracking, mạng lỗi, ứng dụng đóng trước khi event gửi, hoặc chưa bao giờ phát sinh phiên sử dụng theo định nghĩa. Muốn phân biệt cần:

1. Một **nguồn mẫu số độc lập và hợp lệ** nếu có.
2. Phiên bản SDK, consent state và logic instrument theo cửa sổ.
3. Trạng thái gửi/nhận sự kiện, queue retry, event timestamps.
4. Đánh giá sai sót riêng cho từng event và bề mặt sản phẩm.

Nếu chỉ có bảng client event mà **không có danh sách hành trình nền**, số hành trình im lặng có thể **không xác định được từ dữ liệu đó**.

## 4. Hợp đồng thiết kế của ví dụ: nguồn mẫu số và grain

Giả sử tổ chức có một **log vận hành phía server được phép sử dụng** ghi lại lúc hệ thống tiếp nhận một hành trình liên hệ đủ điều kiện. Log này tạo `journey_id` tại `t0` và lưu kết quả cuối khi có contact hợp lệ. Không nhất thiết cần/được phép lưu nội dung click của người từ chối analytics.

| Thành phần | Quy tắc dùng trong bài |
| --- | --- |
| **Unit phân tích** | Một `journey_id` hợp lệ, duy nhất cho cửa sổ nghiên cứu |
| **Nguồn cohort `N`** | Server request đầu vào đã qua lọc eligibility, hợp lệ về quyền sử dụng |
| **`t0`** | Lúc server tiếp nhận hành trình |
| **Follow-up** | Bảy ngày theo `[t0, t0+7 ngày)`; trong ví dụ mọi cửa sổ đã hoàn tất |
| **Nhóm `device`** | `Mobile Web`, `App`, `Desktop Web`, phân loại tại `t0` |
| **`R=1`** | Có **client telemetry được xác minh là đầy đủ** cho bốn stage và cửa sổ |
| **`R=0`** | Không có khả năng quan sát đáng tin bốn stage; cả stage xuất hiện lẫn vắng mặt đều **UNKNOWN** |
| **Client stages** | `search_results_seen` → `listing_detail_viewed` → `contact_flow_opened` → `contact_submit_clicked` |
| **Server anchor `Y`** | `valid_contact_confirmed` trong cửa sổ, có thông tin cho **tất cả** `journey_id` của bộ ví dụ |
| **Các estimand** | Tỷ lệ thật đi qua từng stage trong **cohort N=1.200**, đặc biệt `contact_flow_opened` |
| **Không phải mục tiêu** | Tái dựng chính xác đường click của cá nhân chưa được phép quan sát |

Điểm cần giữ nhất quán: `N` là **số hành trình server nhìn thấy trong phạm vi hợp lệ**, không phải số **mọi người tiềm năng ngoài Internet**. Một người có thể tạo nhiều `journey_id` qua các thời điểm khác nhau; các khoảng tin cậy theo người độc lập không tự hợp lệ nếu hành trình cùng người tương quan.

### 4.1. Nguyên tắc ba mẫu số

Một báo cáo có thể đồng thời có ba mẫu số:

1. **`N_{\mathrm{server}}`:** mọi hành trình đủ điều kiện server biết — trong ví dụ **1.200**.
2. **`N_R`:** hành trình có đủ telemetry client — trong ví dụ **900**.
3. **`N_{\mathrm{stage\ prior}}`:** hành trình **đã đi qua bước trước** theo một nguồn có khả năng quan sát đầy đủ; với funnel quan sát, denominator phải là tập tương ứng **trong 900 hành trình đủ dữ liệu**, không trộn với 1.200 mà không ghi rõ.

Ghi “**360/900 đã mở contact flow trong tập client được quan sát đầy đủ**” khác với ghi “**360/1.200 đã mở contact flow**” như thể 840 hành trình còn lại chắc chắn không mở. Mẫu số xác định **câu hỏi**.

## 5. Bộ dữ liệu học tập: 1.200 hành trình, 900 nhìn thấy telemetry

Tất cả con số trong bảng này được **tạo sẵn để luyện đo lường**, không được suy diễn như tỷ lệ rơi event thực tế.

| Thiết bị tại `t0` | Hành trình server `N` | Có telemetry đủ `R=1` | Không quan sát đáng tin `R=0` | Server contact trong `R=1` | Server contact trong `R=0` |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Mobile Web** | **600** | **390** | **210** | **96** | **24** |
| **App** | **400** | **360** | **40** | **84** | **12** |
| **Desktop Web** | **200** | **150** | **50** | **18** | **6** |
| **Tổng** | **1.200** | **900** | **300** | **198** | **42** |

Ở đây server outcome **đủ dữ liệu và cùng một định nghĩa** cho cả hai nhóm `R`. Vì vậy tổng số hành trình có **contact hợp lệ** là:

\[
Y_{\mathrm{server}}=198+42=\boxed{240}.
\]

Tỷ lệ server-confirmed contact trong cohort:

\[
\frac{240}{1.200}=\boxed{20,0\%}.
\]

Điều này **không** đồng nghĩa đã quan sát đầy đủ những event mở trang hay nhấp biểu mẫu dẫn đến 240 contact.

### 5.1. Chất lượng quan sát theo thiết bị

| Thiết bị | Tỷ lệ telemetry đủ | Tỷ lệ không quan sát đáng tin | Server contact rate khi `R=1` | Server contact rate khi `R=0` |
| --- | ---: | ---: | ---: | ---: |
| Mobile Web | `390/600=65\%` | **35%** | `96/390≈24,62\%` | `24/210≈11,43\%` |
| App | `360/400=90\%` | **10%** | `84/360≈23,33\%` | `12/40=30,00\%` |
| Desktop Web | `150/200=75\%` | **25%** | `18/150=12,00\%` | `6/50=12,00\%` |
| **Toàn bộ** | `900/1.200=75\%` | **25%** | `198/900=22,0\%` | `42/300=14,0\%` |

**Chênh lệch quan trọng:** trong toàn cohort, nhóm được quan sát client có tỷ lệ server-confirmed contact **22%**, còn nhóm không quan sát client là **14%**, khác **8 điểm phần trăm**. Điều này cho thấy **những người có đủ telemetry không nhất thiết đại diện** cho toàn bộ hành trình. Ngay cả trong Mobile Web, hai nhóm đã khác nhiều về outcome server (24,62% so 11,43%).

Đây là một **chẩn đoán thiên lệch chọn lọc**, chưa xác định chính xác tại sao nhóm thiếu telemetry khác biệt. Nó **bác bỏ giả thuyết đồng nhất rate server ở hai nhóm trong chính dữ liệu tổng hợp**; nó không trực tiếp chứng minh mọi loại client event cũng thiên lệch giống outcome.

## 6. Các bước client thực sự được ghi nhận trong 900 hành trình đủ telemetry

Trong ví dụ, bốn bước ở **900 hành trình `R=1`** được sinh theo **đường đi lồng nhau, có thứ tự**. Vì vậy có thể làm funnel *trong riêng tập R=1*. Với 300 hành trình `R=0`, mọi bước client đều **UNKNOWN**, không được tự điền 0.

| Thiết bị | `search_results_seen` | `listing_detail_viewed` | `contact_flow_opened` | `contact_submit_clicked` | Server contact trong `R=1` |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Mobile Web** (`R=390`) | 345 | 285 | 155 | 112 | 96 |
| **App** (`R=360`) | 330 | 290 | 170 | 91 | 84 |
| **Desktop Web** (`R=150`) | 135 | 100 | 35 | 22 | 18 |
| **Tổng (`R=900`)** | **810** | **675** | **360** | **225** | **198** |

Các stage trong bảng tuân `810\ge675\ge360\ge225\ge198`; ở **tập có telemetry hoàn chỉnh của ví dụ**, các hành trình đi theo đường đã định và server conversions là tập con của các hành trình có click. Với **300 hành trình chưa quan sát**, server vẫn biết có **42 contact**, nhưng bài **không giả định** 42 hành trình này đều sử dụng đúng luồng click được instrument hay các event client ấy đều có thể suy ngược từ backend.

### 6.1. Funnel quan sát được khác funnel toàn bộ cohort

Trong `R=1`:

\[
\begin{aligned}
P(\mathrm{search\ seen}\mid R=1)&=810/900=90\%,\\
P(\mathrm{detail}\mid \mathrm{search},R=1)&=675/810\approx83{,}33\%,\\
P(\mathrm{open}\mid \mathrm{detail},R=1)&=360/675\approx53{,}33\%,\\
P(\mathrm{click}\mid \mathrm{open},R=1)&=225/360=62{,}5\%,\\
P(\mathrm{server\ contact}\mid\mathrm{click},R=1)&=198/225=88\%.
\end{aligned}
\]

Đây là **các tỷ lệ điều kiện trong tập được quan sát** theo một đường đi đã xác minh cho dữ liệu đồ chơi. Không nhân chúng với `N=1.200` rồi tuyên bố số người **thật** đi qua từng bước mà không có giả định về 300 hành trình `R=0`.

### 6.2. Vì sao 360 không phải tỷ lệ rơi bỏ của toàn bộ hành trình?

Một dashboard sai có thể báo:

> “Chỉ `360/1.200=30\%` hành trình mở contact flow, nghĩa là **70% đã bỏ trước bước mở contact**.”

Phát biểu này **không được dữ liệu hỗ trợ**: 360 là số **có bằng chứng đã mở**; trong 300 hành trình không quan sát, có thể có thêm người mở nhưng không được ghi. Giá trị 30% lúc này chỉ là **cận dưới của tỷ lệ có mở** theo các giả định về chất lượng event ở phần sau, không phải ước lượng đã nhận dạng chính xác.

## 7. Trước khi ước lượng: viết rõ estimand và giả định

Đặt:

- `N=1.200`: số hành trình đủ điều kiện từ server.
- `R_i=1` nếu bốn stage client được ghi đầy đủ trong cửa sổ.
- `S_i=1` nếu hành trình thật sự có event `contact_flow_opened` theo định nghĩa đã chốt.
- `S_i` được biết khi `R_i=1`, còn khi `R_i=0` là **unknown**.
- `\theta=P(S=1)`: tỷ lệ hành trình trong **toàn bộ cohort server** đã mở contact flow.

Ta quan sát `\sum_{R_i=1}S_i=360`, `\sum_i R_i=900` và `\sum_i(1-R_i)=300`. Ta không biết `\sum_{R_i=0}S_i`. Vì vậy:

\[
\theta=\frac{360+U}{1.200},\qquad 0\le U\le300.
\]

Trong đó `U` là **số hành trình chưa quan sát đã thật sự mở contact flow**. Không có giả định bổ sung về nhóm thiếu telemetry, dữ liệu **không nhận dạng một giá trị duy nhất** của `\theta`.

### 7.1. Kiến thức đã đo, giả định và điều cần ra quyết định

| Lớp | Trong ví dụ | Cách truyền đạt |
| --- | --- | --- |
| **Quan sát trực tiếp** | 900 hành trình có telemetry đủ; 360 thấy mở form | Có thể đối soát từ log được phép thu thập |
| **Outcome neo** | 240/1.200 contact server; 198 trong R=1, 42 trong R=0 | Có thể kiểm tra hành vi cuối, **không** thay chuỗi client |
| **Phần không biết** | `U` trong 300 hành trình R=0 | Giữ unknown, không gán bằng 0 |
| **Giả định mô hình** | Tỷ lệ mở contact của R=0 bằng hoặc liên quan tỷ lệ ở R=1 | Cần nêu, kiểm tra gián tiếp và làm sensitivity |
| **Đại lượng mong muốn** | `\theta=P(S=1)` toàn cohort | Trình bày **cận hoặc khoảng kịch bản** |
| **Quyết định** | Có nên ưu tiên sửa bước mở form hay sửa tracking? | Phụ thuộc độ tin cậy, độ rộng khoảng và giá trị kinh doanh |

## 8. Cận dưới–cận trên không cần giả định MAR

Nếu các sự kiện `contact_flow_opened` quan sát được **không có false positives**, và trạng thái `R=1` thật sự đảm bảo **không bỏ sót stage** trong 900 hành trình, thì:

- Ít nhất **360 hành trình** trong cohort đã mở form.
- Nhiều nhất **360+300=660 hành trình** đã mở, nếu tất cả 300 hành trình không quan sát đều thực sự mở.

Do đó cận nhận dạng thô:

\[
\boxed{
\frac{360}{1.200}\le\theta\le
\frac{660}{1.200}
}
\quad\Rightarrow\quad
\boxed{30\%\le\theta\le55\%.}
\]

Đây là **identification bounds theo logic dữ liệu thiếu**, không phải **confidence interval 95%**. Chúng chưa đưa vào bất định về sampling, false positives, việc một người có nhiều hành trình hay sai sót trong phân loại `R`.

### 8.1. Cận tương tự cho từng stage

| Stage client | Quan sát trong R=1 | Số lượng toàn cohort có thể nằm trong | Tỷ lệ trên `N=1.200` có thể nằm trong |
| --- | ---: | --- | --- |
| `search_results_seen` | 810 | **810–1.110** | **67,5–92,5%** |
| `listing_detail_viewed` | 675 | **675–975** | **56,25–81,25%** |
| `contact_flow_opened` | 360 | **360–660** | **30,0–55,0%** |
| `contact_submit_clicked` | 225 | **225–525** | **18,75–43,75%** |
| `valid_contact_confirmed` (**server**) | 240 trên toàn bộ cohort | **240** trong ví dụ có outcome đủ | **20,0%** |

Nếu có quy tắc sản phẩm **được chứng minh bằng log hoặc thiết kế** rằng mỗi contact hợp lệ **bắt buộc** phải mở cùng `contact_flow_opened`, 42 server contacts trong `R=0` có thể bổ sung cận dưới của step open thành `360+42=402`. Nhưng bài **không áp dụng cận chặt này** vì giả định đó chưa được đưa vào hợp đồng hành trình và có thể có đường đi thay thế. Cận **360–660** an toàn hơn trong phạm vi giả định đã nêu.

### 8.2. Nếu `R=1` thực ra chỉ có một heartbeat thì sao?

Khi một số trong 900 hành trình **cũng có thể mất stage**, cận trên `observed+300` **không còn đúng**: một stage có thể bị bỏ sót **ngay trong nhóm R=1**. Nếu chỉ tin **360 event positives hợp lệ** và không biết coverage của các event khác, cận logic thô trở thành:

\[
360/1.200\le\theta\le1,
\]

hay **30–100%**. Nới cận là hành động có trách nhiệm khi thông tin coverage yếu; không thể giữ cận 55% chỉ vì số đã có heartbeat là 900.

## 9. MCAR, MAR và MNAR: giả định nằm ở đâu?

Thiếu dữ liệu có ba khái niệm thường gặp:

| Cơ chế | Ý nghĩa đối với stage `S` và quan sát `R` | Điều cần lưu ý |
| --- | --- | --- |
| **MCAR** (*missing completely at random*) | `R` không phụ thuộc các yếu tố quan sát/chưa quan sát liên quan `S` | Rất mạnh; không tự suy từ một tỷ lệ coverage |
| **MAR** (*missing at random* có điều kiện) | Khi đã biết các biến `X` được phép đo, `R\perp S\mid X` | Có thể ước lượng với weighting/model nếu đủ overlap; giả định về S ở R=0 không kiểm tra trực tiếp |
| **MNAR** (*missing not at random*) | Sau khi điều kiện hóa theo `X`, khả năng thiếu vẫn liên quan tới `S` chưa quan sát | Một điểm ước lượng không nhận dạng chỉ từ client log; cần sensitivity/bounds/nguồn bổ sung |

Với tập dữ liệu của bài, `R=1` có conversion server **22%**, `R=0` chỉ **14%**. Điều này **không phù hợp với cách đối xử hai nhóm như cùng phân phối conversion**. MAR cho client stage **không bị bác bỏ hay xác nhận hoàn toàn** chỉ bằng anchor outcome, nhưng nếu người có contact thực sự cũng dễ mở form hơn thì việc dùng **40% stage open ở R=1** cho R=0 có thể sai.

### 9.1. Vì sao không chứng minh được MAR bằng một t-test?

Đối với `R=0`, `S` **không nhìn thấy**. Không thể kiểm tra trực tiếp xem `P(S=1\mid R=0,X)` có bằng `P(S=1\mid R=1,X)` không. Có thể so những biến **được đo ở cả hai nhóm**, chẳng hạn loại thiết bị, thời điểm, hoặc outcome server khi hợp pháp và đủ; nếu chúng khác nhau, phải xem lại mô hình. Nếu chúng không khác nhau, MAR **vẫn là giả định**, không phải dữ kiện đã xác minh.

## 10. Một ước lượng điểm nếu giả định MCAR: chỉ là kịch bản

Nếu **một cách giả định** rằng xác suất mở contact flow trong 300 hành trình không quan sát **bằng** 360/900=40% của nhóm quan sát, ta có:

\[
\widehat U_{\mathrm{same-rate}}=
300\times\frac{360}{900}
=120.
\]

\[
\widehat\theta_{\mathrm{same-rate}}
=\frac{360+120}{1.200}
=\boxed{40,0\%}.
\]

Hình thức tương đương là `360/900=40\%` vì khi nhóm thiếu có **cùng tỷ lệ**, phân bố tỷ lệ toàn cohort cũng bằng tỷ lệ quan sát. Nhưng điều này **không phải kết quả trực tiếp đo được từ 1.200 hành trình**.

**Không viết:** “40% người mở contact flow; tracking chỉ làm mất 25% số hành trình.” Cách viết đúng: “**Theo kịch bản missing at random không điều kiện**, tỷ lệ mở form ước khoảng 40%; nếu không bảo vệ được giả định, cận logic là 30–55%.”

## 11. Phân tầng theo thiết bị và trọng số nghịch xác suất quan sát

Vì coverage khác nhau theo thiết bị, giả định **MAR theo thiết bị** có thể hợp lý hơn giả định mọi hành trình được quan sát giống nhau. Đặt:

\[
\pi_h=P(R=1\mid device=h),\quad
w_h=\frac{1}{\pi_h}.
\]

Trong dữ liệu giả định, ta biết `\pi_h` chính xác từ cohort theo ba thiết bị:

| Thiết bị `h` | `N_h` | `R_h` | `\hat\pi_h=R_h/N_h` | Trọng số `w_h=N_h/R_h` | Open quan sát `O_h` |
| --- | ---: | ---: | ---: | ---: | ---: |
| Mobile Web | 600 | 390 | **0,65** | **1,53846** | 155 |
| App | 400 | 360 | **0,90** | **1,11111** | 170 |
| Desktop Web | 200 | 150 | **0,75** | **1,33333** | 35 |

Nếu trong mỗi thiết bị, `R\perp S\mid device` và các giả định consistency/overlap/đúng đo lường phù hợp, ước lượng post-stratification/Horvitz–Thompson dạng:

\[
\widehat{N}_{\mathrm{open,IPW}}
=\sum_h w_h O_h
=155\frac{600}{390}
+170\frac{400}{360}
+35\frac{200}{150}.
\]

Từng phần:

\[
238{,}46+188{,}89+46{,}67\approx\boxed{474{,}02}.
\]

Suy ra:

\[
\widehat\theta_{\mathrm{IPW,device}}
=474{,}02/1.200
\approx\boxed{39{,}50\%}.
\]

Khác biệt so kịch bản MCAR 40,0% là do phân bổ hành trình không quan sát giữa Mobile Web, App và Desktop Web không đều. **474,02 là số kỳ vọng ước lượng**, không phải hệ thống từng quan sát **0,02 hành trình**; khi báo cáo có thể nói “khoảng **474 hành trình** theo giả định mô hình”.

### 11.1. Trọng số không tự sửa MNAR

Việc biết coverage theo thiết bị **không** chứng minh `S` được phân bổ giống nhau giữa `R=1` và `R=0` trong từng thiết bị. Ví dụ **Mobile Web** có server contact khác mạnh theo `R` ngay trong cùng thiết bị. Nếu trạng thái **nhu cầu thuê, trình duyệt, consent, kết nối mạng, hành vi tương tác** còn tác động tới cả coverage và stage open, IPW chỉ theo thiết bị có thể **thiên lệch**.

### 11.2. Positivity/overlap

Nếu một lớp thiết bị có `\pi_h=0`, không có hành trình `R=1` trong lớp ấy để học về các stage client. Trọng số `1/\pi_h` không xác định; **không thể “sửa” bằng cách gán trọng số vô hạn hoặc tự copy hành vi từ thiết bị khác**. Ngay cả `\pi_h` rất thấp tạo trọng số quá lớn và ước lượng kém ổn định.

Trong dữ liệu minh họa, `\pi_h=0,65;0,90;0,75` đều khác 0. Đó là **điều kiện kỹ thuật tối thiểu**, chưa đủ để suy ra MAR.

## 12. Server outcome như biến neo để thách thức mô hình

Ta có một loại event **không bị thiếu trong ví dụ**: `valid_contact_confirmed` phía server. Dùng nó làm **anchor** để so hai nhóm được/không được quan sát client:

\[
\begin{aligned}
P(Y=1\mid R=1)&=198/900=22,0\%,\\
P(Y=1\mid R=0)&=42/300=14,0\%,\\
P(Y=1)&=240/1.200=20,0\%.
\end{aligned}
\]

Nếu ta **đánh lừa bản thân** bằng cách lấy tỷ lệ server contact trong tập R=1 (22%) làm tỷ lệ toàn cohort, dự báo:

\[
1.200\times22\%=\boxed{264\ \text{contacts}}
\]

trong khi server thực sự biết có **240 contacts** — cao hơn **24 contacts**, tương đương **+2 điểm phần trăm** về tỷ lệ chuyển đổi. Điều này minh họa rằng **khách hàng có telemetry đầy đủ không nhất thiết đại diện toàn tập** ngay cả cho một outcome có thể kiểm chứng.

### 12.1. Thử mô hình post-stratification trên một outcome đã biết

Nếu ước lượng server contacts **như thể chỉ thấy kết quả ở `R=1`**, áp trọng số theo thiết bị:

\[
\widehat{Y}_{\mathrm{IPW,device}}
=96\frac{600}{390}
+84\frac{400}{360}
+18\frac{200}{150}
\approx147{,}69+93{,}33+24
=\boxed{265{,}03}.
\]

Giá trị thật từ server là **240**, nên mô hình theo thiết bị **dự báo cao khoảng 25,03 contacts**. Đây là một phép **kiểm định dự đoán ngược trên anchor đã quan sát**; nó là bằng chứng thực hành rằng **device-only reweighting chưa giải thích tốt sự khác biệt giữa R=1 và R=0 cho outcome Y** trong bộ dữ liệu học tập.

**Không suy rằng stage open chắc chắn thiên lệch đúng 25,03 hành trình.** Anchor và stage open là **hai biến khác nhau**. Nhưng anchor sai khiến ta không nên dùng ước lượng `39,50\%` mà **quên ghi điều kiện và cảnh báo**.

## 13. Điều chỉnh theo anchor: khi nào có thể hỗ trợ?

Vì `Y` server-confirmed được biết ở cả `R=1` và `R=0`, có thể cân nhắc mô hình hóa stage `S` theo **`device` và `Y`**, rồi ngoại suy có điều kiện:

\[
P(S=1\mid R=0,device,Y)
\stackrel{\mathrm{giả\ định}}{=}
P(S=1\mid R=1,device,Y).
\]

Đây là **MAR có điều kiện theo cả device và Y**, một giả định **mạnh và không thể kiểm tra trực tiếp trên S của R=0**. Nó có thể hợp lý trong một số hệ thống, nhưng cần bảo đảm Y là anchor có cùng định nghĩa/được phép dùng và không tạo selection bias ở bước phân tích mục tiêu.

### 13.1. Bảng con của 900 hành trình đủ telemetry

Để tính minh họa, giả sử trong `R=1`, **tất cả server contacts** đi qua bước `contact_flow_opened`; số open còn lại xảy ra ở hành trình **chưa có valid contact**:

| Thiết bị | Trong R=1, server Y=1 | Trong R=1, open ở Y=1 | Trong R=1, Y=0 | Trong R=1, open ở Y=0 | Trong R=0, server Y=1 | Trong R=0, server Y=0 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Mobile Web | 96 | 96 | 294 | 59 | 24 | 186 |
| App | 84 | 84 | 276 | 86 | 12 | 28 |
| Desktop Web | 18 | 18 | 132 | 17 | 6 | 44 |
| **Tổng** | **198** | **198** | **702** | **162** | **42** | **258** |

Trong `R=1`, `96+59=155` Mobile opens; `84+86=170` App opens; `18+17=35` Desktop opens. Các tổng **khớp mục 6**. Trong `R=0` không có cột “open” vì **đó là biến cần ước lượng, không phải quan sát**.

### 13.2. Ví dụ tính có điều kiện

Nếu áp giả định `P(S=1\mid device,Y,R=0)=P(S=1\mid device,Y,R=1)` thì số opens kỳ vọng ở nhóm `R=0`:

\[
\begin{aligned}
\widehat U_{\mathrm{Mobile}}&=
24\times\frac{96}{96}
+186\times\frac{59}{294}
\approx61{,}33,\\
\widehat U_{\mathrm{App}}&=
12\times\frac{84}{84}
+28\times\frac{86}{276}
\approx20{,}72,\\
\widehat U_{\mathrm{Desktop}}&=
6\times\frac{18}{18}
+44\times\frac{17}{132}
\approx11{,}67.
\end{aligned}
\]

\[
\widehat U_{\mathrm{device+Y}}
\approx61{,}33+20{,}72+11{,}67
=93{,}72.
\]

Vậy:

\[
\widehat\theta_{\mathrm{device+Y}}
=\frac{360+93{,}72}{1.200}
\approx\boxed{37{,}81\%}.
\]

Con số **37,81%** khác 40,0% (same-rate) và 39,50% (device-only IPW) bởi giả định/nguồn hiệu chỉnh khác nhau. **Không con số nào là sự thật đã nhìn thấy của 300 hành trình thiếu telemetry**.

### 13.3. Các giới hạn của điều chỉnh theo outcome

- Nếu mọi server contact thực sự cần cùng một UI form, có thể coi xác suất open của `Y=1` là 1 **theo cấu trúc**, nhưng phải xác minh **không có kênh/đường đi thay thế**; trong ví dụ, tỷ lệ 1 chỉ được **đặt ra trong dữ liệu R=1**.
- Nếu người không có contact vẫn có thể mở form, mô hình cần học xác suất open ở `Y=0`, và người thiếu telemetry có thể khác.
- Nếu outcome chưa đủ thời gian, không được dùng outcome trễ để “điền” hành trình đang dang dở.
- Nếu `Y` bị ảnh hưởng bởi policy/thiết bị và còn confounding, việc condition theo Y có thể khó diễn giải với **mục tiêu nhân quả**. Đây là **mô hình đo lường**, không phải ước lượng hiệu ứng treatment.
- Không đưa bảng số theo device+Y vào một báo cáo thực nếu không có **đủ dữ liệu và căn cứ được phép dùng** để gắn từng outcome vào thiết bị/cửa sổ.

## 14. Kịch bản nhạy cảm với hành vi chưa quan sát: MNAR

Khi không thể biện hộ cho MAR, tốt hơn là công bố **kịch bản** trên tỷ lệ open trong 300 hành trình thiếu telemetry, ký hiệu:

\[
q=P(S=1\mid R=0).
\]

Với `360` open quan sát trong `R=1`:

\[
\boxed{
\theta(q)=\frac{360+300q}{1.200}
=0{,}30+0{,}25q.
}
\]

| Giả định về hành trình R=0 | `q` | Số opens kỳ vọng R=0 | Tổng opens kỳ vọng | Tỷ lệ toàn cohort |
| --- | ---: | ---: | ---: | ---: |
| Không ai trong R=0 mở form | **0%** | 0 | **360** | **30,0%** |
| R=0 mở bằng **một nửa** tỷ lệ của R=1 | **20%** | 60 | **420** | **35,0%** |
| R=0 bằng tỷ lệ của R=1 | **40%** | 120 | **480** | **40,0%** |
| R=0 mở bằng **1,5 lần** tỷ lệ R=1 | **60%** | 180 | **540** | **45,0%** |
| Tất cả R=0 đều mở form | **100%** | 300 | **660** | **55,0%** |

Đây là **bảng nhạy cảm giả định**, không phải khoảng tin cậy xác suất. Một báo cáo nên trình bày đầy đủ khoảng kịch bản hợp lý với căn cứ về hệ thống, thay vì chọn một ô làm con số duy nhất vì nó phù hợp kỳ vọng kinh doanh.

### 14.1. Tipping point cho quyết định

Giả sử đội sản phẩm muốn ưu tiên tối ưu contact form nếu **trên 40% hành trình thật sự mở form** nhưng chỉ 20% contact thành công theo server. Trong bài:

\[
\theta(q)>0{,}40
\iff0{,}30+0{,}25q>0{,}40
\iff q>0{,}40.
\]

Vì vậy quyết định theo tiêu chí ấy **đảo chiều** khi giả định tỷ lệ mở ở vùng mù vượt **40%**. Bảng nhạy cảm giúp nêu rõ **điểm bẻ gãy giả định**: cần bằng chứng nào để phân biệt `q<40\%` hay `q>40\%`, thay vì tranh luận dựa một đồ thị funnel không đủ dữ liệu.

**Lưu ý:** tỷ lệ mở và tỷ lệ server-confirmed contact khác định nghĩa; không tự gọi `20/40=50\%` là “tỷ lệ submit thành công sau mở form” cho toàn cohort nếu số open 40% chỉ là ước lượng và luồng có đường thay thế.

## 15. Có thể suy ra một “đường đi đầy đủ” của người dùng không?

Ngay cả khi ta ước lượng được **tổng số open** bằng `480` theo một mô hình, nó **không nói**:

- 120 opens bổ sung đã diễn ra ở **hành trình nào** trong 300 unknown;
- người đó đã mở **tin gì**, vào lúc nào, trên thiết bị nào;
- có đi qua `search_results_seen` hay mở trực tiếp từ bookmark;
- có dừng tại form hay quay lại nhiều lần;
- có thao tác ngoài sản phẩm/offline hay không;
- có quan hệ nhân quả nào giữa một nút UI và kết quả liên hệ không.

**Ước lượng tổng hợp không phải tái dựng đường đi từng cá nhân.** Không tạo `imputed_event` cấp người rồi ghép vào bảng log như sự kiện thật. Nếu cần lưu mô hình dự đoán để phân tích, đặt nó trong **bảng ước lượng riêng** với `method`, `assumptions`, `data_as_of`, `sensitivity_range` và phạm vi sử dụng; không hòa với event raw.

### 15.1. Không thể nhận dạng thứ tự chỉ từ các tổng

Một bảng tổng nói 675 lượt `listing_detail_viewed` và 360 lượt `contact_flow_opened` chưa tự chứng minh **cả 360** là tập con của 675 theo cùng thứ tự. Điều đó chỉ đúng ở **bộ ví dụ đã đặt giả định đường đi lồng nhau** và được hỗ trợ bằng event-level time/order trong tập R=1.

Khi vắng event giữa chuỗi, có thể có nhiều đường hợp lệ:

~~~text
Quan sát: search → contact_submit

Khả năng 1: search → detail → open → submit
Khả năng 2: search → deep link → open → submit
Khả năng 3: detail/open events xảy ra nhưng không được gửi
Khả năng 4: các event thiếu/lệch ID/timestamp khiến thứ tự quan sát sai
~~~

Không được vẽ một đường duy nhất cho người đó rồi gọi “journey đã xác minh” nếu không có bằng chứng. Đối với tổng hợp, có thể nói **“partial path / sequence incomplete”** và chỉ phân tích các chuyển tiếp **đủ điều kiện quan sát**.

## 16. Thiếu toàn phiên và mất từng event là hai bài toán khác

**Thiếu toàn phiên** trong mô hình giản lược của bài là `R=0`: cả bốn stage client đều không có khả năng đo đáng tin. Khi `R=1`, ta **giả định** ghi đủ các stage cho cửa sổ. Nhưng hệ thống thực có thể **ghi search, mất detail, ghi open, ghi submit**. Đó là **event-level missingness**, không được quy về một cột Boolean “có telemetry” mà không kiểm tra.

| Loại thiếu | Dấu hiệu | Vấn đề cho phân tích | Hướng xử lý |
| --- | --- | --- | --- |
| **All-client-steps missing** | Có journey server nhưng không có bằng chứng coverage client | Không biết hành trình trung gian | Báo phạm vi cohort, bounds, sensitivity |
| **Partial-event missing** | Có heartbeat/event, nhưng một số event trong protocol có thể không tới | Absence không đồng nghĩa không phát sinh | Audit SDK, delivery, retry, version, event-specific coverage |
| **Sampled telemetry** | Chủ động lấy mẫu một tỷ lệ phiên/event | Cần inclusion probabilities của **đơn vị được lấy mẫu** | Weighting đúng thiết kế, không coi sample rate là rate người dùng |
| **Late events** | Event đến sau `data_as_of` nhưng thuộc cửa sổ cũ | Kết quả còn thay đổi theo ngày chốt | Watermark, late-arrival policy, backfill có version |
| **Identity fragmentation** | Một người có nhiều ID hoặc ID thay giữa hành trình | Sai cả mẫu số và thứ tự đường đi | Kiểm tra identity map hợp pháp; báo mức không liên kết được |
| **False-positive events** | Retry trùng, bot/script, replay | Cận dưới cũng có thể bị thổi phồng | Event ID/idempotency, validation, bot policy |

Với **sampling có chủ đích**, nếu mỗi hành trình được chọn ngẫu nhiên với xác suất `\pi_i` đã biết và **toàn bộ event của hành trình được ghi khi được chọn**, trọng số `1/\pi_i` có thể hỗ trợ ước lượng tổng hợp. Nhưng nếu hệ thống **lấy mẫu từng event độc lập**, xác suất quan sát một **chuỗi đủ bốn bước** không chỉ bằng xác suất của một event; dữ liệu riêng lẻ không đủ để khẳng định quan hệ chuyển tiếp như một phiên hoàn chỉnh.

### 16.1. Không suy từ “có 3/4 event” ra “coverage 75%”

Một hành trình có ba event không có nghĩa 75% hành vi của họ đã được thu thập. Có thể có các hành vi không instrument, event trùng hoặc hàng chục thao tác khác không nằm trong chuỗi bốn bước. **Coverage** phải có định nghĩa từ **khả năng quan sát nguồn**, không lấy bằng số loại event thấy chia số loại event trong sơ đồ rồi gọi là tỷ lệ thu thập đầy đủ.

## 17. Hành trình xuyên thiết bị và giới hạn identity stitching

Một người có thể xem tin trên Mobile Web rồi gửi liên hệ trong App; dữ liệu sẽ có thể bị tách:

~~~text
Mobile Web, anonymous_71: search → detail → [không thấy thêm]
App, account_82:                 open → submit → server confirmed
~~~

Chỉ từ hai luồng event ấy **không thể khẳng định** đó là một người. Nếu có mapping hợp pháp được cung cấp bởi đăng nhập/định danh người dùng theo chính sách, có thể liên kết một phần; nếu không, trạng thái đúng là **unlinked/unknown**.

**Ba nguy cơ đối xứng:**

- **Under-stitching:** một hành trình bị tách thành nhiều phiên, tưởng drop-off tăng và số người tăng.
- **Over-stitching:** hai người dùng chung thiết bị bị gộp, tạo đường đi “liên tục” không tồn tại.
- **Identity change theo treatment:** một UI khiến nhiều người đăng nhập hơn; mức độ quan sát tăng dù hành vi không đổi, gây thiên lệch trong A/B.

Không dùng **device fingerprinting** để nối dữ liệu của người từ chối quyền theo dõi. Khi không được phép ghép identity, chỉ báo **kết quả tổng hợp có điều kiện hoặc cận hợp lệ**; nếu cần đánh giá mức thất thoát, thiết kế phương pháp đo **quyền riêng tư được bảo vệ** với hội đồng dữ liệu/pháp chế có thẩm quyền.

### 17.1. Định nghĩa unit ảnh hưởng mọi tỷ lệ

**Một người trong bảy ngày**, **một journey server**, **một session trình duyệt** và **một cặp user–week** không phải cùng đơn vị. Không cộng các tử/mẫu số từ những grain này rồi so “tỷ lệ chuyển đổi” như thể cùng estimand. Với ví dụ bài, mọi con số 1.200, 900, 300, 360 và 240 đều theo **`journey_id`** đã chốt.

## 18. Khi mẫu số không có nguồn neo: bài toán nghiêm trọng hơn

Trong ví dụ, ta **biết N=1.200 từ server** cho các hành trình trong phạm vi hợp lệ. Nhưng nếu chỉ có bảng event phía client, có thể ta chỉ biết **900 ID có sự kiện** mà không biết còn bao nhiêu người/hành trình **không hề sinh dấu vết**.

Nếu tổng số `N` không biết, giá trị:

\[
\frac{\text{stage observed}}{\text{all eligible journeys}}
\]

**không tính được** từ client logs đơn độc. Ngay cả cận 30–55% của bài cũng cần **mẫu số 1.200 đã được neo** và một phân loại độ bao phủ phù hợp. Không được coi **900 event IDs** là toàn bộ thị trường.

Các lựa chọn có thể hữu ích **nếu hợp pháp và phù hợp thiết kế**:

1. Một nguồn **server operational census** ghi các hành trình đầu vào hợp lệ.
2. Mẫu ngẫu nhiên có xác suất chọn **đã biết** và theo dõi đầy đủ, không vi phạm consent.
3. Báo **lower-bound count** thay vì tỷ lệ tuyệt đối khi không có mẫu số đáng tin.
4. Nguồn độc lập dạng **đếm tổng hợp bên ngoài** có định nghĩa và đơn vị phù hợp.
5. Một nghiên cứu đo chất lượng tracking có sự **đồng ý rõ ràng**, đánh giá độ nhạy theo thiết bị/phiên bản.

### 18.1. Vì sao capture–recapture không phải “mẹo thần kỳ”?

Trong một số nghiên cứu đếm quần thể, có thể ước lượng số đối tượng không được bắt gặp bằng **hai danh sách bắt gặp chồng nhau**, với giả định khép kín quần thể, độc lập các cơ chế bắt gặp, xác suất bắt gặp phù hợp, không false positives và ghép ID chính xác. Một ước lượng Chapman minh họa:

\[
\widehat N_{\mathrm{Chapman}}
=\frac{(n_A+1)(n_B+1)}{m+1}-1,
\]

trong đó `n_A,n_B` là số đơn vị trong hai nguồn và `m` là số khớp nhau.

**Ví dụ hoàn toàn độc lập**, không liên quan cohort 1.200: nếu hai nguồn hợp lệ ghi lần lượt `n_A=120` và `n_B=150` đơn vị, có `m=90` đơn vị được ghép đúng:

\[
\widehat N
=\frac{121\times151}{91}-1
\approx199{,}8.
\]

Hợp hai danh sách quan sát có `120+150-90=180` đơn vị; khoảng 200 là một **ước lượng dựa giả định**, không tự xác nhận 20 đơn vị bị bỏ sót. Trong product tracking, client và server thường **phụ thuộc mạnh**, đối tượng có mức hoạt động cao dễ xuất hiện ở cả hai nguồn, danh tính thiếu có chọn lọc và consent hạn chế ghép ID. Khi các giả định sai, capture–recapture có thể **thiên lệch nghiêm trọng**. Đừng dùng công thức này để suy đoán hoặc lần theo người không cho phép thu thập.

## 19. Kiểm tra độ tin cậy của nguồn server anchor

Gọi server event là **anchor** không có nghĩa nó mặc nhiên hoàn hảo. Trước khi xem `Y=240/1.200` như biết đầy đủ:

- Có những loại liên hệ **không đi qua server hiện tại** (điện thoại ngoài app, offline, nhắn tin ngoài nền tảng) không?
- `valid_contact_confirmed` được tạo lúc **request accepted**, lúc xử lý xong hay sau khi bỏ spam?
- Một `journey_id` có thể tạo **nhiều contact**; outcome trong bài là **ít nhất một** hay tổng event?
- Các request được retry có `event_id` và idempotency key chống đếm trùng không?
- Server logs có phân tách theo platform/region và có độ trễ ingestion khác nhau không?
- Việc join client–server có dùng **cùng khóa hợp lệ** hay có mất liên kết?
- Trạng thái giao dịch bị rollback hoặc bị người dùng hủy có bị tính nhầm thành thành công?
- Có nguồn server nào **không được phép dùng cho analytics** không? Nếu có, **không được dùng chỉ vì dữ liệu tồn tại**.

Nếu anchor cũng thiếu, thay vì nói `240` là thật tuyệt đối, cần mô hình **hai nguồn không hoàn chỉnh**, có thêm cận và độ nhạy. Một số liệu đẹp từ hệ thống khác không tự giải quyết vấn đề tính hợp lệ và quyền xử lý.

## 20. Python: dựng bảng minh họa và đối soát ba mẫu số

Đoạn code **tự chứa** dưới đây dùng `pandas` và `NumPy`. Nó chỉ tạo **ba dòng tổng hợp theo thiết bị**, đúng bảng số ở mục 5–6; không dùng dữ liệu thực và không tạo hành trình chi tiết cấp người từ các aggregate.

~~~python
import numpy as np
import pandas as pd

device = pd.DataFrame({
    "device": ["Mobile Web", "App", "Desktop Web"],
    "journeys": [600, 400, 200],
    "client_complete": [390, 360, 150],
    "client_unknown": [210, 40, 50],
    "server_confirmed_in_complete": [96, 84, 18],
    "server_confirmed_in_unknown": [24, 12, 6],
    "search_seen": [345, 330, 135],
    "detail_viewed": [285, 290, 100],
    "contact_opened": [155, 170, 35],
    "submit_clicked": [112, 91, 22],
    # Trong R=1 của bộ ví dụ, tất cả Y=1 đã mở form.
    "opened_in_server_Y1": [96, 84, 18],
    "opened_in_server_Y0": [59, 86, 17],
})

assert device["device"].is_unique
assert (device["journeys"] ==
        device["client_complete"] +
        device["client_unknown"]).all()
assert (
    device["server_confirmed_in_complete"]
    <= device["client_complete"]
).all()
assert (
    device["server_confirmed_in_unknown"]
    <= device["client_unknown"]
).all()

stages = [
    "search_seen", "detail_viewed",
    "contact_opened", "submit_clicked"
]
for left, right in zip(stages[:-1], stages[1:]):
    assert (device[left] >= device[right]).all()
assert (
    device["submit_clicked"]
    >= device["server_confirmed_in_complete"]
).all()
assert (
    device["opened_in_server_Y1"]
    + device["opened_in_server_Y0"]
    == device["contact_opened"]
).all()

N = int(device["journeys"].sum())
R1 = int(device["client_complete"].sum())
R0 = int(device["client_unknown"].sum())
Y1_R1 = int(
    device["server_confirmed_in_complete"].sum()
)
Y1_R0 = int(
    device["server_confirmed_in_unknown"].sum()
)
assert (N, R1, R0, Y1_R1, Y1_R0) == (
    1200, 900, 300, 198, 42
)
assert device[stages].sum().tolist() == [
    810, 675, 360, 225
]

device["coverage_rate"] = (
    device["client_complete"] / device["journeys"]
)
device["server_rate_R1"] = (
    device["server_confirmed_in_complete"]
    / device["client_complete"]
)
device["server_rate_R0"] = (
    device["server_confirmed_in_unknown"]
    / device["client_unknown"]
)

print("COVERAGE & SERVER ANCHOR BY DEVICE")
print(device[[
    "device", "journeys", "coverage_rate",
    "server_rate_R1", "server_rate_R0"
]].to_string(index=False))

assert np.isclose(R1/N, 0.75)
assert np.isclose(R0/N, 0.25)
assert np.isclose(Y1_R1/R1, 0.22)
assert np.isclose(Y1_R0/R0, 0.14)
assert np.isclose((Y1_R1 + Y1_R0)/N, 0.20)

# Lưu ý: R1 là "telemetry đầy đủ ĐƯỢC XÁC MINH",
# không phải chỉ có ít nhất một event client.
~~~

### 20.1. Tại sao code không tạo 1.200 đường click giả?

Với chỉ số đếm tổng hợp, ta **không biết** từng hành trình trong `R=0` có đi qua những bước nào. Nếu tạo 300 bản ghi và gán ngẫu nhiên event dựa trên tỷ lệ mô hình, ta đã **mô phỏng một khả năng**, không “phục hồi dữ liệu bị mất”. Những bản ghi mô phỏng không được đẩy vào raw event table hoặc trình bày như log thật.

## 21. Python: cận và mô hình IPW theo thiết bị

Tiếp tục từ `device` ở mục 20. Cận dưới–trên không đòi giả định MAR, nhưng **đòi tính hợp lệ của cohort, số event positives và trạng thái R1** đã nêu.

~~~python
observed_open = int(device["contact_opened"].sum())
assert observed_open == 360

# Partial identification: unknown journeys may or may not have opened.
lower_count = observed_open
upper_count = observed_open + R0
lower_rate = lower_count / N
upper_rate = upper_count / N
assert (lower_count, upper_count) == (360, 660)
assert np.isclose(lower_rate, 0.30)
assert np.isclose(upper_rate, 0.55)

# Giả định không điều kiện: R0 có cùng open rate như R1.
rate_observed = observed_open / R1
same_rate_total = observed_open + R0*rate_observed
same_rate_fraction = same_rate_total/N
assert np.isclose(rate_observed, 0.40)
assert np.isclose(same_rate_total, 480)

# MAR theo thiết bị: IPW/post-stratification.
device["ipw"] = device["journeys"]/device["client_complete"]
device["open_ipw"] = device["contact_opened"]*device["ipw"]
open_total_ipw = float(device["open_ipw"].sum())
open_rate_ipw = open_total_ipw/N
assert np.isclose(open_total_ipw, 474.017094, atol=0.0002)
assert 0.3950 < open_rate_ipw < 0.3951

# Dùng SERVER anchor để kiểm tra một mô hình weighting
# trên outcome mà ta biết đầy đủ.
device["server_y_ipw_from_R1"] = (
    device["server_confirmed_in_complete"]*device["ipw"]
)
server_y_ipw = float(
    device["server_y_ipw_from_R1"].sum()
)
server_y_true = Y1_R1+Y1_R0
assert server_y_true == 240
assert np.isclose(server_y_ipw, 265.025641, atol=0.0002)
print({
    "open_bound_pct": (100*lower_rate, 100*upper_rate),
    "open_same_rate_pct": 100*same_rate_fraction,
    "open_device_IPW_pct": 100*open_rate_ipw,
    "server_true": server_y_true,
    "server_device_IPW_from_R1": server_y_ipw,
    "server_IPW_overestimate": server_y_ipw-server_y_true,
})
~~~

**Cách đọc:** kết quả `474,02` hành trình và `39,50\%` là **ước lượng dưới điều kiện MAR theo device**, không phải con số có tính xác thực hơn cận 30–55% chỉ vì có code. Việc device-only IPW dự báo server outcome **265 thay vì 240** là tín hiệu cảnh báo về giả định ngoại suy.

### 21.1. Trọng số ảnh hưởng độ bất định thế nào?

Nếu `R` là một cơ chế quan sát có xác suất chọn được ước lượng, độ bất định phải bao gồm ảnh hưởng của **quy trình chọn mẫu, ước lượng propensity, tầng/cluster và số quan sát hiệu dụng**. Không lấy khoảng tin cậy binomial của `360/900` rồi gọi đó là khoảng tin cậy của `474/1.200` mà không tính các giả định/chiến lược weighting.

**Identification bounds** và **statistical confidence intervals** giải quyết hai loại bất định khác nhau:

- Bounds: không biết event trong `R=0` là 0 hay 1.
- CI: nếu xem cohort là một mẫu hoặc cơ chế sinh dữ liệu ngẫu nhiên, ước lượng trên các đơn vị quan sát có sai số lấy mẫu.

Một báo cáo có thể cần cả **vùng nhận dạng** lẫn **bất định thống kê cho các giả định/ước lượng**; không trộn chúng thành một cặp số mang nhãn “95% CI” tùy tiện.

## 22. Python: thêm server anchor và phân tích độ nhạy

Đoạn code này dùng bảng `device`, tổng `R0=300` và số open quan sát `360`. Phép điều chỉnh theo `device` và `Y` là **một mô hình giả định**, không là phép xác minh tất cả 300 hành trình thiếu event.

~~~python
# Trong R1 đã biết số open và server contact (Y) theo thiết bị.
device["Y0_in_R1"] = (
    device["client_complete"]
    - device["server_confirmed_in_complete"]
)
device["Y0_in_R0"] = (
    device["client_unknown"]
    - device["server_confirmed_in_unknown"]
)
assert (device["Y0_in_R1"] > 0).all()
assert (device["server_confirmed_in_complete"] > 0).all()

# Điều kiện hóa theo (device, server Y), ngoại suy stage S.
# Đây là MAR(device, Y) chưa thể kiểm chứng trên S của R0.
device["pred_open_in_unknown"] = (
    device["server_confirmed_in_unknown"]
    * (device["opened_in_server_Y1"]
       / device["server_confirmed_in_complete"])
    + device["Y0_in_R0"]
    * (device["opened_in_server_Y0"]
       / device["Y0_in_R1"])
)

pred_unknown_open = float(
    device["pred_open_in_unknown"].sum()
)
pred_total_open = observed_open + pred_unknown_open
pred_rate_open = pred_total_open/N
assert np.isclose(pred_unknown_open, 93.7178, atol=0.002)
assert np.isclose(pred_total_open, 453.7178, atol=0.002)
assert 0.3780 < pred_rate_open < 0.3782

print("ANCHOR-CONDITIONAL MODEL, NOT OBSERVED DATA")
print({
    "estimated_unknown_open": pred_unknown_open,
    "estimated_total_open": pred_total_open,
    "estimated_open_rate_pct": 100*pred_rate_open,
})

# MNAR sensitivity: q = stage-open probability in unknown journeys.
q_grid = [0.0, 0.2, 0.4, 0.6, 1.0]
sensitivity = pd.DataFrame({
    "assumed_q_unknown": q_grid
})
sensitivity["estimated_unknown_open"] = (
    R0*sensitivity["assumed_q_unknown"]
)
sensitivity["estimated_total_open"] = (
    observed_open+sensitivity["estimated_unknown_open"]
)
sensitivity["estimated_total_rate"] = (
    sensitivity["estimated_total_open"]/N
)
assert np.allclose(
    sensitivity["estimated_total_open"],
    [360, 420, 480, 540, 660]
)
assert np.allclose(
    sensitivity["estimated_total_rate"],
    [0.30, 0.35, 0.40, 0.45, 0.55]
)
print("\nSENSITIVITY (ASSUMPTIONS, NOT CONFIDENCE INTERVAL)")
print(sensitivity.to_string(index=False))

# Tipping point cho một tiêu chí kinh doanh minh họa.
# theta(q) > 0.40 khi q > 0.40, tại q=0.40 bằng 0.40.
threshold_unknown_q = (0.40*N-observed_open)/R0
assert np.isclose(threshold_unknown_q, 0.40)
print("Threshold q for overall open rate >40%:",
      threshold_unknown_q)
~~~

### 22.1. Đừng điền `q=0,3781` ngược vào những cá nhân chưa đo

`37,81\%` là tỷ lệ **toàn cohort được dự báo** từ một mô hình cụ thể, không phải xác suất open của từng người thiếu log. Ngay cả nếu mô hình cho được xác suất theo device và Y, đó vẫn là **ước lượng xác suất**; cần giữ tách biệt với event thật và tránh dùng như một bảng “chứng cứ” rằng người cụ thể đã mở form.

### 22.2. Vì sao so những mô hình khác nhau là tốt?

Nếu same-rate **40,0%**, device-only IPW **39,50%**, device+Y **37,81%**, và bounds **30–55%**, độ chênh giữa các mô hình cho thấy **con số phụ thuộc assumptions**. Một phân tích tốt không chọn số 40% vì tròn đẹp, mà báo **dải hợp lý, cơ sở chọn giả định, độ nhạy kết luận và bằng chứng nào còn thiếu**.

## 23. Python: trực quan hóa vùng không biết mà không biến thành CI

Một cách trình bày rõ là vẽ **đoạn cận nhận dạng** và các **điểm kịch bản** có nhãn. Trục x biểu diễn tỷ lệ của **toàn cohort**, không phải riêng 900 hành trình có client telemetry.

~~~python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(9, 4.2))

# Dải từ cận logic 30% tới 55% trên quần thể 1.200 journey.
ax.hlines(y=0, xmin=30, xmax=55, linewidth=6,
          label="Cận logic (không phải CI)")
ax.scatter([30, 55], [0, 0], s=70, zorder=3)

models = [
    ("Same-rate MAR", 100*same_rate_fraction, 0.6),
    ("IPW device", 100*open_rate_ipw, 1.2),
    ("MAR(device, server Y)", 100*pred_rate_open, 1.8),
]
for name, rate_pct, y in models:
    ax.scatter([rate_pct], [y], s=75, zorder=3)
    ax.text(rate_pct+0.3, y, f"{name}: {rate_pct:.2f}%",
            va="center")

ax.set_xlim(25, 65)
ax.set_ylim(-0.4, 2.45)
ax.set_yticks([0], ["Cận nhận dạng"])
ax.set_xticks([25, 30, 35, 40, 45, 50, 55, 60, 65])
ax.set_xlabel("Hành trình đã mở form, % trên N=1.200")
ax.set_title("Observed 360; 300 hành trình thiếu telemetry")
ax.grid(axis="x", alpha=0.2)
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
fig.tight_layout()
plt.show()
~~~

**Bản đồ số liệu:** đoạn **30–55%** là tất cả tỷ lệ hợp logic theo dữ liệu thiếu và giả định coverage đầy đủ trong R1. Các điểm **37,81%, 39,50%, 40,0%** là ba dự báo dưới ba giả định ngoại suy. **Không tô dải 30–55% và gọi “95% confidence band”**; không có mức 95% nào được tính trong bước này.

## 24. R: tính cùng cận, IPW và phân tích độ nhạy

Ví dụ **base R tự chứa**, không cần file đầu vào và không thêm dữ liệu giả từng hành trình. Nó có thể được đối soát độc lập với code Python:

~~~r
device <- data.frame(
  device = c("Mobile Web", "App", "Desktop Web"),
  journeys = c(600, 400, 200),
  R1 = c(390, 360, 150),
  R0 = c(210, 40, 50),
  server_Y1_R1 = c(96, 84, 18),
  server_Y1_R0 = c(24, 12, 6),
  search = c(345, 330, 135),
  detail = c(285, 290, 100),
  opened = c(155, 170, 35),
  submit = c(112, 91, 22),
  opened_Y1_R1 = c(96, 84, 18),
  opened_Y0_R1 = c(59, 86, 17)
)

stopifnot(
  all(device$journeys == device$R1 + device$R0),
  all(device$search >= device$detail),
  all(device$detail >= device$opened),
  all(device$opened >= device$submit),
  all(device$submit >= device$server_Y1_R1),
  all(device$opened == device$opened_Y1_R1 + device$opened_Y0_R1)
)

N <- sum(device$journeys)
n_complete <- sum(device$R1)
n_unknown <- sum(device$R0)
opened_observed <- sum(device$opened)
server_observed <- sum(device$server_Y1_R1 +
                       device$server_Y1_R0)

stopifnot(
  N == 1200,
  n_complete == 900,
  n_unknown == 300,
  opened_observed == 360,
  server_observed == 240
)

# Cận không cần MAR, nhưng cần coverage R1 đáng tin.
bound_counts <- c(opened_observed,
                  opened_observed+n_unknown)
bound_rates <- bound_counts/N
stopifnot(isTRUE(all.equal(
  unname(bound_rates), c(0.30, 0.55)
)))

# MAR không điều kiện: 360/900 = 40%.
same_rate <- opened_observed/n_complete
stopifnot(isTRUE(all.equal(same_rate, 0.40)))

# MAR theo device; trọng số theo số hành trình trong device.
device$weight <- device$journeys/device$R1
device$weighted_open <- device$opened*device$weight
open_ipw_count <- sum(device$weighted_open)
open_ipw_rate <- open_ipw_count/N
stopifnot(
  abs(open_ipw_count-474.017094) < 0.001,
  open_ipw_rate > 0.3950,
  open_ipw_rate < 0.3951
)

# Kiểm tra device IPW trên SERVER anchor (thật = 240).
pred_server <- sum(
  device$server_Y1_R1*device$weight
)
stopifnot(
  abs(pred_server-265.025641) < 0.001,
  abs(pred_server-server_observed-25.025641) < 0.001
)

# MAR có điều kiện theo device và Y (không kiểm chứng được ở R0).
device$Y0_R1 <- device$R1-device$server_Y1_R1
device$Y0_R0 <- device$R0-device$server_Y1_R0
device$estimated_R0_open <- (
  device$server_Y1_R0 *
    (device$opened_Y1_R1/device$server_Y1_R1)
  + device$Y0_R0 *
    (device$opened_Y0_R1/device$Y0_R1)
)
pred_open_R0 <- sum(device$estimated_R0_open)
pred_open_total <- opened_observed+pred_open_R0
stopifnot(abs(pred_open_total-453.7178) < 0.002)

# Sensitivity theo q=P(open|R0), giả định thay đổi.
q <- c(0, 0.2, 0.4, 0.6, 1.0)
sensitivity <- data.frame(
  q_unknown = q,
  estimated_unknown_open = n_unknown*q,
  estimated_total_open = opened_observed+n_unknown*q,
  estimated_total_pct = 100*(opened_observed+n_unknown*q)/N
)
stopifnot(isTRUE(all.equal(
  sensitivity$estimated_total_pct,
  c(30, 35, 40, 45, 55)
)))
print(sensitivity)
cat("Bounds:", 100*bound_rates, "%\n")
cat("Same-rate:", 100*same_rate, "%\n")
cat("Device-IPW:", 100*open_ipw_rate, "%\n")
cat("Device+Y assumption:", 100*pred_open_total/N, "%\n")
~~~

### 24.1. Khi nào nên dùng gói ước lượng dữ liệu thiếu?

Với dữ liệu thật, có thể cần propensity estimation, calibration weighting, multiple imputation hoặc mô hình Bayesian/selection models phù hợp. Nhưng **thêm thư viện không giải quyết việc S ở R0 chưa quan sát**:

- Cần lý do cho **MAR** và tập biến X đủ thông tin.
- Cần **positivity/overlap**, kiểm tra trọng số cực lớn.
- Cần cơ chế outcome/identity và logging đã đối soát.
- Cần đánh giá **MNAR sensitivity** bên cạnh điểm ước lượng.
- Cần suy luận bất định đúng **unit, cluster, sampling design**.
- Không được dùng dữ liệu người từ chối tracking để tăng khả năng nhận dạng trái quyền riêng tư.

## 25. SQL: bảo toàn hành trình không có event trong cohort

Một lỗi SQL thường gặp là xây cohort **từ client event trước**, sau đó tính funnel. Lúc ấy 300 hành trình im lặng **biến mất khỏi mẫu số**, và báo cáo không còn biết coverage trên toàn bộ hành trình server.

Ví dụ dưới đây dùng **PostgreSQL với schema giả định**, không khẳng định có bảng tương ứng trong bất kỳ hệ thống thực nào:

- `server_journey_roster(journey_id, device_at_start, started_at, eligible, allowed_for_aggregate_analytics)`: một dòng/hành trình, chỉ gồm dữ liệu **được phép xử lý**.
- `client_capture_quality(journey_id, coverage_verified, coverage_until, client_scope_allowed)`: một dòng/hành trình, trạng thái **được xác minh độc lập với việc có nhìn thấy event đích**.
- `client_events(journey_id, event_id, event_name, event_time)`: nhiều sự kiện/hành trình, đã loại trùng và kiểm tra hợp lệ.
- `server_contact_confirmations(journey_id, confirmed_at, valid)`: kết quả server có thể có nhiều dòng, cần quy về cờ.
- `server_outcome_quality(journey_id, complete, complete_through)`: tình trạng đủ outcome, một dòng/hành trình.

~~~sql
-- PostgreSQL minh họa. KHÔNG dùng để thu lại event người từ chối consent.
WITH cohort AS (
  SELECT
    journey_id, device_at_start, started_at
  FROM server_journey_roster
  WHERE eligible = TRUE
    AND allowed_for_aggregate_analytics = TRUE
),
quality AS (
  SELECT
    j.journey_id,
    CASE
      WHEN q.client_scope_allowed IS TRUE
       AND q.coverage_verified IS TRUE
       AND q.coverage_until IS NOT NULL
       AND q.coverage_until >= j.started_at + INTERVAL '7 days'
      THEN 1
      ELSE 0
    END AS R
  FROM cohort AS j
  LEFT JOIN client_capture_quality AS q
    ON q.journey_id = j.journey_id
),
client_step_flags AS (
  SELECT
    j.journey_id,
    MAX(CASE WHEN c.event_name = 'search_results_seen'
        THEN 1 ELSE 0 END) AS search_seen,
    MAX(CASE WHEN c.event_name = 'listing_detail_viewed'
        THEN 1 ELSE 0 END) AS detail_viewed,
    MAX(CASE WHEN c.event_name = 'contact_flow_opened'
        THEN 1 ELSE 0 END) AS contact_opened,
    MAX(CASE WHEN c.event_name = 'contact_submit_clicked'
        THEN 1 ELSE 0 END) AS submit_clicked
  FROM cohort AS j
  LEFT JOIN quality AS q ON q.journey_id = j.journey_id
  LEFT JOIN client_events AS c
    ON c.journey_id = j.journey_id
   AND q.R = 1
   AND c.event_time >= j.started_at
   AND c.event_time < j.started_at + INTERVAL '7 days'
  GROUP BY j.journey_id
),
server_flags AS (
  SELECT
    j.journey_id,
    MAX(CASE WHEN s.valid IS TRUE
        THEN 1 ELSE 0 END) AS observed_server_contact
  FROM cohort AS j
  LEFT JOIN server_contact_confirmations AS s
    ON s.journey_id = j.journey_id
   AND s.confirmed_at >= j.started_at
   AND s.confirmed_at < j.started_at + INTERVAL '7 days'
  GROUP BY j.journey_id
),
one_row_per_journey AS (
  SELECT
    j.journey_id,
    j.device_at_start,
    q.R,
    CASE WHEN q.R = 1 THEN c.search_seen
         ELSE NULL END AS search_seen,
    CASE WHEN q.R = 1 THEN c.detail_viewed
         ELSE NULL END AS detail_viewed,
    CASE WHEN q.R = 1 THEN c.contact_opened
         ELSE NULL END AS contact_opened,
    CASE WHEN q.R = 1 THEN c.submit_clicked
         ELSE NULL END AS submit_clicked,
    CASE
      WHEN sy.complete IS TRUE
       AND sy.complete_through IS NOT NULL
       AND sy.complete_through >= j.started_at + INTERVAL '7 days'
      THEN s.observed_server_contact
      ELSE NULL
    END AS server_Y
  FROM cohort AS j
  LEFT JOIN quality AS q ON q.journey_id = j.journey_id
  LEFT JOIN client_step_flags AS c ON c.journey_id = j.journey_id
  LEFT JOIN server_flags AS s ON s.journey_id = j.journey_id
  LEFT JOIN server_outcome_quality AS sy
    ON sy.journey_id = j.journey_id
)
SELECT
  device_at_start,
  COUNT(*) AS n_server_journeys,
  SUM(CASE WHEN R = 1 THEN 1 ELSE 0 END)
    AS n_client_complete,
  SUM(CASE WHEN R = 0 THEN 1 ELSE 0 END)
    AS n_client_unknown,
  COUNT(contact_opened) AS n_known_open_status,
  SUM(CASE WHEN contact_opened = 1 THEN 1 ELSE 0 END)
    AS n_observed_open,
  COUNT(server_Y) AS n_known_server_outcome,
  SUM(CASE WHEN server_Y = 1 THEN 1 ELSE 0 END)
    AS n_server_confirmed
FROM one_row_per_journey
GROUP BY device_at_start
ORDER BY device_at_start;
~~~

### 25.1. Tại sao có cả `COUNT(contact_opened)` và `SUM(contact_opened=1)`?

Trong tập có coverage đầy đủ `R=1`, nếu một event không có thì cờ **0** có thể đáng tin; trong `R=0` cờ **NULL**, không được đếm vào tập đã biết trạng thái. Vì vậy:

- `COUNT(contact_opened)` đếm **số hành trình có trạng thái open biết được** (gồm 0 và 1).
- `SUM(CASE WHEN contact_opened=1 ...)` đếm **hành trình có open được quan sát**.
- `COUNT(*)` đếm **tất cả hành trình cohort được phép đưa vào báo cáo**, kể cả khi không thấy client event.

Nếu dùng `INNER JOIN client_events` hoặc `COALESCE(contact_opened,0)` trước bước phân loại coverage, dashboard sẽ **đánh tráo unknown thành dropout**.

### 25.2. Những kiểm tra SQL còn cần làm ngoài ví dụ

1. `server_journey_roster` phải duy nhất theo `journey_id` và không lặp do retry.
2. `client_capture_quality` và `server_outcome_quality` không được có nhiều dòng/hành trình làm nhân JOIN.
3. `coverage_verified` phải là một tiêu chuẩn **được QA** cho từng event/phiên bản và **không chỉ dựa vào event có tồn tại**.
4. Nếu `q.R=0` vì không được phép thu client telemetry, logic JOIN không được tự thêm raw client events vào phân tích.
5. `client_events` cần khử trùng lặp theo `event_id`, xác nhận event tên/phiên bản và độ trễ.
6. `server_flags` chỉ là kết quả **có ít nhất một contact hợp lệ**, không phải số contact events.
7. Query tổng hợp flags **không kiểm tra thứ tự** `search→detail→open→submit`. Muốn tính strict funnel phải có logic timestamp/sequence, không chỉ đếm bốn cờ.
8. `complete_through` phải được định nghĩa bằng **thời điểm snapshot có thể xác nhận đủ dữ liệu**, không dùng `CURRENT_TIMESTAMP` làm bằng chứng log chắc đã về hết.
9. Cần tuân thủ chính sách **retention, minimization, aggregation threshold** và tránh xuất cohort/ID nhỏ dễ nhận diện.

Đoạn SQL giúp bảo toàn **đơn vị và missingness**, không tự tạo cơ sở pháp lý cho nguồn dữ liệu, không thay quy trình xác minh tracking và không xác nhận causal funnel.

## 26. Báo cáo dashboard: hiển thị vùng mù cạnh funnel

Một dashboard chỉ báo **“open rate = 360/900 = 40%”** có thể khiến người đọc tưởng tập 900 là toàn bộ khách hàng. Một dashboard chỉ báo **“open rate = 360/1.200 = 30%”** còn nguy hiểm hơn vì tự đồng nhất missing với không mở form. Cần đặt **coverage và trạng thái dữ liệu** bên cạnh stage metrics.

### 26.1. Bảng đề xuất

| Thông tin | Kết quả trên dữ liệu giả định | Trạng thái diễn giải |
| --- | --- | --- |
| Hành trình server đủ điều kiện | **1.200** | Mẫu số trong phạm vi cohort có nguồn hợp lệ |
| Có telemetry client đủ | **900/1.200=75%** | Coverage **được giả định xác minh** trong bài |
| Không có telemetry đủ | **300/1.200=25%** | **Không quan sát được stage**, không phải dropout |
| Đã thấy mở contact flow | **360/900=40%** | Rate **trong tập R=1**, không là true full-cohort rate |
| Cận open rate trên toàn cohort | **30–55%** | **Identification bounds**, không phải 95% CI |
| Same-rate extrapolation | **40,0%** | Giả định R0 có open rate bằng R1 |
| IPW theo device | **≈39,50%** | Giả định MAR theo thiết bị, có cảnh báo anchor |
| Ngoại suy theo device + server Y | **≈37,81%** | Giả định MAR có điều kiện theo device và Y |
| Server-confirmed contacts | **240/1.200=20%** | Outcome server đủ dữ liệu trong ví dụ |
| Server outcome ở R1 vs R0 | **22% vs 14%** | Dấu hiệu hai tập **khác nhau** |
| Kết quả IPW device trên server anchor | **≈265 dự báo vs 240 thực** | Cảnh báo mô hình theo device **không tái hiện anchor** |

### 26.2. Tên chỉ số nên chứa định nghĩa

Ưu tiên những tên minh bạch:

- `server_eligible_journeys`
- `client_complete_coverage_rate`
- `observed_contact_open_count`
- `observed_contact_open_rate_within_R1`
- `contact_open_rate_identification_lower`
- `contact_open_rate_identification_upper`
- `contact_open_rate_estimated_method_device_ipw`
- `server_contact_rate_full_cohort`
- `server_contact_rate_R1` và `server_contact_rate_R0`
- `data_as_of`, `method_version`, `assumptions_version`

Tránh tên mơ hồ như `full_funnel_conversion` nếu số mẫu/quan sát thay đổi theo stage. **Tên trường phải giúp người đọc không vô tình biến một ước lượng thành số quan sát thật**.

### 26.3. Một mẫu thông báo cho người dùng dashboard

> “Hệ thống có **1.200 hành trình** trong cohort server hợp lệ. Chỉ **900 hành trình (75%)** có telemetry client được xác minh đủ cho các bước funnel. Trong đó có **360 hành trình mở contact flow**; tỷ lệ 40% là **trong tập nhìn thấy được**, không phải toàn cohort. Với 300 hành trình chưa biết các bước client, cận logic của tỷ lệ mở form toàn cohort là **30–55%**. Ước lượng mô hình theo thiết bị khoảng 39,50% phụ thuộc giả định MAR, trong khi server anchor cho thấy nhóm được quan sát và nhóm không được quan sát có tỷ lệ contact khác nhau. Chưa đủ căn cứ để kết luận 70% hành trình đã rời trước form.”

Đó là câu trả lời thực dụng: **có số liệu, có phạm vi, có giả định và có giới hạn**, không cần phóng đoán chi tiết cá nhân.

## 27. Kế hoạch kiểm tra chất lượng tracking theo thứ tự ưu tiên

Nếu mục tiêu của nhóm sản phẩm là cải thiện **độ tin cậy của funnel**, thứ tự kiểm tra nên đi từ **hệ thống và quyền thu thập** trước khi tối ưu UI.

### 27.1. Bước 1 — Hợp đồng event

Cho mỗi event, thống nhất:

| Trường | Vì sao quan trọng |
| --- | --- |
| `event_name` và `schema_version` | Tránh cùng một tên nhưng nhiều định nghĩa theo phiên bản |
| `journey_id`, `event_id` | Ghép đúng đơn vị, chống retry trùng |
| `event_time` và `ingested_at` | Phân biệt thời điểm hành vi và thời điểm log về |
| `app_version`, `device`, `surface` | Xác định một phiên bản chưa instrument |
| `eligibility_at_t0` | Không chọn cohort theo việc đã tạo client event |
| `client_scope_allowed` | Xác minh quyền xử lý phù hợp, tách opt-out |
| `coverage_quality` | Không suy đủ coverage chỉ từ có một event |
| `data_as_of` và `watermark` | Tách pending/late khỏi negative |
| `server_outcome_definition` | So client và server trên đúng giao dịch |

### 27.2. Bước 2 — Kiểm tra tập cohort và identity

Đối soát:

1. Số `journey_id` phía server theo ngày/thiết bị/phiên bản.
2. Tỷ lệ có telemetry được xác minh theo các lớp trên.
3. Tỷ lệ hành trình có nhiều ID trùng hoặc nhiều sự kiện `event_id` trùng.
4. Số hành trình có sự kiện **sau `t0+7d`** bị ghép nhầm vào cửa sổ.
5. Tỷ lệ `server_Y` thiếu hoặc muộn theo cùng lớp.
6. Số hành trình có bốn stage nhưng thứ tự timestamp **bất khả thi**, đặc biệt submit trước open.
7. Tỷ lệ người đổi thiết bị/session giữa chừng, chỉ ở phạm vi được phép đo.

Nếu phát hiện lỗi máy đo, trước hết **sửa instrument và nguồn dữ liệu**, không dùng mô hình “điền” để làm ẩn sự cố.

### 27.3. Bước 3 — Theo dõi theo chiều thời gian

Coverage 75% **trung bình** có thể che mất sự cố nghiêm trọng, ví dụ một phiên bản Mobile Web giảm đột ngột từ 80% xuống 30%. Nên có trend:

- `eligible_server_journeys` mỗi ngày.
- `complete_client_coverage` theo ngày và platform/version.
- `client_event_seen_rate` theo event có khả năng quan sát.
- `server_to_client_consistency` nếu event pairs cùng semantics.
- Độ trễ `ingested_at-event_time` và tỷ lệ đến sau watermark.
- Tỷ lệ missing outcome server, duplicate, invalid IDs.

Nhiều lớp này có thể được hiển thị bằng **biểu đồ 2D, bảng và cảnh báo theo ngưỡng**. Không cần funnel 3D hay hiệu ứng trang trí làm che sai lệch nguồn đo.

## 28. Quyền riêng tư và tính hợp lệ của “phần chưa quan sát”

Trong bài, chúng ta **giả định** nguồn server được phép dùng để tính cohort và outcome, còn 300 hành trình không có telemetry client đáng tin. Nhưng trong hệ thống thật, một số sự vắng mặt là **kết quả của lựa chọn quyền riêng tư hoặc giới hạn chính sách**.

**Những nguyên tắc không được phá vỡ:**

1. **Không dùng suy luận thống kê làm lý do bỏ qua consent.** Nếu không có quyền theo dõi hành vi client, không cố gắn ID, fingerprint hoặc phát lại event ở cấp cá nhân.
2. **Tách event vận hành cần thiết với event analytics**, và xác minh cơ sở hợp pháp/điều khoản áp dụng cho từng loại trước khi sử dụng.
3. **Data minimization:** chỉ lấy các aggregate/biến nền cần thiết để lượng hóa độ bao phủ; không thu thêm nội dung nhạy cảm của hành trình nếu không cần.
4. **Aggregation and access control:** không công bố cell nhỏ có thể tái nhận diện người dùng; chọn ngưỡng nhóm và cơ chế bảo vệ phù hợp.
5. **Không tráo ước lượng thành sự kiện cá nhân:** một số kỳ vọng như “93,72 open chưa nhìn thấy” không cho biết **93 hay 94 người cụ thể nào** đã mở form.
6. **Minh bạch:** báo missingness, giả định MAR/MNAR, biến được dùng làm anchor và giới hạn phạm vi hợp pháp.
7. **Không suy toàn thị trường từ cohort nội bộ:** nếu người không vào server, đã opt out toàn bộ hoặc tương tác ngoài hệ thống, đối tượng ấy **ngoài mẫu số được xác minh**.

Một ước lượng **tổng hợp có giới hạn rõ** thường hữu ích hơn một “hành trình hoàn chỉnh” nhìn chính xác nhưng được tạo từ việc ghép định danh không đáng tin hoặc không hợp pháp.

## 29. Chọn hành động kinh doanh phù hợp mức bằng chứng

Giả sử nhóm sản phẩm hỏi “Có nên thiết kế lại biểu mẫu liên hệ ngay vì quá nhiều người rơi ở bước mở form?” Từ dữ liệu giả định, nên tách các kết luận:

### 29.1. Những điều đủ để làm ngay

- **Có 25% hành trình trong cohort thiếu khả năng quan sát client**: cần giải thích rõ trong dashboard.
- Coverage giữa thiết bị **65% Mobile Web, 90% App, 75% Desktop Web**: có thể ưu tiên kiểm toán kỹ thuật theo phân khúc và phiên bản.
- Server xác nhận **240/1.200=20%** contact hợp lệ theo định nghĩa bộ học tập.
- Nhóm có/không client telemetry có tỷ lệ server contact khác nhau **22% so 14%**: không nên mặc nhiên coi funnel observed là đại diện.
- Nên ghi thêm một **bảng cận và kịch bản** thay vì một tỷ lệ funnel tuyệt đối không có căn cứ.

### 29.2. Những điều chưa đủ căn cứ khẳng định

- “70% người rời trước contact form”: **sai**, vì chưa biết 300 hành trình thiếu event.
- “Open rate thật chính xác 39,5%”: chỉ là **mô hình IPW theo thiết bị**, không phải quan sát.
- “Mobile Web có UI tệ nhất”: coverage thấp và conversion khác có thể phản ánh **tracking/traffic/thiết bị**, chưa là causal UX effect.
- “Nếu sửa contact form sẽ tăng 10% contact”: không được nhận dạng từ cận coverage hay phân tích funnel mô tả.
- “Có thể tái dựng đường click của 300 người bằng ML”: không có bằng chứng để gắn nhãn **sự kiện thật** cho từng người và có thể vi phạm giới hạn quyền riêng tư.

### 29.3. Một kế hoạch tiếp theo hợp lý

1. Kiểm toán instrument/SDK/identity và trạng thái coverage theo device/version trong phạm vi được phép.
2. Xác minh **server anchor** trên nhiều nguồn hợp lệ, loại retry và late events.
3. Rà soát giá trị **positivity** trong từng lớp mô hình nếu cân nhắc IPW.
4. Lập bảng **bounds và MNAR scenarios** cho các metric funnel cần quyết định.
5. Nếu muốn đánh giá thay đổi UI gây chuyển đổi, thiết kế **A/B có assignment đúng** và outcome server đáng tin, đồng thời đo ảnh hưởng thay đổi UI lên chính tỷ lệ telemetry.
6. Chỉ khi có bằng chứng mới, thu hẹp khoảng 30–55%; nếu không, giữ khoảng và nêu quyết định nào vẫn vững dưới các kịch bản.

### 29.4. Đừng làm giảm độ bất định trên giấy

Một mô hình học máy có thể xuất xác suất open của từng unknown journey và tổng thành một con số có ba chữ số thập phân. Độ chi tiết số học **không nâng cấp khả năng nhận dạng** khi thiếu sự kiện có chọn lọc. Nếu không có validation độc lập, một khoảng rộng nhưng đúng assumptions là kết quả có giá trị hơn một điểm ước lượng sai chắc chắn.

## 30. Các lỗi phổ biến

| Lỗi | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Không có `event` → `S=0` | Có thể là missing/untracked/opt-out | Trạng thái verified false, unknown, pending tách riêng |
| Lấy cohort từ `client_events` | Mất toàn bộ silent journeys khỏi mẫu số | Neo cohort từ nguồn độc lập hợp lệ |
| Lấy `360/1.200` làm tỷ lệ open đã biết | 300 hành trình thiếu stage bị coi không mở | Báo cận 30–55%, mô hình có nhãn giả định |
| Gọi `360/900` là tỷ lệ toàn bộ | Tập captured có thể tự chọn | Ghi “trong R1”, kiểm tra coverage và bias |
| Một heartbeat → kết luận coverage đủ | Có thể mất từng event | QA theo event/version/window và delivery |
| Trộn journey, user, session, event | Tử/mẫu số không cùng grain | Metric contract và khóa định danh rõ |
| Không khử event retry/trùng | False positive, cận dưới có thể quá cao | `event_id`/idempotency và validation |
| Lấy total stage counts làm transition có thứ tự | Marginals không chứng minh sequence | Ghép event có timestamp và identity đáng tin |
| Nhân xác suất transition từ captured thành số thật toàn bộ | MAR chưa kiểm chứng | Bounds, sensitivity, calibration/anchor |
| IPW chỉ device → coi đã loại selection bias | Có thể còn MNAR trong từng device | Kiểm tra anchor, X bổ sung có phép, độ nhạy |
| Lấy server outcome làm bằng chứng đã có mọi client step | Có thể có tuyến sản phẩm khác | Chỉ suy reverse khi protocol bắt buộc đã xác minh |
| Gọi bounds là CI 95% | Identification khác sampling uncertainty | Ghi nhãn rõ và phương pháp |
| Cho rằng số 474,02 nghĩa có 0,02 người | Kỳ vọng thống kê không phải count quan sát | Làm tròn khi báo người, giữ mô hình/giá trị trong metadata |
| Có `R=0` ở cả nhóm → dùng `1/\pi` với `\pi=0` | Không có overlap | Không ước lượng theo IPW ở lớp ấy; thiết kế bổ sung |
| Ghép ID qua fingerprint để lấp vùng mù | Có thể trái consent và privacy | Chỉ aggregate hợp pháp, không tái nhận diện |
| “Dự đoán” event ở người thiếu rồi ghi vào raw log | Phá provenance và giả lập bằng chứng | Bảng estimates riêng, không hòa events |
| Không kiểm tra event lag | Gọi pending là dropout | `data_as_of`, watermark, snapshot |
| Dùng rate client captured để quyết định UX toàn bộ | Mẫu observed có thể không đại diện | Độ bao phủ, bounds, server anchor, thử nghiệm |
| Suy toàn bộ người thuê từ server cohort | Có thể thiếu cả người ngoài server | Ghi đúng universe/estimand |
| Chỉ đưa một số estimate lên dashboard | Giấu assumptions và độ rộng không biết | Cận + kịch bản + nguồn + điều kiện |

## 31. Bài tập vận dụng

Các bài tập từ **bộ 1.200 hành trình**, 900 có telemetry đủ và 300 thiếu, trừ bài ghi **bộ hai nguồn capture–recapture độc lập**. Hãy tự làm trước khi mở đáp án. Mọi câu hỏi tính ước lượng dựa trên **giả định đã nêu**, không biến dữ liệu học tập thành kết quả sản xuất.

### Bài 1 — Ba mẫu số

Nêu `N_{\mathrm{server}}`, `N_R` và `N_{\mathrm{unknown}}`. Vì sao `360/900` và `360/1.200` không trả lời cùng một câu hỏi?

### Bài 2 — Đối soát theo thiết bị

Từ Mobile Web 600/390, App 400/360, Desktop Web 200/150 (mẫu số cohort/số có telemetry đủ), tính tỷ lệ coverage từng nhóm và toàn bộ. Thiết bị nào cần điều tra coverage trước?

### Bài 3 — Tỷ lệ chuyển đổi server

Server ghi 96, 84, 18 contacts trong `R=1` và 24, 12, 6 trong `R=0`. Tính tỷ lệ server contact toàn cohort, trong R1 và R0. Chênh lệch này gợi ý điều gì?

### Bài 4 — Funnel trong tập nhìn thấy

Trong 900 hành trình đủ telemetry, có 810 search, 675 detail, 360 open, 225 submit-click, 198 server contact. Với giả định **các bước lồng nhau và có thứ tự**, tính tỷ lệ chuyển từ search→detail, detail→open, open→click và click→server contact.

### Bài 5 — Cận nhận dạng

Có 360 observed contact opens trong R1 và 300 hành trình thiếu telemetry. Nếu R1 đầy đủ, không có false positives, tính **cận số lượng và cận tỷ lệ** open trong cohort 1.200. Đây có phải khoảng tin cậy 95% không?

### Bài 6 — Nếu R1 chưa chắc đầy đủ?

Giả sử 900 hành trình R1 chỉ có **heartbeat** chứ chưa xác minh event completeness. Vì sao cận trên 55% ở Bài 5 không còn chắc hợp lệ? Cận logic mới là bao nhiêu nếu chỉ tin có 360 positives hợp lệ và N=1.200?

### Bài 7 — Same-rate ngoại suy

Giả định open rate của R0 bằng R1=40%. Dự báo số open ở 300 hành trình thiếu và tỷ lệ toàn cohort. Giả định này có thể kiểm chứng trực tiếp bằng dữ liệu client không?

### Bài 8 — Trọng số theo thiết bị

Tính `w_h=N_h/R_h` cho Mobile Web, App và Desktop Web. Từ 155, 170, 35 open quan sát, tính tổng open IPW và tỷ lệ. Nêu **hai giả định/rủi ro** để diễn giải.

### Bài 9 — Kiểm tra bằng server anchor

Nếu dùng tỷ lệ server contact của R1=22% để dự báo toàn cohort, sẽ dự báo bao nhiêu contact? So với thực tế phía server có 240. Dùng IPW theo thiết bị cho 96, 84, 18 contacts của R1 sẽ dự báo khoảng bao nhiêu?

### Bài 10 — Điều chỉnh device + Y

Trong R1 của Mobile Web, có 96 server contacts và cả 96 có open; trong 294 không contact có 59 open. Trong Mobile Web R0, server biết có 24 contacts và 186 không contact. Nếu áp giả định MAR theo device+Y, số open kỳ vọng trong Mobile Web R0 là bao nhiêu?

### Bài 11 — MNAR sensitivity

Với `\theta(q)=(360+300q)/1.200`, tính tỷ lệ open toàn cohort cho `q=0,20` và `q=0,60`. Khi nào `\theta(q)>40\%`? Tại sao hai kịch bản không phải hai cận của một CI?

### Bài 12 — Mẫu số chưa biết

Một sản phẩm chỉ có 900 ID xuất hiện trong client log, không có danh sách server hoặc mẫu số độc lập. Có thể nói “75% hành trình được quan sát” chỉ từ log không? Vì sao?

### Bài 13 — Path và partial event

Một hành trình có `search` và `submit_click` nhưng không có `detail` và `open`. Nêu ít nhất **ba lời giải thích khả dĩ**. Có được tự chèn hai sự kiện còn thiếu vào raw event table không?

### Bài 14 — Capture–recapture độc lập

Trong **tình huống riêng** có nguồn A 120 đối tượng, nguồn B 150, khớp đúng 90. Tính `\hat N` Chapman và số đối tượng đã quan sát trong hợp A∪B. Kể ít nhất hai giả định khiến công thức có thể không dùng được cho product event tracking.

### Bài 15 — Quyền riêng tư và phân tích

Một đồng nghiệp đề xuất dùng fingerprint để xác định chính xác 300 hành trình không có telemetry do người dùng tắt analytics. Cách tiếp cận này có phù hợp không? Đề xuất một cách phân tích thay thế không tái nhận diện người dùng.

### Bài 16 — Viết kết luận cho quản lý

Viết **4–6 câu** gồm N, coverage, observed open, cận 30–55%, một estimate có điều kiện, server anchor và một khuyến nghị kiểm tra tiếp. Không dùng “70% người đã bỏ trước form”.

<details>
<summary>Đáp án và hướng tự đối chiếu</summary>

**Bài 1:** `N_{\mathrm{server}}=1.200` hành trình đủ điều kiện; `N_R=900` hành trình có đầy đủ stage client; `N_{\mathrm{unknown}}=300`. `360/900=40\%` là tỷ lệ đã mở **trong tập R1 có trạng thái stage biết được**. `360/1.200=30\%` chỉ là tỷ lệ **đã có bằng chứng mở trên toàn cohort**, tức cận dưới nếu 300 unknown có thể mở.

**Bài 2:** Mobile Web `390/600=65\%`; App `360/400=90\%`; Desktop Web `150/200=75\%`; toàn bộ `900/1.200=75\%`. Mobile Web có coverage thấp nhất, là ưu tiên điều tra kỹ thuật **trong phạm vi tracking được phép**; không đủ để kết luận nguyên nhân là UX kém.

**Bài 3:** R1 có `198/900=22\%`; R0 có `42/300=14\%`; toàn cohort `(198+42)/1.200=240/1.200=20\%`. Chênh **8 điểm phần trăm** gợi ý không nên dùng nhóm R1 đại diện máy móc cho toàn bộ. Khác biệt có thể do thiết bị, thành phần người dùng hoặc cơ chế thiếu; không tự suy nguyên nhân.

**Bài 4:** `675/810≈83,33\%`; `360/675≈53,33\%`; `225/360=62,5\%`; `198/225=88\%`. Các phép chia chỉ có nghĩa là chuyển bước trong **tập R1 đã được giả định có đường đi lồng nhau**; ngoài tập ấy thứ tự và vắng event vẫn unknown.

**Bài 5:** Số open trong toàn cohort nằm **[360;660]**; tỷ lệ **[360/1.200;660/1.200]=[30\%;55\%]**. Đây là **identification bounds** theo missingness, không phải CI 95%.

**Bài 6:** Heartbeat không chứng minh bốn stage đều được thu, nên trong 900 có thể còn các opens bị bỏ sót. Nếu chỉ tin **360 positives** và N=1.200, không có thông tin về event negatives, cận thô là **[30\%;100\%]**.

**Bài 7:** `300×(360/900)=120` opens dự báo trong R0; tổng `360+120=480` và tỷ lệ **480/1.200=40\%**. Không kiểm chứng trực tiếp MAR bằng stage của R0 vì **chính stage ấy không quan sát được**.

**Bài 8:** Trọng số Mobile Web `600/390≈1,53846`; App `400/360≈1,11111`; Desktop Web `200/150≈1,33333`. Tổng IPW `155×600/390+170×400/360+35×200/150≈474,02` opens, tỷ lệ **≈39,50%**. Cần **MAR theo device** và **positivity**, đúng phân loại coverage/measurement; các khác biệt chưa đo trong cùng device vẫn có thể gây bias.

**Bài 9:** Dùng 22% của R1 dự báo `1.200×0,22=264` contacts, **cao hơn 240 thật 24**. Device-IPW cho server Y dự báo `96×600/390+84×400/360+18×200/150≈265,03`, cao hơn thật **≈25,03**. Đây là cảnh báo ngoại suy device-only chưa tái hiện anchor đã biết.

**Bài 10:** Mobile Web R0 dự báo `24×(96/96)+186×(59/294)≈24+37,33=61,33` opens. Đây là **giá trị kỳ vọng giả định**; chưa biết cá nhân R0 nào thật sự mở.

**Bài 11:** Với `q=0,20`, `\theta=(360+60)/1.200=35\%`. Với `q=0,60`, `\theta=(360+180)/1.200=45\%`. `\theta(q)>40\%` khi `q>0,40`. Hai giá trị là các **scenario assumptions**, không phải xác suất bao phủ 95%.

**Bài 12:** **Không thể.** Chỉ biết 900 ID có log không cho biết còn bao nhiêu hành trình **không tạo client event**, nên không có `N_{\mathrm{all}}` làm mẫu số. Chỉ được báo “900 ID có event hợp lệ trong nguồn này”, không tự suy coverage 75%.

**Bài 13:** Có thể event detail/open bị mất; người dùng đi **deep link/đường thay thế**; phiên bị **tách ID**; event đến trễ; timestamp sai; hoặc instrument không triển khai ở phiên bản đó. **Không tự chèn** event chưa quan sát vào raw log. Có thể ghi “sequence incomplete” và phân tích kịch bản/tập đủ điều kiện.

**Bài 14:** `\hat N=((120+1)(150+1)/(90+1))-1=(121×151/91)-1≈199,78` đối tượng, trong khi `|A\cup B|=120+150-90=180` đã quan sát. Điều kiện cần gồm **quần thể khép kín, match chính xác, không false positives, xác suất bắt gặp/hai nguồn độc lập hoặc mô hình phụ thuộc đúng**. Client/server events thường có quan hệ phụ thuộc và nhiều nguồn không được phép ghép ID, nên không áp dụng máy móc.

**Bài 15:** **Không phù hợp** nếu dùng fingerprint để vượt qua việc người dùng tắt analytics/quyền xử lý; không được cố tái nhận diện. Có thể báo **coverage tổng hợp trong tập hợp lệ, cận nhận dạng, sensitivity scenarios**, kiểm tra chất lượng các nguồn được phép và thiết kế nghiên cứu đo lường có consent phù hợp.

**Bài 16:** Ví dụ: “Trong cohort **1.200 hành trình server hợp lệ** của dữ liệu giả định, có **900 (75%)** hành trình đủ telemetry client và **300 (25%)** chưa thể đọc các bước trung gian. Có **360 hành trình quan sát mở contact flow**; cận logic cho tỷ lệ mở toàn cohort là **30–55%**, không phải 30% thật. Nếu giả định MAR theo thiết bị, IPW cho khoảng **39,50%**, nhưng server anchor cho thấy outcome ở R1 **22%** so R0 **14%** và dự báo IPW device cho server contact lệch số thật. Vì vậy cần kiểm toán coverage/SDK, định nghĩa event và giả định thiếu dữ liệu, đồng thời xem bảng sensitivity trước khi quyết định tối ưu contact form. Không suy mức rơi bỏ thật chỉ từ event vắng mặt.”

</details>

## 32. Checklist nghiệm thu phân tích hành trình thiếu quan sát

- [ ] Đã viết **câu hỏi kinh doanh**, tập hành trình mục tiêu, đơn vị và mốc `t0`.
- [ ] Có **nguồn mẫu số độc lập/hợp lệ** hoặc nêu rõ mẫu số toàn bộ chưa biết.
- [ ] Đã chốt `[t0,t0+7d)`, timezone, snapshot `data_as_of` và watermark.
- [ ] Phân biệt **người, session, journey, event** và khả năng một người nhiều journey.
- [ ] Không xây cohort từ **INNER JOIN chỉ những người có client event**.
- [ ] Có **event dictionary**, schema/version và định nghĩa “valid contact”.
- [ ] Đã kiểm tra duplicate/retry, bot/invalid event và đúng identity key.
- [ ] Có danh sách **verified positives, verified negatives, unknown, pending, not instrumented**.
- [ ] Không dùng **heartbeat đơn lẻ** làm bằng chứng full coverage theo stage.
- [ ] Đã tính **coverage** theo device/version/cửa sổ và phân tích các lớp có `R=0`.
- [ ] Phân biệt **missing nguyên phiên, missing từng event, event sampling và event đến muộn**.
- [ ] Dữ liệu cross-device được nối **chỉ khi hợp pháp và có căn cứ**; còn lại là unknown.
- [ ] Có kiểm tra **server anchor** và tính đầy đủ của chính anchor.
- [ ] Các cận nhận dạng có **giả định đủ coverage trong R1** được nêu rõ.
- [ ] Nếu giả định ấy sai, đã **nới cận** thay vì báo cận quá hẹp.
- [ ] **Không gọi cận 30–55% là CI 95%**.
- [ ] Nếu chạy IPW/MAR, đã báo **X conditioning, positivity, trọng số và mô hình**.
- [ ] Có so mô hình với **outcome neo có thể kiểm chứng**, khi được phép.
- [ ] Có **MNAR sensitivity**, điểm bẻ gãy giả định cho quyết định và giới hạn suy rộng.
- [ ] Không dùng mô hình để **sinh event giả cấp cá nhân như log thật**.
- [ ] Khi phân tích sequence, đã kiểm tra **timestamp, thứ tự và đường thay thế**.
- [ ] Nếu tổng mẫu số `N` chưa biết, **không tự công bố coverage hoặc full-funnel rate**.
- [ ] Dùng nguồn dữ liệu đúng **quyền riêng tư, consent, retention và minimization**.
- [ ] Dashboard ghi **observed vs estimated vs bounded**, mỗi số có denominator và method.
- [ ] Kết luận không nhầm **thiếu telemetry thành drop-off**, không suy quan hệ nhân quả từ funnel mô tả.
- [ ] Đã lưu phiên bản metric, nguồn/snapshot, giả định, code, kiểm tra chất lượng và người phê duyệt kết luận.

## 33. Ghi nhớ

**Không quan sát thấy một sự kiện không có nghĩa người dùng đã không thực hiện nó.** Khi một phần hành trình bị mất do giới hạn thu thập, cần bắt đầu từ **unit, mẫu số, quyền xử lý và trạng thái completeness**, rồi tách **điều quan sát**, **điều không quan sát** và **điều phải giả định**. Một bảng funnel không đúng mẫu số hoặc gộp unknown thành 0 có thể dẫn đến quyết định tối ưu sản phẩm sai.

Trong bộ dữ liệu giả định, server biết **1.200 hành trình**, **900 có telemetry client đầy đủ**, **300 thiếu**, và **240 contact hợp lệ** theo kết quả server. Trong 900 hành trình có stage được biết, có **360 contact opens**. Vì vậy tỷ lệ mở form trên toàn cohort **không biết chính xác**, chỉ có cận logic **30–55%** nếu trạng thái R1 được xác minh đầy đủ và không có false positives. Các điểm ước lượng **40,0% (same-rate)**, **39,50% (device IPW)**, **37,81% (device+Y)** phụ thuộc các **giả định không thể kiểm chứng trực tiếp trên stage của R0**. Server anchor còn cảnh báo rằng tỷ lệ contact ở R1 **22%** khác R0 **14%**, nên dùng observed cohort làm đại diện máy móc là nguy hiểm.

Trong **DATA_ANALYTICS**, quy trình có căn cứ là **đặt câu hỏi → xác định journey và nguồn cohort hợp lệ → đo coverage và QA event → giữ unknown → tính bounds → ngoại suy MAR nếu có lý do → kiểm tra anchor → chạy MNAR sensitivity → báo uncertainty và điều kiện quyết định**. Việc “ước lượng phần chưa thấy” tốt nhất là **một phân tích tổng hợp minh bạch về giới hạn hiểu biết**, không phải lời hứa khôi phục chính xác từng bước mà hệ thống không được phép hoặc không thể quan sát.
