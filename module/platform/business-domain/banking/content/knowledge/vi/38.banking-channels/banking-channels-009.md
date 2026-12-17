# Lịch sử giao dịch hiển thị khi kết quả đang được tra soát

Lịch sử giao dịch trên ứng dụng, Internet Banking, ATM, quầy và kênh hỗ trợ phải phản ánh đúng trạng thái mà ngân hàng đã xác minh tại thời điểm khách hàng xem. Khi một lệnh đã được tiếp nhận nhưng kết quả thanh toán chưa rõ, giao dịch vẫn cần xuất hiện trong lịch sử với trạng thái phù hợp, mã tham chiếu và thông tin về tác động số dư. Không được tự chuyển trạng thái thành thành công hoặc thất bại chỉ vì kênh bị timeout hay chưa nhận được phản hồi.

Một giao dịch có thể có ba trạng thái khác nhau cần theo dõi song song:

1. **Trạng thái lệnh:** ngân hàng đã nhận yêu cầu, đang xử lý, đã chấp nhận, từ chối hay đã hủy lệnh.
2. **Trạng thái tiền:** tiền đang được giữ, đã ghi Nợ, đang qua hệ thống thanh toán, đã ghi Có người nhận, bị trả lại hay đang chờ hoàn.
3. **Trạng thái ghi sổ:** bút toán đã được ghi nhận vào sổ tài khoản hay mới là khoản chờ/giữ chỗ chưa ghi sổ.

Khách hàng có thể thấy trạng thái “Đang tra soát” trong khi tiền đã bị ghi Nợ ở tài khoản nguồn nhưng ngân hàng chưa xác nhận người nhận đã được ghi Có. Cũng có trường hợp tiền mới bị giữ, chưa ghi Nợ chính thức. Hai tình huống này phải được giải thích khác nhau vì tác động lên số dư khả dụng và số dư sổ cái khác nhau.

## 1. Vì sao giao dịch chưa rõ kết quả vẫn phải hiển thị?

Khi khách hàng gửi lệnh chuyển tiền, thanh toán hóa đơn, quét QR, rút tiền ATM hoặc thanh toán thẻ, kênh có thể mất kết nối trước khi nhận phản hồi cuối cùng. Việc không nhận được phản hồi không chứng minh giao dịch thất bại. Lệnh có thể đã được xử lý ở ngân hàng, đơn vị chuyển mạch, ngân hàng nhận hoặc bên chấp nhận thanh toán.

Nếu lịch sử không hiển thị giao dịch, khách hàng có thể gửi lại lệnh và tạo ra hai giao dịch hợp lệ hoặc hai lần trừ tiền. Nếu lịch sử hiển thị “Thành công” quá sớm, khách hàng có thể tin rằng người nhận đã có tiền dù giao dịch còn đang ở clearing. Nếu hiển thị “Thất bại” trong khi tiền đã bị ghi Nợ, khách hàng sẽ khó hiểu vì sao số dư giảm.

Vì vậy, lịch sử giao dịch cần:

- Hiển thị giao dịch đã được ngân hàng tiếp nhận, kể cả khi kết quả cuối cùng chưa xác định.
- Phân biệt rõ “Đang xử lý”, “Đang tra soát”, “Đã hoàn tất”, “Không thành công” và “Đang hoàn tiền”.
- Nêu tác động hiện tại đến số dư khả dụng, số dư sổ cái và khoản tiền đang bị giữ.
- Giữ nguyên mã tham chiếu để khách hàng và ngân hàng tra cứu cùng một giao dịch.
- Cập nhật trạng thái khi có bằng chứng mới, đồng thời lưu lịch sử các lần thay đổi.
- Hướng dẫn khách hàng không gửi lại cùng lệnh trong khi kết quả chưa rõ; nếu cần thanh toán một lần khác, phải tạo chỉ thị mới và hiểu đó là giao dịch độc lập.

## 2. Phân biệt trạng thái lệnh, trạng thái tiền và trạng thái ghi sổ

| Chiều trạng thái | Ví dụ trạng thái | Câu hỏi nghiệp vụ cần trả lời |
|---|---|---|
| Lệnh | Đã tiếp nhận, đang xử lý, đang tra soát, từ chối, hủy | Ngân hàng đã nhận yêu cầu chưa? Có quyết định cuối cùng chưa? |
| Tiền | Chưa giữ, đã giữ, đã ghi Nợ, đang clearing, đã ghi Có người nhận, bị trả lại | Tiền hiện ở đâu? Có bị phong tỏa/giữ không? Người nhận đã nhận tiền chưa? |
| Ghi sổ | Chưa ghi sổ, bút toán chờ, đã ghi sổ, đã đảo, đã hoàn tiền | Số dư sổ cái đã thay đổi chưa? Bút toán nào là bút toán chính thức? |

Một nhãn trạng thái trên giao diện có thể tóm tắt cả ba chiều, nhưng dữ liệu nền phải lưu riêng. Ví dụ “Đang tra soát” không đủ để biết tiền đã ghi Nợ hay mới bị giữ. Màn hình chi tiết phải cho biết tác động số dư tương ứng.

### 2.1. Bộ trạng thái hiển thị gợi ý

| Trạng thái hiển thị | Điều kiện nghiệp vụ | Ý nghĩa với khách hàng |
|---|---|---|
| Chưa xác nhận tiếp nhận | Kênh đã gửi yêu cầu nhưng chưa nhận được xác nhận từ ngân hàng và chưa có mã tham chiếu phía ngân hàng | Ứng dụng chưa xác minh được ngân hàng đã nhận lệnh; đây là dấu vết lần gửi của kênh, chưa phải giao dịch được ngân hàng xác nhận |
| Đã tiếp nhận | Kênh/ngân hàng đã cấp mã tham chiếu và xác nhận nhận yêu cầu | Ngân hàng đã nhận yêu cầu; chưa khẳng định tiền đã chuyển |
| Đang xử lý | Lệnh đang được xử lý trong ngân hàng hoặc gửi sang đối tác | Chưa có kết quả cuối cùng |
| Đang tra soát | Đã phát sinh kết quả không rõ, thiếu phản hồi hoặc có chênh lệch cần xác minh | Ngân hàng đang kiểm tra giao dịch; khách hàng không cần gửi lại cùng lệnh |
| Đã hoàn tất | Có bằng chứng giao dịch hoàn thành theo quy tắc của kênh/sản phẩm | Giao dịch đã hoàn tất ở phạm vi được mô tả |
| Không thành công | Có kết quả từ chối/thất bại xác định và không còn khả năng hoàn tất theo lệnh đó | Lệnh không hoàn thành; cần hiển thị rõ tiền đã được giải phóng/hoàn lại hay chưa |
| Đang hoàn tiền | Giao dịch đã bị trả/đảo hoặc có quyết định hoàn, nhưng tiền chưa về tài khoản nguồn | Khoản hoàn đang được xử lý |
| Đã hoàn tiền | Bút toán hoàn/đảo đã được ghi nhận và tiền đã có hiệu lực về tài khoản | Tiền đã được hoàn; liên kết với giao dịch ban đầu |
| Đã hủy | Lệnh được hủy hợp lệ trước khi hoàn tất | Lệnh đã dừng; nêu rõ khoản giữ chỗ đã giải phóng hay chưa |

Không dùng “Thất bại” cho mọi giao dịch timeout. Chỉ dùng “Không thành công” khi ngân hàng có kết quả xác định. Nếu chưa xác định được tiền đã đến người nhận hay chưa, phải giữ trạng thái “Đang tra soát” hoặc nhãn tương đương.

Nếu ứng dụng timeout trước khi nhận được xác nhận tiếp nhận, có thể giữ dấu vết lần gửi bằng mã yêu cầu phía kênh và nhãn “Chưa xác nhận tiếp nhận”. Không tự tạo mã tham chiếu ngân hàng hoặc nói rằng ngân hàng đã nhận tiền. Khi tra cứu được lệnh gốc ở ngân hàng, liên kết dấu vết đó với mã tham chiếu chính thức; nếu không tìm thấy lệnh, chỉ kết luận không tiếp nhận sau khi đối chiếu đủ nguồn và quy tắc xử lý.

### 2.2. Chuyển trạng thái theo bằng chứng

Một vòng đời minh họa:

~~~text
Đã tiếp nhận
    |
    v
Đang xử lý
    |
    +---- Có xác nhận hoàn tất ----------------> Đã hoàn tất
    |
    +---- Có kết quả từ chối xác định ----------> Không thành công
    |
    +---- Timeout / thiếu phản hồi / chênh lệch
                    |
                    v
               Đang tra soát
                    |
                    +---- Xác nhận hoàn tất -----> Đã hoàn tất
                    |
                    +---- Xác nhận thất bại -----> Không thành công
                    |                                  |
                    |                                  v
                    |                             Đang hoàn tiền
                    |                                  |
                    |                                  v
                    |                             Đã hoàn tiền
                    |
                    +---- Cần bổ sung thông tin --> Tiếp tục tra soát
~~~

Trạng thái “Đã hoàn tất” và “Đã hoàn tiền” là hai kết quả khác nhau. Hoàn tiền phải liên kết với giao dịch ban đầu; không ghi đè lịch sử cũ thành “Không có giao dịch”.

## 3. Các trạng thái số dư phải hiển thị đúng

Khách hàng thường quan tâm tiền có thể sử dụng được hay không. Lịch sử cần phân biệt:

- **Số dư sổ cái:** số dư đã ghi nhận bằng các bút toán chính thức.
- **Số dư khả dụng:** số tiền có thể sử dụng sau khi tính các khoản giữ chỗ, phong tỏa, hạn mức thấu chi và các quy tắc sản phẩm.
- **Khoản đang giữ/chờ:** tiền đã bị dành riêng cho một giao dịch nhưng chưa nhất thiết ghi Nợ vào sổ cái.
- **Khoản đang clearing/tra soát:** tiền có thể đã ghi Nợ hoặc đang chờ xác nhận giữa các bên; phải hiển thị đúng trạng thái thực tế.

Ví dụ tài khoản có số dư sổ cái 50 triệu đồng. Ngân hàng giữ 10 triệu cho một giao dịch chuyển tiền chưa rõ kết quả:

| Chỉ tiêu | Trước giao dịch | Trong thời gian tra soát |
|---|---:|---:|
| Số dư sổ cái | 50.000.000 | 50.000.000 |
| Khoản đang giữ | 0 | 10.000.000 |
| Số dư khả dụng | 50.000.000 | 40.000.000 |

Nếu ngân hàng đã ghi Nợ chính thức 10 triệu và đang chờ ngân hàng nhận xác nhận, số dư sổ cái có thể là 40 triệu. Khi đó không được vừa trừ 10 triệu khỏi số dư sổ cái, vừa trừ thêm 10 triệu lần nữa như một khoản giữ chỗ độc lập nếu cùng một khoản tiền.

Giao diện phải cho biết khoản tiền bị giữ hay đã ghi Nợ. Không chỉ hiển thị một con số “Số dư còn lại” mà không giải thích cơ sở.

## 4. Dữ liệu cần hiển thị trong lịch sử giao dịch

Mỗi dòng lịch sử cần đủ thông tin để khách hàng nhận ra giao dịch và ngân hàng tra cứu được giao dịch đó.

| Trường | Nội dung hiển thị/quy tắc |
|---|---|
| Tên giao dịch | Chuyển tiền, thanh toán hóa đơn, QR, rút tiền, thanh toán thẻ, nộp tiền, chuyển khoản nội bộ... |
| Số tiền và đồng tiền | Hiển thị dấu cộng/trừ hoặc chiều tiền vào/ra rõ ràng |
| Trạng thái | Đã tiếp nhận, đang xử lý, đang tra soát, đã hoàn tất, không thành công, đang/đã hoàn tiền |
| Ngày giờ | Thời điểm tạo lệnh và thời điểm cập nhật gần nhất; phân biệt với ngày giá trị nếu cần |
| Tài khoản nguồn | Tên loại tài khoản và số tài khoản đã che một phần |
| Người nhận/đơn vị chấp nhận | Tên và thông tin định danh đã che theo chính sách riêng tư |
| Kênh | Mobile Banking, Internet Banking, ATM, POS, QR, quầy, tổng đài hoặc kênh đối tác |
| Mã tham chiếu | Mã giao dịch duy nhất để khách hàng và nhân viên tra soát |
| Phí | Phí đã thu, dự kiến thu hoặc chưa xác định; không gộp vào số tiền chuyển nếu cần đối chiếu |
| Tác động số dư | Đã ghi Nợ, đang giữ, chưa ghi sổ, đã ghi Có người nhận hoặc đang chờ |
| Ngày giá trị | Ngày bút toán có hiệu lực nếu khác ngày tạo lệnh/ngày ghi sổ |
| Nội dung tra soát | Thông tin ngắn về việc ngân hàng đang xác minh và bước tiếp theo |

Thông tin chi tiết có thể khác theo sản phẩm. Không hiển thị dữ liệu nhạy cảm của người nhận, số thẻ đầy đủ, số tài khoản đầy đủ, thông tin xác thực hoặc dữ liệu của bên thứ ba không cần thiết.

### 4.1. Dòng lịch sử và màn hình chi tiết

Ở danh sách, khách hàng cần thấy nhanh số tiền, chiều tiền, người nhận/đơn vị, thời điểm và trạng thái. Ở màn hình chi tiết, cần thêm:

- Mã tham chiếu gốc và mã tham chiếu đối tác nếu có thể công bố.
- Tình trạng tiền: đang giữ, đã ghi Nợ, đang chuyển, đã ghi Có hoặc đang hoàn.
- Số tiền giao dịch, phí và tổng số tiền bị trừ/đang giữ.
- Thời điểm cập nhật trạng thái gần nhất.
- Nguyên nhân đang tra soát ở mức có thể cung cấp.
- Hướng dẫn khách hàng có cần hành động gì không.
- Kênh liên hệ và mã hồ sơ hỗ trợ khi cần.

Không đưa thông tin kỹ thuật nội bộ, dữ liệu chống gian lận hoặc thông tin của ngân hàng đối tác vượt quá phạm vi được phép hiển thị.

## 5. Ví dụ chuyển tiền liên ngân hàng đang tra soát

Khách hàng A chuyển 10 triệu đồng từ tài khoản thanh toán sang tài khoản tại ngân hàng B. Kênh Mobile Banking đã nhận lệnh và trả mã tham chiếu MB-240915-001. Ngân hàng nguồn ghi Nợ 10 triệu đồng nhưng chưa nhận xác nhận cuối cùng từ hệ thống thanh toán/ngân hàng nhận.

Tại thời điểm khách hàng mở lịch sử:

| Trường | Giá trị minh họa |
|---|---|
| Loại giao dịch | Chuyển tiền liên ngân hàng |
| Số tiền | 10.000.000 VND |
| Người nhận | Nguyễn A***, tài khoản ****6789 tại Ngân hàng B |
| Kênh | Mobile Banking |
| Trạng thái | Đang tra soát |
| Mã tham chiếu | MB-240915-001 |
| Tình trạng tiền | Đã ghi Nợ tài khoản nguồn; đang xác minh kết quả ghi Có người nhận |
| Số dư sổ cái | Đã giảm 10 triệu nếu bút toán ghi Nợ đã được hạch toán |
| Số dư khả dụng | Đã giảm 10 triệu theo bút toán ghi Nợ |
| Hướng dẫn | Không gửi lại cùng lệnh; dùng mã tham chiếu khi liên hệ ngân hàng |

Khi ngân hàng B xác nhận đã ghi Có người nhận, trạng thái chuyển thành “Đã hoàn tất”. Nếu hệ thống xác nhận giao dịch bị từ chối và tiền được hoàn, lịch sử hiển thị “Đang hoàn tiền” rồi “Đã hoàn tiền” khi bút toán hoàn có hiệu lực.

Không đánh dấu “Đã hoàn tiền” ngay khi có thông điệp từ chối nếu tiền chưa về tài khoản nguồn. Không xóa dòng “Đang tra soát”; cần giữ dòng giao dịch gốc và liên kết bút toán hoàn.

## 6. Ví dụ chỉ giữ tiền, chưa ghi Nợ chính thức

Một lệnh thanh toán hóa đơn 2 triệu đồng được ngân hàng tiếp nhận. Theo thiết kế sản phẩm, ngân hàng giữ 2 triệu trong khi chờ xác nhận từ đơn vị thanh toán, chưa ghi Nợ chính thức.

| Chỉ tiêu | Trước lệnh | Sau khi giữ tiền |
|---|---:|---:|
| Số dư sổ cái | 15.000.000 | 15.000.000 |
| Khoản đang giữ | 0 | 2.000.000 |
| Số dư khả dụng | 15.000.000 | 13.000.000 |

Lịch sử phải hiển thị “Đang xử lý” hoặc “Đang tra soát” theo trạng thái thực tế, đồng thời ghi rõ “2.000.000 VND đang được giữ, chưa ghi Nợ chính thức”. Nếu giao dịch thất bại, khoản giữ được giải phóng và số dư khả dụng tăng lại. Nếu giao dịch thành công, khoản giữ được chuyển thành bút toán ghi Nợ; không trừ số dư khả dụng thêm lần nữa.

## 7. Phân biệt retry cùng lệnh với hai giao dịch hợp lệ

Đây là kiểm soát bắt buộc đối với lịch sử giao dịch và số dư tài khoản. Cùng một lệnh bị gửi lại do timeout chỉ là một ý định thanh toán. Hai lệnh độc lập do khách hàng chủ động xác nhận là hai ý định riêng, dù cùng tài khoản nguồn, người nhận, số tiền và thời điểm gần nhau.

| Trường hợp | Dấu hiệu | Cách hiển thị và hạch toán |
|---|---|---|
| Retry cùng lệnh | Cùng mã yêu cầu gốc/khóa chống gửi trùng và nội dung không đổi | Một giao dịch gốc trong lịch sử; các lần gửi lại chỉ cập nhật trạng thái của giao dịch đó; chỉ một lần trừ tiền |
| Hai lệnh hợp lệ | Hai mã lệnh riêng, hai lần xác nhận hợp lệ | Hai dòng lịch sử và hai lần trừ tiền nếu cả hai đều được thực hiện |
| Cùng số tiền, cùng người nhận nhưng khác mã | Có thể là hai lệnh hợp lệ | Không tự gộp; kiểm tra mã lệnh và xác nhận của khách hàng |
| Cùng mã nhưng thay đổi số tiền/người nhận | Nội dung không khớp yêu cầu ban đầu | Báo xung đột, không thay đổi giao dịch gốc |
| Timeout sau khi đã ghi Nợ | Kênh không nhận phản hồi nhưng giao dịch có thể đã đi tiếp | Hiển thị giao dịch gốc là đang tra soát; tra cứu trạng thái, không gửi lại lệnh |

Ví dụ:

- A tạo lệnh T-100 chuyển 5 triệu cho B. Ứng dụng timeout và tự gửi lại cùng mã T-100. Lịch sử chỉ có một giao dịch 5 triệu.
- Sau đó A chủ động mở màn hình chuyển tiền và xác nhận lệnh T-101 chuyển thêm 5 triệu cho B. Đây là lệnh độc lập. Nếu hợp lệ, lịch sử có hai giao dịch 5 triệu và tài khoản bị trừ tổng cộng 10 triệu.

Không dùng riêng số tiền, người nhận, tài khoản nguồn hoặc khoảng thời gian để kết luận hai giao dịch là trùng. Nhân viên hỗ trợ phải tra cứu mã lệnh gốc, mã tham chiếu thanh toán, dấu xác nhận của khách hàng và bút toán.

## 8. Lịch sử nhất quán giữa các kênh

Khách hàng có thể tạo lệnh trên Mobile Banking nhưng tra cứu tại Internet Banking, ATM, quầy hoặc tổng đài. Các kênh phải tham chiếu cùng một giao dịch gốc và hiển thị trạng thái có cùng ý nghĩa.

| Kênh | Yêu cầu hiển thị |
|---|---|
| Mobile Banking | Cập nhật nhanh trạng thái, số dư khả dụng, khoản đang giữ và hướng dẫn không gửi lại lệnh |
| Internet Banking | Hiển thị cùng mã tham chiếu và trạng thái; cho phép xem chi tiết/lưu chứng từ theo quyền |
| ATM | Hiển thị trạng thái và số tiền liên quan nếu giao dịch phát sinh tại ATM; không khẳng định tiền đã trả nếu ATM chưa xác nhận |
| Quầy | Nhân viên tra cứu được cùng mã giao dịch, trạng thái tiền, bút toán và hồ sơ tra soát |
| Tổng đài/chat hỗ trợ | Tra cứu cùng trạng thái; không yêu cầu khách hàng tạo lệnh mới để kiểm tra |
| SMS/email/push | Nội dung thông báo phải khớp trạng thái đã xác minh; không gửi thông báo thành công trước khi có bằng chứng |

Nếu một kênh cập nhật chậm, cần hiển thị thời điểm cập nhật gần nhất và không đưa ra trạng thái mâu thuẫn. Ví dụ Mobile Banking hiển thị “Đang tra soát” trong khi tổng đài nói “Thất bại” mà chưa có bút toán hoàn là không nhất quán.

Một giao dịch có thể có nhiều mã kỹ thuật của các bên tham gia. Mã khách hàng nhìn thấy cần ổn định và liên kết được đến các mã nội bộ/đối tác; không thay đổi mã hiển thị mỗi khi giao dịch được gửi lại hoặc chuyển qua một đơn vị xử lý khác.

## 9. Khác biệt theo loại giao dịch và kênh

Không phải mọi trạng thái chờ đều có cùng ý nghĩa. Lịch sử cần giải thích theo đặc điểm sản phẩm.

### 9.1. Chuyển khoản nội bộ

Nếu chuyển khoản giữa hai tài khoản cùng ngân hàng, ngân hàng thường có thể xác nhận nhanh hơn vì không phải chờ hệ thống thanh toán liên ngân hàng. Tuy nhiên, vẫn có thể phát sinh trạng thái chờ do kiểm soát gian lận, hạn mức, phong tỏa, lỗi ghi sổ hoặc cần xác minh thông tin người nhận.

Khi ghi Nợ và ghi Có được thực hiện trong cùng một giao dịch kế toán, hai phía phải khớp. Nếu chỉ một phía được ghi nhận do sự cố, giao dịch phải được xử lý như ngoại lệ; không tự hiển thị hoàn tất cho cả hai tài khoản.

### 9.2. Chuyển khoản liên ngân hàng

Tiền có thể đi qua hệ thống thanh toán, ngân hàng trung gian hoặc ngân hàng nhận. Các trạng thái cần phân biệt: đã gửi lệnh, đã ghi Nợ nguồn, đang chờ clearing, ngân hàng nhận đã ghi Có, bị từ chối hoặc bị trả lại.

Thông báo “đã gửi sang hệ thống thanh toán” không đồng nghĩa “người nhận đã có tiền”. Lịch sử chỉ chuyển sang hoàn tất theo tiêu chí xác nhận của kênh và sản phẩm.

### 9.3. Thanh toán thẻ

Giao dịch thẻ có thể có bước cấp phép (authorization) trước khi có bút toán quyết toán (clearing/settlement). Khoản cấp phép thường làm giảm số dư khả dụng thông qua giữ chỗ; số tiền quyết toán có thể khác số tiền cấp phép do tiền tip, tỷ giá, tiền đặt cọc hoặc điều chỉnh hợp lệ.

Lịch sử cần phân biệt:

- Đang giữ tiền theo cấp phép.
- Đã quyết toán và ghi sổ.
- Hủy cấp phép/giải phóng khoản giữ.
- Hoàn tiền do đơn vị chấp nhận thanh toán gửi.
- Tranh chấp/chargeback đang xử lý.

Không coi giải phóng khoản giữ là một khoản tiền hoàn mới nếu trước đó chưa có bút toán ghi Nợ chính thức. Không cộng khoản hoàn tiền vào số dư khả dụng hai lần.

### 9.4. Rút tiền ATM

Nếu ATM đã trừ tài khoản nhưng máy không nhả tiền hoặc không xác định được việc nhả tiền, lịch sử cần hiển thị giao dịch đang tra soát. Ngân hàng phải đối chiếu nhật ký ATM, trạng thái thiết bị, số tiền thực xuất, bút toán tài khoản và kết quả kiểm quỹ.

Chỉ ghi nhận hoàn tiền khi có quyết định và bút toán hoàn hợp lệ. Nếu ATM nhả tiền nhưng thông báo về hệ thống chậm, không tự hoàn tiền chỉ dựa trên phản ánh mà chưa đối soát.

### 9.5. Thanh toán QR và hóa đơn

Giao dịch QR/hóa đơn có thể được ngân hàng nguồn tiếp nhận nhưng đơn vị chấp nhận thanh toán chưa xác nhận. Lịch sử phải thể hiện mã đơn hàng/hóa đơn hoặc mã tham chiếu có thể dùng tra soát, trạng thái tiền và trạng thái xác nhận của đơn vị nhận.

Không yêu cầu khách hàng thanh toán lại hóa đơn khi lệnh gốc đang tra soát. Nếu khách hàng tạo lệnh mới sau khi được thông báo rõ rủi ro, hai lệnh phải được phân biệt và xử lý hoàn/hoàn trả nếu phát sinh thu trùng.

### 9.6. Nộp tiền tại quầy

Giao dịch nộp tiền mặt cần phân biệt tiền đã được nhân viên nhận và kiểm đếm, chứng từ giao dịch đã lập, bút toán đã ghi sổ và khoản tiền đang chờ xác minh. Biên lai tiếp nhận không thay thế bằng chứng ghi Có cuối cùng nếu giao dịch đang bị giữ để kiểm tra.

## 10. Giao dịch bị từ chối, đảo và hoàn tiền

Các khái niệm sau phải được phân biệt:

| Khái niệm | Ý nghĩa | Cách hiển thị |
|---|---|---|
| Từ chối trước ghi sổ | Lệnh bị từ chối và không có bút toán ghi Nợ cuối cùng | Không thành công; khoản giữ nếu có phải được giải phóng |
| Reversal/đảo giao dịch | Bút toán đảo giao dịch đã ghi nhận hoặc hủy một giao dịch cấp phép | Hiển thị liên kết với giao dịch gốc, phân biệt đảo bút toán với giải phóng hold |
| Refund/hoàn tiền | Đơn vị nhận/người bán khởi tạo khoản hoàn sau giao dịch | Dòng hoàn tiền riêng, tham chiếu giao dịch mua ban đầu |
| Return/tiền bị trả lại | Hệ thống thanh toán/ngân hàng nhận trả lại tiền chuyển | Ghi rõ giao dịch gốc và dòng tiền trả lại |
| Chargeback/tranh chấp thẻ | Quy trình xử lý tranh chấp theo quy tắc thẻ | Hiển thị đang tranh chấp/đã điều chỉnh theo trạng thái và bằng chứng |

Một giao dịch đã hoàn tất có thể có một dòng hoàn tiền mới sau đó. Không xóa giao dịch mua ban đầu hoặc sửa số tiền gốc thành 0. Lịch sử phải cho phép khách hàng thấy cả giao dịch ban đầu và giao dịch hoàn có liên kết.

## 11. Thông tin hướng dẫn khách hàng trong thời gian tra soát

Thông báo cần trả lời ba câu hỏi:

1. Ngân hàng đã nhận lệnh chưa?
2. Tiền hiện đang bị giữ, đã ghi Nợ hay chưa bị trừ?
3. Khách hàng cần làm gì tiếp theo?

Ví dụ nội dung:

~~~text
Trạng thái: Đang tra soát
Số tiền: 10.000.000 VND
Mã tham chiếu: MB-240915-001
Tình trạng tiền: Đã ghi Nợ tài khoản nguồn.
Ngân hàng đang xác minh kết quả tại ngân hàng nhận.
Vui lòng không gửi lại cùng lệnh trong thời gian tra soát.
Bạn có thể cung cấp mã tham chiếu này khi liên hệ ngân hàng.
~~~

Nếu tiền chỉ đang giữ, thông báo phải ghi rõ “đang giữ, chưa ghi Nợ chính thức”. Không dùng chung một mẫu cho cả hai trường hợp.

Không hứa thời điểm hoàn tiền nếu chưa có SLA hoặc kết quả đối tác xác nhận. Nếu có thời gian xử lý dự kiến, ghi đó là thời gian dự kiến và nêu mốc cập nhật tiếp theo theo chính sách ngân hàng.

## 12. Nhân viên hỗ trợ tra cứu và xử lý hồ sơ

Nhân viên cần xem được cùng một hồ sơ giao dịch với khách hàng, nhưng mức dữ liệu hiển thị tùy quyền.

Thông tin phục vụ tra soát:

- Mã giao dịch hiển thị cho khách hàng.
- Mã lệnh gốc và mã chống gửi trùng.
- Mã tham chiếu của hệ thống thanh toán/đối tác.
- Tài khoản nguồn và tài khoản nhận ở dạng che phù hợp.
- Số tiền, đồng tiền, phí và số tiền thực bị giữ/ghi Nợ.
- Thời điểm tạo lệnh, thời điểm gửi, thời điểm nhận phản hồi và ngày giá trị.
- Kênh khởi tạo và kênh khách hàng đang tra cứu.
- Trạng thái lệnh, trạng thái tiền và trạng thái ghi sổ.
- Bút toán ghi Nợ, ghi Có, giữ chỗ, giải phóng, đảo hoặc hoàn tiền.
- Bằng chứng từ ngân hàng nhận/đơn vị chấp nhận thanh toán.
- Người/đơn vị phụ trách, hạn xử lý và kết quả trao đổi với khách hàng.

Nhân viên không được tự chuyển trạng thái sang thành công/thất bại để đóng yêu cầu khi chưa có bằng chứng. Mọi điều chỉnh thủ công cần có lý do, thẩm quyền, người thực hiện và người phê duyệt theo quy định.

## 13. Đối soát giao dịch đang tra soát

Đối soát cần nối được lịch sử kênh với sổ tài khoản và các bên thanh toán:

1. Yêu cầu gốc khách hàng gửi từ kênh nào, vào thời điểm nào.
2. Mã tham chiếu khách hàng và mã chống gửi trùng.
3. Bút toán ghi Nợ/ghi Có hoặc khoản giữ chỗ đã tạo.
4. Trạng thái gửi lệnh và phản hồi của hệ thống thanh toán.
5. Trạng thái tại ngân hàng nhận/đơn vị chấp nhận thanh toán.
6. Ngày giao dịch, ngày ghi sổ và ngày giá trị.
7. Khoản tiền bị giữ, giải phóng, ghi Nợ, ghi Có hoặc hoàn lại.
8. Phí đã thu và phí được hoàn nếu có.
9. Các lần retry và các lệnh độc lập cùng tài khoản.
10. Kết quả xử lý, người phụ trách, bằng chứng và thời hạn đóng hồ sơ.

Các trường hợp chênh lệch:

| Chênh lệch | Kiểm tra | Hướng xử lý |
|---|---|---|
| Kênh báo timeout, sổ tài khoản đã ghi Nợ | Tra cứu mã lệnh và trạng thái đối tác | Giữ một giao dịch gốc; không gửi lại lệnh |
| Sổ nguồn đã ghi Nợ, ngân hàng nhận chưa xác nhận | Tra soát clearing/đối tác | Giữ trạng thái đang tra soát, theo dõi tiền |
| Ngân hàng nhận đã ghi Có nhưng kênh vẫn pending | Đối chiếu phản hồi và mã tham chiếu | Cập nhật trạng thái hoàn tất sau khi xác minh |
| Kênh báo thất bại nhưng hold chưa giải phóng | Đối chiếu khoản giữ và bút toán giải phóng | Hiển thị đang chờ giải phóng; không tuyên bố tiền đã về khả dụng |
| Có hai bút toán ghi Nợ cùng một lệnh | Đối chiếu mã gốc, mã retry và bút toán | Xác định khoản trừ trùng, lập điều chỉnh/hoàn hợp lệ |
| Có hai mã lệnh khác nhau cùng số tiền | Kiểm tra hai lần xác nhận của khách hàng | Giữ hai giao dịch nếu là hai chỉ thị độc lập |
| Tiền hoàn đã ghi sổ nhưng lịch sử thiếu dòng | Đối chiếu mã giao dịch hoàn và giao dịch gốc | Bổ sung liên kết hiển thị; không ghi nhận hoàn lần hai |

Không đóng hồ sơ chỉ vì đã hết thời gian chờ phản hồi. Hồ sơ chỉ được kết thúc khi có kết quả cuối cùng hoặc quy trình xử lý ngoại lệ được phê duyệt, khách hàng được thông báo và số dư đã khớp.

## 14. Sổ giao dịch và sao kê tài khoản

Lịch sử giao dịch trên kênh có thể hiển thị cả giao dịch chờ, khoản giữ và giao dịch đã ghi sổ. Sao kê/sổ phụ chính thức thường phản ánh các bút toán đã ghi nhận theo kỳ và quy tắc sản phẩm. Hai màn hình phải phân biệt rõ, tránh làm khách hàng hiểu khoản chờ là bút toán đã ghi sổ.

| Nội dung | Lịch sử giao dịch trên kênh | Sao kê/sổ phụ |
|---|---|---|
| Lệnh đã tiếp nhận nhưng chưa ghi sổ | Có thể hiển thị với nhãn chờ/tra soát | Thường không hiển thị như bút toán đã ghi sổ; có thể có mục riêng nếu sản phẩm quy định |
| Khoản giữ chỗ | Hiển thị tác động số dư khả dụng | Không nhất thiết là bút toán ghi Nợ chính thức |
| Giao dịch đã ghi sổ | Hiển thị trạng thái và bút toán | Hiển thị theo kỳ sao kê |
| Giao dịch đảo/hoàn | Hiển thị dòng liên kết với giao dịch gốc | Hiển thị bút toán đảo/hoàn theo ngày giá trị/ghi sổ |
| Trạng thái đang tra soát | Hiển thị trạng thái mới nhất và thời điểm cập nhật | Không thay thế bằng chứng đối soát hoặc bút toán |

Nếu khoản đang tra soát được ghi Nợ chính thức trong kỳ, sao kê cần thể hiện bút toán theo quy tắc kế toán; phần mô tả trạng thái tra soát có thể nằm trong chi tiết giao dịch hoặc kênh tra cứu riêng.

## 15. Bút toán minh họa cho khoản chuyển tiền đang tra soát

Sơ đồ tài khoản cụ thể phụ thuộc ngân hàng và hệ thống thanh toán. Ví dụ dưới đây chỉ minh họa quan hệ giữa số dư khách hàng, tài khoản clearing và khoản hoàn.

### 15.1. Trường hợp mới giữ tiền, chưa ghi Nợ

Nếu ngân hàng chỉ tạo khoản giữ 10 triệu:

- Số dư sổ cái không đổi.
- Số dư khả dụng giảm 10 triệu.
- Lịch sử hiển thị khoản giữ và trạng thái chờ.
- Chưa ghi nhận bút toán chuyển tiền hoàn tất.

Khi lệnh thất bại và khoản giữ được giải phóng, số dư khả dụng tăng lại 10 triệu; không ghi nhận một khoản hoàn tiền mới nếu chưa từng ghi Nợ.

### 15.2. Trường hợp ghi Nợ nguồn và chuyển vào clearing

Minh họa khi ngân hàng đã ghi Nợ 10 triệu và chuyển nghĩa vụ sang tài khoản thanh toán:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng | 10.000.000 | |
| Tài khoản thanh toán/clearing chuyển tiền | | 10.000.000 |

Lịch sử hiển thị “Đã ghi Nợ, đang tra soát kết quả tại ngân hàng nhận”. Không hiển thị là đã ghi Có người nhận nếu chưa có bằng chứng.

### 15.3. Ngân hàng nhận xác nhận đã ghi Có

Khi giao dịch được xác nhận hoàn tất, ngân hàng cập nhật trạng thái thanh toán và đối soát tài khoản clearing theo quy trình. Không tạo thêm bút toán ghi Nợ khách hàng nếu khoản ghi Nợ đã thực hiện ở bước trước.

### 15.4. Giao dịch thất bại và tiền được hoàn

Nếu tiền 10 triệu được trả lại và ngân hàng ghi Có tài khoản khách hàng:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tài khoản thanh toán/clearing nhận hoàn | 10.000.000 | |
| Tiền gửi thanh toán khách hàng | | 10.000.000 |

Lịch sử có dòng hoàn tiền liên kết giao dịch gốc, trạng thái “Đã hoàn tiền” sau khi bút toán hoàn có hiệu lực. Nếu giao dịch chỉ có hold và hold được giải phóng, không dùng bút toán hoàn như trên.

## 16. Bảo mật và quyền xem lịch sử

Lịch sử giao dịch là dữ liệu tài chính cá nhân/doanh nghiệp. Việc hiển thị và tra soát cần tuân thủ quyền truy cập:

- Chủ tài khoản và người được ủy quyền chỉ xem giao dịch trong phạm vi tài khoản/quyền được cấp.
- Nhân viên chỉ xem chi tiết cần thiết theo vai trò và mục đích xử lý.
- Số tài khoản, số thẻ và thông tin người nhận được che theo chính sách.
- Không hiển thị mã OTP, PIN, mật khẩu, dữ liệu xác thực hoặc dữ liệu chống gian lận.
- Việc tải sao kê/chứng từ và chia sẻ mã tham chiếu phải theo quyền và quy định bảo vệ dữ liệu.
- Mọi thao tác tra cứu sâu, sửa trạng thái, giải phóng hold hoặc điều chỉnh bút toán phải có nhật ký người thực hiện.

Thông tin hỗ trợ khách hàng không được tiết lộ dữ liệu của người nhận hoặc bên thứ ba vượt quá phạm vi cần thiết để xác định giao dịch.

## 17. Tải cao, độ trễ và tính đúng của lịch sử

Trong giờ cao điểm, nhiều giao dịch có thể đồng thời ở trạng thái chờ. Lịch sử cần cập nhật kịp thời nhưng không được hiển thị kết quả chưa được xác minh.

Các yêu cầu nghiệp vụ:

- Đo p95/p99 từ khi ngân hàng tiếp nhận lệnh đến khi lịch sử xuất hiện với mã tham chiếu.
- Đo p95/p99 từ khi có phản hồi đối tác đến khi trạng thái mới hiển thị trên các kênh.
- Xác định SLA riêng cho cập nhật trạng thái, tra soát, giải phóng hold và hoàn tiền.
- Hiển thị thời điểm cập nhật gần nhất; nếu dữ liệu cũ hơn ngưỡng công bố, thông báo đang đồng bộ/đang cập nhật.
- Retry cùng mã lệnh chỉ cập nhật một giao dịch và một lần trừ tiền.
- Hai lệnh độc lập có mã riêng phải hiển thị hai dòng và hai lần trừ tiền nếu đều được thực hiện.
- Không để kênh này hiển thị thành công trong khi kênh khác hiển thị thất bại khi chưa có kết quả thống nhất.
- Không giải phóng hoặc trừ tiền hai lần khi nhiều phản hồi đến đồng thời.
- Các khoản chờ, clearing, ghi sổ và hoàn tiền phải đối soát được theo mã tham chiếu.

Độ trễ cập nhật không được biến thành trạng thái thành công giả hoặc thất bại giả. Nếu hệ thống chưa xác định được kết quả, trạng thái đúng là chưa rõ/đang tra soát và số dư phải phản ánh đúng tiền đã ghi sổ hoặc đang giữ.

## 18. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| CH-01 | Khách hàng gửi lệnh và kênh nhận được mã tham chiếu | Giao dịch xuất hiện trong lịch sử với trạng thái đã tiếp nhận/đang xử lý; chưa khẳng định hoàn tất. |
| CH-02 | Kênh timeout sau khi ngân hàng đã nhận lệnh | Lịch sử giữ một giao dịch gốc và mã tham chiếu; không tự tạo giao dịch mới. |
| CH-03 | Không có phản hồi cuối cùng từ hệ thống thanh toán | Hiển thị đang tra soát; không chuyển thành thất bại chỉ vì timeout. |
| CH-04 | Ngân hàng nguồn đã ghi Nợ nhưng chưa xác nhận người nhận | Hiển thị đã ghi Nợ/đang tra soát; số dư sổ cái và khả dụng phản ánh đúng khoản đã ghi Nợ. |
| CH-05 | Ngân hàng chỉ giữ tiền, chưa ghi Nợ | Số dư sổ cái không đổi; số dư khả dụng giảm theo hold; lịch sử ghi rõ khoản đang giữ. |
| CH-06 | Hold được chuyển thành bút toán ghi Nợ | Không trừ số dư khả dụng hai lần; trạng thái tiền và ghi sổ cập nhật đúng. |
| CH-07 | Giao dịch thất bại khi đang giữ tiền | Giải phóng hold; không tạo dòng hoàn tiền như một khoản ghi Có nếu chưa có ghi Nợ. |
| CH-08 | Giao dịch đã ghi Nợ bị trả lại | Hiển thị đang hoàn tiền rồi đã hoàn tiền sau khi bút toán hoàn có hiệu lực; liên kết với giao dịch gốc. |
| CH-09 | Ngân hàng nhận xác nhận đã ghi Có | Chuyển sang đã hoàn tất theo quy tắc; không ghi Nợ khách hàng lần hai. |
| CH-10 | Có lệnh T-100 bị retry nhiều lần cùng mã | Chỉ một dòng giao dịch và tối đa một lần ghi Nợ; các lần retry tham chiếu lệnh gốc. |
| CH-11 | Khách hàng chủ động tạo T-101 cùng số tiền/người nhận với T-100 | Hiển thị hai giao dịch riêng nếu cả hai chỉ thị hợp lệ; không gộp theo số tiền. |
| CH-12 | Cùng mã lệnh nhưng thay đổi số tiền/người nhận | Báo xung đột; không ghi nhận nội dung thay đổi dưới mã gốc. |
| CH-13 | Lịch sử hiển thị số dư khi khoản tiền đang giữ | Phân biệt số dư sổ cái, khoản giữ và số dư khả dụng; không trừ trùng. |
| CH-14 | Giao dịch đang tra soát được xem trên Mobile và Internet Banking | Hai kênh hiển thị cùng mã, trạng thái có cùng ý nghĩa và thời điểm cập nhật phù hợp. |
| CH-15 | Tổng đài tra cứu giao dịch do Mobile Banking tạo | Nhân viên tìm được cùng giao dịch gốc và trạng thái tiền/ghi sổ; không yêu cầu khách hàng gửi lệnh mới. |
| CH-16 | Giao dịch thẻ mới được cấp phép nhưng chưa clearing | Hiển thị khoản giữ/cấp phép; không coi là bút toán ghi Nợ cuối cùng. |
| CH-17 | Giao dịch thẻ được quyết toán khác số tiền cấp phép | Hiển thị số tiền quyết toán và xử lý phần chênh lệch hold theo quy tắc; không tạo hai khoản chi. |
| CH-18 | ATM đã trừ tài khoản nhưng chưa xác định tiền có được nhả | Hiển thị đang tra soát; đối chiếu nhật ký ATM và bút toán trước khi hoàn. |
| CH-19 | QR/hóa đơn đã ghi Nợ nhưng đơn vị nhận chưa xác nhận | Hiển thị trạng thái chưa rõ; không hướng dẫn thanh toán lại cùng hóa đơn khi chưa tra soát. |
| CH-20 | Giao dịch nộp tiền tại quầy mới có biên lai tiếp nhận | Phân biệt đã nhận/kiểm đếm với đã ghi Có tài khoản; trạng thái phản ánh đúng. |
| CH-21 | Giao dịch gốc đã hoàn tất và sau đó phát sinh refund | Giữ giao dịch gốc và tạo dòng hoàn tiền liên kết; không xóa giao dịch mua. |
| CH-22 | Giao dịch bị đảo do reversal | Hiển thị bút toán đảo liên kết; phân biệt với giải phóng hold và refund. |
| CH-23 | Lịch sử có khoản đang tra soát nhưng sao kê được phát hành | Sao kê phản ánh bút toán đã ghi sổ theo kỳ; khoản chờ không bị trình bày nhầm là bút toán chính thức. |
| CH-24 | Trạng thái được cập nhật từ đang tra soát sang hoàn tất | Lưu thời điểm và nguồn xác nhận; cập nhật nhất quán trên các kênh. |
| CH-25 | Trạng thái chuyển từ đang tra soát sang không thành công | Chỉ cập nhật khi có kết quả xác định; hiển thị rõ tiền đã giải phóng/đang hoàn/đã hoàn. |
| CH-26 | Phản hồi đối tác đến muộn sau khi kênh đã timeout | Cập nhật cùng giao dịch gốc; không tạo giao dịch mới hoặc ghi nhận tiền lần hai. |
| CH-27 | Có hai bút toán ghi Nợ cùng một mã lệnh | Phát hiện sai lệch, giữ hồ sơ tra soát và xử lý khoản trừ trùng bằng điều chỉnh có thẩm quyền. |
| CH-28 | Khách hàng xem lịch sử của tài khoản không thuộc quyền | Từ chối truy cập; không lộ thông tin giao dịch hoặc người nhận. |
| CH-29 | Giờ cao điểm có nhiều giao dịch chờ | Đo p95/p99 cập nhật lịch sử và trạng thái; không làm mất giao dịch hoặc tạo bản ghi trùng. |
| CH-30 | Đối soát cuối ngày còn giao dịch chưa rõ kết quả | Mỗi giao dịch có mã tham chiếu, trạng thái tiền, trạng thái ghi sổ, người xử lý, bằng chứng và hạn xử lý; không đóng hồ sơ khi thiếu kết quả. |
| CH-31 | Ứng dụng timeout trước khi ngân hàng xác nhận tiếp nhận | Nếu có lưu dấu vết lần gửi, hiển thị “Chưa xác nhận tiếp nhận” với mã yêu cầu phía kênh; không giả lập mã tham chiếu ngân hàng hoặc khẳng định lệnh đã được tiếp nhận. |

Lịch sử giao dịch khi kết quả đang được tra soát đạt yêu cầu khi khách hàng nhận diện được giao dịch gốc, hiểu tiền đang bị giữ hay đã ghi Nợ, biết ngân hàng đang xác minh điều gì và có mã tham chiếu để theo dõi; trạng thái chỉ thay đổi theo bằng chứng, các kênh nhất quán, retry không tạo khoản trừ thứ hai, hai lệnh độc lập vẫn được ghi nhận riêng, và mọi kết quả đều đối soát được với bút toán cùng dòng tiền thực tế.
