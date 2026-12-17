# Điều kiện được sửa trước và sau khi giao dịch hoàn tất

Trong nghiệp vụ ngân hàng, quyền sửa một giao dịch phụ thuộc vào trạng thái xử lý, bản chất sai lệch và thời điểm bút toán đã được ghi nhận. Khi lệnh còn là bản nháp hoặc chưa được gửi thực hiện, ngân hàng có thể cho phép sửa một số trường theo quyền và quy trình phê duyệt. Khi lệnh đã được ghi sổ, gửi clearing hoặc settlement, việc thay đổi trực tiếp dữ liệu gốc có thể làm mất dấu dòng tiền và khiến số dư, hạn mức, báo cáo không còn giải thích được. Khi đó, ngân hàng phải dùng nghiệp vụ hủy, recall, return, reversal hoặc adjustment phù hợp với trạng thái và quy định.

Nguyên tắc cốt lõi là giữ nguyên bằng chứng về điều gì đã được yêu cầu, điều gì đã được ngân hàng xử lý và điều gì được sửa sau đó. Một giao dịch hoàn tất không được biến mất khỏi lịch sử chỉ vì có sai sót. Giao dịch điều chỉnh phải tham chiếu giao dịch gốc, có lý do, thẩm quyền, ngày hạch toán/ngày giá trị và bút toán đối ứng rõ ràng. Retry cùng một lệnh không tạo giao dịch mới; hai chỉ thị hợp lệ độc lập vẫn là hai giao dịch riêng dù có cùng tài khoản, người nhận và số tiền.

## 1. Phân biệt sửa, hủy, đảo, hoàn và điều chỉnh

Các thao tác này có tác động khác nhau. Không dùng từ “sửa giao dịch” để mô tả tất cả.

| Thao tác | Bản chất nghiệp vụ | Khi thường được dùng |
|---|---|---|
| Sửa (edit/amend) | Thay đổi dữ liệu của lệnh chưa tạo hiệu lực ghi sổ hoặc còn được phép thay đổi theo trạng thái. | Sửa người thụ hưởng, số tiền, ngày thực hiện khi lệnh còn nháp/chờ duyệt và quy tắc cho phép. |
| Hủy (cancel) | Dừng lệnh trước khi giao dịch không còn khả năng hủy theo kênh/thanh toán. | Lệnh nháp, chờ duyệt hoặc đã xếp hàng nhưng chưa thực hiện và còn cửa sổ hủy. |
| Đảo (reverse) | Ghi nhận bút toán đối ứng để triệt tiêu toàn bộ/một phần tác động của bút toán gốc. | Giao dịch đã ghi sổ sai hoặc cần đảo theo quy trình kế toán. |
| Hoàn trả (return/refund) | Tiền được trả lại qua một giao dịch hoặc cơ chế thanh toán có tham chiếu giao dịch gốc. | Lệnh bị ngân hàng nhận trả về, hoàn tiền thẻ hoặc hoàn khoản đã thu. |
| Thu hồi (recall/recovery) | Yêu cầu bên liên quan dừng hoặc trả lại tiền đã gửi; kết quả phụ thuộc trạng thái thanh toán và bên nhận. | Chuyển tiền đã gửi/settlement nhưng phát hiện sai hoặc có yêu cầu thu hồi hợp lệ. |
| Điều chỉnh (adjustment) | Ghi một bút toán hoặc dữ liệu điều chỉnh có căn cứ, không sửa mất sự kiện gốc. | Sai phí, sai ngày giá trị, sai tài khoản hạch toán hoặc chênh lệch đã xác minh. |

Ví dụ: lệnh chuyển tiền chưa được gửi đi và khách hàng phát hiện sai số tiền có thể được sửa theo quy trình. Nếu tiền đã ghi nợ và chuyển sang ngân hàng nhận, ngân hàng không được mở lệnh cũ rồi đổi số tiền/người nhận; phải tra soát, recall hoặc xử lý hoàn/đảo phù hợp.

## 2. Xác định giao dịch đã hoàn tất ở cấp nào

“Hoàn tất” có thể được dùng cho nhiều mốc khác nhau: lệnh đủ duyệt, bút toán tài khoản khách hàng đã ghi, clearing đã chấp nhận, settlement đã xong hoặc người nhận đã được ghi có. Cần nêu rõ mốc nào là mốc hoàn tất theo sản phẩm.

| Mốc | Ý nghĩa | Khả năng sửa/hủy |
|---|---|---|
| Nháp | Chưa gửi vào quy trình thực hiện. | Có thể sửa theo quyền người lập. |
| Đã gửi duyệt | Lệnh đang chờ phê duyệt. | Có thể rút/hủy hoặc sửa bằng phiên bản mới theo quy tắc. |
| Đã đủ duyệt, chưa thực hiện | Đã đạt quorum nhưng chưa ghi nợ/gửi thanh toán. | Có thể hủy nếu chính sách cho phép; sửa nội dung trọng yếu thường cần duyệt lại. |
| Đã xếp hàng/chờ gửi | Lệnh đã được chấp nhận thực hiện nhưng chưa gửi ra mạng lưới. | Có thể còn cửa sổ dừng; phải xác nhận lệnh chưa được gửi. |
| Đã ghi nợ khách hàng | Số dư sổ cái/khả dụng đã bị tác động. | Không sửa dữ liệu gốc; kiểm tra khả năng hủy/đảo và trạng thái clearing. |
| Đã gửi clearing | Thông điệp đã rời ngân hàng gửi. | Thường phải dùng recall/cancel request theo quy tắc mạng lưới; không đảm bảo dừng được. |
| Đã settlement | Nghĩa vụ giữa các bên đã được quyết toán. | Xử lý bằng return/refund/recovery hoặc giao dịch mới có căn cứ. |
| Người nhận đã được ghi có | Tiền đã vào tài khoản người hưởng theo xác nhận. | Không thể sửa lệnh gốc; thu hồi/hoàn trả phụ thuộc bên nhận và thẩm quyền. |
| Đã đối soát/đóng | Kết quả đã được xác nhận và hồ sơ đóng. | Chỉ mở xử lý lại theo quy trình điều chỉnh/tra soát có kiểm soát. |

Một lệnh liên ngân hàng có thể đã ghi nợ khách hàng nhưng chưa settlement. Điều đó không có nghĩa có thể sửa như bản nháp; cần kiểm tra trạng thái thông điệp, clearing và cửa sổ hủy. Trạng thái trên giao diện khách hàng phải phản ánh đúng định nghĩa của dịch vụ.

## 3. Phân loại sai lệch trước khi chọn cách sửa

Không phải mọi sai lệch đều được xử lý bằng cách sửa cùng một trường. Cần phân loại nguyên nhân và xác định dữ liệu nào là sai.

| Loại sai lệch | Ví dụ | Hướng xử lý thường gặp |
|---|---|---|
| Lỗi nhập liệu trước thực hiện | Sai tên người nhận trong bản nháp. | Sửa lệnh, xác nhận lại dữ liệu và duyệt theo quy tắc. |
| Khách hàng đổi ý | Muốn đổi số tiền khi lệnh chưa thực hiện. | Rút/hủy lệnh cũ hoặc sửa theo trạng thái; lưu yêu cầu khách hàng. |
| Sai chỉ thị đã được duyệt | Người lập nhập sai tài khoản nguồn/đích. | Không tự đổi sau duyệt; hủy nếu còn được phép và lập/duyệt lại. |
| Lỗi xử lý của ngân hàng | Hệ thống ghi nợ sai số tiền so với chỉ thị. | Điều tra, giữ chứng cứ, điều chỉnh/đảo có phê duyệt và xử lý khiếu nại. |
| Lỗi đối tác/clearing | Bên nhận trả giao dịch hoặc gửi trạng thái không khớp. | Tra soát theo mã gốc, return/reversal theo quy tắc. |
| Sai phí/tỷ giá | Phí thu sai biểu phí hoặc dùng sai tỷ giá. | Tính lại, ghi bút toán điều chỉnh và thông báo nếu cần. |
| Sai ngày hạch toán/ngày giá trị | Giao dịch bị gán sai ngày nghiệp vụ. | Điều chỉnh ngày có căn cứ, phê duyệt và đánh giá lãi/phí/báo cáo. |
| Trùng ghi nợ | Retry cùng lệnh tạo hai bút toán. | Xác định giao dịch trùng, đảo phần ghi nợ thừa và khôi phục số dư/hạn mức. |
| Hai lệnh độc lập bị nhầm là trùng | Khách hàng có hai chỉ thị riêng cùng số tiền. | Giữ cả hai nếu hợp lệ; không đảo một lệnh chỉ vì dữ liệu giống nhau. |

Phải lưu ai phát hiện sai lệch, phát hiện khi nào, căn cứ xác định và ảnh hưởng dự kiến đến khách hàng/tài khoản/kế toán.

## 4. Điều kiện sửa khi lệnh còn là bản nháp

Ở trạng thái nháp, lệnh chưa được gửi để ngân hàng thực hiện. Người lập có thể sửa các trường được phép nếu còn quyền trên tài khoản, sản phẩm và loại giao dịch.

Các kiểm tra tối thiểu:

- Người sửa là người lập hoặc người được cấp quyền sửa lệnh nháp.
- Lệnh chưa gửi duyệt, chưa giữ tiền hoặc chưa phát sinh bút toán ngoài dự kiến.
- Tài khoản nguồn, người thụ hưởng, đồng tiền và sản phẩm còn hợp lệ.
- Số tiền mới không vượt số dư khả dụng/hạn mức theo quy tắc.
- Ngày thực hiện/ngày giá trị nằm trong lịch cho phép.
- Thay đổi được lưu thành phiên bản hoặc nhật ký trước/sau.
- Khi gửi duyệt, nội dung mới được dùng để tính quorum và hạn mức.

Ví dụ: khách hàng lập lệnh chuyển 12 triệu nhưng chưa gửi duyệt, sau đó sửa thành 15 triệu. Hệ thống lưu số tiền cũ 12 triệu, số tiền mới 15 triệu, người sửa và thời điểm; kiểm tra lại số dư/hạn mức và đưa bản 15 triệu vào phê duyệt. Không có bút toán ghi nợ 12 triệu.

## 5. Điều kiện sửa khi lệnh đã gửi duyệt nhưng chưa thực hiện

Lệnh đã gửi duyệt có thể đã được một hoặc nhiều người phê duyệt. Mọi thay đổi ảnh hưởng quyết định thanh toán phải làm rõ hiệu lực của các lượt duyệt trước.

| Trường thay đổi | Cách xử lý thường cần áp dụng |
|---|---|
| Số tiền | Hủy hiệu lực các lượt duyệt bị ảnh hưởng và yêu cầu duyệt lại theo số tiền mới. |
| Tài khoản nguồn | Kiểm tra quyền, số dư, hạn mức và chủ tài khoản mới; thường phải duyệt lại. |
| Người thụ hưởng/tài khoản nhận | Thay đổi đích tiền là trọng yếu; phải xác nhận và duyệt lại. |
| Đồng tiền/tỷ giá | Tính lại số tiền quy đổi, phí và cấp phê duyệt. |
| Ngày thực hiện | Kiểm tra ngày giá trị, cut-off và quyền/hạn mức ở ngày mới. |
| Nội dung tham chiếu không ảnh hưởng thanh toán | Có thể cho phép sửa nếu chính sách xác định không trọng yếu và vẫn lưu dấu vết. |

Nếu chỉ một trường mô tả không ảnh hưởng quyết định được phép sửa, cần ghi rõ trường đó trong danh mục trường không trọng yếu. Không tự coi tên người nhận hoặc số tài khoản là thông tin mô tả.

Sau khi sửa, lệnh phải có phiên bản mới; các lượt duyệt phải tham chiếu phiên bản mà người duyệt đã xem. Không dùng chữ ký/phê duyệt của phiên bản cũ để hợp thức hóa nội dung mới nếu chính sách yêu cầu duyệt lại.

## 6. Điều kiện hủy lệnh trước khi ghi sổ

Hủy trước ghi sổ có thể áp dụng khi lệnh chưa được thực hiện và kênh còn cho phép dừng. Cần xác định lệnh đã được gửi đến bộ phận thực hiện hoặc hệ thống thanh toán chưa.

| Trạng thái | Điều kiện và kết quả |
|---|---|
| Nháp | Người có quyền hủy; không có bút toán tiền. |
| Chờ duyệt | Người lập/người có quyền rút lệnh; hủy các lượt duyệt còn chờ theo quy tắc. |
| Đủ duyệt, chưa gửi thực hiện | Kiểm tra quyền hủy và trạng thái hàng đợi; nếu hủy thành công, không ghi nợ. |
| Đang xếp hàng | Xác nhận lệnh chưa được gửi/không còn khả năng gửi; nếu chưa chắc, chuyển trạng thái chờ xác minh. |
| Đã gửi clearing | Không coi thao tác hủy nội bộ là đã hủy thanh toán; cần gửi yêu cầu cancel/recall và chờ kết quả. |

Khi hủy thành công trước ghi sổ, hệ thống phải giải phóng khoản giữ và hạn mức theo chính sách, cập nhật trạng thái, lưu lý do/người hủy và thông báo phù hợp. Nếu lệnh đã ghi nợ, không được chỉ đổi trạng thái thành “Cancelled” mà không có bút toán/đối soát tương ứng.

## 7. Điều kiện sửa sau khi lệnh đã ghi nợ hoặc ghi có

Sau khi bút toán đã được ghi vào sổ tài khoản, dữ liệu gốc là bằng chứng về giao dịch đã phát sinh. Không được ghi đè số tiền, tài khoản nguồn/đích, ngày hạch toán hoặc trạng thái đã ghi sổ.

Việc xử lý phụ thuộc loại sai lệch:

- Sai số tiền ghi nợ: xác định phần chênh; đảo/điều chỉnh phần sai bằng bút toán có tham chiếu.
- Ghi nợ nhầm tài khoản: điều tra quyền và chỉ thị; ghi nhận bút toán điều chỉnh theo thẩm quyền, không đổi tài khoản trên bút toán gốc.
- Ghi có nhầm người nhận: tra soát/thu hồi; nếu đã ghi có, cần xử lý theo quy định và sự chấp thuận/thẩm quyền phù hợp.
- Sai phí: ghi hoàn phí hoặc thu bổ sung theo biểu phí và thỏa thuận; không sửa số tiền giao dịch gốc.
- Sai ngày giá trị: thực hiện điều chỉnh back-value/forward-value nếu được phép, kèm tính lại lãi và báo cáo.
- Sai mô tả kế toán: dùng bút toán phân loại lại có tham chiếu, giữ nguyên dấu vết bút toán cũ.

Nếu giao dịch đã settlement, mọi khoản thu hồi hoặc hoàn trả phải được theo dõi như một giao dịch mới liên kết giao dịch gốc. Không sửa lịch sử để thể hiện như thể giao dịch chưa từng xảy ra.

## 8. Xử lý khi giao dịch đang clearing hoặc chưa có kết quả cuối

Đây là vùng dễ nhầm giữa “đã gửi” và “đã hoàn tất”. Ngân hàng phải xác định chính xác trạng thái ở hệ thống thanh toán và khả năng dừng lệnh.

| Tình trạng | Hành động phù hợp |
|---|---|
| Đã ghi nợ nhưng chưa gửi clearing | Kiểm tra hàng đợi và khả năng dừng; nếu dừng được, xử lý hủy/đảo theo trạng thái. |
| Đã gửi thông điệp, chưa có ACK | Tra cứu theo mã gốc; không gửi lệnh mới. |
| Clearing đã chấp nhận, chưa settlement | Gửi yêu cầu cancel/recall nếu mạng lưới cho phép; chờ phản hồi chính thức. |
| Settlement chưa rõ | Đối chiếu clearing/nostro và ngân hàng nhận; không kết luận thất bại chỉ vì timeout. |
| Bên nhận đã ghi có | Không sửa lệnh gốc; yêu cầu hoàn trả/thu hồi theo quy trình. |
| Bị return | Ghi nhận khoản tiền trả về với mã tham chiếu; cập nhật số dư theo ngày thực tế/quy tắc. |

Trong thời gian chờ, giao dịch phải ở trạng thái pending/unknown/recall requested tương ứng. Nếu khách hàng cần chuyển tiền thay thế, ngân hàng phải xác định lệnh gốc đã bị hủy/return chưa và kiểm tra số dư sau đó; không cho gửi lệnh mới chỉ dựa trên suy đoán lệnh cũ thất bại.

## 9. Chọn reversal, return, refund hay adjustment

| Tình huống | Cơ chế thường phù hợp | Điều cần xác nhận |
|---|---|---|
| Bút toán nội bộ ghi sai và có thể đảo trong sổ | Reversal | Đảo toàn phần/một phần, mã gốc và thời điểm. |
| Chuyển liên ngân hàng bị ngân hàng nhận trả | Return | Mã return, số tiền thực về, phí và ngày giá trị. |
| Giao dịch thẻ được merchant hoàn | Refund | Giao dịch mua gốc, mã refund, clearing/settlement. |
| Thu phí sai | Fee adjustment/refund | Biểu phí, khách hàng chịu phí và số tiền cần hoàn. |
| Sai phân loại tài khoản GL | Accounting adjustment/reclassification | Tài khoản đúng, bút toán đối ứng và phê duyệt kế toán. |
| Gửi nhầm người nhận đã ghi có | Recall/recovery/request for return | Trạng thái ngân hàng nhận, căn cứ và khả năng thu hồi. |

Không dùng reversal nội bộ để giả lập việc tiền đã quay về từ ngân hàng nhận nếu clearing chưa xác nhận. Không gọi một yêu cầu recall là return; chỉ ghi nhận return khi có kết quả và bút toán tương ứng.

## 10. Điều kiện đảo toàn phần và đảo một phần

Reversal phải xác định rõ phạm vi và số tiền. Một giao dịch có thể được đảo toàn phần hoặc chỉ đảo một phần.

| Loại | Quy tắc | Ví dụ |
|---|---|---|
| Đảo toàn phần | Tổng bút toán đảo bằng tác động tiền gốc được phép đảo. | Ghi nợ nhầm 50 triệu, đảo đủ 50 triệu. |
| Đảo một phần | Chỉ đảo phần sai/được chấp thuận; phần còn lại vẫn tồn tại. | Ghi nợ 50 triệu nhưng chỉ 10 triệu bị thu thừa; đảo 10 triệu. |
| Đảo phí riêng | Đảo phần phí, không đảo tiền chuyển nếu tiền gốc đúng. | Thu phí 20.000 thay vì 10.000; hoàn 10.000. |
| Đảo nhiều leg | Liên kết tất cả leg cần đảo; xác định leg nào đã settlement. | Một lệnh chia 30/20 triệu; chỉ leg 20 triệu bị trả. |

Không đảo vượt số tiền đã ghi sổ hoặc vượt số tiền còn có thể điều chỉnh. Nếu có return một phần, cần ghi nhận số tiền return và số tiền còn đang tra soát riêng.

## 11. Bút toán và tác động đến số dư

Điều chỉnh sau ghi sổ phải làm rõ số dư trước, bút toán gốc, bút toán điều chỉnh và số dư sau. Ví dụ đơn giản dưới đây mô tả tài khoản tiền gửi khách hàng.

### 11.1. Giao dịch gốc

Khách hàng A bị ghi nợ 100 triệu VND để chuyển cho B:

```text
Nợ: Tiền gửi thanh toán khách hàng A       100.000.000
  Có: Tiền gửi thanh toán khách hàng B     100.000.000
```

### 11.2. Đảo toàn phần

Nếu giao dịch nội bộ bị ghi nhầm và được phê duyệt đảo toàn phần:

```text
Nợ: Tiền gửi thanh toán khách hàng B       100.000.000
  Có: Tiền gửi thanh toán khách hàng A     100.000.000
```

Sau đảo, số dư A được khôi phục 100 triệu và số dư B giảm 100 triệu, theo giả định tiền vẫn còn ở tài khoản B và được phép ghi nợ. Nếu B đã sử dụng/chuyển tiền, không được giả định có thể đảo trực tiếp; phải tra soát và xử lý thu hồi.

### 11.3. Đảo một phần

Nếu chỉ 20 triệu bị ghi nợ thừa:

```text
Nợ: Tài khoản điều chỉnh/đối ứng phù hợp    20.000.000
  Có: Tiền gửi thanh toán khách hàng A      20.000.000
```

Tài khoản Nợ cụ thể phụ thuộc nguyên nhân và sơ đồ kế toán; điều bắt buộc là số tiền điều chỉnh có căn cứ, không vượt phần sai và có tham chiếu bút toán gốc.

### 11.4. Hoàn phí

Nếu thu phí 20.000 VND nhưng biểu phí cho phép 10.000 VND:

```text
Nợ: Tài khoản thu phí/điều chỉnh phí        10.000
  Có: Tiền gửi thanh toán khách hàng        10.000
```

Không đảo cả giao dịch chuyển tiền nếu chỉ sai phí. Phải cập nhật báo cáo phí và số dư khả dụng sau khi hoàn.

## 12. Tác động đến số dư khả dụng, khoản giữ và hạn mức

Điều chỉnh không chỉ ảnh hưởng số dư sổ cái. Cần xác định khoản giữ/hạn mức được tạo hoặc giải phóng ở thời điểm nào.

| Sự kiện | Số dư sổ cái | Số dư khả dụng | Hạn mức |
|---|---|---|---|
| Sửa lệnh nháp | Không đổi | Không đổi nếu chưa giữ tiền | Tính lại khi gửi duyệt/giữ hạn mức. |
| Hủy lệnh chờ, chưa ghi nợ | Không đổi | Tăng lại nếu có khoản giữ được giải phóng | Giải phóng phần đã giữ. |
| Đảo sau ghi nợ | Tăng/giảm theo bút toán đảo | Cập nhật theo bút toán và hold liên quan | Khôi phục theo chính sách, không mặc định. |
| Return thực nhận | Ghi có tiền trả về theo tài khoản | Tăng sau khi tiền được ghi có và không bị giữ khác | Khôi phục theo quy tắc sản phẩm. |
| Sửa phí | Điều chỉnh số dư theo số phí hoàn/thu bổ sung | Cập nhật khả dụng | Hạn mức giao dịch gốc không tự tăng lại nếu không có quy tắc. |
| Sửa ngày giá trị | Có thể không đổi số dư gốc | Có thể ảnh hưởng lãi/khả dụng theo sản phẩm | Có thể ảnh hưởng hạn mức theo ngày. |

Ví dụ: tài khoản A có số dư sổ cái 200 triệu, số dư khả dụng 150 triệu do lệnh chờ giữ 50 triệu. Lệnh bị hủy trước ghi nợ và hold được giải phóng. Số dư sổ cái vẫn 200 triệu; số dư khả dụng trở lại 200 triệu. Không ghi có thêm 50 triệu vào sổ cái vì trước đó chưa có bút toán ghi nợ.

## 13. Điều kiện về quyền và thẩm quyền sửa

Người có quyền xem giao dịch không mặc nhiên có quyền sửa, hủy hoặc đảo. Quyền cần được xác định theo vai trò, loại giao dịch, trạng thái và hạn mức.

| Vai trò | Quyền có thể có | Kiểm soát |
|---|---|---|
| Maker/người lập | Sửa/hủy lệnh nháp hoặc rút lệnh chờ nếu được cấp. | Không tự phê duyệt nếu nguyên tắc maker-checker cấm. |
| Checker | Kiểm tra dữ liệu và yêu cầu sửa/trả lại. | Không tự thay đổi bút toán đã ghi sổ. |
| Approver | Duyệt hủy/điều chỉnh trong hạn mức được cấp. | Căn cứ và phạm vi phê duyệt phải rõ. |
| Operations | Thực hiện hủy/đảo/điều chỉnh theo lệnh đã duyệt. | Không tự tạo lý do hoặc vượt thẩm quyền. |
| Accounting/GL control | Kiểm tra tài khoản kế toán, bút toán và điều chỉnh. | Phê duyệt theo ma trận kế toán. |
| Fraud/Dispute team | Mở tra soát, đề xuất giữ/thu hồi, phối hợp xử lý. | Biện pháp ngăn chặn phải có căn cứ và thẩm quyền tương ứng. |
| System administrator | Quản trị quyền/kênh theo phạm vi kỹ thuật. | Không có quyền giao dịch chỉ vì là Admin. |

Các giao dịch điều chỉnh giá trị lớn, ảnh hưởng nhiều khách hàng hoặc liên quan ngày đã khóa có thể cần phê duyệt kép/độc lập. Ngưỡng cụ thể phải lấy từ chính sách ngân hàng và hợp đồng sản phẩm.

## 14. Maker-checker và phê duyệt độc lập cho điều chỉnh

Điều chỉnh sau ghi sổ có rủi ro cao vì có thể làm thay đổi tiền của khách hàng hoặc số dư kế toán. Cần tách người đề nghị, người kiểm tra, người phê duyệt và người thực hiện theo ma trận.

Quy tắc cần làm rõ:

- Người tạo yêu cầu điều chỉnh không tự phê duyệt yêu cầu đó nếu chính sách yêu cầu tách biệt.
- Người phê duyệt phải xem giao dịch gốc, lý do, số tiền, bút toán dự kiến và tác động số dư.
- Nếu điều chỉnh vượt hạn mức một người, yêu cầu thêm cấp duyệt.
- Nếu điều chỉnh liên quan nhiều tài khoản/chi nhánh, xác định đơn vị chịu trách nhiệm và người duyệt cho từng phạm vi.
- Nếu điều chỉnh đã được duyệt nhưng nội dung thay đổi, phải duyệt lại phiên bản mới.
- Nếu người duyệt bị thu hồi quyền trước khi thực hiện, áp dụng quy tắc hiệu lực phê duyệt đã được quy định.

## 15. Điều kiện sửa ngày hạch toán và ngày giá trị

Ngày hạch toán và ngày giá trị có thể khác nhau. Điều chỉnh ngày có thể ảnh hưởng lãi, phí, hạn mức, báo cáo và kỳ đã khóa.

| Trường hợp | Điều kiện cần kiểm tra |
|---|---|
| Sửa ngày trước ghi sổ | Lệnh còn được sửa; ngày mới nằm trong lịch và cut-off cho phép. |
| Back-value sau ghi sổ | Có căn cứ sản phẩm/quy định, người duyệt, tính lại lãi/phí và ảnh hưởng báo cáo. |
| Forward-value | Xác định ngày có hiệu lực mới và cách xử lý khoản tiền chờ. |
| Điều chỉnh ngày thuộc kỳ đã khóa | Dùng quy trình điều chỉnh kỳ đã khóa; không sửa trực tiếp lịch sử. |
| Chuyển liên ngân hàng | Đối chiếu ngày settlement của mạng lưới; không tự thay ngày để khớp sao kê. |
| Ngoại tệ | Xác định ngày giá trị theo lịch từng đồng tiền/thị trường và tỷ giá áp dụng. |

Nếu back-value làm thay đổi số lãi, phải tính lại phần chênh và ghi nhận bút toán lãi theo quy tắc. Không chỉ thay ngày trong dữ liệu giao dịch mà bỏ qua ảnh hưởng đến số dư tính lãi.

## 16. Điều kiện điều chỉnh phí và tỷ giá

Phí/tỷ giá cần được xử lý theo cấu phần, không đảo toàn bộ giao dịch nếu tiền gốc đúng.

| Sai lệch | Cách xử lý |
|---|---|
| Thu phí cao hơn biểu phí | Hoàn phần chênh; tham chiếu giao dịch gốc và phiên bản biểu phí. |
| Thu thiếu phí | Chỉ thu bổ sung nếu hợp đồng cho phép, có thông báo và thẩm quyền. |
| Miễn phí nhưng vẫn thu | Hoàn phí và cập nhật báo cáo miễn/giảm. |
| Dùng sai tỷ giá trước khi giao dịch thực hiện | Hủy/sửa lệnh theo trạng thái; khóa lại tỷ giá và duyệt lại nếu cần. |
| Dùng sai tỷ giá sau settlement | Tra soát/điều chỉnh phần chênh theo hợp đồng và chính sách FX; không sửa lịch sử tỷ giá gốc. |
| Làm tròn sai | Điều chỉnh phần chênh theo quy tắc số lẻ được phê duyệt. |

Phải giữ tỷ giá ban đầu, tỷ giá điều chỉnh, thời điểm, nguồn tỷ giá và số tiền quy đổi trước/sau. Phí và chênh lệch FX không được gộp vào một dòng không giải thích được.

## 17. Điều kiện sửa người thụ hưởng và thông tin tài khoản nhận

Thông tin người thụ hưởng quyết định nơi tiền được chuyển. Vì vậy, mức độ cho phép sửa phụ thuộc việc lệnh đã được gửi/ghi sổ hay chưa.

| Trạng thái | Quy tắc |
|---|---|
| Danh bạ người thụ hưởng, chưa tạo lệnh | Có thể sửa theo quyền quản lý danh bạ và xác thực phù hợp. |
| Lệnh nháp | Có thể sửa người nhận/tài khoản nhận; kiểm tra lại cảnh báo và phê duyệt. |
| Lệnh chờ duyệt | Sửa làm thay đổi nội dung trọng yếu; phải tạo phiên bản mới và duyệt lại. |
| Đủ duyệt, chưa gửi | Chỉ sửa nếu hủy hiệu lực lượt duyệt và định tuyến lại đúng quy tắc. |
| Đã gửi clearing/đã ghi nợ | Không sửa người nhận trên lệnh gốc; tra soát/cancel/recall nếu còn khả năng. |
| Đã ghi có người nhận | Yêu cầu thu hồi/hoàn trả theo căn cứ; không ghi đè tài khoản nhận. |

Nếu sửa danh bạ sau khi một lệnh đã được tạo, lệnh đang tồn tại không tự động đổi người nhận theo danh bạ mới. Phải lưu snapshot thông tin thụ hưởng đã dùng cho lệnh.

## 18. Điều kiện điều chỉnh giao dịch thu nợ, tiền gửi và thẻ

Không áp dụng cùng một cách sửa cho mọi sản phẩm.

| Sản phẩm | Trước hoàn tất | Sau hoàn tất |
|---|---|---|
| Thu nợ khoản vay | Sửa/hủy lệnh thu trước ghi nợ nếu quyền và lịch cho phép. | Điều chỉnh phân bổ gốc/lãi/phí bằng bút toán và lịch sử phân bổ; không xóa lần thu. |
| Tiền gửi có kỳ hạn | Sửa chỉ thị đáo hạn/tái tục trước ngày hiệu lực nếu còn được phép. | Điều chỉnh tất toán/lãi theo hợp đồng; giữ hợp đồng và giao dịch gốc. |
| Thẻ | Có thể reversal authorization trước clearing theo quy tắc. | Refund/chargeback sau settlement; liên kết giao dịch mua gốc. |
| ATM | Có thể hủy lệnh chưa chi tiền. | Nếu tài khoản đã ghi nợ nhưng máy không chi, đối chiếu nhật ký/settlement rồi hoàn/điều chỉnh. |
| Chuyển tiền | Sửa/hủy trước khi gửi thực hiện. | Recall/return/reversal/adjustment theo trạng thái. |

Ví dụ thu nợ: khoản vay có 10 triệu gốc và 2 triệu lãi đến hạn. Nếu đã ghi nợ 12 triệu nhưng phân bổ nhầm toàn bộ vào gốc, cần bút toán/phân bổ điều chỉnh 2 triệu sang lãi theo quy tắc. Không xóa giao dịch thu 12 triệu và tạo một giao dịch mới khiến lịch sử thu nợ bị đứt.

## 19. Điều chỉnh giao dịch đã khóa ngày hoặc đã báo cáo

Khi ngày nghiệp vụ đã khóa, thay đổi phải theo quy trình điều chỉnh kỳ đã khóa. Có thể hạch toán vào ngày hiện tại với ngày giá trị phù hợp hoặc mở lại kỳ theo chính sách; không tự chọn cách thuận tiện.

Thông tin cần lưu:

- Ngày nghiệp vụ gốc và ngày hạch toán gốc.
- Ngày giá trị gốc và ngày giá trị điều chỉnh.
- Bút toán gốc, bút toán đảo/điều chỉnh và mã tham chiếu.
- Lý do điều chỉnh và thời điểm phát hiện sai lệch.
- Người lập, người kiểm tra, người phê duyệt và người thực hiện.
- Ảnh hưởng đến lãi, phí, báo cáo tài chính, sao kê khách hàng và đối soát.
- Quyết định mở lại kỳ hoặc xử lý vào kỳ hiện tại theo chính sách.

Không sửa trực tiếp báo cáo đã phát hành mà không lưu phiên bản điều chỉnh. Nếu cần phát hành lại sao kê/báo cáo, phải nhận diện bản cũ, bản mới và thời điểm hiệu lực.

## 20. Audit trail bắt buộc cho mọi lần sửa/điều chỉnh

Audit trail phải cho phép tái lập toàn bộ lịch sử và trả lời ai đã làm gì, khi nào, dựa trên căn cứ nào và số dư bị ảnh hưởng ra sao.

| Nhóm | Trường cần lưu |
|---|---|
| Giao dịch gốc | Transaction ID, Request ID, Instruction ID, tài khoản, số tiền, đồng tiền và trạng thái gốc. |
| Phiên bản | Version trước/sau, snapshot dữ liệu trước/sau và trường thay đổi. |
| Hành động | Edit, cancel, reverse, return, refund, recall hoặc adjustment. |
| Chủ thể | Người yêu cầu, người lập, checker, approver, người thực hiện và hệ thống/kênh. |
| Thời gian | Timestamp, múi giờ, ngày nghiệp vụ, posting date, value date và settlement date. |
| Căn cứ | Lý do, chứng từ, khiếu nại, phê duyệt hoặc yêu cầu cơ quan có thẩm quyền. |
| Tác động | Số tiền thay đổi, tài khoản Nợ/Có, số dư trước/sau, hold và hạn mức. |
| Liên kết | Mã giao dịch gốc, mã điều chỉnh, mã bút toán, mã recall/return và case ID nếu có. |
| Kết quả | Thành công/thất bại/chờ, lỗi, phản hồi đối tác và người chịu trách nhiệm tiếp. |

Không ghi đè dữ liệu cũ hoặc xóa audit trail. Nếu thông tin hiển thị cần sửa do lỗi định dạng, phải giữ dữ liệu gốc và ghi nhận việc chuẩn hóa. Quyền xem audit trail phải được kiểm soát theo vai trò và yêu cầu bảo mật.

## 21. Phân biệt retry thao tác sửa với hai yêu cầu điều chỉnh độc lập

Một yêu cầu sửa/đảo có thể được gửi lại do timeout. Retry phải trỏ về yêu cầu gốc và không tạo thêm bút toán. Hai yêu cầu điều chỉnh độc lập có thể hợp lệ nếu có hai căn cứ và phạm vi riêng.

| Tiêu chí | Retry cùng yêu cầu | Hai yêu cầu độc lập |
|---|---|---|
| Ý định | Một yêu cầu sửa/điều chỉnh gửi lại vì chưa nhận phản hồi. | Hai yêu cầu riêng, có căn cứ/phê duyệt riêng. |
| Định danh | Cùng Adjustment Request ID/idempotency key. | Hai mã yêu cầu khác nhau. |
| Nội dung | Cùng giao dịch gốc, trường/số tiền và mục tiêu điều chỉnh. | Có thể cùng giao dịch gốc nhưng xử lý hai cấu phần riêng, ví dụ phí và ngày giá trị. |
| Bút toán | Chỉ một lần ghi nhận điều chỉnh cho cùng ý định. | Mỗi yêu cầu tạo bút toán riêng nếu được duyệt. |
| Audit trail | Các lần gửi lại liên kết về yêu cầu gốc. | Hai lịch sử yêu cầu độc lập, có liên kết nếu cùng giao dịch gốc. |

Không tạo bút toán lần hai chỉ vì lần đầu timeout. Trước khi retry, tra cứu trạng thái yêu cầu và mã bút toán. Nếu yêu cầu thứ hai thực sự độc lập, phải kiểm tra phần chênh còn có thể điều chỉnh và không đảo vượt số tiền đã ghi sổ.

## 22. Phân biệt retry một lệnh chuyển tiền với hai lệnh hợp lệ cùng ghi nợ

Khi điều chỉnh hoặc tra soát giao dịch, phải giữ nguyên khả năng phân biệt một lệnh được gửi lại với hai chỉ thị độc lập.

| Tiêu chí | Retry cùng lệnh | Hai lệnh hợp lệ độc lập |
|---|---|---|
| Chỉ thị | Một ý định gốc được gửi lại. | Hai chỉ thị khách hàng riêng. |
| Mã gốc | Cùng Request ID/idempotency key và nội dung. | Hai mã gốc khác nhau, có xác nhận riêng. |
| Ghi nợ | Chỉ một lần cho cùng ý định. | Có thể hai lần nếu đủ số dư/hạn mức và được chấp nhận. |
| Điều chỉnh | Chỉ xử lý giao dịch gốc; không đảo một “giao dịch thứ hai” không tồn tại. | Mỗi lệnh có thể được tra soát/điều chỉnh riêng. |
| Đối soát | Các lần gửi lại trỏ về cùng Transaction ID. | Hai Transaction ID và hai bộ bút toán. |

Ví dụ: `PAY-8801` chuyển 70 triệu đã ghi nợ nhưng phản hồi timeout. Kênh gửi lại cùng mã `PAY-8801`; ngân hàng trả trạng thái gốc, không ghi nợ lần hai. Nếu khách hàng chủ động lập `PAY-8802` chuyển thêm 70 triệu với xác nhận riêng, đó là lệnh độc lập. Nếu `PAY-8801` bị phát hiện ghi nợ trùng do lỗi ngân hàng, chỉ phần ghi nợ thừa được đảo sau khi xác minh; không đảo `PAY-8802` chỉ vì cùng số tiền.

## 23. Giao dịch một phần và nhiều leg

Một chỉ thị có thể được xử lý thành nhiều leg, hoặc được hoàn một phần. Cần quản lý quan hệ giữa tổng gốc và từng phần đã thực hiện/điều chỉnh.

| Tình huống | Quy tắc |
|---|---|
| Chuyển một phần | Ghi nhận số tiền đã chuyển và phần còn chờ/hủy riêng. |
| Settlement nhiều leg | Tổng các leg không vượt số tiền gốc, trừ cấu phần phí/FX được quy định. |
| Return một phần | Ghi nhận số tiền return, số tiền còn ở bên nhận và trạng thái tra soát. |
| Reversal một leg | Chỉ đảo leg liên quan, không đảo các leg đã hoàn tất hợp lệ. |
| Điều chỉnh phí sau settlement | Điều chỉnh riêng phí, không thay đổi tiền gốc đã chuyển. |

Ví dụ: lệnh gốc 100 triệu được gửi thành hai leg 60 triệu và 40 triệu. Leg 60 triệu đã settlement; leg 40 triệu bị return. Hồ sơ phải thể hiện một chỉ thị gốc, hai leg, 60 triệu đã chuyển, 40 triệu đã trả về và các bút toán liên quan. Không sửa số tiền gốc thành 60 triệu để xóa lịch sử leg 40 triệu.

## 24. Xử lý điều chỉnh khi tài khoản không còn đủ số dư

Đảo/thu hồi không phải lúc nào cũng thực hiện được chỉ bằng cách ghi nợ tài khoản nhận. Tiền có thể đã được sử dụng hoặc chuyển đi.

| Tình huống | Cách xử lý |
|---|---|
| Tiền còn đủ trong tài khoản nhận và có căn cứ ghi nợ | Thực hiện theo thẩm quyền, thỏa thuận và quy trình thu hồi. |
| Tiền chỉ còn một phần | Thu hồi phần có thể thu; theo dõi phần còn thiếu. |
| Tiền đã chuyển tiếp | Lần theo giao dịch con và gửi tra soát/recall đến bên liên quan. |
| Tài khoản nhận bị đóng/khóa | Xử lý qua ngân hàng nhận/đơn vị liên quan; không tự ghi bút toán giả định đã thu. |
| Khách hàng không đồng ý hoàn trả | Chuyển quy trình tranh chấp/pháp lý theo chính sách; giữ bằng chứng. |
| Ngân hàng ứng hoàn cho khách hàng | Ghi nhận khoản ứng/chi trả riêng theo chính sách; không báo là đã thu hồi từ bên nhận. |

Không để số dư tài khoản nhận âm chỉ để đảo giao dịch nếu không có thấu chi/quyền ghi nợ hợp lệ. Nếu có khoản phải thu từ khách hàng, phải ghi nhận theo quy trình riêng, không giả lập tiền đã thu hồi.

## 25. Thông báo cho khách hàng và cập nhật sao kê

Thông báo cần phản ánh đúng trạng thái và tác động số dư. Không nói “đã hủy” nếu chỉ mới gửi yêu cầu hủy; không nói “đã hoàn” nếu tiền chưa được ghi có.

Thông tin cần thể hiện phù hợp với quyền riêng tư:

- Mã giao dịch gốc và mã yêu cầu điều chỉnh.
- Trạng thái trước và sau hành động.
- Trường dữ liệu được sửa hoặc số tiền được đảo/hoàn.
- Ngày hạch toán/ngày giá trị của bút toán điều chỉnh.
- Tác động số dư sổ cái/số dư khả dụng và phí nếu có.
- Trạng thái còn chờ đối tác/clearing nếu chưa hoàn tất.
- Mốc thời gian cập nhật tiếp theo hoặc kênh tra cứu.

Sao kê phải giữ được giao dịch gốc và giao dịch đảo/hoàn/điều chỉnh liên quan theo quy tắc trình bày. Không xóa giao dịch gốc khỏi lịch sử khách hàng nếu quy định yêu cầu thể hiện cả hai sự kiện.

## 26. Ngoại lệ nghiệp vụ thường gặp

| Ngoại lệ | Kiểm tra | Kết quả cần bảo đảm |
|---|---|---|
| Sửa lệnh sau khi đã đủ duyệt | Phiên bản nội dung và lượt duyệt. | Duyệt lại trường trọng yếu; không dùng phê duyệt cũ sai phiên bản. |
| Hủy khi lệnh đang xếp hàng | Trạng thái gửi thực hiện và khả năng dừng. | Chỉ xác nhận hủy khi đã có kết quả; nếu chưa rõ thì chờ tra soát. |
| Đã ghi nợ nhưng clearing timeout | Mã gốc, tài khoản và clearing. | Không sửa lệnh; truy vấn trạng thái và xử lý theo kết quả. |
| Đã settlement, sai người nhận | Thông tin chỉ thị, ngân hàng nhận và khả năng thu hồi. | Recall/recovery; không đổi người nhận trên giao dịch gốc. |
| Ghi nợ trùng do retry | Request ID, idempotency key và hai bút toán. | Xác định phần trùng và đảo phần ghi nợ thừa có phê duyệt. |
| Hai lệnh độc lập cùng số tiền | Hai chỉ thị/xác nhận và mã gốc. | Giữ hai giao dịch nếu hợp lệ; không coi là trùng chỉ theo số tiền. |
| Đảo một phần nhưng báo cáo đảo toàn phần | Số tiền bút toán gốc/đảo và trạng thái từng leg. | Báo đúng phần đã đảo và phần còn hiệu lực. |
| Hoàn phí nhưng đảo cả tiền gốc | Biểu phí và bút toán. | Chỉ điều chỉnh phí; khôi phục tiền gốc nếu bị đảo sai. |
| Sai ngày giá trị sau khóa ngày | Căn cứ back-value và tính lãi. | Điều chỉnh có phê duyệt, tính lại lãi/phí và giữ lịch sử. |
| Người nhận đã sử dụng tiền | Số dư hiện tại và giao dịch đi tiếp. | Không giả định đảo trực tiếp được; truy vết và thu hồi theo quy trình. |
| Điều chỉnh bị retry | Adjustment Request ID và Journal ID. | Một lần ghi bút toán; trả trạng thái yêu cầu gốc. |
| Audit trail thiếu người duyệt | Lịch sử phê duyệt và quyền tại thời điểm hành động. | Không đóng điều chỉnh; bổ sung điều tra/bằng chứng hợp lệ. |
| Batch điều chỉnh có một số dòng lỗi | Batch ID và trạng thái từng dòng. | Báo kết quả từng dòng; không đánh dấu toàn batch thành công. |

## 27. Tải cao, độ trễ và tính đúng của điều chỉnh

Cuối ngày, xử lý file lớn hoặc khi có sự cố thanh toán, nhiều yêu cầu sửa/hủy/đảo có thể đến cùng lúc. Các yêu cầu phải được kiểm tra trên trạng thái mới nhất của giao dịch gốc để tránh sửa sau khi đã gửi, đảo hai lần hoặc làm sai số dư.

Yêu cầu nghiệp vụ cần bảo đảm:

- Mỗi giao dịch gốc có định danh ổn định; mọi phiên bản sửa, yêu cầu hủy, reversal, return và adjustment liên kết về mã gốc.
- Một yêu cầu điều chỉnh có idempotency key riêng; retry cùng mã không tạo bút toán hoặc giải phóng hold lần hai.
- Hai yêu cầu điều chỉnh độc lập phải có căn cứ/phê duyệt riêng và chỉ điều chỉnh phần chưa được xử lý trước đó.
- Kiểm tra trạng thái giao dịch và quyền tại thời điểm nhận yêu cầu và thời điểm thực hiện điều chỉnh.
- Không cho phép hai tác vụ đồng thời cùng đảo toàn bộ một bút toán gốc; số tiền đã đảo phải được tính vào phần còn có thể đảo.
- Việc sửa nội dung lệnh làm tăng phiên bản; lượt duyệt phải gắn đúng phiên bản và quorum được tính lại khi cần.
- Hold và hạn mức chỉ giải phóng theo trạng thái thực tế; không giải phóng chỉ vì đã gửi yêu cầu hủy.
- Bút toán điều chỉnh phải cân đối, có ngày hạch toán/ngày giá trị và tham chiếu phù hợp.
- Mục tiêu p95/p99 cần xác định cho tra cứu trạng thái gốc, kiểm tra quyền, phê duyệt điều chỉnh, ghi bút toán và cập nhật sao kê.
- Nếu trạng thái chưa rõ do timeout, tra cứu Journal ID, clearing reference và số dư trước khi retry.
- Báo cáo phải phân biệt yêu cầu đã gửi, yêu cầu được chấp thuận, bút toán đã ghi và tiền thực tế đã thu hồi/hoàn trả.

Ví dụ: một giao dịch ghi nợ thừa 30 triệu được hai nhân viên đồng thời lập yêu cầu đảo. Nếu cả hai yêu cầu cùng đọc số tiền chưa đảo là 30 triệu và cùng ghi bút toán, khách hàng được ghi có 60 triệu. Hệ thống phải khóa/kiểm soát phần có thể đảo; sau khi yêu cầu thứ nhất ghi nhận 30 triệu, yêu cầu thứ hai phải bị từ chối hoặc xử lý như retry nếu cùng ý định.

## 28. Giao dịch chưa rõ kết quả và đối soát cuối ngày

Trước khi đóng ngày hoặc đóng vụ việc điều chỉnh, phải khớp giao dịch gốc, yêu cầu sửa/hủy/đảo, bút toán, số dư và trạng thái thanh toán.

Đối chiếu tối thiểu:

1. Transaction ID, Request ID/idempotency key và phiên bản lệnh gốc.
2. Nội dung chỉ thị ban đầu và dữ liệu trước/sau sửa.
3. Trạng thái giao dịch tại thời điểm yêu cầu và thời điểm thực hiện điều chỉnh.
4. Người lập, người kiểm tra, người duyệt, quyền/hạn mức và dấu thời gian.
5. Lý do, chứng từ, khiếu nại và căn cứ cho sửa/hủy/đảo/hoàn/adjustment.
6. Mã yêu cầu điều chỉnh, mã bút toán, mã clearing/return và liên kết giao dịch gốc.
7. Số dư sổ cái/khả dụng trước và sau, khoản giữ và hạn mức.
8. Ngày giao dịch, ngày hạch toán, ngày giá trị và ngày settlement.
9. Số tiền gốc, số tiền đã thực hiện, phần đã đảo/hoàn và phần còn lại.
10. Phản hồi đối tác/ngân hàng nhận và bằng chứng tiền thực nhận nếu có.
11. Các lần retry cùng mã và các yêu cầu điều chỉnh độc lập.
12. Tác động đến GL, subledger, clearing, nostro, phí/lãi và báo cáo.

Sai lệch cần phát hiện:

- Dữ liệu giao dịch gốc bị ghi đè sau khi đã ghi sổ.
- Bút toán đảo không có tham chiếu hoặc vượt số tiền gốc còn có thể đảo.
- Một yêu cầu retry tạo hai bút toán điều chỉnh.
- Hai yêu cầu độc lập bị gộp hoặc một yêu cầu bị ghi nhận hai lần.
- Hold/hạn mức được giải phóng dù lệnh vẫn đang xử lý.
- Giao dịch được báo hủy dù đã settlement/ghi có người nhận.
- Recall được báo là return trước khi tiền về.
- Sai ngày giá trị nhưng không tính lại lãi/phí.
- Phí bị điều chỉnh bằng cách đảo cả tiền gốc.
- Số dư khách hàng khớp nhưng GL/clearing không khớp.
- Audit trail thiếu phiên bản, lý do, người duyệt hoặc dấu thời gian.

Nếu kết quả chưa rõ, giữ yêu cầu ở trạng thái chờ, tra cứu mã gốc, mã bút toán, clearing và số dư. Không tự gửi yêu cầu mới bằng mã khác. Nếu điều chỉnh cần ghi nhận, phải có phê duyệt và bút toán tham chiếu; không sửa trực tiếp số dư.

## 29. Ví dụ tổng hợp: sửa trước thực hiện và điều chỉnh sau ghi sổ

### 29.1. Lệnh chưa thực hiện được sửa

Khách hàng lập lệnh `TRF-901` chuyển 25 triệu VND từ A sang B. Lệnh đang chờ duyệt và chưa có bút toán. Khách hàng yêu cầu đổi người nhận sang C và tăng số tiền thành 30 triệu.

Ngân hàng kiểm tra quyền sửa/rút lệnh, xác thực yêu cầu khách hàng, cập nhật phiên bản lệnh mới, kiểm tra số dư khả dụng và hạn mức, hủy hiệu lực lượt duyệt cũ do thay đổi người nhận/số tiền, rồi gửi lại duyệt. Số dư sổ cái A chưa đổi; nếu có khoản giữ 25 triệu thì phải giải phóng hoặc tính lại thành 30 triệu theo cơ chế reservation. Lịch sử giữ cả phiên bản 25 triệu và phiên bản 30 triệu.

### 29.2. Lệnh đã ghi nợ nhưng bị gửi lại

Lệnh `TRF-902` chuyển 40 triệu từ A sang D đã ghi nợ A và gửi clearing, nhưng kênh mất phản hồi. Khách hàng bấm gửi lại. Nếu mã gốc/idempotency key giống nhau, ngân hàng trả trạng thái của `TRF-902`; không tạo giao dịch mới và không ghi nợ thêm 40 triệu. Nếu clearing chưa rõ, giao dịch vẫn ở trạng thái chờ tra soát.

### 29.3. Giao dịch đã hoàn tất nhưng thu phí sai

Lệnh `TRF-903` chuyển 100 triệu đã settlement. Ngân hàng thu phí 50.000 VND nhưng biểu phí có hiệu lực chỉ cho phép 30.000 VND. Sai lệch là 20.000 VND. Ngân hàng giữ nguyên giao dịch chuyển 100 triệu và tạo yêu cầu hoàn phí 20.000 VND, có phê duyệt và bút toán điều chỉnh riêng. Số dư khách hàng tăng 20.000 VND; báo cáo phí được điều chỉnh; không đảo giao dịch gốc.

### 29.4. Hai lệnh độc lập cùng số tiền

Khách hàng có hai chỉ thị riêng `TRF-904` và `TRF-905`, mỗi lệnh chuyển 50 triệu từ A đến cùng người nhận B. Cả hai được xác nhận riêng, đủ quyền và số dư. Đây là hai giao dịch độc lập; mỗi lệnh có bút toán và trạng thái riêng. Không đảo một lệnh chỉ vì dữ liệu hai dòng giống nhau.

## 30. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận việc sửa trước/sau hoàn tất tuân thủ trạng thái, quyền, ngày hiệu lực, bút toán, số dư và audit trail.

| Mã | Điều kiện kiểm tra | Kết quả được chấp nhận |
|---|---|---|
| AC-01 | Sửa lệnh nháp. | Chỉ người có quyền sửa; lưu phiên bản trước/sau; chưa phát sinh bút toán tiền. |
| AC-02 | Sửa lệnh đã gửi duyệt. | Trường trọng yếu làm phát sinh phiên bản mới và yêu cầu duyệt lại theo ma trận. |
| AC-03 | Sửa người thụ hưởng/tài khoản nhận. | Kiểm tra lại người nhận, quyền, cảnh báo và phê duyệt; không đổi lệnh đã gửi clearing. |
| AC-04 | Hủy lệnh trước ghi sổ. | Chỉ xác nhận hủy khi lệnh thực sự dừng; giải phóng hold/hạn mức đúng quy tắc. |
| AC-05 | Hủy lệnh đã gửi clearing. | Gửi cancel/recall theo kênh; giữ trạng thái chờ đến khi có phản hồi. |
| AC-06 | Giao dịch đã ghi sổ. | Không ghi đè dữ liệu gốc; xử lý bằng reversal/return/refund/adjustment phù hợp. |
| AC-07 | Đảo toàn phần. | Bút toán đối ứng đúng số tiền, đồng tiền và tham chiếu giao dịch gốc. |
| AC-08 | Đảo một phần. | Chỉ đảo phần được phép; phần còn lại vẫn được theo dõi. |
| AC-09 | Hoàn phí. | Chỉ điều chỉnh phí; không đảo tiền gốc nếu tiền chuyển đúng. |
| AC-10 | Điều chỉnh ngày hạch toán/ngày giá trị. | Có căn cứ, người duyệt và xử lý tác động lãi/phí/báo cáo. |
| AC-11 | Điều chỉnh sau ngày khóa. | Tuân thủ quy trình kỳ đã khóa; lưu ngày gốc/ngày điều chỉnh và phiên bản báo cáo. |
| AC-12 | Giao dịch đang clearing/unknown. | Tra cứu mã gốc và trạng thái đối tác; không sửa như bản nháp hoặc gửi lệnh mới. |
| AC-13 | Recall/return/refund. | Phân biệt yêu cầu với tiền thực nhận; có tham chiếu và bút toán đúng. |
| AC-14 | Quyền sửa/hủy/đảo. | Người thực hiện đúng vai trò/phạm vi/hạn mức; maker-checker được tuân thủ. |
| AC-15 | Phê duyệt điều chỉnh. | Người lập/kiểm tra/duyệt tách biệt theo chính sách; phiên bản nội dung được duyệt đúng. |
| AC-16 | Tác động số dư. | Ledger, available, hold và hạn mức trước/sau được tính đúng, không giải phóng/giữ trùng. |
| AC-17 | Audit trail. | Lưu người, thời điểm, lý do, chứng từ, trước/sau, mã gốc và mã bút toán. |
| AC-18 | Retry yêu cầu điều chỉnh. | Cùng idempotency key chỉ tạo một lần điều chỉnh/bút toán; trả trạng thái gốc. |
| AC-19 | Hai yêu cầu điều chỉnh độc lập. | Mỗi yêu cầu có căn cứ/phê duyệt và chỉ điều chỉnh phần chưa xử lý. |
| AC-20 | Retry lệnh chuyển tiền. | Chỉ một lần ghi nợ/ghi có; mọi lần gửi lại trỏ về lệnh gốc. |
| AC-21 | Hai lệnh chuyển tiền độc lập. | Hai mã/chỉ thị và hai bộ bút toán riêng; kiểm tra số dư sau lệnh trước. |
| AC-22 | Giao dịch một phần/nhiều leg. | Tổng leg, phần return và phần reversal khớp số tiền gốc; không xóa leg lịch sử. |
| AC-23 | Tải cao, hai yêu cầu điều chỉnh đồng thời. | Không đảo/hoàn vượt số tiền; độ trễ p95/p99 đạt mục tiêu và trạng thái nhất quán. |
| AC-24 | Đối soát cuối ngày. | Khớp giao dịch gốc, yêu cầu điều chỉnh, bút toán, số dư, GL/clearing và trạng thái đối tác. |
| AC-25 | Thông báo/sao kê. | Hiển thị đúng trạng thái, ngày, số tiền điều chỉnh và liên kết giao dịch gốc; không báo hoàn tất sớm. |

Một giao dịch chỉ được sửa trực tiếp khi trạng thái còn cho phép và người thực hiện có quyền; thay đổi trọng yếu phải tạo phiên bản và được duyệt lại. Sau khi ghi sổ, giao dịch gốc phải được giữ nguyên và mọi thay đổi tiền phải đi qua reversal, return, refund hoặc adjustment có căn cứ, phê duyệt và bút toán tham chiếu. Hold, số dư khả dụng và hạn mức chỉ được cập nhật theo trạng thái thực tế. Retry cùng mã không tạo bút toán lần hai; hai chỉ thị độc lập phải có lịch sử và bút toán riêng. Khi kết quả chưa rõ, phải tra cứu giao dịch gốc, clearing, tài khoản, ngày giá trị và bút toán trước khi sửa, hủy hoặc gửi lại.
