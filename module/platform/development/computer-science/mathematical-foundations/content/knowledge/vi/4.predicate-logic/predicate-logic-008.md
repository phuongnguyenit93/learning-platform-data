# Quy tắc suy diễn với lượng từ và điều kiện sử dụng

Từ “mọi người dùng đã xác thực đều được cấp quyền” và “Lan đã xác thực”, ta có thể suy ra “Lan được cấp quyền”. Nhưng từ “có người dùng được cấp quyền”, ta không thể suy ra “Lan được cấp quyền”. Hai bước suy luận đều liên quan đến lượng từ, song điều kiện sử dụng của chúng khác nhau.

Trong chương **Logic vị từ** của nền tảng toán học cho khoa học máy tính, bài học này trình bày bốn quy tắc suy diễn với lượng từ. Trọng tâm là biết khi nào được thay một biến bằng đối tượng cụ thể, khi nào được khái quát thành “mọi đối tượng”, và cách sử dụng một nhân chứng tồn tại mà không gán cho nó những thuộc tính chưa được chứng minh. Những kỹ năng này giúp đọc chứng minh và kiểm tra lập luận về tính đúng đắn của đặc tả, chương trình và thuật toán.

## 1. Ngôn ngữ và quy ước của bài học

Ta dùng:

- \(P(x),Q(x)\): các công thức có thể chứa biến tự do \(x\).
- \(\forall x\,P(x)\): mọi đối tượng trong miền đều thỏa \(P\).
- \(\exists x\,P(x)\): ít nhất một đối tượng trong miền thỏa \(P\).
- \(P(t)\): kết quả thay các lần xuất hiện **tự do** của \(x\) trong \(P(x)\) bằng biểu thức \(t\), khi phép thay hợp lệ.
- \(\Gamma\vdash C\): từ tập giả thiết đang dùng \(\Gamma\), có một phép suy diễn kết luận \(C\).

Trong logic vị từ cổ điển thông thường, miền diễn giải được giả sử không rỗng. Một tên đối tượng hay biểu thức \(t\) được dùng trong quy tắc phải biểu thị một đối tượng của miền tương ứng.

Khi viết lượng từ có miền như \(\forall x\in D\), cần giữ điều kiện thuộc miền. Cụ thể:

\[
\forall x\in D\,P(x)
\quad\text{được hiểu là}\quad
\forall x\,(D(x)\to P(x)),
\]

\[
\exists x\in D\,P(x)
\quad\text{được hiểu là}\quad
\exists x\,(D(x)\land P(x)),
\]

trong đó \(D(x)\) nghĩa là “\(x\) thuộc tập \(D\)”. Tập con \(D\) vẫn có thể rỗng dù miền nền không rỗng.

### Ba loại đối tượng cần phân biệt

| Cách giới thiệu | Ý nghĩa trong chứng minh |
|---|---|
| “Lan là người dùng đang xét” | Một đối tượng cụ thể, có thể có thuộc tính riêng |
| “Lấy \(a\) tùy ý trong miền” | Một tham số đại diện cho đối tượng bất kỳ, chưa có thuộc tính riêng ngoài điều kiện miền |
| “Lấy \(c\) là một nhân chứng của \(\exists xP(x)\)” | Một đối tượng thỏa \(P\), nhưng chưa biết danh tính và không được xem là tùy ý |

Điều kiện của các quy tắc lượng từ chủ yếu nhằm ngăn việc đánh đồng ba vai trò này.

## 2. Bản đồ bốn quy tắc

| Quy tắc | Tên thường gặp | Dạng sử dụng | Điều cần kiểm tra |
|---|---|---|---|
| Loại bỏ lượng từ phổ dụng | \(\forall E\), Universal Instantiation | \(\forall xP(x)\Rightarrow P(t)\) | \(t\) thuộc đúng miền; phép thay không bắt giữ biến |
| Giới thiệu lượng từ phổ dụng | \(\forall I\), Universal Generalization | Từ chứng minh cho \(a\) tùy ý, suy ra \(\forall xP(x)\) | Không dựa vào giả thiết đặc biệt về \(a\) còn đang mở |
| Giới thiệu lượng từ tồn tại | \(\exists I\), Existential Generalization | \(P(t)\Rightarrow\exists xP(x)\) | Đã có một nhân chứng hợp lệ; đúng mẫu công thức |
| Loại bỏ lượng từ tồn tại | \(\exists E\), Existential Elimination | Dùng một nhân chứng mới để suy ra kết luận độc lập với tên nhân chứng | Tên mới chỉ có phạm vi cục bộ; không thoát ra kết luận |

Các ký hiệu \(I\) và \(E\) lần lượt chỉ việc giới thiệu và loại bỏ dấu lượng từ trong kết luận của một bước suy diễn. Chúng không cho phép xóa hoặc thêm lượng từ một cách tùy ý.

## 3. Loại bỏ lượng từ phổ dụng: từ mọi đối tượng đến một đối tượng

### 3.1. Dạng quy tắc

\[
\frac{\forall x\,P(x)}{P(t)}\;\forall E
\]

Nếu mọi đối tượng đều có tính chất \(P\), thì đối tượng do \(t\) biểu thị cũng có tính chất đó.

Ví dụ, cho các giả thiết:

\[
\forall u\,(Authenticated(u)\to Authorized(u)),
\]

\[
Authenticated(\text{Lan}).
\]

Dùng \(\forall E\) với \(u:=\text{Lan}\), thu được:

\[
Authenticated(\text{Lan})\to Authorized(\text{Lan}).
\]

Kết hợp với \(Authenticated(\text{Lan})\) bằng modus ponens, suy ra:

\[
Authorized(\text{Lan}).
\]

Bước thế đối tượng và bước áp dụng kéo theo là hai bước riêng. Từ mệnh đề phổ dụng về người đã xác thực, chưa thể tự kết luận Lan được cấp quyền nếu chưa có điều kiện xác thực của Lan.

### 3.2. Không được bỏ qua miền

Từ:

\[
\forall n\in\mathbb Z\;(n^2\ge 0),
\]

ta được lấy \(n=-3\), vì \(-3\in\mathbb Z\). Không thể viện dẫn chính phát biểu này để thay \(n\) bằng một chuỗi ký tự hoặc một đối tượng ngoài miền số nguyên.

Tương tự, từ “mọi tệp trong thư mục \(D\) đều đã kiểm tra” và một tệp \(f\), cần biết \(f\in D\) trước khi kết luận tệp đó đã kiểm tra.

### 3.3. Một lượng từ bên ngoài chỉ loại bỏ được một lớp

Từ:

\[
\forall x\;\exists y\;R(x,y),
\]

thay \(x:=a\) cho kết quả:

\[
\exists y\;R(a,y).
\]

Ta chưa được chọn một đối tượng cụ thể có sẵn \(b\) rồi kết luận \(R(a,b)\). Muốn sử dụng phần tồn tại còn lại, phải áp dụng quy tắc \(\exists E\) với điều kiện riêng của nó.

## 4. Giới thiệu lượng từ tồn tại: đưa ra một nhân chứng

### 4.1. Dạng quy tắc

\[
\frac{P(t)}{\exists x\,P(x)}\;\exists I
\]

Nếu đã chứng minh được một đối tượng cụ thể thỏa điều kiện, thì đã có cơ sở khẳng định tồn tại một đối tượng thỏa điều kiện đó.

Ví dụ:

\[
Prime(2)
\quad\Longrightarrow\quad
\exists n\in\mathbb N\;Prime(n),
\]

với điều kiện đã biết \(2\in\mathbb N\).

Trong một mô hình hệ thống:

\[
Failed(\text{request42})
\quad\Longrightarrow\quad
\exists r\;Failed(r).
\]

Một yêu cầu thất bại cụ thể là đủ để chứng minh “có yêu cầu thất bại”. Không cần kiểm tra mọi yêu cầu.

### 4.2. Nhân chứng phải thỏa toàn bộ điều kiện

Muốn chứng minh:

\[
\exists n\in\mathbb Z\;(n>10\land Even(n)),
\]

chọn \(n=12\) là phù hợp vì \(12\) là số nguyên, \(12>10\), và \(12\) chẵn.

Chọn \(n=11\) rồi chỉ chứng minh \(11>10\) chưa đủ: điều kiện chẵn cũng phải được đáp ứng.

### 4.3. Không khẳng định duy nhất hoặc mọi đối tượng

Từ \(P(a)\), quy tắc cho phép suy ra \(\exists xP(x)\). Nó không cho phép suy ra:

- \(\forall xP(x)\): mọi đối tượng đều thỏa điều kiện.
- “Có đúng một \(x\) thỏa \(P(x)\)”: tồn tại duy nhất.

Để chứng minh duy nhất, cần thêm lập luận rằng mọi đối tượng thỏa điều kiện đều trùng với nhân chứng đã chọn.

## 5. Giới thiệu lượng từ phổ dụng: chứng minh cho đối tượng tùy ý

### 5.1. Ý tưởng và điều kiện

Muốn chứng minh \(\forall xP(x)\), ta lấy một tham số \(a\) tùy ý, chứng minh \(P(a)\) mà không sử dụng thuộc tính riêng của \(a\), rồi khái quát:

\[
\frac{\Gamma\vdash P(a)}{\Gamma\vdash\forall x\,P(x)}\;\forall I.
\]

Điều kiện cốt lõi là: tham số \(a\) không được xuất hiện tự do trong bất kỳ giả thiết chưa giải phóng nào mà phép suy diễn đang phụ thuộc vào. Với cách dùng tên tham số mới trong bài này, hãy chọn một tên chưa xuất hiện trong các giả thiết chung.

Nói dễ hiểu, nếu ta còn đang dựa vào “\(a\) là quản trị viên” thì không thể coi kết quả dành cho \(a\) là kết quả dành cho mọi đối tượng trong miền.

### 5.2. Vì sao một ví dụ riêng không đủ?

Xét miền người dùng với giả thiết:

\[
Admin(\text{Lan}),
\]

\[
\forall u\,(Admin(u)\to CanDelete(u)).
\]

Ta suy ra \(CanDelete(\text{Lan})\). Nhưng không được tiếp tục suy ra:

\[
\forall u\;CanDelete(u).
\]

Lan là đối tượng cụ thể có giả thiết riêng. Có thể Minh không phải quản trị viên và không có quyền xóa. Sự tồn tại của trường hợp đó vẫn phù hợp với hai giả thiết ban đầu.

### 5.3. Giả thiết tạm có thể được giải phóng trước khi khái quát

Giả sử có:

\[
\forall x\;(P(x)\to Q(x)),
\]

\[
\forall x\;(Q(x)\to R(x)).
\]

Cần chứng minh:

\[
\forall x\;(P(x)\to R(x)).
\]

Một phép suy diễn có cấu trúc như sau:

```text
1. ∀x (P(x) → Q(x))                  Giả thiết chung
2. ∀x (Q(x) → R(x))                  Giả thiết chung
3. Lấy a tùy ý, mới so với giả thiết chung
4.   Giả sử P(a)                     Giả thiết tạm
5.   P(a) → Q(a)                     ∀E từ 1
6.   Q(a)                            Modus ponens từ 4, 5
7.   Q(a) → R(a)                     ∀E từ 2
8.   R(a)                            Modus ponens từ 6, 7
9. P(a) → R(a)                       Giải phóng giả thiết 4
10. ∀x (P(x) → R(x))                 ∀I từ 9
```

Ở dòng 8, chưa được khái quát \(R(a)\) thành \(\forall xR(x)\), vì giả thiết \(P(a)\) còn mở.

Sau dòng 9, điều đã chứng minh là **mệnh đề kéo theo** \(P(a)\to R(a)\). Giả thiết tạm \(P(a)\) đã được giải phóng; các giả thiết chung không nói riêng về \(a\). Vì vậy dòng 10 hợp lệ.

Điểm cần theo dõi là các giả thiết đang còn hiệu lực, thay vì chỉ nhìn công thức cuối cùng có vẻ tổng quát hay không.

## 6. Loại bỏ lượng từ tồn tại: dùng nhân chứng mới trong một phạm vi cục bộ

### 6.1. Tồn tại không cho biết danh tính

Từ:

\[
\exists x\;Failed(x),
\]

không thể suy ra \(Failed(\text{request42})\). Có thể yêu cầu thất bại là `request17`, còn `request42` thành công.

Cách hợp lệ là giới thiệu một **tên mới** \(c\) cho một nhân chứng chưa biết danh tính, sử dụng giả thiết cục bộ \(Failed(c)\), rồi chỉ đưa ra ngoài những kết luận không phụ thuộc vào tên \(c\).

### 6.2. Dạng quy tắc suy diễn tự nhiên

\[
\frac{
\Gamma\vdash\exists x\,P(x)
\qquad
\begin{array}{c}
[P(c)]\\
\vdots\\
C
\end{array}
}{\Gamma\vdash C}\;\exists E.
\]

Các điều kiện sử dụng an toàn trong bài này:

1. \(c\) là tên tham số mới, chưa được dùng trong ngữ cảnh bên ngoài.
2. Giả thiết \(P(c)\) chỉ được mở trong một chứng minh con.
3. Kết luận đưa ra ngoài \(C\) không chứa tên \(c\).
4. Không giả thiết bên ngoài nào đang mở nói riêng về \(c\).
5. Khi kết thúc chứng minh con, giải phóng giả thiết \(P(c)\).

Ý nghĩa: nếu có đối tượng thỏa \(P\), và từ một nhân chứng như vậy luôn suy ra được kết luận \(C\) độc lập với danh tính của nó, thì được kết luận \(C\).

Tên mới không có nghĩa là đối tượng mới được tạo ra, cũng không khẳng định đối tượng đó khác mọi đối tượng đã biết. “Mới” là điều kiện về ký hiệu để tránh vô tình đồng nhất nhân chứng chưa biết với một cá thể có sẵn.

### 6.3. Ví dụ đầy đủ

Cho:

\[
\exists x\;P(x),
\]

\[
\forall x\;(P(x)\to Q(x)).
\]

Cần chứng minh:

\[
\exists x\;Q(x).
\]

```text
1. ∃x P(x)                          Giả thiết
2. ∀x (P(x) → Q(x))                 Giả thiết
3.   Giả sử P(c), với c là tên mới   Mở chứng minh con cho ∃E
4.   P(c) → Q(c)                    ∀E từ 2
5.   Q(c)                           Modus ponens từ 3, 4
6.   ∃x Q(x)                        ∃I từ 5
7. ∃x Q(x)                          ∃E từ 1 và chứng minh con 3–6
```

Kết luận dòng 6 không chứa tên \(c\), nên có thể đưa ra ngoài ở dòng 7. Không được đưa \(Q(c)\) ở dòng 5 ra ngoài như một kết luận về một cá thể đã xác định.

### 6.4. Cách viết tắt thường gặp

Trong chứng minh bằng lời, người ta thường viết:

> Vì \(\exists xP(x)\), lấy \(c\) sao cho \(P(c)\). Khi đó ... nên \(\exists xQ(x)\).

Cách viết này hợp lệ khi ngầm duy trì đầy đủ phạm vi cục bộ và điều kiện tên mới. Nó không phải giấy phép biến \(P(c)\) thành một kết luận toàn cục về tên \(c\) bất kỳ.

## 7. Hai mệnh đề tồn tại không nhất thiết có cùng nhân chứng

Giả sử:

\[
\exists x\;P(x)
\qquad\text{và}\qquad
\exists x\;Q(x).
\]

Không thể suy ra:

\[
\exists x\;(P(x)\land Q(x)).
\]

Ví dụ trong miền \(\{1,2\}\), đặt \(P(x)\) là “\(x=1\)” và \(Q(x)\) là “\(x=2\)”. Mỗi mệnh đề tồn tại đều đúng, nhưng không số nào đồng thời bằng \(1\) và \(2\).

Nếu dùng chứng minh con, cần hai tên mới riêng:

```text
Từ ∃x P(x): giả sử P(c), c mới.
Từ ∃x Q(x): giả sử Q(d), d mới.
```

Không được tự viết cả \(P(c)\) lẫn \(Q(c)\) như thể cùng một đối tượng đã được bảo đảm thỏa hai tính chất. Hai tên \(c,d\) cũng không khẳng định hai đối tượng khác nhau; chúng chỉ không bị ép phải trùng nhau.

Một kết luận hợp lệ từ hai tiền đề là:

\[
\exists x\exists y\;(P(x)\land Q(y)).
\]

Muốn có cùng nhân chứng cho cả hai tính chất, cần một tiền đề mạnh hơn như \(\exists x(P(x)\land Q(x))\), hoặc thêm quan hệ bảo đảm hai nhân chứng trùng nhau.

## 8. Điều kiện phép thế: tránh bắt giữ biến

Các quy tắc \(\forall E\) và \(\exists I\) sử dụng phép thay thế. Phép thay chỉ tác động vào những lần xuất hiện tự do của biến được thay, và không được khiến biến tự do trong biểu thức thay thế bị ràng buộc ngoài ý muốn.

Xét:

\[
\forall x\;\exists y\;R(x,y).
\]

Muốn loại bỏ \(\forall x\) bằng cách thay \(x\) bằng một biến tự do \(y\), không được viết máy móc:

\[
\exists y\;R(y,y).
\]

Ở kết quả này, biến \(y\) được đưa vào đã bị lượng từ \(\exists y\) bên trong ràng buộc. Vai trò của nó đã thay đổi.

Cách đúng là đổi tên biến bị ràng buộc bên trong trước:

\[
\forall x\;\exists z\;R(x,z),
\]

rồi thực hiện phép thế \(x:=y\):

\[
\exists z\;R(y,z).
\]

Sự khác biệt có thể làm một mệnh đề đúng thành mệnh đề sai. Lấy \(R(x,y)\equiv x<y\) trên \(\mathbb N\):

- \(\forall x\exists y\;(x<y)\) đúng.
- Kết quả hợp lệ \(\exists z\;(y<z)\) đúng với mọi giá trị của biến tự do \(y\).
- Kết quả thế sai \(\exists y\;(y<y)\) luôn sai.

Một biểu thức thay thế được gọi là **tự do để thay cho biến** khi không phát sinh việc bắt giữ biến như trên. Khi chưa chắc chắn, đổi tên các biến bị ràng buộc sang những tên mới rồi mới thế.

## 9. Thứ tự lượng từ và giới hạn của việc khái quát

Xét hai công thức:

\[
A:\quad \exists y\;\forall x\;R(x,y),
\]

\[
B:\quad \forall x\;\exists y\;R(x,y).
\]

Từ \(A\) có thể suy ra \(B\). Một nhân chứng chung dùng được cho mọi \(x\) cũng dùng được cho từng \(x\) riêng lẻ.

### 9.1. Chứng minh chiều hợp lệ

```text
1. ∃y ∀x R(x,y)                    Giả thiết
2.   Giả sử ∀x R(x,c), c mới        Mở chứng minh con cho ∃E
3.   Lấy a tùy ý, mới
4.   R(a,c)                        ∀E từ 2
5.   ∃y R(a,y)                     ∃I từ 4
6.   ∀x ∃y R(x,y)                  ∀I từ 5
7. ∀x ∃y R(x,y)                    ∃E từ 1 và chứng minh con 2–6
```

Ở dòng 6, \(a\) không xuất hiện trong các giả thiết đang mở: giả thiết cục bộ ở dòng 2 chứa \(c\), nhưng không chứa \(a\). Vì vậy \(\forall I\) hợp lệ. Ở dòng 7, kết luận không chứa \(c\), nên \(\exists E\) hợp lệ.

### 9.2. Vì sao chiều ngược lại không hợp lệ?

Từ \(\forall x\exists yR(x,y)\), sau khi chọn \(a\) tùy ý, ta có \(\exists yR(a,y)\). Nếu mở chứng minh con với nhân chứng \(c\), giả thiết cục bộ là \(R(a,c)\).

Không được khái quát ngay thành \(\forall xR(x,c)\), vì giả thiết \(R(a,c)\) đang mở có nói riêng về \(a\). Nhân chứng \(c\) được chọn cho trường hợp \(a\), chưa được bảo đảm dùng được cho mọi trường hợp.

Phản ví dụ: trên \(\mathbb N\), đặt \(R(x,y)\equiv y>x\). Với mỗi \(x\), chọn \(y=x+1\), nên \(B\) đúng. Nhưng không có một số tự nhiên \(y\) lớn hơn mọi \(x\), nên \(A\) sai.

Điều kiện của \(\forall I\) chính là rào chắn ngăn phép suy diễn sai này.

## 10. Dùng quy tắc lượng từ với miền được giới hạn

Cho các giả thiết:

\[
\forall f\in D\;Checked(f),
\]

\[
\exists f\in D\;Sensitive(f).
\]

Có thể suy ra:

\[
\exists f\in D\;(Sensitive(f)\land Checked(f)).
\]

Lập luận:

1. Mở một chứng minh con, lấy nhân chứng mới \(c\) với \(c\in D\) và \(Sensitive(c)\).
2. Từ mệnh đề phổ dụng và \(c\in D\), suy ra \(Checked(c)\).
3. Kết hợp thành \(Sensitive(c)\land Checked(c)\).
4. Giới thiệu tồn tại, vẫn giữ điều kiện \(c\in D\).
5. Đóng chứng minh con, thu được kết luận không chứa tên \(c\).

Ngược lại, chỉ từ:

\[
\forall f\in D\;Checked(f)
\]

không được suy ra \(\exists f\in D\;Checked(f)\) nếu chưa biết \(D\) có phần tử. Khi \(D=\varnothing\), tiền đề phổ dụng đúng nhưng kết luận tồn tại sai.

Nếu đã có một \(d\in D\), ta được suy ra \(Checked(d)\) bằng \(\forall E\), rồi suy ra tồn tại bằng \(\exists I\). Vì vậy, việc chuyển từ “mọi phần tử của tập có tính chất” sang “có phần tử của tập có tính chất” cần có cơ sở về tính không rỗng của tập đó.

## 11. Ứng dụng vào đọc đặc tả và lập luận chương trình

### 11.1. Một kết quả chạy riêng không chứng minh mọi đầu vào

Giả sử \(Correct(p,i)\) nghĩa là chương trình \(p\) trả kết quả đúng trên đầu vào \(i\). Một lần kiểm thử thành công cho ta:

\[
Correct(p,\text{input42}).
\]

Từ đó có thể suy ra:

\[
\exists i\;Correct(p,i).
\]

Nhưng chưa đủ suy ra:

\[
\forall i\;Correct(p,i).
\]

Muốn kết luận phổ dụng, cần chứng minh cho đầu vào tùy ý đáp ứng tiền điều kiện, hoặc kiểm tra đầy đủ một miền hữu hạn đã xác định. Điều kiện \(\forall I\) giải thích bằng logic vì sao nhiều ví dụ thành công vẫn chưa tự tạo thành chứng minh tổng quát trên miền vô hạn.

### 11.2. Tồn tại đầu vào lỗi không chỉ ra lỗi ở một đầu vào tùy chọn

Nếu đã chứng minh:

\[
\exists i\;Fails(p,i),
\]

ta biết có đầu vào gây lỗi. Chưa thể gán lỗi cho `input42` nếu không có thêm bằng chứng. Trong lập luận, có thể gọi đầu vào gây lỗi là \(c\) trong một phạm vi cục bộ và khai thác tính chất \(Fails(p,c)\); danh tính cụ thể cần thông tin riêng.

### 11.3. Không ép các tài nguyên tồn tại thành cùng một tài nguyên

Từ “có máy hỗ trợ GPU” và “có máy đủ dung lượng đĩa”, chưa thể kết luận “có máy vừa hỗ trợ GPU vừa đủ dung lượng đĩa”. Đây là đúng lỗi đồng nhất hai nhân chứng tồn tại. Đặc tả triển khai cần bảo đảm cùng một máy có đủ hai thuộc tính nếu tác vụ đòi hỏi đồng thời cả hai.

## 12. Cách kiểm tra một bước suy diễn

Khi đọc hoặc viết chứng minh có lượng từ, có thể kiểm tra theo thứ tự:

1. **Đúng công thức chưa?** Xác định lượng từ nào đang được loại bỏ hoặc giới thiệu, và phạm vi của nó.
2. **Đúng miền chưa?** Đối tượng thay vào có thuộc miền đang lượng hóa không?
3. **Đúng phép thế chưa?** Chỉ thay biến tự do và tránh bắt giữ biến.
4. **Đối tượng có thật sự tùy ý không?** Trước \(\forall I\), xem những giả thiết còn đang mở có chứa tham số đang khái quát không.
5. **Tên nhân chứng có mới không?** Trước \(\exists E\), không dùng lại tên đã có ý nghĩa trong chứng minh.
6. **Nhân chứng có thoát phạm vi không?** Kết luận sau khi đóng chứng minh con phải độc lập với tên cục bộ.
7. **Có gộp hai nhân chứng không?** Mỗi tồn tại riêng không tự bảo đảm cùng một đối tượng.

Các kiểm tra này tập trung vào cấu trúc suy diễn. Việc từng tiền đề có đúng trong bài toán thực tế hay không vẫn cần được xác lập riêng.

## 13. Bài tập có lời giải

### Bài 1: Kết hợp phổ dụng và tồn tại

Cho:

\[
\forall x\;(Student(x)\to HasAccount(x)),
\qquad
\exists x\;Student(x).
\]

Chứng minh \(\exists xHasAccount(x)\).

**Lời giải:** mở chứng minh con với \(Student(c)\), trong đó \(c\) mới. Thế \(x:=c\) vào tiền đề phổ dụng để có \(Student(c)\to HasAccount(c)\). Suy ra \(HasAccount(c)\), rồi \(\exists xHasAccount(x)\). Kết luận không chứa \(c\), nên đóng chứng minh con bằng \(\exists E\).

### Bài 2: Có được khái quát không?

Cho \(Even(2)\). Một người suy ra \(\forall n\in\mathbb Z\;Even(n)\). Sai ở đâu?

**Lời giải:** số \(2\) là một đối tượng cụ thể, không phải tham số tùy ý của một chứng minh áp dụng cho mọi số nguyên. Phản ví dụ \(n=3\) bác bỏ kết luận. Từ \(Even(2)\) và \(2\in\mathbb Z\), kết luận tồn tại \(\exists n\in\mathbb Z\;Even(n)\) là hợp lệ.

### Bài 3: Có được chọn nhân chứng có sẵn không?

Cho \(\exists xP(x)\). Một người viết “chọn \(x=\text{Lan}\), suy ra \(P(\text{Lan})\)”. Bước này cần điều kiện gì mà tiền đề chưa cung cấp?

**Lời giải:** cần có cơ sở riêng cho biết Lan thỏa \(P\), hoặc Lan chính là một nhân chứng của tiền đề. Mệnh đề tồn tại không cung cấp thông tin đó. Để sử dụng tồn tại, hãy mở chứng minh con với tên mới \(c\) và giả thiết \(P(c)\).

### Bài 4: Giải phóng giả thiết trước khi khái quát

Lấy \(a\) tùy ý và giả sử tạm \(P(a)\). Có thể kết luận ngay \(\forall xP(x)\) không? Có thể kết luận công thức phổ dụng nào sau khi giải phóng giả thiết?

**Lời giải:** không thể khái quát \(P(a)\), vì nó đang dựa vào giả thiết mở nói riêng về \(a\). Trong chứng minh con, từ giả thiết \(P(a)\) ta có chính \(P(a)\). Giải phóng giả thiết để được \(P(a)\to P(a)\), rồi suy ra \(\forall x(P(x)\to P(x))\), nếu không còn giả thiết nào khác nói riêng về \(a\).

### Bài 5: Hai tồn tại có đủ không?

Từ \(\exists xFast(x)\) và \(\exists xReliable(x)\), có suy ra \(\exists x(Fast(x)\land Reliable(x))\) được không?

**Lời giải:** không. Một hệ thống có thể có máy \(a\) nhanh nhưng không đáng tin cậy và máy \(b\) đáng tin cậy nhưng không nhanh, không có máy nào có cả hai thuộc tính. Hai tiền đề chỉ bảo đảm hai nhân chứng có thể khác nhau.

### Bài 6: Sửa phép thế gây bắt giữ biến

Từ \(\forall x\exists yR(x,y)\), muốn thế \(x\) bằng biến tự do \(y\). Hãy viết kết quả đúng.

**Lời giải:** trước tiên đổi tên lượng từ bên trong thành \(\exists z\), thu được \(\forall x\exists zR(x,z)\). Sau đó dùng \(\forall E\) để suy ra \(\exists zR(y,z)\). Biến \(y\) trong kết quả vẫn tự do.

### Bài 7: Kiểm tra miền rỗng

Từ “mọi phần tử của \(D\) đều thỏa \(P\)”, có suy ra “có phần tử của \(D\) thỏa \(P\)” không?

**Lời giải:** chỉ khi có thêm cơ sở rằng \(D\) không rỗng. Với \(D=\varnothing\), tiền đề đúng còn kết luận sai. Nếu đã có \(d\in D\), dùng \(\forall E\) để suy ra \(P(d)\), rồi dùng \(\exists I\) với nhân chứng \(d\).

## 14. Điều cần giữ khi viết một chứng minh

Một mệnh đề phổ dụng cho phép lấy trường hợp cụ thể; một trường hợp cụ thể cung cấp nhân chứng cho mệnh đề tồn tại. Chiều đi đến mệnh đề phổ dụng đòi hỏi đối tượng thật sự tùy ý. Chiều đi từ mệnh đề tồn tại đòi hỏi một nhân chứng mới có phạm vi cục bộ.

Trong các chứng minh dài, hãy đánh dấu chỗ mở và đóng giả thiết, vai trò của từng tên đối tượng, và công thức nào còn phụ thuộc vào chúng. Khi các điều kiện này được giữ đúng, quy tắc lượng từ trở thành công cụ rõ ràng để xây dựng lập luận tổng quát, thay vì nguồn gây nhầm lẫn giữa ví dụ riêng, đối tượng tùy ý và nhân chứng tồn tại.