# Đánh giá likelihood và impact

Trong quản trị rủi ro an toàn thông tin, một kịch bản chỉ có thể được ưu tiên đúng khi tổ chức hiểu hai điều: khả năng kịch bản xảy ra và mức độ hậu quả nếu nó xảy ra. Một lỗ hổng có thể dễ khai thác nhưng chỉ ảnh hưởng đến tài sản ít quan trọng; một sự kiện khác có thể hiếm gặp nhưng gây gián đoạn dịch vụ thiết yếu hoặc làm lộ dữ liệu nhạy cảm trên diện rộng. Đánh giá likelihood và impact giúp đặt hai khía cạnh này vào cùng một phương pháp để so sánh, ưu tiên xử lý và đưa ra quyết định.

**Likelihood** là mức khả năng một sự kiện rủi ro xảy ra trong khoảng thời gian và bối cảnh đã xác định. **Impact** là mức hậu quả đối với mục tiêu, tài sản, con người, khách hàng và nghĩa vụ của tổ chức nếu sự kiện xảy ra. Hai yếu tố cần được đánh giá dựa trên một kịch bản cụ thể, dữ liệu và bằng chứng phù hợp, cùng định nghĩa thang đo đã được phê duyệt.

Trong module SECURITY_GOVERNANCE_RISK, bài thực hành này kết nối nhận diện tài sản, mô tả kịch bản, phân tích mối đe dọa và điểm yếu, đánh giá kiểm soát, xác định mức rủi ro vốn có và rủi ro còn lại, rồi so sánh với khẩu vị rủi ro. Mục tiêu là tạo ra một đánh giá có thể giải thích và kiểm tra lại, thay vì chọn điểm theo cảm tính.

## 1. Mục tiêu và đầu ra của bài thực hành

Sau khi hoàn thành, người học có thể:

- Mô tả một kịch bản rủi ro bằng nguyên nhân, sự kiện và tác động.
- Xác định phạm vi, thời hạn đánh giá và giả định.
- Đánh giá likelihood bằng dấu hiệu về mối đe dọa, mức phơi nhiễm, khả năng khai thác và hiệu lực kiểm soát.
- Đánh giá impact theo các chiều bảo mật, toàn vẹn, khả dụng, tài chính, vận hành, pháp lý, khách hàng và uy tín.
- Áp dụng thang điểm và ma trận rủi ro theo quy tắc nhất quán.
- Phân biệt inherent risk, actual residual risk và target residual risk.
- Ghi rõ bằng chứng, độ tin cậy, giới hạn dữ liệu và lý do chọn mức.
- Đề xuất hành động, owner, thời hạn và điều kiện đánh giá lại.

Đầu ra thực hành gồm một bản ghi rủi ro hoàn chỉnh, bảng chấm likelihood/impact, ma trận mức rủi ro, căn cứ đánh giá, kết quả so sánh với khẩu vị và kế hoạch xử lý.

## 2. Tình huống capstone

Một doanh nghiệp cung cấp dịch vụ trực tuyến có cổng khách hàng để xem hồ sơ và lịch sử giao dịch. Cổng này sử dụng API truy xuất dữ liệu theo mã hồ sơ. Dữ liệu được phân loại là Confidential, gồm thông tin định danh và lịch sử giao dịch của khách hàng. Dịch vụ hoạt động liên tục và được nhiều đơn vị nghiệp vụ sử dụng.

Trong một đợt kiểm thử, nhóm phát triển phát hiện API có thể nhận mã hồ sơ từ request nhưng chưa kiểm tra đầy đủ quyền sở hữu của người dùng đối với từng hồ sơ. Người dùng đã đăng nhập có thể thử thay đổi mã hồ sơ để truy cập dữ liệu không thuộc quyền của mình. API có xác thực token, kết nối được mã hóa và có WAF; tuy nhiên, các biện pháp này chưa chứng minh rằng quyền truy cập ở cấp từng hồ sơ được kiểm tra chính xác.

Các dữ kiện giả định của tình huống:

- API được truy cập qua Internet và phục vụ khách hàng ở nhiều khu vực.
- Người tấn công cần có một tài khoản hợp lệ hoặc chiếm được tài khoản hợp lệ để thực hiện một số request.
- Kiểm thử bảo mật đã phát hiện thiếu kiểm tra quyền ở một số endpoint cùng nhóm chức năng.
- Chưa có bằng chứng xác nhận dữ liệu khách hàng đã bị truy cập trái phép trong tình huống này.
- Log hiện tại ghi nhận đăng nhập và một phần request, nhưng chưa đủ để xác minh toàn bộ lịch sử truy cập hồ sơ theo từng principal.
- Nhóm kỹ thuật có thể bổ sung kiểm tra quyền ở service layer, kiểm thử truy cập chéo tài khoản và cải thiện log.

Đây là tình huống mô phỏng để thực hành. Các dữ kiện, ngưỡng và kết quả chấm điểm bên dưới chỉ áp dụng cho ví dụ; khi làm việc thực tế phải thay bằng dữ liệu của tổ chức.

## 3. Bước đầu tiên: xác định bối cảnh và phạm vi

Không nên chấm điểm ngay khi chưa xác định rõ đối tượng, mục tiêu và thời gian đánh giá. Cùng một kịch bản có thể có likelihood và impact khác nhau giữa hệ thống thử nghiệm và hệ thống sản xuất, hoặc giữa một nhóm khách hàng và toàn bộ cơ sở khách hàng.

### Thông tin bối cảnh cần xác định

| Thành phần | Câu hỏi cần trả lời | Tình huống mô phỏng |
|---|---|---|
| Mục tiêu nghiệp vụ | Hoạt động nào cần bảo vệ? | Khách hàng chỉ truy cập hồ sơ thuộc quyền của mình |
| Tài sản | Dữ liệu, hệ thống hoặc dịch vụ nào bị ảnh hưởng? | API hồ sơ, cổng khách hàng, cơ sở dữ liệu giao dịch |
| Chủ sở hữu | Ai chịu trách nhiệm về tài sản và rủi ro? | Chủ sở hữu dịch vụ khách hàng |
| Phạm vi | Môi trường, endpoint, người dùng và dữ liệu nào thuộc phạm vi? | API production và endpoint truy xuất hồ sơ |
| Thời hạn | Đánh giá trong khoảng thời gian nào? | 12 tháng tiếp theo, hoặc đến khi có thay đổi trọng yếu |
| Ranh giới | Hệ thống nào nằm trong/ngoài phạm vi? | Dịch vụ định danh bên ngoài là phụ thuộc liên quan |
| Nghĩa vụ | Có yêu cầu pháp lý, quy định hoặc hợp đồng nào? | Nghĩa vụ bảo vệ dữ liệu và điều khoản với khách hàng cần được xác minh |
| Giả định | Điều gì chưa được xác nhận? | Chưa có bằng chứng về truy cập trái phép thực tế |

### Vì sao phải xác định thời hạn?

Likelihood luôn gắn với một khoảng thời gian. “Có khả năng xảy ra” có thể có nghĩa khác nhau nếu xét trong một tháng, một năm hoặc suốt vòng đời hệ thống. Khi so sánh các rủi ro, cần dùng cùng khoảng thời gian hoặc ghi rõ cách quy đổi.

Impact thường mô tả hậu quả nếu sự kiện xảy ra, nhưng vẫn cần nêu điều kiện về quy mô và thời gian. Ví dụ, gián đoạn trong 15 phút có thể có tác động khác với gián đoạn trong 24 giờ.

## 4. Viết kịch bản rủi ro trước khi chấm điểm

Một kịch bản rủi ro cần mô tả quan hệ giữa nguyên nhân, sự kiện và tác động. Cấu trúc tham khảo:

**Do [nguyên nhân/điều kiện], [sự kiện rủi ro] có thể xảy ra đối với [tài sản/phạm vi], dẫn đến [hậu quả đối với mục tiêu].**

Kịch bản của tình huống:

> Do API chưa kiểm tra đầy đủ quyền của người dùng đối với từng hồ sơ và được truy cập từ Internet, người dùng đã xác thực hoặc kẻ tấn công chiếm được tài khoản có thể thay đổi mã hồ sơ để truy cập dữ liệu của khách hàng khác, dẫn đến lộ dữ liệu cá nhân, phát sinh nghĩa vụ xử lý sự cố và ảnh hưởng niềm tin khách hàng.

Kịch bản này có thể được tách thành nhiều rủi ro nếu endpoint, nguyên nhân, chủ sở hữu hoặc hậu quả khác biệt đáng kể. Không nên gộp các sự kiện không liên quan vào một mô tả quá rộng như “API bị tấn công”.

### Kiểm tra chất lượng kịch bản

- Có nêu rõ tài sản và phạm vi không?
- Có xác định được tác nhân hoặc nguồn gây ra sự kiện không?
- Có nêu điểm yếu hoặc điều kiện làm sự kiện khả thi không?
- Có mô tả sự kiện cụ thể, có thể quan sát hoặc kiểm tra không?
- Có nêu hậu quả đối với mục tiêu không?
- Có phân biệt dữ kiện, giả định và điều chưa biết không?

## 5. Likelihood: đánh giá khả năng xảy ra

Likelihood không chỉ là cảm giác “dễ xảy ra” hoặc “khó xảy ra”. Đánh giá cần kết hợp thông tin về mối đe dọa, mức phơi nhiễm, điểm yếu, khả năng khai thác, động cơ, năng lực tác nhân, hiệu lực kiểm soát và lịch sử sự kiện.

### Các yếu tố ảnh hưởng đến likelihood

| Yếu tố | Câu hỏi phân tích | Ví dụ trong tình huống |
|---|---|---|
| Threat source | Ai hoặc điều gì có thể gây ra sự kiện? | Người dùng lạm dụng, kẻ tấn công chiếm tài khoản hoặc tác nhân tự động |
| Threat capability | Tác nhân cần kỹ năng và nguồn lực đến mức nào? | Thay đổi mã hồ sơ trong request có thể không đòi hỏi kỹ thuật cao |
| Threat intent | Có động cơ hoặc lợi ích nào thúc đẩy không? | Dữ liệu cá nhân và giao dịch có thể có giá trị đối với kẻ gian |
| Exposure | Hệ thống có thể bị tiếp cận từ đâu? | API được công khai trên Internet |
| Vulnerability | Có điểm yếu nào tạo đường khai thác? | Thiếu kiểm tra quyền sở hữu ở một số endpoint |
| Exploitability | Có thể khai thác dễ dàng và lặp lại không? | Người dùng đã xác thực có thể thử nhiều mã hồ sơ |
| Control effectiveness | Kiểm soát hiện có có ngăn đúng kịch bản không? | Token hợp lệ và WAF chưa thay thế kiểm tra quyền ở cấp hồ sơ |
| Event history | Có phát hiện, near miss hoặc sự kiện tương tự không? | Kiểm thử đã phát hiện thiếu kiểm soát; chưa xác nhận sự cố thật |
| Change and trend | Bề mặt tấn công hoặc điều kiện có đang tăng không? | Số endpoint và người dùng tăng có thể mở rộng phạm vi |

### Thang likelihood 5 mức tham khảo

Ví dụ dưới đây dùng xác suất ước tính trong 12 tháng để minh họa. Tổ chức có thể dùng mô tả định tính nếu không đủ dữ liệu xác suất, nhưng phải định nghĩa các mức nhất quán.

| Điểm | Mức | Khoảng xác suất minh họa trong 12 tháng | Dấu hiệu định tính |
|---:|---|---:|---|
| 1 | Hiếm (Rare) | Dưới 5% | Cần nhiều điều kiện đặc biệt; chưa thấy dấu hiệu đáng kể; kiểm soát mạnh và được xác minh |
| 2 | Ít khả năng (Unlikely) | Từ 5% đến dưới 20% | Có thể xảy ra nhưng cần điều kiện không phổ biến; đường khai thác bị hạn chế |
| 3 | Có thể (Possible) | Từ 20% đến dưới 50% | Có đường khai thác hợp lý; một số điều kiện thuận lợi tồn tại; sự kiện tương tự có thể đã được ghi nhận |
| 4 | Có khả năng (Likely) | Từ 50% đến dưới 80% | Mức phơi nhiễm đáng kể, điểm yếu có thể khai thác và kiểm soát chưa đủ hiệu lực |
| 5 | Gần như chắc chắn (Almost certain) | Từ 80% trở lên | Sự kiện đang diễn ra, lặp lại thường xuyên hoặc điều kiện khai thác rất thuận lợi |

Các khoảng xác suất chỉ là ví dụ. Không nên gán xác suất chính xác nếu dữ liệu không hỗ trợ. Trong đánh giá định tính, hãy dùng mô tả, bằng chứng và mức độ tin cậy để giải thích tại sao chọn một mức.

### Cách đánh giá likelihood theo từng bước

1. Xác định tác nhân hoặc nguồn gây sự kiện.
2. Đánh giá mức phơi nhiễm và khả năng tiếp cận tài sản.
3. Xác định điểm yếu và đường khai thác khả thi.
4. Xem xét năng lực, động cơ và tần suất hoạt động của tác nhân.
5. Đánh giá kiểm soát hiện có có tác động đến kịch bản cụ thể hay không.
6. Xem xét sự cố, near miss, cảnh báo, kiểm thử và xu hướng.
7. Chọn mức likelihood trong khoảng thời gian đã định và ghi căn cứ.

Không nên lấy số lượng lỗ hổng hoặc số cảnh báo làm likelihood trực tiếp. Cần xác định chúng có liên quan đến kịch bản đang đánh giá không, có thể bị khai thác trong bối cảnh thực tế không và kiểm soát nào làm giảm khả năng đó.

## 6. Impact: đánh giá mức độ hậu quả

Impact là hậu quả nếu kịch bản xảy ra. Đánh giá cần bắt đầu từ mục tiêu và tài sản, sau đó xem xét những chiều bị ảnh hưởng. Không nên chỉ đánh giá thiệt hại tài chính nếu hệ thống còn liên quan dữ liệu cá nhân, nghĩa vụ pháp lý, dịch vụ thiết yếu hoặc uy tín.

### Các chiều impact cần xem xét

| Chiều tác động | Câu hỏi phân tích | Ví dụ trong tình huống |
|---|---|---|
| Confidentiality – bí mật | Dữ liệu nào có thể bị tiết lộ và cho ai? | Hồ sơ định danh và lịch sử giao dịch của khách hàng |
| Integrity – toàn vẹn | Dữ liệu hoặc giao dịch có thể bị sửa, xóa hoặc làm sai lệch không? | Kẻ tấn công có thể thử sửa thông tin hồ sơ nếu API cho phép thao tác ghi |
| Availability – khả dụng | Dịch vụ có thể bị gián đoạn trong bao lâu và phạm vi nào? | Có thể cần khóa API hoặc tài khoản để điều tra và khoanh vùng |
| Financial – tài chính | Có chi phí điều tra, khắc phục, bồi thường hoặc mất doanh thu không? | Chi phí xử lý sự cố, hỗ trợ khách hàng và khôi phục |
| Legal/regulatory – pháp lý/tuân thủ | Có nghĩa vụ thông báo, điều tra hoặc chịu chế tài không? | Cần xác định nghĩa vụ áp dụng theo loại dữ liệu và phạm vi sự cố |
| Customer – khách hàng | Số lượng và mức độ ảnh hưởng đến khách hàng là bao nhiêu? | Khách hàng có thể bị lộ thông tin hoặc mất niềm tin |
| Operational – vận hành | Quy trình hoặc dịch vụ nào bị gián đoạn? | Cổng khách hàng có thể phải hạn chế chức năng trong khi khắc phục |
| Reputation – uy tín | Sự kiện có thể ảnh hưởng niềm tin và quan hệ đối tác không? | Khách hàng giảm niềm tin vào khả năng bảo vệ dữ liệu |
| Safety – an toàn con người | Có nguy cơ ảnh hưởng đến sức khỏe hoặc an toàn không? | Có thể quan trọng với hệ thống y tế, công nghiệp hoặc hạ tầng thiết yếu |

Không phải mọi chiều đều áp dụng cho mọi kịch bản. Hãy ghi “không áp dụng” khi có căn cứ, thay vì bỏ qua mà không giải thích.

### Thang impact 5 mức tham khảo

| Điểm | Mức | Diễn giải tổng quát |
|---:|---|---|
| 1 | Không đáng kể (Insignificant) | Ảnh hưởng rất nhỏ, cục bộ, khôi phục nhanh; không tạo nghĩa vụ hoặc tác động đáng kể |
| 2 | Thấp (Minor) | Gián đoạn hoặc thiệt hại giới hạn, xử lý trong hoạt động thông thường, ít ảnh hưởng khách hàng |
| 3 | Trung bình (Moderate) | Ảnh hưởng rõ đến một quy trình/nhóm khách hàng, cần nguồn lực xử lý bổ sung hoặc có nghĩa vụ cần xem xét |
| 4 | Cao (Major) | Ảnh hưởng đáng kể đến dịch vụ, nhiều khách hàng hoặc dữ liệu nhạy cảm; có chi phí và nghĩa vụ nghiêm trọng |
| 5 | Nghiêm trọng (Severe) | Tác động diện rộng hoặc kéo dài, ảnh hưởng dịch vụ trọng yếu, dữ liệu rất nhạy cảm, nghĩa vụ lớn hoặc mục tiêu chiến lược |

Để thang đo có thể áp dụng, tổ chức nên bổ sung ngưỡng định lượng theo ngành và quy mô, chẳng hạn thời gian gián đoạn, số lượng khách hàng, mức tổn thất, loại dữ liệu hoặc ngưỡng thông báo. Không có ngưỡng tiền tệ hoặc số lượng khách hàng chung phù hợp cho mọi tổ chức.

### Chọn mức impact tổng hợp

Nếu phương pháp của tổ chức không có công thức tổng hợp riêng, có thể dùng mức cao nhất trong các chiều tác động hợp lý và có căn cứ. Cách này tránh việc một tác động nghiêm trọng bị che khuất bởi các chiều khác có mức thấp.

Nếu tổ chức dùng trọng số hoặc mô hình tổng hợp, cần quy định trước cách tính và tránh cộng trực tiếp các đơn vị không tương đương như số giờ gián đoạn, số khách hàng và số tiền. Phải ghi rõ chiều tác động nào quyết định mức tổng hợp và vì sao.

## 7. Phân biệt likelihood, impact và mức rủi ro

Likelihood mô tả khả năng sự kiện xảy ra; impact mô tả hậu quả nếu sự kiện xảy ra; mức rủi ro kết hợp hai yếu tố theo phương pháp đã chọn. Không nên dùng một yếu tố để thay thế yếu tố còn lại.

Ví dụ:

- Một sự kiện có likelihood cao nhưng impact thấp có thể cần biện pháp vận hành đơn giản.
- Một sự kiện có likelihood thấp nhưng impact rất nghiêm trọng vẫn có thể cần ưu tiên vì hậu quả tiềm tàng lớn.
- Một sự kiện vừa có likelihood cao vừa có impact nghiêm trọng thường cần xử lý khẩn trương và chuyển cấp.

Trong ma trận 5×5, tổ chức có thể dùng tích hai điểm làm chỉ số sắp xếp:

\[
Risk\ Score = Likelihood\ Score \times Impact\ Score
\]

Điểm số này là kết quả của thang thứ bậc định tính, không tự động là xác suất tổn thất, giá trị tiền tệ hoặc phép đo tuyến tính. Điểm 20 không có nghĩa rủi ro gấp đôi điểm 10. Ma trận cần được xem cùng mô tả mức, kịch bản và quy tắc chuyển cấp.

## 8. Ma trận likelihood × impact 5×5

Một ma trận tham khảo có thể chia kết quả thành bốn vùng. Màu hoặc tên mức cần được ánh xạ theo khẩu vị và chính sách của tổ chức.

| Likelihood \ Impact | 1 – Không đáng kể | 2 – Thấp | 3 – Trung bình | 4 – Cao | 5 – Nghiêm trọng |
|---|---:|---:|---:|---:|---:|
| 5 – Gần như chắc chắn | 5 – Trung bình | 10 – Cao | 15 – Cao | 20 – Rất cao | 25 – Rất cao |
| 4 – Có khả năng | 4 – Thấp | 8 – Trung bình | 12 – Cao | 16 – Cao | 20 – Rất cao |
| 3 – Có thể | 3 – Thấp | 6 – Trung bình | 9 – Trung bình | 12 – Cao | 15 – Cao |
| 2 – Ít khả năng | 2 – Thấp | 4 – Thấp | 6 – Trung bình | 8 – Trung bình | 10 – Cao |
| 1 – Hiếm | 1 – Thấp | 2 – Thấp | 3 – Thấp | 4 – Trung bình | 5 – Trung bình |

Ngưỡng minh họa trong ma trận:

- 1–4: Thấp.
- 5–9: Trung bình.
- 10–16: Cao.
- 17–25: Rất cao.

Các ngưỡng trên là ví dụ để luyện tập. Tổ chức cần phê duyệt ma trận, định nghĩa mức chấp nhận, tiêu chí chuyển cấp và quy tắc xử lý trường hợp tác động nghiêm trọng. Ví dụ, có thể quy định impact mức 5 luôn cần rà soát cấp cao dù likelihood thấp.

## 9. Đánh giá inherent risk

**Inherent risk (rủi ro vốn có)** là mức rủi ro của kịch bản trước khi tính đến hiệu lực của các kiểm soát. Đánh giá này giúp hiểu mức phơi nhiễm ban đầu và vì sao cần kiểm soát.

Khi chấm inherent risk:

1. Xác định kịch bản và phạm vi.
2. Đánh giá likelihood nếu chưa tính hiệu lực kiểm soát.
3. Đánh giá impact nếu sự kiện xảy ra.
4. Đặt hai mức vào ma trận.
5. Ghi giả định, bằng chứng và lý do chọn mức.

Không nên loại bỏ mọi thông tin về môi trường hiện tại khi đánh giá inherent risk. Bối cảnh như Internet exposure, dữ liệu, kiến trúc và tác nhân vẫn là đầu vào; chỉ không tính hiệu lực giảm rủi ro của kiểm soát.

## 10. Đánh giá actual residual risk

**Actual residual risk (rủi ro còn lại thực tế)** là mức rủi ro sau khi xem xét các kiểm soát hiện đang được triển khai và có hiệu lực tại thời điểm đánh giá. Chỉ tính kiểm soát có bằng chứng về thiết kế, phạm vi và vận hành.

Đối với từng kiểm soát, cần hỏi:

- Kiểm soát có được thiết kế để xử lý đúng kịch bản không?
- Có bao phủ toàn bộ endpoint, tài khoản, dữ liệu và môi trường không?
- Có đang hoạt động trong production không?
- Có kết quả kiểm tra hoặc bằng chứng vận hành không?
- Có ngoại lệ, lỗi, gián đoạn hoặc phụ thuộc làm giảm hiệu lực không?
- Kiểm soát làm giảm likelihood, impact hay cả hai?

Một kiểm soát phát hiện thường giúp giảm thời gian phát hiện và có thể hạn chế impact, nhưng không nhất thiết ngăn sự kiện xảy ra. Một kiểm soát phục hồi có thể giảm thời gian gián đoạn nhưng không làm dữ liệu đã bị lộ trở lại bí mật. Cần xác định đúng tác động của từng kiểm soát đối với từng chiều.

Không được tính một kiểm soát chưa triển khai hoặc chưa xác minh như thể nó đã có hiệu lực. Nếu thiếu bằng chứng, hãy ghi mức độ bất định và chọn cách đánh giá thận trọng theo phương pháp của tổ chức.

## 11. Target residual risk và kế hoạch xử lý

**Target residual risk** là mức rủi ro còn lại mà tổ chức đặt mục tiêu đạt được sau khi hoàn tất các biện pháp xử lý. Đây là mục tiêu tương lai, không phải kết quả hiện tại.

Một kế hoạch xử lý nên ghi:

- Biện pháp cần triển khai và rủi ro/chiều được tác động.
- Phạm vi bao phủ, owner và nguồn lực.
- Mốc hoàn thành và ngày đánh giá lại.
- Tiêu chí chấp nhận và bằng chứng cần thu thập.
- Mức target likelihood, target impact và target residual rating.
- Điều kiện chuyển cấp hoặc chấp nhận rủi ro nếu mục tiêu không đạt.

Trong tình huống API, target có thể là likelihood giảm từ mức 4 xuống mức 2 sau khi triển khai kiểm tra quyền ở service layer trên toàn bộ endpoint, vượt qua kiểm thử truy cập chéo và có log đủ để phát hiện hành vi bất thường. Impact có thể vẫn ở mức 5 vì nếu dữ liệu nhạy cảm bị lộ, hậu quả vẫn nghiêm trọng. Kiểm soát làm giảm khả năng xảy ra không nhất thiết làm giảm hậu quả tối đa.

## 12. Độ tin cậy và bất định của đánh giá

Hai người có thể chọn cùng điểm nhưng dựa trên bằng chứng rất khác nhau. Vì vậy, ngoài điểm số, cần ghi độ tin cậy hoặc mức bất định.

| Mức tin cậy | Đặc điểm | Cách xử lý |
|---|---|---|
| Cao | Có dữ liệu đáng tin cậy, phạm vi rõ, bằng chứng gần thời điểm đánh giá và đã được kiểm tra | Có thể sử dụng kết quả theo phương pháp thông thường |
| Trung bình | Có một số dữ liệu nhưng còn giả định hoặc thiếu một phần phạm vi | Ghi rõ giả định, bổ sung kiểm tra và đặt ngày rà soát |
| Thấp | Dữ liệu thiếu, phạm vi không rõ hoặc chưa có bằng chứng vận hành | Không tạo cảm giác chắc chắn; đánh giá thận trọng và giao hành động thu thập dữ liệu |

Các nguồn bất định có thể gồm:

- Không biết chính xác thời điểm điểm yếu bắt đầu tồn tại.
- Thiếu log hoặc dữ liệu sự cố.
- Không rõ số lượng tài sản, người dùng hoặc dữ liệu bị ảnh hưởng.
- Kết quả kiểm thử không bao phủ production.
- Dữ liệu threat intelligence không đại diện cho môi trường của tổ chức.
- Kiểm soát mới thay đổi nhưng chưa đủ thời gian quan sát.

Không nên dùng một con số likelihood chính xác đến phần trăm nếu dữ liệu chỉ hỗ trợ đánh giá định tính. Hãy nêu dải, mức hoặc giả định phù hợp với độ chính xác thực tế.

## 13. Kết quả chấm điểm cho tình huống API

Áp dụng thang minh họa ở trên, nhóm đánh giá như sau.

### Inherent likelihood

Chọn **4 – Có khả năng (Likely)** vì:

- API được truy cập từ Internet.
- Thiếu kiểm tra quyền ở cấp từng hồ sơ là một điểm yếu cụ thể.
- Một tài khoản hợp lệ có thể được dùng để thử thay đổi mã hồ sơ.
- Kỹ thuật khai thác tương đối đơn giản nếu endpoint có hành vi như mô tả.
- Kiểm soát xác thực, TLS và WAF không trực tiếp chứng minh quyền sở hữu hồ sơ được kiểm tra đúng.

Việc kiểm thử phát hiện điểm yếu làm tăng độ tin cậy rằng đường khai thác tồn tại. Tuy nhiên, chưa có bằng chứng truy cập trái phép thực tế nên không kết luận sự kiện đã xảy ra.

### Inherent impact

Chọn **5 – Nghiêm trọng (Severe)** vì:

- Dữ liệu có thông tin định danh và lịch sử giao dịch, được phân loại Confidential.
- Nếu bị truy cập hàng loạt, nhiều khách hàng có thể bị ảnh hưởng.
- Tổ chức có thể phải điều tra, khắc phục, hỗ trợ khách hàng và xem xét nghĩa vụ thông báo theo phạm vi thực tế.
- Sự kiện có thể làm suy giảm niềm tin khách hàng và ảnh hưởng hoạt động dịch vụ.

Mức 5 cần được xác nhận bằng phân loại dữ liệu, số lượng bản ghi, nghĩa vụ áp dụng và tiêu chí impact của tổ chức. Nếu phạm vi dữ liệu nhỏ hơn hoặc dữ liệu đã được giảm định danh hiệu quả, cần đánh giá lại thay vì giữ mức cao theo mặc định.

### Inherent rating

Likelihood 4 × Impact 5 = 20, tương ứng **Rất cao** theo ma trận minh họa. Đây là mức rủi ro vốn có trước khi tính hiệu lực kiểm soát.

### Actual residual risk hiện tại

Các kiểm soát hiện có gồm xác thực token, TLS, WAF và ghi nhận một phần request. Tuy nhiên, chúng chưa chứng minh khả năng ngăn truy cập chéo hồ sơ. Log chưa đủ để xác minh toàn bộ lịch sử truy cập. Vì vậy, nhóm chưa có căn cứ để giảm đáng kể likelihood hoặc impact của kịch bản cụ thể.

Đánh giá hiện tại vẫn là **Likelihood 4, Impact 5, Residual rating Rất cao** cho đến khi kiểm soát quyền ở cấp hồ sơ được triển khai và xác minh. Đây là điểm quan trọng: có nhiều kiểm soát không đồng nghĩa kiểm soát đúng kịch bản.

### Target residual risk

Sau khi kiểm tra quyền ở service layer được triển khai đầy đủ, test case truy cập chéo đạt, log được cải thiện và giám sát hoạt động, tổ chức đặt mục tiêu:

- Likelihood: **2 – Ít khả năng**.
- Impact: **5 – Nghiêm trọng** nếu sự kiện vẫn xảy ra.
- Target residual score: 2 × 5 = 10, mức **Cao** theo ma trận minh họa.

Target vẫn ở mức Cao vì hậu quả tiềm tàng của việc lộ dữ liệu nhạy cảm còn nghiêm trọng. Tổ chức cần xem xét khẩu vị và có thể cần kiểm soát bổ sung, giới hạn phạm vi dữ liệu hoặc cơ chế giảm tác động.

## 14. Bảng tổng hợp đánh giá

| Trạng thái | Likelihood | Impact | Điểm ma trận | Mức | Giải thích |
|---|---:|---:|---:|---|---|
| Inherent | 4 | 5 | 20 | Rất cao | API công khai, thiếu kiểm tra quyền hồ sơ, dữ liệu nhạy cảm |
| Actual residual hiện tại | 4 | 5 | 20 | Rất cao | Kiểm soát hiện có chưa xử lý đúng đường truy cập chéo |
| Target residual sau xử lý | 2 | 5 | 10 | Cao | Kiểm tra quyền được triển khai và xác minh; impact tối đa vẫn nghiêm trọng |

Bảng này phải đi kèm căn cứ, owner, ngày đánh giá và độ tin cậy. Không nên chỉ lưu ba cặp điểm mà bỏ mất lý do và điều kiện để đạt target.

## 15. So sánh với khẩu vị rủi ro

Risk appetite là mức và loại rủi ro tổ chức sẵn sàng chấp nhận để đạt mục tiêu. Risk tolerance hoặc threshold quy định giới hạn cụ thể để cảnh báo và chuyển cấp. Một mức target không tự động chứng minh rủi ro nằm trong khẩu vị.

Ví dụ, tổ chức quy định rủi ro liên quan truy cập trái phép dữ liệu khách hàng không được vượt mức Trung bình nếu không có quyết định đặc biệt của cấp có thẩm quyền. Khi đó:

- Inherent và actual residual hiện tại ở mức Rất cao, vượt giới hạn.
- Target residual ở mức Cao vẫn vượt khẩu vị.
- Kế hoạch cần thêm biện pháp làm giảm likelihood, giảm phạm vi dữ liệu có thể bị lộ hoặc tăng khả năng phát hiện và khoanh vùng.
- Nếu không thể đưa rủi ro về giới hạn, phải chuyển cấp và quyết định tiếp tục, hạn chế hoặc dừng hoạt động theo thẩm quyền.

Không nên hạ mức impact chỉ để làm kết quả nằm trong khẩu vị. Mọi thay đổi thang đo, ngưỡng hoặc khẩu vị cần được phê duyệt và lưu lịch sử.

## 16. Chọn biện pháp xử lý theo kết quả likelihood và impact

Biện pháp cần nhắm vào yếu tố tạo ra likelihood hoặc impact. Một kiểm soát chỉ có giá trị khi có quan hệ rõ với kịch bản.

| Yếu tố cần giảm | Biện pháp có thể xem xét | Cách xác minh |
|---|---|---|
| Likelihood – thiếu kiểm tra quyền | Bổ sung authorization check ở service layer cho từng hồ sơ | Test người dùng A truy cập hồ sơ B bị từ chối |
| Likelihood – phạm vi endpoint chưa rõ | Lập inventory endpoint và rà soát toàn bộ đường truy cập dữ liệu | Báo cáo coverage và review kiến trúc |
| Likelihood – tài khoản bị lạm dụng | MFA, bảo vệ phiên, giới hạn đăng nhập và thu hồi token | Kiểm thử xác thực và kiểm tra cấu hình |
| Impact – phạm vi dữ liệu | Giảm dữ liệu trả về, giới hạn truy vấn hàng loạt và phân vùng quyền | Kiểm thử response, truy vấn và giới hạn phạm vi |
| Impact – phát hiện chậm | Log theo principal/resource, cảnh báo truy cập bất thường và giám sát | Thử tạo sự kiện và xác minh cảnh báo đến đúng nhóm |
| Impact – ứng phó chậm | Quy trình khóa tài khoản, thu hồi token và xử lý sự cố | Diễn tập và đo thời gian phản ứng |

Nếu một biện pháp chỉ làm giảm likelihood, không được tự động giảm impact. Nếu muốn giảm impact, cần có biện pháp thực sự giới hạn phạm vi, thời gian hoặc hậu quả của sự kiện.

## 17. Phân tích độ nhạy và kiểm tra tính nhất quán

Đánh giá nên được thử thách bằng câu hỏi “nếu giả định thay đổi thì điểm có thay đổi không?”. Phân tích độ nhạy giúp nhận ra yếu tố nào quyết định kết quả.

Ví dụ với kịch bản API:

- Nếu API chỉ truy cập được qua mạng riêng và không có tài khoản người dùng bên ngoài, likelihood có thể giảm.
- Nếu dữ liệu chỉ là thông tin công khai, impact có thể giảm.
- Nếu log không đầy đủ và không thể xác định phạm vi, độ tin cậy giảm; không nên tự suy ra impact thấp.
- Nếu kiểm soát quyền được triển khai nhưng chỉ bao phủ 70% endpoint, likelihood của kịch bản vẫn có thể cao.
- Nếu kiểm soát quyền đã bao phủ 100% endpoint nhưng chưa có kiểm thử độc lập, cần ghi nhận bất định và chưa vội đánh giá hiệu lực cao.

### Câu hỏi phản biện khi rà soát điểm

1. Có bằng chứng nào ủng hộ mức likelihood đã chọn?
2. Có yếu tố nào khiến khả năng xảy ra cao hơn đánh giá ban đầu?
3. Tác động lớn nhất có thể xảy ra là gì và có hợp lý trong phạm vi không?
4. Có bỏ sót khách hàng, dữ liệu, hệ thống hoặc nghĩa vụ nào không?
5. Kiểm soát được tính đến có thực sự xử lý đúng kịch bản không?
6. Có đang tính hai lần cùng một kiểm soát hoặc cùng một tác động không?
7. Nếu một giả định không đúng, kết quả sẽ thay đổi ra sao?
8. Người đánh giá khác có thể tái tạo kết quả từ hồ sơ hiện có không?

## 18. Mẫu worksheet để thực hành

Người học có thể dùng mẫu sau cho một kịch bản rủi ro khác. Mỗi trường cần được điền bằng dữ liệu của tình huống và có giải thích.

| Trường | Nội dung cần điền |
|---|---|
| Risk ID / Title | Mã và tên rủi ro |
| Business objective | Mục tiêu nghiệp vụ cần bảo vệ |
| Asset / Data | Tài sản, dữ liệu và mức phân loại |
| Scope / Time horizon | Phạm vi và khoảng thời gian đánh giá |
| Risk scenario | Nguyên nhân – sự kiện – tác động |
| Threat source | Tác nhân hoặc nguồn gây sự kiện |
| Vulnerability/condition | Điểm yếu hoặc điều kiện thuận lợi |
| Existing controls | Kiểm soát hiện có và bằng chứng |
| Likelihood rationale | Căn cứ đánh giá khả năng xảy ra |
| Likelihood score | Mức 1–5 theo thang đã chọn |
| Impact dimensions | Các chiều tác động áp dụng và lý do |
| Impact rationale | Căn cứ chọn mức tác động tổng hợp |
| Impact score | Mức 1–5 theo thang đã chọn |
| Inherent rating | Kết quả ma trận trước kiểm soát |
| Actual residual rating | Kết quả sau kiểm soát đang có hiệu lực |
| Confidence/uncertainty | Mức tin cậy và dữ liệu còn thiếu |
| Appetite comparison | Trong, sát hay vượt khẩu vị |
| Treatment / Target | Hành động, mức mục tiêu và thời hạn |
| Risk owner / Action owner | Người chịu trách nhiệm |
| Evidence / Review date | Bằng chứng và ngày đánh giá lại |

### Mẫu câu giải thích điểm

**Likelihood:** “Chọn mức [x] trong [khoảng thời gian] vì [mức phơi nhiễm], [điểm yếu/đường khai thác], [năng lực hoặc động cơ tác nhân] và [hiệu lực kiểm soát]. Bằng chứng gồm [nguồn]. Mức độ tin cậy là [cao/trung bình/thấp] do [lý do].”

**Impact:** “Chọn mức [y] vì nếu kịch bản xảy ra, [tài sản/dữ liệu/dịch vụ] có thể chịu [hậu quả] trên các chiều [CIA/tài chính/pháp lý/vận hành/khách hàng]. Mức tổng hợp được quyết định bởi [chiều nghiêm trọng nhất hoặc quy tắc tổng hợp]. Bằng chứng/giả định gồm [nguồn].”

## 19. Quy trình hoàn thành capstone

Thực hiện theo thứ tự để bảo đảm kết quả có thể truy vết:

1. Đọc tình huống và xác định mục tiêu nghiệp vụ.
2. Liệt kê tài sản, dữ liệu, chủ sở hữu và phạm vi.
3. Viết một kịch bản rủi ro cụ thể theo nguyên nhân – sự kiện – tác động.
4. Xác định thời hạn đánh giá và các giả định.
5. Đánh giá inherent likelihood và ghi căn cứ.
6. Đánh giá inherent impact theo từng chiều phù hợp.
7. Dùng ma trận đã chọn để xác định inherent rating.
8. Kiểm tra kiểm soát hiện có bằng bằng chứng và đánh giá actual residual risk.
9. Xác định target residual risk sau các hành động dự kiến.
10. So sánh với khẩu vị, xác định khoảng trống và cấp cần chuyển.
11. Đề xuất xử lý, owner, thời hạn, tiêu chí thành công và bằng chứng.
12. Rà soát chéo để kiểm tra giả định, điểm số, tính nhất quán và khả năng tái lập.

```mermaid
flowchart TD
    A[Chọn mục tiêu và phạm vi] --> B[Viết kịch bản rủi ro]
    B --> C[Đánh giá inherent likelihood]
    C --> D[Đánh giá inherent impact]
    D --> E[Tra ma trận và ghi inherent rating]
    E --> F[Kiểm tra kiểm soát hiện có]
    F --> G[Đánh giá actual residual risk]
    G --> H[Đặt target residual risk]
    H --> I[So sánh với appetite/tolerance]
    I --> J[Chọn treatment, owner và hạn]
    J --> K[Rà soát bằng chứng và phê duyệt]
```

## 20. Tiêu chí đánh giá chất lượng bài làm

| Tiêu chí | Đạt yêu cầu khi |
|---|---|
| Kịch bản | Nêu rõ nguyên nhân, sự kiện, tài sản và tác động |
| Bối cảnh | Có phạm vi, thời hạn, owner, dữ kiện và giả định |
| Likelihood | Điểm có căn cứ từ threat, exposure, vulnerability, controls và lịch sử |
| Impact | Xem xét các chiều phù hợp, không chỉ tài chính |
| Ma trận | Áp dụng đúng phiên bản thang đo và ngưỡng đã chọn |
| Inherent/residual | Phân biệt rõ rủi ro vốn có, actual residual và target residual |
| Bằng chứng | Có nguồn, ngày, phạm vi và giới hạn dữ liệu |
| Khẩu vị | Kết luận rõ trong hay vượt appetite/tolerance |
| Xử lý | Hành động có owner, thời hạn, tiêu chí xác minh và bằng chứng |
| Trình bày | Người khác có thể hiểu và tái tạo cách đánh giá |

Một bài làm không đạt nếu chỉ ghi hai điểm số mà không giải thích. Điểm số là kết quả của lập luận và bằng chứng, không thay thế chúng.

## 21. Những lỗi thường gặp khi đánh giá likelihood và impact

- **Chấm điểm trước khi viết kịch bản:** không rõ sự kiện nào đang được đánh giá.
- **Không xác định thời hạn:** likelihood không có ý nghĩa so sánh.
- **Nhầm lỗ hổng với likelihood:** có lỗ hổng không tự động cho biết xác suất xảy ra.
- **Dùng số cảnh báo làm xác suất:** không kiểm tra cảnh báo có liên quan đến kịch bản hay không.
- **Đánh giá impact chỉ theo tài chính:** bỏ qua dữ liệu, khách hàng, pháp lý, vận hành và uy tín.
- **Lấy điểm trung bình làm impact:** có thể che khuất một chiều hậu quả nghiêm trọng.
- **Coi điểm ma trận là xác suất hoặc tổn thất tiền tệ:** diễn giải sai thang thứ bậc.
- **Tính kiểm soát chưa triển khai:** làm residual risk thấp giả tạo.
- **Không phân biệt actual với target:** báo cáo mục tiêu như thể đã đạt.
- **Đánh giá thấp vì chưa có sự cố:** thiếu sự kiện quan sát không chứng minh likelihood bằng không.
- **Không ghi bất định:** tạo cảm giác chắc chắn dù dữ liệu thiếu.
- **Không xem xét kiểm soát theo kịch bản:** có nhiều kiểm soát nhưng không xử lý đúng đường rủi ro.
- **Không cập nhật khi thay đổi:** điểm cũ tiếp tục được dùng dù kiến trúc, dữ liệu hoặc mối đe dọa đã đổi.
- **Hạ điểm để phù hợp khẩu vị:** làm sai lệch đánh giá và che giấu nhu cầu quyết định.

## 22. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm trong đánh giá |
|---|---|
| Risk owner | Xác nhận kịch bản, phạm vi, đánh giá và phương án xử lý trong phạm vi được giao |
| Business/asset owner | Cung cấp giá trị tài sản, tác động nghiệp vụ và thời gian chịu đựng |
| Information Security | Phân tích threat, vulnerability, exposure và hiệu lực kiểm soát bảo mật |
| System/service owner | Cung cấp kiến trúc, cấu hình, log, phụ thuộc và trạng thái vận hành |
| Data owner/Privacy | Xác định loại dữ liệu, phạm vi chủ thể và tác động quyền riêng tư |
| Legal/Compliance | Xác nhận nghĩa vụ pháp lý, quy định và hợp đồng liên quan |
| Risk/GRC | Duy trì phương pháp, thang đo, ma trận, kiểm tra tính nhất quán và báo cáo |
| Control owner | Cung cấp bằng chứng thiết kế, phạm vi và hiệu lực vận hành kiểm soát |
| Management/risk authority | Xem xét rủi ro vượt khẩu vị, phê duyệt nguồn lực hoặc chấp nhận rủi ro theo thẩm quyền |
| Internal Audit | Đánh giá độc lập tính phù hợp và hiệu lực của phương pháp, hồ sơ và kiểm soát |

Người đánh giá kỹ thuật không nên tự quyết định toàn bộ impact nghiệp vụ hoặc nghĩa vụ pháp lý nếu không có chuyên môn và thẩm quyền phù hợp. Cần phối hợp các owner để kết quả phản ánh đầy đủ bối cảnh.

## 23. Bằng chứng và hồ sơ cần lưu

Hồ sơ đánh giá nên cho phép người rà soát hiểu cách đi từ dữ kiện đến điểm số và quyết định.

Các bằng chứng có thể gồm:

- Mô tả hệ thống, tài sản, dữ liệu và sơ đồ luồng dữ liệu.
- Kịch bản rủi ro, threat model và kết quả kiểm thử.
- Danh mục điểm yếu, mức phơi nhiễm và nguồn threat intelligence phù hợp.
- Nhật ký, cảnh báo, sự cố, near miss và kết quả kiểm tra.
- Phân loại dữ liệu và đánh giá tác động nghiệp vụ.
- Yêu cầu pháp lý, quy định, hợp đồng và ý kiến chuyên môn.
- Danh sách kiểm soát, owner, phạm vi và kết quả kiểm tra hiệu lực.
- Thang đo, ma trận, phiên bản phương pháp và ngày đánh giá.
- Căn cứ likelihood, impact, inherent và residual rating.
- Giả định, mức tin cậy, giới hạn dữ liệu và bất đồng trong đánh giá.
- Quyết định xử lý, ngoại lệ, chấp nhận rủi ro và kế hoạch hành động.
- Lịch sử thay đổi, người đánh giá, người rà soát và ngày đánh giá lại.

Thông tin về lỗ hổng, kiến trúc và dữ liệu khách hàng có thể nhạy cảm. Cần phân loại hồ sơ, giới hạn quyền truy cập và lưu bằng chứng theo chính sách của tổ chức.

## 24. Liên hệ với các khung và phương pháp

Các tiêu chuẩn và phương pháp sau hỗ trợ đánh giá likelihood, impact và quản lý rủi ro. Cần đối chiếu phiên bản và phạm vi áp dụng của tổ chức.

- **ISO/IEC 27001** yêu cầu tổ chức xác định tiêu chí đánh giá và chấp nhận rủi ro, thực hiện đánh giá và xử lý rủi ro an toàn thông tin, đồng thời duy trì thông tin dạng văn bản về kết quả.
- **ISO/IEC 27005** cung cấp hướng dẫn quản lý rủi ro an toàn thông tin, hỗ trợ xác định bối cảnh, nhận diện, phân tích likelihood/impact, đánh giá, xử lý và theo dõi.
- **NIST SP 800-30** hướng dẫn đánh giá rủi ro, xem xét mối đe dọa, điểm yếu, khả năng xảy ra, tác động và mức độ không chắc chắn.
- **NIST Cybersecurity Framework 2.0** hỗ trợ quản trị và quản lý rủi ro an ninh mạng theo bối cảnh, mục tiêu và hồ sơ rủi ro của tổ chức.
- **FAIR (Factor Analysis of Information Risk)** cung cấp cách tiếp cận định lượng để phân tích tần suất sự kiện tổn thất và quy mô tổn thất khi tổ chức có dữ liệu và năng lực phù hợp.

Ma trận định tính và phương pháp định lượng có mục đích khác nhau. Không nên trộn điểm định tính với giá trị tiền tệ hoặc xác suất định lượng nếu chưa có mô hình chuyển đổi và giả định rõ ràng.

## Kết luận

Đánh giá likelihood và impact là quá trình lập luận có cấu trúc dựa trên kịch bản, bối cảnh, dữ liệu và hiệu lực kiểm soát. Likelihood cần phản ánh khả năng sự kiện xảy ra trong một khoảng thời gian cụ thể; impact cần xem xét những hậu quả có thể ảnh hưởng đến tài sản, dữ liệu, khách hàng, dịch vụ, nghĩa vụ và mục tiêu tổ chức.

Ma trận giúp sắp xếp ưu tiên nhưng không thay thế bằng chứng hoặc giải thích. Cần phân biệt inherent risk, actual residual risk và target residual risk; ghi nhận bất định; so sánh với khẩu vị; rồi giao hành động có owner, thời hạn và tiêu chí xác minh. Khi người khác có thể tái tạo kết quả từ hồ sơ, tổ chức có cơ sở tốt hơn để ưu tiên nguồn lực, phê duyệt quyết định và theo dõi rủi ro an toàn thông tin.
