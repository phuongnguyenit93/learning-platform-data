# Trí tuệ nhân tạo, học máy và khoa học dữ liệu liên hệ như thế nào?

Khi nghe nói một ứng dụng “dùng AI”, chúng ta có thể gặp nhiều công việc rất khác nhau: phân loại thư rác, gợi ý bài học, trả lời câu hỏi, phân tích doanh số hoặc dự báo nhu cầu. Một số công việc dùng mô hình học từ dữ liệu; một số dựa trên tri thức và quy tắc; một số chỉ cần thống kê và trực quan hóa. Vì vậy, **trí tuệ nhân tạo (AI)**, **học máy (ML)** và **khoa học dữ liệu (Data Science)** có liên hệ chặt chẽ, nhưng không đồng nghĩa.

Bài học này đặt ba lĩnh vực trong nền tảng khoa học máy tính: cách biểu diễn và xử lý thông tin, thiết kế thuật toán, tổ chức dữ liệu, kiểm tra chương trình và xây dựng hệ thống thực tế.

## 1. Ba khái niệm cốt lõi

### Trí tuệ nhân tạo (Artificial Intelligence — AI)

**Trí tuệ nhân tạo** là lĩnh vực nghiên cứu và xây dựng các hệ thống có thể thực hiện những nhiệm vụ thường gắn với khả năng trí tuệ, chẳng hạn nhận biết thông tin, suy luận, tìm kế hoạch, ra quyết định, hiểu ngôn ngữ hoặc tương tác với môi trường.

AI là một **mục tiêu và phạm vi nghiên cứu rộng**. Có nhiều hướng tiếp cận để xây dựng hệ thống AI:

- **Biểu diễn tri thức và suy luận:** mô tả sự kiện, quan hệ, quy tắc rồi suy ra kết luận.
- **Tìm kiếm và lập kế hoạch:** xét các trạng thái và hành động để tìm đường đi hoặc chuỗi thao tác đáp ứng mục tiêu.
- **Học máy:** học mẫu hoặc tham số từ dữ liệu để dự đoán, phân loại hoặc lựa chọn hành động.
- **Kết hợp nhiều phương pháp:** dùng mô hình học máy để nhận biết, quy tắc nghiệp vụ để giới hạn hành động và thuật toán tìm kiếm để lập kế hoạch.

Ví dụ, một hệ thống lập lịch có thể dùng thuật toán tìm kiếm để sắp xếp các hoạt động theo những ràng buộc đã biết, mà không cần học từ hàng triệu lịch cũ. Ngược lại, một bộ nhận diện hình ảnh hiện đại thường dùng học máy.

**Lưu ý:** không phải mọi câu lệnh `if`, mọi phép tính hay mọi chương trình tự động đều là AI. Thuật ngữ AI có nhiều cách định nghĩa trong nghiên cứu và thực tiễn; cần xem hệ thống thực sự giải quyết bài toán gì và dùng phương pháp nào.

### Học máy (Machine Learning — ML)

**Học máy** là một nhánh của AI tập trung vào việc thiết kế thuật toán có thể **học một quy luật hoặc một mô hình từ dữ liệu và kinh nghiệm**, thay vì được lập trình tường minh mọi quy tắc xử lý trường hợp cụ thể.

Xét bộ lọc thư rác:

- **Cách dựa trên quy tắc:** lập trình viên viết “nếu thư chứa cụm ‘nhận quà’ thì đánh dấu đáng ngờ”.
- **Cách học máy:** cung cấp nhiều thư đã gắn nhãn “rác” hoặc “hợp lệ”; thuật toán học cách kết hợp các đặc trưng để dự đoán nhãn của thư mới.

Mô hình học máy không nhất thiết phải là mạng nơ-ron. Cây quyết định, hồi quy logistic, Naive Bayes, k-means và mạng nơ-ron đều là ví dụ về những phương pháp học máy khác nhau.

### Khoa học dữ liệu (Data Science — DS)

**Khoa học dữ liệu** là lĩnh vực liên ngành sử dụng thống kê, toán học, lập trình, hiểu biết nghiệp vụ và quy trình làm việc với dữ liệu để **đặt câu hỏi, rút ra hiểu biết và hỗ trợ quyết định**.

Một nhà khoa học dữ liệu có thể:

- Đo tỷ lệ đơn hàng bị hủy theo tuần và tìm xu hướng.
- Kiểm tra chất lượng dữ liệu, phát hiện giá trị thiếu hoặc bản ghi trùng.
- Thiết kế thử nghiệm A/B để đánh giá tác động của một thay đổi.
- Xây dựng mô hình dự báo doanh số nếu dự báo là mục tiêu phù hợp.
- Diễn giải độ bất định và giới hạn của kết quả để người ra quyết định hiểu đúng.

Khoa học dữ liệu **có thể dùng ML nhưng không bắt buộc**. Một phân tích mô tả tốt bằng thống kê và truy vấn SQL vẫn là công việc khoa học dữ liệu dù không có mô hình AI.

## 2. Quan hệ giữa AI, ML, học sâu và khoa học dữ liệu

Có thể biểu diễn mối quan hệ chính như sau:

```mermaid
flowchart TD
    CS["Nền tảng khoa học máy tính"] --> AI["Trí tuệ nhân tạo (AI)"]
    AI --> SYM["Suy luận, tìm kiếm, lập kế hoạch"]
    AI --> ML["Học máy (ML)"]
    ML --> DL["Học sâu (Deep Learning)"]
    DS["Khoa học dữ liệu (DS)"] -. "dùng ML khi phù hợp" .-> ML
    DS -. "dựa trên" .-> ST["Thống kê và toán học"]
    DS -. "dựa trên" .-> DE["Xử lý và kỹ thuật dữ liệu"]
    DS -. "cần" .-> DOMAIN["Hiểu biết về lĩnh vực ứng dụng"]
```

Sơ đồ thể hiện **ML nằm trong phạm vi AI**, **học sâu là một nhóm phương pháp ML**, còn khoa học dữ liệu **giao thoa với ML** và nhiều ngành khác. Các mũi tên của DS cho biết quan hệ sử dụng, không có nghĩa mọi hoạt động DS là một loại AI.

| Câu hỏi | AI | ML | Khoa học dữ liệu |
| --- | --- | --- | --- |
| Mục tiêu thường gặp | Hệ thống thực hiện nhiệm vụ cần nhận biết, suy luận, quyết định hoặc tạo nội dung | Học quy luật từ dữ liệu để suy đoán hoặc hành động | Hiểu dữ liệu, đánh giá giả thuyết, cung cấp bằng chứng cho quyết định |
| Đầu vào | Tri thức, quy tắc, trạng thái, dữ liệu, mục tiêu | Tập dữ liệu, đặc trưng, nhãn hoặc tín hiệu phản hồi | Dữ liệu thô, câu hỏi nghiên cứu, bối cảnh nghiệp vụ |
| Đầu ra | Quyết định, kế hoạch, câu trả lời, nội dung, hành động | Mô hình và dự đoán/đặc trưng được học | Phân tích, biểu đồ, ước lượng, thử nghiệm, đôi khi là mô hình |
| Phương pháp tiêu biểu | Tìm kiếm, suy luận logic, ML, lập kế hoạch | Hồi quy, phân loại, gom cụm, học tăng cường, mạng nơ-ron | Thống kê, truy vấn, trực quan hóa, kiểm định, thử nghiệm, ML |
| Thành công đo bằng gì? | Hoàn thành nhiệm vụ, an toàn, độ đúng, chi phí và tác động | Khả năng tổng quát hóa trên dữ liệu mới, lỗi dự đoán, chi phí | Chất lượng kết luận, độ tin cậy, tính hữu ích với quyết định |

### Bốn nhận định cần phân biệt

1. **Có AI mà không cần ML:** bộ giải bài toán lập kế hoạch hoặc hệ chuyên gia dựa trên tri thức và cơ chế suy luận.
2. **Có ML trong AI:** mô hình nhận dạng chữ viết tay học từ ảnh gắn nhãn.
3. **Có khoa học dữ liệu mà không dùng ML:** ước lượng tỷ lệ lỗi, phân tích xu hướng hay kiểm định một giả thuyết.
4. **Có ML phục vụ khoa học dữ liệu:** dự báo nhu cầu, phân nhóm khách hàng hoặc tìm các yếu tố liên quan đến tỷ lệ rời bỏ dịch vụ.

Trong thực tế một dự án có thể thuộc nhiều nhóm cùng lúc. Tên gọi chỉ hữu ích khi đi kèm câu hỏi: **đội ngũ đang cố hiểu dữ liệu, học quy luật hay tạo ra một hệ thống có khả năng xử lý nhiệm vụ?**

## 3. Học máy khác việc lập trình quy tắc như thế nào?

Với lập trình truyền thống, người viết trực tiếp xác định quy tắc chuyển đầu vào thành đầu ra:

```text
DỮ LIỆU + QUY TẮC ĐƯỢC VIẾT SẴN
                   |
                   v
                 KẾT QUẢ
```

Ở học máy có một giai đoạn huấn luyện để tìm tham số hoặc cấu trúc mô hình từ các ví dụ:

```text
DỮ LIỆU HUẤN LUYỆN + THUẬT TOÁN HỌC
                     |
                     v
              MÔ HÌNH ĐÃ HỌC
                     |
       DỮ LIỆU MỚI  |
                \    v
                 DỰ ĐOÁN
```

Ví dụ quy tắc đơn giản:

```python
def filter_by_rule(message: str) -> str:
    text = message.lower()
    if "nhận quà" in text or "trúng thưởng" in text:
        return "nghi là thư rác"
    return "chưa phát hiện theo quy tắc"
```

Quy tắc này không tự thay đổi khi gặp những mẫu thư mới. Nó cũng có thể gắn nhầm thư hợp lệ có câu “cảm ơn vì đã nhận quà”. Đây là **minh họa về tự động hóa dựa trên quy tắc**; một quy tắc `if` đơn lẻ chưa đủ để gọi là hệ thống AI dựa trên tri thức.

Một thuật toán ML có thể học từ nhiều dấu hiệu đồng thời, nhưng không tự động tốt hơn quy tắc. Khi dữ liệu ít, câu trả lời có thể giải thích bằng quy tắc rõ ràng và chi phí thấp, cách dựa trên quy tắc đôi khi phù hợp hơn. Khi dữ liệu nhiều, mẫu phức tạp và thay đổi thường xuyên, ML có thể phát huy lợi thế.

Cả hai cách đều phải dùng **thuật toán**, **cấu trúc dữ liệu** và **logic chương trình**. Điểm phân biệt chính là cách các quy luật xử lý được hình thành.

## 4. Những kiểu bài toán thường gặp trong ML

| Kiểu học | Thông tin dùng khi học | Câu hỏi ví dụ | Đầu ra điển hình |
| --- | --- | --- | --- |
| **Có giám sát (supervised)** | Ví dụ có đầu vào và nhãn/giá trị đích | Thư này có phải thư rác? Ngày mai bán bao nhiêu sản phẩm? | Phân loại hoặc hồi quy |
| **Không giám sát (unsupervised)** | Ví dụ không có nhãn đích cần dự đoán | Dữ liệu có những nhóm hành vi nào? | Cụm, cấu trúc, biểu diễn |
| **Tự giám sát (self-supervised)** | Tín hiệu học được xây dựng từ chính dữ liệu | Học biểu diễn ngôn ngữ bằng dự đoán phần bị che hoặc token tiếp theo | Biểu diễn, mô hình nền tảng |
| **Tăng cường (reinforcement)** | Tương tác trạng thái–hành động–phần thưởng | Tác nhân nên làm gì để đạt mục tiêu theo thời gian? | Chính sách chọn hành động |

**Phân loại** dự đoán một nhãn rời rạc, chẳng hạn “rác/hợp lệ”. **Hồi quy** dự đoán một giá trị số, chẳng hạn số đơn hàng. **Gom cụm** cố gắng phát hiện cấu trúc tương đồng mà không có sẵn nhãn đích.

**Học sâu (Deep Learning)** sử dụng mạng nơ-ron nhiều tầng để học những biểu diễn phức tạp. Các mô hình ngôn ngữ lớn thường dùng mạng Transformer và được huấn luyện trên lượng dữ liệu lớn. Chúng thuộc nhóm phương pháp ML, cụ thể là học sâu; việc tạo câu trả lời mạch lạc **không tự bảo đảm câu trả lời đúng sự thật**.

Cần phân biệt **kỹ thuật học** với **bài toán giải quyết**: mạng nơ-ron có thể được dùng trong học có giám sát lẫn tự giám sát, còn một bài toán phân loại có thể dùng nhiều thuật toán khác nhau.

## 5. Khoa học dữ liệu nhìn bài toán theo cách nào?

Giả sử một nền tảng học trực tuyến nhận thấy nhiều học viên ngừng sử dụng sau tuần đầu. Ba câu hỏi khác nhau dẫn đến ba hướng làm việc:

| Câu hỏi | Công việc phù hợp | Kết quả mong đợi |
| --- | --- | --- |
| “Tỷ lệ rời bỏ theo từng nhóm học viên là bao nhiêu?” | Truy vấn, làm sạch dữ liệu, thống kê mô tả, biểu đồ | Hiểu hiện trạng và nhóm cần chú ý |
| “Ai có khả năng ngừng học trong tuần tới?” | Mô hình ML được huấn luyện và đánh giá từ dữ liệu quá khứ | Xác suất hoặc điểm dự báo |
| “Khi nào nên gợi ý bài học, gửi thông báo hoặc chuyển cho cố vấn?” | Thiết kế hệ thống ra quyết định với quy tắc/AI, điều kiện an toàn và giám sát | Hành động cụ thể được kiểm soát |

Những câu hỏi trên liên quan, nhưng không thay thế nhau. Dự báo chính xác ai sẽ rời bỏ **chưa chứng minh** việc gửi thông báo sẽ ngăn họ rời bỏ. Muốn biết một biện pháp có tác động hay không, thường cần thiết kế thử nghiệm hoặc một phương pháp suy luận nhân quả có giả định được kiểm tra.

Một quy trình khoa học dữ liệu có thể gồm:

1. **Xác định câu hỏi:** cần giảm tỷ lệ rời bỏ, hiểu nguyên nhân hay dự báo để phân bổ nguồn lực?
2. **Xác định đơn vị quan sát:** mỗi hàng là học viên, phiên học hay bài tập? Định nghĩa “rời bỏ” trong khoảng thời gian nào?
3. **Thu thập và kiểm tra dữ liệu:** dữ liệu từ cơ sở dữ liệu, nhật ký hệ thống, khảo sát; xét quyền sử dụng, trường thiếu và sai lệch mẫu.
4. **Khám phá:** tính phân bố, xu hướng, độ lệch và phân nhóm; trực quan hóa số liệu.
5. **Chọn phương pháp:** thống kê mô tả, thử nghiệm, ML hoặc phối hợp; có thể không cần học máy.
6. **Đánh giá và diễn giải:** nêu độ bất định, giới hạn dữ liệu và khả năng áp dụng cho nhóm khác.
7. **Truyền đạt và theo dõi:** đưa kết quả đến người ra quyết định, đo thay đổi sau triển khai và kiểm tra giả định còn đúng hay không.

**Kỹ thuật dữ liệu (data engineering)** hỗ trợ các bước này bằng việc thiết kế luồng thu thập, lưu trữ, làm sạch và cung cấp dữ liệu đáng tin cậy. Đây là mối liên hệ thực tế với cơ sở dữ liệu, hệ điều hành, mạng và xử lý dữ liệu ở quy mô lớn.

## 6. Ví dụ xuyên suốt: một hệ thống xử lý thư rác

Ta có một dịch vụ email muốn giảm thư quảng cáo không mong muốn. Nhìn cùng một vấn đề từ ba góc độ:

### Góc nhìn khoa học dữ liệu

Người phân tích xác định câu hỏi: “Tỷ lệ thư rác trong tuần là bao nhiêu? Có thay đổi theo ngày hoặc nguồn gửi không?”. Họ thu thập dữ liệu theo chính sách quyền riêng tư, kiểm tra nhãn, loại bỏ dữ liệu lỗi, tính tỷ lệ và lập báo cáo.

Nếu có 1.000 thư được gắn nhãn và 120 thư là rác, tỷ lệ trong **tập thư đã gắn nhãn đó** là `120 / 1000 = 12%`. Chưa thể suy ra chính xác 12% của toàn bộ email nếu tập quan sát được chọn lệch hoặc nhãn thiếu chính xác.

### Góc nhìn học máy

Kỹ sư ML cần dự đoán nhãn cho thư mới. Họ chọn cách biểu diễn văn bản, thuật toán phân loại và dữ liệu huấn luyện có nhãn. Họ kiểm tra mô hình trên dữ liệu không dùng để học, xem mô hình bỏ sót thư rác hoặc chặn nhầm thư hợp lệ ở mức nào.

Mô hình chỉ đưa ra **dự đoán**. Quy tắc xử lý khi điểm rủi ro cao, cách người dùng khôi phục thư bị chặn và quản lý khiếu nại vẫn cần được thiết kế ở cấp hệ thống.

### Góc nhìn AI ứng dụng

Một hệ thống AI có thể phối hợp bộ phân loại ML, luật an toàn và giao diện người dùng để đưa thư vào hộp thư đến, thư mục rác hoặc yêu cầu xác nhận. Nó còn phải xét độ trễ, quyền riêng tư, tính ổn định, cách giải thích quyết định và cơ chế sửa sai.

Toàn bộ dịch vụ cần đến **khoa học máy tính**: cấu trúc dữ liệu để lưu thư, thuật toán để tìm kiếm và xử lý, cơ sở dữ liệu quản lý trạng thái, mạng để gửi/nhận email, cơ chế xác thực và kiểm thử phần mềm.

## 7. Ví dụ Python: từ dữ liệu gắn nhãn đến một bộ phân loại nhỏ

Ví dụ sau minh họa một phần của **học có giám sát**, sử dụng các câu tiếng Việt giả lập và thư viện `scikit-learn`. Nó không phải sản phẩm lọc thư rác thực tế và không nhằm đạt độ chính xác cao.

Trước hết, trong môi trường Python riêng của dự án, có thể cài thư viện bằng:

```bash
python -m pip install scikit-learn
```

Chương trình:

```python
from collections import Counter

from sklearn.feature_extraction.text import CountVectorizer
from sklearn.metrics import accuracy_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline

# Mỗi mẫu gồm (nội dung, nhãn). Đây là dữ liệu giả lập, rất nhỏ.
examples = [
    ("trúng thưởng nhận quà ngay", "spam"),
    ("nhận tiền thưởng miễn phí", "spam"),
    ("ưu đãi chỉ hôm nay", "spam"),
    ("mở liên kết để nhận quà", "spam"),
    ("xác nhận phần thưởng của bạn", "spam"),
    ("khuyến mãi rất lớn", "spam"),
    ("cơ hội nhận quà đặc biệt", "spam"),
    ("đăng ký trúng thưởng", "spam"),
    ("nhận ưu đãi đặc biệt", "spam"),
    ("nhận tiền ngay hôm nay", "spam"),
    ("họp nhóm chiều nay", "normal"),
    ("tài liệu buổi học đã gửi", "normal"),
    ("báo cáo tiến độ tuần này", "normal"),
    ("mời xem lịch học", "normal"),
    ("xác nhận lịch họp ngày mai", "normal"),
    ("chỉnh sửa bài tập môn học", "normal"),
    ("kiểm tra nội dung tài liệu", "normal"),
    ("bản cập nhật dự án mới", "normal"),
    ("gửi kết quả kiểm thử", "normal"),
    ("nhắc nộp bài đúng hạn", "normal"),
]

texts = [message for message, label in examples]
labels = [label for message, label in examples]

# Thống kê mô tả: một phần công việc khoa học dữ liệu.
print("Số mẫu theo nhãn:", Counter(labels))

# Tách dữ liệu trước khi học từ vựng và huấn luyện mô hình.
X_train, X_test, y_train, y_test = train_test_split(
    texts,
    labels,
    test_size=0.30,
    random_state=42,
    stratify=labels,
)

# Pipeline học từ vựng chỉ trên X_train rồi huấn luyện bộ phân loại.
model = Pipeline(
    [
        ("words", CountVectorizer()),
        ("classifier", MultinomialNB()),
    ]
)
model.fit(X_train, y_train)

predicted = model.predict(X_test)
print("Accuracy:", accuracy_score(y_test, predicted))
print(
    "Precision (spam):",
    precision_score(y_test, predicted, pos_label="spam", zero_division=0),
)
print(
    "Recall (spam):",
    recall_score(y_test, predicted, pos_label="spam", zero_division=0),
)

new_message = ["nhận phần thưởng hôm nay"]
print("Dự đoán cho thư mới:", model.predict(new_message)[0])
```

**Giải thích từng phần:**

- `Counter` chỉ đếm số mẫu theo nhãn, nhằm mô tả tập dữ liệu. Đây là thao tác dữ liệu; bản thân nó không phải ML.
- `train_test_split` tách dữ liệu dùng để học khỏi dữ liệu kiểm tra; `stratify` giữ gần tỷ lệ nhãn trong hai phần với tập mẫu này.
- `CountVectorizer` biến văn bản thành các đặc trưng đếm từ; đây là bước **biểu diễn thông tin** để thuật toán làm việc với số.
- `MultinomialNB` học xác suất có điều kiện từ đặc trưng và nhãn. Đó là phần ML.
- `Pipeline` bảo đảm bước học từ vựng được thực hiện trên tập huấn luyện trong `fit`, tránh để thông tin của tập kiểm tra lọt vào bước này.
- Các chỉ số sau cùng đánh giá dự đoán trên mẫu tách ra, không đo trực tiếp chất lượng của cả một hệ thống email thực tế.

Chỉ có 20 câu giả lập, 6 câu nằm trong tập kiểm tra nên chỉ số có thể dao động rất mạnh. Câu tiếng Việt thường cần xử lý từ/ngữ nghĩa tốt hơn việc đếm các chuỗi tách bằng dấu cách. Một dự án thực tế cần dữ liệu đa dạng và hợp pháp, tập đánh giá đủ lớn, kiểm tra theo thời gian, điều kiện vận hành và phân tích lỗi trước khi đưa ra quyết định tự động.

## 8. Phải đánh giá mô hình đúng câu hỏi

Giả sử một tập kiểm tra có 990 thư hợp lệ và 10 thư rác. Mô hình dự đoán **mọi thư đều hợp lệ** sẽ có độ chính xác tổng thể:

```text
Accuracy = số dự đoán đúng / tổng số mẫu
         = 990 / 1000 = 99%
```

Tuy vậy, mô hình ấy không phát hiện được **bất kỳ thư rác nào**. Vì thế chỉ nhìn `accuracy` là chưa đủ khi lớp dữ liệu mất cân bằng.

Với lớp dương là “thư rác”, ta có:

| Đại lượng | Ý nghĩa |
| --- | --- |
| `TP` — true positive | Thư rác được nhận diện là rác |
| `FP` — false positive | Thư hợp lệ bị nhận nhầm là rác |
| `FN` — false negative | Thư rác bị bỏ sót |
| `TN` — true negative | Thư hợp lệ được nhận diện đúng |

Các chỉ số thường dùng:

- **Precision:** `TP / (TP + FP)`. Trong các thư bị đánh dấu rác, tỷ lệ thực sự là rác là bao nhiêu?
- **Recall:** `TP / (TP + FN)`. Trong các thư rác thực sự, tìm thấy được bao nhiêu?
- **Accuracy:** `(TP + TN) / (TP + FP + FN + TN)`. Tỷ lệ dự đoán đúng trên toàn tập.

Khi mẫu số bằng 0, cần quy định cách xử lý thay vì tính phép chia không xác định. Trong ví dụ `scikit-learn`, tham số `zero_division=0` chọn trả về 0 cho trường hợp liên quan.

Tùy tác động của sai sót, hệ thống có thể ưu tiên precision hoặc recall khác nhau. Chặn nhầm email quan trọng có thể gây thiệt hại lớn; bỏ sót email rác cũng gây phiền toái hoặc rủi ro bảo mật. **Ngưỡng quyết định** nên được chọn theo mục tiêu và chi phí thực tế, không chỉ theo một con số duy nhất.

### Huấn luyện, xác thực và kiểm tra

- **Training set:** dùng để mô hình học tham số.
- **Validation set hoặc cross-validation:** dùng để lựa chọn thuật toán, đặc trưng, siêu tham số hoặc ngưỡng.
- **Test set:** dành cho đánh giá cuối cùng với cấu hình đã chọn.

Nếu điều chỉnh mô hình hết lần này đến lần khác dựa trên điểm của test set thì tập đó dần mất vai trò là phép đo độc lập. Với dữ liệu có thứ tự thời gian, thường phải tách theo thời gian phù hợp bài toán thay vì xáo ngẫu nhiên tất cả các hàng.

**Rò rỉ dữ liệu (data leakage)** xảy ra khi quá trình huấn luyện hoặc chọn mô hình dùng thông tin sẽ không tồn tại tại thời điểm dự đoán thật, ví dụ một cột kết quả tương lai hoặc bước tiền xử lý “học” từ toàn bộ tập trước khi chia dữ liệu. Nó có thể tạo điểm đánh giá quá tốt nhưng thất bại khi triển khai.

## 9. Từ mô hình đến hệ thống vận hành

Huấn luyện xong mô hình là một cột mốc, chưa phải toàn bộ sản phẩm. Một hệ thống áp dụng ML thường đi qua chu trình:

```mermaid
flowchart LR
    Q["Xác định bài toán"] --> D["Thu thập và kiểm tra dữ liệu"]
    D --> T["Huấn luyện và lựa chọn mô hình"]
    T --> E["Đánh giá độc lập"]
    E --> P["Triển khai trong ứng dụng"]
    P --> M["Theo dõi chất lượng và sai lệch"]
    M -. "dữ liệu/nhu cầu thay đổi" .-> Q
```

Một số khía cạnh kỹ thuật quan trọng:

**Nguồn dữ liệu và quyền riêng tư.** Dữ liệu có thể bị thiếu, sai nhãn, trùng lặp, chứa thông tin cá nhân hoặc chỉ đại diện cho một nhóm người. Thu thập dữ liệu cần đúng mục đích và cơ chế bảo vệ phù hợp.

**Độ lệch và công bằng.** Nếu dữ liệu huấn luyện không đại diện cho người dùng thực, mô hình có thể hoạt động tốt trên một nhóm nhưng kém trên nhóm khác. Kiểm tra kết quả trên các nhóm liên quan khi thích hợp và được phép, có cách phản hồi/sửa sai.

**Giải thích và trách nhiệm.** Khi hệ thống ảnh hưởng đến quyền lợi của con người, cần xác định ai chịu trách nhiệm, cách người dùng nhận biết và khiếu nại quyết định, và mức độ tham gia của con người.

**Hiệu năng và tài nguyên.** Mô hình phải đáp ứng giới hạn bộ nhớ, thời gian xử lý, băng thông và chi phí. Mô hình lớn không phải lúc nào cũng là giải pháp tốt nhất.

**Thay đổi sau triển khai.** Dữ liệu đầu vào hoặc quan hệ giữa dữ liệu và nhãn có thể đổi theo thời gian (data drift, concept drift). Cần theo dõi chất lượng với dữ liệu mới và đánh giá lại khi cần.

**Tính tái lập.** Nên theo dõi phiên bản dữ liệu, cấu hình tiền xử lý, mã nguồn, mô hình và cách đánh giá. Khi phát hiện lỗi, nhóm có thể tái hiện kết quả để sửa.

Những vấn đề này kết nối AI/ML với kiến thức về kiểm thử, độ tin cậy, cơ sở dữ liệu, mạng, bảo mật và quản lý phiên bản trong phát triển phần mềm.

## 10. Khoa học máy tính đóng vai trò gì trong ba lĩnh vực?

| Nền tảng khoa học máy tính | Liên hệ với AI, ML và DS |
| --- | --- |
| **Biểu diễn thông tin** | Chuyển chữ, ảnh, âm thanh hoặc sự kiện thành số, đặc trưng, tensor và các cấu trúc phù hợp |
| **Logic và thuật toán** | Suy luận dựa trên quy tắc; tìm kiếm; lựa chọn thuật toán học và thủ tục đánh giá |
| **Cấu trúc dữ liệu** | Quản lý mẫu huấn luyện, chỉ mục, cây, đồ thị, ma trận thưa và cấu trúc mô hình |
| **Độ phức tạp và tối ưu** | Phân tích chi phí huấn luyện, suy luận, lưu trữ và đánh đổi giữa tốc độ với chất lượng |
| **Hệ điều hành và phần cứng** | Sử dụng bộ nhớ, CPU/GPU, tiến trình và tài nguyên tính toán |
| **Mạng và hệ phân tán** | Thu thập dữ liệu, gọi dịch vụ suy luận, huấn luyện hoặc xử lý dữ liệu trên nhiều máy |
| **Cơ sở dữ liệu** | Lưu trữ, truy vấn, kiểm soát chất lượng và lịch sử của dữ liệu |
| **Kiểm thử, bảo mật, độ tin cậy** | Chống rò rỉ dữ liệu, kiểm tra lỗi, theo dõi drift và bảo vệ hệ thống khi hoạt động |

Ví dụ, để huấn luyện mô hình văn bản, trước hết phải quyết định **biểu diễn câu chữ** như thế nào. Trong chương trình Python, `CountVectorizer` chuyển chuỗi thành vectơ số; thuật toán phân loại hoạt động trên các vectơ đó. Đây là ví dụ trực tiếp cho thấy biểu diễn thông tin quyết định cách thuật toán có thể xử lý dữ liệu.

Khi số mẫu tăng từ vài chục lên hàng triệu, câu hỏi về **độ phức tạp thời gian và bộ nhớ** trở nên thiết thực. Cần chọn cấu trúc dữ liệu, phương pháp lấy mẫu, xử lý theo lô và hạ tầng phù hợp, đồng thời đánh giá xem phần tính toán tăng thêm có cải thiện kết quả đáng kể hay không.

## 11. Những nhầm lẫn thường gặp

**“AI luôn là học máy.”** Không đúng. AI bao gồm cả suy luận logic, tìm kiếm, lập kế hoạch và phương pháp kết hợp.

**“Mọi bài toán khoa học dữ liệu cần mạng nơ-ron.”** Không đúng. Nhiều câu hỏi được giải quyết tốt bằng thống kê mô tả, kiểm định, truy vấn hoặc mô hình đơn giản.

**“Mô hình học máy càng phức tạp càng chính xác.”** Không có bảo đảm. Chất lượng dữ liệu, cách đánh giá, độ phù hợp với bài toán và nguy cơ học thuộc dữ liệu huấn luyện đều quan trọng.

**“Hệ thống dự báo tốt nghĩa là đã biết nguyên nhân.”** Không đúng. Mô hình dự báo thường học mối liên hệ; khẳng định quan hệ nhân quả cần thiết kế nghiên cứu và giả định bổ sung.

**“Chatbot sinh văn bản là toàn bộ AI.”** Không đúng. AI tạo sinh là một nhóm ứng dụng nổi bật của ML/học sâu, còn AI có nhiều nhánh khác.

**“Một mô hình chạy được trên máy cá nhân là đã sẵn sàng triển khai.”** Không đúng. Cần kiểm thử, bảo vệ dữ liệu, đánh giá trên điều kiện thực, giám sát, xử lý lỗi và tính đến chi phí vận hành.

## 12. Chọn cách tiếp cận cho một bài toán thực tế

Trước khi chọn AI hoặc ML, hãy trả lời lần lượt:

1. **Cần biết điều gì hoặc cần hệ thống làm gì?** Mô tả hiện trạng, kiểm định giả thuyết, dự báo hay tự động quyết định?
2. **Có dữ liệu phù hợp không?** Dữ liệu có đáng tin, đủ đại diện, được phép sử dụng và gắn với mục tiêu không?
3. **Quy tắc đơn giản có giải quyết được không?** So sánh với cách làm thủ công hoặc mô hình nền (baseline) trước.
4. **Tiêu chí thành công là gì?** Xác định sai sót nào gây thiệt hại, cách đo trên dữ liệu mới và chi phí xử lý.
5. **Kết quả sẽ được dùng ra sao?** Báo cáo cho người xem, dự đoán hỗ trợ quyết định, hay hành động tự động có giới hạn?
6. **Ai kiểm soát và theo dõi?** Xác định cơ chế cập nhật dữ liệu, giám sát và khả năng người dùng sửa sai.

Một bài toán có thể bắt đầu bằng phân tích dữ liệu đơn giản, sau đó thêm mô hình ML khi thật sự có giá trị, và cuối cùng tích hợp mô hình trong ứng dụng AI hoặc hệ thống tự động. Cũng có những bài toán kết thúc ở bước phân tích vì câu trả lời đã đủ tốt.

## 13. Tự kiểm tra hiểu biết

**Câu 1.** Một trang báo cáo dùng SQL và biểu đồ để tìm tháng có tỷ lệ lỗi cao nhất. Đây có phải ML không?

*Gợi ý:* nếu chỉ tổng hợp và so sánh dữ liệu, đó là phân tích dữ liệu; chưa có bước học mô hình dự đoán.

**Câu 2.** Một hệ thống dùng tri thức về luật đi quân để tìm nước cờ hợp lệ, không huấn luyện từ các ván trước. Vì sao vẫn có thể liên quan đến AI?

*Gợi ý:* AI bao gồm biểu diễn tri thức, tìm kiếm và lập kế hoạch, không chỉ học máy.

**Câu 3.** Một mô hình được huấn luyện để dự đoán số người đăng ký học tuần tới. Vì sao cần một tập kiểm tra riêng?

*Gợi ý:* điểm số trên dữ liệu đã học không chứng minh khả năng dự đoán cho dữ liệu chưa thấy.

**Câu 4.** Một mô hình dự đoán học viên rời bỏ đạt chỉ số tốt. Có thể khẳng định gửi thông báo sẽ làm họ tiếp tục học không?

*Gợi ý:* dự đoán và suy luận tác động nhân quả là hai câu hỏi khác nhau.

**Bài thực hành.** Hãy chọn một ứng dụng gần gũi như thư viện, cửa hàng hoặc nền tảng học. Viết ra một câu hỏi khoa học dữ liệu, một nhiệm vụ ML có thể thử và một hành động mà hệ thống AI hoặc ứng dụng tự động có thể thực hiện. Nêu loại dữ liệu cần dùng, rủi ro nếu dự đoán sai và cách kiểm tra kết quả. Nếu dữ liệu quá ít, đề xuất một cách tiếp cận không cần ML để làm mốc so sánh.

## Kết luận

**AI** là lĩnh vực rộng hướng đến các hệ thống xử lý nhiệm vụ cần nhận biết, suy luận hoặc quyết định; **ML** là nhánh của AI học quy luật từ dữ liệu; **khoa học dữ liệu** là lĩnh vực liên ngành biến dữ liệu thành hiểu biết và bằng chứng cho quyết định, đôi khi sử dụng ML. Ba lĩnh vực gặp nhau khi chúng ta xây dựng những sản phẩm có dữ liệu, mô hình và hành động, nhưng vẫn có mục tiêu và cách đánh giá riêng. Hiểu các ranh giới ấy giúp chọn công cụ phù hợp, tránh kỳ vọng quá mức vào AI và vận dụng đúng nền tảng khoa học máy tính trong những bài toán thực tế.
