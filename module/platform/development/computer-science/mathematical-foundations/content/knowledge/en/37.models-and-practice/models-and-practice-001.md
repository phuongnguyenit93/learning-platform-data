# Từ bài toán thực tế đến biến, miền giá trị và giả thiết

Một yêu cầu như “chia công việc cho các máy để hoàn thành kịp giờ” chứa nhiều điều chưa được xác định: công việc nào được chia nhỏ, các máy có giống nhau không, thời gian xử lý đã biết hay chỉ là ước lượng, và “kịp giờ” được đo từ thời điểm nào?

Mô hình toán học biến những điều đó thành đối tượng, biến, miền giá trị, quan hệ và giả thiết rõ ràng. Nhờ vậy, ta có thể kiểm tra tính khả thi, chứng minh một kết luận hoặc thiết kế thuật toán trên một bài toán đã được định nghĩa.

Trong chương **Mô hình và thực hành** của nền tảng toán học cho khoa học máy tính, bài này trình bày quá trình chuyển từ mô tả thực tế sang một mô hình hữu hạn. Ví dụ phân công tác vụ sẽ được dùng xuyên suốt để kết nối tập hợp, hàm, logic, bất đẳng thức và cách biểu diễn trong chương trình.

## 1. Bắt đầu từ câu hỏi cần trả lời

Giả sử một nhóm vận hành cần chạy bốn tác vụ trên hai máy xử lý. Thời lượng tác vụ lần lượt là 8, 7, 6 và 5 phút. Nhóm muốn biết liệu mọi tác vụ có thể hoàn thành trong 13 phút hay không.

Trước khi viết công thức, ta cần phân biệt các câu hỏi:

| Câu hỏi | Loại bài toán |
|---|---|
| Một phương án phân công đã cho có hợp lệ không? | Kiểm tra |
| Có tồn tại phương án hoàn thành trong 13 phút không? | Khả thi |
| Hãy tìm một phương án hoàn thành trong 13 phút | Tìm nghiệm |
| Thời gian hoàn thành ngắn nhất là bao nhiêu? | Tối ưu hóa |
| Tỷ lệ hoàn thành đúng hạn trong điều kiện biến động là bao nhiêu? | Mô hình có bất định |

Các câu hỏi liên quan nhưng không tương đương. Kiểm tra một phương án thất bại không chứng minh mọi phương án đều thất bại. Tìm một phương án đúng hạn không tự chứng minh nó nhanh nhất.

Trong mô hình đầu tiên, ta tập trung vào hai câu: có phương án đúng hạn không, và thời gian hoàn thành nhỏ nhất là bao nhiêu?

## 2. Xác định đối tượng và phạm vi

### 2.1. Chọn đơn vị đối tượng

Ta xem mỗi tác vụ là một đơn vị công việc có nhãn riêng. Hai tác vụ cùng thời lượng vẫn là hai tác vụ khác nhau. Mỗi máy cũng có một nhãn để biểu diễn nơi được phân công.

Đặt:

\[
J=\{1,2,\ldots,n\}
\]

là tập tác vụ và:

\[
W=\{1,2,\ldots,m\}
\]

là tập máy. Quy ước \(J=\varnothing\) khi \(n=0\), còn \(m\geq1\).

Trong ví dụ:

\[
n=4,\quad m=2,\quad
(p_1,p_2,p_3,p_4)=(8,7,6,5).
\]

\(p_i\) là thời lượng xử lý tác vụ \(i\).

### 2.2. Xác định phần thực tế đang được mô tả

Ta chỉ mô hình hóa một đợt xử lý bắt đầu tại thời điểm 0. Tất cả tác vụ đã sẵn sàng, mỗi máy thực hiện tối đa một tác vụ tại một thời điểm, và toàn bộ đợt kết thúc khi tác vụ cuối cùng hoàn thành.

Mô hình chưa nói về tác vụ mới đến giữa chừng, hỏng máy hay thời gian truyền dữ liệu. Những yếu tố đó có thể cần bổ sung nếu chúng ảnh hưởng đến câu hỏi thực tế. Không có yêu cầu rằng mô hình đầu tiên phải chứa mọi chi tiết của hệ thống, nhưng phạm vi đã bỏ qua phải được nhận diện.

## 3. Phân biệt dữ liệu, biến quyết định, đại lượng suy ra và giả thiết

Từ “biến” trong lập trình thường chỉ một ô lưu giá trị. Trong mô hình toán học, vai trò của từng ký hiệu cần được nói rõ hơn:

| Vai trò | Ý nghĩa | Ví dụ |
|---|---|---|
| Dữ liệu hoặc tham số | Đã được cho khi giải một trường hợp | \(n,m,p_i,D\) |
| Biến quyết định | Điều cần lựa chọn | Tác vụ \(i\) được giao cho máy nào |
| Đại lượng suy ra | Tính được khi biết quyết định | Tổng tải của mỗi máy |
| Giả thiết | Phát biểu dùng để liên hệ mô hình với tình huống | Các máy có cùng tốc độ |
| Mục tiêu | Đại lượng cần làm nhỏ hoặc lớn | Thời gian hoàn thành toàn bộ |

\(D\) ký hiệu thời hạn, tính từ thời điểm 0. Trong ví dụ, \(D=13\) phút.

Nếu thời lượng tác vụ đã biết, \(p_i\) là dữ liệu, không phải điều thuật toán được tự do chọn. Nếu bài toán cho phép mua thêm máy, số máy có thể trở thành biến quyết định thay vì tham số. Vai trò của một ký hiệu phụ thuộc câu hỏi, không chỉ phụ thuộc tên của nó.

## 4. Miền giá trị là một phần của đặc tả

### 4.1. Chọn miền theo ý nghĩa

Để có mô hình rời rạc đơn giản, ta dùng đơn vị thời gian là một phút và giả sử các thời lượng đầu vào là số nguyên dương theo đơn vị này:

\[
n\in\mathbb Z_{\geq0},\qquad
m\in\mathbb Z_{\geq1},
\]

\[
p_i\in\mathbb Z_{>0}\quad(i\in J),
\qquad
D\in\mathbb Z_{\geq0}.
\]

Nếu tác vụ có thời lượng 2,5 phút, có thể đổi đơn vị sang giây hoặc dùng miền số thực dương. Không nên tự làm tròn mà không đánh giá tác động đến giới hạn thời gian.

Các miền còn khác nhau về bản chất:

- Số lượng tác vụ là số nguyên không âm, không thể là 3,7.
- Thời gian có thể được mô hình bằng số nguyên hoặc số thực tùy độ phân giải.
- Trạng thái bật/tắt có miền \(\{0,1\}\), không phải mọi số trong đoạn \([0,1]\).
- Mã máy là một nhãn thuộc \(W\); giá trị trung bình của hai mã máy không có ý nghĩa là một máy mới.

Miền giá trị giúp phát hiện các nghiệm đại số không có ý nghĩa thực tế. Ví dụ, một mô hình cho phép chia 0,4 tác vụ sang máy này và 0,6 sang máy khác đã thay đổi giả định tác vụ không thể chia nhỏ.

### 4.2. Ghi đơn vị cùng với miền

Miền số chưa đủ để thể hiện ý nghĩa. Cả dung lượng bộ nhớ và thời gian đều có thể là số nguyên dương, nhưng không thể cộng chúng với nhau.

Trong mô hình đang xét:

- \(p_i,D\) và thời gian hoàn thành đều có đơn vị phút.
- Số tác vụ và số máy là các đại lượng đếm.
- Chỉ số \(i,j\) dùng để định danh, không mang đơn vị thời gian.

Nếu một nguồn dữ liệu dùng giây và nguồn khác dùng phút, phải quy đổi trước khi đưa vào cùng bất đẳng thức.

### 4.3. Phân biệt đầu vào không hợp lệ với bài toán vô nghiệm

Hai tình huống sau khác nhau:

- \(m=0\) hoặc \(p_1=-8\): nằm ngoài miền đầu vào đã chọn.
- Hai máy, bốn tác vụ 8, 7, 6, 5 phút, thời hạn 12 phút: đầu vào hợp lệ nhưng có thể không tồn tại phương án đúng hạn.

Từ chối dữ liệu sai miền là kiểm tra hợp đồng đầu vào. Chứng minh không có nghiệm là kết luận về một trường hợp nằm trong hợp đồng đó.

## 5. Viết giả thiết thành các phát biểu có hệ quả

Để mô hình đầu tiên đủ rõ, ta dùng các giả thiết:

1. Các máy có cùng tốc độ; thời lượng \(p_i\) không phụ thuộc máy.
2. Mỗi tác vụ phải được thực hiện đúng một lần trên đúng một máy.
3. Tác vụ không được chia nhỏ hay tạm dừng để chuyển máy.
4. Mỗi máy chỉ thực hiện một tác vụ tại một thời điểm.
5. Các tác vụ độc lập, đều sẵn sàng tại thời điểm 0.
6. Không có thời gian khởi động, chuyển đổi giữa tác vụ hoặc truyền dữ liệu.
7. Các thời lượng \(p_i\) là dữ liệu xác định trong lần phân tích này.

Mỗi giả thiết có một hệ quả cụ thể:

| Giả thiết | Điều mô hình có thể làm | Khi không còn phù hợp |
|---|---|---|
| Máy cùng tốc độ | Dùng một \(p_i\) cho mọi máy | Dùng thời lượng phụ thuộc máy, chẳng hạn \(p_{ij}\) |
| Không chia tác vụ | Phân công nguyên từng tác vụ | Cần mô hình cho phép chia hoặc gián đoạn |
| Không có phụ thuộc | Chạy các tác vụ trên một máy theo thứ tự bất kỳ | Cần thêm quan hệ trước–sau |
| Không có chi phí chuyển đổi | Tổng thời gian máy bằng tổng thời lượng tác vụ | Cần tính thêm chi phí liên quan |
| Thời lượng xác định | Kiểm tra một bộ số cụ thể | Cần xét khoảng, kịch bản hoặc mô hình xác suất |

Giả thiết không phải những điều “chắc chắn đúng” chỉ vì ta đã viết ra. Chúng là điều kiện để kết luận của mô hình có giá trị đối với tình huống đang xét.

## 6. Chọn biến quyết định dưới dạng một hàm

### 6.1. Hàm phân công

Một phương án phân công có thể biểu diễn bằng hàm:

\[
a:J\to W.
\]

Giá trị \(a(i)=j\) nghĩa là tác vụ \(i\) được giao cho máy \(j\).

Việc chọn **hàm** đã thể hiện hai điều: mỗi tác vụ có một máy nhận và không có tác vụ nào được giao cho hai máy trong cùng phương án. Ta chưa cần thêm hai ràng buộc đó bằng lời rồi hi vọng chúng được hiểu đúng.

Tập tất cả phương án phân công là \(W^J\). Với \(n\) tác vụ và \(m\) máy có nhãn, số hàm phân công là:

\[
|W^J|=m^n.
\]

Con số này đếm các phương án ứng viên, chưa lọc theo thời hạn.

### 6.2. Tổng tải là đại lượng suy ra

Với phương án \(a\), đặt tải máy \(j\):

\[
L_j(a)=\sum_{\substack{i\in J\\a(i)=j}}p_i.
\]

Nếu không có tác vụ nào được giao cho máy đó, tổng trên tập rỗng bằng 0.

Vì các tác vụ đều sẵn sàng và không có chi phí khác, ta có thể chạy liên tiếp các tác vụ được giao cho từng máy. Máy \(j\) hoàn tất sau \(L_j(a)\) phút. Do các máy chạy song song, thời gian hoàn thành toàn bộ là:

\[
C(a)=\max_{j\in W}L_j(a).
\]

Không cộng tải của các máy để tính thời gian kết thúc: \(\sum_jL_j\) là tổng khối lượng công việc, còn \(\max_jL_j\) là thời gian hoàn thành khi chúng chạy song song theo giả thiết.

Ta không cần biến thời điểm bắt đầu của từng tác vụ trong mô hình này. Mỗi phân công có thể được biến thành một lịch chạy liên tiếp trên từng máy mà không làm tăng \(C(a)\). Nếu có thời điểm sẵn sàng hoặc quan hệ trước–sau, cách rút gọn bằng tổng tải có thể không còn đủ.

### 6.3. Cách biểu diễn tương đương bằng biến nhị phân

Có thể dùng:

\[
x_{ij}=\begin{cases}
1,&\text{nếu giao tác vụ }i\text{ cho máy }j,\\
0,&\text{ngược lại}.
\end{cases}
\]

Khi đó:

\[
x_{ij}\in\{0,1\},
\qquad
\sum_{j=1}^m x_{ij}=1\quad(i\in J),
\]

\[
L_j=\sum_{i=1}^np_ix_{ij}.
\]

Tổng bằng 1 bảo đảm đúng một máy cho mỗi tác vụ. Nếu thay bằng tổng không quá 1, mô hình có thể bỏ tác vụ. Nếu cho \(x_{ij}\in[0,1]\), mô hình cho phép phân chia tác vụ thành các phần. Những thay đổi nhỏ ở ký hiệu có thể tạo bài toán khác hẳn.

## 7. Viết ràng buộc và mục tiêu riêng biệt

### 7.1. Bài toán khả thi

Phương án \(a\) đúng hạn khi:

\[
\forall j\in W,\quad L_j(a)\leq D.
\]

Câu hỏi có tồn tại phương án đúng hạn được viết:

\[
\exists a\in W^J\;\forall j\in W:
L_j(a)\leq D.
\]

Thứ tự lượng từ thể hiện yêu cầu phải có **một phương án chung** làm mọi máy thỏa thời hạn. Không đủ nếu với mỗi máy ta tìm một phương án khác nhau khiến riêng máy đó ít tải.

Tập nghiệm khả thi là:

\[
\mathcal F_D=
\{a\in W^J:\forall j\in W,\;L_j(a)\leq D\}.
\]

Bài toán khả thi có câu trả lời “có” đúng khi \(\mathcal F_D\neq\varnothing\).

### 7.2. Bài toán tối ưu

Nếu muốn thời gian hoàn thành nhỏ nhất, mục tiêu là:

\[
\min_{a\in W^J}C(a).
\]

Trong biểu diễn nhị phân, có thể thêm biến \(C\in\mathbb Z_{\geq0}\), yêu cầu:

\[
\sum_{i=1}^np_ix_{ij}\leq C\quad(j\in W),
\]

rồi tối thiểu hóa \(C\). Khi tối ưu, \(C\) được đẩy xuống bằng tải lớn nhất.

Nếu còn thời hạn cứng, thêm \(C\leq D\). Mục tiêu “cố gắng giảm thời gian” không tự có nghĩa “bắt buộc không quá 13 phút”; yêu cầu cứng phải xuất hiện dưới dạng ràng buộc khi đó là ý định của đề bài.

## 8. Giải trường hợp nhỏ để kiểm tra mô hình

### 8.1. Một phương án khả thi

Với thời lượng 8, 7, 6, 5 phút, chọn:

| Máy | Tác vụ | Tổng tải |
|---|---|---:|
| 1 | Tác vụ 1 và 4 | \(8+5=13\) phút |
| 2 | Tác vụ 2 và 3 | \(7+6=13\) phút |

Mỗi tác vụ xuất hiện đúng một lần. Tải mỗi máy không quá 13, nên phương án thuộc \(\mathcal F_{13}\). Đây là một **chứng nhận khả thi**: có thể kiểm tra trực tiếp mà không cần biết thuật toán đã tìm ra nó như thế nào.

### 8.2. Chứng minh tính tối ưu bằng giới hạn dưới

Vì mỗi tác vụ được thực hiện đúng một lần:

\[
\sum_{j=1}^mL_j(a)=\sum_{i=1}^np_i.
\]

Với mọi phương án, tải lớn nhất không nhỏ hơn tải trung bình:

\[
C(a)\geq\frac{\sum_i p_i}{m}.
\]

Ngoài ra, tác vụ không chia nhỏ nên:

\[
C(a)\geq\max_i p_i
\]

khi có ít nhất một tác vụ. Trong ví dụ:

\[
C(a)\geq\frac{8+7+6+5}{2}=13.
\]

Ta đã có phương án đạt 13, nên giá trị tối ưu đúng bằng 13 phút. Kết luận tối ưu dựa vào cả giới hạn dưới lẫn phương án đạt giới hạn đó.

Với thời hạn 12 phút, tổng khả năng xử lý của hai máy là 24 phút công việc, nhỏ hơn tổng yêu cầu 26 phút. Vì vậy \(\mathcal F_{12}=\varnothing\) trong mô hình này.

### 8.3. Điều kiện cần chưa chắc đủ

Hai kiểm tra nhanh cho khả thi là:

\[
\sum_i p_i\leq mD,
\qquad
p_i\leq D\quad\text{với mọi }i.
\]

Chúng là điều kiện cần, nhưng chưa đủ. Xét ba tác vụ có thời lượng 8, 8, 8 phút, hai máy, thời hạn 12 phút:

- Tổng công việc là 24, đúng bằng \(2\times12\).
- Mỗi tác vụ dài 8 phút, không vượt 12.
- Nhưng một máy không thể nhận hai tác vụ vì \(8+8=16>12\).

Hai máy chỉ có thể hoàn thành tối đa hai trong ba tác vụ trước hạn. Trường hợp này vô nghiệm dù hai kiểm tra tổng quát đều đạt.

Đây là lý do cần phân biệt “kiểm tra nhanh không phát hiện vấn đề” với “đã có chứng minh tồn tại nghiệm”.

## 9. Từ mô hình sang dữ liệu và kiểm tra trong Java

Hàm phân công \(a:J\to W\) có thể được lưu bằng mảng: mỗi vị trí ứng với một tác vụ, giá trị tại đó là chỉ số máy được giao.

Trong đoạn mã sau, chỉ số máy dùng từ 0 đến `workers - 1`, thay cho 1 đến \(m\) trong ký hiệu toán. Thời lượng và thời hạn là số nguyên phút.

```java
static boolean isFeasible(
        int[] durationsMinutes,
        int workers,
        int deadlineMinutes,
        int[] assignment) {
    if (durationsMinutes == null || assignment == null
            || durationsMinutes.length != assignment.length
            || workers <= 0 || deadlineMinutes < 0) {
        throw new IllegalArgumentException("Invalid model input");
    }

    for (int i = 0; i < durationsMinutes.length; i++) {
        if (durationsMinutes[i] <= 0
                || assignment[i] < 0 || assignment[i] >= workers) {
            throw new IllegalArgumentException("Invalid task or worker");
        }
    }

    long[] loads = new long[workers];
    for (int i = 0; i < durationsMinutes.length; i++) {
        int worker = assignment[i];
        loads[worker] += durationsMinutes[i];
        if (loads[worker] > deadlineMinutes) {
            return false;
        }
    }
    return true;
}
```

Ví dụ đối chiếu:

```java
int[] durations = {8, 7, 6, 5};

isFeasible(durations, 2, 13, new int[] {0, 1, 1, 0}); // true
isFeasible(durations, 2, 13, new int[] {0, 0, 1, 1}); // false
isFeasible(durations, 2, 12, new int[] {0, 1, 1, 0}); // false
```

Hàm này chỉ **kiểm tra phương án được truyền vào**. Nó không tìm kiếm các phương án khác, nên giá trị `false` không tự chứng minh bài toán không có nghiệm.

Việc dùng một phần tử mảng cho mỗi tác vụ thể hiện mỗi tác vụ có đúng một máy nhận. Mảng tải dùng `long` để phép cộng nhiều thời lượng không bị giới hạn bởi miền của `int`. Với thời lượng dương, khi một tải đã vượt hạn thì thêm các tác vụ còn lại không thể làm tải giảm, nên có thể trả về `false` sớm.

Tuy vậy, mã nguồn này không kiểm tra được các máy thực tế có cùng tốc độ hoặc thời lượng đo có chính xác không. Những điều đó thuộc việc đánh giá giả thiết của mô hình.

## 10. Kiểm tra trường hợp biên và ý nghĩa của nghiệm

Một mô hình cần quy định rõ các trường hợp dễ bị bỏ quên:

| Trường hợp | Diễn giải trong mô hình |
|---|---|
| Không có tác vụ, \(n=0\) | Có một hàm phân công rỗng; mọi tải bằng 0; thời gian hoàn thành bằng 0 |
| Chỉ có một máy | Thời gian bằng tổng thời lượng mọi tác vụ |
| Số máy nhiều hơn số tác vụ | Một số máy có thể rảnh; không yêu cầu mỗi máy có việc |
| Có tác vụ dài hơn \(D\) | Không thể đúng hạn vì tác vụ không được chia nhỏ |
| \(D=0\), có tác vụ | Không thể đúng hạn vì mọi thời lượng đều dương |
| \(D=0\), không có tác vụ | Đúng hạn theo giả thiết không có chi phí khởi động |

Ở trường hợp \(n=0\), biểu thức \(\max_i p_i\) không có giá trị theo định nghĩa thông thường trên tập rỗng. Vì vậy không dùng giới hạn đó mà không xử lý riêng. Trong khi ấy, \(\max_{j\in W}L_j\) vẫn xác định vì \(m\geq1\) và các tải đều bằng 0.

Những quy định này giúp chương trình và lập luận toán học dùng chung một hợp đồng, thay vì mỗi bên tự xử lý một cách.

## 11. Khi thực tế khác giả thiết, sửa phần nào của mô hình?

### 11.1. Thời lượng chỉ là ước lượng

Nếu dữ liệu 8 phút chỉ là trung bình từ những lần chạy trước, phương án có tải dự đoán 13 phút không bảo đảm luôn kết thúc trong 13 phút. Trước khi phát biểu bảo đảm, cần nói rõ mức bất định và tiêu chí chấp nhận.

Một cách mở rộng đơn giản là cho:

\[
p_i\in[\ell_i,u_i].
\]

Nếu muốn một phương án cố định đúng hạn với mọi bộ thời lượng trong các khoảng này, điều kiện đủ là:

\[
\sum_{i:a(i)=j}u_i\leq D
\quad\text{cho mọi máy }j.
\]

Đây là một cách dùng giới hạn trên để bảo đảm trong mô hình, với điều kiện các thời lượng thực thực sự nằm trong các khoảng đã nêu. Nó khác với việc tối ưu thời lượng trung bình.

### 11.2. Máy có tốc độ khác nhau

Nếu tác vụ \(i\) mất \(p_{ij}\) phút trên máy \(j\), tải trở thành:

\[
L_j=\sum_i p_{ij}x_{ij}.
\]

Không thể dùng chung một \(p_i\) rồi mong việc phân công tự phản ánh chênh lệch tốc độ. Nếu một tác vụ không chạy được trên một máy, cần biểu diễn việc cấm phân công đó, chẳng hạn đặt \(x_{ij}=0\), thay vì gán một thời lượng âm hay một mã số mơ hồ.

### 11.3. Có phụ thuộc giữa tác vụ

Nếu tác vụ 2 chỉ bắt đầu sau tác vụ 1, tổng tải từng máy chưa đủ để xác định lịch. Ta cần biểu diễn thời điểm bắt đầu và điều kiện trước–sau.

Ví dụ, với hai tác vụ 10 phút trên hai máy, tổng tải có thể là 10 phút mỗi máy. Nếu tác vụ thứ hai phụ thuộc tác vụ thứ nhất thì toàn bộ vẫn cần ít nhất 20 phút. Mô hình tải độc lập sẽ đánh giá quá lạc quan nếu bỏ qua phụ thuộc này.

Việc mở rộng cần theo yếu tố ảnh hưởng đến câu hỏi, không phải thêm ký hiệu chỉ để mô hình trông chi tiết hơn.

## 12. Phân biệt ba việc kiểm tra

### 12.1. Kiểm tra tính nhất quán của mô hình

Các miền, đơn vị và ràng buộc có khớp nhau không? Có cho phép nghiệm không có ý nghĩa, chẳng hạn bỏ tác vụ hoặc chia tác vụ ngoài ý định không?

### 12.2. Kiểm tra thuật toán hoặc chương trình

Với đầu vào thỏa mô hình, chương trình có trả đúng kết quả được đặc tả không? Một thuật toán có thể cần chứng minh bất biến, tính kết thúc và việc kết quả thỏa ràng buộc.

Ví dụ, hàm `isFeasible` cần cộng đúng thời lượng vào đúng máy và kiểm tra mọi máy không vượt hạn. Điều đó khác với chứng minh một thuật toán tìm kiếm luôn tìm được nghiệm nếu có.

### 12.3. Kiểm chứng mức phù hợp với thực tế

Thời lượng và giả thiết có mô tả đủ điều kiện vận hành để trả lời câu hỏi không? Nếu dự đoán lệch, nguồn lệch có thể là dữ liệu, giả thiết hoặc cài đặt; cần phân biệt để sửa đúng chỗ.

Một chứng minh hoàn chỉnh trong mô hình không tự chứng minh rằng mọi hệ thống ngoài thực tế đều tuân theo giả thiết. Ngược lại, vài lần chạy thành công ngoài thực tế không thay thế chứng minh tổng quát cho thuật toán khi cần bảo đảm trên toàn miền đầu vào.

## 13. Một mẫu ghi chép mô hình có thể sử dụng lại

Khi nhận bài toán mới, có thể ghi các thành phần theo thứ tự:

1. **Câu hỏi:** cần kiểm tra, tìm nghiệm, tối ưu hay dự đoán điều gì?
2. **Đối tượng:** những thực thể nào có nhãn riêng; khi nào hai phương án được coi là giống nhau?
3. **Dữ liệu:** các giá trị nào được cho; lấy từ đâu; có độ bất định không?
4. **Biến quyết định:** điều gì được phép chọn?
5. **Miền và đơn vị:** giá trị nào hợp lệ; số nguyên, số thực, tập hợp hay hàm?
6. **Giả thiết:** những đặc điểm nào của thực tế được giữ hoặc lược bỏ?
7. **Ràng buộc:** điều kiện bắt buộc để phương án hợp lệ.
8. **Mục tiêu:** tiêu chí đánh giá giữa các phương án hợp lệ.
9. **Trường hợp biên:** rỗng, nhỏ nhất, ngoài miền và các ngưỡng quan trọng.
10. **Cách đối chiếu:** một ví dụ tính tay, một nghiệm kiểm tra được, giới hạn hoặc dữ liệu quan sát.

Áp dụng cho ví dụ, bản mô tả ngắn là:

> Phân công mỗi tác vụ nguyên vẹn cho đúng một trong \(m\) máy giống nhau. Mọi tác vụ sẵn sàng tại thời điểm 0, độc lập và có thời lượng nguyên dương đã biết, tính bằng phút. Một phương án là hàm \(a:J\to W\); tải máy là tổng thời lượng được giao. Phương án đúng hạn khi mọi tải không quá \(D\). Nếu cần tối ưu, tối thiểu hóa tải lớn nhất. Phạm vi này chưa bao gồm biến động thời lượng, chi phí chuyển đổi hay phụ thuộc tác vụ.

Một bản mô tả như vậy đủ cụ thể để người khác viết chương trình kiểm tra và biết cần bổ sung thông tin nào khi đổi phạm vi.

## 14. Bài tập tự thực hành

### Bài 1: Dữ liệu hay biến quyết định?

Một bài toán cho ngân sách để thuê tối đa bốn máy rồi phân công tác vụ. Hãy xác định điều gì thay đổi so với mô hình có số máy \(m\) đã biết.

**Gợi ý:** số máy được thuê có thể trở thành biến quyết định; cần thêm chi phí thuê và giới hạn ngân sách. Nếu mục tiêu gồm cả thời gian lẫn chi phí, cần nói rõ cách ưu tiên hoặc giới hạn từng tiêu chí.

### Bài 2: Phân biệt khả thi và tối ưu

Ba tác vụ có thời lượng 4, 3, 3 phút, hai máy và thời hạn 7 phút. Cho một phương án đúng hạn. Sau đó xác định thời gian tối ưu và chứng minh.

**Gợi ý:** tải 7 và 3 là đúng hạn nhưng chưa tối ưu. Tải 4 và 6 đạt thời gian 6. Không thể đạt 5: tác vụ 4 không thể ghép với tác vụ 3 trong giới hạn 5, nên hai tác vụ 3 phải chung máy và tạo tải 6.

### Bài 3: Tìm giả thiết bị thiếu

Một người cộng thời lượng từng máy rồi kết luận xong trong 10 phút. Thực tế phải tải dữ liệu 3 phút trước khi tác vụ đầu tiên bắt đầu. Phần nào của mô hình cần được xem lại?

**Gợi ý:** thời điểm sẵn sàng hoặc chi phí khởi động đã bị lược bỏ. Cần xác định việc tải dữ liệu diễn ra một lần hay theo từng máy, có đồng thời với xử lý được không, rồi mới thêm ràng buộc hoặc thành phần thời gian phù hợp.

### Bài 4: Kiểm tra ý nghĩa miền biến

Với biến \(x_{ij}\), vì sao hai điều kiện \(x_{ij}\in[0,1]\) và \(\sum_jx_{ij}=1\) chưa thể hiện đúng yêu cầu mỗi tác vụ nguyên vẹn được giao cho một máy?

**Gợi ý:** mô hình này cho phép các giá trị như \(x_{i1}=0{,}5\), \(x_{i2}=0{,}5\). Cần miền \(\{0,1\}\) nếu không cho phép chia tác vụ.

Mô hình hóa bắt đầu bằng việc làm rõ ý nghĩa của đối tượng và lựa chọn. Khi biến, miền giá trị, giả thiết và ràng buộc đã được xác định, các phép tính và chứng minh mới có một bài toán cụ thể để áp dụng.
