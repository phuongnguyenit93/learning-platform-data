# Khám phá nhóm chủ đề bằng phân cụm hoặc topic modeling

> **Tư tưởng chính:** Phân cụm (*document clustering*) và mô hình chủ đề (*topic modeling*) giúp **khám phá cấu trúc trong tập văn bản chưa gán nhãn**, nhưng chúng không tự cung cấp “sự thật” về ý định của khách hàng. **Cluster** thường phân nhóm các văn bản tương tự; **topic model** tìm các thành phần ngữ nghĩa được biểu diễn bằng nhóm từ và mức độ xuất hiện trong tài liệu. Muốn biến kết quả thành khuyến nghị kinh doanh, phải kiểm tra đơn vị phân tích, ngôn ngữ, tính ổn định, bằng chứng từ văn bản thật, quyền riêng tư và cách đo độ tin cậy.

Bài thuộc chương **Phân tích văn bản** trong module **DATA_ANALYTICS**. Theo phạm vi module, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng **Python hoặc R** để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Bài tập trung vào **khám phá chủ đề của phản hồi/ticket hỗ trợ tiếng Việt**, minh họa bằng TF–IDF + KMeans, NMF và Latent Dirichlet Allocation (LDA); đồng thời chỉ ra các giới hạn khi dùng kết quả để quyết định cải thiện sản phẩm.

**Phạm vi dữ liệu:** Tất cả 15 ticket, văn bản, nhãn tham chiếu và thời điểm trong bài đều **do bài học tự tạo**, không phải ticket thực, dữ liệu khách hàng hoặc thống kê của doanh nghiệp. Các đoạn mã chỉ là **mẫu thực hành, chưa được thực thi trong bước biên soạn**. Những bảng có số tính tay là phép tính từ dữ kiện được nêu; **không bịa cluster assignments, topic weights, coherence scores hoặc model accuracy** như thể mô hình đã chạy.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chuyển câu hỏi “Khách đang phàn nàn những vấn đề gì?” thành **đơn vị phân tích, dữ liệu đầu vào, baseline và tiêu chí chấp nhận** rõ ràng.
2. Phân biệt **phân cụm tài liệu**, **topic modeling**, **tìm kiếm văn bản**, **phân loại có giám sát** và **phân tích cảm xúc**.
3. Làm sạch tiếng Việt, chuẩn hóa Unicode, phân tách từ ghép (*word segmentation*), xử lý phủ định, stopwords, từ hiếm và thông tin nhận dạng cá nhân.
4. Biểu diễn văn bản bằng **bag-of-words, TF–IDF, word/paragraph embeddings**; tính ví dụ TF–IDF và cosine similarity bằng tay.
5. Thực hành **TfidfVectorizer + KMeans**, **TF–IDF + NMF** và **CountVectorizer + LDA** bằng Python.
6. Đọc đúng các thành phần: **document-to-cluster**, **document-topic weights** và **topic-word weights**, tránh gán nhãn một cách máy móc.
7. Chọn số chủ đề/nhóm có lý do, đối chiếu **tính dễ hiểu, độ ổn định, coverage, các chủ đề nhỏ và drift theo thời gian**.
8. Thiết kế **human-in-the-loop**, ghi mức tin cậy và **không đồng nhất topic prevalence với tỷ lệ khách hàng** nếu dữ liệu có nhiều ticket/khách.
9. Đánh giá chất lượng với silhouette, coherence, topic diversity và kiểm tra chuyên gia — biết mỗi phép đo có giới hạn nào.
10. Xây dựng báo cáo có hành động và kiểm tra phát sinh chủ đề mới mà không suy diễn nhân quả.

## 2. Từ câu hỏi kinh doanh đến hợp đồng phân tích văn bản

Bối cảnh giả định: Một ứng dụng hỗ trợ tìm và thuê nhà nhận nhiều ticket tiếng Việt. Nhóm vận hành muốn biết **ba nhóm vấn đề nổi bật trong tập ticket được chọn**, chọn các ví dụ tiêu biểu để thiết kế danh mục FAQ và luồng xử lý. Đây là nhiệm vụ **khám phá**, chưa có taxonomy tin cậy dùng làm nhãn đào tạo.

| Thành phần | Quy ước trong bài |
|---|---|
| **Đơn vị mỗi hàng** | Một `ticket_id` đã khử bản ghi trùng; không phải từng message trong chuỗi hội thoại |
| **Nguồn nội dung** | Tiêu đề hoặc câu mô tả vấn đề khách báo, tiếng Việt |
| **Kỳ quan sát** | **01–15/11/2026**, mỗi ngày một ticket tổng hợp để minh họa |
| **Ngôn ngữ** | Tiếng Việt, Unicode **NFC**, giữ dấu và ngữ nghĩa phủ định |
| **Mục tiêu** | Tìm nhóm về đăng nhập, thanh toán, lịch xem nhà **nếu phương pháp nhận diện được** |
| **Nhãn tham chiếu** | `reference_theme` do **người biên soạn dữ liệu tổng hợp** gán, chỉ để học đối chiếu — không phải nhãn model |
| **Feature được dùng** | Chỉ `text_segmented` (và các đặc trưng văn bản hợp lệ khác nếu thiết kế lại), **không** dùng `reference_theme` |
| **Output** | ID nhóm, từ tiêu biểu, vài ticket đại diện, độ bao phủ và vấn đề không phân loại rõ |
| **Đánh giá** | Kiểm đọc mẫu, stability nhiều seed, silhouette/coherence có giới hạn, tính hữu ích hành động |
| **Không phải output** | Kết luận chắc chắn rằng tất cả khách hàng chỉ có ba nhu cầu hoặc một nhóm là nguyên nhân gây churn |

**Câu hỏi quan trọng:** “Vì sao tạo 3 nhóm?” Trong bài, ta biết dữ liệu tổng hợp được **thiết kế với ba chủ đề tham chiếu** nên dùng `k=3` để minh họa kỹ thuật. Trong dự án thật, **không được mặc định k=3**; cần thử nhiều k và kiểm chất lượng bằng văn bản thực cùng mục tiêu kinh doanh.

### 2.1. Grain của ticket khác grain của khách hàng

Một khách có thể tạo 5 ticket, một ticket có thể chứa 10 lượt nhắn và 3 vấn đề. Vì vậy:
- **Ticket share** của một chủ đề = số ticket thuộc chủ đề/số ticket đủ điều kiện, nếu dùng hard assignment với quy tắc rõ.
- **Customer share** = số khách hàng duy nhất có chủ đề/số khách đủ điều kiện, cần `customer_id` đã được bảo vệ và quy tắc đếm khi một khách có nhiều chủ đề.
- **Message share** và **word share** là mẫu số khác nữa.
- **Topic weight bình quân** trong NMF/LDA **không tự bằng xác suất có vấn đề của khách hàng**.

Mỗi báo cáo phải ghi **đếm cái gì, trong thời gian nào, theo hình thức hard/soft assignment nào, có loại tài liệu rỗng/ngoài phạm vi không**.

## 3. Ba câu hỏi dễ nhầm thành cùng một bài toán

| Bài toán | Đầu vào / giả định | Đầu ra điển hình | Dùng khi |
|---|---|---|---|
| **Document clustering** | Văn bản chưa gán nhãn; định nghĩa độ tương tự | Mỗi tài liệu thuộc một cụm (ví dụ KMeans) | Tìm nhóm ticket tương tự để xem xét/gom xử lý |
| **Topic modeling** | Văn bản chưa gán nhãn; biểu diễn từ–tài liệu và mô hình thành phần | Nhóm từ chủ đề + mỗi văn bản có thể mang nhiều topic weights | Khám phá vấn đề trộn trong cùng ticket, tóm tắt corpus |
| **Supervised classification** | Bộ nhãn tin cậy, dữ liệu train/test | Nhãn dự đoán theo taxonomy đã biết | Vận hành phân tuyến ticket theo nhãn ổn định |
| **Semantic search** | Query và vector truy xuất | Các văn bản gần query | Truy tìm ticket tương tự hoặc tìm ví dụ |
| **Sentiment analysis** | Dữ liệu và tiêu chí sắc thái cảm xúc | Tích cực/tiêu cực/trung tính hoặc điểm liên tục | Nghiên cứu cảm xúc, không thay taxonomy vấn đề |

Ví dụ: “**Không đăng nhập được, đã thanh toán nhưng không nhận thông báo**” có **ít nhất hai vấn đề**, dù KMeans thường gán **một nhãn cụm**. NMF/LDA có thể cho trọng số ở nhiều topics, nhưng khả năng tách thực tế phụ thuộc dữ liệu, preprocessing và lựa chọn k. **Không suy “một ticket chỉ có một nhu cầu” từ hard clustering**.

### 3.1. “Chủ đề” không tự có tên dễ hiểu

KMeans trả cụm số `0,1,2` — số này **chỉ là ID kỹ thuật** và có thể bị hoán vị giữa hai lần chạy. NMF/LDA cũng trả các thành phần không có tên: tên “Thanh toán” là **diễn giải của người phân tích** sau khi đọc từ và ticket đại diện, không phải “sự thật” được model chứng minh.

Không gắn tên theo **một keyword duy nhất**. Cần:
1. Xem các từ/ngữ hai-gram nổi bật;
2. Đọc nhiều ticket đại diện và ticket ở ranh giới;
3. Xem cả **ví dụ không phù hợp** với nhãn đề xuất;
4. Ghi mức tự tin, lỗi thường gặp và các ticket đa chủ đề.

## 4. Bộ 15 ticket tự chứa, ba nhãn tham chiếu do tác giả đặt

Các ticket dưới đây **không chứa dữ liệu thật/PII**. `reference_theme` được tạo **chỉ để kiểm tra bằng mắt việc mô hình có tìm ra cấu trúc dự kiến không**. Cả 15 ticket được bố trí xen kẽ ba chủ đề theo ngày; không sắp toàn bộ chủ đề A trước chủ đề B để tránh một split theo thời gian bị lệch chủ đề một cách nhân tạo.

| ID | Ngày 2026 | Văn bản tiếng Việt giả định | Chủ đề tham chiếu **không dùng train** |
|---|---|---|---|
| **T01** | 01/11 | Không đăng nhập được tài khoản vì quên mật khẩu | Đăng nhập |
| **T02** | 02/11 | Thanh toán bằng thẻ bị từ chối lúc đặt thuê | Thanh toán |
| **T03** | 03/11 | Lịch hẹn xem nhà bị thay đổi thời gian | Lịch xem nhà |
| **T04** | 04/11 | Đổi mật khẩu xong vẫn lỗi đăng nhập ứng dụng | Đăng nhập |
| **T05** | 05/11 | Hóa đơn thanh toán hiển thị sai số tiền | Thanh toán |
| **T06** | 06/11 | Chủ nhà hủy lịch hẹn xem phòng phút cuối | Lịch xem nhà |
| **T07** | 07/11 | Mã OTP đăng nhập không gửi đến điện thoại | Đăng nhập |
| **T08** | 08/11 | Cần hoàn tiền vì giao dịch thanh toán trùng | Thanh toán |
| **T09** | 09/11 | Không đặt được giờ xem căn hộ trên ứng dụng | Lịch xem nhà |
| **T10** | 10/11 | Tài khoản bị khóa sau nhiều lần nhập mật khẩu | Đăng nhập |
| **T11** | 11/11 | Mã giảm giá không áp dụng tại bước thanh toán | Thanh toán |
| **T12** | 12/11 | Muốn dời lịch hẹn sang cuối tuần | Lịch xem nhà |
| **T13** | 13/11 | Xác thực mã OTP thất bại khi đăng nhập tài khoản | Đăng nhập |
| **T14** | 14/11 | Không nhận biên lai sau khi thanh toán đặt thuê | Thanh toán |
| **T15** | 15/11 | Nhắc lịch hẹn xem nhà không gửi thông báo | Lịch xem nhà |

**Kiểm tra số học:** `15` ticket × một ID duy nhất = **15 observations**; có **5 ticket tham chiếu** về đăng nhập, **5** về thanh toán, **5** về lịch xem nhà. Do tác giả dựng, tỉ lệ tham chiếu mỗi chủ đề là `5/15=1/3≈33,33%` **trong mẫu giả định**. Đó **không phải đầu ra KMeans, NMF hay LDA** và không suy ra tỷ lệ ticket thật.

### 4.1. Trường cần có trong dữ liệu thực

Tối thiểu: `ticket_id`, `created_at` và timezone, `text_raw`, `language`/nguồn, trạng thái có đủ quyền xử lý, `source_version`, `eligible_flag`. Nếu một ticket có nhiều replies, cần chọn **đơn vị và cách nối text có chủ đích**, không vô tình nhân đôi ticket dài.

Nguồn thật còn phải có quy trình **phân quyền, giới hạn lưu trữ, ẩn PII**, cơ chế xóa và kiểm soát việc đem transcript vào dịch vụ bên ngoài. Không xuất tên, số điện thoại, địa chỉ nhà cụ thể, mã xác thực, thông tin thẻ hoặc token vào báo cáo/embedding service nếu không có quyền và căn cứ phù hợp.

## 5. Làm sạch tiếng Việt nhưng không xóa ý nghĩa

Với văn bản Việt, tách từ theo **khoảng trắng đơn thuần** thường chưa phản ánh một **từ ghép**. Ví dụ:

| Văn bản gốc | Ký hiệu tách từ minh họa |
|---|---|
| Đăng nhập tài khoản | `đăng_nhập tài_khoản` |
| Thanh toán bằng thẻ | `thanh_toán bằng thẻ` |
| Lịch hẹn xem nhà | `lịch_hẹn xem_nhà` |
| Hóa đơn sai số tiền | `hóa_đơn sai số_tiền` |

Gạch dưới `_` là **quy ước giữ cụm từ thành một token** trong bộ ví dụ. Ở production, dùng công cụ tách từ tiếng Việt đã được đánh giá cho miền dữ liệu, hoặc phương pháp biểu diễn phù hợp tiếng Việt; **không nhận diện từ ghép bằng cách thay chuỗi một cách ngây thơ trên văn bản bất kỳ**.

### 5.1. Pipeline đề nghị, theo thứ tự

1. **Đúng đơn vị:** một record/ticket; bỏ ID trùng kỹ thuật trước khi học; giữ lịch sử sửa đổi nếu cần.
2. **Ẩn thông tin nhạy cảm:** điện thoại, email, OTP, địa chỉ chi tiết, liên kết cá nhân; ưu tiên thay bằng **placeholder chung**, không giữ định danh thật.
3. **Chuẩn Unicode NFC**, sửa lỗi encoding, chuẩn chữ hoa/thường; **giữ dấu tiếng Việt** trừ khi kiểm chứng tác động.
4. **Phân từ**: `đăng_nhập`, `thanh_toán`, `lịch_hẹn`; giữ version tokenizer/từ điển.
5. **Dấu câu và số:** chuẩn hóa có lý do. Mã lỗi, mã giao dịch và `OTP` có thể mang nghĩa; không xóa sạch tất cả số/từ viết tắt.
6. **Stopwords**: thử bỏ một danh sách **nhỏ, được kiểm chứng trên ticket**; tuyệt đối không xóa `không`, `chưa`, `hủy` chỉ vì chúng phổ biến nếu phủ định/trạng thái quan trọng.
7. **Kiểm phủ:** số token/ticket, văn bản rỗng sau preprocess, tỷ lệ từ ngoài từ vựng và nhiều văn bản trùng/boilerplate.
8. **Lưu provenance:** raw text được kiểm soát truy cập; model input đã ẩn PII; version và thời điểm xử lý.

### 5.2. Vấn đề phủ định và đa ngôn ngữ

“**Đã thanh toán**” và “**Chưa thanh toán**” có thể chia sẻ nhiều token nhưng nghĩa khác; TF–IDF bag-of-words không tự hiểu quan hệ phủ định. Nếu `không` bị xóa, “không đăng nhập được” có thể trở thành “đăng nhập được”. Đây là vấn đề **an toàn diễn giải**, không chỉ vấn đề accuracy.

Nếu corpus trộn tiếng Việt không dấu, tiếng Anh, viết tắt, emoji và dấu câu, cần phân tích `language/source` và test riêng. Không mặc định một tokenizer/ngừng từ phù hợp mọi kênh.

## 6. Bag-of-words, TF–IDF và embeddings

### 6.1. Count vectors

Với từ vựng `V`, mỗi tài liệu được biểu diễn thành vector số lần xuất hiện của từng token. Ưu điểm: minh bạch, phù hợp LDA kiểu count; nhược điểm: không hiểu đồng nghĩa và trật tự từ dài.

### 6.2. TF–IDF

TF–IDF giảm trọng số những từ xuất hiện trong quá nhiều tài liệu, tăng sự nổi bật của những từ tương đối đặc trưng. Trong `scikit-learn`, với lựa chọn mặc định `smooth_idf=True`:

\[
idf(t)=\ln\left(\frac{1+N}{1+df(t)}\right)+1,
\]

trong đó `N` là số tài liệu được **fit vectorizer** và `df(t)` là số **tài liệu có token t**. TF là count (hoặc count đã biến đổi nếu `sublinear_tf=True`), vector cuối có thể chuẩn hóa **L2**.

**Quan trọng:** IDF được **fit từ tập huấn luyện**, không fit từ tập đánh giá tương lai rồi mới tuyên bố tính khái quát. Với chỉ 15 ticket minh họa, nhiều token hiếm; mô hình thực tế cần corpus đủ lớn và kiểm chất lượng.

### 6.3. Dense embeddings

Embeddings gán một vector đặc trưng cho câu/ticket, có thể phản ánh ngữ nghĩa tốt hơn bag-of-words trong một số miền; tuy vậy:
- Phải chọn mô hình có năng lực với **tiếng Việt và thuật ngữ ngành**.
- Có thể trộn các lỗi **gần nghĩa nhưng hành động xử lý khác**, ví dụ “đã nhận OTP” vs “không nhận OTP”.
- Embeddings cũng có **rủi ro PII/memorization**, dữ liệu gửi bên thứ ba và bias.
- Nếu cosine similarity được dùng, kiểm **normalization** và độ tương thích version embedding.
- Không tuyên bố embeddings luôn tốt hơn TF–IDF; phải so cùng dữ liệu và mục tiêu.

## 7. Ví dụ tính tay: IDF và cosine không cần chạy mô hình

Xét **bốn đoạn riêng để giải thích toán**, **không cộng** vào 15 ticket ở mục 4:

| Tài liệu | Hai token đã phân từ |
|---|---|
| `d_1` | `đăng_nhập mật_khẩu` |
| `d_2` | `đăng_nhập mã_otp` |
| `d_3` | `thanh_toán hoàn_tiền` |
| `d_4` | `thanh_toán hóa_đơn` |

Mỗi token có một lần xuất hiện trong tài liệu tương ứng. Với `N=4`:
- `df(đăng_nhập)=2`; `df(thanh_toán)=2`.
- Bốn token `mật_khẩu`, `mã_otp`, `hoàn_tiền`, `hóa_đơn` đều có `df=1`.

Do đó:

\[
\begin{aligned}
idf_{\mathrm{chung}} &= 1+\ln(5/3)
\approx\boxed{1{,}5108},\\
idf_{\mathrm{riêng}} &= 1+\ln(5/2)
\approx\boxed{1{,}9163}.
\end{aligned}
\]

Với TF count và vector L2-normalized, `d_1` và `d_2` chỉ có token `đăng_nhập` chung. Cosine của hai vector:

\[
\cos(d_1,d_2)
=\frac{(1{,}5108)^2}{
(1{,}5108)^2+(1{,}9163)^2}
\approx\boxed{0{,}383}.
\]

`d_1` và `d_3` không có token chung, nên trong **không gian bag-of-words này** `\cos(d_1,d_3)=0`. Điều đó **không chứng minh** hai câu không liên quan về ngữ nghĩa trong mọi ngữ cảnh, chỉ phản ánh **biểu diễn đã chọn**.

### 7.1. Ma trận count của bốn đoạn

| Doc | đăng_nhập | mật_khẩu | mã_otp | thanh_toán | hoàn_tiền | hóa_đơn |
|---|---:|---:|---:|---:|---:|---:|
| `d_1` | 1 | 1 | 0 | 0 | 0 | 0 |
| `d_2` | 1 | 0 | 1 | 0 | 0 | 0 |
| `d_3` | 0 | 0 | 0 | 1 | 1 | 0 |
| `d_4` | 0 | 0 | 0 | 1 | 0 | 1 |

Tất cả con số ở bảng là **đếm tay**, không dự báo đầu ra của KMeans/LDA. Với số liệu cực nhỏ, đặt `k=2` có vẻ hợp lý nhưng không đủ chứng minh chất lượng ở corpus khác.

## 8. Hai hướng thuật toán: hard cluster và soft topics

| Thuộc tính | **KMeans trên TF–IDF** | **NMF trên TF–IDF** | **LDA trên counts** |
|---|---|---|---|
| Câu hỏi chính | Các văn bản gần nhau theo vector features nào? | Những thành phần từ không âm nào tái tạo ma trận tài liệu? | Những mixture chủ đề nào có khả năng sinh các từ quan sát? |
| Input thường dùng | TF–IDF hoặc embedding | TF–IDF không âm, hoặc count | **Nonnegative integer counts** |
| Output chính | Một **cluster ID** cho từng tài liệu | `W` document-topic, `H` topic-term **không âm** | `\theta` document-topic và `\phi` topic-word dưới mô hình xác suất |
| Đa chủ đề trong một ticket | Hard label mặc định: một cụm | Có nhiều weights cùng lúc | Có nhiều proportions cùng lúc |
| Tên nhóm | Do người đọc từ đại diện đặt | Do người đọc từ top terms/tickets đặt | Do người đọc từ top terms/tickets đặt |
| Giả định/cạm bẫy | Khoảng cách và k; nhóm có thể không mang nghĩa | Components và scale không định danh duy nhất; weights không tự là xác suất | Bag-of-words, assumptions generative, k và priors, ít dữ liệu dễ không ổn định |
| Kết quả ổn định? | Cần thử seed/sampling | Cần thử seed/khởi tạo | Cần thử seed/convergence |
| Dùng khi | Gom ticket tương tự, hỗ trợ triage | Khám phá chủ đề và văn bản đa chủ đề | Giải thích chủ đề xác suất theo count corpus |

**KMeans không phải “topic modeling” theo nghĩa LDA/NMF** dù có thể diễn giải cụm bằng top terms. NMF có dạng phân rã:

\[
X_{\mathrm{doc,term}}\approx
W_{\mathrm{doc,topic}}\,H_{\mathrm{topic,term}},\qquad
W,H\ge0.
\]

LDA mô hình hóa sự pha trộn chủ đề ở mỗi tài liệu và phân phối từ theo mỗi chủ đề. Kết quả LDA là **ước lượng dưới giả định mô hình**, không phải xác suất khách hàng có nhu cầu thực đã được hiệu chuẩn.

## 9. Xây tiêu chí đánh giá trước khi chọn mô hình

Trước khi fit:
1. **Chủ đề có hành động:** Có giúp phân tuyến ticket, sửa FAQ hay nhận diện bug không?
2. **Không rò rỉ:** Trường `reference_theme` và nhãn nội bộ không tham gia vectorization/model nếu đang đánh giá bài toán không giám sát.
3. **Có khả năng đọc hiểu:** Top terms và văn bản đại diện tạo tên chủ đề có nghĩa, không chỉ “lỗi, không, được, app”.
4. **Không bỏ nhóm nhỏ quan trọng:** Một cluster nhỏ về lỗi thanh toán có thể cần xử lý dù không tối ưu silhouette.
5. **Có ổn định:** Nhóm/terms không đổi hoàn toàn khi thay seed hoặc thêm một ít dữ liệu.
6. **Có coverage:** Văn bản rỗng sau preprocess, ngoài từ vựng, không thuộc chủ đề nào phải được đo.
7. **Có human check:** Ít nhất nhiều ví dụ đại diện và ranh giới mỗi chủ đề được kiểm.
8. **Dùng cùng target/time window:** Nếu theo dõi xu hướng, không đổi tokenizer/feature space giữa các kỳ rồi đọc sự thay đổi như hành vi thật.
9. **Có giới hạn:** Corpus minh họa chỉ có 15 ticket, **không đủ để suy chất lượng mô hình thống kê đáng tin cậy**.

Không chọn `k` chỉ theo một biểu đồ có “elbow”, một silhouette score cao hoặc vì người quản lý muốn có đúng ba nhóm. **Topic usefulness và độ trung thực của dữ liệu quan trọng hơn vẻ đẹp của đồ thị**.

## 10. Python: dựng 15 ticket, các nhãn chỉ dùng để tham chiếu

Đoạn mã dùng **pandas, NumPy, scikit-learn**, không dùng file ngoài. Để trọng tâm là mô hình, cột `text_segmented` được **soạn thủ công** với từ ghép dùng dấu `_`; không được hiểu đây là một thuật toán tokenizer tự động có thể áp dụng trên văn bản Việt bất kỳ.

```python
import unicodedata
import numpy as np
import pandas as pd

SEED = 20261215
TZ = "Asia/Ho_Chi_Minh"

records = [
    ("T01", "Không đăng nhập được tài khoản vì quên mật khẩu",
     "không đăng_nhập được tài_khoản vì quên mật_khẩu", "Đăng nhập"),
    ("T02", "Thanh toán bằng thẻ bị từ chối lúc đặt thuê",
     "thanh_toán bằng thẻ bị từ_chối lúc đặt_thuê", "Thanh toán"),
    ("T03", "Lịch hẹn xem nhà bị thay đổi thời gian",
     "lịch_hẹn xem_nhà bị thay_đổi thời_gian", "Lịch xem nhà"),
    ("T04", "Đổi mật khẩu xong vẫn lỗi đăng nhập ứng dụng",
     "đổi mật_khẩu xong vẫn lỗi đăng_nhập ứng_dụng", "Đăng nhập"),
    ("T05", "Hóa đơn thanh toán hiển thị sai số tiền",
     "hóa_đơn thanh_toán hiển_thị sai số_tiền", "Thanh toán"),
    ("T06", "Chủ nhà hủy lịch hẹn xem phòng phút cuối",
     "chủ_nhà hủy lịch_hẹn xem_phòng phút_cuối", "Lịch xem nhà"),
    ("T07", "Mã OTP đăng nhập không gửi đến điện thoại",
     "mã_otp đăng_nhập không gửi đến điện_thoại", "Đăng nhập"),
    ("T08", "Cần hoàn tiền vì giao dịch thanh toán trùng",
     "cần hoàn_tiền vì giao_dịch thanh_toán trùng", "Thanh toán"),
    ("T09", "Không đặt được giờ xem căn hộ trên ứng dụng",
     "không đặt được giờ xem căn_hộ trên ứng_dụng", "Lịch xem nhà"),
    ("T10", "Tài khoản bị khóa sau nhiều lần nhập mật khẩu",
     "tài_khoản bị khóa sau nhiều lần nhập mật_khẩu", "Đăng nhập"),
    ("T11", "Mã giảm giá không áp dụng tại bước thanh toán",
     "mã_giảm_giá không áp_dụng tại bước thanh_toán", "Thanh toán"),
    ("T12", "Muốn dời lịch hẹn sang cuối tuần",
     "muốn dời lịch_hẹn sang cuối_tuần", "Lịch xem nhà"),
    ("T13", "Xác thực mã OTP thất bại khi đăng nhập tài khoản",
     "xác_thực mã_otp thất_bại khi đăng_nhập tài_khoản", "Đăng nhập"),
    ("T14", "Không nhận biên lai sau khi thanh toán đặt thuê",
     "không nhận biên_lai sau khi thanh_toán đặt_thuê", "Thanh toán"),
    ("T15", "Nhắc lịch hẹn xem nhà không gửi thông báo",
     "nhắc lịch_hẹn xem_nhà không gửi thông_báo", "Lịch xem nhà"),
]
df = pd.DataFrame(records, columns=[
    "ticket_id", "text_raw", "text_segmented", "reference_theme"
])
df["created_at"] = pd.date_range(
    "2026-11-01", periods=len(df), freq="D", tz=TZ
)
df["text_segmented"] = df["text_segmented"].map(
    lambda s: unicodedata.normalize("NFC", s).casefold().strip()
)

assert len(df) == 15
assert df["ticket_id"].is_unique
assert df["created_at"].is_monotonic_increasing
assert df["text_segmented"].str.len().gt(0).all()
assert df["reference_theme"].value_counts().to_dict() == {
    "Đăng nhập": 5, "Thanh toán": 5, "Lịch xem nhà": 5
}

# Split theo thời gian, không dùng nhãn tham chiếu trong fitting.
train = df.iloc[:12].copy()
future = df.iloc[12:].copy()
assert (len(train), len(future)) == (12, 3)
assert train["created_at"].max() < future["created_at"].min()
assert train["reference_theme"].value_counts().to_dict() == {
    "Đăng nhập": 4, "Thanh toán": 4, "Lịch xem nhà": 4
}
print(df[["ticket_id", "created_at", "text_raw"]])
```

**Các mảng `reference_theme` chỉ dùng để kiểm dữ kiện tổng hợp và đối chiếu sau học.** Trong corpus thật, cần lấy mẫu chuyên gia gán nhãn độc lập nếu muốn đo chất lượng các chủ đề; không sẵn một “đáp án” đáng tin cho mọi ticket.

### 10.1. Khám phá hồi cứu khác dự đoán ticket tương lai

Nếu phân tích mô tả một **kho lịch sử hoàn chỉnh**, có thể fit mô hình không giám sát trên tất cả tài liệu của kỳ và nói rõ đó là kết quả **hồi cứu**. Nhưng nếu hệ thống cần gán topic cho **ticket mới đến ngày mai**, vectorizer và mô hình phải **fit trên quá khứ**, sau đó chỉ `transform/predict` cho tương lai. Trong ví dụ, 12 ticket đầu (01–12/11) để fit, 3 ticket cuối (13–15/11) chỉ để minh họa inference. **3 hàng future không đủ để đánh giá chất lượng triển khai**.

## 11. Python: kiểm phép tính tay IDF và cosine

```python
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

toy_docs = [
    "đăng_nhập mật_khẩu",
    "đăng_nhập mã_otp",
    "thanh_toán hoàn_tiền",
    "thanh_toán hóa_đơn",
]
toy_vec = TfidfVectorizer(
    tokenizer=str.split, token_pattern=None,
    lowercase=False, ngram_range=(1, 1),
    smooth_idf=True, norm="l2"
)
toy_X = toy_vec.fit_transform(toy_docs)
toy_idf = dict(zip(
    toy_vec.get_feature_names_out(), toy_vec.idf_
))
toy_cos = cosine_similarity(toy_X)

shared = 1 + np.log(5/3)
rare = 1 + np.log(5/2)
expected = shared**2 / (shared**2 + rare**2)

assert toy_X.shape == (4, 6)
assert np.isclose(toy_idf["đăng_nhập"], shared)
assert np.isclose(toy_idf["mật_khẩu"], rare)
assert np.isclose(toy_cos[0, 1], expected)
assert np.isclose(toy_cos[0, 2], 0.0)
print("Calculated cosine:", toy_cos[0, 1])
```

`str.split` trong ví dụ chỉ hoạt động vì các đoạn **đã được phân từ bằng tay**. Nó không hiểu tiếng Việt theo nghĩa từ vựng trong văn bản gốc. `toy_X` là ma trận khác hoàn toàn với ma trận 15 ticket, không cộng hai tập vào nhau.

## 12. Python: tạo ma trận TF–IDF và count trên train

Chỉ sử dụng một danh sách stopwords **nhỏ, được minh bạch hóa**; giữ `không`, `hủy`, `mã_otp` vì chúng có thể là dấu hiệu lỗi nghiệp vụ.

```python
from sklearn.feature_extraction.text import (
    TfidfVectorizer, CountVectorizer
)

STOPWORDS = {"vì", "sau", "lúc", "bằng", "tại", "trên", "sang"}
common = dict(
    tokenizer=str.split,
    token_pattern=None,
    lowercase=False,
    stop_words=sorted(STOPWORDS),
    min_df=1, max_df=1.0
)
tfidf = TfidfVectorizer(
    **common, ngram_range=(1, 2),
    norm="l2", sublinear_tf=True
)
counts = CountVectorizer(
    **common, ngram_range=(1, 1)
)

X_train = tfidf.fit_transform(train["text_segmented"])
X_future = tfidf.transform(future["text_segmented"])
C_train = counts.fit_transform(train["text_segmented"])
C_future = counts.transform(future["text_segmented"])

assert X_train.shape[0] == C_train.shape[0] == 12
assert X_future.shape[0] == C_future.shape[0] == 3
assert X_train.min() >= 0 and C_train.min() >= 0
assert "không" in tfidf.vocabulary_
assert "thanh_toán" in tfidf.vocabulary_
assert "đăng_nhập" in tfidf.vocabulary_
assert "lịch_hẹn" in tfidf.vocabulary_

tfidf_terms = tfidf.get_feature_names_out()
count_terms = counts.get_feature_names_out()

print("TF-IDF train shape:", X_train.shape)
print("Counts train shape:", C_train.shape)
print("Nonzero features in new tickets:",
      X_future.getnnz(axis=1))
```

**Cẩn trọng:** `min_df=1` chỉ hợp lý với corpus toy bé; trên tập lớn, từ hiếm có thể vừa là nhiễu vừa là **lỗi mới quan trọng**. Hãy thử nhiều ngưỡng và kiểm các lỗi trọng yếu trước khi lọc.

**Văn bản mới ngoài từ vựng:** `tfidf.transform` có thể trả vector toàn 0. KMeans vẫn có thể bắt buộc gán cluster; cần `needs_review` cho những ticket quá ngắn/không có term đã học, không diễn giải cluster ID là kết luận chắc chắn.

## 13. Python: KMeans — phân cụm mỗi ticket vào một nhóm

```python
from sklearn.cluster import KMeans
from sklearn.metrics.pairwise import cosine_similarity

kmeans = KMeans(
    n_clusters=3, n_init=10, random_state=SEED
)
labels_train = kmeans.fit_predict(X_train)
labels_future = kmeans.predict(X_future)

assert labels_train.shape == (12,)
assert labels_future.shape == (3,)
assert kmeans.cluster_centers_.shape == (
    3, X_train.shape[1]
)
assert set(np.unique(labels_train)).issubset({0, 1, 2})

for cluster_id in range(3):
    top = np.argsort(
        kmeans.cluster_centers_[cluster_id]
    )[::-1][:8]
    print("Cluster", cluster_id, "terms:",
          tfidf_terms[top].tolist())

    positions = np.flatnonzero(labels_train == cluster_id)
    if not len(positions):
        continue
    sims = cosine_similarity(
        X_train[positions],
        kmeans.cluster_centers_[cluster_id:cluster_id+1]
    ).ravel()
    pos = positions[np.argmax(sims)]
    print("Representative:", train.iloc[pos]["ticket_id"])

result = train[["ticket_id", "text_raw"]].copy()
result["cluster_id"] = labels_train
print(result.sort_values("cluster_id"))
```

`KMeans` trên TF–IDF chuẩn hóa L2 tối ưu **khoảng cách Euclidean tới centroid**, không trực tiếp tối ưu cosine. Dùng cosine **riêng để chọn ví dụ đại diện** không biến thuật toán thành spherical KMeans.

### 13.1. Cluster ID không phải tên chủ đề

| Cluster ID | Top terms | Ticket điển hình | Nhãn do người đọc gán |
|---|---|---|---|
| 0 | *Chờ chạy mô hình* | *Chờ chạy* | *Chưa gán* |
| 1 | *Chờ chạy mô hình* | *Chờ chạy* | *Chưa gán* |
| 2 | *Chờ chạy mô hình* | *Chờ chạy* | *Chưa gán* |

Số 0/1/2 có thể đổi giữa seeds/runs; không bao giờ nói “cluster 0 chắc chắn là thanh toán” khi chưa đọc output. Nếu cần đối chiếu qua tháng, phải làm **topic ID mapping** sau khi xét nội dung và version, không nối bằng cùng con số.

## 14. Python: NMF tạo document-topic weights mềm

Với TF–IDF không âm, NMF học `X\approx W H`, trong đó `W` là document-topic, `H` topic-term. Một ticket có thể được mô tả bởi nhiều thành phần.

```python
from sklearn.decomposition import NMF

nmf = NMF(
    n_components=3, init="nndsvda",
    random_state=SEED, max_iter=700
)
W_train = nmf.fit_transform(X_train)
W_future = nmf.transform(X_future)
H = nmf.components_

assert W_train.shape == (12, 3)
assert W_future.shape == (3, 3)
assert H.shape == (3, X_train.shape[1])
assert np.all(W_train >= 0)
assert np.all(H >= 0)

for i, row in enumerate(H):
    top = np.argsort(row)[::-1][:8]
    print("NMF component", i,
          "terms:", tfidf_terms[top].tolist())

# Chỉ chuẩn hóa cho hiển thị, KHÔNG phải xác suất hiệu chuẩn.
def normalized_display_weights(W):
    totals = W.sum(axis=1, keepdims=True)
    return np.divide(
        W, totals, out=np.zeros_like(W),
        where=totals > 0
    )

W_view = normalized_display_weights(W_train)
assert W_view.shape == (12, 3)
assert np.all((W_view >= 0) & (W_view <= 1 + 1e-12))
print("Rows with zero topic weight:",
      train["ticket_id"][W_train.sum(axis=1) == 0].tolist())
```

**NMF weights không tự là xác suất.** Scale của các thành phần không được nhận diện duy nhất: có thể nhân một cột `W` với số dương và chia hàng `H` tương ứng mà tích vẫn như cũ. Không so trọng số thô giữa các version không căn chỉnh thành phần.

### 14.1. Ticket đa chủ đề

Có thể biểu diễn primary topic, nhiều topic vượt ngưỡng hoặc `uncertain/needs_review`; ngưỡng phải dựa vào **ticket do chuyên gia kiểm và nhiệm vụ vận hành**, không tune bằng cách nhìn bộ future 3 dòng rồi sửa cho vừa ý.

## 15. Python: LDA đúng input count, không phải TF–IDF

```python
from sklearn.decomposition import LatentDirichletAllocation

lda = LatentDirichletAllocation(
    n_components=3, learning_method="batch",
    max_iter=60, random_state=SEED
)
lda.fit(C_train)
theta_train = lda.transform(C_train)
theta_future = lda.transform(C_future)

assert theta_train.shape == (12, 3)
assert theta_future.shape == (3, 3)
assert lda.components_.shape == (3, C_train.shape[1])
assert np.all(theta_train >= 0)
assert np.allclose(theta_train.sum(axis=1), 1.0)
assert np.allclose(theta_future.sum(axis=1), 1.0)

phi = (
    lda.components_ /
    lda.components_.sum(axis=1, keepdims=True)
)
for i, row in enumerate(phi):
    top = np.argsort(row)[::-1][:8]
    print("LDA topic", i,
          "terms:", count_terms[top].tolist())
print("LDA topic proportions on new tickets:", theta_future)
```

**LDA cổ điển** sử dụng **counts không âm** cho mô hình phát sinh từ; TF–IDF là trọng số tái cân trên corpus, không còn diễn giải là số lần từ xuất hiện. `theta` là **topic mixture ước lượng dưới prior và fitting**; không tự là xác suất ticket “thật thuộc category” đã hiệu chuẩn. Với ticket ngắn và 12 hàng fit, LDA có thể rất **không ổn định**.

## 16. Điều gì xác định được trước khi chạy model?

**Có thể xác định trước:** 15 ticket và 5/5/5 nhãn tham chiếu do người tạo; 12 hàng fit, 3 hàng future, 4/4/4 nhãn tham chiếu train; định nghĩa tính tay IDF/cosine; các shape của ma trận nếu code fit thành công.

**Không được tự điền:** cluster IDs của T13/T15, thứ tự topic NMF/LDA, top terms thực tế, silhouette, coherence, ARI, reconstruction error, trọng số mixture. Một ID KMeans **không kèm xác suất 90%**; không gọi `predict` là confidence.

## 17. Biến output thành một taxonomy có trách nhiệm

Một **topic interpretation sheet** nên lưu:

| Trường | Nội dung cần có |
|---|---|
| `model_version` | Vectorizer, tokenizer, model, seed, thời gian fit |
| `topic_id` | ID kỹ thuật **trong version đó** |
| `top_terms` | Các từ/cụm từ nổi bật |
| `representative_docs` | Nhiều ticket gần chủ đề, đã ẩn PII |
| `boundary_docs` | Ticket đa chủ đề/ngoài phạm vi, phân tích phản ví dụ |
| `working_label` | Nhãn nhóm do **con người đặt**, chưa là ground truth |
| `human_review` | Đồng thuận chuyên gia, lỗi, mức tự tin |
| `suggested_action` | FAQ/triage/product fix cần xác thực tiếp |
| `uncertainty` | Mẫu nhỏ, thiếu từ vựng, drift, sai nhãn |
| `review_date` | Chu kỳ tái đánh giá và owner |

Ví dụ: Nếu ticket `mã_otp`/`đăng_nhập` được người đọc xác nhận là nhóm vấn đề quan trọng, có thể **kiểm tra tỷ lệ gửi OTP thành công, log lỗi và hỗ trợ người dùng**. Keyword không tự chứng minh máy chủ xác thực hỏng.

**Không chỉ đọc top terms:** nhóm “thanh toán” có thể trộn hoàn tiền, sai hóa đơn, giao dịch bị từ chối, mã giảm giá và biên lai — các vấn đề cần **hành động khác nhau**. Nếu cần phân tuyến tự động, phải xây taxonomy được chuyên gia kiểm và huấn luyện/kiểm thử bài toán phân loại thích hợp thay vì chuyển nguyên cluster ID thành rule.

## 18. Đánh giá clustering: silhouette, stability và kiểm chứng bằng người đọc

Không có nhãn thật thì không thể tự công bố “accuracy 95%” của chủ đề. Cần kết hợp **kết cấu hình học**, **độ ổn định**, **tính dễ hiểu**, và **khả năng giúp ra quyết định**.

### 18.1. Silhouette score không phải độ chính xác nhãn

Với điểm `i`, đặt `a(i)` là khoảng cách trung bình tới điểm trong cùng cụm, `b(i)` là khoảng cách trung bình thấp nhất tới một cụm khác:

\[
s(i)=\frac{b(i)-a(i)}{\max(a(i),b(i))}.
\]

`s(i)` thường trong `[-1,1]`. Gần 1: điểm được gán tương đối gần nhóm mình; gần 0: ranh giới; âm: gần một cụm khác. Nhưng **silhouette cao không chứng minh nhóm đúng nghiệp vụ**, có thể che lấp một nhóm lỗi hiếm nhưng nghiêm trọng.

```python
from sklearn.metrics import silhouette_score
from sklearn.cluster import KMeans

def safe_silhouette(X, labels):
    n_groups = np.unique(labels).size
    if not (2 <= n_groups < X.shape[0]):
        return np.nan
    return silhouette_score(X, labels, metric="cosine")

print("Silhouette of selected run:",
      safe_silhouette(X_train, labels_train))

for proposed_k in (2, 3, 4):
    candidate = KMeans(
        n_clusters=proposed_k,
        n_init=10, random_state=SEED
    )
    group_ids = candidate.fit_predict(X_train)
    print({
        "k": proposed_k,
        "silhouette": safe_silhouette(X_train, group_ids),
        "inertia_euclidean": candidate.inertia_,
        "cluster_sizes": np.bincount(
            group_ids, minlength=proposed_k
        ).tolist()
    })
```

**Không chọn k chỉ vì inertia nhỏ nhất**: inertia giảm khi tăng số cụm là điều thường gặp. Với 12 ticket, các kết quả phụ thuộc mạnh vào corpus và tham số; **không báo trước con số score chưa thực thi**.

### 18.2. Adjusted Rand Index (ARI) giữa các lần chạy

Hai kết quả KMeans có thể giống hệt về cách chia nhưng ID cụm `0/1/2` bị hoán vị. **ARI** so các **partitions** mà không yêu cầu ID cụm trùng, có điều chỉnh mức đồng thuận do ngẫu nhiên.

```python
from sklearn.metrics import adjusted_rand_score

seed_grid = [11, 22, 33, 44, 55]
partitions = []
for s in seed_grid:
    model = KMeans(
        n_clusters=3, n_init=10, random_state=s
    )
    partitions.append(model.fit_predict(X_train))

ari_pairs = [
    adjusted_rand_score(partitions[i], partitions[j])
    for i in range(len(partitions))
    for j in range(i+1, len(partitions))
]
print("ARI by run pair:", ari_pairs)
print("Mean ARI:", np.mean(ari_pairs))
```

`ARI=1` nghĩa hai phân cụm **tương đương về partition**; nó **không** đồng nghĩa nhóm được gán đúng hoặc tên chủ đề phù hợp. ARI cao giữa seeds trên cùng bộ 12 ticket cũng **không chứng minh ổn định trước corpus mới**. Nên kiểm thêm các phân mẫu khác nhau; khi so NMF/LDA giữa runs, cần căn chỉnh topic theo nội dung, không so “topic 0” máy móc.

### 18.3. Nhãn tham chiếu không phải test ground truth độc lập

Vì tác giả **đã dựng** 5 ticket theo mỗi chủ đề, `reference_theme` có thể dùng để học tính ARI **sau khi fit**. Nhưng đó chỉ là sanity check trên synthetic corpus. Nếu dùng chính nhãn đó để **chọn k, chọn tokenizer hoặc tune**, không được báo kết quả trên cùng bộ là đánh giá độc lập cuối cùng. Cần lấy **mẫu gán nhãn riêng**, tốt nhất theo kênh/kỳ mới và người đánh giá không nhìn dự đoán trước.

## 19. Đánh giá topic modeling: coherence, diversity và đọc phản ví dụ

| Thước đo | Câu hỏi kiểm | Giới hạn |
|---|---|---|
| **Topic coherence** (như C_v/UMass) | Từ đầu topic có liên quan/đồng xuất hiện trong reference corpus? | Nhạy với tokenizer, corpus và công thức; cao không bảo đảm giúp support |
| **Topic diversity** | Các topics có bị lặp lại cùng top terms không? | Từ hiếm rời rạc có thể làm diversity tăng giả |
| **NMF reconstruction error** | Phân rã `WH` gần ma trận tài liệu không? | Fit tốt không có nghĩa top terms có nghĩa |
| **LDA held-out perplexity** | LDA mô tả xác suất từ ở holdout ra sao? | Perplexity thấp không bảo đảm topic dễ hiểu |
| **Human interpretability** | Người đọc có đặt tên và tìm ticket tiêu biểu/ngoại lệ được không? | Cần rubric/ít nhất nhiều người kiểm và giảm anchoring bias |
| **Coverage** | Bao nhiêu ticket rỗng, không có vocab, đa chủ đề, không phân loại được? | Chỉ báo coverage trên tập đã lọc có thể che bỏ sót nguồn |
| **Stability** | Terms/assignments còn tương tự khi đổi seed, window, k? | Topic IDs thay đổi; cần matching |

```python
def top_terms(topic_term_matrix, terms, n_top=5):
    return [
        terms[np.argsort(row)[::-1][:n_top]].tolist()
        for row in topic_term_matrix
    ]

def diversity(top_lists):
    flat = [term for row in top_lists for term in row]
    return len(set(flat)) / len(flat) if flat else np.nan

nmf_top = top_terms(H, tfidf_terms, n_top=5)
lda_top = top_terms(phi, count_terms, n_top=5)
print("NMF top lists:", nmf_top)
print("NMF diversity:", diversity(nmf_top))
print("LDA top lists:", lda_top)
print("LDA diversity:", diversity(lda_top))
```

Đây là chỉ số **top-term uniqueness** do mã định nghĩa, không phải tiêu chuẩn chất lượng toàn diện. Trong báo cáo phải đọc **cả vài ticket trung tâm lẫn vài ticket ranh giới** cho mỗi topic.

**Các câu hỏi phản biện:** Có nhóm do boilerplate “xin chào/ứng dụng” tạo ra? Một chủ đề hiếm về hoàn tiền bị trộn với lỗi mã giảm giá? “Không thanh toán được” khác “đã thanh toán”? Nhiều ticket từ cùng user bị nhân trọng số? Những điều này không được giải quyết chỉ bằng chỉ số coherence.

## 20. Chọn số chủ đề: kết hợp phân giải và hành động

**Đề nghị khi có dữ liệu đủ lớn:**

1. Chốt **cohort, đơn vị ticket, nguồn, thời kỳ và ngôn ngữ**.
2. Xác định mục tiêu: taxonomy **rộng** cho dashboard hay nhóm **chi tiết** để xử lý ticket?
3. Thử các `k` phù hợp; mỗi k xem **kích thước, từ đầu, ticket tiêu biểu/ranh giới, stability, silhouette/coherence khi phù hợp**.
4. Chọn mô hình không chỉ vì score mà còn vì **độ tin cậy, khả năng đặt tên, trường hợp ngoại lệ và chi phí vận hành**.
5. Đưa một mẫu không được dùng khi chọn k cho **chuyên gia độc lập đánh giá**.
6. Version hóa topic mapping trước khi làm phân tích xu hướng hoặc tự động xử lý.

Trong bộ minh họa, `k=3` chỉ phản ánh **cách dựng 3 chủ đề tham chiếu**. Nếu thực tế nhóm “thanh toán” có hoàn tiền, sai hóa đơn, mã giảm giá và thẻ lỗi, k=3 có thể **quá thô** cho routing. Nhưng tăng k lên 10 trên 12 ticket train có thể chỉ tạo **nhóm từ hiếm vô nghĩa**.

### 20.1. Đừng dùng scatterplot để “chứng minh” có topic

UMAP/t-SNE trong 2D hỗ trợ khám phá, nhưng trục không có nghĩa nghiệp vụ; khoảng cách toàn cục không giữ nguyên hình học gốc; seed/parameters thay đổi biểu đồ. **Cụm đẹp trên hình không thay con người đọc ticket**.

## 21. Theo dõi topic theo thời gian: prevalence và topic drift

Có hai hiện tượng phải tách:
- **Data/language drift:** từ mới, lỗi chính tả, kênh/chatbot mới, ngôn ngữ/độ dài thay đổi khiến vectorizer/model cũ có thể mất phủ.
- **Business topic share shift:** theo một **taxonomy/model version nhất quán**, số/tỷ trọng ticket theo một nhóm tăng/giảm.

### 21.1. Ví dụ độc lập: tỷ lệ nhóm và số lượng không đổi cùng nhau

Giả sử hai tháng, **mỗi ticket có đúng một primary topic đã được chuyên gia xác thực**:

| Chủ đề | Kỳ A: **100 ticket** | Kỳ B: **120 ticket** |
|---|---:|---:|
| Đăng nhập | **30** | **42** |
| Thanh toán | **40** | **48** |
| Lịch xem nhà | **30** | **30** |
| **Tổng** | **100** | **120** |

\[
\begin{aligned}
\mathrm{LoginShare}_{A}&=30/100=30\%,\\
\mathrm{LoginShare}_{B}&=42/120=35\%,\\
\Delta_{\mathrm{login}}&=\boxed{+5\text{ điểm phần trăm}},\\
\Delta_{\mathrm{login,count}}&=42-30=\boxed{+12\text{ ticket}}.
\end{aligned}
\]

Nhóm thanh toán tăng **8 ticket** nhưng **share vẫn 40%** ở cả hai kỳ. Lịch xem nhà vẫn 30 ticket nhưng share từ **30% xuống 25%**. **Không suy tỷ lệ toàn bộ khách hàng** từ ticket share; một người có thể gửi nhiều ticket. Ví dụ này **độc lập**, không cộng 100/120 vào bộ 15 ticket.

### 21.2. Drift do đổi model là drift của phép đo

Nếu kỳ A dùng TF–IDF/KMeans v1 còn kỳ B dùng embedding/NMF v2, topic labels và độ chi tiết có thể khác. Muốn so tỷ trọng:
- áp **cùng model/tokenizer/taxonomy** cho cả hai kỳ, hoặc mapping version có human review;
- kiểm số ticket đủ điều kiện, kênh/ngôn ngữ/nguồn và tỷ lệ rỗng/OOV;
- theo dõi topic new/unknown, tránh ép chủ đề mới vào cluster cũ;
- ghi mốc thay định nghĩa thay vì nối hai số không tương thích.

## 22. Thiên lệch corpus, văn bản dài và bảo vệ PII

### 22.1. Ticket share không phải prevalence của tất cả người dùng

Người bức xúc có thể liên hệ nhiều lần; khách không liên hệ không có trong tập; một kênh chatbot có tỷ lệ truy cập khác email. Không suy “40% khách gặp lỗi thanh toán” chỉ vì **40% ticket hỗ trợ** được gán vào chủ đề đó. Cần **thiết kế lấy mẫu**, định nghĩa unique user và căn cứ ngoại suy nếu muốn ước lượng toàn khách.

### 22.2. Boilerplate và duplicate tạo topic giả

Chữ ký email, câu chào, transcript phản hồi tự động, quoted replies, cùng mẫu form và spam có thể tạo nhóm theo **định dạng kênh** hơn là vấn đề thật. Cần:
- một canonical record/ticket, có thể rút phần mô tả vấn đề có ích;
- phân biệt **duplicate kỹ thuật** với nhiều khiếu nại hợp lệ;
- đo độ dài và tỷ lệ boilerplate/empty/OOV theo kênh;
- không tự xóa từ phủ định “không/chưa” vì tần suất cao.

### 22.3. Quyền riêng tư và dữ liệu nhạy cảm

Ticket có thể chứa số điện thoại, địa chỉ nhà, mã OTP, thông tin thanh toán hoặc tình trạng cá nhân. Chỉ dùng nguồn có quyền; **ẩn PII** trước khi tạo top terms, trích ví dụ hoặc gửi văn bản tới embedding API; lưu phiên bản xử lý, hạn chế retention và quyền xem. **Embedding không tự khiến nội dung trở nên vô danh**.

## 23. R: kiểm tra phép tính tay TF–IDF của bốn đoạn

Base R tính lại count matrix, IDF smoothing và cosine; **không cần cài package**. Đây là **ví dụ độc lập bốn đoạn**, không cộng vào tập 15 ticket.

```r
docs <- c(
  "đăng_nhập mật_khẩu", "đăng_nhập mã_otp",
  "thanh_toán hoàn_tiền", "thanh_toán hóa_đơn"
)
words <- strsplit(docs, " ", fixed=TRUE)
vocabulary <- sort(unique(unlist(words)))
X <- matrix(
  0, nrow=length(docs), ncol=length(vocabulary),
  dimnames=list(paste0("d",1:4), vocabulary)
)
for (i in seq_along(words)) {
  for (term in words[[i]]) {
    X[i,term] <- X[i,term] + 1
  }
}
df_term <- colSums(X > 0)
idf <- log((1+nrow(X))/(1+df_term)) + 1
weighted <- sweep(X, 2, idf, "*")
normalized <- weighted/sqrt(rowSums(weighted^2))

similarity12 <- sum(normalized[1,]*normalized[2,])
similarity13 <- sum(normalized[1,]*normalized[3,])
shared <- 1+log(5/3)
rare <- 1+log(5/2)
expected <- shared^2/(shared^2+rare^2)

stopifnot(
  identical(dim(X),c(4L,6L)),
  isTRUE(all.equal(unname(idf["đăng_nhập"]), shared)),
  isTRUE(all.equal(unname(idf["mật_khẩu"]), rare)),
  isTRUE(all.equal(similarity12,expected)),
  isTRUE(all.equal(similarity13,0))
)
print(list(counts=X,idf=idf,cos12=similarity12,cos13=similarity13))
```

**Giới hạn:** Đây là R kiểm toán phép toán **với text đã phân từ**; không phải ví dụ topic model R. Nếu dùng package R cho LDA/STM/tokens, vẫn phải giữ cùng **cohort, tokenizer, stopwords, vocabulary và train/test cutoff** trước khi so với Python.

## 24. SQL: một ticket, một version, mẫu số rõ ràng

Giả định bảng `support_ticket_versions(ticket_id,created_at,updated_at,version_id,text_redacted,source,eligible_flag)` và có `text_redacted` đã được xử lý PII đúng quy định. PostgreSQL-style query sau chỉ là **schema minh họa**, không phải bảng nội bộ:

```sql
WITH versions_asof AS (
    SELECT
        ticket_id, created_at, updated_at,
        text_redacted, eligible_flag,
        ROW_NUMBER() OVER (
            PARTITION BY ticket_id
            ORDER BY updated_at DESC, version_id DESC
        ) AS rn
    FROM support_ticket_versions
    WHERE updated_at <= TIMESTAMPTZ '2026-11-16 09:00:00+07'
)
SELECT ticket_id, created_at, text_redacted
FROM versions_asof
WHERE rn=1
  AND eligible_flag=TRUE
  AND text_redacted IS NOT NULL
  AND LENGTH(TRIM(text_redacted))>0;
```

Bỏ ticket rỗng phải **ghi coverage** chứ không làm âm thầm. Nếu ticket cần được xóa theo yêu cầu hợp lệ, không được khôi phục chỉ vì snapshot lịch sử.

### 24.1. Ticket share khác customer share

Giả định `eligible_tickets(ticket_id,customer_key,created_at)` và `ticket_topic_assignments(ticket_id,primary_topic,model_version)` với hợp đồng **một primary topic/ticket/model_version**:

```sql
WITH population AS (
    SELECT t.ticket_id, t.customer_key, a.primary_topic
    FROM eligible_tickets AS t
    JOIN ticket_topic_assignments AS a
      ON a.ticket_id=t.ticket_id
    WHERE a.model_version='reviewed_taxonomy_v1'
      AND t.created_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND t.created_at < TIMESTAMPTZ '2026-12-01 00:00:00+07'
),
tally AS (
    SELECT
        primary_topic, COUNT(*) AS tickets,
        COUNT(DISTINCT customer_key) AS customers
    FROM population
    GROUP BY primary_topic
)
SELECT
    primary_topic, tickets, customers,
    tickets*1.0/NULLIF(SUM(tickets) OVER (),0) AS ticket_share
FROM tally
ORDER BY tickets DESC;
```

**Không lấy `customers/SUM(customers)` làm tỷ lệ người dùng unique theo chủ đề**: cùng khách có thể thuộc nhiều topics, nên tổng customers theo nhóm vượt số khách unique. Nếu gán nhiều topic/ticket, tổng topic shares cũng có thể **vượt 100%**; cần quy tắc primary-only hoặc biểu diễn multi-label đúng mẫu số.

### 24.2. Kiểm tra uniqueness

```sql
SELECT ticket_id, COUNT(*) AS n
FROM eligible_tickets
GROUP BY ticket_id
HAVING COUNT(*)>1;

-- Chỉ áp cho bảng có một primary topic/ticket/model:
SELECT model_version, ticket_id, COUNT(*) AS n
FROM ticket_topic_assignments
GROUP BY model_version, ticket_id
HAVING COUNT(*)>1;
```

Trong bảng multi-label, nhiều hàng/ticket có thể hợp lệ; cần unique key `(ticket_id,topic_id,model_version)` và kiểm cờ primary riêng, không xóa nhầm các chủ đề được gán mềm.

## 25. Pipeline từ khám phá đến quyết định và monitoring

```mermaid
flowchart TD
    A["Ticket đủ quyền xử lý + cohort eligibility"] --> B["Canonical ticket + ẩn PII + lưu version"]
    B --> C["Unicode NFC, tách từ Việt, kiểm phủ định"]
    C --> D["Train-only TF-IDF/count/embedding"]
    D --> E["KMeans hoặc NMF/LDA"]
    E --> F["Top terms, đại diện, ranh giới và unknowns"]
    F --> G["Chuyên gia review và đặt nhãn"]
    G --> H{"Taxonomy đủ hữu ích và ổn định?"}
    H -->|Chưa| I["Sửa tiền xử lý, k, nguồn hoặc cách kiểm"]
    I --> C
    H -->|Có| J["Version taxonomy, report đúng denominator"]
    J --> K["Monitor drift/OOV, review lại ticket khó"]
```

**Hai mức sử dụng khác nhau:**
- **Báo cáo khám phá:** model đề xuất nhóm, chuyên gia kiểm trước công bố, có giới hạn và provenance.
- **Tự động routing/trả lời:** yêu cầu **nhãn đáng tin, đo chất lượng phân loại, khả năng abstain và chuyển người**, logging/rollback; không chuyển cluster ID chưa kiểm thành quyết định gây ảnh hưởng khách hàng.

Không mặc định **chủ đề có nhiều ticket nhất là rủi ro nghiêm trọng nhất**: lỗi thanh toán hiếm có thể gây thiệt hại lớn; topic model không tự ước lượng hậu quả, mức độ ưu tiên hay nhân quả.

## 26. Checklist nghiệm thu kết quả khám phá nhóm chủ đề

### 26.1. Hợp đồng dữ liệu và bảo vệ người dùng

1. **Câu hỏi:** Dùng để khám phá hỗ trợ, đo thay đổi nhu cầu hay routing? Mục đích quyết định đã viết rõ?
2. **Grain:** Một row/ticket, không nhầm message/booking/user; có unique `ticket_id`?
3. **Cohort:** Kỳ thời gian, timezone, nguồn/kênh và trạng thái eligible xác định?
4. **Dữ liệu đầy đủ:** Có đếm thiếu nguồn, rỗng, ticket bị chặn hoặc chưa xử lý?
5. **Text policy:** Chọn title, first user message hay toàn transcript theo logic được kiểm?
6. **Duplicate:** Tách bản ghi kỹ thuật trùng và khiếu nại hợp lệ giống nhau?
7. **PII:** Đã ẩn số điện thoại, địa chỉ, OTP, mã giao dịch; có quyền lưu/chuyển dữ liệu?
8. **Versioning:** Có `source/text_version`, tokenizer, stopwords, metric/model version?
9. **Quality gate:** Dữ liệu tiếng Việt, tiếng Anh, không dấu, spam và format boilerplate đã được phân tích?
10. **No synthetic-to-real confusion:** Dữ liệu minh họa không bị ghi thành phát hiện từ khách thực?

### 26.2. Biểu diễn và mô hình

11. **Unicode:** NFC/casefold; có giữ dấu và kiểm phủ định?
12. **Word segmentation:** `đăng_nhập`, `thanh_toán`, `lịch_hẹn` được tạo nhất quán; tokenizer có phiên bản?
13. **Stopwords:** Không tự xóa `không/chưa/hủy` khi các từ này có nghĩa nghiệp vụ?
14. **Vectorizer:** Fit đúng train corpus; IDF có definition và không dùng future để fit?
15. **TF–IDF vs counts:** KMeans/NMF nhận input phù hợp; LDA dùng counts như thiết kế cổ điển?
16. **Train/test:** Nếu đánh giá ticket tương lai, chia theo thời gian/nguồn thích hợp?
17. **k:** Có lý do chọn số cụm/chủ đề và thử các `k` phù hợp?
18. **Reproducibility:** Ghi seed, thư viện/phiên bản, init, feature config và corpus snapshot?
19. **Unknowns:** Có chính sách cho vector rỗng, OOV, ticket đa chủ đề và ticket không chắc?
20. **No fake probabilities:** Không gọi KMeans cluster ID hoặc normalized NMF weight là xác suất hiệu chuẩn?

### 26.3. Kiểm chứng, báo cáo và vận hành

21. **Interpretable terms:** Top terms/representative tickets có khớp ý nghĩa sau khi đọc?
22. **Counterexamples:** Có xem ticket ranh giới/trộn topics và các lỗi dễ gây thiệt hại?
23. **Stability:** So seeds, mẫu/khoảng thời gian; có mapping khi topic ID đổi?
24. **Metrics:** Silhouette/coherence/diversity có được diễn giải đúng giới hạn?
25. **Human review:** Có rubric, nhiều người kiểm và phân tích bất đồng?
26. **Independent evaluation:** Không dùng cùng tập review để chọn k và báo performance cuối?
27. **Denominators:** Topic-ticket, topic-customer, primary vs multi-label ghi rõ và nhất quán?
28. **Trend:** Cùng taxonomy/model/version khi so hai kỳ; biết data drift khác business shift?
29. **Actions:** Mỗi nhóm có việc kiểm tiếp theo, owner và bằng chứng nào cần trước khi thay sản phẩm?
30. **Safety:** Không tự gửi câu trả lời hoặc phân tuyến rủi ro cao dựa trên cluster chưa được đánh giá?

**Ghi nhớ:** **Một chủ đề chưa được chuyên gia xác minh là giả thuyết khám phá**, không phải nhãn chính thức. Nếu kết quả không đủ rõ, báo **unmapped/uncertain** và lấy thêm dữ liệu hoặc thiết kế kiểm tra; không cưỡng ép mọi ticket vào ba nhãn chỉ vì `k=3`.

## 27. Bài tập thực hành

Các bài 1–23 và 26–28 dùng **đúng bộ 15 ticket**/các ví dụ minh họa trong bài khi không nói khác. Những câu ghi **“ví dụ độc lập”** dùng riêng, không cộng vào 15 ticket. Không cần chạy code để giải phần tính tay; các câu đòi kết quả mô hình phải nói rõ **phải chạy thực tế và đánh giá**, không tự điền số giả.

**Bài 1 — Câu hỏi kinh doanh.** Từ 15 ticket, hãy phát biểu một câu hỏi khám phá phù hợp và một câu hỏi không được kết luận chỉ bằng topic modeling.

**Bài 2 — Đơn vị phân tích.** Một ticket có 6 messages thuộc cùng khách. Nếu muốn tính ticket share, có bao nhiêu đơn vị? Nếu tính message share thì bao nhiêu?

**Bài 3 — Nhãn tham chiếu.** Bộ 15 ticket có bao nhiêu ticket được tác giả gán từng chủ đề và tỷ lệ mỗi chủ đề?

**Bài 4 — Train/future.** Split theo thời gian trong mã gồm những ticket nào, mấy hàng và bao nhiêu nhãn tham chiếu mỗi nhóm ở train?

**Bài 5 — Clustering vs topic modeling.** So sánh một hard cluster ID của KMeans với nhiều topic weights của NMF cho ticket có cả lỗi OTP và thanh toán.

**Bài 6 — KMeans ID.** Vì sao không được gọi `cluster 0 = Đăng nhập` trước khi chạy và đọc đại diện?

**Bài 7 — Word segmentation.** Vì sao `đăng_nhập` giữ tốt hơn ý nghĩa của từ ghép so với tokenizing thuần bằng khoảng trắng trên raw text?

**Bài 8 — Phủ định.** Vì sao bỏ `không` trong câu “Không thanh toán được” có thể tạo quyết định sai?

**Bài 9 — DF.** Với bốn đoạn `d_1,\dots,d_4` ở mục 7, `df(đăng_nhập)`, `df(thanh_toán)` và `df(mã_otp)` bằng bao nhiêu?

**Bài 10 — IDF.** Tính smoothed IDF của một token xuất hiện trong 2/4 tài liệu và token xuất hiện trong 1/4 tài liệu theo công thức scikit-learn đã nêu.

**Bài 11 — Cosine.** Tính cosine của `d_1` và `d_2` trên TF–IDF L2 với hai loại IDF ở bài 10. Cosine của `d_1` và `d_3` bằng bao nhiêu trong biểu diễn này?

**Bài 12 — Embeddings.** Nêu hai lợi ích có thể có của embeddings và hai rủi ro so với TF–IDF trong tiếng Việt.

**Bài 13 — TF–IDF vs counts.** Vì sao code dùng `X_train` với KMeans/NMF nhưng `C_train` với LDA?

**Bài 14 — NMF.** Giải thích `X≈WH`, shape của `W_train`/`H` trong ví dụ, và vì sao `W_view` không phải posterior probabilities.

**Bài 15 — LDA.** `theta_train` có shape nào và tổng mỗi hàng ra sao? Điều này có chứng minh mỗi ticket thuộc đúng một chủ đề không?

**Bài 16 — Nhiều chủ đề.** Nếu ticket nói vừa quên mật khẩu vừa cần hoàn tiền, chỉ lấy `argmax` topic sẽ làm mất thông tin nào?

**Bài 17 — Silhouette.** `s(i)` gần 1, 0 hoặc âm nghĩa gì? Silhouette cao có đủ để gửi phản hồi tự động cho khách không?

**Bài 18 — ARI và seed.** Vì sao `np.array_equal(labels_a,labels_b)` không phải tiêu chí hợp lý duy nhất cho hai phân cụm có ID đảo thứ tự? ARI=1 diễn giải thế nào?

**Bài 19 — Coherence.** Một topic có top terms đồng xuất hiện nhiều nhưng chứa toàn lời chào chatbot. Có thể coi là chủ đề sản phẩm hữu ích không?

**Bài 20 — k.** Vì sao không mặc định `k=3` khi triển khai trên hàng nghìn ticket thật, và vì sao tăng k luôn không làm chất lượng tốt hơn?

**Bài 21 — Vector rỗng.** Khi một ticket mới không có từ nào trong vocabulary train, vì sao không tin ngay `kmeans.predict` và nên làm gì?

**Bài 22 — Rò rỉ thời gian.** Nếu mục tiêu là gán chủ đề cho ticket ngày 13–15/11, có nên fit IDF trên toàn bộ 15 ticket trước khi chấm 3 ticket cuối không? Vì sao?

**Bài 23 — Topic share.** Giải thích vì sao tỷ lệ primary-topic trên ticket không nhất thiết bằng tỷ lệ khách hàng gặp vấn đề.

**Bài 24 — Trend (ví dụ độc lập).** Từ bảng kỳ A/B có 100/120 ticket ở mục 21, tính tỷ lệ Đăng nhập hai kỳ, chênh điểm phần trăm và thay đổi số ticket.

**Bài 25 — Mẫu số (cùng ví dụ độc lập).** Tỷ lệ thanh toán thay đổi không nếu số ticket từ 40 lên 48? Tỷ lệ lịch xem nhà đổi thế nào dù số ticket giữ nguyên 30?

**Bài 26 — Phân loại có giám sát.** Khi nào nên chuyển từ topic exploration sang model phân loại chủ đề có nhãn? Cần đánh giá gì trước khi tự động routing?

**Bài 27 — PII.** Nếu ticket chứa số điện thoại, địa chỉ, OTP và mã giao dịch, liệt kê các bước tối thiểu trước khi huấn luyện hoặc trích ví dụ.

**Bài 28 — Viết báo cáo.** Soạn 6–8 câu nêu nguồn/đơn vị/kỳ dữ liệu, điểm khác giữa clustering và topic modeling, tình trạng chưa kiểm định output, cách đánh giá, một hướng hành động và giới hạn về representativeness.

## 28. Đáp án và hướng dẫn tự đối chiếu

1. **Phù hợp:** “Những nhóm vấn đề lặp lại nào xuất hiện trong 15 ticket giả định và cần đọc ticket nào để thiết kế FAQ?” **Không phù hợp:** “Chiến dịch A đã gây 30% churn qua chủ đề nào?” vì clustering không cung cấp đối chứng nhân quả.
2. Ticket share: **1 ticket**. Message share: **6 messages**; đếm 6 như 6 khách/ticket sẽ sai grain.
3. **5 Đăng nhập, 5 Thanh toán, 5 Lịch xem nhà**; mỗi nhóm tham chiếu `5/15=1/3≈33,33\%`. Đây là nhãn do tác giả đặt, **không phải model output**.
4. Train **T01–T12 = 12 hàng**, có **4 nhãn tham chiếu mỗi nhóm**. Future **T13–T15 = 3 hàng**, có **1 nhãn mỗi nhóm**.
5. KMeans mặc định cho **một cluster ID**; NMF có thể biểu diễn **nhiều thành phần document-topic**. Tính đúng của cả hai phải kiểm trên ticket thật.
6. **ID cụm có thể bị hoán vị** giữa seeds/runs và thuật toán chưa tự đặt tên nghiệp vụ; phải đọc top terms/representative/boundary tickets.
7. `đăng_nhập` là token ghép cho một hành động; tách `đăng` và `nhập` riêng dễ mất hoặc làm loãng nghĩa, đặc biệt khi các từ xuất hiện trong bối cảnh khác. Cách tách từ vẫn cần kiểm chất lượng.
8. Từ `không` đảo nghĩa “thanh toán được”; bỏ nó có thể ghép câu thất bại với câu thành công, dẫn tới FAQ/routing không phù hợp.
9. `df(đăng_nhập)=2`, `df(thanh_toán)=2`, `df(mã_otp)=1`.
10. `idf_{df=2}=1+\ln(5/3)≈1,5108`; `idf_{df=1}=1+\ln(5/2)≈1,9163`.
11. `\cos(d_1,d_2)=1,5108^2/(1,5108^2+1,9163^2)≈0,383`. `\cos(d_1,d_3)=0` vì không có chung token trong vocabulary của phép tính này.
12. Lợi ích có thể: hiểu đồng nghĩa/ngữ nghĩa rộng, tìm câu tương tự dù không trùng từ. Rủi ro: bỏ sót phủ định/thuật ngữ miền, privacy và bias khi dùng mô hình ngoài hoặc embeddings trích từ nội dung nhạy cảm.
13. KMeans/NMF dùng TF–IDF không âm để học khoảng cách/thành phần. LDA cổ điển mô hình hóa **counts** từ phân phối từ, nên `CountVectorizer` phù hợp với giả định hơn là trọng số TF–IDF.
14. `X≈WH` với `W_train` shape **12×3**, `H` shape **3×số TF–IDF features**. NMF có thể đổi scale giữa W/H, nên normalized `W_view` là quy ước hiển thị, **không calibrated posterior**.
15. `theta_train` shape **12×3**, tổng mỗi hàng xấp xỉ **1** theo mô hình LDA. Không chứng minh một ticket chỉ thuộc một chủ đề hoặc nhãn do con người là đúng.
16. Mất **chủ đề thứ hai và mức pha trộn**; có thể định nghĩa primary + secondary/uncertain labels sau khi kiểm với chuyên gia.
17. Gần 1: tương đối gần nhóm mình; gần 0: ranh giới; âm: gần nhóm khác. Không đủ cho phản hồi tự động vì chỉ đo hình học theo metric đã chọn.
18. Hai partitions giống nhau dù **cluster IDs đổi** có thể khiến `array_equal` là false. **ARI=1** nghĩa phân hoạch tương đương, không chứng minh tính đúng nghiệp vụ.
19. **Không đủ.** Có thể là cụm boilerplate/format; cần bỏ template hợp lệ, đọc phản ví dụ, xem chủ đề có giúp quyết định kinh doanh không.
20. `k=3` chỉ được chọn theo cách dựng **toy corpus**; dữ liệu thật có thể có số nhóm khác và topic đa chủ đề. k lớn có thể tách nhóm rất nhỏ, không ổn định hoặc khó hiểu, dù inertia giảm.
21. Vector toàn 0 có ít/không có bằng chứng từ vựng, nhưng KMeans buộc gán gần một centroid. Gắn `unmapped/needs_review`, kiểm language/tokenizer và xin hỗ trợ người đọc.
22. **Không** nếu đang đánh giá out-of-time. Fit IDF và vocabulary trên **T01–T12**, transform **T13–T15**, tránh học sự phân bố từ của tương lai. Nếu chỉ làm thống kê hồi cứu toàn kỳ thì được fit trên toàn kỳ nhưng phải gọi đúng mục tiêu hồi cứu.
23. Một khách có thể tạo nhiều ticket, nhiều khách không liên hệ support; cùng khách có thể có nhiều topic. Muốn user share phải đếm **unique eligible users** theo policy và cân nhắc selection bias.
24. Kỳ A login `30/100=30\%`, kỳ B `42/120=35\%`, tăng **5 điểm phần trăm**, số ticket tăng **12**.
25. Payment share `40/100=40\%` và `48/120=40\%` **không đổi**, dù tăng 8 ticket. Lịch xem nhà `30/100=30\%` xuống `30/120=25\%`, giảm 5 điểm phần trăm dù count không đổi.
26. Khi taxonomy đã được chuyên gia xác minh và cần **routing/FAQ vận hành ổn định**. Tạo tập nhãn độc lập, split theo nguồn/thời gian/user phù hợp, đo precision/recall theo từng lớp, coverage/abstention, bias, lỗi nhóm hiếm và an toàn fallback trước triển khai.
27. Chỉ dùng nguồn đúng quyền và mục đích, ẩn PII trong dữ liệu đầu vào, kiểm mẫu redaction, loại mã OTP/token, tránh xuất raw examples/embeddings ra nơi không được phép, phân quyền truy cập, version và retention/delete policies.
28. Báo cáo tốt nêu **15 ticket tổng hợp từ 01–15/11/2026**, một row/ticket; ba nhóm 5/5/5 là **reference giả định** chứ chưa là output. Nêu KMeans hard clusters so với NMF/LDA soft topics, vectorize tách từ tiếng Việt, kiểm stability và human review; không bịa cluster IDs/accuracy. Đề xuất phân tích thêm top-ticket của nhóm có tác động và xác thực bằng logs/support. Nhắc mẫu nhỏ, selection/PII, chưa suy prevalence toàn bộ khách hoặc hiệu ứng nhân quả.

## 29. Tổng kết

- **Clustering** gom tài liệu theo độ tương tự đã chọn; **topic modeling** tìm các thành phần từ/chủ đề và mức độ trộn trong văn bản. Cả hai là công cụ **khám phá**, không tự xác nhận nhãn hoặc nguyên nhân kinh doanh.
- Trong tiếng Việt, **giữ Unicode NFC, dấu, từ ghép và phủ định** rất quan trọng; `đăng_nhập`, `thanh_toán` và `lịch_hẹn` cần tokenizer nhất quán, không chỉ xóa stopwords tùy tiện.
- Bộ ví dụ có **15 ticket tổng hợp**, ba nhãn tham chiếu **5/5/5**, train **12**, future **3**. Đây là **cấu trúc do bài học tạo**, không phải kết quả mà KMeans/NMF/LDA đã chạy.
- Ví dụ bốn văn bản có `idf` chung **≈1,5108**, riêng **≈1,9163**, và cosine của `d_1,d_2` **≈0,383** trong không gian TF–IDF L2; đây là **phép toán vector hóa**, không phải mức độ khách hàng đồng ý.
- **TF–IDF + KMeans** cho hard cluster labels; **TF–IDF + NMF** cho nonnegative topic weights **không phải posterior probabilities**; **Counts + LDA** cho mixture theo mô hình xác suất nhưng **không bảo đảm nhãn nghiệp vụ hiệu chuẩn**.
- Đừng chọn k chỉ theo silhouette/coherence; cần **top terms + ticket đại diện + phản ví dụ + stability + human review**. Cluster ID có thể đổi; muốn so xu hướng phải giữ **taxonomy/model version**.
- **Tỷ lệ ticket thuộc chủ đề ≠ tỷ lệ khách hàng có vấn đề**. Tỷ trọng còn phụ thuộc đơn vị (ticket/message/user), nguồn/kênh, kịch bản multi-label và cách xử lý ticket thiếu dữ liệu.
- Đối với dữ liệu thật, chỉ sử dụng **văn bản đúng quyền và đã ẩn PII**, có khả năng kiểm toán, fallback cho ticket không chắc và quy trình tái đánh giá khi ngôn ngữ/nghiệp vụ thay đổi.
- Giá trị của text analytics nằm ở việc **đặt câu hỏi và kiểm bằng chứng tốt hơn** để cải thiện hỗ trợ/sản phẩm, không ở việc tạo ra một danh sách tên chủ đề có vẻ thuyết phục.




