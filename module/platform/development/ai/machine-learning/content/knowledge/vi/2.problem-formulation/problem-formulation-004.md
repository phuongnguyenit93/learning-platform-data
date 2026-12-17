# Phân biệt phân loại, hồi quy, xếp hạng, phân cụm và phát hiện bất thường

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Chuyển câu hỏi nghiệp vụ thành **đầu vào, đầu ra, đơn vị dự đoán và tiêu chí thành công** rõ ràng.
2. Nhận diện năm dạng bài toán học máy phổ biến: **phân loại (classification), hồi quy (regression), xếp hạng (ranking), phân cụm (clustering)** và **phát hiện bất thường (anomaly detection)**.
3. Chọn kiểu dữ liệu nhãn, họ mô hình cơ sở và thước đo phù hợp; giải thích vì sao một bài toán có vẻ giống bài toán khác nhưng cần cách đánh giá khác.
4. Nhận ra rủi ro rò rỉ dữ liệu, mất cân bằng nhãn, thiên lệch trong quan sát và sai lệch giữa đánh giá ngoại tuyến với mục tiêu thực tế.

Đây là bước **mô hình hóa bài toán**, trước các bước chuẩn bị dữ liệu, tạo đặc trưng, huấn luyện, so sánh mô hình và phân tích lỗi. Không nên chọn thuật toán trước khi xác định chính xác đầu ra cần tạo và quyết định sẽ dùng đầu ra đó.

## 1. Nhìn từ đầu ra: năm câu hỏi khác nhau

Giả sử có dữ liệu lịch sử của một nền tảng học tập: lượt học, điểm kiểm tra, bài đã xem, hoạt động trên hệ thống. Cùng nguồn dữ liệu này có thể phục vụ năm mục tiêu hoàn toàn khác nhau.

| Dạng bài toán | Câu hỏi trung tâm | Đầu ra điển hình | Nhãn khi huấn luyện | Ví dụ trong nền tảng học tập |
|---|---|---|---|---|
| **Phân loại** | Đối tượng thuộc lớp nào? | Lớp, xác suất của các lớp | Nhãn rời rạc, đã biết | Người học có hoàn thành khóa trong 30 ngày tới hay không? |
| **Hồi quy** | Đại lượng có giá trị bao nhiêu? | Số thực hoặc giá trị số được dự báo | Giá trị số, đã biết | Người học sẽ dành bao nhiêu phút luyện tập trong 7 ngày tới? |
| **Xếp hạng** | Trong các ứng viên, nên ưu tiên ai/cái gì? | Thứ tự ứng viên theo từng ngữ cảnh | Mức độ liên quan, cặp ưu tiên hoặc phản hồi tương tác | Bài học nào nên hiển thị ở vị trí 1, 2, 3 cho một người học? |
| **Phân cụm** | Dữ liệu tự hình thành những nhóm giống nhau nào? | Mã cụm hoặc mức độ thuộc cụm | Thường **không** có nhãn nhóm đích | Các kiểu hành vi học tập phổ biến là gì? |
| **Phát hiện bất thường** | Quan sát nào khác đáng kể với hành vi bình thường? | Điểm bất thường và/hoặc cờ cảnh báo | Có thể thiếu, rất ít hoặc có nhãn | Phiên hoạt động nào có số lần gửi bài bất thường? |

Điểm phân biệt cốt lõi **không phải kiểu dữ liệu đầu vào**. Dữ liệu dạng bảng có thể dùng cho cả năm bài toán. Cần xác định người dùng sẽ **làm gì với kết quả**: gán nhãn, ước lượng giá trị, sắp thứ tự, khám phá cấu trúc hay điều tra ngoại lệ.

### Bốn câu hỏi cần chốt trước khi chọn mô hình

1. **Đơn vị xử lý là gì?** Một người học, một phiên học, một cặp (người học, bài học), hay cả tập người học?
2. **Đầu ra cần dùng có dạng gì?** Một lớp, một số, một danh sách đã sắp thứ tự, một nhóm khám phá được hay một cảnh báo?
3. **Có dữ liệu để học đúng đầu ra ấy không?** Nhãn xác thực, đánh giá mức độ liên quan, lịch sử tương tác, hay chỉ có đặc trưng chưa gán nhãn?
4. **Sai lầm nào tốn kém nhất?** Bỏ sót người có nguy cơ, dự báo lệch nhiều phút, bỏ lỡ bài học phù hợp trong top 5, tạo nhóm thiếu ổn định hay sinh quá nhiều cảnh báo sai?

Đôi khi một nhu cầu được giải bằng quy tắc cố định hoặc tìm kiếm thông thường, không nhất thiết bằng học máy. Chẳng hạn, “lọc các bài chưa hoàn thành và sắp theo ngày tạo” là truy vấn có quy tắc rõ ràng. Chỉ khi cần **suy ra** nhãn, số, mức độ liên quan hoặc cấu trúc chưa biết từ dữ liệu, việc huấn luyện mô hình mới có cơ sở.

## 2. Phân loại: dự đoán một nhãn rời rạc

### Phát biểu

Với đặc trưng \(x\), mô hình dự đoán nhãn \(y\) thuộc một tập lớp xác định trước: \(y \in \{c_1,\ldots,c_K\}\). Mô hình thường trả về xác suất ước lượng \(P(y=c_k\mid x)\); nhãn cuối cùng được chọn theo xác suất hoặc theo một **ngưỡng quyết định**.

Ví dụ: tại thời điểm người học đăng nhập, dự đoán liệu họ có hoàn thành khóa trong **30 ngày sau thời điểm dự đoán** hay không. Từ lịch sử trước thời điểm đó, tạo nhãn \(y=1\) nếu hoàn thành trong cửa sổ 30 ngày và \(y=0\) nếu không.

Các biến thể:

- **Nhị phân:** hoàn thành / không hoàn thành.
- **Đa lớp:** mức hỗ trợ phù hợp là “tự học”, “nhắc nhẹ”, “cần cố vấn”, với **một** nhãn cho mỗi đối tượng.
- **Đa nhãn:** một bài học đồng thời thuộc nhiều chủ đề, chẳng hạn “đại số” và “xác suất”; mỗi chủ đề có nhãn đúng/sai riêng.

### Cách huấn luyện và đánh giá

- Mô hình cơ sở: dự đoán lớp phổ biến nhất hoặc xác suất tần suất; mô hình cổ điển: logistic regression, cây quyết định, random forest, gradient boosting, SVM.
- Hàm mất mát thường gặp: log loss/cross-entropy cho dự đoán xác suất; một số thuật toán dùng mục tiêu khác.
- **Accuracy** phù hợp khi chi phí và tần suất các lớp tương đối cân bằng. Khi lớp quan tâm hiếm, xem **precision, recall, F1**, đặc biệt **PR-AUC**; cân nhắc ROC-AUC, ma trận nhầm lẫn và hiệu chỉnh xác suất (calibration).
- Ngưỡng dự đoán phải dựa vào chi phí nghiệp vụ. Ví dụ, nếu bỏ sót người có nguy cơ tốn kém hơn nhắc nhầm, có thể ưu tiên recall rồi kiểm tra số lượng cảnh báo và precision thực tế.

**Bẫy thường gặp:** 98% phiên học là bình thường nên mô hình luôn đoán “bình thường” vẫn có accuracy 98%, nhưng không phát hiện được phiên có vấn đề. Một giá trị như **0,8 xác suất hoàn thành** là đầu ra của *bộ phân loại xác suất*, dù nó là số thực; bản chất bài toán vẫn là dự đoán biến cố nhị phân.

## 3. Hồi quy: dự đoán độ lớn của một đại lượng

### Phát biểu

Với đặc trưng \(x\), mô hình ước lượng giá trị số \(y\), thường viết \(\hat y=f(x)\), chẳng hạn số phút học tuần tới hoặc điểm số kỳ đánh giá. Giá trị có thể liên tục hoặc là số đếm; với số đếm, đôi khi cần mô hình chuyên biệt hoặc phép biến đổi phù hợp.

Ví dụ: dự đoán **tổng phút luyện tập của mỗi người học trong 7 ngày tới**. Người học không luyện tập có nhãn bằng 0, miễn là hệ thống vẫn quan sát được đầy đủ giai đoạn này. Không được tự điền 0 cho người bị mất log hoặc chưa đủ 7 ngày theo dõi.

### Cách huấn luyện và đánh giá

- Mô hình cơ sở: luôn dự đoán **trung vị** của tập huấn luyện nếu tối ưu MAE, hoặc **trung bình** nếu tối ưu MSE; mô hình cổ điển: linear/ridge regression, random forest regressor, gradient boosting regressor.
- **MAE** (mean absolute error) cho biết sai lệch tuyệt đối trung bình theo đơn vị đích; dễ diễn giải, ít nhạy với sai số lớn hơn RMSE.
- **RMSE** phạt sai số lớn mạnh hơn; **\(R^2\)** có thể bổ sung nhưng không tự nó cho biết sai số “bao nhiêu phút”. Luôn so với baseline và quan sát phân phối phần dư.
- Kiểm tra sai số theo nhóm người học, mức hoạt động, khoảng giá trị của nhãn và theo thời gian; dự báo số phút âm cần được xử lý bằng giả định hoặc mô hình phù hợp, không chỉ che đi khi báo cáo.

**Bẫy thường gặp:** Chuyển điểm số 0–100 thành “đạt”/“không đạt” làm bài toán trở thành **phân loại** nhưng đánh mất chi tiết khoảng cách giữa 59 và 20. Ngược lại, dự đoán chính xác điểm số khi hành động chỉ phụ thuộc việc đạt ngưỡng có thể đặt mục tiêu huấn luyện khác với mục tiêu sử dụng. Cần chọn đầu ra theo quyết định sau dự báo.

## 4. Xếp hạng: tối ưu thứ tự ứng viên trong từng ngữ cảnh

### Phát biểu

Xếp hạng nhận **một ngữ cảnh** (query) \(q\) và một tập ứng viên \(D_q=\{d_1,\ldots,d_n\}\), rồi tạo điểm \(s(q,d_i)\) để sắp thứ tự. Kết quả mong muốn thường là **top \(k\)** ứng viên phù hợp nhất với ngữ cảnh đó.

Ví dụ: sau khi người học mở trang gợi ý, hệ thống phải chọn thứ tự 5 bài học từ 40 bài phù hợp điều kiện tiên quyết. Một bản ghi huấn luyện có thể là cặp **(người học, bài học)** với đặc trưng về mức nắm vững kiến thức, chủ đề và độ khó; các cặp phải được nhóm theo **cùng lần yêu cầu gợi ý**.

### Nhãn và cách học

- **Pointwise:** dự đoán một mức liên quan cho từng cặp, sau đó sắp theo điểm. Dễ làm baseline nhưng tối ưu từng cặp chưa chắc tối ưu cả danh sách.
- **Pairwise:** học rằng ứng viên A nên đứng trước B trong cùng ngữ cảnh.
- **Listwise:** tối ưu chất lượng thứ tự của cả danh sách hoặc một xấp xỉ của thước đo danh sách.

Nhãn có thể là mức độ liên quan 0–3 do chuyên gia chấm, kết quả học tập sau khi chọn bài hoặc tín hiệu tương tác. **Lượt nhấp không đồng nghĩa tuyệt đối với sự phù hợp**: bài ở vị trí cao dễ được nhìn thấy hơn. Một bài chưa được hiển thị thường **không thể** coi là nhãn âm tin cậy.

### Đánh giá

- **NDCG@k** ưu tiên xếp ứng viên liên quan cao lên đầu, dùng được với nhãn nhiều mức.
- **MAP@k** hữu ích khi liên quan được xem là nhị phân và cần tìm nhiều ứng viên đúng.
- **MRR** phù hợp nếu chủ yếu quan tâm vị trí của **kết quả đúng đầu tiên**.
- Các chỉ số tính **trong từng ngữ cảnh** rồi tổng hợp; cần giữ ranh giới ngữ cảnh khi huấn luyện, chia dữ liệu và đánh giá. Ngoài điểm ngoại tuyến, có thể theo dõi tỷ lệ học tiếp, tỷ lệ hoàn thành và phản hồi thực tế khi đưa vào sử dụng.

**Phân biệt với phân loại:** Mô hình dự đoán “bài này có được bấm không?” là bài toán phân loại cho từng cặp. Nếu mục tiêu cuối cùng là **chọn thứ tự 5 bài trên một trang**, phải đánh giá kết quả như bài toán xếp hạng theo nhóm, ngay cả khi dùng xác suất phân loại làm điểm baseline. Chọn 5 bài “có khả năng được bấm cao” còn cần kiểm tra mức trùng lặp, tính đa dạng và ràng buộc tiên quyết nếu sản phẩm đòi hỏi.

## 5. Phân cụm: khám phá nhóm khi chưa có nhãn đích

### Phát biểu

Cho các vector đặc trưng \(x_1,\ldots,x_n\) chưa có nhãn nhóm, thuật toán tìm cấu trúc để những đối tượng **tương đồng theo cách biểu diễn đã chọn** nằm gần nhau hơn. Đầu ra có thể là nhãn cụm \(z_i\), xác suất thuộc cụm hoặc mô tả vùng mật độ.

Ví dụ: gom người học theo tỷ lệ hoàn thành bài, số ngày hoạt động, khoảng thời gian giữa các phiên và tỷ lệ làm lại bài để **khám phá kiểu hành vi**. Không được gọi trước các cụm là “giỏi”, “kém” nếu chưa có bằng chứng kiểm chứng; thuật toán chỉ biết khoảng cách/mật độ đặc trưng.

### Cách huấn luyện và đánh giá

- **K-means** chia dữ liệu thành \(K\) cụm dựa vào khoảng cách tới tâm; thường cần chuẩn hóa đặc trưng số và chọn \(K\).
- **DBSCAN** tìm các vùng mật độ, có thể đánh dấu điểm nhiễu và không cần ấn định số cụm; nhạy với cách chọn thước đo khoảng cách và tham số mật độ.
- **Gaussian mixture** mô tả các cụm theo phân phối xác suất, hữu ích khi cần mức độ thuộc cụm.
- Đánh giá bằng sự **ổn định khi đổi mẫu/thời gian**, khả năng giải thích và tính hữu ích của từng cụm. Silhouette score có thể tham khảo với giả định hình học phù hợp; điểm cao không tự động chứng minh cụm có ý nghĩa nghiệp vụ.
- Nếu có nhãn chuẩn **chỉ để kiểm chứng**, có thể dùng ARI/NMI để so sánh. Việc này không biến thuật toán không giám sát thành phân loại.

**Bẫy thường gặp:** Dùng chung thang đo cho “phút học” (0–1000) và “tỷ lệ hoàn thành” (0–1) có thể khiến phút học lấn át khoảng cách. Tên cụm do người phân tích đặt sau khi xem dữ liệu là **diễn giải**, không phải sự thật có sẵn trong thuật toán. Một phân cụm tốt trên tập hiện tại cũng có thể mất ổn định khi hành vi thay đổi.

## 6. Phát hiện bất thường: tìm quan sát đáng xem xét

### Phát biểu

Bài toán tập trung vào các điểm, phiên hoặc chuỗi hành vi **khác với phân bố tham chiếu**. Mô hình tính điểm bất thường \(a(x)\); quy tắc cảnh báo dùng ngưỡng \(t\), ví dụ cảnh báo khi \(a(x)>t\), với quy ước điểm càng cao càng bất thường.

Ví dụ: trong từng khoảng 10 phút, nhận diện phiên học có tần suất gửi câu trả lời và tốc độ đổi thiết bị lệch đáng kể với hành vi tham chiếu. Một điểm bất thường **chưa phải kết luận gian lận**; nó chỉ là đề xuất kiểm tra.

Ba tình huống dữ liệu thường gặp:

1. **Không giám sát:** chủ yếu có dữ liệu chưa gán nhãn, tìm điểm khác biệt bằng Isolation Forest hoặc Local Outlier Factor.
2. **Một lớp / bán giám sát theo nghĩa dữ liệu bình thường:** có tập được tin là bình thường để học vùng thông thường, ví dụ One-Class SVM; cần kiểm tra tập “bình thường” có thực sự sạch không.
3. **Có nhãn bất thường và bình thường đáng tin cậy:** có thể giải thành **phân loại nhị phân**, nhất là khi mẫu sự cố đủ đại diện cho tương lai.

### Đánh giá và triển khai

- Khi có nhãn xác minh: dùng precision, recall, PR-AUC và kiểm tra ma trận nhầm lẫn tại ngưỡng thực tế.
- Khi nhãn khan hiếm: đánh giá **precision trong top \(k\) ca được điều tra**, số cảnh báo mỗi ngày, tỷ lệ cảnh báo sai được chuyên gia xác nhận và độ trễ phát hiện. Những chỉ số này phụ thuộc năng lực xử lý cảnh báo.
- Chọn ngưỡng theo tập kiểm định, mức biến động nền và chi phí kiểm tra; không suy ngưỡng từ tập kiểm thử rồi báo kết quả như thể đó là hiệu năng độc lập.
- Theo dõi **data drift**: mùa thi hoặc thay đổi thiết kế bài tập có thể làm hành vi hợp lệ trở nên khác trước.

**Phân biệt với phân cụm:** DBSCAN có thể đánh dấu điểm “nhiễu”, nhưng mục tiêu phân cụm là khám phá nhóm; mục tiêu phát hiện bất thường là **ưu tiên ngoại lệ để xử lý**. Một cụm nhỏ chưa chắc bất thường, và một điểm bất thường trong một nhóm phổ biến vẫn có thể đáng lưu ý.

## 7. Cùng một bối cảnh, năm cách mô hình hóa

Giả sử hệ thống ra quyết định tại thời điểm \(t_0\). Chỉ sử dụng dữ liệu **đã có tại hoặc trước \(t_0\)**, ví dụ số ngày truy cập và lịch sử làm bài trong 14 ngày trước đó. Các cửa sổ tương lai chỉ phục vụ tạo nhãn sau khi đã trôi qua.

| Yêu cầu nghiệp vụ | Đơn vị đầu vào | Nhãn/đích hoặc đối tượng khám phá | Dạng bài toán | Thước đo ưu tiên |
|---|---|---|---|---|
| Nhắc hỗ trợ người có nguy cơ không hoàn thành | Một người học tại \(t_0\) | Có/không hoàn thành trong 30 ngày tiếp theo | Phân loại | Recall và precision ở ngưỡng triển khai |
| Dự kiến tổng thời lượng luyện tập để phân bổ tài nguyên | Một người học tại \(t_0\) | Tổng phút luyện tập trong 7 ngày tới | Hồi quy | MAE (phút), thêm RMSE |
| Chọn thứ tự bài học gợi ý trên trang | Mỗi cặp (người học, bài ứng viên) thuộc một yêu cầu gợi ý | Mức độ phù hợp hoặc phản hồi sau gợi ý | Xếp hạng | NDCG@5 theo yêu cầu |
| Khám phá những kiểu sử dụng nền tảng | Vector hành vi của mỗi người học trong một giai đoạn | Không có nhãn nhóm | Phân cụm | Độ ổn định và khả năng diễn giải |
| Chọn phiên đáng xem xét vì hành vi lạ | Một phiên hoặc một cửa sổ hoạt động | Điểm lệch so với tham chiếu; nhãn điều tra nếu có | Phát hiện bất thường | Precision@k, số cảnh báo sai/ngày |

**Lưu ý về thời gian:** với nhãn “hoàn thành trong 30 ngày tới”, chỉ một mốc \(t_0\) đã cách hiện tại đủ 30 ngày và có dữ liệu quan sát đầy đủ mới được tạo nhãn xác thực. Nếu dùng tổng số bài hoàn thành **sau \(t_0\)** làm đặc trưng, điểm kiểm thử có thể rất cao nhưng mô hình không dùng được khi dự báo thật: đây là **rò rỉ dữ liệu (data leakage)**.

Cũng không được gộp tất cả các mục tiêu thành một “điểm thông minh” chung mà không chứng minh điểm ấy tối ưu quyết định nào. Trong một hệ thống thực, chúng có thể kết hợp theo chuỗi: mô hình hồi quy dự báo mức độ phù hợp, bộ xếp hạng sắp thứ tự; hoặc phân cụm tạo đặc trưng bổ sung cho bộ phân loại. Mỗi khâu vẫn cần mục tiêu và đánh giá riêng.

## 8. Chọn baseline, thiết kế phép thử và kiểm tra tổng quát hóa

### Baseline đủ đơn giản để có ý nghĩa

| Bài toán | Baseline dễ hiểu | Hướng mô hình cổ điển để so sánh |
|---|---|---|
| Phân loại | Lớp phổ biến nhất, tần suất lớp, quy tắc nghiệp vụ | Logistic regression, random forest, gradient boosting |
| Hồi quy | Trung vị/trung bình lịch sử, giá trị gần nhất nếu có ý nghĩa | Ridge regression, random forest regressor |
| Xếp hạng | Mức phổ biến hoặc điểm phù hợp do quy tắc tính **trong từng yêu cầu** | Learning-to-rank pointwise, pairwise, listwise |
| Phân cụm | Phân đoạn theo quy tắc đã có để đối chiếu khả năng giải thích | K-means, DBSCAN, Gaussian mixture |
| Bất thường | Ngưỡng phân vị hoặc robust z-score của dữ liệu tham chiếu | Isolation Forest, One-Class SVM |

Baseline phải được tính **chỉ từ tập huấn luyện**. Đừng so mô hình được tinh chỉnh trên dữ liệu tương lai với một baseline thiếu thông tin mà mô hình thực tế cũng không được phép dùng.

### Các bước thiết kế đánh giá

1. **Chốt đầu ra và ngữ nghĩa nhãn.** Viết rõ cửa sổ quan sát, cửa sổ dự đoán, đơn vị đích, trường hợp thiếu dữ liệu và hành động sau dự đoán.
2. **Tách dữ liệu trước khi học từ dữ liệu.** Với dự báo theo thời gian, dùng phép chia theo mốc thời gian và mô phỏng trạng thái thông tin tại thời điểm dự báo. Với mục tiêu áp dụng cho người học mới, giữ **người học** của tập đánh giá tách khỏi tập huấn luyện; với ứng dụng cho người cũ, phép chia cần phản ánh cách sản phẩm vận hành.
3. **Giữ đúng cấu trúc dữ liệu.** Với ranking, một yêu cầu gợi ý và các ứng viên của nó phải được xử lý như **một nhóm**, tránh làm rò rỉ thông tin cùng ngữ cảnh sang hai tập. Với dữ liệu nhiều bản ghi trên cùng người/phiên, xem xét quan hệ phụ thuộc.
4. **Tiền xử lý trên tập huấn luyện.** Điền giá trị thiếu, chuẩn hóa, mã hóa danh mục, chọn đặc trưng và điều chỉnh siêu tham số trong pipeline hoặc quy trình chỉ học thống kê từ train; không “fit” bộ chuẩn hóa trên toàn bộ dữ liệu trước khi chia.
5. **Chọn thước đo theo mục tiêu thực.** Báo cáo cả chất lượng tổng thể lẫn chi phí lỗi quan trọng: false negative trong cảnh báo nguy cơ, sai số phút lớn ở nhóm hoạt động cao, chất lượng top 5 theo ngữ cảnh, tính ổn định cụm, số ca bất thường cần điều tra.
6. **Phân tích lỗi và khả năng khái quát hóa.** Kiểm tra theo nhóm, theo thời gian, theo mẫu ít xuất hiện; so train với validation/test; quan sát drift. Giữ một tập test cuối cùng để ước lượng kết quả sau khi đã chọn mô hình và ngưỡng.

Đối với cả năm dạng, một mô hình chỉ có ích nếu đánh giá phản ánh tình huống **chưa thấy trong tương lai**. Ví dụ, cụm ổn định trên nhiều lần lấy mẫu đáng tin hơn một bức ảnh phân cụm duy nhất; bộ phát hiện bất thường cần tính đến tải cảnh báo trong vận hành, thay vì chỉ xem điểm trên mẫu giả lập.

## 9. Minh họa cách diễn đạt bài toán thành giao diện học máy

Đoạn giả mã sau chỉ minh họa **khác biệt về đích học và cách dùng đầu ra**; không phải chương trình huấn luyện hoàn chỉnh. Các biến dữ liệu được giả định đã chuẩn bị đúng thời điểm, nhãn và phép chia đã nêu ở trên.

~~~text
# Phân loại: nhãn 0/1, kết quả dùng để chọn hành động theo ngưỡng
classifier.fit(X_train, completed_30d_train)
p_complete = classifier.predict_proba(X_new)[:, 1]
remind = p_complete < threshold_for_support

# Hồi quy: nhãn là số phút; đo độ lệch dự báo theo phút
regressor.fit(X_train, practice_minutes_7d_train)
predicted_minutes = regressor.predict(X_new)

# Xếp hạng: điểm được so sánh GIỮA CÁC ỨNG VIÊN CÙNG YÊU CẦU
ranker.fit(features_for_training_pairs, relevance_labels, query_groups)
scores = ranker.predict(features_for_candidates_in_one_request)
top_5 = sort_candidates_by_score_desc(scores)[:5]

# Phân cụm: khám phá cấu trúc từ đặc trưng, không có nhãn cụm chuẩn
clusterer.fit(X_users_unlabeled)
cluster_ids = clusterer.predict(X_users_new)  # nếu thuật toán hỗ trợ

# Phát hiện bất thường: tính điểm và dùng ngưỡng cảnh báo đã hiệu chỉnh
detector.fit(X_reference)
anomaly_scores = detector.score(X_new)
alerts = anomaly_scores > validated_alert_threshold
~~~

Trong thực tế, thư viện có thể quy ước **điểm bất thường cao hoặc thấp** khác nhau; phải đọc định nghĩa hàm và đổi dấu/so ngưỡng cho đúng. Một số thuật toán, chẳng hạn DBSCAN, không cung cấp trực tiếp phương thức gán cụm cho dữ liệu mới. Không nên suy ra rằng mọi đối tượng mô hình đều có cùng API chỉ vì giả mã dùng tên gọi thống nhất.

## 10. Những tình huống dễ nhầm

| Phát biểu ban đầu | Cách hiểu đúng | Dấu hiệu quyết định |
|---|---|---|
| “Dự đoán điểm thi rồi cho biết đậu hay rớt” | Hồi quy điểm thi **và** áp ngưỡng, hoặc phân loại trực tiếp đậu/rớt | Có cần giá trị điểm chính xác để ra quyết định không? |
| “Dự đoán xác suất nhấp từng bài để chọn top 5” | Bộ phân loại có thể tạo điểm, nhưng **mục tiêu sản phẩm là xếp hạng** | Đánh giá NDCG@5 theo từng lượt gợi ý |
| “Chia người học thành 4 mức đã định nghĩa từ trước” | Phân loại nếu có nhãn 4 mức; phân cụm nếu nhóm chưa biết và cần khám phá | Nhóm có được định nghĩa, gán nhãn trước không? |
| “Tìm các phiên gian lận” | Phân loại nếu có nhãn gian lận đầy đủ và đại diện; phát hiện bất thường nếu cần tìm hành vi lạ chưa biết | Chất lượng/độ phủ của nhãn và mục đích điều tra |
| “Tìm nhóm rất ít người” | Có thể là phân cụm; **nhóm nhỏ không mặc nhiên bất thường** | Mục tiêu là mô tả nhóm hay xử lý ngoại lệ? |
| “Dự đoán có bao nhiêu câu hỏi được trả lời đúng” | Hồi quy/số đếm nếu cần lượng; phân loại nếu chỉ cần “ít nhất 8 câu” | Đầu ra được dùng dưới dạng số hay trạng thái? |

### Bài tập tự kiểm tra

Với mỗi yêu cầu, hãy nêu **đơn vị dự đoán, đầu ra, loại bài toán và ít nhất một chỉ số đánh giá** trước khi đọc gợi ý:

1. Dự đoán học viên có bỏ khóa trong 14 ngày tới để cố vấn gọi điện.
2. Ước lượng thời gian trung bình cần để hoàn thành một chủ đề mới.
3. Chọn 3 bài luyện tập phù hợp nhất từ 20 bài ứng viên cho mỗi học viên.
4. Tìm các kiểu nhịp học mà chưa có bất kỳ tên nhóm nào.
5. Gợi ý chuyên viên xem xét 25 phiên có hành vi khác thường nhất trong ngày.

**Gợi ý đối chiếu:**

1. Một người học tại thời điểm dự đoán; nhãn có/không bỏ khóa; **phân loại**; recall, precision và số cuộc gọi nhầm ở ngưỡng chọn.
2. Một người học–chủ đề (hoặc một chủ đề với quần thể được định nghĩa rõ); số phút; **hồi quy**; MAE theo phút. Phải chỉ rõ “trung bình” là trên những người nào.
3. Một yêu cầu gợi ý và tập bài ứng viên; danh sách 3 bài theo mức liên quan; **xếp hạng**; NDCG@3 theo từng yêu cầu.
4. Một người học với vector hành vi; nhóm chưa gán nhãn; **phân cụm**; độ ổn định giữa các mẫu và ý nghĩa chuyên môn.
5. Một phiên hoạt động; điểm bất thường/top 25; **phát hiện bất thường**; precision@25 sau khi điều tra, kèm tỷ lệ cảnh báo sai.

## 11. Phiếu chốt yêu cầu trước khi huấn luyện

Trước khi bắt đầu chuẩn bị dữ liệu, hãy điền tối thiểu các trường sau cho **mỗi** bài toán:

| Trường | Câu cần trả lời |
|---|---|
| Quyết định nghiệp vụ | Ai sử dụng kết quả, vào thời điểm nào, để làm gì? |
| Đơn vị và quần thể | Một bản ghi đại diện cho ai/cái gì? Áp dụng cho đối tượng mới hay đối tượng đã có lịch sử? |
| Dữ liệu sẵn có | Tại thời điểm quyết định đã quan sát được những trường nào? |
| Đầu ra và nhãn | Lớp, số, thứ tự, cụm hay điểm bất thường? Nhãn được tạo thế nào, sau bao lâu mới có? |
| Độ đo chính và baseline | Chỉ số nào gắn với chi phí lỗi, baseline nào cần vượt qua? |
| Phép chia và giới hạn | Chia theo thời gian, người học hoặc ngữ cảnh ra sao; thông tin nào có nguy cơ rò rỉ? |
| Tiêu chí vận hành | Ngưỡng, top \(k\), số cảnh báo/khối lượng xử lý, độ trễ, khả năng giải thích cần ở mức nào? |

**Nguyên tắc kết thúc:** Phân loại trả lời *loại nào*; hồi quy trả lời *bao nhiêu*; xếp hạng trả lời *ưu tiên cái nào trước*; phân cụm trả lời *những nhóm nào tự hình thành*; phát hiện bất thường trả lời *trường hợp nào đáng kiểm tra*. Khi mô tả bài toán nhất quán với đầu ra, dữ liệu nhãn và thước đo, các bước xây dựng đặc trưng, huấn luyện mô hình cổ điển và phân tích sai số mới có một mục tiêu kiểm chứng được.
