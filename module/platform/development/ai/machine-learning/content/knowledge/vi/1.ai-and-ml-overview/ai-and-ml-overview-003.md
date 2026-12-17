# Các dạng học có giám sát, không giám sát, bán giám sát và tăng cường

Trong trí tuệ nhân tạo (AI), **học máy (Machine Learning – ML)** là một cách xây dựng hệ thống có thể rút ra quy luật từ dữ liệu hoặc kinh nghiệm thay vì phải viết thủ công mọi quy tắc. Khi chuyển một nhu cầu thực tế thành bài toán ML, câu hỏi đầu tiên không phải là “dùng thuật toán nào?”, mà là **hệ thống nhận được loại thông tin phản hồi nào trong quá trình học?**

Bốn cách học phổ biến được phân biệt theo câu hỏi này:

- **Học có giám sát (supervised learning):** học từ ví dụ đã biết đáp án.
- **Học không giám sát (unsupervised learning):** tìm cấu trúc trong dữ liệu chưa có đáp án.
- **Học bán giám sát (semi-supervised learning):** kết hợp ít ví dụ có đáp án với nhiều ví dụ chưa có đáp án.
- **Học tăng cường (reinforcement learning – RL):** học cách chọn hành động dựa trên phần thưởng hoặc hình phạt từ tương tác với môi trường.

Các cách học này không phải bốn mức độ “thông minh” tăng dần. Chúng phù hợp với **những dạng dữ liệu, mục tiêu và cơ chế phản hồi khác nhau**. Một sản phẩm AI có thể kết hợp nhiều cách học trong cùng một hệ thống.

## 1. Xác định tín hiệu học trước khi chọn mô hình

Giả sử một nền tảng học trực tuyến lưu lịch sử làm bài của học viên. Cùng nguồn dữ liệu, ta có thể đặt ra những bài toán khác nhau:

| Câu hỏi nghiệp vụ | Thông tin sẵn có để học | Hướng tiếp cận phù hợp |
| --- | --- | --- |
| “Học viên nào có nguy cơ ngừng học trong 30 ngày tới?” | Lịch sử học và nhãn đã/ngừng học trong quá khứ | Có giám sát |
| “Có những nhóm hành vi học tập nào?” | Lịch sử học, chưa có nhãn nhóm | Không giám sát |
| “Phát hiện học viên đang gặp khó khăn với một chủ đề khi mới gán nhãn thủ công được một phần nhỏ dữ liệu?” | Ít trường hợp đã được chuyên gia gán nhãn và nhiều trường hợp chưa gán nhãn | Bán giám sát |
| “Nên đề xuất bài luyện tập tiếp theo thế nào để cải thiện khả năng ghi nhớ lâu dài?” | Trạng thái học viên, hành động đề xuất, kết quả phản hồi theo thời gian | Tăng cường, nếu có khả năng đánh giá chính sách đề xuất an toàn |

Trong ba cách học đầu, dữ liệu thường được biểu diễn thành những **mẫu** có đặc trưng (features), ký hiệu là \(x\). Đặc trưng có thể là số lần truy cập, tỷ lệ hoàn thành bài, số lần trả lời sai hoặc thời gian học. Khi có đáp án mong muốn, ta gọi đáp án đó là **nhãn** (label/target), ký hiệu là \(y\).

Học tăng cường có cấu trúc khác: tại mỗi thời điểm, hệ thống quan sát **trạng thái**, chọn **hành động** và nhận **phần thưởng**; hành động hiện tại có thể làm thay đổi trạng thái và kết quả trong tương lai.

> **Điểm cốt lõi:** “Có nhãn hay không?” giúp phân biệt học có giám sát, không giám sát và bán giám sát. “Có phải liên tiếp chọn hành động để tối ưu phần thưởng từ môi trường hay không?” là dấu hiệu quan trọng của học tăng cường.

## 2. Học có giám sát — học từ ví dụ có đáp án

### 2.1. Bản chất và mục tiêu

Tập huấn luyện chứa các cặp \((x_i, y_i)\). Mô hình học một hàm \(f\) sao cho dự đoán \(\hat y=f(x)\) gần với đáp án thật trên dữ liệu chưa từng thấy. Cách viết tổng quát là:

\[
\hat f = \arg\min_f \frac{1}{n}\sum_{i=1}^{n} \ell\big(f(x_i), y_i\big),
\]

trong đó \(\ell\) là **hàm mất mát** (loss function), đo sai khác giữa dự đoán và nhãn. Công thức mô tả ý tưởng chung; từng thuật toán có thể thêm thành phần điều chuẩn (regularization) và sử dụng cách tối ưu khác nhau.

Hai nhóm bài toán thường gặp:

| Nhóm | Đầu ra dự đoán | Ví dụ | Chỉ số đánh giá thường dùng |
| --- | --- | --- | --- |
| **Phân loại (classification)** | Lớp rời rạc hoặc xác suất thuộc lớp | Có nguy cơ bỏ học/không; thư rác/không | Precision, recall, F1, ROC-AUC, PR-AUC; tùy bài toán |
| **Hồi quy (regression)** | Giá trị số liên tục | Dự đoán thời gian hoàn thành khóa học; lượng tiêu thụ điện | MAE, RMSE, đôi khi \(R^2\) |

Một số thuật toán cổ điển: **hồi quy tuyến tính**, **hồi quy logistic**, **k láng giềng gần nhất (k-NN)**, **cây quyết định**, **random forest**, **support vector machine (SVM)**. Hồi quy logistic thường được dùng để **phân loại**, dù tên có chữ “hồi quy”.

### 2.2. Ví dụ: dự đoán nguy cơ ngừng học

Giả sử nền tảng cần dự đoán tại **ngày thứ 14 sau khi đăng ký** liệu một học viên có ngừng học trong **30 ngày tiếp theo** hay không:

1. **Xác định nhãn:** `1` nếu học viên thỏa định nghĩa nghiệp vụ về ngừng học trong 30 ngày sau mốc dự đoán, `0` nếu không. Cần thống nhất chính xác thế nào là “ngừng học” (chẳng hạn không có hoạt động học hợp lệ trong khoảng quan sát).
2. **Chuẩn bị đặc trưng:** chỉ lấy thông tin đã biết tính đến hết ngày 14: số buổi học, số bài đã hoàn thành, thời gian học, tỷ lệ đúng, số ngày không hoạt động.
3. **Chia dữ liệu:** tạo tập train để học, validation để chọn mô hình/ngưỡng và test để đánh giá cuối cùng. Với dữ liệu có diễn tiến theo thời gian, ưu tiên chia theo mốc thời gian phù hợp để mô phỏng dự đoán tương lai.
4. **Huấn luyện mô hình ban đầu:** thử hồi quy logistic hoặc cây quyết định làm đường cơ sở (baseline), rồi so sánh với random forest nếu cần.
5. **Đánh giá:** nếu tỷ lệ ngừng học thấp, accuracy có thể đánh lừa. Cần xem precision, recall, PR-AUC và chi phí của báo động nhầm so với bỏ sót.
6. **Phân tích lỗi:** kiểm tra các nhóm học viên bị dự đoán sai, độ ổn định qua các khóa học và khả năng thay đổi hành vi theo thời gian.

**Rò rỉ dữ liệu (data leakage)** xảy ra nếu đưa thông tin của ngày 15–44 vào đặc trưng dùng để dự đoán ở ngày 14. Mô hình có thể đạt điểm kiểm tra rất cao nhưng không thể sử dụng trong thực tế. Tương tự, một học viên xuất hiện ở cả train và test với các bản ghi gần như trùng nhau có thể khiến kết quả quá lạc quan.

### 2.3. Khi nào nên dùng?

Học có giám sát phù hợp khi có **đầu ra cần dự đoán được định nghĩa rõ** và có **đủ ví dụ gán nhãn đáng tin cậy**. Nhãn sai, nhãn không nhất quán hoặc dữ liệu huấn luyện không đại diện cho người dùng tương lai đều có thể làm giảm khả năng khái quát hóa.

## 3. Học không giám sát — khám phá cấu trúc chưa được gán nhãn

### 3.1. Bản chất và các bài toán tiêu biểu

Hệ thống chỉ nhận các mẫu \(x_1, x_2, \ldots, x_n\), **không có nhãn đích** để chỉ ra “đáp án đúng” cho từng mẫu. Mục tiêu là tìm sự tương đồng, nhóm, cấu trúc hoặc cách biểu diễn gọn hơn.

| Bài toán | Ý nghĩa | Phương pháp tiêu biểu |
| --- | --- | --- |
| **Phân cụm (clustering)** | Gom các mẫu có đặc trưng tương đồng | K-means, phân cụm phân cấp, DBSCAN |
| **Giảm chiều (dimensionality reduction)** | Tạo biểu diễn ít chiều hơn, cố gắng giữ thông tin quan trọng | PCA |
| **Khám phá cấu trúc/bất thường** | Tìm mẫu hiếm, hành vi khác biệt hoặc quan hệ chưa biết trước | DBSCAN, Isolation Forest (trong thiết lập phát hiện bất thường không nhãn) |

“Không giám sát” **không đồng nghĩa với “phân cụm”**: phân cụm chỉ là một dạng bài toán trong nhóm này. Những cụm được thuật toán tìm ra cũng không tự động là các nhóm nghiệp vụ có ý nghĩa.

### 3.2. Ví dụ: tìm nhóm hành vi học tập

Nền tảng biểu diễn mỗi học viên bằng các đặc trưng trong một giai đoạn cố định: số ngày học mỗi tuần, số bài làm, thời lượng trung bình và tỷ lệ hoàn thành. Sau khi xử lý dữ liệu thiếu và **chuẩn hóa thang đo** khi phù hợp, ta thử K-means với vài giá trị \(k\).

Một kết quả giả định có thể gồm nhóm học đều đặn, nhóm học dồn vào cuối tuần và nhóm ít tương tác. Đây chỉ là **cách diễn giải sau khi phân tích cụm**, không phải nhãn đã có sẵn hoặc bằng chứng rằng thuật toán hiểu mục tiêu của học viên.

Quy trình hợp lý:

1. Xác định rõ **đơn vị phân tích** (mỗi học viên hay mỗi phiên học) và khoảng thời gian thu thập.
2. Xử lý giá trị thiếu, ngoại lệ và các đặc trưng có đơn vị đo khác nhau. Ví dụ, thời lượng tính bằng phút có thể lấn át tỷ lệ hoàn thành nếu dùng khoảng cách Euclid mà không chuẩn hóa.
3. Chọn phương pháp dựa trên giả định hình dạng cụm: K-means thuận tiện với các cụm tương đối gọn; DBSCAN có thể phát hiện vùng mật độ cao và điểm nhiễu.
4. Kiểm tra mức độ hợp lý bằng silhouette score khi phù hợp, độ ổn định của cụm khi đổi mẫu/tham số, rồi đối chiếu với chuyên gia sản phẩm.
5. Xem việc phân cụm có giúp trả lời một quyết định nghiệp vụ cụ thể hay không, chẳng hạn cách thiết kế chương trình hỗ trợ học viên.

**Giới hạn quan trọng:** silhouette cao không có nghĩa các nhóm có giá trị kinh doanh; một cụm có tỷ lệ bỏ học cao không chứng minh hành vi trong cụm **gây ra** bỏ học. Cụm có thể thay đổi mạnh khi thêm đặc trưng hoặc đổi cách chuẩn hóa.

### 3.3. Khi nào nên dùng?

Dùng khi chưa có nhãn đáng tin cậy, muốn **khám phá dữ liệu**, tìm phân khúc, rút gọn đặc trưng hoặc phát hiện mẫu bất thường. Đánh giá thường kết hợp **chỉ số nội tại** (độ gắn kết/tách biệt), kiểm tra tính ổn định và **giá trị thực tế** đối với mục tiêu sử dụng.

## 4. Học bán giám sát — tận dụng cả dữ liệu có và chưa có nhãn

### 4.1. Bản chất

Trong nhiều dự án, thu thập dữ liệu tương đối dễ nhưng gán nhãn cần giáo viên, chuyên gia hoặc nhân sự kiểm duyệt. Học bán giám sát xử lý tình huống có:

- **Tập có nhãn** \(L=\{(x_i,y_i)\}\), thường nhỏ.
- **Tập chưa có nhãn** \(U=\{x_j\}\), thường lớn.

Mô hình sử dụng cả hai tập với mục tiêu cải thiện bài toán dự đoán vốn có nhãn, thường là phân loại. Có thể hình dung một mục tiêu huấn luyện dạng:

\[
\mathcal{L} = \mathcal{L}_{\text{có nhãn}} + \lambda\,\mathcal{L}_{\text{chưa có nhãn}},
\]

trong đó thành phần thứ hai khai thác cấu trúc, sự nhất quán hoặc nhãn tạm từ dữ liệu chưa gán; \(\lambda\) kiểm soát ảnh hưởng của nó. Không phải mọi thuật toán bán giám sát đều tối ưu đúng công thức này.

**Một số chiến lược phổ biến:**

- **Tự huấn luyện (self-training):** mô hình ban đầu dự đoán nhãn cho tập chưa gán; chỉ chọn dự đoán đủ tin cậy để bổ sung vào vòng học sau.
- **Lan truyền nhãn (label propagation/spreading):** tận dụng quan hệ lân cận trên đồ thị dữ liệu để lan thông tin từ các điểm có nhãn sang các điểm chưa gán.
- **Học nhất quán (consistency regularization):** khuyến khích dự đoán gần giống nhau khi một đầu vào được biến đổi nhỏ theo cách vẫn giữ nguyên ý nghĩa.

### 4.2. Ví dụ: phân loại khó khăn của học viên khi nhãn còn ít

Giả sử giáo viên đã xem và gán nhãn một số ít câu trả lời mở theo các loại lỗi kiến thức, trong khi hệ thống còn nhiều câu trả lời chưa được gán nhãn. Một quy trình bán giám sát có thể là:

1. Chuẩn hóa định nghĩa từng loại lỗi; dành riêng một tập **validation/test có nhãn thật**, đại diện cho tình huống vận hành.
2. Huấn luyện bộ phân loại ban đầu trên phần dữ liệu có nhãn còn lại.
3. Cho mô hình dự đoán trên dữ liệu chưa gán nhãn; chọn các trường hợp có độ tin cậy cao theo **ngưỡng được kiểm tra trên validation**, hoặc dùng một phương pháp lan truyền nhãn phù hợp.
4. Huấn luyện lại và so sánh với **baseline chỉ học từ dữ liệu có nhãn** trên cùng tập test.
5. Nếu kết quả giảm, xem lại sự khác biệt phân phối dữ liệu, chất lượng nhãn tạm và mức độ tự tin sai của mô hình.

Những nhãn mô hình tự dự đoán chỉ là **nhãn giả (pseudo-label)**, không trở thành sự thật chỉ vì điểm tin cậy cao. Sai lầm ở vòng đầu có thể được khuếch đại qua các vòng sau. Dữ liệu chưa gán nên có phân phối tương thích với dữ liệu đích; nếu phần lớn đến từ ngôn ngữ, khóa học hoặc đối tượng hoàn toàn khác, cách học này có thể phản tác dụng.

### 4.3. Phân biệt với cách làm gần giống

- **Bán giám sát:** mô hình học từ cả mẫu có nhãn lẫn chưa gán nhãn.
- **Active learning (học chủ động):** hệ thống **chọn mẫu nào cần con người gán nhãn tiếp** để tiết kiệm công gán nhãn. Có thể kết hợp với bán giám sát nhưng không phải một khái niệm.
- **Self-supervised learning (học tự giám sát):** tạo mục tiêu học từ chính dữ liệu, ví dụ dự đoán một phần đầu vào bị che; không nhất thiết sử dụng một tập nhãn thủ công nhỏ như bán giám sát.

### 4.4. Khi nào nên dùng?

Chọn bán giám sát khi **đã xác định rõ nhãn cần dự đoán**, chi phí gán nhãn cao, có tương đối ít nhãn đáng tin và nhiều dữ liệu chưa gán **liên quan đến cùng bài toán**. Thành công cần được chứng minh bằng việc cải thiện trên một tập kiểm tra có nhãn thật, không phải chỉ bằng lượng nhãn giả mới tạo.

## 5. Học tăng cường — học chính sách hành động từ phần thưởng

### 5.1. Điểm khác biệt

Học tăng cường phù hợp với bài toán **ra quyết định**: một hành động có thể thay đổi điều xảy ra tiếp theo, và phản hồi có thể đến muộn. Ta thường mô tả tương tác bằng các thành phần:

| Thành phần | Ký hiệu | Ví dụ trong hệ thống học tập thích ứng |
| --- | --- | --- |
| **Agent (tác nhân)** | — | Bộ chọn bài luyện tập |
| **Environment (môi trường)** | — | Quá trình học và phản hồi của học viên |
| **State (trạng thái)** | \(s_t\) | Kiến thức ước lượng, lịch sử bài làm, mức độ mệt mỏi (nếu đo được hợp lệ) |
| **Action (hành động)** | \(a_t\) | Đề xuất bài cơ bản, nâng cao hoặc ôn tập |
| **Reward (phần thưởng)** | \(r_t\) | Mức cải thiện năng lực/ghi nhớ, được thiết kế thành tín hiệu đo lường |
| **Policy (chính sách)** | \(\pi(a\mid s)\) | Quy tắc hoặc xác suất chọn hành động trong mỗi trạng thái |

Tại bước \(t\), agent quan sát \(s_t\), chọn \(a_t\), môi trường chuyển sang \(s_{t+1}\), rồi cung cấp \(r_t\). Quá trình lặp lại theo một **episode** hoặc theo chuỗi thời gian liên tục tùy bài toán.

Thay vì chỉ làm dự đoán hiện tại cho đúng, hệ thống cố tối ưu **tổng phần thưởng kỳ vọng**:

\[
J(\pi) = \mathbb{E}_{\pi}\!\left[\sum_{t=0}^{T}\gamma^t r_t\right], \qquad 0\leq\gamma\leq 1.
\]

Ở đây \(\gamma\) là hệ số chiết khấu, điều chỉnh mức quan tâm tới phần thưởng tương lai. Công thức mô tả một trường hợp phổ biến với chân trời hữu hạn \(T\); những thiết lập RL khác có thể dùng mục tiêu khác.

### 5.2. Ví dụ: đề xuất chuỗi bài luyện tập

Một hệ thống muốn giúp học viên ghi nhớ kiến thức lâu hơn. Nếu chỉ thưởng **đúng ngay ở câu tiếp theo**, agent có thể học cách luôn chọn câu quá dễ. Người dùng đạt tỷ lệ đúng cao nhưng kiến thức không tiến bộ. Do đó, thiết kế reward phải gắn với mục tiêu thật: ví dụ kết quả bài kiểm tra trì hoãn, mức tiến bộ được đo hợp lý, đồng thời ràng buộc số lượng bài và độ khó.

Quá trình triển khai có thể gồm:

1. Định nghĩa trạng thái học viên và các hành động hệ thống **được phép** thực hiện.
2. Định nghĩa reward có thể đo và kiểm tra các hệ quả không mong muốn của reward đó.
3. Dùng dữ liệu lịch sử hoặc mô phỏng để xây dựng baseline trước khi thay đổi trực tiếp trải nghiệm học tập.
4. Thử một phương pháp đơn giản, chẳng hạn **multi-armed bandit** cho lựa chọn một bước hoặc **Q-learning** cho trạng thái và phần thưởng kéo dài nhiều bước, nếu giả định của bài toán phù hợp.
5. Đánh giá hiệu quả theo **tổng phần thưởng, khả năng học thực tế, các ràng buộc và độ ổn định của chính sách**. Các đánh giá ngoại tuyến từ dữ liệu lịch sử cần tính đến việc dữ liệu được thu thập bởi chính sách cũ; mô phỏng tốt cũng chưa bảo đảm hiệu quả trên người học thật.

**Thăm dò và khai thác (exploration vs. exploitation)** là một thách thức riêng của RL: hệ thống cần cân bằng thử hành động mới để học thêm với việc chọn hành động đang có kết quả tốt. Trong những hệ thống tác động đến con người, phạm vi thăm dò phải được giới hạn và đánh giá cẩn thận.

### 5.3. RL khác gì với dự đoán có giám sát?

Nếu có dữ liệu “học viên với đặc trưng \(x\) nên nhận bài \(y\)” được chuyên gia gán nhãn, huấn luyện mô hình bắt chước lựa chọn của chuyên gia là **học có giám sát**. Nếu hệ thống chọn bài, quan sát phản hồi và tối ưu lợi ích của **chuỗi lựa chọn**, đó mới là dạng bài toán hướng đến **học tăng cường**. Dữ liệu RL có thể được thu thập trực tuyến hoặc học ngoại tuyến từ lịch sử tương tác; không bắt buộc phải tương tác trực tiếp với người dùng khi đang huấn luyện.

RL cũng không phải lời giải mặc định cho mọi hệ thống gợi ý. Nếu mục tiêu chỉ là dự đoán xác suất một học viên thích một khóa học từ nhãn đã có, học có giám sát có thể đơn giản và phù hợp hơn. Khi chỉ cần tối ưu một hành động đơn lẻ dựa trên phần thưởng ngay sau đó, **contextual bandit** có thể là mô hình ra quyết định vừa đủ.

## 6. Bảng so sánh bốn dạng học

| Tiêu chí | Có giám sát | Không giám sát | Bán giám sát | Tăng cường |
| --- | --- | --- | --- | --- |
| **Dữ liệu/tín hiệu chính** | Đầu vào và nhãn đúng | Đầu vào chưa gán nhãn | Ít mẫu có nhãn + nhiều mẫu chưa gán | Trạng thái, hành động, phần thưởng, trạng thái tiếp theo |
| **Điều cần học** | Quan hệ từ đầu vào tới nhãn | Cấu trúc hoặc biểu diễn trong dữ liệu | Quan hệ dự đoán có tận dụng dữ liệu chưa gán | Chính sách chọn hành động |
| **Đầu ra điển hình** | Nhãn, xác suất, số dự đoán | Cụm, tọa độ biểu diễn, điểm bất thường | Nhãn hoặc xác suất dự đoán | Hành động hoặc xác suất chọn hành động |
| **Đánh giá chính** | Sai số trên nhãn thật chưa thấy | Chất lượng cấu trúc và ích lợi khi sử dụng | So với baseline có giám sát trên test có nhãn thật | Tổng phần thưởng, hiệu quả chuỗi quyết định và ràng buộc |
| **Thách thức nổi bật** | Gán nhãn, lệch mẫu, overfitting, leakage | Khó xác định “đúng” và diễn giải kết quả | Sai nhãn giả, khác biệt phân phối, cần đánh giá độc lập | Reward sai mục tiêu, thăm dò, phản hồi trễ, đánh giá chính sách |

**Lưu ý:** “Dạng học” là cách tổ chức mục tiêu và tín hiệu huấn luyện, không phải tên của một kiến trúc mô hình. Cùng một họ mô hình (ví dụ mạng nơ-ron) có thể xuất hiện trong nhiều dạng học. Ngược lại, các thuật toán cổ điển như hồi quy logistic, K-means và Q-learning phục vụ những cấu trúc bài toán khác nhau.

## 7. Từ yêu cầu thực tế đến quyết định chọn dạng học

Một quy trình ra quyết định ngắn có thể dùng cho dự án mới:

```mermaid
flowchart TD
    A["Bắt đầu từ mục tiêu nghiệp vụ"] --> B{"Cần chọn hành động để tối ưu phần thưởng từ tương tác?"}
    B -- "Có" --> R["Xem xét tăng cường hoặc bandit; kiểm tra môi trường và cách đánh giá"]
    B -- "Không" --> C{"Có nhãn đầu ra đáng tin cậy?"}
    C -- "Đủ nhãn" --> S["Học có giám sát"]
    C -- "Ít nhãn, nhiều dữ liệu chưa gán liên quan" --> SS["Học bán giám sát"]
    C -- "Chưa có nhãn, muốn khám phá cấu trúc" --> U["Học không giám sát"]
```

Sơ đồ này chỉ là **định hướng ban đầu**. Bài toán có thể cần thu thập nhãn bổ sung, dùng quy tắc nghiệp vụ, tối ưu hóa hoặc tìm kiếm thay vì huấn luyện ML. Chẳng hạn, tìm đường đi ngắn nhất trên một đồ thị đã biết có thể dùng thuật toán tìm kiếm; không nhất thiết biến thành bài toán học máy.

Với một dự án ML được chọn, hãy lần lượt xác định:

1. **Quyết định cần cải thiện:** dự đoán gì, phát hiện cấu trúc gì hay chọn hành động gì? Ai sử dụng kết quả, và kết quả sẽ dẫn đến hành động nào?
2. **Tín hiệu hiện có:** nhãn từ nguồn nào, có đáng tin không; dữ liệu chưa nhãn có cùng phân phối không; phần thưởng có đo được và có phản ánh mục tiêu dài hạn không?
3. **Thời điểm sử dụng:** các đặc trưng nào thật sự đã tồn tại khi mô hình cần đưa ra kết quả? Có thay đổi phân phối theo thời gian không?
4. **Đường cơ sở và phép đo:** so với dự đoán hằng số, quy tắc đơn giản, mô hình cổ điển hoặc chính sách hiện hành, cải thiện bao nhiêu? Đánh giá trên dữ liệu/phiên tương tác nào chưa dùng để học?
5. **Phân tích sai số:** mô hình thất bại trên nhóm nào, trường hợp nào và vì sao? Có cần sửa định nghĩa nhãn, đặc trưng, phương pháp lấy mẫu hay reward trước khi tăng độ phức tạp của thuật toán không?

## 8. Những nhầm lẫn thường gặp

**“Không có nhãn thì luôn dùng không giám sát.”** Chưa chắc. Nếu mục tiêu yêu cầu dự đoán một kết quả xác định, có thể cần gán nhãn một phần, dùng bán giám sát hoặc thay đổi cách thu thập dữ liệu. Phân cụm không tự sinh ra nhãn đúng cho bài toán dự đoán.

**“Bán giám sát chỉ là dùng mô hình dự đoán nhãn cho dữ liệu chưa nhãn.”** Cách đó mới là một bước của self-training. Cần có quy tắc chọn nhãn giả, kiểm soát sai số và kiểm tra trên tập có nhãn thật chưa tham gia huấn luyện.

**“RL nhận phản hồi nên giống học có giám sát.”** Nhãn của học có giám sát chỉ rõ đầu ra đích cho từng ví dụ. Reward của RL chấm điểm hệ quả hành động và thường không chỉ ra hành động nào đúng; tác động có thể xuất hiện sau nhiều bước.

**“Thuật toán có kết quả tốt trên tập train thì đã dùng được.”** Dù thuộc dạng học nào, mô hình vẫn phải được kiểm tra khả năng khái quát hóa: trên dữ liệu tương lai, người dùng mới hoặc các điều kiện vận hành mới. Cần chú ý overfitting, dữ liệu rò rỉ, thay đổi phân phối và lựa chọn chỉ số đo đúng mục tiêu.

**“RL luôn tối ưu tốt hơn vì học bằng thử và sai.”** Reward có thể bị tối ưu sai hướng; chi phí thử nghiệm, giới hạn an toàn và khó khăn đánh giá có thể khiến học có giám sát hoặc một quy tắc đơn giản phù hợp hơn.

## 9. Tự đối chiếu bằng một tình huống ngắn

Một nhóm phát triển chỉ có dữ liệu tương tác học tập, một số nhận xét của giáo viên về lỗi kiến thức và khả năng phát triển hệ thống đề xuất bài tập. Hãy thử phân loại bốn nhiệm vụ sau trước khi xem gợi ý:

| Nhiệm vụ | Dạng học và lý do |
| --- | --- |
| Dự đoán điểm kiểm tra từ lịch sử học và điểm kiểm tra cũ | **Có giám sát – hồi quy:** điểm cũ đóng vai trò nhãn số, cần dự đoán điểm của người học mới. |
| Khám phá các kiểu sử dụng nền tảng khi chưa định nghĩa nhóm | **Không giám sát – phân cụm:** tìm các nhóm dựa vào đặc trưng hành vi, chưa có nhãn nhóm đích. |
| Phân loại loại lỗi kiến thức khi giáo viên mới gán nhãn một phần nhỏ câu trả lời | **Bán giám sát:** tận dụng nhãn thật và câu trả lời chưa gán, đánh giá bằng tập nhãn thật độc lập. |
| Chọn bài ôn tập tiếp theo dựa vào phản hồi nhằm tối đa mức ghi nhớ sau nhiều buổi | **Tăng cường:** cần chọn hành động theo trạng thái và tối ưu kết quả tích lũy; chỉ phù hợp khi có cách đo reward, đánh giá và giới hạn hành động đáng tin cậy. |

Nếu chỉ được dùng **một nguyên tắc để phân loại**, hãy nhìn vào **nguồn tín hiệu hướng dẫn quá trình học**: đáp án đã biết, cấu trúc chưa biết, sự kết hợp hai loại dữ liệu, hay phần thưởng từ quyết định tương tác. Sau đó mới chọn thuật toán, xây dựng đặc trưng, thiết kế phép đánh giá và kiểm chứng mô hình có giải quyết đúng vấn đề thực tế hay không.
