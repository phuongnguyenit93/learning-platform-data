# Giải cùng một truy hồi bằng cây đệ quy, thế và định lý phù hợp

Một truy hồi mô tả thời gian chạy của thuật toán chia để trị bằng chi phí của các bài toán con và phần công việc còn lại ở mỗi lời gọi. Có nhiều cách giải một truy hồi: cây đệ quy giúp nhìn thấy chi phí theo từng mức, phương pháp thế dùng quy nạp để chứng minh một dự đoán, còn định lý Master cho kết quả nhanh khi truy hồi thỏa dạng chuẩn.

Ba phương pháp không phải ba công thức khác nhau. Chúng là ba cách nhìn vào cùng một quan hệ. Bài thực hành này dùng một truy hồi duy nhất, giải bằng cả ba cách rồi đối chiếu kết quả.

## 1. Bài toán và truy hồi cần giải

Xét thuật toán chia đầu vào thành hai nửa, giải đệ quy mỗi nửa rồi thực hiện thêm \(n\) đơn vị công việc để kết hợp kết quả.

Mô hình thời gian:

\[
\boxed{
T(n)=2T(n/2)+n,\qquad T(1)=1.
}
\]

Để phép chia đều chính xác, trước hết giả sử \(n\) là lũy thừa của 2. Khi đó:

- Có \(a=2\) bài toán con.
- Mỗi bài toán con có kích thước \(n/b\) với \(b=2\).
- Chi phí ngoài đệ quy tại một lời gọi là \(f(n)=n\).
- Trường hợp cơ sở có chi phí \(T(1)=1\).

Truy hồi này là mô hình điển hình của một thuật toán như Merge Sort: hai nửa được xử lý đệ quy và bước trộn tốn thời gian tuyến tính theo kích thước đoạn.

## 2. Cách 1: cây đệ quy

### Chi phí ở từng mức

Ở mức gốc, có một bài toán kích thước \(n\), nên chi phí kết hợp là \(n\).

Sau mỗi lần phân chia, số bài toán con tăng gấp đôi và kích thước mỗi bài toán giảm một nửa. Ở mức \(i\):

- Số bài toán con: \(2^i\).
- Kích thước mỗi bài toán: \(n/2^i\).
- Chi phí ngoài đệ quy của mỗi bài toán: \(n/2^i\).

Tổng chi phí ở mức \(i\):

\[
\begin{aligned}
C_i
&=2^i\cdot\frac{n}{2^i}\\
&=n.
\end{aligned}
\]

Như vậy, mỗi mức không phải lá có tổng chi phí đúng bằng \(n\).

### Chiều cao cây

Quá trình dừng khi kích thước bài toán bằng 1:

\[
\frac{n}{2^h}=1.
\]

Suy ra:

\[
h=\log_2 n.
\]

Cây có \(\log_2 n\) mức phân chia, đánh số từ 0 đến \(\log_2 n-1\), và một mức lá ở độ sâu \(\log_2 n\).

### Chi phí ở mức lá

Số lá:

\[
2^{\log_2 n}=n.
\]

Mỗi lá có chi phí cơ sở \(T(1)=1\), nên tổng chi phí lá là:

\[
C_{\mathrm{leaf}}=n.
\]

### Cộng chi phí toàn cây

Có \(\log_2 n\) mức phân chia, mỗi mức tốn \(n\), cộng thêm \(n\) ở mức lá:

\[
\begin{aligned}
T(n)
&=n\log_2 n+n\\
&=\boxed{n(\log_2 n+1)}.
\end{aligned}
\]

Do đó:

\[
\boxed{T(n)\in\Theta(n\log n).}
\]

### Sơ đồ cây với n = 8

~~~mermaid
flowchart TD
    A["T(8)"] --> B["T(4)"]
    A --> C["T(4)"]
    B --> D["T(2)"]
    B --> E["T(2)"]
    C --> F["T(2)"]
    C --> G["T(2)"]
    D --> H["T(1)"]
    D --> I["T(1)"]
    E --> J["T(1)"]
    E --> K["T(1)"]
    F --> L["T(1)"]
    F --> M["T(1)"]
    G --> N["T(1)"]
    G --> O["T(1)"]
~~~

Ở cây này:

- Mức gốc có một nút, tổng chi phí kết hợp là 8.
- Mức kế có hai nút, mỗi nút tốn 4, tổng là 8.
- Mức tiếp theo có bốn nút, mỗi nút tốn 2, tổng là 8.
- Mức lá có tám nút, mỗi nút tốn 1, tổng là 8.

Tổng chi phí theo mô hình truy hồi là \(8+8+8+8=32\), đúng bằng:

\[
8\log_2 8+8=8\cdot3+8=32.
\]

## 3. Cách 2: phương pháp thế và quy nạp

Phương pháp thế (*substitution method*) bắt đầu bằng một dự đoán về nghiệm của truy hồi, sau đó dùng quy nạp để chứng minh dự đoán đúng.

Từ cây đệ quy, ta dự đoán:

\[
T(n)=\Theta(n\log n).
\]

Với truy hồi cụ thể này, có thể chứng minh công thức chính xác:

\[
\boxed{T(n)=n\log_2 n+n.}
\]

### Bước cơ sở

Với \(n=1\):

\[
1\cdot\log_2 1+1=0+1=1=T(1).
\]

Công thức đúng ở trường hợp cơ sở.

### Bước quy nạp

Giả sử công thức đúng với kích thước \(n/2\):

\[
T(n/2)=\frac n2\log_2(n/2)+\frac n2.
\]

Thay vào truy hồi:

\[
\begin{aligned}
T(n)
&=2T(n/2)+n\\
&=2\left(
\frac n2\log_2(n/2)+\frac n2
\right)+n\\
&=n\log_2(n/2)+n+n\\
&=n(\log_2 n-1)+2n\\
&=n\log_2 n+n.
\end{aligned}
\]

Vậy công thức cũng đúng với \(n\), hoàn tất bước quy nạp.

Suy ra:

\[
T(n)=n\log_2 n+n.
\]

Vì \(n\log_2 n\) chi phối số hạng tuyến tính khi \(n\) tăng:

\[
\boxed{T(n)\in\Theta(n\log n).}
\]

### Nếu chỉ cần cận tiệm cận

Không phải lúc nào cũng tìm được công thức chính xác. Khi đó, ta có thể đoán:

\[
T(n)=O(n\log n)
\]

và chứng minh bằng quy nạp rằng tồn tại hằng số \(c,d>0\) sao cho:

\[
T(n)\le cn\log_2 n+dn.
\]

Giả sử bất đẳng thức đúng với \(n/2\):

\[
\begin{aligned}
T(n)
&=2T(n/2)+n\\
&\le2\left(
c\frac n2\log_2(n/2)+d\frac n2
\right)+n\\
&=cn\log_2 n-cn+dn+n.
\end{aligned}
\]

Chọn \(c\ge1\) và \(d\ge1\) để cận đúng ở trường hợp cơ sở. Khi đó \(-cn+n\le0\), nên:

\[
T(n)\le cn\log_2 n+dn.
\]

Đây là cận trên \(O(n\log n)\). Cây đệ quy hoặc một phép quy nạp tương tự cho cận dưới \(\Omega(n\log n)\), từ đó kết luận \(\Theta(n\log n)\).

## 4. Cách 3: định lý Master

Định lý Master giải các truy hồi dạng:

\[
T(n)=aT(n/b)+f(n),
\]

trong đó \(a\ge1\), \(b>1\), và các bài toán con có kích thước xấp xỉ bằng nhau.

Ta so sánh \(f(n)\) với:

\[
n^{\log_b a}.
\]

Với truy hồi đang xét:

\[
T(n)=2T(n/2)+n,
\]

ta xác định:

\[
a=2,\qquad b=2,\qquad f(n)=n.
\]

Tính số mũ:

\[
n^{\log_b a}
=n^{\log_2 2}
=n.
\]

Vậy:

\[
f(n)=\Theta(n^{\log_b a}).
\]

Đây là trường hợp 2 của định lý Master với \(k=0\): nếu:

\[
f(n)=\Theta(n^{\log_b a}\log^k n),
\]

thì:

\[
T(n)=\Theta(n^{\log_b a}\log^{k+1}n).
\]

Thay \(k=0\):

\[
\begin{aligned}
T(n)
&=\Theta(n\log n).
\end{aligned}
\]

Do đó:

\[
\boxed{T(n)\in\Theta(n\log n).}
\]

## 5. Đối chiếu ba kết quả

| Phương pháp | Cách tính chính | Kết quả |
|---|---|---|
| Cây đệ quy | \(\log_2 n\) mức, mỗi mức tốn \(n\), lá tốn \(n\) | \(n\log_2 n+n\) |
| Thế và quy nạp | Đoán \(n\log_2 n+n\), chứng minh bằng quy nạp | \(n\log_2 n+n\) |
| Master | \(a=2,b=2,f(n)=n\), thuộc trường hợp 2 | \(\Theta(n\log n)\) |

Ba cách đều cho:

\[
\boxed{T(n)\in\Theta(n\log n).}
\]

Chúng khác nhau ở mục đích:

- Cây đệ quy giải thích công việc phân bố qua các mức như thế nào.
- Phương pháp thế cung cấp chứng minh quy nạp trực tiếp cho một dự đoán.
- Định lý Master cho kết quả nhanh khi truy hồi thuộc dạng chuẩn và điều kiện của định lý được đáp ứng.

## 6. Khi nào định lý Master không dùng trực tiếp được?

Định lý Master không áp dụng máy móc cho mọi truy hồi. Chẳng hạn:

\[
T(n)=T(n/3)+T(2n/3)+n.
\]

Hai bài toán con có kích thước khác nhau, nên không đúng dạng \(aT(n/b)+f(n)\) với cùng một hệ số chia \(b\). Ta có thể dùng cây đệ quy, phương pháp thế hoặc một định lý tổng quát hơn như Akra–Bazzi nếu các điều kiện của nó được thỏa.

Một ví dụ khác:

\[
T(n)=2T(n/2)+n\log n.
\]

Truy hồi vẫn có dạng Master, nhưng \(f(n)\) không còn là \(\Theta(n)\). Ta phải so sánh lại với \(n^{\log_2 2}=n\). Theo trường hợp 2 mở rộng:

\[
T(n)=\Theta(n\log^2 n).
\]

Điều quan trọng là xác định đúng dạng truy hồi và chi phí ngoài đệ quy trước khi chọn định lý.

## 7. Xử lý kích thước không phải lũy thừa của 2

Trong thuật toán thật, \(n\) không nhất thiết là lũy thừa của 2. Có thể dùng:

\[
T(n)=2T(\lceil n/2\rceil)+\Theta(n).
\]

Việc làm tròn chỉ làm kích thước các bài toán con chênh nhau một lượng hằng số. Chiều cao cây vẫn là \(\Theta(\log n)\), tổng chi phí mỗi mức vẫn bị chặn bởi \(O(n)\), nên:

\[
\boxed{T(n)\in\Theta(n\log n).}
\]

Không cần ép mọi đầu vào thành lũy thừa của 2 trong cài đặt; giả thiết đó chỉ giúp việc tính toán trên giấy đơn giản hơn.

## 8. Quy trình giải một truy hồi mới

Khi gặp truy hồi của thuật toán chia để trị, hãy làm theo thứ tự:

1. **Xác định trường hợp cơ sở:** khi nào đệ quy dừng và chi phí cơ sở là bao nhiêu?
2. **Đếm số bài toán con:** mỗi lời gọi sinh ra bao nhiêu bài toán?
3. **Xác định kích thước con:** mỗi bài toán có kích thước \(n/b\), hay các kích thước khác nhau?
4. **Tính chi phí ngoài đệ quy:** cộng, trộn, phân hoạch hoặc xử lý dữ liệu tại mỗi nút tốn bao nhiêu?
5. **Lập truy hồi:** viết đầy đủ \(T(n)\), kể cả số hạng ngoài đệ quy.
6. **Vẽ cây:** tính số nút, kích thước mỗi nút và chi phí theo mức.
7. **Đoán nghiệm:** dùng cây để dự đoán dạng tiệm cận.
8. **Chứng minh:** dùng thế và quy nạp để xác nhận cận.
9. **Kiểm tra định lý:** nếu truy hồi đúng dạng chuẩn, chọn trường hợp Master phù hợp.
10. **Kiểm tra giả thiết:** xử lý kích thước lẻ, trường hợp cơ sở và điều kiện áp dụng định lý.

## 9. Những lỗi thường gặp

- **Đếm sai số mức:** cây có \(\log_2 n\) mức phân chia và thêm một mức lá; không được nhầm số mức với số nút.
- **Quên chi phí lá:** số bài toán con ở mức cuối có thể đóng góp một lượng chi phí đáng kể.
- **Cộng chi phí mỗi mức sai:** cần nhân chi phí của một nút với số nút ở mức đó.
- **Nhầm số mũ Master:** phải dùng \(\log_b a\), không phải \(\log_a b\).
- **Bỏ số hạng ngoài đệ quy:** chi phí trộn hoặc phân hoạch quyết định trường hợp Master.
- **Dùng Master cho bài toán con kích thước khác nhau:** dạng \(aT(n/b)\) yêu cầu các kích thước con cùng bậc và điều kiện phù hợp.
- **Chỉ chứng minh cận trên bằng thế:** để kết luận \(\Theta\), cần cả cận trên và cận dưới.
- **Không nêu cơ sở quy nạp:** công thức dự đoán phải đúng tại trường hợp cơ sở.
- **Coi \(n\) luôn là lũy thừa của 2:** đây thường chỉ là giả thiết giúp tính toán đơn giản; cài đặt thực tế cần xử lý kích thước lẻ.

Với truy hồi \(T(n)=2T(n/2)+n\), cây đệ quy cho thấy mỗi mức tốn \(n\) và có \(\log_2 n\) mức phân chia; phương pháp thế chứng minh công thức \(T(n)=n\log_2 n+n\); định lý Master xác nhận kết quả \(\Theta(n\log n)\). Giải cùng một truy hồi bằng ba cách giúp kiểm tra chéo kết quả và chọn công cụ phù hợp cho các bài toán chia để trị khác.
