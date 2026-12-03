# Mô phỏng Monte Carlo trong phân tích định lượng rủi ro

Khi đánh giá rủi ro an toàn thông tin, một con số duy nhất thường không thể mô tả đầy đủ mức độ bất định. Số sự cố trong một năm có thể thay đổi; chi phí điều tra, khôi phục, gián đoạn và nghĩa vụ pháp lý của mỗi sự cố cũng khác nhau. Nếu chỉ dùng một giá trị “ước tính tốt nhất”, tổ chức có thể bỏ qua khả năng tổn thất thấp, tổn thất rất lớn hoặc những điều kiện làm rủi ro tăng mạnh.

**Mô phỏng Monte Carlo (Monte Carlo simulation)** là phương pháp phân tích định lượng dùng lấy mẫu ngẫu nhiên từ các phân phối xác suất của những biến đầu vào để tính toán nhiều lần một mô hình. Kết quả là một tập hợp các kết quả có thể xảy ra, qua đó tổ chức ước tính phân phối tổn thất, xác suất vượt ngưỡng, các phân vị và mức độ bất định của rủi ro.

Trong module **SECURITY_GOVERNANCE_RISK**, Monte Carlo giúp chuyển kịch bản rủi ro, dữ liệu sự cố, ước tính chuyên gia và hiệu lực kiểm soát thành thông tin hỗ trợ quyết định. Kết quả có thể dùng để so sánh phương án xử lý, xem xét rủi ro còn lại, ưu tiên ngân sách và giải thích vì sao một rủi ro cần được chuyển cấp. Mô phỏng không thay thế việc xác định mục tiêu, phạm vi, chủ sở hữu, khẩu vị rủi ro và bằng chứng đầu vào.

## 1. Monte Carlo giải quyết vấn đề gì?

Phân tích định lượng thường cần ước tính những đại lượng không biết chính xác, chẳng hạn:

- Số lần một loại sự cố có thể xảy ra trong một năm.
- Tỷ lệ sự cố dẫn đến mất dữ liệu hoặc gián đoạn dịch vụ.
- Số bản ghi, khách hàng hoặc hệ thống bị ảnh hưởng.
- Thời gian phát hiện, ngăn chặn và khôi phục.
- Chi phí điều tra, pháp lý, thông báo, bồi thường và khắc phục.
- Mức giảm tần suất hoặc mức độ tổn thất nhờ kiểm soát.

Một cách tiếp cận đơn giản là gán một giá trị duy nhất cho mỗi biến rồi tính ra một kết quả. Cách này dễ giải thích nhưng không thể hiện được độ biến động của đầu vào. Monte Carlo thay mỗi giá trị đơn lẻ bằng một phân phối phù hợp, sau đó lấy mẫu nhiều lần để xem kết quả thay đổi như thế nào.

Ví dụ, thay vì giả định một sự cố ransomware luôn gây thiệt hại 2 tỷ đồng, nhóm đánh giá có thể mô hình hóa tổn thất mỗi sự cố bằng phân phối có giá trị nhỏ, giá trị thường gặp và mức lớn có thể xảy ra. Thay vì giả định mỗi năm luôn có một sự cố, nhóm có thể mô hình hóa số sự cố theo phân phối tần suất. Mô phỏng kết hợp hai yếu tố này để tạo ra phân phối tổn thất hằng năm.

Monte Carlo đặc biệt hữu ích khi:

- Có nhiều biến đầu vào không chắc chắn và quan hệ tính toán đủ rõ để mô hình hóa.
- Kết quả phụ thuộc vào tổ hợp của nhiều yếu tố.
- Cần biết xác suất vượt một ngưỡng tổn thất hoặc mục tiêu phục hồi.
- Cần so sánh nhiều phương án kiểm soát trong cùng một mô hình.
- Một giá trị trung bình không đủ thể hiện rủi ro ở phần đuôi phân phối.

Phương pháp không tự làm cho dữ liệu yếu trở nên đáng tin cậy. Nếu đầu vào sai, phân phối không phù hợp hoặc mô hình bỏ sót một cơ chế quan trọng, chạy hàng triệu lần vẫn có thể tạo ra kết quả sai nhưng trông rất chính xác.

## 2. Ý tưởng cốt lõi của mô phỏng

Một mô hình Monte Carlo gồm ba thành phần:

1. **Biến đầu vào không chắc chắn:** các đại lượng được mô tả bằng phân phối xác suất, chẳng hạn tần suất sự cố, số ngày gián đoạn hoặc chi phí khôi phục.
2. **Mô hình tính toán:** công thức hoặc logic kết hợp các biến đầu vào để tạo ra kết quả, chẳng hạn tổng tổn thất trong một năm.
3. **Quy trình lấy mẫu lặp lại:** máy tính lấy một bộ giá trị ngẫu nhiên từ các phân phối, tính kết quả, lưu kết quả và lặp lại nhiều lần.

Mỗi lần chạy mô hình được gọi là một *lần mô phỏng* hoặc *iteration*. Một lần mô phỏng đại diện cho một trạng thái có thể xảy ra theo các giả định của mô hình. Tập hợp kết quả của nhiều lần mô phỏng tạo thành phân phối kết quả.

```mermaid
flowchart TD
    A[Định nghĩa kịch bản và phạm vi] --> B[Chọn biến đầu vào và phân phối]
    B --> C[Lấy mẫu ngẫu nhiên]
    C --> D[Tính kết quả theo mô hình]
    D --> E[Lưu kết quả của một lần mô phỏng]
    E --> F{Đủ số lần mô phỏng?}
    F -->|Chưa| C
    F -->|Đủ| G[Phân tích phân phối kết quả]
    G --> H[So sánh ngưỡng, phương án và độ nhạy]
    H --> I[Quyết định và ghi nhận giả định]
```

Ví dụ đơn giản: nếu biến chi phí khôi phục được lấy mẫu là 1,2 tỷ đồng, số ngày gián đoạn được lấy mẫu là 3 ngày và chi phí gián đoạn mỗi ngày là 400 triệu đồng, mô hình có thể tính tổn thất của lần mô phỏng đó bằng tổng hai khoản. Lần mô phỏng tiếp theo có thể cho chi phí khôi phục và thời gian gián đoạn khác.

## 3. Mô hình hóa rủi ro an ninh mạng

Trước khi chọn phân phối, cần mô tả rõ kịch bản và đại lượng cần ước tính. Một mô hình không nên bắt đầu bằng câu hỏi “dùng phân phối nào?” mà nên bắt đầu bằng “sự kiện nào có thể xảy ra, tạo ra tổn thất gì và quyết định nào cần hỗ trợ?”.

### Phát biểu kịch bản

Một kịch bản có thể được diễn đạt theo cấu trúc:

> Do **[nguồn đe dọa hoặc điều kiện]**, **[sự kiện rủi ro]** có thể xảy ra đối với **[tài sản/quy trình]**, dẫn đến **[hậu quả và tác động đến mục tiêu]**.

Ví dụ: “Do tài khoản quản trị của nhà cung cấp bị chiếm, kẻ tấn công có thể truy cập hệ thống khách hàng và xuất dữ liệu cá nhân, dẫn đến chi phí điều tra, thông báo, khắc phục, nghĩa vụ pháp lý và tổn thất uy tín.”

Kịch bản cần có ranh giới rõ: tài sản nào, loại sự cố nào, đơn vị nào, khoảng thời gian nào, những loại tổn thất nào được tính và những tổn thất nào nằm ngoài mô hình.

### Phân biệt tần suất và mức độ tổn thất

Một mô hình tổn thất thường tách hai yếu tố:

- **Tần suất (frequency):** số lần sự kiện xảy ra trong một khoảng thời gian.
- **Mức độ tổn thất (severity):** tổn thất phát sinh từ mỗi sự kiện.

Tổn thất tổng hợp trong một năm có thể biểu diễn:

\[
S = \sum_{i=1}^{N} L_i
\]

Trong đó:

- \(N\) là số sự kiện trong năm.
- \(L_i\) là tổn thất của sự kiện thứ \(i\).
- \(S\) là tổng tổn thất trong năm.

Nếu tần suất sự kiện trung bình là \(\lambda\) lần mỗi năm và mức tổn thất mỗi sự kiện có kỳ vọng \(E[L]\), thì trong mô hình đơn giản với tần suất và mức độ độc lập:

\[
E[S] = \lambda \times E[L]
\]

Đây là tổn thất kỳ vọng hằng năm. Nó hữu ích để tổng hợp, nhưng không mô tả đầy đủ xác suất xảy ra một năm không có sự cố, một năm có nhiều sự cố hoặc một sự cố gây tổn thất rất lớn.

### Mở rộng thành mô hình tổn thất

Một mô hình có thể chia mức tổn thất thành các thành phần:

\[
L = C_{response} + C_{recovery} + C_{interruption} + C_{legal} + C_{customer} + C_{other}
\]

Các thành phần có thể gồm chi phí ứng phó, phục hồi, gián đoạn hoạt động, tư vấn pháp lý, thông báo và hỗ trợ khách hàng, bồi thường hoặc những chi phí khác. Cần tránh đếm trùng. Ví dụ, chi phí nhân sự ứng phó nội bộ không nên vừa nằm trong chi phí ứng phó vừa được cộng lần nữa vào chi phí khôi phục nếu cùng một giờ công.

Không phải mọi hậu quả đều dễ chuyển thành tiền. Ảnh hưởng uy tín, niềm tin khách hàng, an toàn con người hoặc mất cơ hội chiến lược có thể cần chỉ số riêng, kịch bản định tính hoặc phân tích bổ sung thay vì ép thành một con số tiền tệ thiếu căn cứ.

## 4. Chọn phân phối xác suất cho đầu vào

Phân phối xác suất mô tả những giá trị một biến có thể nhận và mức độ có khả năng tương đối của chúng. Việc chọn phân phối cần dựa trên ý nghĩa của biến, dữ liệu và giả định, không chỉ dựa trên việc phân phối nào dễ dùng trong phần mềm.

| Phân phối hoặc cách mô hình hóa | Khi nào có thể phù hợp | Ví dụ an ninh mạng |
|---|---|---|
| Bernoulli | Một sự kiện có hai trạng thái trong một lần thử | Một lần kiểm thử có phát hiện khai thác thành công hay không |
| Binomial | Số lần thành công trong số lần thử cố định, với các lần thử độc lập và xác suất thành công như nhau | Số hệ thống bị ảnh hưởng trong một nhóm hệ thống tương đồng khi giả định độc lập phù hợp |
| Poisson | Số sự kiện trong một khoảng thời gian, với tần suất trung bình tương đối ổn định và các giả định phù hợp | Số sự cố thuộc một loại trong một năm |
| Triangular | Có ước tính tối thiểu, thường gặp và tối đa nhưng dữ liệu hạn chế | Chi phí xử lý một sự cố theo ba mức ước tính |
| PERT/Beta-PERT | Có ba ước tính tương tự triangular nhưng muốn tập trung nhiều hơn quanh giá trị thường gặp | Thời gian khôi phục hoặc số ngày gián đoạn |
| Lognormal | Biến luôn dương và có phân phối lệch phải, một số trường hợp có đuôi lớn | Chi phí tổn thất hoặc thời gian khắc phục |
| Empirical | Có đủ dữ liệu quan sát phù hợp và có thể dùng phân phối thực nghiệm | Chi phí từ các sự cố lịch sử có phạm vi tương đồng |
| Discrete/categorical | Có một số kịch bản riêng biệt với xác suất hoặc trọng số được ước tính | Mức độ ảnh hưởng nhỏ, vừa, lớn với chi phí tương ứng |

### Phân phối Poisson cho số sự kiện

Nếu số sự kiện trong một khoảng thời gian có thể được mô hình hóa bằng Poisson với tham số \(\lambda\), xác suất có đúng \(k\) sự kiện là:

\[
P(N=k)=\frac{e^{-\lambda}\lambda^k}{k!}
\]

Trong mô hình Poisson cơ bản, kỳ vọng và phương sai của số sự kiện đều bằng \(\lambda\). Giả định thường bao gồm tần suất trung bình ổn định trong khoảng thời gian, các sự kiện xảy ra độc lập và xác suất nhiều sự kiện xảy ra trong một khoảng rất ngắn là nhỏ. Nếu sự cố có xu hướng thành cụm, thay đổi theo mùa hoặc phụ thuộc vào một sự kiện chung, Poisson đồng nhất có thể không phù hợp.

### Phân phối Triangular

Phân phối triangular được xác định bởi ba tham số:

- \(a\): giá trị tối thiểu.
- \(m\): giá trị thường gặp (mode).
- \(b\): giá trị tối đa.

với \(a \leq m \leq b\). Kỳ vọng của phân phối là:

\[
E[X]=\frac{a+m+b}{3}
\]

Phân phối này dễ giải thích khi chuyên gia có thể đưa ra ba ước tính nhưng thiếu dữ liệu lịch sử. Tuy nhiên, cực tiểu và cực đại cần có cơ sở; không nên dùng chúng như giới hạn tuyệt đối nếu thực tế vẫn có thể vượt ra ngoài.

### Phân phối Lognormal

Lognormal phù hợp với biến dương có độ lệch phải khi logarit của biến có thể được mô hình hóa gần phân phối chuẩn. Một số tổn thất có nhiều trường hợp nhỏ và ít trường hợp rất lớn, nên lognormal có thể là lựa chọn cần xem xét. Cần kiểm tra dữ liệu, đuôi phân phối và mức độ phù hợp; không nên mặc định mọi chi phí an ninh mạng đều lognormal.

### Dùng dữ liệu và ý kiến chuyên gia

Nguồn đầu vào có thể gồm dữ liệu sự cố nội bộ, báo cáo tổn thất, dữ liệu bảo hiểm, dữ liệu ngành, kết quả kiểm thử, thời gian xử lý ticket và ước tính chuyên gia. Khi kết hợp nhiều nguồn, cần ghi rõ phạm vi, định nghĩa sự cố, tiền tệ, thời điểm giá, mức độ đầy đủ và khác biệt giữa các môi trường.

Nếu dùng ý kiến chuyên gia, nên thu thập theo cấu trúc: giá trị thấp hợp lý, giá trị thường gặp, giá trị cao hợp lý, cơ sở của từng ước tính và mức độ tin cậy. Có thể dùng nhiều chuyên gia và thảo luận chênh lệch thay vì lấy trung bình cơ học.

## 5. Mô hình hóa kiểm soát trong phân tích định lượng

Kiểm soát có thể ảnh hưởng đến khả năng sự kiện xảy ra, số sự kiện, mức tổn thất hoặc thời gian phát hiện và phục hồi. Không nên chuyển một đánh giá định tính như “kiểm soát tốt” thành tỷ lệ giảm rủi ro tùy ý.

Ví dụ:

- MFA và quản lý danh tính có thể làm giảm khả năng một số loại chiếm tài khoản thành công.
- Phân quyền tối thiểu có thể giảm phạm vi tác động nếu tài khoản bị chiếm.
- Giám sát và ứng phó có thể giảm thời gian hoạt động trái phép và chi phí phát sinh.
- Sao lưu tách biệt và diễn tập phục hồi có thể giảm thời gian gián đoạn hoặc mức mất dữ liệu.
- Quản lý nhà cung cấp có thể giảm khả năng truy cập ngoài nhu cầu và rút ngắn thời gian thu hồi quyền.

Trong mô hình, tác động của kiểm soát có thể được biểu diễn bằng cách thay đổi tham số tần suất, phân phối mức độ tổn thất hoặc biến điều kiện. Ví dụ, mô phỏng trước và sau khi triển khai kiểm soát bằng hai bộ tham số đã có căn cứ. Nếu có dữ liệu về hiệu lực kiểm soát, có thể đưa sự không chắc chắn của hiệu lực vào mô hình.

Khi so sánh phương án, cần tính cả chi phí triển khai, vận hành, đào tạo, tích hợp và bảo trì. Phương án giảm tổn thất kỳ vọng nhưng tạo chi phí vận hành rất lớn hoặc làm tăng rủi ro khác cần được đánh giá tổng thể.

## 6. Mối tương quan và sự phụ thuộc giữa các biến

Một giả định quan trọng của mô phỏng là các biến đầu vào độc lập hay có quan hệ với nhau. Nếu bỏ qua sự phụ thuộc, mô hình có thể đánh giá sai xác suất của những tổ hợp cực đoan.

Ví dụ:

- Một sự cố nghiêm trọng có thể vừa làm tăng số hệ thống bị ảnh hưởng vừa kéo dài thời gian khôi phục.
- Nhà cung cấp gặp sự cố có thể đồng thời ảnh hưởng đến nhiều dịch vụ phụ thuộc.
- Một chiến dịch tấn công có thể tạo ra nhiều sự kiện trong thời gian ngắn.
- Mức độ giám sát kém có thể làm tăng thời gian phát hiện và chi phí điều tra.
- Một sự kiện diện rộng có thể khiến chi phí dịch vụ ứng cứu tăng cùng lúc với nhu cầu khôi phục.

Nếu lấy mẫu từng biến độc lập trong khi thực tế chúng có tương quan dương, mô hình có thể đánh giá thấp khả năng nhiều điều kiện bất lợi xảy ra cùng lúc. Ngược lại, gán tương quan không có bằng chứng cũng có thể làm kết quả lệch.

Các cách xử lý có thể gồm:

- Xây dựng mô hình điều kiện, trong đó một biến phụ thuộc vào trạng thái của biến khác.
- Dùng dữ liệu lịch sử để ước tính tương quan khi dữ liệu đủ phù hợp.
- Dùng phân phối chung hoặc copula trong mô hình nâng cao khi có năng lực và căn cứ.
- Xây dựng các kịch bản chung như sự cố nhà cung cấp, sự cố diện rộng hoặc sự kiện nhiều hệ thống.
- Phân tích nhiều giả định tương quan để hiểu kết quả nhạy đến đâu.

Đối với các rủi ro có nguyên nhân chung, cần xem xét khả năng nhiều hệ thống hoặc đơn vị bị ảnh hưởng đồng thời. Không nên cộng tổn thất từng hệ thống như thể các sự kiện luôn độc lập nếu chúng có thể bắt nguồn từ cùng một sự cố.

## 7. Các bước thực hiện mô phỏng Monte Carlo

Một quy trình thực hành có thể gồm các bước sau.

### Bước 1: Xác định quyết định cần hỗ trợ

Nêu rõ mô phỏng được dùng để trả lời câu hỏi nào. Ví dụ: “Xác suất tổng tổn thất ransomware trong một năm vượt 5 tỷ đồng là bao nhiêu theo các giả định hiện tại?” hoặc “Phương án kiểm soát nào làm giảm xác suất tổn thất vượt ngưỡng 3 tỷ đồng nhiều hơn?”.

### Bước 2: Xác định kịch bản và ranh giới mô hình

Mô tả tài sản, nguồn đe dọa, sự kiện, hậu quả, khoảng thời gian và phạm vi tổ chức. Xác định rõ khoản tổn thất nào được tính, khoản nào không tính và cách tránh đếm trùng.

### Bước 3: Xác định biến đầu vào

Liệt kê các biến cần mô hình hóa như tần suất sự cố, chi phí mỗi sự cố, số bản ghi ảnh hưởng, số ngày gián đoạn, chi phí mỗi ngày và hiệu lực kiểm soát. Không đưa biến vào chỉ vì có thể đo; mỗi biến cần có quan hệ rõ với mô hình và quyết định.

### Bước 4: Thu thập dữ liệu và chọn phân phối

Chọn dữ liệu nội bộ, dữ liệu bên ngoài hoặc ý kiến chuyên gia. Định nghĩa tham số, phân phối, đơn vị, khoảng thời gian và căn cứ. Kiểm tra xem dữ liệu có đại diện cho kịch bản, quy mô và môi trường hiện tại không.

### Bước 5: Xây dựng logic tính toán

Viết công thức hoặc luồng xử lý trước khi mô phỏng. Xác định biến nào được lấy mẫu một lần cho mỗi năm, biến nào lấy mẫu cho từng sự kiện và biến nào phụ thuộc vào biến khác. Kiểm tra đơn vị và tránh cộng trùng.

### Bước 6: Chạy mô phỏng

Ở mỗi lần lặp, lấy mẫu các đầu vào, tính số sự kiện, tính tổn thất của từng sự kiện và tổng hợp kết quả. Lưu kết quả để phân tích. Chọn số lần lặp đủ để các chỉ số quan trọng ổn định ở mức phù hợp.

### Bước 7: Phân tích kết quả

Xem xét giá trị trung bình, trung vị, các phân vị, xác suất vượt ngưỡng, đường cong vượt lỗ và độ nhạy với các đầu vào. Không chỉ trình bày một con số tổng hợp.

### Bước 8: Kiểm tra và diễn giải

Kiểm tra tính hợp lý, hội tụ, độ nhạy, giả định, dữ liệu và giới hạn. So sánh với thông tin thực tế, đánh giá chuyên gia và những kịch bản độc lập khi có thể.

### Bước 9: Chuyển kết quả thành quyết định

So sánh với khẩu vị rủi ro, ngưỡng tổn thất, chi phí kiểm soát và các lựa chọn xử lý. Ghi rõ người có thẩm quyền, quyết định, điều kiện và thời điểm đánh giá lại.

## 8. Ví dụ định lượng: tổn thất ransomware hằng năm

Giả sử một tổ chức muốn ước tính tổn thất tiền tệ hằng năm từ một nhóm sự cố ransomware ảnh hưởng đến hệ thống nghiệp vụ. Nhóm đánh giá thống nhất phạm vi tổn thất gồm ứng phó, phục hồi và gián đoạn hoạt động; chưa đưa tổn thất uy tín khó định lượng vào mô hình tiền tệ.

Các giả định minh họa:

- Số sự cố mỗi năm được mô hình hóa bằng phân phối Poisson với \(\lambda=0,4\) sự cố/năm.
- Tổn thất của mỗi sự cố được mô hình hóa bằng phân phối triangular: tối thiểu 0,5 tỷ đồng, thường gặp 2 tỷ đồng và tối đa 10 tỷ đồng.
- Tần suất và mức tổn thất của từng sự kiện được giả định độc lập trong ví dụ cơ bản.
- Mỗi lần mô phỏng đại diện cho một năm.

Kỳ vọng mức tổn thất mỗi sự cố là:

\[
E[L]=\frac{0,5+2+10}{3}=4,167\text{ tỷ đồng}
\]

Với mô hình tần suất Poisson, tổn thất kỳ vọng hằng năm là:

\[
E[S]=0,4\times4,167\approx1,667\text{ tỷ đồng/năm}
\]

Giá trị 1,667 tỷ đồng là kỳ vọng theo các giả định, không có nghĩa tổ chức chắc chắn mất đúng số tiền đó mỗi năm. Có thể có nhiều năm không xảy ra sự cố, một số năm có một sự cố và một số năm có nhiều sự cố. Mức tổn thất của mỗi sự cố cũng thay đổi.

Với \(\lambda=0,4\), xác suất không có sự cố trong một năm theo phân phối Poisson là:

\[
P(N=0)=e^{-0,4}\approx0,6703
\]

Tức khoảng 67% số năm mô phỏng không có sự cố thuộc kịch bản này. Nếu mô hình không có khoản tổn thất nền nào khác, trung vị tổn thất hằng năm sẽ bằng 0 dù tổn thất kỳ vọng vẫn là 1,667 tỷ đồng. Đây là ví dụ rõ về việc chỉ nhìn giá trị trung bình có thể bỏ qua hình dạng của phân phối.

### Mã mô phỏng minh họa

Đoạn mã sau minh họa cách tạo 100.000 lần mô phỏng. Đơn vị tổn thất là tỷ đồng. Các tham số chỉ phục vụ ví dụ học tập, không phải dữ liệu chuẩn cho một ngành hoặc tổ chức cụ thể.

```python
import numpy as np

rng = np.random.default_rng(42)
iterations = 100_000
annual_frequency = 0.4

# Mỗi phần tử là số sự cố được mô phỏng trong một năm.
event_counts = rng.poisson(annual_frequency, size=iterations)
annual_losses = np.zeros(iterations)

for year, count in enumerate(event_counts):
    if count > 0:
        event_losses = rng.triangular(
            left=0.5,
            mode=2.0,
            right=10.0,
            size=count,
        )
        annual_losses[year] = event_losses.sum()

expected_loss = annual_losses.mean()
median_loss = np.quantile(annual_losses, 0.50)
percentile_95 = np.quantile(annual_losses, 0.95)
probability_over_5 = np.mean(annual_losses > 5.0)

print(f"Expected annual loss: {expected_loss:.3f} billion VND")
print(f"Median annual loss: {median_loss:.3f} billion VND")
print(f"95th percentile: {percentile_95:.3f} billion VND")
print(f"P(annual loss > 5): {probability_over_5:.2%}")
```

Kết quả thực tế của đoạn mã phụ thuộc vào bộ lấy mẫu và phiên bản môi trường chạy. Giá trị kỳ vọng mô phỏng sẽ dao động quanh giá trị lý thuyết 1,667 tỷ đồng khi số lần lặp đủ lớn. Trung vị, phân vị 95 và xác suất vượt 5 tỷ đồng cung cấp thông tin khác với giá trị trung bình; không nên suy ra chúng chỉ từ tổn thất kỳ vọng.

### Diễn giải kết quả

Nếu trung vị thấp hơn kỳ vọng đáng kể, điều đó có thể phản ánh phân phối lệch phải: phần lớn năm có tổn thất thấp hoặc bằng không, trong khi một số ít năm có tổn thất lớn kéo giá trị trung bình lên. Phân vị 95 cho biết ngưỡng mà khoảng 95% kết quả mô phỏng không vượt qua theo mô hình. Xác suất vượt 5 tỷ đồng hỗ trợ câu hỏi về khả năng tổn thất vượt một ngưỡng quản trị.

Kết quả cần được đặt cạnh khẩu vị rủi ro và khả năng tài chính, vận hành của tổ chức. Nếu ngưỡng 5 tỷ đồng là mức tổn thất không thể chấp nhận, tổ chức có thể xem xét các phương án giảm tần suất, giảm mức tổn thất hoặc tăng khả năng phục hồi.

## 9. Các chỉ số đầu ra quan trọng

Monte Carlo tạo ra phân phối kết quả, vì vậy nên sử dụng nhiều chỉ số bổ sung cho nhau.

| Chỉ số | Ý nghĩa | Cách dùng |
|---|---|---|
| Mean / Expected Loss | Tổn thất trung bình theo mô hình | So sánh tổng thể, ước tính tổn thất kỳ vọng |
| Median (P50) | Một nửa kết quả thấp hơn và một nửa cao hơn | Mô tả kết quả trung tâm khi phân phối lệch |
| Percentile (P90, P95, P99) | Ngưỡng mà một tỷ lệ kết quả không vượt qua | Xem xét mức tổn thất trong các tình huống bất lợi |
| Probability of Exceedance | Xác suất kết quả vượt một ngưỡng xác định | Kiểm tra ngưỡng khẩu vị hoặc giới hạn tổn thất |
| Loss Exceedance Curve (LEC) | Quan hệ giữa ngưỡng tổn thất và xác suất vượt ngưỡng | So sánh mức phơi nhiễm trên nhiều ngưỡng |
| Standard Deviation | Mức độ phân tán quanh trung bình | Tham khảo độ biến động, đặc biệt khi phân phối không quá lệch |
| VaR | Phân vị tổn thất tại mức tin cậy xác định | Tóm tắt một ngưỡng tổn thất ở phần đuôi |
| CVaR/Expected Shortfall | Tổn thất trung bình trong phần đuôi vượt VaR theo định nghĩa đã chọn | Xem mức độ nghiêm trọng khi đã rơi vào vùng tổn thất lớn |

### Phân vị và xác suất vượt ngưỡng

Nếu phân vị 95 của tổn thất hằng năm là 8 tỷ đồng, có thể diễn giải rằng khoảng 95% kết quả theo mô hình không vượt 8 tỷ đồng và khoảng 5% kết quả vượt ngưỡng đó, với cách ước tính phân vị được nêu rõ. Đây là xác suất theo mô hình và giả định, không phải bảo đảm rằng tổn thất thực tế sẽ tuân theo đúng tỷ lệ này.

Xác suất vượt ngưỡng có thể được tính trực tiếp:

\[
P(S>x)\approx\frac{\text{số lần mô phỏng có }S>x}{\text{tổng số lần mô phỏng}}
\]

### VaR và CVaR

Value at Risk (VaR) tại mức tin cậy 95% thường được hiểu là phân vị 95 của phân phối tổn thất. VaR cho biết một ngưỡng, nhưng không cho biết tổn thất trung bình hoặc mức độ nghiêm trọng vượt ngưỡng đó.

Conditional Value at Risk (CVaR), còn được gọi là Expected Shortfall trong một số quy ước, mô tả mức tổn thất trung bình ở phần đuôi vượt ngưỡng VaR. Cách tính cần nêu rõ quy ước, nhất là khi phân phối rời rạc hoặc có khối xác suất tại chính ngưỡng VaR. Không nên dùng VaR như một giới hạn tối đa tuyệt đối.

## 10. Đường cong vượt lỗ (Loss Exceedance Curve)

Đường cong vượt lỗ biểu diễn xác suất tổn thất vượt một ngưỡng theo chiều ngang. Trục hoành là mức tổn thất; trục tung là xác suất vượt ngưỡng trong khoảng thời gian được mô hình hóa.

Ví dụ, một đường cong có thể giúp trả lời:

- Xác suất tổn thất hằng năm vượt 1 tỷ đồng là bao nhiêu?
- Xác suất vượt 5 tỷ đồng là bao nhiêu?
- Mức tổn thất nào chỉ bị vượt trong khoảng 1% kết quả mô phỏng?
- Phương án kiểm soát nào làm giảm xác suất vượt ngưỡng lớn nhất?

Đường cong hữu ích hơn một giá trị trung bình khi lãnh đạo cần xem xét nhiều ngưỡng tổn thất. Tuy nhiên, đường cong chỉ đáng tin trong phạm vi dữ liệu và giả định hỗ trợ. Nếu dữ liệu không đủ để mô hình hóa các sự kiện cực hiếm, phần đuôi của đường cong có thể rất bất định.

## 11. Phân tích độ nhạy và xác định yếu tố chi phối

Sau khi chạy mô phỏng, cần xác định biến đầu vào nào có ảnh hưởng lớn nhất đến kết quả. Điều này giúp tổ chức hiểu nên thu thập thêm dữ liệu ở đâu và kiểm soát nào có khả năng tạo ra khác biệt.

Một số phương pháp:

- **Phân tích một biến:** thay đổi một đầu vào trong khi giữ các biến khác theo giả định để quan sát tác động.
- **Tương quan thứ hạng:** xem đầu vào nào có quan hệ mạnh với kết quả mô phỏng; cần cẩn trọng khi có quan hệ phi tuyến hoặc phụ thuộc.
- **Tornado chart:** sắp xếp các biến theo mức độ ảnh hưởng trong các khoảng đã chọn.
- **Phân tích phương sai hoặc độ nhạy toàn cục:** phân bổ biến động đầu ra cho các biến đầu vào và tương tác của chúng khi phương pháp phù hợp.
- **Kịch bản:** so sánh trạng thái cơ sở, trạng thái bất lợi và trạng thái sau khi triển khai kiểm soát.

Ví dụ, kết quả có thể nhạy nhất với thời gian gián đoạn, số hệ thống bị ảnh hưởng hoặc chi phí khôi phục. Nếu thời gian gián đoạn là yếu tố chi phối, tổ chức có thể cần cải thiện dự phòng, diễn tập phục hồi và phụ thuộc nhà cung cấp thay vì chỉ tăng ngân sách cho công cụ phát hiện.

Độ nhạy không tự chứng minh quan hệ nhân quả. Nó cho biết kết quả mô hình thay đổi khi đầu vào thay đổi theo cách đã mô tả. Cần xem xét khả năng can thiệp thực tế và chi phí để thay đổi biến đó.

## 12. So sánh phương án kiểm soát bằng mô phỏng

Monte Carlo có thể chạy cùng một cấu trúc mô hình với các giả định khác nhau:

- **Kịch bản cơ sở:** kiểm soát hiện tại và dữ liệu hiện tại.
- **Phương án A:** triển khai MFA và quản lý tài khoản đặc quyền.
- **Phương án B:** bổ sung giám sát, ứng phó và giới hạn thời gian phát hiện.
- **Phương án C:** kết hợp kiểm soát phòng ngừa, phát hiện và phục hồi.

Với mỗi phương án, cần thay đổi tham số dựa trên bằng chứng hoặc giả định có căn cứ. Ví dụ, MFA có thể làm giảm xác suất chiếm tài khoản qua một số phương thức, nhưng không loại bỏ các kịch bản lạm dụng phiên hoặc quyền hợp lệ. Giám sát tốt hơn có thể làm giảm thời gian phát hiện, nhưng không nhất thiết làm giảm số lần tấn công bắt đầu.

Các kết quả so sánh có thể gồm:

- Thay đổi tổn thất kỳ vọng hằng năm.
- Thay đổi xác suất vượt ngưỡng tổn thất.
- Thay đổi P95 hoặc CVaR.
- Chi phí triển khai và vận hành kiểm soát.
- Rủi ro mới hoặc phụ thuộc mới do phương án tạo ra.
- Thời gian cần để kiểm soát có hiệu lực.

Có thể tính lợi ích giảm tổn thất kỳ vọng theo mô hình:

\[
\text{Giảm EAL}=E[S_{base}]-E[S_{control}]
\]

Đây không phải lợi ích ròng. Để so sánh kinh tế, cần xem thêm chi phí kiểm soát trong cùng khoảng thời gian và các lợi ích hoặc tác động khác. Không nên kết luận phương án tốt hơn chỉ vì giảm EAL nếu phương án đó không xử lý ngưỡng tổn thất cực đoan hoặc nghĩa vụ bắt buộc.

## 13. Số lần mô phỏng và kiểm tra hội tụ

Số lần lặp càng lớn thường làm giảm sai số lấy mẫu của một số thống kê, nhưng không sửa được sai lệch do mô hình hoặc dữ liệu. Không có một con số lần lặp phù hợp cho mọi bài toán.

Tổ chức có thể:

- Chạy thử với số lần lặp nhỏ để kiểm tra logic và đơn vị.
- Tăng dần số lần lặp và theo dõi sự ổn định của các chỉ số cần báo cáo.
- Chạy lại với các seed khác nhau để xem kết quả có dao động đáng kể không.
- Tăng số lần lặp khi cần ước tính xác suất rất nhỏ hoặc phần đuôi phân phối.
- Xem xét khoảng tin cậy hoặc sai số Monte Carlo cho trung bình, phân vị và xác suất vượt ngưỡng.

Ví dụ, ước tính xác suất 0,1% bằng 10.000 lần lặp chỉ tạo ra khoảng 10 lần vượt ngưỡng kỳ vọng; con số này thường quá ít để ước tính phần đuôi ổn định. Cần nhiều lần lặp hơn hoặc phương pháp lấy mẫu nâng cao, đồng thời vẫn phải xem xét chất lượng mô hình.

Các kỹ thuật như Latin Hypercube Sampling, importance sampling hoặc quasi-Monte Carlo có thể cải thiện hiệu quả lấy mẫu trong một số bài toán. Chỉ nên sử dụng khi nhóm đánh giá hiểu phương pháp và kiểm tra được ảnh hưởng đến kết quả.

## 14. Kiểm định và xác thực mô hình

Một mô hình có thể chạy không lỗi nhưng vẫn không phản ánh thực tế. Cần kiểm tra cả logic, dữ liệu và kết quả.

### Kiểm tra cấu trúc và logic

- Mỗi biến có định nghĩa, đơn vị và khoảng giá trị hợp lý không?
- Công thức có phản ánh đúng cơ chế tạo tổn thất không?
- Có đếm trùng chi phí hoặc bỏ sót thành phần quan trọng không?
- Biến nào được lấy mẫu theo năm, biến nào theo từng sự kiện?
- Giả định độc lập hoặc tương quan có hợp lý không?
- Các điều kiện biên và tình huống không có sự cố được xử lý đúng không?

### Kiểm tra dữ liệu và phân phối

- Dữ liệu có đại diện cho tài sản, quy mô, thời kỳ và môi trường hiện tại không?
- Sự cố được định nghĩa nhất quán giữa các nguồn không?
- Có dữ liệu thiếu, trùng, sai lệch hoặc thiên lệch báo cáo không?
- Tham số phân phối có phù hợp với dữ liệu và ý kiến chuyên gia không?
- Các giá trị cực trị có được xem xét và giải thích không?

### Kiểm tra kết quả

- Giá trị trung bình mô phỏng có gần giá trị lý thuyết khi có thể tính không?
- Kết quả có thay đổi hợp lý khi tăng hoặc giảm đầu vào?
- Phân phối có phản ánh đặc điểm kịch bản không?
- Kết quả có hợp lý khi so với lịch sử, dữ liệu ngành hoặc đánh giá chuyên gia không?
- Các chỉ số quan trọng có ổn định khi tăng số lần lặp không?

### Kiểm định độc lập

Với mô hình ảnh hưởng đến quyết định trọng yếu, nên có người đủ năng lực độc lập rà soát công thức, dữ liệu, giả định, mã, kết quả và giới hạn. Người xây dựng mô hình không nên là người duy nhất xác nhận mô hình đáng tin cậy.

## 15. Bất định, giới hạn và rủi ro mô hình

Monte Carlo biểu diễn bất định trong những biến đã đưa vào mô hình. Nó không tự phát hiện những yếu tố bị bỏ sót.

### Bất định ngẫu nhiên và bất định do thiếu hiểu biết

- **Bất định ngẫu nhiên (aleatory uncertainty):** biến động vốn có của sự kiện, chẳng hạn mức tổn thất khác nhau giữa các lần sự cố.
- **Bất định nhận thức (epistemic uncertainty):** thiếu hiểu biết về tham số, cơ chế hoặc dữ liệu, chẳng hạn chưa biết chính xác tần suất sự cố vì lịch sử ghi nhận không đầy đủ.

Việc lấy mẫu từ một phân phối tham số cố định thường thể hiện biến động ngẫu nhiên theo giả định. Nếu bản thân tham số cũng không chắc chắn, có thể cần mô hình hóa bất định tham số, chẳng hạn lấy mẫu tần suất trung bình từ một phân phối khác hoặc chạy nhiều bộ giả định.

### Những giới hạn thường gặp

- Dữ liệu sự cố nội bộ ít, không đầy đủ hoặc thay đổi theo cách ghi nhận.
- Sự kiện hiếm có tổn thất rất lớn khó ước tính phần đuôi.
- Môi trường đe dọa thay đổi nhanh khiến dữ liệu lịch sử mất tính đại diện.
- Tương quan và nguyên nhân chung không được mô hình hóa.
- Thiệt hại uy tín, pháp lý hoặc quyền riêng tư khó chuyển thành tiền.
- Hiệu lực kiểm soát được giả định quá lạc quan.
- Mô hình chỉ bao gồm những rủi ro đã nhận diện, bỏ sót kịch bản mới.
- Người dùng hiểu nhầm phân vị hoặc xác suất mô phỏng thành cam kết chắc chắn.

Khi giới hạn lớn, cần báo cáo khoảng bất định, kịch bản bổ sung hoặc kết luận định tính song song. Không nên tạo thêm chữ số thập phân để làm kết quả có vẻ chính xác hơn.

## 16. Quản trị mô hình và hồ sơ cần lưu

Mô hình định lượng cần được quản trị như một tài sản hỗ trợ quyết định. Hồ sơ nên cho phép người khác hiểu, tái tạo và kiểm tra kết quả.

Các nội dung cần lưu:

- Mục tiêu, phạm vi, chủ sở hữu mô hình và người phê duyệt.
- Mô tả kịch bản, định nghĩa tổn thất và khoảng thời gian.
- Danh sách biến, đơn vị, phân phối và tham số.
- Nguồn dữ liệu, thời điểm thu thập, quy tắc làm sạch và giới hạn.
- Ý kiến chuyên gia, giả định và lý do chọn phân phối.
- Công thức, mã, phiên bản thư viện và cấu hình chạy.
- Seed ngẫu nhiên hoặc thông tin cần thiết để tái lập lần chạy.
- Số lần mô phỏng, kết quả, chỉ số và biểu đồ.
- Kiểm tra hội tụ, phân tích độ nhạy và kết quả xác thực.
- Giới hạn mô hình, ngoại lệ, thay đổi và lịch sử phê duyệt.
- Quyết định quản trị dựa trên kết quả và điều kiện xem xét lại.

Khi thay đổi dữ liệu, tham số, công thức hoặc mã, cần ghi phiên bản và đánh giá ảnh hưởng đến kết quả trước đây. Mô hình nên được rà soát khi có sự cố lớn, thay đổi công nghệ, thay đổi nhà cung cấp hoặc thay đổi khẩu vị rủi ro.

## 17. Những sai lầm thường gặp khi sử dụng Monte Carlo

- **Chọn phân phối chỉ vì phần mềm có sẵn:** phân phối phải phản ánh ý nghĩa biến và dữ liệu.
- **Dùng giá trị chuyên gia như dữ kiện chắc chắn:** cần ghi khoảng ước tính, căn cứ và độ tin cậy.
- **Bỏ qua tương quan:** có thể đánh giá thấp khả năng nhiều điều kiện bất lợi xảy ra cùng lúc.
- **Coi số lần chạy lớn là bằng chứng mô hình đúng:** số lần lặp chỉ giảm sai số lấy mẫu, không sửa mô hình sai.
- **Đếm trùng tổn thất:** cùng một khoản chi phí xuất hiện ở nhiều thành phần sẽ làm kết quả phóng đại.
- **Bỏ qua năm không có sự cố:** mô hình tần suất phải cho phép số sự kiện bằng không khi phù hợp.
- **Chỉ báo cáo trung bình:** có thể che khuất phân phối lệch và các tình huống tổn thất lớn.
- **Diễn giải P95 như mức tổn thất tối đa:** vẫn có kết quả vượt P95.
- **Giảm tần suất hoặc tổn thất theo tỷ lệ tùy ý để thể hiện kiểm soát:** cần có dữ liệu hoặc giả định được giải trình.
- **Bỏ qua chi phí kiểm soát:** giảm tổn thất kỳ vọng chưa đồng nghĩa phương án có lợi ích ròng.
- **Trộn lẫn xác suất sự kiện với xác suất tổn thất:** một sự cố có thể không tạo tổn thất trong phạm vi mô hình hoặc có nhiều thành phần hậu quả.
- **Không công bố giới hạn:** người ra quyết định có thể tin kết quả vượt quá mức dữ liệu và mô hình hỗ trợ.

## 18. Ví dụ ứng dụng: so sánh kiểm soát trước và sau triển khai

Giả sử tổ chức đang cân nhắc đầu tư vào chương trình quản lý tài khoản đặc quyền để giảm rủi ro truy cập trái phép vào hệ thống chứa dữ liệu khách hàng.

### Kịch bản cơ sở

Tài khoản quản trị hiện được quản lý ở nhiều hệ thống riêng. Một số tài khoản dùng chung hoặc chưa được rà soát thường xuyên. Nhóm đánh giá xây mô hình tần suất sự kiện chiếm tài khoản và mô hình tổn thất gồm điều tra, khắc phục, gián đoạn và xử lý ảnh hưởng khách hàng.

### Phương án kiểm soát

Chương trình đề xuất gồm tài khoản định danh riêng, MFA, kho quản lý thông tin xác thực, cấp quyền theo thời gian, ghi nhận phiên và rà soát định kỳ. Nhóm đánh giá cần xác định mỗi thành phần tác động đến biến nào:

- MFA và quản lý bí mật có thể ảnh hưởng xác suất chiếm tài khoản.
- Quyền tối thiểu và cấp quyền theo thời gian có thể giảm phạm vi hành động.
- Ghi nhận phiên và giám sát có thể giảm thời gian phát hiện và điều tra.
- Rà soát quyền có thể giảm số tài khoản tồn tại ngoài nhu cầu.

### So sánh kết quả

Nhóm chạy mô hình với bộ tham số cơ sở và bộ tham số sau kiểm soát. Báo cáo so sánh EAL, P95, xác suất vượt ngưỡng và chi phí triển khai/vận hành. Nếu kết quả cho thấy phần đuôi tổn thất vẫn cao, tổ chức cần xem xét thêm kiểm soát dữ liệu, phân đoạn, giám sát và phục hồi.

Không nên khẳng định chương trình giảm rủi ro một tỷ lệ cố định chỉ dựa trên mô tả sản phẩm. Mức thay đổi tham số cần có căn cứ như kết quả thử nghiệm, dữ liệu vận hành, tài liệu kỹ thuật, đánh giá chuyên gia hoặc bằng chứng từ môi trường tương đồng. Sau triển khai, tổ chức cần đo lại các biến thực tế và cập nhật mô hình.

## 19. Vai trò và trách nhiệm khi sử dụng kết quả mô phỏng

Monte Carlo là công cụ phân tích; trách nhiệm quản trị vẫn thuộc về các vai trò của tổ chức.

| Vai trò | Trách nhiệm |
|---|---|
| Chủ sở hữu rủi ro | Xác nhận kịch bản, mục tiêu, tác động và quyết định ứng phó theo thẩm quyền |
| Chủ sở hữu dữ liệu/tài sản | Cung cấp thông tin phạm vi, giá trị tài sản, phụ thuộc và tác động kinh doanh |
| Chuyên gia an toàn thông tin | Phân tích cơ chế sự kiện, kiểm soát, khả năng khai thác và tác động kỹ thuật |
| Chuyên gia định lượng/người xây mô hình | Thiết kế mô hình, phân phối, công thức, mô phỏng và giải thích giới hạn kỹ thuật |
| Chức năng quản trị rủi ro | Đảm bảo phương pháp phù hợp, tổng hợp kết quả và theo dõi so với khẩu vị rủi ro |
| Tài chính/pháp lý/tuân thủ | Xác minh cách ước tính chi phí, nghĩa vụ và các giới hạn liên quan |
| Lãnh đạo có thẩm quyền | Xem xét kết quả, phê duyệt nguồn lực và quyết định chấp nhận rủi ro trong phạm vi được giao |
| Kiểm toán nội bộ hoặc người rà soát độc lập | Đánh giá tính phù hợp của quy trình, bằng chứng và quản trị mô hình |

Người xây mô hình không tự động là người có quyền chấp nhận rủi ro. Người ra quyết định cần hiểu các giả định quan trọng, mức bất định và giới hạn trước khi sử dụng kết quả.

## 20. Cách triển khai Monte Carlo trong quản trị rủi ro

Một chương trình áp dụng có thể thực hiện theo trình tự:

1. **Chọn câu hỏi quản trị:** xác định quyết định, ngưỡng và chỉ số cần ước tính.
2. **Mô tả kịch bản:** xác định tài sản, sự kiện, hậu quả, phạm vi và thời gian.
3. **Tách tần suất và mức độ:** xác định số sự kiện và tổn thất mỗi sự kiện; bổ sung thành phần tổn thất khi cần.
4. **Xác định biến và dữ liệu:** thu thập dữ liệu nội bộ, dữ liệu ngoài và ý kiến chuyên gia có kiểm soát.
5. **Chọn phân phối:** giải thích lựa chọn, tham số, đơn vị và giới hạn.
6. **Mô hình hóa phụ thuộc:** kiểm tra tương quan, nguyên nhân chung và điều kiện giữa các biến.
7. **Xây dựng và kiểm tra mô hình:** xác minh công thức, logic, đơn vị, dữ liệu và điều kiện biên.
8. **Chạy và kiểm tra hội tụ:** tăng số lần lặp đến khi các chỉ số quan trọng đủ ổn định.
9. **Phân tích kết quả và độ nhạy:** xem EAL, phân vị, xác suất vượt ngưỡng, LEC và yếu tố chi phối.
10. **So sánh phương án:** đánh giá mức giảm rủi ro cùng chi phí và tác động phụ.
11. **Báo cáo và phê duyệt:** nêu kết quả, giả định, giới hạn, người chịu trách nhiệm và quyết định.
12. **Theo dõi và cập nhật:** cập nhật mô hình khi có dữ liệu mới, thay đổi kiểm soát, sự cố hoặc thay đổi bối cảnh.

Monte Carlo giúp tổ chức nhìn rủi ro như một phân phối các kết quả có thể xảy ra thay vì một con số đơn lẻ. Khi kịch bản, dữ liệu, phân phối, phụ thuộc và giới hạn được mô tả rõ, mô phỏng có thể hỗ trợ so sánh phương án, đánh giá khả năng vượt ngưỡng và ưu tiên nguồn lực. Giá trị của kết quả phụ thuộc vào chất lượng mô hình và cách tổ chức chuyển thông tin định lượng thành quyết định có trách nhiệm.
