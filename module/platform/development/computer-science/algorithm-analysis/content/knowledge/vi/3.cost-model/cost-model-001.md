# Chọn phép toán cơ bản và đơn vị đo chi phí

Khi phân tích một thuật toán, ta thường muốn trả lời câu hỏi: khối lượng công việc tăng lên như thế nào khi dữ liệu đầu vào lớn dần? Muốn trả lời có ý nghĩa, trước hết phải xác định **đang đếm công việc gì** và **mỗi đơn vị công việc được tính ra sao**. Một thuật toán có thể thực hiện phép so sánh, phép cộng, truy cập bộ nhớ, cấp phát vùng nhớ và đọc dữ liệu từ đĩa. Các hoạt động này không nhất thiết có cùng chi phí.

Bài học này thuộc chương **Mô hình tính chi phí** của học phần phân tích thuật toán. Nội dung tập trung vào cách chọn phép toán cơ bản, xác định kích thước đầu vào và công bố mô hình chi phí để kết quả phân tích có thể được hiểu và so sánh đúng.

Sau bài học, người học có thể:

- Xác định các tham số mô tả kích thước đầu vào của một bài toán.
- Chọn phép toán cơ bản phù hợp với mục tiêu và cấu trúc của thuật toán.
- Phân biệt số lần thực hiện phép toán với thời gian chạy thực tế.
- Mô tả đơn vị chi phí bằng mô hình RAM, mô hình chi phí có trọng số, mô hình bit hoặc mô hình I/O.
- Thiết lập biểu thức đếm phép toán và giải thích các giả định đứng sau biểu thức đó.

## 1. Vì sao phải chọn phép toán và đơn vị đo?

Mã nguồn chỉ cho biết những câu lệnh được viết ra. Để phân tích, ta cần chuyển các câu lệnh đó thành một đại lượng có thể đếm được. Chẳng hạn, với thuật toán tìm một phần tử trong mảng, ta có thể đếm số lần so sánh khóa với phần tử mảng. Với thuật toán sắp xếp, số lần so sánh khóa thường là một thước đo hữu ích. Với thuật toán đồ thị, số lần duyệt cạnh hoặc số lần lấy một đỉnh ra khỏi hàng đợi có thể phản ánh khối lượng công việc.

**Phép toán cơ bản** là thao tác được chọn làm đại diện để đo một phần quan trọng của công việc thuật toán. Nó thường là thao tác được lặp lại nhiều lần, gắn trực tiếp với nhiệm vụ cần giải quyết và có thể đếm được trong từng lần chạy.

**Đơn vị chi phí** quy định cách tính giá phải trả cho một thao tác hoặc một tài nguyên. Ví dụ:

- Một phép so sánh hai số nguyên có độ rộng cố định được tính là một đơn vị trong mô hình RAM đơn giản.
- Một lần đọc một khối dữ liệu từ đĩa được tính là một phép truyền khối trong mô hình I/O.
- Một phép toán trên số nguyên lớn có thể được tính theo số thao tác bit thay vì tính cả phép toán là một đơn vị.
- Bộ nhớ có thể được đo bằng số từ máy, số byte hoặc lượng bộ nhớ phụ cực đại được giữ đồng thời.

Không có một đơn vị duy nhất phù hợp với mọi thuật toán. Đếm phép so sánh là hợp lý khi so sánh khóa chi phối công việc, nhưng có thể gây hiểu nhầm nếu mỗi lần so sánh phải xử lý một chuỗi rất dài. Đếm số phép toán số học có thể phù hợp với một chương trình tính toán ma trận, nhưng chưa chắc phản ánh đúng thuật toán bị giới hạn bởi truy cập đĩa.

Vì vậy, một kết quả phân tích chỉ rõ ràng khi người viết công bố ít nhất ba điều: kích thước đầu vào được hiểu thế nào, phép toán hoặc tài nguyên nào được đo, và mô hình quy định chi phí của đơn vị đó.

## 2. Xác định kích thước đầu vào

Trước khi đếm phép toán, hãy xác định biến mô tả quy mô dữ liệu. Ký hiệu $n$ thường được dùng cho số phần tử, nhưng không phải bài toán nào cũng chỉ có một tham số.

| Dạng bài toán | Tham số thường dùng | Ý nghĩa |
|---|---|---|
| Tìm kiếm hoặc sắp xếp mảng | $n$ | Số phần tử trong mảng |
| Đồ thị | $V, E$ | Số đỉnh và số cạnh |
| Ma trận | $r, c$, hoặc $n$ | Số hàng, số cột; $n$ nếu là ma trận vuông |
| Chuỗi | $n$, $L$ | Số chuỗi và độ dài chuỗi, tùy bài toán |
| Số nguyên lớn | $b$ | Số bit cần biểu diễn một giá trị |
| Tệp dữ liệu | $N$, $B$ | Số bản ghi và số bản ghi trong một khối I/O |

Chẳng hạn, hai đồ thị có cùng số đỉnh nhưng số cạnh rất khác nhau có thể tạo ra khối lượng công việc khác nhau. Nếu thuật toán duyệt từng cạnh, chỉ dùng $V$ để mô tả kích thước là chưa đủ; cần cả $E$. Tương tự, hai mảng có cùng số phần tử nhưng chứa các số nguyên có độ dài bit rất khác nhau có thể có chi phí số học khác nhau.

Khi có nhiều tham số, hãy giữ chúng trong biểu thức cho đến khi có căn cứ để rút gọn. Viết $T(V,E)$ thường cung cấp thông tin rõ hơn việc tùy tiện thay mọi thứ bằng một biến $n$. Nếu cần một tham số tổng hợp, phải nói rõ cách định nghĩa nó, ví dụ kích thước đầu vào tính theo tổng số bit được mã hóa.

## 3. Cách chọn phép toán cơ bản

Có thể chọn phép toán theo quy trình sau.

1. **Xác định nhiệm vụ chính.** Thuật toán đang tìm kiếm, sắp xếp, tính toán số học, duyệt đồ thị hay truyền dữ liệu?
2. **Tìm thao tác lặp lại gắn với nhiệm vụ.** Xem các vòng lặp, lời gọi đệ quy và thao tác trên cấu trúc dữ liệu. Xác định thao tác nào được thực hiện nhiều lần hoặc phản ánh trực tiếp công việc cần làm.
3. **Kiểm tra khả năng đếm.** Với một đầu vào cụ thể, có thể xác định số lần thao tác xảy ra bằng cách lần theo thuật toán hay không?
4. **Kiểm tra giả định về chi phí.** Mỗi lần thao tác có thể xem là hằng số không? Chi phí có phụ thuộc vào độ dài dữ liệu, kích thước số hay vị trí truy cập không?
5. **Nêu rõ lựa chọn.** Ghi tên phép toán, đơn vị và lý do chọn. Nếu nhiều thao tác đều quan trọng, hãy đếm riêng từng loại.

Một số lựa chọn thường gặp:

| Bài toán hoặc thuật toán | Phép toán cơ bản có thể chọn | Khi nào lựa chọn này hữu ích? |
|---|---|---|
| Tìm kiếm trong mảng | So sánh khóa cần tìm với một phần tử | Số phép so sánh phản ánh số vị trí đã kiểm tra |
| Sắp xếp | So sánh hai khóa | Phù hợp khi so sánh quyết định thứ tự và chiếm phần đáng kể công việc |
| Nhân hai ma trận | Nhân hai phần tử vô hướng; hoặc phép cộng tích | Cho phép đếm trực tiếp các phép toán số học của vòng lặp ba tầng |
| Duyệt đồ thị | Kiểm tra hoặc duyệt một cạnh; lấy một đỉnh khỏi hàng đợi | Phù hợp khi khối lượng công việc phụ thuộc vào $V$ và $E$ |
| Tìm ước chung lớn nhất bằng Euclid | Phép chia lấy dư | Số vòng lặp gắn với số lần cập nhật cặp số |
| Xử lý tệp lớn | Đọc hoặc ghi một khối dữ liệu | Phù hợp khi truyền dữ liệu giữa bộ nhớ trong và thiết bị lưu trữ là chi phí chính |

Phép toán được chọn không nhất thiết là thao tác duy nhất cần quan tâm. Ví dụ, với sắp xếp, số phép so sánh có thể là thước đo tốt để phân tích lý thuyết; khi triển khai trên dữ liệu lớn, số lần di chuyển phần tử hoặc truy cập bộ nhớ cũng có thể ảnh hưởng đáng kể. Nếu một thao tác được chọn không phản ánh được nút thắt của hệ thống, hãy bổ sung một thước đo khác thay vì cố diễn giải một con số duy nhất thành toàn bộ chi phí.

## 4. Các mô hình đơn vị chi phí

### 4.1. Mô hình RAM và giả định chi phí đơn vị

Mô hình RAM (Random Access Machine) trừu tượng hóa máy tính thành một máy có bộ xử lý thực hiện từng thao tác và bộ nhớ cho phép truy cập theo địa chỉ. Trong mô hình RAM đơn giản, các thao tác nguyên thủy trên một từ máy, chẳng hạn cộng, trừ, so sánh, gán hoặc đọc một ô nhớ, thường được giả định có chi phí $O(1)$.

Giả định này hữu ích vì giúp tập trung vào cách số lần thao tác tăng theo kích thước đầu vào, thay vì phụ thuộc vào một bộ xử lý cụ thể. Tuy nhiên, cần hiểu đúng phạm vi của nó:

- Một từ máy có độ rộng cố định chỉ chứa được giá trị trong một phạm vi nhất định.
- Phép toán trên một số nguyên tùy ý lớn không mặc nhiên có chi phí hằng số.
- Mô hình đơn giản thường không mô tả đầy đủ cache, phân cấp bộ nhớ, truy cập đĩa hay độ trễ mạng.
- Chi phí hằng số trong mô hình là giả định phân tích, không có nghĩa mọi lệnh trên máy thật mất cùng số chu kỳ.

Nếu một thuật toán thực hiện $C(n)$ lần phép toán cơ bản và mỗi lần được tính một đơn vị, ta có thể dùng $C(n)$ làm hàm chi phí theo mô hình đó. Nếu các thao tác đều được tính với chi phí hằng số và số lần thực hiện của chúng có cùng bậc tăng trưởng, phép toán đại diện thường đủ để xác định bậc tiệm cận.

### 4.2. Mô hình chi phí có trọng số

Trong một mô hình chi tiết hơn, mỗi loại thao tác có một trọng số riêng. Gọi $N_i(n)$ là số lần thực hiện thao tác loại $i$, và $c_i$ là chi phí của một lần thao tác đó. Khi ấy:

\[
T(n) = \sum_{i=1}^{k} c_i N_i(n) + T_{\text{phụ}}(n)
\]

Trong đó $T_{\text{phụ}}(n)$ có thể bao gồm chi phí điều khiển vòng lặp, khởi tạo, cấp phát hoặc những thao tác chưa được liệt kê riêng. Nếu đang phân tích theo mô hình RAM đơn giản, các chi phí nguyên thủy thường được coi là hằng số. Nếu đang ước lượng trên một nền tảng cụ thể, các trọng số có thể được ước lượng từ phép đo hoặc tài liệu phần cứng.

Mô hình có trọng số hữu ích khi phép nhân đắt hơn phép cộng, truy cập bộ nhớ có chi phí đáng kể, hoặc các thao tác có đặc tính rất khác nhau. Các trọng số phải cùng một hệ đơn vị, chẳng hạn chu kỳ xử lý hoặc giây. Không cộng trực tiếp số byte với số giây nếu chưa có quy tắc chuyển đổi.

### 4.3. Mô hình độ phức tạp bit

Trong mô hình độ phức tạp bit, chi phí được tính theo số thao tác trên bit của dữ liệu. Mô hình này quan trọng với số nguyên lớn, số hữu tỉ, mật mã và các thuật toán số học.

Ví dụ, cộng hai số nguyên có $b$ bit cần xử lý một số lượng bit tỷ lệ với $b$, nên phép cộng không còn được xem là một thao tác hằng số khi $b$ tăng. Phép nhân số nguyên lớn cũng có chi phí phụ thuộc vào độ dài biểu diễn và thuật toán nhân được sử dụng. Vì vậy, khi dữ liệu có thể tăng độ dài, hãy đưa số bit $b$ vào mô hình thay vì chỉ đếm số phép toán số học.

Trong mô hình RAM từ máy, một phép toán trên một từ có độ rộng cố định có thể được tính là hằng số. Trong mô hình bit, cùng một phép toán trên một số có hàng nghìn bit cần được phân tích chi tiết hơn. Hai kết quả này không mâu thuẫn; chúng đang trả lời hai câu hỏi dưới hai mô hình khác nhau.

### 4.4. Mô hình I/O và mô hình song song

Với dữ liệu lớn hơn nhiều so với bộ nhớ chính, thời gian truyền dữ liệu giữa bộ nhớ trong và thiết bị lưu trữ có thể chi phối. Mô hình I/O thường chia dữ liệu thành các khối, mỗi khối chứa $B$ phần tử, rồi đếm số lần truyền khối. Chẳng hạn, với $N>0$, đọc tuần tự $N$ phần tử cần khoảng $\Theta(1 + N/B)$ lần đọc khối nếu dữ liệu được lưu liên tục; nếu tệp rỗng thì không cần truyền khối. Trong trường hợp này, đếm số phép cộng của chương trình có thể không phản ánh chi phí chính.

Với thuật toán song song, hai đại lượng quan trọng là:

- **Work (W):** tổng số thao tác mà tất cả bộ xử lý phải thực hiện.
- **Span (S):** độ dài đường phụ thuộc dài nhất, tức số bước tối thiểu trên đường tính toán tuần tự dài nhất.

Với $P$ bộ xử lý, thời gian chạy song song bị chặn dưới bởi cả $W/P$ và $S$, chưa tính đầy đủ chi phí điều phối, đồng bộ và truyền dữ liệu. Do đó, chỉ đếm tổng số phép toán chưa đủ để đánh giá mức độ song song hóa.

## 5. Từ phép toán cơ bản đến hàm chi phí

Sau khi chọn phép toán và mô hình, ta đếm số lần thực hiện theo kích thước đầu vào. Gọi $C(n)$ là số lần thực hiện phép toán cơ bản trên đầu vào có kích thước $n$. Các bước phân tích thường là:

1. Xác định vị trí phép toán trong mã giả hoặc mã nguồn.
2. Đếm số lần vòng lặp chứa phép toán chạy; với đệ quy, lập quan hệ truy hồi cho số lần gọi hoặc số phép toán.
3. Xác định số lần thực hiện có phụ thuộc dữ liệu đầu vào hay không.
4. Tách trường hợp tốt nhất, xấu nhất hoặc trung bình khi số lần thao tác thay đổi theo dữ liệu.
5. Chuyển số lần thao tác thành hàm chi phí theo mô hình đã công bố.

Nếu chỉ đo một phép toán cơ bản với chi phí đơn vị, hàm chi phí có thể chính là $C(n)$. Nếu đếm nhiều loại thao tác, dùng tổng có trọng số. Sau đó mới rút gọn về ký pháp tiệm cận như $O(n)$, $\Theta(n^2)$ hoặc $\Omega(n\log n)$, tùy kết quả và loại cận đang xét.

Không nên bỏ qua trường hợp đầu vào. Một thuật toán có thể dừng ngay khi tìm thấy kết quả, nên số phép toán thay đổi theo vị trí phần tử hoặc theo cấu trúc dữ liệu. Cũng cần phân biệt:

- **Tốt nhất:** số thao tác ít nhất trong các đầu vào có cùng kích thước.
- **Xấu nhất:** số thao tác nhiều nhất trong các đầu vào có cùng kích thước.
- **Trung bình hoặc kỳ vọng:** số thao tác trung bình theo một phân phối đầu vào đã nêu rõ.

Trung bình không có nghĩa là lấy trung bình tùy ý giữa trường hợp tốt nhất và xấu nhất. Muốn tính kỳ vọng, phải mô tả phân phối hoặc giả định xác suất.

## 6. Ví dụ 1: Chọn phép so sánh cho tìm kiếm tuyến tính

Xét thuật toán tìm giá trị `x` trong mảng `A` gồm $n$ phần tử. Ta chọn phép toán cơ bản là **so sánh `A[i]` với `x`** vì mỗi phần tử được kiểm tra bằng phép so sánh này và kết quả so sánh quyết định thuật toán có thể dừng hay không.

```text
LinearSearch(A, x):
    n = length(A)
    for i = 0 to n - 1:
        if A[i] == x:
            return i
    return -1
```

Đặt $C(n)$ là số phép so sánh khóa. Nếu `x` xuất hiện ở vị trí $k$, với chỉ số bắt đầu từ 0, thuật toán thực hiện $k+1$ phép so sánh. Nếu không xuất hiện, thuật toán thực hiện $n$ phép so sánh.

| Trường hợp | Số phép so sánh khóa |
|---|---:|
| Tìm thấy ngay phần tử đầu tiên | $1$ |
| Tìm thấy ở vị trí $k$ | $k+1$ |
| Không tìm thấy | $n$ |
| Xấu nhất | $n$ |

Trường hợp tốt nhất có $C(n)=1$ khi $n\geq 1$. Trường hợp xấu nhất có $C(n)=n$, do đó số phép so sánh trong trường hợp xấu nhất là $\Theta(n)$.

Nếu biết chắc `x` có mặt và vị trí của nó phân bố đều trên $n$ vị trí, kỳ vọng số phép so sánh là:

\[
\mathbb{E}[C(n)] = \frac{1+2+\cdots+n}{n} = \frac{n+1}{2}
\]

Nếu xác suất `x` có mặt là $q$, và khi có mặt thì vị trí phân bố đều, còn khi không có mặt thì thuật toán phải kiểm tra hết mảng, ta có:

\[
\mathbb{E}[C(n)] = q\frac{n+1}{2} + (1-q)n
\]

Các công thức kỳ vọng trên phụ thuộc vào giả định phân phối đã nêu. Nếu dữ liệu thường đặt phần tử cần tìm ở đầu mảng, kỳ vọng thực tế sẽ khác.

Trong mô hình RAM với phần tử có kích thước cố định, mỗi phép so sánh được tính là một đơn vị. Khi đó số phép so sánh là một thước đo phù hợp cho bậc thời gian của tìm kiếm tuyến tính. Tuy nhiên, nếu mỗi phần tử là một chuỗi có độ dài tối đa $L$, một phép so sánh chuỗi có thể phải kiểm tra đến $L$ ký tự. Khi ấy, cần tính thêm độ dài chuỗi hoặc dùng mô hình chi phí có trọng số; không nên tự động xem mỗi phép so sánh chuỗi là $O(1)$.

## 7. Ví dụ 2: Nhiều loại phép toán trong nhân ma trận

Giả sử $n\geq 1$. Xét phép nhân hai ma trận vuông $A$ và $B$, mỗi ma trận có kích thước $n\times n$. Phần tử ở hàng $i$, cột $j$ của ma trận kết quả là tổng của $n$ tích tương ứng.

```text
MatrixMultiply(A, B):
    for i = 0 to n - 1:
        for j = 0 to n - 1:
            s = A[i][0] * B[0][j]
            for k = 1 to n - 1:
                s = s + A[i][k] * B[k][j]
            C[i][j] = s
    return C
```

Ta có thể chọn phép nhân vô hướng làm phép toán cơ bản. Mỗi phần tử của $C$ cần $n$ phép nhân và có $n^2$ phần tử kết quả, nên tổng số phép nhân là:

\[
M(n) = n^2\cdot n = n^3
\]

Nếu chọn phép cộng làm phép toán cơ bản, mỗi phần tử kết quả cần $n-1$ phép cộng để cộng các tích, nên:

\[
A(n) = n^2(n-1)
\]

Hai lựa chọn đều hợp lý, nhưng chúng đo hai loại thao tác khác nhau. Nếu mỗi phép nhân và phép cộng có chi phí hằng số tương ứng $c_m$ và $c_a$, ta có thể mô tả phần chi phí số học bằng:

\[
T_{\text{số học}}(n) = c_m n^3 + c_a n^2(n-1)
\]

Với mô hình RAM và chi phí hằng số cho phép toán vô hướng, thời gian, kể cả chi phí điều khiển vòng lặp, có bậc $\Theta(n^3)$. Nếu các phần tử là số nguyên lớn, chi phí của phép nhân và phép cộng phụ thuộc vào số bit của chúng; khi đó cần chuyển sang mô hình bit hoặc đưa độ dài bit vào hàm chi phí.

Ví dụ này cho thấy phép toán cơ bản là một lựa chọn phân tích. Người viết phải nêu lựa chọn ấy, và có thể đếm nhiều loại thao tác khi cần mô tả chi phí chính xác hơn.

## 8. Đo bộ nhớ, I/O và thời gian thực nghiệm

Phân tích thuật toán không chỉ có thời gian. Cũng cần xác định đơn vị đo phù hợp cho tài nguyên đang quan tâm.

**Bộ nhớ:** Có thể đếm số ô nhớ, số từ máy hoặc số byte. Với độ phức tạp không gian phụ, thường đếm lượng bộ nhớ bổ sung cực đại được sử dụng trong quá trình chạy, không tính vùng lưu đầu vào. Tuy nhiên, một số tài liệu tính cả đầu vào và đầu ra; vì vậy cần nêu quy ước. Bộ nhớ đỉnh khác với tổng số byte đã cấp phát trong suốt quá trình chạy: vùng nhớ được giải phóng rồi cấp phát lại có thể làm tổng lượng cấp phát lớn nhưng không đồng thời chiếm cùng một lượng bộ nhớ.

**I/O:** Có thể đếm số lần đọc/ghi khối, số byte truyền hoặc số yêu cầu truy cập. Với hệ thống xử lý tệp lớn, số lần truyền khối thường có ý nghĩa hơn số phép toán số học. Phải nêu kích thước khối và giả định về cách dữ liệu được bố trí.

**Thời gian thực nghiệm:** Có thể đo bằng giây, mili giây hoặc chu kỳ xử lý. Kết quả phụ thuộc vào bộ xử lý, bộ nhớ, hệ điều hành, trình biên dịch, cách biên dịch, dữ liệu thử và tải của hệ thống. Một phép đo thời gian là bằng chứng về lần chạy trên điều kiện cụ thể; nó không tự chứng minh cận tiệm cận cho mọi đầu vào.

Để đối chiếu lý thuyết với thực nghiệm, có thể thêm bộ đếm cho phép toán cơ bản rồi chạy nhiều kích thước và nhiều dạng dữ liệu. Bộ đếm giúp kiểm tra số lần thao tác; đồng hồ giúp quan sát thời gian thực tế. Hai phép đo trả lời hai câu hỏi khác nhau và nên được ghi riêng.

## 9. Những sai lầm thường gặp

- **Chọn thao tác dễ đếm nhưng không đại diện cho công việc.** Ví dụ, chỉ đếm số lần gán trong một thuật toán mà chi phí chính nằm ở việc đọc dữ liệu từ đĩa.
- **Không công bố mô hình.** Nói một phép nhân là một đơn vị mà không nói số có độ dài cố định hay số nguyên lớn sẽ khiến kết quả thiếu điều kiện áp dụng.
- **Chỉ dùng một tham số đầu vào.** Với đồ thị, bỏ qua số cạnh có thể làm mất phần lớn thông tin về quy mô công việc.
- **Thay đổi phép toán giữa chừng.** Nếu lúc đầu đếm phép so sánh nhưng sau đó diễn giải kết quả như số lần truy cập bộ nhớ, lập luận không còn nhất quán.
- **Đánh đồng số phép toán với số giây.** Một triệu phép toán không tương ứng với một khoảng thời gian cố định trên mọi máy và mọi chương trình.
- **Tính trung bình mà không nêu phân phối.** Kỳ vọng chỉ có ý nghĩa khi giả định xác suất của đầu vào được xác định.
- **Bỏ qua chi phí của dữ liệu có độ dài biến đổi.** So sánh chuỗi, số học số lớn và xử lý bản ghi dài có thể tốn nhiều công việc hơn một thao tác nguyên thủy trên từ máy.

## 10. Quy trình kiểm tra trước khi kết luận

Trước khi công bố kết quả phân tích, hãy tự kiểm tra:

- [ ] Đã mô tả đầu vào và các tham số kích thước cần thiết.
- [ ] Đã nêu phép toán cơ bản hoặc các loại thao tác được đếm.
- [ ] Đã chỉ rõ đơn vị chi phí và mô hình máy tính được giả định.
- [ ] Đã giải thích vì sao phép toán được chọn phản ánh công việc của thuật toán.
- [ ] Đã đếm đúng số lần thao tác theo cấu trúc vòng lặp, điều kiện dừng hoặc đệ quy.
- [ ] Đã phân biệt trường hợp tốt nhất, xấu nhất và kỳ vọng khi cần.
- [ ] Đã kiểm tra xem chi phí một thao tác có phụ thuộc vào độ dài dữ liệu hay không.
- [ ] Đã tách kết quả đếm thao tác khỏi số đo thời gian thực nghiệm.

## 11. Bài tập tự luyện

**Bài 1.** Một thuật toán duyệt mảng từ trái sang phải để tìm phần tử nhỏ nhất. Thuật toán khởi tạo `minValue = A[0]`, sau đó so sánh từng phần tử còn lại với `minValue` và cập nhật nếu cần. Hãy chọn phép toán cơ bản và xác định số phép so sánh theo $n$, với $n\geq 1$.

**Gợi ý đáp án:** Chọn phép so sánh hai giá trị. Phần tử đầu tiên được dùng để khởi tạo nên vòng lặp còn lại thực hiện đúng $n-1$ phép so sánh. Số phép so sánh là $C(n)=n-1$, thuộc $\Theta(n)$. Số lần cập nhật biến `minValue` phụ thuộc vào thứ tự dữ liệu và là một đại lượng khác.

**Bài 2.** Một chương trình đọc tuần tự $N$ bản ghi từ tệp. Thiết bị lưu trữ truyền mỗi lần một khối gồm $B$ bản ghi. Nếu tệp được lưu liên tục, nên chọn đơn vị chi phí nào để đánh giá phần đọc dữ liệu?

**Gợi ý đáp án:** Chọn một lần truyền khối làm đơn vị chi phí I/O. Với $N>0$, số lần đọc khối xấp xỉ $\lceil N/B\rceil$, thuộc $\Theta(1+N/B)$; nếu tệp rỗng thì số lần đọc khối bằng 0. Đếm số phép so sánh hoặc số phép gán trong chương trình không phản ánh trực tiếp lượng dữ liệu phải truyền từ thiết bị lưu trữ.

**Bài 3.** Một thuật toán cộng hai số nguyên có độ dài tối đa $b$ bit. Vì sao không nên mặc định phép cộng luôn có chi phí hằng số?

**Gợi ý đáp án:** Trong mô hình RAM từ máy, phép cộng trên một từ có độ rộng cố định thường được tính là $O(1)$. Nhưng khi $b$ tăng và số nguyên cần nhiều từ máy, thuật toán phải xử lý nhiều bit hoặc nhiều từ. Trong mô hình bit, chi phí phép cộng phụ thuộc vào $b$, thường tăng tuyến tính theo số bit. Cần chọn mô hình phù hợp với phạm vi giá trị đang xét.

## Kết luận

Chọn phép toán cơ bản là bước đặt nền cho mọi phép đếm chi phí. Một lựa chọn tốt phải gắn với nhiệm vụ của thuật toán, đếm được và phù hợp với tài nguyên muốn đánh giá. Đơn vị chi phí phải đi cùng mô hình tính toán: RAM, chi phí có trọng số, độ phức tạp bit, I/O hay song song. Khi nêu rõ các giả định này, hàm chi phí và kết luận tiệm cận mới có ý nghĩa, có thể kiểm tra và so sánh một cách công bằng.
