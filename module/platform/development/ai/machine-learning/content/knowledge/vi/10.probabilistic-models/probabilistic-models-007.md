# Học tham số từ dữ liệu đầy đủ và dữ liệu có biến ẩn

Trong mô-đun **AI_MACHINE_LEARNING**, ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh các mô hình học máy cổ điển, rồi phân tích sai số và khả năng khái quát hóa. Khi sử dụng **mô hình xác suất**, một công việc trung tâm là **học tham số phân phối từ dữ liệu**: xác suất lỗi, trung bình và phương sai của một nhóm, hoặc tỷ trọng giữa nhiều nhóm chưa biết.

Bài thuộc chương **Mô hình xác suất** và tập trung vào hai tình huống có bản chất khác nhau:

- **Dữ liệu đầy đủ:** các biến cần thiết để viết hàm hợp lý (*likelihood*) đều đã quan sát hoặc được cung cấp.
- **Dữ liệu có biến ẩn:** có biến quyết định cơ chế sinh dữ liệu nhưng giá trị của chúng không được quan sát; khi học tham số phải tính đến nhiều khả năng về giá trị ẩn đó.

Từ đây, người học sẽ nối cách ước lượng tham số trực tiếp bằng **maximum likelihood (MLE)** và **maximum a posteriori (MAP)** với cách học có biến ẩn bằng **Expectation–Maximization (EM)**. Các ví dụ dùng số liệu giả định và có đáp án tự kiểm tra.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định tham số \(\theta\), quan sát \(x\), biến ẩn \(z\), dữ liệu đầy đủ \((x,z)\) và dữ liệu thực sự nhìn thấy \(x\).
2. Lập hàm hợp lý, log-likelihood và ước lượng MLE/MAP cho một mô hình đơn giản khi dữ liệu đầy đủ.
3. Viết likelihood quan sát bằng phép **lấy biên** (cộng/tích phân) trên biến ẩn.
4. Diễn giải **E-step**, **M-step** và *responsibility* của thuật toán EM; thực hiện một vòng cập nhật cho mô hình hỗn hợp.
5. Nhận biết giới hạn của EM: cực trị địa phương, khởi tạo, suy biến, khả năng định danh, giả định dữ liệu thiếu và sai số số học.
6. Chọn phép kiểm tra phù hợp để so sánh mô hình xác suất và đánh giá kết quả trên dữ liệu chưa dùng huấn luyện.

## 2. Xác định cái gì đã quan sát và cái gì chưa biết

Xét bài toán kiểm tra chất lượng sản phẩm. Trong một số ngày, mọi sản phẩm được kiểm tra kỹ; trong ngày khác, chỉ biết một nhóm sản phẩm có bao nhiêu lỗi mà **không biết chúng thuộc dây chuyền nào**. Đây là hai cách quan sát khác nhau đối với một quá trình sản xuất.

| Ký hiệu | Vai trò | Ví dụ |
|---|---|---|
| \(X\) hoặc \(x_i\) | Biến quan sát và giá trị đã thu thập | Số sản phẩm lỗi trong lô, điểm cảm biến |
| \(Z\) hoặc \(z_i\) | Biến ẩn/chưa quan sát | Dây chuyền tạo ra lô, phân cụm khách hàng chưa được gán |
| \(\theta\) | Tham số của mô hình xác suất cần học | Xác suất lỗi của mỗi dây chuyền, tỷ trọng dây chuyền |
| \(p(x,z\mid\theta)\) | Phân phối **đồng thời** của quan sát và biến ẩn | Xác suất thấy một số lỗi từ một dây chuyền cụ thể |
| \(p(x\mid\theta)\) | Phân phối của dữ liệu **quan sát được** | Xác suất thấy số lỗi khi không biết dây chuyền |

**Biến ẩn không đồng nghĩa với tham số chưa biết.** Tham số \(\theta\) là các đại lượng mô hình cần ước lượng; biến \(Z\) đại diện cho trạng thái, nhóm hoặc nguyên nhân tiềm ẩn thay đổi theo từng trường hợp. Trong tiếp cận Bayesian, tham số cũng có thể được đặt phân phối xác suất, nhưng vẫn cần phân biệt vai trò tham số và biến ẩn ở mỗi cấp mô hình.

Ví dụ, với hỗn hợp hai đồng xu có xác suất ra mặt ngửa \(\theta_A,\theta_B\):

- \(\theta_A,\theta_B\) là **tham số cần học**.
- \(Z_i\in\{A,B\}\) là **biến ẩn** cho biết nhóm tung thứ \(i\) đã dùng đồng xu nào.
- \(K_i\) là **biến quan sát** chỉ số lần ra mặt ngửa trong \(n_i\) lần tung của nhóm \(i\).

Khi đã quan sát \(Z_i\) và \(K_i\), ta có thể đếm số lần ngửa/sấp của từng đồng xu để ước lượng trực tiếp. Khi thiếu \(Z_i\), phải phân bổ dữ liệu cho hai đồng xu theo **xác suất thuộc nhóm**.

### Phân biệt ba trường hợp thực tế

1. **Biến đích đã biết:** học có giám sát, ví dụ hồi quy logistic học \(P(Y=1\mid X)\) từ các nhãn \(Y\) đã được cung cấp.
2. **Nhóm sinh dữ liệu chưa biết:** mô hình hỗn hợp, ví dụ mỗi khách hàng thuộc một phân khúc ẩn \(Z\) trong khi chỉ có hành vi mua sắm \(X\).
3. **Một phần dữ liệu bị thiếu:** ví dụ cùng một người có tuổi và thu nhập, nhưng nhiều bản ghi thiếu thu nhập; ta xem giá trị thiếu là biến chưa quan sát và phải nêu giả định về cơ chế thiếu.

Không phải cứ thiếu một cột là nên dùng EM. Cần xem dữ liệu thiếu có ảnh hưởng tới likelihood hay không, số chiều và mô hình có cho phép tính kỳ vọng trên phần thiếu một cách đáng tin hay không.

## 3. Học tham số từ dữ liệu đầy đủ bằng MLE

Giả sử dữ liệu \(D=(x_1,\ldots,x_N)\) là các quan sát **độc lập và cùng phân phối khi biết \(\theta\)** (*i.i.d.*). Giả định này phải được kiểm tra theo cách dữ liệu được sinh ra; ví dụ các mẫu cùng một khách hàng hoặc cùng một lô sản xuất có thể phụ thuộc nhau.

**Hàm hợp lý (likelihood)** là hàm của tham số khi coi dữ liệu đã quan sát là cố định:

\[
L(\theta;D)=p(D\mid\theta)
=\prod_{i=1}^{N}p(x_i\mid\theta).
\]

Nếu \(x_i\) liên tục, \(p(x_i\mid\theta)\) trong công thức là **giá trị mật độ** tại \(x_i\), không phải xác suất của một điểm. Nếu quan sát phụ thuộc nhau, thay tích các phân phối biên bằng phân tích đồng thời/điều kiện phù hợp.

Ta thường làm việc với **log-likelihood**:

\[
\ell(\theta;D)=\log L(\theta;D)
=\sum_{i=1}^{N}\log p(x_i\mid\theta).
\]

Lý do: log biến tích thành tổng, giảm nguy cơ tích nhiều xác suất nhỏ bị làm tròn thành 0; vì log tăng đơn điệu, nghiệm tối đa hóa log-likelihood trùng nghiệm MLE khi các biểu thức hợp lệ.

\[
\boxed{\hat\theta_{\mathrm{MLE}}
\in\arg\max_{\theta\in\Theta}\ell(\theta;D)}
\]

Ký hiệu \(\in\) nhắc rằng có thể tồn tại **nhiều nghiệm tối ưu**, hoặc một nghiệm nằm trên biên của miền tham số.

### 3.1. Ví dụ Bernoulli: tỷ lệ lỗi sản phẩm

Cho \(X_i=1\) nếu sản phẩm thứ \(i\) bị lỗi, \(X_i=0\) nếu không, với:

\[
X_i\mid p\sim\operatorname{Bernoulli}(p),
\qquad P(X_i=1\mid p)=p.
\]

Giả sử các quan sát độc lập có điều kiện theo cùng \(p\). Đặt \(s=\sum_i x_i\) là số sản phẩm lỗi, \(N-s\) là số không lỗi:

\[
L(p;D)=p^s(1-p)^{N-s},
\]

\[
\ell(p;D)=s\log p+(N-s)\log(1-p).
\]

Với \(0<s<N\), lấy đạo hàm:

\[
\frac{d\ell}{dp}=\frac{s}{p}-\frac{N-s}{1-p}.
\]

Cho đạo hàm bằng 0, ta được:

\[
\hat p_{\mathrm{MLE}}=\frac{s}{N}.
\]

Nếu kiểm tra 20 sản phẩm và thấy 12 sản phẩm lỗi, \(\hat p_{\mathrm{MLE}}=12/20=0{,}6\).

**Cảnh báo:** công thức là ước lượng theo giả định mỗi sản phẩm có chung \(p\), và mẫu đại diện cho quần thể cần dự đoán. Nếu 20 sản phẩm được lấy chỉ từ một ca sản xuất bất thường, giá trị \(0{,}6\) có thể không phù hợp cho toàn bộ nhà máy. Nếu \(s=0\) hoặc \(s=N\), MLE nằm trên biên \(p=0\) hoặc \(p=1\); điều này **không chứng minh** xác suất lỗi thật hoàn toàn bằng 0 hoặc 1.

### 3.2. Trường hợp đầy đủ nhưng nhiều nhóm đã biết

Giả sử nhãn dây chuyền của từng sản phẩm đã biết và có hai dây chuyền \(A,B\). Khi đó có thể chia dữ liệu theo nhóm:

\[
\hat p_A=\frac{s_A}{N_A},
\qquad
\hat p_B=\frac{s_B}{N_B},
\]

với \(N_A,N_B>0\). Nếu còn tham số tỷ trọng nhóm \(\pi_A=P(Z=A)\), và danh tính nhóm được quan sát đầy đủ, MLE của nó là \(\hat\pi_A=N_A/(N_A+N_B)\).

Ý tưởng quan trọng: **biết nhóm tạo dữ liệu** cho phép tách số liệu thành các phần đúng đối tượng. Nếu nhóm bị ẩn, ta không thể áp dụng ngay các công thức đếm này với một phép gán nhóm tùy ý.

## 4. MAP và Bayesian: sử dụng thông tin trước khi có dữ liệu

MLE tìm tham số làm dữ liệu quan sát có likelihood lớn nhất. Khi mẫu ít, nghiệm có thể dao động mạnh. Có thể biểu diễn thông tin trước bằng một **prior** \(p(\theta)\).

Theo Bayes:

\[
p(\theta\mid D)
=\frac{p(D\mid\theta)p(\theta)}{p(D)}.
\]

Ước lượng **maximum a posteriori (MAP)** chọn mode của posterior:

\[
\boxed{\hat\theta_{\mathrm{MAP}}
\in\arg\max_\theta
\big[\log p(D\mid\theta)+\log p(\theta)\big]}
\]

khi posterior có mật độ và mode được xác định. MAP có thể hiểu là tối ưu hóa likelihood cộng thêm một điều khoản ưu tiên tham số theo prior; prior **không phải** là dữ liệu được quan sát.

### 4.1. Ví dụ Beta–Bernoulli

Dùng prior \(p\sim\operatorname{Beta}(\alpha,\beta)\), với \(\alpha,\beta>0\). Quan sát \(s\) lần lỗi trong \(N\) sản phẩm cho:

\[
p\mid D
\sim\operatorname{Beta}(\alpha+s,\;\beta+N-s).
\]

Giả sử \(\alpha=\beta=2\), \(N=20\), \(s=12\). Khi đó:

\[
p\mid D\sim\operatorname{Beta}(14,10).
\]

So sánh ba đại lượng:

| Đại lượng | Công thức | Giá trị |
|---|---|---:|
| MLE | \(s/N\) | \(0{,}6000\) |
| MAP | \((\alpha+s-1)/(\alpha+\beta+N-2)\) | \(13/22\approx0{,}5909\) |
| Trung bình posterior | \((\alpha+s)/(\alpha+\beta+N)\) | \(14/24\approx0{,}5833\) |

Công thức MAP ở hàng trên áp dụng khi **hai tham số của posterior đều lớn hơn 1**, khiến mode nằm trong \((0,1)\). Nếu không, mode có thể ở biên và cần xử lý riêng.

Ba giá trị có thể khác nhau; không được gọi **trung bình posterior** là MAP. Nếu mục tiêu dự đoán xác suất lỗi cho sản phẩm tiếp theo dưới mô hình Beta–Bernoulli, trung bình posterior là xác suất dự báo Bayesian, còn MAP là một ước lượng điểm cho tham số.

### 4.2. Khi nào dùng MLE, MAP hay posterior đầy đủ?

| Cách tiếp cận | Nhận được gì? | Điểm cần lưu ý |
|---|---|---|
| MLE | Một hoặc nhiều tham số tối đa likelihood | Không diễn tả trực tiếp bất định của tham số |
| MAP | Một hoặc nhiều tham số tối đa posterior | Phụ thuộc prior; mode có thể phụ thuộc cách tham số hóa |
| Bayesian đầy đủ | Phân phối posterior của tham số, từ đó suy luận và dự báo | Có thể khó tích phân, cần kỹ thuật xấp xỉ hoặc lấy mẫu |

**Sai số do thiếu dữ liệu** không nhất thiết được giải quyết bằng chọn MAP. Nếu mô hình sai giả định hoặc dữ liệu có sai lệch chọn mẫu, cả MLE lẫn MAP vẫn có thể đưa ra kết luận thiếu tin cậy.

## 5. Khi có biến ẩn: likelihood quan sát là phép lấy biên

Giả sử \(X\) được quan sát, \(Z\) bị ẩn, \(\theta\) là tham số. Mô hình xác định phân phối chung \(p(x,z\mid\theta)\).

Nếu biết cả \(x,z\), ta có **complete-data likelihood**:

\[
L_c(\theta;x,z)=p(x,z\mid\theta).
\]

Khi chỉ thấy \(x\), likelihood hợp lệ để học tham số phải **cộng hoặc tích phân qua mọi giá trị \(z\) có thể**:

\[
\boxed{p(x\mid\theta)
=\sum_z p(x,z\mid\theta)}
\quad\text{với biến ẩn rời rạc},
\]

hoặc

\[
\boxed{p(x\mid\theta)
=\int p(x,z\mid\theta)\,dz}
\quad\text{với biến ẩn liên tục}.
\]

Đây là **observed-data likelihood**: dữ liệu dùng để tính likelihood chính là những gì thực sự quan sát được.

Với \(N\) quan sát độc lập, mỗi quan sát có biến ẩn \(Z_i\):

\[
\ell_{\mathrm{obs}}(\theta)
=\sum_{i=1}^{N}
\log\left(\sum_{z_i}p(x_i,z_i\mid\theta)\right).
\]

**Chỗ khó:** log nằm **ngoài** phép cộng, nên nhìn chung:

\[
\log\left(\sum_z p(x,z\mid\theta)\right)
\ne \sum_z \log p(x,z\mid\theta).
\]

Không thể đơn giản xem mỗi biến ẩn như nhãn đã biết rồi tối ưu hóa các nhóm riêng biệt. Bỏ qua \(Z\) hoặc gán cứng theo một dự đoán tùy ý có thể làm sai likelihood và che mất bất định về nhóm.

### 5.1. Ví dụ hỗn hợp hai thành phần

Cho \(Z_i\in\{A,B\}\) và:

\[
P(Z_i=A)=\pi_A,\qquad
P(Z_i=B)=\pi_B=1-\pi_A.
\]

Mỗi lần quan sát, ta có số mặt ngửa \(K_i\) trong \(n_i\) lần tung:

\[
K_i\mid Z_i=A\sim\operatorname{Binomial}(n_i,\theta_A),
\]

\[
K_i\mid Z_i=B\sim\operatorname{Binomial}(n_i,\theta_B).
\]

Nhưng không biết \(Z_i\). Khi đó:

\[
p(k_i\mid n_i,\theta)
=\pi_A\operatorname{Bin}(k_i;n_i,\theta_A)
+\pi_B\operatorname{Bin}(k_i;n_i,\theta_B),
\]

với

\[
\operatorname{Bin}(k;n,p)
=\binom{n}{k}p^k(1-p)^{n-k}.
\]

Tham số cần học là \(\theta=(\pi_A,\theta_A,\theta_B)\). Không biết đồng xu dùng trong từng nhóm làm phép tính ước lượng tham số trở thành một bài toán có **biến ẩn**.

## 6. Thuật toán Expectation–Maximization (EM)

**EM** là phương pháp lặp để tìm nghiệm khả dĩ cho bài toán tối đa hóa likelihood khi tồn tại biến ẩn hoặc dữ liệu thiếu, trong trường hợp suy luận các kỳ vọng điều kiện và cập nhật tham số đủ khả thi.

Với \(x\) là dữ liệu quan sát, \(z\) là biến ẩn, cách nhìn qua hai bước:

- **E-step (Expectation):** từ tham số hiện tại \(\theta^{(t)}\), tính phân phối của biến ẩn khi biết dữ liệu quan sát: \(q^{(t)}(z)=p(z\mid x,\theta^{(t)})\), rồi lấy kỳ vọng log-likelihood đầy đủ.
- **M-step (Maximization):** cố định phân phối \(q^{(t)}\), tối đa hóa kỳ vọng đó để cập nhật \(\theta^{(t+1)}\).

Định nghĩa:

\[
Q(\theta\mid\theta^{(t)})
=E_{Z\mid X=x,\theta^{(t)}}
\big[\log p(x,Z\mid\theta)\big].
\]

Bước cập nhật chuẩn:

\[
\boxed{
\theta^{(t+1)}
\in\arg\max_{\theta}Q(\theta\mid\theta^{(t)})
}.
\]

Sau đó lặp E-step và M-step cho đến khi thỏa tiêu chí dừng đã xác định.

### 6.1. Vì sao E-step có ý nghĩa?

Khi chưa biết mỗi quan sát thuộc nhóm nào, thay vì tự chọn một nhóm duy nhất, E-step tính **xác suất hậu nghiệm thuộc nhóm** dựa trên dữ liệu và tham số hiện tại.

Với mô hình hỗn hợp \(K\) thành phần, trách nhiệm của thành phần \(k\) đối với quan sát \(x_i\) là:

\[
\gamma_{ik}
=P(Z_i=k\mid x_i,\theta^{(t)})
=\frac{
\pi_k^{(t)}p(x_i\mid Z_i=k,\theta_k^{(t)})
}{
\sum_{j=1}^{K}\pi_j^{(t)}
p(x_i\mid Z_i=j,\theta_j^{(t)})
}.
\]

Đây là **soft assignment**. Với mỗi \(i\):

\[
0\le\gamma_{ik}\le1,\qquad\sum_{k=1}^{K}\gamma_{ik}=1.
\]

Một quan sát có thể thuộc nhóm A với xác suất 0,9 và nhóm B với xác suất 0,1; M-step dùng cả hai trọng số đó thay vì nhất quyết gán A.

### 6.2. M-step của hỗn hợp hai đồng xu

Giả sử có \(m\) **nhóm tung** đã quan sát, với mỗi nhóm \(i\) ghi \((n_i,k_i)\), và \(\gamma_{iA}=P(Z_i=A\mid n_i,k_i)\).

Sau E-step, cập nhật tỷ trọng:

\[
\pi_A^{\mathrm{new}}=\frac{1}{m}\sum_{i=1}^{m}\gamma_{iA},
\qquad \pi_B^{\mathrm{new}}=1-\pi_A^{\mathrm{new}}.
\]

Cập nhật xác suất ngửa của từng đồng xu:

\[
\theta_A^{\mathrm{new}}
=\frac{\sum_i\gamma_{iA}k_i}
{\sum_i\gamma_{iA}n_i},
\]

\[
\theta_B^{\mathrm{new}}
=\frac{\sum_i(1-\gamma_{iA})k_i}
{\sum_i(1-\gamma_{iA})n_i}.
\]

Đây là các tỷ lệ **số ngửa có trọng số / số lần tung có trọng số**. Mẫu số của \(\pi_A\) là **số nhóm** \(m\), còn mẫu số của \(\theta_A\) là **số lượt tung quy đổi**. Nhầm hai mẫu số là lỗi thường gặp.

Các công thức giả định nhóm độc lập với nhau, mỗi nhóm được sinh từ một trong hai đồng xu, và trong mỗi nhóm các lần tung độc lập có điều kiện theo đồng xu đó. Nếu tổng trọng số của một thành phần bằng 0, công thức cập nhật tham số thành phần ấy không xác định; phải có quy tắc xử lý, chẳng hạn khởi tạo lại hoặc loại thành phần theo một chính sách đã chọn.

### 6.3. EM và cận dưới của log-likelihood

Đặt một phân phối tùy ý \(q(z)\) trên biến ẩn. Từ tính chất của phân phối có điều kiện:

\[
\log p(x\mid\theta)
=\mathcal F(q,\theta)
+D_{\mathrm{KL}}\!\left(
q(z)\,\|\,p(z\mid x,\theta)
\right),
\]

trong đó

\[
\mathcal F(q,\theta)
=E_{q(z)}[\log p(x,z\mid\theta)]
+H(q)
\]

và \(H(q)=-E_q[\log q(z)]\) là entropy. Vì KL không âm:

\[
\mathcal F(q,\theta)\le\log p(x\mid\theta).
\]

**E-step** chọn \(q^{(t)}(z)=p(z\mid x,\theta^{(t)})\), khiến cận dưới chạm log-likelihood tại \(\theta^{(t)}\). **M-step** tăng cận dưới theo \(\theta\) với \(q^{(t)}\) cố định. Từ đó, dưới các giả định và cập nhật chính xác, thuật toán có tính chất:

\[
\ell_{\mathrm{obs}}(\theta^{(t+1)})
\ge\ell_{\mathrm{obs}}(\theta^{(t)}).
\]

Bảo đảm **không giảm likelihood quan sát** của EM chuẩn không đồng nghĩa nó tìm được nghiệm tối ưu toàn cục, không bảo đảm tham số có ý nghĩa nhân quả và không thay thế kiểm tra chất lượng trên dữ liệu chưa thấy.

**Generalized EM** có thể chỉ cần M-step **tăng** \(Q\), thay vì tìm cực đại tuyệt đối, để duy trì lập luận tăng cận dưới khi các điều kiện phù hợp. Với E-step xấp xỉ, suy luận lấy mẫu hoặc tối ưu hóa không chính xác, cần kiểm tra riêng loại bảo đảm nào còn đúng.

## 7. Ví dụ tính tay một vòng EM

Giả sử có **hai nhóm**, mỗi nhóm tung đồng xu **4 lần**. Quan sát:

- Nhóm 1: \(n_1=4\), \(k_1=1\) mặt ngửa.
- Nhóm 2: \(n_2=4\), \(k_2=3\) mặt ngửa.

Không biết nhóm nào sử dụng đồng xu A hoặc B. Khởi tạo:

\[
\pi_A^{(0)}=\pi_B^{(0)}=0{,}5,
\qquad\theta_A^{(0)}=0{,}25,
\qquad\theta_B^{(0)}=0{,}75.
\]

### Bước E: tính xác suất thuộc nhóm

Với nhóm 1 có \(k_1=1\):

\[
\begin{aligned}
P(K_1=1\mid Z_1=A)
&=\binom41(0{,}25)^1(0{,}75)^3
=0{,}421875,\\
P(K_1=1\mid Z_1=B)
&=\binom41(0{,}75)^1(0{,}25)^3
=0{,}046875.
\end{aligned}
\]

Khi hai nhóm có tỷ trọng tiên nghiệm bằng nhau:

\[
\gamma_{1A}
=\frac{0{,}5\cdot0{,}421875}
{0{,}5\cdot0{,}421875+0{,}5\cdot0{,}046875}
=0{,}9.
\]

Tương tự với nhóm 2 có \(k_2=3\):

\[
\gamma_{2A}=0{,}1,
\qquad
\gamma_{1B}=0{,}1,\quad\gamma_{2B}=0{,}9.
\]

Bảng trọng số E-step:

| Nhóm | \(n_i\) | \(k_i\) | \(\gamma_{iA}\) | \(\gamma_{iB}\) |
|---|---:|---:|---:|---:|
| 1 | 4 | 1 | 0,9 | 0,1 |
| 2 | 4 | 3 | 0,1 | 0,9 |

### Bước M: cập nhật tham số

Tỷ trọng nhóm:

\[
\pi_A^{(1)}=\frac{0{,}9+0{,}1}{2}=0{,}5,
\qquad \pi_B^{(1)}=0{,}5.
\]

Xác suất ngửa:

\[
\theta_A^{(1)}
=\frac{0{,}9\cdot1+0{,}1\cdot3}
{0{,}9\cdot4+0{,}1\cdot4}
=\frac{1{,}2}{4}=0{,}30,
\]

\[
\theta_B^{(1)}
=\frac{0{,}1\cdot1+0{,}9\cdot3}
{0{,}1\cdot4+0{,}9\cdot4}
=\frac{2{,}8}{4}=0{,}70.
\]

### Đối chiếu observed-data likelihood

Với tham số khởi tạo:

\[
P(K_1=1)
=0{,}5\cdot0{,}421875
+0{,}5\cdot0{,}046875
=0{,}234375.
\]

Do đối xứng, \(P(K_2=3)=0{,}234375\). Likelihood hai quan sát:

\[
L^{(0)}_{\mathrm{obs}}
=0{,}234375^2\approx0{,}054932.
\]

Sau cập nhật \((\theta_A,\theta_B)=(0{,}3,0{,}7)\):

\[
P(K_1=1)
=\tfrac12\binom41(0{,}3)(0{,}7)^3
+\tfrac12\binom41(0{,}7)(0{,}3)^3
=0{,}2436.
\]

Đối xứng cho \(P(K_2=3)=0{,}2436\), nên:

\[
L^{(1)}_{\mathrm{obs}}
=0{,}2436^2\approx0{,}059341
> L^{(0)}_{\mathrm{obs}}.
\]

Likelihood quan sát tăng sau một vòng EM. **Đây là ví dụ chỉ có hai nhóm với tổng tám lượt tung**; các tham số học được chưa đủ căn cứ để suy ra hai nhóm đồng xu thật sự có xác suất ngửa khác nhau như vậy. Cần thêm dữ liệu, nhiều khởi tạo và đánh giá ngoài mẫu.

## 8. Mã Python: một bước EM với log-likelihood ổn định

Ví dụ dưới đây chỉ dùng thư viện chuẩn Python. Mô hình gồm **hai thành phần nhị thức**, mỗi quan sát là cặp \((n_i,k_i)\). Hàm `logsumexp` được dùng để tránh lấy log trực tiếp của tổng các xác suất rất nhỏ.

```python
import math


def logsumexp_two(a, b):
    m = max(a, b)
    return m + math.log(math.exp(a - m) + math.exp(b - m))


def log_binomial_pmf(k, n, p):
    if not (0 <= k <= n and n >= 1 and 0.0 < p < 1.0):
        raise ValueError("Can n >= 1, 0 <= k <= n, 0 < p < 1")
    log_choose = math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)
    return log_choose + k * math.log(p) + (n - k) * math.log1p(-p)


def expectation(data, pi_a, theta_a, theta_b):
    if not (0.0 < pi_a < 1.0):
        raise ValueError("Can 0 < pi_a < 1")
    weights_a = []
    total_log_likelihood = 0.0
    for n, k in data:
        log_a = math.log(pi_a) + log_binomial_pmf(k, n, theta_a)
        log_b = math.log1p(-pi_a) + log_binomial_pmf(k, n, theta_b)
        log_denominator = logsumexp_two(log_a, log_b)
        weights_a.append(math.exp(log_a - log_denominator))
        total_log_likelihood += log_denominator
    return weights_a, total_log_likelihood


def maximization(data, weights_a):
    if len(data) != len(weights_a) or not data:
        raise ValueError("So quan sat va trong so phai khop, khong rong")

    weights_b = [1.0 - w for w in weights_a]
    trials_a = sum(w * n for (n, k), w in zip(data, weights_a))
    trials_b = sum(w * n for (n, k), w in zip(data, weights_b))
    if trials_a <= 0.0 or trials_b <= 0.0:
        raise ValueError("Thanh phan rong: can khoi tao lai hoac chon mo hinh khac")

    pi_a = sum(weights_a) / len(data)
    theta_a = sum(w * k for (n, k), w in zip(data, weights_a)) / trials_a
    theta_b = sum(w * k for (n, k), w in zip(data, weights_b)) / trials_b
    return pi_a, theta_a, theta_b


data = [(4, 1), (4, 3)]
pi_a, theta_a, theta_b = 0.5, 0.25, 0.75

weights_a, before = expectation(data, pi_a, theta_a, theta_b)
print("Responsibilities A:", weights_a)  # Gan [0.9, 0.1]

pi_a, theta_a, theta_b = maximization(data, weights_a)
_, after = expectation(data, pi_a, theta_a, theta_b)

print("Tham so sau 1 vong:", pi_a, theta_a, theta_b)
# Gan 0.5, 0.3, 0.7

print("Log-likelihood:", before, "->", after)
assert after >= before - 1e-12
```

Để chạy EM nhiều vòng, lặp `expectation → maximization`, đo observed log-likelihood sau mỗi vòng và dừng theo tiêu chí được khai báo trước. Đoạn mã cố ý chỉ minh họa **một vòng** với tham số trong \((0,1)\). Trong chương trình thực tế phải xử lý đúng biên \(p=0\) hoặc \(p=1\), thành phần có trọng số quá nhỏ và số học với dữ liệu rất lớn. Không tự động cắt mọi tham số bằng cùng một epsilon rồi bỏ qua ảnh hưởng đến likelihood.

Một tiêu chí dừng tham khảo là:

\[
|\ell^{(t+1)}-\ell^{(t)}|
\le \varepsilon_{\mathrm{abs}}
+\varepsilon_{\mathrm{rel}}\max(1,|\ell^{(t)}|),
\]

kết hợp **số vòng lặp tối đa**, kiểm tra tham số, và cảnh báo nếu log-likelihood giảm bất thường. Ngưỡng dừng phải chọn theo quy mô dữ liệu, kiểu số và mục tiêu mô hình.

## 9. Mở rộng: hỗn hợp Gaussian (Gaussian Mixture Model)

EM không giới hạn cho biến nhị phân. Với quan sát liên tục \(x_i\in\mathbb R^d\), mô hình hỗn hợp Gaussian \(K\) thành phần giả định:

\[
p(x_i\mid\theta)
=\sum_{k=1}^{K}\pi_k\,
\mathcal N(x_i\mid\mu_k,\Sigma_k),
\]

trong đó:

- \(\pi_k\ge0,\ \sum_k\pi_k=1\): tỷ trọng thành phần;
- \(\mu_k\in\mathbb R^d\): vectơ trung bình;
- \(\Sigma_k\): ma trận hiệp phương sai đối xứng xác định dương trong trường hợp mật độ Gaussian đầy đủ.

**E-step** tính:

\[
\gamma_{ik}
=\frac{\pi_k\,\mathcal N(x_i\mid\mu_k,\Sigma_k)}
{\sum_j\pi_j\,\mathcal N(x_i\mid\mu_j,\Sigma_j)}.
\]

Đặt \(N_k=\sum_{i=1}^N\gamma_{ik}\). **M-step** cho mô hình Gaussian đầy đủ không ràng buộc (khi \(N_k>0\)):

\[
\pi_k^{\mathrm{new}}=\frac{N_k}{N},
\]

\[
\mu_k^{\mathrm{new}}
=\frac{1}{N_k}\sum_i\gamma_{ik}x_i,
\]

\[
\Sigma_k^{\mathrm{new}}
=\frac{1}{N_k}\sum_i
\gamma_{ik}(x_i-\mu_k^{\mathrm{new}})
(x_i-\mu_k^{\mathrm{new}})^\top.
\]

Lưu ý: mẫu số là \(N_k\), không phải \(N_k-1\). Đây là cập nhật tối đa likelihood có trọng số, không phải công thức phương sai mẫu không chệch thông thường.

### Những điểm cần kiểm tra với GMM

- **Khởi tạo:** chọn tâm ban đầu và ma trận hiệp phương sai hợp lý; chạy nhiều seed vì các nghiệm khác nhau có thể là cực trị địa phương.
- **Suy biến:** một thành phần có thể co hiệp phương sai về gần 0 quanh một hoặc ít điểm dữ liệu, khiến likelihood GMM Gaussian không bị chặn trên. Có thể cần ràng buộc hiệp phương sai, regularization, prior hoặc loại nghiệm suy biến.
- **Thứ nguyên và thang đo:** nếu đặc trưng chênh lệch đơn vị quá nhiều, việc khởi tạo và ước lượng hiệp phương sai có thể khó ổn định.
- **Khả năng định danh:** hoán đổi nhãn thành phần 1 và 2 cho cùng phân phối hỗn hợp. Không diễn giải số thứ tự thành phần như một danh tính vật lý bất biến.
- **Ý nghĩa cụm:** thành phần thống kê không tự động tương ứng với “loại khách hàng thật” hoặc quan hệ nhân quả. Cần đối chiếu bằng hiểu biết nghiệp vụ và dữ liệu ngoài mẫu.

Nếu dùng thư viện để fit GMM, nên báo cáo số thành phần, cấu trúc hiệp phương sai, cách khởi tạo, ngưỡng dừng, log-likelihood và kiểm tra kết quả trên tập validation. BIC/AIC có thể hỗ trợ so sánh một số mô hình trong những điều kiện thích hợp, nhưng không thay thế kiểm tra khả năng khái quát hóa, độ ổn định và ý nghĩa quyết định.

## 10. Dữ liệu thiếu: một dạng biến chưa quan sát

Một cột **bị thiếu giá trị** có thể được coi là biến chưa quan sát. Chẳng hạn, hồ sơ khách hàng có tuổi \(A\), thu nhập \(I\) và khả năng mua \(Y\), nhưng một số hồ sơ không ghi nhận \(I\).

Đặt:

- \(x_{\mathrm{obs}}\): các giá trị thực sự quan sát;
- \(x_{\mathrm{mis}}\): các giá trị thiếu;
- \(R\): mẫu hình chỉ báo giá trị nào bị thiếu.

Nếu mô hình cho phân phối chung \(p(x_{\mathrm{obs}},x_{\mathrm{mis}}\mid\theta)\), likelihood của phần đã quan sát là:

\[
p(x_{\mathrm{obs}}\mid\theta)
=\int p(x_{\mathrm{obs}},x_{\mathrm{mis}}\mid\theta)\,
dx_{\mathrm{mis}}.
\]

Với biến thiếu rời rạc, thay tích phân bằng tổng. E-step của EM có thể tính phân phối có điều kiện \(p(x_{\mathrm{mis}}\mid x_{\mathrm{obs}},\theta^{(t)})\), sau đó M-step cập nhật \(\theta\).

Tuy nhiên, dữ liệu thiếu **không phải lúc nào cũng bỏ qua cơ chế thiếu một cách hợp lệ**.

| Cơ chế | Ý nghĩa | Ví dụ minh họa |
|---|---|---|
| **MCAR** – Missing Completely at Random | Xác suất thiếu không phụ thuộc giá trị quan sát và giá trị chưa quan sát trong mô hình xem xét | Một số bản ghi bị mất do lỗi ghi log ngẫu nhiên |
| **MAR** – Missing at Random | Sau khi đã điều kiện theo dữ liệu quan sát, xác suất thiếu không phụ thuộc giá trị còn thiếu | Mức thiếu thu nhập thay đổi theo nhóm tuổi đã được ghi nhận, không thay đổi thêm theo thu nhập thật trong từng nhóm tuổi |
| **MNAR** – Missing Not at Random | Xác suất thiếu vẫn phụ thuộc giá trị chưa quan sát, kể cả sau khi biết các biến quan sát | Người thu nhập rất cao có xu hướng bỏ trống trường thu nhập ngay cả khi đã xét tuổi |

Đây là **các giả định về cơ chế sinh dữ liệu thiếu**, không thể phân biệt chắc chắn tất cả chỉ từ bảng dữ liệu thiếu hiện có.

Dưới các điều kiện phù hợp (ví dụ cơ chế MAR và tham số của mô hình dữ liệu, cơ chế thiếu tách biệt theo nghĩa cần thiết), có thể suy luận với likelihood phần dữ liệu quan sát và bỏ qua mô hình tường minh cho \(R\). Với MNAR, thường cần mô hình thêm \(p(R\mid x_{\mathrm{obs}},x_{\mathrm{mis}},\psi)\), thông tin ngoài dữ liệu hoặc phân tích độ nhạy theo giả định.

**Không nhầm:** điền mọi giá trị thiếu bằng trung bình rồi xem là quan sát thật có thể giảm giả tạo phương sai và gây thiên lệch; cách điền đơn giản đôi khi hữu ích làm baseline nhưng cần đánh giá riêng. Dù dùng EM hay imputing, chỉ học tham số và xử lý thiếu trên **dữ liệu train phù hợp**, rồi áp dụng cho validation/test, để tránh rò rỉ thông tin.

## 11. Khi nào EM không phải lựa chọn thích hợp?

EM phát huy tác dụng khi phân phối hậu nghiệm của biến ẩn và bài toán tối ưu hóa có cấu trúc thuận lợi. Tuy nhiên:

1. **E-step khó tính chính xác:** số cấu hình biến ẩn có thể tăng theo cấp số mũ, hoặc tích phân có chiều rất cao. Một số mô hình dùng suy luận động (ví dụ forward–backward cho HMM), suy luận biến phân hoặc lấy mẫu.
2. **M-step không có công thức đóng:** có thể cần tối ưu số bên trong M-step, kèm kiểm tra mức tăng \(Q\) và tính ổn định.
3. **Điểm khởi tạo xấu:** EM có thể hội tụ tới nghiệm không tốt hoặc nghiệm suy biến; dùng nhiều khởi tạo và so sánh trên dữ liệu ngoài mẫu.
4. **Không định danh:** hai bộ tham số khác nhau có thể biểu diễn cùng phân phối dữ liệu quan sát. Một lượng dữ liệu rất lớn cũng không nhất thiết khôi phục được tham số duy nhất.
5. **Mô hình sai giả định:** ví dụ bỏ qua phụ thuộc theo thời gian hoặc chọn hỗn hợp Gaussian cho dữ liệu đuôi rất nặng. Tăng likelihood train không khắc phục được phân phối mô hình hóa sai.

Các phương pháp thay thế hoặc bổ sung gồm tối ưu trực tiếp observed-data log-likelihood khi tính được đạo hàm, suy luận Bayesian, variational inference, Monte Carlo EM hoặc thuật toán chuyên biệt cho cấu trúc mô hình.

**Hard EM** hoặc cách gán nhóm “chắc chắn nhất” rồi ước lượng lại thường đơn giản hơn, nhưng khác EM mềm. Không được tự nhận bảo đảm likelihood không giảm của **EM chuẩn** khi dùng phiên bản gán cứng hoặc các xấp xỉ không có chứng minh tương ứng.

## 12. Quy trình huấn luyện và kiểm tra mô hình có biến ẩn

Có thể triển khai một quy trình từ bài toán thực tế tới mô hình có thể đánh giá:

### Bước 1 – Định nghĩa biến và thời điểm biết dữ liệu

Nêu rõ biến quan sát \(X\), biến ẩn \(Z\), tham số \(\theta\), miền giá trị, đơn vị đo và giả định giữa các mẫu. Trong một hệ thống dự đoán tương lai, chỉ dùng thông tin sẵn có tại **thời điểm ra dự đoán**.

### Bước 2 – Viết likelihood quan sát đúng

Từ mô hình sinh dữ liệu \(p(X,Z\mid\theta)\), viết:

\[
p(X\mid\theta)=\sum_Z p(X,Z\mid\theta)
\quad\text{hoặc}\quad
\int p(X,Z\mid\theta)\,dZ.
\]

Kiểm tra mô hình đã được chuẩn hóa, các xác suất/tổng trọng số hợp lệ và sự phụ thuộc theo nhóm hoặc theo thời gian có được mô tả đúng không.

### Bước 3 – Lựa chọn cách ước lượng

Nếu không có biến ẩn và công thức đơn giản, bắt đầu bằng MLE hoặc MAP. Khi có biến ẩn và E/M-step tính được, EM là ứng viên. Nếu E-step không khả thi, cân nhắc mô hình/suy luận thay thế có kiểm chứng.

### Bước 4 – Chọn khởi tạo và ràng buộc

Thiết lập seed, nhiều khởi tạo hợp lý, giới hạn miền tham số, prior hoặc regularization khi cần. Với GMM, theo dõi ma trận hiệp phương sai gần suy biến; với mô hình đếm, kiểm tra thành phần có trọng số quá nhỏ.

### Bước 5 – Tính xác suất bằng thuật toán số ổn định

Dùng **log-likelihood**, **log-sum-exp**, log-gamma cho hệ số tổ hợp lớn, và các hàm chuyên dụng để tính xác suất rất nhỏ. Đặt kiểm tra tính hữu hạn, tổng trách nhiệm bằng 1 theo từng quan sát, tham số nằm trong miền hợp lệ.

### Bước 6 – Theo dõi hội tụ và khả năng khái quát hóa

Ghi log-likelihood quan sát sau mỗi vòng; so sánh nhiều seed và ghi rõ lý do dừng. Tách **train/validation/test** theo cách phản ánh triển khai (ví dụ theo thời gian hoặc theo khách hàng). Chọn mô hình trên validation, báo cáo kết quả cuối trên test độc lập.

**Một log-likelihood train tăng đều chỉ chứng minh thuật toán đang tối ưu mục tiêu train theo cách đã thiết kế, không chứng minh mô hình sẽ dự báo tốt trên dữ liệu mới.**

### Bước 7 – Kiểm tra phân phối dự đoán và kết quả theo nhóm

Với mô hình phân loại, xem calibration, log loss/Brier score và mức chi phí ở ngưỡng quyết định. Với mô hình sinh dữ liệu liên tục, xem negative log-likelihood trên test, sự khớp của đuôi phân phối và dự đoán các quan sát mới. Với mô hình cụm, kiểm tra tính ổn định thành phần và khả năng giải thích; **không coi phân cụm mềm là nhãn thật**.

### Bước 8 – Theo dõi sau triển khai

Nếu tỷ lệ nhóm, phân phối đặc trưng hoặc cơ chế thiếu dữ liệu thay đổi, tham số cũ có thể không còn đúng. Theo dõi drift, các nhóm ít mẫu, độ trễ có nhãn và sự thay đổi mức tin cậy của dự đoán. Định kỳ kiểm tra liệu giả định mô hình vẫn phù hợp.

## 13. Những nhầm lẫn cần tránh

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “MLE là xác suất cao nhất của tham số.” | Với tiếp cận tham số cố định, MLE là giá trị tối đa hóa likelihood của dữ liệu đã quan sát; muốn gán phân phối cho tham số cần mô hình Bayesian hoặc cách suy luận tương ứng. |
| “MAP chính là trung bình posterior.” | MAP là **mode** của posterior; trung bình posterior là một thống kê khác. |
| “Thấy \(X\) nhưng không thấy \(Z\) thì có thể bỏ \(Z\) khỏi công thức.” | Cần **lấy biên** qua các giá trị \(Z\) có thể, hoặc dùng phép xấp xỉ có giải thích. |
| “E-step gán mỗi điểm vào một cụm duy nhất.” | EM chuẩn dùng **phân phối hậu nghiệm/trọng số mềm**, không gán cứng theo mặc định. |
| “EM luôn tìm nghiệm tốt nhất.” | EM chuẩn chỉ bảo đảm likelihood không giảm trong những điều kiện phù hợp; có thể mắc cực trị địa phương hoặc suy biến. |
| “EM dừng thì mô hình đã học đúng.” | Cần kiểm tra log-likelihood, khởi tạo, chất lượng dự đoán ngoài mẫu và giả định mô hình. |
| “Mọi giá trị thiếu đều là MAR.” | Cần lý giải cơ chế thiếu; MNAR có thể đòi hỏi mô hình thêm hoặc kiểm tra độ nhạy. |
| “Cụm số 1 ở hai lần huấn luyện là một nhóm thật giống nhau.” | Thành phần mô hình hỗn hợp có thể hoán đổi nhãn hoặc thay đổi với khởi tạo/dữ liệu. |
| “Tăng số thành phần luôn tốt.” | Có thể gây overfitting hoặc suy biến; cần so sánh trên validation và kiểm tra độ ổn định. |

## 14. Bài tập tự luyện

### Bài 1 – Ước lượng từ dữ liệu đầy đủ

Một nhóm kiểm tra độc lập (giả định) **20 sản phẩm** và thấy **12 sản phẩm lỗi**. Mô hình \(X_i\mid p\sim\operatorname{Bernoulli}(p)\).

1. Viết likelihood và log-likelihood của dữ liệu.
2. Tính MLE của \(p\).
3. Với prior \(\operatorname{Beta}(2,2)\), tìm phân phối posterior, MAP và trung bình posterior.
4. Vì sao không nên kết luận từ dữ liệu này rằng “xác suất lỗi thật chắc chắn là 60%”?

### Bài 2 – Một vòng EM cho hai đồng xu

Hai nhóm tung đồng xu có dữ liệu \((n_1,k_1)=(4,1)\) và \((n_2,k_2)=(4,3)\). Khởi tạo \(\pi_A=\pi_B=0{,}5\), \(\theta_A=0{,}25\), \(\theta_B=0{,}75\).

1. Tính \(P(k_1=1\mid Z_1=A)\) và \(P(k_1=1\mid Z_1=B)\).
2. Tính \(\gamma_{1A}\) và \(\gamma_{2A}\).
3. Cập nhật \(\pi_A,\theta_A,\theta_B\) sau M-step.
4. Giải thích tại sao phép tính này khác cách gán nhóm 1 chắc chắn dùng đồng xu A rồi nhóm 2 chắc chắn dùng đồng xu B.

### Bài 3 – Viết likelihood quan sát

Cho \(X\) là điểm số quan sát liên tục và \(Z\in\{1,2,3\}\) là nhóm ẩn. Tỷ trọng nhóm \(\pi_1,\pi_2,\pi_3\), mật độ điều kiện nhóm \(f_k(x)\).

1. Viết \(p(x\mid\theta)\) khi chưa biết \(Z\).
2. Viết trách nhiệm \(\gamma_k(x)\).
3. Kiểm tra điều kiện \(\sum_k\gamma_k(x)=1\) nếu \(p(x\mid\theta)>0\).
4. Điều gì xảy ra nếu dùng trực tiếp \(\log f_1(x)+\log f_2(x)+\log f_3(x)\) thay cho log-likelihood quan sát?

### Bài 4 – Dữ liệu thiếu và giả định

Một mô hình dự báo nguy cơ nghỉ việc dùng dữ liệu tuổi, phòng ban, lương. Mức lương bị thiếu ở 30% hồ sơ; hiện tượng này xuất hiện nhiều hơn ở phòng quản lý và trong cùng một phòng, những người có thu nhập cao nhất cũng thường không khai báo.

1. Vì sao không thể mặc định dữ liệu thiếu là MCAR?
2. Trong tình huống mô tả, vì sao có dấu hiệu MNAR ngay cả khi đã điều kiện theo phòng ban?
3. Nếu muốn phân tích độ nhạy của dự báo, cần đặt ra hoặc thu thập thêm những thông tin nào?
4. Nêu một lỗi rò rỉ dữ liệu dễ mắc nếu điền giá trị thiếu trước khi chia train/test.

### Bài 5 – Chọn phương pháp và đánh giá

Một nhóm muốn dùng GMM để phân cụm điểm giao dịch hai chiều, thử \(K=2,3,5\).

1. Ghi các tham số của GMM \(K\) thành phần.
2. Đề xuất tối thiểu ba kiểm tra về số học, hội tụ và khởi tạo.
3. Nêu vì sao log-likelihood train tốt nhất chưa đủ chọn \(K\).
4. Vì sao hai mô hình có thể đảo số hiệu thành phần mà vẫn biểu diễn cùng phân phối?

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Với \(s=12,N=20\), \(L(p)=p^{12}(1-p)^8\), \(\ell(p)=12\log p+8\log(1-p)\). MLE \(12/20=0{,}6\). Prior \(\operatorname{Beta}(2,2)\) cho posterior \(\operatorname{Beta}(14,10)\), MAP \(13/22\approx0{,}5909\), trung bình posterior \(14/24\approx0{,}5833\). Do mẫu nhỏ, phụ thuộc giả định độc lập và đại diện, còn bất định về tham số.

**Bài 2.** \(P(k_1=1\mid A)=0{,}421875\), \(P(k_1=1\mid B)=0{,}046875\). \(\gamma_{1A}=0{,}9\), \(\gamma_{2A}=0{,}1\). Sau M-step: \(\pi_A=0{,}5\), \(\theta_A=0{,}3\), \(\theta_B=0{,}7\). EM dùng thông tin chưa chắc chắn qua trọng số mềm; gán cứng sẽ cho \(\theta_A=1/4=0{,}25\), \(\theta_B=3/4=0{,}75\) ngay ở vòng đếm đó và là thuật toán khác.

**Bài 3.** \(p(x\mid\theta)=\sum_{k=1}^3\pi_k f_k(x)\). \(\gamma_k(x)=\pi_k f_k(x)/\sum_j\pi_jf_j(x)\), nên tổng bằng 1 khi mẫu số dương. Tổng log các mật độ điều kiện riêng lẻ không phải log của mật độ hỗn hợp, không phản ánh đúng việc chỉ có một nhóm ẩn sinh ra mỗi quan sát.

**Bài 4.** Mức thiếu thay đổi theo phòng ban nên không phải MCAR theo mô tả. Trong cùng phòng, nếu việc không khai phụ thuộc thu nhập thực tế chưa quan sát thì là dấu hiệu MNAR. Cần tìm quy tắc thu thập, mẫu kiểm chứng ngoài, nhóm có đủ thông tin, và thử các kịch bản cơ chế thiếu khác nhau. Điền lương bằng trung bình cả dữ liệu rồi mới tách train/test gây rò rỉ thống kê từ test.

**Bài 5.** GMM có tỷ trọng \(\pi_k\), trung bình \(\mu_k\) và hiệp phương sai \(\Sigma_k\) cho từng thành phần. Kiểm tra tổng \(\pi_k=1\), tính hữu hạn của log-likelihood, trị riêng/độ xác định dương của \(\Sigma_k\), nhiều seed, sự suy biến và lý do dừng. So sánh likelihood ngoài mẫu, độ ổn định, độ phức tạp và ý nghĩa thực tế; thêm thành phần có thể chỉ làm khớp nhiễu. Hoán đổi nhãn \(1\leftrightarrow2\) và hoán đổi đồng thời các tham số tương ứng không làm thay đổi tổng hỗn hợp.

</details>

## 15. Mẫu đặc tả bài toán học tham số

Trước khi huấn luyện, nên có một bản đặc tả ngắn:

| Thành phần | Nội dung cần ghi |
|---|---|
| Mục tiêu nghiệp vụ | Dự đoán/ra quyết định nào dùng xác suất; chi phí và rủi ro của sai số là gì? |
| Quan sát | \(X\) gồm những đại lượng nào, đơn vị, thời điểm thu thập, phạm vi giá trị? |
| Biến ẩn | \(Z\) đại diện điều gì; thiếu nhãn nhóm hay thiếu giá trị đặc trưng? |
| Tham số | \(\theta\) gồm những đại lượng nào; ràng buộc miền và khả năng định danh? |
| Giả định mô hình | Phân phối điều kiện, độc lập, đồng nhất theo thời gian, cơ chế dữ liệu thiếu |
| Mục tiêu học | MLE, MAP, posterior hay một mục tiêu suy luận xấp xỉ? |
| Thuật toán | EM/E-step/M-step hoặc phương pháp thay thế; các thành phần được tính chính xác hay xấp xỉ? |
| Khởi tạo và dừng | Seed, số lần thử, ngưỡng log-likelihood, giới hạn vòng lặp, cách xử lý thành phần rỗng |
| Kiểm chứng | Tập train/validation/test, metric ngoài mẫu, kiểm tra drift, bất định và các nhóm rủi ro |
| Quyết định sử dụng | Cách chuyển phân phối dự đoán thành hành động; ai giám sát khi mô hình kém chắc chắn? |

**Điểm cốt lõi:** Khi dữ liệu đầy đủ, ta thường có thể học tham số từ các đếm, trung bình hoặc biểu thức likelihood trực tiếp. Khi có biến ẩn, phải **tính đến các giá trị chưa quan sát trong likelihood**; EM thực hiện điều này bằng cách luân phiên suy luận phân phối của biến ẩn và cập nhật tham số. Một thuật toán tối ưu hội tụ chỉ là một phần của bài toán: cần tiếp tục kiểm tra giả định, tính ổn định số, khả năng định danh và chất lượng dự đoán trên dữ liệu mới trước khi sử dụng mô hình trong thực tế.
