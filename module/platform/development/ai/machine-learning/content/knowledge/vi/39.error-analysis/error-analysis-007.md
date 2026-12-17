# Phát hiện shortcut, leakage và quy luật không bền vững

Một mô hình có thể đạt điểm rất cao trên tập kiểm tra nhưng vẫn thất bại khi triển khai. Nguyên nhân đôi khi không nằm ở việc mô hình chưa đủ phức tạp, mà ở việc nó đã học một tín hiệu dễ, tình cờ hoặc không hợp lệ thay cho quy luật cần thiết.

Ví dụ, mô hình phân loại ảnh động vật có thể dựa vào nền tuyết để dự đoán gấu Bắc Cực thay vì nhận diện hình dạng con vật. Một mô hình đọc ảnh X-quang có thể dựa vào ký hiệu của bệnh viện hoặc dấu đánh dấu trên ảnh. Một mô hình dự báo rời bỏ dịch vụ có thể sử dụng cột chỉ được cập nhật sau khi khách hàng đã rời bỏ. Các mô hình này có thể đạt metric tốt trong dữ liệu hiện tại nhưng dễ sai khi nền ảnh, bệnh viện hoặc quy trình dữ liệu thay đổi.

Bài này phân biệt ba hiện tượng:

- **Shortcut learning:** mô hình dựa vào tín hiệu dễ khai thác để đạt mục tiêu huấn luyện, dù tín hiệu đó không đại diện tốt cho năng lực cần học.
- **Spurious correlation:** tương quan giữa một đặc trưng và target xuất hiện trong dữ liệu quan sát nhưng không ổn định qua môi trường hoặc điều kiện mới.
- **Data leakage:** thông tin không được phép đã ảnh hưởng đến quá trình fit, lựa chọn hoặc đánh giá mô hình, khiến kết quả lạc quan giả tạo.

Ba hiện tượng có thể xuất hiện cùng nhau nhưng không đồng nghĩa. Một shortcut có thể khai thác tương quan giả; leakage có thể tạo ra shortcut cực mạnh; một tương quan không bền vững cũng có thể không phải leakage nếu nó thực sự có sẵn tại thời điểm dự đoán. Cần xác định chính xác cơ chế trước khi sửa.

Trong mô-đun **AI_MACHINE_LEARNING**, bài này trình bày cách phát hiện các tín hiệu mong manh, kiểm tra tính hợp lệ của dữ liệu, thiết kế phép thử theo nhóm và miền, và xác nhận mô hình có dựa vào quy luật phù hợp với mục tiêu triển khai hay không.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt shortcut learning, spurious correlation và data leakage.
2. Nhận diện các proxy, metadata và dấu hiệu bề mặt có thể thay thế tín hiệu mục tiêu.
3. Phân loại các dạng leakage theo thời gian, target, nhóm, trùng lặp và preprocessing.
4. Dùng baseline chỉ có proxy, feature ablation và subgroup evaluation để phát hiện shortcut.
5. Thiết kế counterfactual tests và domain holdout để kiểm tra độ bền.
6. Phân tích vì sao random split có thể che giấu quy luật không bền vững.
7. Chọn biện pháp khắc phục phù hợp với nguyên nhân đã được xác nhận.
8. Báo cáo bằng chứng, giới hạn và regression tests sau khi sửa.

## 1. Ba hiện tượng cần phân biệt

### 1.1. Shortcut learning

Shortcut learning xảy ra khi mô hình tìm được một đặc trưng dễ sử dụng để giảm loss, dù đặc trưng đó không phản ánh năng lực hoặc quan hệ mà người thiết kế muốn mô hình học.

Ví dụ:

- Phân loại ảnh chó/mèo bằng màu nền hoặc watermark của bộ sưu tập.
- Phát hiện bệnh bằng dấu đánh dấu do một bệnh viện đặt trên ảnh.
- Nhận diện vật thể dựa vào vị trí cố định trong ảnh vì dữ liệu huấn luyện luôn chụp ở cùng góc.
- Dự đoán chất lượng sản phẩm bằng ID dây chuyền thay vì đặc trưng của sản phẩm.

Mô hình không nhất thiết “biết” shortcut là sai. Nếu shortcut dự đoán target tốt trên train và validation, thuật toán tối ưu có thể khai thác nó.

### 1.2. Spurious correlation

Spurious correlation là mối liên hệ thống kê giữa feature và target không phản ánh một quy luật ổn định trong các môi trường cần triển khai.

Ví dụ, trong tập ảnh huấn luyện, ảnh có tuyết thường chứa gấu Bắc Cực. Nền tuyết tương quan với nhãn gấu Bắc Cực, nhưng nếu hệ thống gặp ảnh gấu trên nền cỏ hoặc ảnh động vật khác trên tuyết, tương quan này có thể không còn đúng.

Một tương quan không nhất thiết là vô dụng. Proxy có thể hữu ích trong môi trường hiện tại. Vấn đề xuất hiện khi ta dựa vào nó như một quy luật bền vững mà không kiểm tra điều kiện thay đổi.

### 1.3. Data leakage

Data leakage xảy ra khi thông tin mà mô hình không được phép sử dụng tại thời điểm dự đoán hoặc đánh giá lại lọt vào quy trình.

Ví dụ:

- Dùng cột ngày hủy tài khoản để dự đoán khách hàng sẽ hủy trong tương lai.
- Fit scaler hoặc feature selector trên toàn bộ dữ liệu trước khi chia train/test.
- Các bản ghi gần trùng hoặc cùng bệnh nhân xuất hiện ở cả train và test khi mục tiêu là đánh giá trên bệnh nhân mới.
- Dùng nhãn test để chọn threshold hoặc siêu tham số.

Leakage làm phép đánh giá không còn mô phỏng đúng tình huống triển khai. Một mô hình có thể không chỉ học shortcut mà còn nhận được thông tin tương lai hoặc thông tin từ tập đánh giá.

### 1.4. Bảng phân biệt

| Hiện tượng | Bản chất | Ví dụ | Dấu hiệu kiểm tra |
| --- | --- | --- | --- |
| Shortcut learning | Mô hình dựa vào tín hiệu dễ nhưng mong manh | Nhận diện lớp qua nền ảnh | Model chỉ dùng nền vẫn đạt điểm cao |
| Spurious correlation | Quan hệ feature-target không ổn định | ID bệnh viện tương quan với nhãn bệnh | Hiệu quả giảm khi giữ riêng bệnh viện |
| Data leakage | Thông tin không hợp lệ lọt vào quy trình | Feature được ghi sau kết quả | Audit timestamp hoặc split làm metric giảm mạnh |

Một trường hợp có thể mang cả ba nhãn. Ví dụ, một cột trạng thái được cập nhật sau sự kiện là leakage; mô hình dựa gần như hoàn toàn vào cột đó là shortcut; mối tương quan giữa cột trạng thái và target sẽ biến mất nếu dự đoán trước thời điểm cập nhật.

## 2. Vì sao mô hình học tín hiệu mong manh?

### 2.1. Tối ưu loss không đồng nghĩa học đúng khái niệm

Thuật toán thường tối ưu một hàm loss trên dữ liệu quan sát. Nếu một proxy rẻ và tương quan mạnh với target, mô hình có thể dùng proxy để đạt loss thấp mà không cần học cấu trúc phức tạp hơn.

Giả sử target Y liên hệ với tín hiệu mục tiêu Z và proxy S:

\[
P(Y\mid S)\ \text{có thể rất mạnh trong train},
\]

nhưng khi môi trường thay đổi:

\[
P_{train}(Y\mid S)\neq P_{new}(Y\mid S).
\]

Nếu mô hình phụ thuộc chủ yếu vào S, hiệu quả sẽ giảm khi mối liên hệ này thay đổi.

### 2.2. Dữ liệu thường chứa dấu hiệu của quy trình thu thập

Feature có thể mã hóa:

- Thiết bị hoặc camera.
- Bệnh viện, cửa hàng hoặc chi nhánh.
- Người gán nhãn.
- Phiên bản phần mềm.
- Quy trình chụp, cắt, nén hoặc xử lý ảnh.
- Thời điểm thu thập hoặc chính sách kinh doanh.

Những dấu hiệu này đôi khi tương quan với target vì cách dữ liệu được lấy mẫu, không phải vì chúng là cơ chế mục tiêu.

### 2.3. Shortcut có thể xuất hiện trong nhiều dạng dữ liệu

| Dạng dữ liệu | Shortcut có thể gặp |
| --- | --- |
| Ảnh | Nền, watermark, viền ảnh, ánh sáng, góc chụp |
| Văn bản | Từ khóa mẫu, boilerplate, dấu câu, tên nguồn |
| Bảng | ID, mã vùng, cột hậu nghiệm, missingness do quy trình |
| Âm thanh | Nhiễu nền, micro, codec, phòng thu |
| Chuỗi thời gian | Timestamp, lịch vận hành, dữ liệu tương lai |
| Đồ thị | Node ID, cấu trúc split, cạnh được tạo sau target |

Shortcut không chỉ là vấn đề deep learning. Bất kỳ mô hình nào cũng có thể khai thác feature proxy hoặc rò rỉ.

## 3. Taxonomy các tín hiệu đáng nghi

### 3.1. Metadata và ID

Các trường như user ID, product ID, hospital ID, device ID hoặc source ID có thể giúp mô hình ghi nhớ nhóm và quy trình thu thập.

Chúng đáng nghi khi:

- ID có cardinality cao.
- ID tương quan mạnh với nhãn do cách lấy mẫu.
- Train và test chia ngẫu nhiên theo dòng nên cùng ID xuất hiện ở cả hai.
- Production sẽ gặp ID mới hoặc nhóm mới.

Không phải mọi ID đều phải loại bỏ. ID có thể hợp lệ nếu mục tiêu là dự đoán cho các thực thể đã biết và hệ thống có cơ chế quản lý ID đó. Phải xác định rõ mục tiêu triển khai.

### 3.2. Timestamp và thứ tự sự kiện

Timestamp có thể mã hóa mùa vụ hoặc lịch vận hành hợp lệ. Nhưng nó cũng có thể tiết lộ:

- Target được tạo trước hay sau một mốc.
- Một chiến dịch chỉ xảy ra sau khi sự kiện đã được xác nhận.
- Thời điểm nhãn được cập nhật.
- Thứ tự mẫu bị trộn sai khi chia train/test.

Cần phân biệt timestamp có sẵn tại thời điểm dự đoán với timestamp được ghi sau kết quả.

### 3.3. Background và acquisition artifacts

Trong ảnh hoặc âm thanh, tín hiệu nền có thể phản ánh nguồn thu thập:

- Watermark hoặc marker.
- Màu nền, khung ảnh, padding.
- Nhiễu thiết bị hoặc microphone.
- Độ phân giải, codec, ánh sáng.

Nếu mỗi lớp được thu thập từ một nguồn riêng, mô hình có thể phân loại nguồn thay vì nội dung.

### 3.4. Missingness như một proxy

Giá trị thiếu đôi khi chứa thông tin. Ví dụ, một trường chỉ được điền sau khi nhân viên xác minh giao dịch. Mô hình có thể dựa vào việc trường đó thiếu hay có để suy ra nhãn.

Missingness không tự động là leakage. Cần hỏi:

- Trường đó có được biết tại thời điểm dự đoán không?
- Cơ chế thiếu có ổn định qua nguồn và thời gian không?
- Việc thiếu phản ánh quy trình gán nhãn hoặc xử lý target không?
- Khi quy trình thay đổi, quan hệ này có còn đúng không?

### 3.5. Feature hậu nghiệm hoặc proxy gần target

Các trường như trạng thái cuối cùng, mã xử lý, số tiền hoàn trả sau khiếu nại hoặc kết quả kiểm tra sau sự kiện thường đáng nghi nếu mục tiêu là dự đoán trước sự kiện.

Một feature có thể rất hữu ích cho mô tả sau sự kiện nhưng không hợp lệ cho dự báo trước sự kiện. Mốc thời gian dự đoán phải được định nghĩa trước khi chọn feature.

## 4. Các dạng data leakage thường gặp

### 4.1. Target leakage

Target leakage xảy ra khi feature chứa trực tiếp hoặc gián tiếp thông tin của target, hoặc được tạo sau khi target đã xảy ra.

Ví dụ:

- Dự đoán vỡ nợ nhưng dùng cột trạng thái thu hồi nợ.
- Dự đoán khách hàng rời bỏ trong 30 ngày tới nhưng dùng ngày đóng tài khoản.
- Dự đoán bệnh trước xét nghiệm nhưng dùng kết quả xét nghiệm sau chẩn đoán.

Kiểm tra bằng cách xác định prediction time, feature availability time và target window. Mỗi feature phải có timestamp chứng minh nó đã tồn tại trước hoặc tại thời điểm dự đoán.

### 4.2. Train-test contamination

Train-test contamination xảy ra khi thông tin từ test ảnh hưởng đến quá trình fit hoặc lựa chọn:

- Chọn feature bằng toàn bộ target trước khi split.
- Fit imputer, scaler hoặc PCA trên toàn bộ dữ liệu.
- Chọn threshold sau khi xem test labels.
- Lặp đi lặp lại điều chỉnh mô hình dựa trên test score.

Giải pháp là chia dữ liệu trước và đặt các bước học từ dữ liệu bên trong pipeline hoặc inner validation.

### 4.3. Duplicate và near-duplicate leakage

Các mẫu giống hệt hoặc gần giống có thể xuất hiện ở train và test:

- Ảnh cùng video frame hoặc cùng bệnh nhân.
- Bản ghi được copy giữa các kỳ.
- Văn bản gần trùng từ cùng mẫu template.
- Cửa sổ thời gian chồng lấn mạnh.

Mô hình có thể ghi nhớ nội dung gần trùng và tạo test score cao giả tạo. Cần phát hiện duplicate, xác định đơn vị độc lập và chia theo group phù hợp.

### 4.4. Group leakage

Group leakage xảy ra khi các mẫu của cùng thực thể xuất hiện ở cả train và test trong khi mục tiêu là tổng quát hóa sang thực thể mới.

Ví dụ:

- Nhiều ảnh của một bệnh nhân.
- Nhiều giao dịch của một khách hàng.
- Nhiều bản ghi của một thiết bị.
- Nhiều phiên của cùng người dùng.

Dùng GroupKFold, GroupShuffleSplit hoặc splitter có nhóm phù hợp với mục tiêu. Nếu mục tiêu là dự báo tương lai cho khách hàng đã biết, nên mô phỏng thời gian thay vì mặc định giữ toàn bộ khách hàng ở một phía.

### 4.5. Temporal leakage

Temporal leakage xuất hiện khi thông tin tương lai ảnh hưởng đến train hoặc feature:

- Random split cho chuỗi thời gian.
- Rolling statistic không shift nên chứa target hiện tại.
- Feature tổng hợp bằng toàn bộ chuỗi, bao gồm tương lai.
- Nhãn sự kiện chưa đủ thời gian trưởng thành bị xem là negative.
- Dữ liệu được hiệu chỉnh hồi tố được dùng như thể đã có trong quá khứ.

Sử dụng time-based split, rolling-origin evaluation, gap hoặc purge khi cửa sổ quan sát và cửa sổ target chồng lấn.

### 4.6. Leakage trong tiền xử lý

Các phép biến đổi học tham số từ dữ liệu phải được fit riêng trên training fold:

- Imputation.
- Scaling.
- Feature selection.
- PCA.
- Target encoding.
- Resampling.

Đặt chúng trong Pipeline hoặc ColumnTransformer. Với target encoding, cần dùng cross-fitting hoặc cơ chế out-of-fold phù hợp để tránh mã hóa một mẫu bằng target của chính nó.

### 4.7. Leakage qua benchmark hoặc quy trình gán nhãn

Một bộ dữ liệu có thể chứa artifact do quy trình tạo benchmark:

- Tên file hoặc thư mục mã hóa nhãn.
- Thứ tự mẫu tương ứng với lớp.
- Một nguồn dữ liệu chỉ xuất hiện ở một nhãn.
- Người gán nhãn để lại dấu hiệu nhất quán theo lớp.

Audit cần kiểm tra metadata, tên file, source ID, thứ tự và quy trình thu thập, không chỉ ma trận feature đã được làm sạch.

## 5. Dấu hiệu cho thấy mô hình có thể đang dùng shortcut

Không có một dấu hiệu đơn lẻ chứng minh shortcut. Kết hợp nhiều phép kiểm tra sẽ đáng tin hơn.

### 5.1. Baseline chỉ dùng metadata hoặc proxy

Huấn luyện một mô hình đơn giản chỉ dùng metadata nghi ngờ, ví dụ hospital ID, source, timestamp hoặc background features.

Nếu baseline này đạt score rất cao, đó là tín hiệu cần điều tra. Nó không tự chứng minh mô hình chính dùng shortcut; cần tiếp tục ablation hoặc counterfactual test.

### 5.2. Hiệu quả giảm mạnh khi giữ riêng môi trường

So sánh:

- Random split trộn mọi nguồn.
- Group holdout theo hospital, user hoặc device.
- Domain holdout theo khu vực hoặc nguồn.
- Time split theo giai đoạn tương lai.

Nếu random split tốt nhưng domain/group/time holdout giảm mạnh, mô hình có thể phụ thuộc vào các đặc điểm riêng của môi trường train.

### 5.3. Feature ablation

Huấn luyện hoặc đánh giá lại khi:

- Loại metadata/ID.
- Loại nhóm feature nghi ngờ.
- Chỉ giữ feature cốt lõi.
- Giữ feature proxy nhưng loại tín hiệu mục tiêu.

Nếu model chỉ dùng proxy đạt gần bằng model đầy đủ, proxy có thể đang mang phần lớn tín hiệu dự đoán.

### 5.4. Counterfactual test

Tạo biến thể của cùng một mẫu trong đó chỉ thay đổi yếu tố nghi ngờ, còn nội dung mục tiêu được giữ nguyên.

Ví dụ:

- Giữ nguyên con vật, thay nền tuyết bằng nền cỏ.
- Giữ nguyên ảnh y khoa, loại watermark hoặc marker.
- Giữ nguyên nội dung văn bản, bỏ boilerplate của nguồn.

Nếu dự đoán thay đổi mạnh chỉ vì yếu tố không nên ảnh hưởng đến target, đó là bằng chứng mô hình phụ thuộc vào shortcut.

Counterfactual phải hợp lý. Thay đổi nhân tạo có thể tạo ảnh hoặc dữ liệu ngoài phân phối, khiến phản ứng của mô hình khó diễn giải. Cần kiểm tra cả biến thể tự nhiên và biến thể tổng hợp.

### 5.5. Saliency và feature importance

Saliency map, permutation importance, SHAP hoặc feature importance có thể giúp tạo giả thuyết về tín hiệu mô hình sử dụng.

Tuy nhiên:

- Saliency không chứng minh mô hình dựa vào đúng vùng có ý nghĩa.
- Feature importance phụ thuộc mô hình và tương quan giữa các feature.
- Permutation importance có thể đánh giá sai khi feature tương quan mạnh.
- SHAP giải thích phân bổ đóng góp theo một nền tham chiếu, không chứng minh quan hệ nhân quả.

Hãy dùng phương pháp giải thích như công cụ sàng lọc, rồi xác nhận bằng ablation, counterfactual hoặc split theo miền.

## 6. Thiết kế phép thử để phát hiện quy luật không bền vững

### 6.1. Random split so với domain holdout

Nếu dữ liệu có nhiều nguồn, giữ riêng toàn bộ một hoặc nhiều nguồn để đánh giá. Ví dụ:

~~~text
Random split:
Source A: train + test
Source B: train + test
Source C: train + test

Domain holdout:
Train: Source A + Source B
Test:  Source C
~~~

Phép thử domain holdout trả lời câu hỏi liệu mô hình có tổng quát hóa sang nguồn mới hay không. Nếu chỉ có một nguồn, cần tìm các miền khác như thời gian, thiết bị, địa điểm hoặc nhóm người dùng.

### 6.2. Leave-one-group-out

Lần lượt giữ riêng một group làm test:

- Train trên các bệnh viện còn lại, test trên bệnh viện được giữ.
- Train trên các thiết bị còn lại, test trên thiết bị mới.
- Train trên các cửa hàng còn lại, test trên cửa hàng được giữ.

Báo score theo từng group, không chỉ trung bình. Một vài group có thể có phân phối rất khác.

### 6.3. Temporal holdout

Train trên giai đoạn trước, validation ở giai đoạn kế tiếp và test ở giai đoạn mới hơn. Nếu performance giảm theo thời gian, điều tra covariate shift, label shift, concept drift và thay đổi quy trình.

Không shuffle các quan sát nếu mục tiêu là dự báo tương lai.

### 6.4. Stress test theo điều kiện

Tạo các nhóm kiểm tra có chủ đích:

- Ánh sáng yếu, góc chụp khác, thiết bị mới.
- Tỷ lệ missingness cao.
- Giá trị feature gần biên hoặc vượt miền train.
- Category chưa xuất hiện.
- Nhóm khách hàng ít gặp.
- Nhiễu đo lường hoặc lỗi định dạng hợp lệ.

Stress test nên có mức độ và điều kiện rõ ràng. Không tạo các trường hợp phi thực tế rồi diễn giải score thấp là bằng chứng mô hình kém trong production.

### 6.5. Invariance test

Xác định những phép biến đổi mà theo hiểu biết miền, target không nên thay đổi. Sau đó kiểm tra dự đoán có ổn định qua biến đổi đó hay không.

Ví dụ:

- Thay đổi độ sáng vừa phải không nên đổi nhãn vật thể.
- Thay đổi thứ tự cột trong dữ liệu có schema rõ không nên đổi dự đoán.
- Bỏ watermark không nên làm đổi dự đoán bệnh.
- Thay đổi ID nội bộ không nên đổi dự đoán nếu ID không mang ý nghĩa nghiệp vụ hợp lệ.

Invariance phải được định nghĩa theo miền. Không phải mọi biến đổi đều bảo toàn target.

## 7. Ví dụ Python: baseline proxy và domain holdout

Ví dụ giả định có bảng dữ liệu gồm:

- X_core: các đặc trưng nội dung chính.
- X_proxy: metadata hoặc proxy nghi ngờ.
- y: target.
- domain: nguồn hoặc nhóm thu thập.

Trong các đoạn mã dưới đây, X_core, X_proxy và X_all là ma trận đặc trưng số có cùng số dòng và cùng thứ tự mẫu; các cột categorical phải được encode phù hợp trước hoặc xử lý bằng ColumnTransformer. Ví dụ make_model dùng median imputation và StandardScaler nên không nhận trực tiếp ID dạng chuỗi. Nếu proxy là hospital_id hoặc source_id dạng categorical, hãy one-hot encode hoặc dùng một pipeline categorical riêng. Test domain được giữ riêng trước mọi lựa chọn mô hình.

### 7.1. So sánh baseline core và proxy-only

~~~python
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

indices = np.arange(len(y))
train_idx, test_idx = train_test_split(
    indices,
    test_size=0.25,
    stratify=y,
    random_state=42,
)

X_core_train, X_core_test = X_core[train_idx], X_core[test_idx]
X_proxy_train, X_proxy_test = X_proxy[train_idx], X_proxy[test_idx]
y_train, y_test = y[train_idx], y[test_idx]

def make_model():
    return make_pipeline(
        SimpleImputer(strategy="median"),
        StandardScaler(),
        LogisticRegression(max_iter=2000),
    )

core_model = make_model()
core_model.fit(X_core_train, y_train)
core_auc = roc_auc_score(
    y_test,
    core_model.predict_proba(X_core_test)[:, 1],
)

proxy_model = make_model()
proxy_model.fit(X_proxy_train, y_train)
proxy_auc = roc_auc_score(
    y_test,
    proxy_model.predict_proba(X_proxy_test)[:, 1],
)

print("Core-only AUC:", core_auc)
print("Proxy-only AUC:", proxy_auc)
~~~

Nếu proxy-only AUC gần bằng hoặc cao hơn core-only AUC, cần kiểm tra proxy đó có hợp lệ và bền vững không. Đây mới là phép sàng lọc ban đầu; random split có thể khiến cả hai baseline được đánh giá quá lạc quan.

### 7.2. Đánh giá trên domain chưa thấy

~~~python
import numpy as np
from sklearn.model_selection import GroupShuffleSplit

# Ví dụ dùng domain làm group để giữ toàn bộ một nguồn ở test.
splitter = GroupShuffleSplit(
    n_splits=1,
    test_size=0.25,
    random_state=42,
)

domain_train_idx, domain_test_idx = next(
    splitter.split(X_core, y, groups=domain)
)

domain_model = make_model()
domain_model.fit(
    X_core[domain_train_idx],
    y[domain_train_idx],
)

domain_score = domain_model.predict_proba(
    X_core[domain_test_idx]
)[:, 1]
domain_auc = roc_auc_score(y[domain_test_idx], domain_score)

print("Held-out domain AUC:", domain_auc)
print("Train domains:", np.unique(domain[domain_train_idx]))
print("Test domains:", np.unique(domain[domain_test_idx]))
~~~

GroupShuffleSplit chỉ minh họa một lần holdout. Nếu cần đánh giá nhiều miền, dùng GroupKFold hoặc LeaveOneGroupOut và báo score theo từng domain. Nếu chỉ có một domain test, kết quả có thể phụ thuộc mạnh vào miền được chọn.

ROC-AUC chỉ xác định khi tập test có cả hai lớp. Nếu một domain chỉ chứa positive hoặc chỉ chứa negative, không diễn giải AUC của domain đó như 0 hoặc 1; hãy giữ một tập gồm nhiều domain phù hợp, báo số lượng từng lớp và dùng thêm metric có thể diễn giải trong điều kiện dữ liệu thực tế.

### 7.3. Feature ablation

~~~python
from sklearn.metrics import roc_auc_score

X_all = np.concatenate([X_core, X_proxy], axis=1)

full_model = make_model()
full_model.fit(X_all[domain_train_idx], y[domain_train_idx])
full_score = roc_auc_score(
    y[domain_test_idx],
    full_model.predict_proba(X_all[domain_test_idx])[:, 1],
)

without_proxy = make_model()
without_proxy.fit(X_core[domain_train_idx], y[domain_train_idx])
core_score = roc_auc_score(
    y[domain_test_idx],
    without_proxy.predict_proba(X_core[domain_test_idx])[:, 1],
)

print("Full model AUC:", full_score)
print("Without proxy AUC:", core_score)
~~~

Đoạn mã ghép X_core và X_proxy theo cùng thứ tự mẫu; full model và core-only model đều dùng chung domain_train_idx/domain_test_idx để so sánh công bằng trên cùng miền được giữ riêng. Nếu proxy giúp điểm random split nhưng làm hiệu quả giảm trên domain holdout, nó có thể đang hỗ trợ trong môi trường cũ nhưng khiến mô hình mong manh khi chuyển miền.

## 8. Ví dụ kiểm tra leakage theo thời điểm

### 8.1. Định nghĩa prediction time và target window

Giả sử hệ thống dự đoán khách hàng có rời bỏ trong 30 ngày sau thời điểm T hay không:

~~~text
Quá khứ                         T                         T + 30 ngày
|------------------------------|------------------------------|
Feature được phép dùng          Prediction time            Quan sát target
                               Không dùng thông tin tương lai
~~~

Một feature chỉ được sử dụng nếu giá trị đó đã có sẵn tại T. Nếu cột account_closed_at được điền sau khi khách hàng rời bỏ, nó không được dùng làm feature để dự đoán tại T.

### 8.2. Audit timestamp của feature

~~~python
import pandas as pd

# Mỗi feature có timestamp ghi nhận riêng.
feature_audit = pd.DataFrame({
    "sample_id": sample_id,
    "prediction_time": prediction_time,
    "feature_available_time": feature_available_time,
    "target_event_time": target_event_time,
})

feature_audit["available_before_prediction"] = (
    feature_audit["feature_available_time"]
    <= feature_audit["prediction_time"]
)

feature_audit["event_after_prediction"] = (
    feature_audit["target_event_time"]
    > feature_audit["prediction_time"]
)

print(
    feature_audit[
        ~feature_audit["available_before_prediction"]
    ].head()
)
~~~

Đây là ví dụ audit một feature. Trong hệ thống thực tế, cần kiểm tra timestamp theo từng feature và từng bản ghi; feature có thể được cập nhật nhiều lần. Cần dùng giá trị as-of prediction time, không lấy giá trị mới nhất hiện tại để dựng lại dữ liệu lịch sử.

## 9. Khắc phục shortcut, leakage và tương quan không bền vững

### 9.1. Nếu nguyên nhân là leakage

Ưu tiên sửa quy trình dữ liệu:

- Loại feature không có sẵn tại prediction time.
- Tạo lại snapshot dữ liệu theo thời điểm dự đoán.
- Chia dữ liệu theo group hoặc thời gian đúng mục tiêu.
- Đặt preprocessing và feature selection trong pipeline.
- Phát hiện duplicate và near-duplicate trước khi split.
- Không dùng test để tuning.

Sau khi sửa leakage, metric thường giảm. Đây không phải regression của mô hình; đó là phép đánh giá đã gần với thực tế hơn.

### 9.2. Nếu nguyên nhân là shortcut từ metadata hoặc proxy

Các biện pháp có thể thử:

- Loại bỏ metadata không hợp lệ.
- Giữ metadata hợp lệ nhưng kiểm tra domain holdout.
- Thêm dữ liệu có đa dạng nguồn, thiết bị hoặc điều kiện.
- Tạo augmentation bảo toàn nhãn.
- Cân bằng cách thu thập để mỗi lớp xuất hiện ở nhiều môi trường.
- Dùng regularization hoặc objective khuyến khích tính ổn định nếu phù hợp.

Không loại bỏ feature chỉ vì nó là proxy. Hãy xác định proxy có sẵn khi dự đoán không, có hợp lệ về nghiệp vụ không và quan hệ có ổn định qua các miền cần triển khai không.

### 9.3. Nếu nguyên nhân là spurious correlation

Có thể:

- Thu thập dữ liệu từ nhiều môi trường để phá tương quan ngẫu nhiên.
- Tạo test riêng nơi proxy và target không còn đồng biến.
- Sử dụng group-robust hoặc domain-generalization methods nếu dữ liệu hỗ trợ.
- Tìm feature có cơ sở miền và ổn định hơn.
- Đánh giá worst-group performance thay vì chỉ mean score.

Không có kỹ thuật domain generalization nào bảo đảm tìm được quan hệ nhân quả từ dữ liệu quan sát đơn thuần. Cần kiến thức miền và phép thử ngoài môi trường huấn luyện.

### 9.4. Nếu nguyên nhân là train-serving skew

Chuẩn hóa cách tạo feature:

- Dùng chung code hoặc đặc tả feature giữa train và serving.
- Version hóa schema và transformer.
- Kiểm tra kiểu dữ liệu, đơn vị, timezone và thứ tự cột.
- So sánh feature values offline và online trên cùng sự kiện.
- Theo dõi category mới, missingness và freshness.

## 10. Đánh giá độ bền sau khi sửa

### 10.1. Không chỉ nhìn lại random test

Sau khi thay đổi, đánh giá trên:

- IID test.
- Group/domain holdout.
- Time holdout.
- Stress test có cơ sở.
- Các slice quan trọng đã phát hiện trước đó.

Báo metric tổng thể và metric theo từng miền. Một thay đổi có thể cải thiện miền mới nhưng giảm nhẹ hiệu quả trong miền cũ; cần cân nhắc theo mục tiêu triển khai.

### 10.2. Regression tests cho shortcut đã biết

Mỗi shortcut được xác nhận nên có test tái hiện:

- Thay background nhưng giữ nội dung.
- Loại watermark hoặc marker.
- Đổi ID nội bộ không mang ý nghĩa.
- Cố định feature cốt lõi và thay proxy.
- Kiểm tra feature timestamp không vượt prediction time.

Test cần có expected behavior rõ ràng. Ví dụ, với biến đổi được xác nhận là bảo toàn nhãn, dự đoán hoặc score không nên thay đổi quá một ngưỡng đã định. Ngưỡng phải được xác định theo độ nhiễu và mục tiêu hệ thống.

### 10.3. Theo dõi sau triển khai

Theo dõi:

- Metric theo source, device, region và thời gian.
- Tỷ lệ category mới và missingness.
- Phân phối score và feature.
- Chênh lệch offline/online features.
- Tỷ lệ fallback hoặc abstention.
- Những nhóm có worst-group performance thấp.

Khi nhãn đến muộn, chỉ đánh giá trên cohort đã đủ thời gian xác minh. Không coi mẫu chưa có nhãn là negative.

## 11. Quy trình phát hiện và xác minh

~~~mermaid
flowchart TD
    A["Xác định prediction time và mục tiêu triển khai"] --> B["Audit feature, metadata, ID và nhãn"]
    B --> C["Tạo random, group, domain và time splits"]
    C --> D["Huấn luyện baseline core-only và proxy-only"]
    D --> E["Phân tích error slices và feature importance"]
    E --> F["Ablation và counterfactual tests"]
    F --> G{"Có bằng chứng shortcut hoặc leakage?"}
    G -->|Không| H["Mở rộng giả thuyết và kiểm tra điều kiện khác"]
    H --> E
    G -->|Có| I["Sửa data, feature, split hoặc serving"]
    I --> J["Đánh giá IID và OOD"]
    J --> K["Tạo regression tests và monitoring"]
~~~

Checklist:

1. Prediction time và target window đã được định nghĩa rõ chưa?
2. Mỗi feature có sẵn tại prediction time không?
3. Metadata, ID, timestamp và source fields có đang mã hóa nhãn hoặc quy trình không?
4. Có duplicate hoặc group overlap giữa train và test không?
5. Random split có che giấu domain hoặc temporal shift không?
6. Baseline chỉ dùng proxy có đạt điểm cao bất thường không?
7. Model có nhạy với counterfactual thay đổi yếu tố không liên quan không?
8. Feature ablation có làm lộ nhóm proxy chi phối dự đoán không?
9. Giải thích mô hình đã được xác nhận bằng phép thử can thiệp phù hợp chưa?
10. Root cause đã có bằng chứng hay mới là giả thuyết?
11. Sau khi sửa, đã đánh giá IID, group/domain và time holdout chưa?
12. Có regression tests và monitoring để phát hiện shortcut tái xuất hiện không?

## 12. Bài tập tự luyện

Hãy tự giải trước khi xem phần tự đối chiếu.

### Bài 1 — Phân biệt shortcut và leakage

Một mô hình phân loại ảnh đạt accuracy 97%. Ảnh của lớp A thường có watermark màu xanh; ảnh lớp B thường không có watermark.

a. Đây có thể là hiện tượng gì?

b. Khi nào watermark trở thành data leakage?

c. Nêu hai phép thử để xác định mô hình có dựa vào watermark không.

### Bài 2 — Feature hậu nghiệm

Một mô hình dự đoán khách hàng có rời bỏ dịch vụ trong 30 ngày tới. Feature account_status được cập nhật thành closed sau khi khách hàng rời bỏ.

a. Vì sao feature này không hợp lệ?

b. Nên kiểm tra thông tin nào để xác nhận?

c. Cần xây dựng lại dữ liệu huấn luyện như thế nào?

### Bài 3 — Random split và group holdout

Một bộ dữ liệu có 20 ảnh cho mỗi bệnh nhân. Random split cho AUC 0,96; GroupKFold cho AUC 0,78.

a. Chênh lệch này gợi ý điều gì?

b. Vì sao random split có thể lạc quan?

c. Nếu production gặp bệnh nhân mới, metric nào phù hợp hơn để ước lượng hiệu quả?

### Bài 4 — Proxy-only baseline

Mô hình chỉ dùng hospital_id đạt AUC 0,91; mô hình chỉ dùng nội dung ảnh đạt AUC 0,76.

a. Kết quả này đáng nghi ở điểm nào?

b. Nêu hai giả thuyết có thể giải thích.

c. Thiết kế một phép thử để kiểm tra khả năng tổng quát hóa sang bệnh viện mới.

### Bài 5 — Counterfactual

Một bộ phân loại ảnh dự đoán lớp gấu Bắc Cực. Khi giữ nguyên con vật nhưng thay nền tuyết bằng nền cỏ, xác suất dự đoán giảm từ 0,98 xuống 0,42.

a. Kết quả gợi ý điều gì?

b. Vì sao một ảnh chỉnh sửa nhân tạo chưa đủ kết luận?

c. Nêu một phép xác nhận bổ sung.

### Bài 6 — Chọn biện pháp khắc phục

Một mô hình dự báo rời bỏ dịch vụ có score tốt trên random test nhưng kém ở tháng mới. Audit cho thấy một feature được cập nhật sau sự kiện và phân phối hành vi khách hàng cũng thay đổi.

a. Có ít nhất những vấn đề nào đang xuất hiện?

b. Biện pháp nào cần thực hiện trước?

c. Sau khi sửa, cần thiết kế đánh giá ra sao?

### Gợi ý tự đối chiếu

**Bài 1.** a. Mô hình có thể học shortcut từ watermark và khai thác spurious correlation giữa watermark với lớp. b. Nếu watermark được tạo từ nhãn hoặc chỉ xuất hiện sau quy trình gán nhãn, nó có thể là leakage; nếu chỉ là artifact thu thập có sẵn thì có thể là shortcut/tương quan không bền vững. c. Huấn luyện proxy-only baseline; thay hoặc loại watermark trong counterfactual test; đánh giá domain holdout theo nguồn ảnh.

**Bài 2.** a. account_status được cập nhật sau prediction time nên chứa thông tin tương lai và target leakage. b. Kiểm tra timestamp cập nhật, lịch sử trạng thái và prediction time. c. Dựng feature snapshot as-of prediction time, loại giá trị chỉ xuất hiện sau mốc dự đoán, tạo time-based split.

**Bài 3.** a. Mô hình có thể dựa vào dấu hiệu riêng của bệnh nhân hoặc acquisition artifacts. b. Ảnh cùng bệnh nhân xuất hiện trong train và test khiến mẫu tương tự bị rò rỉ qua hai tập. c. GroupKFold hoặc test holdout theo bệnh nhân.

**Bài 4.** a. Metadata có sức dự đoán cao hơn nội dung, gợi ý nhãn có thể gắn với bệnh viện hoặc quy trình thu thập. b. Bệnh viện có prevalence khác nhau; mỗi bệnh viện dùng thiết bị hoặc protocol khác; nhãn được tạo không đồng đều. c. Giữ riêng toàn bộ một hoặc nhiều bệnh viện, huấn luyện trên các bệnh viện còn lại và báo score theo từng bệnh viện.

**Bài 5.** a. Mô hình nhạy với background, một tín hiệu có thể không liên quan đến danh tính con vật. b. Biến thể chỉnh sửa có thể tạo artifact hoặc OOD; thay nền cũng có thể làm thay đổi ánh sáng/bóng và tính hợp lệ của ảnh. c. Kiểm tra nhiều ảnh tự nhiên cùng con vật trên nền đa dạng, hoặc dùng ablation/background randomization có kiểm soát.

**Bài 6.** a. Target leakage từ feature cập nhật sau sự kiện và temporal/concept drift ở tháng mới. b. Loại feature hậu nghiệm, dựng lại snapshot hợp lệ theo prediction time và audit pipeline. c. Dùng time-based validation/test trên giai đoạn mới, không shuffle; so sánh trước/sau trên cùng các cohort đã trưởng thành và theo dõi metric theo thời gian.

## Tổng kết

Shortcut learning là việc mô hình dựa vào tín hiệu dễ nhưng mong manh; spurious correlation là mối liên hệ feature-target không ổn định; data leakage là thông tin không hợp lệ lọt vào quá trình fit hoặc đánh giá. Chúng có thể xuất hiện đồng thời nhưng cần được chẩn đoán riêng. Hãy audit metadata, ID, timestamp, background, missingness và feature hậu nghiệm; so sánh proxy-only với core-only baselines; dùng group, domain và time holdout; thực hiện feature ablation và counterfactual tests. Saliency hoặc feature importance chỉ tạo giả thuyết, không tự chứng minh nguyên nhân. Sau khi xác nhận, sửa nguồn dữ liệu, feature, split hoặc serving tương ứng; đánh giá lại trên nhiều miền và tạo regression tests để theo dõi quy luật không bền vững.
