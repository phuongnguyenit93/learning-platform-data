# Toán học giải quyết những bài toán nào trong khoa học máy tính

## 1. Từ chương trình chạy được đến lời giải có cơ sở

Một chương trình có thể biên dịch thành công và vượt qua vài ví dụ nhưng vẫn giải sai yêu cầu, không kết thúc với một số dữ liệu hoặc trở nên quá chậm khi dữ liệu tăng. Nền tảng toán học giúp ta đặt những câu hỏi chính xác hơn:

- Yêu cầu này thực sự có nghĩa gì, với mọi dữ liệu hay chỉ một số dữ liệu?
- Những đối tượng nào thuộc phạm vi bài toán, và chúng liên hệ với nhau thế nào?
- Thuật toán có trả đúng kết quả không? Có chắc nó dừng không?
- Khi số phần tử tăng, số thao tác và lượng bộ nhớ tăng ra sao?
- Những điều kiện nào khiến bài toán có nghiệm, không có nghiệm hoặc không thể đạt mục tiêu mong muốn?

Trong khoa học máy tính, toán học vừa là ngôn ngữ mô tả vừa là công cụ suy luận. Ta dùng logic để viết điều kiện, tập hợp để xác định miền dữ liệu, quan hệ và hàm để mô hình hóa cấu trúc, chứng minh và quy nạp để lập luận về tính đúng đắn, cùng toán rời rạc để đếm và phân tích các cấu hình hữu hạn.

Chương **Bản đồ nền tảng toán** mở đầu module `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Bài này cung cấp bản đồ các loại vấn đề mà các công cụ trên giải quyết; các bài tiếp theo sẽ đi sâu vào từng công cụ.

Sau bài học, bạn nên có thể:

1. Nhận ra khi một yêu cầu lập trình cần được chuyển thành phát biểu toán học.
2. Ghép một loại vấn đề với công cụ phù hợp như logic, tập hợp, quan hệ, quy nạp hoặc phép đếm.
3. Phân biệt đặc tả, thuật toán, lập luận đúng đắn và phân tích tăng trưởng.
4. Giải thích vai trò của kiểm thử và chứng minh trên cùng một ví dụ.

## 2. Bản đồ các vấn đề và công cụ

| Vấn đề trong phần mềm | Câu hỏi cần trả lời | Công cụ nền tảng |
| --- | --- | --- |
| Kiểm tra quyền, xác thực dữ liệu | Điều kiện nào phải đồng thời đúng? Trường hợp nào bị bỏ sót? | Logic mệnh đề, vị từ, lượng từ |
| Quản lý dữ liệu và truy vấn | Đối tượng nào thuộc nhóm nào? Hai nhóm giao nhau ra sao? | Tập hợp, phép hợp, giao, hiệu |
| Biểu diễn phụ thuộc và phân loại | Các đối tượng có quan hệ bằng nhau, trước sau hay phụ thuộc không? | Quan hệ, quan hệ tương đương, thứ tự |
| Mô tả đầu vào và đầu ra | Mỗi đầu vào được ánh xạ tới kết quả nào? Điều kiện đầu vào là gì? | Hàm, miền xác định, miền giá trị |
| Kiểm tra thuật toán | Vì sao mọi đầu vào hợp lệ đều cho kết quả đúng? | Chứng minh trực tiếp, phản chứng, bất biến, quy nạp |
| Dự đoán khả năng mở rộng | Chi phí tăng thế nào khi kích thước dữ liệu tăng? | Tổng, truy hồi, hàm tăng trưởng, ký hiệu tiệm cận |
| Ước lượng số trường hợp | Có bao nhiêu mật khẩu, lịch, cặp phần tử hoặc tổ hợp lựa chọn? | Quy tắc đếm, tổ hợp, nguyên lý Dirichlet |
| Mô hình hóa kết nối | Đi từ đâu tới đâu? Có vòng phụ thuộc không? | Đồ thị và cấu trúc rời rạc |

Bảng này không chia thế giới thành các ngăn độc lập. Một bài toán thường cần nhiều công cụ. Chẳng hạn, phân quyền cần tập hợp để mô tả người dùng và tài liệu, quan hệ để mô tả quyền, logic để diễn đạt quy tắc, rồi chứng minh hoặc kiểm thử để đánh giá cách cài đặt.

## 3. Logic biến yêu cầu mơ hồ thành điều kiện có thể kiểm tra

### 3.1. Chính xác hóa các từ “và”, “hoặc”, “nếu”

Giả sử ứng dụng cho phép sửa một tài liệu khi người dùng đã đăng nhập và người dùng là chủ tài liệu hoặc quản trị viên.

Đặt:

- \(L\): người dùng đã đăng nhập.
- \(O\): người dùng là chủ tài liệu.
- \(A\): người dùng là quản trị viên.

Điều kiện cấp quyền là:

\[
L \land (O \lor A).
\]

Đoạn Java tương ứng:

```java
boolean canEdit = loggedIn && (isOwner || isAdmin);
```

Nếu viết thành \((L \land O) \lor A\), một quản trị viên có \(A\) đúng có thể vượt qua điều kiện ngay cả khi \(L\) sai. Hai công thức thể hiện hai chính sách khác nhau. Dấu ngoặc chính là một phần của yêu cầu.

Toán học ở đây giúp phát hiện sự mơ hồ trước khi nó trở thành lỗi phân quyền.

### 3.2. Phân biệt “mọi” và “tồn tại”

Cho \(U\) là tập người dùng đang hoạt động và \(V(u)\) nghĩa là “người dùng \(u\) đã xác minh email”.

- \(\forall u \in U, V(u)\): mọi người dùng đang hoạt động đã xác minh email.
- \(\exists u \in U, V(u)\): có ít nhất một người dùng đang hoạt động đã xác minh email.

Hai phát biểu không thể thay thế nhau. Một yêu cầu “tất cả bản ghi đều hợp lệ” cần cách duyệt và điều kiện kết thúc khác với “tìm một bản ghi hợp lệ”.

Phủ định của “mọi người dùng đã xác minh” là:

\[
\neg(\forall u \in U, V(u))
\iff
\exists u \in U, \neg V(u).
\]

Để bác bỏ một khẳng định áp dụng cho mọi phần tử, chỉ cần tìm một phản ví dụ. Đây là cơ sở của việc thiết kế ca kiểm thử nhằm tìm lỗi.

Nếu \(U\) rỗng, phát biểu “mọi phần tử của \(U\) đều thỏa \(V\)” là đúng, còn phát biểu “tồn tại phần tử của \(U\) thỏa \(V\)” là sai. Vì thế, nếu nghiệp vụ yêu cầu danh sách phải có ít nhất một người dùng, điều kiện không rỗng cần được viết riêng.

## 4. Tập hợp xác định đối tượng nào thuộc bài toán

Giả sử:

- \(E\): tập nhân viên đang làm việc.
- \(T\): tập người đã hoàn thành khóa đào tạo.
- \(B\): tập người đang bị khóa quyền truy cập.

Những người đủ điều kiện sử dụng hệ thống là:

\[
(E \cap T) \setminus B.
\]

Công thức này tách rõ ba thao tác: thuộc cả hai tập, rồi loại các phần tử bị khóa. Nó có thể dẫn tới một truy vấn cơ sở dữ liệu, một phép lọc trong chương trình hoặc một quy tắc kiểm tra dữ liệu.

Một phân biệt quan trọng là **tập hợp không lưu số lần xuất hiện và không có thứ tự nội tại**. Ví dụ:

\[
\{2, 2, 5\} = \{2, 5\}.
\]

Nhưng danh sách `[2, 2, 5]` khác danh sách `[2, 5]`. Nếu đang tính tổng các giao dịch, tự ý chuyển danh sách thành tập hợp có thể làm mất một giao dịch hợp lệ. Nếu đang đếm người dùng duy nhất, loại trùng lại là điều cần thiết.

Như vậy, lựa chọn giữa tập hợp, danh sách và các cấu trúc khác bắt đầu từ ý nghĩa của dữ liệu, trước cả lựa chọn API.

## 5. Quan hệ và hàm mô tả cách các đối tượng gắn với nhau

### 5.1. Quan hệ: một đối tượng có thể gắn với nhiều đối tượng

Cho \(U\) là tập người dùng, \(D\) là tập tài liệu. Quan hệ quyền đọc là một tập các cặp:

\[
R \subseteq U \times D.
\]

Cặp \((u,d) \in R\) nghĩa là người dùng \(u\) được đọc tài liệu \(d\). Một người có thể đọc nhiều tài liệu; một tài liệu có thể có nhiều người đọc.

Quan hệ cũng giúp mô tả:

- Hai chuỗi được xem là tương đương sau khi chuẩn hóa.
- Một công việc phải hoàn thành trước công việc khác.
- Hai đỉnh được nối bởi một cạnh.

Các tính chất của quan hệ quyết định điều ta được phép suy luận. Nếu quan hệ “phải hoàn thành trước” có chu trình \(A\) trước \(B\), \(B\) trước \(C\), \(C\) trước \(A\), thì không có lịch tuần tự nào thỏa tất cả các ràng buộc nghiêm ngặt đó.

### 5.2. Hàm: mỗi đầu vào trong miền có đúng một đầu ra

Một hàm \(f: X \to Y\) gán cho mỗi phần tử của \(X\) đúng một phần tử của \(Y\).

Ví dụ, với số nguyên không âm:

\[
f(n) = \frac{n(n+1)}{2}
\]

là tổng các số nguyên từ \(1\) đến \(n\).

Khi mô hình hóa một thao tác phần mềm bằng hàm, cần xác định đầu vào đầy đủ. Kết quả tra cứu có thể phụ thuộc vào trạng thái cơ sở dữ liệu; kết quả kiểm tra phiên đăng nhập còn phụ thuộc vào thời điểm. Nếu bỏ qua các đầu vào đó, mô hình có thể không phản ánh hành vi thực tế.

Một thao tác cũng có thể không có kết quả hợp lệ cho mọi đầu vào. Chẳng hạn phép chia \(a/b\) cần điều kiện \(b \ne 0\), hoặc phải mở rộng kiểu kết quả để biểu diễn lỗi. Việc viết miền xác định giúp làm rõ tiền điều kiện của API.

## 6. Chứng minh trả lời “vì sao thuật toán luôn đúng?”

### 6.1. Đặc tả và thuật toán trả lời hai câu hỏi khác nhau

Đặc tả cho biết **kết quả cần thỏa điều gì**. Thuật toán cho biết **làm thế nào để tạo ra kết quả đó**.

Ví dụ bài toán tìm giá trị nhỏ nhất:

- Đầu vào: mảng \(a\) chứa \(n \ge 1\) số nguyên.
- Đầu ra: giá trị \(m\) xuất hiện trong mảng và thỏa \(m \le a[i]\) với mọi chỉ số hợp lệ \(i\).

Điều kiện “xuất hiện trong mảng” là cần thiết. Nếu chỉ yêu cầu \(m \le a[i]\), thuật toán trả một số nhỏ hơn tất cả phần tử nhưng không có trong mảng vẫn có thể thỏa phần đặc tả thiếu đó.

Một cách cài đặt:

```java
static int min(int[] a) {
    if (a == null || a.length == 0) {
        throw new IllegalArgumentException("Array must be non-empty");
    }

    int best = a[0];
    for (int i = 1; i < a.length; i++) {
        if (a[i] < best) {
            best = a[i];
        }
    }
    return best;
}
```

### 6.2. Bất biến vòng lặp gắn từng bước với kết quả cuối

Tại đầu mỗi lần kiểm tra điều kiện vòng lặp, dùng bất biến:

> `best` là giá trị nhỏ nhất trong đoạn phần tử đã xét `a[0]` đến `a[i - 1]`, và `best` là một phần tử của đoạn đó.

Ta kiểm tra ba phần:

1. **Khởi tạo:** khi \(i=1\), đoạn đã xét chỉ chứa `a[0]`; `best = a[0]` thỏa bất biến.
2. **Duy trì:** so sánh `a[i]` với `best`, giữ giá trị nhỏ hơn. Sau lần lặp, `best` là giá trị nhỏ nhất trong đoạn mở rộng thêm một phần tử, đồng thời vẫn là phần tử đã xuất hiện.
3. **Kết thúc:** khi \(i=n\), đoạn đã xét là toàn bộ mảng. Bất biến trở thành đúng điều kiện đầu ra.

Ngoài kết quả đúng, cần giải thích thuật toán dừng: mỗi lần lặp làm \(i\) tăng một đơn vị, trong khi \(n\) cố định và hữu hạn. Số phần tử chưa xét giảm dần đến 0.

Lập luận kết quả đúng với giả thiết thuật toán dừng thường được gọi là **tính đúng đắn bộ phận**. Kết hợp nó với chứng minh dừng, ta có **tính đúng đắn toàn phần**.

### 6.3. Quy nạp phù hợp với cấu trúc tăng từng bước

Bất biến trên có bản chất quy nạp: đúng ở bước đầu, và đúng ở bước hiện tại thì đúng sau bước tiếp theo.

Quy nạp cũng giúp chứng minh công thức tổng:

\[
1 + 2 + \cdots + n = \frac{n(n+1)}{2}.
\]

- Cơ sở \(n=0\): tổng rỗng bằng 0, phù hợp với công thức.
- Giả thiết: công thức đúng với \(n=k\).
- Bước quy nạp:

\[
\sum_{i=1}^{k+1} i
= \frac{k(k+1)}{2} + (k+1)
= \frac{(k+1)(k+2)}{2}.
\]

Đây chính là công thức với \(n=k+1\). Cấu trúc lập luận này còn xuất hiện khi phân tích đệ quy, cây và các cấu trúc được định nghĩa từ trường hợp nhỏ hơn.

### 6.4. Kiểm thử và chứng minh hỗ trợ nhau

Một ca kiểm thử sai đủ để bác bỏ khẳng định “thuật toán đúng với mọi đầu vào hợp lệ”. Nhiều ca kiểm thử thành công vẫn có thể bỏ sót một đầu vào lỗi.

Chứng minh lập luận cho toàn bộ miền đầu vào đã đặc tả, nhưng kết luận chỉ đáng tin trong phạm vi giả thiết và mô hình được dùng. Chứng minh một công thức trên số nguyên toán học không tự bảo đảm một bản cài đặt dùng `int` sẽ không tràn số. Kiểm thử vẫn cần để phát hiện lỗi cài đặt, tích hợp và các khác biệt giữa mô hình với môi trường chạy.

## 7. Hàm tăng trưởng giải thích khi nào chương trình khó mở rộng

### 7.1. Đếm thao tác trước khi đo thời gian

Xét hai công việc với \(n\) phần tử:

- Duyệt mỗi phần tử một lần: khoảng \(n\) lượt xử lý.
- So sánh mọi cặp phần tử khác nhau, mỗi cặp một lần: \(n(n-1)/2\) lượt so sánh.

| \(n\) | Một lượt duyệt: \(n\) | Mọi cặp: \(n(n-1)/2\) |
| ---: | ---: | ---: |
| 10 | 10 | 45 |
| 100 | 100 | 4.950 |
| 1.000 | 1.000 | 499.500 |
| 10.000 | 10.000 | 49.995.000 |

Khi \(n\) tăng mười lần, số bước của cách duyệt tăng mười lần; số cặp tăng xấp xỉ một trăm lần khi \(n\) đủ lớn. Khác biệt này có thể quan trọng hơn việc tối ưu một phép toán nhỏ trong vòng lặp.

### 7.2. Ký hiệu tiệm cận mô tả sự tăng, không phải số giây

Nếu mỗi phép so sánh có chi phí hằng số theo mô hình đang xét, tìm phần tử nhỏ nhất bằng cách duyệt mảng có thời gian \(\Theta(n)\): chi phí tăng theo bậc tuyến tính.

Về trực giác:

- \(O(g(n))\) đưa ra một chặn trên theo bậc tăng trưởng.
- \(\Omega(g(n))\) đưa ra một chặn dưới theo bậc tăng trưởng.
- \(\Theta(g(n))\) diễn đạt việc có cả hai chặn cùng bậc.

Nói thời gian là \(O(n)\) không có nghĩa chương trình chạy đúng \(n\) mili giây, cũng không tự nói đây là trường hợp xấu nhất, trung bình hay tốt nhất. Cần nêu rõ đại lượng và trường hợp đang phân tích.

Thời gian đo được còn phụ thuộc vào kích thước phần tử, cách truy cập bộ nhớ, thiết bị, ngôn ngữ và dữ liệu cụ thể. Với số nguyên có độ dài tùy ý, ngay cả phép cộng cũng cần xét số bit của toán hạng; giả định “một phép toán là hằng số” phải phù hợp với bài toán.

### 7.3. Chứng minh giới hạn của mọi lời giải trong một mô hình

Trong mô hình chỉ được so sánh các phần tử, tìm giá trị nhỏ nhất trong \(n\) phần tử cần ít nhất \(n-1\) phép so sánh ở trường hợp xấu nhất.

Lý do: để loại một phần tử khỏi khả năng là nhỏ nhất, cần có bằng chứng rằng nó lớn hơn hoặc bằng một phần tử được ưu tiên làm ứng viên nhỏ nhất qua so sánh thích hợp. Với đầu vào có các giá trị phân biệt, mỗi phần tử trừ phần tử nhỏ nhất phải từng thua một phép so sánh; một phép so sánh chỉ tạo ra một phần tử thua. Vì vậy cần ít nhất \(n-1\) phép so sánh cho những đầu vào này.

Thuật toán duyệt dùng đúng \(n-1\) phép so sánh giữa các giá trị, nên đạt chặn dưới đó. Toán học giúp nhận ra khi nên tìm thuật toán khác và khi thuật toán hiện tại đã tối ưu theo mô hình đã chọn.

## 8. Toán rời rạc giúp đếm cấu hình và nhận ra điều bất khả thi

### 8.1. Quy tắc nhân ước lượng số lựa chọn

Một mã gồm 4 ký tự, mỗi ký tự chọn trong 10 chữ số và được phép lặp, có:

\[
10^4 = 10.000
\]

chuỗi khả dĩ, nếu chấp nhận cả chữ số 0 ở đầu.

Nếu không cho phép lặp chữ số, số chuỗi trở thành:

\[
10 \times 9 \times 8 \times 7 = 5.040.
\]

Chỉ thay đổi một ràng buộc đã làm không gian lựa chọn khác đi. Phép đếm giúp ước lượng số ca cần duyệt, số trạng thái cần lưu và mức độ khả thi của một phương pháp thử hết.

### 8.2. Nguyên lý Dirichlet chứng minh va chạm phải tồn tại

Giả sử một hàm băm ánh xạ tập đầu vào có nhiều hơn \(m\) phần tử vào đúng \(m\) giá trị băm. Khi đó, tồn tại ít nhất hai đầu vào khác nhau có cùng giá trị băm.

Đây là hệ quả của nguyên lý Dirichlet: đưa nhiều hơn \(m\) đối tượng vào \(m\) ngăn thì ít nhất một ngăn chứa từ hai đối tượng trở lên.

Kết quả này không nói va chạm sẽ xuất hiện sau đúng bao nhiêu lần nhập trong một chương trình cụ thể. Nó cho thấy yêu cầu “không bao giờ va chạm trên toàn bộ miền lớn hơn miền kết quả” là bất khả thi. Thiết kế bảng băm vì vậy cần có cách xử lý va chạm.

### 8.3. Đồ thị biến phụ thuộc thành cấu trúc có thể phân tích

Cho ba công việc:

- \(A\): đọc cấu hình.
- \(B\): kết nối cơ sở dữ liệu, cần \(A\) hoàn thành.
- \(C\): chạy truy vấn kiểm tra, cần \(B\) hoàn thành.

Ta biểu diễn công việc bằng đỉnh, và phụ thuộc bằng cạnh có hướng:

```mermaid
flowchart LR
    A[Đọc cấu hình] --> B[Kết nối cơ sở dữ liệu]
    B --> C[Chạy truy vấn kiểm tra]
```

Với quy ước cạnh \(X \to Y\) nghĩa là \(X\) phải xong trước \(Y\), một thứ tự thực thi hợp lệ phải đặt đầu cạnh trước cuối cạnh. Trong đồ thị hữu hạn, nếu không có chu trình có hướng thì tồn tại một thứ tự như vậy. Nếu thêm phụ thuộc \(C \to A\), không công việc nào trong chu trình có thể bắt đầu theo các điều kiện đã cho.

Cùng một mô hình có thể mô tả thứ tự biên dịch, cài đặt gói, tiên quyết học phần hoặc luồng công việc.

## 9. Một quy trình áp dụng từ yêu cầu tới cài đặt

Khi gặp một bài toán mới, có thể đi qua sáu bước sau.

### Bước 1: Xác định đối tượng và câu hỏi

Ví dụ: “Tìm hai giao dịch của cùng một tài khoản có cùng mã tham chiếu”. Đối tượng là giao dịch; câu hỏi là tồn tại một cặp thỏa điều kiện, không phải liệt kê mọi cặp.

### Bước 2: Xác định miền và giả thiết

Mã tham chiếu có phân biệt chữ hoa chữ thường không? Mã rỗng có hợp lệ không? Một mã xuất hiện ở hai tài khoản có được coi là trùng không? Nếu chưa trả lời, ta chưa có đặc tả đủ rõ.

### Bước 3: Viết điều kiện toán học

Với dãy giao dịch \(t_0,\ldots,t_{n-1}\), cần xác định có tồn tại chỉ số \(i,j\) sao cho:

\[
0 \le i < j < n,
\quad account(t_i)=account(t_j),
\quad reference(t_i)=reference(t_j).
\]

Điều kiện \(i<j\) loại việc so sánh một giao dịch với chính nó và tránh đếm hai lần cùng một cặp.

### Bước 4: Chọn thuật toán và cấu trúc

Có thể duyệt mọi cặp, hoặc duyệt từng giao dịch và lưu các khóa `(account, reference)` đã gặp. Hai cách cần cùng một định nghĩa về bằng nhau của khóa.

### Bước 5: Giải thích tính đúng đắn và chi phí

Với tập các khóa đã gặp, bất biến tự nhiên là: trước khi xử lý giao dịch thứ \(i\), tập chứa đúng các khóa của những giao dịch đứng trước nó. Nếu khóa hiện tại đã có, ta tìm được một cặp; nếu không, thêm khóa và tiếp tục.

Cách duyệt mọi cặp có \(\Theta(n^2)\) phép kiểm tra cặp trong trường hợp không tìm thấy. Với bảng băm và các giả định thích hợp về chi phí tính băm, so sánh khóa và phân bố băm, cách lưu khóa có thể đạt thời gian kỳ vọng \(O(n)\) và dùng thêm \(O(n)\) mục lưu trữ. Đây là đánh đổi thời gian với bộ nhớ; thời gian của bảng băm không được bảo đảm chỉ bằng cách gọi cấu trúc đó là một “tập hợp”.

### Bước 6: Kiểm tra mô hình bằng các ca có ý nghĩa

Xét ít nhất: dãy rỗng, một giao dịch, cặp trùng ở cuối dãy, cùng mã nhưng khác tài khoản, cùng tài khoản nhưng khác mã, và dữ liệu có mã cần chuẩn hóa. Các ca này xuất phát trực tiếp từ đặc tả và giả thiết.

## 10. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu chính xác hơn |
| --- | --- |
| Biết nhiều công thức là đủ để giải bài toán | Cần chọn đúng mô hình, miền dữ liệu và giả thiết trước khi dùng công thức |
| Chạy đúng vài ví dụ nghĩa là thuật toán luôn đúng | Ví dụ giúp kiểm tra; khẳng định tổng quát cần lập luận bao phủ miền đầu vào |
| Một phản ví dụ làm cả phương pháp toán học vô ích | Phản ví dụ giúp tìm phát biểu sai, giả thiết thiếu hoặc bước suy luận không hợp lệ |
| \(O(n)\) luôn nhanh hơn \(O(n^2)\) với mọi kích thước | Ký hiệu tiệm cận không giữ nguyên hằng số và không xác định điểm giao ở dữ liệu nhỏ |
| Hàm băm tốt không thể va chạm | Khi miền đầu vào lớn hơn miền kết quả, va chạm tồn tại theo nguyên lý đếm |
| Chứng minh trên số nguyên áp dụng nguyên vẹn cho `int` | Phải xét giới hạn biểu diễn, tràn số và ngữ nghĩa phép toán của cài đặt |
| Mô hình càng phức tạp càng chính xác | Mô hình cần giữ những yếu tố ảnh hưởng tới câu hỏi đang giải; chi tiết thừa có thể làm khó suy luận |

## 11. Tự kiểm tra mức hiểu

### Câu 1

Yêu cầu: người dùng được tải tệp khi đã đăng nhập và có gói trả phí hoặc đang trong thời gian dùng thử. Đặt \(L\), \(P\), \(T\) tương ứng. Viết công thức nếu việc đăng nhập là bắt buộc cho cả hai nhóm.

**Gợi ý trả lời:** \(L \land (P \lor T)\).

### Câu 2

Một chương trình cần xác nhận mọi phần tử của mảng đều dương. Chỉ tìm thấy một phần tử dương có đủ để trả `true` không?

**Gợi ý trả lời:** Không. Một phần tử dương chỉ chứng minh sự tồn tại. Với mảng không rỗng, cần kiểm tra toàn bộ phần tử hoặc dừng sớm ngay khi thấy một phần tử không dương. Cách xử lý mảng rỗng phụ thuộc vào đặc tả; phát biểu toán học “mọi phần tử đều dương” đúng trên tập chỉ số rỗng.

### Câu 3

Muốn tìm số nhỏ nhất, tại sao khởi tạo `best = 0` có thể sai?

**Gợi ý trả lời:** Với mảng `[4, 7]`, giá trị 0 nhỏ hơn mọi phần tử nhưng không thuộc mảng. Khởi tạo từ phần tử đầu giúp bảo đảm cả tính nhỏ nhất lẫn điều kiện xuất hiện trong đầu vào.

### Câu 4

Nếu tăng kích thước dữ liệu từ \(n\) lên \(2n\), số cặp phần tử khác nhau tăng xấp xỉ bao nhiêu lần khi \(n\) lớn?

**Gợi ý trả lời:** Xấp xỉ bốn lần, vì \(n(n-1)/2\) có bậc tăng trưởng bậc hai.

### Câu 5

Một hàm ánh xạ 1.001 mã đầu vào khác nhau vào 1.000 giá trị kết quả có thể luôn cho kết quả khác nhau với mỗi đầu vào không?

**Gợi ý trả lời:** Không. Ít nhất hai đầu vào phải cùng kết quả theo nguyên lý Dirichlet.

## 12. Cách học nền tảng toán trong các bài tiếp theo

Khi học mỗi khái niệm, hãy giữ ba câu hỏi đi cùng nhau: ký hiệu nói điều gì, nó mô hình hóa vấn đề phần mềm nào, và những giả thiết nào làm cho lập luận đúng.

Bạn có thể bắt đầu bằng logic và tập hợp để viết phát biểu rõ ràng, tiếp tục với quan hệ và hàm để mô tả cấu trúc, rồi học các cách chứng minh và quy nạp để lý giải hành vi. Các công cụ đếm, tổng, truy hồi và tăng trưởng sau đó giúp phân tích số khả năng cũng như chi phí thuật toán.

Thói quen quan trọng là nối yêu cầu, mô hình, thuật toán và bằng chứng. Khi bốn phần này khớp nhau, việc chọn cấu trúc dữ liệu, phát hiện lỗi và giải thích giới hạn của một lời giải trở nên có cơ sở hơn.