# Diễn giải luật quyết định và giới hạn của cây sâu

Trong chương **Cây quyết định** của học phần **AI_MACHINE_LEARNING**, cây quyết định thường được giới thiệu như một mô hình dễ giải thích: tại mỗi nút, mô hình kiểm tra một điều kiện trên đặc trưng; đi theo nhánh tương ứng; cuối cùng đến một lá để đưa ra dự đoán. Một đường đi từ gốc đến lá có thể được viết thành một luật IF–THEN, vì vậy người học có thể lần theo lý do mô hình đưa ra kết quả cho một quan sát cụ thể.

Tuy nhiên, khả năng đọc một vài nhánh không có nghĩa toàn bộ cây luôn dễ hiểu. Khi cây quá sâu, số đường đi và số luật có thể tăng nhanh, các điều kiện trở nên chi tiết, nhạy với dữ liệu và khó kiểm chứng. Một cây có độ chính xác huấn luyện cao cũng có thể ghi nhớ nhiễu, tạo ra những luật chỉ đúng với một nhóm rất nhỏ trong mẫu huấn luyện.

Bài học này tập trung vào cách **diễn giải luật quyết định** từ cây, đọc dự đoán ở cấp độ từng mẫu, hiểu giới hạn của diễn giải toàn cục và nhận biết những rủi ro khi cây sâu. Ta cũng xem xét các biện pháp kiểm soát độ phức tạp như giới hạn độ sâu, đặt số mẫu tối thiểu ở lá và cắt tỉa cây.

Học phần **AI_MACHINE_LEARNING** hướng đến việc chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài học giúp người học đánh giá đồng thời chất lượng dự đoán, độ ổn định và khả năng giải thích của cây quyết định.

Sau bài học, bạn có thể:

1. Chuyển đường đi từ gốc đến lá thành luật IF–THEN có điều kiện rõ ràng.
2. Giải thích dự đoán của một mẫu bằng các nút mà mẫu đã đi qua.
3. Đọc ngưỡng chia, số mẫu, phân phối lớp và giá trị dự đoán tại lá.
4. Phân biệt diễn giải một dự đoán cụ thể với diễn giải toàn bộ mô hình.
5. Phân tích vì sao cây sâu dễ tạo nhiều luật, overfit và thay đổi khi dữ liệu thay đổi.
6. Nhận biết giới hạn của feature importance và các luật được trích xuất.
7. Kiểm soát độ phức tạp bằng pre-pruning và cost-complexity pruning.
8. Dùng Python/scikit-learn để xuất luật, truy vết decision path và đánh giá cây sau cắt tỉa.

## 1. Cây quyết định tạo ra dự đoán như thế nào?

Cây quyết định (*decision tree*) chia không gian đặc trưng thành các vùng bằng chuỗi điều kiện. Với bài toán phân loại, mỗi nút trong thường kiểm tra một điều kiện như:

$$
x_j\le t,
$$

trong đó $x_j$ là đặc trưng được chọn và $t$ là ngưỡng chia. Nếu điều kiện đúng, quan sát đi sang nhánh trái; nếu sai, đi sang nhánh phải. Quá trình tiếp tục cho đến khi quan sát đến một nút lá.

Ví dụ minh họa cho bài toán dự đoán khách hàng có rời dịch vụ hay không:

~~~text
                  [Số tháng sử dụng <= 6?]
                       /             \
                    Đúng             Sai
                    /                  \
       [Số lần khiếu nại <= 1?]      [Tỷ lệ sử dụng <= 0.2?]
              /        \                 /        \
            Đúng       Sai             Đúng       Sai
             |          |               |          |
          Ở lại       Rời đi          Rời đi      Ở lại
~~~

Đây là cây giả định để minh họa cách đọc, không phải kết quả huấn luyện trên dữ liệu thật. Với cây này, một khách hàng có thời gian sử dụng không quá 6 tháng và có hơn 1 lần khiếu nại sẽ đi theo luật:

**IF** số tháng sử dụng ≤ 6 **AND** số lần khiếu nại > 1 **THEN** dự đoán Rời đi.

### 1.1. Các thành phần của cây

| Thành phần | Vai trò | Cách đọc |
| --- | --- | --- |
| Root node | Nút gốc, điều kiện đầu tiên. | Mọi quan sát đều bắt đầu từ đây. |
| Internal node | Nút kiểm tra một điều kiện. | Chọn feature và ngưỡng chia. |
| Branch/edge | Nhánh đi ra từ một nút. | Thường tương ứng điều kiện đúng/sai. |
| Leaf node | Nút lá, kết thúc đường đi. | Lưu lớp dự đoán hoặc giá trị dự đoán. |
| Depth | Số cạnh từ gốc đến nút. | Độ dài đường đi; gốc có depth 0. |
| Leaf count | Số nút lá. | Số vùng quyết định cuối cùng. |

### 1.2. Luật gốc–lá

Mỗi đường đi từ root đến một leaf tạo thành một luật. Các điều kiện trên cùng đường đi được kết hợp bằng phép AND:

$$
R_m:\quad
(x_{j_1}\le t_1)\land
(x_{j_2}>t_2)\land\cdots
\Rightarrow \hat y=C_m.
$$

Với cây nhị phân, mỗi nút có tối đa hai nhánh. Một luật thường gồm một điều kiện cho mỗi nút đã đi qua. Các luật của các lá khác nhau mô tả những vùng khác nhau trong không gian đặc trưng.

Một quan sát chỉ đi theo **một đường đi** trong cây tại thời điểm dự đoán, nhưng toàn bộ mô hình có thể có rất nhiều đường đi. Đây là khác biệt quan trọng giữa giải thích một dự đoán và đọc toàn bộ tập luật.

### 1.3. Ví dụ chuyển đường đi thành luật

Giả sử một cây có đường đi:

1. **income ≤ 20**.
2. **debt_ratio > 0,45**.
3. **late_payment_count > 2**.
4. Đến lá có lớp dự đoán **HighRisk**.

Luật tương ứng:

**IF** thu nhập ≤ 20 **AND** tỷ lệ nợ > 0,45 **AND** số lần thanh toán trễ > 2 **THEN** dự đoán **HighRisk**.

Điều kiện trên là quy tắc của mô hình, không phải kết luận rằng các yếu tố đó gây ra rủi ro. Nó chỉ mô tả cách cây đã phân vùng dữ liệu theo những feature có sẵn.

## 2. Đọc điều kiện chia và nút lá

Để diễn giải đúng, không chỉ đọc tên feature và ngưỡng. Cần xem thêm số quan sát đi qua nút, phân phối lớp tại lá và tiêu chí chia.

### 2.1. Ngưỡng chia

Với điều kiện:

$$
\text{debt\_ratio}\le0{,}45,
$$

nhánh trái chứa các quan sát có tỷ lệ nợ không vượt quá 0,45; nhánh phải chứa các quan sát lớn hơn 0,45.

Ngưỡng là giá trị được thuật toán chọn trong quá trình huấn luyện để tối ưu tiêu chí chia theo cấu hình đã chọn. Nó không tự động là ngưỡng nghiệp vụ hoặc ranh giới tự nhiên của thế giới thực.

Nếu dữ liệu có giá trị liên tục, hai quan sát gần ngưỡng có thể rơi vào hai lá khác nhau dù khác biệt thực tế rất nhỏ. Vì thế cần kiểm tra độ nhạy quanh ngưỡng và độ ổn định của cây qua các mẫu.

### 2.2. Số mẫu tại nút và lá

Một lá có thể chứa:

- Số mẫu huấn luyện đã đi đến lá.
- Số mẫu của từng lớp.
- Tỷ lệ từng lớp.
- Lớp dự đoán.
- Xác suất lớp ước lượng, tùy mô hình/thư viện.

Ví dụ:

| Thông tin tại lá | Giá trị |
| --- | ---: |
| Tổng số mẫu | 40 |
| Hợp lệ | 8 |
| Rủi ro cao | 32 |
| Tỷ lệ rủi ro cao | 80% |
| Lớp dự đoán | Rủi ro cao |

Lá có 80% mẫu rủi ro cao không có nghĩa mọi mẫu tại lá chắc chắn rủi ro. Nó mô tả phân phối nhãn trong dữ liệu huấn luyện đi đến lá, theo cách ước lượng của mô hình.

Một lá chỉ có 1 hoặc 2 quan sát có thể cho dự đoán rất tự tin nhưng ít bằng chứng. Cần nhìn số mẫu tại lá cùng với xác suất, hiệu năng trên validation và mức độ ổn định.

### 2.3. Impurity và chất lượng nút

Với phân loại, cây thường chọn phép chia làm giảm độ hỗn tạp (*impurity*) của các lớp. Hai tiêu chí phổ biến:

**Gini impurity**

$$
Gini(t)=1-\sum_{k=1}^{K}p_{k|t}^{2}.
$$

**Entropy**

$$
H(t)=-\sum_{k=1}^{K}p_{k|t}\log_2 p_{k|t}.
$$

Trong đó $p_{k|t}$ là tỷ lệ mẫu lớp $k$ tại nút $t$. Nút thuần nhất có impurity bằng 0. Cây tìm phép chia giúp giảm impurity có trọng số giữa các nút con so với nút cha.

Impurity thấp tại lá cho biết các nhãn trong lá khá đồng nhất ở dữ liệu huấn luyện. Nó không chứng minh luật có thể tổng quát hóa tốt sang dữ liệu mới; một lá rất thuần nhưng có rất ít mẫu có thể là dấu hiệu cây đang học quá chi tiết.

### 2.4. Xác suất dự đoán tại lá

Trong cây phân loại, xác suất lớp ở lá thường được ước lượng từ tỷ lệ lớp của các mẫu huấn luyện đến lá (có thể có điều chỉnh tùy triển khai):

$$
\hat P(Y=C_k\mid x\in L)=
\frac{N_{k,L}}{N_L},
$$

với $N_{k,L}$ là số mẫu lớp $k$ ở lá $L$ và $N_L$ là tổng số mẫu tại lá.

Nếu lá có 10 mẫu, trong đó 9 mẫu thuộc lớp A, tỷ lệ thực nghiệm là 0,9. Nhưng xác suất này có thể dao động nếu thay đổi dữ liệu hoặc lấy mẫu khác. Một lá rất nhỏ dễ tạo ra xác suất cực đoan, nên không nên diễn giải 0,9 như mức chắc chắn tuyệt đối.

### 2.5. Luật trong cây hồi quy

Với cây hồi quy, điều kiện trên đường đi vẫn được viết thành luật IF–THEN, nhưng kết quả tại lá là một giá trị số thay vì nhãn lớp. Ví dụ:

**IF** diện tích ≤ 70 m² **AND** số phòng ngủ ≤ 2 **THEN** dự đoán giá nhà = 2,4 tỷ đồng.

Giá trị ở lá thường là trung bình mục tiêu của các mẫu huấn luyện tại lá khi dùng tiêu chí squared error; với tiêu chí hoặc cách triển khai khác, quy tắc tổng hợp có thể khác. Cần đọc đúng criterion và cách thư viện tính giá trị lá.

Trong hồi quy, có thể xem thêm:

- Số mẫu tại lá.
- Giá trị dự đoán ở lá.
- Phân phối mục tiêu trong lá (trung bình, độ lệch chuẩn, phân vị).
- Sai số MAE/RMSE trên validation cho các mẫu đi đến lá.

Một lá có giá trị trung bình 2,4 tỷ không có nghĩa mọi căn nhà trong vùng đó có giá 2,4 tỷ. Nó là giá trị đại diện mà mô hình dùng cho toàn vùng.

## 3. Từ cây sang tập luật IF–THEN

### 3.1. Cấu trúc một luật

Một luật có thể biểu diễn bằng bốn phần:

1. **Điều kiện:** các ngưỡng trên đường đi từ gốc đến lá.
2. **Kết quả:** lớp dự đoán hoặc giá trị dự đoán ở lá.
3. **Độ hỗ trợ (support):** số lượng hoặc tỷ lệ mẫu đi đến lá.
4. **Độ thuần (purity):** tỷ lệ mẫu thuộc lớp dự đoán trong lá.

Ví dụ:

| Thành phần | Nội dung |
| --- | --- |
| IF | Thời gian sử dụng ≤ 6 tháng AND khiếu nại > 1 |
| THEN | Dự đoán Rời đi |
| Support | 40/1.000 mẫu huấn luyện |
| Purity | 32/40 = 80% thuộc lớp Rời đi |

Support cho biết luật áp dụng cho bao nhiêu mẫu. Purity cho biết mức độ đồng nhất nhãn tại lá. Một luật purity cao nhưng support rất thấp có thể không hữu ích cho chính sách vận hành rộng.

### 3.2. Luật là một vùng trong không gian đặc trưng

Với các feature liên tục, một luật tạo ra vùng có dạng giao của các khoảng. Ví dụ:

$$
10<income\le20,\qquad
0{,}3<debt\_ratio\le0{,}6.
$$

Vùng này là một hình hộp song song với các trục trong không gian feature. Cây quyết định tiêu chuẩn thường tạo ranh giới axis-aligned: mỗi lần chia chỉ xét một feature tại một ngưỡng.

Do đó, một ranh giới thực tế có dạng đường chéo hoặc tương tác phức tạp có thể cần nhiều nút chia để xấp xỉ. Cây càng sâu có thể tạo xấp xỉ chi tiết hơn, nhưng số luật và độ phức tạp diễn giải cũng tăng.

### 3.3. Các luật có loại trừ nhau không?

Các đường đi đến những lá khác nhau của cùng một cây phân hoạch không gian thành những vùng không giao nhau theo các điều kiện chia (bỏ qua cách xử lý điểm biên theo quy tắc so sánh). Một quan sát hợp lệ đi theo một đường duy nhất.

Tuy nhiên, nếu ta rút gọn hoặc viết lại luật thành một bộ quy tắc độc lập, các luật có thể chồng lấn hoặc tạo khoảng trống. Vì vậy không nên bỏ điều kiện chỉ vì nó có vẻ ít quan trọng nếu việc bỏ điều kiện làm thay đổi vùng áp dụng.

### 3.4. Luật ngắn và luật dễ hiểu

Một luật ngắn thường dễ truyền đạt hơn, nhưng độ ngắn không bảo đảm độ đúng. Khi rút gọn luật:

- Giữ điều kiện cần để xác định đúng vùng.
- Không làm thay đổi dự đoán ở những vùng khác.
- Kiểm tra support, purity và hiệu năng trên dữ liệu độc lập.
- Ghi rõ nếu luật là bản xấp xỉ hoặc luật hậu xử lý chứ không phải đường đi chính xác của cây.

Không nên biến luật của mô hình thành quy tắc nghiệp vụ chính thức trước khi chuyên gia miền kiểm tra tính hợp lý và tác động của nó.

## 4. Diễn giải một dự đoán cụ thể

Đây là diễn giải **cục bộ** (*local explanation*): ta giải thích một quan sát bằng đúng đường đi mà cây đã sử dụng.

### 4.1. Quy trình đọc một dự đoán

Với một mẫu mới:

1. Bắt đầu ở nút gốc.
2. Đọc feature và ngưỡng tại nút.
3. So sánh giá trị mẫu với ngưỡng.
4. Đi theo nhánh đúng hoặc sai.
5. Lặp lại đến nút lá.
6. Đọc lớp dự đoán, phân phối lớp và số mẫu tại lá.

Ví dụ, mẫu khách hàng có:

| Feature | Giá trị |
| --- | ---: |
| Số tháng sử dụng | 4 |
| Số lần khiếu nại | 3 |
| Tỷ lệ sử dụng | 0,65 |

Theo cây minh họa ở phần 1:

- 4 ≤ 6: đi nhánh Đúng.
- 3 ≤ 1 là sai: đi nhánh Sai.
- Đến lá Rời đi.

Luật cục bộ là:

**IF** số tháng sử dụng ≤ 6 **AND** số lần khiếu nại > 1 **THEN** dự đoán Rời đi.

Tỷ lệ sử dụng không tham gia đường đi này. Không nên nói nó đã làm tăng hoặc giảm dự đoán của mẫu đó; cây không kiểm tra feature này trên nhánh đã đi.

### 4.2. Điều kiện không xuất hiện trong đường đi

Một feature có thể xuất hiện ở nơi khác trong cây nhưng không được dùng để dự đoán một mẫu cụ thể. Khi giải thích local path, chỉ nêu những điều kiện mà mẫu thực sự đi qua.

Ngược lại, một feature không xuất hiện trên đường đi của một mẫu không có nghĩa feature đó không quan trọng với toàn bộ mô hình. Nó có thể được sử dụng trong những nhánh dành cho các vùng dữ liệu khác.

### 4.3. Xác suất tại lá không phải lời giải thích nguyên nhân

Giả sử mẫu đi đến lá có 80% mẫu huấn luyện thuộc lớp Rời đi. Có thể diễn đạt:

“Mô hình dự đoán Rời đi vì mẫu thỏa hai điều kiện trên đường đi và thuộc lá có 80% mẫu huấn luyện mang nhãn Rời đi.”

Không nên diễn đạt:

“Khách hàng sẽ rời đi vì đã khiếu nại nhiều.”

Câu thứ hai là khẳng định nhân quả. Cây chỉ học mối liên hệ thống kê từ dữ liệu; luật đường đi không chứng minh quan hệ nguyên nhân.

### 4.4. Local explanation có giới hạn

Đường đi cho biết chính xác những phép kiểm tra mà cây đã thực hiện, nhưng không tự trả lời:

- Vì sao dữ liệu có mối liên hệ đó?
- Nếu thay đổi một feature, kết quả có thay đổi trong thực tế không?
- Mẫu có nằm ngoài vùng dữ liệu mà mô hình đã học không?
- Dự đoán có công bằng giữa các nhóm không?
- Mô hình có ổn định khi huấn luyện lại không?

Để trả lời những câu hỏi này cần thêm phân tích dữ liệu, kiểm tra độ bền, đánh giá nhóm và kiến thức miền.

## 5. Diễn giải toàn bộ cây

**Diễn giải toàn cục** (*global interpretation*) xem xét cách toàn bộ cây phân vùng dữ liệu và sử dụng feature.

Một số thông tin cần xem:

- Feature nào xuất hiện ở root và các nút gần root?
- Có bao nhiêu nút, lá và luật?
- Độ sâu lớn nhất và độ sâu trung bình của các lá?
- Có nhiều lá chứa rất ít mẫu không?
- Các luật dự đoán lớp thiểu số có support đủ lớn không?
- Có các ngưỡng gần nhau lặp lại ở nhiều nhánh không?

### 5.1. Nút gốc không phải toàn bộ câu chuyện

Feature ở root thường tạo ra phép chia đầu tiên có mức giảm impurity lớn nhất trong các lựa chọn được thuật toán xem xét tại nút đó. Nó có ảnh hưởng đến toàn bộ hai nhánh phía dưới, nhưng không thể kết luận rằng đó là feature quan trọng nhất theo mọi định nghĩa hoặc có tác động nhân quả lớn nhất.

Một feature ở tầng sâu có thể rất quan trọng trong một phân khúc cụ thể dù ít ảnh hưởng đến toàn bộ tập dữ liệu. Nếu chỉ nhìn root, ta có thể bỏ qua các quy tắc cục bộ quan trọng.

### 5.2. Số luật và độ dài luật

Trong cây nhị phân có độ sâu tối đa $D$ (gốc có depth 0), số lá tối đa có thể đạt:

$$
L_{\max}=2^D.
$$

Số nút trong tối đa:

$$
I_{\max}=2^D-1.
$$

Đây là giới hạn của cây nhị phân đầy đủ, không phải mọi cây thực tế đều đạt mức này. Dù vậy, nó cho thấy số vùng và số luật có thể tăng theo cấp số nhân khi cho phép độ sâu tăng.

Độ dài đường đi tối đa là $D$ điều kiện. Một luật có 2–3 điều kiện thường dễ trao đổi hơn một luật cần 15–20 điều kiện, đặc biệt khi các điều kiện liên quan nhiều đơn vị đo hoặc feature khó giải thích.

### 5.3. Độ sâu và khả năng hiểu

Một cây nông có ít tầng, số đường đi ít và có thể trình bày trực quan. Một cây sâu có thể mô tả các tương tác phức tạp hơn, nhưng người đọc phải theo dõi nhiều nhánh và điều kiện.

Độ sâu không phải thước đo duy nhất của khả năng giải thích. Một cây độ sâu 5 nhưng có nhiều nhánh cân bằng vẫn có thể khó đọc hơn cây độ sâu 7 chỉ có một vài nhánh hoạt động. Nên xem cả:

- Tổng số nút và số lá.
- Số luật thực sự có support đáng kể.
- Độ dài từng luật.
- Số feature khác nhau được sử dụng.
- Tỷ lệ dữ liệu rơi vào các lá nhỏ.

### 5.4. Bảng kiểm kê luật

Một báo cáo toàn cục có thể lập bảng:

| Luật | Số điều kiện | Support | Purity | Lớp dự đoán |
| --- | ---: | ---: | ---: | --- |
| R1 | 2 | 18% | 91% | Hợp lệ |
| R2 | 4 | 6% | 78% | Rủi ro |
| R3 | 7 | 0,4% | 100% | Rủi ro |

Các con số chỉ là ví dụ. Luật R3 có purity 100% nhưng support 0,4%; không nên kết luận luật này đáng tin hơn R2. Một vài quan sát hiếm có thể tạo lá thuần tuyệt đối do cây đã chia quá sâu.

### 5.5. Không gian feature và ranh giới axis-aligned

Cây quyết định tiêu chuẩn chia từng feature một, tạo ranh giới song song với các trục tọa độ. Với hai feature, vùng lá thường là hình chữ nhật hoặc vùng được tạo từ giao của nhiều nửa mặt phẳng song song trục.

Nếu quy luật thật là:

$$
x_1+x_2>c,
$$

cây có thể cần nhiều ngưỡng trên $x_1$ và $x_2$ để xấp xỉ đường chéo. Điều này làm tăng số nút và độ sâu. Một cây sâu vì vậy có thể đang dùng nhiều luật nhỏ để mô tả một ranh giới đơn giản nhưng không song song với trục.

## 6. Vì sao cây sâu dễ overfit?

Overfitting xảy ra khi cây học quá sát những chi tiết của dữ liệu huấn luyện, bao gồm nhiễu và ngoại lệ, khiến hiệu năng trên dữ liệu mới giảm.

### 6.1. Tăng độ sâu làm tăng khả năng ghi nhớ

Khi cây được phép chia liên tục:

- Mỗi nút có thể cô lập các nhóm nhỏ hơn.
- Lá có thể chứa rất ít quan sát.
- Một số lá có thể trở nên thuần nhất hoàn toàn trên train.
- Các luật dài và đặc thù có thể mô tả nhiễu thay vì quy luật ổn định.

Một cây đủ sâu có thể tạo một lá cho từng mẫu huấn luyện hoặc gần như vậy. Accuracy train khi đó có thể đạt 100%, nhưng điều này không chứng minh mô hình học được quy luật tổng quát.

### 6.2. Ví dụ luật học từ nhiễu

Giả sử trong dữ liệu khách hàng có một khách hàng duy nhất:

- Thời gian sử dụng 17 tháng.
- Số lần khiếu nại 4.
- Một mã chiến dịch hiếm.
- Nhãn rời dịch vụ.

Một cây sâu có thể tạo nhiều phép chia để cô lập đúng quan sát đó. Luật cuối cùng có thể mô tả chính xác khách hàng trong train nhưng không có ý nghĩa với khách hàng mới.

Nếu mã chiến dịch chỉ tình cờ xuất hiện ở một mẫu, việc dùng nó trong luật có thể tạo ra một quy tắc dễ vỡ. Cần kiểm tra support và sự ổn định của luật qua các split.

### 6.3. Khoảng cách giữa train và validation

Một dấu hiệu overfit thường gặp:

| Mô hình | Accuracy train | Accuracy validation |
| --- | ---: | ---: |
| Cây nông | 0,84 | 0,82 |
| Cây vừa | 0,94 | 0,86 |
| Cây rất sâu | 1,00 | 0,78 |

Số liệu giả định cho thấy cây rất sâu ghi nhớ train nhưng tổng quát hóa kém hơn. Không phải mọi cây sâu đều overfit; đây là dấu hiệu cần đánh giá trên dữ liệu độc lập.

### 6.4. Cây sâu có thể tạo xác suất quá tự tin

Nếu lá chỉ chứa các mẫu của một lớp, tỷ lệ lớp thực nghiệm có thể bằng 1. Mô hình có thể trả về xác suất 1 cho lớp đó theo cách ước lượng của thư viện. Khi lá nhỏ, con số này rất nhạy với một vài mẫu và thường không nên được xem là xác suất đã hiệu chuẩn.

Vì vậy, ngoài accuracy, cần kiểm tra log loss, calibration và số mẫu tại lá. Có thể dùng phương pháp hiệu chuẩn trên tập validation phù hợp nếu xác suất được dùng cho quyết định.

## 7. Độ ổn định của luật khi dữ liệu thay đổi

Cây quyết định thường có độ biến động cao (*high variance*). Những thay đổi nhỏ trong dữ liệu huấn luyện có thể làm thay đổi feature được chọn ở một nút, kéo theo cấu trúc của nhiều nhánh phía dưới.

### 7.1. Vì sao cây không ổn định?

Giả sử hai feature có mức giảm impurity gần bằng nhau. Một thay đổi nhỏ trong mẫu có thể khiến feature A được chọn thay cho feature B tại root. Khi root thay đổi:

- Các mẫu được phân vào hai nhóm khác nhau.
- Những phép chia tiếp theo được học trên các nhóm mới.
- Nhiều luật và ngưỡng ở tầng sâu có thể thay đổi.

Do đó, hai cây có accuracy gần nhau vẫn có thể đưa ra các luật rất khác nhau.

### 7.2. Kiểm tra bằng nhiều lần chia dữ liệu

Có thể huấn luyện cây trên nhiều fold hoặc bootstrap sample, rồi so sánh:

- Feature xuất hiện ở root hoặc các tầng nông.
- Phân phối độ sâu và số lá.
- Ngưỡng chia của cùng một feature.
- Các luật có support lớn.
- Dự đoán của những mẫu quan trọng.
- Hiệu năng validation.

Nếu luật thay đổi mạnh giữa các lần fit, không nên trình bày một cây duy nhất như quy tắc ổn định của hệ thống. Có thể báo cáo những pattern lặp lại, mức biến động và các giới hạn.

### 7.3. Ổn định dự đoán khác ổn định cấu trúc

Hai cây có cấu trúc khác nhau vẫn có thể đưa ra dự đoán giống nhau trên phần lớn dữ liệu. Ngược lại, một thay đổi nhỏ trong cấu trúc gần ranh giới có thể làm đổi dự đoán của một nhóm mẫu.

Nên đo riêng:

- **Structural stability:** cấu trúc, feature, ngưỡng và luật có giữ ổn định không?
- **Prediction stability:** nhãn/xác suất dự đoán có thay đổi khi fit lại không?
- **Performance stability:** metric trên các split có dao động nhiều không?

Nếu mục tiêu là giải thích chính sách, structural stability quan trọng. Nếu mục tiêu là dự đoán, prediction stability và performance stability cũng cần được xem xét.

### 7.4. Độ ổn định của ngưỡng

Một ngưỡng như tỷ lệ nợ ≤ 0,45 có thể thay đổi thành 0,42 hoặc 0,49 qua các mẫu. Nếu ngưỡng thay đổi nhiều nhưng hiệu năng tương đương, không nên diễn giải một giá trị như ranh giới tự nhiên. Có thể báo cáo khoảng biến động của ngưỡng hoặc kiểm tra xem luật rộng hơn có ổn định không.

## 8. Giới hạn của feature importance trong cây quyết định

Nhiều thư viện cung cấp feature importance dựa trên tổng mức giảm impurity mà feature tạo ra qua các nút, có trọng số theo số mẫu đi qua nút. Chỉ số này hữu ích để mô tả cách cây đã sử dụng feature, nhưng có một số giới hạn.

### 8.1. Impurity-based importance

Với feature $j$, một dạng tổng quát của importance là tổng mức giảm impurity tại những nút dùng feature đó:

$$
I_j=\sum_{t:\,feature(t)=j}
\frac{N_t}{N}
\left[
Impurity(t)-\sum_{c\in children(t)}
\frac{N_c}{N_t}Impurity(c)
\right].
$$

Trong đó $N_t$ là số mẫu tại nút $t$, $N_c$ là số mẫu tại nút con. Các thư viện có thể chuẩn hóa tổng importance về 1.

Chỉ số này phản ánh mức giảm impurity mà cây đạt được trên train. Nó không phải mức đóng góp nhân quả, cũng không phải mức tăng accuracy nếu loại feature.

### 8.2. Thiên lệch với feature nhiều giá trị

Feature liên tục hoặc biến phân loại có nhiều giá trị có thể có nhiều ngưỡng chia ứng viên. Điều này tạo nhiều cơ hội tìm được một phép chia giảm impurity tốt ngay cả khi tín hiệu không bền vững. Vì thế impurity-based importance có thể ưu tiên một số feature có nhiều giá trị khác nhau.

### 8.3. Feature tương quan

Nếu hai feature tương quan mạnh, cây có thể chọn một feature ở một lần fit và feature kia ở lần fit khác. Importance có thể được chia hoặc dồn vào một trong hai feature tùy cấu trúc cây.

Do đó, feature importance thấp không nhất thiết có nghĩa feature không chứa thông tin; có thể thông tin của nó đã được feature tương quan khác đại diện.

### 8.4. Permutation importance

Permutation importance đo mức giảm hiệu năng khi xáo trộn giá trị của một feature trên tập đánh giá:

1. Đo metric gốc trên validation.
2. Xáo trộn một cột feature, giữ các cột khác.
3. Đo lại metric.
4. Chênh lệch metric là mức quan trọng theo phép thử đó.

Phương pháp này gần với câu hỏi “mô hình phụ thuộc vào feature này đến đâu trên tập đánh giá?”. Tuy nhiên:

- Feature tương quan có thể thay thế nhau, khiến xáo trộn một feature riêng lẻ đánh giá thấp tầm quan trọng.
- Xáo trộn có thể tạo tổ hợp feature không thực tế.
- Kết quả phụ thuộc metric, tập đánh giá và seed.
- Đây vẫn là phép đo phụ thuộc của mô hình, không phải quan hệ nhân quả.

Nếu cần đánh giá nhóm feature tương quan, có thể xem xét permutation theo nhóm hoặc các phân tích bổ sung phù hợp.

### 8.5. Không đồng nhất importance với lý do của một mẫu

Feature importance là thông tin toàn cục hoặc theo tập dữ liệu. Để giải thích một dự đoán cụ thể, hãy đọc decision path của mẫu. Không nên lấy ba feature importance cao nhất rồi khẳng định cả ba là lý do mô hình đưa ra dự đoán cho mọi mẫu.

## 9. Giới hạn của việc diễn giải cây sâu

### 9.1. Nhiều luật làm tăng gánh nặng nhận thức

Khi số lá tăng, người đọc phải hiểu nhiều điều kiện và trường hợp ngoại lệ hơn. Một cây có hàng trăm lá có thể vẫn xuất ra sơ đồ, nhưng sơ đồ đó không còn là tài liệu dễ đọc đối với người dùng nghiệp vụ.

Có thể phân biệt:

- **Computational interpretability:** có thể truy xuất chính xác điều kiện và đường đi của mô hình.
- **Human interpretability:** con người có thể hiểu, kiểm tra và sử dụng các điều kiện đó trong công việc.

Một cây sâu vẫn có thể minh bạch về mặt tính toán nhưng khó hiểu với con người.

### 9.2. Luật dài và phụ thuộc ngữ cảnh

Một luật có nhiều điều kiện có thể phụ thuộc vào những chi tiết hẹp của dữ liệu. Người đọc khó nhận biết điều kiện nào là quy luật bền vững, điều kiện nào chỉ giúp cô lập vài quan sát.

Hãy xem support, purity, độ ổn định qua split và ý nghĩa nghiệp vụ của từng điều kiện. Không nên chỉ chọn các luật có purity cao nhất.

### 9.3. Ranh giới theo trục có thể làm luật dài

Nếu dữ liệu có tương tác hoặc ranh giới chéo, cây cần nhiều phép chia một chiều để xấp xỉ. Điều này có thể tạo ra rất nhiều luật tương tự nhau. Một mô hình khác hoặc feature engineering phù hợp đôi khi diễn đạt quy luật ngắn hơn.

### 9.4. Dự đoán hằng trong mỗi lá và ngoại suy kém

Với cây hồi quy, dự đoán trong mỗi lá thường là một giá trị hằng (ví dụ trung bình mục tiêu trong lá). Với cây phân loại, xác suất cũng được gắn với phân phối lớp trong lá. Điều này tạo ra mô hình dạng từng đoạn (*piecewise constant*).

Khi đầu vào vượt ngoài vùng dữ liệu huấn luyện, cây vẫn đi theo một nhánh và trả về giá trị của lá cuối cùng. Nó không tự ngoại suy xu hướng tuyến tính ra ngoài phạm vi quan sát. Một cây sâu có thể tạo các vùng rất nhỏ, khiến dự đoán ngoài mẫu nhạy với vị trí rơi vào lá.

### 9.5. Ngưỡng không phải quy luật nhân quả

Một cây có thể chia tại tuổi ≤ 30 hoặc thu nhập ≤ một ngưỡng. Những ngưỡng này phụ thuộc dữ liệu, cách đo, feature có sẵn, cách lấy mẫu và cấu hình huấn luyện. Chúng không chứng minh rằng thay đổi tuổi hay thu nhập sẽ gây ra thay đổi nhãn.

### 9.6. Rủi ro công bằng và proxy

Một feature không nhạy cảm có thể đóng vai trò đại diện (*proxy*) cho thuộc tính nhạy cảm hoặc nhóm xã hội. Cây có thể tạo luật khác nhau giữa các nhóm ngay cả khi không đưa trực tiếp thuộc tính nhạy cảm vào mô hình.

Nếu dùng cây trong quyết định ảnh hưởng đến con người, cần kiểm tra:

- Hiệu năng và tỷ lệ sai lầm theo nhóm phù hợp.
- Các feature proxy và nguồn dữ liệu.
- Tác động của từng luật lên các nhóm.
- Quy trình khiếu nại, rà soát và can thiệp của con người.

Một luật dễ đọc không tự động công bằng hoặc hợp lệ về mặt nghiệp vụ.

### 9.7. Mô hình dễ giải thích không đồng nghĩa quyết định đúng

Một cây có thể được trình bày rất rõ nhưng học từ dữ liệu sai nhãn, feature không hợp lệ, mẫu thiên lệch hoặc phân phối đã thay đổi. Khả năng giải thích giúp kiểm tra mô hình, không thay thế việc đánh giá chất lượng và nguồn gốc dữ liệu.

## 10. Kiểm soát độ phức tạp trước khi cây quá sâu

Ta có thể hạn chế cây ngay trong quá trình phát triển (*pre-pruning*) hoặc cắt bớt các nhánh sau khi cây đã được xây dựng (*post-pruning*).

### 10.1. Giới hạn độ sâu — max_depth

max_depth đặt độ sâu tối đa của cây. Khi độ sâu bị giới hạn:

- Đường đi và luật có số điều kiện tối đa rõ ràng.
- Cây ít khả năng tạo lá cực nhỏ.
- Thời gian huấn luyện và số nút thường giảm.
- Một số tương tác phức tạp có thể không được mô hình hóa.

Chọn max_depth bằng validation hoặc cross-validation. Không có độ sâu tối ưu chung cho mọi bài toán.

### 10.2. Số mẫu tối thiểu để chia — min_samples_split

Một nút chỉ được phép chia nếu có ít nhất min_samples_split mẫu. Tham số này ngăn việc tiếp tục chia những nhóm quá nhỏ.

Giá trị lớn hơn thường tạo cây đơn giản hơn, nhưng nếu quá lớn có thể bỏ qua các nhóm nhỏ có ý nghĩa. Có thể đặt bằng số nguyên hoặc tỷ lệ của tập huấn luyện tùy thư viện.

### 10.3. Số mẫu tối thiểu tại lá — min_samples_leaf

min_samples_leaf yêu cầu mỗi lá phải có tối thiểu một số mẫu nhất định. Tham số này trực tiếp hạn chế các luật chỉ áp dụng cho một vài quan sát.

Ví dụ, min_samples_leaf=20 nghĩa là mỗi lá phải chứa ít nhất 20 mẫu huấn luyện trong cách triển khai tương ứng. Điều này giúp xác suất ở lá bớt cực đoan và luật có support tối thiểu, nhưng không bảo đảm calibration hoặc tính ổn định.

### 10.4. Giới hạn số lá — max_leaf_nodes

max_leaf_nodes giới hạn số vùng quyết định cuối cùng. Nó hữu ích khi yêu cầu nghiệp vụ đặt ra ngân sách số luật cần xem xét.

Giới hạn số lá không trực tiếp giới hạn độ dài từng luật; cây có thể vẫn có một số đường đi sâu. Vì thế cần xem cả số lá và độ sâu.

### 10.5. Giới hạn mức giảm impurity — min_impurity_decrease

Một phép chia chỉ được thực hiện nếu mức giảm impurity có trọng số đạt ngưỡng tối thiểu. Tham số này giúp bỏ các phép chia chỉ cải thiện rất ít trên train.

Nếu đặt quá cao, cây có thể bỏ qua những cải thiện nhỏ nhưng có ích; nếu quá thấp, cây có thể tiếp tục chia để khớp nhiễu. Cần chọn bằng validation.

### 10.6. So sánh các tham số pre-pruning

| Tham số | Kiểm soát | Tác động thường gặp |
| --- | --- | --- |
| max_depth | Độ sâu tối đa | Giới hạn độ dài luật và tương tác được biểu diễn. |
| min_samples_split | Số mẫu tối thiểu để chia nút | Ngăn chia những nút quá nhỏ. |
| min_samples_leaf | Số mẫu tối thiểu tại lá | Tăng support tối thiểu, giảm lá rất nhỏ. |
| max_leaf_nodes | Số lá tối đa | Giới hạn số vùng và luật. |
| min_impurity_decrease | Mức giảm impurity tối thiểu | Loại phép chia có cải thiện quá nhỏ. |

Các tham số có thể tương tác. Chẳng hạn min_samples_leaf lớn đã làm cây ít lá hơn, nên ảnh hưởng của max_depth có thể thay đổi. Nên thử một không gian tham số có chủ đích, không điều chỉnh từng tham số tách rời mà không xem kết quả tổng thể.

## 11. Cost-complexity pruning

### 11.1. Ý tưởng

Cost-complexity pruning cân bằng lỗi của cây với độ phức tạp số lá. Một dạng hàm mục tiêu:

$$
R_\alpha(T)=R(T)+\alpha|Leaves(T)|,
$$

trong đó:

- $R(T)$ là rủi ro/lỗi của cây theo định nghĩa pruning.
- $|Leaves(T)|$ là số lá.
- $\alpha\ge0$ là tham số phạt độ phức tạp.

Khi $\alpha$ tăng, cây có động lực loại bỏ nhiều nhánh hơn để giảm số lá. $\alpha=0$ thường tương ứng cây chưa bị cắt theo tiêu chí này; giá trị lớn có thể tạo cây rất nhỏ.

Trong scikit-learn, tham số ccp_alpha điều khiển minimal cost-complexity pruning. Hàm cost_complexity_pruning_path có thể trả về dãy alpha ứng viên và impurity tương ứng cho chuỗi cây con.

### 11.2. Chọn alpha

Không nên chọn alpha chỉ bằng cách xem cây nào ngắn nhất. Quy trình hợp lý:

1. Chia dữ liệu thành train và test độc lập.
2. Trên train, tạo pruning path để lấy các giá trị ccp_alpha ứng viên.
3. Dùng cross-validation trên train để đánh giá từng alpha.
4. Chọn alpha theo metric và yêu cầu độ phức tạp.
5. Fit mô hình cuối trên toàn bộ train với alpha đã chọn.
6. Đánh giá một lần trên test.
7. Kiểm tra số nút, số lá, độ sâu và các luật sau pruning.

Nếu cần giải thích, có thể chọn một cây đơn giản hơn trong vùng hiệu năng validation tương đương, thay vì chỉ chọn alpha có accuracy cao nhất với chênh lệch rất nhỏ.

### 11.3. Pre-pruning và post-pruning

| Cách làm | Ưu điểm | Hạn chế |
| --- | --- | --- |
| Pre-pruning | Giảm công việc xây cây; dễ giới hạn số luật ngay từ đầu. | Có thể dừng sớm trước khi một chuỗi chia hữu ích xuất hiện. |
| Post-pruning | Cho cây phát triển rồi loại nhánh không đáng giữ; đánh giá được nhiều mức phức tạp. | Cần xây cây ban đầu và chọn tham số pruning bằng validation. |

Hai cách có thể kết hợp. Ví dụ, giới hạn độ sâu cực đại để tránh cây quá lớn, sau đó dùng ccp_alpha để chọn mức cắt tỉa phù hợp.

### 11.4. Không chọn pruning trên test

Test phải đại diện cho dữ liệu chưa được dùng để lựa chọn mô hình. Nếu thử nhiều alpha rồi chọn alpha có test score cao nhất, test đã trở thành validation và kết quả báo cáo sẽ lạc quan.

Nếu dữ liệu ít, có thể dùng nested cross-validation để ước lượng hiệu năng của toàn bộ quy trình chọn tham số. Trong cách làm đơn giản hơn, giữ test riêng và chỉ dùng cross-validation trên train để chọn alpha.

## 12. Thực hành Python: xuất luật và truy vết đường đi

Ví dụ dùng dữ liệu Breast Cancer có sẵn trong scikit-learn để huấn luyện cây phân loại. Mục tiêu là quan sát sự khác nhau giữa cây chưa giới hạn và cây có pruning, sau đó xuất luật và giải thích một mẫu cụ thể.

~~~python
import numpy as np
from sklearn.datasets import load_breast_cancer
from sklearn.model_selection import train_test_split, GridSearchCV, StratifiedKFold
from sklearn.tree import (
    DecisionTreeClassifier,
    export_text,
)
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    log_loss,
)

data = load_breast_cancer()
X = data.data
y = data.target
feature_names = list(data.feature_names)
class_names = list(data.target_names)

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.25,
    random_state=42,
    stratify=y,
)

# Cay khong gioi han de quan sat muc do phuc tap.
deep_tree = DecisionTreeClassifier(random_state=42)
deep_tree.fit(X_train, y_train)

print("Deep tree depth:", deep_tree.get_depth())
print("Deep tree leaves:", deep_tree.get_n_leaves())
print("Train accuracy:", accuracy_score(y_train, deep_tree.predict(X_train)))
print("Test accuracy:", accuracy_score(y_test, deep_tree.predict(X_test)))

# Tao pruning path chi tu tap train.
path = deep_tree.cost_complexity_pruning_path(X_train, y_train)
candidate_alphas = np.unique(path.ccp_alphas)

# Loai alpha cuoi cung neu no tao cay chi con root.
if len(candidate_alphas) > 1:
    candidate_alphas = candidate_alphas[:-1]

cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
search = GridSearchCV(
    estimator=DecisionTreeClassifier(random_state=42),
    param_grid={"ccp_alpha": candidate_alphas},
    scoring="accuracy",
    cv=cv,
    n_jobs=-1,
)
search.fit(X_train, y_train)
pruned_tree = search.best_estimator_

print("Selected ccp_alpha:", search.best_params_["ccp_alpha"])
print("Pruned depth:", pruned_tree.get_depth())
print("Pruned leaves:", pruned_tree.get_n_leaves())
print("Train accuracy after pruning:",
      accuracy_score(y_train, pruned_tree.predict(X_train)))
print("Test accuracy after pruning:",
      accuracy_score(y_test, pruned_tree.predict(X_test)))

test_probabilities = pruned_tree.predict_proba(X_test)
print("Test log loss:",
      log_loss(y_test, test_probabilities, labels=pruned_tree.classes_))
print(classification_report(
    y_test,
    pruned_tree.predict(X_test),
    target_names=class_names,
))

# Xuat mot phan cay de quan sat; max_depth chi gioi han phan hien thi.
print(export_text(
    pruned_tree,
    feature_names=feature_names,
    max_depth=4,
))

# Truy vet duong di cua mot mau test dau tien.
sample = X_test[[0]]
node_indicator = pruned_tree.decision_path(sample)
node_ids = node_indicator.indices[
    node_indicator.indptr[0]:node_indicator.indptr[1]
]
leaf_id = int(pruned_tree.apply(sample)[0])
tree = pruned_tree.tree_

print("Sample prediction:",
      class_names[int(pruned_tree.predict(sample)[0])])
print("Leaf node:", leaf_id)

for position, node_id in enumerate(node_ids[:-1]):
    feature_id = tree.feature[node_id]
    threshold = tree.threshold[node_id]
    value = sample[0, feature_id]
    next_node = node_ids[position + 1]

    if next_node == tree.children_left[node_id]:
        operator = "<="
    else:
        operator = ">"

    print(
        f"{feature_names[feature_id]} "
        f"({value:.4f}) {operator} {threshold:.4f}"
    )

# Phan phoi lop tai la va so mau train trong la.
leaf_values = tree.value[leaf_id][0]
leaf_total = leaf_values.sum()
print("Leaf class values (library representation):", leaf_values)
print("Normalized leaf class values:", leaf_values / leaf_total)
print("Training samples in leaf:", tree.n_node_samples[leaf_id])
~~~

### 12.1. Đọc kết quả

- get_depth() và get_n_leaves() mô tả độ phức tạp cấu trúc.
- Train accuracy và test accuracy cho thấy khoảng cách giữa fit và tổng quát hóa.
- ccp_alpha được chọn bằng cross-validation trên train; test chỉ dùng để đánh giá cuối.
- export_text hiển thị các luật; max_depth trong hàm này chỉ giới hạn phần văn bản được in, không thay đổi cấu trúc cây đã huấn luyện.
- decision_path cho biết các node mà mẫu thực sự đi qua.
- tree.value tại lá cho biết phân phối lớp trong lá theo biểu diễn của thư viện.

Trong một số phiên bản scikit-learn, hình dạng/ý nghĩa chi tiết của tree.value có thể phụ thuộc cấu hình và phiên bản; hãy đối chiếu tài liệu phiên bản đang sử dụng khi diễn giải số đếm. Ví dụ này tập trung vào API cơ bản và không khẳng định một kết quả số cố định.

## 13. Những sai lầm thường gặp khi diễn giải cây

| Sai lầm | Vì sao gây hiểu nhầm? | Cách làm tốt hơn |
| --- | --- | --- |
| Chỉ đọc feature ở root | Bỏ qua các luật có ý nghĩa trong nhánh sâu hơn. | Xem toàn bộ cấu trúc, support và các luật quan trọng. |
| Coi ngưỡng chia là ranh giới tự nhiên | Ngưỡng phụ thuộc mẫu và cấu hình huấn luyện. | Kiểm tra độ ổn định qua split và ý nghĩa miền. |
| Coi purity 100% là bằng chứng chắc chắn | Lá có thể chỉ chứa một vài mẫu. | Đọc support, validation và độ ổn định. |
| Chỉ báo accuracy train | Cây sâu có thể ghi nhớ dữ liệu. | So sánh train/validation/test và kiểm tra gap. |
| Dùng một đường đi để giải thích toàn cây | Local explanation không đại diện global behavior. | Phân biệt giải thích theo mẫu với kiểm kê toàn bộ luật. |
| Coi feature importance là nhân quả | Importance chỉ phản ánh cách mô hình dùng feature. | Diễn giải như mức phụ thuộc của mô hình, không phải tác động nguyên nhân. |
| Coi importance thấp là feature vô ích | Feature tương quan có thể thay thế nhau. | Kiểm tra nhóm feature và độ ổn định qua lần fit. |
| Rút gọn luật mà không kiểm tra | Vùng áp dụng và dự đoán có thể thay đổi. | So sánh dự đoán trước/sau và xác minh trên validation. |
| Chọn ccp_alpha theo test | Test bị dùng để điều chỉnh mô hình. | Chọn bằng cross-validation trên train. |
| Chọn cây nông chỉ vì dễ đọc | Có thể bỏ sót tín hiệu quan trọng và giảm hiệu năng. | Cân bằng metric, độ phức tạp và nhu cầu giải thích. |
| Chọn cây sâu chỉ vì train score cao | Ghi nhớ nhiễu, luật mong manh. | Đánh giá khả năng tổng quát hóa và pruning. |
| Gọi luật là nguyên nhân | Cây học liên hệ thống kê từ dữ liệu quan sát. | Dùng ngôn ngữ “mô hình dự đoán theo điều kiện”, không khẳng định nhân quả. |
| Bỏ qua feature proxy và nhóm dữ liệu | Luật có thể tạo tác động khác nhau giữa nhóm. | Phân tích lỗi, fairness và nguồn dữ liệu theo nhóm. |

## 14. Bài tập tự luyện

### Bài 1 — Chuyển đường đi thành luật

Một cây phân loại có đường đi:

1. Tuổi tài khoản ≤ 90 ngày.
2. Số giao dịch trong 24 giờ > 12.
3. Tỷ lệ giao dịch quốc tế > 0,7.
4. Lá dự đoán Rủi ro cao.

a. Viết luật IF–THEN đầy đủ.

b. Mẫu có tuổi tài khoản 60 ngày, 15 giao dịch và tỷ lệ quốc tế 0,5 sẽ đến lá này không? Giải thích.

c. Nếu tỷ lệ quốc tế không xuất hiện trên đường đi của một mẫu khác, có thể kết luận feature đó không quan trọng toàn mô hình không?

### Bài 2 — Support và purity

Một lá có 50 mẫu: 35 mẫu thuộc lớp Rủi ro cao, 15 mẫu thuộc lớp Hợp lệ.

a. Tính support nếu tập huấn luyện có 2.000 mẫu.

b. Tính purity theo lớp dự đoán Rủi ro cao.

c. Nếu một lá khác có purity 100% nhưng chỉ có 2 mẫu, lá nào có bằng chứng rộng hơn? Vì sao?

### Bài 3 — Độ phức tạp cây

Một cây nhị phân có độ sâu tối đa $D=5$, gốc ở depth 0.

a. Số lá tối đa theo giới hạn cây đầy đủ là bao nhiêu?

b. Số nút trong tối đa là bao nhiêu?

c. Đường đi dài nhất có tối đa bao nhiêu điều kiện?

### Bài 4 — Nhận biết overfitting

Ba cây có kết quả giả định:

| Cây | Train accuracy | Validation accuracy | Số lá |
| --- | ---: | ---: | ---: |
| A | 0,83 | 0,81 | 6 |
| B | 0,95 | 0,86 | 22 |
| C | 1,00 | 0,77 | 90 |

a. Cây nào có dấu hiệu overfit rõ nhất?

b. Nếu B và A có hiệu năng gần nhau trong nhiều split, yếu tố nào giúp quyết định chọn cây?

c. Vì sao không nên chọn C chỉ vì train accuracy bằng 1?

### Bài 5 — Local và global explanation

Một mẫu đi qua các điều kiện ở root, node 3 và node 7 rồi đến lá. Feature X chỉ xuất hiện ở một nhánh khác của cây.

a. X có thuộc luật local của mẫu này không?

b. Có thể kết luận X không được mô hình sử dụng không?

c. Hãy nêu hai chỉ số hoặc thông tin nên xem để diễn giải toàn cục.

### Bài 6 — Feature importance

Hai feature A và B tương quan mạnh. Trong một lần fit, A có importance cao và B thấp; trong lần fit khác, kết quả đảo lại nhưng accuracy gần như không đổi.

Hãy giải thích hiện tượng và nêu một cách đánh giá bổ sung.

### Bài 7 — Chọn cách pruning

Một cây sâu có 120 lá. Validation cho thấy một số nhánh chỉ cải thiện rất ít; nhóm nghiệp vụ muốn mô hình có ít luật hơn nhưng hiệu năng không giảm đáng kể.

a. Pre-pruning và post-pruning khác nhau ở điểm nào?

b. Cost-complexity pruning điều chỉnh độ phức tạp bằng cách nào?

c. Dùng tập nào để chọn ccp_alpha và tập nào để báo cáo cuối?

### Bài 8 — Đánh giá cây hồi quy

Một lá của cây hồi quy chứa 25 căn nhà, giá thực tế dao động từ 1,8 đến 4,0 tỷ; giá trị dự đoán ở lá là 2,7 tỷ.

a. Diễn giải ý nghĩa của 2,7 tỷ.

b. Vì sao không thể kết luận mọi căn nhà trong lá đều có giá 2,7 tỷ?

c. Nêu hai thông tin bổ sung nên xem để hiểu độ phân tán và độ tin cậy của lá.

### Gợi ý tự đối chiếu

1. (a) IF tuổi tài khoản ≤ 90 ngày AND số giao dịch 24 giờ > 12 AND tỷ lệ giao dịch quốc tế > 0,7 THEN Rủi ro cao. (b) Không, vì 0,5 không thỏa điều kiện cuối. (c) Không; feature có thể được dùng ở nhánh khác.
2. (a) Support = 50/2.000 = 2,5%. (b) Purity = 35/50 = 70%. (c) Lá 50 mẫu có bằng chứng rộng hơn; lá 2 mẫu có purity 100% nhưng rất dễ biến động.
3. (a) $2^5=32$ lá. (b) $2^5-1=31$ nút trong. (c) Tối đa 5 điều kiện từ gốc đến lá.
4. (a) C: train hoàn hảo nhưng validation thấp nhất, nhiều lá. (b) Xem ổn định qua split, support của lá, độ phức tạp và nhu cầu giải thích. (c) Train score không đo khả năng tổng quát hóa.
5. (a) Không. (b) Không; X có thể xuất hiện ở nhánh khác. (c) Xem số lần xuất hiện/impurity importance, permutation importance trên validation và độ ổn định qua split.
6. Cây có thể thay thế một feature bằng feature tương quan khi chọn phép chia; importance bị phân bổ khác nhau nhưng dự đoán gần như giữ nguyên. Có thể kiểm tra permutation theo nhóm feature tương quan hoặc so sánh luật qua nhiều split.
7. (a) Pre-pruning ngăn chia trong lúc xây cây; post-pruning xây cây rồi loại nhánh. (b) Thêm penalty theo số lá vào rủi ro của cây. (c) Chọn alpha bằng cross-validation trên train; dùng test độc lập để báo cáo cuối.
8. (a) 2,7 tỷ là giá trị đại diện/dự đoán chung cho vùng lá theo tiêu chí huấn luyện. (b) Giá thực tế trong lá có phân tán. (c) Xem số mẫu, độ lệch chuẩn/phân vị, MAE/RMSE validation của các mẫu trong vùng.

## 15. Checklist khi diễn giải và kiểm soát cây

- [ ] Đã xác định đây là cây phân loại hay hồi quy?
- [ ] Đã đọc đúng điều kiện, ngưỡng và nhánh của từng nút?
- [ ] Đã viết luật theo đầy đủ các điều kiện trên đường đi?
- [ ] Đã phân biệt local explanation và global interpretation?
- [ ] Đã xem số mẫu, support, purity và phân phối mục tiêu tại lá?
- [ ] Đã kiểm tra các lá rất nhỏ và xác suất quá cực đoan?
- [ ] Đã xem số nút, số lá, độ sâu và độ dài luật?
- [ ] Đã so sánh train với validation/test để phát hiện overfitting?
- [ ] Đã kiểm tra độ ổn định của luật qua nhiều split hoặc bootstrap?
- [ ] Đã hiểu giới hạn của impurity-based và permutation importance?
- [ ] Đã chọn pre-pruning/post-pruning bằng validation phù hợp?
- [ ] ccp_alpha được chọn trên train/cross-validation, không chọn theo test?
- [ ] Nếu rút gọn luật, đã xác minh dự đoán và vùng áp dụng không bị thay đổi ngoài ý muốn?
- [ ] Đã kiểm tra tác động theo nhóm và khả năng có feature proxy?
- [ ] Đã tránh diễn giải luật thống kê như quan hệ nhân quả?

## 16. Tổng kết

Một đường đi từ gốc đến lá của cây quyết định có thể được viết thành luật IF–THEN. Luật mô tả chính xác những điều kiện mà mô hình kiểm tra cho một quan sát và kết quả tại lá. Khi diễn giải, cần đọc cả ngưỡng, số mẫu, support, purity và phân phối lớp hoặc giá trị mục tiêu ở lá.

Diễn giải local cho biết đường đi của một mẫu; diễn giải global xem toàn bộ cấu trúc, số luật, độ sâu và cách cây sử dụng feature. Cây sâu có thể tạo nhiều vùng nhỏ, luật dài, xác suất quá tự tin và cấu trúc không ổn định khi dữ liệu thay đổi. Feature importance cũng có giới hạn, đặc biệt khi feature có nhiều giá trị hoặc tương quan với nhau.

Giới hạn độ sâu, số mẫu tối thiểu ở nút/lá, số lá tối đa và cost-complexity pruning giúp kiểm soát độ phức tạp. Các tham số phải được chọn bằng validation hoặc cross-validation trên train, còn test giữ độc lập để đánh giá cuối cùng.

**Một cây dễ đọc không tự động là một mô hình tốt, công bằng hay có quan hệ nhân quả.** Cần đánh giá đồng thời hiệu năng ngoài mẫu, độ ổn định của luật, support của lá, tác động theo nhóm và mức phù hợp với quy trình nghiệp vụ trước khi sử dụng luật làm căn cứ quyết định.
