# Phân biệt tương quan, trùng lặp thông tin và quan hệ nhân quả

## Vì sao ba khái niệm này dễ bị nhầm?

Trong **AI_MACHINE_LEARNING**, chúng ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh các mô hình học máy cổ điển; sau đó phân tích sai số và khả năng khái quát hóa. Ở giai đoạn khám phá dữ liệu (*exploratory data analysis*, EDA), một trong những câu hỏi đầu tiên thường là: **hai biến thay đổi cùng nhau vì lý do gì?**

Giả sử dữ liệu cho thấy khách hàng dùng ứng dụng lâu hơn thường chi tiêu nhiều hơn. Ta có thể thấy **tương quan dương**. Nếu hai cột `total_spend` và `spend_30d` gần như chứa cùng thông tin, chúng có thể **trùng lặp thông tin**. Nhưng từ hai quan sát trên, chưa thể kết luận tăng thời gian dùng ứng dụng **gây ra** tăng chi tiêu.

Ba ý tưởng có liên quan nhưng trả lời ba câu hỏi khác nhau:

- **Tương quan / liên hệ thống kê (association):** hai biến có xu hướng biến thiên cùng nhau hoặc có phân phối phụ thuộc không?
- **Trùng lặp thông tin (redundancy):** một biến hoặc một nhóm biến có cung cấp thông tin gần giống những biến khác, khiến chúng không đóng góp nhiều thông tin mới cho mục tiêu đang xét không?
- **Quan hệ nhân quả (causality):** nếu chủ động thay đổi một yếu tố trong điều kiện xác định, kết quả có thay đổi vì sự can thiệp ấy không?

Nếu đồng nhất ba khái niệm, nhóm có thể xóa nhầm đặc trưng hữu ích, diễn giải sai mô hình hoặc đưa ra quyết định can thiệp không có cơ sở. Bài này cung cấp cách phân tích từng khái niệm và kết nối chúng với quy trình EDA, xây dựng đặc trưng và đánh giá mô hình.

**Sau bài học, bạn có thể:**

1. Chọn thước đo liên hệ phù hợp với kiểu dữ liệu và hình dạng quan hệ.
2. Phân biệt tương quan cao với trùng lặp hoàn toàn, đa cộng tuyến và thông tin bổ sung.
3. Giải thích vì sao tương quan không đủ chứng minh nhân quả.
4. Nhận diện biến gây nhiễu, biến trung gian, collider, nhân quả ngược và nghịch lý Simpson.
5. Xây dựng giả thuyết nhân quả bằng hiểu biết nghiệp vụ và sơ đồ DAG trước khi chọn cách điều chỉnh.
6. Viết quy trình EDA có thể tái lập, dùng Python kiểm tra liên hệ và mức độ dư thừa mà không diễn giải quá mức kết quả.

## 1. Phân biệt ba câu hỏi

| Khái niệm | Câu hỏi chính | Bằng chứng thường dùng | Điều chưa thể kết luận |
|---|---|---|---|
| **Tương quan / liên hệ** | X và Y có liên hệ trong dữ liệu quan sát không? | Scatter plot, bảng chéo, Pearson, Spearman, mutual information | X làm Y thay đổi |
| **Trùng lặp thông tin** | X có cung cấp thông tin mới ngoài Z cho mục tiêu không? | Kiểm tra cột trùng, phụ thuộc tuyến tính, VIF, mutual information có điều kiện, so sánh mô hình | X vô dụng trong mọi bài toán |
| **Nhân quả** | Can thiệp lên X có làm phân phối Y thay đổi không? | Thí nghiệm ngẫu nhiên, thiết kế nhân quả, DAG và giả định nhận dạng | Một hệ số hồi quy hay tương quan tự nó chứng minh nhân quả |

### 1.1. Tương quan là thuộc tính của phân phối quan sát

Tương quan thường mô tả mức độ hai biến thay đổi cùng nhau. Với hai biến số, hệ số Pearson đo **liên hệ tuyến tính**; Spearman đo liên hệ đơn điệu dựa trên thứ hạng. Tương quan có thể dương, âm hoặc gần 0.

Ví dụ:

- Số giờ học và điểm kiểm tra có thể tương quan dương.
- Tuổi thiết bị và thời gian hoạt động không lỗi có thể tương quan âm.
- Số áo cầu thủ và doanh thu bán vé có thể gần như không có tương quan tuyến tính.

Tương quan phụ thuộc vào quần thể, khoảng thời gian, cách chọn mẫu, cách đo và những biến được quan sát. Một giá trị tính từ tập dữ liệu chỉ mô tả **mẫu đang có** với mức bất định nhất định.

### 1.2. Trùng lặp thông tin là khái niệm phụ thuộc mục tiêu

Hai cột có thể giống nhau hoặc mang thông tin rất gần nhau:

- `price_vnd` và `price_thousand_vnd` là hai cách biểu diễn cùng đại lượng, khác đơn vị.
- `birth_year` và `age_at_2026` có thể suy ra gần như hoàn toàn từ nhau nếu quy ước thời điểm rõ.
- `monthly_total` và tổng của 12 cột doanh thu tháng có thể chứa cùng thông tin.
- `latitude` và `longitude` không trùng nhau chỉ vì cả hai cùng mô tả vị trí.

Trùng lặp không chỉ là tương quan cao. Hai biến có thể tương quan không quá cao nhưng vẫn mang thông tin bổ sung ít cho **một mục tiêu cụ thể**. Ngược lại, hai biến tương quan cao vẫn có thể cung cấp các chi tiết khác nhau hữu ích trong nhóm nhỏ hoặc điều kiện đặc biệt.

### 1.3. Nhân quả là câu hỏi về can thiệp

Để nói “X gây ra Y”, ta cần xác định một can thiệp có ý nghĩa: **nếu cùng một đối tượng hoặc một quần thể tương đương được đặt vào điều kiện X=x thay vì X=x' thì kết quả Y sẽ thay đổi thế nào?**

Đây là câu hỏi phản thực (*counterfactual*) hoặc can thiệp (*intervention*), khác với câu hỏi “trong dữ liệu, những người có X cao có Y cao hơn không?”.

Một ví dụ dễ thấy: mùa hè có thể làm cả lượng kem bán ra và số ca say nắng tăng. Kem và say nắng tương quan dương, nhưng giảm bán kem không phải biện pháp ngăn say nắng. Nhiệt độ và hoạt động ngoài trời là những yếu tố có thể ảnh hưởng tới cả hai.

## 2. Đo lường tương quan đúng cách

Không có một hệ số duy nhất phù hợp cho mọi kiểu dữ liệu. Trước khi tính, cần xem kiểu biến, phân phối, ngoại lệ, dữ liệu thiếu, cách lấy mẫu và câu hỏi phân tích.

### 2.1. Hai biến số: Pearson

Hệ số tương quan Pearson giữa X và Y:

\[
r_{XY}=
\frac{\sum_{i=1}^{n}(x_i-\bar x)(y_i-\bar y)}
{\sqrt{\sum_i(x_i-\bar x)^2\sum_i(y_i-\bar y)^2}}.
\]

Giá trị \(r\in[-1,1]\):

- \(r>0\): liên hệ tuyến tính dương.
- \(r<0\): liên hệ tuyến tính âm.
- \(r\approx0\): không có bằng chứng về **liên hệ tuyến tính mạnh** trong mẫu.

Pearson nhạy với ngoại lệ và có thể bỏ sót quan hệ phi tuyến. Ví dụ \(Y=X^2\) với X phân bố đối xứng quanh 0 có thể có Pearson gần 0 dù Y phụ thuộc xác định vào X.

**Không diễn giải \(r=0\) là độc lập.** Độc lập kéo theo hiệp phương sai bằng 0 khi các moment cần thiết tồn tại, nhưng chiều ngược lại chỉ đúng trong những họ phân phối đặc biệt, chẳng hạn phân phối chuẩn hai chiều.

### 2.2. Quan hệ đơn điệu: Spearman và Kendall

Spearman tính Pearson trên **thứ hạng** của các quan sát:

\[
\rho_s=\operatorname{Corr}(\operatorname{rank}(X),
\operatorname{rank}(Y)).
\]

Nó hữu ích khi quan hệ tăng/giảm đơn điệu nhưng không nhất thiết tuyến tính, hoặc dữ liệu có thứ tự. Kendall \(\tau\) dựa trên tỷ lệ cặp quan sát đồng thuận và nghịch thuận, thường có diễn giải trực quan theo thứ tự cặp.

Spearman/Kendall giảm nhạy với độ lớn ngoại lệ so với Pearson, nhưng vẫn có thể chịu ảnh hưởng của cách xử lý giá trị đồng hạng, mẫu nhỏ và chọn mẫu. Chúng **không tự giải quyết** biến gây nhiễu hoặc quan hệ nhân quả.

### 2.3. Kiểu dữ liệu phân loại

| Kiểu biến | Cách xem xét liên hệ | Lưu ý |
|---|---|---|
| Hai biến nhị phân | Bảng 2×2, odds ratio, phi coefficient | Kiểm tra số lượng trong từng ô |
| Hai biến danh nghĩa | Chi-square, Cramér's V | Cần xem tần suất kỳ vọng và cỡ mẫu |
| Hai biến thứ bậc | Spearman, Kendall, bảng chéo có thứ tự | Không mặc định khoảng cách giữa các mức bằng nhau |
| Một biến số, một biến nhị phân | So sánh phân phối, point-biserial, hồi quy | Xem hình dạng và phương sai theo nhóm |
| Nhiều kiểu biến | Mô hình hồi quy, mutual information, phương pháp hỗn hợp | Cần diễn giải theo cách mã hóa và mục tiêu |

**Chi-square** kiểm tra giả thuyết độc lập giữa hai biến phân loại. Khi có liên hệ, Cramér's V thường dùng để mô tả cường độ:

\[
V=\sqrt{\frac{\chi^2}{n\min(k-1,r-1)}},
\]

trong đó \(k,r\) là số hàng/cột của bảng chéo. V thường nằm trong [0,1]. Với bảng nhỏ hoặc ô có tần suất kỳ vọng thấp, cần cân nhắc kiểm định chính xác hoặc phương pháp phù hợp thay vì chỉ dựa vào xấp xỉ chi-square.

### 2.4. Mutual information: liên hệ tổng quát hơn tuyến tính

Mutual information (MI) giữa X và Y:

\[
I(X;Y)=
\sum_{x,y}p(x,y)\log\frac{p(x,y)}{p(x)p(y)}.
\]

MI bằng 0 khi X và Y độc lập (với định nghĩa phân phối phù hợp), và lớn hơn khi biết X giúp giảm bất định về Y. Khác Pearson, MI có thể phát hiện phụ thuộc phi tuyến và không có dấu dương/âm.

Với biến liên tục, ước lượng MI cần lựa chọn phương pháp, số láng giềng hoặc phân hoạch; kết quả phụ thuộc cỡ mẫu và tham số. Không so sánh trực tiếp MI thô giữa các bài toán có cách ước lượng hoặc số mức biến khác nhau mà không chuẩn hóa và kiểm tra độ ổn định.

### 2.5. Biểu đồ phải đi trước hệ số

Trước khi kết luận từ một con số, hãy xem:

- **Scatter plot:** dạng tuyến tính, cong, cụm, ngưỡng, ngoại lệ.
- **Box/violin plot theo nhóm:** phân phối biến số giữa các mức phân loại.
- **Heatmap bảng chéo:** nhóm nào tạo ra liên hệ.
- **Pair plot:** các cặp biến số có cấu trúc bất thường.
- **Theo thời gian:** xu hướng chung có thể tạo tương quan giả giữa hai chuỗi cùng tăng.

Một hệ số duy nhất có thể che giấu các nhóm con với quan hệ trái ngược nhau.

## 3. Trùng lặp thông tin, đa cộng tuyến và chọn đặc trưng

### 3.1. Các mức trùng lặp

| Hiện tượng | Ví dụ | Cách kiểm tra |
|---|---|---|
| Trùng hoàn toàn | Hai cột giống nhau từng dòng | So sánh giá trị và kiểu dữ liệu |
| Trùng do biến đổi đơn vị | Mét và centimet | Kiểm tra quan hệ biến đổi xác định |
| Trùng do công thức | Tổng tiền và số lượng × đơn giá | Kiểm tra quy tắc tạo cột |
| Tương quan tuyến tính mạnh | Diện tích nhà và số phòng | Ma trận tương quan, VIF |
| Trùng thông tin có điều kiện | X ít thêm thông tin về Y khi đã biết Z | So sánh mô hình/MI có điều kiện |
| Trùng lặp bản ghi | Một quan sát bị nhập hai lần | Khóa sự kiện, khóa nguồn, đối soát |

Đặc biệt, **trùng lặp bản ghi** và **trùng lặp thông tin giữa đặc trưng** là hai việc khác nhau. Một tập có thể không có hàng trùng nhưng chứa nhiều cột gần như suy ra từ nhau; ngược lại, một bản ghi bị lặp không nhất thiết làm hai cột trở nên trùng.

### 3.2. Đa cộng tuyến trong hồi quy

Với mô hình tuyến tính:

\[
Y=\beta_0+\beta_1X_1+\cdots+\beta_pX_p+\epsilon,
\]

nếu một biến giải thích gần như là tổ hợp tuyến tính của các biến khác, hệ số có thể không ổn định: sai số chuẩn tăng, dấu/độ lớn hệ số nhạy với dữ liệu, khó diễn giải đóng góp riêng của từng biến.

**Variance inflation factor (VIF)** cho biến \(X_j\):

\[
\operatorname{VIF}_j=\frac{1}{1-R_j^2},
\]

trong đó \(R_j^2\) là hệ số xác định khi hồi quy \(X_j\) theo tất cả các biến giải thích còn lại. VIF cao gợi ý biến đó có thể được giải thích tuyến tính mạnh bởi các biến khác. Quy tắc như VIF > 5 hoặc > 10 đôi khi được dùng làm tín hiệu kiểm tra, **không phải ngưỡng loại bỏ bắt buộc**.

Đa cộng tuyến không đồng nghĩa mô hình dự đoán chắc chắn kém. Nó đặc biệt gây khó cho việc ước lượng/diễn giải hệ số riêng; một số mô hình dự đoán vẫn có thể hoạt động tốt. Regularization như Ridge có thể ổn định hệ số, nhưng không biến một diễn giải nhân quả chưa có cơ sở thành kết luận đúng.

### 3.3. Tương quan cao có nên xóa một biến?

Không có quy tắc “tương quan trên 0,9 thì xóa một cột”. Cần hỏi:

1. Hai biến có cùng ý nghĩa nghiệp vụ và cùng thời điểm đo không?
2. Biến nào chính xác, ổn định, ít thiếu, ít tốn kém và sẵn có khi triển khai?
3. Có nhóm con hoặc tình huống mà hai biến cung cấp thông tin khác nhau không?
4. Mục tiêu là **dự đoán**, **giải thích**, **ước lượng tác động** hay **kiểm soát nhiễu**?
5. Xóa một biến có làm thay đổi định nghĩa mục tiêu hoặc gây rò rỉ không?

Với cây quyết định hoặc mô hình dựa trên phân chia, tương quan cao giữa hai đặc trưng không nhất thiết làm hệ số bất ổn như hồi quy tuyến tính, nhưng có thể làm **độ quan trọng đặc trưng** bị chia sẻ/dao động giữa các biến thay thế. Với mô hình tuyến tính, đa cộng tuyến ảnh hưởng trực tiếp hơn tới khả năng diễn giải hệ số.

### 3.4. Thông tin dư thừa phụ thuộc vào mục tiêu

Một đặc trưng có thể tương quan rất cao với đặc trưng khác nhưng vẫn có ích vì:

- Nó được đo sớm hơn, sẵn có hơn hoặc đáng tin cậy hơn.
- Nó có ít giá trị thiếu hơn.
- Nó cung cấp thông tin ở một nhóm nhỏ mà đặc trưng kia đo kém.
- Nó phản ánh một cơ chế khác có ích khi phân phối dữ liệu thay đổi.

Ngược lại, một biến có tương quan thấp với từng biến riêng lẻ vẫn có thể mang thông tin mạnh về mục tiêu khi kết hợp nhiều biến. Vì vậy, phân tích dư thừa không chỉ là lọc cặp tương quan; cần xem **thông tin có điều kiện đối với mục tiêu và các biến còn lại**.

## 4. Vì sao tương quan không chứng minh nhân quả?

Một mối liên hệ quan sát có thể xuất hiện bởi nhiều cấu trúc khác nhau:

1. X thực sự ảnh hưởng Y.
2. Y ảnh hưởng ngược lại X.
3. Một biến thứ ba Z ảnh hưởng cả X và Y.
4. X và Y cùng phản ứng với xu hướng thời gian hoặc mùa vụ.
5. Cách chọn mẫu hoặc điều kiện lọc tạo ra một liên hệ không tồn tại trong quần thể.
6. Sai số đo hoặc cách tạo biến tạo ra tương quan cơ học.

### 4.1. Biến gây nhiễu (confounder)

Một biến Z là **confounder** khi nó là nguyên nhân chung (theo sơ đồ nhân quả) của X và Y, khiến liên hệ X–Y bị trộn với ảnh hưởng của Z.

Ví dụ: nhiệt độ cao làm tăng nhu cầu mua kem và cũng làm tăng nguy cơ say nắng:

```mermaid
flowchart LR
    T["Nhiệt độ"] --> I["Lượng kem bán"]
    T --> S["Ca say nắng"]
```

Quan sát có thể cho thấy kem bán nhiều đi cùng nhiều ca say nắng. Nhưng nếu muốn ước lượng ảnh hưởng của việc ăn kem tới say nắng, cần xử lý **nhiệt độ** và các yếu tố liên quan khác. Tương quan thô không phân biệt được đường liên hệ trực tiếp và đường qua nguyên nhân chung.

### 4.2. Nhân quả ngược (reverse causality)

Nếu ta thấy khách hàng được chăm sóc nhiều có tỷ lệ rời bỏ cao, không thể kết luận chăm sóc làm khách rời bỏ. Có thể đội chăm sóc chủ động liên hệ **những khách đã có dấu hiệu sắp rời bỏ**. Khi đó trạng thái rời bỏ dự kiến ảnh hưởng quyết định chăm sóc, hoặc có nguyên nhân chung ảnh hưởng cả hai.

Phải xác định **thứ tự thời gian và cơ chế quyết định**. Xảy ra trước không tự động chứng minh gây ra, nhưng một nguyên nhân không thể tác động tới sự kiện đã xảy ra trước nó theo cách nhân quả thông thường.

### 4.3. Biến trung gian (mediator)

Biến trung gian nằm trên đường tác động từ X đến Y:

```mermaid
flowchart LR
    X["Đào tạo"] --> M["Kỹ năng"]
    M --> Y["Hiệu suất"]
    X --> Y
```

Nếu mục tiêu là **tổng tác động** của đào tạo lên hiệu suất, điều chỉnh kỹ năng có thể loại bỏ một phần đường tác động cần đo. Nếu mục tiêu là tác động trực tiếp không qua kỹ năng, việc điều chỉnh có thể phù hợp nhưng cần định nghĩa rõ đại lượng nhân quả.

Do đó, “thêm tất cả biến liên quan vào hồi quy” không phải quy tắc an toàn. Một biến dự đoán tốt có thể là mediator, hậu quả của X hoặc hậu quả của Y; điều chỉnh sai có thể làm sai câu hỏi.

### 4.4. Collider và thiên lệch do chọn mẫu

Một **collider** là biến nhận mũi tên từ hai biến khác:

```mermaid
flowchart LR
    X["Năng lực"] --> S["Được tuyển chọn"]
    U["Quan hệ / cơ hội"] --> S
```

Nếu chỉ phân tích những người **đã được tuyển chọn** (điều kiện hóa S), X và U có thể trở nên liên hệ trong nhóm này dù ban đầu độc lập. Đây là một dạng thiên lệch chọn mẫu.

Một ví dụ trực quan: trong nhóm người đã vào được một chương trình tuyển chọn, người có năng lực thấp hơn có thể cần lợi thế về cơ hội/quan hệ lớn hơn để được nhận. Điều đó có thể tạo ra tương quan âm giữa năng lực và lợi thế trong nhóm được nhận, dù không có quan hệ âm như vậy trong toàn bộ nhóm ứng viên.

**Đừng điều chỉnh mọi biến có sẵn.** Điều kiện hóa một collider hoặc biến hậu quả của hai yếu tố có thể tạo ra đường liên hệ không mong muốn.

### 4.5. Xu hướng chung và biến thời gian

Hai chuỗi đều tăng theo thời gian có thể tương quan cao dù không tác động lẫn nhau. Ví dụ, số người dùng Internet và doanh thu của một ngành có thể cùng tăng do quy mô nền kinh tế, dân số, lạm phát hoặc xu hướng công nghệ.

Với dữ liệu chuỗi thời gian, cần kiểm tra:

- Xu hướng (*trend*) và mùa vụ (*seasonality*).
- Tính dừng và tự tương quan.
- Độ trễ hợp lý của biến.
- Thay đổi chế độ, sự kiện can thiệp và biến ngoại sinh.

Một hệ số Pearson cao giữa hai chuỗi có xu hướng không đủ để kết luận quan hệ nhân quả; đôi khi còn là **spurious correlation** do xu hướng chung.

## 5. Sơ đồ nhân quả (DAG) giúp đặt câu hỏi đúng

### 5.1. DAG là gì?

**Directed acyclic graph (DAG)** là đồ thị có hướng không chứa chu trình có hướng. Trong mô hình nhân quả, mỗi nút biểu diễn biến; mũi tên thể hiện giả thuyết tác động trực tiếp theo cấu trúc được giả định.

Ví dụ, ta muốn đo tác động của chương trình khuyến mãi X tới doanh thu Y. Khả năng nhận khuyến mãi có thể phụ thuộc lịch sử mua hàng Z; lịch sử mua hàng cũng dự báo doanh thu:

```mermaid
flowchart LR
    H["Lịch sử mua hàng (Z)"] --> P["Nhận khuyến mãi (X)"]
    H --> Y["Doanh thu kỳ sau (Y)"]
    P --> Y
```

Z là nguyên nhân chung của X và Y. Nếu bỏ qua Z, chênh lệch doanh thu giữa nhóm nhận và không nhận khuyến mãi có thể trộn lẫn hiệu quả khuyến mãi với khác biệt sẵn có giữa khách hàng.

DAG không được tự sinh ra chỉ bằng cách chạy tương quan. Nó là **mô hình giả thuyết về cơ chế** cần dựa vào kiến thức miền, quy trình thu thập dữ liệu và giả định được công bố.

### 5.2. Backdoor path và điều chỉnh confounder

Một đường từ X tới Y có mũi tên đi vào X được gọi là đường *backdoor*. Trong ví dụ trên:

\[
X\leftarrow Z\rightarrow Y.
\]

Đường này tạo liên hệ không nhân quả giữa X và Y. Nếu Z đo được đầy đủ, không phải collider hay hậu quả của X, và các giả định khác phù hợp, điều kiện hóa Z có thể chặn đường backdoor.

Một tập biến điều chỉnh hợp lệ phải được chọn dựa trên **cấu trúc nhân quả**, không chỉ dựa vào biến nào tương quan mạnh nhất với X hoặc Y. Có thể có nhiều tập điều chỉnh hợp lệ; cũng có trường hợp không có tập biến quan sát nào đủ để nhận dạng tác động.

### 5.3. Ước lượng tác động nhân quả cần đại lượng rõ ràng

Trong khung kết quả tiềm năng (*potential outcomes*), mỗi đơn vị có:

- \(Y(1)\): kết quả nếu được nhận can thiệp.
- \(Y(0)\): kết quả nếu không nhận can thiệp.

Tác động trung bình của can thiệp (ATE):

\[
\operatorname{ATE}=\mathbb E[Y(1)-Y(0)].
\]

Ta không thể quan sát đồng thời cả \(Y(1)\) và \(Y(0)\) của cùng một đơn vị trong cùng tình huống. Đây là **bài toán phản thực cơ bản**. Thiết kế nghiên cứu và giả định nhận dạng giúp ước lượng đại lượng này từ dữ liệu quan sát hoặc thí nghiệm.

Trong dữ liệu quan sát, một chiến lược thường dùng là điều chỉnh theo confounder đo được, nhưng cần các giả định như:

- **Consistency:** kết quả quan sát tương ứng với kết quả tiềm năng của can thiệp thực tế đã nhận, với can thiệp được định nghĩa đủ rõ.
- **Conditional exchangeability:** sau khi điều kiện hóa tập confounder đã đo, việc nhận can thiệp độc lập với kết quả tiềm năng.
- **Positivity:** ở mọi nhóm confounder liên quan, có xác suất dương để nhận từng mức can thiệp cần so sánh.
- Không có sai lệch nghiêm trọng do đo lường, chọn mẫu hoặc can thiệp không nhất quán; mô hình và thiết kế phải phù hợp.

Nếu giả định không hợp lý, hồi quy có nhiều biến vẫn không tự biến dữ liệu quan sát thành bằng chứng nhân quả.

## 6. Nghịch lý Simpson: liên hệ tổng thể có thể ngược từng nhóm

Nghịch lý Simpson xảy ra khi xu hướng trong từng nhóm con khác với xu hướng sau khi gộp nhóm, thường vì tỷ trọng các nhóm khác nhau.

Giả sử một chương trình B có tỷ lệ thành công thấp hơn A **trong cả nhóm dễ và nhóm khó**, nhưng B được áp dụng nhiều hơn ở nhóm dễ. Dữ liệu minh họa:

| Mức độ | Phương án | Thành công | Tổng | Tỷ lệ thành công |
|---|---|---:|---:|---:|
| Dễ | A | 81 | 87 | 93,1% |
| Dễ | B | 234 | 270 | 86,7% |
| Khó | A | 192 | 263 | 73,0% |
| Khó | B | 55 | 80 | 68,8% |
| **Gộp** | **A** | **273** | **350** | **78,0%** |
| **Gộp** | **B** | **289** | **350** | **82,6%** |

Trong **từng mức độ**, A có tỷ lệ cao hơn B. Nhưng sau khi gộp, B có tỷ lệ cao hơn vì nhóm B có tỷ trọng trường hợp dễ lớn hơn nhiều:

- A: 87/350 trường hợp dễ (24,9%).
- B: 270/350 trường hợp dễ (77,1%).

**Không nên kết luận B tốt hơn chỉ từ tỷ lệ gộp.** Cũng không thể chỉ nhìn bảng phân tầng rồi tuyên bố A có tác động nhân quả tốt hơn. Ta cần biết cách phân bổ phương án, tiêu chí mức độ khó được đo trước hay sau can thiệp, và các yếu tố gây nhiễu còn lại. Phân tầng theo biến không phù hợp (chẳng hạn mediator hoặc collider) có thể tạo thêm thiên lệch.

Nghịch lý Simpson nhắc ta phải trình bày **phân phối nhóm**, tỷ lệ theo nhóm và đại lượng tổng hợp. Một con số gộp có thể che giấu cấu trúc quan trọng.

## 7. Khi nào có thể nói về nhân quả?

Không có một phương pháp duy nhất áp dụng cho mọi bối cảnh. Cần bắt đầu bằng câu hỏi can thiệp, đơn vị phân tích, thời điểm, nhóm so sánh và các giả định.

### 7.1. Thử nghiệm ngẫu nhiên có đối chứng (RCT/A/B test)

Nếu có thể phân bổ ngẫu nhiên can thiệp X:

1. Xác định trước đơn vị ngẫu nhiên hóa (người dùng, hộ gia đình, cửa hàng, cụm).
2. Phân bổ vào nhóm can thiệp/đối chứng theo quy tắc ngẫu nhiên.
3. Định nghĩa kết quả, khoảng theo dõi và cách xử lý không tuân thủ/mất dữ liệu.
4. So sánh theo nguyên tắc *intention-to-treat* nếu mục tiêu là tác động của việc được phân bổ.
5. Báo cáo ước lượng, khoảng tin cậy, mức độ tuân thủ, attrition và các giới hạn.

Ngẫu nhiên hóa giúp cân bằng confounder kỳ vọng giữa các nhóm, cả yếu tố đo được và chưa đo được, nếu thiết kế và thực thi tốt. Tuy nhiên vẫn cần chú ý mất cân bằng ngẫu nhiên, không tuân thủ, can thiệp lan truyền giữa nhóm, sai số đo và khả năng khái quát sang quần thể khác.

### 7.2. Dữ liệu quan sát

Một số chiến lược có thể dùng khi không thể ngẫu nhiên hóa:

| Phương pháp | Ý tưởng | Giả định / rủi ro |
|---|---|---|
| Hồi quy điều chỉnh | Điều chỉnh confounder đo được | Đúng tập biến, dạng hàm và không còn confounding chưa đo |
| Matching / propensity score | So các đơn vị có xác suất nhận can thiệp tương tự | Positivity, mô hình propensity đủ tốt, cân bằng sau ghép |
| Inverse probability weighting | Tạo trọng số để cân bằng phân phối confounder | Trọng số cực đoan khi positivity yếu, mô hình gán can thiệp sai |
| Difference-in-differences | So thay đổi trước–sau giữa nhóm can thiệp và đối chứng | Xu hướng song song nếu không có can thiệp, không có cú sốc khác biệt |
| Regression discontinuity | So hai phía gần ngưỡng phân bổ | Quy tắc ngưỡng không bị thao túng, liên tục các yếu tố khác tại ngưỡng |
| Instrumental variables | Dùng biến công cụ tác động tới X nhưng ảnh hưởng Y qua X | Relevance, independence, exclusion restriction và các giả định liên quan |

Những phương pháp này không phải “nút bấm nhân quả”. Mỗi phương pháp cần **thiết kế, giả định nhận dạng và phân tích độ nhạy**. Một mô hình học máy dự đoán propensity hoặc kết quả có thể hỗ trợ ước lượng, nhưng độ chính xác dự đoán cao không chứng minh giả định nhân quả đã đúng.

### 7.3. Kiểm tra độ bền và giả định

Khi báo cáo kết quả nhân quả, cần xem:

- Các biến gây nhiễu quan trọng có được đo trước can thiệp không?
- Kết quả có thay đổi khi dùng tập điều chỉnh hợp lý khác không?
- Có nhóm nào thiếu khả năng nhận một mức can thiệp (vi phạm positivity) không?
- Có sai lệch chọn mẫu, mất theo dõi, can thiệp chéo hoặc đo lường sai không?
- Có thể kiểm tra placebo, negative controls hoặc các giả thuyết thay thế nào?
- Kết quả có ổn định theo nhóm, thời gian, định nghĩa outcome và cách mô hình hóa không?

Không có kiểm tra nào chứng minh tất cả giả định đúng; chúng giúp phát hiện các dấu hiệu mô hình chưa đáng tin.

## 8. Quy trình EDA để phân biệt liên hệ và dư thừa thông tin

Một quy trình thực hành có thể tổ chức như sau:

1. **Chốt đơn vị dữ liệu và mục tiêu.** Một hàng là khách hàng, giao dịch, ảnh, thiết bị hay khách hàng–thời điểm? Biến mục tiêu được định nghĩa ra sao?
2. **Kiểm tra chất lượng.** Kiểu dữ liệu, giá trị thiếu, ngoại lệ, trùng lặp, phân phối, sai đơn vị, mốc thời gian và cách lấy mẫu.
3. **Vẽ quan hệ trước khi tính hệ số.** Scatter, boxplot, bảng chéo, chuỗi thời gian và biểu đồ theo nhóm.
4. **Chọn thước đo đúng kiểu dữ liệu.** Pearson/Spearman, bảng chéo/Cramér's V, MI hoặc phương pháp khác.
5. **Kiểm tra cấu trúc nhóm.** Phân tầng theo biến nghiệp vụ được đo trước; xem Simpson, xu hướng chung, các cụm và biến gây nhiễu khả dĩ.
6. **Tìm trùng lặp thông tin.** Cột giống nhau, biến đổi xác định, VIF, MI có điều kiện, sự thay đổi hiệu năng khi bỏ/giữ biến.
7. **Đặt giả thuyết nhân quả riêng.** Vẽ DAG, xác định can thiệp, confounder, mediator, collider và tập điều chỉnh hợp lệ.
8. **Chọn phân tích hoặc thiết kế phù hợp.** EDA mô tả không thay thế RCT hoặc phương pháp nhận dạng nhân quả.
9. **Ghi lại quyết định.** Đơn vị, khoảng thời gian, xử lý ngoại lệ/thiếu, phiên bản đặc trưng và lý do giữ/xóa biến.

### 8.1. Ma trận tương quan cần đọc thận trọng

Heatmap tương quan hữu ích để rà soát nhanh các biến số. Tuy nhiên:

- Tương quan cặp không phản ánh hết phụ thuộc đa biến.
- Pearson gần 0 không loại trừ quan hệ phi tuyến.
- Tương quan cao giữa hai biến có thể do biến thứ ba hoặc xu hướng chung.
- Ma trận tính trên các hàng không độc lập có thể cho sai số chuẩn và kiểm định quá lạc quan.
- Nếu tính tương quan trên toàn bộ dữ liệu trước khi chia tập, việc chọn đặc trưng theo kết quả có thể gây **data leakage** trong quy trình đánh giá.

Để so sánh mô hình, mọi bước học được từ dữ liệu (chọn biến theo target, chuẩn hóa, PCA, imputation có tham số, target encoding) phải được **fit trên train** trong từng fold và chỉ áp dụng sang validation/test. Phân tích EDA mô tả có thể dùng toàn bộ dữ liệu ở mức tổng quan theo chính sách dự án, nhưng không được dùng thông tin nhãn test để chọn mô hình rồi báo hiệu năng test như đánh giá độc lập.

## 9. Python: kiểm tra tương quan và thông tin dư thừa

Đoạn mã dưới đây dùng `pandas`, `numpy`, `scipy` và `statsmodels`. Nó tạo dữ liệu giả lập có:

- `study_hours` và `study_minutes`: hai cột gần như biểu diễn cùng thông tin.
- `score`: kết quả có liên hệ với thời gian học và một biến tiềm ẩn.
- `group`: biến phân loại.
- `study_hours` và `score`: có liên hệ nhưng dữ liệu quan sát **không được thiết kế như một thí nghiệm nhân quả**.

Mã tính Pearson/Spearman, Cramér's V, VIF và minh họa cách các biến tương quan cao làm VIF tăng. Kết quả chỉ dùng cho EDA; không thể dùng các hệ số này để tuyên bố `study_hours` gây ra `score`.

```python
import numpy as np
import pandas as pd
from scipy.stats import pearsonr, spearmanr, chi2_contingency
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.tools.tools import add_constant


rng = np.random.default_rng(42)
n = 500

# Một biến nền ảnh hưởng cả thời gian học và điểm số.
baseline = rng.normal(0, 1, n)
study_hours = 5 + 1.2 * baseline + rng.normal(0, 1, n)
study_minutes = study_hours * 60 + rng.normal(0, 2, n)
score = 60 + 3.5 * study_hours + 5 * baseline + rng.normal(0, 8, n)
group = np.where(baseline > 0, "G1", "G2")

df = pd.DataFrame({
    "study_hours": study_hours,
    "study_minutes": study_minutes,
    "baseline": baseline,
    "score": score,
    "group": group,
})

# 1) Liên hệ tuyến tính và đơn điệu.
r, p_pearson = pearsonr(df["study_hours"], df["score"])
rho, p_spearman = spearmanr(df["study_hours"], df["score"])
print(f"Pearson r={r:.3f}, p={p_pearson:.4g}")
print(f"Spearman rho={rho:.3f}, p={p_spearman:.4g}")

# 2) Kiểm tra hai cột gần như cùng thông tin.
r_dup, _ = pearsonr(df["study_hours"], df["study_minutes"])
print(f"hours vs minutes: r={r_dup:.5f}")

# 3) Liên hệ giữa biến phân loại group và score được phân nhóm.
df["score_band"] = pd.qcut(df["score"], q=3, labels=["low", "mid", "high"])
table = pd.crosstab(df["group"], df["score_band"])
chi2, p_chi2, dof, expected = chi2_contingency(table)
cramers_v = np.sqrt(
    chi2 / (table.to_numpy().sum() * min(table.shape[0] - 1, table.shape[1] - 1))
)
print("Bảng chéo:\n", table)
print(f"Chi-square p={p_chi2:.4g}; Cramer's V={cramers_v:.3f}")

# 4) VIF: bỏ biến kết quả và biến phân loại chưa mã hóa.
features = df[["study_hours", "study_minutes", "baseline"]]
X = add_constant(features)
vif = pd.Series(
    [variance_inflation_factor(X.to_numpy(), i) for i in range(1, X.shape[1])],
    index=features.columns,
)
print("VIF:\n", vif)

# 5) Thử bỏ một biến gần trùng để xem cấu trúc VIF thay đổi.
features_reduced = df[["study_hours", "baseline"]]
X_reduced = add_constant(features_reduced)
vif_reduced = pd.Series(
    [
        variance_inflation_factor(X_reduced.to_numpy(), i)
        for i in range(1, X_reduced.shape[1])
    ],
    index=features_reduced.columns,
)
print("VIF sau khi bỏ study_minutes:\n", vif_reduced)
```

### 9.1. Cách đọc kết quả

- Pearson và Spearman mô tả **liên hệ** trong mẫu; p-value không đo cường độ hay chứng minh nhân quả.
- `study_hours` và `study_minutes` gần như là hai biểu diễn của cùng một đại lượng, nên VIF có thể rất lớn. VIF ở đây là dấu hiệu **đa cộng tuyến**, không phải phép kiểm định xem có nên xóa biến.
- `group` và `score_band` là hai biến phân loại trong bảng chéo. Cramér's V mô tả mức liên hệ, nhưng `score_band` được tạo từ chính score nên đây chỉ là minh họa phép tính, không phải bằng chứng nhân quả hay phân tích độc lập.
- `baseline` được tạo như một yếu tố nền có liên hệ với cả giờ học và điểm; ngay cả khi hồi quy điều chỉnh baseline, kết quả chỉ có ý nghĩa nhân quả nếu mô hình và giả định về cơ chế dữ liệu được bảo đảm.

### 9.2. Không chọn biến chỉ theo p-value

P-value của Pearson/chi-square phụ thuộc mạnh vào cỡ mẫu: với mẫu rất lớn, một liên hệ nhỏ có thể có p-value rất thấp; với mẫu nhỏ, liên hệ đáng kể về nghiệp vụ có thể chưa đạt ngưỡng thống kê. Cần xem **độ lớn hiệu ứng, khoảng tin cậy, hình dạng dữ liệu, chất lượng đo và ý nghĩa thực tiễn**.

Khi rà soát hàng trăm biến, kiểm định nhiều lần còn làm tăng nguy cơ phát hiện giả. Có thể cần điều chỉnh multiple testing hoặc dùng quy trình xác nhận độc lập. Không nên chạy nhiều phép thử rồi chỉ báo những cặp có p-value đẹp.

## 10. Từ EDA đến xây dựng và đánh giá mô hình

### 10.1. Với mục tiêu dự đoán

Nếu mục tiêu là dự đoán Y, tương quan và dư thừa có thể giúp:

- Nhận diện đặc trưng có tín hiệu dự đoán.
- Phát hiện biến gần trùng để giảm chi phí, đơn giản hóa pipeline hoặc ổn định mô hình.
- Phát hiện đặc trưng chỉ có sau thời điểm dự đoán, có nguy cơ leakage.
- Kiểm tra phân phối theo nhóm và các quan hệ thay đổi giữa train/test.

Tuy nhiên, **đặc trưng tương quan cao với target không nhất thiết là nguyên nhân**. Mô hình có thể dựa vào proxy, biến hậu quả hoặc thông tin rò rỉ. Nếu phân phối thay đổi, proxy có thể mất tác dụng nhanh.

### 10.2. Với mục tiêu giải thích hệ số

Khi muốn diễn giải hệ số hồi quy:

- Kiểm tra đa cộng tuyến và cách mã hóa biến.
- Xác định biến kiểm soát dựa trên câu hỏi, không chỉ dựa vào tương quan.
- Phân biệt hệ số có điều kiện với tác động nhân quả.
- Xem xét tương tác, phi tuyến, sai số đo và nhóm con.
- Báo cáo bất định và độ nhạy với đặc tả.

Một hệ số \(\beta_X\) trong hồi quy đa biến thường diễn giải là thay đổi kỳ vọng Y khi X tăng một đơn vị **giữ các biến khác trong mô hình cố định**. Câu đó không tự động có nghĩa “can thiệp tăng X một đơn vị làm Y thay đổi \(\beta_X\)”.

### 10.3. Với mục tiêu nhân quả

Khi cần quyết định can thiệp:

1. Định nghĩa can thiệp đủ rõ để có nhiều đơn vị có thể nhận cùng một phiên bản can thiệp.
2. Xác định kết quả, đơn vị, thời gian theo dõi và đại lượng tác động.
3. Dùng kiến thức nghiệp vụ để vẽ DAG và nêu các giả định.
4. Chọn thiết kế (RCT hoặc phương pháp quan sát) phù hợp.
5. Xác định tập biến điều chỉnh và tránh mediator/collider không phù hợp.
6. Kiểm tra positivity, cân bằng, sai lệch chọn mẫu và độ nhạy.
7. Trình bày kết quả như một ước lượng phụ thuộc giả định, không phải chân lý chỉ từ dữ liệu.

## 11. Những sai lầm thường gặp

| Sai lầm | Vì sao sai? | Cách làm tốt hơn |
|---|---|---|
| Tương quan cao ⇒ X gây Y | Có thể có confounder, nhân quả ngược hoặc chọn mẫu | Xác định câu hỏi can thiệp, DAG và thiết kế |
| Pearson gần 0 ⇒ không có liên hệ | Có thể phi tuyến, phân nhóm hoặc phụ thuộc khác | Xem đồ thị, Spearman, MI và mô hình phù hợp |
| Tương quan > 0,9 ⇒ xóa một cột | Ngưỡng không xét ý nghĩa nghiệp vụ/mục tiêu | Kiểm tra trùng công thức, VIF, thông tin có điều kiện và pipeline |
| Thêm mọi biến vào hồi quy để “kiểm soát” | Có thể điều chỉnh mediator/collider hoặc biến hậu quả | Chọn tập điều chỉnh theo DAG |
| Chỉ báo hệ số tương quan gộp | Có thể che giấu nghịch lý Simpson | Phân tầng theo biến nền có ý nghĩa và trình bày tỷ trọng |
| P-value nhỏ ⇒ hiệu ứng lớn | P-value phụ thuộc cỡ mẫu và giả định | Báo effect size, CI và ý nghĩa thực tiễn |
| Chọn biến trên toàn bộ dữ liệu trước cross-validation | Đưa thông tin validation/test vào quy trình học | Fit bước chọn biến trong từng fold của train |
| Mô hình dự đoán tốt ⇒ mô hình nhân quả tốt | Mục tiêu dự đoán khác mục tiêu can thiệp | Đánh giá theo đúng estimand và giả định nhận dạng |
| Tương quan cao giữa hai đặc trưng ⇒ một biến hoàn toàn vô dụng | Có thể bổ sung thông tin ở nhóm con/thời điểm khác | Kiểm tra ngoài mẫu, theo nhóm và chi phí triển khai |

## 12. Bài tập tự luyện

**Bài 1 — Chọn thước đo.** Một bộ dữ liệu có hai biến số `temperature` và `ice_cream_sales`; một biến thứ bậc `satisfaction` từ 1 đến 5; một biến phân loại `region`. Bạn sẽ dùng biểu đồ và thước đo nào để khảo sát từng cặp? Vì sao không dùng Pearson cho mọi cặp?

**Bài 2 — Pearson bằng 0.** Dữ liệu có \(X\) phân bố đối xứng quanh 0 và \(Y=X^2\). Pearson giữa X và Y có thể gần 0 không? Hai biến có độc lập không? Hãy mô tả biểu đồ phù hợp.

**Bài 3 — Trùng lặp đặc trưng.** `revenue_vnd` và `revenue_thousand_vnd` có tương quan gần 1. Điều đó cho biết điều gì? Bạn cần kiểm tra thêm những thông tin nào trước khi giữ một biến?

**Bài 4 — Confounding.** Dữ liệu quan sát cho thấy số giờ quảng cáo và doanh thu tương quan dương. Ngân sách chiến dịch được phân bổ cao hơn cho những sản phẩm đang có nhu cầu tăng; nhu cầu cũng làm doanh thu tăng. Vẽ DAG đơn giản, chỉ ra confounder và giải thích tại sao hồi quy doanh thu theo quảng cáo đơn giản có thể thiên lệch.

**Bài 5 — Mediator hay confounder?** Một chương trình đào tạo X cải thiện kỹ năng M, kỹ năng M làm tăng hiệu suất Y. Nếu muốn ước lượng tổng tác động của X lên Y, có nên mặc định điều chỉnh M không? Vì sao?

**Bài 6 — Collider.** X và U độc lập trong quần thể, nhưng cả hai đều ảnh hưởng đến việc một người được đưa vào mẫu S. Vì sao chỉ phân tích những người có S=1 có thể tạo liên hệ giữa X và U?

**Bài 7 — Nghịch lý Simpson.** Dựa vào bảng ở mục 6, phương án nào có tỷ lệ thành công cao hơn trong từng nhóm? Phương án nào cao hơn khi gộp? Tỷ trọng nhóm dễ có vai trò gì? Có thể kết luận tác động nhân quả từ bảng này không?

**Bài 8 — VIF.** Một biến có VIF=12 trong hồi quy nhiều đặc trưng. Hãy nêu hai điều có thể suy ra và ba điều **không thể** kết luận chỉ từ con số này.

**Bài 9 — Rò rỉ dữ liệu.** Bạn tính tương quan giữa 500 đặc trưng và nhãn trên toàn bộ dữ liệu, chọn 20 đặc trưng cao nhất, rồi mới chia train/test. Vì sao điểm test sau đó có thể quá lạc quan? Sửa pipeline thế nào?

**Bài 10 — Tương quan hay nhân quả?** Một ứng dụng gửi nhiều thông báo hơn cho khách có nguy cơ ngừng sử dụng. Sau đó nhóm thấy số thông báo tương quan dương với tỷ lệ ngừng sử dụng. Hãy đưa ra ít nhất hai lời giải thích khác nhau và đề xuất một thiết kế tốt hơn để đánh giá tác động của thông báo.

<details>
<summary>Gợi ý đáp án — chỉ mở sau khi tự giải</summary>

1. Hai biến số: scatter và Pearson/Spearman; thứ bậc với số: box/violin theo mức hoặc Spearman; vùng với số: boxplot theo vùng; vùng với mức hài lòng: bảng chéo, chi-square/Cramér's V. Pearson cần quan hệ số và chủ yếu đo tuyến tính.
2. Có thể Pearson gần 0 vì các sai lệch dương/âm triệt tiêu. X và Y không độc lập vì Y được xác định từ X. Scatter có dạng parabol.
3. Hai cột có thể là cùng đại lượng khác đơn vị. Kiểm tra quy đổi chính xác, đơn vị, làm tròn, thời điểm đo, dữ liệu thiếu, độ tin cậy và cột nào sẵn có khi triển khai.
4. DAG: nhu cầu sản phẩm → ngân sách/quảng cáo; nhu cầu sản phẩm → doanh thu; quảng cáo → doanh thu (đường tác động cần nghiên cứu). Nhu cầu là confounder; bỏ nó có thể trộn tác động của quảng cáo với xu hướng nhu cầu.
5. Nếu mục tiêu là tổng tác động, M nằm trên đường X→M→Y; điều chỉnh M có thể chặn một phần tác động cần đo. Chỉ điều chỉnh nếu mục tiêu và giả định xác định tác động trực tiếp phù hợp.
6. S là collider trên đường X→S←U. Điều kiện hóa S=1 có thể mở đường liên hệ giữa X và U, tạo association trong mẫu dù ban đầu độc lập.
7. A cao hơn trong cả nhóm dễ và khó; B cao hơn khi gộp. B có tỷ trọng nhóm dễ cao hơn nhiều. Chưa thể kết luận nhân quả nếu chưa biết cơ chế phân bổ và confounder.
8. Có thể nói biến đó được giải thích tuyến tính khá mạnh bởi các biến khác theo hồi quy phụ trợ, và hệ số riêng có thể nhạy/SE lớn. Không thể kết luận biến phải xóa; không thể kết luận mô hình dự đoán kém; không thể kết luận có/không có nhân quả.
9. Việc chọn đặc trưng đã dùng nhãn test để ra quyết định trước đánh giá, gây leakage/selection bias. Đưa bước chọn đặc trưng vào pipeline và fit riêng trong mỗi fold train; test chỉ dùng một lần cuối.
10. Thông báo có thể được gửi nhiều hơn cho khách vốn đã có nguy cơ rời bỏ (confounding by indication/reverse causality); hoặc có thể có nguyên nhân chung như mức độ sử dụng giảm. Có thể thử nghiệm ngẫu nhiên theo người dùng hoặc thiết kế quan sát có DAG, đo confounder trước can thiệp và kiểm tra giả định.

</details>

## 13. Tổng kết

**Tương quan** mô tả liên hệ quan sát; **trùng lặp thông tin** nói về lượng thông tin mới mà biến bổ sung cho mục tiêu; **nhân quả** nói về tác động của một can thiệp trong những giả định xác định. Ba khái niệm có thể cùng xuất hiện nhưng không thay thế nhau.

Trong EDA, hãy bắt đầu bằng kiểm tra chất lượng và biểu đồ, chọn thước đo theo kiểu dữ liệu, xem các nhóm và thời gian, rồi đánh giá mức dư thừa bằng kiến thức nghiệp vụ và các phân tích phù hợp. Khi câu hỏi chuyển từ “có liên hệ không?” sang “nếu thay đổi X thì Y sẽ ra sao?”, cần một mô hình nhân quả rõ ràng, thiết kế nhận dạng và kiểm tra giả định.

Đối với học máy, phân biệt đúng ba khái niệm giúp chọn đặc trưng có trách nhiệm, tránh đa cộng tuyến khi cần diễn giải, giảm rò rỉ dữ liệu và không nhầm khả năng dự đoán với bằng chứng về nguyên nhân. Đây là nền tảng để phân tích sai số và đánh giá khả năng khái quát hóa một cách đáng tin cậy.
