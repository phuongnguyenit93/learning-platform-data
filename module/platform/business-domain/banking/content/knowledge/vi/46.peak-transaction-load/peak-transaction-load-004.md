# Tính đúng của số dư khi nhiều lệnh cùng sử dụng một tài khoản

Trong giờ cao điểm, một tài khoản có thể đồng thời nhận lệnh chuyển tiền từ ứng dụng, Internet Banking doanh nghiệp, quầy, API đối tác, lệnh định kỳ hoặc các dịch vụ thu nợ. Mỗi kênh có thể gửi một yêu cầu hợp lệ, nhưng tất cả đều sử dụng cùng một nguồn tiền. Nếu từng yêu cầu kiểm tra số dư trên cùng một ảnh chụp cũ rồi mới giữ tiền hoặc ghi sổ, tổng số tiền được chấp nhận có thể vượt số dư khả dụng.

Ngân hàng phải bảo đảm mỗi khoản tiền chỉ được sử dụng một lần tại một thời điểm. Khi một lệnh được chấp nhận và chiếm dụng nguồn tiền, các lệnh tiếp theo phải nhìn thấy phần số dư khả dụng đã giảm. Hai lệnh có cùng số tiền và cùng người nhận vẫn có thể là hai chỉ thị độc lập nếu khách hàng xác nhận riêng; một lệnh được gửi lại do timeout chỉ là retry nếu giữ nguyên mã và nội dung của chỉ thị gốc.

Bài này tập trung vào tính đúng của số dư và hạn mức khi nhiều lệnh cùng sử dụng một tài khoản, gồm kiểm tra số dư, giữ tiền, ghi sổ, xử lý lệnh đồng thời, retry, giao dịch chưa rõ kết quả, tải cao và đối soát. Các số tiền và ngưỡng thời gian là giả định minh họa; quy tắc thật phải theo hợp đồng tài khoản, sản phẩm, hạn mức và SLA của ngân hàng.

## 1. Phân biệt số dư sổ, số dư khả dụng và khoản giữ

Ba giá trị này có ý nghĩa khác nhau:

| Thành phần | Ý nghĩa | Có thay đổi khi tạo khoản giữ? |
|---|---|---|
| Số dư sổ | Số tiền đã được ghi nhận trong sổ phụ và sổ cái theo trạng thái hạch toán. | Không, nếu mới giữ tiền và chưa ghi sổ. |
| Khoản giữ | Số tiền tạm dành cho một lệnh hoặc nghĩa vụ đã được chấp nhận nhưng chưa ghi Nợ cuối cùng. | Có. |
| Số dư khả dụng | Số tiền khách hàng còn có thể sử dụng sau khi trừ khoản giữ, phong tỏa và nghĩa vụ chiếm dụng khác theo quy tắc. | Có, giảm khi khoản giữ được tạo. |

Công thức quản trị minh họa:

**Số dư khả dụng = Số dư sổ − Khoản phong tỏa − Khoản giữ hợp lệ − Nghĩa vụ chiếm dụng khác + Hạn mức thấu chi còn được sử dụng (nếu hợp đồng cho phép).**

Không trừ cùng một khoản hai lần. Nếu một khoản giữ đã được chuyển thành bút toán ghi Nợ, khoản giữ tương ứng phải được giải phóng hoặc chuyển trạng thái tiêu thụ trong cùng quy trình. Không được vừa giữ 50 triệu vừa tiếp tục trừ 50 triệu khỏi số dư khả dụng sau khi số dư sổ đã giảm 50 triệu.

Ví dụ tài khoản có số dư sổ 100 triệu, không có phong tỏa và không có thấu chi:
- Trước giao dịch: số dư khả dụng 100 triệu.
- Khi giữ 60 triệu: số dư sổ vẫn 100 triệu, số dư khả dụng còn 40 triệu.
- Khi ghi Nợ 60 triệu: số dư sổ còn 40 triệu; khoản giữ 60 triệu được tất toán; số dư khả dụng vẫn là 40 triệu.

Khoản giữ làm giảm quyền sử dụng tiền ngay khi được xác lập hợp lệ, dù chưa tạo bút toán ghi Nợ cuối cùng.

## 2. Vì sao nhiều lệnh đồng thời có thể làm sai số dư?

Giả sử tài khoản có 100 triệu. Hai kênh gửi gần như đồng thời:
- Lệnh A chuyển 60 triệu.
- Lệnh B chuyển 50 triệu.

Nếu cả hai kênh cùng đọc số dư khả dụng 100 triệu trước khi một lệnh giữ tiền, mỗi kênh đều có thể kết luận lệnh của mình đủ tiền. Nếu sau đó cả hai cùng ghi Nợ, tổng chi 110 triệu vượt số dư 10 triệu.

Sai lệch có thể xuất hiện khi:
- Kiểm tra số dư và giữ tiền là hai bước rời nhau.
- Các kênh có bộ đệm số dư cập nhật chậm.
- Một kênh không nhìn thấy khoản giữ do kênh khác tạo.
- Lệnh định kỳ, thu nợ, thẻ hoặc chuyển tiền doanh nghiệp cùng sử dụng một tài khoản.
- Retry tạo thêm khoản giữ hoặc bút toán cho cùng một chỉ thị.
- Giao dịch đã ghi Nợ nhưng trạng thái chưa đồng bộ, khiến kênh khác dùng lại số dư cũ.
- Khoản phong tỏa hoặc hạn mức bị thay đổi trong khi lệnh đang chờ.

Quy tắc nghiệp vụ cần bảo đảm việc kiểm tra và chiếm dụng số dư được quyết định nhất quán cho cùng tài khoản, không phụ thuộc kênh gửi lệnh.

## 3. Quy trình kiểm soát từ tiếp nhận đến ghi sổ

Một lệnh thanh toán thường đi qua các mốc:

1. Nhận chỉ thị và xác định mã giao dịch gốc.
2. Xác thực người lập, chữ ký, quyền giao dịch và tài khoản nguồn.
3. Kiểm tra trạng thái tài khoản, phong tỏa và điều kiện sản phẩm.
4. Kiểm tra số dư khả dụng, phí và hạn mức còn lại.
5. Giữ tiền và chiếm dụng hạn mức theo quy tắc.
6. Gửi lệnh tới tuyến thanh toán hoặc xử lý chuyển tiền nội bộ.
7. Nhận kết quả và ghi Nợ/Có.
8. Giải phóng hoặc tất toán khoản giữ.
9. Cập nhật số dư, hạn mức và trạng thái trên các kênh.
10. Đối soát kết quả với sổ cái, sổ phụ và đối tác.

Điểm kiểm soát quan trọng là bước kiểm tra và giữ tiền. Nếu hai lệnh cùng vượt qua bước kiểm tra dựa trên một số dư cũ, việc ghi sổ sau đó không thể tự sửa được việc ngân hàng đã chấp nhận vượt nguồn.

Nếu sản phẩm ghi Nợ ngay khi chấp nhận, bút toán ghi sổ phải được thực hiện nhất quán. Nếu sản phẩm dùng khoản giữ trước, khoản giữ phải chiếm dụng số dư khả dụng cho đến khi ghi sổ, hủy hoặc hết hiệu lực.

## 4. Một tài khoản được sử dụng từ nhiều kênh

Các kênh có thể bao gồm:
- Mobile Banking/Internet Banking cá nhân.
- Internet Banking doanh nghiệp với nhiều người lập và duyệt.
- Quầy giao dịch.
- ATM hoặc thiết bị tự phục vụ.
- API doanh nghiệp hoặc đối tác.
- Lệnh chuyển định kỳ.
- Thu nợ khoản vay, thu phí hoặc thanh toán tự động.
- Giao dịch thẻ và giao dịch giữ tiền từ đơn vị chấp nhận thẻ.

Ngân hàng cần quản lý số dư và khoản giữ theo tài khoản nguồn dùng chung. Không cấp một hạn mức khả dụng riêng cho từng kênh rồi cộng các hạn mức đó lại nếu chúng cùng sử dụng một số dư.

Ví dụ tài khoản có 100 triệu:
- Mobile đã giữ 40 triệu.
- Internet Banking doanh nghiệp yêu cầu 50 triệu.
- Lệnh thu nợ tự động yêu cầu 20 triệu.

Sau khi giữ 40 triệu trên Mobile, số dư khả dụng còn 60 triệu. Lệnh 50 triệu từ Internet Banking có thể được chấp nhận, còn 10 triệu khả dụng. Lệnh thu nợ 20 triệu tiếp theo phải bị từ chối, chờ nguồn hoặc xử lý theo thỏa thuận; không được dùng lại số dư 100 triệu ban đầu.

## 5. Kiểm tra số dư phải tính cả phí và nghĩa vụ đi kèm

Số tiền chuyển không phải lúc nào cũng là tổng tiền bị trừ khỏi tài khoản. Có thể phát sinh:
- Phí chuyển tiền.
- Thuế trên phí.
- Phí ngân hàng trung gian.
- Khoản giữ cho giao dịch khác.
- Nghĩa vụ đến hạn đã được đặt trước.
- Khoản phong tỏa hoặc hạn chế sử dụng.

Ví dụ khách hàng chuyển 80 triệu, phí 10.000 đồng và thuế trên phí 1.000 đồng. Tổng tiền cần có là 80.011.000 đồng. Nếu số dư khả dụng chỉ còn 80.005.000 đồng, lệnh phải bị từ chối hoặc yêu cầu bổ sung tiền theo chính sách; không chỉ kiểm tra riêng 80 triệu tiền gốc.

Phải xác định bên chịu phí và thời điểm thu phí. Nếu phí thu riêng sau giao dịch, hệ thống vẫn cần bảo đảm khả năng thu phí theo thỏa thuận. Không ghi có người nhận số tiền đã cộng phí nếu chỉ thị chuyển là tiền gốc.

## 6. Giữ tiền và chiếm dụng hạn mức

Khoản giữ có thể chiếm dụng đồng thời:
- Số dư khả dụng.
- Hạn mức chuyển tiền ngày.
- Hạn mức theo người dùng hoặc kênh.
- Hạn mức theo người thụ hưởng.
- Hạn mức sản phẩm hoặc nhóm giao dịch.

Cần xác định thời điểm khoản giữ bắt đầu chiếm dụng, thời hạn hiệu lực và điều kiện giải phóng. Một lệnh chờ duyệt có thể chưa giữ tiền hoặc đã giữ tiền tùy sản phẩm; quy tắc phải rõ ràng.

| Trạng thái | Số dư khả dụng | Hạn mức |
|---|---|---|
| Lệnh mới tạo, chưa giữ | Chưa giảm. | Chưa chiếm dụng hoặc chỉ ghi nhận dự kiến theo chính sách. |
| Lệnh được chấp nhận và giữ tiền | Giảm theo số tiền giữ. | Chiếm dụng hạn mức theo quy tắc. |
| Lệnh ghi sổ thành công | Số dư sổ giảm; khoản giữ được tất toán. | Chuyển từ hạn mức giữ sang hạn mức đã sử dụng. |
| Lệnh bị từ chối/hủy trước ghi sổ | Khoản giữ được giải phóng. | Hạn mức giữ được trả lại một lần. |
| Lệnh chưa rõ kết quả | Tiếp tục giữ hoặc theo dõi nghĩa vụ theo quy tắc. | Không trả lại hạn mức nếu chưa xác định lệnh đã thất bại. |

Không giải phóng khoản giữ khi chỉ nhận được timeout. Timeout là thiếu phản hồi, không phải bằng chứng lệnh chưa được xử lý.

## 7. Ví dụ 1: hai lệnh độc lập 60 triệu và 30 triệu cùng đủ tiền

Tài khoản A có số dư sổ 100.000.000 đồng, không có khoản giữ, không phong tỏa, không thấu chi. Hai lệnh có mã riêng và được khách hàng xác nhận độc lập:
- TRF-001 chuyển 60.000.000 đồng cho B.
- TRF-002 chuyển 30.000.000 đồng cho C.

Ngân hàng xử lý chiếm dụng tiền theo thứ tự được chấp nhận:

| Mốc | Số dư sổ A | Khoản giữ TRF-001 | Khoản giữ TRF-002 | Số dư khả dụng |
|---|---:|---:|---:|---:|
| Trước hai lệnh | 100.000.000 | 0 | 0 | 100.000.000 |
| Giữ TRF-001 | 100.000.000 | 60.000.000 | 0 | 40.000.000 |
| Giữ TRF-002 | 100.000.000 | 60.000.000 | 30.000.000 | 10.000.000 |
| Ghi sổ TRF-001 | 40.000.000 | 0 | 30.000.000 | 10.000.000 |
| Ghi sổ TRF-002 | 10.000.000 | 0 | 0 | 10.000.000 |

Cả hai lệnh hợp lệ vì tổng tiền gốc 90 triệu không vượt số dư khả dụng 100 triệu. Sau ghi sổ:
- Tài khoản A còn 10 triệu.
- Tài khoản B được ghi Có 60 triệu.
- Tài khoản C được ghi Có 30 triệu.
- Mỗi lệnh có mã giao dịch và bộ bút toán riêng.

Bút toán minh họa cho hai giao dịch nội bộ:

| Bút toán | Nợ | Có |
|---|---:|---:|
| TRF-001: ghi Nợ A | Tiền gửi khách hàng A: 60.000.000 | |
| TRF-001: ghi Có B | | Tiền gửi khách hàng B: 60.000.000 |
| TRF-002: ghi Nợ A | Tiền gửi khách hàng A: 30.000.000 | |
| TRF-002: ghi Có C | | Tiền gửi khách hàng C: 30.000.000 |
| **Tổng** | **90.000.000** | **90.000.000** |

Không gộp hai lệnh thành một giao dịch nếu khách hàng đã xác nhận hai chỉ thị riêng. Đối soát phải giữ được hai mã lệnh, hai lần ghi Nợ và hai lần ghi Có.

## 8. Ví dụ 2: hai lệnh độc lập 60 triệu và 50 triệu vượt số dư

Tài khoản A có 100.000.000 đồng. Hai lệnh độc lập được gửi gần như đồng thời:
- TRF-101 chuyển 60.000.000 đồng.
- TRF-102 chuyển 50.000.000 đồng.

Nếu TRF-101 được chấp nhận và giữ trước:
- Số dư khả dụng sau giữ TRF-101 còn 40 triệu.
- TRF-102 yêu cầu 50 triệu nên không đủ điều kiện.
- TRF-102 bị từ chối hoặc chờ bổ sung tiền theo chính sách.
- TRF-101 tiếp tục xử lý theo trạng thái của nó.

Nếu TRF-102 được chấp nhận trước, kết quả có thể ngược lại: TRF-102 giữ 50 triệu, TRF-101 chỉ còn khả dụng 50 triệu nên không được chấp nhận đủ 60 triệu.

Thứ tự thắng phải được xác định bằng quy tắc tiếp nhận/ưu tiên đã công bố và ghi nhận được, không để hai kênh cùng tự quyết định trên số dư cũ. Ngân hàng không được chấp nhận cả hai lệnh rồi mới phát hiện tổng 110 triệu vượt nguồn.

Nếu khách hàng muốn chia lệnh hoặc giảm số tiền, cần chỉ thị mới/điều chỉnh hợp lệ và xác thực theo quy tắc; không tự giảm một lệnh đã xác nhận.

## 9. Thứ tự xử lý khi nhiều lệnh đến đồng thời

Khi nhiều lệnh cạnh tranh cùng nguồn tiền, ngân hàng cần có quy tắc quyết định thứ tự:
- Thời điểm ngân hàng tiếp nhận chỉ thị hợp lệ.
- Thứ tự cấp số giao dịch/sequence tại tài khoản.
- Mức ưu tiên được khách hàng đăng ký, ví dụ lương hoặc nghĩa vụ đến hạn.
- Quy tắc ưu tiên riêng cho thu nợ, phong tỏa hoặc lệnh pháp lý.
- Hạn mức và điều kiện sản phẩm.
- Cơ chế xử lý khi hai lệnh có cùng thời điểm tiếp nhận.

Không mặc nhiên ưu tiên lệnh có số tiền nhỏ hơn, lệnh từ kênh số hoặc lệnh đến từ nhân viên ngân hàng. Nếu doanh nghiệp có ma trận ưu tiên, phải kiểm tra người đăng ký và phạm vi ủy quyền.

Nếu một lệnh ưu tiên cao hơn được xử lý trước, các lệnh còn lại phải kiểm tra lại số dư và hạn mức sau khi lệnh ưu tiên đã chiếm dụng tiền. Kết quả từ chối cần nêu rõ thiếu số dư, vượt hạn mức hay thiếu quyền.

## 10. Phân biệt retry cùng một lệnh với hai lệnh hợp lệ

Đây là kiểm soát quan trọng nhất khi tải cao. Khách hàng có thể gửi lại yêu cầu do không nhận được phản hồi; đồng thời khách hàng cũng có thể thực sự muốn tạo hai giao dịch độc lập có cùng số tiền và người nhận.

| Tiêu chí | Retry cùng lệnh | Hai lệnh độc lập |
|---|---|---|
| Mã chỉ thị gốc | Cùng mã giao dịch/khóa chống lặp. | Hai mã riêng. |
| Nội dung | Cùng tài khoản nguồn, người nhận, số tiền, đồng tiền và mục đích. | Có thể giống nhau nhưng mỗi lệnh được xác nhận riêng. |
| Ý định | Một giao dịch được gửi lại để tiếp tục/tra cứu. | Hai lần chuyển tiền có chủ ý. |
| Khoản giữ | Chỉ một khoản giữ cho lệnh gốc. | Mỗi lệnh chiếm dụng số dư riêng. |
| Ghi Nợ | Một lần. | Mỗi lệnh ghi Nợ một lần nếu đủ điều kiện. |
| Phí | Không thu lần hai do retry. | Thu theo từng lệnh nếu biểu phí quy định. |
| Đối soát | Mọi lần gửi lại tham chiếu giao dịch gốc. | Đối chiếu hai mã và hai bộ bút toán riêng. |

Quy tắc:
- Cùng mã và cùng nội dung: trả lại trạng thái của giao dịch gốc; không tạo lệnh mới.
- Cùng mã nhưng đổi số tiền/tài khoản nhận: báo xung đột nội dung; không ghi đè.
- Mã khác và có xác nhận riêng: coi là chỉ thị độc lập; kiểm tra số dư và hạn mức như một lệnh mới.
- Không suy ra retry chỉ từ việc cùng số tiền và cùng người nhận.
- Không suy ra hai lệnh độc lập chỉ từ hai lần bấm nút nếu cả hai mang cùng mã chỉ thị gốc.

Ví dụ TRF-001 chuyển 60 triệu đã ghi sổ nhưng phản hồi bị mất. Khách hàng gửi lại TRF-001:
- Tra cứu mã gốc và bút toán.
- Trả trạng thái đã ghi sổ.
- Không giữ thêm 60 triệu.
- Không ghi Nợ thêm 60 triệu.
- Không thu phí lần thứ hai.

Nếu khách hàng tạo TRF-003 riêng để chuyển thêm 20 triệu cho cùng người nhận, đây là giao dịch độc lập và phải kiểm tra số dư còn lại.

## 11. Cùng mã nhưng nội dung thay đổi

Một yêu cầu gửi lại với cùng mã nhưng thay đổi trường trọng yếu phải bị phát hiện. Các trường trọng yếu gồm:
- Tài khoản nguồn.
- Người thụ hưởng/tài khoản nhận.
- Số tiền.
- Đồng tiền.
- Mục đích hoặc loại giao dịch.
- Ngày giá trị nếu ảnh hưởng nghĩa vụ thanh toán.
- Phí hoặc lựa chọn bên chịu phí nếu làm thay đổi tổng tiền.

Không cho phép TRF-001 ban đầu chuyển 60 triệu cho B nhưng lần retry đổi thành 80 triệu cho C rồi ghi đè lệnh cũ. Hệ thống phải báo xung đột, giữ nguyên chỉ thị ban đầu và yêu cầu tạo lệnh mới có xác nhận/phê duyệt riêng.

Nếu chỉ thay đổi trường mô tả không ảnh hưởng nghĩa vụ, vẫn phải lưu phiên bản và áp dụng quy tắc chỉnh sửa đã công bố.

## 12. Kiểm tra hạn mức đồng thời với số dư

Đủ số dư không đồng nghĩa đủ hạn mức. Một lệnh phải vượt qua cả hai kiểm tra:
- Số dư khả dụng sau khoản giữ.
- Hạn mức mỗi giao dịch.
- Hạn mức ngày của tài khoản/khách hàng.
- Hạn mức người lập hoặc người duyệt.
- Hạn mức kênh, người thụ hưởng hoặc sản phẩm.
- Hạn mức thấu chi nếu được cấp.

Ví dụ khách hàng có hạn mức chuyển trong ngày 100 triệu, đã sử dụng 20 triệu. Hai lệnh mới 50 triệu và 40 triệu đến đồng thời:
- Hạn mức còn lại là 80 triệu.
- Nếu giữ 50 triệu trước, phần hạn mức còn lại là 30 triệu.
- Lệnh 40 triệu tiếp theo vượt hạn mức còn lại và phải bị từ chối/chờ duyệt.
- Nếu 40 triệu được giữ trước, phần còn lại là 40 triệu; lệnh 50 triệu không đủ hạn mức.

Hạn mức được giữ và hạn mức đã sử dụng cần được theo dõi riêng. Khi giao dịch thành công, khoản giữ chuyển thành đã sử dụng; khi giao dịch bị hủy hợp lệ, phần giữ được trả lại đúng một lần.

## 13. Phong tỏa, khoản giữ khác và thấu chi

Kiểm tra số dư phải tính đến các hạn chế:
- Lệnh phong tỏa hợp pháp.
- Khoản giữ từ giao dịch thẻ hoặc giao dịch khác.
- Khoản bảo đảm/cầm cố.
- Khoản tiền dành cho nghĩa vụ đã cam kết.
- Số tiền tối thiểu phải duy trì.
- Hạn mức thấu chi đã được cấp và còn hiệu lực.

Không dùng khoản tiền bị phong tỏa để thanh toán lệnh thông thường. Không xem khoản giữ từ giao dịch thẻ là tiền chưa sử dụng nếu khoản giữ vẫn còn hiệu lực.

Thấu chi chỉ được cộng vào khả năng chi trả khi tài khoản có hợp đồng và hạn mức còn hiệu lực, đúng loại giao dịch và không vượt điều kiện. Phê duyệt nội bộ cho một lệnh chuyển tiền không tự tạo hạn mức tín dụng.

## 14. Ghi sổ và biến động số dư sau khi lệnh được chấp nhận

Với chuyển tiền nội bộ, bút toán ngân hàng minh họa:
- Nợ tiền gửi khách hàng nguồn.
- Có tiền gửi khách hàng nhận.

Với chuyển tiền liên ngân hàng, bút toán có thể:
- Nợ tiền gửi khách hàng nguồn.
- Có phải trả thanh toán/clearing.
- Khi quyết toán: Nợ clearing, Có tiền gửi thanh toán tại ngân hàng đối tác (nostro).

Khoản giữ chưa phải bút toán Nợ/Có cuối cùng. Khi ghi sổ:
- Số dư sổ khách hàng giảm theo số tiền ghi Nợ.
- Khoản giữ liên quan được tất toán.
- Hạn mức giữ chuyển thành hạn mức đã sử dụng.
- Tài khoản nhận được ghi Có theo sự kiện hợp lệ.
- Phí và thuế được ghi riêng theo biểu phí.

Không vừa trừ khoản giữ khỏi số dư khả dụng vừa để khoản giữ tồn tại sau khi số dư sổ đã bị ghi Nợ, nếu công thức số dư đã phản ánh khoản ghi Nợ đó.

## 15. Nhiều lệnh trong cùng một lô doanh nghiệp

Một lô chi lương hoặc thanh toán nhà cung cấp có thể chứa hàng trăm lệnh con từ một tài khoản trung tâm. Cần phân biệt:
- Tổng giá trị lô được phê duyệt.
- Tổng số tiền thực tế đã giữ.
- Tổng số lệnh được ghi sổ.
- Tổng số lệnh bị từ chối.
- Tổng số lệnh đang chờ.
- Tổng phí/thuế.
- Phần tiền chưa phân bổ.

Ví dụ lô có 10 lệnh, tổng 500 triệu, nhưng tài khoản chỉ còn khả dụng 450 triệu. Nếu chính sách cho phép thực hiện một phần, ngân hàng phải áp dụng thứ tự ưu tiên đã được doanh nghiệp phê duyệt. Lô có thể ở trạng thái hoàn tất một phần; không được báo toàn bộ 500 triệu đã chuyển khi chỉ 450 triệu được ghi sổ.

Mỗi lệnh con có mã riêng, khoản giữ riêng và trạng thái riêng. Retry cả file lô không được tạo thêm 10 bộ bút toán. Nếu chỉ một lệnh con bị lỗi, không tự đảo các lệnh con đã thành công.

## 16. Lệnh định kỳ và thu nợ tự động cùng cạnh tranh số dư

Lệnh định kỳ, thu nợ khoản vay, phí dịch vụ và chuyển tiền do khách hàng chủ động có thể cùng chạy trên một tài khoản. Ngân hàng phải xác định thứ tự ưu tiên:
- Lệnh phong tỏa/thu theo quyết định có hiệu lực.
- Khoản đến hạn theo hợp đồng.
- Lệnh định kỳ do khách hàng đăng ký.
- Lệnh chuyển tiền chủ động.
- Phí và nghĩa vụ khác theo hợp đồng.

Đây chỉ là ví dụ nhóm ưu tiên; thứ tự thực tế phải theo hợp đồng, pháp luật và chính sách sản phẩm. Không tự ý đặt lệnh thu nợ lên trước mọi lệnh khác nếu điều khoản không cho phép.

Nếu tài khoản không đủ tiền cho tất cả nghĩa vụ, hệ thống phải áp dụng quy tắc đã công bố: thu một phần, từ chối, chờ bổ sung hoặc đánh dấu quá hạn. Không thu vượt số dư hoặc hạn mức chỉ vì batch chạy trước các kênh khác.

## 17. Giao dịch đã gửi nhưng chưa rõ kết quả

Khi kênh gửi lệnh bị timeout, có thể xảy ra:
- Lệnh chưa đến hệ thống xử lý.
- Lệnh đã được tiếp nhận nhưng chưa giữ tiền.
- Lệnh đã giữ tiền nhưng chưa ghi sổ.
- Lệnh đã ghi sổ nhưng phản hồi bị mất.
- Lệnh đã quyết toán nhưng trạng thái kênh chưa cập nhật.

Không thể phân biệt các trường hợp này bằng việc nhìn thấy timeout. Cần tra cứu theo mã giao dịch gốc và kiểm tra:
- Trạng thái tiếp nhận.
- Khoản giữ.
- Bút toán Nợ/Có.
- Hạn mức đã chiếm dụng.
- Trạng thái clearing/settlement.
- Dòng return/reversal nếu có.

Trong khi chưa rõ:
- Giữ trạng thái pending/unknown.
- Không phát lại bằng một mã mới.
- Không giải phóng khoản giữ nếu nghĩa vụ chưa được xác định.
- Không thông báo thành công hoặc thất bại khi chưa đủ bằng chứng.
- Đưa giao dịch vào danh sách tra soát theo SLA.

## 18. Hai lệnh độc lập cùng số tiền và cùng người nhận

Ví dụ khách hàng chủ động chuyển hai lần 20 triệu cho cùng nhà cung cấp, một lần để thanh toán hóa đơn A và một lần thanh toán hóa đơn B. Hai lệnh có mã riêng và nội dung/chứng từ riêng.

Ngân hàng phải:
- Xử lý hai chỉ thị riêng nếu mỗi lệnh được xác thực và đủ điều kiện.
- Chiếm dụng tổng 40 triệu.
- Ghi Nợ tài khoản nguồn hai lần, mỗi lần 20 triệu.
- Ghi Có người nhận hai lần hoặc theo cơ chế hạch toán phù hợp.
- Thu phí theo từng lệnh nếu biểu phí quy định.
- Lưu hai reference riêng để tra soát.

Không tự động gộp hai lệnh chỉ vì trùng người nhận và số tiền. Nếu hệ thống phát hiện mẫu giao dịch có rủi ro trùng do khách hàng bấm lặp, có thể yêu cầu xác nhận bổ sung theo chính sách chống gian lận; nhưng sau khi xác nhận hai chỉ thị độc lập, phải xử lý riêng.

## 19. Hủy, từ chối và giải phóng khoản giữ

Khi lệnh bị từ chối hoặc hủy trước ghi sổ:
- Không tạo bút toán chuyển tiền cuối.
- Giải phóng đúng khoản giữ theo mã giao dịch.
- Trả lại hạn mức giữ theo quy tắc.
- Không giải phóng khoản giữ của giao dịch khác.
- Không giải phóng hai lần khi có nhiều callback hoặc retry.
- Lưu lý do và thời điểm.

Nếu lệnh đã gửi đối tác, cần xác nhận trạng thái hủy/recall. Chỉ gửi yêu cầu hủy không đồng nghĩa tiền đã được giải phóng. Nếu đối tác đã quyết toán, xử lý return/refund thay vì coi lệnh là chưa từng thực hiện.

## 20. Giao dịch hoàn/đảo và cập nhật số dư

Nếu lệnh đã ghi sổ và sau đó được hoàn:
- Tiền phải thực sự về hoặc có căn cứ ứng hoàn.
- Tạo giao dịch hoàn mới tham chiếu mã gốc.
- Ghi Có tài khoản khách hàng theo số tiền được hoàn.
- Xử lý phí/thuế riêng.
- Cập nhật hạn mức theo chính sách, không tự động xóa lịch sử sử dụng.
- Giữ cả giao dịch gốc và giao dịch hoàn trong sao kê.

Nếu giao dịch gốc đã ghi Nợ 60 triệu, việc hoàn 60 triệu là một phát sinh Có mới. Không xóa dòng Nợ gốc. Nếu hoàn một phần 20 triệu, số tiền chưa hoàn vẫn là 40 triệu và phải được theo dõi riêng.

## 21. Xử lý tài khoản có nhiều loại số dư và nghĩa vụ

Một tài khoản có thể có:
- Số dư sổ.
- Số dư khả dụng.
- Khoản giữ giao dịch thẻ.
- Khoản giữ chuyển tiền.
- Khoản phong tỏa.
- Khoản cam kết thanh toán.
- Hạn mức thấu chi.
- Hạn mức chuyển tiền ngày.

Mỗi thành phần phải có mã tham chiếu, số tiền, ngày tạo, thời hạn, trạng thái và quy tắc giải phóng. Không cộng các loại hạn mức với nhau nếu không cùng bản chất. Hạn mức chuyển tiền là giới hạn giao dịch, không phải tiền có sẵn trong tài khoản.

Ví dụ tài khoản có 200 triệu số dư sổ, 30 triệu phong tỏa, 20 triệu giữ thẻ, 40 triệu giữ chuyển tiền. Số dư khả dụng là 110 triệu nếu không có nghĩa vụ khác và không tính thấu chi. Không thể cho một lệnh chuyển 120 triệu đi qua chỉ vì số dư sổ là 200 triệu.

## 22. Tải cao và chỉ tiêu độ trễ

Trong giờ cao điểm, số lượng lệnh có thể tăng mạnh do trả lương, thanh toán nhà cung cấp, ngày đáo hạn, ngày trả nợ hoặc ngày cuối tháng. Ngân hàng cần theo dõi theo loại giao dịch và theo tài khoản:
- Thời gian kiểm tra số dư và hạn mức.
- Thời gian tạo khoản giữ.
- Thời gian từ tiếp nhận đến ghi sổ.
- Thời gian đồng bộ sổ phụ và GL.
- Thời gian nhận phản hồi đối tác.
- Thời gian tra cứu giao dịch unknown.
- Độ trễ p95/p99.
- Tỷ lệ lệnh timeout, pending, rejected và duplicate.
- Số khoản giữ tồn đọng và tuổi tồn đọng.

Ngưỡng minh họa có thể là:
- 95% lệnh nội bộ đủ điều kiện được xác nhận tiếp nhận/giữ tiền trong 1 giây.
- 99% lệnh nội bộ đã ghi sổ được phản ánh trên số dư và lịch sử giao dịch trong 3 giây.
- 99% trạng thái từ đối tác được cập nhật vào hồ sơ trong 5 giây sau khi nhận callback hợp lệ.
- Giao dịch unknown vượt SLA được đưa vào hàng đợi tra soát và có người chịu trách nhiệm.

Đây không phải chuẩn chung cho mọi ngân hàng; SLA phải được thống nhất theo sản phẩm, kênh và tuyến. Không đánh đổi tính đúng số dư để đạt thời gian phản hồi.

## 23. Kiểm soát tính đúng của số dư khi tải cao

Ngân hàng phải bảo đảm:
- Các kênh cùng dùng một nguồn số dư và khoản giữ có hiệu lực.
- Một khoản giữ được tạo đúng một lần.
- Kiểm tra số dư và chiếm dụng tiền được quyết định nhất quán.
- Số dư được tính lại sau mỗi giao dịch đã giữ hoặc ghi sổ.
- Giao dịch có phí phải kiểm tra tổng tiền ghi Nợ.
- Hạn mức giữ và hạn mức đã sử dụng không bị cộng trùng.
- Lệnh đang pending không bị xem là thất bại khi chưa có bằng chứng.
- Retry không tạo thêm khoản giữ, bút toán hoặc phí.
- Hai lệnh độc lập vẫn được xử lý riêng và cộng dồn.
- Không ghi sổ vượt số dư khả dụng nếu không có hạn mức thấu chi hợp lệ.
- Không để tài khoản khách hàng và GL lệch một phía.
- Các lệnh ưu tiên và khoản phong tỏa được áp dụng đúng phạm vi.

Nếu có lỗi cập nhật, phải giữ trạng thái chờ xử lý và ngăn sử dụng lại phần tiền chưa rõ. Không tự cộng lại số dư để làm cho giao diện hiển thị đủ tiền khi giao dịch có thể đã ghi sổ.

## 24. Đối soát cuối ngày và xử lý chênh lệch

Đối soát cần kiểm tra:
- Số dư đầu ngày và cuối ngày.
- Tổng phát sinh Nợ/Có theo từng tài khoản.
- Khoản giữ đầu/cuối kỳ và khoản được giải phóng.
- Hạn mức ngày đã sử dụng, giữ chỗ và còn lại.
- Danh sách lệnh thành công, bị từ chối, hủy, pending và unknown.
- Bút toán nội bộ và clearing/nostro.
- Giao dịch retry và số lần gửi.
- Giao dịch hoàn/đảo.
- Lệnh từ từng kênh.
- Chênh lệch giữa sổ phụ và GL.

Nếu tổng Nợ/Có toàn ngày cân bằng nhưng một tài khoản bị ghi Nợ hai lần, đối soát tổng không đủ để phát hiện. Phải kiểm tra theo mã giao dịch, tài khoản nguồn, tài khoản nhận và khóa chống lặp.

Mỗi khoản chênh lệch cần có:
- Mã ngoại lệ.
- Tài khoản và giao dịch liên quan.
- Số tiền/đồng tiền.
- Thời điểm phát sinh.
- Trạng thái đối tác.
- Người xử lý và SLA.
- Bằng chứng đóng.
- Bút toán điều chỉnh nếu cần.

Không dùng bút toán tổng để ép số dư khớp khi chưa xác định nguyên nhân.

## 25. Hồ sơ và dấu vết cần lưu

| Nhóm dữ liệu | Nội dung |
|---|---|
| Tài khoản | Chủ tài khoản, số dư sổ, số dư khả dụng, phong tỏa và đồng tiền. |
| Lệnh | Mã giao dịch, mã chỉ thị gốc, kênh, số tiền, người nhận và mục đích. |
| Chống lặp | Idempotency key, request ID, partner reference và hash nội dung trọng yếu. |
| Thời gian | Thời điểm tạo, xác thực, tiếp nhận, giữ tiền, ghi sổ và phản hồi. |
| Số dư | Số dư trước/sau, khoản giữ trước/sau và tổng tiền cần ghi Nợ. |
| Hạn mức | Hạn mức chuẩn, đã dùng, giữ chỗ, còn lại và ngày hạn mức. |
| Quyền | Người lập, người duyệt, chữ ký và phạm vi ủy quyền. |
| Bút toán | Bộ bút toán Nợ/Có, GL, sổ phụ và tài khoản clearing. |
| Trạng thái | Pending, accepted, posted, settled, rejected, cancelled, returned và unknown. |
| Ngoại lệ | Mã lỗi, lý do từ chối, timeout, retry, recall và xử lý thủ công. |
| Đối soát | Kết quả match, chênh lệch, người xử lý, SLA và bằng chứng đóng. |

Dữ liệu phải cho phép dựng lại tại thời điểm lệnh được chấp nhận: số dư khả dụng là bao nhiêu, các khoản giữ nào đang tồn tại, lệnh nào được xử lý trước, hạn mức còn lại bao nhiêu và vì sao lệnh tiếp theo được chấp nhận hoặc từ chối.

## 26. Tiêu chí nghiệm thu nghiệp vụ

| Tình huống kiểm thử | Điều kiện và thao tác | Kết quả phải đạt |
|---|---|---|
| Một lệnh đơn | Tài khoản có 100 triệu, lệnh 60 triệu. | Giữ/ghi Nợ 60 triệu một lần; số dư khả dụng còn 40 triệu. |
| Hai lệnh đủ nguồn | Tài khoản 100 triệu, hai lệnh độc lập 60 và 30 triệu. | Cả hai được chấp nhận; số dư cuối 10 triệu; hai mã và hai bộ bút toán riêng. |
| Hai lệnh vượt nguồn | Tài khoản 100 triệu, hai lệnh độc lập 60 và 50 triệu. | Chỉ lệnh được chấp nhận trước chiếm dụng tiền; lệnh còn lại không được vượt nguồn. |
| Nhiều kênh | Mobile giữ 40 triệu, Internet Banking yêu cầu 50 triệu, thu nợ yêu cầu 20 triệu. | Khả dụng lần lượt 60, 10 và 10 triệu; lệnh 20 triệu không được dùng số dư cũ 100 triệu. |
| Có phí và thuế | Chuyển 80 triệu, phí 10.000, thuế 1.000. | Kiểm tra đủ 80.011.000 đồng; không chỉ kiểm tra tiền gốc. |
| Có phong tỏa | Số dư sổ 200 triệu, phong tỏa 30 triệu. | Không dùng 30 triệu phong tỏa để thanh toán. |
| Có khoản giữ thẻ | Số dư 200 triệu, hold thẻ 20 triệu. | Số dư khả dụng giảm 20 triệu cho đến khi hold được giải phóng/ghi sổ. |
| Có thấu chi | Tài khoản có hạn mức thấu chi còn hiệu lực. | Chỉ cộng phần hạn mức được phép sử dụng cho đúng sản phẩm/giao dịch. |
| Hạn mức ngày | Hạn mức 100 triệu, đã dùng 20 triệu, hai lệnh 50 và 40 triệu. | Cộng dồn cả khoản giữ; không để tổng sử dụng vượt hạn mức còn lại. |
| Giữ tiền trước ghi sổ | Lệnh 60 triệu đã giữ, chưa ghi sổ. | Số dư sổ không đổi; khả dụng giảm 60 triệu. |
| Ghi sổ sau giữ | Lệnh 60 triệu được ghi Nợ. | Số dư sổ giảm 60 triệu; hold được tất toán; không trừ hai lần. |
| Hủy trước ghi sổ | Lệnh đang giữ 60 triệu bị hủy hợp lệ. | Hold giải phóng một lần; số dư sổ không đổi; khả dụng phục hồi. |
| Timeout trước phản hồi | Lệnh gửi đi nhưng kênh timeout. | Tra cứu mã gốc; giữ pending nếu chưa rõ; không phát lệnh mới bằng mã khác. |
| Retry cùng mã | TRF-001 60 triệu đã ghi sổ, gửi lại cùng mã. | Trả kết quả gốc; không giữ, ghi Nợ hoặc thu phí lần hai. |
| Cùng mã đổi số tiền | TRF-001 gửi lại với 80 triệu thay vì 60 triệu. | Báo xung đột nội dung; không ghi đè lệnh gốc. |
| Hai lệnh độc lập cùng số tiền | TRF-002 và TRF-003 mỗi lệnh 20 triệu, có xác nhận riêng. | Ghi nhận hai lệnh riêng nếu đủ nguồn và hạn mức. |
| Cùng người nhận | Hai lệnh riêng cùng người nhận và số tiền. | Không tự gộp; xác minh thêm nếu chính sách chống gian lận yêu cầu. |
| Nhiều người duyệt | Lệnh doanh nghiệp cần hai chữ ký. | Chỉ chiếm dụng/ghi sổ theo thời điểm và quy tắc đã công bố; thiếu chữ ký thì không thực hiện. |
| Lệnh ưu tiên | Có lệnh thu nợ và lệnh chuyển tiền cùng đến. | Áp dụng đúng thứ tự ưu tiên theo hợp đồng/chính sách; lưu dấu vết. |
| Lô doanh nghiệp thiếu nguồn | Tổng lô 500 triệu, khả dụng 450 triệu. | Chỉ xử lý phần được phép theo thứ tự ưu tiên; trạng thái lô hoàn tất một phần. |
| Một lệnh con thất bại | 9 lệnh thành công, 1 lệnh bị từ chối. | Giữ kết quả 9 lệnh; xử lý riêng lệnh lỗi; không đảo cả lô. |
| Lệnh định kỳ | Lệnh định kỳ chạy cùng thời điểm với lệnh chủ động. | Cả hai cùng kiểm tra số dư và hạn mức theo thứ tự đã quy định. |
| Thu nợ tự động | Khoản vay đến hạn khi số dư không đủ. | Thu một phần/từ chối/quá hạn theo hợp đồng; không ghi nợ vượt nguồn. |
| Giao dịch đã gửi đối tác | Lệnh chưa có phản hồi cuối. | Giữ trạng thái unknown/pending; không giải phóng tiền khi nghĩa vụ chưa rõ. |
| Đối tác trả lại | Tiền hoàn có reference giao dịch gốc. | Ghi nhận return/refund một lần; liên kết giao dịch gốc và cập nhật số dư. |
| Hoàn một phần | Giao dịch 100 triệu được hoàn 40 triệu. | Ghi Có 40 triệu; theo dõi còn 60 triệu chưa hoàn. |
| Hai lệnh đồng thời | Hai lệnh cùng kiểm tra tài khoản tại một thời điểm. | Không cùng sử dụng một số dư cũ; kết quả chiếm dụng có thứ tự xác định. |
| Sổ phụ và GL | Hai lệnh độc lập được ghi sổ. | Tổng Nợ/Có cân; từng tài khoản phụ và GL khớp. |
| Tải cao | Nhiều kênh gửi lệnh đồng thời trong giờ cao điểm. | Không vượt số dư/hạn mức, không ghi trùng; p95/p99 theo SLA. |
| Đối soát cuối ngày | Có lệnh thành công, retry, pending và return. | Số dư, hold, hạn mức, bút toán và trạng thái đối tác khớp; ngoại lệ có người xử lý. |

Nghiệm thu chỉ đạt khi mọi kênh cùng tính trên số dư khả dụng đã trừ khoản giữ có hiệu lực; kiểm tra và chiếm dụng tiền được quyết định nhất quán; phí, thuế, phong tỏa và hạn mức được tính đủ; ghi sổ chuyển hold thành phát sinh mà không trừ hai lần; retry cùng mã chỉ trả kết quả giao dịch gốc; hai lệnh độc lập được xử lý và cộng dồn riêng; giao dịch chưa rõ kết quả không bị phát lại mù quáng; và số dư khách hàng, sổ phụ, GL cùng đối soát cuối ngày giải thích được từng biến động.
