# DAG để mô tả giả định và lựa chọn biến điều chỉnh

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **mối liên hệ quan sát được** với **tác động nhân quả**, phát biểu câu hỏi theo **treatment, outcome, quần thể đích và estimand**.
2. Đọc và tự vẽ một **đồ thị có hướng không chu trình (Directed Acyclic Graph — DAG)**, nêu rõ ý nghĩa của nút, mũi tên, đường đi và thứ tự thời gian.
3. Phân biệt ba cấu trúc nền tảng: **confounder (nguyên nhân chung)**, **mediator (biến trung gian)** và **collider (biến hội tụ)**.
4. Dùng trực giác **đường backdoor** và **d-separation** để chọn tập biến điều chỉnh phù hợp cho **tổng tác động (total effect)**, tránh điều chỉnh nhầm biến sau treatment hoặc collider.
5. Giải thích vì sao **biến gây nhiễu không đo được**, **selection bias**, **positivity** và **consistency** có thể khiến một ước lượng đã điều chỉnh vẫn không được diễn giải nhân quả.
6. Làm ví dụ dữ liệu giả định có **đảo chiều khi gộp nhóm (Simpson's paradox)**, đối soát tỷ lệ gộp, tỷ lệ theo tầng, **standardization** và **inverse probability weighting (IPW)**.
7. Dùng **Python/pandas** và **R** để thực hiện phép tính điều chỉnh minh họa, rồi báo cáo kết luận **có điều kiện trên giả định**, không thổi phồng thành chứng cứ thử nghiệm ngẫu nhiên.

Trong module **DATA_ANALYTICS**, người phân tích chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Chương **Cơ sở suy luận nhân quả** bổ sung câu hỏi đặc biệt quan trọng: **Nếu chủ động thay đổi một hành động, kết quả sẽ thay đổi ra sao?** DAG giúp nói rõ những giả định cần có để trả lời câu hỏi ấy và lựa chọn các biến điều chỉnh trước khi nhìn vào p-value.

**Thông điệp chính:** DAG là bản đồ của **giả định nhân quả**, không phải chứng nhận tự động về nhân quả. Một đường liên hệ thống kê có thể xuất hiện do nguyên nhân chung, chọn mẫu, điều chỉnh sai biến hoặc tác động thật. Mô hình hồi quy tinh vi không thể tự sửa một DAG bỏ sót nguyên nhân quan trọng.

## 1. Từ tương quan đến câu hỏi nhân quả

Giả sử nhóm sản phẩm hỏi:

> “Gửi thông báo ưu đãi có **làm tăng** xác suất người dùng đặt hàng trong 7 ngày không?”

Khác với câu hỏi mô tả:

> “Người đã nhận thông báo có tỷ lệ đặt hàng cao hơn người không nhận không?”

Hai câu này khác nhau. Câu thứ hai là **association**: so sánh những người thực tế thuộc hai nhóm. Câu thứ nhất là **causal effect**: so sánh kết quả nếu cùng một quần thể được **can thiệp** để nhận thông báo hoặc không nhận thông báo, theo điều kiện triển khai đã định.

### 1.1. Xác định biến và grain trước khi vẽ DAG

| Ký hiệu | Biến trong bài | Ý nghĩa và thời điểm |
| --- | --- | --- |
| **C** | segment | **Khách mới** hoặc **khách quay lại** được xác định **trước** khi gửi thông báo. |
| **A** | treated | Có nhận thông báo ưu đãi (1) hoặc không (0) tại thời điểm đủ điều kiện. |
| **Y** | converted | Có ít nhất một đơn hoàn tất trong **7 ngày sau thời điểm phân nhóm** (1/0). |
| **M** | opened_message | Có mở thông báo sau khi nhận, là hành vi **sau treatment**. |
| **U** | intent | Ý định mua không đo được đầy đủ trước treatment; có thể ảnh hưởng việc nhận thông báo và Y. |
| **S** | surveyed | Có tham gia khảo sát hậu kỳ; có thể phụ thuộc vào việc nhận thông báo và kết quả mua. |

**Grain:** một người dùng đủ điều kiện được phân vào một trạng thái A trong kỳ; **một người chỉ được đếm một lần**. Nếu cùng người có nhiều phiên hoặc nhiều thông báo, cần thiết kế lại biến treatment và đơn vị phân tích, không được nhân dòng rồi gọi các phiên là các đơn vị độc lập.

**Quần thể đích:** người dùng đủ điều kiện tại thời điểm có thể gửi thông báo, không chỉ những người đã mở thông báo hay chỉ những người trả lời khảo sát. Cửa sổ 7 ngày phải **đã hoàn tất**; người mới được gửi hôm qua chưa phải thất bại cuối cùng.

### 1.2. Kết quả tiềm năng và estimand

Theo ký hiệu potential outcomes:

- \(Y_i(1)\): kết quả của người dùng i **nếu** được gửi thông báo theo quy tắc can thiệp.
- \(Y_i(0)\): kết quả của người dùng i **nếu** không được gửi thông báo.
- Với outcome nhị phân, mỗi \(Y_i(a)\) thuộc \(\{0,1\}\).

**Tổng tác động trung bình trên quần thể đích (ATE):**

\[
\boxed{
\mathrm{ATE}=E[Y(1)-Y(0)]
=E[Y(1)]-E[Y(0)].
}
\]

Với tỷ lệ đặt hàng, ATE có đơn vị **điểm xác suất / điểm phần trăm**. Ví dụ ATE = 0,10 nghĩa là **tăng 10 điểm phần trăm về xác suất đặt hàng trung bình của quần thể đích**, không phải “tăng tương đối 10%”.

Một người dùng thực tế chỉ nhận **một** trong hai trạng thái, nên ta thường không thể quan sát đồng thời \(Y_i(1)\) và \(Y_i(0)\). Đây là bài toán **phản thực (counterfactual)**. DAG và giả định nhận diện giúp liên hệ dữ liệu quan sát với đại lượng cần ước lượng.

**Các estimand khác** như ATT (tác động trung bình trên nhóm thực nhận thông báo), ATC hoặc tác động có điều kiện trong một phân khúc **không tự trùng ATE**. Phải chọn estimand theo quyết định cần hỗ trợ.

## 2. DAG là gì?

**Directed Acyclic Graph (DAG)** gồm:

- **Nút (nodes):** các biến hoặc cấu trúc được giả định là có vai trò nhân quả.
- **Mũi tên có hướng \(X\rightarrow Y\):** giả định X là một **nguyên nhân trực tiếp** của Y trong phạm vi các biến hiện được đưa vào đồ thị; không có nghĩa X quyết định Y hoàn toàn.
- **Không có chu trình có hướng:** không thể đi theo các mũi tên rồi trở lại chính nút xuất phát.
- **Đường đi (path):** chuỗi các cạnh kết nối hai nút, có thể xét **không theo hướng** khi phân tích backdoor.
- **Nút tổ tiên/hậu duệ:** nếu có đường các mũi tên có hướng từ X đến Y thì X là tổ tiên, Y là hậu duệ của X.

DAG có thể được vẽ theo dòng thời gian từ trái sang phải, nhưng **vị trí trên hình không quyết định nhân quả**; **hướng mũi tên mới là quy ước cần kiểm tra**.

### 2.1. DAG đơn giản cho thông báo và đặt hàng

~~~mermaid
flowchart LR
    C["C: Nhóm khách trước gửi"] --> A["A: Nhận thông báo"]
    C --> Y["Y: Đặt hàng trong 7 ngày"]
    A --> Y
~~~

Đồ thị giả định ba quan hệ:

1. Nhóm khách **C ảnh hưởng khả năng được gửi A**, ví dụ đội tăng trưởng ưu tiên gửi thông báo tới khách mới.
2. C cũng **ảnh hưởng khả năng đặt hàng Y**, ví dụ khách quay lại có kinh nghiệm sử dụng nên tỷ lệ mua nền cao hơn.
3. Thông báo **A có thể ảnh hưởng Y**; chính mũi tên này là tác động mà nhóm muốn tìm hiểu.

**Không diễn giải:** vì vẽ mũi tên A → Y nên tác động đã được chứng minh. Mũi tên này là **giả thuyết cơ chế**, và dữ liệu/thiết kế cần hỗ trợ việc ước lượng.

### 2.2. DAG khác sơ đồ tương quan và sơ đồ quy trình

| Loại hình | Đường nối biểu thị | Có trả lời chọn biến điều chỉnh nhân quả không? |
| --- | --- | --- |
| **DAG nhân quả** | Giả định về quan hệ **nguyên nhân trực tiếp** giữa những biến được mô tả. | Có thể giúp phân tích backdoor, collider, nhận diện — **nếu giả định có cơ sở**. |
| **Biểu đồ tương quan** | Hai biến có mức liên hệ thống kê, có thể không biết hướng. | Không tự xác định confounder/collider. |
| **Sơ đồ quy trình nghiệp vụ** | Thứ tự xử lý hoặc luồng quyết định phần mềm. | Chưa chắc tương ứng quan hệ nhân quả và đường backdoor. |
| **Biểu đồ hồi quy/cây dự báo** | Mức liên hệ hoặc khả năng dự đoán. | Chọn biến cải thiện dự báo không đồng nghĩa chọn đúng biến để ước lượng tác động. |

Nếu một mũi tên chưa được biết chắc, hãy ghi **giả thuyết thay thế** và đánh giá mức nhạy của kết luận. Không tự dùng dấu tương quan để định hướng mũi tên.

### 2.3. DAG là mô hình đơn giản hóa của thực tại

Một DAG ở cấp phân tích có thể bỏ những chi tiết không liên quan mục tiêu, nhưng bỏ một **nguyên nhân chung quan trọng** có thể khiến tập điều chỉnh bị sai. Đồ thị cũng chỉ mã hóa **sự tồn tại/hướng của đường nhân quả**, không mã hóa trực tiếp **độ mạnh**, dấu của tác động hay tính tuyến tính.

Nếu có vòng phản hồi qua thời gian (ví dụ mua hàng hôm nay làm tăng xác suất được nhắm lại ngày mai), có thể xây DAG với các biến **được đánh chỉ số thời gian** như \(A_t\), \(Y_t\), \(A_{t+1}\); không vẽ một chu trình A → Y → A trong cùng DAG không có thời gian rồi dùng tiêu chuẩn backdoor đơn giản cho mọi kỳ.

## 3. Ba cấu trúc cần nhận diện: confounder, mediator, collider

### 3.1. Confounder: nguyên nhân chung của A và Y

~~~mermaid
flowchart LR
    C["C: Nhóm khách"] --> A["A: Nhận thông báo"]
    C --> Y["Y: Đặt hàng"]
    A --> Y
~~~

Đường:

\[
A\leftarrow C\rightarrow Y
\]

được gọi là **đường backdoor** giữa A và Y vì đường bắt đầu bằng mũi tên **đi vào A**. Nó tạo liên hệ giữa A và Y **không nhất thiết đi qua tác động A → Y**.

**C là confounder** trong đồ thị này vì là nguyên nhân chung của cả A và Y. Nếu C được đo trước treatment và không có đường gây nhiễu khác chưa xử lý, **điều chỉnh C** có thể đóng đường backdoor:

\[
A\leftarrow\boxed{C}\rightarrow Y.
\]

Điều chỉnh có thể là **phân tầng**, **standardization**, mô hình outcome điều kiện theo C hoặc **IPW** phù hợp với giả định nhận diện.

### 3.2. Mediator: một phần cơ chế từ A sang Y

~~~mermaid
flowchart LR
    A["A: Gửi thông báo"] --> M["M: Mở thông báo"]
    M --> Y["Y: Đặt hàng"]
    A --> Y
~~~

Đường:

\[
A\rightarrow M\rightarrow Y
\]

là đường **có hướng từ A đến Y**, mô tả một phần **tác động gián tiếp qua M**.

Nếu câu hỏi là **tổng tác động của gửi thông báo**, việc điều chỉnh M có thể **chặn một phần tác động thật** và đổi mục tiêu đo. M cũng xảy ra sau khi A; trong ví dụ thực tế, người không nhận thông báo còn có thể không có trạng thái “mở thông báo” có nghĩa tương đương — vấn đề **measurement/positivity** cho phân tích điều kiện trên M.

Nếu muốn ước lượng **tác động trực tiếp không qua M**, cần định nghĩa **direct effect** (controlled hoặc natural), xét điều kiện nhận diện riêng và các biến gây nhiễu của quan hệ mediator–outcome. **Không đơn giản đưa M vào hồi quy rồi gọi hệ số A là direct causal effect trong mọi trường hợp.**

### 3.3. Collider: hai mũi tên hội tụ vào cùng biến

~~~mermaid
flowchart LR
    A["A: Nhận thông báo"] --> S["S: Tham gia khảo sát"]
    Y["Y: Đặt hàng"] --> S
~~~

Đường:

\[
A\rightarrow S\leftarrow Y
\]

có **collider S**. Theo quy tắc d-separation, khi **không điều kiện hóa trên S hoặc hậu duệ của S**, đường này **bị chặn**; điều kiện hóa trên S có thể **mở** đường và tạo liên hệ thống kê giữa A và Y dù trước đó không có.

Ví dụ: người đã nhận thông báo có thể được nhắc làm khảo sát nhiều hơn, và người vừa mua hàng cũng có thể chủ động phản hồi nhiều hơn. Nếu ta chỉ phân tích **những người trả lời khảo sát**, ta đã vô tình điều chỉnh/giới hạn dữ liệu theo **S=1**, từ đó có thể tạo **selection bias**.

**Quy tắc vàng:** “Biến có dự đoán Y tốt” không đồng nghĩa “biến nên điều chỉnh”. Collider có thể vừa là biến dự báo mạnh vừa là **biến không nên đưa vào mô hình nhận diện** nếu điều chỉnh nó mở đường phi nhân quả.

### 3.4. Ba mẫu hình đặt cạnh nhau

| Cấu trúc | Đường đi | Vai trò của biến giữa | Điều chỉnh biến giữa đối với **total effect** |
| --- | --- | --- | --- |
| **Fork / common cause** | \(A\leftarrow C\rightarrow Y\) | **Confounder** | Thường cần chặn đường này bằng **C hoặc tập phù hợp**. |
| **Chain / mediation** | \(A\rightarrow M\rightarrow Y\) | **Mediator** | Không điều chỉnh M khi muốn giữ **toàn bộ tác động qua M**. |
| **Collider / V-structure** | \(A\rightarrow S\leftarrow Y\) | **Collider** | Không điều chỉnh/không chọn mẫu theo S nếu việc đó mở đường sai lệch. |

Đây là các **mẫu hình đơn giản**. Trong DAG lớn, một biến có thể nằm trên **nhiều đường** với vai trò khác nhau; phải kiểm tra **toàn bộ đường backdoor** và tiêu chuẩn điều chỉnh, không chỉ gắn nhãn biến một lần rồi quyết định.

## 4. Backdoor path và d-separation

### 4.1. Backdoor path là gì?

Một đường giữa A và Y là **backdoor path** nếu cạnh đầu tiên **đi vào A**. Ví dụ:

\[
A\leftarrow C\rightarrow Y.
\]

Đường ấy có thể tạo **mối liên hệ không phản ánh tác động do can thiệp A**, nên cần chặn nếu mục tiêu là **tổng tác động** của A lên Y.

Một đường có hướng:

\[
A\rightarrow M\rightarrow Y
\]

**không** phải backdoor; đây là một phần **đường nhân quả** cần giữ khi ước lượng total effect.

### 4.2. Quy tắc chặn và mở đường — trực giác

Khi xét một đường đi:

1. **Nút không phải collider** trên đường (chain hoặc fork): nếu **điều kiện hóa** trên nút đó, đường bị chặn.
2. **Collider** có hai mũi tên hướng **vào nó**: khi không điều kiện hóa trên collider **và hậu duệ** của nó, đường bị chặn.
3. **Điều kiện hóa trên collider hoặc hậu duệ collider** có thể **mở** đường đã bị chặn.
4. Một đường được xem là **mở** nếu không có điểm chặn theo những quy tắc trên; hai biến **d-separated** bởi tập Z khi **mọi đường** giữa chúng đều bị chặn khi điều kiện trên Z.

**Không được nhầm “có đường đi trên hình” với “đường đang mở”**: một collider chưa được điều chỉnh có thể chặn cả một đường nối. Ngược lại, thêm một biến điều chỉnh mới đôi khi **mở** đường và gây bias.

### 4.3. Tiêu chuẩn backdoor đơn giản cho total effect

Với đồ thị không có vòng lặp và treatment A đơn giản, một tập biến \(Z\) là tập điều chỉnh hợp lệ theo **backdoor criterion cổ điển** nếu:

- **Không chứa hậu duệ của A**; và
- **Chặn mọi đường từ A đến Y bắt đầu bằng mũi tên đi vào A**.

Trong DAG \(C\rightarrow A,\ C\rightarrow Y,\ A\rightarrow Y\), tập:

\[
\boxed{Z=\{C\}}
\]

chặn đường \(A\leftarrow C\rightarrow Y\), không chứa hậu duệ của A, và là tập điều chỉnh tối thiểu trong ví dụ.

**Lưu ý chuyên môn:** Đây là **điều kiện đủ dễ dùng**, không phải mô tả đầy đủ mọi tiêu chuẩn điều chỉnh có thể tồn tại trong mọi DAG. Có các tập hợp hợp lệ theo **generalized adjustment criterion** rộng hơn, nhưng phải xác định đúng estimand, đồ thị và điều kiện nhận diện. Trong bài cơ bản này, ta chọn cách thận trọng: điều chỉnh **nguyên nhân chung trước treatment** nếu chúng đóng backdoor, tránh tự điều chỉnh hậu duệ của treatment hoặc collider.

### 4.4. Không phải biến liên quan Y nào cũng cần điều chỉnh

Xét biến **P: tình trạng kết nối Internet trước treatment**, chỉ tác động trực tiếp tới Y trong mô hình đang xét:

~~~mermaid
flowchart LR
    C["C: Nhóm khách"] --> A["A: Thông báo"]
    C --> Y["Y: Đặt hàng"]
    P["P: Kết nối mạng trước gửi"] --> Y
    A --> Y
~~~

**P không phải nguyên nhân của A** trong DAG này, nên không tạo thêm backdoor. Tập tối thiểu vẫn có thể là **{C}**. Điều chỉnh P đôi khi **tăng độ chính xác (precision)** của ước lượng outcome nếu P có quan hệ mạnh với Y và được đo tốt, nhưng **không cần chỉ để chặn backdoor**.

Thêm biến một cách máy móc có thể làm mô hình khó kiểm toán, giảm positivity trong từng tổ hợp tầng hoặc tăng phương sai/overfitting với mẫu nhỏ.

## 5. Ví dụ số: đảo chiều khi gộp nhóm

### 5.1. Bảng dữ liệu giả định

Giả sử chương trình gửi thông báo **ưu tiên khách mới**. Khách quay lại vốn có tỷ lệ đặt hàng nền cao hơn. Dữ liệu **quan sát** trong kỳ:

| Segment C trước treatment | A: nhận thông báo? | Người dùng n | Đặt hàng x | Tỷ lệ x/n |
| --- | --- | ---: | ---: | ---: |
| **Khách quay lại** | Có (A=1) | **20** | **12** | **60%** |
| **Khách quay lại** | Không (A=0) | **80** | **40** | **50%** |
| **Khách mới** | Có (A=1) | **80** | **16** | **20%** |
| **Khách mới** | Không (A=0) | **20** | **2** | **10%** |
| **Tổng** | | **200** | **70** | **35%** |

Đây là **bốn ô giả định để diễn giải DAG**. Mỗi hàng n là số **người dùng khác nhau**, không phải bốn dòng cá thể. Tổng theo nhóm khách:

- Khách quay lại: 20 + 80 = **100 người**.
- Khách mới: 80 + 20 = **100 người**.
- Tổng nhận thông báo: 20 + 80 = **100 người**.
- Tổng không nhận: 80 + 20 = **100 người**.
- Tổng người đặt hàng: 12 + 40 + 16 + 2 = **70 người**.

**Tỷ lệ nhận treatment theo segment** khác nhau:

\[
P(A=1\mid C=\text{quay lại})=\frac{20}{100}=20\%.
\]

\[
P(A=1\mid C=\text{mới})=\frac{80}{100}=80\%.
\]

Vì **C quyết định khả năng nhận A và liên quan Y**, gộp dữ liệu có thể gây hiểu lầm.

### 5.2. So sánh thô — không điều chỉnh

Nhóm **nhận thông báo**:

\[
P(Y=1\mid A=1)=\frac{12+16}{20+80}
=\frac{28}{100}=\boxed{28\%}.
\]

Nhóm **không nhận**:

\[
P(Y=1\mid A=0)=\frac{40+2}{80+20}
=\frac{42}{100}=\boxed{42\%}.
\]

**Chênh lệch quan sát gộp**:

\[
\boxed{
28\%-42\%=-14\ \text{điểm phần trăm}.
}
\]

Nếu chỉ xem bảng gộp, có người sẽ phát biểu “thông báo làm giảm tỷ lệ đặt hàng 14 điểm phần trăm”. **Đây là kết luận nhân quả không có cơ sở**: hai nhóm A khác thành phần khách.

### 5.3. So sánh trong từng tầng C

**Khách quay lại:**

\[
P(Y=1\mid A=1,C=\text{quay lại})=12/20=60\%.
\]

\[
P(Y=1\mid A=0,C=\text{quay lại})=40/80=50\%.
\]

Chênh lệch **trong tầng**:

\[
60\%-50\%=+10\ \text{điểm phần trăm}.
\]

**Khách mới:**

\[
P(Y=1\mid A=1,C=\text{mới})=16/80=20\%.
\]

\[
P(Y=1\mid A=0,C=\text{mới})=2/20=10\%.
\]

Chênh lệch **trong tầng**:

\[
20\%-10\%=+10\ \text{điểm phần trăm}.
\]

Trong **cả hai tầng**, tỷ lệ nhận A **cao hơn** tỷ lệ không nhận A 10 điểm phần trăm, ngược dấu với chênh lệch gộp **−14 điểm phần trăm**. Đây là một minh họa của **Simpson's paradox / đảo chiều khi gộp nhóm**, do phân bố C giữa các mức A khác nhau.

**Quan trọng:** Đảo chiều này chỉ cho thấy **association thay đổi khi điều chỉnh C**; nó **không tự chứng minh +10 điểm phần trăm là tác động nhân quả**. Ta phải xét điều kiện nhận diện ở mục 6.

### 5.4. Standardization về cùng cơ cấu nhóm khách

Quần thể đích trong ví dụ là **200 người đủ điều kiện**, trong đó:

\[
P(C=\text{quay lại})=\frac{100}{200}=0{,}5;
\qquad
P(C=\text{mới})=0{,}5.
\]

Nếu giả định **consistency**, **conditional exchangeability** và **positivity** đúng, ta có công thức nhận diện **g-formula**:

\[
\boxed{
E[Y(a)]
=\sum_c E[Y\mid A=a,C=c]P(C=c).
}
\]

Với A=1:

\[
\begin{aligned}
E[Y(1)]
&=0{,}5\times0{,}60+0{,}5\times0{,}20\\
&=\boxed{0{,}40=40\%}.
\end{aligned}
\]

Với A=0:

\[
\begin{aligned}
E[Y(0)]
&=0{,}5\times0{,}50+0{,}5\times0{,}10\\
&=\boxed{0{,}30=30\%}.
\end{aligned}
\]

**Chênh lệch đã chuẩn hóa**:

\[
\boxed{
0{,}40-0{,}30=0{,}10
=+10\ \text{điểm phần trăm}.
}
\]

Sự khác biệt **−14 điểm phần trăm thô** và **+10 điểm phần trăm chuẩn hóa** không phải lỗi tính toán. Hai phép tính **dùng hai cách cân trọng số nhóm C khác nhau**. Khi dùng cùng cơ cấu quần thể đích, so sánh được đặt trên **mẫu số tương đương về C**.

### 5.5. Tại sao đây chưa là bằng chứng nhân quả?

Dữ liệu có thể vẫn còn:

- **U: ý định mua** không đo được, vừa ảnh hưởng việc có nhận thông báo (do hệ thống nhắm người có intent cao/thấp) vừa ảnh hưởng Y.
- **G: chiến dịch/khu vực**, cùng ảnh hưởng lịch gửi và khả năng mua.
- **L: mức độ sử dụng app trước thông báo**, có thể là nguyên nhân chung khác.
- **Selection:** chỉ tính người được ghi nhận đúng bởi tracking; độ đầy đủ nhãn khác theo nhóm.

Nếu tồn tại đường:

\[
A\leftarrow U\rightarrow Y
\]

và **U không được đo/không bị chặn**, điều chỉnh C **không đủ** để nhận diện total effect. +10 điểm phần trăm lúc ấy nên được báo là **chênh lệch đã điều chỉnh theo C dưới giả định**, không khẳng định tác động thật.

## 6. Điều kiện để g-formula có diễn giải nhân quả

### 6.1. Conditional exchangeability — không còn gây nhiễu sau điều chỉnh

Với hai trạng thái A:

\[
\boxed{
(Y(1),Y(0))\perp A\mid C.
}
\]

Diễn giải: **sau khi biết C**, người nhận và không nhận A phải đủ **khả hoán đổi về phân phối kết quả tiềm năng** cho estimand cần xét. Trong dữ liệu quan sát, đây là giả định mạnh và nhìn chung **không kiểm chứng đầy đủ chỉ bằng bảng dữ liệu**.

Nếu có U chưa đo ảnh hưởng đồng thời A và Y, exchangeability có thể thất bại. Vẽ DAG buộc nhà phân tích **nói rõ U có thể tồn tại**, không tự coi “đã điều chỉnh một biến” là đã xong confounding.

### 6.2. Positivity — mọi tầng cần có cơ hội ở cả hai trạng thái

Với mọi giá trị C có trong quần thể đích:

\[
\boxed{
0<P(A=1\mid C=c)<1.
}
\]

Trong ví dụ:

- Nhóm quay lại có \(P(A=1\mid C)=0,2\).
- Nhóm mới có \(P(A=1\mid C)=0,8\).

Mỗi tầng có **cả người nhận và không nhận**, nên ví dụ thỏa **positivity thực nghiệm theo biến C**. Tuy nhiên 20 người ở ô nhỏ vẫn có **sai số lấy mẫu**; positivity theo bảng C không đảm bảo positivity với **mọi confounder khác** nếu có.

Nếu tất cả khách mới **luôn** nhận A và không ai mới ở A=0, ta không quan sát tỷ lệ \(E[Y\mid A=0,C=\text{mới}]\). Không thể lấy một con số từ chính ô dữ liệu trống; muốn ước lượng cần **giả định ngoại suy mạnh**, dữ liệu bổ sung hoặc thay đổi quần thể/estimand.

### 6.3. Consistency — treatment có định nghĩa đủ rõ

Với người thực nhận A=a:

\[
Y=Y(a).
\]

Điều này yêu cầu **phiên bản treatment và cách đo kết quả đủ xác định**. “Gửi thông báo” có thể thực tế gồm:

- Tin nhắn miễn phí vận chuyển hoặc giảm 10%.
- Gửi lúc sáng hoặc tối.
- Gửi một lần hay ba lần.
- Thông báo được gửi nhưng lỗi giao nhận.

Nếu các phiên bản này có tác động khác biệt, một cột A=1 gộp tất cả có thể không tương ứng **một can thiệp cụ thể**. Cần định nghĩa treatment bằng **quy tắc gửi, nội dung, thời điểm, kênh, eligibility và cửa sổ kết quả**.

### 6.4. Không interference ở mức mô hình cá thể đơn giản

Trong mô hình potential outcomes cá thể đơn giản, thường giả định kết quả của người dùng i **không phụ thuộc treatment của người dùng khác**. Điều này có thể sai khi:

- Thông báo gây **tranh chấp kho hàng** hoặc quá tải dịch vụ.
- Người dùng **giới thiệu** ưu đãi cho nhau.
- Thuật toán phân bổ ưu đãi có hạn mức; nhóm được gửi ảnh hưởng nhóm không gửi.

Khi có **interference/spillover**, cần thiết kế cụm, định nghĩa exposure hoặc mô hình tương tác phù hợp. Một DAG ba nút không tự giải quyết tác động lan truyền.

### 6.5. Thứ tự thời gian và tính đầy đủ của biến đo

Đối với confounder C dùng để điều chỉnh, C cần phản ánh **thông tin trước treatment** nếu nó được đặt như nguyên nhân của A. Đừng dùng **segment tính sau khi khách nhận ưu đãi** rồi xem nó là biến nền: treatment có thể đã đổi segment, tạo **post-treatment bias**.

Y phải được đo trong **cùng cửa sổ sau A**, còn người chưa đủ thời gian theo dõi không nên bị gán tự động Y=0. Các vấn đề **measurement error**, tracking mất và chọn mẫu cũng tác động tới việc nhận diện.

## 7. Chọn tập biến điều chỉnh từ một DAG nhiều nút

### 7.1. Ví dụ có hai nguyên nhân chung

Giả sử đội gửi thông báo theo:

- **C:** khách mới/quay lại trước treatment.
- **L:** mức độ hoạt động tuần trước (trước treatment).

Cả hai đều ảnh hưởng **A và Y**, đồng thời có:

- **P:** loại thiết bị trước treatment, được giả định chỉ ảnh hưởng Y trong DAG này.
- **M:** hành vi mở thông báo sau A.

~~~mermaid
flowchart LR
    C["C: Nhóm khách trước gửi"] --> A["A: Nhận thông báo"]
    C --> Y["Y: Đặt hàng"]
    L["L: Hoạt động tuần trước"] --> A
    L --> Y
    P["P: Thiết bị trước gửi"] --> Y
    A --> M["M: Mở thông báo"]
    M --> Y
    A --> Y
~~~

Hai đường backdoor cần chặn:

\[
A\leftarrow C\rightarrow Y
\]

và

\[
A\leftarrow L\rightarrow Y.
\]

Nếu không có đường backdoor khác trong DAG, tập điều chỉnh đủ:

\[
\boxed{Z=\{C,L\}}.
\]

**P** chỉ liên quan Y nên có thể bổ sung để tăng precision trong một số mô hình, nhưng **không cần để chặn backdoor**. **M** nằm sau A trên đường nhân quả, nên **không đưa vào tập điều chỉnh của total effect**.

### 7.2. Bảng lựa chọn theo mục tiêu total effect

| Biến | Có trước A? | Vai trò trong DAG | Điều chỉnh khi ước lượng total effect? |
| --- | --- | --- | --- |
| **C** | Có | Nguyên nhân chung C→A và C→Y. | **Có**, để chặn backdoor. |
| **L** | Có | Nguyên nhân chung L→A và L→Y. | **Có**, nếu đo đúng và các giả định khác phù hợp. |
| **P** | Có | Chỉ là nguyên nhân của Y trong DAG. | **Không bắt buộc** để nhận diện; có thể giúp precision. |
| **M** | Không | Mediator A→M→Y. | **Không** cho total effect. |
| **S** | Sau / lúc quan sát | Collider A→S←Y. | **Không** điều chỉnh/chọn mẫu theo S một cách ngây thơ. |
| **U** | Có thể trước A | Nguyên nhân chung chưa đo. | **Không thể điều chỉnh trực tiếp** nếu không đo; nhận diện có thể thất bại. |

**Một biến có thể đổi vai trò khi đổi DAG hoặc estimand.** Nếu P thực tế cũng ảnh hưởng A, P trở thành confounder trong đồ thị mới. Nếu C được định nghĩa theo hành vi **sau** thông báo, nó không còn là baseline C ban đầu. Vì vậy bảng trên là kết quả của **giả định cụ thể**, không phải phân loại bất biến của tên cột.

### 7.3. Quy trình chọn tập biến điều chỉnh

1. **Chốt estimand:** total ATE, ATT, hiệu ứng tại một nhóm hay direct effect?
2. **Chốt time zero:** lúc treatment có thể được quyết định; biến nào trước, đồng thời hoặc sau?
3. **Vẽ DAG theo hiểu biết cơ chế:** nguồn quyết định nhận A, nguyên nhân outcome, cơ chế mediation, chọn mẫu và các U có khả năng tồn tại.
4. **Liệt kê đường backdoor từ A đến Y:** đường nào bắt đầu bằng mũi tên vào A?
5. **Xác định những đường đã bị collider chặn** mà chưa điều chỉnh; đừng mở chúng bằng biến bổ sung.
6. **Tìm một tập Z chặn mọi backdoor**, ưu tiên biến có trước treatment và đủ điều kiện theo tiêu chuẩn đã dùng.
7. **Kiểm tra measurement và positivity** của các biến Z, nhất là tổ hợp tầng hiếm.
8. **Chọn cách ước lượng:** g-computation/standardization, IPW, matching có kiểm tra, regression adjustment hoặc doubly robust estimator theo thiết kế.
9. **Đánh giá kết quả/độ nhạy:** so crude với adjusted, kiểm tra cân bằng và phân bố trọng số, cân nhắc U chưa đo.
10. **Báo cáo có điều kiện:** tập điều chỉnh chặn những đường nào, đường nào còn chưa thể chặn, độ tin cậy đến đâu?

**Không chọn tập Z chỉ bằng thuật toán lấy biến có p-value thấp hoặc feature importance cao.** Một biến có dự báo Y mạnh vẫn có thể là collider, hậu duệ A hoặc proxy của cơ chế sau treatment.

## 8. Vì sao điều chỉnh sai biến có thể tạo bias?

### 8.1. Điều chỉnh mediator: cắt bỏ một phần total effect

Xét:

\[
A\rightarrow M\rightarrow Y
\]

và có thể cả đường trực tiếp \(A\rightarrow Y\).

Nếu điều chỉnh M, ta đang so sánh những người có **cùng M**. Nhưng một phần tác động của A xảy ra **thông qua thay đổi M**; phép so sánh điều kiện theo M không giữ nguyên tổng tác động ấy.

**Ví dụ:** khi muốn đánh giá “gửi thông báo có làm tăng đặt hàng không?”, việc điều chỉnh **opened_message** có thể vô tình loại phần tác động “gửi thông báo → mở → đặt hàng”.

Nếu M còn chịu ảnh hưởng của **U: mức độ quan tâm**, và U cũng ảnh hưởng Y:

~~~mermaid
flowchart LR
    A["A: Gửi thông báo"] --> M["M: Mở thông báo"]
    U["U: Quan tâm trước đó"] --> M
    U --> Y["Y: Đặt hàng"]
    M --> Y
    A --> Y
~~~

Đường:

\[
A\rightarrow M\leftarrow U\rightarrow Y
\]

có collider **M**. Điều chỉnh M không chỉ chặn mediation **A→M→Y**, mà còn có thể **mở đường không nhân quả A—U—Y**. Đây là lý do “thêm biến sau treatment để mô hình đầy đủ hơn” có thể làm kết luận nhân quả **tệ hơn**.

### 8.2. Điều chỉnh collider: tạo liên hệ giả

Ở DAG:

\[
A\rightarrow S\leftarrow Y,
\]

giả sử ban đầu A và Y **độc lập**. Nếu chỉ xem \(S=1\), A và Y có thể trở nên liên hệ do sự kiện **S được quyết định bởi cả A và Y**.

Ví dụ số rất nhỏ, **độc lập** với bộ 200 người mục 5:

- Giả sử A và Y độc lập, mỗi biến có xác suất 50% cho giá trị 1.
- Bốn cặp \((A,Y)\in\{(0,0),(0,1),(1,0),(1,1)\}\) có cùng xác suất **25%**.
- Quy tắc khảo sát giả định: \(S=1\) nếu **A=1 hoặc Y=1**.

Trong toàn bộ quần thể:

\[
P(Y=1\mid A=1)=P(Y=1\mid A=0)=50\%.
\]

Nhưng trong mẫu **chỉ có S=1**:

- Với A=1, hai cặp (1,0) và (1,1) đều được chọn ⇒ **50%** có Y=1.
- Với A=0, chỉ cặp (0,1) được chọn ⇒ **100%** có Y=1.

So sánh trong người đã được chọn cho ra **50% − 100% = −50 điểm phần trăm**, mặc dù A và Y **độc lập trong quần thể ban đầu**.

**Kết luận:** chọn dữ liệu dựa vào biến S là collider có thể tạo mối liên hệ giả. Đây là một ví dụ **tính toán lý tưởng hóa để minh họa cơ chế**, không phải mẫu khảo sát thực tế và không được gộp với bảng chính.

### 8.3. Điều chỉnh hậu duệ collider cũng có thể mở đường

Giả sử có:

\[
A\rightarrow S\leftarrow Y,\quad S\rightarrow R,
\]

với R là kết quả được ghi nhận sau quá trình chọn mẫu. Điều chỉnh **R**, một **hậu duệ của collider S**, cũng có thể mở đường qua S trong những điều kiện tương ứng.

Vì vậy, quy tắc “không thêm collider” còn mở rộng thành **cẩn trọng với hậu duệ của collider**. Một cột “đã có phản hồi”, “mức tương tác sau thông báo” hoặc “được kiểm duyệt” có thể là proxy hậu duệ cần phân tích DAG kỹ trước khi dùng làm bộ lọc.

### 8.4. Điều chỉnh biến là hậu duệ của treatment

Ví dụ: treatment A làm tăng lượt truy cập sau gửi \(V\), và \(V\) làm tăng Y. Nếu mục tiêu là total effect, việc đưa V vào hồi quy có thể làm mất đường A→V→Y.

**Thứ tự thời gian là cảnh báo, không phải tiêu chuẩn đủ một mình:** không phải mọi biến sau A đều là mediator; nhưng điều chỉnh hậu duệ treatment hoặc biến đo sau treatment cần lý do nhận diện rõ, vì chúng có thể đã bị chính A thay đổi.

## 9. So sánh các cách điều chỉnh: standardization và IPW

### 9.1. Standardization

Trong ví dụ C chỉ có hai tầng, ta có:

\[
\widehat\mu(a)
=\sum_c
\widehat P(Y=1\mid A=a,C=c)\,
\widehat P_{\mathrm{target}}(C=c).
\]

Chọn quần thể đích là 200 người được ghi trong bộ ví dụ nên:

\[
\widehat P_{\mathrm{target}}(C=\text{quay lại})
=\widehat P_{\mathrm{target}}(C=\text{mới})=0{,}5.
\]

Kết quả đã đối soát:

\[
\widehat\mu(1)=0{,}40,\quad
\widehat\mu(0)=0{,}30,\quad
\widehat{\mathrm{ATE}}_{\mathrm{std}}=0{,}10.
\]

Nếu quần thể triển khai thật có **80% khách quay lại và 20% khách mới**, hai xác suất chuẩn hóa sẽ là:

\[
0{,}8(0{,}60)+0{,}2(0{,}20)=0{,}52,
\]

\[
0{,}8(0{,}50)+0{,}2(0{,}10)=0{,}42.
\]

Chênh lệch vẫn **+10 điểm phần trăm** trong chính bộ ví dụ vì chênh lệch trong cả hai tầng đều bằng 10 điểm. **Không suy rộng rằng ATE không phụ thuộc quần thể đích nói chung**: nếu hiệu ứng khác theo C, đổi phân bố quần thể đích có thể đổi ATE.

### 9.2. Propensity score cho việc nhận treatment

Gọi:

\[
\boxed{
e(C)=P(A=1\mid C).
}
\]

Trong bộ dữ liệu giả định:

\[
e(\text{quay lại})=0{,}20,\qquad
e(\text{mới})=0{,}80.
\]

**Propensity score** là xác suất nhận treatment dựa trên **biến trước treatment** theo mô hình đã định. Nó không phải xác suất chuyển đổi và không bảo đảm đã đo được tất cả confounder.

### 9.3. Inverse probability weighting (IPW)

Với treatment nhị phân, trọng số nghịch xác suất theo trạng thái quan sát được:

\[
w_i=
\begin{cases}
1/e(C_i), & A_i=1,\\
1/(1-e(C_i)), & A_i=0.
\end{cases}
\]

Một cách ước lượng chuẩn hóa kiểu **Hájek IPW**:

\[
\boxed{
\widehat\mu_1=
\frac{\sum_i A_iY_i/e(C_i)}
{\sum_i A_i/e(C_i)}.
}
\]

\[
\boxed{
\widehat\mu_0=
\frac{\sum_i(1-A_i)Y_i/(1-e(C_i))}
{\sum_i(1-A_i)/(1-e(C_i))}.
}
\]

Với bảng giả định:

| C | e(C) | Trọng số khi A=1 | Trọng số khi A=0 |
| --- | ---: | ---: | ---: |
| Quay lại | 0,20 | **5,00** | **1,25** |
| Mới | 0,80 | **1,25** | **5,00** |

Sau khi cân:

- Nhóm A=1: 20 người quay lại × 5 = **100**; 80 người mới × 1,25 = **100** đơn vị trọng số.
- Nhóm A=0: 80 người quay lại × 1,25 = **100**; 20 người mới × 5 = **100** đơn vị trọng số.

Tỷ lệ chuyển đổi có trọng số:

\[
\widehat\mu_1
=\frac{12\times5+16\times1{,}25}{200}
=\frac{80}{200}=\boxed{40\%}.
\]

\[
\widehat\mu_0
=\frac{40\times1{,}25+2\times5}{200}
=\frac{60}{200}=\boxed{30\%}.
\]

**IPW cũng cho +10 điểm phần trăm** trong ví dụ vì propensity được tính trực tiếp từ chính các tầng C và mọi tầng đều có treatment/control. Trong dữ liệu thật, IPW còn phụ thuộc mô hình propensity, tính positivity, đo biến và cách ước lượng phương sai.

### 9.4. Trọng số cực đoan và vùng không chồng lắp

Nếu \(e(C)\approx0\) cho những người nhận A, trọng số \(1/e(C)\) sẽ rất lớn. Tương tự, \(e(C)\approx1\) cho người không nhận. Một số ít người có thể **chi phối toàn bộ ước lượng**.

Checklist:

- Vẽ phân phối propensity của A=1 và A=0, xem **overlap**.
- Kiểm tra các trọng số lớn nhất và **effective sample size** sau cân.
- Xem cân bằng các confounder trước/sau weighting bằng **standardized mean differences**, không chỉ dùng p-value kiểm định cân bằng.
- Nếu cần **truncation/trimming** trọng số, công bố mức cắt, lý do và ảnh hưởng lên estimand; không tự cắt để có kết quả mong muốn.
- Nếu không có overlap, cân nhắc **đổi quần thể đích** sang vùng chung hoặc thu thêm dữ liệu; không hứa ước lượng ATE toàn bộ quần thể bằng ngoại suy trống dữ liệu.

### 9.5. Hồi quy outcome và g-computation

Có thể xây mô hình cho:

\[
m(a,c)=E[Y\mid A=a,C=c].
\]

Với Y nhị phân, thường dùng logistic regression hoặc mô hình xác suất được kiểm tra phù hợp. Sau đó:

1. Với từng người i, **đặt A=1** giả định, dự đoán \(\widehat m(1,C_i)\).
2. Đặt **A=0**, dự đoán \(\widehat m(0,C_i)\).
3. Trung bình dự đoán mỗi trạng thái trên **cùng quần thể đích**.
4. Lấy chênh lệch hai trung bình để có **marginal risk difference**.

**Không đồng nhất** hệ số log-odds của A trong logistic regression với **ATE theo điểm phần trăm**. Odds ratio có thể **không collapsible**, tức odds ratio đã điều chỉnh và chưa điều chỉnh có thể khác nhau ngay cả trong một số trường hợp không confounding; muốn báo **risk difference trung bình**, phải tính lại trên thang xác suất cho đúng estimand.

### 9.6. Phương pháp doubly robust: hữu ích nhưng không thần kỳ

Một **augmented IPW (AIPW)** kết hợp mô hình treatment \(e(C)\) và outcome \(m(a,C)\). Ví dụ:

\[
\widehat\mu_1
=\frac1n\sum_i\left[
\widehat m(1,C_i)
+
\frac{A_i}{\widehat e(C_i)}
\{Y_i-\widehat m(1,C_i)\}
\right],
\]

\[
\widehat\mu_0
=\frac1n\sum_i\left[
\widehat m(0,C_i)
+
\frac{1-A_i}{1-\widehat e(C_i)}
\{Y_i-\widehat m(0,C_i)\}
\right].
\]

Trong những điều kiện kỹ thuật phù hợp, ước lượng này có tính **doubly robust**: có thể nhất quán nếu **ít nhất một trong hai mô hình nuisance** được chỉ định đúng đủ mức, cùng những điều kiện nhận diện và thống kê khác. Điều đó **không** có nghĩa nó sửa được **unmeasured confounding**, **positivity thất bại**, **mẫu chọn thiên lệch** hay treatment không nhất quán.

## 10. Thực hành Python/pandas: dữ liệu, thô, standardization và IPW

Mã dưới đây tự tạo **200 người dùng giả định**, không cần tệp bên ngoài. Mỗi người có **một dòng** và một kết quả converted ∈ {0,1}. Các giá trị được thiết kế để tái hiện đúng bốn ô ở mục 5, không phải mô phỏng từ một cơ chế ngẫu nhiên đã xác thực.

### 10.1. Tạo bảng cá thể và đối soát

~~~python
import numpy as np
import pandas as pd

# segment, treated, n, số người đặt hàng thành công
cells = [
    ("returning", 1, 20, 12),
    ("returning", 0, 80, 40),
    ("new",       1, 80, 16),
    ("new",       0, 20,  2),
]

records = []
for segment, treated, n, successes in cells:
    assert 0 <= successes <= n
    outcomes = [1] * successes + [0] * (n - successes)
    for y in outcomes:
        records.append((segment, treated, y))

df = pd.DataFrame(
    records, columns=["segment", "treated", "converted"]
)
df.insert(
    0, "user_id",
    [f"U{i:03d}" for i in range(1, len(df) + 1)]
)

assert len(df) == 200
assert df["user_id"].is_unique
assert df.notna().all().all()
assert set(df["segment"]) == {"new", "returning"}
assert df["treated"].isin([0, 1]).all()
assert df["converted"].isin([0, 1]).all()
assert df["converted"].sum() == 70

summary = (
    df.groupby(["segment", "treated"], as_index=False)
      .agg(
          n=("user_id", "nunique"),
          success=("converted", "sum")
      )
)
summary["rate"] = summary["success"] / summary["n"]
print(summary.sort_values(["segment", "treated"]))
~~~

**Lưu ý grain:** bảng 200 dòng chỉ nhằm giúp chạy mã rõ ràng. Nếu có dữ liệu thật từ nhiều event, phải xác định bản ghi cuối cùng cho từng user_id và **cửa sổ 7 ngày** trước khi tạo converted; không tự dùng drop_duplicates để chọn bừa bản ghi.

### 10.2. Chênh lệch quan sát thô

~~~python
raw_rates = df.groupby("treated")["converted"].mean()
raw_counts = df.groupby("treated")["converted"].agg(
    ["count", "sum"]
)

raw_difference = raw_rates.loc[1] - raw_rates.loc[0]

print(raw_counts)
print("Raw rate treated:", raw_rates.loc[1])
print("Raw rate untreated:", raw_rates.loc[0])
print("Raw difference:", raw_difference)

assert np.isclose(raw_rates.loc[1], 0.28)
assert np.isclose(raw_rates.loc[0], 0.42)
assert np.isclose(raw_difference, -0.14)
~~~

Chênh lệch thô **−14 điểm phần trăm** là phép tính mô tả đúng dữ liệu, nhưng không tự tương đương ATE.

### 10.3. Tỷ lệ trong từng tầng và chuẩn hóa theo C

~~~python
rates_by_segment = summary.pivot(
    index="segment", columns="treated", values="rate"
)
target_share = (
    df["segment"]
    .value_counts(normalize=True)
    .reindex(rates_by_segment.index)
)

within_difference = (
    rates_by_segment[1] - rates_by_segment[0]
)
standardized_treated = (
    rates_by_segment[1] * target_share
).sum()
standardized_untreated = (
    rates_by_segment[0] * target_share
).sum()
standardized_difference = (
    standardized_treated - standardized_untreated
)

print("Within-stratum differences:\n", within_difference)
print("Target segment shares:\n", target_share)
print("Standardized treated:", standardized_treated)
print("Standardized untreated:", standardized_untreated)
print("Adjusted risk difference:", standardized_difference)

assert np.allclose(within_difference.to_numpy(), [0.1, 0.1])
assert np.allclose(target_share.to_numpy(), [0.5, 0.5])
assert np.isclose(standardized_treated, 0.4)
assert np.isclose(standardized_untreated, 0.3)
assert np.isclose(standardized_difference, 0.1)
~~~

Đầu ra minh họa **sự đảo chiều**. Diễn giải +10 điểm phần trăm là **ước lượng ATE** chỉ khi **DAG đúng, C đóng đủ mọi backdoor, exchangeability/positivity/consistency và các giả định còn lại hợp lý**.

### 10.4. IPW từ propensity theo C

~~~python
# e(C) = tỷ lệ được nhận thông báo trong mỗi segment.
propensity_by_segment = (
    df.groupby("segment")["treated"].mean()
)

df["propensity"] = df["segment"].map(
    propensity_by_segment
)
assert df["propensity"].between(0.0, 1.0).all()
assert df["propensity"].gt(0.0).all()
assert df["propensity"].lt(1.0).all()

df["ipw"] = np.where(
    df["treated"].eq(1),
    1.0 / df["propensity"],
    1.0 / (1.0 - df["propensity"])
)

treated = df.loc[df["treated"].eq(1)]
untreated = df.loc[df["treated"].eq(0)]

ipw_mu1 = np.average(
    treated["converted"], weights=treated["ipw"]
)
ipw_mu0 = np.average(
    untreated["converted"], weights=untreated["ipw"]
)
ipw_diff = ipw_mu1 - ipw_mu0

print("Propensity by segment:\n", propensity_by_segment)
print("Weighted treated mean:", ipw_mu1)
print("Weighted untreated mean:", ipw_mu0)
print("IPW difference:", ipw_diff)

assert np.isclose(propensity_by_segment.loc["new"], 0.8)
assert np.isclose(propensity_by_segment.loc["returning"], 0.2)
assert np.isclose(treated["ipw"].sum(), 200)
assert np.isclose(untreated["ipw"].sum(), 200)
assert np.isclose(ipw_mu1, 0.4)
assert np.isclose(ipw_mu0, 0.3)
assert np.isclose(ipw_diff, 0.1)
~~~

**Không suy rộng:** Trong bài thực hành, propensity được tính từ **hai nhóm C đã biết và số đếm chính xác**. Với nhiều confounder liên tục, propensity cần mô hình/thiết kế nghiêm túc, kiểm tra overlap và trọng số. Việc có một cột propensity không tự chứng minh đã giải quyết đủ confounding.

### 10.5. Kiểm tra cân bằng sau cân theo C

~~~python
balance_before = pd.crosstab(
    df["treated"], df["segment"], normalize="index"
)

weighted_tab = (
    df.groupby(["treated", "segment"])["ipw"]
      .sum()
      .unstack()
)
balance_after = weighted_tab.div(
    weighted_tab.sum(axis=1), axis=0
)

print("Segment distribution before weighting:\n", balance_before)
print("Segment distribution after weighting:\n", balance_after)

assert np.allclose(
    balance_after.to_numpy(),
    np.full(balance_after.shape, 0.5)
)
~~~

Trước cân, nhóm A=1 có **80% khách mới**, nhóm A=0 chỉ **20% khách mới**. Sau cân, hai nhóm có **50% mới và 50% quay lại** theo trọng số.

**Đây là kiểm tra cân bằng cho C được quan sát**, không chứng minh các U chưa đo đã cân bằng. Trong dữ liệu thật, nên báo phân bố trọng số, extreme weights, effective sample size và cân bằng của **toàn bộ các biến nền được chỉ định trong DAG**.

## 11. Thực hành R: kiểm tra lại phép điều chỉnh bằng base R

R có thể tính bảng, chuẩn hóa và IPW mà không cần thư viện bổ sung. Đoạn dưới dùng **bốn ô cố định** của ví dụ; tên nhóm không thay đổi giữa Python và R.

### 11.1. Tạo bảng tổng hợp và tỷ lệ theo tầng

~~~r
cells <- data.frame(
  segment = c("returning", "returning", "new", "new"),
  treated = c(1L, 0L, 1L, 0L),
  n = c(20L, 80L, 80L, 20L),
  success = c(12L, 40L, 16L, 2L),
  stringsAsFactors = FALSE
)
cells$failure <- cells$n - cells$success
cells$rate <- cells$success / cells$n

stopifnot(
  nrow(cells) == 4L,
  sum(cells$n) == 200,
  sum(cells$success) == 70,
  all(cells$failure >= 0),
  all(cells$rate >= 0 & cells$rate <= 1)
)
print(cells)

# Theo thứ tự hàng được định nghĩa ở trên:
# 1=returning/treated, 2=returning/control,
# 3=new/treated, 4=new/control.
stopifnot(isTRUE(all.equal(
  cells$rate, c(0.60, 0.50, 0.20, 0.10)
)))
~~~

### 11.2. Chênh lệch gộp và chuẩn hóa

~~~r
treated_n <- sum(cells$n[cells$treated == 1L])
control_n <- sum(cells$n[cells$treated == 0L])
treated_x <- sum(cells$success[cells$treated == 1L])
control_x <- sum(cells$success[cells$treated == 0L])

raw_treated <- treated_x / treated_n
raw_control <- control_x / control_n
raw_difference <- raw_treated - raw_control

stopifnot(
  treated_n == 100,
  control_n == 100,
  treated_x == 28,
  control_x == 42,
  isTRUE(all.equal(raw_difference, -0.14))
)

# Target population có 100 returning + 100 new.
target_share <- c(returning = 0.5, new = 0.5)
std_treated <- sum(cells$rate[c(1, 3)] * target_share)
std_control <- sum(cells$rate[c(2, 4)] * target_share)
std_difference <- std_treated - std_control

print(c(
  raw_difference = raw_difference,
  std_treated = std_treated,
  std_control = std_control,
  standardized_difference = std_difference
))

stopifnot(isTRUE(all.equal(std_treated, 0.4)))
stopifnot(isTRUE(all.equal(std_control, 0.3)))
stopifnot(isTRUE(all.equal(std_difference, 0.1)))
~~~

**Với bảng chỉ có bốn ô cố định**, phép standardization này minh bạch hơn việc lắp một hồi quy nhiều biến không cần thiết. Khi C có nhiều mức, nên viết code tổng quát có kiểm tra mọi tầng tồn tại trong **cả hai trạng thái A**.

### 11.3. IPW trên bảng nhóm

~~~r
# e(returning)=20/(20+80)=0.2; e(new)=80/(80+20)=0.8.
cells$propensity <- ifelse(
  cells$segment == "returning", 0.2, 0.8
)
stopifnot(all(cells$propensity > 0 & cells$propensity < 1))

cells$ipw <- ifelse(
  cells$treated == 1L,
  1 / cells$propensity,
  1 / (1 - cells$propensity)
)

weighted_mean_by_arm <- function(arm) {
  subset <- cells[cells$treated == arm, ]
  sum(subset$success * subset$ipw) /
    sum(subset$n * subset$ipw)
}

ipw_mu1 <- weighted_mean_by_arm(1L)
ipw_mu0 <- weighted_mean_by_arm(0L)

print(c(
  weighted_treated = ipw_mu1,
  weighted_control = ipw_mu0,
  weighted_difference = ipw_mu1 - ipw_mu0
))

stopifnot(isTRUE(all.equal(ipw_mu1, 0.4)))
stopifnot(isTRUE(all.equal(ipw_mu0, 0.3)))
stopifnot(isTRUE(all.equal(ipw_mu1 - ipw_mu0, 0.1)))
~~~

**Điểm dễ nhầm:** trong bảng gộp, không được dùng **mean(ipw)** trên bốn hàng như thể mỗi hàng là một người. Cần nhân trọng số với **số người n** hoặc **số thành công x** đúng grain.

### 11.4. Một phép kiểm chứng riêng về collider

Đoạn sau minh họa ví dụ **khác**, không cộng vào bảng 200 người. Tạo bốn trạng thái A/Y cân bằng, chọn S=1 khi A=1 hoặc Y=1:

~~~r
selection_demo <- expand.grid(
  A = 0:1,
  Y = 0:1
)
selection_demo$S <- as.integer(
  selection_demo$A == 1 | selection_demo$Y == 1
)

all_rates <- with(
  selection_demo,
  tapply(Y, A, mean)
)
selected <- subset(selection_demo, S == 1)
selected_rates <- with(
  selected,
  tapply(Y, A, mean)
)

print(all_rates)       # A=0 và A=1 đều là 0.5.
print(selected_rates)  # A=0 là 1.0, A=1 là 0.5.

stopifnot(isTRUE(all.equal(
  unname(all_rates), c(0.5, 0.5)
)))
stopifnot(isTRUE(all.equal(
  unname(selected_rates), c(1.0, 0.5)
)))
~~~

**Không xem đây là thiết kế khảo sát thực tế.** Ví dụ chỉ chứng minh về mặt số học rằng **điều kiện hóa trên collider có thể tạo association khi ban đầu A và Y độc lập**.

## 12. Khi nào DAG không cho phép nhận diện bằng điều chỉnh thông thường?

### 12.1. Nguyên nhân chung chưa đo

~~~mermaid
flowchart LR
    C["C: Nhóm khách"] --> A["A: Thông báo"]
    C --> Y["Y: Đặt hàng"]
    U["U: Ý định mua chưa đo"] --> A
    U --> Y
    A --> Y
~~~

Nếu **U ảnh hưởng cả A và Y**, đường:

\[
A\leftarrow U\rightarrow Y
\]

vẫn mở sau khi điều chỉnh C. Một tập chỉ chứa C **không đủ** theo backdoor. Khi không có biến có thể đo để chặn đường này, **total effect có thể không nhận diện được chỉ từ phân phối quan sát**.

Các hướng cải thiện tùy khả năng:

- **Ngẫu nhiên hóa A** nếu có thể và phù hợp đạo đức/nghiệp vụ; kiểm tra thiết kế và đo lường.
- Thu thập thêm **baseline confounders** có căn cứ, trước treatment.
- Tìm thiết kế bán thực nghiệm phù hợp như **difference-in-differences, regression discontinuity, instrumental variables** khi điều kiện nhận diện chuyên biệt được thỏa.
- Làm **sensitivity analysis** cho mức độ unmeasured confounding có thể đảo kết luận.

**Không nói “thêm một proxy vào mô hình là chắc chắn đã chặn U”.** Proxy đo U không hoàn hảo có thể vẫn để confounding còn lại.

### 12.2. Instrument không phải confounder thông thường

Một biến Z ảnh hưởng A nhưng không ảnh hưởng Y ngoài đường qua A, và độc lập với các nguyên nhân gây nhiễu không đo được theo những điều kiện nhất định, có thể được xem là **ứng viên instrumental variable (IV)**.

Nhưng chỉ thấy \(Z\rightarrow A\) **không đủ**: cần kiểm tra **relevance, exclusion restriction, independence**, và các giả định như **monotonicity** nếu muốn diễn giải một số estimand IV. **Không tự đưa Z vào tập điều chỉnh rồi coi đã sửa U confounding**.

IV là một **chiến lược nhận diện khác**, không phải cách thêm biến cho đẹp mô hình.

### 12.3. M-bias và điều chỉnh biến collider trước treatment

Không phải mọi collider đều xảy ra sau A. Giả sử:

\[
A\leftarrow U_1\rightarrow K\leftarrow U_2\rightarrow Y,
\]

trong đó K là một biến **được đo trước treatment**, U1 và U2 là những nguyên nhân khác nhau. **K là collider** trên đường giữa A và Y. Điều chỉnh K có thể **mở** đường vốn bị chặn, gây **M-bias** trong DAG giả định.

Vì vậy tiêu chí **“cứ biến trước treatment là an toàn để thêm”** cũng **không đúng tuyệt đối**. Điều chỉnh phải được chọn theo **cấu trúc nhân quả**, không chỉ thời điểm đo.

### 12.4. Khi điều chỉnh gây vấn đề positivity

Thêm quá nhiều biến phân loại vào tập điều chỉnh có thể tạo các tầng chỉ có A=1 hoặc chỉ có A=0. Điều này có thể là:

- **Structural positivity violation:** một trạng thái treatment không thể xảy ra trong tầng do quy tắc nghiệp vụ.
- **Practical positivity violation:** trạng thái về lý thuyết có thể xảy ra nhưng dữ liệu quá ít.

Nếu target quần thể vẫn gồm tầng đó, phải thừa nhận giới hạn nhận diện/độ chính xác. **Không coi mọi dự đoán từ một mô hình ở tầng không có dữ liệu là bằng chứng thực nghiệm mạnh**.

## 13. DAG và mô hình dự báo trả lời các câu hỏi khác nhau

### 13.1. Dự báo Y tốt không đồng nghĩa ước lượng tác động A tốt

Một mô hình dự báo chuyển đổi có thể đưa **M: mở thông báo** vào để tăng AUC, vì M là tín hiệu rất gần với Y. Điều đó có thể **hợp lý cho dự báo sau khi M đã quan sát**, nhưng không có nghĩa nên điều chỉnh M khi ước lượng **total causal effect của A**.

| Mục tiêu | Ví dụ câu hỏi | Cách chọn biến |
| --- | --- | --- |
| **Dự báo** | Trong người đã nhận và mở thông báo, ai có khả năng đặt hàng? | Chọn biến có sẵn tại **thời điểm dự báo**, tránh leakage; tối ưu hóa dự báo ngoài mẫu. |
| **Nhân quả — total effect** | Nếu gửi thông báo thay vì không gửi, tỷ lệ đặt hàng thay đổi bao nhiêu? | Chọn tập chặn backdoor theo DAG, **không điều chỉnh mediator** trên đường total effect. |
| **Mediation/direct effect** | Tác động không thông qua mở thông báo là bao nhiêu? | Định nghĩa direct effect riêng; cần giả định và phương pháp mediation riêng. |
| **Chọn mẫu khảo sát** | Trong người trả lời, tỷ lệ mua có khác không? | Phải xét S là **collider/selection process**; kết quả có thể không suy rộng tới tất cả user. |

**AUC cao và p-value nhỏ** không xác nhận **exchangeability**. Ngược lại, một bộ biến điều chỉnh nhân quả tối thiểu có thể không tối ưu cho dự báo từng người — hai mục tiêu hợp lệ nhưng khác nhau.

### 13.2. Không tự điều chỉnh theo outcome hoặc biến sau treatment

Những ví dụ rủi ro:

- Chỉ lấy người **đã đặt hàng** rồi so giá trị đơn giữa nhóm A=1 và A=0 để suy luận total effect lên xác suất mua; đã điều kiện hóa trên outcome.
- Lọc người **đã mở thông báo** để so sánh hiệu quả của gửi thông báo; mở là hậu duệ A và có thể là collider.
- Dùng **số phiên sau gửi** làm covariate baseline.
- Chỉ chọn người **trả lời khảo sát sau mua** khi S phụ thuộc A và Y.

Muốn xem các phân khúc sau treatment có thể cần **estimand khác**, principal stratification hoặc mô hình selection/mediation chuyên biệt; không còn là backdoor adjustment đơn giản của total effect.

## 14. Đánh giá, kiểm tra phản bác và độ nhạy

### 14.1. Có thể kiểm tra gì trong dữ liệu?

Một DAG có thể gợi ý một số **conditional independences** mà nếu dữ liệu chống lại mạnh thì mô hình có thể sai hoặc biến đo không đúng. Nhưng nếu dữ liệu không bác bỏ các quan hệ độc lập dự đoán, điều đó **không chứng minh toàn bộ DAG đúng**: một số DAG khác nhau có thể có cùng tập quan hệ độc lập quan sát được (**Markov equivalence**), và sức mạnh kiểm định có thể yếu.

**Không học tất cả hướng mũi tên chỉ từ tương quan**, nhất là khi có biến ẩn, selection và measurement error.

### 14.2. Kiểm tra cân bằng đã điều chỉnh

Với standardization hoặc IPW:

- Sau điều chỉnh, **phân bố của C/L** giữa treatment/control có tương đồng theo chuẩn mục tiêu không?
- Có **trọng số cực đoan** hoặc tầng không overlap không?
- Có biến baseline quan trọng không được ghi nhận hoặc có dấu hiệu tracking sai không?
- Ước lượng có **nhạy với cách định nghĩa cửa sổ kết quả** hay cách chọn quần thể không?
- Sai số chuẩn/CI có xét **cụm, thời gian và bước ước lượng propensity/outcome** không?

Các kiểm tra này đánh giá **chất lượng triển khai** và một số hệ quả của giả định; chúng **không xác nhận chắc chắn unmeasured confounding bằng 0**.

### 14.3. Negative controls và placebo

Nếu có một outcome **không thể bị ảnh hưởng bởi treatment theo thời gian**, ví dụ hành vi **đã xảy ra trước khi thông báo được gửi**, mà phân tích lại ước lượng “tác động” lớn của A lên outcome đó, đây là dấu hiệu có thể có **confounding, selection, sai lệch thời gian hoặc leakage**.

Một **negative control outcome/exposure** có thể là chẩn đoán hữu ích khi có giả định phù hợp. Tuy nhiên, kết quả null trên placebo cũng **không chứng minh tất cả backdoor đã được chặn**.

### 14.4. Sensitivity analysis cho U

Khi có nguy cơ U chưa đo:

1. Xác định **U khả dĩ** từ cơ chế nhắm thông báo (ý định mua, phân hạng khách, kênh marketing).
2. Ước lượng hoặc thảo luận **độ mạnh U→A và U→Y** cần có để làm mất/đảo dấu kết luận.
3. Đối chiếu với **mối liên hệ của những confounder đã đo** như C và L.
4. Báo dải kết quả trong các giả định hợp lý, không chỉ một ATE duy nhất.

Các công cụ sensitivity như **bias analysis, Rosenbaum bounds hoặc các phương pháp phụ thuộc mô hình** có điều kiện dùng riêng. Bài học không yêu cầu phải chạy một công cụ cụ thể để thừa nhận giới hạn nhận diện.

### 14.5. Thiết kế thử nghiệm đáng tin hơn điều chỉnh hậu nghiệm

Nếu hệ thống có thể phân bổ ngẫu nhiên việc gửi thông báo cho người dùng đủ điều kiện:

- A độc lập với các baseline confounder **theo cơ chế phân bổ** trong kỳ vọng.
- Vẫn cần kiểm tra **assignment logging, treatment delivery, outcome measurement, attrition và interference**.
- Có thể phân tích **intention-to-treat effect** theo assignment ngay cả khi không phải ai được gán gửi đều nhận/mở, với estimand được định nghĩa rõ.
- Nếu muốn effect của **thực nhận** thay vì **được gán**, cần xét noncompliance và phương pháp riêng; không tự thay biến assignment bằng received rồi gọi đó là tác động ngẫu nhiên hóa.

Randomization là nguồn chứng cứ nhân quả mạnh khi được thực hiện và phân tích phù hợp, nhưng **không cho phép bỏ qua chất lượng dữ liệu**.

## 15. Mẫu báo cáo kết quả cho người ra quyết định

Một bản tóm tắt phù hợp với ví dụ:

> **Câu hỏi:** Gửi thông báo ưu đãi có làm tăng xác suất đặt hàng trong 7 ngày ở người dùng đủ điều kiện không?
>
> **Dữ liệu giả định:** 200 người dùng, gồm 100 khách mới và 100 khách quay lại. Nhận thông báo: 28/100 người đặt hàng (**28%**); không nhận: 42/100 (**42%**). Chênh lệch **thô là −14 điểm phần trăm**.
>
> **DAG và điều chỉnh:** Nhóm khách C được xác định trước gửi, giả định ảnh hưởng khả năng nhận thông báo và khả năng đặt hàng, tạo đường \(A\leftarrow C\rightarrow Y\). Tập điều chỉnh minh họa là **{C}**.
>
> **Kết quả chuẩn hóa:** Trên cơ cấu quần thể đích 50% khách mới/50% quay lại, tỷ lệ chuẩn hóa lần lượt **40% nếu A=1** và **30% nếu A=0**, chênh lệch **+10 điểm phần trăm**. IPW theo C cho cùng kết quả trong dữ liệu giả định.
>
> **Giới hạn:** +10 điểm phần trăm **chỉ có diễn giải ATE dưới giả định** không còn unmeasured confounding sau C, positivity, consistency và các điều kiện đo lường/lấy mẫu phù hợp. Dữ liệu không tự xác minh những giả định này, nên **không được tuyên bố đã chứng minh thông báo gây tăng 10 điểm phần trăm**.
>
> **Bước tiếp theo:** Kiểm tra cách nhắm thông báo, ý định mua trước gửi, log phân bổ và cửa sổ 7 ngày. Nếu khả thi, thiết kế thử nghiệm phân bổ ngẫu nhiên với KPI và điều kiện đo được đăng ký trước.

**Không báo p-value hoặc CI tưởng tượng.** Bộ dữ liệu của bài minh họa phép tính, không phải dữ liệu ngẫu nhiên thực với thiết kế được xác minh. Nếu cần CI cho ATE trong một nghiên cứu thật, phải chọn phương pháp ước lượng phương sai/bootstrapping phù hợp với **thiết kế, ước lượng propensity, cụm và quy trình lấy mẫu**, rồi báo giới hạn.

## 16. Những ngộ nhận thường gặp về DAG và điều chỉnh

| Ngộ nhận | Vì sao sai? | Cách sửa |
| --- | --- | --- |
| “Hai biến có tương quan mạnh nên phải có mũi tên nhân quả.” | Tương quan có thể do nguyên nhân chung hoặc selection. | Dựa vào cơ chế, thời gian và thiết kế để định hướng cạnh. |
| “Chỉ cần thêm thật nhiều biến vào hồi quy.” | Có thể điều chỉnh mediator, collider, hậu duệ treatment; tăng variance hoặc phá positivity. | Chọn tập bằng backdoor/DAG theo **estimand**. |
| “Biến đo trước treatment luôn điều chỉnh an toàn.” | Collider trước treatment vẫn có thể gây **M-bias**. | Kiểm tra vai trò của nút trên **mọi đường liên quan**. |
| “Không điều chỉnh mediator thì mô hình thiếu biến.” | Muốn total effect cần giữ đường A→M→Y. | Phân biệt mục tiêu total với direct/mediation effect. |
| “Chỉ khảo sát người mua sẽ chính xác hơn.” | Có thể đang điều kiện hóa trên outcome/collider/selection. | Xác định quần thể đích và cơ chế chọn mẫu S. |
| “Cân bằng C sau IPW chứng minh không còn nhiễu.” | U chưa đo vẫn có thể gây confounding. | Báo measured balance và sensitivity với U. |
| “Cứ một stratum có 0 người không nhận thì hồi quy tự dự đoán được.” | Positivity thất bại; dự đoán là ngoại suy dựa trên giả định. | Thu thêm dữ liệu/đổi target/giới hạn suy luận. |
| “Simpson đảo chiều chứng minh treatment tốt.” | Đảo chiều chỉ là cấu trúc association. | Nêu conditional exchangeability và các giả định khác. |
| “DAG là kết quả máy học đã kiểm chứng.” | Cạnh DAG phần lớn thể hiện giả định; nhiều DAG cùng phù hợp với các tương quan. | Trình bày DAG giả định, nguồn chuyên môn, phương án thay thế. |
| “Logistic coefficient của A là ATE +10 điểm phần trăm.” | Hệ số logistic ở thang **log-odds điều kiện**, ATE là chênh lệch risk marginal. | Dùng g-computation/standardization nếu estimand là risk difference. |
| “Chạy kiểm định nhiều lần rồi chọn adjustment cho p đẹp.” | Lựa chọn theo kết quả gây báo cáo sai lệch. | Chốt DAG, estimand và kế hoạch phân tích trước. |
| “Một CI rất hẹp chứng minh tác động nhân quả.” | Precision không sửa selection/confounding sai. | Phân biệt uncertainty thống kê với **uncertainty do nhận diện**. |

## 17. Checklist triển khai DAG trong dự án DATA_ANALYTICS

1. **Viết hành động cụ thể:** gửi gì, cho ai, lúc nào, theo tiêu chí nào?
2. **Viết outcome và kỳ đo:** đặt hàng trong 7 ngày, một người một kết quả, tracking hoàn tất?
3. **Chọn estimand:** ATE toàn bộ người đủ điều kiện hay ATT của người đã nhận? Marginal risk difference hay odds ratio?
4. **Chốt time zero, grain và khóa:** không dùng trạng thái sau A làm biến nền.
5. **Liệt kê nguyên nhân của A:** tại sao người dùng được/không được nhắm thông báo?
6. **Liệt kê nguyên nhân của Y:** hành vi trước đó, phân khúc, mùa vụ, kênh, mức độ sẵn sàng mua?
7. **Vẽ DAG có mediator, selection/collider và U có thể tồn tại.**
8. **Liệt kê backdoor paths:** với total effect, đường nào đi vào A và vẫn mở?
9. **Chọn tập điều chỉnh hợp lệ:** chặn đường cần chặn, tránh mediator/collider và hậu duệ treatment không phù hợp.
10. **Đối soát các biến điều chỉnh:** đo trước A, missing, overlap/positivity, nhất quán tên và định nghĩa?
11. **Chọn phương pháp ước lượng:** standardization, IPW, mô hình outcome, AIPW hoặc thiết kế khác theo điều kiện nhận diện.
12. **Chẩn đoán:** cân bằng covariates, weight extremes, ngoại suy, selection/attrition, nhạy với U và biến thể DAG.
13. **Báo cáo:** crude và adjusted, quần thể đích, tập Z, giả định, số liệu nguồn và giới hạn nhân quả.
14. **Ra quyết định:** cần thử nghiệm ngẫu nhiên hay thu thập thêm confounder, mẫu và cửa sổ theo dõi không?

## 18. Bài tập thực hành

Các bài **A–C** dùng đúng dữ liệu **200 người dùng giả định** ở mục 5. Bài **D–E** có tình huống riêng, không được cộng dồn vào bảng chính.

### Bài A — Nhận diện cấu trúc DAG

Cho các đường sau, hãy nêu biến giữa là **confounder, mediator hay collider**, và có nên điều chỉnh khi mục tiêu là **total effect A→Y**:

1. \(A\leftarrow C\rightarrow Y\).
2. \(A\rightarrow M\rightarrow Y\).
3. \(A\rightarrow S\leftarrow Y\).
4. \(A\rightarrow M\leftarrow U\rightarrow Y\), đồng thời có \(A\rightarrow M\rightarrow Y\).
5. \(A\leftarrow U_1\rightarrow K\leftarrow U_2\rightarrow Y\), trong đó K đo trước A.

Giải thích vì sao một biến **được đo trước** không tự động là confounder.

### Bài B — Đảo chiều khi gộp nhóm

Từ bảng dữ liệu:

| C | A | n | x |
| --- | ---: | ---: | ---: |
| Quay lại | 1 | 20 | 12 |
| Quay lại | 0 | 80 | 40 |
| Mới | 1 | 80 | 16 |
| Mới | 0 | 20 | 2 |

1. Tính tỷ lệ chuyển đổi **gộp** của A=1 và A=0.
2. Tính chênh lệch tỷ lệ thô theo đơn vị **điểm phần trăm**.
3. Tính chênh lệch **trong từng tầng C**.
4. Vì sao hai kết quả có thể trái dấu?
5. Nếu chuẩn hóa theo cơ cấu quần thể đích **50% quay lại và 50% mới**, hãy tính hai tỷ lệ chuẩn hóa và chênh lệch.
6. Điều kiện nào cần có để coi chênh lệch chuẩn hóa là ước lượng ATE?

### Bài C — Propensity và IPW

1. Tính \(e(C=\text{quay lại})\) và \(e(C=\text{mới})\).
2. Viết trọng số \(w\) cho **bốn ô C×A** của bảng dữ liệu.
3. Tính số người **có trọng số** ở mỗi tầng trong hai nhóm A.
4. Tính tỷ lệ Y có trọng số của A=1 và A=0.
5. Nếu tại một nhóm C mới, \(P(A=1\mid C)=0\), vấn đề gì xảy ra cho việc ước lượng ATE toàn bộ quần thể đích?
6. Nếu propensity được ước lượng từ một mô hình sai, matching/weighting có còn tự bảo đảm không confounding không?

### Bài D — Chọn tập điều chỉnh

Trong một DAG giả định:

- C và L đều xảy ra trước A, có cạnh **C→A, C→Y, L→A, L→Y**.
- A có cạnh **A→Y** và **A→M→Y**.
- P trước A chỉ có **P→Y**, không tác động tới A.
- Có **A→S←Y**; S cho biết người dùng có trả lời khảo sát hay không.

Hãy:

1. Liệt kê các backdoor paths đơn giản.
2. Chọn tập điều chỉnh tối thiểu để chặn các đường ấy.
3. Có nên đưa M, P, S vào tập điều chỉnh **bắt buộc** không? Vì sao?
4. Nếu có thêm U→A và U→Y nhưng U không đo, tập trên còn đủ không?
5. Nếu P thật ra còn có cạnh P→A, cần cập nhật kết luận như thế nào?

### Bài E — Selection bias và báo cáo

Tình huống riêng: A và Y độc lập, mỗi biến nhị phân có xác suất giá trị 1 bằng 50%; S=1 nếu A=1 hoặc Y=1.

1. Tính \(P(Y=1\mid A=1)\) và \(P(Y=1\mid A=0)\) trên toàn quần thể.
2. Tính hai tỷ lệ ấy **trong nhóm được chọn S=1**.
3. S là loại nút nào, vì sao điều kiện hóa trên S làm phát sinh association?
4. Nếu dữ liệu thực tế chỉ có S=1, có nên báo chênh lệch trong mẫu ấy là tác động nhân quả của A?
5. Đề xuất ba bước để đánh giá selection bias hoặc cải thiện thiết kế thu thập dữ liệu.

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A:** (1) **C confounder**, điều chỉnh C nếu C đo được và đóng đường backdoor. (2) **M mediator**, không điều chỉnh nếu ước lượng total effect. (3) **S collider**, điều chỉnh/chọn mẫu theo S có thể mở association sai lệch. (4) **M vừa mediator trên A→M→Y vừa collider trên A→M←U→Y**; điều chỉnh M có thể chặn tác động gián tiếp và mở đường không nhân quả. (5) **K collider được đo trước A**, không nên điều chỉnh chỉ vì là biến baseline; đây có thể gây M-bias. Vai trò phải xét theo **đường trong DAG**, không phải nhãn cột hoặc thời điểm đo đơn độc.

**Bài B:** Nhóm A=1 có \(12+16=28\) thành công trên 100 người ⇒ **28%**. Nhóm A=0 có \(40+2=42\) trên 100 ⇒ **42%**. Chênh lệch thô **−14 điểm phần trăm**. Quay lại: **60%−50%=+10 điểm**; mới: **20%−10%=+10 điểm**. Hai nhóm A khác cơ cấu C (A=1 chủ yếu khách mới, A=0 chủ yếu khách quay lại), nên tổng gộp bị confounding theo C. Standardization 50/50: \(0,5\times60\%+0,5\times20\%=40\%\), \(0,5\times50\%+0,5\times10\%=30\%\), chênh **+10 điểm phần trăm**. Diễn giải ATE chỉ nếu **consistency, conditional exchangeability sau C, positivity, no interference phù hợp** và chất lượng đo/lấy mẫu đáp ứng; không suy ra nhân quả chỉ từ đảo chiều.

**Bài C:** \(e(\text{quay lại})=0,2\); \(e(\text{mới})=0,8\). Trọng số: quay lại/A=1 là **5**; quay lại/A=0 là **1,25**; mới/A=1 là **1,25**; mới/A=0 là **5**. Sau IPW, mỗi nhóm A có **100 đơn vị trọng số quay lại và 100 đơn vị mới**. Tỷ lệ A=1 \(=(12\times5+16\times1,25)/200=40\%\); A=0 \(=(40\times1,25+2\times5)/200=30\%\); chênh **+10 điểm**. Propensity bằng 0 ở một tầng làm **vi phạm positivity**, không thể suy ra đối chứng từ dữ liệu trong tầng ấy nếu không có ngoại suy; mô hình propensity sai/thiếu U không bảo đảm hết confounding.

**Bài D:** Các backdoor điển hình \(A\leftarrow C\rightarrow Y\) và \(A\leftarrow L\rightarrow Y\); **{C,L}** là tập chặn cả hai theo DAG đã cho. **M** là mediator, không điều chỉnh cho total effect. **P** chỉ là nguyên nhân của Y, không bắt buộc chặn backdoor; có thể tăng precision trong điều kiện phù hợp. **S** collider, điều chỉnh/chọn mẫu theo S có thể mở đường sai. Nếu có **U→A,U→Y** không đo, còn backdoor mở, {C,L} không đủ. Nếu P còn **P→A**, nó tạo backdoor \(A\leftarrow P\rightarrow Y\), nên cần cân nhắc điều chỉnh P hoặc tập khác chặn đường ấy, đồng thời kiểm tra positivity/measurement.

**Bài E:** Trước selection, cả hai tỷ lệ bằng **50%** vì A độc lập Y. Trong S=1, nhóm A=1 có Y=1 ở **50%**, còn nhóm A=0 chỉ được chọn khi Y=1, nên tỷ lệ **100%**; chênh quan sát **−50 điểm phần trăm**. **S là collider A→S←Y**; điều kiện hóa trên S mở đường. Không báo chênh ấy là tác động nhân quả. Các bước có thể làm: (i) giữ/log toàn bộ quần thể đủ điều kiện chứ không chỉ respondent; (ii) phân tích cơ chế selection theo A và các yếu tố tiền treatment; (iii) xây thiết kế theo dõi/randomization hoặc mô hình missingness/selection có giả định và sensitivity rõ; kiểm tra overlap và nguồn nhãn Y.

</details>

## Ghi nhớ

- **DAG biểu diễn giả định nhân quả**, không chứng minh nhân quả chỉ bằng hình vẽ.
- **Confounder** trên đường \(A\leftarrow C\rightarrow Y\) cần được chặn khi nhận diện total effect, nếu tập điều chỉnh và các giả định thích hợp.
- **Mediator** trên đường \(A\rightarrow M\rightarrow Y\) thuộc cơ chế của total effect; điều chỉnh M có thể làm đổi estimand và mở bias khi M cũng là collider.
- **Collider** trên đường \(A\rightarrow S\leftarrow Y\) thường chặn đường khi **không điều kiện**, nhưng điều chỉnh hoặc chọn mẫu theo S có thể **mở** đường sai.
- **Backdoor criterion** giúp chọn biến chặn mọi đường phi nhân quả bắt đầu bằng mũi tên vào A, với tập không chứa hậu duệ A trong phiên bản cổ điển.
- **Chênh lệch gộp có thể đảo chiều sau điều chỉnh**: ví dụ giả định cho **−14 điểm phần trăm thô**, **+10 điểm phần trăm sau chuẩn hóa C**; đây chưa là bằng chứng nhân quả nếu exchangeability còn nghi vấn.
- **Standardization/IPW** chỉ nhận diện ATE khi có những điều kiện như consistency, conditional exchangeability, positivity, đo lường đúng và xử lý phụ thuộc/chọn mẫu phù hợp.
- **Thêm nhiều biến không đồng nghĩa tốt hơn**. Biến có p-value đẹp, predictor mạnh hoặc được đo trước treatment vẫn có thể là collider hoặc biến không phù hợp estimand.
- Khi quyết định kinh doanh, phải công bố **quần thể đích, treatment, outcome, DAG giả định, tập điều chỉnh, các đường còn mở và độ nhạy với biến không đo được**.

Trước khi điều chỉnh một biến, hãy tự hỏi: **“Biến này đóng đường gây nhiễu nào trong DAG, hay vô tình chặn cơ chế tác động hoặc mở một đường sai lệch mới?”**
