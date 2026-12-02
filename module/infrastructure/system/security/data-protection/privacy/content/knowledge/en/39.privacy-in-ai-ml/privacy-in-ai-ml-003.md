# Data leakage trong pipeline học máy

## 1. Data leakage là gì và vì sao liên quan đến quyền riêng tư?

Một nhóm xây dựng mô hình dự đoán người dùng có rời bỏ dịch vụ hay không. Khi chuẩn bị dữ liệu, nhóm vô tình đưa vào một trường chỉ được tạo **sau khi người dùng đã rời bỏ**. Mô hình đạt độ chính xác gần như tuyệt đối trong báo cáo thử nghiệm, nhưng khi triển khai thực tế thì hiệu quả giảm mạnh vì trường đó không tồn tại tại thời điểm dự đoán. Đây là một dạng **data leakage** trong đánh giá học máy.

Một tình huống khác: nhóm phát triển ghi toàn bộ request, nhãn, văn bản huấn luyện và ví dụ dữ liệu thật vào log; sau đó đẩy log sang nền tảng quan sát hoặc kho thử nghiệm có nhiều người truy cập. Pipeline vẫn chạy đúng về mặt kỹ thuật, nhưng dữ liệu cá nhân đã đi sang những nơi không cần thiết. Một mô hình được huấn luyện trên dữ liệu nhạy cảm cũng có thể ghi nhớ một số ví dụ và vô tình tiết lộ thông tin qua đầu ra.

**Data leakage trong pipeline học máy** là tình trạng thông tin đi vào một bước, tập dữ liệu, thành phần hoặc người nhận **không được phép hoặc không đúng thời điểm/mục đích**, khiến đánh giá mô hình sai lệch, làm lộ dữ liệu, cho phép suy luận thông tin cá nhân hoặc vượt ranh giới kiểm soát dự kiến. Thuật ngữ *data leakage* có thể chỉ nhiều vấn đề khác nhau; cần nói rõ đang đề cập đến:

- **Leakage làm sai đánh giá mô hình:** thông tin từ validation/test hoặc từ tương lai lọt vào huấn luyện, làm kết quả đo hiệu năng quá lạc quan.
- **Leakage về quyền riêng tư/bảo mật:** dữ liệu cá nhân, nhãn nhạy cảm, định danh hoặc thông tin có thể tái nhận diện đi vào nơi không có quyền, bị sao chép hoặc bị tiết lộ.
- **Leakage qua mô hình:** mô hình hoặc hệ thống truy xuất cho phép suy luận về dữ liệu huấn luyện, ví dụ membership inference, model inversion hoặc trích xuất ví dụ đã ghi nhớ.

Ba loại này có thể cùng xuất hiện nhưng không đồng nhất. Một mô hình có test score sai lệch chưa chắc đã làm lộ dữ liệu cá nhân; ngược lại, một pipeline có thể rò rỉ dữ liệu dù mô hình được đánh giá thống kê đúng.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, chương **Privacy trong Machine Learning và AI** xem data leakage qua toàn bộ vòng đời dữ liệu: mục đích xử lý, thu thập tối thiểu, chuẩn bị dữ liệu, huấn luyện, đánh giá, triển khai, chia sẻ mô hình, lưu giữ và xóa dữ liệu. Privacy by Design yêu cầu kiểm soát ngay trong kiến trúc pipeline, không đợi tới khi phát hiện một file bị công khai.

### Sau bài học, bạn có thể

- Vẽ các điểm dữ liệu đi qua trong pipeline và xác định trust boundary, bản sao, người nhận, thời hạn.
- Phân biệt leakage giữa train/validation/test với rò rỉ dữ liệu cá nhân qua log, artifact, feature store hoặc mô hình.
- Nhận diện các tấn công suy luận và trích xuất thông tin từ mô hình ở mức khái niệm.
- Thiết kế tách tập dữ liệu, preprocessing, feature engineering và kiểm soát truy cập để giảm leakage.
- Lập biện pháp phòng ngừa, kiểm thử, theo dõi và xử lý sự cố khi dữ liệu đi sai nơi.
- Liên kết kiểm soát kỹ thuật với DPIA/PIA, retention, quyền của chủ thể dữ liệu và quản lý nhà cung cấp.

## 2. Nhìn pipeline như một chuỗi luồng dữ liệu

Pipeline ML thường không chỉ là một tập lệnh huấn luyện. Nó có thể gồm:

1. Nguồn dữ liệu nghiệp vụ, thiết bị, đối tác hoặc nguồn công khai.
2. Ingestion, staging, kho dữ liệu thô và xử lý định dạng.
3. Làm sạch, lọc, gán nhãn, join và feature engineering.
4. Chia tập train/validation/test, sampling và augmentation.
5. Feature store, data loader, môi trường huấn luyện và hyperparameter tuning.
6. Model artifact, checkpoint, optimizer state, evaluation report.
7. Registry, CI/CD, inference API, batch scoring và vector database.
8. Logging, tracing, monitoring, human review và hệ thống downstream.
9. Backup, archive, chia sẻ đối tác và quy trình xóa/hết hạn.

~~~mermaid
flowchart LR
    A[Nguồn dữ liệu] --> B[Ingestion / staging]
    B --> C[Lọc, chuẩn hóa, gán nhãn]
    C --> D[Feature engineering]
    D --> E[Train / validation / test]
    E --> F[Huấn luyện và đánh giá]
    F --> G[Model artifact / registry]
    G --> H[Inference / ứng dụng]
    H --> I[Logs / monitoring / downstream]
    B -.-> J[Backup / archive]
    C -.-> K[Feature store]
    F -.-> L[Checkpoint / experiment tracker]
    H -.-> M[Vector store / cache]
~~~

Mỗi mũi tên là một **đường chuyển dữ liệu** cần được hiểu: ai là chủ sở hữu, mục đích gì, trường nào đi qua, nơi nhận có quyền gì, dữ liệu được giữ bao lâu và có thể bị xuất hoặc khôi phục không.

### Bảng kiểm kê điểm có thể rò rỉ

| Thành phần | Dữ liệu có thể xuất hiện | Rủi ro điển hình |
| --- | --- | --- |
| Staging/raw lake | Bản ghi gốc, định danh, payload | Truy cập rộng, sao chép lâu dài |
| Notebook và máy cá nhân | CSV, parquet, ảnh, sample | Download ngoài kiểm soát, chia sẻ nhầm |
| Feature store | Thuộc tính, nhãn, ID liên kết | Kết hợp nhiều nguồn, truy vấn quá rộng |
| Train/validation/test | Ví dụ, nhãn, nhóm hiếm | Leakage giữa tập, tái nhận diện |
| Experiment tracker | Params, metrics, sample, code | Log input hoặc sample nhạy cảm |
| Checkpoint/model artifact | Trọng số, optimizer, buffer | Có thể ghi nhớ hoặc chứa thông tin nhạy cảm |
| Vector store/embedding | Vector, văn bản nguồn, metadata | Truy xuất hoặc suy luận lại nội dung |
| Inference logs | Prompt, response, user/session context | Lưu nội dung người dùng ngoài mục đích |
| Monitoring/support | Trace, exception, screenshot | Mở rộng người được xem dữ liệu |
| Vendor/cloud service | Dữ liệu xử lý, bản sao, telemetry | Chia sẻ và retention ngoài kiểm soát trực tiếp |

Không chỉ kiểm tra bucket chính. Rất nhiều bản sao xuất hiện từ thao tác debug, notebook, file tải về, log CI hoặc báo cáo thử nghiệm. Một sơ đồ pipeline chỉ thể hiện luồng “chuẩn” mà bỏ qua các đường phụ sẽ đánh giá thấp rủi ro.

## 3. Leakage giữa train, validation và test

Mục đích của validation/test là ước lượng hiệu năng trên dữ liệu mà mô hình chưa được học theo quy trình đánh giá đã xác định. Khi thông tin từ test vô tình ảnh hưởng tới quá trình huấn luyện hoặc lựa chọn mô hình, kết quả không còn là đánh giá độc lập.

### 3.1. Các dạng phổ biến

| Dạng leakage | Ví dụ | Hệ quả |
| --- | --- | --- |
| **Train-test contamination** | Một bản ghi hoặc bản sao gần như trùng xuất hiện ở cả train và test | Mô hình nhận ra ví dụ thay vì học khả năng tổng quát |
| **Preprocessing leakage** | Tính mean/std hoặc feature selection trên toàn bộ dữ liệu trước khi chia tập | Thông tin phân phối từ test đi vào quá trình huấn luyện |
| **Target leakage** | Dùng trường chỉ hình thành sau sự kiện cần dự đoán | Điểm số cao giả tạo; không áp dụng được khi triển khai |
| **Temporal leakage** | Chia ngẫu nhiên dữ liệu thời gian mà không giữ thứ tự | Dữ liệu tương lai có thể hỗ trợ dự đoán quá khứ |
| **Entity/group leakage** | Các giao dịch của cùng người xuất hiện ở cả train và test trong bài toán cần đánh giá trên người mới | Đánh giá thấp sai số khi gặp người chưa thấy |
| **Duplicate/near-duplicate leakage** | Ảnh, văn bản hoặc hồ sơ trùng lặp bị chia sang nhiều tập | Mô hình có thể ghi nhớ ví dụ test |
| **Label leakage** | Nhãn hoặc thông tin tạo nhãn bị đưa thẳng vào feature | Mô hình “biết trước” kết quả |

### 3.2. Ví dụ target leakage

Mục tiêu là dự báo khách hàng có quá hạn thanh toán trong 30 ngày tiếp theo. Một feature \`late_fee_assessed_at\` chỉ xuất hiện sau khi đã quá hạn. Nếu dùng nó để dự đoán trước thời điểm quá hạn, mô hình đang nhận thông tin về tương lai. Cần xác định rõ **prediction time** và chỉ cho phép feature đã sẵn có tại thời điểm đó.

### 3.3. Chia tập theo đúng câu hỏi đánh giá

Không có một cách chia tập phù hợp cho mọi bài toán:

- Nếu mục tiêu là dự đoán tương lai, cân nhắc **time-based split**: train ở giai đoạn trước, validation/test ở giai đoạn sau.
- Nếu mục tiêu là khả năng tổng quát tới người dùng mới, cân nhắc **group split** theo cá nhân, hộ gia đình, tổ chức hoặc thực thể liên quan.
- Nếu có bản sao/biến thể rất gần nhau, cần deduplicate hoặc group theo nguồn gốc trước khi chia.
- Nếu dữ liệu nhỏ hoặc nhãn mất cân bằng, dùng chiến lược đánh giá phù hợp và ghi rõ bất định thay vì tối ưu score bằng cách làm rò rỉ.

Chia tập theo người dùng có thể giảm leakage thống kê nhưng không tự giải quyết quyền riêng tư. Tập test vẫn chứa dữ liệu cá nhân, cần quyền truy cập, mục đích, retention và biện pháp xóa phù hợp.

## 4. Preprocessing và feature engineering: fit ở đâu?

Một lỗi phổ biến là tính toán thống kê toàn bộ dữ liệu trước khi tách train/test:

~~~python
# KHÔNG AN TOÀN cho đánh giá độc lập:
scaler.fit(X_all)
X_all_scaled = scaler.transform(X_all)
X_train, X_test = split(X_all_scaled)
~~~

Ở đây scaler đã nhìn thấy phân phối của test. Cách đúng là đưa bước preprocessing vào pipeline và **fit chỉ trên train**, sau đó transform validation/test bằng các tham số đã học:

~~~python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LogisticRegression

numeric_features = ["account_age_days", "monthly_events"]
categorical_features = ["plan_group"]

preprocess = ColumnTransformer([
    ("num", Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scale", StandardScaler())
    ]), numeric_features),
    ("cat", Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("encode", OneHotEncoder(handle_unknown="ignore"))
    ]), categorical_features)
])

model = Pipeline([
    ("preprocess", preprocess),
    ("classifier", LogisticRegression(max_iter=1000))
])

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)
model.fit(X_train, y_train)
score = model.score(X_test, y_test)
~~~

Ví dụ chỉ minh họa **ngăn thống kê preprocessing của test đi vào train**. Cách chia ngẫu nhiên và \`stratify\` không phù hợp với mọi bài toán, nhất là dữ liệu theo thời gian hoặc nhiều bản ghi trên một người. Cần chọn group/time split theo mục tiêu đánh giá.

### Các bước thường bị bỏ ngoài pipeline

- Imputation, scaling, normalization và encoding.
- Feature selection, dimensionality reduction và dictionary learning.
- Target encoding, frequency encoding và tính thống kê theo thực thể.
- Oversampling/undersampling, SMOTE và augmentation.
- Lựa chọn ngưỡng, calibrate xác suất và chọn hyperparameter.
- Chọn vocabulary, tokenizer, embedding hoặc từ điển từ toàn bộ corpus.

Các thao tác có tham số học từ dữ liệu phải được fit trên phần huấn luyện tương ứng trong từng fold. Với cross-validation, preprocessing phải được lặp lại bên trong mỗi fold, không fit một lần trên toàn bộ dữ liệu trước CV.

### Target encoding cần cẩn trọng

Nếu tính tỷ lệ chuyển đổi trung bình của từng mã khách hàng bằng toàn bộ dữ liệu rồi đưa vào train, nhãn của test có thể ảnh hưởng feature. Cần dùng out-of-fold encoding hoặc phương án smoothing phù hợp và chỉ sử dụng thông tin sẵn có tại prediction time.

## 5. Rủi ro privacy trong data preparation

Leakage thống kê thường làm kết quả mô hình sai; data preparation còn có thể tạo đường rò rỉ dữ liệu cá nhân trực tiếp:

### 5.1. Join quá rộng

Nhóm ML join dữ liệu sự kiện với CRM để tạo feature. Bảng CRM có email, số điện thoại và địa chỉ nhưng mô hình chỉ cần nhóm khách hàng. Nếu query lấy \`SELECT *\`, toàn bộ trường có thể đi vào staging, notebook, cache hoặc snapshot.

**Kiểm soát:** projection allowlist, data contract, quyền theo cột, view giới hạn, kiểm tra schema và từ chối trường không nằm trong danh sách được phê duyệt.

### 5.2. Copy dữ liệu sang notebook và staging

Một analyst tải CSV production về máy cá nhân để thử vài thuật toán, sau đó chia sẻ notebook cho đồng nghiệp. File và output cell có thể giữ dữ liệu lâu hơn dataset chính.

**Kiểm soát:** môi trường phân tích được quản lý, workspace cách ly, dữ liệu giả/pseudonymized phù hợp, cấm export theo mặc định, thời hạn tự xóa và kiểm soát chia sẻ.

### 5.3. Gán nhãn có nội dung nhạy cảm

Người gán nhãn có thể nhìn thấy dữ liệu sức khỏe, trẻ em hoặc văn bản riêng tư. Việc chia dữ liệu cho vendor gán nhãn tạo thêm một bên nhận và có thể lưu ảnh chụp, bản tải hoặc lịch sử thao tác.

**Kiểm soát:** giảm trường, mask nội dung không cần, giới hạn mẫu, phân quyền và đào tạo; đánh giá vendor, nhà thầu phụ, nơi xử lý, retention và quy trình xóa.

### 5.4. Dữ liệu phát sinh trong xử lý

Các trường dẫn xuất như risk score, embedding, segmentation, label và nhóm hành vi vẫn có thể phản ánh hoặc cho phép suy luận về cá nhân. Việc thay ID bằng mã ngẫu nhiên không tự làm các trường này vô danh.

## 6. Leakage qua logs, experiment tracker và model artifacts

### 6.1. Logs và tracing

Các thư viện huấn luyện thường ghi tham số, metric, ví dụ input/output, exception và đường dẫn file. Debug code có thể in cả batch dữ liệu hoặc nội dung prompt. Một log có thể được nhân bản sang nhiều hệ thống observability với chính sách retention khác nhau.

Không nên:

- Log nguyên row dữ liệu, prompt, response hoặc nhãn nhạy cảm.
- Đưa access token, API key, signed URL hoặc thông tin định danh vào experiment metadata.
- Ghi raw request/response vào trace dùng chung.
- Upload notebook chứa output thật lên issue tracker hoặc hệ thống tài liệu mở quyền.

Nên dùng mã tham chiếu giả, metric tổng hợp, schema allowlist, lọc trường nhạy cảm trước khi ghi và phân quyền/TTL riêng cho experiment tracker.

### 6.2. Checkpoint và model artifact

Model file có thể bao gồm nhiều thứ hơn trọng số: optimizer state, scheduler, vocabulary, embedding table, metadata, sample hoặc config. Một số định dạng serialize đối tượng phức tạp có thể kéo theo mã thực thi khi tải không an toàn. Chỉ tải artifact từ nguồn tin cậy, kiểm tra chữ ký/hash và dùng định dạng an toàn phù hợp hệ sinh thái.

Việc chia sẻ model artifact nội bộ hoặc công khai phải được đánh giá dựa trên:

- Mô hình được huấn luyện từ loại dữ liệu nào và theo mục đích nào?
- Có nguy cơ ghi nhớ hoặc tiết lộ ví dụ hiếm/nhạy cảm không?
- Artifact có metadata, vocabulary, sample, ID hoặc đường dẫn nội bộ không?
- Người nhận có quyền, hợp đồng và mục đích phù hợp không?
- Có yêu cầu hạn chế phân phối, xóa hoặc thu hồi phiên bản không?

### 6.3. Embedding và vector database

Embedding thường không phải dữ liệu đọc hiểu trực tiếp như văn bản gốc, nhưng không được mặc định coi là anonymous. Embedding có thể hỗ trợ khôi phục đặc điểm/ngữ nghĩa, liên kết với tài liệu nguồn hoặc làm lộ qua truy vấn và kết hợp metadata. Cần kiểm soát truy cập, mục đích truy xuất, nguồn gốc document, xóa vector khi tài liệu hết hạn và đánh giá khả năng tái dựng phù hợp với mô hình sử dụng.

## 7. Leakage qua mô hình: các kiểu tấn công suy luận

### 7.1. Membership inference

Kẻ tấn công muốn biết một bản ghi cụ thể có nằm trong tập huấn luyện hay không. Họ có thể quan sát confidence, logits, loss hoặc phản hồi từ API nếu hệ thống cung cấp quá nhiều chi tiết. Mô hình ghi nhớ quá mức hoặc được huấn luyện trên dữ liệu hiếm có thể tạo tín hiệu phân biệt giữa mẫu đã thấy và chưa thấy.

**Tác động:** xác nhận một người từng sử dụng dịch vụ, có tình trạng hoặc thuộc nhóm dữ liệu nhạy cảm, dù tổ chức không trực tiếp công bố tập huấn luyện.

### 7.2. Model inversion / attribute inference

Kẻ tấn công cố suy luận thông tin thuộc tính hoặc tái dựng một phần đặc điểm của dữ liệu huấn luyện từ đầu ra mô hình, đặc biệt khi có truy vấn lặp lại hoặc kiến thức phụ trợ. Kết quả không phải lúc nào cũng khôi phục chính xác bản ghi, nhưng có thể làm lộ thuộc tính riêng tư.

### 7.3. Training data extraction / memorization

Mô hình có thể ghi nhớ một số chuỗi hiếm, dữ liệu lặp lại hoặc ví dụ được nhấn mạnh trong quá trình huấn luyện. Trong một số điều kiện, đầu ra được truy vấn có thể tiết lộ chuỗi đã học. Rủi ro tăng khi dữ liệu huấn luyện chứa bí mật, nội dung tự do hoặc thông tin định danh nguyên văn.

### 7.4. Prompt/data leakage trong hệ thống RAG

Một hệ thống retrieval-augmented generation (RAG) có thể trả tài liệu mà người dùng không được quyền xem nếu:

- Vector search không áp filter theo tenant/quyền trước khi retrieval.
- Prompt chứa tài liệu của nhiều người dùng nhưng không phân tách context.
- Cache response được dùng chung sai phạm vi.
- Model được yêu cầu tóm tắt kết quả tìm kiếm mà service đã truy xuất quá quyền.
- Log lưu prompt, retrieved chunks hoặc response có thông tin cá nhân.

**Quyền phải được kiểm tra tại nơi truy xuất dữ liệu**, không chỉ yêu cầu mô hình “đừng tiết lộ”. Guardrail trong prompt không thay thế authorization, tenant isolation và kiểm soát retrieval.

| Kiểu leakage | Tài sản có nguy cơ | Kiểm soát chính |
| --- | --- | --- |
| Membership inference | Việc một người xuất hiện trong tập train | Giảm ghi nhớ, hạn chế API output, differential privacy khi phù hợp |
| Model inversion | Thuộc tính hoặc đặc điểm cá nhân | Giảm dữ liệu nhạy cảm, giới hạn truy vấn, đánh giá tấn công |
| Data extraction | Ví dụ đã ghi nhớ hoặc bí mật | Loại secret/PII khỏi corpus, dedup, kiểm thử trích xuất |
| RAG retrieval leakage | Tài liệu người dùng/tenant khác | Authorization trước retrieval, filter metadata, test cross-tenant |
| Artifact leakage | Checkpoint, metadata, vocabulary, sample | Artifact scanning, signed registry, quyền và retention |

## 8. Biện pháp giảm rủi ro theo từng giai đoạn

| Giai đoạn | Kiểm soát | Bằng chứng xác minh |
| --- | --- | --- |
| Intake | Mục đích, nguồn, căn cứ, data contract, trường được phép | Data inventory, schema approval |
| Staging | Phân vùng quyền, mã hóa, TTL, cấm export không duyệt | IAM/config scan, access test |
| Preparation | Tách train/test đúng mục tiêu, preprocessing trong pipeline | Split report, code review, reproducible experiment |
| Feature store | Field-level access, scope theo tenant/mục đích | Policy tests, query audit |
| Training | Workspace cách ly, hạn chế log, dữ liệu tối thiểu | Training config, log scan, access records |
| Evaluation | Test độc lập, chống trùng lặp, đánh giá leakage | Dataset lineage, leakage test report |
| Artifact | Scan metadata, kiểm tra model memorization/extraction, ký artifact | Registry report, artifact hash, approval |
| Deployment | API authorization, rate limit, giới hạn output | Red-team/test report, policy config |
| Monitoring | Theo dõi truy vấn bất thường, output, drift và log privacy | Alert drill, monitoring dashboard |
| End-of-life | Xóa dữ liệu, checkpoint, cache, vector, backup theo phạm vi | Deletion evidence, post-restore check |

Không có một biện pháp duy nhất ngăn tất cả leakage. Ví dụ mã hóa bảo vệ dữ liệu lưu trữ nhưng không ngăn người có quyền giải mã xuất cả tập; differential privacy có thể giảm một số rủi ro suy luận trong thiết lập phù hợp nhưng không sửa lỗi phân quyền, log lộ PII hoặc bucket công khai.

## 9. Kỹ thuật privacy-preserving ML và giới hạn

### 9.1. Data minimization và de-identification

Trước khi huấn luyện, xem có thể bỏ định danh trực tiếp, thay bằng mã giả, giảm độ chính xác thời gian/vị trí, gộp nhóm hoặc chỉ giữ feature cần thiết không. Pseudonymization giảm mức lộ trực tiếp nhưng dữ liệu vẫn có thể liên kết lại qua bảng ánh xạ hoặc feature hiếm. Cần tách khóa/lookup, giới hạn người truy cập và đặt hạn lưu.

**De-identification không phải một phép biến đổi đơn lẻ.** Cần xét khả năng kết hợp với dữ liệu khác, quy mô nhóm, tính hiếm và bối cảnh người nhận.

### 9.2. Differential privacy (DP)

Differential privacy là một khuôn khổ toán học giới hạn mức độ mà kết quả tính toán có thể thay đổi khi thêm hoặc bỏ đóng góp của một cá nhân (hoặc đơn vị dữ liệu được định nghĩa). Trong học máy, DP-SGD thường sử dụng clipping gradient và noise để giới hạn ảnh hưởng của từng ví dụ/đơn vị trong quá trình huấn luyện.

Các tham số như \(\varepsilon\) và \(\delta\) cần được quản lý như **privacy budget**; lựa chọn nhỏ hơn thường mang lại bảo đảm mạnh hơn nhưng có thể ảnh hưởng utility. Đơn vị bảo vệ (record, user, household), sampling, composition qua nhiều lần huấn luyện và cách báo cáo phải được nêu rõ.

DP **không tự giải quyết**:

- Quyền xử lý dữ liệu gốc trước khi đưa vào thuật toán;
- Truy cập trái phép vào staging, notebook, log hoặc checkpoint;
- Data leakage giữa train/test;
- Sai mục đích, chia sẻ vendor hoặc retention;
- Rò rỉ qua metadata, prompt, cache hoặc dữ liệu không nằm trong cơ chế DP.

### 9.3. Federated learning và secure aggregation

Federated learning chuyển một phần quá trình huấn luyện tới thiết bị hoặc đơn vị giữ dữ liệu; dữ liệu thô có thể không tập trung ở máy chủ. Tuy nhiên, gradient/update vẫn có thể chứa thông tin có thể suy luận hoặc bị tấn công. Secure aggregation và DP có thể bổ sung biện pháp bảo vệ, nhưng phải xét threat model, số lượng participant, collusion, thiết bị bị kiểm soát và logging.

Không nên kết luận “dữ liệu không rời thiết bị” đồng nghĩa “không có rủi ro leakage”. Cần đánh giá thông tin thực tế được truyền và lưu ở server.

### 9.4. Synthetic data

Dữ liệu tổng hợp có thể giảm việc dùng bản ghi thật trong test hoặc demo, nhưng mô hình tạo synthetic data vẫn có thể ghi nhớ ví dụ nguồn hoặc tạo ra bản ghi gần giống cá nhân thật. Cần kiểm tra disclosure/nearest-neighbor, bảo đảm nguồn dữ liệu tạo ra có căn cứ và không tuyên bố synthetic đồng nghĩa anonymous nếu chưa đánh giá.

## 10. Kiểm thử leakage trong pipeline

Một bộ kiểm thử nên bao gồm cả **leakage thống kê** lẫn **leakage quyền riêng tư**.

### 10.1. Kiểm thử tập dữ liệu

- Kiểm tra ID hoặc nhóm thực thể giao nhau giữa train/validation/test theo split policy.
- Kiểm tra exact duplicate và near-duplicate.
- Kiểm tra feature timestamp có sau prediction time không.
- Kiểm tra nhãn hoặc proxy của nhãn bị đưa vào feature.
- Xác minh thống kê preprocessing chỉ fit trên train/fold.
- Kiểm tra feature selection, target encoding và augmentation nằm trong cross-validation đúng cách.

Ví dụ kiểm tra ID giao nhau:

~~~python
def assert_disjoint(train_ids, validation_ids, test_ids):
    train = set(train_ids)
    validation = set(validation_ids)
    test = set(test_ids)
    assert train.isdisjoint(validation), "train/validation overlap"
    assert train.isdisjoint(test), "train/test overlap"
    assert validation.isdisjoint(test), "validation/test overlap"
~~~

Hàm này chỉ kiểm tra ID **được chọn làm grouping key**. Nó không phát hiện near-duplicate, nhiều ID cùng một người hoặc leakage qua thời gian nếu grouping key không đúng.

### 10.2. Kiểm thử log và artifact

1. Tạo fixture giả chứa marker duy nhất như \`SYNTH-PRIVATE-MARKER-42\`.
2. Chạy pipeline qua ingestion, training, exception, retry và monitoring.
3. Quét các log sink, experiment tracker, artifact metadata, CI output và object storage trong phạm vi được phép.
4. Nếu marker xuất hiện ngoài vị trí được duyệt, ghi finding và hạn chế sao chép payload vào ticket.
5. Sửa allowlist/redaction và chạy lại trên cùng fixture.

Không dùng marker là thông tin bí mật thật. Kết quả scan chỉ chứng minh phạm vi và môi trường đã quét; nó không đảm bảo các hệ thống bên ngoài hoặc bản sao không được kiểm kê cũng sạch.

### 10.3. Kiểm thử model privacy

- Membership inference audit trên tập kiểm tra phù hợp và baseline rõ ràng.
- Canary/secret extraction test bằng dữ liệu tổng hợp, không nhúng bí mật thật vào model.
- Đánh giá khả năng tái dựng hoặc suy luận thuộc tính trong bối cảnh threat model.
- Kiểm tra API có trả confidence/logits/top-k quá mức nhu cầu không.
- Thử prompt injection và retrieval authorization trong RAG.
- Đánh giá output caching, tenant boundary và rate limiting.

Kết quả của một cuộc tấn công thử nghiệm không nên được khái quát vượt khỏi mô hình, phiên bản, tập dữ liệu và quyền truy vấn đã dùng. Ghi rõ attacker capability, access level, query budget và giới hạn.

## 11. Ví dụ kiểm soát pipeline bằng code và cấu hình

### 11.1. Schema allowlist trước khi huấn luyện

Không truyền toàn bộ bảng người dùng vào notebook. Xây dựng một feature view chỉ gồm các trường đã được phê duyệt:

~~~python
APPROVED_FEATURES = [
    "account_age_days",
    "monthly_event_count",
    "plan_group"
]

def select_training_features(frame):
    missing = set(APPROVED_FEATURES) - set(frame.columns)
    if missing:
        raise ValueError(f"Missing approved features: {sorted(missing)}")

    unexpected_sensitive = {
        "email", "phone", "identity_number", "full_name",
        "message_body", "precise_location"
    }.intersection(frame.columns)
    # Đây là guard bổ sung; contract vẫn cần kiểm tra schema đầy đủ.
    if unexpected_sensitive:
        raise ValueError(
            "Sensitive columns present in source; review data contract"
        )
    return frame.loc[:, APPROVED_FEATURES].copy()
~~~

Ví dụ trên cố ý thất bại khi các cột nhạy cảm xuất hiện ở DataFrame đầu vào, để nhóm phải rà soát. Ở kiến trúc lớn, tốt hơn là truy vấn projection ngay từ nguồn và kiểm soát quyền theo cột; việc cột đã tải vào memory rồi mới bỏ đi không xóa rủi ro ở tầng ingestion.

### 11.2. Chia tập theo thời gian

~~~python
import pandas as pd

def temporal_split(data, timestamp_col, train_end, valid_end):
    times = pd.to_datetime(data[timestamp_col], utc=True, errors="raise")
    train = data.loc[times < pd.Timestamp(train_end)].copy()
    validation = data.loc[
        (times >= pd.Timestamp(train_end)) &
        (times < pd.Timestamp(valid_end))
    ].copy()
    test = data.loc[times >= pd.Timestamp(valid_end)].copy()
    return train, validation, test
~~~

Đây là ví dụ khung. Phải chọn mốc dựa trên prediction horizon, label window, delay của nhãn và nguồn phát sinh feature. Nếu nhãn được quan sát trong 30 ngày tiếp theo, cần tránh dùng dữ liệu trong cửa sổ đó làm feature trước thời điểm dự đoán.

### 11.3. Metadata lineage cho dataset

~~~yaml
datasetId: "customer-churn-train-v4"
purpose: "Train model to predict service churn"
sourceRefs:
  - "approved-feature-view-v3"
schemaVersion: "features-3"
splitPolicy: "time-based-v2"
predictionTime: "daily-at-00-00-utc"
labelWindow: "next-30-days"
approvedFeatures:
  - "account_age_days"
  - "monthly_event_count"
  - "plan_group"
excludedFields:
  - "email"
  - "phone"
  - "message_body"
retentionPolicy: "ml-training-data-policy-v2"
ownerRole: "ml-data-owner"
reviewStatus: "approved"
~~~

Mọi giá trị YAML là minh họa. Dataset lineage nên ghi phiên bản schema, nguồn, mục đích, chính sách chia tập, owner và hạn lưu. Tránh đặt tên người, email, ID thực hoặc nội dung mẫu vào metadata rộng quyền.

### 11.4. Điều kiện release model

Một model artifact chỉ nên được phát hành sau khi:

- Dataset và mục đích được phê duyệt;
- Split/preprocessing được kiểm tra leakage;
- Artifact, checkpoint và metadata được scan;
- Privacy attack evaluation hoàn thành theo threat model;
- API inference có phân quyền, giới hạn output và log allowlist;
- Retention/xóa dữ liệu và quy trình cập nhật/thu hồi mô hình được xác định;
- Các rủi ro tồn dư đã được người có thẩm quyền chấp thuận theo quy trình.

## 12. Quản lý dữ liệu cá nhân trong vòng đời model

Một pipeline có thể có căn cứ xử lý dữ liệu để xây dựng tính năng nhưng không mặc nhiên được dùng dữ liệu cho mọi mô hình, mọi mục đích hoặc mọi lần huấn luyện tiếp theo.

### 12.1. Mục đích và căn cứ

Mỗi tập dữ liệu cần trả lời:

- Dùng để huấn luyện, validation, test, đánh giá fairness hay giám sát production?
- Nguồn đã được thông báo về mục đích phù hợp chưa?
- Có thay đổi từ mục đích ban đầu sang mục đích ML mới không?
- Có cần dữ liệu nhạy cảm, dữ liệu trẻ em hoặc dữ liệu suy luận không?
- Có điều kiện sử dụng, giới hạn chia sẻ hoặc hạn chế chuyển tiếp từ nguồn không?

Không coi dữ liệu công khai là tự do sử dụng không giới hạn. Việc thu thập từ website, dữ liệu do đối tác cung cấp hoặc dữ liệu đã pseudonymize đều cần đánh giá mục đích, căn cứ, quyền và điều khoản liên quan.

### 12.2. Data subject rights trong ML

Yêu cầu truy cập, sửa, xóa, hạn chế hoặc phản đối xử lý có thể tác động tới:

- Bản ghi nguồn và bảng liên kết;
- Feature store, derived features, label và snapshot;
- Tập huấn luyện đang lưu;
- Bản sao trong experiment, notebook và artifact;
- Model checkpoint và model đã triển khai;
- Vector store, cache và dữ liệu RAG;
- Bản sao tại vendor và hệ thống backup.

**Xóa bản ghi nguồn không tự động xóa ảnh hưởng của nó khỏi mô hình.** Khả năng thực hiện unlearning, huấn luyện lại, loại bỏ ví dụ khỏi pipeline hoặc áp dụng ngoại lệ phụ thuộc quy định, thiết kế, mức tác động và tính khả thi. Tổ chức phải xác định quy trình, bằng chứng, thời hạn và thông tin phản hồi phù hợp; không hứa rằng bất kỳ model nào cũng có thể xóa chính xác một người khỏi trọng số chỉ bằng một câu lệnh.

### 12.3. Retention và model lifecycle

Hãy xác định thời hạn riêng cho:

| Tài sản | Ví dụ quyết định retention |
| --- | --- |
| Raw source data | Giữ theo mục đích nguồn và nghĩa vụ áp dụng |
| Prepared dataset | Chỉ giữ phiên bản cần thiết cho train/reproducibility trong hạn được duyệt |
| Test/evaluation set | Quyền truy cập hạn chế, tránh dùng lại làm train |
| Notebook/export | Hạn ngắn, xóa sau thử nghiệm, kiểm soát workspace |
| Feature store | TTL và lịch sử theo nhu cầu tính feature, hạn chế copy |
| Checkpoint/artifact | Theo model lifecycle, registry, điều khoản sử dụng và quy trình xóa |
| Vector store/cache | Đồng bộ xóa với nguồn; có kiểm tra sau purge |
| Logs/metrics | Chỉ giữ metadata cần, retention riêng cho observability |
| Backup | Có vòng đời, quyền và quy trình hậu restore |

Nếu có yêu cầu giữ artifact để tái lập một kết quả nghiên cứu, cần cân bằng mục đích, khả năng nhận diện và giới hạn lưu; **reproducibility không phải lý do giữ vô hạn mọi dữ liệu cá nhân**.

## 13. Chia sẻ dữ liệu và quản lý vendor trong ML

Các dịch vụ notebook managed, GPU cloud, gán nhãn dữ liệu, model hosting, vector database và experiment tracker đều có thể xử lý dữ liệu cá nhân.

Trước khi dùng:

1. Xác định vai trò của từng bên và mục đích xử lý thực tế.
2. Liệt kê trường dữ liệu và metadata gửi đến, kể cả telemetry tự động.
3. Kiểm tra vùng xử lý/lưu, subprocessor và cơ chế chuyển dữ liệu nếu có.
4. Xác định quyền nhân viên/vendor, bảo mật, log, incident handling và khả năng xuất dữ liệu.
5. Thỏa thuận retention, xóa, backup, chấm dứt dịch vụ và hỗ trợ quyền cá nhân.
6. Kiểm tra cấu hình thật bằng dữ liệu synthetic và traffic test, không chỉ đọc tài liệu marketing.
7. Đưa vendor vào sơ đồ luồng và DPIA/PIA, cập nhật khi nhà cung cấp hoặc tính năng thay đổi.

Đặc biệt, một công cụ experiment tracking có thể mặc định log metrics, parameters và sample; nhóm ML cần kiểm tra trước khi gửi dữ liệu vào. Tắt một checkbox logging không chứng minh các plugin, callback hoặc integration khác cũng đã dừng.

## 14. Đánh giá tác động và quản trị rủi ro ML

Khi pipeline xử lý dữ liệu quy mô lớn, dữ liệu nhạy cảm, trẻ em, profiling hoặc tạo quyết định có ảnh hưởng lớn, cần đánh giá mức độ rủi ro và thực hiện DPIA/PIA nếu điều kiện pháp lý/chính sách áp dụng yêu cầu.

### Risk register minh họa

| Risk ID | Kịch bản | Tác hại tới cá nhân | Biện pháp | Bằng chứng cần có |
| --- | --- | --- | --- | --- |
| ML-R01 | Test data bị fit vào scaler | Mô hình được đánh giá quá lạc quan, quyết định sai khi chạy thật | Preprocessing trong pipeline, test split | Code review, reproducibility report |
| ML-R02 | Raw PII đi vào notebook/log | Tiết lộ thông tin cho người không cần truy cập | Data projection, synthetic fixtures, log redaction | Schema scan, marker scan, access review |
| ML-R03 | Model ghi nhớ ví dụ nhạy cảm | Trích xuất hoặc suy luận thông tin cá nhân | Data minimization, training controls, DP khi phù hợp, extraction test | Threat model, privacy evaluation |
| ML-R04 | RAG retrieval không lọc tenant | Người dùng đọc tài liệu của người khác | Authorization trước retrieval, tenant filter | Cross-tenant tests, audit |
| ML-R05 | Vendor lưu checkpoint lâu hơn mục đích | Bản sao dữ liệu tiếp tục được giữ hoặc chia sẻ | Contract, retention, deletion verification | Vendor assessment, deletion record |
| ML-R06 | Xóa nguồn nhưng quên vector/feature store | Dữ liệu đã yêu cầu xóa vẫn được truy xuất hoặc dùng tiếp | Lineage, deletion orchestration, restore test | Evidence reconciliation |

Điểm số xác suất/tác động nếu dùng phải theo phương pháp của tổ chức. Không đánh giá thấp tác hại chỉ vì mô hình không xuất trực tiếp tên người; một suy luận về sức khỏe, tài chính hoặc sự tham gia của cá nhân cũng có thể gây hậu quả đáng kể.

## 15. Giám sát và xử lý khi phát hiện leakage

Nếu phát hiện dữ liệu đi vào nhầm log, artifact, notebook hoặc vendor, cần xử lý như một vấn đề dữ liệu và an ninh có phạm vi, không chỉ xóa file nhìn thấy được.

### 15.1. Trình tự phản ứng

1. **Xác nhận tín hiệu:** dữ liệu nào, nguồn nào, môi trường nào, có phải thông tin cá nhân không?
2. **Khoanh vùng:** hạn chế quyền đọc/tải, dừng pipeline hoặc luồng chia sẻ nếu cần, thu hồi link/credential.
3. **Bảo toàn chứng cứ:** giữ metadata và log tối thiểu cần thiết trong kho hạn chế; tránh nhân bản raw payload.
4. **Xác định phạm vi:** notebook, cache, experiment tracker, checkpoint, vendor, backup và downstream.
5. **Đánh giá tác động:** loại dữ liệu, số người, khả năng truy cập, sử dụng, liên kết và suy luận.
6. **Khắc phục:** xóa/thu hồi artifact theo căn cứ, sửa policy và pipeline, xử lý bản sao hoặc huấn luyện lại khi cần.
7. **Đánh giá nghĩa vụ:** phối hợp đầu mối bảo vệ dữ liệu/pháp lý về thông báo và quyền của cá nhân theo quy định áp dụng.
8. **Ngăn tái diễn:** RCA, CAPA, thêm test và giám sát drift/cấu hình.

Không xóa toàn bộ log ngay khi phát hiện nếu cần chứng cứ điều tra; đồng thời không giữ raw data vô thời hạn. Bảo toàn có phạm vi, người duyệt, mục đích và thời hạn.

### 15.2. Những câu hỏi khi đóng sự cố

- Đường rò rỉ đã thực sự dừng ở mọi điểm phát dữ liệu chưa?
- Có bản tải, bản clone, checkpoint, vector hoặc report ở nơi khác không?
- Credential hoặc quyền của người nhận đã được thu hồi phù hợp chưa?
- Có cần làm sạch lại tập dữ liệu hoặc huấn luyện lại model không?
- Có người bị ảnh hưởng cần được thông báo hoặc hỗ trợ không?
- Có test tự động ngăn cùng lỗi khi thêm feature/SDK/vendor mới không?
- Ai chịu trách nhiệm xác nhận xóa và kiểm tra sau restore?

## 16. Tình huống thực hành: dự đoán rời bỏ dịch vụ

**Bối cảnh:** tổ chức muốn dự đoán người dùng có ngừng sử dụng dịch vụ trong 30 ngày tới. Nguồn gồm lịch sử hoạt động, thông tin gói dịch vụ và yêu cầu hỗ trợ. Pipeline sử dụng object storage, Python notebooks, feature store, experiment tracker, model registry và inference API.

**Thiết kế ban đầu:**

- Nhóm tải toàn bộ bảng CRM vào notebook, gồm email, số điện thoại và nội dung yêu cầu hỗ trợ.
- Chia ngẫu nhiên giao dịch theo dòng; cùng một tài khoản xuất hiện ở train và test.
- Tính target encoding và scaler trên toàn bộ dataset trước khi chia tập.
- Experiment tracker lưu raw sample và exception có request data.
- Model được xuất cùng metadata và một số ví dụ để “dễ debug”.
- Khi nhận yêu cầu xóa tài khoản, nhóm chỉ xóa bảng CRM mà không rà feature store, vector store và artifact.

**Rủi ro:**

1. Metric đánh giá không độc lập, không phản ánh dự đoán cho người hoặc giai đoạn chưa thấy.
2. Dữ liệu định danh và nội dung hỗ trợ bị nhân bản sang nhiều nơi.
3. Log và artifact có thể cho phép người khác xem hoặc trích xuất thông tin.
4. Dữ liệu đã yêu cầu xóa vẫn có thể xuất hiện trong snapshot hoặc hệ thống truy xuất.

### Kế hoạch sửa

| Ưu tiên | Thay đổi | Bằng chứng nghiệm thu |
| --- | --- | --- |
| P0 | Hạn chế quyền notebook/tracker và dừng export raw PII | Access review, kiểm tra lại log và storage |
| P0 | Xác định phạm vi dữ liệu bị sao chép và người nhận | Data lineage, scope report và quyết định xử lý |
| P1 | Tạo feature view allowlist, bỏ email/phone/messageBody nếu không cần | Schema test, query projection |
| P1 | Chia tập theo thời gian hoặc theo người tùy mục tiêu; loại trùng | Split report, overlap test |
| P1 | Đưa scaler/encoding/selection vào pipeline fold | Code review, CV reproducibility |
| P1 | Tắt sample/raw payload logging, scan marker | Artifact scan, telemetry test |
| P2 | Quy trình xóa tới feature/vector/artifact và backup theo policy | Deletion orchestration, restore reconciliation |
| P2 | Đánh giá model memorization và output disclosure | Privacy attack report theo threat model |
| P2 | Cập nhật DPIA, vendor assessment và release gate | Hồ sơ phê duyệt, CI evidence |

### Câu hỏi tự đánh giá

1. Nếu cùng một khách hàng xuất hiện trong train và test, điều gì có thể bị đánh giá sai?
2. Vì sao fit scaler trên toàn bộ dataset trước khi split là leakage?
3. Một embedding không chứa email có thể còn là dữ liệu liên quan tới cá nhân không?
4. Xóa bản ghi nguồn có tự xóa được dữ liệu trong feature store và model artifact không?
5. Model score cao có chứng minh pipeline đã bảo vệ quyền riêng tư không?
6. Nếu vendor không cho xem log nội bộ, hồ sơ DPIA cần ghi nhận giới hạn bằng chứng thế nào?

## 17. Checklist kiểm soát data leakage trong ML

| Nhóm | Điều kiện đạt |
| --- | --- |
| Mục đích | Dataset và mô hình có mục đích xử lý, nguồn và owner rõ |
| Data inventory | Đã kiểm kê raw, derived, label, embedding, checkpoint, log và backup |
| Minimization | Có feature allowlist và lý do cho từng trường |
| Split policy | Chọn random/group/time split theo mục tiêu và prediction horizon |
| Preprocessing | Fit chỉ trên train/fold; không dùng thống kê test hoặc tương lai |
| Deduplication | Kiểm tra exact/near-duplicate và group overlap |
| Feature lineage | Có nguồn, thời điểm sẵn có và quy tắc cho từng feature |
| Logging | Không ghi raw PII, secrets, request/prompt hoặc sample ngoài mục đích |
| Workspace | Notebook, staging và experiment tracker có phân quyền, TTL và export control |
| Artifact | Scan metadata/sample/checkpoint, kiểm tra nguồn và quyền phân phối |
| Model privacy | Đánh giá membership/extraction/inversion theo threat model phù hợp |
| RAG/vector | Authorization trước retrieval, tenant boundary và lifecycle đồng bộ |
| Vendor | Vai trò, subprocessor, mục đích, nơi xử lý, retention/xóa được xác định |
| Rights | Có quy trình truy cập/sửa/xóa và đánh giá tác động tới dataset/model |
| Retention | Raw, prepared, logs, artifacts, vector và backup có hạn riêng |
| Incident | Có khoanh vùng, bằng chứng, phạm vi, thông báo và CAPA |
| Release | Có người duyệt, test evidence và rủi ro tồn dư |

## 18. Ghi nhớ

- **Data leakage có nhiều nghĩa.** Leakage giữa train/test làm sai hiệu năng đo; leakage quyền riêng tư làm dữ liệu hoặc thông tin về cá nhân đi sai phạm vi; leakage qua mô hình có thể cho phép suy luận hoặc trích xuất dữ liệu huấn luyện.
- **Pipeline dài hơn bước fit model.** Staging, notebook, feature store, experiment tracker, checkpoint, vector store, log, vendor và backup đều là nơi cần kiểm soát.
- **Tách tập và preprocessing phải đúng thời điểm.** Fit tham số trên train/fold, chia theo thực thể hoặc thời gian khi câu hỏi đánh giá yêu cầu, và kiểm tra duplicate/target leakage.
- **Mô hình và embedding không mặc nhiên vô danh.** Cần xem khả năng ghi nhớ, suy luận, liên kết và truy xuất dữ liệu.
- **Privacy-preserving ML là một tập biện pháp.** Minimization, pseudonymization, differential privacy, federated learning và synthetic data có lợi ích cùng giới hạn riêng; không biện pháp nào thay thế toàn bộ authorization, retention và quản trị mục đích.
- **Privacy by Design phải xuyên suốt vòng đời.** Kiểm kê nguồn và bên nhận, kiểm tra, logging an toàn, thực hiện quyền dữ liệu, xóa bản sao và đánh giá lại khi pipeline hoặc model thay đổi.
