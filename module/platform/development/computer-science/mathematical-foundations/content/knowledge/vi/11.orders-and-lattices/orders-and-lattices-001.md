# Quan hệ thứ tự bộ phận và thứ tự toàn phần

Trong nhiều bài toán, ta cần so sánh các đối tượng để biết đối tượng nào đứng trước, nhỏ hơn, chứa đối tượng khác hoặc phải được xử lý trước. Không phải lúc nào mọi cặp đối tượng cũng so sánh được. Chẳng hạn, hai tập hợp có thể không chứa nhau, hai công việc có thể độc lập và hai phiên bản dữ liệu có thể không có quan hệ trước sau.

**Quan hệ thứ tự bộ phận** mô tả cách sắp xếp mà một số cặp phần tử có thể không so sánh được. **Quan hệ thứ tự toàn phần** bổ sung yêu cầu mọi cặp phần tử đều so sánh được. Hai khái niệm này là nền tảng để mô hình hóa phụ thuộc, sắp xếp, cấu trúc phân cấp và các hệ thống có nhiều tiêu chí.

## 1. Quan hệ thứ tự trên một tập hợp

Cho tập hợp \(A\). Một quan hệ hai ngôi \(\preceq\) trên \(A\) được gọi là **quan hệ thứ tự bộ phận** nếu thỏa ba tính chất:

1. **Phản xạ:** mọi phần tử có quan hệ với chính nó.

   \[
   \forall a\in A,\quad a\preceq a
   \]

2. **Phản đối xứng:** nếu hai phần tử có quan hệ theo cả hai chiều thì chúng phải bằng nhau.

   \[
   \forall a,b\in A,\quad
   (a\preceq b\land b\preceq a)\Rightarrow a=b
   \]

3. **Bắc cầu:** nếu \(a\) đứng trước \(b\), và \(b\) đứng trước \(c\), thì \(a\) đứng trước \(c\).

   \[
   \forall a,b,c\in A,\quad
   (a\preceq b\land b\preceq c)\Rightarrow a\preceq c
   \]

Một tập hợp cùng với quan hệ thứ tự bộ phận được gọi là **tập được sắp thứ tự bộ phận** (partially ordered set), viết tắt là **poset**.

Ký hiệu \(\preceq\) thường được đọc là “nhỏ hơn hoặc bằng” hoặc “đứng trước”, nhưng ý nghĩa cụ thể phụ thuộc vào bài toán. Quan hệ thứ tự không nhất thiết là quan hệ so sánh số học.

## 2. Quan hệ thứ tự toàn phần

Một quan hệ thứ tự bộ phận \(\preceq\) trên \(A\) được gọi là **thứ tự toàn phần** (total order hoặc linear order) nếu mọi cặp phần tử đều so sánh được:

\[
\forall a,b\in A,\quad a\preceq b\lor b\preceq a
\]

Như vậy, mọi thứ tự toàn phần đều là thứ tự bộ phận, nhưng thứ tự bộ phận không nhất thiết là thứ tự toàn phần.

Ví dụ:

- Quan hệ \(\le\) trên \(\mathbb{Z}\) là thứ tự toàn phần. Với hai số nguyên bất kỳ \(a,b\), luôn có \(a\le b\) hoặc \(b\le a\).
- Quan hệ bao hàm \(\subseteq\) trên tập lũy thừa \(\mathcal{P}(A)\) là thứ tự bộ phận. Hai tập con có thể không chứa nhau, nên không phải mọi cặp đều so sánh được.

### Phân biệt hai loại thứ tự

| Đặc điểm | Thứ tự bộ phận | Thứ tự toàn phần |
|---|---|---|
| Phản xạ | Có | Có |
| Phản đối xứng | Có | Có |
| Bắc cầu | Có | Có |
| Mọi cặp đều so sánh được | Không bắt buộc | Bắt buộc |
| Ví dụ | Bao hàm tập hợp, chia hết | \(\le\) trên số nguyên |

Điểm khác biệt duy nhất trong định nghĩa là điều kiện so sánh được mọi cặp. Nếu tìm được một cặp không so sánh được, quan hệ đó không phải thứ tự toàn phần.

## 3. Ví dụ về thứ tự bộ phận

### Quan hệ bao hàm tập hợp

Cho tập \(U=\{a,b\}\), xét tập lũy thừa:

\[
\mathcal{P}(U)=
\{\varnothing,\{a\},\{b\},\{a,b\}\}
\]

Trên tập này, quan hệ \(\subseteq\) là thứ tự bộ phận:

- Phản xạ: \(X\subseteq X\).
- Phản đối xứng: nếu \(X\subseteq Y\) và \(Y\subseteq X\), thì \(X=Y\).
- Bắc cầu: nếu \(X\subseteq Y\) và \(Y\subseteq Z\), thì \(X\subseteq Z\).

Tuy nhiên, \(\{a\}\) và \(\{b\}\) không so sánh được:

\[
\{a\}\nsubseteq\{b\},\qquad
\{b\}\nsubseteq\{a\}
\]

Vì tồn tại cặp không so sánh được, \(\subseteq\) không phải thứ tự toàn phần trên \(\mathcal{P}(U)\).

### Quan hệ chia hết

Xét tập các số nguyên dương \(\mathbb{Z}_{>0}\). Định nghĩa:

\[
a\preceq b\quad\Longleftrightarrow\quad a\mid b
\]

Ký hiệu \(a\mid b\) có nghĩa là tồn tại số nguyên dương \(k\) sao cho \(b=ak\).

Quan hệ chia hết là thứ tự bộ phận trên các số nguyên dương:

- Phản xạ: \(a=a\cdot1\), nên \(a\mid a\).
- Phản đối xứng: nếu \(a\mid b\) và \(b\mid a\), thì \(b=ak\), \(a=b\ell\) với \(k,\ell\) nguyên dương. Suy ra \(a=a k\ell\), nên \(k\ell=1\), do đó \(k=\ell=1\) và \(a=b\).
- Bắc cầu: nếu \(a\mid b\) và \(b\mid c\), viết \(b=ak\), \(c=b\ell\). Khi đó \(c=a(k\ell)\), nên \(a\mid c\).

Nhưng 2 và 3 không so sánh được vì \(2\nmid3\) và \(3\nmid2\). Vì vậy quan hệ chia hết không phải thứ tự toàn phần.

**Lưu ý về miền:** tính phản đối xứng ở trên dùng các số nguyên dương. Nếu xét trên toàn bộ số nguyên với quan hệ chia hết, ta có \(1\mid -1\) và \(-1\mid1\) nhưng \(1\ne-1\), nên quan hệ đó không phản đối xứng.

## 4. Ví dụ về thứ tự toàn phần

Quan hệ \(\le\) trên các số thực là thứ tự toàn phần:

- \(a\le a\), nên phản xạ.
- Nếu \(a\le b\) và \(b\le a\), thì \(a=b\), nên phản đối xứng.
- Nếu \(a\le b\) và \(b\le c\), thì \(a\le c\), nên bắc cầu.
- Với mọi \(a,b\in\mathbb{R}\), luôn có \(a\le b\) hoặc \(b\le a\), nên mọi cặp so sánh được.

Một ví dụ khác là thứ tự từ điển trên các chuỗi ký tự, khi bảng chữ cái đã được sắp thứ tự. Ta so sánh ký tự đầu tiên khác nhau; chuỗi có ký tự nhỏ hơn tại vị trí đó đứng trước. Nếu một chuỗi là tiền tố của chuỗi còn lại, chuỗi ngắn hơn đứng trước theo quy ước thông thường.

Thứ tự từ điển cũng có thể áp dụng cho các bộ:

\[
(a_1,a_2)<_{\mathrm{lex}}(b_1,b_2)
\]

nếu \(a_1<b_1\), hoặc \(a_1=b_1\) và \(a_2<b_2\). Nếu các thành phần được lấy từ tập có thứ tự toàn phần, thứ tự từ điển trên các bộ có độ dài cố định cũng là thứ tự toàn phần.

## 5. So sánh được và không so sánh được

Trong một poset \((A,\preceq)\), hai phần tử \(a,b\) được gọi là **so sánh được** nếu:

\[
a\preceq b\quad\text{hoặc}\quad b\preceq a
\]

Nếu cả hai điều kiện đều sai, chúng **không so sánh được**.

Không so sánh được không có nghĩa là hai phần tử bằng nhau hoặc không liên quan trong mọi khía cạnh. Nó chỉ có nghĩa quan hệ thứ tự đang xét không xác định phần tử nào đứng trước phần tử nào.

Ví dụ, với quan hệ bao hàm:

- \(\{a\}\) và \(\{a,b\}\) so sánh được vì \(\{a\}\subseteq\{a,b\}\).
- \(\{a\}\) và \(\{b\}\) không so sánh được.

Trong hệ thống quản lý công việc, hai công việc độc lập có thể không có quan hệ phụ thuộc trước sau. Ép chúng thành một thứ tự toàn phần có thể tạo ra thứ tự tùy ý mà nghiệp vụ không yêu cầu.

## 6. Thứ tự nghiêm ngặt

Từ một thứ tự bộ phận \(\preceq\), ta có thể định nghĩa thứ tự nghiêm ngặt:

\[
a\prec b\quad\Longleftrightarrow\quad
a\preceq b\land a\ne b
\]

Quan hệ \(\prec\) có các tính chất:

- **Phi phản xạ:** không có \(a\prec a\).
- **Bắc cầu:** nếu \(a\prec b\) và \(b\prec c\), thì \(a\prec c\).
- **Bất đối xứng:** nếu \(a\prec b\), thì không thể có \(b\prec a\).

Với thứ tự toàn phần, mọi hai phần tử khác nhau đều so sánh được theo đúng một chiều:

\[
a\ne b\Rightarrow(a\prec b\lor b\prec a)
\]

Ví dụ, từ \(\le\) trên số nguyên, ta thu được \(<\). Từ \(\subseteq\) trên tập hợp, ta thu được quan hệ bao hàm thực sự \(\subsetneq\).

Khi đọc tài liệu, cần chú ý ký hiệu: \(\preceq\) thường bao gồm trường hợp bằng nhau, còn \(\prec\) loại trường hợp bằng nhau.

## 7. Sơ đồ Hasse

Với một poset hữu hạn, **sơ đồ Hasse** là cách biểu diễn trực quan quan hệ thứ tự mà không cần vẽ mọi cặp phản xạ và mọi quan hệ suy ra từ tính bắc cầu.

Quy tắc đọc:

- Mỗi phần tử được biểu diễn bằng một nút.
- Nếu \(a\prec b\) và không có phần tử \(c\) nằm giữa \(a\) và \(b\), ta nối \(a\) với \(b\).
- Phần tử nhỏ hơn được đặt thấp hơn phần tử lớn hơn.
- Không vẽ vòng lặp phản xạ và không vẽ cạnh bắc cầu đã được suy ra từ đường đi.

Ví dụ, poset \((\mathcal{P}(\{a,b\}),\subseteq)\) có sơ đồ:

~~~text
          {a,b}
          /   \
        {a}   {b}
          \   /
            {}
~~~

Từ sơ đồ, ta đọc được:

- \(\varnothing\subseteq\{a\}\), \(\varnothing\subseteq\{b\}\).
- \(\{a\}\subseteq\{a,b\}\), \(\{b\}\subseteq\{a,b\}\).
- Theo tính bắc cầu, \(\varnothing\subseteq\{a,b\}\), dù không vẽ cạnh trực tiếp giữa hai nút này.
- \(\{a\}\) và \(\{b\}\) nằm ở cùng tầng và không có đường đi lên xuống nối chúng, nên không so sánh được.

Sơ đồ Hasse giúp nhìn nhanh cấu trúc phân cấp, các phần tử cực tiểu/cực đại và những cặp không so sánh được.

## 8. Phần tử nhỏ nhất, lớn nhất, tối tiểu và tối đại

Trong một poset, cần phân biệt bốn khái niệm:

- **Phần tử nhỏ nhất (least element):** phần tử \(m\) thỏa \(m\preceq x\) với mọi \(x\in A\).
- **Phần tử lớn nhất (greatest element):** phần tử \(M\) thỏa \(x\preceq M\) với mọi \(x\in A\).
- **Phần tử tối tiểu (minimal element):** không có phần tử nào khác nhỏ hơn nó trong poset.
- **Phần tử tối đại (maximal element):** không có phần tử nào khác lớn hơn nó trong poset.

Nếu phần tử nhỏ nhất tồn tại, nó là duy nhất. Tương tự, phần tử lớn nhất nếu tồn tại cũng là duy nhất. Nhưng có thể có nhiều phần tử tối tiểu hoặc nhiều phần tử tối đại.

Ví dụ, xét tập \(A=\{2,3,6\}\) với quan hệ chia hết:

- 2 và 3 là các phần tử tối tiểu.
- 6 là phần tử tối đại và cũng là phần tử lớn nhất vì \(2\mid6\), \(3\mid6\), \(6\mid6\).
- Không có phần tử nhỏ nhất: 2 không chia hết 3 và 3 không chia hết 2.

Do đó, “tối tiểu” không đồng nghĩa với “nhỏ nhất”. Phần tử nhỏ nhất phải so sánh được và đứng trước mọi phần tử khác; phần tử tối tiểu chỉ không có phần tử nào nằm dưới nó.

## 9. Tích thứ tự và thứ tự từ điển

Khi mỗi đối tượng có nhiều thành phần, có thể định nghĩa thứ tự trên các bộ theo nhiều cách.

### Thứ tự tích (componentwise order)

Nếu \(A\) và \(B\) có các thứ tự \(\preceq_A\), \(\preceq_B\), định nghĩa trên tích:

\[
(a_1,b_1)\preceq(a_2,b_2)
\]

khi và chỉ khi:

\[
a_1\preceq_A a_2\land b_1\preceq_B b_2
\]

Ví dụ trên \(\mathbb{N}_0^2\):

\[
(1,2)\preceq(3,4)
\]

vì \(1\le3\) và \(2\le4\). Nhưng \((1,3)\) và \((2,2)\) không so sánh được: thành phần đầu tăng từ 1 lên 2, còn thành phần thứ hai giảm từ 3 xuống 2.

Ngay cả khi từng trục có thứ tự toàn phần, thứ tự tích thường chỉ là thứ tự bộ phận.

### Thứ tự từ điển

Với các bộ có cùng số thành phần, thứ tự từ điển so sánh thành phần đầu tiên khác nhau. Trên \(\mathbb{N}_0^2\):

\[
(1,3)<_{\mathrm{lex}}(2,2)
\]

vì thành phần thứ nhất \(1<2\), không cần xét thành phần thứ hai.

Nếu các thành phần được lấy từ tập có thứ tự toàn phần, thứ tự từ điển cũng là thứ tự toàn phần. Vì vậy, thứ tự tích và thứ tự từ điển có thể tạo ra kết quả khác nhau trên cùng một tập bộ.

## 10. Ứng dụng trong khoa học máy tính

### Phụ thuộc công việc và sắp xếp tô pô

Giả sử \(a\preceq b\) nghĩa là công việc \(a\) phải hoàn thành trước hoặc cùng thời điểm với công việc \(b\). Nếu quan hệ phụ thuộc không có chu trình và được mô hình hóa bằng một thứ tự bộ phận, có thể tồn tại nhiều công việc độc lập không so sánh được.

Một **thứ tự tô pô** là một cách liệt kê các đỉnh của đồ thị có hướng không chu trình sao cho mọi cạnh \(u\to v\) đều đặt \(u\) trước \(v\). Nó tạo ra một thứ tự toàn phần phù hợp với các ràng buộc bộ phận ban đầu.

Ví dụ, nếu:

- Công việc A phải xong trước C.
- Công việc B phải xong trước C.
- A và B độc lập.

Ta có thể xử lý A trước B hoặc B trước A, miễn cả hai đều trước C. Thứ tự toàn phần được chọn là một cách mở rộng thứ tự bộ phận.

Nếu đồ thị phụ thuộc có chu trình, không tồn tại thứ tự tô pô thỏa tất cả cạnh. Chu trình thể hiện mâu thuẫn kiểu “A trước B, B trước C, C trước A”.

### Sắp xếp và ưu tiên

Một danh sách đã sắp xếp thường dựa trên thứ tự toàn phần để có thể xác định phần tử đứng trước hoặc sau trong mọi cặp. Nhưng trong hệ thống có nhiều tiêu chí độc lập, thứ tự bộ phận phản ánh đúng hơn cấu trúc yêu cầu.

Ví dụ, hai yêu cầu có thể lần lượt quan trọng hơn theo mức độ khẩn cấp và mức độ ảnh hưởng. Nếu một yêu cầu khẩn cấp hơn nhưng ảnh hưởng thấp hơn, còn yêu cầu kia ít khẩn cấp hơn nhưng ảnh hưởng cao hơn, có thể không có yêu cầu nào trội hơn yêu cầu còn lại theo thứ tự tích.

### Phân quyền và kế thừa

Quan hệ “vai trò \(r_1\) không có nhiều quyền hơn vai trò \(r_2\)” có thể được mô hình hóa bằng quan hệ bao hàm giữa các tập quyền:

\[
r_1\preceq r_2\quad\Longleftrightarrow\quad
Permissions(r_1)\subseteq Permissions(r_2)
\]

Hai vai trò có thể có các quyền khác nhau và không bao hàm nhau. Khi đó chúng không so sánh được theo quan hệ này. Việc ép tất cả vai trò vào một thứ tự tuyến tính có thể che khuất sự khác biệt về quyền.

### Phiên bản và trạng thái

Các trạng thái cấu hình có thể được sắp theo quan hệ “chứa thông tin không ít hơn” hoặc “bao gồm các thay đổi đã có”. Một trạng thái có thể bổ sung một nhóm thông tin, trạng thái khác bổ sung nhóm khác; hai trạng thái không nhất thiết có thứ tự trước sau.

Quan hệ thứ tự bộ phận giúp mô hình hóa sự phát triển của trạng thái mà không áp đặt một chuỗi tuyến tính giả tạo.

## 11. Quy trình kiểm tra một quan hệ có phải thứ tự

Cho quan hệ \(R\) trên tập \(A\), hãy kiểm tra theo trình tự:

1. **Xác định đúng miền:** quan hệ đang xét trên số nguyên, số nguyên dương, tập con hay đối tượng nào khác?
2. **Kiểm tra phản xạ:** với mọi \(a\in A\), có \(aRa\) không?
3. **Kiểm tra phản đối xứng:** nếu \(aRb\) và \(bRa\), có buộc \(a=b\) không?
4. **Kiểm tra bắc cầu:** từ \(aRb\) và \(bRc\), có suy ra \(aRc\) không?
5. **Kết luận thứ tự bộ phận:** chỉ khi cả ba điều kiện trên đều đúng.
6. **Kiểm tra so sánh được:** với mọi \(a,b\in A\), có ít nhất một trong \(aRb\) hoặc \(bRa\) không?
7. **Kết luận thứ tự toàn phần:** chỉ khi quan hệ đã là thứ tự bộ phận và mọi cặp đều so sánh được.

Nếu một tính chất sai, hãy đưa ra cặp hoặc bộ ba cụ thể làm phản ví dụ. Một phản ví dụ đủ để bác bỏ tính chất tương ứng.

## 12. Những lỗi thường gặp

- **Nhầm phản đối xứng với đối xứng:** phản đối xứng không yêu cầu \(aRb\) kéo theo \(bRa\); nó chỉ nói nếu cả hai chiều đúng thì \(a=b\).
- **Quên kiểm tra miền:** một quan hệ có thể là thứ tự trên số nguyên dương nhưng không phải thứ tự trên toàn bộ số nguyên.
- **Cho rằng mọi poset đều so sánh được mọi cặp:** đây là điều kiện bổ sung của thứ tự toàn phần.
- **Nhầm thứ tự bộ phận với thứ tự nghiêm ngặt:** thứ tự bộ phận \(\preceq\) có tính phản xạ; thứ tự nghiêm ngặt \(\prec\) thì phi phản xạ.
- **Nhầm tối tiểu với nhỏ nhất:** có thể có nhiều phần tử tối tiểu nhưng nhiều nhất một phần tử nhỏ nhất.
- **Nhầm thứ tự tích với thứ tự từ điển:** thứ tự tích so sánh mọi thành phần; thứ tự từ điển dừng ở thành phần khác nhau đầu tiên.
- **Tự tạo thứ tự giữa các phần tử độc lập:** hai phần tử không so sánh được không nhất thiết cần bị ép thành trước hoặc sau trong mô hình gốc.
- **Không kiểm tra chu trình trong phụ thuộc:** một quan hệ phụ thuộc có chu trình không thể được sắp xếp tô pô.

## 13. Tự kiểm tra

**Bài 1.** Quan hệ \(\le\) trên \(\mathbb{Z}\) là thứ tự bộ phận hay toàn phần?

Là thứ tự toàn phần: nó phản xạ, phản đối xứng, bắc cầu và mọi cặp số nguyên đều so sánh được.

**Bài 2.** Quan hệ \(\subseteq\) trên \(\mathcal{P}(\{a,b\})\) có phải thứ tự toàn phần không?

Không. Hai tập \(\{a\}\) và \(\{b\}\) không chứa nhau, nên không so sánh được. Quan hệ vẫn là thứ tự bộ phận.

**Bài 3.** Quan hệ chia hết trên các số nguyên dương có phải thứ tự bộ phận không?

Có. Quan hệ này phản xạ, phản đối xứng và bắc cầu. Nó không phải thứ tự toàn phần vì 2 và 3 không chia hết cho nhau.

**Bài 4.** Trong poset \(\{2,3,6\}\) với quan hệ chia hết, phần tử nào tối tiểu và phần tử nào nhỏ nhất?

2 và 3 là các phần tử tối tiểu. Không có phần tử nhỏ nhất vì không có phần tử nào trong tập chia hết cả 2 và 3.

**Bài 5.** Thứ tự tích trên \(\mathbb{N}_0^2\) có so sánh được hai bộ \((1,3)\) và \((2,2)\) không?

Không. \(1\le2\) đúng nhưng \(3\le2\) sai; chiều ngược lại cũng sai vì \(2\le1\) không đúng. Hai bộ không so sánh được theo thứ tự tích.

**Bài 6.** Vì sao có thể có nhiều thứ tự tô pô cho cùng một đồ thị phụ thuộc?

Vì các công việc độc lập không có ràng buộc trước sau. Có thể hoán đổi vị trí của chúng mà vẫn giữ mọi công việc tiền nhiệm đứng trước công việc phụ thuộc.

Quan hệ thứ tự bộ phận mô tả các ràng buộc so sánh thực sự giữa đối tượng; thứ tự toàn phần bổ sung khả năng so sánh cho mọi cặp. Phân biệt hai loại thứ tự giúp mô hình hóa đúng các quan hệ phụ thuộc và phân cấp, đồng thời hỗ trợ sắp xếp, phân tích đồ thị và thiết kế hệ thống có nhiều tiêu chí.
