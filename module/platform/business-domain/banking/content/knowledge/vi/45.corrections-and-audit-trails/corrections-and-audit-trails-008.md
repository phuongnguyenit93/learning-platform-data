# Lịch sử thay đổi quyền, hạn mức và dữ liệu giao dịch

## 1. Mục tiêu nghiệp vụ

Trong ngân hàng, quyền giao dịch, hạn mức và dữ liệu của một lệnh có thể thay đổi nhiều lần trong vòng đời nghiệp vụ. Nhân viên được cấp quyền lập lệnh, sau đó được bổ sung quyền kiểm soát; quyền có thể bị thu hồi khi chuyển đơn vị. Hạn mức khách hàng có thể được phê duyệt, điều chỉnh, tạm dừng hoặc khôi phục. Một lệnh chuyển tiền có thể được lập, trả lại, sửa thông tin, trình duyệt, phê duyệt và thực thi. Mỗi thay đổi có thể ảnh hưởng trực tiếp đến khả năng giao dịch, số dư, nghĩa vụ thanh toán và trách nhiệm của người quyết định.

Lịch sử thay đổi phải giúp ngân hàng trả lời được:

- Ai đã thay đổi quyền, hạn mức hoặc dữ liệu giao dịch?
- Thay đổi dựa trên quyết định, hồ sơ hay yêu cầu nào?
- Ai kiểm tra và ai phê duyệt thay đổi?
- Nội dung trước và sau thay đổi là gì?
- Thay đổi có hiệu lực từ lúc nào, được hệ thống ghi nhận lúc nào và hết hiệu lực lúc nào?
- Giao dịch nào đã sử dụng quyền hoặc hạn mức tại thời điểm thay đổi?
- Một lệnh đã được duyệt theo phiên bản dữ liệu nào?
- Khi dữ liệu giao dịch thay đổi sau phê duyệt, có phải trình duyệt lại không?
- Nếu bút toán đã ghi sổ, việc sửa sai được thực hiện bằng reversal/adjustment nào?
- Làm sao phân biệt một yêu cầu cập nhật được gửi lại với hai thay đổi hợp lệ riêng biệt?
- Khi nhiều thay đổi xảy ra đồng thời hoặc đến sai thứ tự, ngân hàng bảo đảm quyền, hạn mức và số dư đúng thế nào?

Audit trail (dấu vết kiểm toán) là bằng chứng về các sự kiện và quyết định đã xảy ra. Nó phải cho phép tái dựng trạng thái tại một thời điểm trong quá khứ, xác định người chịu trách nhiệm và nối được thay đổi với giao dịch, bút toán hoặc nghĩa vụ liên quan. Một trường trạng thái hiện tại không thay thế được lịch sử.

Nội dung tập trung vào nghiệp vụ ngân hàng. Thời hạn lưu trữ, quyền truy cập hồ sơ, cách xử lý dữ liệu cá nhân và căn cứ điều chỉnh phải theo quy định pháp luật, hợp đồng, chính sách bảo mật và quy chế kế toán của ngân hàng. Số tiền, ngưỡng và thời gian trong ví dụ là giả định minh họa.

## 2. Phân biệt ba loại lịch sử

| Loại lịch sử | Đối tượng | Câu hỏi cần trả lời |
|---|---|---|
| Lịch sử quyền (Access/Authority History) | Nhân viên, khách hàng, người đại diện, vai trò, ủy quyền | Ai được phép làm gì, trong phạm vi nào và vào thời điểm nào? |
| Lịch sử hạn mức (Limit History) | Hạn mức giao dịch, tín dụng, thấu chi, kênh, sản phẩm | Mức được duyệt, mức đã dùng, mức còn lại và thời điểm hiệu lực thay đổi ra sao? |
| Lịch sử dữ liệu giao dịch (Transaction Data History) | Chỉ thị, tài khoản, người thụ hưởng, số tiền, phí, ngày giá trị, trạng thái | Nội dung nào được lập, sửa, duyệt, thực thi và điều chỉnh? |

Ba loại lịch sử có liên hệ nhưng không thay thế nhau. Ví dụ nhân viên được tăng hạn mức phê duyệt không đồng nghĩa hạn mức tín dụng của khách hàng tăng. Khách hàng được tăng hạn mức chuyển tiền không đồng nghĩa một lệnh đã được phê duyệt tự động tăng số tiền. Một lệnh được sửa trước ghi sổ không đồng nghĩa đã phát sinh bút toán điều chỉnh.

## 3. Nguyên tắc ghi nhận lịch sử

### 3.1. Lưu sự kiện thay đổi

Mỗi thay đổi quan trọng cần được ghi nhận như một sự kiện riêng, có mã tham chiếu và thời điểm. Không chỉ lưu giá trị hiện tại rồi ghi đè giá trị cũ.

Ví dụ quyền phê duyệt chuyển tiền của nhân viên được đổi từ 100 triệu lên 300 triệu VND. Lịch sử cần giữ:

- Giá trị cũ: 100 triệu.
- Giá trị mới: 300 triệu.
- Phạm vi quyền: loại giao dịch, chi nhánh, đồng tiền, kênh.
- Người đề nghị và người phê duyệt.
- Căn cứ quyết định nhân sự/ủy quyền.
- Thời điểm hiệu lực.
- Thời điểm hệ thống áp dụng.
- Lý do và mã yêu cầu.

### 3.2. Không xóa lịch sử đã có hiệu lực

Nếu một thay đổi bị nhập sai, tạo sự kiện sửa/thu hồi mới có tham chiếu đến sự kiện sai. Không xóa dấu vết ban đầu để làm như thay đổi chưa từng xảy ra.

### 3.3. Phân biệt thời điểm nghiệp vụ và thời điểm hệ thống

Một thay đổi có thể được phê duyệt lúc 10:00 nhưng hệ thống chỉ áp dụng lúc 10:05. Cần lưu ít nhất:

- Thời điểm người dùng đề nghị.
- Thời điểm phê duyệt.
- Thời điểm hiệu lực nghiệp vụ.
- Thời điểm hệ thống áp dụng.
- Thời điểm thay đổi được ghi vào kho lịch sử.

Nếu có hiệu lực hồi tố, phải lưu căn cứ và phân biệt ngày hiệu lực với thời điểm thực tế ra quyết định. Không sửa timestamp để che giấu độ trễ áp dụng.

### 3.4. Xác định người thực hiện thực tế

Mọi thao tác phải gắn với định danh người dùng hoặc quy trình tự động đã được ủy quyền. Không ghi người phê duyệt là người lập chỉ vì cùng một tài khoản kỹ thuật chạy cả hai bước.

### 3.5. Lưu trước và sau thay đổi

Đối với trường dữ liệu trọng yếu, cần lưu giá trị trước, giá trị sau, loại thao tác (thêm/sửa/thu hồi), lý do và tham chiếu hồ sơ. Không chỉ ghi dòng “đã cập nhật”.

## 4. Trường thông tin tối thiểu của một audit event

| Nhóm | Trường |
|---|---|
| Nhận diện | Audit Event ID, loại đối tượng, mã đối tượng, mã yêu cầu |
| Hành động | Create, Grant, Change, Revoke, Suspend, Resume, Approve, Reject, Correct |
| Giá trị | Before Value, After Value, trường thay đổi, phiên bản |
| Chủ thể | Người thực hiện, vai trò, đơn vị, kênh |
| Kiểm soát | Người kiểm tra, người phê duyệt, cấp thẩm quyền |
| Căn cứ | Mã quyết định, hồ sơ, hợp đồng, yêu cầu khách hàng |
| Thời gian | Requested At, Approved At, Effective At, Applied At, Recorded At |
| Phạm vi | Sản phẩm, tài khoản, chi nhánh, đồng tiền, kênh, loại giao dịch |
| Kết quả | Thành công, từ chối, chờ, lỗi, hết hạn, thu hồi |
| Liên kết | Transaction ID, Limit ID, Permission ID, Journal ID, Original Event ID |
| Bằng chứng | Chứng từ, chữ ký/xác thực, lý do, ghi chú xử lý |

Không phải mọi trường đều cần hiển thị cho mọi người dùng. Tuy nhiên, hồ sơ nghiệp vụ và kiểm toán phải truy xuất được các trường cần thiết theo quyền truy cập.

## 5. Lịch sử thay đổi quyền nhân viên

### 5.1. Cấp quyền

Khi nhân viên được cấp quyền mới, hồ sơ cần xác định:

- Nhân viên và đơn vị công tác.
- Vai trò được cấp.
- Loại nghiệp vụ/sản phẩm.
- Hành động được phép: lập, kiểm soát, phê duyệt, thực thi, tra soát.
- Phạm vi tài khoản/khách hàng/chi nhánh.
- Đồng tiền và hạn mức.
- Thời điểm bắt đầu/kết thúc.
- Người đề nghị, người phê duyệt và căn cứ.

Không cấp quyền chung như “quản lý giao dịch” nếu không rõ nhân viên được lập, duyệt hay thực thi.

### 5.2. Sửa quyền

Khi thay đổi phạm vi, lưu cả phần được thêm và phần bị bỏ. Ví dụ nhân viên chuyển từ chi nhánh A sang B:

- Thu hồi quyền gắn với chi nhánh A.
- Cấp quyền mới gắn với chi nhánh B.
- Xử lý các giao dịch đang chờ duyệt của nhân viên.
- Xác định quyết định đã phê duyệt trước thời điểm chuyển đơn vị còn hiệu lực hay không theo quy chế.

Không sửa trực tiếp thuộc tính chi nhánh cũ thành chi nhánh mới nếu cần chứng minh nhân viên từng có quyền tại A.

### 5.3. Thu hồi quyền

Thu hồi có thể do nghỉ việc, điều chuyển, hết nhiệm vụ, vi phạm kiểm soát, hết thời hạn ủy quyền hoặc thay đổi tổ chức. Lịch sử phải ghi lý do, người ra quyết định, thời điểm thu hồi và các giao dịch bị ảnh hưởng.

### 5.4. Tạm đình chỉ và khôi phục

Tạm đình chỉ quyền không giống thu hồi vĩnh viễn. Cần lưu:

- Phạm vi bị đình chỉ.
- Lý do và thời hạn rà soát.
- Người phê duyệt.
- Điều kiện khôi phục.
- Người xác nhận khôi phục.

Khi khôi phục, không mặc định quyền cũ được phục hồi toàn bộ nếu vai trò hoặc hạn mức đã thay đổi.

### 5.5. Quyền tạm thời

Quyền hỗ trợ trong thời gian nghỉ phép hoặc xử lý sự cố phải có thời hạn và phạm vi cụ thể. Khi hết hạn, quyền phải tự hết hiệu lực hoặc được thu hồi có kiểm soát. Các giao dịch được duyệt bằng quyền tạm thời phải liên kết được với quyết định ủy quyền.

## 6. Lịch sử ủy quyền và người thay thế

Ủy quyền cần ghi người ủy quyền, người được ủy quyền, vai trò, phạm vi, hạn mức, đơn vị, đồng tiền, thời gian hiệu lực và điều kiện ủy quyền tiếp.

Ví dụ giám đốc chi nhánh ủy quyền cho phó giám đốc duyệt chuyển tiền đến 500 triệu VND trong thời gian nghỉ phép. Lịch sử cần thể hiện:

- Quyết định ủy quyền và lý do.
- Ngày bắt đầu/kết thúc.
- Loại giao dịch được duyệt.
- Hạn mức theo từng giao dịch và tổng hạn mức nếu có.
- Các trường hợp loại trừ.
- Người phê duyệt ủy quyền.
- Các quyết định được ký trong thời gian ủy quyền.

Nếu ủy quyền bị thu hồi giữa kỳ, các quyết định sau thời điểm thu hồi không được dùng quyền cũ. Các quyết định đã ban hành trước thời điểm thu hồi được xử lý theo quy chế hiệu lực quyết định.

## 7. Lịch sử thay đổi hạn mức

### 7.1. Phân biệt loại hạn mức

Ngân hàng có thể quản lý nhiều hạn mức khác nhau:

- Hạn mức giao dịch của khách hàng theo ngày/lần/kênh.
- Hạn mức thẻ, ATM, POS hoặc thanh toán trực tuyến.
- Hạn mức phê duyệt của nhân viên.
- Hạn mức tín dụng được cấp cho khách hàng.
- Hạn mức thấu chi.
- Hạn mức giải ngân còn khả dụng.
- Hạn mức ngoại hối hoặc thanh toán quốc tế.
- Hạn mức đối tác/chi nhánh.

Mỗi loại có chủ thể, đơn vị tính, chu kỳ reset và cơ chế phê duyệt riêng. Không ghi một trường “limit” chung cho mọi nghiệp vụ.

### 7.2. Các sự kiện vòng đời hạn mức

Một hạn mức có thể có các sự kiện:

1. Đề nghị cấp mới.
2. Thẩm định và phê duyệt.
3. Kích hoạt.
4. Tăng/giảm.
5. Gia hạn.
6. Tạm dừng.
7. Khôi phục.
8. Hết hiệu lực.
9. Thu hồi/hủy.
10. Giải phóng phần đã sử dụng.

Mỗi sự kiện cần mã hạn mức, phiên bản, giá trị trước/sau, căn cứ và ngày hiệu lực.

### 7.3. Giá trị hạn mức và mức sử dụng

Phân biệt:

- Hạn mức được duyệt.
- Hạn mức đang có hiệu lực.
- Hạn mức đã sử dụng.
- Cam kết chưa giải ngân.
- Giao dịch đang giữ hạn mức.
- Hạn mức còn khả dụng.

Ví dụ hạn mức tín dụng 5 tỷ VND, dư nợ đã giải ngân 2 tỷ, cam kết chưa giải ngân 1 tỷ. Nếu chính sách tính cả cam kết vào mức sử dụng, hạn mức còn khả dụng là 2 tỷ, không phải 3 tỷ.

### 7.4. Thay đổi hạn mức khi đang có giao dịch chờ

Nếu hạn mức giảm từ 1 tỷ xuống 600 triệu trong khi có lệnh 700 triệu đang chờ duyệt:

- Kiểm tra lệnh đã được giữ hạn mức chưa.
- Xác định thời điểm hiệu lực của mức mới.
- Xác định lệnh có được tiếp tục theo mức cũ đã cam kết hay phải đánh giá lại.
- Không tự áp mức mới hoặc mức cũ mà thiếu quy tắc chuyển tiếp.
- Lưu quyết định xử lý lệnh đang chờ.

## 8. Hiệu lực theo thời gian của quyền và hạn mức

### 8.1. Effective time

Ngày/giờ hiệu lực xác định khi quyền hoặc hạn mức bắt đầu áp dụng cho giao dịch mới. Cần phân biệt với thời điểm yêu cầu, phê duyệt và thời điểm hệ thống hoàn tất cập nhật.

### 8.2. Hết hiệu lực

Quyền/hạn mức hết hạn không được dùng cho giao dịch mới sau thời điểm hết hiệu lực. Giao dịch đã được phê duyệt trước đó được xử lý theo chính sách về hiệu lực quyết định và trạng thái thực thi.

### 8.3. Hiệu lực hồi tố

Nếu quyết định có hiệu lực hồi tố, cần lưu:

- Ngày hiệu lực được xác định.
- Thời điểm quyết định thực tế.
- Người có thẩm quyền chấp thuận hồi tố.
- Lý do và căn cứ.
- Giao dịch trong khoảng thời gian bị ảnh hưởng.
- Cách xử lý giao dịch đã thực hiện trong khoảng đó.

Không thay lịch sử quyền tại thời điểm giao dịch để làm như quyền đã tồn tại nếu quyết định được ban hành sau đó. Phải thể hiện rõ quyết định hồi tố và thời điểm hệ thống nhận biết.

### 8.4. Thứ tự áp dụng thay đổi

Nếu nhiều thay đổi cùng có hiệu lực, cần xác định phiên bản có hiệu lực theo thời điểm, thứ tự phê duyệt và quy tắc nghiệp vụ. Không chỉ dựa vào thứ tự bản ghi được đồng bộ đến hệ thống.

## 9. Lịch sử dữ liệu giao dịch

### 9.1. Trường dữ liệu trọng yếu

Các trường thường ảnh hưởng đến nghĩa vụ tài chính hoặc rủi ro:

- Tài khoản nguồn.
- Tài khoản/người thụ hưởng.
- Số tiền và đồng tiền.
- Phí và bên chịu phí.
- Tỷ giá.
- Ngày giá trị.
- Mục đích/nội dung thanh toán.
- Loại giao dịch.
- Hợp đồng/khế ước/kỳ trả nợ.
- Tài khoản ghi nhận gốc/lãi/phí.
- Điều kiện giải ngân hoặc thanh toán.

Thay đổi một trường trọng yếu có thể làm thay đổi kết quả kiểm soát và thẩm quyền.

### 9.2. Trường mô tả

Một số trường mô tả như ghi chú nội bộ hoặc nhãn tham khảo có thể không làm thay đổi nghĩa vụ tài chính. Tuy nhiên, vẫn cần lưu lịch sử nếu trường đó được dùng làm căn cứ xử lý, tra soát hoặc thông báo.

### 9.3. Phiên bản giao dịch

Mỗi lần sửa trước khi ghi sổ cần tạo phiên bản hoặc sự kiện thay đổi có thể truy vết. Quyết định phê duyệt phải gắn với đúng phiên bản. Nếu sửa tài khoản nhận sau khi duyệt, không dùng quyết định cũ cho phiên bản mới.

### 9.4. Dữ liệu gốc và dữ liệu chuẩn hóa

Giữ được chỉ thị khách hàng ban đầu và dữ liệu chuẩn hóa do ngân hàng xử lý. Ví dụ tên người thụ hưởng có thể được chuẩn hóa ký tự hoặc viết hoa, nhưng không được làm mất dữ liệu gốc cần thiết để chứng minh khách đã chỉ thị cho ai.

## 10. Thay đổi trước ghi sổ và sau ghi sổ

Đây là ranh giới nghiệp vụ quan trọng:

| Trạng thái | Cách xử lý thay đổi |
|---|---|
| Draft | Maker có thể sửa theo quyền; lưu phiên bản nếu chính sách yêu cầu |
| Submitted/Checking | Trả lại để sửa hoặc hủy yêu cầu; lưu lý do và người thực hiện |
| Pending Approval | Thay đổi trọng yếu làm mất hiệu lực quyết định đang chờ; phải kiểm tra lại |
| Approved, chưa thực thi | Thu hồi/hủy quyết định hoặc tạo phiên bản mới và trình duyệt lại |
| Pending Execution | Dừng thực thi nếu có thể; xác định có phát sinh hold/payable chưa |
| Posted | Không sửa trực tiếp journal; dùng reversal/adjustment |
| Settled | Không thể coi là chỉ sửa dữ liệu; cần quy trình recall/return/thu hồi hoặc bút toán điều chỉnh phù hợp |

Một giao dịch đã ghi sổ là sự kiện tài chính đã xảy ra. Sửa trường dữ liệu trên màn hình không thể xóa tác động đó.

## 11. Quy trình thay đổi quyền

1. Nhận đề nghị cấp/sửa/thu hồi quyền từ đơn vị có thẩm quyền.
2. Xác minh nhân viên, đơn vị, vai trò và quyết định nhân sự/ủy quyền.
3. Xác định hành động, sản phẩm, phạm vi, đồng tiền và hạn mức.
4. Kiểm tra xung đột nhiệm vụ và quyền hiện có.
5. Trình checker/approver theo ma trận.
6. Ghi nhận phiên bản quyền mới và thời điểm hiệu lực.
7. Áp dụng quyền lên các kênh/hệ thống liên quan.
8. Xác minh trạng thái áp dụng và ghi thời điểm thực tế.
9. Xử lý các giao dịch đang chờ của người bị thay đổi quyền.
10. Đối soát quyền hiệu lực với danh sách nhân sự và quyết định gốc.

Không để người đề nghị tự phê duyệt và tự cấp quyền cho mình nếu chính sách yêu cầu độc lập. Quản trị hệ thống chỉ thực thi quyết định đã được phê duyệt.

## 12. Quy trình thay đổi hạn mức

1. Nhận đề nghị tăng/giảm/gia hạn/tạm dừng hạn mức.
2. Xác định chủ thể và loại hạn mức.
3. Kiểm tra giá trị hiện tại, mức đã dùng, cam kết và phần còn lại.
4. Xác minh hồ sơ, hợp đồng, tài sản bảo đảm hoặc căn cứ sản phẩm.
5. Xác định thẩm quyền theo giá trị mới và mức rủi ro.
6. Phê duyệt và ghi quyết định.
7. Tạo phiên bản hạn mức mới với thời điểm hiệu lực.
8. Áp dụng cho các giao dịch mới theo quy tắc.
9. Đánh giá giao dịch đang chờ/đã được giữ hạn mức.
10. Đối soát hạn mức được duyệt, đã dùng và còn khả dụng.

Nếu hạn mức giảm, phải xử lý các khoản đã sử dụng hoặc cam kết chưa giải ngân. Không xóa phần sử dụng chỉ vì hạn mức mới thấp hơn.

## 13. Quy trình sửa dữ liệu giao dịch trước khi ghi sổ

Khi giao dịch chưa ghi sổ:

- Xác định ai được phép yêu cầu sửa.
- Trả giao dịch về trạng thái cho phép sửa nếu cần.
- Lưu phiên bản cũ và mới.
- Xác định trường thay đổi có ảnh hưởng số dư, hạn mức, phí, tỷ giá hoặc người hưởng không.
- Chạy lại kiểm tra số dư, hạn mức, quyền và tuân thủ bị ảnh hưởng.
- Trình duyệt lại nếu thay đổi làm thay đổi bản chất hoặc rủi ro.
- Chỉ thực thi phiên bản đã được duyệt cuối cùng.

Ví dụ lệnh chuyển 100 triệu VND đổi tài khoản người nhận sau khi checker đã xác nhận. Dù số tiền không đổi, người nhận thay đổi là trường trọng yếu; phải xác minh lại chỉ thị và phê duyệt theo quy tắc.

## 14. Quy trình sửa sai sau khi đã ghi sổ

Sau khi journal đã được ghi, không sửa trực tiếp dòng bút toán. Cần:

1. Xác định journal gốc và giao dịch liên quan.
2. Xác định sai ở dữ liệu nguồn, tài khoản, số tiền, phí, tỷ giá hay ngày giá trị.
3. Xác định tiền đã clearing/settlement chưa.
4. Xác định khách hàng đã sử dụng khoản ghi Có chưa.
5. Đánh giá quyền điều chỉnh/thu hồi và căn cứ hợp đồng/pháp lý.
6. Lập yêu cầu reversal, return, refund hoặc adjustment.
7. Trình phê duyệt theo thẩm quyền.
8. Ghi bút toán mới có tham chiếu journal gốc.
9. Cập nhật số dư, hạn mức và tài khoản trung gian.
10. Thông báo khách hàng theo trạng thái thực tế.
11. Đối soát lại sổ phụ, GL, clearing và sao kê đối tác.

Reversal đảo tác động của bút toán gốc; adjustment ghi nhận chênh lệch cần sửa; return là khoản thanh toán bị trả lại; refund là giao dịch hoàn tiền theo luồng sản phẩm. Không dùng các thuật ngữ này thay thế nhau.

## 15. Quan hệ giữa audit trail và phê duyệt

Mỗi thay đổi có rủi ro cần thể hiện chuỗi trách nhiệm:

- Maker đề nghị và cung cấp căn cứ.
- Checker xác minh dữ liệu, quyền, hạn mức và ảnh hưởng.
- Approver quyết định trong thẩm quyền.
- Operations/administrator thực thi đúng quyết định.
- Reconciliation xác nhận trạng thái và bút toán sau thay đổi.

Nếu hệ thống tự động áp dụng một thay đổi theo chính sách, audit event phải ghi rõ quy tắc/phiên bản cấu hình và định danh quy trình tự động. Không ghi một tài khoản dịch vụ chung làm mất khả năng xác định ai phê duyệt quy tắc.

## 16. Ví dụ 1: Thu hồi quyền phê duyệt của nhân viên

### 16.1. Dữ kiện giả định

Nhân viên M tại chi nhánh A có quyền phê duyệt chuyển tiền VND đến 200.000.000 VND. Nhân viên được điều chuyển sang bộ phận không còn nhiệm vụ phê duyệt, quyết định điều chuyển có hiệu lực lúc 17:00 ngày 15/06.

### 16.2. Thay đổi quyền

- Trước 17:00: quyền cũ còn hiệu lực theo quyết định.
- Từ 17:00: thu hồi quyền phê duyệt chuyển tiền tại chi nhánh A.
- Quyền lập/tra cứu nếu còn cần thiết được quản lý riêng.
- Giao dịch đang chờ duyệt được chuyển cho approver khác.
- Các quyết định đã phê duyệt trước 17:00 được xử lý theo quy chế hiệu lực và trạng thái thực thi.

### 16.3. Dấu vết

Lưu mã quyết định nhân sự, người đề nghị, người phê duyệt thu hồi, quyền trước/sau, thời điểm hiệu lực 17:00, thời điểm hệ thống áp dụng, các giao dịch đang chờ và người nhận bàn giao.

Nếu hệ thống chỉ cập nhật quyền lúc 17:10, phải lưu độ trễ 10 phút và kiểm tra có giao dịch nào được M phê duyệt trong khoảng này. Không sửa lịch sử để giả định quyền đã bị thu hồi trên hệ thống từ 17:00.

## 17. Ví dụ 2: Tăng hạn mức tín dụng khi còn cam kết chưa giải ngân

### 17.1. Dữ kiện giả định

Khách hàng doanh nghiệp có hạn mức tín dụng 10 tỷ VND. Dư nợ đã giải ngân 4 tỷ, cam kết chưa giải ngân 3 tỷ. Chính sách tính cả cam kết vào hạn mức sử dụng.

Trước thay đổi:

| Chỉ tiêu | Giá trị |
|---|---:|
| Hạn mức được duyệt | 10.000.000.000 |
| Dư nợ đã giải ngân | 4.000.000.000 |
| Cam kết chưa giải ngân | 3.000.000.000 |
| Mức sử dụng | 7.000.000.000 |
| Hạn mức còn khả dụng | 3.000.000.000 |

### 17.2. Tăng hạn mức

Ngân hàng phê duyệt tăng hạn mức lên 12 tỷ VND, hiệu lực từ ngày 01/07. Mức sử dụng hiện tại vẫn 7 tỷ; hạn mức còn khả dụng từ ngày hiệu lực mới là 5 tỷ.

Không ghi giảm dư nợ hoặc xóa cam kết 3 tỷ khi tăng hạn mức. Chỉ giá trị hạn mức được duyệt thay đổi.

### 17.3. Dấu vết

Lưu hạn mức phiên bản 1 là 10 tỷ, phiên bản 2 là 12 tỷ, hồ sơ thẩm định, cấp phê duyệt, ngày hiệu lực, thời điểm hệ thống áp dụng và bảng tính mức sử dụng trước/sau.

## 18. Ví dụ 3: Thay đổi người thụ hưởng sau phê duyệt

### 18.1. Dữ kiện giả định

Doanh nghiệp lập lệnh chuyển 250.000.000 VND cho nhà cung cấp X. Checker đã kiểm tra hóa đơn và approver đã phê duyệt. Trước khi thực thi, khách yêu cầu đổi tài khoản người nhận sang tài khoản Y.

### 18.2. Xử lý

- Không sửa tài khoản người nhận trên phiên bản đã duyệt.
- Thu hồi hiệu lực thực thi của phiên bản cũ theo trạng thái.
- Xác minh chỉ thị mới và hồ sơ nhà cung cấp.
- Tạo phiên bản mới liên kết phiên bản cũ.
- Chạy lại kiểm tra người hưởng, cảnh báo, phí và điều kiện.
- Trình kiểm soát/phê duyệt lại theo ma trận.
- Chỉ thực thi phiên bản mới sau khi đủ điều kiện.

### 18.3. Tác động số dư

Nếu chưa ghi Nợ hoặc chưa giữ tiền, số dư sổ cái không đổi. Nếu đã có hold 250 triệu, phải xác định hold gắn với chỉ thị cũ được duy trì, giải phóng hay chuyển sang phiên bản mới theo quy tắc; không tạo hold thứ hai cho cùng khoản tiền.

## 19. Ví dụ 4: Sửa sai sau khi đã ghi Nợ

### 19.1. Dữ kiện giả định

Ngân hàng ghi Nợ khách A 30.000.000 VND và ghi Có payable clearing. Sau đó phát hiện lệnh đã dùng sai tài khoản nguồn do lỗi nhập liệu. Tiền chưa settlement ra ngoài.

### 19.2. Xử lý

Không sửa trực tiếp tài khoản nguồn trên journal đã ghi. Nếu có căn cứ hủy giao dịch và payable chưa settlement, lập reversal:

~~~text
Journal gốc:
Nợ  Tiền gửi khách hàng A                 30.000.000
Có  Phải trả thanh toán liên ngân hàng     30.000.000

Journal đảo:
Nợ  Phải trả thanh toán liên ngân hàng     30.000.000
Có  Tiền gửi khách hàng A                 30.000.000
~~~

Sau khi xác nhận tiền đã được hoàn lại khả dụng, lập giao dịch mới từ tài khoản đúng, với chỉ thị và phê duyệt hợp lệ.

### 19.3. Nếu đã settlement

Nếu tiền đã chuyển ra ngoài, reversal nội bộ không thu hồi được tiền từ ngân hàng nhận. Phải mở quy trình recall/return, theo dõi khoản phải thu hoặc tiền chờ thu hồi và chỉ ghi nhận hoàn cho khách theo căn cứ phù hợp.

## 20. Ví dụ 5: Điều chỉnh phí đã thu

Khách bị thu phí 55.000 VND nhưng biểu phí áp dụng là 33.000 VND. Nếu journal đã ghi:

~~~text
Nợ  Tiền gửi khách hàng                 55.000
Có  Thu nhập phí dịch vụ                55.000
~~~

Khoản điều chỉnh 22.000 VND được ghi nhận bằng journal mới:

~~~text
Nợ  Thu nhập phí dịch vụ                22.000
Có  Tiền gửi khách hàng                 22.000
~~~

Hồ sơ phải lưu biểu phí áp dụng, lý do thu sai, người kiểm soát/phê duyệt, journal gốc và journal điều chỉnh. Không sửa số tiền trên journal cũ từ 55.000 thành 33.000.

## 21. Ví dụ 6: Thay đổi hạn mức nhân viên và giao dịch đang chờ

Nhân viên N có hạn mức phê duyệt 500 triệu VND. Một lệnh 450 triệu đã được N phê duyệt lúc 14:00, nhưng chưa thực thi. Quyết định giảm hạn mức của N xuống 300 triệu có hiệu lực lúc 15:00.

Ngân hàng phải xác định:

- Quyết định 14:00 có hợp lệ tại thời điểm ký không?
- Quy chế có yêu cầu phê duyệt còn hiệu lực đến lúc thực thi không?
- Lệnh đã có quyết định cuối cùng hay còn cấp duyệt khác?
- Có thay đổi dữ liệu giao dịch hoặc điều kiện thực thi không?
- Có căn cứ thu hồi quyết định đã ban hành không?

Không tự động kết luận lệnh 450 triệu vô hiệu chỉ vì hạn mức mới là 300 triệu. Cũng không mặc định lệnh chắc chắn được thực thi. Cần áp dụng quy chế hiệu lực quyết định và ghi lại kết quả rà soát.

## 22. Thay đổi dữ liệu khách hàng và dữ liệu giao dịch

### 22.1. Thông tin định danh khách hàng

Sửa tên, giấy tờ, địa chỉ hoặc người đại diện có thể ảnh hưởng xác thực, chữ ký, quyền giao dịch và sàng lọc tuân thủ. Lịch sử phải giữ dữ liệu trước/sau, hồ sơ chứng minh, người cập nhật và thời điểm hiệu lực.

### 22.2. Người đại diện và người được ủy quyền

Thay đổi người đại diện doanh nghiệp cần lưu quyết định/hồ sơ pháp lý, phạm vi quyền, thời điểm hiệu lực và giao dịch đang chờ. Không áp dụng quyền của người mới hồi tố cho giao dịch người cũ đã ký nếu không có căn cứ.

### 22.3. Tài khoản thụ hưởng

Thêm/sửa/xóa người thụ hưởng phải lưu người yêu cầu, xác thực, tài khoản trước/sau, thời điểm kích hoạt và giao dịch đã sử dụng người thụ hưởng đó. Nếu người thụ hưởng bị thay đổi sau khi lập lệnh, lệnh phải tham chiếu đúng phiên bản.

### 22.4. Số tiền, đồng tiền và phí

Thay đổi số tiền/đồng tiền/phí có thể làm thay đổi hạn mức, tỷ giá, số dư khả dụng và cấp phê duyệt. Phải chạy lại các kiểm tra liên quan và trình lại nếu chính sách yêu cầu.

### 22.5. Ngày giá trị

Thay đổi ngày giá trị có thể ảnh hưởng lãi, phí, kỳ hạn và báo cáo. Không sửa ngày giá trị sau ghi sổ mà không có bút toán/điều chỉnh và phê duyệt phù hợp.

## 23. Lịch sử thay đổi cấu hình hạn mức và quyền theo kênh

Quy tắc hạn mức có thể áp dụng khác nhau theo Mobile Banking, Internet Banking, ATM, POS, QR, API hoặc quầy. Cần lưu:

- Phiên bản chính sách.
- Loại kênh và sản phẩm.
- Đối tượng khách hàng/nhóm khách hàng.
- Hạn mức mỗi giao dịch/ngày/tháng.
- Điều kiện tăng hạn mức.
- Phương thức xác thực.
- Ngày hiệu lực và hết hạn.
- Người đề nghị/phê duyệt thay đổi cấu hình.
- Kênh đã được cập nhật và thời điểm xác nhận.

Nếu cấu hình đã đổi ở một kênh nhưng kênh khác chưa đồng bộ, phải xác định giao dịch trong khoảng chênh lệch được đánh giá theo phiên bản nào và có phát sinh vượt hạn mức hay không. Không chỉ ghi nhận ngày cấu hình được lưu; cần ghi thời điểm từng kênh thực sự áp dụng.

## 24. Giao dịch retry và hai thay đổi hợp lệ

### 24.1. Retry cùng yêu cầu thay đổi

Người quản trị gửi yêu cầu tăng hạn mức nhân viên từ 100 triệu lên 200 triệu. Hệ thống đã lưu yêu cầu nhưng phản hồi timeout; người dùng gửi lại cùng mã yêu cầu.

Đây là retry:

- Tra cứu mã yêu cầu gốc.
- Trả trạng thái đã ghi nhận.
- Không tạo hai phiên bản hạn mức giống nhau.
- Không gửi hai lệnh cập nhật quyền xuống các kênh như hai thay đổi độc lập.
- Không ghi nhận hai quyết định phê duyệt.

### 24.2. Hai thay đổi hợp lệ

Một nhân viên được tăng hạn mức phê duyệt lên 200 triệu theo quyết định A, sau đó được bổ sung phạm vi đồng tiền USD theo quyết định B. Đây là hai thay đổi riêng nếu có căn cứ và phê duyệt riêng. Lịch sử phải thể hiện thứ tự và phiên bản quyền sau từng thay đổi.

### 24.3. Hai lệnh giao dịch cùng số tiền

Audit trail phải phân biệt hai lệnh chuyển tiền độc lập với retry của cùng một lệnh. Mỗi lệnh độc lập có chỉ thị, xác thực và mã giao dịch riêng; mỗi lệnh tạo hiệu ứng số dư riêng nếu hợp lệ. Retry cùng chỉ thị không tạo thêm journal. Không dùng số tiền hoặc timestamp làm khóa duy nhất.

## 25. Thứ tự sự kiện và thay đổi đến muộn

Một quyết định có thể được phê duyệt trước nhưng thông điệp cập nhật quyền đến hệ thống giao dịch sau. Một lệnh có thể được ghi sổ trước khi callback thông báo thành công đến kênh. Cần phân biệt:

- Thời điểm phát sinh nghiệp vụ.
- Thời điểm phê duyệt.
- Thời điểm hiệu lực.
- Thời điểm hệ thống nhận.
- Thời điểm hệ thống áp dụng.
- Thời điểm ghi audit event.

Khi event đến sai thứ tự:

- Kiểm tra mã sự kiện và phiên bản.
- Xác định event đã bị thay thế hay chưa.
- Không để event cũ ghi đè giá trị mới hơn.
- Nếu thiếu event cha, giữ trạng thái chờ ghép.
- Đánh giá các giao dịch đã sử dụng quyền/hạn mức trong khoảng đồng bộ chậm.
- Lưu bằng chứng và kết quả xử lý.

Ví dụ quyết định thu hồi quyền hiệu lực 17:00 được đồng bộ tới kênh lúc 17:05. Một lệnh được duyệt lúc 17:02 cần được rà soát theo quy chế và thời điểm hiệu lực, không xóa sự kiện phê duyệt hoặc giả lập hệ thống đã chặn từ 17:00.

## 26. Tác động đến số dư, hạn mức và bút toán

### 26.1. Thay đổi quyền

Thay đổi quyền nhân viên thường không tự tạo bút toán tài chính. Tuy nhiên, nó quyết định giao dịch nào được lập/duyệt/thực thi. Nếu phát hiện giao dịch được phê duyệt bằng quyền không hợp lệ, cần rà soát trạng thái thực thi và xử lý theo quy chế; không tự đảo tiền chỉ dựa vào lỗi quyền.

### 26.2. Thay đổi hạn mức

Tăng/giảm hạn mức không nhất thiết làm thay đổi số dư tiền gửi hoặc dư nợ. Với hạn mức tín dụng, thay đổi có thể làm thay đổi phần còn khả dụng và nghĩa vụ cam kết; dư nợ chỉ thay đổi khi giải ngân/thu nợ được ghi sổ.

### 26.3. Sửa lệnh trước posting

Nếu lệnh chưa ghi sổ, sửa dữ liệu không tạo bút toán tài chính, nhưng có thể thay đổi hold hoặc reservation. Cần giải phóng/điều chỉnh hold cũ và tạo hold mới theo đúng số tiền, tránh giữ hai lần.

### 26.4. Sửa sai sau posting

Điều chỉnh sau ghi sổ phải có journal reversal/adjustment. Ví dụ hoàn lại phí sai:

~~~text
Nợ  Thu nhập phí dịch vụ
Có  Tiền gửi khách hàng
~~~

Bút toán mới làm thay đổi số dư khách và doanh thu phí. Journal gốc vẫn tồn tại để kiểm toán.

### 26.5. Hạn mức và giao dịch đồng thời

Nếu hạn mức giảm trong khi giao dịch đang chờ, phải xác định giao dịch đã sử dụng/giữ hạn mức hay chưa. Trước khi thực thi, kiểm tra mức còn khả dụng mới nhất theo quy tắc chuyển tiếp. Không để nhiều lệnh cùng sử dụng một hạn mức cũ vượt tổng giá trị cho phép.

## 27. Đối soát lịch sử cuối ngày

### 27.1. Đối soát quyền

- Danh sách quyền hiện tại theo nhân viên/đơn vị.
- Các sự kiện cấp, sửa, đình chỉ, khôi phục và thu hồi.
- Quyết định nhân sự/ủy quyền.
- Thời điểm hiệu lực và thời điểm áp dụng trên từng hệ thống.
- Các giao dịch được duyệt trong khoảng thay đổi.
- Quyền hết hạn nhưng vẫn được sử dụng.

### 27.2. Đối soát hạn mức

- Giá trị được duyệt và phiên bản hiện tại.
- Mức đã sử dụng, cam kết và còn khả dụng.
- Các thay đổi tăng/giảm/gia hạn/tạm dừng.
- Giao dịch đang giữ hạn mức.
- Giao dịch vượt mức hoặc sử dụng phiên bản cũ.
- Ngày hiệu lực và kênh đã đồng bộ.

### 27.3. Đối soát dữ liệu giao dịch

- Phiên bản chỉ thị được khách xác nhận.
- Phiên bản được checker kiểm tra.
- Phiên bản được approver phê duyệt.
- Phiên bản được thực thi.
- Journal và clearing reference.
- Các lần sửa, trả lại, từ chối, hủy, reversal và adjustment.
- Thông báo khách hàng.

### 27.4. Đối soát audit event với số dư

Mỗi điều chỉnh có tác động tiền phải liên kết được journal và số dư trước/sau. Thay đổi quyền/hạn mức không có bút toán nếu chỉ là thay đổi cấu hình, nhưng phải đối chiếu các giao dịch đã sử dụng quyền/hạn mức đó.

### 27.5. Ngoại lệ cần đưa vào hàng đợi

- Người dùng thực hiện giao dịch sau khi quyền hết hiệu lực.
- Quyền đã thu hồi nhưng một kênh vẫn cho phép thao tác.
- Hạn mức giảm nhưng giao dịch mới vẫn sử dụng mức cũ.
- Giao dịch được duyệt trên phiên bản khác với phiên bản thực thi.
- Số tiền/người nhận/ngày giá trị thay đổi sau duyệt mà không tái phê duyệt.
- Journal đã sửa trực tiếp hoặc thiếu bút toán điều chỉnh.
- Một yêu cầu thay đổi được áp dụng hai lần.
- Hai thay đổi hợp lệ bị gộp thành một.
- Reversal/adjustment không có tham chiếu gốc.
- Giao dịch bị ảnh hưởng trong thời gian đồng bộ chậm chưa được rà soát.

Mỗi ngoại lệ cần mã đối tượng, mã giao dịch, người thực hiện, phiên bản trước/sau, căn cứ, số tiền, bút toán, thời điểm hiệu lực và người phụ trách. Không sửa lịch sử để làm sạch ngoại lệ.

## 28. Tải cao, độ trễ và tính đúng của số dư

Trong các đợt thay đổi hàng loạt nhân sự, điều chỉnh hạn mức, cuối tháng hoặc giờ cao điểm giao dịch, nhiều cập nhật có thể cùng tác động đến một nhân viên, một hạn mức hoặc một tài khoản.

### 28.1. Độ trễ áp dụng quyền

Đo thời gian từ phê duyệt đến khi mọi hệ thống/kênh áp dụng quyền mới. Theo dõi p50, p95, p99, số lượng quyền chờ đồng bộ, quyền hết hạn chưa thu hồi và giao dịch phát sinh trong cửa sổ chênh lệch. SLA phải do ngân hàng xác định theo mức rủi ro; không dùng một thời gian chung cho mọi quyền.

### 28.2. Độ trễ cập nhật hạn mức

Theo dõi thời gian từ phê duyệt tăng/giảm đến khi hạn mức được áp dụng ở core, kênh số, thẻ, payment hub và hệ thống tín dụng. Giao dịch trong thời gian chuyển tiếp phải theo quy tắc hiệu lực được công bố.

### 28.3. Nhiều lệnh cùng sử dụng hạn mức

Nếu hạn mức còn 100 triệu và hai lệnh độc lập 70 triệu cùng đến:

- Không để cả hai cùng đọc 100 triệu rồi cùng được chấp nhận.
- Một lệnh được ghi nhận/giữ hạn mức trước; lệnh còn lại phải kiểm tra số dư hạn mức còn lại.
- Nếu có phê duyệt bổ sung, lưu quyết định và phiên bản hạn mức mới.
- Retry cùng chỉ thị không giữ hạn mức lần hai.

### 28.4. Nhiều thay đổi cùng một đối tượng

Nếu cùng lúc có yêu cầu tăng hạn mức và thu hồi quyền:

- Xác định thứ tự hiệu lực và phụ thuộc.
- Không áp dụng phần tăng hạn mức nếu người có thẩm quyền phê duyệt không còn quyền theo thời điểm hiệu lực.
- Lưu từng sự kiện và kết quả giải quyết xung đột.
- Rà soát giao dịch đã được xử lý trong khoảng chuyển tiếp.

### 28.5. Tính đúng của số dư

Thay đổi quyền không tự thay số dư. Thay đổi hạn mức có thể thay phần khả dụng nhưng không tự ghi Nợ/Có. Thay đổi dữ liệu giao dịch trước posting có thể ảnh hưởng hold; sau posting phải dùng bút toán điều chỉnh. Trong mọi trường hợp, số dư sổ cái phải khớp journal và số dư khả dụng phải tính đúng hold, phong tỏa và hạn mức theo sản phẩm.

### 28.6. Giao dịch chưa rõ kết quả

Nếu thay đổi quyền/hạn mức bị timeout:

- Tra cứu mã yêu cầu và audit event gốc.
- Kiểm tra quyết định đã được phê duyệt chưa.
- Kiểm tra hệ thống nào đã áp dụng.
- Không gửi lại bằng mã mới nếu chưa xác định lần đầu.
- Ghi nhận trạng thái chưa đồng bộ và giao người phụ trách.

Nếu giao dịch bị timeout sau khi sửa/duyệt, tra cứu transaction ID, phiên bản, journal và clearing trước khi retry. Không tạo giao dịch mới để thử lại một chỉ thị chưa rõ kết quả.

## 29. Bảo mật và quyền truy cập audit trail

Audit trail có thể chứa thông tin nhân viên, khách hàng, tài khoản, quyết định tín dụng và dữ liệu giao dịch. Cần:

- Chỉ cấp quyền xem theo nhiệm vụ.
- Tách quyền xem với quyền sửa/cấu hình.
- Ghi nhận người truy cập và mục đích tra cứu theo chính sách.
- Che/mask dữ liệu nhạy cảm khi hiển thị không cần đầy đủ.
- Giữ bằng chứng và thời hạn lưu theo quy định.
- Bảo vệ tính toàn vẹn của lịch sử.
- Có quy trình trích xuất hồ sơ cho kiểm toán/tra soát.
- Không cho phép người bị kiểm tra tự xóa hoặc sửa dấu vết liên quan.

Người có quyền xem audit trail không mặc nhiên có quyền thay đổi quyền nhân viên, hạn mức hoặc giao dịch.

## 30. Mẫu bảng lịch sử thay đổi

| Trường | Nội dung |
|---|---|
| Audit Event ID | Mã sự kiện audit |
| Object Type | Permission, Limit, Transaction, Customer Data |
| Object ID | Mã đối tượng |
| Request ID | Mã yêu cầu thay đổi |
| Action | Grant, Change, Revoke, Suspend, Correct... |
| Before Value | Giá trị trước |
| After Value | Giá trị sau |
| Version Before/After | Phiên bản trước/sau |
| Maker | Người đề nghị |
| Checker | Người kiểm tra |
| Approver | Người quyết định |
| Executor | Người/quy trình áp dụng |
| Authority Rule | Căn cứ thẩm quyền |
| Evidence Reference | Mã quyết định/chứng từ |
| Requested At | Thời điểm đề nghị |
| Approved At | Thời điểm phê duyệt |
| Effective At | Thời điểm hiệu lực |
| Applied At | Thời điểm hệ thống áp dụng |
| Recorded At | Thời điểm ghi audit |
| Affected Transactions | Giao dịch bị ảnh hưởng |
| Journal/Adjustment ID | Mã bút toán điều chỉnh |
| Result/Reason | Kết quả/lý do |
| Case Owner | Người phụ trách ngoại lệ |

Với thay đổi dữ liệu giao dịch, cần thêm tài khoản nguồn/đích, người thụ hưởng, số tiền, đồng tiền, phí, tỷ giá, ngày giá trị và transaction version. Với hạn mức, cần thêm mức được duyệt, đã dùng, cam kết và còn khả dụng.

## 31. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra lịch sử quyền, hạn mức và dữ liệu giao dịch. Ngưỡng, thời hạn và phạm vi cụ thể phải theo chính sách của ngân hàng.

### 31.1. Audit event và bằng chứng

1. **Mã sự kiện:** Mỗi thay đổi có Audit Event ID duy nhất.
2. **Đối tượng:** Xác định đúng loại và mã đối tượng bị thay đổi.
3. **Before/After:** Lưu giá trị trước và sau cho trường trọng yếu.
4. **Người thực hiện:** Ghi đúng người/đơn vị/kênh thực hiện.
5. **Phê duyệt:** Liên kết checker, approver và căn cứ thẩm quyền.
6. **Thời gian:** Lưu requested, approved, effective, applied và recorded time.
7. **Bằng chứng:** Có quyết định/hồ sơ/yêu cầu gốc.
8. **Không xóa:** Không cho sửa/xóa lịch sử đã có hiệu lực trái quy định.

### 31.2. Quyền và ủy quyền

9. **Cấp quyền:** Phạm vi hành động, sản phẩm, đơn vị và thời hạn được ghi rõ.
10. **Sửa quyền:** Lưu cả quyền được thêm và quyền bị bỏ.
11. **Thu hồi:** Có lý do, thời điểm hiệu lực và người phê duyệt.
12. **Đình chỉ/khôi phục:** Phân biệt tạm đình chỉ với thu hồi vĩnh viễn.
13. **Ủy quyền:** Lưu người ủy quyền, người nhận, phạm vi và thời hạn.
14. **Hết hạn:** Quyền hết hạn không được dùng cho giao dịch mới.
15. **Chuyển đơn vị:** Quyền cũ được xử lý và quyền mới được cấp theo quyết định riêng.
16. **Giao dịch chờ:** Giao dịch đang chờ được rà soát khi quyền thay đổi.

### 31.3. Hạn mức

17. **Loại hạn mức:** Phân biệt hạn mức khách, nhân viên, tín dụng, thẻ và kênh.
18. **Vòng đời:** Lưu cấp mới, tăng/giảm, gia hạn, tạm dừng, khôi phục và thu hồi.
19. **Mức sử dụng:** Tách được hạn mức được duyệt, đã dùng, cam kết và còn lại.
20. **Hiệu lực:** Giao dịch dùng đúng phiên bản hạn mức tại thời điểm áp dụng.
21. **Thay đổi đang chờ:** Có quy tắc cho giao dịch đã giữ hạn mức trước khi mức mới có hiệu lực.
22. **Đồng thời:** Không để nhiều lệnh cùng dùng một hạn mức cũ vượt tổng mức.
23. **Đồng bộ:** Ghi thời điểm từng kênh/hệ thống áp dụng hạn mức mới.
24. **Hồi tố:** Thay đổi hồi tố có căn cứ, người duyệt và danh sách giao dịch ảnh hưởng.

### 31.4. Dữ liệu giao dịch và điều chỉnh

25. **Phiên bản:** Lưu phiên bản chỉ thị trước/sau mỗi thay đổi trọng yếu.
26. **Đúng phiên bản duyệt:** Phiên bản thực thi phải trùng phiên bản được duyệt.
27. **Người thụ hưởng:** Thay đổi người nhận sau duyệt phải kiểm tra và duyệt lại khi cần.
28. **Số tiền/đồng tiền:** Thay đổi làm chạy lại kiểm tra số dư, hạn mức, phí và thẩm quyền.
29. **Trước posting:** Sửa dữ liệu không tạo bút toán giao dịch chính ngoài hold/reservation hợp lệ.
30. **Sau posting:** Không sửa trực tiếp journal; dùng reversal/adjustment có tham chiếu.
31. **Sau settlement:** Có quy trình recall/return/thu hồi phù hợp.
32. **Số dư:** Mọi bút toán điều chỉnh làm thay đổi số dư đúng một lần và có đối ứng.

### 31.5. Retry, tải cao và đối soát

33. **Retry yêu cầu thay đổi:** Gửi lại cùng mã không tạo hai phiên bản/quyết định.
34. **Hai thay đổi riêng:** Hai quyết định hợp lệ được lưu thành hai sự kiện riêng.
35. **Hai lệnh giao dịch:** Retry không tạo journal thứ hai; hai chỉ thị độc lập tạo hai hiệu ứng nếu hợp lệ.
36. **Sự kiện đến muộn:** Event cũ không ghi đè trạng thái/phiên bản mới.
37. **Độ trễ:** Có p50, p95, p99 cho cấp quyền, áp dụng hạn mức và cập nhật giao dịch.
38. **Unknown Outcome:** Có tra cứu mã gốc, trạng thái hệ thống, người phụ trách và thời hạn.
39. **Đối soát:** Quyền/hạn mức/dữ liệu được đối chiếu với giao dịch và bút toán đã sử dụng chúng.
40. **Truy vết:** Tái dựng được ai làm gì, trên phiên bản nào, theo căn cứ nào và tác động tài chính ra sao.

## 32. Nguyên tắc vận hành xuyên suốt

Lịch sử quyền cho biết ai được phép thực hiện hành động nào tại một thời điểm; lịch sử hạn mức cho biết mức được duyệt, mức đã sử dụng và phần còn khả dụng; lịch sử giao dịch cho biết chỉ thị và dữ liệu nào đã được lập, sửa, duyệt và thực thi. Mỗi thay đổi phải có mã sự kiện, giá trị trước/sau, người thực hiện, người phê duyệt, căn cứ và thời điểm yêu cầu/phê duyệt/hiệu lực/áp dụng.

Trước khi ghi sổ, giao dịch có thể được sửa theo quyền nhưng phải tạo phiên bản mới, chạy lại kiểm tra và trình duyệt lại khi thay đổi trọng yếu. Sau khi ghi sổ, không sửa trực tiếp journal; phải dùng reversal/adjustment có tham chiếu. Thay đổi quyền hoặc hạn mức không tự tạo bút toán tiền gửi hay dư nợ, nhưng có thể quyết định giao dịch nào được phép tiếp tục. Mọi giao dịch đang chờ trong thời gian quyền/hạn mức thay đổi phải được đánh giá theo thời điểm hiệu lực và quy tắc chuyển tiếp.

Retry cùng một yêu cầu thay đổi chỉ trả trạng thái gốc và không tạo phiên bản hoặc quyết định trùng. Hai thay đổi được phê duyệt độc lập phải có hai sự kiện riêng. Hai lệnh giao dịch độc lập có xác thực riêng vẫn có thể cùng trừ tiền nếu đủ số dư/hạn mức; retry cùng chỉ thị không tạo hiệu ứng tài chính lần hai. Trong tải cao, cần kiểm soát đồng bộ quyền/hạn mức trên các kênh, đo p50/p95/p99, giữ trạng thái Unknown Outcome khi chưa rõ và đối soát audit event với sổ phụ, GL, clearing, hold và journal điều chỉnh cuối ngày.
