# Entropy chung, entropy có điều kiện và quy tắc chuỗi

Trong module **Computer Science Mathematical Foundations**, lý thuyết thông tin định lượng mức độ bất định của các biến ngẫu nhiên và lượng thông tin thu được khi quan sát dữ liệu. **Entropy chung** đo độ bất định của một cặp hoặc một bộ biến ngẫu nhiên; **entropy có điều kiện** đo phần bất định còn lại khi đã biết một biến khác; **quy tắc chuỗi** phân rã entropy của nhiều biến thành tổng các entropy có điều kiện. Những công cụ này xuất hiện trong nén dữ liệu, truyền thông, học máy, phân tích thuật toán và thiết kế hệ thống.

## 1. Biến ngẫu nhiên rời rạc và phân phối

Xét hai biến ngẫu nhiên rời rạc `X` và `Y`, có thể nhận các giá trị trong những tập hữu hạn hoặc đếm được `𝒳` và `𝒴`. Phân phối biên của `X` là:

```text
p_X(x) = P(X=x)
```

Phân phối biên của `Y` được định nghĩa tương tự. Phân phối chung của cặp `(X,Y)` là:

```text
p_{X,Y}(x,y) = P(X=x, Y=y)
```

Phân phối chung phải không âm và tổng trên mọi cặp giá trị bằng `1`:

```text
p_{X,Y}(x,y) ≥ 0
Σ_x Σ_y p_{X,Y}(x,y) = 1
```

Các phân phối biên được tính bằng cách cộng phân phối chung theo biến còn lại:

```text
p_X(x) = Σ_y p_{X,Y}(x,y)
p_Y(y) = Σ_x p_{X,Y}(x,y)
```

Ví dụ, `X` có thể biểu diễn bit gửi đi, còn `Y` biểu diễn bit nhận được qua một kênh truyền có nhiễu. Phân phối chung mô tả xác suất của từng cặp bit gửi/nhận; từ đó ta có thể đo độ bất định của từng biến và phần thông tin còn thiếu sau khi quan sát biến kia.

## 2. Entropy của một biến ngẫu nhiên

Với biến ngẫu nhiên rời rạc `X`, entropy Shannon được định nghĩa:

```text
H(X) = -Σ_x p_X(x) log₂ p_X(x)
```

Quy ước `0 log₂ 0 = 0`, vì một giá trị có xác suất bằng `0` không đóng góp vào entropy. Khi dùng logarit cơ số `2`, đơn vị entropy là **bit**. Nếu dùng logarit tự nhiên `ln`, đơn vị thường gọi là **nat**.

Với support đếm được vô hạn, tổng được hiểu là tổng của một chuỗi các số hạng không âm và có thể bằng `+∞`. Các phép biến đổi đại số giữa nhiều entropy thường được viết dưới giả thiết các đại lượng liên quan hữu hạn, để tránh biểu thức không xác định như `∞−∞`.

Entropy đo độ bất định trung bình của `X`, không phải giá trị của `X` trong một lần quan sát. Một biến có phân phối tập trung vào một giá trị có entropy thấp; một biến phân bố đều trên nhiều giá trị có entropy cao hơn.

### 2.1. Ví dụ: một đồng xu

Với đồng xu công bằng, `X∈{0,1}` và:

```text
P(X=0)=1/2
P(X=1)=1/2
```

Khi đó:

```text
H(X) = -(1/2)log₂(1/2) - (1/2)log₂(1/2)
     = 1 bit
```

Ta cần trung bình một bit để mô tả kết quả của một lần tung đồng xu công bằng trong mô hình mã hóa lý tưởng.

Nếu đồng xu lệch với `P(X=1)=0.9`, `P(X=0)=0.1`, thì:

```text
H(X) = -0.9log₂(0.9) - 0.1log₂(0.1)
     ≈ 0.469 bit
```

Kết quả `1` xuất hiện thường xuyên hơn nên kết quả ít bất ngờ hơn; entropy giảm.

### 2.2. Các tính chất cơ bản

Với biến ngẫu nhiên có support hữu hạn:

- `H(X) ≥ 0`.
- `H(X)=0` khi và chỉ khi `X` là hằng số gần như chắc chắn.
- Nếu `X` có nhiều nhất `m` giá trị có xác suất dương, thì `H(X)≤log₂ m`.
- Dấu bằng trong cận trên xảy ra khi `X` phân phối đều trên đúng `m` giá trị.

Do đó entropy không âm và được cực đại bởi phân phối đều khi số giá trị có thể nhận được cố định.

## 3. Entropy chung

Entropy chung của hai biến ngẫu nhiên rời rạc `X` và `Y` được định nghĩa:

```text
H(X,Y) = -Σ_x Σ_y p_{X,Y}(x,y) log₂ p_{X,Y}(x,y)
```

Ta xem cặp `(X,Y)` như một biến ngẫu nhiên nhận giá trị trong tích Descartes `𝒳×𝒴`. Vì vậy `H(X,Y)` đo độ bất định của cả cặp, tức lượng thông tin trung bình cần để mô tả đồng thời hai giá trị.

### 3.1. Ví dụ: hai bit độc lập và công bằng

Cho `X` và `Y` là hai bit độc lập, mỗi bit nhận `0` hoặc `1` với xác suất `1/2`. Bốn cặp có cùng xác suất `1/4`:

| `X` | `Y` | `P(X,Y)` |
|---:|---:|---:|
| 0 | 0 | `1/4` |
| 0 | 1 | `1/4` |
| 1 | 0 | `1/4` |
| 1 | 1 | `1/4` |

Do đó:

```text
H(X,Y) = -4·(1/4)log₂(1/4)
       = 2 bits
```

Mỗi bit có một bit entropy và hai bit độc lập mang tổng cộng hai bit entropy.

### 3.2. Ví dụ: hai biến phụ thuộc hoàn toàn

Giả sử `Y=X` và `X` là bit công bằng. Khi đó chỉ có hai cặp có thể xảy ra:

```text
P(X=0,Y=0)=1/2
P(X=1,Y=1)=1/2
```

Hai cặp còn lại có xác suất `0`. Vì thế:

```text
H(X,Y) = -(1/2)log₂(1/2) -(1/2)log₂(1/2)
       = 1 bit
```

Biết `X` thì đã biết `Y`, nên cặp chỉ có lượng bất định bằng một bit thay vì hai bit. Entropy chung phản ánh sự phụ thuộc này.

## 4. Entropy có điều kiện

Entropy có điều kiện của `X` khi biết `Y` đo phần bất định còn lại về `X` sau khi quan sát `Y`. Với các biến rời rạc:

```text
H(X|Y) = Σ_y P(Y=y) H(X|Y=y)
```

Trong đó entropy của phân phối có điều kiện tại `Y=y` là:

```text
H(X|Y=y) = -Σ_x P(X=x|Y=y) log₂ P(X=x|Y=y)
```

Chỉ các giá trị `y` có `P(Y=y)>0` đóng góp vào tổng. Ta lấy entropy còn lại trong từng trường hợp `Y=y`, rồi tính trung bình theo xác suất xuất hiện của trường hợp đó.

### 4.1. Ví dụ: biết trạng thái tải

Giả sử `Y` là trạng thái tải của một dịch vụ (`thấp` hoặc `cao`), còn `X` cho biết có lỗi (`1`) hay không (`0`). Phân phối chung:

| `Y` | `X=0` | `X=1` | Tổng |
|---|---:|---:|---:|
| Thấp | 0.45 | 0.05 | 0.50 |
| Cao | 0.10 | 0.40 | 0.50 |

Khi biết tải thấp:

```text
P(X=1|Y=thấp) = 0.05/0.50 = 0.1
P(X=0|Y=thấp) = 0.9
H(X|Y=thấp) = -0.9log₂(0.9)-0.1log₂(0.1)
            ≈ 0.469 bit
```

Khi biết tải cao:

```text
P(X=1|Y=cao) = 0.40/0.50 = 0.8
P(X=0|Y=cao) = 0.2
H(X|Y=cao) = -0.2log₂(0.2)-0.8log₂(0.8)
           ≈ 0.722 bit
```

Vì hai trạng thái có xác suất `0.5`:

```text
H(X|Y) = 0.5·0.469 + 0.5·0.722
       ≈ 0.5955 bit
```

Biết trạng thái tải làm giảm bất định về lỗi so với khi chưa biết trạng thái. Tuy nhiên, vẫn còn bất định vì cùng một trạng thái tải có thể dẫn tới cả kết quả lỗi và không lỗi.

## 5. Entropy có điều kiện không đối xứng

Nói chung:

```text
H(X|Y) ≠ H(Y|X)
```

Biết `Y` có thể giúp dự đoán `X` tốt hơn mức mà biết `X` giúp dự đoán `Y`, hoặc ngược lại. Mức giảm bất định phụ thuộc vào phân phối chung.

Ví dụ, nếu `Y` là một mã phân loại xác định hoàn toàn từ `X`, nhưng nhiều giá trị `X` cùng ánh xạ tới một giá trị `Y`, thì `H(Y|X)=0` trong khi `H(X|Y)` có thể dương.

Trong trường hợp `Y=X`, cả hai entropy có điều kiện đều bằng `0`. Nhưng đây chỉ là trường hợp đặc biệt, không phải quy tắc chung.

## 6. Quy tắc chuỗi cho hai biến

**Quy tắc chuỗi** (chain rule) phát biểu:

```text
H(X,Y) = H(Y) + H(X|Y)
```

Đổi vai trò hai biến, ta cũng có:

```text
H(X,Y) = H(X) + H(Y|X)
```

Diễn giải: để mô tả cặp `(X,Y)`, ta có thể mô tả `Y` trước, sau đó mô tả phần thông tin về `X` còn lại khi đã biết `Y`. Tổng hai lượng thông tin trung bình bằng entropy chung của cặp.

### 6.1. Chứng minh quy tắc chuỗi

Với mọi cặp `(x,y)` có xác suất dương:

```text
p_{X,Y}(x,y) = p_Y(y) p_{X|Y}(x|y)
```

Thay vào định nghĩa entropy chung:

```text
H(X,Y)
= -Σ_x Σ_y p(x,y) log₂ p(x,y)
= -Σ_x Σ_y p(x,y) log₂[p_Y(y)p(x|y)]
```

Dùng `log(ab)=log(a)+log(b)`:

```text
H(X,Y)
= -Σ_x Σ_y p(x,y) log₂ p_Y(y)
  -Σ_x Σ_y p(x,y) log₂ p(x|y)
```

Ở tổng thứ nhất, cộng theo `x` cho ta `p_Y(y)`; ở tổng thứ hai, nhóm theo `y` cho ta entropy có điều kiện. Do đó:

```text
H(X,Y) = -Σ_y p_Y(y)log₂ p_Y(y)
         -Σ_y p_Y(y)Σ_x p(x|y)log₂ p(x|y)
       = H(Y) + H(X|Y)
```

Đây là chứng minh trực tiếp từ phân phối chung và phân phối có điều kiện.

## 7. Quy tắc chuỗi cho nhiều biến

Với ba biến rời rạc `X,Y,Z`, áp dụng quy tắc hai biến:

```text
H(X,Y,Z) = H(Z) + H(X,Y|Z)
```

Tiếp tục phân rã entropy có điều kiện:

```text
H(X,Y|Z) = H(Y|Z) + H(X|Y,Z)
```

Do đó:

```text
H(X,Y,Z) = H(Z) + H(Y|Z) + H(X|Y,Z)
```

Ta có thể đổi thứ tự biến và thu được các dạng tương đương, chẳng hạn:

```text
H(X,Y,Z) = H(X) + H(Y|X) + H(Z|X,Y)
```

Với dãy biến `X₁,...,Xₙ`, quy tắc chuỗi tổng quát là:

```text
H(X₁,...,Xₙ)
= H(X₁)
  + H(X₂|X₁)
  + H(X₃|X₁,X₂)
  + ...
  + H(Xₙ|X₁,...,Xₙ₋₁)
```

Ta mô tả tuần tự: biến đầu tiên, rồi mỗi biến tiếp theo khi đã biết tất cả biến đứng trước nó.

### 7.1. Ví dụ với chuỗi bit

Giả sử một nguồn tạo chuỗi ba bit `X₁,X₂,X₃`. Nếu các bit độc lập và công bằng:

```text
H(X₁,X₂,X₃) = H(X₁)+H(X₂)+H(X₃)
             = 1+1+1 = 3 bits
```

Vì tính độc lập làm cho phân phối của mỗi bit không thay đổi khi biết các bit trước.

Nếu `X₂=X₁` và `X₃=X₂`, thì:

```text
H(X₁,X₂,X₃)
= H(X₁)+H(X₂|X₁)+H(X₃|X₁,X₂)
= 1+0+0
= 1 bit
```

Ba vị trí được phát ra nhưng chỉ có một bit thông tin độc lập; hai bit sau được xác định từ bit đầu.

## 8. Entropy chung và entropy có điều kiện trong bảng phân phối

Xét bảng phân phối chung:

| `X` | `Y` | `p(x,y)` |
|---:|---:|---:|
| 0 | 0 | 0.4 |
| 0 | 1 | 0.1 |
| 1 | 0 | 0.1 |
| 1 | 1 | 0.4 |

Các phân phối biên đều cân bằng:

```text
P(X=0)=P(X=1)=0.5
P(Y=0)=P(Y=1)=0.5
H(X)=H(Y)=1 bit
```

Entropy chung:

```text
H(X,Y)
= -2(0.4log₂0.4) - 2(0.1log₂0.1)
≈ 1.7219 bits
```

Khi biết `Y=0`, phân phối của `X` là `(0.8,0.2)`; khi biết `Y=1`, phân phối là `(0.2,0.8)`. Cả hai có cùng entropy nhị phân:

```text
H(X|Y=0)=H(X|Y=1)≈0.7219 bit
H(X|Y)≈0.7219 bit
```

Quy tắc chuỗi được kiểm tra:

```text
H(Y)+H(X|Y) = 1 + 0.7219 = 1.7219
```

Kết quả khớp với `H(X,Y)`. Biết `Y` làm giảm entropy của `X` từ `1` xuống khoảng `0.7219` bit.

## 9. Độc lập và tính cộng của entropy

Hai biến rời rạc `X` và `Y` độc lập khi:

```text
p_{X,Y}(x,y)=p_X(x)p_Y(y)
```

Khi độc lập, entropy chung bằng tổng entropy biên:

```text
H(X,Y)=H(X)+H(Y)
```

Thay vào quy tắc chuỗi:

```text
H(X|Y)=H(X)
H(Y|X)=H(Y)
```

Thông tin về một biến không làm thay đổi phân phối của biến kia, nên không làm giảm entropy của nó.

Chiều ngược lại cũng đúng với các biến rời rạc: nếu `H(X|Y)=H(X)` thì `X` và `Y` độc lập (bỏ qua các giá trị điều kiện có xác suất bằng `0`).

## 10. Biết thêm thông tin không làm tăng entropy trung bình

Một tính chất quan trọng của entropy là:

```text
H(X|Y) ≤ H(X)
```

Trung bình, biết `Y` không làm tăng mức bất định về `X`. Dấu bằng xảy ra khi `X` và `Y` độc lập.

Ta có thể diễn giải qua **thông tin tương hỗ**:

```text
I(X;Y) = H(X) - H(X|Y)
       = H(Y) - H(Y|X)
       = H(X)+H(Y)-H(X,Y)
```

`I(X;Y)` đo lượng thông tin trung bình mà `Y` cung cấp về `X` (và bằng lượng thông tin `X` cung cấp về `Y`). Với biến rời rạc, `I(X;Y)≥0`; bằng `0` khi và chỉ khi hai biến độc lập.

Không được suy luận rằng quan sát cụ thể nào cũng làm entropy giảm. Một giá trị `y` riêng lẻ có thể khiến entropy `H(X|Y=y)` lớn hơn hoặc nhỏ hơn `H(X)`. Bất đẳng thức trên nói về trung bình theo mọi giá trị của `Y`.

## 11. Entropy có điều kiện theo nhiều biến

Với ba biến `X,Y,Z`, entropy có điều kiện theo cặp `(Y,Z)` là:

```text
H(X|Y,Z) = Σ_y Σ_z P(Y=y,Z=z) H(X|Y=y,Z=z)
```

Biết thêm một biến không làm tăng entropy có điều kiện trung bình:

```text
H(X|Y,Z) ≤ H(X|Y)
```

Đây là dạng điều kiện hóa lặp. Nó cho biết thông tin bổ sung `Z` không thể làm phần bất định trung bình về `X` tăng lên khi đã biết `Y`.

Quy tắc chuỗi có điều kiện:

```text
H(X,Y|Z) = H(X|Z) + H(Y|X,Z)
         = H(Y|Z) + H(X|Y,Z)
```

Ta có thể phân rã một cặp biến khi đã biết biến thứ ba, tương tự quy tắc chuỗi không điều kiện.

## 12. Cận entropy của biến và cặp biến

Nếu `X` có support gồm nhiều nhất `m` giá trị, thì:

```text
0 ≤ H(X) ≤ log₂ m
```

Với cặp `(X,Y)` có nhiều nhất `m·n` cặp giá trị:

```text
H(X,Y) ≤ log₂(mn) = log₂m + log₂n
```

Quy tắc chuỗi và tính không âm của entropy có điều kiện cho:

```text
H(X,Y) = H(Y)+H(X|Y) ≥ H(Y)
H(X,Y) ≥ H(X)
```

Vì thế entropy chung không nhỏ hơn entropy của từng biến thành phần. Nếu hai biến độc lập thì entropy chung bằng tổng; nếu phụ thuộc, entropy chung có thể nhỏ hơn tổng đó.

## 13. Entropy và mã hóa dữ liệu

Entropy có liên hệ với độ dài mã trung bình. Với nguồn rời rạc có xác suất `p(x)`, lượng thông tin tự thân của kết quả `x` là:

```text
I(x) = -log₂ p(x)
```

Kết quả hiếm có lượng thông tin tự thân lớn hơn kết quả thường gặp. Entropy là kỳ vọng của lượng thông tin tự thân:

```text
H(X) = E[-log₂ p_X(X)]
```

Trong mã hóa không mất dữ liệu theo mã tiền tố, entropy là cận dưới cho độ dài mã trung bình; các mã tốt có thể tiến gần cận này khi mã hóa khối đủ dài.

Khi mã hóa `X` sau khi đã biết `Y`, lượng bit trung bình cần thêm có thể được liên hệ với `H(X|Y)`. Đây là cơ sở của nén có thông tin phụ, ví dụ nén dữ liệu dựa trên một khung hình trước hoặc dựa trên trạng thái đã biết.

Entropy không trực tiếp cho biết độ dài của mọi mã cụ thể. Cận mã hóa còn phụ thuộc yêu cầu giải mã, cấu trúc mã và việc mã hóa một ký hiệu hay khối ký hiệu.

## 14. Ứng dụng trong khoa học máy tính

**Nén dữ liệu:** entropy của nguồn ước lượng giới hạn dưới cho số bit trung bình cần để biểu diễn dữ liệu không mất thông tin. Entropy có điều kiện giúp mô hình hóa phần thông tin mới sau khi đã biết dữ liệu trước đó.

**Truyền thông có nhiễu:** entropy chung và entropy có điều kiện mô tả quan hệ giữa bit gửi và bit nhận. Nếu bit nhận gần như xác định khi biết bit gửi, `H(Y|X)` nhỏ; nếu nhiễu lớn, phần bất định còn lại cao hơn.

**Học máy:** entropy đo độ không thuần nhất của nhãn trong một tập dữ liệu. Khi chia nút trong cây quyết định theo thuộc tính `Y`, mức giảm entropy có thể được dùng làm tiêu chí chọn phép chia.

**Phân tích thuật toán:** quy tắc chuỗi cho phép phân rã lượng thông tin trong các bước hoặc thành phần đầu vào. Nó cũng giúp lập luận về số bit cần để mô tả trạng thái và kết quả.

**Bảo mật:** entropy có thể mô tả độ bất định của khóa hoặc bí mật, nhưng entropy Shannon trung bình không thay thế mọi khái niệm bảo mật. Với bí mật cần đo khả năng đoán trong trường hợp xấu, min-entropy có thể phù hợp hơn.

## 15. Ví dụ: độ lợi thông tin trong cây quyết định

Giả sử nhãn `X` là `lỗi` hoặc `không lỗi`, với xác suất bằng nhau. Khi đó:

```text
H(X)=1 bit
```

Một thuộc tính `Y` chia dữ liệu thành hai nhóm. Nếu sau khi biết `Y`, xác suất lỗi trong mỗi nhóm là `0.1` hoặc `0.9` và hai nhóm có xác suất bằng nhau, entropy có điều kiện là:

```text
H(X|Y)=H_b(0.1)≈0.469 bit
```

Độ lợi thông tin (information gain) là:

```text
IG(X;Y)=H(X)-H(X|Y)
        ≈ 1-0.469
        = 0.531 bit
```

Thuộc tính `Y` giúp giảm khoảng `0.531` bit bất định trung bình về nhãn. Nếu `Y` độc lập với `X`, độ lợi thông tin bằng `0`.

## 16. Phân biệt entropy chung, có điều kiện và thông tin tương hỗ

| Đại lượng | Công thức | Ý nghĩa |
|---|---|---|
| Entropy | `H(X)` | Bất định trung bình của `X` |
| Entropy chung | `H(X,Y)` | Bất định của cả cặp |
| Entropy có điều kiện | `H(X|Y)` | Bất định còn lại về `X` khi biết `Y` |
| Thông tin tương hỗ | `I(X;Y)=H(X)-H(X|Y)` | Mức giảm entropy của `X` nhờ biết `Y` |

Không nhầm `H(X,Y)` với `H(X|Y)`: entropy chung mô tả toàn bộ cặp, còn entropy có điều kiện chỉ mô tả phần chưa biết của `X` sau khi có `Y`.

## 17. Những lỗi thường gặp

1. **Nhầm entropy với xác suất:** entropy là tổng có trọng số của log xác suất, không phải xác suất của một biến cố.
2. **Quên quy ước `0 log 0=0`:** các giá trị có xác suất bằng `0` không đóng góp vào tổng.
3. **Dùng sai cơ số logarit:** log cơ số `2` cho đơn vị bit; log tự nhiên cho nat.
4. **Nhầm phân phối chung với tích phân phối biên:** `p(x,y)=p_X(x)p_Y(y)` chỉ khi hai biến độc lập.
5. **Coi entropy chung luôn bằng tổng entropy biên:** chỉ đúng khi hai biến độc lập.
6. **Cho rằng entropy có điều kiện đối xứng:** nói chung `H(X|Y)` khác `H(Y|X)`.
7. **Cho rằng biết một giá trị cụ thể luôn làm entropy giảm:** bất đẳng thức đúng cho entropy có điều kiện trung bình.
8. **Nhầm `H(X|Y)` với `H(X,Y)`:** một đại lượng là phần bất định còn lại, đại lượng kia là bất định của cả cặp.
9. **Quên trọng số trong entropy có điều kiện:** phải lấy trung bình theo `P(Y=y)`.
10. **Áp dụng quy tắc chuỗi nhưng bỏ điều kiện:** các số hạng sau phải điều kiện hóa theo toàn bộ biến đã xuất hiện trước đó.
11. **Cho rằng entropy bằng `log₂ m` với mọi phân phối:** cận trên đạt được khi phân phối đều trên `m` giá trị.
12. **Dùng entropy Shannon như thước đo duy nhất cho bảo mật:** một số bài toán cần min-entropy hoặc tiêu chí khác.
13. **Nhầm entropy rời rạc với entropy vi phân:** entropy vi phân của biến liên tục có tính chất khác và có thể âm.

## 18. Quy trình tính entropy từ bảng phân phối

1. Viết bảng phân phối chung `p_{X,Y}(x,y)` và kiểm tra tổng bằng `1`.
2. Cộng theo hàng/cột để tính phân phối biên `p_X(x)` và `p_Y(y)`.
3. Tính `H(X)` và `H(Y)` từ các phân phối biên.
4. Tính `H(X,Y)` bằng tổng trên các ô có xác suất dương.
5. Tính `P(X=x|Y=y)=p(x,y)/p_Y(y)` cho từng `y` có xác suất dương.
6. Tính `H(X|Y=y)` trong từng trường hợp.
7. Lấy trung bình `H(X|Y)=Σ_y p_Y(y)H(X|Y=y)`.
8. Kiểm tra quy tắc chuỗi `H(X,Y)=H(Y)+H(X|Y)`.
9. Nếu cần đo lượng thông tin `Y` cung cấp về `X`, tính `I(X;Y)=H(X)-H(X|Y)`.
10. Kiểm tra các cận: entropy không âm, `H(X|Y)≤H(X)` và `H(X,Y)≥H(X)`.

## 19. Tự kiểm tra

1. Entropy Shannon của biến rời rạc được định nghĩa thế nào? `H(X)=-Σ_x p(x)log₂p(x)`.
2. Đơn vị của entropy khi dùng log cơ số `2` là gì? Bit.
3. Khi nào entropy bằng `0`? Khi biến là hằng số gần như chắc chắn.
4. Khi nào entropy đạt `log₂m` nếu support có `m` giá trị? Khi phân phối đều trên các giá trị đó.
5. Entropy chung `H(X,Y)` đo điều gì? Bất định trung bình của cặp biến.
6. Entropy có điều kiện `H(X|Y)` đo điều gì? Bất định còn lại về `X` sau khi biết `Y`.
7. Quy tắc chuỗi cho hai biến là gì? `H(X,Y)=H(Y)+H(X|Y)`.
8. Quy tắc chuỗi cho ba biến là gì? `H(X,Y,Z)=H(X)+H(Y|X)+H(Z|X,Y)`.
9. Nếu `X` và `Y` độc lập, entropy chung bằng gì? `H(X,Y)=H(X)+H(Y)`.
10. Có phải `H(X|Y)=H(Y|X)` không? Không, nói chung hai đại lượng khác nhau.
11. Thông tin tương hỗ được tính thế nào? `I(X;Y)=H(X)-H(X|Y)`.
12. Vì sao `H(X|Y)≤H(X)`? Vì thông tin về `Y` không làm tăng entropy trung bình; hiệu là thông tin tương hỗ không âm.
13. Khi biết `Y`, entropy của `X` có thể tăng trong một trường hợp cụ thể không? Có; bất đẳng thức chỉ áp dụng cho trung bình qua mọi giá trị `Y`.
14. Trong cây quyết định, độ lợi thông tin biểu diễn điều gì? Mức giảm entropy trung bình của nhãn sau khi chia theo thuộc tính.

Entropy chung mô tả bất định của nhiều biến cùng lúc; entropy có điều kiện mô tả phần bất định còn lại khi đã biết một số biến. Quy tắc chuỗi ghép hai khái niệm này thành cách phân rã tuần tự, cho phép tính entropy của một bộ biến bằng entropy của biến đầu tiên cộng các entropy có điều kiện tiếp theo. Khi làm bài, hãy bắt đầu từ phân phối chung, tính các phân phối biên và có điều kiện, rồi dùng quy tắc chuỗi để kiểm tra kết quả.
