# Xác định likelihood

## Likelihood trong đánh giá rủi ro an toàn thông tin

**Likelihood (khả năng xảy ra)** là mức độ có thể xảy ra của một sự kiện hoặc kịch bản rủi ro trong một khoảng thời gian và phạm vi xác định. Khi đánh giá rủi ro an toàn thông tin, likelihood giúp tổ chức trả lời: kịch bản đã mô tả có khả năng xảy ra đến mức nào, dựa trên những điều kiện và bằng chứng nào?

Trong module `SECURITY_GOVERNANCE_RISK`, việc xác định likelihood cần gắn với tài sản, mối đe dọa, điểm yếu, bối cảnh vận hành, kiểm soát hiện có và thời hạn đánh giá. Tổ chức không thể ước lượng có ý nghĩa nếu chỉ hỏi chung chung “khả năng bị tấn công có cao không?”. Cần xác định một kịch bản cụ thể, chẳng hạn tài khoản quản trị cloud bị chiếm quyền do thông tin xác thực bị lộ, từ đó xem xét mức độ phơi nhiễm, năng lực và hoạt động của tác nhân đe dọa, khả năng khai thác điểm yếu, cũng như hiệu quả của kiểm soát.

Likelihood là một thành phần của đánh giá rủi ro, thường được xem xét cùng impact (mức độ tác động). Hai thành phần này cần được đánh giá riêng trước khi kết hợp theo phương pháp của tổ chức. Một kịch bản có thể ít xảy ra nhưng gây hậu quả rất lớn; kịch bản khác có thể xảy ra thường xuyên nhưng mỗi lần chỉ gây tác động nhỏ. Việc tách bạch giúp lãnh đạo hiểu căn cứ của mức rủi ro và lựa chọn biện pháp phù hợp.

## 1. Likelihood là gì và đo điều gì?

Likelihood thể hiện mức độ có thể xảy ra của sự kiện được nêu trong risk scenario. Cách hiểu cụ thể phụ thuộc phương pháp đánh giá mà tổ chức lựa chọn. Có tổ chức ước lượng khả năng một sự kiện xảy ra trong một năm; tổ chức khác ước lượng tần suất sự kiện, khả năng một tác nhân khai thác thành công hoặc khả năng một điều kiện nguy hiểm dẫn đến gián đoạn.

Để kết quả nhất quán, tổ chức cần xác định rõ đang ước lượng điều gì. Ví dụ:

- Khả năng một email lừa đảo được gửi đến nhân viên thuộc phạm vi trong 12 tháng.
- Khả năng một người dùng nhấp vào liên kết và nhập thông tin xác thực trong một chiến dịch giả định.
- Khả năng tài khoản đặc quyền bị sử dụng trái phép trong một khoảng thời gian.
- Khả năng một nhà cung cấp trọng yếu bị gián đoạn đủ lâu để ảnh hưởng dịch vụ của tổ chức trong một năm.
- Tần suất một máy chủ thuộc phạm vi phát sinh cấu hình sai có thể truy cập từ Internet.

Các câu hỏi trên không đo cùng một sự kiện. Email lừa đảo được gửi đến không đồng nghĩa tài khoản bị chiếm quyền; tài khoản bị chiếm quyền cũng không đồng nghĩa dữ liệu chắc chắn bị lấy cắp. Một risk scenario cần xác định ranh giới sự kiện và hậu quả để tránh đánh giá likelihood quá rộng hoặc trộn nhiều sự kiện thành một con số.

### Định nghĩa sự kiện trước khi ước lượng

Một kịch bản rủi ro nên mô tả tối thiểu:

- **Tài sản hoặc mục tiêu bị ảnh hưởng:** dữ liệu, dịch vụ, hệ thống, quy trình hoặc danh tính.
- **Tác nhân hoặc nguồn gây rủi ro:** người bên ngoài, người nội bộ, lỗi con người, lỗi kỹ thuật, nhà cung cấp hoặc sự kiện môi trường.
- **Điều kiện hoặc điểm yếu:** cấu hình, quyền truy cập, quy trình, phụ thuộc hoặc biện pháp bảo vệ chưa đủ.
- **Sự kiện cần ước lượng:** điều gì có thể xảy ra và ranh giới của sự kiện.
- **Thời hạn:** khoảng thời gian dùng để ước lượng, ví dụ một quý hoặc 12 tháng.
- **Phạm vi:** hệ thống, đơn vị, số người dùng, vùng triển khai hoặc tập giao dịch liên quan.

Ví dụ, “rủi ro bị tấn công mạng” không đủ cụ thể. Có thể viết rõ hơn: “Trong 12 tháng tới, tài khoản quản trị của nền tảng cloud có thể bị chiếm quyền thông qua thông tin xác thực bị lộ, dẫn đến truy cập trái phép vào tài nguyên production.” Khi đó, reviewer có thể đánh giá số lượng tài khoản, bề mặt truy cập, phương thức xác thực, mức độ phơi nhiễm và bằng chứng về các chiến dịch tấn công liên quan.

## 2. Phân biệt likelihood, probability và frequency

Likelihood là khái niệm đánh giá mức có thể xảy ra. Trong phương pháp định lượng, likelihood có thể được biểu diễn bằng probability (xác suất) hoặc frequency/rate (tần suất/tốc độ xảy ra). Hai cách biểu diễn này có liên hệ nhưng không đồng nghĩa.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Likelihood** | Nhận định mức có thể xảy ra của một sự kiện theo phương pháp đánh giá | Khả năng tài khoản bị chiếm quyền được xếp mức cao |
| **Probability (xác suất)** | Khả năng một sự kiện xảy ra trong một phạm vi và thời hạn xác định, thường biểu diễn từ 0 đến 1 hoặc phần trăm | Xác suất có ít nhất một lần gián đoạn trong 12 tháng được ước lượng là 0,2 |
| **Frequency (tần suất)** | Số lần sự kiện xảy ra trong một đơn vị thời gian hoặc trên một số lượng cơ hội | Trung bình 3 sự cố mỗi năm trong nhóm hệ thống tương tự |
| **Rate (tốc độ xảy ra)** | Số sự kiện kỳ vọng trên một đơn vị thời gian hoặc mức phơi nhiễm | Số lần lỗi trên mỗi 10.000 giao dịch |

Probability cần gắn với thời hạn. Câu “xác suất 20%” thiếu ý nghĩa nếu không biết đó là trong một tháng, một năm hay toàn bộ vòng đời tài sản. Frequency cần nêu rõ mẫu số và đơn vị. “Ba lần mỗi năm” có thể không so sánh được giữa một hệ thống có 10 người dùng và nền tảng có hàng triệu giao dịch.

Với dữ liệu tần suất, tổ chức có thể dùng mô hình xác suất để ước lượng khả năng có ít nhất một sự kiện trong khoảng thời gian. Chẳng hạn, nếu giả định sự kiện xảy ra độc lập theo một quá trình Poisson với rate ổn định \(\lambda\), xác suất có ít nhất một sự kiện trong thời gian \(t\) là:

\[
P(N(t)\geq 1)=1-e^{-\lambda t}
\]

Mô hình này chỉ phù hợp khi các giả định về rate và quá trình xảy ra có cơ sở. Sự cố an toàn thông tin thường không độc lập, có thể tập trung theo chiến dịch, thay đổi theo mùa hoặc tăng đột biến sau một lỗ hổng mới. Vì vậy, không nên áp dụng công thức chỉ để tạo ra con số có vẻ chính xác.

## 3. Likelihood khác impact như thế nào?

Likelihood mô tả khả năng sự kiện xảy ra; impact mô tả hậu quả nếu sự kiện xảy ra. Một kịch bản cần cả hai góc nhìn để đánh giá mức rủi ro.

| Kịch bản | Likelihood minh họa | Impact minh họa | Hàm ý |
|---|---|---|---|
| Email lừa đảo gửi đến nhân viên | Có thể cao do phạm vi tiếp xúc rộng | Thấp nếu chỉ dừng ở email bị chặn | Tần suất cao không tự động có nghĩa rủi ro tổng thể cao |
| Tài khoản quản trị bị chiếm quyền | Có thể thấp đến trung bình tùy kiểm soát và mức phơi nhiễm | Rất cao nếu có quyền truy cập nhiều tài nguyên production | Sự kiện ít xảy ra vẫn cần ưu tiên nếu hậu quả lớn |
| Một máy trạm không trọng yếu bị lỗi | Có thể trung bình | Thấp nếu có thiết bị thay thế và không chứa dữ liệu nhạy cảm | Có thể xử lý qua quy trình vận hành thông thường |
| Nhà cung cấp thanh toán trọng yếu ngừng hoạt động | Phụ thuộc lịch sử, kiến trúc và khả năng phục hồi | Cao hoặc rất cao tùy thời gian gián đoạn | Cần đánh giá phụ thuộc và phương án liên tục |

Không nên tăng likelihood chỉ vì impact lớn. Nếu hậu quả nghiêm trọng, điều đó có thể làm tăng mức ưu tiên xử lý ngay cả khi likelihood thấp, nhưng hai đánh giá vẫn cần có căn cứ riêng. Việc cố ý đẩy likelihood lên để phản ánh mức độ lo ngại sẽ làm sai lệch thông tin và khó chọn kiểm soát phù hợp.

## 4. Những yếu tố ảnh hưởng đến likelihood

Likelihood hình thành từ nhiều yếu tố liên quan đến tác nhân, cơ hội, điểm yếu, môi trường và kiểm soát. Không có một danh sách yếu tố duy nhất áp dụng cho mọi kịch bản; reviewer cần chọn yếu tố có quan hệ nhân quả với sự kiện đang đánh giá.

### 4.1. Tác nhân và nguồn đe dọa

Đối với kịch bản có tác nhân cố ý, cần xem xét:

- Mức độ hoạt động của nhóm hoặc loại tác nhân liên quan.
- Năng lực kỹ thuật, nguồn lực và mức độ chuyên môn cần thiết.
- Động cơ hoặc lợi ích có thể đạt được.
- Mức độ nhắm mục tiêu vào ngành, tổ chức hoặc loại tài sản.
- Khả năng tiếp cận mục tiêu và cơ hội khai thác.
- Các chiến dịch, kỹ thuật và xu hướng đã được quan sát.

Không nên suy ra likelihood chỉ từ việc một nhóm tấn công nổi tiếng đang hoạt động. Cần xem xét liệu nhóm đó có động cơ, năng lực và đường tiếp cận phù hợp với tổ chức hay không.

### 4.2. Mức độ phơi nhiễm và cơ hội xảy ra

Tài sản càng dễ tiếp cận hoặc có nhiều điểm kết nối thì cơ hội xảy ra một số kịch bản có thể tăng. Các yếu tố gồm:

- Dịch vụ có được công khai trên Internet hay chỉ truy cập qua mạng nội bộ?
- Có bao nhiêu tài khoản, endpoint, API hoặc nhà cung cấp có quyền truy cập?
- Dữ liệu có được chia sẻ với nhiều hệ thống và bên ngoài không?
- Tài sản có được sử dụng thường xuyên và bởi nhiều người không?
- Hệ thống có được triển khai ở nhiều vùng hoặc môi trường không?
- Có điểm truy cập từ xa, tài khoản dùng chung hoặc giao diện quản trị công khai không?

Phạm vi lớn có thể làm tăng số cơ hội xảy ra, nhưng cần tránh so sánh số lượng tuyệt đối mà không xét mẫu số. Một hệ thống có nhiều người dùng nhưng được kiểm soát tốt có thể có likelihood khác một hệ thống nhỏ nhưng mở rộng quyền truy cập và thiếu giám sát.

### 4.3. Điểm yếu và khả năng khai thác

Điểm yếu có thể là lỗ hổng kỹ thuật, cấu hình sai, quy trình thiếu bước xác minh, phân quyền rộng, thiếu đào tạo hoặc phụ thuộc không được kiểm soát. Reviewer cần xem xét:

- Điểm yếu có tồn tại trong tài sản thuộc phạm vi không?
- Có đường khai thác khả thi từ vị trí của tác nhân không?
- Điều kiện khai thác có dễ đáp ứng hay cần quyền hoặc kiến thức đặc biệt?
- Có mã khai thác hoặc kỹ thuật đã được quan sát trong thực tế không?
- Điểm yếu có được khắc phục hoặc giảm thiểu không?
- Có nhiều lớp kiểm soát khiến việc khai thác khó hơn không?

Việc có một lỗ hổng trong cơ sở dữ liệu lỗ hổng không tự động chứng minh hệ thống của tổ chức dễ bị khai thác. Cần xác minh phiên bản, cấu hình, khả năng tiếp cận, điều kiện khai thác và trạng thái khắc phục.

### 4.4. Kiểm soát hiện có

Kiểm soát có thể làm giảm likelihood bằng cách ngăn sự kiện xảy ra hoặc giảm khả năng tác nhân thành công. Ví dụ:

- MFA chống phishing, quản lý danh tính và quyền tối thiểu làm giảm khả năng chiếm quyền tài khoản.
- Phân đoạn mạng và kiểm soát truy cập làm giảm đường di chuyển giữa các hệ thống.
- Quản lý bản vá và cấu hình an toàn làm giảm cơ hội khai thác điểm yếu.
- Kiểm tra kép và xác nhận độc lập làm giảm khả năng gian lận hoặc sai sót quy trình.
- Giám sát và cảnh báo có thể rút ngắn thời gian phát hiện; tác động đến likelihood của sự kiện ban đầu cần được phân biệt với khả năng sự kiện kéo dài hoặc leo thang.

Không nên giả định một kiểm soát đang tồn tại là kiểm soát hiệu quả. Cần xem xét thiết kế, phạm vi, hiệu quả vận hành, ngoại lệ và bằng chứng. Một chính sách yêu cầu MFA không chứng minh MFA được bật cho mọi tài khoản thuộc phạm vi.

### 4.5. Thay đổi và điều kiện môi trường

Likelihood có thể thay đổi theo thời gian do:

- Triển khai ứng dụng, API, vùng cloud hoặc tích hợp mới.
- Thay đổi nhân sự, quyền truy cập hoặc nhà cung cấp.
- Lỗ hổng mới, công cụ khai thác mới hoặc chiến dịch tấn công mới.
- Thay đổi hành vi người dùng, khối lượng giao dịch hoặc quy trình.
- Mất kiểm soát do cấu hình drift, hết hạn chứng chỉ hoặc lỗi tự động hóa.
- Sự kiện thời tiết, điện, viễn thông hoặc chuỗi cung ứng.
- Kiểm soát bị gián đoạn, quá tải hoặc không còn được vận hành.

Đánh giá likelihood cần có ngày hiệu lực và thời hạn tham chiếu. Mức đánh giá cũ có thể không còn phù hợp sau khi bối cảnh thay đổi.

## 5. Phân biệt likelihood vốn có và likelihood còn lại

**Inherent likelihood (khả năng xảy ra vốn có)** là ước lượng khả năng kịch bản xảy ra trước khi tính đến hiệu quả của các kiểm soát liên quan. **Residual likelihood (khả năng xảy ra còn lại)** là ước lượng sau khi xem xét các kiểm soát hiện có và mức độ chúng thực sự làm giảm khả năng xảy ra.

Ví dụ với tài khoản quản trị:

- Trước kiểm soát, tài khoản có thể đăng nhập từ Internet bằng mật khẩu; không có MFA và quyền quản trị rộng. Những điều kiện này làm tăng cơ hội chiếm quyền.
- Sau kiểm soát, tài khoản chỉ truy cập qua danh tính được quản lý, MFA chống phishing, quyền được cấp theo thời hạn và phiên quản trị được giám sát. Nếu bằng chứng cho thấy các biện pháp được triển khai đầy đủ và hoạt động ổn định, likelihood còn lại có thể thấp hơn.

Việc giảm likelihood cần dựa trên bằng chứng. Nếu MFA chỉ áp dụng cho một phần tài khoản hoặc có ngoại lệ không được giám sát, không nên đánh giá residual likelihood như thể toàn bộ phạm vi được bảo vệ.

Kiểm soát có thể tác động đến likelihood, impact hoặc cả hai. Ví dụ, phân đoạn mạng có thể giảm khả năng sự kiện lan rộng; sao lưu và phục hồi thường làm giảm impact của mất dữ liệu hoặc gián đoạn, dù không ngăn sự kiện ban đầu. Khi đánh giá, cần ghi rõ kiểm soát đang tác động vào phần nào của kịch bản.

| Góc nhìn | Câu hỏi | Ví dụ |
|---|---|---|
| Inherent likelihood | Nếu chưa tính hiệu quả kiểm soát, sự kiện có thể xảy ra đến mức nào trong điều kiện hiện tại? | Tài khoản quản trị truy cập từ Internet và chỉ dùng mật khẩu |
| Control effectiveness | Kiểm soát có được thiết kế và vận hành đủ tốt để thay đổi khả năng xảy ra không? | MFA, giới hạn nguồn truy cập, quản lý quyền và giám sát |
| Residual likelihood | Sau khi tính kiểm soát thực tế, khả năng sự kiện còn lại ở mức nào? | Chỉ một nhóm tài khoản có ngoại lệ; cần đánh giá riêng phạm vi đó |

Không nên tính residual likelihood bằng cách trừ một số điểm tùy ý khỏi inherent likelihood nếu phương pháp của tổ chức không định nghĩa phép tính đó. Thang đo định tính thường cần đánh giá lại theo bằng chứng và tiêu chí, thay vì chuyển đổi số học máy móc.

## 6. Phương pháp định tính

Đánh giá định tính dùng các mức mô tả như rất thấp, thấp, trung bình, cao và rất cao. Phương pháp này phù hợp khi dữ liệu lịch sử hạn chế, sự kiện khó định lượng hoặc tổ chức cần phân loại nhất quán để ưu tiên xử lý.

Một thang likelihood minh họa:

| Mức | Mô tả minh họa trong thời hạn 12 tháng | Dấu hiệu cần xem xét |
|---|---|---|
| **1 – Rất thấp** | Sự kiện khó xảy ra trong điều kiện đã xác định; chưa có dấu hiệu phù hợp và nhiều điều kiện ngăn chặn có hiệu quả | Bề mặt phơi nhiễm hạn chế, kiểm soát được kiểm chứng, không có đường khai thác khả thi đã biết |
| **2 – Thấp** | Có thể xảy ra nhưng không thường gặp; cần nhiều điều kiện hoặc cơ hội hiếm | Có một số điểm yếu nhưng phạm vi hẹp, kiểm soát bổ trợ hoạt động |
| **3 – Trung bình** | Có cơ hội thực tế; sự kiện có thể xảy ra trong một số điều kiện | Tài sản có phơi nhiễm đáng kể, đã có dấu hiệu hoặc sai lệch, kiểm soát chưa bao phủ hoàn toàn |
| **4 – Cao** | Có khả năng xảy ra trong điều kiện hiện tại; có cơ hội và đường khai thác tương đối rõ | Tác nhân hoạt động, điểm yếu dễ tiếp cận, nhiều ngoại lệ hoặc kiểm soát vận hành không ổn định |
| **5 – Rất cao** | Sự kiện được kỳ vọng xảy ra hoặc đã xảy ra lặp lại trong phạm vi và thời hạn tương tự | Tấn công đang diễn ra, điều kiện khai thác phổ biến, kiểm soát quan trọng thất bại hoặc sự kiện tái diễn |

Đây là ví dụ về cách mô tả, không phải ngưỡng bắt buộc. Tổ chức cần điều chỉnh định nghĩa theo loại rủi ro, quy mô, dữ liệu và khẩu vị rủi ro. Nếu dùng thang điểm 1–5, cần hướng dẫn cách phân biệt các mức liền kề và yêu cầu bằng chứng tối thiểu.

### Viết tiêu chí theo thời hạn và phạm vi

Mô tả “có thể xảy ra” thường quá rộng. Có thể bổ sung khoảng thời gian và dấu hiệu định tính. Ví dụ:

- Rất thấp: không có sự kiện trong các kỳ quan sát phù hợp, không có đường khai thác khả thi và kiểm soát đã được xác minh.
- Trung bình: có điều kiện xảy ra, đã có sự kiện tương tự trong ngành hoặc có một số ngoại lệ chưa được xử lý.
- Cao: tài sản phơi nhiễm trực tiếp, có hoạt động khai thác liên quan và kiểm soát quan trọng không bao phủ đầy đủ.

Không nên dùng riêng lịch sử “chưa từng xảy ra” để xếp mức rất thấp. Việc không ghi nhận sự cố có thể do thiếu giám sát, thời gian quan sát ngắn hoặc sự kiện chưa được phát hiện.

## 7. Phương pháp định lượng

Đánh giá định lượng ước lượng likelihood bằng xác suất, tần suất hoặc mô hình thống kê. Phương pháp này có thể hữu ích khi tổ chức có dữ liệu đủ chất lượng, định nghĩa sự kiện ổn định và phạm vi quan sát phù hợp.

Ví dụ, tổ chức có thể phân tích:

- Số lần sự cố xảy ra trên một số lượng giao dịch hoặc thiết bị.
- Tỷ lệ tài khoản bị khóa do hoạt động đăng nhập bất thường.
- Tỷ lệ thành công của một loại tấn công trong các lần thử được quan sát.
- Tần suất gián đoạn của nhà cung cấp trong nhiều năm.
- Xác suất ít nhất một lần sự kiện xảy ra trong kỳ ngân sách hoặc kỳ đánh giá.

### Dữ liệu cần có

Để ước lượng có cơ sở, cần xác định:

- Định nghĩa sự kiện và tiêu chí ghi nhận có nhất quán không?
- Dữ liệu bao phủ bao lâu và bao nhiêu đối tượng?
- Mẫu số là số tài khoản, thiết bị, giao dịch, ngày vận hành hay cơ hội tấn công?
- Có thay đổi lớn về công nghệ, quy trình hoặc kiểm soát trong thời gian quan sát không?
- Sự kiện có được ghi nhận đầy đủ hay có nguy cơ bị bỏ sót?
- Các quan sát có độc lập hay tập trung theo chiến dịch/sự kiện chung?
- Dữ liệu lịch sử có tương đồng với môi trường hiện tại không?

Ví dụ, 6 sự cố trong 3 năm tương ứng với trung bình 2 sự cố mỗi năm trong phạm vi dữ liệu đã ghi nhận. Con số này không tự động có nghĩa xác suất xảy ra sự cố trong năm tới là 200% hoặc có đúng 2 sự cố. Cần xác định sự kiện có thể lặp lại nhiều lần, mức phơi nhiễm có ổn định và dữ liệu có đầy đủ không.

### Khi dữ liệu ít hoặc không đầy đủ

Sự kiện nghiêm trọng có thể hiếm và không có đủ dữ liệu lịch sử. Khi đó, tổ chức có thể kết hợp:

- Dữ liệu sự cố nội bộ và ngành.
- Threat intelligence có liên quan đến tác nhân và tài sản.
- Kết quả kiểm thử, red team, penetration test hoặc diễn tập.
- Đánh giá của chuyên gia và người vận hành.
- Dữ liệu về mức phơi nhiễm, số lượng tài sản và điểm yếu.
- Mô hình kịch bản, phân tích điều kiện và giả định.

Ước lượng chuyên gia vẫn có thể hữu ích, nhưng cần ghi rõ người tham gia, vai trò, căn cứ, giả định, khoảng ước lượng và mức độ tin cậy. Không nên trình bày ý kiến chuyên gia như dữ liệu thống kê thực nghiệm.

## 8. Chọn phương pháp phù hợp với dữ liệu và mục tiêu

Không phải mọi rủi ro đều cần mô hình định lượng phức tạp. Phương pháp cần tương xứng với chất lượng dữ liệu, mức độ quan trọng và quyết định cần hỗ trợ.

| Phương pháp | Khi phù hợp | Điểm cần thận trọng |
|---|---|---|
| Thang định tính | Cần sàng lọc và ưu tiên nhiều rủi ro; dữ liệu định lượng hạn chế | Định nghĩa mức phải rõ; dễ chịu ảnh hưởng bởi chủ quan |
| Đánh giá chuyên gia có cấu trúc | Sự kiện hiếm, mới hoặc thiếu dữ liệu lịch sử | Cần nhiều góc nhìn, ghi giả định và tránh neo vào một ý kiến |
| Phân tích tần suất lịch sử | Có dữ liệu sự cố tương đối đầy đủ và sự kiện được định nghĩa nhất quán | Lịch sử có thể không đại diện cho điều kiện tương lai |
| Phân tích xác suất | Có thể mô hình hóa sự kiện và thời hạn với giả định hợp lý | Kết quả phụ thuộc mạnh vào giả định và dữ liệu đầu vào |
| Mô phỏng hoặc phân tích kịch bản | Nhiều yếu tố tương tác, cần xem xét phạm vi kết quả | Không nên coi mô phỏng là dự báo chắc chắn |
| Phân tích xu hướng/leading indicators | Muốn phát hiện điều kiện làm likelihood tăng | Chỉ báo có thể tương quan mà không phải nguyên nhân trực tiếp |

Tổ chức có thể dùng phương pháp kết hợp. Ví dụ, dùng thang định tính để xếp loại danh mục, sau đó dùng dữ liệu định lượng cho một số rủi ro trọng yếu có dữ liệu tốt. Kết quả cần được chuẩn hóa để có thể so sánh và giải thích.

## 9. Sử dụng bằng chứng để ước lượng likelihood

Likelihood cần dựa trên bằng chứng phù hợp với kịch bản. Một nguồn đơn lẻ hiếm khi đủ để giải thích toàn bộ đánh giá.

| Nguồn bằng chứng | Thông tin có thể hỗ trợ | Câu hỏi xác minh |
|---|---|---|
| Incident register | Số lượng, loại, thời điểm và xu hướng sự cố | Có bao gồm sự kiện suýt xảy ra và sự cố chưa gây thiệt hại không? |
| SIEM/SOC và log | Hoạt động đáng ngờ, cảnh báo, nỗ lực truy cập và hành vi bất thường | Phạm vi log có đầy đủ, đồng bộ thời gian và được giám sát không? |
| Vulnerability management | Lỗ hổng, mức nghiêm trọng, thời gian tồn tại và trạng thái vá | Phiên bản và cấu hình có thực sự bị ảnh hưởng không? |
| Threat intelligence | Tác nhân, kỹ thuật, chiến dịch và mục tiêu liên quan | Thông tin có mới, đáng tin và phù hợp với ngành/tài sản không? |
| Asset inventory/CMDB | Số lượng, loại tài sản, môi trường, owner và phụ thuộc | Danh mục có đầy đủ và được xác minh không? |
| IAM và access review | Tài khoản, quyền, MFA, ngoại lệ và truy cập của bên thứ ba | Có bao phủ tài khoản cục bộ, dịch vụ và tài khoản khẩn cấp không? |
| Control testing | Hiệu quả thiết kế và vận hành của kiểm soát | Mẫu, kỳ, phương pháp và bằng chứng có đại diện không? |
| Change records | Thay đổi kiến trúc, cấu hình, quyền và nhà cung cấp | Có thay đổi ngoài quy trình hoặc drift không? |
| Industry/peer data | Sự kiện tương tự trong ngành hoặc nhóm tổ chức tương đồng | Quy mô, kiến trúc, mức phơi nhiễm có thể so sánh không? |
| Expert assessment | Hiểu biết về điều kiện, hành vi và khả năng xảy ra | Ý kiến có được ghi căn cứ và đối chiếu với dữ liệu khác không? |

### Đánh giá chất lượng dữ liệu

Trước khi dùng dữ liệu, reviewer cần kiểm tra:

- **Tính đầy đủ:** có bỏ sót đơn vị, hệ thống, loại sự kiện hoặc khoảng thời gian không?
- **Tính chính xác:** sự kiện có được phân loại đúng và loại bỏ bản ghi trùng không?
- **Tính nhất quán:** định nghĩa và cách ghi nhận có thay đổi qua các kỳ không?
- **Tính kịp thời:** dữ liệu có đủ mới để phản ánh bối cảnh hiện tại không?
- **Tính đại diện:** mẫu có tương đồng với tài sản và môi trường đang đánh giá không?
- **Khả năng truy xuất:** có nguồn, thời điểm trích xuất và người chịu trách nhiệm không?

Nếu công cụ giám sát mới được triển khai gần đây, số sự cố phát hiện có thể tăng do khả năng quan sát tốt hơn chứ không phải likelihood thực tế tăng. Ngược lại, thiếu log hoặc giám sát không đầy đủ có thể khiến tổ chức đánh giá thấp khả năng xảy ra.

## 10. Xây dựng thang likelihood nhất quán

Thang likelihood cần được thiết kế để người đánh giá khác nhau có thể áp dụng tương đối nhất quán. Một thang tốt có:

- Số mức vừa đủ để phân biệt, tránh tạo quá nhiều cấp khó sử dụng.
- Định nghĩa bằng ngôn ngữ rõ và có ví dụ.
- Thời hạn tham chiếu thống nhất hoặc hướng dẫn chuyển đổi giữa các thời hạn.
- Phạm vi đối tượng và mẫu số rõ ràng.
- Tiêu chí bằng chứng cho mỗi mức.
- Hướng dẫn đánh giá khi dữ liệu thiếu hoặc mâu thuẫn.
- Quy tắc tổng hợp khi có nhiều kịch bản hoặc nhiều đơn vị.
- Cơ chế rà soát và hiệu chỉnh khi kết quả không nhất quán.

Ví dụ, một thang định tính 5 mức có thể dùng cho đánh giá sơ bộ. Đối với rủi ro có dữ liệu tốt, tổ chức có thể định nghĩa thêm khoảng xác suất. Nếu dùng khoảng xác suất, cần bảo đảm không chồng lấn và không để khoảng trống giữa các mức.

| Mức | Khoảng xác suất minh họa trong 12 tháng | Cách diễn giải |
|---|---:|---|
| Rất thấp | Dưới 5% | Hiếm trong kỳ, với điều kiện và phạm vi đã xác định |
| Thấp | Từ 5% đến dưới 20% | Có thể xảy ra nhưng không được kỳ vọng thường xuyên |
| Trung bình | Từ 20% đến dưới 50% | Cơ hội xảy ra đáng kể trong kỳ |
| Cao | Từ 50% đến dưới 80% | Có khả năng xảy ra trong kỳ |
| Rất cao | Từ 80% trở lên | Rất có khả năng xảy ra trong kỳ |

Các ngưỡng trên chỉ là ví dụ để minh họa cấu trúc. Tổ chức không nên áp dụng trực tiếp nếu chưa hiệu chỉnh theo dữ liệu, khẩu vị rủi ro, loại kịch bản và mức độ quyết định cần hỗ trợ. Với sự kiện lặp lại nhiều lần, cần quy định rõ xác suất “ít nhất một lần” hay tần suất kỳ vọng; không được trộn hai cách hiểu trong cùng một thang.

### Thời hạn đánh giá và khả năng so sánh

Likelihood 10% trong một tháng không tương đương 10% trong một năm. Nếu các đánh giá dùng thời hạn khác nhau, cần chuẩn hóa hoặc ghi rõ để người đọc không so sánh trực tiếp. Không phải lúc nào cũng có thể chuyển đổi bằng phép nhân đơn giản; phép chuyển đổi phụ thuộc giả định về tính độc lập, rate ổn định và khả năng lặp lại.

Nếu một rủi ro có thời hạn gắn với dự án, ví dụ trong 6 tháng triển khai, nên đánh giá theo vòng đời dự án hoặc kỳ triển khai thay vì ép vào chu kỳ năm. Khi tổng hợp danh mục, cần giữ thông tin thời hạn gốc.

## 11. Độ tin cậy và bất định của ước lượng

Likelihood là một ước lượng dựa trên thông tin tại thời điểm đánh giá, không phải sự thật chắc chắn về tương lai. Hai đánh giá cùng xếp mức “trung bình” có thể khác nhau về độ tin cậy: một đánh giá có dữ liệu nhiều năm và phạm vi đầy đủ; đánh giá kia dựa trên vài cuộc phỏng vấn và dữ liệu thiếu.

Nên ghi riêng:

- **Mức likelihood:** kết quả ước lượng theo thang đã chọn.
- **Mức độ tin cậy (confidence):** mức tin tưởng vào chất lượng dữ liệu, giả định và phương pháp.
- **Bất định (uncertainty):** những điều chưa biết có thể làm kết quả thay đổi.
- **Giả định:** điều kiện được coi là đúng để thực hiện ước lượng.

Ví dụ, tổ chức đánh giá likelihood của sự cố từ nhà cung cấp là trung bình nhưng confidence thấp vì không có dữ liệu sự cố, báo cáo assurance đã cũ và nhà cung cấp chưa cung cấp thông tin bên thầu phụ. Kết quả không nên được diễn giải như một ước lượng chắc chắn. Tổ chức có thể yêu cầu bằng chứng bổ sung, áp dụng biện pháp thận trọng hoặc tăng giám sát.

### Tránh thiên lệch khi đánh giá

Các thiên lệch thường gặp gồm:

- **Availability bias:** đánh giá quá cao sự kiện vừa xảy ra hoặc được truyền thông nhiều.
- **Recency bias:** chỉ dựa vào dữ liệu gần đây và bỏ qua xu hướng dài hạn.
- **Anchoring:** bám vào con số hoặc mức đánh giá đầu tiên được đưa ra.
- **Confirmation bias:** chỉ tìm bằng chứng hỗ trợ nhận định ban đầu.
- **Overconfidence:** tin rằng kinh nghiệm cá nhân đủ để dự đoán một sự kiện phức tạp.
- **Base-rate neglect:** bỏ qua tần suất nền hoặc dữ liệu của nhóm tương đồng.
- **False precision:** dùng con số nhiều chữ số dù dữ liệu không đủ chính xác.

Có thể giảm thiên lệch bằng cách dùng tiêu chí trước khi thảo luận, mời nhiều vai trò, yêu cầu bằng chứng phản biện, ghi nhận ý kiến khác biệt và xem xét các kịch bản thay thế.

## 12. Kết hợp dữ liệu và ý kiến chuyên gia

Trong nhiều tình huống, dữ liệu lịch sử không đủ để tự động đưa ra likelihood. Ý kiến chuyên gia có thể bổ sung hiểu biết về kiến trúc, tác nhân, điều kiện khai thác và thay đổi mới. Tuy nhiên, cần tổ chức quá trình thu thập ý kiến có cấu trúc.

Một cách làm:

1. Cung cấp cùng một mô tả kịch bản, thời hạn và phạm vi cho các chuyên gia.
2. Yêu cầu mỗi người đưa ra mức hoặc khoảng ước lượng độc lập trước khi thảo luận nhóm.
3. Yêu cầu nêu bằng chứng, giả định và yếu tố làm tăng/giảm likelihood.
4. So sánh các nhận định và xác định lý do khác biệt.
5. Đối chiếu với dữ liệu nội bộ, threat intelligence và kết quả kiểm soát.
6. Ghi mức thống nhất, ý kiến thiểu số và mức độ tin cậy.
7. Xác định điều kiện hoặc dữ liệu mới có thể làm thay đổi kết luận.

Không nên lấy trung bình các con số chuyên gia một cách máy móc nếu họ đang đánh giá các kịch bản hoặc giả định khác nhau. Trước tiên cần làm rõ sự khác biệt về phạm vi, định nghĩa và thời hạn.

## 13. Quy trình xác định likelihood từ đầu đến cuối

Một quy trình thực tế có thể triển khai theo các bước sau:

1. **Xác định risk scenario:** mô tả tài sản, tác nhân, điều kiện, sự kiện và hậu quả.
2. **Chốt thời hạn và phạm vi:** xác định kỳ đánh giá, số lượng tài sản, môi trường và đơn vị.
3. **Xác định cách đo:** chọn likelihood định tính, probability hoặc frequency; nêu rõ sự kiện được đo.
4. **Thu thập dữ liệu:** lấy thông tin sự cố, log, lỗ hổng, threat intelligence, kiểm soát và thay đổi.
5. **Đánh giá chất lượng:** kiểm tra độ đầy đủ, chính xác, mới, đại diện và giới hạn của dữ liệu.
6. **Phân tích điều kiện:** xem xét tác nhân, cơ hội, điểm yếu, mức phơi nhiễm và các kiểm soát.
7. **Ước lượng inherent likelihood:** xác định mức trước khi tính hiệu quả kiểm soát theo phương pháp.
8. **Đánh giá kiểm soát:** kiểm tra thiết kế, phạm vi, vận hành, ngoại lệ và bằng chứng.
9. **Ước lượng residual likelihood:** đánh giá lại khả năng sau kiểm soát thực tế.
10. **Hiệu chỉnh theo thang:** áp dụng định nghĩa và tiêu chí nhất quán.
11. **Ghi confidence và bất định:** nêu giả định, khoảng trống và ý kiến khác biệt.
12. **Rà soát và phê duyệt:** để đúng owner xem xét và ghi quyết định theo thẩm quyền.
13. **Theo dõi trigger:** cập nhật khi xuất hiện sự cố, thay đổi hoặc bằng chứng mới.

```mermaid
flowchart TD
    A[Mô tả risk scenario] --> B[Chốt thời hạn và phạm vi]
    B --> C[Chọn cách đo likelihood]
    C --> D[Thu thập dữ liệu và bằng chứng]
    D --> E[Kiểm tra chất lượng và giới hạn]
    E --> F[Phân tích tác nhân, cơ hội, điểm yếu]
    F --> G[Ước lượng inherent likelihood]
    G --> H[Đánh giá thiết kế và vận hành kiểm soát]
    H --> I[Ước lượng residual likelihood]
    I --> J[Áp dụng thang và ghi confidence]
    J --> K[Owner rà soát và phê duyệt]
    K --> L[Theo dõi trigger và cập nhật]
```

## 14. Ví dụ thực hành: likelihood của kịch bản lộ thông tin xác thực

Một tổ chức vận hành nền tảng CRM trên cloud. Nhân viên truy cập qua danh tính doanh nghiệp; một số tài khoản quản trị được sử dụng để thay đổi cấu hình và quản lý dữ liệu khách hàng. Tổ chức muốn đánh giá kịch bản: “Trong 12 tháng tới, một tài khoản quản trị thuộc phạm vi có thể bị chiếm quyền do thông tin xác thực bị lộ hoặc bị đánh cắp, dẫn đến truy cập trái phép vào tài nguyên production.”

### Xác định phạm vi

Phạm vi gồm tài khoản quản trị con người trong tenant production, tài khoản truy cập từ xa và tài khoản của nhà cung cấp có quyền quản trị. Tài khoản dịch vụ được đánh giá riêng vì cách xác thực và cơ chế sử dụng khác nhau. Thời hạn là 12 tháng kể từ ngày đánh giá.

### Thu thập bằng chứng

Nhóm đánh giá thu thập:

- Danh sách tài khoản quản trị từ IAM và cloud platform.
- Trạng thái MFA, phương thức xác thực và ngoại lệ.
- Log đăng nhập bất thường và cảnh báo SOC trong các kỳ trước.
- Báo cáo phishing simulation và sự cố lộ thông tin xác thực.
- Kết quả rà soát quyền, danh sách tài khoản nhà cung cấp và tài khoản không hoạt động.
- Thông tin threat intelligence về kỹ thuật đánh cắp thông tin xác thực có liên quan.
- Bằng chứng kiểm tra quyền truy cập có điều kiện và quản lý phiên đặc quyền.

Nhóm phát hiện danh sách tài khoản quản trị từ IAM không bao gồm một số tài khoản cục bộ của ứng dụng. Do đó, mẫu số ban đầu chưa đầy đủ. Nhóm cần bổ sung nguồn ứng dụng trước khi kết luận về toàn bộ phạm vi.

### Ước lượng inherent likelihood

Trước khi tính kiểm soát, tổ chức xem xét tài khoản có quyền cao, khả năng truy cập từ xa, mức độ phổ biến của kỹ thuật đánh cắp thông tin xác thực và phạm vi dữ liệu. Với nhiều tài khoản có quyền quản trị và dịch vụ truy cập từ Internet, cơ hội xảy ra không thể coi là hiếm. Tổ chức có thể xếp inherent likelihood ở mức cao theo thang nội bộ, kèm căn cứ về bề mặt phơi nhiễm và threat intelligence.

### Đánh giá kiểm soát và residual likelihood

Tổ chức xác minh MFA, quyền truy cập có điều kiện, giới hạn nguồn truy cập, quản lý phiên đặc quyền, cảnh báo và quy trình thu hồi tài khoản. Kết quả cho thấy phần lớn tài khoản quản trị dùng MFA, nhưng một số tài khoản cục bộ chưa được tích hợp và có ngoại lệ. Nhóm không được phép giả định toàn bộ tài khoản đã được bảo vệ.

Sau khi đánh giá phạm vi và hiệu quả vận hành, nhóm có thể xếp residual likelihood ở mức trung bình theo thang nội bộ, với confidence trung bình do dữ liệu ứng dụng cục bộ chưa đầy đủ. Mức này là kết quả minh họa của tình huống, không phải khuyến nghị mặc định cho mọi tổ chức.

### Hành động và cập nhật

Control owner được giao tích hợp tài khoản cục bộ vào danh mục, bật cơ chế xác thực phù hợp, thu hồi tài khoản không cần thiết và kiểm tra lại quyền. Risk owner xem xét rủi ro còn lại, thời hạn và biện pháp tạm thời. Khi các tài khoản được tích hợp và kiểm tra lại, likelihood cần được ước lượng lại dựa trên bằng chứng mới.

Ví dụ cho thấy kết quả likelihood phụ thuộc vào phạm vi và chất lượng dữ liệu. Nếu bỏ sót tài khoản cục bộ, tổ chức có thể đánh giá thấp cơ hội xảy ra dù thang đo được thiết kế tốt.

## 15. Theo dõi và cập nhật likelihood

Likelihood không nên được giữ nguyên đến hết năm nếu điều kiện rủi ro thay đổi. Tổ chức cần xác định sự kiện kích hoạt đánh giá lại, người chịu trách nhiệm và nguồn thông tin.

Các trigger có thể gồm:

- Có sự cố, sự kiện suýt xảy ra hoặc hoạt động đáng ngờ mới.
- Xuất hiện lỗ hổng có thể khai thác hoặc kỹ thuật tấn công mới.
- Thay đổi bề mặt Internet, API, tài khoản, quyền hoặc kiến trúc.
- Triển khai hoặc loại bỏ kiểm soát quan trọng.
- Nhà cung cấp, bên thầu phụ hoặc vị trí dữ liệu thay đổi.
- Kết quả kiểm thử cho thấy đường khai thác khả thi.
- Xu hướng cảnh báo, thất bại xác thực hoặc cấu hình sai tăng đáng kể.
- Dữ liệu mới làm thay đổi giả định hoặc mức độ tin cậy.

Khi cập nhật, cần lưu mức cũ, mức mới, ngày, căn cứ, người đánh giá và lý do thay đổi. Nếu likelihood tăng do threat intelligence mới nhưng chưa có bằng chứng hệ thống bị khai thác, cần giải thích đây là thay đổi trong nhận định về điều kiện đe dọa; không mô tả thành sự cố đã xảy ra.

## 16. Chuyển likelihood thành quyết định quản trị

Likelihood chỉ có giá trị khi hỗ trợ quyết định. Sau khi xác định likelihood và impact, tổ chức kết hợp hai thành phần theo ma trận hoặc phương pháp đã phê duyệt để xác định mức rủi ro. Kết quả cần được so sánh với khẩu vị, dung sai và giới hạn áp dụng.

Các quyết định có thể gồm:

- Bổ sung hoặc cải thiện kiểm soát phòng ngừa.
- Tăng giám sát, phát hiện và cảnh báo.
- Giảm bề mặt phơi nhiễm hoặc giới hạn quyền truy cập.
- Thay đổi kiến trúc, quy trình hoặc nhà cung cấp.
- Chuyển cấp nếu rủi ro vượt ngưỡng hoặc ngoài thẩm quyền.
- Chấp nhận rủi ro còn lại bởi người có thẩm quyền, kèm điều kiện và thời hạn.
- Theo dõi thêm khi độ tin cậy thấp và cần dữ liệu bổ sung.

Không nên dùng likelihood đơn lẻ để quyết định chấp nhận rủi ro. Một kịch bản likelihood thấp nhưng impact rất cao có thể vẫn cần kiểm soát hoặc phương án dự phòng. Tương tự, một likelihood cao không tự động dẫn đến đầu tư lớn nếu impact rất thấp và có cách xử lý vận hành phù hợp.

## 17. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Đánh giá likelihood khi kịch bản chưa rõ | Mỗi người hình dung một sự kiện khác nhau | Mô tả tài sản, tác nhân, điều kiện, sự kiện, phạm vi và thời hạn |
| Không nêu thời hạn | Không thể diễn giải hoặc so sánh xác suất | Ghi rõ kỳ đánh giá và ngày hiệu lực |
| Dùng likelihood để phản ánh impact | Mức đánh giá bị thổi phồng và khó lựa chọn kiểm soát | Đánh giá likelihood và impact riêng |
| Chỉ dựa vào số sự cố lịch sử | Bỏ qua thay đổi và sự kiện chưa được phát hiện | Kết hợp dữ liệu, threat intelligence, mức phơi nhiễm và kiểm soát |
| Coi không có sự cố là likelihood bằng không | Đánh giá thấp rủi ro do thiếu quan sát | Kiểm tra chất lượng giám sát, thời gian quan sát và sự kiện suýt xảy ra |
| Dùng xác suất không có mẫu số hoặc thời hạn | Con số gây hiểu nhầm | Nêu phạm vi, thời hạn và định nghĩa sự kiện |
| Trộn tần suất với xác suất | So sánh sai các kịch bản | Ghi rõ đang đo số lần hay khả năng ít nhất một lần |
| Giả định mọi kiểm soát đều hiệu quả | Residual likelihood thấp hơn thực tế | Kiểm tra thiết kế, phạm vi, vận hành và ngoại lệ |
| Dùng số quá chính xác khi dữ liệu yếu | Tạo cảm giác chắc chắn giả | Dùng khoảng ước lượng, mức định tính và confidence |
| Không cập nhật khi bối cảnh thay đổi | Hồ sơ rủi ro lỗi thời | Xác định trigger và chủ sở hữu cập nhật |
| Không ghi giả định và ý kiến khác biệt | Khó giải thích và tái lập kết quả | Lưu căn cứ, giả định, giới hạn và người đánh giá |

## 18. Mẫu hồ sơ xác định likelihood

Một bản ghi likelihood có thể gồm:

| Trường | Nội dung cần ghi |
|---|---|
| Risk ID | Mã kịch bản rủi ro |
| Risk statement | Tài sản, tác nhân, điều kiện, sự kiện và hậu quả |
| Scope | Hệ thống, đơn vị, người dùng, vùng và đối tượng liên quan |
| Time horizon | Khoảng thời gian ước lượng và ngày hiệu lực |
| Likelihood definition | Sự kiện hoặc kết quả chính xác đang được ước lượng |
| Method | Định tính, xác suất, tần suất, mô hình hoặc ý kiến chuyên gia |
| Evidence sources | Incident, log, threat intelligence, asset data, control test và nguồn khác |
| Data quality | Độ đầy đủ, chính xác, mới, đại diện và giới hạn |
| Inherent likelihood | Mức hoặc khoảng ước lượng trước kiểm soát |
| Relevant controls | Kiểm soát ảnh hưởng đến khả năng xảy ra |
| Control effectiveness | Kết quả đánh giá thiết kế, vận hành và ngoại lệ |
| Residual likelihood | Mức hoặc khoảng ước lượng sau kiểm soát |
| Confidence | Mức tin cậy và lý do |
| Assumptions/uncertainty | Giả định và điều chưa biết |
| Reviewer/owner | Người đánh giá và người chịu trách nhiệm xem xét |
| Review trigger | Sự kiện hoặc thời điểm cần đánh giá lại |
| Decision/reference | Quyết định liên quan và hồ sơ phê duyệt |

Hồ sơ cần liên kết đến bằng chứng gốc hoặc bản trích xuất có kiểm soát. Không nên lưu thông tin xác thực, token hoặc dữ liệu nhạy cảm không cần thiết chỉ để chứng minh một ước lượng.

## Tự kiểm tra

Trước khi chốt likelihood, hãy tự hỏi:

- Kịch bản và sự kiện được ước lượng đã được mô tả đủ rõ chưa?
- Phạm vi và thời hạn có được xác định không?
- Đang đo likelihood, probability hay frequency?
- Có dữ liệu và bằng chứng phù hợp với tài sản và môi trường không?
- Tác nhân, cơ hội, điểm yếu và điều kiện khai thác đã được xem xét chưa?
- Kiểm soát có được kiểm chứng về thiết kế, phạm vi và vận hành không?
- Inherent likelihood và residual likelihood có được phân biệt không?
- Likelihood có được đánh giá độc lập với impact không?
- Chất lượng dữ liệu, giả định, bất định và confidence có được ghi lại không?
- Có trigger và owner để cập nhật khi bối cảnh thay đổi không?

Nếu một câu hỏi chưa có câu trả lời, cần ghi rõ khoảng trống và bước xác minh. Một ước lượng hữu ích không chỉ đưa ra mức cao hay thấp; nó phải giải thích sự kiện nào được xem xét, trong thời hạn nào, dựa trên bằng chứng gì và còn điều gì chưa biết.

## Kết luận

Xác định likelihood là quá trình ước lượng khả năng một kịch bản rủi ro xảy ra trong phạm vi và thời hạn cụ thể. Kết quả cần dựa trên mô tả sự kiện rõ ràng, dữ liệu có chất lượng, mức phơi nhiễm, tác nhân, điểm yếu, điều kiện môi trường và hiệu quả thực tế của kiểm soát. Tổ chức có thể dùng phương pháp định tính, định lượng hoặc kết hợp, nhưng cần nêu rõ cách đo, giả định, giới hạn và độ tin cậy.

Likelihood phải được đánh giá riêng với impact, đồng thời phân biệt mức vốn có và mức còn lại sau kiểm soát. Khi có bằng chứng hoặc thay đổi mới, owner cần cập nhật ước lượng và chuyển kết quả thành quyết định xử lý, giám sát hoặc chấp nhận rủi ro đúng thẩm quyền. Cách làm này giúp hồ sơ rủi ro minh bạch, nhất quán và có thể giải trình.
