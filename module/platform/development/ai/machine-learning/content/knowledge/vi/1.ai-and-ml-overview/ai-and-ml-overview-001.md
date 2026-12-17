# Phân biệt trí tuệ nhân tạo, học máy, học sâu và hệ thống dựa trên luật

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **AI (Artificial Intelligence, trí tuệ nhân tạo)** là phạm vi rộng, **ML (Machine Learning, học máy)** là một hướng xây dựng AI và **DL (Deep Learning, học sâu)** là một họ phương pháp thuộc ML.
2. Phân biệt tri thức do con người viết thành luật với quy luật mà mô hình ước lượng từ dữ liệu; nhận ra các hệ thống kết hợp cả hai.
3. Phân loại một giải pháp thực tế theo **cơ chế hoạt động**, thay vì theo tên sản phẩm hoặc mức độ “thông minh” mà người dùng cảm nhận.
4. Chọn giữa luật, tìm kiếm/suy luận, ML cổ điển và DL dựa trên dữ liệu, tính ổn định của yêu cầu, khả năng giải thích, chi phí và rủi ro sai sót.
5. Hiểu các bước tối thiểu để đánh giá một mô hình có **khả năng khái quát hóa**, thay vì chỉ hoạt động tốt trên dữ liệu đã thấy.

Trong module **AI_MACHINE_LEARNING**, mục tiêu không dừng ở việc nhận diện thuật ngữ. Người học sẽ chuyển bài toán thực tế thành bài toán **tìm kiếm, suy luận hoặc học máy**; nếu chọn học máy, cần biết chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện, so sánh mô hình cổ điển và phân tích sai số. Bốn khái niệm trong bài là nền tảng để quyết định nên bắt đầu theo hướng nào.

## 1. Bức tranh tổng thể: các khái niệm không cùng một cấp

**Trí tuệ nhân tạo (AI)** là lĩnh vực xây dựng hệ thống thực hiện những nhiệm vụ thường gắn với năng lực trí tuệ, chẳng hạn nhận biết mẫu, hiểu ngôn ngữ, suy luận, lập kế hoạch, tìm đường và ra quyết định. Đây là **mục tiêu/phạm vi nghiên cứu và ứng dụng**, không phải tên của một thuật toán duy nhất.

**Học máy (ML)** là tập hợp phương pháp cho phép hệ thống **học một mô hình từ dữ liệu hoặc kinh nghiệm**, thông qua việc tối ưu một tiêu chí nào đó. Sau huấn luyện, mô hình áp dụng điều đã học cho đầu vào mới. ML là một phần quan trọng của AI, nhưng AI **không bắt buộc** phải dùng ML.

**Học sâu (DL)** là một nhánh của ML sử dụng **mạng nơ-ron nhiều tầng biểu diễn** để học các đặc trưng và quan hệ phức tạp. Các mô hình thị giác máy tính, nhận dạng tiếng nói và mô hình ngôn ngữ lớn hiện đại thường dùng DL. DL không đồng nghĩa với toàn bộ ML hoặc toàn bộ AI.

**Hệ thống dựa trên luật (rule-based system)** xác định hành vi bằng những luật tường minh, ví dụ **NẾU điều kiện A VÀ B, THÌ thực hiện C**. Luật có thể do chuyên gia viết hoặc lấy từ quy định nghiệp vụ. Các hệ chuyên gia dùng luật để suy luận là một hướng **AI biểu tượng (symbolic AI)** truyền thống. Một tập kiểm tra điều kiện thông thường trong phần mềm cũng có thể dựa trên luật mà không nhất thiết được xem là một ứng dụng AI.

~~~mermaid
flowchart TD
    A["Trí tuệ nhân tạo (AI)"] --> B["Tìm kiếm, lập kế hoạch, suy luận biểu tượng"]
    A --> C["Học máy (ML)"]
    C --> D["Học sâu (DL)"]
    B --> E["Hệ chuyên gia / luật tường minh"]
    B -. "Có thể kết hợp" .-> F["Hệ thống lai"]
    C -. "Có thể kết hợp" .-> F
~~~

Sơ đồ thể hiện **mối quan hệ phân loại**, không phải các nhóm hoàn toàn tách biệt. Chẳng hạn, một cây quyết định được **học từ dữ liệu** là mô hình ML dù có thể biểu diễn kết quả thành các luật NẾU–THÌ. Ngược lại, một luật do con người tự viết không trở thành ML chỉ vì được triển khai trong sản phẩm gắn nhãn “AI”.

### Bảng so sánh nhanh

| Góc nhìn | AI (phạm vi chung) | ML (phương pháp học) | DL (nhánh của ML) | Hệ thống dựa trên luật |
|---|---|---|---|---|
| Câu hỏi trọng tâm | Làm thế nào để hệ thống nhận biết, suy luận hoặc hành động phù hợp? | Làm thế nào để mô hình cải thiện từ dữ liệu/kinh nghiệm? | Làm thế nào để mạng nhiều tầng học biểu diễn hữu ích? | Khi điều kiện đã biết xảy ra, cần làm gì? |
| Nguồn tri thức | Có thể là luật, thuật toán tìm kiếm, mô hình học được hoặc kết hợp | Tham số/cấu trúc được ước lượng trong quá trình học | Trọng số của mạng nơ-ron nhiều tầng được học | Điều kiện và hành động được quy định tường minh |
| Cần dữ liệu huấn luyện? | Không phải lúc nào cũng cần | Thường cần dữ liệu hoặc tín hiệu tương tác/phản hồi | Thường cần nhiều tính toán; có thể tận dụng mô hình tiền huấn luyện | Không cần để **chạy luật đã viết** |
| Điểm mạnh thường gặp | Bao quát nhiều loại nhiệm vụ | Khai thác mẫu khó viết hết thành luật | Xử lý dữ liệu phức tạp: ảnh, tiếng nói, văn bản | Minh bạch, kiểm soát và kiểm thử từng điều kiện |
| Hạn chế thường gặp | Phải chọn đúng kỹ thuật cho từng bài toán | Phụ thuộc dữ liệu và cách đánh giá | Chi phí tính toán, giải thích và vận hành có thể cao | Dễ giòn trước ngoại lệ; bảo trì khó nếu luật quá nhiều |
| Ví dụ | Hệ thống tìm lộ trình học cho người học | Dự đoán khả năng hoàn thành khóa học | Hiểu nội dung câu hỏi bằng mô hình ngôn ngữ | Nếu chưa đạt bài kiểm tra tiên quyết thì chưa mở bài tiếp theo |

**Cách nhớ:** AI mô tả **phạm vi bài toán**, ML mô tả **cách học từ dữ liệu**, DL mô tả **một họ kiến trúc ML**, còn rule-based mô tả **cách thể hiện và áp dụng tri thức bằng luật tường minh**.

## 2. Nhìn vào cơ chế hoạt động thay vì nhãn gọi

### 2.1. Hệ thống dựa trên luật: con người quy định điều kiện

Giả sử nền tảng học tập có quy định: chỉ mở bài nâng cao khi người học đã hoàn thành bài tiên quyết và đạt ít nhất 70 điểm ở bài kiểm tra. Một cách triển khai:

~~~python
def may_open_advanced_lesson(prerequisite_done: bool, score: float) -> bool:
    return prerequisite_done and score >= 70
~~~

Ở đây, con người đã đưa ra ngưỡng **70** và điều kiện hoàn thành bài trước. Máy chỉ kiểm tra và áp dụng các điều kiện. Nếu nhiều người học thất bại ở ngưỡng này, chương trình **không tự thay ngưỡng thành 65** trừ khi có người sửa luật hoặc tích hợp thêm một cơ chế học.

Đặc điểm:

- Với cùng đầu vào và bộ luật không đổi, kết quả thường có tính xác định.
- Có thể giải thích quyết định bằng việc chỉ ra luật đã kích hoạt.
- Phù hợp với quy định cứng, điều kiện tiên quyết, quyền truy cập, kiểm tra định dạng, tính phí theo biểu thức rõ ràng.
- Khó bao phủ hết biến thể ngôn ngữ tự nhiên, hành vi người dùng và ngoại lệ chưa được dự liệu.

Một hệ luật phức tạp có thể có **bộ suy diễn (inference engine)** để áp dụng nhiều luật theo chuỗi, như: “Người học đã đạt A → đủ điều kiện học B; học B xong → đủ điều kiện tham gia C”. Việc suy diễn này có thể thuộc AI biểu tượng, dù không có bước huấn luyện ML.

### 2.2. ML: máy ước lượng quy luật từ ví dụ

Giả sử cần **dự đoán người học nào có nguy cơ bỏ dở khóa học**. Chúng ta có lịch sử học của những người học trước đây: số buổi đăng nhập, số bài hoàn thành, độ trễ làm bài, thời gian học, cùng nhãn “hoàn thành”/“bỏ dở”.

Thay vì viết hàng trăm luật như “nếu số lần đăng nhập dưới 3 và số bài đã làm dưới 2 thì ...”, ta chọn một mô hình và huấn luyện để tìm quan hệ giữa các đặc trưng và nhãn.

Với học có giám sát, cách nhìn đơn giản là:

\[
\hat{y}=f_{\theta}(x)
\]

Trong đó:

- \(x\): đặc trưng đầu vào, chẳng hạn số lần đăng nhập trong 7 ngày vừa qua.
- \(\hat{y}\): dự đoán, chẳng hạn xác suất bỏ dở khóa học.
- \(f_{\theta}\): mô hình có tham số \(\theta\), được ước lượng từ dữ liệu huấn luyện.

Một dạng mục tiêu huấn luyện thường gặp:

\[
\theta^*=\arg\min_{\theta}
\left[
\frac{1}{n}\sum_{i=1}^{n}L(f_{\theta}(x_i),y_i)
+\lambda\Omega(\theta)
\right]
\]

Trong đó \(L\) đo sai lệch dự đoán, \(\Omega\) là thành phần điều chuẩn nếu được sử dụng, còn \(\lambda\) điều khiển mức điều chuẩn. **Không phải mọi thuật toán ML đều tối ưu đúng biểu thức này**, nhưng nó minh họa ý tưởng: dữ liệu và mục tiêu học quyết định mô hình thu được.

Mô hình ML cổ điển có thể là hồi quy logistic, Naive Bayes, cây quyết định, random forest hoặc gradient boosting. Một số có thể diễn giải tương đối rõ; số khác phức tạp hơn. ML cũng bao gồm **học không giám sát** (ví dụ gom nhóm người học) và **học tăng cường** (học chính sách hành động từ phần thưởng), chứ không chỉ dự đoán nhãn có sẵn.

### 2.3. DL: một cách học biểu diễn trong ML

ML cổ điển thường hưởng lợi từ đặc trưng được thiết kế rõ, chẳng hạn:

- Số bài đã hoàn thành trong tuần.
- Tỷ lệ câu trả lời đúng.
- Số ngày liên tiếp không đăng nhập.

Trong DL, mạng nơ-ron nhiều tầng có thể học **biểu diễn trung gian** trực tiếp từ chuỗi thao tác, văn bản, ảnh hoặc âm thanh. Một cách mô tả đơn giản:

\[
h^{(1)}=\sigma(W_1x+b_1),\quad
h^{(2)}=\sigma(W_2h^{(1)}+b_2),\quad
\hat{y}=g(h^{(2)})
\]

Các tầng tạo ra phép biến đổi liên tiếp, với tham số được điều chỉnh trong quá trình học. Mô hình thực tế có thể có kiến trúc khác, như CNN cho ảnh hoặc Transformer cho chuỗi và ngôn ngữ.

Không có quy tắc rằng “DL luôn tốt hơn ML cổ điển”. Với dữ liệu dạng bảng nhỏ, số trường rõ ràng và yêu cầu giải thích cao, hồi quy logistic hoặc mô hình cây có thể là lựa chọn phù hợp hơn. Với ảnh, tiếng nói hoặc văn bản tự do, DL, đặc biệt thông qua **mô hình tiền huấn luyện**, thường có lợi thế.

### 2.4. Tìm kiếm và suy luận: có thể là AI mà không học

Giả sử có đồ thị các bài học: mỗi nút là một bài, cạnh biểu diễn điều kiện tiên quyết. Hệ thống cần tìm một lộ trình để người học đạt mục tiêu “Xây dựng mô hình phân loại”, với số giờ học ít nhất mà vẫn thỏa các điều kiện trước đó.

Thuật toán tìm kiếm trên đồ thị có thể giải bài toán này bằng các trạng thái, hành động và chi phí. Khi có hàm chi phí phù hợp, có thể dùng Dijkstra hoặc A*; với các ràng buộc logic, có thể dùng một bộ lập kế hoạch hay công cụ suy luận. **Không nhất thiết phải huấn luyện từ dữ liệu**. Nếu sau đó hệ thống dùng ML để ước lượng thời gian hoàn thành từng bài thì thành phần tìm kiếm và thành phần học có thể phối hợp.

## 3. Một tình huống xuyên suốt: phân loại phiếu hỗ trợ học viên

Một nền tảng nhận hàng nghìn phiếu hỗ trợ mỗi ngày. Mỗi phiếu có tiêu đề, nội dung tiếng Việt, thời điểm gửi và một số trường có cấu trúc. Đội vận hành muốn biết phiếu nào **cần xử lý khẩn cấp**, nhưng vẫn phải tôn trọng các quy định nghiệp vụ.

### Cách A — Dùng luật

Ví dụ một quy định đã được xác nhận: nếu có sự cố bảo mật đã được xác minh hoặc dịch vụ ngừng hoạt động ảnh hưởng ít nhất 100 người học, thì phải chuyển thẳng vào hàng ưu tiên.

~~~python
def classify_by_rules(ticket):
    if ticket["security_incident_confirmed"]:
        return "urgent"
    if ticket["service_down"] and ticket["affected_users"] >= 100:
        return "urgent"
    return "needs_review"
~~~

Ở đây **needs_review** có nghĩa là chưa đủ thông tin để kết luận bằng hai luật này; nó **không có nghĩa** “chắc chắn không khẩn cấp”.

Giả sử người học viết: “Tôi **không còn** bị khóa tài khoản nữa, cảm ơn!”. Một luật dò từ khóa “khóa tài khoản” có thể đánh dấu nhầm phiếu khẩn cấp vì không hiểu phủ định. Đây là ví dụ của tính **giòn** khi sử dụng luật đơn giản với ngôn ngữ tự nhiên.

### Cách B — ML cổ điển

Thu thập phiếu đã xử lý và nhãn do đội hỗ trợ xác nhận. Sau đó xây dựng đặc trưng văn bản bằng TF-IDF, huấn luyện hồi quy logistic và dự đoán điểm số cho phiếu mới. Ví dụ minh họa cơ chế, với các tập dữ liệu đã được chuẩn bị đúng:

~~~python
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

# train_texts, train_labels: dữ liệu lịch sử của giai đoạn huấn luyện.
# test_texts: dữ liệu tương lai, được tách trước khi huấn luyện.
model = make_pipeline(
    TfidfVectorizer(ngram_range=(1, 2), min_df=2),
    LogisticRegression(max_iter=2000, class_weight="balanced")
)
model.fit(train_texts, train_labels)
test_predictions = model.predict(test_texts)
~~~

Các quyết định như cách gán nhãn, tách tập, cân bằng lớp và ngưỡng chuyển cho con người kiểm tra cần được thiết kế theo yêu cầu thực tế. Đoạn mã chỉ làm rõ **bước fit từ ví dụ** — chính bước này tạo khác biệt với hai luật do người viết thủ công.

Điều cần chú ý: nếu cho dữ liệu tương lai lọt vào tập huấn luyện hoặc dùng một trường chỉ xuất hiện **sau khi xử lý phiếu** (ví dụ “thời gian giải quyết thực tế”) để dự đoán lúc phiếu vừa đến, ta gặp **rò rỉ dữ liệu (data leakage)**. Độ chính xác đo được sẽ gây hiểu lầm.

### Cách C — Học sâu

Thay TF-IDF bằng một mô hình ngôn ngữ được tiền huấn luyện cho tiếng Việt hoặc đa ngôn ngữ; biểu diễn nội dung phiếu bằng mạng Transformer, rồi tinh chỉnh (fine-tune) cho hai nhãn “khẩn cấp” và “thông thường”. Cách này có thể học tốt hơn ngữ cảnh, cấu trúc câu và một số cách diễn đạt phủ định, nhưng **không bảo đảm** hiểu đúng mọi câu.

So với cách B, cần cân nhắc thêm chi phí suy luận, độ trễ, bộ nhớ, quyền riêng tư dữ liệu, quy trình cập nhật mô hình và cách kiểm soát lỗi.

### Cách D — Một hệ thống AI lai

Trong sản phẩm thực tế, các cách trên có thể cùng tồn tại:

~~~mermaid
flowchart TD
    A["Phiếu hỗ trợ mới"] --> B["Kiểm tra dữ liệu đầu vào"]
    B --> C{"Có quy định bắt buộc về sự cố?"}
    C -- "Có" --> D["Áp dụng luật: chuyển ưu tiên"]
    C -- "Không" --> E["ML/DL ước lượng mức khẩn cấp"]
    E --> F{"Độ tin cậy và chi phí sai sót?"}
    F -- "Cần kiểm tra" --> G["Nhân viên xem xét"]
    F -- "Đạt điều kiện đã kiểm chứng" --> H["Đề xuất hàng xử lý"]
    D --> I["Ghi lý do và lịch sử xử lý"]
    G --> I
    H --> I
~~~

Ở đây:

- **Luật** bảo đảm quy định bắt buộc được ưu tiên.
- **ML/DL** xử lý những mẫu ngôn ngữ khó diễn tả bằng vài điều kiện tường minh.
- **Con người** xử lý trường hợp mơ hồ hoặc có hậu quả lớn.
- **Cơ chế điều phối** tổng hợp các thành phần thành một hệ thống có khả năng nhận biết và ra quyết định. Có thể gọi đây là một **ứng dụng AI**, dù từng phần của nó sử dụng công nghệ khác nhau.

**Lưu ý:** Xác suất dự đoán cao không tự động là “độ tin cậy đã được kiểm chứng”. Nếu muốn dùng điểm số như xác suất, cần kiểm tra khả năng hiệu chuẩn (calibration) trên dữ liệu phù hợp; ngưỡng chuyển tuyến phải dựa trên chi phí lỗi và yêu cầu vận hành.

## 4. Chọn giải pháp dựa trên bài toán thực tế

Một bước rất quan trọng trong AI_MACHINE_LEARNING là **chuyển nhu cầu nghiệp vụ thành bài toán kỹ thuật**. Hãy làm rõ: đầu vào là gì, đầu ra là gì, quyết định dùng để làm gì, dữ liệu nào có sẵn lúc dự đoán, sai sót nào gây hại nhất và ai chịu trách nhiệm cuối cùng.

| Bài toán cụ thể | Hướng phù hợp để thử đầu tiên | Vì sao |
|---|---|---|
Chặn mở bài khi chưa đạt điều kiện tiên quyết | Luật tường minh | Quy định ổn định, đúng/sai có thể kiểm chứng trực tiếp |
Tìm chuỗi bài học ngắn nhất thỏa điều kiện trước | Tìm kiếm trên đồ thị/lập kế hoạch | Cần tối ưu đường đi dưới ràng buộc đã biết |
Xếp người học theo xác suất bỏ dở từ dữ liệu dạng bảng | ML cổ điển, bắt đầu bằng baseline đơn giản | Có dữ liệu lịch sử, đặc trưng rõ và nhãn đánh giá được |
Nhận dạng nội dung câu hỏi từ ảnh chụp bảng viết tay | DL hoặc mô hình thị giác đã tiền huấn luyện | Đầu vào nhiều chiều, đặc trưng thị giác phức tạp |
Trả lời câu hỏi tự do bằng văn bản | Mô hình ngôn ngữ dựa trên DL, kết hợp nguồn tri thức và kiểm soát đầu ra | Cần xử lý ngôn ngữ đa dạng; câu trả lời cần được kiểm chứng |
Ưu tiên sự cố theo quy định và ước lượng từ nội dung phiếu | Hệ thống lai luật + ML/DL + người kiểm tra | Kết hợp tính chắc chắn của quy định với khả năng nhận dạng mẫu |

Một cách đặt câu hỏi để lựa chọn:

1. **Có quy tắc đúng–sai được xác định trước và có thể kiểm tra đầy đủ không?** Nếu có, dùng luật trước; không cần ML để “học lại” một công thức đã biết.
2. **Có không gian trạng thái, hành động, ràng buộc và mục tiêu cần tìm?** Xem xét tìm kiếm, tối ưu hoặc suy luận.
3. **Quan hệ đầu vào–đầu ra khó diễn tả bằng luật nhưng có ví dụ/nhãn hoặc tín hiệu phản hồi không?** Đây là ứng viên cho ML.
4. **Dữ liệu là ảnh, âm thanh, văn bản tự do hoặc cấu trúc phức tạp?** Đánh giá DL/mô hình tiền huấn luyện; so sánh với baseline ML cổ điển.
5. **Có những quyết định bắt buộc phải giải thích, kiểm toán hoặc do con người duyệt?** Thiết kế luật, kiểm tra và cơ chế chuyển tuyến ngay từ đầu, bất kể dùng ML hay DL.

Không có một ngưỡng số lượng mẫu nào bảo đảm rằng DL sẽ vượt ML cổ điển. Kết quả phụ thuộc vào độ khó bài toán, chất lượng nhãn, mức phù hợp của mô hình tiền huấn luyện, ngân sách và cách đo chất lượng.

## 5. Vì sao đánh giá mô hình quan trọng hơn tên công nghệ?

Viết đúng luật có thể kiểm chứng bằng **các trường hợp biên, điều kiện mâu thuẫn và độ bao phủ của luật**. Với ML/DL, còn phải chứng minh rằng mô hình xử lý được dữ liệu **chưa từng thấy**. Đó là yêu cầu về **khả năng khái quát hóa (generalization)**.

### 5.1. Phân chia dữ liệu đúng với cách triển khai

Một quy trình học có giám sát cơ bản:

~~~mermaid
flowchart LR
    A["Định nghĩa nhãn và thời điểm dự đoán"] --> B["Thu thập, làm sạch dữ liệu"]
    B --> C["Tách train / validation / test"]
    C --> D["Fit tiền xử lý và huấn luyện trên train"]
    D --> E["Chọn mô hình, ngưỡng trên validation"]
    E --> F["Đánh giá cuối trên test chưa dùng"]
    F --> G["Triển khai, theo dõi và thu phản hồi"]
~~~

Nếu mục tiêu là dự đoán phiếu hỗ trợ **trong tương lai**, chia theo thời gian thường phản ánh triển khai thực tế tốt hơn chia ngẫu nhiên. Nếu nhiều phiếu của cùng một sự cố gần như trùng nhau, cần giữ chúng trong cùng một phía của phép chia để tránh lộ thông tin. Các bước học từ dữ liệu, bao gồm từ vựng TF-IDF, chuẩn hóa và chọn đặc trưng, phải được **fit chỉ trên phần huấn luyện tương ứng**.

### 5.2. Ví dụ về phân tích sai số

Giả sử tập kiểm thử gồm 100 phiếu, trong đó 20 phiếu thực sự khẩn cấp. Mô hình dự đoán:

| Kết quả | Số phiếu |
|---|---:|
| TP — khẩn cấp, dự đoán khẩn cấp | 15 |
| FN — khẩn cấp, bị bỏ sót | 5 |
| FP — thông thường, bị báo khẩn cấp | 10 |
| TN — thông thường, dự đoán thông thường | 70 |

Ta có:

- **Precision** = TP/(TP + FP) = 15/25 = **60%**: trong các phiếu được cảnh báo, bao nhiêu phiếu thật sự khẩn cấp?
- **Recall** = TP/(TP + FN) = 15/20 = **75%**: trong các phiếu thật sự khẩn cấp, mô hình tìm được bao nhiêu?
- **Accuracy** = (TP + TN)/100 = **85%**.
- **F1** = 2 × Precision × Recall/(Precision + Recall) ≈ **66,7%**.

Độ chính xác 85% có vẻ cao, nhưng mô hình vẫn **bỏ sót 5/20 phiếu khẩn cấp**. Một hệ thống luôn dự đoán “thông thường” cũng đạt 80% accuracy trên bộ dữ liệu này, dù recall cho lớp khẩn cấp bằng 0. Vì vậy cần so sánh với **baseline** và chọn thước đo theo chi phí thực tế: có trường hợp phải ưu tiên recall, có trường hợp cảnh báo nhầm gây chi phí lớn.

Ngoài những con số tổng hợp, hãy đọc các phiếu **FN** và **FP** để phát hiện nguyên nhân: phủ định tiếng Việt, từ mới, nhãn không nhất quán, nhóm người dùng ít xuất hiện, sự cố mới hay dữ liệu đầu vào thiếu. Đánh giá trên test chỉ là một thời điểm; khi ngôn ngữ và sản phẩm thay đổi, phân phối dữ liệu cũng có thể đổi (**data drift**) khiến chất lượng suy giảm.

### 5.3. Các rủi ro không tự biến mất khi dùng DL

- **Overfitting (quá khớp):** mô hình ghi nhớ mẫu huấn luyện nhưng dự đoán kém trên trường hợp mới.
- **Thiên lệch dữ liệu/nhãn:** dữ liệu lịch sử có thể bỏ sót nhóm người dùng hoặc phản ánh quyết định sai của con người.
- **Khả năng giải thích:** biết mô hình dự đoán gì không có nghĩa hiểu đầy đủ vì sao nó dự đoán như vậy.
- **Chi phí và độ trễ:** mô hình phức tạp có thể chậm hoặc đắt hơn lợi ích đạt được.
- **Quyền riêng tư và an toàn dữ liệu:** dữ liệu học viên, phiếu hỗ trợ và nhật ký tương tác cần được quản lý theo quyền hạn và mục đích sử dụng.
- **Sinh nội dung sai:** mô hình ngôn ngữ có thể tạo câu trả lời lưu loát nhưng thiếu căn cứ; cần cơ chế đối chiếu nguồn khi thông tin phải chính xác.

Những rủi ro này phải được giải quyết bằng **thiết kế dữ liệu, phép đo, quy trình vận hành và cơ chế kiểm soát**, không chỉ bằng cách thay mô hình nhỏ bằng mô hình lớn.

## 6. Những ngộ nhận cần tránh

**“AI luôn phải được huấn luyện.”** Sai. Hệ suy diễn bằng luật, thuật toán tìm kiếm hoặc lập kế hoạch có thể là AI mà không cần quá trình học từ dữ liệu.

**“Đã dùng NẾU–THÌ thì không thể là ML.”** Sai. Cây quyết định được học từ dữ liệu có thể trình bày thành những luật tương tự NẾU–THÌ. Phân biệt ở **nguồn gốc của các điều kiện**: con người chỉ định hay thuật toán học từ dữ liệu.

**“ML và DL là hai lựa chọn ngang cấp.”** Không chính xác. **DL thuộc ML**; khi so sánh giải pháp, thường đang đối chiếu ML cổ điển với các kiến trúc học sâu.

**“Có chatbot nghĩa là có mô hình ngôn ngữ lớn.”** Sai. Chatbot theo kịch bản có thể chỉ dùng luật và menu. Chatbot sử dụng mô hình ngôn ngữ hiện đại thường dựa trên DL. Giao diện trò chuyện không cho biết cơ chế phía sau.

**“Dự đoán bằng một công thức là học máy.”** Chưa đủ. Công thức do con người định nghĩa hoàn toàn và không được fit từ dữ liệu là phép tính hoặc luật. Một công thức có tham số được ước lượng từ dữ liệu có thể là mô hình ML.

**“Mô hình tạo sinh có thể thay thế tất cả quy tắc nghiệp vụ.”** Sai. Những ràng buộc phải tuân thủ chính xác, chẳng hạn quyền truy cập và điều kiện tiên quyết, cần được thực thi bằng cơ chế có thể kiểm chứng độc lập.

**“Độ chính xác kiểm thử cao chứng tỏ mô hình luôn đúng.”** Sai. Kết quả phụ thuộc vào dữ liệu đánh giá; môi trường mới, nhóm người dùng mới, thay đổi hành vi hoặc rò rỉ dữ liệu có thể làm kết luận không còn giá trị.

## 7. Tự kiểm tra và vận dụng

### Bài tập 1 — Phân loại theo cơ chế

Cho sáu tình huống. Hãy xác định thành phần chính là **luật**, **tìm kiếm/suy luận không học**, **ML cổ điển**, **DL** hay **hệ lai**. Nếu có nhiều cách triển khai, nêu giả định của mình.

1. Hệ thống từ chối đăng ký môn nâng cao nếu chưa hoàn thành môn tiên quyết; điều kiện được quản trị viên nhập thủ công.
2. Một thuật toán tìm đường học ngắn nhất qua đồ thị các bài, với chi phí thời gian của từng bài đã cho sẵn.
3. Hồi quy logistic dự đoán nguy cơ bỏ dở từ số ngày không đăng nhập và tỷ lệ bài đã hoàn thành; hệ số được fit từ dữ liệu lịch sử.
4. Mạng Transformer đã tiền huấn luyện được tinh chỉnh để phân loại ý định trong câu hỏi tiếng Việt.
5. Bộ lọc quyết định: nếu tài khoản đã bị đình chỉ thì chặn; với trường hợp còn lại, dùng mô hình dự đoán rủi ro và chuyển một số trường hợp cho người duyệt.
6. Cây quyết định được thuật toán tự học từ dữ liệu rồi xuất thành các nhánh NẾU–THÌ.

### Bài tập 2 — Chọn cách làm

Đội phát triển cần phát hiện người học có thể bỏ dở khóa học trong **7 ngày tới**. Họ có nhật ký truy cập, số bài đã hoàn thành, lịch sử nộp bài và một danh sách những người học đã bỏ dở trong quá khứ.

Hãy trả lời:

1. Đầu vào, nhãn và **thời điểm dự đoán** là gì?
2. Hai baseline hợp lý để bắt đầu là gì?
3. Vì sao không được đưa “ngày thực tế bỏ dở” làm đặc trưng đầu vào cho dự đoán trước 7 ngày?
4. Cần theo dõi thước đo nào nếu bỏ sót một người có nguy cơ cao gây tổn thất lớn hơn việc mời nhầm một người tham gia hỗ trợ?
5. Khi nào bạn mới cân nhắc DL thay cho ML cổ điển?

### Gợi ý tự đối chiếu

**Bài tập 1:** (1) luật; (2) tìm kiếm/thuật toán trên đồ thị; (3) ML cổ điển; (4) DL, đồng thời là ML; (5) hệ lai; (6) ML cổ điển, dù kết quả biểu diễn bằng luật. Tình huống (2) có thể thuộc AI tìm kiếm/lập kế hoạch tùy cách mô hình hóa mục tiêu và ràng buộc.

**Bài tập 2:** Có thể dùng các đặc trưng chỉ biết **tại thời điểm chấm điểm** (ví dụ hoạt động trong 14 ngày trước đó) để dự đoán nhãn “có bỏ dở trong 7 ngày tiếp theo hay không”. Baseline thứ nhất là một quy tắc đơn giản về số ngày không học; baseline thứ hai là hồi quy logistic hoặc cây quyết định. “Ngày thực tế bỏ dở” là thông tin từ tương lai, gây leakage nếu dùng làm đầu vào. Nên quan tâm **recall** của nhóm nguy cơ cao, đồng thời theo dõi precision, số lượt can thiệp và năng lực hỗ trợ thực tế. Chỉ cân nhắc DL khi có lý do dữ liệu và thử nghiệm rõ ràng, chẳng hạn phải hiểu văn bản tự do hoặc chuỗi hành vi dài, và khi chi phí vận hành chấp nhận được.

## 8. Checklist trước khi bắt đầu một dự án AI/ML

1. **Phát biểu bài toán:** Ai dùng đầu ra? Quyết định nào được cải thiện? Thành công đo bằng gì?
2. **Phân loại nhiệm vụ:** Đây là quy tắc cố định, tìm kiếm dưới ràng buộc, suy luận, dự đoán hay kết hợp?
3. **Xác minh dữ liệu:** Có nhãn đáng tin, đủ đại diện và sẵn tại thời điểm dự đoán không?
4. **Lập baseline:** Một quy tắc đơn giản hoặc một mô hình ML cổ điển đã đáp ứng được bao nhiêu?
5. **Đánh giá đúng:** Tách dữ liệu phù hợp, chọn metric theo chi phí lỗi, phân tích FP/FN và thử các trường hợp biên.
6. **Thiết kế vận hành:** Xác định cách giám sát suy giảm chất lượng, cơ chế giải thích, xử lý ngoại lệ và chuyển cho con người.

Khi phân biệt đúng **AI là phạm vi**, **ML là học từ dữ liệu**, **DL là một nhánh ML**, còn **hệ thống dựa trên luật áp dụng tri thức tường minh**, ta có thể chọn phương pháp từ bản chất vấn đề. Một hệ thống tốt có thể chỉ cần vài luật rõ ràng; một hệ thống khác đòi hỏi mô hình học từ dữ liệu; nhiều ứng dụng đáng tin cậy cần kết hợp luật, tìm kiếm, mô hình học và kiểm soát của con người.
