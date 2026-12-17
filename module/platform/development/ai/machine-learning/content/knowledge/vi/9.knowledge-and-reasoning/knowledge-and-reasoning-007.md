# Phân biệt hệ quả logic với kết luận suy ra từ dữ liệu thống kê

Một hệ thống AI có thể kết luận “hóa đơn A phải được gắn cờ kiểm tra” vì điều đó **bắt buộc đúng theo các quy tắc đã khai báo**. Cũng hệ thống ấy có thể kết luận “khách hàng B có khả năng ngừng sử dụng dịch vụ cao” vì **dữ liệu quá khứ cho thấy những trường hợp tương tự thường có kết quả như vậy**. Hai kết luận nghe có vẻ giống nhau, nhưng căn cứ, mức độ bảo đảm và cách kiểm tra hoàn toàn khác nhau.

Bài học thuộc chương **Tri thức và suy luận** trong module **AI_MACHINE_LEARNING**. Khi chuyển một nhu cầu thực tế thành bài toán tìm kiếm, suy luận hoặc học máy, người thiết kế phải xác định đâu là tri thức có thể suy diễn bằng luật, đâu là thông tin cần ước lượng từ mẫu, và đâu là quyết định phải cân nhắc rủi ro. Việc phân biệt này giúp tránh biến tương quan thành “chân lý”, không bỏ sót ngoại lệ của quy tắc, xây dựng đặc trưng đúng thời điểm và đánh giá khả năng khái quát hóa của mô hình cổ điển.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phát biểu khái niệm **hệ quả logic** (\(\Gamma\models\varphi\)) và diễn giải điều kiện “đúng trong mọi mô hình thỏa tiền đề”.
2. Phân biệt hệ quả logic với **phép suy diễn hình thức** (\(\Gamma\vdash\varphi\)), nhận ra suy luận hợp lệ và ngụy biện khẳng định hệ quả.
3. Giải thích tại sao một quan sát thống kê, xác suất dự đoán hoặc mô hình phân loại tốt **không tự tạo thành mệnh đề tất yếu**.
4. Tính và diễn giải tỷ lệ thực nghiệm, xác suất có điều kiện và mức độ không chắc chắn trên một bộ dữ liệu nhỏ.
5. Tách **quy tắc nghiệp vụ**, **dự đoán rủi ro** và **quyết định hành động** trong hệ thống AI kết hợp luật với học máy.
6. Chọn phương pháp kiểm chứng phù hợp: chứng minh/phản mô hình cho logic; kiểm định trên dữ liệu chưa thấy, sai số và thay đổi phân phối cho thống kê.

## 1. Hai loại câu hỏi mà hệ thống AI thường gặp

Hãy xem một ứng dụng hỗ trợ xử lý hóa đơn và chăm sóc khách hàng.

**Câu hỏi A — suy luận theo quy tắc:** hệ thống đã được cấp quy tắc “mọi hóa đơn quá hạn đều phải gắn cờ kiểm tra”, đồng thời biết “hóa đơn A quá hạn”. Có thể suy ra “hóa đơn A phải gắn cờ kiểm tra” không?

**Câu hỏi B — suy luận từ dữ liệu:** trong một mẫu khách hàng lịch sử, người truy cập dịch vụ ít thường có tỷ lệ ngừng sử dụng cao hơn. Một khách mới truy cập ít có chắc chắn ngừng sử dụng hay không?

Ở A, khi quy tắc và dữ kiện là các tiền đề đúng trong hệ thống, kết luận **được bảo đảm bởi quan hệ logic**. Ở B, dữ liệu cung cấp **bằng chứng về khuynh hướng**, nhưng một khách cụ thể vẫn có thể là ngoại lệ. Cả hai cách làm đều hữu ích; nhầm lẫn chúng tạo ra quyết định thiếu cơ sở.

| Góc so sánh | Hệ quả logic | Kết luận từ dữ liệu thống kê |
| --- | --- | --- |
| Nguồn căn cứ | Các mệnh đề và quy tắc đã được phát biểu. | Quan sát, mẫu dữ liệu, mô hình xác suất và giả định lấy mẫu. |
| Câu hỏi chính | Kết luận có **bắt buộc đúng** khi mọi tiền đề đúng không? | Dữ liệu ủng hộ kết luận **mạnh đến đâu** và còn bất định gì? |
| Loại bảo đảm | Bảo đảm tính hợp lệ **trong hệ logic và tiền đề đang xét**. | Độ tin cậy phụ thuộc dữ liệu, mô hình, giả định và khả năng khái quát hóa. |
| Cách bác bỏ | Tìm **phản mô hình**: tiền đề đúng nhưng kết luận sai. | Tìm dữ liệu phản chứng, sai số, lệch mẫu, sự thay đổi phân phối; một ngoại lệ đơn lẻ không nhất thiết bác bỏ khuynh hướng. |
| Ví dụ | “A quá hạn” và “quá hạn ⇒ gắn cờ” suy ra “A cần gắn cờ”. | “60% khách hoạt động thấp trong mẫu đã rời dịch vụ” dẫn tới một ước lượng rủi ro, không phải sự chắc chắn. |
| Nguy cơ điển hình | Quy tắc sai, dữ kiện sai, không nhất quán, dùng giả định thiếu. | Mẫu lệch, nhãn nhiễu, rò rỉ dữ liệu, khớp quá mức, nhầm tương quan với nguyên nhân. |

Từ “chắc chắn” trong logic cần hiểu **có điều kiện**: nếu tri thức đầu vào không phản ánh thực tế hoặc quy tắc doanh nghiệp thay đổi, suy luận vẫn có thể hợp lệ về hình thức nhưng không chính xác với thế giới bên ngoài.

## 2. Hệ quả logic: điều gì bắt buộc đúng từ tiền đề?

### 2.1. Cú pháp, ngữ nghĩa và quan hệ hệ quả

Trong logic, một **mệnh đề** là phát biểu có thể nhận giá trị đúng hoặc sai theo một cách diễn giải. Ta dùng:

- \(P\): “hóa đơn A quá hạn”.
- \(Q\): “hóa đơn A cần được gắn cờ kiểm tra”.
- \(P\rightarrow Q\): “nếu A quá hạn thì A cần được gắn cờ”.
- \(\Gamma=\{P\rightarrow Q,\;P\}\): tập các tiền đề (còn gọi là cơ sở tri thức trong ví dụ).

**Định nghĩa hệ quả logic:**

\[
\boxed{\Gamma\models\varphi}
\quad\Longleftrightarrow\quad
\text{mọi mô hình làm cho tất cả mệnh đề trong }\Gamma\text{ đúng}
\text{ đều làm }\varphi\text{ đúng.}
\]

Một **mô hình** ở đây là cách gán ý nghĩa/giá trị cho các ký hiệu sao cho các mệnh đề có thể được đánh giá đúng hay sai. Với logic mệnh đề, mô hình là cách gán \(\text{True}/\text{False}\) cho từng biến; với logic vị từ, mô hình còn bao gồm miền đối tượng và ý nghĩa các quan hệ.

Trong ví dụ, \(\{P\rightarrow Q,P\}\models Q\). Không có cách gán nào khiến cả “\(P\rightarrow Q\)” và “\(P\)” đều đúng mà “\(Q\)” lại sai. Quy tắc suy luận này được gọi là **Modus Ponens**:

\[
\frac{P\rightarrow Q\qquad P}{Q}.
\]

Đây là một quan hệ về **tính đúng của suy luận**, khác với việc quan sát thấy \(P\) và \(Q\) đi cùng nhau nhiều lần.

### 2.2. Bảng chân trị và phản mô hình

Trong logic mệnh đề cổ điển, \(P\rightarrow Q\) chỉ sai khi \(P\) đúng còn \(Q\) sai:

| \(P\) | \(Q\) | \(P\rightarrow Q\) | Cả \(P\rightarrow Q\) và \(P\) đều đúng? |
| --- | --- | --- | --- |
| Sai | Sai | Đúng | Không |
| Sai | Đúng | Đúng | Không |
| Đúng | Sai | Sai | Không |
| Đúng | Đúng | Đúng | **Có** |

Hàng cuối là trường hợp duy nhất thỏa cả hai tiền đề; ở đó \(Q\) đúng. Vì vậy, kết luận \(Q\) là hệ quả logic.

Ngược lại, suy luận

\[
P\rightarrow Q,\quad Q\quad\therefore P
\]

**không hợp lệ** (*affirming the consequent*, khẳng định hệ quả). Phản mô hình rất đơn giản: lấy \(P\) sai và \(Q\) đúng. Khi ấy \(P\rightarrow Q\) đúng, \(Q\) đúng, nhưng \(P\) sai. Trong nghiệp vụ, một hóa đơn có thể được gắn cờ **vì nghi vấn gian lận hoặc lý do khác**, dù chưa quá hạn. Việc có cờ kiểm tra không chứng minh lý do “quá hạn”.

Một quy tắc hợp lệ khác là **Modus Tollens**:

\[
P\rightarrow Q,\quad \neg Q\quad\therefore\neg P.
\]

Kết luận này chỉ được bảo đảm nếu tiền đề \(P\rightarrow Q\) thực sự đúng theo ngữ nghĩa đã định nghĩa. Nếu câu nói đời thường “hóa đơn quá hạn thường bị gắn cờ” chỉ mô tả một quy trình có ngoại lệ, không thể tự coi đó là mệnh đề kéo theo tuyệt đối.

### 2.3. Từ mệnh đề sang luật tổng quát

Để nói đến **mọi hóa đơn**, có thể dùng logic vị từ:

\[
\forall x\;\bigl(\operatorname{Overdue}(x)
\rightarrow\operatorname{MustFlag}(x)\bigr).
\]

Kèm dữ kiện \(\operatorname{Overdue}(A)\), suy ra \(\operatorname{MustFlag}(A)\). Điều này minh họa việc áp dụng một luật chung cho đối tượng cụ thể.

Lưu ý ngữ nghĩa: \(\operatorname{MustFlag}(A)\) nghĩa là **A phải được gắn cờ theo quy tắc**, không chứng minh thao tác gắn cờ **đã được nhân viên thực hiện**. Muốn kết luận về hành động đã xảy ra, cần vị từ riêng như \(\operatorname{Flagged}(A)\), cùng những dữ kiện hoặc quy tắc thực sự liên kết chúng.

### 2.4. Hệ quả logic khác phép chứng minh cú pháp

Hai ký hiệu hay gặp:

- \(\Gamma\models\varphi\): **hệ quả ngữ nghĩa**; mọi mô hình thỏa \(\Gamma\) cũng thỏa \(\varphi\).
- \(\Gamma\vdash\varphi\): có thể **dẫn xuất bằng hệ quy tắc chứng minh** đang dùng.

Một hệ chứng minh **đúng đắn** (*sound*) không dẫn xuất mệnh đề không được tiền đề kéo theo: \(\Gamma\vdash\varphi\Rightarrow\Gamma\models\varphi\). Với một hệ chứng minh **đầy đủ** (*complete*) đối với ngôn ngữ/ngữ nghĩa đã chọn, chiều ngược lại cũng đúng. Các tính chất này thuộc về **hệ logic và hệ chứng minh cụ thể**, không có nghĩa mọi công cụ suy luận trên máy tính đều tự động hoàn tất mọi truy vấn trong thời gian hữu hạn.

### 2.5. Tiền đề không nhất quán và tri thức thiếu

Trong logic cổ điển, nếu \(\Gamma\) **vô nghiệm** (không có mô hình nào thỏa mọi tiền đề), thì theo định nghĩa ngữ nghĩa \(\Gamma\models\varphi\) đối với **mọi** \(\varphi\). Đây là hệ quả hình thức được gọi là *nguyên lý bùng nổ* (*principle of explosion*), không phải bằng chứng rằng mọi kết luận về thế giới đều đúng. Vì vậy, trước khi tin kết quả của bộ suy luận, cần kiểm tra cơ sở tri thức có nhất quán không.

Ngoài ra, **không biết** một sự kiện chưa đủ để kết luận phủ định sự kiện đó. Theo quan điểm *open-world*, thiếu dữ kiện \(\operatorname{Overdue}(B)\) không suy ra \(\neg\operatorname{Overdue}(B)\). Một cơ sở dữ liệu có thể dùng chính sách *closed-world* để coi điều không được ghi nhận là sai, nhưng đó là **giả định bổ sung của ứng dụng** chứ không phải kết quả tất yếu của logic cổ điển.

## 3. Kết luận thống kê: điều gì có khả năng xảy ra từ dữ liệu?

### 3.1. Quan sát, quần thể, mẫu và mục tiêu ước lượng

Trong suy luận thống kê, ta thường quan tâm đến một **quần thể** (chẳng hạn tất cả khách hàng sẽ sử dụng dịch vụ trong quý tới) nhưng chỉ quan sát được một **mẫu** (chẳng hạn khách hàng quý trước).

Giả sử:

- \(X=1\): khách có mức hoạt động thấp trước thời điểm dự đoán.
- \(Y=1\): khách rời dịch vụ trong 30 ngày tiếp theo.
- \(P(Y=1\mid X=1)\): xác suất một khách rời dịch vụ **với điều kiện** khách thuộc nhóm hoạt động thấp, theo phân phối quần thể đang xét.

Từ dữ liệu có nhãn, ta ước lượng:

\[
\widehat{P}(Y=1\mid X=1)
=\frac{\text{số khách hoạt động thấp và đã rời dịch vụ}}
{\text{tổng số khách hoạt động thấp trong mẫu}}.
\]

Dấu mũ \(\widehat{\phantom{p}}\) nhấn mạnh đây là **ước lượng từ mẫu**, không phải một quy tắc đúng với mọi khách hàng. Sự đáng tin của phép suy rộng còn phụ thuộc cách lấy mẫu, chất lượng nhãn, thời điểm quan sát, sai số ước lượng và khả năng phân phối tương lai thay đổi.

### 3.2. Ví dụ tính tay với 200 khách hàng

**Dữ liệu dưới đây hoàn toàn giả định để học, không phải số liệu của doanh nghiệp.** Mỗi khách có một nhãn kết quả quan sát sau 30 ngày:

| Hoạt động trước dự đoán | Rời dịch vụ \(Y=1\) | Không rời \(Y=0\) | Tổng |
| --- | ---: | ---: | ---: |
| Thấp \(X=1\) | 24 | 16 | 40 |
| Không thấp \(X=0\) | 32 | 128 | 160 |
| **Tổng** | **56** | **144** | **200** |

Từ bảng:

\[
\widehat{P}(Y=1\mid X=1)=\frac{24}{40}=0{,}60=60\%,
\]

\[
\widehat{P}(Y=1\mid X=0)=\frac{32}{160}=0{,}20=20\%.
\]

Tỷ lệ rời dịch vụ quan sát được trong nhóm hoạt động thấp **cao gấp ba lần** nhóm còn lại: \(0{,}60/0{,}20=3\). Độ chênh lệch tỷ lệ là **40 điểm phần trăm**, không phải “tăng 40%”.

Nhưng trong 40 khách hoạt động thấp, có **16 người không rời dịch vụ**. Ngay trong mẫu ta đã có phản ví dụ đối với quy tắc tuyệt đối “mọi khách hoạt động thấp đều rời”. Không thể biến kết luận thống kê “nhóm này có tỷ lệ rời cao hơn” thành hệ quả logic \(X=1\Rightarrow Y=1\).

Chiều điều kiện cũng quan trọng:

\[
\widehat{P}(X=1\mid Y=1)=\frac{24}{56}\approx42{,}9\%
\]

**khác** \(\widehat{P}(Y=1\mid X=1)=60\%\). Trong số 56 người đã rời dịch vụ, **32 người (khoảng 57,1%)** thuộc nhóm không có hoạt động thấp. Vì vậy, chỉ ưu tiên nhóm hoạt động thấp còn có thể bỏ sót phần lớn khách rời dịch vụ trong mẫu này.

### 3.3. Bất định do lấy mẫu

Giả sử 40 khách hoạt động thấp là những quan sát độc lập, đại diện và chia sẻ cùng xác suất rời dịch vụ \(p\) trong một quần thể ổn định. Ước lượng \(\widehat p=0{,}60\) vẫn có **sai số lấy mẫu**. Trong mô hình Bernoulli độc lập, sai số chuẩn ước lượng xấp xỉ:

\[
\operatorname{SE}(\widehat p)
\approx\sqrt{\frac{\widehat p(1-\widehat p)}{n}}
=\sqrt{\frac{0{,}6\cdot0{,}4}{40}}
\approx0{,}0775.
\]

Con số này chỉ tính phần bất định do lấy mẫu dưới giả định trên, không tự bao gồm thiên lệch chọn mẫu, chất lượng nhãn kém hay sự khác biệt giữa khách hàng cũ và tương lai.

Khi cần khoảng tin cậy cho tỷ lệ, có thể dùng **khoảng Wilson** thay cho áp dụng máy móc \(\widehat p\pm1{,}96\,\operatorname{SE}\), nhất là với mẫu ít hoặc tỷ lệ gần 0/1. Khoảng tin cậy 95% theo nghĩa tần suất là một **phương pháp** có độ bao phủ 95% khi lặp lại phép lấy mẫu theo giả định; không có nghĩa xác suất tham số quần thể cố định nằm trong khoảng đã tính là đúng 95% theo diễn giải tần suất.

Nếu dữ liệu lịch sử được chọn theo một kênh bán hàng riêng, nhãn bị ghi thiếu hoặc hành vi khách hàng thay đổi, các giả định trên có thể không đúng. Tăng số mẫu không tự sửa được **thiên lệch có hệ thống**.

### 3.4. Dự đoán ML là kết quả của mô hình học từ dữ liệu

Một mô hình phân loại như hồi quy logistic có thể sử dụng nhiều đặc trưng:

\[
\widehat p_\theta(\mathbf x)
=\sigma(\theta^\mathsf T\mathbf x+b),
\qquad
\sigma(z)=\frac1{1+e^{-z}}.
\]

Ví dụ, mô hình trả \(\widehat p_\theta(\mathbf x_B)=0{,}73\) cho khách B. Đây là **xác suất được mô hình ước lượng**, với các giả định về dữ liệu và cách huấn luyện. Nó không đồng nghĩa “B chắc chắn rời” hay “mô hình có độ chính xác 73%”.

Để xác suất có ý nghĩa thực hành, cần kiểm tra cả **khả năng xếp hạng**, **chất lượng phân loại tại ngưỡng được chọn** và **hiệu chuẩn xác suất** (*calibration*). Ví dụ, trong một nhóm đủ lớn được dự báo khoảng 0,7, tỷ lệ sự kiện thật nên tương ứng gần 70% nếu mô hình được hiệu chuẩn tốt trong bối cảnh đó.

**Phân biệt thêm:** “suy luận thống kê” theo nghĩa chuyên môn thường là ước lượng/kiểm định thuộc tính quần thể từ mẫu; “dự đoán học máy” nhấn mạnh kết quả của một quan sát mới. Hai hoạt động dùng chung dữ liệu và công cụ xác suất nhưng câu hỏi đánh giá có thể khác nhau. Một mô hình dự đoán tốt cũng không tự đưa ra lời giải thích nhân quả.

## 4. Vì sao độ tin cậy thống kê không phải hệ quả logic?

### 4.1. Xác suất cao vẫn cho phép ngoại lệ

Nếu \(P(Y=1\mid X=1)=0{,}99\), vẫn có khả năng \(Y=0\) khi \(X=1\). Một kết luận logic \(X=1\models Y=1\) (diễn đạt nghiêm ngặt phải hiểu kèm một tập tiền đề) đòi hỏi **mọi mô hình thỏa tiền đề** đều cho \(Y=1\). Hai khái niệm không thể thay thế chỉ vì xác suất gần 100%.

Ngay cả khi **100/100 quan sát** đều có kết quả \(Y=1\), dữ liệu hữu hạn đó cũng không chứng minh mệnh đề “mọi phần tử của quần thể hiện tại và tương lai đều có \(Y=1\)”, trừ khi có thêm những tiền đề đủ mạnh về toàn bộ miền đối tượng. Lý do là vẫn có thể tồn tại trường hợp chưa được quan sát.

### 4.2. Quan hệ thống kê không chứng minh quan hệ nhân quả

Tỷ lệ rời dịch vụ cao ở nhóm hoạt động thấp có thể do hoạt động thấp ảnh hưởng đến rời dịch vụ, do một biến khác ảnh hưởng đến cả hai, hoặc vì khách đã quyết định rời nên bắt đầu ít truy cập. Để đánh giá **tác động của việc tăng hoạt động**, cần một mô hình nhân quả hoặc thiết kế thử nghiệm phù hợp; chỉ so \(P(Y\mid X)\) chưa đủ.

Tương tự, một số đặc trưng có thể chỉ được ghi **sau khi sự kiện đã xảy ra**. Nếu dùng “ngày chấm dứt hợp đồng” để dự đoán rời dịch vụ trước đó, mô hình sẽ có điểm đánh giá rất cao nhưng bị **rò rỉ dữ liệu** (*data leakage*). Bằng chứng thống kê từ dữ liệu không có sẵn tại thời điểm dự đoán không thể hỗ trợ một quyết định vận hành đúng thời điểm.

### 4.3. Quy tắc logic có thể chứa thông tin thực nghiệm nhưng phải được phát biểu rõ

Giả sử doanh nghiệp **đặt chính sách**: “nếu mô hình ước lượng rủi ro từ 70% trở lên thì chuyển khách sang hàng đợi xem xét”. Ký hiệu \(R(x)\) là “điểm mô hình của x ≥ 0,70”, \(F(x)\) là “x phải đưa vào hàng đợi”. Chính sách được mô tả:

\[
\forall x\,\bigl(R(x)\rightarrow F(x)\bigr).
\]

Khi biết \(R(B)\), suy ra \(F(B)\) **về mặt logic từ quy tắc vận hành**. Tuy nhiên, không thể từ \(F(B)\) suy ra “B chắc chắn sẽ rời dịch vụ”. Điều hệ thống bảo đảm là **quyết định tuân theo chính sách đã định**, còn tính chính xác của dự báo là vấn đề thực nghiệm.

Sự phân tách này rất hữu ích: quy tắc có thể được kiểm tra bằng bộ suy luận hoặc kiểm thử phần mềm; mô hình được kiểm tra bằng validation/test và theo dõi sau triển khai; chính sách ngưỡng phải được kiểm tra dựa trên chi phí hành động và khả năng xử lý.

## 5. Phản ví dụ logic và phản chứng thống kê khác nhau

Trong logic, để bác bỏ \(\Gamma\models\varphi\), chỉ cần **một mô hình** thỏa \(\Gamma\) nhưng không thỏa \(\varphi\). Ví dụ:

> Tiền đề: “Nếu khách hoạt động thấp thì khách có thể thuộc nhóm rủi ro cao”. Kết luận đề xuất: “Nếu khách thuộc nhóm rủi ro cao thì chắc chắn hoạt động thấp”.

Lấy khách có tần suất hoạt động bình thường nhưng có vấn đề thanh toán khiến rủi ro cao: tiền đề điều kiện có thể vẫn đúng, kết luận đảo chiều sai. Đây là lỗi về **cấu trúc suy luận**, không cần tính p-value để phát hiện.

Trong thống kê, một quan sát \(X=1,Y=0\) **không tự bác bỏ** phát biểu xác suất \(P(Y=1\mid X=1)=0{,}60\); chính phát biểu xác suất cho phép có trường hợp không xảy ra sự kiện. Điều cần kiểm tra là **sự phù hợp giữa phân phối dự đoán và dữ liệu** trên nhiều quan sát, cỡ mẫu và điều kiện thu thập.

| Mệnh đề cần kiểm tra | Kiểm tra phù hợp | Kết quả cần báo |
| --- | --- | --- |
| \(\Gamma\models\varphi\) | Chứng minh hợp lệ hoặc tìm một phản mô hình. | “Có hệ quả logic” / “không có hệ quả” theo tiền đề và ngữ nghĩa đã chọn. |
| “Tỷ lệ lớp dương trong nhóm X cao hơn nhóm khác” | Tính tỷ lệ, độ lệch và độ bất định; xem thiết kế lấy mẫu. | Ước lượng, cỡ mẫu, khoảng tin cậy hoặc phép kiểm định phù hợp. |
| “Mô hình dự đoán khách mới tốt” | Đánh giá trên dữ liệu chưa dùng chọn mô hình; so baseline, sai số, calibration. | Chỉ số, độ dao động, phân khúc khó và điều kiện áp dụng. |
| “Can thiệp làm giảm tỷ lệ rời dịch vụ” | Thử nghiệm can thiệp hoặc phân tích nhân quả có giả định rõ ràng. | Ước lượng tác động, độ bất định và điều kiện nhận dạng. |
| “Một quyết định tuân theo quy tắc chính sách” | Kiểm tra logic của luật cùng dữ kiện đầu vào và các trường hợp biên. | Hành động có phù hợp chính sách tại thời điểm quyết định không. |

## 6. Thực hành Python: một bảng chân trị và một ước lượng

Hai đoạn mã sau dùng **thư viện chuẩn Python**, độc lập với dữ liệu doanh nghiệp. Đoạn đầu minh họa kiểm tra hệ quả logic bằng cách liệt kê mọi gán giá trị của hai mệnh đề; đoạn sau minh họa ước lượng một tỷ lệ từ mẫu và khoảng Wilson. Mã là công cụ học tập: khi số biến logic tăng, liệt kê toàn bộ \(2^n\) cách gán sẽ nhanh chóng trở nên tốn kém; các bài toán lớn có thể dùng SAT solver hoặc bộ suy luận chuyên dụng.

### 6.1. Logic mệnh đề: tìm phản mô hình

```python
from itertools import product


def implies(p, q):
    """P -> Q, tương đương (not P) or Q trong logic cổ điển."""
    return (not p) or q


def entails(premises, conclusion):
    """Kiểm tra mọi gán P,Q: nếu tiền đề đúng thì kết luận đúng."""
    for p, q in product((False, True), repeat=2):
        if all(rule(p, q) for rule in premises):
            if not conclusion(p, q):
                return False, {"P": p, "Q": q}  # Phản mô hình
    return True, None


# Modus Ponens: (P -> Q), P |= Q.
valid, countermodel = entails(
    [lambda p, q: implies(p, q), lambda p, q: p],
    lambda p, q: q
)
print("Modus Ponens:", valid, countermodel)
assert valid and countermodel is None

# Ngụy biện khẳng định hệ quả: (P -> Q), Q |= P ?
valid, countermodel = entails(
    [lambda p, q: implies(p, q), lambda p, q: q],
    lambda p, q: p
)
print("Khẳng định hệ quả:", valid, countermodel)
assert not valid
assert countermodel == {"P": False, "Q": True}
```

**Diễn giải:** kết quả `True` của Modus Ponens khẳng định tính hợp lệ **với ngữ nghĩa hai biến đang xét**. Kết quả `False` của suy luận đảo chiều đi kèm một gán cụ thể làm các tiền đề đúng nhưng kết luận sai. Không đoạn nào sử dụng dữ liệu quá khứ hoặc xác suất.

### 6.2. Thống kê: ước lượng xác suất có điều kiện và sai số mẫu

```python
from math import sqrt


def wilson_interval(successes, total, z=1.96):
    """Khoảng điểm Wilson xấp xỉ 95%, giả định mẫu Bernoulli phù hợp."""
    if total <= 0 or not 0 <= successes <= total:
        raise ValueError("Số quan sát và số thành công không hợp lệ")
    p_hat = successes / total
    z2 = z * z
    denominator = 1 + z2 / total
    center = (p_hat + z2 / (2 * total)) / denominator
    half_width = (
        z * sqrt(p_hat * (1 - p_hat) / total + z2 / (4 * total**2))
        / denominator
    )
    return center - half_width, center + half_width


groups = {
    "Hoạt động thấp": {"churn": 24, "total": 40},
    "Không thấp": {"churn": 32, "total": 160},
}
for name, group in groups.items():
    rate = group["churn"] / group["total"]
    lo, hi = wilson_interval(group["churn"], group["total"])
    print(f"{name}: {rate:.1%}; Wilson ~95%: [{lo:.1%}, {hi:.1%}]")

low_rate = 24 / 40
other_rate = 32 / 160
print("Tỷ số tỷ lệ quan sát:", low_rate / other_rate)  # 3.0
print("P(hoạt động thấp | rời) trong mẫu:", 24 / 56)
```

Khoảng tin cậy chỉ đáng diễn giải dưới các giả định lấy mẫu phù hợp; không được đọc nó như cam kết về từng khách cụ thể. Mã cũng không kiểm định giả thuyết nhân quả, không huấn luyện mô hình và không dùng khoảng tin cậy để khẳng định một luật “hoạt động thấp ⇒ rời dịch vụ”.

## 7. Kết hợp luật suy luận với mô hình học máy

Một hệ thống thực tế có thể cần **cả hai** kiểu kết luận. Ví dụ quy trình chăm sóc khách hàng có quy định:

1. Khách đã yêu cầu không nhận liên hệ quảng bá thì **không được đưa vào danh sách tiếp thị**.
2. Với khách đủ điều kiện liên hệ, mô hình ước lượng xác suất rời dịch vụ trong 30 ngày.
3. Bộ phận vận hành có thể liên hệ tối đa \(K=100\) khách mỗi tuần; ưu tiên các trường hợp có rủi ro ước lượng cao.
4. Kết quả liên hệ và việc khách có rời dịch vụ hay không được theo dõi để đánh giá mô hình và tác động hành động.

Quy trình có thể mô tả:

```text
Dữ kiện nghiệp vụ + quy tắc đủ điều kiện
                   |
        Bộ kiểm tra / suy luận luật
                   |
        Danh sách được phép xem xét
                   |
Dữ liệu đã có trước thời điểm dự đoán
                   |
         Mô hình ước lượng rủi ro
                   |
         Xếp hạng, chọn tối đa K
                   |
   Áp dụng chính sách và kiểm soát vận hành
                   |
  Ghi kết quả thực tế -> đánh giá định kỳ
```

Điểm ranh giới:

- **Luật** quyết định ai có thể/không thể được liên hệ theo chính sách đã ban hành, với điều kiện dữ kiện đủ và đúng.
- **Mô hình** gợi ý trường hợp nào có nguy cơ cao, nhưng không khẳng định tương lai chắc chắn.
- **Chính sách lựa chọn top K** là phép ra quyết định theo ngân sách và mục tiêu; không biến điểm mô hình thành sự thật.
- **Đánh giá sau triển khai** phân biệt chất lượng dự đoán (đo đúng ai sẽ rời) với tác động của liên hệ (liên hệ có giúp giữ khách không).

Khi hệ thống sử dụng kết quả học máy như một sự kiện trong tập luật, nên biểu diễn rõ: \(\operatorname{RiskScore}(B,0{,}73)\) và \(\operatorname{SelectedForReview}(B)\), thay vì ghi \(\operatorname{WillChurn}(B)\) như sự thật. Cách đặt tên dữ kiện là một biện pháp kỹ thuật đơn giản giúp tránh suy luận vượt quá điều mà mô hình thực sự cung cấp.

## 8. Các tình huống dễ nhầm trong dự án AI/ML

### 8.1. Dùng tần suất để khẳng định quy tắc phổ quát

“Trong 5.000 giao dịch quan sát, mọi giao dịch có đặc trưng A đều hợp lệ, nên **tất cả giao dịch tương lai có A chắc chắn hợp lệ**.” Đây là bước nhảy từ hữu hạn quan sát sang một mệnh đề bao quát tương lai. Muốn dùng làm luật cứng, phải có căn cứ độc lập (định nghĩa, điều khoản quy định hoặc bảo đảm hệ thống), và vẫn phải kiểm tra các điều kiện áp dụng.

### 8.2. Nhầm xác suất dự đoán với độ chính xác mô hình

“Mô hình báo khách C có 80% khả năng rời, vậy mô hình đúng 80%.” Không đúng. **0,80** là điểm xác suất trên **một trường hợp**. Accuracy là tỷ lệ dự đoán nhãn đúng trên **một tập có nhãn**, tại ngưỡng dự đoán đã chọn. Còn calibration kiểm tra liệu nhiều dự đoán quanh 0,8 có đi cùng tỷ lệ sự kiện tương tự 80% hay không.

### 8.3. Nhầm chiều của điều kiện

“Phần lớn khách rời dịch vụ đã từng giảm hoạt động, nên đa số khách giảm hoạt động sẽ rời.” Phải xét hai mẫu số khác nhau: \(P(\text{giảm hoạt động}\mid\text{rời})\) và \(P(\text{rời}\mid\text{giảm hoạt động})\). Quy tắc Bayes cho thấy xác suất đảo điều kiện còn phụ thuộc **tỷ lệ nền**:

\[
P(Y\mid X)
=\frac{P(X\mid Y)P(Y)}{P(X)}
\quad\text{khi }P(X)>0.
\]

Từ bảng 200 khách, \(P(\text{rời}\mid\text{hoạt động thấp})=60\%\), nhưng \(P(\text{hoạt động thấp}\mid\text{rời})\approx42{,}9\%\).

### 8.4. Nhầm “không chứng minh được” với “đã chứng minh sai”

Trong một cơ sở tri thức chưa đầy đủ, việc không suy ra được \(\operatorname{Eligible}(B)\) không tự chứng minh \(\neg\operatorname{Eligible}(B)\). Có thể đang **thiếu dữ kiện**. Tương tự, một mô hình có bằng chứng thống kê chưa đủ mạnh trên nhóm ít mẫu không có nghĩa tác động thật bằng 0. Cần phân biệt thiếu bằng chứng với bằng chứng về điều ngược lại.

### 8.5. Nhầm suy luận hợp lệ với tiền đề chính xác

Nếu hệ thống ghi sai “khách D chưa thanh toán” hoặc quy tắc được nhập sai thời điểm hiệu lực, bộ suy luận có thể đưa ra kết luận hợp lệ **từ các tiền đề sai**. Kiểm tra logic chỉ chứng minh mối quan hệ giữa tiền đề và kết luận; độ tin cậy của nguồn dữ liệu và phiên bản chính sách là tầng kiểm chứng khác.

### 8.6. Nhầm liên hệ thống kê với tác động của hành động

Mô hình dự đoán khách có thể rời dịch vụ không trả lời trực tiếp “nếu tặng ưu đãi, khách có ở lại không?”. Đây là câu hỏi **nhân quả/can thiệp**. Để trả lời cần dữ liệu và thiết kế phù hợp, có thể là thử nghiệm ngẫu nhiên hoặc cách ước lượng hiệu quả can thiệp với giả định rõ ràng.

## 9. Quy trình chọn phương pháp đúng cho một yêu cầu

Trước khi xây dựng thành phần AI, hãy hỏi theo thứ tự:

| Câu hỏi | Nếu câu trả lời là... | Hướng xử lý |
| --- | --- | --- |
| Có một luật, định nghĩa hoặc ràng buộc **bắt buộc tuân theo** không? | Có, được phát biểu đủ rõ và có dữ kiện cần thiết. | Biểu diễn quy tắc; kiểm tra tính nhất quán, ngoại lệ và hệ quả logic. |
| Kết quả có phụ thuộc khuynh hướng **không chắc chắn** của khách/sự kiện tương lai? | Có, và có dữ liệu liên quan. | Xác định nhãn, thời điểm dự đoán, tập huấn luyện/validation/test và baseline thống kê. |
| Câu hỏi yêu cầu **giải thích tác động** của một hành động? | Có. | Xem xét thiết kế thử nghiệm hoặc phân tích nhân quả; dự đoán đơn thuần chưa đủ. |
| Cần thực hiện hành động theo **ngưỡng, ngân sách hoặc ưu tiên**? | Có. | Định nghĩa chính sách quyết định riêng; đo chi phí sai lầm và năng lực xử lý. |
| Kết luận có thể kiểm tra được trên dữ liệu/chứng cứ mới không? | Có. | Tách kiểm tra tính đúng của luật, chất lượng dự đoán và tác động vận hành. |

Với phần học máy, quy trình nên đi qua chuẩn bị dữ liệu và xây dựng đặc trưng **chỉ từ thông tin có sẵn tại thời điểm quyết định**, huấn luyện các mô hình cổ điển làm mốc, so sánh bằng thước đo phù hợp, phân tích sai số theo nhóm/thời gian và theo dõi khả năng khái quát hóa. Với phần luật, cần kiểm tra tính nhất quán, hiệu lực chính sách và trường hợp thiếu dữ kiện. Hai quy trình kiểm chứng **bổ sung cho nhau**.

## 10. Bài tập tự luyện

**Bài 1 — Hệ quả logic.** Cho tiền đề \(P\rightarrow Q\), \(P\). Kết luận \(Q\) có là hệ quả logic không? Nếu đổi tiền đề thứ hai thành \(Q\) rồi kết luận \(P\), hãy cho một phản mô hình.

**Bài 2 — Luật và thế giới thực.** Hệ thống có \(\forall x(\operatorname{Overdue}(x)\rightarrow\operatorname{MustFlag}(x))\) và \(\operatorname{Overdue}(A)\). Có suy ra \(\operatorname{MustFlag}(A)\) không? Có suy ra \(\operatorname{Flagged}(A)\) (thao tác đã thực hiện) không nếu chưa có quy tắc/dữ kiện khác?

**Bài 3 — Tính xác suất có điều kiện.** Từ bảng 200 khách ở phần 3, tính: (a) tỷ lệ rời dịch vụ toàn mẫu; (b) tỷ lệ rời trong nhóm hoạt động thấp; (c) tỷ lệ hoạt động thấp trong nhóm đã rời. Vì sao (b) và (c) không bằng nhau?

**Bài 4 — Bằng chứng thống kê và luật phổ quát.** Có 500 khách từng có 3 lượt truy cập/tuần, trong đó 450 khách rời dịch vụ. Có thể kết luận “hễ đúng 3 lượt truy cập thì chắc chắn rời” không? Viết một kết luận phù hợp hơn.

**Bài 5 — Dự đoán so với quyết định.** Mô hình dự đoán \(p_B=0{,}78\). Quy tắc vận hành: nếu \(p\ge0{,}75\) thì đưa vào danh sách xem xét. Hãy nêu điều gì suy ra về mặt logic từ điểm số và quy tắc; điều gì **không** suy ra về thực tế tương lai của B.

**Bài 6 — Chất lượng mô hình.** Mô hình A cho xác suất rời rất cao trên train, nhưng giảm nhiều khi kiểm tra tháng tiếp theo. Hãy nêu ít nhất ba nguyên nhân cần kiểm tra và vì sao không nên đơn giản đổi kết quả dự đoán thành một luật chắc chắn.

**Bài 7 — Bài toán nào cần phương pháp nào?** Phân loại từng yêu cầu sau thành: suy luận theo quy tắc, dự đoán thống kê, đánh giá nhân quả, hoặc tổ hợp: (a) “giao dịch vượt hạn mức theo quy định hiện hành phải yêu cầu phê duyệt”; (b) “giao dịch này có nguy cơ bị hoàn trả không?”; (c) “gửi thông báo nhắc thanh toán có làm giảm số khoản quá hạn không?”; (d) “chỉ gửi thông báo tới khách đủ điều kiện, rồi ưu tiên 100 khách có rủi ro cao nhất”.

### Đáp án để tự đối chiếu

1. Có, theo Modus Ponens. Với \(\{P\rightarrow Q,Q\}\), chọn \(P=\text{Sai}\), \(Q=\text{Đúng}\); các tiền đề đúng nhưng kết luận \(P\) sai, nên không có hệ quả logic.
2. Có \(\operatorname{MustFlag}(A)\) theo luật đã cho. Không suy ra \(\operatorname{Flagged}(A)\) vì “phải làm” khác “đã làm”.
3. (a) \(56/200=28\%\); (b) \(24/40=60\%\); (c) \(24/56\approx42{,}9\%\). (b) chia cho số khách hoạt động thấp, còn (c) chia cho số khách rời dịch vụ.
4. Không. Ngay trong mẫu có 50 khách không rời dịch vụ; và mẫu quan sát cũng chưa bảo đảm phân phối tương lai. Kết luận đúng phạm vi: “Trong 500 khách lịch sử có đúng mức hoạt động này, tỷ lệ rời dịch vụ là \(450/500=90\%\)”, kèm điều kiện thu thập dữ liệu.
5. Khi điểm \(0{,}78\) được coi là đầu vào đúng và quy tắc có hiệu lực, B **phải được đưa vào danh sách xem xét**. Không thể kết luận B chắc chắn rời, hay thông báo sẽ chắc chắn giữ được B.
6. Cần kiểm tra overfitting, dữ liệu rò rỉ thời điểm, sự thay đổi phân phối, cách lấy mẫu, lỗi nhãn và khác biệt giữa giai đoạn train/test. Dự đoán là ước lượng trên dữ liệu, không phải quy tắc đúng trong mọi trường hợp.
7. (a) suy luận theo quy tắc; (b) dự đoán thống kê; (c) đánh giá nhân quả; (d) tổ hợp quy tắc đủ điều kiện, xếp hạng theo mô hình và quyết định trong ngân sách.

## Ghi nhớ

- **\(\Gamma\models\varphi\)** nghĩa là kết luận đúng trong **mọi mô hình thỏa tiền đề**. Một phản mô hình đủ bác bỏ quan hệ hệ quả logic.
- **Thống kê ước lượng khuynh hướng** từ mẫu dưới những giả định nhất định; tỷ lệ cao, điểm dự đoán cao hoặc rất nhiều quan sát giống nhau đều không tự tạo thành luật phổ quát.
- **Phân biệt chiều điều kiện** \(P(Y\mid X)\) và \(P(X\mid Y)\); phân biệt tương quan, dự đoán và quan hệ nhân quả.
- **Phân biệt quy tắc, dự đoán và hành động**: một quyết định có thể tuân luật logic dù đầu vào là xác suất không chắc chắn; tính đúng của hành động ngoài đời còn cần đánh giá riêng.
- Với AI/ML thực tế, hãy kiểm tra **tính nhất quán của tri thức**, **chất lượng và thời điểm của dữ liệu**, **sai số và khả năng khái quát hóa của mô hình**, cùng **tác động của quyết định sau triển khai**.
