# Chuẩn bị số dư và danh sách giao dịch trước khóa ngày

Trước khi khóa ngày nghiệp vụ, ngân hàng phải xác định đúng ngày đang xử lý, chốt dữ liệu số dư tại mốc kiểm soát, thu thập đầy đủ giao dịch đã tiếp nhận và phân loại từng giao dịch theo trạng thái thực tế. Mục tiêu là bảo đảm số dư cuối ngày được tính từ các bút toán hợp lệ, các khoản đang giữ và giao dịch chưa hoàn tất được thể hiện riêng, các khoản clearing/suspense có chủ sở hữu xử lý, và mọi chênh lệch được nhận diện trước khi chuyển sang ngày nghiệp vụ tiếp theo.

“Chuẩn bị trước khóa ngày” không đồng nghĩa với việc mọi giao dịch đã được hoàn tất. Một lệnh có thể đã được tiếp nhận nhưng còn chờ phê duyệt; một khoản ghi nợ có thể đã phát sinh nhưng khoản ghi có liên ngân hàng chưa được xác nhận; một giao dịch thẻ có thể mới ở bước authorization; một lệnh có ngày giá trị tương lai chưa được hạch toán. Các trạng thái này phải được phân loại và xử lý theo quy tắc sản phẩm, kênh thanh toán và lịch nghiệp vụ. Không đưa giao dịch chưa đủ điều kiện vào số dư đã ghi sổ chỉ để làm cho báo cáo khớp.

## 1. Mục tiêu của bước chuẩn bị trước khóa ngày

Trước khi chốt ngày, bộ phận vận hành cần trả lời được các câu hỏi:

- Ngân hàng đang xử lý ngày nghiệp vụ nào và mốc cut-off nào áp dụng cho từng loại giao dịch?
- Số dư đầu ngày của từng tài khoản và số dư kiểm soát của từng sổ phụ là bao nhiêu?
- Những giao dịch nào đã ghi sổ, giao dịch nào chỉ được tiếp nhận, giao dịch nào đang chờ duyệt/clearing và giao dịch nào chưa rõ kết quả?
- Các khoản giữ, phong tỏa, thấu chi, hạn mức và lệnh ghi nợ định kỳ ảnh hưởng thế nào đến số dư khả dụng?
- Giao dịch đến muộn, giao dịch ngày giá trị tương lai và bút toán đảo/hoàn được đưa vào ngày nào?
- Tổng ghi nợ/ghi có của tài khoản phụ trợ có khớp với sổ cái tổng hợp và tài khoản clearing/suspense không?
- Những ngoại lệ nào phải được giải quyết, chuyển tiếp hoặc phê duyệt trước khi khóa?

Đầu ra của bước này gồm số dư kiểm soát, danh sách giao dịch theo trạng thái, danh sách khoản chờ/ngoại lệ, báo cáo đối chiếu và xác nhận sẵn sàng khóa ngày. Mỗi dòng phải truy xuất được mã giao dịch, tài khoản, số tiền, ngày hạch toán/ngày giá trị, trạng thái và người/đơn vị chịu trách nhiệm.

## 2. Phân biệt ngày lịch, ngày nghiệp vụ, ngày hạch toán và ngày giá trị

Các mốc ngày có thể khác nhau. Việc gán sai ngày sẽ làm sai số dư, lãi, hạn mức ngày, báo cáo và đối soát.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Ngày lịch | Ngày theo lịch dân sự tại múi giờ được áp dụng. | 15/12/2026. |
| Ngày nghiệp vụ (business date) | Ngày mà ngân hàng đang xử lý một chu kỳ nghiệp vụ. | Hệ thống vẫn xử lý ngày nghiệp vụ 15/12 trong thời gian chạy batch sau nửa đêm. |
| Ngày hạch toán (posting date) | Ngày giao dịch được ghi vào sổ theo quy tắc kế toán/nghiệp vụ. | Lệnh nhận lúc 23:58 nhưng được hạch toán vào ngày nghiệp vụ kế tiếp theo cut-off. |
| Ngày giá trị (value date) | Ngày dùng để tính lãi hoặc xác định hiệu lực kinh tế của khoản tiền theo sản phẩm. | Tiền chuyển đến có ngày giá trị 16/12 dù thông điệp đến cuối ngày 15/12. |
| Ngày giao dịch (transaction date) | Ngày/giờ khách hàng khởi tạo hoặc ngân hàng tiếp nhận yêu cầu. | Lệnh được tạo lúc 23:55 ngày 15/12. |
| Ngày settlement | Ngày nghĩa vụ thanh toán giữa các bên được quyết toán theo mạng lưới. | Giao dịch liên ngân hàng được quyết toán vào ngày làm việc kế tiếp. |

Một giao dịch có thể có ngày giao dịch 15/12, ngày hạch toán 16/12 và ngày giá trị 15/12 hoặc 16/12 tùy quy tắc. Không tự đặt ngày giá trị bằng ngày giao dịch. Mọi điều chỉnh ngày phải có căn cứ sản phẩm/thanh toán, thẩm quyền và dấu vết.

## 3. Xác định ngày nghiệp vụ và lịch ngân hàng

Ngày nghiệp vụ được xác định theo lịch ngân hàng, múi giờ, lịch ngày nghỉ và quy tắc chuyển ngày. Các hệ thống/kênh phải dùng cùng một ngày nghiệp vụ cho cùng một chu kỳ xử lý.

| Thành phần | Cần xác định |
|---|---|
| Múi giờ | Múi giờ chính thức của ngày nghiệp vụ và cách xử lý hệ thống/kênh ở múi giờ khác. |
| Thời điểm mở ngày | Thời điểm bắt đầu nhận giao dịch thuộc ngày nghiệp vụ mới. |
| Cut-off từng kênh | Giờ cuối nhận giao dịch theo loại dịch vụ và phương thức thanh toán. |
| Ngày nghỉ/cuối tuần | Giao dịch được dời ngày, xử lý theo lịch riêng hay tiếp tục xử lý 24/7. |
| Lịch thanh toán | Lịch của hệ thống thanh toán, tổ chức thẻ, ngân hàng đại lý hoặc thị trường ngoại hối. |
| Ngày cuối tháng/cuối năm | Quy tắc ngày giá trị, accrual, báo cáo và phê duyệt có thể có mốc riêng. |
| Chuyển ngày | Điều kiện xác nhận ngày cũ đã đủ kiểm soát trước khi mở ngày mới. |

Nếu kênh Mobile hoạt động 24/7 nhưng chuyển tiền liên ngân hàng có cut-off riêng, ngân hàng phải tách thời điểm tiếp nhận yêu cầu với ngày hạch toán/ngày settlement. Không hiển thị “đã chuyển thành công” nếu chỉ mới tiếp nhận lệnh và chưa có kết quả thanh toán theo định nghĩa dịch vụ.

## 4. Cut-off và phân loại giao dịch theo thời điểm tiếp nhận

Cut-off không nhất thiết giống nhau cho tất cả sản phẩm. Giao dịch trước cut-off có thể được xử lý trong ngày nếu đáp ứng điều kiện; giao dịch sau cut-off có thể chuyển sang chu kỳ kế tiếp hoặc được tiếp nhận cho ngày giá trị tương lai.

| Nhóm giao dịch | Câu hỏi trước khóa ngày |
|---|---|
| Chuyển tiền nội bộ | Đã đủ điều kiện ghi sổ chưa; có thể hoàn tất trong ngày không? |
| Chuyển tiền liên ngân hàng | Đã gửi clearing/settlement chưa; hệ thống thanh toán còn mở không? |
| Nộp/rút tiền mặt tại quầy | Chứng từ, quỹ, tài khoản và ngày hạch toán đã khớp chưa? |
| ATM/CDM | Giao dịch đã được thiết bị xác nhận và file quyết toán đã nhận chưa? |
| Thẻ/POS/e-commerce | Mới authorization, đã clearing hay đã settlement? |
| Thu hộ/chi hộ | File đối tác đã được tiếp nhận, xác thực và đối chiếu tổng chưa? |
| Lệnh định kỳ | Ngày đến hạn thuộc ngày nào; có đủ số dư và quyền trích nợ không? |
| Tiền gửi/tiền vay | Ngày đáo hạn, ngày tính lãi, ngày trả nợ và ngày giá trị là ngày nào? |
| Ngoại tệ | Cut-off, ngày giá trị và lịch thị trường của đồng tiền liên quan. |

Danh sách phải lưu cả thời điểm khách hàng gửi lệnh, thời điểm ngân hàng tiếp nhận, thời điểm ghi sổ và thời điểm settlement. Không dùng một trường timestamp để đại diện cho tất cả.

## 5. Các trạng thái giao dịch cần tách biệt trước khóa ngày

Trước khi tính số dư cuối ngày, mỗi giao dịch cần thuộc một trạng thái nghiệp vụ rõ ràng.

| Trạng thái | Ý nghĩa | Xử lý trước khóa |
|---|---|---|
| Đã tiếp nhận | Ngân hàng nhận được yêu cầu nhưng chưa chắc đã ghi sổ. | Kiểm tra quyền, hạn mức, số dư và bước xử lý tiếp theo. |
| Chờ phê duyệt | Chưa đủ số người/cấp duyệt. | Giữ ở danh sách chờ; không ghi nợ nếu quy trình yêu cầu đủ duyệt trước. |
| Đã phê duyệt, chờ thực hiện | Đủ duyệt nhưng chưa có bút toán cuối. | Kiểm tra điều kiện thực hiện, khoản giữ và cut-off. |
| Đã ghi nợ/ghi có | Bút toán đã được ghi vào sổ tương ứng. | Đưa vào biến động số dư và đối chiếu vế đối ứng. |
| Đang clearing/settlement | Đã chuyển sang hệ thống thanh toán nhưng chưa có kết quả cuối. | Theo dõi tài khoản clearing và phản hồi; không giả định đã hoàn tất. |
| Authorization/hold | Hạn mức hoặc số dư khả dụng bị giữ nhưng chưa phải bút toán cuối cùng. | Theo dõi khoản giữ và thời hạn giải phóng/clearing. |
| Ngày giá trị tương lai | Lệnh được lập/nhận trước nhưng hiệu lực vào ngày sau. | Đưa vào danh sách chờ ngày tương lai; không ghi vào số dư ngày hiện tại nếu chưa đến ngày. |
| Bị từ chối/hết hạn | Không đủ điều kiện hoặc hết thời gian xử lý. | Đảm bảo không còn khoản giữ/hạn mức chưa giải phóng. |
| Đã hủy trước ghi sổ | Lệnh dừng hợp lệ trước khi ghi nợ/ghi có. | Lưu dấu vết hủy và giải phóng khoản giữ theo quy tắc. |
| Đảo/hoàn | Có bút toán đối ứng hoặc hoàn trả cho giao dịch trước. | Liên kết mã gốc, ngày hạch toán/ngày giá trị và số tiền đảo/hoàn. |
| Chưa rõ kết quả | Timeout/mất phản hồi, chưa xác định đã ghi nợ/ghi có hay chưa. | Đưa vào danh sách tra soát; không gửi lệnh mới bằng mã khác. |

Không gom “đã tiếp nhận”, “đã duyệt”, “đã ghi nợ” và “đã settlement” thành một trạng thái thành công duy nhất. Mỗi trạng thái có tác động số dư và quyền sử dụng tiền khác nhau.

## 6. Chụp số dư đầu ngày và số dư kiểm soát

Số dư đầu ngày phải lấy từ số dư cuối ngày đã được xác nhận của ngày nghiệp vụ trước, có xử lý các bút toán điều chỉnh hợp lệ theo chính sách. Nếu ngày trước chưa khóa hoàn tất, phải thể hiện rõ trạng thái và nguồn số dư đang sử dụng.

Thông tin số dư cần có:

- Tài khoản, đồng tiền, chủ tài khoản và trạng thái tài khoản.
- Ngày nghiệp vụ và thời điểm chụp số dư.
- Số dư sổ cái đầu ngày.
- Số dư khả dụng đầu ngày.
- Các khoản giữ/phong tỏa và hạn mức thấu chi còn khả dụng.
- Các giao dịch chờ ghi nợ/ghi có được mang sang từ ngày trước.
- Các bút toán đến muộn/điều chỉnh có ngày giá trị liên quan.
- Nguồn dữ liệu và phiên bản snapshot để đối chiếu về sau.

Không lấy số dư khả dụng làm số dư sổ cái đầu ngày. Không cộng lại khoản giữ nếu số dư khả dụng nguồn đã phản ánh khoản đó.

## 7. Phương trình biến động số dư sổ cái

Với một tài khoản tiền gửi, phương trình kiểm soát cơ bản trong ngày là:

\[
\text{Số dư sổ cái cuối ngày} = \text{Số dư sổ cái đầu ngày} + \text{Tổng ghi có đã hạch toán} - \text{Tổng ghi nợ đã hạch toán} + \text{Điều chỉnh hợp lệ}
\]

Trong đó:

- Chỉ cộng giao dịch đã ghi sổ theo ngày hạch toán đang xét.
- Giao dịch chờ, authorization/hold và lệnh chưa phê duyệt không được cộng/trừ vào sổ cái nếu chưa có bút toán.
- Bút toán đảo/hoàn được tính theo bút toán thực tế, không xóa giao dịch gốc.
- Điều chỉnh phải có mã, lý do, thẩm quyền và liên kết giao dịch liên quan.

Đối với tài khoản kế toán nội bộ, tài khoản clearing và tài khoản doanh thu/chi phí, chiều Nợ/Có phải theo sơ đồ tài khoản kế toán của ngân hàng. Công thức trên mô tả biến động số dư tiền gửi khách hàng, không thay thế quy tắc số dư của từng loại tài khoản GL.

## 8. Phân biệt số dư sổ cái, số dư khả dụng và số dư dự kiến

| Chỉ tiêu | Thành phần | Dùng để làm gì |
|---|---|---|
| Số dư sổ cái (ledger balance) | Các bút toán đã ghi sổ đến thời điểm chốt. | Báo cáo số dư kế toán/tài khoản. |
| Số dư khả dụng (available balance) | Số dư sổ cái điều chỉnh theo khoản giữ, phong tỏa, lệnh ghi nợ đang giữ và thấu chi được phép. | Xác định khách hàng còn có thể sử dụng bao nhiêu. |
| Số dư dự kiến (projected balance) | Số dư sổ cái cộng/trừ các khoản dự kiến hoặc đã tiếp nhận nhưng chưa ghi sổ, theo quy tắc báo cáo. | Dự báo dòng tiền, không thay số dư chính thức. |
| Số dư đã quyết toán | Phần tiền đã hoàn tất settlement theo hệ thống thanh toán. | Đối chiếu tiền đã nhận/đã trả giữa các bên. |
| Số dư bị giữ | Phần tiền bị hạn chế sử dụng nhưng chưa nhất thiết ghi nợ. | Theo dõi khả năng sử dụng và giải phóng. |

Một mô hình minh họa cho tài khoản thanh toán:

\[
\text{Khả dụng} = \text{Sổ cái} - \text{Khoản giữ} - \text{Phong tỏa} - \text{Ghi nợ chờ đã reserve} + \text{Thấu chi còn được phép}
\]

Chỉ áp dụng từng thành phần nếu nó chưa được tính trong số dư khả dụng do hệ thống cung cấp. Nếu khoản ghi nợ chờ đã được giữ trong available balance thì không trừ thêm lần nữa. Thấu chi chỉ cộng phần còn khả dụng và chỉ cho giao dịch được phép sử dụng hạn mức.

## 9. Phân loại các khoản giữ và phong tỏa

Khoản giữ có thể đến từ giao dịch thẻ, lệnh chuyển tiền đang xử lý, bảo đảm, ký quỹ hoặc yêu cầu hợp lệ khác. Cần phân biệt từng nguyên nhân và thời điểm hết hiệu lực.

| Loại khoản giữ | Nội dung cần xác nhận |
|---|---|
| Authorization thẻ | Mã authorization, số tiền, merchant, thời điểm và hạn hết hiệu lực. |
| Chuyển tiền đang xử lý | Mã lệnh, số tiền, trạng thái và điều kiện giải phóng. |
| Phong tỏa theo yêu cầu hợp lệ | Căn cứ, phạm vi, người phê duyệt, thời hạn và tài khoản liên quan. |
| Tiền gửi cầm cố/ký quỹ | Hợp đồng, số tiền bị hạn chế và nghĩa vụ bảo đảm. |
| Lệnh thu nợ/thu hộ | Chỉ thị, kỳ đến hạn, số tiền và thứ tự ưu tiên. |
| Giữ do tranh chấp/tra soát | Mã vụ việc, căn cứ và phạm vi tiền bị giữ. |

Trước khóa ngày phải đối chiếu tổng khoản giữ theo tài khoản với sổ theo dõi hold. Khoản giữ đã hết hạn hoặc giao dịch bị từ chối phải được giải phóng đúng quy tắc. Không xóa hold chỉ để tăng số dư khả dụng khi chưa có kết quả xử lý.

## 10. Lập danh sách giao dịch trong ngày

Danh sách giao dịch phải có đủ thông tin để xác định giao dịch thuộc ngày nào, đã ghi sổ hay chưa, ảnh hưởng đến tài khoản nào và ai xử lý nếu còn ngoại lệ.

| Nhóm trường | Trường dữ liệu cần có |
|---|---|
| Định danh | Transaction ID, request ID, mã tham chiếu, mã giao dịch gốc/idempotency key. |
| Khách hàng | CIF, chủ tài khoản, người lập/người duyệt hoặc đơn vị khởi tạo. |
| Tài khoản | Tài khoản nguồn, tài khoản đích, tài khoản GL/clearing liên quan. |
| Giá trị | Số tiền, đồng tiền, phí, tỷ giá nếu có. |
| Thời gian | Thời điểm tiếp nhận, thời điểm phê duyệt, posting date, value date, settlement date. |
| Kênh/sản phẩm | Quầy, Mobile, Internet, ATM, thẻ, API, tiền gửi, khoản vay, thu hộ/chi hộ. |
| Trạng thái | Tiếp nhận, chờ duyệt, đã ghi sổ, clearing, hold, từ chối, hủy, đảo, hoàn, chưa rõ. |
| Quyền/hạn mức | Người lập, người duyệt, phiên bản quyền, hạn mức đã kiểm tra/giữ. |
| Hạch toán | Mã bút toán, tài khoản Nợ/Có, ngày hạch toán, ngày giá trị. |
| Ngoại lệ | Mã lỗi, lý do chờ, người phụ trách, SLA và hành động tiếp theo. |

Danh sách giao dịch phải giữ được lịch sử trạng thái. Không chỉ xuất danh sách giao dịch thành công rồi bỏ các lệnh chờ/từ chối/timeout; chính các lệnh này có thể làm sai số dư khả dụng hoặc cần tra soát.

## 11. Phân loại giao dịch vào ngày nghiệp vụ

| Tình huống | Quy tắc phân loại trước khóa |
|---|---|
| Lệnh hợp lệ, ghi sổ trong ngày | Đưa vào tổng ghi nợ/ghi có ngày hiện tại và đối chiếu bút toán. |
| Lệnh tiếp nhận trước cut-off nhưng còn chờ duyệt | Giữ trong danh sách chờ; chỉ ghi sổ khi đủ điều kiện theo quy tắc sản phẩm. |
| Lệnh sau cut-off | Chuyển sang ngày/chu kỳ phù hợp theo thỏa thuận và lịch thanh toán. |
| Lệnh ngày giá trị tương lai | Đưa vào lịch tương lai; không ghi vào số dư sổ cái ngày hiện tại trước ngày hiệu lực nếu chưa có căn cứ. |
| Lệnh ghi nợ thành công, clearing chưa xong | Theo dõi tài khoản clearing và trạng thái liên ngân hàng; phân biệt ghi nợ khách hàng với settlement. |
| Tiền đến đã nhận nhưng chưa phân bổ | Ghi nhận vào tài khoản chờ/suspense phù hợp; không tự ghi có nhầm khách hàng. |
| Giao dịch bị từ chối | Không ghi sổ; giải phóng khoản giữ/hạn mức nếu đủ điều kiện. |
| Giao dịch hủy trước ghi sổ | Không có bút toán tiền; giữ nhật ký hủy. |
| Giao dịch đảo/hoàn sau ghi sổ | Ghi bút toán đối ứng có tham chiếu; không xóa giao dịch gốc. |
| Giao dịch chưa rõ kết quả | Đưa vào danh sách tra soát; không coi là thất bại hoặc thành công khi chưa có bằng chứng. |

Một lệnh có thể được tiếp nhận trong ngày D nhưng thuộc ngày giá trị D+1. Phải thể hiện riêng trong báo cáo giao dịch ngày D và danh sách chờ ngày D+1 để tránh ghi sổ sớm hoặc bỏ sót nghĩa vụ.

## 12. Xử lý lệnh chuyển tiền nội bộ trước khóa ngày

Với chuyển tiền nội bộ, ngân hàng thường có thể ghi nợ tài khoản nguồn và ghi có tài khoản nhận trong cùng hệ thống, nhưng vẫn phải kiểm tra trạng thái và bút toán hai vế.

Trước khóa ngày, cần xác nhận:

- Lệnh có đúng người lập, người duyệt và phạm vi tài khoản không.
- Tài khoản nguồn còn đủ số dư khả dụng/hạn mức sau các khoản giữ khác không.
- Tài khoản nhận có hoạt động và được phép ghi có không.
- Lệnh đã ghi nợ và ghi có cùng số tiền, đồng tiền, ngày hạch toán/ngày giá trị chưa.
- Phí chuyển tiền được hạch toán riêng hay khấu trừ theo thỏa thuận.
- Nếu một vế đã ghi nhưng vế còn lại lỗi, giao dịch đang ở trạng thái nào và tài khoản trung gian nào theo dõi.

Không đánh dấu hoàn tất nếu chỉ có vế ghi nợ mà chưa có vế ghi có/đối ứng theo quy tắc. Nếu hệ thống bảo đảm bút toán kép nguyên tử, báo cáo phải cho thấy cả hai vế đã ghi cùng mã giao dịch.

## 13. Xử lý chuyển tiền liên ngân hàng và clearing

Chuyển tiền liên ngân hàng có thể đi qua nhiều bước: tiếp nhận, kiểm tra, ghi nợ, gửi thông điệp, clearing, settlement và xác nhận ngân hàng nhận. Trạng thái khách hàng nhìn thấy phải khớp định nghĩa dịch vụ.

| Trạng thái | Tác động và việc cần kiểm tra |
|---|---|
| Chưa gửi clearing | Chưa có xác nhận thanh toán; kiểm tra lệnh và điều kiện gửi. |
| Đã ghi nợ khách hàng | Số dư khách hàng giảm theo bút toán; đối chiếu tài khoản clearing/đối ứng. |
| Đã gửi thông điệp | Lưu mã tham chiếu và thời điểm gửi; chưa đồng nghĩa đã settlement. |
| Clearing chấp nhận | Theo dõi nghĩa vụ thanh toán và kết quả settlement. |
| Settlement hoàn tất | Đối chiếu số tiền, ngày giá trị và tài khoản nostro/clearing. |
| Bị trả về | Ghi nhận return/hoàn có tham chiếu và cập nhật số dư theo ngày hạch toán. |
| Chưa rõ kết quả | Tra cứu theo mã gốc; không gửi lại bằng mã mới. |

Nếu giao dịch được ghi nợ khách hàng trong ngày nhưng settlement thuộc ngày sau, tài khoản clearing/đối ứng phải phản ánh khoản đang chờ theo sơ đồ kế toán. Không trì hoãn ghi nợ khách hàng hoặc ghi có clearing chỉ để ép số liệu ngày khớp mà không theo quy tắc sản phẩm.

## 14. Giao dịch thẻ, ATM và các khoản authorization

Giao dịch thẻ có thể có độ trễ giữa authorization, clearing và settlement. Trước khóa ngày cần tách khoản giữ khỏi bút toán quyết toán.

| Sự kiện | Tác động cần phản ánh |
|---|---|
| Authorization thành công | Có thể giảm hạn mức khả dụng hoặc số dư khả dụng bằng khoản giữ; chưa chắc ghi sổ cuối cùng. |
| Reversal authorization | Giải phóng khoản giữ theo tham chiếu; không ghi nhận như tiền hoàn sau settlement. |
| Clearing file nhận được | Đối chiếu giao dịch, số tiền, phí, đồng tiền và ngày giá trị. |
| Settlement | Ghi nhận nghĩa vụ quyết toán và bút toán tương ứng. |
| ATM cash withdrawal | Đối chiếu nhật ký thiết bị, số tiền thực chi và bút toán tài khoản. |
| ATM dispense error | Chờ đối chiếu nhật ký/đếm quỹ và bút toán hoàn; không tự ghi hoàn theo phản ánh chưa xác minh. |
| Refund/chargeback | Theo dõi giao dịch gốc, mã hoàn/tranh chấp và thời điểm tiền thực về. |

Không cộng authorization như giao dịch ghi có/ghi nợ đã quyết toán. Nếu khoản giữ còn hiệu lực qua ngày, phải mang sang ngày tiếp theo với mã tham chiếu và thời hạn rõ ràng.

## 15. Lệnh định kỳ, thu nợ và các khoản đến hạn

Trước khóa ngày, ngân hàng cần xác định các chỉ thị định kỳ và nghĩa vụ đến hạn đã được xử lý hay còn chờ.

| Nhóm | Kiểm tra |
|---|---|
| Lệnh chuyển tiền định kỳ | Ngày chạy, quyền ủy quyền, người thụ hưởng, số tiền, hạn mức và trạng thái thực hiện. |
| Trích nợ tự động | Số dư khả dụng, thứ tự ưu tiên, số tiền thu, retry và chính sách thu một phần. |
| Thu nợ khoản vay | Gốc, lãi, phí đến hạn; thứ tự phân bổ; ngày giá trị và số tiền đã thu. |
| Đáo hạn tiền gửi | Chỉ thị tái tục/tất toán, lãi đến hạn và tài khoản nhận. |
| Thu phí dịch vụ | Sản phẩm, kỳ tính, miễn/giảm phí và trạng thái đã thu. |
| Lệnh lương/chi hộ | File hợp lệ, tổng số lệnh, tổng tiền, tài khoản nguồn và kết quả từng người nhận. |

Không ghi nhận khoản thu nợ hoặc phí đã thu nếu chỉ mới tạo lệnh. Nếu một lệnh trích nợ được thử lại do timeout, cần tra cứu kết quả lần trước trước khi gửi lại.

## 16. Tính lãi, phí và các bút toán cuối ngày

Một số sản phẩm cần tính lãi/phí theo ngày nghiệp vụ. Trước khóa ngày, cần xác nhận tham số tính, cơ sở số dư, ngày giá trị, lãi suất, miễn giảm và trạng thái tài khoản.

| Sản phẩm/khoản mục | Dữ liệu cần kiểm tra |
|---|---|
| Tiền gửi thanh toán | Số dư đủ điều kiện tính lãi, bậc lãi suất, số ngày và quy tắc làm tròn. |
| Tiền gửi có kỳ hạn | Số dư gốc, kỳ hạn, ngày bắt đầu/kết thúc, lãi suất và chỉ thị đáo hạn. |
| Khoản vay | Dư nợ tính lãi, lãi suất trong hạn/quá hạn, ngày quá hạn và số ngày tính. |
| Phí tài khoản/thẻ | Biểu phí, miễn giảm, kỳ thu và tài khoản chịu phí. |
| Phí chuyển tiền | Loại giao dịch, kênh, người chịu phí và thời điểm thu. |
| Ngoại tệ | Tỷ giá, nguồn tỷ giá, thời điểm định giá và chênh lệch nếu chính sách yêu cầu. |

Phải phân biệt số lãi/phí dự tính với bút toán đã ghi sổ. Nếu batch tính lãi chạy lại, phải tránh ghi nhận lặp cho cùng tài khoản/kỳ/ngày. Bút toán điều chỉnh phải có tham chiếu lần tính trước, lý do và phê duyệt.

## 17. Đối chiếu số dư tài khoản khách hàng với sổ phụ và sổ cái

Số dư tài khoản khách hàng cần khớp với tổng hợp tài khoản kế toán tương ứng. Việc đối chiếu phải thực hiện theo đồng tiền, loại tài khoản và ngày nghiệp vụ.

| Lớp đối chiếu | Nội dung |
|---|---|
| Tài khoản khách hàng | Số dư đầu ngày, tổng ghi nợ/ghi có, số dư cuối ngày từng tài khoản. |
| Sổ phụ/subledger | Tổng số dư theo sản phẩm, chi nhánh, đồng tiền hoặc nhóm tài khoản. |
| Sổ cái/GL | Số dư và biến động của tài khoản kiểm soát tương ứng. |
| Clearing/nostro | Các khoản thanh toán đang đi/đến và số dư chờ quyết toán. |
| Suspense/unallocated | Tiền chưa xác định tài khoản hưởng, giao dịch lỗi hoặc khoản chênh lệch chờ xử lý. |
| Hold/reservation | Tổng khoản giữ khớp với sổ theo dõi giữ và số dư khả dụng. |

Chênh lệch giữa subledger và GL phải có mã đối chiếu, số tiền, nguyên nhân, tuổi nợ/tuổi chờ, đơn vị chịu trách nhiệm và hạn xử lý. Không bù trừ một khoản chênh lệch với giao dịch không liên quan chỉ để đưa tổng về 0.

## 18. Danh sách giao dịch chờ và ngoại lệ trước khóa

Danh sách ngoại lệ là đầu vào bắt buộc của quyết định khóa ngày. Mỗi dòng phải có trạng thái, số tiền, ảnh hưởng số dư, lý do và người chịu trách nhiệm.

| Nhóm ngoại lệ | Ví dụ | Hành động trước khóa |
|---|---|---|
| Chờ phê duyệt | Lệnh doanh nghiệp thiếu người duyệt. | Giữ chờ hoặc hết hạn theo quy tắc; không ghi nợ. |
| Chờ clearing | Ghi nợ khách hàng, chưa có kết quả thanh toán. | Đối chiếu clearing và mã tham chiếu; chuyển tiếp nếu được phép. |
| Chờ phân bổ | Tiền đến không có thông tin đủ để ghi có khách hàng. | Để suspense/unallocated; tra soát nguồn tiền. |
| Timeout/chưa rõ | Kênh mất phản hồi sau gửi lệnh. | Tra cứu mã gốc, tài khoản và bút toán; không gửi lệnh mới. |
| Lỗi bút toán | Thiếu vế Nợ/Có hoặc sai tài khoản GL. | Dừng xử lý nhánh liên quan; điều chỉnh theo thẩm quyền. |
| Sai ngày giá trị | Giao dịch có ngày giá trị không phù hợp. | Xác minh quy tắc và thực hiện điều chỉnh có căn cứ. |
| Hold hết hạn | Authorization/giữ tiền không còn hiệu lực. | Giải phóng theo quy tắc và đối chiếu số dư khả dụng. |
| Giao dịch đảo/hoàn | Return/refund chưa liên kết giao dịch gốc. | Ghép mã tham chiếu, ngày và số tiền; tránh hoàn trùng. |
| Chênh lệch ATM/quầy | Tiền thực nhận/chi khác bút toán. | Đối chiếu chứng từ, nhật ký thiết bị và quỹ. |
| Batch đối tác | Tổng file khác tổng lệnh hoặc thiếu dòng. | Kiểm tra checksum/tổng số dòng/tổng tiền và kết quả từng dòng. |
| Lãi/phí | Batch tính lặp hoặc sai biểu phí. | Kiểm tra tham số, phiên bản biểu phí và tổng hạch toán. |

Không phải mọi ngoại lệ đều phải giải quyết xong mới được khóa ngày; điều đó phụ thuộc chính sách và loại tài khoản. Tuy nhiên, không được khóa mà không phân loại, không ghi nhận tác động và không chỉ định người xử lý các khoản được phép mang sang.

## 19. Danh sách kiểm tra giao dịch trước khi khóa

Với mỗi giao dịch có khả năng ảnh hưởng ngày hiện tại, kiểm tra tối thiểu:

1. Mã giao dịch và mã yêu cầu gốc có duy nhất không?
2. Giao dịch thuộc đúng khách hàng, tài khoản, đồng tiền và sản phẩm không?
3. Người lập/người duyệt có quyền và hạn mức phù hợp tại thời điểm hành động không?
4. Lệnh có đủ điều kiện theo số dư khả dụng, khoản giữ, phong tỏa và thấu chi không?
5. Ngày giao dịch, ngày hạch toán, ngày giá trị và ngày settlement có đúng không?
6. Giao dịch đã ghi sổ chưa; nếu rồi, có đủ bút toán Nợ/Có và mã tham chiếu không?
7. Nếu đang clearing, có tài khoản đối ứng/clearing theo dõi và trạng thái phản hồi không?
8. Nếu từ chối/hủy, khoản giữ và hạn mức đã được giải phóng chưa?
9. Nếu đảo/hoàn, có liên kết giao dịch gốc và đúng số tiền/đồng tiền không?
10. Nếu timeout, đã tra cứu kết quả gốc trước khi gửi lại chưa?
11. Nếu giao dịch chờ qua ngày, ngày dự kiến xử lý và đơn vị phụ trách đã rõ chưa?
12. Nếu có phí/lãi, biểu phí/lãi suất và cách làm tròn có đúng phiên bản không?

## 20. Phân biệt retry một lệnh với hai giao dịch hợp lệ cùng ghi nợ

Trong danh sách trước khóa, có thể xuất hiện nhiều dòng giống nhau về tài khoản nguồn, tài khoản nhận và số tiền. Không thể kết luận trùng chỉ từ các trường đó.

| Tiêu chí | Retry cùng lệnh | Hai giao dịch hợp lệ độc lập |
|---|---|---|
| Ý định | Một lần yêu cầu được gửi lại do chưa nhận phản hồi. | Hai lần chuyển tiền riêng, có xác nhận/chỉ thị riêng. |
| Định danh | Cùng mã request/idempotency key và nội dung gốc. | Hai mã lệnh riêng và bằng chứng riêng. |
| Trạng thái gốc | Lần gửi sau phải truy về trạng thái của lệnh đầu. | Mỗi lệnh có trạng thái và bút toán riêng. |
| Ghi nợ | Chỉ một lần cho cùng ý định. | Có thể hai lần nếu đủ số dư/hạn mức và cả hai được chấp nhận. |
| Hạn mức | Không tiêu thụ thêm do retry. | Mỗi lệnh tiêu thụ hạn mức theo quy tắc. |
| Danh sách ngày | Một giao dịch gốc với các lần gửi lại được ghi log. | Hai dòng giao dịch độc lập. |

Ví dụ: lệnh `TRF-20261215-001` chuyển 50 triệu đã ghi nợ nhưng kênh timeout. Kênh gửi lại cùng mã; danh sách không được tạo thêm một dòng ghi nợ mới. Nếu khách hàng chủ động lập `TRF-20261215-002` chuyển thêm 50 triệu, đó là lệnh độc lập; cần kiểm tra số dư khả dụng sau lệnh đầu và ghi nhận riêng.

Không dùng mã mới để thử lại một giao dịch chưa rõ kết quả. Nếu mã kỹ thuật mới được tạo nhưng nội dung và ý định là cùng một yêu cầu, phải truy vết đến giao dịch gốc và xử lý theo cơ chế chống trùng. Ngược lại, hai chỉ thị độc lập không được gộp chỉ vì giống số tiền/người nhận.

## 21. Kiểm soát giao dịch đồng thời trên cùng tài khoản

Trước khóa ngày, nhiều kênh có thể cùng gửi lệnh trên một tài khoản. Việc kiểm tra số dư và hạn mức phải tính cả giao dịch đã ghi nợ và khoản đang giữ hợp lệ.

Ví dụ: số dư khả dụng ban đầu 300 triệu. Hai lệnh độc lập 180 triệu và 150 triệu được gửi gần như đồng thời. Nếu cả hai cùng kiểm tra snapshot 300 triệu, tổng yêu cầu 330 triệu có thể được chấp nhận sai. Sau khi lệnh thứ nhất giữ/ghi nợ 180 triệu, lệnh thứ hai chỉ còn 120 triệu khả dụng và phải bị từ chối/giảm/để chờ theo thỏa thuận. Nếu hai lệnh là retry cùng mã, chỉ một lần được tính vào số dư và hạn mức.

Danh sách trước khóa phải thể hiện số dư sau từng giao dịch theo thứ tự xử lý, khoản giữ còn hiệu lực và phần hạn mức đã dùng. Không tính mỗi lệnh độc lập trên cùng số dư đầu ngày.

## 22. Bút toán đảo, hoàn và điều chỉnh ngày

Giao dịch đã ghi sổ không được xóa khỏi danh sách chỉ vì có lỗi hoặc cần hoàn tiền. Phải tạo bút toán đảo/hoàn/điều chỉnh có tham chiếu và ngày hạch toán/ngày giá trị phù hợp.

| Loại xử lý | Cách thể hiện |
|---|---|
| Hủy trước ghi sổ | Trạng thái hủy; không có bút toán tiền, giải phóng khoản giữ nếu có. |
| Đảo toàn phần sau ghi sổ | Bút toán đối ứng toàn bộ theo giao dịch gốc; giữ lịch sử hai giao dịch. |
| Đảo một phần | Bút toán phần tiền được hoàn; số dư còn lại tiếp tục theo dõi. |
| Return từ ngân hàng nhận | Ghi nhận tiền trả về theo mã tham chiếu thanh toán và ngày thực nhận. |
| Điều chỉnh ngày giá trị | Có căn cứ sản phẩm/quy định, phê duyệt và lưu cả ngày cũ/ngày mới. |
| Bút toán thủ công | Có người lập, người duyệt, lý do, chứng từ và tài khoản đối ứng. |

Nếu điều chỉnh liên quan ngày đã khóa, áp dụng quy trình điều chỉnh ngày trước theo chính sách; không mở lại ngày cũ tùy tiện. Báo cáo ngày hiện tại phải thể hiện bút toán điều chỉnh thuộc ngày nào và ảnh hưởng kỳ nào.

## 23. Kiểm soát batch và file đối tác

File lương, thu hộ, chi hộ, thẻ, ATM hoặc clearing có thể chứa nhiều dòng. Trước khóa ngày, cần đối chiếu tổng số dòng, tổng tiền, đồng tiền, mã file và kết quả từng dòng.

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Mã file/batch | Duy nhất theo đối tác, ngày nghiệp vụ và loại file. |
| Tổng số dòng | Khớp số dòng nhận, số dòng hợp lệ, bị từ chối và đang chờ. |
| Tổng tiền | Tổng chi tiết khớp tổng control total theo quy tắc file. |
| Mã giao dịch từng dòng | Không trùng lặp ngoài trường hợp retry có thể nhận diện. |
| Tài khoản nguồn | Đúng chủ thể, trạng thái và số dư/hạn mức. |
| Kết quả từng dòng | Thành công, từ chối, chờ hoặc chưa rõ; không gán thành công toàn file khi có dòng lỗi. |
| Phí/đồng tiền | Tính đúng phí, tỷ giá, số tiền ghi nợ/ghi có. |
| Gửi lại file | Cùng mã file/batch không xử lý trùng; file điều chỉnh phải có phiên bản/tham chiếu. |

Nếu file đối tác đến lại sau timeout, phải xác định đó là bản gửi lại của cùng batch hay batch mới. Không chạy lại toàn bộ file bằng mã mới nếu một phần lệnh đã ghi sổ.

## 24. Tài khoản suspense, clearing và khoản chưa phân bổ

Các khoản chưa xác định hoặc chưa quyết toán phải được theo dõi ở tài khoản phù hợp, không tự gán vào tài khoản khách hàng để làm sạch số dư.

| Tài khoản/nhóm | Tình huống thường gặp | Kiểm soát |
|---|---|---|
| Clearing liên ngân hàng | Đã ghi nợ khách hàng nhưng settlement đang chờ. | Đối chiếu mã thanh toán, ngân hàng nhận và ngày settlement. |
| Nostro/đại lý | Khoản thu/chi qua ngân hàng đại lý. | Đối chiếu sao kê ngân hàng đại lý và giao dịch liên quan. |
| Suspense/unallocated receipt | Tiền đến thiếu thông tin người hưởng. | Giữ chờ phân bổ, tra soát nguồn tiền, không ghi có nhầm. |
| Suspense transaction error | Một phần bút toán lỗi hoặc cần điều chỉnh. | Có mã lỗi, người xử lý và bút toán xử lý tiếp. |
| ATM settlement | Chênh lệch tiền máy/clearing/ghi nợ khách hàng. | Đối chiếu nhật ký thiết bị, quỹ và file quyết toán. |

Mỗi khoản treo phải có ngày phát sinh, số tiền, đồng tiền, mã giao dịch, tuổi khoản treo, người phụ trách và thời hạn xử lý. Không để số dư suspense tồn tại qua nhiều ngày mà không có lý do/trạng thái.

## 25. Báo cáo số dư và danh sách trước khóa

Báo cáo chuẩn bị khóa ngày nên có các phần sau:

1. Ngày nghiệp vụ, múi giờ, cut-off và thời điểm snapshot.
2. Số lượng tài khoản và tổng số dư đầu ngày theo đồng tiền/sản phẩm.
3. Tổng ghi có, ghi nợ đã hạch toán và số dư cuối dự kiến.
4. Số dư khả dụng, tổng khoản giữ/phong tỏa và hạn mức thấu chi đã sử dụng.
5. Số giao dịch thành công, chờ duyệt, clearing, ngày giá trị tương lai, từ chối, hủy, đảo/hoàn và chưa rõ kết quả.
6. Danh sách giao dịch đến muộn/sau cut-off và quy tắc ngày áp dụng.
7. Tổng số dư clearing, nostro, suspense và khoản chưa phân bổ.
8. Kết quả đối chiếu subledger với GL theo đồng tiền/tài khoản.
9. Các sai lệch, số tiền, tuổi chờ, đơn vị phụ trách và trạng thái xử lý.
10. Các phê duyệt/ngoại lệ cần hoàn tất trước khóa và các khoản được phép mang sang ngày sau.

Báo cáo tổng hợp phải truy xuất được đến danh sách chi tiết. Không chỉ báo một con số “tổng giao dịch” mà không phân biệt đã ghi sổ với đang chờ.

## 26. Ví dụ tổng hợp chuẩn bị số dư trước khóa ngày

Giả định tài khoản thanh toán A có số dư sổ cái đầu ngày 500 triệu VND. Trong ngày có các sự kiện sau; bỏ qua lãi/phí và không có giao dịch khác:

| Mã | Sự kiện | Số tiền | Trạng thái tại thời điểm snapshot |
|---|---|---:|---|
| TX-01 | Khách hàng nhận tiền nội bộ | +120 triệu | Đã ghi có |
| TX-02 | Khách hàng chuyển tiền nội bộ | -80 triệu | Đã ghi nợ và tài khoản nhận đã ghi có |
| TX-03 | Chuyển liên ngân hàng | -60 triệu | Đã ghi nợ khách hàng; clearing đang chờ settlement |
| TX-04 | Authorization thẻ | Giữ 30 triệu | Chưa ghi sổ cuối cùng; hold còn hiệu lực |
| TX-05 | Lệnh chuyển tiền chờ phê duyệt | 40 triệu | Chưa ghi nợ; theo chính sách chưa reserve số dư |
| TX-06 | Khách hàng gửi lại TX-02 cùng mã gốc | 80 triệu | Retry; không tạo bút toán mới |
| TX-07 | Lệnh chuyển tiền độc lập khác | -50 triệu | Đã ghi nợ và ghi có theo giao dịch riêng |

### 26.1. Tính số dư sổ cái

Chỉ tính bút toán đã ghi sổ:

\[
500 + 120 - 80 - 60 - 50 = 430\text{ triệu VND}
\]

TX-04 là khoản giữ, TX-05 mới chờ phê duyệt và TX-06 là retry cùng mã nên không tạo thêm bút toán. Số dư sổ cái cuối tại snapshot là 430 triệu VND.

### 26.2. Tính số dư khả dụng

Giả định khoản giữ thẻ TX-04 chưa được trừ trong số dư khả dụng nguồn và không có khoản giữ/phong tỏa khác:

\[
430 - 30 = 400\text{ triệu VND}
\]

TX-03 đã ghi nợ khách hàng nên đã nằm trong số dư sổ cái, dù clearing chưa settlement. TX-05 chưa reserve nên không trừ vào số dư khả dụng theo giả định. Nếu chính sách giữ tiền cho lệnh chờ phê duyệt, phải trừ khoản giữ tương ứng; không vừa trừ trong available balance nguồn vừa trừ lần nữa.

### 26.3. Danh sách cần mang sang hoặc tra soát

| Mã | Phân loại | Xử lý |
|---|---|---|
| TX-03 | Đã ghi nợ, clearing chờ | Theo dõi tài khoản clearing và settlement; không gửi lại lệnh bằng mã mới. |
| TX-04 | Authorization/hold | Mang khoản giữ sang ngày sau nếu còn hiệu lực; giải phóng khi reversal/expiry/clearing theo quy tắc. |
| TX-05 | Chờ phê duyệt | Không ghi sổ; giữ danh sách chờ và xử lý theo thời hạn lệnh. |
| TX-06 | Retry TX-02 | Liên kết TX-02; không ghi nợ lần hai, không tăng tổng giao dịch. |
| TX-07 | Lệnh độc lập | Giữ bút toán riêng; đã tính vào số dư sổ cái. |

Đối chiếu TX-02 và TX-06 phải cho thấy một giao dịch ghi nợ 80 triệu, không phải 160 triệu. TX-07 vẫn là giao dịch riêng dù cùng tài khoản nguồn và có thể cùng người nhận.

## 27. Kiểm soát giao dịch đến muộn và điều chỉnh sau cut-off

Giao dịch đến muộn có thể là thông điệp được gửi trước cut-off nhưng nhận sau, file đối tác gửi chậm, giao dịch ngoại tuyến hoặc bút toán điều chỉnh. Cần xác định ngày thuộc về nó theo quy tắc cụ thể.

| Tình huống | Cách xử lý |
|---|---|
| Thông điệp đến muộn nhưng có bằng chứng đã tiếp nhận trước cut-off | Kiểm tra quy tắc kênh; có thể hạch toán ngày hiện tại hoặc ngày kế tiếp theo chính sách. |
| File đối tác đến sau cut-off | Đối chiếu ngày file, ngày giá trị và thỏa thuận; không mặc định lùi ngày. |
| Giao dịch ngoại tuyến gửi lên sau | Dùng quy tắc sản phẩm/mạng lưới; giữ mã gốc và ngày thực hiện. |
| Bút toán điều chỉnh ngày cũ | Cần phê duyệt và quy trình back-value; lưu ảnh hưởng báo cáo/kỳ đã khóa. |
| Tiền đến có ngày giá trị khác ngày nhận | Ghi nhận theo quy tắc value date và báo cáo rõ. |

Không sửa ngày hạch toán để làm số liệu ngày cũ khớp mà không có căn cứ. Nếu cần back-value, phải nêu rõ ảnh hưởng lãi, phí, hạn mức, báo cáo và đối soát.

## 28. Điều kiện sẵn sàng khóa ngày

Một ngày nghiệp vụ chỉ được đưa sang bước khóa khi các kiểm soát bắt buộc đã hoàn tất hoặc ngoại lệ được chấp thuận mang sang theo chính sách.

| Nhóm kiểm soát | Điều kiện sẵn sàng |
|---|---|
| Ngày nghiệp vụ | Ngày, múi giờ, lịch và cut-off đã xác nhận. |
| Snapshot số dư | Số dư đầu ngày và số dư kiểm soát có nguồn, thời điểm và phiên bản. |
| Giao dịch đã ghi sổ | Tổng ghi nợ/ghi có có bút toán và tham chiếu; không thiếu vế. |
| Giao dịch chờ | Được phân loại, có số tiền, trạng thái, người xử lý và ngày dự kiến tiếp theo. |
| Hold/phong tỏa | Tổng hold khớp sổ theo dõi; khoản hết hạn được xử lý đúng. |
| Clearing/suspense | Có đối chiếu, tuổi khoản treo, đơn vị phụ trách và kế hoạch xử lý. |
| Lãi/phí | Batch đã chạy đúng kỳ/tham số; không ghi nhận lặp. |
| Hạn mức/quyền | Lệnh đã xử lý theo đúng quyền, hạn mức và phê duyệt. |
| Đối chiếu GL | Subledger và GL khớp hoặc chênh lệch có phê duyệt/owner theo chính sách. |
| Retry/trùng | Đã nhận diện retry cùng mã; hai lệnh độc lập được giữ riêng. |
| Giao dịch chưa rõ | Không bị kết luận thành công/thất bại tùy tiện; có tra soát và owner. |
| Phê duyệt khóa | Người có thẩm quyền xác nhận báo cáo và ngoại lệ được mang sang. |

Không nên đặt điều kiện “không còn bất kỳ giao dịch chờ nào” nếu mô hình thanh toán cho phép clearing qua ngày. Điều kiện đúng là mọi giao dịch chờ phải được nhận diện, ghi nhận đúng tài khoản/trạng thái và có trách nhiệm xử lý; các khoản không được phép mang sang phải được giải quyết trước khóa.

## 29. Tải cao, độ trễ và tính đúng của số dư trước khóa

Cuối ngày thường có lượng lớn giao dịch từ Mobile/Internet Banking, ATM, thẻ, quầy, file doanh nghiệp, thu nợ và clearing. Khi nhiều lệnh cùng tác động một tài khoản hoặc một tài khoản GL, số dư và trạng thái phải được cập nhật nhất quán.

Yêu cầu nghiệp vụ cần bảo đảm:

- Mỗi giao dịch có mã gốc duy nhất và liên kết được mọi lần retry, trạng thái, bút toán và phản hồi đối tác.
- Snapshot số dư có thời điểm chụp, ngày nghiệp vụ và phiên bản; báo cáo phải nêu rõ dữ liệu nào đến sau snapshot.
- Giao dịch ghi nợ/ghi có hai vế phải khớp theo mã giao dịch và đồng tiền; không để một vế được tính vào số dư cuối trong khi vế đối ứng bị mất mà không có tài khoản treo.
- Nhiều lệnh độc lập cùng tài khoản phải kiểm tra số dư/hạn mức sau các lệnh đã ghi nợ hoặc đang giữ hợp lệ.
- Retry cùng mã không tạo thêm bút toán, phí, khoản giữ hoặc tiêu thụ hạn mức.
- Giao dịch chờ clearing được đối chiếu với tài khoản clearing/nostro và không bị coi là settlement hoàn tất.
- Batch được xử lý theo mã file/phiên bản; gửi lại file không tạo lại các dòng đã ghi sổ.
- Hold và phong tỏa được tính đúng một lần trong available balance; thay đổi hold có dấu thời gian và lý do.
- Mục tiêu p95/p99 cần được quy định cho truy vấn số dư, ghi sổ, cập nhật trạng thái, đối chiếu GL và xuất danh sách trước khóa.
- Nếu trạng thái giao dịch chưa rõ do timeout, tra cứu mã gốc, sổ tài khoản, clearing và phản hồi trước khi thử lại.
- Khi số dư hoặc tổng GL chưa khớp, khóa nhánh liên quan/ghi nhận ngoại lệ; không điều chỉnh thủ công không căn cứ để ép khớp.
- Báo cáo phải thể hiện số liệu tại snapshot và các giao dịch đến muộn sau snapshot, tránh tạo ấn tượng số dư là thời gian thực khi chưa phải.

Ví dụ: tài khoản có 200 triệu khả dụng tại snapshot. Hai giao dịch độc lập 120 triệu và 100 triệu đến đồng thời. Chỉ một lệnh có thể được chấp nhận toàn phần nếu không có thấu chi; lệnh còn lại phải thấy số dư sau giao dịch đầu. Nếu một lệnh là retry cùng mã của lệnh 120 triệu, nó không được tính như một yêu cầu 120 triệu mới.

## 30. Giao dịch chưa rõ kết quả và đối soát cuối ngày

Trước khi khóa, đối soát phải nối được danh sách giao dịch với số dư tài khoản, sổ phụ, GL và tài khoản thanh toán trung gian.

Đối chiếu tối thiểu:

1. Ngày nghiệp vụ, múi giờ, cut-off và snapshot số dư.
2. Số dư đầu ngày, tổng ghi nợ/ghi có đã hạch toán và số dư cuối ngày từng tài khoản.
3. Số dư khả dụng, hold, phong tỏa và thấu chi còn khả dụng.
4. Danh sách giao dịch theo trạng thái và ngày hạch toán/ngày giá trị.
5. Các giao dịch nội bộ có đủ hai vế Nợ/Có.
6. Giao dịch liên ngân hàng, clearing, settlement và nostro.
7. Authorization, reversal, clearing file, refund và chargeback của thẻ.
8. File batch/đối tác: mã file, số dòng, tổng tiền và kết quả từng dòng.
9. Lệnh định kỳ, thu nợ, tiền gửi đáo hạn, lãi và phí.
10. Tài khoản suspense/unallocated và tuổi khoản treo.
11. Giao dịch đến muộn, back-value, điều chỉnh và bút toán đảo/hoàn.
12. Retry cùng mã và các giao dịch độc lập có chỉ thị riêng.
13. Tổng subledger theo đồng tiền so với GL và các tài khoản kiểm soát.
14. Chênh lệch, người phụ trách, thời hạn và phê duyệt mang sang ngày sau.

Sai lệch cần phát hiện:

- Giao dịch được tính vào số dư sổ cái dù mới tiếp nhận/chờ duyệt/authorization.
- Giao dịch đã ghi nợ nhưng thiếu vế ghi có/clearing hoặc không có trạng thái đối ứng.
- Một lệnh retry bị ghi nợ hai lần.
- Hai lệnh hợp lệ độc lập bị gộp hoặc bỏ sót một lệnh.
- Hold bị trừ hai lần trong số dư khả dụng hoặc không được giải phóng khi hết hiệu lực.
- Giao dịch sau cut-off bị gán nhầm ngày nghiệp vụ/ngày giá trị.
- Giao dịch đến muộn bị hạch toán lùi ngày không có phê duyệt.
- File đối tác gửi lại tạo bút toán lặp.
- Tổng sổ phụ không khớp GL hoặc clearing không khớp settlement.
- Tiền đến chưa phân bổ bị ghi có nhầm khách hàng.
- Lãi/phí được tính hoặc ghi sổ hai lần khi batch chạy lại.
- Giao dịch chưa rõ kết quả bị báo thành công/thất bại mà không có bằng chứng.

Nếu trạng thái chưa rõ, giữ ở danh sách tra soát và đối chiếu mã gốc, tài khoản, clearing, ngày giá trị và bút toán. Không gửi lệnh mới bằng mã khác chỉ vì phản hồi chậm. Nếu cần điều chỉnh, phải tạo bút toán có tham chiếu, người duyệt và lý do.

## 31. Ngoại lệ nghiệp vụ thường gặp

| Ngoại lệ | Kiểm tra | Kết quả cần bảo đảm |
|---|---|---|
| Kênh hoạt động sau cut-off | Thời điểm nhận, loại giao dịch và lịch thanh toán. | Gán đúng ngày nghiệp vụ; thông báo rõ trạng thái tiếp nhận/chờ. |
| Giao dịch đã ghi nợ, clearing chưa settlement | Mã tham chiếu, tài khoản clearing và phản hồi. | Theo dõi qua ngày; không coi đã hoàn tất thanh toán. |
| Authorization còn hiệu lực | Mã hold, số tiền và hạn hết hiệu lực. | Mang đúng khoản giữ sang ngày sau hoặc giải phóng khi đủ điều kiện. |
| Lệnh chờ phê duyệt | Người duyệt, thời hạn và số dư/hạn mức giữ. | Không ghi nợ khi chưa đủ duyệt; có owner. |
| Tiền đến thiếu thông tin | Tài khoản nhận, nguồn tiền và mã thanh toán. | Ghi nhận suspense/unallocated, không tự phân bổ. |
| Giao dịch hai vế lệch nhau | Mã bút toán, Nợ/Có và tài khoản đối ứng. | Dừng/tra soát nhánh lỗi; không đánh dấu hoàn tất. |
| File đối tác gửi lại | Mã file, phiên bản, dòng đã xử lý. | Không tạo bút toán lặp; chỉ xử lý dòng mới hợp lệ. |
| Batch lãi/phí chạy lại | Kỳ tính, tài khoản, phiên bản tham số và mã batch. | Không ghi nhận lãi/phí hai lần. |
| Điều chỉnh ngày giá trị | Căn cứ, người duyệt và tác động lãi/hạn mức. | Lưu ngày cũ/mới và bút toán điều chỉnh. |
| Hai lệnh cùng tài khoản đến đồng thời | Mã lệnh, xác nhận riêng, số dư/hạn mức sau từng lệnh. | Kiểm tra tuần tự; không vượt số dư. |
| Retry cùng lệnh sau timeout | Mã gốc/idempotency key và trạng thái sổ. | Một lần ghi nợ; trả trạng thái giao dịch gốc. |
| Lệnh bị hủy sau khi giữ tiền | Trạng thái hủy và hold liên quan. | Giải phóng hold/hạn mức đúng thời điểm; không tạo bút toán tiền nếu chưa ghi sổ. |
| Chênh lệch ATM | Nhật ký máy, tiền thực chi/nhận và clearing. | Ghi nhận ngoại lệ và xử lý theo chứng cứ. |
| Subledger lệch GL | Tài khoản kiểm soát, đồng tiền, bút toán treo và batch. | Có nguyên nhân, owner và phê duyệt; không bù trừ tùy tiện. |

## 32. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận bước chuẩn bị trước khóa ngày tạo được số dư kiểm soát và danh sách giao dịch đúng trạng thái, đúng ngày và có thể đối soát.

| Mã | Điều kiện kiểm tra | Kết quả được chấp nhận |
|---|---|---|
| AC-01 | Xác định ngày nghiệp vụ. | Đúng múi giờ, lịch ngân hàng, ngày nghỉ và thời điểm mở ngày. |
| AC-02 | Áp dụng cut-off theo kênh/sản phẩm. | Giao dịch trước/sau cut-off được phân loại theo quy tắc; lưu thời điểm tiếp nhận. |
| AC-03 | Phân biệt ngày giao dịch/posting/value/settlement. | Mỗi mốc được lưu riêng; không tự đồng nhất các ngày. |
| AC-04 | Chụp số dư đầu ngày. | Có số dư sổ cái/khả dụng, hold, phong tỏa, thấu chi, timestamp và nguồn. |
| AC-05 | Tính số dư sổ cái cuối ngày. | Khớp số dư đầu ngày + ghi có - ghi nợ + điều chỉnh hợp lệ. |
| AC-06 | Tính số dư khả dụng. | Trừ đúng hold/phong tỏa/reservation; không trừ một khoản hai lần. |
| AC-07 | Lập danh sách giao dịch. | Mỗi dòng có mã, tài khoản, số tiền, đồng tiền, kênh, ngày và trạng thái. |
| AC-08 | Giao dịch chờ duyệt. | Không ghi sổ trước điều kiện; có người xử lý và thời hạn. |
| AC-09 | Giao dịch clearing. | Có tài khoản clearing/đối ứng và trạng thái settlement; không báo hoàn tất sớm. |
| AC-10 | Giao dịch ngày giá trị tương lai. | Đưa vào danh sách tương lai; không ghi sổ ngày hiện tại trái quy tắc. |
| AC-11 | Authorization/hold. | Phân biệt khoản giữ với bút toán; giải phóng đúng hạn/tham chiếu. |
| AC-12 | Lệnh định kỳ/thu nợ/đáo hạn. | Kiểm tra quyền, số dư, hạn mức, ngày đến hạn và kết quả thực tế. |
| AC-13 | Batch lãi/phí. | Dùng đúng kỳ/tham số/biểu phí; chạy lại không ghi nhận trùng. |
| AC-14 | Bút toán nội bộ. | Hai vế Nợ/Có khớp mã giao dịch, số tiền và đồng tiền. |
| AC-15 | Đối chiếu subledger với GL. | Khớp theo tài khoản/đồng tiền hoặc có ngoại lệ được giao owner/phê duyệt. |
| AC-16 | Clearing/nostro/suspense. | Có số dư, tuổi khoản treo, mã tham chiếu và người xử lý. |
| AC-17 | Giao dịch đến muộn/back-value. | Có căn cứ, phê duyệt và lưu ngày cũ/ngày mới; tác động lãi được xử lý. |
| AC-18 | Retry cùng lệnh. | Chỉ một lần ghi nợ/ghi có/phí/hold; retry trả trạng thái gốc. |
| AC-19 | Hai giao dịch độc lập cùng tài khoản. | Hai mã/chỉ thị riêng; kiểm tra số dư/hạn mức sau giao dịch trước. |
| AC-20 | Timeout/chưa rõ kết quả. | Tra cứu mã gốc, sổ tài khoản, clearing và phản hồi trước khi gửi lại. |
| AC-21 | File/batch đối tác gửi lại. | Nhận diện cùng batch/phiên bản; không xử lý trùng các dòng đã ghi sổ. |
| AC-22 | Danh sách ngoại lệ trước khóa. | Có trạng thái, số tiền, ảnh hưởng số dư, owner, SLA và quyết định mang sang. |
| AC-23 | Tải cao cuối ngày. | Độ trễ p95/p99 đạt mục tiêu; số dư và hạn mức không dùng snapshot cũ để chấp nhận vượt. |
| AC-24 | Báo cáo sẵn sàng khóa. | Tổng hợp số dư, giao dịch, hold, clearing, GL, suspense và ngoại lệ có thể truy xuất chi tiết. |
| AC-25 | Phê duyệt chuyển sang khóa ngày. | Người có thẩm quyền xác nhận các kiểm soát bắt buộc và ngoại lệ được phép mang sang. |

Ngày nghiệp vụ chỉ sẵn sàng khóa khi số dư đầu ngày, biến động ghi sổ, khoản giữ, danh sách giao dịch chờ và tài khoản đối ứng đã được đối chiếu theo cùng mốc thời gian; mọi giao dịch chưa hoàn tất được phân loại và giao người xử lý; chênh lệch subledger/GL, clearing hoặc suspense có nguyên nhân và quyết định xử lý. Giao dịch retry cùng mã chỉ được tính một lần, còn hai lệnh độc lập phải được ghi nhận riêng trên số dư sau giao dịch trước. Khi kết quả chưa rõ, phải tra cứu mã gốc, ngày giá trị, tài khoản nguồn/đích, clearing và bút toán trước khi gửi lại hoặc chuyển ngày.
