# Thiết kế tập train, validation và test ngay từ quy trình dữ liệu

Trong mô-đun **AI_MACHINE_LEARNING**, chất lượng mô hình học máy phụ thuộc vào dữ liệu được thu thập, nhãn được xác định, đặc trưng được tạo và cách đánh giá khả năng khái quát hóa. Một mô hình có điểm số rất cao vẫn có thể thất bại khi triển khai nếu dữ liệu đánh giá đã vô tình tiết lộ đáp án, chứa các bản ghi gần trùng với dữ liệu huấn luyện hoặc không đại diện cho tình huống vận hành.

Vì vậy, việc chia **train, validation và test** cần được thiết kế ngay trong quy trình dữ liệu. Đây là quyết định về cách mô phỏng tình huống sử dụng mô hình trong tương lai, không chỉ là thao tác chia ngẫu nhiên một bảng dữ liệu sau khi đã xử lý xong.

Bài thuộc chương **Dữ liệu và gán nhãn**. Các ví dụ dùng tình huống giả định nhằm minh họa nguyên tắc thiết kế và kiểm chứng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò khác nhau của tập train, validation và test, cũng như những quyết định được phép đưa ra dựa trên từng tập.
2. Xác định đơn vị chia dữ liệu, quần thể mục tiêu, thời điểm dự đoán và thời điểm nhãn trở nên khả dụng.
3. Chọn cách chia ngẫu nhiên, phân tầng, theo nhóm, theo thời gian hoặc theo không gian phù hợp với kịch bản triển khai.
4. Nhận diện rò rỉ dữ liệu từ nhãn, đặc trưng tương lai, bản ghi trùng, tiền xử lý, lấy mẫu và điều chỉnh mô hình.
5. Xây dựng pipeline tiền xử lý và huấn luyện sao cho mọi phép biến đổi được học từ train.
6. Thiết kế tập test độc lập, đủ thông tin để đánh giá metric và bất định, đồng thời có thể tái lập qua các phiên bản dữ liệu.
7. Đánh giá mô hình theo thời gian và theo nhóm, hiểu giới hạn của điểm số khi phân phối dữ liệu thay đổi.

## 2. Bắt đầu từ kịch bản dự đoán

Trước khi chọn tỷ lệ chia, hãy mô tả **mô hình sẽ được dùng ở đâu, vào lúc nào và để dự đoán điều gì**.

Ví dụ, một doanh nghiệp muốn dự đoán khách hàng có rời bỏ dịch vụ trong 30 ngày tới hay không. Một bản ghi dữ liệu nên xác định được:

- **Đơn vị dự đoán:** một khách hàng tại một thời điểm chốt dữ liệu.
- **Thời điểm dự đoán:** thời điểm hệ thống cần đưa ra điểm rủi ro.
- **Cửa sổ đặc trưng:** dữ liệu khách hàng có thể biết tại thời điểm đó, chẳng hạn 90 ngày trước.
- **Cửa sổ nhãn:** khách hàng có rời bỏ trong 30 ngày sau thời điểm dự đoán hay không.
- **Thời điểm nhãn sẵn sàng:** ngày mà kết quả 30 ngày đã được xác nhận và ghi nhận.
- **Quần thể mục tiêu:** khách hàng mới, khách hàng hiện hữu hay cả hai; những vùng, kênh và loại hợp đồng nào thuộc phạm vi.

Định nghĩa này ảnh hưởng trực tiếp đến cách chia dữ liệu. Nếu mục tiêu là dự đoán khách hàng hiện hữu trong tháng tới, một phép chia theo thời gian có thể phù hợp. Nếu mục tiêu là áp dụng cho khách hàng hoàn toàn mới chưa từng xuất hiện trong dữ liệu huấn luyện, cần bảo đảm các khách hàng ở test không xuất hiện trong train.

### 2.1. Mô tả một mẫu dữ liệu có mốc thời gian

Có thể biểu diễn mỗi mẫu \(i\) bằng:

\[
D_i=(X_i,Y_i,G_i,T_i,T_i^{(Y)}),
\]

trong đó:

- \(X_i\): các đặc trưng được phép dùng khi dự đoán;
- \(Y_i\): nhãn mục tiêu;
- \(G_i\): định danh nhóm/thực thể như khách hàng, thiết bị, bệnh viện hoặc lô sản xuất;
- \(T_i\): thời điểm dự đoán hoặc thời điểm sự kiện;
- \(T_i^{(Y)}\): thời điểm nhãn trở nên khả dụng.

Không phải bài toán nào cũng cần đủ năm trường, nhưng việc lưu mốc thời gian và định danh thực thể giúp xác định liệu hai bản ghi có thể nằm ở hai tập khác nhau mà vẫn gây rò rỉ hay không.

**Quy tắc quan trọng:** một đặc trưng chỉ hợp lệ nếu nó thực sự có thể biết tại thời điểm dự đoán. Một trường được cập nhật sau sự kiện có thể xuất hiện trong bảng dữ liệu lịch sử nhưng không thể dùng để dự đoán trước sự kiện đó.

## 3. Vai trò và ranh giới của ba tập dữ liệu

| Tập | Vai trò | Được phép làm gì? | Không nên làm gì? |
|---|---|---|---|
| **Train** | Học tham số mô hình và các bước biến đổi dữ liệu | Fit mô hình, imputer, scaler, bộ chọn đặc trưng, bộ mã hóa | Đánh giá cuối cùng như thể dữ liệu chưa từng được dùng |
| **Validation** | So sánh ứng viên và lựa chọn thiết kế | Chọn siêu tham số, kiến trúc, ngưỡng quyết định, calibration nếu đã định trước | Gọi kết quả là ước lượng độc lập cuối cùng sau nhiều vòng điều chỉnh |
| **Test** | Ước lượng hiệu quả cuối của quy trình đã chốt | Chạy pipeline đã khóa, tính metric và khoảng bất định | Chọn mô hình, sửa ngưỡng hoặc chọn đặc trưng dựa trên kết quả test |

### 3.1. Train – dữ liệu dùng để học

Train là phần dữ liệu dùng để ước lượng tham số của mô hình. Những bước có trạng thái học từ dữ liệu cũng phải chỉ fit trên train:

- Điền giá trị thiếu bằng trung vị/trung bình;
- Chuẩn hóa, biến đổi thang đo;
- Mã hóa biến phân loại;
- Chọn đặc trưng hoặc giảm chiều;
- Học từ điển văn bản, vocabulary hoặc thống kê tần suất;
- Tạo bộ mã hóa mục tiêu (target encoding);
- Huấn luyện mô hình và các bước lấy mẫu trong quá trình huấn luyện.

Nếu dùng cross-validation trong train để chọn siêu tham số, mỗi fold phải tự học các bước tiền xử lý từ phần train của fold đó.

### 3.2. Validation – dữ liệu dùng để lựa chọn

Validation mô phỏng dữ liệu mới mà nhóm phát triển được phép quan sát trong quá trình lựa chọn mô hình. Có thể dùng nó để:

- So sánh logistic regression, decision tree, random forest hoặc các mô hình khác;
- Chọn siêu tham số;
- Chọn ngưỡng phân loại theo chi phí nghiệp vụ;
- Chọn phương pháp hiệu chỉnh xác suất;
- Chọn số vòng lặp hoặc tiêu chí dừng khi có quy tắc phù hợp.

Mỗi lần nhìn kết quả validation rồi sửa mô hình, một phần thông tin của validation đã tham gia quyết định. Vì thế, tối ưu lặp lại quá nhiều có thể làm mô hình phù hợp quá mức với validation. Khi cần lựa chọn nhiều, nên dùng cross-validation bên trong train hoặc quy trình nested cross-validation.

### 3.3. Test – dữ liệu chỉ dùng ở bước đánh giá cuối

Test phải được giữ kín về mặt quyết định trong quá trình phát triển. Khi mô hình, tiền xử lý, siêu tham số, ngưỡng và metric đã được chốt, mới chạy pipeline trên test.

Nếu kết quả test không tốt và nhóm quay lại sửa mô hình, test đã trở thành một phần thông tin phát triển. Khi đó cần một tập đánh giá mới, hoặc phải mô tả trung thực rằng kết quả test cũ không còn là ước lượng độc lập.

**Test không phải một nơi để thử nhiều mô hình rồi chọn mô hình thắng.** Đó là cách làm biến tập test thành validation và khiến điểm số cuối lạc quan hơn thực tế.

## 4. Chọn cách chia theo đơn vị và tình huống triển khai

Không có một tỷ lệ chia hoặc một kỹ thuật duy nhất phù hợp cho mọi dữ liệu. Cần chọn cách chia theo cách mô hình sẽ gặp dữ liệu trong thực tế.

### 4.1. Chia ngẫu nhiên (random split)

Chia ngẫu nhiên từng mẫu phù hợp khi:

- Các mẫu gần độc lập;
- Mẫu được lấy từ cùng một phân phối mục tiêu;
- Không có quan hệ nhóm hoặc thời gian khiến các mẫu liên quan rơi vào nhiều tập;
- Mục tiêu là ước lượng hiệu quả trên các mẫu mới có cùng cơ chế lấy mẫu.

Ví dụ: một tập dữ liệu gồm các phép đo độc lập trên những sản phẩm được lấy ngẫu nhiên từ cùng một dây chuyền ổn định.

Nếu mỗi khách hàng có hàng trăm giao dịch, chia ngẫu nhiên từng giao dịch có thể đưa giao dịch của cùng khách hàng vào cả train lẫn test. Khi mô hình học được đặc điểm riêng của khách hàng, điểm số test có thể cao nhưng không phản ánh khả năng dự đoán cho khách hàng mới.

### 4.2. Chia phân tầng (stratified split)

Với phân loại, **stratified split** cố gắng giữ tỷ lệ các lớp tương tự giữa các tập. Nếu chỉ 1% mẫu thuộc lớp dương, chia ngẫu nhiên có thể tạo ra tập validation hoặc test có quá ít trường hợp dương để tính recall hoặc precision một cách ổn định.

Phân tầng hữu ích khi dữ liệu gần IID và mỗi lớp cần xuất hiện trong các tập. Nhưng nó **không giải quyết** phụ thuộc theo khách hàng, thiết bị, thời gian hay địa điểm. Không được phân tầng đến mức phá vỡ yêu cầu chia theo nhóm hoặc theo thời gian.

Với dữ liệu nhiều nhãn, có thể cần cách phân tầng nhiều nhãn để bảo toàn một số cấu hình nhãn quan trọng. Dù dùng kỹ thuật nào, phải kiểm tra số lượng từng nhãn và các tổ hợp nhãn thực tế sau chia.

### 4.3. Chia theo nhóm (group split)

Dùng group split khi nhiều mẫu thuộc cùng một thực thể và kịch bản triển khai cần dự đoán cho **thực thể chưa từng thấy**:

- Các giao dịch của cùng khách hàng;
- Các ảnh của cùng bệnh nhân;
- Các lần đo của cùng thiết bị;
- Các bản ghi trong cùng lô sản xuất;
- Các mẫu của cùng một người tham gia thí nghiệm.

Toàn bộ mẫu của một nhóm phải nằm trong cùng một tập. Nếu một bệnh nhân có 10 ảnh, không nên để 8 ảnh trong train và 2 ảnh trong test khi mục tiêu là đánh giá trên bệnh nhân mới.

Tuy nhiên, nếu sản phẩm dự đoán các sự kiện tương lai của **chính khách hàng hiện hữu**, giữ một khách hàng ở cả train và test có thể phù hợp hơn, miễn là test nằm ở thời gian tương lai và không dùng thông tin tương lai. Vì thế, group split không phải quy tắc áp dụng máy móc; nó phụ thuộc câu hỏi triển khai.

### 4.4. Chia theo thời gian (temporal split)

Nếu dự đoán tương lai, hãy giữ thứ tự thời gian:

- Train: giai đoạn cũ;
- Validation: giai đoạn tiếp theo;
- Test: giai đoạn mới nhất, chưa dùng để lựa chọn mô hình.

Ví dụ minh họa:

| Tập | Khoảng thời gian giả định |
|---|---|
| Train | Tháng 1–6 |
| Validation | Tháng 7 |
| Test | Tháng 8 |

Thời lượng thực tế cần căn cứ vào chu kỳ nghiệp vụ, độ trễ nhãn và lượng dữ liệu.

Chia theo thời gian phản ánh tốt hơn drift, mùa vụ và thay đổi quy trình. Cần phân biệt **thời điểm sự kiện**, **thời điểm ghi nhận** và **thời điểm nhãn được xác nhận**. Một giao dịch có thể xảy ra tháng 6 nhưng được xác nhận gian lận tháng 8; nếu dùng nhãn đó để huấn luyện một mô hình giả lập triển khai tháng 7, sẽ tạo rò rỉ theo thời gian.

Với nhãn có cửa sổ tương lai, cần một khoảng đệm (*purge gap*) hoặc quy tắc loại bỏ mẫu chưa đủ thời gian quan sát nhãn. Ví dụ dự đoán khách hàng rời bỏ trong 30 ngày, mẫu dự đoán ngày 28/6 chỉ có thể xác nhận nhãn sau 28/7. Không thể dùng mẫu đó như nhãn đã biết khi giả lập mô hình được huấn luyện vào ngày 30/6.

### 4.5. Chia theo không gian, tổ chức hoặc nguồn thu thập

Nếu triển khai tại bệnh viện, nhà máy, vùng địa lý hoặc chi nhánh chưa xuất hiện trong train, nên cân nhắc giữ toàn bộ một số địa điểm/đơn vị cho test. Cách này đo khả năng chuyển sang **nguồn dữ liệu mới**.

Một bài toán có thể đồng thời cần chia theo thời gian và nhóm. Ví dụ: dự đoán giao dịch tương lai của khách hàng mới. Khi đó cần bảo đảm:

- Thời gian test sau thời gian train;
- Khách hàng test không xuất hiện trong train nếu mục tiêu là khách hàng mới;
- Nhãn của các mẫu train đã khả dụng trước thời điểm giả lập huấn luyện;
- Những khoảng thời gian có cửa sổ nhãn chồng lấn được xử lý theo quy tắc đã định.

Đây là bài toán chia kết hợp; không nên chỉ gọi một hàm random split rồi mặc định đã giải quyết mọi phụ thuộc.

## 5. Bảng quyết định chọn phương pháp chia

| Câu hỏi về triển khai | Phương pháp nên cân nhắc | Kiểm tra bắt buộc |
|---|---|---|
| Mẫu độc lập, cùng phân phối? | Random split | Trùng lặp, phân phối nhãn và đặc trưng |
| Lớp hiếm cần xuất hiện ở mỗi tập? | Stratified split (nếu vẫn thỏa giả định IID) | Số lượng từng lớp và khoảng bất định |
| Có nhiều mẫu trên một khách hàng/bệnh nhân/thiết bị? | Group split nếu mục tiêu là thực thể mới | Không giao nhóm giữa các tập |
| Dự đoán tương lai? | Temporal split hoặc rolling/forward validation | Thời điểm đặc trưng, nhãn trễ, purge gap |
| Triển khai ở địa điểm mới? | Holdout theo site/region | Không giao nguồn/địa điểm giữa tập nếu mục tiêu là site mới |
| Vừa dự đoán tương lai vừa cho nhóm mới? | Group + temporal split | Không giao nhóm và không dùng thông tin tương lai |
| Dữ liệu ít, cần tận dụng train? | Cross-validation phù hợp với cấu trúc dữ liệu | Fold không phá vỡ nhóm/thời gian; test cuối vẫn độc lập |

**Chọn cách chia từ câu hỏi cần trả lời.** Ví dụ, nếu mục tiêu là dự đoán các giao dịch tương lai của khách hàng hiện hữu, group split theo khách hàng có thể tạo ra một bài toán khác với thực tế. Ngược lại, nếu mục tiêu là mở rộng sang khách hàng chưa từng xuất hiện, random split theo giao dịch sẽ đánh giá quá dễ.

## 6. Thiết kế split ngay từ quy trình thu thập và gán nhãn

Chia dữ liệu ở cuối pipeline thường quá muộn: các bản ghi đã được làm sạch, tổng hợp, nối bảng hoặc sinh đặc trưng có thể mang thông tin từ tương lai hoặc từ cùng thực thể.

Quy trình dữ liệu nên giữ lại những thông tin cần thiết để chia đúng:

1. **Định danh mẫu và thực thể:** sample ID, customer/device/patient/group ID, nguồn thu thập và khóa liên kết.
2. **Mốc thời gian:** event time, prediction time, feature availability time, label event time và label confirmation time.
3. **Phiên bản định nghĩa nhãn:** quy tắc gán nhãn, cửa sổ dự đoán, nguồn xác nhận và trạng thái nhãn chưa hoàn tất.
4. **Thông tin lấy mẫu:** phương pháp chọn mẫu, điều kiện đưa vào/loại ra, tỷ lệ lấy mẫu và các trọng số nếu có.
5. **Phân công split:** lưu split ID hoặc mốc cắt để mọi bước sau dùng cùng một quyết định chia.
6. **Dữ liệu thô và lịch sử biến đổi:** có thể tái tạo đặc trưng tại thời điểm dự đoán, kiểm tra lại bản ghi và truy nguyên nguồn.

### 6.1. Chia trước khi fit bất kỳ phép biến đổi nào

Một thứ tự an toàn:

1. Thu thập và lưu dữ liệu gốc, sample ID, group ID, thời gian, nguồn và phiên bản nhãn.
2. Xác định quần thể, đơn vị dự đoán và quy tắc nhãn; kiểm tra nhãn đã trưởng thành.
3. Gán split theo nhóm/thời gian/phân tầng; tạo manifest và lưu seed hoặc mốc cắt.
4. Tạo các pipeline riêng:
   - **Train:** fit phép biến đổi và mô hình;
   - **Validation:** transform bằng tham số đã fit, dùng để lựa chọn;
   - **Test:** transform bằng tham số đã khóa, chỉ đánh giá cuối.

Không phải mọi thao tác làm sạch đều cần học từ train. Chẳng hạn, loại một bản ghi hỏng theo quy tắc định dạng cố định có thể thực hiện trước khi chia nếu quy tắc không dựa vào thống kê của toàn bộ tập và không sử dụng nhãn tương lai. Nhưng những phép biến đổi **ước lượng từ dữ liệu** phải được fit trong train/fold tương ứng.

### 6.2. Xử lý nhãn trễ và cửa sổ quan sát

Đối với một mẫu có thời điểm dự đoán \(t_i\) và cửa sổ kết quả dài \(H\), nhãn có thể chỉ xác nhận sau:

\[
t_i+H+\Delta,
\]

trong đó \(\Delta\) là độ trễ ghi nhận/xác minh. Nếu mô phỏng thời điểm huấn luyện \(T_{\mathrm{fit}}\), chỉ dùng mẫu có nhãn đã khả dụng:

\[
T_i^{(Y)}\le T_{\mathrm{fit}}.
\]

Đây là điều kiện về **khả dụng thông tin**, không chỉ là điều kiện ngày sự kiện. Nếu nhãn được cập nhật hồi tố, cần lưu phiên bản và thời điểm nhãn được biết để tái tạo chính xác trạng thái dữ liệu tại thời điểm huấn luyện.

## 7. Rò rỉ dữ liệu: các con đường thường bị bỏ sót

**Data leakage** xảy ra khi quy trình huấn luyện hoặc lựa chọn mô hình sử dụng thông tin không thể có trong kịch bản dự đoán thực tế, hoặc để dữ liệu test ảnh hưởng đến quyết định phát triển.

| Loại rò rỉ | Ví dụ | Cách phòng tránh |
|---|---|---|
| **Target leakage** | Dùng trạng thái “đã hủy hợp đồng” để dự đoán khách hàng sẽ hủy | Chỉ dùng đặc trưng có sẵn trước thời điểm dự đoán |
| **Temporal leakage** | Dùng số dư cuối tháng để dự đoán sự kiện đầu tháng | Tạo snapshot đặc trưng theo thời điểm dự đoán |
| **Group/entity leakage** | Giao dịch của cùng khách hàng ở train và test khi cần khách hàng mới | Chia theo customer/group ID |
| **Duplicate leakage** | Ảnh gần trùng, bản ghi sao chép hoặc các phiên bản cùng một tài liệu nằm ở hai tập | Khử trùng theo nội dung/nguồn/thực thể trước hoặc trong quy tắc chia |
| **Preprocessing leakage** | Chuẩn hóa bằng trung bình và độ lệch chuẩn của toàn bộ dữ liệu trước khi chia | Fit scaler trên train; dùng transform cho validation/test |
| **Feature selection leakage** | Chọn biến theo tương quan với nhãn trên toàn bộ dữ liệu | Chọn biến bên trong train hoặc từng fold |
| **Target encoding leakage** | Mã hóa trung bình nhãn của một nhóm bằng chính nhãn của mẫu đó | Out-of-fold target encoding trong train; áp dụng mapping đã fit |
| **Sampling leakage** | Oversample/SMOTE toàn bộ dữ liệu rồi mới chia | Chỉ lấy mẫu lại bên trong train/fold |
| **Augmentation leakage** | Sinh ảnh nhiễu từ ảnh gốc trước khi chia khiến bản gốc và bản biến đổi ở hai tập | Chia ảnh gốc theo thực thể trước, augmentation chỉ ở train |
| **Test feedback leakage** | Xem test nhiều lần rồi sửa đặc trưng/ngưỡng/mô hình | Khóa test; tạo test mới nếu test đã tham gia phát triển |

### 7.1. Ví dụ rò rỉ từ tiền xử lý

Giả sử toàn bộ dữ liệu có một đặc trưng thu nhập. Nếu tính trung bình \(\mu_{\mathrm{all}}\) và độ lệch chuẩn \(\sigma_{\mathrm{all}}\) trên cả train, validation, test rồi chuẩn hóa:

\[
x'=\frac{x-\mu_{\mathrm{all}}}{\sigma_{\mathrm{all}}},
\]

thì thông tin phân phối của test đã tham gia pipeline train. Dù không dùng nhãn test, đây vẫn là **rò rỉ từ dữ liệu đánh giá**.

Cách đúng: fit \(\mu_{\mathrm{train}},\sigma_{\mathrm{train}}\) trên train, sau đó áp dụng đúng hai giá trị này lên validation và test.

### 7.2. Ví dụ rò rỉ từ các mẫu liên quan

Một bộ dữ liệu ảnh y khoa có 4 ảnh cho mỗi bệnh nhân. Nếu chia ngẫu nhiên từng ảnh, ảnh của một bệnh nhân có thể xuất hiện ở cả train và test. Mô hình có thể học dấu hiệu riêng của bệnh nhân hoặc thiết bị chụp, khiến test không còn đại diện cho bệnh nhân mới.

Cách đúng phụ thuộc mục tiêu: nếu muốn đánh giá trên bệnh nhân mới, chia theo patient ID; nếu dự đoán ảnh theo dõi tương lai của bệnh nhân đã biết, dùng chia thời gian và bảo đảm ảnh/nhãn tương lai không lọt vào đặc trưng.

## 8. Tiền xử lý, lấy mẫu và tạo đặc trưng đúng phạm vi

Mỗi bước của pipeline cần xác định **fit ở đâu**, **transform ở đâu** và có sử dụng nhãn hay không.

| Bước | Fit/ước lượng ở đâu? | Áp dụng ở đâu? |
|---|---|---|
| Điền thiếu bằng mean/median/mode | Train hoặc train fold | Train, validation, test bằng thống kê đã học |
| Chuẩn hóa, scale | Train hoặc train fold | Mọi tập bằng tham số đã fit |
| One-hot encoder/vocabulary | Train hoặc train fold | Mọi tập; xử lý giá trị chưa thấy theo chính sách |
| PCA/feature selection | Train hoặc train fold | Transform các tập còn lại |
| Target encoding | Out-of-fold trong train; mapping được fit hợp lệ | Validation/test bằng mapping đã chốt |
| Oversampling/undersampling/SMOTE | Chỉ train hoặc train fold | Không áp dụng lên validation/test |
| Data augmentation | Chỉ tạo biến thể từ mẫu train | Validation/test giữ quy trình đánh giá nhất quán |
| Calibration | Validation hoặc dữ liệu calibration riêng/OOF | Dùng bộ hiệu chỉnh đã fit cho test/triển khai |
| Chọn threshold | Validation theo mục tiêu nghiệp vụ | Khóa threshold trước khi chấm test |

**Lưu ý với cross-validation:** pipeline phải nằm bên trong quy trình cross-validation. Nếu fit scaler trên toàn bộ train trước khi tạo folds, các fold validation nội bộ đã ảnh hưởng đến thống kê scaler. Cần để mỗi fold tự fit preprocessing trên phần train của fold.

Với dữ liệu văn bản, vocabulary, IDF và lựa chọn từ khóa cũng là bước học từ dữ liệu. Với dữ liệu chuỗi thời gian, cửa sổ rolling và thống kê lag phải chỉ nhìn quá khứ. Với dữ liệu ảnh, việc chia cần dựa vào ảnh gốc, bệnh nhân, video hoặc phiên thu thập trước khi tạo augmentation.

## 9. Cross-validation và nested cross-validation

Khi train có kích thước hạn chế, **cross-validation (CV)** giúp dùng nhiều phần dữ liệu cho huấn luyện và đánh giá lựa chọn mô hình.

### 9.1. K-fold cross-validation

Với \(K\) folds:

1. Chia train thành \(K\) phần.
2. Mỗi vòng dùng \(K-1\) folds để fit, một fold để validation.
3. Lặp để mỗi fold lần lượt làm validation.
4. Tổng hợp metric qua các folds và so sánh ứng viên.

Nếu dữ liệu IID, có thể dùng K-fold hoặc stratified K-fold. Nếu có nhóm, dùng GroupKFold hoặc StratifiedGroupKFold khi phù hợp. Nếu có thời gian, dùng forward chaining/time-series split, không xáo trộn thứ tự để đánh giá dự đoán tương lai.

CV không tự động giải quyết leakage: các bước preprocessing, feature selection và oversampling vẫn phải nằm bên trong fold.

### 9.2. Nested cross-validation

Khi phải chọn nhiều siêu tham số và muốn ước lượng hiệu quả của **quy trình lựa chọn**, có thể dùng nested CV:

- Vòng trong (inner CV): chọn siêu tham số và thiết kế mô hình.
- Vòng ngoài (outer CV): đánh giá mô hình đã chọn ở vòng trong trên fold chưa tham gia lựa chọn.

Nested CV giúp giảm thiên lệch do dùng cùng dữ liệu cho lựa chọn và đánh giá, nhưng tốn tài nguyên và vẫn phải bảo toàn cấu trúc nhóm/thời gian. Nếu đã có test cuối độc lập được khóa, có thể dùng CV trên train để chọn mô hình rồi đánh giá một lần trên test.

## 10. Chọn tỷ lệ chia và kích thước tập test

Các tỷ lệ như 70/15/15 hoặc 80/10/10 chỉ là **điểm khởi đầu**, không phải quy tắc phổ quát. Cần quyết định dựa trên:

- Tổng số mẫu và số mẫu độc lập thực sự;
- Tỷ lệ lớp hiếm và số mẫu dương cần để ước lượng recall;
- Số lượng nhóm/thực thể;
- Độ dài chu kỳ thời gian và drift;
- Số ứng viên/siêu tham số cần so sánh;
- Độ chính xác mong muốn của metric và khoảng tin cậy.

Với phân loại hiếm, hãy tính số mẫu dương dự kiến trong validation và test. Nếu test không có mẫu dương, không thể ước lượng recall. Nếu chỉ có rất ít mẫu dương, khoảng tin cậy sẽ rộng và thứ hạng mô hình dễ đổi theo vài trường hợp.

**Không tăng kích thước test bằng cách lấy nhiều bản ghi tương quan rồi coi chúng là quan sát độc lập.** Ví dụ 10.000 giao dịch từ 20 khách hàng không tương đương 10.000 khách hàng độc lập. Đơn vị bootstrap và khoảng bất định nên phản ánh cấu trúc lấy mẫu, chẳng hạn bootstrap theo khách hàng hoặc theo khối thời gian.

Nếu dữ liệu quá ít để giữ một test holdout đủ lớn, cân nhắc nested CV hoặc repeated CV phù hợp với cấu trúc dữ liệu, đồng thời công bố rõ phương pháp ước lượng và giới hạn. Không được xem điểm validation được dùng nhiều lần như test độc lập.

## 11. Đánh giá phân phối nhãn và metric sau khi chia

Sau khi chia, cần kiểm tra các tập có phù hợp với mục tiêu không:

- Số mẫu và số nhóm độc lập;
- Tỷ lệ nhãn, số lượng mỗi lớp và các lớp hiếm;
- Phân phối đặc trưng quan trọng, missing rate, outlier và thời điểm;
- Nguồn dữ liệu, địa điểm, nhóm khách hàng, phiên bản thiết bị;
- Tỷ lệ nhãn chưa xác nhận hoặc độ trễ nhãn;
- Các mẫu trùng/near-duplicate và quan hệ giữa các tập.

Với phân loại, báo cáo confusion matrix, precision, recall, F1 hoặc metric theo chi phí. Với dữ liệu lệch lớp, PR-AUC thường cung cấp góc nhìn hữu ích hơn accuracy đơn lẻ; nhưng vẫn cần báo cáo prevalence và metric tại ngưỡng vận hành.

Với hồi quy, có thể báo cáo MAE, RMSE và sai số theo phân đoạn. Nếu dự đoán xác suất, kiểm tra log loss, Brier score và calibration. Nếu xếp hạng, chọn metric tại ngân sách thực tế như precision@k hoặc recall@k.

**Metric phải được chọn trước khi mở test.** Nếu test cho kết quả khác kỳ vọng, hãy báo cáo và phân tích nguyên nhân; không đổi metric sau khi nhìn kết quả chỉ để làm mô hình trông tốt hơn.

### 11.1. Báo cáo kết quả theo nhóm

Điểm tổng thể có thể che khuất hiệu quả thấp ở một nhóm nhỏ. Nên phân tích theo các phân đoạn có ý nghĩa nghiệp vụ và được phép sử dụng, ví dụ nguồn dữ liệu, vùng, thiết bị, thời kỳ hoặc nhóm người dùng. Với mỗi nhóm, báo cáo cả số mẫu và số mẫu thuộc lớp mục tiêu; tránh kết luận mạnh từ một nhóm quá ít dữ liệu.

Nếu đánh giá nhiều nhóm, cần chú ý bất định và vấn đề so sánh nhiều lần. Không nên lựa chọn nhóm để công bố chỉ vì chúng cho kết quả thuận lợi.

## 12. Quản lý phiên bản và khả năng tái lập

Một bộ split cần có thể tái tạo để so sánh mô hình một cách công bằng. Nên lưu manifest chứa:

| Trường manifest | Ý nghĩa |
|---|---|
| sample_id | Định danh ổn định của mẫu |
| split | train / validation / test hoặc fold ID |
| group_id | Nhóm/thực thể dùng cho quy tắc chia |
| event_time | Thời điểm sự kiện |
| prediction_time | Thời điểm đặc trưng được chốt |
| label_available_time | Thời điểm nhãn đã có thể dùng |
| label_version | Phiên bản quy tắc/nguồn nhãn |
| source_version | Phiên bản nguồn dữ liệu |
| split_version | Phiên bản quy tắc chia |
| assignment_reason | Random seed, mốc thời gian, group holdout hoặc lý do khác |

Khi dữ liệu mới đến, không nên âm thầm thay đổi split cũ rồi so sánh kết quả như thể cùng một benchmark. Có thể tạo **dataset version** mới với manifest mới và ghi rõ thay đổi. Giữ một test chuẩn ổn định để so sánh các mô hình trong cùng một phạm vi; nếu test đã được dùng nhiều lần hoặc không còn đại diện, thiết kế test mới cho chu kỳ đánh giá tiếp theo.

Cần ghi lại phiên bản code, thư viện, cấu hình, seed, định nghĩa đặc trưng và quy trình tiền xử lý. Seed giúp tái lập một số thao tác ngẫu nhiên nhưng không bảo đảm kết quả giống tuyệt đối trên mọi backend/phần cứng.

## 13. Ví dụ Python: chia theo nhóm và xây dựng pipeline

Ví dụ dùng pandas và scikit-learn. Giả sử `df` có các cột `customer_id`, `label`, `age`, `income`, `tenure`. Mục tiêu là đánh giá mô hình trên **khách hàng chưa xuất hiện trong train**. Ta chia theo nhóm, sau đó fit imputer, scaler và logistic regression bên trong pipeline.

```python
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, average_precision_score

features = ["age", "income", "tenure"]
target = "label"
groups = df["customer_id"]

# 80% khach hang vao train, 20% vao phan tam de tach validation/test.
outer = GroupShuffleSplit(n_splits=1, test_size=0.20, random_state=42)
train_idx, holdout_idx = next(outer.split(df, df[target], groups=groups))

train_df = df.iloc[train_idx].copy()
holdout_df = df.iloc[holdout_idx].copy()

# Tach holdout thanh validation va test theo customer_id.
inner = GroupShuffleSplit(n_splits=1, test_size=0.50, random_state=43)
val_rel, test_rel = next(
    inner.split(holdout_df, holdout_df[target], groups=holdout_df["customer_id"])
)
valid_df = holdout_df.iloc[val_rel].copy()
test_df = holdout_df.iloc[test_rel].copy()

# Pipeline chi fit imputer/scaler/model tren train.
model = make_pipeline(
    SimpleImputer(strategy="median"),
    StandardScaler(),
    LogisticRegression(max_iter=1000, class_weight="balanced"),
)
model.fit(train_df[features], train_df[target])

# Validation duoc dung de lua chon mo hinh/nguong.
valid_prob = model.predict_proba(valid_df[features])[:, 1]
print("Validation PR-AUC:", average_precision_score(valid_df[target], valid_prob))

# Sau khi chot mo hinh va nguong, danh gia test mot lan.
test_prob = model.predict_proba(test_df[features])[:, 1]
test_pred = (test_prob >= 0.5).astype(int)
print(classification_report(test_df[target], test_pred))
```

Đây là ví dụ minh họa, cần điều chỉnh theo dữ liệu thực tế:

- GroupShuffleSplit không bảo đảm tỷ lệ lớp được phân tầng; phải kiểm tra số mẫu dương ở từng tập.
- Các tỷ lệ chia theo số **nhóm** có thể không bằng tỷ lệ theo số dòng nếu nhóm có kích thước khác nhau.
- Nếu mục tiêu là khách hàng hiện hữu trong tương lai, cần thiết kế temporal split thay vì group holdout.
- Threshold 0,5 chỉ để minh họa; trong dự án phải chọn ngưỡng trên validation theo chi phí hoặc ràng buộc nghiệp vụ.
- Nếu dùng oversampling, chỉ đưa sampler vào pipeline train/fold (thường dùng pipeline tương thích với imbalanced-learn), không áp dụng lên validation/test.

### 13.1. Ví dụ chia theo thời gian

Nếu mục tiêu là dự đoán sự kiện tương lai, chia theo mốc thời gian và kiểm tra nhãn đã sẵn sàng:

```python
import pandas as pd

# prediction_time: thoi diem tao mau du doan
# label_available_time: thoi diem nhan da duoc xac nhan
train_cutoff = pd.Timestamp("2025-07-01", tz="UTC")
valid_cutoff = pd.Timestamp("2025-08-01", tz="UTC")
test_cutoff = pd.Timestamp("2025-09-01", tz="UTC")
valid_label_as_of = pd.Timestamp("2025-09-01", tz="UTC")
test_label_as_of = pd.Timestamp("2025-10-15", tz="UTC")

train = df[
    (df["prediction_time"] < train_cutoff)
    & (df["label_available_time"] <= train_cutoff)
].copy()

valid = df[
    (df["prediction_time"] >= train_cutoff)
    & (df["prediction_time"] < valid_cutoff)
    & (df["label_available_time"] <= valid_label_as_of)
].copy()

test = df[
    (df["prediction_time"] >= valid_cutoff)
    & (df["prediction_time"] < test_cutoff)
    & (df["label_available_time"] <= test_label_as_of)
].copy()
```

Trong triển khai thật, điều kiện nhãn cần phản ánh **thời điểm giả lập huấn luyện hoặc đánh giá**. Mô hình được fit tại `train_cutoff`, vì vậy train chỉ dùng nhãn đã có ở mốc đó. Validation được đánh giá sau `valid_label_as_of`; kết quả test chỉ được đọc sau `test_label_as_of`, khi cửa sổ kết quả và độ trễ xác minh đã đủ. Với nhãn có cửa sổ tương lai, cần tính thêm cửa sổ quan sát và độ trễ xác minh; ví dụ trên chỉ là khung minh họa, không tự xử lý mọi kiểu nhãn trễ hoặc purge gap.

## 14. Bài tập tự luyện

### Bài 1 – Chọn phương pháp chia

Một nền tảng thương mại điện tử có 500.000 giao dịch từ 30.000 khách hàng trong 18 tháng. Mục tiêu là dự đoán khách hàng có mua lại trong 30 ngày tới hay không, triển khai cho khách hàng hiện hữu.

1. Vì sao random split từng giao dịch có thể gây leakage?
2. Vì sao group split hoàn toàn theo khách hàng có thể mô phỏng sai mục tiêu này?
3. Đề xuất cách chia train/validation/test và cách xử lý nhãn 30 ngày.
4. Nếu sau này mục tiêu chuyển sang dự đoán cho khách hàng mới, điều gì cần thay đổi?

### Bài 2 – Phát hiện leakage

Một nhóm làm mô hình phát hiện lỗi sản phẩm. Trước khi chia dữ liệu, nhóm đã:
- Chuẩn hóa toàn bộ dữ liệu bằng mean/std;
- Tạo 5 ảnh augmentation từ mỗi ảnh gốc;
- Chia ngẫu nhiên tất cả ảnh thành train và test;
- Dùng SMOTE trên toàn bộ dữ liệu;
- Chọn threshold dựa trên F1 của test.

1. Xác định ít nhất 4 nguồn leakage hoặc sai lệch đánh giá.
2. Viết lại thứ tự pipeline phù hợp.
3. Nếu nhiều ảnh của cùng một sản phẩm hoặc lô, đơn vị chia nên là gì?

### Bài 3 – Chọn tỷ lệ và độ tin cậy

Một bộ dữ liệu có 2.000 mẫu, trong đó chỉ 40 mẫu thuộc lớp dương.

1. Nếu chia test 20% bằng stratified split, kỳ vọng có bao nhiêu mẫu dương trong test?
2. Vì sao số mẫu dương này vẫn có thể chưa đủ để ước lượng recall chính xác?
3. Nêu hai cách tiếp cận khi dữ liệu hiếm nhưng vẫn cần đánh giá độc lập.
4. Vì sao không nên đưa thêm nhiều bản ghi từ cùng một khách hàng vào test chỉ để tăng số mẫu?

### Bài 4 – Thiết kế quy trình cho dự đoán tương lai

Một hệ thống dự báo số yêu cầu hỗ trợ trong ngày kế tiếp. Nhãn là tổng số yêu cầu thực tế trong ngày đó; đặc trưng có lịch ngày nghỉ, chiến dịch đã lên kế hoạch và số yêu cầu của 7 ngày trước.

1. Định nghĩa prediction time, feature window, target window và label availability time.
2. Đề xuất temporal split cho train/validation/test.
3. Giải thích vì sao chuẩn hóa dựa trên toàn bộ 2 năm dữ liệu trước khi chia là leakage.
4. Đề xuất cách đánh giá khi có mùa vụ và một chiến dịch lớn chỉ xuất hiện trong test.

### Bài 5 – Lập manifest và kiểm tra

Thiết kế các trường trong manifest để lưu quyết định split cho một dự án phân loại ảnh y khoa.

1. Những ID nào cần lưu để kiểm tra ảnh cùng bệnh nhân không xuất hiện ở nhiều tập?
2. Cần lưu mốc thời gian và phiên bản nhãn nào?
3. Viết ít nhất 5 kiểm tra tự động nên chạy sau khi chia.
4. Nếu đổi quy tắc gán nhãn nhưng giữ nguyên file ảnh, vì sao cần tạo phiên bản dataset/label mới?

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Random split giao dịch có thể đưa cùng khách hàng vào train và test, khiến mô hình khai thác đặc điểm riêng của khách hàng. Group split hoàn toàn theo khách hàng lại đánh giá khách hàng mới, khác mục tiêu khách hàng hiện hữu. Nên dùng temporal split theo thời điểm dự đoán; chỉ dùng mẫu train có nhãn 30 ngày đã trưởng thành trước mốc huấn luyện; validation và test ở các khoảng thời gian sau, thêm purge gap nếu cửa sổ nhãn chồng lấn. Nếu mục tiêu là khách hàng mới, bổ sung group holdout và kiểm tra đồng thời thứ tự thời gian.

**Bài 2.** Chuẩn hóa toàn bộ dữ liệu làm lộ thống kê test; augmentation trước chia khiến ảnh cùng gốc đi qua nhiều tập; chia ảnh ngẫu nhiên làm rò rỉ sản phẩm/lô; SMOTE toàn bộ dữ liệu làm dữ liệu tổng hợp test ảnh hưởng train và ngược lại; chọn threshold theo test biến test thành validation. Pipeline đúng: xác định đơn vị sản phẩm/lô, chia theo nhóm, tạo augmentation và oversampling chỉ trên train, fit scaler trên train, chọn threshold trên validation, khóa pipeline rồi đánh giá test. Đơn vị chia phụ thuộc mục tiêu: sản phẩm mới hoặc lô mới cần group theo sản phẩm/lô tương ứng.

**Bài 3.** Test 20% có 400 mẫu; tỷ lệ dương 2% cho kỳ vọng khoảng 8 mẫu dương. Recall chỉ dựa trên số dương thật nên 8 mẫu tạo khoảng bất định lớn. Có thể dùng cross-validation phù hợp với cấu trúc dữ liệu để tận dụng mẫu, hoặc thu thập thêm dữ liệu/giữ test theo thời gian dài hơn; vẫn cần giữ nguyên test độc lập với lựa chọn. Nhiều bản ghi cùng khách hàng tương quan không làm tăng số đơn vị độc lập tương ứng.

**Bài 4.** Ví dụ: prediction time là cuối ngày \(t\); feature window gồm lịch và yêu cầu từ \(t-6\) đến \(t\); target window là ngày \(t+1\); nhãn khả dụng sau khi ngày \(t+1\) kết thúc và dữ liệu được xác nhận. Chia train ở giai đoạn cũ, validation tiếp theo, test mới nhất; nhãn train phải đã khả dụng tại mốc fit. Fit chuẩn hóa trên train để không sử dụng phân phối tương lai. Với chiến dịch lớn chỉ xuất hiện trong test, báo cáo đó là kiểm tra một kịch bản shift/sự kiện đặc biệt; không được điều chỉnh mô hình bằng test rồi vẫn gọi kết quả là độc lập.

**Bài 5.** Lưu sample/image ID, patient ID, study/session ID, site/device ID nếu liên quan, thời điểm chụp, thời điểm chẩn đoán/nhãn sẵn sàng, label version, split version và split assignment. Kiểm tra: không giao patient ID giữa các tập khi mục tiêu là bệnh nhân mới; không có ảnh trùng hoặc augmentation cùng gốc qua tập; nhãn và lớp hợp lệ; số lượng mỗi lớp; timestamp đúng thứ tự; không có feature sau thời điểm dự đoán; tất cả mẫu được gán đúng một split. Đổi quy tắc nhãn làm thay đổi ý nghĩa của target, do đó phải lưu phiên bản để biết mô hình đã học và được đánh giá trên định nghĩa nào.

</details>

## 15. Mẫu checklist trước khi mở test

| Nội dung | Câu hỏi xác nhận |
|---|---|
| Kịch bản triển khai | Đã định nghĩa quần thể mục tiêu, đơn vị dự đoán và thời điểm dự đoán? |
| Nhãn | Cửa sổ nhãn, nguồn xác nhận và độ trễ nhãn đã rõ? |
| Đơn vị chia | Đã chọn mẫu, nhóm, thời gian hay địa điểm theo mục tiêu? |
| Leakage | Đã kiểm tra bản ghi trùng, nhóm trùng, đặc trưng tương lai và join dữ liệu? |
| Pipeline | Imputer, scaler, encoder, selector, sampler và calibration được fit ở đúng tập/fold? |
| Validation | Mọi lựa chọn mô hình, siêu tham số, threshold và metric chính đã chốt? |
| Test | Test đủ mẫu/nhãn, đại diện kịch bản và chưa tham gia lựa chọn? |
| Báo cáo | Có số lượng mẫu, số nhóm, tỷ lệ lớp, metric, khoảng bất định và kết quả theo nhóm? |
| Tái lập | Có manifest, split version, label version, seed, code và cấu hình? |
| Triển khai | Có kế hoạch theo dõi drift, nhãn trễ và tái đánh giá? |

**Nguyên tắc cốt lõi:** Chia train, validation và test là cách mô phỏng quá trình mô hình gặp dữ liệu trong thực tế. Hãy xác định đúng đơn vị dự đoán, nhóm liên quan, mốc thời gian và khả dụng của nhãn trước khi chia; đặt mọi bước học từ dữ liệu bên trong train/fold; khóa test cho tới khi quy trình đã chốt. Một phép chia đúng giúp điểm số đánh giá có ý nghĩa, nhưng vẫn cần kiểm tra giả định, bất định thống kê và thay đổi dữ liệu khi triển khai.
