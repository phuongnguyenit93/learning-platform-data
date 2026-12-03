# Corrective control

Trong quản trị rủi ro an toàn thông tin, không phải sự cố nào cũng có thể được ngăn chặn hoàn toàn. Một tài khoản có thể bị chiếm quyền, dữ liệu có thể bị cấu hình chia sẻ sai, bản cập nhật có thể làm gián đoạn dịch vụ hoặc một điểm yếu có thể bị khai thác trước khi tổ chức kịp xử lý. Khi sự kiện đã xảy ra, tổ chức cần hành động để sửa sai, giới hạn hậu quả, khôi phục hoạt động và xử lý nguyên nhân để giảm khả năng tái diễn.

**Corrective control (kiểm soát khắc phục)** là biện pháp kiểm soát được thiết kế để sửa chữa trạng thái không phù hợp sau khi phát hiện sai lệch hoặc sự cố, khôi phục điều kiện an toàn cần thiết và hỗ trợ loại bỏ hoặc giảm nguyên nhân khiến sự kiện có thể tái diễn. Kiểm soát khắc phục có thể bao gồm hành động kỹ thuật, quy trình, trách nhiệm con người và cơ chế xác minh hiệu lực.

Trong module quản trị rủi ro an toàn thông tin, corrective control cần được liên kết với kịch bản rủi ro, chủ sở hữu, bằng chứng, quyết định xử lý và rủi ro còn lại. Một hành động chỉ được xem là hoàn tất khi tổ chức có bằng chứng cho thấy vấn đề đã được xử lý trong phạm vi xác định và biện pháp khắc phục hoạt động như dự kiến.

## 1. Corrective control là gì?

Corrective control là kiểm soát phản ứng sau khi một sai lệch, điểm yếu hoặc sự kiện không mong muốn đã được phát hiện. Mục tiêu của kiểm soát là đưa hệ thống, dữ liệu, quy trình hoặc hoạt động trở lại trạng thái được chấp nhận, hạn chế hậu quả đang tiếp diễn và giảm nguy cơ lặp lại.

Ví dụ trong an toàn thông tin:

- Khi phát hiện tài khoản quản trị bị chiếm quyền, tổ chức thu hồi phiên đăng nhập, khóa tài khoản, đặt lại thông tin xác thực và rà soát các thay đổi trái phép.
- Khi phát hiện kho dữ liệu bị chia sẻ công khai do cấu hình sai, tổ chức đóng quyền truy cập, xác minh phạm vi dữ liệu đã bị truy cập, sửa cấu hình và kiểm tra các kho lưu trữ tương tự.
- Khi phát hiện lỗ hổng nghiêm trọng bị bỏ sót, tổ chức triển khai bản vá hoặc biện pháp giảm thiểu, kiểm thử lại và điều chỉnh quy trình quản lý lỗ hổng.
- Khi bản sao lưu không thể khôi phục, tổ chức sửa lỗi quy trình sao lưu, bổ sung kiểm tra tính toàn vẹn và diễn tập khôi phục định kỳ.

Một corrective control có thể gồm nhiều hoạt động liên tiếp. Chẳng hạn, khóa tài khoản giúp chặn hành vi đang diễn ra; điều tra nhật ký xác định phạm vi; đặt lại thông tin xác thực loại bỏ quyền truy cập bị xâm phạm; sửa quy trình cấp quyền giảm khả năng tái diễn; kiểm thử xác nhận vấn đề đã được xử lý.

Không nên đồng nhất corrective control với một thao tác sửa lỗi đơn lẻ. Việc khởi động lại máy chủ có thể làm dịch vụ hoạt động trở lại nhưng không xử lý nguyên nhân gây quá tải hoặc lỗi cấu hình. Việc đóng một ticket cũng không chứng minh rủi ro đã giảm nếu chưa xác minh kết quả.

## 2. Mục tiêu của kiểm soát khắc phục

Corrective control thường phục vụ nhiều mục tiêu cùng lúc:

1. **Ngăn hậu quả tiếp tục mở rộng:** dừng truy cập trái phép, cô lập thành phần bị ảnh hưởng hoặc thu hồi quyền đang bị lạm dụng.
2. **Sửa trạng thái không phù hợp:** khôi phục cấu hình đúng, sửa dữ liệu sai, thay thông tin xác thực hoặc loại bỏ thành phần độc hại.
3. **Khôi phục hoạt động:** đưa dịch vụ và quy trình trở lại mức vận hành đã được phê duyệt.
4. **Xử lý nguyên nhân:** xác định yếu tố gốc trong thiết kế, cấu hình, quy trình, năng lực hoặc quản trị đã góp phần tạo ra sự cố.
5. **Giảm khả năng tái diễn:** bổ sung hoặc cải thiện kiểm soát, đào tạo, giám sát, phân quyền và quy trình thay đổi.
6. **Bảo toàn bằng chứng và khả năng giải trình:** ghi nhận sự kiện, quyết định, hành động, người chịu trách nhiệm và kết quả xác minh.
7. **Cập nhật hồ sơ rủi ro:** đánh giá lại likelihood, impact, residual risk và nhu cầu xử lý tiếp theo.

Thứ tự ưu tiên phụ thuộc tình huống. Khi sự cố đang diễn ra, tổ chức có thể cần cô lập hoặc khóa quyền trước khi hoàn tất phân tích nguyên nhân. Sau khi kiểm soát tình hình, cần tiếp tục điều tra và xử lý nguyên nhân để tránh chỉ giải quyết triệu chứng.

## 3. Phân biệt corrective control với các loại kiểm soát khác

Các loại kiểm soát có thể phối hợp trong cùng một quy trình, nhưng mục tiêu và thời điểm tác động khác nhau.

| Loại kiểm soát | Mục tiêu chính | Ví dụ |
|---|---|---|
| Preventive control (phòng ngừa) | Ngăn sự kiện xảy ra hoặc làm giảm cơ hội sự kiện khởi phát | MFA, quyền tối thiểu, vá lỗi, phê duyệt thay đổi |
| Detective control (phát hiện) | Nhận biết sự kiện, sai lệch hoặc dấu hiệu bất thường | SIEM, EDR, rà soát nhật ký, cảnh báo cấu hình công khai |
| Corrective control (khắc phục) | Sửa sai lệch, loại bỏ nguyên nhân hoặc giảm khả năng tái diễn sau khi phát hiện | Sửa cấu hình, thu hồi quyền, vá lỗi, thay đổi quy trình cấp quyền |
| Recovery control (phục hồi) | Khôi phục dữ liệu, dịch vụ hoặc hoạt động về trạng thái cần thiết | Khôi phục bản sao lưu, chuyển sang DR site, tái tạo máy chủ |
| Compensating control (kiểm soát bù) | Đáp ứng một phần mục tiêu kiểm soát khi biện pháp ưu tiên chưa thể áp dụng | Giới hạn mạng quản trị khi chưa thể triển khai MFA cho một thiết bị cũ |

Một biện pháp có thể đóng nhiều vai trò tùy mục tiêu và ngữ cảnh. Ví dụ, khôi phục bản sao lưu là recovery control; nếu quy trình khôi phục bao gồm xác minh dữ liệu sạch, loại bỏ nguyên nhân mã độc và kiểm thử lại cấu hình, một số bước cũng hỗ trợ mục tiêu corrective. Cần ghi rõ chức năng của từng hoạt động thay vì gán nhãn chung cho cả quy trình.

### 3.1. Correction, corrective action và corrective control

Ba thuật ngữ này có liên hệ nhưng không hoàn toàn giống nhau:

- **Correction (sửa chữa tức thời):** xử lý một sai lệch cụ thể đã phát hiện. Ví dụ sửa ngay quyền chia sẻ của một thư mục bị cấu hình sai.
- **Corrective action (hành động khắc phục):** xử lý nguyên nhân của sai lệch để ngăn vấn đề tương tự tái diễn. Ví dụ thay đổi quy trình triển khai cấu hình, bổ sung kiểm tra tự động và rà soát các thư mục cùng mẫu.
- **Corrective control:** cơ chế kiểm soát được thiết kế, phân công và vận hành để thực hiện hoặc bảo đảm các hoạt động khắc phục. Ví dụ quy trình quản lý sự cố và hành động khắc phục có phê duyệt, thời hạn, kiểm tra độc lập và bằng chứng đóng.

Trong thực tế, một quy trình corrective control có thể bao gồm cả correction và corrective action. Tuy nhiên, chỉ sửa lỗi trước mắt chưa đủ để kết luận nguyên nhân đã được xử lý.

## 4. Vị trí của corrective control trong chu trình quản trị rủi ro

Corrective control thường được kích hoạt bởi sự cố, phát hiện kiểm toán, cảnh báo, kết quả kiểm thử, khiếu nại hoặc một sai lệch trong hoạt động. Kết quả của nó quay trở lại chu trình quản trị rủi ro thông qua cập nhật hồ sơ, đánh giá hiệu lực và xem xét rủi ro còn lại.

```text
Sự kiện / sai lệch / phát hiện
              ↓
       Phát hiện và xác nhận
              ↓
  Kiểm soát tức thời và giới hạn hậu quả
              ↓
   Điều tra nguyên nhân và phạm vi
              ↓
      Correction và corrective action
              ↓
   Kiểm thử, xác minh hiệu lực
              ↓
 Cập nhật risk register và residual risk
              ↓
 Theo dõi tái diễn và cải tiến kiểm soát
```

Quy trình có thể lặp lại nếu biện pháp chưa đạt mục tiêu hoặc xuất hiện bằng chứng mới. Ví dụ, sau khi sửa một máy chủ, tổ chức có thể phát hiện cùng lỗi cấu hình trên nhiều máy chủ khác. Khi đó, phạm vi khắc phục cần mở rộng và đánh giá rủi ro phải được cập nhật.

## 5. Khi nào cần kích hoạt corrective control?

Tổ chức nên xác định các điều kiện kích hoạt rõ ràng, bao gồm cả sự kiện thực tế và dấu hiệu cho thấy kiểm soát hiện có không hoạt động như mong đợi.

| Nguồn kích hoạt | Ví dụ | Hành động khắc phục có thể cần |
|---|---|---|
| Sự cố an toàn thông tin | Tài khoản bị chiếm quyền, mã độc, rò rỉ dữ liệu | Cô lập, thu hồi quyền, loại bỏ mã độc, sửa điểm yếu và xác minh phạm vi |
| Sai lệch cấu hình | Kho lưu trữ công khai, cổng quản trị mở ngoài phạm vi | Đóng truy cập, sửa cấu hình, kiểm tra các tài sản tương tự |
| Phát hiện kiểm toán | Quyền truy cập không được rà soát, log không được bảo vệ | Xử lý tồn tại, xác định nguyên nhân quy trình và kiểm tra lại |
| Kiểm thử kiểm soát thất bại | Bản sao lưu không khôi phục được, cảnh báo không phát tín hiệu | Sửa thiết kế, cấu hình hoặc vận hành; kiểm thử lại |
| Vi phạm chính sách hoặc quy trình | Thay đổi sản xuất không được phê duyệt | Khôi phục cấu hình, điều tra nguyên nhân, sửa quy trình thay đổi |
| Sự cố nhà cung cấp | Dịch vụ bên thứ ba xử lý dữ liệu sai hoặc ngừng hoạt động | Kích hoạt điều khoản xử lý sự cố, khôi phục dịch vụ, yêu cầu kế hoạch khắc phục |
| Chỉ số vượt ngưỡng | Ngoại lệ quyền truy cập quá hạn, lỗ hổng tồn tại quá thời hạn | Ưu tiên xử lý, chuyển cấp và xác minh trạng thái sau khắc phục |
| Near miss hoặc lỗi lặp lại | Cấu hình sai được phát hiện trước khi dữ liệu bị lộ | Sửa điều kiện tạo lỗi và kiểm tra khả năng lặp lại ở phạm vi rộng hơn |

Không cần đợi tổn thất xảy ra mới có thể thực hiện hành động khắc phục. Một near miss, phát hiện kiểm thử hoặc lỗi lặp lại có thể cho thấy kiểm soát nền tảng không hiệu quả và cần được sửa trước khi gây sự cố nghiêm trọng.

## 6. Các thành phần của một corrective control hiệu quả

Một corrective control cần có mục tiêu, phạm vi, người chịu trách nhiệm, điều kiện kích hoạt, bước thực hiện và cách xác minh. Các thành phần thường gặp gồm:

| Thành phần | Câu hỏi cần làm rõ |
|---|---|
| Mục tiêu | Sai lệch hoặc nguyên nhân nào cần được xử lý? Trạng thái đạt yêu cầu là gì? |
| Phạm vi | Hệ thống, dữ liệu, đơn vị, nhà cung cấp và người dùng nào bị ảnh hưởng? |
| Điều kiện kích hoạt | Sự kiện, cảnh báo hoặc phát hiện nào bắt đầu quy trình? |
| Mức ưu tiên | Mức độ nghiêm trọng và thời hạn xử lý được xác định ra sao? |
| Hành động tức thời | Cần dừng, cô lập, khóa, thu hồi hoặc sửa điều gì để hạn chế hậu quả? |
| Phân tích nguyên nhân | Yếu tố kỹ thuật, con người, quy trình hay quản trị nào góp phần gây ra vấn đề? |
| Hành động khắc phục | Cần thay đổi kiểm soát, cấu hình, quy trình, năng lực hoặc hợp đồng nào? |
| Chủ sở hữu | Ai thực hiện, ai phê duyệt, ai kiểm tra độc lập và ai nhận báo cáo? |
| Thời hạn và phụ thuộc | Khi nào phải hoàn thành? Có cần cửa sổ thay đổi, nhà cung cấp hoặc nguồn lực đặc biệt không? |
| Xác minh hiệu lực | Bằng chứng nào chứng minh hành động đạt mục tiêu và giảm khả năng tái diễn? |
| Đóng và theo dõi | Ai cho phép đóng? Cần theo dõi trong bao lâu và điều kiện nào mở lại? |

Nếu thiếu một trong các thành phần quan trọng, hành động dễ bị bỏ dở hoặc đóng khi chưa giải quyết được vấn đề. Ví dụ, một ticket “đã vá lỗi” không cho biết hệ thống nào đã được vá, phiên bản nào, có ngoại lệ nào, ai kiểm thử và liệu dịch vụ có còn bị ảnh hưởng.

## 7. Phân tích nguyên nhân và chọn hành động khắc phục

Mục tiêu của phân tích nguyên nhân là hiểu điều kiện đã làm sai lệch xảy ra và vì sao các kiểm soát hiện có không ngăn hoặc phát hiện kịp thời. Phân tích cần dựa trên bằng chứng và tránh quy kết cá nhân khi chưa xem xét quy trình, công cụ, thiết kế và điều kiện làm việc.

### 7.1. Phân biệt triệu chứng, nguyên nhân trực tiếp và nguyên nhân hệ thống

Ví dụ, một kho lưu trữ bị công khai:

- **Triệu chứng:** người không có quyền có thể truy cập tệp.
- **Nguyên nhân trực tiếp:** quyền chia sẻ được đặt thành công khai.
- **Nguyên nhân góp phần:** người triển khai chọn nhầm phạm vi chia sẻ; giao diện không cảnh báo rõ.
- **Nguyên nhân hệ thống:** quy trình thay đổi không có rà soát độc lập; kiểm tra cấu hình tự động chưa bao phủ kho lưu trữ; chủ sở hữu dữ liệu chưa được xác định.

Nếu chỉ đóng quyền chia sẻ, tổ chức đã sửa sai lệch trước mắt. Nếu không xử lý nguyên nhân hệ thống, lỗi tương tự có thể xuất hiện ở thư mục hoặc dự án khác.

### 7.2. Kỹ thuật phân tích nguyên nhân

Tổ chức có thể sử dụng các kỹ thuật sau tùy mức độ phức tạp:

- **5 Whys:** hỏi “vì sao?” nhiều lần để lần theo chuỗi nguyên nhân; cần xác minh từng câu trả lời bằng dữ liệu, tránh dừng ở suy đoán.
- **Fishbone/Ishikawa:** nhóm nguyên nhân theo con người, quy trình, công nghệ, môi trường, đo lường và quản trị.
- **Timeline analysis:** dựng dòng thời gian từ thay đổi, dấu hiệu đầu tiên, phát hiện, phản ứng và khôi phục để tìm khoảng trống kiểm soát.
- **Fault tree hoặc causal tree:** phân tích tổ hợp điều kiện có thể dẫn đến sự kiện hoặc hậu quả.
- **So sánh với thay đổi trước đó:** kiểm tra bản phát hành, cấu hình, quyền, nhà cung cấp và quy trình vừa thay đổi.

Không nên xem một kỹ thuật là câu trả lời duy nhất. Sự cố phức tạp có thể có nhiều nguyên nhân tương tác. Phân tích cần xem xét cả nguyên nhân khởi phát, điều kiện góp phần, kiểm soát thất bại và yếu tố làm hậu quả lan rộng.

### 7.3. Chọn hành động theo nguyên nhân

Hành động khắc phục phải liên kết trực tiếp với nguyên nhân đã xác minh. Nếu nguyên nhân là quyền quá rộng, có thể áp dụng quyền tối thiểu và rà soát quyền. Nếu nguyên nhân là thiếu kiểm tra cấu hình, có thể bổ sung policy-as-code, kiểm tra trước triển khai và cảnh báo sau triển khai. Nếu nguyên nhân là thiếu năng lực ứng phó, cần đào tạo, diễn tập và phân công người dự phòng.

Tránh các hành động chung chung như “nâng cao nhận thức”, “tăng cường giám sát” hoặc “rà soát lại quy trình” nếu không nêu rõ đối tượng, nội dung, chủ sở hữu, thời hạn và bằng chứng hoàn thành.

## 8. Quy trình thực hiện corrective control

### Bước 1: Xác nhận phát hiện và bảo toàn bằng chứng

Xác định phát hiện là sự cố, sai lệch, near miss hay điểm yếu trong kiểm soát. Ghi nhận thời điểm, nguồn phát hiện, tài sản, hệ thống, người liên quan và dữ liệu ban đầu. Bảo toàn log, ảnh chụp cấu hình, ticket, bản ghi thay đổi và các bằng chứng cần thiết theo quy trình.

### Bước 2: Đánh giá mức độ và kích hoạt phản ứng

Đánh giá phạm vi, mức impact, mức độ khẩn cấp, nghĩa vụ báo cáo và nguy cơ hậu quả tiếp tục mở rộng. Kích hoạt quy trình sự cố hoặc quản lý sai lệch phù hợp. Chỉ định người điều phối và các nhóm cần tham gia.

### Bước 3: Giới hạn hậu quả tức thời

Thực hiện biện pháp phù hợp như cô lập máy, khóa tài khoản, thu hồi token, đóng cổng truy cập, ngắt chia sẻ, tạm dừng thay đổi hoặc chuyển dịch vụ sang phương án dự phòng. Cần cân nhắc ảnh hưởng đến hoạt động và bảo toàn bằng chứng trước khi thực hiện thao tác có thể làm mất dữ liệu điều tra.

### Bước 4: Xác định phạm vi và nguyên nhân

Kiểm tra hệ thống, dữ liệu, tài khoản, nhà cung cấp và quy trình liên quan. Dựng timeline, xác định nguyên nhân trực tiếp và nguyên nhân hệ thống. Phân biệt dữ kiện đã xác minh với giả định còn cần kiểm tra.

### Bước 5: Thực hiện correction

Sửa trạng thái sai lệch cụ thể để đưa tài sản hoặc quy trình về trạng thái được chấp nhận. Ví dụ, sửa quyền truy cập, đặt lại thông tin xác thực, khôi phục dữ liệu đúng hoặc triển khai bản vá khẩn cấp.

### Bước 6: Xây dựng corrective action

Chọn hành động xử lý nguyên nhân và giảm khả năng tái diễn. Xác định hành động kỹ thuật, quy trình, đào tạo, giám sát, hợp đồng hoặc quản trị cần thay đổi. Mỗi hành động cần chủ sở hữu, thời hạn, nguồn lực, tiêu chí hoàn thành và phụ thuộc.

### Bước 7: Phê duyệt và triển khai có kiểm soát

Đánh giá tác động thay đổi, rủi ro phát sinh và kế hoạch quay lui nếu cần. Phê duyệt theo thẩm quyền, thực hiện trong cửa sổ phù hợp và lưu bằng chứng triển khai. Với thay đổi khẩn cấp, cần áp dụng quy trình khẩn cấp và rà soát hậu kiểm.

### Bước 8: Kiểm thử và xác minh hiệu lực

Kiểm tra trạng thái sau khắc phục, thử lại kịch bản hoặc điểm kiểm soát đã thất bại, rà soát các tài sản tương tự và xác nhận hoạt động không bị ảnh hưởng ngoài dự kiến. Nếu hành động không đạt tiêu chí, mở lại và điều chỉnh.

### Bước 9: Cập nhật rủi ro và đóng hành động

Đánh giá lại likelihood, impact và residual risk. Cập nhật Risk Register, hồ sơ sự cố, phát hiện kiểm toán và kế hoạch xử lý. Chỉ đóng khi có bằng chứng, phê duyệt phù hợp và các hành động còn lại được quản lý rõ ràng.

### Bước 10: Theo dõi tái diễn và rút kinh nghiệm

Theo dõi chỉ số, cảnh báo, sự cố tương tự và kết quả kiểm tra trong khoảng thời gian phù hợp. Chia sẻ bài học cho các đơn vị liên quan và cập nhật hướng dẫn, tiêu chuẩn hoặc đào tạo nếu cần.

## 9. Ví dụ thực hành: khắc phục sự cố chiếm quyền tài khoản quản trị

Một tổ chức phát hiện tài khoản quản trị của hệ thống quản lý tài liệu có đăng nhập bất thường từ địa chỉ mạng chưa được phép. Nhật ký cho thấy tài khoản đã tạo một liên kết chia sẻ mới và truy cập một số thư mục chứa hồ sơ khách hàng. Tổ chức cần kích hoạt corrective control.

### 9.1. Phản ứng tức thời

Nhóm ứng phó xác nhận cảnh báo, bảo toàn nhật ký, thu hồi phiên đăng nhập, khóa tài khoản bị nghi ngờ, thu hồi token và tạm dừng liên kết chia sẻ mới. Nhóm xác minh có tài khoản quản trị khác bị ảnh hưởng hay không và thông báo cho chủ sở hữu dữ liệu, pháp chế/tuân thủ và lãnh đạo theo quy trình.

Các hành động này giúp giới hạn sự kiện đang diễn ra. Chúng chưa chứng minh nguyên nhân đã được xử lý hoặc mọi dữ liệu đã an toàn.

### 9.2. Điều tra và nguyên nhân

Qua rà soát, tổ chức xác định tài khoản sử dụng mật khẩu đã bị lộ từ một dịch vụ khác; tài khoản chưa bật MFA do nằm trong danh sách ngoại lệ cũ. Quy trình rà soát ngoại lệ không có ngày hết hạn bắt buộc, còn cảnh báo đăng nhập bất thường không được chuyển đến nhóm trực ngoài giờ.

Nguyên nhân trực tiếp là thông tin xác thực bị sử dụng trái phép. Các nguyên nhân hệ thống gồm ngoại lệ MFA không được quản lý thời hạn, thiếu giám sát liên tục và quyền quản trị rộng hơn nhu cầu công việc.

### 9.3. Gói hành động khắc phục

| Hành động | Loại hành động | Chủ sở hữu ví dụ | Bằng chứng hoàn thành |
|---|---|---|---|
| Đặt lại thông tin xác thực, thu hồi token và xác minh thiết bị | Correction/containment | Nhóm IAM/SOC | Nhật ký thu hồi, xác nhận đăng nhập sạch |
| Rà soát toàn bộ tài khoản quản trị và ngoại lệ MFA | Corrective action | Chủ sở hữu IAM | Danh sách tài khoản, trạng thái MFA, hồ sơ ngoại lệ |
| Bật MFA chống phishing cho tài khoản quản trị | Corrective action | Nhóm IAM | Báo cáo cấu hình, kiểm thử xác thực |
| Giảm quyền theo vai trò và tách tài khoản quản trị | Corrective action | Chủ sở hữu hệ thống | Ma trận quyền, kết quả rà soát và kiểm thử |
| Thiết lập thời hạn, người phê duyệt và biện pháp bù trừ cho ngoại lệ | Corrective action | Quản trị rủi ro/IAM | Quy trình cập nhật, danh sách ngoại lệ có hạn |
| Mở rộng cảnh báo và lịch trực xử lý đăng nhập bất thường | Corrective action | SOC | Quy tắc cảnh báo, kết quả diễn tập, hồ sơ trực |
| Rà soát các liên kết chia sẻ và xác minh phạm vi dữ liệu | Điều tra/khắc phục | Chủ sở hữu dữ liệu | Báo cáo truy cập, danh sách liên kết đã thu hồi |

### 9.4. Xác minh và đánh giá lại

Sau triển khai, tổ chức kiểm thử MFA, thử quy trình thu hồi token, xác nhận tài khoản không còn quyền thừa, kiểm tra cảnh báo ngoài giờ và rà soát các liên kết chia sẻ. Nếu các kiểm soát đã hoạt động và không còn ngoại lệ trọng yếu, likelihood của kịch bản tái diễn có thể giảm. Impact chỉ giảm nếu các thay đổi thực sự giới hạn phạm vi dữ liệu mà tài khoản có thể truy cập hoặc rút ngắn thời gian sự kiện tồn tại.

Tổ chức cần đánh giá residual risk theo cùng kịch bản và thang điểm đã sử dụng trước đó. Nếu còn tài khoản dịch vụ hoặc nhà cung cấp có quyền tương đương chưa được rà soát, không nên đóng toàn bộ hành động chỉ vì tài khoản ban đầu đã được xử lý.

## 10. Thiết kế corrective control theo loại vấn đề

Corrective control cần phù hợp với nguyên nhân và loại tài sản. Một số mẫu kiểm soát thường gặp:

| Vấn đề | Corrective control có thể áp dụng | Cách xác minh |
|---|---|---|
| Quyền truy cập sai | Thu hồi quyền, sửa role, rà soát nhóm quyền tương tự, cập nhật quy trình cấp quyền | So sánh quyền trước/sau, kiểm thử truy cập và log phê duyệt |
| Lỗ hổng chưa được xử lý | Vá lỗi, áp dụng biện pháp giảm thiểu, kiểm tra tài sản cùng phiên bản, sửa SLA xử lý lỗ hổng | Quét lại, kiểm thử khai thác an toàn, báo cáo ngoại lệ |
| Cấu hình không an toàn | Sửa cấu hình, áp dụng baseline, tự động kiểm tra drift và chặn cấu hình sai | Kết quả policy scan, kiểm thử triển khai, báo cáo drift |
| Mã độc hoặc thiết bị bị xâm nhập | Cô lập, làm sạch hoặc tái tạo thiết bị, thay thông tin xác thực, kiểm tra điểm xâm nhập | EDR, kiểm tra tính toàn vẹn, log và kiểm thử phục hồi |
| Dữ liệu sai lệch | Khôi phục nguồn đúng, đối soát, sửa dữ liệu và tăng kiểm tra toàn vẹn | Báo cáo đối soát, checksum, phê duyệt dữ liệu |
| Sao lưu không khôi phục được | Sửa lịch/chính sách sao lưu, kiểm tra tính toàn vẹn, bổ sung bản sao độc lập và diễn tập | Biên bản restore test, log sao lưu, kết quả đối chiếu |
| Sự cố nhà cung cấp | Kích hoạt quy trình khắc phục hợp đồng, yêu cầu phân tích nguyên nhân, bổ sung giám sát hoặc phương án thay thế | Báo cáo nhà cung cấp, SLA, kết quả kiểm tra độc lập |
| Lỗi lặp lại trong thay đổi | Bổ sung rà soát, kiểm thử tự động, phê duyệt và rollback | Hồ sơ thay đổi, kết quả kiểm thử, tỷ lệ rollback |

Một corrective control có thể không giải quyết triệt để mọi nguyên nhân. Ví dụ, thay mật khẩu sau khi tài khoản bị chiếm quyền là cần thiết nhưng không đủ nếu tài khoản vẫn có quyền quá rộng và thiếu MFA. Phải xem xét chuỗi nguyên nhân và nhiều lớp kiểm soát liên quan.

## 11. Kiểm thử hiệu lực corrective control

Kiểm thử cần chứng minh kiểm soát đã được thiết kế, triển khai và vận hành đúng. Tổ chức nên xác định tiêu chí thành công trước khi thực hiện.

### 11.1. Các lớp kiểm thử

- **Kiểm tra hoàn thành:** hành động đã được thực hiện trên toàn bộ phạm vi chưa? Ví dụ tất cả tài khoản quản trị thuộc phạm vi đã được bật MFA.
- **Kiểm tra chức năng:** kiểm soát có thực hiện đúng chức năng không? Ví dụ tài khoản không có quyền không thể truy cập thư mục đã được bảo vệ.
- **Kiểm tra hiệu lực nguyên nhân:** điều kiện đã gây ra vấn đề có còn tồn tại ở nơi khác không? Ví dụ các kho lưu trữ cùng mẫu cấu hình đã được rà soát.
- **Kiểm tra tái diễn:** sau một khoảng thời gian, vấn đề có xuất hiện lại không? Ví dụ cấu hình công khai có bị tái tạo bởi pipeline hoặc người vận hành khác không.
- **Kiểm tra tác động phụ:** hành động khắc phục có làm gián đoạn dịch vụ, ảnh hưởng người dùng hoặc tạo điểm yếu mới không?

### 11.2. Tiêu chí đóng hành động

Một hành động có thể được xem xét đóng khi:

1. Phạm vi và nguyên nhân đã được xác định ở mức đủ để hành động.
2. Correction cần thiết đã hoàn thành và trạng thái an toàn được xác nhận.
3. Corrective action đã triển khai hoặc phần chưa hoàn thành có quyết định quản lý riêng, chủ sở hữu và thời hạn.
4. Bằng chứng triển khai và kiểm thử đã được lưu.
5. Hiệu lực kiểm soát được xác minh bởi người có thẩm quyền phù hợp.
6. Residual risk đã được đánh giá lại và có quyết định xử lý/chấp nhận phù hợp.
7. Các nghĩa vụ thông báo, lưu giữ bằng chứng và báo cáo đã được xem xét.

Không nên dùng việc đóng ticket làm tiêu chí duy nhất. Nếu hành động dài hạn chưa hoàn thành, tổ chức có thể đóng sự cố vận hành nhưng vẫn phải giữ corrective action mở trong kế hoạch cải thiện.

## 12. Chỉ số theo dõi corrective control

Chỉ số giúp biết quy trình khắc phục có kịp thời và hiệu quả không. Nên kết hợp chỉ số tốc độ, chất lượng và khả năng ngăn tái diễn.

| Chỉ số | Ý nghĩa | Cách diễn giải |
|---|---|---|
| Mean Time to Contain (MTTC) | Thời gian trung bình từ khi xác nhận sự cố đến khi giới hạn được hoạt động gây hại | Thời gian giảm có thể cho thấy phản ứng nhanh hơn, nhưng cần xét mức độ sự cố |
| Mean Time to Remediate (MTTR) | Thời gian trung bình để khắc phục theo định nghĩa tổ chức | Cần phân biệt thời gian sửa tức thời với thời gian xử lý nguyên nhân lâu dài |
| Tỷ lệ hành động đúng hạn | Tỷ lệ hành động hoàn thành trước hạn đã cam kết | Cần phân tích nguyên nhân trễ và mức độ trọng yếu, không chỉ chạy theo tỷ lệ |
| Tỷ lệ hành động phải mở lại | Phần hành động bị mở lại do chưa đạt mục tiêu hoặc tái diễn | Tỷ lệ cao có thể chỉ ra tiêu chí đóng hoặc xác minh chưa tốt |
| Tỷ lệ sự cố tái diễn | Mức lặp lại của cùng loại sự kiện hoặc nguyên nhân trong phạm vi/thời gian xác định | Cần chuẩn hóa phân loại và mẫu số trước khi so sánh |
| Tỷ lệ kiểm thử đạt | Phần kiểm soát khắc phục vượt qua tiêu chí kiểm thử | Cần bảo đảm kiểm thử bao phủ đúng phạm vi và kịch bản |
| Số ngoại lệ quá hạn | Số trường hợp chưa hoàn thành hoặc chưa được xử lý theo quyết định | Cần gắn với mức rủi ro và chủ sở hữu |

Không nên tối ưu một chỉ số riêng lẻ. Giảm MTTR nhưng tăng tỷ lệ tái diễn có thể cho thấy tổ chức sửa nhanh triệu chứng nhưng chưa xử lý nguyên nhân. Tỷ lệ đóng hành động cao cũng không có ý nghĩa nếu tiêu chí đóng quá dễ hoặc thiếu kiểm thử độc lập.

## 13. Vai trò và trách nhiệm

Corrective control cần phân định trách nhiệm rõ để hành động không bị bỏ trống hoặc tự xác nhận thiếu độc lập.

| Vai trò | Trách nhiệm điển hình |
|---|---|
| Incident manager/đầu mối sự cố | Điều phối phản ứng, ưu tiên, liên lạc và theo dõi hành động trong sự cố |
| Chủ sở hữu hệ thống/dịch vụ | Xác nhận phạm vi, phê duyệt thay đổi theo thẩm quyền và chịu trách nhiệm khắc phục tài sản |
| Bộ phận an toàn thông tin/SOC | Điều tra kỹ thuật, cô lập, phân tích bằng chứng và xác minh kiểm soát an toàn thông tin |
| Quản trị rủi ro | Liên kết hành động với risk register, appetite, residual risk và cơ chế chuyển cấp |
| Chủ sở hữu quy trình | Phân tích nguyên nhân quy trình và cập nhật hướng dẫn, trách nhiệm, điểm kiểm soát |
| Pháp chế/tuân thủ/quyền riêng tư | Tư vấn nghĩa vụ thông báo, lưu giữ bằng chứng, hợp đồng và yêu cầu pháp lý |
| Nhà cung cấp | Thực hiện nghĩa vụ xử lý sự cố và khắc phục theo hợp đồng, cung cấp bằng chứng phù hợp |
| Kiểm toán/đảm bảo độc lập | Đánh giá độc lập thiết kế, triển khai và hiệu lực khi thuộc phạm vi chức năng |
| Cấp quản lý có thẩm quyền | Phê duyệt nguồn lực, chấp nhận ngoại lệ và quyết định residual risk theo phân quyền |

Người thực hiện hành động không nhất thiết là người có quyền xác nhận cuối cùng. Với rủi ro trọng yếu, nên có bước rà soát độc lập để tránh tự xác nhận rằng biện pháp do mình triển khai đã hiệu quả.

## 14. Hồ sơ và bằng chứng cần lưu

Hồ sơ corrective control phải cho phép truy vết từ phát hiện đến hành động và kết quả. Một bộ hồ sơ có thể gồm:

1. Mã sự cố/phát hiện, nguồn phát hiện, thời điểm và phạm vi ban đầu.
2. Bằng chứng kỹ thuật hoặc quy trình được bảo toàn.
3. Đánh giá impact, mức độ khẩn cấp và nghĩa vụ báo cáo.
4. Timeline sự kiện, hành động tức thời và quyết định điều phối.
5. Phân tích nguyên nhân trực tiếp, nguyên nhân góp phần và nguyên nhân hệ thống.
6. Danh sách correction và corrective action, chủ sở hữu, hạn xử lý, trạng thái và phụ thuộc.
7. Phê duyệt thay đổi, hồ sơ triển khai và kế hoạch quay lui nếu cần.
8. Kết quả kiểm thử, xác minh hiệu lực và bằng chứng rà soát phạm vi tương tự.
9. Đánh giá residual risk, quyết định chấp nhận hoặc kế hoạch xử lý tiếp.
10. Bài học kinh nghiệm, cập nhật quy trình và bằng chứng truyền đạt.

Thông tin cần được lưu theo quy định phân loại, bảo mật và thời hạn lưu giữ của tổ chức. Log và bằng chứng điều tra có thể chứa dữ liệu nhạy cảm; chỉ cấp quyền cho người có nhiệm vụ và ghi nhận việc truy cập. Khi chia sẻ hồ sơ với nhà cung cấp hoặc bên ngoài, cần áp dụng yêu cầu hợp đồng và quy định bảo vệ dữ liệu.

## 15. Liên kết corrective control với quản lý rủi ro và tuân thủ

Corrective control là một phần của hoạt động xử lý rủi ro và cải tiến hệ thống quản lý an toàn thông tin. Kết quả cần được phản ánh trong các hồ sơ liên quan:

- **Risk Register:** cập nhật kịch bản, likelihood, impact, residual risk, chủ sở hữu và quyết định xử lý.
- **Incident Register:** ghi nhận sự cố, thời gian, phạm vi, phản ứng, hậu quả và trạng thái điều tra.
- **Audit/Nonconformity Register:** theo dõi phát hiện, nguyên nhân, hành động khắc phục và xác minh hiệu lực.
- **Change Management:** quản lý thay đổi cấu hình, bản vá, quyền, kiến trúc và quy trình được tạo ra từ hành động khắc phục.
- **Supplier Register:** theo dõi hành động của nhà cung cấp, SLA, bằng chứng và quyền kiểm tra.
- **Policy/Procedure Library:** cập nhật tiêu chuẩn, hướng dẫn và quy trình nếu nguyên nhân liên quan đến thiếu hoặc không rõ quy định.

Trong các hệ thống quản lý như ISO/IEC 27001, yêu cầu về sự không phù hợp và hành động khắc phục nhấn mạnh việc phản ứng với vấn đề, xử lý hậu quả, xác định nguyên nhân, thực hiện hành động cần thiết, xem xét hiệu lực và cập nhật hệ thống quản lý khi phù hợp. Corrective control trong vận hành có thể hỗ trợ những hoạt động này, nhưng tổ chức cần phân biệt yêu cầu của hệ thống quản lý với tên gọi phân loại kiểm soát trong phương pháp nội bộ.

## 16. Những sai lầm thường gặp

- **Chỉ sửa triệu chứng:** khởi động lại máy chủ hoặc đặt lại mật khẩu nhưng không xử lý nguyên nhân khiến sự cố xảy ra.
- **Đóng hành động khi chưa kiểm thử:** ticket được đánh dấu hoàn thành nhưng chưa có bằng chứng về phạm vi và hiệu lực.
- **Quy lỗi cho cá nhân quá sớm:** bỏ qua thiết kế quy trình, công cụ, đào tạo, khối lượng công việc và phân quyền.
- **Hành động không gắn nguyên nhân:** yêu cầu đào tạo chung trong khi nguyên nhân thực tế là cấu hình mặc định không an toàn.
- **Không bảo toàn bằng chứng:** thao tác sửa hoặc khởi động lại làm mất log và dữ liệu cần cho điều tra.
- **Bỏ sót tài sản tương tự:** khắc phục một máy chủ nhưng không kiểm tra các hệ thống cùng mẫu cấu hình hoặc cùng phụ thuộc.
- **Không có chủ sở hữu và hạn xử lý:** hành động được ghi nhận nhưng không có người chịu trách nhiệm hoặc không được theo dõi.
- **Tính kiểm soát chưa triển khai vào residual risk:** kế hoạch tương lai bị ghi nhận nhầm như biện pháp đang có hiệu lực.
- **Chỉ đo tốc độ đóng:** hoàn thành nhanh nhưng vấn đề tái diễn hoặc phát sinh tác động phụ.
- **Không cập nhật hồ sơ rủi ro:** sự cố được xử lý nhưng likelihood, impact, residual risk và quyết định quản trị vẫn giữ dữ liệu cũ.
- **Bỏ qua nhà cung cấp:** tổ chức xử lý phần nội bộ nhưng không theo dõi nguyên nhân và hành động tại dịch vụ bên ngoài có liên quan.

## 17. Bài tập tự kiểm tra

Một tổ chức phát hiện một số máy chủ ứng dụng bị cấu hình cho phép giao thức quản trị không an toàn. Chưa có bằng chứng máy chủ bị xâm nhập, nhưng cấu hình sai tồn tại trên nhiều môi trường do dùng chung một mẫu triển khai. Một cuộc kiểm tra trước đó đã từng ghi nhận vấn đề tương tự và được đóng sau khi sửa thủ công một máy chủ.

Hãy đề xuất corrective control cho tình huống này:

1. Những hành động tức thời nào cần thực hiện để giới hạn rủi ro?
2. Cần điều tra nguyên nhân trực tiếp và nguyên nhân hệ thống nào?
3. Phân biệt correction với corrective action trong trường hợp này.
4. Bằng chứng nào chứng minh hành động đã hoàn tất và có hiệu lực?
5. Cần cập nhật hồ sơ rủi ro và chỉ số nào để theo dõi tái diễn?

**Gợi ý trả lời:**

- Xác định máy chủ và dịch vụ bị ảnh hưởng; giới hạn truy cập quản trị theo mạng được phê duyệt; tắt giao thức không an toàn khi có thể thực hiện an toàn; bảo toàn cấu hình và log; kiểm tra dấu hiệu truy cập bất thường.
- Nguyên nhân trực tiếp có thể là cấu hình mẫu cho phép giao thức không an toàn. Nguyên nhân hệ thống có thể gồm thiếu baseline bắt buộc, pipeline không kiểm tra cấu hình, thiếu rà soát độc lập hoặc hành động trước đây chỉ sửa thủ công một máy chủ.
- Correction là sửa cấu hình trên toàn bộ máy chủ trong phạm vi đã xác định. Corrective action là cập nhật mẫu triển khai, thêm kiểm tra tự động, kiểm soát thay đổi và rà soát các môi trường tương tự để ngăn cấu hình sai được tạo lại.
- Bằng chứng gồm danh sách máy chủ, cấu hình trước/sau, kết quả quét, log triển khai, kiểm thử kết nối quản trị, kết quả pipeline, phê duyệt thay đổi và xác nhận độc lập.
- Cập nhật Risk Register, phát hiện kiểm toán, kế hoạch hành động và chủ sở hữu. Theo dõi tỷ lệ máy chủ tuân thủ baseline, số cấu hình drift, số ngoại lệ quá hạn và số lần phát hiện lặp lại.

Không nên kết luận rằng rủi ro đã được xử lý chỉ vì giao thức đã tắt trên một máy chủ. Phải xác định toàn bộ phạm vi, kiểm tra mẫu triển khai chung và xác minh các môi trường đã được cập nhật.

## 18. Kết nối corrective control với chu trình quản trị rủi ro

Corrective control đưa kết quả của phát hiện và ứng phó trở lại hoạt động quản trị rủi ro. Khi sự cố hoặc sai lệch xảy ra, tổ chức giới hạn hậu quả, sửa trạng thái, xử lý nguyên nhân, kiểm tra hiệu lực và cập nhật residual risk. Bài học từ hành động khắc phục có thể làm thay đổi chính sách, kiến trúc, kiểm soát phòng ngừa, kế hoạch giám sát và năng lực phục hồi.

```text
Nhận diện rủi ro và thiết kế kiểm soát
                  ↓
      Vận hành và giám sát kiểm soát
                  ↓
        Sự cố / sai lệch / phát hiện
                  ↓
      Corrective control được kích hoạt
                  ↓
   Sửa sai lệch và xử lý nguyên nhân
                  ↓
      Kiểm thử và xác minh hiệu lực
                  ↓
 Cập nhật residual risk và hồ sơ bằng chứng
                  ↓
 Cải tiến kiểm soát và theo dõi tái diễn
```

Một corrective control hiệu quả phải chỉ ra được vấn đề nào được xử lý, nguyên nhân nào đã được loại bỏ hoặc giảm, bằng chứng nào chứng minh kết quả và phần rủi ro nào còn lại. Khi kết nối các thông tin đó với Risk Register, sự cố, kiểm toán và quản lý thay đổi, tổ chức có thể biến việc khắc phục thành cải thiện có thể theo dõi và giải trình.
