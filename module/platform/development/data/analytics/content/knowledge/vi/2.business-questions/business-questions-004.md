# Phân biệt câu hỏi về quy mô, thay đổi, khác biệt, quan hệ và tác động

> **Chương:** Câu hỏi kinh doanh  
> **Phạm vi:** DATA_ANALYTICS — biến câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Vì sao phải phân loại câu hỏi trước khi phân tích?

Cùng một bảng dữ liệu có thể trả lời những câu hỏi rất khác nhau. “Có bao nhiêu khách thuê lại?”, “Tỷ lệ thuê lại đã tăng chưa?” và “Chiến dịch nhắc thuê có làm khách thuê lại nhiều hơn không?” đòi hỏi **định nghĩa phép đo, nhóm so sánh và mức bằng chứng khác nhau**.

Sai lầm thường gặp là lấy kết quả của loại câu hỏi này để trả lời loại câu hỏi khác. Ví dụ, tỷ lệ thuê lại tăng từ tháng 5 sang tháng 6 là bằng chứng về **thay đổi theo thời gian**, nhưng chưa đủ để khẳng định chiến dịch chạy trong tháng 6 **gây ra** mức tăng đó. Để đưa ra khuyến nghị đúng, trước tiên phải biết mình đang hỏi về:

1. **Quy mô** — hiện có bao nhiêu, tỷ lệ bao nhiêu?
2. **Thay đổi** — một đại lượng biến động thế nào giữa các thời điểm?
3. **Khác biệt** — các nhóm hoặc điều kiện khác nhau bao nhiêu?
4. **Quan hệ** — hai hay nhiều biến có biến thiên cùng nhau hay không?
5. **Tác động** — nếu chủ động thực hiện một can thiệp, kết quả sẽ khác đi bao nhiêu?

Đây là năm **mục đích suy luận**, không phải năm loại biểu đồ cố định. Một bài phân tích lớn có thể chứa cả năm, nhưng phải ghi rõ câu hỏi và giới hạn kết luận của từng phần.

## 2. Bản đồ nhận diện năm loại câu hỏi

| Loại câu hỏi | Dấu hiệu thường gặp | Cần so sánh với gì? | Kết quả điển hình | Điều **chưa** được kết luận |
| --- | --- | --- | --- | --- |
| **Quy mô** | Bao nhiêu? Tỷ lệ? Mức trung bình? | Có thể không cần nhóm so sánh | 2.400 người; 24%; 350.000 đồng/đơn | Nguyên nhân của mức hiện tại |
| **Thay đổi** | Tăng/giảm? Trước–sau? Xu hướng? | Cùng chỉ số ở hai hay nhiều thời điểm | +4 điểm phần trăm so với tháng trước | Điều gì đã gây ra thay đổi |
| **Khác biệt** | Nhóm A so với B? Khu vực nào cao hơn? | Hai hay nhiều nhóm/điều kiện | Nhóm A cao hơn B 10 điểm phần trăm | Khác biệt do đặc tính nhóm gây ra |
| **Quan hệ** | Đi cùng nhau? Có liên quan? Dự báo từ X? | Nhiều biến quan sát trên các đơn vị | Tương quan, hệ số hồi quy, mức dự báo | X gây ra Y |
| **Tác động** | Nếu triển khai X thì sao? X có hiệu quả không? | Kết quả có và không có can thiệp trong điều kiện so sánh hợp lệ | Hiệu ứng nhân quả ước lượng cùng độ bất định | Nhân quả nếu thiết kế không kiểm soát được sai lệch |

Có thể định hướng nhanh bằng sơ đồ:

~~~mermaid
flowchart TD
    Q["Câu hỏi kinh doanh"] --> C{"Muốn biết hiệu quả nếu can thiệp?"}
    C -- "Có" --> T["Tác động: cần thiết kế nhân quả"]
    C -- "Không" --> R{"Muốn biết các biến liên quan nhau?"}
    R -- "Có" --> A["Quan hệ: tương quan / hồi quy / dự báo"]
    R -- "Không" --> S{"Muốn so sánh?"}
    S -- "Theo thời gian" --> D["Thay đổi"]
    S -- "Giữa các nhóm" --> G["Khác biệt"]
    S -- "Không" --> M["Quy mô"]
~~~

Sơ đồ là gợi ý chọn **câu hỏi chính**, không có nghĩa các kết quả loại trừ nhau. Một phép thử A/B vừa cho thấy **khác biệt quan sát được giữa hai nhóm**, vừa có thể cho phép suy luận **tác động** nếu ngẫu nhiên hóa và các giả định đều được đáp ứng.

### Trước khi hỏi loại nào, hãy xác định cùng một nền tảng đo lường

Với mọi loại câu hỏi, cần ghi rõ:

- **Đơn vị phân tích:** người dùng, giao dịch, phiên truy cập, cửa hàng hay ngày? Đếm người khác với đếm đơn.
- **Quần thể và mẫu số:** ai đủ điều kiện được đưa vào phép tính? Có loại trừ nhóm nào không?
- **Chỉ số:** tử số, mẫu số, đơn vị đo, quy tắc làm tròn và nguồn dữ liệu.
- **Thời gian:** kỳ đo, mốc bắt đầu, múi giờ, cửa sổ theo dõi và độ trễ dữ liệu.
- **Phạm vi suy luận:** chỉ mô tả những người có trong dữ liệu hay muốn kết luận cho quần thể rộng hơn?
- **Quyết định:** nếu kết quả cao/thấp/không rõ, ai sẽ hành động thế nào?

Những thành phần này quyết định một so sánh có công bằng và một khuyến nghị có áp dụng được hay không.

## 3. Tình huống xuyên suốt: tỷ lệ thuê lại trên nền tảng cho thuê

Giả sử nhóm vận hành của một nền tảng cho thuê nghiên cứu người dùng vừa hoàn tất **lần thuê đầu tiên**. Chỉ số kết quả là:

> **Repeat30:** tỷ lệ người dùng có ít nhất **một giao dịch thuê tiếp theo hoàn tất trong vòng 30 ngày sau khi hoàn tất lần thuê đầu tiên**, tính trên tổng số người dùng đủ điều kiện.

Trong ví dụ này, một người dù có hai hoặc ba giao dịch thuê tiếp theo vẫn chỉ được tính **một lần** trong tử số. Thời gian bắt đầu là lúc giao dịch đầu tiên hoàn tất; các đơn hủy không tính là thuê hoàn tất. Dữ liệu trích xuất ngày **10/08/2026**, sau khi cohort tháng 5 và tháng 6 đều có đủ 30 ngày quan sát cùng thời gian đồng bộ. Tất cả số liệu dưới đây là **giả định để học tập**, không phải số liệu thực của một doanh nghiệp.

| Cohort người hoàn tất lượt thuê đầu | Người đủ điều kiện | Người có thuê lại trong 30 ngày | Repeat30 |
| --- | ---: | ---: | ---: |
| Tháng 5/2026 | 8.000 | 1.600 | 20% |
| Tháng 6/2026 | 10.000 | 2.400 | 24% |

Trong cohort tháng 6, dữ liệu có thêm hai cách chia nhóm:

**Theo kênh thu hút ban đầu:**

| Kênh | Người đủ điều kiện | Người thuê lại | Repeat30 |
| --- | ---: | ---: | ---: |
| Tự nhiên (organic) | 4.000 | 1.200 | 30% |
| Trả phí (paid) | 6.000 | 1.200 | 20% |
| **Tổng tháng 6** | **10.000** | **2.400** | **24%** |

**Theo thí nghiệm lời nhắc thuê lại, phân nhóm ngẫu nhiên ở cấp người dùng sau giao dịch đầu:**

| Nhóm được phân | Người đủ điều kiện | Người thuê lại | Repeat30 |
| --- | ---: | ---: | ---: |
| A — không gửi lời nhắc | 5.000 | 1.000 | 20% |
| B — được phân để gửi lời nhắc | 5.000 | 1.400 | 28% |
| **Tổng tháng 6** | **10.000** | **2.400** | **24%** |

Hai cách chia là **hai lát cắt của cùng cohort tháng 6**; không cộng hai bảng với nhau để thành 20.000 người. Để đánh giá tác động, giả sử thử nghiệm đã phân nhóm đúng trước can thiệp, mọi người được theo dõi theo nhóm gốc và không có can thiệp chéo gây nhiễu; tính hợp lệ của các giả định ấy vẫn phải được kiểm tra ở dữ liệu thật.

Các phần tiếp theo sẽ đặt năm câu hỏi khác nhau lên cùng tình huống này.

## 4. Câu hỏi về **quy mô**: “Hiện trạng là bao nhiêu?”

### Mục đích và đại lượng cần đo

Câu hỏi quy mô mô tả trạng thái, khối lượng hoặc mức độ phổ biến của một hiện tượng trong **một phạm vi xác định**. Ví dụ:

- Tháng 6 có bao nhiêu người hoàn tất lượt thuê đầu?
- Bao nhiêu người trong số đó thuê lại trong 30 ngày?
- Tỷ lệ thuê lại là bao nhiêu?
- Doanh thu trung bình trên mỗi giao dịch hoàn tất là bao nhiêu?

Từ bảng minh họa: cohort tháng 6 có **10.000 người đủ điều kiện**, **2.400 người thuê lại**, vì vậy:

\[
\operatorname{Repeat30}_{06/2026}
=\frac{2.400}{10.000}=24\%.
\]

Đáp án “2.400 người” nói về **số lượng tuyệt đối**; “24%” nói về **mức độ phổ biến trong quần thể đủ điều kiện**. Cả hai đúng nhưng phục vụ quyết định khác nhau. Khu vực có nhiều khách hơn có thể có nhiều lượt thuê lại hơn dù **tỷ lệ thuê lại thấp hơn** khu vực nhỏ.

### Ba kiểu đo quy mô thường gặp

| Kiểu chỉ số | Ví dụ | Điểm phải làm rõ |
| --- | --- | --- |
| Tổng số (count/sum) | 2.400 người thuê lại, 10.000 giao dịch | Đếm bản ghi, người duy nhất hay lượng tiền? |
| Tỷ lệ (rate/proportion) | 24% người thuê lại trong 30 ngày | Mẫu số gồm những ai; cửa sổ thời gian nào? |
| Mức đại diện (average/median/percentile) | Giá trị giao dịch trung bình, trung vị số ngày tới lượt thuê sau | Có giá trị ngoại lệ, lệch phân phối hay không? |

**Lỗi nhận diện:** “Có 2.400 người thuê lại, vậy chiến dịch thành công.” Số lượng tự nó chưa có mốc so sánh, mức kỳ vọng, chi phí hay đối chứng. Quy mô trả lời **cái gì đang xảy ra**, chưa trả lời **vì sao**.

## 5. Câu hỏi về **thay đổi**: “Đã tăng hay giảm bao nhiêu?”

Câu hỏi thay đổi so sánh **cùng một đại lượng** ở các thời điểm hoặc giai đoạn khác nhau. Với tỷ lệ thuê lại:

\[
\Delta_{\text{điểm phần trăm}}
=24\%-20\%=+4\ \text{điểm phần trăm}.
\]

Nếu muốn diễn đạt theo tăng trưởng tương đối:

\[
\Delta_{\text{tương đối}}
=\frac{24\%-20\%}{20\%}\times100\%=+20\%.
\]

Phải phân biệt **tăng 4 điểm phần trăm** với **tăng tương đối 20%**. Không nên viết mơ hồ “tăng 4%” khi ý định là 20% lên 24%.

Số người thuê lại đồng thời tăng từ 1.600 lên 2.400, tức:

\[
2.400-1.600=800\ \text{người};\qquad
\frac{800}{1.600}=50\%.
\]

Số người đủ điều kiện tăng từ 8.000 lên 10.000, tức **25%**. Do đó, **số người thuê lại tăng 50%** không đồng nghĩa **tỷ lệ thuê lại tăng 50%**. Hai đại lượng chịu tác động khác nhau của quy mô quần thể.

### Cần kiểm soát tính so sánh qua thời gian

Khi thấy KPI đổi từ 20% lên 24%, hãy kiểm tra:

1. Hai tháng có cùng **định nghĩa người đủ điều kiện, sự kiện hoàn tất và Repeat30** không?
2. Mọi người trong cả hai cohort đã đủ 30 ngày theo dõi chưa?
3. Có thay đổi đáng kể về **cơ cấu nguồn khách, khu vực, mức giá, mùa vụ, khuyến mãi** không?
4. Hệ thống ghi nhận sự kiện hay quy tắc loại dữ liệu có đổi không?
5. Quan sát chỉ gồm hai tháng hay đã xem chuỗi dài hơn để đánh giá biến động bình thường?

Một phương pháp hữu ích là vẽ **chuỗi thời gian**, **cohort** và phân rã thay đổi theo phân khúc. Nếu cần ước lượng xu hướng dài hạn, có thể dùng mô hình chuỗi thời gian hoặc so với mốc mùa vụ tương đương.

**Giới hạn kết luận:** Có thể nói “Repeat30 của cohort tháng 6 cao hơn tháng 5 4 điểm phần trăm”. Không thể tự suy ra “lời nhắc đã làm tăng 4 điểm phần trăm” vì tháng khác nhau về nhiều yếu tố ngoài lời nhắc.

## 6. Câu hỏi về **khác biệt**: “Nhóm nào cao hơn nhóm nào?”

Câu hỏi khác biệt đối chiếu **hai hay nhiều nhóm** ở cùng một chỉ số, thường trong một thời kỳ hoặc điều kiện đo tương đương.

Với cohort tháng 6:

\[
\operatorname{Repeat30}_{organic}=30\%,\qquad
\operatorname{Repeat30}_{paid}=20\%.
\]

\[
\Delta_{\text{organic-paid}}
=30\%-20\%=10\ \text{điểm phần trăm}.
\]

Ta có thể kết luận rằng **trong dữ liệu quan sát này**, nhóm organic có tỷ lệ thuê lại cao hơn nhóm paid 10 điểm phần trăm. Nhưng chưa thể kết luận “kênh organic làm người dùng trung thành hơn” bởi hai nhóm có thể khác nhau về nhu cầu sẵn có, thu nhập, loại sản phẩm, thời điểm tham gia hoặc nhiều đặc tính khó đo.

Nếu nhóm nhỏ, khác biệt có thể là dao động lấy mẫu. Khi dùng mẫu để suy luận cho quần thể, cần báo cáo **cỡ mẫu, ước lượng chênh lệch và khoảng tin cậy** hoặc phép kiểm định phù hợp; đồng thời cân nhắc số lượng phép so sánh thực hiện.

### So sánh công bằng cần gì?

- **Đúng mẫu số:** so tỷ lệ thuê lại trên người đủ điều kiện, không lấy số thuê lại chia cho tất cả tài khoản được tạo.
- **Cùng thời gian:** so các cohort đã trưởng thành, cùng cửa sổ 30 ngày.
- **Cùng cách đo:** “hoàn tất” không thể đổi thành “đặt thuê” ở nhóm khác.
- **Kiểm tra cơ cấu:** đặc tính ban đầu có thể khác nhau giữa các nhóm tự nhiên.
- **Tránh chọn nhóm theo kết quả:** nếu chỉ chọn nhóm “có vẻ tốt” sau khi xem dữ liệu, kết quả dễ phóng đại.

Khác biệt nhóm tự nhiên là **so sánh mô tả**. Khác biệt giữa **hai nhóm được phân ngẫu nhiên và được đo đúng** có thể tiếp tục dùng để ước lượng **tác động nhân quả**. Điểm phân ranh nằm ở **thiết kế xác lập nhóm**, không nằm ở phép trừ hai tỷ lệ.

## 7. Câu hỏi về **quan hệ**: “X và Y có đi cùng nhau không?”

Câu hỏi quan hệ nghiên cứu mối liên hệ giữa hai hay nhiều biến ở cấp người dùng, giao dịch, cửa hàng hoặc theo thời gian. Ví dụ:

- Người xem nhiều sản phẩm trước lần thuê đầu có xu hướng thuê lại cao hơn không?
- Giá niêm yết và xác suất phát sinh giao dịch có liên hệ thế nào?
- Số yêu cầu tìm kiếm theo ngày có giúp dự báo số đơn thuê ngày tiếp theo không?

Một câu hỏi cần xác định:

- **X (biến giải thích):** ví dụ số trang sản phẩm xem **trước lần thuê đầu**.
- **Y (biến kết quả):** có thuê lại trong 30 ngày hay không.
- **Đơn vị:** một người dùng; cùng định nghĩa cửa sổ cho tất cả người.
- **Các yếu tố liên quan khác:** nguồn khách, dòng sản phẩm, khu vực, nhu cầu, mùa vụ.
- **Kỳ vọng sử dụng:** muốn mô tả mối liên hệ, dự báo Y hay đang ngầm hỏi về nhân quả?

Nếu Y liên tục, có thể dùng scatter plot, hệ số tương quan Pearson/Spearman hay hồi quy thích hợp. Nếu Y nhị phân như Repeat30, có thể dùng bảng tỷ lệ theo mức X hoặc **hồi quy logistic**. Nếu dữ liệu thời gian, phải xử lý xu hướng và mùa vụ chung để tránh tương quan giả.

Ví dụ nếu người xem từ ba trang sản phẩm trở lên có tỷ lệ thuê lại cao hơn nhóm xem ít hơn, diễn giải đúng là **“mức xem trang có liên quan tới khả năng thuê lại trong bộ dữ liệu này”**. Chưa thể khẳng định “tăng số lượt xem sẽ làm tăng thuê lại”, vì:

- Người vốn quan tâm đến thuê lại có thể tự xem nhiều trang (**yếu tố gây nhiễu**).
- Hành vi thuê lại hoặc hoạt động tiếp thị có thể làm số lượt xem tăng nếu X được đo sau kết quả (**đảo ngược chiều nhân quả**).
- Hành vi của nhóm được ghi nhận đầy đủ có thể khác nhóm thiếu tracking (**thiên lệch chọn mẫu**).

Tương quan mạnh có thể hữu ích để **dự báo** nhưng không tự cấp quyền can thiệp. Một mô hình đoán đúng người có xác suất thuê lại cao vẫn không chứng minh rằng ép họ xem nhiều trang hơn sẽ làm tăng xác suất đó.

### Phân tích phân khúc không đồng nghĩa phân tích tác động

Khi nhóm organic có Repeat30 30% và paid 20%, ta cũng có thể diễn đạt kênh thu hút **có liên hệ** với tỷ lệ thuê lại. Nếu thêm hồi quy có biến điều chỉnh mà chênh lệch thu hẹp, điều đó gợi ý vai trò của khác biệt cơ cấu, nhưng **hồi quy quan sát không tự bảo đảm đã loại hết yếu tố nhiễu**.

## 8. Câu hỏi về **tác động**: “Nếu làm X, điều gì sẽ khác?”

Tác động là câu hỏi nhân quả: nếu cùng một người, ở cùng bối cảnh, **được nhận** lời nhắc thay vì **không nhận**, khả năng thuê lại của họ sẽ thay đổi thế nào? Thách thức là ta không thể quan sát đồng thời cả hai kết quả của cùng một người trong cùng thời điểm.

Ký hiệu \(Y_i(1)\) là kết quả của người \(i\) khi được can thiệp, \(Y_i(0)\) khi không can thiệp. Tác động trung bình trên quần thể mục tiêu (ATE) có dạng:

\[
\operatorname{ATE}
=\operatorname{E}\big[Y_i(1)-Y_i(0)\big].
\]

Trong thực tế chỉ quan sát một trong hai trạng thái. Vì vậy cần **đối chứng có tính so sánh**: tốt nhất là phân ngẫu nhiên khi khả thi; hoặc một thiết kế quan sát có giả định nhân quả được nêu và kiểm tra cẩn thận.

### Ví dụ: tác động của việc *được phân để gửi* lời nhắc

Trong thí nghiệm giả định tháng 6:

\[
\widehat{\Delta}_{ITT}
=\frac{1.400}{5.000}-\frac{1.000}{5.000}
=28\%-20\%=+8\ \text{điểm phần trăm}.
\]

Đây là **chênh lệch tỷ lệ thuê lại quan sát được giữa hai nhóm phân ngẫu nhiên**. Nếu quá trình phân nhóm đúng, theo dõi nhất quán, không có sai lệch lớn và các giả định liên quan được thỏa mãn, chênh lệch này ước lượng **tác động của việc được phân vào chính sách gửi lời nhắc** đối với người trong thí nghiệm (intention-to-treat, ITT). Mức tăng tương đối so với đối chứng là \(8/20=40\%\).

Cần tách rõ hai khái niệm:

- **Chênh lệch quan sát:** B hơn A 8 điểm phần trăm — phép tính mô tả số liệu mẫu.
- **Diễn giải nhân quả:** việc được phân nhận lời nhắc đã tạo ra mức khác biệt như vậy **nếu thiết kế có giá trị nhân quả**. Cần thêm khoảng tin cậy, kiểm tra sai lệch và đánh giá chi phí trước khi quyết định mở rộng.

Nếu một số người thuộc B không nhận được tin, phân tích chính vẫn giữ họ trong **nhóm B ban đầu** để ước lượng ITT. Chỉ so “người đã mở tin” với “người không mở” phá vỡ tính ngẫu nhiên vì hành vi mở tin là do người dùng tự chọn. Tác động của **việc thực sự mở hoặc đọc lời nhắc** là một đại lượng khác, không thể thu được bằng cách lọc người mở tin rồi so đơn giản.

### Khi nào một so sánh A/B có thể trả lời nhân quả?

Cần xác minh tối thiểu:

1. **Ngẫu nhiên hóa thật:** một người được phân vào đúng một nhóm, trước khi can thiệp; không có lỗi phân nhóm hay phân bổ có hệ thống theo mức sẵn sàng thuê lại.
2. **Cùng cơ hội quan sát:** theo dõi đủ 30 ngày và ghi nhận kết quả như nhau cho hai nhóm.
3. **Không can thiệp chéo đáng kể:** nhóm đối chứng không nhận lời nhắc khác từ cùng chiến dịch; tác động qua người dùng khác không làm hỏng đơn vị phân nhóm.
4. **KPI đã định trước:** tránh thay chỉ số, tự chọn thời điểm dừng hoặc thử hàng loạt lát cắt rồi chỉ báo cáo kết quả đẹp.
5. **Báo cáo độ bất định và hệ quả kinh doanh:** chênh lệch điểm phần trăm, khoảng tin cậy, quy mô mẫu, lợi nhuận đóng góp và chỉ số bảo vệ.

Các phương pháp như **difference-in-differences**, **regression discontinuity** hoặc **matching** đôi khi có ích khi không thể thử nghiệm, nhưng chỉ hỗ trợ kết luận nhân quả khi giả định của thiết kế phù hợp. So sánh trước–sau một nhóm đơn thuần không tự tạo ra đối chứng hợp lệ.

### Vì sao thay đổi theo tháng không bằng tác động?

Ở ví dụ, Repeat30 toàn bộ tháng 6 cao hơn tháng 5 **4 điểm phần trăm**. Nhưng chênh lệch giữa hai nhánh ngẫu nhiên **trong tháng 6** là **8 điểm phần trăm**. Hai số đo hai câu hỏi khác nhau:

- **+4 điểm phần trăm:** tháng 6 so với tháng 5, gồm khả năng ảnh hưởng của mùa vụ, cơ cấu khách và những thay đổi khác.
- **+8 điểm phần trăm:** nhóm được phân gửi so với đối chứng cùng đợt thử nghiệm, có thể ước lượng tác động của **phân nhóm chính sách** nếu giả định hợp lệ.

Không trừ hai con số này để tính thêm “phần tác động còn thiếu”, cũng không cộng chúng để thành một chỉ số hiệu quả chung.

## 9. Lựa chọn dữ liệu và kỹ thuật cho đúng câu hỏi

Bảng sau nối mục đích phân tích với mức dữ liệu và hướng xử lý thường gặp; phương pháp cụ thể còn tùy kiểu biến, thiết kế lấy mẫu và giả định.

| Câu hỏi | Dữ liệu tối thiểu | Kỹ thuật gợi ý bằng Python/R | Báo cáo cần có |
| --- | --- | --- | --- |
| **Quy mô** | Bảng ở đúng grain; các cột đếm/giá trị, trạng thái, thời gian | Groupby, thống kê mô tả, phân vị, biểu đồ phân bố | Count, rate hoặc trung bình và mẫu số |
| **Thay đổi** | Cùng KPI theo nhiều kỳ, các cohort trưởng thành | Time series, line chart, biến động tuyệt đối/tương đối, phân rã cơ cấu | Mốc thời gian, chênh lệch, yếu tố thay đổi định nghĩa |
| **Khác biệt** | Nhãn nhóm, KPI, quy mô từng nhóm | Cross-tab, boxplot, kiểm định phù hợp, khoảng tin cậy | Ước lượng chênh lệch, số mẫu, mức độ so sánh được |
| **Quan hệ** | X và Y trên cùng đơn vị; thời điểm X và Y; biến đồng biến | Scatter plot, tương quan, hồi quy, đánh giá trên tập kiểm tra | Mức liên hệ/dự báo, giới hạn và khả năng nhiễu |
| **Tác động** | Phân nhóm can thiệp–đối chứng, thời điểm can thiệp, kết quả và yếu tố nền | A/B test ngẫu nhiên; thiết kế bán thực nghiệm khi phù hợp | Estimand, hiệu ứng, độ bất định, giả định, tác động kinh tế |

Không có phép kiểm định nào tự sửa được một thiết kế sai. Chất lượng suy luận bắt đầu từ **cách chọn đơn vị, thời điểm, đối chứng và phép đo**, không phải từ việc chọn tên hàm thống kê.

### Minh họa Python: cùng số liệu, ba phép tính khác ý nghĩa

Đoạn mã này cố ý làm việc với **bảng tổng hợp giả định**. Nó trả về quy mô, thay đổi theo thời gian và chênh lệch theo nhóm; việc diễn giải chênh lệch A/B là **tác động** phải dựa trên thông tin thiết kế độc lập với đoạn mã.

~~~python
import pandas as pd

# Số liệu minh họa. Tất cả cohort đã đủ 30 ngày theo dõi.
cohorts = pd.DataFrame(
    {
        "month": ["2026-05", "2026-06"],
        "eligible_users": [8000, 10000],
        "repeat30_users": [1600, 2400],
    }
)
cohorts["repeat30_rate"] = (
    cohorts["repeat30_users"] / cohorts["eligible_users"]
)

may = cohorts.loc[cohorts["month"] == "2026-05"].iloc[0]
june = cohorts.loc[cohorts["month"] == "2026-06"].iloc[0]

# Quy mô: không hàm ý nguyên nhân.
print("Người thuê lại tháng 6:", int(june["repeat30_users"]))
print("Repeat30 tháng 6:", f'{june["repeat30_rate"]:.1%}')

# Thay đổi: cùng một KPI qua hai cohort.
change_pp = (june["repeat30_rate"] - may["repeat30_rate"]) * 100
relative_change_pct = (
    june["repeat30_rate"] / may["repeat30_rate"] - 1
) * 100
print("Thay đổi:", f"{change_pp:+.1f} điểm phần trăm")
print("Thay đổi tương đối:", f"{relative_change_pct:+.1f}%")

# Khác biệt nhóm trong cùng cohort tháng 6.
ab = pd.DataFrame(
    {
        "group": ["A_control", "B_reminder"],
        "eligible_users": [5000, 5000],
        "repeat30_users": [1000, 1400],
    }
).set_index("group")
ab["repeat30_rate"] = ab["repeat30_users"] / ab["eligible_users"]

assert int(ab["eligible_users"].sum()) == int(june["eligible_users"])
assert int(ab["repeat30_users"].sum()) == int(june["repeat30_users"])

diff_pp = (
    ab.loc["B_reminder", "repeat30_rate"]
    - ab.loc["A_control", "repeat30_rate"]
) * 100
print("Chênh lệch A/B:", f"{diff_pp:+.1f} điểm phần trăm")
# Muốn gọi diff_pp là tác động: phải kiểm chứng thiết kế nhân quả,
# khoảng bất định, dữ liệu kết quả và các chỉ số bảo vệ.
~~~

Kết quả mong đợi là **2.400 người**, **24%**, **+4 điểm phần trăm**, **+20% tương đối**, và **+8 điểm phần trăm giữa B và A**. Chương trình không ước lượng khoảng tin cậy hoặc kiểm chứng ngẫu nhiên hóa; không nên dùng đầu ra của nó làm bằng chứng nhân quả hoàn chỉnh.

## 10. Các cặp câu hỏi dễ nhầm lẫn

### “Tăng lên” khác “cao hơn”

- “Tỷ lệ thuê lại tháng 6 **tăng** so với tháng 5” → **thay đổi theo thời gian**.
- “Tỷ lệ thuê lại của organic **cao hơn** paid trong tháng 6” → **khác biệt giữa các nhóm**.

Cả hai có phép trừ, nhưng **trục so sánh** khác nhau. Có thể kết hợp để xem mỗi nhóm thay đổi theo thời gian ra sao, song khi đó cần trình bày từng trục rõ ràng.

### “Đi cùng nhau” khác “X gây ra Y”

- “Người xem nhiều sản phẩm có xu hướng thuê lại cao hơn” → **quan hệ**.
- “Nếu cải tiến giao diện làm tăng số trang được xem, tỷ lệ thuê lại có tăng không?” → **tác động** cần nhận diện nguyên nhân.

Mô hình dự báo người sẽ thuê lại có thể chính xác trong kiểm định, nhưng dùng kết quả ấy để chọn một can thiệp vẫn cần bằng chứng can thiệp mang lại thay đổi.

### “Nhóm can thiệp cao hơn đối chứng” có thể thuộc hai mức

Một báo cáo A/B thường bắt đầu từ **khác biệt tỷ lệ mẫu**. Để nâng thành kết luận về **tác động**, cần mô tả cơ chế phân nhóm và những giả định đã được kiểm tra. Khác biệt giống hệt về mặt số học giữa organic và paid **không tự có** cùng giá trị nhân quả như khác biệt giữa hai nhóm phân ngẫu nhiên.

### “Doanh thu tăng” khác “lợi nhuận tăng nhờ chương trình”

Doanh thu tăng là kết quả **thay đổi**. Lợi nhuận sau chi phí tăng **do chương trình** là câu hỏi **tác động**, đòi hỏi đối chứng và định nghĩa lợi ích ròng. Một chương trình có thể làm số giao dịch tăng nhưng vẫn không đáng triển khai vì chi phí quá cao.

### “Không phát hiện khác biệt” khác “hai nhóm chắc chắn bằng nhau”

Kết quả kiểm định không đạt ngưỡng ý nghĩa thống kê **không chứng minh** hai nhóm tương đương. Với mẫu nhỏ, độ bất định có thể rộng. Nếu mục đích là xác nhận hai phương án tương đương trong biên chấp nhận, cần thiết kế **kiểm định tương đương** cùng ngưỡng biên thực tế từ trước.

## 11. Chuyển yêu cầu mơ hồ thành kế hoạch phân tích chính xác

Giả sử người quản lý hỏi: **“Chiến dịch nhắc thuê đang hiệu quả không?”**. Trước khi phân tích, tách yêu cầu thành những câu hỏi có thể kiểm chứng:

| Câu hỏi cụ thể | Loại | Phương pháp và dữ liệu thích hợp |
| --- | --- | --- |
| Có bao nhiêu người đủ điều kiện được phân để gửi, và bao nhiêu tin đã gửi thành công? | Quy mô | Đếm người và trạng thái gửi; thống nhất grain |
| Repeat30 có tăng giữa các cohort trước và sau khi bắt đầu chiến dịch? | Thay đổi | So sánh KPI theo tháng và kiểm tra mùa vụ/cohort |
| Repeat30 của khách organic và paid chênh lệch bao nhiêu? | Khác biệt | So sánh cùng tháng và theo số mẫu |
| Xác suất thuê lại có liên hệ với số phiên xem sản phẩm trước lượt thuê đầu? | Quan hệ | Dữ liệu cấp người, kiểm tra yếu tố nhiễu, hồi quy |
| Việc được phân để gửi lời nhắc có làm Repeat30 cao hơn khi không gửi? | Tác động | A/B ngẫu nhiên ở cấp người; ITT, khoảng tin cậy, guardrails |

Như vậy, **“hiệu quả”** không nên được tự động dịch thành “chỉ số tháng này cao hơn tháng trước”. Cần hỏi rõ người ra quyết định muốn biết **tình hình vận hành** hay **lợi ích tăng thêm do chiến dịch gây ra**. Hai mục tiêu có thể cần song song nhưng phải trả lời riêng.

Mẫu câu có thể dùng để chốt yêu cầu:

> “Với **[đối tượng]** trong **[giai đoạn]**, chúng ta muốn đo **[chỉ số và cách tính]** nhằm biết **[quy mô / thay đổi / khác biệt / quan hệ / tác động]**; so với **[mốc/nhóm/đối chứng]**, để quyết định **[hành động]** trong **[thời hạn]**.”

Với câu hỏi tác động, bổ sung: **can thiệp cụ thể là gì, ai đủ điều kiện, chỉ số phản ánh giá trị nào, nhóm đối chứng hình thành ra sao và quyết định dựa trên ngưỡng kinh tế nào**.

## 12. Những kiểm tra bắt buộc trước khi đưa ra kết luận

| Rủi ro | Dấu hiệu | Hành động đúng |
| --- | --- | --- |
| Sai đơn vị | Đếm lượt thuê như đếm người thuê lại | Đưa dữ liệu về một dòng/người/cohort khi tính Repeat30 |
| Mẫu số biến động | Tháng trước tính mọi khách, tháng này chỉ khách mở ứng dụng | Chuẩn hóa định nghĩa quần thể và so cả count/rate |
| Cohort chưa trưởng thành | Người vừa thuê hôm qua bị coi là không thuê lại trong 30 ngày | Chỉ dùng cohort đủ thời gian quan sát |
| Nhầm tương đối với tuyệt đối | Từ 20% lên 24% báo “tăng 20 điểm phần trăm” | Ghi đúng +4 điểm phần trăm, +20% tương đối |
| Sai lệch cơ cấu | Kênh khách hoặc loại sản phẩm thay đổi | Phân rã chỉ số, báo cáo theo nhóm và trọng số |
| Thiên lệch lựa chọn | So người tự mở tin với người không mở | Dùng nhóm phân ngẫu nhiên ban đầu cho ITT |
| Tương quan giả | X và Y cùng tăng theo mùa vụ | Kiểm tra xu hướng, biến nền và thứ tự thời gian |
| Suy diễn nhân quả | Trước–sau cải thiện nên gán hết cho chính sách | Thiết kế đối chứng hợp lệ, nêu rõ giả định |
| Quá nhiều phép thử | Chọn chỉ số hoặc nhóm có p-value thấp nhất | Định trước KPI/phân khúc; báo cáo tính khám phá và điều chỉnh phù hợp |
| Thiếu quy mô tác động | Chỉ báo “có ý nghĩa thống kê” | Báo cáo độ lớn, khoảng tin cậy, chi phí và tác động phụ |

Ngay cả một khác biệt có ý nghĩa thống kê cũng có thể quá nhỏ để đáng đầu tư. Ngược lại, chưa tìm thấy bằng chứng rõ ràng có thể do thiếu công suất kiểm định, chất lượng dữ liệu kém hoặc tác động thật sự nhỏ. Mỗi trường hợp dẫn tới hành động khác nhau.

## 13. Tự thực hành và đối chiếu

### Đề bài

Cho bảng giả định về cohort tháng 6: 10.000 người hoàn tất lượt thuê đầu, trong đó 2.400 người thuê lại trong 30 ngày. Tháng 5 có 8.000 người đủ điều kiện và 1.600 người thuê lại. Trong tháng 6, nhóm organic có 1.200/4.000 người thuê lại, nhóm paid 1.200/6.000. A/B ngẫu nhiên cấp người gồm A: 1.000/5.000 và B: 1.400/5.000.

Hãy xác định **loại câu hỏi**, **kết quả tính được** và **giới hạn kết luận** cho từng yêu cầu:

1. “Bao nhiêu phần trăm người dùng tháng 6 thuê lại?”
2. “Repeat30 tháng 6 tăng bao nhiêu so với tháng 5?”
3. “Organic có tỷ lệ thuê lại cao hơn paid bao nhiêu?”
4. “Số lượt xem trước lần thuê đầu có tương quan với Repeat30 không?”
5. “Lời nhắc có làm người dùng thuê lại nhiều hơn nếu được phân gửi không?”

### Tự đối chiếu

| Câu | Loại | Có thể kết luận từ dữ liệu đã cho |
| --- | --- | --- |
| 1 | **Quy mô** | \(2.400/10.000=24\%\). Đây là tỷ lệ trên cohort đã định nghĩa. |
| 2 | **Thay đổi** | \(24\%-20\%=+4\) điểm phần trăm, tức tăng tương đối 20%; chưa quy nguyên nhân. |
| 3 | **Khác biệt** | \(30\%-20\%=+10\) điểm phần trăm; chưa khẳng định do kênh tạo ra. |
| 4 | **Quan hệ** | **Chưa tính được.** Cần dữ liệu số lượt xem và Repeat30 **trên cùng người dùng**, cùng quy tắc thời gian, rồi kiểm tra quan hệ và yếu tố nhiễu. |
| 5 | **Tác động** | Chênh lệch A/B quan sát là \(28\%-20\%=+8\) điểm phần trăm. Có thể diễn giải ITT khi thiết kế và giả định nhân quả hợp lệ; cần bổ sung độ bất định và tác động kinh tế. |

Điểm quan trọng của câu 4 là **biết thiếu dữ liệu nào**, không cố suy ra mối quan hệ từ hai bảng tổng hợp không chứa biến số lượt xem. Điểm quan trọng của câu 5 là **biết điều kiện để phát biểu nhân quả**, không chỉ tính đúng phép trừ.

## 14. Mẫu nhận diện nhanh khi nhận yêu cầu mới

Trước khi truy vấn SQL, mở notebook Python/R hoặc xây dashboard, thử hoàn thành năm dòng sau:

~~~text
1. Câu hỏi gốc của người ra quyết định:
2. Đối tượng, đơn vị phân tích, phạm vi và mốc thời gian:
3. Chỉ số: định nghĩa, tử số, mẫu số, nguồn và cửa sổ đo:
4. Loại suy luận chính:
   [ ] Quy mô       -> mức hiện trạng
   [ ] Thay đổi     -> so theo thời gian
   [ ] Khác biệt    -> so giữa nhóm
   [ ] Quan hệ      -> X và Y cùng biến động/dự báo thế nào
   [ ] Tác động     -> hiệu ứng nhân quả của can thiệp X
5. Kết quả nào sẽ khiến người ra quyết định thay đổi hành động?
   Nếu là tác động: đâu là đối chứng và giả định nhận diện?
~~~

**Ghi nhớ:** Quy mô trả lời **“bao nhiêu?”**; thay đổi trả lời **“đã biến động ra sao?”**; khác biệt trả lời **“nhóm nào khác nhóm nào?”**; quan hệ trả lời **“các biến có liên hệ thế nào?”**; tác động trả lời **“điều gì sẽ xảy ra khác đi vì can thiệp?”**. Đi từ câu hỏi đúng đến dữ liệu và phương pháp phù hợp là nền tảng để đưa ra khuyến nghị phân tích có căn cứ.
