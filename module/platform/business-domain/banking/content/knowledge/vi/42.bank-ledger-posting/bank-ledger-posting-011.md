# Đảo bút toán, ghi bút toán thay thế và giữ liên kết giao dịch gốc

Trong ngân hàng, khi một giao dịch đã được ghi sổ sai, ngân hàng phải sửa sai bằng bút toán có thể kiểm tra và truy vết. Cách xử lý thường gồm đảo bút toán đã ghi nhận, sau đó ghi bút toán thay thế đúng nếu giao dịch nghiệp vụ vẫn hợp lệ. Bút toán mới phải liên kết với giao dịch và bút toán gốc để người kiểm tra xác định được sai lệch bắt đầu từ đâu, ai phê duyệt, số tiền nào đã bị tác động và kết quả cuối cùng ra sao.

Đảo bút toán không đồng nghĩa xóa giao dịch khỏi lịch sử. Một bút toán đã ghi sổ là bằng chứng kế toán của một sự kiện đã xảy ra; khi cần sửa, ngân hàng tạo bút toán đối ứng hoặc điều chỉnh theo chính sách kế toán. Dữ liệu gốc, bút toán đảo và bút toán thay thế phải cùng tồn tại trong dấu vết kiểm toán.

Phải phân biệt ba trường hợp:

1. **Lệnh chưa ghi sổ:** có thể hủy hoặc từ chối theo trạng thái; chưa có bút toán để đảo.
2. **Đã ghi sổ nhưng chưa quyết toán:** có thể đảo bút toán nếu nghiệp vụ được hủy hợp lệ và chưa phát sinh nghĩa vụ thanh toán không thể thu hồi.
3. **Đã quyết toán ra ngoài ngân hàng:** không thể giả định tiền đã quay về chỉ bằng cách đảo bút toán nội bộ. Phải xử lý trả lại/thu hồi, khoản phải thu hoặc điều chỉnh theo dòng tiền thực tế và căn cứ pháp lý.

Bài này tập trung vào nghiệp vụ đảo bút toán, ghi bút toán thay thế, bảo toàn liên kết giao dịch gốc, tác động đến số dư và đối soát sổ cái. Ví dụ tài khoản dưới đây chỉ minh họa nguyên tắc Nợ/Có; tên tài khoản, tài khoản trung gian và thời điểm hạch toán thực tế phải theo hệ thống tài khoản, chế độ kế toán và chính sách của ngân hàng.

## 1. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa nghiệp vụ |
|---|---|
| Giao dịch gốc/Original transaction | Chỉ thị hoặc sự kiện nghiệp vụ ban đầu của khách hàng, ví dụ lệnh chuyển tiền T-001. |
| Bút toán gốc/Original posting | Dòng Nợ/Có đã ghi sổ để phản ánh giao dịch gốc. Một giao dịch có thể sinh nhiều bút toán ở các bước khác nhau. |
| Đảo bút toán/Reversal | Bút toán mới có tác động ngược lại bút toán đã ghi sổ, dùng để triệt tiêu toàn bộ hoặc một phần ảnh hưởng kế toán của bút toán gốc theo quy tắc. |
| Bút toán thay thế/Replacement posting | Bút toán mới ghi nhận nội dung đúng sau khi bút toán sai đã được đảo hoặc điều chỉnh. |
| Bút toán điều chỉnh/Adjustment | Bút toán bổ sung hoặc điều chỉnh một phần sai lệch khi chính sách kế toán cho phép; phải liên kết với bút toán gốc. |
| Hủy lệnh/Cancellation | Dừng lệnh trước khi ghi sổ hoặc trước khi lệnh được gửi đi, tùy trạng thái và quy tắc sản phẩm. |
| Giao dịch trả lại/Return | Dòng tiền quay về từ ngân hàng nhận hoặc tuyến thanh toán sau khi giao dịch đã được gửi/ghi sổ. |
| Thu hồi/Recall | Yêu cầu ngân hàng nhận hoặc người thụ hưởng hoàn trả tiền; gửi yêu cầu thu hồi không bảo đảm tiền sẽ quay về. |
| Chargeback/Tranh chấp thanh toán | Quy trình xử lý tranh chấp theo quy tắc của sản phẩm/tuyến thanh toán, có hồ sơ và trạng thái riêng. |
| Ngày ghi sổ/Posting date | Ngày bút toán được ghi vào sổ kế toán. |
| Ngày giá trị/Value date | Ngày hiệu lực tài chính dùng để tính lãi hoặc xác định giá trị giao dịch theo quy tắc áp dụng. |
| Tài khoản chờ/Suspense account | Tài khoản trung gian dùng để ghi nhận khoản chưa xác định hoặc chờ phân loại; phải có chủ sở hữu và thời hạn xử lý. |

Không dùng từ “đảo giao dịch” một cách chung chung nếu chưa xác định đang đảo trạng thái lệnh, bút toán kế toán, giao dịch thanh toán hay khoản ghi Nợ tài khoản khách hàng. Mỗi lớp có trạng thái và bằng chứng riêng.

## 2. Quan hệ giữa giao dịch, sổ phụ và sổ cái

Một giao dịch ngân hàng có thể đi qua nhiều lớp dữ liệu:

- **Lệnh nghiệp vụ:** nội dung khách hàng yêu cầu, người lập, người duyệt, người nhận, số tiền và mục đích.
- **Sổ chi tiết/subledger:** số dư chi tiết tài khoản tiền gửi, khoản vay, phí, ký quỹ hoặc tài khoản khách hàng.
- **Nhật ký bút toán/journal:** các dòng Nợ/Có sinh ra từ sự kiện nghiệp vụ.
- **Sổ cái/General Ledger (GL):** số dư các tài khoản kế toán tổng hợp và chi tiết theo cấu trúc GL.
- **Sổ phụ thanh toán/statement:** dữ liệu từ hệ thống thanh toán, ngân hàng đại lý, tài khoản thanh toán liên ngân hàng hoặc đối tác.

Giao dịch gốc có thể tạo một bút toán ghi Nợ tài khoản khách hàng và một bút toán thanh toán clearing ở bước gửi đi; sau đó tạo bút toán quyết toán khi tiền thực sự rời tài khoản thanh toán của ngân hàng. Đảo một bút toán không có nghĩa mọi lớp dữ liệu tự động được đảo cùng lúc. Phải xác định chính xác sự kiện nào sai và dòng tiền đã đi đến đâu.

Ví dụ chuyển tiền đi 80.000.000 đồng:

1. Khi ghi nhận nghĩa vụ chuyển tiền, ngân hàng giảm tiền gửi của khách hàng và ghi Có tài khoản thanh toán chờ đi.
2. Khi quyết toán, ngân hàng tất toán khoản phải trả clearing và giảm tài sản thanh toán tại NHNN/ngân hàng đại lý.
3. Nếu tiền bị trả lại, ngân hàng ghi nhận tiền quay về và hoàn lại cho khách hàng theo trạng thái, ngày giá trị và quy tắc của tuyến thanh toán.

Nếu chỉ đảo bút toán ở bước 1 sau khi bước 2 đã quyết toán, sổ cái có thể thể hiện khách hàng được hoàn tiền trong khi tài sản thanh toán không quay về. Đây là sai lệch nghiêm trọng. Việc sửa phải phản ánh dòng tiền thực tế.

## 3. Nguyên tắc kế toán khi đảo và thay thế

Các nguyên tắc kiểm soát:

- Không xóa hoặc ghi đè bút toán đã ghi sổ.
- Bút toán đảo phải tham chiếu bút toán gốc và chỉ rõ phạm vi đảo.
- Bút toán thay thế phải tham chiếu bút toán gốc và bút toán đảo liên quan.
- Tổng Nợ và tổng Có của từng bút toán phải cân bằng theo đồng tiền và quy tắc hạch toán.
- Không thay đổi số tiền, đồng tiền, tài khoản hoặc ngày giá trị của giao dịch gốc mà không có sự kiện điều chỉnh được phê duyệt.
- Phân biệt ngày ghi sổ với ngày giá trị; không sửa dấu thời gian gốc để làm cho giao dịch có vẻ được ghi nhận đúng hạn.
- Đảo đúng các chiều tài khoản và chiều Nợ/Có của bút toán bị sai.
- Không đảo các dòng bút toán hợp lệ không liên quan chỉ vì cùng nằm trong một batch.
- Giữ nguyên dữ liệu người lập, người duyệt, lý do, chứng từ và phiên bản quy tắc.
- Sau đảo/thay thế, đối chiếu lại số dư tài khoản khách hàng, GL, clearing và sổ phụ liên quan.

Đảo toàn bộ thường tạo các dòng có số tiền và chiều Nợ/Có ngược với bút toán gốc. Với bút toán nhiều dòng, phải đảo đúng các dòng và chiều hạch toán tương ứng; không chỉ đảo một tổng tiền mà bỏ mất tài khoản hoặc chiều phân tích ban đầu. Đảo một phần chỉ thực hiện khi chính sách và nghiệp vụ cho phép xác định rõ phần sai; phải bảo đảm phần còn lại vẫn đúng và không làm mất cân bằng các tài khoản liên quan.

## 4. Khi nào được đảo bút toán

Các lý do thường gặp:

- Ghi Nợ/Ghi Có nhầm tài khoản khách hàng.
- Nhập sai số tiền hoặc đồng tiền.
- Hạch toán nhầm sản phẩm, tài khoản GL hoặc tài khoản trung gian.
- Ghi nhận một giao dịch hai lần do xử lý trùng.
- Ghi nhận sai ngày giá trị hoặc sai kỳ kế toán và cần điều chỉnh theo chính sách.
- Giao dịch bị hủy hợp lệ sau khi đã ghi sổ nhưng trước khi quyết toán.
- Giao dịch bị trả lại và có căn cứ ghi nhận hoàn tiền.
- Hạch toán phí, lãi, thuế hoặc khoản phải thu sai.
- Bút toán phát sinh do file/batch bị xử lý sai phiên bản.

Không đảo chỉ vì khách hàng đổi ý sau khi giao dịch đã quyết toán, hoặc vì đã gửi yêu cầu thu hồi. Phải kiểm tra quyền hủy, trạng thái thanh toán, khả năng hoàn tiền và căn cứ pháp lý/hợp đồng trước khi tạo bút toán.

## 5. Phân biệt hủy lệnh, đảo bút toán và giao dịch trả lại

| Tình trạng thực tế | Xử lý phù hợp | Có bút toán đảo không? |
|---|---|---|
| Lệnh nháp chưa duyệt | Hủy bản nháp theo quyền người dùng. | Không, vì chưa ghi sổ. |
| Lệnh đã duyệt nhưng chưa ghi sổ | Hủy/thu hồi phê duyệt theo quy tắc. | Không, nếu chưa có bút toán. |
| Đã ghi sổ, chưa gửi ra tuyến và được phép hủy | Tạo bút toán đảo liên kết bút toán gốc, sau đó cập nhật trạng thái lệnh. | Có. |
| Đã gửi đi, chưa rõ kết quả | Tra soát trạng thái gốc; giữ tiền/clearing theo quy tắc. | Chưa đảo chỉ dựa trên timeout. |
| Đã quyết toán và ngân hàng nhận trả lại tiền | Ghi nhận tiền về, sau đó hoàn lại khách hàng theo trạng thái và ngày giá trị. | Có bút toán hoàn trả/điều chỉnh phù hợp với dòng tiền thực tế. |
| Đã quyết toán nhưng mới gửi yêu cầu recall | Theo dõi khoản đang tra soát; chưa ghi nhận tiền đã về. | Không đảo để giả định thu hồi thành công. |
| Sai tài khoản GL nhưng giao dịch khách hàng và thanh toán vẫn đúng | Điều chỉnh hạch toán giữa các tài khoản GL, không tự đảo giao dịch khách hàng. | Có thể có bút toán điều chỉnh riêng. |

## 6. Cấu trúc bút toán đảo

Một bút toán đảo tối thiểu phải có:

- Mã bút toán đảo duy nhất.
- Mã giao dịch nghiệp vụ gốc.
- Mã bút toán gốc và các dòng cần đảo.
- Loại đảo: toàn bộ, một phần hoặc điều chỉnh.
- Tài khoản Nợ/Có đảo ngược.
- Các chiều hạch toán gốc cần giữ tương ứng: pháp nhân, chi nhánh, sản phẩm, đồng tiền, mã khách hàng, trung tâm chi phí hoặc chiều báo cáo nếu có.
- Số tiền và đồng tiền.
- Ngày ghi sổ, ngày giá trị và kỳ kế toán.
- Lý do/mã nguyên nhân.
- Người tạo, người kiểm tra, người phê duyệt.
- Chứng từ và bằng chứng liên quan.
- Trạng thái xử lý và kết quả đối soát.

Ví dụ bút toán gốc:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán của khách hàng | 80.000.000 |  |
| Thanh toán chuyển tiền/clearing phải trả |  | 80.000.000 |

Bút toán đảo toàn bộ:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Thanh toán chuyển tiền/clearing phải trả | 80.000.000 |  |
| Tiền gửi thanh toán của khách hàng |  | 80.000.000 |

Hai bút toán triệt tiêu tác động kế toán của nhau đối với giao dịch chưa quyết toán. Tuy nhiên, nếu clearing đã được tất toán ra ngoài ngân hàng, không được dùng bút toán đảo này một cách độc lập để hoàn lại tiền cho khách hàng; phải phản ánh khoản tiền thực tế đã quay về.

## 7. Bút toán thay thế và liên kết với bút toán gốc

Sau khi đảo bút toán sai, nếu giao dịch nghiệp vụ vẫn hợp lệ, ngân hàng ghi bút toán thay thế với dữ liệu đã được xác minh và phê duyệt.

Bút toán thay thế phải:

- Có mã bút toán mới.
- Giữ mã giao dịch nghiệp vụ gốc hoặc tham chiếu lệnh thay thế theo quy tắc.
- Tham chiếu mã bút toán sai và mã bút toán đảo.
- Ghi rõ trường nào được sửa: tài khoản, số tiền, đồng tiền, ngày giá trị, loại phí hoặc tài khoản GL.
- Lưu chứng từ chứng minh dữ liệu đúng.
- Có phê duyệt phù hợp với mức độ và giá trị điều chỉnh.
- Không tái sử dụng mã bút toán gốc.

Ví dụ ngân hàng ghi Nợ nhầm 90.000.000 đồng thay vì 80.000.000 đồng, giao dịch chưa được quyết toán ra ngoài và được phép hủy/ghi lại. Ngân hàng đảo toàn bộ bút toán 90 triệu, sau đó ghi bút toán thay thế 80 triệu:

| Bước | Tài khoản kế toán minh họa | Nợ | Có |
|---|---|---:|---:|
| Gốc sai | Tiền gửi thanh toán khách hàng | 90.000.000 |  |
| Gốc sai | Clearing phải trả |  | 90.000.000 |
| Đảo | Clearing phải trả | 90.000.000 |  |
| Đảo | Tiền gửi thanh toán khách hàng |  | 90.000.000 |
| Thay thế | Tiền gửi thanh toán khách hàng | 80.000.000 |  |
| Thay thế | Clearing phải trả |  | 80.000.000 |

Tác động ròng của ba bước là ghi Nợ khách hàng 80 triệu và ghi Có clearing 80 triệu. Số tiền 10 triệu chênh lệch được hoàn lại qua bút toán đảo; không chỉnh sửa trực tiếp dòng gốc từ 90 thành 80.

## 8. Khi nào dùng bút toán điều chỉnh thay vì đảo toàn bộ

Có thể dùng bút toán điều chỉnh khi sai lệch chỉ ảnh hưởng một phần và chính sách kế toán cho phép ghi nhận điều chỉnh mà không cần đảo toàn bộ bút toán. Ví dụ:

- Phí bị tính thừa 10.000 đồng nhưng giao dịch gốc và tiền chuyển đi đúng.
- Một cấu phần lãi/phí cần điều chỉnh riêng.
- Sai phân loại giữa hai tài khoản GL nhưng số dư tài khoản khách hàng và dòng tiền thanh toán đúng.
- Chênh lệch tỷ giá hoặc khoản làm tròn cần ghi nhận theo quy tắc kế toán.

Trước khi chọn adjustment, phải xác định:

- Phần nào của bút toán gốc là đúng và phải giữ.
- Phần nào sai và số tiền cần điều chỉnh.
- Điều chỉnh có làm thay đổi số dư khách hàng hay chỉ tái phân loại GL.
- Có cần sửa ngày giá trị, lãi, phí hoặc báo cáo không.
- Có thể truy xuất được số dư trước và sau điều chỉnh hay không.

Không dùng adjustment để che giấu lỗi gốc hoặc tạo bút toán không có liên kết. Nếu sai lệch ảnh hưởng toàn bộ giao dịch, đảo toàn bộ rồi ghi thay thế thường dễ kiểm soát hơn; lựa chọn cuối cùng phải theo chính sách kế toán và loại nghiệp vụ.

Ví dụ một khoản phí tổng 30.000 đồng được ghi thành hai cấu phần: phí dịch vụ hợp lệ 20.000 đồng và phí xử lý sai 10.000 đồng. Nếu chính sách cho phép điều chỉnh riêng cấu phần sai, ngân hàng chỉ hoàn 10.000 đồng và giữ 20.000 đồng hợp lệ. Bút toán điều chỉnh phải liên kết với dòng phí gốc, ghi rõ cấu phần bị sai và không đảo khoản chuyển tiền chính. Nếu không thể xác định riêng cấu phần sai hoặc bút toán tổng hợp không cho phép điều chỉnh an toàn, dùng quy trình đảo/thay thế phù hợp thay vì tạo một khoản hoàn không có căn cứ.

## 9. Liên kết giao dịch gốc, bút toán đảo và bút toán thay thế

Liên kết phải tồn tại ở cả cấp giao dịch và cấp dòng bút toán. Mô hình tham chiếu tối thiểu:

| Đối tượng | Trường liên kết |
|---|---|
| Giao dịch nghiệp vụ | transaction_id, customer_instruction_id, product_reference. |
| Bút toán gốc | posting_id, transaction_id, journal_batch_id. |
| Dòng bút toán gốc | journal_line_id, posting_id, account_id, debit_credit, amount, currency. |
| Bút toán đảo | reversal_posting_id, original_posting_id, original_transaction_id, reversal_reason. |
| Dòng đảo | reversal_line_id, original_journal_line_id, reversal_posting_id, reversed_amount. |
| Bút toán thay thế | replacement_posting_id, original_transaction_id, reversed_posting_id, replacement_reason. |
| Phê duyệt | approval_id, maker_id, checker_id, approver_id, decision_time. |
| Chứng từ | evidence_id, document_type, source, received_time, integrity_reference. |
| Đối soát | reconciliation_id, statement_reference, clearing_reference, result, exception_id. |

Quan hệ phải cho phép truy vấn hai chiều: từ giao dịch gốc xem được mọi bút toán đảo/thay thế; từ bút toán thay thế truy ngược được giao dịch gốc và lý do sửa. Nếu một giao dịch có nhiều lần điều chỉnh, phải lưu thứ tự và quan hệ giữa các phiên bản, không chỉ ghi một trường “last_reversal_id” ghi đè lịch sử.

## 10. Mã nguyên nhân đảo và hồ sơ chứng minh

Ngân hàng nên chuẩn hóa mã nguyên nhân để phân tích xu hướng và kiểm soát thẩm quyền. Ví dụ:

| Mã nguyên nhân minh họa | Tình huống | Hồ sơ cần có |
|---|---|---|
| DUP_POSTING | Ghi sổ trùng một giao dịch. | Hai posting ID, cùng transaction ID/khóa chỉ thị và bằng chứng chỉ có một lệnh hợp lệ. |
| WRONG_AMOUNT | Ghi sai số tiền. | Chỉ thị gốc, số tiền đúng, kết quả kiểm tra và phê duyệt. |
| WRONG_ACCOUNT | Ghi sai tài khoản khách hàng/GL. | Hồ sơ tài khoản đúng, dòng bút toán sai và đối chiếu sổ phụ. |
| WRONG_CURRENCY | Ghi sai đồng tiền. | Chỉ thị, tỷ giá, chứng từ giao dịch và kết quả tính lại. |
| WRONG_VALUE_DATE | Ghi sai ngày giá trị. | Ngày hiệu lực theo hợp đồng/tuyến thanh toán và căn cứ điều chỉnh lãi. |
| CANCELLED_PRE_SETTLEMENT | Giao dịch được hủy sau ghi sổ nhưng trước quyết toán. | Yêu cầu hủy, trạng thái thanh toán và xác nhận chưa quyết toán. |
| PAYMENT_RETURNED | Tiền chuyển đi bị trả lại. | Thông điệp return, statement, ngày giá trị và số tiền thực nhận lại. |
| FEE_CORRECTION | Thu phí sai. | Biểu phí, thỏa thuận, giao dịch gốc và phép tính đúng. |
| GL_RECLASSIFICATION | Phân loại sai tài khoản GL. | Mapping tài khoản, quy tắc hạch toán và phê duyệt điều chỉnh. |

Không cho phép mã lý do chung như “khác” mà không có mô tả bổ sung. Lý do phải đủ cụ thể để người kiểm tra hiểu tại sao đảo, ai phát hiện và căn cứ nào chứng minh bút toán thay thế là đúng.

## 11. Quyền phê duyệt đảo bút toán

Đảo bút toán làm thay đổi số dư khách hàng hoặc tài khoản kế toán, vì vậy phải kiểm soát thẩm quyền độc lập với người tạo giao dịch gốc khi chính sách yêu cầu.

Ma trận phê duyệt có thể xét:

- Giá trị bút toán đảo.
- Loại tài khoản bị tác động: tiền gửi, khoản vay, phí, tài khoản GL, tài khoản thanh toán.
- Giao dịch đã quyết toán hay chưa.
- Có thay đổi số tiền, người thụ hưởng hoặc đồng tiền không.
- Có tác động đến kỳ kế toán đã khóa không.
- Có phải đảo giao dịch liên quan AML/fraud/dispute không.
- Số lần đảo/thay thế trước đó.

Ví dụ phân quyền:

| Tình huống | Người lập | Người kiểm soát/phê duyệt |
|---|---|---|
| Sửa lỗi mapping GL nhỏ, không ảnh hưởng khách hàng | Kế toán vận hành | Kiểm soát kế toán độc lập. |
| Đảo giao dịch tiền gửi đã ghi sổ nhưng chưa quyết toán | Vận hành thanh toán | Người duyệt theo hạn mức và quy trình giao dịch. |
| Hoàn tiền khách hàng sau khi đã quyết toán | Bộ phận thanh toán/tra soát | Người có thẩm quyền theo số tiền và căn cứ hoàn trả. |
| Điều chỉnh kỳ đã đóng | Kế toán trưởng/đơn vị được giao | Cấp phê duyệt theo chính sách khóa sổ. |
| Giao dịch nghi gian lận hoặc tranh chấp | Bộ phận chuyên trách | Cấp phê duyệt và pháp chế/tuân thủ theo quy định. |

Người lập bút toán đảo không được tự phê duyệt nếu quy tắc maker-checker yêu cầu độc lập. Không dùng quyền quản trị hệ thống để bỏ qua phê duyệt kế toán.

## 12. Ngày ghi sổ, ngày giá trị và kỳ kế toán

Ngày ghi sổ xác định bút toán thuộc kỳ nào; ngày giá trị xác định hiệu lực tài chính theo sản phẩm. Hai ngày có thể khác nhau và phải được quản lý riêng.

Khi đảo hoặc thay thế:

- Lưu ngày ghi sổ gốc và ngày giá trị gốc.
- Ghi ngày tạo/duyệt bút toán đảo.
- Xác định ngày giá trị của bút toán đảo theo chính sách và bản chất giao dịch.
- Nếu kỳ gốc đã khóa, không tự mở lại hoặc ghi lùi ngày nếu không có quyền và căn cứ.
- Nếu cần điều chỉnh kỳ đã khóa, dùng quy trình điều chỉnh kỳ trước hoặc kỳ hiện tại theo chế độ kế toán.
- Lưu riêng ngày hiệu lực tài chính và ngày ghi nhận kế toán để tính lại lãi/phí chính xác.

Không đổi ngày tạo bút toán để làm cho giao dịch có vẻ đã được sửa trước ngày chốt. Mọi điều chỉnh hồi tố phải có căn cứ, thẩm quyền, dấu thời gian và báo cáo tác động.

## 13. Ảnh hưởng đến số dư khách hàng

Đảo và thay thế có thể tác động đến số dư ghi sổ, số dư khả dụng, khoản giữ chỗ, lãi, phí và hạn mức. Cần xác định đúng loại số dư bị ảnh hưởng.

| Trạng thái | Số dư ghi sổ | Số dư khả dụng | Cách xử lý |
|---|---|---|---|
| Lệnh chưa ghi sổ | Không đổi. | Có thể giảm nếu đã giữ chỗ. | Hủy lệnh/giải phóng hold khi chắc chắn chưa gửi. |
| Bút toán gốc đã ghi, chưa quyết toán | Đã giảm/tăng theo bút toán gốc. | Phản ánh số dư và hold hiện tại. | Đảo bút toán gốc theo phê duyệt; giải phóng hold nếu đủ điều kiện. |
| Bút toán gốc đã ghi và đã quyết toán | Đã phản ánh giao dịch đi. | Tiền đã rời tài khoản theo trạng thái thanh toán. | Chờ return/thu hồi thực tế hoặc ghi nhận khoản phải thu có căn cứ; không tự cộng lại số dư. |
| Bút toán đảo đã ghi | Tác động ngược bút toán gốc theo phạm vi đảo. | Cập nhật theo quy tắc giữ chỗ và thanh toán. | Kiểm tra clearing/tiền thực tế và số dư sau đảo. |
| Bút toán thay thế đã ghi | Phản ánh giao dịch đúng. | Cập nhật theo lệnh mới và trạng thái thanh toán. | Đối chiếu tổng tác động ròng và các tài khoản liên quan. |
| Return đã nhận tiền | Tăng tài sản thanh toán của ngân hàng; có thể ghi Có khách hàng. | Chỉ tăng khi tiền thực nhận và đủ điều kiện ghi Có. | Ghi nhận return và hoàn khách hàng theo ngày giá trị. |

Không giải phóng khoản giữ chỗ nếu lệnh gốc vẫn đang pending/unknown. Nếu bút toán đã đảo nhưng clearing chưa được hủy hoặc tiền đã ra ngoài, phải tiếp tục theo dõi khoản phải trả/thu hồi để tránh tạo số dư khả dụng giả.

## 14. Kịch bản 1: hủy trước khi ghi sổ

Khách hàng lập lệnh chuyển tiền 50.000.000 đồng nhưng chưa duyệt. Khách hàng yêu cầu hủy.

- Lệnh ở trạng thái Draft/Awaiting approval.
- Không có bút toán Nợ/Có.
- Ngân hàng hủy lệnh theo quyền người dùng.
- Không phát sinh bút toán đảo.
- Nếu chưa có hold thì số dư không đổi; nếu đã giữ chỗ, giải phóng theo trạng thái.

Tiêu chí quan trọng: không tạo bút toán đảo giả cho một giao dịch chưa ghi sổ. Lịch sử lệnh vẫn phải lưu trạng thái hủy và người yêu cầu.

## 15. Kịch bản 2: đã ghi sổ nhưng chưa gửi thanh toán

Ngân hàng đã ghi Nợ tài khoản khách hàng 80.000.000 đồng và ghi Có clearing phải trả 80.000.000 đồng. Trước khi gửi sang tuyến thanh toán, ngân hàng xác nhận lệnh bị hủy hợp lệ.

Bút toán đảo:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Clearing phải trả | 80.000.000 |  |
| Tiền gửi thanh toán khách hàng |  | 80.000.000 |

Sau khi bút toán đảo được phê duyệt và ghi sổ:

- Số dư ghi sổ khách hàng được hoàn lại 80 triệu.
- Số dư clearing phải trả giảm về 0 cho lệnh đó.
- Hold được giải phóng nếu không còn trạng thái thanh toán chờ.
- Giao dịch gốc chuyển trạng thái Cancelled/Reversed theo quy tắc.
- Bút toán gốc và bút toán đảo vẫn được lưu để truy vết.

## 16. Kịch bản 3: đã quyết toán và tiền được trả lại

Ngân hàng đã ghi Nợ khách hàng 80.000.000 đồng, sau đó quyết toán chuyển tiền ra ngoài. Ngân hàng nhận được thông báo return và tiền 80 triệu thực sự quay về tài khoản thanh toán.

Khi nhận tiền return, bút toán minh họa:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi tại NHNN/tài khoản thanh toán liên ngân hàng | 80.000.000 |  |
| Tiền gửi thanh toán khách hàng |  | 80.000.000 |

Tùy quy trình, ngân hàng có thể ghi Có tài khoản return/suspense trước rồi mới hoàn vào tài khoản khách hàng sau khi xác định giao dịch gốc. Điều kiện cốt lõi là chỉ hoàn tiền khi có căn cứ dòng tiền đã về hoặc nghĩa vụ hoàn trả đã được xác lập theo chính sách.

Nếu mới có thông điệp “đã gửi yêu cầu thu hồi” mà chưa nhận tiền, không ghi Có khách hàng chỉ dựa trên yêu cầu recall. Phải giữ trạng thái tra soát và theo dõi tuổi tồn.

## 17. Kịch bản 4: sai số tiền trước khi quyết toán

Chỉ thị khách hàng là 80 triệu nhưng hệ thống ghi Nợ 90 triệu, ghi Có clearing 90 triệu. Lệnh chưa được quyết toán và có thể hủy/ghi lại.

Thực hiện:

1. Khóa việc gửi lệnh cũ ra tuyến.
2. Xác minh chỉ thị gốc và số tiền đúng 80 triệu.
3. Lập bút toán đảo toàn bộ 90 triệu.
4. Kiểm tra số dư tài khoản và clearing đã trở về trạng thái trước giao dịch.
5. Lập bút toán thay thế 80 triệu theo đúng chỉ thị.
6. Phê duyệt và gửi thanh toán theo trạng thái mới.
7. Lưu liên kết giữa lệnh, posting gốc, reversal và replacement.

Không chỉ ghi Có khách hàng 10 triệu rồi giữ nguyên bút toán sai 90 triệu nếu chính sách yêu cầu đảo và thay thế toàn bộ. Nếu chính sách cho phép điều chỉnh một phần, phải ghi rõ 10 triệu là phần điều chỉnh và bảo đảm sổ chi tiết/GL/clearing khớp.

## 18. Kịch bản 5: sai số tiền sau khi đã quyết toán

Nếu ngân hàng đã chuyển 90 triệu ra ngoài nhưng chỉ thị hợp lệ là 80 triệu, dòng tiền 90 triệu đã thực sự rời tài khoản thanh toán. Không thể đảo bút toán gốc 90 triệu rồi ghi thay thế 80 triệu như thể chỉ có 80 triệu được chuyển.

Ngân hàng phải:

- Xác minh lệnh gốc, người nhận, số tiền thực quyết toán và căn cứ trách nhiệm.
- Gửi yêu cầu thu hồi/hoàn trả phần sai theo quy tắc tuyến thanh toán.
- Theo dõi số tiền đã thu hồi thực tế.
- Nếu có căn cứ ghi nhận khoản phải thu, hạch toán khoản phải thu riêng theo chế độ kế toán.
- Chỉ hoàn lại số dư khách hàng khi có tiền về hoặc nghĩa vụ hoàn trả được xác lập theo căn cứ hợp lệ.
- Ghi nhận phần giao dịch đúng và phần sai bằng các bút toán riêng, liên kết cùng sự kiện gốc.

Không ghi nhận khoản phải thu hoặc ghi Nợ bổ sung khách hàng chỉ để cân sổ nếu chưa có căn cứ pháp lý, hợp đồng và chính sách kế toán.

## 19. Kịch bản 6: ghi sổ trùng do retry

Khách hàng gửi lệnh T-001 chuyển 40.000.000 đồng. Kênh bị timeout; hệ thống nhận lại cùng mã chỉ thị. Do lỗi xử lý, hai posting khác nhau đã được ghi Nợ cùng một tài khoản khách hàng cho cùng lệnh T-001.

Ngân hàng cần:

- Xác định T-001 là một chỉ thị gốc, không phải hai lệnh độc lập.
- Đối chiếu idempotency key, mã lệnh, người nhận, số tiền, thời điểm và nội dung.
- Xác định posting nào là hợp lệ, posting nào là duplicate.
- Kiểm tra cả hai posting đã đi đến bước clearing/settlement nào.
- Đảo đúng posting trùng; không đảo posting gốc hợp lệ.
- Nếu phần trùng đã được quyết toán ra ngoài, thực hiện thu hồi/return và ghi nhận dòng tiền theo thực tế.
- Kiểm tra tổng số tiền ghi Nợ khách hàng và số tiền thực tế đã chuyển.

Ví dụ cả hai posting 40 triệu đều đã ghi Nợ khách hàng nhưng chỉ một lệnh thanh toán được gửi đi. Ngân hàng đảo posting trùng 40 triệu và không tạo một lệnh thanh toán thay thế; số tiền khách hàng bị ghi Nợ ròng còn 40 triệu.

## 20. Kịch bản 7: hai lệnh hợp lệ cùng ghi Nợ một tài khoản

Khách hàng lập hai lệnh độc lập:

- T-101 chuyển 40.000.000 đồng để thanh toán hóa đơn INV-01.
- T-102 chuyển 40.000.000 đồng để thanh toán hóa đơn INV-02.

Hai lệnh có mã chỉ thị riêng, căn cứ riêng và đủ phê duyệt. Nếu cả hai được thực hiện, tài khoản khách hàng phải ghi Nợ hai lần, tổng 80 triệu đồng. Đây không phải duplicate chỉ vì cùng tài khoản nguồn, cùng người nhận hoặc cùng số tiền.

Không tạo bút toán đảo cho T-102 chỉ vì hệ thống phát hiện hai giao dịch giống nhau về số tiền và người nhận. Cần kiểm tra mã chỉ thị, mục đích, hóa đơn, thời điểm và bằng chứng phê duyệt.

### 20.1. Bảng phân biệt

| Tiêu chí | Retry cùng giao dịch bị ghi sổ trùng | Hai lệnh hợp lệ |
|---|---|---|
| Mã chỉ thị | Một mã gốc, nhiều lần truyền. | Hai mã riêng. |
| Posting hợp lệ | Chỉ một bộ bút toán cho một lệnh. | Mỗi lệnh có bộ bút toán riêng. |
| Tổng ghi Nợ | Một lần theo số tiền gốc. | Hai lần theo từng lệnh. |
| Xử lý | Đảo phần posting trùng và giữ liên kết. | Giữ cả hai, không đảo chỉ vì giống số tiền/người nhận. |
| Bằng chứng | Cùng chỉ thị và khóa nhận diện. | Hai căn cứ, hai phê duyệt và hai mã giao dịch. |

## 21. Kịch bản 8: sai tài khoản GL nhưng giao dịch khách hàng đúng

Giao dịch thanh toán của khách hàng đã được thực hiện đúng, nhưng một dòng clearing được map nhầm vào tài khoản GL. Không nên đảo giao dịch khách hàng hoặc tạo lệnh thanh toán mới nếu dòng tiền và số dư khách hàng đều đúng.

Ngân hàng xác định tài khoản GL sai, lập bút toán tái phân loại:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tài khoản GL đúng | 80.000.000 |  |
| Tài khoản GL bị ghi nhầm |  | 80.000.000 |

Chiều Nợ/Có thực tế phụ thuộc số dư đang nằm ở tài khoản nào và bản chất tài khoản. Bút toán phải đưa số dư từ tài khoản sai sang tài khoản đúng mà không làm thay đổi tổng tài sản/nợ phải trả hoặc số dư khách hàng ngoài ý muốn.

Lưu mã giao dịch, posting gốc, dòng GL sai, bút toán điều chỉnh, mapping đúng và phê duyệt. Sau đó đối chiếu GL với subledger và clearing.

## 22. Đảo phí, lãi và các khoản thu khác

Phí và lãi thường là các cấu phần riêng của giao dịch. Khi sửa, phải xác định khoản nào sai:

- Thu phí hai lần do retry.
- Thu sai biểu phí hoặc sai phân khúc khách hàng.
- Tính lãi sai do ngày giá trị sai.
- Thu phí bằng đồng tiền khác với thỏa thuận.
- Hoàn phí sau khi giao dịch bị trả lại hoặc bị hủy theo chính sách.

Nếu chỉ phí sai nhưng giao dịch gốc và thanh toán đúng, chỉ điều chỉnh phần phí; không đảo toàn bộ tiền chuyển. Ví dụ thu phí 20.000 đồng thay vì 10.000 đồng, ngân hàng hoàn/điều chỉnh 10.000 đồng theo quy trình, lưu biểu phí và căn cứ tính đúng.

Nếu phí đã được ghi nhận vào tài khoản thu nhập và phải hoàn lại, bút toán minh họa:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Giảm thu phí/chi phí hoàn phí theo chính sách | 10.000 |  |
| Tiền gửi thanh toán khách hàng |  | 10.000 |

Tên tài khoản và chiều hạch toán thực tế theo chế độ kế toán. Nếu lãi đã được tính/thu sai, phải tính lại theo ngày giá trị và phương pháp tính lãi được áp dụng; không chỉ hoàn một số tiền ước tính.

## 23. Giao dịch ngoại tệ và chênh lệch tỷ giá

Với giao dịch ngoại tệ, bút toán đảo phải giữ đúng thông tin đồng tiền gốc, tỷ giá, ngày giá trị và giá trị quy đổi vào đồng tiền hạch toán. Không đảo bằng tỷ giá hiện tại nếu bút toán gốc được ghi theo tỷ giá khác, trừ khi chính sách kế toán yêu cầu ghi nhận chênh lệch riêng.

Hồ sơ cần có:

- Đồng tiền giao dịch và số tiền nguyên tệ.
- Tỷ giá áp dụng và nguồn tỷ giá.
- Thời điểm chốt tỷ giá.
- Giá trị quy đổi ghi sổ.
- Ngày ghi sổ và ngày giá trị.
- Phí/chênh lệch tỷ giá.
- Số tiền thực tế đã thanh toán/nhận lại.

Nếu giao dịch bị đảo sau khi tỷ giá thay đổi, bút toán đảo và khoản chênh lệch tỷ giá phải được xử lý riêng theo quy định kế toán. Không dùng tỷ giá mới để làm cho số tiền nguyên tệ của bút toán gốc thay đổi.

## 24. Giao dịch pending/unknown không được đảo theo suy đoán

Timeout, mất kết nối hoặc thiếu phản hồi không chứng minh giao dịch thất bại. Lệnh có thể đã được ghi sổ, gửi ra tuyến hoặc quyết toán nhưng phản hồi chưa quay về.

Khi trạng thái chưa rõ:

1. Giữ nguyên transaction ID, posting ID và mã thanh toán gốc.
2. Tra cứu trạng thái tại hệ thống lệnh, journal, clearing, sổ cái và sổ phụ.
3. Kiểm tra tài khoản nguồn đã ghi Nợ hay chưa.
4. Tra cứu ngân hàng nhận/đối tác/tài khoản thanh toán liên ngân hàng.
5. Xác định đã quyết toán, bị từ chối, bị trả lại hay còn pending.
6. Không tạo bút toán đảo chỉ vì không nhận được phản hồi.
7. Không tạo mã giao dịch mới để thử lại cùng chỉ thị.
8. Chỉ đảo hoặc ghi thay thế sau khi có kết quả cuối và căn cứ phê duyệt.

Nếu giao dịch đã quyết toán nhưng trạng thái nội bộ pending, phải cập nhật trạng thái theo bằng chứng quyết toán, không gửi lệnh thanh toán lần hai. Nếu giao dịch chưa được gửi đi và có xác nhận cuối cùng là chưa thực hiện, có thể hủy/đảo theo trạng thái bút toán hiện có.

## 25. Đối soát sổ chi tiết, GL và tài khoản clearing

Sau mỗi đợt đảo/thay thế, cần đối chiếu:

| Lớp dữ liệu | Nội dung kiểm tra |
|---|---|
| Giao dịch gốc | Mã chỉ thị, số tiền, đồng tiền, người nhận, trạng thái và ngày giá trị. |
| Bút toán gốc | Tổng Nợ/Có, tài khoản, số tiền, posting date và value date. |
| Bút toán đảo | Liên kết gốc, phạm vi đảo, số tiền, tài khoản đối ứng và lý do. |
| Bút toán thay thế | Liên kết gốc/đảo, nội dung đúng, số tiền và phê duyệt. |
| Subledger | Số dư tài khoản khách hàng trước/sau, lãi, phí, hold và hạn mức. |
| GL | Tài khoản tổng hợp, số dư, phân loại, đồng tiền và kỳ kế toán. |
| Clearing/settlement | Số đã gửi, số quyết toán, số trả lại và số đang chờ. |
| Statement/đối tác | Mã tham chiếu, ngày giá trị, số tiền, đồng tiền và trạng thái cuối. |
| Audit trail | Người tạo/duyệt, lý do, thời gian, chứng từ và quan hệ các posting. |

Các điều kiện đối soát:

- Tổng Nợ bằng tổng Có trong từng bút toán.
- Bút toán đảo không vượt số tiền còn có thể đảo của bút toán gốc.
- Một dòng bút toán gốc không bị đảo hai lần vượt số tiền gốc.
- Tổng bút toán thay thế đúng với giao dịch được phê duyệt.
- Số dư subledger khớp tài khoản kiểm soát GL.
- Số dư clearing khớp các giao dịch đã gửi/chưa quyết toán/đã trả lại.
- Các giao dịch pending có tuổi tồn, người phụ trách và mã tra soát.
- Không có bút toán đảo không có liên kết gốc hoặc không có lý do.

Không đóng đối soát chỉ vì tổng Nợ/Có cân bằng. Một bộ bút toán có thể cân bằng nhưng vẫn sai tài khoản, sai khách hàng, sai ngày giá trị hoặc sai trạng thái thanh toán.

## 26. Quản lý tài khoản suspense và khoản chưa xác định

Tài khoản suspense có thể được dùng khi nhận tiền trả lại hoặc chênh lệch chưa xác định được giao dịch gốc. Việc dùng suspense phải có:

- Mã giao dịch/statement tham chiếu.
- Số tiền và đồng tiền.
- Ngày giá trị và ngày ghi sổ.
- Lý do chưa xác định.
- Đơn vị chịu trách nhiệm xử lý.
- Thời hạn tra soát.
- Quy tắc chuyển khỏi suspense sau khi xác định được chủ sở hữu.

Không dùng suspense để che số dư lệch kéo dài. Khi xác định được giao dịch gốc, phải chuyển khoản sang tài khoản đúng, tạo liên kết và đóng ngoại lệ. Các khoản suspense quá hạn cần báo cáo theo tuổi tồn và mức trọng yếu.

## 27. Xử lý kỳ kế toán đã khóa

Nếu phát hiện lỗi sau khi kỳ kế toán đã khóa, không tự mở kỳ hoặc ghi lùi ngày để sửa. Cần xác định:

- Lỗi thuộc kỳ nào và có trọng yếu không.
- Ảnh hưởng đến báo cáo đã phát hành hoặc báo cáo quản trị.
- Quy định điều chỉnh sai sót kỳ trước và chính sách của ngân hàng.
- Thẩm quyền mở lại kỳ hoặc ghi nhận điều chỉnh trong kỳ hiện tại.
- Ảnh hưởng đến lãi, phí, thuế, dự phòng và báo cáo khách hàng.

Bút toán điều chỉnh phải ghi nhận ngày thực tế được phê duyệt, tham chiếu kỳ gốc và mô tả ảnh hưởng. Nếu phải lập lại báo cáo, giữ cả phiên bản cũ và mới cùng bằng chứng phê duyệt.

## 28. Kiểm soát chống ghi sổ trùng và đảo trùng

Hệ thống cần nhận diện:

- Cùng transaction ID nhưng nhiều posting ID.
- Cùng idempotency key được gửi lại.
- Cùng một chỉ thị nhưng khác mã kỹ thuật do retry.
- Một posting đã được đảo toàn bộ nhưng yêu cầu đảo lại lần nữa.
- Một posting bị đảo một phần và yêu cầu tiếp tục đảo phần còn lại.
- Một replacement bị gửi lại sau timeout.
- Hai giao dịch độc lập có cùng tài khoản, người nhận, số tiền và thời điểm gần nhau.

Không chỉ dùng tổ hợp tài khoản + số tiền + thời gian để tự động đảo giao dịch. Cần kiểm tra mã chỉ thị, khóa nhận diện, căn cứ nghiệp vụ, người duyệt và chứng từ. Hai lệnh hợp lệ có thể giống hệt về số tiền và người nhận nhưng khác nghĩa vụ.

Khi phát hiện duplicate posting, phải xác định posting gốc hợp lệ và posting trùng. Nếu một giao dịch đã tạo nhiều bước bút toán hợp lệ (ghi nhận, clearing, settlement), không coi các dòng đó là duplicate chỉ vì cùng transaction ID; mỗi bước có mục đích và tài khoản riêng.

## 29. Yêu cầu khi tải giao dịch cao

Cuối ngày, cuối tháng hoặc khi batch thanh toán lớn, hệ thống có thể xử lý đồng thời hàng nghìn bút toán, reversal và replacement. Độ trễ phải được quản lý cùng tính đúng của số dư và khả năng truy vết.

**Độ trễ:** đo thời gian tiếp nhận yêu cầu đảo, kiểm tra posting gốc, phê duyệt, ghi bút toán, cập nhật subledger/GL và hoàn tất đối soát. Mục tiêu nội bộ tham khảo: tra cứu trạng thái posting p95 không quá 2 giây và p99 không quá 5 giây; batch 10.000 dòng reversal/replacement p95 không quá 60 giây và p99 không quá 120 giây ở tải thiết kế. Đây là SLA nội bộ tham khảo, không phải thời hạn pháp định.

**Tính đúng số dư:** kiểm tra số tiền còn có thể đảo theo posting gốc trước khi ghi; không cho hai yêu cầu đảo đồng thời vượt số tiền gốc. Cập nhật số dư subledger và GL nhất quán; không để một hệ thống đã hoàn khách hàng trong khi clearing chưa có tiền về.

**Tính đúng liên kết:** mỗi reversal và replacement phải có tham chiếu đến original transaction và original posting. Khi batch được gửi lại, hệ thống trả trạng thái đã xử lý của từng dòng, không ghi bút toán lần hai.

**Tính đúng thứ tự:** reversal phải được ghi nhận trước replacement nếu chính sách yêu cầu triệt tiêu bút toán sai trước khi ghi bút toán đúng. Nếu xử lý một batch, mỗi dòng phải có kết quả độc lập và không để lỗi một dòng làm mất dấu các dòng khác.

**Giao dịch chưa rõ kết quả:** pending/unknown phải vào hàng đợi tra soát; không đảo dựa trên timeout. Giữ nguyên mã gốc, posting ID, clearing reference và tuổi tồn.

**Đối soát sau batch:** tổng hợp original, reversal, replacement, adjustment, settlement, return và số dư cuối. Mỗi chênh lệch cần có mã ngoại lệ, số tiền, tài khoản, nguyên nhân và người xử lý.

## 30. Ví dụ tổng hợp: chuyển tiền ghi Nợ trùng do retry

Khách hàng C có tài khoản thanh toán AC-01. C lập lệnh T-001 chuyển 40.000.000 đồng cho nhà cung cấp A theo hóa đơn INV-01. Hệ thống gửi lệnh nhưng phản hồi timeout. C gửi lại cùng chỉ thị T-001 và cùng khóa nhận diện. Do lỗi xử lý, ngân hàng đã tạo hai bộ bút toán ghi Nợ khách hàng, trong khi chỉ một lệnh thanh toán được quyết toán.

### 30.1. Trạng thái ban đầu

Hai posting bị ghi:

| Posting | Tài khoản | Nợ | Có | Liên kết |
|---|---|---:|---:|---|
| P-001 | Tiền gửi AC-01 | 40.000.000 |  | T-001 |
| P-001 | Clearing phải trả |  | 40.000.000 | T-001 |
| P-002 | Tiền gửi AC-01 | 40.000.000 |  | T-001 |
| P-002 | Clearing phải trả |  | 40.000.000 | T-001 |

Chỉ một lệnh thanh toán 40 triệu được quyết toán. Khách hàng bị ghi Nợ tổng 80 triệu, trong khi tiền thực tế đã chuyển ra chỉ 40 triệu.

### 30.2. Xác định posting trùng

Ngân hàng đối chiếu mã chỉ thị T-001, idempotency key, người nhận, số tiền, hóa đơn, thời điểm và mã thanh toán. Kết quả xác nhận P-001 là posting gốc hợp lệ; P-002 là posting trùng do retry.

### 30.3. Đảo posting trùng

Ngân hàng tạo reversal R-002 tham chiếu P-002:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Clearing phải trả | 40.000.000 |  |
| Tiền gửi thanh toán AC-01 |  | 40.000.000 |

P-001 và bút toán quyết toán của lệnh vẫn được giữ. Không tạo lệnh thanh toán thay thế vì lệnh gốc đã được quyết toán đúng một lần.

### 30.4. Kết quả sau xử lý

- Tài khoản AC-01 chỉ bị ghi Nợ ròng 40 triệu.
- Clearing còn lại đúng trạng thái đã quyết toán một lần.
- P-002 được đánh dấu duplicate/reversed nhưng vẫn lưu trong lịch sử.
- R-002 liên kết tới P-002 và T-001.
- Không có replacement posting vì giao dịch gốc vẫn hợp lệ.
- Đối soát subledger, GL và statement đều thể hiện một khoản thanh toán 40 triệu.

Nếu cả hai lệnh có mã T-101 và T-102, hai hóa đơn INV-01 và INV-02, chỉ thị/phê duyệt riêng và đều được quyết toán, cả hai bộ bút toán phải được giữ. Không đảo một giao dịch hợp lệ chỉ vì số tiền và người nhận giống nhau.

## 31. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| LP-011-01 | Lệnh ở trạng thái Draft, chưa ghi sổ và khách hàng yêu cầu hủy. | Hủy lệnh; không tạo bút toán đảo. |
| LP-011-02 | Bút toán gốc đã ghi sổ nhưng chưa quyết toán, giao dịch được hủy hợp lệ. | Tạo bút toán đảo đối ứng, tham chiếu posting gốc; số dư khách hàng và clearing trở về đúng trạng thái. |
| LP-011-03 | Lệnh đã gửi nhưng pending/unknown. | Không đảo theo timeout; tra cứu transaction ID, posting, clearing và đối tác. |
| LP-011-04 | Giao dịch đã quyết toán và có tiền return thực nhận. | Ghi nhận tiền về và hoàn khách hàng theo ngày giá trị; giữ liên kết với giao dịch gốc. |
| LP-011-05 | Chỉ gửi yêu cầu recall nhưng chưa có tiền về. | Không ghi Có khách hàng hoặc khôi phục số dư khả dụng chỉ dựa trên yêu cầu recall. |
| LP-011-06 | Bút toán gốc ghi Nợ 90 triệu thay vì 80 triệu, chưa quyết toán. | Đảo 90 triệu, ghi thay thế 80 triệu; tác động ròng là ghi Nợ khách hàng 80 triệu. |
| LP-011-07 | Bút toán gốc 90 triệu đã quyết toán ra ngoài nhưng chỉ thị đúng là 80 triệu. | Không đảo giả định như tiền đã về; xử lý thu hồi/khoản phải thu theo căn cứ và dòng tiền thực tế. |
| LP-011-08 | Một giao dịch T-001 bị ghi sổ hai lần do retry, chỉ một thanh toán được quyết toán. | Xác định posting trùng, đảo đúng posting trùng; khách hàng chỉ bị ghi Nợ một lần. |
| LP-011-09 | Hai lệnh T-101 và T-102 có chỉ thị, hóa đơn và phê duyệt riêng, cùng người nhận/số tiền. | Giữ cả hai; ghi Nợ hai lần nếu cả hai quyết toán; không tự đảo vì giống dữ liệu. |
| LP-011-10 | Một posting gốc đã bị đảo toàn bộ và nhận thêm yêu cầu đảo lần nữa. | Từ chối đảo vượt số tiền còn có thể đảo; ghi nhận yêu cầu trùng. |
| LP-011-11 | Posting gốc được đảo một phần. | Lưu số tiền đã đảo và số còn có thể đảo; tổng đảo không vượt số tiền gốc. |
| LP-011-12 | Giao dịch khách hàng đúng nhưng tài khoản GL bị mapping sai. | Tạo bút toán tái phân loại GL; không đảo/ghi lại giao dịch khách hàng nếu không cần thiết. |
| LP-011-13 | Phí bị thu 20.000 đồng thay vì 10.000 đồng. | Chỉ điều chỉnh/hoàn phần phí sai 10.000 đồng theo biểu phí; không đảo tiền chuyển đúng. |
| LP-011-14 | Ngày giá trị của bút toán gốc bị ghi sai. | Điều chỉnh ngày giá trị theo căn cứ và chính sách; tính lại lãi/phí liên quan; giữ ngày ghi sổ và lịch sử gốc. |
| LP-011-15 | Bút toán gốc thuộc kỳ đã khóa. | Dùng quy trình điều chỉnh kỳ đã khóa; không tự ghi lùi ngày hoặc mở kỳ trái thẩm quyền. |
| LP-011-16 | Bút toán ngoại tệ được đảo sau khi tỷ giá thay đổi. | Giữ nguyên số tiền nguyên tệ và tỷ giá gốc trong liên kết; ghi nhận chênh lệch theo chính sách kế toán. |
| LP-011-17 | Bút toán đảo và thay thế được tạo. | Mỗi bút toán có mã riêng, liên kết original transaction, original posting và reversal tương ứng. |
| LP-011-18 | Người lập reversal đồng thời là người phê duyệt trong trường hợp yêu cầu maker-checker. | Không cho tự phê duyệt; yêu cầu người kiểm soát độc lập. |
| LP-011-19 | Bút toán reversal được tạo nhưng thiếu reason code/chứng từ. | Không ghi sổ hoặc chuyển trạng thái cần bổ sung theo quy trình. |
| LP-011-20 | Reversal và replacement cùng nằm trong một batch. | Mỗi dòng có trạng thái và liên kết riêng; reversal hoàn tất trước replacement nếu quy tắc yêu cầu. |
| LP-011-21 | Bút toán reversal có tổng Nợ khác tổng Có. | Từ chối ghi sổ; không cập nhật số dư subledger/GL. |
| LP-011-22 | Một giao dịch có nhiều bước posting hợp lệ: ghi nhận, clearing, settlement. | Không nhận diện nhầm các bước hợp lệ là duplicate chỉ vì cùng transaction ID. |
| LP-011-23 | Return được ghi vào suspense vì chưa xác định giao dịch gốc. | Có statement reference, số tiền, đồng tiền, tuổi tồn và đơn vị xử lý; chuyển khỏi suspense khi xác định được. |
| LP-011-24 | Batch reversal/replacement được gửi lại sau timeout. | Trả trạng thái từng dòng gốc; không tạo reversal hoặc replacement lần hai. |
| LP-011-25 | Hai yêu cầu đảo đồng thời cùng tham chiếu một posting. | Kiểm soát số tiền còn có thể đảo; không để tổng reversal vượt posting gốc. |
| LP-011-26 | Subledger đã hoàn khách hàng nhưng clearing chưa có tiền về sau settlement. | Phát hiện sai lệch; không đóng đối soát và xử lý theo dòng tiền thực tế. |
| LP-011-27 | Đối soát cuối ngày sau batch. | Tổng original/reversal/replacement/adjustment khớp subledger, GL, clearing và statement; ngoại lệ có người phụ trách. |
| LP-011-28 | Batch 10.000 dòng reversal/replacement ở tải thiết kế. | Đạt SLA nội bộ p95/p99; mọi dòng có trạng thái, mã gốc và số tiền còn có thể đảo chính xác. |

Khi nghiệm thu, phải kiểm tra đồng thời bút toán gốc, bút toán đảo, bút toán thay thế, số dư khách hàng, clearing, GL, statement, ngày giá trị, phê duyệt và audit trail. Chỉ kiểm tra tổng Nợ bằng tổng Có là chưa đủ.

## 32. Thuật ngữ nghiệp vụ

- **Original transaction:** giao dịch/chỉ thị nghiệp vụ ban đầu.
- **Original posting:** bút toán đã ghi sổ từ giao dịch gốc.
- **Reversal:** bút toán mới có tác động ngược bút toán đã ghi sổ.
- **Replacement posting:** bút toán mới thay thế nội dung ghi sổ sai sau khi đã xử lý reversal/adjustment.
- **Adjustment:** bút toán điều chỉnh một phần hoặc tái phân loại theo chính sách kế toán.
- **Posting date:** ngày ghi sổ.
- **Value date:** ngày giá trị có hiệu lực tài chính.
- **Subledger:** sổ chi tiết theo tài khoản khách hàng/sản phẩm.
- **General Ledger (GL):** sổ cái kế toán.
- **Clearing account:** tài khoản trung gian theo dõi nghĩa vụ thanh toán đang chờ quyết toán.
- **Suspense account:** tài khoản tạm giữ khoản chưa xác định được giao dịch/chủ thể.
- **Return:** giao dịch bị trả lại và tiền quay về theo tuyến thanh toán.
- **Recall:** yêu cầu thu hồi giao dịch; chưa đồng nghĩa đã thu hồi được tiền.
- **Duplicate posting:** bút toán ghi sổ trùng cho cùng một chỉ thị nghiệp vụ.
- **Idempotency key:** khóa nhận diện giúp nhận biết các lần truyền lại cùng một chỉ thị.
- **Audit trail:** dấu vết kiểm toán liên kết sự kiện, người thao tác, phê duyệt, bút toán và chứng từ.

## 33. Nguyên tắc vận hành

Đảo bút toán là một sự kiện kế toán mới có liên kết với bút toán gốc; không phải thao tác xóa lịch sử. Bút toán thay thế phải có mã riêng, lý do, chứng từ, phê duyệt và liên kết hai chiều với giao dịch gốc. Trước khi đảo, phải xác định lệnh đã ghi sổ, đã gửi đi hay đã quyết toán; sau khi đảo, phải kiểm tra số dư khách hàng, clearing, GL và dòng tiền thực tế. Không đảo theo timeout, không hoàn tiền khi chưa có căn cứ tiền về, không gộp hai lệnh hợp lệ thành retry và không để một lệnh retry tạo nhiều lần ghi Nợ.
