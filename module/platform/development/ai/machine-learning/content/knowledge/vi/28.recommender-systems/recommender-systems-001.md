# Xác định bài toán gợi ý, người dùng, item và tín hiệu tương tác

Một hệ gợi ý không bắt đầu từ việc chọn thuật toán. Nó bắt đầu từ câu hỏi: **hệ thống cần gợi ý điều gì, cho ai, trong bối cảnh nào và dựa trên tín hiệu nào để biết một gợi ý có ích?** Nếu xác định sai đơn vị người dùng, item hoặc mục tiêu, một mô hình phức tạp vẫn có thể tối ưu nhầm hành vi.

Hệ gợi ý (recommender system) giúp chọn và sắp xếp các item phù hợp cho người dùng hoặc phiên sử dụng. Item có thể là sản phẩm, bài viết, video, khóa học, bài hát, nhà hàng, người bán hoặc một hành động tiếp theo. Dữ liệu đầu vào thường gồm lịch sử tương tác, thuộc tính user/item và ngữ cảnh tại thời điểm gợi ý.

Bài học thuộc chương **Hệ gợi ý** của module **AI_MACHINE_LEARNING**. Module hướng dẫn chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài này tập trung chuyển nhu cầu sản phẩm thành bài toán học máy rõ ràng, xác định user, item, context và định nghĩa tín hiệu tương tác có thể dùng để huấn luyện, đánh giá.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả hệ gợi ý và phân biệt nó với tìm kiếm hoặc quảng cáo.
2. Xác định mục tiêu gợi ý, đối tượng nhận gợi ý và đơn vị dự đoán.
3. Định nghĩa user, item, session và context phù hợp với sản phẩm.
4. Phân biệt explicit feedback và implicit feedback.
5. Thiết kế taxonomy cho impression, click, view, save, add-to-cart, purchase và phản hồi âm.
6. Hiểu giới hạn của dữ liệu không tương tác và sự khác nhau giữa preference với exposure.
7. Chọn formulation phù hợp: rating prediction, top-N ranking, next-item hoặc session-based recommendation.
8. Xác định candidate set, eligibility và các bước retrieval/ranking.
9. Xây dựng event schema và user-item interaction table có thể tái lập.
10. Thiết kế baseline và đánh giá offline/online theo mục tiêu thực tế.

## 2. Hệ gợi ý giải quyết bài toán nào?

### 2.1. Quá tải lựa chọn

Một nền tảng có thể có hàng nghìn sản phẩm hoặc hàng triệu nội dung. Người dùng không thể duyệt toàn bộ catalog. Hệ gợi ý rút gọn không gian lựa chọn và ưu tiên những item có khả năng phù hợp.

### 2.2. Cá nhân hóa

Hai người dùng có thể có mục tiêu và sở thích khác nhau. Một danh sách phổ biến chung không nhất thiết phù hợp với từng người. Hệ gợi ý dùng lịch sử tương tác, thuộc tính và ngữ cảnh để cá nhân hóa thứ tự hoặc tập item.

### 2.3. Khám phá và tiếp tục

Một số bề mặt gợi ý nhằm khám phá nội dung mới; một số nhằm tiếp tục video đang xem, gợi ý bài học tiếp theo hoặc sản phẩm bổ sung. Mỗi mục tiêu cần tín hiệu và metric khác nhau.

### 2.4. Những câu hỏi cần trả lời trước khi chọn thuật toán

- Người dùng đang cố hoàn thành việc gì?
- Hệ thống gợi ý item nào và item có sẵn ở thời điểm đó không?
- Gợi ý được hiển thị ở đâu: trang chủ, tìm kiếm, trang chi tiết, giỏ hàng hay thông báo?
- Có thể dùng lịch sử của người dùng hay chỉ có context hiện tại?
- Hành vi nào được xem là thành công?
- Một gợi ý sai gây hậu quả gì?
- Hệ thống cần phản hồi theo thời gian thực hay cập nhật theo batch?

Nếu chưa trả lời được những câu hỏi này, chưa nên bắt đầu bằng việc chọn collaborative filtering, matrix factorization hay deep learning.

## 3. Phân biệt hệ gợi ý, tìm kiếm và quảng cáo

Ba hệ thống có thể cùng xếp hạng item nhưng có mục tiêu và ràng buộc khác nhau.

| Hệ thống | Câu hỏi chính | Tín hiệu thường dùng |
| --- | --- | --- |
| Search | Item nào phù hợp nhất với truy vấn hiện tại? | Query, relevance, nội dung, độ mới, hành vi sau tìm kiếm. |
| Recommendation | Item nào có thể phù hợp với người dùng/context ngay cả khi họ chưa yêu cầu item cụ thể? | Lịch sử, sở thích, tương đồng, context, tương tác. |
| Advertising | Quảng cáo nào phù hợp và được phép phân phối theo mục tiêu đấu giá/chính sách? | Relevance, bid, budget, eligibility, conversion và policy. |

Một sản phẩm có thể kết hợp cả ba. Ví dụ trang tìm kiếm có thể dùng retrieval theo query rồi rerank bằng cá nhân hóa. Tuy nhiên, cần giữ rõ mục tiêu: search relevance không đồng nhất với long-term user satisfaction.

## 4. Xác định user, item và context

### 4.1. User là ai?

User là thực thể mà hệ thống cá nhân hóa gợi ý. Tùy sản phẩm, user có thể là:

- Tài khoản đã đăng nhập.
- Khách truy cập ẩn danh với cookie hoặc device identifier hợp lệ.
- Người dùng trong một tổ chức hoặc hộ gia đình.
- Một session hoặc phiên truy cập.
- Một nhóm người dùng nếu quyết định được đưa ra ở cấp nhóm.

Không mặc định mọi bản ghi đều có user_id ổn định. Nếu người dùng chưa đăng nhập, session_id có thể là đơn vị tạm thời. Nếu nhiều người dùng chung thiết bị, device_id không đồng nghĩa một người.

### 4.2. Item là gì?

Item là đơn vị được gợi ý. Cần xác định item có danh tính và vòng đời rõ:

- Sản phẩm có product_id và biến thể SKU.
- Video có video_id, series_id và episode_id.
- Bài viết có article_id và phiên bản nội dung.
- Khóa học có course_id và lesson_id.
- Nhà hàng có merchant_id và địa điểm cụ thể.

Nếu gộp item ở sai cấp, mô hình có thể học tín hiệu không đúng. Ví dụ gợi ý sản phẩm theo product_id nhưng tồn kho được quản lý theo SKU; item hết hàng có thể vẫn được xếp hạng.

### 4.3. Context

Context là thông tin mô tả tình huống tại thời điểm gợi ý:

- Thời gian, ngày trong tuần, mùa vụ.
- Thiết bị, ứng dụng, ngôn ngữ, khu vực.
- Trang hiện tại, truy vấn, danh mục đang xem.
- Session và các hành động gần đây.
- Giá, tồn kho, thời gian giao hàng.
- Loại bề mặt gợi ý và vị trí hiển thị.

Context giúp phân biệt sở thích dài hạn với nhu cầu tức thời. Người dùng thường nghe nhạc nhẹ vào buổi tối nhưng có thể tìm nhạc tập luyện vào buổi sáng.

### 4.4. Đơn vị dự đoán

Trước khi tạo dataset, hãy xác định một dòng trong bảng huấn luyện biểu diễn điều gì:

- Một cặp user–item.
- Một user tại một thời điểm.
- Một session–item.
- Một truy vấn–item.
- Một impression–item.
- Một chuỗi hành vi và item tiếp theo.

Đơn vị dự đoán quyết định cách tạo feature, label, candidate set và cách chia train/test.

### 4.5. Khóa và danh tính

ID nên ổn định trong phạm vi cần thiết và không bị tái sử dụng cho thực thể khác. Cần xử lý:

- Merge/split tài khoản.
- Sản phẩm đổi SKU hoặc ngừng bán.
- Nội dung bị xóa hoặc thay phiên bản.
- Người dùng ẩn danh chuyển sang đăng nhập.
- Nhiều ID đại diện cùng một thực thể.

Không dùng ID như feature số học tùy tiện. ID thường là khóa nối bảng hoặc embedding index, không có ý nghĩa khoảng cách số.

## 5. Xác định mục tiêu gợi ý

### 5.1. Relevance không phải một khái niệm duy nhất

Một item có thể phù hợp theo nhiều nghĩa:

- Người dùng sẽ click.
- Người dùng sẽ xem hết.
- Người dùng sẽ mua.
- Người dùng sẽ học xong bài.
- Người dùng sẽ quay lại nền tảng.
- Item giúp khám phá nội dung mới.

Các mục tiêu này có thể mâu thuẫn. Item có khả năng click cao chưa chắc tạo trải nghiệm dài hạn tốt; sản phẩm đắt tiền có thể tạo doanh thu cao nhưng không nhất thiết là lựa chọn phù hợp nhất cho người dùng.

### 5.2. Chuyển mục tiêu sản phẩm thành target

Ví dụ:

| Nhu cầu sản phẩm | Đơn vị dự đoán | Target có thể dùng |
| --- | --- | --- |
| Gợi ý sản phẩm trang chủ | User–item tại thời điểm request | Purchase hoặc click trong horizon xác định. |
| Gợi ý video tiếp theo | Session–video | Watch time/completion hoặc next play. |
| Gợi ý bài học tiếp theo | Learner–lesson | Bắt đầu hoặc hoàn thành lesson. |
| Gợi ý sản phẩm tương tự | Item–item | Cùng được xem/mua hoặc tương đồng nội dung. |
| Gợi ý trong giỏ hàng | User/session–item | Add-on purchase trong cùng đơn hoặc thời gian xác định. |
| Gợi ý tiếp tục nghe | User–track tại thời điểm | Play tiếp, completion hoặc save. |

Target cần có cửa sổ quan sát. Ví dụ “purchase trong 7 ngày sau impression” khác “purchase trong cùng session”.

### 5.3. Mục tiêu ngắn hạn và dài hạn

Metric click-through rate có thể tăng khi đề xuất nội dung gây tò mò nhưng ít giá trị lâu dài. Một hệ thống cần cân nhắc:

- Relevance tức thời.
- Mức hài lòng và giữ chân người dùng.
- Đa dạng và khám phá.
- Chất lượng nội dung.
- Doanh thu hoặc chuyển đổi.
- Công bằng giữa các nhóm nhà cung cấp/nội dung.

Không nên gộp mọi mục tiêu thành một nhãn duy nhất nếu chúng có ý nghĩa và chi phí khác nhau. Có thể dùng multi-task learning hoặc multi-objective ranking, nhưng phải định nghĩa từng mục tiêu và cách đánh đổi.

## 6. Explicit feedback và implicit feedback

### 6.1. Explicit feedback

Explicit feedback là phản hồi người dùng chủ động cung cấp:

- Rating 1–5 sao.
- Like/dislike.
- Thích hoặc không thích nội dung.
- Review có đánh giá.
- Phản hồi trực tiếp sau khi sử dụng.

Ưu điểm:

- Ý nghĩa tín hiệu thường rõ hơn.
- Có thể phân biệt mức độ yêu thích nếu thang đo phù hợp.
- Dễ định nghĩa target cho rating prediction hoặc classification.

Hạn chế:

- Chỉ một phần nhỏ người dùng đánh giá.
- Người chủ động đánh giá có thể khác người dùng thông thường.
- Thang rating có thể không đồng nhất giữa người dùng.
- Người dùng thường đánh giá mạnh khi trải nghiệm rất tốt hoặc rất tệ.

Rating 4 sao không nhất thiết có khoảng cách sở thích gấp đôi rating 2 sao. Cần hiểu thang đo trước khi dùng regression.

### 6.2. Implicit feedback

Implicit feedback được suy ra từ hành vi quan sát:

- Impression: item được hiển thị.
- Click: người dùng mở item.
- View/play: bắt đầu xem hoặc nghe.
- Dwell time: thời gian ở lại.
- Completion: xem/nghe/hoàn thành đến cuối.
- Save/favorite: lưu lại.
- Add-to-cart: thêm vào giỏ.
- Purchase/subscription: giao dịch hoặc đăng ký.
- Skip/hide: bỏ qua hoặc ẩn.

Các event có cường độ và ý nghĩa khác nhau. Purchase thường là tín hiệu mạnh hơn impression; click có thể là tín hiệu yếu; dwell time cần diễn giải theo loại nội dung.

### 6.3. Bảng so sánh

| Đặc điểm | Explicit feedback | Implicit feedback |
| --- | --- | --- |
| Nguồn | Người dùng chủ động phản hồi | Hành vi được ghi nhận |
| Ví dụ | Rating, like/dislike | Click, view, purchase |
| Độ phủ | Thường thấp | Thường cao hơn |
| Ý nghĩa | Gần với đánh giá trực tiếp | Cần suy luận từ hành vi |
| Nhãn âm | Có thể có dislike rõ ràng | Không tương tác thường chưa biết |
| Thiên lệch | Self-selection, extreme rating | Exposure, position, popularity, logging |
| Bài toán thường gặp | Rating prediction, preference classification | Ranking, retrieval, implicit matrix factorization |

Một hệ thống có thể kết hợp cả hai, nhưng cần giữ nguồn và độ tin cậy của từng tín hiệu.

## 7. Thiết kế taxonomy cho event tương tác

Không nên lưu mọi hành vi thành một cột interaction bằng 1. Hãy định nghĩa event có cấu trúc, ý nghĩa và thời điểm rõ ràng.

### 7.1. Event taxonomy mẫu

| Event | Ý nghĩa quan sát | Có thể dùng như |
| --- | --- | --- |
| impression | Item được đưa vào vùng hiển thị theo định nghĩa log | Exposure, candidate context |
| click | Mở item | Positive yếu hoặc engagement |
| detail_view | Xem trang chi tiết | Interest signal |
| dwell | Ở lại trong một khoảng thời gian | Engagement có điều kiện |
| save/favorite | Chủ động lưu | Positive tương đối mạnh |
| add_to_cart | Thêm vào giỏ | Intent signal |
| purchase | Hoàn tất mua | Conversion positive |
| subscribe | Đăng ký dịch vụ/nội dung | Strong positive |
| skip | Bỏ qua | Có thể là weak negative trong context |
| hide/not_interested | Chủ động yêu cầu ẩn | Explicit negative nếu event đáng tin |
| refund/cancel | Hoàn tiền/hủy | Kết quả hậu giao dịch, cần diễn giải riêng |

Event không tự mang ý nghĩa tuyệt đối. Ví dụ skip một video dài sau vài giây có thể là tín hiệu không phù hợp; skip một quảng cáo sau khi nội dung chính bắt đầu có thể phản ánh cơ chế giao diện.

### 7.2. Event schema

Một bản ghi event nên có các trường như:

| Trường | Ý nghĩa |
| --- | --- |
| event_id | ID duy nhất để deduplicate |
| event_type | impression, click, purchase... |
| event_time | Thời điểm hành vi thực sự xảy ra |
| ingest_time | Thời điểm hệ thống nhận log |
| user_id/session_id | Thực thể hoặc phiên |
| item_id | Item được tương tác |
| context_id/surface | Trang, vị trí hoặc bề mặt gợi ý |
| position | Vị trí item trong danh sách nếu có |
| request_id | Liên kết các item trong cùng request |
| model_version/policy_version | Hệ thống tạo danh sách |
| device/locale | Bối cảnh thiết bị và ngôn ngữ |
| dwell_ms/value | Cường độ hoặc giá trị event nếu phù hợp |
| propensity | Xác suất lựa chọn/exposure nếu được ghi nhận hợp lệ |

Phân biệt event_time và ingest_time rất quan trọng. Dữ liệu có thể đến trễ hoặc được gửi lại. Dùng ingest_time thay event_time có thể làm sai thứ tự hành vi.

### 7.3. Impression phải được định nghĩa rõ

Một item được trả về từ API chưa chắc đã được người dùng nhìn thấy. Có thể phân biệt:

- Candidate: item đủ điều kiện vào danh sách.
- Returned: item được backend trả về.
- Rendered: item được giao diện render.
- Viewable: item thực sự đi vào vùng có thể nhìn thấy theo định nghĩa sản phẩm.
- Examined: người dùng có khả năng chú ý, thường khó quan sát trực tiếp.

Nếu dùng tất cả các trạng thái này như một impression, mẫu số CTR và exposure sẽ sai. Cần định nghĩa event dựa trên khả năng đo lường và lưu phiên bản quy tắc.

### 7.4. Deduplication và idempotency

Một event có thể được gửi lại do retry hoặc lỗi mạng. Dùng event_id/request_id cùng quy tắc idempotency để tránh đếm một hành động nhiều lần.

Đồng thời, một người dùng có thể thực sự click nhiều lần. Không deduplicate chỉ dựa trên user_id và item_id nếu các lần tương tác có ý nghĩa riêng.

## 8. Chuyển event thành tín hiệu tương tác

### 8.1. Bảng user-item

Từ event log có thể tổng hợp thành các cặp user–item:

| user_id | item_id | clicks | saves | carts | purchases | last_event_time |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| U01 | I10 | 2 | 1 | 1 | 1 | 2026-12-01 |
| U01 | I12 | 3 | 0 | 0 | 0 | 2026-12-03 |
| U02 | I10 | 1 | 0 | 0 | 0 | 2026-12-04 |

Đây là bảng tổng hợp minh họa. Trong hệ thống thực, cần giữ cả event-level table để có thể tái tạo nhiều cửa sổ thời gian và định nghĩa target khác nhau.

### 8.2. Implicit interaction strength

Có thể tạo một trọng số tương tác từ nhiều loại event:

\[
r_{ui}=
w_c c_{ui}
+w_s s_{ui}
+w_a a_{ui}
+w_p p_{ui},
\]

trong đó c, s, a, p lần lượt là số click, save, add-to-cart và purchase; \(w_*\) là trọng số được lựa chọn theo ý nghĩa nghiệp vụ.

Ví dụ minh họa:

\[
r_{ui}=1\cdot clicks
+2\cdot saves
+3\cdot carts
+5\cdot purchases.
\]

Các hệ số không phải chân lý phổ quát. Cần thử sensitivity, tránh đếm lặp cùng một funnel event như nhiều bằng chứng độc lập nếu chúng là các bước của cùng một giao dịch.

### 8.3. Dwell time và completion

Thời gian xem có thể bị lệch:

- Video phát tự động nhưng người dùng rời màn hình.
- Trang mở lâu nhưng không được đọc.
- Nội dung dài có thời gian tự nhiên lớn hơn nội dung ngắn.
- Người dùng nghe nhạc trong nền.

Có thể dùng completion ratio, dwell time chuẩn hóa theo độ dài, hoặc bucket theo loại nội dung. Không xem dwell time thô là sở thích nếu chưa kiểm tra ngữ cảnh.

### 8.4. Time decay

Sở thích có thể thay đổi. Một trọng số giảm theo thời gian:

\[
w(\Delta t)=\exp(-\lambda\Delta t)
\]

hoặc theo half-life \(h\):

\[
w(\Delta t)=2^{-\Delta t/h}.
\]

Tương tác mới có trọng số cao hơn tương tác cũ. Half-life cần được chọn theo vòng đời sản phẩm và kiểm tra bằng validation theo thời gian.

### 8.5. Explicit negative và weak negative

Phân biệt:

- Explicit dislike/hide: người dùng chủ động phản hồi âm.
- Skip nhanh: có thể là tín hiệu yếu, cần ngữ cảnh.
- Impression không click: chỉ biết đã có cơ hội hiển thị theo định nghĩa log.
- Không có event: chưa biết user có thấy item hay không.

Không gán cùng một nhãn âm cho tất cả trường hợp.

### 8.6. Không biến missing thành zero một cách máy móc

Trong ma trận implicit feedback, ô trống thường biểu thị chưa quan sát. Nó khác với rating 0 hoặc dislike. Khi xây dựng loss, cần chọn rõ:

- Chỉ tối ưu trên observed positives và sampled candidates.
- Dùng exposure/non-click làm tín hiệu có điều kiện.
- Dùng confidence weighting cho implicit feedback.
- Giữ trạng thái unknown nếu dữ liệu không đủ căn cứ.

## 9. Các formulation của bài toán gợi ý

### 9.1. Rating prediction

Dự đoán rating người dùng có thể cho item:

\[
\hat r_{ui}=f(u,i).
\]

Đây là bài toán regression hoặc ordinal prediction. Metric thường dùng MAE/RMSE nhưng không trực tiếp đo chất lượng danh sách top-N.

### 9.2. Top-N recommendation

Với user u, xếp hạng tập item đủ điều kiện \(\mathcal I_u\) theo score:

\[
\operatorname{TopN}(u)=
\operatorname{arg\,topN}_{i\in\mathcal I_u}s(u,i).
\]

Mục tiêu là đưa các item phù hợp lên đầu danh sách, không nhất thiết dự đoán rating chính xác.

### 9.3. Next-item recommendation

Dự đoán item tiếp theo trong chuỗi tương tác:

\[
\hat i_{t+1}=f(i_1,i_2,\ldots,i_t).
\]

Thứ tự và khoảng cách thời gian giữa event quan trọng. Một mô hình chỉ dùng tổng lịch sử có thể bỏ lỡ ý định tức thời.

### 9.4. Session-based recommendation

Khi không có user_id ổn định, mô hình dùng các hành vi trong session hiện tại:

\[
\hat i_{t+1}=f(\text{session events up to }t).
\]

Phù hợp với khách vãng lai, phiên mua sắm hoặc lượt xem nội dung ngắn.

### 9.5. Item-to-item recommendation

Gợi ý item tương tự hoặc thường đi cùng một item:

\[
s(i,j)=\operatorname{similarity}(i,j).
\]

Đây là dạng phù hợp cho “sản phẩm tương tự”, “người xem item này cũng xem...” hoặc bổ sung trong giỏ hàng. Tương tự nội dung và đồng xuất hiện là hai khái niệm khác nhau; cần chọn theo mục tiêu.

### 9.6. Context-aware recommendation

Điểm gợi ý phụ thuộc user, item và context:

\[
s(u,i,c)=f(u,i,c).
\]

Ví dụ cùng một user có thể muốn nội dung khác nhau theo thời gian, vị trí, thiết bị hoặc trang hiện tại.

## 10. Candidate generation và ranking

Trong catalog lớn, không nên chấm điểm mọi item cho mọi user ở mỗi request. Một hệ gợi ý thực tế thường chia thành các bước:

1. **Eligibility/filtering:** loại item không thể hoặc không được phép hiển thị.
2. **Candidate generation/retrieval:** tìm một tập item nhỏ có khả năng phù hợp.
3. **Ranking:** chấm điểm và sắp xếp các candidate theo mục tiêu.
4. **Post-ranking:** áp dụng ràng buộc về đa dạng, lặp lại, quota hoặc chính sách.
5. **Serving/logging:** trả danh sách và ghi lại chính xác những gì đã được render/view.

Ví dụ catalog có 2 triệu sản phẩm. Retrieval có thể lấy vài trăm hoặc vài nghìn candidate từ nhiều nguồn, sau đó ranker xếp hạng để chọn 20 item đầu. Số lượng cụ thể phụ thuộc latency, catalog, phần cứng và độ chính xác cần đạt.

### 10.1. Eligibility khác relevance

Eligibility trả lời item có được phép xuất hiện trong request này không:

- Còn hàng và có thể giao tới khu vực hiện tại.
- Nội dung chưa bị gỡ, chưa hết hạn hoặc chưa bị chặn theo quyền.
- Người dùng chưa mua item nếu sản phẩm không muốn gợi ý mua lại.
- Item phù hợp độ tuổi, ngôn ngữ hoặc gói dịch vụ.
- Item không vi phạm chính sách hoặc giới hạn pháp lý.

Relevance trả lời item đủ điều kiện nào phù hợp hơn với user/context. Không để ranker học cách đưa item không đủ điều kiện lên cao rồi trông chờ post-filter loại bỏ tất cả; việc này làm giảm số candidate hữu ích và gây thiếu hụt kết quả.

### 10.2. Candidate generation

Candidate có thể đến từ nhiều nguồn:

- Popularity theo toàn hệ thống hoặc theo danh mục.
- Item tương tự với các item user vừa xem.
- Collaborative filtering từ user/item có hành vi gần nhau.
- Content-based retrieval theo embedding hoặc thuộc tính.
- Lịch sử gần đây, item đang học hoặc nội dung tiếp theo.
- Candidate do nghiệp vụ, biên tập viên hoặc chiến dịch cung cấp.

Các nguồn được hợp nhất, deduplicate và gắn metadata nguồn. Nên đo **candidate recall**: trong tập item liên quan theo định nghĩa đánh giá, retrieval đã đưa được bao nhiêu item vào candidate set.

Nếu item liên quan không được retrieval đưa vào, ranker không thể xếp nó lên đầu. Vì vậy cần đánh giá retrieval riêng với ranking.

### 10.3. Ranking

Ranker nhận các cặp candidate user–item cùng context và tính:

\[
s(u,i,c)=f(\text{user features},\text{item features},c).
\]

Feature có thể gồm:

- User: lịch sử, sở thích, mức độ hoạt động, giai đoạn vòng đời.
- Item: danh mục, độ mới, chất lượng, giá, thời lượng, trạng thái.
- Cross features: mức tương đồng user–item, số lần tương tác trước, độ phù hợp theo context.
- Context: vị trí hiển thị, thời điểm, trang, thiết bị, truy vấn.
- Exposure: nguồn candidate, vị trí và policy đã tạo impression.

Điểm ranking chỉ có ý nghĩa theo mục tiêu huấn luyện. Nếu label là click, ranker học xu hướng click; điều đó không tự đồng nghĩa với hài lòng, học tập hiệu quả hoặc giá trị dài hạn.

### 10.4. Post-ranking và ràng buộc

Sau ranking có thể cần:

- Giới hạn số item cùng một nhà cung cấp hoặc chủ đề.
- Tránh lặp item đã xem gần đây.
- Đảm bảo đa dạng danh mục và mức độ mới.
- Áp dụng quota hoặc quy tắc biên tập đã công bố.
- Kiểm tra lại availability và policy ngay trước khi trả kết quả.

Các ràng buộc phải được đo và log. Nếu post-ranking thay đổi thứ tự, cần ghi cả thứ tự trước và sau để có thể giải thích kết quả.

## 11. Exposure bias và dữ liệu không tương tác

Một trong những sai lầm lớn khi tạo dữ liệu gợi ý là xem mọi cặp user–item không có tương tác như negative.

Trong thực tế, user chỉ có thể click item mà họ có cơ hội nhìn thấy. Một item không có click có thể:

- Chưa từng được đưa vào candidate set.
- Được trả về nhưng không render.
- Render ở vị trí ngoài vùng nhìn thấy.
- Được hiển thị nhưng user chưa chú ý.
- Được nhìn thấy nhưng không phù hợp.

Chỉ trường hợp cuối mới là bằng chứng tương đối rõ về sự không phù hợp, và ngay cả vậy cũng phụ thuộc mục tiêu. Không có tương tác không đồng nghĩa dislike.

### 11.1. Exposure và position bias

Item ở vị trí đầu thường có xác suất được nhìn thấy và click cao hơn item ở cuối danh sách. Do đó, click phản ánh cả relevance lẫn exposure/position:

\[
P(click\mid u,i,\text{position})
\]

không chỉ phụ thuộc preference của user với item.

Nếu mô hình cũ luôn xếp một nhóm item lên đầu, các item đó nhận nhiều impression/click hơn và tiếp tục được mô hình mới học là phổ biến. Đây là feedback loop.

### 11.2. Ghi impression đúng cách

Một impression record nên lưu tối thiểu:

- request_id và impression_id.
- user/session và item.
- thời điểm, bề mặt, vị trí hiển thị.
- candidate source và model/policy version.
- trạng thái rendered/viewable nếu đo được.
- xác suất chọn hoặc propensity nếu có cơ chế logging phù hợp.
- context và các điều kiện eligibility tại thời điểm đó.

Không suy ra impression từ bảng item được backend trả về nếu không biết item có thực sự được render hoặc viewable hay không.

### 11.3. Counterfactual và propensity

Nếu biết xác suất một item được hiển thị trong policy logging, có thể dùng inverse propensity weighting (IPS) để hiệu chỉnh một phần thiên lệch exposure:

\[
w_i=\frac{1}{\pi_i},
\]

trong đó \(\pi_i\) là xác suất exposure/selection theo policy đã log.

Ước lượng IPS có thể có phương sai rất lớn khi propensity nhỏ. Một số hệ thống clipping trọng số hoặc dùng self-normalized IPS, nhưng phải báo rõ lựa chọn và đánh giá độ nhạy.

IPS chỉ đáng tin khi:

- Propensity được log đúng tại thời điểm policy chọn item.
- Các hành động có xác suất dương trong vùng cần đánh giá (positivity/overlap).
- Logging policy và đơn vị hành động được định nghĩa nhất quán.
- Không bỏ sót yếu tố quyết định exposure quan trọng.

Không thể tính propensity đáng tin chỉ từ click log sau khi sự kiện đã xảy ra.

## 12. Negative sampling và nhãn huấn luyện

Các hệ gợi ý thường có số cặp user–item chưa tương tác rất lớn. Huấn luyện trên toàn bộ cặp này có thể không khả thi và tạo ra nhiều negative giả.

### 12.1. Các loại negative

- **Exposed non-click:** item được hiển thị/viewable nhưng không click trong cửa sổ quan sát.
- **Explicit negative:** user chủ động dislike, hide hoặc báo không quan tâm.
- **Sampled unobserved item:** item được lấy mẫu từ catalog nhưng chưa thấy tương tác.
- **Hard negative:** item gần với positive theo một tiêu chí nào đó nhưng không được chọn trong bối cảnh đã quan sát.

Các loại này có độ tin cậy khác nhau. Exposed non-click vẫn chịu position bias; sampled unobserved item không phải negative đã được xác nhận.

### 12.2. Sampling distribution

Có thể lấy negative:

- Uniform từ item đủ điều kiện.
- Theo popularity, để gần phân phối item người dùng có cơ hội gặp.
- Theo danh mục hoặc nhóm candidate.
- Theo hard-negative mining từ retrieval/ranker hiện tại.

Mỗi cách lấy mẫu tạo ra một bài toán phân biệt khác nhau. Nếu train bằng negative uniform nhưng production candidate chủ yếu là popular items, phân phối train và serving có thể lệch.

### 12.3. Tỷ lệ positive/negative

Lấy 1 positive và 4 negative là một lựa chọn thực hành có thể thử, không phải tỷ lệ phổ quát. Cần ghi:

- Cách chọn negative.
- Số negative trên mỗi positive.
- Có lấy mẫu theo user/item hay không.
- Seed và thời điểm catalog.
- Có loại item đã mua/đã xem khỏi candidate hay không.

Khi thay tỷ lệ hoặc phân phối negative, calibration và threshold score có thể thay đổi. Không so sánh score giữa các mô hình nếu tập candidate và sampling protocol khác nhau mà không giải thích.

### 12.4. Label horizon và attribution

Một click sau impression 10 phút khác purchase sau 7 ngày. Cần định nghĩa:

- Sự kiện mục tiêu.
- Cửa sổ attribution.
- Quy tắc attribution nếu có nhiều impression.
- Thời gian chờ để nhãn trưởng thành.
- Cách xử lý cancel/refund hoặc sự kiện đến trễ.

Không đánh dấu impression là negative khi cửa sổ chuyển đổi vẫn chưa kết thúc. Đây là delayed label bias.

## 13. Tạo dữ liệu huấn luyện theo thời điểm

Một dòng training example có thể biểu diễn một impression–item:

| Trường | Ví dụ | Vai trò |
|---|---|---|
| request_id | R100 | Nhóm các item trong cùng request |
| impression_id | IMP1002 | Khóa duy nhất của lần hiển thị |
| user_id | U01 | Người nhận gợi ý |
| item_id | I20 | Item được hiển thị |
| event_time | 2026-12-01 09:00 | Thời điểm impression |
| position | 3 | Vị trí |
| surface | home | Bề mặt |
| item_category | programming | Thuộc tính item |
| user_recent_category | data | Lịch sử có trước cutoff |
| label_click_1h | 1 | Click trong một giờ |
| label_purchase_7d | 0 | Purchase trong bảy ngày |

### 13.1. Point-in-time correctness

Mọi feature phải được tính từ thông tin có sẵn tại thời điểm request. Ví dụ:

- user_total_purchases phải chỉ đếm purchase trước impression.
- item_popularity_7d phải dùng cửa sổ bảy ngày kết thúc trước impression.
- inventory_at_request phải là tồn kho tại thời điểm đó, không phải tồn kho hiện tại.
- user_last_seen không được dùng sự kiện xảy ra sau impression.

Nếu join bảng tổng hợp hiện tại vào impression lịch sử, dữ liệu tương lai có thể lọt vào feature và làm offline metric cao giả tạo.

### 13.2. Mature labels

Nếu target là purchase trong bảy ngày sau impression, chỉ dùng các impression đã có đủ bảy ngày quan sát khi tạo nhãn âm. Các impression mới hơn cần ở trạng thái pending.

### 13.3. Chia tập theo thời gian

Với recommendation, random split theo dòng thường gây leakage:

- Cùng user có lịch sử ở train và test.
- Tương tác tương lai của item lọt vào feature.
- Một session bị chia đôi giữa train/test.
- Item popularity được tính từ cả giai đoạn test.

Một thiết kế thường dùng:

1. Train: các request trước thời điểm T1.
2. Validation: request trong khoảng T1 đến T2.
3. Test: request sau T2, với label horizon đã trưởng thành.
4. Mọi feature ở mỗi request chỉ dùng lịch sử trước request.

Nếu mục tiêu là cold-start user/item, cần thêm split theo user hoặc item chưa xuất hiện trong train. Split theo thời gian và split theo thực thể trả lời hai câu hỏi tổng quát hóa khác nhau.

## 14. Đánh giá offline cho ranking

Không có metric duy nhất phù hợp mọi hệ gợi ý. Chọn metric theo mục tiêu và đơn vị hiển thị.

### 14.1. Precision@K và Recall@K

Với tập item liên quan \(R_u\) của user \(u\) và danh sách top-K \(L_u\):

\[
Precision@K=\frac{|L_u\cap R_u|}{K}
\]

\[
Recall@K=\frac{|L_u\cap R_u|}{|R_u|}.
\]

Precision@K đo tỷ lệ item liên quan trong danh sách top-K. Recall@K đo phần item liên quan được tìm thấy.

Nếu mỗi user chỉ có một positive trong test, Recall@K còn được gọi là hit rate theo cách tính có/không có positive trong top-K. Cần ghi rõ cách xử lý user không có positive trong cửa sổ test.

### 14.2. Mean Reciprocal Rank (MRR)

MRR đánh giá vị trí của kết quả liên quan đầu tiên:

\[
MRR=\frac{1}{|U|}\sum_{u\in U}\frac{1}{rank_u},
\]

trong đó \(rank_u\) là thứ hạng của item liên quan đầu tiên; nếu không có item liên quan trong top-K, reciprocal rank bằng 0.

MRR phù hợp khi ưu tiên tìm được một kết quả đúng sớm, ví dụ gợi ý bài học tiếp theo.

### 14.3. Discounted Cumulative Gain và NDCG

DCG tại K:

\[
DCG@K=\sum_{r=1}^{K}\frac{2^{rel_r}-1}{\log_2(r+1)}.
\]

NDCG chuẩn hóa DCG theo thứ tự lý tưởng:

\[
NDCG@K=\frac{DCG@K}{IDCG@K}.
\]

NDCG phù hợp khi relevance có nhiều mức, ví dụ click là mức yếu, save mạnh hơn và purchase là tín hiệu mạnh. Nhưng mức relevance và gain phải được định nghĩa nhất quán.

### 14.4. Rating prediction

Nếu bài toán dự đoán rating, có thể dùng:

\[
MAE=\frac{1}{n}\sum_i|r_i-\hat r_i|
\]

\[
RMSE=\sqrt{\frac{1}{n}\sum_i(r_i-\hat r_i)^2}.
\]

MAE/RMSE đo sai số rating nhưng không trực tiếp đo thứ tự top-N. Một mô hình có RMSE tốt hơn chưa chắc tạo danh sách gợi ý tốt hơn.

### 14.5. Candidate recall và ranking metric

Đánh giá hai tầng:

- Retrieval: recall của candidate set trước ranking.
- Ranking: NDCG/Recall/Precision/MRR trong candidate set được cung cấp.

Nếu chỉ báo ranking metric sau retrieval, cần nói rõ candidate generation và tập ứng viên đánh giá. Ranker không thể tìm positive bị loại ở bước retrieval.

## 15. Đánh giá chất lượng sản phẩm ngoài relevance

Một danh sách có click cao vẫn có thể lặp lại, thiếu đa dạng hoặc chỉ ưu tiên item phổ biến. Nên theo dõi thêm:

### 15.1. Coverage

Tỷ lệ item trong catalog được hệ thống đưa vào danh sách hoặc được gợi ý ít nhất một lần:

\[
Coverage=\frac{|\text{items recommended}|}{|\text{eligible catalog}|}.
\]

Coverage thấp có thể là chủ ý nếu catalog quá lớn, nhưng cũng có thể cho thấy hệ thống chỉ lặp một nhóm item.

### 15.2. Diversity

Đo mức đa dạng danh mục, chủ đề hoặc nhà cung cấp trong danh sách. Có thể dùng intra-list diversity dựa trên độ khác nhau giữa các cặp item. Cần chọn taxonomy/metric phản ánh sự đa dạng có ích cho user.

### 15.3. Novelty và serendipity

- Novelty đo mức độ ít phổ biến hoặc ít quen thuộc của item được gợi ý.
- Serendipity nhấn mạnh gợi ý vừa hữu ích vừa bất ngờ theo cách tích cực.

Không nên tối đa novelty bằng cách đưa item ngẫu nhiên, không liên quan.

### 15.4. Calibration và phân phối đề xuất

Kiểm tra hệ thống có đề xuất danh mục theo tỷ lệ phù hợp với sở thích hoặc nhu cầu đã biết của user hay không. Đồng thời theo dõi mức tập trung impression/click vào một số ít item hoặc nhà cung cấp.

### 15.5. Fairness và constraints

Tùy sản phẩm, cần theo dõi exposure giữa nhóm nội dung, nhà cung cấp hoặc user segment. Một metric relevance trung bình có thể che giấu việc một nhóm ít được hiển thị hoặc một nhóm user nhận kết quả kém hơn.

Định nghĩa fairness phải gắn với mục tiêu và chính sách sản phẩm; không có một công thức công bằng chung cho mọi hệ gợi ý.

## 16. Baseline nên có trước khi dùng mô hình phức tạp

Baseline giúp xác định mô hình có tạo giá trị thực hay chỉ tạo độ phức tạp.

### 16.1. Popularity baseline

Gợi ý item phổ biến trong cửa sổ thời gian gần đây, có thể theo danh mục hoặc khu vực. Cần dùng popularity tính từ quá khứ của request, không dùng tổng tương tác toàn bộ dữ liệu nếu đang đánh giá lịch sử.

### 16.2. Most recent / trending

Gợi ý nội dung mới hoặc đang tăng tương tác. Phù hợp với tin tức, sự kiện, nội dung mới xuất bản.

### 16.3. Item-to-item co-occurrence

Gợi ý item thường được xem/mua cùng một item. Cần xác định cửa sổ session/đơn hàng và tránh để các event tương lai lọt vào thống kê.

### 16.4. Content-based baseline

So sánh thuộc tính hoặc embedding của item với lịch sử user. Hữu ích khi item mới chưa có nhiều tương tác.

### 16.5. Random eligible baseline

Random trong tập item đủ điều kiện có thể làm mốc sanity check. Không dùng random từ toàn bộ catalog nếu nhiều item không thể hiển thị.

### 16.6. Collaborative filtering và matrix factorization

Collaborative filtering khai thác mẫu tương tác chung giữa nhiều user và item. User-based tìm những người có lịch sử tương tự; item-based tìm các item thường được cùng nhóm người dùng tương tác. Matrix factorization học vector tiềm ẩn cho user và item để dự đoán mức độ phù hợp hoặc tạo candidate.

Phương pháp này có thể khám phá sở thích không được mô tả trong metadata, nhưng phụ thuộc vào tương tác đủ đại diện. Ma trận thưa, user/item mới và exposure bias là các giới hạn cần kiểm tra. Đây là baseline tiếp theo hợp lý sau popularity và content-based khi dữ liệu tương tác đã đủ chất lượng.

### 16.7. Hybrid recommender và embedding retrieval

Hybrid kết hợp content features, collaborative signals, context và popularity/rules. Cách kết hợp có thể là trộn candidate từ nhiều nguồn, ghép feature cho ranker hoặc kết hợp score. Hybrid thường giúp xử lý cold start tốt hơn một nguồn đơn lẻ, nhưng cần đo đóng góp của từng nguồn và tránh để một nguồn phổ biến lấn át các nguồn khác.

Matrix factorization hoặc two-tower model có thể ánh xạ user/context và item vào vector để truy xuất candidate bằng approximate nearest neighbors. Embedding retrieval cần được đánh giá bằng candidate recall, sau đó đánh giá ranker riêng; vector gần nhau không tự bảo đảm item phù hợp với mục tiêu sản phẩm.

### 16.8. Trình tự xây baseline

Một trình tự thực nghiệm có thể là popularity/trending, content similarity hoặc item-item co-occurrence, collaborative filtering/matrix factorization, rồi ranker có feature và context. Chỉ chuyển sang hybrid hoặc neural retrieval khi baseline đã rõ, dữ liệu đủ và mức cải thiện bù được chi phí vận hành.

## 17. Cold start và dữ liệu thưa

### 17.1. New user

Người dùng mới chưa có lịch sử. Có thể:

- Dùng popularity theo context hoặc danh mục.
- Hỏi người dùng chọn sở thích ban đầu.
- Dùng session events hiện tại.
- Dùng content-based từ item vừa xem.
- Dần cá nhân hóa khi có đủ tín hiệu.

### 17.2. New item

Item mới chưa có interaction. Có thể dùng:

- Metadata: category, tags, author, language, price, duration.
- Text/image/audio embedding.
- Similar items theo nội dung.
- Exploration có kiểm soát để thu thập exposure và feedback.

### 17.3. Sparse interaction

Ma trận user–item thường rất thưa. Một user chỉ tương tác với một phần rất nhỏ catalog. Cần phân biệt:

- Không có tương tác vì chưa được expose.
- Đã expose nhưng không chọn.
- Tương tác đã xảy ra nhưng log bị thiếu.

Không lấp mọi ô trống bằng zero rồi coi đó là preference âm.

## 18. Thực hành Python: tạo impression-level label

Ví dụ sau giả định event log có impression_id được gắn vào conversion theo một attribution rule đã định nghĩa. Chỉ những impression đã viewable và có đủ cửa sổ quan sát mới được đưa vào tập nhãn hoàn chỉnh.

~~~python
import pandas as pd

events = events.copy()
events["event_time"] = pd.to_datetime(events["event_time"], utc=True)

impressions = events[
    (events["event_type"] == "impression")
    & (events["viewable"] == True)
].copy()

purchases = events[
    (events["event_type"] == "purchase")
    & events["attributed_impression_id"].notna()
].copy()

positive_impression_ids = set(
    purchases["attributed_impression_id"].unique()
)

horizon = pd.Timedelta(days=7)
as_of_time = pd.Timestamp("2026-12-15", tz="UTC")

# Chỉ giữ impression đã có đủ 7 ngày để quan sát conversion.
mature = impressions[
    impressions["event_time"] + horizon <= as_of_time
].copy()

mature["label_purchase_7d"] = (
    mature["impression_id"].isin(positive_impression_ids)
).astype("int8")

training_rows = mature[
    [
        "request_id",
        "impression_id",
        "user_id",
        "item_id",
        "event_time",
        "position",
        "surface",
        "label_purchase_7d",
    ]
]

print(training_rows["label_purchase_7d"].value_counts(dropna=False))
~~~

Đây là ví dụ minh họa, cần điều chỉnh theo event schema thực tế:

- Conversion phải được gắn vào impression hợp lệ theo attribution policy; không chỉ dựa vào user_id/item_id nếu có nhiều impression cùng item.
- Cần xác minh purchase xảy ra sau impression và nằm trong đúng horizon.
- Nếu attribution id không được ghi trực tiếp, phải thiết kế join theo thời gian và quy tắc attribution rõ ràng.
- Impression chưa viewable không nên tự động gán label 0.
- Impression chưa mature phải để pending, không biến thành negative.
- Cần deduplicate event và xử lý cancel/refund theo định nghĩa target.

## 19. Thực hành Python: metric ranking ở mức user

Đoạn mã dưới đây tính Precision@K, Recall@K và NDCG@K cho danh sách đã xếp hạng. relevance là mức liên quan của từng item theo nhãn đánh giá; item không có trong dictionary được xem là relevance 0 trong candidate set.

~~~python
import numpy as np

def precision_recall_at_k(ranked_items, relevant_items, k):
    top_k = ranked_items[:k]
    hits = sum(item in relevant_items for item in top_k)

    precision = hits / k if k else 0.0
    recall = hits / len(relevant_items) if relevant_items else 0.0
    return precision, recall


def ndcg_at_k(ranked_items, relevance, k):
    gains = np.array(
        [relevance.get(item, 0.0) for item in ranked_items[:k]],
        dtype=float,
    )
    discounts = np.log2(np.arange(2, len(gains) + 2))
    dcg = np.sum((2 ** gains - 1) / discounts)

    ideal_gains = np.sort(
        np.array(list(relevance.values()), dtype=float)
    )[::-1][:k]
    ideal_discounts = np.log2(np.arange(2, len(ideal_gains) + 2))
    idcg = np.sum((2 ** ideal_gains - 1) / ideal_discounts)

    return float(dcg / idcg) if idcg > 0 else 0.0


ranked = ["I7", "I2", "I9", "I4", "I1"]
relevance = {"I2": 3, "I4": 2, "I8": 1}
relevant = {item for item, grade in relevance.items() if grade > 0}

precision, recall = precision_recall_at_k(ranked, relevant, k=3)
ndcg = ndcg_at_k(ranked, relevance, k=3)

print("Precision@3:", precision)
print("Recall@3:", recall)
print("NDCG@3:", ndcg)
~~~

Khi tổng hợp qua nhiều user, cần định nghĩa user nào được đưa vào mẫu số, cách xử lý user không có relevant item và cách tính macro/micro. Không chỉ tính metric trên một danh sách ví dụ rồi xem đó là đánh giá mô hình.

## 20. Đánh giá offline và online

### 20.1. Offline evaluation

Ưu điểm:

- Có thể lặp lại và so sánh nhiều mô hình.
- Ít rủi ro cho người dùng.
- Hữu ích để sàng lọc feature, candidate generation và ranking.

Giới hạn:

- Chỉ đo hành vi được ghi nhận dưới policy cũ.
- Chịu exposure bias và selection bias.
- Không quan sát được phản ứng với item chưa từng được hiển thị.
- Metric offline không bảo đảm hiệu quả online.

### 20.2. Online A/B test

Khi hệ thống đủ an toàn để thử nghiệm, chia traffic ngẫu nhiên giữa control và treatment theo đơn vị phù hợp (thường là user hoặc account để tránh cùng user đổi policy liên tục).

Định nghĩa trước:

- Primary metric, ví dụ qualified engagement hoặc conversion.
- Guardrail: latency, error rate, hide/report, refund, retention.
- Thời gian chạy và cỡ mẫu.
- Quy tắc loại trừ bot/internal accounts.
- Cách xử lý novelty effect và seasonal effects.

Không dừng thử nghiệm chỉ vì một ngày đầu metric tăng. Cần tuân thủ thiết kế thống kê, kiểm tra sample ratio mismatch và xem kết quả theo phân khúc.

### 20.3. Không tối ưu một metric đơn lẻ

CTR tăng nhưng thời gian học hữu ích giảm có thể là kết quả xấu. Doanh thu tăng nhưng refund/complaint tăng cũng có thể không chấp nhận được. Nên kết hợp primary metric với guardrails và phân tích dài hạn.

## 21. Quy trình thiết kế bài toán gợi ý từ đầu đến cuối

Một quy trình thực tế:

1. Xác định user, item, context và bề mặt hiển thị.
2. Chọn đơn vị dự đoán và mục tiêu chính.
3. Định nghĩa event taxonomy, impression và attribution.
4. Kiểm tra exposure, logging, missing và deduplication.
5. Tạo candidate set đủ điều kiện theo từng request.
6. Xây dựng baseline popularity/content/item-to-item.
7. Chọn formulation: rating, ranking, next-item hoặc session-based.
8. Tạo feature point-in-time và label với horizon rõ.
9. Chia train/validation/test theo thời gian hoặc thực thể phù hợp.
10. Đánh giá retrieval và ranking riêng.
11. Đánh giá coverage, diversity, novelty, fairness và latency.
12. Thử nghiệm online với guardrails khi đủ điều kiện.
13. Theo dõi drift, feedback loop và thay đổi catalog.

## 22. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Gộp mọi tương tác thành positive | Mất khác biệt về ý nghĩa tín hiệu | Giữ event type và strength riêng |
| Xem không tương tác là dislike | Sinh nhiều negative giả | Dùng exposure và trạng thái unknown |
| Không log impression/position | Không đo được exposure bias | Ghi request, render, viewable và position |
| Chỉ đánh giá ranker, bỏ retrieval | Không thấy positive bị loại trước ranking | Báo candidate recall riêng |
| Random split theo dòng | Leakage user/session/time | Split theo thời gian hoặc thực thể |
| Dùng feature tổng hợp hiện tại cho lịch sử | Tương lai lọt vào train | Point-in-time join |
| Gán label 0 trước khi hết horizon | Delayed conversion bị thành negative | Chỉ dùng mature labels |
| Lấy negative uniform nhưng serving candidate khác hẳn | Train/serve mismatch | Đồng bộ sampling với candidate distribution |
| Tối ưu CTR duy nhất | Click tăng nhưng giá trị dài hạn giảm | Thêm guardrails và outcome chất lượng |
| Không xử lý cold start | User/item mới không có kết quả | Popularity, content và exploration |
| Không deduplicate event | Interaction strength bị phóng đại | Event ID và idempotency |
| Đưa item không eligible vào candidate | Danh sách không thể phục vụ | Eligibility filter theo request |

## 23. Bài tập thực hành

### Bài tập 1 — Xác định đơn vị dự đoán

Một nền tảng muốn gợi ý bài học tiếp theo trong một session. Người dùng có thể chưa đăng nhập và có nhiều session trong ngày.

1. Chọn user/session/item và đơn vị một dòng training example.
2. Xác định context cần lưu.
3. Định nghĩa target và cửa sổ quan sát.
4. Nêu cách chia train/test để tránh cùng session xuất hiện ở cả hai tập.

### Bài tập 2 — Explicit và implicit feedback

Một user có các event: impression, click, xem 3 giây, save, add-to-cart, purchase và refund sau 2 ngày.

1. Xếp các event theo mức độ tín hiệu có thể dùng, nhưng nêu rõ vì sao không có thứ tự phổ quát.
2. Refund nên được biểu diễn như thế nào?
3. Vì sao impression không click không luôn là negative?

### Bài tập 3 — Exposure bias

Một ranker cũ luôn đưa item A lên vị trí 1. Item B thường ở vị trí 10. A có CTR 12%, B có CTR 2%.

1. Vì sao chưa thể kết luận A phù hợp hơn B?
2. Cần log những trường nào để phân tích?
3. Propensity có thể hỗ trợ đánh giá counterfactual như thế nào và có giới hạn gì?

### Bài tập 4 — Chọn metric

Một sản phẩm gợi ý bài học tiếp theo, trong đó chỉ cần một bài phù hợp xuất hiện sớm trong top 5. Một sản phẩm khác gợi ý danh sách 20 video để khám phá.

1. Metric nào phù hợp hơn cho trường hợp đầu?
2. Metric nào cần thêm cho trường hợp khám phá?
3. Vì sao RMSE không đủ để đánh giá cả hai danh sách?

### Bài tập 5 — Data leakage và label horizon

Một impression xảy ra ngày 1/12. Target là purchase trong 7 ngày. Dataset được tạo ngày 4/12 và dòng chưa có purchase được gán label 0.

1. Sai sót nằm ở đâu?
2. Khi nào impression này đủ mature để gán negative?
3. Nêu thêm hai ví dụ feature leakage trong recommender.

## 24. Gợi ý tự đối chiếu

### Đáp án Bài tập 1

Đơn vị dự đoán có thể là session–item tại mỗi bước trong session; user tạm thời là session_id nếu chưa đăng nhập. Context gồm item vừa xem, thứ tự event, thời gian, bề mặt, thiết bị và trạng thái session. Target có thể là item tiếp theo được click/play trong một horizon xác định. Chia train/test theo session và thời gian để toàn bộ một session chỉ thuộc một tập, đồng thời không dùng event sau cutoff.

### Đáp án Bài tập 2

Click, save, add-to-cart và purchase có thể là tín hiệu tích cực với cường độ khác nhau; view 3 giây phụ thuộc độ dài nội dung và autoplay. Không có thứ tự chung vì mục tiêu khác nhau. Refund là outcome hậu giao dịch, cần gắn với purchase/order và lưu lý do/thời điểm; không xóa lịch sử purchase. Impression không click có thể không viewable hoặc bị ảnh hưởng bởi position, nên chỉ dùng làm weak negative khi exposure được xác nhận và mục tiêu phù hợp.

### Đáp án Bài tập 3

A có lợi thế position nên CTR cao có thể phản ánh exposure hơn preference. Cần log request_id, item_id, position, rendered/viewable, user/context, model version và propensity nếu có. IPS có thể reweight theo xác suất exposure để ước lượng policy khác, nhưng trọng số lớn khi propensity nhỏ gây phương sai cao; cần overlap, logging đúng và giả định không thiếu confounder quan trọng.

### Đáp án Bài tập 4

Trường hợp chỉ cần một item phù hợp sớm có thể dùng MRR hoặc HitRate/Recall@5. Danh sách khám phá nên xem NDCG@20, diversity, novelty, coverage và các guardrails. RMSE đo sai số rating chứ không trực tiếp đo thứ tự hoặc chất lượng top-K.

### Đáp án Bài tập 5

Ngày 4/12 chưa đủ 7 ngày quan sát kể từ impression ngày 1/12, nên chưa thể gán negative cho target purchase trong 7 ngày. Chỉ sau khi horizon kết thúc và có thời gian chờ event đến trễ theo quy tắc mới có thể xác định không có purchase được ghi nhận. Feature leakage có thể gồm tổng purchase tính cả sau impression, popularity dùng toàn bộ tháng, hoặc inventory hiện tại thay cho inventory tại thời điểm request.

## 25. Checklist trước khi xây dựng hệ gợi ý

- [ ] Đã định nghĩa user, item, context, session và đơn vị dự đoán.
- [ ] Đã xác định mục tiêu sản phẩm và target có cửa sổ quan sát rõ.
- [ ] Đã phân biệt explicit/implicit feedback và unknown/negative.
- [ ] Đã thiết kế event taxonomy, impression, viewable và attribution.
- [ ] Đã lưu request, position, policy/model version và propensity khi có thể.
- [ ] Đã xử lý deduplication, event đến trễ và idempotency.
- [ ] Đã tách eligibility, retrieval, ranking và post-ranking.
- [ ] Đã đo candidate recall trước khi đánh giá ranker.
- [ ] Đã định nghĩa negative sampling và ghi rõ sampling distribution.
- [ ] Đã bảo đảm feature point-in-time và label mature.
- [ ] Đã chia tập theo thời gian/session/user/item đúng mục tiêu tổng quát hóa.
- [ ] Đã so sánh với popularity, recent, item-to-item và content-based baseline.
- [ ] Đã chọn ranking metric phù hợp như Recall@K, NDCG@K hoặc MRR.
- [ ] Đã theo dõi coverage, diversity, novelty, fairness và latency.
- [ ] Đã có guardrails và thiết kế online experiment nếu triển khai.
- [ ] Đã có chiến lược cold start cho user/item mới.
- [ ] Đã lưu version dữ liệu, candidate policy, model và attribution để tái lập.

**Một hệ gợi ý tốt bắt đầu từ định nghĩa đúng user, item, context và tín hiệu tương tác.** Impression và non-click phải được hiểu trong bối cảnh exposure; candidate generation cần được đánh giá riêng với ranking; feature và label phải đúng thời điểm; metric cần phản ánh cả relevance lẫn chất lượng trải nghiệm. Khi các quyết định này rõ ràng, việc chọn thuật toán và cải thiện mô hình mới có cơ sở để tạo ra giá trị thực tế.**
