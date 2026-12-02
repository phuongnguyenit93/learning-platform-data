# Đơn điệu, cực trị và phân tích đồ thị

Đạo hàm cho biết tốc độ biến thiên tại một điểm. Khi kết hợp thông tin đó trên cả một khoảng, ta có thể xác định nơi hàm tăng, giảm, đạt cực trị và thay đổi chiều cong.

Một bản khảo sát đồ thị cần nhiều hơn việc giải phương trình \(f'(x)=0\). Miền xác định có thể bị ngắt, điểm cực trị có thể nằm ở nơi không có đạo hàm, đầu mút có thể quyết định giá trị tối ưu, và một cực tiểu địa phương chưa chắc là giá trị nhỏ nhất trên toàn miền.

Bài học này xây dựng các tiêu chuẩn đạo hàm, cách lập bảng biến thiên và quy trình phân tích đồ thị. Các ví dụ cũng chỉ ra cách chuyển một kết luận giải tích thành lập luận đúng cho mô hình tính toán có ràng buộc.

## 1. Đơn điệu là quan hệ giữa mọi cặp đầu vào

Cho \(I\) là một khoảng nằm trong miền xác định của \(f\).

Hàm **tăng nghiêm ngặt** trên \(I\) nếu:

\[
x_1<x_2\implies f(x_1)<f(x_2)
\qquad\text{với mọi }x_1,x_2\in I.
\]

Hàm **giảm nghiêm ngặt** nếu:

\[
x_1<x_2\implies f(x_1)>f(x_2).
\]

Nếu thay bất đẳng thức đầu ra bằng \(\le\), ta có hàm **không giảm**; thay bằng \(\ge\), ta có hàm **không tăng**.

| Thuật ngữ | So sánh đầu ra khi \(x_1<x_2\) |
|---|---|
| Tăng nghiêm ngặt | \(f(x_1)<f(x_2)\) |
| Không giảm | \(f(x_1)\le f(x_2)\) |
| Giảm nghiêm ngặt | \(f(x_1)>f(x_2)\) |
| Không tăng | \(f(x_1)\ge f(x_2)\) |

Hàm hằng vừa không tăng vừa không giảm, nhưng không tăng hay giảm nghiêm ngặt trên một khoảng có nhiều điểm.

Một bảng mẫu hữu hạn trông có thứ tự chưa chứng minh tính đơn điệu. Định nghĩa yêu cầu đúng với mọi cặp đầu vào trong khoảng.

## 2. Dấu đạo hàm và đơn điệu

Giả sử \(f\) khả vi trên một khoảng mở \(I\). Ta có:

\[
\boxed{f'(x)\ge0\text{ trên }I\implies f\text{ không giảm trên }I,}
\]

\[
\boxed{f'(x)\le0\text{ trên }I\implies f\text{ không tăng trên }I.}
\]

Các điều kiện mạnh hơn cho đơn điệu nghiêm ngặt:

\[
f'(x)>0\text{ tại mọi }x\in I\implies f\text{ tăng nghiêm ngặt},
\]

\[
f'(x)<0\text{ tại mọi }x\in I\implies f\text{ giảm nghiêm ngặt}.
\]

Nếu khoảng xét chứa đầu mút, cần bảo đảm tính liên tục thích hợp tại đầu mút để nối kết luận trên phần trong với giá trị ở biên.

### 2.1. Lý do qua định lý giá trị trung bình

Chọn \(x_1<x_2\) bất kỳ trong \(I\). Hàm liên tục trên \([x_1,x_2]\), khả vi trên \((x_1,x_2)\), nên tồn tại \(c\in(x_1,x_2)\) sao cho:

\[
f(x_2)-f(x_1)=f'(c)(x_2-x_1).
\]

Vì \(x_2-x_1>0\), dấu của hiệu giá trị được xác định bởi dấu của \(f'(c)\). Đây là cầu nối từ tốc độ tại điểm sang quan hệ tăng giảm trên khoảng.

Nếu \(f'=0\) trên cả một khoảng, hiệu trên bằng 0 với mọi cặp điểm, nên hàm hằng trên khoảng đó.

### 2.2. Đạo hàm dương là điều kiện đủ, không phải điều kiện cần

Hàm \(f(x)=x^3\) tăng nghiêm ngặt trên \(\mathbb R\), nhưng \(f'(0)=0\). Vì vậy không thể khẳng định hàm tăng nghiêm ngặt thì đạo hàm phải dương tại mọi điểm.

Với một hàm không giảm và khả vi tại điểm trong, đạo hàm tại điểm đó không âm. Tuy nhiên, dấu bằng 0 vẫn có thể xuất hiện mà không tạo đoạn hằng.

Điều kiện \(f'(a)>0\) tại một điểm riêng lẻ cũng không thay thế điều kiện dấu trên cả khoảng. Muốn kết luận đơn điệu trên khoảng, phải kiểm tra đúng phạm vi.

## 3. Miền bị ngắt phải được chia đúng

Xét:

\[
f(x)=\frac1x,
\qquad D=\mathbb R\setminus\{0\}.
\]

Ta có:

\[
f'(x)=-\frac1{x^2}<0
\qquad(x\ne0).
\]

Hàm giảm nghiêm ngặt trên từng khoảng \((-\infty,0)\) và \((0,+\infty)\). Nhưng không thể nói hàm giảm nghiêm ngặt trên toàn bộ \(D\) theo phép so sánh mọi cặp đầu vào: \(-1<1\), trong khi \(f(-1)=-1<f(1)=1\).

Định lý giá trị trung bình không áp dụng trên đoạn \([-1,1]\), vì hàm không được xác định tại 0. Đây là lý do khoảng, miền và điểm bị loại phải xuất hiện trước bước xét dấu.

Khi lập bảng biến thiên, một điểm không thuộc miền là ranh giới giữa các phần khảo sát, không phải một giá trị hàm có thể dùng để nối hai nhánh.

## 4. Cực trị địa phương và cực trị toàn cục

Cho \(a\in D\).

Điểm \(a\) là một **điểm cực tiểu địa phương** nếu tồn tại \(\delta>0\) sao cho:

\[
f(a)\le f(x)
\qquad\text{với mọi }x\in D\cap(a-\delta,a+\delta).
\]

Đối với cực đại địa phương, đổi thành \(f(a)\ge f(x)\). Nếu bất đẳng thức nghiêm ngặt với mọi \(x\ne a\) đủ gần, cực trị đó là nghiêm ngặt.

Ngược lại, \(a\) là điểm đạt **giá trị nhỏ nhất toàn cục** nếu:

\[
\boxed{f(a)\le f(x)\qquad\text{với mọi }x\in D.}
\]

Giá trị lớn nhất toàn cục được định nghĩa tương tự với \(\ge\).

### 4.1. Điểm và giá trị là hai đối tượng

Nếu \(a\) là điểm cực tiểu, thì \(f(a)\) là giá trị cực tiểu. Trên đồ thị, điểm tương ứng là \((a,f(a))\).

Một giá trị nhỏ nhất có thể được đạt tại nhiều đầu vào. Ví dụ \(f(x)=(x^2-1)^2\) có giá trị nhỏ nhất bằng 0 tại cả \(x=-1\) và \(x=1\).

### 4.2. Quy ước về điểm biên

Định nghĩa bằng lân cận tương đối với \(D\) ở trên cho phép xét cực trị tại đầu mút. Trong nhiều bài khảo sát nhập môn, tên “cực trị” được dành cho các điểm trong, còn đầu mút được xét riêng khi tìm giá trị lớn nhất, nhỏ nhất.

Bài này sẽ nêu rõ khi đang phân loại điểm trong và khi đang so sánh các đầu mút. Các tiêu chuẩn đạo hàm tại điểm trong không được áp dụng máy móc cho đầu mút.

### 4.3. Địa phương không quyết định toàn cục

Một đáy trong một vùng nhỏ có thể cao hơn nhiều vùng khác của đồ thị. Vì vậy cực tiểu địa phương chỉ so sánh với các điểm đủ gần, không bảo đảm là giá trị nhỏ nhất trên toàn miền.

Trên một đoạn hàm hằng, theo định nghĩa không nghiêm ngặt, mỗi điểm trong đều vừa là cực đại vừa là cực tiểu địa phương. Nếu cần loại trường hợp này, phải dùng khái niệm cực trị nghiêm ngặt.

## 5. Điều kiện cần của cực trị trong: định lý Fermat

Nếu \(a\) là điểm trong của miền, \(f\) có cực trị địa phương tại \(a\) và khả vi tại đó, thì:

\[
\boxed{f'(a)=0.}
\]

Để hiểu trường hợp cực tiểu, gần \(a\) có \(f(a+h)-f(a)\ge0\). Với \(h>0\), thương sai phân không âm; với \(h<0\), thương sai phân không dương. Nếu hai phía có cùng một giới hạn hữu hạn, giới hạn đó chỉ có thể bằng 0.

Cực đại được lập luận tương tự.

### 5.1. Điều kiện cần chưa đủ

Hàm \(f(x)=x^3\) có \(f'(0)=0\) nhưng không có cực trị tại 0. Đồ thị vẫn đi từ giá trị âm sang dương qua điểm đó.

Hàm \(f(x)=|x|\) có cực tiểu tại 0 nhưng không có đạo hàm tại đó. Điều này không mâu thuẫn với Fermat, vì giả thiết khả vi không thỏa.

Hàm \(f(x)=x\) trên \([0,1]\) đạt giá trị nhỏ nhất tại đầu mút 0, dù đạo hàm phải bằng 1. Điểm 0 không là điểm trong, nên Fermat không áp dụng.

### 5.2. Điểm tới hạn là ứng viên, không phải kết luận

Trong bài này, một điểm tới hạn là một điểm **thuộc miền xác định và nằm trong miền**, tại đó \(f'=0\) hoặc đạo hàm không tồn tại.

Các điểm tới hạn là ứng viên cực trị trong. Một nghiệm của mẫu bị loại khỏi miền, như 0 đối với \(1/x\), không phải điểm cực trị hay điểm tới hạn theo định nghĩa này.

Khi tìm giá trị lớn nhất, nhỏ nhất trên một đoạn, còn phải thêm hai đầu mút vào danh sách so sánh.

## 6. Tiêu chuẩn đổi dấu của đạo hàm

Giả sử \(f\) liên tục tại \(c\), khả vi ở hai phía đủ gần \(c\), và \(c\) là điểm trong. Xét dấu của \(f'\):

| Dấu bên trái \(c\) | Dấu bên phải \(c\) | Kết luận |
|---|---|---|
| Dương | Âm | Cực đại địa phương nghiêm ngặt |
| Âm | Dương | Cực tiểu địa phương nghiêm ngặt |
| Dương | Dương | Không có cực trị tại \(c\) |
| Âm | Âm | Không có cực trị tại \(c\) |

Tính liên tục tại \(c\) kết nối giá trị của hai nhánh với chính \(f(c)\). Nếu tự thay giá trị hàm tại \(c\) bằng một số khác làm hàm gián đoạn, chỉ nhìn dấu đạo hàm ở hai phía không còn đủ dùng tiêu chuẩn này.

### Ví dụ không cần đạo hàm tại điểm

Với \(f(x)=|x|\), ta có \(f'=-1\) bên trái 0, \(f'=1\) bên phải 0; hàm liên tục tại 0. Dấu đổi từ âm sang dương, nên 0 là điểm cực tiểu dù không có đạo hàm tại đó.

### Ví dụ điểm dừng nhưng không cực trị

Với \(f(x)=x^3\), đạo hàm \(3x^2\) dương ở cả hai phía của 0. Đạo hàm bằng 0 tại 0 nhưng không đổi dấu, nên không có cực trị.

Nếu dấu đạo hàm dao động phức tạp quanh điểm hoặc không có những khoảng mang dấu cố định như bảng, tiêu chuẩn đơn giản này chưa cho kết luận. Khi đó cần quay lại định nghĩa hoặc dùng lập luận khác.

## 7. Tiêu chuẩn đạo hàm cấp hai

Giả sử \(f\) có đạo hàm cấp hai liên tục trong một lân cận của \(c\) và \(f'(c)=0\). Khi đó:

\[
\boxed{f''(c)>0\implies c\text{ là điểm cực tiểu địa phương},}
\]

\[
\boxed{f''(c)<0\implies c\text{ là điểm cực đại địa phương}.}
\]

Đây là những giả thiết đủ thuận tiện để áp dụng tiêu chuẩn. Trực giác là đạo hàm cấp hai dương làm độ dốc tăng qua 0, còn đạo hàm cấp hai âm làm độ dốc giảm qua 0.

Nếu \(f''(c)=0\), phép thử không kết luận được:

| Hàm tại \(c=0\) | \(f'(0)\) | \(f''(0)\) | Kết quả |
|---|---:|---:|---|
| \(x^4\) | 0 | 0 | Cực tiểu |
| \(-x^4\) | 0 | 0 | Cực đại |
| \(x^3\) | 0 | 0 | Không có cực trị |

Không được diễn giải “phép thử không kết luận” thành “không có cực trị”. Có thể quay lại bảng dấu \(f'\) hoặc so sánh trực tiếp giá trị hàm.

## 8. Độ cong và điểm uốn

Đạo hàm cấp nhất mô tả độ dốc; đạo hàm cấp hai mô tả sự thay đổi của độ dốc.

Trong bài này, dùng quy ước **lồi, hay cong lên**, theo nghĩa đồ thị nằm không cao hơn đoạn dây nối hai điểm của nó. Cụ thể, trên một khoảng:

\[
f(\theta x+(1-\theta)y)
\le\theta f(x)+(1-\theta)f(y),
\qquad0\le\theta\le1.
\]

Nếu hàm hai lần khả vi, \(f''\ge0\) trên khoảng là tiêu chuẩn cho tính lồi. Khi \(f''\le0\), bất đẳng thức đảo chiều và hàm lõm, hay cong xuống. Dấu nghiêm ngặt cho hình dạng nghiêm ngặt tương ứng.

Một **điểm uốn** trong các ví dụ trơn là nơi đồ thị chuyển từ cong lên sang cong xuống hoặc ngược lại. Cần kiểm tra sự đổi chiều cong, không chỉ giải \(f''(x)=0\).

Ví dụ:

- Với \(f(x)=x^3\), \(f''(x)=6x\) đổi dấu tại 0, nên \((0,0)\) là điểm uốn.
- Với \(f(x)=x^4\), \(f''(x)=12x^2\ge0\) ở cả hai phía, nên 0 không là điểm uốn dù \(f''(0)=0\).

Điểm uốn không nhất thiết là điểm dừng. Chẳng hạn với \(f(x)=x^3-3x\), điểm uốn tại 0 có \(f'(0)=-3\), khác 0.

Các thuật ngữ về cong có thể được trình bày theo hình ảnh khác nhau trong tài liệu; bất đẳng thức định nghĩa và dấu \(f''\) giúp giữ rõ cách hiểu.

## 9. Tìm giá trị lớn nhất, nhỏ nhất trên một đoạn

Nếu \(f\) liên tục trên đoạn đóng, bị chặn \([a,b]\), định lý giá trị cực trị bảo đảm hàm đạt cả giá trị lớn nhất lẫn nhỏ nhất trên đoạn.

Một quy trình thường dùng là:

1. Tìm các điểm trong \((a,b)\) có \(f'(x)=0\).
2. Thêm các điểm trong đoạn mà hàm được xác định nhưng không có đạo hàm.
3. Thêm hai đầu mút \(a,b\).
4. Tính và so sánh các giá trị hàm tại toàn bộ ứng viên.

Với bài toán có hữu hạn ứng viên, so sánh trực tiếp là cách hoàn tất kết luận toàn cục. Nếu có vô hạn điểm tới hạn, không thể mặc định biến quy trình thành một danh sách hữu hạn; cần lập luận về cấu trúc của hàm.

### 9.1. Vì sao các giả thiết quan trọng?

Hàm \(f(x)=x\) trên khoảng mở \((0,1)\) không đạt giá trị nhỏ nhất hay lớn nhất. Hai số 0 và 1 là các biên của tập giá trị nhưng không được đạt.

Ngay cả trên \([0,1]\), nếu định nghĩa \(f(x)=x\) khi \(x<1\), \(f(1)=0\), hàm không có giá trị lớn nhất. Tính liên tục đã bị mất tại 1.

Trên miền không bị chặn, hàm vẫn có thể có cực trị toàn cục, như \(x^2\) đạt giá trị nhỏ nhất 0 trên \(\mathbb R\); chỉ là không còn bảo đảm tự động từ định lý trên.

Cần phân biệt một cận trên với giá trị lớn nhất: giá trị lớn nhất phải thực sự được đạt tại một đầu vào thuộc miền.

## 10. Quy trình khảo sát đồ thị

Một bản khảo sát có thể đi theo thứ tự sau:

1. Xác định miền và các điểm bị loại.
2. Kiểm tra đối xứng nếu có ích, rồi tìm giao điểm với các trục.
3. Xét giới hạn ở biên miền và ở vô cực khi cần.
4. Tính đạo hàm cấp nhất, tìm các điểm dừng và điểm không khả vi thuộc miền.
5. Chia miền thành các khoảng và xét dấu đạo hàm.
6. Lập bảng biến thiên, phân loại cực trị địa phương.
7. Nếu cần hình dạng chi tiết, xét đạo hàm cấp hai và điểm uốn.
8. Xác định các tiệm cận thích hợp.
9. Ghép thông tin để phác đồ thị, ghi rõ điểm được lấy hoặc bị loại.
10. Nếu có mục tiêu toàn cục hoặc ràng buộc, hoàn tất bước so sánh trên đúng miền đó.

### 10.1. Một số loại tiệm cận

Đường \(x=a\) là tiệm cận đứng nếu ít nhất một giới hạn một phía của \(f(x)\) tại \(a\) tiến tới \(+\infty\) hoặc \(-\infty\).

Đường \(y=L\) là tiệm cận ngang về một phía vô cực nếu \(f(x)\to L\) về phía đó.

Đường \(y=mx+b\), với \(m\ne0\), là tiệm cận xiên nếu:

\[
f(x)-(mx+b)\to0
\]

về phía vô cực đang xét.

Một nghiệm của mẫu không tự động tạo tiệm cận đứng. Với \((x^2-1)/(x-1)\), điểm 1 bị loại nhưng giới hạn bằng 2, nên đó là một lỗ của đồ thị, không phải tiệm cận đứng.

Tiệm cận là thông tin giới hạn; đồ thị vẫn có thể cắt một tiệm cận ngang hoặc xiên ở những đầu vào hữu hạn.

## 11. Ví dụ đầy đủ: hàm bậc ba

Xét:

\[
f(x)=x^3-3x.
\]

### 11.1. Miền, đối xứng và nghiệm

Miền là \(\mathbb R\). Vì \(f(-x)=-f(x)\), đồ thị đối xứng qua gốc.

Giải \(f(x)=0\):

\[
x(x^2-3)=0
\implies x=-\sqrt3,0,\sqrt3.
\]

Giao với trục tung là \((0,0)\).

### 11.2. Đạo hàm và bảng biến thiên

\[
f'(x)=3x^2-3=3(x-1)(x+1).
\]

Các điểm dừng là \(x=-1,1\). Xét dấu:

| Vị trí | \((-\infty,-1)\) | \(-1\) | \((-1,1)\) | 1 | \((1,+\infty)\) |
|---|---|---|---|---|---|
| \(f'(x)\) | + | 0 | - | 0 | + |
| Biến thiên | Tăng | \(f(-1)=2\) | Giảm | \(f(1)=-2\) | Tăng |
| Phân loại | | Cực đại địa phương | | Cực tiểu địa phương | |

Các giới hạn:

\[
\lim_{x\to-\infty}f(x)=-\infty,
\qquad\lim_{x\to+\infty}f(x)=+\infty.
\]

Do đó hai cực trị địa phương không là giá trị lớn nhất, nhỏ nhất trên toàn \(\mathbb R\). Hàm không bị chặn trên và không bị chặn dưới.

### 11.3. Độ cong

\[
f''(x)=6x.
\]

Đồ thị cong xuống trên \((-\infty,0)\), cong lên trên \((0,+\infty)\), có điểm uốn \((0,0)\).

Hình dưới chỉ hiển thị một cửa sổ của đồ thị; miền xác định vẫn là toàn \(\mathbb R\).

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 440 340" role="img" aria-labelledby="cubic-title cubic-desc">
  <title id="cubic-title">Đồ thị hàm x lập phương trừ ba x</title>
  <desc id="cubic-desc">Đồ thị có cực đại địa phương tại âm một, hai, cực tiểu địa phương tại một, âm hai, và điểm uốn tại gốc. Hai phía tiếp tục không bị chặn.</desc>
  <rect width="440" height="340" fill="#ffffff"/>
  <g stroke="#dbe2ea" stroke-width="1">
    <path d="M100 60V290M150 60V290M250 60V290M300 60V290M80 110H320M80 230H320"/>
  </g>
  <g stroke="#334155" stroke-width="1.5" fill="none">
    <path d="M65 170H345M200 305V35M340 166L345 170L340 174M196 40L200 35L204 40"/>
  </g>
  <path d="M100 230C166.666667 -130 233.333333 470 300 110" fill="none" stroke="#2563eb" stroke-width="3"/>
  <g fill="#dc2626"><circle cx="150" cy="110" r="4"/><circle cx="250" cy="230" r="4"/></g>
  <circle cx="200" cy="170" r="3" fill="#059669"/>
  <g fill="#334155" font-family="sans-serif" font-size="13">
    <text x="96" y="190">−2</text><text x="145" y="190">−1</text><text x="252" y="190">1</text><text x="300" y="190">2</text>
    <text x="181" y="114">2</text><text x="176" y="234">−2</text><text x="351" y="174">x</text><text x="209" y="35">y</text>
    <text x="62" y="90" fill="#dc2626">Cực đại (−1, 2)</text><text x="264" y="254" fill="#dc2626">Cực tiểu (1, −2)</text>
    <text x="208" y="154" fill="#059669">Điểm uốn (0, 0)</text><text x="145" y="322" fill="#2563eb">y = x³ − 3x</text>
  </g>
</svg>

### 11.4. Nếu đổi miền thành một đoạn

Xét cùng công thức trên \([-2,2]\). Các ứng viên cho giá trị lớn nhất, nhỏ nhất là \(-2,-1,1,2\). Tính:

\[
f(-2)=-2,\quad f(-1)=2,\quad f(1)=-2,\quad f(2)=2.
\]

Vậy trên đoạn này:

- Giá trị lớn nhất bằng 2, đạt tại \(x=-1\) và \(x=2\).
- Giá trị nhỏ nhất bằng -2, đạt tại \(x=-2\) và \(x=1\).

Công thức không đổi, nhưng kết luận toàn cục đổi vì miền đã đổi. Việc bỏ qua đầu mút còn làm thiếu các điểm đạt giá trị tối ưu.

## 12. Ví dụ miền bị ngắt: x cộng nghịch đảo của x

Xét:

\[
g(x)=x+\frac1x,
\qquad D=\mathbb R\setminus\{0\}.
\]

Ta có:

\[
g'(x)=1-\frac1{x^2}=\frac{x^2-1}{x^2}.
\]

Mẫu dương khi \(x\ne0\), nên dấu do \(x^2-1\) quyết định. Nhưng vẫn phải chia bảng tại 0 vì hàm không xác định ở đó.

| Khoảng | \((-\infty,-1)\) | \((-1,0)\) | \((0,1)\) | \((1,+\infty)\) |
|---|---|---|---|---|
| Dấu \(g'\) | + | - | - | + |
| Biến thiên | Tăng | Giảm | Giảm | Tăng |

Tại \(x=-1\), dấu đổi từ dương sang âm: cực đại địa phương bằng \(g(-1)=-2\).

Tại \(x=1\), dấu đổi từ âm sang dương: cực tiểu địa phương bằng \(g(1)=2\).

Không có mâu thuẫn khi một giá trị cực đại địa phương bằng -2 lại nhỏ hơn một giá trị cực tiểu địa phương bằng 2. Hai khái niệm chỉ so sánh trong lân cận riêng của từng điểm.

Các giới hạn ở điểm bị loại:

\[
\lim_{x\to0^-}g(x)=-\infty,
\qquad\lim_{x\to0^+}g(x)=+\infty.
\]

Vì vậy \(x=0\) là tiệm cận đứng. Đồng thời:

\[
g(x)-x=\frac1x\to0
\qquad(x\to\pm\infty),
\]

nên \(y=x\) là tiệm cận xiên ở cả hai phía.

Trên toàn \(D\), hàm không có giá trị lớn nhất hay nhỏ nhất. Nếu chỉ xét nhánh \((0,+\infty)\), giá trị nhỏ nhất là 2 tại 1. Nếu chỉ xét nhánh âm, giá trị lớn nhất là -2 tại -1.

Ví dụ này nhấn mạnh rằng một bảng biến thiên phải ghi đúng miền đang được tối ưu hóa, thay vì chỉ liệt kê các điểm dừng.

## 13. Một bài toán tối ưu có ràng buộc

Giả sử một mô hình chi phí liên tục được cho bởi:

\[
C(x)=x+\frac5x,
\qquad x>0.
\]

Hai phần có chiều biến thiên ngược nhau: tăng \(x\) làm phần thứ nhất tăng, còn phần thứ hai giảm.

Tính:

\[
C'(x)=1-\frac5{x^2}.
\]

Điểm dừng hợp lệ là \(x=\sqrt5\). Trên miền dương:

\[
C'(x)<0\quad\text{khi }0<x<\sqrt5,
\]

\[
C'(x)>0\quad\text{khi }x>\sqrt5.
\]

Hàm giảm rồi tăng, nên \(x=\sqrt5\) là điểm cực tiểu và cũng là điểm đạt giá trị nhỏ nhất trên toàn miền dương. Giá trị đó là:

\[
C(\sqrt5)=2\sqrt5.
\]

Có thể đối chiếu bằng bất đẳng thức:

\[
x+\frac5x\ge2\sqrt5,
\qquad x>0,
\]

với dấu bằng đúng khi \(x=\sqrt5\).

### 13.1. Nếu biến thực ra phải là số nguyên

Nếu bài toán chỉ cho phép \(n\) là số nguyên dương, \(\sqrt5\) không là một lựa chọn hợp lệ. Vì đã chứng minh hàm giảm rồi tăng, chỉ cần so hai số nguyên kề nghiệm liên tục:

\[
C(2)=\frac92=4.5,
\qquad C(3)=\frac{14}3\approx4.667.
\]

Nghiệm nguyên tốt nhất là \(n=2\). Không chỉ ghi nghiệm giải tích rồi bỏ qua ràng buộc.

Lập luận so hai số nguyên kề dựa vào tính đơn điệu ở hai phía. Với một hàm nhiều cực trị hoặc thêm ràng buộc khác, không có bảo đảm chung rằng chỉ làm tròn một điểm dừng sẽ cho nghiệm toàn cục.

## 14. Tính toán số và cách đọc kết quả

Một công cụ tìm nghiệm \(f'(x)=0\) chỉ tìm điểm dừng theo phương pháp và điểm khởi đầu đã dùng. Kết quả đó còn cần được đặt vào miền và phân loại.

Các kiểm tra có ý nghĩa gồm:

- Điểm tìm được có thuộc miền và thỏa ràng buộc không?
- Hàm có liên tục, khả vi tại điểm đó theo tiêu chuẩn đang dùng không?
- Dấu đạo hàm ở hai phía hoặc đạo hàm cấp hai cho kết luận gì?
- Có điểm không khả vi, đầu mút hoặc nhánh miền nào bị bỏ sót không?
- Mục tiêu yêu cầu cực trị địa phương hay tối ưu toàn cục?

Khi đạo hàm được xấp xỉ bằng sai phân, một giá trị gần 0 có thể chịu ảnh hưởng của bước lấy mẫu và sai số làm tròn. Cần dùng thang đo, dung sai và các phép đối chiếu phù hợp thay vì xem mọi số nhỏ là nghiệm chính xác.

Tương tự, đồ thị được lấy từ hữu hạn điểm có thể bỏ sót một cực trị hẹp hoặc nối qua một điểm bị loại. Hình vẽ hỗ trợ phát hiện hành vi, còn miền, dấu đạo hàm và giới hạn mới làm rõ các kết luận về toàn bộ khoảng.

Trong các mô hình chi phí, đơn vị và miền của biến cũng quan trọng. Một nghiệm âm của phương trình đạo hàm có thể hoàn toàn không liên quan nếu biến là kích thước hoặc thời lượng dương.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Đạo hàm dương tại một điểm chứng minh hàm tăng trên cả khoảng | Cần thông tin dấu trên khoảng. |
| Hàm tăng nghiêm ngặt thì đạo hàm luôn dương | Đạo hàm có thể bằng 0 tại một số điểm, như x³ tại 0. |
| Đạo hàm cùng dấu trên miền bị ngắt đủ cho đơn điệu toàn miền | Tiêu chuẩn áp dụng trên các khoảng phù hợp; phải xét điểm ngắt. |
| Mọi nghiệm f′ = 0 là cực trị | Cần phân loại; x³ tại 0 là phản ví dụ. |
| Cực trị chỉ có thể xuất hiện nơi f′ = 0 | Có thể xuất hiện tại điểm không khả vi hoặc đầu mút. |
| Điểm bị loại khỏi miền là điểm cực trị | Hàm phải có giá trị tại điểm đạt cực trị. |
| Cực tiểu địa phương là giá trị nhỏ nhất | Địa phương chỉ so sánh với các điểm đủ gần. |
| f″ = 0 nghĩa không có cực trị | Phép thử cấp hai không kết luận; x⁴ có cực tiểu tại 0. |
| f″ = 0 luôn là điểm uốn | Cần kiểm tra đổi chiều cong. |
| Mẫu bằng 0 luôn tạo tiệm cận đứng | Có thể chỉ là một lỗ có giới hạn hữu hạn. |
| Bỏ đầu mút khi tối ưu trên đoạn | Đầu mút có thể đạt giá trị tối ưu hoặc cùng đạt với điểm trong. |
| Hàm có cận thì tự đạt giá trị lớn nhất, nhỏ nhất | Biên của tập giá trị có thể không được đạt. |
| Làm tròn một điểm dừng luôn giải được bài toán nguyên | Cần dựa vào tính chất của hàm và so sánh các ứng viên hợp lệ. |

## 16. Bài tập tự kiểm tra

### Bài 1: Tìm khoảng đơn điệu

Cho \(f(x)=x^2-4x+1\). Tìm các khoảng tăng, giảm và cực trị.

**Đối chiếu:** \(f'(x)=2x-4\). Hàm giảm trên \((-\infty,2)\), tăng trên \((2,+\infty)\). Điểm \(x=2\) đạt cực tiểu và giá trị nhỏ nhất toàn cục \(f(2)=-3\).

### Bài 2: Điểm dừng không cực trị

Với \(f(x)=x^3+2\), phân loại điểm \(x=0\).

**Đối chiếu:** \(f'=3x^2\) dương ở cả hai phía 0. Điểm 0 là điểm dừng nhưng không là cực trị; điểm đồ thị \((0,2)\) là điểm uốn vì \(f''=6x\) đổi dấu.

### Bài 3: Không có đạo hàm nhưng có cực trị

Hàm \(f(x)=|x-2|\) có giá trị nhỏ nhất ở đâu? Điều đó có mâu thuẫn với định lý Fermat không?

**Đối chiếu:** Giá trị nhỏ nhất bằng 0 tại \(x=2\). Hàm không khả vi tại 2, nên không thỏa giả thiết để dùng Fermat.

### Bài 4: Tối ưu trên đoạn

Tìm giá trị lớn nhất, nhỏ nhất của \(f(x)=x^2-4x+1\) trên \([0,5]\).

**Đối chiếu:** Các ứng viên là 0, 2, 5. Giá trị tương ứng 1, -3, 6. Giá trị nhỏ nhất là -3 tại 2, lớn nhất là 6 tại 5.

### Bài 5: Phép thử cấp hai chưa đủ

Với \(f(x)=x^4\), biết \(f'(0)=f''(0)=0\). Có thể dùng dữ kiện đó để kết luận không có cực trị không?

**Đối chiếu:** Không. Dùng \(x^4\ge0=f(0)\), hoặc dấu \(f'=4x^3\) đổi từ âm sang dương, để kết luận cực tiểu tại 0.

### Bài 6: Điểm bị loại

Với \(f(x)=1/(x-1)\), điểm 1 có phải một ứng viên cực trị không? Hàm đơn điệu ở đâu?

**Đối chiếu:** Điểm 1 không thuộc miền nên không là điểm cực trị. Đạo hàm âm trên từng khoảng \((-\infty,1)\), \((1,+\infty)\), nên hàm giảm trên từng khoảng đó.

### Bài 7: Cận và giá trị đạt được

Hàm \(f(x)=x\) trên \((0,1]\) có giá trị lớn nhất và nhỏ nhất không?

**Đối chiếu:** Có giá trị lớn nhất 1 tại \(x=1\), không có giá trị nhỏ nhất. Số 0 là cận dưới đúng nhưng không được đạt.

### Bài 8: So sánh nghiệm liên tục và nghiệm nguyên

Xét \(C(x)=x+8/x\) trên \(x>0\). Tìm nghiệm tối ưu liên tục và nghiệm tối ưu nếu đầu vào phải là số nguyên dương.

**Đối chiếu:** \(C'=1-8/x^2\), nên nghiệm liên tục là \(\sqrt8\). Hàm giảm trước, tăng sau điểm này. So \(C(2)=6\), \(C(3)=17/3\), được nghiệm nguyên \(n=3\).

## 17. Những điều cần nắm vững

Dấu đạo hàm cho phép suy ra đơn điệu trên những khoảng thỏa điều kiện áp dụng. Miền bị ngắt phải được chia rõ; một kết luận trên từng nhánh không tự trở thành kết luận theo mọi cặp điểm trên toàn miền.

Điểm dừng, điểm không khả vi và đầu mút là những đối tượng cần xét khi tìm cực trị, nhưng mỗi ứng viên vẫn phải được phân loại. Định lý Fermat chỉ là điều kiện cần cho cực trị trong có đạo hàm; dấu đạo hàm hoặc phép thử cấp hai thích hợp mới hỗ trợ kết luận đủ.

Một khảo sát đầy đủ kết hợp miền, giới hạn, bảng biến thiên, độ cong và các giá trị cần so sánh. Khi dùng kết quả để tối ưu một mô hình, phải phân biệt địa phương với toàn cục và giữ nguyên các ràng buộc đầu vào, đặc biệt khi biến thực chỉ là một mở rộng của bài toán rời rạc.