# Thực hành khôi phục lô chi lương sau một lần gửi chưa rõ kết quả

Khi doanh nghiệp gửi lô chi lương, ngân hàng có thể đã tiếp nhận và xử lý một phần hoặc toàn bộ lệnh nhưng kênh gửi không nhận được phản hồi cuối cùng. Người vận hành nhìn thấy timeout, trong khi tài khoản doanh nghiệp có thể đã bị ghi Nợ và một số nhân viên đã được ghi Có. Nếu gửi lại toàn bộ tệp chỉ vì không nhận được phản hồi, ngân hàng có thể trả lương hai lần. Nếu coi timeout là thất bại và hoàn lại toàn bộ tiền, ngân hàng có thể hoàn tiền cho doanh nghiệp trong khi nhân viên đã nhận lương.

Bài học này thuộc module **BUSINESS_DOMAIN_BANKING**, chương **Lệnh theo lịch và theo lô**. Nội dung hướng dẫn khôi phục lô chi lương sau một lần gửi chưa rõ kết quả bằng cách đối chiếu mã lô, từng khoản chi, bút toán, khoản giữ, tài khoản nguồn, tài khoản thụ hưởng và tài khoản trung gian. Trọng tâm là quyết định khoản nào đã hoàn tất, khoản nào bị từ chối, khoản nào chưa rõ kết quả và khoản nào có thể phục hồi an toàn. Ví dụ số liệu dưới đây là tình huống minh họa độc lập vì không có bộ dữ liệu thực hành bổ sung được giao.

## 1. Tình huống nghiệp vụ

Doanh nghiệp ABC lập lô chi lương tháng 11/2026 cho 5 nhân viên, nguồn tiền từ tài khoản thanh toán doanh nghiệp tại ngân hàng. Lô được gửi qua kênh ngân hàng điện tử vào ngày làm việc theo lịch đã đăng ký.

| Mã khoản | Người thụ hưởng | Tài khoản nhận | Số tiền |
|---|---|---|---:|
| PAY-001 | Nhân viên A | TK-A | 12.500.000 VND |
| PAY-002 | Nhân viên B | TK-B | 9.800.000 VND |
| PAY-003 | Nhân viên C | TK-C | 8.250.000 VND |
| PAY-004 | Nhân viên D | TK-D | 7.450.000 VND |
| PAY-005 | Nhân viên E | TK-E | 6.000.000 VND |
| **Tổng** | **5 nhân viên** |  | **44.000.000 VND** |

Thông tin lô:

| Trường | Giá trị minh họa |
|---|---|
| Mã lô | SAL-2026-11-ABC-01 |
| Kỳ lương | Tháng 11/2026 |
| Tài khoản nguồn | TK-ABC |
| Số khoản chi | 5 |
| Tổng số tiền | 44.000.000 VND |
| Ngày thực hiện dự kiến | 30/11/2026 |
| Người lập | Maker-01 |
| Người duyệt | Approver-02 |
| Trạng thái sau khi gửi | Chưa rõ kết quả do kênh timeout |

Sau khi gửi, kênh không nhận được phản hồi cuối. Tra soát ban đầu thu được trạng thái minh họa:

| Mã khoản | Kết quả tìm thấy ban đầu | Số tiền | Cách phân loại ban đầu |
|---|---|---:|---|
| PAY-001 | Có bút toán ghi Có TK-A | 12.500.000 VND | Đã ghi Có |
| PAY-002 | Có bút toán ghi Có TK-B | 9.800.000 VND | Đã ghi Có |
| PAY-003 | Bị từ chối; chưa ghi Có TK-C | 8.250.000 VND | Bị từ chối |
| PAY-004 | Chưa có kết quả cuối; khoản tiền còn ở trạng thái chờ đối soát | 7.450.000 VND | Chưa rõ kết quả |
| PAY-005 | Có bút toán ghi Có TK-E | 6.000.000 VND | Đã ghi Có |

Tổng số tiền đã ghi Có cho nhân viên là 28.300.000 VND. Khoản bị từ chối là 8.250.000 VND. Khoản chưa rõ kết quả là 7.450.000 VND. Tổng ba nhóm vẫn bằng tổng lô:

\[
28.300.000 + 8.250.000 + 7.450.000
= 44.000.000\text{ VND}
\]

Để minh họa sổ sách, giả định sản phẩm chi lương của ngân hàng ghi Nợ tổng tiền lô vào tài khoản doanh nghiệp khi lô được chấp nhận xử lý, sau đó phân bổ sang tài khoản nhân viên qua tài khoản trung gian chi lương. Mô hình thực tế có thể ghi Nợ theo từng khoản hoặc theo cách khác; khi vận hành phải dùng đúng mô hình ghi sổ đã được ngân hàng phê duyệt.

## 2. Phân biệt lệnh theo lịch, lệnh theo lô và từng khoản chi

Lệnh theo lịch xác định **khi nào** ngân hàng được phép thực hiện. Lệnh theo lô xác định **một tập hợp khoản chi** được gửi và quản lý cùng nhau. Từng khoản chi xác định **ai nhận bao nhiêu tiền**. Ba cấp này có quan hệ nhưng không có cùng trạng thái.

| Cấp nghiệp vụ | Ví dụ | Dữ liệu cần kiểm soát |
|---|---|---|
| Lịch chi lương | Chi lương ngày làm việc cuối tháng | Ngày thực hiện, lịch nghỉ, giờ chốt, trạng thái kích hoạt/hủy |
| Phiên thực hiện lịch | Lần chạy lịch tháng 11/2026 | Mã phiên, kỳ lương, lần chạy, thời điểm bắt đầu/kết thúc |
| Lô chi lương | SAL-2026-11-ABC-01 | Mã lô, tài khoản nguồn, tổng số khoản, tổng số tiền, người lập/duyệt |
| Khoản chi | PAY-001 đến PAY-005 | Mã khoản, người nhận, tài khoản nhận, số tiền, trạng thái ghi sổ |
| Bút toán | JRN-SAL-001 | Mã bút toán, tài khoản Nợ/Có, số tiền, thời điểm ghi sổ và tham chiếu |

Một lịch chi lương có thể tạo nhiều phiên theo từng kỳ. Một phiên có thể có một hoặc nhiều lô nếu doanh nghiệp chia theo đơn vị, loại tiền hoặc nhóm nhân viên. Một lô có nhiều khoản chi. Vì vậy, trạng thái “lịch đã chạy” không chứng minh mọi khoản đã được ghi Có; trạng thái “lô đã tiếp nhận” cũng không chứng minh tất cả nhân viên đã nhận tiền.

### Phân biệt trạng thái lịch và trạng thái lô

| Trạng thái lịch | Ý nghĩa | Trạng thái lô có thể gặp |
|---|---|---|
| Đã lập lịch | Có lịch dự kiến trong tương lai | Chưa tạo lô thực hiện |
| Đến giờ chạy | Đã đến thời điểm theo lịch | Đang tạo/kiểm tra lô |
| Đang thực hiện | Phiên chạy đang xử lý | Chờ duyệt, đang gửi, đang ghi sổ |
| Đã chạy | Phiên lịch đã khởi động hoặc hoàn tất theo định nghĩa sản phẩm | Có thể có lô thành công, lỗi hoặc chưa rõ kết quả |
| Tạm dừng | Không tiếp tục tạo phiên mới | Lô đã gửi trước đó vẫn phải được đối soát |
| Đã hủy lịch | Không còn lần chạy tương lai theo lịch | Không tự động hủy lô đã được gửi hoặc đã ghi sổ |

Hủy lịch định kỳ chỉ ngăn lần thực hiện tiếp theo. Muốn hủy một lô đã được tạo, phải xử lý trạng thái của lô và từng khoản chi theo mốc ghi Nợ/ghi Có.

## 3. Dữ liệu kiểm soát của một lô chi lương

Trước khi gửi và khi khôi phục, ngân hàng phải có khả năng tái lập đúng nội dung đã được doanh nghiệp phê duyệt.

| Nhóm dữ liệu | Trường quan trọng | Mục đích kiểm soát |
|---|---|---|
| Định danh lô | Mã lô, mã phiên lịch, kỳ lương, lần chạy | Phân biệt lô gốc với lần gửi lại hoặc lô mới |
| Tài khoản nguồn | Chủ tài khoản, số tài khoản, loại tiền | Xác định đúng doanh nghiệp chịu ghi Nợ |
| Tổng kiểm soát | Số khoản, tổng tiền, loại tiền | Phát hiện thiếu/thừa dòng hoặc sai tổng |
| Từng khoản | Mã khoản, người nhận, tài khoản nhận, số tiền | Tra soát và phục hồi riêng từng khoản |
| Thời gian | Ngày thực hiện, ngày giá trị, thời điểm tiếp nhận và ghi sổ | Xác định khoản đã qua cut-off hoặc đã có hiệu lực chưa |
| Quyền | Người lập, người duyệt, cấp duyệt và hạn mức | Xác nhận lô được phê duyệt đúng thẩm quyền |
| Trạng thái tiền | Hold, ghi Nợ, clearing, ghi Có, hoàn trả | Xác định tiền đang nằm ở đâu |
| Tham chiếu | Mã giao dịch, mã end-to-end, mã bút toán, mã đối soát | Liên kết yêu cầu, khoản chi và journal |
| Nội dung chi | Lương, thưởng, phụ cấp, tạm ứng hoặc khoản khác | Xác định đúng loại nghĩa vụ và kỳ chi |

Mã lô cần duy nhất trong phạm vi khách hàng/kỳ hoặc phạm vi quy định của ngân hàng. Mỗi khoản chi cần mã định danh ổn định xuyên suốt từ tệp lương, lệnh thanh toán, bút toán đến sao kê người nhận. Nếu một khoản được gửi lại, mã khoản gốc phải được giữ để ngân hàng tra cứu kết quả đã có.

### Tổng kiểm soát

Trước khi xử lý, tổng tiền trong tệp phải bằng tổng các khoản chi:

\[
\text{Tổng lô} = \sum_{i=1}^{n}\text{Số tiền khoản chi}_i
\]

Ví dụ lô trên có 5 khoản và tổng 44.000.000 VND. Nếu phần tiêu đề tệp ghi 44.000.000 VND nhưng tổng dòng chi là 43.500.000 VND, ngân hàng phải giữ lô để xác minh. Không tự sửa tổng hoặc tự tăng một khoản chi để khớp.

Ngoài tổng tiền, phải kiểm tra số lượng dòng, loại tiền, tài khoản nguồn, kỳ lương và các khoản trùng mã. Một tệp có tổng tiền đúng vẫn có thể sai nếu một nhân viên bị lặp hai dòng và một nhân viên khác bị bỏ sót.

## 4. Kiểm tra điều kiện trước khi thực hiện lô

Lô chi lương phải được kiểm tra theo điều kiện của tài khoản doanh nghiệp, sản phẩm chi lương và thỏa thuận sử dụng dịch vụ.

### Số dư và hạn mức

Cần xác định:

- Số dư sổ cái tài khoản nguồn.
- Các khoản giữ, phong tỏa hoặc nghĩa vụ đang chờ.
- Số dư khả dụng trước khi nhận lô.
- Tổng tiền lô và phí nếu có.
- Hạn mức giao dịch một lần, hạn mức ngày và hạn mức theo kênh.
- Hạn mức theo số lượng khoản chi hoặc theo nhóm người nhận nếu sản phẩm quy định.
- Các khoản chi khác đang cạnh tranh số dư trên cùng tài khoản.

Ví dụ, tài khoản doanh nghiệp có số dư sổ cái 80.000.000 VND, khoản giữ khác 10.000.000 VND, số dư khả dụng 70.000.000 VND. Lô chi lương là 44.000.000 VND và phí giả định 100.000 VND. Nếu không có giới hạn khác, số dư khả dụng sau khi dành tiền cho lô là 25.900.000 VND. Việc kiểm tra phải tính cả phí và khoản giữ khác, không chỉ so sánh tổng lô với số dư sổ cái.

### Quyền lập và phê duyệt

| Vai trò | Quyền nghiệp vụ |
|---|---|
| Người lập lô | Tạo lô, nhập tệp, xem lỗi kiểm tra và gửi yêu cầu duyệt |
| Người duyệt | Xác nhận kỳ lương, tổng tiền, số lượng khoản và tài khoản nguồn |
| Người phê duyệt bổ sung | Duyệt khi tổng lô hoặc khoản chi vượt ngưỡng |
| Người vận hành ngân hàng | Kiểm tra trạng thái, xử lý lỗi và tra soát theo phân quyền |
| Kiểm soát viên | Kiểm tra ngoại lệ, bút toán điều chỉnh và kết quả đối soát |

Người lập không tự phê duyệt lô nếu chính sách yêu cầu phân tách maker-checker. Khi sửa tệp sau phê duyệt, nội dung thay đổi có thể làm mất hiệu lực phê duyệt trước đó và cần duyệt lại. Không được giữ trạng thái “đã duyệt” cho một tổng tiền hoặc danh sách người nhận đã thay đổi mà không có căn cứ.

### Lịch thực hiện và cut-off

Với lô theo lịch, cần kiểm tra ngày dự kiến có phải ngày làm việc, giờ cut-off, múi giờ áp dụng, ngày giá trị và quy tắc dời lịch khi rơi vào ngày nghỉ. Nếu ngày trả lương trùng ngày nghỉ, hệ thống phải áp dụng đúng điều khoản đã đăng ký, ví dụ chạy trước ngày nghỉ hoặc vào ngày làm việc tiếp theo. Không tự dời lịch nếu lựa chọn ảnh hưởng ngày trả lương và chưa được doanh nghiệp chấp thuận.

Nếu lô đến sau cut-off, cần xác định có thể xử lý trong ngày, chuyển sang ngày giá trị kế tiếp hay phải xin phê duyệt ngoại lệ. Ngày tạo lệnh không nhất thiết là ngày ghi Có nhân viên.

## 5. Vòng đời thực hiện và trạng thái từng khoản

Trạng thái lô là tổng hợp từ trạng thái từng khoản và trạng thái tài chính. Một lô có thể thành công một phần. Không nên chỉ dùng một cờ thành công/thất bại cho toàn bộ lô nếu từng khoản có kết quả khác nhau.

### Trạng thái lô tham khảo

| Trạng thái | Ý nghĩa | Hành động phù hợp |
|---|---|---|
| Nháp | Chưa gửi duyệt | Sửa/xóa theo quyền |
| Chờ duyệt | Đã lập, chưa đủ phê duyệt | Duyệt hoặc từ chối |
| Đã duyệt | Đủ quyền để thực hiện | Kiểm tra số dư, hạn mức và lịch |
| Đã tiếp nhận | Ngân hàng nhận lô | Theo dõi kiểm tra và xử lý |
| Đang thực hiện | Các khoản đang được xử lý | Theo dõi kết quả từng khoản |
| Thành công toàn bộ | Tất cả khoản đạt trạng thái cuối thành công | Đối soát và đóng lô |
| Thành công một phần | Có khoản thành công và có khoản lỗi/chưa rõ | Đối soát theo từng khoản |
| Bị từ chối toàn bộ | Lô không được thực hiện | Xác định tiền đã bị giữ/ghi Nợ chưa |
| Chưa rõ kết quả | Chưa xác định kết quả gửi hoặc ghi sổ | Tra cứu lô gốc; không gửi lại toàn bộ |
| Đang phục hồi | Đang xử lý các khoản lỗi hoặc chưa rõ đã được xác minh | Chỉ phục hồi khoản đủ điều kiện |
| Đã phục hồi | Các khoản đủ điều kiện đã được xử lý và đối soát | Đóng lô hoặc đóng phiên phục hồi |
| Đã hủy | Lô bị hủy hợp lệ trước hoặc trong phạm vi có thể dừng | Xác nhận hold/clearing và từng khoản |

### Trạng thái từng khoản chi

| Trạng thái khoản | Ý nghĩa tài chính | Có thể gửi lại không? |
|---|---|---|
| Chưa xử lý | Chưa có bút toán/hold cho khoản | Có thể thực hiện nếu lô còn hiệu lực và đủ duyệt |
| Đã giữ tiền | Số dư khả dụng nguồn giảm, chưa ghi Nợ sổ cái | Chỉ sau khi xác nhận khoản giữ và trạng thái gốc |
| Đã ghi Nợ nguồn | Tài khoản doanh nghiệp đã giảm | Không gửi lại trước khi xác định clearing/ghi Có |
| Đang chờ clearing | Tiền đã rời nguồn hoặc được phân bổ nhưng chưa có kết quả đích | Chưa; phải tra soát |
| Đã ghi Có thụ hưởng | Tài khoản nhân viên tăng | Không gửi lại |
| Bị từ chối trước ghi Nợ | Chưa có tác động tiền gốc hoặc chỉ có hold | Có thể phục hồi sau khi sửa nguyên nhân và đủ duyệt |
| Bị từ chối sau ghi Nợ | Nguồn đã giảm, đích chưa tăng; tiền có thể ở clearing | Chỉ sau khi xác nhận và hoàn lại/tiếp tục từ tiền clearing |
| Chưa rõ kết quả | Chưa xác định có ghi Có hay không | Không gửi lại |
| Đã hoàn tiền về nguồn | Tiền đã được ghi Có lại tài khoản doanh nghiệp | Có thể tạo phiên phục hồi mới sau phê duyệt |
| Đang hoàn trả | Có yêu cầu trả lại nhưng chưa hoàn tất | Không gửi khoản thay thế khi chưa xác định kết quả |

Lô chỉ được đánh dấu thành công toàn bộ khi tất cả khoản chi đã có kết quả cuối và số dư clearing liên quan đã được giải thích. Nếu một khoản vẫn chưa rõ kết quả, lô phải giữ trạng thái thành công một phần/chưa rõ theo quy tắc sản phẩm.

## 6. Xử lý timeout sau khi gửi lô

Timeout chỉ cho biết kênh chưa nhận được phản hồi đúng hạn. Nó không chứng minh ngân hàng chưa nhận lô, chưa ghi Nợ nguồn hoặc chưa ghi Có người nhận.

### Việc cần làm ngay

1. Giữ mã lô gốc, mã phiên lịch, kỳ lương và khóa chống gửi trùng.
2. Không tạo lô mới với cùng nội dung chỉ để thử lại.
3. Tra cứu trạng thái tiếp nhận của ngân hàng theo mã lô và thời điểm gửi.
4. Kiểm tra số dư sổ cái và số dư khả dụng của tài khoản nguồn.
5. Kiểm tra mã hold, bút toán ghi Nợ và tài khoản trung gian/clearing.
6. Tra cứu trạng thái từng khoản theo mã khoản và tài khoản thụ hưởng.
7. Đối chiếu tổng số tiền đã ghi Có, bị từ chối, còn chờ và đã hoàn.
8. Ghi nhận kết quả, nguồn dữ liệu, thời điểm kiểm tra và người thực hiện.

Không được lấy một thông báo “đã nhận tệp” làm bằng chứng tất cả khoản đã ghi Có. Cũng không được lấy việc tài khoản nguồn đã bị ghi Nợ làm bằng chứng tất cả nhân viên đã nhận lương.

### Thứ tự bằng chứng

Khi xác định trạng thái, ưu tiên dữ liệu có thẩm quyền về ghi sổ:

| Bằng chứng | Điều chứng minh | Điều không tự chứng minh |
|---|---|---|
| Biên nhận tiếp nhận tệp | Ngân hàng/kênh đã nhận yêu cầu | Chưa chứng minh đã ghi Nợ hoặc ghi Có |
| Mã lô được chấp nhận | Lô qua bước kiểm tra tiếp nhận | Chưa chứng minh mọi khoản đã thành công |
| Trạng thái xử lý khoản | Hệ thống báo khoản đang ở bước nào | Cần đối chiếu journal nếu trạng thái chưa cuối |
| Bút toán ghi Nợ nguồn | Tài khoản doanh nghiệp đã giảm | Chưa chứng minh nhân viên đã được ghi Có |
| Bút toán clearing | Tiền đang được phân bổ/chờ xử lý theo mô hình sổ | Chưa chứng minh người nhận đã nhận tiền |
| Bút toán ghi Có thụ hưởng | Tài khoản nhân viên đã tăng trên sổ cái | Không nhất thiết chứng minh khách hàng đã xem thông báo |
| Sao kê tài khoản nhận | Có dòng tiền ghi Có theo kỳ | Cần đối chiếu đúng mã khoản và lệnh gốc |
| Phản hồi cuối từ kênh | Kênh đã nhận kết quả | Nếu không đồng bộ với sổ cái, cần tra soát tiếp |

Nếu các nguồn dữ liệu mâu thuẫn, không tự chọn trạng thái thuận tiện nhất. Giữ khoản ở trạng thái chưa rõ, chuyển đối soát và yêu cầu xác nhận từ nguồn ghi sổ có thẩm quyền.

## 7. Đối soát lô minh họa sau timeout

Theo tình huống ở phần 1, giả định ngân hàng đã ghi Nợ tổng lô 44.000.000 VND và ghi Có tài khoản trung gian chi lương. Sau đó, ba khoản đã ghi Có, một khoản bị từ chối và một khoản chưa rõ.

### Bút toán tổng lô

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-BATCH-01 | Tiền gửi doanh nghiệp TK-ABC | 44.000.000 |  |
| JRN-BATCH-01 | Clearing chi lương |  | 44.000.000 |

### Phân bổ các khoản đã ghi Có

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-PAY-001 | Clearing chi lương | 12.500.000 |  |
| JRN-PAY-001 | Tiền gửi nhân viên TK-A |  | 12.500.000 |
| JRN-PAY-002 | Clearing chi lương | 9.800.000 |  |
| JRN-PAY-002 | Tiền gửi nhân viên TK-B |  | 9.800.000 |
| JRN-PAY-005 | Clearing chi lương | 6.000.000 |  |
| JRN-PAY-005 | Tiền gửi nhân viên TK-E |  | 6.000.000 |

Tổng đã phân bổ sang tài khoản nhân viên:

\[
12.500.000 + 9.800.000 + 6.000.000
= 28.300.000\text{ VND}
\]

Số còn ở clearing:

\[
44.000.000 - 28.300.000
= 15.700.000\text{ VND}
\]

Trong 15.700.000 VND:

- 8.250.000 VND của PAY-003 đã bị từ chối.
- 7.450.000 VND của PAY-004 chưa rõ kết quả.

Nếu khoản PAY-003 được xác nhận từ chối cuối cùng và tiền được hoàn lại doanh nghiệp:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-RETURN-003 | Clearing chi lương | 8.250.000 |  |
| JRN-RETURN-003 | Tiền gửi doanh nghiệp TK-ABC |  | 8.250.000 |

Sau bút toán này, clearing còn 7.450.000 VND, tương ứng PAY-004 đang chờ xác minh. Không được hoàn PAY-004 khi chưa xác định khoản này đã ghi Có hay chưa.

### Bảng kiểm soát sau bước đối soát đầu

| Nhóm | Số tiền | Trạng thái |
|---|---:|---|
| Đã ghi Có nhân viên | 28.300.000 VND | Hoàn tất theo từng khoản |
| Đã từ chối và hoàn nguồn | 8.250.000 VND | Hoàn tất nếu journal hoàn đã ghi sổ |
| Chưa rõ kết quả | 7.450.000 VND | Còn ở clearing, chưa được gửi lại |
| **Tổng** | **44.000.000 VND** | **Đã đối chiếu đủ tổng lô** |

Tổng tiền lô phải luôn được giải thích bằng các nhóm trạng thái không chồng lấn. Không cộng một khoản vừa ghi Có nhân viên vừa ghi ở clearing; không coi khoản đã hoàn nguồn là còn đang chờ.

## 8. Quyết định phục hồi cho từng khoản

Sau đối soát, không phục hồi toàn bộ lô. Quyết định được đưa ra theo từng khoản chi:

| Khoản | Kết quả tra soát | Quyết định |
|---|---|---|
| PAY-001 | Đã ghi Có TK-A | Giữ kết quả gốc; không gửi lại |
| PAY-002 | Đã ghi Có TK-B | Giữ kết quả gốc; không gửi lại |
| PAY-003 | Bị từ chối và đã hoàn 8.250.000 VND về TK-ABC | Có thể tạo khoản phục hồi sau khi sửa nguyên nhân và phê duyệt |
| PAY-004 | Chưa rõ kết quả, 7.450.000 VND còn ở clearing | Tiếp tục tra soát; chưa gửi lại và chưa hoàn |
| PAY-005 | Đã ghi Có TK-E | Giữ kết quả gốc; không gửi lại |

### PAY-003: phục hồi khoản bị từ chối

Giả sử nguyên nhân từ chối là số tài khoản nhận không còn hiệu lực. Doanh nghiệp xác minh lại tài khoản của nhân viên C và gửi thông tin mới.

Trước khi phục hồi:

- Xác nhận khoản 8.250.000 VND đã được hoàn lại TK-ABC.
- Xác nhận khoản PAY-003 cũ không có bút toán ghi Có TK-C.
- Kiểm tra tài khoản nhận mới và quyền thay đổi người thụ hưởng.
- Xác nhận người lập và người duyệt chấp thuận sửa thông tin.
- Kiểm tra số dư khả dụng, hạn mức và phí của lần phục hồi.

Tạo khoản phục hồi tham chiếu PAY-003 gốc, nhưng có mã thực hiện/phục hồi riêng. Nếu ngân hàng yêu cầu tạo lệnh mới, lệnh mới phải liên kết với khoản gốc và không được coi là một khoản lương thứ hai.

Nếu số tiền vẫn là 8.250.000 VND và doanh nghiệp đã nhận lại đủ tiền, khi phục hồi thành công:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-REC-003 | Tiền gửi doanh nghiệp TK-ABC | 8.250.000 |  |
| JRN-REC-003 | Clearing chi lương |  | 8.250.000 |
| JRN-REC-003A | Clearing chi lương | 8.250.000 |  |
| JRN-REC-003A | Tiền gửi nhân viên TK-C mới |  | 8.250.000 |

Đây là mô hình ghi Nợ lại doanh nghiệp rồi phân bổ. Nếu ngân hàng giữ tiền trong clearing thay vì hoàn nguồn, không được ghi Nợ doanh nghiệp lần hai; phải sử dụng đúng số tiền đang nằm ở clearing và ghi Có một lần sau khi đủ điều kiện.

### PAY-004: chưa rõ kết quả

PAY-004 chưa được phục hồi cho đến khi có kết luận. Có hai nhánh:

**Nhánh A — xác nhận đã ghi Có TK-D**

- Tìm được journal ghi Có 7.450.000 VND vào TK-D và tham chiếu khớp PAY-004.
- Cập nhật khoản là đã thành công.
- Không ghi Nợ lại doanh nghiệp và không gửi lại khoản chi.
- Đối chiếu clearing đã được phân bổ đủ 7.450.000 VND.

**Nhánh B — xác nhận chưa ghi Có và khoản tiền vẫn ở clearing**

- Có xác nhận từ sổ cái đích rằng TK-D chưa ghi Có.
- Clearing còn đúng 7.450.000 VND thuộc PAY-004.
- Tài khoản nhận và hồ sơ lương vẫn hợp lệ.
- Có thể tiếp tục xử lý từ số tiền đã nằm trong clearing sau khi được phê duyệt; không ghi Nợ doanh nghiệp lần hai.
- Sau khi ghi Có TK-D, clearing giảm 7.450.000 VND về 0 cho khoản này.

**Nhánh C — xác nhận chưa ghi Có nhưng tiền đã được hoàn về TK-ABC**

- Có journal ghi Có lại tài khoản doanh nghiệp 7.450.000 VND.
- Clearing của PAY-004 đã về 0.
- Nếu doanh nghiệp vẫn muốn chi khoản lương, phải tạo phiên phục hồi mới có tham chiếu lệnh gốc và phê duyệt hợp lệ.
- Kiểm tra số dư và hạn mức rồi mới ghi Nợ lại doanh nghiệp.

Không được đồng thời dùng tiền ở clearing và ghi Nợ mới doanh nghiệp cho cùng PAY-004. Đó là nguyên nhân gây ghi Nợ trùng.

## 9. Phân biệt gửi lại cùng lô với hai lô chi lương hợp lệ

Một lô bị gửi lại sau timeout và hai lô hợp lệ độc lập có thể có danh sách nhân viên, số tiền và tài khoản nguồn giống nhau. Cần xác định ý định nghiệp vụ, kỳ chi, mã lô và trạng thái các khoản trước khi quyết định.

### Một lô được gửi lại

Lô SAL-2026-11-ABC-01 đã được ngân hàng tiếp nhận, có một số khoản ghi Có nhưng phản hồi cuối bị mất. Doanh nghiệp gửi lại đúng tệp và cùng chỉ thị:

| Thuộc tính | Lần gửi đầu | Lần gửi lại |
|---|---|---|
| Mã lô gốc | SAL-2026-11-ABC-01 | SAL-2026-11-ABC-01 |
| Kỳ lương | Tháng 11/2026 | Tháng 11/2026 |
| Mã khoản | PAY-001…PAY-005 | PAY-001…PAY-005 |
| Khóa chống trùng | KEY-SAL-ABC-11-01 | KEY-SAL-ABC-11-01 |
| Tổng tiền | 44.000.000 VND | 44.000.000 VND |
| Ý định | Chi lương tháng 11 | Tra cứu/gửi lại cùng chỉ thị |
| Tác động tài chính | Theo kết quả từng khoản | Không tạo hiệu ứng lần hai |

Lần gửi lại phải trả về trạng thái đã có của lô gốc. Với khoản đã ghi Có, không ghi Có thêm. Với khoản bị từ chối, giữ nguyên trạng thái từ chối cho đến khi có lệnh phục hồi hợp lệ. Với khoản chưa rõ, tiếp tục tra soát.

### Hai lô hợp lệ độc lập

Doanh nghiệp có thể có hai lô hợp lệ trong cùng ngày, ví dụ:

- Lô SAL-2026-11-ABC-01: trả lương tháng 11.
- Lô BONUS-2026-11-ABC-02: trả thưởng quý IV.

Hai lô có mục đích, kỳ chi, mã lô và phê duyệt riêng. Nếu cùng có một nhân viên nhận 5.000.000 VND ở mỗi lô, tài khoản nhân viên có thể được ghi Có tổng cộng 10.000.000 VND vì đây là hai nghĩa vụ độc lập.

| Thuộc tính | Lô lương | Lô thưởng |
|---|---|---|
| Mã lô | SAL-2026-11-ABC-01 | BONUS-2026-Q4-ABC-02 |
| Mục đích | Lương tháng 11 | Thưởng quý IV |
| Hồ sơ phê duyệt | Bảng lương tháng 11 | Quyết định/bảng thưởng quý IV |
| Mã khoản | SAL-PAY-001 | BONUS-PAY-001 |
| Tham chiếu | Payroll period 2026-11 | Bonus plan 2026-Q4 |
| Ghi Có | Một lần theo lô lương | Một lần theo lô thưởng |

Không gộp hai lô chỉ vì cùng tài khoản nguồn hoặc cùng danh sách nhân viên. Ngược lại, không coi hai tệp giống hệt nhau là hai lô hợp lệ nếu chỉ thị và nghĩa vụ thực tế chỉ có một.

### Dữ liệu nhận diện gửi lại

Không dựa duy nhất vào tên tệp hoặc checksum. Cần đối chiếu:

- Mã lô gốc và mã phiên lịch.
- Kỳ lương/mục đích chi.
- Mã khoản và mã tham chiếu từng người nhận.
- Tài khoản nguồn và loại tiền.
- Tổng số khoản và tổng số tiền.
- Dấu vết người lập/người duyệt.
- Thời điểm gửi và lịch sử tiếp nhận.
- Trạng thái ghi sổ từng khoản.

Nếu khách hàng thay đổi một trường quan trọng như người nhận, tài khoản nhận hoặc số tiền, đó có thể là phiên bản chỉnh sửa cần phê duyệt lại, không phải retry nguyên trạng.

## 10. Quyền hủy, sửa và phục hồi lô

Quyền xử lý phụ thuộc trạng thái lô và từng khoản, không chỉ phụ thuộc người đã tạo tệp.

| Thời điểm | Hành động có thể cho phép | Kiểm soát |
|---|---|---|
| Lô còn nháp | Sửa hoặc xóa | Theo quyền người lập |
| Lô chờ duyệt | Người lập rút yêu cầu hoặc người duyệt từ chối | Ghi nhận lý do và trạng thái |
| Đã duyệt nhưng chưa thực hiện | Hủy lịch/lô nếu còn trong cửa sổ cho phép | Có thể cần phê duyệt tương đương |
| Đã giữ tiền, chưa ghi Nợ | Hủy và giải phóng hold | Kiểm tra đúng mã hold và không giải phóng hai lần |
| Đã ghi Nợ, chưa ghi Có | Dừng phần chưa xử lý và hoàn tiền/clearing theo quy tắc | Phải xác nhận từng khoản chưa ghi Có |
| Đã ghi Có một phần | Chỉ xử lý phần chưa hoàn tất; khoản đã ghi Có cần quy trình thu hồi nếu có căn cứ | Không đảo cả lô tùy tiện |
| Đã ghi Có toàn bộ | Không hủy lô như chưa thực hiện | Chỉ tra soát/thu hồi/điều chỉnh theo căn cứ |
| Phục hồi khoản bị từ chối | Tạo phiên phục hồi có tham chiếu khoản gốc | Kiểm tra lại tài khoản nhận, số dư, hạn mức và phê duyệt |

### Sửa tệp sau khi duyệt

Nếu doanh nghiệp thay tài khoản nhận hoặc số tiền của một nhân viên sau khi lô đã duyệt:

1. Lưu phiên bản lô trước khi sửa.
2. Xác định khoản nào chưa được xử lý và khoản nào đã ghi Có.
3. Chỉ cho phép thay đổi khoản chưa thực hiện nếu chính sách cho phép.
4. Yêu cầu phê duyệt lại phần thay đổi hoặc toàn bộ lô theo ma trận quyền.
5. Giữ nguyên tham chiếu lệnh gốc và tạo dấu vết phiên bản.
6. Không thay đổi người nhận của khoản đã ghi Có để làm như giao dịch chưa xảy ra.

### Hạn mức theo lô và theo khoản

Ngân hàng có thể áp dụng hạn mức tổng lô, hạn mức mỗi khoản, hạn mức ngày và hạn mức theo kênh. Cần xác định chính sách khi:

- Tổng lô vượt hạn mức một lần nhưng từng khoản đều dưới hạn mức.
- Một khoản vượt hạn mức cá nhân nhưng tổng lô vẫn hợp lệ.
- Lô bị chia thành nhiều phần để xử lý; việc chia có làm thay đổi cấp duyệt hay không.
- Một lô phục hồi có tổng tiền nhỏ hơn lô gốc nhưng cần dùng lại phê duyệt nào.

Không cho phép chia lô chỉ nhằm né cấp phê duyệt. Nếu lô được chia theo giới hạn sản phẩm, các phần vẫn phải liên kết với một chỉ thị lương gốc và kiểm soát tổng nghĩa vụ.

## 11. Xử lý các ngoại lệ thường gặp

| Ngoại lệ | Rủi ro | Cách xử lý |
|---|---|---|
| Timeout ngay sau gửi | Không biết ngân hàng đã nhận lô chưa | Tra cứu mã lô gốc và nhật ký tiếp nhận; không gửi lại tệp mới |
| Nguồn đã ghi Nợ, chưa rõ người nhận | Có thể ghi Nợ trùng hoặc hoàn tiền sai | Đối chiếu clearing và journal từng khoản |
| Một số khoản thành công, một số khoản lỗi | Gửi lại cả lô gây trả lương trùng | Chỉ phục hồi khoản lỗi đã xác nhận |
| Một khoản chưa rõ kết quả | Có thể nhân viên đã nhận tiền | Giữ khoản ở trạng thái chưa rõ; tra cứu sổ cái đích |
| Tài khoản nhân viên đóng/sai | Khoản bị từ chối hoặc trả về | Xác minh tài khoản mới; phục hồi khoản có tham chiếu |
| Nhân viên đã nhận lương nhưng doanh nghiệp yêu cầu hủy | Có nguy cơ trừ tiền người nhận trái căn cứ | Chuyển sang quy trình thu hồi/hoàn trả; không xóa bút toán |
| Tệp bị sửa sau khi duyệt | Nội dung thực hiện không còn khớp phê duyệt | Hủy hiệu lực duyệt phù hợp và yêu cầu duyệt lại |
| Trùng mã nhân viên hoặc tài khoản nhận | Có thể chi hai lần hoặc chi sai người | Kiểm tra mã khoản, hồ sơ nhân viên và tổng kiểm soát |
| Tổng tiêu đề khác tổng dòng | Thiếu/thừa tiền hoặc dòng | Giữ lô và yêu cầu doanh nghiệp xác nhận/sửa |
| Lịch chạy lặp hai lần | Tạo hai phiên chi cùng kỳ | Kiểm tra mã phiên, kỳ lương và mã lô; chỉ một phiên được phép thực hiện |
| Ngày thực hiện rơi vào ngày nghỉ | Lệnh chạy sai ngày giá trị | Áp dụng lịch đã đăng ký và thông báo quy tắc dời lịch |
| Tài khoản nguồn không đủ số dư | Một phần khoản bị từ chối hoặc toàn lô bị từ chối | Áp dụng chính sách xử lý toàn lô/một phần đã thỏa thuận; không tự chọn |
| Vượt hạn mức ngày | Lô bị giữ hoặc từ chối | Kiểm tra tổng giao dịch cùng ngày và thẩm quyền nâng hạn mức |
| Phí bị thu hai lần khi retry | Số dư doanh nghiệp giảm sai | Đối chiếu mã phí và lệnh gốc; chỉ thu một lần theo biểu phí |
| Clearing còn số dư sau khi đóng lô | Có khoản chưa phân bổ/hoàn | Không đóng đối soát; truy vết từng khoản và journal |
| Nhân viên khiếu nại chưa nhận lương | Trạng thái lô tổng có thể gây hiểu nhầm | Kiểm tra khoản cụ thể, tài khoản nhận và sao kê |

## 12. Đối soát cuối ngày và đóng lô

Đối soát phải chứng minh tổng tiền của lô đã được phân bổ hết vào các nhóm kết quả cuối hoặc còn tồn tại có chủ đích trong danh sách ngoại lệ.

### Các tổng cần kiểm tra

Với mô hình ghi Nợ tổng lô:

\[
\text{Tổng ghi Nợ nguồn}
= \text{Đã ghi Có người nhận}
+ \text{Đã hoàn nguồn}
+ \text{Còn ở clearing}
\]

Nếu có phí ghi Nợ riêng, phí phải được đối chiếu riêng và không cộng nhầm vào tổng tiền lương. Nếu lô dùng mô hình ghi Nợ theo từng khoản, cần tổng hợp các khoản ghi Nợ đã thực hiện và khoản chưa ghi Nợ; không áp dụng công thức tổng lô như thể ngân hàng đã ghi Nợ toàn bộ.

### Sổ đối soát theo khoản

| Mã khoản | Số tiền | Ghi Nợ nguồn | Ghi Có đích | Hoàn nguồn | Clearing còn lại | Kết quả |
|---|---:|---:|---:|---:|---:|---|
| PAY-001 | 12.500.000 | 12.500.000 | 12.500.000 | 0 | 0 | Thành công |
| PAY-002 | 9.800.000 | 9.800.000 | 9.800.000 | 0 | 0 | Thành công |
| PAY-003 | 8.250.000 | 8.250.000 | 0 | 8.250.000 | 0 | Từ chối, hoàn nguồn |
| PAY-004 | 7.450.000 | 7.450.000 | 0 | 0 | 7.450.000 | Chưa rõ |
| PAY-005 | 6.000.000 | 6.000.000 | 6.000.000 | 0 | 0 | Thành công |
| **Tổng** | **44.000.000** | **44.000.000** | **28.300.000** | **8.250.000** | **7.450.000** | **Khớp** |

Tổng các cột ghi Có đích, hoàn nguồn và clearing còn lại bằng tổng ghi Nợ nguồn. Khoản PAY-004 vẫn là ngoại lệ; không đóng lô là hoàn tất toàn bộ khi clearing còn 7.450.000 VND chưa rõ kết quả.

### Hồ sơ đóng lô

Hồ sơ cuối cùng cần có:

- Tệp lô và phiên bản đã được duyệt.
- Mã lô, mã phiên lịch, kỳ lương và tổng kiểm soát.
- Danh sách từng khoản với trạng thái cuối.
- Mã bút toán ghi Nợ nguồn, ghi Có người nhận và hoàn nguồn.
- Bảng đối soát clearing.
- Danh sách khoản chưa rõ kết quả và người phụ trách.
- Lịch sử gửi lại, phục hồi, sửa thông tin và phê duyệt.
- Thông báo kết quả cho doanh nghiệp theo từng khoản hoặc theo tổng hợp có thể tra cứu.

Chỉ đóng lô khi các khoản đã có trạng thái cuối, hoặc phần chưa rõ được tách thành ngoại lệ theo quy trình cho phép và không bị che khuất trong trạng thái tổng.

## 13. Yêu cầu khi tải cao và xử lý kết quả chưa rõ

Vào ngày trả lương, số lượng lô và khoản chi có thể tăng mạnh. Cần đo thời gian xử lý theo từng công đoạn và bảo đảm không đánh đổi tính đúng của số dư để lấy tốc độ.

### Độ trễ cần đo

- Thời gian tiếp nhận tệp và trả biên nhận.
- Thời gian kiểm tra số lượng dòng, tổng tiền và dữ liệu người nhận.
- Thời gian kiểm tra số dư, hạn mức và phê duyệt.
- Thời gian ghi Nợ tài khoản nguồn.
- Thời gian phân bổ từng khoản và ghi Có người nhận.
- Thời gian trả trạng thái từng khoản và trạng thái tổng lô.
- Thời gian tra cứu sau timeout và hoàn tất đối soát.

SLA nên quy định P95/P99 theo số khoản trong lô, kênh gửi và giờ cao điểm. Ví dụ minh họa, tiếp nhận lô có tối đa 1.000 khoản có thể đặt mục tiêu P95 không quá 5 giây, P99 không quá 10 giây cho bước trả biên nhận; thời gian ghi Có phụ thuộc quy mô và lịch thanh toán, cần SLA riêng. Đây là ngưỡng giả định để minh họa cách đặt yêu cầu, không phải chuẩn áp dụng chung.

### Tính đúng của số dư

- Một khoản chi chỉ ghi Nợ nguồn và ghi Có đích một lần cho cùng chỉ thị.
- Tổng ghi Nợ nguồn không vượt tổng được duyệt cộng các khoản phí hợp lệ.
- Khoản giữ giảm số dư khả dụng đúng một lần và được chuyển trạng thái hoặc giải phóng đúng.
- Tiền đã ghi Nợ nhưng chưa ghi Có phải được phản ánh trong clearing/chờ xử lý.
- Khoản đã ghi Có không được đưa vào danh sách phục hồi.
- Khoản đã hoàn nguồn chỉ được ghi Nợ lại khi có phiên phục hồi mới được duyệt.
- Khoản chưa rõ kết quả không được gửi lại hoặc hoàn nguồn khi chưa xác minh.
- Hai lô độc lập phải cạnh tranh số dư và hạn mức theo quy tắc; không được gộp hoặc loại trừ nhầm.

### Khi hệ thống phục hồi sau gián đoạn

Sau sự cố, danh sách cần tra soát gồm:

1. Lô đã nhận nhưng chưa có phản hồi cuối.
2. Lô đã ghi Nợ nguồn nhưng chưa phân bổ hết.
3. Khoản đã ghi Có nhưng kênh chưa cập nhật.
4. Khoản bị từ chối nhưng tiền chưa hoàn về nguồn.
5. Khoản đang ở clearing quá thời hạn.
6. Lô theo lịch có nguy cơ chạy lại cùng phiên.

Mỗi ngoại lệ phải có mã lô, mã khoản, số tiền, tài khoản nguồn/nhận, trạng thái bút toán, người phụ trách và hạn xử lý. Không xóa danh sách chờ chỉ vì batch kỹ thuật đã chạy lại thành công.

## 14. Tiêu chí nghiệm thu nghiệp vụ

| ID | Điều kiện | Kết quả cần đạt |
|---|---|---|
| SAL-01 | Tạo lịch chi lương định kỳ | Lưu đúng kỳ, ngày thực hiện, cut-off, quy tắc ngày nghỉ và tài khoản nguồn |
| SAL-02 | Lịch đến ngày thực hiện | Chỉ tạo đúng một phiên theo lịch/kỳ nếu không có chỉ thị chạy bổ sung |
| SAL-03 | Tạo lô chi lương | Có mã lô, kỳ lương, số khoản, tổng tiền, loại tiền và tài khoản nguồn |
| SAL-04 | Kiểm tra tệp | Tổng tiêu đề bằng tổng dòng; số lượng khoản và mã khoản hợp lệ |
| SAL-05 | Có mã khoản trùng trong cùng lô | Giữ lô hoặc từ chối theo quy tắc; không tự ghi Có trùng |
| SAL-06 | Kiểm tra tài khoản nguồn | Số dư khả dụng đủ sau hold, nghĩa vụ chờ và phí |
| SAL-07 | Kiểm tra hạn mức | Áp dụng đúng hạn mức tổng lô, từng khoản, ngày và kênh |
| SAL-08 | Phê duyệt lô | Đúng người, đúng cấp, maker-checker và tổng tiền được duyệt |
| SAL-09 | Tệp bị sửa sau phê duyệt | Yêu cầu phê duyệt lại theo phạm vi thay đổi; giữ lịch sử phiên bản |
| SAL-10 | Lô được giữ tiền | Hold làm giảm số dư khả dụng đúng số tiền và được truy vết |
| SAL-11 | Lô ghi Nợ tổng | Tổng ghi Nợ nguồn khớp tổng lô theo mô hình sản phẩm |
| SAL-12 | Lô ghi Nợ theo khoản | Chỉ khoản thực hiện mới ghi Nợ; tổng khoản đã ghi Nợ được đối chiếu riêng |
| SAL-13 | Kênh timeout sau gửi | Giữ mã lô gốc; tra cứu trước khi gửi lại; không mặc định thất bại |
| SAL-14 | Một khoản đã ghi Có | Đánh dấu thành công và loại khỏi danh sách phục hồi |
| SAL-15 | Một khoản bị từ chối | Có lý do, trạng thái tiền và xử lý hoàn nguồn/clearing rõ ràng |
| SAL-16 | Một khoản chưa rõ kết quả | Giữ trạng thái chờ; không gửi lại và không hoàn tiền khi chưa xác minh |
| SAL-17 | Lô thành công một phần | Trạng thái tổng phản ánh số khoản và số tiền theo từng nhóm |
| SAL-18 | Gửi lại cùng lô | Trả trạng thái lô gốc; không ghi Nợ/Có hoặc thu phí lần hai |
| SAL-19 | Hai lô hợp lệ độc lập | Có kỳ/mục đích/mã lô và phê duyệt riêng; xử lý từng lô theo số dư/hạn mức |
| SAL-20 | Phục hồi khoản bị từ chối đã hoàn nguồn | Tạo phiên phục hồi tham chiếu khoản gốc; ghi Nợ lại đúng một lần sau phê duyệt |
| SAL-21 | Phục hồi khoản còn tiền trong clearing | Dùng đúng tiền clearing; không ghi Nợ doanh nghiệp lần hai |
| SAL-22 | Thay đổi tài khoản người nhận | Xác minh thông tin mới và phê duyệt lại; không thay đổi khoản đã ghi Có |
| SAL-23 | Lô bị hủy trước ghi Nợ | Không phát sinh ghi Nợ tiền gốc; giải phóng hold nếu có |
| SAL-24 | Lô đã ghi Nợ một phần | Hủy/phục hồi theo từng khoản; không đảo toàn bộ khoản đã ghi Có |
| SAL-25 | Đối soát cuối ngày | Ghi Nợ nguồn = ghi Có đích + hoàn nguồn + clearing còn lại theo mô hình tổng lô |
| SAL-26 | Clearing còn số dư | Giữ ngoại lệ, có mã khoản/người phụ trách; không đóng lô thành công toàn bộ |
| SAL-27 | Tải cao | P95/P99 đạt SLA; không ghi Nợ trùng, ghi Có trùng hoặc mất trạng thái khoản |
| SAL-28 | Khôi phục sau gián đoạn | Tất cả lô/khoản chưa rõ được tái đối soát theo mã gốc trước khi phục hồi |

### Các tình huống kiểm tra trọng tâm

**Tình huống 1 — timeout sau khi ngân hàng đã xử lý một phần lô**

- Lô SAL-2026-11-ABC-01 có 5 khoản, tổng 44.000.000 VND.
- PAY-001, PAY-002 và PAY-005 đã ghi Có; PAY-003 bị từ chối; PAY-004 chưa rõ kết quả.
- Kết quả đạt: xác nhận 28.300.000 VND đã ghi Có; 8.250.000 VND bị từ chối; 7.450.000 VND còn chưa rõ; không gửi lại toàn bộ lô.

**Tình huống 2 — phục hồi khoản bị từ chối**

- PAY-003 trị giá 8.250.000 VND đã bị từ chối và tiền đã hoàn về TK-ABC.
- Doanh nghiệp cung cấp tài khoản nhận mới và phê duyệt phiên phục hồi.
- Kết quả đạt: tạo phiên phục hồi tham chiếu PAY-003; kiểm tra số dư/hạn mức; ghi Nợ doanh nghiệp và ghi Có người nhận mới đúng một lần.

**Tình huống 3 — khoản chưa rõ đã được ghi Có**

- PAY-004 trị giá 7.450.000 VND chưa có phản hồi nhưng tra cứu journal xác nhận TK-D đã ghi Có.
- Kết quả đạt: cập nhật khoản thành công; không ghi Nợ lại và không gửi lại khoản này; clearing được phân bổ đúng.

**Tình huống 4 — khoản chưa rõ chưa ghi Có, tiền còn ở clearing**

- PAY-004 chưa ghi Có TK-D; clearing còn 7.450.000 VND và chưa hoàn về TK-ABC.
- Kết quả đạt: sau xác minh và phê duyệt, tiếp tục từ tiền clearing; không ghi Nợ doanh nghiệp lần hai; ghi Có TK-D một lần.

**Tình huống 5 — cùng ngày có lô lương và lô thưởng độc lập**

- Lô lương và lô thưởng có mã lô, mục đích, kỳ chi và hồ sơ phê duyệt riêng; cùng có khoản 5.000.000 VND cho một nhân viên.
- Kết quả đạt: xử lý hai nghĩa vụ độc lập; tài khoản nhân viên được ghi Có hai lần theo hai lệnh hợp lệ; không nhầm là retry.

**Tình huống 6 — lịch chạy lại sau timeout**

- Lịch chi lương tháng 11 đã tạo phiên SAL-2026-11-ABC-01 nhưng kênh timeout; lịch tự động được kích hoạt lại.
- Kết quả đạt: hệ thống tra cứu phiên gốc; không tạo phiên chi mới trùng kỳ; chỉ tạo phiên phục hồi có liên kết khi các khoản lỗi đã được xác định và phê duyệt.

## 15. Checklist khôi phục lô chi lương

Trước khi gửi lại hoặc phục hồi bất kỳ khoản nào, cần xác nhận:

1. Mã lô, mã phiên lịch và kỳ lương gốc là gì?
2. Lô có bao nhiêu khoản, tổng tiền và loại tiền nào?
3. Tệp đã được phê duyệt đúng phiên bản và đúng cấp chưa?
4. Tài khoản nguồn đã bị giữ hoặc ghi Nợ bao nhiêu?
5. Có khoản nào đã ghi Có người nhận chưa; journal nào chứng minh?
6. Có khoản nào bị từ chối; tiền đã hoàn về nguồn hay còn ở clearing?
7. Có khoản nào chưa rõ kết quả; đã tra cứu sổ cái đích và clearing chưa?
8. Tổng ghi Nợ nguồn có khớp tổng ghi Có đích, hoàn nguồn và clearing còn lại không?
9. Lần thao tác mới là retry cùng lô, phiên phục hồi hay lô độc lập?
10. Nếu là lô độc lập, có kỳ/mục đích/chứng từ và phê duyệt riêng không?
11. Nếu sửa người nhận hoặc số tiền, đã kiểm tra quyền và phê duyệt lại chưa?
12. Số dư khả dụng và hạn mức còn đủ cho khoản phục hồi không?
13. Phí đã thu có bị thu trùng khi gửi lại không?
14. Các khoản chưa rõ có người phụ trách, thời hạn và trạng thái theo dõi không?
15. Clearing có về đúng 0 cho các khoản đã hoàn tất không?

Một lô chi lương chỉ được khôi phục an toàn khi ngân hàng xác định được **từng khoản đã ghi Có, bị từ chối, đã hoàn nguồn hay còn chưa rõ; số tiền đang nằm ở tài khoản nào; và hành động tiếp theo có tạo thêm đúng một hiệu ứng tài chính hay không**. Timeout là tín hiệu cần tra soát. Quyết định phục hồi phải dựa trên trạng thái sổ cái và tham chiếu của lệnh gốc, không dựa trên việc kênh có nhận được phản hồi hay không.
