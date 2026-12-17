# Phân biệt một mục Likert với thang điểm tổng hợp từ nhiều mục

## 1. Vì sao cần phân biệt trước khi tính điểm khảo sát?

Trong **Data Analytics**, khảo sát giúp đo những khái niệm khó quan sát trực tiếp như cảm nhận về tính dễ sử dụng, niềm tin, sự hài lòng hoặc mức độ sẵn sàng giới thiệu sản phẩm. Cùng một bảng trả lời từ 1 đến 5 có thể xuất hiện hai thứ hoàn toàn khác nhau:

- **Một mục Likert (Likert-type item):** câu trả lời của người tham gia đối với **một phát biểu**, ví dụ “Quy trình đặt thuê dễ hiểu”, với các mức từ hoàn toàn không đồng ý đến hoàn toàn đồng ý.
- **Thang điểm tổng hợp từ nhiều mục (multi-item scale):** kết quả **kết hợp nhiều câu hỏi** được thiết kế nhằm đo **cùng một cấu trúc khái niệm** (construct), sau khi đã xác định chiều điểm, cách xử lý thiếu và có bằng chứng về chất lượng đo lường.

Không thể chỉ vì bốn cột đều có giá trị 1–5 mà lấy trung bình của chúng rồi gọi là một thang đo hợp lệ. Một câu hỏi về giá cả, một câu về lòng tin, một câu về tốc độ tải trang và một câu về ý định giới thiệu có thể phản ánh **nhiều khái niệm khác nhau**. Tổng hợp tùy tiện có thể che khuất vấn đề sản phẩm thực sự cần giải quyết.

Ngược lại, chỉ dùng một câu trả lời để kết luận về một cấu trúc rộng cũng có giới hạn. Ví dụ, mức đồng ý với câu “Tôi dễ tìm sản phẩm phù hợp” **không phải tự thân** thước đo đầy đủ của “toàn bộ chất lượng trải nghiệm đặt thuê”.

Bài học thuộc chương **Đo lường trong khảo sát**, gắn với nhiệm vụ của **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để mô tả và kiểm tra chất lượng đo lường, rồi đưa ra nhận định và khuyến nghị tương xứng với bằng chứng. Mục tiêu ở đây là **hiểu đúng phép đo trước khi dùng điểm khảo sát để phân khúc, kiểm định, thử nghiệm hoặc dự báo**.

Sau bài học, bạn sẽ có thể:

1. Chỉ ra sự khác biệt giữa **phân bố câu trả lời của một mục** và **điểm tổng hợp nhiều mục**.
2. Xây một bộ câu hỏi cùng hướng đo lường, xác định mục cần đảo chiều.
3. Tính điểm tổng hợp theo quy tắc đã công bố, không nhầm giá trị thiếu với mức trung lập.
4. Báo đúng cỡ mẫu, coverage, phân bố và độ bất định của từng kết quả.
5. Biết vai trò và giới hạn của kiểm tra tính nhất quán nội bộ, cấu trúc nhân tố và tính hợp lệ.
6. Diễn giải chênh lệch giữa nhóm hoặc trước–sau mà không nhầm đo lường với quan hệ nhân quả.

## 2. Khái niệm: mục Likert đơn lẻ, bộ mục và thang tổng hợp

| Khái niệm | Đơn vị được ghi nhận | Ví dụ | Điều có thể kết luận trực tiếp |
| --- | --- | --- | --- |
| **Một mục Likert** | Một lựa chọn có thứ tự của một người đối với một phát biểu | Q1: “Tôi dễ tìm được sản phẩm phù hợp” | Bao nhiêu người chọn 1, 2, 3, 4, 5; trung vị; tỷ lệ đồng ý với **Q1** |
| **Bộ nhiều mục** | Nhiều câu trả lời riêng biệt của một người | Q1, Q2, Q3, Q4 | Có thông tin về nhiều khía cạnh; **chưa chắc** kết hợp được |
| **Thang tổng hợp nhiều mục** | Một điểm dẫn xuất cho mỗi người, theo quy tắc cố định | Trung bình của bốn mục cùng đo sự thuận lợi, sau khi đảo Q3 | Một chỉ số đại diện cho **construct được định nghĩa**, nếu bằng chứng đo lường hỗ trợ |

Trong văn liệu, thuật ngữ **“Likert scale”** đôi khi bị dùng lẫn để chỉ một câu có năm mức hoặc một thang nhiều câu. Khi viết báo cáo, nên ghi rõ **“một mục Likert 5 mức”** hay **“điểm trung bình của bốn mục Likert 5 mức”** để người đọc biết chính xác đối tượng đo.

**Quy tắc quan trọng:** thang nhiều mục không chỉ là một phép cộng. Nó cần một lý do lý thuyết và kiểm tra thực nghiệm để giải thích vì sao các mục có thể đại diện cho cùng một khái niệm. Nếu các mục thuộc nhiều chiều, có thể cần **các thang con** thay vì một điểm chung.

### Mức trả lời có thứ tự, không tự có khoảng cách bằng nhau

Giả sử cùng một câu hỏi:

| Mã | Nhãn trả lời |
| ---: | --- |
| 1 | Hoàn toàn không đồng ý |
| 2 | Không đồng ý |
| 3 | Không đồng ý cũng không phản đối |
| 4 | Đồng ý |
| 5 | Hoàn toàn đồng ý |

Ta biết mức **5 > 4 > 3 > 2 > 1** về độ đồng ý. Nhưng từ nhãn này chưa chứng minh khoảng cách cảm nhận giữa 1 và 2 **bằng** khoảng cách giữa 4 và 5. Một mục đơn lẻ về bản chất là **biến thứ bậc (ordinal)**.

Vì thế, các cách mô tả an toàn cho **một mục** thường là bảng tần suất, tỷ lệ theo mức, trung vị và phân vị phù hợp. Người phân tích đôi khi cũng báo **mean 1–5** để so sánh mô tả, nhưng phải ghi đó là **quy ước mã hóa** và cân nhắc đặc tính ordinal của dữ liệu. Với một **điểm tổng hợp nhiều mục đã được kiểm tra thích hợp**, một số ứng dụng có thể xử lý gần như liên tục để phân tích, nhưng đó là **giả định cần biện hộ**, không phải quyền lợi tự động của mọi bảng khảo sát.

## 3. Viết một hợp đồng đo lường trước khi tạo điểm

Tình huống giả định: một nền tảng đặt thuê muốn biết người dùng có thấy **trải nghiệm tìm và thực hiện đặt thuê thuận lợi** hay không. Câu hỏi kinh doanh có thể là:

> “Nhóm người dùng App và Web khác nhau thế nào về cảm nhận thuận lợi khi đặt thuê, và vấn đề nổi bật nằm ở câu hỏi nào?”

Một hợp đồng đo lường tối thiểu:

| Thành phần | Định nghĩa cho ví dụ |
| --- | --- |
| **Construct dự định đo** | Cảm nhận thuận lợi khi tìm và tiến hành đặt thuê |
| **Đối tượng** | Người đã hoàn tất một phiên khảo sát hợp lệ sau trải nghiệm đặt thuê |
| **Đơn vị quan sát** | Một respondent_id duy nhất; dữ liệu demo có một lần trả lời/người |
| **Thời điểm hỏi** | Sau trải nghiệm vừa diễn ra, cùng mốc tham chiếu cho mọi người |
| **Cấu trúc** | Bốn phát biểu Q1–Q4 về các khía cạnh liên quan |
| **Lựa chọn trả lời** | 1–5 như bảng ở mục 2; 3 là mức trung lập, **không phải dữ liệu thiếu** |
| **Mục đảo chiều** | Q3 là phát biểu tiêu cực; đổi điểm bằng 6 − Q3 |
| **Quy tắc điểm minh họa** | Trung bình các mục sau khi đồng hướng, yêu cầu trả lời **ít nhất 3/4 mục** |
| **Phạm vi điểm** | Từ 1 đến 5; **điểm cao hơn = cảm nhận thuận lợi hơn** |
| **Khả năng so sánh** | Chỉ phân tích mô tả; bộ dữ liệu nhỏ chưa chứng minh tính hợp lệ hay tương đương đo lường |

Việc chọn ngưỡng ít nhất 3/4 ở đây là **quy ước phục vụ ví dụ**, không phải chuẩn chung. Với thang đo đã được chuẩn hóa/published, phải ưu tiên **hướng dẫn chấm điểm chính thức** của thang đó. Ngưỡng thiếu và cách đảo chiều cần được quyết định **trước khi xem kết quả nhóm**, tránh điều chỉnh cho chênh lệch trở nên hấp dẫn hơn.

## 4. Bốn mục cùng hướng tới một construct: thiết kế và cảnh báo

| Mã | Phát biểu khảo sát | Cùng chiều với điểm thuận lợi? | Quy tắc |
| --- | --- | --- | --- |
| **Q1** | Tôi dễ tìm được sản phẩm phù hợp để đặt thuê. | Có | Giữ 1–5 |
| **Q2** | Các bước đặt thuê dễ hiểu. | Có | Giữ 1–5 |
| **Q3** | Tôi gặp nhiều trục trặc khi đặt thuê. | **Không** | Đảo: 6 − điểm gốc |
| **Q4** | Tôi tự tin có thể hoàn tất việc đặt thuê. | Có | Giữ 1–5 |

Những câu này **có khả năng liên quan** tới cảm nhận thuận lợi, nhưng **chưa đủ chứng cứ** rằng chúng là một thang duy nhất. Q1 nói về tìm sản phẩm, Q2 về hiểu quy trình, Q3 về lỗi/trục trặc, Q4 về tự tin hoàn tất. Cần xem xét nội dung, cách người dùng hiểu câu và cấu trúc tương quan trước khi quyết định gộp.

### Vì sao có mục đảo chiều?

Nếu người dùng **rất đồng ý** với “Tôi gặp nhiều trục trặc”, điểm gốc Q3 = 5 thể hiện trải nghiệm **kém thuận lợi**, ngược với Q1/Q2/Q4. Muốn mọi mục có cùng hướng “điểm cao = tốt”, quy tắc cho thang 1–5 là:

\[
Q3_{\text{đã đảo}} = 1+5-Q3_{\text{gốc}}=6-Q3_{\text{gốc}}.
\]

| Q3 gốc | 1 | 2 | 3 | 4 | 5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Q3 đảo | **5** | **4** | **3** | **2** | **1** |

**Không đảo các mục đã cùng chiều.** Không biến giá trị thiếu Q3 thành 6 hoặc một số điểm không hợp lệ: đảo chiều chỉ áp dụng cho **giá trị đã biết trong phạm vi 1–5**. Nếu dùng thang 0–4, công thức sẽ khác (0+4−x).

Phát biểu phủ định có thể gây khó hiểu hoặc tạo **hiệu ứng phương pháp** (method effect): người trả lời có thể đọc lướt, hiểu sai dấu phủ định. Không nên thêm câu đảo chiều chỉ để “chống trả lời cho có” rồi mặc định nó tăng chất lượng. Cần kiểm tra nội dung và trải nghiệm trả lời.

## 5. Bộ dữ liệu giả định: tám người trả lời

Giả sử khảo sát gửi tới **12 người đủ điều kiện, mỗi người một lời mời**, có **8 người trả lời** được nhận diện duy nhất. Tỷ lệ phản hồi **8/12 = 66,67%** là tỷ lệ **trên số người được mời**; nó không chứng minh tám người trả lời đại diện cho cả mười hai người hoặc mọi người dùng nền tảng.

Đây là dữ liệu học tập **giả định**, không phải kết quả khảo sát thật. NA nghĩa là người tham gia **bỏ trống một mục**, khác với mức 3 “trung lập”.

| Người | Kênh | Q1 | Q2 | Q3 gốc (trục trặc) | Q4 |
| --- | --- | ---: | ---: | ---: | ---: |
| **R01** | App | 5 | 4 | 1 | 5 |
| **R02** | App | 4 | 4 | 2 | 4 |
| **R03** | App | 3 | 4 | 3 | 4 |
| **R04** | App | 5 | 5 | 1 | **NA** |
| **R05** | Web | 2 | 3 | 4 | 2 |
| **R06** | Web | 3 | 3 | 3 | 3 |
| **R07** | Web | 4 | 2 | 4 | 2 |
| **R08** | Web | **NA** | 2 | 5 | 1 |

Nhận xét ban đầu:

- Mỗi respondent_id có một dòng: **8 người**, chia App = 4, Web = 4.
- Có **32 ô câu hỏi dự kiến** (8 × 4), trong đó **30 ô đã trả lời** và **2 ô NA**.
- Q1 thiếu ở R08; Q4 thiếu ở R04; Q2 và Q3 đủ 8 phản hồi.
- Một số người chọn 3; đó là câu trả lời **hợp lệ**, không được tính là bỏ trống.
- Bộ dữ liệu quá nhỏ để kết luận thang đo đã được kiểm định hoặc suy ra khác biệt đáng tin cho quần thể.

## 6. Phân tích một mục Likert: giữ nguyên phân bố câu trả lời

Xét riêng **Q1: “Tôi dễ tìm được sản phẩm phù hợp”**. Với một mục, điểm dữ liệu là lựa chọn 1–5 của từng người; nó **chưa phải** điểm tổng hợp của cảm nhận thuận lợi.

### Bảng tần suất của Q1

| Lựa chọn | Số người chọn | Tỷ lệ trên 7 người trả lời Q1 |
| --- | ---: | ---: |
| 1 – Hoàn toàn không đồng ý | 0 | 0,00% |
| 2 – Không đồng ý | 1 | 14,29% |
| 3 – Trung lập | 2 | 28,57% |
| 4 – Đồng ý | 2 | 28,57% |
| 5 – Hoàn toàn đồng ý | 2 | 28,57% |
| **Tổng có câu trả lời Q1** | **7** | **100%** |
| **Thiếu Q1** | **1** | **1/8 người khảo sát = 12,50%** |

Tỷ lệ **đồng ý hoặc hoàn toàn đồng ý**, thường gọi **top-two-box** cho thang năm mức này:

\[
\text{Top-two-box}_{Q1}
=\frac{n(Q1\in\{4,5\})}{n(Q1\text{ hợp lệ})}
=\frac{4}{7}
=\mathbf{57{,}14\%}.
\]

**Định nghĩa mẫu số là 7 người trả lời Q1**, không phải tám người trả lời toàn bộ bảng khảo sát và cũng không phải mười hai người được mời. Việc đưa người thiếu Q1 vào nhóm “không đồng ý” sẽ làm lệch kết quả.

Các số mô tả bổ sung:

- **Trung vị Q1 = 4**, có thể diễn giải người trả lời điển hình nằm quanh mức đồng ý.
- **Mean mã số Q1 = 26/7 ≈ 3,71/5**, nếu tổ chức có chính sách báo mean của mục thứ bậc, phải ghi rõ đây là trung bình theo **mã 1–5**, không phải khoảng cách tâm lý đã được chứng minh bằng nhau.
- **App:** 3/4 người trả lời Q1 chọn 4 hoặc 5 (**75%**).
- **Web:** 1/3 người có Q1 hợp lệ chọn 4 hoặc 5 (**33,33%**); R08 không trả lời Q1.

Chênh lệch 75% so với 33,33% chỉ là **mô tả của bảy người có phản hồi Q1**. Không khẳng định App tốt hơn Web nói chung hay App **gây ra** cảm nhận tốt hơn: cỡ mẫu rất nhỏ, người dùng tự chọn kênh và người không phản hồi có thể khác.

### Biểu đồ cho một mục

**Cột tần suất** hoặc **cột tỷ trọng 100% theo các mức 1–5** giúp nhìn phân bố, trung lập và phần phản đối. Nếu so nhóm, nên giữ **đủ năm mức**, cùng thứ tự và công bố **n trả lời hợp lệ**. Đừng chỉ hiện số mean 3,71 rồi bỏ mất thông tin rằng có người chọn 2 và một người không trả lời.

## 7. Xây điểm tổng hợp: đồng hướng, đủ mục, rồi mới tính

Quy trình chấm điểm dự kiến:

1. Xác nhận Q1–Q4 đều thuộc bộ câu đã được thiết kế để đo construct chung.
2. Kiểm tra mã trả lời của mỗi mục chỉ thuộc 1–5 hoặc NA; không nhận chuỗi lỗi như giá trị hợp lệ.
3. Đảo Q3 thành **6 − Q3 gốc**, giữ Q1, Q2, Q4.
4. Đếm số mục đã trả lời trên **bốn mục đã đồng hướng**.
5. Theo quy tắc minh họa, chỉ tính điểm khi **trả lời ít nhất 3/4 mục**.
6. Tính **trung bình các mục hợp lệ sau đảo chiều** cho mỗi người, giữ NA nếu không đủ mục.
7. Tổng hợp điểm **ở cấp người**, báo số người đủ điều kiện, số người có điểm, tỷ lệ thiếu và số mục thực trả lời.

Gọi \(x_{ij}^{*}\) là điểm của người \(i\) ở mục \(j\) sau khi đồng hướng, và \(A_i\) là tập các mục có điểm:

\[
m_i=|A_i|,\qquad
S_i=
\begin{cases}
\displaystyle\frac{1}{m_i}\sum_{j\in A_i}x_{ij}^{*},&m_i\ge 3,\\
\mathrm{NA},&m_i<3.
\end{cases}
\]

Với cách này, \(S_i\in[1,5]\) và **cao hơn nghĩa là thuận lợi hơn**. Nếu dùng điểm tổng cho bốn mục đầy đủ, tổng có phạm vi 4–20; **không được so tổng thô của người trả lời ba mục với tổng thô của người trả lời bốn mục**. Có thể dùng 4 × điểm trung bình như điểm tổng đã chuẩn hóa khi cần, nhưng phải gắn nhãn rõ và kiểm tra hướng dẫn chấm điểm của thang chính thức.

**Cảnh báo:** trung bình trên các mục còn lại mặc định mỗi mục được trả lời có trọng số như nhau, nhưng cấu trúc mục thiếu có thể làm đổi khía cạnh được đại diện. Cho phép 3/4 ở đây chỉ là một lựa chọn minh họa; cần kiểm tra độ nhạy, mẫu hình thiếu và yêu cầu của thiết kế đo lường.

## 8. Tính tay điểm tổng hợp và đối soát

| Người | Q1 | Q2 | Q3 **đã đảo** | Q4 | Số mục có điểm | Điểm trung bình |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| R01 | 5 | 4 | 5 | 5 | 4 | **4,75** |
| R02 | 4 | 4 | 4 | 4 | 4 | **4,00** |
| R03 | 3 | 4 | 3 | 4 | 4 | **3,50** |
| R04 | 5 | 5 | 5 | NA | 3 | **5,00** |
| R05 | 2 | 3 | 2 | 2 | 4 | **2,25** |
| R06 | 3 | 3 | 3 | 3 | 4 | **3,00** |
| R07 | 4 | 2 | 2 | 2 | 4 | **2,50** |
| R08 | NA | 2 | 1 | 1 | 3 | **1,33** |

Ví dụ tính tay:

- **R01:** Q3 gốc = 1 nên Q3 đảo = 5; điểm = (5 + 4 + 5 + 5)/4 = **4,75**.
- **R04:** Q4 thiếu, nhưng ba mục có điểm đều bằng 5; theo quy tắc ít nhất 3/4, điểm = (5 + 5 + 5)/3 = **5,00**.
- **R08:** Q1 thiếu; Q3 gốc = 5 được đảo thành 1; điểm = (2 + 1 + 1)/3 = **1,333…**.

Trên tám người khảo sát:

- Có **8/8 người đủ ít nhất 3/4 mục**, nên 8 người có điểm tổng hợp theo quy tắc đã chọn.
- Có **6/8 người trả lời đủ bốn mục**, **2/8 người chỉ trả lời ba mục**.
- **Mean của điểm theo người** = \((4{,}75+4+3{,}5+5+2{,}25+3+2{,}5+1{,}333\ldots)/8\approx\mathbf{3{,}29/5}\).
- **Median của tám điểm theo người** = \((3+3{,}5)/2=\mathbf{3{,}25/5}\).
- **App:** mean của bốn điểm = **4,31/5** (n=4).
- **Web:** mean của bốn điểm ≈ **2,27/5** (n=4).

Các con số này là **kết quả của quy tắc chấm điểm áp dụng cho bộ dữ liệu giả định**, không xác lập thang bốn mục đã có giá trị đo lường khoa học.

### Thử độ nhạy với quy tắc không cho thiếu mục

Nếu chỉ giữ người trả lời **đủ 4/4 mục**:

- Loại khỏi phép tính điểm nhóm **R04 và R08**, còn **6 người**.
- Mean của sáu điểm đầy đủ = \(20/6\approx\mathbf{3{,}33/5}\).
- Mean theo quy tắc đủ 3/4 là **3,29/5** trên 8 người.

Hai mean khác nhau vì **đối tượng đủ điều kiện khác nhau**, không nhất thiết vì lỗi phần mềm. Nếu kết luận thay đổi mạnh khi thay ngưỡng thiếu, cần báo độ nhạy và điều tra nguyên nhân thiếu. Không nên chọn ngưỡng sau khi đã biết phương án nào cho chênh lệch App–Web ấn tượng hơn.

## 9. Không đồng nhất tỷ lệ đồng ý của Q1 với tỷ lệ “điểm cao” của thang tổng hợp

Với Q1, **top-two-box = 4/7 = 57,14%**, nghĩa là bốn trong bảy người có câu trả lời Q1 chọn **4 hoặc 5 cho phát biểu cụ thể**.

Với thang tổng hợp, nếu người phân tích **tự đặt quy tắc minh họa** “điểm trung bình từ 4,00 trở lên”, có **R01, R02, R04** đạt ngưỡng, tức **3/8 = 37,50%**. Đây không phải top-two-box của một mục; nó là **tỷ lệ người có điểm tổng hợp đạt ngưỡng 4** theo quy tắc cần được nêu rõ.

| Chỉ số | Tử số | Mẫu số | Kết quả | Điều được mô tả |
| --- | ---: | ---: | ---: | --- |
| **Q1 top-two-box** | 4 người chọn Q1 = 4 hoặc 5 | 7 người trả lời Q1 | **57,14%** | Đồng ý với **một phát biểu** |
| **Điểm tổng hợp ≥ 4** | 3 người đạt ngưỡng | 8 người có điểm tổng hợp | **37,50%** | Điểm **bốn mục đã kết hợp** vượt ngưỡng minh họa |

**Không so hai phần trăm này như hai ước lượng của cùng một đại lượng.** Thang tổng hợp được kỳ vọng phản ánh construct rộng hơn; điểm tổng hợp của một người có thể thấp dù họ rất đồng ý với Q1 nhưng không đồng ý với các mục khác.

Khi báo cáo, phải ghi **tên chỉ số, cách chấm, điểm cắt và mẫu số**. “Tỷ lệ hài lòng” là nhãn quá mơ hồ nếu không biết là một câu hỏi hài lòng duy nhất, trung bình nhiều câu hay tỷ lệ trên một ngưỡng.

## 10. Phản hồi, thiếu mục và tính đại diện: ba mẫu số khác nhau

Trong giả định có:

1. **12 người được mời hợp lệ**, mỗi người một lời mời.
2. **8 người gửi biểu mẫu**, tỷ lệ phản hồi **8/12 = 66,67%**.
3. **7 người trả lời Q1**, tỷ lệ trả lời Q1 trong nhóm phản hồi **7/8 = 87,50%**.
4. **8 người đủ điều kiện có điểm tổng hợp** theo quy tắc 3/4 mục.
5. **6 người trả lời đủ cả bốn mục**, tỷ lệ hoàn thành toàn bộ bốn mục **6/8 = 75,00%**.

Mỗi tỷ lệ dùng **một mẫu số khác nhau** và trả lời một câu hỏi riêng. Không gọi 7/8 là tỷ lệ phản hồi khảo sát, vì nó chỉ tính người trả lời Q1 trong số tám người đã tham gia.

### Thiếu dữ liệu không đồng nghĩa mức trung lập

Các trạng thái sau phải được phân biệt:

- **3:** người tham gia chọn mức “không đồng ý cũng không phản đối”.
- **NA/không trả lời:** không có dữ liệu cho phát biểu.
- **Không áp dụng:** câu hỏi không phù hợp và người dùng chọn lựa chọn riêng, nếu khảo sát cung cấp.
- **Bị bỏ qua theo nhánh logic (skip):** câu hỏi không được hiển thị vì điều kiện thiết kế.
- **Mã lỗi:** giá trị ngoài phạm vi 1–5 hoặc dữ liệu chưa được đồng bộ đúng.

Không nên tự mã hóa tất cả thành 3. Nếu người bỏ trống có xu hướng trải nghiệm rất tệ, việc gán trung lập sẽ làm dịu tỷ lệ tiêu cực giả. Với khảo sát sản xuất, cần phân tích **mẫu hình thiếu theo câu hỏi, thiết bị, nhóm người dùng và thời điểm** trước khi quyết định cách xử lý.

### Nonresponse bias

Tỷ lệ phản hồi 66,67% **không chứng minh mẫu đại diện**. Tám người trả lời có thể là người yêu thích hoặc khó chịu với trải nghiệm hơn bốn người không trả lời. Cần so sánh đặc điểm **được phép sử dụng** của nhóm phản hồi với nhóm được mời, kiểm tra cơ chế phát lời mời, đánh giá trọng số nếu thiết kế lấy mẫu hỗ trợ, và báo giới hạn suy rộng. Một tỷ lệ trả lời cao cũng không tự loại bỏ nonresponse bias.

## 11. Python pandas: tính cả thống kê từng mục và điểm nhiều mục

Khối mã dưới đây tự tạo tám phản hồi giả định, kiểm tra miền giá trị, đảo Q3 và tính điểm theo hợp đồng bài. Nó **không được thực thi trong bước soạn nội dung này**; người học có thể chạy trong môi trường Python có pandas và NumPy.

~~~python
import numpy as np
import pandas as pd

survey = pd.DataFrame({
    "respondent_id": [
        "R01", "R02", "R03", "R04",
        "R05", "R06", "R07", "R08"
    ],
    "channel": ["App"] * 4 + ["Web"] * 4,
    "q1": [5, 4, 3, 5, 2, 3, 4, np.nan],
    "q2": [4, 4, 4, 5, 3, 3, 2, 2],
    "q3": [1, 2, 3, 1, 4, 3, 4, 5],  # Mục tiêu cực.
    "q4": [5, 4, 4, np.nan, 2, 3, 2, 1],
})
items_original = ["q1", "q2", "q3", "q4"]

# Gate 0: một người một dòng; chỉ nhận mã Likert 1–5 hoặc NA.
assert len(survey) == 8
assert survey["respondent_id"].notna().all()
assert survey["respondent_id"].is_unique
assert set(survey["channel"]) == {"App", "Web"}
survey[items_original] = survey[items_original].apply(
    pd.to_numeric, errors="raise"
)
for column in items_original:
    assert survey[column].dropna().isin([1, 2, 3, 4, 5]).all()

# Gate 1: đếm phản hồi, phân biệt NA với mức trung lập = 3.
assert survey[items_original].notna().sum().sum() == 30
assert survey[items_original].isna().sum().sum() == 2
assert survey["q1"].count() == 7
assert survey["q4"].count() == 7
assert survey["q2"].count() == 8
assert survey["q3"].count() == 8

# Một mục Likert: phân bố Q1, giữ tất cả năm mức kể cả mức không có ai.
q1_frequency = (
    survey["q1"].value_counts(dropna=True)
    .reindex([1, 2, 3, 4, 5], fill_value=0)
    .sort_index()
)
q1_valid_n = int(survey["q1"].count())
q1_top_two_n = int(survey["q1"].isin([4, 5]).sum())
q1_top_two_pct = 100 * q1_top_two_n / q1_valid_n

assert q1_frequency.tolist() == [0, 1, 2, 2, 2]
assert q1_valid_n == 7
assert q1_top_two_n == 4
assert np.isclose(q1_top_two_pct, 100 * 4 / 7)
assert survey["q1"].median() == 4

# Gate 2: đảo Q3 trước khi tạo điểm. NA vẫn giữ NA nếu có.
survey["q3_reversed"] = 6 - survey["q3"]
score_columns = ["q1", "q2", "q3_reversed", "q4"]
survey["n_items_answered"] = survey[score_columns].notna().sum(axis=1)

# Chính sách minh họa: có ít nhất 3 trong 4 mục.
minimum_answered = 3
survey["scale_mean"] = (
    survey[score_columns].mean(axis=1)
    .where(survey["n_items_answered"].ge(minimum_answered))
)
survey["scale_rescaled_sum4"] = 4 * survey["scale_mean"]

assert survey["n_items_answered"].tolist() == [4, 4, 4, 3, 4, 4, 4, 3]
assert survey["scale_mean"].notna().sum() == 8
assert survey["scale_mean"].between(1, 5).all()
assert np.isclose(survey.loc[0, "scale_mean"], 4.75)
assert np.isclose(survey.loc[3, "scale_mean"], 5.0)
assert np.isclose(survey.loc[7, "scale_mean"], 4 / 3)

# So sánh thống kê theo người: không đếm 4 mục như 4 người.
overall_mean = survey["scale_mean"].mean()
overall_median = survey["scale_mean"].median()
complete_case_mean = survey.loc[
    survey["n_items_answered"].eq(4), "scale_mean"
].mean()
scale_at_least_4_n = int(survey["scale_mean"].ge(4).sum())

assert np.isclose(overall_mean, 79 / 24)
assert np.isclose(overall_median, 3.25)
assert np.isclose(complete_case_mean, 20 / 6)
assert scale_at_least_4_n == 3

by_channel = (
    survey.groupby("channel")
    .agg(
        n_respondents=("respondent_id", "nunique"),
        n_with_scale=("scale_mean", "count"),
        mean_scale=("scale_mean", "mean"),
        median_scale=("scale_mean", "median"),
    )
)
assert by_channel.loc["App", "n_respondents"] == 4
assert by_channel.loc["Web", "n_respondents"] == 4
assert np.isclose(by_channel.loc["App", "mean_scale"], 4.3125)
assert np.isclose(by_channel.loc["Web", "mean_scale"], 109 / 48)

print("Q1 frequency (n = 7):")
print(q1_frequency)
print("Q1 top-two-box:", round(q1_top_two_pct, 2), "%")
print(survey[[
    "respondent_id", "channel", "q3", "q3_reversed",
    "n_items_answered", "scale_mean"
]].round(2))
print("Overall composite mean:", round(overall_mean, 2))
print("Complete-case mean:", round(complete_case_mean, 2))
print("By channel:")
print(by_channel.round(2))
~~~

### Các điểm kỹ thuật cần hiểu

- **Mã 3 không biến thành NA**: đây là lựa chọn trung lập hợp lệ.
- **Q3 đảo bằng 6 − q3**, vì các lựa chọn được mã hóa từ 1 đến 5; hướng điểm phải được kiểm tra trước khi tính.
- **n_items_answered** đếm số mục không thiếu **sau khi đặt cùng chiều**; trong ví dụ có 6 người đủ bốn mục và 2 người đủ ba mục.
- **scale_mean** nằm trên thang 1–5; còn **scale_rescaled_sum4** có thể nhận giá trị không nguyên như \(4\times(4/3)=5{,}33\) cho R08. Đó là tổng quy đổi, **không phải tổng bốn câu thực trả lời**.
- **Mean của tám điểm cá nhân** khác với việc lấy trung bình của **toàn bộ 30 ô trả lời**: cách thứ hai cho người trả lời bốn mục trọng số cao hơn người trả lời ba mục và có thể trả lời câu hỏi khác.
- **groupby** theo channel là mô tả; khi so App/Web phải nêu n=4 mỗi bên, không coi các chênh lệch là kết luận đại diện.

## 12. Trực quan hóa: một mục và một thang tổng hợp cần những hình khác nhau

**Đối với một mục Q1:** nên bắt đầu từ **biểu đồ cột có thứ tự 1–5**, giữ cả mức có tần suất 0 và đặt chú thích n hợp lệ/thiếu. Biểu đồ cột chồng 100% theo kênh cũng phù hợp, nhưng phải công bố số người ở từng kênh.

**Đối với điểm tổng hợp:** có thể dùng dot plot/boxplot/histogram của **điểm mỗi người**, nhưng cần ghi chính sách chấm điểm, khoảng 1–5, n có điểm và mức thiếu. Với n=4 mỗi kênh như ví dụ, **vẽ từng điểm cá nhân** hữu ích hơn chỉ hiện hai cột mean; tuy nhiên, trên báo cáo công khai cần cân nhắc quyền riêng tư, tránh để lộ phản hồi cá nhân.

~~~python
import matplotlib.pyplot as plt

# Hình 1: Q1 là một mục thứ bậc.
fig, ax = plt.subplots(figsize=(8, 4))
ax.bar([1, 2, 3, 4, 5], q1_frequency.values)
ax.set_xticks([1, 2, 3, 4, 5])
ax.set_xlabel("Q1: mức đồng ý từ 1 đến 5")
ax.set_ylabel("Số phản hồi")
ax.set_title("Phân bố Q1: n hợp lệ = 7, thiếu = 1")
ax.set_ylim(bottom=0)
fig.tight_layout()
plt.show()

# Hình 2: mỗi điểm là điểm tổng hợp của một người.
fig, ax = plt.subplots(figsize=(8, 4))
for pos, channel in enumerate(["App", "Web"], start=1):
    values = survey.loc[
        survey["channel"].eq(channel), "scale_mean"
    ].dropna()
    ax.scatter(
        [pos] * len(values), values, s=60, alpha=0.75,
        label=f"{channel}: n={len(values)}"
    )
    ax.hlines(
        values.mean(), pos - 0.22, pos + 0.22,
        linewidth=2.5
    )

ax.set_xticks([1, 2])
ax.set_xticklabels(["App", "Web"])
ax.set_ylim(1, 5)
ax.set_ylabel("Điểm trung bình 4 mục đã đồng hướng (1–5)")
ax.set_title("Điểm tổng hợp minh họa, yêu cầu ít nhất 3/4 mục")
ax.legend()
fig.tight_layout()
plt.show()
~~~

**Không đặt hai hình cạnh nhau rồi so chiều cao 57,14% và mean 3,29 như cùng đơn vị.** Hình Q1 là **phân bố lựa chọn một mục**; hình điểm tổng hợp thể hiện **một điểm dẫn xuất trên mỗi người**. Mỗi hình cần nhãn metric và mẫu số riêng.

## 13. R: xử lý đảo chiều và tính điểm không che mất NA

Người học dùng **R** có thể làm cùng phép tính với dữ liệu tự chứa. Ví dụ dưới đây là lựa chọn thay thế để thực hành, không yêu cầu chạy Python trước.

~~~r
library(tibble)
library(dplyr)

survey <- tibble(
  respondent_id = sprintf("R%02d", 1:8),
  channel = c(rep("App", 4), rep("Web", 4)),
  q1 = c(5, 4, 3, 5, 2, 3, 4, NA_real_),
  q2 = c(4, 4, 4, 5, 3, 3, 2, 2),
  q3 = c(1, 2, 3, 1, 4, 3, 4, 5),
  q4 = c(5, 4, 4, NA_real_, 2, 3, 2, 1)
)

stopifnot(nrow(survey) == 8L)
stopifnot(!anyDuplicated(survey$respondent_id))

survey$q3_reversed <- 6 - survey$q3
item_values <- survey[, c("q1", "q2", "q3_reversed", "q4")]
survey$n_items_answered <- rowSums(!is.na(item_values))
survey$scale_mean <- ifelse(
  survey$n_items_answered >= 3,
  rowMeans(item_values, na.rm = TRUE),
  NA_real_
)

q1_valid <- sum(!is.na(survey$q1))
q1_top_two <- sum(survey$q1 %in% c(4, 5))
q1_top_two_pct <- 100 * q1_top_two / q1_valid

stopifnot(q1_valid == 7L)
stopifnot(q1_top_two == 4L)
stopifnot(isTRUE(all.equal(mean(survey$scale_mean), 79 / 24)))
stopifnot(sum(survey$n_items_answered == 4) == 6L)

by_channel <- survey %>%
  group_by(channel) %>%
  summarise(
    n_respondents = n(),
    n_with_scale = sum(!is.na(scale_mean)),
    mean_scale = mean(scale_mean, na.rm = TRUE),
    .groups = "drop"
  )

print(q1_top_two_pct)
print(survey)
print(by_channel)
~~~

**Lưu ý:** khi dùng các công cụ có mặc định na.rm khác nhau, phải nêu rõ bạn đang loại dữ liệu thiếu khỏi phép tính nào. Không chuyển NA thành 3 chỉ để hàm chạy được. Nếu một người không trả lời mục nào, rowMeans với na.rm=TRUE có thể tạo NaN; quy tắc ngưỡng ít nhất 3/4 ở ví dụ trên yêu cầu người đó có điểm **NA**, không phải 0 hoặc 3.

## 14. Độ tin cậy: nhiều mục không tự tạo một thang đáng tin

Một thang nhiều mục được thiết kế tốt cần có bằng chứng rằng các mục **cùng phản ánh construct được định nghĩa** và cho kết quả đủ ổn định trong điều kiện đo. Có thể xem xét:

| Kiểm tra | Câu hỏi | Không chứng minh được điều gì một mình |
| --- | --- | --- |
| **Tương quan giữa các mục** | Các mục có đi cùng chiều sau đảo điểm? | Tương quan cao không chứng minh cùng một construct |
| **Tương quan item–total đã hiệu chỉnh** | Mục có liên hệ với tổng điểm của các mục còn lại? | Không chứng minh nội dung đã được bao phủ đầy đủ |
| **Cronbach's alpha** | Mức nhất quán nội bộ theo một tập giả định? | Alpha cao **không** đồng nghĩa thang một chiều, hợp lệ hoặc không thiên lệch |
| **McDonald's omega** | Ước lượng độ tin cậy dựa trên một mô hình nhân tố được xác định | Phụ thuộc cấu trúc và mức phù hợp mô hình; không tự chứng minh validity |
| **Kiểm tra test–retest** | Điểm có ổn định khi construct được kỳ vọng ổn định? | Nếu trải nghiệm thật thay đổi, điểm thay đổi không nhất thiết là lỗi |
| **Phỏng vấn nhận thức/cognitive interview** | Người trả lời hiểu từng câu và lựa chọn như dự định? | Chưa ước lượng hết sai số và độ ổn định ở quần thể |

Với \(k\) mục, công thức Cronbach's alpha thường gặp:

\[
\alpha=\frac{k}{k-1}
\left(1-\frac{\sum_{j=1}^{k}s_j^2}{s_{\mathrm{sum}}^2}\right),
\]

trong đó \(s_j^2\) là phương sai của mục \(j\) và \(s_{\mathrm{sum}}^2\) là phương sai **tổng các mục đã đồng hướng**. Một số diễn giải alpha như ước lượng độ tin cậy cần các giả định như mức độ một chiều, cấu trúc sai số và điều kiện gần **tau-equivalence**; thực tế các giả định có thể không đạt.

**Không tính alpha cho một mục duy nhất:** công thức không có ý nghĩa với \(k=1\). Không kết luận “thang đáng tin” chỉ vì alpha vượt một ngưỡng máy móc; số mục nhiều và câu hỏi trùng lặp có thể đẩy alpha lên mà không tăng giá trị nội dung.

Bộ ví dụ chỉ có **8 người** là quá nhỏ để dùng làm bằng chứng vững chắc về cấu trúc và độ tin cậy. Bài chủ ý **không công bố alpha, omega, hệ số tương quan giả hay p-value** từ bộ dữ liệu giả định. Khi làm nghiên cứu thật, cần thiết kế cỡ mẫu theo mục đích, kiểm tra dữ liệu thiếu và chọn phương pháp phù hợp với các mục ordinal.

## 15. Tính hợp lệ và cấu trúc: điểm gộp có thực sự đo điều cần đo?

**Reliability** hỏi điểm có ổn định/nhất quán theo mô hình đo lường hay không. **Validity** hỏi bằng chứng có hỗ trợ **cách diễn giải và sử dụng điểm** cho mục đích cụ thể hay không. Một thang có thể nhất quán nhưng vẫn đo sai thứ doanh nghiệp quan tâm.

### Kiểm tra nội dung và quá trình trả lời

- **Content validity:** các mục có bao phủ đủ các khía cạnh quan trọng của “trải nghiệm đặt thuê thuận lợi” hay chỉ nói về thao tác giao diện?
- **Response process:** người trả lời có hiểu Q3 phủ định đúng không; cùng nhãn mức độ đồng ý có được hiểu nhất quán?
- **Đối tượng:** câu hỏi có phù hợp cả người từng thuê thành công và người bỏ giữa chừng? Nếu khảo sát chỉ gửi người hoàn tất, thang có thể bỏ qua người gặp nhiều trục trặc nhất.
- **Thời điểm:** đo ngay sau một lần đặt thuê khác với đo đánh giá chung sáu tháng; không nhất thiết có cùng construct và sai số.

### Kiểm tra cấu trúc trong dữ liệu

Nếu dự định tổng hợp bốn mục thành một điểm, cần kiểm tra xem dữ liệu có phù hợp một **nhân tố chung** hay chứa nhiều chiều tách biệt. Các công cụ thường gặp:

- **Phân tích nhân tố khám phá (EFA)** trong giai đoạn phát triển thang, khi cấu trúc chưa rõ.
- **Phân tích nhân tố khẳng định (CFA)** khi có giả thuyết cấu trúc cụ thể cần kiểm tra trên dữ liệu thích hợp.
- Đối với mục ordinal, có thể cân nhắc **tương quan polychoric** và phương pháp ước lượng phù hợp thay vì mặc định Pearson/ML liên tục.
- Xem xét phần dư, mục có tải nhân tố yếu, mục đảo chiều tạo nhóm riêng, và sự trùng nội dung.

**Không coi kết quả EFA/CFA là phép màu.** Cần cỡ mẫu và thiết kế phù hợp, giả định của phương pháp, kiểm tra chất lượng câu hỏi và đánh giá thêm ở dữ liệu độc lập khi có thể. Nếu mục Q3 chủ yếu đo “sự cố kỹ thuật” còn các mục khác đo “dễ dùng”, có thể hợp lý hơn khi **báo các mục riêng** hoặc xây thang con, thay vì ép chung một mean.

### Validity không phải đặc tính bất biến của tên thang

Một bộ câu hỏi từng hoạt động tốt ở khảo sát người dùng App bằng tiếng Việt chưa chắc đo tương đương ở Web, ngôn ngữ khác, nhóm tuổi khác hoặc sau thay đổi sản phẩm. Khi chuyển bối cảnh, cần xem lại cách diễn giải mục, cấu trúc đo lường và sự so sánh giữa nhóm.

## 16. So sánh nhóm, thời gian và ý nghĩa kinh doanh

Giả sử bảng demo có:

| Nhóm | Người có điểm | Mean điểm tổng hợp |
| --- | ---: | ---: |
| App | **4** | **4,31/5** |
| Web | **4** | **2,27/5** |

Mức chênh lệch quan sát khoảng **2,04 điểm** trên thang 1–5 trong **tám người giả định**, nhưng **không đủ để khẳng định** App có trải nghiệm thực sự tốt hơn Web cho mọi người dùng. Cần kiểm tra ít nhất:

1. **Cơ chế chọn mẫu:** người trả lời App và Web có được mời theo cùng tiêu chí? Có khách dùng cả hai kênh không? Tỷ lệ phản hồi hai nhóm có khác nhau?
2. **Tính tương đương đo lường:** bốn câu có được hiểu và hoạt động tương tự ở hai nhóm? Nếu không có **measurement invariance** phù hợp, chênh lệch điểm có thể do cách hiểu câu hỏi.
3. **Cỡ mẫu và độ bất định:** n=4 mỗi nhóm rất nhỏ; chênh lệch mô tả chưa phải kết luận kiểm định.
4. **Đặc điểm khác:** khách mới/cũ, loại sản phẩm thuê, mức giá, chiến dịch, thiết bị, kết nối và thời điểm có thể khác.
5. **Đơn vị lặp:** nếu cùng người trả lời nhiều đợt, cần mô hình hóa sự phụ thuộc thay vì coi mọi khảo sát độc lập.

### Đo trước và sau phát hành

Nếu muốn theo dõi điểm trước/sau khi thay đổi giao diện:

- Giữ **nội dung mục, nhãn mức trả lời, thứ tự đảo chiều và quy tắc chấm điểm** nhất quán, hoặc có nghiên cứu nối thang (linking) nếu thay đổi.
- Ghi rõ **phạm vi người dùng, cơ chế phát khảo sát, thời điểm hỏi, tỷ lệ phản hồi và mức thiếu** từng đợt.
- Theo dõi cả **các mục thành phần** và điểm tổng hợp để biết biến động xuất phát ở khía cạnh nào.
- Nếu đối tượng/phân khúc thay đổi cơ cấu, so sánh tổng có thể bị hiệu ứng cơ cấu.
- Không gọi chênh lệch trước/sau là **tác động của phát hành** khi chưa kiểm soát mùa vụ, thay đổi khách, chiến dịch hoặc thiết kế thử nghiệm.

Đối với kiểm định giả thuyết, lựa chọn mô hình phải xét câu hỏi, thang đo, phân phối, cỡ mẫu, tính phụ thuộc và thiết kế khảo sát. Không tự động áp dụng t-test trên một mục Likert ordinal chỉ vì dữ liệu đã được mã thành số 1–5; cũng không mặc định một điểm tổng hợp nhiều mục luôn đủ điều kiện cho mô hình liên tục.

## 17. Những lỗi thường gặp và cách sửa

| Lỗi | Điều có thể sai | Cách làm đúng hơn |
| --- | --- | --- |
| Gọi một câu 1–5 là “thang Likert bốn mục” | Nhầm một phản hồi ordinal với construct nhiều mục | Ghi rõ mục đơn và thang nhiều mục |
| Cộng Q3 phủ định mà không đảo | Người gặp nhiều lỗi bị tăng điểm thuận lợi | Đảo Q3 bằng 6 − Q3 và kiểm tra hướng |
| Đảo mọi câu có từ “không” bằng từ khóa | Đảo sai câu hoặc bỏ sót ý nghĩa ngữ cảnh | Dùng bản đồ chiều điểm được duyệt theo nội dung |
| Thay NA bằng 3 | Bỏ trống bị diễn giải thành trung lập | Giữ NA, phân tích missingness, áp chính sách chấm |
| Lấy tổng thô khi người trả lời số mục khác nhau | Điểm của 3 mục không so được với điểm của 4 mục | Dùng quy tắc điểm nhất quán, chuẩn hóa nếu được phép |
| Tùy ý gộp các mục có cùng đáp án 1–5 | Tổng hợp nhiều construct không liên quan | Xác định lý thuyết, kiểm tra nội dung/cấu trúc |
| Tính điểm rồi chỉ ghi mean 3,29 | Không rõ có bao nhiêu người, mục nào thiếu | Báo n=8, quy tắc 3/4, phân bố và coverage |
| Gọi 4/7 và 3/8 là cùng một “tỷ lệ hài lòng” | Trộn hai tử/mẫu và hai đại lượng | Đặt tên Q1 top-two-box và điểm tổng hợp ≥4 riêng |
| Báo alpha cao là “đã có validity” | Nhầm nhất quán với đúng construct | Kiểm tra cấu trúc, nội dung, quá trình trả lời, liên hệ ngoài |
| Tính alpha cho một mục | Không có khái niệm nhất quán giữa nhiều mục | Không áp dụng alpha cho k=1 |
| So App/Web mà không kiểm tra cách hiểu mục | Điểm khác do đo lường không tương đương | Kiểm tra measurement invariance khi phù hợp |
| Chọn ngưỡng thiếu sau khi nhìn chênh lệch nhóm | Bias do lựa chọn phân tích hậu nghiệm | Định nghĩa scoring trước, báo độ nhạy |
| Chỉ khảo sát người đã hoàn tất đặt thuê | Loại nhóm có thể gặp nhiều khó khăn | Xác định population, sampling frame, nonresponse |
| Gọi chênh lệch khảo sát là tác động sản phẩm | Không có bằng chứng nhân quả | Kết hợp thử nghiệm/thiết kế nhân quả phù hợp |

## 18. Bài tập thực hành độc lập

### Đề bài

Một nhóm nghiên cứu đo **cảm nhận minh bạch của quy trình hoàn tiền** bằng **ba mục Likert 1–5**. Dữ liệu **độc lập** với bảng R01–R08 ở trên, không cộng vào các kết quả trước:

| Người | T1: Thông tin rõ ràng | T2: Tôi khó hiểu điều kiện hoàn tiền | T3: Thời hạn được giải thích rõ |
| --- | ---: | ---: | ---: |
| A | 5 | 1 | 4 |
| B | 4 | 2 | 4 |
| C | 3 | 3 | NA |
| D | 2 | 4 | 2 |
| E | NA | 5 | 1 |

Nhóm muốn tính **điểm trung bình ba mục** với “cao hơn = minh bạch hơn”; chỉ tính khi có **ít nhất 2/3 mục**, yêu cầu đã được xác định trước. Nhãn trả lời 1–5 như bài chính, không có giá trị ngoài miền.

Hãy tự giải:

1. T2 có cần đảo chiều không? Nếu có, công thức nào?
2. Tính điểm tổng hợp cho từng người theo quy tắc ít nhất 2/3.
3. Với **mục T1 đơn lẻ**, có bao nhiêu người trả lời hợp lệ và top-two-box là bao nhiêu?
4. Mean điểm tổng hợp trên những người có điểm là bao nhiêu? Nếu chỉ giữ người **trả lời đủ cả ba mục**, mean có đổi không?
5. Giải thích vì sao không thể gọi hai kết quả trên là “đã xác nhận thang đo có reliability và validity”.
6. Viết hai câu báo cáo phân biệt **tỷ lệ đồng ý T1** và **điểm tổng hợp**.

### Tự đối chiếu

**Câu 1.** T2 là phát biểu tiêu cực (“khó hiểu”), nên điểm đồng hướng **T2 đảo = 6 − T2 gốc**.

**Câu 2.** Điểm theo từng người:

| Người | T1 | T2 đảo | T3 | Số mục có điểm | Trung bình |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 5 | 5 | 4 | 3 | **14/3 ≈ 4,67** |
| B | 4 | 4 | 4 | 3 | **4,00** |
| C | 3 | 3 | NA | 2 | **3,00** |
| D | 2 | 2 | 2 | 3 | **2,00** |
| E | NA | 1 | 1 | 2 | **1,00** |

**Câu 3.** T1 hợp lệ ở A, B, C, D: **n=4**, thiếu ở E. Hai người chọn T1=4 hoặc 5, nên **top-two-box T1 = 2/4 = 50%**. Không dùng 2/5 làm tỷ lệ đồng ý của những người trả lời T1.

**Câu 4.** Tất cả năm người đủ ngưỡng 2/3, mean điểm tổng hợp là:

\[
\frac{14/3+4+3+2+1}{5}
=\frac{44/3}{5}
=\frac{44}{15}\approx\mathbf{2{,}93/5}.
\]

Nếu bắt buộc trả lời đủ 3/3, chỉ A, B, D còn được tính:

\[
\frac{14/3+4+2}{3}
=\frac{32}{9}\approx\mathbf{3{,}56/5}.
\]

**Câu 5.** Tính điểm đúng công thức không chứng minh các mục cùng đo một construct, ổn định hoặc tương đương giữa nhóm. Cỡ mẫu năm người cũng quá nhỏ để khẳng định các đặc tính đo lường. Cần phát triển/kiểm tra thang có cơ sở với dữ liệu phù hợp.

**Câu 6.** Một cách viết:

> “Trong bốn người trả lời T1, **2/4 (50%)** đồng ý hoặc hoàn toàn đồng ý rằng thông tin hoàn tiền rõ ràng. Theo quy tắc điểm ba mục (đảo T2, cho phép ít nhất 2/3), **5/5 người có điểm tổng hợp**, trung bình **2,93/5**; kết quả chỉ mô tả năm phản hồi giả định, chưa xác nhận độ tin cậy hoặc tính hợp lệ của thang.”

## 19. Checklist trước khi công bố kết quả khảo sát Likert

- [ ] Đã ghi rõ đây là **một mục Likert** hay **thang tổng hợp nhiều mục**.
- [ ] Đã xác định construct, đối tượng, thời điểm hỏi, cách chọn mẫu và mục đích sử dụng.
- [ ] Mọi mục có nội dung, chiều đo và nhãn 1–5 rõ ràng, không mã hóa thiếu bằng mức 3.
- [ ] Các mục dùng để tổng hợp có **cơ sở lý thuyết và kiểm tra cấu trúc** thích hợp.
- [ ] Mục phủ định được đảo đúng theo miền điểm trước khi gộp, có đối soát từng trường hợp.
- [ ] Quy tắc tổng hợp (sum/mean/trọng số) và ngưỡng thiếu được xác định **trước phân tích kết quả**.
- [ ] Có kiểm tra miền mã, trùng người, câu trả lời ngoài miền, skip logic và tỷ lệ thiếu từng mục.
- [ ] Bảng mục đơn có đủ tần suất 1–5, n hợp lệ, n thiếu và top-box nếu dùng.
- [ ] Bảng điểm nhiều mục có số người đủ điều kiện, số mục đã trả lời và phân bố điểm.
- [ ] Không so tổng thô giữa người có số mục được trả lời khác nhau.
- [ ] Các nhãn như “hài lòng”, “trải nghiệm thuận lợi” được dùng **đúng mức bằng chứng** của thang.
- [ ] Nếu báo alpha/omega, có kiểm tra giả định, kích thước mẫu, chiều đo và giới hạn; không coi reliability là validity.
- [ ] Nếu so nhóm hoặc thời gian, có cân nhắc **tính tương đương đo lường**, thay đổi cách hỏi và cơ cấu mẫu.
- [ ] Tỷ lệ phản hồi khảo sát, tỷ lệ trả lời từng mục và tỷ lệ có điểm tổng hợp được giữ **khác mẫu số**.
- [ ] Kết quả được báo như mô tả của mẫu hoặc suy luận có giả định rõ; không tự quy chênh lệch cho nguyên nhân.
- [ ] Dữ liệu và biểu đồ được trình bày theo phạm vi/phiên bản phù hợp, bảo vệ quyền riêng tư người trả lời.
- [ ] Nếu dùng điểm trong kiểm định, A/B test hoặc dự báo, đã xét đơn vị quan sát, thang đo, độ bất định và rò rỉ thời gian.

**Ghi nhớ:** Một **mục Likert** cho biết người tham gia chọn mức nào đối với **một phát biểu**; một **thang điểm tổng hợp nhiều mục** là chỉ số được xây từ **nhiều phản hồi có chủ đích đo cùng khái niệm**, theo quy tắc chấm điểm và bằng chứng đo lường phù hợp. Hãy phân biệt dữ liệu thiếu với trung lập, đảo đúng mục ngược chiều, công bố mẫu số và tránh nhầm phép tính trung bình với bằng chứng reliability/validity. Chỉ như vậy, khảo sát mới cung cấp thông tin có căn cứ cho phân tích và quyết định kinh doanh.
