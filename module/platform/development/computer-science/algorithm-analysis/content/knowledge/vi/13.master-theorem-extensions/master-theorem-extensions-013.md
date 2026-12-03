# Chọn phương pháp giải thay vì ép mọi truy hồi vào một công thức

Không phải mọi hệ thức truy hồi đều có cùng cấu trúc. Có truy hồi chia bài toán thành các phần bằng nhau; có truy hồi tạo ra các bài toán con với kích thước khác nhau; có truy hồi chỉ giảm kích thước đi một đơn vị; cũng có truy hồi mô tả số cách hoặc số lời gọi đệ quy. Vì vậy, không thể áp dụng một công thức duy nhất cho tất cả.

Muốn giải truy hồi đúng, trước hết cần đọc cấu trúc của nó: số bài toán con, kích thước từng bài toán con, chi phí ngoài đệ quy, trường hợp cơ sở và đại lượng đang được đo. Từ những đặc điểm đó, ta chọn định lý Master, cây đệ quy, khai triển/telescoping, phương pháp thế, Akra–Bazzi hoặc công cụ dành cho truy hồi tuyến tính.

Bài học này đưa ra một quy trình lựa chọn có hệ thống. Mục tiêu không phải ghi nhớ thật nhiều công thức, mà là nhận ra giả định của từng phương pháp và biết chuyển sang công cụ khác khi truy hồi không thỏa các giả định ấy.

## 1. Đọc truy hồi trước khi chọn công cụ

Một truy hồi thường có dạng tổng quát:

\[
T(n)=\text{chi phí tại bước hiện tại}
+\text{chi phí của các bài toán con}.
\]

Trước khi giải, hãy xác định năm yếu tố:

1. **Số bài toán con:** mỗi lời gọi tạo ra bao nhiêu lời gọi nhỏ hơn?
2. **Kích thước bài toán con:** chúng có bằng nhau hay khác nhau? Giảm theo tỷ lệ hay giảm một lượng cố định?
3. **Chi phí ngoài đệ quy:** chia dữ liệu, ghép kết quả hoặc xử lý tại nút hiện tại tốn bao nhiêu?
4. **Trường hợp cơ sở:** truy hồi dừng ở kích thước nào và chi phí tại đó ra sao?
5. **Đại lượng cần phân tích:** số phép toán, thời gian, bộ nhớ, số lời gọi hay số nghiệm?

Ví dụ, hai truy hồi sau có hình thức khác nhau:

\[
T(n)=2T(n/2)+n
\]

và

\[
T(n)=T(n-1)+n.
\]

Truy hồi thứ nhất chia bài toán thành hai nửa, thích hợp để xem xét bằng định lý Master hoặc cây đệ quy. Truy hồi thứ hai chỉ có một bài toán con nhỏ hơn một đơn vị, phù hợp với khai triển thành tổng. Dùng Master cho truy hồi thứ hai là sai cấu trúc.

## 2. Bản đồ chọn phương pháp

| Cấu trúc truy hồi | Công cụ thường phù hợp | Câu hỏi cần trả lời |
| --- | --- | --- |
| `T(n)=aT(n/b)+f(n)` với `a`, `b` cố định | Định lý Master | Chi phí lá, mỗi mức hay gần gốc chi phối? |
| Có thể đếm chi phí theo từng mức | Cây đệ quy | Tổng chi phí của mức `j` là bao nhiêu? |
| Một hoặc vài lời gọi con, dễ lặp thế | Khai triển, telescoping | Tổng các khoản chi phí qua từng bước là gì? |
| Đã dự đoán được cận cần chứng minh | Phương pháp thế | Có thể chứng minh cận bằng quy nạp không? |
| Kích thước các bài toán con khác nhau theo tỷ lệ cố định | Akra–Bazzi hoặc cây đệ quy | Số mũ cân bằng giữa các nhánh là bao nhiêu? |
| Phụ thuộc vào các chỉ số trước như `T(n-1)`, `T(n-2)` | Truy hồi tuyến tính, phương trình đặc trưng hoặc hàm sinh | Nghiệm của phương trình đặc trưng có dạng nào? |
| Số nhánh, kích thước hoặc chi phí thay đổi phức tạp | Cây đệ quy, thế, tổng hóa hoặc công cụ chuyên biệt | Có thể lập cận theo từng nhóm mức hoặc trạng thái không? |

Đây là bản đồ định hướng, không phải danh sách quy tắc cứng. Một bài toán có thể dùng nhiều công cụ: cây đệ quy để đoán bậc, phương pháp thế để chứng minh, rồi kiểm tra điều kiện của định lý để trình bày kết quả gọn hơn.

## 3. Khi nào dùng định lý Master?

Định lý Master phù hợp với truy hồi chia đều dạng:

\[
T(n)=aT(n/b)+f(n),
\]

trong đó `a ≥ 1`, `b > 1` là các hằng số, có `a` bài toán con cùng kích thước `n/b`, và trường hợp cơ sở được xác định phù hợp. Đặt:

\[
d=\log_b a.
\]

Ta so sánh `f(n)` với `n^d`:

| Trường hợp | Điều kiện điển hình | Kết luận |
| --- | --- | --- |
| Chi phí lá chiếm ưu thế | `f(n)=O(n^(d-ε))` với `ε>0` | `T(n)=Θ(n^d)` |
| Chi phí các mức cân bằng | `f(n)=Θ(n^d log^k n)` với `k≥0` | `T(n)=Θ(n^d log^(k+1)n)` |
| Chi phí gần gốc chiếm ưu thế | `f(n)=Ω(n^(d+ε))` với `ε>0`, kèm điều kiện chính quy | `T(n)=Θ(f(n))` |

Ở trường hợp thứ ba, điều kiện chính quy thường được viết:

\[
a f(n/b)\le c f(n)
\]

với một hằng số `c<1` và mọi `n` đủ lớn. Cần kiểm tra các giả định của phiên bản định lý đang dùng, không chỉ so sánh số mũ.

### Ví dụ

Xét:

\[
T(n)=2T(n/2)+n.
\]

Ta có `a=2`, `b=2`, nên `d=log₂2=1`. Vì `f(n)=n=Θ(n^d)`, đây là trường hợp cân bằng với `k=0`:

\[
T(n)=\Theta(n\log n).
\]

Định lý Master ngắn gọn và hiệu quả khi truy hồi thỏa đúng dạng của nó. Nếu số bài toán con không bằng nhau, số lượng nhánh thay đổi hoặc kích thước giảm không theo một tỷ lệ cố định, cần cân nhắc phương pháp khác.

## 4. Khi nào dùng cây đệ quy?

Cây đệ quy biểu diễn mỗi lời gọi thành một nút. Tại mỗi mức, ta cộng chi phí ngoài đệ quy của tất cả các nút ở mức đó. Phương pháp này đặc biệt hữu ích khi:

- Muốn nhìn trực quan mức nào chi phối tổng chi phí.
- Kích thước các bài toán con không bằng nhau.
- `f(n)` có dạng phức tạp và cần tổng hóa theo mức.
- Định lý Master không áp dụng trực tiếp hoặc chưa cho trực giác rõ ràng.

Với truy hồi chia đều:

\[
T(n)=aT(n/b)+f(n),
\]

ở mức `j` có `a^j` nút, mỗi nút xử lý kích thước `n/b^j`. Tổng chi phí mức là:

\[
W_j=a^j f(n/b^j).
\]

Ta cần tính:

\[
T(n)=\sum_{j=0}^{h-1}W_j+W_{\text{leaf}},
\]

trong đó `h≈log_b n` là độ sâu và `W_leaf` là tổng chi phí ở các lá.

### Ví dụ: chi phí mỗi mức tăng

Xét:

\[
T(n)=3T(n/2)+n.
\]

Ở mức `j`, có `3^j` nút, mỗi nút tốn `n/2^j`. Do đó:

\[
W_j=3^j\frac{n}{2^j}=n\left(\frac32\right)^j.
\]

Chi phí mức tăng theo cấp số nhân. Các mức gần lá chi phối tổng; số lá có bậc `n^(log₂3)`. Vì vậy:

\[
T(n)=\Theta(n^{\log_2 3}).
\]

Cây đệ quy cho thấy rõ vì sao phần chi phí lá chi phối trong ví dụ này.

## 5. Khi nào dùng khai triển hoặc telescoping?

Nếu truy hồi chỉ có một lời gọi con hoặc giảm kích thước theo một lượng cố định, ta có thể lặp thế cho đến trường hợp cơ sở. Các khoản chi phí thu được thường tạo thành một tổng quen thuộc.

### Ví dụ giảm một đơn vị

Xét:

\[
T(1)=1,\qquad T(n)=T(n-1)+n.
\]

Khai triển:

\[
\begin{aligned}
T(n)&=T(n-1)+n\\
&=T(n-2)+(n-1)+n\\
&=T(1)+2+3+\cdots+n.
\end{aligned}
\]

Do tổng các số nguyên liên tiếp:

\[
T(n)=1+\frac{n(n+1)}2-1=\Theta(n^2).
\]

Nếu thay chi phí mỗi bước bằng hằng số:

\[
T(n)=T(n-1)+1,
\]

thì:

\[
T(n)=T(1)+(n-1)=\Theta(n).
\]

Định lý Master không phù hợp với các truy hồi này vì kích thước con là `n-1`, không phải `n/b` với `b>1` cố định.

### Telescoping cho hiệu hai trạng thái

Đôi khi ta biến truy hồi thành hiệu:

\[
T(n)-T(n-1)=g(n).
\]

Cộng hai vế từ `2` đến `n`:

\[
T(n)-T(1)=\sum_{k=2}^{n}g(k).
\]

Các số hạng trung gian triệt tiêu, nên ta chỉ còn tổng chi phí `g(k)`. Đây là kỹ thuật telescoping, hữu ích khi truy hồi có dạng hiệu hoặc có thể biến đổi thành dạng đó.

## 6. Khi nào dùng phương pháp thế?

Phương pháp thế dùng quy nạp để chứng minh một cận đã dự đoán. Nó phù hợp khi:

- Cây đệ quy hoặc khai triển đã gợi ý một kết quả.
- Ta chỉ cần cận trên hoặc cận dưới, không cần nghiệm chính xác.
- Truy hồi có `floor`, `ceil` hoặc nhiều kích thước con khiến việc dùng một định lý đóng khó hơn.
- Cần chứng minh chặt chẽ một giả thuyết về `O`, `Ω` hoặc `Θ`.

Quy trình là:

1. Đề xuất hàm ứng viên `U(n)`.
2. Phát biểu mệnh đề `T(n)≤U(n)`.
3. Kiểm tra các trường hợp cơ sở.
4. Giả sử mệnh đề đúng cho các kích thước nhỏ hơn.
5. Thế giả thuyết vào truy hồi và giữ đúng chiều bất đẳng thức.
6. Chọn hằng số để bước quy nạp khép kín.

### Ví dụ ngắn

Giả sử:

\[
T(1)\le d,\qquad T(n)\le 2T(n/2)+cn.
\]

Ta đoán `T(n)=O(n log n)` và thử chứng minh dạng mạnh hơn:

\[
T(n)\le Cn\log_2 n+Dn.
\]

Giả sử điều này đúng với `n/2`. Khi đó:

\[
\begin{aligned}
T(n)&\le 2T(n/2)+cn\\
&\le Cn\log_2(n/2)+Dn+cn\\
&=Cn\log_2 n+Dn+(c-C)n.
\end{aligned}
\]

Chọn `C≥c` và `D≥d`, ta thỏa bước quy nạp và trường hợp cơ sở. Suy ra `T(n)=O(n log n)`. Phương pháp thế chứng minh cận trên; muốn kết luận `Θ`, cần thêm cận dưới cùng bậc.

Nếu phép thế tạo ra phần dư không hấp thụ được, hãy tăng cường giả thuyết bằng hạng phụ hoặc dùng quy nạp mạnh. Một dự đoán đúng nhưng giả thuyết quá yếu vẫn có thể làm bước quy nạp thất bại.

## 7. Khi các bài toán con có kích thước khác nhau

Định lý Master chuẩn giả định các bài toán con có cùng kích thước `n/b`. Nếu một lời gọi tạo ra các bài toán con có tỷ lệ khác nhau, chẳng hạn:

\[
T(n)=T(n/3)+T(2n/3)+n,
\]

ta có thể bắt đầu bằng cây đệ quy. Ở mỗi nút, hai bài toán con phân chia kích thước đầu vào thành hai phần có tổng bằng `n`. Chi phí tại nút tỷ lệ với kích thước của nó, nên tổng chi phí của một mức không vượt quá `O(n)`. Với cách chia chính xác theo tỷ lệ `1/3` và `2/3`, trong ít nhất `⌊log_3 n⌋` mức đầu mọi nút vẫn có kích thước lớn hơn hằng số; tổng kích thước các nút ở mỗi mức đó vẫn là `n`, nên mỗi mức đóng góp `Θ(n)`. Chiều sâu lớn nhất là `O(log n)`. Vì vậy, tổng chi phí là:

\[
T(n)=\Theta(n\log n).
\]

Với các tỷ lệ chia không đều nhưng cố định và nhiều nhánh, Akra–Bazzi là một công cụ tổng quát hơn.

## 8. Akra–Bazzi cho các nhánh có tỷ lệ khác nhau

Một dạng truy hồi mà định lý Akra–Bazzi xử lý được là:

\[
T(x)=\sum_{i=1}^{k}a_iT(b_i x+h_i(x))+g(x),
\]

trong đó `aᵢ>0`, `0<bᵢ<1`, các hàm nhiễu `hᵢ(x)` đủ nhỏ so với `x` theo điều kiện của định lý, và `g(x)` thỏa các điều kiện chính quy thích hợp.

Ta tìm số `p` duy nhất thỏa:

\[
\sum_{i=1}^{k}a_i b_i^p=1.
\]

Trong phiên bản chuẩn, nghiệm có dạng tiệm cận:

\[
T(x)=\Theta\left(x^p\left(1+\int_1^x\frac{g(u)}{u^{p+1}}\,du\right)\right).
\]

Điều kiện kỹ thuật của định lý cần được kiểm tra trong tài liệu toán học tương ứng; công thức này không áp dụng tự động cho mọi truy hồi có nhiều nhánh.

### Ví dụ: T(n) = T(n/2) + T(n/4) + 1

Ở đây `a₁=a₂=1`, `b₁=1/2`, `b₂=1/4`, và `g(n)=1`. Số mũ `p` thỏa:

\[
\left(\frac12\right)^p+\left(\frac14\right)^p=1.
\]

Đặt `x=2^-p`, ta có `x+x²=1`, nên:

\[
x=\frac{\sqrt5-1}{2}=\frac1\varphi,
\qquad \varphi=\frac{1+\sqrt5}{2}.
\]

Do đó:

\[
p=\log_2\varphi.
\]

Với `g(u)=1`, tích phân `∫₁ˣ u^(-p-1)du` bị chặn khi `p>0`. Vì vậy:

\[
\boxed{T(n)=\Theta(n^{\log_2\varphi}).}
\]

Đây là ví dụ mà định lý Master chuẩn không dùng trực tiếp được do hai nhánh có tỷ lệ thu nhỏ khác nhau.

## 9. Khi truy hồi tuyến tính phù hợp hơn

Một truy hồi tuyến tính thường liên hệ giá trị hiện tại với một số giá trị trước đó:

\[
T(n)=c_1T(n-1)+c_2T(n-2)+\cdots+c_kT(n-k)+g(n).
\]

Nếu các hệ số `cᵢ` là hằng số, ta có thể dùng phương trình đặc trưng cho phần thuần nhất hoặc hàm sinh để tìm nghiệm.

### Ví dụ: truy hồi Fibonacci

Xét số lời gọi của thuật toán Fibonacci đệ quy ngây thơ, với các giá trị cơ sở `C(0)` và `C(1)` là hằng số dương:

\[
C(n)=C(n-1)+C(n-2)+1.
\]

Đặt `D(n)=C(n)+1`, ta được:

\[
D(n)=D(n-1)+D(n-2).
\]

Phương trình đặc trưng là:

\[
r^2-r-1=0.
\]

Nghiệm dương lớn nhất là:

\[
\varphi=\frac{1+\sqrt5}{2}.
\]

Vì nghiệm này có độ lớn lớn hơn nghiệm còn lại, số lời gọi tăng theo:

\[
C(n)=\Theta(\varphi^n).
\]

Nếu dùng quy hoạch động hoặc lưu hai giá trị Fibonacci trước đó, ta có thể tính giá trị thứ `n` trong `Θ(n)` thời gian; phiên bản chỉ giữ hai biến dùng `Θ(1)` không gian phụ trợ. Cùng một bài toán có các thuật toán khác nhau, nên truy hồi phải mô tả đúng thuật toán đang phân tích.

## 10. Những trường hợp cần công cụ khác

Một số truy hồi không thuộc trực tiếp các dạng cơ bản đã trình bày:

- **Số nhánh thay đổi theo `n`:** cây đệ quy có thể có số nút mỗi mức không theo một cấp số nhân cố định.
- **Kích thước con phụ thuộc dữ liệu:** thời gian có thể cần phân tích kỳ vọng hoặc phân tích trường hợp xấu nhất theo cấu hình đầu vào.
- **Nhiều trạng thái phụ thuộc lẫn nhau:** có thể cần quy hoạch động, hệ phương trình hoặc phân tích đồ thị phụ thuộc.
- **Truy hồi phi tuyến:** các công cụ của truy hồi tuyến tính hoặc Master không tự động áp dụng.
- **Truy hồi ngẫu nhiên:** cần xác định đại lượng kỳ vọng, xác suất thất bại hoặc cận xác suất cao; không thể chỉ giải một truy hồi thời gian tất định.
- **Hệ thức có hệ số biến thiên:** có thể cần so sánh, tổng hóa, hàm sinh hoặc kỹ thuật chuyên biệt.

Trong những trường hợp này, bước đầu tiên vẫn là viết rõ các trạng thái và chi phí. Sau đó, ta chọn công cụ dựa trên cấu trúc toán học thay vì cố gắng ép biểu thức vào một mẫu quen thuộc.

## 11. Kết hợp nhiều phương pháp trong một lời giải

Các phương pháp không loại trừ nhau. Một lời giải tốt có thể dùng từng công cụ cho một mục đích riêng:

1. **Cây đệ quy để đoán:** vẽ vài mức, tính chi phí từng mức và nhận diện tổng chi phối.
2. **Định lý để rút gọn:** nếu truy hồi thỏa giả định Master hoặc Akra–Bazzi, dùng định lý tương ứng để nêu kết quả.
3. **Phương pháp thế để chứng minh:** chứng minh cận trên hoặc cận dưới bằng quy nạp.
4. **Khai triển để kiểm tra:** so sánh với tổng tường minh hoặc kiểm tra một số trường hợp cơ sở.
5. **Đối chiếu mô hình:** bảo đảm truy hồi đang đếm đúng số phép toán, thời gian hoặc bộ nhớ của thuật toán.

Ví dụ, với `T(n)=2T(n/2)+n`, cây đệ quy cho thấy `Θ(n)` công việc ở mỗi mức và có `Θ(log n)` mức. Master cho kết luận `Θ(n log n)`. Nếu cần chứng minh cận trên mà không viện dẫn định lý, phương pháp thế có thể hoàn tất chứng minh bằng quy nạp.

## 12. Quy trình ra quyết định

Có thể dùng quy trình sau mỗi khi gặp một hệ thức truy hồi:

1. Xác định truy hồi đang mô tả thuật toán nào và đại lượng nào.
2. Viết rõ số lượng và kích thước các lời gọi con.
3. Nếu có dạng `aT(n/b)+f(n)` với các tham số cố định, kiểm tra điều kiện Master.
4. Nếu các nhánh khác kích thước, vẽ cây; cân nhắc Akra–Bazzi nếu thỏa điều kiện.
5. Nếu kích thước giảm một đơn vị hoặc có thể lặp thế thành tổng, dùng khai triển/telescoping.
6. Nếu là truy hồi tuyến tính với hệ số hằng, xét phương trình đặc trưng hoặc hàm sinh.
7. Nếu đã có dự đoán, dùng phương pháp thế để chứng minh cận.
8. Nếu không phương pháp nào khớp, phân tích trực tiếp trạng thái, tổng chi phí hoặc xác suất thay vì áp dụng một định lý sai giả định.
9. Kiểm tra trường hợp cơ sở, làm tròn kích thước, dấu bất đẳng thức và mọi điều kiện kỹ thuật.

```mermaid
flowchart TD
    A[Đọc truy hồi và trường hợp cơ sở] --> B{Các nhánh cùng kích thước n/b?}
    B -->|Có| C{Có dạng aT(n/b)+f(n)?}
    C -->|Có| D[Kiểm tra định lý Master]
    C -->|Không| H[Cây đệ quy hoặc phương pháp thế]
    B -->|Không| E{Kích thước con khác nhau theo tỷ lệ cố định?}
    E -->|Có| F[Cây đệ quy hoặc Akra-Bazzi]
    E -->|Không| G{Giảm theo đơn vị hoặc truy hồi tuyến tính?}
    G -->|Giảm theo đơn vị| I[Khai triển hoặc telescoping]
    G -->|Tuyến tính hệ số hằng| J[Phương trình đặc trưng hoặc hàm sinh]
    G -->|Khác| H
    D --> K[Kiểm tra giả định và trường hợp cơ sở]
    F --> K
    I --> K
    J --> K
    H --> K
    K --> L[Chứng minh cận và diễn giải kết quả]
```

## 13. Những lỗi thường gặp

- **Dùng Master cho mọi truy hồi:** Master chuẩn yêu cầu các nhánh có cấu trúc chia đều cụ thể.
- **Chỉ nhìn số bài toán con:** phải tính cả kích thước từng bài toán con và chi phí tại mỗi nút.
- **Cộng chi phí nút thay vì chi phí mức:** cây có nhiều nút; cần nhân chi phí mỗi nút với số nút tương ứng.
- **Quên chi phí lá:** các trường hợp cơ sở có thể chi phối tổng khi chi phí ở mức trong giảm nhanh.
- **Dùng Akra–Bazzi mà không kiểm tra điều kiện:** công thức có giả định về tỷ lệ co, nhiễu và hàm chi phí.
- **Nhầm truy hồi mô tả thuật toán với truy hồi mô tả số cách:** đếm số lời gọi, đếm phép toán và đếm số nghiệm là các đại lượng khác nhau.
- **Dự đoán cận rồi xem đó là chứng minh:** cần phương pháp thế hoặc một lập luận có căn cứ để xác nhận.
- **Bỏ qua `floor`, `ceil` và trường hợp cơ sở:** các chi tiết này cần được xử lý dù thường không đổi bậc tiệm cận.
- **Kết luận `Θ` từ một cận:** một cận trên chỉ cho `O`, một cận dưới chỉ cho `Ω`; cần hai phía để kết luận `Θ`.

## 14. Danh sách kiểm tra

Trước khi chọn phương pháp giải truy hồi, hãy tự hỏi:

- Truy hồi mô tả thời gian, bộ nhớ, số lời gọi hay số nghiệm?
- Có bao nhiêu bài toán con và kích thước mỗi bài toán con là gì?
- Các kích thước giảm theo tỷ lệ cố định hay giảm theo lượng cố định?
- Chi phí ngoài đệ quy có dạng gì?
- Định lý Master có thỏa đúng dạng và điều kiện không?
- Cây đệ quy có giúp tính tổng chi phí từng mức không?
- Có thể khai triển thành tổng hoặc telescoping không?
- Có thể dùng phương pháp thế để chứng minh cận đã đoán không?
- Các nhánh khác kích thước có phù hợp Akra–Bazzi không?
- Truy hồi tuyến tính có hệ số hằng để dùng phương trình đặc trưng không?
- Đã kiểm tra trường hợp cơ sở và mọi giả định kỹ thuật chưa?

Chọn phương pháp giải bắt đầu từ cấu trúc của truy hồi. Master phù hợp với chia đều; cây đệ quy giúp nhìn tổng chi phí theo mức; khai triển xử lý các bước giảm đơn vị; phương pháp thế chứng minh cận bằng quy nạp; Akra–Bazzi hỗ trợ các nhánh có tỷ lệ khác nhau; còn phương trình đặc trưng phù hợp với truy hồi tuyến tính. Khi chọn đúng công cụ và kiểm tra đủ giả định, lời giải sẽ vừa ngắn gọn vừa có căn cứ.
