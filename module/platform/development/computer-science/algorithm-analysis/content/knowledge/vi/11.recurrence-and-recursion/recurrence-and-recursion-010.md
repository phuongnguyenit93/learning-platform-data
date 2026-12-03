# Phân biệt truy hồi bằng nhau với bất đẳng thức truy hồi

Khi phân tích thuật toán đệ quy, ta thường mô tả thời gian chạy bằng một hệ thức liên hệ chi phí của bài toán kích thước `n` với chi phí của các bài toán con nhỏ hơn. Hệ thức đó có thể là một **phương trình truy hồi** dùng dấu bằng, hoặc một **bất đẳng thức truy hồi** dùng dấu `≤` hay `≥`. Hai dạng có liên hệ nhưng trả lời những câu hỏi khác nhau.

Phương trình truy hồi mô tả chính xác đại lượng đang xét theo một mô hình chi phí và các trường hợp cơ sở đã xác định. Bất đẳng thức truy hồi thường được dùng để thiết lập cận trên hoặc cận dưới cho đại lượng đó. Phân biệt đúng hai dạng giúp ta chọn cách giải, lập luận quy nạp và diễn giải kết quả tiệm cận chính xác.

Trong học phần phân tích thuật toán, truy hồi là công cụ quan trọng để đánh giá thuật toán chia để trị, đệ quy và các quá trình có cấu trúc nhiều mức. Ta cần biết khi nào một hệ thức mô tả chính xác thời gian chạy, khi nào nó chỉ cung cấp một cận và vì sao một cận đơn lẻ thường chưa đủ để kết luận `Θ`.

## 1. Truy hồi bằng nhau mô tả điều gì?

Một **phương trình truy hồi** xác định giá trị của một hàm hoặc dãy thông qua các giá trị ở kích thước nhỏ hơn. Ví dụ:

\[
T(1)=1,\qquad T(n)=2T(n/2)+n
\]

với `n` là lũy thừa của `2`.

Ở đây:

- `T(1)=1` là trường hợp cơ sở.
- `2T(n/2)` là tổng chi phí của hai lời gọi đệ quy, mỗi lời gọi xử lý một nửa đầu vào.
- `n` là chi phí ngoài các lời gọi đệ quy, chẳng hạn công việc chia hoặc ghép kết quả.

Dấu bằng có nghĩa vế phải bằng đúng giá trị của `T(n)` theo mô hình đang dùng. Khi đã cho đầy đủ các trường hợp cơ sở, miền chỉ số và bảo đảm các đối số ở vế phải nhỏ hơn chỉ số hiện tại, phương trình truy hồi xác định hàm `T`.

Trong phân tích thuật toán, “chính xác” luôn gắn với mô hình chi phí. Nếu ta đếm số phép so sánh, số lần ghi hoặc thời gian theo một mô hình máy trừu tượng, phương trình có thể chính xác đối với đại lượng đó. Nó không nhất thiết bằng chính xác số giây trên mọi máy tính.

## 2. Bất đẳng thức truy hồi mô tả điều gì?

Bất đẳng thức truy hồi dùng một phía của quan hệ để ràng buộc chi phí:

- **Cận trên:**

  \[
  T(n)\le aT(n/b)+f(n).
  \]

  Vế phải giới hạn mức chi phí tối đa mà ta đang chứng minh. Nếu giải được bất đẳng thức với một hàm `U(n)`, ta có thể kết luận `T(n)=O(U(n))`.

- **Cận dưới:**

  \[
  T(n)\ge aT(n/b)+f(n).
  \]

  Vế phải cung cấp lượng công việc tối thiểu. Nếu giải được bất đẳng thức với một hàm `L(n)`, ta có thể kết luận `T(n)=Ω(L(n))`.

Ở đây `a`, `b` là các hằng số phù hợp, thường `a ≥ 1`, `b > 1`; các trường hợp cơ sở và điều kiện áp dụng vẫn cần được nêu rõ. Bất đẳng thức chỉ khẳng định một phía. Nó không nói rằng hai vế bằng nhau.

Ví dụ, nếu ta biết:

\[
T(n)\le 2T(n/2)+cn,
\]

thì ta có một công cụ để tìm cận trên cho `T(n)`. Không thể từ riêng bất đẳng thức này kết luận `T(n)` có đúng bậc `n log n`; để có cận dưới tương ứng, ta cần thêm một lập luận độc lập.

## 3. So sánh trực tiếp hai dạng

| Tiêu chí | Truy hồi bằng nhau | Bất đẳng thức truy hồi |
| --- | --- | --- |
| Ký hiệu | `=` | `≤` hoặc `≥` |
| Thông tin | Mô tả đúng giá trị theo mô hình | Chỉ ràng buộc một phía |
| Mục tiêu thường gặp | Tìm nghiệm hoặc biểu thức của hàm | Chứng minh cận trên hoặc cận dưới |
| Kết luận tiệm cận | Có thể suy ra `Θ` nếu nghiệm được giải chặt | Một phía thường chỉ cho `O` hoặc `Ω` |
| Điều kiện cần | Trường hợp cơ sở và công thức đầy đủ | Trường hợp cơ sở, chiều bất đẳng thức và các giả định về hàm |

Phương trình truy hồi có thể được dùng để suy ra cả cận trên lẫn cận dưới bằng cách giải nghiệm. Bất đẳng thức cũng có thể được dùng trong phương pháp thế hoặc cây đệ quy, nhưng phải giữ đúng chiều bất đẳng thức trong từng bước.

## 4. Ví dụ: giải phương trình truy hồi chính xác

Xét:

\[
T(1)=1,\qquad T(n)=2T(n/2)+n,
\]

với `n = 2^k`.

Ta khai triển vài bước:

\[
\begin{aligned}
T(n)&=2T(n/2)+n\\
&=2\left(2T(n/4)+\frac n2\right)+n\\
&=4T(n/4)+2n\\
&=8T(n/8)+3n.
\end{aligned}
\]

Sau `j` bước:

\[
T(n)=2^jT(n/2^j)+jn.
\]

Khi `j=log₂ n`, kích thước bài toán con còn `1`, nên:

\[
\begin{aligned}
T(n)&=nT(1)+n\log_2 n\\
&=n+n\log_2 n.
\end{aligned}
\]

Vì vậy:

\[
\boxed{T(n)=\Theta(n\log n).}
\]

Ở đây phương trình bằng nhau cho phép khai triển từng bước và thu được biểu thức chính xác theo mô hình đã cho.

### Nhìn qua cây đệ quy

Mỗi mức có số nút gấp đôi mức trước, nhưng kích thước mỗi bài toán con giảm một nửa. Tổng công việc ngoài lời gọi đệ quy tại mỗi mức là:

\[
2^j\cdot\frac{n}{2^j}=n.
\]

Có `log₂ n` mức phân nhánh trước khi chạm trường hợp cơ sở. Lá có tổng cộng `n` nút, mỗi nút tốn `T(1)=1`. Vì thế tổng là `n log₂ n + n`.

## 5. Ví dụ: dùng bất đẳng thức để chứng minh cận trên

Giả sử ta chỉ biết chi phí thỏa:

\[
T(1)\le d,\qquad T(n)\le 2T(n/2)+cn,
\]

với `c,d > 0` và `n` là lũy thừa của `2`.

Ta không thể khai triển thành đẳng thức. Thay vào đó, lặp bất đẳng thức theo chiều `≤`:

\[
T(n)\le 2^jT(n/2^j)+jcn.
\]

Chọn `j=log₂ n`:

\[
T(n)\le nT(1)+cn\log_2 n
\le dn+cn\log_2 n.
\]

Suy ra:

\[
\boxed{T(n)=O(n\log n).}
\]

Kết quả này là cận trên. Nó bảo đảm chi phí không tăng nhanh hơn `n log n` ngoài một hệ số hằng số, nhưng chưa cho biết chi phí có thực sự cần bậc đó hay không.

## 6. Cần thêm cận dưới để kết luận Θ

Nếu ngoài cận trên, ta còn chứng minh được:

\[
T(1)\ge d_1,\qquad T(n)\ge 2T(n/2)+c_1n,
\]

với `c₁,d₁ > 0`, thì khai triển theo chiều `≥` cho:

\[
T(n)\ge nd_1+c_1n\log_2 n.
\]

Do đó:

\[
T(n)=\Omega(n\log n).
\]

Kết hợp hai phía:

\[
T(n)=O(n\log n)
\quad\text{và}\quad
T(n)=\Omega(n\log n),
\]

ta kết luận:

\[
\boxed{T(n)=\Theta(n\log n).}
\]

Đây là nguyên tắc quan trọng: để khẳng định một bậc tăng trưởng chặt, cần cả cận trên và cận dưới cùng bậc, trừ khi một định lý hoặc lập luận khác đã cung cấp cả hai.

## 7. Vì sao một bất đẳng thức có thể quá lỏng?

Một cận trên đúng chưa chắc là cận chặt. Xét hàm:

\[
T(n)=n.
\]

Với `n` là lũy thừa của `2`, ta có:

\[
T(n)=n\le 2T(n/2)+n=2n.
\]

Vì thế, `T(n) ≤ 2T(n/2)+n` là một bất đẳng thức đúng. Nếu giải vế phải như một truy hồi cận trên, ta thu được `O(n log n)`. Nhưng hàm thật chỉ là `Θ(n)`.

Ví dụ này cho thấy một bất đẳng thức cận trên có thể tạo ra ước lượng lớn hơn nhiều so với chi phí thật. Muốn cải thiện kết quả, cần tìm cận chặt hơn hoặc thêm cận dưới. Không được xem dấu `≤` như dấu `=` để kết luận nghiệm chính xác.

Tương tự, một cận dưới quá yếu có thể không đủ để xác định bậc tăng trưởng. Nếu `T(n) ≥ n`, ta chỉ biết `Ω(n)`; hàm thật vẫn có thể là `n`, `n log n` hoặc `n²`.

## 8. Ký hiệu Θ trong vế phụ của truy hồi

Trong tài liệu thuật toán, ta thường gặp cách viết:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Cách viết này rất tiện, nhưng cần hiểu đúng: `Θ(n)` không phải một hàm cụ thể có giá trị chính xác tại từng `n`. Nó biểu thị một hàm phụ `g(n)` thỏa:

\[
c_1n\le g(n)\le c_2n
\]

với các hằng số `c₁,c₂ > 0` và mọi `n` đủ lớn. Vì vậy, biểu thức trên là cách viết gọn cho một họ phương trình truy hồi với phần chi phí ngoài các lời gọi đệ quy có bậc `Θ(n)`.

Để chứng minh kết quả `T(n)=Θ(n log n)`, ta có thể thay thông tin `g(n)=Θ(n)` bằng hai bất đẳng thức:

\[
2T(n/2)+c_1n\le T(n)
\le 2T(n/2)+c_2n.
\]

Sau đó giải cận dưới và cận trên tương ứng. Cả hai đều cho bậc `n log n`, nên kết luận được cận chặt.

Không nên nói rằng `T(n)=2T(n/2)+Θ(n)` là một phương trình chính xác theo nghĩa số học nếu chưa chọn hàm `g(n)` cụ thể. Đây là ký pháp tiệm cận được dùng để tóm tắt hai phía của chi phí phụ.

## 9. Giải truy hồi bằng phương pháp thế

Phương pháp thế (substitution method) dùng quy nạp để chứng minh một giả thuyết về cận của nghiệm. Cách làm khác nhau tùy ta có phương trình hay bất đẳng thức:

- Với phương trình, ta thay biểu thức giả thuyết vào các lời gọi con để kiểm tra và xác định nghiệm.
- Với bất đẳng thức cận trên, ta giả sử cận trên đúng ở các kích thước nhỏ hơn rồi chứng minh nó vẫn đúng ở kích thước `n`, giữ chiều `≤`.
- Với bất đẳng thức cận dưới, ta làm tương tự nhưng giữ chiều `≥`.

Ví dụ, để chứng minh `T(n)=O(n log n)` từ:

\[
T(n)\le 2T(n/2)+cn,
\]

ta có thể giả sử `T(n/2) ≤ C(n/2)log₂(n/2) + D(n/2)` với các hằng số thích hợp. Thay vào vế phải:

\[
\begin{aligned}
T(n)&\le 2\left(C\frac n2\log_2\frac n2+D\frac n2\right)+cn\\
&=Cn\log_2 n-Cn+Dn+cn.
\end{aligned}
\]

Chọn `C` đủ lớn để `C ≥ c + D` (hoặc điều chỉnh dạng giả thuyết và hằng số phụ) sẽ hấp thụ các hạng tuyến tính, đồng thời kiểm tra riêng các trường hợp cơ sở. Việc chọn hằng số và dạng giả thuyết phải làm cho bất đẳng thức quy nạp đúng với mọi `n` trong miền xét.

Điểm quan trọng không nằm ở một bộ hằng số cụ thể, mà ở việc không được đổi chiều bất đẳng thức trong bước thay thế. Nếu giả thuyết quy nạp chỉ đúng với `n/2`, phải nêu rõ nó được áp dụng cho kích thước nhỏ hơn và các trường hợp biên đã được xử lý.

## 10. Giải truy hồi bằng cây đệ quy

Cây đệ quy trực quan hóa công việc tại từng mức. Với phương trình, ta có thể cộng chính xác chi phí từng mức nếu biết chính xác chi phí nút và số nút. Với bất đẳng thức, ta dùng cận trên hoặc cận dưới cho chi phí mỗi mức và giữ đúng hướng so sánh.

Ví dụ với:

\[
T(n)\le 2T(n/2)+cn,
\]

chi phí ngoài đệ quy ở mức `j` không vượt quá:

\[
2^j\cdot c\frac{n}{2^j}=cn.
\]

Có `O(log n)` mức và tổng chi phí lá không vượt quá `O(n)` nếu mỗi lá có chi phí bị chặn. Do đó tổng không vượt quá `O(n log n)`.

Với bất đẳng thức cận dưới `T(n) ≥ 2T(n/2)+c₁n`, mỗi mức có ít nhất `c₁n` công việc và có `Θ(log n)` mức, nên tổng có cận dưới `Ω(n log n)`.

Khi số bài toán con hoặc kích thước các bài toán con không đều, cần tính tổng kích thước từng mức thay vì áp dụng máy móc công thức `a^j`.

## 11. Vai trò của trường hợp cơ sở và điều kiện kích thước

Một truy hồi chỉ có ý nghĩa khi miền chỉ số và các trường hợp cơ sở được xác định. Ví dụ:

\[
T(n)=2T(n/2)+n
\]

chưa xác định duy nhất một hàm nếu không nói rõ `T(1)` hoặc các giá trị cơ sở khác. Cũng cần nêu cách xử lý khi `n` không chia hết cho `2`, chẳng hạn dùng `⌊n/2⌋` và `⌈n/2⌉`.

Trong nhiều phân tích, việc làm tròn không làm thay đổi bậc tiệm cận, nhưng cần được kiểm tra. Với truy hồi bất đẳng thức, các hằng số trong cận phải áp dụng cho mọi kích thước đủ lớn; một số kích thước nhỏ được xử lý riêng bằng trường hợp cơ sở.

Ngoài ra, phải bảo đảm kích thước bài toán con nhỏ hơn kích thước hiện tại để quá trình đệ quy tiến đến trường hợp cơ sở. Nếu không, hệ thức có thể mô tả một quá trình không kết thúc hoặc không phải truy hồi theo nghĩa đang xét.

## 12. Liên hệ với định lý Master

Định lý Master thường được trình bày cho truy hồi dạng:

\[
T(n)=aT(n/b)+f(n),
\]

với các giả định về `a`, `b`, tính đều của kích thước bài toán con và hàm `f(n)`. Dạng này thường dùng dấu bằng để mô tả mô hình truy hồi, nhưng trong bài toán thực tế, `f(n)` có thể chỉ được biết đến trong một lớp `Θ`.

Khi ta có:

\[
T(n)=aT(n/b)+\Theta(n^d),
\]

hãy hiểu phần `Θ` bằng hai cận:

\[
c_1n^d\le f(n)\le c_2n^d.
\]

Một số phiên bản định lý Master hoặc định lý tổng quát về truy hồi cho phép suy ra cận tiệm cận trực tiếp từ các giả định đó. Nếu chỉ có một bất đẳng thức, chẳng hạn `T(n) ≤ aT(n/b)+O(n^d)`, kết luận trước hết là cận trên tương ứng; muốn có `Θ`, cần điều kiện hoặc chứng minh cận dưới.

Không phải mọi truy hồi đều thuộc dạng Master. Nếu kích thước con không bằng nhau, số lời gọi thay đổi, hoặc chi phí phụ không thỏa điều kiện chính quy, có thể cần cây đệ quy, phương pháp thế, Akra–Bazzi hoặc một cách phân tích khác.

## 13. Quy trình chọn cách giải phù hợp

Khi nhận một truy hồi, hãy thực hiện theo trình tự:

1. Xác định đại lượng đang đo: thời gian, số phép toán, bộ nhớ hay một chi phí khác.
2. Ghi đầy đủ miền kích thước và các trường hợp cơ sở.
3. Kiểm tra dấu quan hệ: `=`, `≤` hay `≥`.
4. Nếu là dấu bằng, xác định xem vế phải có mô tả chính xác theo mô hình hay chứa ký hiệu tiệm cận như `Θ`.
5. Nếu là bất đẳng thức, xác định đó là cận trên hay cận dưới và giữ đúng chiều trong mọi phép biến đổi.
6. Chọn phương pháp: khai triển, cây đệ quy, phương pháp thế hoặc định lý phù hợp.
7. Nếu cần kết luận `Θ`, tìm cả cận trên lẫn cận dưới cùng bậc.
8. Kiểm tra điều kiện trường hợp cơ sở, tính đơn điệu hoặc giả định chính quy mà định lý được dùng yêu cầu.
9. Diễn giải kết quả theo mô hình chi phí và kích thước đầu vào đã chọn.

```mermaid
flowchart TD
    A[Đọc truy hồi và trường hợp cơ sở] --> B{Dấu quan hệ?}
    B -->|Bằng nhau| C[Giải phương trình theo mô hình]
    B -->|Nhỏ hơn hoặc bằng| D[Tìm cận trên]
    B -->|Lớn hơn hoặc bằng| E[Tìm cận dưới]
    C --> F[Kiểm tra nghiệm và điều kiện]
    D --> G[Chứng minh O]
    E --> H[Chứng minh Omega]
    G --> I{Có cận còn lại cùng bậc?}
    H --> I
    I -->|Có| J[Kết luận Theta]
    I -->|Chưa| K[Chỉ báo cáo cận đã chứng minh]
    F --> L[Diễn giải kết quả]
    J --> L
    K --> L
```

## 14. Những lỗi thường gặp

- **Đổi `≤` thành `=`:** làm mất ý nghĩa cận và có thể biến một ước lượng lỏng thành kết luận sai về nghiệm chính xác.
- **Dùng một cận trên để kết luận `Θ`:** cận trên chỉ cho `O`; cần thêm cận dưới để kết luận `Θ`.
- **Khai triển bất đẳng thức như đẳng thức:** khi nhân hoặc thay biểu thức, phải giữ chiều bất đẳng thức và xét dấu của các hệ số.
- **Bỏ qua trường hợp cơ sở:** truy hồi thiếu điều kiện đầu có thể không xác định duy nhất nghiệm.
- **Hiểu `Θ(n)` là một số hạng chính xác:** đây là lớp hàm có cận trên và dưới cùng bậc, không phải một biểu thức cụ thể.
- **Bỏ qua làm tròn kích thước:** với `n` không chia hết cho `b`, cần xử lý `floor` và `ceil` hoặc chứng minh chúng không ảnh hưởng cận.
- **Áp dụng định lý Master khi thiếu giả định:** cần kiểm tra dạng truy hồi và điều kiện của định lý.
- **Nhầm cận của mô hình với thời gian thực tế:** truy hồi đếm phép toán theo mô hình không tự động dự đoán số giây trên một máy cụ thể.

## 15. Danh sách kiểm tra

Trước khi giải một truy hồi, hãy tự hỏi:

- Dấu quan hệ là `=`, `≤` hay `≥`?
- Truy hồi mô tả chính xác chi phí nào và theo mô hình nào?
- Các trường hợp cơ sở và miền kích thước đã đầy đủ chưa?
- Kích thước các bài toán con có thực sự nhỏ hơn bài toán hiện tại không?
- Mỗi bước khai triển hoặc quy nạp có giữ đúng chiều bất đẳng thức không?
- Kết quả thu được là cận trên, cận dưới hay cận chặt?
- Nếu dùng `Θ` trong vế phụ, đã hiểu nó như hai bất đẳng thức với hằng số phù hợp chưa?
- Các giả định của định lý được dùng có được thỏa mãn không?

Phương trình truy hồi bằng nhau mô tả chi phí chính xác trong một mô hình đã xác định; bất đẳng thức truy hồi cung cấp cận trên hoặc cận dưới. Khi giải, cần giữ đúng ý nghĩa của dấu quan hệ, nêu trường hợp cơ sở và chỉ kết luận `Θ` khi có đủ hai phía. Đó là cách biến một mô tả đệ quy thành kết quả phân tích độ phức tạp có căn cứ.
