# Kỳ vọng có điều kiện và quy tắc kỳ vọng lặp

Trong module **Computer Science Mathematical Foundations**, kỳ vọng mô tả giá trị trung bình của một đại lượng ngẫu nhiên, còn **kỳ vọng có điều kiện** mô tả giá trị trung bình khi ta đã biết một phần thông tin về phép thử. Hai khái niệm kết hợp thành quy tắc kỳ vọng lặp (law of iterated expectations): có thể tính kỳ vọng tổng thể bằng cách tính kỳ vọng trong từng trường hợp rồi lấy trung bình theo xác suất của các trường hợp đó. Quy tắc này rất hữu ích khi phân tích thuật toán ngẫu nhiên, hệ thống nhiều giai đoạn, số yêu cầu và chi phí phụ thuộc vào trạng thái.

## 1. Ôn lại kỳ vọng

Với biến ngẫu nhiên rời rạc `X` có PMF `p_X(x)`, kỳ vọng được định nghĩa bởi:

```text
E[X] = Σ_x x P(X=x)
```

Với biến ngẫu nhiên liên tục có mật độ `f_X(x)`, nếu tích phân hội tụ phù hợp:

```text
E[X] = ∫_{-∞}^{∞} x f_X(x) dx
```

Kỳ vọng là trung bình có trọng số theo xác suất. Nó không nhất thiết là một giá trị mà biến ngẫu nhiên có thể nhận. Ví dụ, kết quả của một xúc xắc cân đối là `1,...,6`, nhưng kỳ vọng bằng `3.5`.

Khi ta biết thêm thông tin, phân bố của `X` có thể thay đổi. Kỳ vọng có điều kiện cho biết trung bình của `X` sau khi cập nhật thông tin đó.

## 2. Kỳ vọng khi biết một biến cố xảy ra

Cho biến cố `A` với `P(A)>0` và biến ngẫu nhiên khả tích `X`. Kỳ vọng của `X` khi biết `A` xảy ra được định nghĩa:

```text
E[X | A] = E[X · 1_A] / P(A)
```

Trong đó `1_A` là biến chỉ báo của `A`: bằng `1` nếu `A` xảy ra và bằng `0` nếu `A` không xảy ra.

Với `X` rời rạc, công thức tương đương:

```text
E[X | A] = Σ_x x P(X=x | A)
```

Ta chỉ lấy trung bình trên các kết quả còn có thể xảy ra sau khi đã biết `A` đúng, với xác suất có điều kiện tương ứng.

### 2.1. Ví dụ với xúc xắc

Gieo một xúc xắc cân đối và đặt `X` là số chấm xuất hiện. Gọi `A` là biến cố “kết quả lớn hơn 3”:

```text
A = {4,5,6}
P(A) = 3/6 = 1/2
```

Khi biết `A` xảy ra, ba kết quả `4,5,6` đồng khả năng. Vì vậy:

```text
E[X | A] = (4+5+6)/3 = 5
```

Trong khi kỳ vọng ban đầu là:

```text
E[X] = (1+2+3+4+5+6)/6 = 3.5
```

Thông tin “số chấm lớn hơn 3” làm thay đổi phân bố mà ta dùng để tính trung bình.

## 3. Kỳ vọng có điều kiện theo một biến ngẫu nhiên

Ta thường biết giá trị của một biến ngẫu nhiên `Y` thay vì chỉ biết một biến cố đơn lẻ. Với `Y` rời rạc và `P(Y=y)>0`, định nghĩa:

```text
E[X | Y=y] = Σ_x x P(X=x | Y=y)
```

Đây là một con số ứng với giá trị cụ thể `y`.

Khi chưa biết `Y` nhận giá trị nào, biểu thức:

```text
E[X | Y]
```

là một **biến ngẫu nhiên**: nó nhận giá trị `E[X|Y=y]` khi `Y=y`. Nếu đặt `g(y)=E[X|Y=y]`, thì:

```text
E[X | Y] = g(Y)
```

Vì vậy cần phân biệt:

- `E[X|Y=y]`: một giá trị trung bình khi đã biết `Y=y`.
- `E[X|Y]`: biến ngẫu nhiên ghi lại giá trị trung bình tương ứng với thông tin thực tế về `Y`.

### 3.1. Tính từ phân phối đồng thời

Nếu `X,Y` rời rạc, biết PMF đồng thời `p_{X,Y}(x,y)`, ta có:

```text
P(X=x | Y=y) = P(X=x,Y=y) / P(Y=y)
```

với `P(Y=y)>0`. Do đó:

```text
E[X | Y=y]
= Σ_x x P(X=x,Y=y) / P(Y=y)
```

Ta cũng có thể viết `P(X=x,Y=y)=P(X=x|Y=y)P(Y=y)` để chuyển giữa xác suất đồng thời và xác suất có điều kiện.

### 3.2. Ví dụ với bảng phân phối đồng thời

Giả sử `Y` là trạng thái tải của một dịch vụ, nhận hai giá trị `thấp` và `cao`. `X` là số yêu cầu thất bại trong một khoảng thời gian. Cho phân phối đồng thời:

| Trạng thái `Y` | `X=0` | `X=1` | `X=2` | Tổng |
|---|---:|---:|---:|---:|
| Thấp | 0.40 | 0.10 | 0.00 | 0.50 |
| Cao | 0.10 | 0.20 | 0.20 | 0.50 |

Khi biết tải thấp:

```text
E[X | Y=thấp]
= (0·0.40 + 1·0.10 + 2·0.00) / 0.50
= 0.2
```

Khi biết tải cao:

```text
E[X | Y=cao]
= (0·0.10 + 1·0.20 + 2·0.20) / 0.50
= 1.2
```

Do đó `E[X|Y]` bằng `0.2` khi tải thấp và bằng `1.2` khi tải cao. Nó là biến ngẫu nhiên phụ thuộc vào trạng thái `Y`.

Kỳ vọng không điều kiện là:

```text
E[X] = 0·0.50 + 1·0.30 + 2·0.20 = 0.7
```

Ta sẽ thấy giá trị `0.7` cũng thu được bằng cách lấy trung bình hai kỳ vọng có điều kiện theo xác suất của từng trạng thái.

## 4. Kỳ vọng có điều kiện trong trường hợp liên tục

Nếu `X,Y` có mật độ đồng thời `f_{X,Y}(x,y)` và mật độ biên `f_Y(y)>0`, mật độ có điều kiện là:

```text
f_{X|Y}(x|y) = f_{X,Y}(x,y) / f_Y(y)
```

Kỳ vọng có điều kiện tại `Y=y` được tính bằng tích phân:

```text
E[X | Y=y] = ∫_{-∞}^{∞} x f_{X|Y}(x|y) dx
```

Với biến liên tục, xác suất `P(Y=y)` tại một điểm thường bằng `0`, vì vậy không thể dùng trực tiếp tỷ số `P(X=x,Y=y)/P(Y=y)` như trường hợp rời rạc. Ta dùng mật độ có điều kiện hoặc phân phối có điều kiện.

Nếu đặt `g(y)=E[X|Y=y]`, thì quy tắc kỳ vọng lặp có dạng tích phân:

```text
E[X] = ∫_{-∞}^{∞} g(y) f_Y(y) dy
```

Biểu thức này lấy trung bình các kỳ vọng có điều kiện theo mật độ của `Y`.

## 5. Quy tắc kỳ vọng lặp

**Quy tắc kỳ vọng lặp** (law of iterated expectations), còn gọi là **luật kỳ vọng toàn phần**, phát biểu:

```text
E[E[X | Y]] = E[X]
```

Nếu `Y` rời rạc, công thức tương đương:

```text
E[X] = Σ_y E[X | Y=y] P(Y=y)
```

Ý nghĩa: chia các kết quả thành các nhóm theo giá trị của `Y`, tính trung bình `X` trong từng nhóm, rồi lấy trung bình các kết quả đó với trọng số là xác suất nhóm.

### 5.1. Chứng minh cho biến rời rạc

Bắt đầu từ định nghĩa:

```text
E[E[X|Y]]
= Σ_y E[X|Y=y] P(Y=y)
```

Thay biểu thức của kỳ vọng có điều kiện:

```text
= Σ_y [Σ_x x P(X=x|Y=y)] P(Y=y)
```

Dùng quy tắc nhân xác suất:

```text
P(X=x|Y=y)P(Y=y) = P(X=x,Y=y)
```

Ta được:

```text
E[E[X|Y]]
= Σ_y Σ_x x P(X=x,Y=y)
= Σ_x x Σ_y P(X=x,Y=y)
= Σ_x x P(X=x)
= E[X]
```

Ở bước cuối, ta cộng xác suất đồng thời trên mọi giá trị của `Y` để thu được phân phối biên của `X`.

### 5.2. Áp dụng vào ví dụ trạng thái tải

Ở ví dụ trước:

```text
P(Y=thấp) = 0.5
P(Y=cao) = 0.5
E[X|Y=thấp] = 0.2
E[X|Y=cao] = 1.2
```

Do đó:

```text
E[X] = 0.2·0.5 + 1.2·0.5 = 0.7
```

Kết quả trùng với cách tính trực tiếp từ phân phối biên của `X`.

## 6. Kỳ vọng toàn phần theo một phân hoạch

Quy tắc kỳ vọng lặp có thể phát biểu bằng một phân hoạch hữu hạn của không gian mẫu. Giả sử `A₁,...,Aₙ` đôi một rời nhau, hợp của chúng bằng `Ω`, và `P(Aᵢ)>0`. Khi đó:

```text
E[X] = Σᵢ P(Aᵢ) E[X | Aᵢ]
```

Mỗi `Aᵢ` là một trường hợp có thể xảy ra. Công thức không yêu cầu các biến cố có xác suất bằng nhau; mỗi kỳ vọng có điều kiện được nhân với xác suất của trường hợp tương ứng.

Ví dụ, một hệ thống có ba chế độ vận hành:

| Chế độ | Xác suất | Số phút xử lý kỳ vọng khi ở chế độ đó |
|---|---:|---:|
| Bình thường | 0.7 | 2 |
| Tải cao | 0.2 | 5 |
| Dự phòng | 0.1 | 8 |

Kỳ vọng thời gian xử lý:

```text
E[T] = 0.7·2 + 0.2·5 + 0.1·8
     = 1.4 + 1.0 + 0.8
     = 3.2 phút
```

Đây là cách tính thường gặp khi hệ thống có nhiều trạng thái hoặc nhiều nhánh thực thi.

## 7. Kỳ vọng lặp qua nhiều tầng thông tin

Đôi khi ta có nhiều mức thông tin. Ví dụ, biết khu vực máy chủ `R`, rồi biết chính xác máy chủ `S` trong khu vực đó. Ta có thể tính kỳ vọng có điều kiện ở mức chi tiết trước, sau đó lấy trung bình lại theo thông tin thô hơn.

Nếu `Y` và `Z` là các biến ngẫu nhiên rời rạc, quy tắc lặp cho biết:

```text
E[E[X | Y,Z] | Y] = E[X | Y]
```

Ta có thể hiểu như sau:

1. `E[X|Y,Z]` là kỳ vọng sau khi biết cả hai thông tin `Y` và `Z`.
2. Khi chỉ còn giữ thông tin `Y`, ta lấy trung bình các giá trị này theo phân phối có điều kiện của `Z` khi biết `Y`.
3. Kết quả chính là kỳ vọng chỉ điều kiện theo `Y`.

Ví dụ: `Y` là vùng triển khai (`A` hoặc `B`), `Z` là máy chủ trong vùng, còn `X` là độ trễ. Ta có thể tính độ trễ kỳ vọng cho từng máy chủ, rồi lấy trung bình theo xác suất chọn máy chủ trong từng vùng để có `E[X|Y]`.

### 7.1. Dạng tổng quát với các tập thông tin lồng nhau

Trong xác suất nâng cao, thông tin được biểu diễn bằng sigma-đại số. Nếu `H` là thông tin thô hơn và `G` chứa toàn bộ thông tin của `H` cùng thông tin chi tiết bổ sung (`H ⊆ G`), thì:

```text
E[E[X | G] | H] = E[X | H]
```

Đây là dạng tổng quát của quy tắc kỳ vọng lặp: sau khi tính kỳ vọng với thông tin chi tiết, lấy trung bình theo thông tin thô hơn sẽ đưa ta về kỳ vọng có điều kiện theo thông tin thô.

Ta không cần thao tác trực tiếp với sigma-đại số trong các ví dụ rời rạc cơ bản; có thể hiểu chúng như các mức thông tin hoặc phân hoạch lồng nhau.

## 8. Một số tính chất quan trọng của kỳ vọng có điều kiện

Với các biến ngẫu nhiên khả tích và điều kiện phù hợp, kỳ vọng có điều kiện thỏa những tính chất sau.

### 8.1. Tuyến tính

Với các hằng số `a,b`:

```text
E[aX+bY | Z] = aE[X|Z] + bE[Y|Z]
```

Đặc biệt:

```text
E[X+Y | Z] = E[X|Z] + E[Y|Z]
```

Không cần giả sử `X` và `Y` độc lập.

### 8.2. Có thể đưa đại lượng đã biết ra ngoài

Nếu `g(Y)` là đại lượng được xác định bởi thông tin `Y`, thì:

```text
E[g(Y)X | Y] = g(Y) E[X | Y]
```

Ví dụ, khi biết số tác vụ `N`, nếu mỗi tác vụ có chi phí ngẫu nhiên `Cᵢ`, ta có thể đưa `N` ra ngoài kỳ vọng có điều kiện khi điều kiện và cấu trúc mô hình cho phép.

### 8.3. Bảo toàn thứ tự

Nếu `X≤W` gần như chắc chắn, thì:

```text
E[X|Y] ≤ E[W|Y]
```

Nếu `X≥0`, thì `E[X|Y]≥0` gần như chắc chắn.

### 8.4. Biến đã biết khi điều kiện hóa

Nếu `X` là hàm của `Y`, nghĩa là `X=h(Y)`, thì khi biết `Y` ta đã biết `X`:

```text
E[X | Y] = X
```

### 8.5. Độc lập

Nếu `X` độc lập với `Y`, thì thông tin về `Y` không làm thay đổi phân phối của `X`, do đó:

```text
E[X | Y] = E[X]
```

Ngược lại, đẳng thức kỳ vọng có điều kiện bằng kỳ vọng không đủ để kết luận `X` và `Y` độc lập; hai biến có thể phụ thuộc nhưng có cùng trung bình có điều kiện.

## 9. Ví dụ ứng dụng: số tác vụ ngẫu nhiên và chi phí mỗi tác vụ

Một chương trình xử lý số tác vụ ngẫu nhiên `N`. Giả sử:

- `N` là số tác vụ cần xử lý.
- `Cᵢ` là chi phí xử lý tác vụ thứ `i`.
- Với mỗi tác vụ, kỳ vọng chi phí có điều kiện theo `N` bằng `μ` và không phụ thuộc giá trị `N`.
- Tổng chi phí là `T=Σ_{i=1}^{N} Cᵢ`.

Khi đã biết `N=n`, tính tuyến tính của kỳ vọng cho:

```text
E[T | N=n] = nμ
```

Vì vậy:

```text
E[T | N] = Nμ
E[T] = E[E[T|N]]
     = E[Nμ]
     = μ E[N]
```

Ví dụ nếu số tác vụ trung bình là `E[N]=20` và chi phí trung bình mỗi tác vụ là `μ=3 ms`, thì:

```text
E[T] = 20 × 3 = 60 ms
```

Đẳng thức này không yêu cầu các chi phí `Cᵢ` độc lập với nhau để cộng kỳ vọng. Điều quan trọng là kỳ vọng có điều kiện của mỗi chi phí khi biết `N` bằng `μ` theo giả thiết đã nêu. Nếu chi phí mỗi tác vụ thay đổi theo số tác vụ hoặc trạng thái hệ thống, cần dùng giá trị kỳ vọng có điều kiện phù hợp.

## 10. Ví dụ ứng dụng: thuật toán ngẫu nhiên có hai nhánh

Một thuật toán chọn một trong hai chiến lược:

- Chiến lược `A` với xác suất `0.8`, có số phép so sánh kỳ vọng khi đã chọn là `10`.
- Chiến lược `B` với xác suất `0.2`, có số phép so sánh kỳ vọng khi đã chọn là `40`.

Gọi `C` là số phép so sánh và `S` là chiến lược được chọn. Khi đó:

```text
E[C] = E[E[C|S]]
     = 0.8·10 + 0.2·40
     = 8 + 8
     = 16
```

Ta không cần xây dựng phân phối đầy đủ của `C` nếu mục tiêu chỉ là kỳ vọng. Chỉ cần biết xác suất từng nhánh và kỳ vọng chi phí trong mỗi nhánh.

Đây là kỹ thuật phổ biến khi phân tích thuật toán ngẫu nhiên: điều kiện hóa theo lựa chọn đầu tiên, pivot, cấu trúc đầu vào hoặc trạng thái trung gian.

## 11. Ví dụ với phân phối hỗn hợp

Giả sử một biến ngẫu nhiên `X` được sinh theo hai chế độ:

- Chọn chế độ `A` với xác suất `α`.
- Chọn chế độ `B` với xác suất `1−α`.

Trong chế độ `A`, `E[X|A]=μ_A`; trong chế độ `B`, `E[X|B]=μ_B`. Kỳ vọng tổng thể là:

```text
E[X] = α μ_A + (1-α) μ_B
```

Ví dụ, thời gian phản hồi có kỳ vọng `100 ms` ở chế độ cache hit và `500 ms` ở chế độ cache miss. Nếu xác suất cache hit là `0.9`, thì:

```text
E[T] = 0.9·100 + 0.1·500
     = 90 + 50
     = 140 ms
```

Giá trị trung bình phụ thuộc vào tỷ lệ xuất hiện của từng chế độ. Nếu tỷ lệ cache hit thay đổi, kỳ vọng tổng thể cũng thay đổi dù hiệu năng có điều kiện của từng chế độ giữ nguyên.

## 12. Phân biệt kỳ vọng có điều kiện và kỳ vọng của biến đã điều kiện

Các biểu thức sau có ý nghĩa khác nhau:

| Biểu thức | Ý nghĩa |
|---|---|
| `E[X]` | Kỳ vọng trước khi biết thêm thông tin |
| `E[X|A]` | Kỳ vọng khi biết biến cố `A` xảy ra; là một số |
| `E[X|Y=y]` | Kỳ vọng khi biết `Y` nhận giá trị `y`; là một số |
| `E[X|Y]` | Biến ngẫu nhiên phụ thuộc vào giá trị thực tế của `Y` |
| `E[E[X|Y]]` | Kỳ vọng của biến ngẫu nhiên kỳ vọng có điều kiện; bằng `E[X]` |

Một lỗi thường gặp là xem `E[X|Y]` như một hằng số. Nó chỉ là hằng số nếu kỳ vọng có điều kiện không phụ thuộc vào giá trị `Y` (chẳng hạn trong trường hợp `X` độc lập với `Y`).

## 13. Cách sử dụng quy tắc kỳ vọng lặp để giải bài toán

Khi biểu thức `E[X]` khó tính trực tiếp, hãy tìm một biến `Y` hoặc một phân hoạch giúp việc tính có điều kiện đơn giản hơn:

1. Xác định đại lượng cần lấy kỳ vọng `X`.
2. Chọn thông tin `Y` giúp chia bài toán thành các trường hợp dễ phân tích.
3. Tính `P(Y=y)` cho từng giá trị `y`.
4. Tính `E[X|Y=y]` trong từng trường hợp.
5. Lấy trung bình có trọng số:

```text
E[X] = Σ_y E[X|Y=y] P(Y=y)
```

6. Kiểm tra các trường hợp có bao phủ hết không gian mẫu và xác suất có tổng bằng `1`.
7. Nếu có nhiều tầng thông tin, áp dụng quy tắc lặp từ tầng chi tiết về tầng tổng quát.

Việc chọn biến điều kiện phù hợp thường là phần sáng tạo nhất. Một biến điều kiện tốt làm cho cấu trúc còn lại đơn giản, ví dụ cố định số tác vụ, trạng thái đầu tiên hoặc nhánh mà thuật toán chọn.

## 14. Những lỗi thường gặp

1. **Nhầm `E[X|Y=y]` với `E[X|Y]`:** biểu thức thứ nhất là một số; biểu thức thứ hai là biến ngẫu nhiên.
2. **Quên trọng số xác suất:** không được lấy trung bình đều các kỳ vọng có điều kiện nếu các trường hợp có xác suất khác nhau.
3. **Chỉ xét một số trường hợp:** phân hoạch phải bao phủ toàn bộ không gian mẫu.
4. **Các trường hợp giao nhau:** nếu dùng công thức tổng theo phân hoạch, các trường hợp phải đôi một rời nhau.
5. **Điều kiện hóa trên biến cố xác suất bằng `0` bằng công thức tỷ số:** `E[X|A]` theo định nghĩa cơ bản cần `P(A)>0`; trường hợp liên tục cần phân phối có điều kiện thích hợp.
6. **Cho rằng kỳ vọng có điều kiện luôn nhỏ hơn kỳ vọng ban đầu:** nó có thể lớn hơn hoặc nhỏ hơn tùy thông tin đã biết.
7. **Dùng độc lập khi chưa chứng minh:** công thức `E[X|Y]=E[X]` cần giả thiết độc lập (hoặc điều kiện đủ tương ứng).
8. **Cho rằng `E[X|Y]=E[X]` chứng minh độc lập:** đẳng thức kỳ vọng không đủ xác định toàn bộ phân phối có điều kiện.
9. **Nhầm quy tắc kỳ vọng lặp với quy tắc phương sai:** kỳ vọng lặp nói `E[E[X|Y]]=E[X]`; phương sai toàn phần là một công thức khác.
10. **Bỏ qua khả tích:** các công thức kỳ vọng hữu hạn cần điều kiện tồn tại kỳ vọng, chẳng hạn `E[|X|]<∞`.
11. **Với biến liên tục, chia xác suất tại điểm:** thường `P(Y=y)=0`; cần dùng mật độ hoặc phân phối có điều kiện.
12. **Giả định chi phí mỗi tác vụ có kỳ vọng cố định:** nếu chi phí phụ thuộc vào `N` hoặc trạng thái, phải giữ sự phụ thuộc đó trong kỳ vọng có điều kiện.

## 15. Tự kiểm tra

1. `E[X|A]` được định nghĩa thế nào khi `P(A)>0`? Đáp án: `E[X·1_A]/P(A)`.
2. `E[X|Y=y]` là loại đại lượng gì? Một số, ứng với thông tin `Y=y`.
3. `E[X|Y]` là loại đại lượng gì? Một biến ngẫu nhiên là hàm của thông tin `Y`.
4. Quy tắc kỳ vọng lặp phát biểu điều gì? `E[E[X|Y]]=E[X]`.
5. Nếu `Y` rời rạc, công thức kỳ vọng toàn phần là gì? `E[X]=Σ_y E[X|Y=y]P(Y=y)`.
6. Vì sao phải nhân `E[X|Y=y]` với `P(Y=y)`? Vì mỗi trường hợp đóng góp theo xác suất xuất hiện của nó.
7. Nếu `X` độc lập với `Y`, `E[X|Y]` bằng gì? Bằng `E[X]` gần như chắc chắn.
8. Nếu `X=h(Y)`, `E[X|Y]` bằng gì? Bằng `X` gần như chắc chắn.
9. Có cần `X` và `Y` độc lập để dùng quy tắc kỳ vọng lặp không? Không.
10. Nếu `T` là tổng chi phí của `N` tác vụ và `E[T|N]=Nμ`, `E[T]` bằng gì? `μE[N]`.
11. Khi `Y` liên tục, có thể dùng trực tiếp `P(X=x,Y=y)/P(Y=y)` không? Không; thường cần mật độ có điều kiện vì xác suất tại một điểm bằng `0`.
12. Quy tắc `E[E[X|Y,Z]|Y]=E[X|Y]` diễn giải điều gì? Lấy trung bình kỳ vọng có điều kiện theo thông tin chi tiết `Y,Z` khi chỉ giữ thông tin `Y` sẽ trả về kỳ vọng điều kiện theo `Y`.

Kỳ vọng có điều kiện giúp tính trung bình sau khi biết một phần thông tin; quy tắc kỳ vọng lặp cho phép quay lại kỳ vọng tổng thể bằng cách lấy trung bình các trường hợp có điều kiện theo xác suất của chúng. Khi giải bài toán, hãy chọn thông tin điều kiện làm cho từng trường hợp dễ tính, bảo đảm các trường hợp tạo thành phân hoạch và giữ đúng trọng số xác suất.
