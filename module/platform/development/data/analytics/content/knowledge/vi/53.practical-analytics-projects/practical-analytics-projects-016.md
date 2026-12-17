# Phân tích phản hồi văn bản để bổ sung bằng chứng định lượng

Dashboard cho thấy tỷ lệ hủy booking tăng từ 8% lên 11% trong một tháng. Con số cho biết vấn đề lớn hơn trước, nhưng chưa giải thích khách gặp trở ngại ở bước nào. Nhóm hỗ trợ có hàng nghìn bình luận tự do như “không tìm thấy xe đúng giờ”, “phí phát sinh lúc thanh toán”, “đã xác nhận nhưng chủ xe không phản hồi”. Nếu chỉ đọc một vài bình luận nổi bật, nhóm có thể chọn nhầm vấn đề; nếu chỉ đếm từ khóa, một câu phủ định hoặc mỉa mai có thể bị phân loại sai.

Dự án này hướng dẫn kết hợp dữ liệu văn bản với chỉ số định lượng để hiểu sâu hơn một vấn đề kinh doanh. Người học sẽ xác định câu hỏi, thiết kế mẫu phản hồi, kiểm tra chất lượng và quyền sử dụng dữ liệu, chuẩn hóa tiếng Việt, xây dựng bộ mã chủ đề, đánh giá cảm xúc hoặc phân loại văn bản, sau đó nối kết quả với rating, market, thời gian và funnel metrics. Mục tiêu là tạo bằng chứng có thể kiểm tra và đề xuất hành động phù hợp, không biến một mô hình ngôn ngữ thành nguồn kết luận duy nhất.

Bài **“Phân tích phản hồi văn bản để bổ sung bằng chứng định lượng”** thuộc chương **Dự án thực hành** của module **DATA_ANALYTICS**. Module chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

> **Nguyên tắc của dự án:** Chỉ số định lượng cho biết quy mô và phân bố của vấn đề; phản hồi văn bản giúp giải thích trải nghiệm hoặc cơ chế có thể đứng sau chỉ số. Cả hai cần được kiểm tra về population, thời gian, định nghĩa và chất lượng trước khi kết hợp.

*Toàn bộ tên nhóm, nội dung phản hồi, số liệu và kết quả trong bài là dữ liệu giả lập phục vụ học tập. Không đại diện khách hàng, dữ liệu hay quy trình thực tế của doanh nghiệp.*

## Mục tiêu học tập

Sau dự án, người học có thể:

1. Chuyển một tín hiệu kinh doanh thành câu hỏi nghiên cứu có thể trả lời bằng dữ liệu văn bản và dữ liệu định lượng.
2. Xác định đơn vị phân tích, population, nguồn phản hồi, thời gian và giới hạn của mẫu tự nguyện.
3. Kiểm tra quyền sử dụng, dữ liệu cá nhân, thông tin nhạy cảm và rủi ro khi chia sẻ văn bản.
4. Thiết kế lấy mẫu phân tầng và ghi rõ denominator cho mọi tỷ lệ chủ đề.
5. Làm sạch tiếng Việt có kiểm soát, giữ nguyên văn bản gốc và tạo bản phân tích có lineage.
6. Phân biệt tokenization, normalization, stop words, stemming và word segmentation.
7. Xây dựng codebook chủ đề và quy trình human coding có thể kiểm toán.
8. Đánh giá sentiment hoặc text classifier bằng nhãn do người kiểm tra xác nhận.
9. Khám phá chủ đề bằng TF-IDF, collocation hoặc topic modeling khi corpus đủ lớn.
10. Nối theme với rating, cancellation, market hoặc cohort mà không làm sai grain.
11. Kết hợp tần suất chủ đề, tỷ lệ chỉ số, trích dẫn minh họa và độ bất định.
12. Viết khuyến nghị hành động, nêu giới hạn và phân biệt mô tả với quan hệ nhân quả.

## 1. Đề bài và bối cảnh kinh doanh

Một marketplace cho thuê nhận thấy cancellation rate tăng trong bốn tuần gần nhất. Product và Operations muốn biết khách đang gặp trở ngại nào để ưu tiên sửa quy trình booking.

Câu hỏi ban đầu: “Khách phàn nàn điều gì nhiều nhất?”

Câu hỏi này còn thiếu:
- Đang nói về khách nào và loại booking nào?
- Phản hồi đến từ review sau chuyến đi, ticket hỗ trợ hay khảo sát hủy?
- Một khách có thể gửi nhiều phản hồi không?
- Những người không gửi phản hồi có khác người gửi không?
- “Nhiều nhất” tính theo số bình luận, số khách hay tỷ lệ trong một nhóm?
- Kết quả dùng để chọn vấn đề cần điều tra hay để ước lượng tỷ lệ toàn bộ khách hàng?

### 1.1. Chuyển thành câu hỏi phân tích

Scope mẫu:

> “Trong các booking bị hủy và các booking hoàn tất thuộc bốn tuần đã mature, những chủ đề nào xuất hiện trong phản hồi tự nguyện của khách? Tần suất chủ đề khác nhau ra sao theo booking outcome và market? Các chủ đề có liên hệ mô tả thế nào với cancellation rate và rating? Kết quả dùng để ưu tiên điều tra quy trình, không dùng để kết luận nguyên nhân nhân quả.”

### 1.2. Câu hỏi phân tích cụ thể

1. Chủ đề nào xuất hiện trong phản hồi văn bản đủ điều kiện?
2. Tỷ lệ phản hồi đề cập từng chủ đề là bao nhiêu, trên denominator nào?
3. Chủ đề nào phổ biến trong phản hồi của booking bị hủy?
4. Chủ đề nào cũng xuất hiện trong phản hồi của booking hoàn tất?
5. Các chủ đề có khác nhau theo market, channel hoặc cohort không?
6. Rating thấp có thường đi cùng một số chủ đề cụ thể không?
7. Chủ đề nào có đủ bằng chứng để ưu tiên điều tra?
8. Nhóm khách không gửi phản hồi có được đại diện trong kết quả không?

### 1.3. Phạm vi và tiêu chí nghiệm thu

Bài làm được xem là hoàn thành khi:
- Câu hỏi, population, unit, thời gian và mục đích sử dụng được ghi rõ.
- Nguồn văn bản và quyền truy cập được xác minh.
- Có profile về số phản hồi, null, duplicate, ngôn ngữ, thời gian và nhóm.
- Có codebook với định nghĩa, inclusion/exclusion và ví dụ.
- Có kiểm tra độ nhất quán của human coding hoặc model labels.
- Có bảng tổng hợp chủ đề với numerator/denominator rõ.
- Kết quả text được nối với quantitative metrics ở grain xác định.
- Có trích dẫn ẩn danh, không lộ thông tin nhận dạng.
- Báo cáo nêu bias, uncertainty và giới hạn.
- Khuyến nghị có owner, bước kiểm tra và tiêu chí đánh giá.

## 2. Thiết kế dữ liệu và đơn vị phân tích

### 2.1. Các nguồn có thể dùng

| Nguồn | Grain thường gặp | Điểm cần kiểm tra |
| --- | --- | --- |
| Customer reviews | Một review | Ai có quyền review, review có gắn booking không |
| Support tickets | Một ticket hoặc message | Ticket có nhiều message, agent reply và customer reply |
| Cancellation reasons | Một lần chọn lý do hoặc một booking | Có taxonomy bắt buộc hay văn bản tự do |
| Survey responses | Một response | Sampling, nonresponse và câu hỏi dẫn dắt |
| Chat transcripts | Một message hoặc conversation | Consent, quyền truy cập, dữ liệu cá nhân |
| App feedback | Một submission | Có duplicate, spam hoặc report lỗi hệ thống không |

Không gộp các nguồn chỉ vì tất cả đều có cột text. Review, support ticket và cancellation reason có cơ chế tạo dữ liệu khác nhau.

### 2.2. Chốt grain

Một bảng phản hồi có thể có grain:
- Một dòng mỗi review.
- Một dòng mỗi ticket.
- Một dòng mỗi message.
- Một dòng mỗi conversation.
- Một dòng mỗi booking với phản hồi đã tổng hợp.

Nếu một ticket có 8 messages, đếm message như 8 khách hàng sẽ làm tỷ lệ phản hồi bị phóng đại. Nếu một khách gửi 5 reviews, 5 dòng không đồng nghĩa với 5 khách độc lập.

Ghi rõ:
- feedback_id: khóa duy nhất của phản hồi.
- customer_id: định danh giả danh hoặc khóa nội bộ được phép.
- booking_id: booking liên quan nếu có.
- created_at: thời điểm phản hồi.
- source: review, ticket, survey hoặc app feedback.
- language: ngôn ngữ phát hiện/được khai báo.
- text_raw: văn bản gốc được bảo vệ.
- text_analysis: bản dùng cho phân tích sau preprocessing.
- booking_outcome: outcome đã xác minh tại snapshot.
- rating: điểm rating nếu có.
- market_group: nhóm market đã chuẩn hóa.

### 2.3. Chọn đơn vị phù hợp với câu hỏi

- Muốn biết tỷ lệ khách đề cập vấn đề: denominator nên là số khách duy nhất có phản hồi đủ điều kiện.
- Muốn biết tỷ lệ ticket có vấn đề: denominator là số ticket.
- Muốn biết tỷ lệ message chứa chủ đề: denominator là số message.
- Muốn biết tỷ lệ booking có complaint: denominator là số booking trong population phù hợp, không chỉ số complaint.

Đừng dùng tỷ lệ trên feedback rows để kết luận tỷ lệ trên toàn bộ customers. Đây là hai đại lượng khác nhau.

### 2.4. Phân biệt population và observed feedback

Ví dụ:
- Target population: tất cả booking đủ điều kiện trong bốn tuần.
- Feedback frame: booking có lời mời review hoặc ticket support.
- Respondents: khách thực sự gửi phản hồi.
- Analysis sample: phản hồi hợp lệ, đúng thời gian, có thể liên kết với booking.

Khách chủ động gửi phản hồi có thể có trải nghiệm khác khách im lặng. Feedback data thường là voluntary sample, nên tần suất chủ đề mô tả những người đã phản hồi, không tự động đại diện toàn bộ khách.

## 3. Quyền sử dụng, riêng tư và bảo vệ người gửi phản hồi

Văn bản tự do có thể chứa tên, số điện thoại, địa chỉ, mã booking, thông tin thanh toán, sức khỏe hoặc các chi tiết nhạy cảm. Nội dung do người dùng gửi không đồng nghĩa với quyền sử dụng vô hạn cho mọi mục đích.

### 3.1. Trước khi phân tích

- Xác nhận mục đích và legal/policy basis với data owner.
- Chỉ dùng nguồn và trường được phê duyệt.
- Xác định thời hạn lưu trữ và nhóm người có quyền truy cập.
- Giảm thiểu dữ liệu: chỉ giữ trường cần cho câu hỏi.
- Pseudonymize identifier khi cần nối dữ liệu.
- Không đưa raw feedback vào dịch vụ AI bên ngoài nếu chưa được phê duyệt.
- Có quy trình xử lý yêu cầu xóa, retention và audit theo policy áp dụng.

### 3.2. Redaction và trích dẫn

Trước khi hiển thị trích dẫn:
- Loại tên, số điện thoại, email, địa chỉ và booking code.
- Kiểm tra các chi tiết có thể nhận dạng gián tiếp.
- Không trích nguyên văn đoạn văn hiếm hoặc chứa sự kiện đặc thù nếu có thể truy ngược người viết.
- Có thể paraphrase và ghi rõ là diễn giải.
- Không công bố cell nhỏ hoặc nhóm hiếm trái policy.

Một câu trích dẫn ẩn danh vẫn có thể nhận dạng nếu chứa địa điểm, ngày giờ hoặc tình huống độc nhất. Review thủ công trước khi đưa vào slide/dashboard.

### 3.3. Không suy luận thuộc tính nhạy cảm

Không đoán tuổi, sức khỏe, sắc tộc, tôn giáo, quan điểm hoặc thuộc tính nhạy cảm khác từ cách viết, tên, địa chỉ hay chủ đề. Nếu có mục đích được phê duyệt để nghiên cứu nhóm nhạy cảm, phải dùng quy trình governance phù hợp và chỉ báo cáo ở mức an toàn.

## 4. Lấy mẫu và đánh giá tính đại diện

### 4.1. Lập sampling frame

Ghi số lượng đủ điều kiện theo:
- Booking outcome.
- Market.
- Channel.
- Cohort thời gian.
- Source type.
- Customer segment đã được phê duyệt.

So sánh số booking đủ điều kiện với số phản hồi nhận được. Nếu không có lời mời khảo sát cho một số nhóm, không thể giả định họ có cơ hội phản hồi như các nhóm còn lại.

### 4.2. Lấy mẫu phân tầng

Khi corpus lớn, lấy mẫu phân tầng theo outcome × market × source để:
- Bảo đảm có đủ phản hồi từ các nhóm quan trọng.
- Hỗ trợ human coding.
- So sánh chủ đề trong các strata.

Nếu oversample booking bị hủy để audit, không dùng tỷ lệ trong sample đã oversample làm tỷ lệ population. Khi cần ước lượng population-level metrics, dùng sampling weights và giả định rõ.

### 4.3. Nonresponse và self-selection

Người gặp vấn đề nghiêm trọng có thể phản hồi nhiều hơn; người hài lòng có thể ít viết review hoặc ngược lại. Đây là self-selection.

Có thể kiểm tra:
- Response rate theo outcome/market/channel.
- Rating distribution của respondents so với nguồn rating/booking khác.
- Đặc điểm quan sát được của respondents và nonrespondents.
- Thời gian từ booking đến feedback.
- Tỷ lệ ticket/review trên mỗi customer.

Nếu không có dữ liệu về nonrespondents, không thể xác định đầy đủ bias. Báo cáo phải giới hạn kết luận ở observed feedback.

### 4.4. Chọn mẫu cho human coding

Có thể chọn:
- Random sample để ước lượng coding distribution trong corpus.
- Stratified sample để bảo đảm đủ nhóm.
- Enriched sample để tìm các vấn đề hiếm nhưng nghiêm trọng.

Phải ghi sampling probability hoặc cách chọn. Enriched sample hữu ích cho discovery nhưng không phù hợp để tính prevalence trực tiếp.

## 5. Khám phá và kiểm tra chất lượng văn bản

Trước khi mô hình hóa, kiểm tra dữ liệu:
- Tổng số dòng và feedback_id distinct.
- Missing text và text rỗng.
- Duplicate exact text và duplicate feedback ID.
- Độ dài ký tự/từ.
- Ngôn ngữ và code-switching.
- Ngày tạo, nguồn và cohort.
- Emoji, URL, HTML, ký tự lỗi.
- Tỷ lệ text bị redacted.
- Liên kết booking/customer có hợp lệ không.

### 5.1. Phân biệt duplicate và nhiều phản hồi hợp lệ

Hai khách có thể viết cùng một câu ngắn, hoặc cùng một khách gửi nhiều message cho một ticket. Exact duplicate có thể do retry ingestion; near-duplicate có thể là template hoặc spam.

Không xóa duplicate chỉ theo nội dung giống nhau. Kiểm tra:
- ID nguồn.
- Timestamp.
- Conversation/ticket ID.
- Provider/source reference.
- Quy tắc dedup đã được phê duyệt.

### 5.2. Phân tích ngôn ngữ

Corpus có thể gồm:
- Tiếng Việt có dấu.
- Tiếng Việt không dấu.
- English.
- Code-switching Việt-Anh.
- Emoji, viết tắt và tiếng lóng.
- Lỗi gõ hoặc câu không hoàn chỉnh.

Phân tích language-specific. Không tự dịch mọi nội dung sang English trước khi phân loại nếu chưa đánh giá mất nghĩa, sắc thái và phủ định.

### 5.3. Data quality profile

| Kiểm tra | Cách đo | Lý do |
| --- | --- | --- |
| Text completeness | Feedback có text hợp lệ / feedback đủ điều kiện | Xác định coverage |
| Unique ID | Distinct feedback_id / non-null IDs | Phát hiện duplicate ingestion |
| Language coverage | Count theo language/source | Chọn tokenizer/model |
| Linkage rate | Feedback liên kết booking hợp lệ / feedback cần liên kết | Đánh giá khả năng kết hợp metrics |
| Redaction rate | Feedback cần/đã redacted / feedback xử lý | Theo dõi privacy process |
| Length profile | Median, quantiles, empty/very short share | Phát hiện dữ liệu không hữu ích |
| Source maturity | Phản hồi đã qua cửa sổ ingestion | Tránh đếm thiếu |

Báo numerator, denominator và snapshot; không chỉ báo một điểm quality tổng.

## 6. Tiền xử lý tiếng Việt

Preprocessing có thể ảnh hưởng trực tiếp đến chủ đề và cảm xúc được phát hiện. Giữ raw text bất biến, tạo text_analysis riêng và version từng bước.

### 6.1. Các bước thường dùng

1. Chuẩn hóa Unicode về một dạng nhất quán.
2. Loại HTML tags và normalize whitespace.
3. Redact identifier theo quy tắc được duyệt.
4. Chuẩn hóa URL/phone/email thành placeholder nếu cần.
5. Giữ emoji hoặc ánh xạ có kiểm soát nếu chúng mang sắc thái.
6. Giữ dấu câu có thể biểu thị phủ định/cường điệu.
7. Word segmentation bằng công cụ hỗ trợ tiếng Việt.
8. Xử lý viết tắt, slang và lỗi gõ bằng dictionary có version.
9. Giữ từ phủ định như “không”, “chưa”, “chẳng”, “không thể”.
10. Lưu bản raw, bản normalized và tokenized text riêng.

### 6.2. Unicode và dấu tiếng Việt

Hai chuỗi có thể nhìn giống nhau nhưng có cách biểu diễn Unicode khác nhau. Chuẩn hóa NFC giúp giảm khác biệt kỹ thuật. Không xóa dấu tiếng Việt chỉ để làm từ vựng “đơn giản”; bỏ dấu có thể nhập nhằng các từ khác nghĩa.

### 6.3. Word segmentation

Tiếng Việt viết cách giữa các âm tiết, không phải lúc nào cũng là ranh giới từ. Ví dụ cụm nhiều âm tiết có thể là một khái niệm. Tách theo whitespace đơn thuần có thể làm mất cụm từ.

Có thể dùng công cụ như underthesea hoặc VnCoreNLP nếu được phép triển khai và version được ghi lại. Đánh giá trên một sample thủ công vì tokenizer có thể sai với tên sản phẩm, slang và từ mới.

### 6.4. Stop words và phủ định

Không loại bỏ từ phủ định một cách máy móc. Câu:
- “xe sạch”
- “xe không sạch”

có thể trở nên giống nhau nếu bỏ từ “không”.

Stop-word list phải được kiểm tra theo task, ngôn ngữ và codebook. Giữ từ biểu thị mức độ như “rất”, “quá”, “hơi” nếu sentiment/intensity là mục tiêu.

### 6.5. Không normalize quá mức

Không:
- Xóa toàn bộ dấu câu trước khi phân tích cảm xúc.
- Xóa emoji nếu chúng là tín hiệu.
- Chuyển mọi chữ thành một dạng làm mất acronym/model code.
- Gộp mọi từ đồng nghĩa mà chưa kiểm tra ngữ cảnh.
- Dùng stemming tiếng Anh cho văn bản tiếng Việt.
- Dịch máy mà không đánh giá chất lượng.

## 7. Xây dựng codebook và human coding

Human coding là cách thiết lập bộ nhãn tham chiếu để hiểu chủ đề và đánh giá mô hình.

### 7.1. Codebook mẫu

| Mã chủ đề | Định nghĩa | Bao gồm | Không bao gồm |
| --- | --- | --- | --- |
| AVAILABILITY | Khó tìm phương tiện phù hợp hoặc không còn xe | Hết xe, bộ lọc không tìm thấy lựa chọn | Chủ xe hủy sau xác nhận |
| PRICING | Giá, phí, đặt cọc hoặc hoàn tiền không rõ | Phí phát sinh, giá hiển thị khác giá cuối | Lỗi thanh toán kỹ thuật |
| HOST_RESPONSE | Chủ xe phản hồi chậm hoặc không phản hồi | Không xác nhận, khó liên lạc | Support của nền tảng chậm |
| PICKUP_RETURN | Nhận/trả xe, địa điểm hoặc thời gian bàn giao | Điểm nhận sai, chờ giao xe | Không tìm thấy xe trước khi booking |
| VEHICLE_CONDITION | Chất lượng, vệ sinh hoặc tình trạng xe | Xe bẩn, lỗi kỹ thuật | Xe không còn khả dụng |
| APP_PAYMENT | Lỗi app hoặc thanh toán | App crash, payment timeout | Phí không rõ nhưng thanh toán thành công |
| SUPPORT | Hỗ trợ từ nền tảng | Chờ support, xử lý ticket chậm | Chủ xe không phản hồi |

Một phản hồi có thể có nhiều chủ đề. Quy định multi-label hay single-label trước khi đếm.

### 7.2. Định nghĩa sentiment riêng với topic

Topic trả lời “khách đang nói về điều gì?”. Sentiment trả lời “thái độ/cảm xúc thể hiện ra sao đối với chủ đề hoặc trải nghiệm?”.

Một phản hồi có thể:
- Tích cực về xe nhưng tiêu cực về phí.
- Trung tính về chủ xe nhưng tiêu cực về app.
- Có lời khen và lời phàn nàn cùng lúc.

Nếu chỉ gán một sentiment cho toàn bộ đoạn, có thể mất sự khác biệt theo khía cạnh. Aspect-based sentiment phù hợp hơn khi corpus và nguồn lực cho phép.

### 7.3. Quy trình gán nhãn

1. Chọn sample có đại diện cho nguồn và strata cần nghiên cứu.
2. Viết codebook với inclusion/exclusion và ví dụ.
3. Hai annotators độc lập gán nhãn một phần sample.
4. So sánh bất đồng và sửa định nghĩa.
5. Gán nhãn lại sample hiệu chỉnh.
6. Adjudicate bất đồng và lưu version codebook.
7. Giữ một tập test đã adjudicate, không dùng để tune model.
8. Lưu annotator, version, timestamp và trạng thái review.

### 7.4. Inter-rater agreement

Với nhãn nominal có thể dùng Cohen's kappa cho hai annotators; nhiều annotators hoặc missing ratings có thể cân nhắc Krippendorff's alpha. Báo cả raw agreement, confusion matrix và prevalence.

Với multi-label coding, có thể tính agreement riêng cho từng topic như một nhãn nhị phân (có/không) trên cùng tập feedback được cả hai annotators đánh giá. Không gộp mọi topic thành một nhãn đơn nếu codebook cho phép một feedback có nhiều chủ đề.

Agreement cao không chứng minh codebook đúng; agreement thấp có thể phản ánh định nghĩa mơ hồ hoặc nhiều cách hiểu hợp lý. Phải đọc các trường hợp bất đồng.

### 7.5. Multi-label coding

Nếu một feedback có nhiều chủ đề:
- Mỗi feedback có một hoặc nhiều binary topic flags.
- Tổng topic counts có thể lớn hơn số feedback.
- Không cộng phần trăm chủ đề để thành 100%.
- Ghi rõ denominator là feedback hợp lệ hay feedback có ít nhất một topic.
- Cho phép OTHER, UNCLEAR và NO_ACTIONABLE_CONTENT nếu cần.

## 8. Sentiment và topic discovery

### 8.1. Sentiment analysis

Có thể dùng:
- Human-coded sentiment.
- Lexicon/dictionary đã hiệu chỉnh cho tiếng Việt.
- Supervised classifier được huấn luyện trên nhãn phù hợp.
- Multilingual model đã được đánh giá trên domain và ngôn ngữ của corpus.

Không mặc định model tiếng Anh hiểu tiếng Việt hoặc model tổng quát hiểu slang của ngành. Kiểm tra phủ định, mỉa mai, code-switching, từ đa nghĩa và sentiment theo khía cạnh.

### 8.2. Đánh giá sentiment model

Dùng human-labeled holdout set. Báo:
- Precision, recall và F1 theo class.
- Macro-F1 khi class imbalance.
- Confusion matrix.
- Calibration/threshold nếu score được dùng để ra quyết định.
- Performance theo source, market và language.
- Error examples đã redacted.

Accuracy tổng có thể cao chỉ vì model luôn chọn class phổ biến. Không dùng accuracy đơn lẻ để tuyên bố model tốt.

### 8.3. Topic discovery

Các cách phổ biến:
- Frequency và n-grams.
- TF-IDF để tìm từ/cụm từ phân biệt.
- Collocation để phát hiện cụm xuất hiện cùng nhau.
- Clustering hoặc NMF/LDA khi corpus đủ lớn.
- Embedding-based clustering nếu có model phù hợp và được phép.

Topic model tạo nhóm từ/ngữ cảnh, không tự sinh ra taxonomy nghiệp vụ đúng. Analyst phải đọc mẫu văn bản, đặt tên topic và kiểm tra tính ổn định.

### 8.4. Topic modeling cần corpus đủ lớn

Không nên chạy LDA/NMF trên một tập vài chục phản hồi rồi coi các topic là insight đáng tin. Topic có thể thay đổi theo:
- Số lượng topic chọn.
- Preprocessing/tokenizer.
- Stop-word list.
- Corpus size và source mix.
- Random seed.
- Giai đoạn thời gian.

Dùng topic discovery để hỗ trợ human review; xác nhận bằng codebook và sample độc lập trước khi đưa vào báo cáo.

### 8.5. Phân tích theo khía cạnh

Nếu phản hồi nói “xe tốt nhưng phí phát sinh khó hiểu”, một sentiment chung có thể trung tính. Có thể gán:
- VEHICLE_CONDITION: positive.
- PRICING: negative.

Aspect-level coding thường giúp hành động rõ hơn: vấn đề nằm ở giá hay chất lượng xe.

## 9. Kết hợp văn bản với chỉ số định lượng

### 9.1. Xác định khóa liên kết

Có thể liên kết feedback với:
- booking_id.
- ticket_id.
- customer_id pseudonymous.
- market_group.
- cohort/week.
- product/service category.

Chỉ nối các khóa đã được xác minh. Nếu feedback không có booking_id, không tự suy ra bằng cách ghép tên, thời gian gần đúng hoặc nội dung văn bản.

### 9.2. Chọn grain của bảng phân tích

Một thiết kế phổ biến:
- feedback: một dòng/feedback.
- feedback_topics: một dòng/feedback/topic.
- booking_metrics: một dòng/booking.
- market_week_metrics: một dòng/market/week.

Không JOIN trực tiếp feedback_topics (nhiều dòng/feedback) với booking_metrics rồi SUM các metric booking-level. Đây lại là fanout. Hãy tổng hợp topic về một dòng/booking hoặc tạo aggregate riêng ở market-week.

### 9.3. Denominator cho tỷ lệ chủ đề

Ví dụ:
- Topic share among feedback = số feedback có topic / số feedback hợp lệ.
- Customer share = số khách duy nhất có topic / số khách có feedback.
- Booking share = số booking có topic / số booking có feedback.

Không gọi topic share among feedback là “tỷ lệ khách gặp vấn đề” nếu khách không phản hồi không được quan sát.

### 9.4. So sánh nhóm

Khi so sánh cancellation và completed:
- Báo số feedback và số booking trong mỗi nhóm.
- Kiểm tra response rate theo outcome.
- Dùng cùng time window và metric definition.
- Báo tỷ lệ theo feedback, customer hoặc booking đúng câu hỏi.
- Cân nhắc confounding như market, channel, seasonality và service type.
- Không suy luận rằng topic gây cancellation chỉ vì topic xuất hiện nhiều ở nhóm canceled.

### 9.5. Kết hợp định lượng và định tính

Một báo cáo mixed-methods tốt có:
1. **Quantitative signal:** cancellation tăng bao nhiêu, ở market/cohort nào.
2. **Text evidence:** chủ đề nào xuất hiện trong feedback.
3. **Connection:** chủ đề có tập trung ở nhóm có chỉ số thay đổi không.
4. **Illustration:** trích dẫn ẩn danh hoặc paraphrase.
5. **Uncertainty:** bias, response rate, sample size, model error.
6. **Action:** điều tra hoặc thử nghiệm nào tiếp theo sẽ xác minh giả thuyết.

Văn bản giúp đề xuất cơ chế cần kiểm tra; thiết kế thử nghiệm hoặc phân tích nhân quả phù hợp mới có thể đánh giá tác động.

## 10. Python: khám phá và chuẩn hóa phản hồi

Ví dụ dùng pandas. Bộ dữ liệu synthetic có các cột feedback_id, booking_id, market_group, booking_outcome, rating, language và text_raw.

~~~python
import re
import unicodedata
import pandas as pd

feedback = pd.DataFrame([
    {
        "feedback_id": "F001",
        "booking_id": "B001",
        "market_group": "NORTH",
        "booking_outcome": "CANCELLED",
        "rating": 1,
        "language": "vi",
        "text_raw": "Phí phát sinh lúc thanh toán, giá cuối khác giá hiển thị."
    },
    {
        "feedback_id": "F002",
        "booking_id": "B002",
        "market_group": "NORTH",
        "booking_outcome": "CANCELLED",
        "rating": 2,
        "language": "vi",
        "text_raw": "Chủ xe không phản hồi khi tôi cần xác nhận."
    },
    {
        "feedback_id": "F003",
        "booking_id": "B003",
        "market_group": "SOUTH",
        "booking_outcome": "COMPLETED",
        "rating": 5,
        "language": "vi",
        "text_raw": "Xe sạch, nhận xe đúng giờ, trải nghiệm tốt."
    },
    {
        "feedback_id": "F004",
        "booking_id": "B004",
        "market_group": "SOUTH",
        "booking_outcome": "CANCELLED",
        "rating": 1,
        "language": "vi",
        "text_raw": "Không tìm thấy xe phù hợp vào thời gian cần thuê."
    },
    {
        "feedback_id": "F005",
        "booking_id": "B005",
        "market_group": "NORTH",
        "booking_outcome": "COMPLETED",
        "rating": 3,
        "language": "vi",
        "text_raw": "App báo thanh toán lỗi nhưng sau đó đã thành công."
    },
])

assert feedback["feedback_id"].notna().all()
assert feedback["feedback_id"].is_unique

profile = {
    "rows": len(feedback),
    "unique_feedback": feedback["feedback_id"].nunique(),
    "missing_text": feedback["text_raw"].isna().sum(),
    "duplicate_text": feedback["text_raw"].duplicated().sum(),
}
print(profile)

def normalize_text(value):
    if pd.isna(value):
        return ""
    text = unicodedata.normalize("NFC", str(value))
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text

feedback["text_analysis"] = feedback["text_raw"].map(normalize_text)
feedback["text_length"] = feedback["text_analysis"].str.len()

print(feedback[[
    "feedback_id", "booking_outcome", "rating", "text_length"
]])
~~~

Đoạn ví dụ chỉ chuẩn hóa Unicode, HTML và whitespace. Nó chưa thực hiện redaction, word segmentation, sentiment hay topic labeling. Trong dữ liệu thật, privacy processing phải được hoàn thành trước khi hiển thị hoặc chia sẻ text.

### 10.1. Human coding cho sample nhỏ

Với sample nhỏ, gán nhãn thủ công bằng codebook thường đáng tin hơn việc chạy topic model.

~~~python
topic_labels = {
    "F001": ["PRICING"],
    "F002": ["HOST_RESPONSE"],
    "F003": ["VEHICLE_CONDITION", "PICKUP_RETURN"],
    "F004": ["AVAILABILITY"],
    "F005": ["APP_PAYMENT"],
}

topic_rows = [
    {"feedback_id": feedback_id, "topic": topic}
    for feedback_id, topics in topic_labels.items()
    for topic in topics
]

feedback_topics = pd.DataFrame(topic_rows)

assert feedback_topics["feedback_id"].isin(
    feedback["feedback_id"]
).all()

topic_counts = (
    feedback_topics.groupby("topic")["feedback_id"]
    .nunique()
    .sort_values(ascending=False)
)

valid_feedback_count = feedback["feedback_id"].nunique()
topic_summary = topic_counts.rename("feedback_count").reset_index()
topic_summary["share_of_feedback"] = (
    topic_summary["feedback_count"] / valid_feedback_count
)

print(topic_summary)
~~~

Một feedback có thể xuất hiện ở nhiều topic; tổng share có thể lớn hơn 100%. Với sample năm dòng, đây chỉ là minh họa logic, không phải bằng chứng để ước lượng prevalence.

### 10.2. Word segmentation và TF-IDF khi corpus đủ lớn

Có thể dùng underthesea để tách từ tiếng Việt. Cài đặt package trong môi trường được phê duyệt và đánh giá tokenizer trên sample có slang, tên sản phẩm và từ ghép.

~~~python
# Optional dependency: underthesea
from underthesea import word_tokenize
from sklearn.feature_extraction.text import TfidfVectorizer

def vietnamese_tokenizer(text):
    return word_tokenize(text, format="text").split()

corpus = feedback["text_analysis"].tolist()

vectorizer = TfidfVectorizer(
    tokenizer=vietnamese_tokenizer,
    token_pattern=None,
    lowercase=True,
    min_df=2,
    ngram_range=(1, 2),
    max_features=5000,
)

X = vectorizer.fit_transform(corpus)
terms = vectorizer.get_feature_names_out()

print("matrix shape:", X.shape)
~~~

Năm phản hồi trong ví dụ không đủ để khám phá topic đáng tin cậy. min_df, số lượng phản hồi và vocabulary phải được lựa chọn dựa trên corpus thực tế. TF-IDF là tín hiệu từ vựng; analyst vẫn phải đọc văn bản và xác nhận topic.

### 10.3. Tạo feature chủ đề để nối với booking

~~~python
topic_wide = (
    feedback_topics.assign(value=1)
    .pivot_table(
        index="feedback_id",
        columns="topic",
        values="value",
        aggfunc="max",
        fill_value=0,
    )
    .reset_index()
)

feedback_scored = feedback.merge(
    topic_wide,
    on="feedback_id",
    how="left",
    validate="one_to_one",
)

print(feedback_scored.head())
~~~

Nếu một booking có nhiều feedback rows, cần quyết định cách tổng hợp topic về booking trước khi nối với bảng booking-level. Không cộng booking amount hoặc booking count trên bảng feedback-level đã nhân.

## 11. R: khám phá, mã hóa và tổng hợp phản hồi

Ví dụ dùng readr, dplyr, stringr, stringi và tidyr. Các nhãn trong ví dụ là human-coded.

### 11.1. Đọc và kiểm tra dữ liệu

~~~r
library(readr)
library(dplyr)
library(stringr)
library(stringi)
library(tidyr)

feedback <- tibble(
  feedback_id = c("F001", "F002", "F003", "F004", "F005"),
  booking_id = c("B001", "B002", "B003", "B004", "B005"),
  market_group = c("NORTH", "NORTH", "SOUTH", "SOUTH", "NORTH"),
  booking_outcome = c(
    "CANCELLED", "CANCELLED", "COMPLETED", "CANCELLED", "COMPLETED"
  ),
  rating = c(1, 2, 5, 1, 3),
  language = "vi",
  text_raw = c(
    "Phí phát sinh lúc thanh toán, giá cuối khác giá hiển thị.",
    "Chủ xe không phản hồi khi tôi cần xác nhận.",
    "Xe sạch, nhận xe đúng giờ, trải nghiệm tốt.",
    "Không tìm thấy xe phù hợp vào thời gian cần thuê.",
    "App báo thanh toán lỗi nhưng sau đó đã thành công."
  )
)

stopifnot(!anyNA(feedback$feedback_id))
stopifnot(!anyDuplicated(feedback$feedback_id))

feedback %>%
  summarise(
    rows = n(),
    unique_feedback = n_distinct(feedback_id),
    missing_text = sum(is.na(text_raw)),
    duplicate_text = sum(duplicated(text_raw))
  )
~~~

### 11.2. Chuẩn hóa văn bản

~~~r
feedback <- feedback %>%
  mutate(
    text_analysis = stri_trans_nfc(text_raw),
    text_analysis = str_replace_all(
      text_analysis, "<[^>]+>", " "
    ),
    text_analysis = str_squish(text_analysis),
    text_length = str_length(text_analysis)
  )

feedback %>%
  select(feedback_id, booking_outcome, rating, text_length)
~~~

Đây chỉ là bước normalization cơ bản. Redaction, language detection và tokenization phải theo policy và công cụ đã được kiểm tra trước khi chạy trên dữ liệu thật.

### 11.3. Human-coded topic table

~~~r
feedback_topics <- tibble(
  feedback_id = c("F001", "F002", "F003", "F003", "F004", "F005"),
  topic = c(
    "PRICING", "HOST_RESPONSE", "VEHICLE_CONDITION",
    "PICKUP_RETURN", "AVAILABILITY", "APP_PAYMENT"
  )
)

stopifnot(all(
  feedback_topics$feedback_id %in% feedback$feedback_id
))

topic_summary <- feedback_topics %>%
  distinct(feedback_id, topic) %>%
  count(topic, name = "feedback_count", sort = TRUE) %>%
  mutate(
    share_of_feedback = feedback_count / n_distinct(feedback$feedback_id)
  )

print(topic_summary)
~~~

Với multi-label coding, tổng topic shares có thể vượt 100%. Nếu cần một phân phối tổng bằng 100%, phải dùng taxonomy single-label hoặc định nghĩa metric khác; không tự chuẩn hóa multi-label shares để tạo cảm giác các chủ đề loại trừ nhau.

### 11.4. Pivot topic flags và nối với feedback

~~~r
topic_wide <- feedback_topics %>%
  distinct(feedback_id, topic) %>%
  mutate(value = 1L) %>%
  pivot_wider(
    names_from = topic,
    values_from = value,
    values_fill = 0L
  )

feedback_scored <- feedback %>%
  left_join(topic_wide, by = "feedback_id")

print(feedback_scored)
~~~

Kiểm tra feedback_id unique ở bảng feedback trước join. Nếu join với booking metrics, hãy tổng hợp topic flags về một dòng/booking hoặc dùng một bảng aggregate có grain tương thích.

## 12. Đánh giá chất lượng nhãn và mô hình

### 12.1. Tách discovery, calibration và test

- **Discovery sample:** dùng để hiểu ngôn ngữ, tạo codebook và khám phá topic.
- **Calibration sample:** dùng để sửa hướng dẫn annotator, threshold hoặc model.
- **Holdout test:** chỉ dùng đánh giá cuối, không dùng để tune.

Nếu cùng một customer hoặc ticket xuất hiện trong nhiều tập, có thể xảy ra leakage. Chia theo customer, conversation hoặc thời gian tùy mục tiêu triển khai.

### 12.2. Đánh giá classifier

Với topic classification:
- Precision: trong những phản hồi model gán topic, bao nhiêu đúng?
- Recall: trong những phản hồi thực sự có topic, model tìm được bao nhiêu?
- F1: cân bằng precision/recall.
- Macro-F1: trọng số các topic như nhau.
- Micro-F1: tổng hợp theo số label.

Với multi-label classification, báo metric theo topic và ngưỡng quyết định. Một topic hiếm có thể có recall thấp dù overall accuracy cao.

### 12.3. Kiểm tra lỗi theo nhóm

Đánh giá model theo:
- Tiếng Việt có dấu/không dấu.
- Code-switching.
- Source type.
- Market.
- Độ dài phản hồi.
- Negation và sarcasm.
- Topic hiếm.

Không dùng model score để xếp hạng nhân viên/đối tác hoặc xử lý khách hàng cá nhân khi chưa có validation, governance và đánh giá tác động phù hợp.

### 12.4. Drift và tái đánh giá

Ngôn ngữ thay đổi theo sản phẩm, chiến dịch, mùa vụ và chính sách. Theo dõi:
- Phân phối token/topic.
- Tỷ lệ OTHER/UNCLEAR.
- Human coding agreement.
- Precision/recall trên sample mới.
- Tỷ lệ feedback không liên kết được.
- Thay đổi source mix.

Khi có thay đổi lớn, cập nhật codebook/model version và đánh giá lại trên holdout mới.

## 13. Diễn giải kết quả và kể chuyện bằng dữ liệu

### 13.1. Một bảng kết quả nên có gì?

| Chủ đề | Feedback có chủ đề | Denominator feedback | Share | Cancellation share trong feedback |
| --- | ---: | ---: | ---: | ---: |
| PRICING | 120 | 800 | 15,0% | 62% |
| HOST_RESPONSE | 96 | 800 | 12,0% | 70% |
| AVAILABILITY | 72 | 800 | 9,0% | 75% |
| APP_PAYMENT | 64 | 800 | 8,0% | 58% |

*Bảng trên là số liệu giả lập. “Cancellation share trong feedback” là tỷ lệ phản hồi mang chủ đề thuộc booking đã hủy, không phải xác suất chủ đề gây hủy.*

Denominator của cột này cần được định nghĩa là số feedback có chủ đề tương ứng và có booking outcome đã liên kết, trong cùng kỳ báo cáo. Feedback không có outcome link không nằm trong denominator đó; vì vậy phải báo thêm số lượng unlinked và không diễn giải cột này như cancellation rate của population.

### 13.2. Nối với quantitative metrics

Có thể đặt cạnh nhau:
- Cancellation rate của toàn bộ eligible bookings.
- Response rate theo booking outcome.
- Topic share trong feedback.
- Rating theo topic.
- Ticket resolution time theo topic nếu grain và definition phù hợp.

Ví dụ, nếu 70% feedback có HOST_RESPONSE gắn với booking canceled, không được kết luận 70% mọi booking canceled do chủ xe phản hồi chậm. Denominator chỉ gồm feedback đã gửi và được gán nhãn.

### 13.3. Trình bày uncertainty

Báo:
- Số feedback và số khách duy nhất.
- Response rate nếu có frame.
- Khoảng thời gian và snapshot.
- Tỷ lệ missing/unlinked.
- Human coding agreement.
- Model precision/recall.
- Mức độ ổn định qua các cohort.
- Các nhóm ít dữ liệu hoặc bị suppress.

Nếu có 8 phản hồi về một market, không nên xếp hạng market dựa trên tỷ lệ chủ đề 50% như một kết luận chắc chắn.

### 13.4. Cấu trúc data story

1. **Signal:** cancellation rate tăng từ 8% lên 11%.
2. **Text evidence:** trong observed feedback, PRICING và HOST_RESPONSE là hai chủ đề nổi bật.
3. **Connection:** chủ đề HOST_RESPONSE xuất hiện nhiều hơn trong feedback gắn với canceled bookings, nhưng response rates khác nhau.
4. **Illustration:** paraphrase một phản hồi đã redacted để cho thấy trải nghiệm cụ thể.
5. **Limitations:** voluntary response, missing linkage, coding uncertainty và không có bằng chứng nhân quả.
6. **Action:** audit quy trình xác nhận, kiểm tra timestamp/response SLA và thiết kế thử nghiệm hoặc đo lường tiếp theo.

## 14. Bài tập độc lập

*Bài tập dưới đây dùng một sample riêng, không cộng dồn với dữ liệu giả lập ở các phần trước.*

Một nhóm đã human-code 100 feedback hợp lệ. Mỗi feedback có thể có nhiều topic. Booking outcome được liên kết thành công cho 90 feedback; 10 feedback còn lại không có booking link.

| Chủ đề | Feedback có topic | Trong đó booking CANCELLED | Trong đó booking COMPLETED |
| --- | ---: | ---: | ---: |
| PRICING | 30 | 18 | 10 |
| HOST_RESPONSE | 20 | 14 | 5 |
| AVAILABILITY | 16 | 12 | 3 |
| APP_PAYMENT | 12 | 5 | 6 |

Hai feedback của mỗi topic có thể đồng thời thuộc topic khác. Không có thông tin về chủ đề của 10 feedback chưa liên kết outcome ngoài việc chúng vẫn thuộc tổng topic counts ở trên.

### Câu hỏi

1. Tính share của từng topic trên 100 feedback hợp lệ.
2. Tính số feedback của từng topic có outcome đã liên kết.
3. Với từng topic, tính cancellation share trong số feedback có outcome đã liên kết.
4. Vì sao không lấy 18/30 rồi gọi đó là xác suất booking bị hủy do PRICING?
5. Vì sao tổng topic shares không nhất thiết bằng 100%?
6. Có thể suy ra tỷ lệ topic trong toàn bộ 1.000 booking của market không? Vì sao?
7. Nêu hai cách kiểm tra self-selection/nonresponse bias nếu có sampling frame.
8. Nếu classifier có macro-F1 0,82 nhưng recall của APP_PAYMENT chỉ 0,40, cần diễn giải thế nào?
9. Đề xuất hai hành động vận hành có thể điều tra từ các chủ đề này.
10. Viết một kết luận ngắn, phân biệt observed feedback evidence và causal claim.

## 15. Lời giải gợi ý

### 15.1. Topic shares

Denominator là 100 feedback hợp lệ:
- PRICING: 30/100 = 30%.
- HOST_RESPONSE: 20/100 = 20%.
- AVAILABILITY: 16/100 = 16%.
- APP_PAYMENT: 12/100 = 12%.

Tổng là 78%, nhưng nếu multi-label thì các chủ đề có thể chồng lấp; phần còn lại có thể là topic khác/không gán. Tổng phần trăm không phải một phân phối loại trừ nhau.

### 15.2. Cancellation share trong linked feedback

Tính denominator là feedback của topic có booking outcome đã liên kết:

- PRICING: linked = 18 + 10 = 28; cancellation share = 18/28 ≈ 64,3%.
- HOST_RESPONSE: linked = 14 + 5 = 19; cancellation share = 14/19 ≈ 73,7%.
- AVAILABILITY: linked = 12 + 3 = 15; cancellation share = 12/15 = 80,0%.
- APP_PAYMENT: linked = 5 + 6 = 11; cancellation share = 5/11 ≈ 45,5%.

Các tỷ lệ này mô tả feedback đã gán topic và có outcome link. Chúng không phải cancellation rates trong toàn bộ bookings.

### 15.3. Giới hạn và hành động

Không thể kết luận PRICING gây cancellation. Feedback có thể được gửi sau outcome, tự chọn, nhiều topic chồng lấp và 10% chưa link outcome. Cần so sánh với toàn bộ eligible bookings, kiểm tra response rates, và điều tra các bước pricing/host response bằng log vận hành hoặc thử nghiệm phù hợp.

Nếu macro-F1 là 0,82 nhưng APP_PAYMENT recall chỉ 0,40, model hoạt động tương đối tốt trung bình theo topic nhưng bỏ sót nhiều feedback APP_PAYMENT. Không nên dùng model này để đo prevalence APP_PAYMENT mà không cải thiện recall hoặc bổ sung human review.

Hành động có thể:
1. Audit fee disclosure và price breakdown trước bước xác nhận.
2. Kiểm tra host response time, tỷ lệ không phản hồi và quy trình escalation.
3. Audit app/payment error logs theo thời điểm và source.
4. Lấy mẫu human-coded mới để kiểm tra model performance theo topic.

Kết luận mẫu:

> “Trong 100 feedback hợp lệ, PRICING xuất hiện ở 30 phản hồi, HOST_RESPONSE ở 20 và AVAILABILITY ở 16; các topic có thể chồng lấp. Trong feedback có outcome liên kết, cancellation share lần lượt khoảng 64,3%, 73,7% và 80,0%. Đây là mô tả của nhóm đã phản hồi, không phải tỷ lệ trong toàn bộ bookings và không chứng minh topic gây hủy. Nhóm nên audit quy trình pricing và host response, đồng thời kiểm tra response bias và booking linkage trước khi ưu tiên thay đổi sản phẩm.”

## 16. Sản phẩm bàn giao và checklist nghiệm thu

### 16.1. Artifact cần bàn giao

| Artifact | Nội dung tối thiểu |
| --- | --- |
| Analysis brief | Câu hỏi, population, unit, period, mục đích |
| Data contract | Source, grain, keys, fields, retention, owner |
| Data quality profile | Missing, duplicates, language, linkage, maturity |
| Sampling plan | Frame, strata, sample method, weights nếu có |
| Preprocessing specification | Unicode, redaction, tokenizer, version |
| Codebook | Topic definitions, examples, inclusion/exclusion |
| Annotation report | Annotators, agreement, adjudication |
| Model evaluation | Holdout, precision/recall/F1, error analysis |
| Quantitative linkage | Grain, join keys, denominator, aggregate tables |
| Insight report | Topic counts, metrics, citations/paraphrases, caveats |
| Action plan | Hypothesis to verify, owner, next measurement |

### 16.2. Checklist trước khi phát hành

**Câu hỏi và mẫu**
- [ ] Câu hỏi kinh doanh và mục đích sử dụng rõ.
- [ ] Target population và observed feedback được phân biệt.
- [ ] Unit/grain và denominator được ghi.
- [ ] Response/nonresponse theo nhóm được kiểm tra nếu có frame.
- [ ] Không suy rộng voluntary sample thành toàn population.

**Privacy và preprocessing**
- [ ] Quyền sử dụng và nguồn được phê duyệt.
- [ ] Raw text được bảo vệ, không ghi đè.
- [ ] PII/sensitive details được redacted theo policy.
- [ ] Tokenizer và normalization phù hợp tiếng Việt.
- [ ] Từ phủ định, emoji và code-switching được cân nhắc.
- [ ] Version và lineage được lưu.

**Nhãn và model**
- [ ] Codebook có inclusion/exclusion và ví dụ.
- [ ] Có human review và adjudication.
- [ ] Agreement và class prevalence được báo.
- [ ] Test set tách khỏi tuning.
- [ ] Precision/recall/F1 theo topic được kiểm tra.
- [ ] Model errors theo language/source/market được xem xét.
- [ ] Topic model chỉ dùng discovery, topic names được xác nhận.

**Kết hợp và kể chuyện**
- [ ] Join keys và grain tương thích.
- [ ] Không fanout khi nối feedback_topics với booking metrics.
- [ ] Tỷ lệ có numerator/denominator rõ.
- [ ] Multi-label shares không bị diễn giải thành 100% composition.
- [ ] Text insight không bị diễn giải thành causal claim.
- [ ] Trích dẫn đã redacted và review.
- [ ] Limitations và uncertainty được đặt cạnh insight.
- [ ] Action có owner và cách đo lại.

## Ghi nhớ

Phân tích phản hồi văn bản hữu ích khi cần hiểu điều gì đứng sau một tín hiệu định lượng. Quy trình tốt bắt đầu bằng câu hỏi, population, grain và sampling frame; sau đó mới làm sạch tiếng Việt, xây codebook, human-code hoặc đánh giá model, rồi nối với metrics ở đúng grain.

Một chủ đề phổ biến trong feedback không tự đại diện cho toàn bộ khách hàng và không chứng minh nguyên nhân của cancellation. Hãy báo rõ ai đã phản hồi, ai chưa được quan sát, denominator của từng tỷ lệ, chất lượng nhãn và lỗi model. Dùng văn bản để tạo giả thuyết và định hướng điều tra; dùng dữ liệu vận hành, thiết kế thử nghiệm hoặc phương pháp nhân quả phù hợp để kiểm chứng tác động.

Trong **DATA_ANALYTICS**, một kết luận có căn cứ kết hợp quy mô định lượng, trải nghiệm định tính, giới hạn dữ liệu và bước xác minh tiếp theo. Mục tiêu không phải để mô hình thay con người đọc hiểu mọi phản hồi, mà là giúp nhóm tìm đúng vấn đề, kiểm tra bằng chứng và quyết định có trách nhiệm.

