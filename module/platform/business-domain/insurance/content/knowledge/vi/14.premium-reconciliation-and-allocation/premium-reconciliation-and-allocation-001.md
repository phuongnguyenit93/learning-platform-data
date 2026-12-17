# Phân bổ tiền thu vào phí đến hạn và các khoản phải thu khác

> **Trọng tâm:** Một khoản tiền đã vào tài khoản doanh nghiệp chưa có nghĩa là một kỳ phí cụ thể đã được thanh toán. Phân bổ tiền thu phải trả lời được: tiền của giao dịch nào, dành cho hợp đồng và nghĩa vụ nào, theo chỉ định và quy tắc nào, còn dư bao nhiêu và có thể giải thích hoặc đảo lại bằng cách nào.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Tách giao dịch thu tiền, khoản phải thu và dòng phân bổ thành các đối tượng nghiệp vụ khác nhau.
- Phân biệt bên mua bảo hiểm, người được bảo hiểm, người thụ hưởng và người thực hiện thanh toán khi xác định quyền chỉ định sử dụng tiền.
- Đặc tả thứ tự phân bổ cho một sản phẩm, gồm phí đến hạn, phí bổ trợ, hoàn trả tạm ứng và những khoản phải thu hợp lệ khác.
- Xử lý tiền thiếu, tiền dư, tiền chưa rõ mục đích và khoản thanh toán gộp mà không tự tạo ra quyền hoặc nghĩa vụ ngoài hợp đồng.
- Kiểm tra tính bảo toàn tiền, ngăn phân bổ trùng và truy vết các giao dịch đảo hoặc điều chỉnh.
- Xây dựng ví dụ nghiệm thu chứng minh khoản tiền được phân bổ đúng, đồng thời không suy diễn sai tình trạng hiệu lực bảo hiểm hoặc số tiền bồi thường.

## 1. Bối cảnh và phạm vi

Bài tập trung vào nghiệp vụ thu phí và quản lý công nợ trong chuỗi vận hành bảo hiểm. Không trình bày lại kỹ thuật BA cơ bản; không thay thế điều khoản sản phẩm, quy trình kế toán hoặc ý kiến pháp lý.

**Quy ước học tập:** mọi mã hợp đồng, người tham gia, ngày tháng, số tiền, quy tắc ưu tiên và thời hạn xử lý trong các tình huống dưới đây đều là giả lập. Chúng phục vụ phân tích, không phải chính sách của một doanh nghiệp bảo hiểm có thật. Đơn vị tiền trong ví dụ là VND; các số tiền được biểu diễn bằng số nguyên.

## 2. Phân bổ tiền thu thực chất là quyết định gì?

### 2.1. Ba đối tượng không được gộp

| Đối tượng | Câu hỏi nghiệp vụ | Ví dụ giả lập |
|---|---|---|
| Giao dịch thu tiền | Doanh nghiệp đã ghi nhận nguồn tiền nào, từ đâu, vào khi nào, có được phép sử dụng chưa? | R-01: nhận 10.000.000, người chuyển là Minh, nội dung có mã hợp đồng |
| Khoản phải thu | Ai phải thanh toán khoản gì, theo căn cứ nào, còn thiếu bao nhiêu? | D-01: phí cơ bản kỳ tháng 12, còn phải thu 8.000.000 |
| Dòng phân bổ | Bao nhiêu tiền từ giao dịch thu nào được dùng cho khoản phải thu nào? | A-01: dùng 8.000.000 từ R-01 để thanh toán D-01 |

Một giao dịch thu có thể tài trợ nhiều khoản phải thu. Một khoản phải thu có thể được thanh toán bởi nhiều giao dịch thu, nếu sản phẩm cho phép cộng dồn hoặc thanh toán từng phần. Vì vậy, chỉ lưu một trường “số hợp đồng” trên giao dịch ngân hàng là chưa đủ để thể hiện kết quả sử dụng tiền.

Cũng không được dùng một trường “đã đóng phí” cho tất cả mục đích. Cần biết ít nhất kỳ phí, thành phần phí, số tiền phải thu, phần đã phân bổ hợp lệ và phần còn thiếu.

### 2.2. Những việc có tên gần giống nhưng không đồng nhất

| Công việc | Đầu ra | Không được tự suy ra |
|---|---|---|
| Đối soát thu tiền | Khớp giao dịch kênh thu với chứng từ và tiền nhận | Tiền đã được phân bổ cho đúng kỳ phí |
| Phân bổ tiền thu | Liên kết nguồn tiền với nghĩa vụ thanh toán hoặc số dư chưa sử dụng | Doanh thu bảo hiểm đã được ghi nhận |
| Phân bổ phí vào tài khoản sản phẩm liên kết | Giá trị đưa vào tài khoản theo cơ chế và khoản khấu trừ của sản phẩm | Toàn bộ tiền chuyển khoản là giá trị tài khoản |
| Khấu trừ chi phí trong hợp đồng | Khoản giảm giá trị tài khoản theo điều khoản | Khách hàng đang có một khoản nợ thu tiền mới với cùng số tiền |
| Đánh giá hiệu lực bảo hiểm | Trạng thái theo điều kiện, thời điểm và lịch sử hợp đồng | Mọi sản phẩm bổ trợ đều có hiệu lực chỉ vì đã nhận một phần tiền |
| Giải quyết quyền lợi bảo hiểm | Số tiền đủ điều kiện chi trả sau thẩm định | Phí vừa thu làm tăng ngay hạn mức bồi thường |

Ví dụ, nguồn tiền 10.000.000 được phân bổ 8.000.000 cho phí cơ bản không đồng nghĩa giá trị tài khoản tăng đúng 8.000.000. Cơ chế tài khoản, chi phí và thời điểm ghi nhận của sản phẩm là lớp xử lý tiếp theo.

### 2.3. Phải thu không chỉ có phí định kỳ

Danh mục nghiệp vụ có thể gồm phí cơ bản, phí bổ trợ, phí cho yêu cầu thay đổi hợp đồng, khoản hoàn trả tạm ứng, lãi tạm ứng hoặc khoản thu khác có căn cứ. Không phải sản phẩm nào cũng có tất cả loại khoản này.

Nguồn chính thức cho thấy sự đa dạng đó: điều khoản thanh toán trực tuyến của AIA liệt kê nhiều mục đích, từ phí đầu tiên, tái tục, đóng thêm đến hoàn trả tạm ứng và phí thay đổi hợp đồng. Văn bản cũng phân biệt người dùng dịch vụ thanh toán với bên mua bảo hiểm; người thanh toán thay phải đáp ứng các điều kiện tương ứng. Đây là ví dụ của một dịch vụ cụ thể, không phải quy tắc chung cho mọi doanh nghiệp. [Điều khoản dịch vụ thanh toán trực tuyến AIA](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem/dieu-khoan-su-dung-thanh-toan-truc-tuyen.html).

BA cần yêu cầu căn cứ phát sinh của mỗi khoản phải thu. Không tạo “phí xử lý”, “phí phạt chậm nộp” hoặc lãi chỉ vì hệ thống có khả năng thu tiền.

## 3. Ai có vai trò gì đối với khoản tiền?

| Vai trò | Ý nghĩa trong phân tích phân bổ | Điều không được mặc định |
|---|---|---|
| Bên mua bảo hiểm | Chủ thể giao kết, thực hiện nghĩa vụ và các quyền theo hợp đồng | Luôn là người đứng tên tài khoản chuyển tiền |
| Người được bảo hiểm | Đối tượng được bảo hiểm; có thể liên quan từng phần bảo hiểm trong hợp đồng | Có quyền đổi mục đích sử dụng toàn bộ tiền của hợp đồng |
| Người thụ hưởng | Chủ thể được chỉ định nhận quyền lợi theo hợp đồng và quy định áp dụng | Có quyền ra lệnh hoàn tiền hoặc trả nợ từ mọi khoản thu |
| Người thực hiện thanh toán | Cá nhân hoặc tổ chức thực tế nộp hoặc chuyển tiền | Tự trở thành bên mua, người được bảo hiểm hay người thụ hưởng |
| Bộ phận thu phí | Tiếp nhận, xác minh và phân bổ trong thẩm quyền | Được sửa chỉ định của khách hàng để giảm công nợ quá hạn |
| Bộ phận quản lý hợp đồng | Xác định lịch phí, điều chỉnh và điều kiện sản phẩm | Được sửa lịch sử phân bổ đã hoàn tất mà không có vết điều chỉnh |
| Bộ phận kiểm soát | Phê duyệt ngoại lệ và kiểm tra bằng chứng | Chỉ cần tổng tiền cân là đủ, không cần đúng đối tượng |

Ví dụ giả lập: Lan là bên mua, con của Lan là người được bảo hiểm, một người thân là người thụ hưởng, còn Minh chuyển tiền giúp. Tên Minh trên sao kê chỉ giải thích nguồn thu; nó không tự trao cho Minh quyền chuyển số tiền dư sang hợp đồng của mình.

Quyền chỉ định, quyền thay đổi chỉ định và quyền nhận tiền hoàn cần được xác định độc lập. Luồng hoàn tiền phải kiểm tra người nhận theo căn cứ áp dụng, thay vì mặc định hoàn cho người nộp hoặc mặc định hoàn cho bên mua.

## 4. Bộ dữ liệu tối thiểu để quyết định đúng

### 4.1. Giao dịch thu tiền

Một hồ sơ nguồn thu nên thể hiện được:

| Nhóm dữ liệu | Nội dung cần chốt |
|---|---|
| Định danh nguồn | Mã nguồn thu nội bộ, mã giao dịch kênh, tài khoản nhận, đơn vị tiền, số tiền |
| Chủ thể | Người thanh toán, bên mua dự kiến, căn cứ thanh toán thay khi cần |
| Tham chiếu | Số hợp đồng hoặc hồ sơ yêu cầu bảo hiểm, mục đích thanh toán, kỳ phí, yêu cầu dịch vụ liên quan |
| Thời gian | Thời điểm khách ra lệnh trả, thời điểm kênh xác nhận, ngày giá trị, thời điểm doanh nghiệp ghi nhận |
| Độ tin cậy | Đã khớp chứng từ chưa, tiền có khả dụng theo quy tắc kênh chưa, có tranh chấp hoặc yêu cầu đảo không |
| Sử dụng tiền | Đã phân bổ, đang giữ cho kế hoạch, chờ hoàn, đã hoàn và chưa phân bổ |
| Bằng chứng | Chứng từ, nội dung gốc, chỉ định bổ sung, người xác minh và lịch sử sửa thông tin |

Không lưu một “ngày thanh toán” duy nhất rồi dùng nó cho đối soát, tính lãi, xác định phí đúng hạn và xét hiệu lực. BA phải chỉ rõ mỗi quyết định dùng mốc nào, nguồn bằng chứng nào và cách xử lý khi các mốc khác nhau.

### 4.2. Khoản phải thu

Mỗi khoản phải thu cần có mã riêng và liên kết tới căn cứ phát sinh:

- Hợp đồng, phiên bản điều khoản và thành phần bảo hiểm liên quan.
- Loại khoản thu, kỳ phí hoặc khoảng thời gian nghĩa vụ.
- Ngày đến hạn, ngày được phép nhận trước và ngày khóa hoặc hủy nghĩa vụ nếu có.
- Số gốc, điều chỉnh tăng hoặc giảm hợp lệ, số đã thanh toán, số còn thiếu.
- Chính sách cho phép thanh toán từng phần hay phải đủ một gói nghĩa vụ.
- Trạng thái hiệu lực của yêu cầu phát sinh: đang chờ duyệt, đã duyệt, bị hủy, đã được thay thế.
- Thứ tự ưu tiên có căn cứ và phiên bản quy tắc áp dụng.
- Chủ thể có nghĩa vụ, đơn vị tiền và các giới hạn nhận tiền.

Một phụ lục giảm quyền lợi có hiệu lực làm giảm kỳ phí có thể tạo điều chỉnh phải thu. Không được xóa dòng phải thu cũ rồi mất căn cứ vì sao khách đã từng nhận thông báo số tiền lớn hơn.

### 4.3. Dòng phân bổ

Dòng phân bổ không chỉ chứa số tiền. Nó phải lưu được nguồn thu, khoản phải thu đích, số tiền, trạng thái, thời điểm nghiệp vụ, thời điểm xử lý, phiên bản quy tắc, chỉ định được dùng, người hoặc tiến trình thực hiện và mã kế hoạch phân bổ.

Nếu bị đảo, dòng gốc vẫn tồn tại và liên kết với dòng đảo. Nếu phân bổ lại, tạo quan hệ từ lần cũ sang lần mới. Người vận hành phải giải thích được cả lịch sử chứ không chỉ số dư hiện tại.

### 4.4. Hai đẳng thức kiểm soát

Trong mô hình thực hành này, tại một thời điểm:

```text
Tiền nhận của một nguồn thu
= Phân bổ còn hiệu lực
+ Tiền đang giữ riêng cho kế hoạch chưa hoàn tất
+ Tiền chưa phân bổ, chưa được giữ
+ Tiền đang dành riêng cho hoàn trả
+ Tiền đã hoàn hoặc đã bị ngân hàng đảo
```

Các nhóm ở vế phải loại trừ nhau. “Đang giữ” không được đồng thời tính vào “chưa phân bổ” khi cộng đẳng thức. Khoản phân bổ đã đảo không nằm trong phân bổ còn hiệu lực; tiền giải phóng từ đó phải chuyển sang đúng nhóm mới.

```text
Còn phải thu
= Nghĩa vụ gốc
+ Điều chỉnh tăng hợp lệ
- Điều chỉnh giảm hợp lệ
- Tổng phân bổ còn hiệu lực
```

Nếu nghĩa vụ bị điều chỉnh xuống thấp hơn số đã thanh toán, hệ thống phải tạo tình huống dư và xử lý quan hệ phân bổ theo quy trình được duyệt; không che kết quả bằng cách tự ép số còn phải thu về 0.

Các đẳng thức trên là kiểm soát sổ phụ thu phí trong bài học, không phải mẫu định khoản hay chính sách ghi nhận doanh thu.

## 5. Thiết kế quy tắc phân bổ theo hợp đồng, không theo thói quen

### 5.1. Thứ tự quyết định trước thứ tự thu nợ

Một bộ quy tắc nên trả lời lần lượt:

1. **Nguồn tiền có đủ điều kiện sử dụng không?** Giao dịch đã xác minh, đơn vị tiền phù hợp, không bị giữ vì đối soát hoặc yêu cầu hoàn.
2. **Đã xác định đúng đích và chủ thể chưa?** Mã hợp đồng, loại khoản thu và quyền chỉ định đã rõ.
3. **Khoản phải thu có thật và còn hợp lệ không?** Không dùng lịch cũ sau khi yêu cầu thay đổi đã thay thế nghĩa vụ.
4. **Chỉ định có được chấp nhận không?** Người chỉ định có quyền, kênh thanh toán cho phép mục đích đó, sản phẩm chấp nhận giao dịch.
5. **Áp dụng bộ quy tắc nào?** Chọn đúng sản phẩm, phiên bản hợp đồng, điều kiện thời gian và quy tắc chuyển tiếp nếu có.
6. **Thứ tự và đơn vị phân bổ là gì?** Theo khoản, theo kỳ, theo nhóm phí hay theo phần bảo hiểm.
7. **Thiếu hoặc dư thì làm gì?** Phân bổ một phần, giữ chờ đủ, thu nhận trước, chuyển đóng thêm, xin chỉ định hoặc hoàn trả có kiểm soát.
8. **Khi nào ghi kết quả và gửi thông báo?** Chỉ thông báo trạng thái tương ứng với bước đã thực sự hoàn tất.

Chỉ định rõ của khách hàng không có nghĩa được bỏ qua điều kiện sản phẩm. Ngược lại, không được âm thầm bỏ chỉ định hợp lệ chỉ để ưu tiên khoản nợ cũ hơn.

### 5.2. Không có một thứ tự phổ quát cho mọi sản phẩm

Các lựa chọn như “kỳ cũ trước”, “phí chính trước phí bổ trợ” hay “lãi trước gốc” đều cần căn cứ riêng. Khác biệt còn có thể nằm ở năm hợp đồng, giai đoạn gia hạn, đăng ký dùng giá trị tài khoản và thời điểm đóng sớm.

Chẳng hạn, Điều 16 của bộ quy tắc bảo hiểm liên kết chung nhóm do Manulife công bố mô tả phương thức phân bổ khác nhau theo một số điều kiện và có trường hợp để phần chưa đủ một kỳ thành phí treo. Tài liệu này minh họa vì sao phải đọc đúng điều khoản, không phải căn cứ áp đặt cùng thứ tự cho mọi hợp đồng. [Quy tắc sản phẩm, Điều 16](https://www.manulife.com.vn/content/dam/insurance/vn/documents/ngan-hang/brochure/tcb-/QTDKDK-VungTamCongHien.pdf#page=9).

Một bảng quyết định triển khai phải ghi rõ hiệu lực của quy tắc và nhóm hợp đồng được áp dụng. Không lấy bản sản phẩm mới nhất trên website để tính lại tiền của hợp đồng cũ nếu chưa có căn cứ.

### 5.3. Bảng quyết định mẫu

Bảng sau là **quy tắc giả lập của sản phẩm BH-ST**, không mô tả sản phẩm trong nguồn tham khảo:

| Điều kiện | Hành động mẫu | Kết quả không được suy diễn |
|---|---|---|
| Chưa xác định duy nhất hợp đồng | Giữ ở nguồn thu chưa phân bổ, mở yêu cầu xác minh | Không tự chọn hợp đồng có tên gần giống |
| Chỉ định trả tạm ứng hợp lệ | Chỉ phân bổ cho các khoản được chỉ định, theo thứ tự của thỏa thuận tạm ứng | Không thanh toán phí định kỳ bằng phần còn lại khi chưa được phép |
| Chỉ định đóng kỳ phí, kỳ được phép thanh toán một phần | Phân bổ tối đa phần còn phải thu của kỳ đó | Không chuyển trạng thái cả kỳ thành đủ phí khi còn thiếu |
| Kỳ phí yêu cầu đủ gói, nguồn tiền chưa đủ | Giữ tiền chờ đủ gói; không ghi các thành phần là đã thanh toán | Không tuyên bố phần bảo hiểm bổ trợ đã được tái tục |
| Không có chỉ định, quy tắc mặc định đã được thỏa thuận | Phân bổ theo danh sách ưu tiên của đúng phiên bản quy tắc | Không dùng mặc định khi chỉ định đang mâu thuẫn |
| Dư sau khi đủ nghĩa vụ được phép | Giữ dư chờ chỉ định hoặc xử lý theo thỏa thuận đã có | Không tự biến tiền dư thành phí đóng thêm |
| Đích là yêu cầu thay đổi chưa được duyệt | Giữ tiền gắn với yêu cầu, chưa thanh toán nghĩa vụ chưa phát sinh | Không làm tăng quyền lợi chỉ vì đã nhận tiền |
| Mã nguồn thu đã được ghi nhận | Trả lại kết quả hiện có hoặc xác minh xung đột | Không tạo nguồn tiền thứ hai |

“Giữ chờ đủ gói” cần có chính sách bổ sung: nguồn nào được cộng dồn, trong bao lâu, ai theo dõi, thông báo gì, và làm gì nếu kỳ phí không còn được phép tiếp nhận. Đó là trạng thái nghiệp vụ cần vận hành, không phải ngăn chứa tiền vô thời hạn.

### 5.4. Phí ngân hàng và tiền thực nhận

Giả sử khách trả 5.000.000 qua kênh hợp lệ, kênh chuyển 4.990.000 cho doanh nghiệp sau khi trừ phí dịch vụ 10.000.

Không thể kết luận khách thiếu 10.000 chỉ bằng số tiền vào ngân hàng. Cần kiểm tra hợp đồng với kênh, cơ chế thu phí và bằng chứng khách đã thanh toán. Nếu doanh nghiệp chịu phí kênh và chứng từ hợp lệ xác nhận khách đóng 5.000.000, sổ phụ nghĩa vụ khách và đối soát thanh toán ròng cần được xử lý khác nhau. Nếu phí do khách chịu riêng nhưng thực tế chỉ có 4.990.000 được chấp nhận cho nghĩa vụ, kết quả lại khác.

BA phải chốt ý nghĩa của “số tiền thu được công nhận” trước khi viết phép phân bổ; không tự khấu trừ phí kênh vào quyền lợi khách.

## 6. Luồng nghiệp vụ và các điểm chặn

```mermaid
flowchart TD
    A[Nhận dữ liệu thanh toán] --> B{Nguồn thu đã có?}
    B -- Có, cùng dữ kiện --> C[Trả kết quả đã ghi nhận]
    B -- Có, dữ kiện khác --> D[Giữ xử lý xung đột]
    B -- Chưa có --> E[Xác minh tiền và tham chiếu]
    E --> F{Đủ căn cứ sử dụng?}
    F -- Chưa --> G[Chưa phân bổ và xác minh]
    F -- Có --> H[Chọn nghĩa vụ và phiên bản quy tắc]
    H --> I[Lập kế hoạch phân bổ]
    I --> J{Đủ điều kiện và số dư còn đúng?}
    J -- Không --> K[Hủy kế hoạch hoặc tính lại có kiểm soát]
    J -- Có --> L[Ghi dòng phân bổ và cập nhật số dư cùng giao dịch]
    L --> M[Phát hành kết quả và bằng chứng]
    M --> N[Đánh giá tác động hợp đồng bằng quy trình riêng]
```

### 6.1. Kế hoạch chưa phải kết quả

Kế hoạch là bản dự kiến “R-01 sẽ thanh toán D-01 bao nhiêu, D-02 bao nhiêu”. Trong thời gian chờ phê duyệt, giao dịch khác có thể đã thanh toán D-01.

Vì vậy, trước khi ghi chính thức phải kiểm tra lại số còn phải thu, tiền khả dụng, phiên bản nghĩa vụ, chỉ định và tình trạng nguồn thu. Khi một trong các điều kiện đã thay đổi, trả kế hoạch về tính lại hoặc từ chối với lý do. Không âm thầm sửa số tiền trong một phê duyệt đã có.

Nếu giữ tiền cho kế hoạch, tiền giữ không còn khả dụng cho kế hoạch khác. Hết hiệu lực kế hoạch phải giải phóng giữ theo quy trình, không để khách vừa thấy “đang xử lý” vừa bị nhắc đóng lại mà không được giải thích.

### 6.2. Ghi tiền và ghi công nợ phải thống nhất

Khi ghi chính thức, hệ thống phải bảo đảm cùng một kết quả nghiệp vụ:

- Nguồn tiền giảm phần có thể sử dụng.
- Các dòng phân bổ được ghi.
- Số còn phải thu của từng nghĩa vụ được cập nhật tương ứng.
- Bằng chứng của kế hoạch và quyết định được lưu.
- Thông báo được phát sau khi kết quả đã bền vững.

Nếu kỹ thuật dùng nhiều hệ thống, BA vẫn cần yêu cầu đối chiếu và cơ chế khôi phục. Không chấp nhận trạng thái cuối cùng “đã trừ tiền nguồn nhưng không biết đã trả khoản nào”.

### 6.3. Nhận lặp và giao dịch đồng thời

Khóa nhận diện giao dịch thu phải dựa vào không gian mã của kênh, tài khoản hoặc đơn vị nhận và thông tin định danh phù hợp. Hai giao dịch thật có thể cùng số tiền, cùng ngày và cùng hợp đồng; không được khử trùng bằng ba thuộc tính đó.

Ngược lại, một giao dịch có thể xuất hiện ở thông báo tức thời, file quyết toán và sao kê. Đây có thể là ba bằng chứng cho một nguồn tiền, không phải ba lần thu.

Hai nhân viên đồng thời phân bổ vào cùng kỳ phí phải bị kiểm soát bởi phiên bản số dư hoặc cơ chế tương đương. Yêu cầu nghiệp vụ là tổng phân bổ hợp lệ không được vượt khoản còn phải thu và không dùng vượt nguồn tiền; cách khóa kỹ thuật do thiết kế hệ thống quyết định.

## 7. Ví dụ hoàn chỉnh: một khoản thu cho nhiều nghĩa vụ

### 7.1. Dữ kiện và quy tắc đã được phê duyệt

Tình huống hoàn toàn giả lập của hợp đồng **ST-014**, sản phẩm **BH-ST**:

- Bên mua: Lan; người được bảo hiểm: con của Lan; người thụ hưởng đã được ghi nhận riêng.
- Minh chuyển tiền giúp Lan; căn cứ thanh toán thay được xác minh theo quy trình giả lập.
- Nguồn thu R-101 được công nhận khả dụng: **12.500.000**, đơn vị VND.
- Chỉ định hợp lệ của Lan: “Đóng đủ kỳ phí tháng 12; dùng tối đa 2.000.000 còn lại để hoàn trả tạm ứng; số dư giữ chờ chỉ định”.
- Không có khoản thu khác và không có phân bổ đồng thời tại thời điểm lập kế hoạch.
- Quy tắc AL-ST-v3 yêu cầu kỳ phí gồm cơ bản và bổ trợ phải đủ gói **10.000.000** mới ghi thanh toán kỳ. Không cho phân bổ một phần gói này.
- Khi hoàn trả tạm ứng, thỏa thuận giả lập yêu cầu thanh toán lãi đã xác định trước, rồi đến gốc.
- Lãi trong bảng đã được chốt tại mốc nghiệp vụ của ca này. Không cần và không được tự tính thêm lãi trong bài.
- Không tự động chuyển tiền dư thành đóng thêm hoặc sang hợp đồng khác.

| Mã phải thu | Loại nghĩa vụ | Còn phải thu trước xử lý |
|---|---|---:|
| D-101 | Phí cơ bản tháng 12 | 8.000.000 |
| D-102 | Phí bổ trợ tháng 12 | 2.000.000 |
| D-103 | Lãi tạm ứng đã xác định | 300.000 |
| D-104 | Gốc tạm ứng | 3.000.000 |
| **Tổng** | | **13.300.000** |

### 7.2. Lập và ghi kế hoạch

**Bước 1: kiểm tra phạm vi chỉ định.** Nguồn tiền có thể dùng cho kỳ tháng 12 và tối đa 2.000.000 để trả tạm ứng. Chỉ định không cho dùng toàn bộ phần dư 2.500.000 để trả nợ, dù tổng nợ tạm ứng vẫn lớn hơn 2.000.000.

**Bước 2: hoàn thành gói phí.** Nguồn đủ 10.000.000, nên kế hoạch có hai dòng 8.000.000 và 2.000.000. Việc ghi hai dòng phải được kiểm soát như một gói, không để chỉ một thành phần thành công.

**Bước 3: trả tạm ứng trong giới hạn chỉ định.** Dùng 300.000 trả lãi, rồi dùng 1.700.000 trả gốc. Không dùng thêm 500.000.

**Bước 4: xác nhận lại và ghi kết quả.** Kiểm tra tiền và nghĩa vụ chưa đổi, sau đó ghi kế hoạch AP-101.

| Dòng phân bổ | Nguồn | Đích | Số tiền | Còn phải thu đích sau xử lý |
|---|---|---|---:|---:|
| A-101 | R-101 | D-101 | 8.000.000 | 0 |
| A-102 | R-101 | D-102 | 2.000.000 | 0 |
| A-103 | R-101 | D-103 | 300.000 | 0 |
| A-104 | R-101 | D-104 | 1.700.000 | 1.300.000 |
| **Tổng phân bổ** | | | **12.000.000** | |
| **Chưa phân bổ** | R-101 | Chờ chỉ định | **500.000** | |

Kiểm tra bảo toàn: 12.500.000 = 8.000.000 + 2.000.000 + 300.000 + 1.700.000 + 500.000.

Tổng công nợ còn lại: 13.300.000 − 12.000.000 = **1.300.000**. Số dư nguồn 500.000 và khoản gốc còn thiếu 1.300.000 cùng tồn tại là hợp lệ trong ca này, vì chỉ định giới hạn việc trả tạm ứng. Không ép số dư nguồn về 0 để “đẹp sổ”.

### 7.3. Ba quyết định thiết kế và lý do

1. **Tách gói phí và từng dòng phí.** Gói bảo đảm điều kiện đủ kỳ; từng dòng giúp truy vết nghĩa vụ của sản phẩm chính và bổ trợ. Chỉ lưu tổng 10.000.000 sẽ khó xử lý khi một thành phần bị điều chỉnh sau đó.
2. **Lưu giới hạn chỉ định 2.000.000 riêng với tổng nợ.** Mức nợ cho biết tối đa có thể trả về mặt số dư; chỉ định cho biết khách cho phép sử dụng bao nhiêu trong giao dịch này. Hai giới hạn có mục đích khác nhau.
3. **Giữ 500.000 thành số dư chưa phân bổ có chủ sở hữu và lịch sử.** Không gọi nó là phí đóng thêm, không coi là gốc đã trả và không ghi thành doanh thu. Nhân viên phải biết vì sao dư và cần hành động gì tiếp theo.

### 7.4. Các ngoại lệ của cùng tình huống

Mỗi biến thể dưới đây độc lập, không cộng vào kết quả trên:

| Biến thể | Kết quả nghiệp vụ cần đạt |
|---|---|
| Chỉ nhận 9.500.000 với chỉ định kỳ tháng 12 | Giữ 9.500.000 chờ đủ gói; chưa ghi D-101 hoặc D-102 là đã thanh toán |
| R-101 đang bị kênh giữ xác minh | Chưa phân bổ; không thông báo kỳ phí đã đóng đủ |
| Bên mua chỉ định trả tạm ứng nhưng kênh không chấp nhận mục đích đó | Chuyển ngoại lệ theo điều kiện kênh; không lách bằng cách đổi nhãn thành phí định kỳ |
| Nghĩa vụ D-102 được thay thế trước khi duyệt AP-101 | Kế hoạch hết cơ sở; lập lại theo nghĩa vụ và chỉ định phù hợp, không dùng bản duyệt cũ |
| Nhận lại thông báo R-101 với cùng dữ kiện | Trả cùng kết quả AP-101, không phát sinh nguồn thu hoặc phân bổ mới |
| Có thêm một giao dịch thật 12.500.000 với mã kênh khác | Ghi nguồn thu mới; không khử trùng chỉ vì cùng số tiền |
| Khách yêu cầu dùng 500.000 dư cho hợp đồng khác | Xác minh quyền, căn cứ điều chuyển và hợp đồng đích; chưa chuyển chỉ bằng tin nhắn không đủ thẩm quyền |
| Khách yêu cầu hoàn toàn bộ sau khi phân bổ | Không hoàn trực tiếp từ số tiền gốc; đi qua kiểm tra quyền hoàn và tác động đảo từng dòng |

### 7.5. Tiêu chí nghiệm thu

```text
AC-01: Đủ tiền và chỉ định hợp lệ
Cho R-101 khả dụng 12.500.000 cùng dữ kiện đã nêu,
khi ghi AP-101 thành công,
thì phân bổ đúng bốn dòng với tổng 12.000.000;
nguồn còn 500.000 và D-104 còn 1.300.000.

AC-02: Không vượt giới hạn chỉ định
Cho tổng nợ tạm ứng 3.300.000,
khi phần sau gói phí là 2.500.000,
thì chỉ dùng 2.000.000 cho tạm ứng,
không dùng 500.000 còn lại nếu chưa có căn cứ mới.

AC-03: Kỳ phí bắt buộc đủ gói
Cho nguồn hợp lệ chỉ có 9.500.000,
khi lập kế hoạch đóng kỳ 10.000.000,
thì không có dòng thanh toán chính thức vào hai nghĩa vụ của gói;
9.500.000 vẫn được theo dõi chờ đủ và kỳ chưa được đánh dấu đủ phí.

AC-04: Nhận lặp không tạo tiền mới
Cho R-101 và AP-101 đã tồn tại,
khi nhận lại cùng thông báo thanh toán,
thì kết quả phân bổ và tổng tiền nguồn không đổi.

AC-05: Số dư đích thay đổi trong lúc duyệt
Cho kế hoạch dựa trên phiên bản nghĩa vụ cũ,
khi nghĩa vụ đã được thanh toán hoặc điều chỉnh bởi giao dịch khác,
thì không ghi kế hoạch cũ; hệ thống trả lý do và yêu cầu tính lại.

AC-06: Không gộp thanh toán với bảo hiểm có hiệu lực
Cho gói phí đã được phân bổ đủ,
khi gửi kết quả sang quản lý hợp đồng,
thì gửi sự kiện và bằng chứng thanh toán;
chỉ quy trình có thẩm quyền mới xác định trạng thái hiệu lực tương ứng.
```

## 8. Điều chỉnh, đảo phân bổ và mối liên hệ với quyền lợi

### 8.1. Khi tiền bị đảo sau khi đã thanh toán

Nếu ngân hàng đảo toàn bộ nguồn R-101 trong ca giả lập:

1. Khóa sử dụng 500.000 chưa phân bổ, không cho tiếp tục hoàn hoặc chuyển.
2. Xác định bốn dòng phân bổ còn hiệu lực liên quan.
3. Thực hiện quy trình đảo có phê duyệt, ghi quan hệ đảo với từng dòng gốc.
4. Sau khi đảo hoàn tất, D-101 đến D-104 trở lại số dư tương ứng trước phân bổ, trừ các biến động độc lập đã phát sinh.
5. Gửi thông tin cho quản lý hợp đồng, dịch vụ khách hàng và đối soát; giải thích rằng kết quả thanh toán trước đó đã bị đảo.
6. Đánh giá riêng các tác động đến hiệu lực, yêu cầu dịch vụ và quyền lợi đã xử lý. Không âm thầm sửa ngày trong quá khứ để hợp thức hóa.

Đẳng thức nguồn sau khi toàn bộ tiền bị đảo và mọi phân bổ được xử lý xong là: 12.500.000 = 12.500.000 tiền bị ngân hàng đảo, các nhóm còn lại bằng 0.

Nếu chỉ đảo một phần, cần quyết định có căn cứ dòng nào bị ảnh hưởng. Không tự động chọn phí bổ trợ hoặc kỳ cũ nhất chỉ vì dễ lập trình.

### 8.2. Khi điều chỉnh nghĩa vụ chứ không phải tiền

Giả sử phí bổ trợ 2.000.000 được điều chỉnh hợp lệ xuống 1.800.000 sau khi đã thanh toán. Tiền ngân hàng không hề bị đảo. Vấn đề là có **200.000 phân bổ vượt nghĩa vụ mới**.

Quy trình giả lập sẽ ghi điều chỉnh nghĩa vụ và giải phóng hoặc phân bổ lại phần 200.000 theo quyền và quy tắc đã chốt. Không tạo thêm một giao dịch ngân hàng 200.000 để làm cân công nợ, cũng không sửa số tiền nguồn R-101.

Nếu quyền lợi bổ trợ đã thay đổi, phải lưu ngày hiệu lực phụ lục và quan hệ với lần điều chỉnh phí. Ngày nhân viên thao tác không thay thế ngày hiệu lực đã được chấp thuận.

### 8.3. Không dùng phân bổ phí để suy diễn bồi thường

Sổ thu phí là đầu vào cho quản lý hợp đồng và giải quyết quyền lợi, không phải bộ tính bồi thường. Khi có sự kiện bảo hiểm:

- Dùng **phiên bản hợp đồng có hiệu lực tại ngày xảy ra sự kiện**, cùng lịch sử hiệu lực và bằng chứng thanh toán thích hợp.
- Xác định phạm vi, mức khấu trừ, giới hạn và số tiền còn được chi trả theo đúng sản phẩm.
- Phân biệt chứng từ bổ sung cho một yêu cầu với yêu cầu mới; ngăn hồ sơ trùng.
- Kiểm soát các yêu cầu đang giữ hạn mức và khoản đã chi trả khi nhiều hồ sơ dùng chung hạn mức; không trừ hai lần cùng một khoản chi.
- Không tăng hạn mức chỉ vì vừa nhận tiền, không coi mọi phần bảo hiểm cùng có hiệu lực do một kỳ phí chính đã được phân bổ.
- Nếu phân bổ hoặc đảo phí được phát hiện muộn, chuyển đánh giá có kiểm soát; không tự từ chối hoặc thu hồi quyền lợi bằng một trạng thái công nợ đơn lẻ.

Ví dụ giả lập: sự kiện xảy ra ngày 10/12 nhưng phụ lục tăng giới hạn chỉ có hiệu lực từ 15/12. Việc khách đã chuyển tiền cho yêu cầu thay đổi vào ngày 09/12 không đủ để dùng giới hạn mới cho sự kiện ngày 10/12. Cần căn cứ điều khoản, quyết định chấp thuận và lịch sử hiệu lực, không chỉ ngày thu tiền.

## 9. Minh bạch cho khách hàng và kiểm soát vận hành

### 9.1. Kết quả cần thể hiện rõ tiền đã đi đâu

Thông báo giả lập của R-101 có thể trình bày:

```text
Đã ghi nhận nguồn thu: 12.500.000 VND.
Đã thanh toán kỳ phí tháng 12: 10.000.000 VND,
gồm phí cơ bản 8.000.000 và phí bổ trợ 2.000.000.
Đã hoàn trả tạm ứng: 2.000.000 VND,
gồm lãi 300.000 và gốc 1.700.000.
Số dư chưa phân bổ, chờ chỉ định: 500.000 VND.
Gốc tạm ứng còn phải thanh toán: 1.300.000 VND.
Tham chiếu kết quả: AP-101.
```

Không dùng thông báo “đóng phí thành công 12.500.000” nếu thực tế chỉ có 10.000.000 trả phí và phần khác trả tạm ứng hoặc chưa phân bổ. Nội dung cũng cần phân biệt xác nhận nhận tiền, xác nhận phân bổ và xác nhận hiệu lực hợp đồng.

Hướng dẫn chính thức của Prudential yêu cầu thông tin tham chiếu khi chuyển khoản và phân biệt các lý do như phí định kỳ, hoàn trả phí tự động, hoàn trả tạm ứng và khoản khác. Đây là ví dụ cho giá trị của thông tin mục đích; không nên để toàn bộ ý nghĩa thanh toán trong một chuỗi nội dung mà không chuẩn hóa khi tiếp nhận. [Kênh thanh toán phí của Prudential](https://www.prudential.com.vn/vi/cham-soc-khach-hang/kenh-thanh-toan-phi-bao-hiem/).

### 9.2. Những hàng đợi nghiệp vụ cần quản lý

| Hàng đợi | Người xử lý cần thấy | Điều kiện thoát |
|---|---|---|
| Không rõ hợp đồng | Nội dung gốc, danh sách tham chiếu có cơ sở, số tiền, tuổi tồn | Xác minh được duy nhất đích hoặc có quyết định xử lý khác |
| Mâu thuẫn chỉ định | Chỉ định gốc và bổ sung, người có quyền, lý do xung đột | Có chỉ định hợp lệ được xác nhận hoặc quyết định từ chối |
| Chờ đủ gói phí | Gói yêu cầu, số đã nhận, số còn thiếu, mốc cần xử lý | Đủ gói, hoặc hết điều kiện và chuyển xử lý đúng quy tắc |
| Dư chưa sử dụng | Nguồn tiền, chủ thể liên quan, lý do dư | Phân bổ, hoàn hoặc điều chuyển hợp lệ |
| Chờ đảo hoặc điều chỉnh | Các dòng gốc, tác động hợp đồng, phê duyệt | Ghi xong kết quả và đối chiếu lại |
| Xung đột nhận lặp | Mã kênh, bằng chứng hai lần nhận, dữ kiện khác nhau | Xác định một nguồn thu hay hai nguồn độc lập |

Mỗi hàng đợi cần người chịu trách nhiệm, mốc theo dõi và cơ chế nhắc việc được quy định trong vận hành. Không biến một ngưỡng thời gian giả lập thành cam kết pháp lý cho khách.

### 9.3. Báo cáo cần giúp giải thích, không chỉ cộng tổng

Một bộ báo cáo hữu ích gồm:

- Tổng thu theo nguồn và kênh; phần đã đối soát, chưa đối soát.
- Tổng phân bổ theo loại nghĩa vụ và kỳ phí, tách dòng còn hiệu lực khỏi dòng bị đảo.
- Tiền chưa phân bổ theo tuổi tồn và lý do, không trộn với tiền đang giữ hoặc chờ hoàn.
- Công nợ còn thiếu theo hợp đồng, sản phẩm, thành phần bảo hiểm và ngày đến hạn.
- Giao dịch có phân bổ thủ công hoặc vượt luồng chuẩn, kèm căn cứ phê duyệt.
- Chênh lệch giữa sổ nguồn thu, sổ phân bổ, sổ công nợ và kết quả kế toán cần đối chiếu.
- Khoản đảo có tác động tới hiệu lực hoặc yêu cầu quyền lợi đang xử lý.

Chỉ số “tỷ lệ tự động phân bổ” phải đọc cùng tỷ lệ sai, số lần điều chỉnh và tiền tồn. Tăng tự động hóa bằng cách đoán mục đích thanh toán không phải cải thiện chất lượng nghiệp vụ.

## 10. Lỗi thường gặp và cách sửa

| Sai sót | Hậu quả trong bảo hiểm | Cách đặc tả để phòng tránh |
|---|---|---|
| Tên người chuyển tiền được xem là bên mua | Áp quyền chỉ định hoặc hoàn tiền sai chủ thể | Lưu vai trò riêng và kiểm tra quyền cho từng hành động |
| Thu vào hợp đồng nào thì coi mọi kỳ phí đã đủ | Thông báo và trạng thái hiệu lực sai | Theo dõi nghĩa vụ theo kỳ, thành phần và điều kiện đủ gói |
| Mặc định nợ cũ nhất luôn được ưu tiên | Dùng sai chỉ định hoặc điều khoản | Bảng ưu tiên có nguồn căn cứ và phiên bản |
| Chuyển mọi khoản dư thành đóng thêm | Vượt giới hạn hoặc trái ý khách | Kiểm tra điều kiện nhận đóng thêm; giữ dư khi chưa có căn cứ |
| Cho trả từng phần trên sản phẩm yêu cầu đủ kỳ | Một phần quyền lợi bị hiểu nhầm đã được duy trì | Mô hình gói và trạng thái chờ đủ rõ ràng |
| Trừ phí kênh vào nghĩa vụ khách một cách máy móc | Báo thiếu phí dù khách đã trả đủ theo kênh | Tách tiền được công nhận, tiền quyết toán ròng và phí kênh |
| Gộp nhận lặp bằng số tiền và ngày | Bỏ mất giao dịch thật hoặc tạo thu trùng | Định danh nguồn theo kênh và bằng chứng giao dịch |
| Sửa hoặc xóa dòng phân bổ đã ghi | Mất lịch sử khiếu nại, không đối chiếu được | Dòng đảo, lý do, người duyệt và quan hệ với dòng gốc |
| Dùng bảng phí mới cho mọi hợp đồng | Thu hoặc phân bổ sai phiên bản | Chọn quy tắc theo nhóm hợp đồng và mốc hiệu lực thích hợp |
| Coi thu phí là quyết định chấp thuận thay đổi | Tăng quyền lợi trước thời điểm được phép | Tách nguồn tiền chờ xử lý và quyết định hiệu lực |
| Nhìn số dư hạn mức bồi thường như số dư thu phí | Dùng nhầm sổ để quyết định quyền lợi | Tách sổ phí khỏi sổ hạn mức, liên kết bằng sự kiện hợp lệ |
| Chỉ kiểm tra tổng tiền, không kiểm tra đích | Tổng cân nhưng trả sai khoản nợ | Đối chiếu cả nguồn, đích, loại nghĩa vụ, phiên bản và chỉ định |

## 11. Bài thực hành

Các bài dưới đây độc lập. Chỉ sử dụng quy tắc của từng đề, không mang thứ tự giả lập BH-ST sang sản phẩm khác.

### Bài 1: Xác định đúng đối tượng và trạng thái

Hợp đồng X có phí đến hạn 6.000.000 và cho thanh toán một phần. Thu nhận R-X là 4.000.000 đã khả dụng; thông báo từ kênh được gửi hai lần với cùng mã. Người trả là anh của bên mua, quyền thanh toán thay đã được xác minh. Chưa có phân bổ trước đó.

Hãy nêu số nguồn thu, số tiền có thể phân bổ, số còn phải thu và một điều không được suy ra từ tên người trả.

<details>
<summary>Tự đối chiếu bài 1</summary>

Chỉ có một nguồn thu R-X. Phân bổ tối đa 4.000.000 theo đề, còn phải thu 2.000.000; nhận lại thông báo không tăng tiền. Không suy ra người trả trở thành bên mua hoặc có quyền nhận hoàn, chuyển mục đích hay thay đổi người thụ hưởng.

</details>

### Bài 2: Số tiền đủ nhưng sai mục đích

Khách có phí định kỳ 7.000.000 và khoản tạm ứng 5.000.000. Nguồn thu 8.000.000 có chỉ định hợp lệ “chỉ trả tạm ứng”. Thỏa thuận cho phép trả tạm ứng không cần trả phí định kỳ trước; không cho tự chuyển dư sang mục đích khác. Không có lãi trong đề.

Hãy lập kết quả nguồn thu và công nợ; giải thích vì sao vẫn có khoản thiếu phí dù doanh nghiệp đã nhận 8.000.000.

<details>
<summary>Tự đối chiếu bài 2</summary>

Phân bổ 5.000.000 cho tạm ứng, còn dư 3.000.000 chưa phân bổ, phí định kỳ vẫn còn 7.000.000. Tổng nhận = 5.000.000 phân bổ + 3.000.000 chưa phân bổ. Không dùng 3.000.000 để trả phí nếu chưa có căn cứ mới.

</details>

### Bài 3: Gộp nguồn để đủ gói

Sản phẩm Y yêu cầu đủ gói kỳ phí 9.000.000, cho phép cộng dồn tiền chờ của cùng hợp đồng và cùng mục đích. Đã nhận R-Y1 là 5.500.000, sau đó nhận R-Y2 là 3.700.000; cả hai hợp lệ và chỉ định đóng kỳ này. Gói gồm cơ bản 7.000.000, bổ trợ 2.000.000. Quy tắc gán nguồn giả lập: dùng nguồn nhận trước trước; số dư giữ chờ chỉ định.

Hãy lập các dòng phân bổ và số dư mỗi nguồn.

<details>
<summary>Tự đối chiếu bài 3</summary>

Trước khi có R-Y2, 5.500.000 chờ đủ, chưa thanh toán thành phần nào. Khi đủ 9.200.000: dùng R-Y1 5.500.000 cho cơ bản; dùng R-Y2 1.500.000 cho phần cơ bản còn thiếu và 2.000.000 cho bổ trợ. Tổng phân bổ 9.000.000; R-Y1 còn 0, R-Y2 dư 200.000. Nếu chọn cách gán khác thì không đạt quy tắc nguồn của đề.

</details>

### Bài 4: Đồng thời không được thu vượt

Khoản phải thu Z còn 4.000.000 và cho trả một phần. Hai nguồn độc lập R-Z1 và R-Z2 đều có 3.000.000, cùng chỉ định trả Z; hai kế hoạch cùng được lập khi Z còn 4.000.000. P1 ghi trước 3.000.000. Không có chỉ định cho khoản khác.

Hãy mô tả kết quả khi P2 được ghi sau và kiểm soát cần có.

<details>
<summary>Tự đối chiếu bài 4</summary>

Không được ghi nguyên kế hoạch cũ 3.000.000 của P2. Phải phát hiện phiên bản hoặc số dư đã đổi, tính lại và chấp thuận theo luồng quy định. Phương án hợp lệ sau tính lại là phân bổ 1.000.000 từ R-Z2, dư 2.000.000. Tổng Z nhận 4.000.000, không phải 6.000.000. Không tự động thay nội dung của phê duyệt cũ nếu luồng yêu cầu duyệt lại.

</details>

### Bài 5: Điều chỉnh không tạo thêm tiền

R-W là 10.000.000, đã phân bổ 8.000.000 cho phí cơ bản và 2.000.000 cho bổ trợ. Phụ lục được duyệt làm phí bổ trợ giảm còn 1.600.000 cho đúng kỳ này. Quy trình cho giải phóng phần vượt về số dư nguồn, chưa có chỉ định dùng tiếp; không có hoàn tiền hay đảo ngân hàng.

Hãy nêu số tiền cần xử lý, số dư nguồn sau xử lý và ba bằng chứng cần giữ.

<details>
<summary>Tự đối chiếu bài 5</summary>

Cần xử lý phần vượt 400.000 bằng giao dịch điều chỉnh hoặc đảo phần tương ứng theo quy trình. Phân bổ còn hiệu lực là 9.600.000, nguồn dư 400.000, tiền nhận gốc vẫn 10.000.000. Giữ phụ lục cùng ngày hiệu lực; dòng phân bổ gốc và quan hệ điều chỉnh; căn cứ, người duyệt và thời điểm xử lý. Không tạo một khoản thu ngân hàng mới.

</details>

## 12. Câu hỏi tự kiểm tra

1. Tại sao tổng tiền nhận bằng tổng phí đến hạn vẫn có thể chưa đủ căn cứ xác nhận mọi kỳ phí đã được thanh toán?
2. Khi nào “tiền chưa phân bổ” khác với “tiền đang giữ cho kế hoạch”?
3. Vì sao người thụ hưởng không mặc nhiên có quyền chuyển tiền dư sang hợp đồng khác?
4. Một bản quy tắc sản phẩm mới được công bố có được tự động áp dụng cho lịch sử phân bổ cũ không?
5. Cần làm gì khi nhận cùng giao dịch ở cả thông báo kênh và file quyết toán?
6. Điều chỉnh giảm nghĩa vụ khác ngân hàng đảo tiền ở điểm nào?
7. Tại sao báo cáo công nợ bằng 0 chưa đủ chứng minh phân bổ đúng?
8. Khi nhiều yêu cầu quyền lợi dùng chung hạn mức, sổ phân bổ phí có thể thay thế sổ theo dõi hạn mức không?

<details>
<summary>Gợi ý đối chiếu</summary>

1. Cần đúng nguồn, hợp đồng, kỳ, loại nghĩa vụ, quyền chỉ định, điều kiện nhận và phiên bản quy tắc; tiền có thể dành cho tạm ứng hoặc đang chờ xác minh.
2. Tiền đang giữ đã được dành riêng cho một kế hoạch nên không khả dụng cho việc khác; hai nhóm không được cộng trùng.
3. Quyền nhận quyền lợi và quyền chỉ định hoặc nhận hoàn tiền là các quyền khác nhau, phải kiểm tra căn cứ riêng.
4. Không. Phải xác định phạm vi áp dụng, hiệu lực và quy định chuyển tiếp hoặc căn cứ thay đổi tương ứng.
5. Khớp thành bằng chứng cho cùng nguồn nếu đúng là cùng giao dịch; không tạo tiền mới. Dữ kiện xung đột phải được xác minh.
6. Điều chỉnh nghĩa vụ thay số phải thu, còn tiền nhận có thể không đổi; đảo ngân hàng tác động nguồn tiền và kéo theo đánh giá các dòng phân bổ.
7. Có thể đã dùng sai nguồn, sai chỉ định, sai kỳ hoặc bù trừ không được phép dù tổng số dư bằng 0.
8. Không. Cần sổ hạn mức với khoản đã chi, đang giữ và các yêu cầu trùng được kiểm soát; quyết định quyền lợi còn phụ thuộc phiên bản có hiệu lực tại sự kiện.

</details>

## 13. Checklist nghiệm thu

- [ ] Có căn cứ phát sinh riêng cho từng loại phải thu.
- [ ] Có định nghĩa rõ tiền được công nhận và tiền thực nhận sau phí kênh.
- [ ] Người thanh toán, bên mua, người được bảo hiểm và người thụ hưởng không bị gộp.
- [ ] Quyền chỉ định, điều chuyển và nhận hoàn được kiểm tra độc lập.
- [ ] Phân biệt mốc thời gian kênh, ngày giá trị, ngày nghiệp vụ và thời điểm xử lý.
- [ ] Chọn đúng phiên bản nghĩa vụ và bộ quy tắc phân bổ.
- [ ] Chốt ưu tiên theo chỉ định hợp lệ và điều kiện của sản phẩm, không có ưu tiên vô căn cứ.
- [ ] Quy định được phép trả một phần hay phải đủ gói cho từng loại nghĩa vụ.
- [ ] Tiền thiếu, tiền dư và tiền chưa rõ mục đích đều có trạng thái và người xử lý.
- [ ] Đóng trước, đóng thêm và trả tạm ứng có điều kiện nhận riêng.
- [ ] Một nguồn có thể liên kết nhiều đích và một đích có thể nhận nhiều nguồn theo điều kiện.
- [ ] Cơ chế nhận lặp không tạo thêm tiền, không xóa nhầm giao dịch thật.
- [ ] Kiểm tra lại số dư và phiên bản ngay trước khi ghi kế hoạch.
- [ ] Đẳng thức tiền và công nợ kiểm chứng được cả sau đảo hoặc điều chỉnh.
- [ ] Không xóa lịch sử phân bổ đã ghi; mọi lần đảo có liên kết và lý do.
- [ ] Thông báo tách nhận tiền, phân bổ và hiệu lực bảo hiểm.
- [ ] Tác động đến quyền lợi được đánh giá riêng theo ngày sự kiện, phiên bản hợp đồng và sổ hạn mức.
- [ ] Có báo cáo tiền tồn, ngoại lệ, điều chỉnh và bằng chứng truy vết.

## 14. Tài liệu tham khảo

Các nguồn dưới đây do doanh nghiệp phát hành, được dùng để kiểm chứng những điểm minh họa đã nêu, không phải một bộ thứ tự phân bổ dùng chung:

1. [AIA Việt Nam — Điều khoản và điều kiện sử dụng dịch vụ thanh toán trực tuyến](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem/dieu-khoan-su-dung-thanh-toan-truc-tuyen.html): minh họa phạm vi mục đích thanh toán, người sử dụng dịch vụ và điều kiện liên quan người thanh toán thay.
2. [Manulife Việt Nam — Quy tắc, điều khoản bảo hiểm liên kết chung nhóm, Điều 16](https://www.manulife.com.vn/content/dam/insurance/vn/documents/ngan-hang/brochure/tcb-/QTDKDK-VungTamCongHien.pdf#page=9): minh họa phương thức phân bổ và phí treo phụ thuộc điều kiện sản phẩm.
3. [Prudential Việt Nam — Kênh thanh toán phí bảo hiểm](https://www.prudential.com.vn/vi/cham-soc-khach-hang/kenh-thanh-toan-phi-bao-hiem/): minh họa yêu cầu thông tin tham chiếu và phân biệt mục đích chuyển tiền.

Khi phân tích một sản phẩm thực tế, cần lấy đúng điều khoản gắn với hợp đồng, phụ lục có hiệu lực, thỏa thuận kênh và quy trình đã được phê duyệt. Các bảng quyết định, mã trạng thái, gói phí và con số trong bài là mô hình thực hành do bài học xây dựng, không phải trích dẫn điều khoản của ba doanh nghiệp trên.
