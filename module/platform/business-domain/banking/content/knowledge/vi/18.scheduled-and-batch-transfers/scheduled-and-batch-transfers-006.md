# Lô chi lương và thông tin của từng người nhận

## 1. Bản chất nghiệp vụ của lô chi lương

Lô chi lương là một chỉ thị thanh toán gồm nhiều khoản chuyển tiền riêng, thường được doanh nghiệp gửi ngân hàng để trả lương hoặc khoản thu nhập định kỳ cho nhân viên. Ngân hàng tiếp nhận một bộ hồ sơ chung của lô, đồng thời phải kiểm tra, phê duyệt, thực hiện và trả kết quả cho từng người nhận.

Một lô có hai lớp dữ liệu cần quản lý riêng:

- **Thông tin cấp lô:** doanh nghiệp trả lương, tài khoản nguồn, kỳ lương, ngày thực hiện, loại tiền, tổng số người nhận, tổng số tiền, cách chịu phí, người lập và người phê duyệt.
- **Thông tin từng người nhận:** mã nhân viên/tham chiếu, tên người hưởng, ngân hàng và tài khoản nhận, số tiền ròng được chuyển, nội dung thanh toán, trạng thái và kết quả riêng.

Lô là phương thức gom nhiều chỉ thị để quản lý và gửi thuận tiện. Lô không làm cho mọi khoản thanh toán trở thành một giao dịch duy nhất. Mỗi người nhận vẫn có một khoản thanh toán riêng, có thể được chấp nhận, từ chối, hoàn trả hoặc tra soát độc lập theo quy tắc sản phẩm.

Ngân hàng phải trả lời được:

1. Doanh nghiệp nào gửi lô và ai có quyền lập/phê duyệt?
2. Tổng số tiền trên phần đầu lô có khớp tổng các khoản của từng người nhận không?
3. Mỗi người nhận có đủ thông tin để ngân hàng định tuyến và ghi Có đúng tài khoản không?
4. Tài khoản nguồn có đủ số dư khả dụng và hạn mức cho toàn bộ khoản được chấp nhận không?
5. Lô được xử lý toàn bộ hoặc một phần theo chính sách nào?
6. Mỗi khoản thanh toán đang ở trạng thái nào và đã có bằng chứng gửi/ghi Có chưa?
7. Khi một khoản thất bại, khoản tiền và phí của riêng khoản đó được giải phóng hoặc hoàn trả ra sao?
8. Báo cáo kết quả có bảo vệ thông tin lương của từng nhân viên không?

Lô chi lương thường chứa dữ liệu nhạy cảm về thu nhập và tài khoản cá nhân. Ngân hàng chỉ cần nhận và hiển thị những trường cần thiết để thực hiện, kiểm soát và đối soát thanh toán; không nên yêu cầu hoặc phát tán toàn bộ bảng tính lương nếu các khoản khấu trừ, thuế và thông tin nhân sự không cần cho giao dịch ngân hàng.

## 2. Cấu trúc hồ sơ lô và từng khoản thanh toán

### 2.1. Phần đầu lô

Phần đầu lô (batch header) mô tả nghĩa vụ thanh toán chung:

| Trường | Ý nghĩa nghiệp vụ |
|---|---|
| Mã lô | Mã duy nhất để tra cứu và chống xử lý trùng |
| Doanh nghiệp trả lương | Tên, CIF và chủ thể sở hữu tài khoản nguồn |
| Tài khoản nguồn | Tài khoản bị ghi Nợ khi thực hiện lô |
| Kỳ lương | Tháng/kỳ thu nhập mà lô chi trả |
| Ngày lập | Ngày doanh nghiệp tạo lô |
| Ngày gửi ngân hàng | Ngày ngân hàng tiếp nhận hồ sơ |
| Ngày thực hiện | Ngày yêu cầu chuyển tiền cho từng người nhận |
| Loại tiền | Loại tiền thống nhất của lô hoặc quy tắc xử lý nếu lô nhiều loại tiền được hỗ trợ |
| Số lượng khoản | Tổng số bản ghi người nhận trong lô |
| Tổng tiền lương chuyển | Tổng số tiền thanh toán cho các người nhận |
| Cách chịu phí | Doanh nghiệp chịu phí, người hưởng chịu phí hoặc cách khác theo sản phẩm |
| Tổng phí dự kiến | Tổng phí dự kiến theo số lượng và tuyến chuyển |
| Tổng tiền cần dành | Tiền chuyển cộng phí/thuế cần thu từ tài khoản nguồn |
| Người lập/người gửi | Người có quyền tạo và gửi lô |
| Người phê duyệt | Người hoặc nhóm người có quyền duyệt theo ma trận |
| Trạng thái lô | Trạng thái tổng hợp của lô |

Phần đầu lô phải lưu được phiên bản dữ liệu đã được phê duyệt. Nếu doanh nghiệp thay đổi ngày thực hiện, tài khoản nguồn, tổng tiền hoặc nội dung của các khoản thanh toán sau phê duyệt, ngân hàng phải xác định có cần xác thực và phê duyệt lại hay không.

### 2.2. Chi tiết từng người nhận

Mỗi dòng người nhận (payment item) là một chỉ thị thanh toán riêng. Các trường thường cần gồm:

| Trường | Ý nghĩa và quy tắc |
|---|---|
| Mã khoản trong lô | Định danh duy nhất của một khoản trả lương trong lô |
| Mã nhân viên/tham chiếu | Mã đối chiếu do doanh nghiệp cung cấp; không nhất thiết là mã định danh pháp lý |
| Tên người hưởng | Tên chủ tài khoản nhận theo yêu cầu của tuyến thanh toán |
| Số tài khoản/IBAN | Tài khoản đích; phải đúng định dạng và thuộc ngân hàng nhận |
| Ngân hàng nhận | Mã ngân hàng, chi nhánh hoặc mã định tuyến theo kênh |
| Số tiền | Số tiền ròng doanh nghiệp chỉ thị chuyển cho người hưởng |
| Loại tiền | Loại tiền của khoản thanh toán |
| Ngày giá trị | Ngày yêu cầu khoản tiền có hiệu lực |
| Nội dung chuyển | Ví dụ “Luong thang 12/2026” hoặc mã kỳ lương |
| Cách chịu phí | Theo lô hoặc theo khoản nếu sản phẩm cho phép |
| Mã tham chiếu khoản | Dùng tra cứu, retry và đối chiếu từng người nhận |
| Trạng thái khoản | Đang kiểm tra, chờ gửi, đã gửi, hoàn tất, bị từ chối, hoàn trả hoặc chưa rõ |
| Lý do ngoại lệ | Mã lỗi và diễn giải phù hợp với quyền người xem |

Không nên dùng tên nhân viên làm khóa duy nhất vì có thể có người trùng tên, đổi tên hoặc sai dấu. Mã khoản trong lô và mã tham chiếu phải duy nhất trong phạm vi đã quy định; số tài khoản và ngân hàng nhận được dùng để xác minh đích thanh toán.

### 2.3. Số tiền lương trong lô là số tiền nào?

Ngân hàng thường thực hiện khoản tiền ròng doanh nghiệp chỉ thị trả cho nhân viên. Cần phân biệt:

- **Lương gộp:** thu nhập trước khấu trừ theo hệ thống tính lương của doanh nghiệp.
- **Lương ròng:** số tiền còn lại sau các khoản khấu trừ theo bảng lương.
- **Số tiền chuyển:** số tiền doanh nghiệp yêu cầu ngân hàng ghi Có cho người hưởng.
- **Phí thanh toán:** khoản phí ngân hàng thu theo thỏa thuận, có thể do doanh nghiệp hoặc người hưởng chịu.

Lương gộp, thuế thu nhập, bảo hiểm, khấu trừ nội bộ và cách tính lương thuộc hồ sơ nhân sự/kế toán tiền lương của doanh nghiệp. Ngân hàng không tự tính lại lương ròng nếu dịch vụ chỉ nhận lệnh thanh toán. Nếu doanh nghiệp gửi số tiền chuyển đã được phê duyệt, ngân hàng kiểm tra khả năng thực hiện và thông tin thanh toán theo hợp đồng.

Không tự trừ phí chuyển tiền vào khoản lương ròng nếu chỉ thị quy định nhân viên phải nhận đủ số tiền đó và doanh nghiệp chịu phí. Nếu người hưởng chịu phí theo sản phẩm, phải thể hiện rõ số tiền chuyển trước phí và số tiền ròng dự kiến nhận.

## 3. Kiểm tra tính nhất quán giữa phần đầu lô và từng người nhận

Trước khi chấp nhận lô, ngân hàng phải đối chiếu số lượng và tổng giá trị:

~~~text
Số lượng khoản trong lô
= số dòng người nhận hợp lệ được gửi trong lô

Tổng tiền lương chuyển
= tổng số tiền của các khoản người nhận

Tổng tiền cần dành
= tổng tiền lương chuyển
  + phí/thuế do tài khoản nguồn chịu
  + các khoản khác được thỏa thuận thu từ tài khoản nguồn
~~~

Các phép tính phải dùng cùng loại tiền hoặc quy tắc quy đổi đã xác định. Không cộng số tiền USD với VND trực tiếp. Nếu lô có nhiều loại tiền và sản phẩm hỗ trợ, cần có tổng phụ theo từng loại tiền và cách quy đổi/thu phí riêng.

### 3.1. Kiểm tra số lượng

Ví dụ phần đầu lô khai báo 250 người nhận nhưng chi tiết chỉ có 249 dòng. Lô chưa đạt điều kiện toàn vẹn; ngân hàng phải báo sai lệch số lượng để doanh nghiệp sửa hoặc xác nhận theo quy tắc dịch vụ.

Nếu có dòng trùng mã nhân viên hoặc mã khoản, cần phân biệt:

- Hai khoản trả riêng hợp lệ cho cùng một người, ví dụ lương và phụ cấp.
- Một dòng bị nhân đôi do lỗi tạo tệp.
- Một khoản được sửa nhưng bản cũ vẫn còn trong lô.

Không tự xóa dòng trùng chỉ vì cùng tên và số tài khoản. Cần căn cứ mã khoản, nội dung, kỳ trả và xác nhận của người có thẩm quyền.

### 3.2. Kiểm tra tổng tiền

Nếu phần đầu lô khai báo tổng tiền 56.000.000 đồng nhưng tổng các dòng là 55.500.000 đồng, lô phải được đưa vào trạng thái sai lệch tổng kiểm soát. Không được tự tăng hoặc giảm một dòng để khớp tổng.

Khi doanh nghiệp sửa một khoản, ngân hàng phải tính lại tổng số dòng, tổng tiền và tổng phí, đồng thời xác định phê duyệt cũ còn hiệu lực hay cần phê duyệt lại.

### 3.3. Kiểm tra loại tiền và ngày thực hiện

Các khoản trong lô cần phù hợp với loại tiền, ngày thực hiện và tuyến thanh toán được khai báo. Nếu một khoản có ngày giá trị khác ngày chung của lô, chỉ chấp nhận khi sản phẩm hỗ trợ và dữ liệu thể hiện rõ.

Nếu lô được gửi trước ngày trả lương, phải phân biệt ngày tiếp nhận, ngày phê duyệt và ngày thực hiện. Ngân hàng không được ghi nhận khoản thanh toán là đã gửi chỉ vì đã nhận lô từ doanh nghiệp.

## 4. Kiểm tra thông tin từng người nhận

### 4.1. Định dạng và tính đầy đủ

Với mỗi dòng, ngân hàng cần kiểm tra:

- Tên người hưởng có dữ liệu theo yêu cầu của kênh.
- Số tài khoản/IBAN không rỗng và đúng định dạng.
- Mã ngân hàng nhận hợp lệ và phù hợp với số tài khoản.
- Loại tiền được ngân hàng nhận hỗ trợ.
- Số tiền lớn hơn 0 và không vượt giới hạn của kênh/sản phẩm.
- Ngày giá trị phù hợp lịch xử lý.
- Nội dung thanh toán đáp ứng độ dài và ký tự được hỗ trợ.
- Mã tham chiếu khoản không trùng trong phạm vi lô.

Kiểm tra định dạng không chứng minh tài khoản thực sự tồn tại hoặc người hưởng là đúng nhân viên. Khi kênh hỗ trợ xác minh tên/tài khoản, kết quả phải được xử lý theo quy tắc sản phẩm.

### 4.2. Đối chiếu tên và tài khoản

Tên người hưởng có thể khác cách viết trên hồ sơ doanh nghiệp do dấu tiếng Việt, viết tắt, thứ tự họ tên hoặc cập nhật tên pháp lý. Ngân hàng phải xác định quy tắc đối chiếu theo kênh:

- Khớp chính xác nếu tuyến yêu cầu khớp tuyệt đối.
- Cảnh báo để doanh nghiệp xác nhận nếu có sai khác không trọng yếu và quy định cho phép.
- Từ chối nếu thông tin không đạt điều kiện bắt buộc.

Không tự sửa tên hoặc số tài khoản dựa trên suy đoán. Nếu tài khoản nhận không thuộc người hưởng được chỉ định, phải dừng khoản đó để xác minh.

### 4.3. Tài khoản không hoạt động hoặc không nhận được tiền

Các tình huống có thể làm khoản thanh toán bị từ chối:

- Tài khoản không tồn tại hoặc sai số.
- Tài khoản đã đóng hoặc không được phép nhận khoản ghi Có.
- Tài khoản bị hạn chế theo quy định của ngân hàng nhận.
- Loại tiền không được hỗ trợ.
- Thông tin người hưởng không đạt điều kiện định tuyến.
- Ngân hàng nhận hoặc tuyến thanh toán không hoạt động tại ngày thực hiện.

Ngân hàng gửi phải phân biệt lỗi phát hiện trước khi gửi với từ chối từ ngân hàng nhận sau khi gửi. Hai trường hợp có thời điểm, trạng thái và tác động số dư khác nhau.

### 4.4. Không suy diễn thông tin nhân sự

Mã nhân viên chỉ giúp doanh nghiệp đối chiếu nội bộ. Ngân hàng không dùng mã này thay cho định danh người hưởng hoặc bằng chứng quyền sở hữu tài khoản. Ngược lại, ngân hàng không cần biết toàn bộ hồ sơ nhân sự nếu dịch vụ chỉ yêu cầu thông tin thanh toán.

Nếu cần xác minh người hưởng hoặc nguồn tiền theo yêu cầu tuân thủ, ngân hàng chỉ yêu cầu dữ liệu cần thiết theo quy trình và lưu kết quả trong phạm vi quyền truy cập phù hợp.

## 5. Quyền lập, phê duyệt và gửi lô

### 5.1. Vai trò trong doanh nghiệp

Một lô chi lương có thể đi qua các vai trò:

- Người lập bảng/lệnh thanh toán.
- Người kiểm tra dữ liệu người nhận và tổng tiền.
- Người phê duyệt cấp một.
- Người phê duyệt cấp hai hoặc người đại diện theo ma trận.
- Người gửi lô đến ngân hàng.

Một người có thể giữ nhiều vai trò nếu chính sách cho phép, nhưng không được bỏ qua yêu cầu phân tách nhiệm vụ hoặc đồng phê duyệt đã đăng ký. Ngân hàng căn cứ vào danh sách người dùng, ma trận chữ ký và hạn mức trên tài khoản doanh nghiệp.

### 5.2. Phạm vi phê duyệt

Phê duyệt có thể áp dụng ở cấp lô hoặc cấp khoản:

- **Phê duyệt cấp lô:** người duyệt chấp thuận toàn bộ nội dung và tổng giá trị lô.
- **Phê duyệt cấp khoản:** người duyệt chấp thuận từng người nhận hoặc nhóm khoản.
- **Kết hợp:** phê duyệt lô và kiểm soát ngoại lệ từng khoản theo ngưỡng.

Nếu doanh nghiệp phê duyệt tổng lô 56.000.000 đồng, sau đó sửa một người nhận từ 15.500.000 lên 25.500.000 đồng, ngân hàng phải đánh giá thay đổi có làm vượt ngưỡng hoặc thay đổi nghĩa vụ đã duyệt không. Không dùng phê duyệt tổng cũ để gửi nội dung đã thay đổi trọng yếu.

### 5.3. Hạn mức

Ngân hàng có thể áp dụng:

- Hạn mức tổng của một lô.
- Hạn mức tổng trong ngày.
- Hạn mức theo người lập/người phê duyệt.
- Hạn mức theo từng khoản thanh toán.
- Hạn mức theo kênh, loại tiền hoặc tuyến.
- Hạn mức số lượng khoản trong một lô.

Phải xác định lệnh chờ gửi có tiêu thụ hạn mức từ lúc chấp nhận hay chỉ khi phát hành. Nếu hạn mức được dành khi chấp nhận, khi hủy hoặc từ chối phải hoàn lại đúng phần tương ứng. Không trừ một khoản hai lần khi chuyển từ trạng thái lô sang trạng thái gửi từng người nhận.

### 5.4. Phê duyệt lại khi thay đổi

Các thay đổi sau thường cần kiểm tra lại quyền và phê duyệt:

- Tài khoản nguồn.
- Tổng tiền hoặc số lượng khoản.
- Số tiền của một nhân viên.
- Người hưởng hoặc số tài khoản nhận.
- Ngân hàng nhận.
- Ngày thực hiện hoặc loại tiền.
- Cách chịu phí.

Thay đổi nhỏ về mô tả có thể được xử lý theo quy tắc ít nghiêm ngặt hơn, nhưng phải lưu lịch sử. Việc phân loại trọng yếu phải theo chính sách sản phẩm; không tự coi mọi thay đổi là không quan trọng.

## 6. Bảo mật thông tin của từng người nhận

Lô chi lương chứa thông tin tài khoản và mức thu nhập cá nhân. Việc hiển thị và cung cấp báo cáo phải theo vai trò và mục đích.

### 6.1. Nguyên tắc tối thiểu cần thiết

Ngân hàng chỉ xử lý các trường cần để:

- Định tuyến và thực hiện khoản thanh toán.
- Kiểm tra quyền, hạn mức và tuân thủ.
- Trả trạng thái và xử lý ngoại lệ.
- Đối soát với doanh nghiệp.
- Cung cấp thông tin cho người hưởng trong phạm vi quyền của họ.

Không yêu cầu bảng lương chi tiết gồm lương gộp, khấu trừ, đánh giá hiệu suất, thông tin gia đình hoặc dữ liệu nhân sự khác nếu không cần cho dịch vụ chuyển tiền.

### 6.2. Quyền xem theo vai trò

| Chủ thể | Thông tin có thể được xem theo quyền |
|---|---|
| Người lập lô | Dữ liệu khoản thanh toán mà họ được phép lập/sửa |
| Người phê duyệt | Tổng lô và chi tiết cần thiết để kiểm tra, phê duyệt |
| Người quản trị doanh nghiệp | Báo cáo lô và khoản theo phạm vi được doanh nghiệp cấp quyền |
| Nhân viên nhận lương | Thông tin khoản thanh toán của chính mình |
| Nhân viên ngân hàng xử lý | Trường cần thiết cho nhiệm vụ và quyền truy cập được cấp |
| Bộ phận tra soát/tuân thủ | Dữ liệu cần thiết theo vụ việc và quyền chuyên môn |

Không để một nhân viên nhận lương xem danh sách lương của đồng nghiệp. Người chỉ có quyền xem trạng thái khoản của mình không được tải toàn bộ tệp lô.

### 6.3. Che thông tin và xuất báo cáo

Khi báo cáo không cần đầy đủ số tài khoản, nên che bớt các chữ số. Tên, số tài khoản và số tiền lương chỉ hiển thị đầy đủ cho người có quyền. Tệp tải xuống phải giữ cùng phạm vi quyền như màn hình; không được che trên giao diện nhưng xuất tệp đầy đủ cho mọi người.

Thông báo lỗi cho người lập lô nên dùng mã lỗi và thông tin đủ để sửa. Không đưa dữ liệu của người khác hoặc lý do nhạy cảm vào email/thông báo cho người không có quyền.

### 6.4. Lưu trữ và lịch sử truy cập

Hồ sơ cần lưu ai đã xem, tải, sửa, phê duyệt hoặc xuất báo cáo theo chính sách lưu trữ và kiểm toán. Bản sửa không được ghi đè mất giá trị cũ; cần lưu phiên bản, người sửa, thời điểm và lý do.

## 7. Trạng thái lô và trạng thái từng khoản

Trạng thái cấp lô và cấp khoản phải được tách. Một lô có thể đang hoàn tất với một số khoản thành công, một số khoản bị từ chối và một số khoản còn chờ.

### 7.1. Trạng thái cấp lô

| Trạng thái | Ý nghĩa |
|---|---|
| Nháp | Doanh nghiệp đang tạo hoặc chỉnh sửa |
| Đã gửi ngân hàng | Ngân hàng đã nhận hồ sơ lô |
| Đang kiểm tra | Đang kiểm tra cấu trúc, tổng tiền và chi tiết người nhận |
| Chờ phê duyệt | Chưa đủ phê duyệt theo ma trận |
| Bị từ chối | Lô không đủ điều kiện để tiếp tục |
| Đã chấp nhận | Lô đạt điều kiện tiếp nhận theo mô hình xử lý |
| Đã xếp lịch | Lô được chấp nhận để thực hiện vào ngày/phiên tương lai |
| Đang xử lý | Các khoản đang được gửi hoặc chờ kết quả |
| Hoàn tất | Tất cả khoản đã có kết quả cuối theo định nghĩa sản phẩm |
| Hoàn tất có ngoại lệ | Có khoản thành công và khoản bị từ chối/hoàn trả hoặc không thực hiện |
| Đang tra soát | Có khoản chưa rõ kết quả cần xác minh |
| Đã hủy | Lô hoặc phần còn lại được hủy hợp lệ |

“Đã chấp nhận” hoặc “đã xếp lịch” không có nghĩa tất cả người nhận đã được ghi Có. Trạng thái tổng hợp phải được tính từ trạng thái từng khoản và quy tắc của lô.

### 7.2. Trạng thái từng khoản

Một khoản người nhận có thể có các trạng thái:

- Chờ kiểm tra.
- Không hợp lệ.
- Chờ phê duyệt.
- Đã chấp nhận.
- Đã giữ tiền.
- Chờ đến ngày thực hiện.
- Sẵn sàng gửi.
- Đã gửi.
- Bên ngoài đã tiếp nhận.
- Đã quyết toán/hoàn tất theo kênh.
- Đã xác nhận ghi Có người hưởng nếu có dữ liệu.
- Bị từ chối trước gửi.
- Bị ngân hàng nhận từ chối.
- Đã hoàn trả.
- Đang tra soát/chưa rõ kết quả.
- Đã hủy.

Ngân hàng phải phân biệt “đã gửi” với “người hưởng đã nhận tiền”. Một số tuyến chỉ cung cấp xác nhận quyết toán hoặc phản hồi ngân hàng nhận; không phải lúc nào ngân hàng gửi cũng có thể biết thời điểm tiền xuất hiện trên tài khoản cá nhân.

### 7.3. Trạng thái tổng hợp không được che ngoại lệ

Nếu lô có 100 khoản, 98 khoản hoàn tất, 1 khoản bị từ chối và 1 khoản chưa rõ kết quả, không được hiển thị đơn giản “thành công 100%”. Cần hiển thị số lượng và tổng tiền theo từng nhóm:

- Hoàn tất.
- Đang chờ.
- Bị từ chối.
- Hoàn trả.
- Chưa rõ kết quả.

Tổng số lượng và tổng tiền của các nhóm phải đối chiếu được với phần đầu lô, kể cả các khoản bị hủy hoặc thay đổi.

## 8. Lô chi lương theo lịch

Doanh nghiệp có thể gửi lô trước ngày trả lương và yêu cầu ngân hàng thực hiện vào ngày trong tương lai. Cần xác định rõ ngày nhận lô khác ngày thực hiện.

### 8.1. Ngày lập, ngày gửi và ngày thực hiện

Lưu riêng:

- Ngày tạo tệp/lô.
- Ngày ngân hàng nhận lô.
- Ngày xác thực/phê duyệt.
- Ngày dự kiến thực hiện.
- Ngày gửi từng khoản ra kênh thanh toán.
- Ngày giá trị và ngày quyết toán.

Nếu ngày trả lương rơi vào ngày nghỉ, ngân hàng cần áp dụng quy tắc đã thỏa thuận: thực hiện trước, thực hiện sau hay theo lịch thanh toán riêng. Không tự thay đổi ngày trả lương mà không thông báo.

### 8.2. Giữ tiền ngay hay kiểm tra vào ngày thực hiện

Có hai mô hình phổ biến:

**Mô hình A — dành tiền khi chấp nhận lô.** Ngân hàng giữ tổng tiền và phí ngay khi chấp nhận. Doanh nghiệp không thể dùng phần tiền đó cho giao dịch khác trong thời gian chờ. Khi đến ngày thực hiện, ngân hàng chuyển khoản giữ thành ghi Nợ hoặc xử lý từng khoản.

**Mô hình B — kiểm tra và dành tiền vào ngày thực hiện.** Ngân hàng chấp nhận lịch trước nhưng chưa giữ tiền. Đến ngày thực hiện, ngân hàng kiểm tra lại số dư khả dụng, hạn mức và trạng thái tài khoản. Nếu thiếu tiền, lô có thể bị từ chối toàn bộ hoặc một phần theo điều khoản.

Khách hàng phải được thông báo rõ mô hình. Không nói lô đã được bảo đảm thực hiện vào ngày tương lai nếu tiền chưa được dành và số dư có thể thay đổi.

### 8.3. Thay đổi lịch

Nếu doanh nghiệp yêu cầu đổi ngày trả lương, ngân hàng kiểm tra:

- Lô đã đến điểm chốt chưa?
- Khoản nào đã được gửi ra ngoài?
- Có khoản nào đã ghi sổ hoặc đã quyết toán?
- Ngày mới có phải ngày làm việc của kênh không?
- Tỷ giá, phí hoặc điều kiện sản phẩm có thay đổi không?
- Người yêu cầu đổi lịch có đủ quyền và phê duyệt lại không?

Chỉ các khoản chưa vượt điểm chốt mới được sửa/hủy theo luồng nội bộ. Khoản đã gửi phải xử lý theo quy trình recall/tra soát nếu kênh cho phép; không coi thay đổi lịch của lô là tự động thu hồi được khoản đã phát hành.

## 9. Kiểm tra số dư, giữ tiền và hạn mức cho lô

### 9.1. Tổng tiền cần dành

Nếu doanh nghiệp chịu phí và mỗi khoản chuyển ra ngân hàng khác có phí 5.500 đồng, tổng tiền cần dành được tính:

~~~text
Tổng tiền lương
= tổng số tiền của các khoản người nhận

Tổng phí
= tổng phí áp dụng cho từng khoản hoặc phí lô

Tổng tiền cần dành
= tổng tiền lương + tổng phí + thuế/khoản thu khác hợp lệ
~~~

Nếu phí được thu riêng vào thời điểm khác, không cộng vào khoản giữ hiện tại; phải ghi rõ thời điểm thu và tài khoản chịu phí.

### 9.2. Ví dụ số dư

Doanh nghiệp có:

- Số dư sổ cái tài khoản nguồn: 70.000.000 đồng.
- Khoản giữ khác đã tồn tại: 10.000.000 đồng.
- Số dư khả dụng trước lô: 60.000.000 đồng.
- Tổng tiền lương của lô: 56.000.000 đồng.
- Phí dự kiến: 5.500 đồng cho mỗi một trong ba khoản, tổng 16.500 đồng.

Tổng tiền cần dành:

~~~text
56.000.000 + 16.500 = 56.016.500 đồng
~~~

Nếu ngân hàng giữ tiền khi chấp nhận:

~~~text
Số dư sổ cái:               70.000.000
Khoản giữ có trước:         10.000.000
Khoản giữ lô chi lương:     56.016.500
Số dư khả dụng:              3.983.500 đồng
~~~

Số dư sổ cái chưa thay đổi. Khi các khoản được ghi sổ, khoản giữ tương ứng phải được tất toán, không trừ thêm lần nữa.

### 9.3. Hạn mức lô và hạn mức từng khoản

Ngân hàng cần kiểm tra:

- Tổng lô có vượt hạn mức một lần không?
- Mỗi khoản có vượt giới hạn chuyển tiền không?
- Tổng các khoản trong ngày có vượt hạn mức ngày không?
- Người lập/người duyệt có quyền phê duyệt tổng giá trị này không?
- Hạn mức có tính phí hay chỉ tính tiền chuyển?
- Lệnh chờ và lệnh đã chấp nhận có được tính vào hạn mức không?

Nếu một khoản bị từ chối, phần hạn mức của khoản đó được giải phóng theo quy tắc. Không giải phóng hạn mức của các khoản khác đã gửi hoặc hoàn tất.

### 9.4. Thiếu tiền

Nếu tổng tiền cần dành vượt số dư khả dụng:

- Với chính sách toàn bộ hoặc không: từ chối lô và không thực hiện khoản nào.
- Với chính sách một phần: có thể chấp nhận một số khoản theo thứ tự và quy tắc đã công bố, nhưng phải bảo đảm khách hàng hiểu khoản nào được thực hiện.
- Với mô hình kiểm tra vào ngày thực hiện: lô đã xếp lịch có thể bị từ chối hoặc xử lý một phần khi đến ngày nếu số dư không còn đủ.

Không tự chọn khoản lương nào được trả trước chỉ dựa trên tên nhân viên hoặc số tiền. Thứ tự phải theo chính sách, chỉ thị của doanh nghiệp và quy tắc phê duyệt.

## 10. Phí và cách thể hiện khoản thanh toán

### 10.1. Doanh nghiệp chịu phí

Nếu doanh nghiệp chịu phí, số tiền người hưởng nhận phải khớp số tiền ròng đã được doanh nghiệp phê duyệt. Phí được thu riêng từ tài khoản nguồn hoặc theo cơ chế đã thỏa thuận.

Ví dụ lô có ba khoản lương ròng 18,5 triệu, 22 triệu và 15,5 triệu đồng. Nếu phí 5.500 đồng/khoản do doanh nghiệp chịu, tổng ghi Nợ khi cả ba khoản được thực hiện là 56.016.500 đồng; tổng tiền lương người hưởng nhận vẫn là 56.000.000 đồng theo giả định không có phí ngân hàng nhận khấu trừ.

### 10.2. Người hưởng chịu phí

Nếu người hưởng chịu phí, cần xác định số tiền trong chi tiết là:

- Số tiền trước phí; hoặc
- Số tiền ròng người hưởng cần nhận.

Không trừ phí khỏi số tiền lương ròng nếu doanh nghiệp chỉ thị trả đủ số đó. Nếu lựa chọn phí khiến người hưởng nhận thấp hơn, thông tin phải được hiển thị và doanh nghiệp xác nhận theo điều khoản.

### 10.3. Phí theo lô và phí theo khoản

Phí có thể thu theo số lượng khoản, theo lô hoặc theo tuyến. Báo cáo cần phân biệt:

- Phí dự kiến khi nhận lô.
- Phí đã thu khi chấp nhận.
- Phí thực tế khi phát hành từng khoản.
- Phí được hoàn khi khoản bị từ chối/hủy.
- Phí không hoàn theo biểu phí.

Nếu một khoản bị từ chối trước khi gửi, không tự thu phí chuyển thành công cho khoản đó, trừ khi biểu phí có phí xử lý riêng. Nếu khoản đã gửi rồi bị ngân hàng nhận trả lại, phí có thể không được hoàn theo điều khoản; cần giải thích rõ.

## 11. Thực hiện lô và xử lý thành công một phần

### 11.1. Chính sách toàn bộ hoặc một phần

Trước khi chấp nhận lô, ngân hàng và doanh nghiệp phải xác định chế độ:

- **Toàn bộ hoặc không (all-or-nothing):** chỉ thực hiện khi mọi khoản đạt điều kiện. Nếu một khoản không hợp lệ trước điểm chốt, toàn lô có thể bị từ chối.
- **Xử lý một phần (partial):** các khoản hợp lệ được thực hiện; khoản không hợp lệ được giữ ở trạng thái từ chối/chờ sửa riêng.

Không mặc định lô chi lương luôn phải all-or-nothing hoặc luôn cho phép partial. Quy tắc phụ thuộc sản phẩm, hợp đồng, loại kênh và yêu cầu của doanh nghiệp.

### 11.2. Lỗi ở cấp lô và lỗi ở cấp khoản

**Lỗi cấp lô** có thể gồm sai tài khoản nguồn, thiếu phê duyệt tổng, tổng tiền không khớp, loại tiền không được hỗ trợ hoặc tệp không đáp ứng điều kiện. Lỗi này có thể khiến toàn lô không được chấp nhận.

**Lỗi cấp khoản** có thể gồm sai số tài khoản của một nhân viên, tài khoản đóng, thông tin người hưởng không hợp lệ hoặc khoản vượt giới hạn. Nếu chính sách cho phép partial, chỉ khoản đó bị từ chối; các khoản hợp lệ khác vẫn tiếp tục.

Không để lỗi một nhân viên làm mất dấu vết hoặc tự động đảo các khoản khác đã hoàn tất.

### 11.3. Kết quả từng khoản

Khi xử lý partial, ngân hàng cần trả kết quả chi tiết:

- Mã khoản.
- Người hưởng hoặc mã nhân viên theo phạm vi được phép.
- Số tiền yêu cầu.
- Số tiền đã giữ/ghi Nợ.
- Số tiền đã gửi và kết quả.
- Phí đã thu/được hoàn.
- Trạng thái cuối.
- Mã lý do từ chối hoặc hoàn trả.

Tổng các khoản thành công, đang chờ, bị từ chối và đã hủy phải khớp số lượng/tổng tiền của lô sau khi tính đến các khoản thay đổi.

## 12. Bút toán và tác động số dư

### 12.1. Giữ chỗ trước khi thực hiện

Nếu ngân hàng giữ tổng tiền lô trước ngày trả lương, số dư sổ cái của doanh nghiệp chưa thay đổi; số dư khả dụng giảm theo khoản giữ. Mỗi khoản trong lô cần có phần giữ tương ứng hoặc được liên kết với tổng giữ cấp lô để có thể giải phóng/ghi sổ một phần.

Không vừa giữ tổng lô vừa cộng lại các khoản giữ từng nhân viên nếu hai cách biểu diễn cùng một nghĩa vụ. Cần chọn mô hình tổng hợp hoặc chi tiết nhưng tổng tác động khả dụng chỉ tính một lần.

### 12.2. Ghi sổ khi chuyển tiền ra ngoài

Khi ngân hàng ghi Nợ tài khoản doanh nghiệp cho các khoản chi lương đã được phát hành:

~~~text
Nợ  Tiền gửi khách hàng - tài khoản doanh nghiệp
Có  Tài khoản thanh toán/clearing phải trả
~~~

Phí do doanh nghiệp chịu được hạch toán riêng theo biểu phí:

~~~text
Nợ  Tiền gửi khách hàng - tài khoản doanh nghiệp
Có  Thu nhập phí dịch vụ
Có  Thuế phải nộp (nếu có)
~~~

Khi clearing được quyết toán:

~~~text
Nợ  Tài khoản thanh toán/clearing phải trả
Có  Tài khoản thanh toán tại ngân hàng trung ương/
   ngân hàng đại lý hoặc tài khoản quyết toán
~~~

Tài khoản kế toán cụ thể phụ thuộc sơ đồ tài khoản và kênh. Các bút toán clearing không nhất thiết hiển thị từng dòng trên sao kê doanh nghiệp, nhưng phải liên kết với mã lô và mã khoản.

### 12.3. Khoản nhận trong cùng ngân hàng

Nếu người hưởng cũng có tài khoản tại ngân hàng gửi, khoản thanh toán có thể được ghi Có trực tiếp tài khoản tiền gửi của nhân viên:

~~~text
Nợ  Tiền gửi khách hàng - tài khoản doanh nghiệp
Có  Tiền gửi khách hàng - tài khoản nhân viên
~~~

Nếu lô có cả người nhận nội bộ và người nhận tại ngân hàng khác, cần phân tách kết quả và bút toán theo từng tuyến. Không gộp toàn bộ vào một trạng thái clearing bên ngoài.

### 12.4. Từ chối trước khi ghi sổ

Nếu khoản bị từ chối trước khi ghi Nợ và chỉ có giữ chỗ:

- Giải phóng phần giữ của khoản đó.
- Không tạo bút toán Ghi Nợ tiền gửi cho khoản bị từ chối.
- Không ảnh hưởng khoản khác đã được thực hiện.
- Phí được xử lý theo điều khoản.

### 12.5. Từ chối/hoàn trả sau khi đã ghi Nợ

Nếu khoản đã ghi Nợ và gửi ra ngoài nhưng bị ngân hàng nhận trả lại, phải có bút toán hoàn trả liên kết với đúng khoản. Không đảo toàn bộ lô nếu chỉ một người nhận bị trả tiền.

Số tiền ghi Có lại có thể khác số tiền ghi Nợ ban đầu do phí không hoàn hoặc chênh lệch quy đổi. Phải đối chiếu số tiền thực nhận lại, phí và tỷ giá trước khi ghi Có lại tài khoản doanh nghiệp.

## 13. Ví dụ nghiệp vụ lô chi lương

### 13.1. Dữ kiện minh họa

Công ty Minh An gửi lô trả lương kỳ tháng 12/2026, yêu cầu thực hiện ngày 25/12/2026. Tất cả khoản bằng VND, doanh nghiệp chịu phí 5.500 đồng cho mỗi khoản chuyển ra ngân hàng khác.

| Mã khoản | Nhân viên | Tài khoản nhận (che một phần) | Số tiền chuyển | Phí |
|---|---|---|---:|---:|
| PAY-001 | Nguyễn An | 0123****89 | 18.500.000 | 5.500 |
| PAY-002 | Trần Bình | 0456****21 | 22.000.000 | 5.500 |
| PAY-003 | Lê Chi | 0789****45 | 15.500.000 | 5.500 |
| **Tổng** | **3 người** | | **56.000.000** | **16.500** |

Phần đầu lô:

- Mã lô: PAYROLL-202612-01.
- Tài khoản nguồn: tài khoản thanh toán VND của Công ty Minh An.
- Kỳ lương: tháng 12/2026.
- Ngày thực hiện: 25/12/2026.
- Số lượng: 3 khoản.
- Tổng tiền chuyển: 56.000.000 đồng.
- Tổng phí dự kiến: 16.500 đồng.
- Tổng tiền cần dành: 56.016.500 đồng.
- Chính sách: xử lý một phần nếu một khoản không hợp lệ trước khi gửi.

Giả định số dư sổ cái tài khoản nguồn là 70.000.000 đồng, có khoản giữ khác 10.000.000 đồng nên số dư khả dụng trước lô là 60.000.000 đồng. Không có thấu chi.

### 13.2. Kiểm tra trước khi chấp nhận

Ngân hàng kiểm tra:

- Mã lô và ba mã khoản không trùng trong phạm vi lô.
- Số lượng phần đầu lô là 3, đúng số dòng.
- Tổng 18.500.000 + 22.000.000 + 15.500.000 = 56.000.000 đồng.
- Phí 3 × 5.500 = 16.500 đồng.
- Tổng tiền cần dành 56.016.500 đồng, thấp hơn số dư khả dụng 60.000.000 đồng.
- Người lập và người phê duyệt đúng ma trận.
- Tài khoản và ngân hàng nhận đáp ứng điều kiện tuyến.
- Ngày thực hiện phù hợp lịch thanh toán.

Nếu ngân hàng áp dụng giữ tiền khi chấp nhận, số dư khả dụng còn:

~~~text
60.000.000 - 56.016.500
= 3.983.500 đồng
~~~

Số dư sổ cái vẫn 70.000.000 đồng.

### 13.3. Một khoản bị từ chối trước gửi

Giả sử PAY-003 có số tài khoản không hợp lệ và ngân hàng phát hiện trước khi gửi. PAY-001 và PAY-002 hợp lệ, được thực hiện. PAY-003 bị từ chối.

Tổng tiền thành công:

~~~text
18.500.000 + 22.000.000 = 40.500.000 đồng
~~~

Phí thực tế cho hai khoản thành công:

~~~text
2 x 5.500 = 11.000 đồng
~~~

Tổng ghi Nợ tài khoản doanh nghiệp:

~~~text
40.500.000 + 11.000 = 40.511.000 đồng
~~~

Phần giữ của PAY-003 được giải phóng:

~~~text
15.500.000 + 5.500 = 15.505.500 đồng
~~~

Sau khi PAY-001 và PAY-002 được ghi sổ:

- Số dư sổ cái: 70.000.000 - 40.511.000 = 29.489.000 đồng.
- Khoản giữ khác: 10.000.000 đồng.
- Không còn khoản giữ của PAY-001/PAY-002 vì đã chuyển thành ghi sổ.
- Số dư khả dụng: 19.489.000 đồng.
- PAY-003 không có bút toán ghi Nợ; trạng thái là bị từ chối trước gửi.

Nếu phí của khoản bị từ chối có phí xử lý riêng theo biểu phí, phải cộng khoản đó theo điều khoản và chứng từ. Ví dụ trên giả định phí chuyển thành công của PAY-003 không bị thu.

### 13.4. Nếu áp dụng toàn bộ hoặc không

Nếu hợp đồng quy định all-or-nothing, lỗi PAY-003 trước khi gửi có thể làm toàn bộ lô bị từ chối. Khi đó:

- Không thực hiện PAY-001 và PAY-002.
- Không ghi Nợ 40.511.000 đồng.
- Giải phóng toàn bộ khoản giữ 56.016.500 đồng.
- Số dư khả dụng trở lại 60.000.000 đồng.
- Doanh nghiệp sửa PAY-003 hoặc gửi lô mới sau khi phê duyệt.

Không được tự chuyển từ chính sách all-or-nothing sang partial chỉ vì hai khoản đầu đã sẵn sàng.

## 14. Sửa, hủy và thay thế lô

### 14.1. Sửa trước khi gửi

Trước khi khoản thanh toán được phát hành, ngân hàng có thể cho phép sửa theo điều kiện:

- Người yêu cầu sửa có quyền.
- Khoản chưa vượt điểm chốt gửi.
- Nội dung sửa được lưu phiên bản.
- Số tiền, phí, tổng lô và hạn mức được tính lại.
- Phê duyệt lại nếu thay đổi trọng yếu.
- Khoản giữ được điều chỉnh tăng/giảm đúng một lần.

Nếu chỉ sửa một khoản, không ghi đè mất bản gốc; phải lưu giá trị cũ, giá trị mới và lý do.

### 14.2. Hủy toàn lô

Hủy toàn lô chỉ có thể áp dụng cho phần chưa được phát hành hoặc phần mà quy trình cho phép dừng. Nếu chưa khoản nào được gửi, ngân hàng có thể hủy toàn bộ sau khi kiểm tra quyền và giải phóng giữ/bút toán chờ.

Nếu một số khoản đã gửi hoặc đã hoàn tất, yêu cầu hủy toàn lô không tự đảo các khoản đó. Phải tách:

- Khoản chưa gửi: hủy nội bộ và giải phóng.
- Khoản đã gửi: yêu cầu thu hồi theo kênh nếu có thể.
- Khoản đã hoàn tất: chỉ xử lý qua hoàn trả/điều chỉnh có căn cứ.
- Khoản chưa rõ: tra cứu trước khi quyết định.

### 14.3. Hủy một khoản

Nếu lô cho phép partial, doanh nghiệp có thể yêu cầu hủy một khoản trước điểm chốt. Chỉ giải phóng tiền và hạn mức của khoản đó; các khoản khác tiếp tục nếu vẫn đủ điều kiện.

Không hủy cả lô vì một nhân viên nghỉ việc hoặc một tài khoản nhận sai nếu hợp đồng cho phép xử lý riêng từng khoản. Ngược lại, nếu sai lệch ảnh hưởng toàn bộ lô như sai tài khoản nguồn hoặc thiếu quyền phê duyệt tổng, có thể phải dừng toàn lô.

### 14.4. Thay thế lô

Nếu doanh nghiệp cần gửi lại lô sau khi sửa:

- Lô cũ phải có trạng thái rõ: hủy, từ chối hoặc đã xử lý một phần.
- Lô mới có mã lô mới và liên kết với lô cũ.
- Các khoản đã hoàn tất trong lô cũ không được đưa lại vào lô mới trừ khi có chỉ thị thanh toán độc lập hợp lệ.
- Các khoản được gửi lại phải có tham chiếu tới khoản gốc và lý do.
- Tổng tiền và số lượng của lô mới chỉ gồm các khoản thực sự cần thanh toán.

## 15. Phân biệt gửi lại cùng lô và hai lô chi lương hợp lệ

Đây là kiểm soát quan trọng để tránh trả lương hai lần. Một lô có thể bị gửi lại do mất phản hồi; hai lô có thể cùng chứa khoản trả cho một nhân viên nhưng là hai kỳ hoặc hai nghĩa vụ khác nhau.

### 15.1. Gửi lại cùng lô sau timeout

Công ty Minh An gửi lô PAYROLL-202612-01 gồm ba khoản. Ngân hàng đã tiếp nhận và giữ tiền nhưng phản hồi bị timeout. Doanh nghiệp gửi lại cùng mã lô, cùng kỳ lương và cùng nội dung từng khoản.

Đây là retry của cùng lô. Ngân hàng phải:

- Tra cứu mã lô gốc.
- Trả trạng thái và kết quả từng khoản đã có.
- Không tạo thêm ba khoản giữ tiền.
- Không ghi Nợ doanh nghiệp lần thứ hai.
- Không phát hành lại các khoản đã gửi hoặc hoàn tất.
- Nếu một số khoản chưa được gửi và được phép tiếp tục, chỉ tiếp tục đúng các khoản đó theo trạng thái gốc.

Nếu cùng mã lô được gửi lại với tổng tiền, tài khoản nguồn hoặc danh sách người nhận khác, phải từ chối xung đột mã và đưa vào tra soát.

### 15.2. Gửi lại một khoản trong lô

Nếu PAY-001 đã hoàn tất, PAY-002 chưa rõ kết quả và PAY-003 bị từ chối trước gửi, không được gửi lại toàn bộ lô. Ngân hàng tra cứu từng mã khoản:

- PAY-001: giữ nguyên kết quả, không thanh toán lại.
- PAY-002: tra cứu trạng thái bên ngoài; chỉ tiếp tục hoặc retry khi xác nhận chưa được xử lý và quy tắc cho phép.
- PAY-003: doanh nghiệp sửa thông tin và gửi lại theo quy trình, có tham chiếu khoản cũ.

Một khoản có trạng thái chưa rõ không được coi là thất bại chỉ vì không có phản hồi.

### 15.3. Hai lô hợp lệ

Doanh nghiệp có thể gửi:

- Lô A: lương tháng 12/2026, mã PAYROLL-202612.
- Lô B: thưởng cuối năm tháng 12/2026, mã BONUS-202612.

Một nhân viên có thể xuất hiện trong cả hai lô với cùng tài khoản nhận nhưng số tiền và mục đích khác nhau. Nếu hai lô có chỉ thị, phê duyệt và mã riêng, đây có thể là hai nghĩa vụ thanh toán hợp lệ.

Không gộp hai lô chỉ vì cùng doanh nghiệp và cùng người nhận. Cũng không coi hai lô là độc lập nếu lô thứ hai thực chất là bản gửi lại của lô đầu với cùng mã hoặc cùng tham chiếu nghĩa vụ.

### 15.4. Hai khoản độc lập trong cùng lô

Một nhân viên có thể nhận lương và phụ cấp trong cùng kỳ. Nếu doanh nghiệp chỉ thị hai khoản riêng với mã khoản, nội dung và phê duyệt rõ, ngân hàng xử lý theo chính sách cho phép. Không tự gộp thành một khoản vì cùng tài khoản; việc gộp có thể làm sai đối chiếu kế toán của doanh nghiệp.

## 16. Giao dịch chưa rõ kết quả và đối soát

### 16.1. Timeout không có nghĩa cả lô thất bại

Lỗi kết nối có thể xảy ra sau khi ngân hàng đã tiếp nhận lô, giữ tiền, ghi Nợ hoặc phát hành một phần khoản thanh toán. Do đó, không được đánh dấu toàn lô thất bại chỉ vì kênh không nhận được phản hồi cuối.

Quy trình:

1. Giữ nguyên mã lô và mã từng khoản.
2. Tra cứu trạng thái cấp lô và cấp khoản.
3. Đối chiếu khoản giữ, bút toán và thông điệp gửi.
4. Tra cứu trạng thái clearing/ngân hàng nhận cho từng khoản đã phát hành.
5. Nếu khoản đã hoàn tất, trả kết quả cũ; không ghi Nợ hoặc gửi lại.
6. Nếu khoản chưa gửi và không còn xử lý dở dang, tiếp tục hoặc hủy theo quyền.
7. Nếu một khoản chưa rõ, giữ trạng thái tra soát riêng; không chặn hoặc retry toàn bộ lô nếu các khoản khác có thể xử lý độc lập.
8. Khi có kết quả, cập nhật khoản, lô, số dư và báo cáo.

### 16.2. Đối soát cấp lô

Đối chiếu:

- Mã lô và phiên bản lô được phê duyệt.
- Số lượng khoản và tổng tiền khai báo.
- Số lượng khoản đã chấp nhận, gửi, hoàn tất, từ chối, hủy và chưa rõ.
- Tổng tiền theo từng nhóm trạng thái.
- Tổng phí dự kiến, đã thu, được hoàn và còn phải xử lý.
- Tổng tiền giữ chỗ hoặc ghi Nợ vào tài khoản chờ.
- Tổng tiền thực tế đã ghi Nợ doanh nghiệp.

### 16.3. Đối soát từng người nhận

Với mỗi khoản, cần khớp:

- Mã nhân viên/tham chiếu và mã khoản.
- Tên, tài khoản, ngân hàng nhận.
- Số tiền doanh nghiệp yêu cầu.
- Số tiền đã giữ/ghi Nợ.
- Mã thông điệp hoặc mã clearing.
- Trạng thái gửi, quyết toán và ghi Có nếu có dữ liệu.
- Phí và số tiền hoàn trả.
- Lý do từ chối/hoàn trả.
- Số tiền còn phải trả hoặc phải thu hồi.

Không dùng tổng lô để thay cho đối soát từng người. Một lô có tổng đúng vẫn có thể trả sai tài khoản một nhân viên hoặc một khoản bị ghi Nợ hai lần.

### 16.4. Đối soát cuối ngày

Cuối ngày, ngân hàng cần lập các danh sách:

- Khoản đã ghi Nợ nhưng chưa có bằng chứng gửi.
- Khoản đã gửi nhưng chưa có phản hồi cuối.
- Khoản bị từ chối nhưng giữ chỗ chưa giải phóng.
- Khoản hoàn trả nhưng doanh nghiệp chưa được ghi Có lại.
- Khoản có mã trùng hoặc hai bút toán cùng một tham chiếu.
- Lô có tổng tiền không khớp tổng các khoản.
- Lô có khoản đã gửi nhưng trạng thái tổng vẫn là chưa xử lý.
- Báo cáo người hưởng bị thiếu hoặc trùng dòng.

Mỗi ngoại lệ cần có mã lô, mã khoản, số tiền, tài khoản, trạng thái, người phụ trách và thời hạn. Điều chỉnh phải liên kết với khoản gốc; không sửa trực tiếp tổng lô hoặc xóa dòng người nhận để làm báo cáo khớp.

## 17. Tải cao, độ trễ và tính đúng của lô

Lô chi lương thường có nhiều khoản được phát hành cùng ngày, tập trung vào một số khung giờ. Ngân hàng phải đáp ứng khối lượng lớn mà vẫn bảo đảm từng nhân viên nhận đúng số tiền, đúng tài khoản và không bị trả lương trùng.

### 17.1. Chỉ số độ trễ

Nên theo dõi riêng:

- Thời gian nhận và kiểm tra cấu trúc lô.
- Thời gian kiểm tra từng người nhận.
- Thời gian xác thực/phê duyệt cấp lô.
- Thời gian kiểm tra số dư và tạo giữ chỗ.
- Thời gian xử lý từng khoản.
- Thời gian từ chấp nhận đến phát hành.
- Thời gian nhận phản hồi và cập nhật trạng thái.
- Thời gian tạo báo cáo kết quả và đối soát.

Theo dõi p50, p95, p99, tỷ lệ timeout và tỷ lệ khoản cần tra soát theo số lượng khoản trong lô, tuyến thanh toán, khung giờ và ngân hàng nhận. Mục tiêu cụ thể do ngân hàng xác định theo SLA. Ví dụ minh họa: p95 kiểm tra lô 500 khoản dưới 10 giây và p95 cập nhật trạng thái tiếp nhận từng khoản dưới 3 giây; đây không phải chuẩn chung cho mọi ngân hàng.

Không chỉ đo thời gian tiếp nhận phần đầu lô. Cần đo cả thời gian xử lý xong từng khoản và thời gian có kết quả cuối, vì lô có thể được tiếp nhận nhanh nhưng nhiều khoản còn chờ clearing.

### 17.2. Tính đúng số dư và số lượng

Ngân hàng phải bảo đảm:

- Tổng tiền lô khớp tổng chi tiết trước khi chấp nhận.
- Mỗi mã khoản chỉ tạo một hiệu ứng ghi Nợ/ghi Có.
- Lô retry không tạo khoản giữ hoặc khoản thanh toán mới.
- Các khoản độc lập trong cùng lô được kiểm tra riêng.
- Nhiều lô cùng tài khoản cạnh tranh trên số dư khả dụng mới nhất.
- Phí chỉ thu đúng theo số khoản và chính sách.
- Khoản từ chối giải phóng đúng số tiền và phí.
- Khoản đã ghi sổ không còn bị trừ như giữ chỗ.
- Kết quả từng khoản cộng lại khớp tổng lô theo nhóm trạng thái.

### 17.3. Cạnh tranh số dư giữa nhiều lô

Ví dụ tài khoản doanh nghiệp có số dư khả dụng 100.000.000 đồng. Hai lô độc lập cùng được gửi:

- Lô A tổng cần dành 65.000.000 đồng.
- Lô B tổng cần dành 50.000.000 đồng.

Tổng yêu cầu 115.000.000 đồng vượt số dư. Nếu A được chấp nhận và giữ tiền trước, số dư khả dụng còn 35.000.000 đồng; B phải được kiểm tra lại và không thể được chấp nhận toàn bộ nếu không có thấu chi hợp lệ.

Không để hai lô cùng đọc số dư cũ 100.000.000 đồng rồi cùng giữ tiền vượt khả năng. Nếu chính sách cho phép partial, việc chọn khoản nào trong lô B được thực hiện phải theo quy tắc đã công bố, không tự chọn tùy tiện.

### 17.4. Hàng đợi và thứ tự xử lý

Nếu ngân hàng xếp nhiều lô chờ:

- Xác định thứ tự theo thời điểm nhận hoặc lớp ưu tiên đã được công bố.
- Không thay đổi thứ tự chỉ vì lô có nhiều nhân viên hoặc giá trị cao.
- Bảo đảm lô đến ngày trả lương được xử lý theo cam kết.
- Theo dõi tuổi lô và tuổi từng khoản chờ.
- Chuyển cấp khi vượt thời gian SLA hoặc phiên thanh toán bị gián đoạn.

## 18. Báo cáo kết quả cho doanh nghiệp và người nhận

### 18.1. Báo cáo cấp lô

Báo cáo cấp lô nên có:

- Mã lô, kỳ lương và ngày thực hiện.
- Tổng số khoản và tổng tiền khai báo.
- Số khoản/tổng tiền hoàn tất.
- Số khoản/tổng tiền đang chờ.
- Số khoản/tổng tiền bị từ chối hoặc hoàn trả.
- Tổng phí đã thu, được hoàn và còn chờ.
- Tổng tiền đã ghi Nợ tài khoản doanh nghiệp.
- Mã tham chiếu và thời điểm tạo báo cáo.

Không hiển thị lô là thành công toàn bộ nếu còn khoản chưa rõ hoặc bị từ chối. Trạng thái tổng phải phản ánh đúng các khoản thành viên.

### 18.2. Báo cáo từng người nhận

Báo cáo chi tiết có thể gồm:

- Mã nhân viên/tham chiếu.
- Tên và tài khoản nhận được che theo quyền.
- Số tiền yêu cầu.
- Số tiền đã ghi Nợ/đã gửi.
- Phí thuộc khoản nếu có.
- Trạng thái cuối và mã lý do.
- Mã tham chiếu thanh toán.

Doanh nghiệp cần chi tiết để đối chiếu bảng lương và xử lý người chưa nhận. Tuy nhiên, báo cáo chỉ được cung cấp cho người có quyền; không gửi toàn bộ dữ liệu lương cho nhân viên chỉ vì họ có một khoản trong lô.

### 18.3. Thông báo cho nhân viên

Nhân viên chỉ cần được thông báo về khoản của chính mình:

- Khoản thanh toán từ doanh nghiệp nào.
- Số tiền và loại tiền được ghi Có.
- Ngày giá trị/ngày ghi Có nếu có.
- Mã tham chiếu hoặc nội dung trả lương.
- Thông tin hỗ trợ tra soát khi chưa nhận được tiền.

Không gửi danh sách nhân viên khác, tổng lương toàn công ty hoặc báo cáo cấp lô cho người nhận cá nhân.

## 19. Các ngoại lệ nghiệp vụ thường gặp

| Tình huống | Rủi ro | Quy tắc xử lý |
|---|---|---|
| Tổng đầu lô không khớp tổng chi tiết | Sai tổng tiền cần dành hoặc ghi Nợ | Từ chối/chờ sửa trước khi chấp nhận |
| Số lượng đầu lô khác số dòng | Thiếu hoặc thừa khoản thanh toán | Yêu cầu xác nhận và đối chiếu lại |
| Mã khoản trùng trong cùng lô | Một nhân viên có thể nhận hai lần do lỗi dữ liệu | Kiểm tra chứng từ và mã nghĩa vụ; không tự xóa |
| Một tài khoản nhận sai | Tiền đến nhầm người | Dừng khoản trước gửi; sau gửi thì tra soát/recall |
| Một nhân viên có hai khoản riêng | Gộp nhầm hai nghĩa vụ | Giữ hai mã khoản riêng nếu chỉ thị độc lập |
| Tài khoản người nhận đã đóng | Không thể ghi Có | Từ chối khoản và trả lý do phù hợp |
| Tên người hưởng sai khác | Có thể sai người hoặc khác cách viết | Áp dụng quy tắc xác minh tên của tuyến |
| Một khoản vượt hạn mức | Gửi vượt quyền | Từ chối hoặc yêu cầu phê duyệt bổ sung |
| Thiếu tiền tại ngày thực hiện | Lô tương lai không đủ nguồn | Áp dụng all-or-nothing/partial theo hợp đồng |
| Lô bị sửa sau phê duyệt | Nội dung thực hiện khác nội dung đã duyệt | Lưu phiên bản và yêu cầu duyệt lại khi trọng yếu |
| Một khoản bị từ chối trong lô partial | Trạng thái tổng dễ gây hiểu nhầm | Trả kết quả riêng và tổng hợp “hoàn tất có ngoại lệ” |
| Lô bị gửi lại sau timeout | Trả lương trùng | Tra cứu mã lô và mã khoản trước retry |
| Chỉ một khoản chưa rõ kết quả | Gửi lại cả lô có thể trùng các khoản khác | Tra soát từng khoản; chỉ xử lý phần đủ căn cứ |
| Hai lô hợp lệ cùng kỳ | Nhầm lương và thưởng là trùng | Kiểm tra mã lô, mục đích và phê duyệt riêng |
| Phí thu cho khoản thất bại | Thu sai phí | Đối chiếu thời điểm thu và biểu phí |
| Báo cáo lộ lương nhân viên | Vi phạm bảo mật | Phân quyền, che dữ liệu và kiểm soát xuất tệp |
| Lô hoàn tất nhưng một khoản bị trả lại sau đó | Trạng thái tổng không phản ánh hoàn trả | Cập nhật khoản và tổng hợp ngoại lệ sau hoàn trả |
| Tổng ghi Nợ không khớp tiền thành công | Sai phí, khoản giữ hoặc bút toán | Đối soát từng khoản và phí |
| Một lô có nhiều loại tiền không được hỗ trợ | Tổng tiền không thể cộng đúng | Tách lô hoặc dùng sản phẩm hỗ trợ theo quy tắc |
| Lệnh bị hủy sau khi một số khoản đã gửi | Đảo cả lô sai | Hủy phần chưa gửi; recall phần đã gửi nếu được phép |

## 20. Bài tập tự đối chiếu

### 20.1. Dữ kiện

Công ty Bình Minh gửi lô trả lương tháng 01/2027, ngày thực hiện 05/02/2027. Lô dùng VND, doanh nghiệp chịu phí 5.500 đồng cho mỗi khoản chuyển ra ngân hàng khác.

| Mã khoản | Nhân viên | Số tiền chuyển | Kết quả kiểm tra trước gửi |
|---|---|---:|---|
| BM-001 | Nguyễn Hà | 16.000.000 | Hợp lệ |
| BM-002 | Trần Khoa | 21.500.000 | Hợp lệ |
| BM-003 | Lê My | 14.000.000 | Tài khoản nhận không hợp lệ |
| BM-004 | Phạm Sơn | 18.500.000 | Hợp lệ |

Phần đầu lô khai báo 4 khoản và tổng tiền 70.000.000 đồng. Chính sách cho phép xử lý một phần. Phí 5.500 đồng chỉ thu cho khoản được phát hành thành công. Tài khoản nguồn có số dư sổ cái 100.000.000 đồng, có khoản giữ khác 8.000.000 đồng, không có thấu chi.

### 20.2. Yêu cầu tự giải

1. Kiểm tra tổng tiền chi tiết có khớp đầu lô không.
2. Tính tổng phí dự kiến nếu cả bốn khoản đều thành công.
3. Tính tổng tiền cần dành và số dư khả dụng sau khi giữ toàn lô.
4. Nếu BM-003 bị từ chối trước gửi, tính tổng tiền lương thành công, phí thực tế và phần giữ được giải phóng.
5. Tính số dư sổ cái và số dư khả dụng sau khi ba khoản hợp lệ được ghi sổ.
6. Nếu kênh bị timeout sau khi BM-002 đã gửi, cần tra cứu những gì trước khi retry?

### 20.3. Đáp án tự kiểm tra

Tổng tiền chi tiết:

~~~text
16.000.000 + 21.500.000 + 14.000.000 + 18.500.000
= 70.000.000 đồng
~~~

Tổng phí nếu cả bốn thành công:

~~~text
4 x 5.500 = 22.000 đồng
~~~

Tổng tiền cần dành nếu cả bốn thành công:

~~~text
70.000.000 + 22.000 = 70.022.000 đồng
~~~

Số dư khả dụng trước lô là 100.000.000 - 8.000.000 = 92.000.000 đồng. Sau khi giữ toàn bộ lô:

~~~text
92.000.000 - 70.022.000
= 21.978.000 đồng
~~~

BM-003 bị từ chối trước gửi. Tổng tiền lương thành công:

~~~text
16.000.000 + 21.500.000 + 18.500.000
= 56.000.000 đồng
~~~

Phí thực tế:

~~~text
3 x 5.500 = 16.500 đồng
~~~

Tổng ghi Nợ:

~~~text
56.000.000 + 16.500 = 56.016.500 đồng
~~~

Phần giữ giải phóng cho BM-003:

~~~text
14.000.000 + 5.500 = 14.005.500 đồng
~~~

Sau khi ba khoản thành công được ghi sổ:

~~~text
Số dư sổ cái = 100.000.000 - 56.016.500
             = 43.983.500 đồng

Số dư khả dụng = 43.983.500 - 8.000.000
               = 35.983.500 đồng
~~~

Khi BM-002 timeout, phải tra cứu mã lô, mã khoản, mã thông điệp, trạng thái clearing/ngân hàng nhận, bút toán và khoản giữ. Nếu đã gửi hoặc có kết quả cuối, trả trạng thái gốc; không ghi Nợ hoặc gửi lại khoản BM-002 lần hai. Nếu chưa gửi và không còn xử lý dở dang, chỉ tiếp tục khoản đó theo quy tắc; không gửi lại toàn lô.

## 21. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra lô chi lương và dữ liệu từng người nhận từ lúc tiếp nhận đến khi đối soát. Hạn mức, phí, ngày trả và quyền truy cập thực tế phải theo hợp đồng sản phẩm và chính sách đã được phê duyệt.

### 21.1. Cấu trúc và tính nhất quán của lô

1. **Đúng chủ thể:** Lô liên kết với đúng CIF doanh nghiệp và tài khoản nguồn.
2. **Đúng số lượng:** Số lượng khoản trong phần đầu lô khớp số dòng chi tiết.
3. **Đúng tổng tiền:** Tổng tiền khai báo khớp tổng số tiền của từng người nhận.
4. **Đúng loại tiền:** Các khoản cùng loại tiền được cộng đúng; nhiều loại tiền được tách tổng phụ và quy đổi theo quy tắc.
5. **Mã khoản duy nhất:** Mã từng khoản không trùng trong phạm vi lô.
6. **Đúng ngày:** Ngày lập, ngày nhận, ngày phê duyệt và ngày thực hiện được lưu riêng.
7. **Phiên bản:** Thay đổi lô sau phê duyệt lưu được dữ liệu trước/sau và lý do.

### 21.2. Thông tin từng người nhận

8. **Đủ trường:** Mỗi khoản có mã tham chiếu, tên người hưởng, tài khoản, ngân hàng nhận, số tiền, loại tiền và ngày giá trị.
9. **Đúng định dạng:** Tài khoản và mã ngân hàng đáp ứng quy tắc của tuyến.
10. **Xác minh người hưởng:** Sai khác tên được xử lý theo quy tắc đối chiếu của kênh; không tự sửa dữ liệu.
11. **Tài khoản không hợp lệ:** Khoản có tài khoản đóng/sai/không nhận tiền bị từ chối hoặc chờ xử lý theo quy tắc.
12. **Hai khoản cùng người:** Hai khoản riêng cho cùng nhân viên được giữ riêng khi có mã, mục đích và chỉ thị độc lập.
13. **Không suy diễn bảng lương:** Ngân hàng chuyển số tiền ròng được chỉ thị; không tự tính lại lương gộp/khấu trừ nếu dịch vụ không bao gồm.

### 21.3. Quyền, bảo mật và trạng thái

14. **Đúng người lập:** Người lập có quyền tạo và gửi lô trên tài khoản nguồn.
15. **Đúng phê duyệt:** Lô đáp ứng số lượng chữ ký, cấp duyệt và ngưỡng giá trị.
16. **Duyệt lại khi đổi:** Thay đổi trọng yếu về số tiền, người nhận, tài khoản nguồn hoặc ngày thực hiện kích hoạt kiểm tra/phê duyệt lại.
17. **Phân quyền xem:** Nhân viên chỉ xem khoản của mình; người có quyền doanh nghiệp xem đúng phạm vi được cấp.
18. **Che dữ liệu:** Báo cáo và tệp xuất che thông tin theo vai trò; không lộ toàn bộ tài khoản/lương cho người không có quyền.
19. **Tách trạng thái:** Trạng thái lô không thay thế trạng thái từng khoản.
20. **Không báo thành công giả:** Lô có khoản chờ/từ chối không được hiển thị là thành công toàn bộ.

### 21.4. Số dư, phí và thực hiện

21. **Tổng tiền cần dành:** Tiền chuyển và phí/thuế được tính đúng theo bên chịu phí.
22. **Giữ chỗ:** Khi giữ toàn lô, số dư sổ cái không đổi và số dư khả dụng giảm đúng tổng giữ.
23. **Không giữ trùng:** Giữ tổng lô và giữ từng khoản không làm giảm khả dụng hai lần.
24. **Ghi sổ:** Khoản thành công ghi Nợ doanh nghiệp và đối ứng clearing/tiền gửi người hưởng đúng số tiền.
25. **Phí:** Phí chỉ thu theo khoản/lô và thời điểm đã thỏa thuận; khoản bị từ chối không bị thu phí thành công trái chính sách.
26. **Partial:** Khi chính sách cho phép xử lý một phần, chỉ khoản hợp lệ được thực hiện và khoản lỗi có kết quả riêng.
27. **All-or-nothing:** Khi hợp đồng quy định toàn bộ hoặc không, lỗi điều kiện trước điểm chốt làm lô dừng theo quy tắc, không tự chuyển sang partial.
28. **Giải phóng:** Khoản bị từ chối/hủy giải phóng đúng phần giữ và hạn mức; không ảnh hưởng khoản đã hoàn tất.
29. **Hoàn trả:** Khoản bị ngân hàng nhận trả sau ghi sổ được hoàn theo số tiền thực nhận, liên kết đúng mã khoản.

### 21.5. Retry, tải cao và đối soát

30. **Retry cùng lô:** Cùng mã lô và cùng nội dung được gửi lại chỉ trả trạng thái gốc; không giữ tiền, ghi Nợ hoặc phát hành các khoản lần hai.
31. **Xung đột mã:** Cùng mã lô nhưng khác tài khoản nguồn, tổng tiền hoặc danh sách người nhận bị từ chối và đưa vào tra soát.
32. **Retry từng khoản:** Chỉ khoản được xác nhận chưa gửi/được phép xử lý lại mới tiếp tục; không gửi lại khoản đã hoàn tất.
33. **Hai lô hợp lệ:** Hai lô có mã, kỳ/mục đích và phê duyệt riêng được xử lý độc lập nếu đủ điều kiện.
34. **Cạnh tranh số dư:** Nhiều lô cùng tài khoản không được cùng sử dụng một số dư khả dụng cũ để chấp nhận vượt tiền.
35. **Độ trễ:** Báo cáo có p50, p95, p99 và tỷ lệ timeout cho tiếp nhận lô, kiểm tra khoản, phê duyệt, giữ tiền, gửi và đối soát.
36. **Giao dịch chưa rõ:** Timeout không tự động bị coi là thất bại; tra cứu mã lô và mã khoản trước khi retry.
37. **Đối soát tổng:** Tổng tiền thành công, đang chờ, bị từ chối, hoàn trả và hủy khớp với tổng lô theo từng loại tiền.
38. **Đối soát từng người:** Mỗi khoản khớp lệnh gốc, tài khoản nhận, số tiền, phí, trạng thái và bút toán.
39. **Đối soát cuối ngày:** Khoản ghi Nợ chưa gửi, khoản gửi chưa có kết quả, giữ chưa giải phóng và hoàn trả chưa ghi Có được đưa vào danh sách ngoại lệ.
40. **Dấu vết:** Mọi thay đổi, phê duyệt, truy cập, tải báo cáo, gửi, hủy và điều chỉnh lưu người thực hiện, thời điểm, lý do và mã tham chiếu.

## 22. Nguyên tắc vận hành xuyên suốt

Lô chi lương là tập hợp các khoản thanh toán riêng. Phần đầu lô kiểm soát doanh nghiệp, tài khoản nguồn, kỳ lương, ngày thực hiện, số lượng và tổng tiền; chi tiết từng người nhận xác định ai nhận, nhận vào tài khoản nào, số tiền bao nhiêu và trạng thái cuối ra sao. Tổng lô phải khớp tổng các khoản, nhưng tổng đúng không thay thế việc kiểm tra từng người nhận.

Ngân hàng cần quản lý riêng trạng thái lô và trạng thái từng khoản, phân biệt xử lý toàn bộ với xử lý một phần, đồng thời công khai cách giữ tiền và thu phí. Khi một khoản bị từ chối, chỉ giải phóng hoặc hoàn trả phần liên quan; không đảo cả lô đã có khoản hoàn tất. Thông tin lương và tài khoản cá nhân chỉ được hiển thị theo quyền.

Một lô gửi lại cùng mã không được tạo thêm lần trả lương; hai lô hoặc hai khoản độc lập vẫn có thể hợp lệ nếu có chỉ thị và phê duyệt riêng. Khi kết quả chưa rõ, phải tra cứu từng mã khoản trước khi gửi lại. Trong tải cao, độ trễ thấp phải đi cùng tính đúng của tổng tiền, số dư, phí, trạng thái từng người nhận và khả năng đối soát toàn bộ lô đến từng khoản.
