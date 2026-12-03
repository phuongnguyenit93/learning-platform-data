# Ngưỡng tăng–giảm dung lượng và tránh dao động cấp phát

Mảng động (dynamic array) cho phép thêm phần tử mà người dùng không cần tự quản lý vùng nhớ liên tục. Khi mảng đầy, cấu trúc cấp phát vùng lớn hơn rồi sao chép dữ liệu sang đó. Nếu chỉ tăng dung lượng khi cần, một chuỗi thêm phần tử có thể có chi phí khấu hao \(O(1)\) cho mỗi lần thêm. Nhưng nếu cấu trúc còn tự giảm dung lượng khi ít phần tử, việc chọn ngưỡng giảm không hợp lý có thể khiến nó liên tục cấp phát và sao chép qua lại.

Để tránh hiện tượng này, ta dùng **ngưỡng tăng và giảm có khoảng cách** (hysteresis). Ví dụ, tăng gấp đôi khi mảng đầy, nhưng chỉ giảm một nửa khi số phần tử không vượt quá một phần tư dung lượng. Khoảng cách giữa hai ngưỡng tạo đủ chỗ trống sau mỗi lần đổi kích thước, nhờ đó cần nhiều thao tác thông thường trước khi có thể xảy ra lần đổi kích thước lớn tiếp theo.

Sau bài học, người học có thể:

- Mô tả chi phí thực tế của thao tác thêm và xóa khi mảng động phải đổi kích thước.
- Giải thích vì sao dùng cùng một ngưỡng cho tăng và giảm có thể gây dao động cấp phát.
- Chọn ngưỡng giảm thấp hơn ngưỡng tăng để tạo khoảng an toàn.
- Chứng minh chi phí khấu hao \(O(1)\) cho thao tác thêm và xóa với chính sách tăng gấp đôi, giảm một nửa ở ngưỡng một phần tư.
- Phân biệt chi phí xấu nhất của một thao tác với chi phí khấu hao của cả chuỗi thao tác.
- Đánh giá đánh đổi giữa bộ nhớ dư, số lần sao chép và độ phức tạp quản lý dung lượng.

## 1. Mảng động và chi phí đổi kích thước

Một mảng động lưu các phần tử trong một vùng nhớ liên tục. Ta dùng hai đại lượng:

- \(n\): số phần tử đang được lưu (size).
- \(m\): số ô đã cấp phát (capacity).

Luôn có \(0\le n\le m\). Khi \(n<m\), có thể thêm phần tử vào ô trống tiếp theo với chi phí hằng số. Khi \(n=m\), mảng đã đầy. Nếu cần thêm một phần tử, cấu trúc phải cấp phát vùng lớn hơn, sao chép \(n\) phần tử cũ rồi ghi phần tử mới.

Nếu dung lượng mới là \(2m\), chi phí thực tế của thao tác thêm gây tăng kích thước gồm:

\[
T_{\mathrm{insert}}(n)=\Theta(m)+\Theta(1)=\Theta(n).
\]

Một lần thêm có thể tốn tuyến tính, dù nhiều lần thêm khác chỉ tốn hằng số. Phân tích khấu hao xem tổng chi phí của một chuỗi thao tác rồi chia cho số thao tác, nhờ đó mô tả được chi phí trung bình trên mỗi thao tác trong chuỗi.

Khi có cả xóa phần tử, ta có thể muốn trả lại bộ nhớ không còn cần thiết. Tuy nhiên, giảm dung lượng quá sớm sẽ khiến lần thêm tiếp theo lại phải tăng dung lượng. Chính sách co giãn cần cân bằng hai mục tiêu: không giữ quá nhiều ô trống và không đổi kích thước liên tục.

## 2. Tăng dung lượng bằng hệ số cố định

Một chính sách phổ biến là tăng dung lượng theo hệ số 2:

    insert(x):
        if size == capacity:
            newCapacity = max(1, 2 * capacity)
            newArray = allocate(newCapacity)
            copy all existing elements to newArray
            replace old storage with newArray

        array[size] = x
        size += 1

Nếu mảng ban đầu có dung lượng 1, các lần tăng tiếp theo có dung lượng:

    1, 2, 4, 8, 16, 32, ...

Giả sử cần thêm \(N\) phần tử từ một mảng rỗng. Tổng số phần tử phải sao chép qua các lần tăng là:

\[
1+2+4+\cdots+2^k<2^{k+1}=O(N),
\]

với \(2^k\) là dung lượng lớn nhất được cấp trước khi lưu đủ \(N\) phần tử. Ngoài sao chép, mỗi lần thêm ghi một phần tử, tổng cộng \(N\) lần. Vì vậy tổng chi phí của \(N\) lần thêm là \(O(N)\), và chi phí khấu hao mỗi lần thêm là \(O(1)\).

Điều này không có nghĩa mọi lần thêm đều mất \(O(1)\) trong trường hợp xấu nhất. Lần làm đầy mảng vẫn có thể sao chép \(m\) phần tử và tốn \(\Theta(m)\). Bảo đảm \(O(1)\) là khấu hao trên chuỗi thao tác.

## 3. Vì sao cần chính sách giảm dung lượng?

Nếu chỉ tăng mà không bao giờ giảm, một mảng từng chứa rất nhiều phần tử có thể giữ vùng nhớ lớn ngay cả khi phần lớn phần tử đã bị xóa. Ví dụ, dung lượng từng tăng lên \(1.048.576\) ô, sau đó chỉ còn 100 phần tử. Cấu trúc vẫn giữ hơn một triệu ô nếu không có thao tác co lại.

Ta có thể giảm dung lượng khi số phần tử nhỏ so với dung lượng. Một cách có vẻ tự nhiên là giảm một nửa ngay khi số phần tử giảm xuống một nửa dung lượng:

    if size <= capacity / 2:
        shrink capacity by half

Nhưng ngưỡng này có thể gây dao động. Giả sử dung lượng là 16 và số phần tử vừa giảm xuống 8. Cấu trúc co dung lượng còn 8. Một lần thêm tiếp theo làm mảng đầy và buộc nó tăng lại 16. Nếu chuỗi thao tác lặp lại quanh ranh giới này, mỗi thao tác có thể kích hoạt một lần sao chép cỡ tuyến tính.

Để tránh điều đó, ngưỡng giảm cần thấp hơn đáng kể ngưỡng tăng. Khoảng cách giữa hai ngưỡng tạo vùng đệm (hysteresis): sau khi co, mảng còn đủ chỗ cho nhiều lần thêm; sau khi tăng, số phần tử phải giảm đáng kể mới kích hoạt co lại.

## 4. Chính sách tăng gấp đôi, giảm ở một phần tư

Xét chính sách sau:

- Khi thêm vào mảng đầy, tăng dung lượng từ \(m\) lên \(2m\).
- Sau khi xóa một phần tử, nếu \(n\le m/4\) và dung lượng lớn hơn mức tối thiểu, giảm dung lượng từ \(m\) xuống \(m/2\).
- Không giảm dưới dung lượng tối thiểu, chẳng hạn 1 ô.

Giả mã:

    insert(x):
        if size == capacity:
            resize(2 * capacity)
        array[size] = x
        size += 1

    deleteLast():
        if size == 0:
            report empty
        size -= 1
        if capacity > minimumCapacity and size <= capacity / 4:
            resize(capacity / 2)

    resize(newCapacity):
        allocate new storage
        copy size existing elements
        replace old storage
        capacity = newCapacity

Điểm quan trọng là ngưỡng co bằng \(m/4\), trong khi ngưỡng tăng là \(m\). Khi co từ \(m\) xuống \(m/2\) tại ngưỡng \(n=m/4\), mảng mới có tỷ lệ sử dụng:

\[
\frac{n}{m/2}=\frac{m/4}{m/2}=\frac12.
\]

Sau khi co, mảng chỉ sử dụng khoảng một nửa dung lượng mới. Vì vậy, nó cần thêm khoảng \(m/4\) lần thêm mới đầy lại. Nếu muốn co lần nữa, nó cũng phải trải qua nhiều lần xóa để giảm từ khoảng \(m/4\) xuống khoảng \(m/8\) phần tử. Một lần đổi kích thước lớn không thể bị kích hoạt liên tiếp bởi một thao tác thêm hoặc xóa đơn lẻ.

## 5. Minh họa khoảng cách giữa hai ngưỡng

Giả sử mảng có dung lượng 16:

| Sự kiện | Số phần tử \(n\) | Dung lượng \(m\) | Hành động |
|---|---:|---:|---|
| Mảng đầy | 16 | 16 | Thêm phần tử tiếp theo sẽ tăng lên 32 |
| Sau khi tăng | 17 | 32 | Còn nhiều ô trống |
| Xóa dần đến ngưỡng | 8 | 32 | Chưa co vì \(8>32/4\) |
| Xóa tiếp đến ngưỡng | 8 | 32 | Khi \(n\le 8\), co xuống 16 |
| Sau khi co | 8 | 16 | Dung lượng sử dụng một nửa |
| Thêm dần | 9 đến 16 | 16 | Không cần đổi kích thước |
| Thêm khi đầy | 16 rồi thêm một | 16 | Tăng lên 32 |

Với thao tác đơn phần tử, việc đạt ngưỡng co sau khi tăng cần một số lượng xóa tỷ lệ với dung lượng; việc đạt ngưỡng tăng sau khi co cũng cần một số lượng thêm tỷ lệ với dung lượng. Các thao tác thông thường tạo khoảng cách giữa hai lần sao chép lớn.

### Nếu giảm ở ngưỡng một nửa

Giả sử dung lượng 16, số phần tử 8 và chính sách co khi \(n\le m/2\). Cấu trúc co xuống dung lượng 8, tức vừa đầy. Một lần thêm kế tiếp phải tăng trở lại 16. Chuỗi thêm, xóa quanh ranh giới này có thể khiến cấu trúc sao chép liên tục.

Ngưỡng một phần tư tránh tình huống đó: khi co, dung lượng mới vẫn có khoảng trống đáng kể. Khoảng cách ngưỡng là cơ chế chống dao động, không chỉ là một lựa chọn hằng số tùy ý.

## 6. Phân tích khấu hao bằng phương pháp tổng hợp

Để chứng minh chi phí khấu hao, trước hết xét thao tác thêm và xóa trong chính sách tăng gấp đôi, giảm ở một phần tư. Ta giả sử:

- Mỗi thao tác thêm hoặc xóa thông thường tốn \(O(1)\).
- Mỗi lần đổi kích thước cần thời gian tỷ lệ với số phần tử được sao chép.
- Các thao tác thêm và xóa diễn ra từng phần tử một.
- Dung lượng không giảm dưới mức tối thiểu.

### Các lần tăng

Khi mảng tăng từ \(m\) lên \(2m\), số phần tử được sao chép là \(m\). Sau lần tăng đó, mảng có khoảng \(m\) ô trống. Muốn tăng lần tiếp theo, phải thêm xấp xỉ \(m\) phần tử.

Với các dung lượng tăng theo cấp số nhân \(1,2,4,\ldots\), tổng số phần tử được sao chép qua \(k\) lần tăng là:

\[
1+2+4+\cdots+2^{k-1}=2^k-1.
\]

Nếu dung lượng cuối là \(2^k\), tổng sao chép nhỏ hơn dung lượng cuối. Tổng chi phí sao chép vì thế tỷ lệ tuyến tính với số lần thêm.

### Các lần giảm

Khi co từ \(m\) xuống \(m/2\), điều kiện kích hoạt là \(n\le m/4\). Với xóa từng phần tử, ngay trước thao tác xóa kích hoạt, số phần tử là khoảng \(m/4+1\); sau khi xóa, còn khoảng \(m/4\). Số phần tử cần sao chép khi co do đó chỉ khoảng \(m/4\).

Sau khi co, dung lượng mới là \(m/2\) và số phần tử còn khoảng một nửa dung lượng. Để co lần nữa, số phần tử phải giảm xuống khoảng một nửa mức hiện tại. Số thao tác xóa giữa hai lần co tỷ lệ với dung lượng sau lần co trước.

Vì dung lượng thay đổi theo hệ số cố định và giữa hai lần sao chép cỡ \(m\) có \(\Omega(m)\) thao tác đơn phần tử, tổng chi phí sao chép của các lần co trên một chuỗi thao tác là \(O(N)\), với \(N\) là tổng số thao tác. Cộng cả thao tác cơ sở:

\[
T_{\mathrm{total}}(N)=O(N).
\]

Do đó chi phí khấu hao trung bình trên mỗi thao tác là:

\[
\widehat{T}(N)=\frac{T_{\mathrm{total}}(N)}{N}=O(1).
\]

Phân tích tổng hợp cho thấy tổng chi phí tuyến tính. Phần tiếp theo dùng hàm thế năng để chứng minh cận khấu hao cho từng thao tác trong chuỗi.

## 7. Chứng minh bằng hàm thế năng

Hàm thế năng \(\Phi(n,m)\) biểu diễn lượng công việc dự trữ mà cấu trúc đã tích lũy. Chi phí khấu hao của một thao tác là:

\[
\widehat{c_i}=c_i+\Phi_i-\Phi_{i-1},
\]

trong đó \(c_i\) là chi phí thực tế, còn \(\Phi_{i-1}\) và \(\Phi_i\) là thế năng trước và sau thao tác. Nếu thế năng ban đầu không âm và thế năng luôn không âm, tổng chi phí thực tế không vượt quá tổng chi phí khấu hao cộng một hằng số ban đầu.

Với chính sách tăng gấp đôi khi đầy và giảm một nửa khi \(n\le m/4\), dùng:

\[
\Phi(n,m)=
\begin{cases}
2n-m, & n\ge m/2,\\
m/2-n, & n<m/2.
\end{cases}
\]

Hàm này không âm trong miền \(0\le n\le m\). Hai biểu thức gặp nhau tại \(n=m/2\), nơi thế năng bằng 0.

### Thêm phần tử không đổi kích thước

Nếu \(n<m\), thao tác ghi phần tử mới có chi phí thực tế \(O(1)\). Khi \(n\) nằm trên nửa dung lượng, mỗi lần thêm làm thế năng tăng khoảng 2 đơn vị. Khi \(n\) dưới nửa dung lượng, thế năng giảm khoảng 1 đơn vị cho đến khi chạm ranh giới. Do đó chi phí khấu hao của một lần thêm không đổi kích thước bị chặn bởi hằng số.

### Thêm phần tử làm tăng dung lượng

Trước khi thêm, mảng đầy: \(n=m\). Thế năng cũ là:

\[
\Phi_{\mathrm{old}}=2m-m=m.
\]

Thao tác sao chép \(m\) phần tử và ghi phần tử mới có chi phí thực tế \(m+O(1)\). Sau khi tăng, dung lượng là \(2m\), số phần tử là \(m+1\). Khi đó:

\[
\Phi_{\mathrm{new}}=2(m+1)-2m=2.
\]

Chi phí khấu hao là:

\[
\widehat{c}
=m+O(1)+2-m
=O(1).
\]

Thế năng đã tích lũy trong các lần thêm trước trả cho chi phí sao chép lớn.

### Xóa phần tử không đổi kích thước

Nếu không kích hoạt co, thao tác xóa chỉ thay đổi số phần tử và tốn chi phí thực tế \(O(1)\). Khi \(n\ge m/2\), thế năng giảm khoảng 2 đơn vị; khi \(n<m/2\), thế năng tăng khoảng 1 đơn vị. Trong cả hai miền, chi phí khấu hao vẫn bị chặn bởi hằng số.

### Xóa phần tử làm giảm dung lượng

Giả sử dung lượng cũ là \(m\), thao tác xóa làm số phần tử giảm xuống \(n=m/4\), rồi cấu trúc co dung lượng còn \(m/2\). Trước thao tác, số phần tử xấp xỉ \(m/4+1\), nên:

\[
\Phi_{\mathrm{old}}=m/2-(m/4+1)=m/4-1.
\]

Sau khi co, dung lượng mới là \(m/2\), số phần tử là \(m/4\), tức đúng nửa dung lượng mới. Vì vậy:

\[
\Phi_{\mathrm{new}}=2(m/4)-m/2=0.
\]

Chi phí thực tế gồm xóa một phần tử và sao chép khoảng \(m/4\) phần tử. Chi phí khấu hao:

\[
\widehat{c}
=m/4+O(1)+0-(m/4-1)
=O(1).
\]

Vậy cả thao tác thêm và xóa đều có chi phí khấu hao \(O(1)\) theo chính sách này, dù một thao tác riêng lẻ có thể tốn \(O(n)\).

## 8. Điều gì xảy ra nếu chọn ngưỡng co quá cao?

Nếu co ngay khi \(n\le m/2\) và giảm dung lượng còn \(m/2\), sau khi co mảng mới có thể vừa đầy. Một lần thêm tiếp theo lại làm tăng dung lượng. Nếu chuỗi thao tác liên tục luân phiên xóa một phần tử rồi thêm một phần tử quanh ranh giới, mỗi thao tác có thể sao chép một số phần tử tỷ lệ với dung lượng.

Giả sử dung lượng lớn là \(m\). Một chu kỳ xóa rồi thêm có thể thực hiện:

1. Xóa làm số phần tử xuống ngưỡng \(m/2\), co về \(m/2\) và sao chép khoảng \(m/2\) phần tử.
2. Thêm một phần tử khiến mảng đầy và tăng lại \(m\), sao chép khoảng \(m/2\) phần tử.

Hai thao tác đã gây ra chi phí \(\Theta(m)\). Lặp lại \(q\) chu kỳ có thể tốn \(\Theta(qm)\), tức không còn cận khấu hao hằng số trên mỗi thao tác trong chuỗi đó.

Ngược lại, với ngưỡng \(m/4\), sau khi co từ \(m\) xuống \(m/2\), số phần tử chỉ khoảng \(m/4\). Cần thêm khoảng \(m/4\) phần tử để đầy lại, và cần xóa thêm một lượng tương tự để đạt ngưỡng co tiếp theo. Một lần thay đổi kích thước được cách các lần khác bởi nhiều thao tác cơ sở.

## 9. Khái quát hóa hệ số tăng và ngưỡng giảm

Hệ số 2 và ngưỡng một phần tư là lựa chọn phổ biến, nhưng không phải cặp duy nhất có thể dùng. Gọi \(g>1\) là hệ số tăng dung lượng. Khi mảng đầy, dung lượng mới là \(gm\). Để tạo khoảng trống tương tự, có thể chọn ngưỡng co xấp xỉ:

\[
n\le \frac{m}{g^2},
\]

và khi co đặt dung lượng mới là \(m/g\).

Tại ngưỡng co, tỷ lệ sử dụng của mảng mới là:

\[
\frac{m/g^2}{m/g}=\frac1g.
\]

Sau khi tăng từ \(m\) lên \(gm\) vì đầy, tỷ lệ sử dụng ngay sau tăng cũng xấp xỉ \(1/g\). Hai trạng thái sau đổi kích thước có mức lấp đầy tương tự và còn khoảng trống để tiếp tục thao tác mà chưa phải đổi kích thước ngay.

Với \(g=2\), ta thu được ngưỡng co \(m/4\) và dung lượng mới \(m/2\). Khi chọn hệ số khác, cần phân tích lại hằng số khấu hao, lượng bộ nhớ dư và quy tắc làm tròn dung lượng.

Một quy tắc thực tế tổng quát hơn là bảo đảm ngưỡng giảm thấp hơn tỷ lệ sử dụng ngay sau khi tăng hoặc co, để không có hai lần đổi kích thước lớn sát nhau. Khoảng cách càng nhỏ thì bộ nhớ có thể được thu hồi sớm hơn nhưng số thao tác đệm giữa các lần đổi kích thước ít hơn.

## 10. Chi phí bộ nhớ và đỉnh cấp phát

Khi mảng có \(n\) phần tử và dung lượng \(m\), bộ nhớ lưu trữ chính là \(O(m)\). Với chính sách tăng gấp đôi, giảm ở một phần tư:

- Khi chưa co, điều kiện không kích hoạt co cho biết \(n>m/4\), do đó \(m<4n\).
- Ngay sau khi co, dung lượng mới là \(m/2\), trong khi số phần tử ở khoảng \(m/4\), tức dung lượng mới xấp xỉ hai lần số phần tử.
- Dung lượng luôn cùng bậc với số phần tử đang lưu, ngoại trừ mức dung lượng tối thiểu khi mảng rỗng hoặc rất nhỏ.

Vì vậy, bộ nhớ lưu trữ sau mỗi thao tác là \(O(n)\) khi \(n\) đủ lớn. Tuy nhiên, lúc đổi kích thước, hệ thống có thể tạm thời giữ cả vùng cũ và vùng mới cho đến khi sao chép hoàn tất. Với tăng gấp đôi, đỉnh bộ nhớ tạm thời có thể gần \(m+2m=3m\), vẫn là \(O(m)\), nhưng hằng số đỉnh lớn hơn bộ nhớ sau khi đổi kích thước.

Chính sách giảm dung lượng giúp trả lại bộ nhớ không cần thiết sau một chuỗi xóa đủ dài. Nó không bảo đảm dung lượng bằng đúng số phần tử; vùng trống là phần dự trữ để tránh cấp phát quá thường xuyên.

## 11. So sánh một số chính sách

| Chính sách | Hành vi | Nguy cơ | Nhận xét |
|---|---|---|---|
| Chỉ tăng, không giảm | Tăng khi đầy | Giữ vùng nhớ lớn sau khi xóa nhiều | Thêm khấu hao \(O(1)\), nhưng bộ nhớ có thể phản ánh kích thước cực đại trong quá khứ |
| Tăng gấp đôi, co ở một nửa | Tăng khi đầy, giảm khi dùng không quá nửa | Có thể dao động quanh ngưỡng | Có thể tạo chuỗi thao tác đổi kích thước liên tiếp |
| Tăng gấp đôi, co ở một phần tư | Tăng khi đầy, giảm một nửa khi dùng không quá một phần tư | Cần giữ một phần bộ nhớ dư | Tránh dao động và có chi phí khấu hao \(O(1)\) cho thêm/xóa |
| Tăng theo hệ số nhỏ hơn | Tăng ít mỗi lần | Nhiều lần sao chép hơn, ít bộ nhớ dư hơn | Cần phân tích hệ số tăng và chính sách co tương ứng |

Hệ số tăng lớn làm giảm tần suất sao chép nhưng tăng lượng bộ nhớ dư ngay sau khi tăng. Hệ số tăng nhỏ tiết kiệm vùng trống nhưng có thể làm số lần đổi kích thước tăng. Ngưỡng co quyết định tốc độ thu hồi bộ nhớ và khoảng cách giữa các lần đổi kích thước.

## 12. Trường hợp thao tác hàng loạt

Phân tích ở trên giả định mỗi thao tác thêm hoặc xóa một phần tử. Nếu một lệnh xóa đồng thời một đoạn lớn, số phần tử có thể giảm vượt qua nhiều ngưỡng trong một lần. Một lần co đơn giản xuống một nửa có thể vẫn để dung lượng quá lớn so với số phần tử còn lại.

Có thể xử lý thao tác hàng loạt bằng cách chọn dung lượng mới theo số phần tử còn lại, nhưng cần đặt một mức tối thiểu và duy trì khoảng trống để tránh co lại rồi tăng ngay ở lệnh tiếp theo. Một chính sách khác là co từng nấc cho đến khi đạt điều kiện tải mong muốn. Chi phí của thao tác hàng loạt phải được phân tích theo số phần tử bị dịch chuyển hoặc sao chép trong chính thao tác đó.

Nếu thao tác xóa chỉ bỏ một phần tử nhưng có thể xóa ở giữa mảng, ngoài chi phí đổi kích thước còn có chi phí dịch chuyển các phần tử phía sau. Phân tích khấu hao của cấp phát không loại bỏ chi phí dịch chuyển; hai thành phần cần được cộng riêng.

## 13. Khi nào không nên co mảng tự động?

Không phải cấu trúc nào cũng cần tự giảm dung lượng. Nếu ứng dụng thường xuyên tăng giảm quanh một kích thước lớn và bộ nhớ còn đủ, giữ nguyên vùng đã cấp phát có thể nhanh hơn vì tránh sao chép. Một số thư viện cung cấp thao tác yêu cầu thu gọn tường minh để người gọi quyết định thời điểm.

Co tự động hữu ích khi:

- Dữ liệu có thể giảm lâu dài và vùng nhớ dư gây áp lực đáng kể.
- Kích thước mảng biến động theo tải, nhưng các giai đoạn lớn và nhỏ đủ dài.
- Ứng dụng cần giới hạn bộ nhớ lưu trữ sau khi tải giảm.

Giữ dung lượng có thể phù hợp khi:

- Mảng liên tục được tái sử dụng ở cùng quy mô.
- Đổi kích thước có chi phí lớn do phần tử phức tạp hoặc cần cấp phát vùng liên tục lớn.
- Độ trễ của một thao tác đơn lẻ quan trọng hơn lượng bộ nhớ dư.

Nếu yêu cầu thời gian xấu nhất cho từng thao tác phải nhỏ, mảng động thông thường vẫn có thể không phù hợp vì một lần tăng hoặc co có chi phí tuyến tính. Có thể cân nhắc cấu trúc phân đoạn, vùng nhớ theo khối hoặc chiến lược sao chép tăng dần để giảm đỉnh độ trễ.

## 14. Quy trình phân tích một chính sách co giãn

Khi đánh giá một mảng động hoặc bộ đệm tự tăng giảm dung lượng, hãy lần lượt:

1. **Định nghĩa trạng thái.** Ghi rõ số phần tử \(n\), dung lượng \(m\), dung lượng tối thiểu và điều kiện mảng đầy.
2. **Xác định ngưỡng tăng.** Mảng tăng khi nào và dung lượng mới bằng bao nhiêu lần dung lượng cũ?
3. **Xác định ngưỡng giảm.** Mảng co khi nào, dung lượng mới là bao nhiêu và có giới hạn tối thiểu không?
4. **Kiểm tra khoảng cách ngưỡng.** Sau khi tăng hoặc co, cần bao nhiêu thao tác thêm/xóa trước khi có thể đổi kích thước lần nữa?
5. **Đếm chi phí thực tế.** Gồm thao tác cơ sở, cấp phát, sao chép và dịch chuyển phần tử nếu có.
6. **Chọn phương pháp khấu hao.** Dùng tổng hợp, kế toán hoặc hàm thế năng để chứng minh tổng chi phí trên chuỗi thao tác.
7. **Kiểm tra chuỗi đối kháng.** Thử luân phiên thêm/xóa quanh các ngưỡng và xem có thể kích hoạt sao chép liên tục không.
8. **Tách thời gian và bộ nhớ.** Báo chi phí khấu hao, trường hợp xấu nhất một thao tác, dung lượng dư và đỉnh bộ nhớ tạm.
9. **Nêu giả định.** Đặc biệt ghi rõ thao tác đơn phần tử hay hàng loạt, chi phí cấp phát có được tính và kích thước phần tử có cố định hay không.

## 15. Những lỗi phân tích thường gặp

**Gọi mọi lần thêm là \(O(1)\) trong trường hợp xấu nhất.** Khi mảng đầy, một lần thêm phải sao chép nhiều phần tử và có chi phí \(\Theta(n)\). \(O(1)\) là cận khấu hao trên chuỗi thao tác.

**Dùng cùng ngưỡng cho tăng và giảm.** Nếu co ngay khi mảng vừa đầy một nửa rồi giảm dung lượng còn một nửa, lần thêm kế tiếp có thể làm đầy mảng và tăng lại. Khoảng cách ngưỡng giúp tránh dao động.

**Chỉ phân tích số lần cấp phát, không tính số phần tử sao chép.** Một lần đổi kích thước có thể sao chép \(\Theta(m)\) phần tử. Cần cộng chi phí sao chép, không chỉ đếm số lần gọi cấp phát.

**Cho rằng co dung lượng luôn tiết kiệm thời gian.** Co có thể giảm bộ nhớ nhưng phải cấp phát và sao chép. Nếu tải tăng giảm liên tục, chính sách co không phù hợp có thể làm hiệu năng xấu đi.

**Bỏ qua dung lượng tối thiểu.** Khi mảng rỗng hoặc có rất ít phần tử, co liên tục có thể tạo dung lượng bằng 0 hoặc cấp phát lặp lại. Cần giữ một dung lượng tối thiểu hợp lệ.

**Nhầm chi phí khấu hao với độ trễ từng thao tác.** Một thao tác đổi kích thước vẫn có thể mất tuyến tính. Phân tích khấu hao bảo đảm tổng chi phí trên chuỗi, không bảo đảm mọi thao tác đều nhanh như nhau.

**Bỏ qua thao tác hàng loạt và dịch chuyển khi xóa giữa mảng.** Chính sách ngưỡng giải quyết chi phí cấp phát; nó không tự loại bỏ chi phí dịch chuyển dữ liệu.

## 16. Bài tập tự kiểm tra

### Bài 1. Nhận diện dao động

Một mảng có dung lượng 32. Chính sách tăng gấp đôi khi đầy và giảm một nửa khi số phần tử không vượt quá một nửa dung lượng. Mô tả một chuỗi thao tác ngắn khiến cấu trúc liên tục tăng rồi giảm dung lượng.

**Gợi ý:** Xét trạng thái có 16 phần tử, co về 16 ô, rồi thêm một phần tử.

### Bài 2. Chọn ngưỡng giảm

Mảng tăng gấp đôi khi đầy. Nếu muốn giảm dung lượng còn một nửa, vì sao ngưỡng một phần tư là lựa chọn an toàn hơn ngưỡng một nửa?

**Gợi ý:** Tính tỷ lệ sử dụng ngay sau khi co ở cả hai trường hợp và số lần thêm cần thiết để đầy lại.

### Bài 3. Chi phí khấu hao

Với chính sách tăng gấp đôi và co khi \(n\le m/4\), hãy giải thích vì sao một lần tăng có thể sao chép \(m\) phần tử nhưng chi phí khấu hao vẫn là \(O(1)\).

**Gợi ý:** Tính thay đổi thế năng khi mảng đầy, tăng dung lượng lên \(2m\), rồi thêm một phần tử.

### Bài 4. Hàm thế năng

Cho:

\[
\Phi(n,m)=
\begin{cases}
2n-m, & n\ge m/2,\\
m/2-n, & n<m/2.
\end{cases}
\]

Hãy tính thế năng trước và sau thao tác co từ dung lượng \(m=64\) xuống 32 khi số phần tử giảm còn 16. Giải thích vì sao phần sao chép 16 phần tử được bù bởi thế năng đã tích lũy.

**Gợi ý:** Trước khi xóa kích hoạt co, số phần tử là 17; sau khi xóa và co, dung lượng là 32 và số phần tử là 16.

### Bài 5. Đánh đổi bộ nhớ và thời gian

Một dịch vụ có tải thay đổi theo ngày: ban ngày có hàng trăm nghìn phần tử, ban đêm chỉ còn vài nghìn. Hãy đề xuất chính sách co giãn và nêu hai đại lượng cần theo dõi để đánh giá lựa chọn.

**Gợi ý:** Xem xét ngưỡng co thấp hơn ngưỡng tăng, bộ nhớ dư sau khi co, số lần sao chép và độ trễ ở thao tác đổi kích thước.

## 17. Kết luận

Mảng động có thể tăng dung lượng theo hệ số cố định để đạt chi phí khấu hao \(O(1)\) cho thao tác thêm. Khi cần thu hồi bộ nhớ, ngưỡng giảm phải cách xa ngưỡng tăng để tránh cấp phát và sao chép qua lại. Chính sách tăng gấp đôi khi đầy và giảm một nửa khi số phần tử không vượt quá một phần tư dung lượng tạo khoảng trống sau mỗi lần đổi kích thước.

Với chính sách này, thao tác thêm và xóa có chi phí khấu hao \(O(1)\), dù một lần đổi kích thước riêng lẻ vẫn có thể tốn \(O(n)\). Khi thiết kế cấu trúc co giãn, hãy phân tích đồng thời khoảng cách ngưỡng, tổng chi phí sao chép, bộ nhớ dư, đỉnh cấp phát và độ trễ xấu nhất của một thao tác.
