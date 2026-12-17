# Giả định thế giới đóng, thế giới mở và thông tin chưa biết

## 1. Vì sao “không tìm thấy” chưa chắc có nghĩa “sai”?

Một hệ thống quản lý đơn hàng nhận yêu cầu: “Chỉ gửi hàng khi đơn đã thanh toán, địa chỉ được xác minh và đơn **không bị giữ để kiểm tra**”. Cơ sở dữ liệu có bản ghi đã thanh toán và đã xác minh địa chỉ, nhưng truy vấn danh sách đơn bị giữ **không tìm thấy mã đơn này**.

Có hai cách diễn giải rất khác nhau:

- Nếu danh sách giữ đơn là **đầy đủ, cập nhật và có thẩm quyền**, việc không thấy mã đơn có thể được diễn giải là “đơn không bị giữ”.
- Nếu danh sách chỉ chứa **những thông tin đã thu thập được** và có thể còn thiếu, điều đúng hơn là “chưa biết đơn có bị giữ hay không”.

Lựa chọn này quyết định hệ thống có được kết luận “có thể gửi hàng” hay không. Nó cũng cho thấy một vấn đề quan trọng của AI dùng tri thức: **thông tin vắng mặt là hiện tượng của dữ liệu; kết luận đúng/sai là vấn đề của ngữ nghĩa và giả định**.

Bài thuộc chương **Tri thức và suy luận**, mô-đun **AI_MACHINE_LEARNING**. Trong mô-đun, chúng ta học cách chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, tạo đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Ở đây, trọng tâm là cách **biểu diễn những gì đã biết, chưa biết và được phép giả định** trước khi suy luận.

Sau bài học, bạn có thể:

1. Phân biệt **giả định thế giới đóng** (Closed-World Assumption, CWA) và **giả định thế giới mở** (Open-World Assumption, OWA).
2. Giải thích sự khác nhau giữa **phủ định được chứng minh**, **không chứng minh được** và **phủ định do thất bại chứng minh** (negation as failure).
3. Sử dụng ba trạng thái **đúng, sai, chưa biết** để đánh giá các điều kiện phức hợp.
4. Hiểu sự khác biệt giữa suy luận logic, truy vấn SQL với NULL, truy vấn thiếu dòng và thông tin chưa đầy đủ trong knowledge graph.
5. Thiết kế quy tắc cho các quyết định nghiệp vụ sao cho thiếu dữ kiện không vô tình trở thành lời khẳng định chắc chắn.
6. Tự cài đặt một bộ đánh giá nhỏ có thể truy vết giả định của từng kết quả.

## 2. Cơ sở tri thức, chứng minh và sự vắng mặt

### 2.1. Điều gì thực sự nằm trong cơ sở tri thức?

Giả sử cơ sở tri thức \(K\) chứa một sự kiện:

\[
K=\{\operatorname{paid}(o_1)\}.
\]

Trong phạm vi ví dụ, **paid(o₁)** nghĩa là đơn \(o_1\) đã thanh toán. Từ sự kiện đó, ta có thể nói:

\[
K\models\operatorname{paid}(o_1).
\]

Ký hiệu \(\models\) đọc là **suy ra về mặt ngữ nghĩa**: trong mọi cách diễn giải thỏa mãn \(K\), mệnh đề ở bên phải đều đúng.

Nhưng nếu \(K\) không có **on_hold(o₁)**, ta chỉ biết **chưa thấy chứng cứ** rằng đơn bị giữ. Từ sự vắng mặt này, logic cổ điển với ngữ nghĩa thế giới mở không cho phép tự kết luận:

\[
K\models\neg\operatorname{on\_hold}(o_1).
\]

Vì có thể tồn tại hai thế giới đều phù hợp với \(K\):

- Thế giới A: đơn \(o_1\) đã thanh toán và không bị giữ.
- Thế giới B: đơn \(o_1\) đã thanh toán nhưng đang bị giữ, chỉ là thông tin giữ chưa được đưa vào \(K\).

Cả hai đều không mâu thuẫn với dữ kiện **paid(o₁)**, nên **chưa biết** là cách diễn giải đúng khi không có giả định về độ đầy đủ của thông tin giữ đơn.

### 2.2. Ba tình huống cần tách bạch

| Tình huống | Có bằng chứng nào? | Diễn giải |
| --- | --- | --- |
| Đã xác nhận **on_hold(o₁)** | Có sự kiện dương hoặc suy diễn hợp lệ | Biết đơn bị giữ. |
| Đã xác nhận **¬on_hold(o₁)** | Có bằng chứng âm tường minh hoặc quy tắc đáng tin suy ra phủ định | Biết đơn không bị giữ. |
| Không có **on_hold(o₁)** lẫn **¬on_hold(o₁)** | Thiếu bằng chứng cho cả hai phía | **Chưa biết** theo OWA. |

CWA sẽ xử lý tình huống thứ ba theo cách riêng: **đối với phần tri thức được công bố là đầy đủ, điều không được ghi nhận được coi là sai**. Đây là giả định bổ sung, không phải chứng minh tự phát từ logic của sự kiện đã có.

Không nên lẫn lộn ba phát biểu: **“không đúng”**, **“chưa biết đúng hay sai”** và **“không chứng minh được là đúng”**.

## 3. Giả định thế giới đóng (CWA)

### 3.1. Định nghĩa trực quan

**Closed-World Assumption** thường được diễn đạt:

> Những sự kiện không thể xác lập là đúng từ cơ sở tri thức đầy đủ được coi là sai trong phạm vi thế giới đã đóng.

Với một tập quan hệ có thẩm quyền và đã đầy đủ, quy tắc này rất tiện lợi. Ví dụ, bảng đăng ký lớp đã khóa sổ là **danh sách đầy đủ người tham gia** của một lớp tại thời điểm chốt. Nếu mã học viên không xuất hiện trong bảng đó, ứng dụng có thể xử lý là **không có đăng ký hợp lệ trong đợt được chốt**.

Với một vị từ \(P\) đã được **đóng** trong phạm vi xác định, cách xử lý thực dụng là:

\[
P(a)\notin K_{\text{đầy đủ}}
\quad\Longrightarrow_{\mathrm{CWA}}\quad
\neg P(a).
\]

Mũi tên có nhãn CWA nhấn mạnh đây là **quy tắc diễn giải do giả định về tính đầy đủ**, không phải suy diễn cổ điển có thể dùng tùy tiện trong mọi KB.

### 3.2. CWA cần một phạm vi đóng rõ ràng

Một hệ thống không nhất thiết đóng **toàn bộ tri thức**. Có thể chỉ đóng một tập vị từ và một phạm vi dữ liệu:

| Thuộc tính phải chốt | Câu hỏi |
| --- | --- |
| **Vị từ** | Đang coi quan hệ nào là đầy đủ: đăng ký, khóa đơn, thanh toán hay danh sách thiết bị? |
| **Đối tượng** | Áp dụng cho những đơn hàng, khách hàng, địa điểm hoặc lớp học nào? |
| **Thời điểm** | Dữ liệu đầy đủ đến thời điểm nào? Có sự kiện tới trễ không? |
| **Nguồn** | Bảng nào là nguồn chính thức? Bản sao đồng bộ có đủ chưa? |
| **Quy tắc cập nhật** | Khi dữ liệu đến thêm hoặc bị thu hồi, kết luận trước đó có được cập nhật không? |

Ví dụ, “không có trong danh sách bị giữ tại 09:00” chỉ có thể mang nghĩa “không bị giữ tại 09:00” khi danh sách đủ tin cậy, đúng phạm vi và đã đồng bộ đến mốc đó. Nó **không bảo đảm** rằng đơn vẫn không bị giữ vào 11:00.

### 3.3. Mặt thuận lợi và rủi ro

CWA phù hợp với hệ thống dữ liệu vận hành khi **tập dữ kiện cần kiểm tra được định nghĩa và kiểm soát chặt**. Nó cho phép truy vấn phủ định bằng cách xác định sự vắng mặt trong tập đầy đủ, tiết kiệm việc lưu từng bản ghi âm riêng lẻ.

Ngược lại, giả định “đầy đủ” không được bảo đảm sẽ dẫn đến sai sót:

- Sự kiện có thể phát sinh nhưng chưa đồng bộ.
- Một hệ thống khác đang nắm dữ kiện còn thiếu.
- Bản ghi bị lỗi hoặc lọc nhầm khỏi dữ liệu.
- Phạm vi truy vấn sai, như tra cứu nhầm chi nhánh hoặc ngày hiệu lực.

Vì vậy, **CWA là một cam kết về phạm vi và chất lượng dữ liệu**, chứ không chỉ là thao tác kỹ thuật “không thấy bản ghi thì trả về false”.

## 4. Giả định thế giới mở (OWA)

### 4.1. Định nghĩa trực quan

**Open-World Assumption** cho phép tồn tại những sự thật **chưa được ghi trong KB**. Nếu không suy ra được \(P(a)\), ta chưa đủ cơ sở khẳng định \(\neg P(a)\).

Với cùng tình huống danh sách đơn bị giữ:

\[
K=\{\operatorname{paid}(o_1),\operatorname{address\_verified}(o_1)\}.
\]

Theo OWA, cả **on_hold(o₁)** và **¬on_hold(o₁)** có thể chưa được chứng minh. Kết quả đúng khi hỏi “đơn có đang bị giữ không?” là **chưa biết**, trừ khi có luật hoặc dữ kiện khác cho phép kết luận.

OWA thường phù hợp với **knowledge graph**, dữ liệu liên thông nhiều nguồn và những tập tri thức đang mở rộng. Chẳng hạn một kho tri thức biết một tác giả viết hai quyển sách thì không thể khẳng định người đó **chỉ** viết hai quyển sách.

### 4.2. OWA vẫn có thể chứng minh điều sai

“Thế giới mở” **không có nghĩa mọi câu hỏi phủ định đều chưa biết**. Nếu KB có dữ kiện âm tường minh hoặc những tiên đề đủ mạnh để suy ra phủ định, câu hỏi vẫn có thể nhận kết quả **sai**.

Ví dụ, từ tiên đề “mọi đối tượng thuộc nhóm A không thuộc nhóm B” và fact “x thuộc A”, hệ thống logic phù hợp có thể suy ra “x không thuộc B”. Dù KB mở, vẫn có thể có **chứng cứ phủ định**.

Vì thế, khác biệt chính là:

- **OWA:** không suy ra được \(P\) thì **không được tự suy ra \(\neg P\)**.
- **CWA trên \(P\):** không có \(P\) trong tập được xác nhận là đầy đủ thì **được xem như \(\neg P\)** cho mục tiêu đã quy định.

### 4.3. OWA không phải cách diễn đạt “chúng ta không bao giờ biết đủ”

Một hệ thống vẫn có thể trả lời “đúng” hoặc “sai” khi có chứng cứ, và “chưa biết” khi chưa đủ. OWA giữ nguyên **ranh giới giữa tri thức và khoảng trống**; nó không cấm hệ thống đưa ra quyết định chính sách. Ví dụ, ứng dụng có thể quyết định **chưa phát hành đơn** nếu trạng thái giữ đơn chưa được xác minh, dù về mặt tri thức đơn vẫn ở trạng thái “chưa biết có bị giữ hay không”.

Đó là một **quy tắc ra quyết định thận trọng**, không phải phép biến đổi “chưa biết” thành “đã chứng minh bị giữ”.

## 5. So sánh CWA và OWA trên cùng một ví dụ

Giả sử vị từ đang xét là **on_hold(o₁)**, không có bản ghi dương hay âm về đơn \(o_1\).

| Nội dung | CWA áp dụng cho danh sách giữ đơn đã xác nhận đầy đủ | OWA trên KB chưa đầy đủ |
| --- | --- | --- |
| Có bản ghi **on_hold(o₁)** không? | Không | Không |
| Có chứng cứ âm tường minh không? | Không | Không |
| Ý nghĩa của việc không có bản ghi | Được xem là không bị giữ trong phạm vi đóng | Chưa biết có bị giữ hay không |
| Kết quả truy vấn “on_hold(o₁)?” | **Sai theo giả định CWA** | **Chưa biết** |
| Kết quả truy vấn “¬on_hold(o₁)?” | **Đúng theo giả định CWA** | **Chưa biết** |
| Điều kiện sử dụng | Danh sách hoàn chỉnh, đúng phạm vi, đúng thời điểm | Cho phép tồn tại sự thật chưa được ghi nhận |
| Rủi ro chính | Kết luận sai khi độ đầy đủ bị giả định quá mức | Không đủ dữ liệu để tự động quyết định nhiều trường hợp |

Khi **on_hold(o₁)** xuất hiện trong KB, cả hai cách đều có cơ sở xác nhận trạng thái bị giữ. CWA và OWA chỉ cho đáp án khác nhau ở những chỗ **thiếu thông tin và chưa có cơ sở phủ định**.

Điều quan trọng là **tên mô hình không xác định hệ thống dùng CWA hay OWA**. Một ứng dụng có thể dùng OWA cho dữ liệu đối tác bên ngoài, nhưng CWA cho bảng quyền nội bộ đã khóa sổ; chính sách phải ghi cụ thể theo từng tập thông tin.

## 6. Phủ định tường minh khác phủ định do không chứng minh được

### 6.1. Phủ định cổ điển và bằng chứng âm

**Phủ định tường minh** (*explicit/classical negation*) diễn đạt rằng hệ thống có cơ sở để xác nhận \(\neg P\). Ví dụ cơ quan có thẩm quyền đã xác minh và phát hành một fact “đơn không bị giữ tại mốc \(t\)”.

Nếu KB dùng một ký hiệu âm riêng như **verified_not_on_hold(o₁)**, cần nêu rõ nó đại diện cho **bằng chứng đã xác nhận**, cùng nguồn và thời điểm. Tên bắt đầu bằng “not” chưa đủ bảo đảm tính chính xác.

### 6.2. Negation as failure (NAF)

Trong một số hệ luật và ngôn ngữ lập trình logic, biểu thức **not P** được đọc là “không chứng minh được P theo cơ chế và phạm vi truy vấn”. Đây là **negation as failure (NAF)**, có thể tương ứng với CWA trong ngữ cảnh phù hợp.

Ví dụ minh họa theo cú pháp gần Datalog:

~~~text
candidate(Order) :- paid(Order), address_verified(Order).
ready(Order) :-
    candidate(Order),
    not on_hold(Order).
~~~

Khi giả định danh sách **on_hold** đã đầy đủ cho các đơn **candidate**, nếu không tìm thấy on_hold(o₁), hệ thống có thể suy ra **ready(o₁)**.

Nhưng nếu danh sách on_hold chỉ là bản đồng bộ chưa hoàn tất, kết luận đó có thể không đáng tin. **NAF là quy tắc vận hành dựa trên khả năng chứng minh trong một KB và giả định của chương trình**; nó không mặc nhiên tương đương với \(\neg P\) cổ điển trong mọi cơ sở tri thức.

### 6.3. Khác biệt quan trọng về tính đơn điệu

Với luật Horn xác định chỉ dùng những tiền đề dương, việc **thêm fact** không làm mất các hệ quả dương đã chứng minh; đây là tính **đơn điệu** (*monotonicity*).

Ngược lại, suy luận dùng NAF có thể **không đơn điệu**. Ví dụ:

1. Lúc 09:00, KB có candidate(o₁), không có on_hold(o₁). Quy tắc NAF cho ready(o₁).
2. Lúc 09:05, sự kiện on_hold(o₁) được bổ sung.
3. Điều kiện not on_hold(o₁) không còn thỏa, nên ready(o₁) phải được **thu hồi hoặc tính lại**.

Không được giữ kết luận ready(o₁) như một fact vĩnh viễn nếu nó chỉ được hỗ trợ bởi phép **không tìm thấy dữ kiện** tại mốc cũ.

### 6.4. Chu trình chứa phủ định cần ngữ nghĩa rõ

Xét hai quy tắc:

~~~text
p :- not q.
q :- not p.
~~~

Nếu không có fact nào ban đầu, ta không thể sử dụng một phép duyệt ngây thơ để kết luận tùy ý cả **p** lẫn **q** đều đúng. Đây là một ví dụ **phụ thuộc phủ định theo chu trình**; kết quả phụ thuộc ngữ nghĩa logic được chọn (chẳng hạn *stable-model semantics* hoặc *well-founded semantics*).

Đối với bài toán nghiệp vụ cơ bản, nên ưu tiên hệ luật có phụ thuộc phủ định **được phân tầng** (*stratified negation*), nguồn dữ kiện được đóng có kiểm soát, và quy tắc xử lý xung đột rõ ràng. Không suy rộng các kết quả của luật Horn dương cho mọi hệ luật có phủ định.

## 7. Ba giá trị: đúng, sai và chưa biết

### 7.1. Vì sao chỉ true/false có thể không đủ?

Trong cơ sở dữ liệu chưa hoàn chỉnh, một mệnh đề \(P\) có thể ở một trong ba trạng thái:

- **T (True/Đúng):** có bằng chứng đủ để xác nhận \(P\).
- **F (False/Sai):** có bằng chứng đủ để xác nhận \(\neg P\), hoặc có áp dụng CWA đã xác minh cho \(P\).
- **U (Unknown/Chưa biết):** chưa đủ cơ sở xác nhận \(P\) hay \(\neg P\).

Đây là một **quy ước biểu diễn tri thức ba giá trị** phù hợp để minh họa tình huống thiếu thông tin. Cần lưu ý rằng logic ba giá trị có nhiều hệ ngữ nghĩa khác nhau; các bảng dưới đây sử dụng **logic ba giá trị mạnh của Kleene (K3)**.

### 7.2. Phép phủ định

| \(P\) | \(\neg P\) |
| --- | --- |
| T | F |
| F | T |
| U | U |

Điểm cốt lõi:

\[
\boxed{\neg U=U.}
\]

Nếu chưa biết đơn có bị giữ hay không, ta cũng **chưa biết** mệnh đề “đơn không bị giữ” có đúng hay không. Đừng dùng phép phủ định Boolean thông thường để biến tình trạng chưa biết thành đúng.

### 7.3. Phép AND (và)

| \(P\) | \(Q\) | \(P\land Q\) |
| --- | --- | --- |
| T | T | T |
| T | F | F |
| T | U | U |
| F | T | F |
| F | F | F |
| F | U | F |
| U | T | U |
| U | F | F |
| U | U | U |

Ví dụ:

- Đã thanh toán **và** chưa biết đã xác minh địa chỉ: kết quả **chưa biết**.
- Chưa thanh toán **và** chưa biết địa chỉ: kết quả **sai** — vì một điều kiện bắt buộc đã sai, không cần chờ điều kiện kia.
- Chỉ khi **tất cả điều kiện** đúng thì kết quả AND mới đúng.

### 7.4. Phép OR (hoặc)

| \(P\) | \(Q\) | \(P\lor Q\) |
| --- | --- | --- |
| T | T | T |
| T | F | T |
| T | U | T |
| F | T | T |
| F | F | F |
| F | U | U |
| U | T | T |
| U | F | U |
| U | U | U |

OR trả đúng nếu **đã có một điều kiện đúng**, kể cả điều kiện còn lại chưa biết. OR trả sai chỉ khi **cả hai đều sai**.

### 7.5. Ba giá trị không tự xử lý mâu thuẫn

Nếu KB đồng thời chứa **P** và **¬P**, ta có **hai bằng chứng đối nghịch**, khác với việc thiếu bằng chứng. Trạng thái đó không thể biểu diễn đầy đủ bằng bộ ba T/F/U nếu không có chính sách xử lý xung đột.

Có thể:

- Gắn cờ **CONFLICT** và yêu cầu đối soát nguồn.
- Áp dụng quy định ưu tiên nguồn hoặc phiên bản được phê duyệt.
- Sử dụng một mô hình logic nhiều giá trị có khả năng biểu diễn “cả đúng và sai”, nếu yêu cầu bài toán thật sự cần.

Trong ví dụ lập trình ở phần sau, chúng ta **phát hiện xung đột và báo lỗi** để tránh âm thầm chọn một phía.

## 8. Tình huống đầy đủ: quyết định có thể đóng gói đơn hàng

### 8.1. Hợp đồng nghiệp vụ

Giả sử một hệ thống quy định:

> Chỉ chuyển đơn sang khâu đóng gói khi đã thanh toán, địa chỉ được xác minh, hàng có sẵn và đơn không bị tạm giữ.

Đặt bốn vị từ theo một đơn \(o\):

- **paid(o)**: đã xác nhận thanh toán.
- **address_verified(o)**: đã xác nhận địa chỉ.
- **in_stock(o)**: đã xác nhận đủ hàng.
- **on_hold(o)**: đơn đang bị giữ để kiểm tra.

Điều kiện được mô tả bởi:

\[
\mathrm{ready}(o)=
\mathrm{paid}(o)\land
\mathrm{address\_verified}(o)\land
\mathrm{in\_stock}(o)\land
\neg\mathrm{on\_hold}(o).
\]

Đây là **quy tắc đánh giá điều kiện**, chưa phải lệnh tự động phát hành hàng. Hệ thống vận hành còn phải bảo đảm dữ liệu đúng thời điểm, quyền thao tác và kiểm tra các ràng buộc thực tế.

### 8.2. Đánh giá ở thời điểm 10:00

Cho một bản chụp đã xác minh ba fact:

\[
K_{10:00}=
\{
\mathrm{paid}(o_1),\
\mathrm{address\_verified}(o_1),\
\mathrm{in\_stock}(o_1)
\}.
\]

Không có dòng **on_hold(o₁)** và cũng không có bằng chứng âm **¬on_hold(o₁)**.

**Nếu theo OWA:**

\[
\mathrm{on\_hold}(o_1)=U
\quad\Rightarrow\quad
\neg\mathrm{on\_hold}(o_1)=U.
\]

Do đó:

\[
\mathrm{ready}(o_1)=T\land T\land T\land U
=\boxed{U}.
\]

Điều đúng là **chưa xác định được đơn đã đủ điều kiện hay chưa**. Theo chính sách thận trọng, ứng dụng có thể tạm giữ bước đóng gói và yêu cầu xác minh, nhưng không cần khẳng định đơn thực sự đang bị giữ.

**Nếu theo CWA trên on_hold**, có xác nhận danh sách giữ đơn là đầy đủ, đúng phạm vi và đồng bộ đến 10:00:

\[
\mathrm{on\_hold}(o_1)=F
\quad\Rightarrow\quad
\neg\mathrm{on\_hold}(o_1)=T,
\]

suy ra:

\[
\mathrm{ready}(o_1)=T\land T\land T\land T
=\boxed{T}.
\]

Hai kết quả khác nhau vì **giả định về độ đầy đủ của danh sách giữ đơn khác nhau**, không phải vì thay đổi dữ kiện thanh toán, địa chỉ hoặc tồn kho.

### 8.3. Bảng tình huống đối chiếu

Trong bảng, “chứng cứ âm” nghĩa là có xác nhận tường minh **¬on_hold(o)**, còn “đóng” nghĩa là có thể áp dụng CWA đối với vị từ on_hold tại đúng thời điểm:

| Tình huống | paid | address_verified | in_stock | Trạng thái on_hold | ready |
| --- | --- | --- | --- | --- | --- |
| A — OWA, không có thông tin giữ đơn | T | T | T | U | **U** |
| B — Danh sách on_hold đã đóng và không có bản ghi | T | T | T | F theo CWA | **T** |
| C — Có fact on_hold | T | T | T | T | **F** |
| D — Có chứng cứ âm ¬on_hold | T | T | T | F theo bằng chứng | **T** |
| E — Chưa rõ thanh toán, biết đơn bị giữ | U | T | T | T | **F** |
| F — Chưa rõ địa chỉ, on_hold đã xác nhận không có | T | U | T | F | **U** |

Tình huống E cho kết quả F vì **chỉ một điều kiện bắt buộc sai đã đủ để bác bỏ phép AND**, bất kể một điều kiện khác chưa biết.

### 8.4. Luồng quyết định thực tế

~~~mermaid
flowchart TD
    A["Thu thập bằng chứng theo đơn và thời điểm"] --> B["Kiểm tra nguồn, hiệu lực và tính đầy đủ"]
    B --> C["Đánh giá các điều kiện thành T / F / U"]
    C --> D{"Kết quả ready?"}
    D -- "T" --> E["Chuyển xét duyệt bước đóng gói"]
    D -- "F" --> F["Không đủ điều kiện; ghi lý do"]
    D -- "U" --> G["Tạm dừng và yêu cầu dữ kiện bổ sung"]
    E --> H["Kiểm soát nghiệp vụ và phát hành"]
    F --> I["Lưu vết bằng chứng, phiên bản luật"]
    G --> I
    H --> I
~~~

Mô hình này **tách suy luận khỏi hành động**. Hệ thống có thể chọn “không cho tiếp tục” cho cả F lẫn U, nhưng cần lưu **lý do khác nhau**:

- **F:** đã có cơ sở kết luận một điều kiện không thỏa.
- **U:** chưa có đủ cơ sở đánh giá.

Sự phân biệt giúp người vận hành biết cần sửa **điều kiện không đạt** hay cần **bổ sung/đồng bộ thông tin**.

## 9. SQL NULL, dòng dữ liệu vắng mặt và OWA/CWA

### 9.1. NULL không đồng nghĩa với false

Trong SQL, cột **NULL** đại diện cho một giá trị thiếu hoặc chưa được biết theo ngữ nghĩa SQL; phép so sánh với NULL thông thường trả về **UNKNOWN**, không trả về TRUE hoặc FALSE.

Ví dụ:

~~~sql
SELECT order_id
FROM orders
WHERE hold_flag = FALSE;
~~~

Nếu một đơn có **hold_flag = NULL**, biểu thức **hold_flag = FALSE** cho kết quả UNKNOWN và dòng đó **không được chọn** bởi WHERE. Nó không được xem là “không bị giữ”.

Muốn kiểm tra dữ liệu thiếu phải dùng:

~~~sql
SELECT order_id
FROM orders
WHERE hold_flag IS NULL;
~~~

Lệnh này kiểm tra **dấu NULL**, không chứng minh rằng đơn thật sự bị giữ hay không bị giữ. Cũng không được nhầm **IS NOT NULL** với “bằng TRUE”.

### 9.2. Vắng dòng khác với NULL trong một dòng

Giả sử có bảng **holds(order_id)** chỉ lưu các đơn đang bị giữ. Một truy vấn:

~~~sql
SELECT o.order_id
FROM orders AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM holds AS h
    WHERE h.order_id = o.order_id
);
~~~

đưa ra các mã đơn **không có dòng khớp trong bảng holds hiện tại**. Đây là một **phép kiểm tra vắng bản ghi trong tập dữ liệu được truy vấn**. Nếu dùng kết quả để kết luận “đơn không bị giữ”, ứng dụng đang áp dụng một dạng CWA lên bảng holds trong phạm vi truy vấn.

Truy vấn **không tự bảo đảm** bảng holds đầy đủ, đúng thời điểm hoặc không có lỗi đồng bộ. Tính đúng đắn của **diễn giải nghiệp vụ** phụ thuộc các điều kiện đó.

### 9.3. SQL ba giá trị và logic về tri thức không hoàn toàn đồng nhất

SQL sử dụng logic ba giá trị cho các biểu thức chứa NULL, nhưng SQL có quy tắc riêng về truy vấn, nhóm, kết nối, tập hợp và WHERE. Không nên xem **SQL NULL = Unknown trong mọi mô hình logic**, cũng không nên coi mọi câu lệnh SQL đều mặc nhiên xác định thế giới đóng theo cùng một nghĩa lý thuyết.

Những điểm cần nhớ:

- **NULL** là dấu của giá trị chưa có hoặc không xác định trong ô dữ liệu.
- **Thiếu dòng** là hiện tượng không có bản ghi khớp trong kết quả truy vấn.
- **CWA/OWA** là giả định về **độ đầy đủ của tri thức** và cách diễn giải điều chưa ghi nhận.
- **UNKNOWN trong biểu thức SQL** là một kết quả đánh giá logic cụ thể theo quy tắc SQL.

Nếu nghiệp vụ đòi hỏi phân biệt “chưa xác minh”, “đã xác minh không bị giữ” và “đang bị giữ”, nên thiết kế cột trạng thái hoặc bảng bằng chứng minh bạch, kèm thời gian và nguồn xác nhận.

## 10. Knowledge graph, suy diễn theo luật và dữ liệu liên thông

Một **knowledge graph** có thể lưu các quan hệ như:

\[
\mathrm{Author}(\mathrm{An}),\qquad
\mathrm{wrote}(\mathrm{An},\mathrm{BookA}).
\]

Nếu chỉ có quan hệ **wrote(An, BookA)**, theo OWA ta **không được suy ra** “An không viết BookB”. Đó là lý do OWA hữu ích khi dữ liệu đến từ nhiều nguồn chưa chắc đầy đủ.

Trong các mô hình ontology như OWL, ngữ nghĩa chuẩn sử dụng **giả định thế giới mở**. Tuy nhiên các tiên đề bất tương hợp, phủ định tường minh hoặc ràng buộc logic có thể cho phép suy ra một mệnh đề phủ định khi có đủ chứng cứ; OWA không cấm phủ định đã được chứng minh.

Mặt khác, một truy vấn SPARQL với **FILTER NOT EXISTS** có thể kiểm tra việc **không tìm thấy mẫu khớp** trong tập dữ liệu đang truy vấn. Đó là hành vi của **toán tử truy vấn**, không tự biến toàn bộ ontology thành thế giới đóng. Nếu ứng dụng lấy kết quả “không có mẫu khớp” làm bằng chứng âm, phải nêu rõ giả định phạm vi và độ đầy đủ.

### 10.1. Trường hợp phối hợp nhiều nguồn

Giả sử một nền tảng giáo dục lưu:

- Danh sách **đăng ký lớp đã khóa sổ** tại hệ thống quản trị nội bộ.
- Dữ liệu **chứng chỉ do nhiều tổ chức bên ngoài công bố**.
- Danh sách **bài tập học viên đã gửi đến thời điểm đồng bộ**.

Một thiết kế phù hợp có thể là:

| Quan hệ | Giả định khuyến nghị khi có đủ điều kiện | Lý do |
| --- | --- | --- |
| registered_in_final_roster | CWA trong một lớp và kỳ đã chốt | Có thể chứng nhận danh sách đủ sau khi khóa sổ. |
| has_external_certificate | OWA | Nhiều tổ chức chưa chắc cung cấp đầy đủ thông tin. |
| submitted_assignment | Chỉ CWA sau khi đồng bộ và chốt hạn nộp; trước đó giữ U | Bản ghi có thể đến trễ hoặc cập nhật chưa xong. |

Đây là lựa chọn thiết kế dựa trên **độ đầy đủ thực tế**, không phải quy tắc cố định rằng “dữ liệu quan hệ là CWA, knowledge graph là OWA”. Hệ thống có thể áp dụng nhiều phạm vi đóng/mở khác nhau đồng thời.

## 11. Ví dụ Python: đánh giá ba trạng thái có phạm vi đóng

Mã dưới đây minh họa cách giữ rõ **bằng chứng dương**, **bằng chứng âm** và **vị từ được phép áp dụng CWA**. Nó không tự coi thiếu dữ kiện là False, trừ khi vị từ đã nằm trong tập được công bố là đóng.

Mã dùng Python chuẩn, tự chứa và không yêu cầu dữ liệu ngoài.

~~~python
from enum import Enum


class Truth(Enum):
    TRUE = "TRUE"
    FALSE = "FALSE"
    UNKNOWN = "UNKNOWN"


def negate(value):
    if value is Truth.TRUE:
        return Truth.FALSE
    if value is Truth.FALSE:
        return Truth.TRUE
    return Truth.UNKNOWN


def all_of(*values):
    # K3: có FALSE thì AND là FALSE; nếu không có FALSE
    # nhưng còn UNKNOWN thì AND là UNKNOWN.
    if any(value is Truth.FALSE for value in values):
        return Truth.FALSE
    if any(value is Truth.UNKNOWN for value in values):
        return Truth.UNKNOWN
    return Truth.TRUE


def lookup(predicate, key, positives, negatives, closed_predicates):
    fact = (predicate, key)
    has_positive = fact in positives
    has_negative = fact in negatives

    if has_positive and has_negative:
        raise ValueError(f"Conflicting evidence: {fact}")

    if has_positive:
        return Truth.TRUE

    if has_negative:
        return Truth.FALSE

    # Duy nhat pham vi duoc xac nhan day du moi duoc ap dung CWA.
    if predicate in closed_predicates:
        return Truth.FALSE

    return Truth.UNKNOWN


def ready_for_packing(
    order_id, positives, negatives, closed_predicates
):
    paid = lookup(
        "paid", order_id, positives, negatives, closed_predicates
    )
    address = lookup(
        "address_verified", order_id,
        positives, negatives, closed_predicates
    )
    stock = lookup(
        "in_stock", order_id, positives, negatives, closed_predicates
    )
    hold = lookup(
        "on_hold", order_id, positives, negatives, closed_predicates
    )

    return all_of(paid, address, stock, negate(hold))


order = "o1"
positives = {
    ("paid", order),
    ("address_verified", order),
    ("in_stock", order),
}
negatives = set()

print("OWA:", ready_for_packing(
    order, positives, negatives, set()
).value)

print("CWA for on_hold:", ready_for_packing(
    order, positives, negatives, {"on_hold"}
).value)

positives.add(("on_hold", order))
print("Confirmed hold:", ready_for_packing(
    order, positives, negatives, set()
).value)
~~~

Kết quả kỳ vọng:

~~~text
OWA: UNKNOWN
CWA for on_hold: TRUE
Confirmed hold: FALSE
~~~

**Giải thích:**

- Trong kịch bản OWA, cả ba điều kiện tích cực đã đúng nhưng **on_hold** chưa biết; phủ định của nó vẫn UNKNOWN.
- Khi xác nhận danh sách **on_hold** đóng, việc thiếu fact dương được diễn giải là False theo CWA, nên phủ định của nó là True.
- Khi có fact **on_hold**, kết quả là False dù danh sách không đóng.
- Nếu cả **on_hold(o₁)** và bằng chứng âm **¬on_hold(o₁)** cùng tồn tại, hàm báo lỗi thay vì tự chọn một trong hai.
- Đây là một **bộ đánh giá điều kiện học tập**, không phải một bộ suy diễn ontology đầy đủ; dữ liệu đóng chỉ được truyền dưới dạng tập tên vị từ để mã ngắn gọn.

Trong hệ thống vận hành, khai báo **closed_predicates** cần chi tiết hơn: tên vị từ, phạm vi đối tượng, nguồn, thời điểm snapshot, trạng thái đồng bộ và thời hạn hiệu lực. Không thể chỉ gắn một tên vị từ là “đóng” cho mọi thời điểm và mọi đơn hàng.

## 12. Từ kết luận logic đến quyết định nghiệp vụ

### 12.1. Logic và chính sách hành động là hai tầng riêng

Với một điều kiện **ready**, ứng dụng có thể đặt chính sách:

| Kết quả đánh giá | Hành động theo chính sách thận trọng | Lý do ghi log |
| --- | --- | --- |
| T — điều kiện thỏa | Chuyển sang bước kiểm soát/duyệt tiếp theo | Đầy đủ bằng chứng đáp ứng luật |
| F — điều kiện không thỏa | Chặn thao tác và thông báo điều kiện không đạt | Có bằng chứng phủ định hoặc phạm vi CWA hợp lệ |
| U — điều kiện chưa xác định | Tạm dừng, yêu cầu xác minh hoặc đồng bộ dữ liệu | Chưa đủ bằng chứng để quyết định |

Quy định “chặn khi chưa biết” là một **chính sách quản trị rủi ro**. Nó **không chứng minh rằng điều kiện thực tế là sai**. Nếu người dùng chỉ nhìn một nhãn “Không đủ điều kiện” cho cả F và U, họ sẽ khó phân biệt phải sửa thông tin nào hay đợi hệ thống đồng bộ.

Tùy ứng dụng, U có thể dẫn tới xử lý thủ công, yêu cầu bổ sung chứng cứ hoặc một quyết định mặc định tạm thời. Mức độ thận trọng phụ thuộc hậu quả của hành động và yêu cầu pháp lý/nghiệp vụ, không nên đưa một quy tắc chung cho mọi sản phẩm.

### 12.2. Từ UNKNOWN đến dữ liệu hữu ích

Khi gặp U, hãy xác định **mảnh thông tin nào còn thiếu** thay vì chỉ báo lỗi chung chung:

1. Vị từ nào chưa có bằng chứng dương hay âm?
2. Nguồn nào có thẩm quyền xác nhận vị từ đó?
3. Dữ liệu là chưa được thu thập, chưa đồng bộ hay còn đang xác minh?
4. Snapshot đang dùng có mốc thời gian nào?
5. Sau khi có dữ kiện mới, kết luận nào phải được tính lại?

Một bộ máy suy luận có vết giải thích (*provenance*) có thể trả về cả **kết quả U** và **những điều kiện chưa biết**, giúp người vận hành xử lý đúng nguyên nhân.

### 12.3. Vì sao CWA sai có thể gây tổn thất?

Giả sử một bảng giữ đơn đồng bộ chậm 15 phút, nhưng dịch vụ đóng gói cập nhật theo thời gian thực. Nếu ứng dụng xem **mọi đơn không có trong bảng hiện tại** là không bị giữ, hệ thống có thể giải phóng những đơn thực sự đã bị chặn nhưng sự kiện chưa kịp đồng bộ.

Một biện pháp là chỉ cho phép CWA khi **watermark** đồng bộ hoặc chứng nhận snapshot cho thấy nguồn đủ dữ liệu tới thời điểm quyết định. Khi chưa có bằng chứng đầy đủ, trả U và chuyển sang xử lý an toàn theo chính sách.

## 13. Liên hệ với học máy và dữ liệu huấn luyện

### 13.1. Dự đoán xác suất không phải sự kiện chắc chắn

Một mô hình ML có thể dự báo “xác suất đơn gặp sự cố là 0,78”. Đầu ra này là **ước lượng dựa trên dữ liệu và mô hình**, không tương đương fact logic “đơn chắc chắn có sự cố” hay “đơn chắc chắn không có sự cố”.

Nếu quy trình nghiệp vụ quyết định áp dụng ngưỡng 0,7 để tạo cảnh báo, phải tách:

- **Điểm dự báo:** 0,78, cần đánh giá độ hiệu chỉnh và sai số.
- **Quy tắc chính sách:** điểm lớn hơn hoặc bằng 0,7 thì cảnh báo.
- **Sự kiện đã xác minh:** có hoặc không có sự cố thực tế sau khi quan sát.
- **Thông tin chưa biết:** kết quả thực tế chưa xuất hiện hoặc chưa được thu thập đủ.

Không được tự biến “không có nhãn sự cố” thành “đơn không có sự cố” nếu thời gian theo dõi hoặc nguồn nhãn còn thiếu.

### 13.2. Tác động lên chất lượng nhãn

Ví dụ mô hình dự báo khách hàng có rời bỏ dịch vụ trong 30 ngày không. Với một khách mới được quan sát 5 ngày, việc chưa có bản ghi rời bỏ **không đồng nghĩa** nhãn âm “không rời bỏ trong 30 ngày”.

Nếu coi toàn bộ trường hợp thiếu kết quả là âm tính theo CWA sai, mô hình có thể học từ **nhãn chưa chín**, làm sai phân phối mục tiêu và đánh giá khả năng khái quát hóa. Cần xác định mốc bắt đầu, cửa sổ nhãn, độ trễ dữ liệu và điều kiện đủ quan sát trước khi gán nhãn.

Tương tự, một dữ kiện thiếu có thể khác với giá trị bằng 0: “không có lần sử dụng” và “chưa nhận được nhật ký sử dụng” có ý nghĩa khác nhau. Bước chuẩn bị dữ liệu và xây dựng đặc trưng phải giữ hoặc xử lý sự khác biệt này theo thiết kế được kiểm chứng.

### 13.3. Hệ lai suy luận và học máy

Có thể kết hợp hai hướng:

- **Luật** kiểm tra những điều kiện đã xác minh và chính sách bắt buộc.
- **ML** xếp hạng những trường hợp cần xem xét, dự báo thời gian hoặc nguy cơ.
- **Bộ quyết định** kết hợp điểm dự báo, bằng chứng logic, giới hạn vận hành và kết quả chưa biết.
- **Giám sát** đo sai số dự báo, độ trễ dữ liệu, số trường hợp UNKNOWN và tỷ lệ quyết định phải sửa.

Cần ghi rõ điều gì do **sự thật đã được xác minh**, điều gì do **giả định về dữ liệu**, và điều gì do **dự báo từ mô hình**. Trộn các loại này thành một nhãn Boolean duy nhất sẽ gây khó khăn khi điều tra sai sót.

## 14. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Lỗi suy luận hoặc dữ liệu | Cách khắc phục |
| --- | --- | --- |
| Không thấy dòng trong bảng nên tự kết luận phủ định | CWA được áp dụng cho nguồn chưa đủ | Quy định phạm vi đóng, nguồn và mốc hoàn tất; chưa đủ thì trả U. |
| Xem SQL NULL như False | Nhầm UNKNOWN với FALSE | Dùng phép kiểm tra IS NULL, xử lý ba giá trị minh bạch. |
| Dùng NAF với dữ liệu đồng bộ trễ | Kết luận thay đổi khi fact tới muộn | Dùng snapshot có chứng nhận hoàn tất hoặc quản lý thu hồi kết luận. |
| Có cả bằng chứng P và ¬P nhưng vẫn tự chọn True | Không xử lý mâu thuẫn | Gắn cờ xung đột, phân giải theo nguồn/phiên bản có thẩm quyền. |
| Coi U là lỗi nghiệp vụ chắc chắn | Không phân biệt thiếu bằng chứng và điều kiện sai | Trả mã trạng thái và lý do riêng cho F và U. |
| Coi tri thức trong ontology là đầy đủ | Nhầm OWA với thế giới đóng | Chỉ suy phủ định khi có chứng cứ hoặc cơ chế đóng rõ ràng. |
| Kết luận CWA vẫn giữ sau khi nhận fact mới | Không duy trì phụ thuộc suy luận | Tính lại kết quả hoặc cập nhật gia tăng có truy vết. |
| Mô hình ML học nhãn âm từ “chưa thấy sự kiện” | Nhầm chưa quan sát với không xảy ra | Chờ đủ cửa sổ nhãn và độ trễ nguồn, kiểm tra tính đầy đủ. |
| Không lưu snapshot/phiên bản luật | Không tái lập được quyết định | Lưu thời điểm, nguồn, luật, giả định và vết bằng chứng. |

## 15. Checklist thiết kế tri thức đóng/mở

Trước khi sử dụng một fact vắng mặt để quyết định, hãy trả lời:

1. **Câu hỏi logic:** mệnh đề cần đánh giá là gì, các đối tượng và thời điểm nào liên quan?
2. **Nguồn dữ liệu:** nguồn nào có trách nhiệm chứng nhận sự kiện dương hoặc phủ định?
3. **Độ đầy đủ:** danh sách nào thật sự đủ trong đúng phạm vi đó? Có watermark hay xác nhận khóa sổ không?
4. **Giá trị chưa biết:** khi thiếu dữ kiện, hệ thống lưu U như thế nào? Ai nhận yêu cầu bổ sung?
5. **Phủ định:** đang dùng chứng cứ âm tường minh, CWA hay NAF? Điều kiện áp dụng là gì?
6. **Xung đột:** nếu xuất hiện P và ¬P, cách xử lý và cảnh báo ra sao?
7. **Thời gian:** dữ kiện có hiệu lực từ khi nào đến khi nào? Có bị thu hồi không?
8. **Chính sách quyết định:** hành động với T/F/U được quy định riêng thế nào?
9. **Giải thích và kiểm toán:** có ghi nguồn, snapshot, phiên bản luật và bằng chứng đã sử dụng không?
10. **Kiểm thử:** đã thử các trường hợp thiếu, mâu thuẫn, đến trễ, thay đổi trạng thái và chuyển CWA/OWA chưa?

Một hệ thống nên công bố **hợp đồng dữ liệu và ngữ nghĩa** ngắn gọn cho từng vị từ quan trọng. Việc này giúp người đọc hiểu tại sao cùng một tập fact lại có kết quả khác nhau khi thay giả định.

## 16. Bài tập tự luyện

### Bài 1 — Thiếu thông tin và phạm vi đóng

Một ứng dụng đăng ký khóa học có những fact:

\[
K=\{
\mathrm{enrolled}(\mathrm{Lan}),
\mathrm{fee\_paid}(\mathrm{Lan})
\}.
\]

Không có thông tin **has_block(Lan)** hoặc **¬has_block(Lan)**. Luật xét duyệt:

\[
\mathrm{admit}(x)=
\mathrm{enrolled}(x)\land
\mathrm{fee\_paid}(x)\land
\neg\mathrm{has\_block}(x).
\]

Hãy xác định kết quả theo:

1. OWA cho **has_block**.
2. CWA áp dụng riêng cho **has_block**, khi danh sách khóa học viên đã chốt đầy đủ.
3. Có fact **has_block(Lan)** được xác minh.

Giải thích vì sao việc chặn thao tác khi kết quả U **không tương đương** chứng minh **¬admit(Lan)** trong logic hai giá trị.

### Bài 2 — Đánh giá ba giá trị

Cho \(A=T\), \(B=U\), \(C=F\). Sử dụng các bảng K3 trong bài để tính:

\[
X=A\land\neg B,
\]

\[
Y=A\lor(B\land C),
\]

\[
Z=(A\land B)\lor C.
\]

Hãy ghi rõ từng phép trung gian thay vì nhảy thẳng đến kết quả.

### Bài 3 — Hai nguồn dữ liệu khác nhau

Một ứng dụng hỗ trợ sinh viên có hai vị từ:

- **registered(student, course)**: lấy từ danh sách học viên đã khóa sổ theo từng lớp.
- **has_external_certificate(student, topic)**: tổng hợp từ nhiều trang của đối tác, chưa bảo đảm đầy đủ.

Nên dùng CWA hay OWA cho từng vị từ? Cần ghi **phạm vi và thời điểm** nào để kết luận từ việc không thấy một sự kiện đăng ký? Nếu chứng chỉ đối tác chưa xuất hiện, có được kết luận sinh viên **chưa từng có chứng chỉ đó** hay không?

### Bài 4 — Dữ liệu đến trễ

Lúc 09:00, hệ thống đặt hàng không thấy **on_hold(o₂)** nên theo CWA đã gán **ready(o₂)=T**. Lúc 09:03, sự kiện **on_hold(o₂)** được đồng bộ đến, nhưng sự kiện thực tế có hiệu lực từ 08:58.

Hãy nêu ít nhất ba điều cần điều tra hoặc cập nhật, gồm cả câu hỏi về **độ đầy đủ của snapshot 09:00**, **kết luận đã phát hành** và **thay đổi để tránh tái diễn**.

### Tự đối chiếu

**Bài 1:** Với OWA, has_block(Lan)=U nên ¬has_block(Lan)=U; kết quả admit(Lan)=T∧T∧U=**U**. Với CWA có chứng nhận đầy đủ, has_block(Lan)=F theo giả định, nên admit(Lan)=**T**. Khi có fact has_block(Lan)=T, phủ định của nó là F và admit(Lan)=**F**. Việc ứng dụng tạm dừng với U là **chính sách thận trọng**, không phải chứng minh một mệnh đề âm.

**Bài 2:** ¬B=U, nên \(X=T\land U=\mathbf U\). \(B\land C=U\land F=F\), nên \(Y=T\lor F=\mathbf T\). \(A\land B=T\land U=U\), nên \(Z=U\lor F=\mathbf U\).

**Bài 3:** Có thể áp dụng **CWA trong đúng một lớp và kỳ đã khóa sổ** cho registered nếu dữ liệu được chứng nhận đầy đủ; việc không xuất hiện khi ấy được diễn giải là không có đăng ký hợp lệ trong phạm vi đó. Đối với has_external_certificate nên áp dụng **OWA** vì các nguồn đối tác chưa đầy đủ: không thấy chứng chỉ chỉ có nghĩa **chưa có bằng chứng**, chưa thể khẳng định sinh viên không có chứng chỉ.

**Bài 4:** Cần xác minh sự kiện giữ thực sự có hiệu lực từ 08:58 và vì sao nguồn đồng bộ chậm tới 09:03; kiểm tra liệu việc tuyên bố snapshot 09:00 đã đầy đủ có sai; tính lại kết luận ready(o₂) theo dữ liệu đúng thời điểm; xác định có thao tác đóng gói nào đã được thực hiện; ghi sự cố và bổ sung kiểm soát watermark, độ trễ hoặc giữ trạng thái U cho đến khi đủ dữ liệu.

## 17. Bảng ghi nhớ

| Khái niệm | Ý nghĩa chính |
| --- | --- |
| **CWA** | Không có trong tập được xác nhận đầy đủ thì được xem là sai **trong phạm vi đóng**. |
| **OWA** | Không tìm thấy một fact không có nghĩa đã chứng minh phủ định của fact ấy. |
| **T / F / U** | Đúng / Sai / Chưa biết: ba kết quả cần tách bạch khi dữ liệu thiếu. |
| **Phủ định tường minh** | Có căn cứ khẳng định mệnh đề âm. |
| **Negation as failure** | Coi việc không chứng minh được mệnh đề là cơ sở cho phủ định **theo ngữ nghĩa và phạm vi quy định**. |
| **K3** | Logic ba giá trị với ¬U=U, AND/OR phụ thuộc T/F/U. |
| **NULL trong SQL** | Dấu thiếu/chưa xác định trong một ô; so sánh thường cho UNKNOWN. |
| **NOT EXISTS** | Kiểm tra vắng mẫu khớp trong tập dữ liệu truy vấn; tính đầy đủ không tự được chứng minh. |
| **Không đơn điệu** | Khi bổ sung fact, một kết luận từ NAF có thể phải thu hồi. |
| **Quyết định với U** | Có thể tạm dừng hoặc yêu cầu xác minh theo chính sách; U không tự biến thành F. |

**Kết luận:** Trước khi suy luận từ dữ liệu thiếu, hãy xác định **dữ liệu đó có thật sự đầy đủ trong phạm vi nào**. CWA cho phép xem sự vắng mặt là phủ định khi có cam kết về độ đầy đủ; OWA giữ sự vắng mặt ở trạng thái chưa biết nếu chưa có bằng chứng phủ định. Phân biệt T, F và U giúp hệ thống suy luận, truy vấn dữ liệu và học máy tránh biến khoảng trống thông tin thành những khẳng định thiếu cơ sở, đồng thời đưa ra quyết định minh bạch và có thể kiểm tra.
