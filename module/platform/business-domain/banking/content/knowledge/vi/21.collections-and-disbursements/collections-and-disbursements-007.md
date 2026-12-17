# Chi hộ theo danh sách và xác nhận người được nhận

Chi hộ theo danh sách là nghiệp vụ ngân hàng thực hiện nhiều khoản chi từ một nguồn tiền hoặc một chỉ thị của khách hàng tổ chức. Danh sách có thể dùng để trả lương, thanh toán nhà cung cấp, hoàn tiền, chi hoa hồng, trợ cấp hoặc thanh toán cho nhiều người thụ hưởng. Mỗi dòng trong danh sách là một nghĩa vụ chi riêng, có người nhận, tài khoản nhận, số tiền, đồng tiền và trạng thái riêng; toàn bộ danh sách có thêm thông tin tổng hợp và trạng thái xử lý cấp lô.

Ngân hàng cần xác nhận đúng người được nhận và đúng tài khoản trước khi ghi có. Việc xác nhận có thể gồm kiểm tra định dạng tài khoản, ngân hàng quản lý tài khoản, trạng thái tài khoản, mức độ khớp tên chủ tài khoản và phản hồi từ ngân hàng nhận. Các mức xác nhận này có ý nghĩa khác nhau: tên khớp không chứng minh tiền đã ghi có; tài khoản hợp lệ không chứng minh người nhận có quyền hưởng khoản tiền theo hợp đồng; lô được tiếp nhận không có nghĩa mọi dòng đã thành công.

Khi xử lý danh sách, ngân hàng phải quản lý riêng mã lô và mã từng dòng, tổng tiền được duyệt, tổng tiền đã giữ/ghi nợ, số dòng thành công, số dòng bị từ chối và số dòng chưa rõ kết quả. Nếu khách hàng gửi lại cùng lô sau timeout, ngân hàng phải tra cứu lô gốc và không chi trả lần hai. Nếu khách hàng tạo hai lô hoặc hai dòng chi độc lập đã được xác nhận riêng, mỗi khoản phải được đánh giá và ghi nhận riêng; không tự gộp vì cùng người nhận hoặc cùng số tiền.

## 1. Phạm vi và cấu trúc một lệnh chi hộ theo danh sách

Một lệnh chi hộ thường có hai cấp dữ liệu:

- **Cấp lô (batch/header):** định danh khách hàng trả tiền, tài khoản nguồn, loại dịch vụ, ngày thực hiện, đồng tiền, tổng số dòng, tổng số tiền, tổng phí, quy tắc xử lý một phần/toàn bộ và thông tin phê duyệt.
- **Cấp dòng (payment item):** mã dòng, người thụ hưởng, tài khoản/IBAN, ngân hàng nhận, số tiền, đồng tiền, nội dung, mã hóa đơn/hợp đồng/kỳ trả và trạng thái riêng.

Ví dụ, doanh nghiệp gửi một danh sách trả lương cho 120 nhân viên. Lô có tổng số tiền 1,8 tỷ đồng; mỗi nhân viên là một dòng. Nếu một tài khoản nhận không hợp lệ, ngân hàng có thể từ chối riêng dòng đó hoặc từ chối cả lô tùy chính sách đã thỏa thuận. Không được chỉ báo “lô thất bại” mà không cho biết các dòng nào đã được ghi nợ hoặc ghi có.

| Thành phần | Dữ liệu tối thiểu | Ý nghĩa |
|---|---|---|
| Định danh lô | Mã lô, khách hàng tổ chức, kênh gửi, thời điểm nhận, ngày thực hiện. | Nhận diện một lần khách hàng yêu cầu chi. |
| Tài khoản nguồn | Số tài khoản, CIF, đồng tiền, trạng thái tài khoản. | Xác định tài khoản cấp vốn và quyền sử dụng tiền. |
| Quy tắc lô | All-or-none hay xử lý một phần; cách xử lý dòng lỗi; thứ tự ưu tiên. | Xác định phạm vi thành công/thất bại của cả danh sách. |
| Tổng hợp | Số dòng, tổng số tiền, tổng phí dự kiến, đồng tiền. | Đối chiếu dữ liệu khách hàng gửi với dữ liệu ngân hàng tiếp nhận. |
| Phê duyệt | Người lập, người duyệt, cấp duyệt, thời điểm và phiên bản nội dung. | Chứng minh danh sách được duyệt đúng thẩm quyền. |
| Dòng chi | Mã dòng, người nhận, tài khoản nhận, ngân hàng, số tiền, phí, nội dung. | Theo dõi từng nghĩa vụ chi độc lập. |
| Kết quả | Trạng thái lô, trạng thái từng dòng, mã lỗi, tham chiếu thanh toán, bút toán. | Trả kết quả chính xác và phục vụ đối soát. |

Mã lô không thay thế mã dòng. Một lô có thể được tiếp nhận thành công nhưng một số dòng bị từ chối; một dòng có thể được gửi qua hệ thống thanh toán nhiều lần do retry kỹ thuật nhưng chỉ được ghi có một lần. Cần duy trì quan hệ giữa mã khách hàng gửi, mã lô nội bộ, mã dòng, mã thanh toán và bút toán.

## 2. Phân biệt xác nhận người nhận với xác nhận đã nhận tiền

“Xác nhận người được nhận” có thể chỉ việc xác minh thông tin người thụ hưởng trước khi chi; cũng có thể là xác nhận kết quả sau khi ngân hàng đã chuyển tiền. Hai mục đích này phải được tách biệt.

| Mức xác nhận | Nội dung | Điều có thể kết luận | Điều chưa thể kết luận |
|---|---|---|---|
| Kiểm tra định dạng | Số tài khoản/IBAN, mã ngân hàng, loại tiền và trường bắt buộc có cấu trúc hợp lệ. | Dữ liệu có thể đưa vào bước kiểm tra tiếp. | Tài khoản có tồn tại hoặc thuộc người được khai báo. |
| Tra cứu ngân hàng nhận | Mã ngân hàng/tài khoản có thể định tuyến và ngân hàng nhận phản hồi theo dịch vụ tra cứu. | Thông tin tài khoản có thể được ngân hàng nhận nhận diện ở mức dịch vụ hỗ trợ. | Người được khai báo chắc chắn là chủ tài khoản hoặc có quyền hưởng. |
| Đối chiếu tên chủ tài khoản | Tên nhập trong danh sách được so khớp với tên do ngân hàng nhận cung cấp, nếu dịch vụ có hỗ trợ. | Mức độ khớp theo quy tắc của dịch vụ: khớp, gần khớp, không khớp hoặc không có dữ liệu. | Tiền đã được ghi có hoặc người nhận đã sử dụng tiền. |
| Xác minh hồ sơ người thụ hưởng | Đối chiếu thông tin định danh, hồ sơ nhà cung cấp/nhân viên hoặc ủy quyền theo yêu cầu. | Có căn cứ xác định người nhận theo chính sách của khách hàng và ngân hàng. | Giao dịch thanh toán đã quyết toán. |
| Ngân hàng nhận chấp nhận lệnh | Hệ thống thanh toán/ngân hàng nhận chấp nhận xử lý dòng chi. | Lệnh đã qua bước chấp nhận tương ứng. | Tài khoản người nhận đã được ghi có cuối cùng. |
| Xác nhận ghi có | Ngân hàng nhận xác nhận khoản tiền đã ghi có tài khoản người thụ hưởng. | Có bằng chứng về kết quả ghi có theo số tiền/đồng tiền và tham chiếu được xác nhận. | Người nhận đã đọc thông báo hoặc đã đồng ý với mục đích chi. |

Nếu dịch vụ tra cứu tên trả về “khớp một phần”, ngân hàng phải áp dụng ngưỡng và cách xử lý đã công bố; không tự coi là khớp hoàn toàn. Nếu ngân hàng nhận không cung cấp dịch vụ xác minh tên, trạng thái phải là “không hỗ trợ xác minh” hoặc tương đương, không được hiển thị thành “đã xác minh người nhận”.

## 3. Thông tin người thụ hưởng cần kiểm tra

Tùy loại chi hộ, thông tin người nhận có thể khác nhau. Danh sách trả lương cần gắn người nhận với hồ sơ nhân sự; danh sách nhà cung cấp cần gắn với hồ sơ đối tác và hợp đồng; danh sách hoàn tiền cần gắn với giao dịch gốc.

| Nhóm | Trường cần kiểm tra | Rủi ro nếu sai |
|---|---|---|
| Định danh người nhận | Tên pháp lý/tên tài khoản, mã nhân viên hoặc mã nhà cung cấp, thông tin định danh cần thiết. | Chuyển cho sai người hoặc không chứng minh được người nhận thuộc danh sách được duyệt. |
| Tài khoản nhận | Số tài khoản/IBAN, loại tài khoản, trạng thái, đồng tiền nhận. | Sai tài khoản, tài khoản đóng/không hoạt động hoặc không nhận được loại tiền. |
| Ngân hàng nhận | Tên ngân hàng, mã định tuyến/BIC, chi nhánh nếu cần. | Định tuyến sai hoặc bị từ chối. |
| Số tiền | Số tiền gốc, đồng tiền, số tiền sau quy đổi nếu có. | Trả thiếu, trả thừa hoặc vượt tổng ngân sách được duyệt. |
| Nội dung chi | Kỳ lương, mã hóa đơn, hợp đồng, mã hoàn tiền hoặc lý do chi. | Khó đối chiếu công nợ, bảng lương hoặc nghĩa vụ chi. |
| Căn cứ hưởng | Hồ sơ nhân viên, hợp đồng nhà cung cấp, quyết định chi hoặc giao dịch gốc. | Người nhận không đủ điều kiện hoặc khoản chi không có căn cứ. |
| Trạng thái xác minh | Nguồn dữ liệu, thời điểm tra cứu, kết quả và mã phản hồi. | Dùng kết quả tra cứu cũ hoặc không rõ căn cứ xác minh. |

Thông tin định danh cần được thu thập trong phạm vi cần thiết. Không yêu cầu dữ liệu nhạy cảm không liên quan đến việc xác định người nhận hoặc thực hiện khoản chi. Với danh sách có nhiều dòng, lỗi ở một dòng cần được gắn đúng mã dòng; không để lỗi tên/tài khoản của một người làm sai lệch dữ liệu của người khác.

## 4. Tiếp nhận và kiểm tra danh sách trước khi phê duyệt

Khi nhận file hoặc yêu cầu chi theo danh sách, ngân hàng cần kiểm tra cả cấp lô và cấp dòng trước khi trình duyệt.

**Kiểm tra cấp lô:**

- Khách hàng, tài khoản nguồn và người gửi có quyền sử dụng dịch vụ chi hộ.
- Mã lô chưa được sử dụng cho một lệnh khác hoặc được nhận diện là bản gửi lại của lô cũ.
- Định dạng file, phiên bản mẫu, đồng tiền và ngày thực hiện phù hợp.
- Tổng số dòng và tổng số tiền trong phần tổng hợp khớp với dữ liệu từng dòng.
- Quy tắc xử lý một phần/toàn bộ được xác định trước khi phê duyệt.
- Tổng số tiền, phí dự kiến và hạn mức nằm trong phạm vi quyền của người lập/người duyệt.

**Kiểm tra cấp dòng:**

- Mã dòng duy nhất trong phạm vi lô.
- Người nhận và tài khoản nhận có đủ trường bắt buộc.
- Ngân hàng nhận và đồng tiền phù hợp phương thức thanh toán.
- Số tiền dương, chính xác theo đơn vị tiền và quy tắc làm tròn.
- Nội dung và căn cứ chi đáp ứng quy tắc sản phẩm/khách hàng.
- Không có dòng trùng ngoài ý muốn trong cùng lô; nếu trùng có chủ ý, phải có bằng chứng và mã nghĩa vụ riêng.
- Kết quả xác minh người nhận được lưu cùng thời điểm và nguồn dữ liệu.

Kết quả kiểm tra cần phân biệt lỗi làm lô không thể tiếp nhận với lỗi chỉ ảnh hưởng một dòng. Ví dụ, sai cấu trúc file hoặc tổng tiền không khớp có thể khiến toàn lô bị từ chối trước khi tạo nghĩa vụ chi; một tài khoản nhận không hợp lệ có thể chỉ làm dòng tương ứng bị từ chối nếu chính sách cho phép xử lý một phần.

## 5. Xác nhận người nhận trước khi chi

Ngân hàng và khách hàng tổ chức cần thống nhất bước xác nhận nào được áp dụng cho từng loại người nhận. Với khoản chi lớn hoặc người nhận mới, có thể cần xác minh bổ sung trước khi cho phép dòng chi đi tiếp.

| Cách xác nhận | Mô tả | Khi phù hợp | Giới hạn |
|---|---|---|---|
| Danh sách người nhận đã đăng ký | Khách hàng duy trì danh sách người nhận đã được kiểm tra và phê duyệt. | Trả lương định kỳ, thanh toán nhà cung cấp thường xuyên. | Phải cập nhật khi người nhận đổi tài khoản hoặc chấm dứt quan hệ. |
| Tra cứu tên tài khoản | Gửi thông tin tài khoản đến dịch vụ ngân hàng nhận để lấy kết quả so khớp tên. | Xác minh người nhận mới hoặc kiểm tra thay đổi tài khoản. | Phụ thuộc ngân hàng nhận và mức độ dữ liệu trả về. |
| Xác nhận độc lập của khách hàng | Người có thẩm quyền xác nhận danh sách/người nhận qua kênh đã đăng ký. | Dòng chi giá trị cao, thay đổi thông tin người nhận hoặc danh sách bất thường. | Không thay thế kiểm tra tài khoản và điều kiện thanh toán của ngân hàng. |
| Kiểm tra hồ sơ hợp đồng/nhân sự | Đối chiếu tài khoản nhận với hồ sơ nhân viên/nhà cung cấp đã phê duyệt. | Lương, công nợ, hoa hồng hoặc chi theo hợp đồng. | Hồ sơ có thể cũ; cần kiểm tra ngày hiệu lực và thay đổi gần nhất. |
| Xác nhận khoản chi thử/đối chiếu nhỏ | Dùng khoản xác minh nhỏ nếu sản phẩm và quy định cho phép. | Trường hợp cần xác nhận quyền kiểm soát tài khoản trước khoản chi lớn. | Không phải phương thức bắt buộc hoặc phù hợp cho mọi giao dịch; khoản thử là giao dịch tài chính riêng phải được đồng ý và đối soát. |

Kết quả xác nhận cần được gắn với đúng phiên bản thông tin người nhận. Nếu tài khoản hoặc tên người nhận thay đổi sau khi xác nhận, kết quả cũ không còn đủ căn cứ cho dữ liệu mới; phải xác minh lại và có thể yêu cầu phê duyệt lại.

## 6. Xử lý kết quả xác minh người nhận

| Kết quả | Ý nghĩa | Cách xử lý đề xuất |
|---|---|---|
| Khớp | Tên và thông tin tài khoản đáp ứng quy tắc so khớp của dịch vụ. | Cho phép đi tiếp các kiểm tra còn lại; không tự coi khoản chi đã thành công. |
| Khớp một phần/gần khớp | Có sai khác về tên, thứ tự, viết tắt hoặc dữ liệu trả về. | Áp dụng ngưỡng; yêu cầu xác minh bổ sung nếu vượt ngưỡng sai khác cho phép. |
| Không khớp | Tên trả về khác đáng kể hoặc không đáp ứng điều kiện. | Tạm dừng dòng, xác minh với khách hàng; không tự thay người nhận. |
| Tài khoản không tồn tại/không hợp lệ | Ngân hàng nhận từ chối tra cứu hoặc xác nhận tài khoản không hợp lệ. | Sửa dữ liệu có căn cứ và xác minh lại, hoặc từ chối dòng. |
| Tài khoản không hoạt động/không nhận tiền | Tài khoản đóng, bị hạn chế hoặc không nhận loại giao dịch/đồng tiền. | Thông báo lỗi, yêu cầu thông tin thay thế hợp lệ hoặc xử lý từ chối. |
| Không hỗ trợ tra cứu | Ngân hàng nhận không cung cấp dịch vụ hoặc không trả dữ liệu. | Ghi rõ chưa xác minh được; áp dụng kiểm soát thay thế nếu chính sách cho phép. |
| Hết thời hạn kết quả | Dữ liệu xác minh đã cũ hoặc tài khoản có thể đã thay đổi. | Tra cứu lại trước khi thực hiện theo ngưỡng thời hạn của sản phẩm. |
| Có dấu hiệu gian lận/thay đổi bất thường | Thông tin người nhận thay đổi bất thường, tài khoản mới hoặc dấu hiệu chiếm đoạt. | Dừng dòng hoặc lô theo chính sách, xác minh qua kênh độc lập và chuyển bộ phận có thẩm quyền. |

Ngân hàng không nên tự động sửa tên hoặc tài khoản dựa trên kết quả tra cứu. Nếu dữ liệu do khách hàng cung cấp sai, khách hàng phải gửi phiên bản sửa và xác nhận theo quyền. Nếu thay đổi làm ảnh hưởng người hưởng hoặc số tiền, cần phê duyệt lại theo ma trận quyền.

## 7. Phê duyệt lô và hạn mức chi

Chi hộ theo danh sách thường có tổng giá trị lớn hơn một giao dịch đơn lẻ. Ngân hàng cần kiểm tra hạn mức theo lô, theo dòng, theo ngày, theo kênh và theo người dùng.

| Kiểm soát | Cách áp dụng |
|---|---|
| Quyền tạo lô | Người lập được phép sử dụng dịch vụ, tài khoản nguồn và mẫu danh sách tương ứng. |
| Quyền sửa danh sách | Sửa người nhận, tài khoản, số tiền hoặc tổng lô có thể làm mất hiệu lực phê duyệt cũ. |
| Phê duyệt tổng lô | Tổng số tiền và phí nằm trong hạn mức của cấp duyệt; có thể yêu cầu nhiều người đồng duyệt. |
| Phê duyệt từng dòng | Dòng vượt ngưỡng riêng hoặc người nhận mới có thể cần phê duyệt bổ sung. |
| Hạn mức mỗi dòng | Kiểm tra số tiền từng khoản chi. |
| Hạn mức ngày/kỳ | Cộng các khoản chi đã thực hiện và đang giữ theo quy tắc, kể cả qua nhiều lô/kênh. |
| Hạn mức theo người nhận | Có thể áp dụng ngưỡng theo cá nhân/tổ chức nhận, nhóm tài khoản hoặc quốc gia. |
| Hạn mức tài khoản nguồn | Kiểm tra tổng tiền lô và các khoản ghi nợ/giữ khác trên cùng tài khoản. |
| Nguyên tắc hai người kiểm soát | Người lập không tự duyệt nếu chính sách yêu cầu người khác phê duyệt. |

Nếu danh sách thay đổi sau khi duyệt, cần xác định thay đổi có làm mất hiệu lực duyệt toàn lô hay chỉ dòng bị sửa. Ví dụ, thay số tài khoản người nhận hoặc tăng số tiền thường là thay đổi trọng yếu; sửa lỗi mô tả không ảnh hưởng nghĩa vụ có thể theo cơ chế khác. Quy tắc phải được nêu rõ và lưu phiên bản đã duyệt.

## 8. Cấp vốn và kiểm tra số dư trước khi thực hiện

Ngân hàng có thể cấp vốn cho lô theo nhiều mô hình. Mô hình được chọn ảnh hưởng thời điểm trích tiền và khả năng xử lý một phần.

| Mô hình | Cách vận hành | Điểm kiểm soát |
|---|---|---|
| Giữ tổng tiền lô khi tiếp nhận/duyệt | Dành riêng tổng số tiền và phí dự kiến trước khi xử lý các dòng. | Tổng giữ không vượt số dư khả dụng/hạn mức; phải giải phóng phần của dòng bị từ chối. |
| Ghi nợ tổng tiền vào tài khoản trung gian chi hộ | Ghi nợ tài khoản nguồn một lần, chuyển vào tài khoản/tiểu khoản chi hộ để giải ngân theo dòng. | Tổng tiền đã cấp vốn phải khớp tổng dòng được duyệt và phần chưa giải ngân. |
| Ghi nợ theo từng dòng khi thực hiện | Mỗi dòng được kiểm tra số dư rồi ghi nợ riêng khi gửi thanh toán. | Cần kiểm tra tổng số dư tuần tự; dòng sau phải tính các khoản đã giữ/ghi nợ trước. |
| Cấp vốn theo hạn mức chi hộ | Khách hàng sử dụng hạn mức đã cấp; nghĩa vụ được ghi nhận và tất toán theo hợp đồng. | Kiểm tra hạn mức còn lại, kỳ đối soát, phí/lãi nếu có và quyền phê duyệt. |

Trước khi chấp nhận lô, ngân hàng cần xác định tổng tiền yêu cầu, tổng phí, số tiền đã giữ, số tiền đang chờ từ lô khác và các khoản hạn chế trên tài khoản nguồn. Nếu không đủ tiền cho toàn lô và chính sách là all-or-none, từ chối toàn lô hoặc yêu cầu cấp vốn bổ sung; không tự giảm tiền từng dòng. Nếu chính sách cho phép xử lý một phần, phải nêu thứ tự lựa chọn dòng hoặc quy tắc dòng nào bị từ chối.

## 9. Tác động đến số dư và bút toán

Các bút toán dưới đây là mô hình nghiệp vụ minh họa; tài khoản kế toán thực tế phụ thuộc sơ đồ tài khoản và sản phẩm chi hộ của ngân hàng.

### 9.1. Giữ tổng tiền trước khi chi

Giả sử doanh nghiệp có 500.000.000 đồng khả dụng và gửi lô gồm 3 dòng, tổng tiền chi 300.000.000 đồng, phí dự kiến 30.000 đồng. Khi ngân hàng giữ tổng tiền lô:

| Thành phần | Trước giữ | Sau giữ |
|---|---:|---:|
| Số dư sổ cái | 500.000.000 VND | 500.000.000 VND |
| Khoản giữ lô | 0 VND | 300.030.000 VND |
| Số dư khả dụng | 500.000.000 VND | 199.970.000 VND |

Khi dòng 1 được ghi nợ 100.010.000 đồng gồm phí, phần giữ tương ứng được tiêu thụ. Không được tiếp tục trừ 100.010.000 đồng từ số dư khả dụng như một khoản giữ còn hiệu lực.

### 9.2. Ghi nợ tổng và chuyển vào tài khoản chi hộ

Nếu ngân hàng ghi nợ tổng tiền lô và chuyển vào tài khoản chi hộ, bút toán logic có thể là:

```text
Nợ: Tài khoản tiền gửi thanh toán của doanh nghiệp       300.030.000 VND
Có: Tài khoản tiền chi hộ/chờ phân phối                  300.000.000 VND
Có: Tài khoản thu phí dịch vụ                                  30.000 VND
```

Khi giải ngân một dòng 100.000.000 đồng cho người hưởng:

```text
Nợ: Tài khoản tiền chi hộ/chờ phân phối                  100.000.000 VND
Có: Tài khoản thanh toán/đối ứng chi trả                  100.000.000 VND
```

Số dư còn lại trong tài khoản chi hộ phải bằng tổng tiền chưa giải ngân, sau khi xử lý các dòng bị từ chối/hoàn trả và các điều chỉnh hợp lệ. Không được coi toàn bộ lô đã chi chỉ vì tài khoản nguồn đã bị ghi nợ tổng.

### 9.3. Ghi nợ theo từng dòng

Nếu ngân hàng ghi nợ theo từng dòng, mỗi dòng có bút toán riêng, liên kết với mã lô và mã dòng. Ví dụ lô có ba dòng 100 triệu, 120 triệu và 80 triệu; nếu dòng thứ hai bị từ chối trước ghi nợ, chỉ hai dòng còn lại làm giảm số dư. Tổng ghi nợ tiền gốc là 180 triệu đồng cộng phí hợp lệ của hai dòng được thực hiện.

### 9.4. Hoàn trả dòng đã ghi nợ

Nếu ngân hàng đã ghi nợ một dòng nhưng ngân hàng nhận trả lại tiền, chỉ ghi có hoàn cho dòng đó khi có bằng chứng tiền hoàn về hoặc căn cứ hoàn theo chính sách. Bút toán hoàn phải tham chiếu mã dòng và giao dịch gốc; không hoàn toàn bộ lô nếu chỉ một người nhận bị từ chối.

## 10. Quy tắc xử lý toàn bộ lô hay xử lý một phần

Hai mô hình phổ biến:

| Quy tắc | All-or-none (toàn bộ hoặc không thực hiện) | Partial processing (xử lý một phần) |
|---|---|---|
| Điều kiện | Tất cả dòng phải hợp lệ và đủ điều kiện cấp vốn. | Dòng hợp lệ được thực hiện; dòng lỗi được từ chối/giữ chờ theo quy tắc. |
| Một dòng sai tài khoản | Có thể làm cả lô bị từ chối trước khi chi. | Chỉ dòng sai bị từ chối; dòng khác tiếp tục nếu đủ điều kiện. |
| Thiếu tổng số dư | Thường từ chối toàn bộ lô hoặc yêu cầu cấp vốn bổ sung. | Có thể xử lý một phần theo thứ tự/quy tắc đã thỏa thuận. |
| Bút toán | Không ghi nợ từng dòng nếu lô chưa đạt điều kiện toàn bộ; hoặc xử lý theo mô hình cấp vốn đã công bố. | Ghi nhận riêng từng dòng; phần chưa xử lý vẫn là nghĩa vụ chờ hoặc được giải phóng. |
| Báo cáo kết quả | Lô có kết quả chung, kèm lý do không thực hiện. | Có kết quả cấp lô và kết quả từng dòng. |

Quy tắc all-or-none phải xác định điểm kiểm tra cuối cùng trước khi cam kết thực hiện. Nếu ngân hàng đã gửi một số dòng ra hệ thống thanh toán rồi mới phát hiện dòng khác lỗi, không thể đơn giản đánh dấu cả lô “không thực hiện” mà bỏ qua các dòng đã đi. Khi đó phải xử lý kết quả từng dòng, đồng thời giải thích rằng tính nguyên tử của lô không còn được bảo đảm sau khi một phần đã rời ngân hàng.

Với partial processing, khách hàng phải biết tổng số tiền thực tế bị trích và dòng nào chưa thực hiện. Không tự chọn dòng theo thứ tự tùy tiện nếu hợp đồng quy định thứ tự ưu tiên hoặc khách hàng đã cung cấp thứ tự cụ thể.

## 11. Trạng thái cấp lô và cấp dòng

| Cấp lô | Ý nghĩa | Trạng thái dòng có thể tồn tại |
|---|---|---|
| Draft/Chưa gửi | File/danh sách đang được lập, chưa gửi ngân hàng. | Chưa tiếp nhận. |
| Received/Đã tiếp nhận | Ngân hàng nhận file/lệnh và cấp mã lô. | Chờ kiểm tra. |
| Validating/Đang kiểm tra | Đang kiểm tra cấu trúc, tổng tiền, người nhận và quyền. | Hợp lệ, lỗi dữ liệu, cần xác minh. |
| Pending Approval/Chờ duyệt | Lô chờ phê duyệt theo thẩm quyền. | Có thể chờ duyệt cùng lô hoặc có trạng thái riêng theo thiết kế. |
| Funded/Đã cấp vốn | Tiền đã được giữ hoặc ghi nợ tổng theo mô hình. | Chờ gửi/đang thực hiện. |
| Processing/Đang xử lý | Các dòng đang được gửi/ghi nhận kết quả. | Thành công, bị từ chối, đang xử lý, chưa rõ kết quả. |
| Partially Completed/Hoàn tất một phần | Có dòng thành công và dòng khác lỗi/chờ. | Mỗi dòng có kết quả riêng. |
| Completed/Hoàn tất | Tất cả dòng thuộc phạm vi lô đã có kết quả cuối theo định nghĩa. | Thành công, từ chối hoặc hoàn trả đã được đối soát. |
| Rejected/Đã từ chối | Lô bị từ chối trước khi thực hiện hoặc theo quy tắc toàn lô. | Không có dòng nào được ghi nợ/ghi có ngoài bút toán đã được quy định rõ. |
| Unknown/Chưa rõ kết quả | Chưa xác định được trạng thái một hay nhiều dòng. | Một số dòng có thể đã thành công; không được kết luận toàn lô thất bại. |

Trạng thái cấp lô phải được tổng hợp từ các dòng và quy tắc xử lý đã thỏa thuận. Ví dụ, lô có 100 dòng, 98 dòng thành công, 1 dòng bị từ chối và 1 dòng chưa rõ kết quả thì không thể hiển thị “hoàn tất” nếu định nghĩa hoàn tất yêu cầu mọi dòng có kết quả cuối. Có thể hiển thị “hoàn tất một phần, còn 1 dòng đang tra soát”.

## 12. Phân biệt gửi lại cùng lô với hai lô hợp lệ

Khi khách hàng không nhận được phản hồi sau khi gửi file, họ có thể tải lại cùng danh sách. Đồng thời, khách hàng có thể có hai lô chi độc lập cùng ngày, cùng người nhận hoặc cùng số tiền. Ngân hàng phải phân biệt theo ý định và định danh lô/dòng.

| Trường hợp | Dấu hiệu nhận diện | Xử lý đúng |
|---|---|---|
| Gửi lại cùng lô | Cùng mã lô/yêu cầu gốc, cùng nội dung file đã xác nhận hoặc cùng định danh bản gửi. | Tra cứu lô gốc và trả kết quả; không giữ/ghi nợ/chi trả lại các dòng đã xử lý. |
| Gửi lại một dòng trong lô | Cùng mã lô và mã dòng, cùng nội dung đã duyệt. | Trả trạng thái dòng gốc; không tạo khoản chi thứ hai. |
| Hai lô độc lập | Hai mã lô và hai bằng chứng xác nhận riêng; có thể cùng danh sách người nhận hoặc nội dung tương tự. | Xử lý từng lô theo số dư, hạn mức và phê duyệt; không tự gộp. |
| Hai dòng độc lập cùng người nhận | Hai mã dòng và hai nghĩa vụ chi riêng, có căn cứ. | Xử lý riêng; mỗi dòng có thể làm tăng số tiền người nhận được. |
| Hai mã lô khác nhau nhưng cùng một lần xác nhận | Có thể do kênh tạo trùng hoặc người dùng gửi lặp. | Kiểm tra lịch sử xác nhận, hash/nội dung bản gửi và bằng chứng khách hàng trước khi chi cả hai. |

Ví dụ, doanh nghiệp gửi lô `PAYROLL-2026-06` gồm 100 dòng. Ngân hàng đã thực hiện 80 dòng, nhưng phản hồi về ứng dụng bị timeout. Doanh nghiệp gửi lại cùng mã lô. Ngân hàng phải trả kết quả của lô gốc và tiếp tục xử lý các dòng chưa có kết quả theo trạng thái hiện tại; không chi lại 80 dòng đã thành công.

Nếu doanh nghiệp tạo lô `PAYROLL-BONUS-2026-06` riêng để trả thưởng cùng ngày, đây có thể là lô độc lập dù có nhiều người nhận trùng với lô lương. Ngân hàng phải kiểm tra bằng chứng xác nhận, ngân sách, hạn mức và quyền phê duyệt của lô thưởng; không gộp với lô lương theo tên người nhận.

## 13. Một dòng thành công, dòng khác thất bại

Trong mô hình partial processing, mỗi dòng có vòng đời riêng. Một dòng bị từ chối không tự động làm đảo các dòng đã ghi có, trừ khi lô được thiết kế all-or-none và chưa có dòng nào rời trạng thái có thể hủy.

| Kết quả | Xử lý |
|---|---|
| Dòng A thành công, B bị từ chối trước ghi nợ | Giữ kết quả A; giải phóng khoản giữ B; không tạo bút toán hoàn cho B nếu chưa ghi nợ. |
| A thành công, B đã ghi nợ rồi bị ngân hàng nhận trả | Theo dõi hoàn trả B; ghi có lại khi có căn cứ tiền về; A không bị đảo. |
| A chưa rõ kết quả, B thành công | Tra soát A theo mã dòng; không gửi lại A hoặc đảo B. |
| A và B đều thành công, C lỗi dữ liệu | Báo lô hoàn tất một phần; tổng tiền trích chỉ gồm A và B cùng phí tương ứng. |
| Lô all-or-none bị lỗi trước khi gửi bất kỳ dòng nào | Từ chối lô theo quy tắc; không tạo bút toán chi cho từng dòng. |
| Lô all-or-none đã gửi một số dòng rồi mới có lỗi ngoài hệ thống | Theo dõi từng dòng đã gửi; xử lý hủy/return nếu có căn cứ; không giả định toàn bộ đã rollback. |

Nếu khách hàng muốn tất cả khoản chi chỉ được thực hiện khi mọi người nhận đều hợp lệ, cần chọn quy tắc all-or-none trước khi gửi và ngân hàng phải có khả năng bảo đảm điều kiện đó ở điểm xử lý. Không suy luận yêu cầu này từ việc khách hàng gửi nhiều dòng trong cùng một file.

## 14. Phí, đồng tiền và số tiền người nhận thực nhận

Phí chi hộ có thể thu theo lô, theo dòng, theo ngân hàng nhận hoặc theo đồng tiền. Cần nêu rõ cách tính và ai chịu phí.

| Cách thu | Tác động |
|---|---|
| Phí theo lô | Một khoản phí cho việc tiếp nhận/xử lý danh sách, có thể phát sinh dù một số dòng bị từ chối tùy biểu phí. |
| Phí theo dòng | Mỗi khoản chi có phí riêng; cần xác định chỉ thu khi dòng được chấp nhận, gửi đi hay hoàn tất. |
| Phí ngân hàng nhận/trung gian | Có thể bị khấu trừ khỏi số tiền chuyển hoặc thu riêng theo tuyến thanh toán. |
| Phí quy đổi ngoại tệ | Phát sinh khi đồng tiền nguồn khác đồng tiền nhận; cần lưu tỷ giá, thời điểm và số tiền trước/sau quy đổi. |

Nếu doanh nghiệp yêu cầu người nhận nhận đúng số tiền ròng, ngân hàng phải xác định ai chịu phí và có cần gross-up số tiền chi hay không. Không tự tăng số tiền dòng để bù phí nếu tổng lô và phê duyệt chưa cho phép. Với dòng bị từ chối, phí có thể được hoàn hoặc không hoàn tùy thời điểm phát sinh và biểu phí; phải thông báo rõ.

Nếu lô có nhiều đồng tiền, tổng tiền không thể cộng trực tiếp thành một con số nếu không quy đổi. Cần tổng hợp riêng theo đồng tiền hoặc dùng tỷ giá quy đổi có căn cứ để báo cáo tổng giá trị; không dùng tỷ giá tùy chọn chỉ để khớp tổng lô.

## 15. Từ chối, hoàn trả và thay đổi người nhận

Một dòng có thể bị từ chối trước khi ghi nợ, bị ngân hàng nhận từ chối sau khi đã gửi, hoặc được ghi có rồi mới phát sinh yêu cầu thu hồi. Mỗi tình huống có tác động khác nhau đến số dư và hồ sơ.

| Tình huống | Hướng xử lý | Tác động tài chính |
|---|---|---|
| Tài khoản không hợp lệ trước khi ghi nợ | Từ chối dòng hoặc yêu cầu sửa dữ liệu. | Không ghi nợ tiền gốc; giải phóng khoản giữ nếu có. |
| Ngân hàng nhận từ chối sau khi ngân hàng gửi đã ghi nợ | Ghi nhận trạng thái return/reject và theo dõi tiền hoàn. | Không ghi có lại khách hàng tổ chức trước khi có căn cứ hoàn; hoàn theo số thực nhận. |
| Người nhận đã được ghi có nhưng khách hàng báo sai người | Yêu cầu recall/thu hồi qua ngân hàng nhận theo quy tắc. | Không tự ghi nợ tài khoản người nhận; chỉ hoàn cho khách hàng khi tiền thu hồi được hoặc có căn cứ khác. |
| Khách hàng sửa tài khoản người nhận trước khi dòng được gửi | Cập nhật phiên bản dòng và phê duyệt lại theo mức trọng yếu. | Kiểm tra lại số dư, hạn mức và xác minh người nhận; không tạo thêm khoản chi. |
| Khách hàng sửa người nhận sau khi lệnh đã gửi | Xử lý amendment/recall/return theo trạng thái. | Không tự chuyển khoản đã gửi sang người nhận mới. |
| Dòng bị trả lại với phí/tỷ giá | Đối chiếu số tiền hoàn, phí và đồng tiền. | Ghi có lại số thực nhận; phần chênh lệch được giải thích riêng. |

Không sửa trực tiếp lịch sử dòng đã gửi để thay người nhận. Cần giữ nội dung gốc, yêu cầu sửa, phản hồi ngân hàng nhận và kết quả return/ghi có mới để tra soát.

## 16. Tải cao, độ trễ và tính đúng của số dư

Chi hộ theo danh sách có thể tạo hàng trăm hoặc hàng nghìn dòng cùng lúc. Tải cao làm tăng nguy cơ dòng bị xử lý trùng, kết quả cập nhật không đồng bộ và nhiều dòng cùng sử dụng một nguồn tiền. Yêu cầu nghiệp vụ phải xác định mục tiêu p95/p99 cho tiếp nhận file, kiểm tra lô, xác minh người nhận, phê duyệt, cấp vốn, gửi dòng và trả kết quả.

Các nguyên tắc cần bảo đảm:

- Mỗi lô và mỗi dòng có định danh duy nhất trong phạm vi khách hàng/kênh; gửi lại cùng mã không tạo khoản chi mới.
- Hai lô độc lập cần có hai bằng chứng xác nhận riêng; mỗi lô được kiểm tra hạn mức và số dư tổng hợp.
- Tổng khoản giữ/ghi nợ không vượt số dư khả dụng và hạn mức được phép; khoản giữ đã chuyển thành ghi nợ không bị trừ lần hai.
- Mỗi dòng chỉ có một lần ghi nợ và một kết quả ghi có/hoàn cuối cùng; các lần gửi lại nhận trạng thái dòng gốc.
- Các dòng xử lý song song phải kiểm soát tổng tiền từ cùng tài khoản nguồn, không cùng kiểm tra một số dư cũ rồi vượt số dư.
- Nếu một dòng chưa rõ kết quả, không tự gửi lại bằng mã dòng mới; tra cứu theo mã gốc và tham chiếu thanh toán.
- Lỗi một dòng không được làm mất trạng thái hoặc bút toán của dòng khác.
- Trạng thái cấp lô phải được tổng hợp từ trạng thái từng dòng và chỉ được coi là hoàn tất khi đáp ứng định nghĩa đã công bố.
- Kết quả xác minh người nhận phải gắn với phiên bản dữ liệu và thời điểm; không dùng kết quả cũ cho tài khoản đã thay đổi.
- Hàng đợi xử lý, khoản chờ và dòng lỗi phải có tuổi xử lý, chủ sở hữu và cơ chế cảnh báo.

Ví dụ, tài khoản nguồn có 2 tỷ đồng khả dụng; lô A yêu cầu chi 1,2 tỷ và lô B yêu cầu chi 900 triệu, cả hai được gửi gần như đồng thời. Ngân hàng không được kiểm tra mỗi lô trên cùng số dư 2 tỷ rồi chấp nhận cả hai. Phải giữ/ghi nợ theo thứ tự hoặc kiểm tra tổng nghĩa vụ, để tổng tiền và phí không vượt số dư cộng hạn mức hợp lệ.

## 17. Giao dịch chưa rõ kết quả và đối soát

Khi file đã gửi nhưng không nhận được phản hồi, ngân hàng cần xác định trạng thái ở cả cấp lô và cấp dòng. Có thể một số dòng đã ghi có, một số dòng bị từ chối và một số dòng chưa rõ. Không được suy ra trạng thái mọi dòng từ một phản hồi tổng quát của lô.

Đối chiếu tối thiểu:

1. Mã lô, mã dòng, phiên bản file và bằng chứng khách hàng xác nhận.
2. Tổng số dòng/tổng số tiền khách hàng gửi với dữ liệu ngân hàng tiếp nhận.
3. Người nhận, tài khoản, kết quả xác minh và thời điểm xác minh.
4. Người lập, người duyệt, quyền và hạn mức áp dụng.
5. Số dư đầu kỳ, tổng giữ, tổng ghi nợ, phí và số dư còn lại của tài khoản nguồn.
6. Bút toán cấp vốn/tài khoản chi hộ và số dư chưa giải ngân nếu dùng mô hình cấp vốn tổng.
7. Tham chiếu thanh toán, trạng thái gửi/settlement/ghi có/return của từng dòng.
8. Dòng đã gửi lại cùng mã và kết quả gốc; không có bút toán trùng.
9. Dòng độc lập cùng người nhận/số tiền nhưng có mã và căn cứ riêng.
10. Tổng tiền thành công, bị từ chối, đang chờ, đã hoàn trả và số dư tài khoản chờ.

Các sai lệch cần phát hiện gồm: tổng lô không khớp tổng dòng; một dòng có hai lần ghi nợ; một dòng đã ghi có nhưng vẫn còn khoản giữ; dòng bị từ chối nhưng vẫn nằm trong tổng tiền chi; khoản hoàn trả chưa được ghi có lại vào nguồn chi; hai dòng độc lập bị gộp; file gửi lại tạo chi trả trùng; hoặc trạng thái lô “hoàn tất” trong khi còn dòng chưa rõ kết quả.

Nếu có sai lệch, xử lý bằng bút toán điều chỉnh/đảo có phê duyệt và tham chiếu mã lô/mã dòng. Không sửa trực tiếp số dư tài khoản nguồn hoặc xóa dòng lỗi để làm cho tổng lô khớp. Báo cáo cuối ngày cần thể hiện số tiền được cấp vốn, số tiền đã chi, số tiền bị từ chối, số tiền đang treo, số tiền hoàn và phí.

## 18. Ngoại lệ nghiệp vụ

| Ngoại lệ | Kiểm tra nghiệp vụ | Kết quả cần bảo đảm |
|---|---|---|
| Tổng tiền file không khớp tổng các dòng | Tổng từng dòng, số dòng, định dạng và quy tắc làm tròn. | Từ chối/đưa lô vào lỗi dữ liệu trước cấp vốn; không tự sửa tổng. |
| Mã dòng bị trùng trong cùng lô | Mã dòng, dữ liệu người nhận, số tiền và bằng chứng ý định. | Xác định lỗi trùng hay hai nghĩa vụ riêng; không ghi nợ hai lần do cùng dòng. |
| Tài khoản nhận không hợp lệ | Phản hồi tra cứu/ngân hàng nhận. | Từ chối hoặc yêu cầu sửa dòng; không tự thay tài khoản. |
| Tên người nhận khớp một phần | Kết quả so khớp và quy tắc ngưỡng. | Yêu cầu xác minh bổ sung nếu cần; không tự đánh dấu đã xác minh. |
| Ngân hàng nhận không hỗ trợ tra cứu tên | Khả năng dịch vụ và kiểm soát thay thế. | Ghi rõ không hỗ trợ; áp dụng quy trình khác nếu được phép. |
| Danh sách thay đổi sau phê duyệt | Phiên bản cũ/mới, trường thay đổi và người sửa. | Đánh giá lại quyền, phê duyệt và xác minh; không thực hiện bản chưa duyệt. |
| Tổng lô vượt số dư khả dụng | Tổng tiền, phí, hold, giao dịch khác và hạn mức. | Từ chối toàn bộ hoặc xử lý một phần theo chính sách; không vượt số dư. |
| Tổng lô vượt hạn mức ngày | Lịch sử giao dịch và các lô đang giữ. | Áp dụng hạn mức tổng hợp; yêu cầu cấp duyệt bổ sung hoặc từ chối. |
| Một dòng lỗi trong lô partial | Mã lỗi và quy tắc xử lý một phần. | Các dòng hợp lệ tiếp tục; dòng lỗi giữ trạng thái riêng. |
| Một dòng lỗi trong lô all-or-none trước khi gửi | Trạng thái từng dòng và điểm cam kết. | Từ chối cả lô theo thỏa thuận; không ghi nợ dòng nào. |
| Một số dòng đã gửi trước khi lỗi phát sinh | Tham chiếu và trạng thái từng dòng. | Xử lý từng dòng đã gửi; không giả định rollback toàn lô. |
| File bị gửi lại sau timeout | Mã lô, nội dung/phiên bản file và trạng thái từng dòng. | Trả kết quả lô gốc; không chi lại dòng đã xử lý. |
| Hai lô độc lập có người nhận trùng | Hai mã lô, bằng chứng xác nhận và căn cứ chi. | Xử lý riêng nếu hợp lệ; không gộp theo người nhận. |
| Một dòng đã ghi nợ nhưng bị trả lại | Tham chiếu return, số tiền hoàn và phí. | Hoàn đúng dòng khi có căn cứ; không hoàn cả lô. |
| Dòng chưa rõ kết quả khi chốt ngày | Nhật ký gửi, settlement, ngân hàng nhận và bút toán. | Đưa vào tra soát; không tự đánh dấu thất bại hoặc gửi lại mã mới. |
| Người nhận thay đổi tài khoản ngay trước ngày chi | Phiên bản danh sách, hồ sơ xác nhận và quyền sửa. | Xác minh lại và phê duyệt lại theo mức trọng yếu. |

## 19. Ví dụ nghiệp vụ tổng hợp

### Ví dụ A: Lô trả lương, một dòng sai tài khoản

Doanh nghiệp gửi lô trả lương gồm 50 nhân viên, tổng tiền 750.000.000 đồng. Lô được cấu hình xử lý một phần. Sau khi kiểm tra, 49 dòng hợp lệ; một dòng có số tài khoản không tồn tại.

Ngân hàng giữ/ghi nợ tổng số tiền của 49 dòng hợp lệ cùng phí theo chính sách; dòng sai bị từ chối và không làm giảm số dư tài khoản nguồn. Kết quả cấp lô là “hoàn tất một phần”; báo cáo chỉ rõ 49 dòng được thực hiện và 1 dòng bị từ chối. Doanh nghiệp cập nhật tài khoản của nhân viên và gửi lệnh mới cho dòng đó sau khi xác nhận riêng; ngân hàng không tự tạo khoản chi thay thế.

### Ví dụ B: Lô all-or-none có một người nhận chưa xác minh

Doanh nghiệp gửi lô thanh toán 20 nhà cung cấp, cấu hình toàn bộ hoặc không thực hiện. Một người nhận mới có kết quả tên không khớp và chưa có hồ sơ xác minh. Vì lô chưa gửi bất kỳ dòng nào ra hệ thống thanh toán, ngân hàng từ chối/giữ toàn bộ lô theo thỏa thuận và yêu cầu doanh nghiệp xác minh. Không ghi nợ một phần 19 dòng còn lại nếu khách hàng đã chọn all-or-none.

### Ví dụ C: Gửi lại lô sau timeout

Doanh nghiệp gửi lô `BATCH-9001` gồm 100 dòng. Ngân hàng đã thực hiện 70 dòng, 20 dòng bị từ chối và 10 dòng đang chờ phản hồi; ứng dụng của doanh nghiệp timeout. Doanh nghiệp gửi lại cùng lô `BATCH-9001`.

Ngân hàng tra cứu lô gốc và trả kết quả hiện có. 70 dòng thành công không được ghi nợ/ghi có lại; 20 dòng từ chối giữ kết quả từ chối; 10 dòng đang chờ tiếp tục được tra soát theo tham chiếu cũ. Không coi lần gửi lại là lô thứ hai.

### Ví dụ D: Hai lô độc lập có người nhận trùng

Doanh nghiệp gửi lô lương `PAY-2026-06` và lô thưởng `BONUS-2026-06`. Một số nhân viên xuất hiện trong cả hai danh sách, nhưng đây là hai khoản chi có căn cứ và hai lần phê duyệt riêng. Ngân hàng xử lý hai lô độc lập, kiểm tra tổng hạn mức và số dư nguồn, tạo mã dòng riêng theo từng lô. Không gộp hai khoản của cùng nhân viên thành một dòng.

### Ví dụ E: Một dòng bị trả sau khi đã ghi nợ

Lô có 10 dòng đã được ghi nợ theo từng dòng. Chín dòng ghi có thành công; dòng thứ mười bị ngân hàng nhận trả lại do tài khoản đóng. Ngân hàng theo dõi return của dòng thứ mười, đối chiếu tiền hoàn và phí, rồi ghi có lại tài khoản nguồn theo số tiền thực nhận. Chín dòng còn lại không bị đảo.

## 20. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận chi hộ theo danh sách và xác nhận người được nhận. Quy tắc so khớp tên, phí, hạn mức, xử lý toàn bộ/một phần và thời gian phản hồi phải lấy từ hợp đồng dịch vụ và chính sách có hiệu lực.

| Mã | Điều kiện kiểm tra | Kết quả được chấp nhận |
|---|---|---|
| AC-01 | Khách hàng gửi một danh sách chi hộ. | Tạo mã lô và mã từng dòng; lưu tổng số dòng, tổng tiền, đồng tiền và tài khoản nguồn. |
| AC-02 | Tổng lô không khớp tổng các dòng. | Phát hiện trước cấp vốn/thực hiện; từ chối hoặc yêu cầu sửa theo quy tắc, không tự điều chỉnh tổng. |
| AC-03 | Một dòng thiếu trường người nhận/tài khoản. | Gắn lỗi đúng mã dòng; xử lý theo quy tắc all-or-none/partial đã chọn. |
| AC-04 | Kiểm tra định dạng tài khoản và ngân hàng nhận. | Phân biệt định dạng hợp lệ với xác nhận tài khoản tồn tại/đang hoạt động. |
| AC-05 | Dịch vụ trả kết quả tên người nhận khớp. | Lưu nguồn, thời điểm và kết quả; chỉ cho qua bước xác minh, không coi là bằng chứng ghi có. |
| AC-06 | Dịch vụ trả tên khớp một phần/không khớp. | Áp dụng ngưỡng; tạm dừng hoặc yêu cầu xác minh bổ sung; không tự sửa người nhận. |
| AC-07 | Ngân hàng nhận không hỗ trợ tra cứu tên. | Hiển thị đúng trạng thái không hỗ trợ và áp dụng kiểm soát thay thế nếu chính sách cho phép. |
| AC-08 | Thông tin người nhận thay đổi sau xác minh/phê duyệt. | Xác minh lại và phê duyệt lại theo mức trọng yếu; không dùng kết quả cũ cho dữ liệu mới. |
| AC-09 | Lô chờ phê duyệt theo ma trận quyền. | Lưu người lập/người duyệt, cấp duyệt, thời điểm và phiên bản danh sách đã duyệt. |
| AC-10 | Tổng lô và phí nằm trong số dư/hạn mức. | Giữ/ghi nợ đúng tổng theo mô hình cấp vốn; không trừ khoản giữ lần hai khi ghi nợ. |
| AC-11 | Tổng lô vượt số dư khả dụng hoặc hạn mức. | Từ chối toàn bộ hoặc xử lý một phần theo quy tắc đã chọn; không vượt khả năng sử dụng. |
| AC-12 | Lô cấu hình all-or-none có một dòng lỗi trước khi gửi. | Không thực hiện dòng nào; trả lý do lỗi và trạng thái lô theo thỏa thuận. |
| AC-13 | Lô cấu hình partial có một dòng lỗi. | Dòng hợp lệ tiếp tục; dòng lỗi được từ chối/giữ riêng; tổng tiền trích chỉ gồm dòng thực hiện. |
| AC-14 | Một dòng đã ghi nợ nhưng bị ngân hàng nhận trả. | Theo dõi return riêng; ghi có hoàn khi có căn cứ và đúng số tiền thực nhận; không đảo dòng khác. |
| AC-15 | Lô có nhiều đồng tiền. | Tổng hợp riêng theo đồng tiền hoặc quy đổi bằng tỷ giá có căn cứ; không cộng số tiền khác loại trực tiếp. |
| AC-16 | Gửi lại cùng mã lô sau timeout. | Trả trạng thái lô gốc; không ghi nợ/chi lại các dòng đã xử lý. |
| AC-17 | Gửi lại cùng mã dòng trong lô. | Chỉ một lần giữ/ghi nợ/ghi có; các lần truyền lại liên kết về dòng gốc. |
| AC-18 | Hai lô độc lập có người nhận trùng. | Xử lý riêng nếu có hai bằng chứng xác nhận/căn cứ chi; kiểm tra số dư và hạn mức tổng hợp. |
| AC-19 | Tải cao với nhiều dòng/lô cùng tài khoản nguồn. | Độ trễ p95/p99 đạt mục tiêu; tổng giữ/ghi nợ không vượt số dư/hạn mức; trạng thái cấp lô/dòng nhất quán. |
| AC-20 | Đối soát cuối ngày lô chi hộ. | Khớp mã lô/dòng, xác minh người nhận, phê duyệt, số dư, khoản giữ, bút toán, phí, settlement, ghi có/return; dòng chưa rõ có mã tra soát. |

Một lô chi hộ chỉ được coi là xử lý đúng khi ngân hàng chứng minh được danh sách đã nhận khớp với tổng hợp, từng người nhận được xác minh theo mức dịch vụ đã cam kết, quyền phê duyệt và hạn mức được đáp ứng, nguồn tiền được giữ/ghi nợ đúng một lần, và kết quả được xác định riêng cho từng dòng. Gửi lại cùng lô hoặc cùng dòng không tạo thêm khoản chi; hai lô/dòng độc lập có căn cứ riêng phải được xử lý riêng. Đối soát cuối ngày phải giải thích được toàn bộ số tiền đã chi, bị từ chối, đang chờ và được hoàn trả.
