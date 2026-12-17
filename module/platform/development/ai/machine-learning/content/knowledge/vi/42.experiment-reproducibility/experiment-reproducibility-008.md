# Thiết kế báo cáo có thể truy ngược từ kết quả đến cấu hình

Một bảng báo cáo có thể ghi accuracy = 0,91, F1 = 0,84 và thời gian suy luận = 12 ms, nhưng các con số đó chưa đủ để tái lập thực nghiệm. Người đọc cần biết chúng được tính trên tập dữ liệu nào, bằng phiên bản mô hình nào, với ngưỡng dự đoán nào, cấu hình nào, mã nguồn nào và môi trường chạy nào. Nếu thiếu những thông tin này, nhóm khác có thể chạy lại một thí nghiệm mang tên tương tự nhưng tạo ra kết quả khác mà không biết khác biệt bắt đầu từ đâu.

**Báo cáo có thể truy ngược** (traceable experiment report) liên kết kết quả được công bố với toàn bộ đầu vào và quyết định đã tạo ra kết quả đó. Mỗi lần chạy có một định danh riêng, một bản chụp cấu hình, thông tin phiên bản dữ liệu, mã nguồn, môi trường, artifact mô hình, cách đánh giá và các metric. Các liên kết này tạo thành provenance (nguồn gốc và lịch sử hình thành) của thực nghiệm.

Bài học thuộc chương **Tái lập thực nghiệm** của module **AI_MACHINE_LEARNING**. Module tập trung chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Một báo cáo truy vết tốt giúp người khác kiểm tra cách mô hình được huấn luyện, đánh giá, so sánh và đưa ra quyết định.

Sau bài học, bạn có thể:

- Giải thích vì sao metric tổng hợp cần liên kết tới dự đoán và dữ liệu đánh giá.
- Thiết kế chuỗi truy vết từ báo cáo đến cấu hình và artifact.
- Phân biệt experiment ID, run ID, config hash và artifact checksum.
- Ghi lại phiên bản dữ liệu, cách chia tập, nhãn và pipeline đặc trưng.
- Lưu cấu hình thực tế sau khi áp dụng mọi giá trị mặc định và override.
- Ghi nhận commit mã nguồn, trạng thái working tree và môi trường thực thi.
- Quản lý seed và mô tả giới hạn của tính xác định.
- Thiết kế manifest máy đọc được và báo cáo cho con người.
- Tạo checksum để phát hiện artifact bị thay đổi.
- Xây dựng quy trình lưu trữ, rà soát và tái lập thực nghiệm.

## 1. Vì sao báo cáo cần truy ngược được?

Giả sử một nhóm công bố mô hình Logistic Regression đạt macro-F1 = 0,87. Sau vài tuần, một thành viên khác muốn xác minh kết quả hoặc triển khai mô hình. Họ cần trả lời:

- Đây là kết quả của lần chạy nào?
- Mô hình được huấn luyện trên phiên bản dữ liệu nào?
- Tập train, validation và test được chia theo cách nào?
- Đặc trưng được tạo bằng phiên bản pipeline nào?
- Cấu hình cuối cùng có giá trị gì sau khi đọc mặc định và ghi đè tham số?
- Mã nguồn nào đã tạo ra model artifact?
- Thư viện, runtime và phần cứng nào đã được sử dụng?
- Macro-F1 được tính theo averaging nào, trên lớp nào và ở ngưỡng nào?
- Artifact trong báo cáo có còn là đúng file đã được đánh giá không?

Nếu câu trả lời chỉ nằm trong lịch sử chat, bộ nhớ của một thành viên hoặc các tên file như final_model_v3_new, thực nghiệm khó kiểm tra và khó bàn giao.

### 1.1. Truy vết giúp giải quyết những việc gì?

**Xác minh:** người đọc có thể kiểm tra metric được tính từ đúng dự đoán, nhãn và tập đánh giá.

**Tái lập:** người khác có đủ cấu hình, dữ liệu và môi trường để chạy lại quy trình.

**So sánh:** hai kết quả được xác định rõ khác nhau ở dữ liệu, code, cấu hình hay seed.

**Điều tra lỗi:** khi kết quả thay đổi, nhóm có thể khoanh vùng thay đổi đầu tiên.

**Kiểm toán và bàn giao:** quyết định triển khai có bằng chứng gắn với đúng phiên bản mô hình và dữ liệu.

### 1.2. Báo cáo và manifest có vai trò khác nhau

Báo cáo dành cho người đọc: nêu câu hỏi, phương pháp, kết quả, giới hạn và kết luận.

Manifest thực nghiệm (experiment manifest) dành cho máy và người kiểm tra: lưu các định danh, tham số, phiên bản, đường dẫn artifact, checksum và thông tin thực thi theo cấu trúc ổn định.

Hai phần cần liên kết bằng cùng một run ID. Báo cáo không nên chỉ chứa một bản sao rời rạc của cấu hình; nó cần trỏ tới manifest chính thức của lần chạy.

## 2. Chuỗi truy vết từ kết quả đến cấu hình

Một chuỗi tối thiểu có thể biểu diễn như sau:

~~~text
Báo cáo / bảng kết quả
        |
        v
Run ID + metric definition
        |
        v
Dự đoán / score theo mẫu + nhãn tham chiếu
        |
        v
Evaluation set + split ID + preprocessing
        |
        v
Model artifact + threshold / calibration
        |
        v
Effective configuration + random seeds
        |
        v
Source commit + dependency lock + runtime
        |
        v
Dataset snapshot + feature definitions
~~~

Mỗi mắt xích cần một định danh ổn định hoặc một tham chiếu có thể phân giải. Chỉ ghi tên như dataset_latest hoặc model_final không đủ vì nội dung đằng sau tên có thể bị thay thế.

### 2.1. Những định danh nên có

| Định danh | Vai trò |
| --- | --- |
| experiment_id | Nhóm các lần chạy cùng một câu hỏi/thí nghiệm |
| run_id | Phân biệt duy nhất một lần thực thi cụ thể |
| config_hash | Nhận diện nội dung cấu hình hiệu lực |
| dataset_version / snapshot_id | Xác định dữ liệu đầu vào đã đóng băng |
| split_id | Xác định cách chia và các mẫu thuộc từng tập |
| source_commit | Xác định phiên bản mã nguồn |
| model_artifact_id | Xác định artifact mô hình được đánh giá |
| artifact_checksum | Kiểm tra nội dung file có bị thay đổi |
| evaluation_id | Xác định lần đánh giá và quy tắc tính metric |

Run ID không thay thế config hash. Hai lần chạy có thể có cùng cấu hình nhưng seed khác; ngược lại, một run có thể dùng nhiều cấu hình theo các giai đoạn. Cần ghi từng vai trò riêng.

### 2.2. Quan hệ cha-con giữa các lần chạy

Một thực nghiệm có thể gồm các bước:

1. Chuẩn bị snapshot dữ liệu.
2. Tạo split và đặc trưng.
3. Huấn luyện nhiều cấu hình.
4. Chọn cấu hình bằng validation.
5. Huấn luyện artifact cuối.
6. Đánh giá trên test.

Mỗi bước có thể có run ID riêng và tham chiếu parent_run_id tới bước tạo đầu vào. Quan hệ này giúp trả lời model artifact được sinh từ lần huấn luyện nào và tập đánh giá được tạo từ snapshot nào.

Không nên gộp mọi giai đoạn vào một file cấu hình duy nhất nếu chúng có đầu vào và mục tiêu khác nhau. Hãy lưu lineage giữa các giai đoạn.

## 3. Các mức độ tái lập

Từ “reproducible” đôi khi được dùng với nghĩa khác nhau giữa các lĩnh vực. Trong bài này, hãy ghi rõ mức độ mà nhóm cam kết:

### 3.1. Tái chạy cùng quy trình (same-run replay)

Chạy lại cùng mã nguồn, dữ liệu, cấu hình, seed và môi trường để kiểm tra có tái tạo được kết quả ban đầu hay không. Đây là phép kiểm tra gần nhất với lần chạy gốc.

### 3.2. Tái lập tính toán (computational reproducibility)

Một người hoặc máy khác dùng cùng dữ liệu, mã nguồn và phương pháp đã mô tả để tạo lại kết quả tương đương trong sai số cho phép. Kết quả có thể không giống từng bit nếu phần cứng hoặc phép tính song song không xác định hoàn toàn.

### 3.3. Tái lập thống kê (statistical reproducibility)

Chạy lại với các mẫu ngẫu nhiên hoặc seed khác nhưng cùng thiết kế để kiểm tra kết luận có ổn định không. Thay vì đòi mọi metric bằng chính xác một con số, ta so sánh phân phối kết quả, khoảng tin cậy và xu hướng.

### 3.4. Tái tạo độc lập (independent replication)

Một nhóm khác thực hiện lại phương pháp dựa trên mô tả và dữ liệu được cung cấp, có thể trong môi trường riêng. Việc này kiểm tra mức độ rõ ràng và khả năng chuyển giao của phương pháp.

Trong báo cáo, không nên viết “đã tái lập hoàn toàn” nếu mới chỉ chạy lại một notebook trong cùng máy. Hãy nói rõ đã lặp lại ở mức nào, yếu tố nào được giữ nguyên và yếu tố nào thay đổi.

## 4. Lưu cấu hình thực tế (effective configuration)

Cấu hình hiệu lực là toàn bộ giá trị thực sự được dùng khi chạy, sau khi kết hợp:

- Giá trị mặc định trong code hoặc thư viện.
- File cấu hình của dự án.
- Tham số dòng lệnh.
- Biến môi trường có ảnh hưởng tới chương trình.
- Override từ hệ thống tuning hoặc orchestration.

Ví dụ file YAML ban đầu ghi learning_rate = 0,01, nhưng tham số dòng lệnh ghi đè thành 0,001. Manifest phải lưu 0,001 là giá trị hiệu lực; nếu cần, lưu riêng nguồn của override.

### 4.1. Không chỉ lưu tên cấu hình

Các tên như baseline, best, production hoặc config_A không cho biết giá trị cụ thể. Hãy lưu toàn bộ tham số:

| Nhóm cấu hình | Ví dụ trường |
| --- | --- |
| Dữ liệu | dataset_version, split_id, label_version |
| Đặc trưng | feature_schema, preprocessing_version |
| Mô hình | model_family, architecture, estimator_version |
| Huấn luyện | optimizer, learning_rate, epochs, batch_size |
| Regularization | C, alpha, max_depth, class_weight |
| Đánh giá | metric, averaging, threshold, calibration |
| Ngẫu nhiên | seed_python, seed_numpy, seed_framework |

Chỉ lưu những trường có liên quan tới lần chạy, nhưng phải ghi đủ để xác định hành vi thực tế.

### 4.2. Chuẩn hóa cấu hình trước khi băm

Nếu muốn tạo config hash, cần chuẩn hóa cách biểu diễn trước khi băm. Hai JSON có cùng nội dung nhưng thứ tự key khác nhau không nên tạo hai hash khác nhau chỉ vì định dạng.

Quy trình đơn giản:

1. Giải quyết đầy đủ default và override.
2. Chuẩn hóa kiểu dữ liệu, đơn vị và định dạng số.
3. Loại bỏ trường không ảnh hưởng đến thí nghiệm như thời điểm ghi log, nếu mục tiêu là nhận diện cấu hình.
4. Serialize với thứ tự key ổn định.
5. Băm nội dung đã serialize.

Không tự ý làm tròn số thực trước khi băm nếu các chữ số bị bỏ có thể làm thay đổi hành vi mô hình.

### 4.3. Không đưa bí mật vào manifest

Không ghi mật khẩu, API key, access token, private key hoặc dữ liệu xác thực vào cấu hình báo cáo. Nếu thí nghiệm cần thông tin kết nối, lưu tên biến môi trường hoặc secret reference, không lưu giá trị bí mật. Cấu hình có thể được chia sẻ rộng hơn dữ liệu và credential.

## 5. Ghi nguồn gốc và phiên bản dữ liệu

Kết quả mô hình chỉ có thể được hiểu khi biết dữ liệu đã tạo ra nó. Ghi dataset name là chưa đủ; cần định danh được snapshot và cách snapshot đó được tạo.

Các trường nên ghi:

- dataset_id và dataset_version hoặc snapshot_id.
- Nguồn dữ liệu, ngày trích xuất và khoảng thời gian dữ liệu bao phủ.
- Truy vấn hoặc phiên bản pipeline trích xuất.
- Điều kiện lọc, tiêu chí loại bỏ và quy tắc khử trùng lặp.
- Phiên bản schema và định nghĩa nhãn.
- Số mẫu, số đặc trưng, tỷ lệ lớp và tỷ lệ nhóm.
- Cách xử lý missing values, outlier và dữ liệu không hợp lệ.
- Quyền truy cập hoặc vị trí lưu trữ có kiểm soát.

### 5.1. Snapshot thay cho tên dữ liệu có thể thay đổi

Tên như customer_data_current có thể trỏ tới nội dung khác vào ngày mai. Nên tạo snapshot bất biến hoặc phiên bản dữ liệu có thể khôi phục. Nếu dữ liệu lớn không thể đóng gói thành một file, lưu manifest mô tả các partition, object ID, version ID và checksum của từng phần.

Checksum giúp phát hiện nội dung thay đổi, nhưng không chứng minh dữ liệu được thu thập đúng hoặc đại diện. Để xác minh nguồn gốc, cần cả quy trình tạo dữ liệu, thời điểm và quyền truy cập.

### 5.2. Ghi rõ nhãn và thời điểm quan sát

Với bài toán dự báo, cần ghi:

- Định nghĩa target và cửa sổ quan sát.
- Thời điểm chốt nhãn.
- Quy tắc xử lý nhãn chưa hoàn tất hoặc bị sửa sau đó.
- Phiên bản hướng dẫn gán nhãn.
- Quy trình giải quyết bất đồng giữa người gán nhãn.

Nếu nhãn được cập nhật sau lần chạy, kết quả đánh giá cũ không tự động tương đương với kết quả dùng nhãn mới. Hãy tạo evaluation ID mới và ghi lại phiên bản nhãn.

### 5.3. Quyền riêng tư khi lưu dữ liệu thực nghiệm

Không cần nhúng bản ghi cá nhân vào manifest để truy vết. Hãy lưu ID snapshot, ID partition, checksum và đường dẫn tới kho dữ liệu được kiểm soát. Nếu cần lưu sample ID hoặc dự đoán từng mẫu để điều tra, dùng mã giả danh, giới hạn quyền truy cập và thời hạn lưu trữ phù hợp. Báo cáo chia sẻ rộng nên dùng số liệu tổng hợp.

## 6. Ghi cách chia tập và pipeline đặc trưng

Dataset snapshot cho biết dữ liệu nào đã được dùng; split ID cho biết mẫu nào thuộc train, validation và test.

Manifest cần nêu:

- Chiến lược chia: random, stratified, group-aware hay time-aware.
- Tỷ lệ hoặc kích thước từng tập.
- Seed dùng để tạo split.
- Cột group hoặc thời gian dùng cho split nếu có.
- ID hoặc checksum của danh sách sample ID từng tập.
- Quy tắc xử lý mẫu trùng, mẫu loại bỏ và mẫu không có nhãn.

### 6.1. Không chỉ lưu tỷ lệ chia

Ghi train = 80%, validation = 10%, test = 10% chưa đủ để tái tạo đúng split. Cùng tỷ lệ và seed vẫn có thể tạo kết quả khác nếu thứ tự dữ liệu hoặc phiên bản thư viện thay đổi.

Nếu có thể, hãy lưu split manifest bất biến gồm sample ID hoặc tham chiếu tới partition. Với dữ liệu nhạy cảm, có thể lưu checksum và đường dẫn kiểm soát thay vì sao chép danh sách định danh ra báo cáo.

### 6.2. Ghi rõ các bước tiền xử lý

Các bước như imputation, scaling, encoding, feature selection, dimensionality reduction và resampling đều ảnh hưởng tới kết quả. Ghi tên bước, tham số, thứ tự và phiên bản triển khai.

Đặc biệt, các bước học tham số từ dữ liệu phải được fit trên phần train của từng fold. Ví dụ, StandardScaler phải fit trên train rồi mới transform validation/test. Nếu fit trên toàn bộ dữ liệu trước khi chia, thông tin từ tập đánh giá có thể lọt vào pipeline.

### 6.3. Feature lineage

Với mỗi nhóm đặc trưng quan trọng, ghi:

- Tên và định nghĩa đặc trưng.
- Nguồn cột hoặc nguồn dữ liệu.
- Quy tắc biến đổi và đơn vị.
- Cửa sổ thời gian dùng để tính.
- Phiên bản code tạo đặc trưng.
- Cách xử lý giá trị thiếu và giá trị ngoài miền.

Điều này đặc biệt quan trọng khi feature engineering sử dụng nhiều bảng, nhiều nguồn hoặc dữ liệu thời gian.

## 7. Ghi phiên bản mô hình và artifact

Model artifact là kết quả có thể tải và dùng để dự đoán, ví dụ file trọng số, pipeline đã fit hoặc gói chứa mô hình và tiền xử lý. Báo cáo phải chỉ rõ artifact nào được đánh giá.

Một mô hình triển khai có thể gồm nhiều thành phần:

- Kiến trúc hoặc estimator.
- Trọng số đã huấn luyện.
- Tokenizer hoặc vocabulary.
- Bộ biến đổi đặc trưng đã fit.
- Calibration model.
- Decision threshold hoặc quy tắc hậu xử lý.
- Mapping nhãn và thứ tự class.

Nếu chỉ lưu weights mà bỏ tokenizer, scaler hoặc threshold, người khác có thể tải được mô hình nhưng không tái tạo được dự đoán.

### 7.1. Artifact ID và checksum

Ghi:

- Đường dẫn hoặc URI trong kho artifact.
- Artifact ID hoặc version ID.
- Kích thước file.
- Định dạng và phiên bản serialization.
- SHA-256 checksum.
- Run ID đã tạo artifact.

Checksum có thể tính từ nội dung byte của file. Khi tải artifact để đánh giá hoặc triển khai, tính lại checksum và so sánh với manifest. Nếu khác, không nên giả định đó là cùng một artifact.

Checksum không thay thế chữ ký số hoặc kiểm soát quyền truy cập. Nó giúp phát hiện thay đổi ngoài ý muốn, nhưng người có quyền sửa cả file và manifest vẫn có thể thay đổi cả hai.

### 7.2. Lưu prediction artifact

Để truy ngược metric, nên lưu prediction artifact chứa sample ID, nhãn tham chiếu, predicted label, score hoặc probability và group/time key cần thiết. Kèm evaluation ID, metric code version và checksum.

Với dữ liệu nhạy cảm, lưu prediction artifact trong kho có kiểm soát; báo cáo công khai chỉ nên chứa metric tổng hợp và thông tin đã được phép chia sẻ.

## 8. Ghi mã nguồn và môi trường thực thi

Ngay cả khi cấu hình giống nhau, thay đổi mã nguồn hoặc dependency có thể làm kết quả khác. Báo cáo nên ghi:

| Thành phần | Thông tin cần lưu |
| --- | --- |
| Source code | Git commit hash, branch hoặc release tag |
| Working tree | Clean/dirty; nếu dirty, lưu patch hoặc diff có kiểm soát |
| Dependencies | Lockfile và phiên bản thư viện |
| Runtime | Python/R/Java version, OS và architecture |
| ML framework | Phiên bản scikit-learn, PyTorch, TensorFlow hoặc framework liên quan |
| Hardware | CPU/GPU model, memory và accelerator |
| Numeric stack | CUDA, cuDNN, BLAS hoặc driver khi ảnh hưởng phép tính |
| Execution | Container image digest hoặc environment specification |

### 8.1. Commit hash và working tree

Commit hash xác định nội dung đã commit. Nhưng nếu chạy khi working tree có thay đổi chưa commit, commit hash một mình không đủ mô tả code đã thực thi.

Có hai lựa chọn rõ ràng:

1. Chỉ chạy thực nghiệm từ working tree sạch và ghi commit hash.
2. Nếu có thay đổi chưa commit, ghi dirty = true và lưu patch/diff có kiểm soát cùng checksum.

Không nên chỉ ghi branch name như main vì branch có thể trỏ tới commit khác theo thời gian.

### 8.2. Lockfile và container

File requirements dạng khoảng phiên bản như numpy >= 1.24 chưa khóa môi trường. Lockfile hoặc environment export cần ghi phiên bản cụ thể và dependency bắc cầu.

Container image tag như latest cũng có thể thay đổi. Nếu dùng container, ghi image digest. Với môi trường không thể container hóa, ghi OS, runtime, package lock và các dependency hệ thống quan trọng.

### 8.3. Lưu thông tin môi trường đủ dùng

Không cần đưa toàn bộ log hệ thống vào báo cáo. Hãy giữ thông tin có thể làm thay đổi kết quả hoặc khả năng chạy lại. Các log chi tiết có thể lưu ở nơi khác và liên kết bằng run ID.

## 9. Seed và tính xác định của phép tính

Random seed ảnh hưởng tới:

- Chia train/validation/test.
- Khởi tạo trọng số.
- Xáo trộn dữ liệu và thứ tự batch.
- Data augmentation.
- Lấy mẫu trong thuật toán.
- Tìm kiếm siêu tham số.

Ghi một trường seed chung đôi khi không đủ nếu từng thư viện dùng bộ sinh số ngẫu nhiên riêng.

### 9.1. Ghi các seed riêng

Ví dụ:

~~~yaml
seeds:
  split: 17
  python: 17
  numpy: 17
  framework: 17
  sampler: 29
~~~

Đây là ví dụ minh họa. Các seed thực tế cần phản ánh đúng những bộ sinh số ngẫu nhiên được dùng trong chương trình.

### 9.2. Cùng seed không đảm bảo cùng kết quả

Kết quả có thể khác dù seed giống nhau nếu:

- Phiên bản thư viện hoặc thuật toán thay đổi.
- Thứ tự dữ liệu đầu vào khác.
- Số worker hoặc thứ tự xử lý song song khác.
- GPU kernel hoặc phép toán floating-point không xác định.
- Phần cứng, driver hoặc backend thay đổi.
- Một nguồn ngẫu nhiên khác chưa được seed.

Vì vậy, ghi seed là điều kiện hỗ trợ tái lập, không phải lời hứa kết quả giống từng bit.

### 9.3. Ghi mức sai khác chấp nhận được

Nếu hệ thống không xác định hoàn toàn, hãy định nghĩa trước tiêu chí tương đương, ví dụ:

- Chênh lệch metric không vượt quá một tolerance đã chọn.
- Khoảng tin cậy của nhiều lần chạy có mức chồng lấp hoặc chênh lệch phù hợp với mục tiêu.
- Kết luận lựa chọn mô hình không thay đổi qua các seed được kiểm tra.

Không chọn tolerance sau khi nhìn kết quả chỉ để hợp thức hóa một lần chạy không tái lập.

## 10. Ghi định nghĩa metric và quy trình đánh giá

Tên metric đơn lẻ không đủ để so sánh. Accuracy thường có một cách tính phổ biến, nhưng F1, AUC và các metric tổng hợp có nhiều lựa chọn có thể tạo ra con số khác nhau.

Manifest hoặc evaluation report cần ghi:

- Tên metric và phiên bản code tính metric.
- Bài toán nhị phân, đa lớp hay đa nhãn.
- Positive label hoặc thứ tự class.
- Averaging: binary, micro, macro, weighted hoặc samples.
- Decision threshold và cách chọn threshold.
- Calibration hoặc hậu xử lý đã áp dụng.
- Sample count và số mẫu theo từng lớp/nhóm.
- Cách xử lý missing label, ignored sample và trường hợp không xác định.
- Khoảng tin cậy, phương pháp ước lượng và seed nếu có.

### 10.1. Ghi metric đủ cụ thể

Ví dụ, thay vì ghi F1 = 0,87, hãy ghi:

| Trường | Giá trị minh họa |
| --- | --- |
| Metric | F1-score |
| Task | Multiclass single-label |
| Averaging | Macro |
| Labels | class_0, class_1, class_2 |
| Threshold | argmax trên class probability |
| Evaluation set | split-test-v4 |
| Sample count | 1.200 |
| Confidence interval | Bootstrap percentile 95%, 2.000 resamples |

Với binary classification, cần nêu positive label và threshold. Với regression, cần ghi đơn vị target, cách scale hoặc inverse transform. Với ranking, cần ghi cutoff k và quy tắc xử lý ties nếu metric phụ thuộc thứ hạng.

### 10.2. Lưu kết quả theo từng mẫu

Một file prediction nên có ít nhất:

| Trường | Ý nghĩa |
| --- | --- |
| sample_id | Định danh mẫu đã giả danh |
| y_true | Nhãn tham chiếu |
| y_score | Score/probability của mô hình |
| y_pred | Nhãn dự đoán sau threshold/decision rule |
| group_id | Nhóm cần phân tích, nếu được phép |
| timestamp_key | Mốc thời gian hoặc kỳ dữ liệu, nếu liên quan |

Prediction file là bằng chứng trung gian nối model artifact với metric. Kèm evaluation ID, metric code version và checksum.

Với dữ liệu nhạy cảm, lưu prediction artifact trong kho có kiểm soát; báo cáo công khai chỉ nên chứa metric tổng hợp và thông tin đã được phép chia sẻ.

### 10.3. Tách metric chọn mô hình và metric test cuối

Validation metric có thể được dùng để chọn siêu tham số, threshold hoặc mô hình. Test metric nên được tính sau khi đã khóa các quyết định đó. Báo cáo cần ghi rõ tập nào được dùng để lựa chọn và tập nào chỉ dùng để đánh giá cuối.

Nếu test được xem nhiều lần để chọn mô hình, phải ghi nhận việc đó và không trình bày test như một đánh giá cuối độc lập.

## 11. Manifest thực nghiệm dạng JSON

Manifest nên có schema version để thay đổi cấu trúc có kiểm soát. Ví dụ sau minh họa một lần chạy phân loại; các ID, đường dẫn, hash và số liệu đều là dữ liệu giả định. Các chuỗi checksum chỉ minh họa định dạng, không phải hash của artifact thực:

~~~json
{
  "schema_version": "1.0",
  "experiment_id": "support-risk-classification-v2",
  "run_id": "run-2026-12-15-001",
  "parent_run_id": null,
  "created_at_utc": "2026-12-15T10:00:00Z",
  "task": {
    "type": "multiclass_classification",
    "target": "risk_category",
    "class_labels": ["low", "medium", "high"]
  },
  "data": {
    "dataset_id": "support-tickets",
    "snapshot_id": "snapshot-2026-11-30",
    "snapshot_manifest_uri": "artifact://datasets/snapshot-2026-11-30/manifest.json",
    "snapshot_manifest_sha256": "4444444444444444444444444444444444444444444444444444444444444444",
    "schema_version": "3",
    "label_version": "2",
    "split": {
      "split_id": "stratified-split-v4",
      "strategy": "stratified",
      "seed": 17,
      "train_count": 8400,
      "validation_count": 1200,
      "test_count": 1200,
      "manifest_uri": "artifact://splits/stratified-split-v4.json",
      "sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
    }
  },
  "features": {
    "feature_schema_version": "5",
    "preprocessing_version": "prep-2026-04",
    "fit_scope": "train_only"
  },
  "model": {
    "family": "logistic_regression",
    "artifact_uri": "artifact://models/run-2026-12-15-001/model.joblib",
    "artifact_sha256": "abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789",
    "artifact_format": "joblib"
  },
  "effective_config": {
    "C": 1.0,
    "class_weight": "balanced",
    "max_iter": 2000,
    "decision_rule": "argmax",
    "seed": 17
  },
  "config_sha256": "5555555555555555555555555555555555555555555555555555555555555555",
  "source": {
    "git_commit": "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2",
    "working_tree": "clean",
    "dependency_lock_uri": "artifact://environments/lockfile.txt",
    "dependency_lock_sha256": "1111111111111111111111111111111111111111111111111111111111111111"
  },
  "environment": {
    "python": "3.12.1",
    "scikit_learn": "1.6.1",
    "os": "linux-x86_64",
    "container_digest": "sha256:2222222222222222222222222222222222222222222222222222222222222222"
  },
  "evaluation": {
    "evaluation_id": "eval-run-2026-12-15-001-test",
    "split": "test",
    "metric": "macro_f1",
    "averaging": "macro",
    "prediction_uri": "artifact://predictions/run-2026-12-15-001-test.parquet",
    "prediction_sha256": "3333333333333333333333333333333333333333333333333333333333333333",
    "sample_count": 1200,
    "bootstrap": {
      "method": "percentile",
      "resamples": 2000,
      "seed": 91
    }
  },
  "results": {
    "accuracy": 0.914,
    "macro_f1": 0.872,
    "macro_f1_ci_95": [0.851, 0.891]
  }
}
~~~

### 11.1. Ý nghĩa các nhóm trường

- schema_version cho biết cách diễn giải manifest.
- experiment_id gom các lần chạy cùng câu hỏi; run_id phân biệt từng lần thực thi.
- data và split xác định dữ liệu, nhãn và các mẫu thuộc từng tập.
- features mô tả phiên bản pipeline tạo đặc trưng.
- model xác định artifact được đánh giá và checksum của nó.
- effective_config lưu giá trị thực tế đã dùng.
- source và environment xác định mã nguồn cùng môi trường.
- evaluation liên kết metric với prediction artifact và quy tắc tính.
- results lưu số liệu đã công bố.

Manifest thực tế có thể bổ sung các trường phù hợp như group metrics, calibration, hardware, training logs hoặc parent run. Không được xóa các trường quan trọng chỉ để làm manifest ngắn hơn.

### 11.2. Manifest không thay thế artifact

Manifest chỉ trỏ tới dữ liệu và artifact. Nó không thay thế model file, prediction file, split manifest hoặc dependency lockfile. Những tài nguyên này phải được lưu trong kho có kiểm soát, có chính sách retention và có thể phân giải từ URI.

### 11.3. Schema và kiểm tra hợp lệ

Nên định nghĩa schema JSON hoặc JSON Schema cho manifest. Kiểm tra các trường bắt buộc, kiểu dữ liệu, định dạng timestamp, checksum, URI và quan hệ giữa các ID trước khi đánh dấu một run hoàn tất.

Ví dụ: evaluation.sample_count phải khớp số dòng prediction sau khi áp dụng quy tắc lọc đã ghi; model.artifact_sha256 phải được tính từ đúng artifact_uri; evaluation.split phải tham chiếu một split đã tồn tại.

## 12. Tính checksum và lưu manifest bằng Python

Checksum SHA-256 cho phép kiểm tra file artifact có còn nguyên nội dung hay không. Đoạn mã sau đọc file theo từng khối để không cần nạp toàn bộ file lớn vào bộ nhớ:

~~~python
import hashlib
import json
from pathlib import Path


def sha256_file(path, chunk_size=1024 * 1024):
    digest = hashlib.sha256()
    with Path(path).open("rb") as file_obj:
        while True:
            chunk = file_obj.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def stable_json_bytes(value):
    # Đây là cách chuẩn hóa đơn giản trong cùng môi trường Python.
    # Nếu nhiều ngôn ngữ cần tạo cùng hash, hãy dùng canonical JSON
    # và quy tắc chuẩn hóa số/Unicode thống nhất.
    text = json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return text.encode("utf-8")


def sha256_config(config):
    return hashlib.sha256(stable_json_bytes(config)).hexdigest()


model_path = Path("artifacts/model.joblib")
config = {
    "C": 1.0,
    "class_weight": "balanced",
    "max_iter": 2000,
    "seed": 17,
}

manifest = {
    "run_id": "run-2026-12-15-001",
    "effective_config": config,
    "config_sha256": sha256_config(config),
    "model_artifact": {
        "path": str(model_path),
        "sha256": sha256_file(model_path),
        "size_bytes": model_path.stat().st_size,
    },
}

Path("artifacts/manifest.json").write_text(
    json.dumps(
        manifest,
        ensure_ascii=False,
        indent=2,
        sort_keys=True,
    ),
    encoding="utf-8",
)
~~~

Đoạn mã giả định artifact đã tồn tại và thư mục đích đã được tạo. Trong dự án thực tế, cần ghi URI bất biến của kho artifact thay vì chỉ dựa vào đường dẫn tương đối trên máy cá nhân.

### 12.1. Kiểm tra checksum khi đọc lại

~~~python
expected = manifest["model_artifact"]["sha256"]
actual = sha256_file(manifest["model_artifact"]["path"])

if actual != expected:
    raise RuntimeError("Model artifact checksum mismatch")
~~~

Nếu checksum không khớp, cần dừng bước đánh giá/triển khai và điều tra artifact bị thay đổi, tải sai phiên bản hoặc lỗi lưu trữ. Không cập nhật expected hash để che đi sự không khớp trước khi xác định nguyên nhân.

### 12.2. Giới hạn của hash cấu hình

Config hash chỉ nhận diện nội dung cấu hình sau khi chuẩn hóa. Nó không chứng minh code thực sự đã sử dụng cấu hình đó. Cần ghi effective config từ runtime, lưu log khởi tạo và liên kết với run ID.

Tham số cần được chuyển về kiểu JSON ổn định trước khi serialize. Ví dụ, không đưa trực tiếp đối tượng Path, NumPy scalar, timestamp tùy biến hoặc giá trị NaN/Infinity vào cấu hình nếu chưa định nghĩa cách biểu diễn. Nếu các ngôn ngữ khác nhau phải tính cùng config hash, dùng một chuẩn canonical JSON và quy tắc số thực/Unicode thống nhất; sort_keys trong ví dụ chỉ bảo đảm thứ tự key trong cách serialize Python này.

Hash file cũng không xác minh nguồn gốc đáng tin cậy nếu không có kiểm soát quyền ghi hoặc chữ ký. Với hệ thống yêu cầu kiểm toán cao, có thể bổ sung chữ ký số, quyền truy cập theo vai trò và nhật ký bất biến.

## 13. Viết báo cáo cho con người

Manifest có cấu trúc nhưng không thay thế phần giải thích. Một báo cáo tốt nên giúp người đọc hiểu câu hỏi, cách thực hiện, kết quả, giới hạn và cách kiểm tra lại.

### 13.1. Cấu trúc báo cáo gợi ý

| Phần | Nội dung |
| --- | --- |
| Mục tiêu | Câu hỏi thực nghiệm và giả thuyết |
| Phạm vi | Quần thể, bài toán, target và điều kiện áp dụng |
| Dữ liệu | Snapshot, nhãn, split, số mẫu và giới hạn |
| Phương pháp | Feature pipeline, model family, training procedure |
| Cấu hình | Effective config, seed và các override |
| Môi trường | Commit, dependencies, runtime, hardware |
| Đánh giá | Evaluation ID, metric definition, threshold và CI |
| Kết quả | Metric, so sánh baseline và phân tích lỗi |
| Khả năng tái lập | Artifact, manifest, checksum và hướng dẫn replay |
| Giới hạn | Nguồn bất định, thiếu dữ liệu, nondeterminism và phạm vi khái quát |

### 13.2. Đặt run ID ngay cạnh kết quả

Ví dụ bảng kết quả:

| Run ID | Model | Dataset snapshot | Config hash | Accuracy | Macro-F1 |
| --- | --- | --- | --- | ---: | ---: |
| run-2026-12-15-001 | Logistic Regression | snapshot-2026-11-30 | cfg-7b21 | 0,914 | 0,872 |
| run-2026-12-15-002 | Random Forest | snapshot-2026-11-30 | cfg-8c42 | 0,921 | 0,879 |

Các giá trị trên chỉ là minh họa. Mỗi hàng phải dẫn tới manifest và prediction artifact tương ứng. Không nên đặt một con số trong bảng mà không xác định được run ID tạo ra nó.

### 13.3. Viết kết luận có giới hạn

Kết luận nên nêu:

- Kết quả nào được quan sát.
- Mức chênh lệch so với baseline.
- Khoảng tin cậy hoặc độ biến thiên giữa các seed.
- Nhóm hoặc tình huống nào có lỗi đáng chú ý.
- Kết quả áp dụng cho quần thể và điều kiện nào.
- Điều gì chưa được kiểm tra.

Tránh kết luận “mô hình tốt hơn” nếu chỉ có một metric hoặc một lần chạy. Nêu rõ tốt hơn theo metric nào, trên tập nào và với chi phí nào.

## 14. So sánh hai lần chạy và tìm nguyên nhân thay đổi

Khi metric thay đổi, đừng chỉ so sánh hai bảng kết quả. Hãy diff các thành phần trong manifest theo thứ tự từ dữ liệu tới môi trường:

1. Dataset snapshot và label version.
2. Split ID và sample count.
3. Feature schema và preprocessing version.
4. Model artifact và effective configuration.
5. Source commit và dependency lock.
6. Seed, runtime, hardware và execution settings.
7. Evaluation ID, metric definition và prediction artifact.

### 14.1. Ma trận thay đổi

| Thành phần | Run A | Run B | Có thể ảnh hưởng |
| --- | --- | --- | --- |
| Dataset snapshot | ds-v4 | ds-v4 | Không đổi |
| Split ID | split-17 | split-17 | Không đổi |
| Feature pipeline | prep-v3 | prep-v4 | Có |
| Model config | C = 1,0 | C = 0,5 | Có |
| Source commit | commit-A | commit-B | Có |
| Seed | 17 | 17 | Không đổi |
| Metric | macro-F1 | macro-F1 | Không đổi |

Trong ví dụ, không thể quy toàn bộ thay đổi metric cho C vì feature pipeline và code cũng thay đổi. Muốn xác định tác động của regularization, cần một thí nghiệm kiểm soát chỉ thay cấu hình đó.

### 14.2. Thí nghiệm một yếu tố và thí nghiệm nhiều yếu tố

Nếu muốn kiểm tra một giả thuyết cụ thể, giữ các yếu tố khác cố định và thay đổi một yếu tố chính. Khi nghiên cứu tương tác giữa nhiều yếu tố, thiết kế factorial hoặc ablation có chủ đích và ghi rõ ma trận thí nghiệm.

Không nên chọn kết quả tốt nhất từ nhiều lần chạy rồi chỉ báo cấu hình thắng mà bỏ qua số lần thử. Quá trình tìm kiếm siêu tham số cũng là một phần của provenance.

### 14.3. Nhật ký quyết định

Ngoài cấu hình máy đọc được, nên có decision log ngắn ghi:

- Ai hoặc quy trình nào đã chọn cấu hình.
- Dựa trên evaluation ID nào.
- Vì sao chọn threshold hoặc metric đó.
- Những phương án đã thử.
- Ngày và người phê duyệt quyết định, nếu quy trình yêu cầu.

Decision log giúp hiểu lý do của các lựa chọn không thể suy ra chỉ từ tham số.

## 15. Kiểm tra khả năng tái lập và xử lý lỗi truy vết

Một thực nghiệm chưa thể gọi là có thể tái lập chỉ vì manifest tồn tại. Cần thực hiện một lần replay có kiểm soát.

### 15.1. Quy trình replay

1. Lấy run ID từ báo cáo.
2. Tải manifest và xác thực schema.
3. Tải dataset snapshot và split manifest.
4. Kiểm tra checksum các artifact đầu vào.
5. Khôi phục source commit và dependency lock.
6. Tạo môi trường thực thi phù hợp.
7. Đọc effective config và seed.
8. Chạy lại training/evaluation theo đúng giai đoạn cần kiểm tra.
9. So sánh artifact, prediction và metric với lần chạy gốc.
10. Ghi kết quả replay bằng run ID mới, liên kết parent_run_id với run gốc.

Không ghi đè manifest gốc bằng kết quả replay. Run replay là một lần thực thi mới và cần được lưu riêng.

### 15.2. Phân biệt lỗi truy vết và sai khác hợp lệ

| Quan sát | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Checksum model khác | Artifact bị thay hoặc tải sai | Kiểm tra URI, version và checksum |
| Số mẫu test khác | Snapshot/split hoặc bộ lọc khác | So sánh split manifest và sample count |
| Metric khác nhưng prediction giống | Metric code, averaging hoặc threshold khác | So sánh evaluation definition |
| Prediction khác, config giống | Code, dependency, seed hoặc runtime khác | Diff source/environment và kiểm tra nondeterminism |
| Kết quả dao động giữa seed | Biến thiên lấy mẫu/huấn luyện | Chạy nhiều seed và báo phân phối |
| Không thể khôi phục môi trường | Lockfile hoặc artifact môi trường thiếu | Bổ sung dependency lock/container digest |

Không phải mọi sai khác đều là lỗi. Với thuật toán ngẫu nhiên hoặc phần cứng không xác định, sai khác nhỏ có thể hợp lệ nếu nằm trong tolerance đã định và kết luận thống kê vẫn ổn định.

### 15.3. Quản lý retention và quyền truy cập

Quy định thời gian lưu cho manifest, log, prediction, model artifact và dataset snapshot. Các artifact lớn hoặc chứa dữ liệu nhạy cảm có thể có chính sách lưu trữ khác nhau, nhưng liên kết truy vết phải cho biết tài nguyên nào đã hết hạn hoặc không còn truy cập được.

Manifest nên được lưu ở nơi có versioning hoặc cơ chế chống sửa đổi ngoài ý muốn. Phân quyền theo vai trò; người đọc báo cáo không nhất thiết cần quyền tải dữ liệu thô hoặc prediction từng cá nhân.

## 16. Quy trình thiết kế báo cáo có thể truy ngược

1. **Xác định câu hỏi:** mục tiêu, giả thuyết, baseline và metric chính.
2. **Định danh thực nghiệm:** tạo experiment ID và run ID duy nhất.
3. **Đóng băng dữ liệu:** lưu snapshot, schema, label version và nguồn dữ liệu.
4. **Định danh split:** lưu chiến lược chia, seed, sample count và split manifest.
5. **Định phiên bản pipeline:** lưu feature schema và các bước preprocessing.
6. **Ghi cấu hình hiệu lực:** hợp nhất default, file config và override.
7. **Ghi mã và môi trường:** commit, working tree, dependency lock, runtime và hardware.
8. **Huấn luyện và lưu artifact:** model ID, URI, checksum và parent run.
9. **Đánh giá có truy vết:** prediction artifact, evaluation ID, metric definition, threshold và CI.
10. **Tạo manifest:** xác thực schema và các quan hệ ID.
11. **Viết báo cáo:** liên kết từng bảng kết quả với run ID, manifest và artifact.
12. **Replay và lưu bằng chứng:** chạy lại theo mức cam kết, ghi sai khác và giới hạn.

### 16.1. Checklist trước khi công bố

- Mỗi bảng hoặc metric có run ID rõ ràng?
- Run ID dẫn tới manifest bất biến?
- Manifest có schema version và experiment ID?
- Effective config đã bao gồm default và override?
- Dataset snapshot, label version và split manifest đã được lưu?
- Feature pipeline có phiên bản và fit scope rõ ràng?
- Model artifact và prediction artifact có URI cùng checksum?
- Source commit có ghi trạng thái working tree?
- Dependency lock và môi trường thực thi có thể khôi phục?
- Các seed và nguồn ngẫu nhiên có được ghi?
- Metric definition, averaging, threshold và sample count có đầy đủ?
- Khoảng tin cậy và mức biến thiên có được báo khi cần?
- Không có secret hoặc dữ liệu cá nhân không cần thiết trong manifest?
- Có phân biệt kết quả validation với test cuối?
- Có thể truy cập các artifact theo chính sách quyền và retention?

## 17. Bài tập tự luyện

Các bài tập độc lập. Hãy tự giải trước khi xem phần tự đối chiếu.

**Bài 1 — Truy vết.** Một báo cáo ghi macro-F1 = 0,87 nhưng không có run ID, dataset version hoặc metric definition. Nêu ít nhất bốn thông tin cần bổ sung để người khác kiểm tra kết quả.

**Bài 2 — Run ID và config hash.** Hai lần chạy có cùng effective config nhưng seed khác nhau. Chúng có nên có cùng run ID và config hash không? Giải thích.

**Bài 3 — Effective config.** File cấu hình đặt learning_rate = 0,01 nhưng dòng lệnh override thành 0,001. Manifest nên lưu giá trị nào? Vì sao?

**Bài 4 — Dữ liệu.** Vì sao chỉ ghi tên dataset là customer_data_latest không đủ để tái lập?

**Bài 5 — Checksum.** SHA-256 của model artifact thay đổi sau khi tải lại. Nêu ba việc cần kiểm tra trước khi đánh giá hoặc triển khai.

**Bài 6 — Seed.** Vì sao cùng seed chưa đảm bảo kết quả giống từng bit trên hai máy khác nhau?

**Bài 7 — Metric.** Hai báo cáo đều ghi F1 = 0,84. Một báo cáo dùng macro-F1, báo cáo kia dùng weighted-F1. Có thể so sánh trực tiếp không? Cần ghi thêm gì?

**Bài 8 — Replay.** Khi chạy lại, prediction giống nhau nhưng metric khác. Hãy nêu những thành phần cần kiểm tra.

**Bài 9 — Decision log.** Vì sao cần ghi lý do chọn threshold hoặc cấu hình, ngoài việc lưu giá trị tham số?

### Tự đối chiếu đáp án

1. Bổ sung run ID, dataset snapshot/version, split ID và số mẫu, metric definition (macro averaging và class labels), model artifact ID/checksum, source commit và effective config.
2. Mỗi lần thực thi cần run ID riêng. Config hash có thể giống nhau nếu cấu hình hiệu lực giống hệt và seed được quản lý riêng; nếu seed nằm trong config hiệu lực thì hash sẽ khác. Manifest cần ghi rõ quy ước.
3. Lưu learning_rate = 0,001 vì đó là giá trị thực sự được dùng; có thể ghi thêm nguồn override để giải thích.
4. Tên latest có thể trỏ tới dữ liệu khác theo thời gian. Cần snapshot/version bất biến, schema, nhãn, thời điểm trích xuất và quy tắc lọc.
5. Xác minh URI/version tải về, tính lại checksum từ file gốc trong kho, kiểm tra lỗi truyền/tải và lịch sử thay thế artifact. Chỉ dùng file sau khi xác nhận đúng phiên bản.
6. Thứ tự dữ liệu, phiên bản thư viện, phép tính song song, GPU kernel, driver hoặc nguồn ngẫu nhiên chưa seed có thể khác.
7. Không. Macro-F1 cho trọng số ngang nhau giữa lớp; weighted-F1 cân theo support. Cần ghi averaging, danh sách class, tập đánh giá và cách xử lý class thiếu.
8. Kiểm tra metric code/version, averaging, label order, threshold, ignored samples, sample filtering và evaluation manifest.
9. Giá trị tham số không cho biết vì sao chọn nó hoặc dựa trên bằng chứng nào. Decision log liên kết quyết định với validation run, mục tiêu nghiệp vụ và phương án đã cân nhắc.

## Ghi nhớ

Báo cáo truy ngược được phải liên kết metric với prediction artifact, evaluation definition, tập đánh giá, model artifact, effective config, source commit, dependency và dataset snapshot. Mỗi lần chạy có run ID riêng; config hash, split ID và checksum phục vụ các vai trò khác nhau. Cần lưu cấu hình sau khi áp dụng default/override, phiên bản nhãn và pipeline đặc trưng, môi trường, seed, metric definition và khoảng bất định. Manifest máy đọc được giúp kiểm tra quan hệ giữa các artifact; báo cáo cho con người giải thích câu hỏi, kết quả và giới hạn. Hãy replay có kiểm soát, lưu run mới thay vì ghi đè run cũ, bảo vệ bí mật/dữ liệu cá nhân và chỉ công bố kết luận trong phạm vi dữ liệu cùng điều kiện đã đánh giá.
