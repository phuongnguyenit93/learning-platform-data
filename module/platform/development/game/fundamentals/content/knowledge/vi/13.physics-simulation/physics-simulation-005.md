# Thiết kế khớp nối, dây, lò xo và vật thể liên kết

> **Trọng tâm bài học:** Chọn và kiểm chứng luật chuyển động cho khớp nối, thanh, dây và lò xo trong nguyên mẫu trò chơi. **Nguyên tắc cốt lõi:** Mô tả rõ chuyển động tương đối được phép trước khi chọn joint; sau đó kiểm tra điểm neo, chiều lực và sai số theo bước thời gian, thay vì suy luật vật lý từ hình ảnh đường nối.

## Mục tiêu học tập

- Chọn loại liên kết theo chuyển động cần giữ lại và chuyển động cần cấm.
- Đặt điểm neo đúng hệ tọa độ, phân biệt khoảng cách nghỉ, giới hạn chiều dài và sai số solver.
- Tính lực lò xo có dấu đúng và tính độ cứng, hệ số cản từ khối lượng, tần số và tỷ số giảm chấn.
- Phân biệt dây chỉ chịu kéo với thanh giữ khoảng cách hai chiều.
- Lắp một chuỗi vật thể mà không vô tình tạo các luật mâu thuẫn.
- Đo sai số, sửa nguyên nhân rung và kiểm chứng một mô hình nhỏ bằng mã chạy được.

## Từ một đường nối đến một luật chuyển động

Trong trò chơi đồ chơi treo, hai quả cầu có thể được vẽ nối với nhau bằng cùng một đường thẳng nhưng hành xử rất khác nhau. Thanh cứng giữ hai đầu cách nhau một khoảng. Dây cho phép hai đầu tiến lại gần nhưng không cho chúng đi xa quá mức. Lò xo có thể kéo dãn hoặc bị nén rồi dao động. Bản lề giữ một điểm chung nhưng vẫn cho vật quay. Hình ảnh giống nhau không có nghĩa là luật vật lý giống nhau.

Bài học này thuộc chương **Mô phỏng vật lý**, tập trung vào cách biến ý định thiết kế thành liên kết có thể mô phỏng, điều chỉnh và kiểm tra. Mục tiêu là xây dựng nguyên mẫu trò chơi, không thiết kế cơ cấu thật. Các ví dụ chỉ dùng hạt điểm và đồ chơi ảo vô hại.

Kiến thức cần có: vector hai chiều, tích vô hướng, lực và vận tốc, bước thời gian cố định. Trong công thức, chiều dài tính bằng mét mô phỏng, thời gian bằng giây, khối lượng bằng kilôgam mô phỏng. Khi đưa vào engine dùng đơn vị khác, phải quy đổi có chủ đích, không trộn pixel với mét ngay trong phép tính lực.

## 1. Liên kết thực sự ràng buộc điều gì?

Một rigid body phẳng có ba bậc tự do: tịnh tiến theo hai trục và quay quanh trục vuông góc mặt phẳng. Joint liên hệ chuyển động giữa hai body hoặc giữa một body và thế giới. Không nên hiểu joint là một thuộc tính làm vật “dính vào đâu đó” mà không xác định phần nào còn được chuyển động.

Bảng dưới xét **chuyển động tương đối trong 2D**, ở cấu hình thông thường, chưa xét thêm tiếp xúc hay joint khác:

| Ý định | Mô hình phù hợp | Điều bị hạn chế | Điều vẫn được phép |
|---|---|---|---|
| Miếng bảng đồ chơi quay quanh chốt | Bản lề, hinge/revolute | Hai điểm neo phải trùng nhau | Góc quay tương đối, nếu chưa chạm giới hạn |
| Con trượt đi trên một rãnh thẳng | Khớp trượt, slider/prismatic | Tịnh tiến vuông góc rãnh và quay tương đối | Tịnh tiến dọc rãnh trong giới hạn |
| Hai vật giữ một khoảng cách | Distance constraint hai chiều | Khoảng cách giữa hai điểm neo | Quay quanh nhau và quay riêng nếu không có ràng buộc khác |
| Quả cầu không được rời điểm treo quá xa | Dây giới hạn chiều dài | Chỉ cấm khoảng cách vượt giới hạn | Chuyển động khi dây chùng; chuyển động tiếp tuyến khi căng |
| Vật treo nảy mềm | Lò xo có giảm chấn | Không khóa khoảng cách tuyệt đối; tạo lực chống biến dạng | Co, dãn và dao động |
| Hai bộ phận giữ nguyên tư thế tương đối | Weld/fixed joint | Tịnh tiến và quay tương đối | Chuyển động chung của cụm |

Distance joint không tương đương weld joint. Hai thanh gắn bằng một distance joint vẫn có thể xoay tương đối dù khoảng cách hai điểm neo hoàn toàn đúng. Tương tự, một lò xo có độ cứng hữu hạn không loại bỏ hẳn một bậc tự do: nó làm chuyển động đó chịu lực phục hồi.

Trong 3D, rigid body có sáu bậc tự do; cách đếm ràng buộc phải làm lại. Chẳng hạn bản lề 3D phải duy trì cả trục quay, không chỉ làm trùng hai điểm như minh họa 2D.

### Joint không thay thế mọi quan hệ khác

- **Parent trong scene graph** là quan hệ tổ chức và biến đổi tọa độ, không tự tạo phản lực vật lý.
- **Đường vẽ, dây mesh hoặc sprite lò xo** là phần hiển thị; chúng không tự giới hạn chuyển động.
- **Collider** tạo tiếp xúc khi hình dạng gặp nhau, không tự bảo đảm một khoảng cách neo cố định.
- **Joint** là quan hệ solver phải giải. Nó cần body hợp lệ, điểm neo, tham số và vòng đời rõ ràng.

Nếu hai phần không bao giờ tách hoặc chuyển động tương đối, một rigid body với nhiều shape thường đơn giản hơn nhiều body hàn lại. Chỉ tách body khi trò chơi cần chuyển động, tách rời hoặc tương tác riêng của từng phần.

## 2. Đặt điểm neo: sai một hệ tọa độ, sai cả cơ chế

Gọi vị trí gốc body A là \(x_A\), góc quay là \(\theta_A\), điểm neo lưu trong hệ cục bộ của body là \(a_A\). Điểm neo trong thế giới:

\[
p_A=x_A+R(\theta_A)a_A.
\]

Với một điểm thế giới \(p\) cần gắn vào A, đổi ngược:

\[
a_A=R(-\theta_A)(p-x_A).
\]

Ví dụ, gốc body ở \((3,2)\), body quay \(90^\circ\), neo cục bộ tại \((1,0)\). Khi đó neo thế giới nằm ở \((3,3)\), không phải \((4,2)\). Nếu vô tình lưu neo thế giới vào trường yêu cầu neo cục bộ, joint có thể giật vật đi ngay khi tạo.

Một số engine cho API nhận neo thế giới rồi tự chuyển đổi; API khác yêu cầu người dùng cung cấp neo cục bộ. Phải đọc đúng hợp đồng của hàm đang dùng. Đừng suy ra từ tên biến `anchor`.

### Điểm neo không nhất thiết trùng tâm khối lượng

Lực tác dụng ở neo lệch tâm tạo mômen:

\[
\tau=r_xF_y-r_yF_x,
\]

trong đó \(r\) đi từ tâm khối lượng đến neo. Vì vậy cùng một lực kéo nhưng đổi vị trí neo có thể làm vật quay mạnh hơn hoặc yếu hơn.

Vận tốc tại neo cũng khác vận tốc tâm khối lượng:

\[
v_p=v_{cm}+\omega\times r.
\]

Trong 2D, \(\omega\times(r_x,r_y)=(-\omega r_y,\omega r_x)\). Lò xo gắn lệch tâm phải dùng vận tốc **hai neo**, không chỉ vận tốc tịnh tiến của hai body. Mã hạt điểm ở phần sau cố ý bỏ thành phần quay này; không sao chép nguyên xi nó thành solver rigid body.

### Trình tự lắp ráp không tạo cú giật ban đầu

1. Đặt hai body vào tư thế bắt đầu mong muốn.
2. Xác định neo trong thế giới và chuyển sang đúng hệ tọa độ theo API.
3. Đặt khoảng cách nghỉ hoặc giới hạn phù hợp tư thế đó, trừ khi cố ý tạo ứng suất ban đầu.
4. Kiểm tra hình va chạm có đang xuyên nhau hay không.
5. Tạo joint, vẽ debug hai neo, trục và giới hạn trước khi thêm đồ họa trang trí.

Giữ nguyên khoảng cách nghỉ là một quyết định thiết kế. Nếu kéo hai vật ra xa rồi đặt lại khoảng cách nghỉ bằng khoảng cách hiện tại ở mọi tick, bạn đang xóa biến dạng mà lò xo cần để sinh lực.

## 3. Thanh, dây và lò xo: ba luật khác nhau

Đặt:

\[
d=\|p_B-p_A\|,\qquad n=\frac{p_B-p_A}{d},\qquad
u=(v_{p_B}-v_{p_A})\cdot n.
\]

\(n\) hướng từ A tới B. \(u>0\) nghĩa là hai neo đang rời xa nhau theo đường nối. Trường hợp \(d\) gần bằng không cần nhánh xử lý riêng vì không thể chuẩn hóa vector không.

### 3.1. Thanh giữ khoảng cách hai chiều

Với chiều dài \(L\):

\[
C=d-L=0.
\]

Nếu \(d>L\), solver kéo hai neo lại. Nếu \(d<L\), solver đẩy chúng ra. Thanh lý tưởng có thể truyền cả kéo lẫn nén; hình ảnh một sợi dây mềm không đủ để biện minh cho luật này.

Với hai hạt không quay, đặt khối lượng nghịch đảo \(w_A=1/m_A\), \(w_B=1/m_B\). Hạt cố định dùng \(w=0\). Một phép sửa vị trí theo trọng số khối lượng là:

\[
\Delta p_A=\frac{w_A}{w_A+w_B}C n,\qquad
\Delta p_B=-\frac{w_B}{w_A+w_B}C n.
\]

Hạt nhẹ hơn bị sửa nhiều hơn. Nếu cả hai cố định thì mẫu số bằng không; không có chuyển động nào để solver sửa. Không được chia cho không hoặc coi đó là liên kết giải được.

Phép chiếu vị trí là một cách minh họa hình học, không phải toàn bộ phương pháp mô phỏng. Chỉ sửa vị trí mà giữ nguyên vận tốc đang đẩy vật ra xa sẽ làm lỗi xuất hiện lại ở bước kế tiếp.

### 3.2. Dây chỉ giới hạn khoảng cách lớn nhất

Dây lý tưởng không giãn có:

\[
C=d-L_{max}\leq0.
\]

- Khi \(d<L_{max}\), dây chùng: không có lực đẩy để làm nó thẳng ra.
- Khi dây căng, phản lực chỉ được kéo hai đầu lại, không được đẩy chúng xa nhau.
- Nếu hai đầu ở giới hạn nhưng đang tiến lại gần, dây phải cho phép chúng tiến lại gần.

Có thể mô tả điều kiện lý tưởng bằng độ căng \(T\):

\[
T\geq0,\quad C\leq0,\quad TC=0.
\]

Điều cuối nói rằng dây chùng thì không có độ căng; dây có độ căng thì đang ở biên chiều dài. Đây là ràng buộc một phía, khác điều kiện bằng của thanh.

**Tình huống kiểm tra nhanh:** neo A cố định ở gốc, vật B tại \(x=0{,}5\), dây dài \(1\), vận tốc B là \(-1\) theo trục x và không có ngoại lực. Sau \(0{,}01\) giây, B phải ở gần \(x=0{,}49\), không bị đẩy tới \(x=1\). Nếu vật bị đẩy ra, bạn đã viết thanh chứ chưa viết dây.

Một dây chỉ có hai đầu không mô tả được dây vòng quanh chướng ngại. Muốn có khả năng đó cần nhiều đoạn, các hạt trung gian hoặc một hệ dây chuyên dụng có va chạm. Vẽ dây cong bằng đường Bézier cũng không tự tạo sự quấn hoặc ma sát.

### 3.3. Lò xo và giảm chấn dọc trục

Mô hình đơn giản có chiều dài nghỉ \(L_0\), độ cứng \(k\) và hệ số cản \(c\):

\[
F_A=\left[k(d-L_0)+cu\right]n,\qquad F_B=-F_A.
\]

Kiểm tra dấu bằng hai trường hợp:

- Lò xo bị kéo dãn, hai neo đứng yên: \(d-L_0>0\); A bị kéo về B và B bị kéo về A.
- Lò xo ở chiều dài nghỉ nhưng hai đầu đang rời nhau: \(u>0\); thành phần cản chống sự rời nhau.

Ở trạng thái bị nén và đứng yên, thành phần lò xo đổi dấu, đẩy hai đầu ra. Đây là lò xo hai chiều, không phải dây đàn hồi chỉ chịu kéo.

Nếu dùng lực trên cho cả cặp, công suất do giảm chấn là:

\[
P_{damping}=F_{A,damping}\cdot v_{p_A}
+F_{B,damping}\cdot v_{p_B}=-cu^2\leq0.
\]

Với \(c\geq0\), giảm chấn dọc trục không tự bơm năng lượng trong mô hình liên tục. Tuy vậy, một phép tích phân rời rạc không phù hợp vẫn có thể mất ổn định. Tính chất đúng của công thức lực không thay thế kiểm tra bước thời gian.

Không dùng `velocity *= 0.9` mỗi khung hình để giả làm giảm chấn của lò xo. Cách đó vừa phụ thuộc tần số cập nhật, vừa cản cả chuyển động chung của cụm. Khi hai đầu cùng đi với cùng vận tốc, \(u=0\); giảm chấn nội bộ đúng không nên cản sự tịnh tiến chung đó.

### Ba đại lượng chiều dài không được trộn

| Đại lượng | Ý nghĩa | Có phải lúc nào cũng bằng khoảng cách hiện tại? |
|---|---|---|
| \(d\) | Khoảng cách đo ở bước hiện tại | Có, theo định nghĩa |
| \(L_0\) | Chiều dài lò xo không biến dạng | Không |
| \(L_{max}\) | Chiều dài tối đa của dây hoặc giới hạn joint | Không |

Một lò xo mềm có thể có thêm chặn chiều dài cứng. Khi đó lực đàn hồi và ràng buộc giới hạn cùng tồn tại; cần biết solver ưu tiên và phối hợp chúng ra sao. Không mặc định mọi trường `length` trong mọi engine đều cùng nghĩa.

## 4. Chỉnh cảm giác bằng tần số, khối lượng và giảm chấn

Trong mô hình một bậc tự do không quay, hai khối lượng tự do nối bằng lò xo có khối lượng rút gọn:

\[
\mu=\frac{m_Am_B}{m_A+m_B}=\frac{1}{w_A+w_B}.
\]

Khi một đầu cố định, \(\mu\) bằng khối lượng đầu động. Tần số tự nhiên không giảm chấn và tỷ số giảm chấn là:

\[
f=\frac{1}{2\pi}\sqrt{\frac{k}{\mu}},\qquad
\zeta=\frac{c}{2\sqrt{k\mu}}.
\]

Do đó, nếu thiết kế muốn một nhịp dao động thay vì đoán \(k\):

\[
k=\mu(2\pi f)^2,\qquad c=2\zeta\mu(2\pi f).
\]

Đơn vị: \(k\) là N/m, \(c\) là N·s/m, \(f\) là Hz và \(\zeta\) không có đơn vị.

Ví dụ hai hạt, mỗi hạt có khối lượng \(1\) kg, muốn \(f=2\) Hz và \(\zeta=0{,}7\):

\[
\mu=0{,}5\text{ kg},\quad
k\approx78{,}96\text{ N/m},\quad
c\approx8{,}80\text{ N·s/m}.
\]

Nếu khóa một đầu nhưng giữ \(k\) cũ, \(\mu\) đổi thành \(1\) kg nên tần số không còn \(2\) Hz. Cảm giác thay đổi không nhất thiết là lỗi engine.

Trong mô hình tuyến tính liên tục một bậc tự do:

- \(\zeta=0\): không có giảm chấn; dao động không tự tắt.
- \(0<\zeta<1\): dao động tắt dần.
- \(\zeta=1\): giảm chấn tới hạn.
- \(\zeta>1\): không dao động qua lại nhưng có thể trở về chậm hơn.

“Tới hạn” không có nghĩa là bảo đảm trở về nhanh nhất trong mọi chuỗi vật thể, mọi giới hạn, mọi engine hoặc mọi bước thời gian. Các điều kiện va chạm và nhiều mode dao động làm hệ phức tạp hơn.

### Neo lệch tâm làm thay đổi khối lượng hiệu dụng

Với rigid body 2D, phản ứng dọc hướng \(n\) còn phụ thuộc mômen quán tính. Một biểu thức khối lượng nghịch đảo hiệu dụng của ràng buộc khoảng cách là:

\[
w_{eff}=\frac1{m_A}+\frac1{m_B}
+\frac{(r_A\times n)^2}{I_A}
+\frac{(r_B\times n)^2}{I_B}.
\]

Các hạng của body cố định được lấy bằng không. \(r_A,r_B\) tính từ tâm khối lượng đến neo. Vì thế công thức rút gọn chỉ dùng hai khối lượng là đúng cho mô hình hạt hoặc trường hợp không có đóng góp quay, không phải công thức tổng quát của mọi joint.

### Chiều dài nghỉ khác chiều dài cân bằng khi có trọng lực

Với một vật khối lượng \(m\) treo thẳng dưới neo cố định bằng lò xo lý tưởng, ở cân bằng tĩnh:

\[
k(d_{eq}-L_0)=mg
\quad\Rightarrow\quad d_{eq}=L_0+\frac{mg}{k}.
\]

Vật \(1\) kg, \(k=100\) N/m và \(g=9{,}81\) m/s² làm lò xo dãn thêm khoảng \(0{,}0981\) m. Nếu cần vật đứng yên ở chiều dài tổng \(1\) m, có thể chọn \(L_0\approx0{,}9019\) m cho chính mô hình này. Đừng kết luận solver sai chỉ vì chiều dài ở cân bằng không bằng chiều dài nghỉ.

## 5. Từ một liên kết đến một cụm đồ chơi

Hãy coi hệ là một đồ thị:

- Đỉnh là body.
- Cạnh là joint hoặc lực liên kết.
- Neo thế giới tương ứng một đầu cố định của đồ thị.

```mermaid
flowchart LR
    W["Neo cố định"] ---|dây giới hạn| A["Quả cầu A"]
    A ---|lò xo có giảm chấn| B["Quả cầu B"]
    B ---|thanh giữ khoảng cách| C["Quả cầu C"]
    C ---|bản lề| D["Miếng đồ chơi D"]
```

Sơ đồ cho biết quan hệ nhưng chưa đủ để mô phỏng. Mỗi cạnh còn cần neo, chiều dài, tham số, quy tắc va chạm và điều kiện tồn tại.

### 5.1. Chia đoạn một dây

Để dây có hình dáng uốn cong, có thể dùng một dãy hạt hoặc đoạn cứng nối với nhau. Nhiều đoạn giúp biểu diễn độ cong và tương tác cục bộ tốt hơn nhưng tăng số ràng buộc. Không có quy luật “càng nhiều đoạn càng tốt” nếu solver không đủ ngân sách.

Nếu mục tiêu là mô phỏng **cùng một dây lý tưởng hóa**, khi đổi số đoạn phải xét lại tham số. Tổng chiều dài là tổng chiều dài đoạn; tổng khối lượng cũng cần giữ nhất quán. Với các lò xo giống nhau mắc nối tiếp và tải dọc trục, độ cứng tương đương là \(k_{eq}=k_{segment}/N\). Giữ nguyên độ cứng từng đoạn khi tăng số đoạn sẽ làm cả dây mềm hơn. Quan hệ này không tự mô tả được độ cứng uốn hoặc ma sát giữa các đoạn.

Dây có các đoạn chỉ giữ khoảng cách nhưng không có ràng buộc góc có thể gập tự do tại nút. Muốn dây trông bớt gãy khúc có thể làm mượt đường hiển thị; muốn dây **chống uốn trong vật lý** phải thêm mô hình phù hợp, không chỉ tăng độ mượt mesh.

### 5.2. Va chạm giữa các vật được nối

Va chạm giữa hai đoạn kề nhau có thể cần tắt để chúng không liên tục đẩy nhau tại vị trí joint. Tuy nhiên, tắt mọi va chạm trong cả chuỗi lại cho phép các đoạn xa nhau xuyên qua nhau.

Một chính sách dễ hiểu là tách:

- Cặp liền kề: cân nhắc bỏ va chạm nếu hình dạng và joint đòi hỏi.
- Cặp không liền kề: quyết định riêng có cần tự va chạm hay không.
- Dây với môi trường: quyết định dựa trên cơ chế chơi, không dựa trên đường vẽ.

Trong Box2D, `collideConnected` điều khiển va chạm giữa hai body nối bằng joint; tài liệu mô tả mặc định không cho cặp đó va chạm. Đó không phải một cờ tự động giải quyết toàn bộ tự va chạm của chuỗi. [Tài liệu Box2D: Simulation](https://box2d.org/documentation/md_simulation.html).

### 5.3. Vòng kín và ràng buộc mâu thuẫn

Ba thanh dài \(1\), \(1\) và \(3\) không tạo được một tam giác phẳng. Tăng số vòng lặp solver không thể biến dữ liệu hình học bất khả thi thành đúng.

Lỗi ít hiển nhiên hơn là khóa vị trí body bằng mã gameplay trong khi joint kéo nó sang vị trí khác, hoặc vừa hàn cứng vừa đòi hai neo phải cách nhau một chiều dài không phù hợp. Các bộ điều khiển đó đang tranh quyền sở hữu cùng chuyển động.

Với một vật do người chơi điều khiển, hãy chọn rõ:

- Điều khiển bằng lực/mômen và để solver phản ứng.
- Điều khiển body động học theo khả năng engine hỗ trợ.
- Hoặc bỏ mô phỏng vật lý cho cơ chế đó và viết luật kinematic riêng.

Không nên vừa teleport body động mỗi khung hình vừa mong joint có phản ứng tự nhiên, trừ một thiết kế có xử lý trạng thái và giới hạn rất rõ.

## 6. Thời gian và solver quyết định chất lượng liên kết

Một vòng mô phỏng đơn giản:

```text
nhận lệnh gameplay
→ cập nhật mục tiêu theo tick vật lý
→ chia tick thành các bước nhỏ nếu cần
→ tính lực, dự đoán chuyển động
→ giải các ràng buộc và tiếp xúc
→ lấy trạng thái sau bước
→ xử lý sự kiện, cập nhật phần hiển thị
```

Hai nút điều chỉnh thường bị nhầm:

| Tham số | Tác dụng chính | Không tự bảo đảm |
|---|---|---|
| Bước con, substep | Giảm quãng thời gian và quãng chuyển động mỗi lần cập nhật lực/ràng buộc | Dữ liệu hình học đúng hoặc mọi va chạm đều được phát hiện |
| Vòng lặp solver | Giải đi giải lại các ràng buộc tương tác trong một bước | Độ phân giải theo thời gian tốt hơn cho lực cứng |

Một chuỗi được giải lần lượt có thể kéo đoạn thứ nhất đúng rồi lại làm nó sai khi sửa đoạn thứ hai. Tăng vòng lặp giúp lan truyền hiệu chỉnh nhưng không bảo đảm sai số bằng không ở ngân sách hữu hạn. Tăng substep còn cập nhật lực và hướng liên kết thường xuyên hơn. Tài liệu Box2D dùng bước cố định và nêu rằng thêm substep có thể giảm độ dãn của chuỗi joint dài. [Tài liệu Box2D: Simulation](https://box2d.org/documentation/md_simulation.html).

### Không biến độ cứng thành vô hạn

Trong mô hình lò xo tích phân lực tường minh hoặc bán ẩn đơn giản, \(k\) lớn làm chuyển động có thang thời gian ngắn. Nếu bước mô phỏng quá thưa, hệ có thể rung mạnh hoặc nổ số. Tăng \(c\) tùy tiện cũng không bảo đảm ổn định cho cách tích phân đó.

Nếu ý định là “không dãn”, hãy dùng ràng buộc hình học mà engine hỗ trợ, thay vì tăng lực lò xo tới một số rất lớn. Nếu ý định là “rất cứng nhưng có độ mềm”, cần chọn solver, bước thời gian và tham số mềm tương ứng. Một ngưỡng ổn định của bộ tích phân trong ví dụ nhỏ không nên áp nguyên xi cho solver của engine khác.

### Lực, xung lượng và phát hiện đứt

Lực đo bằng N; xung lượng đo bằng N·s. Nếu API trả xung lượng ràng buộc \(J\) của khoảng thời gian \(h\), có thể suy ra lực trung bình theo cách API định nghĩa bằng \(J/h\). Không chia tùy ý cho `renderDelta` khi dữ liệu được tích lũy trong tick vật lý khác.

Đối với dây đồ chơi có thể tách khi kéo mạnh, hãy xác định chính sách bằng lời trước:

- Đại lượng nào được đo: độ dãn, lực phản ứng hay xung lượng?
- Giá trị đo là đỉnh một bước hay trung bình qua một cửa sổ?
- Phải vượt ngưỡng trong bao lâu mới tách?
- Sự kiện có được phát đúng một lần không?

Đặt yêu cầu hủy liên kết vào hàng đợi và thực hiện ở thời điểm engine cho phép, thường ngoài lúc solver đang duyệt cấu trúc. Đồng thời xóa tham chiếu đồ họa, âm thanh kéo căng và handle joint để không dùng lại đối tượng đã hủy. Không suy ra lực phản ứng có ý nghĩa vật lý từ riêng độ dài vector sửa vị trí của solver hạt minh họa bên dưới.

## 7. Ví dụ hoàn chỉnh: phòng thử nghiệm hạt điểm

**Bối cảnh:** người thiết kế một màn đồ chơi treo cần phân biệt lỗi chọn luật với lỗi solver trước khi đưa vào engine. Sản phẩm đầu ra là một chương trình kiểm thử tự chứa cho thanh, dây và lò xo; các cảnh được dựng độc lập để tham số của cảnh trước không làm nhiễu cảnh sau.

**Dữ kiện đầu vào và tiêu chí đầu ra chính:** các vị trí dưới đây tính bằng mét mô phỏng, khối lượng động bằng kg và vận tốc bằng m/s. Mỗi cảnh có neo A tại gốc, đứng yên; các tùy chọn không nêu dùng mặc định trong mã.

| Cảnh | Đầu vào của B và liên kết | Chạy | Đầu ra phải kiểm chứng |
|---|---|---|---|
| Thanh | B tại `(1, 0)`, khối lượng `1`, vận tốc `(0, 2)`, chiều dài `1` | `120` tick, mỗi tick `1/60` s, `gy = -9.81` | Mỗi tick có khoảng cách gần `1` trong sai số `1e-8`; A không đổi vị trí |
| Dây chùng | B tại `(0.5, 0)`, khối lượng `1`, vận tốc `(-1, 0)`, giới hạn `1` | Một bước `0.01` s, một bước con, không trọng lực | `xB = 0.49`, `vxB = -1` trong sai số `1e-8`; không đẩy B ra |
| Lò xo | B tại `(1.5, 0)`, khối lượng `1`, đứng yên; `rest = 1`, `k = 100`, `c = 20` | `180` tick, mỗi tick `1/60` s, `8` bước con | Khoảng cách gần `1` và `vxB` gần `0`, sai số `1e-4` |

Năm kiểm thử còn lại trong chương trình phủ dây vừa căng, phân chia hiệu chỉnh theo khối lượng, chuyển động tâm khối, hai điểm trùng nhau và dữ liệu không hợp lệ. Đây là những nhánh biên cần chạy cùng các cảnh chính, không chỉ kiểm tra bằng mắt.

Đoạn mã sau là một mô hình tự chứa chạy bằng Node.js, không phụ thuộc engine hoặc thư viện ngoài. Lưu **toàn bộ một code block** thành `toy-links.cjs`, rồi chạy:

```sh
node toy-links.cjs
```

Mục đích là quan sát khác biệt giữa thanh, dây và lò xo, không thay thế engine sản xuất.

Phạm vi mô hình:

- Hạt điểm 2D có vị trí, vận tốc và khối lượng nghịch đảo; `mass = 0` quy ước là neo cố định, không phải một vật động khối lượng không.
- Lò xo dùng lực Hooke và giảm chấn dọc trục; vận tốc cập nhật trước vị trí.
- Thanh/dây dùng phép chiếu vị trí theo khối lượng, tái dựng vận tốc rồi sửa vận tốc tương đối bị cấm.
- Có bước con và vòng lặp; không có quay, collider, tiếp xúc, ma sát, mômen, tự va chạm, tạo hình dây hay cơ chế đứt.
- Phép chiếu và tích phân có sai số và có thể làm mất năng lượng. Mô hình không cam kết bảo toàn năng lượng của con lắc.

```js
'use strict';
const assert = require('node:assert/strict');

const EPS = 1e-10;
const TAUT_EPS = 1e-8;

function finite(...values) {
  if (!values.every(Number.isFinite)) {
    throw new Error('Tham so phai huu han');
  }
}

function particle(x, y, mass, vx = 0, vy = 0) {
  finite(x, y, mass, vx, vy);
  if (mass < 0) throw new Error('Khoi luong am');
  if (mass === 0 && (vx !== 0 || vy !== 0)) {
    throw new Error('Neo co dinh phai co van toc bang 0');
  }
  return { x, y, vx, vy, w: mass === 0 ? 0 : 1 / mass };
}

function world() {
  return { bodies: [], links: [], springs: [] };
}

function addBody(w, ...args) {
  w.bodies.push(particle(...args));
  return w.bodies.length - 1;
}

function checkPair(w, a, b) {
  if (!Number.isInteger(a) || !Number.isInteger(b) ||
      !w.bodies[a] || !w.bodies[b] || a === b) {
    throw new Error('Cap hat khong hop le');
  }
  if (w.bodies[a].w + w.bodies[b].w === 0) {
    throw new Error('Khong noi hai neo co dinh trong mo hinh nay');
  }
}

function addLink(w, a, b, length, type) {
  checkPair(w, a, b);
  finite(length);
  if (length <= 0 || !['rod', 'rope'].includes(type)) {
    throw new Error('Lien ket khong hop le');
  }
  w.links.push({ a, b, length, type });
}

function addSpring(w, a, b, rest, k, c) {
  checkPair(w, a, b);
  finite(rest, k, c);
  if (rest < 0 || k < 0 || c < 0) {
    throw new Error('Tham so lo xo am');
  }
  w.springs.push({ a, b, rest, k, c });
}

// Khi hai hat trung nhau, quy uoc huong +x de tranh chia cho 0.
// Day la quy uoc cho phong thu, khong phai huong vat ly duy nhat.
function geometry(a, b) {
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const d = Math.hypot(dx, dy);
  return d > EPS ? { d, nx: dx / d, ny: dy / d }
                 : { d, nx: 1, ny: 0 };
}

function projectPosition(w, link) {
  const a = w.bodies[link.a], b = w.bodies[link.b];
  const { d, nx, ny } = geometry(a, b);
  const error = d - link.length;
  if (link.type === 'rope' && error <= 0) return;
  const scale = error / (a.w + b.w);
  a.x += a.w * scale * nx;
  a.y += a.w * scale * ny;
  b.x -= b.w * scale * nx;
  b.y -= b.w * scale * ny;
}

function projectVelocity(w, link) {
  const a = w.bodies[link.a], b = w.bodies[link.b];
  const { d, nx, ny } = geometry(a, b);
  const radial = (b.vx - a.vx) * nx + (b.vy - a.vy) * ny;
  if (link.type === 'rope' &&
      (d < link.length - TAUT_EPS || radial <= 0)) return;
  const impulse = radial / (a.w + b.w);
  a.vx += a.w * impulse * nx;
  a.vy += a.w * impulse * ny;
  b.vx -= b.w * impulse * nx;
  b.vy -= b.w * impulse * ny;
}

function step(w, dt, options = {}) {
  const { gx = 0, gy = 0, substeps = 4, iterations = 8 } = options;
  finite(dt, gx, gy, substeps, iterations);
  if (dt <= 0 || !Number.isInteger(substeps) || substeps < 1 ||
      !Number.isInteger(iterations) || iterations < 1) {
    throw new Error('Buoc mo phong khong hop le');
  }
  const h = dt / substeps;
  for (let sub = 0; sub < substeps; sub++) {
    const old = w.bodies.map(b => ({ x: b.x, y: b.y }));
    const forces = w.bodies.map(() => ({ x: 0, y: 0 }));

    // Tinh moi luc tu cung trang thai dau buoc con.
    for (const s of w.springs) {
      const a = w.bodies[s.a], b = w.bodies[s.b];
      const { d, nx, ny } = geometry(a, b);
      const radial = (b.vx - a.vx) * nx + (b.vy - a.vy) * ny;
      const force = s.k * (d - s.rest) + s.c * radial;
      const fx = force * nx, fy = force * ny;
      forces[s.a].x += fx; forces[s.a].y += fy;
      forces[s.b].x -= fx; forces[s.b].y -= fy;
    }

    for (let i = 0; i < w.bodies.length; i++) {
      const b = w.bodies[i];
      if (b.w === 0) continue;
      b.vx += (gx + forces[i].x * b.w) * h;
      b.vy += (gy + forces[i].y * b.w) * h;
      b.x += b.vx * h;
      b.y += b.vy * h;
    }

    for (let pass = 0; pass < iterations; pass++) {
      for (const link of w.links) projectPosition(w, link);
    }

    // Dua hieu chinh vi tri vao van toc, khong de hai trang thai lech nhau.
    for (let i = 0; i < w.bodies.length; i++) {
      const b = w.bodies[i];
      if (b.w === 0) continue;
      b.vx = (b.x - old[i].x) / h;
      b.vy = (b.y - old[i].y) / h;
    }
    for (let pass = 0; pass < iterations; pass++) {
      for (const link of w.links) projectVelocity(w, link);
    }
    for (const b of w.bodies) finite(b.x, b.y, b.vx, b.vy);
  }
}

function distance(w, a, b) {
  return geometry(w.bodies[a], w.bodies[b]).d;
}
function near(actual, expected, tolerance = 1e-8) {
  assert.ok(Math.abs(actual - expected) <= tolerance,
    `${actual} khong gan ${expected} trong sai so ${tolerance}`);
}
function run(w, ticks, options = {}) {
  for (let i = 0; i < ticks; i++) step(w, 1 / 60, options);
}
function test(name, fn) {
  fn();
  console.log(`[PASS] ${name}`);
}

test('Thanh giu chieu dai; neo khong bi di chuyen', () => {
  const w = world();
  const a = addBody(w, 0, 0, 0);
  const b = addBody(w, 1, 0, 1, 0, 2);
  addLink(w, a, b, 1, 'rod');
  for (let i = 0; i < 120; i++) {
    step(w, 1 / 60, { gy: -9.81 });
    near(distance(w, a, b), 1);
  }
  near(w.bodies[a].x, 0); near(w.bodies[a].y, 0);
});

test('Day chung khong day vat ra ngoai', () => {
  const w = world();
  const a = addBody(w, 0, 0, 0);
  const b = addBody(w, 0.5, 0, 1, -1, 0);
  addLink(w, a, b, 1, 'rope');
  step(w, 0.01, { substeps: 1 });
  near(w.bodies[b].x, 0.49);
  near(w.bodies[b].vx, -1);
});

test('Day cang chan van toc roi xa, khong bat nguoc nhu cao su', () => {
  const w = world();
  const a = addBody(w, 0, 0, 0);
  const b = addBody(w, 0.99, 0, 1, 2, 0);
  addLink(w, a, b, 1, 'rope');
  step(w, 1 / 60, { substeps: 1 });
  near(distance(w, a, b), 1);
  near(w.bodies[b].vx, 0);
});

test('Hieu chinh chia theo khoi luong, giu tam khoi cua cap tu do', () => {
  const w = world();
  const a = addBody(w, 0, 0, 1);
  const b = addBody(w, 2, 0, 3);
  addLink(w, a, b, 1, 'rod');
  step(w, 1 / 60, { substeps: 1 });
  near(w.bodies[a].x, 0.75);
  near(w.bodies[b].x, 1.75);
  near((w.bodies[a].x + 3 * w.bodies[b].x) / 4, 1.5);
});

test('Lo xo co giam chan tro ve gan chieu dai nghi', () => {
  const w = world();
  const a = addBody(w, 0, 0, 0);
  const b = addBody(w, 1.5, 0, 1);
  addSpring(w, a, b, 1, 100, 20);
  run(w, 180, { substeps: 8 });
  near(distance(w, a, b), 1, 1e-4);
  near(w.bodies[b].vx, 0, 1e-4);
});

test('Cap lo xo nhan luc doi nhau, khong doi van toc tam khoi', () => {
  const w = world();
  const a = addBody(w, 0, 0, 1, 0.3, 0);
  const b = addBody(w, 1.2, 0, 3, 0.3, 0);
  addSpring(w, a, b, 1, 40, 4);
  run(w, 60);
  near((w.bodies[a].vx + 3 * w.bodies[b].vx) / 4, 0.3);
});

test('Diem trung nhau duoc xu ly huu han va tai lap cung dau vao', () => {
  function scene() {
    const w = world();
    const a = addBody(w, 0, 0, 0);
    const b = addBody(w, 0, 0, 1);
    addLink(w, a, b, 1, 'rod');
    run(w, 10);
    near(distance(w, a, b), 1);
    return w;
  }
  assert.deepEqual(scene(), scene());
});

test('Tu choi du lieu khong hop le', () => {
  assert.throws(() => particle(0, 0, -1));
  assert.throws(() => particle(0, 0, 0, 1, 0));
  const w = world();
  const a = addBody(w, 0, 0, 0), b = addBody(w, 1, 0, 0);
  assert.throws(() => addLink(w, a, b, 1, 'rod'));
  assert.throws(() => step(w, 0));
});

console.log('Hoan tat 8 phep thu mo hinh hat.');
```

### Đọc kết quả thay vì chỉ thấy chữ PASS

Chương trình in tám dòng `[PASS]` và dòng tổng kết nếu các điều kiện kiểm tra đều đúng. Nếu có điều kiện sai, `assert` dừng chương trình tại phép thử đó. Các phép thử không chứng minh mô hình đúng cho mọi tham số.

Đầu ra đầy đủ khi các kiểm thử đạt:

```text
[PASS] Thanh giu chieu dai; neo khong bi di chuyen
[PASS] Day chung khong day vat ra ngoai
[PASS] Day cang chan van toc roi xa, khong bat nguoc nhu cao su
[PASS] Hieu chinh chia theo khoi luong, giu tam khoi cua cap tu do
[PASS] Lo xo co giam chan tro ve gan chieu dai nghi
[PASS] Cap lo xo nhan luc doi nhau, khong doi van toc tam khoi
[PASS] Diem trung nhau duoc xu ly huu han va tai lap cung dau vao
[PASS] Tu choi du lieu khong hop le
Hoan tat 8 phep thu mo hinh hat.
```

Đặc biệt, kiểm tra thanh bảo đảm chiều dài trong trường hợp một liên kết độc lập, không bảo đảm một mạng hàng trăm liên kết đạt cùng sai số. Kiểm tra tâm khối cho thấy phân phối hiệu chỉnh theo khối lượng hợp lý trong ví dụ, không chứng minh bảo toàn năng lượng. So sánh hai lần chạy trên cùng môi trường chỉ kiểm tra khả năng lặp lại của ví dụ, không bảo đảm mô phỏng mạng lockstep đồng nhất trên mọi engine và kiến trúc.

### Phân tích thiết kế và nhánh biên trong mã

**Lực được cộng trước khi cập nhật.** Mọi lò xo đọc cùng trạng thái đầu bước con. Nếu cập nhật vận tốc ngay sau từng lò xo, các lò xo sau sẽ đọc vận tốc đã bị lò xo trước thay đổi, tạo thêm phụ thuộc thứ tự không chủ đích.

**Neo cố định có khối lượng nghịch đảo bằng không.** Lực phản ứng vẫn có thể được tính ở đầu neo, nhưng không làm neo chuyển động trong mô hình. Đây là giới hạn nền thế giới cứng, không phải một vật động thông thường.

**Dây chỉ chiếu khi vượt chiều dài.** Nhánh `error <= 0` giữ khoảng chùng. Khi sửa vận tốc, nhánh `radial <= 0` cho phép vật tiến lại gần neo. Thanh thì bỏ cả thành phần vận tốc tương đối dọc trục, ở cả hai dấu.

**Tái dựng vận tốc không phải phép màu.** Nó giữ liên hệ giữa thay đổi vị trí và vận tốc lưu trữ, nhưng tạo ra một phương pháp số cụ thể có tính tiêu tán. Một solver engine có thể dùng xung lượng, warm starting, độ mềm hoặc kỹ thuật ổn định khác. Không kết luận rằng engine phải dùng đúng thứ tự này.

**Trùng điểm phải có quy ước.** Ở khoảng cách bằng không không có hướng duy nhất để khôi phục chiều dài dương. Mã dùng trục +x cho khả năng lặp lại. Một trò chơi có thể dùng hướng cấu hình hoặc hướng hợp lệ gần nhất, nhưng không nên để xuất hiện NaN.

## 8. Đưa ý tưởng vào engine mà không sao chép sai tham số

Đi từ hành vi đã kiểm tra sang engine theo các bước:

1. Chọn joint gần nhất với luật cần có, không chọn theo hình biểu tượng trong editor.
2. Tạo body và neo đúng hệ tọa độ; bật hiển thị debug.
3. Xác nhận khoảng cách nghỉ, giới hạn và cờ bật/tắt thật sự có hiệu lực.
4. Kiểm tra khi không có trọng lực, rồi mới thêm trọng lực và va chạm.
5. Điều chỉnh theo tick vật lý cố định trước khi gắn input/render.
6. Thử lại khi đổi khối lượng, tư thế neo, số đoạn và ngân sách solver.

Các ví dụ tài liệu cho thấy tên trường không thể dùng thay cho việc đọc ngữ nghĩa:

- **Box2D 3.2:** distance joint có cấu hình spring bằng Hertz và damping ratio. Tài liệu còn nêu rằng khi tắt spring, joint trở thành cứng và giới hạn không còn hoạt động. Vì vậy không thể chỉ đặt `maxLength` rồi mặc định đã có một dây chùng đúng ý. Hãy đối chiếu đầy đủ cấu hình của đúng phiên bản. [Box2D: Distance Joint](https://box2d.org/documentation/group__distance__joint.html).
- **Godot 4.4:** `DampedSpringJoint2D` phân biệt `rest_length`, `length`, `stiffness` và `damping`; tài liệu gọi `damping` là tỷ số giảm chấn. Không đưa trực tiếp hệ số \(c\) tính bằng N·s/m vào một trường nhận tỷ số không đơn vị. [Godot 4.4: DampedSpringJoint2D](https://docs.godotengine.org/en/4.4/classes/class_dampedspringjoint2d.html).

Các liên kết trên để tra ngữ nghĩa API, không phải một hướng dẫn chuyển đổi một-một mọi thông số giữa hai engine. Cần kiểm tra cả phiên bản, đơn vị và backend vật lý đang dùng. Không thay native solver của engine bằng phép chiếu vị trí thủ công lên cùng body sau mỗi bước, vì như vậy hai bộ mô phỏng sẽ cùng sửa một trạng thái.

## 9. Quan sát và sửa lỗi theo thứ tự

Khi chuỗi đồ chơi rung, hãy thu nhỏ tình huống trước khi tăng mọi thông số chất lượng.

| Hiện tượng | Kiểm tra trước | Thử nghiệm giúp phân biệt nguyên nhân |
|---|---|---|
| Vật giật ngay khi tạo joint | Neo local/world, chiều dài ban đầu, collider xuyên nhau | Tắt trọng lực, chỉ giữ một liên kết và vẽ hai neo |
| Dây chùng tự đẩy vật ra | Dùng điều kiện bằng thay vì giới hạn một phía | Đặt vật vào nửa chiều dài dây, không ngoại lực |
| Lò xo kéo vật càng xa hơn | Dấu của vector, lực đối nhau, dấu vận tốc tương đối | Kéo dãn một chút, đặt vận tốc bằng không và quan sát gia tốc đầu |
| Cả cụm đang trôi thì bị chậm vô cớ | Cản toàn bộ vận tốc thay vì cản vận tốc tương đối | Cho hai đầu cùng vận tốc trong môi trường không ngoại lực |
| Chuỗi dài dãn ở đầu neo | Số đoạn, tỷ lệ khối lượng, solver hữu hạn | So sánh sai số từng đoạn khi tăng riêng substep rồi tăng riêng vòng lặp |
| Rung chỉ xảy ra khi bật collider | Va chạm các đoạn kề hoặc hình xuyên ban đầu | Hiển thị contact và so sánh khi tắt đúng một cặp va chạm |
| Lò xo mềm chạy được nhưng cứng thì mất ổn định | Bước thời gian và phương pháp tích phân | Giảm bước con với cùng tổng thời gian, không thay đồng thời \(k\) |
| Sau khi tách dây vẫn còn đường vẽ hoặc lỗi handle | Vòng đời joint và đối tượng hiển thị | Ghi một sự kiện tạo/tách và kiểm tra tham chiếu sau bước |

### Những số liệu đáng ghi

Với mỗi đoạn thanh, ghi \(e_i=|d_i-L_i|\). Với dây, chỉ phần vi phạm dương là lỗi chiều dài: \(e_i=\max(0,d_i-L_{max,i})\). Dây chùng không phải lỗi.

Đối với một chuỗi, có thể ghi:

- Sai số lớn nhất và sai số trung bình từng đoạn.
- Vị trí/vận tốc của các đầu neo.
- Số body, số joint đang hoạt động và số cặp tiếp xúc.
- Thời gian CPU của bước mô phỏng ở cùng cảnh thử.
- Sự xuất hiện giá trị không hữu hạn hoặc vận tốc tăng bất thường.

Với lò xo có trọng lực, so sánh quanh **vị trí cân bằng dự kiến**, không quanh \(L_0\) một cách máy móc. Nếu đang dùng solver có độ mềm chủ đích, sai lệch khác không có thể là kết quả thiết kế, không phải một lỗi phải xóa bằng mọi giá.

## Lỗi thường gặp và cách sửa

Bảng chẩn đoán ở mục 9 giúp cô lập nguyên nhân. Các cách sửa dưới đây là thay đổi cụ thể cần kiểm tra lại bằng cảnh nhỏ, không phải lời khuyên tăng mọi thông số cùng lúc.

| Cách làm sai hoặc biểu hiện | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
|---|---|---|
| Truyền tọa độ neo thế giới vào trường local; vật giật khi tạo joint | Body quay hoặc tịnh tiến khiến neo thực tế khác điểm dự định, tạo sai số ban đầu lớn | Chuyển bằng `R(-theta) * (p - x)` hoặc hàm đổi tọa độ của engine; vẽ neo trước và sau khi quay body để xác nhận cùng điểm gắn |
| Dây chùng tự đẩy quả cầu ra | Dùng `d - L = 0` như thanh, vô tình tạo phản lực nén | Chỉ chiếu vị trí dây khi `d > Lmax`; tại biên chỉ loại vận tốc đang rời xa. Chạy cảnh `x = 0.5`, `Lmax = 1`, `vx = -1` để bảo đảm vật vẫn tiến vào |
| Lò xo càng dãn càng đẩy hai đầu ra xa | Đảo dấu vector nối hoặc gán cùng chiều lực cho cả hai đầu; mô hình bơm năng lượng hoặc đổi động lượng chung | Chốt `n` từ A tới B, dùng `FA = (k * (d - L0) + c * u) * n`, `FB = -FA`; kiểm tra cặp đứng yên bị dãn có gia tốc hướng vào nhau |
| Toàn cụm chậm lại dù hai đầu có cùng vận tốc | Nhân toàn bộ vận tốc mỗi khung hình để giả giảm chấn nội bộ; cản cả chuyển động tâm khối và phụ thuộc nhịp render | Dùng thành phần vận tốc tương đối dọc đường nối; thử hai đầu cùng vận tốc khi không có ngoại lực và kiểm tra vận tốc tâm khối không đổi |
| Nhập hệ số cản `c` vào trường damping ratio | Nhầm N·s/m với tỷ số không đơn vị, khiến cảm giác không khớp thiết kế | Đọc kiểu tham số theo đúng phiên bản engine; tính `zeta = c / (2 * sqrt(k * mu))` trong mô hình áp dụng được, rồi thử lại thay vì chép số trực tiếp |
| Chuỗi rung mãi dù tăng vòng lặp | Joint đòi chiều dài bất khả thi hoặc mã gameplay teleport body ngược yêu cầu solver; tăng ngân sách chỉ giải đi giải lại mâu thuẫn | Kiểm tra tính khả thi hình học của vòng kín, bỏ bộ điều khiển cạnh tranh; sau đó mới thay riêng bước con hoặc vòng lặp và đo sai số |
| Xuất hiện NaN khi hai neo trùng nhau | Chuẩn hóa vector có độ dài bằng không hoặc chia tổng khối lượng nghịch đảo bằng không | Chặn dữ liệu hai neo cố định; dùng ngưỡng độ dài và hướng dự phòng có chủ đích. Thử điểm trùng nhau để bảo đảm vị trí, vận tốc đều hữu hạn |
| Dây đã tách nhưng hình vẽ hoặc handle vẫn được dùng | Hủy joint mà không quản lý vòng đời đối tượng liên quan, hoặc hủy ngay khi solver đang duyệt | Xếp yêu cầu tách vào hàng đợi theo API; phát sự kiện một lần, dọn handle và phần hiển thị sau bước được phép; kiểm tra lần cập nhật tiếp theo không truy cập joint cũ |

## Bài thực hành

### Bài 1 (A): Chọn liên kết đúng với luật chơi

**Đầu vào:** một quả cầu đồ chơi được nối với neo bằng đoạn dây dài tối đa \(2\) m. Người chơi được kéo quả cầu vào gần neo; khi thả ra, dây không được tự đẩy cầu ra xa. Bỏ trọng lực và ngoại lực trong cảnh kiểm tra, đặt cầu đứng yên cách neo \(1\) m.

**Đầu ra:** chọn một bản lề, thanh hai chiều hay dây giới hạn; viết điều kiện khoảng cách tương ứng. Nêu kết quả quan sát sau một tick giúp phát hiện chọn sai, kể cả khi dùng cùng một đường vẽ cho thanh và dây.

### Bài 2 (B): Tính tham số cho một vật treo ảo

**Đầu vào:** một hạt \(0{,}5\) kg nối với neo cố định, bỏ trọng lực. Muốn tần số tự nhiên \(3\) Hz và tỷ số giảm chấn \(0{,}5\). Sau đó tăng khối lượng lên \(2\) kg nhưng giữ nguyên \(f\) và \(\zeta\).

**Đầu ra:** tính \(\mu\), \(k\), \(c\) cho cả hai cấu hình, ghi đơn vị và làm tròn hai chữ số thập phân. Giải thích vì sao thay đổi khối lượng đòi hỏi đổi tham số.

### Bài 3 (C): Tách chuyển động quay khỏi kéo dãn

**Đầu vào:** hai miếng đồ chơi được nối bằng distance joint ở hai điểm lệch tâm, khoảng cách đặt trước \(0{,}4\) m. Sai số khoảng cách đo được dưới \(10^{-4}\) m, nhưng góc tương đối thay đổi. Thiết kế mới cần giữ toàn bộ tư thế tương đối; có hai phương án sản phẩm: hai miếng không bao giờ tách, hoặc hai miếng phải tách được theo lệnh gameplay.

**Đầu ra:** viết một chẩn đoán cho hiện tượng hiện tại, chọn mô hình cho từng phương án mới và nêu hai tiêu chí nghiệm thu về khoảng cách, góc. Đây có phải bằng chứng distance joint bị lỗi không? Không bổ sung lực xoay tùy ý để che triệu chứng.

### Bài 4 (D): Mở rộng phòng thử thành chuỗi

**Đầu vào:** dùng các hàm trong chương trình, tạo neo tại `(0, 0)` và bốn hạt động, mỗi hạt \(0{,}25\) kg. Nối liên tiếp bằng bốn thanh dài \(0{,}5\) m; đặt hạt thứ `i` tại `(0.5 * i, 0)`, với `i = 1..4`, vận tốc bằng không. Chạy `240` tick, mỗi tick `1/60` s, `gy = -9.81`, `substeps = 4`. So sánh `iterations = 2` và `12`, mỗi lần dựng lại cảnh từ đầu.

Sau đó đổi các thanh thành dây giới hạn cùng chiều dài và đặt hạt thứ `i` tại `(0.25 * i, 0)` để có khoảng chùng ban đầu; lặp lại hai mức vòng lặp. Chương trình này chưa có va chạm, vì vậy các hạt hoặc đoạn đi xuyên nhau không phải lỗi trong phạm vi nó đã công bố.

**Đầu ra:** cho mỗi cấu hình, xuất dãy `240` giá trị sai số lớn nhất trong các đoạn sau mỗi tick, bốn sai số cực đại theo từng đoạn trong cả lượt chạy và thời gian chạy đo được. Dùng \(|d-L|\) cho thanh nhưng \(\max(0,d-L_{max})\) cho dây; viết nhận xét dựa trên số đo, không coi khoảng chùng là lỗi. Giữ mọi tham số khác như nhau trong từng phép so sánh vòng lặp.

<details>
<summary>Đáp án và gợi ý cho Bài thực hành 1–4</summary>

**Bài 1 (A).** Dùng giới hạn chiều dài một phía: \(d-2\leq0\). Đưa cầu vào trong bán kính \(2\) m và đứng yên trong môi trường không trọng lực. Dây đúng giữ nó đứng yên; thanh hai chiều sẽ đẩy ra tới chiều dài đặt trước. Bản lề khóa trùng hai neo nên không biểu diễn khoảng chùng này. Với đầu vào đã cho, sau một tick khoảng cách vẫn là \(1\) m trong sai số số học của mô hình, bởi không có lực hay vi phạm giới hạn cần sửa.

**Bài 2 (B).** Khi một đầu cố định, \(\mu=m\). Cấu hình đầu:

\[
k=0{,}5(6\pi)^2\approx177{,}65\text{ N/m},
\qquad c=2(0{,}5)(0{,}5)(6\pi)\approx9{,}42\text{ N·s/m}.
\]

Khối lượng tăng bốn lần từ \(0{,}5\) lên \(2\) kg nên cả \(k\) lẫn \(c\) phải tăng bốn lần trong mô hình một bậc tự do này: khoảng \(710{,}61\) N/m và \(37{,}70\) N·s/m. Làm vậy giữ nguyên hai tỷ số định nghĩa \(f\) và \(\zeta\). Sau khi đổi vẫn phải kiểm tra phương pháp số với bước thời gian đang dùng.

**Bài 3 (C).** Chưa có bằng chứng lỗi: một ràng buộc khoảng cách không khóa góc tương đối. Nếu hai miếng không cần độc lập, gộp thành một body nhiều shape; nếu phải tách, dùng weld/fixed joint và xử lý hủy joint đúng vòng đời. Hai tiêu chí nghiệm thu có thể là: trong toàn bộ cảnh thử, sai lệch khoảng cách neo không quá \(10^{-4}\) m và sai lệch góc tương đối so với góc lắp ban đầu không quá \(10^{-3}\) rad. Đây là ngưỡng chấp nhận do bài thử đặt ra, không phải bảo đảm mặc định của engine; nếu chưa đạt phải xem lại mô hình, ngân sách và tham số mềm. Đừng thêm các lực xoay ngẫu nhiên chỉ để che việc chọn sai joint.

**Bài 4 (D).** Có thể nối đoạn mã sau vào cuối chương trình hoàn chỉnh ở mục 7. Mỗi lần gọi tạo world mới; phép đo chỉ bao gồm vòng mô phỏng và ghi số liệu trong bộ nhớ, chưa gồm xuất JSON:

```js
function measureChain(type, iterations) {
  const w = world();
  const spacing = type === 'rod' ? 0.5 : 0.25;
  addBody(w, 0, 0, 0);
  for (let i = 1; i <= 4; i++) {
    addBody(w, spacing * i, 0, 0.25);
    addLink(w, i - 1, i, 0.5, type);
  }
  const perSegmentPeak = [0, 0, 0, 0];
  const eMaxByTick = [];
  const start = process.hrtime.bigint();
  for (let tick = 0; tick < 240; tick++) {
    step(w, 1 / 60, { gy: -9.81, substeps: 4, iterations });
    let tickPeak = 0;
    w.links.forEach((link, i) => {
      const delta = distance(w, link.a, link.b) - link.length;
      const error = type === 'rod' ? Math.abs(delta) : Math.max(0, delta);
      perSegmentPeak[i] = Math.max(perSegmentPeak[i], error);
      tickPeak = Math.max(tickPeak, error);
    });
    eMaxByTick.push(tickPeak);
  }
  const milliseconds = Number(process.hrtime.bigint() - start) / 1e6;
  return { type, iterations, eMaxByTick, perSegmentPeak, milliseconds };
}
for (const type of ['rod', 'rope']) {
  for (const iterations of [2, 12]) {
    console.log(JSON.stringify(measureChain(type, iterations)));
  }
}
```

Mỗi dòng JSON phải có `240` mẫu và `4` cực đại đoạn, tất cả hữu hạn và không âm. Khi dây còn chùng, đóng góp sai số chiều dài của nó là `0`, không phải độ dài còn thiếu. Kết luận phải dựa trên số đo của cấu hình đã chạy. Có thể kỳ vọng nhiều vòng lặp giúp giảm một số sai số liên kết, nhưng không được ghi sẵn một tỷ lệ cải thiện hoặc cam kết sai số bằng không. Thời gian phụ thuộc máy, JIT và tải nền; nên chạy lặp, làm nóng trước và so sánh trung vị nếu dùng để quyết định ngân sách thật. Tăng số đoạn làm thay đổi bài toán; muốn so sánh cùng một dây phải giữ tổng chiều dài, tổng khối lượng và mô hình độ cứng nhất quán.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao một đường vẽ hoặc quan hệ parent không đủ để tạo phản lực vật lý giữa hai body?
2. Vì sao vận tốc tâm khối lượng không luôn là vận tốc cần dùng trong giảm chấn của một lò xo gắn lệch tâm?
3. Khi dây đang ở giới hạn chiều dài nhưng hai đầu tiến lại gần, solver nên giữ hay loại vận tốc dọc trục đó? Vì sao?
4. Vì sao tăng số vòng lặp không thay thế hoàn toàn việc giảm bước thời gian khi lò xo trở nên cứng?
5. Trong mô hình treo thẳng có trọng lực, vì sao chiều dài cân bằng có thể lớn hơn chiều dài nghỉ mà không phải lỗi solver?
6. Kiểm thử tái lập hai lần trên cùng môi trường và kiểm thử tâm khối có đủ để khẳng định mô hình bảo toàn năng lượng và lockstep trên mọi nền tảng không?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Đường vẽ chỉ mô tả hình ảnh; parent chỉ tổ chức và biến đổi tọa độ. Chúng không cung cấp phương trình ràng buộc hay lực phản ứng cho solver, nên cần joint, lực hoặc một luật kinematic được viết rõ ràng.
2. Neo lệch tâm còn chuyển động do quay: \(v_p=v_{cm}+\omega\times r\). Bỏ phần quay có thể tính sai tốc độ co dãn giữa hai neo và do đó tính sai lực cản, ngay cả khi vận tốc tịnh tiến của hai body giống nhau.
3. Phải cho phép tiến lại gần: dây chỉ cấm kéo xa quá giới hạn, không truyền lực nén. Loại cả vận tốc hướng vào sẽ biến dây thành thanh ở biên và làm mất khoảng chùng hợp lệ.
4. Vòng lặp giúp giải các ràng buộc tương tác của một bước; bước nhỏ hơn còn cập nhật lực, hướng và chuyển động theo thời gian thường xuyên hơn. Lò xo cứng có thang thời gian ngắn, nên một bước tích phân quá thưa vẫn có thể mất ổn định dù giải hình học nhiều lần.
5. Ở cân bằng, lực lò xo phải đỡ trọng lực: \(k(d_{eq}-L_0)=mg\), do đó \(d_{eq}=L_0+mg/k\). Chiều dài nghỉ là trạng thái không biến dạng, không phải chiều dài cân bằng trong mọi ngoại lực.
6. Không. Hai phép thử chỉ chứng minh các thuộc tính được đo trong cấu hình đã chạy; phép chiếu có thể làm mất năng lượng, còn môi trường tính toán khác có thể cho kết quả số khác. Muốn kết luận về năng lượng hoặc lockstep phải xây dựng và chạy các kiểm chứng riêng phù hợp.

</details>

## Checklist trước khi xuất bản

- [ ] Mô tả bằng lời chuyển động tương đối bị cấm và được phép của từng joint; kiểm tra lựa chọn thanh, dây hay lò xo khớp mô tả.
- [ ] Vẽ debug hai neo sau khi dịch và quay body; xác nhận local/world và điểm gắn đúng hợp đồng API.
- [ ] Ghi rõ đơn vị, chiều dài nghỉ, giới hạn và khoảng cách hiện tại; không ghi đè chiều dài nghỉ mỗi tick.
- [ ] Chạy cảnh dây chùng không ngoại lực và cảnh dây ở biên đang tiến vào; xác nhận không phát sinh lực đẩy ra.
- [ ] Kiểm tra lực lò xo ở trạng thái dãn, nén và chuyển động cùng vận tốc; hai đầu nhận lực đối nhau.
- [ ] Chặn khối lượng âm, tham số không hữu hạn, bước thời gian không dương và trường hợp chia cho không; thử hai neo trùng nhau.
- [ ] Chạy mô phỏng theo tick cố định; ghi riêng bước con và vòng lặp, thay một tham số mỗi phép so sánh.
- [ ] Đo lỗi từng đoạn bằng công thức đúng loại liên kết; ghi cực đại trong toàn lượt, không chỉ quan sát frame cuối.
- [ ] Kiểm tra dữ liệu vòng kín khả thi và không có mã gameplay tranh quyền điều khiển với solver trên cùng body động.
- [ ] Xác nhận chính sách va chạm cặp kề, cặp xa và môi trường; không suy khả năng quấn vật cản từ đường vẽ.
- [ ] Thử tạo và tách joint; xác nhận thời điểm hủy hợp lệ, sự kiện một lần và không còn handle hoặc hình vẽ mồ côi.
- [ ] Chạy đủ tám kiểm thử mẫu và cảnh chuỗi dự kiến; ghi rõ mô hình hạt không có quay, collider và không bảo đảm lockstep đa nền tảng.

## Kết luận

Thiết kế một liên kết bắt đầu từ câu hỏi: **hai vật được phép chuyển động tương đối như thế nào?** Từ đó mới chọn bản lề, thanh, dây, lò xo hoặc liên kết cứng. Điểm neo, đơn vị, khối lượng và bước thời gian quyết định cách luật ấy được hiện thực hóa.

Một nguyên mẫu tốt không chỉ nhìn giống dây hay lò xo. Nó có trường hợp kiểm tra để chứng minh dây không đẩy khi chùng, lực đàn hồi có dấu đúng, neo không chạy mất và sai số của chuỗi nằm trong mức chấp nhận của trò chơi. Hãy giữ mô hình nhỏ có thể giải thích được trước khi tăng số đoạn, đồ họa, âm thanh và độ phức tạp tương tác.

## Tài liệu tham khảo

- [Box2D 3.2 — Simulation](https://box2d.org/documentation/md_simulation.html): tra vòng đời body/joint, hệ tọa độ neo, tick cố định, bước con và chính sách va chạm giữa các body được nối.
- [Box2D 3.2 — Distance Joint](https://box2d.org/documentation/group__distance__joint.html): tra chiều dài nghỉ, giới hạn, điều kiện bật spring, Hertz và damping ratio của distance joint; đối chiếu cấu hình trước khi mô phỏng dây.
- [Godot 4.4 — DampedSpringJoint2D](https://docs.godotengine.org/en/4.4/classes/class_dampedspringjoint2d.html): phân biệt `rest_length`, `length`, `stiffness` và `damping` theo đúng tài liệu phiên bản, tránh nhầm hệ số cản với tỷ số giảm chấn.
