# Duyệt toàn bộ lô hoặc duyệt theo nhóm khoản chi

Lệnh chuyển tiền theo lô gom nhiều khoản chi vào một đợt xử lý. Người lập có thể tạo một lô gồm nhiều người thụ hưởng, nhiều tài khoản nhận hoặc nhiều mục đích chi. Trước khi ngân hàng thực hiện, lô phải được kiểm tra và phê duyệt theo đúng phạm vi thẩm quyền. Ngân hàng có thể yêu cầu duyệt toàn bộ lô như một đơn vị, hoặc chia lô thành các nhóm khoản chi để từng nhóm được phê duyệt riêng.

Hai cách duyệt khác nhau ở **phạm vi mà người duyệt chấp thuận**. Duyệt toàn bộ lô xác nhận toàn bộ danh sách khoản chi trong một phiên bản lô. Duyệt theo nhóm xác nhận một tập con đã được xác định rõ, chẳng hạn nhóm lương, nhóm nhà cung cấp hoặc nhóm chi của một đơn vị. Dù dùng cách nào, ngân hàng vẫn phải kiểm soát số tiền từng khoản, tổng tiền nhóm, tổng tiền lô, hạn mức tài khoản và thẩm quyền của từng người duyệt.

Phê duyệt lô không đồng nghĩa mọi khoản đã được ghi Nợ hoặc người thụ hưởng đã nhận tiền. Sau phê duyệt, mỗi khoản vẫn phải đi qua điều kiện thực hiện như ngày đến hạn, số dư khả dụng, hạn mức, trạng thái tài khoản, thông tin người nhận và kết quả của kênh thanh toán. Một lô có thể được duyệt hợp lệ nhưng có một số khoản không thực hiện được. Cách xử lý phần thành công và phần thất bại phải theo chính sách đã xác định trước.

## 1. Cấu trúc nghiệp vụ của lệnh theo lô

Một lô chuyển tiền thường có thông tin chung và danh sách chi tiết. Các khoản chi trong cùng lô có thể cùng loại tiền, cùng ngày thực hiện hoặc cùng tài khoản nguồn, nhưng không mặc nhiên có cùng người thụ hưởng, mục đích hay trạng thái.

| Thành phần | Nội dung | Vai trò kiểm soát |
|---|---|---|
| Mã lô | Mã duy nhất của đợt chuyển tiền | Tra cứu, phê duyệt và đối soát toàn lô |
| Chủ lô/đơn vị lập | Khách hàng doanh nghiệp, đơn vị hoặc người lập | Xác định chủ thể chịu trách nhiệm về danh sách |
| Tài khoản nguồn | Tài khoản dùng để thanh toán các khoản trong lô | Kiểm tra số dư, hạn mức và quyền sử dụng |
| Ngày thực hiện | Ngày lô hoặc từng khoản dự kiến được thực hiện | Xác định thời điểm kiểm tra và ghi Nợ |
| Loại tiền | Loại tiền của lô hoặc từng khoản | Kiểm tra tổng tiền và quy đổi nếu có |
| Tổng số khoản | Số lượng dòng chi tiết | Kiểm tra tính đầy đủ của danh sách |
| Tổng số tiền | Tổng các khoản chi theo loại tiền | Kiểm tra hạn mức và thẩm quyền cấp lô |
| Nhóm khoản chi | Tập hợp các dòng theo tiêu chí nghiệp vụ | Xác định phạm vi duyệt nhóm |
| Chi tiết khoản chi | Người nhận, tài khoản, số tiền, nội dung và ngày thực hiện | Kiểm tra và thực hiện từng khoản |
| Phiên bản lô | Phiên bản danh sách được lập hoặc điều chỉnh | Bảo đảm phê duyệt gắn với đúng dữ liệu |
| Trạng thái | Nháp, chờ duyệt, đã duyệt, chờ thực hiện, thực hiện một phần hoặc hoàn tất | Theo dõi tiến độ của lô và từng khoản |

### Lô, nhóm và khoản chi là ba cấp khác nhau

- **Lô** là tập hợp tổng thể được khách hàng gửi để ngân hàng xử lý.
- **Nhóm** là tập hợp một số khoản trong lô theo quy tắc đã xác định trước khi duyệt.
- **Khoản chi** là một chỉ thị thanh toán riêng, có người thụ hưởng, số tiền, tài khoản nhận và mã giao dịch riêng.

Ví dụ doanh nghiệp lập lô 45.000.000 đồng gồm ba khoản: trả lương nhân viên A 10.000.000 đồng, trả lương nhân viên B 15.000.000 đồng và thanh toán nhà cung cấp C 20.000.000 đồng. Lô có ba khoản chi. Có thể chia thành nhóm lương 25.000.000 đồng và nhóm nhà cung cấp 20.000.000 đồng. Mỗi khoản vẫn phải được theo dõi độc lập để biết khoản nào đã ghi Nợ, khoản nào đã ghi Có và khoản nào thất bại.

### Thông tin cần lưu ở cấp lô

- Mã lô, phiên bản, đơn vị lập và tài khoản nguồn.
- Ngày lập, ngày yêu cầu thực hiện, thời hạn hiệu lực của phê duyệt.
- Loại tiền và tổng tiền theo từng loại tiền.
- Tổng số khoản, số nhóm và số khoản thuộc từng nhóm.
- Tổng phí dự kiến hoặc cách xác định phí.
- Tổng tiền cần sử dụng từ tài khoản nguồn, bao gồm phí do chủ lô chịu.
- Người lập, người kiểm soát và người phê duyệt.
- Trạng thái lô và lịch sử thay đổi.

### Thông tin cần lưu ở cấp khoản chi

- Mã khoản chi duy nhất trong lô và mã giao dịch thanh toán khi thực hiện.
- Tên người thụ hưởng, số tài khoản/định danh nhận và ngân hàng nhận.
- Số tiền, loại tiền, phí và bên chịu phí.
- Nội dung/mục đích thanh toán.
- Ngày thực hiện hoặc ngày đến hạn.
- Kết quả xác minh thông tin người nhận.
- Trạng thái phê duyệt, trạng thái thực hiện và mã tham chiếu.
- Số tiền ghi Nợ, số tiền thanh toán, số tiền trả lại nếu có.

Không chỉ lưu tổng lô. Nếu chỉ có tổng 45.000.000 đồng mà không truy được từng khoản 10, 15 và 20 triệu đồng, ngân hàng không thể xác định khoản nào được duyệt, khoản nào đã thanh toán hoặc khoản nào cần tra soát.

## 2. Duyệt toàn bộ lô

Duyệt toàn bộ lô là cách phê duyệt trong đó người có thẩm quyền chấp thuận toàn bộ danh sách khoản chi thuộc một phiên bản lô. Phạm vi duyệt được xác định bằng mã lô, phiên bản, tổng số khoản, tổng số tiền, loại tiền và các dữ liệu nhận diện khác.

### Điều kiện trước khi duyệt toàn bộ

Ngân hàng cần kiểm tra:

1. Người lập có quyền tạo lô và sử dụng tài khoản nguồn.
2. Danh sách khoản chi đã hoàn chỉnh, không thiếu trường bắt buộc.
3. Từng khoản có người thụ hưởng và tài khoản nhận hợp lệ theo quy tắc áp dụng.
4. Tổng số khoản và tổng số tiền khớp với chi tiết.
5. Tổng tiền theo từng loại tiền được tính riêng.
6. Phí và bên chịu phí đã được xác định.
7. Tổng số tiền cần thanh toán không vượt giới hạn được phép.
8. Từng khoản và toàn bộ lô đáp ứng hạn mức/phạm vi quyền phê duyệt.
9. Ngày thực hiện, thời hạn hiệu lực và chỉ thị thanh toán phù hợp.
10. Không có khoản bị trùng hoặc lô đã được xử lý trước đó.

Người duyệt phải được xem cả tổng quan và chi tiết đủ để hiểu phạm vi chấp thuận. Nếu chính sách yêu cầu kiểm tra từng người thụ hưởng hoặc từng khoản giá trị lớn, chỉ hiển thị tổng tiền lô là chưa đủ.

### Phạm vi của quyết định duyệt

Quyết định duyệt toàn bộ phải gắn với đúng phiên bản lô. Ví dụ:

- Mã lô: PAY-2026-001.
- Phiên bản: 3.
- Số khoản: 120.
- Tổng tiền: 2.450.000.000 VND.
- Tổng phí do chủ lô chịu: 120.000 VND.
- Ngày thực hiện: 20/12/2026.

Người duyệt xác nhận toàn bộ 120 khoản trong phiên bản 3 với tổng tiền và phí nêu trên. Nếu người lập sửa một tài khoản nhận hoặc số tiền sau khi duyệt, quyết định cũ không tự động áp dụng cho dữ liệu đã thay đổi. Phải xác định phạm vi bị ảnh hưởng và yêu cầu duyệt lại theo chính sách.

### Lô được duyệt không có nghĩa thực hiện nguyên khối

Duyệt toàn bộ lô chỉ xác nhận quyền thực hiện danh sách. Khi đến thời điểm chạy, ngân hàng có thể xử lý từng khoản riêng biệt theo khả năng thanh toán và kết quả của kênh. Nếu một khoản bị từ chối do tài khoản nhận đóng, điều đó không tự động làm các khoản khác đã thực hiện trở thành sai, trừ khi hợp đồng hoặc chính sách quy định lô phải thực hiện toàn bộ hoặc không thực hiện khoản nào.

Do đó cần phân biệt:

- **Phạm vi phê duyệt:** toàn bộ lô đã được người có thẩm quyền chấp thuận.
- **Phạm vi thực hiện:** từng khoản được xử lý theo điều kiện tại thời điểm chạy.
- **Quy tắc hoàn tất:** lô được coi là hoàn tất khi các khoản đạt trạng thái kết thúc theo chính sách, kể cả có thể gồm thành công, thất bại và trả lại.

Nếu ngân hàng cung cấp chế độ thực hiện “tất cả hoặc không khoản nào”, điều kiện đó phải được mô tả riêng và có khả năng bảo đảm trong nghiệp vụ thanh toán. Không suy ra tính nguyên tử của thanh toán chỉ từ việc toàn lô được duyệt.

## 3. Duyệt theo nhóm khoản chi

Duyệt theo nhóm cho phép chia một lô thành các tập khoản chi có đặc điểm hoặc trách nhiệm phê duyệt khác nhau. Người duyệt có thể chấp thuận một nhóm mà không chấp thuận nhóm khác, nếu chính sách của khách hàng và ngân hàng cho phép.

### Tiêu chí tạo nhóm

Nhóm có thể được xác định theo:

- Mục đích chi: lương, nhà cung cấp, hoàn tiền, chi phí vận hành.
- Đơn vị/cost center hoặc phòng ban chịu ngân sách.
- Loại người thụ hưởng: nhân viên, nhà cung cấp, đối tác.
- Loại tiền hoặc kênh thanh toán.
- Ngày thực hiện hoặc kỳ thanh toán.
- Mức giá trị và cấp phê duyệt cần thiết.
- Hợp đồng, dự án hoặc nguồn ngân sách.

Tiêu chí nhóm phải rõ và được áp dụng nhất quán. Không được gom các khoản khác loại tiền vào một tổng tiền duy nhất; không thay đổi nhóm sau khi duyệt để né cấp phê duyệt hoặc giới hạn. Một khoản chi phải thuộc đúng một phạm vi xử lý tại thời điểm phê duyệt, trừ khi mô hình được duyệt rõ ràng cho phép nhiều cấp cùng xác nhận.

### Ví dụ chia nhóm

Lô 45.000.000 đồng gồm ba khoản:

| Nhóm | Khoản chi | Số tiền |
|---|---|---:|
| Lương | Nhân viên A | 10.000.000 |
| Lương | Nhân viên B | 15.000.000 |
| Nhà cung cấp | Nhà cung cấp C | 20.000.000 |
| **Tổng lô** | **3 khoản** | **45.000.000** |

Nhóm lương có tổng 25.000.000 đồng; nhóm nhà cung cấp có tổng 20.000.000 đồng. Theo ma trận quyền của doanh nghiệp, trưởng bộ phận nhân sự có thể duyệt nhóm lương, còn giám đốc tài chính duyệt nhóm nhà cung cấp. Nếu quy định yêu cầu giám đốc tài chính duyệt toàn bộ lô hoặc duyệt thêm tổng giá trị, các phê duyệt nhóm không thay thế bước đó.

### Điều kiện để nhóm được duyệt

- Nhóm có mã/định danh và danh sách khoản thuộc nhóm cố định ở phiên bản được duyệt.
- Tổng số khoản, tổng tiền và loại tiền của nhóm được tính đúng.
- Người duyệt có thẩm quyền với mục đích chi, đơn vị và giá trị của nhóm.
- Mỗi khoản trong nhóm đáp ứng điều kiện tối thiểu hoặc có trạng thái ngoại lệ được xử lý rõ.
- Không có khoản đã thuộc nhóm khác hoặc đã được duyệt trong một phiên bản không còn hiệu lực.
- Quyết định duyệt được lưu riêng cho nhóm và liên kết với lô.

### Nhóm được duyệt một phần

Chính sách có thể cho phép duyệt một số khoản trong nhóm và từ chối hoặc giữ các khoản khác. Nếu có chức năng này, đơn vị phê duyệt nhỏ nhất phải là khoản chi; hệ thống phải thể hiện rõ khoản nào được duyệt, khoản nào chưa được duyệt và tổng tiền được chấp thuận. Không ghi trạng thái “nhóm đã duyệt” nếu chỉ một phần khoản trong nhóm được chấp thuận.

Nếu nhóm chỉ hỗ trợ duyệt nguyên nhóm, người duyệt phải chấp thuận hoặc từ chối toàn bộ danh sách nhóm. Các khoản cần chỉnh sửa phải được đưa về trạng thái chờ cập nhật và duyệt lại, không tự bỏ khỏi nhóm sau khi người duyệt xác nhận.

## 4. Chọn mô hình duyệt phù hợp

Ngân hàng và khách hàng doanh nghiệp cần xác định mô hình dựa trên cơ cấu quản trị, giá trị giao dịch và cách quản lý ngân sách.

| Tiêu chí | Duyệt toàn bộ lô | Duyệt theo nhóm |
|---|---|---|
| Phạm vi xác nhận | Toàn bộ danh sách lô | Một nhóm hoặc các nhóm được phân công |
| Người duyệt | Một hoặc nhiều cấp duyệt cho toàn lô | Người duyệt khác nhau theo nhóm/đơn vị/mục đích |
| Phân quyền | Dựa trên tổng lô và quy tắc ký | Dựa trên tổng nhóm, từng khoản và tổng lô nếu chính sách yêu cầu |
| Xử lý nhóm chưa duyệt | Toàn lô chưa đủ điều kiện nếu yêu cầu duyệt toàn bộ | Có thể chờ riêng nhóm chưa duyệt nếu cho phép chạy từng nhóm |
| Thay đổi sau duyệt | Thay đổi phạm vi lô có thể làm mất hiệu lực toàn bộ quyết định | Thay đổi một nhóm có thể yêu cầu duyệt lại nhóm đó và các cấp liên quan |
| Theo dõi | Một trạng thái duyệt cấp lô cùng trạng thái từng khoản | Trạng thái duyệt cấp lô, nhóm và khoản |
| Phù hợp | Lô đồng nhất, một đầu mối chịu trách nhiệm | Lô có nhiều đơn vị, ngân sách hoặc cấp thẩm quyền |

### Điều kiện không nên bỏ qua

Duyệt nhóm không được dùng để chia nhỏ giả tạo một khoản chi lớn nhằm né hạn mức. Nếu một khoản 1 tỷ đồng bị chia thành 10 khoản 100 triệu đồng chỉ để mỗi khoản nằm dưới ngưỡng duyệt, ngân hàng phải áp dụng quy tắc tổng hợp theo khách hàng, nhóm, người thụ hưởng, ngày hoặc mục đích nếu chính sách yêu cầu.

Ngược lại, không nên bắt một người duyệt toàn bộ lô khi thẩm quyền của họ chỉ bao phủ một nhóm. Phải phân biệt quyền duyệt từng khoản, quyền duyệt nhóm, quyền duyệt tổng lô và quyền phê duyệt ngoại lệ.

## 5. Hạn mức và tổng giá trị phải kiểm soát

Một lô có thể vượt hạn mức dù từng khoản riêng lẻ đều nhỏ. Vì vậy phải kiểm tra đồng thời nhiều cấp.

### Các cấp hạn mức

| Cấp kiểm soát | Ví dụ nội dung |
|---|---|
| Hạn mức mỗi khoản | Số tiền tối đa một lệnh mà người lập/người duyệt được phép xử lý |
| Hạn mức mỗi nhóm | Tổng giá trị nhóm mà cấp duyệt được quyền chấp thuận |
| Hạn mức toàn lô | Tổng giá trị lô trong một lần gửi hoặc một ngày |
| Hạn mức tài khoản nguồn | Tổng số tiền được phép chuyển từ tài khoản trong ngày/kỳ |
| Hạn mức người dùng | Giá trị do người lập hoặc người duyệt được phép khởi tạo/chấp thuận |
| Hạn mức kênh | Giới hạn giao dịch theo ngân hàng số, file upload hoặc kênh doanh nghiệp |
| Hạn mức khách hàng/ngày | Tổng mức giao dịch của khách hàng trong kỳ |
| Hạn mức theo loại tiền | Giới hạn riêng cho VND và từng ngoại tệ |
| Hạn mức theo mục đích/đối tượng | Giới hạn riêng cho lương, nhà cung cấp, chuyển quốc tế hoặc loại chi khác |

Các hạn mức có thể được áp dụng đồng thời. Một lô chỉ đủ điều kiện khi tất cả giới hạn liên quan đều được đáp ứng và người duyệt có đủ thẩm quyền.

### Tính tổng tiền lô

Với các khoản cùng loại tiền:

\[
\text{Tổng lô} = \sum_{i=1}^{n} \text{Số tiền khoản chi}_i
\]

Nếu phí do chủ lô chịu:

\[
\text{Tổng cần trích tài khoản nguồn}
= \text{Tổng lô} + \text{Tổng phí chủ lô chịu}
\]

Nếu có nhiều loại tiền, phải tính tổng riêng cho từng loại tiền. Chỉ quy đổi thành một giá trị tương đương khi chính sách hạn mức yêu cầu và đã xác định tỷ giá, thời điểm áp dụng và cách làm tròn.

### Kiểm tra thẩm quyền theo tổng hợp

Ví dụ lô có 20 khoản, mỗi khoản 40.000.000 đồng, tổng lô là 800.000.000 đồng. Người duyệt có hạn mức 100.000.000 đồng cho mỗi khoản nhưng chỉ 500.000.000 đồng cho tổng lô. Dù từng khoản nằm dưới hạn mức riêng, người đó không đủ thẩm quyền duyệt toàn lô 800.000.000 đồng nếu chính sách kiểm tra tổng lô. Cần chuyển cấp duyệt phù hợp hoặc chia phạm vi phê duyệt theo nhóm hợp lệ.

Nếu chia thành hai nhóm 400.000.000 đồng và mỗi người duyệt có thẩm quyền 500.000.000 đồng cho nhóm, vẫn phải kiểm tra xem chính sách có giới hạn tổng lô 800.000.000 đồng hoặc yêu cầu cấp cao hơn duyệt tổng hay không. Không được mặc định việc chia nhóm làm mất hiệu lực hạn mức tổng.

### Tổng tiền cần kiểm tra tại thời điểm duyệt và thực hiện

Tại thời điểm duyệt, hệ thống kiểm tra tổng giá trị theo dữ liệu phiên bản lô và quyền người duyệt. Tại thời điểm thực hiện, phải kiểm tra lại số dư khả dụng, khoản giữ, hạn mức ngày, hạn mức tài khoản và các giao dịch phát sinh sau khi duyệt. Phê duyệt không giữ nguyên số dư hoặc bảo đảm tài khoản sẽ đủ tiền vào ngày chạy, trừ khi sản phẩm có cơ chế dành tiền/đặt trước được quy định.

## 6. Quyền phê duyệt và ma trận thẩm quyền

### Quyền của người lập

Người lập được phép tạo lô, nhập hoặc tải danh sách khoản chi và gửi duyệt trong phạm vi được phân quyền. Quyền lập không tự động bao gồm quyền phê duyệt. Người lập phải chịu trách nhiệm về tính chính xác của danh sách và hồ sơ hỗ trợ.

### Quyền của người duyệt

Người duyệt có thể được cấp quyền theo:

- Tài khoản nguồn hoặc nhóm tài khoản.
- Mục đích chi và đơn vị ngân sách.
- Số tiền từng khoản, tổng nhóm và tổng lô.
- Loại tiền và kênh thanh toán.
- Ngày thực hiện hoặc kỳ thanh toán.
- Quy tắc một chữ ký, hai chữ ký hoặc nhiều cấp.
- Phạm vi được duyệt, từ chối, yêu cầu sửa hoặc trả lại.

Người duyệt phải có quyền trên đúng phạm vi dữ liệu. Một người có quyền duyệt nhóm lương không mặc nhiên có quyền duyệt nhóm nhà cung cấp. Một người có hạn mức 200 triệu đồng mỗi khoản không mặc nhiên có quyền duyệt lô 2 tỷ đồng.

### Quy tắc maker-checker

Nếu chính sách yêu cầu kiểm soát kép, người lập không được tự duyệt lô hoặc nhóm do mình tạo. Với nhiều cấp duyệt, thứ tự và điều kiện hoàn tất phải rõ: ví dụ quản lý bộ phận duyệt nhóm, sau đó giám đốc tài chính duyệt tổng lô. Một phê duyệt ở cấp nhóm không thay thế cấp tổng nếu ma trận quyền yêu cầu cả hai.

### Bảng ma trận minh họa

| Vai trò | Phạm vi | Ví dụ thẩm quyền |
|---|---|---|
| Nhân viên lập lô | Tạo và gửi lô | Không có quyền duyệt |
| Trưởng bộ phận | Nhóm chi của bộ phận | Duyệt nhóm trong hạn mức được giao |
| Kế toán trưởng | Nhóm hoặc toàn lô theo chính sách | Kiểm soát hồ sơ, ngân sách và tổng giá trị |
| Giám đốc tài chính | Tổng lô/ngoại lệ | Duyệt tổng hoặc khoản vượt ngưỡng |
| Người đại diện doanh nghiệp | Chỉ thị thanh toán cuối | Ký theo ủy quyền và điều kiện ngân hàng |

Đây chỉ là ví dụ phân vai. Thẩm quyền thật phải lấy từ hồ sơ khách hàng, giấy ủy quyền, đăng ký dịch vụ và ma trận quyền được ngân hàng phê duyệt.

## 7. Tính toàn vẹn của lô sau khi phê duyệt

Quyết định phê duyệt chỉ có giá trị với dữ liệu đã được người duyệt xem và xác nhận. Nếu nội dung thay đổi sau duyệt, cần xác định quyết định cũ còn áp dụng cho phần nào.

### Những thay đổi ảnh hưởng đến hiệu lực phê duyệt

- Thêm hoặc xóa khoản chi.
- Thay đổi số tiền hoặc loại tiền.
- Thay đổi người thụ hưởng, số tài khoản hoặc ngân hàng nhận.
- Thay đổi tài khoản nguồn.
- Thay đổi ngày thực hiện hoặc lịch chạy.
- Thay đổi mục đích/nội dung có ảnh hưởng đến phân quyền.
- Chuyển khoản chi sang nhóm khác.
- Thay đổi phí hoặc bên chịu phí làm thay đổi tổng trích.
- Thay đổi số khoản hoặc tổng tiền lô.

Các thay đổi này thường yêu cầu tạo phiên bản mới và duyệt lại phần bị ảnh hưởng. Nếu thay đổi làm ảnh hưởng tổng lô, hạn mức hoặc thứ tự phê duyệt, có thể phải duyệt lại toàn bộ lô.

### Thay đổi không ảnh hưởng đến quyết định

Một số thông tin hiển thị hoặc ghi chú nội bộ có thể được sửa mà không thay đổi nội dung thanh toán, nếu chính sách cho phép. Tuy nhiên, phải xác định rõ trường nào được sửa sau duyệt, ai được sửa và có cần lưu lịch sử. Không coi mọi chỉnh sửa đều vô hại.

### Hủy hoặc thay thế khoản đã duyệt

Nếu cần bỏ một khoản khỏi lô sau khi duyệt nhưng trước khi thực hiện, phải ghi nhận yêu cầu hủy, người yêu cầu, người duyệt hủy và trạng thái khoản. Nếu khoản đã ghi Nợ hoặc đã gửi qua kênh, không thể xóa khỏi lô như một dòng nháp; phải xử lý theo quy trình hủy/thu hồi/hoàn riêng.

### Phiên bản và lịch sử duyệt

Mỗi quyết định cần lưu:

- Mã lô, mã nhóm và phiên bản.
- Danh sách khoản và tổng tiền tại thời điểm duyệt.
- Người lập, người duyệt, vai trò và thời điểm.
- Quyết định duyệt/từ chối/yêu cầu sửa.
- Lý do và bằng chứng kèm theo.
- Các thay đổi sau duyệt và phạm vi phải duyệt lại.

Không ghi đè lịch sử phê duyệt cũ bằng quyết định mới. Khi người duyệt xem lại, phải biết phiên bản nào đã được chấp thuận và phiên bản nào đang chờ.

## 8. Quy trình duyệt toàn bộ lô

1. Người lập tạo lô và nhập danh sách khoản chi.
2. Hệ thống kiểm tra cấu trúc, số khoản, tổng tiền, loại tiền, trùng lặp và dữ liệu người thụ hưởng.
3. Hệ thống kiểm tra quyền của người lập và tài khoản nguồn.
4. Lô được đưa vào trạng thái chờ duyệt với mã và phiên bản.
5. Người duyệt xem tổng quan và chi tiết, kiểm tra tổng tiền và các điều kiện thẩm quyền.
6. Người duyệt xác nhận toàn bộ phiên bản hoặc từ chối/yêu cầu sửa.
7. Nếu cần nhiều cấp duyệt, lô tiếp tục theo đúng thứ tự và phạm vi.
8. Khi đủ phê duyệt, lô chuyển sang đã duyệt/chờ ngày thực hiện.
9. Đến thời điểm chạy, ngân hàng kiểm tra lại điều kiện từng khoản và điều kiện tổng hợp.
10. Thực hiện từng khoản theo chính sách, cập nhật trạng thái và bút toán.
11. Đối soát tổng lô với kết quả từng khoản, phí và khoản trả lại.

Nếu có một khoản lỗi dữ liệu trước khi duyệt, chính sách có thể yêu cầu sửa toàn lô hoặc loại khoản đó trước khi gửi duyệt. Người duyệt phải nhìn thấy danh sách cuối cùng; không tự loại khoản sau khi người duyệt đã xác nhận.

## 9. Quy trình duyệt theo nhóm khoản chi

1. Người lập tạo lô và xác định các nhóm theo tiêu chí đã đăng ký.
2. Hệ thống kiểm tra mỗi khoản thuộc đúng nhóm, không bị trùng hoặc bỏ sót.
3. Tính số khoản, tổng tiền, loại tiền và phí của từng nhóm; đồng thời tính tổng lô.
4. Xác định người duyệt theo mục đích, đơn vị, giá trị và ma trận quyền.
5. Gửi từng nhóm tới người duyệt phù hợp; lô thể hiện nhóm nào chờ, đã duyệt hoặc bị từ chối.
6. Người duyệt xem danh sách chi tiết của nhóm và xác nhận đúng phiên bản.
7. Nếu chính sách yêu cầu duyệt tổng lô, sau khi các nhóm đủ điều kiện, chuyển lô tới cấp duyệt tổng.
8. Chỉ nhóm đủ phê duyệt mới được chuyển sang chờ thực hiện nếu chính sách cho phép thực hiện từng nhóm.
9. Đến ngày chạy, kiểm tra lại số dư, hạn mức và điều kiện từng khoản.
10. Cập nhật trạng thái thực hiện theo nhóm và từng khoản; đối soát các khoản thành công, thất bại hoặc trả lại.

### Khi một nhóm chưa được duyệt

Có hai cách chính sách thường gặp:

- **Chờ đủ tất cả nhóm:** lô chỉ được đưa vào thực hiện khi mọi nhóm bắt buộc đã duyệt.
- **Cho phép thực hiện nhóm đã duyệt:** nhóm đủ điều kiện có thể chạy riêng; nhóm chưa duyệt tiếp tục chờ hoặc bị từ chối.

Phải xác định cách nào áp dụng cho từng sản phẩm/khách hàng. Không tự động chạy nhóm đã duyệt nếu hợp đồng hoặc chỉ thị yêu cầu toàn lô phải được duyệt đầy đủ.

### Khi một nhóm bị từ chối

Nhóm bị từ chối cần có lý do và hướng xử lý. Tùy chính sách, nhóm có thể được sửa và gửi duyệt lại, hủy khỏi lô hoặc khiến toàn lô dừng. Không chuyển nhóm bị từ chối thành đã duyệt chỉ bằng cách đổi trạng thái thủ công.

## 10. Từ phê duyệt đến thực hiện lệnh

Phê duyệt xác nhận khách hàng cho phép ngân hàng thực hiện các khoản chi trong phạm vi đã duyệt. Việc ghi Nợ chỉ xảy ra khi đến bước thực hiện theo điều khoản dịch vụ.

### Kiểm tra lại tại thời điểm chạy

Trước khi ghi Nợ từng khoản, ngân hàng cần kiểm tra:

- Lô và khoản vẫn ở trạng thái được phép thực hiện.
- Phê duyệt còn hiệu lực và không bị thu hồi.
- Ngày thực hiện đã đến và chưa quá hạn.
- Tài khoản nguồn còn hoạt động và được phép chuyển tiền.
- Số dư khả dụng đủ cho số tiền và phí theo cách thu.
- Hạn mức tài khoản, người dùng, ngày và kênh còn đủ.
- Tài khoản nhận và thông tin người thụ hưởng còn hợp lệ theo quy tắc.
- Khoản chưa được thực hiện trước đó.
- Không có yêu cầu hủy, phong tỏa hoặc hạn chế mới có hiệu lực.

Phê duyệt ở ngày trước không bảo đảm tài khoản còn đủ số dư vào ngày chạy. Nếu khách hàng có thể chọn giữ tiền trước, phải thể hiện rõ khoản giữ và thời điểm giải phóng; nếu không có cơ chế giữ, kiểm tra số dư tại ngày thực hiện.

### Ghi Nợ theo khoản

Trong mô hình xử lý từng khoản, mỗi khoản thành công có bút toán Nợ tài khoản nguồn và Có tài khoản thanh toán/clearing hoặc tài khoản đối ứng theo kênh. Khi người nhận được ghi Có, bút toán đối ứng hoàn tất theo cơ chế thanh toán.

Ví dụ lô có ba khoản 10, 15 và 20 triệu đồng. Nếu khoản 10 và 20 triệu được thực hiện, khoản 15 triệu bị từ chối trước ghi Nợ:

- Tài khoản nguồn giảm 30 triệu đồng cộng phí của hai khoản thành công nếu chủ lô chịu phí.
- Không ghi Nợ khoản 15 triệu bị từ chối.
- Lô có trạng thái thực hiện một phần; kết quả từng khoản phải được lưu riêng.
- Tổng số tiền chưa thực hiện phải được giải thích bằng khoản 15 triệu đang chờ, bị từ chối hoặc được đưa vào lần chạy sau theo chỉ thị.

Không ghi Nợ toàn bộ tổng lô chỉ vì người duyệt đã phê duyệt tổng tiền, trừ khi sản phẩm có cơ chế thu tiền/đặt trước riêng và chứng từ thể hiện rõ.

### Giữ tiền cho lô

Nếu sản phẩm cho phép dành trước tổng tiền:

- Xác định tổng tiền cần giữ gồm các khoản được phép thực hiện và phí nếu áp dụng.
- Kiểm tra số dư khả dụng và hạn mức tại thời điểm giữ.
- Ghi nhận khoản giữ ở cấp lô hoặc nhóm và liên kết tới các khoản.
- Khi từng khoản được ghi Nợ, chuyển phần giữ tương ứng thành ghi Nợ, không giảm khả dụng lần hai.
- Khi khoản bị hủy/thất bại, giải phóng phần giữ tương ứng đúng một lần.
- Khi lô kết thúc, giải phóng phần giữ còn dư.

Nếu chỉ giữ tiền theo tổng lô nhưng sau đó một số khoản bị hủy, phần giữ thừa phải được giải phóng và đối soát. Không để khoản giữ của lô đã kết thúc tiếp tục làm giảm số dư khả dụng.

## 11. Xử lý lỗi và thực hiện một phần

Lô có thể có nhiều khoản với kết quả khác nhau. Ngân hàng cần xác định chính sách thực hiện phần thành công và cách xử lý phần thất bại trước khi khách hàng gửi lô.

### Lỗi trước khi phê duyệt

Nếu thiếu trường bắt buộc, tổng tiền không khớp, tài khoản nhận sai định dạng hoặc nhóm không hợp lệ, lô/khoản phải được trả về để sửa. Không đưa dữ liệu chưa hoàn chỉnh vào quyết định duyệt.

### Lỗi sau phê duyệt nhưng trước ngày chạy

Nếu tài khoản nhận đóng, quyền bị thu hồi hoặc khách hàng hủy một khoản trước khi chạy, cần xác định khoản đó còn nằm trong phạm vi duyệt không. Nếu sửa dữ liệu thanh toán, phải duyệt lại phần bị ảnh hưởng. Nếu hủy khoản, ghi nhận trạng thái và cập nhật tổng lô/nhóm.

### Một khoản thất bại khi các khoản khác thành công

Các nguyên nhân có thể gồm tài khoản nhận không tồn tại, người thụ hưởng không hợp lệ, thiếu số dư, vượt hạn mức, tài khoản nguồn bị hạn chế hoặc kênh thanh toán từ chối. Kết quả từng khoản phải được lưu với mã lỗi và số tiền.

Nếu chính sách cho phép thực hiện một phần, các khoản đủ điều kiện tiếp tục; khoản lỗi được giữ lại hoặc trả về xử lý. Nếu chính sách yêu cầu tất cả hoặc không khoản nào, phải dừng trước khi phát sinh ghi Nợ hoặc áp dụng cơ chế hoàn tác được thiết kế và phê duyệt. Không giả định có thể hoàn tác một khoản đã thanh toán không thể thu hồi.

### Lô có nhiều ngày thực hiện

Nếu các khoản trong lô có ngày đến hạn khác nhau, trạng thái phê duyệt cần gắn với từng lịch. Một khoản đến ngày chạy hôm nay không được dùng phê duyệt đã hết hiệu lực hoặc đã bị thu hồi. Hệ thống cần kiểm tra hạn mức và số dư tại từng ngày thực hiện, không chỉ tại ngày lập lô.

### Từ chối một nhóm

Nếu một nhóm bị từ chối, các nhóm khác chỉ được chạy khi chính sách cho phép độc lập. Nếu tổng lô yêu cầu cấp duyệt chung, việc từ chối nhóm có thể làm lô chưa đủ điều kiện. Trạng thái lô phải thể hiện rõ nhóm nào đã duyệt, nhóm nào bị từ chối và nhóm nào có thể tiếp tục.

## 12. Phân biệt retry một lô với hai lô hoặc hai khoản chi hợp lệ

Một lô hoặc một khoản chi có thể được gửi lại khi người lập không nhận được phản hồi. Retry không được tạo thêm nghĩa vụ thanh toán. Tuy nhiên, hai lô riêng hoặc hai khoản chi riêng có cùng số tiền vẫn có thể là chỉ thị hợp lệ nếu được khách hàng xác nhận độc lập.

### Gửi lại cùng một lô

Doanh nghiệp gửi lô PAY-001 gồm 100 khoản, tổng 500.000.000 đồng. Ngân hàng đã tiếp nhận và xử lý 60 khoản, nhưng phản hồi tổng hợp bị timeout. Người lập bấm gửi lại cùng lô.

Hệ thống phải nhận diện cùng mã lô và phiên bản, trả trạng thái hiện tại của lô và từng khoản. Không tạo lô mới, không ghi Nợ lại 60 khoản đã thực hiện và không gửi lại các khoản đang chờ như những chỉ thị mới. Các khoản chưa thực hiện tiếp tục được xử lý theo trạng thái và quy tắc của lô gốc.

### Hai lô riêng biệt

Doanh nghiệp gửi lô PAY-001 để thanh toán kỳ lương tháng 11 và lô PAY-002 để thanh toán thưởng cuối năm. Hai lô có mã riêng, hai phiên bản và hai lần xác nhận độc lập. Dù có thể có một số người nhận trùng nhau và cùng tài khoản nguồn, đây là hai lô hợp lệ nếu cả hai đáp ứng quyền và hạn mức.

### Hai khoản chi riêng trong cùng một lô

Doanh nghiệp có thể thanh toán hai hóa đơn khác nhau cho cùng một nhà cung cấp, mỗi khoản 50.000.000 đồng. Hai dòng có mã khoản riêng, tham chiếu hóa đơn riêng và được xác nhận riêng. Nếu cả hai đều hợp lệ, ngân hàng thực hiện hai lần ghi Nợ 50.000.000 đồng. Không tự gộp chỉ vì cùng người thụ hưởng và số tiền.

| Dấu hiệu | Retry cùng lô/khoản | Hai lô hoặc hai khoản hợp lệ |
|---|---|---|
| Ý chí khách hàng | Một lần xác nhận, gửi lại do timeout/mất phản hồi | Hai lần xác nhận độc lập |
| Mã nhận diện | Cùng mã lô/khoản và phiên bản hoặc có liên kết retry rõ | Hai mã lô/khoản độc lập |
| Phê duyệt | Dùng kết quả duyệt của phiên bản gốc nếu còn hiệu lực | Cần phê duyệt riêng theo phạm vi từng chỉ thị |
| Ghi Nợ | Không lặp khoản đã ghi Nợ | Mỗi khoản được ghi Nợ một lần nếu hợp lệ |
| Đối soát | Tra cứu trạng thái từng khoản trong lô gốc | Đối chiếu hai lệnh riêng và hai bộ bút toán |

### Mã nhận diện cần duy trì

- Mã lô duy nhất.
- Phiên bản lô.
- Mã nhóm và phiên bản nhóm nếu nhóm được điều chỉnh độc lập.
- Mã khoản chi duy nhất trong lô.
- Mã giao dịch thanh toán phát sinh khi thực hiện.
- Mã tham chiếu của kênh thanh toán.

Retry phải giữ nguyên nhận diện nghiệp vụ của lô/khoản gốc. Nếu một kênh tạo mã truyền tin mới, phải có quan hệ tham chiếu để ngân hàng biết đó là thông điệp lặp. Không sử dụng mã lô mới để thử lại một lô chưa rõ kết quả.

## 13. Giao dịch chưa rõ kết quả và đối soát lô

Khi xử lý lô, phản hồi có thể bị mất sau khi một số khoản đã ghi Nợ hoặc thanh toán. Vì vậy phải đối soát theo từng khoản, không chỉ dựa vào trạng thái tổng của lô.

### Trạng thái ở cấp lô, nhóm và khoản

| Cấp | Trạng thái ví dụ | Ý nghĩa |
|---|---|---|
| Lô | Nháp, chờ duyệt, đã duyệt, chờ chạy, đang chạy, thực hiện một phần, hoàn tất, hủy | Tiến độ tổng |
| Nhóm | Chờ duyệt, đã duyệt, bị từ chối, chờ chạy, thực hiện một phần, hoàn tất | Tiến độ nhóm và phạm vi quyền |
| Khoản chi | Chờ duyệt, đã duyệt, chờ ngày chạy, đã giữ tiền, đã ghi Nợ, đã gửi, thành công, thất bại, trả lại, chưa rõ | Kết quả tài chính riêng |

Không đổi toàn bộ lô thành “thành công” nếu mới có một số khoản thành công. Có thể dùng trạng thái tổng “thực hiện một phần” và hiển thị số khoản thành công, thất bại, đang chờ cùng tổng tiền từng nhóm.

### Khi đã ghi Nợ nhưng chưa có kết quả cuối

Đối với từng khoản, tra cứu:

- Mã lô, phiên bản, mã nhóm và mã khoản chi.
- Mã giao dịch nội bộ và mã tham chiếu thanh toán.
- Tài khoản nguồn, tài khoản nhận, số tiền và phí.
- Thời điểm giữ tiền, ghi Nợ, gửi lệnh và nhận phản hồi.
- Trạng thái của ngân hàng nhận/kênh thanh toán.
- Bút toán đối ứng, tài khoản chuyển chờ và số dư còn lại.

Không chạy lại toàn bộ lô chỉ vì một khoản chưa rõ kết quả. Phải tra cứu khoản gốc và chỉ tiếp tục các khoản chưa được thực hiện theo chính sách.

### Đối soát cấp lô

Cuối kỳ hoặc cuối ngày, đối chiếu:

- Tổng số khoản trong phiên bản lô được duyệt.
- Tổng số khoản thuộc từng nhóm và trạng thái phê duyệt.
- Tổng tiền theo từng loại tiền và phí.
- Tổng số tiền đã ghi Nợ, đang giữ, chưa ghi Nợ và đã hoàn.
- Tổng số khoản thành công, thất bại, trả lại và chưa rõ kết quả.
- Số tiền ghi Có/được thanh toán cho người thụ hưởng theo từng khoản.
- Số dư tài khoản nguồn và tài khoản chờ.
- Những khoản bị hủy, sửa hoặc thay thế sau khi duyệt.

### Bảng đối soát ví dụ

Giả sử lô có ba khoản 10, 15 và 20 triệu đồng. Khoản 10 và 20 triệu thành công; khoản 15 triệu bị từ chối trước ghi Nợ:

| Khoản | Số tiền | Trạng thái | Ghi Nợ nguồn | Kết quả |
|---|---:|---|---:|---|
| A | 10.000.000 | Thành công | 10.000.000 | Đã thanh toán |
| B | 15.000.000 | Bị từ chối | 0 | Không trừ tiền |
| C | 20.000.000 | Thành công | 20.000.000 | Đã thanh toán |
| **Tổng** | **45.000.000** | **Thực hiện một phần** | **30.000.000** | **Còn 15.000.000 chưa thực hiện** |

Nếu chủ lô chịu phí, phải cộng phí thực tế của A và C vào tổng ghi Nợ. Phần 15 triệu của B không được coi là tiền đã chi; nếu có khoản giữ trước, cần xác nhận đã giải phóng. Không bù khoản B vào số tiền của A hoặc C để báo cáo tổng tiền khớp.

### Đối soát khoản trả lại

Nếu một khoản đã ghi Nợ và chuyển đi nhưng ngân hàng nhận trả lại, cần ghi nhận giao dịch trả lại riêng và liên kết mã khoản gốc. Chỉ khi tiền trả về được xác nhận và bút toán hoàn cho tài khoản nguồn được ghi nhận, khoản đó mới được coi là đã hoàn. Không đánh dấu lô hoàn tất chỉ vì đã gửi yêu cầu trả lại.

## 14. Xử lý lịch thực hiện và hiệu lực phê duyệt

Lô theo lịch có thể được duyệt trước ngày thực hiện. Thời hạn hiệu lực của phê duyệt phải đủ bao phủ lịch chạy và không bị thay đổi ngoài quy tắc.

### Duyệt trước ngày chạy

Khi duyệt, người duyệt xác nhận danh sách, tổng tiền, nhóm và ngày thực hiện. Nếu lô có nhiều ngày chạy, cần xác định phê duyệt bao phủ toàn bộ lịch hay từng ngày/nhóm. Không dùng một phê duyệt cho các khoản phát sinh sau ngày hoặc ngoài phạm vi đã xem.

### Phê duyệt hết hiệu lực

Nếu phê duyệt hết hiệu lực trước ngày chạy, lô phải chuyển về chờ duyệt hoặc yêu cầu xác nhận lại. Không tự động thực hiện chỉ vì lô từng được duyệt. Nếu người duyệt bị thu hồi quyền, phải áp dụng thời điểm hiệu lực của việc thu hồi theo chính sách và xác định các lệnh đã được chấp nhận trước đó.

### Thay đổi lịch

Thay đổi ngày chạy có thể ảnh hưởng số dư, hạn mức ngày, tỷ giá, phí, thời hạn chứng từ và quyền phê duyệt. Nếu thay đổi làm vượt phạm vi quyết định cũ, phải duyệt lại. Lịch sử cần lưu ngày cũ, ngày mới, người thay đổi và người duyệt.

### Lệnh định kỳ được sinh thành lô mới

Nếu hệ thống tự sinh lô từ lịch định kỳ, mỗi lần chạy cần có mã lô hoặc kỳ thực hiện riêng, liên kết với cấu hình lịch gốc. Phê duyệt cấu hình định kỳ không mặc nhiên thay thế phê duyệt từng lô nếu chính sách yêu cầu duyệt từng kỳ. Không dùng lại mã giao dịch của kỳ trước.

## 15. Khi tải giao dịch tăng cao

Lô lớn có thể chứa hàng trăm hoặc hàng nghìn khoản, nhiều nhóm, nhiều cấp duyệt và nhiều ngày thực hiện. Ngân hàng cần đặt mục tiêu độ trễ riêng cho tải lô, kiểm tra dữ liệu, tính tổng, duyệt toàn lô, duyệt nhóm, thực hiện từng khoản và đối soát. Theo dõi p95/p99, số khoản mỗi lô, thời gian chờ duyệt, tỷ lệ lỗi dữ liệu, tỷ lệ thực hiện thành công, số khoản chưa rõ kết quả và tuổi tài khoản chờ.

Các yêu cầu nghiệp vụ cần giữ trong mọi mức tải:

- Tổng số khoản và tổng tiền phải khớp chi tiết trước khi duyệt.
- Mỗi quyết định duyệt phải gắn với đúng mã lô/nhóm, phiên bản và phạm vi khoản.
- Hạn mức phải kiểm tra ở cấp khoản, nhóm, lô, tài khoản nguồn và khách hàng theo chính sách.
- Không chia nhóm hoặc chia lô để né cấp phê duyệt.
- Sửa dữ liệu trọng yếu sau duyệt phải làm mất hiệu lực phê duyệt của phạm vi bị ảnh hưởng.
- Kiểm tra số dư và hạn mức tại ngày thực hiện, kể cả khi lô đã duyệt từ trước.
- Mỗi khoản chỉ được ghi Nợ và thanh toán tối đa một lần cho cùng chỉ thị.
- Retry cùng lô phải tra cứu trạng thái từng khoản; không chạy lại các khoản đã thành công.
- Hai lô hoặc hai khoản riêng được khách hàng xác nhận phải được xử lý độc lập.
- Lô thực hiện một phần phải thể hiện chính xác số khoản và số tiền ở từng trạng thái.
- Khoản chờ, khoản giữ và khoản trả lại phải có mã tham chiếu, người phụ trách và thời hạn.
- Đối soát cuối ngày phải truy vết được từ lô đến nhóm, khoản, bút toán và kết quả thanh toán.

Tốc độ xử lý lô không được đánh đổi bằng việc bỏ kiểm tra thẩm quyền hoặc cho phép các khoản đồng thời sử dụng cùng số dư. Nếu một lô lớn mất thời gian, ngân hàng phải cho phép tra cứu tiến độ theo từng khoản và nhóm. Trạng thái tổng cần được cập nhật theo kết quả thực tế, không chuyển thành hoàn tất chỉ để phản hồi nhanh.

## 16. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra phạm vi phê duyệt, hạn mức, tính toàn vẹn phiên bản, thực hiện và đối soát. Ngưỡng giá trị, số cấp duyệt, hiệu lực phê duyệt và quy tắc thực hiện một phần phải lấy từ ma trận quyền và hợp đồng dịch vụ đã được ngân hàng chấp thuận.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BAT-01 | Tạo lô có nhiều khoản chi | Có mã lô, phiên bản, tổng số khoản, tổng tiền và danh sách chi tiết |
| BAT-02 | Tổng lô được tính từ các khoản cùng loại tiền | Tổng khớp chính xác với tổng các dòng chi tiết |
| BAT-03 | Lô có nhiều loại tiền | Tính tổng riêng từng loại; chỉ quy đổi khi có tỷ giá và quy tắc được duyệt |
| BAT-04 | Duyệt toàn bộ lô | Quyết định gắn với đúng mã lô, phiên bản, số khoản, tổng tiền và ngày thực hiện |
| BAT-05 | Một khoản trong lô thiếu dữ liệu bắt buộc trước duyệt | Không cho duyệt toàn lô cho đến khi sửa hoặc xử lý khoản theo chính sách |
| BAT-06 | Duyệt theo nhóm | Mỗi nhóm có mã, danh sách khoản, tổng tiền và người duyệt đúng thẩm quyền |
| BAT-07 | Một nhóm chưa được duyệt | Lô chờ đủ nhóm hoặc chỉ nhóm đã duyệt được chạy theo chính sách đã cấu hình |
| BAT-08 | Một nhóm bị từ chối | Ghi lý do và trạng thái; không tự đánh dấu nhóm là đã duyệt |
| BAT-09 | Một nhóm chỉ được duyệt một phần khoản | Hiển thị rõ khoản được duyệt/chưa duyệt; tổng tiền duyệt tính theo phần được chấp thuận |
| BAT-10 | Người duyệt có hạn mức mỗi khoản nhưng tổng lô vượt thẩm quyền | Không cho duyệt tổng lô nếu chính sách kiểm tra tổng |
| BAT-11 | Tổng nhóm vượt hạn mức người duyệt nhóm | Chuyển cấp phù hợp hoặc từ chối; không dựa riêng hạn mức từng khoản |
| BAT-12 | Chia một khoản lớn thành nhiều nhóm để né hạn mức | Áp dụng quy tắc tổng hợp và không cho né cấp phê duyệt |
| BAT-13 | Phí do chủ lô chịu | Tổng cần trích bao gồm tiền chuyển và phí hợp lệ |
| BAT-14 | Phí do người thụ hưởng chịu | Số tiền người gửi bị trừ và số tiền người nhận được xác định theo đúng thỏa thuận |
| BAT-15 | Người lập tự duyệt lô trong trường hợp yêu cầu maker-checker | Từ chối thao tác hoặc yêu cầu người duyệt độc lập |
| BAT-16 | Sửa số tiền sau khi duyệt | Tạo phiên bản mới và yêu cầu duyệt lại phạm vi bị ảnh hưởng |
| BAT-17 | Sửa tài khoản người thụ hưởng sau khi duyệt | Phê duyệt cũ không áp dụng cho dữ liệu đích mới nếu chính sách yêu cầu duyệt lại |
| BAT-18 | Thêm/xóa khoản sau khi duyệt toàn lô | Xác định lại tổng và yêu cầu duyệt lại theo phạm vi ảnh hưởng |
| BAT-19 | Chuyển khoản chi sang nhóm khác sau duyệt | Hủy hiệu lực duyệt liên quan và định tuyến lại đúng người duyệt |
| BAT-20 | Phê duyệt hết hiệu lực trước ngày chạy | Không thực hiện; yêu cầu duyệt lại hoặc xác nhận theo chính sách |
| BAT-21 | Lô đã duyệt nhưng tài khoản nguồn thiếu số dư vào ngày chạy | Không ghi Nợ vượt khả năng; xử lý khoản/lô theo quy tắc |
| BAT-22 | Tài khoản nguồn bị phong tỏa sau khi duyệt | Kiểm tra lại tại ngày chạy; dừng phần bị ảnh hưởng theo căn cứ |
| BAT-23 | Một khoản thất bại trước ghi Nợ, các khoản khác thành công | Cập nhật thực hiện một phần; không ghi Nợ khoản thất bại |
| BAT-24 | Một khoản đã ghi Nợ nhưng chưa có kết quả thanh toán | Giữ trạng thái chưa rõ; không chạy lại khoản đó bằng mã mới |
| BAT-25 | Lô được gửi lại cùng mã và phiên bản sau timeout | Trả trạng thái từng khoản của lô gốc; không ghi Nợ lại khoản đã thực hiện |
| BAT-26 | Hai lô riêng được khách hàng xác nhận độc lập | Xử lý hai lô riêng, kiểm tra hạn mức và ghi nhận từng bộ bút toán |
| BAT-27 | Hai khoản riêng cùng người thụ hưởng và cùng số tiền trong một lô | Thực hiện riêng nếu có hai chỉ thị hợp lệ; không tự gộp |
| BAT-28 | Lô có khoản được giữ tiền trước | Theo dõi khoản giữ theo lô/khoản; chuyển thành ghi Nợ hoặc giải phóng đúng một lần |
| BAT-29 | Một nhóm được duyệt nhưng chính sách yêu cầu duyệt tổng lô | Không chạy nhóm trước khi cấp duyệt tổng hoàn tất |
| BAT-30 | Chính sách cho phép chạy nhóm đã duyệt độc lập | Chỉ chạy nhóm đủ phê duyệt; nhóm khác tiếp tục chờ |
| BAT-31 | Đối soát cuối ngày | Tổng lô được giải thích bằng khoản thành công, thất bại, chờ, trả lại và khoản giữ còn tồn |
| BAT-32 | Lô thực hiện một phần | Trạng thái tổng và trạng thái từng nhóm/khoản phản ánh đúng số lượng và số tiền |
| BAT-33 | Khoản bị trả lại sau khi đã ghi Nợ | Ghi nhận trả lại riêng, hoàn tài khoản nguồn đúng một lần và liên kết mã khoản gốc |
| BAT-34 | Tải cao gây timeout khi chạy lô | Tra cứu mã lô/phiên bản và từng khoản; retry không tạo bút toán trùng |
| BAT-35 | Nhiều lệnh đồng thời sử dụng cùng tài khoản nguồn | Tổng số tiền được chấp nhận không vượt số dư khả dụng và hạn mức còn lại |
| BAT-36 | Lô có nhiều ngày thực hiện | Kiểm tra hiệu lực duyệt, số dư và hạn mức tại từng ngày; không dùng phê duyệt hết hạn |

Một ca nghiệm thu phải kiểm tra đồng thời dữ liệu cấp lô, nhóm và khoản; quyền người lập/người duyệt; tổng tiền và phí; phiên bản; hiệu lực phê duyệt; số dư khả dụng; hạn mức; thời điểm ghi Nợ; kết quả thanh toán; khoản giữ/chờ; và đối soát cuối ngày. Chỉ kiểm tra trạng thái “lô đã duyệt” là chưa đủ để xác nhận các khoản được phép thực hiện.

## 17. Những lỗi nghiệp vụ cần tránh

- Coi duyệt toàn bộ lô là bảo đảm tất cả khoản đã ghi Nợ hoặc đã thanh toán.
- Coi duyệt theo nhóm là quyền bỏ qua phê duyệt tổng lô khi chính sách vẫn yêu cầu.
- Chỉ kiểm tra hạn mức từng khoản mà không kiểm tra tổng nhóm, tổng lô và hạn mức tài khoản.
- Chia nhóm hoặc chia lô để né thẩm quyền.
- Không gắn phê duyệt với phiên bản và danh sách khoản đã được xem.
- Cho phép thay đổi tài khoản nhận, số tiền hoặc ngày chạy sau duyệt mà không yêu cầu duyệt lại.
- Gộp hai khoản chi riêng chỉ vì cùng người nhận và số tiền.
- Ghi Nợ lại khoản đã thực hiện khi retry toàn bộ lô.
- Đánh dấu cả lô thành công khi mới có một phần khoản thành công.
- Giải phóng hoặc chuyển khoản giữ nhiều lần.
- Chạy nhóm đã duyệt khi chính sách yêu cầu chờ tất cả nhóm hoặc cấp duyệt tổng.
- Dùng phê duyệt cũ cho lô định kỳ mới khi phạm vi hoặc hiệu lực không còn phù hợp.
- Bù chéo số tiền giữa các khoản để làm khớp tổng lô.
- Đóng lô khi còn khoản chưa rõ kết quả hoặc khoản trả lại chưa hoàn tất.

Duyệt toàn bộ lô phù hợp khi một quyết định cần bao phủ toàn bộ danh sách; duyệt theo nhóm phù hợp khi trách nhiệm và thẩm quyền được phân chia rõ. Dù chọn mô hình nào, ngân hàng phải xác định chính xác khoản nào được duyệt, bởi ai, theo phiên bản nào, trong hạn mức nào và có thể thực hiện vào thời điểm nào. Sau khi chạy, từng khoản phải có trạng thái, bút toán và kết quả thanh toán riêng để lô có thể đối soát đầy đủ.
