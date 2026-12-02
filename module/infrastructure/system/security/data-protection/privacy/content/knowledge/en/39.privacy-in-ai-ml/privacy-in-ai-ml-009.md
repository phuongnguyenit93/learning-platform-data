# Giảm dữ liệu và ẩn danh cho huấn luyện

## 1. Vì sao dữ liệu huấn luyện cần được giảm thiểu và bảo vệ danh tính?

Một nhóm phát triển mô hình gợi ý học tập muốn huấn luyện AI bằng toàn bộ lịch sử hoạt động của học sinh: tên, email phụ huynh, ngày sinh, địa chỉ IP, câu trả lời bài tập, nội dung trò chuyện với trợ giảng và lịch sử thanh toán. Nhóm cho rằng càng nhiều dữ liệu thì mô hình càng chính xác, rồi thay tên học sinh bằng một mã ngẫu nhiên. Tuy nhiên, mã đó vẫn có thể nối lại với tài khoản gốc; nội dung câu trả lời có thể tiết lộ danh tính; bản ghi hiếm có thể nhận diện một học sinh; và mô hình có thể ghi nhớ hoặc tiết lộ một phần dữ liệu huấn luyện.

**Giảm dữ liệu và ẩn danh cho huấn luyện** là tập hợp các quyết định và biện pháp nhằm chỉ đưa vào quy trình ML/AI những dữ liệu cần thiết cho mục đích đã xác định, đồng thời giảm khả năng nhận diện hoặc suy luận về cá nhân từ dữ liệu, bản sao, đặc trưng và kết quả mô hình. Công việc này diễn ra từ thu thập, chọn tập dữ liệu, gán nhãn, tiền xử lý, huấn luyện, đánh giá, triển khai đến lưu giữ và xóa.

Bài học thuộc chương **Privacy trong Machine Learning và AI** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Module hướng tới bảo vệ dữ liệu cá nhân xuyên suốt vòng đời: xác định mục đích, giảm thu thập, minh bạch, thực hiện quyền của chủ thể, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

Sau bài học, người học có thể:

1. Phân biệt **ẩn danh (anonymization)**, **giả danh (pseudonymization)**, **loại bỏ định danh** và **giảm dữ liệu**.
2. Xác định các trường, bản ghi, nhãn, nội dung tự do, đặc trưng và metadata không cần cho mục đích huấn luyện.
3. Đánh giá nguy cơ tái nhận diện, liên kết dữ liệu và rò rỉ từ mô hình.
4. Chọn biện pháp phù hợp như tổng hợp, masking, generalization, k-anonymity, differential privacy hoặc dữ liệu tổng hợp.
5. Thiết kế pipeline, quyền truy cập, retention, kiểm thử và quản trị để dữ liệu không bị sao chép hoặc đưa trở lại mô hình ngoài phạm vi.

> **Lưu ý:** Không có kỹ thuật đơn lẻ nào tự động làm mọi dữ liệu trở thành vô danh. Mức độ nhận diện phụ thuộc dữ liệu còn lại, dữ liệu phụ trợ có thể tiếp cận, nhóm người có khả năng liên kết, công nghệ và bối cảnh sử dụng. Phân loại pháp lý, căn cứ xử lý và yêu cầu đối với dữ liệu trẻ em hoặc dữ liệu nhạy cảm phải được xác định theo quy định hiện hành áp dụng cho hoạt động cụ thể.

## 2. Giảm dữ liệu là quyết định về mục đích trước khi chọn thuật toán

Nguyên tắc **data minimization** yêu cầu xem xét liệu mỗi trường dữ liệu có cần thiết, phù hợp và tương xứng với mục đích xử lý hay không. Trong ML, “đưa hết vào để mô hình tự học” không phải là lý do đủ để thu thập hoặc giữ mọi dữ liệu.

Trước khi chọn thuật toán ẩn danh, cần trả lời:

- Mô hình giải quyết nhiệm vụ nào? Dự đoán kết quả, phân loại tài liệu, gợi ý nội dung hay phát hiện gian lận?
- Ai là đối tượng hưởng lợi và ai có thể chịu tác động từ dự đoán?
- Dữ liệu nào thật sự cần để đạt chất lượng tối thiểu chấp nhận được?
- Có thể dùng dữ liệu tổng hợp, thống kê hoặc tín hiệu ít chi tiết hơn không?
- Có cần định danh trực tiếp trong tập huấn luyện không, hay chỉ cần liên kết nội bộ tạm thời ở giai đoạn tạo nhãn?
- Có thể huấn luyện tại nơi dữ liệu đang lưu để tránh xuất dữ liệu sang một kho mới không?
- Khi mục đích kết thúc hoặc chủ thể thực hiện quyền hợp lệ, dữ liệu và bản sao mô hình được xử lý ra sao?

### 2.1. Bắt đầu bằng bảng mục đích – trường dữ liệu

Ví dụ với mô hình gợi ý bài học:

| Trường dữ liệu | Mục đích dự kiến | Có thể cần? | Phương án giảm thiểu cần xem xét |
|---|---|---|---|
| Mã học sinh | Liên kết sự kiện trong thời gian tạo tập dữ liệu | Có thể cần tạm thời | Dùng mã nội bộ giới hạn phạm vi; tách bảng ánh xạ |
| Họ tên | Hiển thị giao diện | Không cần cho mô hình gợi ý | Loại bỏ trước khi tạo tập huấn luyện |
| Email phụ huynh | Liên hệ | Không cần cho dự đoán bài học | Loại bỏ; không dùng làm feature |
| Ngày sinh đầy đủ | Tính tuổi | Có thể không cần độ chính xác ngày | Chuyển thành nhóm tuổi phù hợp hoặc thuộc tính đủ điều kiện |
| Lớp/khối | Chọn nội dung phù hợp | Có thể cần | Dùng cấp học hoặc nhóm rộng nếu đủ chính xác |
| Thời gian làm bài | Ước lượng mức độ khó | Có thể cần | Làm tròn theo khoảng, bỏ timestamp chính xác |
| Câu trả lời tự do | Hiểu lỗi học tập | Chỉ khi tác vụ cần nội dung | Loại PII, kiểm tra nội dung nhạy cảm và giảm đoạn văn |
| Địa chỉ IP/ID thiết bị | Phân tích kỹ thuật hoặc chống gian lận | Không mặc nhiên cần cho gợi ý | Tách sang hệ thống bảo mật, rút ngắn thời hạn, loại khỏi feature |
| Thanh toán | Quản lý giao dịch | Không cần cho gợi ý học tập | Loại hoàn toàn khỏi pipeline |

Mỗi trường phải có **lý do sử dụng, owner, mức nhạy cảm, nguồn, thời hạn và quyết định**. Trường chưa chứng minh được tính cần thiết nên bị loại khỏi tập huấn luyện mặc định hoặc chuyển sang trạng thái chờ đánh giá.

### 2.2. Tối thiểu hóa theo từng giai đoạn

| Giai đoạn ML | Cơ hội giảm dữ liệu |
|---|---|
| Thu thập | Chỉ thu trường phục vụ mục đích đã thông báo; không thu “phòng khi cần” |
| Ingestion | Chặn trường không được phép; lọc dữ liệu sai mục đích từ nguồn |
| Làm sạch | Loại định danh trực tiếp, bí mật, dữ liệu không hợp lệ và bản ghi dư |
| Gán nhãn | Dùng ID tác vụ ngắn hạn; ẩn danh người gán nhãn và người trong dữ liệu khi có thể |
| Feature engineering | Tổng hợp, generalize, làm tròn, bỏ timestamp hoặc tín hiệu hiếm không cần thiết |
| Training | Giới hạn cột, tập dữ liệu, người truy cập và môi trường huấn luyện |
| Evaluation | Dùng tập đánh giá riêng, kiểm soát nội dung mẫu và dữ liệu nhạy cảm |
| Serving | Chỉ giữ input/output cần thiết; không ghi prompt và response bản rõ không cần thiết |
| Monitoring | Thu metadata vận hành thay vì lưu toàn bộ nội dung người dùng |
| Retention/disposal | Xác định thời hạn cho raw, transformed, feature, checkpoint, model artifact và log |

**Giảm dữ liệu càng sớm càng tốt** thường giúp giảm số bản sao phải bảo vệ. Nếu chờ đến khi dữ liệu đã được gửi sang hàng loạt notebook, kho phân tích và nhà cung cấp rồi mới xóa định danh, việc truy vết và xử lý bản sao sẽ khó hơn đáng kể.

## 3. Phân biệt các kỹ thuật bảo vệ danh tính

Các thuật ngữ có liên quan nhưng không thay thế nhau:

| Kỹ thuật | Cách hoạt động | Có thể liên kết lại không? | Lưu ý |
|---|---|---|---|
| **Loại bỏ định danh (identifier removal)** | Xóa tên, email, số giấy tờ hoặc định danh trực tiếp | Có thể, qua thuộc tính còn lại hoặc dữ liệu phụ | Là một bước, không tự bảo đảm ẩn danh |
| **Giả danh (pseudonymization)** | Thay định danh bằng mã; bảng ánh xạ/khóa được lưu riêng | Có, nếu còn bảng ánh xạ hoặc cách liên kết | Vẫn cần quản trị như dữ liệu cá nhân theo khuôn khổ áp dụng |
| **Masking** | Che một phần giá trị, ví dụ chỉ hiển thị 4 số cuối | Thường có thể, nhất là khi kết hợp dữ liệu khác | Phù hợp giảm hiển thị; không tự bảo vệ tập huấn luyện |
| **Generalization** | Làm giảm độ chi tiết, ví dụ tuổi chính xác thành nhóm tuổi | Có thể, tùy kích thước nhóm và dữ liệu phụ | Giữ utility nhưng giảm khả năng phân biệt |
| **Aggregation** | Tổng hợp nhiều bản ghi thành số liệu nhóm | Thường giảm liên kết từng người, nhưng nhóm nhỏ có thể lộ thông tin | Cần ngưỡng nhóm, kiểm soát truy vấn và suy luận |
| **Anonymization** | Biến đổi dữ liệu để cá nhân không còn nhận diện được trong bối cảnh hợp lý | Mục tiêu là không thể nhận diện hợp lý, nhưng phải đánh giá thực tế | Không phải chỉ xóa tên; phải xét khả năng liên kết và tái nhận diện |
| **Differential privacy (DP)** | Thêm nhiễu có kiểm soát và giới hạn ảnh hưởng của một cá nhân tới đầu ra | Không dựa vào việc giữ bảng ánh xạ; vẫn cần quản lý dữ liệu đầu vào | Bảo đảm theo tham số, cơ chế và mô hình đe dọa cụ thể |
| **Dữ liệu tổng hợp (synthetic data)** | Tạo bản ghi nhân tạo dựa trên phân phối/mô hình | Có thể rò nếu mô hình ghi nhớ hoặc sinh mẫu gần bản gốc | Phải đánh giá khả năng tái nhận diện và membership inference |

### 3.1. Giả danh không phải ẩn danh

Ví dụ thay email \`an.nguyen@example.test\` bằng \`learner_00418\`. Nếu tổ chức giữ bảng:

~~~text
learner_00418 -> account_ref_812 -> an.nguyen@example.test
~~~

thì dữ liệu vẫn có thể được liên kết về một người. Ngay cả khi bảng ánh xạ được lưu riêng, một nhóm có quyền truy cập bảng đó hoặc có thể nối các trường khác vẫn có khả năng tái nhận diện. Vì vậy, giả danh là một biện pháp giảm rủi ro và tách định danh, **không tự biến dữ liệu thành dữ liệu vô danh**.

### 3.2. Anonymization phải xét bối cảnh

Một bảng không có tên nhưng chứa **ngày sinh chính xác, mã bưu chính, trường học và thời điểm sự kiện** có thể được nối với thông tin công khai hoặc dataset khác. Để đánh giá mức ẩn danh, cần xét:

- Dữ liệu nào còn lại và có thể phân biệt một cá nhân?
- Có dataset phụ trợ nào bên nhận hoặc người khác có thể tiếp cận hợp lý?
- Ai có động cơ, năng lực và tài nguyên để liên kết?
- Số lượng cá nhân trong các nhóm hiếm là bao nhiêu?
- Có thuộc tính nhạy cảm nào có thể suy ra từ các nhóm hoặc tổ hợp dữ liệu?
- Có thể lặp truy vấn, ghép nhiều lần xuất hoặc so sánh trước/sau để khôi phục dữ liệu không?

Không nên dùng tuyên bố “đã xóa PII” thay cho đánh giá rủi ro tái nhận diện có bằng chứng.

## 4. Mô hình đe dọa về tái nhận diện và rò rỉ từ ML

Tập dữ liệu huấn luyện có thể bị lộ theo nhiều cách, ngay cả khi không có cột tên hoặc email.

| Mối đe dọa | Mô tả | Ví dụ |
|---|---|---|
| **Linkage/re-identification** | Nối nhiều thuộc tính với nguồn dữ liệu khác | Ngày học, trường, nhóm tuổi hiếm trùng với bài đăng công khai |
| **Membership inference** | Suy đoán một cá nhân có nằm trong tập huấn luyện không | Kẻ tấn công thử xác định học sinh có tham gia dataset bệnh lý |
| **Model inversion** | Khôi phục đặc trưng hoặc thông tin đầu vào từ phản hồi mô hình | Truy vấn lặp để suy luận thuộc tính hồ sơ |
| **Training data extraction** | Khai thác nội dung mô hình ghi nhớ từ dữ liệu huấn luyện | Prompt để mô hình tiết lộ đoạn văn hoặc thông tin hiếm |
| **Attribute inference** | Suy ra thuộc tính nhạy cảm chưa được cung cấp trực tiếp | Dựa trên hành vi học để suy luận tình trạng sức khỏe hoặc hoàn cảnh gia đình |
| **Embedding linkage** | Nối vector/embedding với bản ghi hoặc nguồn khác | Embedding văn bản vẫn chứa dấu hiệu danh tính hoặc nội dung riêng tư |
| **Gradient leakage** | Khôi phục một phần dữ liệu từ gradient trong hệ thống huấn luyện phân tán | Gradient hoặc cập nhật mô hình bị chia sẻ không đúng phạm vi |
| **Synthetic data leakage** | Dữ liệu tổng hợp lặp lại hoặc gần giống bản ghi thật | Mẫu hiếm được mô hình sinh lại |
| **Prompt/log exposure** | Input, output hoặc prompt bị ghi trong log, APM hay hệ thống hỗ trợ | Nội dung người dùng dán số định danh vào chatbot |

Mô hình đe dọa phải xét **đầu vào, checkpoint, gradient, embedding, model artifact, API suy luận và log vận hành**. Chỉ bảo vệ raw dataset mà bỏ qua model artifact hoặc prompt log sẽ để lại nhiều điểm rò rỉ.

## 5. Pipeline giảm dữ liệu cho huấn luyện

~~~mermaid
flowchart TD
    A[Chốt mục đích và căn cứ xử lý] --> B[Lập danh mục trường và data inventory]
    B --> C[Kiểm tra quyền, nguồn và phạm vi]
    C --> D[Loại trường không cần thiết]
    D --> E[Giả danh / generalize / tổng hợp]
    E --> F[Kiểm tra chất lượng và nguy cơ tái nhận diện]
    F --> G{Đạt tiêu chí privacy và utility?}
    G -->|Không| H[Điều chỉnh giảm dữ liệu hoặc dừng pipeline]
    H --> E
    G -->|Có| I[Tách train / validation / test có kiểm soát]
    I --> J[Huấn luyện trong môi trường giới hạn]
    J --> K[Kiểm thử memorization, extraction và quyền truy cập]
    K --> L[Phê duyệt model artifact và kế hoạch retention]
    L --> M[Triển khai và giám sát đầu vào / đầu ra]
    M --> N[Rà soát, xử lý quyền chủ thể và xóa theo vòng đời]
~~~

Mỗi bước cần có **owner, bằng chứng và điều kiện dừng**. Nếu dữ liệu không rõ nguồn, không rõ mục đích hoặc có dấu hiệu chứa thông tin nhạy cảm ngoài phạm vi, không chuyển tiếp tự động sang bước huấn luyện.

### 5.1. Data contract cho tập huấn luyện

Một hợp đồng dữ liệu có thể ghi:

- Tên dataset và phiên bản.
- Mục đích mô hình, nhóm chủ thể và loại dữ liệu.
- Danh sách trường được phép, trường bị cấm và biến dẫn xuất.
- Nguồn, owner, căn cứ/quyền sử dụng và giới hạn bên nhận.
- Phương pháp giảm dữ liệu, giả danh/ẩn danh và mức kiểm tra.
- Quy tắc chia train/validation/test, retention và xóa.
- Người duyệt, bằng chứng kiểm tra và trigger phải đánh giá lại.

Data contract nên là **allowlist** cho pipeline. Khi schema nguồn thêm trường mới, pipeline cần dừng hoặc yêu cầu review thay vì âm thầm đưa cột mới vào training set.

## 6. Xử lý định danh và đặc trưng trực tiếp

### 6.1. Xóa, tách hoặc thay thế định danh

Các bước thực hành:

1. Phân loại các trường định danh trực tiếp: tên, email, số điện thoại, địa chỉ, số giấy tờ, ID tài khoản.
2. Phân biệt trường bắt buộc cho liên kết nghiệp vụ với trường chỉ tiện dụng cho phân tích.
3. Nếu cần liên kết giữa các sự kiện, dùng mã giả **theo mục đích và phạm vi**; tránh một ID toàn cục để nối mọi dịch vụ.
4. Giữ bảng ánh xạ trong kho tách biệt, có quyền hạn chế và thời hạn riêng nếu thật sự cần.
5. Loại bỏ hoặc xử lý các định danh nằm trong văn bản tự do, tệp đính kèm, tên file, metadata và log.
6. Kiểm tra dữ liệu dẫn xuất như embedding, feature vector, label và prompt có chứa hoặc suy ra danh tính không.

### 6.2. Ví dụ tiền xử lý bằng pandas

Đoạn mã minh họa dưới đây sử dụng **dữ liệu giả**, chỉ để thể hiện cách tạo một tập dữ liệu ứng viên giảm trường. Đây **không phải công cụ chứng nhận ẩn danh**; cần kiểm tra nội dung tự do, liên kết dữ liệu, trường hiếm, metadata và nguy cơ tái nhận diện sau khi chạy.

~~~python
import pandas as pd

# Dữ liệu tổng hợp minh họa; không nạp hồ sơ cá nhân thật trong ví dụ này.
raw = pd.DataFrame(
    [
        {
            "student_name": "Hoc sinh Demo A",
            "email": "learner-a@example.test",
            "student_id": "STU-001",
            "birth_date": "2012-04-12",
            "grade": 7,
            "lesson_views": 18,
            "correct_answers": 14,
            "free_text": "Em thấy bài này hơi khó.",
        },
        {
            "student_name": "Hoc sinh Demo B",
            "email": "learner-b@example.test",
            "student_id": "STU-002",
            "birth_date": "2011-09-03",
            "grade": 8,
            "lesson_views": 22,
            "correct_answers": 16,
            "free_text": "Em cần thêm ví dụ.",
        },
    ]
)

# Chỉ giữ trường được đánh giá là cần cho nhiệm vụ gợi ý bài học.
training = raw[
    ["grade", "lesson_views", "correct_answers"]
].copy()

# Không đưa tên, email, student_id, ngày sinh hoặc văn bản tự do vào mô hình.
# Các biến còn lại vẫn cần đánh giá khả năng liên kết và nhóm hiếm.
assert not {"student_name", "email", "student_id", "birth_date", "free_text"} \
    .intersection(training.columns)
~~~

Nếu mô hình cần nội dung câu trả lời tự do để nhận diện khó khăn, việc chỉ bỏ cột tên/email là chưa đủ. Nội dung có thể chứa tên, địa chỉ, sự kiện gia đình hoặc thông tin sức khỏe; cần phát hiện PII bằng kết hợp quy tắc, mô hình và rà soát mẫu có kiểm soát.

### 6.3. Mã giả danh phải có phạm vi

Nếu cần theo dõi tiến trình học trong một dự án, có thể tạo mã giả dùng riêng cho dataset đó thay vì gửi ID tài khoản toàn cục:

~~~text
project_subject_ref = HMAC(project_scoped_key, canonical_subject_ref)
~~~

HMAC giúp tạo mã ổn định trong phạm vi khóa; người có khóa và dữ liệu đầu vào vẫn có thể tính lại mã. Mã này không phải ẩn danh tuyệt đối. Cần quản lý khóa, giới hạn mục đích, bảo vệ ánh xạ và xem xét khả năng liên kết qua các dataset khác.

## 7. Giảm độ chi tiết của dữ liệu gián tiếp nhận diện

Sau khi xóa định danh trực tiếp, cần đánh giá **quasi-identifiers**: thuộc tính riêng lẻ không nhất thiết nhận diện người nhưng kết hợp có thể làm được.

Ví dụ: độ tuổi chính xác, trường học nhỏ, huyện, thời điểm truy cập, môn học hiếm, sự kiện đặc biệt và thời gian làm bài. Một nhóm học sinh có thể được nhận diện từ tổ hợp này dù không có tên.

### 7.1. Những cách generalization thường dùng

| Dữ liệu gốc | Biến đổi có thể cân nhắc | Rủi ro còn lại |
|---|---|---|
| Ngày sinh chính xác | Nhóm tuổi hoặc nhóm năm sinh rộng | Nhóm hiếm vẫn có thể liên kết nếu có thuộc tính khác |
| Thời gian đến từng giây | Giờ/ngày/tuần hoặc khoảng thời gian | Trật tự sự kiện vẫn có thể tiết lộ |
| Địa chỉ đầy đủ | Tỉnh/thành hoặc vùng rộng | Khu vực ít người vẫn dễ nhận diện |
| Trường/lớp cụ thể | Cấp học hoặc nhóm trường | Nhóm nhỏ có thể vẫn phân biệt |
| Số lượt xem chính xác | Khoảng lượt hoặc bucket | Dữ liệu nhiều chiều vẫn có thể nhận diện |
| Vị trí chính xác | Vùng địa lý rộng hoặc loại bỏ | Lịch trình di chuyển có thể tái nhận diện |
| Văn bản tự do | Chủ đề/từ khóa đã lọc hoặc embedding đã đánh giá | Nội dung hiếm và embedding có thể giữ thông tin cá nhân |

Generalization nên giữ đủ thông tin cần cho mục đích, nhưng không tạo nhóm quá nhỏ hoặc tổ hợp quá hiếm. Có thể đánh giá **utility loss** song song với nguy cơ tái nhận diện để chọn mức biến đổi phù hợp.

### 7.2. Loại bỏ bản ghi hiếm và xử lý outlier

Một bản ghi rất khác biệt có thể là dấu hiệu nhận diện: học sinh duy nhất tham gia một sự kiện, câu trả lời có trích dẫn hiếm, hoặc chuỗi hành vi chỉ một người tạo ra. Có thể cần gộp nhóm, làm mờ, loại outlier hoặc giới hạn truy cập. Tuy nhiên việc loại bản ghi cũng có thể làm dữ liệu thiên lệch; phải ghi nhận ảnh hưởng đến chất lượng và công bằng của mô hình.

## 8. k-anonymity và các giới hạn khi áp dụng cho dữ liệu huấn luyện

**k-anonymity** yêu cầu mỗi tổ hợp quasi-identifier trong dataset xuất hiện ở ít nhất \(k\) bản ghi, theo định nghĩa và phép biến đổi đã chọn. Ví dụ nếu \(k=5\), một nhóm theo tuổi, khu vực và cấp học phải có ít nhất năm bản ghi.

| Tổ hợp quasi-identifier | Số bản ghi | Khi \(k=5\) |
|---|---:|---|
| Nhóm tuổi 12–13, vùng A, cấp 7 | 8 | Đạt điều kiện nhóm |
| Nhóm tuổi 12–13, vùng B, cấp 7 | 5 | Đạt điều kiện nhóm |
| Nhóm tuổi 14–15, vùng C, cấp 9 | 2 | Không đạt; cần generalize/gộp/loại theo đánh giá |

**k-anonymity không bảo đảm mọi bản ghi đều an toàn.** Nếu cả năm người trong nhóm đều có cùng thuộc tính nhạy cảm, đối tượng có thể suy ra thuộc tính của một người dù không biết chính xác bản ghi nào. Mô hình cũng có thể học từ phân phối thuộc tính nhạy cảm hoặc liên kết với dữ liệu bên ngoài.

### 8.1. l-diversity và t-closeness

- **l-diversity** cố gắng bảo đảm mỗi nhóm tương đương có đủ đa dạng giá trị của thuộc tính nhạy cảm. Cần định nghĩa cách đo đa dạng và xem xét các biến thể phù hợp.
- **t-closeness** xem phân phối thuộc tính nhạy cảm trong mỗi nhóm gần với phân phối tổng thể trong ngưỡng \(t\) nào đó theo một khoảng cách được chọn.

Các kỹ thuật này giúp phân tích rủi ro của bảng dữ liệu dạng cấu trúc, nhưng không tự giải quyết mọi nguy cơ từ dữ liệu văn bản, embedding, liên kết giữa nhiều lần xuất, model memorization hoặc người có nhiều nguồn phụ trợ. Không dùng một giá trị \(k\), \(l\) hoặc \(t\) chung cho mọi dataset mà không xét bối cảnh.

## 9. Differential privacy trong dữ liệu và huấn luyện

**Differential privacy (DP)** cung cấp một định nghĩa toán học về việc đầu ra của cơ chế thay đổi thế nào khi một cá nhân tham gia hoặc không tham gia tập dữ liệu, theo một khái niệm lân cận và tham số được chọn. Nó thường được biểu diễn bằng \((\varepsilon,\delta)\)-DP. Mức bảo vệ phụ thuộc **epsilon, delta, định nghĩa đơn vị bảo vệ, cơ chế, số lần truy vấn và ngân sách riêng tư**.

### 9.1. DP cho thống kê và truy vấn dữ liệu

Khi công bố số liệu tổng hợp như số học sinh hoàn thành bài, thay vì trả số đếm chính xác cho nhóm rất nhỏ, cơ chế DP có thể thêm nhiễu được hiệu chuẩn. Một bảng có nhiều phân nhóm và truy vấn lặp lại cần **composition/accounting**; mỗi báo cáo đều tiêu tốn ngân sách riêng tư.

### 9.2. Differentially private training

Trong học sâu, một phương pháp thường gặp là **DP-SGD**:

1. Tính gradient theo từng đơn vị bảo vệ (ví dụ mỗi cá nhân, không nhất thiết mỗi bản ghi).
2. Clip norm gradient để giới hạn ảnh hưởng của một đơn vị.
3. Thêm nhiễu được hiệu chuẩn trước khi cập nhật mô hình.
4. Dùng privacy accountant để theo dõi mức tiêu hao ngân sách theo số bước, sampling và các giả định khác.

Điều quan trọng là xác định đơn vị bảo vệ. Nếu một học sinh có nhiều hàng, clip theo từng hàng có thể không giới hạn tổng ảnh hưởng của học sinh như mong muốn; có thể cần **privacy theo cấp cá nhân** (user-level DP) nếu mục tiêu là bảo vệ mỗi người.

### 9.3. Chọn tham số không theo cảm tính

Không nên viết “epsilon càng nhỏ luôn tốt và hoàn toàn an toàn” mà không xem utility, cơ chế và composition. Epsilon nhỏ hơn thường thể hiện bảo vệ mạnh hơn trong cùng định nghĩa và giả định, nhưng chi phí nhiễu có thể làm giảm chất lượng. Cần:

- Ghi rõ đơn vị bảo vệ, adjacency (add/remove hoặc replace) và giả định sampling.
- Lập ngân sách cho toàn bộ chuỗi huấn luyện, đánh giá và phát hành thống kê.
- Dùng privacy accountant đáng tin cậy, lưu phiên bản thư viện và cấu hình.
- Kiểm tra utility theo các nhóm có liên quan, không chỉ chỉ số trung bình.
- Kiểm soát nhiều lần thử hyperparameter và phát hành checkpoint; chúng cũng có thể làm tiêu hao ngân sách hoặc lộ tín hiệu.

DP không thay thế việc xác định mục đích, căn cứ xử lý, bảo vệ nguồn dữ liệu, kiểm soát truy cập hoặc retention. Nó là một biện pháp cho **rủi ro suy luận từ đầu ra**, trong phạm vi bảo đảm đã được chứng minh.

## 10. Dữ liệu tổng hợp và những nguy cơ còn lại

**Synthetic data** là dữ liệu được tạo nhân tạo để mô phỏng một số đặc điểm thống kê hoặc cấu trúc của dữ liệu nguồn. Nó có thể giảm nhu cầu chia sẻ hồ sơ thật, nhưng không tự động vô danh.

### 10.1. Các rủi ro cần kiểm tra

- Mô hình sinh ghi nhớ một bản ghi hiếm và tái tạo gần như nguyên vẹn.
- Một mẫu tổng hợp chứa tổ hợp quasi-identifier trùng với cá nhân thật.
- Membership inference cho biết một cá nhân có trong dataset huấn luyện mô hình sinh.
- Dữ liệu tổng hợp được tạo từ một tập nhỏ hoặc tập nhạy cảm, nên phân phối đầu ra vẫn tiết lộ.
- Người nhận có thể so sánh nhiều lần sinh mẫu để suy luận bản ghi nguồn.

### 10.2. Kiểm tra utility và privacy

| Góc kiểm tra | Câu hỏi |
|---|---|
| Phân phối | Các thống kê quan trọng có được giữ đủ cho mục đích không? |
| Mẫu hiếm | Mẫu hiếm có lặp lại quá sát hồ sơ nguồn không? |
| Membership inference | Có thể suy ra dữ liệu của một cá nhân thuộc tập huấn luyện không? |
| Nearest-neighbor similarity | Mẫu tổng hợp có quá gần bản ghi nguồn không? |
| Attribute disclosure | Có thể suy ra thuộc tính nhạy cảm từ tổ hợp dữ liệu không? |
| Nhóm nhỏ | Các nhóm trẻ em hoặc nhóm nhạy cảm có bị tái nhận diện không? |
| Data linkage | Có thể nối với nguồn ngoài hoặc lần phát hành khác không? |

Đánh giá phải được thiết kế theo threat model, không chỉ một điểm similarity hoặc một kiểm tra thống kê đơn lẻ. Nếu mục đích và mức rủi ro yêu cầu bảo đảm mạnh hơn, có thể cần dữ liệu tổng hợp kết hợp DP hoặc biện pháp khác; quyết định cần được đánh giá theo bối cảnh.

## 11. Văn bản tự do, nhãn, embedding và dữ liệu đa phương thức

Các pipeline ML thường bỏ sót dữ liệu cá nhân nằm ngoài những cột có tên rõ ràng:

- Văn bản tự do có thể nhắc tên, địa chỉ, bệnh lý, trường học hoặc hoàn cảnh gia đình.
- Nhãn do con người gán có thể chứa tên người, nhận xét riêng tư hoặc đánh giá nhạy cảm.
- Ảnh có thể chứa khuôn mặt, giấy tờ, biển số và metadata EXIF/geolocation.
- Âm thanh có thể chứa giọng nói, tên riêng và thông tin nền.
- Video có thể tiết lộ mặt, vị trí, người xung quanh hoặc bối cảnh gia đình.
- Embedding có thể giữ tín hiệu về nội dung gốc hoặc hỗ trợ liên kết với nguồn khác.
- Prompt, conversation history, tool call và feedback có thể chứa dữ liệu người dùng.

### 11.1. Chiến lược xử lý

1. Phân loại theo **nội dung và ngữ cảnh**, không chỉ tên cột.
2. Dùng bộ phát hiện PII phù hợp ngôn ngữ và miền nghiệp vụ; đánh giá false negative bằng mẫu an toàn.
3. Xử lý nội dung trước khi đưa vào tập training: redact, generalize, loại bản ghi hoặc chuyển thành nhãn/đặc trưng giảm dữ liệu khi đáp ứng mục đích.
4. Kiểm tra riêng metadata, tên file, comment, EXIF, caption và annotation.
5. Đánh giá embedding và vector store như dữ liệu có thể chứa hoặc liên kết thông tin cá nhân.
6. Kiểm tra output mô hình có thể lặp lại nội dung hiếm hoặc dữ liệu nhạy cảm không.

**Redaction không phải phép màu.** Thay tên bằng \`[PERSON]\` có thể bỏ sót địa chỉ, tên trường ít gặp, mã học sinh hoặc một câu chuyện đủ đặc trưng để nhận diện. Cần rà soát tổ hợp dữ kiện và đánh giá rủi ro ở cấp ngữ nghĩa.

## 12. Chia tập dữ liệu, huấn luyện và đánh giá không làm lộ danh tính

Việc tách train/validation/test cần tránh tạo bản sao và đường liên kết không cần thiết.

| Thành phần | Yêu cầu bảo vệ |
|---|---|
| Raw zone | Quyền đọc hạn chế; chỉ giữ dữ liệu nguồn theo mục đích và thời hạn |
| Curated zone | Chỉ có trường đã được duyệt; có lineage từ nguồn và phiên bản biến đổi |
| Training set | Tách ID theo dự án; giới hạn quyền truy cập và xuất |
| Validation/test | Không dùng lại bản dữ liệu chứa định danh không cần thiết; tránh rò rỉ giữa các tập |
| Feature store | Owner, purpose, TTL và quyền đọc theo feature; không chứa ID thừa |
| Checkpoint/model artifact | Xem xét rủi ro ghi nhớ, quyền truy cập, retention và chia sẻ |
| Experiment tracking | Không ghi sample bản rõ, prompt hoặc credential vào log mặc định |
| Inference logs | Lưu metadata cần thiết; lọc request/response và nội dung nhạy cảm |

Nếu cùng một cá nhân xuất hiện ở train và test, việc đánh giá có thể phản ánh ghi nhớ chứ không phải khả năng tổng quát hóa. Nếu mục đích đánh giá cần chia theo cá nhân, phải tách theo **subject-level** phù hợp và bảo vệ mapping. Không dùng ID chung giữa nhiều dataset nếu không cần liên kết.

## 13. Kiểm thử privacy trước khi chấp thuận dataset/model

Một bộ kiểm tra có thể tổ chức theo các lớp:

| Lớp | Kiểm thử | Kết quả mong đợi |
|---|---|---|
| Schema/data contract | Trường mới ngoài allowlist | Pipeline chặn hoặc yêu cầu review |
| Direct identifiers | Quét tên, email, số điện thoại, số giấy tờ | Không có định danh ngoài ngoại lệ được duyệt |
| Quasi-identifiers | Tổ hợp trường, nhóm nhỏ và outlier | Rủi ro liên kết được đánh giá và giảm |
| Free text/media | PII, nội dung nhạy cảm, metadata | Có xử lý và mẫu rà soát phù hợp |
| Lineage | Nguồn, bản sao, bên nhận và retention | Mỗi artifact có nguồn và owner |
| Access control | Người không thuộc dự án/tenant | Không truy cập hoặc export ngoài quyền |
| Memorization/extraction | Prompt và truy vấn thử trong môi trường an toàn | Không tiết lộ dữ liệu nhạy cảm/record hiếm ngoài tiêu chí |
| Membership inference | Kiểm thử theo threat model phù hợp | Mức rủi ro được đo và xử lý |
| DP accounting | Cấu hình sampling, clipping, noise, budget | Tham số và accountant có thể kiểm chứng |
| Deletion | Yêu cầu xóa test subject và kiểm tra bản sao | Xử lý đúng nơi, trạng thái và ngoại lệ |

### 13.1. Ví dụ checklist trước khi huấn luyện

~~~text
Dataset: learner-recommendation-v4
Purpose: recommend next lesson to improve learning progression
Approved fields: grade_band, lesson_category, completion_bucket, error_category
Removed fields: name, email, guardian_contact, national_id, payment_data
Pseudonymous key: project-scoped reference; mapping stored separately
Free-text: excluded from this training run
Rare-group review: completed with documented thresholds
Retention: raw and transformed datasets have separate expiry rules
Access: training service account only; export disabled by default
Privacy tests: schema, linkage, extraction and deletion checks recorded
Approval: privacy owner and model owner sign-off required
~~~

Đây là mẫu checklist giả định, không phải chứng nhận dataset đã ẩn danh. Dữ liệu còn lại vẫn cần đánh giá nguy cơ và căn cứ xử lý.

## 14. Quản lý dữ liệu, checkpoint và model artifact theo vòng đời

Giảm dữ liệu cho training không dừng ở lúc tạo CSV. Cần inventory các thành phần:

- Raw records, snapshot và bản ingest.
- Dataset đã làm sạch, dataset giả danh và dataset được biến đổi.
- Feature store, vector store, cache, sample và dữ liệu gán nhãn.
- Training checkpoint, optimizer state, gradient, model weight và adapter/LoRA.
- Synthetic dataset, evaluation output và experiment log.
- Prompt log, inference log, feedback, human review và dữ liệu telemetry.
- Bản sao tại nhà cung cấp, workspace và backup.

### 14.1. Retention và deletion

| Tài sản | Câu hỏi retention/xóa |
|---|---|
| Raw data | Mục đích còn cần không? Có thể xóa sau khi tạo tập biến đổi được duyệt không? |
| Curated/training set | Khi nào hết nhu cầu huấn luyện, tái huấn luyện hoặc kiểm toán? |
| Feature/embedding | Có thể liên kết lại cá nhân không? Có quy trình xóa và tái tạo index không? |
| Checkpoint/model | Có chứa hoặc ghi nhớ dữ liệu cá nhân? Có thể cần retraining/unlearning theo nghĩa vụ và rủi ro không? |
| Experiment logs | Có lưu sample, prompt, đường dẫn hoặc ID cá nhân không? |
| Vendor copies | Nhà cung cấp có retention, subprocessor và deletion evidence ra sao? |
| Backup | Dữ liệu đã xóa có tái xuất hiện sau restore không? |

Một yêu cầu xóa dữ liệu nguồn **không tự động xóa tác động của dữ liệu trong mô hình**. Cần đánh giá khả năng nhận diện, nghĩa vụ pháp lý, kỹ thuật machine unlearning hoặc retraining, và rủi ro còn lại. Không tuyên bố “đã xóa khỏi mô hình” chỉ vì xóa một hàng trong DB.

### 14.2. Bảo vệ model artifact

Checkpoint và weight có thể bị sao chép, tải xuống hoặc dùng để suy luận. Áp dụng phân quyền, mã hóa, kiểm soát chia sẻ, logging metadata, hạn chế export và đánh giá trước khi cung cấp cho bên ngoài. Nếu mô hình được huấn luyện với dữ liệu giả danh, artifact vẫn có thể cần bảo vệ như tài sản có khả năng chứa thông tin cá nhân.

## 15. Chia sẻ dữ liệu huấn luyện với nhà cung cấp và đối tác

Trước khi gửi dataset hoặc model tới bên xử lý:

1. Xác định **bên nhận, vai trò và mục đích** trong hợp đồng/đánh giá.
2. Xác minh bên nhận có cần dữ liệu thô, giả danh, tổng hợp hay chỉ kết quả suy luận.
3. Giảm trường, quy mô, thời gian và quyền truy cập; không dùng một bản dataset toàn cục cho nhiều dự án.
4. Xác định dữ liệu có được dùng cải thiện sản phẩm hoặc huấn luyện mô hình riêng của nhà cung cấp không.
5. Xác định vị trí, bên xử lý phụ, retention, backup, xóa và hỗ trợ quyền của chủ thể.
6. Kiểm tra kênh chuyển, quản lý khóa, audit, download và nguy cơ bản sao phát sinh.
7. Quy định cách xử lý dataset, checkpoint, output và bản sao sau khi kết thúc hợp đồng.

Một hợp đồng ghi “không sử dụng dữ liệu khách hàng để huấn luyện” cần được đối chiếu với cấu hình tenant, chế độ sản phẩm, API, log và hành vi của dịch vụ trong phạm vi có thể xác minh. Chứng chỉ bảo mật hoặc chính sách công khai không thay thế việc rà soát đúng sản phẩm và gói dịch vụ đang dùng.

## 16. Tác động đặc biệt khi huấn luyện với dữ liệu trẻ em hoặc nhạy cảm

Khi dữ liệu liên quan trẻ em, sức khỏe, tài chính, định danh chính thức hoặc thông tin về hoàn cảnh gia đình, hậu quả của tái nhận diện hoặc suy luận có thể nghiêm trọng và kéo dài.

Các biện pháp cần cân nhắc:

- Chỉ định danh nhóm tuổi hoặc giai đoạn học khi mục đích không cần ngày sinh chính xác.
- Không ghép thông tin liên hệ người giám hộ vào feature chỉ để tiện đối chiếu.
- Đánh giá nguy cơ mô hình suy luận đặc điểm nhạy cảm từ hành vi học tập.
- Loại bản ghi hiếm, câu chuyện đặc trưng hoặc nội dung trao đổi riêng tư ngoài mục đích.
- Giới hạn người gán nhãn, reviewer và developer có quyền xem dữ liệu bản rõ.
- Đánh giá tác động quyền riêng tư (PIA/DPIA hoặc cơ chế tương ứng) khi hoạt động có thể tạo rủi ro cao theo quy định áp dụng.
- Thông tin minh bạch phù hợp đối tượng và thiết kế cách thực hiện quyền thông qua người đại diện khi luật áp dụng yêu cầu.
- Rà soát cách xóa, retraining và xử lý bản sao khi dữ liệu không còn được phép sử dụng.

Không giả định mọi dữ liệu trẻ em đều xử lý theo một tuổi đồng ý hoặc một quy tắc người giám hộ chung cho mọi khu vực. Cần xác định đúng quy định, sản phẩm và quan hệ đại diện.

## 17. Đo lường hiệu quả: privacy và utility cùng lúc

Nếu chỉ đo độ chính xác mô hình, nhóm có thể giữ quá nhiều dữ liệu. Nếu chỉ tối đa hóa biến đổi, mô hình có thể mất khả năng phục vụ mục đích. Cần theo dõi cả hai nhóm:

| Nhóm đo lường | Ví dụ chỉ số | Cách đọc |
|---|---|---|
| Data minimization | Số trường được loại; tỷ lệ trường có owner/purpose | Không phải càng loại nhiều luôn càng tốt; cần gắn với mục đích |
| Mapping | Tỷ lệ dataset/training artifact có lineage, retention và owner | Độ bao phủ phải rõ |
| Re-identification | Tỷ lệ tổ hợp quasi-identifier hiếm; kết quả linkage test | Xét dataset phụ trợ và threat model |
| Membership inference | AUC/advantage theo phương pháp đánh giá | So với baseline, tập kiểm thử và giả định cụ thể |
| Memorization | Khả năng trích xuất mẫu hiếm hoặc chuỗi nhạy cảm | Không dùng một prompt duy nhất để kết luận |
| DP | Epsilon/delta, đơn vị bảo vệ, số lần phát hành/ngân sách | So sánh trong cùng cơ chế và accounting |
| Synthetic data | Similarity/privacy tests và utility metrics | Kiểm tra cả bản ghi hiếm |
| Model utility | Accuracy/F1/loss/recommendation relevance | Phân tích theo nhóm, không chỉ trung bình |
| Fairness | Sai lệch theo nhóm phù hợp và mục đích | Giảm dữ liệu không được làm nhóm yếu thế bị bỏ qua |
| Lifecycle | Tuổi dataset, checkpoint, bản sao, thời gian xử lý xóa | Kiểm tra thực tế cả bên nhận và backup |

### 17.1. So sánh các phương án giảm dữ liệu

| Phương án | Privacy kỳ vọng | Ảnh hưởng utility có thể có | Khi phù hợp |
|---|---|---|---|
| Bỏ cột định danh trực tiếp | Giảm liên kết trực tiếp | Thường thấp nếu model không cần trường đó | Gần như luôn nên xem xét |
| Pseudonymization | Tách định danh, giảm tiếp xúc bản rõ | Thường thấp cho tác vụ cần liên kết nội bộ | Cần liên kết nhưng có thể tách khóa |
| Generalization/aggregation | Giảm độ chi tiết và nhóm hiếm | Có thể mất tín hiệu cá nhân | Tác vụ theo nhóm hoặc xu hướng |
| k-anonymity family | Giảm phân biệt dựa trên quasi-identifier | Có thể làm méo phân phối hoặc loại mẫu | Bảng dữ liệu có cấu trúc; cần kiểm tra thuộc tính nhạy cảm |
| Differential privacy | Giới hạn ảnh hưởng của cá nhân theo bảo đảm toán học | Nhiễu có thể làm giảm utility | Công bố thống kê hoặc huấn luyện cần bảo vệ định lượng |
| Synthetic data | Giảm việc chia sẻ bản gốc | Có thể giảm fidelity; vẫn có leakage | Dev/test hoặc phân tích khi đã đánh giá rủi ro |
| Train-to-data / federated approach | Giảm di chuyển dữ liệu thô khỏi nơi lưu | Phức tạp vận hành; gradient vẫn có thể rò | Nhiều bên giữ dữ liệu tại chỗ |

Không có phương án “tốt nhất” cho mọi trường hợp. Thường cần kết hợp **giảm trường + giả danh + giới hạn quyền + test tái nhận diện + retention**; DP hoặc synthetic data có thể bổ sung tùy mục tiêu và threat model.

## 18. Tình huống thực tế: Huấn luyện mô hình gợi ý bài học cho học sinh

### 18.1. Yêu cầu sản phẩm

Một nền tảng học trực tuyến muốn dự đoán bài học tiếp theo phù hợp cho từng học sinh. Nguồn dữ liệu gồm:

- Lớp, môn và mã bài học.
- Lượt xem, thời gian hoàn thành và kết quả câu hỏi.
- Câu trả lời tự do, nội dung trao đổi với trợ giảng.
- Tên, email học sinh và thông tin phụ huynh.
- Số giao dịch học phí và trạng thái thanh toán.
- IP, mã thiết bị và thời điểm truy cập chính xác.

### 18.2. Xác định tập dữ liệu ứng viên

Nhóm thấy rằng mô hình chỉ cần **cấp học, loại bài, nhóm thời lượng, nhóm lỗi và mức độ hoàn thành**. Tên, email, thông tin thanh toán và địa chỉ IP không cần cho mục đích gợi ý. Câu trả lời tự do cũng không đưa vào phiên bản đầu vì mục tiêu hiện tại có thể đạt bằng dữ liệu sự kiện đã phân loại.

| Dữ liệu | Quyết định | Lý do |
|---|---|---|
| Tên/email | Loại | Không cần cho gợi ý nội dung |
| Mã học sinh | Thay bằng mã theo dự án, tách mapping | Chỉ cần liên kết các sự kiện trong phạm vi training |
| Ngày sinh chính xác | Chuyển thành nhóm học/cấp học | Tránh độ chi tiết không cần |
| Bài học đã xem | Giữ mã loại bài/nhóm nội dung | Phục vụ sở thích và tiến độ |
| Thời gian chính xác | Làm tròn thành bucket | Không cần dấu thời gian đến từng giây |
| Câu trả lời tự do | Loại khỏi phiên bản đầu | Có nguy cơ chứa dữ liệu nhạy cảm hoặc định danh |
| Thông tin thanh toán | Loại hoàn toàn | Không có quan hệ cần thiết với mục đích |
| IP/mã thiết bị | Tách khỏi pipeline ML | Chỉ dùng ở hệ thống bảo mật theo mục đích riêng khi phù hợp |

### 18.3. Kiểm tra trước khi huấn luyện

1. Xác minh data contract chỉ nhận các trường allowlist.
2. Kiểm tra mã giả theo dự án và bảo vệ bảng ánh xạ riêng.
3. Đánh giá nhóm hiếm theo trường học/cấp học và các tổ hợp còn lại.
4. Dùng dữ liệu tổng hợp cho phát triển ban đầu; test khả năng membership inference và mẫu hiếm khi đánh giá mô hình.
5. Giới hạn quyền đọc training set, checkpoint và experiment log.
6. Xác định thời hạn cho raw dataset, curated dataset, feature store và model artifact.
7. Ghi nhận quy trình xử lý yêu cầu quyền của chủ thể, kể cả việc đánh giá tác động của dữ liệu trong mô hình nếu phát sinh yêu cầu xóa hợp lệ.

### 18.4. Kết quả và giới hạn

Mô hình đạt utility mục tiêu với tập dữ liệu ít trường hơn. Điều đó **không tự chứng minh tập đã ẩn danh**: mã giả vẫn liên kết được, nhóm học sinh hiếm có thể bị nhận diện và model artifact vẫn cần kiểm thử rò rỉ. Nhóm chỉ có thể tuyên bố đã **giảm dữ liệu và áp dụng biện pháp giảm rủi ro** trong phạm vi kiểm chứng; kết luận về ẩn danh phải dựa trên đánh giá bối cảnh và tiêu chí phù hợp.

## 19. Các sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách cải thiện |
|---|---|---|
| Chỉ xóa tên và email | Quasi-identifiers và văn bản vẫn có thể nhận diện | Đánh giá tổ hợp thuộc tính, nguồn phụ và dữ liệu hiếm |
| Dùng mã ngẫu nhiên nhưng giữ bảng ánh xạ rộng | Người có quyền có thể liên kết lại | Tách kho, khóa theo dự án, hạn chế quyền và retention |
| Gọi mọi dataset giả danh là anonymized | Phân loại sai và tạo kỳ vọng bảo vệ quá mức | Dùng đúng thuật ngữ, đánh giá re-identification |
| Huấn luyện bằng tất cả dữ liệu “để mô hình tự chọn” | Thu thập quá mức và mở rộng mục đích | Data contract, allowlist và giải thích tính cần thiết |
| Loại định danh nhưng giữ timestamp/địa điểm chính xác | Dữ liệu phụ có thể nối hồ sơ | Generalize, bucket, giảm độ chi tiết |
| Chỉ kiểm tra raw dataset | Embedding, checkpoint, prompt log vẫn có thể rò | Mở rộng kiểm tra toàn vòng đời ML |
| Tạo dữ liệu tổng hợp rồi mặc định an toàn | Generator có thể ghi nhớ hoặc lặp mẫu hiếm | Membership/inference, similarity và linkage tests |
| Chọn epsilon mà không accounting | Nhiều lần phát hành tiêu hao ngân sách | Dùng accountant, ghi đơn vị bảo vệ và composition |
| Quét PII rồi lưu toàn bộ kết quả bản rõ | Discovery tạo thêm bản sao nhạy cảm | Metadata-first, scan tại nguồn, hạn quyền |
| Xóa raw DB nhưng giữ checkpoint và feature store | Dữ liệu có thể còn trong artifact/bản sao | Inventory lineage và quy trình disposition toàn đường |
| Dùng một ID chung giữa nhiều dự án | Tạo khả năng liên kết chéo không cần thiết | Mã giả theo mục đích/dự án |
| Chỉ đo accuracy | Bỏ qua privacy, công bằng và quyền chủ thể | Dashboard cân bằng privacy–utility–fairness–lifecycle |

## 20. Checklist triển khai

- [ ] Mục đích huấn luyện, nhóm chủ thể, căn cứ xử lý và bên nhận đã được xác định.
- [ ] Tập dữ liệu có **data contract/allowlist** và owner cho từng trường.
- [ ] Trường không cần thiết, định danh trực tiếp và dữ liệu ngoài mục đích đã bị loại trước training.
- [ ] Quasi-identifiers, outlier, nhóm hiếm, văn bản tự do, ảnh, âm thanh, embedding và metadata đã được xem xét.
- [ ] Mã giả có phạm vi; bảng ánh xạ, khóa và quyền liên kết được tách riêng, giới hạn và có thời hạn.
- [ ] Kết luận “ẩn danh” dựa trên đánh giá bối cảnh, khả năng linkage và dữ liệu phụ trợ; không chỉ dựa vào xóa tên.
- [ ] Nếu dùng k-anonymity/l-diversity/t-closeness, đã nêu rõ thuộc tính, nhóm và giới hạn phương pháp.
- [ ] Nếu dùng differential privacy, đã định nghĩa đơn vị bảo vệ, adjacency, epsilon/delta, composition và accounting.
- [ ] Dữ liệu tổng hợp được test nguy cơ ghi nhớ, membership inference, mẫu hiếm và liên kết.
- [ ] Quyền truy cập raw/curated/train/test, checkpoint, feature store và vendor được giới hạn.
- [ ] Log, prompt, trace, queue, experiment tracking và inference telemetry không giữ nội dung nhạy cảm quá cần thiết.
- [ ] Có retention và deletion cho raw, transformed, embedding, checkpoint, model artifact, backup và bản vendor.
- [ ] Có quy trình thực hiện quyền chủ thể và đánh giá tác động đến mô hình khi cần.
- [ ] Đã cân bằng privacy với utility/fairness; kiểm thử dùng dữ liệu tổng hợp khi có thể.
- [ ] PIA/DPIA hoặc đánh giá tương ứng được cập nhật khi mục đích, công nghệ, nhóm dữ liệu, quy mô hoặc bên nhận thay đổi.
- [ ] Bằng chứng, phiên bản dataset/model, phương pháp giảm dữ liệu và giới hạn đánh giá được lưu có kiểm soát.

## 21. Câu hỏi tự kiểm tra

**Câu 1.** Dataset đã xóa tên và email nhưng còn ngày sinh chính xác, trường học và thời điểm truy cập. Có thể gọi là ẩn danh không?

**Gợi ý:** Chưa thể kết luận. Các quasi-identifiers có thể liên kết với thông tin khác để nhận diện học sinh. Cần đánh giá tổ hợp, nhóm hiếm và khả năng của người nhận.

**Câu 2.** Dùng \`learner_00418\` thay cho mã học sinh có làm dữ liệu trở thành vô danh không?

**Gợi ý:** Không nếu còn bảng ánh xạ hoặc khả năng liên kết. Đây thường là giả danh và vẫn cần kiểm soát.

**Câu 3.** Vì sao k-anonymity không tự bảo vệ thuộc tính nhạy cảm?

**Gợi ý:** Những người trong cùng nhóm có thể cùng một giá trị nhạy cảm; đối tượng có thể suy ra thuộc tính đó dù không xác định được chính xác bản ghi.

**Câu 4.** Differential privacy có cho phép bỏ qua bảo vệ raw dataset không?

**Gợi ý:** Không. DP chủ yếu giới hạn ảnh hưởng của cá nhân tới đầu ra theo cơ chế/tham số cụ thể; dữ liệu đầu vào, quyền truy cập, log và retention vẫn cần bảo vệ.

**Câu 5.** Dữ liệu tổng hợp có thể lộ một cá nhân không?

**Gợi ý:** Có thể, nếu mô hình sinh ghi nhớ hoặc tái tạo mẫu hiếm. Cần kiểm thử membership inference, similarity, linkage và utility.

**Câu 6.** Xóa dữ liệu nguồn có chứng minh thông tin đã biến mất khỏi checkpoint không?

**Gợi ý:** Không. Cần đánh giá artifact mô hình, khả năng ghi nhớ, biện pháp unlearning/retraining khi cần và nghĩa vụ áp dụng; không tuyên bố hoàn tất nếu chưa có bằng chứng.

**Câu 7.** Nếu mô hình đạt accuracy cao hơn khi thêm email và thông tin thanh toán, có nên tự động đưa các trường này vào không?

**Gợi ý:** Không. Phải chứng minh tính cần thiết và căn cứ xử lý cho đúng mục đích; utility tăng không tự biện minh cho thu thập/chia sẻ trường không liên quan.

## 22. Ghi nhớ

**Giảm dữ liệu và ẩn danh cho huấn luyện bắt đầu từ câu hỏi mô hình cần biết điều gì, không phải từ câu hỏi có thể thu thập được bao nhiêu dữ liệu.** Hãy loại trường không cần, giảm độ chi tiết, tách định danh khỏi đặc trưng, đánh giá quasi-identifiers và dữ liệu dẫn xuất, kiểm thử khả năng tái nhận diện và rò rỉ từ mô hình, đồng thời quản lý quyền, chia sẻ, retention và xóa trên toàn pipeline. **Giả danh không đồng nghĩa ẩn danh; dữ liệu tổng hợp và model artifact cũng không mặc nhiên an toàn.** Khi các biện pháp được gắn với mục đích, bằng chứng và vòng đời thực tế, Privacy by Design có thể được triển khai ngay trong cách dữ liệu được chọn, biến đổi, huấn luyện và vận hành AI.
