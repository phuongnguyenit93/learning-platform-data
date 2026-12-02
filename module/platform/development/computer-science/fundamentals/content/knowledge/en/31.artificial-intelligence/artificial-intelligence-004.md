# Dữ liệu, đặc trưng, nhãn, mô hình và tham số

Một chương trình truyền thống thường nhận đầu vào rồi thực hiện các quy tắc do lập trình viên viết. Trong nhiều bài toán trí tuệ nhân tạo (AI), đặc biệt là **học máy (machine learning)**, ta cung cấp dữ liệu và một cách học để hệ thống điều chỉnh quy tắc dự đoán. Muốn hiểu một hệ thống như vậy, trước hết cần phân biệt chính xác **dữ liệu**, **đặc trưng**, **nhãn**, **mô hình** và **tham số**.

Các khái niệm này nối tiếp kiến thức nền tảng khoa học máy tính: dữ liệu phải được **biểu diễn** bằng kiểu dữ liệu và cấu trúc phù hợp; thuật toán **xử lý** dữ liệu để tìm quy luật; chương trình **lưu trữ** mô hình và sử dụng mô hình để giải quyết bài toán thực tế. Sự phân biệt còn giúp ta nhận ra vì sao một mô hình có thể sai dù mã nguồn vẫn chạy đúng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chỉ ra một bản ghi dữ liệu, một đặc trưng đầu vào và nhãn cần dự đoán trong một bài toán cụ thể.
2. Phân biệt **mô hình** với **thuật toán huấn luyện**, **tham số học được** với **siêu tham số do người thiết kế chọn**.
3. Diễn giải đường đi từ dữ liệu thô đến dự đoán và giải thích vai trò của hàm mất mát.
4. Nhận diện một số nguy cơ thường gặp: nhãn sai, đặc trưng không sẵn có, rò rỉ dữ liệu, dữ liệu lệch và đánh giá thiếu tin cậy.
5. Đọc được một ví dụ mã Python nhỏ trong đó tham số mô hình được cập nhật từ dữ liệu.

## 1. Bức tranh tổng thể: từ ví dụ đến dự đoán

Giả sử cần xây dựng ứng dụng phân loại tin nhắn thành **bình thường** hoặc **rác**. Ta có những tin nhắn đã được gắn nhãn để làm ví dụ. Một phương pháp học máy có thể học mối liên hệ giữa đặc điểm của tin nhắn và nhãn, rồi dự đoán nhãn cho tin nhắn mới.

~~~mermaid
flowchart TD
    A["Tin nhắn đã thu thập"] --> B["Trích xuất đặc trưng"]
    B --> C["Đặc trưng X"]
    D["Nhãn đúng y"] --> E["Huấn luyện"]
    C --> E
    E --> F["Mô hình với tham số đã học"]
    G["Tin nhắn mới"] --> H["Trích xuất đặc trưng theo cùng quy tắc"]
    H --> I["Đặc trưng x mới"]
    I --> J["Mô hình dự đoán"]
    F --> J
    J --> K["Nhãn dự đoán"]
~~~

Ở đây có **hai thời điểm khác nhau**:

- **Huấn luyện (training):** hệ thống nhìn thấy các đầu vào và câu trả lời mẫu (nhãn), từ đó điều chỉnh tham số.
- **Suy luận hoặc dự đoán (inference):** hệ thống nhận một đầu vào mới, áp dụng cách biểu diễn đặc trưng đã thống nhất và dùng tham số đã học để đưa ra kết quả. Nhãn thực của đầu vào mới thường chưa biết ở thời điểm dự đoán.

Không phải mọi AI đều học theo cách này. Chẳng hạn, hệ chuyên gia có thể sử dụng các quy tắc viết sẵn; học không giám sát có thể tìm nhóm trong dữ liệu không có nhãn. Tuy nhiên, bộ từ vựng trên là nền tảng để hiểu phần lớn hệ thống học máy hiện đại.

## 2. Dữ liệu: các quan sát mà chương trình có thể xử lý

**Dữ liệu (data)** là thông tin được ghi lại và biểu diễn để máy tính lưu trữ, truyền tải hoặc tính toán. Một **mẫu** hoặc **quan sát** (sample/observation) có thể là một tin nhắn, giao dịch, hình ảnh, đoạn âm thanh hay bản ghi đo lường. **Tập dữ liệu (dataset)** là một tập hợp nhiều mẫu.

Xét tập dữ liệu minh họa do ta tự tạo sau. Hai cột đầu vào được mã hóa theo quy ước **1 = có**, **0 = không**. Nhãn **1** biểu thị tin nhắn rác, **0** biểu thị bình thường.

| Mẫu | Nội dung rút gọn | Có liên kết? \(x_1\) | Có cụm “miễn phí”? \(x_2\) | Nhãn \(y\) |
|---|---|---:|---:|---:|
| T1 | “Họp nhóm lúc 9 giờ nhé” | 0 | 0 | 0 |
| T2 | “Nhận quà miễn phí tại đường dẫn này” | 1 | 1 | 1 |
| T3 | “Mình gửi tài liệu qua đường dẫn này” | 1 | 0 | 0 |
| T4 | “Ưu đãi miễn phí hôm nay” | 0 | 1 | 1 |

Mỗi hàng là **một mẫu**. Văn bản gốc là **dữ liệu thô**; các cột \(x_1, x_2\) là một cách **biểu diễn dữ liệu thành đặc trưng**; cột \(y\) là **nhãn mục tiêu**. Trong thực tế, nhãn của một tin nhắn phải dựa vào quy tắc phân loại và bằng chứng đáng tin cậy, chứ không chỉ dựa vào việc nó có từ “miễn phí”.

Với tập dữ liệu nhỏ này, ta có thể viết:

\[
X=\begin{bmatrix}
0&0\\
1&1\\
1&0\\
0&1
\end{bmatrix},
\qquad
y=\begin{bmatrix}0\\1\\0\\1\end{bmatrix}.
\]

Trong đó:

- \(X\) là **ma trận đặc trưng**: mỗi hàng tương ứng một mẫu, mỗi cột tương ứng một đặc trưng.
- \(y\) là **vectơ nhãn**: phần tử thứ \(i\) là câu trả lời cần dự đoán cho mẫu thứ \(i\).
- Nếu có \(n\) mẫu và \(d\) đặc trưng số, \(X\) thường có kích thước \(n\times d\), còn \(y\) chứa \(n\) nhãn. Ký hiệu này mô tả trường hợp dữ liệu dạng bảng; dữ liệu ảnh, chuỗi hay đồ thị có thể có cấu trúc phức tạp hơn.

**Điểm cần nhớ:** dữ liệu không đồng nghĩa với đặc trưng. Một bức ảnh gốc là dữ liệu; các giá trị điểm ảnh, cạnh, hình dạng hoặc vectơ biểu diễn ảnh là những dạng đặc trưng mà mô hình có thể sử dụng.

### Dữ liệu có thể xuất hiện ở nhiều dạng

| Dạng dữ liệu | Ví dụ một mẫu | Cách biểu diễn cho mô hình |
|---|---|---|
| Dạng bảng | Một giao dịch ngân hàng | Số tiền, giờ giao dịch, loại giao dịch |
| Văn bản | Một tin nhắn | Từ khóa, tần suất từ, vectơ embedding |
| Hình ảnh | Một ảnh sản phẩm | Giá trị pixel hoặc embedding hình ảnh |
| Âm thanh | Một đoạn lời nói | Dãy mẫu sóng, phổ tần hoặc embedding |
| Chuỗi thời gian | Lượng điện theo giờ | Những giá trị gần đây, mùa vụ, xu hướng |
| Đồ thị | Quan hệ giữa các tài khoản | Đỉnh, cạnh và đặc trưng của đỉnh/cạnh |

Máy tính cần biểu diễn cụ thể để tính toán, nhưng **dạng biểu diễn nào phù hợp** còn phụ thuộc vào bài toán, mô hình và tài nguyên xử lý. Không có một tập đặc trưng tối ưu cho mọi trường hợp.

## 3. Đặc trưng: thông tin được đưa vào mô hình

**Đặc trưng (feature)** là một đại lượng hoặc biểu diễn của đầu vào mà mô hình dùng để đưa ra dự đoán. Với tin nhắn T2 ở trên, vectơ đặc trưng là:

\[
x=(x_1,x_2)=(1,1).
\]

**Thiết kế đặc trưng (feature engineering)** là quá trình chọn, tạo và biến đổi các tín hiệu từ dữ liệu thô thành dạng hữu ích. Ví dụ:

- **Số:** tuổi của một thiết bị, số lần đăng nhập lỗi, diện tích căn nhà.
- **Nhị phân:** tin nhắn có chứa liên kết hay không.
- **Phân loại:** loại thiết bị là điện thoại, máy tính bảng hay máy tính.
- **Văn bản:** chuyển chuỗi ký tự thành các chỉ số từ, tần suất từ hoặc vectơ embedding.
- **Ngày giờ:** chuyển dấu thời gian thành giờ trong ngày, ngày trong tuần hoặc khoảng thời gian đã trôi qua.

Với đặc trưng phân loại, không nên gán mã số tùy tiện như “Android = 1, iOS = 2, khác = 3” rồi mặc nhiên coi khoảng cách giữa các mã có ý nghĩa. Có thể dùng **one-hot encoding** hoặc một dạng biểu diễn phù hợp hơn. Với dữ liệu số có thang đo chênh lệch lớn, có thể cần **chuẩn hóa** hoặc **đưa về cùng thang đo**.

Ở mạng nơ-ron, một số đặc trưng được **mô hình tự học** từ dữ liệu thô; người phát triển không nhất thiết phải tự định nghĩa mọi đặc trưng. Tuy vậy, vẫn phải xác định chính xác **đầu vào nào có sẵn** lúc hệ thống vận hành.

### Ba câu hỏi trước khi chọn đặc trưng

1. **Có liên quan đến mục tiêu không?** Số lần đăng nhập thất bại có thể hữu ích để phát hiện đăng nhập bất thường; màu nền trang đăng nhập có thể không hữu ích.
2. **Có biết tại thời điểm dự đoán không?** Nếu dự đoán giao hàng trễ trước khi xe khởi hành, “thời điểm giao hàng thực tế” không thể là đặc trưng đầu vào.
3. **Có đáng tin cậy và nhất quán không?** Cùng một cột “giá” phải thống nhất đơn vị; dữ liệu thiếu phải được xử lý nhất quán.

Đặc trưng có tương quan với nhãn **không có nghĩa** nó là nguyên nhân tạo ra nhãn. Một mô hình lọc rác có thể học nhầm dấu hiệu ngẫu nhiên trong dữ liệu huấn luyện và dự đoán sai khi bối cảnh thay đổi.

## 4. Nhãn: câu trả lời hoặc mục tiêu cần học

**Nhãn (label/target)** là giá trị mục tiêu mà mô hình được yêu cầu dự đoán trong bài toán **học có giám sát (supervised learning)**.

| Bài toán | Đặc trưng đầu vào \(x\) | Nhãn hoặc mục tiêu \(y\) | Loại bài toán |
|---|---|---|---|
| Lọc thư rác | Nội dung, liên kết, người gửi | Rác / bình thường | Phân loại nhị phân |
| Nhận diện loại tài liệu | Nội dung văn bản | Hợp đồng / hóa đơn / hồ sơ... | Phân loại nhiều lớp |
| Ước tính giá nhà | Diện tích, vị trí, tình trạng | Giá bán thực tế | Hồi quy |
| Dự đoán thời gian giao hàng | Khoảng cách, giờ xuất phát, thời tiết dự báo | Số phút giao hàng thực tế | Hồi quy |

**Phân loại (classification)** dự đoán một lớp trong tập lớp định trước; **hồi quy (regression)** dự đoán một giá trị số. Nhãn của bài toán phân loại có thể được lưu dưới dạng số, nhưng số đó thường chỉ là **mã của lớp**, không phải đại lượng liên tục.

Nhãn không tự nhiên luôn chính xác. Một thư có thể bị gắn nhầm là rác, hai người đánh giá có thể bất đồng, hoặc giá bán ghi trong dữ liệu có thể không phản ánh điều kiện của thời điểm dự đoán. Vì vậy cần xác định:

- **Nguồn nhãn:** người đánh giá, kết quả đo lường, phản hồi người dùng, hệ thống nghiệp vụ...
- **Tiêu chí gắn nhãn:** thế nào là “rác”, “gian lận”, “giao hàng trễ”?
- **Thời điểm nhãn xuất hiện:** ví dụ thời gian giao hàng chỉ có sau khi giao hàng xong.
- **Chất lượng nhãn:** tỷ lệ nhãn thiếu, sai, mâu thuẫn hoặc chưa được xác minh.

### Có phải bài toán AI nào cũng cần nhãn?

Không. Với **học không giám sát (unsupervised learning)**, dữ liệu đầu vào không đi kèm nhãn mục tiêu như trên; thuật toán có thể tìm các nhóm hoặc cấu trúc tiềm ẩn. Với **tự giám sát (self-supervised learning)**, mục tiêu học có thể được tạo ngay từ dữ liệu, chẳng hạn dự đoán phần tiếp theo của một chuỗi văn bản. Vì thế, khi phân tích bài toán, phải hỏi: **mô hình được dạy bằng tín hiệu mục tiêu nào?**

## 5. Mô hình: hàm biến đầu vào thành dự đoán

**Mô hình (model)** là biểu diễn toán học hoặc tính toán của mối liên hệ giữa đầu vào và đầu ra. Viết khái quát:

\[
\hat y=f_{\theta}(x).
\]

Trong đó:

- \(x\): đặc trưng của mẫu mới.
- \(f\): cấu trúc phép tính mà mô hình thực hiện.
- \(\theta\) (theta): các **tham số** của mô hình.
- \(\hat y\) (đọc là “y mũ”): giá trị **dự đoán**, có thể khác nhãn thực \(y\).

Ví dụ rất đơn giản là mô hình hồi quy tuyến tính:

\[
\hat y = wx+b.
\]

Với bài toán ước tính giá nhà từ diện tích, \(x\) là diện tích, \(w\) là hệ số gắn với diện tích và \(b\) là độ lệch. Đây là mô hình chỉ có hai tham số. Những mô hình phức tạp, như mạng nơ-ron, có thể chứa rất nhiều trọng số và độ lệch, nhưng ý tưởng chung vẫn là **dùng tham số đã học để tính đầu ra**.

### Ví dụ mô hình phân loại tin nhắn

Giả sử mô hình tính một **điểm số** từ hai đặc trưng trong bảng:

\[
z=b+w_1x_1+w_2x_2.
\]

Để biến điểm số thành một giá trị trong khoảng từ 0 đến 1, mô hình hồi quy logistic dùng hàm:

\[
p=\sigma(z)=\frac{1}{1+e^{-z}}.
\]

Với một bộ tham số **giả định đã học** là \(b=-1{,}5\), \(w_1=0{,}8\), \(w_2=1{,}8\), tin nhắn có liên kết và cụm “miễn phí” cho:

\[
z=-1{,}5+0{,}8(1)+1{,}8(1)=1{,}1,
\qquad
p\approx0{,}75.
\]

Nếu quy tắc quyết định dùng ngưỡng \(0{,}5\), mô hình dự đoán lớp **rác**. Giá trị \(p\) được dùng như xác suất ước lượng trong mô hình logistic, nhưng không nên mặc định mọi xác suất dự đoán đều đã được **hiệu chuẩn** tốt trên dữ liệu thực tế. Đây chỉ là ví dụ tính toán; bốn tin nhắn minh họa không đủ để khẳng định mô hình dùng được trong thực tế.

Trong ứng dụng khác, cùng một giá trị đầu ra có thể được dùng để **xếp hạng** hoặc chuyển thành hành động theo ngưỡng khác. Cấu trúc mô hình, tham số và quy tắc ra quyết định là những thành phần cần phân biệt.

## 6. Tham số được học như thế nào?

**Tham số mô hình (parameters)** là các giá trị mà quá trình huấn luyện điều chỉnh dựa trên dữ liệu. Ở hai ví dụ trên, chúng là \(w,b\) hoặc \(w_1,w_2,b\). Với mạng nơ-ron, chúng thường là các **trọng số (weights)** và **độ lệch (biases)**.

Để học tham số, ta cần một thước đo sai lệch giữa kết quả dự đoán \(\hat y\) và nhãn thực \(y\), gọi là **hàm mất mát (loss function)**. Với hồi quy, một lựa chọn phổ biến là **sai số bình phương trung bình**:

\[
L(w,b)=\frac{1}{n}\sum_{i=1}^{n}\big(wx_i+b-y_i\big)^2.
\]

Thuật toán tối ưu tìm các tham số khiến mất mát nhỏ hơn trên tập huấn luyện. Ví dụ, **gradient descent** cập nhật tham số theo chiều ngược với đạo hàm của mất mát:

\[
\theta_{\text{mới}}=\theta_{\text{cũ}}-\eta\nabla_{\theta}L.
\]

Ở đây \(\eta\) là **tốc độ học (learning rate)**. Nó do người thiết kế quy trình huấn luyện đặt hoặc điều chỉnh; nó **không** phải tham số dự đoán của mô hình hồi quy tuyến tính.

### Ví dụ chạy được bằng Python thuần: học giá nhà từ diện tích

Giả sử có dữ liệu tổng hợp sau, trong đó giá được đo bằng **tỷ đồng**, diện tích bằng **m²**. Những giá trị được tạo để minh họa một quan hệ tuyến tính lý tưởng; giá nhà thực tế còn phụ thuộc nhiều yếu tố khác.

| Diện tích (m²) | Giá thực \(y\) (tỷ đồng) |
|---:|---:|
| 40 | 1,7 |
| 50 | 2,0 |
| 60 | 2,3 |
| 70 | 2,6 |
| 80 | 2,9 |

Ta chuẩn hóa đơn giản diện tích bằng cách chia cho 100, tức là \(x=\text{diện tích}/100\). Khi đó mô hình là \(\hat y=wx+b\). Đoạn mã sau dùng gradient descent để học **chính hai tham số \(w,b\)**, không cần thư viện học máy:

~~~python
# Dữ liệu tổng hợp: (diện tích m2, giá tỷ đồng)
du_lieu = [
    (40, 1.7),
    (50, 2.0),
    (60, 2.3),
    (70, 2.6),
    (80, 2.9),
]

x_train = [dien_tich / 100 for dien_tich, _ in du_lieu]
y_train = [gia for _, gia in du_lieu]

# Tham số ban đầu của mô hình
w, b = 0.0, 0.0

# Siêu tham số của quá trình học
toc_do_hoc = 0.1
so_vong_lap = 12000
n = len(x_train)

for _ in range(so_vong_lap):
    dao_ham_w = 0.0
    dao_ham_b = 0.0

    for x, y in zip(x_train, y_train):
        y_du_doan = w * x + b
        sai_so = y_du_doan - y
        dao_ham_w += 2 * sai_so * x / n
        dao_ham_b += 2 * sai_so / n

    w -= toc_do_hoc * dao_ham_w
    b -= toc_do_hoc * dao_ham_b

dien_tich_moi = 75
x_moi = dien_tich_moi / 100  # Cùng phép biến đổi lúc huấn luyện
gia_du_doan = w * x_moi + b

print(f"Tham số học được: w={w:.3f}, b={b:.3f}")
print(f"Giá ước tính: {gia_du_doan:.3f} tỷ đồng")
~~~

Với dữ liệu tổng hợp này, tham số tiến gần \(w=3\) và \(b=0{,}5\), nên căn nhà 75 m² được ước tính khoảng \(3\times0{,}75+0{,}5=2{,}75\) tỷ đồng. Hãy chú ý:

1. **Diện tích và giá** trong dữ liệu huấn luyện lần lượt đóng vai trò **đặc trưng \(x\)** và **nhãn \(y\)**.
2. **Dạng hàm** \(\hat y=wx+b\) được chọn trước; **\(w,b\)** ban đầu chưa biết và được điều chỉnh qua các vòng lặp.
3. **Tốc độ học** và **số vòng lặp** là lựa chọn của người triển khai, không phải hai tham số được mô hình dùng như đặc trưng của căn nhà.
4. Khi có căn nhà mới, ta **không biết trước giá thực**. Chỉ diện tích sau biến đổi và tham số đã học được sử dụng để dự đoán.

Ví dụ cố ý học trên toàn bộ dữ liệu tổng hợp để nhìn rõ cơ chế cập nhật. Trong hệ thống thực, **không được coi sai số trên chính tập đã huấn luyện là bằng chứng đủ về chất lượng dự đoán**.

## 7. Phân biệt tham số, siêu tham số và dữ liệu

Các tên gọi gần nhau nhưng trả lời những câu hỏi khác nhau:

| Thành phần | Câu hỏi nó trả lời | Ví dụ | Được xác định bằng cách nào? |
|---|---|---|---|
| Dữ liệu đầu vào | Ta quan sát điều gì? | Diện tích 75 m² | Thu thập từ trường hợp cụ thể |
| Đặc trưng | Mô hình nhận biểu diễn nào? | Diện tích / 100 = 0,75 | Thiết kế hoặc được học thông qua kiến trúc |
| Nhãn | Đáp án mục tiêu là gì? | Giá bán thực tế 2,8 tỷ | Đo lường hoặc gắn nhãn |
| Mô hình | Quan hệ tính toán có dạng gì? | \(\hat y=wx+b\) | Lựa chọn cấu trúc/kiến trúc |
| Tham số | Quan hệ đó dùng hệ số nào? | \(w\approx3,\ b\approx0{,}5\) | Thuật toán huấn luyện học từ dữ liệu |
| Siêu tham số | Huấn luyện/ra quyết định được cấu hình ra sao? | Tốc độ học, số vòng lặp, độ sâu cây, ngưỡng phân loại | Người thiết kế chọn hoặc điều chỉnh qua tập validation |
| Dự đoán | Mô hình trả lời gì cho mẫu mới? | Giá ước tính 2,75 tỷ | Tính từ đầu vào và tham số đã học |

Một cách tự kiểm tra: **nếu thay đổi bộ dữ liệu huấn luyện, giá trị nào có thể được học lại?** Đó thường là tham số. **Nếu phải chọn trước cách học hoặc mức độ phức tạp của mô hình**, ta thường đang chọn siêu tham số. Trong một số phương pháp tự động, siêu tham số cũng được tìm bằng thuật toán, nhưng vai trò của chúng vẫn khác với tham số dùng trực tiếp trong phép dự đoán.

## 8. Quy trình làm việc với dữ liệu trong một hệ thống học máy

Một mô hình học tốt trên dữ liệu đã thấy chưa chắc dự đoán tốt với dữ liệu mới. Vì vậy, quy trình thường có các bước:

1. **Xác định bài toán và thời điểm dự đoán.** Ví dụ: dự đoán thư rác ngay khi thư đến, trước khi người nhận mở thư.
2. **Thu thập và xác định nhãn.** Đảm bảo dữ liệu đại diện cho tình huống vận hành và nhãn có quy tắc rõ ràng.
3. **Chia dữ liệu để đánh giá.** Tập **train** dùng học tham số; **validation** dùng chọn mô hình và siêu tham số; **test** dành để đánh giá cuối cùng trên dữ liệu chưa sử dụng cho các quyết định huấn luyện/chọn lựa.
4. **Học các phép tiền xử lý từ train**, chẳng hạn thống kê để điền dữ liệu thiếu, giá trị trung bình/độ lệch chuẩn để chuẩn hóa, hay từ điển mã hóa. Sau đó dùng **chính các phép biến đổi đã học từ train** để xử lý validation, test và đầu vào mới.
5. **Huấn luyện và chọn cấu hình** theo mục tiêu, kiểm tra lỗi trên validation.
6. **Đánh giá trên test**, phân tích những nhóm trường hợp dự đoán sai và điều kiện áp dụng.
7. **Triển khai suy luận**, theo dõi chất lượng khi dữ liệu thực tế thay đổi và cập nhật khi cần.

Tỉ lệ chia không cố định cho mọi bài toán. Cách chia phải tôn trọng cấu trúc dữ liệu: các bản ghi gần như trùng lặp của cùng một người hoặc cùng một tài liệu cần được xử lý để tránh lộ thông tin giữa các tập; bài toán dự báo theo thời gian thường cần **đánh giá theo thứ tự thời gian**, thay vì trộn ngẫu nhiên dữ liệu quá khứ và tương lai.

### Đánh giá khác nhau theo mục tiêu

Với hồi quy, có thể đo **MAE** (sai số tuyệt đối trung bình) hoặc **RMSE** (căn sai số bình phương trung bình), có cùng đơn vị với đại lượng dự đoán. Với phân loại, một số khái niệm là:

- **TP (true positive):** tin nhắn rác được dự đoán là rác.
- **FP (false positive):** tin nhắn bình thường bị dự đoán nhầm là rác.
- **FN (false negative):** tin nhắn rác bị bỏ sót.
- **TN (true negative):** tin nhắn bình thường được dự đoán đúng.

Các thước đo thường gặp:

\[
\text{Precision}=\frac{TP}{TP+FP},\qquad
\text{Recall}=\frac{TP}{TP+FN}.
\]

**Precision** trả lời: trong các tin bị đánh dấu là rác, có bao nhiêu tin thật sự rác? **Recall** trả lời: trong các tin rác thực tế, mô hình phát hiện được bao nhiêu? Chúng có thể tạo ra sự đánh đổi khi thay đổi ngưỡng phân loại.

Ví dụ, nếu có \(TP=18\), \(FP=2\), \(FN=7\), \(TN=73\), thì precision là \(18/(18+2)=90\%\), recall là \(18/(18+7)=72\%\), accuracy là \((18+73)/100=91\%\). Không có một chỉ số nào đủ cho mọi yêu cầu sản phẩm. Nếu 99% tin nhắn là bình thường, mô hình luôn đoán “bình thường” vẫn đạt 99% accuracy nhưng **không phát hiện được tin rác nào**.

## 9. Các lỗi dễ gặp khi biến dữ liệu thành mô hình

### 9.1. Rò rỉ dữ liệu (data leakage)

Rò rỉ xảy ra khi thông tin không được phép có ở thời điểm dự đoán, hoặc thông tin từ validation/test, lọt vào quá trình tạo đặc trưng, học hoặc lựa chọn mô hình. Ví dụ:

- Dùng **kết quả khiếu nại sau giao hàng** để dự đoán một đơn sẽ giao trễ **trước lúc giao**.
- Tính trung bình, độ lệch chuẩn để chuẩn hóa bằng **toàn bộ dữ liệu gồm cả test**, thay vì chỉ từ train.
- Đưa cùng một văn bản hoặc các bản sao gần giống của nó vào cả train và test, khiến kết quả đánh giá quá lạc quan.

Khi đó mô hình có thể đạt điểm kiểm tra cao nhưng thất bại trong hệ thống thật. Quy tắc thực hành là: **mọi dữ liệu và phép biến đổi dùng ở lúc dự đoán phải khả dụng đúng vào lúc dự đoán**, và việc chọn mô hình không được nhìn trộm tập test.

### 9.2. Nhãn nhiễu, dữ liệu thiếu hoặc không đại diện

Nếu thư rác bị gắn nhãn sai hoặc tập huấn luyện chỉ chứa một loại ngôn ngữ, mô hình khó học được hành vi mong muốn trên các loại thư khác. Với dữ liệu thiếu, cần quyết định khi nào được điền giá trị, khi nào phải báo thiếu thông tin và có nên thêm đặc trưng đánh dấu việc thiếu dữ liệu hay không.

Nếu dữ liệu có nhóm khách hàng, thiết bị, vùng miền hoặc thời kỳ khác nhau, cần đánh giá hiệu năng **theo những nhóm phù hợp** để phát hiện sai lệch. Việc thu thập dữ liệu cũng phải tôn trọng quyền riêng tư và phạm vi sử dụng dữ liệu được phép.

### 9.3. Học thuộc thay vì khái quát hóa

**Overfitting (quá khớp)** xảy ra khi mô hình phù hợp quá mức với tập huấn luyện, kể cả nhiễu hay các mẫu ngẫu nhiên, nên dự đoán kém trên mẫu mới. Ngược lại, **underfitting (chưa khớp)** xảy ra khi mô hình quá đơn giản hoặc chưa học đủ để nắm được quy luật cần thiết. Chỉ nhìn loss trên tập train không đủ để phân biệt chất lượng thực tế; phải so sánh trên dữ liệu chưa dùng huấn luyện.

### 9.4. Phân phối dữ liệu thay đổi (data drift)

Từ ngữ trong thư rác, hành vi giao dịch hoặc điều kiện thị trường có thể thay đổi theo thời gian. Một mô hình từng tốt có thể dần kém hiệu quả. Cần giám sát đầu vào, chất lượng dự đoán, tỷ lệ lỗi và cơ chế cập nhật theo dữ liệu mới khi phù hợp.

## 10. Liên hệ với AI tạo sinh và mô hình ngôn ngữ

Không nên hiểu “nhãn” chỉ là nhãn do con người gắn thủ công. Khi huấn luyện một mô hình ngôn ngữ theo mục tiêu **dự đoán token tiếp theo**, một chuỗi văn bản có thể tạo ra rất nhiều cặp **đầu vào – mục tiêu**. Chẳng hạn, từ chuỗi “Hôm nay trời đẹp”, phần đầu “Hôm nay trời” là ngữ cảnh và “đẹp” có thể là mục tiêu ở một bước dự đoán (trong hệ thống thực, token không nhất thiết trùng với từng từ).

Mô hình ngôn ngữ dùng cách biểu diễn token và các **tham số được học** để tính phân phối cho token tiếp theo. Quá trình sinh văn bản lặp lại việc chọn token dựa trên phân phối đó. Những hệ thống AI tạo sinh còn có thể trải qua các giai đoạn huấn luyện khác với các tín hiệu mục tiêu khác nhau.

Như vậy, cùng bộ khái niệm **dữ liệu → biểu diễn đầu vào → mục tiêu học → mô hình → tham số → dự đoán** vẫn có ích, dù cấu trúc dữ liệu và mô hình phức tạp hơn nhiều so với hồi quy tuyến tính.

## 11. Tình huống luyện tập

**Tình huống 1 — Dự đoán giao hàng trễ.** Bạn có thời gian dự kiến xuất phát, khoảng cách, thời tiết dự báo và thời điểm giao hàng thực tế. Hãy xác định đặc trưng và nhãn nếu dự đoán ngay trước khi xe khởi hành.

<details>
<summary>Gợi ý lời giải</summary>

Đặc trưng có thể gồm giờ xuất phát, khoảng cách, thời tiết dự báo được biết ở thời điểm xuất phát. Nhãn có thể là “trễ/đúng hẹn” được xác định từ thời điểm giao hàng thực tế so với cam kết. Thời điểm giao hàng thực tế chỉ dùng để tạo nhãn sau sự kiện, không được đưa vào đặc trưng dự đoán trước chuyến đi.

</details>

**Tình huống 2 — Nhóm khách hàng.** Có dữ liệu về tần suất mua hàng và tổng chi tiêu, nhưng chưa có nhóm nào được gắn nhãn. Bài toán “tìm các nhóm khách hàng có hành vi tương tự” có cần nhãn giám sát không?

<details>
<summary>Gợi ý lời giải</summary>

Không nhất thiết. Đây là ví dụ của bài toán phân cụm trong học không giám sát: các giá trị hành vi là đầu vào, còn nhóm có thể do thuật toán phát hiện. Người phân tích cần đánh giá liệu các nhóm tìm được có ý nghĩa và hữu ích hay không.

</details>

**Tình huống 3 — Hai loại giá trị.** Khi huấn luyện mô hình \(\hat y=wx+b\), bạn chọn tốc độ học \(0{,}1\) và mô hình tìm được \(w=3\), \(b=0{,}5\). Giá trị nào là tham số, giá trị nào là siêu tham số?

<details>
<summary>Gợi ý lời giải</summary>

\(w,b\) là tham số được học. Tốc độ học \(0{,}1\) là siêu tham số điều khiển bước cập nhật trong huấn luyện. Khi dự đoán, mô hình tuyến tính dùng \(w,b\), không dùng tốc độ học như một đặc trưng đầu vào.

</details>

**Tình huống 4 — Đánh giá bất thường.** Một hệ thống báo accuracy 99% trên tập dữ liệu có 99% mẫu “bình thường”. Có thể kết luận mô hình phát hiện bất thường tốt không?

<details>
<summary>Gợi ý lời giải</summary>

Chưa thể. Mô hình đoán mọi mẫu là “bình thường” cũng đạt 99% accuracy mà recall của lớp bất thường bằng 0. Cần xem confusion matrix, precision, recall và tác động của từng loại lỗi.

</details>

## 12. Tự kiểm tra trước khi xây dựng bài toán AI

Hãy thử điền đủ một câu mô tả: **“Tại thời điểm [khi nào], tôi dùng [những đặc trưng nào từ dữ liệu nào] để dự đoán [nhãn hoặc mục tiêu nào]; mô hình [dạng gì] học [tham số gì] từ [tập huấn luyện nào], và chất lượng được kiểm tra bằng [chỉ số nào trên dữ liệu nào].”**

Nếu còn thiếu một phần, bài toán chưa được mô tả đủ rõ để đánh giá. Một ứng dụng AI đáng tin cậy không chỉ cần thuật toán chạy đúng; nó còn cần dữ liệu phù hợp, đặc trưng sẵn có, nhãn đáng tin, tham số được học đúng cách và kiểm chứng trên những mẫu chưa dùng để học.
