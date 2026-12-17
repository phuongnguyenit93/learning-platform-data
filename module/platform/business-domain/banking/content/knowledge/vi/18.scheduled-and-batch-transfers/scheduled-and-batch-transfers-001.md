# Lệnh thanh toán một lần vào ngày tương lai

Lệnh thanh toán một lần vào ngày tương lai là chỉ thị khách hàng lập và xác nhận hôm nay, yêu cầu ngân hàng thực hiện một giao dịch duy nhất vào ngày đã chọn. Lệnh có thể chuyển tiền đến tài khoản cùng ngân hàng, ngân hàng khác hoặc thực hiện một khoản thanh toán theo dịch vụ được hỗ trợ. Sau khi lệnh được chấp nhận, ngân hàng lưu chỉ thị để xử lý đúng ngày, đúng số tiền, đúng người thụ hưởng và đúng điều kiện khách hàng đã xác nhận.

Lệnh theo ngày tương lai khác giao dịch chuyển tiền thực hiện ngay ở thời điểm lập lệnh. Việc ngân hàng tiếp nhận và chấp nhận chỉ thị chưa có nghĩa tài khoản nguồn đã bị ghi Nợ, tiền đã được chuyển hoặc người thụ hưởng đã nhận tiền. Tác động số dư phụ thuộc chính sách sản phẩm: ngân hàng có thể chỉ lưu lệnh, có thể giữ chỗ tiền, hoặc có thể thu phí tại thời điểm lập lệnh. Việc ghi Nợ số tiền thanh toán thường diễn ra khi đến ngày thực hiện và lệnh vượt qua các kiểm tra cuối cùng.

Khi phân tích loại lệnh này, cần làm rõ **ngày khách hàng yêu cầu, ngày ngân hàng dự kiến xử lý, ngày hạch toán, ngày giá trị, điều kiện phải còn đúng vào ngày thực hiện, cách xử lý khi không đủ tiền và bằng chứng xác nhận kết quả**. Một chỉ thị một lần không được tự lặp lại ở các ngày sau nếu lần thực hiện thất bại.

## 1. Thông tin cấu thành một lệnh thanh toán tương lai

Hồ sơ lệnh phải đủ để ngân hàng xác định chỉ thị, điều kiện thực hiện và kết quả cần trả cho khách hàng.

| Nhóm thông tin | Dữ liệu cần lưu | Ý nghĩa nghiệp vụ |
|---|---|---|
| Định danh lệnh | Mã lệnh duy nhất, mã khách hàng, kênh, thời điểm tạo | Tra cứu lệnh gốc, phân biệt gửi lại với chỉ thị mới |
| Tài khoản nguồn | Số tài khoản, đồng tiền, chủ tài khoản, trạng thái tài khoản | Xác định tài khoản sẽ bị ghi Nợ |
| Người thụ hưởng | Tên, số tài khoản/IBAN, ngân hàng, mã định tuyến và thông tin bắt buộc | Xác định chính xác nơi nhận tiền |
| Số tiền | Số tiền thanh toán, đồng tiền, phí và cách thu phí | Xác định tổng số tiền cần đáp ứng |
| Ngày thực hiện yêu cầu | Ngày khách hàng chọn | Xác định ngày dự kiến ngân hàng xử lý |
| Quy tắc ngày | Ngày làm việc, cut-off, lịch ngân hàng và quy tắc ngày nghỉ | Xác định ngày thực hiện thực tế nếu ngày yêu cầu không xử lý được |
| Nội dung thanh toán | Diễn giải, mã hóa đơn/hợp đồng hoặc mục đích nếu cần | Hỗ trợ người nhận đối chiếu và ngân hàng kiểm soát |
| Quyền và phê duyệt | Người lập, người xác nhận, người duyệt, thời điểm và phạm vi duyệt | Chứng minh lệnh được lập hợp lệ |
| Chính sách tiền | Có giữ chỗ hay không, thời điểm thu phí, cách xử lý thiếu tiền | Xác định tác động số dư trước ngày thực hiện |
| Trạng thái | Chờ đến ngày, chờ kiểm tra, đang xử lý, thành công, thất bại, đã hủy | Theo dõi vòng đời và thông báo kết quả |

Thông tin người thụ hưởng và số tiền là nội dung trọng yếu. Nếu khách hàng sửa một trong các thông tin này sau khi xác nhận, ngân hàng phải xác định đó là sửa lệnh còn được phép hay hủy lệnh cũ và tạo lệnh mới. Không âm thầm thay đổi dữ liệu của chỉ thị đã được duyệt.

## 2. Phân biệt ngày lập lệnh, ngày yêu cầu và ngày thực hiện

Một lệnh tương lai có ít nhất ba mốc thời gian chính:

| Mốc | Ý nghĩa | Tác động |
|---|---|---|
| Ngày lập lệnh | Ngày khách hàng tạo và xác nhận chỉ thị | Lưu bằng chứng yêu cầu, điều kiện và nội dung đã được khách hàng chấp thuận |
| Ngày yêu cầu | Ngày khách hàng muốn ngân hàng thực hiện thanh toán | Là cơ sở chọn lịch và xác định ngày dự kiến |
| Ngày thực hiện | Ngày ngân hàng thực sự đưa lệnh vào xử lý sau khi áp dụng lịch, cut-off và điều kiện sản phẩm | Là mốc chạy kiểm tra cuối cùng, ghi Nợ hoặc gửi thanh toán |

Ngoài ra còn có ngày hạch toán, ngày giá trị và ngày người thụ hưởng được ghi Có. Các mốc này có thể khác ngày thực hiện. Ví dụ lệnh được xử lý ngày làm việc kế tiếp nhưng ngày giá trị được xác định theo quy tắc thanh toán hoặc điều khoản sản phẩm.

Chứng từ xác nhận khi lập lệnh phải thể hiện ngày yêu cầu và cách ngân hàng xử lý nếu ngày đó không phải ngày làm việc. Khi thực hiện, lịch sử phải lưu ngày thực hiện thực tế, ngày hạch toán và ngày giá trị nếu khác. Không thay ngày lập lệnh thành ngày thực hiện để che mất thời điểm khách hàng đã đặt chỉ thị.

## 3. Kiểm tra ngày yêu cầu và ngày không làm việc

Ngày khách hàng chọn có thể rơi vào ngày nghỉ, ngày lễ, ngày hệ thống thanh toán đóng cửa hoặc sau cut-off. Ngân hàng cần công bố quy tắc áp dụng cho từng dịch vụ.

| Quy tắc | Cách xử lý khi ngày yêu cầu không làm việc | Điều kiện áp dụng |
|---|---|---|
| Chuyển sang ngày làm việc kế tiếp | Thực hiện vào ngày làm việc tiếp theo phù hợp | Khách hàng đã chấp thuận việc lùi ngày |
| Chuyển về ngày làm việc trước | Thực hiện vào ngày làm việc trước ngày yêu cầu | Chỉ dùng khi sản phẩm cho phép và khách hàng xác nhận rõ |
| Từ chối ngày không hợp lệ | Không nhận lệnh cho ngày đó; yêu cầu khách chọn ngày khác | Phù hợp khi dịch vụ không cho phép tự điều chỉnh |
| Tiếp nhận nhưng chờ xử lý | Lưu chỉ thị và thực hiện theo lịch kế tiếp | Phải thông báo rõ ngày dự kiến mới và trạng thái chờ |

Không được tự chọn quy tắc ngày thuận tiện cho ngân hàng nếu khách hàng chưa chấp thuận. Nếu ngày yêu cầu là ngày nghỉ của ngân hàng gửi nhưng hệ thống thanh toán hoặc ngân hàng nhận vẫn hoạt động, cần áp dụng lịch của dịch vụ cụ thể thay vì chỉ nhìn lịch chi nhánh. Với chuyển tiền liên ngân hàng, ngày làm việc của mạng thanh toán và ngân hàng nhận cũng có thể ảnh hưởng ngày người thụ hưởng được ghi Có.

Ví dụ, khách hàng đặt lệnh chuyển tiền vào ngày nghỉ. Nếu điều khoản quy định chuyển sang ngày làm việc kế tiếp, ngân hàng phải hiển thị ngày mới trước khi khách xác nhận hoặc nêu rõ quy tắc này tại thời điểm lập lệnh. Khi đến ngày thực hiện, hệ thống dùng lịch và phiên bản quy tắc còn hiệu lực cho lệnh theo chính sách đã công bố.

## 4. Kiểm tra tại thời điểm lập lệnh và tại ngày thực hiện

Không phải mọi điều kiện đều chỉ kiểm tra một lần. Một số dữ liệu được xác nhận khi lập lệnh; các điều kiện có thể thay đổi phải được kiểm tra lại ngay trước khi ghi Nợ hoặc gửi thanh toán.

| Điều kiện | Khi lập lệnh | Khi đến ngày thực hiện |
|---|---|---|
| Tài khoản nguồn tồn tại và thuộc khách hàng | Kiểm tra | Kiểm tra lại trạng thái tài khoản và quyền ghi Nợ |
| Tài khoản nguồn đang hoạt động | Kiểm tra | Kiểm tra lại có bị đóng, khóa hoặc hạn chế không |
| Quyền lập và ký lệnh | Xác minh người lập/người ký | Kiểm tra phê duyệt còn hiệu lực và chưa bị thu hồi theo chính sách |
| Người thụ hưởng | Kiểm tra định dạng, ngân hàng và dữ liệu bắt buộc | Kiểm tra lại nếu dữ liệu định tuyến, trạng thái tài khoản hoặc điều kiện nhận có thể thay đổi |
| Số dư | Có thể kiểm tra tham khảo hoặc giữ chỗ theo sản phẩm | Kiểm tra số dư có thể sử dụng thực tế và tổng tiền cần ghi Nợ |
| Hạn mức | Kiểm tra khả năng đặt lệnh theo chính sách | Kiểm tra hạn mức còn lại tại ngày thực hiện và phạm vi cộng gộp |
| Phong tỏa/giữ chỗ | Ghi nhận các hạn chế hiện có | Tính lại phần tiền có thể sử dụng và quyền ghi Nợ |
| Sàng lọc/rủi ro | Thực hiện theo yêu cầu khi lập lệnh | Kiểm tra lại khi chính sách yêu cầu hoặc dữ liệu rủi ro thay đổi |
| Phí/tỷ giá | Thông báo và xác nhận theo điều khoản | Xác định phí/tỷ giá còn hiệu lực; xin chấp thuận lại nếu thay đổi vượt điều kiện đã đồng ý |

Việc lệnh đã được chấp nhận hôm nay không bảo đảm tài khoản sẽ đủ tiền hoặc vẫn được phép ghi Nợ vào ngày tương lai. Trạng thái chờ thực hiện không phải là phê duyệt miễn kiểm tra cho ngày sau.

## 5. Số dư, giữ chỗ và phí trước ngày thực hiện

Sản phẩm phải xác định rõ cách xử lý tiền trong khoảng từ ngày lập lệnh đến ngày thực hiện. Có hai cách phổ biến:

**Không giữ chỗ số tiền thanh toán:** ngân hàng chỉ lưu chỉ thị. Số dư ghi sổ và số dư có thể sử dụng không đổi do riêng lệnh tương lai. Khách hàng vẫn có thể dùng tiền cho giao dịch khác. Đến ngày thực hiện, ngân hàng kiểm tra lại số dư và có thể từ chối lệnh nếu không đủ tiền.

**Giữ chỗ số tiền thanh toán:** ngân hàng dành một khoản tiền cho lệnh ngay khi được chấp nhận. Số dư ghi sổ có thể không đổi nhưng số dư có thể sử dụng giảm. Khoản giữ chỗ phải được gắn với mã lệnh, số tiền, đồng tiền, ngày hết hiệu lực và điều kiện giải phóng. Nếu lệnh bị hủy hoặc thất bại, ngân hàng giải phóng đúng khoản giữ chỗ theo quy trình.

Phí có thể thu khi lập lệnh hoặc khi thực hiện. Nếu thu ngay, bút toán phí là giao dịch riêng và phải được khách hàng chấp thuận. Nếu thu vào ngày thực hiện, tổng số tiền cần đáp ứng gồm tiền thanh toán và phí theo cách thu. Không được để khách hàng hiểu rằng chỉ cần đủ số tiền chuyển trong khi hệ thống còn ghi Nợ thêm phí.

Ví dụ lệnh chuyển 8.000.000 đồng, phí 10.000 đồng:

| Chính sách | Trước ngày thực hiện | Khi lệnh được thực hiện |
|---|---|---|
| Không giữ chỗ, thu phí khi thực hiện | Số dư không đổi do lệnh tương lai | Kiểm tra đủ 8.010.000 đồng nếu phí thu từ tài khoản nguồn; ghi Nợ tiền chuyển và phí theo bút toán tương ứng |
| Giữ chỗ cả tiền và phí | Số dư có thể sử dụng giảm 8.010.000 đồng; số dư ghi sổ chưa giảm | Ghi Nợ đúng 8.000.000 đồng và 10.000 đồng; giải phóng khoản giữ chỗ tương ứng |
| Giữ chỗ tiền chuyển, thu phí khi thực hiện | Số dư có thể sử dụng giảm 8.000.000 đồng | Kiểm tra thêm 10.000 đồng phí vào ngày thực hiện; nếu thiếu thì xử lý theo chính sách đã công bố |

Nếu số tiền bị giữ chỗ khác số tiền cuối cùng phải ghi Nợ, phần chênh lệch phải được giải phóng hoặc thu bổ sung có căn cứ. Không để khoản giữ chỗ tồn tại sau khi lệnh đã hoàn tất.

## 6. Hạn mức và quyền phê duyệt

Lệnh tương lai cần kiểm tra cả quyền tạo chỉ thị và quyền thực hiện giao dịch. Với tài khoản cá nhân, người lập có thể phải xác thực bằng phương thức phù hợp. Với tài khoản doanh nghiệp, quy tắc có thể yêu cầu người lập và một hoặc nhiều người duyệt độc lập.

Các câu hỏi nghiệp vụ:

- Ai được tạo lệnh tương lai cho tài khoản?
- Lệnh có cần người khác duyệt trước khi lưu lịch không?
- Phê duyệt có hiệu lực đến ngày thực hiện hay chỉ đến thời điểm lập lệnh?
- Nếu người duyệt bị thu hồi quyền trước ngày thực hiện, lệnh xử lý thế nào?
- Hạn mức được tiêu thụ tại lúc đặt lịch hay lúc ghi Nợ?
- Hạn mức tính theo một giao dịch, theo ngày thực hiện, theo ngày lập lệnh, theo tài khoản hay theo khách hàng?
- Nhiều lệnh cùng đến hạn trong một ngày có được cộng gộp không?

Hạn mức và quyền phải theo chính sách sản phẩm. Nếu hạn mức ngày được tính tại thời điểm thực hiện, hệ thống phải cộng lệnh tương lai với các giao dịch khác cùng tiêu thụ hạn mức trong ngày. Nếu hạn mức được khóa ngay khi duyệt lệnh, phải ghi nhận phần hạn mức đã cam kết để tránh cấp vượt.

Ví dụ tài khoản doanh nghiệp yêu cầu người lập tạo lệnh và hai người duyệt. Nếu đến ngày thực hiện một người duyệt đã bị thu hồi quyền trước thời điểm lệnh được gửi, ngân hàng phải áp dụng quy tắc hiệu lực quyền đã công bố. Có sản phẩm yêu cầu phê duyệt lại; có sản phẩm xem phê duyệt hợp lệ tại thời điểm đặt lệnh là đủ. Không tự giả định một quy tắc cho mọi khách hàng.

## 7. Vòng đời của lệnh thanh toán một lần

Lệnh tương lai cần có trạng thái riêng để khách hàng và nhân viên phân biệt chỉ thị đang chờ với giao dịch đã thực hiện.

| Trạng thái | Ý nghĩa | Tác động đến tiền |
|---|---|---|
| Nháp | Khách hàng đang nhập thông tin, chưa xác nhận | Không giữ chỗ và không ghi Nợ |
| Chờ xác thực/phê duyệt | Đã gửi yêu cầu nhưng thiếu xác thực hoặc cấp duyệt | Không thực hiện thanh toán; giữ chỗ chỉ khi chính sách cho phép sau bước tương ứng |
| Đã lên lịch | Chỉ thị hợp lệ, chờ đến ngày yêu cầu | Không ghi Nợ số tiền chuyển; có thể có khoản giữ chỗ nếu sản phẩm quy định |
| Chờ đến ngày thực hiện | Ngày yêu cầu chưa đến | Theo dõi lịch và các điều kiện đã xác nhận |
| Đến hạn, chờ kiểm tra | Đã tới ngày dự kiến; đang kiểm tra tài khoản, số dư, hạn mức, quyền và lịch dịch vụ | Chưa ghi Nợ cho đến khi điều kiện thực hiện đạt |
| Đang xử lý | Đã bắt đầu ghi Nợ/gửi thanh toán hoặc thực hiện các bước cuối | Theo dõi bút toán và nghĩa vụ thanh toán; không cho tạo tác động lặp |
| Thành công | Giao dịch đã hoàn tất theo bằng chứng của dịch vụ | Số dư và phí thay đổi theo bút toán; lưu ngày hạch toán/ngày giá trị |
| Thất bại | Không thể thực hiện theo điều kiện đã công bố | Không ghi Nợ tiền chuyển nếu chưa ghi; giải phóng giữ chỗ theo quy trình |
| Đã hủy | Khách hàng/ngân hàng hủy lệnh hợp lệ trước khi giao dịch không thể thu hồi | Giải phóng giữ chỗ; không tạo bút toán thanh toán |
| Chưa rõ kết quả | Đã bắt đầu xử lý nhưng chưa xác định được kết quả cuối | Tra soát theo mã lệnh; không tự chạy lại như một giao dịch mới |

Một lệnh chỉ được đánh dấu thành công khi có bằng chứng phù hợp: bút toán nội bộ đã hoàn tất đối với chuyển nội bộ, hoặc xác nhận thanh toán/ghi Có theo quy tắc dịch vụ đối với chuyển liên ngân hàng. Việc đến ngày dự kiến hoặc đã gửi lệnh không đồng nghĩa thành công.

## 8. Xử lý vào ngày thực hiện

Khi đến ngày yêu cầu, ngân hàng thực hiện theo thứ tự nghiệp vụ đã quy định:

1. Xác định lệnh đến hạn theo ngày và múi giờ của dịch vụ.
2. Kiểm tra lệnh chưa bị hủy, chưa thành công và không có một lần thực hiện đang chạy.
3. Kiểm tra tài khoản nguồn còn hoạt động và được phép ghi Nợ.
4. Kiểm tra số dư có thể sử dụng sau khi tính các khoản giữ chỗ, phong tỏa và giao dịch đã cam kết.
5. Kiểm tra hạn mức còn lại và quyền/phê duyệt còn hiệu lực theo chính sách.
6. Kiểm tra người thụ hưởng, định tuyến, đồng tiền, phí và điều kiện tuân thủ cần áp dụng.
7. Kiểm tra cut-off, lịch hệ thống thanh toán và ngày giá trị thực tế.
8. Ghi Nợ một lần, giải phóng hoặc chuyển đổi khoản giữ chỗ, sau đó gửi thanh toán hoặc ghi Có tài khoản đích theo dịch vụ.
9. Cập nhật trạng thái, ngày hạch toán, ngày giá trị, mã tham chiếu và thông báo kết quả.

Nếu điều kiện không đạt, lệnh phải chuyển sang trạng thái thất bại hoặc chờ xử lý theo chính sách. Ngân hàng phải nêu lý do có thể hành động được, ví dụ không đủ số dư, tài khoản bị hạn chế, hết hạn phê duyệt, vượt hạn mức hoặc dịch vụ không hoạt động. Không để lệnh ở trạng thái “đang xử lý” vô thời hạn mà không có người phụ trách.

## 9. Không đủ số dư vào ngày thực hiện

Số dư lúc lập lệnh có thể đủ nhưng giảm trước ngày thực hiện do khách hàng rút tiền, chuyển tiền hoặc phát sinh khoản giữ chỗ khác. Vì vậy, nếu không có chính sách giữ chỗ, ngân hàng phải kiểm tra lại số dư vào ngày thực hiện.

Ví dụ, khách hàng đặt lệnh chuyển 8 triệu đồng vào ngày 25. Khi lập lệnh, số dư có thể sử dụng là 12 triệu đồng. Trước ngày 25, khách hàng thực hiện một giao dịch khác 6 triệu đồng. Nếu không có khoản giữ chỗ cho lệnh tương lai, số dư còn lại có thể sử dụng là 6 triệu đồng. Lệnh 8 triệu không được ghi Nợ nếu không đủ số dư.

Các cách xử lý có thể có:

| Chính sách | Cách xử lý khi thiếu tiền | Điều kiện kiểm soát |
|---|---|---|
| Thất bại ngay | Đánh dấu thất bại khi kiểm tra số dư không đạt | Thông báo lý do và không tự thực hiện lại |
| Thử lại trong khoảng thời gian quy định | Chuyển sang chờ bổ sung tiền và thử lại theo lịch đã công bố | Phải giới hạn số lần/thời hạn, kiểm tra lại số dư và tránh ghi Nợ trùng |
| Giữ chỗ từ ngày lập lệnh | Nếu giữ chỗ hợp lệ vẫn còn đủ, tiếp tục thực hiện | Giải phóng giữ chỗ khi hủy, hết hạn hoặc thất bại |
| Yêu cầu khách hàng xác nhận lại | Thông báo thiếu tiền và cho khách hàng nạp bổ sung hoặc sửa lệnh | Thay đổi số tiền/ngày phải được xác nhận và phê duyệt lại khi cần |

Không được tự động chia một lệnh 8 triệu thành hai lần ghi Nợ 6 triệu và 2 triệu nếu khách hàng không chỉ thị thanh toán từng phần. Nếu sản phẩm cho phép thực hiện một phần, phải nêu rõ cách phân bổ, trạng thái phần còn lại và ngày hết hạn.

## 10. Thay đổi, tạm dừng và hủy lệnh

Khách hàng có thể muốn đổi ngày, số tiền, tài khoản nguồn hoặc người thụ hưởng. Khả năng sửa phụ thuộc trạng thái lệnh và thời điểm so với ngày thực hiện.

| Thay đổi | Xử lý nghiệp vụ |
|---|---|
| Đổi ngày thực hiện khi lệnh còn ở trạng thái đã lên lịch | Kiểm tra ngày mới, lịch, cut-off, hiệu lực phê duyệt và khoản giữ chỗ; lưu lịch sử ngày cũ/ngày mới |
| Đổi số tiền | Kiểm tra số dư, phí, hạn mức và yêu cầu phê duyệt lại; không chỉ sửa số tiền hiển thị |
| Đổi tài khoản nguồn | Kiểm tra quyền chủ tài khoản, đồng tiền, số dư, hạn mức và phê duyệt; thường cần tạo lại chỉ thị theo chính sách |
| Đổi người thụ hưởng | Xác minh lại người nhận, ngân hàng và sàng lọc; yêu cầu xác nhận lại nội dung quan trọng |
| Tạm dừng | Chuyển sang trạng thái tạm dừng nếu sản phẩm hỗ trợ; xác định lệnh có còn được giữ chỗ không |
| Hủy trước khi gửi thanh toán | Đóng lệnh, giải phóng giữ chỗ và không ghi Nợ tiền chuyển |
| Hủy sau khi đã gửi thanh toán | Không thể coi là hủy đơn phương; phải dùng quy trình yêu cầu thu hồi/recall hoặc tra soát theo dịch vụ |

Hồ sơ phải lưu người yêu cầu thay đổi, thời điểm, nội dung trước/sau, lý do, xác thực và phê duyệt. Nếu lệnh đã được gửi ra mạng thanh toán, yêu cầu hủy không bảo đảm tiền sẽ quay lại. Chỉ hoàn tiền sau khi có căn cứ và bút toán hoàn trả tương ứng.

## 11. Phí và thông tin khách hàng chấp thuận

Phí của lệnh tương lai có thể được thu tại thời điểm đặt lịch hoặc ngày thực hiện. Chứng từ xác nhận phải nói rõ thời điểm thu, cách tính, đồng tiền và tài khoản chịu phí. Nếu phí thay đổi trước ngày thực hiện, ngân hàng phải áp dụng điều khoản đã công bố và xin chấp thuận lại nếu thay đổi vượt phạm vi khách hàng đã đồng ý.

Thông tin cần cung cấp cho khách hàng:

- Số tiền và đồng tiền thanh toán.
- Tài khoản nguồn và người thụ hưởng.
- Ngày yêu cầu và ngày thực hiện dự kiến sau khi áp dụng lịch.
- Phí dự kiến và thời điểm thu phí.
- Có hay không giữ chỗ tiền trong thời gian chờ.
- Điều kiện kiểm tra số dư và hạn mức vào ngày thực hiện.
- Cách xử lý khi không đủ tiền, tài khoản bị hạn chế hoặc dịch vụ không hoạt động.
- Khả năng sửa/hủy và thời điểm cuối được phép sửa/hủy.
- Trạng thái và cách tra cứu lệnh.

Nếu khách hàng chọn một ngày tương lai nhưng ngân hàng có thể chuyển sang ngày làm việc tiếp theo, phải thể hiện quy tắc này trước khi xác nhận. Không chỉ hiển thị ngày khách chọn rồi âm thầm thực hiện vào ngày khác.

## 12. Bút toán và tác động số dư

Lệnh đã lên lịch nhưng chưa thực hiện thường chưa làm thay đổi số dư ghi sổ của tài khoản nguồn. Nếu sản phẩm giữ chỗ, số dư có thể sử dụng giảm nhưng chưa phát sinh bút toán ghi Nợ tiền chuyển. Khi lệnh thực hiện, ngân hàng ghi nhận nghĩa vụ thanh toán và xử lý khoản giữ chỗ tương ứng.

Ví dụ lệnh chuyển nội bộ 8.000.000 đồng, không thu phí:

**Khi lập lệnh và lên lịch, không giữ chỗ:**

- Không ghi Nợ tài khoản nguồn.
- Không ghi Có tài khoản thụ hưởng.
- Số dư ghi sổ và số dư có thể sử dụng không đổi do riêng lệnh tương lai.
- Lưu chỉ thị và trạng thái đã lên lịch.

**Nếu sản phẩm giữ chỗ 8.000.000 đồng:**

- Số dư ghi sổ chưa đổi.
- Số dư có thể sử dụng giảm 8.000.000 đồng.
- Lưu khoản giữ chỗ gắn với mã lệnh; không ghi Nợ tài khoản tiền gửi lần thứ hai.

**Khi đến ngày thực hiện và chuyển nội bộ thành công:**

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng nguồn | 8.000.000 | |
| Tiền gửi khách hàng thụ hưởng | | 8.000.000 |

Nếu hệ thống sử dụng tài khoản trung gian nội bộ, có thể phát sinh các bút toán chuyển tiếp theo sơ đồ kế toán. Bản chất cuối cùng là số dư nguồn giảm và số dư người thụ hưởng tăng đúng số tiền, mỗi bên một lần.

**Khi chuyển liên ngân hàng và ghi Nợ nguồn:**

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng nguồn | 8.000.000 | |
| Phải trả chuyển tiền liên ngân hàng/tài khoản thanh toán chờ | | 8.000.000 |

Khi quyết toán, khoản phải trả được tất toán qua tài khoản thanh toán tương ứng. Tài khoản đối ứng cụ thể phụ thuộc cơ chế thanh toán và sơ đồ kế toán của ngân hàng.

**Khi lệnh thất bại trước khi ghi Nợ:** không có bút toán tiền chuyển; giải phóng khoản giữ chỗ nếu đã tạo. **Khi đã ghi Nợ nhưng có bằng chứng giao dịch bị từ chối và tiền được hoàn:** ghi bút toán hoàn trả riêng có tham chiếu giao dịch gốc; không xóa bút toán ban đầu.

## 13. Gửi lại cùng lệnh và hai lệnh độc lập

Lệnh tương lai có thể được khách hàng gửi lại khi ứng dụng không nhận được xác nhận. Việc gửi lại cùng chỉ thị không tạo thêm một lần thanh toán. Hai lệnh độc lập là hai chỉ thị khác mã, được khách hàng xác nhận riêng và có thể cùng thực hiện nếu đủ điều kiện.

| Trường hợp | Dấu hiệu | Xử lý |
|---|---|---|
| Gửi lại cùng lệnh | Cùng mã lệnh gốc, cùng tài khoản nguồn, số tiền, người thụ hưởng và ngày yêu cầu | Trả trạng thái lệnh gốc; không tạo thêm lịch, giữ chỗ, phí hoặc bút toán |
| Hai lệnh độc lập | Hai mã lệnh riêng, mỗi lệnh được xác nhận riêng | Kiểm tra số dư, hạn mức và phê duyệt cho từng lệnh; mỗi lệnh có thể ghi Nợ một lần |
| Cùng mã nhưng sửa nội dung | Mã lệnh cũ nhưng thay số tiền, tài khoản hoặc người thụ hưởng | Từ chối như xung đột hoặc yêu cầu sửa theo quy trình; không ghi đè dữ liệu gốc |
| Gửi lại sau khi lệnh đã thành công | Cùng mã lệnh và chỉ nhằm lấy lại kết quả | Trả kết quả thành công của giao dịch gốc; không thực hiện thêm |
| Chưa rõ kết quả ngày thực hiện | Lệnh đã bắt đầu xử lý nhưng chưa có xác nhận cuối | Tra cứu bút toán và mã tham chiếu; không tạo lệnh mới để thử lại |

Ví dụ, khách hàng đặt lệnh FUT-801 chuyển 5 triệu đồng vào ngày 20. Do ứng dụng timeout, khách hàng gửi lại FUT-801. Ngân hàng phải trả trạng thái của lệnh gốc và không tạo thêm một chỉ thị. Sau đó khách hàng chủ động tạo FUT-802 cũng chuyển 5 triệu đồng vào cùng ngày. Đây là lệnh độc lập; ngân hàng phải kiểm tra lại tổng số tiền, số dư và hạn mức. Nếu cả hai lệnh đều đủ điều kiện, tài khoản có thể bị ghi Nợ hai lần, mỗi lần gắn với một mã lệnh và chứng từ riêng.

Không dùng cùng số tài khoản, cùng số tiền hoặc cùng ngày thực hiện để kết luận hai lệnh bị trùng. Ngược lại, không được coi hai lần gửi cùng mã lệnh là hai chỉ thị chỉ vì thời điểm gửi khác nhau.

## 14. Nhiều lệnh đến hạn cùng ngày và xử lý theo lô

Một khách hàng có thể đặt nhiều lệnh thanh toán một lần cho cùng ngày. Khi nhiều lệnh đến hạn cùng lúc, ngân hàng cần xác định thứ tự xử lý, cách cộng gộp hạn mức, cách kiểm tra số dư và cách xử lý khi một số lệnh đủ điều kiện còn lệnh khác không đủ.

Các quy tắc cần chốt:

- Thứ tự theo thời điểm khách hàng xác nhận, mã thứ tự xử lý, mức ưu tiên hoặc quy tắc sản phẩm.
- Số dư được kiểm tra sau khi tính các lệnh đã giữ chỗ hoặc đã ghi Nợ trước đó.
- Hạn mức ngày được tiêu thụ theo từng lệnh hay cộng gộp theo khách hàng/tài khoản.
- Một lệnh thất bại có làm dừng các lệnh khác không.
- Lệnh có cần xử lý nguyên tử theo nhóm hay từng lệnh độc lập.
- Cách thông báo kết quả từng lệnh và tổng kết quả ngày.

Mặc định nghiệp vụ nên thể hiện kết quả riêng cho từng lệnh, trừ khi khách hàng đã chọn một chỉ thị nhóm có quy tắc tất cả hoặc không lệnh nào. Nếu một nhóm có ba lệnh và lệnh thứ nhất thành công, lệnh thứ hai thiếu tiền, lệnh thứ ba vẫn phải được xét theo số dư còn lại và quy tắc ưu tiên. Không được báo cả nhóm thành công khi chỉ một phần lệnh hoàn tất.

Ví dụ số dư có thể sử dụng đầu ngày là 15 triệu đồng. Hai lệnh độc lập lần lượt 8 triệu và 9 triệu đến hạn. Nếu thứ tự xử lý là lệnh 8 triệu trước, lệnh này có thể thành công và làm số dư còn 7 triệu; lệnh 9 triệu sau đó phải thất bại hoặc chờ theo chính sách. Không được kiểm tra cả hai cùng lúc trên số dư đầu ngày rồi ghi Nợ tổng 17 triệu.

## 15. Giao dịch chưa rõ kết quả và đối soát

Nếu lệnh đến ngày thực hiện, hệ thống đã ghi Nợ hoặc gửi thanh toán nhưng phản hồi bị gián đoạn, ngân hàng phải giữ trạng thái chưa rõ kết quả. Không tự động đánh dấu thất bại và tạo lại lệnh, vì giao dịch có thể đã được quyết toán hoặc người thụ hưởng đã nhận tiền.

| Tình huống | Bằng chứng cần kiểm tra | Cách xử lý |
|---|---|---|
| Đến hạn nhưng chưa bắt đầu xử lý | Trạng thái lệnh, lịch chạy, điều kiện tài khoản | Xác định nguyên nhân chưa chạy; xử lý theo lịch và thời hạn đã cam kết |
| Ghi Nợ thành công nhưng chưa có phản hồi gửi mạng | Bút toán nguồn, tài khoản chờ, mã thông điệp | Tra cứu mã gốc và trạng thái gửi; không ghi Nợ lần hai |
| Đã gửi nhưng chưa có kết quả | Mã tham chiếu mạng, phản hồi đối tác, báo cáo thanh toán | Giữ trạng thái chưa rõ, tiếp tục tra soát |
| Đã quyết toán nhưng chưa xác nhận ghi Có | Sao kê tài khoản thanh toán và xác nhận ngân hàng nhận | Đối chiếu chặng nhận; không hoàn tiền chỉ vì ứng dụng chưa cập nhật |
| Thất bại trước ghi Nợ | Trạng thái từ chối và không có bút toán ghi Nợ | Đánh dấu thất bại; giải phóng giữ chỗ |
| Đã ghi Nợ, sau đó được hoàn trả | Bằng chứng tiền quay về và mã giao dịch hoàn | Ghi Có lại bằng bút toán hoàn trả riêng, xử lý phí theo điều khoản |

Đối soát cuối ngày cần so khớp danh sách lệnh đến hạn, lệnh đã xử lý, lệnh chưa chạy, bút toán ghi Nợ/Ghi Có, khoản giữ chỗ, tài khoản chờ, thông điệp thanh toán và xác nhận của ngân hàng nhận. Mỗi ngoại lệ phải có mã lệnh, số tiền, đồng tiền, tài khoản, ngày yêu cầu, ngày thực hiện, trạng thái, nguyên nhân, người phụ trách và thời hạn xử lý.

Không dùng bút toán điều chỉnh tổng để làm khớp số dư khi chưa xác định lệnh nào gây chênh lệch. Nếu cần điều chỉnh, phải tham chiếu lệnh gốc, có số tiền trước/sau, căn cứ, người lập và người duyệt.

## 16. Tải cao, độ trễ và tính đúng số dư

Vào đầu ngày, cuối ngày hoặc thời điểm nhiều lệnh cùng đến hạn, số lượng chỉ thị cần xử lý có thể tăng đột biến. Ngân hàng cần theo dõi độ trễ từ ngày đến hạn đến khi kiểm tra điều kiện, ghi Nợ, gửi thanh toán và cập nhật kết quả. Chỉ tiêu p95 và p99 nên được đo riêng theo kênh, loại giao dịch và quy mô lệnh.

Các yêu cầu nghiệp vụ:

- Mỗi lệnh chỉ được thực hiện một lần dù tiến trình xử lý hoặc thông báo kết quả được gửi lại.
- Kiểm tra số dư và hạn mức trên trạng thái mới nhất sau khi tính các lệnh đã được chấp nhận trước đó.
- Lệnh độc lập phải có mã riêng và được xét riêng; không gộp nhầm hoặc loại bỏ chỉ vì nội dung giống nhau.
- Lệnh thiếu tiền không được ghi Nợ một phần nếu khách hàng chưa đồng ý và sản phẩm không cho phép.
- Khoản giữ chỗ phải được giải phóng đúng một lần khi lệnh thành công, thất bại hoặc bị hủy.
- Trạng thái chưa rõ phải được tra cứu theo mã lệnh gốc và mã tham chiếu thanh toán; không tạo lệnh thay thế trước khi có kết luận.
- Lệnh chờ quá thời gian cam kết phải có cảnh báo, người phụ trách và thời hạn xử lý.
- Ngày thực hiện và ngày giá trị phải dựa trên lịch/múi giờ đã được xác định; không đổi ngày do hàng đợi xử lý chậm nếu không có căn cứ.

Tốc độ chạy lô không được làm sai số dư hoặc bỏ qua phê duyệt. Khi xử lý nhiều lệnh đồng thời trên một tài khoản, tổng số tiền được ghi Nợ không được vượt số dư có thể sử dụng và hạn mức được cấp, trừ khi tài khoản có thỏa thuận thấu chi hợp lệ.

## 17. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| FUT-01 | Khách hàng lập lệnh một lần cho ngày làm việc tương lai | Lệnh được lưu với mã duy nhất, ngày yêu cầu, tài khoản nguồn, người nhận và số tiền; chưa ghi Nợ tiền chuyển tại thời điểm lên lịch. |
| FUT-02 | Ngày yêu cầu rơi vào ngày nghỉ | Áp dụng quy tắc ngày đã công bố hoặc yêu cầu khách chọn ngày khác; ngày thực hiện mới được thể hiện rõ. |
| FUT-03 | Khách hàng chọn ngày sau cut-off của dịch vụ | Giữ ngày lập lệnh; xác định ngày thực hiện theo chu kỳ tiếp theo và thông báo cho khách hàng. |
| FUT-04 | Lệnh được đặt theo chính sách không giữ chỗ | Số dư ghi sổ và số dư có thể sử dụng không đổi do riêng lệnh tương lai; lệnh được kiểm tra lại khi đến hạn. |
| FUT-05 | Lệnh được đặt theo chính sách giữ chỗ | Số dư ghi sổ không đổi; số dư có thể sử dụng giảm đúng số tiền giữ chỗ; khoản giữ có mã và thời hạn. |
| FUT-06 | Lệnh bị hủy trước ngày thực hiện khi đã giữ chỗ | Lệnh chuyển sang đã hủy; khoản giữ chỗ được giải phóng đúng một lần; không ghi Nợ tiền chuyển. |
| FUT-07 | Số dư đủ lúc lập lệnh nhưng thiếu vào ngày thực hiện | Không ghi Nợ vượt số dư; áp dụng đúng chính sách thất bại/chờ bổ sung/thử lại và thông báo lý do. |
| FUT-08 | Phí thu vào ngày thực hiện làm tổng ghi Nợ vượt số dư | Không thực hiện nếu tổng tiền chuyển và phí vượt số dư có thể sử dụng; hiển thị rõ số tiền cần có. |
| FUT-09 | Tài khoản nguồn bị khóa hoặc hạn chế trước ngày thực hiện | Lệnh không được ghi Nợ trái phạm vi hạn chế; chuyển trạng thái và thông báo theo chính sách. |
| FUT-10 | Hạn mức ngày đã bị các giao dịch khác sử dụng trước ngày thực hiện | Lệnh được kiểm tra theo hạn mức còn lại đúng phạm vi; không vượt hạn mức do chỉ kiểm tra lúc đặt lịch. |
| FUT-11 | Phê duyệt doanh nghiệp bị thu hồi trước ngày thực hiện | Áp dụng quy tắc hiệu lực phê duyệt; yêu cầu duyệt lại hoặc từ chối theo chính sách, có lưu lý do. |
| FUT-12 | Người thụ hưởng hoặc tài khoản nhận không còn hợp lệ | Không ghi Có nhầm; lệnh thất bại hoặc chờ xác minh theo quy trình. |
| FUT-13 | Khách hàng đổi số tiền hoặc người thụ hưởng khi lệnh còn được phép sửa | Kiểm tra lại số dư, hạn mức, phí và phê duyệt; lưu giá trị trước/sau và xác nhận mới. |
| FUT-14 | Khách hàng hủy lệnh trước khi gửi thanh toán | Hủy thành công theo quyền; giải phóng giữ chỗ; không phát sinh bút toán thanh toán. |
| FUT-15 | Khách hàng yêu cầu hủy sau khi lệnh đã gửi mạng | Chuyển sang quy trình thu hồi/tra soát; không báo đã hủy hoặc hoàn tiền khi chưa có kết quả. |
| FUT-16 | Cùng mã lệnh được gửi lại do timeout | Trả trạng thái lệnh gốc; không tạo lịch, giữ chỗ, phí hoặc bút toán thứ hai. |
| FUT-17 | Hai lệnh độc lập cùng ngày và cùng số tiền | Mỗi lệnh có mã riêng, được kiểm tra độc lập; cả hai có thể ghi Nợ nếu đủ số dư, hạn mức và phê duyệt. |
| FUT-18 | Hai lệnh độc lập 8 triệu và 9 triệu cùng đến hạn khi số dư là 15 triệu | Xử lý theo thứ tự và chính sách; không cùng kiểm tra trên số dư ban đầu rồi ghi Nợ vượt 15 triệu. |
| FUT-19 | Một lệnh trong nhóm nhiều lệnh thất bại vì thiếu tiền | Kết quả từng lệnh được thể hiện riêng; các lệnh khác xử lý theo số dư còn lại và quy tắc nhóm đã thỏa thuận. |
| FUT-20 | Đã ghi Nợ nhưng phản hồi thanh toán chưa rõ | Giữ trạng thái chưa rõ, tra cứu mã gốc và đối chiếu bút toán/thông điệp; không ghi Nợ hoặc gửi lệnh mới lần hai. |
| FUT-21 | Lệnh thất bại trước ghi Nợ nhưng đang có khoản giữ chỗ | Không ghi Nợ tiền chuyển; giải phóng khoản giữ chỗ và ghi nhận lý do thất bại. |
| FUT-22 | Lệnh đã ghi Nợ, sau đó ngân hàng nhận trả lại tiền | Ghi bút toán hoàn trả riêng có tham chiếu; số dư khách hàng tăng lại theo số tiền thực hoàn và phí hợp lệ. |
| FUT-23 | Nhiều lệnh đến hạn cùng lúc trong batch | Mỗi lệnh có kết quả riêng, số dư/hạn mức được cập nhật tuần tự hoặc theo quy tắc ưu tiên đã công bố; không phát sinh ghi Nợ trùng. |
| FUT-24 | Đối soát cuối ngày có lệnh đến hạn chưa rõ kết quả | Có danh sách ngoại lệ theo mã lệnh, số tiền, ngày thực hiện, trạng thái, bút toán, người phụ trách và thời hạn; chỉ đóng khi có bằng chứng. |

Lệnh thanh toán một lần vào ngày tương lai đạt yêu cầu khi chỉ thị được lưu đúng nội dung và ngày yêu cầu, khách hàng hiểu rõ việc giữ chỗ và thu phí, các điều kiện thay đổi được kiểm tra lại vào ngày thực hiện, số dư và hạn mức không bị sử dụng vượt, mỗi mã lệnh chỉ tạo một lần tác động tài chính, và giao dịch chưa rõ kết quả được tra soát đến khi có bằng chứng cuối cùng.
