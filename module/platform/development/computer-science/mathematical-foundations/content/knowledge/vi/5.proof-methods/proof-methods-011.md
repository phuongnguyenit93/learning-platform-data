# Tách bổ đề và tổ chức chuỗi lập luận

Một chứng minh dài thường chứa nhiều công việc khác nhau: khai triển định nghĩa, thiết lập một tính chất phụ, dùng tính chất đó ở nhiều chỗ rồi ghép các kết quả để đạt mục tiêu chính. Nếu tất cả được viết trong một đoạn, người đọc khó thấy bước nào phục vụ điều gì và điều kiện nào đang được sử dụng.

Tách bổ đề giúp biến lập luận thành những phần có trách nhiệm rõ ràng. Mỗi bổ đề nhận một số giả thiết và cung cấp một kết luận đã được chứng minh. Chứng minh chính có thể dùng kết luận đó mà không phải lặp lại toàn bộ chi tiết.

Trong chương **Phương pháp chứng minh**, kỹ năng này phục vụ cả toán học lẫn khoa học máy tính: tổ chức một chứng minh về tập hợp, quan hệ hoặc số học cũng có nhiều điểm tương tự việc chia một chương trình thành các hàm có hợp đồng rõ ràng. Mục tiêu là làm các phụ thuộc có thể kiểm tra được và giữ cho chuỗi lập luận không có vòng tròn.

## 1. Bổ đề là gì?

**Bổ đề** là một mệnh đề được chứng minh để hỗ trợ một kết quả khác. Tên gọi nói lên vai trò của mệnh đề trong phần trình bày, không làm giảm yêu cầu về tính đúng đắn.

Có thể gặp các tên gọi:

| Tên gọi | Vai trò thường gặp |
|---|---|
| Định lý | Kết quả chính hoặc kết quả có ý nghĩa nổi bật |
| Mệnh đề | Một kết quả được phát biểu và chứng minh |
| Bổ đề | Kết quả phụ dùng trong chứng minh khác |
| Hệ quả | Kết quả rút ra tương đối trực tiếp từ kết quả đã có |

Một bổ đề có thể khó hơn định lý mà nó hỗ trợ. Cũng có bổ đề về sau được dùng rộng rãi và trở thành kết quả quan trọng độc lập. Dù gọi tên thế nào, vẫn cần nêu đúng miền, giả thiết và kết luận.

## 2. Mỗi bổ đề cần một phát biểu đủ rõ để sử dụng độc lập

Xét bổ đề:

> Với \(d\) là số nguyên dương, \(x,y,u,v\in\mathbb Z\), nếu \(d\mid x\) và \(d\mid y\) thì \(d\mid(ux+vy)\).

Người đọc xác định được:

- Miền của từng biến.
- Hai điều kiện chia hết cần có.
- Các hệ số \(u,v\) có thể là bất kỳ số nguyên nào, kể cả số âm.
- Kết luận cụ thể mà bổ đề cung cấp.

Viết ngắn thành “một ước chung chia hết mọi tổ hợp” có thể gợi đúng ý, nhưng chưa đủ rõ nếu không biết “tổ hợp” là tổ hợp gì và hệ số thuộc miền nào.

Có thể xem phát biểu bổ đề như một hợp đồng:

\[
\text{Giả thiết được đáp ứng}
\quad\Longrightarrow\quad
\text{Kết luận được phép sử dụng}.
\]

Khi áp dụng, phải kiểm tra đầy đủ giả thiết. Không được chỉ nhận ra một từ khóa giống nhau rồi dùng kết luận.

### 2.1. Biến địa phương không tự trở thành dữ kiện bên ngoài

Trong chứng minh bổ đề, ta có thể đặt \(x=dp\), \(y=dq\). Các biến \(p,q\) phục vụ chứng minh đó. Chứng minh chính chỉ được dùng những gì phát biểu bổ đề bảo đảm, trừ khi bổ đề đã nêu thêm thông tin về chúng.

Nếu một nhân chứng cụ thể cần được dùng ở bước sau, nên đưa tính chất cần thiết của nhân chứng vào kết luận, thay vì để người đọc phải tìm lại một chi tiết ngầm trong phần chứng minh.

### 2.2. Tránh biến tự do ngoài ý định

Một câu như “với mọi \(x\), \(R(x,y)\) đúng” vẫn chưa cho biết \(y\) là đối tượng nào nếu ngữ cảnh không xác định. Khi đưa một nhận xét thành bổ đề độc lập, cần kiểm tra lại các biến vốn được hiểu ngầm trong chứng minh lớn.

Có thể \(y\) là một tham số tùy ý, một hằng cố định hoặc một đối tượng tồn tại phụ thuộc vào \(x\). Ba vai trò đó cần các cách phát biểu khác nhau.

## 3. Tách mục tiêu theo hai hướng

### 3.1. Đi ngược từ mục tiêu để tìm nhu cầu

Giả sử muốn chứng minh một thuật toán giữ nguyên ước chung lớn nhất sau mỗi vòng lặp. Có thể tự hỏi:

> Tại sao việc thay cặp số hiện tại bằng cặp số mới lại không đổi ước chung lớn nhất?

Câu hỏi này tạo ra một mục tiêu phụ: chứng minh hai cặp có cùng tập ước chung dương.

Tiếp tục hỏi:

> Để chứng minh cùng tập ước chung, cần biết tính chất chia hết nào?

Từ đó nảy ra bổ đề về tổ hợp tuyến tính \(ux+vy\).

Đây là quá trình tìm kế hoạch. Những điều “cần có” chưa được phép dùng như dữ kiện cho đến khi đã chứng minh hoặc viện dẫn hợp lệ.

### 3.2. Đi xuôi từ dữ kiện để hoàn thành các bổ đề

Khi đã có kế hoạch, chứng minh các bổ đề theo thứ tự phụ thuộc: từ định nghĩa chia hết đến tính chất tổ hợp, từ tính chất tổ hợp đến bảo toàn ước chung, rồi đến chứng minh thuật toán.

Quá trình khám phá có thể đi ngược, nhưng bản chứng minh cuối nên cho thấy rõ căn cứ nào đã có trước khi được sử dụng. Cũng có thể phát biểu bổ đề trước và để chứng minh ở phần sau, miễn là các phụ thuộc vẫn rõ và không tạo vòng tròn.

## 4. Đồ thị phụ thuộc của lập luận

Xem mỗi kết quả là một nút. Vẽ mũi tên từ kết quả \(A\) đến \(B\) nếu chứng minh \(B\) dùng \(A\).

Ví dụ:

```text
Định nghĩa chia hết
        ↓
Bổ đề 1: tổ hợp tuyến tính
        ↓
Bổ đề 2: bảo toàn tập ước chung
        ↓
Định lý: thuật toán Euclid trả đúng kết quả
        ↑
Bổ đề 3: gcd(a, 0) = a
```

Còn có các dữ kiện nền như định lý chia có dư và nguyên lý không có dãy số nguyên không âm giảm nghiêm ngặt vô hạn. Chúng cần được nêu khi dùng.

Một chuỗi chứng minh hợp lệ không được có vòng phụ thuộc chưa được giải quyết. Nếu bổ đề 1 dùng định lý chính, trong khi định lý chính lại dùng bổ đề 1, ta chưa có nền để khởi động lập luận.

Tương tự, đổi tên một kết quả không phá được vòng tròn. Nếu “nhận xét A” chỉ là cách nói khác của điều đang cần chứng minh, dùng A vẫn cần một chứng minh độc lập hoặc một tương đương được giải quyết đầy đủ.

## 5. Ví dụ hoàn chỉnh: tổ chức chứng minh thuật toán Euclid

Ta sẽ chứng minh một hàm tính ước chung lớn nhất bằng cách chia thành các bổ đề số học, rồi dùng chúng để xử lý vòng lặp.

### 5.1. Định nghĩa và phạm vi

Với số nguyên dương \(d\), ký hiệu \(d\mid x\) nghĩa là có \(k\in\mathbb Z\) sao cho \(x=dk\).

Với \(a,b\) là số nguyên không âm, không đồng thời bằng 0, đặt:

\[
D(a,b)=\{d\in\mathbb Z_{>0}:d\mid a\land d\mid b\}.
\]

Tập này không rỗng vì chứa 1. Nó hữu hạn vì có ít nhất một số dương trong \(a,b\), và mọi ước dương của số đó không vượt quá chính số đó.

Định nghĩa:

\[
\gcd(a,b)=\max D(a,b).
\]

Đây là định nghĩa toán học của kết quả cần tính, độc lập với thuật toán.

### 5.2. Bổ đề 1: Ước chung chia hết tổ hợp tuyến tính

**Phát biểu.** Cho \(d>0\) và \(x,y,u,v\in\mathbb Z\). Nếu \(d\mid x\) và \(d\mid y\), thì:

\[
d\mid(ux+vy).
\]

**Chứng minh.** Có \(p,q\in\mathbb Z\) sao cho \(x=dp\), \(y=dq\). Khi đó:

\[
ux+vy=u(dp)+v(dq)=d(up+vq).
\]

Vì \(up+vq\in\mathbb Z\), suy ra \(d\mid(ux+vy)\). \(\square\)

Hai nhân chứng \(p,q\) được đặt riêng; không có lý do để giả sử chúng bằng nhau. Bổ đề cho phép hệ số âm, nên sau này có thể dùng cho cả phép trừ.

### 5.3. Bổ đề 2: Phép chia có dư giữ nguyên ước chung lớn nhất

**Phát biểu.** Cho \(a\ge0\), \(b>0\) là các số nguyên và:

\[
a=qb+r,\qquad 0\le r<b.
\]

Khi đó:

\[
D(a,b)=D(b,r),
\qquad
\gcd(a,b)=\gcd(b,r).
\]

**Chứng minh.** Ta chứng minh hai chiều bao hàm giữa các tập ước chung.

Lấy \(d\in D(a,b)\). Khi đó \(d\mid a\) và \(d\mid b\). Do:

\[
r=a-qb,
\]

áp dụng bổ đề 1 với các hệ số 1 và \(-q\), suy ra \(d\mid r\). Cùng với \(d\mid b\), ta có \(d\in D(b,r)\). Vậy:

\[
D(a,b)\subseteq D(b,r).
\]

Ngược lại, lấy \(d\in D(b,r)\). Khi đó \(d\mid b\) và \(d\mid r\). Từ:

\[
a=qb+r,
\]

áp dụng bổ đề 1 với các hệ số \(q\) và 1, suy ra \(d\mid a\). Do đó \(d\in D(a,b)\), nên:

\[
D(b,r)\subseteq D(a,b).
\]

Hai tập bằng nhau, nên phần tử lớn nhất của chúng cũng bằng nhau. Suy ra đẳng thức về \(\gcd\). \(\square\)

**Vai trò của việc tách bổ đề:** trong chứng minh này không cần khai triển lại \(a=dp,b=dq\) ở cả hai chiều. Tính chất số học đã được đóng gói trong bổ đề 1, còn bổ đề 2 tập trung vào việc hai tập bằng nhau.

### 5.4. Bổ đề 3: Trường hợp số thứ hai bằng 0

**Phát biểu.** Với số nguyên \(a>0\):

\[
\gcd(a,0)=a.
\]

**Chứng minh.** Mọi số nguyên dương đều chia hết 0. Vì thế \(D(a,0)\) chính là tập các ước dương của \(a\). Số \(a\) thuộc tập này và mọi ước dương của \(a\) không vượt \(a\). Do đó giá trị lớn nhất là \(a\). \(\square\)

Bổ đề này dùng định nghĩa của \(\gcd\), không dựa vào việc thuật toán sẽ trả về gì. Nhờ đó, khi dùng nó để chứng minh thuật toán, không xuất hiện vòng tròn.

### 5.5. Thuật toán và đặc tả

```java
static int gcd(int a, int b) {
    while (b != 0) {
        int r = a % b;
        a = b;
        b = r;
    }
    return a;
}
```

Tiền điều kiện:

```text
a > 0 và b >= 0
```

Gọi đầu vào ban đầu là \(A,B\). Cần chứng minh hàm kết thúc và trả về \(\gcd(A,B)\).

Trong phạm vi đầu vào này, toán tử `%` của Java khi được dùng trong vòng lặp có số bị chia không âm và số chia dương, nên phần dư thỏa \(0\le r<b\). Hàm không có phép nhân hoặc cộng làm tăng giá trị các biến; các giá trị sau cập nhật vẫn nằm trong miền `int` không âm.

### 5.6. Chứng minh chính dùng các bổ đề

Dùng bất biến tại đầu mỗi lần kiểm tra vòng lặp:

\[
a>0,\qquad b\ge0,\qquad
\gcd(a,b)=\gcd(A,B).
\]

**Khởi tạo.** Ban đầu \(a=A,b=B\), nên bất biến đúng theo tiền điều kiện.

**Bảo toàn.** Nếu \(b\ne0\), kết hợp \(b\ge0\) suy ra \(b>0\). Với \(r=a\bmod b\), có \(0\le r<b\). Theo bổ đề 2:

\[
\gcd(a,b)=\gcd(b,r).
\]

Sau khi gán \(a\leftarrow b,b\leftarrow r\), ta vẫn có \(a>0,b\ge0\), và giá trị \(\gcd\) không đổi. Bất biến được bảo toàn.

**Khi thoát.** Điều kiện vòng lặp sai cho \(b=0\). Theo bất biến và bổ đề 3:

\[
\gcd(A,B)=\gcd(a,0)=a.
\]

Hàm trả về \(a\), nên kết quả đúng.

**Kết thúc.** Trong mỗi lần lặp, số nguyên không âm \(b\) được thay bằng \(r\) với \(0\le r<b\). Không có dãy số nguyên không âm giảm nghiêm ngặt vô hạn. Các thao tác trong thân lặp đều kết thúc, nên vòng lặp kết thúc.

Vậy hàm trả về đúng \(\gcd(A,B)\) với mọi đầu vào thỏa tiền điều kiện. \(\square\)

### 5.7. Chuỗi lập luận đã được phân trách nhiệm như thế nào?

- Bổ đề 1 xử lý một tính chất chia hết dùng lại được.
- Bổ đề 2 chuyển tính chất đó thành sự bảo toàn của một bước biến đổi.
- Bổ đề 3 xử lý trạng thái dừng.
- Chứng minh chính xử lý khởi tạo, bảo toàn, hậu điều kiện và kết thúc của vòng lặp.

Đọc chứng minh chính chỉ cần hiểu các phát biểu bổ đề. Khi muốn kiểm tra căn cứ sâu hơn, người đọc có thể quay về từng chứng minh riêng. Toàn bộ lập luận vẫn đầy đủ dù được trình bày thành nhiều phần.

## 6. Một chiều chưa đủ khi bổ đề cần bảo toàn hai chiều

Giả sử trong ví dụ trên chỉ chứng minh được:

\[
d\mid a\land d\mid b\rightarrow d\mid r.
\]

Kết hợp với \(d\mid b\), ta mới có:

\[
D(a,b)\subseteq D(b,r).
\]

Điều đó chưa bảo đảm hai tập bằng nhau. Tập mới có thể chứa thêm các ước chung lớn hơn, nên chưa đủ để kết luận \(\gcd\) không đổi.

Nghĩa vụ chiều ngược cần xuất hiện trong phát biểu và được chứng minh. Đây là lý do nên tách bổ đề 2 với kết luận rõ ràng “hai tập bằng nhau”, thay vì một nhận xét mơ hồ như “các ước chung được giữ lại”.

Khi mục tiêu cần bảo toàn một tính chất chính xác, phải xác định cần một chiều kéo theo hay một tương đương. Hai nhu cầu này dẫn đến sức mạnh khác nhau của bổ đề.

## 7. Chọn mức độ tổng quát vừa đủ

Một bổ đề quá riêng có thể buộc phải chứng minh lại gần như cùng một việc nhiều lần. Một bổ đề quá rộng có thể khó đọc, khó chứng minh và không giúp mục tiêu hiện tại.

Ví dụ, để chứng minh bổ đề 2, ta cần tính chia hết của:

\[
a-qb\quad\text{và}\quad qb+r.
\]

Bổ đề tổ hợp tuyến tính \(ux+vy\) bao phủ cả hai cách dùng bằng một phát biểu ngắn. Đây là mức tổng quát có ích vì phần chứng minh gần như không dài hơn một trường hợp cụ thể.

Không nhất thiết phải mở rộng ngay sang mọi kiểu đại số khác nếu bài đang làm việc trên số nguyên. Một sự tổng quát hóa chỉ đáng đưa vào khi nó giúp hiểu, giúp dùng lại hoặc giải quyết một nhu cầu thực tế của chuỗi lập luận.

### Dấu hiệu nên tách bổ đề

- Một lập luận xuất hiện ở nhiều vị trí.
- Một bước phụ dài làm che khuất mục tiêu chính.
- Một tính chất có phát biểu gọn, rõ và có thể kiểm tra độc lập.
- Chứng minh chính cần một kết quả trung gian có nhiều nghĩa vụ riêng.
- Một kết quả có thể được dùng lại ở bài toán hoặc bước sau.

### Dấu hiệu chưa cần tách

Một phép thế ngắn hoặc một phép tính đơn giản chỉ xuất hiện một lần thường có thể viết ngay trong dòng suy luận. Đặt tên cho mọi đẳng thức làm tăng số phần phải theo dõi mà không tạo thêm cấu trúc có ích.

## 8. Đặt tên và dẫn chiếu để người đọc theo được

Tên nên nhắc vai trò hoặc nội dung: “bảo toàn ước chung”, “tính duy nhất của nghiệm”, “đoạn đã duyệt không chứa phần tử cần tìm”. Nếu chỉ đánh số, nên nhắc nội dung khi áp dụng.

Ví dụ:

> Theo bổ đề 2 về bảo toàn ước chung, bước cập nhật không đổi giá trị \(\gcd\).

rõ hơn câu:

> Theo trên, điều đó đúng.

Khi áp dụng một bổ đề nhiều tham số, cần cho biết sự tương ứng nếu không hiển nhiên. Trong bổ đề 1, việc chứng minh \(d\mid a-qb\) dùng:

\[
x=a,\quad y=b,\quad u=1,\quad v=-q.
\]

Không cần liệt kê thay thế trong mọi lần dùng quen thuộc, nhưng nên làm rõ khi dấu, thứ tự đối số hoặc miền có thể gây nhầm.

## 9. Giữ riêng dữ kiện, mục tiêu phụ và kết quả đã chứng minh

Trong quá trình soạn, ba loại câu thường dễ lẫn:

- “Ta biết \(A\)” là dữ kiện đang có.
- “Ta cần chứng minh \(B\)” là mục tiêu.
- “Từ \(A\) suy ra \(B\) bởi…” là bước hoàn thành mục tiêu.

Nếu viết “cần \(B\)” rồi ngay sau đó dùng \(B\) để suy ra kết luận, khoảng trống vẫn còn. Việc đặt tên \(B\) là “bổ đề” không tự lấp được khoảng trống đó.

Một cách quản lý hữu ích khi viết nháp là đánh dấu:

```text
Đã có: định nghĩa, giả thiết và kết quả đã chứng minh.
Cần có: danh sách bổ đề hoặc nghĩa vụ còn thiếu.
Phụ thuộc: mỗi mục cần có sẽ dùng những gì.
```

Khi hoàn thiện, mọi mục “cần có” phải được chứng minh, được viện dẫn hợp lệ hoặc được loại khỏi cách giải nếu không còn cần. Không nên để một mục tiêu phụ chưa giải quyết ẩn trong các cụm như “dễ thấy” hay “hiển nhiên”.

## 10. Các lỗi tổ chức làm chứng minh khó kiểm tra

### 10.1. Phụ thuộc vòng tròn

Định lý chính được dùng để chứng minh bổ đề, rồi bổ đề lại được dùng để chứng minh chính định lý đó. Cần tìm một căn cứ độc lập cho một trong hai phần hoặc thay đổi kế hoạch chứng minh.

Ví dụ, không thể dùng câu “thuật toán Euclid trả đúng \(\gcd\)” để chứng minh phép cập nhật giữ nguyên \(\gcd\), rồi dùng tính bảo toàn đó làm căn cứ duy nhất cho tính đúng của thuật toán.

### 10.2. Bổ đề thiếu điều kiện

Phát biểu “từ \(ax=ay\) suy ra \(x=y\)” thiếu \(a\ne0\) trong các miền số thông thường. Nếu bổ đề sai vì thiếu điều kiện, mọi chứng minh dùng nó đều bị ảnh hưởng.

Khi tách một đoạn ra khỏi chứng minh lớn, phải mang theo những giả thiết mà đoạn đó đã âm thầm sử dụng.

### 10.3. Bổ đề đúng nhưng không đủ mạnh

Chỉ bảo đảm một chiều bao hàm không đủ để thay thế một đẳng thức tập hợp. Chỉ bảo đảm “nếu kết thúc thì đúng” không đủ để chứng minh chương trình luôn kết thúc và trả đúng.

Trước khi chứng minh một bổ đề, nên kiểm tra rằng phát biểu dự kiến thực sự đủ để hoàn thành bước sử dụng nó.

### 10.4. Giấu nhiều kết quả không liên quan vào một bổ đề

Một bổ đề gom nhiều tính chất có giả thiết khác nhau có thể khó tái sử dụng. Nếu các phần có mục đích và căn cứ khác nhau, nên cân nhắc tách chúng hoặc trình bày thành các mệnh đề con rõ ràng.

### 10.5. Tách quá vụn

Nếu phải chuyển qua nhiều mục chỉ để theo dõi ba phép biến đổi đơn giản, cấu trúc có thể đang làm người đọc mất tập trung. Mỗi bổ đề nên đóng gói một ý tưởng hoặc một nghĩa vụ có ích.

### 10.6. Lạm dụng “tương tự”

Hai đoạn giống hình thức chưa chắc dùng cùng giả thiết. Khi dùng “tương tự”, cần bảo đảm phép đổi vai trò thực sự hợp lệ. Trong chứng minh hai chiều, viết đầy đủ chiều còn lại nếu nó có một điều kiện hoặc ý tưởng mới.

## 11. Quy trình tổ chức một chứng minh dài

1. **Viết chính xác kết luận chính.** Ghi miền, lượng từ và giả thiết.
2. **Liệt kê các nghĩa vụ lớn.** Ví dụ: tồn tại, duy nhất; hai chiều; hoặc khởi tạo, bảo toàn, kết thúc.
3. **Tìm các ý tưởng phụ có thể đóng gói.** Ưu tiên phần được dùng lại hoặc có một phát biểu độc lập rõ ràng.
4. **Phát biểu từng bổ đề trước khi chứng minh chi tiết.** Kiểm tra giả thiết có đủ và kết luận có đủ mạnh cho chỗ dùng.
5. **Vẽ quan hệ phụ thuộc.** Xác định dữ kiện nền và bảo đảm không có chu trình chưa được giải quyết.
6. **Chứng minh các phần theo phụ thuộc.** Ghi điều kiện của phép biến đổi và phạm vi giả định.
7. **Viết chứng minh chính bằng các kết quả đã có.** Chỉ nhắc chi tiết cần thiết để nối các bước.
8. **Đọc lại toàn bộ chuỗi.** Kiểm tra không còn mục tiêu phụ bị dùng trước khi được chứng minh hoặc được viện dẫn.

Quy trình này không đòi hỏi bản nháp phải theo một chiều từ đầu đến cuối. Có thể sửa phát biểu bổ đề khi phát hiện nó thiếu sức mạnh, nhưng khi hoàn thiện phải kiểm tra lại tất cả chỗ đã dùng bổ đề ấy.

## 12. Bài tập có lời giải

### Bài 1: Tìm giả thiết bị mất

Một đoạn trong chứng minh có \(a>0\) và dùng \(ax=ay\) để suy ra \(x=y\). Khi tách thành bổ đề “nếu \(ax=ay\) thì \(x=y\)”, cần bổ sung gì?

**Lời giải:** Trên \(\mathbb R\), chỉ cần giả thiết \(a\ne0\). Điều kiện \(a>0\) của chứng minh lớn đã bảo đảm điều đó, nhưng khi tách ra không được làm mất điều kiện khác 0. Nếu \(a=0\), kết luận có thể sai.

### Bài 2: Bổ đề quá yếu

Trong chứng minh bảo toàn \(\gcd\), vì sao “mọi ước chung cũ vẫn là ước chung mới” chưa đủ?

**Lời giải:** Điều đó mới cho tập ước chung cũ là tập con của tập mới. Tập mới có thể có thêm ước lớn hơn. Muốn kết luận hai giá trị lớn nhất bằng nhau bằng cách này, cần cả chiều ngược để có đẳng thức hai tập.

### Bài 3: Kiểm tra vòng phụ thuộc

Có ba kết quả A, B, C. Chứng minh B dùng A; chứng minh C dùng B; chứng minh A dùng C. Có thể xem cả ba đã được chứng minh chưa?

**Lời giải:** Chưa. Quan hệ phụ thuộc tạo thành chu trình A → B → C → A mà chưa có căn cứ độc lập. Cần chứng minh ít nhất một mắt xích từ các dữ kiện đã biết mà không dùng lại chu trình, hoặc xây dựng một lập luận khác hoàn chỉnh.

### Bài 4: Chọn bổ đề cho tính chẵn

Muốn chứng minh “nếu \(n^2\) chẵn thì \(n\) chẵn”, một bổ đề phù hợp là gì?

**Lời giải:** Có thể dùng bổ đề “bình phương của số nguyên lẻ là lẻ”. Chứng minh bổ đề bằng \((2k+1)^2=2(2k^2+2k)+1\), rồi áp dụng phản đảo. Bổ đề được chứng minh độc lập từ định nghĩa, nên không cần dựa vào chính kết luận đang hướng tới.

### Bài 5: Trạng thái dừng của Euclid

Vì sao bổ đề \(\gcd(a,0)=a\) chưa đủ một mình để chứng minh hàm `gcd` trả đúng kết quả?

**Lời giải:** Bổ đề chỉ xác định đáp án khi số thứ hai bằng 0. Còn phải chứng minh mỗi cập nhật giữ nguyên đáp án toán học từ đầu vào ban đầu, trạng thái luôn hợp lệ và vòng lặp cuối cùng đạt trạng thái dừng. Những nghĩa vụ đó được xử lý bằng bất biến, bổ đề bảo toàn và đại lượng giảm.

### Bài 6: Có cần tách mọi phép tính không?

Một lời giải chỉ cần thay \(n=2k\) vào \(n^2\) rồi viết \(n^2=4k^2\). Có nhất thiết đặt đẳng thức này thành một bổ đề riêng không?

**Lời giải:** Không. Nếu phép tính ngắn, rõ và chỉ dùng tại chỗ, viết ngay trong chứng minh thường dễ theo dõi hơn. Tách bổ đề có ích khi nó làm rõ một ý tưởng, đóng gói một nghĩa vụ đáng kể hoặc tránh lặp lại.

## 13. Kết nối với cách xây dựng lập luận trong khoa học máy tính

Một bổ đề tốt làm rõ điều kiện cần trước khi dùng kết quả, tương tự một hàm có tiền điều kiện và hậu điều kiện. Một đồ thị phụ thuộc rõ giúp kiểm tra rằng các phần được ghép từ những kết quả đã có. Một chứng minh chính gọn giúp người đọc thấy ý tưởng tổng thể, trong khi các bổ đề giữ lại căn cứ chi tiết.

Với một lập luận dài, điều cần theo dõi là mỗi kết quả đã được bảo đảm đến đâu và kết quả tiếp theo cần gì. Khi các mối nối đó được viết chính xác, việc kiểm tra tính đúng đắn, sửa lỗi và tái sử dụng lập luận trở nên cụ thể hơn.