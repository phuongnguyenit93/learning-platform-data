# Trình bày lập luận cùng giới hạn áp dụng của kết luận

Một kết luận toán học hữu ích cần trả lời được ba câu hỏi: **đúng điều gì, vì sao đúng, và đúng trong những điều kiện nào?** Trong khoa học máy tính, thiếu câu hỏi thứ ba có thể biến một lập luận đúng thành một hướng dẫn sử dụng sai. Thuật toán tìm kiếm có thể đúng với dữ liệu đã sắp xếp nhưng trả lời sai khi tiền điều kiện đó bị bỏ qua; một nhận định về số phép toán có thể đúng trong mô hình truy cập mảng hằng số nhưng không mô tả đầy đủ thời gian trên mọi cấu trúc dữ liệu.

Bài học này hướng dẫn cách trình bày một lập luận có thể kiểm tra, đồng thời chỉ rõ phạm vi của kết luận. Các công cụ chính là mệnh đề, lượng từ, giả thiết, quan hệ suy ra, chứng minh, phản ví dụ và mô hình chi phí. Mục tiêu là giúp người đọc phân biệt được điều đã chứng minh với điều chỉ mới quan sát hoặc dự đoán.

## 1. Kết luận cần có miền và lượng từ

Câu “thuật toán này luôn đúng” chưa đủ rõ. “Luôn” đối với tập đầu vào nào? “Đúng” có nghĩa là trả lời đúng, dừng, hay đồng thời cả hai?

Một phát biểu có thể kiểm tra thường có dạng:

\[
\forall x\in D,\quad P(x)\Rightarrow Q(x).
\]

Trong đó:

- \(D\) là miền đối tượng đang xét: số nguyên, đồ thị hữu hạn, mảng, chuỗi hoặc một cấu trúc đã định nghĩa.
- \(P(x)\) là các giả thiết hoặc tiền điều kiện.
- \(Q(x)\) là kết luận được bảo đảm khi các giả thiết đúng.

Ví dụ:

> Với mọi số nguyên \(n\ge 0\), tổng các số nguyên từ \(1\) đến \(n\), trong đó tổng rỗng khi \(n=0\) bằng \(0\), là \(n(n+1)/2\).

Phát biểu này xác định được miền, trường hợp biên và ý nghĩa của tổng. Công thức bên phải có thể được tính cho nhiều số thực, nhưng điều đó không tự mở rộng định nghĩa “tổng các số nguyên từ 1 đến n” sang mọi số thực.

Với thuật toán, có thể viết:

> Với mọi mảng hữu hạn \(A\) gồm các số nguyên được sắp không giảm và mọi số nguyên \(t\), thủ tục tìm kiếm nhị phân dừng và trả về `true` khi và chỉ khi \(t\) xuất hiện trong \(A\).

Ở đây, “hữu hạn”, “số nguyên”, “sắp không giảm”, “dừng” và “khi và chỉ khi” đều đóng góp vào ý nghĩa chính xác của kết luận.

### Lượng từ không thể đổi chỗ tùy ý

Hai phát biểu sau khác nhau:

\[
\forall x\in D,\ \exists y\in E:\ R(x,y)
\]

và

\[
\exists y\in E,\ \forall x\in D:\ R(x,y).
\]

Chẳng hạn, với \(D=E=\mathbb Z\) và \(R(x,y)\) là \(y>x\), phát biểu thứ nhất đúng: chọn \(y=x+1\). Phát biểu thứ hai sai: không có một số nguyên duy nhất lớn hơn mọi số nguyên.

Khi viết “mỗi đầu vào có một giới hạn”, cần cho biết giới hạn được phép phụ thuộc vào đầu vào hay phải là một giới hạn chung. Sai lệch này đặc biệt dễ xuất hiện khi bàn về tính dừng, bộ nhớ và độ phức tạp.

## 2. Tách giả thiết, lập luận và kết luận

Một bản trình bày tốt không bắt người đọc tự suy ra đâu là điều được giả định và đâu là điều đã được chứng minh. Có thể tổ chức theo khuôn sau:

1. **Phát biểu:** ghi chính xác điều muốn chứng minh.
2. **Định nghĩa và giả thiết:** nêu miền, ký hiệu, tiền điều kiện và mô hình.
3. **Lập luận:** chỉ ra từng bước suy ra từ điều gì.
4. **Kết luận:** quay lại đúng phát biểu ban đầu.
5. **Giới hạn áp dụng:** chỉ ra điều kiện thiết yếu và những câu hỏi chưa được giải quyết.

Ví dụ ngắn:

**Phát biểu.** Nếu \(n\) là số nguyên chẵn thì \(n^2\) chẵn.

**Giả thiết và định nghĩa.** Vì \(n\) chẵn, tồn tại \(k\in\mathbb Z\) sao cho \(n=2k\).

**Lập luận.** Khi đó \(n^2=(2k)^2=4k^2=2(2k^2)\). Do \(2k^2\in\mathbb Z\), \(n^2\) có dạng hai lần một số nguyên.

**Kết luận.** Theo định nghĩa số chẵn, \(n^2\) chẵn.

**Phạm vi.** Lập luận đang dùng tính chẵn lẻ trên số nguyên. Nó không sử dụng hay xác lập khái niệm “số thực chẵn”. Chiều đảo của mệnh đề chưa được chứng minh trong đoạn này, dù có thể chứng minh bằng một lập luận khác.

Phần giới hạn không cần dài hơn chứng minh. Nó cần đủ chính xác để người đọc không dùng kết luận vượt khỏi điều vừa thiết lập.

## 3. Phân biệt tính hợp lệ với sự đúng đắn của giả thiết

Một suy luận có thể đúng về hình thức nhưng chưa cho kết luận đúng về một hệ thống thực tế, bởi giả thiết của nó có thể không được đáp ứng.

Xét:

\[
P\Rightarrow Q,\qquad P,\qquad \therefore Q.
\]

Đây là quy tắc suy luận hợp lệ. Để dùng nó cho một chương trình cụ thể, vẫn phải xác nhận cả mệnh đề điều kiện và giả thiết \(P\) đối với chương trình đó.

Ví dụ:

- Nếu mảng đã sắp không giảm, thủ tục tìm kiếm nhị phân bên dưới bảo đảm tìm đúng sự có mặt của phần tử.
- Mảng đang xét đã sắp không giảm.
- Vì vậy, có thể áp dụng bảo đảm tìm kiếm cho mảng này.

Nếu dòng thứ hai chỉ là một phỏng đoán, lập luận áp dụng vào dữ liệu hiện tại còn thiếu bằng chứng. Một kiểm tra dữ liệu đầu vào hoặc một bảo đảm từ công đoạn tạo dữ liệu có thể cung cấp bằng chứng đó.

Cần phân biệt các lỗi sau:

| Lỗi | Dạng lập luận hoặc ví dụ | Vấn đề |
|---|---|---|
| Khẳng định hậu quả | \(P\Rightarrow Q\), biết \(Q\), suy ra \(P\) | \(Q\) có thể đúng vì lý do khác |
| Phủ định tiền đề | \(P\Rightarrow Q\), biết \(\neg P\), suy ra \(\neg Q\) | Ngoài giả thiết, kết luận vẫn có thể đúng |
| Đổi miền | Chứng minh trên số nguyên rồi áp dụng nguyên văn cho số thực | Định nghĩa hoặc bước suy luận có thể không còn dùng được |
| Đổi lượng từ | Có lựa chọn riêng cho từng đầu vào rồi khẳng định một lựa chọn chung | Hai phát biểu có sức mạnh khác nhau |
| Bỏ giả thiết | Dùng bảo đảm của thuật toán sau khi bỏ tiền điều kiện | Định lý ban đầu không bảo đảm trường hợp mới |

Điều kiện đủ không nhất thiết là điều kiện cần. Nếu “dữ liệu được sắp xếp” là tiền điều kiện đủ cho một bảo đảm tìm kiếm, điều đó không có nghĩa thuật toán phải thất bại trên mọi mảng chưa sắp xếp.

## 4. Chọn hình thức chứng minh phù hợp và trình bày cầu nối

Một lập luận có thể dùng nhiều kỹ thuật, nhưng người đọc cần thấy lý do lựa chọn và chỗ nối giữa các bước.

### Chứng minh trực tiếp

Bắt đầu từ giả thiết và biến đổi cho tới kết luận. Cách này phù hợp khi định nghĩa cung cấp ngay cấu trúc cần dùng, như chứng minh bình phương của số nguyên chẵn vẫn chẵn.

Một bước viết “hiển nhiên” nên được thay bằng lý do ngắn nếu nó chứa ý chính: theo định nghĩa, theo giả thiết, theo tính bắc cầu, hoặc theo một kết quả đã nêu.

### Phản chứng và phản đảo

Với mệnh đề \(P\Rightarrow Q\), chứng minh phản đảo là chứng minh \(\neg Q\Rightarrow\neg P\). Hai mệnh đề tương đương trong logic cổ điển. Cần giữ đúng dấu phủ định và miền của biến.

Phản chứng có thể bắt đầu bằng giả sử kết luận sai rồi dẫn tới mâu thuẫn với giả thiết hoặc một kết quả đã biết. Phải chỉ rõ hai điều mâu thuẫn; câu “vô lý” đứng một mình không giúp người đọc kiểm tra lập luận.

### Quy nạp

Với một phát biểu \(P(n)\) cho mọi số nguyên \(n\ge n_0\), cần trình bày:

1. Trường hợp cơ sở \(P(n_0)\).
2. Giả thiết quy nạp \(P(k)\) cho một \(k\ge n_0\) tùy ý.
3. Bước suy ra \(P(k+1)\).
4. Kết luận cho mọi \(n\ge n_0\).

Không được sử dụng chính \(P(k+1)\) trong bước chứng minh nó. Cũng không được chứng minh từ \(n_0\) rồi kết luận cho các giá trị nhỏ hơn \(n_0\) nếu chưa có lập luận bổ sung.

### Chia trường hợp

Khi chia trường hợp, phải bảo đảm các trường hợp bao phủ toàn bộ miền đang xét. Các trường hợp có thể giao nhau nếu điều đó không gây sai lập luận, nhưng một trường hợp bị bỏ sót có thể khiến chứng minh thiếu.

Ví dụ, trên số nguyên, chia thành chẵn và lẻ là đầy đủ. Với một phép so sánh trong thứ tự toàn phần, ba trường hợp nhỏ hơn, bằng, lớn hơn bao phủ mọi khả năng. Nếu cấu trúc chỉ có thứ tự bộ phận, có thể tồn tại hai phần tử không so sánh được; khi đó cách chia ba trường hợp cần được xem lại.

## 5. Ví dụ xuyên suốt: trình bày bảo đảm của tìm kiếm nhị phân

### 5.1. Phát biểu và mô hình

Cho mảng \(A\) có \(n\ge 0\) phần tử số nguyên, được sắp không giảm:

\[
\forall i,j\in\mathbb Z,\quad 0\le i<j<n\Rightarrow A[i]\le A[j].
\]

Cho giá trị cần tìm \(t\in\mathbb Z\). Các chỉ số trong giả mã được xem là số nguyên toán học; mảng không bị thay đổi trong thời gian tìm kiếm.

Ta muốn chứng minh thủ tục sau dừng và trả về `true` khi và chỉ khi:

\[
\exists j\in\mathbb Z:\quad 0\le j<n\land A[j]=t.
\]

```text
containsSorted(A, t):
    lo = 0
    hi = length(A)

    while lo < hi:
        mid = lo + floor((hi - lo) / 2)

        if A[mid] == t:
            return true
        else if A[mid] < t:
            lo = mid + 1
        else:
            hi = mid

    return false
```

Khoảng đang xét là khoảng nửa mở \([lo,hi)\): chứa `lo`, không chứa `hi`. Vì vậy `hi` có thể bằng \(n\) mà không phải là một chỉ số được truy cập.

### 5.2. Bất biến vòng lặp

Tại đầu mỗi lần kiểm tra vòng lặp, duy trì hai điều:

\[
0\le lo\le hi\le n,
\]

và:

> Nếu \(t\) xuất hiện trong toàn bộ mảng ban đầu thì có ít nhất một vị trí chứa \(t\) trong khoảng \([lo,hi)\).

Phát biểu thứ hai giữ đúng điều cần cho bài toán có hay không. Nó không hứa giữ nguyên mọi bản sao của \(t\), cũng không xác định vị trí đầu tiên nếu mảng có phần tử trùng nhau.

**Khởi tạo.** Với `lo = 0` và `hi = n`, khoảng đang xét là toàn bộ mảng. Hai điều đều đúng, kể cả \(n=0\).

**Duy trì khi \(A[mid]<t\).** Vì mảng không giảm, mọi \(i\le mid\) trong mảng đều thỏa \(A[i]\le A[mid]<t\). Những vị trí này không thể chứa \(t\). Nếu \(t\) xuất hiện, vẫn còn một vị trí trong \([mid+1,hi)\). Cập nhật `lo = mid + 1` bảo toàn bất biến và các biên.

**Duy trì khi \(A[mid]>t\).** Với mọi \(i\ge mid\) trong mảng, \(A[i]\ge A[mid]>t\). Những vị trí này không thể chứa \(t\). Cập nhật `hi = mid` giữ lại \([lo,mid)\), bảo toàn bất biến và các biên.

Nhánh cuối của giả mã tương ứng với \(A[mid]>t\) vì các phần tử và \(t\) là số nguyên, được so sánh theo thứ tự toàn phần.

### 5.3. Kết luận về kết quả trả về

Nếu thủ tục trả về `true`, nó đã kiểm tra một chỉ số hợp lệ `mid` và thấy \(A[mid]=t\). Vì vậy \(t\) thực sự có trong mảng.

Nếu vòng lặp kết thúc, ta có `lo = hi`. Khoảng đang xét rỗng. Bất biến nói rằng nếu \(t\) có trong mảng thì phải có một vị trí chứa nó trong khoảng này. Điều đó không thể xảy ra, nên \(t\) không có trong mảng. Vì vậy trả về `false` là đúng.

Hai nhánh này cho thấy: **nếu thủ tục trả về thì kết quả đúng**. Để có tính đúng đắn toàn phần, còn phải chứng minh thủ tục thực sự dừng.

### 5.4. Chứng minh dừng

Dùng đại lượng biến thiên:

\[
V=hi-lo.
\]

Đây là số nguyên không âm. Khi vòng lặp chạy, \(V>0\), do đó `mid` nằm trong \([lo,hi)\).

- Nếu trả về `true`, thủ tục dừng ngay.
- Nếu cập nhật `lo = mid + 1`, độ dài mới là \(hi-mid-1<V\).
- Nếu cập nhật `hi = mid`, độ dài mới là \(mid-lo<V\).

Sau mỗi vòng chưa trả về, \(V\) giảm nghiêm ngặt và vẫn không âm. Không tồn tại một dãy giảm nghiêm ngặt vô hạn của các số nguyên không âm, nên vòng lặp phải kết thúc.

Kết hợp phần kết quả với phần dừng, ta có đúng bảo đảm đã phát biểu.

### 5.5. Phạm vi của kết luận đúng đắn

Chứng minh trên bảo đảm phép kiểm tra sự có mặt của phần tử. Nó chưa chứng minh những yêu cầu khác như trả về vị trí đầu tiên, vị trí cuối cùng hoặc số lần xuất hiện.

Giả thiết sắp xếp được dùng trực tiếp khi loại bỏ nửa mảng. Nếu bỏ nó, bước suy ra “mọi phần tử bên trái đều nhỏ hơn \(t\)” có thể sai.

Ví dụ với \(A=[8,1,5]\) và \(t=8\):

1. Ban đầu khoảng là \([0,3)\), `mid = 1`, \(A[1]=1<8\).
2. Thủ tục giữ khoảng \([2,3)\), loại bỏ vị trí \(0\) đang chứa \(8\).
3. Tiếp tục so sánh với \(5\), khoảng trở thành rỗng và trả về `false`.

Đây là phản ví dụ cho phát biểu mở rộng “thuật toán đúng với mọi mảng”. Nó không bác bỏ định lý ban đầu vì mảng này không thỏa tiền điều kiện sắp xếp.

Một bản cài đặt còn phải đáp ứng mô hình: truy cập đúng biên, thực hiện phép so sánh đúng nghĩa, không có thay đổi dữ liệu xen vào và xử lý các giới hạn biểu diễn số của ngôn ngữ. Chứng minh cho giả mã không tự xác nhận mọi bản chuyển sang mã nguồn đều giữ nguyên các điều đó.

## 6. Trình bày độ phức tạp cùng mô hình chi phí

Chứng minh đúng kết quả và phân tích tài nguyên trả lời hai câu hỏi khác nhau. Một thuật toán có thể đúng nhưng chậm; một công thức đếm vòng lặp có thể đúng nhưng chưa mô tả chi phí của thao tác bên trong.

Với tìm kiếm nhị phân ở trên, gọi \(m\) là độ dài khoảng đang xét. Sau mỗi vòng không trả về, độ dài mới không vượt quá \(\lfloor m/2\rfloor\). Vì vậy số vòng lặp là \(O(\log(n+1))\); cách viết này bao gồm cả đầu vào rỗng và thường được viết gọn thành \(O(\log n)\) khi xét \(n\ge 2\).

Để suy ra thời gian \(O(\log(n+1))\), cần nêu mô hình, chẳng hạn:

- Truy cập `A[mid]` tốn thời gian hằng số.
- Mỗi phép so sánh giá trị tốn thời gian hằng số.
- Mỗi phép tính và cập nhật chỉ số tốn thời gian hằng số.
- Mảng đã được sắp xếp trước khi gọi; không tính công đoạn tạo hoặc sắp xếp dữ liệu vào lần tìm kiếm này.

Nếu so sánh hai đối tượng lớn cần nhiều thời gian, kết luận về số vòng lặp vẫn giữ nguyên nhưng thời gian cần tính thêm chi phí so sánh. Nếu thay truy cập mảng bằng thao tác phải duyệt một cấu trúc khác để tới vị trí giữa, không thể dùng nguyên phân tích chi phí truy cập mảng.

Tương tự, nếu dữ liệu chưa sắp xếp và phải sắp xếp trước, tổng chi phí phải bao gồm bước chuẩn bị. Lợi ích cho một lần tìm kiếm và cho nhiều lần tìm kiếm trên cùng dữ liệu có thể khác nhau.

### Đừng biến cận trên thành khẳng định mạnh hơn

Ký hiệu \(T(n)=O(f(n))\) chỉ cho một cận trên tiệm cận theo mô hình đã nêu. Nó không tự khẳng định:

- \(T(n)=\Theta(f(n))\), tức có cả cận trên và cận dưới cùng bậc.
- Thời gian của mọi đầu vào kích thước \(n\) đều như nhau.
- Thuật toán nhanh hơn mọi phương án khác ở mọi kích thước thực tế.
- Chi phí tiền xử lý, bộ nhớ hoặc truyền dữ liệu đều đã được tính.

Ví dụ, một lần tìm kiếm có thể thành công ở phép so sánh đầu tiên. Điều đó phù hợp với cận trên \(O(\log n)\), không phải là phản ví dụ cho cận trên này.

Khi báo cáo, hãy ghi rõ đang xét trường hợp xấu nhất, tốt nhất, trung bình theo phân phối nào, hay kỳ vọng theo nguồn ngẫu nhiên nào. “Trung bình” không có nghĩa chính xác nếu chưa chỉ ra cách lấy trung bình.

## 7. Phản ví dụ xác định ranh giới của một kết luận

Để bác bỏ phát biểu phổ quát:

\[
\forall x\in D,\quad P(x)\Rightarrow Q(x),
\]

cần tìm \(x_0\in D\) sao cho:

\[
P(x_0)\land\neg Q(x_0).
\]

Một đối tượng không thỏa \(P\) không bác bỏ mệnh đề điều kiện này. Nó có thể hữu ích để cho thấy vì sao không nên bỏ giả thiết, như mảng chưa sắp xếp trong ví dụ tìm kiếm.

Ví dụ, phát biểu “với mọi số nguyên \(n\ge 2\), \(n^2\ge 2n\)” là đúng vì:

\[
n^2-2n=n(n-2)\ge 0.
\]

Giá trị \(n=1\) làm bất đẳng thức sai, nên bác bỏ việc mở rộng phát biểu thành “với mọi số nguyên \(n\ge 1\)”. Giá trị \(n=0\) lại thỏa bất đẳng thức. Do đó, giả thiết \(n\ge 2\) là một điều kiện đủ trong miền số nguyên, không phải điều kiện cần cho bất đẳng thức đúng.

Cách trình bày chặt chẽ là:

> Với mọi số nguyên \(n\ge 2\), bất đẳng thức đúng. Mệnh đề không mở rộng được cho mọi \(n\ge 1\), vì \(n=1\) là phản ví dụ. Điều kiện \(n\ge 2\) chưa mô tả toàn bộ các số nguyên thỏa bất đẳng thức.

Không cần giải toàn bộ bài toán mới để trình bày đúng phạm vi của kết quả hiện có.

## 8. Phân biệt chứng minh, kiểm thử và bằng chứng thực nghiệm

Ba hình thức bằng chứng này đều hữu ích, nhưng hỗ trợ những loại kết luận khác nhau.

| Hình thức | Có thể hỗ trợ điều gì? | Giới hạn cần nêu |
|---|---|---|
| Chứng minh từ định nghĩa và giả thiết | Kết luận cho mọi đối tượng thuộc miền đã phát biểu | Phụ thuộc giả thiết, tính hợp lệ của lập luận và sự phù hợp giữa mô hình với hệ thống |
| Kiểm thử các đầu vào cụ thể | Kết quả quan sát trên những ca đã chạy; phát hiện lỗi bằng phản ví dụ | Các ca đã chạy chưa tự bao phủ mọi đầu vào |
| Kiểm tra vét cạn một miền hữu hạn | Kết luận cho toàn bộ miền hữu hạn đó nếu quy trình kiểm tra đầy đủ và đúng | Không tự mở rộng sang miền lớn hơn hoặc vô hạn |
| Đo hiệu năng | Thời gian hoặc tài nguyên trong môi trường và tải đã đo | Phụ thuộc dữ liệu, cài đặt, môi trường và phương pháp đo |

Ví dụ, “10.000 ca kiểm thử đều qua” khác với “đúng với mọi mảng số nguyên hữu hạn”. Nếu không kiểm tra vét cạn toàn bộ miền hữu hạn đã công bố, số ca lớn không thay thế lượng từ “mọi”.

Ngược lại, một chứng minh đúng về giả mã không làm kiểm thử mã nguồn trở nên vô ích. Kiểm thử có thể phát hiện lỗi dịch từ giả mã sang chương trình, lỗi đọc dữ liệu hoặc các trường hợp mà cài đặt không đáp ứng giả thiết.

Khi báo cáo kết quả thực nghiệm, nên ghi:

> Trong tập dữ liệu và môi trường đã mô tả, bản cài đặt A có thời gian đo thấp hơn B. Kết quả này là bằng chứng thực nghiệm cho các điều kiện đã đo; chưa xác lập ưu thế trên mọi dữ liệu và mọi môi trường.

Một kết luận hẹp nhưng được hỗ trợ đầy đủ có giá trị hơn một kết luận rộng mà bằng chứng không đáp ứng.

## 9. Nêu giới hạn áp dụng bằng câu có nội dung

Câu “kết quả có thể có hạn chế” quá chung để giúp sử dụng kết quả. Thay vào đó, nêu điều kiện nào, ở bước nào và ảnh hưởng ra sao.

| Cách viết mơ hồ | Cách viết có thể kiểm tra |
|---|---|
| “Giả sử dữ liệu hợp lệ” | “Mảng hữu hạn gồm số nguyên, sắp không giảm và không thay đổi trong khi tìm kiếm” |
| “Thuật toán rất nhanh” | “Có \(O(\log(n+1))\) vòng lặp; cận thời gian giả định truy cập và so sánh hằng số” |
| “Kết quả nhìn chung đúng” | “Đã chứng minh cho mọi \(n\in\mathbb Z\) với \(n\ge 2\)” |
| “Đã kiểm tra kỹ” | “Đã kiểm tra các nhóm đầu vào rỗng, một phần tử, phần tử trùng và giá trị vắng mặt; chưa vét cạn toàn miền” |
| “Không áp dụng trong mọi trường hợp” | “Nếu bỏ tính sắp xếp, bước loại nửa khoảng có thể bỏ mất phần tử cần tìm” |

Giới hạn áp dụng có thể thuộc nhiều tầng:

- **Miền:** chỉ số nguyên, đồ thị hữu hạn, chuỗi trên bảng chữ cái đã chọn.
- **Cấu trúc:** thứ tự toàn phần, quan hệ tương đương, tính liên thông hoặc tính không chu trình.
- **Đầu vào:** đã sắp xếp, không có phần tử rỗng, độ dài nằm trong một giới hạn.
- **Biểu diễn và thực thi:** số học chính xác, kích thước từ máy, dữ liệu ổn định trong quá trình xử lý.
- **Chi phí:** thao tác được xem là hằng số; có hoặc chưa tính công đoạn chuẩn bị.
- **Bằng chứng:** chứng minh hình thức, lập luận viết tay, kiểm thử hữu hạn hoặc đo thực nghiệm.

Không phải bài nào cũng cần liệt kê mọi tầng. Chọn các tầng thực sự được dùng trong lập luận hoặc có thể làm thay đổi cách áp dụng kết luận.

## 10. Từ một bản lập luận yếu đến một bản rõ ràng

### Bản ban đầu

> Tìm kiếm nhị phân luôn tìm được phần tử. Mỗi lần chia đôi nên chạy log n. Chạy thử vài mảng đều đúng.

Bản này có nhiều chỗ chưa xác định: phần tử có thể vắng mặt, mảng có thể chưa sắp xếp, chưa nói về tính dừng, và quan sát hữu hạn đang đứng cạnh một khẳng định phổ quát mà không giải thích quan hệ.

### Bản sửa

> Với mọi mảng hữu hạn các số nguyên được sắp không giảm và giữ nguyên trong khi tìm kiếm, thủ tục đã cho dừng và trả về `true` khi và chỉ khi giá trị cần tìm xuất hiện trong mảng. Bất biến bảo đảm rằng nếu giá trị có mặt thì khoảng đang xét còn chứa ít nhất một vị trí phù hợp; khoảng rỗng cho phép kết luận giá trị vắng mặt. Độ dài khoảng là số nguyên không âm và giảm nghiêm ngặt sau mỗi vòng chưa trả về, nên thủ tục dừng.
>
> Mỗi lần tiếp tục, độ dài khoảng giảm còn không quá một nửa, nên số vòng lặp là \(O(\log(n+1))\). Cận thời gian cùng bậc sử dụng mô hình truy cập mảng, so sánh và tính chỉ số hằng số, đồng thời chưa tính công đoạn sắp xếp ban đầu. Bảo đảm không bao gồm việc tìm vị trí đầu tiên của phần tử trùng và không áp dụng nguyên văn cho mảng chưa sắp xếp.

Bản sửa dài hơn vì nó làm rõ nghĩa của kết quả. Trong một báo cáo thực tế, chứng minh chi tiết có thể đặt ở phần riêng; đoạn kết luận vẫn phải giữ các điều kiện quan trọng.

## 11. Quy trình tự kiểm tra trước khi công bố lập luận

Dùng các câu hỏi sau để đọc lại một lời giải hoặc ghi chú kỹ thuật:

1. **Đối tượng là gì?** Mọi biến đã có miền và mọi ký hiệu đã được định nghĩa chưa?
2. **Phát biểu mạnh tới đâu?** Đó là “mọi”, “tồn tại”, “nếu” hay “khi và chỉ khi”?
3. **Giả thiết nằm ở đâu?** Có giả thiết quan trọng nào chỉ xuất hiện giữa chứng minh mà không có trong phát biểu không?
4. **Mỗi bước dựa vào gì?** Có nhảy từ ví dụ sang kết luận phổ quát hoặc dùng chính điều đang cần chứng minh không?
5. **Trường hợp biên đã được xử lý chưa?** Tập rỗng, \(0\), \(1\), phần tử trùng hoặc đối tượng không tồn tại có ý nghĩa gì trong bài?
6. **Thuật toán có dừng không?** Bất biến đúng đắn và đại lượng chứng minh dừng đã được tách rõ chưa?
7. **Mô hình chi phí là gì?** Kết luận đếm phép toán có đang bị diễn đạt thành kết luận về thời gian thực tế không?
8. **Có thể bỏ giả thiết nào không?** Nếu chưa chứng minh được việc bỏ, hãy giữ nguyên giả thiết và ghi rõ phạm vi hiện có.
9. **Điều gì chưa được chứng minh?** Có chiều đảo, vị trí tối ưu, cận dưới hoặc môi trường khác nào mà người đọc dễ tự suy thêm không?
10. **Bằng chứng đáp ứng kết luận chưa?** Nếu chỉ có kiểm thử hoặc thực nghiệm, lời kết có nói đúng mức bằng chứng không?

Quy trình này kiểm tra sự khớp nhau giữa phát biểu, bằng chứng và phạm vi. Nó không thay thế việc kiểm tra từng phép biến đổi toán học.

## 12. Bài tập thực hành

### Bài 1 — Viết lại phát biểu

Viết lại câu “nếu hai số có tổng chẵn thì chúng đều chẵn” với miền số nguyên. Tìm phản ví dụ và sửa thành một kết luận đúng về tính chẵn lẻ của hai số.

**Gợi ý.** Hai số lẻ cũng có tổng chẵn. Một phát biểu đúng là: tổng hai số nguyên chẵn khi và chỉ khi chúng cùng tính chẵn lẻ. Nếu muốn dùng “khi và chỉ khi”, cần lập luận cho cả hai chiều.

### Bài 2 — Tìm giả thiết bị bỏ

Một người viết: “Tìm kiếm nhị phân mất \(O(\log n)\), nên từ dữ liệu thô bất kỳ ta có thể tìm một giá trị trong thời gian đó.” Hãy chỉ ra công đoạn hoặc giả thiết còn thiếu.

**Gợi ý.** Bảo đảm đang xét yêu cầu mảng đã sắp xếp. Chi phí đưa dữ liệu thô về dạng phù hợp và mô hình truy cập dữ liệu phải được tính hoặc được loại khỏi phạm vi một cách công khai.

### Bài 3 — Tách dừng và đúng kết quả

Một vòng lặp giữ đúng bất biến “kết quả chưa bị loại bỏ”, nhưng có một nhánh không thay đổi khoảng tìm kiếm. Có thể kết luận thuật toán đúng đắn toàn phần không?

**Gợi ý.** Chưa. Bất biến không tự bảo đảm dừng. Cần chứng minh một đại lượng phù hợp giảm hoặc cung cấp lập luận dừng khác. Một nhánh giữ nguyên trạng thái có thể dẫn đến lặp vô hạn nếu được đi lại.

### Bài 4 — Đánh giá bằng chứng

Bạn đo hai thuật toán trên 100 mảng ngẫu nhiên và thấy A nhanh hơn B. Hãy viết một câu kết luận đúng mức và chỉ ra thông tin cần kèm theo.

**Gợi ý.** Nêu rằng A nhanh hơn trên tập ca đã đo trong môi trường đã mô tả; kèm cách sinh dữ liệu, kích thước, cách đo và tiêu chí so sánh. Chưa suy ra A nhanh hơn với mọi đầu vào.

### Bài 5 — Tự viết một bản lập luận hoàn chỉnh

Chứng minh rằng tổng của hai số nguyên lẻ là số nguyên chẵn. Trình bày đủ phát biểu, miền, giả thiết, các bước và phạm vi của kết luận.

**Gợi ý.** Đặt \(a=2p+1\), \(b=2q+1\) với \(p,q\in\mathbb Z\). Khi đó \(a+b=2(p+q+1)\), trong đó \(p+q+1\in\mathbb Z\). Không được mở rộng kết luận thành “tổng chẵn thì cả hai số lẻ”, vì hai số chẵn cũng có tổng chẵn.

## 13. Mẫu trình bày có thể sử dụng lại

```text
Phát biểu:
    Với mọi ... thuộc miền ..., nếu ... thì ...

Định nghĩa và giả thiết:
    Các đối tượng, ký hiệu, tiền điều kiện và mô hình đang dùng.

Lập luận:
    Bước 1 ... vì ...
    Bước 2 ... vì ...
    Nếu có vòng lặp: khởi tạo, duy trì, kết thúc và chứng minh dừng.

Kết luận:
    Nhắc lại đúng điều vừa được thiết lập.

Giới hạn áp dụng:
    Điều kiện nào cần được đáp ứng khi sử dụng kết quả?
    Kết luận nào chưa được chứng minh?
    Nếu phân tích chi phí: tính những thao tác và công đoạn nào?
    Nếu thực nghiệm: dữ liệu và môi trường quan sát là gì?
```

Một bản lập luận hoàn chỉnh cho phép người đọc đi từ giả thiết tới kết luận và xác định khi nào có thể sử dụng nó. Khi miền, lượng từ, mô hình và mức bằng chứng được viết rõ, kết quả trở thành một công cụ có thể kiểm tra và tái sử dụng trong chứng minh, thiết kế thuật toán và mô hình hóa vấn đề.