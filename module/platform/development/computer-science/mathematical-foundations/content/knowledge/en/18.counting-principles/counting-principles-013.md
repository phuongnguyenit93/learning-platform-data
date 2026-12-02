# Phân biệt đếm thiếu, đếm trùng và chia theo đối xứng không hợp lệ

Một công thức đếm có thể trông hợp lý, cho ra số nguyên và vẫn sai. Ba nguyên nhân thường gặp là bỏ sót một phần không gian cần đếm, tạo cùng một đối tượng nhiều lần, hoặc chia cho một số phép đối xứng mà chưa chứng minh mỗi đối tượng bị lặp đúng số lần đó.

Trong chương **Nguyên lý đếm**, bài này rèn cách kiểm tra một lời giải bằng tập hợp, ánh xạ và quan hệ tương đương. Những công cụ đó giúp xác định chính xác một thuật toán đang liệt kê gì, mỗi kết quả được tạo bao nhiêu lần, và khi nào phép cộng, phép nhân hoặc phép chia có cơ sở toán học.

## 1. Bắt đầu từ tập kết quả cần đếm

Ký hiệu \(\Omega\) là tập hữu hạn các kết quả hợp lệ cần đếm. Trước khi viết công thức, cần trả lời:

- Một phần tử của \(\Omega\) gồm những thông tin nào?
- Thứ tự có làm hai kết quả khác nhau không?
- Các đối tượng có nhãn hay chỉ được phân biệt theo giá trị?
- Có được lặp phần tử không?
- Hai biểu diễn nào được xem là cùng một kết quả?

Ví dụ, “chọn hai phần tử từ \(n\) phần tử” chưa đủ rõ để xác định công thức:

| Cách hiểu | Ví dụ với hai giá trị \(a,b\) | Số kết quả |
|---|---|---:|
| Có thứ tự, không lặp | \((a,b)\ne(b,a)\), cấm \((a,a)\) | \(n(n-1)\) |
| Không thứ tự, không lặp | \(\{a,b\}=\{b,a\}\) | \(\binom n2\) |
| Có thứ tự, được lặp | Cho phép \((a,a)\) | \(n^2\) |
| Không thứ tự, được lặp | Cho phép hai bản sao của \(a\) | \(\binom{n+1}{2}\) |

Trong dòng cuối, đối tượng là một đa tập có hai phần tử, nên hai bản sao của \(a\) được giữ lại về số lượng. Đó không phải tập hợp thông thường \(\{a,a\}=\{a\}\).

Nếu mô hình ban đầu chưa rõ, việc sửa phép tính ở cuối không giải quyết được vấn đề.

## 2. Mô hình hóa một cách đếm bằng ánh xạ

Giả sử cách đếm tạo ra một tập các bản ghi hoặc lựa chọn trung gian \(D\). Mỗi bản ghi tương ứng với một kết quả cuối qua ánh xạ:

\[
f:D\to\Omega.
\]

Ví dụ, để đếm cặp không thứ tự \(\{a,b\}\), ta có thể tạo các cặp có thứ tự \((a,b)\), rồi dùng \(f\) để quên thứ tự.

Với mỗi kết quả \(\omega\in\Omega\), đặt:

\[
m(\omega)=|f^{-1}(\{\omega\})|.
\]

\(m(\omega)\) là số lần cách đếm tạo ra kết quả \(\omega\). Khi đó:

\[
|D|=\sum_{\omega\in\Omega}m(\omega).
\]

Một phép đếm trực tiếp chính xác, trong đó mỗi bản ghi đại diện cho một kết quả, phải thỏa mãn:

\[
\boxed{m(\omega)=1\quad\text{với mọi }\omega\in\Omega.}
\]

Điều này gồm hai yêu cầu độc lập:

1. Mọi kết quả hợp lệ đều được tạo: \(f\) là toàn ánh.
2. Không kết quả nào được tạo quá một lần: \(f\) là đơn ánh.

Khi cả hai đúng, \(f\) là song ánh và \(|D|=|\Omega|\).

Nếu cách sinh còn tạo ra những kết quả không hợp lệ, ta chưa có ánh xạ vào đúng \(\Omega\). Cần sửa hoặc lọc kết quả trước khi dùng mô hình trên. Đếm thừa vì tạo đối tượng không hợp lệ khác với đếm trùng một đối tượng hợp lệ.

## 3. Đếm thiếu: có kết quả hợp lệ không được tạo

Đếm thiếu xảy ra khi tồn tại \(\omega\in\Omega\) với:

\[
m(\omega)=0.
\]

Một trường hợp điển hình là chia thiếu trường hợp. Gọi \(C_1,\ldots,C_t\) là các lớp mà lời giải đang xét. Nếu:

\[
\bigcup_{i=1}^{t}C_i\subsetneq\Omega,
\]

thì vẫn còn kết quả nằm ngoài mọi lớp.

### 3.1. Ví dụ: bỏ trường hợp không sử dụng phần tử đặc biệt

Cho một tập có \(n\ge2\) phần tử và một phần tử được đánh dấu \(x\). Cần đếm mọi tập con có hai phần tử.

Nếu chỉ chọn \(x\) rồi chọn thêm một phần tử, ta được \(n-1\) kết quả. Cách làm này chỉ đếm những tập con **có chứa \(x\)** và bỏ sót mọi tập con không chứa \(x\).

Phân hoạch đúng là:

- Có chứa \(x\): \(n-1\) kết quả.
- Không chứa \(x\): \(\binom{n-1}{2}\) kết quả.

Do đó:

\[
\binom n2=(n-1)+\binom{n-1}{2}.
\]

Hai lớp không giao nhau và bao phủ tất cả kết quả.

### 3.2. Ví dụ: bỏ các chuỗi bắt đầu bằng 0

Có \(10^4\) chuỗi độ dài 4 trên bảng chữ số \(\{0,1,\ldots,9\}\), vì mỗi vị trí có 10 lựa chọn.

Nếu đang đếm **chuỗi**, chuỗi `0047` là hợp lệ và khác `0470`. Dùng công thức \(9\cdot10^3\) sẽ bỏ mọi chuỗi bắt đầu bằng 0.

Ngược lại, nếu đề bài yêu cầu **số tự nhiên có đúng bốn chữ số trong hệ thập phân**, chữ số đầu không được bằng 0 và công thức \(9\cdot10^3\) mới phù hợp.

Cùng một công thức có thể đúng ở bài này và đếm thiếu ở bài khác vì tập \(\Omega\) khác nhau.

### 3.3. Cách phát hiện

Để kiểm tra tính bao phủ, hãy lấy một kết quả hợp lệ bất kỳ và hỏi: “Nó được tạo ở trường hợp nào, bởi lựa chọn trung gian nào?”

Nếu không chỉ ra được, đó là dấu hiệu lời giải có thể bỏ sót. Một chứng minh đầy đủ nên chỉ ra điều này với **mọi** kết quả, thay vì chỉ thử vài ví dụ thuận lợi.

## 4. Đếm trùng: cùng một kết quả được tạo nhiều lần

Đếm trùng xảy ra khi tồn tại \(\omega\in\Omega\) với:

\[
m(\omega)>1.
\]

Khi cộng số lượng các lớp, nguyên nhân thường là các lớp giao nhau.

Với hai tập hữu hạn:

\[
|A\cup B|=|A|+|B|-|A\cap B|.
\]

Trong tổng \(|A|+|B|\), một phần tử thuộc \(A\cap B\) được tính hai lần. Trừ \(|A\cap B|\) đưa số lần tính của nó về một.

### 4.1. Ví dụ: số nguyên chia hết cho 2 hoặc 3

Trong các số từ 1 đến 30:

- Có 15 số chia hết cho 2.
- Có 10 số chia hết cho 3.
- Có 5 số chia hết cho cả 2 và 3, tức chia hết cho 6.

Vậy số lượng cần tìm là:

\[
15+10-5=20.
\]

Kết quả 25 là đếm trùng các số \(6,12,18,24,30\).

### 4.2. Ví dụ: chọn vị trí của một chữ số 0

Đếm các chuỗi độ dài 4 trên bảng chữ số 0 đến 9 có **ít nhất một** chữ số 0. Cho phép chữ số đầu bằng 0.

Một cách đếm sai là:

1. Chọn một vị trí để đặt 0: có 4 cách.
2. Điền tùy ý ba vị trí còn lại: có \(10^3\) cách.
3. Kết luận có \(4\cdot10^3=4000\) chuỗi.

Vấn đề là một chuỗi có \(r\) chữ số 0 sẽ được tạo đúng \(r\) lần: mỗi lần chọn một trong \(r\) vị trí 0 làm vị trí đã đánh dấu.

| Chuỗi | Số vị trí có 0 | Số lần được tính |
|---|---:|---:|
| `0123` | 1 | 1 |
| `0012` | 2 | 2 |
| `0007` | 3 | 3 |
| `0000` | 4 | 4 |

Số lần lặp không đồng đều, nên không thể sửa bằng cách chia 4000 cho một “hệ số lặp” được đoán từ một chuỗi cụ thể.

Cách dùng phần bù:

\[
10^4-9^4=10000-6561=3439.
\]

Ta lấy mọi chuỗi rồi bỏ những chuỗi không có chữ số 0. Hai lớp “có ít nhất một 0” và “không có 0” tạo thành một phân hoạch của toàn bộ không gian.

### 4.3. Sửa bằng cách chọn đại diện duy nhất

Cũng có thể phân loại theo **vị trí của chữ số 0 đầu tiên**.

Nếu chữ số 0 đầu tiên ở vị trí \(j\), với \(1\le j\le4\):

- \(j-1\) vị trí trước đó phải khác 0: \(9^{j-1}\) cách.
- Vị trí \(j\) cố định là 0.
- Các vị trí sau được điền tùy ý: \(10^{4-j}\) cách.

Số chuỗi là:

\[
\sum_{j=1}^{4}9^{j-1}10^{4-j}
=1000+900+810+729
=3439.
\]

Mỗi chuỗi có ít nhất một chữ số 0 có đúng một vị trí 0 đầu tiên. Vì vậy, cách chia trường hợp vừa bao phủ đầy đủ vừa không giao nhau.

## 5. Đếm thiếu và đếm trùng có thể cùng tồn tại

Hai lỗi không loại trừ nhau. Có thể vừa bỏ sót một số kết quả, vừa tạo lặp các kết quả khác.

Ví dụ, tập cần đếm là:

\[
\Omega=\{a,b,c\}.
\]

Một quy trình sinh ba bản ghi với kết quả lần lượt là:

\[
a,a,b.
\]

Khi đó:

\[
m(a)=2,\qquad m(b)=1,\qquad m(c)=0.
\]

Số bản ghi vẫn bằng 3, đúng bằng \(|\Omega|\), nhưng cách đếm chưa phải một phép liệt kê chính xác. Một lần đếm trùng đã bù số học cho một kết quả bị bỏ sót.

Điều này có ý nghĩa trong kiểm thử thuật toán: chỉ so sánh **tổng số lượng** trên một trường hợp chưa đủ chứng minh bộ sinh kết quả đúng. Cần kiểm tra cả tập kết quả được sinh và số lần xuất hiện của từng kết quả, hoặc chứng minh tính toàn ánh và đơn ánh.

## 6. Khi nào được phép chia để loại đếm trùng?

Phép chia có cơ sở khi đã chứng minh **mọi kết quả hợp lệ được tạo cùng một số lần**.

Nếu tồn tại số nguyên dương \(k\) sao cho:

\[
m(\omega)=k\quad\text{với mọi }\omega\in\Omega,
\]

thì:

\[
|D|=\sum_{\omega\in\Omega}k=k|\Omega|,
\]

suy ra:

\[
\boxed{|\Omega|=\frac{|D|}{k}.}
\]

Đây là nguyên lý đếm theo số tiền ảnh bằng nhau. Ba điểm phải kiểm tra là:

1. Mỗi bản ghi trung gian cho một kết quả hợp lệ.
2. Mọi kết quả hợp lệ đều có bản ghi đại diện.
3. Mỗi kết quả có **đúng cùng một số** \(k\) bản ghi đại diện.

Việc thương \(|D|/k\) là số nguyên không thay thế được ba yêu cầu này.

### 6.1. Chia hợp lệ: cặp không thứ tự, không lặp

Từ \(n\) phần tử phân biệt, đếm các cặp có thứ tự \((a,b)\) với \(a\ne b\). Có:

\[
n(n-1)
\]

cặp.

Mỗi tập con hai phần tử \(\{a,b\}\) có đúng hai biểu diễn:

\[
(a,b),\qquad(b,a).
\]

Vì \(a\ne b\), hai biểu diễn này khác nhau. Do đó:

\[
\binom n2=\frac{n(n-1)}2.
\]

### 6.2. Chia không hợp lệ: cặp được lặp

Nếu bắt đầu bằng mọi cặp có thứ tự, kể cả \((a,a)\), có \(n^2\) bản ghi.

Khi quên thứ tự:

- Kết quả gồm hai giá trị khác nhau có 2 biểu diễn.
- Kết quả gồm hai bản sao cùng một giá trị chỉ có 1 biểu diễn.

Vì vậy, không được lấy \(n^2/2\).

Phân loại theo hai trường hợp:

\[
\text{số đa tập hai phần tử}
=\binom n2+n
=\frac{n(n+1)}2.
\]

Ví dụ với \(n=3\), các kết quả là:

\[
\{a,a\},\{b,b\},\{c,c\},\{a,b\},\{a,c\},\{b,c\}.
\]

Có 6 kết quả, trong khi \(3^2/2=4{,}5\). Việc xuất hiện số không nguyên là dấu hiệu lỗi rõ ràng trong ví dụ này; tuy nhiên, một phép chia sai vẫn có thể cho số nguyên ở ví dụ khác.

### 6.3. Chia hợp lệ: hoán vị các chữ có lặp

Có bao nhiêu chuỗi khác nhau tạo từ bốn chữ `A`, `A`, `B`, `C`?

Tạm gắn nhãn hai chữ `A` thành \(A_1,A_2\). Có \(4!\) hoán vị của bốn đối tượng phân biệt.

Khi bỏ nhãn phụ, mỗi chuỗi kết quả có đúng \(2!\) tiền ảnh: hai nhãn \(A_1,A_2\) có thể đổi chỗ trong hai vị trí chứa chữ `A`.

Vậy số chuỗi là:

\[
\frac{4!}{2!}=12.
\]

Tổng quát, với \(n\) vị trí và các nhóm ký hiệu giống nhau có số lượng \(n_1,\ldots,n_t\), thỏa \(n_1+\cdots+n_t=n\), số chuỗi phân biệt là:

\[
\frac{n!}{n_1!n_2!\cdots n_t!}.
\]

Mẫu số đúng vì mỗi chuỗi có chính xác \(n_1!n_2!\cdots n_t!\) cách gắn các nhãn phụ, không phụ thuộc chuỗi cụ thể.

## 7. Chia theo đối xứng: vì sao cần kiểm tra kích thước lớp?

Đôi khi nhiều biểu diễn được xem là cùng một cấu hình vì có thể biến đổi qua lại bằng phép quay, phép phản xạ hoặc đổi nhãn.

Khi đó, ta đang đếm các **lớp tương đương**. Tập các biểu diễn có dạng:

\[
D=O_1\mathbin{\dot\cup}O_2\mathbin{\dot\cup}\cdots\mathbin{\dot\cup}O_t,
\]

trong đó mỗi \(O_i\) là một lớp, ký hiệu \(\dot\cup\) nhấn mạnh các lớp đôi một không giao nhau. Số cấu hình cần đếm là \(t\), còn:

\[
|D|=|O_1|+|O_2|+\cdots+|O_t|.
\]

Chỉ khi mọi lớp đều có cùng kích thước \(k\) mới có thể suy ra \(t=|D|/k\).

**Số phép biến đổi không mặc nhiên bằng số biểu diễn khác nhau mà chúng tạo ra.** Một số phép biến đổi có thể giữ nguyên cấu hình, hoặc những phép biến đổi khác nhau có thể tạo cùng một biểu diễn.

### 7.1. Trường hợp quay mà phép chia hợp lệ

Xếp \(n\ge1\) người phân biệt quanh một bàn tròn. Hai cách xếp được coi là như nhau nếu chỉ khác nhau bởi phép quay; phép phản xạ chưa được đồng nhất.

Nếu đánh số \(n\) chỗ ngồi, có \(n!\) cách xếp.

Vì mọi người phân biệt, một cách xếp không thể giữ nguyên sau khi dịch vòng một số chỗ khác 0 modulo \(n\). Mỗi cấu hình bàn tròn tương ứng với đúng \(n\) cách xếp trên các chỗ được đánh số.

Vậy số cách xếp quanh bàn là:

\[
\frac{n!}{n}=(n-1)!.
\]

Một cách nhìn tương đương: cố định một người làm mốc, rồi xếp \(n-1\) người còn lại theo chiều kim đồng hồ.

Lập luận dựa vào việc các đối tượng phân biệt và quy ước đồng nhất chỉ theo phép quay. Nếu thay đổi một trong hai điều kiện, phải kiểm tra lại số biểu diễn của mỗi cấu hình.

### 7.2. Trường hợp quay mà phép chia sai

Xét 4 vị trí trên một vòng tròn, mỗi vị trí mang bit 0 hoặc 1. Hai cấu hình được coi là giống nhau nếu có thể quay vòng để trùng nhau.

Trên 4 vị trí có đánh số, có:

\[
2^4=16
\]

chuỗi. Có 4 phép quay, nhưng kết luận \(16/4=4\) cấu hình là sai.

Liệt kê các lớp quay:

| Đại diện | Các chuỗi trong lớp quay | Kích thước lớp |
|---|---|---:|
| `0000` | `0000` | 1 |
| `1111` | `1111` | 1 |
| `0001` | `0001`, `0010`, `0100`, `1000` | 4 |
| `0111` | `0111`, `1110`, `1101`, `1011` | 4 |
| `0011` | `0011`, `0110`, `1100`, `1001` | 4 |
| `0101` | `0101`, `1010` | 2 |

Các kích thước là \(1,1,4,4,4,2\), cộng lại bằng 16. Có **6** lớp, không phải 4.

Chuỗi `0000` giữ nguyên dưới mọi phép quay. Chuỗi `0101` giữ nguyên khi quay 2 bước. Chuỗi `0001` chỉ giữ nguyên với phép quay 0 bước. Các mức đối xứng khác nhau làm cho kích thước lớp khác nhau.

### 7.3. Ngôn ngữ nhóm và điều kiện tác động tự do

Nếu một nhóm hữu hạn \(G\) gồm các phép đối xứng tác động lên \(D\), lớp tương đương của một biểu diễn gọi là **quỹ đạo** của nó.

Với \(x\in D\), đặt:

\[
\operatorname{Stab}(x)=\{g\in G:g\cdot x=x\}.
\]

Đây là tập các phép đối xứng giữ nguyên \(x\), gọi là nhóm ổn định của \(x\). Quan hệ quỹ đạo–ổn định cho biết:

\[
|\operatorname{Orb}(x)|=
\frac{|G|}{|\operatorname{Stab}(x)|}.
\]

Vì vậy, chia tổng số biểu diễn cho \(|G|\) là hợp lệ khi mọi biểu diễn chỉ được giữ nguyên bởi phép đồng nhất. Trường hợp này gọi là **tác động tự do**, và mọi quỹ đạo có kích thước \(|G|\).

Khi tồn tại cấu hình có đối xứng riêng, cần phân loại các quỹ đạo hoặc dùng một công cụ đếm phù hợp. Với nhóm hữu hạn, bổ đề Burnside cho công thức:

\[
\text{số quỹ đạo}
=\frac{1}{|G|}\sum_{g\in G}|\operatorname{Fix}(g)|,
\]

trong đó \(\operatorname{Fix}(g)=\{x\in D:g\cdot x=x\}\).

Trong ví dụ 4 bit, các phép quay 0, 1, 2, 3 bước lần lượt giữ nguyên 16, 2, 4, 2 chuỗi. Do đó:

\[
\frac{16+2+4+2}{4}=6.
\]

Đây là trung bình của số cấu hình được từng phép quay giữ nguyên. Nó không phải thao tác lấy 16 rồi chia cho 4 mà bỏ qua đối xứng riêng.

## 8. Ba cách sửa một lời giải đếm sai

### 8.1. Dùng một phân hoạch thực sự

Tìm các lớp \(C_1,\ldots,C_t\) thỏa đồng thời:

\[
\bigcup_i C_i=\Omega,
\qquad
C_i\cap C_j=\varnothing\quad(i\ne j).
\]

Khi đó:

\[
|\Omega|=\sum_i|C_i|.
\]

“Vị trí 0 đầu tiên” là một phân hoạch; “vị trí được chọn để đặt 0” chưa tạo ra phân hoạch nếu cho phép các vị trí khác cũng bằng 0.

### 8.2. Chọn một đại diện chuẩn

Thay vì sinh mọi biểu diễn rồi chia, quy định một biểu diễn duy nhất cho mỗi kết quả.

Ví dụ, với cặp chỉ số không thứ tự và không lặp, luôn viết \(i<j\):

```java
for (int i = 0; i < n; i++) {
    for (int j = i + 1; j < n; j++) {
        processPair(i, j);
    }
}
```

Mỗi cặp chỉ số khác nhau có đúng một cách sắp tăng dần, nên vòng lặp không bỏ sót và không tạo cặp đảo thứ tự.

Cần chú ý đang đếm **cặp chỉ số** hay **cặp giá trị**. Nếu mảng có hai phần tử bằng nhau ở hai vị trí khác nhau, đoạn mã trên vẫn coi hai vị trí là phân biệt. Đếm cặp giá trị phân biệt có thể cần thêm bước xử lý trùng giá trị.

Đối với lớp quay của chuỗi, có thể chọn chuỗi nhỏ nhất theo thứ tự từ điển trong các bản quay làm đại diện chuẩn. Mỗi lớp có đúng một giá trị đại diện, dù có thể có nhiều phép quay cùng tạo ra giá trị đó.

### 8.3. Giữ bản ghi có lặp nhưng hiệu chỉnh có chứng minh

Nếu mỗi kết quả có đúng \(k\) bản ghi, chia cho \(k\).

Nếu các lớp giao nhau, dùng nguyên lý bù trừ khi đã xác định được giao của chúng.

Nếu số lần lặp khác nhau theo loại kết quả, có thể chia kết quả thành các loại có số lần lặp đồng đều rồi đếm từng loại. Không có quy tắc chung cho phép lấy một hệ số lặp tùy ý để chia toàn bộ.

## 9. Kiểm tra thuật toán sinh kết quả

Trong khoa học máy tính, một cách đếm thường đi kèm vòng lặp, đệ quy hoặc sinh tổ hợp. Có thể kiểm tra nó bằng bốn thuộc tính:

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| Tính hợp lệ | Mỗi kết quả sinh ra có thuộc \(\Omega\) không? |
| Tính đầy đủ | Mọi phần tử của \(\Omega\) có được sinh ra không? |
| Tính duy nhất | Mỗi phần tử được sinh đúng một lần hay nhiều lần? |
| Quy tắc đồng nhất | Chương trình dùng cùng định nghĩa “giống nhau” với đề bài không? |

Ví dụ, một thuật toán sinh cấu hình vòng tròn có thể sinh đủ 16 chuỗi 4 bit rồi đưa đại diện chuẩn vào một tập hợp. Tập hợp có 6 phần tử là bằng chứng tính toán cho trường hợp nhỏ đó. Để có lời giải tổng quát, vẫn cần chứng minh việc lấy đại diện chuẩn giữ nguyên và chỉ giữ nguyên các lớp tương đương cần đếm.

Khi dùng tập hợp để loại trùng trong chương trình, cách so sánh bằng nhau phải phản ánh đúng kết quả toán học. Hai mảng có cùng nội dung nhưng khác đối tượng trong bộ nhớ không nhất thiết được thư viện xem là bằng nhau nếu chưa có quy tắc so sánh nội dung phù hợp.

Việc loại trùng cũng có chi phí thời gian và bộ nhớ. Một công thức đếm đúng không tự bảo đảm cách liệt kê mọi biểu diễn rồi loại trùng là thuật toán hiệu quả.

## 10. Quy trình tự kiểm tra một công thức đếm

1. **Viết rõ \(\Omega\).** Xác định thứ tự, nhãn, lặp phần tử và điều kiện hợp lệ.
2. **Viết rõ các bản ghi trung gian \(D\).** Một phép nhân hoặc vòng lặp đang tạo những lựa chọn nào?
3. **Mô tả ánh xạ \(f:D\to\Omega\).** Bản ghi trở thành kết quả cuối như thế nào?
4. **Kiểm tra bao phủ.** Với một kết quả hợp lệ bất kỳ, hãy dựng ít nhất một tiền ảnh.
5. **Kiểm tra số lần xuất hiện.** Đếm \(m(\omega)\), nhất là ở các cấu hình đặc biệt.
6. **Giải thích từng phép chia.** Chứng minh số tiền ảnh đồng đều hoặc kích thước các lớp bằng nhau.
7. **Thử trường hợp nhỏ.** Dùng liệt kê để phát hiện lỗi ở biên, cấu hình lặp và cấu hình có nhiều đối xứng.

Các cấu hình đặc biệt thường hữu ích hơn ví dụ ngẫu nhiên khi tìm lỗi. Với chuỗi nhị phân quay vòng, nên thử `0000` và `0101`; với cặp được lặp, nên thử \((a,a)\); với chuỗi có ít nhất một 0, nên thử `0000`.

Kiểm tra trường hợp nhỏ giúp bác bỏ một công thức sai, nhưng một vài trường hợp đúng chưa thay thế được chứng minh.

## 11. Bài tập tự luyện có lời giải

### Bài 1. Cộng các lớp có giao

Trong 40 sinh viên, có 24 người học Java, 19 người học Python và 10 người học cả hai. Có bao nhiêu người học ít nhất một trong hai môn? Có bao nhiêu người không học môn nào trong hai môn?

**Lời giải:**

\[
|J\cup P|=24+19-10=33.
\]

Có \(40-33=7\) người không học môn nào trong hai môn. Cộng thành 43 đã tính hai lần 10 người học cả hai.

### Bài 2. Phép chia cho giai thừa

Từ 7 người phân biệt, chọn một nhóm 3 người, không phân vai. Một người đề xuất tính \(7\cdot6\cdot5\), rồi chia cho \(3!\). Phép chia có hợp lệ không?

**Lời giải:** có. Tích ban đầu đếm các bộ ba có thứ tự gồm ba người khác nhau. Mỗi nhóm 3 người có đúng \(3!\) cách sắp thứ tự, nên số nhóm là:

\[
\frac{7\cdot6\cdot5}{3!}=35.
\]

Nếu ba vị trí là ba vai trò phân biệt như trưởng nhóm, thư ký và thành viên phụ trách kiểm thử, thứ tự mang ý nghĩa và không được chia cho \(3!\).

### Bài 3. Tìm hai lỗi đồng thời

Cần liệt kê các tập con hai phần tử của \(\{1,2,3\}\). Một quy trình tạo ra:

\[
\{1,2\},\quad\{2,1\},\quad\{1,3\}.
\]

Tổng số bản ghi bằng \(\binom32=3\). Quy trình đã đúng chưa?

**Lời giải:** chưa. Vì đang đếm tập con không thứ tự, hai bản ghi đầu cùng biểu diễn \(\{1,2\}\). Kết quả \(\{2,3\}\) lại bị bỏ sót. Tổng số đúng chỉ do hai lỗi bù nhau về số lượng.

### Bài 4. Đối xứng có điểm cố định

Có 8 chuỗi nhị phân độ dài 3. Nếu đồng nhất hai chuỗi khi chuỗi này là chuỗi kia đọc ngược, có được lấy \(8/2=4\) không?

**Lời giải:** không. Các chuỗi đối xứng khi đọc ngược có dạng \(aba\), nên có \(2^2=4\) chuỗi: `000`, `010`, `101`, `111`. Mỗi chuỗi này tạo một lớp kích thước 1.

Bốn chuỗi còn lại tạo hai lớp kích thước 2:

\[
\{001,100\},\qquad\{011,110\}.
\]

Tổng cộng có \(4+2=6\) lớp. Lỗi nằm ở giả định mọi lớp đều có hai biểu diễn.

### Bài 5. Sửa cách đếm chuỗi có ít nhất một ký hiệu đặc biệt

Đếm các chuỗi độ dài 3 trên bảng \(\{A,B,C\}\) có ít nhất một `A`. Cách “chọn vị trí của `A`, rồi điền hai vị trí còn lại tùy ý” cho \(3\cdot3^2=27\). Hãy sửa.

**Lời giải:** chuỗi có nhiều `A` bị đếm nhiều lần. Dùng phần bù:

\[
3^3-2^3=27-8=19.
\]

Hoặc phân loại theo vị trí `A` đầu tiên:

\[
3^2+2\cdot3+2^2=9+6+4=19.
\]

Hai cách đúng vì mỗi cách có một lập luận bao phủ và không đếm trùng rõ ràng.

## 12. Các ý cần ghi nhớ

- Đếm thiếu liên quan đến tính đầy đủ: có kết quả hợp lệ không được tạo.
- Đếm trùng liên quan đến tính duy nhất: một kết quả được tạo nhiều lần.
- Hai lỗi có thể cùng xuất hiện và thậm chí làm tổng số tình cờ đúng.
- Phép cộng trực tiếp cần các lớp không giao nhau; các lớp còn phải bao phủ toàn bộ tập cần đếm.
- Phép chia để loại trùng cần chứng minh mọi kết quả có cùng số bản ghi đại diện.
- Khi đếm theo đối xứng, số phép biến đổi chưa đủ để biết kích thước mỗi lớp. Hãy kiểm tra những cấu hình được phép biến đổi giữ nguyên.
- Một lời giải vững chắc giải thích được ba điều: mọi kết quả đều hợp lệ, mọi kết quả hợp lệ đều xuất hiện, và số lần xuất hiện được kiểm soát chính xác.