# Phân biệt dữ liệu bảng, chuỗi thời gian, văn bản và dữ liệu sự kiện

Trong **DATA_ANALYTICS**, người phân tích chuyển câu hỏi kinh doanh thành kế hoạch dữ liệu, phương pháp và đầu ra có căn cứ. Python hoặc R có thể giúp khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, nhưng **chọn đúng cách hiểu về dữ liệu** là bước cần thực hiện trước khi chọn thư viện hoặc thuật toán.

Trong chương **Nguồn dữ liệu**, bài này phân biệt bốn cách tổ chức thông tin thường gặp: **dữ liệu bảng (tabular data)**, **chuỗi thời gian (time series)**, **dữ liệu văn bản (text data)** và **dữ liệu sự kiện (event data)**. Một hệ thống kinh doanh có thể chứa cả bốn loại; chúng không nhất thiết là bốn định dạng tệp hay bốn kho lưu trữ tách biệt.

Ví dụ xuyên suốt là **một nền tảng cho thuê giả định**: người dùng tìm và xem tin, gửi yêu cầu liên hệ, để lại phản hồi, còn bộ phận vận hành theo dõi số yêu cầu mỗi ngày. Các tên bảng, mã sự kiện và con số trong bài là dữ liệu **minh họa**, không phải dữ liệu của một hệ thống thực tế.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Nhận diện **đơn vị của mỗi bản ghi** (*grain*) và cấu trúc của bốn loại dữ liệu.
2. Phân biệt **dấu thời gian của một sự kiện** với **một quan sát trong chuỗi thời gian đã tổng hợp**.
3. Giải thích vì sao một bảng SQL/CSV có thể lưu dữ liệu sự kiện, văn bản hoặc chuỗi thời gian mà vẫn có dạng hàng-cột.
4. Chọn phương pháp làm sạch, phân tích và trực quan hóa phù hợp với từng câu hỏi kinh doanh.
5. Chuyển dữ liệu thô thành bảng chỉ số, chuỗi thời gian hay đặc trưng văn bản mà **không đếm lặp, làm mất thứ tự hoặc rò rỉ thông tin tương lai**.
6. Ghi lại những giới hạn của nguồn dữ liệu trước khi đưa ra kết luận hoặc khuyến nghị.

## 2. Cùng ở dạng hàng-cột, vì sao lại khác nhau?

Trong thực hành, cần tách **cách lưu trữ** khỏi **ý nghĩa phân tích**:

- **Định dạng lưu trữ:** CSV, Excel, Parquet, bảng SQL, JSON, log ứng dụng, tệp văn bản... cho biết dữ liệu được mã hóa và truy cập thế nào.
- **Cấu trúc logic:** mỗi hàng đại diện cho một khách hàng, đơn hàng, sự kiện, tài liệu hay một ngày đo lường? Đây là câu hỏi về *grain*.
- **Bản chất thông tin:** có thứ tự thời gian cần bảo toàn, chuỗi hành động cần khôi phục, hay nội dung ngôn ngữ tự nhiên cần diễn giải?
- **Mục đích phân tích:** thống kê theo nhóm, đo xu hướng/dự báo, trích xuất chủ đề/cảm xúc, hay phân tích hành vi theo bước?

| Loại dữ liệu | Đơn vị điển hình | Đặc trưng nhận biết | Câu hỏi thường trả lời | Nguy cơ nổi bật |
| --- | --- | --- | --- | --- |
| **Bảng** | Một khách hàng, đơn, phiên, sản phẩm hoặc dòng chi tiết | Cột có kiểu dữ liệu/định nghĩa rõ; khóa và quan hệ giữa bảng | “Nhóm nào chuyển đổi tốt hơn?”, “Giá trị đơn trung bình bao nhiêu?” | Nối bảng làm nhân bản dòng, trộn lẫn grain, mẫu số sai |
| **Chuỗi thời gian** | Một chỉ số tại một mốc/khoảng thời gian; có thể theo từng nhóm | Có trục thời gian, tần suất, xu hướng/mùa vụ và phụ thuộc theo thời gian | “Yêu cầu tăng theo tuần không?”, “Dự báo nhu cầu tháng tới?” | Thiếu mốc thời gian, mùa vụ, nhìn thấy tương lai khi đánh giá mô hình |
| **Văn bản** | Một đánh giá, tin nhắn, phiếu hỗ trợ hoặc đoạn hội thoại | Nội dung ngôn ngữ tự nhiên, độ dài và cách biểu đạt biến đổi | “Khách phản ánh vấn đề gì?”, “Chủ đề phàn nàn nổi bật?” | Sai ngữ cảnh, ngôn ngữ, nhãn, thông tin nhạy cảm |
| **Sự kiện** | Một hành động hay thay đổi trạng thái tại thời điểm cụ thể | Tên sự kiện, thời điểm, chủ thể, đối tượng, thuộc tính và khóa khử trùng lặp | “Người dùng đi qua funnel thế nào?”, “Bước nào thất bại?” | Event mất/ghi đôi, sai thứ tự, định nghĩa tracking thay đổi |

**Điểm mấu chốt:** một bảng `events` có thể là **dữ liệu sự kiện** mặc dù được lưu bằng SQL; một CSV có các cột `date` và `daily_requests` có thể là **chuỗi thời gian**; một bảng `reviews` chứa cột `comment` vừa có dữ liệu bảng vừa có **nội dung văn bản**. Cần chọn cách phân tích theo **ý nghĩa và đơn vị quan sát**, không chỉ theo phần mở rộng tệp.

## 3. Dữ liệu bảng (tabular data): thuộc tính của các thực thể

### 3.1. Cấu trúc và grain

Dữ liệu bảng thường được biểu diễn bằng **hàng và cột**. Mỗi cột có định nghĩa, kiểu và quy tắc hợp lệ; mỗi hàng phải đại diện cho **một loại đơn vị đã xác định**.

Ví dụ bảng `rental_requests`, với **một hàng cho một yêu cầu liên hệ**:

| request_id | user_id | listing_id | created_at_utc | status | channel |
| --- | --- | --- | --- | --- | --- |
| r001 | u01 | l10 | 2026-11-03 09:05 | submitted | organic |
| r002 | u02 | l21 | 2026-11-03 10:10 | cancelled | paid |
| r003 | u01 | l22 | 2026-11-04 08:30 | submitted | organic |

Từ bảng này có thể đếm **3 yêu cầu** nhưng chỉ có **2 người dùng duy nhất**. Nếu câu hỏi là “có bao nhiêu người gửi yêu cầu?”, dùng `COUNT(DISTINCT user_id)` hoặc cách tương đương; đếm số dòng sẽ trả lời một câu hỏi khác.

**Khóa và quan hệ:**

- `request_id` là khóa định danh yêu cầu (giả định duy nhất).
- `user_id` có thể lặp vì một người gửi nhiều yêu cầu.
- `listing_id` liên kết yêu cầu đến tin cho thuê; một tin có thể nhận nhiều yêu cầu.
- `created_at_utc` là thuộc tính thời gian của bản ghi, **chưa khiến bảng tự động trở thành một chuỗi thời gian đã tổng hợp**.
- `status` chỉ có thể dùng để phân tích “thành công” khi ý nghĩa các trạng thái đã được thống nhất với nghiệp vụ.

Trong mô hình quan hệ, bảng `users` (một hàng/người dùng), `listings` (một hàng/tin), `rental_requests` (một hàng/yêu cầu) có **grain khác nhau**. Nối chúng giúp phân tích theo nhóm người dùng hoặc đặc điểm tin, nhưng nối thêm bảng có nhiều dòng trên một yêu cầu có thể làm số hàng và tổng số tiền tăng giả tạo.

### 3.2. Thao tác và phương pháp phù hợp

- **Kiểm tra schema:** kiểu dữ liệu, miền giá trị, bản ghi thiếu, khóa trùng, tính hợp lệ của quan hệ.
- **Thống kê mô tả:** đếm, tổng, trung bình, trung vị, phân vị, tỷ lệ, phân bố.
- **Phân khúc:** theo kênh, nền tảng, loại tin, khu vực; luôn trình bày mẫu số và số bản ghi từng nhóm.
- **Phân tích quan hệ hoặc mô hình:** hồi quy, phân loại, ước lượng chênh lệch; xác định đơn vị độc lập và giả định trước khi kiểm định.
- **So sánh thử nghiệm:** xây bảng phân tích một hàng trên mỗi **đơn vị ngẫu nhiên hóa** hoặc đơn vị phân tích đã định nghĩa; không coi các sự kiện lặp từ một người là những người độc lập.

Ví dụ: nếu muốn tìm kênh có tỷ lệ chuyển đổi theo **người dùng**, cần một tập gồm các người dùng đủ điều kiện và cờ “có ít nhất một yêu cầu hợp lệ trong cửa sổ đo”, không chỉ lấy bảng yêu cầu, bởi bảng yêu cầu **bỏ qua người chưa chuyển đổi**.

## 4. Chuỗi thời gian (time series): quan sát có thứ tự theo thời gian

### 4.1. Thời điểm, khoảng thời gian và tần suất

Chuỗi thời gian là các quan sát được **gắn với thời điểm hoặc khoảng thời gian** và có thứ tự thời gian quan trọng đối với ý nghĩa phân tích. Thường gặp các chuỗi đo theo phút, giờ, ngày, tuần hoặc tháng; chuỗi cũng có thể ghi ở khoảng cách **không đều**.

Ví dụ bảng chỉ số `daily_kpis` được **tổng hợp từ một nguồn lớn hơn** (độc lập với tập sự kiện nhỏ sẽ dùng ở mục 6):

| date (UTC) | valid_sessions | converted_sessions | conversion_rate |
| --- | ---: | ---: | ---: |
| 2026-11-01 | 1.000 | 40 | 4,00% |
| 2026-11-02 | 1.200 | 60 | 5,00% |
| 2026-11-03 | 900 | 45 | 5,00% |

**Một dòng = một ngày**, không phải một phiên. Tỷ lệ chuyển đổi ngày 02-11 là `60 / 1.200 = 5%`. Nếu cần tính tỷ lệ gộp ba ngày, phải cộng **tử số và mẫu số**: `(40 + 60 + 45) / (1.000 + 1.200 + 900) = 145 / 3.100 ≈ 4,68%`. Không lấy trung bình đơn giản ba tỷ lệ ngày nếu lưu lượng khác nhau.

Trong chuỗi thời gian cần phân biệt:

- **Thời điểm sự kiện (event time):** lúc hành động thực sự xảy ra.
- **Thời điểm nạp (ingestion time):** lúc hệ thống ghi nhận hoặc đưa bản ghi vào kho; có thể muộn hơn event time.
- **Mốc chốt dữ liệu (as-of / watermark):** khi một khoảng thời gian được coi là đủ dữ liệu theo quy tắc nghiệp vụ.
- **Tần suất (frequency):** ví dụ mỗi ngày; đây là điều kiện quan trọng để so sánh, tạo độ trễ và dự báo.
- **Múi giờ và lịch kinh doanh:** ngày theo UTC có thể khác ngày theo giờ địa phương; tuần bắt đầu thứ Hai hay Chủ nhật cũng làm thay đổi nhóm.

**Ngày không có bản ghi** không tự động tương đương “0 phiên” hoặc “0 chuyển đổi”. Có thể đó là ngày thật sự không có hoạt động, ngày pipeline lỗi hoặc ngày chưa nạp xong; phải kiểm tra lịch và nguồn trước khi điền giá trị. Chuỗi thời gian của tỷ lệ còn cần lưu cả tử số và mẫu số để biết độ tin cậy và tính lại khi nhóm kỳ.

### 4.2. Câu hỏi và phương pháp

Phân tích chuỗi thời gian phù hợp với **xu hướng**, **mùa vụ**, **thay đổi mức nền**, **độ trễ**, **phát hiện bất thường** và **dự báo**. Có thể bắt đầu bằng đường xu hướng theo ngày, trung bình trượt có giải thích cửa sổ, so sánh cùng thứ trong tuần, rồi xem các phương pháp dự báo từ baseline mùa vụ đến mô hình thống kê hoặc máy học khi dữ liệu cho phép.

Khi dự báo nhu cầu trong tuần tới, không xáo trộn các ngày quá khứ và tương lai vào hai tập ngẫu nhiên rồi báo độ chính xác như trong sản phẩm thực tế. Hãy **huấn luyện ở quá khứ, kiểm tra trên giai đoạn xảy ra sau**, dùng các biến thật sự đã có tại thời điểm phát dự báo, và so sánh với baseline đơn giản như giá trị tuần trước hoặc mức trung bình cùng thứ.

Nếu có nhiều chuỗi theo `city_id` hoặc `channel`, dữ liệu có thể thành **panel time series** (mỗi ngày × nhóm). Khi đó phải giữ khóa nhóm và chú ý số lượng nhóm, ngày thiếu và việc thay đổi cơ cấu nhóm.

## 5. Dữ liệu văn bản (text data): nội dung ngôn ngữ tự nhiên

### 5.1. Vì sao không thể coi văn bản như một con số?

Một đánh giá của khách hàng có thể chứa nhiều ý, phủ định, tiếng lóng, từ viết tắt và thông tin cá nhân. Một cột ký tự trong bảng chỉ lưu văn bản **nhưng không diễn giải tự động được ngữ nghĩa**.

Ví dụ hai phản hồi giả định:

| feedback_id | user_id | created_at_utc | text |
| --- | --- | --- | --- |
| f01 | u01 | 2026-11-03 11:00 | “Tìm được phòng phù hợp, nhưng gửi yêu cầu bị lỗi hai lần.” |
| f02 | u02 | 2026-11-04 14:30 | “Giá hiển thị chưa rõ đã gồm các khoản phí chưa.” |

Phản hồi `f01` đồng thời chứa **trải nghiệm tìm kiếm tích cực** và **lỗi gửi yêu cầu**. Nếu gán duy nhất một nhãn “tích cực” hoặc “tiêu cực”, có thể đánh mất thông tin cần cho đội sản phẩm. Từ “không lỗi” cũng không đồng nghĩa “lỗi” dù chứa chung từ khóa.

Dữ liệu văn bản có thể xuất hiện trong đánh giá, khảo sát, ticket hỗ trợ, email hoặc tin nhắn. Mỗi mẫu cần các thuộc tính hỗ trợ diễn giải: **nguồn, thời điểm, ngôn ngữ, chủ thể (nếu được phép), nhãn và ngữ cảnh cần thiết**. Văn bản tiếng Việt còn có dấu, khoảng trắng, từ ghép và khác biệt phương ngữ; phân đoạn từ và chuẩn hóa cần phù hợp bài toán.

### 5.2. Những bước phân tích thường gặp

1. **Xác định nhiệm vụ:** phân loại ý định liên hệ hỗ trợ, tìm chủ đề lỗi, trích xuất trường thông tin hay tóm tắt phản hồi?
2. **Kiểm tra nguồn và quyền sử dụng:** thu thập đúng mục đích, giới hạn truy cập, xóa/che thông tin cá nhân khi cần thiết; tránh công bố nguyên văn nội dung nhạy cảm.
3. **Làm sạch có kiểm soát:** xử lý mã hóa, ký tự đặc biệt, HTML, trùng lặp; giữ các từ phủ định và dấu câu nếu chúng mang ý nghĩa.
4. **Tạo mẫu gán nhãn:** định nghĩa nhãn nhất quán, nhờ người kiểm tra độ đồng thuận; đánh giá chênh lệch giữa các nhóm/nguồn và chất lượng nhãn.
5. **Phân tích:** thống kê từ/cụm từ, mô hình chủ đề, phân loại văn bản, embedding hoặc tìm kiếm ngữ nghĩa khi phù hợp.
6. **Kiểm tra kết quả:** đọc mẫu lỗi, kiểm tra precision/recall/F1 hoặc chất lượng tóm tắt theo tiêu chí nhiệm vụ; báo sự không chắc chắn, trường hợp đa nghĩa và nhóm ít dữ liệu.

Ví dụ, **20% ticket được phân loại là vấn đề thanh toán** là tỷ lệ **trong các ticket được phân loại**, không mặc nhiên là 20% toàn bộ khách hàng gặp vấn đề. Người gửi ticket có thể chỉ là một nhóm nhỏ và không đại diện. Những mẫu trích dẫn cần được ẩn danh hợp lý để không vô tình lộ thông tin khách hàng.

### 5.3. Đầu ra phù hợp

Đầu ra có thể là **tỷ lệ chủ đề theo tuần**, bảng lỗi thường gặp có ví dụ đã xử lý thông tin nhạy cảm, danh sách trường hợp cần người kiểm tra, hay một **cột nhãn** để ghép với các chỉ số định lượng. Các nhãn sinh bởi mô hình vẫn là **ước lượng**, phải đánh giá độ chính xác trước khi xem chúng là sự thật.

## 6. Dữ liệu sự kiện (event data): điều gì đã xảy ra và theo thứ tự nào?

### 6.1. Đặc điểm của nhật ký hành động

Dữ liệu sự kiện ghi lại **một hành động hoặc một thay đổi trạng thái** tại một thời điểm. Mỗi dòng thường có:

- `event_id`: định danh của bản ghi sự kiện để nhận biết bản ghi được gửi lại.
- `event_name`: tên hành động có định nghĩa rõ (ví dụ `listing_viewed`, `contact_submitted`).
- `event_time_utc`: thời gian hành động xảy ra, tách khỏi thời gian dữ liệu được nạp.
- `user_id`, `session_id`, `listing_id`: khóa để tái dựng hành trình theo đúng chủ thể, phiên hay đối tượng.
- `properties`: các thuộc tính có thể khác nhau theo loại sự kiện, ví dụ phiên bản ứng dụng, mã lỗi, vị trí nút.
- `schema_version`: phiên bản quy ước tracking để xác định sự kiện nào có thể so sánh.

Ví dụ **7 sự kiện giả định** của hai phiên `sA` và `sB` trong ngày 03-11-2026 (UTC):

| event_id | session_id | event_time_utc | event_name |
| --- | --- | --- | --- |
| ev01 | sA | 09:00 | search_submitted |
| ev02 | sA | 09:01 | listing_viewed |
| ev03 | sA | 09:05 | contact_submitted |
| ev04 | sB | 09:04 | search_submitted |
| ev05 | sB | 09:05 | listing_viewed |
| ev06 | sB | 09:06 | contact_started |
| ev07 | sB | 09:07 | contact_failed |

Từ bảng này ta thấy `sA` đã có hành động gửi liên hệ thành công; `sB` mới bắt đầu và thất bại. Nếu **giả định cả hai phiên đều hợp lệ và có đủ tracking**, tỷ lệ phiên chuyển đổi là **1/2 = 50%**. Đây là ví dụ cực nhỏ để kiểm tra **logic**, tuyệt đối không dùng 50% làm nhận định về toàn bộ sản phẩm.

Khác với một bảng snapshot chỉ ghi trạng thái hiện tại, event log có thể lưu **lịch sử diễn tiến**. Tuy nhiên, tên event không luôn đảm bảo trạng thái cuối: một `contact_submitted` có thể được ghi trước khi backend từ chối, hoặc event bị gửi hai lần. Muốn đo “yêu cầu hợp lệ”, cần xác nhận quy tắc nghiệp vụ hoặc đối soát với bảng giao dịch nguồn tin cậy.

### 6.2. Khôi phục chuỗi và tránh sai lệch

Để phân tích phễu (*funnel*), phải định nghĩa rõ:

- **Đối tượng theo dõi:** phiên hay người dùng? Một người có nhiều phiên sẽ làm mẫu số khác nhau.
- **Đường đi:** các bước `search_submitted → listing_viewed → contact_started → contact_submitted` cần xảy ra theo thứ tự, hay chỉ yêu cầu mỗi bước đã từng xảy ra?
- **Cửa sổ:** các bước có phải diễn ra trong cùng một phiên, trong 24 giờ hay trong 7 ngày?
- **Thành công và lỗi:** `contact_started` không phải `contact_submitted`; sự kiện gửi thành công cần được kiểm chứng.
- **Trùng lặp và thiếu event:** khử trùng lặp bằng `event_id` giúp xử lý gửi lại cùng ID, nhưng không phát hiện được mọi trường hợp **hai event khác ID biểu diễn cùng một thao tác**.
- **Thứ tự đáng tin cậy:** event có thể đến trễ hoặc không theo thứ tự; thứ tự theo event time chỉ đúng nếu đồng hồ phía phát sự kiện đủ tin cậy. Event cùng timestamp có thể cần sequence hoặc tiêu chí sắp xếp khác.

Một kiểu tính sai phổ biến là lấy **tổng số event `contact_submitted` chia cho tổng số event `search_submitted`** rồi gọi đó là “tỷ lệ chuyển đổi người dùng”. Một người có thể tìm kiếm nhiều lần, gửi nhiều yêu cầu hoặc không ghi được event tìm kiếm. Cách tính phải đi từ **định nghĩa người/phiên và cửa sổ hợp lệ**, không đi từ tỷ số các event đếm thô.

Event data rất hữu ích cho **phân tích funnel, hành trình người dùng, retention, phân tích thứ tự và lỗi ở các bước**, nhưng chất lượng tracking quyết định mức độ đáng tin của câu trả lời.

## 7. Bốn loại dữ liệu có thể chuyển hóa và kết hợp

Các loại dữ liệu trên có thể được dùng cùng nhau để trả lời một câu hỏi mà một nguồn riêng lẻ không trả lời đủ.

~~~mermaid
flowchart LR
    E[Event log: từng hành động] --> S[Bảng cấp phiên / người dùng]
    E --> T[Chuỗi thời gian: KPI theo ngày]
    F[Văn bản: phản hồi hỗ trợ] --> L[Bảng nhãn / chủ đề]
    S --> A[Phân khúc và kiểm định]
    T --> B[Xu hướng và dự báo]
    L --> A
    S --> C[Báo cáo quyết định]
    B --> C
    A --> C
~~~

Ví dụ với câu hỏi: **“Vì sao tỷ lệ phiên gửi yêu cầu liên hệ giảm trong tuần này?”**

1. **Bảng phiên** xác định mẫu số là mọi phiên hợp lệ và gắn các thuộc tính như kênh, nền tảng, nhóm người dùng.
2. **Event log** xác định phiên nào đi đến bước gửi thành công; có thể đối soát với bảng giao dịch và xem điểm thất bại.
3. **Chuỗi thời gian** mô tả tỷ lệ theo ngày, phát hiện ngày bất thường, so sánh cùng thứ tuần trước và kiểm tra dữ liệu bị nạp trễ.
4. **Văn bản** từ ticket/hộp phản hồi giúp hình thành giả thuyết về lỗi, mức phí hay khó khăn giao diện.
5. **Phân tích tổng hợp** xem chênh lệch có tập trung tại một nền tảng/phiên bản không, đồng thời báo giới hạn đo lường và mức bất định. **Không suy ra nguyên nhân chỉ từ diễn biến trước–sau hoặc từ một số phản hồi.**

### 7.1. Tạo bảng phiên và chuỗi ngày từ event bằng Python

Đoạn mã sau dùng đúng **7 sự kiện giả định ở mục 6**; mục tiêu là minh họa chuyển đổi **event → bảng cấp phiên → chỉ số ngày**. Giả định trong ví dụ: tất cả phiên hợp lệ đều có ít nhất một event ghi nhận, đồng hồ và event tracking đầy đủ, và `contact_submitted` đã được xác nhận là sự kiện thành công. Những giả định này **phải kiểm tra** khi dùng dữ liệu thật.

~~~python
import pandas as pd

events = pd.DataFrame(
    [
        ("ev01", "sA", "2026-11-03T09:00:00Z", "search_submitted"),
        ("ev02", "sA", "2026-11-03T09:01:00Z", "listing_viewed"),
        ("ev03", "sA", "2026-11-03T09:05:00Z", "contact_submitted"),
        ("ev04", "sB", "2026-11-03T09:04:00Z", "search_submitted"),
        ("ev05", "sB", "2026-11-03T09:05:00Z", "listing_viewed"),
        ("ev06", "sB", "2026-11-03T09:06:00Z", "contact_started"),
        ("ev07", "sB", "2026-11-03T09:07:00Z", "contact_failed"),
    ],
    columns=["event_id", "session_id", "event_time_utc", "event_name"],
)

events["event_time_utc"] = pd.to_datetime(
    events["event_time_utc"], utc=True
)

# Loại bản sao có cùng event_id. Không đồng nghĩa đã loại được
# mọi hành động bị ghi hai lần với hai ID khác nhau.
events = events.sort_values(
    ["event_time_utc", "event_id"]
).drop_duplicates("event_id")

# Một dòng trên mỗi session_id: mẫu số là số phiên, không phải số event.
sessions = (
    events.assign(
        is_converted=events["event_name"].eq("contact_submitted")
    )
    .groupby("session_id", as_index=False)
    .agg(
        session_start=("event_time_utc", "min"),
        converted=("is_converted", "max"),
    )
)

# Một dòng trên mỗi ngày UTC, gán phiên vào ngày bắt đầu phiên.
daily = (
    sessions.assign(day=sessions["session_start"].dt.floor("D"))
    .groupby("day", as_index=False)
    .agg(
        valid_sessions=("session_id", "nunique"),
        converted_sessions=("converted", "sum"),
    )
)
daily["conversion_rate"] = (
    daily["converted_sessions"] / daily["valid_sessions"]
)

assert len(sessions) == 2
assert int(sessions["converted"].sum()) == 1
assert daily["conversion_rate"].iloc[0] == 0.5
print(daily.to_string(index=False))
# Ngày 2026-11-03 UTC: 2 phiên, 1 phiên chuyển đổi, tỷ lệ 50%.
~~~

**Giới hạn khi áp dụng:** nếu phiên không phát event hoặc tracking bị thiếu, không thể lấy `events` làm nguồn mẫu số đầy đủ. Khi đó phải bắt đầu bằng **bảng phiên hợp lệ đáng tin cậy**, rồi nối các event đã xác minh vào bảng phiên theo quan hệ một-nhiều, tạo cờ chuyển đổi, sau đó mới tính KPI. Nếu phiên bắt đầu trước nửa đêm nhưng chuyển đổi sau nửa đêm, quy tắc gán theo **ngày bắt đầu phiên** trong mã trên cần được công bố để tránh hiểu nhầm.

### 7.2. Cùng một phản hồi văn bản cũng có thể thành biến trong bảng

Giả sử các phản hồi đã được đánh giá/gán nhãn với cơ chế kiểm soát chất lượng:

| feedback_id | text (rút gọn) | issue_label |
| --- | --- | --- |
| f01 | “Gửi yêu cầu bị lỗi hai lần.” | contact_error |
| f02 | “Giá chưa rõ gồm phí chưa.” | unclear_fee |

Khi đó `issue_label` là một **biến phân loại trong bảng phân tích** và có thể tổng hợp số ticket theo ngày. Nhưng bản ghi gốc vẫn là **văn bản**, còn nhãn là **kết quả xử lý hoặc ước lượng**. Phải giữ cách truy vết nhãn về nguồn (trong phạm vi quyền truy cập hợp lệ) và kiểm tra độ chính xác trước khi nối nó vào một kết luận về toàn bộ người dùng.

## 8. Chọn nguồn và phương pháp theo câu hỏi kinh doanh

| Câu hỏi | Dữ liệu chính | Dữ liệu hỗ trợ | Phương pháp, đầu ra gợi ý |
| --- | --- | --- | --- |
| “Nhóm khách nào gửi yêu cầu nhiều hơn?” | Bảng người dùng + phiên/yêu cầu ở đúng grain | Kênh thu hút, thuộc tính tin | Thống kê phân khúc, tỷ lệ theo nhóm, kiểm định/chênh lệch với giả định phù hợp |
| “Nhu cầu thuê biến động thế nào và tuần sau ra sao?” | Chuỗi thời gian số yêu cầu hợp lệ, số phiên theo ngày/tuần | Lịch, ngày lễ, chiến dịch được biết trước | Đồ thị xu hướng/mùa vụ, baseline, backtesting theo thời gian, khoảng dự báo |
| “Khách phàn nàn về chủ đề nào?” | Nội dung ticket/khảo sát | Thời điểm, kênh, danh mục đã xác minh | Gán nhãn chủ đề, đọc mẫu lỗi, thống kê nhóm; lưu ý thiên lệch người gửi phản hồi |
| “Người dùng rời bỏ funnel ở bước nào?” | Event log có khóa phiên/người dùng và timestamp | Bảng phiên, giao dịch đối soát | Funnel có thứ tự và cửa sổ, tỷ lệ rơi theo bước, phân tích lỗi |
| “Thiết kế mới có gây tăng chuyển đổi không?” | Dữ liệu phân nhóm thử nghiệm + KPI ở đúng đơn vị ngẫu nhiên hóa | Event/phiên, các chỉ số bảo vệ | Phân tích A/B test hợp lệ hoặc thiết kế nhân quả phù hợp; báo hiệu ứng, bất định và giả định |

Trong câu hỏi cuối, **loại dữ liệu không quyết định có suy ra được nhân quả hay không**. Một bảng cực lớn vẫn có thể chỉ là dữ liệu quan sát; một thử nghiệm ngẫu nhiên đúng thiết kế cùng công cụ đo tin cậy mới hỗ trợ suy luận về tác động trong phạm vi nghiên cứu.

## 9. Những lỗi chất lượng dữ liệu khác nhau theo loại

| Loại | Lỗi thường gặp | Kiểm tra hoặc cách xử lý |
| --- | --- | --- |
| Bảng | Trùng khóa chính, sai kiểu, thiếu khóa ngoại, nối một-nhiều làm phình dữ liệu | Kiểm tra grain, uniqueness, null, miền giá trị, cardinality và tổng trước/sau join |
| Chuỗi thời gian | Thiếu ngày, trộn múi giờ, dữ liệu đến trễ, thay đổi cách đo, lấy trung bình tỷ lệ sai trọng số | Lập lịch đầy đủ, phân biệt missing với zero, đối soát watermark, tổng hợp tử/mẫu rồi mới tính tỷ lệ |
| Văn bản | Lỗi mã hóa, trùng thông điệp, thiếu ngữ cảnh, nhãn bất nhất, chứa thông tin cá nhân | Kiểm tra Unicode/ngôn ngữ, quy tắc gán nhãn, lấy mẫu review, bảo vệ dữ liệu |
| Sự kiện | Gửi trùng, mất event, sai thứ tự, đổi schema, event thành công không phản ánh trạng thái backend | Xác minh event_id, event time/ingestion time, schema version, đối soát giao dịch, kiểm tra theo phiên bản |

**Lưu ý về dữ liệu thiếu:** thiếu `event_id`, thiếu một ngày KPI và ô trống trong phản hồi văn bản có **ý nghĩa rất khác nhau**. Không thể mặc định “điền 0” cho mọi trường; phải xác định dữ liệu thiếu phản ánh **không phát sinh hành vi** hay **không quan sát được hành vi**.

Khi kết hợp nguồn, ghi lại:

1. **Nguồn gốc (lineage):** chỉ số được tính từ bảng/sự kiện/tài liệu nào, phiên bản quy tắc nào.
2. **Đơn vị và cửa sổ:** phiên, người dùng, yêu cầu, ngày; mốc đầu-cuối, múi giờ, thời điểm chốt.
3. **Chất lượng:** quy tắc khử trùng lặp, tỷ lệ thiếu, cách xử lý cập nhật muộn.
4. **Quyền và bảo mật:** những dữ liệu văn bản hay event có thể chứa định danh hoặc thông tin nhạy cảm; chỉ cấp quyền và lưu trữ theo mục đích hợp lệ.
5. **Giới hạn suy luận:** mẫu quan sát được có đại diện không, dữ liệu có đủ để kiểm định, dự báo hay đánh giá nhân quả không.

## 10. Tránh rò rỉ thông tin khi chuyển dữ liệu thành đặc trưng

Một bảng dùng cho mô hình thường kết hợp các đặc trưng tính từ **event, text và chuỗi thời gian**. Chuyển đổi này có thể làm lộ thông tin xảy ra **sau thời điểm cần dự đoán**.

Ví dụ, muốn dự đoán **tại thời điểm người dùng vừa tạo yêu cầu** liệu yêu cầu có bị hủy trong 7 ngày tới:

- Có thể dùng thuộc tính đã biết **tại thời điểm tạo**: loại thiết bị, kênh, số lần xem tin trước đó, lịch sử hợp lệ trước thời điểm dự báo.
- Không được dùng `cancelled_at`, trạng thái hủy cuối kỳ, nội dung ticket được gửi **sau khi hủy** hay tổng số event trong 7 ngày tương lai làm đặc trưng đầu vào.
- Khi tạo chuỗi lịch sử cho từng người dùng, phải cắt ở đúng thời điểm dự báo (*point-in-time correctness*); khi kiểm tra mô hình, nên tách theo thời gian hoặc theo người dùng sao cho phản ánh tình huống triển khai thực tế.

Một mô hình có điểm kiểm tra rất cao vẫn có thể vô dụng nếu đặc trưng đang “nhìn thấy tương lai”. Vì vậy **cấu trúc dữ liệu và dòng thời gian của thông tin** quan trọng không kém việc chọn thuật toán.

## 11. Tình huống thực hành: lập kế hoạch cho một câu hỏi

Nhóm sản phẩm giả định đặt câu hỏi: **“Tỷ lệ phiên gửi yêu cầu liên hệ hợp lệ giảm sau lần phát hành gần đây. Chúng ta nên điều tra điều gì trước?”**

Một kế hoạch phân tích có thể triển khai theo các bước:

| Bước | Công việc | Nguồn dữ liệu | Đầu ra |
| --- | --- | --- | --- |
| **1. Chốt KPI** | Quy định phiên hợp lệ, event/giao dịch chuyển đổi, múi giờ, thời kỳ trước–sau, loại trừ bot | Bảng phiên, từ điển sự kiện, trạng thái yêu cầu | Định nghĩa tử/mẫu được xác nhận |
| **2. Kiểm tra tracking** | So sánh số event và giao dịch theo ngày, nền tảng, phiên bản, kiểm tra dữ liệu đến trễ | Event + giao dịch + phiên | Log dữ liệu thiếu/trùng và mốc đủ dữ liệu |
| **3. Mô tả biến động** | Tổng hợp tỷ lệ từ tử số/mẫu số theo ngày và từng nhóm | Bảng phiên được ghép chuyển đổi → chuỗi thời gian | Biểu đồ với mẫu số và bảng phân khúc |
| **4. Tìm điểm lỗi** | Dựng funnel đúng thứ tự, kiểm tra `contact_failed` và các bước rơi | Event theo phiên | Bảng tỷ lệ qua từng bước |
| **5. Bổ sung bối cảnh** | Xem chủ đề ticket liên quan trong cùng khoảng thời gian | Văn bản phản hồi | Tóm tắt vấn đề, số phản hồi và giới hạn đại diện |
| **6. Đề xuất** | Phân biệt lỗi đo lường, nhóm bị ảnh hưởng và giả thuyết có bằng chứng | Tổng hợp các nguồn đã kiểm tra | Memo nêu phát hiện, bất định, bước điều tra/A/B tiếp theo |

Một báo cáo tốt có thể phát biểu: *“Tỷ lệ quan sát giảm chủ yếu ở phiên bản X, trùng giai đoạn tracking `contact_submitted` có dấu hiệu thiếu so với bảng giao dịch. Cần khắc phục hoặc xác minh tracking trước khi kết luận sản phẩm làm giảm tỷ lệ.”* Đây là **mẫu câu tình huống**, không phải phát hiện thật. Tránh quy kết nguyên nhân chỉ vì thời điểm trùng nhau.

## 12. Bài tập vận dụng

Hãy tự trả lời trước khi xem phần gợi ý. Mọi tình huống và số liệu bên dưới đều giả định.

### Bài 1 — Nhận diện loại dữ liệu và grain

Bạn nhận được bốn tập sau:

1. Tập A: mỗi hàng là một người dùng, có `user_id`, `registered_at`, `acquisition_channel`.
2. Tập B: mỗi hàng là một ngày, có `date`, `count_requests`, `valid_sessions`.
3. Tập C: mỗi hàng là một tin nhắn hỗ trợ có trường `body` chứa tiếng Việt tự do.
4. Tập D: mỗi hàng có `event_id`, `event_name`, `event_time`, `session_id`.

Hãy nêu loại dữ liệu phù hợp nhất cho mục tiêu của từng tập, grain và một nguy cơ chất lượng riêng. Tập nào có thể **vừa là bảng về cách lưu vừa là loại dữ liệu khác về ý nghĩa**?

### Bài 2 — Tính tỷ lệ gộp đúng

Theo ba ngày trong mục 4, tính **tổng phiên**, **tổng phiên chuyển đổi** và **tỷ lệ ba ngày gộp**. So sánh với trung bình số học của 4%, 5%, 5%. Cách nào đúng nếu chỉ số là “tỷ lệ phiên chuyển đổi của cả ba ngày”?

### Bài 3 — Đếm đúng trên event log

Trong 7 sự kiện ở mục 6, có bao nhiêu **phiên có gửi liên hệ thành công** và bao nhiêu **phiên có ít nhất một sự kiện bắt đầu gửi**? Hai con số khác nhau nói lên điều gì? Có đủ căn cứ kết luận tính năng lỗi trên 50% toàn bộ người dùng của sản phẩm không?

### Bài 4 — Chọn phương pháp và giới hạn

Một quản lý hỏi: “Các phản hồi chê phí cao tăng mạnh gần đây, vậy tăng phí đã làm khách ngừng chuyển đổi phải không?” Hãy đề xuất **ít nhất ba nguồn dữ liệu** và mô tả một thứ mà mỗi nguồn kiểm chứng được. Phân biệt điều có thể **mô tả** với điều cần thiết kế đánh giá **nhân quả**.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** A là bảng thực thể ở grain người dùng; nguy cơ trùng `user_id`. B là chuỗi thời gian tổng hợp theo ngày; nguy cơ ngày thiếu hoặc tỷ lệ tổng hợp sai. C chứa văn bản trong một bảng tin nhắn; nguy cơ mất ngữ cảnh hoặc lộ dữ liệu cá nhân. D là event log được lưu dạng bảng; nguy cơ event mất/ghi trùng hoặc sai thứ tự. C và D đặc biệt minh họa rằng định dạng hàng-cột không quyết định bản chất phân tích; B cũng có thể lưu trong CSV/SQL.

**Bài 2:** Tổng phiên `1.000 + 1.200 + 900 = 3.100`; tổng phiên chuyển đổi `40 + 60 + 45 = 145`. Tỷ lệ gộp là `145 / 3.100 × 100% ≈ 4,68%`; trung bình các tỷ lệ ngày là `(4% + 5% + 5%)/3 ≈ 4,67%`. Kết quả gần nhau tình cờ; KPI theo **toàn bộ phiên** phải lấy tổng tử/tổng mẫu, vì ba ngày có mẫu số khác nhau.

**Bài 3:** Một phiên gửi liên hệ thành công (`sA`); một phiên có sự kiện `contact_started` (`sB`). `sA` không có event bắt đầu trong mẫu, nên dữ liệu cũng có thể gợi ý thiếu tracking bước bắt đầu. Không thể suy rộng tỷ lệ lỗi cho toàn bộ người dùng từ hai phiên minh họa, và cũng chưa biết sự kiện `contact_failed` thể hiện một lần thử hay một phiên không bao giờ thành công.

**Bài 4:** Dùng văn bản/ticket để xác định các chủ đề phàn nàn; chuỗi thời gian để xem thay đổi tỷ lệ và độ phủ theo ngày; bảng phiên/giao dịch để tính KPI với tử/mẫu đúng và theo phân khúc; event để kiểm tra lỗi funnel. Các nguồn này giúp **mô tả và đưa giả thuyết**. Muốn nói tăng phí *gây ra* giảm chuyển đổi cần một thử nghiệm hoặc thiết kế nhân quả phù hợp, kiểm tra các biến đồng thời và giả định.

</details>

## 13. Checklist khi nhận một nguồn dữ liệu mới

- [ ] Xác định **mỗi hàng là một cái gì**, khóa định danh, kiểu dữ liệu và phạm vi quan sát.
- [ ] Phân biệt dữ liệu **đang lưu ở đâu** với dữ liệu **mang ý nghĩa bảng, chuỗi thời gian, văn bản hay sự kiện**.
- [ ] Với dữ liệu thời gian, làm rõ **event time, ingestion time, múi giờ, tần suất và ngày thiếu**.
- [ ] Với dữ liệu sự kiện, kiểm tra **tên event, schema version, ID, thứ tự, trùng lặp và khả năng đối soát**.
- [ ] Với văn bản, kiểm tra **ngôn ngữ, chất lượng nhãn, ngữ cảnh và quyền riêng tư**.
- [ ] Khi nối nhiều nguồn, kiểm tra **grain, quan hệ khóa và số hàng trước/sau join**.
- [ ] Với KPI dạng tỷ lệ, giữ **tử số và mẫu số**, không chỉ giữ tỷ lệ làm tròn.
- [ ] Với dự báo/mô hình, loại biến **chưa tồn tại ở thời điểm ra dự đoán**.
- [ ] Nêu rõ dữ liệu chỉ hỗ trợ **mô tả, liên hệ, dự đoán hay suy luận nhân quả** ở mức nào.

## 14. Ghi nhớ

**Bảng** giúp tổ chức thuộc tính theo một grain rõ ràng; **chuỗi thời gian** làm nổi bật thứ tự và phụ thuộc theo thời gian; **văn bản** lưu ý nghĩa ngôn ngữ cần phân tích trong ngữ cảnh; **sự kiện** ghi lại hành động và diễn tiến có thể tái dựng thành hành trình. Bốn loại thường **chồng lấp và chuyển đổi được**: event có thể nằm trong bảng SQL, từ event tổng hợp KPI theo ngày, còn văn bản có thể được gán nhãn để ghép vào bảng phân khúc.

Trong phân tích kinh doanh, hãy luôn bắt đầu bằng câu hỏi **“Một bản ghi đại diện cho điều gì, được quan sát khi nào và thiếu điều gì?”**. Trả lời đúng ba câu đó là nền tảng để chọn dữ liệu, phương pháp Python/R, kiểm định, phân khúc, phân tích thử nghiệm hoặc dự báo phù hợp, và đưa ra khuyến nghị có căn cứ.
