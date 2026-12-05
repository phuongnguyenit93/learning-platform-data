# Bổ đề Burnside trong đếm các cấu hình tương đương

Trong chương **Tổ hợp nâng cao**, bài học này trình bày bổ đề Burnside, một công cụ đếm số cấu hình khác nhau khi nhiều cấu hình được xem là tương đương dưới các phép đối xứng. Thay vì cố chọn một đại diện cho từng lớp tương đương, ta tính số cấu hình được giữ nguyên bởi từng phép biến đổi rồi lấy trung bình. Cách làm này đặc biệt hữu ích khi đếm vòng cổ, cách tô màu đa giác, cách sắp xếp có đối xứng và các cấu hình trên đồ thị.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Bổ đề Burnside kết nối lý thuyết nhóm với nguyên lý đếm, giúp xác định số trạng thái thực sự khác nhau khi hệ thống có các phép biến đổi không làm thay đổi bản chất cấu hình.

Sau bài học, người học có thể:

- Mô hình hóa các phép đối xứng bằng một tác động của nhóm lên tập cấu hình.
- Xác định quỹ đạo và hiểu khi nào hai cấu hình được xem là tương đương.
- Tính tập điểm bất động của một phép biến đổi.
- Phát biểu và chứng minh bổ đề Burnside bằng cách đếm kép.
- Áp dụng công thức trung bình số điểm bất động để đếm cấu hình không phân biệt bởi đối xứng.
- Tính số cách tô màu đỉnh đa giác dưới tác động của nhóm quay hoặc nhóm nhị diện.
- Dùng chu trình của hoán vị để đếm số cấu hình được giữ nguyên.
- Phân biệt số cấu hình có gắn nhãn với số lớp cấu hình tương đương.

## 1. Vì sao cần đếm cấu hình tương đương?

Trong nhiều bài toán, hai mô tả khác nhau có thể biểu diễn cùng một cấu hình về mặt bản chất. Ví dụ, một vòng cổ có thể được xoay mà không tạo ra một vòng cổ mới. Nếu lật mặt vòng cổ cũng được phép, hai cách nhìn đối xứng qua phép lật cũng được xem là tương đương.

Nếu đếm trực tiếp mọi chuỗi màu hoặc mọi cách sắp xếp có gắn vị trí, ta sẽ đếm nhiều lần cùng một cấu hình đối xứng. Có hai cách tiếp cận:

- Liệt kê các cấu hình rồi tự chọn một đại diện cho mỗi lớp tương đương.
- Dùng các phép đối xứng và số cấu hình được mỗi phép giữ nguyên để tính trực tiếp số lớp.

Bổ đề Burnside cung cấp cách thứ hai. Nó không yêu cầu các lớp tương đương có cùng kích thước; chính điều này làm công thức trung bình của Burnside mạnh hơn cách lấy tổng số cấu hình chia cho một kích thước lớp cố định.

## 2. Tác động của nhóm lên tập cấu hình

Cho `G` là một nhóm hữu hạn và `X` là tập hữu hạn các cấu hình. Một **tác động nhóm** (*group action*) của `G` lên `X` là phép ánh xạ:

\[
G\times X\to X,\qquad (g,x)\mapsto g\cdot x,
\]

thỏa hai điều kiện:

1. Phần tử đơn vị `e` không làm thay đổi cấu hình:

\[
e\cdot x=x.
\]

2. Phép hợp thành phù hợp với phép nhân nhóm:

\[
(gh)\cdot x=g\cdot(h\cdot x).
\]

Ý nghĩa: mỗi phần tử `g∈G` là một phép biến đổi được phép, và áp dụng liên tiếp hai phép biến đổi tương ứng với phép nhân hai phần tử trong nhóm.

### Ví dụ: nhóm quay của một tam giác đều

Một tam giác đều có ba phép quay bảo toàn hình: quay 0°, 120° và 240°. Ba phép quay tạo thành nhóm cyclic `C₃`. Nếu `X` là tập cách tô ba đỉnh bằng hai màu, mỗi phép quay sẽ hoán vị vị trí các màu và tạo ra một cấu hình mới (có thể trùng với cấu hình ban đầu).

Trong bài toán đếm cấu hình đến đối xứng quay, hai cách tô được xem là tương đương nếu một phép quay biến cách tô này thành cách tô kia.

## 3. Quỹ đạo và quan hệ tương đương

Với một cấu hình `x∈X`, **quỹ đạo** (*orbit*) của `x` dưới tác động của `G` là tập:

\[
Orb(x)=\{g\cdot x\mid g\in G\}.
\]

Quỹ đạo chứa tất cả cấu hình có thể nhận được từ `x` bằng các phép biến đổi trong nhóm.

Định nghĩa quan hệ:

\[
x\sim y\quad\Longleftrightarrow\quad
\exists g\in G:\ y=g\cdot x.
\]

Đây là một quan hệ tương đương:

- **Phản xạ:** dùng phần tử đơn vị `e`, ta có `x=e·x`, nên `x∼x`.
- **Đối xứng:** nếu `y=g·x`, thì `x=g⁻¹·y`, nên `y∼x`.
- **Bắc cầu:** nếu `y=g·x` và `z=h·y`, thì `z=(hg)·x`, nên `x∼z`.

Vì vậy các quỹ đạo phân hoạch `X` thành những lớp rời nhau. Số cấu hình khác nhau khi bỏ qua đối xứng chính là số quỹ đạo, ký hiệu `|X/G|`.

<text color="secondary" size="sm">Sơ đồ minh họa: mỗi nhóm điểm nối với nhau biểu diễn một quỹ đạo; các phép đối xứng chỉ di chuyển cấu hình bên trong cùng nhóm.</text>

```mermaid
flowchart LR
    subgraph O1[Quỹ đạo 1]
      A[x₁] --- B[x₂]
      B --- C[x₃]
    end
    subgraph O2[Quỹ đạo 2]
      D[y₁] --- E[y₂]
    end
    subgraph O3[Quỹ đạo 3]
      F[z₁]
    end
```

## 4. Điểm bất động của một phép biến đổi

Với `g∈G`, một cấu hình `x∈X` được gọi là **điểm bất động** (*fixed point*) của `g` nếu:

\[
g\cdot x=x.
\]

Tập tất cả cấu hình được giữ nguyên bởi `g` là:

\[
Fix(g)=\{x\in X\mid g\cdot x=x\}.
\]

Số điểm bất động của `g` là `|Fix(g)|`.

Một phép biến đổi có thể giữ nguyên một số cấu hình nhưng làm thay đổi các cấu hình khác. Ví dụ, phép quay 120° của tam giác giữ nguyên cách tô cả ba đỉnh cùng một màu, nhưng không giữ nguyên cách tô chỉ một đỉnh màu đỏ và hai đỉnh còn lại màu xanh.

Phần tử đơn vị `e` luôn giữ nguyên mọi cấu hình:

\[
Fix(e)=X,\qquad |Fix(e)|=|X|.
\]

## 5. Phát biểu bổ đề Burnside

**Bổ đề Burnside** (còn gọi là định lý đếm quỹ đạo) phát biểu rằng nếu nhóm hữu hạn `G` tác động lên tập hữu hạn `X`, thì số quỹ đạo bằng trung bình số điểm bất động của các phần tử trong nhóm:

\[
\boxed{
|X/G|=\frac{1}{|G|}\sum_{g\in G}|Fix(g)|
}.
\]

Trong đó:

- `|G|` là số phép biến đổi trong nhóm.
- `Fix(g)` là tập cấu hình không thay đổi khi áp dụng phép `g`.
- `|X/G|` là số lớp cấu hình tương đương, tức số cấu hình khác nhau khi bỏ qua các phép đối xứng trong `G`.

Ta cần tính số cấu hình được giữ nguyên bởi từng phép biến đổi, cộng tất cả các số đó rồi chia cho số phép biến đổi. Kết quả luôn là một số nguyên không âm vì nó bằng số quỹ đạo.

## 6. Chứng minh Burnside bằng cách đếm kép

Ta đếm tập các cặp:

\[
S=\{(g,x)\in G\times X\mid g\cdot x=x\}.
\]

Một cặp `(g,x)` thuộc `S` khi phép biến đổi `g` giữ nguyên cấu hình `x`.

### Đếm theo phép biến đổi

Với mỗi `g∈G`, có đúng `|Fix(g)|` cấu hình `x` sao cho `(g,x)∈S`. Do đó:

\[
|S|=\sum_{g\in G}|Fix(g)|.
\]

### Đếm theo cấu hình

Với mỗi `x∈X`, nhóm con giữ nguyên `x` được gọi là **nhóm ổn định** (*stabilizer*):

\[
Stab(x)=\{g\in G\mid g\cdot x=x\}.
\]

Số cặp có thành phần thứ hai bằng `x` là `|Stab(x)|`. Vì vậy:

\[
|S|=\sum_{x\in X}|Stab(x)|.
\]

Định lý quỹ đạo – ổn định cho biết:

\[
|Orb(x)|\cdot|Stab(x)|=|G|.
\]

Xét riêng một quỹ đạo `O`. Mọi phần tử trong cùng quỹ đạo có nhóm ổn định cùng kích thước, nên:

\[
\begin{aligned}
\sum_{x\in O}|Stab(x)|
&=|O|\cdot|Stab(x_0)|\\
&=|G|.
\end{aligned}
\]

Mỗi quỹ đạo đóng góp đúng `|G|` cặp vào tổng. Nếu có `r` quỹ đạo thì:

\[
|S|=r|G|.
\]

Kết hợp hai cách đếm:

\[
\sum_{g\in G}|Fix(g)|=r|G|.
\]

Chia hai vế cho `|G|`, ta thu được:

\[
r=\frac{1}{|G|}\sum_{g\in G}|Fix(g)|.
\]

Vì `r=|X/G|`, đây chính là công thức Burnside.

## 7. Ví dụ 1: tô màu ba đỉnh tam giác đến đối xứng quay

Tô ba đỉnh của một tam giác đều bằng hai màu, chẳng hạn đỏ và xanh. Các cách tô có gắn nhãn đỉnh là:

\[
|X|=2^3=8.
\]

Ta xem hai cách tô là tương đương nếu một cách nhận được từ cách kia bằng phép quay của tam giác. Nhóm quay `C₃` có ba phần tử:

- `e`: quay 0° (đồng nhất).
- `r`: quay 120°.
- `r²`: quay 240°.

### Đếm điểm bất động

| Phép biến đổi | Điều kiện để cách tô được giữ nguyên | Số cách tô cố định |
|---|---|---:|
| `e` | Mọi cách tô đều giữ nguyên | 8 |
| `r` | Cả ba đỉnh phải cùng màu | 2 |
| `r²` | Cả ba đỉnh phải cùng màu | 2 |

Áp dụng Burnside:

\[
|X/C_3|=\frac{8+2+2}{3}=4.
\]

Vậy có 4 cách tô khác nhau khi bỏ qua đối xứng quay. Có thể mô tả chúng bằng số đỉnh màu đỏ: 0, 1, 2 hoặc 3. Với cùng số đỉnh đỏ, mọi cách chọn vị trí đều chuyển được cho nhau bằng phép quay.

Ví dụ này cho thấy số cách tô có gắn nhãn là 8, nhưng số cách tô thực sự khác nhau theo đối xứng quay chỉ là 4.

## 8. Ví dụ 2: tô màu các đỉnh hình vuông đến mọi đối xứng

Xét bốn đỉnh của hình vuông, mỗi đỉnh được tô một trong hai màu. Hai cách tô được xem là tương đương nếu có thể biến đổi qua phép quay hoặc phép phản xạ của hình vuông.

Nhóm đối xứng của hình vuông là nhóm nhị diện `D₄`, có 8 phần tử:

- 1 phép đồng nhất.
- 3 phép quay khác đồng nhất: 90°, 180°, 270°.
- 4 phép phản xạ: hai trục đi qua hai cặp đỉnh đối diện và hai trục đi qua trung điểm các cặp cạnh đối diện.

Với một hoán vị các đỉnh, cách tô được giữ nguyên khi mọi đỉnh trong cùng một chu trình của hoán vị có cùng màu. Nếu phép biến đổi có `c` chu trình trên bốn đỉnh, số cách tô cố định là `2ᶜ`.

| Loại phép biến đổi | Số phép | Số chu trình trên đỉnh | Số cách tô cố định mỗi phép |
|---|---:|---:|---:|
| Đồng nhất | 1 | 4 | `2⁴=16` |
| Quay 90° hoặc 270° | 2 | 1 | `2¹=2` |
| Quay 180° | 1 | 2 | `2²=4` |
| Phản xạ qua trục qua hai đỉnh đối diện | 2 | 3 | `2³=8` |
| Phản xạ qua trục qua trung điểm hai cạnh đối diện | 2 | 2 | `2²=4` |

Tổng số điểm bất động trên tất cả phép biến đổi là:

\[
16+2\cdot2+4+2\cdot8+2\cdot4=48.
\]

Theo Burnside:

\[
|X/D_4|=\frac{48}{8}=6.
\]

Vậy có 6 cách tô hình vuông khác nhau khi cho phép cả quay lẫn phản xạ.

Điểm cần chú ý: nếu chỉ cho phép quay, nhóm tác động chỉ có 4 phần tử và kết quả đếm có thể khác. Phải xác định chính xác những phép biến đổi nào được phép trước khi áp dụng công thức.

## 9. Đếm điểm bất động bằng chu trình của hoán vị

Nhiều tác động nhóm lên tập vị trí có thể được biểu diễn bằng các hoán vị. Nếu một phép biến đổi `g` chia `n` vị trí thành `c(g)` chu trình rời nhau, thì một cách tô bằng `q` màu được giữ nguyên bởi `g` khi và chỉ khi tất cả vị trí trong mỗi chu trình cùng màu.

Mỗi chu trình có `q` lựa chọn màu độc lập. Vì vậy:

\[
\boxed{|Fix(g)|=q^{c(g)}.}
\]

Kết quả này áp dụng khi cấu hình là phép gán một trong `q` màu cho từng vị trí và nhóm tác động bằng cách hoán vị các vị trí, không tác động thêm lên tên màu.

Với `n` vị trí, ta có thể:

1. Viết hoán vị tương ứng với phép đối xứng.
2. Phân tích hoán vị thành các chu trình rời nhau.
3. Đếm số chu trình `c(g)`.
4. Tính `q^{c(g)}`.

Sau đó cộng các giá trị cho mọi phần tử nhóm và chia cho `|G|`.

## 10. Công thức đếm vòng cổ bằng phép quay

Xét vòng cổ gồm `n` vị trí, mỗi vị trí được tô một trong `q` màu. Ta xem hai cách tô tương đương nếu một cách nhận được từ cách kia bằng phép quay; phép lật chưa được tính là đối xứng.

Nhóm quay là nhóm cyclic `Cₙ`. Phép quay `k` vị trí chia các vị trí thành:

\[
\gcd(n,k)
\]

chu trình. Vì vậy số cách tô được phép quay đó giữ nguyên là:

\[
q^{\gcd(n,k)}.
\]

Áp dụng Burnside, số vòng cổ khác nhau là:

\[
\boxed{
N(n,q)=\frac1n\sum_{k=0}^{n-1}q^{\gcd(n,k)}
},
\]

trong đó quy ước `gcd(n,0)=n`.

### Ví dụ: vòng cổ 4 vị trí, 2 màu

Với `n=4`, `q=2`, các số chu trình của bốn phép quay lần lượt là:

| Phép quay | `gcd(4,k)` | Số cách tô cố định |
|---|---:|---:|
| `k=0` | 4 | 16 |
| `k=1` | 1 | 2 |
| `k=2` | 2 | 4 |
| `k=3` | 1 | 2 |

Do đó:

\[
N(4,2)=\frac{16+2+4+2}{4}=6.
\]

Có 6 vòng cổ khác nhau nếu chỉ đồng nhất các cách tô qua phép quay.

## 11. Nhóm ổn định và kích thước quỹ đạo

Với cấu hình `x`, nhóm ổn định:

\[
Stab(x)=\{g\in G\mid g\cdot x=x\}
\]

chứa tất cả phép biến đổi giữ nguyên `x`. Định lý quỹ đạo – ổn định cho biết:

\[
\boxed{|Orb(x)|=\frac{|G|}{|Stab(x)|}.}
\]

Nếu một cấu hình có nhiều đối xứng nội tại, nhóm ổn định của nó lớn và quỹ đạo nhỏ. Nếu cấu hình không có đối xứng nào ngoài phép đồng nhất, nhóm ổn định chỉ có một phần tử và quỹ đạo có kích thước `|G|`.

Điều này giải thích vì sao các lớp tương đương có thể có kích thước khác nhau. Ví dụ, cách tô tất cả đỉnh cùng màu được giữ nguyên bởi mọi phép quay, còn một cách tô bất đối xứng có thể chỉ được phép đồng nhất giữ nguyên. Vì vậy không thể luôn lấy tổng số cấu hình chia cho `|G|` để đếm số quỹ đạo.

Burnside xử lý sự khác nhau về kích thước quỹ đạo bằng cách tính trung bình số điểm bất động.

## 12. Khi nào có thể chia trực tiếp cho kích thước nhóm?

Nếu mọi cấu hình đều có nhóm ổn định chỉ gồm phần tử đơn vị, tác động được gọi là **tự do** (*free action*). Khi đó mọi quỹ đạo có đúng `|G|` phần tử, nên:

\[
|X/G|=\frac{|X|}{|G|}.
\]

Đây là trường hợp đặc biệt của Burnside. Nếu có cấu hình được giữ nguyên bởi phép biến đổi khác đồng nhất, tác động không tự do và các quỹ đạo có thể có kích thước nhỏ hơn `|G|`.

Ví dụ, nhóm quay `C₃` tác động lên các cách tô ba đỉnh bằng hai màu không tự do: hai cách tô đồng màu được mọi phép quay giữ nguyên. Vì vậy không thể lấy `8/3` để đếm số lớp; Burnside cho kết quả chính xác là 4.

## 13. Burnside và phép đếm bằng đại diện chuẩn

Một cách khác để đếm lớp tương đương là chọn một **đại diện chuẩn** trong mỗi quỹ đạo, chẳng hạn chuỗi nhỏ nhất theo thứ tự từ điển. Khi đó số lớp tương đương bằng số đại diện chuẩn.

Phương pháp đại diện có thể hữu ích khi cần liệt kê các cấu hình thực tế. Tuy nhiên, việc xác định và chứng minh quy tắc chọn đại diện có thể phức tạp, đặc biệt khi nhóm lớn hoặc cấu hình có nhiều đối xứng.

Burnside chỉ cần tính số cấu hình cố định bởi từng phép biến đổi. Nó thường thích hợp khi:

- Có thể mô tả các phép đối xứng rõ ràng.
- Dễ đếm cấu hình bất biến dưới từng phép.
- Chỉ cần số lượng lớp tương đương, không cần liệt kê từng đại diện.

Hai phương pháp trả lời cùng một câu hỏi đếm, nhưng phù hợp với các mục tiêu tính toán khác nhau.

## 14. Những giả thiết cần kiểm tra

Trước khi dùng bổ đề Burnside, cần xác nhận:

1. `G` là một nhóm hữu hạn, không chỉ là một tập phép biến đổi tùy ý.
2. `X` là tập cấu hình hữu hạn.
3. Mỗi phép biến đổi trong `G` ánh xạ cấu hình hợp lệ thành cấu hình hợp lệ.
4. Phép biến đổi đồng nhất giữ nguyên mọi cấu hình.
5. Hợp thành phép biến đổi tuân theo phép nhân trong nhóm.
6. Quan hệ tương đương cần đếm đúng là quan hệ được sinh bởi tác động của nhóm đã chọn.

Nếu bỏ sót một phép đối xứng, ta có thể đếm quá nhiều lớp. Nếu đưa vào một phép biến đổi không được bài toán cho phép, ta có thể gộp những cấu hình vốn phải được xem là khác nhau.

Ví dụ, đếm vòng cổ có thể chỉ đồng nhất phép quay, trong khi đếm vòng tay thường đồng nhất cả phép quay lẫn phép lật. Hai mô hình dùng hai nhóm khác nhau và có thể cho kết quả khác nhau.

## 15. Những lỗi thường gặp

| Lỗi | Vì sao sai hoặc chưa đủ? | Cách khắc phục |
|---|---|---|
| Lấy tổng số cấu hình chia cho `|G|` trong mọi trường hợp | Quỹ đạo có thể có kích thước khác nhau | Kiểm tra tác động có tự do không hoặc dùng Burnside |
| Quên phần tử đồng nhất | Phần tử đơn vị giữ nguyên toàn bộ cấu hình | Tính `|Fix(e)|=|X|` |
| Xác định sai nhóm đối xứng | Quan hệ tương đương bị thay đổi | Nêu rõ có cho phép quay, lật, phản xạ hay đổi nhãn không |
| Đếm sai số chu trình của hoán vị | Số cách tô cố định là `q^{c(g)}` phụ thuộc chính xác vào số chu trình | Viết phân tích chu trình trước khi tính |
| Cho rằng mọi phép biến đổi giữ nguyên cùng số cấu hình | Các phép biến đổi khác nhau có thể có cấu trúc chu trình khác nhau | Tính `|Fix(g)|` riêng cho từng loại phần tử |
| Chia trung bình nhưng không chứng minh tác động nhóm | Công thức Burnside yêu cầu một tác động nhóm hợp lệ | Kiểm tra các tiên đề tác động và tính hữu hạn |
| Nhầm cấu hình có gắn nhãn với lớp tương đương | Một lớp có thể chứa nhiều cách gán vị trí khác nhau | Xác định rõ đối tượng cần đếm là cấu hình hay quỹ đạo |
| Dùng nhóm quay khi bài toán cho phép cả lật | Bỏ sót đối xứng được phép | Dùng nhóm nhị diện khi cần đồng nhất quay và phản xạ |

## 16. Quy trình áp dụng bổ đề Burnside

Khi cần đếm cấu hình đến đối xứng, hãy làm theo:

1. **Xác định tập cấu hình `X`:** mô tả đầy đủ các cấu hình có gắn nhãn và tính `|X|` nếu có thể.
2. **Xác định phép đối xứng:** liệt kê các phép quay, phản xạ hoặc hoán vị được phép.
3. **Lập nhóm `G`:** kiểm tra phép đồng nhất, phép nghịch đảo và tính đóng dưới hợp thành.
4. **Xác định tác động:** mô tả mỗi phép biến đổi tác động lên vị trí hoặc thành phần cấu hình.
5. **Tính điểm bất động:** với mỗi `g`, tìm `Fix(g)` hoặc đếm trực tiếp `|Fix(g)|`.
6. **Dùng chu trình nếu phù hợp:** nếu `g` hoán vị các vị trí và có `c(g)` chu trình, số cách tô cố định bằng `q^{c(g)}`.
7. **Cộng và lấy trung bình:** tính tổng số điểm bất động rồi chia cho `|G|`.
8. **Kiểm tra kết quả:** số quỹ đạo phải là số nguyên không âm; so sánh với liệt kê trực tiếp ở trường hợp nhỏ nếu có thể.
9. **Diễn giải:** nêu rõ kết quả đã đồng nhất những loại đối xứng nào.

Trước khi kết luận, hãy tự hỏi:

- Nhóm đang dùng có đúng với khái niệm “tương đương” của đề bài không?
- Tập cấu hình có hữu hạn và được nhóm bảo toàn không?
- Phép đồng nhất có được tính với `|Fix(e)|=|X|` không?
- Điểm bất động của từng phép biến đổi được đếm dựa trên điều kiện nào?
- Có thể dùng chu trình của hoán vị để đơn giản hóa phép đếm không?
- Kết quả trung bình có phải số nguyên không?

## 17. Ghi nhớ

- Tác động nhóm mô tả các phép đối xứng được phép trên tập cấu hình.
- Quỹ đạo của một cấu hình gồm mọi cấu hình có thể nhận được từ nó bằng các phép trong nhóm.
- Các quỹ đạo là những lớp của một quan hệ tương đương; số cấu hình không phân biệt đối xứng là số quỹ đạo.
- `Fix(g)` là tập cấu hình được phép biến đổi `g` giữ nguyên.
- Bổ đề Burnside: `|X/G|=(1/|G|)Σ_{g∈G}|Fix(g)|`.
- Chứng minh Burnside dựa trên đếm kép các cặp `(g,x)` thỏa `g·x=x` và định lý quỹ đạo – ổn định.
- Với phép hoán vị có `c` chu trình tác động lên vị trí tô màu bằng `q` màu, số cấu hình cố định là `q^c`.
- Chỉ được chia `|X|` cho `|G|` trực tiếp khi tác động tự do; Burnside áp dụng cả khi có cấu hình đối xứng.
- Phải xác định đúng nhóm đối xứng: chỉ quay hay cả quay và phản xạ.
