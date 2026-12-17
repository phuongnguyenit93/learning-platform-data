# Pre-pruning, post-pruning và cost-complexity pruning

## 1. Vì sao cần cắt tỉa cây quyết định?

Một ngân hàng muốn dự đoán khách hàng có trả nợ trễ hay không. Cây quyết định có thể học các quy tắc như số ngày quá hạn trước đây, tỷ lệ sử dụng hạn mức và số lần thanh toán trễ. Nếu cây tiếp tục chia đến khi gần như mọi lá chỉ chứa một vài mẫu, nó có thể ghi nhớ cả những ngoại lệ ngẫu nhiên trong tập huấn luyện.

Khi đó, độ chính xác trên train rất cao nhưng kết quả trên khách hàng mới có thể kém. Đây là hiện tượng **overfitting**. Một cách kiểm soát là giới hạn độ phức tạp của cây bằng **pruning (cắt tỉa)**.

Có hai thời điểm cắt tỉa chính:

- **Pre-pruning:** dừng phát triển cây sớm khi phép chia không đáp ứng điều kiện đã đặt.
- **Post-pruning:** phát triển cây trước, sau đó loại những nhánh không đóng góp đủ vào chất lượng dự đoán.

Một phương pháp post-pruning phổ biến là **cost-complexity pruning**, trong đó ta cân bằng lỗi hoặc độ không thuần nhất của cây với số lượng lá. Trong scikit-learn, tham số điều khiển phương pháp này là **ccp_alpha**.

Trong module **AI_MACHINE_LEARNING**, người học cần huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài học này tập trung vào cách điều khiển độ phức tạp của Decision Tree để tránh ghi nhớ nhiễu, lựa chọn mức pruning bằng validation và đánh giá công bằng.

Sau bài học, người học có thể:

1. Giải thích vì sao cây sâu dễ overfit và cây quá nông có thể underfit.
2. Phân biệt pre-pruning với post-pruning.
3. Sử dụng max_depth, min_samples_split, min_samples_leaf và các điều kiện dừng để pre-prune.
4. Diễn giải hàm mục tiêu cost-complexity và vai trò của ccp_alpha.
5. Hiểu weakest-link pruning và đường đi pruning path.
6. Chọn mức pruning bằng cross-validation mà không dùng test để tuning.
7. So sánh hiệu năng, kích thước cây, độ ổn định và khả năng diễn giải.

## 2. Cây quyết định và vấn đề overfitting

### 2.1. Cây phát triển như thế nào?

Decision Tree phân hoạch dữ liệu bằng các câu hỏi trên đặc trưng. Mỗi phép chia tạo ra các nút con; quá trình tiếp tục cho tới khi đạt điều kiện dừng.

Ví dụ bài toán dự đoán khách hàng có rời bỏ dịch vụ:

~~~text
                    days_since_login > 30?
                       /             \
                     Có               Không
                    /                   \
          support_tickets > 2?       orders_90d > 5?
              /       \                 /       \
            Có         Không           Có       Không
           /             \             /          \
        Rời bỏ         Không rời bỏ  Không rời bỏ  Không rời bỏ
~~~

Cây nông có ít điều kiện và dễ giải thích. Cây sâu có thể tạo ra nhiều quy tắc chi tiết, mô tả được những tương tác phức tạp nhưng cũng dễ khớp các mẫu đặc biệt của tập train.

### 2.2. Bias và variance

Độ phức tạp của cây tạo ra trade-off:

- **Cây quá đơn giản:** không đủ phép chia để biểu diễn cấu trúc dữ liệu, dẫn tới bias cao và underfitting.
- **Cây quá phức tạp:** thay đổi nhỏ trong dữ liệu có thể làm thay đổi nhiều nhánh, dẫn tới variance cao và overfitting.
- **Cây được kiểm soát phù hợp:** giữ được các cấu trúc có ích, loại bớt các nhánh chỉ mô tả nhiễu.

Khi tăng độ sâu, training error thường giảm hoặc giữ nguyên vì cây có thêm khả năng chia. Validation error có thể giảm lúc đầu, sau đó tăng khi cây bắt đầu học quá sát dữ liệu train.

### 2.3. Ví dụ trực giác

Giả sử có 1.000 quan sát:

| Cây | Độ sâu | Số lá | Accuracy train | Accuracy validation |
| --- | ---: | ---: | ---: | ---: |
| A | 2 | 4 | 0,78 | 0,76 |
| B | 5 | 18 | 0,87 | 0,83 |
| C | 14 | 180 | 0,99 | 0,79 |

Cây C đạt accuracy train cao nhất nhưng validation thấp hơn cây B. Điều này cho thấy cây C đã học cả những chi tiết không tổng quát hóa tốt.

Mục tiêu pruning không phải luôn tạo cây nhỏ nhất. Mục tiêu là tìm cây đủ đơn giản nhưng vẫn giữ được năng lực dự đoán cần thiết.

## 3. Pre-pruning: dừng cây trước khi quá phức tạp

### 3.1. Khái niệm

Pre-pruning (early stopping) đặt giới hạn trong quá trình xây dựng cây. Nếu một nút không thỏa điều kiện, thuật toán sẽ không chia tiếp nút đó.

Ưu điểm là giảm thời gian huấn luyện, bộ nhớ và nguy cơ phát triển những nhánh quá chi tiết. Hạn chế là một phép chia hữu ích ở tầng sâu có thể bị chặn vì điều kiện dừng ở tầng trên chưa nhìn thấy lợi ích tương lai của nó.

### 3.2. max_depth

max_depth giới hạn số tầng từ nút gốc đến lá.

- max_depth nhỏ: cây ngắn, dễ diễn giải, nguy cơ underfit nếu quá nhỏ.
- max_depth lớn: cây có thể học cấu trúc phức tạp hơn, nhưng dễ overfit.
- max_depth=None: không đặt giới hạn độ sâu riêng; cây vẫn dừng theo các điều kiện khác như lá thuần nhất hoặc min_samples_split.

Ví dụ:

~~~python
from sklearn.tree import DecisionTreeClassifier

shallow_tree = DecisionTreeClassifier(
    max_depth=3,
    random_state=42,
)
~~~

Độ sâu tối ưu phụ thuộc dữ liệu, số lượng đặc trưng, nhiễu và mục tiêu nghiệp vụ. Không có một con số mặc định phù hợp cho mọi bài toán.

### 3.3. min_samples_split

min_samples_split là số mẫu tối thiểu cần có tại một nút để nút đó được phép chia tiếp.

Ví dụ:

- min_samples_split=2 cho phép nút có hai mẫu được xem xét chia.
- min_samples_split=20 yêu cầu nút có ít nhất 20 mẫu.

Giá trị lớn hơn hạn chế các phép chia ở những vùng ít dữ liệu. Điều này thường làm cây nhỏ hơn và giảm variance, nhưng có thể bỏ lỡ các phân nhóm nhỏ thực sự có ý nghĩa.

### 3.4. min_samples_leaf

min_samples_leaf quy định số mẫu tối thiểu phải có trong mỗi lá sau khi chia.

Đây là tham số quan trọng vì nó ngăn cây tạo ra lá chỉ chứa một vài quan sát. Có thể đặt bằng số nguyên hoặc tỷ lệ của tập train.

Ví dụ:

~~~python
tree = DecisionTreeClassifier(
    min_samples_leaf=10,
    random_state=42,
)
~~~

Nếu min_samples_leaf=10, mỗi lá phải có ít nhất 10 mẫu huấn luyện. Tăng tham số này thường làm dự đoán bớt nhạy với các quan sát đơn lẻ và có thể làm xác suất ở lá ổn định hơn.

### 3.5. min_impurity_decrease

Một phép chia chỉ được thực hiện nếu mức giảm impurity có trọng số đạt ít nhất min_impurity_decrease.

Gọi N là số mẫu ở nút gốc, N_t là số mẫu tại nút đang xét, N_left và N_right là số mẫu ở hai nút con. Mức giảm impurity có trọng số có dạng:

**ΔI = (N_t/N) × [I(t) − (N_left/N_t)I(left) − (N_right/N_t)I(right)]**.

Nếu ΔI nhỏ hơn min_impurity_decrease, phép chia bị từ chối.

Tham số này giúp tránh các phép chia chỉ cải thiện độ thuần nhất một lượng rất nhỏ. Tuy nhiên, một ngưỡng quá cao có thể ngăn cả những phép chia hữu ích.

### 3.6. max_leaf_nodes

max_leaf_nodes giới hạn tổng số lá. Khi giới hạn số lá, cây không thể tạo ra quá nhiều vùng quyết định.

Trong scikit-learn, khi đặt max_leaf_nodes, cây được phát triển theo thứ tự ưu tiên các phép chia có mức giảm impurity lớn. Đây là một cách kiểm soát kích thước cây có chủ đích.

### 3.7. Bảng tổng hợp pre-pruning

| Tham số | Kiểm soát | Khi tăng tham số | Rủi ro nếu quá mạnh |
| --- | --- | --- | --- |
| max_depth | Độ sâu tối đa | Cây nông hơn | Underfit |
| min_samples_split | Mẫu tối thiểu để chia nút | Ít nút được chia | Bỏ lỡ cấu trúc nhỏ |
| min_samples_leaf | Mẫu tối thiểu mỗi lá | Lá lớn hơn, ít lá hơn | Mô hình quá thô |
| min_impurity_decrease | Mức giảm impurity tối thiểu | Chỉ giữ phép chia có lợi ích lớn hơn | Bỏ phép chia hữu ích nhưng nhỏ |
| max_leaf_nodes | Số lá tối đa | Giới hạn số vùng dự đoán | Không biểu diễn đủ tương tác |

Các tham số có liên quan với nhau. Ví dụ max_depth=3 và min_samples_leaf=100 có thể tạo cây rất nhỏ; tuning từng tham số riêng lẻ mà không xét tương tác có thể bỏ qua cấu hình tốt.

## 4. Post-pruning: phát triển cây rồi cắt nhánh

### 4.1. Khái niệm

Post-pruning (cắt tỉa sau) bắt đầu bằng một cây tương đối lớn. Sau đó, ta xem xét các nhánh và loại những nhánh không cải thiện đủ chất lượng dự đoán trên tiêu chí đánh giá.

Một quy trình tổng quát:

1. Phát triển cây từ tập train với giới hạn đủ rộng.
2. Xác định các nhánh hoặc subtree có thể thay bằng một lá.
3. Đo thay đổi về lỗi hoặc tiêu chí phức tạp.
4. Cắt các nhánh không mang lại lợi ích đủ lớn.
5. Chọn cây cuối bằng validation hoặc cross-validation.

Cắt tỉa sau cho phép thuật toán trước hết phát hiện các tương tác sâu hơn, rồi mới quyết định những nhánh nào cần giữ. Đổi lại, cây ban đầu có thể tốn tài nguyên và việc đánh giá nhiều subtree cần thêm tính toán.

### 4.2. Reduced-error pruning

Reduced-error pruning là một cách post-pruning trực quan:

- Tách dữ liệu thành train và validation.
- Huấn luyện cây trên train.
- Thử thay một subtree bằng một lá dự đoán lớp phù hợp.
- Nếu validation error không tăng hoặc giảm, giữ phép cắt.
- Lặp lại theo một thứ tự xác định cho tới khi không còn phép cắt được chấp nhận.

Điểm mạnh là quyết định cắt nhánh dựa trên dữ liệu validation. Điểm yếu là có thể cần một tập validation đủ lớn và kết quả phụ thuộc vào cách chia dữ liệu. Nếu thử nhiều nhánh trên cùng validation rồi chọn theo kết quả tốt nhất, cần xem validation đó là một phần của quá trình lựa chọn; vẫn cần dữ liệu độc lập để đánh giá cuối.

### 4.3. Cost-complexity pruning

Cost-complexity pruning cân bằng lỗi/độ không thuần nhất của cây với số lượng lá.

Hàm mục tiêu thường được viết:

**Rα(T) = R(T) + α|T|**.

Trong đó:

- T là cây hiện tại.
- R(T) là tổng rủi ro hoặc impurity có trọng số của các lá theo quy ước đang dùng.
- |T| là số lá của cây.
- α ≥ 0 là tham số phạt độ phức tạp.

Nếu α = 0, khoản phạt số lá không có tác dụng và cây giữ cấu trúc trước pruning theo các giới hạn khác. Khi α tăng, cây lớn phải chứng minh được mức giảm R(T) đủ lớn để bù cho khoản phạt thêm lá.

Ý nghĩa:

- α nhỏ: ưu tiên giữ nhiều nhánh nếu chúng giảm lỗi/impurity.
- α lớn: ưu tiên cây nhỏ hơn.
- α quá lớn: cây có thể bị cắt xuống chỉ còn nút gốc, dẫn tới underfit.

Trong scikit-learn, alpha này được điều khiển bởi tham số **ccp_alpha** của DecisionTreeClassifier và DecisionTreeRegressor.

### 4.4. Ví dụ cost-complexity

Giả sử có ba cây ứng viên:

| Cây | R(T) | Số lá | Rα với α = 0,01 |
| --- | ---: | ---: | ---: |
| A | 0,30 | 2 | 0,32 |
| B | 0,22 | 5 | 0,27 |
| C | 0,18 | 10 | 0,28 |

Tính:

- A: 0,30 + 0,01 × 2 = 0,32.
- B: 0,22 + 0,01 × 5 = 0,27.
- C: 0,18 + 0,01 × 10 = 0,28.

Với alpha này, cây B có cost-complexity nhỏ nhất. C có impurity thấp nhất nhưng số lá lớn hơn khiến tổng tiêu chí cao hơn.

Đây là ví dụ minh họa với R(T) đã được chuẩn hóa theo một quy ước giả định. Giá trị R(T), alpha và ccp_alpha trong thư viện phụ thuộc tiêu chí impurity, sample weights và cách tính của estimator; không so sánh số alpha giữa các dataset như một ngưỡng phổ quát.

## 5. Weakest-link pruning và pruning path

### 5.1. Ý tưởng weakest-link

Cost-complexity pruning thường tạo một chuỗi cây con từ cây lớn. Ở mỗi bước, nó loại nhánh có mức lợi ích trên mỗi lá bị loại thấp nhất.

Với một nút t và subtree T_t bên dưới nó, effective alpha có dạng:

**α_eff(t) = [R(t) − R(T_t)] / (|leaves(T_t)| − 1)**.

Trong đó:

- R(t) là rủi ro nếu thay toàn bộ subtree bằng một lá tại nút t.
- R(T_t) là rủi ro của subtree hiện tại.
- |leaves(T_t)| là số lá của subtree.

Mẫu số là số lá được loại khi thay subtree bằng một lá. Nút có effective alpha nhỏ nhất là weakest link tại bước đó. Cắt nhánh này tạo cây con tiếp theo.

### 5.2. Pruning path

Một lần chạy cost-complexity pruning tạo ra một chuỗi các giá trị alpha và cây con tương ứng:

- Alpha nhỏ giữ nhiều nhánh.
- Alpha tăng dần làm cây nhỏ lại.
- Ở mỗi mốc alpha, một hoặc nhiều nhánh yếu nhất bị cắt.
- Cuối đường đi, cây có thể chỉ còn nút gốc.

scikit-learn cung cấp phương thức cost_complexity_pruning_path để lấy các effective alphas và impurity tương ứng. Đường đi này hữu ích để hiểu các cây con có thể có.

### 5.3. Chọn alpha bằng validation

Không chọn alpha chỉ vì nó tạo ra cây nhỏ hoặc có impurity train thấp. Cần đánh giá từng cây con trên validation hoặc bằng cross-validation.

Quy trình:

1. Xây dựng pipeline tiền xử lý và cây.
2. Xác định dải ccp_alpha hợp lý.
3. Đánh giá các giá trị bằng cùng folds.
4. Chọn alpha theo metric đã xác định.
5. Kiểm tra kích thước cây và sai số.
6. Đánh giá một lần trên test độc lập.

Pruning path được tính từ dữ liệu mà cây đã fit. Nếu dùng toàn bộ dữ liệu train để tạo alpha candidates rồi đưa chính các alpha đó vào inner CV, các inner validation folds đã góp phần tạo candidate grid. Để tránh điều này, có thể dùng một grid alpha được xác định trước, hoặc tạo pruning path riêng bên trong từng training fold bằng một quy trình tìm kiếm tùy chỉnh. Không dùng outer-test để tạo pruning path hay chọn alpha.

## 6. So sánh pre-pruning và post-pruning

| Tiêu chí | Pre-pruning | Post-pruning |
| --- | --- | --- |
| Thời điểm | Trong khi cây đang phát triển | Sau khi cây lớn đã được xây dựng |
| Cách kiểm soát | Điều kiện dừng và giới hạn chia | Cắt subtree theo validation hoặc cost-complexity |
| Tham số ví dụ | max_depth, min_samples_leaf, min_impurity_decrease | ccp_alpha |
| Tính toán | Thường tiết kiệm hơn vì cây không phát triển quá lớn | Có thêm chi phí tạo và đánh giá cây con |
| Rủi ro | Dừng sớm, bỏ mất nhánh hữu ích ở tầng sâu | Cây ban đầu có thể lớn; lựa chọn pruning cần validation |
| Khả năng diễn giải | Hạn chế kích thước ngay từ đầu | Có thể giữ cấu trúc trước khi cắt các nhánh yếu |
| Cách đánh giá | Validation/CV chọn điều kiện dừng | Validation/CV chọn mức cắt |

Không nhất thiết chỉ chọn một phương pháp. Có thể dùng pre-pruning để giới hạn cây quá lớn, sau đó dùng cost-complexity pruning để tinh chỉnh thêm. Nhưng kết hợp quá nhiều giới hạn có thể làm cây underfit; cần đánh giá bằng validation.

## 7. Chọn metric và tiêu chí pruning

### 7.1. Metric phân loại

Với DecisionTreeClassifier, có thể chọn pruning theo:

- **Accuracy:** phù hợp khi lớp tương đối cân bằng và lỗi có chi phí gần nhau.
- **Precision:** quan trọng khi false positive tốn kém.
- **Recall:** quan trọng khi false negative tốn kém.
- **F1:** cân bằng precision và recall.
- **ROC-AUC:** đánh giá khả năng xếp hạng ở nhiều ngưỡng.
- **PR-AUC / Average Precision:** hữu ích khi lớp dương hiếm.
- **Log loss hoặc Brier score:** khi xác suất dự đoán quan trọng.

Không nên chọn ccp_alpha theo impurity train rồi mặc định đó là alpha tốt nhất cho metric nghiệp vụ. Một cây có impurity train thấp hơn có thể dự đoán kém hơn trên dữ liệu mới.

### 7.2. Metric hồi quy

Với DecisionTreeRegressor, có thể dùng:

- MAE nếu muốn sai số trung bình dễ diễn giải và ít nhạy với outlier hơn RMSE.
- RMSE nếu lỗi lớn cần bị phạt mạnh.
- R² để so sánh với baseline dự đoán trung bình.
- Median absolute error nếu muốn xem trung vị sai số.

Cần xác định metric trước khi xem kết quả pruning.

### 7.3. Đánh đổi giữa metric và độ phức tạp

Hai cây có thể có metric validation gần bằng nhau nhưng kích thước khác nhau đáng kể. Nếu cây nhỏ hơn:

- Dễ kiểm tra quy tắc.
- Dễ trao đổi với chuyên gia nghiệp vụ.
- Có thể giảm latency và chi phí vận hành.
- Có thể ít nhạy với biến động dữ liệu hơn.

Nếu chênh lệch metric nhỏ hơn ngưỡng quan trọng của nghiệp vụ, có thể ưu tiên cây nhỏ hơn. Đây là lựa chọn theo trade-off, không phải quy luật rằng cây nhỏ luôn tốt hơn.

## 8. Python: pre-pruning bằng các điều kiện dừng

Ví dụ sau dùng DecisionTreeClassifier với giới hạn độ sâu và số mẫu mỗi lá. Mục tiêu là tạo một cây có cấu trúc kiểm soát được.

~~~python
from sklearn.tree import DecisionTreeClassifier

pre_pruned_tree = DecisionTreeClassifier(
    criterion="gini",
    max_depth=5,
    min_samples_split=20,
    min_samples_leaf=10,
    random_state=42,
)

pre_pruned_tree.fit(X_train, y_train)

print("Depth:", pre_pruned_tree.get_depth())
print("Leaves:", pre_pruned_tree.get_n_leaves())
~~~

Có thể so sánh với cây ít bị giới hạn:

~~~python
unrestricted_tree = DecisionTreeClassifier(
    random_state=42,
)

unrestricted_tree.fit(X_train, y_train)

print("Depth:", unrestricted_tree.get_depth())
print("Leaves:", unrestricted_tree.get_n_leaves())
~~~

Nếu cây không giới hạn sâu hơn nhiều, hãy so sánh train và validation scores. Không dùng training score làm tiêu chí duy nhất.

## 9. Python: xem cost-complexity pruning path

scikit-learn có thể tính pruning path từ một cây đã fit:

~~~python
from sklearn.tree import DecisionTreeClassifier

path_tree = DecisionTreeClassifier(
    random_state=42,
)

path_tree.fit(X_train, y_train)

path = path_tree.cost_complexity_pruning_path(
    X_train,
    y_train,
)

ccp_alphas = path.ccp_alphas
impurities = path.impurities

for alpha, impurity in zip(ccp_alphas, impurities):
    print(
        "ccp_alpha =", round(float(alpha), 6),
        "total leaf impurity =", round(float(impurity), 6),
    )
~~~

Đường đi thể hiện các mức alpha hiệu dụng và impurity của cây con tương ứng. Khi alpha tăng, số lá thường giảm.

**Lưu ý về validation:** đoạn mã trên chỉ minh họa cách đọc pruning path từ dữ liệu huấn luyện. Nếu đang dùng cross-validation để chọn alpha, không được tạo path một lần từ toàn bộ dữ liệu rồi dùng các giá trị đó cho mọi inner fold. Hãy dùng alpha grid xác định trước hoặc tính path chỉ từ training partition của từng fold.

## 10. Python: tuning pre-pruning và ccp_alpha bằng GridSearchCV

Ví dụ dưới đây so sánh các giới hạn pre-pruning và mức cost-complexity pruning trong cùng một quy trình cross-validation. Dữ liệu X là ma trận đặc trưng số, y là nhãn phân loại nhị phân để dùng ROC-AUC theo cách gọi trong mã.

~~~python
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.tree import DecisionTreeClassifier
from sklearn.model_selection import GridSearchCV, StratifiedKFold

pipeline = Pipeline(
    steps=[
        ("imputer", SimpleImputer(strategy="median")),
        ("tree", DecisionTreeClassifier(random_state=42)),
    ]
)

param_grid = {
    "tree__max_depth": [2, 3, 5, 8, None],
    "tree__min_samples_split": [2, 10, 20],
    "tree__min_samples_leaf": [1, 5, 10, 20],
    "tree__ccp_alpha": [0.0, 0.0001, 0.001, 0.01, 0.05],
}

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

search = GridSearchCV(
    estimator=pipeline,
    param_grid=param_grid,
    scoring="roc_auc",
    cv=cv,
    refit=True,
    n_jobs=-1,
)

search.fit(X_train, y_train)

print("Best params:", search.best_params_)
print("Best CV AUC:", search.best_score_)

best_tree = search.best_estimator_.named_steps["tree"]

print("Selected depth:", best_tree.get_depth())
print("Selected leaves:", best_tree.get_n_leaves())
~~~

Các giá trị ccp_alpha trong ví dụ chỉ là grid minh họa. Cần điều chỉnh dải theo quy mô impurity của dữ liệu; nếu mọi alpha đều tạo cùng một cây hoặc cây chỉ còn gốc, dải tìm kiếm chưa phù hợp.

Pipeline đảm bảo imputer được fit riêng trên train của từng fold. Cây không cần StandardScaler trong ví dụ này vì các phép chia theo ngưỡng không phụ thuộc việc đưa các cột về cùng đơn vị.

### 10.1. Đánh giá trên test độc lập

Sau khi chọn tham số bằng train/CV, đánh giá một lần trên test:

~~~python
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    roc_auc_score,
)

test_predictions = search.predict(X_test)
test_probabilities = search.predict_proba(X_test)[:, 1]

print("Test accuracy:", accuracy_score(y_test, test_predictions))
print(confusion_matrix(y_test, test_predictions))
print(classification_report(y_test, test_predictions, zero_division=0))
print("Test ROC-AUC:", roc_auc_score(y_test, test_probabilities))
~~~

Đoạn đánh giá ROC-AUC giả định bài toán nhị phân và cột xác suất thứ hai tương ứng lớp dương. Với đa lớp, cần chỉ định cách tính ROC-AUC phù hợp, chẳng hạn one-vs-rest và average.

Nếu xem test score rồi tiếp tục thay max_depth, min_samples_leaf hoặc ccp_alpha, test đã tham gia lựa chọn. Khi cần đánh giá cả quy trình tuning, dùng nested CV hoặc một external test chưa từng được xem.

## 11. Nested CV khi chọn mức pruning

Khi chọn giữa nhiều cấu hình pre-pruning và ccp_alpha, inner CV dùng để lựa chọn tham số; outer CV đánh giá quy trình đó trên dữ liệu chưa tham gia lựa chọn.

~~~python
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.tree import DecisionTreeClassifier
from sklearn.model_selection import (
    GridSearchCV,
    StratifiedKFold,
    cross_validate,
)

pipeline = Pipeline(
    steps=[
        ("imputer", SimpleImputer(strategy="median")),
        ("tree", DecisionTreeClassifier(random_state=42)),
    ]
)

param_grid = {
    "tree__max_depth": [2, 3, 5, 8, None],
    "tree__min_samples_leaf": [1, 5, 10],
    "tree__ccp_alpha": [0.0, 0.0001, 0.001, 0.01],
}

inner_cv = StratifiedKFold(
    n_splits=4,
    shuffle=True,
    random_state=7,
)

outer_cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42,
)

inner_search = GridSearchCV(
    estimator=pipeline,
    param_grid=param_grid,
    scoring="roc_auc",
    cv=inner_cv,
    refit=True,
    n_jobs=-1,
)

nested_result = cross_validate(
    estimator=inner_search,
    X=X,
    y=y,
    scoring="roc_auc",
    cv=outer_cv,
    return_estimator=True,
    n_jobs=1,
)

outer_scores = nested_result["test_score"]

print("Outer AUC:", outer_scores)
print("Mean outer AUC:", outer_scores.mean())
print("Std outer AUC:", outer_scores.std())

for fold, fitted_search in enumerate(
    nested_result["estimator"],
    start=1,
):
    selected_tree = fitted_search.best_estimator_.named_steps["tree"]
    print(
        "Fold", fold,
        "params:", fitted_search.best_params_,
        "depth:", selected_tree.get_depth(),
        "leaves:", selected_tree.get_n_leaves(),
    )
~~~

Inner CV chọn độ sâu, kích thước lá và ccp_alpha. Outer CV đánh giá quy trình lựa chọn trên outer-test. Nếu dữ liệu có nhiều bản ghi của cùng khách hàng hoặc có thứ tự thời gian, cần thay StratifiedKFold bằng splitter phù hợp ở cả hai vòng.

## 12. Những điều cần chú ý khi pruning

### 12.1. Pruning không tự sửa dữ liệu lỗi

Một cây nhỏ hơn không thể sửa:

- Nhãn sai.
- Feature chứa thông tin tương lai.
- Missing không được xử lý phù hợp.
- Dữ liệu train và inference khác schema.
- Sai lệch chọn mẫu hoặc mất cân bằng không được xem xét.

Cần kiểm tra chất lượng dữ liệu và thời điểm sẵn có trước khi kết luận pruning đã cải thiện tổng quát hóa.

### 12.2. Pruning không thay thế validation

Một cây có số lá ít hơn chưa chắc tốt hơn. Phải đo trên dữ liệu chưa dùng để fit. Nếu dữ liệu ít, dùng cross-validation và báo độ phân tán giữa folds.

### 12.3. Alpha phụ thuộc dữ liệu

ccp_alpha phụ thuộc impurity, kích thước mẫu, phân phối lớp, sample weights và estimator. Không sao chép một alpha từ dự án khác mà không tuning.

### 12.4. Cây nhỏ có thể mất phân khúc quan trọng

Một nhánh nhỏ có thể đại diện cho nhóm hiếm nhưng chi phí sai lầm cao. Nếu chỉ tối ưu accuracy tổng thể, pruning có thể loại nhánh này. Nên xem recall, precision, chi phí theo phân khúc và số mẫu của các nhóm quan trọng.

### 12.5. Pruning và class imbalance

Nếu lớp dương hiếm, impurity reduction có thể ưu tiên cải thiện lớp phổ biến. Cần chọn metric phù hợp và xem xét class_weight hoặc sample_weight khi có cơ sở. Dù sử dụng trọng số, vẫn phải đánh giá trên validation/test phản ánh phân phối triển khai.

### 12.6. Độ ổn định của cấu trúc cây

Hai folds có thể chọn cùng AUC nhưng cây có cấu trúc khác nhau. Nên xem:

- Độ sâu và số lá giữa folds.
- Các feature xuất hiện gần gốc.
- Những quy tắc chia lặp lại.
- Sự ổn định của metric theo giai đoạn.
- Các nhánh nhỏ bị cắt có đại diện cho nhóm hiếm hay không.

Cây ổn định hơn thường dễ vận hành và giải thích hơn, nhưng không có một chỉ số ổn định duy nhất phù hợp mọi bài toán.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Để cây phát triển tối đa mà không kiểm tra validation | Overfit, nhiều lá rất nhỏ | Dùng pre-pruning hoặc post-pruning |
| Đặt max_depth quá thấp | Underfit, bỏ lỡ tương tác | Tuning bằng CV |
| Chỉ dùng min_samples_split mà bỏ qua min_samples_leaf | Vẫn có thể tạo lá ít mẫu | Tuning cả kích thước lá |
| Tăng min_impurity_decrease quá mạnh | Chặn các phép chia hữu ích | Chọn ngưỡng qua validation |
| Nghĩ pre-pruning luôn tốt hơn post-pruning | Có thể dừng trước khi thấy nhánh hữu ích | So sánh các phương pháp trên cùng folds |
| Nghĩ ccp_alpha càng lớn càng tốt | Cây có thể chỉ còn nút gốc | Chọn alpha theo metric validation |
| Chọn alpha bằng impurity train thấp nhất | Không đo khả năng tổng quát hóa | Dùng CV/validation |
| Tạo pruning path từ toàn bộ dữ liệu trước inner CV | Candidate alpha đã dùng cả inner validation | Tạo path trong từng training fold hoặc dùng grid định trước |
| Chọn ccp_alpha bằng test | Test bị dùng trong lựa chọn | Inner CV và outer CV/external test |
| So sánh cây với folds khác nhau | Chênh lệch do cách chia | Dùng cùng fold assignments |
| Chỉ báo accuracy | Bỏ sót lỗi lớp hiếm | Xem precision, recall, F1, PR-AUC và chi phí |
| Cắt nhánh hiếm nhưng quan trọng | Mất khả năng phát hiện nhóm có chi phí cao | Đánh giá metric theo phân khúc |
| Coi cây ít lá là luôn dễ hiểu | Quy tắc vẫn có thể khó diễn giải | Xem đường đi, số feature và ý nghĩa nghiệp vụ |
| Dùng một ccp_alpha cho mọi dataset | Mức phạt không tương đương | Tuning lại theo dữ liệu và estimator |

## 14. Quy trình thực hành chọn pruning

1. **Xác định mục tiêu:** nhãn, lớp dương, metric và chi phí sai lầm.
2. **Chia dữ liệu:** stratified cho mẫu độc lập; group-aware hoặc time-aware khi cần.
3. **Xây cây baseline:** không giới hạn quá chặt để quan sát độ phức tạp ban đầu.
4. **Đo train và validation:** kiểm tra chênh lệch hiệu năng và kích thước cây.
5. **Thử pre-pruning:** max_depth, min_samples_split, min_samples_leaf, min_impurity_decrease và max_leaf_nodes.
6. **Thử post-pruning:** reduced-error pruning hoặc cost-complexity pruning.
7. **Khảo sát pruning path:** hiểu các cây con và dải alpha; không dùng path từ toàn bộ dữ liệu cho inner CV.
8. **Tuning bằng CV:** chọn tham số theo metric đã xác định, đặt preprocessing trong Pipeline.
9. **Dùng nested CV nếu lựa chọn nhiều cấu hình:** inner chọn, outer đánh giá.
10. **Phân tích cấu trúc:** độ sâu, số lá, số mẫu mỗi lá, feature ở các nút quan trọng.
11. **Kiểm tra phân khúc:** đặc biệt là lớp hiếm và nhóm có chi phí sai lầm cao.
12. **Đánh giá test độc lập:** chỉ dùng sau khi đã chốt quy trình.
13. **Chọn trade-off:** cân bằng metric, kích thước cây, độ ổn định và chi phí vận hành.
14. **Lưu artifact:** preprocessing, cây, tham số pruning, schema và phiên bản dữ liệu.

## 15. Bài tập tự luyện

### Bài 1 — Nhận diện pre-pruning và post-pruning

Phân loại các thao tác sau:

1. Đặt max_depth=4 trước khi fit cây.
2. Tăng min_samples_leaf để không tạo lá có ít hơn 15 mẫu.
3. Fit cây lớn rồi cắt một nhánh nếu validation error giảm.
4. Chọn ccp_alpha bằng cross-validation.

Giải thích thao tác nào là pre-pruning, thao tác nào là post-pruning.

### Bài 2 — Tính cost-complexity

Ba cây có:

| Cây | R(T) | Số lá |
| --- | ---: | ---: |
| A | 0,25 | 2 |
| B | 0,18 | 4 |
| C | 0,14 | 8 |

Dùng **Rα(T) = R(T) + α|T|** với alpha = 0,02:

1. Tính Rα của từng cây.
2. Chọn cây có cost-complexity nhỏ nhất.
3. Vì sao cây C có R(T) thấp nhất nhưng chưa chắc được chọn?

### Bài 3 — Diễn giải tham số

Một cây có max_depth=12, min_samples_leaf=1 và train accuracy=0,99, validation accuracy=0,76.

1. Dấu hiệu nào cho thấy cây có thể overfit?
2. Đề xuất hai tham số pre-pruning cần thử.
3. Vì sao không thể chỉ giảm max_depth theo cảm tính?

### Bài 4 — Chọn ccp_alpha

Một nhóm thử các giá trị alpha và nhận kết quả:

| ccp_alpha | Validation AUC | Số lá |
| ---: | ---: | ---: |
| 0 | 0,88 | 120 |
| 0,001 | 0,89 | 45 |
| 0,01 | 0,885 | 12 |
| 0,1 | 0,76 | 1 |

1. Giá trị nào có AUC validation cao nhất?
2. Nếu cần cây gọn và AUC không giảm đáng kể, có thể cân nhắc giá trị nào?
3. Vì sao không nên chọn alpha=0,1 chỉ vì cây nhỏ nhất?

### Bài 5 — Phát hiện leakage

Một nhóm fit cây trên toàn bộ dữ liệu, tính cost_complexity_pruning_path, lấy tất cả ccp_alphas rồi mới chạy GridSearchCV trên cùng dữ liệu.

1. Vì sao cách tạo alpha candidates này có thể làm rò rỉ thông tin giữa inner train và validation?
2. Nêu hai cách sửa.
3. Outer CV có vai trò gì?

### Bài 6 — Lớp hiếm và pruning

Một cây dự đoán gian lận có một nhánh nhỏ chỉ chứa 12 giao dịch nhưng recall của lớp gian lận trong nhánh này rất cao. Sau pruning, nhánh bị loại và recall tổng thể giảm.

1. Vì sao nhánh nhỏ vẫn có thể hữu ích?
2. Accuracy tổng thể có thể che giấu điều gì?
3. Cần báo những metric và phân tích nào trước khi quyết định giữ hoặc bỏ nhánh?

### Bài 7 — Chọn chiến lược pruning

Một tập dữ liệu có 100.000 mẫu, nhiều feature nhiễu và yêu cầu mô hình dễ giải thích.

1. Pre-pruning có ưu điểm thực tế nào?
2. Post-pruning có thể bổ sung giá trị gì?
3. Đề xuất cách so sánh hai chiến lược công bằng.

---

## 16. Đáp án tự đối chiếu

**Bài 1.**

1. max_depth=4: **pre-pruning**, vì giới hạn cây trong lúc phát triển.
2. min_samples_leaf=15: **pre-pruning**, vì từ chối phép chia tạo lá quá nhỏ.
3. Fit cây lớn rồi cắt theo validation: **post-pruning**, cụ thể là reduced-error pruning.
4. Chọn ccp_alpha bằng CV: **post-pruning**, vì alpha điều khiển cost-complexity pruning sau khi cây được phát triển.

**Bài 2.**

Với alpha = 0,02:

- A: 0,25 + 0,02 × 2 = **0,29**.
- B: 0,18 + 0,02 × 4 = **0,26**.
- C: 0,14 + 0,02 × 8 = **0,30**.

Cây B có cost-complexity nhỏ nhất. C có impurity thấp nhất nhưng phải trả khoản phạt lớn hơn vì có nhiều lá.

**Bài 3.**

1. Train accuracy 0,99 cao hơn nhiều validation accuracy 0,76; cây sâu và lá đơn mẫu là dấu hiệu có thể ghi nhớ nhiễu.
2. Thử tăng min_samples_leaf và giảm max_depth; có thể thử min_samples_split hoặc ccp_alpha.
3. Cần dùng validation/CV để tìm mức phù hợp. Giảm quá sâu có thể tạo underfit và không dựa trên bằng chứng.

**Bài 4.**

1. ccp_alpha = **0,001** có AUC validation cao nhất: 0,89.
2. ccp_alpha = **0,01** có thể được cân nhắc nếu AUC 0,885 chấp nhận được theo ngưỡng nghiệp vụ và cây gọn hơn đáng kể (12 lá thay vì 45).
3. Alpha = 0,1 chỉ còn một lá và AUC giảm mạnh xuống 0,76, cho thấy cây quá đơn giản và mất khả năng phân biệt.

**Bài 5.**

1. Pruning path được tính từ toàn bộ dữ liệu, bao gồm các mẫu sẽ trở thành inner validation. Nhãn của các mẫu này đã góp phần tạo ra candidate alpha grid.
2. Dùng một grid ccp_alpha xác định trước, hoặc tính pruning path riêng chỉ từ inner-training fold trong một quy trình tìm kiếm tùy chỉnh.
3. Outer CV đánh giá quy trình lựa chọn alpha trên dữ liệu không tham gia tạo candidates hay chọn tham số. Nó giúp ước lượng khả năng tổng quát hóa của toàn bộ quy trình.

**Bài 6.**

1. Nhánh có thể đại diện cho một phân khúc nhỏ nhưng có tín hiệu quan trọng; số mẫu ít không đồng nghĩa không có giá trị.
2. Accuracy có thể bị lớp phổ biến chi phối và che giấu việc bỏ sót phần lớn giao dịch gian lận.
3. Xem recall, precision, F1, PR-AUC, confusion matrix, số mẫu và chi phí theo phân khúc; đánh giá ổn định trên nhiều folds/giai đoạn trước khi quyết định.

**Bài 7.**

1. Pre-pruning giảm kích thước cây ngay khi xây dựng, tiết kiệm thời gian và bộ nhớ; phù hợp khi có nhiều feature nhiễu.
2. Post-pruning cho phép phát triển cấu trúc trước rồi loại nhánh yếu, có thể giữ tương tác sâu hữu ích mà điều kiện dừng sớm bỏ qua.
3. Dùng cùng outer folds, cùng metric, cùng preprocessing và ngân sách tuning. Tuning điều kiện pre-pruning trong inner CV; tuning ccp_alpha trong inner CV; đánh giá cả hai trên outer folds hoặc external test chưa tham gia lựa chọn. Báo thêm độ sâu, số lá, độ ổn định và thời gian.

## 17. Ghi nhớ

- **Pre-pruning** dừng phát triển cây bằng các điều kiện như max_depth, min_samples_split, min_samples_leaf và min_impurity_decrease.
- **Post-pruning** phát triển cây trước rồi cắt các nhánh không mang lại lợi ích đủ lớn.
- **Cost-complexity pruning** tối thiểu hóa R(T) + α|T|, cân bằng impurity/lỗi với số lá.
- **ccp_alpha** càng lớn thường làm cây nhỏ hơn; giá trị quá lớn có thể khiến cây underfit.
- **Weakest-link pruning** lần lượt cắt subtree có effective alpha nhỏ nhất để tạo pruning path.
- Chọn tham số bằng validation hoặc cross-validation; không dùng test để tuning.
- Không tạo candidate alpha từ toàn bộ dữ liệu trước inner CV; cần tránh để inner validation tham gia pruning path.
- Đánh giá cả metric, độ sâu, số lá, độ ổn định, nhóm hiếm và chi phí vận hành.
- Cây nhỏ hơn không tự động tốt hơn; lựa chọn cuối phụ thuộc trade-off giữa khả năng tổng quát hóa và yêu cầu nghiệp vụ.

Pruning giúp cây quyết định giữ lại các quy tắc có giá trị dự đoán và loại bớt nhánh dễ ghi nhớ nhiễu. Hãy xem **pre-pruning là cách giới hạn cây trong lúc phát triển**, còn **post-pruning là cách đánh giá và cắt cây sau khi đã có cấu trúc**, rồi chọn mức phức tạp bằng quy trình validation không rò rỉ thông tin.
