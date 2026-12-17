# Kiểm tra dữ liệu có đủ phạm vi, độ chi tiết và chất lượng cần thiết

## Mục tiêu học tập

Trong **kế hoạch phân tích dữ liệu**, một câu hỏi kinh doanh đã rõ vẫn chưa đồng nghĩa với việc có thể bắt đầu tính chỉ số hoặc kiểm định giả thuyết. Trước hết phải xác minh dữ liệu đang có **đúng phạm vi cần nghiên cứu, đúng mức độ chi tiết để đo lường và đủ chất lượng để tin vào kết quả**.

Sau bài này, bạn có thể:

1. Chuyển câu hỏi phân tích thành danh sách dữ liệu tối thiểu và điều kiện sẵn sàng.
2. Đánh giá ba nhóm điều kiện: **phạm vi (coverage/scope)**, **độ chi tiết (granularity/grain)** và **chất lượng (data quality)**.
3. Nhận diện lỗi thường gặp như thiếu cohort, thiếu thời gian theo dõi, JOIN nhân bản, sai múi giờ, sự kiện trễ, thiếu dữ liệu không ngẫu nhiên và thay đổi tracking.
4. Viết các phép kiểm tra dữ liệu bằng SQL, có thể bổ sung Python hoặc R để lập hồ sơ và tái thực hiện.
5. Ra quyết định **ĐỦ ĐIỀU KIỆN / CÓ ĐIỀU KIỆN / CHƯA ĐỦ ĐIỀU KIỆN** cho từng câu hỏi, kèm rủi ro, hành động khắc phục và người xác nhận.

Đây là một kỹ năng cốt lõi của **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích đáng tin cậy, trước khi dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc hay dự báo và khuyến nghị hành động.

## 1. Có dữ liệu chưa chắc đã có dữ liệu phù hợp

Giả sử bộ phận sản phẩm hỏi:

> “Tỷ lệ đặt chỗ thành công của người dùng đã giảm trong tháng 11. Hãy tìm xem nguyên nhân nằm ở nguồn khách hay quy trình đặt chỗ.”

Một kho dữ liệu có hàng triệu bản ghi vẫn có thể **không trả lời được** nếu thiếu ngày bắt đầu phiên, không liên kết được đơn với phiên, sự kiện của bước thanh toán bị mất trên iOS hoặc nhóm tháng 11 chưa đủ thời gian ghi nhận chuyển đổi. Ngược lại, một bộ dữ liệu nhỏ hơn nhưng có định nghĩa, phạm vi và khả năng liên kết tốt có thể đủ cho một phân tích mô tả có giới hạn.

Ba câu hỏi kiểm tra khác nhau là:

| Góc kiểm tra | Câu hỏi phải trả lời | Ví dụ không đạt |
|---|---|---|
| **Phạm vi** | Dữ liệu bao phủ đúng đối tượng, thời gian, sự kiện, phân khúc và kết quả cần nghiên cứu không? | Chỉ có tháng 11, nhưng yêu cầu so với tháng 10; thiếu sự kiện bước thanh toán trên một nền tảng. |
| **Độ chi tiết** | Mỗi dòng biểu diễn gì, có đủ khóa và thời điểm để tính chỉ số hoặc phân nhóm không? | Chỉ có doanh thu tổng theo tháng, nhưng cần tỷ lệ chuyển đổi theo từng phiên và theo nguồn truy cập. |
| **Chất lượng** | Các giá trị, mối quan hệ và quá trình ghi nhận có đủ tin cậy không? | `session_id` trùng với thông tin mâu thuẫn, nhiều đơn không liên kết được với phiên, dữ liệu đến muộn. |

Ba điều kiện bổ sung cho nhau. **Đủ bản ghi nhưng sai cấp chi tiết** không thể dùng để tính tỷ lệ theo người. **Đúng cấp chi tiết nhưng thiếu một nhóm người dùng** có thể dẫn đến thiên lệch. **Đủ thời gian nhưng định nghĩa sự kiện thay đổi giữa hai kỳ** có thể tạo ra biến động giả.

Hãy coi kiểm tra dữ liệu là một **điểm quyết định trong kế hoạch phân tích**, không chỉ là bước làm sạch tự động sau khi đã vẽ biểu đồ.

## 2. Bắt đầu từ câu hỏi và mức bằng chứng cần có

Trước khi mở bảng dữ liệu, hãy viết ngắn gọn:

- **Quyết định:** Người phụ trách muốn phân bổ lại ngân sách thu hút khách hay ưu tiên sửa luồng đặt chỗ?
- **Câu hỏi mô tả:** Tỷ lệ phiên tạo ra ít nhất một đơn hoàn tất trong vòng 7 ngày thay đổi bao nhiêu giữa tháng 10 và tháng 11/2026?
- **Câu hỏi chẩn đoán:** Mức thay đổi đến từ cơ cấu kênh/thiết bị hay tỷ lệ chuyển đổi trong từng nhóm? Có bằng chứng về lỗi ở bước nào của luồng đặt chỗ không?
- **Mức kết luận:** So sánh và phân tích quan sát có thể nhận diện dấu hiệu; **không mặc nhiên chứng minh nguyên nhân** do kênh quảng cáo hoặc thay đổi sản phẩm. Đánh giá tác động của bản sửa lỗi có thể cần thử nghiệm hoặc thiết kế nhân quả phù hợp.

Từ đó, định nghĩa chỉ số ví dụ:

\[
\text{Tỷ lệ chuyển đổi phiên}\;(\%)=
\frac{\text{Số phiên đủ điều kiện có ít nhất một đơn hoàn tất trong 7 ngày}}{\text{Tổng số phiên đủ điều kiện}}\times100.
\]

Quy ước minh họa trong toàn bài:

- **Đơn vị quan sát:** Một `session_id` của phiên truy cập hợp lệ; một phiên có nhiều đơn vẫn chỉ được tính **một** phiên chuyển đổi.
- **Cửa sổ chuyển đổi:** Từ thời điểm `started_at` của phiên (bao gồm) đến trước `started_at + 7 × 24 giờ`; không tính đơn hoàn tất trước khi phiên bắt đầu.
- **Kỳ so sánh:** Phiên bắt đầu từ `2026-10-01 00:00+07` đến trước `2026-11-01 00:00+07` và từ `2026-11-01 00:00+07` đến trước `2026-12-01 00:00+07`.
- **Múi giờ nghiệp vụ:** `Asia/Ho_Chi_Minh`; thời gian lưu trong bảng được giả định là kiểu `timestamptz` nhất quán.
- **Đối tượng:** Phiên trong thị trường Việt Nam trên app/website theo phạm vi đã chốt; loại phiên thử nghiệm và bot theo quy tắc đã được xác nhận.
- **Kết quả:** Đơn thuộc phiên có trạng thái nghiệp vụ `completed` và thời điểm hoàn tất hợp lệ. Phải xác nhận ý nghĩa của trạng thái này với chủ sở hữu dữ liệu.

Để quan sát đầy đủ phiên bắt đầu lúc gần hết ngày 30/11, dữ liệu hoàn tất đơn phải bao phủ đến **gần hết ngày 07/12/2026** theo giờ Việt Nam. Nếu nguồn có độ trễ tối đa được xác nhận là 48 giờ, một bản chụp dữ liệu sau ngày 09/12 sẽ thuận lợi hơn; vẫn phải **kiểm tra thực tế độ trễ**, không chỉ giả định.

> **Lưu ý:** Các bảng, ngưỡng và số liệu trong bài đều là **ví dụ giả định để học cách lập kế hoạch**, không phải dữ liệu thật hay tiêu chuẩn bắt buộc của một công ty.

## 3. Kiểm tra phạm vi: dữ liệu có bao phủ bài toán không?

**Phạm vi** phải khớp đồng thời đối tượng, biến cố, thời gian và nhóm so sánh. Một bản mô tả phạm vi nên có ít nhất các thành phần sau.

| Thành phần | Câu hỏi kiểm tra | Bằng chứng cần xem |
|---|---|---|
| **Dân số mục tiêu** | Phiên nào được tính? Có loại bot, tài khoản nội bộ hoặc thị trường khác không? | Quy tắc lọc, tỷ trọng các nhóm bị loại, đối soát với nguồn vận hành. |
| **Thời gian bắt đầu** | Có đủ cả hai tháng, không thiếu ngày và không lệch múi giờ không? | Số phiên theo ngày/giờ, ngày đầu và ngày cuối có dữ liệu. |
| **Thời gian kết quả** | Mỗi phiên đã có đủ 7 ngày quan sát chuyển đổi chưa? | Ngày chốt dữ liệu, độ trễ nguồn, thời điểm hoàn tất mới nhất. |
| **Sự kiện cần thiết** | Có phiên, đơn hoàn tất và các bước phễu liên quan không? | Danh mục event, độ phủ từng nền tảng/phiên bản app. |
| **Phân khúc** | Có kênh thu hút, thiết bị, khu vực và nhóm người dùng cần so sánh không? | Tỷ lệ thiếu/`unknown` theo tháng và theo nhóm. |
| **Nguồn đối chiếu** | Có bảng nguồn để kiểm tra số phiên, số đơn hoặc trạng thái đơn không? | Đối soát với hệ thống giao dịch, nhật ký ETL, bảng tổng hợp đã xác nhận. |
| **Khả năng đại diện** | Có nền tảng, kênh, nhóm người dùng nào không được ghi nhận? | So sánh phân phối theo nguồn phụ, kiểm tra thay đổi tracking hoặc cơ chế lấy mẫu. |

### 3.1. Phân biệt thiếu trường với thiếu bản ghi

`acquisition_channel = NULL` ở 8% phiên nghĩa là **thiếu giá trị kênh**. Nhưng nếu toàn bộ sự kiện của một phiên bản app không được gửi về máy chủ, các phiên đó có thể **vắng hoàn toàn khỏi bảng**; khi ấy không thể phát hiện bằng phép đếm NULL trong những dòng đang có.

Vì vậy cần kiểm tra hai loại bao phủ:

1. **Độ đầy đủ bên trong dữ liệu đã nhận:** Các trường bắt buộc có giá trị, event có thuộc danh mục hợp lệ, mỗi ngày có quan sát không?
2. **Độ bao phủ so với thế giới thực:** Tổng phiên/đơn theo hệ thống giao dịch hoặc telemetry độc lập có khớp tương đối với kho phân tích không? Có nhóm nào biến mất khi phát hành phiên bản mới không?

Không được suy luận rằng `NULL = 0` chỉ vì không thấy bản ghi. Với D7 hoặc tỷ lệ chuyển đổi, đối tượng **chưa đủ cửa sổ quan sát** cũng không tương đương với đối tượng có kết quả bằng 0.

### 3.2. Dữ liệu trưởng thành và thiên lệch chọn mẫu

Nếu chốt dữ liệu vào 02/12/2026, phiên bắt đầu ngày 30/11 chưa thể biết chắc có chuyển đổi trong 7 ngày hay không. Gán các phiên đó là không chuyển đổi sẽ làm tỷ lệ tháng 11 thấp giả tạo. Đây là vấn đề **chưa đủ thời gian quan sát kết quả**, cần sửa bằng cửa sổ dữ liệu hoặc thay đổi câu hỏi; không thể khắc phục bằng cách điền 0.

Tương tự, nếu chỉ phân tích phiên có `booking_id`, ta đã loại mọi phiên **chưa tạo đơn** khỏi mẫu số. Khi đó kết quả không còn là tỷ lệ chuyển đổi trên tất cả phiên. Nếu chỉ phân tích người dùng còn hoạt động, ta có thể gặp **thiên lệch sống sót (survivorship bias)**.

### 3.3. Phạm vi câu hỏi quyết định phạm vi dữ liệu

Đối với câu hỏi **mô tả tỷ lệ chuyển đổi**, dữ liệu phiên và đơn có thể đủ nếu khóa, thời gian và trạng thái đáng tin. Đối với câu hỏi **lỗi ở bước thanh toán**, phải có sự kiện từng bước hoặc log lỗi với mức bao phủ tốt. Đối với câu hỏi **thay đổi giao diện có gây ra mức giảm không**, chỉ có hai bảng giao dịch thường **chưa đủ để suy luận nhân quả**; cần biết mốc/phạm vi triển khai, nhóm đối chứng, cách phân bổ phiên bản và yếu tố gây nhiễu.

Không đánh giá “đủ dữ liệu” một cách tuyệt đối; hãy đánh giá **đủ cho câu hỏi cụ thể nào**.

## 4. Kiểm tra độ chi tiết: mỗi dòng và mỗi phép JOIN có ý nghĩa gì?

**Độ chi tiết (grain)** là đơn vị mà **một dòng** trong một bảng đại diện. Grain không phải số dòng hoặc số cột. Nắm được grain là điều kiện để xác định mẫu số đúng và tránh nhân bản dữ liệu.

### 4.1. Lập bản đồ dữ liệu và khóa liên kết

Với tình huống giả định, có thể cần các nguồn sau:

| Bảng dự kiến | Một dòng đại diện cho | Trường quan trọng | Dùng để trả lời |
|---|---|---|---|
| `sessions` | Một phiên truy cập (`session_id`) | `session_id`, `user_id`, `started_at`, `channel`, `device`, `is_test` | Mẫu số, thời điểm bắt đầu, phân khúc. |
| `bookings` | Một đơn (`booking_id`) | `booking_id`, `session_id`, `status`, `completed_at` | Xác định phiên có đơn hoàn tất trong cửa sổ. |
| `funnel_events` | Một sự kiện trong một phiên (`event_id`) | `event_id`, `session_id`, `event_name`, `occurred_at`, `ingested_at` | Kiểm tra bước phễu và lỗi/tình trạng logging. |
| `tracking_versions` hoặc lịch sử phát hành | Một phiên bản cấu hình/đợt triển khai trong thời gian có hiệu lực | `platform`, `version`, `valid_from`, `valid_to`, `event_schema` | Xác định sự thay đổi cách ghi event giữa các kỳ. |

Tên bảng và trường trên chỉ là **lược đồ minh họa**. Trong dự án thật, phải xác nhận lược đồ thực, chủ sở hữu, khóa chính, khóa ngoại và cách liên kết với nguồn. Một trường có tên `session_id` trong hai bảng chưa chắc đã có cùng ngữ nghĩa hoặc cùng phạm vi dữ liệu.

### 4.2. Quan hệ một-nhiều có thể làm phình mẫu số

Một phiên có thể có **3 sự kiện** và **2 đơn**. Nếu nối trực tiếp `sessions` → `funnel_events` → `bookings` theo `session_id`, kết quả có thể thành **6 dòng cho một phiên**. Khi ấy `COUNT(*)`, `SUM(revenue)` hoặc tỷ lệ tính trên bảng nối có nguy cơ sai. Dùng `COUNT(DISTINCT session_id)` có thể cứu một phép đếm nhưng **không tự bảo đảm các tổng khác vẫn đúng**.

Cách làm an toàn thường là:

- Chốt đơn vị tính trước: **một dòng cho một phiên**.
- Kiểm tra `session_id` có thật sự duy nhất trong bảng phiên không; nếu không, xác định nguyên nhân và quy tắc hợp nhất được chủ dữ liệu chấp nhận.
- Đưa thông tin đơn về **cờ ở cấp phiên** (ví dụ, có ít nhất một đơn hoàn tất trong 7 ngày), qua `EXISTS` hoặc tổng hợp riêng rồi nối.
- Nếu cần tỷ lệ theo bước phễu, tạo cờ từng bước **một lần cho mỗi phiên đủ điều kiện**, ghi rõ trình tự và cửa sổ sự kiện.
- Sau mỗi JOIN, kiểm tra số thực thể duy nhất, số bản ghi không khớp và sự thay đổi phân phối theo phân khúc.

### 4.3. Khi dữ liệu đã tổng hợp quá sớm

Giả sử chỉ có bảng `revenue_by_month`, mỗi dòng là một tháng và một con số doanh thu. Từ bảng này **không thể tái dựng chính xác** người dùng nào chuyển đổi, thời gian từ phiên đến đơn hay số phiên theo thiết bị. Tính năng phân khúc và cửa sổ 7 ngày đã mất khi tổng hợp.

Nếu chỉ cần doanh thu theo tháng, bảng đó có thể phù hợp. Nếu mục tiêu là **phân tích nguyên nhân tỷ lệ chuyển đổi theo phiên**, phải truy cập dữ liệu có grain thấp hơn, hoặc thu hẹp phạm vi câu hỏi khi không thể lấy thêm dữ liệu.

### 4.4. Cấp dữ liệu ảnh hưởng đến suy luận thống kê

Đơn vị quan sát không nhất thiết là đơn vị **độc lập**. Một người có thể tạo nhiều phiên, nhiều đơn; các phiên của cùng người có thể tương quan. Nếu xây khoảng tin cậy hoặc kiểm định theo phiên mà giả định mọi phiên độc lập, sai số chuẩn có thể bị đánh giá thấp. Với thử nghiệm A/B phân nhóm theo người, cần xác định **đơn vị phân nhóm ngẫu nhiên** và cách phân tích phù hợp (ví dụ, tổng hợp theo người hoặc phương pháp điều chỉnh cụm).

Đây là lý do **grain phải được ghi rõ ngay trong kế hoạch**, không chỉ lúc viết truy vấn.

## 5. Kiểm tra chất lượng: đo vấn đề, không chỉ quan sát bằng mắt

Chất lượng dữ liệu phải được kiểm tra theo **tác động lên chỉ số và kết luận**. Một bảng có ít giá trị NULL vẫn có thể không đáng tin nếu trạng thái `completed` bị gắn sai hoặc sự kiện thanh toán mất riêng trên Android.

| Chiều chất lượng | Phép kiểm tra cụ thể | Rủi ro với bài toán chuyển đổi |
|---|---|---|
| **Completeness – đầy đủ giá trị** | Tỷ lệ thiếu `session_id`, `channel`, `completed_at`; tỷ lệ thiếu theo từng tháng/thiết bị. | Phân khúc sai; không định danh được phiên hoặc không biết thời điểm kết quả. |
| **Coverage – bao phủ** | Số bản ghi theo ngày/nền tảng đối chiếu với nguồn độc lập. | Mất cả nhóm người dùng hoặc sự kiện mà phép đếm NULL không thấy. |
| **Uniqueness – duy nhất** | Số `session_id` lặp, số khóa lặp có giá trị mâu thuẫn. | Nhân mẫu số, lệch phân bổ kênh. |
| **Validity – hợp lệ** | Trạng thái thuộc danh mục được định nghĩa, `completed_at` không trước `started_at` nếu đơn gắn cùng phiên, thời gian không vô lý. | Tử số và cửa sổ chuyển đổi sai. |
| **Consistency – nhất quán** | Định nghĩa sự kiện/trạng thái, múi giờ, giá trị kênh giữa các nguồn và các kỳ. | Xu hướng giả do đổi tracking hoặc mapping. |
| **Referential integrity – liên kết** | Tỷ lệ đơn có `session_id` không tìm thấy phiên; tính duy nhất của khóa ở phía JOIN. | Bỏ sót đơn hoặc nhân kết quả khi nối. |
| **Timeliness – kịp thời** | Độ trễ `ingested_at - occurred_at`, ngày cuối đủ dữ liệu, cohort đã đủ 7 ngày. | Mức giảm gần đây chỉ là dữ liệu chưa đến. |
| **Accuracy – chính xác** | Đối soát số đơn hoàn tất với hệ thống giao dịch, lấy mẫu truy vết từng bản ghi. | Đếm sai dù trường không NULL và khóa duy nhất. |
| **Representativeness – tính đại diện** | So sánh cơ cấu kênh, nền tảng, thị trường và cơ chế lấy mẫu. | Kết luận từ dữ liệu nhận được không đại diện cho đối tượng mục tiêu. |

### 5.1. Một số chỉ số kiểm tra hữu ích

**Tỷ lệ thiếu trường** trong một nhóm đã xác định:

\[
\text{Missing rate}(x)=\frac{\text{Số bản ghi đủ điều kiện có }x\text{ thiếu hoặc không hợp lệ}}{\text{Tổng bản ghi đủ điều kiện}}\times100\%.
\]

**Số dòng dư do lặp khóa** khi `session_id` được kỳ vọng là duy nhất và không NULL:

\[
\text{Extra rows}=\text{Số dòng có khóa không NULL}-\text{Số khóa phân biệt không NULL}.
\]

Con số này **không đo số phiên thực** và chưa chứng minh tất cả dòng lặp đều có thể xóa. Nếu hai dòng cùng `session_id` nhưng khác `started_at` hoặc kênh, phải điều tra quy tắc tạo khóa trước khi khử trùng lặp.

**Tỷ lệ không nối được** có thể tính trên những đơn nằm trong một phạm vi rõ ràng: số đơn có khóa phiên hợp lệ nhưng không tìm thấy phiên tương ứng chia cho tổng đơn thuộc phạm vi đó. Hãy tách trường hợp **khóa NULL** với trường hợp **khóa có nhưng không khớp**.

**Độ trễ dữ liệu** thường được xem bằng trung vị, phân vị 95% (`p95`) hoặc tỷ lệ sự kiện đến sau ngưỡng. Cần xét cả độ trễ theo ngày và theo nền tảng; trung bình chung có thể che khuất một nguồn tải dữ liệu chậm bất thường.

### 5.2. Đừng dùng một ngưỡng chất lượng chung cho mọi mục đích

Tỷ lệ thiếu kênh 8% có thể làm phân tích **so sánh kênh** không đạt yêu cầu, nhưng tỷ lệ chuyển đổi **tổng** vẫn có thể dùng được nếu phiên, đơn, cửa sổ thời gian và các điều kiện khác đã được xác minh. Ngược lại, chỉ 1% đơn thiếu có thể là vấn đề nghiêm trọng nếu chúng tập trung ở một nhóm thu phí cao hoặc xuất hiện sau một bản cập nhật.

Vì vậy tiêu chí nghiệm thu nên ghi theo **trường quan trọng → chỉ số bị ảnh hưởng → cách xử lý → mức rủi ro chấp nhận được**. Ngưỡng 1%, 2% hay 5% chỉ có ý nghĩa khi được **người chịu trách nhiệm ra quyết định và chủ sở hữu dữ liệu thống nhất** cho mục tiêu cụ thể.

### 5.3. Thiếu dữ liệu có thể không ngẫu nhiên

Nếu `channel` thiếu chủ yếu ở phiên từ iOS hoặc đơn có giá trị cao, chỉ xóa những dòng thiếu sẽ làm phân phối mẫu thay đổi. Việc thay NULL bằng nhãn `unknown` bảo vệ tổng số phiên và hiển thị tỷ lệ thiếu, nhưng **không khôi phục được kênh thật**. Phương pháp điền giá trị hoặc gán kênh theo suy luận cần cơ sở và phân tích độ nhạy; đừng âm thầm coi dữ liệu suy đoán là quan sát thực.

Trong phân tích nguyên nhân, **chất lượng dữ liệu cũng có thể là một giả thuyết** cần kiểm tra: mức giảm nhìn thấy có thể do công cụ tracking ngừng gửi event, do thay đổi định nghĩa `completed`, hoặc do thay đổi cơ cấu thu hút khách.

## 6. Kịch bản thực hành: đánh giá mức sẵn sàng của dữ liệu

Tiếp tục với tình huống tỷ lệ chuyển đổi phiên trên nền tảng cho thuê. Giả sử sau khi chốt grain và khử bản ghi thử nghiệm theo quy tắc được xác nhận, nhóm có số liệu **minh họa giả định**:

| Kiểm tra sau chuẩn hóa | Tháng 10/2026 | Tháng 11/2026 | Ý nghĩa |
|---|---:|---:|---|
| Phiên hợp lệ, `session_id` duy nhất | 40.000 | 50.000 | Mẫu số có thể đối soát nếu nguồn phiên bao phủ đầy đủ. |
| Phiên có ít nhất một đơn hoàn tất trong 7 ngày | 2.000 | 2.250 | Tỷ lệ lần lượt là **5,0%** và **4,5%**. |
| Phiên thiếu `channel` | 400 | 4.000 | Thiếu **1,0%** so với **8,0%**; rủi ro phân khúc theo kênh. |
| Tình trạng đủ thời gian theo dõi 7 ngày | Đủ | Đủ | Giả định snapshot và độ trễ đã được kiểm chứng. |
| Khóa phiên còn trùng/mâu thuẫn chưa xử lý | 0 | 0 | Chỉ tiêu minh họa; cần bằng chứng kiểm tra thực tế. |

**Bước tính:** `2.000/40.000 = 5,0%`; `2.250/50.000 = 4,5%`. Tỷ lệ giảm **0,5 điểm phần trăm**, tương đương **10% tương đối** so với tháng 10, dù số phiên chuyển đổi tăng 250 phiên.

Ở mức **tỷ lệ tổng**, có thể tiếp tục phân tích mô tả **nếu** đã xác minh nguồn phiên và đơn đầy đủ, khóa hợp lệ, trạng thái `completed` nhất quán và dữ liệu đủ thời gian theo dõi. Ở mức **phân tích nguyên nhân theo kênh**, thiếu kênh tăng từ 1% lên 8% khiến kết luận có rủi ro; cần xác định phần thiếu tập trung ở đâu và liệu thay đổi tracking có liên quan không.

Không được suy ra ngay rằng “kênh nào đó làm chuyển đổi giảm” hay “lỗi sản phẩm làm giảm tỷ lệ”. Bảng hiện tại chưa có dữ liệu bước phễu, phân bổ kênh đủ tin cậy hoặc bằng chứng nhân quả.

### 6.1. Kiểm tra nhanh bằng SQL trước khi tính KPI

Giả sử bảng nguồn `sessions` có `session_id`, `started_at` kiểu `timestamptz`, `acquisition_channel`, `device_type`, `is_test`; câu lệnh **PostgreSQL** sau cho thấy số dòng, số khóa khác nhau, dòng thiếu khóa và tỷ lệ thiếu kênh theo tháng.

```sql
WITH phien_trong_pham_vi AS (
    SELECT
        session_id,
        started_at,
        acquisition_channel,
        device_type
    FROM sessions
    WHERE started_at >= TIMESTAMPTZ '2026-10-01 00:00:00+07'
      AND started_at <  TIMESTAMPTZ '2026-12-01 00:00:00+07'
      AND is_test IS FALSE
), kiem_tra AS (
    SELECT
        DATE_TRUNC(
            'month', started_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS thang,
        COUNT(*) AS so_dong_raw,
        COUNT(DISTINCT session_id) AS so_khoa_duy_nhat,
        COUNT(*) FILTER (
            WHERE session_id IS NULL
        ) AS so_dong_thieu_khoa,
        COUNT(session_id) - COUNT(DISTINCT session_id)
            AS so_dong_du_khoa_khong_null,
        COUNT(*) FILTER (
            WHERE NULLIF(BTRIM(acquisition_channel), '') IS NULL
        ) AS so_dong_thieu_kenh,
        COUNT(*) FILTER (
            WHERE NULLIF(BTRIM(device_type), '') IS NULL
        ) AS so_dong_thieu_thiet_bi
    FROM phien_trong_pham_vi
    GROUP BY 1
)
SELECT
    thang,
    so_dong_raw,
    so_khoa_duy_nhat,
    so_dong_thieu_khoa,
    so_dong_du_khoa_khong_null,
    so_dong_thieu_kenh,
    so_dong_thieu_thiet_bi,
    ROUND(
        100.0 * so_dong_thieu_kenh / NULLIF(so_dong_raw, 0),
        2
    ) AS phan_tram_dong_thieu_kenh
FROM kiem_tra
ORDER BY thang;
```

**Cách đọc truy vấn:** Đây là **bảng audit của dòng nguồn**, chưa phải bảng KPI cuối. `COUNT(DISTINCT session_id)` không tính khóa NULL; vì thế cần báo riêng số dòng NULL. `COUNT(session_id) - COUNT(DISTINCT session_id)` là số dòng dư của khóa không NULL trong **mỗi tháng**, chưa kiểm tra trường hợp một khóa xuất hiện ở nhiều tháng. Cần đối chiếu định danh trên toàn phạm vi và kiểm tra các dòng cùng khóa có thuộc tính mâu thuẫn hay không.

Truy vấn đang lọc `is_test IS FALSE`; nếu dữ liệu có `is_test = NULL`, các dòng đó bị loại. Phải **đếm và quyết định cách xử lý nhóm chưa xác định** trước khi kết luận đủ phạm vi. Nếu mỗi phiên bị lặp nhiều dòng, tỷ lệ thiếu tính trên `so_dong_raw` chỉ để phát hiện lỗi, chưa đại diện chính xác cho tỷ lệ thiếu **theo phiên**. Sau khi xử lý xung đột khóa, hãy tính lại trên bảng một dòng/phiên.

### 6.2. Kiểm tra khả năng liên kết với bảng đơn

Giả sử bảng `bookings` có `booking_id`, `session_id`, `status`, `completed_at`. Trước khi xác định tử số, có thể tìm các đơn hoàn tất **không có khóa phiên hoặc khóa không khớp**:

```sql
WITH khoa_phien AS (
    SELECT DISTINCT session_id
    FROM sessions
    WHERE session_id IS NOT NULL
)
SELECT
    COUNT(*) AS so_dong_don_hoan_tat,
    COUNT(*) FILTER (
        WHERE b.session_id IS NULL
    ) AS don_khong_co_khoa_phien,
    COUNT(*) FILTER (
        WHERE b.session_id IS NOT NULL
          AND s.session_id IS NULL
    ) AS don_co_khoa_nhung_khong_khop
FROM bookings AS b
LEFT JOIN khoa_phien AS s
    ON b.session_id = s.session_id
WHERE b.status = 'completed'
  AND b.completed_at >= TIMESTAMPTZ '2026-10-01 00:00:00+07'
  AND b.completed_at <  TIMESTAMPTZ '2026-12-08 00:00:00+07';
```

Phạm vi của phép audit này là **các đơn hoàn tất trong khoảng thời gian nêu trong `WHERE`**, nên nó **không phải phép tính tử số chuyển đổi của cohort phiên**. Một số đơn trong khoảng có thể thuộc phiên bắt đầu trước tháng 10, và một số phiên tháng 11 có kết quả ở các ngày đầu tháng 12. Phải phân biệt rõ **kiểm tra liên kết toàn nguồn** với **phép tính KPI theo kỳ bắt đầu phiên**.

Nếu tỷ lệ đơn không khớp cao, cần xác định cơ chế liên kết, các đơn không xuất phát từ phiên ứng dụng và tình trạng đồng bộ trước khi quyết định loại bản ghi. Xóa mọi đơn không khớp rồi báo tỷ lệ chuyển đổi như thể dữ liệu hoàn chỉnh có thể tạo sai lệch.

### 6.3. Tính KPI ở đúng cấp phiên sau khi đã qua kiểm tra

Khi các kiểm tra cốt lõi đã đạt và `sessions` được xác nhận **một dòng trên mỗi phiên hợp lệ**, có thể dùng `EXISTS` để tránh nhân bản dòng do một phiên có nhiều đơn:

```sql
WITH phien AS (
    SELECT
        s.session_id,
        DATE_TRUNC(
            'month', s.started_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS thang,
        CASE WHEN EXISTS (
            SELECT 1
            FROM bookings AS b
            WHERE b.session_id = s.session_id
              AND b.status = 'completed'
              AND b.completed_at >= s.started_at
              AND b.completed_at < s.started_at + INTERVAL '7 days'
        ) THEN 1 ELSE 0 END AS da_chuyen_doi
    FROM sessions AS s
    WHERE s.started_at >= TIMESTAMPTZ '2026-10-01 00:00:00+07'
      AND s.started_at <  TIMESTAMPTZ '2026-12-01 00:00:00+07'
      AND s.is_test IS FALSE
)
SELECT
    thang,
    COUNT(*) AS so_phien,
    SUM(da_chuyen_doi) AS so_phien_chuyen_doi,
    ROUND(
        100.0 * SUM(da_chuyen_doi) / NULLIF(COUNT(*), 0),
        2
    ) AS ty_le_chuyen_doi_pct
FROM phien
GROUP BY thang
ORDER BY thang;
```

**Điều kiện dùng truy vấn:** Phải xác nhận khóa phiên duy nhất, điều kiện lọc loại trừ, trạng thái đơn, cửa sổ dữ liệu và múi giờ; nếu các điều kiện chưa đạt thì kết quả SQL **không phải bằng chứng dữ liệu đã đủ tốt**. Truy vấn mô tả tỷ lệ chuyển đổi theo phiên, không xác định nguyên nhân giảm.

### 6.4. Dùng Python để ghi nhận kết quả audit

Sau khi tổng hợp các phép kiểm tra, Python có thể giúp tạo báo cáo sẵn sàng cho từng kỳ. Ví dụ dưới đây dùng **chính dữ liệu giả định** ở mục 6 và ngưỡng thử nghiệm **2% thiếu kênh** được đặt riêng cho nhiệm vụ phân tích kênh:

```python
import pandas as pd

audit = pd.DataFrame([
    {"month": "2026-10", "sessions": 40000, "converted": 2000,
     "missing_channel": 400, "mature": True, "unresolved_ids": 0},
    {"month": "2026-11", "sessions": 50000, "converted": 2250,
     "missing_channel": 4000, "mature": True, "unresolved_ids": 0},
])

audit["conversion_rate"] = audit["converted"] / audit["sessions"]
audit["missing_channel_rate"] = audit["missing_channel"] / audit["sessions"]

can_report_overall = (
    audit["mature"].all()
    and audit["unresolved_ids"].eq(0).all()
    and audit["converted"].le(audit["sessions"]).all()
)

# 2% chỉ là ví dụ về ngưỡng do người phụ trách phân tích kênh phê duyệt.
can_compare_channels = (
    can_report_overall
    and audit["missing_channel_rate"].le(0.02).all()
)

print(audit[["month", "conversion_rate", "missing_channel_rate"]])
print("Đủ điều kiện sơ bộ cho KPI tổng:", can_report_overall)
print("Đủ điều kiện sơ bộ cho phân tích kênh:", can_compare_channels)
```

Với dữ liệu minh họa, `can_report_overall = True` và `can_compare_channels = False`. Từ **“sơ bộ” rất quan trọng**: đoạn mã mới kiểm tra một vài điều kiện được cung cấp, **chưa đo sự mất bản ghi toàn nguồn, tính chính xác trạng thái đơn, liên kết với giao dịch, thay đổi tracking hoặc các yếu tố gây thiên lệch**. Đừng dùng giá trị Boolean này thay cho biên bản chất lượng và xác nhận nghiệp vụ.

## 7. Ra quyết định sẵn sàng cho từng câu hỏi

Có thể dùng ba mức trạng thái trong kế hoạch phân tích:

| Trạng thái | Khi nào dùng | Hành động |
|---|---|---|
| **ĐỦ ĐIỀU KIỆN** | Phạm vi, grain và kiểm tra trọng yếu đạt; các giới hạn không làm thay đổi ý nghĩa kết quả dự kiến. | Tiến hành phân tích, lưu giả định và thời điểm chụp dữ liệu. |
| **CÓ ĐIỀU KIỆN** | Có thể trả lời **một phần câu hỏi**, nhưng còn thiếu một phân khúc, trường phụ hoặc giới hạn làm yếu kết luận. | Thu hẹp phạm vi, gắn nhãn giới hạn, lập kế hoạch sửa dữ liệu, xin xác nhận rủi ro. |
| **CHƯA ĐỦ ĐIỀU KIỆN** | Thiếu nguồn/khoảng thời gian/khóa/chỉ số cốt lõi; hoặc dữ liệu không thể hỗ trợ mức kết luận yêu cầu. | Dừng kết luận bị ảnh hưởng; thu thập bổ sung, sửa pipeline, thiết kế đo lường/thử nghiệm hoặc đổi câu hỏi. |

Với tình huống minh họa:

- **Mô tả tỷ lệ chuyển đổi tổng tháng 10–11:** *Có thể đủ điều kiện* sau khi xác nhận các phép đối soát nguồn, khóa, cửa sổ 7 ngày và định nghĩa trạng thái đã hoàn tất.
- **So sánh nguyên nhân theo kênh:** *Có điều kiện* vì kênh thiếu 8% ở tháng 11, cao hơn ngưỡng minh họa 2%; cần xác định mẫu thiếu có tập trung ở thiết bị/campaign nào.
- **Khẳng định bản phát hành gây giảm chuyển đổi:** *Chưa đủ điều kiện để kết luận nhân quả* chỉ từ hai tỷ lệ quan sát; cần lịch sử triển khai, nhóm so sánh thích hợp hoặc thử nghiệm.

**Tính đủ điều kiện là theo câu hỏi, không phải tem “data sạch” cho toàn bộ kho dữ liệu.** Một nguồn có thể đạt cho dashboard tổng quan nhưng chưa đạt cho đánh giá tác động hoặc dự báo theo phân khúc nhỏ.

### 7.1. Mẫu bảng sẵn sàng đưa vào kế hoạch phân tích

| Hạng mục | Yêu cầu tối thiểu | Phép kiểm tra/bằng chứng | Tình trạng | Người xác nhận/hành động |
|---|---|---|---|---|
| Dân số và phạm vi | Phiên thuộc đúng thị trường/nền tảng, hai kỳ đủ ngày | Phân phối theo ngày và đối soát nguồn phiên | Chờ xác minh | Data owner xác nhận tiêu chí lọc. |
| Grain và khóa | Một phiên một `session_id` hợp lệ | NULL, trùng và xung đột khóa; kiểm tra JOIN | Chờ xác minh | Data engineering xử lý trường hợp bất thường. |
| Kết quả chuyển đổi | `completed` và thời điểm hoàn tất có nghĩa nhất quán | Đối chiếu hệ thống giao dịch | Chờ xác minh | Chủ nghiệp vụ đặt chỗ chốt định nghĩa. |
| Cửa sổ 7 ngày | Mọi phiên đã có đủ dữ liệu đến cuối cửa sổ | Mốc snapshot, độ trễ event/đơn | Chờ xác minh | Người vận hành pipeline xác nhận SLA. |
| Kênh thu hút | Phân nhóm có thể so sánh giữa hai tháng | Tỷ lệ `unknown` theo ngày, thiết bị, phiên bản | Có rủi ro | Điều tra tăng thiếu kênh lên 8%. |
| Phân tích lỗi phễu | Event từng bước đầy đủ và ổn định | Coverage và thay đổi schema theo app version | Chưa đủ bằng chứng | Product analytics xác nhận tracking. |

Các trạng thái trong bảng là **ví dụ về cách ghi tiến độ kiểm tra**, không khẳng định dữ liệu thực đã vượt qua kiểm tra. Trong kế hoạch thật, mỗi hàng cần thêm **ngày kiểm tra, phiên bản truy vấn, link bằng chứng nội bộ nếu có và kết quả pass/fail cụ thể**.

### 7.2. Ưu tiên xử lý vấn đề theo tác động

Không nhất thiết sửa mọi lỗi nhỏ trước khi làm việc. Ưu tiên theo:

1. **Ảnh hưởng tới quyết định:** Lỗi có thay đổi tử số, mẫu số, thứ tự ưu tiên hay hướng kết luận không?
2. **Mức lan rộng:** Lỗi có tập trung vào một kỳ hoặc một phân khúc quan trọng không?
3. **Khả năng sửa hoặc đo độ nhạy:** Có thể truy lại nguồn, thay đổi kỳ hoặc phân tích trường hợp biên không?
4. **Chi phí và hạn ra quyết định:** Có thể đưa ra câu trả lời có điều kiện đáng tin trong thời hạn không?

Ví dụ, thiếu kênh 8% có thể được ưu tiên nếu quản lý sắp chuyển ngân sách; còn khi chỉ cần báo cáo tổng số phiên, nhóm phân tích có thể tiếp tục sau khi xác nhận các điều kiện cốt lõi và ghi rõ giới hạn phân khúc.

## 8. Quy trình thực hiện và lưu vết

```mermaid
flowchart TD
    A["Câu hỏi kinh doanh và quyết định"] --> B["Định nghĩa KPI, grain, kỳ, nhóm so sánh"]
    B --> C["Lập bản đồ nguồn, khóa và độ trễ"]
    C --> D["Audit phạm vi, grain, chất lượng"]
    D --> E{"Đủ điều kiện cho câu hỏi?"}
    E -->|Có| F["Chốt snapshot, phương pháp và thực hiện phân tích"]
    E -->|Một phần| G["Giới hạn phạm vi, ghi rủi ro, xin xác nhận"]
    E -->|Không| H["Bổ sung dữ liệu, sửa tracking hoặc đổi thiết kế"]
    G --> F
    H --> D
    F --> I["Đối soát kết luận và theo dõi sau hành động"]
```

**Một bộ hồ sơ dữ liệu tối thiểu** nên lưu được: câu hỏi và đơn vị phân tích; định nghĩa tử số/mẫu số; nguồn và phiên bản schema; thời điểm snapshot, múi giờ và độ trễ; phạm vi lọc; khóa và quan hệ JOIN; bảng audit từng kỳ; ngưỡng/nguyên tắc chấp nhận; lỗi còn mở và người chịu trách nhiệm; hạn chế đối với kết luận; mã SQL/Python/R hoặc các bước tái lập.

Ví dụ mẫu biên bản ngắn:

```text
Câu hỏi: Chuyển đổi phiên tháng 10 so với tháng 11/2026 thay đổi thế nào?
Grain: 1 dòng / session_id hợp lệ
KPI: phiên có >=1 completed booking trong [started_at, started_at + 7 ngày)
Múi giờ: Asia/Ho_Chi_Minh
Snapshot và độ trễ: [ghi mốc đã xác minh]
Nguồn và chủ sở hữu: [ghi hệ thống / người xác nhận]
Phạm vi lọc: [nền tảng, thị trường, bot, test, nhóm loại trừ]
Audit trọng yếu: [độ phủ, khóa, JOIN, missing, timestamp, trạng thái]
Kết quả theo câu hỏi: [đủ / có điều kiện / chưa đủ]
Giới hạn: [ví dụ, thiếu channel của tháng 11]
Hành động tiếp theo, người nhận và hạn: [...]
```

Lưu **snapshot hoặc thời điểm trích xuất** đặc biệt quan trọng. Cùng một truy vấn chạy vào hai ngày khác nhau có thể cho số khác nhau do đơn hoàn tất muộn, dữ liệu nạp trễ hoặc trạng thái được cập nhật lại. Muốn phân tích tái lập được, phải biết **dữ liệu được quan sát ở thời điểm nào và theo định nghĩa nào**.

## 9. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| “Có dữ liệu hai tháng là đủ.” | Quên cửa sổ chuyển đổi 7 ngày của các phiên cuối tháng. | Kiểm tra độ trưởng thành của cohort và SLA nạp dữ liệu. |
| “NULL thấp nghĩa là không mất dữ liệu.” | Bỏ qua cả nhóm event không được gửi về. | Đối soát coverage với nguồn độc lập và kiểm tra theo nền tảng/ngày. |
| “JOIN xong đếm dòng là số phiên.” | Một phiên có nhiều event/đơn bị nhân số lần. | Chốt grain, kiểm tra khóa, tổng hợp đúng cấp hoặc dùng `EXISTS`. |
| “Cứ loại các dòng thiếu kênh.” | Thay đổi cơ cấu mẫu, dễ gây sai lệch theo kỳ. | Đo nhóm thiếu, điều tra cơ chế thiếu và phân tích độ nhạy. |
| “Nếu SQL chạy thành công thì số liệu đúng.” | Quy tắc nghiệp vụ và theo dõi kết quả có thể sai. | Kiểm tra định nghĩa, đối soát nguồn và logic thời gian. |
| “Số phiên lớn nên chắc chắn đủ cho mọi thống kê.” | Phân khúc nhỏ, mẫu lệch hoặc quan sát không độc lập vẫn gây sai. | Xem phân phối, đơn vị độc lập, số sự kiện và độ bất định cho từng phép kiểm định. |
| “Dashboard chứng minh thay đổi sản phẩm gây giảm chuyển đổi.” | Nhầm tương quan với tác động nhân quả. | Thiết kế thử nghiệm hoặc phương pháp đánh giá có kiểm soát. |
| “Một ngưỡng thiếu dữ liệu dùng cho mọi phân tích.” | Chấp nhận sai hoặc chặn vô ích các câu hỏi khác nhau. | Đặt tiêu chí theo chỉ số, quyết định và tác động của sai lệch. |

## 10. Bài tập tự luyện

### Bài 1 — Kiểm tra phạm vi

Một nhóm cần so sánh **tỷ lệ chuyển đổi trong 14 ngày từ khi đăng ký** của cohort 01–31/10/2026 và 01–30/11/2026. Hệ thống mới có bản chụp dữ liệu đến hết ngày 05/12/2026. Hỏi vì sao chưa thể tính công bằng cho toàn bộ cohort tháng 11? Có những cách điều chỉnh nào mà không tự gán người chưa đủ thời gian theo dõi thành không chuyển đổi?

### Bài 2 — Kiểm tra grain

Trong bảng `sessions`, một `session_id` xuất hiện một lần. Bảng sự kiện có 4 dòng của phiên đó và bảng đơn có 2 dòng của cùng phiên. Nối cả ba bảng theo `session_id` rồi chạy `COUNT(*)` thu được bao nhiêu dòng trong trường hợp tất cả đều khớp? Tại sao đó không phải số phiên? Hãy đề xuất cách biểu diễn để đếm chuyển đổi ở cấp phiên.

### Bài 3 — Kiểm tra chất lượng theo mục tiêu

Giả sử tháng 10 có 40.000 phiên và 400 phiên thiếu `channel`; tháng 11 có 50.000 phiên và 4.000 phiên thiếu `channel`. Hai tháng đều có định danh và kết quả giao dịch đã được đối soát. Nhóm có thể kết luận chắc chắn kênh quảng cáo gây tỷ lệ chuyển đổi giảm không? Có thể tiếp tục trả lời phần nào trước khi xử lý kênh?

### Bài 4 — Kết luận sẵn sàng

Một quản lý muốn biết bản cập nhật thanh toán mới **gây ra** mức giảm tỷ lệ hoàn tất đơn hay không. Kho dữ liệu có đơn, phiên, thiết bị, ngày giao dịch nhưng **không có** lịch sử nhóm được triển khai, thông tin ngẫu nhiên hóa hoặc nhóm đối chứng đáng tin. Hãy chọn trạng thái sẵn sàng cho câu hỏi nhân quả và nêu dữ liệu hoặc thiết kế cần bổ sung.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Người đăng ký cuối tháng 11 cần theo dõi 14 ngày, đến giữa tháng 12 mới đủ cửa sổ; snapshot ngày 05/12 là chưa trưởng thành. Có thể đợi dữ liệu đủ 14 ngày cộng độ trễ đã xác minh, hoặc chỉ so sánh các cohort/nhóm ngày đăng ký đều đã trưởng thành với phạm vi được đổi và công bố rõ. Không đếm người chưa đủ thời gian là thất bại.

**Bài 2:** Nếu nối 1 phiên × 4 sự kiện × 2 đơn sẽ ra **8 dòng**, dù chỉ có **1 phiên**. Cần kiểm tra khóa, đưa trạng thái hoàn tất về cờ một dòng/phiên bằng `EXISTS` hoặc nhóm theo `session_id` và định nghĩa cửa sổ chuyển đổi đúng. `COUNT(*)` trên kết quả JOIN không phải số phiên.

**Bài 3:** Tỷ lệ thiếu kênh là **1%** và **8%**. Chưa thể kết luận kênh nào gây giảm, càng chưa có bằng chứng nhân quả. Có thể phân tích chỉ số chuyển đổi tổng **nếu** nguồn phiên, đơn, thời gian và trạng thái đã đủ chất lượng, đồng thời điều tra nhóm kênh thiếu trước khi phân khúc.

**Bài 4:** **CHƯA ĐỦ ĐIỀU KIỆN** cho kết luận nhân quả. Cần lịch triển khai theo phiên bản/người dùng, dữ liệu về yếu tố gây nhiễu và một nhóm so sánh phù hợp; nếu khả thi, thiết kế A/B test phân nhóm ngẫu nhiên, xác định chỉ số chính, mẫu và thời gian theo dõi trước khi triển khai. Dữ liệu hiện tại vẫn có thể hỗ trợ **mô tả biến động**.

</details>

## Ghi nhớ

Để lập kế hoạch Data Analytics đáng tin, hãy kiểm tra **phạm vi đúng với câu hỏi**, **grain đúng với chỉ số** và **chất lượng đủ để bảo vệ kết luận**. Không chỉ hỏi “có bảng nào?” mà cần hỏi “có đủ người, đủ thời gian, đúng đơn vị, đúng khóa, đáng tin và phù hợp mức bằng chứng hay không?”. Ghi lại phép kiểm tra và giới hạn, rồi quyết định **đủ**, **có điều kiện** hoặc **chưa đủ** cho từng mục tiêu phân tích. Khi đó việc dùng SQL, Python, R, thử nghiệm hay dự báo mới có nền tảng để đưa ra khuyến nghị có căn cứ.
