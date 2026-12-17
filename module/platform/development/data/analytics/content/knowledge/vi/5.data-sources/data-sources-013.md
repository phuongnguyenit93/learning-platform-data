# Lập danh mục nguồn cùng hạn chế về phạm vi đại diện

Trong **DATA_ANALYTICS**, một câu hỏi kinh doanh chỉ có thể được trả lời đáng tin khi biết dữ liệu đến từ đâu, bao phủ những ai, bỏ sót những ai và được ghi nhận như thế nào. Trước khi dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc, phân tích thử nghiệm hay dự báo, người phân tích cần lập **danh mục nguồn dữ liệu** (*data source inventory/catalog*) và mô tả **phạm vi đại diện** (*representativeness/coverage*) của từng nguồn.

Một bảng có hàng triệu dòng vẫn có thể cho kết luận sai nếu chỉ phản ánh người dùng web nhưng được diễn giải thành “toàn bộ khách hàng”. Ngược lại, nguồn có ít dòng nhưng được lấy mẫu phù hợp, có định nghĩa đối tượng rõ ràng và được đối soát có thể hữu ích hơn cho một câu hỏi cụ thể.

Bài thuộc chương **Nguồn dữ liệu** này hướng dẫn lập danh mục nguồn theo mục tiêu kinh doanh, đánh giá phạm vi bao phủ và thiên lệch chọn mẫu, tổ chức kiểm tra chất lượng, rồi diễn đạt giới hạn để đưa ra khuyến nghị có căn cứ. **Toàn bộ số liệu và tên bảng trong ví dụ dưới đây là dữ liệu giả định phục vụ học tập.**

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **nguồn dữ liệu**, **bộ dữ liệu phân tích**, **khung quan sát**, **tổng thể đích** và **mẫu quan sát được**.
2. Tạo một mục từ danh mục nguồn có owner, grain, nguồn gốc, khoảng thời gian, lịch cập nhật, khóa nối, chất lượng, quyền sử dụng và mục đích phù hợp.
3. Tính tỷ lệ bao phủ, đánh giá mức thiếu dữ liệu và nhận diện các thiên lệch do chỉ quan sát một số kênh, thiết bị hoặc người dùng.
4. Giải thích vì sao một KPI đúng về phép tính vẫn không đại diện cho toàn bộ đối tượng mà người dùng báo cáo quan tâm.
5. Chọn phản ứng phù hợp khi dữ liệu chưa đủ: giới hạn phạm vi kết luận, đối soát/thu thập thêm hoặc phân tích độ nhạy có điều kiện.
6. Ghi rõ bằng chứng và giới hạn nguồn khi bàn giao dashboard, kiểm định, phân khúc, dự báo hoặc khuyến nghị.

## 2. Nguồn dữ liệu và phạm vi đại diện là hai câu hỏi khác nhau

**Nguồn dữ liệu** là hệ thống hoặc quy trình tạo ra các bản ghi: hệ thống giao dịch, nhật ký sự kiện sản phẩm, CRM, công cụ quảng cáo, khảo sát, dữ liệu đối tác hoặc dữ liệu công khai.

**Bộ dữ liệu phân tích** là bảng hoặc tập biến được trích xuất, biến đổi và kết hợp từ các nguồn ấy cho một mục tiêu cụ thể. Một nguồn có thể tạo nhiều bộ dữ liệu; một bộ dữ liệu cũng có thể được ghép từ nhiều nguồn. Danh mục nguồn phải phân biệt **nguồn gốc thực** với **bảng trung gian đã xử lý**.

**Phạm vi đại diện** trả lời: dữ liệu có phản ánh đúng tổng thể mà câu hỏi kinh doanh hướng tới không, và với những giả định nào? Phải làm rõ ít nhất:

- **Tổng thể đích** (*target population*): những người, đơn hàng, phiên truy cập hoặc tài sản mà quyết định áp dụng.
- **Khung quan sát** (*sampling/observation frame*): tập đối tượng có cơ hội được hệ thống ghi nhận hoặc được chọn vào dữ liệu.
- **Mẫu quan sát được** (*observed sample*): những bản ghi thực sự đến được bảng phân tích sau các quy tắc lọc, nối và xử lý thiếu.
- **Đơn vị phân tích** (*unit/grain*): một dòng đại diện cho một phiên, một đơn, một người dùng hay một sự kiện.
- **Thời điểm và cửa sổ**: dữ liệu áp dụng cho thời kỳ nào; liệu các đối tượng có đủ thời gian để biểu hiện kết quả cần đo không.

Ví dụ, câu hỏi “Tỷ lệ chuyển đổi của **toàn nền tảng** là bao nhiêu?” không thể được trả lời bằng dữ liệu **chỉ có phiên web**, dù các phép chia trên bảng web đều đúng. Kết quả đúng phải được ghi nhãn là **tỷ lệ chuyển đổi phiên web được ghi nhận theo định nghĩa hiện có**.

### Phân biệt bao phủ và tính đại diện

**Coverage** là tỷ lệ đơn vị thuộc tổng thể đích có thể được quan sát theo thiết kế nguồn và điều kiện đưa vào mẫu. **Representativeness** là mức độ mẫu quan sát phản ánh đặc điểm quan trọng của tổng thể cho chỉ số/kết luận đang nghiên cứu. Bao phủ cao giúp ích, nhưng **không bảo đảm** không có thiên lệch: một nhóm nhỏ bị thiếu nhưng có kết quả rất khác biệt vẫn có thể làm sai kết luận. Bao phủ thấp cũng chưa tự động chứng minh một ước lượng sai nếu có thiết kế chọn mẫu xác suất và trọng số hợp lệ.

Điều cần làm là **đánh giá theo câu hỏi và biến kết quả**, không dán một nhãn “dữ liệu đại diện” cho mọi mục đích.

## 3. Danh mục nguồn dữ liệu cần chứa những trường nào?

Một danh mục hữu ích không chỉ là danh sách đường dẫn đến các bảng SQL. Người nhận phải biết **nguồn dùng được cho quyết định nào**, điều kiện dùng và người chịu trách nhiệm.

| Nhóm metadata | Trường tối thiểu nên ghi | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Định danh** | `source_id`, tên, mô tả, loại nguồn, phiên bản schema | Đây là dữ liệu gì? Có bị nhầm với bản sao đã xử lý không? |
| **Nguồn gốc và trách nhiệm** | Hệ thống tạo, data owner, steward/đầu mối liên hệ | Ai hiểu ý nghĩa sự kiện và có quyền xác nhận? |
| **Tập đối tượng** | Đơn vị ghi nhận, điều kiện tạo bản ghi, nhóm không được ghi nhận | Dữ liệu mô tả ai và bỏ sót ai? |
| **Thời gian** | Thời điểm sự kiện, thời điểm đồng bộ, múi giờ, dải lịch sử, retention | Dữ liệu có đủ thời kỳ, cửa sổ theo dõi và độ mới? |
| **Khóa và kết nối** | Primary/business key, khóa nối, khả năng một-nhiều, mức khớp thực tế | Có thể ghép các nguồn mà không nhân bản đơn vị phân tích không? |
| **Phạm vi nội dung** | Trường chính, nhóm phân đoạn, sự kiện, đơn vị đo, định nghĩa trạng thái | Nguồn hỗ trợ KPI và phân khúc nào? |
| **Chất lượng** | Tỷ lệ null/trùng, độ trễ, tính toàn vẹn, kiểm tra đối soát, sự cố đã biết | Có đủ tin cậy để sử dụng? |
| **Phạm vi đại diện** | Tỷ lệ bao phủ, khung quan sát, cơ chế thiếu, nhóm có nguy cơ thiếu | Kết quả được phép suy rộng tới đâu? |
| **Quyền và sử dụng** | Phân loại nhạy cảm, quyền truy cập, điều kiện chia sẻ, quy tắc lưu trữ | Ai được phép dùng dữ liệu cho mục đích nào? |
| **Vận hành** | Lịch cập nhật, SLA nếu có, lineage, nơi dùng, ngày kiểm tra cuối | Khi số liệu thay đổi, cần đối soát ở đâu? |
| **Trạng thái** | `confirmed`, `unverified`, `blocked`, ghi chú thiếu bằng chứng | Phần nào đã xác thực bằng dữ liệu thực tế? |

Không phải mọi tổ chức cần công cụ data catalog chuyên dụng ngay. Một bảng có owner, version, lần cập nhật và liên kết bằng chứng đã là khởi điểm tốt. Nhưng nếu danh mục không được cập nhật khi schema hoặc tracking đổi, nội dung sẽ nhanh chóng mất giá trị.

### Bản ghi mẫu cho một nguồn

Đây là **mục từ YAML minh họa trong tài liệu**, không phải lệnh tạo thêm file cấu hình:

~~~yaml
source_id: product_web_sessions
source_type: product_event_log
display_name: "Phiên truy cập web"
source_system: "Web event collector (giả định)"
data_owner: "Product Analytics (vai trò minh họa)"
technical_contact: "Data Engineering (vai trò minh họa)"
status: unverified

grain: "Một hàng cho mỗi session_id sau chuẩn hóa"
primary_key: session_id
event_time_field: session_started_at
ingestion_time_field: ingested_at
timezone: "Asia/Ho_Chi_Minh"
available_history: "Cần kiểm tra thực tế"
update_frequency: daily
retention_policy: "Cần xác minh với chủ dữ liệu"

target_coverage: "Chỉ phiên web được collector ghi nhận"
known_exclusions:
  - "Phiên ứng dụng di động không đi qua web collector"
  - "Người từ chối tracking nếu collector không ghi nhận"
join_to_booking: "session_id; chưa kiểm chứng tỷ lệ khớp"
quality_status: "Chưa đối soát ID, bot, trùng và độ trễ"
privacy_classification: "Cần phân loại trước khi cấp quyền"
allowed_uses: "Mô tả hành vi web sau khi kiểm chứng"
limitations:
  - "Không được tự suy rộng thành tỷ lệ chuyển đổi toàn nền tảng"
last_verified_at: null
~~~

Các giá trị **“chưa kiểm chứng”** phải tồn tại rõ trong catalog cho đến khi có phép thử hoặc xác nhận từ owner. Không điền thời điểm lịch sử hay tỷ lệ bao phủ đoán chừng chỉ để bảng trông đầy đủ.

## 4. Quy trình lập danh mục nguồn theo câu hỏi kinh doanh

### Bước 1 — Chốt câu hỏi, tổng thể đích và KPI

Ví dụ yêu cầu: “Tỷ lệ phiên có đặt thuê xác nhận của toàn nền tảng tháng 10 có giảm không, và nhóm nào liên quan?”

Phải ghi rõ:

- **Tổng thể đích:** toàn bộ **phiên đủ điều kiện** của web và ứng dụng di động trong khoảng ngày đang xét; mỗi phiên chỉ thuộc một nền tảng.
- **Kết quả:** phiên có **ít nhất một đặt thuê được xác nhận trong chính phiên đó**.
- **Đơn vị:** phiên, không phải đơn hoặc người dùng.
- **Thời gian:** ngày bắt đầu phiên theo `Asia/Ho_Chi_Minh`, chỉ gồm các phiên và kết quả đã chốt theo quy tắc.
- **Phân đoạn:** nền tảng web/app, có thể thêm kênh và thiết bị nếu ghi nhận đáng tin.
- **Quyết định cần hỗ trợ:** ưu tiên sửa đo lường hay nghiên cứu điểm rơi của sản phẩm; không quyết định thay đổi ngân sách dựa trên tương quan một mình.

Công thức KPI:

\[
r_{\text{platform}} =
\frac{\text{Số phiên đủ điều kiện có đặt thuê xác nhận trong phiên}}
{\text{Tổng số phiên đủ điều kiện}}\times100\%.
\]

Một khi tổng thể được mô tả rõ, mới có cơ sở kiểm tra mỗi nguồn có bao phủ một phần hay toàn bộ tổng thể.

### Bước 2 — Khám phá các nguồn có khả năng liên quan

Phỏng vấn business owner, người sở hữu hệ thống và data steward; tìm những nguồn tạo dữ liệu **tại thời điểm hoạt động diễn ra**, không chỉ các dashboard đã được tổng hợp.

Tạo bản đồ phụ thuộc đơn giản:

~~~text
Web event collector ----> web_sessions ---------\
                                                  \
App event collector ----> app_sessions ------------> normalized_sessions
                                                   (unique session_id,
Booking service -------> confirmed_bookings ------/  same-session outcome)
                                                          |
                                                          v
                                               KPI theo nền tảng / kênh
                                                          |
                                                          v
                                                 Báo cáo quyết định
~~~

Sơ đồ chỉ biểu diễn **khả năng kết hợp mong muốn**. Cần xác minh khóa nối, quy tắc session và tính đầy đủ của cả ba nguồn trước khi nói đã có KPI hợp nhất.

### Bước 3 — Kiểm kê ở mức có thể kiểm chứng

Một bảng kiểm kê sơ bộ cho tình huống minh họa:

| Source ID | Vai trò trong KPI | Grain dự kiến | Trạng thái ban đầu | Hạn chế chính |
| --- | --- | --- | --- | --- |
| `web_sessions` | Mẫu số web; nền tảng, thời gian, kênh | Phiên web | **Đã có quyền, chưa đối soát** | Không chứa app; có thể thiếu người từ chối tracking |
| `app_sessions` | Mẫu số app | Phiên app | **Chưa kiểm chứng** | Khác định nghĩa session web; đồng bộ có thể trễ |
| `confirmed_bookings` | Xác định phiên có đặt thuê xác nhận | Sự kiện/đơn đặt | **Đã có tài liệu, khóa nối chưa kiểm chứng** | Một phiên có thể nhiều đơn hoặc nhiều trạng thái |
| `campaign_spend` | Chi phí nếu so sánh hiệu quả kênh | Ngày × chiến dịch | **Chưa có quyền** | Không dùng để đo trực tiếp số phiên; cần quy tắc attribution |

Trạng thái phải phản ánh **bằng chứng trong thực tế dự án**, không phụ thuộc vào việc tên bảng có xuất hiện trong tài liệu. Đối với mỗi nguồn, ghi **đường dẫn hoặc tên truy vấn chỉ trong hệ thống được cấp quyền**, mức truy cập, liên hệ owner, tài liệu schema và ngày cần hoàn tất kiểm chứng.

### Bước 4 — Đọc mẫu và kiểm tra chất lượng theo grain

Với bảng phiên, tối thiểu kiểm tra:

1. Có bao nhiêu dòng, bao nhiêu `session_id` duy nhất và bao nhiêu ID thiếu?
2. Phân phối ngày/sự kiện và độ trễ `ingested_at - event_time` có bất thường không?
3. Quy tắc bot, kiểm thử nội bộ, phiên ngắn và tracking consent được áp dụng nhất quán không?
4. Các dimension như kênh, nền tảng, thiết bị có tỷ lệ null bao nhiêu, theo **từng nhóm/thời kỳ**?
5. Khi nối sang `confirmed_bookings`, một phiên có thể nối mấy bản ghi? Có nhân tử số/mẫu số không?
6. Tổng đơn và tổng phiên có đối soát với nguồn độc lập sau khi thống nhất định nghĩa không?

Nếu một người có nhiều phiên, tỷ lệ tính theo phiên không đồng nghĩa tỷ lệ người dùng có chuyển đổi. Nếu hai thiết bị được ghi nhận bằng hai cơ chế khác nhau, cần kiểm tra khả năng so sánh trước khi gộp.

### Bước 5 — Đánh giá phạm vi đại diện

So sánh **đối tượng đáng lẽ được quan sát** với **đối tượng thực có trong nguồn** theo:

- Kênh/nền tảng/thiết bị, khu vực, loại khách, phân khúc tài sản.
- Ngày, giờ, kỳ khuyến mại, đợt đổi phiên bản ứng dụng/tracking.
- Hành vi và kết quả: có khả năng thiếu tập trung ở người dùng khó chuyển đổi hoặc phiên không hoàn tất không?
- Quy tắc đủ điều kiện, xác suất được ghi nhận hoặc phản hồi khảo sát.
- Nguồn đối chiếu: số phiên từ hệ thống khác, số đơn giao dịch, nhật ký ứng dụng, thống kê tổng hợp đáng tin.

Đánh giá đại diện phải gắn với **mẫu số của câu hỏi**. Dữ liệu có thể đủ bao phủ cho nghiên cứu “đơn đã được xác nhận” nhưng không đủ cho câu hỏi “tất cả khách đã cố gắng đặt thuê”, vì người chưa hoàn thành đơn có thể chưa xuất hiện trong cơ sở dữ liệu đặt thuê.

### Bước 6 — Gắn trạng thái và điều kiện sử dụng

Phân loại mỗi nguồn theo bằng chứng:

- **Confirmed:** định nghĩa, quyền, chất lượng và phạm vi đã được xác thực đối với mục đích được ghi.
- **Conditional:** sử dụng được cho một phạm vi hẹp hoặc chỉ sau điều chỉnh có ghi chú.
- **Unverified:** có thể tồn tại nhưng chưa kiểm tra độ tin cậy/bao phủ.
- **Blocked:** không có quyền, dữ liệu thiếu hoặc vi phạm điều kiện sử dụng.

Cập nhật ngày kiểm tra cuối, người xác nhận, phép thử và kết quả; tránh đổi nhãn **unverified** thành **confirmed** chỉ vì một báo cáo đã hiển thị số.

## 5. Tình huống tính toán: thiếu nguồn app sẽ gây lệch KPI thế nào?

**Tất cả số dưới đây là giả định minh họa** cho cùng một khoảng **01–28/10/2026**, cùng quy tắc xác định phiên đủ điều kiện, cùng cửa sổ xác nhận và cùng múi giờ.

Giả sử ở thời điểm kiểm kê ban đầu chỉ có nguồn web được đối soát; sau đó nhóm kiểm tra và xác nhận thêm nguồn app. Dữ liệu hợp nhất giả định sau khi kiểm tra:

| Nền tảng | Phiên đủ điều kiện | Phiên có đặt thuê xác nhận trong cùng phiên | Tỷ lệ theo nền tảng |
| --- | ---: | ---: | ---: |
| Web | 12.000 | 720 | 6,0% |
| App | 8.000 | 320 | 4,0% |
| **Tổng đã đối soát** | **20.000** | **1.040** | **5,2%** |

**Đọc đúng bảng:**

- `720 / 12.000 = 6,0%` là tỷ lệ **web**, không phải tỷ lệ toàn nền tảng.
- `320 / 8.000 = 4,0%` là tỷ lệ **app**.
- `(720 + 320) / (12.000 + 8.000) = 5,2%` là tỷ lệ **hợp nhất**, với giả định hai nguồn đầy đủ, không chồng phiên và có cùng định nghĩa.

Nếu chỉ có web mà vẫn ghi nhãn “tỷ lệ toàn nền tảng = 6%”, ta **ước lượng cao hơn 0,8 điểm phần trăm** so với tỷ lệ hợp nhất 5,2% trong tình huống này, tức cao hơn khoảng **15,38% tính tương đối trên mức hợp nhất**:

\[
6{,}0\%-5{,}2\%=0{,}8\text{ điểm phần trăm}
\]

\[
\frac{6{,}0\%-5{,}2\%}{5{,}2\%}\times100\%\approx15{,}38\%.
\]

**Tỷ lệ bao phủ số phiên của nguồn web** so với tổng phiên đủ điều kiện đã đối soát là:

\[
\text{Coverage}_{\text{web}}=\frac{12\,000}{20\,000}\times100\%=60\%.
\]

Đây là **coverage theo phiên**, không phải theo người dùng hoặc theo doanh thu; cũng **không phải chỉ số độ tin cậy thống kê**. Nếu một người dùng app tạo nhiều phiên hơn người dùng web, tỷ lệ bao phủ theo người dùng có thể khác 60%.

Điểm quan trọng: **6% không sai khi ghi là KPI web**; nó sai về **phạm vi đại diện** khi người đọc hiểu đó là KPI toàn nền tảng. Đây là sai lệch suy rộng do **undercoverage** (thiếu toàn bộ nhóm app) trong ví dụ.

### Khi chưa có kết quả app: phân tích độ nhạy thay vì bịa một con số

Giả sử tổng số phiên app **8.000** đã được xác nhận qua nguồn tổng hợp khác, nhưng **số phiên app chuyển đổi chưa được đối soát**. Không thể dùng 5,2% như thể đã biết chính thức. Nếu nhóm phân tích chọn **kịch bản giả định** tỷ lệ chuyển đổi app từ **2% đến 8%**, thì tỷ lệ hợp nhất sẽ từ:

\[
\frac{720+8\,000\times0{,}02}{20\,000}=4{,}4\%
\]

đến:

\[
\frac{720+8\,000\times0{,}08}{20\,000}=6{,}8\%.
\]

Khoảng **4,4%–6,8% chỉ là khoảng kịch bản theo hai giả định đầu vào**. Nó **không phải khoảng tin cậy hoặc khoảng dự báo**. Nếu hoàn toàn không có cơ sở chọn 2%–8%, cần trình bày đây là phép thử độ nhạy minh họa; không dùng để bảo đảm mức KPI thật.

Trong trường hợp chưa biết cả số phiên app, không thể tính coverage 60% hoặc khoảng hợp nhất theo cách trên. Cần ưu tiên kiểm kê lại **mẫu số của tổng thể đích**.

## 6. Các nguồn thiên lệch cần nêu trong danh mục

| Thiên lệch hoặc hạn chế | Cơ chế phát sinh | Kết luận dễ bị sai | Cách kiểm tra/giảm thiểu |
| --- | --- | --- | --- |
| **Undercoverage** | Chỉ có web, bỏ sót app; không ghi người từ chối tracking | KPI của nguồn được suy ra cho toàn nền tảng | Đối chiếu khung đối tượng, bổ sung nguồn, giới hạn nhãn KPI |
| **Self-selection / nonresponse** | Chỉ người sẵn lòng trả lời khảo sát xuất hiện | Điểm hài lòng trả lời khảo sát bị suy ra cho tất cả khách | Đo tỷ lệ phản hồi theo nhóm, dùng nguồn tổng thể; cân nhắc hiệu chỉnh khi giả định hợp lệ |
| **Survivorship bias** | Chỉ phân tích đơn hoàn tất hoặc khách còn hoạt động | Tỷ lệ thành công, thời gian giao dịch bị đánh giá thuận lợi | Bổ sung sự kiện không hoàn tất, người rời bỏ hoặc kết quả bị kiểm duyệt |
| **Tracking / measurement bias** | Thiết bị, phiên bản app, chính sách đồng ý tracking ghi sự kiện khác nhau | So sánh nhóm phản ánh tracking thay vì hành vi | Kiểm tra schema/version, kiểm thử sự kiện theo nền tảng, quan sát tỷ lệ thiếu |
| **Temporal coverage bias** | Chỉ có vài tuần hoặc thiếu dịp lễ; cập nhật trễ | Dự báo mùa vụ, so sánh tháng hoặc phân tích cohort bị sai | Kiểm tra lịch sử, mốc đổi tracking, độ trễ và cửa sổ theo dõi |
| **Join/duplicate bias** | Nối phiên với nhiều dòng trạng thái/đơn rồi cộng số dòng | Tử số hoặc mẫu số bị nhân lên | Chuẩn hóa grain, dùng phép tồn tại theo phiên, kiểm thử cardinality và đối soát |
| **Confounding** | Khách app khác khách web về nhu cầu, giá, nhóm tài sản | Kết luận rằng nền tảng tự gây ra chênh lệch chuyển đổi | Phân đoạn, điều chỉnh biến liên quan; thí nghiệm nếu cần chứng minh tác động |
| **Changes in population mix** | Tỷ trọng nhóm thay đổi giữa kỳ | KPI chung đổi dù từng nhóm không đổi | Công bố tỷ trọng và tỷ lệ trong nhóm; tính trung bình có trọng số |
| **Label leakage** | Mô hình dự báo dùng biến chỉ biết sau khi kết quả xảy ra | Độ chính xác mô hình bị thổi phồng | Ghi thời điểm khả dụng từng biến, chia tập theo thời gian |

Không mọi sự khác biệt đều là “lỗi dữ liệu”. Hai nhóm có thể thực sự có tỷ lệ chuyển đổi khác nhau. Vấn đề phát sinh khi dữ liệu hoặc phương pháp **không phù hợp với phát biểu muốn rút ra**.

### Missingness: biết phần nào thiếu và thiếu vì sao

Khi dữ liệu thiếu, phân biệt các tình huống:

- **MCAR (Missing Completely At Random):** thiếu hoàn toàn ngẫu nhiên, độc lập với biến quan sát và chưa quan sát — giả định mạnh và hiếm khi tự xác nhận được.
- **MAR (Missing At Random):** xác suất thiếu có thể giải thích bằng các biến **đã quan sát** sau khi điều kiện hóa phù hợp.
- **MNAR (Missing Not At Random):** khả năng thiếu còn phụ thuộc vào giá trị chưa quan sát, ngay cả sau khi xét biến quan sát.

Ví dụ khảo sát sau khi hoàn tất thuê có thể không nhận được câu trả lời từ người vừa hủy đơn; phân bố điểm hài lòng của người phản hồi có thể rất khác toàn bộ khách. Chỉ thay giá trị thiếu bằng trung bình không sửa được thiên lệch này.

**Đánh giá bằng dữ liệu có giới hạn:** so sánh mức thiếu theo nền tảng, phiên bản app, kênh, thời gian, trạng thái đặt; thử phân tích độ nhạy. Không thể chứng minh một cơ chế MNAR chỉ từ bảng đã quan sát; phải ghi giả định và cân nhắc thu thập thêm dữ liệu.

### Khác biệt giữa bao phủ và chọn mẫu ngẫu nhiên

Trong thiết kế lấy mẫu xác suất hợp lệ, mỗi đơn vị trong **khung chọn mẫu đã xác định** có xác suất được chọn biết trước hoặc ước lượng được; có thể dùng trọng số lấy mẫu và phương pháp suy luận phù hợp. Tuy nhiên, trọng số **không sửa được** trường hợp một nhóm tổng thể không có bất kỳ cơ hội nào được ghi nhận. Nếu chỉ có web và không có dữ liệu app, **không thể dùng một trọng số tùy ý nhân web lên để suy ra hành vi app**.

Tương tự, tăng kích thước mẫu web từ 12.000 lên 120.000 phiên có thể giảm sai số ngẫu nhiên **trong web**, nhưng vẫn không giải quyết việc bỏ sót app.

## 7. Chất lượng dữ liệu và khả năng đại diện phải kiểm tra cùng nhau

Chất lượng **nội tại** của một bảng và khả năng **suy rộng ra tổng thể** là hai trục riêng.

| Trục | Câu hỏi kiểm tra | Ví dụ phép đo |
| --- | --- | --- |
| **Completeness** | Trường và bản ghi cần thiết có hiện diện không? | `nonnull_session_id / rows`, tỷ lệ thiếu kênh theo tháng |
| **Uniqueness** | Một đơn vị có bị nhân bản không? | `count_distinct(session_id) / count_rows` sau khi chốt grain |
| **Validity** | Giá trị tuân theo miền và quy tắc kinh doanh? | Timestamp hợp lệ, chuyển đổi là boolean, kết quả nằm trong phiên |
| **Consistency** | Các nguồn dùng cùng định nghĩa? | Thống nhất trạng thái xác nhận, mã kênh, timezone |
| **Timeliness** | Dữ liệu đến đủ nhanh cho quyết định? | Phân vị trễ đồng bộ theo nguồn; phần dữ liệu chốt |
| **Reconciliation** | Tổng hợp có đối soát được? | Số đơn sau chuẩn hóa so với nguồn giao dịch có giải thích chênh |
| **Coverage** | Nguồn quan sát được bao nhiêu đối tượng đích? | Phiên web / toàn phiên đủ điều kiện, nếu có mẫu số độc lập |
| **Representativeness** | Các nhóm quan trọng có phân bố và khả năng ghi nhận phù hợp? | Chênh tỷ trọng web/app và tỷ lệ thiếu theo nhóm; độ nhạy KPI |

Cần kiểm tra **cả chiều dọc lẫn chiều ngang**: một bảng có 99% giá trị không null ở toàn cục vẫn có thể mất đến 40% sự kiện ở một phiên bản app nhỏ, khiến so sánh theo phiên bản không đáng tin. Ngưỡng chất lượng nên được chốt **theo mục đích sử dụng và phân khúc quan trọng**, không lấy một con số chung cho mọi nguồn.

### Cổng quyết định trước khi dùng nguồn

| Mức đánh giá | Điều kiện | Cách dùng phù hợp |
| --- | --- | --- |
| **Dùng được cho phạm vi đã ghi** | Định nghĩa, grain, quyền, bao phủ và kiểm tra dữ liệu tương thích với câu hỏi | Tính KPI và nêu rõ tổng thể áp dụng |
| **Dùng được có điều kiện** | Có thiếu hoặc lệch ở nhóm xác định; tác động đã được lượng hóa hoặc giới hạn | Báo cáo riêng nhóm/tập quan sát, kèm độ nhạy và điều kiện |
| **Chỉ để khám phá** | Chưa đối soát khóa nối/độ đầy đủ, không có mẫu số tin cậy | Phát hiện vấn đề, xây giả thuyết, thiết kế thu thập bổ sung |
| **Không dùng để kết luận** | Vi phạm quyền sử dụng; nguồn không tái lập, thiếu phần bắt buộc để trả lời câu hỏi | Dừng kết luận, xin quyền/đổi câu hỏi/thu thập lại |

Đây là **khung đánh giá đề xuất**, không thay thế chính sách bảo mật, tuân thủ hay kiểm định khoa học của tổ chức.

## 8. Thực hành bằng Python: tính coverage và KPI theo phạm vi

Đoạn mã pandas sau **tái hiện phép tính cho dữ liệu giả định đã được đối soát**. Trong dự án thực, phải kiểm tra khóa phiên và điều kiện đủ trước khi gom số.

~~~python
import pandas as pd

# Mỗi dòng là một nền tảng; counts đã cùng định nghĩa và không chồng phiên.
audited = pd.DataFrame([
    {"platform": "web", "eligible_sessions": 12_000, "converted_sessions": 720},
    {"platform": "app", "eligible_sessions": 8_000, "converted_sessions": 320},
])

assert audited["platform"].is_unique
assert (audited["eligible_sessions"] > 0).all()
assert (audited["converted_sessions"] >= 0).all()
assert (audited["converted_sessions"] <= audited["eligible_sessions"]).all()

audited["rate"] = audited["converted_sessions"] / audited["eligible_sessions"]
total_sessions = audited["eligible_sessions"].sum()
total_converted = audited["converted_sessions"].sum()
platform_rate = total_converted / total_sessions

web = audited.set_index("platform").loc["web"]
web_coverage = web["eligible_sessions"] / total_sessions
web_only_rate = web["rate"]
gap_percentage_points = (web_only_rate - platform_rate) * 100
relative_overstatement = (web_only_rate / platform_rate - 1) * 100

assert total_sessions == 20_000
assert total_converted == 1_040
assert abs(platform_rate - 0.052) < 1e-12
assert abs(web_coverage - 0.60) < 1e-12

print(audited.to_string(index=False))
print(f"Web only: {web_only_rate:.1%}")               # 6.0%
print(f"Coverage web (theo phien): {web_coverage:.1%}")  # 60.0%
print(f"Toan nen tang da doi soat: {platform_rate:.1%}")  # 5.2%
print(f"Chenh lech: {gap_percentage_points:.1f} diem %") # 0.8
print(f"Suy rong cao hon: {relative_overstatement:.2f}%")  # 15.38%

# Tại giai đoạn CHƯA có kết quả app được đối soát:
# 8.000 phiên app đã được xác nhận từ nguồn khác,
# giả định tỷ lệ chuyển đổi app dao động 2%-8% để thử độ nhạy.
app_sessions_known = 8_000
web_converted_known = 720
possible_app_rates = [0.02, 0.08]
scenario_platform_rates = [
    (web_converted_known + app_sessions_known * rate)
    / (12_000 + app_sessions_known)
    for rate in possible_app_rates
]
print("Khoang kich ban:", [f"{r:.1%}" for r in scenario_platform_rates])
# ['4.4%', '6.8%'] - KHONG phai khoang tin cay.
~~~

**Lưu ý:** trong ví dụ, tỷ lệ web được tính trên phiên web đủ điều kiện và tổng hợp đúng trọng số. Nếu chỉ số về **khách hàng** thì phải đổi đơn vị thành người dùng duy nhất, không tái sử dụng số phiên làm mẫu số.

### Kiểm tra tính nhất quán trước khi ghép nguồn

Với dữ liệu sự kiện, trước khi tính `audited` cần kiểm tra:

- Mỗi `session_id` chỉ thuộc **một nền tảng** hoặc có quy tắc hợp nhất rõ.
- Có ít nhất một thời điểm bắt đầu phiên, được chuẩn hóa múi giờ trước khi chọn kỳ.
- Sự kiện xác nhận đặt thuê đã được quy về **cờ có/không trên phiên**, để một phiên có nhiều đơn không bị đếm nhiều lần.
- Phân loại bot/nội bộ và chính sách tracking consent không tạo hai tập mẫu số thiếu nhất quán.
- Kết quả đối soát được với hệ thống đặt thuê bằng định nghĩa cùng kỳ; mọi chênh lệch cần được giải thích.

Không nên dùng `COUNT(*)` trên bảng đã ghép một-nhiều mà không kiểm tra grain, vì phép join có thể nhân bản phiên. Đoạn Python trên dùng số tổng hợp **chỉ sau khi giả định tiền đề được xác nhận**, không thể thay thế kiểm tra dữ liệu sự kiện.

## 9. Danh mục nguồn trong phân tích thống kê, thử nghiệm và dự báo

### EDA và phân khúc

Một biểu đồ chỉ có web có thể dùng để **khám phá hành vi web**. Khi bàn giao, gắn nhãn phạm vi rõ thay vì viết “người dùng nền tảng”. Phân khúc theo kênh, thiết bị hay khu vực cần kiểm tra tỷ lệ bản ghi thiếu **trong từng phân khúc**, để tránh “nhóm không rõ” bị bỏ đi và làm lệch phân bố.

Một chênh lệch tỷ lệ giữa web và app có thể do sự khác nhau thực trong tổng thể người dùng, chứ không nhất thiết do nền tảng gây ra. Khi so sánh, nêu biến gây nhiễu như kênh thu hút, mức độ quen thuộc, nguồn cung, thời điểm và loại khách.

### Kiểm định giả thuyết

Cỡ mẫu lớn **không đảm bảo mẫu đại diện**. Kiểm định t, chi-bình phương hoặc mô hình hồi quy có thể cho p-value rất nhỏ khi quan sát nhiều phiên, nhưng kết luận vẫn có thể vô nghĩa cho tổng thể bị bỏ sót.

Phải xác định **đơn vị độc lập**; nhiều phiên của một người dùng không nhất thiết độc lập. Nếu dữ liệu có cơ chế chọn mẫu phức tạp, dùng phương pháp suy luận/ước lượng phương sai phù hợp. Không biến giả định “mọi phiên độc lập” thành một sự thật không kiểm tra.

### Phân tích A/B

Chỉ những đối tượng đủ điều kiện được **phân bổ ngẫu nhiên và đo kết quả nhất quán giữa hai nhánh** mới thuộc tổng thể mà thí nghiệm nhận diện tác động, trừ khi có thiết kế khái quát hóa được bảo vệ bằng giả định và dữ liệu bổ sung.

Ví dụ A/B chỉ chạy trên web, hiệu ứng đo được có thể hợp lệ cho đối tượng web trong thí nghiệm nhưng **không tự động áp dụng cho app**. Catalog cần ghi điều kiện tham gia thí nghiệm, thời gian chạy, tỷ lệ exposure không ghi nhận và nguồn outcome, đồng thời đối soát việc mất sự kiện có lệch theo nhánh hay không.

### Dự báo

Một mô hình học từ web rồi áp dụng cho web+app có thể chịu **covariate shift**, **selection bias** hoặc khác biệt trong ý nghĩa biến/kết quả. Lập danh mục phải ghi:

1. Nguồn và **khoảng lịch sử** của tập huấn luyện.
2. **Population** của mẫu train/validation/test và nơi dự kiến triển khai.
3. Thời điểm thực sự khả dụng của các biến để tránh **rò rỉ dữ liệu tương lai**.
4. Các nhóm **không có trong tập train** hoặc có tỷ lệ missing cao.
5. Sai số đánh giá **ngoài mẫu theo thời gian và theo nhóm**, không chỉ một chỉ số trung bình.
6. Kịch bản khi tracking, cơ cấu khách hoặc dữ liệu nguồn thay đổi.

Nếu không có dữ liệu app trong huấn luyện, không thể đưa ra lời hứa chất lượng dự báo cho app chỉ dựa trên MAE tốt ở web.

## 10. Quản trị danh mục và vòng đời nguồn

Danh mục nguồn cần được cập nhật cùng vòng đời hệ thống:

1. **Đăng ký nguồn:** tạo `source_id`, mô tả, owner, quyền, schema, phạm vi đối tượng dự kiến.
2. **Kiểm chứng ban đầu:** lấy mẫu, kiểm thử chất lượng, đo bao phủ, đối soát với nguồn độc lập; ghi bằng chứng và thời điểm.
3. **Phê duyệt mục đích sử dụng:** nguồn nào đủ cho mô tả, nguồn nào đủ cho thử nghiệm/dự báo; người có quyền quyết định.
4. **Theo dõi vận hành:** độ mới, tỷ lệ thiếu, số trùng, thay đổi schema, tỷ lệ match và các nhóm xuất hiện/biến mất.
5. **Cập nhật khi thay đổi:** sự kiện tracking đổi, kênh mới, chính sách consent mới, hệ thống ngừng lưu lịch sử; cập nhật coverage và các dashboard bị ảnh hưởng.
6. **Ngừng sử dụng:** đánh dấu nguồn cũ, ghi nguồn thay thế, lịch sử biến đổi và thời gian cần lưu để có thể tái lập kết quả.

Có thể dùng trạng thái `draft`, `unverified`, `confirmed`, `conditional`, `deprecated`; quy tắc thực tế do nhóm thống nhất. Điều quan trọng là **trạng thái phải gắn với bằng chứng và mục đích sử dụng**, không phải chỉ là một huy hiệu trang trí.

### Quyền riêng tư và giới hạn chia sẻ

Danh mục nguồn nên công khai **metadata đủ cho việc tìm kiếm và xin quyền**, nhưng không đưa dữ liệu cá nhân, khóa API, định danh bí mật hoặc đường dẫn truy cập nhạy cảm vào tài liệu học tập/báo cáo mở rộng. Người phân tích chỉ lấy các trường cần cho mục tiêu, tuân thủ chính sách lưu trữ, phân quyền và quy tắc chia sẻ của tổ chức.

Một nguồn có thông tin chi tiết chưa chắc được phép dùng cho mọi loại phân tích. **Có dữ liệu** và **được phép dùng dữ liệu** là hai điều kiện riêng; cả hai đều phải được ghi rõ trước khi bắt đầu.

## 11. Mẫu bàn giao danh mục nguồn và giới hạn đại diện

Trước khi phân tích, người phụ trách có thể chuẩn bị một bảng tổng hợp ngắn cho người ra quyết định:

| Câu hỏi | Nội dung cần bàn giao |
| --- | --- |
| **Quyết định** | Cần ra quyết định gì và tổng thể đối tượng nào sẽ chịu tác động? |
| **Danh sách nguồn** | `source_id`, owner, grain, độ mới, quyền, trạng thái kiểm chứng |
| **Vai trò nguồn** | Nguồn tạo tử số, mẫu số, chiều phân đoạn, dữ liệu đối soát |
| **Phạm vi quan sát** | Nhóm được bao phủ, nhóm bỏ sót, thời kỳ, loại consent/tracking |
| **Chất lượng và phép kiểm** | Null, trùng, khóa nối, đối soát, độ trễ, ngưỡng đã thống nhất |
| **Thiên lệch có thể có** | Lựa chọn mẫu, tự phản hồi, sống sót, thay đổi tracking, nhóm thiếu |
| **Mức độ suy rộng** | Kết luận áp dụng cho web, app, toàn nền tảng hay một cohort cụ thể |
| **Bằng chứng cần bổ sung** | Nguồn nào phải xác minh trước khi có KPI hoặc kiểm định đầy đủ |
| **Phương án khi thiếu dữ liệu** | Giới hạn câu hỏi, độ nhạy, sửa tracking hoặc thiết kế thu thập mới |
| **Người phê duyệt và ngày rà soát** | Owner của nguồn, owner KPI, ngày xác minh cuối và lịch cập nhật |

Một câu giới hạn phạm vi nên viết cụ thể, có tác dụng cho quyết định:

> “Kết quả 6,0% được tính trên **12.000 phiên web đủ điều kiện** trong kỳ giả định 01–28/10/2026. Dữ liệu chưa bao gồm kết quả chuyển đổi của **8.000 phiên app**; vì vậy không được gọi 6,0% là tỷ lệ toàn nền tảng. Cần đối soát nguồn app và khóa đặt thuê trước khi công bố KPI hợp nhất.”

Cách diễn đạt này giúp người nhận biết **con số đáng dùng ở đâu**, dữ liệu nào đang thiếu và **bước tiếp theo**.

### Checklist trước khi chấp nhận nguồn cho một phân tích

- [ ] Tổng thể đích, khung quan sát và đơn vị phân tích được viết rõ.
- [ ] Có danh sách đầy đủ nguồn chính và nguồn dùng để đối soát.
- [ ] Mỗi nguồn có owner, schema/grain, khoảng lịch sử, thời gian cập nhật và trạng thái xác nhận.
- [ ] Tử số, mẫu số và các điều kiện lọc cho KPI có thể truy vết tới nguồn.
- [ ] Khóa nối và quan hệ một-nhiều đã được thử bằng dữ liệu; có quy tắc chống nhân bản.
- [ ] Đã kiểm tra tỷ lệ thiếu, trùng, thay đổi tracking và độ trễ theo nhóm/thời kỳ.
- [ ] Đã đo hoặc nêu rõ **không thể đo coverage** do thiếu mẫu số độc lập.
- [ ] Kết luận nêu rõ những nhóm/kênh không được đại diện và điều kiện suy rộng.
- [ ] Dữ liệu được dùng đúng phạm vi quyền truy cập và mục đích được phép.
- [ ] Có chủ sở hữu và mốc rà soát lại khi nguồn, schema hoặc tổng thể thay đổi.

## 12. Tự thực hành

**Bài 1 — Nhận diện tổng thể:** Nhóm sản phẩm chỉ có dữ liệu của những đơn thuê đã xác nhận, muốn kết luận “mọi khách rời bỏ ở bước thanh toán”. Hãy nêu dữ liệu nào đang bị thiếu và vì sao nguồn đơn đã xác nhận không thể trả lời câu hỏi đó.

**Bài 2 — Coverage:** Số phiên web đủ điều kiện được đối soát là 12.000; số phiên toàn nền tảng là 20.000 trong cùng kỳ. Coverage theo phiên của web là bao nhiêu? Có thể dùng con số này làm coverage theo **người dùng** không?

**Bài 3 — KPI và suy rộng:** Web có 720 phiên chuyển đổi trên 12.000 phiên; app có 320 trên 8.000. Tính tỷ lệ web, app, hợp nhất và mức chênh khi dùng web thay cho hợp nhất. Cách đặt tên nào sẽ tránh gây hiểu nhầm?

**Bài 4 — Thiếu kết quả:** Biết 8.000 phiên app nhưng chưa có tử số của app. Nếu dùng hai kịch bản app 2% và 8%, khoảng tỷ lệ hợp nhất sẽ là bao nhiêu? Tại sao không gọi đó là khoảng tin cậy?

**Bài 5 — Câu hỏi phản biện:** Một mô hình dự báo báo cáo độ chính xác cao trên phiên web và được đề xuất dùng cho mọi khách app. Cần kiểm tra thêm những vấn đề gì trong danh mục trước khi ra quyết định?

### Gợi ý tự đối chiếu

1. **Bài 1:** Thiếu lượt vào phễu, bắt đầu thanh toán, thao tác thất bại và người bỏ dở. Nguồn chỉ có đơn đã xác nhận bị **survivorship bias** khi suy về người không hoàn tất.
2. **Bài 2:** \(12\,000/20\,000=60\%\) theo phiên; **không thể suy ra** coverage theo người dùng vì số phiên/người có thể khác nhau.
3. **Bài 3:** Web 6,0%, app 4,0%, hợp nhất 5,2%; web cao hơn **0,8 điểm phần trăm** (khoảng 15,38% tương đối so với 5,2%). Tên rõ: “tỷ lệ chuyển đổi phiên web” và “tỷ lệ chuyển đổi phiên toàn nền tảng đã đối soát”.
4. **Bài 4:** Từ 4,4% đến 6,8% với các điều kiện đã đặt. Đây là **kịch bản đầu vào** chưa được chứng minh, không phải khoảng xác suất từ một mô hình thống kê.
5. **Bài 5:** Kiểm tra khác biệt tổng thể train/triển khai, tính nhất quán biến và nhãn, tỷ lệ missing, độ dài lịch sử, sai số ngoài mẫu theo app/nhóm, dữ liệu có sẵn tại thời điểm dự báo, consent và quyền sử dụng.

## Ghi nhớ

- **Danh mục nguồn là bản đồ từ câu hỏi kinh doanh đến dữ liệu có thể kiểm chứng**, không đơn thuần là danh sách tên bảng.
- **Đúng công thức không đồng nghĩa đúng tổng thể.** Phải ghi đối tượng, grain, cửa sổ, nguồn và nhóm không được quan sát.
- **Coverage và representativeness không giống nhau.** Cỡ mẫu lớn không sửa được việc bỏ sót hẳn một nhóm.
- **Dữ liệu chưa được xác minh phải được gắn trạng thái phù hợp.** Nếu thiếu tử số/mẫu số quan trọng, đừng công bố một KPI hợp nhất như đã biết chắc.
- **Phân tích có căn cứ cần giới hạn rõ:** kết luận áp dụng cho nhóm nào, có thể sai ở đâu, bằng chứng nào cần bổ sung và bước quyết định tiếp theo là gì.

Đầu ra tốt của bước lập danh mục nguồn giúp người làm DATA_ANALYTICS biết **nguồn nào dùng được, dùng để trả lời câu hỏi nào, và chỗ nào phải dừng suy rộng**, trước khi chuyển sang EDA, kiểm định, phân khúc, dự báo hoặc thiết kế thử nghiệm.
