# Giới hạn dữ liệu gửi cho AI ở lược đồ, định nghĩa chỉ số và mẫu đã khử định danh

Một analyst muốn nhờ AI tìm nguyên nhân tỷ lệ booking giảm ở một thị trường. Cách nhanh nhất có vẻ là xuất bảng giao dịch rồi dán vào cuộc trò chuyện. Nhưng bảng có thể chứa email, số điện thoại, địa chỉ nhận xe, mã booking, ghi chú tự do của khách, thời gian chính xác và lịch sử hành vi. Chỉ một vài trường trong số đó cũng có thể nhận diện hoặc liên kết ngược đến một người.

Để AI hỗ trợ phân tích, thường **không cần gửi dữ liệu cấp cá nhân**. Analyst có thể cung cấp:
- **Lược đồ (schema):** Tên trường, kiểu dữ liệu, grain, ý nghĩa, quan hệ và quy tắc chất lượng.
- **Định nghĩa chỉ số (metric contract):** Câu hỏi, tử số, mẫu số, cửa sổ, đối tượng đủ điều kiện, loại trừ và cách tổng hợp.
- **Mẫu đã khử định danh hoặc dữ liệu tổng hợp:** Một số dòng minh họa đã được kiểm tra nguy cơ tái nhận diện, hoặc tốt hơn là dữ liệu synthetic được tạo mới.
- **Bối cảnh nghiệp vụ tối thiểu:** Câu hỏi cần trả lời, quyết định dự kiến và giới hạn phân tích.

Ví dụ, thay vì gửi 50.000 booking records, ta có thể gửi schema của bảng booking, định nghĩa “booking hoàn tất”, cùng bảng aggregate theo tuần và market đã gộp nhóm nhỏ. AI có thể giúp đề xuất SQL, kiểm tra logic join, nêu giả thuyết hoặc tạo khung phân tích. Analyst vẫn chạy truy vấn trên môi trường được phê duyệt, kiểm tra kết quả và chịu trách nhiệm về kết luận.

Bài **“Giới hạn dữ liệu gửi cho AI ở lược đồ, định nghĩa chỉ số và mẫu đã khử định danh”** thuộc chương **Phân tích có AI hỗ trợ** của module **DATA_ANALYTICS**. Module giúp chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Bài hướng dẫn cách cung cấp đủ ngữ cảnh để AI hỗ trợ công việc phân tích, đồng thời giảm dữ liệu được chia sẻ xuống mức cần thiết và phù hợp với chính sách.

> **Nguyên tắc:** Gửi cho AI cách dữ liệu được cấu trúc và ý nghĩa của chỉ số trước. Chỉ dùng mẫu dữ liệu khi thật sự cần; ưu tiên mẫu synthetic. Không xem việc xóa tên hoặc thay ID là bằng chứng dữ liệu đã an toàn.

*Các tên bảng, trường, thị trường, thời điểm, số liệu và tình huống trong bài là giả định học tập. Chúng không đại diện dữ liệu thật của một nền tảng. Quy tắc phê duyệt, phân loại và công cụ được phép dùng phải theo chính sách của tổ chức.*

## Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích vì sao AI cần ngữ cảnh về schema và metric contract nhưng thường không cần bản ghi cá nhân.
2. Phân biệt dữ liệu định danh trực tiếp, dữ liệu nhạy cảm, quasi-identifiers, dữ liệu giả danh, dữ liệu đã khử định danh và dữ liệu tổng hợp.
3. Nhận diện nguy cơ tái nhận diện qua tổ hợp trường, nhóm hiếm, timestamp chính xác, văn bản tự do và khả năng liên kết với nguồn khác.
4. Chọn mức dữ liệu tối thiểu phù hợp với câu hỏi: schema, metric definition, aggregate, synthetic sample hoặc dữ liệu đã được phê duyệt.
5. Viết metric contract đủ rõ để AI không tự đoán grain, denominator, event window và cách loại trừ.
6. Tạo ví dụ synthetic có cấu trúc thực tế mà không sao chép nguyên bản ghi từ môi trường thật.
7. Tổng hợp, bucket và suppression các nhóm nhỏ trước khi chia sẻ aggregate.
8. Phân biệt pseudonymization, masking, anonymization và synthetic data; hiểu giới hạn của từng phương pháp.
9. Viết prompt có ràng buộc về dữ liệu, phạm vi suy luận, đầu ra và bước xác minh.
10. Dùng SQL, Python hoặc R để tạo metadata, metric summaries và ví dụ synthetic trong môi trường được kiểm soát.
11. Kiểm tra output AI để phát hiện hallucination, giả định sai, code không an toàn và suy luận vượt quá bằng chứng.
12. Thực hiện quy trình phê duyệt, chia sẻ, lưu trữ và xóa dữ liệu theo mục đích và quyền truy cập.
13. Biết khi nào phải dừng và hỏi data owner, privacy hoặc security thay vì tự quyết định chia sẻ.
14. Lập checklist trước khi gửi bất kỳ nội dung dữ liệu nào vào công cụ AI.

## 1. Vì sao schema và định nghĩa metric thường đủ để bắt đầu?

AI có thể hỗ trợ nhiều bước phân tích mà không cần xem từng khách hàng:
- Giải thích quan hệ giữa các bảng.
- Gợi ý grain và khóa join cần kiểm tra.
- Viết SQL theo metric contract.
- Đề xuất data-quality checks.
- Gợi ý phân khúc hoặc giả thuyết cần kiểm định.
- Giải thích công thức thống kê.
- Tạo skeleton Python/R.
- Viết tài liệu phương pháp và giới hạn diễn giải.

Những việc này chủ yếu cần **cấu trúc và ý nghĩa**, không cần email, số điện thoại hay toàn bộ event history của từng người.

### 1.1. So sánh hai cách nhờ AI

**Cách rủi ro cao:**

> “Đây là file booking của khách. Hãy tìm vì sao khách ở market X hủy nhiều.”

File có thể chứa booking ID có thể liên kết sang hệ thống khác, user ID ổn định qua nhiều bảng, email, số điện thoại, địa chỉ cụ thể, ghi chú tự do, timestamp đến từng giây, giá trị giao dịch và thông tin thanh toán. Thuộc tính hiếm cũng có thể nhận diện một người.

**Cách tối thiểu hóa:**

> “Tôi có bảng booking_fact, grain một dòng cho mỗi booking canonical. Các trường phân tích được phép dùng gồm created_week, market_group, device_group, booking_status_group và fee_band. Metric cancelled_booking_rate được định nghĩa là số booking canonical bị hủy trong 7 ngày sau xác nhận chia cho số booking đã xác nhận có đủ cửa sổ quan sát. Hãy rà soát logic SQL và đề xuất kiểm tra completeness, dedup, maturity và phân tầng theo market_group. Không giả định có trường hoặc dữ liệu nào khác.”

Cách thứ hai cung cấp đủ ngữ cảnh để AI giúp xây dựng phương pháp. Analyst chạy truy vấn trong warehouse được phê duyệt và chỉ chia sẻ kết quả aggregate đã qua kiểm tra nếu cần phân tích tiếp.

### 1.2. Nguyên tắc data minimization

Với mỗi trường dữ liệu, hỏi:
1. Nó có cần thiết để trả lời câu hỏi không?
2. Có thể thay bằng mô tả, nhóm, khoảng hoặc thống kê không?
3. Có thể tạo synthetic example thay cho dữ liệu thật không?
4. Nếu bỏ trường này, AI có còn giúp được không?
5. Việc chia sẻ có nằm trong mục đích và quyền được phê duyệt không?

Nếu trường không cần cho nhiệm vụ, không đưa vào prompt hoặc file đính kèm. **Không gửi dữ liệu “phòng khi AI cần”.**

### 1.3. Ngữ cảnh càng chính xác, dữ liệu càng có thể ít

Một schema mơ hồ như status, date, amount khiến AI phải đoán. Một schema có mô tả rõ:
- **booking_status_group:** Trạng thái canonical sau khi chuẩn hóa.
- **booking_confirmed_date_local:** Ngày xác nhận theo timezone của market.
- **gross_booking_value_band:** Khoảng giá trị gộp, không phải số tiền chính xác.
- **market_group:** Nhóm thị trường đủ lớn theo quy tắc disclosure.

…giúp AI đề xuất logic tốt hơn mà không cần raw rows.

## 2. Các lớp dữ liệu và mức rủi ro khi chia sẻ

Không phải mọi dữ liệu “không có tên” đều vô hại. Phân loại phải xét **nội dung, khả năng liên kết, độ hiếm, bối cảnh và công cụ nhận dữ liệu**.

### 2.1. Bốn nhóm trường thường gặp

| Nhóm | Ví dụ | Rủi ro | Cách xử lý mặc định |
| --- | --- | --- | --- |
| **Định danh trực tiếp** | Họ tên, email, số điện thoại, địa chỉ, government ID | Có thể nhận diện trực tiếp | Không gửi vào AI trừ khi có quy trình/phê duyệt cụ thể |
| **Quasi-identifiers** | Tuổi chính xác, postal code, timestamp chi tiết, market nhỏ, nghề hiếm | Kết hợp với nguồn khác có thể nhận diện | Bỏ, bucket, generalize hoặc suppress |
| **Dữ liệu hành vi/giao dịch** | Booking history, payment events, search queries, giá trị giao dịch | Có thể nhạy cảm và liên kết với một người | Chỉ aggregate hoặc dùng synthetic; theo policy |
| **Dữ liệu cấu trúc/định nghĩa** | Schema, type, grain, metric contract, data-quality rules | Thường ít rủi ro hơn nhưng vẫn có thể tiết lộ bí mật hệ thống | Chỉ chia sẻ phần cần thiết và được phép |

### 2.2. Định danh trực tiếp

Các trường có thể nhận diện một người ngay trong ngữ cảnh thông thường:
- Họ tên đầy đủ.
- Email cá nhân hoặc công việc gắn với một người.
- Số điện thoại.
- Địa chỉ nhà hoặc vị trí cụ thể.
- Số giấy tờ, tài khoản hoặc mã khách hàng có thể tra ngược.
- Ảnh khuôn mặt, giọng nói hoặc định danh sinh trắc.

Không đưa các trường này vào prompt, ví dụ, log hoặc screenshot trừ khi công cụ và quy trình được phê duyệt rõ ràng cho mục đích đó. Xóa tên khỏi một dòng không làm các trường còn lại tự động an toàn.

### 2.3. Quasi-identifiers và tổ hợp trường

Một trường riêng lẻ có thể không nhận diện ai, nhưng tổ hợp có thể rất đặc trưng:
- Market nhỏ + ngày giờ chính xác + loại xe hiếm.
- Tuổi + khu vực + nghề nghiệp.
- Một sự kiện có giá trị rất lớn + ngày cụ thể.
- Một chuỗi hành vi hiếm + thiết bị.
- Một địa điểm và thời điểm mà người khác có thể biết.

Ví dụ, “người thuê duy nhất một căn xe cổ tại một xã vào 02:13 sáng ngày lễ” có thể dễ đoán ra dù tên và ID đã bị bỏ. Đây là nguy cơ **singling out** và liên kết.

### 2.4. Văn bản tự do là vùng rủi ro cao

Các cột customer_note, support_message, driver_comment, search_query hoặc transcript có thể chứa:
- Tên, số điện thoại, email, địa chỉ.
- Thông tin sức khỏe hoặc hoàn cảnh gia đình.
- Nội dung thanh toán hoặc tài khoản.
- Thông tin của người thứ ba.
- Mô tả sự cố đủ đặc trưng để nhận diện.
- Bí mật kinh doanh hoặc trao đổi nội bộ.

Regex xóa email/số điện thoại không thể bảo đảm làm sạch mọi nội dung. Nếu cần phân tích chủ đề văn bản, ưu tiên **taxonomy, nhãn đã tổng hợp hoặc ví dụ synthetic**; dữ liệu văn bản thật chỉ được xử lý trong môi trường và quy trình được phép.

### 2.5. Dữ liệu có thể là bí mật dù không phải dữ liệu cá nhân

Schema hoặc aggregate có thể tiết lộ:
- Tên bảng/field nội bộ và kiến trúc hệ thống.
- Tên đối tác, khách hàng lớn hoặc market chưa công bố.
- Chiến lược giá, ngưỡng fraud, doanh thu và margin.
- Lỗ hổng, quy tắc phát hiện gian lận.
- Roadmap, thử nghiệm chưa công bố.
- Credential, token, connection string hoặc cấu hình truy cập.

Vì vậy, “không có PII” không đồng nghĩa “được phép gửi”. Kiểm tra cả **data classification và confidentiality**.

## 3. Phân biệt masking, pseudonymization, anonymization và synthetic data

Các khái niệm này thường bị dùng thay thế nhau, dẫn đến chia sẻ dữ liệu vượt mức.

### 3.1. Masking

Masking thay thế hoặc che một phần giá trị, ví dụ:
- nguyen@example.com → n***@example.com.
- Số điện thoại chỉ hiển thị vài chữ số cuối.
- Một phần mã booking được che.

Masking giúp giảm hiển thị trong một số giao diện, nhưng phần còn lại vẫn có thể nhận diện, pattern có thể tiết lộ giá trị, mapping có thể khôi phục và quasi-identifiers vẫn có thể tồn tại.

**Masking không tự biến raw data thành dữ liệu an toàn để gửi AI.**

### 3.2. Pseudonymization (giả danh)

Pseudonymization thay định danh thật bằng một mã khác:
- user_id=12345 → user_token=U_8F2A.
- Email được thay bằng token ổn định.
- Mapping thật–giả được giữ trong một hệ thống riêng.

Điểm quan trọng: pseudonymous data **vẫn có thể liên kết về một cá nhân** thông qua mapping, khóa, pattern hoặc nguồn khác. Nó thường vẫn phải được bảo vệ như dữ liệu cá nhân theo policy áp dụng.

Hash một email hoặc user ID không phải biện pháp anonymization chắc chắn:
- Không gian giá trị có thể đoán được.
- Hash không salt có thể bị dò từ dictionary.
- Hash ổn định cho phép nối hoạt động của cùng người qua nhiều tập dữ liệu.
- Secret/salt bị lộ làm tăng khả năng đảo ngược hoặc liên kết.

Không gửi token ổn định hoặc hashed IDs vào AI nếu không có phê duyệt rõ ràng.

### 3.3. Anonymization (khử định danh)

Anonymization nhằm giảm khả năng nhận diện một người tới mức đáp ứng tiêu chí và đánh giá rủi ro theo quy trình được áp dụng. Không có thao tác đơn giản nào như xóa cột tên là đủ.

Đánh giá cần xem:
- Khả năng singling out một người.
- Khả năng liên kết với dữ liệu công khai hoặc nội bộ khác.
- Khả năng suy ra thuộc tính nhạy cảm.
- Nhóm nhỏ, outlier và giá trị hiếm.
- Chiều thời gian và chuỗi hành vi.
- Người nhận có kiến thức bổ sung gì.
- Có thể truy cập mapping hoặc dữ liệu gốc không.

Đánh giá phải do vai trò có thẩm quyền thực hiện theo chính sách; analyst không tự gắn nhãn “anonymous” chỉ dựa trên cảm giác.

### 3.4. Synthetic data (dữ liệu tổng hợp)

Synthetic data là dữ liệu được tạo mới để minh họa cấu trúc hoặc đặc tính đã định, không sao chép trực tiếp một người hay một bản ghi thật.

Ví dụ:
- Tạo 10 dòng booking giả với market North/South, status COMPLETED/CANCELLED.
- Sinh ngày theo tuần và fee band theo phân phối giả định.
- Tạo vài trường hợp duplicate, null hoặc late-arriving để thử logic.
- Tạo dataset nhỏ phục vụ ví dụ SQL/pandas/R.

Synthetic data hữu ích cho prompt để AI viết code, minh họa schema và metric logic, kiểm thử transformation, tạo tài liệu đào tạo và tái tạo lỗi kỹ thuật mà không chia sẻ bản ghi khách.

Nhưng synthetic data **không mặc nhiên an toàn** nếu được tạo bằng cách sao chép hoặc overfit dữ liệu thật. Một mô hình sinh dữ liệu có thể ghi nhớ hoặc tái tạo các bản ghi hiếm. Cần kiểm tra quy trình sinh và mức độ gần với record gốc; khi không chắc, dùng dữ liệu hoàn toàn giả lập.

### 3.5. Bảng phân biệt ngắn

| Cách xử lý | Có mapping/khả năng liên kết? | Có phải tự động an toàn? |
| --- | --- | --- |
| Masking | Thường có phần giá trị còn lại | Không |
| Pseudonymization | Có thể có mapping hoặc token ổn định | Không |
| Anonymization | Mục tiêu là giảm khả năng nhận diện sau đánh giá | Không tự động; cần đánh giá theo ngữ cảnh |
| Synthetic data tạo độc lập | Không dựa trên record cá nhân thật | Thường phù hợp hơn, nhưng vẫn rà soát nội dung và bí mật |


## 4. Chọn đúng mức dữ liệu cần gửi: thang tối thiểu hóa

Không có một mức chia sẻ phù hợp cho mọi nhiệm vụ. Hãy chọn **mức thấp nhất vẫn đủ để AI hỗ trợ**.

### 4.1. Thang dữ liệu từ ít đến nhiều

| Mức | Nội dung cung cấp | Tình huống phù hợp | Điều kiện |
| --- | --- | --- | --- |
| **1. Câu hỏi và bối cảnh** | Mục tiêu, quyết định, giả định nghiệp vụ | Brainstorm giả thuyết, kế hoạch phân tích | Không chứa bí mật hoặc dữ liệu cá nhân |
| **2. Schema tối thiểu** | Tên trường đã chọn, type, grain, quan hệ | Viết SQL, kiểm tra join, data-quality plan | Rà soát tên nội bộ và field nhạy cảm |
| **3. Metric contract** | Tử số, mẫu số, window, eligibility, exclusions | Rà soát định nghĩa KPI, thống kê | Không kèm record cá nhân |
| **4. Aggregate đã kiểm tra** | Count/rate theo nhóm đủ lớn, thời gian đã bucket | So sánh, diễn giải, gợi ý phân tích tiếp | Suppression, anti-differencing và policy approval |
| **5. Synthetic sample** | Dòng giả lập tạo độc lập, có cấu trúc tương tự | Debug code, minh họa, kiểm thử | Không sao chép raw records; rà soát nội dung |
| **6. Mẫu dữ liệu đã khử định danh được phê duyệt** | Subset thực đã qua review | Nhiệm vụ mà schema/aggregate/synthetic không đủ | Chỉ dùng công cụ, mục đích, phạm vi và thời hạn đã phê duyệt |

Mức 6 không phải “bước tiếp theo mặc định”. Nếu không có phê duyệt rõ ràng, dừng ở schema, metric contract, aggregate hoặc synthetic sample.

### 4.2. Ghép loại câu hỏi với mức đầu vào

| Câu hỏi | Mức thường đủ | Ví dụ đầu vào |
| --- | --- | --- |
| “Viết SQL tính booking rate” | Schema + metric contract | Grain, khóa, status mapping, denominator |
| “Tại sao KPI giảm?” | Aggregate + metric contract | Trend theo tuần, market group, source status |
| “Đề xuất phân khúc” | Business context + schema + aggregate | Các dimension có thể dùng và giới hạn |
| “Debug duplicate join” | Schema + synthetic sample có duplicate | 8–12 dòng giả lập tự tạo |
| “Giải thích CI” | Metric definition + counts aggregate | Numerator, denominator mỗi arm |
| “Phân loại ghi chú hỗ trợ” | Taxonomy + synthetic text | Ví dụ giả lập, không dùng transcript thật |
| “Kiểm tra phân phối dữ liệu hiếm” | Summary thống kê và synthetic edge cases | Quantiles, missingness, outlier giả lập |
| “Điều tra một trường hợp khách cụ thể” | Thường không cần gửi AI | Xử lý trong hệ thống được phân quyền; xin review nếu thật sự cần |

### 4.3. Quy tắc dừng

Không chuyển sang dữ liệu thực cấp dòng nếu:
- Chưa xác định mục đích và người có quyền phê duyệt.
- Không biết công cụ AI được phép xử lý loại dữ liệu đó hay không.
- Chưa rõ retention, training, region, logging và connector behavior.
- Mẫu có thể chứa dữ liệu của người thứ ba.
- Không thể kiểm tra khả năng tái nhận diện.
- Câu hỏi có thể trả lời bằng schema, aggregate hoặc synthetic sample.

Nếu không chắc mức phân loại, **không gửi trước rồi hỏi sau**. Hỏi data owner, privacy/security hoặc người phụ trách công cụ AI.

## 5. Viết schema card thay vì gửi file dữ liệu

Một schema card là phần mô tả có chọn lọc về bảng. Nó nên giúp AI hiểu:
- Bảng đại diện cho đối tượng nào?
- Một dòng tương ứng với gì (grain)?
- Các trường được phép dùng có ý nghĩa gì?
- Khóa và quan hệ nào đã biết?
- Những điều gì chưa biết hoặc phải xác minh?

### 5.1. Ví dụ schema card đã tối giản

*Bảng và trường dưới đây là tên giả lập, không phải tên nội bộ.*

| Table alias | Grain | Field | Type | Meaning | Notes |
| --- | --- | --- | --- | --- | --- |
| booking_fact | Một booking canonical | booking_key | surrogate key | Khóa giả lập cho join trong ví dụ | Không gửi key thật |
| booking_fact | Một booking canonical | created_week | date bucket | Tuần tạo booking theo market local time | Không dùng timestamp chính xác |
| booking_fact | Một booking canonical | market_group | category | Nhóm thị trường đã gộp | Nhóm nhỏ đã suppress |
| booking_fact | Một booking canonical | status_group | category | CONFIRMED, COMPLETED, CANCELLED, OTHER | Mapping theo metric version |
| booking_fact | Một booking canonical | fee_band | category | LOW, MID, HIGH | Khoảng giả định, không phải giá chính xác |
| booking_fact | Một booking canonical | observation_complete | boolean | Đủ cửa sổ theo dõi outcome | Quy tắc maturity được định nghĩa riêng |

### 5.2. Phần quan hệ giữa bảng

Không cần gửi data dump để giải thích JOIN. Mô tả quan hệ:

| Alias | Quan hệ | Grain phía trái | Grain phía phải | Cảnh báo |
| --- | --- | --- | --- | --- |
| booking_fact → request_summary | Một booking có thể liên quan một hoặc nhiều request events | Booking | Request event | Aggregate/dedup về booking grain trước khi tính booking count |
| booking_fact → market_calendar | Nhiều booking thuộc một market/date | Booking | Market × date | JOIN theo local business date và market key đã chuẩn hóa |
| booking_fact → fee_definition | Mỗi booking dùng một version phí tại thời điểm xác nhận | Booking | Fee version | Cần as-of/version, tránh join với giá hiện tại |

Nếu chưa biết quan hệ 1:1 hay 1:n, ghi **“chưa xác minh”**. Đừng để AI tự giả định join key hoặc cardinality.

### 5.3. Schema card cần tránh gì?

Không đưa:
- Full production table names nếu chúng tiết lộ kiến trúc nhạy cảm và không cần thiết.
- Connection strings, credentials, project IDs, bucket names hoặc endpoint nội bộ.
- Raw user/customer/booking identifiers.
- Ví dụ field values có thể nhận diện một record.
- Comment chứa tên khách hàng/đối tác hoặc thông tin bí mật.
- Schema toàn hệ thống nếu nhiệm vụ chỉ dùng hai bảng.

Dùng alias có ý nghĩa nhưng không lộ chi tiết không cần thiết, ví dụ booking_fact, market_calendar, request_summary.

### 5.4. Prompt mẫu để AI kiểm tra schema

~~~text
Vai trò: trợ lý phân tích dữ liệu.

Câu hỏi kinh doanh:
Tính tỷ lệ booking bị hủy sau khi xác nhận theo tuần và nhóm thị trường.

Ngữ cảnh:
- Dữ liệu được phân tích trong warehouse nội bộ.
- Tôi chỉ chia sẻ metadata, metric definition và dữ liệu giả lập.
- Không có raw customer records trong prompt.

Schema card:
- booking_fact: grain một dòng cho mỗi booking canonical.
- created_week: tuần tạo theo local market calendar.
- market_group: nhóm thị trường đã được generalize.
- status_group: CONFIRMED, COMPLETED, CANCELLED, OTHER.
- observation_complete: đã đủ cửa sổ theo dõi outcome.
- booking_key: khóa giả lập; không phải ID thật.

Hãy:
1. Nêu grain và quan hệ cần xác minh.
2. Chỉ ra thông tin còn thiếu trước khi viết SQL.
3. Đề xuất logic metric và quality checks.
4. Viết SQL mẫu chỉ dựa trên trường đã nêu.
5. Đánh dấu mọi giả định; không tự tạo tên cột khác.
6. Không yêu cầu hoặc suy đoán dữ liệu nhận diện cá nhân.
~~~


## 6. Metric contract: gửi ý nghĩa chỉ số thay vì gửi record để AI tự đoán

Schema nói dữ liệu có cấu trúc gì. **Metric contract** nói chỉ số có ý nghĩa gì và được tính như thế nào. Đây thường là phần quan trọng nhất để AI viết SQL hoặc giải thích KPI đúng.

### 6.1. Các trường tối thiểu trong metric contract

| Thành phần | Câu hỏi cần trả lời |
| --- | --- |
| Metric ID/version | Chỉ số nào, phiên bản định nghĩa nào? |
| Business question | Chỉ số hỗ trợ quyết định gì? |
| Grain | Một quan sát là user, session, booking, event hay market-day? |
| Numerator | Tử số đếm gì, khóa canonical nào? |
| Denominator | Mẫu số gồm ai/cái gì, điều kiện đủ là gì? |
| Time window | Cửa sổ bắt đầu/kết thúc khi nào? |
| Timezone | Dùng UTC hay local business time? |
| Eligibility | Ai/ngày/thị trường được tính? |
| Exclusions | Test, bot, duplicate, invalid status được xử lý ra sao? |
| Maturity | Outcome cần bao lâu để được chốt? |
| Aggregation | Ratio of sums, mean of rates hay phương pháp khác? |
| Null/zero policy | Missing, not eligible và true zero khác nhau thế nào? |
| Source quality | Cần nguồn nào complete, reconciliation nào pass? |
| Owner | Ai chịu trách nhiệm định nghĩa và nguồn? |
| Limitations | Chỉ số không trả lời được câu hỏi nào? |

### 6.2. Metric contract giả định: tỷ lệ booking bị hủy

| Trường | Giá trị minh họa |
| --- | --- |
| metric_id | booking_cancel_rate_v1 |
| Grain | Market group × created week |
| Numerator | Unique canonical bookings bị hủy trong 7 ngày sau confirmation |
| Denominator | Unique confirmed bookings có đủ 7 ngày follow-up |
| Unit | Booking, không phải user |
| Time basis | Tuần tạo booking theo market local calendar |
| Exclusions | Test, duplicate, invalid booking IDs |
| Maturity | Chỉ đưa booking đã qua đủ 7 ngày quan sát |
| Aggregation | Tổng numerator / tổng denominator trên nhóm được chọn |
| Missing | Outcome chưa mature là pending, không phải chưa hủy |
| Version | v1, áp dụng cùng logic cho các arm/period |
| Limit | Không tự chứng minh nguyên nhân hủy |

Định nghĩa này giúp AI hiểu vì sao một booking vừa xác nhận hôm qua chưa thể đưa vào denominator finalized của tỷ lệ hủy 7 ngày.

### 6.3. Prompt mẫu để rà soát metric contract

~~~text
Tôi muốn rà soát metric contract, không cung cấp dữ liệu cá nhân.

Metric: booking_cancel_rate_v1
Grain: market_group × created_week
Numerator: unique confirmed bookings bị hủy trong 7 ngày sau confirmation.
Denominator: unique confirmed bookings đã đủ 7 ngày follow-up.
Aggregation: tổng numerator / tổng denominator.
Maturity: 7 ngày sau confirmation.
Missing outcome trước maturity: PENDING, không phải NOT_CANCELLED.
Excluded: test, duplicate, invalid records.

Hãy:
1. Tóm tắt metric bằng ngôn ngữ nghiệp vụ.
2. Liệt kê edge cases và ambiguity cần chốt.
3. Đề xuất test cho numerator, denominator, maturity và dedup.
4. Viết pseudo-SQL chỉ dùng các khái niệm đã nêu.
5. Nêu điều metric không thể kết luận.
6. Không tự thêm field, threshold hoặc policy.
~~~

### 6.4. Đừng gửi “metric name” mà thiếu contract

Tên “conversion rate” có thể chỉ:
- Users có booking / eligible users.
- Sessions có request / eligible sessions.
- Bookings hoàn tất / bookings xác nhận.
- Requests tạo trong cohort / requests đủ outcome window.
- Revenue / traffic.

Nếu không có denominator, grain và window, AI có thể viết code hợp cú pháp nhưng sai metric. Gửi contract là cách giảm lỗi trước khi cần gửi dữ liệu.

## 7. Aggregate an toàn hơn raw rows, nhưng vẫn cần kiểm tra disclosure

Aggregate thường giảm rủi ro vì không mô tả trực tiếp một người. Tuy vậy, một nhóm rất nhỏ hoặc một truy vấn chênh lệch giữa hai bảng tổng hợp vẫn có thể tiết lộ thông tin.

### 7.1. Ví dụ bảng aggregate để chia sẻ

*Các số liệu dưới đây hoàn toàn giả lập.*

| Week | Market group | Fee band | Confirmed bookings | Cancelled within 7d | Mature denominator |
| --- | --- | --- | ---: | ---: | ---: |
| W40 | North | LOW | 120 | 18 | 100 |
| W40 | North | MID | 240 | 24 | 220 |
| W40 | South | LOW | 160 | 16 | 140 |
| W40 | South | MID | 200 | 20 | 180 |
| W41 | North | LOW | 130 | 19 | 110 |
| W41 | North | MID | 230 | 25 | 210 |
| W41 | South | LOW | 170 | 18 | 150 |
| W41 | South | MID | 210 | 21 | 190 |

Bảng này minh họa **count theo nhóm**, không phải dữ liệu từng booking. Trước khi chia sẻ, vẫn cần xác minh:
- Mỗi ô có đủ số distinct entities theo policy không?
- Có nhóm hiếm hoặc outlier dễ nhận diện không?
- Có thể trừ hai aggregate gần nhau để suy ra một nhóm nhỏ không?
- Có thể kết hợp với một báo cáo khác hoặc dữ liệu công khai để nhận diện không?
- Có tiết lộ giá, volume hoặc market strategy bí mật không?

### 7.2. Suppression và complementary suppression

**Cell suppression** ẩn ô có số lượng nhỏ hoặc rủi ro cao. Nhưng nếu chỉ ẩn một ô và vẫn hiện tổng hàng/cột, người nhận có thể lấy tổng trừ các ô còn lại để tính ngược giá trị bị ẩn.

**Complementary suppression** ẩn thêm một hoặc nhiều ô khác để không thể suy ngược ô nhạy cảm từ tổng. Ngoài ra:
- Không phát hành nhiều lát cắt chồng lấn khiến người nhận tính hiệu số.
- Hạn chế query lặp lại trên nhóm gần giống nhau.
- Bucket thời gian, market và category khi phù hợp.
- Đánh giá cả tổng, tỷ lệ và mẫu số.
- Kiểm tra export, screenshot và drilldown giống như kiểm tra dashboard.

### 7.3. Ngưỡng nhóm nhỏ không phải một con số phổ quát

Có thể có policy đặt ngưỡng tối thiểu số cá nhân/booking khác nhau theo mục đích và loại dữ liệu. Một ví dụ đào tạo có thể giả định k=20, nhưng **k=20 không phải ngưỡng mặc định hay bảo đảm anonymization**.

Ngay cả khi một nhóm đạt k-anonymity theo một phép đo nhất định, nhóm đó vẫn có thể tiết lộ thuộc tính nếu các thành viên cùng chia sẻ một giá trị nhạy cảm hoặc người nhận đã biết thêm bối cảnh. Vì vậy, không dùng riêng một ngưỡng k để chứng nhận dữ liệu an toàn; cần đánh giá linkability, inference và các truy vấn có thể kết hợp.

Ngưỡng cần do tổ chức xác định theo:
- Loại dữ liệu và độ nhạy cảm.
- Khả năng liên kết với nguồn khác.
- Tính duy nhất của nhóm.
- Số lượng truy vấn và khả năng differencing.
- Người nhận và quyền truy cập.
- Mức độ tác động nếu tiết lộ.

Nếu policy định nghĩa k theo **distinct users**, không thay bằng số booking hoặc số event. Đơn vị đếm phải khớp với mục tiêu disclosure review; một người có nhiều giao dịch không tạo thành nhiều cá nhân độc lập.

Đừng thay ngưỡng của policy bằng con số lấy từ một bài viết hoặc câu trả lời AI.

### 7.4. Bucket và generalize

Ví dụ chuyển:
- Timestamp đến giây → tuần hoặc tháng.
- Tuổi chính xác → nhóm tuổi đủ rộng, nếu tuổi được phép sử dụng.
- Postal code → market group lớn.
- Giá chính xác → fee band.
- Loại xe hiếm → nhóm loại xe rộng.
- Hành vi từng event → số lần theo tuần.

Generalization có thể làm giảm độ chính xác phân tích. Hãy nói rõ cho AI biết trường đã được bucket, vì vậy nó không được suy ra thứ tự hoặc chênh lệch chính xác từ các nhãn khoảng.

### 7.5. Pseudocode tạo aggregate trong warehouse

Đây là ví dụ logic chạy **trong môi trường dữ liệu được phê duyệt**. Chỉ output aggregate đã qua review mới được cân nhắc chia sẻ. Tên bảng/cột là placeholder; không copy vào production mà chưa đối chiếu schema thật.

~~~sql
-- Pseudocode for an internal, approved warehouse.
-- user_key remains inside the controlled environment.
WITH eligible AS (
    SELECT
        created_week,
        market_group,
        fee_band,
        user_key,
        booking_key,
        cancelled_within_7d
    FROM approved_booking_view
    WHERE observation_complete = TRUE
      AND is_test = FALSE
),
grouped AS (
    SELECT
        created_week,
        market_group,
        fee_band,
        COUNT(DISTINCT user_key) AS distinct_users,
        COUNT(DISTINCT booking_key) AS mature_bookings,
        COUNT(DISTINCT CASE
            WHEN cancelled_within_7d THEN booking_key
        END) AS cancelled_bookings
    FROM eligible
    GROUP BY created_week, market_group, fee_band
)
SELECT
    created_week,
    market_group,
    fee_band,
    mature_bookings,
    cancelled_bookings
FROM grouped
WHERE distinct_users >= :approved_min_group_size;
~~~

**Giới hạn:** Filter số lượng ở từng cell chưa giải quyết complementary suppression, differencing, rare category, các chiều khác hoặc tổng bị lộ. Đây chỉ là một bước kỹ thuật trong quy trình disclosure review. Không gửi user_key hay booking_key ra ngoài cùng kết quả.

## 8. Tạo synthetic sample đúng cách

Khi AI cần ví dụ để viết code, hãy tạo dữ liệu giả lập **từ schema và quy tắc**, không lấy vài dòng thật rồi đổi tên.

### 8.1. Ví dụ mẫu synthetic

*Các dòng sau được tạo hoàn toàn cho bài học; key không có mapping tới người hoặc booking thật.*

| booking_key | created_week | market_group | fee_band | status_group | observation_complete |
| --- | --- | --- | --- | --- | --- |
| SYN_B001 | W40 | North | LOW | COMPLETED | TRUE |
| SYN_B002 | W40 | North | MID | CANCELLED | TRUE |
| SYN_B003 | W40 | South | LOW | CONFIRMED | FALSE |
| SYN_B004 | W41 | South | HIGH | COMPLETED | TRUE |
| SYN_B005 | W41 | North | MID | OTHER | TRUE |
| SYN_B006 | W41 | South | LOW | CANCELLED | TRUE |
| SYN_B007 | W42 | North | HIGH | CONFIRMED | FALSE |
| SYN_B008 | W42 | South | MID | COMPLETED | TRUE |

Mẫu này giúp kiểm tra categorical values có đúng domain không, outcome chưa mature có bị tính nhầm thành không hủy không, query có xử lý NULL/pending đúng không, JOIN theo grain có làm nhân bản không và code có phụ thuộc vào trường không tồn tại không.

Nó **không** giúp ước lượng cancellation rate thực tế vì phân phối và tần suất được dựng để minh họa.

### 8.2. Python tạo dữ liệu synthetic từ đầu

~~~python
import pandas as pd

# Entirely invented records. No source file or customer row is read.
synthetic = pd.DataFrame([
    ["SYN_B001", "W40", "North", "LOW",  "COMPLETED", True],
    ["SYN_B002", "W40", "North", "MID",  "CANCELLED", True],
    ["SYN_B003", "W40", "South", "LOW",  "CONFIRMED", False],
    ["SYN_B004", "W41", "South", "HIGH", "COMPLETED", True],
    ["SYN_B005", "W41", "North", "MID",  "OTHER", True],
    ["SYN_B006", "W41", "South", "LOW",  "CANCELLED", True],
    ["SYN_B007", "W42", "North", "HIGH", "CONFIRMED", False],
    ["SYN_B008", "W42", "South", "MID",  "COMPLETED", True],
], columns=[
    "booking_key", "created_week", "market_group",
    "fee_band", "status_group", "observation_complete"
])

assert synthetic["booking_key"].is_unique
assert synthetic["booking_key"].str.startswith("SYN_").all()
assert set(synthetic["status_group"]).issubset({
    "CONFIRMED", "COMPLETED", "CANCELLED", "OTHER"
})
assert synthetic["observation_complete"].dtype == bool

# Pending outcomes are not silently treated as non-cancellations.
mature = synthetic.loc[synthetic["observation_complete"]].copy()
assert len(mature) == 6
print(synthetic.to_string(index=False))
~~~

### 8.3. R base tạo cùng cấu trúc synthetic

~~~r
synthetic <- data.frame(
  booking_key=c(
    "SYN_B001","SYN_B002","SYN_B003","SYN_B004",
    "SYN_B005","SYN_B006","SYN_B007","SYN_B008"
  ),
  created_week=c(
    "W40","W40","W40","W41","W41","W41","W42","W42"
  ),
  market_group=c(
    "North","North","South","South",
    "North","South","North","South"
  ),
  fee_band=c(
    "LOW","MID","LOW","HIGH","MID","LOW","HIGH","MID"
  ),
  status_group=c(
    "COMPLETED","CANCELLED","CONFIRMED","COMPLETED",
    "OTHER","CANCELLED","CONFIRMED","COMPLETED"
  ),
  observation_complete=c(
    TRUE,TRUE,FALSE,TRUE,TRUE,TRUE,FALSE,TRUE
  ),
  stringsAsFactors=FALSE
)

stopifnot(
  nrow(synthetic)==8L,
  !anyDuplicated(synthetic$booking_key),
  all(grepl("^SYN_",synthetic$booking_key)),
  all(synthetic$status_group %in%
    c("CONFIRMED","COMPLETED","CANCELLED","OTHER"))
)

mature <- synthetic[
  synthetic$observation_complete,
  ,
  drop=FALSE
]
stopifnot(nrow(mature)==6L)

print(synthetic)
~~~

### 8.4. Không tạo synthetic bằng cách “xáo trộn” một vài record thật

Các cách sau vẫn có thể để lộ dữ liệu:
- Thay tên nhưng giữ nguyên timestamp, location và hành vi hiếm.
- Dịch ngày vài giờ nhưng giữ pattern giao dịch đặc trưng.
- Thay ID bằng hash ổn định.
- Shuffle một cột trong khi các cột khác giữ nguyên quan hệ nhận diện.
- Lấy outlier thật làm “ví dụ thú vị”.
- Dùng mô hình sinh dữ liệu mà chưa kiểm tra memorization hoặc record similarity.

Cách an toàn hơn cho ví dụ học tập là tạo record mới theo domain và logic đã mô tả, hoặc dùng công cụ synthetic-data được phê duyệt có quy trình đánh giá riêng.

## 9. Thiết kế prompt để AI làm việc trong phạm vi dữ liệu cho phép

Một prompt tốt cần chỉ rõ **mục đích, đầu vào được phép, việc AI được làm, điều không được suy đoán và cách kiểm chứng**.

### 9.1. Prompt khung

~~~text
Mục tiêu nghiệp vụ:
[Viết câu hỏi và quyết định cần hỗ trợ.]

Phạm vi dữ liệu được chia sẻ:
- Chỉ schema, metric contract, aggregate đã được review
  và/hoặc synthetic sample.
- Không có raw personal records, stable identifiers,
  free-text customer content, secrets hoặc credentials.

Metric contract:
[Grain, numerator, denominator, window, eligibility,
exclusions, maturity, aggregation, null policy.]

Schema:
[Chỉ liệt kê trường cần thiết và ý nghĩa.]

Nhiệm vụ:
[Ví dụ: rà soát logic SQL, đề xuất QA checks,
giải thích chênh lệch hoặc lập kế hoạch phân tích.]

Ràng buộc:
1. Chỉ dùng thông tin đã cung cấp.
2. Không tự tạo tên field, join key hoặc business rule.
3. Nếu thiếu thông tin, hỏi lại hoặc ghi rõ giả định.
4. Không cố nhận diện người, tái dựng record hay suy ra
   thông tin nhạy cảm từ các nhóm nhỏ.
5. Phân biệt fact, hypothesis và recommendation.
6. Nêu giới hạn của kết quả và các bước kiểm chứng.

Đầu ra:
[Định dạng, độ sâu, người nhận và tiêu chí chấp nhận.]
~~~

### 9.2. Prompt nhờ AI viết SQL

~~~text
Từ schema card và metric contract bên dưới, hãy viết
PostgreSQL query dạng mẫu để tính metric theo tuần.

Không có dữ liệu thật trong prompt. Các alias và field
là tên giả lập.

Yêu cầu:
- Trước khi viết SQL, tóm tắt grain và join assumptions.
- Chỉ dùng field được liệt kê.
- Aggregate từng nguồn về đúng grain trước khi JOIN.
- Phân biệt PENDING, NULL và true zero.
- Không tính outcome chưa đủ maturity.
- Thêm quality checks cho duplicate, null, denominator
  và coverage.
- Đánh dấu placeholder cần analyst xác minh.
- Không giả định query đã được chạy hay dữ liệu đã đúng.

Schema card:
[Paste schema đã tối giản]

Metric contract:
[Paste định nghĩa metric]
~~~

### 9.3. Prompt nhờ AI giải thích aggregate

~~~text
Tôi cung cấp bảng aggregate đã được review và không có
record cá nhân.

Hãy:
1. Mô tả xu hướng bằng đúng phạm vi và kỳ dữ liệu.
2. Tính lại các tỷ lệ từ numerator/denominator.
3. Nêu nhóm nào có sample nhỏ hoặc bị suppress.
4. Đề xuất tối đa ba giả thuyết cần kiểm tra.
5. Phân biệt mô tả và kết luận nhân quả.
6. Không suy ra dữ liệu của ô bị ẩn.
7. Không ước lượng lại giá trị suppressed từ totals.
8. Nêu câu hỏi cần data owner xác minh.

Bảng aggregate:
[Paste only approved aggregate]
~~~

### 9.4. Prompt nhờ AI tạo synthetic test cases

~~~text
Dựa trên schema và metric contract giả lập,
hãy tạo 12 dòng synthetic data hoàn toàn mới.

Điều kiện:
- Không sao chép hoặc biến đổi record từ dữ liệu thật.
- ID chỉ dùng prefix SYN_ và không có mapping.
- Có case hợp lệ, duplicate, NULL, pending maturity,
  invalid category và boundary date.
- Không đưa email, phone, address, exact location
  hoặc free-text customer details.
- Đánh dấu rõ mọi dòng là synthetic.
- Giải thích test nào mỗi dòng giúp kiểm tra.

Schema:
[Paste schema tối thiểu]
~~~

### 9.5. Prompt không thay thế quyền phê duyệt

Dòng “không có dữ liệu cá nhân” trong prompt chỉ mô tả điều bạn đã kiểm tra; nó **không chứng minh** file đính kèm không chứa dữ liệu cá nhân. Tương tự, yêu cầu AI “không lưu dữ liệu” không thay đổi hợp đồng, cấu hình hoặc chính sách của công cụ. Việc phê duyệt phải diễn ra theo quy trình thực tế trước khi gửi dữ liệu.


## 10. Kiểm tra công cụ AI trước khi gửi nội dung

Một prompt tối giản vẫn có thể đi vào một công cụ không được phép xử lý dữ liệu nội bộ. **Mức độ nhạy cảm của dữ liệu và mức phê duyệt của công cụ phải được kiểm tra riêng.**

### 10.1. Những điều cần xác minh

| Hạng mục | Câu hỏi cần hỏi |
| --- | --- |
| Approved use | Công cụ/model/workspace này có được tổ chức phê duyệt cho mục đích phân tích đang làm không? |
| Data classification | Loại dữ liệu nào được phép nhập? Có giới hạn với confidential, personal hoặc regulated data không? |
| Processing purpose | Dữ liệu được dùng đúng mục đích đã phê duyệt hay có thể bị dùng cho mục đích khác? |
| Retention | Prompt, file, output, logs và backup được lưu bao lâu? |
| Model training/improvement | Dữ liệu có thể được dùng để cải thiện model không? Điều kiện opt-in/opt-out là gì? |
| Region and transfer | Dữ liệu được xử lý/lưu ở đâu? Có transfer/subprocessor nào cần xem xét? |
| Access control | Ai có thể xem conversation, file, output và logs? |
| Connectors/tools | Công cụ có thể đọc Drive, warehouse, browser, local files hoặc app khác không? Quyền đó có cần cho nhiệm vụ không? |
| Sharing | Link chia sẻ, team workspace và quyền export được kiểm soát thế nào? |
| Deletion | Có thể xóa prompt/file/output theo policy và thời hạn nào? |
| Incident process | Báo ai nếu lỡ gửi nhầm dữ liệu hoặc phát hiện nội dung nhạy cảm? |

Không giả định mọi gói, workspace hoặc model có cùng cấu hình. Hãy kiểm tra **đúng sản phẩm, tài khoản, cài đặt và hợp đồng** mà tổ chức đang sử dụng. Nếu không tìm được câu trả lời hoặc công cụ chưa được duyệt, chỉ dùng metadata/synthetic được phép hoặc hỏi người phụ trách.

### 10.2. Connector và quyền truy cập gián tiếp

Một AI assistant có thể được kết nối với nguồn dữ liệu, file, ứng dụng hoặc browser. Khi đó, rủi ro không chỉ nằm ở phần văn bản bạn dán:
- Prompt có thể yêu cầu AI tìm file trong Drive.
- Connector có thể truy xuất tài liệu mà người dùng được cấp quyền.
- File đính kèm có thể chứa hidden sheets, comments hoặc metadata.
- Screenshot có thể lộ tên người, notification, URL nội bộ.
- Output có thể trích lại nội dung nhạy cảm từ nguồn đã truy cập.

Chỉ kết nối nguồn cần thiết, dùng quyền tối thiểu và kiểm tra file/connector được phép sử dụng cho mục đích đó. Không cấp quyền rộng chỉ để AI “tự tìm mọi thứ”.

### 10.3. Không dùng lời hứa trong prompt làm kiểm soát bảo mật

Các câu như:
- “Đừng lưu dữ liệu.”
- “Không chia sẻ với ai.”
- “Hãy quên thông tin này sau khi trả lời.”
- “Dữ liệu đã ẩn danh, cứ sử dụng.”

…không thay đổi retention policy, quyền truy cập, logging hoặc hợp đồng của công cụ. Kiểm soát phải nằm ở **công cụ được duyệt, cấu hình, quyền, quy trình và mức dữ liệu gửi vào**.

### 10.4. Khi nào phải dừng và escalte?

Dừng trước khi gửi nếu:
- File có thể chứa dữ liệu cá nhân hoặc bí mật chưa phân loại.
- Không rõ công cụ AI có được phép xử lý dữ liệu đó không.
- Cần gửi dữ liệu nhạy cảm chỉ để AI viết code hoặc giải thích công thức.
- Có raw free text, transcript, ảnh, âm thanh hoặc file hỗn hợp chưa rà soát.
- Không thể xác định người nhận, retention hoặc connector scope.
- AI yêu cầu thêm nhiều trường cá nhân không có trong metric contract.

Liên hệ data owner, privacy/security hoặc quản trị công cụ AI theo quy trình nội bộ. Không tự mở rộng quyền hoặc tự phê duyệt ngoại lệ.

## 11. Quy trình chia sẻ dữ liệu theo từng bước

Quy trình này có thể áp dụng trước mọi yêu cầu phân tích có AI hỗ trợ.

### Bước 1 — Chốt mục đích và đầu ra

Ghi một câu:
- Câu hỏi nghiệp vụ.
- Quyết định sẽ được hỗ trợ.
- Loại đầu ra cần AI tạo (SQL draft, QA plan, explanation, code skeleton, hypothesis).
- Ai sẽ review output.

Ví dụ: “Rà soát logic metric booking cancellation theo tuần và đề xuất quality checks; analyst sẽ chạy SQL trong warehouse.”

### Bước 2 — Xác định dữ liệu tối thiểu

Liệt kê đầu vào thật sự cần:
- Schema của 2–3 bảng liên quan.
- Metric contract.
- Quan hệ/keys đã xác minh.
- Aggregate đã qua disclosure review nếu cần minh họa.
- Synthetic sample nếu cần test edge cases.

Không đính kèm export đầy đủ để AI tự tìm thông tin.

### Bước 3 — Phân loại và kiểm tra bí mật

Rà soát:
- Direct identifiers.
- Quasi-identifiers và nhóm hiếm.
- Sensitive attributes và free text.
- Stable/pseudonymous IDs.
- Secrets, credentials, tokens, internal URLs.
- Thông tin bí mật về đối tác, giá, chiến lược hoặc lỗ hổng.

Nếu không thể phân loại một trường, bỏ trường đó khỏi payload và hỏi data owner.

### Bước 4 — Biến đổi trong môi trường được kiểm soát

Thực hiện trước khi mở công cụ AI:
- Generalize timestamp thành tuần/tháng.
- Bucket market, giá hoặc nhóm thuộc tính khi policy cho phép.
- Aggregate về đúng grain.
- Suppress small cells và xem xét complementary suppression.
- Tạo synthetic rows độc lập.
- Loại comments, hidden columns, metadata và file tabs không liên quan.

Không gửi raw data cho AI để nhờ AI tự khử định danh. Quá trình biến đổi phải xảy ra trong môi trường được kiểm soát **trước khi dữ liệu rời khỏi ranh giới được phép**.

### Bước 5 — Kiểm tra công cụ và payload cuối cùng

Xác minh tool/workspace được duyệt, quyền, retention, connector, training settings và mục đích. Mở lại chính nội dung sắp gửi:
- Prompt text.
- File đính kèm.
- Sheet/tab/hidden columns.
- Screenshot và metadata.
- Các trường đã bucket/suppress.
- Có record cá nhân hoặc secret nào còn sót không?

Kiểm tra payload cuối cùng, không chỉ file nguồn ban đầu.

### Bước 6 — Yêu cầu AI làm nhiệm vụ có giới hạn

Prompt nên:
- Nêu rõ schema và metric definition.
- Yêu cầu AI liệt kê giả định.
- Cấm tự tạo field/key/business rule.
- Yêu cầu đánh dấu chỗ chưa biết.
- Giới hạn đầu ra theo nhiệm vụ.
- Yêu cầu không suy diễn hoặc cố nhận diện cá nhân.

### Bước 7 — Kiểm chứng trong môi trường nội bộ

Không coi output AI là kết quả đã được xác nhận:
- Analyst kiểm tra SQL và chạy trên môi trường được phê duyệt.
- Đối chiếu counts/rates với nguồn chuẩn.
- Kiểm tra grain, join cardinality, null, duplicates và maturity.
- Kiểm tra code, package, file access và network behavior.
- Đánh giá giả thuyết và causal assumptions.
- Reviewer phê duyệt kết luận trước khi chia sẻ.

### Bước 8 — Lưu dấu vết phù hợp và xử lý dữ liệu sau nhiệm vụ

Theo policy, ghi lại:
- Mục đích và người sở hữu nhiệm vụ.
- Công cụ/workspace được dùng.
- Loại đầu vào đã chia sẻ (schema, aggregate, synthetic).
- Metric version và as-of nếu có.
- Reviewer và phiên bản output được dùng.
- Quy định lưu/xóa file, conversation và artifact.

Không lưu raw prompt hoặc output chứa dữ liệu nhạy cảm ở nơi không được phép. Nếu phát hiện gửi nhầm, thực hiện incident process ngay; không tự cho rằng xóa message là đã xử lý xong.

### 11.1. Luồng quyết định rút gọn

~~~text
Câu hỏi phân tích
       |
       v
AI có cần xem dữ liệu cấp dòng không?
       |
       +-- Không --> Schema + metric contract
       |                 |
       |                 v
       |            Còn cần minh họa?
       |                 |
       |                 +-- Có --> Synthetic sample
       |                 |
       |                 +-- Không --> Gửi tối thiểu
       |
       +-- Có --> Có cách aggregate/generalize/synthetic?
                         |
                         +-- Có --> Dùng mức ít dữ liệu hơn
                         |
                         +-- Không --> Data owner + Privacy/Security review
                                          |
                                          v
                               Công cụ và mục đích được duyệt?
                                          |
                                +---------+---------+
                                |                   |
                               Không                Có
                                |                   |
                             Dừng/chờ       Phê duyệt đúng phạm vi,
                                            giới hạn payload và review
~~~

## 12. Kiểm chứng output AI và tránh lỗi phân tích

AI có thể viết SQL hợp cú pháp nhưng sai grain, nhầm denominator, tự đặt business rule hoặc diễn giải correlation như causation. Việc gửi ít dữ liệu hơn không loại bỏ lỗi mô hình; analyst phải kiểm tra output độc lập.

### 12.1. Các lỗi thường gặp

| Lỗi output AI | Vì sao nguy hiểm | Cách kiểm tra |
| --- | --- | --- |
| Tự tạo cột không có trong schema | Query không chạy hoặc dùng sai ý nghĩa | Đối chiếu từng field với schema card |
| Tự giả định khóa join | Fanout hoặc mất dòng | Kiểm tra cardinality và unmatched keys |
| Đếm event thay vì entity | KPI bị nhân bản | Kiểm tra grain, canonical ID và dedup |
| Dùng booking completion date thay request cohort | Sai cửa sổ chuyển đổi | Kiểm tra event timeline và cohort definition |
| Xem PENDING là zero | KPI thấp giả | Tách missing, pending, not eligible, true zero |
| Dùng timestamp ingest làm event date | Gán sai kỳ | Phân biệt event-time và processing-time |
| Tính average rate thay ratio of sums | Trọng số sai | Xác minh aggregation contract |
| Bỏ suppression hoặc nhóm nhỏ | Có nguy cơ disclosure | Chạy disclosure review trên output |
| Suy ra giá trị ô bị ẩn | Phá suppression | Cấm differencing/reconstruction |
| Kết luận nhân quả từ correlation | Khuyến nghị sai | Xem design, confounders và assumptions |
| Bịa nguồn hoặc kết quả đã chạy | Người đọc tưởng đã xác minh | Yêu cầu code/result provenance |
| Đề xuất gửi thêm raw rows | Tăng exposure không cần thiết | Quay về schema/aggregate/synthetic |

### 12.2. Kiểm tra code trước khi chạy

Với SQL:
- Chỉ dùng alias/field đã xác minh.
- Kiểm tra JOIN keys, join type và cardinality.
- Aggregate trước khi join nếu grain khác nhau.
- Dùng date window và timezone đúng contract.
- Kiểm tra NULL/zero, duplicates và incomplete outcomes.
- Tránh query export raw data hoặc chọn tất cả cột.
- Không chạy lệnh ghi/xóa hoặc thay đổi production khi chưa có quy trình.

Với Python/R:
- Đọc đúng file và đúng path trong môi trường được phê duyệt.
- Kiểm tra package, version và nguồn dữ liệu.
- Không chạy code AI đề xuất có network/file access không cần thiết.
- Kiểm tra secrets, token hoặc đường dẫn nội bộ trong output/log.
- Xác minh phép tính bằng ví dụ nhỏ hoặc test.
- Giữ data processing ở môi trường nội bộ; chỉ xuất aggregate đã review.

### 12.3. AI không thể tự chứng nhận dữ liệu đã ẩn danh

Không chấp nhận kết luận chỉ vì AI nói:
- “Dữ liệu này không nhận diện được ai.”
- “Hash là đủ an toàn.”
- “Nhóm này có nhiều người nên không có rủi ro.”
- “Không có email nên không có PII.”
- “Tôi đã loại hết thông tin nhạy cảm.”

AI không biết toàn bộ dữ liệu phụ trợ, quyền truy cập, mapping nội bộ, người nhận và khả năng liên kết. Đánh giá disclosure phải dựa vào **ngữ cảnh thực và người có thẩm quyền**, không phải lời xác nhận của model.

### 12.4. Privacy-preserving techniques không phải nút bật an toàn

Một số kỹ thuật có thể hữu ích:
- Generalization/bucketing.
- Suppression và complementary suppression.
- Aggregation và query controls.
- Differential privacy.
- Secure enclave hoặc môi trường phân tích kiểm soát.
- Synthetic data được đánh giá độc lập.

Mỗi kỹ thuật có assumptions, trade-offs và cách triển khai riêng. Ví dụ, differential privacy cần định nghĩa contribution bounds, privacy budget, composition và cơ chế noise; không thể thêm nhiễu tùy ý rồi gọi output là differential privacy. Chỉ dùng phương pháp được tổ chức phê duyệt và có reviewer phù hợp.

## 13. Case thực hành: nhờ AI phân tích tỷ lệ hủy mà không gửi dữ liệu khách

*Case này giả định độc lập. Tất cả dữ kiện và tên alias dưới đây là synthetic.*

### 13.1. Câu hỏi nghiệp vụ

“Trong sáu tuần gần nhất, tỷ lệ booking bị hủy sau xác nhận có tăng ở một số market group không? Nhóm muốn xác định hướng kiểm tra tiếp theo.”

### 13.2. Đầu vào có thể gửi

**Schema tối giản:**
- created_week: tuần tạo booking theo market local time.
- market_group: nhóm thị trường đã generalize.
- fee_band: LOW/MID/HIGH.
- confirmed_bookings: số booking canonical đã xác nhận.
- cancelled_within_7d: số booking bị hủy trong 7 ngày sau xác nhận.
- mature_denominator: số booking đã đủ cửa sổ theo dõi.
- source_status: COMPLETE/PARTIAL.

**Metric contract:**
- Grain: market_group × created_week.
- Numerator: cancelled_within_7d.
- Denominator: mature_denominator.
- Rate: numerator / denominator.
- Chỉ dùng nhóm source_status=COMPLETE.
- Aggregate nhiều tuần bằng ratio of sums.
- Không tính nhóm bị suppress hoặc chưa mature.
- Chỉ mô tả chênh lệch; không kết luận nguyên nhân.

**Aggregate synthetic:**

| Week | Market group | Mature denominator | Cancelled within 7d | Source |
| --- | --- | ---: | ---: | --- |
| W40 | North | 100 | 18 | COMPLETE |
| W40 | South | 140 | 16 | COMPLETE |
| W41 | North | 110 | 19 | COMPLETE |
| W41 | South | 150 | 18 | COMPLETE |
| W42 | North | 120 | 20 | COMPLETE |
| W42 | South | 160 | 19 | COMPLETE |

Không có user ID, booking ID, exact location, email, phone hay free text. Các ô giả định đủ điều kiện disclosure theo policy đào tạo; production vẫn phải đánh giá tổng và các truy vấn chồng lấn.

### 13.3. Những điều AI có thể giúp

- Tính lại tỷ lệ từng market/week.
- Đề xuất query ratio of sums.
- Gợi ý kiểm tra completeness và maturity.
- Đề xuất biểu đồ trend phù hợp.
- Đưa ra giả thuyết: thay đổi mix fee band, nguồn traffic, chính sách hủy hoặc supply.
- Viết kế hoạch kiểm định tiếp theo.

### 13.4. Những điều AI không thể kết luận từ bảng này

- Market North có “khách kém chất lượng”.
- Phí cao là nguyên nhân hủy.
- Một thay đổi sản phẩm gây tăng cancellation.
- Một khách cụ thể đã hủy.
- Nhóm market khác nhau có ý nghĩa thống kê nếu chưa có uncertainty/design phù hợp.
- Các số liệu là kết quả production thực tế.

### 13.5. Prompt thực hành

~~~text
Tôi cung cấp aggregate synthetic theo market/week.
Metric là cancelled bookings within 7 days / mature
confirmed bookings. Chỉ các dòng COMPLETE mới được tính.

Hãy:
1. Tính rate theo từng market/week.
2. Tính pooled rate theo market trên toàn bộ tuần.
3. Kiểm tra arithmetic và denominator.
4. Nêu điều có thể mô tả từ dữ liệu.
5. Đề xuất ba giả thuyết tiếp theo cần kiểm tra.
6. Không suy ra nguyên nhân, không tạo segment mới,
   không tái dựng ô bị ẩn và không yêu cầu raw customer rows.
7. Liệt kê dữ liệu bổ sung ở mức aggregate/schema tối thiểu
   nếu cần phân biệt các giả thuyết.

Mọi số liệu trong prompt là synthetic, không phải production.
~~~

### 13.6. Cách tự kiểm tra phép tính

North:
\[
\frac{18+19+20}{100+110+120}
=\frac{57}{330}
\approx17,27\%.
\]

South:
\[
\frac{16+18+19}{140+150+160}
=\frac{53}{450}
\approx11,78\%.
\]

Đây là tỷ lệ tổng hợp mô tả trên aggregate synthetic. Không suy ra North có nguyên nhân hủy cao hơn vì market composition, fee mix, customer mix, policy hoặc các yếu tố khác chưa được kiểm soát.


## 14. Bài tập độc lập: chọn dữ liệu đầu vào và rà soát nguy cơ chia sẻ

*Bài tập này độc lập với case North/South ở phần 13. Mọi dữ kiện là synthetic để thực hành; không cộng hai case.*

Một analyst cần nhờ AI hỗ trợ đánh giá xu hướng hủy booking. Nhóm đã chuẩn bị bảng aggregate giả lập sau:

| Week | Market group | Mature denominator | Cancelled within 7d | Source status |
| --- | --- | ---: | ---: | --- |
| W50 | West | 80 | 8 | COMPLETE |
| W51 | West | 100 | 15 | COMPLETE |
| W52 | West | 120 | 18 | COMPLETE |
| W50 | East | 90 | 9 | COMPLETE |
| W51 | East | 110 | 11 | COMPLETE |
| W52 | East | 130 | 13 | COMPLETE |
| W52 | Rare segment | SUPPRESSED | SUPPRESSED | COMPLETE |

Bảng aggregate đã bỏ direct identifiers. Tuy nhiên, người sở hữu dữ liệu chưa xác nhận khả năng differencing với báo cáo theo device và fee band. Policy ví dụ cho bài tập quy định ngưỡng tối thiểu **k=20 distinct users** cho một cell; đây chỉ là ngưỡng giả định của bài, không phải quy tắc phổ quát.

### Phần A — Chọn mức dữ liệu

1. Nếu mục tiêu là nhờ AI viết SQL tính cancellation rate theo tuần, nên gửi những thông tin nào?
2. Nếu mục tiêu là giải thích xu hướng West và East, cần thêm loại đầu vào nào?
3. Nếu mục tiêu là debug logic xử lý NULL/PENDING, nên gửi raw rows hay synthetic sample?
4. Có nên gửi pseudonymous user IDs ổn định để AI nối các hành vi qua nhiều bảng không? Vì sao?
5. Bảng aggregate trên có thể gửi ngay không? Điều gì còn cần review?
6. Nếu AI yêu cầu “gửi thêm 20 dòng raw booking để hiểu vấn đề”, analyst nên làm gì?
7. Một cell có 9 distinct users nhưng status COMPLETE. Có được công bố chỉ vì nguồn đã complete không?
8. Vì sao ẩn một ô nhưng vẫn hiện tổng hàng/cột có thể chưa đủ?

### Phần B — Tính và diễn giải aggregate

9. Tính pooled cancellation rate của West trong ba tuần.
10. Tính pooled cancellation rate của East trong ba tuần.
11. Tính chênh lệch mô tả West so với East theo điểm phần trăm.
12. Tính pooled rate toàn bộ sáu dòng West/East.
13. Có thể kết luận West có nguyên nhân hủy cao hơn East không?
14. Nêu ít nhất ba yếu tố cần kiểm tra trước khi đề xuất nguyên nhân.
15. Nếu một tuần có source status PARTIAL, có nên tự điền cancelled=0 không?

### Phần C — Viết prompt và kiểm soát đầu ra

16. Viết prompt ngắn yêu cầu AI rà soát metric contract mà không yêu cầu raw rows.
17. Viết prompt yêu cầu AI đề xuất ba giả thuyết nhưng phải phân biệt mô tả và nhân quả.
18. Nêu ba quy tắc AI phải tuân thủ khi viết SQL từ schema card.
19. Nếu AI suy ra giá trị ô SUPPRESSED từ các tổng, cần xử lý output đó thế nào?
20. Nếu AI khẳng định “đã anonymize hoàn toàn”, cần hỏi ai hoặc kiểm tra gì?
21. Nêu tối thiểu năm điều phải xác minh về công cụ/workspace trước khi gửi aggregate nội bộ.
22. Viết một câu kết luận đúng cho người quản lý, có số liệu và giới hạn.

**Tự giải trước khi xem lời giải.** Chú ý rằng source COMPLETE không đồng nghĩa một cell tự động đủ điều kiện disclosure; dữ liệu aggregate vẫn có thể bị liên kết hoặc suy ngược.

## 15. Lời giải tự đối chiếu

### 15.1. Chọn mức dữ liệu

**1. Viết SQL:** Schema tối thiểu + metric contract. Cần grain, numerator, denominator, event window, maturity, exclusions, timezone và alias đã xác minh. Không cần raw user/booking records.

**2. Giải thích xu hướng:** Aggregate đã được disclosure review, cùng metric contract, source status và context cần thiết. Nếu muốn phân tích thêm, có thể cung cấp các nhóm rộng như market_group hoặc fee_band đã được phê duyệt.

**3. Debug NULL/PENDING:** Synthetic sample tự tạo có các case NULL, PENDING, duplicate và boundary. Không cần raw rows.

**4. Pseudonymous user IDs:** Không gửi mặc định. Token ổn định có thể liên kết hành vi xuyên bảng, và mapping hoặc nguồn khác có thể tái nhận diện. Chỉ cân nhắc trong môi trường/mục đích được phê duyệt rõ ràng; nếu không, giữ join trong warehouse và chia sẻ aggregate.

**5. Aggregate có thể gửi ngay không?** Chưa. Cần kiểm tra cell suppression, complementary suppression, differencing với báo cáo device/fee band, rare category, confidentiality và công cụ AI được duyệt.

**6. AI yêu cầu raw rows:** Không gửi theo yêu cầu của model. Hỏi AI nêu chính xác trường hợp kỹ thuật cần kiểm tra, rồi tạo synthetic edge cases hoặc aggregate bổ sung. Nếu dữ liệu thật thực sự cần thiết, phải có data owner/privacy/security review và công cụ/phạm vi được phê duyệt trước.

**7. Cell có 9 distinct users:** Không. Theo ngưỡng giả định k=20, cell này cần suppression hoặc generalization; source completeness không phải disclosure approval.

**8. Tổng có thể làm lộ ô bị ẩn:** Người nhận có thể lấy tổng trừ các ô được hiển thị để suy ra giá trị còn thiếu. Cần complementary suppression hoặc kiểm soát truy vấn/lát cắt chồng lấn.

### 15.2. Tính toán aggregate

**9. West:**

\[
Rate_{West}
=\frac{8+15+18}{80+100+120}
=\frac{41}{300}
\approx\boxed{13,67\%}.
\]

**10. East:**

\[
Rate_{East}
=\frac{9+11+13}{90+110+130}
=\frac{33}{330}
=\boxed{10,00\%}.
\]

**11. Chênh lệch mô tả:**

\[
13,67\%-10,00\%
=\boxed{+3,67\text{ điểm phần trăm}}.
\]

**12. Pooled rate West + East:**

\[
Rate_{all}
=\frac{41+33}{300+330}
=\frac{74}{630}
\approx\boxed{11,75\%}.
\]

Các phép tính này chỉ áp dụng cho sáu cell aggregate synthetic đã cho; cell Rare segment bị suppress không được đưa vào phép tính nếu không có quyền/logic hợp lệ để kết hợp. Nếu muốn tổng toàn population bao gồm cell bị ẩn, phải tính trong môi trường được kiểm soát theo policy và chỉ phát hành kết quả đã được disclosure review.

**13. Có kết luận West có nguyên nhân hủy cao hơn không?** Không. Đây là chênh lệch mô tả giữa hai market group trong aggregate synthetic, chưa điều chỉnh composition hoặc yếu tố gây nhiễu.

**14. Yếu tố cần kiểm tra:** Fee band mix, device/channel mix, loại booking, chính sách hủy, mùa vụ, nguồn traffic, availability/supply, thay đổi giá, source completeness và metric version. Cần chọn các chiều phù hợp, đủ quyền và đủ kích thước nhóm.

**15. Source PARTIAL:** Không tự điền cancelled=0. Giữ trạng thái partial/pending, chặn rate finalized hoặc ghi rõ bản provisional trong một luồng riêng được phép.

### 15.3. Prompt và kiểm soát đầu ra

**16. Prompt rà soát metric contract:**

~~~text
Rà soát metric booking_cancel_rate_v1.
Grain: market_group × created_week.
Numerator: unique confirmed bookings bị hủy trong 7 ngày.
Denominator: confirmed bookings đã đủ 7 ngày follow-up.
Chỉ tính source COMPLETE; PENDING không phải zero.
Tôi chỉ cung cấp schema và aggregate đã review, không có raw rows.

Hãy chỉ ra ambiguity, đề xuất quality checks và viết
pseudo-SQL dùng đúng field đã liệt kê. Đánh dấu giả định,
không tự tạo join key hoặc policy.
~~~

**17. Prompt giả thuyết:**

~~~text
Dựa trên aggregate đã được review, hãy mô tả chênh lệch
West/East và đề xuất tối đa ba giả thuyết cần kiểm tra.
Với mỗi giả thuyết, ghi:
- Quan sát nào gợi ý giả thuyết.
- Dữ liệu aggregate/schema tối thiểu cần kiểm tra thêm.
- Yếu tố gây nhiễu có thể có.
- Phân tích hoặc thiết kế kiểm định phù hợp.

Không khẳng định nguyên nhân từ mô tả; không suy ra ô bị
suppressed; không yêu cầu raw customer records.
~~~

**18. Ba quy tắc khi viết SQL:** Chỉ dùng field có trong schema; aggregate đúng grain trước khi JOIN và xác minh cardinality; giữ riêng NULL/PENDING/true zero và chỉ tính outcome đã mature. Có thể bổ sung quality tests cho duplicate, denominator, coverage.

**19. AI suy ra ô SUPPRESSED:** Không dùng hoặc phát tán giá trị suy ngược. Loại bỏ phần tái dựng khỏi báo cáo, ghi nhận output có nguy cơ disclosure theo quy trình, kiểm tra các tổng/lát cắt đã chia sẻ và báo privacy/data owner nếu cần. Không cố kiểm chứng bằng cách gửi thêm dữ liệu nhạy cảm.

**20. AI nói “đã anonymize”:** Không xem câu trả lời đó là chứng nhận. Hỏi data owner/privacy/security hoặc reviewer có thẩm quyền; kiểm tra khả năng singling out, linkability, inference, mapping, rare cells, external auxiliary data và policy áp dụng.

**21. Kiểm tra công cụ/workspace:** Approved use; data classification; purpose; retention; model training/improvement; region/transfer/subprocessors; access control; connectors/permissions; sharing/export; deletion; incident process. Chỉ cần năm mục tối thiểu theo tình huống, nhưng không được bỏ các mục policy bắt buộc.

**22. Câu kết luận mẫu:**

> “Trên sáu cell aggregate synthetic đã được cung cấp, pooled cancellation rate của West là **13,67% (41/300)** và East là **10,00% (33/330)**, chênh **3,67 điểm phần trăm**. Đây là so sánh mô tả; chưa đủ bằng chứng để quy nguyên nhân cho market. Cần review disclosure với các lát cắt device/fee band, sau đó kiểm tra composition, policy và source quality trước khi đưa ra khuyến nghị.”

## 16. Checklist trước khi gửi dữ liệu cho AI

### A. Mục đích và quyền

- [ ] Câu hỏi kinh doanh và đầu ra cần AI hỗ trợ đã rõ.
- [ ] Có người sở hữu dữ liệu và người review kết quả.
- [ ] Công cụ/model/workspace được phê duyệt cho mục đích này.
- [ ] Data classification và confidentiality đã được xác định.
- [ ] Quyền sử dụng dữ liệu phù hợp với mục đích.
- [ ] Retention, training/improvement, region và access đã được kiểm tra.
- [ ] Connector, file access và sharing permissions ở mức tối thiểu.
- [ ] Có quy trình incident nếu gửi nhầm.

### B. Payload và data minimization

- [ ] Đã thử giải quyết bằng câu hỏi + schema + metric contract trước.
- [ ] Chỉ gửi những trường cần thiết.
- [ ] Đã bỏ direct identifiers và secrets.
- [ ] Đã xem quasi-identifiers và khả năng liên kết.
- [ ] Không có raw free text, transcript, ảnh hoặc file hỗn hợp chưa review.
- [ ] Timestamp/location/value hiếm đã được generalize khi phù hợp.
- [ ] Pseudonymous IDs không được xem là anonymous.
- [ ] Ưu tiên synthetic sample tạo độc lập.
- [ ] Nếu dùng aggregate, đã kiểm tra small cells và differencing.
- [ ] Có complementary suppression nếu tổng có thể làm lộ ô ẩn.
- [ ] Không gửi hidden columns, comments, metadata hoặc tabs không liên quan.
- [ ] Payload cuối cùng đã được mở và kiểm tra trước khi gửi.

### C. Schema và metric contract

- [ ] Table alias không lộ chi tiết nội bộ không cần thiết.
- [ ] Grain của từng bảng được ghi rõ.
- [ ] Join keys/cardinality đã xác minh hoặc đánh dấu chưa biết.
- [ ] Numerator, denominator, eligibility và exclusions rõ.
- [ ] Event window, timezone và maturity rõ.
- [ ] Aggregation rule và NULL/zero policy rõ.
- [ ] Metric version và source status được nêu.
- [ ] Giới hạn suy luận được ghi rõ.

### D. Prompt và output

- [ ] Prompt nói rõ chỉ dùng input đã cung cấp.
- [ ] AI được yêu cầu đánh dấu assumptions và hỏi khi thiếu thông tin.
- [ ] Không yêu cầu model tái nhận diện hoặc suy ra nhóm bị suppress.
- [ ] Không coi prompt là biện pháp bảo mật hoặc phê duyệt.
- [ ] SQL/code được review trước khi chạy.
- [ ] Kết quả được đối chiếu với nguồn chuẩn trong môi trường nội bộ.
- [ ] Không tin lời model tự chứng nhận dữ liệu đã anonymize.
- [ ] Output và artifact cũng được kiểm tra trước khi chia sẻ tiếp.

### E. Sau khi hoàn thành

- [ ] Có audit trail phù hợp theo policy.
- [ ] Conversation/file/output được lưu hoặc xóa theo quy định.
- [ ] Không giữ bản export không cần thiết.
- [ ] Nếu phát hiện lộ dữ liệu, kích hoạt incident process.
- [ ] Reviewer phê duyệt phân tích và kết luận cuối.

## Ghi nhớ

**AI cần ngữ cảnh đúng, không cần càng nhiều dữ liệu càng tốt.** Schema giúp hiểu cấu trúc; metric contract giúp hiểu phép đo; aggregate giúp nhìn xu hướng; synthetic sample giúp kiểm thử logic. Dữ liệu cấp dòng thật chỉ được cân nhắc khi những mức ít dữ liệu hơn không đáp ứng nhiệm vụ và đã có phê duyệt đúng thẩm quyền.

Masking, hash hoặc thay ID không tự động làm dữ liệu an toàn. Aggregate cũng có thể bị suy ngược qua nhóm nhỏ và các truy vấn chồng lấn. Synthetic data cần được tạo độc lập và rà soát, còn công cụ AI phải được kiểm tra riêng về mục đích, retention, quyền truy cập và connector.

Trong **DATA_ANALYTICS**, dùng AI hiệu quả là biết cung cấp **đúng lược đồ, đúng định nghĩa chỉ số và đúng mẫu minh họa**, rồi xác minh mọi output trong môi trường được kiểm soát. Nếu không chắc dữ liệu hoặc công cụ có được phép chia sẻ hay không, hãy dừng và hỏi data owner/privacy/security trước khi gửi.
