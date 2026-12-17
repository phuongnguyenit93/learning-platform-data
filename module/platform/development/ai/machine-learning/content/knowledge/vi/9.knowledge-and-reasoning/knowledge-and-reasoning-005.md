# Suy diễn tiến và suy diễn lùi trên hệ luật

## 1. Vì sao hệ thống cần suy luận từ tri thức?

Giả sử một ứng dụng quản lý đơn hàng phải quyết định đơn nào đủ điều kiện gửi sang bộ phận đóng gói. Những dữ kiện ban đầu có thể là “đã thanh toán”, “còn hàng”, “địa chỉ hợp lệ”; còn quy trình nghiệp vụ có thể nêu luật: “Nếu đã thanh toán và còn hàng thì đơn có thể đóng gói”. Từ dữ kiện và luật, hệ thống có thể suy ra kết luận mới mà không cần lưu sẵn mọi kết luận trong cơ sở dữ liệu.

Đây là nội dung của chương **Tri thức và suy luận** trong mô-đun **AI_MACHINE_LEARNING**. Mô-đun hướng tới việc chuyển bài toán thực tế thành bài toán **tìm kiếm, suy luận hoặc học máy**, bên cạnh chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Trong bài này, ta tập trung vào cách biến các quy tắc đã biết thành kết luận có thể giải thích và kiểm tra. Các thuật toán ở đây **không học ra quy tắc từ dữ liệu**; chúng sử dụng những sự kiện và quy tắc được cung cấp để suy luận.

Hai chiến lược chính là:

- **Suy diễn tiến (forward chaining)**: xuất phát từ những sự kiện đã biết, lần lượt kích hoạt các luật có tiền đề đúng để sinh sự kiện mới.
- **Suy diễn lùi (backward chaining)**: xuất phát từ một mục tiêu cần chứng minh, tìm những luật có thể tạo ra mục tiêu ấy, rồi kiểm tra các tiền đề của chúng.

Sau khi học, bạn có thể biểu diễn một hệ luật Horn đơn giản, thực hiện từng bước hai kiểu suy diễn, đọc vết chứng minh, so sánh chi phí giữa hai cách và xử lý các tình huống như nhiều quy tắc dẫn đến cùng kết luận, thiếu dữ kiện hoặc vòng lặp suy luận.

## 2. Thành phần cơ bản của một hệ luật

### 2.1. Sự kiện, luật và cơ sở tri thức

Một **sự kiện (fact)** là một mệnh đề được hệ thống chấp nhận là đúng trong phạm vi tri thức hiện tại. Ví dụ:

- **paid**: đơn đang xét đã thanh toán.
- **stocked**: mặt hàng của đơn đang xét đủ tồn kho.
- **address_valid**: địa chỉ giao nhận đã được xác nhận hợp lệ.
- **express**: đơn sử dụng dịch vụ giao ưu tiên.

Một **luật (rule)** biểu diễn quan hệ suy ra:

\[
A_1\land A_2\land\cdots\land A_k\ \longrightarrow\ B.
\]

Các \(A_i\) là **tiền đề**, \(B\) là **kết luận**; ký hiệu \(\land\) có nghĩa **và**. Luật chỉ phát sinh \(B\) khi tất cả tiền đề đều đã được chứng minh đúng.

Chẳng hạn:

\[
\mathrm{paid}\land\mathrm{stocked}
\longrightarrow\mathrm{packable}.
\]

Nghĩa là nếu đơn đã thanh toán **và** còn hàng thì có thể chuyển sang đóng gói. Luật không khẳng định chiều ngược lại: từ **packable** không được tự suy ra **paid** nếu không có luật hoặc dữ kiện bổ sung.

**Cơ sở tri thức (knowledge base, KB)** là tập các sự kiện và luật. **Bộ máy suy diễn (inference engine)** áp dụng luật lên dữ kiện để trả lời câu hỏi.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Sự kiện | Mệnh đề được cung cấp trực tiếp hoặc đã chứng minh | **paid** |
| Tiền đề | Điều kiện cần để áp dụng luật | **paid** và **stocked** |
| Kết luận | Sự kiện mới được suy ra | **packable** |
| Cơ sở tri thức | Tập sự kiện và luật | Bộ luật về xử lý đơn hàng |
| Truy vấn/mục tiêu | Mệnh đề muốn biết có suy ra được không | **priority_dispatch?** |
| Vết chứng minh | Chuỗi luật và dữ kiện hỗ trợ kết luận | R1, R2, R3 cùng các fact đầu vào |

Để giữ ví dụ dễ tính bằng tay, ta dùng **logic mệnh đề**: mỗi tên như **paid** hay **packable** là một mệnh đề nhị trị về *một đơn hàng đang xét*. Sang hệ luật có biến và đối tượng, ta có thể viết các sự kiện có tham số như **paid(order_42)**.

### 2.2. Luật Horn xác định và phạm vi của thuật toán

Bài học dùng **luật Horn xác định (definite Horn rules)**: đầu luật có đúng một kết luận nguyên tử dương, thân luật là phép hội của không hoặc nhiều nguyên tử dương. Một sự kiện có thể xem là luật có thân rỗng.

Ví dụ:

\[
A\land B\to C
\]

tương đương mệnh đề logic:

\[
\neg A\lor\neg B\lor C.
\]

Trong hệ luật xác định, ta không dùng điều kiện phủ định mặc định như “nếu **không tìm thấy** phản đối thì cho phép”, không dùng phép tuyển trong thân theo nghĩa luật một bước, và không tự suy ra kết quả xác suất. Những dạng luật phủ định, ưu tiên, ngoại lệ hay bất định có ngữ nghĩa riêng, cần xử lý bổ sung.

Nếu cùng kết luận \(C\) có hai luật:

\[
A\land B\to C,\qquad D\to C,
\]

thì **một trong hai luật được chứng minh đủ** để suy ra \(C\). Đây là phép **hoặc giữa các phương án chứng minh**; bên trong mỗi luật vẫn là phép **và giữa các tiền đề**.

### 2.3. Đúng, chưa biết và sai là các khái niệm khác nhau

Nếu KB không có sự kiện **warehouse_ack** và không có luật suy ra nó, ta **chưa chứng minh được** **warehouse_ack**. Điều đó **không đồng nghĩa** đã chứng minh mệnh đề “không có xác nhận kho”.

Trong cách diễn giải **thế giới mở (open-world)**, sự kiện vắng mặt là **chưa biết**. Một số cơ sở dữ liệu và ứng dụng dùng **giả định thế giới đóng (closed-world assumption)**, xem dữ kiện không xuất hiện là sai trong phạm vi đã quy định. Hai cách tiếp cận tạo kết luận khác nhau và phải được thiết kế rõ.

Trong phần chính của bài, khi một mục tiêu không thể suy ra từ các luật và dữ kiện đã cho, ta nói **“chưa chứng minh được từ KB”**, không nói mục tiêu đó sai ngoài đời.

## 3. Tình huống xuyên suốt: hệ luật xử lý đơn hàng

Giả sử chúng ta đang đánh giá **một đơn hàng cụ thể**, với các sự kiện ban đầu:

\[
F_0=\{
\mathrm{paid},\ \mathrm{stocked},\ \mathrm{address\_valid},\
\mathrm{express}
\}.
\]

Các tên mệnh đề trong ví dụ được hiểu như sau:

| Mệnh đề | Ý nghĩa |
| --- | --- |
| **paid** | Đơn đã thanh toán |
| **stocked** | Hàng của đơn hiện đủ tồn kho |
| **address_valid** | Địa chỉ đã được xác thực |
| **express** | Khách chọn dịch vụ giao ưu tiên |
| **vip** | Khách có chế độ ưu tiên riêng |
| **packable** | Đơn có thể đóng gói |
| **shippable** | Đơn đủ điều kiện giao đi |
| **priority_dispatch** | Đơn thuộc diện ưu tiên xử lý xuất kho |
| **notify_ops** | Cần thông báo bộ phận vận hành |
| **verified_order** | Đã xác minh hai điều kiện thanh toán và địa chỉ |
| **warehouse_ack** | Kho đã xác nhận tiếp nhận |
| **dispatched** | Đơn đủ cơ sở để ghi nhận đã chuyển sang trạng thái xuất kho trong ví dụ |

Tập luật:

| Mã luật | Tiền đề | Kết luận |
| --- | --- | --- |
| R1 | **paid** và **stocked** | **packable** |
| R2 | **packable** và **address_valid** | **shippable** |
| R3 | **shippable** và **express** | **priority_dispatch** |
| R4 | **shippable** và **vip** | **priority_dispatch** |
| R5 | **shippable** | **notify_ops** |
| R6 | **paid** và **address_valid** | **verified_order** |
| R7 | **notify_ops** và **warehouse_ack** | **dispatched** |

Đây là **mô hình giả định để học suy luận**, không phải quy định vận hành áp dụng cho mọi doanh nghiệp. Trong hệ thống thực tế, những điều kiện như thanh toán hoàn, khóa đơn, xác nhận kho hay thay đổi tồn kho có thể đòi hỏi trạng thái và luật chi tiết hơn.

Quan hệ chính được minh họa:

~~~mermaid
flowchart TD
    P["paid"] --> R1["R1: AND"]
    S["stocked"] --> R1
    R1 --> PK["packable"]
    PK --> R2["R2: AND"]
    AD["address_valid"] --> R2
    R2 --> SH["shippable"]
    SH --> R3["R3: AND"]
    EX["express"] --> R3
    R3 --> PRI["priority_dispatch"]
    SH --> R4["R4: AND"]
    VIP["vip"] --> R4
    R4 --> PRI
    SH --> R5["R5"]
    R5 --> N["notify_ops"]
~~~

Các nút **R1, R2, R3, R4** trong sơ đồ biểu diễn phép **và** giữa các tiền đề. Hai đường **R3** hoặc **R4** cùng dẫn tới **priority_dispatch**, nên đây là hai lựa chọn chứng minh **hoặc**. Mục tiêu của suy diễn là xác định kết luận nào được hỗ trợ bởi các dữ kiện ban đầu và các luật trên.

## 4. Suy diễn tiến: bắt đầu từ dữ kiện đã biết

### 4.1. Ý tưởng và phép cập nhật

**Suy diễn tiến** là chiến lược *data-driven*: từ tập dữ kiện đang biết \(F\), tìm luật mà **tất cả tiền đề** đều thuộc \(F\), rồi bổ sung kết luận nếu chưa có.

Với tập luật \(R\), có thể định nghĩa toán tử:

\[
T_R(F)=F\cup
\{B\mid (A_1\land\cdots\land A_k\to B)\in R,
\{A_1,\ldots,A_k\}\subseteq F\}.
\]

Bắt đầu từ \(F_0\), tạo các tập:

\[
F_{i+1}=T_R(F_i).
\]

Mỗi lần suy diễn, \(F_i\subseteq F_{i+1}\). Khi không có kết luận mới:

\[
F_{i+1}=F_i=F^\ast.
\]

Tập \(F^\ast\) là **điểm cố định (fixed point)** của quá trình suy diễn. Với hệ luật Horn xác định, hữu hạn và các mệnh đề nguyên tử hữu hạn, quá trình sẽ dừng; tập kết quả là tập kết luận dương suy ra được từ KB theo ngữ nghĩa mô hình tối thiểu.

### 4.2. Tính tay từng vòng trên hệ luật đơn hàng

Ban đầu:

\[
F_0=\{
\mathrm{paid},\mathrm{stocked},\mathrm{address\_valid},
\mathrm{express}
\}.
\]

Trong bảng dưới, **mỗi vòng chỉ dùng những sự kiện đã biết ở đầu vòng**. Những kết luận tạo trong cùng vòng sẽ được sử dụng từ vòng tiếp theo; đây là cách trình bày để vết suy luận dễ kiểm tra.

| Vòng | Luật được kích hoạt nhờ tập hiện có | Sự kiện mới được thêm |
| --- | --- | --- |
| 0 | Khởi tạo | **paid**, **stocked**, **address_valid**, **express** |
| 1 | R1, R6 | **packable**, **verified_order** |
| 2 | R2 | **shippable** |
| 3 | R3, R5 | **priority_dispatch**, **notify_ops** |
| 4 | Không có luật sinh sự kiện mới | Dừng tại \(F^\ast\) |

Vậy:

\[
F^\ast=F_0\cup
\{
\mathrm{packable},\mathrm{verified\_order},
\mathrm{shippable},\mathrm{priority\_dispatch},
\mathrm{notify\_ops}
\}.
\]

Các luật R4 và R7 **chưa được kích hoạt** vì không biết **vip** hoặc **warehouse_ack**. Ta không kết luận **dispatched**. Suy diễn tiến phù hợp nếu hệ thống cần **cập nhật mọi kết luận** có thể suy ra từ một tập sự kiện mới, chẳng hạn xây bảng trạng thái của hàng nghìn đơn hàng theo cùng một tập luật.

### 4.3. Thuật toán đơn giản

~~~text
FORWARD_CHAIN(facts, rules):
    known = set(facts)

    repeat:
        new_facts = empty set
        for each (premises -> conclusion) in rules:
            if every premise is in known:
                if conclusion is not in known:
                    add conclusion to new_facts
        if new_facts is empty:
            return known
        known = known union new_facts
~~~

Cần có bước **loại trùng**: nếu một luật được kích hoạt nhiều lần và tiếp tục sinh cùng sự kiện, thuật toán không nên bổ sung dữ kiện trùng hoặc lặp mãi. Khi cần giải thích kết luận, lưu thêm thông tin **luật nào đã được dùng và những tiền đề nào hỗ trợ**.

### 4.4. Cơ chế agenda để xử lý hiệu quả hơn

Việc quét lại **mọi luật sau mỗi vòng** rất dễ hiểu nhưng có thể tốn kém. Một bộ máy suy diễn tiến thực tế thường dùng:

- **Agenda**: hàng đợi các sự kiện mới được xác nhận.
- **Bộ đếm tiền đề chưa thỏa** của từng luật.
- **Chỉ mục tiền đề → luật liên quan** để biết khi sự kiện mới đến thì cần kiểm tra luật nào.
- **Tập kết luận đã biết** để ngăn thêm trùng.

Khi mọi tiền đề của một luật đều đã đúng, kết luận được đưa vào agenda nếu chưa biết. Với hệ luật Horn mệnh đề hữu hạn và cấu trúc dữ liệu thích hợp, mỗi tiền đề có thể được xử lý theo số lần xuất hiện thay vì liên tục quét toàn bộ luật. Cần phân biệt **ý tưởng thuật toán tối ưu** này với mã minh họa quét luật ở phần thực hành.

## 5. Suy diễn lùi: bắt đầu từ mục tiêu cần chứng minh

### 5.1. Ý tưởng

**Suy diễn lùi** là chiến lược *goal-driven*: ta bắt đầu với câu hỏi cần trả lời và tìm các luật có **kết luận trùng mục tiêu**.

Để chứng minh một mục tiêu \(G\):

1. Nếu \(G\) là sự kiện trong KB, mục tiêu được chứng minh.
2. Nếu không, tìm những luật có đầu là \(G\).
3. Với mỗi luật ứng viên, thử chứng minh **tất cả tiền đề** của luật (các mục tiêu con).
4. Nếu chứng minh được toàn bộ tiền đề của **một luật**, suy ra \(G\).
5. Nếu một luật thất bại, thử luật khác có cùng kết luận. Nếu tất cả không thành công, mục tiêu **chưa chứng minh được** từ KB theo cơ chế đang dùng.

Đây là cấu trúc **AND/OR**:

- **AND**: trong một luật, phải chứng minh mọi tiền đề.
- **OR**: có thể chọn một trong các luật khác nhau cùng sinh một kết luận.

### 5.2. Truy vết mục tiêu priority_dispatch

Mục tiêu là:

\[
\mathrm{priority\_dispatch}\ ?
\]

Tìm được hai luật cùng đầu **priority_dispatch**: R3 và R4. Thử R3 trước:

\[
\mathrm{priority\_dispatch}
\ \Leftarrow\
\mathrm{shippable}\land\mathrm{express}.
\]

**express** là sự kiện đã biết. Còn **shippable** cần dùng R2:

\[
\mathrm{shippable}
\ \Leftarrow\
\mathrm{packable}\land\mathrm{address\_valid}.
\]

**address_valid** có sẵn. **packable** dùng R1:

\[
\mathrm{packable}
\ \Leftarrow\
\mathrm{paid}\land\mathrm{stocked}.
\]

Cả **paid** và **stocked** đều nằm trong \(F_0\). Vậy:

~~~mermaid
flowchart TD
    Q["Mục tiêu: priority_dispatch"] --> R3["Thử R3: AND"]
    R3 --> S["shippable?"]
    R3 --> E["express ✓"]
    S --> R2["R2: AND"]
    R2 --> P["packable?"]
    R2 --> A["address_valid ✓"]
    P --> R1["R1: AND"]
    R1 --> PAY["paid ✓"]
    R1 --> STOCK["stocked ✓"]
~~~

Chuỗi chứng minh có thể trình bày từ dữ kiện đến kết luận:

\[
\begin{aligned}
&\mathrm{paid}\land\mathrm{stocked}
\xRightarrow{R1}\mathrm{packable},\\
&\mathrm{packable}\land\mathrm{address\_valid}
\xRightarrow{R2}\mathrm{shippable},\\
&\mathrm{shippable}\land\mathrm{express}
\xRightarrow{R3}\mathrm{priority\_dispatch}.
\end{aligned}
\]

Mục tiêu được **chứng minh thành công**. Không cần suy diễn mọi kết luận khác như **verified_order** hay **notify_ops**, vì chúng không hỗ trợ câu hỏi này.

### 5.3. Điều gì xảy ra nếu một nhánh thất bại?

Nếu thử R4 trước:

\[
\mathrm{priority\_dispatch}
\ \Leftarrow\
\mathrm{shippable}\land\mathrm{vip}.
\]

Ta chứng minh được **shippable**, nhưng không có **vip** và không có luật nào sinh **vip**. Do đó nhánh R4 thất bại. Tuy nhiên vẫn còn R3, và R3 chứng minh được mục tiêu. **Không được kết luận thất bại chỉ vì một nhánh không chứng minh được.**

Nếu truy vấn **dispatched**, R7 yêu cầu:

\[
\mathrm{notify\_ops}\land\mathrm{warehouse\_ack}.
\]

Có thể chứng minh **notify_ops** qua R5, R2 và R1; nhưng **warehouse_ack** chưa có chứng cứ. Do đó từ KB hiện tại **chưa suy ra được dispatched**. Nếu bổ sung sự kiện **warehouse_ack**, quá trình suy luận có thể chứng minh **dispatched** bằng R7.

### 5.4. Giả mã truy vấn theo mục tiêu

~~~text
BACKWARD_PROVE(goal, facts, rules, active_goals):
    if goal is in facts:
        return SUCCESS

    if goal is already in active_goals:
        return FAILURE_OF_THIS_BRANCH  # Tránh vòng lặp trực tiếp

    for each rule (premises -> goal):
        all_ok = true
        for each premise in premises:
            if BACKWARD_PROVE(premise, facts, rules,
                              active_goals union {goal}) fails:
                all_ok = false
                break

        if all_ok:
            return SUCCESS

    return FAILURE
~~~

Đây là sơ đồ cho **hệ Horn mệnh đề hữu hạn, suy diễn chỉ có sự kiện dương**. Dấu hiệu mục tiêu đang nằm trên đường chứng minh ngăn vòng lặp vô nghĩa; nó chỉ từ chối **nhánh chứng minh hiện tại**, không được đánh dấu mục tiêu vĩnh viễn là sai. Một luật khác hoặc một đường chứng minh khác vẫn có thể thành công.

Trong triển khai có biến, cần thêm **hợp nhất (unification)**, quản lý phép thế và thường cần cơ chế ghi nhớ kết quả (*tabling/memoization*) để tránh tính lại các mục tiêu lặp. Phần code ở dưới cố ý giới hạn ở logic mệnh đề.

## 6. So sánh suy diễn tiến và suy diễn lùi

| Khía cạnh | Suy diễn tiến | Suy diễn lùi |
| --- | --- | --- |
| Điểm xuất phát | Các sự kiện đã biết | Một truy vấn/mục tiêu |
| Cách suy luận | Kích hoạt luật có tiền đề đã thỏa để sinh kết luận | Tìm luật kết luận mục tiêu, rồi kiểm các tiền đề |
| Xu hướng | **Dựa trên dữ liệu** (*data-driven*) | **Dựa trên mục tiêu** (*goal-driven*) |
| Dạng xử lý | Mở rộng dần tập sự kiện đến điểm cố định hoặc khi đạt đích cần quan tâm | Mở rộng các mục tiêu con và thử các phương án chứng minh |
| Phù hợp khi | Nhiều sự kiện mới, cần cập nhật nhiều kết luận | Chỉ có ít câu hỏi rõ ràng trong một KB lớn |
| Có thể lãng phí ở đâu | Suy ra các kết luận không liên quan đến truy vấn | Tính lại mục tiêu con, thử nhiều luật thất bại |
| Cách tăng tốc | Agenda, chỉ mục tiền đề, đếm điều kiện chưa thỏa | Chỉ mục theo đầu luật, memoization, tabling, thứ tự mục tiêu |
| Giải thích | Lưu luật và tiền đề đã kích hoạt | Lưu cây chứng minh từ mục tiêu xuống sự kiện |

Với tập luật Horn xác định mệnh đề hữu hạn, khi cả hai thuật toán được thực hiện đúng và đầy đủ, chúng có cùng khả năng trả lời **mục tiêu dương có suy ra được từ KB hay không**. Khác biệt chủ yếu nằm ở chiến lược khám phá và lượng công việc phải làm.

### 6.1. Chọn chiến lược theo nhu cầu nghiệp vụ

- **Ví dụ suy diễn tiến:** Cập nhật hệ thống trạng thái kho hàng mỗi khi có sự kiện “đã thanh toán”, “đủ hàng” hoặc “xác nhận kho” và muốn biết mọi trạng thái suy ra được.
- **Ví dụ suy diễn lùi:** Một nhân viên hỏi “đơn này có đủ điều kiện ưu tiên xuất kho không?” và cần đường giải thích đúng cho một đơn cụ thể.
- **Ví dụ kết hợp:** Duy trì tập sự kiện suy ra thường dùng bằng suy diễn tiến; với yêu cầu ít gặp, thực hiện truy vấn suy diễn lùi trên tập kết quả đã vật chất hóa.

Đừng chọn phương pháp chỉ vì một phương pháp được gọi là “nhanh hơn”. Tốc độ phụ thuộc số lượng dữ kiện, luật, truy vấn, mức lặp mục tiêu con, cấu trúc chỉ mục và cách cập nhật KB.

## 7. Cài đặt minh họa bằng Python chuẩn

Dưới đây là chương trình Python tự chứa, không dùng thư viện bên ngoài. Nó biểu diễn mỗi luật dưới dạng bộ **(mã luật, danh sách tiền đề, kết luận)** và triển khai cả hai phương pháp cho hệ Horn **mệnh đề**. Các tên mệnh đề ở đây là chuỗi ký tự, không có biến cần hợp nhất.

~~~python
# Moi luat: (ma, cac tien de, ket luan)
rules = [
    ("R1", ("paid", "stocked"), "packable"),
    ("R2", ("packable", "address_valid"), "shippable"),
    ("R3", ("shippable", "express"), "priority_dispatch"),
    ("R4", ("shippable", "vip"), "priority_dispatch"),
    ("R5", ("shippable",), "notify_ops"),
    ("R6", ("paid", "address_valid"), "verified_order"),
    ("R7", ("notify_ops", "warehouse_ack"), "dispatched"),
]

initial_facts = {
    "paid", "stocked", "address_valid", "express",
}


def forward_chain(facts, rules):
    """Tinh diem co dinh, moi vong chi dung facts co o dau vong."""
    known = set(facts)
    trace = []
    round_index = 0

    while True:
        # Dict giu ket luan moi va mot luat giai thich ket luan do.
        newly_derived = {}

        for rule_id, premises, conclusion in rules:
            if (conclusion not in known
                    and conclusion not in newly_derived
                    and all(p in known for p in premises)):
                newly_derived[conclusion] = (rule_id, premises)

        if not newly_derived:
            return known, trace

        round_index += 1
        for conclusion, (rule_id, premises) in newly_derived.items():
            known.add(conclusion)
            trace.append((round_index, rule_id, conclusion))


def backward_prove(goal, facts, rules, active=()):
    """Tra ve (co_chung_minh, cac_buoc); chong chu trinh theo nhanh."""
    if goal in facts:
        return True, [f"FACT: {goal}"]

    if goal in active:
        return False, []

    for rule_id, premises, conclusion in rules:
        if conclusion != goal:
            continue

        evidence = []
        all_proved = True

        for premise in premises:
            ok, subproof = backward_prove(
                premise, facts, rules, active + (goal,)
            )
            if not ok:
                all_proved = False
                break
            evidence.extend(subproof)

        if all_proved:
            antecedents = " & ".join(premises) or "TRUE"
            evidence.append(f"{rule_id}: {antecedents} -> {goal}")
            return True, evidence

    return False, []


known, forward_trace = forward_chain(initial_facts, rules)
print("Forward facts:", sorted(known))
print("Forward trace (round, rule, conclusion):")
for entry in forward_trace:
    print(entry)

for query in ("priority_dispatch", "dispatched"):
    ok, proof = backward_prove(query, initial_facts, rules)
    print("Query:", query, "provable:", ok)
    if ok:
        for step in proof:
            print("  ", step)
~~~

**Kết quả chính cần quan sát:**

- Suy diễn tiến bổ sung **packable** và **verified_order** ở vòng 1, **shippable** ở vòng 2, **priority_dispatch** và **notify_ops** ở vòng 3; sau đó dừng vì không có dữ kiện mới.
- Truy vấn lùi **priority_dispatch** trả **True**: có thể chứng minh từ R3, R2, R1 và bốn dữ kiện cần thiết.
- Truy vấn lùi **dispatched** trả **False** theo nghĩa **“không chứng minh được từ KB đã cung cấp”**, vì thiếu chứng cứ **warehouse_ack**.

**Giới hạn có chủ ý của ví dụ:** đây là một trình suy luận giáo dục cho các mệnh đề dương, luật hữu hạn và các giá trị logic đúng/sai. Nó chưa hỗ trợ điều kiện số học, biến, ràng buộc thời gian, sự kiện thay đổi liên tục, luật phủ định, giải quyết xung đột hay xác suất. Hàm suy diễn lùi quét toàn bộ luật để tìm đầu phù hợp; với KB lớn, nên xây chỉ mục theo kết luận trước khi gọi.

### 7.1. Kiểm tra tính đúng đắn của kết quả

Đừng chỉ nhìn một truy vấn thành công. Cần kiểm tra ít nhất:

| Tình huống kiểm tra | Kết quả mong đợi |
| --- | --- |
| Truy vấn một fact ban đầu như **paid** | Chứng minh thành công ngay, không cần dùng luật |
| Truy vấn **packable** | Thành công bằng R1 |
| Truy vấn **priority_dispatch** | Thành công bằng R3 dù **vip** không có |
| Truy vấn **dispatched** khi chưa có **warehouse_ack** | Chưa chứng minh được |
| Bổ sung **warehouse_ack**, truy vấn lại **dispatched** | Thành công bằng R7, R5, R2, R1 |
| Thêm một luật tự lặp **packable → packable** | Không được lặp vô hạn, vẫn có thể dùng R1 để chứng minh |
| Hai luật cùng suy ra **priority_dispatch** | Tập sự kiện suy diễn tiến chỉ chứa kết luận một lần |

Trong sản phẩm thật, cũng cần kiểm tra việc cập nhật lại KB khi các fact bị thu hồi và kiểm tra những kết luận phụ thuộc vào fact cũ.

## 8. Tính đúng đắn, tính đầy đủ và điểm cố định

### 8.1. Hai yêu cầu của bộ suy diễn

- **Đúng đắn (soundness)**: mọi kết luận bộ máy suy diễn cho là chứng minh được thực sự được suy ra bởi sự kiện và luật theo ngữ nghĩa đã chọn.
- **Đầy đủ (completeness)**: mọi kết luận thuộc loại đang xét mà KB suy ra được đều có thể được bộ máy suy diễn tìm thấy, nếu chạy đến hoàn tất với chiến lược thích hợp.

Với KB gồm các **luật Horn xác định mệnh đề và số nguyên tử hữu hạn**, suy diễn tiến đến điểm cố định là đúng đắn và đầy đủ cho các hệ quả nguyên tử dương. Suy diễn lùi tìm kiếm công bằng, không bỏ sót lựa chọn chứng minh hợp lệ, cũng có thể chứng minh cùng tập hệ quả. Các phát biểu này dựa trên giả định hữu hạn và luật Horn xác định; không tự động áp dụng cho hệ luật có phủ định tùy ý hoặc các phép tạo đối tượng vô hạn.

### 8.2. Vì sao suy diễn tiến dừng trong trường hợp hữu hạn?

Giả sử toàn KB có \(N\) mệnh đề nguyên tử khác nhau. Mỗi vòng tiến hoặc thêm ít nhất một mệnh đề chưa có, hoặc dừng. Do không xóa mệnh đề và không thêm trùng, sau tối đa \(N-|F_0|\) vòng **có bổ sung** (trong trường hợp xấu thêm một mệnh đề mỗi vòng), quá trình phải đạt điểm cố định. Sau đó có thể cần một lần kiểm tra nữa để xác nhận không còn kết luận mới.

Kết quả không phụ thuộc thứ tự kích hoạt luật, nếu **không bỏ sót luật**, tiếp tục cho đến điểm cố định và không có các hiệu ứng phụ thay đổi ngữ nghĩa. Tuy nhiên **thứ tự của vết chứng minh** và chi phí thực thi có thể khác nhau.

### 8.3. Nhiều chứng minh và tính giải thích được

Nếu một kết luận có thể được chứng minh bằng nhiều đường, một bộ máy có thể trả về **chứng minh đầu tiên** được tìm thấy. Điều này đủ để chứng minh hệ quả, nhưng chưa phải liệt kê tất cả lý do.

Nếu người dùng cần biết “có bao nhiêu cơ sở để ưu tiên đơn?” hoặc cần kiểm toán, hệ thống phải lưu nhiều chứng minh hoặc thông tin **provenance**. Cần phân biệt:

- **Có thể suy ra kết luận không?** — câu hỏi logic.
- **Kết luận được hỗ trợ bởi những fact và luật nào?** — câu hỏi giải thích/truy vết.
- **Quy tắc có còn hiệu lực theo thời gian hoặc chính sách mới không?** — câu hỏi quản trị tri thức.

Một kết luận đúng trong mô hình logic vẫn có thể **không phù hợp ngoài đời** nếu dữ kiện sai, quy tắc lỗi thời hoặc thiếu điều kiện nghiệp vụ.

## 9. Từ logic mệnh đề tới hệ luật có biến

### 9.1. Vì sao cần biến?

Hệ thống có hàng nghìn đơn hàng không nên tạo riêng một bản luật cho từng đơn. Ta có thể dùng biến:

\[
\mathrm{paid}(o)\land\mathrm{stocked}(o)
\longrightarrow\mathrm{packable}(o).
\]

Ví dụ sự kiện:

\[
\mathrm{paid}(\mathrm{order42}),\quad
\mathrm{stocked}(\mathrm{order42}).
\]

Với phép thế \(o=\mathrm{order42}\), ta suy ra:

\[
\mathrm{packable}(\mathrm{order42}).
\]

Quá trình tìm phép thế phù hợp giữa một mẫu và một sự kiện gọi là **hợp nhất (unification)** hoặc khớp mẫu tùy hệ quy chiếu. Trong logic vị từ/Datalog, hệ luật có thể chứa quan hệ với nhiều đối số và biến liên kết.

### 9.2. Ví dụ suy diễn quan hệ tổ tiên

Giả sử có các sự kiện:

\[
\mathrm{parent}(\mathrm{An},\mathrm{Binh}),\qquad
\mathrm{parent}(\mathrm{Binh},\mathrm{Chi}).
\]

Các luật:

\[
\mathrm{parent}(x,y)\to\mathrm{ancestor}(x,y),
\]

\[
\mathrm{parent}(x,z)\land\mathrm{ancestor}(z,y)
\to\mathrm{ancestor}(x,y).
\]

Suy diễn tiến có thể suy ra **ancestor(An,Binh)**, **ancestor(Binh,Chi)** rồi **ancestor(An,Chi)**. Suy diễn lùi với mục tiêu **ancestor(An,Chi)** tìm luật thứ hai, đặt \(x=\mathrm{An}\), \(y=\mathrm{Chi}\), rồi giải các mục tiêu con **parent(An,z)** và **ancestor(z,Chi)**; một nhánh phù hợp là \(z=\mathrm{Binh}\).

Ở đây, giá trị của biến phải **nhất quán trên cùng một luật**. Không được lấy **parent(An,Binh)** và **ancestor(Chi,...)** rồi thay một biến bằng hai đối tượng khác nhau để tạo kết luận không hợp lệ.

### 9.3. Khả năng mở rộng và an toàn

Trong Datalog cơ bản, tập dữ kiện và miền hằng số hữu hạn, luật không tạo hằng mới bằng các **hàm sinh đối tượng**, và các biến xuất hiện trong đầu luật được ràng buộc thích hợp bởi thân luật. Với các điều kiện thường dùng ấy, số sự kiện nền có thể suy ra là hữu hạn nên việc đạt điểm cố định có cơ sở.

Nếu thêm hàm tạo đối tượng lồng nhau không giới hạn, suy luận có thể sinh vô hạn biểu thức. Nếu thêm phủ định, phép gom nhóm, so sánh thời gian hoặc giá trị số, cần xác định ngữ nghĩa rõ ràng, thứ tự áp dụng và các ràng buộc an toàn. Đừng chuyển nguyên kết luận về tính đầy đủ và dừng của Horn mệnh đề sang mọi ngôn ngữ luật.

## 10. Chu trình, phủ định và dữ kiện thay đổi

### 10.1. Chu trình giữa các luật

Ví dụ:

\[
A\to B,\qquad B\to A.
\]

Nếu không có **A** hoặc **B** trong dữ kiện ban đầu và không có cách khác chứng minh chúng, chu trình này **không tự sinh ra A hay B**. Suy diễn tiến dừng ngay vì không có luật đủ tiền đề.

Suy diễn lùi ngây thơ có thể lặp vô hạn khi hỏi **A**: A cần B, B cần A, rồi lại A... Vì vậy phải phát hiện mục tiêu đang xuất hiện trong **nhánh chứng minh hiện tại** hoặc dùng cơ chế tabling. Nếu đồng thời có fact **B**, mục tiêu **A** có thể chứng minh được; chặn chu trình không được làm mất nhánh thành công khác.

### 10.2. Phủ định và ngoại lệ

Quy tắc nghiệp vụ như “nếu chưa bị từ chối thì duyệt đơn” không tương đương một luật Horn xác định dương, bởi **không thấy dữ kiện bị từ chối** khác với **đã xác nhận không bị từ chối**.

Một cách đơn giản là tạo sự kiện dương đã xác nhận, ví dụ:

\[
\mathrm{paid}\land\mathrm{stocked}\land\mathrm{not\_blocked\_verified}
\to\mathrm{eligible}.
\]

Ở đây **not_blocked_verified** là một sự kiện **được xác minh rõ ràng**, không phải phép phủ định tự động do thiếu **blocked**. Nếu hệ thống muốn dùng *negation as failure* (“không chứng minh được blocked thì coi là không blocked”), phải công bố giả định thế giới đóng và kiểm soát các quy tắc phụ thuộc phủ định. Suy diễn tiến thuần dương có tính đơn điệu, còn phủ định kiểu thất bại thường có thể làm mất kết luận khi KB nhận thêm dữ kiện.

### 10.3. Thêm dữ kiện và thu hồi dữ kiện

Với luật Horn dương, **thêm dữ kiện** không làm mất kết luận cũ (*monotonicity*). Nhưng trong ứng dụng thực tế, dữ kiện có thể hết hiệu lực: ví dụ thanh toán bị hoàn lại hoặc kho hết hàng.

Khi **thu hồi** một fact, không thể chỉ xóa fact đó khỏi tập đã biết rồi giữ mọi kết luận suy ra trước đó. Các kết luận phụ thuộc vào fact bị thu hồi có thể không còn được chứng minh; hệ thống phải **tính lại điểm cố định từ dữ liệu gốc** hoặc sử dụng cơ chế duy trì kết luận có phụ thuộc (*truth maintenance/incremental maintenance*).

Nếu một kết luận có **nhiều chứng minh**, việc mất một chứng minh không nhất thiết làm mất kết luận: phải kiểm tra còn chứng minh hợp lệ nào khác hay không.

## 11. Ứng dụng thực tế và liên hệ với học máy

### 11.1. Khi nào hệ luật phù hợp?

Suy diễn theo luật phù hợp với những tình huống có điều kiện rõ, có thể phát biểu bằng logic và cần giải thích:

- Kiểm tra điều kiện hồ sơ trước khi chuyển sang bước tiếp theo.
- Cấu hình quyền truy cập được định nghĩa bởi các điều kiện có kiểm soát.
- Suy ra trạng thái quy trình từ sự kiện đã xác thực.
- Hỗ trợ chẩn đoán kỹ thuật từ triệu chứng và quy tắc chuyên gia, nếu các luật phản ánh đúng quan hệ được chấp nhận.

Một hệ luật tốt nên phân biệt **sự kiện đã xác thực**, **quy tắc suy luận**, **truy vấn**, và **hành động được phép thực hiện**. Việc suy ra “đủ điều kiện” không tự động có nghĩa hệ thống nên thực hiện hành động không thể đảo ngược; hành động còn cần kiểm tra chính sách và trạng thái thực tế.

### 11.2. Suy luận, tìm kiếm và học máy khác nhau thế nào?

| Hướng tiếp cận | Câu hỏi chính | Đầu vào | Ví dụ |
| --- | --- | --- | --- |
| **Suy luận theo luật** | Kết luận nào được suy ra từ sự kiện và quy tắc? | Các fact, luật logic | Đơn đã thanh toán và còn hàng nên được phép đóng gói? |
| **Tìm kiếm** | Chuỗi hành động nào đưa từ trạng thái đầu đến trạng thái đích? | Trạng thái, hành động, phép chuyển, chi phí | Chọn tuyến di chuyển để giao đơn nhanh nhất |
| **Học máy** | Quy luật dự báo nào học được từ dữ liệu? | Đặc trưng, nhãn/dữ liệu và phương pháp học | Ước lượng thời gian giao hoặc khả năng thiếu hàng |

Ba hướng có thể phối hợp. Chẳng hạn mô hình học máy dự báo số lượng tồn kho có nguy cơ thiếu, trong khi **suy luận theo luật** dùng những sự kiện đã xác nhận và quy định nghiệp vụ để quyết định có thể đóng gói. **Tìm kiếm** tiếp tục tìm đường di chuyển phù hợp cho robot. Tuy nhiên, một **điểm dự báo** không tự trở thành sự kiện chắc chắn nếu chưa có chính sách chuyển đổi và mức độ tin cậy được kiểm soát.

### 11.3. Kiểm soát chất lượng tri thức

Khi đưa một hệ suy luận vào vận hành, cần kiểm tra:

1. **Nguồn và thời điểm của sự kiện**: sự kiện từ hệ thống nào, có còn hiệu lực và có được cập nhật đầy đủ không?
2. **Người chịu trách nhiệm quy tắc**: luật do ai phê duyệt, phiên bản nào, có ngoại lệ hoặc chính sách mới không?
3. **Tính giải thích được**: khi trả về một kết luận, có truy vết được fact và luật hỗ trợ không?
4. **Tính nhất quán**: có quy tắc mâu thuẫn với chính sách hoặc dữ liệu thực tế không? Hệ Horn dương không tự xử lý các dạng mâu thuẫn nghiệp vụ.
5. **Kiểm thử trường hợp biên**: thiếu dữ kiện, trùng dữ kiện, chu trình luật, hai luật cùng đầu, nhiều mục tiêu, cập nhật hoặc thu hồi fact.
6. **Hiệu năng**: đo số luật được quét, số fact suy ra, độ sâu chứng minh, thời gian xử lý và mức sử dụng bộ nhớ.
7. **Đánh giá thực tế**: đối chiếu kết quả với trường hợp được chuyên gia xác nhận, chú ý sai sót do luật chưa đầy đủ hoặc dữ kiện sai.

Tính đúng đắn của thuật toán **theo KB** không bảo đảm KB phản ánh đúng thế giới. Đó là lý do kiểm thử nghiệp vụ, quản trị dữ liệu và phân tích sai số vẫn cần thiết trong hệ thống AI.

## 12. Bài tập tự luyện

### Bài 1 — Suy diễn tiến theo vòng

Một trung tâm đào tạo có những sự kiện ban đầu:

\[
F_0=\{\mathrm{enrolled},\mathrm{passed},\mathrm{employee}\}.
\]

Luật:

\[
\begin{aligned}
&\mathrm{enrolled}\land\mathrm{passed}\to\mathrm{qualified} &&(Q1)\\
&\mathrm{employee}\land\mathrm{passed}\to\mathrm{qualified} &&(Q2)\\
&\mathrm{qualified}\land\mathrm{fee\_paid}\to\mathrm{certificate\_ready} &&(Q3)\\
&\mathrm{certificate\_ready}\to\mathrm{notify} &&(Q4).
\end{aligned}
\]

Hãy liệt kê tập sự kiện mới sau mỗi vòng suy diễn tiến cho đến điểm cố định. Trong một vòng, chỉ dùng các fact đã biết **trước vòng đó**. Có chứng minh được **certificate_ready** và **notify** không?

### Bài 2 — Suy diễn lùi và nhánh thay thế

Với hệ luật ở Bài 1, hãy chứng minh **qualified** từ các sự kiện ban đầu. Trình bày hai luật có thể tạo ra mục tiêu này và nêu vì sao chỉ cần một luật thành công. Nếu thêm **fee_paid** vào \(F_0\), hãy viết cây mục tiêu để chứng minh **notify**.

### Bài 3 — Xử lý thông tin thiếu và chu trình

Cho sự kiện ban đầu \(F_0=\{P\}\) và các luật:

\[
P\to Q,\qquad Q\to R,\qquad R\to Q,\qquad S\to T.
\]

Hãy xác định tập sự kiện suy ra được, giải thích vì sao suy diễn tiến dừng và vì sao một bộ suy diễn lùi cần phát hiện chu trình khi chứng minh **Q** hoặc **R**. Có được kết luận **S** và **T** sai không?

### Bài 4 — Thiết kế giải pháp

Một hệ thống kiểm tra điều kiện cho phép mở khóa tính năng sử dụng các dữ kiện **account_verified**, **subscription_active**, **policy_accepted**. Luật nghiệp vụ nêu rõ: phải có **đủ ba điều kiện** mới sinh **feature_eligible**.

Hãy:

1. Viết luật Horn xác định.
2. Chỉ ra dữ kiện nào là cần thiết để suy ra **feature_eligible**.
3. Chọn suy diễn tiến hay lùi nếu người dùng chỉ hỏi về một tài khoản; chọn hướng nếu hệ thống cần tính kết quả cho toàn bộ tài khoản mỗi lần đồng bộ.
4. Nêu cách tránh đánh đồng **thiếu thông tin xác nhận** với **đã xác nhận điều kiện không thỏa**.

### Đáp án tự đối chiếu

**Bài 1:** Vòng đầu sinh **qualified** (có thể được hỗ trợ bởi cả Q1 và Q2, nhưng chỉ thêm fact một lần). Không có **fee_paid** nên Q3 chưa kích hoạt, Q4 cũng chưa. Điểm cố định:

\[
F^\ast=\{\mathrm{enrolled},\mathrm{passed},
\mathrm{employee},\mathrm{qualified}\}.
\]

Không suy ra được **certificate_ready** hay **notify** từ KB này.

**Bài 2:** **qualified** có thể được chứng minh bằng Q1: cần **enrolled** và **passed**, cả hai đều là fact. Q2 cũng hợp lệ vì **employee** và **passed** có sẵn. Với **fee_paid** được bổ sung, mục tiêu **notify** dẫn tới Q4 → **certificate_ready**; Q3 yêu cầu **qualified** và **fee_paid**; **qualified** được chứng minh bằng Q1 hoặc Q2. Vì vậy **notify** được suy ra.

**Bài 3:** Từ **P**, suy ra **Q** nhờ luật thứ nhất, rồi **R** nhờ luật thứ hai. Luật **R → Q** không tạo sự kiện mới vì **Q** đã biết. Điểm cố định là \(\{P,Q,R\}\). Suy diễn lùi cần phát hiện vòng **Q ↔ R** để không lặp mãi; nếu gặp vòng thì thử nhánh khác như **P → Q**. **S** và **T** không được chứng minh, nhưng không có cơ sở để kết luận chúng sai ngoài đời theo giả định thế giới mở.

**Bài 4:**

\[
\mathrm{account\_verified}\land
\mathrm{subscription\_active}\land
\mathrm{policy\_accepted}
\to\mathrm{feature\_eligible}.
\]

Thiếu bất kỳ tiền đề nào thì chưa chứng minh được kết luận trong hệ luật đang xét. Hỏi riêng một tài khoản thường phù hợp **suy diễn lùi**, còn việc vật chất hóa mọi trạng thái theo đợt thường phù hợp **suy diễn tiến**. Cần lưu trạng thái dữ kiện **đã được xác nhận** và quy định rõ cách xử lý giá trị thiếu, không coi không có fact là một sự kiện phủ định đã được chứng minh.

## 13. Tổng kết kiến thức

| Khái niệm | Điều cần ghi nhớ |
| --- | --- |
| **Fact** | Sự kiện được chấp nhận đúng trong KB, có nguồn và phạm vi rõ. |
| **Luật Horn xác định** | Hội của những tiền đề dương dẫn đến một kết luận dương. |
| **Suy diễn tiến** | Bắt đầu từ fact, kích hoạt luật, bổ sung kết luận cho đến điểm cố định. |
| **Suy diễn lùi** | Bắt đầu từ mục tiêu, tìm luật có đầu phù hợp rồi chứng minh các mục tiêu con. |
| **AND trong một luật** | Phải chứng minh **tất cả tiền đề**. |
| **OR giữa các luật cùng đầu** | **Một luật** được chứng minh thành công là đủ. |
| **Điểm cố định** | Không còn kết luận mới có thể được sinh bằng luật. |
| **Không suy ra được** | Không đồng nghĩa phủ định đã được chứng minh trong thế giới mở. |
| **Chu trình** | Cần chặn lặp hoặc dùng tabling, đồng thời vẫn thử các nhánh chứng minh hợp lệ khác. |
| **Giải thích kết luận** | Lưu các fact và luật hỗ trợ; một kết luận có thể có nhiều chứng minh. |
| **Hệ luật và ML** | Luật dùng tri thức tường minh; ML học mẫu từ dữ liệu; hai hướng có thể hỗ trợ nhau. |

**Kết luận:** Suy diễn tiến trả lời câu hỏi **“Từ những gì đã biết, có thể suy ra thêm điều gì?”**, còn suy diễn lùi trả lời **“Muốn chứng minh điều này, cần chứng minh những gì?”**. Với hệ luật Horn xác định phù hợp, cả hai chiến lược có thể đạt cùng tập hệ quả logic, nhưng khác cách tổ chức công việc và chi phí tính toán. Trong ứng dụng AI thực tế, chất lượng của kết luận phụ thuộc cả **thuật toán suy diễn**, **độ tin cậy của dữ kiện**, **tính đúng đắn của luật** và **khả năng truy vết**.
