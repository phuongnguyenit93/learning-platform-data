# Chi lương, chi nhà cung cấp và ưu tiên nguồn tiền

Quản lý dòng tiền doanh nghiệp trong ngân hàng tập trung vào việc giúp doanh nghiệp nhìn thấy số tiền thực sự có thể sử dụng, chuẩn bị đủ nguồn cho các khoản chi đến hạn và thực hiện lệnh thanh toán theo đúng thứ tự đã được doanh nghiệp phê duyệt. Hai nhóm chi thường xuyên có ảnh hưởng trực tiếp đến hoạt động là chi lương và chi nhà cung cấp. Khi nguồn tiền không đủ cho toàn bộ kế hoạch, ngân hàng phải thực thi quy tắc ưu tiên và giới hạn đã được khách hàng ủy quyền, đồng thời phản ánh chính xác khoản nào đã chi, khoản nào đang chờ và khoản nào chưa được thực hiện.

Phải phân biệt **ưu tiên thanh toán** với **quyền tự quyết định thay khách hàng**. Doanh nghiệp xác định nghĩa vụ, thứ tự ưu tiên, tài khoản nguồn, hạn mức và người phê duyệt. Ngân hàng kiểm tra điều kiện tài khoản, thẩm quyền, số dư khả dụng, hạn mức tín dụng đã cấp và quy tắc thanh toán; ngân hàng không tự chọn nhà cung cấp nào được trả trước nếu khách hàng chưa ủy quyền.

Nội dung tập trung vào chi lương, chi nhà cung cấp và ưu tiên nguồn tiền: lập kế hoạch dòng tiền, chọn nguồn hợp lệ, kiểm tra số dư/hạn mức, tạo và duyệt lô chi, xử lý thiếu tiền, ghi sổ, nhận diện lệnh gửi lại và đối soát. Không đi sâu vào nghiệp vụ tính lương của phòng nhân sự hoặc quy trình mua hàng nội bộ của doanh nghiệp.

## 1. Các bên và trách nhiệm trong luồng thanh toán

| Bên | Vai trò | Trách nhiệm nghiệp vụ |
|---|---|---|
| Doanh nghiệp/Corporate | Chủ tài khoản và chủ thể ra lệnh chi. | Lập danh sách người nhận, hóa đơn/nghĩa vụ, chọn nguồn tiền, thiết lập thứ tự ưu tiên và phê duyệt lệnh. |
| Người lập lệnh/Maker | Nhập hoặc tải dữ liệu thanh toán. | Kiểm tra nội dung, tài khoản nguồn, người nhận, số tiền, ngày thanh toán và mã tham chiếu. |
| Người kiểm soát/Approver | Người có thẩm quyền duyệt. | Kiểm tra lệnh theo hạn mức, ma trận phân quyền và quy tắc hai cấp kiểm soát. |
| Ngân hàng phục vụ doanh nghiệp | Quản lý tài khoản, hạn mức và thực hiện thanh toán. | Kiểm tra ủy quyền, số dư khả dụng, giới hạn, dữ liệu người nhận, giờ cắt lệnh và trạng thái thanh toán. |
| Ngân hàng người nhận | Ngân hàng nhận tiền cho nhân viên/nhà cung cấp. | Tiếp nhận và ghi Có người thụ hưởng hoặc trả lại giao dịch theo quy tắc thanh toán. |
| Nhân viên | Người nhận lương. | Nhận khoản tiền lương ròng theo dữ liệu doanh nghiệp đã phê duyệt. |
| Nhà cung cấp | Người thụ hưởng thanh toán thương mại. | Nhận tiền theo hóa đơn/hợp đồng và thông tin tài khoản đã đăng ký. |

Ngân hàng không xác nhận thay doanh nghiệp rằng nhân viên đã làm đủ công, hàng hóa đã được giao hoặc hóa đơn đã được nghiệm thu, trừ khi một dịch vụ riêng có phạm vi xác minh đó. Trách nhiệm của ngân hàng là thực hiện lệnh thanh toán đúng chủ tài khoản, đúng người phê duyệt, đúng số tiền, đúng người thụ hưởng và đúng điều kiện dịch vụ.

## 2. Phân biệt chi lương và chi nhà cung cấp

| Tiêu chí | Chi lương | Chi nhà cung cấp |
|---|---|---|
| Căn cứ thanh toán | Bảng lương đã được doanh nghiệp phê duyệt. | Hóa đơn, hợp đồng, đơn đặt hàng, biên bản nghiệm thu hoặc lịch thanh toán theo quy trình doanh nghiệp. |
| Người nhận | Danh sách nhân viên, có thể gồm nhiều tài khoản cá nhân. | Doanh nghiệp/hộ kinh doanh/cá nhân cung cấp hàng hóa hoặc dịch vụ. |
| Tính chất | Thường có chu kỳ cố định, số lượng giao dịch lớn, dữ liệu nhạy cảm. | Theo hạn thanh toán, điều khoản hợp đồng, mức độ quan trọng của hàng hóa/dịch vụ. |
| Cách gửi | Lô trả lương hoặc lệnh riêng theo cấu hình. | Lệnh đơn hoặc lô thanh toán nhiều hóa đơn/nhà cung cấp. |
| Rủi ro dữ liệu | Sai tài khoản nhân viên, nhân viên nghỉ việc, trả trùng kỳ lương, lộ thông tin lương. | Thay đổi tài khoản nhà cung cấp giả mạo, trùng hóa đơn, sai số tiền, trả sai pháp nhân. |
| Xử lý lỗi | Có thể từ chối cả lô hoặc từng dòng tùy cấu hình đã duyệt. | Có thể xử lý từng hóa đơn/lệnh; phải giữ liên kết giữa hóa đơn và thanh toán. |

Chi lương và chi nhà cung cấp có thể dùng cùng tài khoản thanh toán doanh nghiệp, nhưng không nên mất dấu mục đích chi. Mỗi lệnh cần có mã loại chi, mã kỳ lương hoặc mã hóa đơn/hợp đồng để đối chiếu và báo cáo.

## 3. Lập kế hoạch dòng tiền trước ngày chi

Doanh nghiệp cần dự báo số tiền vào và ra theo ngày giá trị, không chỉ theo ngày tạo lệnh. Một kế hoạch chi có thể gồm:

- Lương ròng phải trả cho nhân viên.
- Thuế, bảo hiểm và các nghĩa vụ bắt buộc đến hạn.
- Nhà cung cấp thiết yếu ảnh hưởng đến sản xuất, vận hành hoặc dịch vụ khách hàng.
- Nhà cung cấp theo hợp đồng có điều khoản phạt chậm trả hoặc chiết khấu thanh toán sớm.
- Tiền gốc/lãi vay và nghĩa vụ tài chính khác.
- Chi phí vận hành thông thường.
- Số dư tối thiểu doanh nghiệp muốn duy trì cho giao dịch phát sinh.

Kế hoạch phải chỉ rõ ngày cần tiền, ngày gửi lệnh, ngày giá trị dự kiến, đồng tiền, tài khoản nguồn và mức ưu tiên. Không đưa một khoản thu dự kiến vào nguồn chi chắc chắn nếu chưa xác định khả năng nhận tiền và ngày giá trị.

### 3.1. Phân biệt số dư hiện tại và nguồn tiền dự kiến

| Nguồn | Có thể tính vào khả năng chi? | Điều kiện |
|---|---|---|
| Số dư khả dụng hiện tại | Có. | Đã trừ khoản giữ chỗ, phong tỏa, giao dịch ghi Nợ đang chờ và các giới hạn sử dụng. |
| Tiền chuyển đến đã quyết toán | Có. | Đã được ghi Có và có ngày giá trị sử dụng được. |
| Khoản phải thu dự kiến | Chưa chắc chắn. | Chỉ đưa vào dự báo; không dùng để duyệt lệnh chi trước khi nhận tiền hoặc có cơ chế tài trợ được phê duyệt. |
| Lệnh chuyển đến pending/unknown | Không coi là tiền sẵn có. | Chờ xác nhận quyết toán và ngày giá trị. |
| Hạn mức thấu chi còn khả dụng | Có điều kiện. | Hạn mức đã được cấp, còn hiệu lực, chưa bị khóa và giao dịch thuộc mục đích/phạm vi được sử dụng. |
| Khoản vay ngắn hạn đã phê duyệt nhưng chưa giải ngân | Chưa. | Chỉ tính sau khi giải ngân và tiền được ghi Có theo ngày giá trị. |
| Tiền gửi có kỳ hạn | Không mặc nhiên. | Chỉ sử dụng sau khi khách hàng yêu cầu tất toán/rút trước hạn và ngân hàng xác nhận số tiền, lãi bị điều chỉnh, thời điểm có tiền. |
| Tiền ở tài khoản khác trong cùng ngân hàng | Không tự động. | Cần lệnh chuyển nội bộ hoặc chỉ thị sweep/pooling đã được ủy quyền. |
| Tiền ở ngân hàng khác | Không tự động. | Cần chuyển tiền và xác nhận nhận được; không giả định có thể dùng ngay. |

### 3.2. Số dư khả dụng và hạn mức

Số dư khả dụng là căn cứ để quyết định một lệnh có thể được thực hiện ngay hay không. Công thức cụ thể tùy sản phẩm, nhưng cần xét:

- Số dư ghi sổ.
- Khoản phong tỏa hoặc ký quỹ.
- Khoản giữ chỗ cho lệnh đã được chấp nhận nhưng chưa quyết toán.
- Giao dịch ghi Nợ đang chờ.
- Giao dịch ghi Có chưa đủ điều kiện sử dụng.
- Hạn mức thấu chi còn khả dụng, nếu được phép.
- Hạn mức giao dịch/ngày và hạn mức theo kênh.

Ví dụ tài khoản doanh nghiệp có số dư ghi sổ 2 tỷ đồng, phong tỏa 300 triệu, lệnh chi đã được chấp nhận đang chờ 500 triệu và khoản ghi Có 200 triệu chưa được quyết toán, chưa nằm trong số dư ghi sổ. Nếu không có thấu chi, số dư khả dụng tham khảo là 2 tỷ - 300 triệu - 500 triệu = 1,2 tỷ đồng; khoản ghi Có chưa quyết toán không được cộng thêm. Không thể lấy 2 tỷ đồng trên sao kê làm căn cứ duyệt thêm 1,5 tỷ đồng chi lương và nhà cung cấp.

Hạn mức thấu chi không phải tiền gửi của doanh nghiệp. Nếu được sử dụng, hệ thống phải hiển thị riêng phần tiền gửi và phần dư nợ thấu chi, đồng thời kiểm tra lãi, phí, thời hạn và điều kiện sử dụng.

## 4. Xác định thứ tự ưu tiên thanh toán

Thứ tự ưu tiên là quy tắc do doanh nghiệp phê duyệt trong phạm vi pháp luật, hợp đồng và ủy quyền. Ngân hàng có thể cung cấp công cụ xếp lịch, nhóm lệnh, cảnh báo thiếu tiền và thực thi theo thứ tự đã đăng ký; ngân hàng không tự thay đổi thứ tự đó.

Một cấu trúc ưu tiên tham khảo:

| Mức ưu tiên | Nhóm nghĩa vụ | Căn cứ xem xét |
|---|---|---|
| P0 | Nghĩa vụ có thời hạn pháp lý hoặc lệnh thanh toán bắt buộc đã đến hạn. | Quy định, quyết định có thẩm quyền, ngày đến hạn không thể trì hoãn. |
| P1 | Chi lương và khoản chi cho người lao động đến hạn. | Lịch trả lương, cam kết với người lao động và chính sách doanh nghiệp. |
| P2 | Nhà cung cấp thiết yếu duy trì hoạt động. | Nguy cơ dừng sản xuất, mất dịch vụ, thiếu nguyên liệu hoặc vi phạm SLA. |
| P3 | Nhà cung cấp có khoản đến hạn, phạt chậm trả hoặc chiết khấu thanh toán sớm. | Điều khoản hợp đồng, chi phí chậm trả và lợi ích chiết khấu. |
| P4 | Nhà cung cấp thông thường và chi phí vận hành có thể lên lịch. | Ngày đến hạn, ngân sách và dòng tiền dự kiến. |

Đây chỉ là mô hình minh họa. Doanh nghiệp có thể đặt thứ tự khác; nghĩa vụ pháp lý và các hạn chế tài khoản phải được xử lý theo quy định, không thể bị bỏ qua bằng một quy tắc ưu tiên nội bộ.

### 4.1. Tiêu chí xếp thứ tự trong cùng một nhóm

Nếu nhiều khoản cùng mức ưu tiên, doanh nghiệp có thể sắp xếp theo:

- Ngày đến hạn sớm hơn.
- Mức phạt hoặc lãi chậm trả nếu thanh toán muộn.
- Mức chiết khấu được hưởng nếu thanh toán trước hạn.
- Mức độ ảnh hưởng đến chuỗi cung ứng.
- Số tiền tối thiểu cần trả để duy trì giao hàng/dịch vụ.
- Tính chất không thể chia nhỏ của nghĩa vụ.
- Đồng tiền và tài khoản nguồn tương ứng.

Không xếp ưu tiên chỉ theo số tiền nhỏ nhất hoặc nhà cung cấp quen thuộc. Phải có quy tắc nhất quán và người có thẩm quyền phê duyệt ngoại lệ.

### 4.2. Nguyên tắc không chia nhỏ nghĩa vụ tùy tiện

Một hóa đơn có thể cho phép thanh toán nhiều đợt, nhưng ngân hàng không tự quyết định trả một phần nếu chỉ thị yêu cầu thanh toán toàn bộ. Với chi lương, việc trả một phần cho một số nhân viên và bỏ sót người khác có thể tạo rủi ro quan hệ lao động; chỉ thực hiện nếu doanh nghiệp đã phê duyệt cách xử lý từng dòng.

Nếu nguồn tiền không đủ, hệ thống phải áp dụng một trong các chính sách đã được cấu hình:

1. Từ chối toàn bộ lô nếu lô được chỉ thị all-or-nothing.
2. Thực hiện từng dòng theo thứ tự ưu tiên nếu doanh nghiệp cho phép partial execution.
3. Giữ lệnh ở trạng thái chờ nguồn tiền đến thời điểm hết hạn nếu doanh nghiệp cho phép queue/hold.
4. Thực hiện một phần theo số tiền đã được chỉ thị rõ; phần còn lại tạo nghĩa vụ chờ riêng.

Không tự chuyển từ all-or-nothing sang partial execution để tận dụng số tiền còn lại.

## 5. Ưu tiên nguồn tiền trước khi gửi lệnh

Ưu tiên thanh toán quyết định khoản nào được trả trước; ưu tiên nguồn tiền quyết định tiền sẽ lấy từ đâu. Hai quyết định phải được phê duyệt và kiểm tra riêng.

Một thứ tự nguồn tiền có thể được doanh nghiệp cấu hình:

1. Số dư khả dụng tại tài khoản chi chính.
2. Chuyển nội bộ từ tài khoản thu về tài khoản chi theo chỉ thị đã đăng ký.
3. Tiền thu đã quyết toán từ khách hàng trong ngày.
4. Hạn mức thấu chi/working capital đã được cấp và còn khả dụng.
5. Nguồn tài trợ ngắn hạn đã phê duyệt và thực sự giải ngân.
6. Tất toán tiền gửi có kỳ hạn hoặc nguồn đầu tư thanh khoản theo yêu cầu riêng của doanh nghiệp.

Ngân hàng phải kiểm tra mỗi nguồn có thể sử dụng cho lệnh đó hay không. Ví dụ tài khoản ký quỹ, tài khoản chuyên dùng hoặc tài khoản bị phong tỏa không được coi là nguồn tiền tự do. Hạn mức thấu chi chỉ được dùng nếu doanh nghiệp đã có hợp đồng, quyền sử dụng và hạn mức còn hiệu lực.

### 5.1. Chuyển tiền giữa các tài khoản doanh nghiệp

Doanh nghiệp có thể có tài khoản thu tiền, tài khoản chi lương và tài khoản chi nhà cung cấp. Việc chuyển tiền từ tài khoản thu sang tài khoản chi có thể được thực hiện bằng lệnh nội bộ hoặc cơ chế sweeping/pooling.

Trước khi chuyển:

- Xác minh các tài khoản thuộc đúng pháp nhân hoặc có ủy quyền hợp lệ.
- Kiểm tra đồng tiền và quy tắc quy đổi nếu khác đồng tiền.
- Xác định số tiền tối thiểu cần giữ lại tại tài khoản thu.
- Kiểm tra lệnh chuyển nội bộ có ảnh hưởng đến khoản phong tỏa, ký quỹ hoặc hạn mức không.
- Lưu mã giao dịch gốc và ngày giá trị.

Không tự động chuyển tiền từ tài khoản công ty con sang công ty mẹ hoặc ngược lại nếu chưa có cấu trúc pháp lý, thỏa thuận và ủy quyền phù hợp. Số dư nhìn thấy trong một tập đoàn không mặc nhiên là tiền có thể sử dụng chung.

### 5.2. Duy trì số dư tối thiểu

Doanh nghiệp có thể đặt mức tiền tối thiểu tại tài khoản vận hành để đáp ứng giao dịch phát sinh, phí ngân hàng, hoàn trả hoặc khoản ghi Nợ đến muộn. Nếu tài khoản có số dư khả dụng 1,2 tỷ nhưng doanh nghiệp đặt mức dự trữ 100 triệu, số tiền được phân bổ cho kế hoạch chi chỉ còn 1,1 tỷ.

Mức dự trữ là chính sách quản trị nội bộ. Ngân hàng chỉ áp dụng như một ràng buộc thực thi nếu doanh nghiệp đã cấu hình/ủy quyền rõ ràng; nếu chỉ là chỉ tiêu dự báo thì không được tự động phong tỏa số tiền đó.

## 6. Lập và kiểm tra lô chi lương

Lô chi lương thường chứa nhiều dòng thanh toán cho nhân viên. Một lô có thể được gửi qua cổng ngân hàng, file bảo mật, kết nối host-to-host hoặc API theo dịch vụ doanh nghiệp đăng ký.

Các trường dữ liệu điển hình:

- Mã lô và kỳ lương.
- Pháp nhân trả lương và tài khoản nguồn.
- Mã nhân viên hoặc mã người nhận.
- Họ tên người nhận theo yêu cầu kênh thanh toán.
- Số tài khoản, ngân hàng nhận và chi nhánh nếu cần.
- Số tiền ròng được trả.
- Đồng tiền.
- Nội dung chuyển tiền.
- Ngày thanh toán/ngày giá trị mong muốn.
- Mã dòng thanh toán duy nhất.

Ngân hàng kiểm tra định dạng, trường bắt buộc, tài khoản nguồn, quyền sử dụng dịch vụ, hạn mức lô, số lượng dòng, tổng số tiền, đồng tiền và dữ liệu người nhận theo khả năng dịch vụ. Việc tính lương gross/net, khấu trừ thuế và bảo hiểm thuộc trách nhiệm doanh nghiệp hoặc nhà cung cấp payroll; ngân hàng thực hiện số tiền đã được phê duyệt.

### 6.1. Bảo mật dữ liệu lương

Thông tin lương là dữ liệu nhạy cảm về quan hệ lao động và tài chính cá nhân. Quyền truy cập cần được giới hạn theo vai trò:

- Người lập lô có thể tải dữ liệu nhưng không nhất thiết có quyền duyệt.
- Người duyệt xem tổng tiền và thông tin cần thiết theo phân quyền.
- Người vận hành ngân hàng chỉ truy cập dữ liệu cần để xử lý và tra soát.
- Báo cáo tải xuống cần giới hạn trường dữ liệu, che thông tin khi phù hợp và lưu nhật ký.

Không gửi file lương qua kênh không được doanh nghiệp/ngân hàng chấp thuận. Khi sửa tài khoản nhận lương, phải xác minh theo quy trình của doanh nghiệp; không chấp nhận thay đổi qua email không xác thực.

### 6.2. Kiểm tra trùng và sai tài khoản nhân viên

Các kiểm tra quan trọng:

- Mã nhân viên và mã dòng không bị trùng trong cùng kỳ/lô.
- Tài khoản nhận có đúng định dạng và ngân hàng nhận.
- Dòng lương có số tiền hợp lệ, không âm và đúng đồng tiền.
- Người nhận đã được doanh nghiệp đưa vào danh sách được trả.
- Dòng lương đã thanh toán trong cùng kỳ không bị gửi lại thành khoản trả thứ hai ngoài ý muốn.
- Tổng tiền các dòng khớp tổng tiền lô đã phê duyệt.

Nếu một dòng sai tài khoản, xử lý theo cấu hình lô: từ chối dòng đó hay từ chối toàn bộ lô. Không tự thay tài khoản dựa trên tên gần giống hoặc lịch sử giao dịch.

## 7. Lập và kiểm tra lệnh chi nhà cung cấp

Lệnh chi nhà cung cấp cần liên kết với nghĩa vụ thương mại cụ thể:

- Mã nhà cung cấp và pháp nhân nhận tiền.
- Mã hóa đơn, hợp đồng hoặc đơn đặt hàng.
- Số tiền phải trả và số tiền đã thanh toán trước.
- Ngày đến hạn và ngày thanh toán dự kiến.
- Đồng tiền và tài khoản nhận.
- Điều khoản chiết khấu, phạt chậm trả hoặc thanh toán theo đợt.
- Tài khoản nguồn và mức ưu tiên.
- Người lập, người kiểm soát và người duyệt.

Ngân hàng có thể kiểm tra dữ liệu thanh toán, tài khoản, tên người thụ hưởng theo dịch vụ và danh sách cảnh báo. Ngân hàng không mặc nhiên xác minh hàng hóa đã giao hoặc hóa đơn có hợp lệ về thuế; doanh nghiệp phải kiểm soát chứng từ và nghĩa vụ cơ sở.

### 7.1. Thay đổi thông tin tài khoản nhà cung cấp

Thay đổi tài khoản nhận là rủi ro gian lận phổ biến. Doanh nghiệp cần xác minh độc lập yêu cầu thay đổi với đầu mối đã biết trước đó, áp dụng phê duyệt kép và thời gian chờ nếu chính sách yêu cầu. Ngân hàng thực hiện kiểm tra theo dịch vụ đã đăng ký, nhưng không nên coi email thông báo thay đổi tài khoản là căn cứ đủ để thay người thụ hưởng.

Nếu tên tài khoản không khớp hoặc thông tin người nhận bất thường, phải đưa vào trạng thái cần xác minh hoặc từ chối theo quy tắc kênh. Không tự chọn một tài khoản gần giống để thanh toán.

### 7.2. Thanh toán một phần và thanh toán nhiều hóa đơn

Một nhà cung cấp có thể có nhiều hóa đơn đến hạn. Doanh nghiệp phải chỉ rõ:

- Mỗi lệnh trả cho hóa đơn nào.
- Có được gộp nhiều hóa đơn thành một lần chuyển tiền hay không.
- Một hóa đơn có được thanh toán nhiều lần hay không.
- Phần còn thiếu được theo dõi ở đâu.
- Khoản chiết khấu được áp dụng khi trả trước hạn như thế nào.

Nếu một lệnh thanh toán gộp nhiều hóa đơn, cần lưu phân bổ chi tiết để doanh nghiệp và nhà cung cấp đối chiếu. Không chỉ ghi nội dung “thanh toán công nợ” nếu không có mã tham chiếu giúp xác định hóa đơn.

## 8. Ma trận phê duyệt và hạn mức chi

Một lệnh hợp lệ phải được tạo và duyệt bởi người có quyền theo hồ sơ ủy quyền. Các chiều hạn mức thường gồm:

- Hạn mức mỗi giao dịch.
- Hạn mức tổng một lô.
- Hạn mức tổng trong ngày.
- Hạn mức theo tài khoản nguồn.
- Hạn mức theo loại chi hoặc nhóm người thụ hưởng.
- Hạn mức theo kênh giao dịch.
- Hạn mức thấu chi hoặc tín dụng được sử dụng.

Ví dụ ma trận:

| Giá trị lệnh/lô | Người lập | Cấp duyệt | Điều kiện |
|---|---|---|---|
| Đến 100 triệu đồng | Kế toán thanh toán | Trưởng phòng tài chính | Không vượt hạn mức ngày và tài khoản nguồn đủ tiền. |
| Trên 100 đến 500 triệu đồng | Kế toán thanh toán | Trưởng phòng tài chính + một người đồng duyệt | Hai người duyệt độc lập. |
| Trên 500 triệu đồng | Kế toán trưởng | Giám đốc tài chính/người được ủy quyền | Kiểm tra hạn mức giao dịch, hạn mức ngày và nguồn tiền. |

Các mức trên chỉ là ví dụ; ngân hàng phải dùng ma trận được doanh nghiệp đăng ký. Người lập không được tự duyệt lệnh do mình tạo nếu chính sách yêu cầu maker-checker. Thay đổi hạn mức/người duyệt phải có hồ sơ cập nhật và ngày hiệu lực.

Nếu một lô có tổng tiền vượt hạn mức dù từng dòng riêng lẻ nhỏ, phải kiểm tra hạn mức lô và hạn mức ngày trên tổng số tiền. Không chia lô để né cấp phê duyệt.

## 9. Thực thi thứ tự ưu tiên khi nguồn tiền không đủ

Khi tổng số tiền chi vượt nguồn khả dụng, ngân hàng chỉ có thể tự động xếp thứ tự nếu doanh nghiệp đã đăng ký quy tắc và chấp thuận phương thức thực thi. Cần xác định rõ lô nào được xử lý trước, có được thực hiện một phần và lệnh nào phải giữ lại.

### 9.1. Ví dụ phân bổ nguồn tiền

Doanh nghiệp có 1.200.000.000 đồng khả dụng tại tài khoản chi. Các khoản cần thanh toán:

| Khoản chi | Số tiền | Ưu tiên đã được doanh nghiệp phê duyệt |
|---|---:|---|
| Lương nhân viên kỳ tháng | 700.000.000 | P1 |
| Thuế/bảo hiểm đến hạn | 150.000.000 | P0 |
| Nhà cung cấp nguyên liệu thiết yếu | 300.000.000 | P2 |
| Nhà cung cấp thông thường | 400.000.000 | P4 |
| **Tổng** | **1.550.000.000** |  |

Nếu doanh nghiệp xác nhận thứ tự P0, P1, P2, P4 và các khoản P0/P1/P2 phải trả toàn phần, kết quả dự kiến:

- Thuế/bảo hiểm: thanh toán 150 triệu; còn 1.050 triệu.
- Lương: thanh toán 700 triệu; còn 350 triệu.
- Nhà cung cấp thiết yếu: thanh toán 300 triệu; còn 50 triệu.
- Nhà cung cấp thông thường: giữ chờ hoặc từ chối theo chỉ thị; chưa thanh toán 400 triệu.

Sau ba nhóm ưu tiên, 50 triệu còn lại không đủ thanh toán toàn bộ 400 triệu cho nhà cung cấp thông thường. Chỉ thanh toán 50 triệu nếu hợp đồng và chỉ thị cho phép trả một phần; nếu không, giữ lệnh chờ hoặc từ chối theo cấu hình. Không tự chia 50 triệu cho nhà cung cấp.

Ví dụ này giả định không có khoản phong tỏa, phí hoặc lệnh chi khác phát sinh; khi vận hành phải tính lại số dư khả dụng ngay trước mỗi lần thực hiện.

### 9.2. Khi nguồn tiền đến sau

Nếu doanh nghiệp dự kiến nhận 500 triệu đồng vào buổi chiều nhưng khoản thu chưa được quyết toán, không được coi 500 triệu là nguồn sẵn có để cam kết chi buổi sáng. Khi tiền thực nhận:

- Cập nhật số dư khả dụng và ngày giá trị.
- Tính lại số còn phải trả của từng lệnh.
- Kiểm tra lệnh đã bị hủy hoặc hết hạn chưa.
- Chạy lại thứ tự ưu tiên theo phiên bản quy tắc còn hiệu lực.
- Yêu cầu phê duyệt lại nếu số tiền, ngày hoặc nguồn thay đổi vượt phạm vi đã duyệt.

Không tự khởi chạy lệnh đã bị từ chối trước đó nếu khách hàng không cho phép tự động thử lại.

## 10. Thiếu tiền: từ chối, chờ hay thanh toán một phần

Doanh nghiệp phải chọn chính sách cho từng loại lệnh:

| Chính sách | Cách xử lý | Tình huống phù hợp |
|---|---|---|
| All-or-nothing | Không ghi Nợ nếu không đủ toàn bộ số tiền và phí. | Lô lương cần bảo đảm tất cả nhân viên được trả cùng đợt; hóa đơn không cho phép thanh toán từng phần. |
| Line-by-line | Thực hiện từng dòng đủ điều kiện, dòng thiếu tiền bị giữ/từ chối. | Lô có nhiều nhà cung cấp độc lập và khách hàng đã chấp thuận xử lý từng dòng. |
| Queue/hold | Giữ lệnh chờ nguồn tiền đến thời hạn xác định. | Doanh nghiệp có nguồn thu trong ngày và cho phép ngân hàng thử thực hiện lại. |
| Partial amount | Chỉ ghi Nợ phần tiền đã được chỉ thị rõ. | Hóa đơn/hợp đồng cho phép trả từng phần hoặc khách hàng lập chỉ thị riêng. |

Nếu dùng queue/hold, phải có thời hạn hết hiệu lực, thứ tự lệnh, điều kiện hủy, số lần thử, thời điểm kiểm tra số dư và cách thông báo. Không giữ một lệnh vô thời hạn vì có thể gây nhầm lẫn số dư khả dụng và tạo cam kết chi ngoài ý muốn.

Nếu nhiều lệnh cùng chờ trên một tài khoản, phải giữ chỗ hoặc kiểm tra số dư tuần tự để không dùng cùng một khoản tiền cho hai lệnh. Thứ tự ưu tiên cần được áp dụng nhất quán khi tiền vào.

## 11. Lịch thanh toán, giờ cắt lệnh và ngày giá trị

Chi lương và chi nhà cung cấp thường có ngày đến hạn cố định. Doanh nghiệp cần gửi lệnh đủ sớm để đáp ứng giờ cắt lệnh, ngày nghỉ và thời gian xử lý của tuyến thanh toán.

Các mốc phải tách biệt:

- Ngày doanh nghiệp lập lệnh.
- Ngày người có thẩm quyền duyệt.
- Ngày ngân hàng nhận lệnh hợp lệ.
- Giờ cắt lệnh của kênh/sản phẩm.
- Ngày ngân hàng thực hiện ghi Nợ.
- Ngày giá trị của khoản ghi Nợ.
- Ngày ngân hàng người nhận ghi Có.

Không hứa tiền vào tài khoản nhân viên/nhà cung cấp trong cùng ngày chỉ vì doanh nghiệp gửi file trước giờ dự kiến. Thời gian phụ thuộc tuyến thanh toán, ngân hàng nhận, ngày làm việc và trạng thái giao dịch.

Với lệnh đặt lịch trong ngày nghỉ, phải xác định ngày xử lý theo quy tắc dịch vụ và chỉ thị khách hàng. Không tự dời ngày thanh toán nếu làm phát sinh vi phạm hợp đồng hoặc thay đổi kỳ lương.

## 12. Vòng đời một lô thanh toán

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Draft | Doanh nghiệp đang tạo lô. | Kiểm tra và gửi phê duyệt. |
| Uploaded/Received | Ngân hàng đã nhận file/lệnh. | Ghi thời điểm, mã lô và kiểm tra định dạng. |
| Validating | Kiểm tra dữ liệu, tài khoản, người nhận, hạn mức. | Trả lỗi theo từng dòng hoặc toàn lô theo cấu hình. |
| Rejected | Lô/dòng không đáp ứng điều kiện. | Nêu mã lỗi; doanh nghiệp sửa và tạo phiên bản/lệnh mới theo quy tắc. |
| Awaiting approval | Chờ đủ chữ ký/phê duyệt. | Không gửi thanh toán khi chưa đủ quyền. |
| Approved | Đã đủ phê duyệt. | Kiểm tra lại số dư/hạn mức tại thời điểm thực hiện. |
| Scheduled/Queued | Được đặt lịch hoặc giữ chờ nguồn tiền. | Theo dõi giờ cắt lệnh, ngày hết hạn và số dư. |
| Submitted | Đã gửi sang tuyến thanh toán. | Tra cứu mã giao dịch gốc; không gửi lại bằng mã mới khi chưa rõ kết quả. |
| Accepted/Settled | Đã được chấp nhận/quyết toán theo trạng thái tuyến. | Cập nhật ghi Nợ, báo cáo và phân bổ nghĩa vụ. |
| Returned | Giao dịch bị trả lại sau khi gửi. | Ghi nhận tiền về, khôi phục nguồn khả dụng và thông báo. |
| Pending/Unknown | Chưa xác định kết quả cuối. | Tra soát theo mã gốc; không coi là thành công hoặc thất bại. |

Trạng thái lô và trạng thái từng dòng có thể khác nhau. Một lô có thể có 98 dòng thành công, 1 dòng bị từ chối và 1 dòng pending nếu cấu hình cho phép xử lý từng dòng. Báo cáo phải thể hiện rõ số tiền theo từng trạng thái, không chỉ hiển thị một trạng thái chung của lô.

## 13. Kiểm soát lệnh thay đổi và hủy thanh toán

Sau khi được duyệt, lệnh có thể thay đổi trước khi gửi thanh toán theo quy tắc dịch vụ. Sau khi đã gửi hoặc quyết toán, việc sửa không thể được thực hiện bằng cách ghi đè nội dung cũ.

Phải phân biệt:

- **Hủy trước khi gửi:** lệnh được dừng, không ghi Nợ.
- **Hủy khi đã gửi nhưng chưa rõ kết quả:** yêu cầu tra soát/hủy theo khả năng tuyến; chưa được giải phóng nguồn tiền cho đến khi có xác nhận.
- **Thu hồi sau quyết toán:** gửi yêu cầu hoàn trả/recall theo quy tắc thanh toán; không bảo đảm thu hồi được tiền.
- **Giao dịch trả lại:** ngân hàng nhận trả tiền về; cập nhật số dư và trạng thái theo ngày giá trị thực tế.
- **Sửa thông tin người nhận:** thường phải hủy/tạo lệnh mới hoặc thực hiện quy trình sửa đổi được tuyến cho phép; lưu liên kết lệnh cũ và mới.

Không đánh dấu hủy thành công chỉ vì doanh nghiệp bấm nút hủy. Cần xác nhận trạng thái từ hệ thống thanh toán.

## 14. Retry cùng lệnh và hai lệnh thanh toán hợp lệ

Đây là kiểm soát bắt buộc trong chi lương và chi nhà cung cấp vì một tài khoản nguồn có thể phát sinh hàng trăm hoặc hàng nghìn lệnh trong một ngày.

### 14.1. Retry cùng lệnh

Doanh nghiệp tải lô lương PR-2026-11, gồm dòng EMP-0042 trả 25.000.000 đồng. Kênh kết nối timeout sau khi gửi. Doanh nghiệp gửi lại đúng lô và dòng với cùng mã lô, mã dòng và khóa nhận diện.

Ngân hàng phải:

- Tra cứu mã lô và mã dòng gốc.
- So sánh tài khoản nguồn, người nhận, số tiền, đồng tiền, ngày giá trị và nội dung.
- Trả lại trạng thái đã có của dòng EMP-0042.
- Nếu lệnh gốc đã thành công, không ghi Nợ tài khoản doanh nghiệp lần thứ hai.
- Nếu lệnh gốc đang pending/unknown, giữ trạng thái và tra soát; không tạo lệnh mới.
- Nếu lệnh gốc bị từ chối cuối cùng, chỉ gửi lệnh thay thế sau khi doanh nghiệp sửa/duyệt theo quy tắc.

Retry là truyền lại cùng chỉ thị. Nó không phải một khoản lương bổ sung hoặc một lần thanh toán hóa đơn khác.

### 14.2. Hai lệnh hợp lệ cùng ghi Nợ một tài khoản

Doanh nghiệp chủ động lập hai lệnh riêng từ tài khoản nguồn AC-01:

- PAY-101 trả 25.000.000 đồng cho nhân viên EMP-0042, kỳ lương tháng 11.
- PAY-102 trả 25.000.000 đồng cho cùng nhân viên EMP-0042, nhưng là khoản thưởng dự án đã được phê duyệt riêng.

Hai lệnh có mã riêng, căn cứ chi riêng, người duyệt và chỉ thị riêng. Nếu cả hai hợp lệ và được thực hiện, tài khoản AC-01 bị ghi Nợ hai lần, tổng 50.000.000 đồng. Không gộp PAY-102 thành retry PAY-101 chỉ vì cùng người nhận và cùng số tiền.

Tương tự, doanh nghiệp có thể trả cùng nhà cung cấp hai hóa đơn khác nhau cùng giá trị. Hai lệnh là độc lập nếu mã hóa đơn/chỉ thị riêng và đã được phê duyệt.

### 14.3. Bảng phân biệt

| Tiêu chí | Retry cùng lệnh | Hai lệnh hợp lệ |
|---|---|---|
| Mã lệnh | Cùng mã lệnh/khóa nhận diện gốc. | Hai mã riêng. |
| Căn cứ chi | Cùng kỳ lương/hóa đơn/chỉ thị. | Hai nghĩa vụ hoặc hai chỉ thị riêng. |
| Dữ liệu | Cùng tài khoản nguồn, người nhận, số tiền và nội dung. | Có thể giống người nhận/số tiền nhưng tham chiếu nghĩa vụ khác. |
| Phê duyệt | Một lần phê duyệt cho lệnh gốc. | Mỗi lệnh có phê duyệt theo ma trận. |
| Ghi Nợ | Một lần. | Hai lần nếu cả hai thành công. |
| Báo cáo | Một giao dịch gốc với nhiều lần truyền. | Hai giao dịch riêng và hai tham chiếu riêng. |

Không chỉ so sánh người nhận và số tiền để kết luận trùng. Cần dùng mã chỉ thị, mã dòng, kỳ lương, mã hóa đơn và khóa nhận diện; đồng thời cảnh báo trường hợp trùng đáng ngờ để doanh nghiệp xác nhận.

## 15. Xử lý thiếu tiền trong lô lương

Ví dụ lô lương có 100 nhân viên, tổng 700.000.000 đồng. Tài khoản có 650.000.000 đồng khả dụng, không có thấu chi được phép.

Nếu lô được cấu hình all-or-nothing, ngân hàng từ chối toàn lô do thiếu 50 triệu; không ghi Nợ 650 triệu. Doanh nghiệp cần bổ sung nguồn hoặc tạo lại lệnh theo quy tắc.

Nếu doanh nghiệp đã cho phép xử lý từng dòng theo thứ tự xác định, ngân hàng có thể thực hiện các dòng đủ điều kiện có tổng tiền không vượt 650 triệu và giữ/từ chối các dòng còn lại. Không chia nhỏ một dòng lương nếu chỉ thị không cho phép. Hệ thống phải báo rõ nhân viên nào đã nhận, nhân viên nào chưa nhận, số tiền còn thiếu và mã lỗi. Không được báo toàn lô thành công khi còn dòng chưa thanh toán.

Nếu chính sách cho phép chờ nguồn tiền, phải giữ lệnh trong thời gian đã cấu hình. Khi tiền bổ sung vào tài khoản, hệ thống tính lại số còn phải trả và chỉ gửi các dòng chưa thanh toán; không gửi lại những dòng đã thành công.

## 16. Xử lý thiếu tiền trong lô nhà cung cấp

Ví dụ doanh nghiệp có ba hóa đơn:

| Hóa đơn | Nhà cung cấp | Số tiền | Ưu tiên |
|---|---|---:|---|
| INV-001 | Nhà cung cấp nguyên liệu A | 300.000.000 | P1 – thiết yếu |
| INV-002 | Nhà cung cấp vận tải B | 120.000.000 | P2 – đến hạn |
| INV-003 | Nhà cung cấp văn phòng C | 80.000.000 | P4 – thông thường |

Tài khoản chỉ có 350.000.000 đồng khả dụng. Nếu quy tắc đã duyệt là ưu tiên P1 trước P2, thanh toán toàn bộ INV-001 sẽ sử dụng 300 triệu, còn 50 triệu. INV-002 không được trả 50 triệu nếu hợp đồng không cho phép trả một phần; INV-003 tiếp tục chờ. Nếu INV-002 cho phép thanh toán theo đợt, doanh nghiệp có thể phê duyệt 50 triệu và ghi nhận số còn thiếu 70 triệu.

Ngân hàng không tự chọn thanh toán INV-003 vì số tiền nhỏ hơn hoặc vì nhà cung cấp có tài khoản cùng ngân hàng. Thứ tự theo chính sách đã được doanh nghiệp đăng ký.

## 17. Phí, ngoại tệ và chi phí nguồn tiền

Kế hoạch chi phải tính cả phí ngân hàng và chi phí tài trợ:

- Phí chuyển khoản nội bộ/liên ngân hàng.
- Phí thanh toán lô hoặc phí theo từng dòng.
- Phí chuyển tiền quốc tế nếu có.
- Phí sử dụng hạn mức thấu chi.
- Lãi vay ngắn hạn.
- Chi phí tất toán trước hạn tiền gửi.
- Chênh lệch tỷ giá và phí chuyển đổi.

Nếu tài khoản có 1 tỷ đồng và lệnh chi là 1 tỷ đồng nhưng phí được thu riêng từ cùng tài khoản, lệnh có thể bị từ chối do không đủ tiền cho tổng số tiền và phí. Doanh nghiệp cần biết phí được thu từ tài khoản nguồn hay tài khoản phí khác.

Với lô chi nhiều đồng tiền, phải phân biệt:

- Số tiền gốc theo đồng tiền thanh toán.
- Tài khoản nguồn và đồng tiền nguồn.
- Tỷ giá áp dụng và thời điểm chốt tỷ giá.
- Phí chuyển đổi.
- Hạn mức ngoại tệ và phạm vi hoạt động ngoại hối.
- Ngày giá trị và thời gian ngân hàng nhận thực hiện.

Không dùng một số dư VND để kết luận đủ nguồn cho lô USD/EUR nếu chưa có giao dịch mua ngoại tệ hoặc hạn mức ngoại tệ hợp lệ.

## 18. Tác động đến số dư, hạn mức và nghĩa vụ doanh nghiệp

| Sự kiện | Tài khoản nguồn | Hạn mức/nguồn tài trợ | Nghĩa vụ phải trả |
|---|---|---|---|
| Tạo lệnh nháp | Không thay đổi. | Không thay đổi. | Vẫn là nghĩa vụ phải trả theo sổ doanh nghiệp. |
| Lệnh đã duyệt, chưa gửi | Có thể giữ chỗ nếu dịch vụ hỗ trợ; cần hiển thị rõ. | Có thể giữ hạn mức giao dịch theo cấu hình. | Chưa được coi là đã thanh toán. |
| Lệnh được chấp nhận và giữ chỗ | Số dư khả dụng giảm theo khoản giữ. | Hạn mức khả dụng có thể giảm theo quy tắc. | Chưa chắc đã quyết toán cho người nhận. |
| Lệnh quyết toán thành công | Giảm theo số tiền ghi Nợ và phí. | Giảm phần thấu chi đã sử dụng hoặc cập nhật khoản vay nếu có. | Nghĩa vụ được thanh toán theo số tiền đã phân bổ. |
| Lệnh bị từ chối trước khi ghi Nợ | Không giảm hoặc khoản giữ chỗ được giải phóng. | Không sử dụng hạn mức. | Nghĩa vụ vẫn chưa thanh toán. |
| Lệnh bị trả lại sau quyết toán | Tiền về tài khoản theo ngày giá trị trả lại. | Hoàn lại phần hạn mức/nguồn đã sử dụng nếu quy tắc cho phép. | Nghĩa vụ phải trả có thể khôi phục; doanh nghiệp cần thanh toán lại. |
| Dùng thấu chi để chi | Tiền gửi có thể giảm dưới 0 hoặc theo cấu trúc tài khoản. | Dư nợ thấu chi tăng; hạn mức còn lại giảm. | Nghĩa vụ với nhà cung cấp/nhân viên được thanh toán khi giao dịch thành công. |

Không giảm công nợ nhà cung cấp chỉ vì doanh nghiệp đã lập lệnh hoặc ngân hàng đã nhận file. Cần căn cứ trạng thái thanh toán và ngày giá trị. Nếu lệnh bị trả lại, doanh nghiệp phải khôi phục khoản phải trả tương ứng.

## 19. Bút toán ngân hàng minh họa cho chi lương

Giả sử doanh nghiệp trả lương ròng 700.000.000 đồng từ tài khoản tiền gửi thanh toán tại ngân hàng A. Ngân hàng A xử lý lô và chuyển tiền qua tài khoản thanh toán/clearing đến ngân hàng người nhận.

Khi ngân hàng A ghi Nợ tài khoản doanh nghiệp và ghi nhận nghĩa vụ thanh toán ra:

| Tài khoản kế toán minh họa tại ngân hàng A | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán của doanh nghiệp | 700.000.000 |  |
| Thanh toán chuyển tiền/clearing phải trả |  | 700.000.000 |

Khi giao dịch được quyết toán qua tài khoản thanh toán liên ngân hàng:

| Tài khoản kế toán minh họa tại ngân hàng A | Nợ | Có |
|---|---:|---:|
| Thanh toán chuyển tiền/clearing phải trả | 700.000.000 |  |
| Tiền gửi tại NHNN/tài khoản thanh toán liên ngân hàng |  | 700.000.000 |

Nếu các ngân hàng sử dụng cơ chế hạch toán trực tiếp khác, tài khoản trung gian và thời điểm ghi sổ có thể khác. Nguyên tắc là không ghi Nợ doanh nghiệp hai lần cho cùng lệnh và không ghi nhận chuyển tiền hoàn tất trước khi có bằng chứng quyết toán theo quy tắc.

## 20. Bút toán ngân hàng minh họa cho chi nhà cung cấp

Doanh nghiệp thanh toán hóa đơn INV-001 số tiền 300.000.000 đồng cho nhà cung cấp tại ngân hàng B.

Khi ngân hàng A ghi Nợ doanh nghiệp và ghi nhận nghĩa vụ thanh toán:

| Tài khoản kế toán minh họa tại ngân hàng A | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán của doanh nghiệp | 300.000.000 |  |
| Thanh toán chuyển tiền/clearing phải trả |  | 300.000.000 |

Khi quyết toán:

| Tài khoản kế toán minh họa tại ngân hàng A | Nợ | Có |
|---|---:|---:|
| Thanh toán chuyển tiền/clearing phải trả | 300.000.000 |  |
| Tiền gửi tại NHNN/tài khoản thanh toán liên ngân hàng |  | 300.000.000 |

Ngân hàng B ghi Có tài khoản nhà cung cấp theo trạng thái nhận và quy tắc thanh toán. Tên tài khoản kế toán thực tế phụ thuộc hệ thống tài khoản và phương thức quyết toán của ngân hàng.

## 21. Phí ngân hàng và hạch toán riêng

Nếu phí chuyển khoản 10.000 đồng được thu riêng từ tài khoản doanh nghiệp, cần tách dòng phí khỏi số tiền trả nhà cung cấp:

| Tài khoản kế toán minh họa tại ngân hàng A | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán của doanh nghiệp | 10.000 |  |
| Thu phí dịch vụ thanh toán |  | 10.000 |

Nếu phí được thu gộp cùng lệnh hoặc trừ vào số tiền người nhận, phải theo đúng thỏa thuận và thông báo phí. Không tự khấu trừ phí vào tiền lương hoặc số tiền hóa đơn nếu chỉ thị yêu cầu người thụ hưởng nhận đủ.

## 22. Lệnh trả lại và hoàn tiền

Nếu ngân hàng nhận trả lại khoản thanh toán do tài khoản đóng, sai thông tin người nhận hoặc lý do hợp lệ khác, ngân hàng nguồn nhận tiền hoàn lại và cập nhật trạng thái giao dịch.

Ví dụ lệnh trả nhà cung cấp 300 triệu đã ghi Nợ nhưng bị trả lại toàn bộ:

| Tài khoản kế toán minh họa tại ngân hàng A | Nợ | Có |
|---|---:|---:|
| Tiền gửi tại NHNN/tài khoản thanh toán liên ngân hàng |  | 300.000.000 |
| Tiền gửi thanh toán của doanh nghiệp | 300.000.000 |  |

Bút toán thực tế có thể qua tài khoản clearing/tiền chờ xử lý và phụ thuộc thời điểm nhận tiền. Chỉ khôi phục số dư doanh nghiệp khi ngân hàng đã nhận được tiền trả lại và có căn cứ ghi Có. Nếu chỉ nhận thông báo “đã gửi yêu cầu thu hồi” mà chưa nhận tiền, chưa được tăng số dư khả dụng.

Sau khi trả lại:

- Cập nhật trạng thái giao dịch là returned/reversed theo tuyến.
- Khôi phục khoản phải trả của doanh nghiệp đối với nhà cung cấp.
- Thông báo lý do và số tiền được hoàn.
- Xác định phí có được hoàn theo biểu phí/thỏa thuận hay không.
- Chỉ tạo lệnh thay thế sau khi doanh nghiệp xác minh lại thông tin người nhận và phê duyệt.

## 23. Quản lý nguồn tiền tập trung và sweeping

Doanh nghiệp có nhiều tài khoản thu/chi có thể dùng chuyển tiền nội bộ tự động để tập trung nguồn về tài khoản thanh toán chính. Sweeping là chuyển số dư vượt ngưỡng hoặc chuyển theo lịch; cash pooling có thể gồm cấu trúc số dư tập trung thực tế hoặc tổng hợp số dư phục vụ quản trị, tùy sản phẩm.

Trước khi cấu hình:

- Xác định pháp nhân sở hữu từng tài khoản.
- Xác định tài khoản trung tâm và tài khoản thành viên.
- Định nghĩa ngưỡng số dư tối thiểu/tối đa.
- Xác định tần suất, giờ chạy và ngày giá trị.
- Quy định tài khoản nào được phép cấp nguồn cho chi lương/nhà cung cấp.
- Kiểm tra đồng tiền, tỷ giá và chi phí chuyển nội bộ.
- Xác định quyền phê duyệt, giới hạn chuyển và điều kiện dừng.

Không đồng nhất cash pooling với việc ngân hàng có quyền tự dùng tiền của công ty con trả nghĩa vụ công ty mẹ. Giao dịch giữa các pháp nhân phải có cơ sở pháp lý, hợp đồng, ủy quyền và xử lý kế toán/thuế phù hợp.

## 24. Đối soát lô lương và lô nhà cung cấp

Đối soát phải liên kết từ nghĩa vụ ban đầu đến giao dịch ngân hàng và trạng thái cuối cùng của người nhận.

| Đối tượng | Dữ liệu đối chiếu |
|---|---|
| Lô thanh toán | Mã lô, ngày tạo, ngày duyệt, tổng dòng, tổng tiền, đồng tiền, trạng thái lô. |
| Dòng thanh toán | Mã dòng, người nhận, tài khoản, số tiền, nội dung, ngày giá trị và trạng thái. |
| Tài khoản nguồn | Số dư đầu, tiền vào, khoản giữ, ghi Nợ, phí, hoàn trả và số dư cuối. |
| Hạn mức | Hạn mức thấu chi, hạn mức giao dịch, hạn mức ngày, phần đã sử dụng và phần còn lại. |
| Lương | Kỳ lương, danh sách nhân viên, tổng tiền được duyệt, số đã trả, dòng lỗi và dòng chưa rõ. |
| Nhà cung cấp | Mã hóa đơn, hợp đồng, số tiền đến hạn, số đã trả, số còn phải trả và tham chiếu giao dịch. |
| Quyền duyệt | Người lập, người duyệt, thời điểm duyệt, phiên bản file và nhật ký thay đổi. |
| Thanh toán liên ngân hàng | Mã giao dịch gốc, mã clearing, trạng thái quyết toán, ngày giá trị và ngân hàng nhận. |

Các sai lệch thường gặp:

- Tổng tiền file không khớp tổng tiền các dòng.
- Lệnh được duyệt nhưng hạn mức ngày đã bị dùng bởi giao dịch khác.
- Dùng số dư sổ cái thay vì số dư khả dụng.
- Lô lương có dòng thành công nhưng báo cáo đánh dấu toàn lô thất bại hoặc ngược lại.
- Một hóa đơn được thanh toán hai lần do gửi lại file.
- Hai hóa đơn khác nhau cùng nhà cung cấp bị gộp nhầm thành retry.
- Thay đổi tài khoản nhà cung cấp không có xác minh độc lập.
- Tiền đã bị ghi Nợ nhưng lệnh đang pending bị coi là chưa thực hiện và gửi lại.
- Giao dịch trả lại nhưng khoản phải trả không được khôi phục.
- Phí ngân hàng bị trừ vào tiền người nhận trái chỉ thị.
- Lệnh chờ không bị hủy sau khi doanh nghiệp đã thanh toán qua kênh khác.

Mỗi ngoại lệ cần có mã lô, mã dòng/lệnh, tài khoản nguồn, người nhận, số tiền, trạng thái, thời điểm, nguyên nhân, người xử lý và thời hạn giải quyết.

## 25. Giao dịch chưa rõ kết quả

Khi doanh nghiệp gửi lệnh nhưng kênh trả timeout, ngân hàng có thể đã nhận lệnh hoặc đã gửi lệnh ra tuyến thanh toán. Không thể kết luận giao dịch thất bại chỉ từ việc người dùng không thấy màn hình xác nhận.

Quy trình xử lý:

1. Giữ nguyên mã lô, mã dòng và mã giao dịch gốc.
2. Tra cứu trạng thái trên cổng doanh nghiệp và hệ thống thanh toán.
3. Đối chiếu sổ phụ tài khoản nguồn, sổ cái và tài khoản clearing.
4. Tra cứu ngân hàng nhận/đơn vị chuyển mạch nếu giao dịch đã ra khỏi ngân hàng.
5. Xác định giao dịch đã quyết toán, bị từ chối, bị trả lại hay vẫn pending.
6. Chỉ gửi lệnh mới khi lệnh cũ đã có kết quả cuối cùng hoặc được xác nhận chưa thực hiện và doanh nghiệp có chỉ thị hợp lệ.
7. Cập nhật số tiền còn phải trả, số dư khả dụng và trạng thái đối soát.

Không tạo mã giao dịch mới cho cùng chỉ thị chỉ để vượt qua trạng thái pending. Nếu lệnh cũ đã thành công nhưng phản hồi bị mất, retry phải trả kết quả gốc, không ghi Nợ lần hai.

## 26. Yêu cầu khi tải giao dịch cao

Ngày trả lương, ngày cuối tháng và ngày đến hạn nhà cung cấp thường tạo ra số lượng lệnh lớn trong thời gian ngắn. Ngân hàng phải duy trì tính đúng số dư và hạn mức trong khi xử lý đồng thời nhiều lô.

**Độ trễ:** đo riêng thời gian tải file, xác thực định dạng, kiểm tra tài khoản, kiểm tra hạn mức, phê duyệt, gửi lệnh và trả kết quả từng dòng. Mục tiêu nội bộ tham khảo: xác nhận nhận file p95 không quá 2 giây và p99 không quá 5 giây; kiểm tra trạng thái lô 1.000 dòng p95 không quá 10 giây và p99 không quá 20 giây ở tải thiết kế. Thời gian quyết toán liên ngân hàng phụ thuộc tuyến thanh toán và không đồng nhất với SLA phản hồi cổng doanh nghiệp.

**Tính đúng số dư:** các lệnh cùng tài khoản nguồn phải được kiểm tra trên số dư khả dụng sau khi tính các khoản giữ và giao dịch đã chấp nhận trước đó. Không để hai lô đồng thời cùng sử dụng một khoản tiền khả dụng.

**Tính đúng hạn mức:** hạn mức giao dịch, lô và ngày phải được tính tổng hợp trên các lệnh đã sử dụng, đang giữ chỗ và chờ quyết toán theo quy tắc sản phẩm. Không chia lô để né hạn mức.

**Tính đúng thứ tự ưu tiên:** các lệnh cùng mức ưu tiên phải dùng tiêu chí sắp xếp đã đăng ký. Khi nguồn tiền vào, chỉ tiếp tục lệnh còn hiệu lực và còn số tiền phải trả; không gửi lại lệnh đã thành công.

**Tính đúng trạng thái:** trạng thái lô phải tổng hợp từ từng dòng; không đánh dấu toàn bộ thành công khi còn dòng pending/rejected/returned. Retry cùng lệnh phải trả kết quả gốc; lệnh độc lập có mã và căn cứ riêng được xử lý riêng.

**Đối soát sau cao điểm:** tổng hợp lô lương, lô nhà cung cấp, lệnh thiếu tiền, lệnh chờ nguồn, lệnh pending/unknown, giao dịch trả lại, phí và mức sử dụng hạn mức. Theo dõi tuổi tồn và số tiền bị ảnh hưởng để xử lý trong ngày.

## 27. Ví dụ tổng hợp: nguồn tiền thiếu trong ngày trả lương

Doanh nghiệp có tài khoản chi AC-01 với số dư khả dụng đầu ngày 1.200.000.000 đồng. Không có hạn mức thấu chi. Kế hoạch đã được giám đốc tài chính phê duyệt:

| Nhóm chi | Số tiền | Ưu tiên |
|---|---:|---|
| Thuế/bảo hiểm đến hạn | 150.000.000 | P0 |
| Lương nhân viên | 700.000.000 | P1 |
| Nhà cung cấp nguyên liệu thiết yếu | 300.000.000 | P2 |
| Nhà cung cấp thông thường | 400.000.000 | P4 |

Chính sách của doanh nghiệp quy định P0, P1, P2 phải thanh toán toàn phần; P4 được giữ chờ, không tự thanh toán một phần.

### 27.1. Phân bổ nguồn tiền

- Thanh toán P0 150 triệu: số dư khả dụng còn 1.050 triệu.
- Thanh toán P1 700 triệu: số dư còn 350 triệu.
- Thanh toán P2 300 triệu: số dư còn 50 triệu.
- P4 400 triệu không đủ tiền, giữ chờ theo thời hạn đã đăng ký; không ghi Nợ 50 triệu.

### 27.2. Biến thể: một dòng lương sai

Đây là biến thể riêng của lô P1 trong ví dụ trên. Lô có 100 dòng, tổng 700 triệu đồng; 99 dòng hợp lệ có tổng 693 triệu đồng và một dòng 7 triệu đồng có số tài khoản không hợp lệ. Doanh nghiệp đã chọn line-level execution. Ngân hàng thực hiện 99 dòng hợp lệ, tổng 693 triệu đồng; dòng 7 triệu đồng bị từ chối, không tự sửa tài khoản. Báo cáo phải chỉ rõ số tiền đã trả, nhân viên chưa nhận và số tiền còn phải xử lý.

Nếu doanh nghiệp chọn all-or-nothing, ngân hàng phải từ chối cả lô khi một dòng bắt buộc không hợp lệ, theo đúng cấu hình đã phê duyệt. Biến thể này thay thế giả định P1 được thanh toán đủ 700 triệu trong phép tính tại mục 27.1; không cộng hai kết quả thành hai lần chi lương.

### 27.3. Nguồn tiền bổ sung và retry

Trong kịch bản tại mục 27.1, buổi chiều doanh nghiệp nhận thêm 500 triệu đã quyết toán vào AC-01. Số dư 50 triệu còn lại cộng nguồn mới thành 550 triệu. Hệ thống tính lại số tiền còn phải trả của P4 và kiểm tra lệnh còn hiệu lực. Nếu doanh nghiệp đã ủy quyền tự động tiếp tục P4, lệnh 400 triệu được gửi theo thứ tự đã duyệt và số dư còn 150 triệu trước các giao dịch/phí khác. Nếu không, cần chỉ thị/phê duyệt mới.

Trong biến thể tại mục 27.2, nếu lô lương buổi sáng bị timeout sau khi gửi, doanh nghiệp gửi lại cùng mã lô và mã dòng. Ngân hàng tra cứu trạng thái gốc, không ghi Nợ lần hai cho 99 dòng đã thành công; chỉ xử lý dòng 7 triệu bị từ chối sau khi doanh nghiệp sửa dữ liệu và phê duyệt lại theo quy tắc.

## 28. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| CCM-008-01 | Doanh nghiệp lập kế hoạch chi lương và nhà cung cấp theo ngày đến hạn/ngày giá trị. | Kế hoạch phân biệt ngày lập, ngày duyệt, ngày gửi và ngày giá trị. |
| CCM-008-02 | Tài khoản có số dư sổ cái 2 tỷ, phong tỏa 300 triệu, lệnh giữ 500 triệu, khoản ghi Có chưa quyết toán 200 triệu. | Số dư khả dụng tham khảo là 1,2 tỷ; không dùng 2 tỷ để duyệt lệnh chi. |
| CCM-008-03 | Doanh nghiệp có khoản thu dự kiến nhưng chưa quyết toán. | Không coi khoản thu là nguồn tiền sẵn có để gửi lệnh chi chắc chắn. |
| CCM-008-04 | Doanh nghiệp dùng hạn mức thấu chi đã cấp, còn hiệu lực. | Chỉ sử dụng trong phạm vi hợp đồng, hạn mức còn khả dụng và mục đích được phép; theo dõi dư nợ riêng. |
| CCM-008-05 | Doanh nghiệp có tài khoản thu và tài khoản chi riêng. | Chỉ chuyển nguồn theo lệnh nội bộ hoặc sweeping/pooling đã được ủy quyền; giữ đúng pháp nhân và đồng tiền. |
| CCM-008-06 | Doanh nghiệp cấu hình mức dự trữ tối thiểu 100 triệu trên tài khoản chi. | Chỉ áp dụng làm ràng buộc thực thi khi khách hàng đã cấu hình/ủy quyền; phân biệt với chỉ tiêu dự báo. |
| CCM-008-07 | Tổng kế hoạch chi 1,55 tỷ, nguồn khả dụng 1,2 tỷ, thứ tự P0/P1/P2/P4. | Thanh toán P0 150 triệu, P1 700 triệu, P2 300 triệu; P4 400 triệu chờ, còn 50 triệu không tự động chia nhỏ. |
| CCM-008-08 | Lô lương cấu hình all-or-nothing nhưng số dư thiếu 50 triệu. | Từ chối toàn lô; không ghi Nợ một phần. |
| CCM-008-09 | Lô lương cấu hình line-level execution, một dòng sai tài khoản. | Xử lý các dòng hợp lệ và từ chối dòng lỗi; báo cáo trạng thái từng dòng. |
| CCM-008-10 | Lô lương có hai dòng trùng mã nhân viên/mã dòng trong cùng kỳ. | Cảnh báo/từ chối trùng theo quy tắc; không trả hai lần ngoài ý muốn. |
| CCM-008-11 | Lô lương có 100 dòng, tổng tiền file không khớp tổng các dòng. | Không phê duyệt/thực hiện lô cho đến khi xử lý sai lệch theo cấu hình. |
| CCM-008-12 | Doanh nghiệp thay đổi tài khoản nhận lương của nhân viên. | Xác minh thay đổi theo quy trình doanh nghiệp; không tự suy đoán tài khoản mới. |
| CCM-008-13 | Nhà cung cấp yêu cầu đổi tài khoản nhận qua email. | Thực hiện xác minh độc lập và phê duyệt trước khi cập nhật người thụ hưởng. |
| CCM-008-14 | Một lệnh nhà cung cấp gộp ba hóa đơn. | Lưu phân bổ từng hóa đơn và tổng số tiền; đối chiếu được công nợ còn lại. |
| CCM-008-15 | Hóa đơn không cho phép thanh toán một phần, nguồn chỉ đủ 50% giá trị. | Không tự thanh toán 50%; giữ/từ chối theo chỉ thị doanh nghiệp. |
| CCM-008-16 | Ma trận yêu cầu hai người duyệt với lô trên ngưỡng. | Không gửi thanh toán khi thiếu một phê duyệt bắt buộc. |
| CCM-008-17 | Tổng lô vượt hạn mức dù từng dòng dưới hạn mức giao dịch. | Kiểm tra hạn mức tổng lô/ngày; không chia lô để né hạn mức. |
| CCM-008-18 | Lệnh đã duyệt nhưng hạn mức ngày bị dùng bởi lệnh khác trước giờ gửi. | Kiểm tra lại hạn mức tại thời điểm thực hiện; giữ/từ chối nếu vượt. |
| CCM-008-19 | Lệnh được xếp hàng chờ nguồn tiền. | Có thứ tự, thời hạn, số lần thử, điều kiện hủy và trạng thái giữ chỗ rõ ràng. |
| CCM-008-20 | Khách hàng đã thanh toán hóa đơn qua kênh khác trước khi lệnh chờ được chạy. | Tính lại số còn phải trả; hủy/bỏ qua lệnh chờ không còn cần thiết. |
| CCM-008-21 | Lệnh đã gửi nhưng timeout; doanh nghiệp gửi lại cùng mã lô/mã dòng. | Tra cứu kết quả gốc; không ghi Nợ lần hai cho dòng đã thành công. |
| CCM-008-22 | Hai lệnh PAY-101 và PAY-102 cùng trả một nhân viên, cùng số tiền nhưng căn cứ chi riêng. | Xử lý là hai lệnh độc lập nếu cả hai có mã và phê duyệt riêng; ghi Nợ hai lần khi cả hai thành công. |
| CCM-008-23 | Hai lệnh trả hai hóa đơn khác nhau cho cùng nhà cung cấp. | Không gộp thành retry chỉ vì cùng người nhận; giữ tham chiếu từng hóa đơn. |
| CCM-008-24 | Lệnh thanh toán pending/unknown. | Tra cứu mã gốc, sổ phụ, sổ cái và đối tác; không gửi mã mới khi chưa có kết quả cuối. |
| CCM-008-25 | Lệnh đã ghi Nợ nhưng sau đó ngân hàng nhận trả lại. | Chỉ khôi phục số dư khi tiền thực về; khôi phục khoản phải trả và ghi nhận trạng thái returned/reversed. |
| CCM-008-26 | Phí chuyển tiền được thu từ cùng tài khoản nguồn. | Kiểm tra đủ tiền cho cả số tiền thanh toán và phí; hạch toán phí riêng theo biểu phí/thỏa thuận. |
| CCM-008-27 | Lô thanh toán nhiều đồng tiền. | Kiểm tra riêng số dư, tỷ giá, phí chuyển đổi, hạn mức và ngày giá trị theo từng đồng tiền. |
| CCM-008-28 | Hai lô cùng lúc sử dụng một tài khoản nguồn. | Số dư khả dụng và khoản giữ được cập nhật nhất quán; không dùng một nguồn tiền cho hai lệnh vượt khả năng chi. |
| CCM-008-29 | Batch 1.000 dòng ở tải thiết kế. | Đạt mục tiêu SLA nội bộ p95/p99 đã thống nhất; trạng thái tổng lô phản ánh chính xác từng dòng. |
| CCM-008-30 | Đối soát cuối ngày có dòng success, rejected, returned và pending. | Tổng tiền theo trạng thái khớp sổ phụ/sổ cái; pending có tuổi tồn, số tiền và người phụ trách. |

Khi nghiệm thu, phải kiểm tra đồng thời kế hoạch nguồn tiền, số dư khả dụng, hạn mức, thứ tự ưu tiên, quyền phê duyệt, trạng thái từng dòng, ngày giá trị, bút toán và đối soát. Không đạt nếu chỉ có trạng thái lô “thành công” mà không chứng minh được từng người nhận/nhà cung cấp đã được thanh toán đúng một lần.

## 29. Thuật ngữ nghiệp vụ

- **Corporate cash management:** dịch vụ ngân hàng hỗ trợ doanh nghiệp quản lý số dư, nguồn tiền, lịch thu/chi và thanh toán.
- **Payment batch/lô thanh toán:** tập hợp nhiều lệnh thanh toán được gửi và theo dõi cùng một mã lô.
- **Payroll batch/lô lương:** lô thanh toán tiền lương cho nhiều nhân viên.
- **Supplier payment:** khoản thanh toán cho nhà cung cấp theo hóa đơn/hợp đồng.
- **Available balance/số dư khả dụng:** số tiền có thể sử dụng sau khi xét khoản phong tỏa, giữ chỗ, giao dịch chờ và hạn mức được phép.
- **Overdraft/thấu chi:** hạn mức cho phép tài khoản chi vượt số dư tiền gửi theo hợp đồng.
- **Cut-off time/giờ cắt lệnh:** thời điểm cuối nhận lệnh để xử lý trong chu kỳ/ngày thanh toán xác định.
- **Value date/ngày giá trị:** ngày có hiệu lực tài chính của khoản ghi Nợ/ghi Có.
- **Sweeping:** chuyển số dư tự động theo ngưỡng/lịch giữa các tài khoản đã đăng ký.
- **Cash pooling:** cấu trúc quản lý số dư tập trung hoặc tổng hợp số dư của nhiều tài khoản theo sản phẩm.
- **All-or-nothing:** chỉ thực hiện toàn bộ lô khi đủ điều kiện; nếu thiếu tiền hoặc có lỗi bắt buộc thì không thực hiện phần nào theo cấu hình.
- **Line-level execution:** xử lý độc lập từng dòng trong lô theo quy tắc đã được doanh nghiệp phê duyệt.
- **Queue/hold:** giữ lệnh chờ nguồn tiền hoặc chờ điều kiện trong một thời hạn xác định.
- **Maker-checker:** cơ chế người lập và người duyệt độc lập.
- **Retry:** truyền lại cùng một lệnh với cùng mã/khóa nhận diện; không tạo giao dịch ghi Nợ thứ hai.
- **Returned payment:** khoản thanh toán bị ngân hàng nhận/tuyến thanh toán trả lại sau khi gửi hoặc quyết toán.
- **Pending/unknown:** lệnh đã gửi nhưng chưa xác định kết quả cuối cùng.

Thứ tự chi, nguồn tiền, quyền duyệt, mức dự trữ, thu một phần, lịch thử lại và phí phải theo chỉ thị, hợp đồng, hạn mức và chính sách doanh nghiệp đã đăng ký. Nguyên tắc xuyên suốt là chỉ dùng nguồn tiền thực sự khả dụng hoặc hạn mức được cấp; thực thi đúng thứ tự đã phê duyệt; không tự thay khách hàng quyết định ưu tiên; không ghi Nợ hai lần cho một chỉ thị; và đối soát được từng dòng chi lương/nhà cung cấp đến trạng thái cuối cùng.
