# Xác định primary metric, secondary metric và guardrail metric

Một thử nghiệm A/B trên ứng dụng cho thuê tài sản có thể làm người dùng tạo yêu cầu thuê nhiều hơn nhưng đồng thời khiến họ gửi nhiều yêu cầu hỗ trợ, gặp lỗi thanh toán hoặc chờ trang tải lâu hơn. Nếu nhóm chỉ đo **một tỷ lệ chuyển đổi đang tăng**, họ có thể triển khai một phiên bản gây tổn hại trải nghiệm. Ngược lại, nếu chọn hàng chục KPI đều là “mục tiêu chính”, nhóm có thể chọn ra số đẹp nhất sau khi xem kết quả và không còn một quy tắc quyết định đáng tin.

Bài học **“Xác định primary metric, secondary metric và guardrail metric”** thuộc chương **Thiết kế A/B test cơ bản** của module **DATA_ANALYTICS**. Trong quy trình chuyển câu hỏi kinh doanh thành kế hoạch phân tích, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, chúng ta cần chọn **một chỉ số dẫn dắt quyết định**, một bộ chỉ số giúp giải thích cơ chế và những giới hạn an toàn trước khi nhìn vào kết quả.

Điểm cốt lõi: **primary metric trả lời thử nghiệm có mang lại lợi ích mục tiêu hay không; secondary metrics cho biết các cơ chế và tác động đi kèm; guardrail metrics đặt giới hạn không được gây hại quá mức.** Vai trò khác nhau dẫn đến cách định nghĩa, kiểm định và ra quyết định khác nhau.

Các số liệu xuyên suốt trong bài đều là **dữ liệu giả định cho học tập**, không phải kết quả thực của doanh nghiệp.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt vai trò **primary**, **secondary** và **guardrail** theo quyết định kinh doanh, thay vì theo tên chỉ số.
2. Chọn một primary metric có quan hệ rõ với giả thuyết sản phẩm và đơn vị randomization.
3. Viết **metric contract** gồm quần thể, tử số, mẫu số, nguồn, cửa sổ, timezone, điều kiện trưởng thành và xử lý thiếu dữ liệu.
4. Chọn secondary metrics để khám phá cơ chế, hệ quả ngoài dự kiến và phân khúc, nhưng không biến chúng thành nhiều “cơ hội thắng”.
5. Đặt guardrails với **hướng xấu**, ngưỡng tổn hại chấp nhận được, phương pháp bất định và quy tắc dừng/cảnh báo.
6. Tính chênh lệch tuyệt đối, tương đối, sai số chuẩn và khoảng tin cậy trên số liệu A/B giả định; diễn giải **lợi ích cùng rủi ro**.
7. Nhận diện các lỗi như chọn mẫu số sau treatment, chênh tracking, sample ratio mismatch, peeking và bỏ qua phụ thuộc trong cùng user.
8. Xây một **measurement plan** có thể thực thi và tái lập bằng Python/R trước khi khởi chạy thử nghiệm.

## 1. Ba vai trò metric trong cùng một quyết định

Giả sử nhóm thử nghiệm một giao diện tìm kiếm mới, randomize người dùng đủ điều kiện vào **A (hiện tại)** hoặc **B (mới)**, và theo dõi 7 ngày.

| Vai trò | Câu hỏi | Ví dụ phù hợp | Dùng vào quyết định như thế nào? |
| --- | --- | --- | --- |
| **Primary metric** | B có cải thiện mục tiêu cốt lõi không? | Tỷ lệ người dùng được phân bổ tạo **ít nhất một yêu cầu thuê hợp lệ trong 7 ngày** | Kiểm định giả thuyết chính và đánh giá mức lợi ích tối thiểu đáng triển khai |
| **Secondary metrics** | Điều gì đi kèm với thay đổi, và cơ chế có như kỳ vọng? | Tỷ lệ xem chi tiết, số yêu cầu/người, tỷ lệ xác nhận, phân khúc người mới | Giải thích, kiểm tra giả thuyết phụ, phát hiện trade-off và tạo câu hỏi mới |
| **Guardrail metrics** | Có làm tổn hại điều cần bảo vệ không? | Tỷ lệ người dùng phát sinh ticket hỗ trợ, crash, lỗi thanh toán, độ trễ phản hồi | Quy định ngưỡng không chấp nhận, cảnh báo, tạm dừng hoặc chặn rollout |

**Cùng một KPI có thể là primary ở thử nghiệm này và guardrail ở thử nghiệm khác.** Ví dụ tỷ lệ lỗi thanh toán là **primary** khi đánh giá thay đổi hệ thống thanh toán, nhưng có thể là **guardrail** khi thử giao diện tìm kiếm. Việc phân loại phải dựa vào **mục tiêu can thiệp, rủi ro và quy tắc quyết định**, không phải danh sách KPI bất biến.

### 1.1. Ba vai trò không phải ba bộ dữ liệu tách biệt

Một người được phân vào B có thể đóng góp:

- **Một giá trị 0/1** cho primary: có tạo ít nhất một yêu cầu trong 7 ngày không?
- **Một số đếm** cho secondary: tạo bao nhiêu yêu cầu?
- **Một giá trị 0/1** cho guardrail: có tạo ticket hỗ trợ trong 7 ngày không?

Các kết quả có thể **tương quan trong cùng người** và được đo trên **cùng cohort được phân bổ**. Không được gọi mỗi event là một đơn vị ngẫu nhiên độc lập nếu randomization thực hiện theo user_id.

### 1.2. Metric tree và giả thuyết sản phẩm

Một metric tree ngắn:

~~~text
Giả thuyết: Trình bày kết quả tìm kiếm rõ ràng hơn
        |
        v
Người dùng dễ tìm tài sản phù hợp
        |
        +-- Secondary: Xem chi tiết tài sản
        +-- Secondary: Số yêu cầu/người
        |
        v
Primary: Có >=1 yêu cầu thuê hợp lệ / user trong 7 ngày
        |
        +-- Guardrail: Ticket hỗ trợ không tăng quá ngưỡng
        +-- Guardrail: Lỗi thanh toán không tăng quá ngưỡng
        +-- Guardrail: Độ trễ/crash không vượt giới hạn
~~~

Đây là **lý thuyết thay đổi cần kiểm chứng**, không phải bằng chứng các bước trong cây chắc chắn là quan hệ nhân quả. Một secondary như số lần xem sau treatment có thể là **mediator**; dùng nó để lọc người phân tích có thể phá tính ngẫu nhiên của nhóm gốc.

## 2. Chốt quyết định và estimand trước khi chọn tên chỉ số

Câu hỏi cần trả lời không phải “chúng ta có bao nhiêu event?” mà là:

> Nếu gán phiên bản B thay A cho cùng quần thể người dùng đủ điều kiện, **xác suất tạo ít nhất một yêu cầu thuê hợp lệ trong 7 ngày** thay đổi bao nhiêu và có gây tác hại không chấp nhận được?

Ký hiệu:

- \(Z_i\in\{0,1\}\): **phân bổ** user \(i\) vào A hoặc B.
- \(Y_i(z)\): người đó có ít nhất một yêu cầu thuê hợp lệ trong 7 ngày **nếu được gán** phiên bản \(z\).
- \(G_i(z)\): người đó có ít nhất một ticket hỗ trợ trong 7 ngày nếu được gán \(z\).

Primary estimand dạng **intention-to-treat (ITT)** trên quần thể được randomize đủ điều kiện:

\[
\Delta_Y
=
E[Y_i(1)]-E[Y_i(0)].
\]

Đối với outcome nhị phân, \(\Delta_Y\) đo **điểm xác suất**, báo theo **điểm phần trăm (percentage points, pp)**.

Guardrail estimand cho ticket:

\[
\Delta_G
=
E[G_i(1)]-E[G_i(0)].
\]

Ticket là biến cố **bất lợi**, nên \(\Delta_G>0\) mang hướng xấu. Với chỉ số **lợi ích** như crash-free rate, hướng xấu sẽ là \(\Delta<0\). Cần viết hướng xấu cho từng guardrail.

### 2.1. Tại sao ưu tiên phân tích theo assignment?

Trong thử nghiệm có randomization theo người:

1. Đơn vị được gán nhánh **trước khi thấy outcome**.
2. Mỗi user_id có một assignment chính thức trong thời gian thử nghiệm.
3. Primary được tính trên cohort đủ điều kiện **theo assignment**, kể cả người không nhấp/tương tác với giao diện mới.
4. So sánh “người thật sự dùng” B với “người không dùng” có thể bị **self-selection**, không còn giữ được tính cân bằng do randomization.

Nếu exposure delivery gặp lỗi, phải ghi tình trạng này như một sự cố triển khai và cân nhắc phân tích bổ sung có estimand rõ ràng; không tự loại những người “không thấy B” rồi gọi kết quả còn lại là ITT.

### 2.2. Phân biệt unit of randomization, unit of analysis và unit of observation

| Đơn vị | Ví dụ | Sai lầm cần tránh |
| --- | --- | --- |
| **Randomization unit** | `user_id` | Gán cùng user vào hai nhánh qua thiết bị khác nhau |
| **Analysis unit của primary** | Một dòng trên mỗi `user_id` | Đếm số event như số người độc lập |
| **Observation unit trong log** | Event view/click/request | Mỗi user có nhiều event, JOIN có thể nhân dòng |
| **Guardrail unit** | User có ticket hoặc request có lỗi, tùy định nghĩa | Dùng mẫu số “những người đã click” mà không xét hậu treatment |
| **Cụm phụ thuộc cao hơn** | Hộ gia đình, chi nhánh, khu vực | Spillover làm kết quả các user không độc lập |

Khi treatment được gán theo **chi nhánh** thay vì user, inference phải phù hợp **cấp chi nhánh**. Không được tăng độ chắc chắn giả tạo bằng cách coi 100.000 request của 10 chi nhánh là 100.000 lần randomization.

## 3. Viết metric contract trước khi chạy thử nghiệm

Tên “conversion rate” không đủ. Một hợp đồng đo lường (*metric contract*) giúp nhóm sản phẩm, dữ liệu, kỹ thuật và QA dùng cùng một định nghĩa.

| Trường contract | Primary ví dụ | Cần xác định cụ thể |
| --- | --- | --- |
| **Tên** | User request conversion 7d | Tên business dễ đọc, version định nghĩa |
| **Quần thể** | Mọi user được randomize hợp lệ trong kỳ | Eligibility xác định trước assignment |
| **Đơn vị** | Một user_id duy nhất | Identity mapping, user hợp nhất đa thiết bị |
| **Nhóm** | A hoặc B theo assignment gốc | Tỷ lệ dự kiến 50:50 và seed/config |
| **Tử số** | User có ≥1 request hợp lệ tạo trong 7 ngày từ assignment | Request hợp lệ, event time, loại test/bot |
| **Mẫu số** | Tất cả user đủ điều kiện đã được phân bổ và có đủ cửa sổ đo | Không lọc chỉ những người có hoạt động |
| **Cửa sổ** | `[assigned_at, assigned_at + 7 days)` | Quy tắc nửa mở, timezone/UTC |
| **Độ trưởng thành** | Đã qua 7 ngày và thời gian đến muộn theo nguồn | Chốt as-of để không gán chưa biết thành 0 |
| **Nguồn** | Assignment service + bảng request chuẩn | Đối soát phiên bản và lineage |
| **Giá trị thiếu** | Outcome chưa xác minh phải có trạng thái rõ | Không impute 0 tùy tiện |
| **Trọng số** | Mỗi user đủ điều kiện có trọng số 1 | Nếu mẫu không đồng xác suất, định nghĩa riêng |
| **Bộ lọc** | Loại test account theo chính sách chốt trước | Không loại theo outcome sau khi thấy kết quả |
| **Statistical method** | Hiệu hai tỷ lệ theo user; CI/kiểm định phù hợp | Mức ý nghĩa, phương pháp, độc lập và cụm |
| **Decision threshold** | Lợi ích tối thiểu có ý nghĩa kinh doanh | Không đồng nhất với MDE dùng cho power |
| **Owner/check** | Product + Analytics + Data Engineering | Ai xác nhận tracking, ai duyệt contract |

**Điều kiện đủ quan sát không nên bị đánh đồng với “người mở ứng dụng”.** Một user được phân bổ nhưng không mở app có thể vẫn thuộc mẫu số ITT nếu quần thể nghiên cứu quy định như vậy. Nếu thiết kế chỉ randomize **khi user kích hoạt một trigger trước treatment**, điều kiện trigger phải được ghi riêng và nhất quán.

### 3.1. Giữ sự nhất quán của cùng contract giữa A và B

Một hợp đồng đo lường còn cần bảo đảm:

- Cùng định nghĩa **request hợp lệ** ở hai nhánh.
- Cùng event time, timezone, cửa sổ tính và quy tắc backfill.
- Cùng cách đếm user hợp nhất, trùng request, tài khoản test và xử lý dữ liệu thiếu.
- Hệ thống A/B không phát sự kiện chuyển đổi theo những cơ chế khác nhau.
- Cùng thời điểm chốt và độ trưởng thành; không so B mới phân bổ hôm qua với A đã có 7 ngày theo dõi.

Nếu thay đổi contract giữa thử nghiệm, cần đánh dấu version và đánh giá tác động lên suy luận; không âm thầm đổi định nghĩa cho đến khi kết quả đạt ngưỡng mong muốn.

## 4. Chọn primary metric: một câu hỏi chính, một phép quyết định chính

Primary tốt thường đáp ứng đồng thời:

1. **Phản ánh lợi ích cần quyết định**: gắn với bước tạo giá trị, không chỉ hoạt động bề mặt.
2. **Nhạy với can thiệp dự kiến**: đủ gần trong hành trình để có thể thay đổi trong horizon thử nghiệm.
3. **Có đơn vị và mẫu số vững**: thường ưu tiên user-level khi randomize user.
4. **Có nguồn đo tin cậy và chất lượng cân bằng giữa nhánh**.
5. **Có baseline đủ để lập power/MDE**.
6. **Không dễ bị thao túng**: tăng click giả, mở màn hình nhưng không tăng giá trị thực.
7. **Có tính diễn giải**: +0,8 pp từ 12% là thông điệp rõ ràng hơn một điểm số tự xây chưa ai hiểu.
8. **Có quy tắc thắng/thua/không kết luận định trước**.

### 4.1. Vì sao không chọn mọi secondary thành primary?

Giả sử theo dõi 10 chỉ số và sau thử nghiệm chọn chỉ số có p-value nhỏ nhất để gọi “thành công”. Nếu các kiểm định độc lập và mỗi phép ở mức sai lầm loại I 5%, xác suất có **ít nhất một kết quả dương tính giả** dưới mọi giả thuyết không là:

\[
1-(1-0{,}05)^{10}\approx\boxed{40{,}13\%}.
\]

Trong thực tế các metric có thể tương quan, nên **40,13% chỉ là ví dụ dưới giả định độc lập**, không phải con số cố định cho mọi dashboard. Bài học là **nhiều “cơ hội thắng” làm sai diễn giải lỗi loại I** nếu không có kế hoạch điều chỉnh.

Đối với thử nghiệm cơ bản, chọn **một primary metric được đăng ký trước** là cách đơn giản để giữ một câu hỏi xác nhận rõ ràng. Với nhiều **co-primary metrics** thực sự cần thiết, phải định nghĩa quy tắc giao/hợp, alpha allocation và power phù hợp — không chỉ đổi tên vài KPI thành “cùng chính”.

### 4.2. Primary: tỷ lệ user tạo yêu cầu hay tổng số yêu cầu?

Đây là **hai estimand khác nhau**:

- **User conversion:** Số user có ≥1 request / số user đủ điều kiện. Mỗi user đóng góp một 0/1.
- **Requests per user:** Tổng số request hợp lệ / số user đủ điều kiện. Người tạo nhiều request đóng góp nhiều outcome.

Một thử nghiệm có thể làm số request tăng nhờ một số khách tạo lặp nhưng **không** làm nhiều người hơn lần đầu tạo yêu cầu. Nếu mục tiêu sản phẩm là **mở rộng số người tạo nhu cầu**, user conversion có thể là primary phù hợp hơn, còn requests/user là secondary.

Không dùng **request conversion rate** mà không nói mẫu số là user, request hay session. Trong phân tích A/B, mơ hồ mẫu số là một trong những nguồn quyết định sai phổ biến nhất.


## 5. Secondary metrics: giải thích cơ chế và tác động phụ

**Secondary metrics** giúp trả lời “B thay đổi điều gì khác?” và “giả thuyết cơ chế có được dữ liệu ủng hộ không?”. Chúng thường được thiết kế **trước thử nghiệm**, nhưng có thể có một phần **exploratory** bổ sung sau khi xem dữ liệu, phải gắn nhãn rõ.

Với giao diện tìm kiếm:

| Secondary metric | Định nghĩa gợi ý | Câu hỏi | Rủi ro diễn giải |
| --- | --- | --- | --- |
| **Detail-view user rate** | User có ≥1 lần xem chi tiết / user được phân bổ đủ điều kiện | Người dùng có đi sâu hơn không? | Click có thể tăng do tò mò hoặc khó tìm thông tin |
| **Requests per assigned user** | Tổng request hợp lệ / tất cả user đã được phân bổ | Mức nhu cầu tạo ra trên mỗi user thay đổi? | Phân phối có đuôi dài và nhiều 0 |
| **Qualified request rate** | User có ≥1 yêu cầu đạt tiêu chuẩn chất lượng / user đủ điều kiện | Tăng conversion có đi cùng chất lượng? | Tiêu chuẩn “qualified” phải thống nhất và trưởng thành |
| **Confirmation rate within 24h** | Số request được xác nhận đúng hạn / số request trưởng thành hợp lệ | Các yêu cầu tạo ra có được đáp ứng? | Mẫu số request **phát sinh sau treatment**; không tự diễn giải như causal effect có điều kiện |
| **Time to first request** | Thời gian từ assignment tới request, có censoring | Người dùng hành động nhanh hơn? | Chỉ tính trên những người chuyển đổi dễ gây selection |
| **Segment outcomes** | Hiệu ứng theo nhóm khách/khu vực xác định trước | Hiệu quả có khác giữa nhóm quan trọng? | Nhiều phân nhóm, power thấp; cần tương tác đúng thiết kế |

Một secondary tốt nên có **vai trò trong metric tree**: phát hiện khía cạnh cơ chế, chất lượng nhu cầu, hoặc ảnh hưởng tích cực/tiêu cực không nằm trong primary.

### 5.1. Secondary không phải “primary dự phòng”

Nếu primary không cải thiện đáng tin nhưng CTR tăng mạnh, không được đổi câu chuyện sau thử nghiệm thành “B thắng do CTR”. CTR có thể là **kết quả thứ cấp có ích cho nghiên cứu tiếp**, nhưng giả thuyết xác nhận ban đầu vẫn chưa đạt.

Có thể định nghĩa trước **quy trình kiểm định tuần tự (gatekeeping)**: ví dụ chỉ đánh giá một secondary confirmatory sau khi primary đạt, hoặc phân bổ alpha cho nhiều mục tiêu. Điều này cần kế hoạch multiplicity và power tương ứng, không phải quyền đổi mục tiêu tùy kết quả.

### 5.2. Phân khúc: effect modification khác với chọn mẫu sau kết quả

Nếu xem hiệu quả ở khách mới và khách quay lại, nên dùng **nhãn tại thời điểm assignment**. Không lọc “người đã xem tài sản” sau phân bổ rồi so A/B như thể còn là cùng nhóm randomize; việc xem tài sản có thể bị treatment tác động.

Tương tự, “B có ý nghĩa thống kê ở mobile nhưng A không có ý nghĩa ở desktop” **không** chứng minh sự khác biệt hiệu ứng theo thiết bị. Muốn kiểm tra heterogeneity, cần ước lượng **interaction/hiệu giữa hai hiệu ứng**, kèm điều chỉnh nhiều kiểm định và cỡ mẫu.

### 5.3. Secondary là chỉ báo tốt, nhưng đừng để quá nhiều

Một bộ secondary thực tế nên tập trung vào vài mắt xích quan trọng và nhóm rủi ro đã dự kiến. Mỗi metric cần owner, định nghĩa, nguồn và hành động cụ thể nếu tăng/giảm. Nếu cả nhóm không biết sẽ làm gì khi “scroll depth” tăng, có thể chỉ số này không cần nằm trong scorecard chính.

## 6. Guardrail metrics: ràng buộc an toàn chứ không chỉ theo dõi cho có

**Guardrail** là chỉ số bảo vệ những điều doanh nghiệp không sẵn sàng đánh đổi chỉ để tăng primary. Ví dụ:

- Tỷ lệ người dùng gặp **lỗi thanh toán**.
- Tỷ lệ **crash** hoặc độ ổn định ứng dụng.
- Số người tạo **ticket hỗ trợ** liên quan hành trình tìm thuê.
- Thời gian phản hồi, p95 latency, timeout.
- Tỷ lệ yêu cầu thuê bị hủy hoặc bị khiếu nại.
- Các dấu hiệu rủi ro về quyền riêng tư, gian lận hoặc độ tin cậy vận hành (cần chính sách chuyên biệt).

**Không có ý nghĩa thống kê ở guardrail không tương đương an toàn.** Một thử nghiệm nhỏ có thể không phát hiện tổn hại lớn hiếm gặp. Nếu muốn khẳng định tác hại không vượt một giới hạn, cần đặt **ngưỡng và phương pháp nhận diện** phù hợp.

### 6.1. Viết hướng xấu và ngưỡng tổn hại tối đa

Guardrail giả định là **user support-ticket rate** trong 7 ngày:

\[
g_z=P(\text{user có }\ge1\text{ ticket trong 7 ngày}\mid Z=z).
\]

Định nghĩa chênh lệch **B − A**:

\[
\Delta_G=g_B-g_A.
\]

Hướng bất lợi: \(\Delta_G>0\). Nhóm nhất trí từ trước rằng **mức tăng tối đa có thể chấp nhận** là:

\[
\delta_G=+0{,}002=+\boxed{0{,}2\text{ điểm phần trăm}}.
\]

Vậy mục tiêu bảo vệ là có đủ bằng chứng rằng **\(\Delta_G<\delta_G\)** theo tiêu chuẩn bất định đã đăng ký. Nếu sử dụng giới hạn trên của khoảng tin cậy, **mức trên phải thấp hơn ngưỡng** mới có thể tuyên bố đáp ứng ràng buộc thống kê đó.

Một quy tắc minh họa bảo thủ:

> Guardrail được xem là **đã đủ bằng chứng không vượt giới hạn** khi **cận trên của khoảng tin cậy hai phía 95% cho \(\Delta_G\)** nhỏ hơn +0,2 pp, đồng thời không có cảnh báo an toàn nghiêm trọng hoặc sai lệch dữ liệu.

Đây là một cách đặt tiêu chí chứ không phải bắt buộc cho mọi công ty. Đối với non-inferiority formal, có thể dùng **giới hạn tin cậy một phía** và alpha đã chốt từ đầu; không đổi cách tính sau khi nhìn dữ liệu.

### 6.2. Ba trạng thái guardrail nên phân biệt

| Trạng thái | Bằng chứng | Cách hành động |
| --- | --- | --- |
| **Đủ bằng chứng đáp ứng ngưỡng** | Cận trên phù hợp dưới mức hại tối đa cho phép; nguồn đo hợp lệ | Có thể xem xét qua guardrail, còn phải xét các rủi ro khác |
| **Chưa đủ bằng chứng** | Khoảng bất định chạm/vượt ngưỡng nhưng chưa chứng minh hại vượt ngưỡng | Không gọi là “an toàn”; điều tra, thêm dữ liệu hoặc giữ rollout tùy rủi ro |
| **Cảnh báo hại rõ hoặc sự cố nghiêm trọng** | Có bằng chứng đáng tin vượt ngưỡng, hoặc tín hiệu vận hành khẩn cấp | Thực hiện quy trình tạm dừng/rollback được phê duyệt |

Đặc biệt, **cận trên > ngưỡng không tự chứng minh tác hại thực > ngưỡng**. Nó chỉ nói **chưa loại trừ được tác hại lớn như vậy** theo tiêu chuẩn đã chọn. Ngược lại, nếu cận dưới cũng vượt ngưỡng thì có bằng chứng mạnh hơn về mức hại không chấp nhận.

### 6.3. Guardrail hiếm và guardrail phi tỷ lệ

Tỷ lệ crash nghiêm trọng có thể chỉ 0,01%, nên một thử nghiệm ngắn không đủ power để loại trừ một mức tăng nhỏ nhưng quan trọng. Cần kết hợp giám sát vận hành, rollout từng bước, cảnh báo theo ngưỡng tuyệt đối và kế hoạch xử lý sự cố; không tuyên bố “crash không tăng” từ 0 vs 1 sự kiện với rất ít người.

**p95 latency** là một phân vị của phân phối thời gian phản hồi, không phải trung bình Bernoulli. Phải định nghĩa p95 theo **request hay user**, nguồn thời gian, số request, xử lý timeout và phương pháp CI/so sánh theo thiết kế (có thể bootstrap theo user hoặc cụm). Không đưa p95 vào công thức SE của tỷ lệ 0/1.

Nếu nhiều guardrail cùng cần giữ, nên quy định chúng tạo **hợp đồng an toàn đa tiêu chí**: tất cả ràng buộc trọng yếu phải được đáp ứng, với mức lỗi và logic quyết định rõ. Không chọn guardrail “đẹp nhất” để thay thế một guardrail có hại.

## 7. Bộ số liệu A/B xuyên suốt: primary tốt hơn, guardrail chưa đạt tiêu chí

Dữ liệu **giả định** sau được tạo để người học thực hành; không phản ánh doanh nghiệp thật. Mỗi nhánh có **20.000 người dùng đủ điều kiện, được phân bổ ngẫu nhiên**, có **một dòng kết quả trên mỗi user**, và đã đủ 7 ngày theo dõi. Giả định các user độc lập cho phép tính CI minh họa; phần sau sẽ xét điều kiện thực tế.

| Metric sau 7 ngày | Nhánh A | Nhánh B | Vai trò |
| --- | ---: | ---: | --- |
| **User được randomize đủ điều kiện** | **20.000** | **20.000** | Mẫu số user-level |
| User có ≥1 request hợp lệ | **2.400** | **2.660** | **Primary** |
| User có ≥1 lượt xem chi tiết | 8.000 | 9.000 | Secondary |
| Tổng số request hợp lệ | 5.000 | 5.600 | Secondary số đếm/user |
| User có ≥1 ticket hỗ trợ | **80** | **110** | **Guardrail** |

Các metric ở trên cùng cửa sổ user-level 7 ngày. Có thể có nhiều request trên mỗi người, nhưng **mỗi user được đếm tối đa một lần ở primary và guardrail**.

Quy tắc quyết định đã đặt trước:

- Primary: B cần cải thiện **ít nhất +0,5 điểm phần trăm** để có giá trị kinh doanh đáng triển khai và có bằng chứng thống kê tương ứng.
- Guardrail ticket: không chấp nhận mức tăng trên **+0,2 điểm phần trăm**, yêu cầu đủ bằng chứng theo cận trên CI đã chọn.
- Secondary: dùng để giải thích, không thay primary nếu primary thất bại.
- Khi có sự cố an toàn rõ ràng, chính sách tạm dừng vận hành được ưu tiên; không dùng scorecard thống kê để trì hoãn xử lý sự cố.

**+0,5 pp là ngưỡng hiệu quả kinh doanh tối thiểu có ý nghĩa (minimum worthwhile effect)**, còn **MDE — minimum detectable effect** là tham số thiết kế power. Hai khái niệm này có thể chọn bằng nhau trong một kế hoạch nhưng **không phải cùng định nghĩa**.

## 8. Tính và diễn giải primary: hiệu tuyệt đối, hiệu tương đối, CI

Primary rate nhánh A:

\[
\hat p_A=\frac{2.400}{20.000}=\boxed{12{,}0\%}.
\]

Primary rate nhánh B:

\[
\hat p_B=\frac{2.660}{20.000}=\boxed{13{,}3\%}.
\]

**Chênh lệch tuyệt đối B − A**:

\[
\widehat\Delta_Y=\hat p_B-\hat p_A
=0{,}133-0{,}120
=\boxed{0{,}013=+1{,}3\text{ pp}}.
\]

**Lift tương đối** so với baseline A:

\[
\frac{\hat p_B-\hat p_A}{\hat p_A}
=\frac{0{,}013}{0{,}12}
\approx\boxed{10{,}83\%}.
\]

**Không viết “tăng 10,83 điểm phần trăm”**: +1,3 pp là hiệu tuyệt đối, +10,83% là mức tăng tương đối.

### 8.1. Sai số chuẩn và khoảng tin cậy minh họa

Với hai nhóm user-level Bernoulli **độc lập**, ước lượng phương sai không gộp cho hiệu hai tỷ lệ là:

\[
\widehat{\mathrm{SE}}(\widehat\Delta_Y)
=
\sqrt{
\frac{\hat p_A(1-\hat p_A)}{n_A}
+
\frac{\hat p_B(1-\hat p_B)}{n_B}
}.
\]

Thế số:

\[
SE_Y=
\sqrt{
\frac{0{,}12(0{,}88)}{20.000}
+
\frac{0{,}133(0{,}867)}{20.000}
}
\approx\boxed{0{,}0033235=0{,}33235\text{ pp}}.
\]

Khoảng Wald hai phía xấp xỉ 95%:

\[
CI_{95\%}
=
\widehat\Delta_Y\pm1{,}96SE_Y
\approx
0{,}013\pm0{,}006514
\]

\[
\boxed{CI_Y\approx[+0{,}649;\ +1{,}951]\text{ pp}}.
\]

**Cách đọc:** Dưới các điều kiện lấy mẫu và mô hình đã nêu, khoảng cho hiệu **B − A** nằm trên 0. Cận dưới khoảng **+0,649 pp** cũng cao hơn ngưỡng lợi ích tối thiểu **+0,5 pp** trong kế hoạch minh họa. Vì vậy, **primary đạt tiêu chí lợi ích đã chọn** theo xấp xỉ này.

**Giới hạn:** Đây là Wald CI dùng để minh họa số học, không phải tự động phù hợp cho mọi tỷ lệ hiếm, phụ thuộc theo nhóm, phân bổ khác 50:50, dừng tuần tự hoặc outcome đến muộn. Cần phương pháp inference phù hợp thiết kế thật.

### 8.2. “Significant” và “có ý nghĩa kinh doanh” khác nhau

Một chênh lệch +0,05 pp có thể có p-value rất nhỏ khi có hàng triệu người, nhưng không đáng chi phí triển khai. Ngược lại, +2 pp quan trọng về kinh doanh có thể chưa đủ bằng chứng với thử nghiệm nhỏ.

Vì vậy scorecard cần báo **cả ước lượng hiệu ứng, CI và ngưỡng lợi ích**, không chỉ “p<0,05”.

## 9. Tính guardrail ticket: phân biệt hại và chưa chứng minh an toàn

Ticket rate ở A:

\[
\hat g_A=\frac{80}{20.000}
=\boxed{0{,}40\%}.
\]

Ticket rate ở B:

\[
\hat g_B=\frac{110}{20.000}
=\boxed{0{,}55\%}.
\]

Hiệu B − A:

\[
\widehat\Delta_G
=0{,}0055-0{,}0040
=\boxed{0{,}0015=+0{,}15\text{ pp}}.
\]

Phần trăm tăng tương đối là \(0{,}15/0{,}40=37{,}5\%\) so với tỷ lệ ticket baseline A; nó không có nghĩa tăng 37,5 pp.

Theo giả định Bernoulli độc lập trên user, sai số chuẩn:

\[
SE_G=
\sqrt{
\frac{0{,}004(0{,}996)}{20.000}
+
\frac{0{,}0055(0{,}9945)}{20.000}
}
\approx\boxed{0{,}0006875=0{,}06875\text{ pp}}.
\]

Khoảng Wald hai phía minh họa:

\[
CI_{95\%,G}
\approx 0{,}0015\pm1{,}96(0{,}0006875)
\]

\[
\boxed{
CI_G\approx[+0{,}015;\ +0{,}285]\text{ pp}.
}
\]

Ngưỡng tổn hại tối đa đã chốt: **+0,2 pp**. Cận trên **+0,285 pp > +0,2 pp**, nên **chưa có đủ bằng chứng để loại trừ mức tăng ticket quá ngưỡng** theo tiêu chuẩn đã chọn.

Điều quan trọng:

- Ước lượng điểm **+0,15 pp** nằm dưới +0,2 pp, nhưng **không đủ** để tuyên bố guardrail an toàn.
- Cận dưới **+0,015 pp > 0** gợi ý có sự tăng ticket dưới xấp xỉ, nhưng **chưa chứng minh mức tăng thật vượt +0,2 pp**, vì cận dưới thấp hơn ngưỡng đó.
- Nếu có sự cố nghiêm trọng được xác minh, không cần chờ khoảng tin cậy để thực hiện quy trình bảo vệ người dùng.
- Với outcome hiếm hoặc số event ít hơn, nên cân nhắc các khoảng/phương pháp khác phù hợp dữ liệu và mục tiêu non-inferiority.

### 9.1. Kết luận cho thử nghiệm giả định

**Primary:** Đủ bằng chứng cho lợi ích trên ngưỡng đã chọn trong phép tính minh họa.

**Secondary:** Tỷ lệ xem chi tiết tăng từ 40% lên 45%; số request/user tăng từ 0,25 lên 0,28, nhưng đây là thông tin giải thích và cần inference đúng loại outcome nếu muốn xác nhận.

**Guardrail:** Tỷ lệ ticket tăng quan sát từ 0,40% lên 0,55%; **chưa đáp ứng tiêu chí chứng minh không vượt mức hại +0,2 pp**.

**Quyết định minh họa: KHÔNG phê duyệt rollout toàn bộ chỉ dựa vào primary.** Cần điều tra vì sao ticket tăng, xác minh dữ liệu, đối chiếu mức độ nghiêm trọng và tuân thủ quy trình tạm dừng/đánh giá an toàn. Không xem việc “thu thêm mẫu để guardrail đạt” là mục tiêu tự thân nếu có tín hiệu gây hại thực tế.


## 10. Chọn mẫu số theo estimand, không theo bảng dễ truy vấn

Các KPI “conversion rate” có thể cùng tên nhưng trả lời những câu hỏi khác nhau:

| Metric | Tử số | Mẫu số | Đơn vị và ý nghĩa |
| --- | --- | --- | --- |
| **User conversion** | User có ≥1 request hợp lệ | Tất cả assigned user đủ điều kiện | Xác suất một user tạo nhu cầu |
| **Session-to-request rate** | Session có ≥1 request | Session hợp lệ | Xác suất một session tạo request; có nhiều session/user |
| **Listing-detail conversion** | Chi tiết tin có request sau view theo attribution rule | Detail view đủ điều kiện | Khả năng chuyển đổi trên event, nhạy với duplicate/attribution |
| **Requests per user** | Tổng số request hợp lệ | Tất cả assigned user | Mức activity mỗi user, biến đếm |
| **Confirmed requests rate** | Request xác nhận đúng hạn | Request đủ điều kiện và trưởng thành | Chất lượng/khả năng cung ứng của request đã tạo |
| **Support-ticket user rate** | User có ≥1 ticket trong horizon | Tất cả assigned user | Rủi ro có ticket trên mỗi người |
| **Support tickets per user** | Tổng ticket hợp lệ | Tất cả assigned user | Cường độ ticket, bị chi phối bởi user có nhiều sự cố |

**Không được thay mẫu số mà không đổi tên và ý nghĩa KPI.** Một treatment có thể tạo nhiều request từ cùng một người nên làm requests/user tăng, trong khi user conversion không tăng. Một treatment cũng có thể khiến người gửi request ít hơn nhưng tập request chất lượng cao hơn, làm confirmed requests rate tăng. Cả hai có thể là mô tả thật nhưng không đồng nghĩa primary đã thắng.

### 10.1. Mẫu số sau treatment có thể tạo selection bias

Ví dụ chỉ phân tích “người dùng đã xem chi tiết sản phẩm” để tính chuyển đổi. Nếu phiên bản B làm thay đổi xác suất **xem chi tiết**, hai nhóm sau khi lọc không còn là hai mẫu randomize ban đầu. So B/A trong tập người đã xem có thể trộn tác động treatment và **chọn lọc sau treatment**.

Phép tính này vẫn có thể hữu ích để **mô tả hành trình**, nhưng không tự được diễn giải là causal effect ITT của B. Nếu thật sự muốn tác động ở nhóm được kích hoạt, phải xác định trigger và estimand theo thiết kế, ví dụ kích hoạt được quyết định trước khi treatment có thể ảnh hưởng; sau đó kiểm tra nhận diện.

### 10.2. Tỷ lệ trên request không tự là thử nghiệm ở cấp request

Khi user được randomize, **một user có thể tạo nhiều request**. Tỷ lệ request xác nhận đúng hạn là một tỷ số ngẫu nhiên vì cả tử số và mẫu số có thể bị treatment ảnh hưởng. Việc lấy phương sai theo hàng request như các Bernoulli độc lập sẽ bỏ qua sự phụ thuộc trong user và có thể đổi quần thể được so.

Nếu cần inference, cân nhắc phương pháp tỷ số, delta method hoặc bootstrap theo **đơn vị user được randomize**, với định nghĩa đúng, thay vì một t-test trên hàng request. Nếu một số user tạo 100 request, cần kiểm tra tail và mức tập trung kết quả.

## 11. Cửa sổ đo và cohort trưởng thành

Giả sử primary là **có ≥1 request trong 7 ngày sau assignment**. Không đủ khi chỉ lọc cùng ngày cuối kỳ cho cả A và B nếu user được gán ở các thời điểm khác nhau.

Định nghĩa:

\[
W_i=[t_i,\ t_i+7\text{ ngày}),
\]

trong đó \(t_i\) là timestamp assignment hợp lệ của user \(i\).

Một user chỉ nên được đưa vào phân tích outcome hoàn chỉnh khi có đủ thời gian quan sát cùng **độ trễ thu nhận/đối soát theo nguồn**. Mốc phân tích `as_of_at` phải đủ sau cuối cửa sổ của toàn bộ cohort được phân tích.

### 11.1. Minh họa sai do user chưa trưởng thành

Kỳ giả định kết thúc ngày K. User A được phân bổ ở K−10, có 7 ngày theo dõi. User B được phân bổ ở K−1, mới có 1 ngày. Nếu coi B chưa có request là thất bại, tỷ lệ B sẽ thấp giả.

Lựa chọn hợp lệ phải được **chốt từ kế hoạch**: phân tích chỉ cohort có đủ 7 ngày, hoặc dùng mô hình thời gian đến sự kiện/censoring khi phù hợp. Không âm thầm thay horizon sau khi xem kết quả.

### 11.2. Phân biệt không hoạt động với thiếu tracking

Với primary user conversion:

- User không tạo request thật: **Y=0** nếu có nguồn đủ khả năng xác minh.
- User có request nhưng sự kiện tracking bị mất: **không được mặc định Y=0**.
- User chưa đủ 7 ngày: **outcome chưa trưởng thành** theo contract.
- User test/bot bị loại theo chính sách chốt trước: **không đủ eligibility**.

Sự khác biệt cần được phản ánh trong dataset: các trạng thái `no_event_verified`, `missing_source`, `not_mature` và `ineligible` không nên bị nhập chung vào một giá trị 0.

### 11.3. Cùng một metric, những horizon khác nhau là metric khác

“7-day conversion” và “24-hour conversion” có thể có kết quả khác. Guardrail ticket 7 ngày cũng có thể bỏ lỡ phản hồi sau 14 ngày. Trước thử nghiệm phải cân bằng **tính khả thi của thời gian đo** với **mức độ trễ của hệ quả kinh doanh**, và có thể lên kế hoạch theo dõi dài hạn/holdout nếu sản phẩm có ảnh hưởng chậm.

## 12. Thống kê mô tả và suy luận đúng cho từng loại metric

Những số liệu đều gắn nhãn “metric”, nhưng có cấu trúc thống kê khác nhau.

| Loại metric | Ví dụ | Phép tính | Inference cần cân nhắc |
| --- | --- | --- | --- |
| **Binary user-level** | User có request, user có ticket | Mean của 0/1 trên user | Hiệu hai tỷ lệ, CI theo user |
| **Count per user** | Số request/user, ticket/user | Mean số đếm kể cả 0 | T-test/robust/bootstrapping theo user; zero inflation và outlier |
| **Continuous per user** | Doanh thu/user | Mean trên tất cả user đủ điều kiện | Độ lệch mạnh, outlier, CI theo user |
| **Ratio of totals** | Xác nhận/request | Tổng thành công / tổng request | Tử và mẫu số đều ngẫu nhiên; có thể clustering theo user |
| **Percentile** | p95 latency | Phân vị của mẫu đúng định nghĩa | Bootstrap/quantile inference với cấu trúc lặp phù hợp |
| **Survival/time-to-event** | Thời gian tới request | Phân phối thời gian và censoring | Survival analysis, event maturity |
| **Rare adverse event** | Crash nghiêm trọng | Số user/event có sự cố, exposure | CIs/phương pháp cho tỷ lệ hiếm, giám sát an toàn |

**Không dùng cùng công thức Wald cho mọi chỉ số.** Ví dụ với **tổng request/user**, bảng tổng số 5.000 và 5.600 **không đủ** để tính chính xác SE của mean count: cần phân phối số request **theo từng user** hoặc thông tin phương sai phù hợp. Một vài user tạo rất nhiều request có thể làm phương sai cao.

### 12.1. Biểu đồ nào hữu ích trong scorecard?

- **Primary binary:** tỷ lệ A/B và khoảng tin cậy cho \(\Delta_Y\).
- **Secondary count:** histogram/log-scale phân phối requests/user, tỷ lệ zero, outlier, mean và CI theo user.
- **Guardrail rare:** số tuyệt đối, tỷ lệ, chênh pp, upper bound so với ngưỡng, bảng mức độ nghiêm trọng.
- **Latency:** phân phối/p95 theo nhánh, so timeout, thiết bị/khu vực, thay đổi exposure.
- **Theo thời gian:** diễn biến KPI theo cohort assignment đã trưởng thành, nhưng tránh quyết định lặp tùy ý khi thiết kế là fixed-horizon.

Khi báo theo thiết bị hoặc hệ điều hành, cần bảo đảm metric denominators cùng điều kiện, không làm lộ thông tin cá nhân không cần thiết.

## 13. Cỡ mẫu, baseline và MDE: chọn dựa trên primary

Trước thử nghiệm, **power analysis** giúp kiểm tra liệu kế hoạch có cơ hội phát hiện một hiệu ứng đủ quan trọng trong thời gian/cỡ cohort dự kiến.

Các đầu vào tối thiểu:

- Baseline primary \(p_0\), tốt nhất từ cohort lịch sử **cùng định nghĩa**.
- **MDE** trên thang tuyệt đối hoặc tương đối có ghi rõ.
- Mức ý nghĩa \(\alpha\), ví dụ **hai phía 0,05**, được chốt trong kế hoạch.
- Power mục tiêu \(1-\beta\), ví dụ **80%**.
- Tỷ lệ phân bổ (50:50 hay khác), đơn vị ngẫu nhiên hóa.
- Số user/ngày hợp lệ, độ dài exposure, trưởng thành outcome và mức thiếu dự kiến.
- Cấu trúc phụ thuộc, interference và design effect nếu randomize theo cụm.

### 13.1. Công thức gần đúng cho hai tỷ lệ độc lập

Để lập kế hoạch sơ bộ cho phân bổ 1:1, hiệu tuyệt đối nhỏ \(\delta\), hai tỷ lệ gần \(p_0\), một xấp xỉ đơn giản:

\[
n_{\mathrm{per\ arm}}\approx
\frac{
2\bigl(z_{1-\alpha/2}+z_{1-\beta}\bigr)^2
p_0(1-p_0)
}{\delta^2}.
\]

Dưới giả định \(p_0=0,12\), \(\delta=0,01\) (= +1 pp), \(\alpha=0,05\) hai phía, power=80%, lấy \(z_{0,975}\approx1,96\) và \(z_{0,8}\approx0,84\):

\[
n\approx
\frac{2(1,96+0,84)^2(0,12)(0,88)}
{0,01^2}
\]

\[
\approx\boxed{16.558\text{ user mỗi nhánh (xấp xỉ)}}.
\]

Đây là **công thức gần đúng để minh họa**, chưa phản ánh toàn bộ khác biệt \(p_1\) so với \(p_0\), hiệu chỉnh liên tục, phân phối thực, kiểm định dùng thực tế, missingness, cluster hoặc các ràng buộc khác. Khi triển khai, nên dùng power calculation/simulation phù hợp test statistic và design.

Với **MDE = +0,5 pp** thay vì +1 pp, giữ các giả định, cỡ mẫu gần đúng tăng **bốn lần**, khoảng **66.200 user mỗi nhánh**. Vì thế thử nghiệm 20.000 mỗi nhánh có thể quan sát một hiệu lớn rõ ràng nhưng chưa được thiết kế để có 80% power phát hiện hiệu chỉ +0,5 pp.

**MDE không phải mức lợi ích tối thiểu chấp nhận kinh doanh.** Ví dụ nhóm có thể đánh giá +0,5 pp đã đáng triển khai (minimum worthwhile effect) nhưng chỉ đủ khả năng thiết kế phát hiện +1 pp với power định trước.

### 13.2. Guardrail cũng cần bài toán độ nhạy

Một guardrail có baseline **0,4%** và mức tăng tối đa **+0,2 pp** có thể cần nhiều user hơn primary để **bác bỏ nguy cơ tổn hại** ở mức bất định mong muốn.

Không thể nói “thử nghiệm đã đủ power cho primary, vậy chắc chắn đủ cho mọi guardrail”. Nên tính **power hoặc khả năng loại trừ ngưỡng hại** riêng cho guardrails quan trọng, hoặc định nghĩa kết hợp giám sát vận hành/rollout theo cấp.

### 13.3. Số dòng không thay số đơn vị độc lập

Nếu 20.000 user tạo 300.000 click, không dùng 300.000 làm n khi primary được định nghĩa theo user. Nếu treatment được phân ở cấp 100 chi nhánh, n độc lập hiệu quả có thể bị chi phối bởi số cụm và tương quan trong chi nhánh. Cỡ mẫu phải tính theo **randomization/analysis unit**, không theo kích thước bảng log.

## 14. Đăng ký trước kế hoạch kiểm định và nhiều so sánh

Một kế hoạch trước thử nghiệm cần có:

1. Primary metric duy nhất hoặc tập co-primary có quy tắc rõ.
2. Hypothesis, hướng của hiệu ứng, ngưỡng kinh doanh và mức ý nghĩa.
3. Guardrail metrics, hướng xấu, ngưỡng hại, tiêu chuẩn thống kê và quy trình stop.
4. Secondary metrics được phân loại **confirmatory** hay **exploratory**.
5. Quy tắc subgroup, interaction, xử lý outlier, missingness và thay đổi assignment.
6. Analysis horizon, ngày chốt, kế hoạch trung gian nếu có, cách xử lý số liệu đến muộn.
7. Phương pháp CI/p-value và multiple-comparison correction.
8. Kiểm tra tracking, sample ratio mismatch và điều kiện data quality để được phân tích.

### 14.1. Multiple testing không chỉ liên quan secondary

Nếu nhóm chạy:

- 1 primary test;
- 8 secondary tests;
- 5 guardrails;
- 10 phân khúc;
- 12 lần mở dashboard trước khi hết kỳ;

mà sau đó chọn bất cứ dấu p<0,05 nào để kết luận, mức false-positive tổng không còn được kiểm soát như một phép thử đơn giản.

Có thể sử dụng **hierarchical/gatekeeping**, alpha allocation, Holm hoặc các thủ tục kiểm soát FWER/FDR tùy mục tiêu. Nhưng phải nêu cụ thể **gia đình giả thuyết nào**, cách điều chỉnh và power, không dùng một quy tắc mơ hồ “đã xử lý multiplicity” cho mọi output.

Guardrail với tiêu chí **non-inferiority** có hướng giả thuyết và error rate riêng; không tự gộp guardrail vào quy trình “tìm p<0,05 cho lợi ích”.

### 14.2. Chặn metric switching sau khi xem kết quả

Một hành vi không hợp lệ:

> “Primary không thắng, nhưng secondary tăng mạnh, ta đổi secondary thành primary của lần chạy vừa rồi.”

Hướng phù hợp:

> “Primary không đạt tiêu chí; secondary tạo giả thuyết có giá trị. Nếu muốn xác nhận secondary, thiết kế thử nghiệm tiếp theo với metric và power được chốt trước.”

Được phép thay đổi quyết định kinh doanh khi thông tin mới xuất hiện, nhưng **không được gọi một giả thuyết hậu nghiệm là confirmatory như thể đã đăng ký ban đầu**.


## 15. Kiểm tra chất lượng thử nghiệm trước khi diễn giải metric

Một metric contract tốt vẫn có thể tạo kết luận sai nếu **assignment, nguồn event hoặc xử lý thiếu dữ liệu** bị lỗi.

### 15.1. Sample Ratio Mismatch (SRM)

**SRM** là dấu hiệu số đơn vị xuất hiện ở A/B lệch khỏi tỷ lệ phân bổ dự kiến nhiều hơn mức ngẫu nhiên hợp lý dưới một kiểm tra phù hợp. Nếu dự kiến 50:50, không được tự điều chỉnh số đếm nhánh cho cân rồi tiếp tục phân tích.

Ví dụ QA **độc lập** với bộ số liệu phần 7: có 20.000 user được ghi nhận, nhưng **10.800 thuộc A và 9.200 thuộc B**. Số kỳ vọng là 10.000 mỗi nhánh. Thống kê goodness-of-fit:

\[
\chi^2
=\frac{(10.800-10.000)^2}{10.000}
+\frac{(9.200-10.000)^2}{10.000}
=\boxed{128}.
\]

Giá trị này rất lớn so với chi-square 1 bậc tự do, cần điều tra bucketing, ID, eligibility hoặc tracking. **SRM là cảnh báo, chưa xác định nguyên nhân cụ thể.**

Cần kiểm tra: user có được gán ổn định trên nhiều thiết bị không, nhóm có bị lọc sau exposure không, một nhánh có mất event assignment hoặc outcome nhiều hơn không, đã loại test/bot nhất quán chưa, và cohort có cùng khoảng thời gian không?

### 15.2. A/A test và rollout giới hạn

**A/A test** là phân bổ hai nhánh nhưng giao trải nghiệm giống nhau, để kiểm tra bucketing, tracking, phát hiện SRM và tính chất của phương pháp suy luận. A/A không có kết quả khác biệt **không chứng minh** pipeline hoàn toàn đúng; đó là một lớp kiểm tra.

**Canary rollout** hoặc triển khai từng giai đoạn giúp theo dõi các rủi ro vận hành. Nếu có lỗi thanh toán/crash nghiêm trọng, cần xử lý theo chính sách an toàn ngay, không chờ primary “đủ N”.

### 15.3. Danh mục QA tối thiểu

| Kiểm tra | Nội dung |
| --- | --- |
| **Assignment** | Một user_id, một nhánh; seed/config ổn định |
| **Eligibility** | Điều kiện đủ tư cách xác định trước treatment |
| **SRM** | Số người A/B so với tỷ lệ dự kiến |
| **Exposure** | Có lỗi phân phát feature flag khác nhánh? |
| **Outcome** | Dùng nguồn request canonical, không phụ thuộc click client |
| **Missingness** | Đếm thiếu outcome theo nhánh, thiết bị, ngày |
| **Maturity** | Đã đủ cửa sổ 7 ngày + độ trễ nguồn |
| **Deduplication** | Không nhân người/request khi JOIN bảng log |
| **Guardrail coverage** | Ticket/crash được ghi giống nhau ở A/B? |
| **Data lineage** | Snapshot, timezone, metric version và đối soát |
| **Interference** | Một user hoặc hộ gia đình có ảnh hưởng tới người khác? |

Không xem khoảng tin cậy hẹp là bằng chứng tracking hoặc randomization đúng. Nếu lỗi QA nghiêm trọng chưa giải quyết, trạng thái scorecard nên là **INCONCLUSIVE** thay vì “A thắng/B thắng”.

## 16. Fixed horizon, peeking và giám sát an toàn

Trong một thiết kế **fixed-horizon**, nhà phân tích chốt trước số user hoặc thời gian chạy, độ trưởng thành và thời điểm tính primary. Nếu mở dashboard nhiều lần rồi dừng ngay lúc p-value của primary xuống dưới 0,05, mức false-positive của **toàn quy trình ra quyết định** có thể vượt 5%.

Phân biệt ba mục đích:

1. **QA liên tục:** Theo dõi lỗi assignment, SRM, dữ liệu thiếu và pipeline.
2. **Guardrail safety monitoring:** Có thể cảnh báo, tạm dừng hoặc rollback kịp thời theo kế hoạch an toàn, kể cả trước khi primary có đủ power.
3. **Confirmatory primary testing:** Dùng phân tích ở fixed horizon, hoặc thủ tục sequential/group-sequential đã đăng ký trước như alpha-spending/confidence sequences thích hợp.

Không tự coi khoảng Wald hai phía 95% tính lại mỗi giờ là **always-valid confidence interval**.

### 16.1. Dừng sớm vì an toàn khác dừng vì kết quả tốt

- Nếu một lỗi ảnh hưởng người dùng thực đã được xác minh, ưu tiên **điều tra hoặc rollback** theo quy trình; không ép “thu thêm mẫu tới khi guardrail pass”.
- Nếu thấy primary đẹp sau hai ngày nhưng KPI cần **bảy ngày**, không xem dữ liệu chưa trưởng thành là kết quả cuối.
- Nếu dừng sớm vì guardrail, kết quả thường chịu tác động của **quy tắc dừng và độ dài quan sát**; không diễn giải suy luận fixed-horizon như thể không có việc dừng.

Việc giám sát an toàn và kiểm định primary có thể cùng tồn tại, nhưng cần định nghĩa rõ **ngưỡng, người chịu trách nhiệm và cách điều chỉnh thống kê** trong kế hoạch.

## 17. Quy tắc quyết định khi các metric xung đột

Có thể định nghĩa decision tree trước khi mở kết quả:

~~~text
Kiểm tra randomization/QA/độ trưởng thành
              |
              v
          QA đạt?
         /      \
       Không      Có
        |         |
     Chưa kết luận v
              Primary đạt lợi ích
              được đăng ký?
             /          \
           Không         Có
            |            |
       Không rollout      v
                      Guardrails
                    đủ bằng chứng
                    không hại quá mức?
                    /             \
                  Không            Có
                   |                |
                Hold/điều tra       v
                           Xem secondary,
                           chi phí và khả năng
                           rollout có kiểm soát
~~~

| Trạng thái | Primary | Guardrail | Hành động |
| --- | --- | --- | --- |
| **A** | Đạt mức lợi ích | Đạt ràng buộc | Cân nhắc triển khai với theo dõi rủi ro |
| **B** | Đạt mức lợi ích | Chưa loại trừ hại quá ngưỡng | **Hold**, điều tra, không tự gọi “win” |
| **C** | Không đạt | Đạt | Chưa đủ lợi ích chính; secondary không thay thế |
| **D** | Đạt | Sự cố/hại rõ ràng | Theo quy trình dừng an toàn |
| **E** | Bất kỳ | Bất kỳ, dữ liệu lỗi | Chưa có kết luận đáng tin |
| **F** | Có ý nghĩa thống kê nhưng hiệu rất nhỏ | Đạt | Đánh giá giá trị kinh tế trước rollout |

### 17.1. Scorecard tích hợp của ví dụ giả định

| Metric | A | B | B−A | Đánh giá |
| --- | ---: | ---: | --- | --- |
| **Primary: user có request** | 12,00% | 13,30% | **+1,30 pp**, CI khoảng [+0,649; +1,951] pp | Đạt lợi ích +0,5 pp theo mô hình minh họa |
| **Secondary: user xem chi tiết** | 40,00% | 45,00% | +5,00 pp | Dữ liệu giải thích, không thay primary |
| **Secondary: requests/user** | 0,25 | 0,28 | +0,03 request/user | Chưa đủ dữ liệu phân phối để tính CI |
| **Guardrail: user có ticket** | 0,40% | 0,55% | **+0,15 pp**, CI khoảng [+0,015; +0,285] pp | **Chưa chứng minh an toàn** với ngưỡng +0,2 pp |

**Kết luận tình huống này: trạng thái B — Hold/điều tra guardrail**, không phê duyệt rollout toàn bộ chỉ nhờ primary. Secondary phù hợp giả thuyết người dùng tìm hiểu và tạo yêu cầu nhiều hơn, nhưng không triệt tiêu nguy cơ từ ticket.

### 17.2. Secondary xấu có thể quan trọng dù không là guardrail

Giả sử một secondary chưa chốt là “tỷ lệ nhà cung cấp phản hồi trong 24 giờ” giảm mạnh. Không được bỏ qua chỉ vì nó không mang nhãn guardrail. Nhóm cần xem mức quan trọng, liệu metric ấy đã đủ điều kiện đo và có nên bổ sung vào quy tắc an toàn/thiết kế thử nghiệm tiếp theo hay không. **Khả năng phát hiện tác hại mới** cũng là mục tiêu của phân tích thử nghiệm.


## 18. Lỗi thường gặp khi đặt mục tiêu metric

| Ngộ nhận | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| “Chọn primary tăng nhiều nhất sau thử nghiệm.” | Chọn theo kết quả làm lệch kiểm định xác nhận | Chốt primary trước |
| “Secondary có p nhỏ nghĩa là B thắng.” | Mục tiêu phụ khác mục tiêu chính; nhiều kiểm định | Gắn confirmatory/exploratory và multiplicity |
| “Guardrail p>0,05 nghĩa là an toàn.” | Không bác bỏ hại=0 không chứng minh hại dưới ngưỡng | Dùng harm margin, upper bound và monitoring |
| “Ticket +0,15 pp nhỏ hơn +0,2 pp, cứ rollout.” | Khoảng CI còn chứa mức hại vượt ngưỡng | So cận trên với giới hạn đã chọn |
| “CTR tăng chắc tăng giá trị.” | Click có thể tăng do người dùng khó tìm thông tin | Primary đo giá trị thật |
| “Tỷ lệ xác nhận/request tăng tức user conversion tăng.” | Khác mẫu số và estimand | Tách contract theo user và request |
| “Randomized rồi khỏi QA.” | Assignment/tracking/missing có thể sai theo nhánh | SRM, A/A, đối soát nguồn |
| “Một triệu event là một triệu user độc lập.” | User có thể có nhiều event | Phương sai theo randomization unit/cụm |
| “Không thấy crash trong 200 user chứng minh không có hại.” | Rare event cần exposure và giám sát phù hợp | Quy trình bảo vệ vận hành |
| “MDE là minimum worthwhile effect.” | MDE phục vụ power, ngưỡng kinh doanh phục vụ quyết định | Nêu cả hai |
| “Cứ chạy tới khi CI đẹp.” | Dừng phụ thuộc dữ liệu có thể làm sai inference | Kế hoạch fixed/sequential |
| “User chưa đủ 7 ngày mà không request = thất bại.” | Outcome chưa trưởng thành | Chốt cohort/horizon |
| “p95 latency là trung bình Bernoulli.” | Phân vị không phải tỷ lệ 0/1 | Quantile inference phù hợp |
| “Một metric tăng có thể bù mọi metric giảm.” | Một số guardrail là ràng buộc không đánh đổi | Quy tắc an toàn rõ ràng |
| “Một subgroup p<0,05 đủ chứng minh heterogeneity.” | Cần interaction và multiplicity | Phân biệt khám phá/xác nhận |

Nên phân biệt **lỗi thiết kế metric**, **lỗi pipeline** và **lỗi suy luận thống kê**. Một thử nghiệm có thể gặp đồng thời cả ba, nên không có một công thức CI nào sửa được toàn bộ lỗi nguồn.

## 19. Python tự chứa: tính primary, guardrail và điều kiện quyết định

Mã sau dùng Python standard library, không cần dữ liệu ngoài. Nó kiểm tra **phép tính số học** trên dữ liệu giả định, không xác minh tracking, độc lập, randomization hay điều kiện ngừng sớm.

~~~python
from math import sqrt
from statistics import NormalDist


def binary_rate_difference(
    success_A: int,
    n_A: int,
    success_B: int,
    n_B: int,
    z: float = 1.96,
) -> dict:
    """Wald CI minh họa cho hiệu B-A của hai tỷ lệ user độc lập."""
    if (
        type(success_A) is not int
        or type(success_B) is not int
        or type(n_A) is not int
        or type(n_B) is not int
        or min(n_A, n_B) <= 0
        or not 0 <= success_A <= n_A
        or not 0 <= success_B <= n_B
    ):
        raise ValueError("Invalid counts")

    p_A = success_A / n_A
    p_B = success_B / n_B
    diff = p_B - p_A
    se = sqrt(
        p_A * (1 - p_A) / n_A
        + p_B * (1 - p_B) / n_B
    )
    return {
        "p_A": p_A,
        "p_B": p_B,
        "diff": diff,
        "se": se,
        "lo": diff - z * se,
        "hi": diff + z * se,
    }


n_A = n_B = 20_000
primary = binary_rate_difference(2400, n_A, 2660, n_B)
ticket = binary_rate_difference(80, n_A, 110, n_B)

minimum_worthwhile_primary = 0.005  # +0,5 pp
maximum_acceptable_ticket_harm = 0.002  # +0,2 pp

primary_pass = primary["lo"] > minimum_worthwhile_primary
ticket_pass = ticket["hi"] < maximum_acceptable_ticket_harm

secondary_detail_A = 8000 / n_A
secondary_detail_B = 9000 / n_B
secondary_requests_A = 5000 / n_A
secondary_requests_B = 5600 / n_B

print("Primary:", primary)
print("Ticket guardrail:", ticket)
print("Detail-view user rates:", secondary_detail_A,
      secondary_detail_B)
print("Requests/user:", secondary_requests_A,
      secondary_requests_B)
print("Primary pass:", primary_pass)
print("Guardrail pass:", ticket_pass)

assert abs(primary["diff"] - 0.013) < 1e-12
assert 0.0064 < primary["lo"] < 0.0066
assert 0.0194 < primary["hi"] < 0.0197
assert abs(ticket["diff"] - 0.0015) < 1e-12
assert 0.0001 < ticket["lo"] < 0.0003
assert 0.0027 < ticket["hi"] < 0.0029
assert primary_pass is True
assert ticket_pass is False

# Xấp xỉ n/arm: baseline 12%, MDE +1 pp, alpha .05, power 80%.
z_alpha = NormalDist().inv_cdf(0.975)
z_power = NormalDist().inv_cdf(0.80)
baseline = 0.12
mde = 0.01
approx_n_per_arm = (
    2 * (z_alpha + z_power) ** 2
    * baseline * (1 - baseline) / mde ** 2
)
print("Approximate n per arm:", round(approx_n_per_arm))

# Không dùng lệnh logic này để rollout thật.
pass_scorecard_metrics = primary_pass and ticket_pass
assert pass_scorecard_metrics is False
~~~

**Ý nghĩa:** Primary +1,3 pp và đạt ngưỡng lợi ích theo CI minh họa; ticket +0,15 pp nhưng upper bound khoảng +0,285 pp, **chưa đáp ứng ngưỡng +0,2 pp**. Secondary detail-view rate 40% vs 45%, requests/user 0,25 vs 0,28 là số mô tả. Kết quả **không PASS scorecard**, không có lệnh triển khai sản phẩm nào được thực thi.

### 19.1. Giới hạn của mã

- **Wald CI** có thể có độ bao phủ kém với tỷ lệ cực hiếm/nhóm nhỏ; chọn phương pháp khác khi cần.
- Nếu có nhiều user chung household/chi nhánh hoặc treatment theo cụm, công thức SE user độc lập có thể sai.
- Tổng 5.000/5.600 request không chứa phương sai **số request mỗi user**, nên chưa thể tính CI chính xác cho secondary count.
- Một bảng đếm được cung cấp **không kiểm tra** assignment, đủ horizon, missing outcome, bot, duplicate hoặc SRM.
- Ngưỡng +0,2 pp chỉ là giả định giáo dục, **không phải tiêu chuẩn an toàn áp dụng cho mọi sản phẩm**.

Việc đưa ra quyết định thật cần quy tắc đã phê duyệt, đánh giá rủi ro, dữ liệu đối soát và quyền triển khai tương ứng.


## 20. R tự chứa: cùng một scorecard primary và guardrail

Trong R, có thể tính hiệu hai tỷ lệ và CI minh họa bằng **base R** mà không cần package ngoài. Dữ liệu giữ nguyên như ví dụ phần 7 và 19, bao gồm mỗi user chỉ một outcome primary/guardrail nhị phân.

~~~r
difference_ci <- function(success_A, n_A, success_B, n_B,
                          z = 1.96) {
  if (
    any(!is.finite(c(success_A, n_A, success_B, n_B, z))) ||
    n_A <= 0 || n_B <= 0 ||
    success_A < 0 || success_A > n_A ||
    success_B < 0 || success_B > n_B
  ) {
    stop("Invalid group counts")
  }

  p_A <- success_A / n_A
  p_B <- success_B / n_B
  delta <- p_B - p_A
  se <- sqrt(
    p_A * (1 - p_A) / n_A +
    p_B * (1 - p_B) / n_B
  )

  c(
    rate_A = p_A,
    rate_B = p_B,
    delta = delta,
    se = se,
    ci_lower = delta - z * se,
    ci_upper = delta + z * se
  )
}

n_A <- 20000L
n_B <- 20000L

primary <- difference_ci(2400L, n_A, 2660L, n_B)
ticket <- difference_ci(80L, n_A, 110L, n_B)

min_worthwhile_effect <- 0.005  # +0,5pp
max_ticket_harm <- 0.002       # +0,2pp

primary_pass <- (
  unname(primary["ci_lower"]) > min_worthwhile_effect
)
ticket_pass <- (
  unname(ticket["ci_upper"]) < max_ticket_harm
)

detail_rate <- c(
  A = 8000 / n_A,
  B = 9000 / n_B
)
requests_per_user <- c(
  A = 5000 / n_A,
  B = 5600 / n_B
)

print(primary)
print(ticket)
print(detail_rate)
print(requests_per_user)
print(c(
  primary_pass = primary_pass,
  ticket_guardrail_pass = ticket_pass
))

stopifnot(
  abs(unname(primary["delta"]) - 0.013) < 1e-12,
  abs(unname(ticket["delta"]) - 0.0015) < 1e-12,
  unname(primary["ci_lower"]) > 0.0064,
  unname(primary["ci_lower"]) < 0.0066,
  unname(ticket["ci_upper"]) > 0.0027,
  unname(ticket["ci_upper"]) < 0.0029,
  isTRUE(primary_pass),
  identical(ticket_pass, FALSE)
)

# Cỡ mẫu gần đúng nếu alpha 5%, power 80%, baseline 12%.
z_alpha <- qnorm(0.975)
z_power <- qnorm(0.80)
baseline <- 0.12
mde <- 0.01

approx_n_per_arm <- (
  2 * (z_alpha + z_power)^2
  * baseline * (1 - baseline) / mde^2
)
cat("Approximate n/arm:", round(approx_n_per_arm), "\n")
~~~

**Lưu ý về so sánh Python/R:** Hai ví dụ thực hiện cùng **xấp xỉ Wald cho hiệu hai tỷ lệ Bernoulli độc lập**, không tự động áp dụng điều chỉnh continuity, phương sai theo cụm hoặc multiple testing. Nếu so với `prop.test()` trong R, kết quả p-value/CI có thể khác vì **phương pháp mặc định khác**; cần mô tả phương pháp nào được dùng trong báo cáo.

### 20.1. R trên dữ liệu user-level thực

Nếu có bảng một dòng mỗi user với các cột giả định `user_id`, `arm`, `converted_7d`, `ticket_7d`:

1. Đối soát assignment và tính duy nhất user_id.
2. Xác nhận mỗi user đã đủ cửa sổ và outcome 0/1 có nguồn tin cậy.
3. Tính n/success theo arm; không tính n từ số event được JOIN.
4. So B−A; dùng phương pháp CI theo **đúng thiết kế**.
5. Đối với metric có nhiều event/user, lấy lại user khi bootstrap hoặc dùng mô hình/variance phù hợp.

Mã minh họa trên nhận **bốn số đếm đã được đối soát**; nó không thay bước xây dữ liệu ở grain user. Trong thực tế phải ghi phiên bản nguồn, as-of, chính sách loại test/bot, phiên bản định nghĩa metric và log kiểm tra SRM.

## 21. Bài tập: chọn primary, secondary, guardrail và diễn giải rủi ro

*Bộ số bài tập sau là tình huống giả định **riêng**, không cộng dồn với ví dụ 20.000 user mỗi nhánh ở các phần trên. Mọi user giả định được randomize đúng 1:1 và có đủ 7 ngày quan sát.*

Nhóm đang thử **giao diện danh sách tài sản** mới. Giả thuyết: bố cục mới giúp thêm người dùng tạo ít nhất một yêu cầu thuê hợp lệ. Nhóm thống nhất trước khi chạy:

- **Primary:** tỷ lệ user có ≥1 request trong 7 ngày, theo ITT.
- **Secondary 1:** tỷ lệ user có ≥1 lượt xem chi tiết.
- **Secondary 2:** số request hợp lệ bình quân trên mỗi user được phân bổ.
- **Guardrail:** tỷ lệ user tạo ≥1 ticket hỗ trợ trong 7 ngày.
- **Minimum worthwhile primary benefit:** +0,8 điểm phần trăm.
- **Maximum acceptable ticket deterioration:** +0,15 điểm phần trăm.
- **Quy tắc minh họa:** primary phải có **cận dưới CI hai phía 95% cao hơn +0,8 pp**, còn ticket guardrail phải có **cận trên CI hai phía 95% thấp hơn +0,15 pp**. Cùng xem các cảnh báo an toàn và chất lượng dữ liệu.

Dữ liệu giả định đã tổng hợp:

| Chỉ số | A | B |
| --- | ---: | ---: |
| User đủ điều kiện, đã được phân bổ và trưởng thành | **12.000** | **12.000** |
| User có ≥1 request hợp lệ | **1.440** | **1.560** |
| User có ≥1 detail view | **4.800** | **5.280** |
| Tổng request hợp lệ | **3.000** | **3.240** |
| User có ≥1 ticket hỗ trợ | **60** | **84** |

### Phần A — Chọn vai trò và định nghĩa

1. Giải thích vì sao **user có ≥1 request** phù hợp làm primary hơn số click nếu mục tiêu là **mở rộng số người tạo nhu cầu thuê**.
2. Viết tử số/mẫu số và đơn vị ngẫu nhiên hóa cho primary, secondary 1 và ticket guardrail.
3. Nếu muốn tính **confirmed requests rate** thì mẫu số nên là gì? Vì sao không dùng tỷ lệ này thay thế primary?
4. Tại sao chỉ phân tích “người đã xem chi tiết” theo B/A không giữ nguyên estimand ITT?
5. Nếu một số user ở B chưa đủ 7 ngày, cần làm gì trước khi tính metric?

### Phần B — Tính hiệu và bất định

6. Tính tỷ lệ primary ở A, B; chênh **điểm phần trăm** và lift tương đối.
7. Tính sai số chuẩn và khoảng Wald hai phía 95% cho hiệu B−A của primary, dưới giả định user độc lập.
8. Primary có khác 0 theo CI? Có **đủ bằng chứng vượt +0,8 pp** theo tiêu chí đã chốt không? Vì sao hai kết luận có thể khác?
9. Tính tỷ lệ ticket A/B, hiệu ticket B−A và CI Wald tương ứng.
10. Guardrail có đủ bằng chứng mức tăng ticket nằm dưới +0,15 pp không?
11. Tính hai secondary dạng tỷ lệ xem chi tiết và trung bình số request/user. Có thể tính SE của **requests/user** chính xác chỉ bằng tổng request và N không?
12. Viết một câu kết luận quyết định **không lẫn ý nghĩa thống kê và mức lợi ích kinh doanh**.

### Phần C — Chẩn đoán thiết kế

13. Nếu dashboard báo assignment **6.400 user ở A và 5.600 ở B** trong một dữ liệu khác dự kiến 50:50, nên kiểm tra điều gì trước khi xem conversion?
14. Nếu primary tăng nhưng ticket phát sinh do một nhóm user mới có thiết bị cũ, cần điều tra gì trước khi triển khai?
15. Trong một thử nghiệm randomize ở cấp **chi nhánh**, vì sao 100.000 request từ 8 chi nhánh không cho phép mặc nhiên coi N=100.000 độc lập?
16. Tại sao việc liên tục mở dashboard và dừng khi primary p<0,05 là khác với kế hoạch fixed-horizon?
17. Nếu sau khi primary không đạt, nhóm muốn tuyên bố “B thắng do secondary detail view”, cần báo phát hiện ấy như thế nào và làm gì tiếp?

**Tự làm trước khi xem phần lời giải.** Nếu không chắc một phép so sánh trả lời được câu hỏi nhân quả nào, viết lại estimand và xác định đơn vị randomization trước.


## 22. Lời giải bài tập và giới hạn kết luận

### Đáp án phần A — Định nghĩa và estimand

**1.** Mục tiêu là tăng **số người** tạo nhu cầu thuê, vì vậy outcome có ≥1 request hợp lệ trong 7 ngày và mẫu số là **mọi user đủ điều kiện được phân bổ** gắn trực tiếp với quyết định. Click có thể tăng vì giao diện khó hiểu, không nhất thiết tăng số người tạo request.

**2.** Đơn vị randomization là **user_id**:

| Metric | Tử số | Mẫu số |
| --- | --- | --- |
| Primary | User có ≥1 request hợp lệ trong 7 ngày | 12.000 user được phân bổ đủ điều kiện, trưởng thành của mỗi nhánh |
| Secondary detail view | User có ≥1 view chi tiết theo quy tắc hợp lệ | Cùng mẫu số user được phân bổ |
| Guardrail ticket | User có ≥1 ticket hỗ trợ trong 7 ngày | Cùng mẫu số user được phân bổ |

**3.** Confirmed requests rate có tử số là **request được xác nhận đúng hạn** và mẫu số là **request hợp lệ đủ cửa sổ đo**. Nó có estimand và mẫu số **theo request**, không phải người được randomize. Treatment có thể đổi **số lượng và chất lượng request**; so tỷ lệ này không tự trả lời có thêm bao nhiêu người chuyển đổi.

**4.** Người đã xem chi tiết là nhóm được xác định bằng hành vi **sau treatment**, mà B có thể làm thay đổi. Lọc subset này có thể phá tính so sánh do randomization. Có thể mô tả funnel, nhưng không tự coi đó là ITT.

**5.** Chốt cohort chỉ gồm những user đã đủ **7 ngày và ingestion grace** theo quy định trước, hoặc thiết kế phương pháp phù hợp với censoring nếu đó là bài toán được chọn. Không tự coi một outcome **chưa trưởng thành** là không chuyển đổi.

### Đáp án phần B — Primary và guardrail

**6. Tỷ lệ primary.**

\[
\hat p_A=\frac{1.440}{12.000}
=\boxed{12{,}0\%},
\quad
\hat p_B=\frac{1.560}{12.000}
=\boxed{13{,}0\%}.
\]

Hiệu tuyệt đối:

\[
\widehat\Delta_Y
=13{,}0\%-12{,}0\%
=\boxed{+1{,}0\text{ pp}}.
\]

Lift tương đối:

\[
\frac{13{,}0\%-12{,}0\%}{12{,}0\%}
=\boxed{+8{,}33\%}.
\]

**7. Khoảng tin cậy primary.**

\[
SE_Y
=\sqrt{
\frac{0{,}12(0{,}88)}{12.000}
+
\frac{0{,}13(0{,}87)}{12.000}
}
\]

\[
=\sqrt{\frac{0{,}2187}{12.000}}
\approx\boxed{0{,}0042696=0{,}42696\text{ pp}}.
\]

Biên 95% xấp xỉ \(1{,}96\times0{,}0042696=0{,}008369\). Vậy:

\[
CI_{Y,95\%}
\approx[0{,}010-0{,}008369;\ 0{,}010+0{,}008369]
\]

\[
\boxed{CI_Y\approx[+0{,}163;\ +1{,}837]\text{ pp}}.
\]

**8. So ngưỡng.** CI theo xấp xỉ **nằm trên 0**, gợi ý hiệu ứng B−A khác 0 dưới điều kiện mô hình. Nhưng cận dưới **+0,163 pp** không vượt ngưỡng lợi ích **+0,8 pp**. Vì quy tắc đã chốt đòi cận dưới >+0,8 pp, **primary chưa đạt tiêu chí lợi ích có bằng chứng đủ mạnh**, dù ước lượng điểm +1 pp đã vượt ngưỡng. **Khác 0 về thống kê** không đồng nghĩa đã **chứng minh vượt mức hiệu quả kinh doanh tối thiểu**.

**9. Tỷ lệ ticket và khoảng tin cậy.**

\[
\hat g_A=\frac{60}{12.000}=\boxed{0{,}50\%},
\quad
\hat g_B=\frac{84}{12.000}=\boxed{0{,}70\%}.
\]

\[
\widehat\Delta_G
=0{,}007-0{,}005
=\boxed{+0{,}20\text{ pp}}.
\]

\[
SE_G=
\sqrt{
\frac{0{,}005(0{,}995)}{12.000}
+
\frac{0{,}007(0{,}993)}{12.000}
}
\approx\boxed{0{,}0009969=0{,}09969\text{ pp}}.
\]

\[
CI_{G,95\%}\approx
0{,}002\pm1{,}96(0{,}0009969)
\]

\[
\boxed{CI_G\approx[+0{,}0046;\ +0{,}3954]\text{ pp}}.
\]

**10. Tiêu chí guardrail.** Ngưỡng hại +0,15 pp, còn cận trên CI **+0,3954 pp**, nên **không đáp ứng tiêu chí an toàn**. Ước lượng điểm +0,2 pp đã lớn hơn ngưỡng, nhưng từ khoảng này **chưa chứng minh chắc chắn hại thực vượt +0,15 pp**, vì cận dưới dưới ngưỡng đó. Cần điều tra theo mức độ nghiêm trọng và chính sách an toàn.

**11. Secondary.**

Tỷ lệ user xem chi tiết:

\[
\hat v_A=4.800/12.000=\boxed{40\%},
\quad
\hat v_B=5.280/12.000=\boxed{44\%}.
\]

Chênh mô tả: **+4 pp**.

Requests per assigned user:

\[
r_A=3.000/12.000=\boxed{0{,}25},
\quad
r_B=3.240/12.000=\boxed{0{,}27}.
\]

Chênh mô tả: **+0,02 request/user**. Không thể tính SE đáng tin của mean count chỉ từ hai tổng số đếm nếu **không biết phân phối và phương sai count theo user**, hoặc không đưa vào mô hình phù hợp với cấu trúc nguồn.

**12. Kết luận gợi ý.** “B có user request conversion cao hơn A 1,0 pp; khoảng 95% minh họa cho hiệu B−A nằm trên 0 nhưng cận dưới chưa vượt mức lợi ích tối thiểu +0,8 pp. Guardrail ticket quan sát tăng +0,2 pp và chưa chứng minh được mức tăng nằm dưới ngưỡng +0,15 pp, vì vậy **không phê duyệt rollout toàn bộ** theo scorecard đã định; cần đối soát dữ liệu và điều tra rủi ro trước.”

### Đáp án phần C — Vận hành thử nghiệm

**13.** Dữ liệu QA khác có A=6.400, B=5.600 trên tổng 12.000, dự kiến mỗi nhánh 6.000. Thống kê lệch 50:50:

\[
\chi^2=
\frac{(6.400-6.000)^2}{6.000}
+\frac{(5.600-6.000)^2}{6.000}
=\boxed{53{,}33}.
\]

Đây là dấu hiệu SRM cần điều tra bucketing, tracking, ID và eligibility trước khi diễn giải conversion. Không giải quyết bằng cách xóa bớt user ở nhánh lớn.

**14.** Kiểm tra tỷ lệ ticket theo thiết bị/phiên bản, lỗi giao diện B, mức độ nghiêm trọng, phân phối user mới/cũ, exposure, latency và khả năng **logging khác nhánh**. Các phân khúc dùng để đánh giá nhân quả nên dựa trên biến được biết **trước treatment**; nếu một nhóm người đã có ticket mới được chọn thì cần tránh selection. Các cảnh báo an toàn cấp hệ thống vẫn cần xử lý khẩn cấp khi phù hợp.

**15.** Cấp randomization là **8 chi nhánh**, không phải 100.000 request. Các request trong một chi nhánh có thể tương quan và chia sẻ điều kiện vận hành. Inference theo từng event độc lập có thể phóng đại độ chính xác; với **rất ít cụm**, cần đặc biệt thận trọng và có thể phải thiết kế thêm chi nhánh.

**16.** Fixed horizon quy định khi nào tính kiểm định xác nhận chính. Dừng nhiều lần theo một p-value tính lại sau mỗi lần xem có thể tăng false-positive; nếu muốn giám sát tuần tự để kết luận, cần phương pháp và quy tắc dừng được hiệu chỉnh từ đầu.

**17.** Báo detail-view tăng như **phát hiện secondary** theo kế hoạch (hoặc exploratory nếu được chọn sau), không thay giả thuyết primary đang không đạt. Có thể kiểm tra nó có đi cùng request chất lượng và guardrail không, rồi tổ chức một thử nghiệm khác có mục tiêu/primary/MDE phù hợp nếu muốn xác nhận.

### Vì sao một câu trả lời đúng phép toán vẫn có thể sai về suy luận?

Trong tình huống thực, tất cả các bước trên còn phụ thuộc vào:

- Dữ liệu thật có đúng 12.000 user mỗi nhánh sau eligibility/độ trưởng thành?
- Có mất request ở một nhánh mà không mất ở nhánh kia?
- Ticket được ghi giống nhau trên web/iOS/Android?
- Các user có thật sự độc lập và assignment đúng user-level?
- Có đo lặp và dừng sớm khác kế hoạch không?

**Không có tập con số tổng hợp nào tự chứng minh các điều kiện đó.** Phần lời giải tính đúng theo giả định bài tập, không thay thế kiểm toán nguồn cho quyết định thật.

## 23. Checklist thiết kế primary, secondary và guardrail trước khi mở A/B

- [ ] Câu hỏi kinh doanh và hành động dự kiến nếu thử nghiệm thắng được nêu rõ.
- [ ] Có một **primary metric** xác nhận mục tiêu chính, hoặc quy tắc co-primary được định nghĩa đầy đủ.
- [ ] Primary gắn với giá trị thực, không chỉ click/view dễ tăng.
- [ ] Viết estimand, quần thể, đơn vị, horizon và hướng hiệu ứng.
- [ ] Đã xác định randomization unit và analysis unit.
- [ ] Có một dòng kết quả primary trên mỗi user được phân bổ nếu randomize theo user.
- [ ] Không nhầm user conversion, requests/user và confirmed requests rate.
- [ ] Có metric contract cho primary, secondary quan trọng và mọi guardrail.
- [ ] Tử số, mẫu số, eligibility, source-of-truth và cách dedup được ghi đầy đủ.
- [ ] Event time, timezone, cửa sổ nửa mở, as-of và ingestion grace được chốt.
- [ ] Chỉ tính cohort trưởng thành hoặc có phương pháp xử lý censoring được chỉ rõ.
- [ ] Không coi missing tracking là không chuyển đổi đã xác minh.
- [ ] Secondary metrics gắn giả thuyết cơ chế hoặc tác động phụ cụ thể.
- [ ] Secondary được phân loại **confirmatory** hay **exploratory**, không tự thay primary.
- [ ] Có guardrails cho trải nghiệm, ổn định, giao dịch, hỗ trợ và rủi ro liên quan.
- [ ] Mỗi guardrail có **hướng bất lợi** và ngưỡng hại tối đa chấp nhận.
- [ ] Quy tắc guardrail nói rõ khi nào **đủ bằng chứng an toàn**, chưa đủ bằng chứng, hoặc cần dừng.
- [ ] Không dùng p>0,05 của guardrail làm chứng nhận an toàn.
- [ ] Có nguyên tắc vận hành riêng cho sự cố nguy hiểm/khẩn cấp.
- [ ] Baseline, **MDE**, alpha, power, phân bổ, số user/ngày và thời lượng được lên kế hoạch.
- [ ] Phân biệt MDE dùng cho power với **minimum worthwhile business effect**.
- [ ] Đã kiểm tra khả năng đủ dữ liệu để loại trừ hại ở các guardrail hiếm quan trọng.
- [ ] CI và thống kê kiểm định phù hợp loại metric: binary, count, ratio, percentile, survival.
- [ ] Nếu đơn vị phụ thuộc/cụm, SE và CI không giả định mọi event độc lập.
- [ ] Có kế hoạch kiểm soát multiple testing và giả thuyết phân khúc.
- [ ] Có fixed horizon hoặc kế hoạch sequential/alpha spending phù hợp.
- [ ] Có quy trình SRM, assignment identity, A/A và kiểm tra tracking parity.
- [ ] Có dữ liệu phân tích theo assignment gốc; không lọc nhóm sau treatment tùy tiện.
- [ ] Đã ghi version định nghĩa metric, mã, snapshot và người phê duyệt.
- [ ] Có scorecard kết hợp primary, secondary, guardrail và trạng thái QA.
- [ ] Kết luận báo **hiệu tuyệt đối pp, lift tương đối, CI và mức lợi ích/hại**, không chỉ p-value.
- [ ] Không dùng màu xanh trên dashboard thay cho kiểm tra tiêu chí an toàn.
- [ ] Chỉ chia sẻ dữ liệu đúng quyền, tránh xuất định danh user không cần thiết.
- [ ] Khi thiếu bằng chứng hoặc tracking lỗi, sẵn sàng kết luận **chưa đủ cơ sở rollout**.

**Ghi nhớ:** Để thiết kế A/B test đáng tin, phải chọn metric **trước khi thấy kết quả** và gắn với cùng một quyết định. **Primary** xác nhận lợi ích chính, **secondary** giải thích các thay đổi và tạo giả thuyết tiếp theo, còn **guardrail** bảo vệ những điều không nên đánh đổi. Một thử nghiệm có primary cải thiện nhưng guardrail chưa đủ an toàn **không tự là một chiến thắng**. Trong DATA_ANALYTICS, hãy xác nhận đúng estimand, cohort, đơn vị randomization, chất lượng dữ liệu, ngưỡng kinh doanh và bất định rồi mới khuyến nghị triển khai.
