# Kích hoạt thẻ và các dịch vụ được phép giao dịch

Kích hoạt thẻ là việc ngân hàng chuyển thẻ từ trạng thái chưa được phép sử dụng sang trạng thái có thể gửi yêu cầu giao dịch theo các điều kiện đã xác lập. Kích hoạt không đồng nghĩa mọi chức năng của thẻ đều được mở. Một thẻ có thể ở trạng thái hoạt động nhưng vẫn bị tắt giao dịch trực tuyến, rút tiền ATM, thanh toán quốc tế, thanh toán không tiếp xúc hoặc một nhóm giao dịch nhất định.

Quyền giao dịch thực tế được quyết định đồng thời bởi trạng thái thẻ, dịch vụ được bật, hạn mức thẻ, trạng thái tài khoản hoặc hạn mức tín dụng, quyền của chủ thẻ/người sử dụng và các kiểm soát rủi ro đang có hiệu lực. Vì vậy, phân tích nghiệp vụ phải trả lời được **thẻ đã được kích hoạt chưa, dịch vụ nào được phép, giao dịch nào bị giới hạn, tiền hoặc hạn mức thay đổi ra sao và trường hợp nào ngân hàng phải từ chối**.

## 1. Phân biệt kích hoạt thẻ và bật dịch vụ giao dịch

Hai khái niệm này có quan hệ nhưng không giống nhau:

| Nội dung | Kích hoạt thẻ | Bật dịch vụ giao dịch |
|---|---|---|
| Phạm vi | Xác nhận thẻ được phép tham gia quy trình xác thực và cấp phép giao dịch | Cho phép một nhóm giao dịch cụ thể qua một kênh hoặc điều kiện nhất định |
| Ví dụ | Chuyển thẻ mới phát hành từ chưa kích hoạt sang hoạt động | Cho phép mua hàng trực tuyến, rút tiền ATM hoặc thanh toán quốc tế |
| Điều kiện | Thẻ đã phát hành hợp lệ, đúng chủ thẻ, chưa hết hạn, chưa bị khóa/chặn | Thẻ hoạt động, chủ thẻ có quyền bật dịch vụ, dịch vụ hỗ trợ và đáp ứng điều kiện sản phẩm |
| Tác động số dư | Bản thân việc kích hoạt không làm phát sinh ghi Nợ/Ghi Có tiền mua hàng | Bản thân việc bật/tắt dịch vụ không làm phát sinh giao dịch tài chính; giao dịch sau đó mới có thể tạo giữ chỗ hoặc bút toán |
| Hiệu lực | Có thể áp dụng cho toàn bộ thẻ | Có thể bật/tắt riêng từng dịch vụ, quốc gia, kênh hoặc hạn mức |

Ví dụ, khách hàng kích hoạt thẻ ghi nợ tại ứng dụng. Thẻ chuyển sang trạng thái hoạt động, nhưng dịch vụ thanh toán trực tuyến vẫn tắt theo lựa chọn mặc định. Khách hàng có thể dùng thẻ tại POS trong nước nếu dịch vụ POS đang bật, tài khoản đủ số dư và các kiểm soát khác đạt yêu cầu. Giao dịch thương mại điện tử vẫn bị từ chối cho đến khi khách hàng bật dịch vụ trực tuyến theo quy trình xác thực.

Không được coi thao tác kích hoạt là sự đồng ý mở mọi dịch vụ có thể có trên thẻ. Các dịch vụ có rủi ro, phí hoặc phạm vi sử dụng khác nhau phải được thể hiện rõ để khách hàng lựa chọn và kiểm soát.

## 2. Điều kiện trước khi kích hoạt

Ngân hàng chỉ kích hoạt khi xác định được thẻ đã phát hành hợp lệ và người yêu cầu có quyền thực hiện thao tác. Tùy sản phẩm, điều kiện có thể khác nhau nhưng hồ sơ cần chứng minh tối thiểu:

- Thẻ đã được phát hành và cá thể hóa thành công; số thẻ, ngày hiệu lực và trạng thái phát hành khớp hồ sơ.
- Nếu là thẻ vật lý, thẻ đã được giao hoặc bàn giao theo quy trình; nếu kích hoạt tại quầy, có bằng chứng nhận thẻ. Với thẻ ảo, áp dụng bằng chứng cấp phát và xác thực trên kênh số theo sản phẩm.
- Người yêu cầu là chủ thẻ hoặc người được ủy quyền phù hợp với loại thẻ.
- Danh tính được xác thực bằng phương thức ngân hàng chấp nhận.
- Tài khoản liên kết hoặc hạn mức tín dụng còn hiệu lực và đủ điều kiện sử dụng.
- Thẻ chưa hết hạn, chưa bị báo mất, đánh cắp, nghi ngờ lộ thông tin hoặc khóa vĩnh viễn.
- Hồ sơ khách hàng và các kiểm soát bắt buộc của sản phẩm đang đáp ứng.
- Mã PIN hoặc phương thức xác thực giao dịch đã được thiết lập nếu sản phẩm yêu cầu.

Đối với thẻ phụ, thẻ doanh nghiệp hoặc thẻ dành cho người được ủy quyền, cần kiểm tra phạm vi quyền của người sử dụng. Người có quyền kích hoạt thẻ không nhất thiết có quyền thay đổi tài khoản thanh toán, hạn mức tổng hoặc quyền của chủ thẻ chính.

Nếu thẻ đã bị báo mất hoặc thay thế, không được kích hoạt lại thẻ cũ chỉ vì người dùng cung cấp đúng thông tin. Trạng thái chặn do mất thẻ hoặc nghi ngờ gian lận cần được xử lý theo quy trình xác minh riêng.

## 3. Quy trình kích hoạt và bằng chứng cần lưu

Quy trình kích hoạt cần tạo được bằng chứng rằng đúng chủ thể đã yêu cầu kích hoạt đúng thẻ và hiểu các dịch vụ được bật.

1. Tra cứu thẻ theo hồ sơ khách hàng và xác định thẻ đang ở trạng thái được phép kích hoạt.
2. Xác thực người yêu cầu và quyền của họ đối với thẻ.
3. Kiểm tra trạng thái tài khoản liên kết, hạn mức tín dụng và các hạn chế hiện có.
4. Xác nhận thẻ đã được giao/bàn giao theo chính sách.
5. Thiết lập hoặc xác nhận PIN/phương thức xác thực nếu sản phẩm yêu cầu.
6. Hiển thị các dịch vụ hiện đang bật, đang tắt, hạn mức, phí và phạm vi sử dụng.
7. Ghi nhận lựa chọn bật/tắt dịch vụ của khách hàng; yêu cầu xác nhận riêng với lựa chọn có rủi ro hoặc chi phí đáng kể.
8. Chuyển trạng thái thẻ sang hoạt động khi mọi điều kiện bắt buộc đạt.
9. Trả thông báo kết quả, thời điểm có hiệu lực và hướng dẫn sử dụng an toàn.

Hồ sơ kích hoạt nên lưu mã thẻ nội bộ hoặc phần số thẻ được che, mã khách hàng, kênh, người yêu cầu, phương thức xác thực, thời điểm, kết quả kiểm tra, trạng thái trước/sau, dịch vụ được bật và phiên bản điều khoản đã chấp thuận. Không lưu PIN hoặc dữ liệu xác thực bí mật ở dạng có thể đọc lại.

Nếu kích hoạt qua ATM, ứng dụng, tổng đài hoặc quầy, mỗi kênh có thể dùng cách xác thực khác nhau. Kết quả nghiệp vụ cuối cùng phải nhất quán: chỉ đúng thẻ và đúng người có quyền mới được kích hoạt; các dịch vụ được bật phải khớp lựa chọn đã xác nhận.

## 4. Các trạng thái trong vòng đời thẻ

Trạng thái thẻ phản ánh khả năng sử dụng tổng thể. Trạng thái của từng dịch vụ là lớp kiểm soát riêng.

| Trạng thái thẻ | Ý nghĩa | Khả năng giao dịch |
|---|---|---|
| Đang phát hành/cá thể hóa | Hồ sơ phát hành đang được xử lý | Chưa được phép giao dịch |
| Đã phát hành, chưa kích hoạt | Thẻ đã sẵn sàng nhưng chưa được chủ thẻ kích hoạt | Từ chối giao dịch mua hàng/rút tiền |
| Đang chờ xác thực kích hoạt | Đã nhận yêu cầu nhưng chưa hoàn tất xác minh | Chưa cho phép giao dịch |
| Hoạt động | Thẻ được phép gửi yêu cầu cấp phép | Chỉ giao dịch thuộc dịch vụ đang bật và trong hạn mức mới được xét |
| Tạm khóa | Tạm dừng sử dụng theo yêu cầu hoặc kiểm soát của ngân hàng | Từ chối giao dịch mới theo phạm vi khóa |
| Bị chặn vĩnh viễn | Thẻ mất, bị đánh cắp, nghi ngờ lộ dữ liệu hoặc bị ngân hàng chặn | Không cho giao dịch mới; cần phát hành/thay thế nếu khách hàng tiếp tục sử dụng |
| Hết hạn | Qua ngày hiệu lực cuối cùng | Từ chối giao dịch mới, trừ xử lý đặc biệt được quy định |
| Đã thay thế | Có thẻ mới thay cho thẻ cũ | Thẻ cũ không được giao dịch mới; thẻ mới có vòng đời riêng |
| Đã đóng/hủy | Thẻ không còn thuộc danh mục thẻ đang sử dụng | Không cho giao dịch mới |

Một thẻ ở trạng thái hoạt động vẫn có thể bị từ chối vì dịch vụ tương ứng tắt, tài khoản bị phong tỏa, hạn mức không đủ, thẻ bị khóa theo quốc gia hoặc giao dịch bị kiểm soát rủi ro. Ngược lại, bật một dịch vụ không thể làm thẻ đã bị chặn vĩnh viễn trở lại hoạt động.

## 5. Các dịch vụ giao dịch thường gặp

Danh mục dịch vụ và tên gọi có thể khác nhau theo sản phẩm, tổ chức thẻ và ngân hàng phát hành. Ngân hàng cần định nghĩa rõ mỗi dịch vụ bao gồm loại giao dịch nào và điều kiện nào được áp dụng.

| Dịch vụ | Giao dịch điển hình | Điều kiện chính cần kiểm tra |
|---|---|---|
| Thanh toán POS tại cửa hàng | Mua hàng trực tiếp tại điểm chấp nhận thẻ | Thẻ hoạt động, POS được phép, số dư/hạn mức đủ, giao dịch không bị chặn |
| Rút tiền ATM | Rút tiền mặt tại ATM trong nước hoặc quốc tế | Dịch vụ ATM bật, hạn mức tiền mặt, số dư/hạn mức tín dụng, trạng thái ATM |
| Thanh toán trực tuyến | Mua hàng trên website/ứng dụng, giao dịch không hiện diện thẻ | Dịch vụ trực tuyến bật, thông tin xác thực phù hợp, kiểm soát rủi ro và xác thực tăng cường khi cần |
| Thanh toán không tiếp xúc | Chạm thẻ hoặc thiết bị vào POS | Dịch vụ contactless bật, giới hạn từng giao dịch/tổng giao dịch theo quy định |
| Thanh toán quốc tế | Mua hàng hoặc rút tiền ở quốc gia khác | Dịch vụ quốc tế bật, đồng tiền/quốc gia được phép, hạn mức và kiểm soát ngoại hối/rủi ro |
| Giao dịch định kỳ | Khoản thu định kỳ hoặc thanh toán thẻ đã lưu | Dịch vụ recurring/card-on-file được phép, thỏa thuận với đơn vị bán hàng còn hiệu lực |
| Giao dịch qua ví điện tử | Thanh toán bằng token thẻ trong ví | Chủ thẻ đã cấp quyền token, thiết bị/token còn hiệu lực, dịch vụ ví được hỗ trợ |
| Ứng tiền mặt thẻ tín dụng | Rút tiền mặt từ hạn mức tín dụng | Quyền cash advance bật, hạn mức tiền mặt, phí và lãi theo sản phẩm |
| Giao dịch dải từ/offline | Giao dịch không có xác thực trực tuyến đầy đủ trong một số môi trường | Chỉ cho phép khi sản phẩm/ngân hàng hỗ trợ; chịu giới hạn và rủi ro riêng |

Không phải thẻ nào cũng hỗ trợ tất cả dịch vụ. Thẻ ghi nợ, thẻ tín dụng, thẻ trả trước, thẻ ảo và thẻ doanh nghiệp có thể có danh mục quyền khác nhau.

## 6. Cấu hình dịch vụ theo loại thẻ

Loại thẻ quyết định nguồn tiền và giới hạn tài chính, còn cấu hình dịch vụ quyết định giao dịch nào được gửi để xét cấp phép.

| Loại thẻ | Nguồn chi trả | Cách hiểu hạn mức | Điểm cần chú ý khi kích hoạt |
|---|---|---|---|
| Thẻ ghi nợ | Số dư tài khoản tiền gửi liên kết | Phụ thuộc số dư có thể sử dụng, hạn mức giao dịch thẻ và hạn mức kênh | Kiểm tra tài khoản nguồn, giữ chỗ và các hạn chế ghi Nợ |
| Thẻ tín dụng | Hạn mức tín dụng được cấp | Hạn mức khả dụng sau dư nợ, giao dịch chờ, phí và các khoản cam kết theo sản phẩm | Kiểm tra hạn mức được cấp, trạng thái tài khoản thẻ và quyền ứng tiền mặt |
| Thẻ trả trước | Số tiền đã nạp vào thẻ/tài khoản thẻ | Số dư khả dụng của ví/thẻ trả trước sau giữ chỗ | Không mặc định có thấu chi hoặc hạn mức tín dụng |
| Thẻ ảo | Nguồn tiền hoặc hạn mức của sản phẩm liên kết | Theo thẻ gốc hoặc hạn mức riêng được cấp | Kiểm soát số lần dùng, kênh online, thời hạn và merchant nếu sản phẩm hỗ trợ |
| Thẻ phụ | Tài khoản/hạn mức của chủ thẻ chính hoặc hạn mức phụ được phân bổ | Có thể dùng chung hạn mức hoặc có hạn mức phụ riêng | Xác định ai được kích hoạt, ai được đổi quyền và ai chịu trách nhiệm thanh toán |
| Thẻ doanh nghiệp | Tài khoản hoặc hạn mức của doanh nghiệp | Có thể giới hạn theo nhân viên, phòng ban, mục đích và kỳ | Kiểm tra người sử dụng, người duyệt, MCC, hạn mức và quy tắc chi tiêu |

Kích hoạt thẻ tín dụng không phải là giải ngân khoản vay hoặc ghi tăng dư nợ. Hạn mức tín dụng được cấp theo hợp đồng và quyết định phê duyệt trước đó. Dư nợ chỉ tăng khi có giao dịch được ghi nhận theo quy tắc sản phẩm, chẳng hạn mua hàng hoặc ứng tiền mặt.

## 7. Bật/tắt dịch vụ theo kênh, địa lý và loại giao dịch

Khách hàng có thể được phép quản lý một số dịch vụ riêng biệt. Cần quy định thứ tự ưu tiên khi nhiều điều kiện cùng áp dụng.

Các nhóm cấu hình thường gặp:

- Theo kênh: POS, ATM, online, contactless, ví điện tử, giao dịch qua tổng đài hoặc quầy.
- Theo địa lý: trong nước, ngoài nước, một nhóm quốc gia hoặc vùng lãnh thổ.
- Theo loại giao dịch: mua hàng, rút tiền, ứng tiền mặt, giao dịch định kỳ, hoàn tiền.
- Theo đơn vị chấp nhận thẻ: MCC hoặc nhóm merchant được phép/cấm theo sản phẩm.
- Theo thời gian: giới hạn ngày/giờ, ngày bắt đầu và ngày hết hiệu lực của quyền.
- Theo hạn mức: từng giao dịch, tổng ngày, tổng tháng hoặc hạn mức riêng cho từng kênh.
- Theo chủ thể: chủ thẻ chính, thẻ phụ, nhân viên doanh nghiệp hoặc người được ủy quyền.

Ví dụ, khách hàng có thể bật thanh toán trực tuyến trong nước nhưng tắt giao dịch trực tuyến quốc tế. Một giao dịch mua hàng tại website trong nước có thể được xét nếu các điều kiện khác đạt; giao dịch tại merchant nước ngoài bị từ chối theo cấu hình địa lý. Không được suy ra bật online đồng nghĩa bật online quốc tế.

Nếu ngân hàng cho phép đặt thời hạn bật tạm thời, phải lưu thời điểm bắt đầu và tự hết hiệu lực theo lựa chọn. Khi hết hạn, dịch vụ trở về trạng thái theo chính sách đã công bố; không tự gia hạn quyền mà khách hàng chỉ bật trong thời gian ngắn.

Khi xét một yêu cầu cấp phép, mọi điều kiện bắt buộc đều phải đạt. Trạng thái thẻ bị khóa/chặn, tài khoản nguồn bị hạn chế, dịch vụ bị tắt, hạn mức hoặc số dư không đủ, xác thực không hợp lệ hay kiểm soát rủi ro từ chối đều có thể làm giao dịch không được chấp nhận. Việc bật một dịch vụ không ghi đè trạng thái khóa thẻ, hạn chế tài khoản hoặc quyết định kiểm soát có thẩm quyền.

## 8. Hạn mức giao dịch thẻ và số dư khả dụng

Hạn mức thẻ và số dư tài khoản là hai điều kiện khác nhau. Một giao dịch thẻ chỉ được chấp nhận khi vừa đáp ứng quyền dịch vụ, vừa đáp ứng nguồn tiền và hạn mức liên quan.

Đối với thẻ ghi nợ, số dư có thể sử dụng thường được xác định từ số dư ghi sổ trừ các khoản giữ chỗ, phong tỏa và nghĩa vụ đã cam kết theo chính sách tài khoản. Hạn mức thẻ còn có thể giới hạn số tiền mỗi lần hoặc tổng tiền giao dịch trong ngày.

Đối với thẻ tín dụng, hạn mức khả dụng thường được tính từ hạn mức được cấp trừ dư nợ đã ghi nhận, giao dịch đang được cấp phép/giữ chỗ, phí hoặc khoản cam kết khác theo điều khoản sản phẩm. Việc thanh toán dư nợ làm tăng hạn mức khả dụng sau khi khoản thanh toán được ghi nhận theo quy tắc ngân hàng.

Ví dụ bút toán khái quát cho thẻ tín dụng khi giao dịch mua hàng 1.200.000 đồng được clearing:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Phải thu chủ thẻ tín dụng | 1.200.000 | |
| Phải trả tổ chức thẻ/đối tác thanh toán | | 1.200.000 |

Khi khách hàng thanh toán dư nợ từ tài khoản tiền gửi:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng thanh toán | 1.200.000 | |
| Phải thu chủ thẻ tín dụng | | 1.200.000 |

Khoản cấp phép trước clearing chỉ làm giảm hạn mức khả dụng theo quy tắc sản phẩm; không ghi tăng phải thu chủ thẻ lần thứ hai. Khi clearing đến, ngân hàng chuyển giao dịch chờ thành dư nợ đã ghi nhận và giải phóng khoản giữ hạn mức tương ứng. Tài khoản kế toán thực tế tùy sơ đồ của ngân hàng.

Với thẻ trả trước, nếu số dư nạp được theo dõi như một nghĩa vụ của ngân hàng đối với chủ thẻ, bút toán mua hàng khi clearing có thể là:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Nghĩa vụ số dư thẻ trả trước | 1.200.000 | |
| Phải trả tổ chức thẻ/đối tác thanh toán | | 1.200.000 |

Khoản cấp phép trước đó chỉ giảm số dư khả dụng của thẻ trả trước; không làm giảm nghĩa vụ kế toán cho đến khi giao dịch được ghi nhận theo quy tắc sản phẩm.

Ví dụ thẻ ghi nợ:

| Khoản mục | Số tiền |
|---|---:|
| Số dư ghi sổ tài khoản | 20.000.000 đồng |
| Khoản giữ chỗ giao dịch thẻ trước đó | 3.000.000 đồng |
| Phong tỏa khác | 2.000.000 đồng |
| Số dư có thể sử dụng trước giao dịch mới | 15.000.000 đồng |
| Hạn mức mua hàng còn lại trong ngày | 12.000.000 đồng |

Khách hàng mua hàng 10.000.000 đồng. Nếu POS được bật, giao dịch thuộc phạm vi cho phép và các kiểm soát khác đạt, giao dịch có thể được cấp phép vì cả số dư có thể sử dụng và hạn mức ngày đều đủ. Sau khi ngân hàng giữ chỗ 10 triệu, số dư có thể sử dụng còn 5 triệu; số dư ghi sổ chưa giảm cho đến khi giao dịch được hạch toán.

Nếu giao dịch tiếp theo là 6 triệu, dù số dư ghi sổ vẫn 20 triệu, số dư có thể sử dụng chỉ còn 5 triệu nên giao dịch phải bị từ chối hoặc xử lý theo thỏa thuận thấu chi hợp lệ. Không dùng số dư ghi sổ thay cho số dư có thể sử dụng khi cấp phép thẻ.

## 9. Tác động của kích hoạt đến số dư và bút toán

Kích hoạt thẻ hoặc bật dịch vụ thường chỉ thay đổi trạng thái và quyền. Bản thân thao tác đó không làm phát sinh bút toán tiền gửi, dư nợ thẻ hay quyết toán. Nếu sản phẩm thu phí phát hành/kích hoạt hoặc phí dịch vụ, khoản phí phải được thông báo và hạch toán riêng.

| Sự kiện | Tác động trạng thái/quyền | Tác động số dư |
|---|---|---|
| Kích hoạt thẻ ghi nợ | Thẻ chuyển sang hoạt động | Không thay đổi số dư chỉ vì kích hoạt |
| Bật thanh toán online | Cho phép xét giao dịch online | Không thay đổi số dư cho đến khi phát sinh giao dịch |
| Đổi PIN | Thay đổi thông tin xác thực | Không thay đổi số dư |
| Tăng hạn mức giao dịch thẻ | Thay đổi ngưỡng cấp phép nếu được phê duyệt | Không tự tăng số dư tài khoản |
| Tắt ATM | Từ chối giao dịch rút tiền mới | Không giải phóng các giao dịch đã được cấp phép trước đó nếu chưa có reversal/giải phóng giữ chỗ |
| Khóa thẻ | Chặn giao dịch mới theo phạm vi khóa | Không tự đảo các giao dịch đã ghi sổ |
| Giao dịch mua hàng được cấp phép | Tạo giữ chỗ theo loại thẻ và quy tắc | Có thể giảm số dư khả dụng/hạn mức khả dụng, chưa nhất thiết đổi số dư ghi sổ |
| Giao dịch được clearing/hạch toán | Ghi nhận nghĩa vụ thực tế | Thay đổi số dư ghi sổ hoặc dư nợ theo loại thẻ |

Nếu có phí kích hoạt hoặc phí thường niên, ngân hàng cần xác định thời điểm thu, tài khoản chịu phí, điều kiện miễn/giảm và cách hoàn phí khi phát hành/kích hoạt không thành công. Không gộp phí vào số tiền mua hàng mà không thể hiện trên chứng từ.

## 10. Vòng đời giao dịch thẻ: cấp phép, giữ chỗ và hạch toán

Một giao dịch thẻ thường có các bước nghiệp vụ:

1. Đơn vị chấp nhận thẻ gửi yêu cầu cấp phép qua mạng thanh toán.
2. Ngân hàng kiểm tra thẻ còn hiệu lực, trạng thái thẻ và dịch vụ được bật.
3. Ngân hàng kiểm tra tài khoản/hạn mức, số dư khả dụng, hạn mức giao dịch và các kiểm soát rủi ro.
4. Ngân hàng chấp nhận hoặc từ chối; nếu chấp nhận, có thể tạo khoản giữ chỗ.
5. Đơn vị chấp nhận thẻ gửi dữ liệu clearing để quyết toán.
6. Ngân hàng đối chiếu số tiền clearing với số tiền đã cấp phép, xử lý chênh lệch và ghi bút toán.
7. Khoản giữ chỗ được chuyển thành ghi nhận đã hạch toán hoặc được giải phóng theo kết quả.

Đối với thẻ ghi nợ, khoản giữ chỗ thường làm giảm số dư có thể sử dụng nhưng chưa làm giảm số dư ghi sổ. Khi clearing được hạch toán, ngân hàng ghi giảm tiền gửi khách hàng và ghi nhận nghĩa vụ thanh toán với tổ chức thẻ/đối tác theo sơ đồ kế toán.

Ví dụ giao dịch mua hàng thẻ ghi nợ 1.200.000 đồng:

**Khi cấp phép và giữ chỗ:**

- Số dư ghi sổ chưa đổi.
- Số dư có thể sử dụng giảm 1.200.000 đồng.
- Lưu mã tham chiếu cấp phép và thời điểm hết hạn giữ chỗ.

**Khi clearing và hạch toán:**

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 1.200.000 | |
| Phải trả tổ chức thẻ/đối tác thanh toán | | 1.200.000 |

Khoản giữ chỗ được tất toán với bút toán đã ghi nhận để khách hàng không bị giảm khả dụng hai lần. Nếu số tiền clearing khác số tiền cấp phép, ngân hàng áp dụng quy tắc chênh lệch của mạng và sản phẩm, lưu cả hai số tiền và giải thích phần khác biệt.

## 11. Khác biệt giữa thẻ ghi nợ, tín dụng và trả trước khi thanh toán

Nguồn tiền quyết định bút toán và cách tính số dư khả dụng:

| Loại thẻ | Khi cấp phép | Khi clearing/hạch toán |
|---|---|---|
| Ghi nợ | Giữ chỗ trên số dư có thể sử dụng của tài khoản liên kết | Ghi Nợ tiền gửi khách hàng và ghi Có khoản phải trả thanh toán |
| Tín dụng | Giảm hạn mức tín dụng khả dụng bằng khoản cấp phép/giữ chỗ | Ghi tăng dư nợ phải thu chủ thẻ và ghi nhận nghĩa vụ thanh toán với tổ chức thẻ |
| Trả trước | Giảm số dư khả dụng của thẻ trả trước bằng khoản giữ chỗ | Ghi giảm nghĩa vụ số dư trả trước và ghi nhận khoản phải trả thanh toán |

Ví dụ thẻ tín dụng có hạn mức 50 triệu đồng, dư nợ đã ghi nhận 12 triệu, giao dịch đang chờ 3 triệu và không có khoản cam kết khác. Hạn mức khả dụng theo ví dụ là 35 triệu đồng. Khi giao dịch mới 5 triệu được cấp phép, hạn mức khả dụng còn 30 triệu. Kích hoạt thẻ trước đó không làm tăng hạn mức 50 triệu và cũng không làm tăng dư nợ 12 triệu.

Nếu giao dịch tín dụng bị hủy trước clearing, khoản giữ chỗ được giải phóng theo quy tắc. Nếu giao dịch đã hạch toán rồi mới hoàn tiền, ngân hàng ghi nhận giao dịch hoàn riêng để giảm dư nợ; không xóa giao dịch mua ban đầu.

## 12. Quy tắc riêng cho ATM và rút tiền mặt

Rút tiền ATM thường có hạn mức và kiểm soát riêng với mua hàng POS. Một thẻ có thể được phép mua hàng nhưng không được rút tiền mặt.

Trước khi cấp phép rút tiền, kiểm tra:

- Thẻ đang hoạt động và dịch vụ ATM được bật.
- ATM thuộc mạng và phạm vi phục vụ được hỗ trợ.
- Hạn mức mỗi lần, tổng hạn mức ngày và số lần giao dịch.
- Số dư có thể sử dụng của thẻ ghi nợ hoặc hạn mức tiền mặt của thẻ tín dụng.
- Phí rút tiền và phí ATM bên ngoài nếu có.
- Tình trạng tài khoản, thẻ, PIN và các kiểm soát rủi ro.

Với thẻ tín dụng, rút tiền mặt có thể phát sinh phí và lãi theo cách tính riêng, khác giao dịch mua hàng. Ngân hàng phải công bố hạn mức ứng tiền mặt và thời điểm tính lãi. Không lấy toàn bộ hạn mức mua hàng làm hạn mức rút tiền nếu sản phẩm có giới hạn riêng.

Nếu ATM trừ tiền khỏi tài khoản nhưng không nhả tiền, cần tra soát nhật ký ATM, mã giao dịch, xác nhận của đơn vị vận hành và trạng thái reversal. Không yêu cầu khách hàng thực hiện lại giao dịch rút tiền như một lệnh mới khi giao dịch trước chưa rõ kết quả.

## 13. Thanh toán trực tuyến và xác thực giao dịch

Thanh toán trực tuyến là giao dịch không hiện diện thẻ vật lý. Rủi ro gian lận và cách xác thực có thể khác POS. Việc bật dịch vụ online chỉ cho phép giao dịch được xét; giao dịch vẫn có thể cần xác thực tăng cường theo quy định, loại merchant, quốc gia, giá trị hoặc đánh giá rủi ro.

Các điều kiện cần quy định:

- Chủ thẻ đã bật dịch vụ trực tuyến.
- Giao dịch trong nước/quốc tế đúng cấu hình.
- Thông tin thẻ và token hợp lệ; thẻ chưa hết hạn hoặc bị khóa.
- Giao dịch có/không yêu cầu xác thực tăng cường theo chính sách.
- Hạn mức online và hạn mức tổng còn đủ.
- Merchant, MCC, quốc gia và loại tiền được phép.
- Giao dịch định kỳ hoặc card-on-file có căn cứ ủy quyền phù hợp.

Không đồng nhất việc khách hàng nhập OTP với việc giao dịch chắc chắn được chấp nhận. OTP hoặc phương thức xác thực chỉ chứng minh một bước xác thực; ngân hàng vẫn phải kiểm tra trạng thái thẻ, dịch vụ, số dư/hạn mức và các kiểm soát khác.

Nếu khách hàng bật online nhưng tắt giao dịch quốc tế, giao dịch tại merchant nước ngoài phải bị từ chối theo cấu hình. Nếu merchant gửi yêu cầu định kỳ theo thỏa thuận đã có, ngân hàng cần áp dụng đúng quyền recurring/card-on-file; không mặc định mọi lần thu định kỳ được miễn các kiểm soát khác.

## 14. Thanh toán không tiếp xúc và giao dịch offline

Thanh toán không tiếp xúc cho phép chủ thẻ chạm thẻ hoặc thiết bị vào POS. Ngân hàng có thể áp dụng giới hạn theo số tiền từng lần, tổng số tiền hoặc số lần kể từ lần xác thực PIN gần nhất. Quy tắc cụ thể tùy thị trường, tổ chức thẻ và sản phẩm.

Giao dịch offline hoặc giao dịch không gửi yêu cầu cấp phép trực tuyến ngay có thể được xử lý trong một số môi trường. Vì ngân hàng chưa kiểm tra được số dư/hạn mức tại thời điểm giao dịch, rủi ro vượt số dư hoặc vượt hạn mức có thể cao hơn. Nếu sản phẩm hỗ trợ, cần quy định rõ giới hạn, loại merchant, điều kiện chấp nhận và cách xử lý khi clearing đến sau.

Việc bật contactless không có nghĩa cho phép mọi giao dịch không cần xác thực. Khi đạt ngưỡng hoặc quy tắc xác thực, giao dịch có thể yêu cầu PIN hoặc phương thức khác. Tắt contactless phải chặn giao dịch chạm mới nhưng không tự hủy các giao dịch đã được cấp phép.

## 15. Ví điện tử và token thẻ

Thêm thẻ vào ví điện tử là một quy trình cấp quyền cho token trên thiết bị hoặc dịch vụ ví. Kích hoạt thẻ vật lý không đồng nghĩa tự động cấp token cho mọi ví.

Hồ sơ token cần liên kết với thẻ gốc, chủ thẻ, thiết bị/ví, thời điểm cấp, trạng thái xác minh và phạm vi giao dịch được phép. Chủ thẻ có thể được phép khóa token của một thiết bị mà vẫn giữ thẻ vật lý hoạt động, hoặc khóa thẻ gốc khiến các token liên quan phải bị tạm dừng theo chính sách.

Khi thẻ bị thay thế, hết hạn, báo mất hoặc bị chặn, ngân hàng phải xác định token nào tiếp tục, token nào cần cập nhật hoặc chấm dứt. Không để token cũ tiếp tục giao dịch nếu thẻ gốc đã bị chặn vì mất cắp hoặc lộ thông tin.

## 16. Khóa thẻ, tắt dịch vụ và giao dịch đã được cấp phép

Khóa thẻ và tắt một dịch vụ có hiệu lực đối với các yêu cầu mới theo phạm vi áp dụng. Chúng không tự động đảo mọi giao dịch đã được cấp phép trước đó.

| Sự kiện | Giao dịch mới | Giao dịch đã được cấp phép/giữ chỗ |
|---|---|---|
| Tắt online | Từ chối yêu cầu online mới | Giao dịch đã được cấp phép có thể vẫn đi clearing |
| Tắt ATM | Từ chối yêu cầu rút tiền mới | Giao dịch ATM đã cấp phép cần xử lý theo trạng thái và reversal |
| Tạm khóa thẻ | Chặn giao dịch mới theo phạm vi khóa | Không tự động hủy nghĩa vụ đã phát sinh |
| Báo mất và chặn vĩnh viễn | Từ chối giao dịch mới trên thẻ cũ | Vẫn phải xử lý clearing/hoàn trả của giao dịch hợp lệ đã cấp phép |
| Đóng tài khoản liên kết | Thẻ ghi nợ không được ghi Nợ tài khoản đã đóng | Xử lý các khoản giữ chỗ, giao dịch chờ và hoàn tiền theo quy trình tài khoản đóng |

Ví dụ khách hàng mua hàng 2 triệu đồng, giao dịch được cấp phép và giữ chỗ lúc 10:00. Đến 10:05 khách hàng khóa thẻ vì nghi ngờ mất thẻ. Việc khóa ngăn giao dịch mới sau thời điểm có hiệu lực, nhưng không tự xóa khoản giữ chỗ 2 triệu hoặc bảo đảm merchant không gửi clearing cho giao dịch đã được cấp phép. Ngân hàng phải theo dõi giao dịch gốc đến khi clearing, reversal hoặc hết hiệu lực giữ chỗ theo quy tắc.

## 17. Thẻ hết hạn, thay thế và tái kích hoạt

Thẻ mới thay thế có số thẻ, ngày hiệu lực hoặc mã xác thực khác theo quy trình phát hành. Ngân hàng cần xác định dịch vụ nào được chuyển sang thẻ mới, dịch vụ nào cần khách hàng xác nhận lại và trạng thái thẻ cũ sau khi thẻ mới được kích hoạt.

Các trường hợp:

- **Gia hạn trước khi hết hạn:** thẻ mới có thể được gửi trước; ngày bắt đầu hiệu lực và thời điểm thẻ cũ ngừng hoạt động phải rõ.
- **Thay thẻ hỏng:** thẻ cũ được vô hiệu hóa theo quy trình; giao dịch đang chờ và hoàn tiền phải tiếp tục truy vết.
- **Thay thẻ mất/đánh cắp:** thẻ cũ bị chặn vĩnh viễn; không được tái kích hoạt nếu đã xác nhận mất hoặc có nguy cơ lộ dữ liệu.
- **Thay đổi sản phẩm:** dịch vụ, hạn mức và tài khoản liên kết có thể khác; không tự sao chép mọi quyền từ thẻ cũ.
- **Thẻ mới chưa kích hoạt:** việc phát hành thẻ mới không làm thẻ tự hoạt động nếu sản phẩm yêu cầu chủ thẻ kích hoạt.

Khi thẻ cũ bị thay thế, các khoản giao dịch đã cấp phép, giao dịch định kỳ, token ví điện tử và khoản hoàn cần được xử lý theo quy tắc chuyển tiếp. Nếu đơn vị bán hàng vẫn dùng thông tin thẻ cũ, kết quả có thể phụ thuộc dịch vụ cập nhật thông tin thẻ và chính sách của ngân hàng; không cam kết mọi khoản thu định kỳ tự chuyển sang thẻ mới.

## 18. Giao dịch bị từ chối và lý do cần thể hiện

Khi giao dịch không được phép, lý do từ chối phải chỉ ra điều kiện nghiệp vụ không đạt. Không nên chỉ trả một thông báo chung khiến khách hàng không biết cần bật dịch vụ, kiểm tra số dư hay liên hệ ngân hàng.

| Nhóm nguyên nhân | Ví dụ | Cách xử lý/giải thích |
|---|---|---|
| Trạng thái thẻ | Chưa kích hoạt, hết hạn, tạm khóa, bị chặn | Hướng dẫn kích hoạt hoặc liên hệ xác minh; không cho giao dịch vượt trạng thái |
| Dịch vụ tắt | Online, ATM, contactless hoặc quốc tế chưa bật | Hiển thị đúng dịch vụ bị tắt và cách bật nếu khách hàng có quyền |
| Tài khoản nguồn | Đóng, phong tỏa hoặc không được phép ghi Nợ | Nêu hạn chế tài khoản theo mức thông tin được phép; không gợi ý dùng kênh khác để né hạn chế |
| Không đủ số dư/hạn mức | Số dư khả dụng hoặc hạn mức tín dụng không đủ | Phân biệt số dư ghi sổ và số dư có thể sử dụng/hạn mức khả dụng |
| Vượt giới hạn | Vượt hạn mức từng lần, ngày hoặc kênh | Nêu loại giới hạn; không tự tăng hạn mức |
| Xác thực | PIN/OTP hoặc xác thực tăng cường không hợp lệ | Hướng dẫn xác thực lại theo quy trình an toàn |
| Phạm vi merchant/quốc gia | MCC, quốc gia hoặc đồng tiền bị chặn | Giải thích giao dịch ngoài phạm vi cho phép |
| Rủi ro/tuân thủ | Giao dịch cần rà soát hoặc bị từ chối theo kiểm soát | Chuyển đến kênh hỗ trợ phù hợp; không tiết lộ quy tắc phát hiện gian lận nhạy cảm |
| Trạng thái mạng/đơn vị chấp nhận | POS/ATM/mạng không phản hồi | Kiểm tra trạng thái giao dịch trước khi thử lại; tránh tạo giao dịch trùng |

Lý do hiển thị cho khách hàng có thể được rút gọn để bảo vệ kiểm soát rủi ro, nhưng hệ thống vận hành phải lưu mã nguyên nhân và dữ liệu đủ để tra soát.

## 19. Gửi lại yêu cầu kích hoạt và phân biệt giao dịch thẻ độc lập

Khách hàng có thể bấm kích hoạt nhiều lần do ứng dụng không nhận được phản hồi. Cùng một yêu cầu kích hoạt cho cùng thẻ phải trả trạng thái hiện tại, không tạo nhiều hồ sơ kích hoạt hoặc bật dịch vụ khác ngoài lựa chọn ban đầu.

Tuy nhiên, hai giao dịch mua hàng hợp lệ có thể có cùng merchant và cùng số tiền. Không được tự coi hai giao dịch đó là một giao dịch trùng chỉ vì dữ liệu giống nhau.

| Trường hợp | Dấu hiệu | Xử lý |
|---|---|---|
| Gửi lại yêu cầu kích hoạt | Cùng thẻ, cùng yêu cầu và cùng nội dung dịch vụ | Trả trạng thái kích hoạt gốc; không tạo thêm thay đổi quyền hoặc phí |
| Cùng yêu cầu bật dịch vụ gửi lại | Cùng thẻ, cùng dịch vụ và cùng yêu cầu chưa đổi | Trả trạng thái cấu hình hiện tại; không tạo bản ghi thay đổi lặp |
| Hai giao dịch mua hàng riêng | Hai mã tham chiếu cấp phép/merchant transaction riêng và có hai chỉ thị mua hàng | Xét độc lập; có thể giữ chỗ và hạch toán hai lần nếu hợp lệ |
| Merchant gửi lại cùng yêu cầu cấp phép | Cùng định danh giao dịch theo quy tắc mạng | Tra cứu và trả kết quả gốc; không giữ chỗ hoặc ghi nhận lần hai |
| Cùng merchant và số tiền nhưng khác mã giao dịch | Có thể là hai lần mua hợp lệ | Không chặn chỉ dựa trên merchant và số tiền; áp dụng kiểm soát chống trùng theo định danh giao dịch |

Ví dụ khách hàng mua hai món hàng riêng tại cùng cửa hàng, mỗi món 500.000 đồng. Nếu có hai giao dịch được xác nhận riêng và mã tham chiếu riêng, ngân hàng phải xét cả hai. Nếu POS gửi lại cùng yêu cầu do timeout, ngân hàng phải nhận diện cùng giao dịch theo dữ liệu định danh mạng và không tạo thêm một khoản giữ chỗ.

## 20. Hạn mức, quyền và thẻ phụ/thẻ doanh nghiệp

Với thẻ phụ hoặc thẻ doanh nghiệp, quyền sử dụng có thể được giới hạn theo người, phòng ban, loại chi phí, merchant hoặc thời gian. Kích hoạt thẻ không được làm rộng quyền vượt quyết định cấp thẻ.

Hồ sơ quyền nên xác định:

- Chủ thể sở hữu tài khoản/hạn mức tổng.
- Người được cấp thẻ và người được quyền kích hoạt.
- Người có quyền thay đổi hạn mức hoặc dịch vụ.
- Hạn mức riêng của từng thẻ và hạn mức dùng chung.
- Nhóm MCC/merchant được phép và bị cấm.
- Quốc gia, kênh và loại giao dịch được phép.
- Thời hạn ủy quyền và ngày hết hiệu lực.
- Quy tắc phê duyệt khi vượt hạn mức hoặc thay đổi quyền.

Ví dụ doanh nghiệp cấp hạn mức mua hàng 20 triệu đồng cho nhân viên và giới hạn rút tiền mặt bằng 0. Khi kích hoạt, thẻ có thể được phép mua hàng trong nhóm MCC được phê duyệt nhưng mọi yêu cầu ATM phải bị từ chối. Nhân viên không thể tự bật rút tiền mặt nếu quyền thay đổi thuộc quản trị viên doanh nghiệp hoặc người duyệt của ngân hàng.

Nếu hạn mức dùng chung giữa nhiều thẻ, mỗi giao dịch được cấp phép phải cập nhật phần hạn mức còn lại dùng chung. Hai thẻ không được cùng sử dụng toàn bộ hạn mức ban đầu trong hai yêu cầu đồng thời.

## 21. Tải cao, độ trễ và tính đúng số dư/hạn mức

Khi nhiều giao dịch thẻ phát sinh đồng thời, ngân hàng phải kiểm tra trạng thái thẻ, dịch vụ, số dư/hạn mức và các khoản giữ chỗ trên cùng một trạng thái nghiệp vụ nhất quán. Việc cập nhật quyền nhanh không được làm một giao dịch vượt qua trạng thái khóa hoặc dùng hạn mức đã bị tiêu thụ.

Các yêu cầu nghiệp vụ:

- Đo p95/p99 từ lúc nhận yêu cầu cấp phép đến khi trả kết quả, theo POS, ATM, online, contactless, quốc gia và loại thẻ.
- Trạng thái thẻ và dịch vụ phải được áp dụng theo thời điểm hiệu lực; yêu cầu đến sau khi khóa có hiệu lực phải bị chặn.
- Hai giao dịch độc lập cạnh tranh số dư/hạn mức phải được xét trên phần còn lại sau giữ chỗ hoặc ghi Nợ đã chấp nhận.
- Một yêu cầu cấp phép bị gửi lại phải trả kết quả gốc theo định danh giao dịch; không tạo giữ chỗ hoặc bút toán lần hai.
- Giữ chỗ phải có thời hạn, mã tham chiếu và quy tắc giải phóng; clearing/reversal phải đối chiếu đúng khoản giữ.
- Giao dịch offline hoặc clearing đến muộn phải được đối chiếu riêng; không giả định số dư tại thời điểm clearing vẫn như thời điểm cấp phép.
- Khi mạng chậm hoặc timeout, không yêu cầu khách hàng thử lại như giao dịch mới trước khi tra cứu trạng thái.
- Các thay đổi bật/tắt dịch vụ, hạn mức và khóa thẻ phải có người yêu cầu, thời điểm, trạng thái trước/sau và bằng chứng xác thực.

Ngân hàng cần theo dõi chênh lệch giữa tổng giữ chỗ, clearing, reversal, refund và số dư sổ cái. Giao dịch đã cấp phép nhưng chưa clearing phải có danh sách theo dõi theo mã tham chiếu, ngày cấp phép, ngày hết hạn giữ chỗ và trạng thái đối tác.

## 22. Đối soát và hồ sơ vận hành

Đối soát thẻ cần liên kết cấu hình thẻ với giao dịch thực tế, để xác định một giao dịch bị từ chối do quyền, số dư, hạn mức hay lỗi xử lý.

Các nội dung tối thiểu:

1. Danh sách thẻ được phát hành, kích hoạt, tạm khóa, chặn, hết hạn và thay thế.
2. Hồ sơ người yêu cầu kích hoạt, phương thức xác thực và kết quả kiểm tra quyền.
3. Danh mục dịch vụ được bật/tắt theo thẻ, kênh, địa lý và loại giao dịch.
4. Hạn mức từng lần/ngày/tháng, hạn mức dùng chung và lịch sử thay đổi.
5. Danh sách yêu cầu cấp phép, kết quả chấp nhận/từ chối và mã nguyên nhân.
6. Các khoản giữ chỗ, thời điểm hết hạn, reversal và giải phóng giữ chỗ.
7. Clearing, quyết toán, ghi Nợ/Ghi Có, phí và giao dịch hoàn.
8. Token ví điện tử và trạng thái thiết bị liên quan nếu dịch vụ được hỗ trợ.
9. Giao dịch offline, giao dịch đến muộn và giao dịch chưa rõ kết quả.
10. Các ngoại lệ số dư/hạn mức, người phụ trách và thời hạn xử lý.

Khi số dư ứng dụng khác sao kê thẻ, cần xác định đang so sánh số dư ghi sổ, số dư có thể sử dụng, hạn mức tín dụng khả dụng hay tổng giao dịch đang chờ. Sau khi thống nhất loại số dư và thời điểm, các khoản giữ chỗ, clearing, phí, reversal và refund phải giải thích được toàn bộ chênh lệch.

## 23. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| CARD-01 | Thẻ mới phát hành, đã bàn giao và chủ thẻ xác thực hợp lệ | Kích hoạt thành công; lưu người yêu cầu, thời điểm, kênh và trạng thái trước/sau. |
| CARD-02 | Người không có quyền yêu cầu kích hoạt | Từ chối; không thay đổi trạng thái thẻ hoặc dịch vụ. |
| CARD-03 | Thẻ chưa được bàn giao theo điều kiện sản phẩm | Không kích hoạt nếu quy trình yêu cầu xác nhận nhận thẻ; ghi lý do. |
| CARD-04 | Thẻ đã hết hạn, bị báo mất hoặc bị chặn vĩnh viễn | Không cho kích hoạt lại; hướng dẫn quy trình thay thế/xác minh phù hợp. |
| CARD-05 | Khách hàng kích hoạt thẻ nhưng không bật online | Thẻ ở trạng thái hoạt động; giao dịch online vẫn bị từ chối. |
| CARD-06 | Khách hàng bật online trong nước nhưng tắt online quốc tế | Giao dịch online trong phạm vi trong nước được xét; giao dịch quốc tế bị từ chối theo cấu hình. |
| CARD-07 | Khách hàng tắt ATM nhưng bật POS | Rút tiền ATM bị từ chối; mua hàng POS vẫn được xét nếu các điều kiện khác đạt. |
| CARD-08 | Khách hàng tắt contactless | Giao dịch chạm mới bị từ chối; giao dịch POS chip/PIN vẫn được xét nếu được bật. |
| CARD-09 | Khách hàng bật thanh toán quốc tế nhưng hạn mức quốc tế bằng 0 | Giao dịch vẫn bị từ chối do hạn mức; bật dịch vụ không tự tăng hạn mức. |
| CARD-10 | Thẻ ghi nợ hoạt động nhưng tài khoản nguồn bị phong tỏa ghi Nợ | Giao dịch cần ghi Nợ bị từ chối; trạng thái hoạt động của thẻ không vượt hạn chế tài khoản. |
| CARD-11 | Số dư ghi sổ đủ nhưng số dư có thể sử dụng thiếu do giữ chỗ | Từ chối giao dịch mới vượt số dư có thể sử dụng; giải thích đúng loại số dư. |
| CARD-12 | Thẻ tín dụng được kích hoạt | Không tạo dư nợ hoặc tăng hạn mức chỉ vì kích hoạt; hạn mức theo quyết định cấp tín dụng. |
| CARD-13 | Giao dịch POS thẻ ghi nợ được cấp phép | Tạo giữ chỗ đúng số tiền; số dư ghi sổ chưa giảm cho đến khi clearing/hạch toán. |
| CARD-14 | Giao dịch POS được clearing | Ghi Nợ tài khoản khách hàng đúng một lần; giải phóng/tất toán giữ chỗ tương ứng. |
| CARD-15 | Giao dịch clearing có số tiền khác số tiền cấp phép | Lưu cả hai số tiền, áp dụng quy tắc mạng/sản phẩm và giải thích chênh lệch; không ghi Nợ hai lần. |
| CARD-16 | ATM ghi nhận đã trừ tiền nhưng không nhả tiền | Mở tra soát theo mã giao dịch và nhật ký ATM; không yêu cầu khách hàng thực hiện lại như lệnh mới trước khi xác định kết quả. |
| CARD-17 | Giao dịch online yêu cầu xác thực tăng cường nhưng khách hàng không hoàn tất | Từ chối/để hết hạn theo quy tắc; không ghi Nợ hoặc giữ chỗ sai trạng thái. |
| CARD-18 | Khách hàng bật recurring/card-on-file | Lưu phạm vi ủy quyền và áp dụng quyền theo loại giao dịch; không tự mở mọi giao dịch online khác. |
| CARD-19 | Thẻ được thêm vào ví điện tử | Tạo/liên kết token theo xác thực và đồng ý riêng; không coi kích hoạt thẻ vật lý là cấp token tự động. |
| CARD-20 | Thẻ gốc bị chặn do mất hoặc nghi ngờ lộ thông tin | Chặn giao dịch mới và xử lý token liên quan theo chính sách; không để token cũ tiếp tục sử dụng trái phép. |
| CARD-21 | Thẻ bị khóa sau khi một giao dịch đã được cấp phép | Chặn giao dịch mới; giữ và xử lý giao dịch cũ theo clearing/reversal, không tự xóa giữ chỗ. |
| CARD-22 | Thẻ mới thay thế thẻ cũ | Thẻ cũ bị vô hiệu theo chính sách; thẻ mới có trạng thái và cấu hình dịch vụ riêng, không sao chép quyền ngoài phạm vi được duyệt. |
| CARD-23 | Chủ thẻ gửi lại yêu cầu kích hoạt do timeout | Trả trạng thái kích hoạt gốc; không tạo hồ sơ kích hoạt, phí hoặc thay đổi dịch vụ lần hai. |
| CARD-24 | Merchant gửi lại cùng yêu cầu cấp phép | Trả kết quả giao dịch gốc theo định danh mạng; không tạo khoản giữ chỗ hoặc ghi Nợ trùng. |
| CARD-25 | Hai giao dịch mua hàng riêng cùng merchant và số tiền | Xét theo mã tham chiếu giao dịch riêng; không tự gộp hoặc chặn chỉ vì số tiền/merchant giống nhau. |
| CARD-26 | Hai thẻ phụ dùng chung hạn mức và gửi giao dịch đồng thời | Cập nhật hạn mức dùng chung theo giao dịch được chấp nhận; không cho cả hai dùng vượt phần hạn mức còn lại. |
| CARD-27 | Thay đổi hạn mức hoặc dịch vụ trong lúc giao dịch đang chờ | Áp dụng thời điểm hiệu lực rõ ràng; không tự hủy giao dịch đã cấp phép nếu chưa có reversal hoặc quy tắc cho phép. |
| CARD-28 | Giao dịch offline được clearing sau khi thẻ đã khóa | Đối chiếu điều kiện offline và thời điểm giao dịch; xử lý nghĩa vụ đã phát sinh theo quy tắc, không coi khóa sau đó là bằng chứng giao dịch không tồn tại. |
| CARD-29 | Đối soát có khoản giữ chỗ quá hạn chưa được giải phóng | Lập ngoại lệ theo mã cấp phép, số tiền, thời hạn, trạng thái clearing/reversal và người phụ trách. |
| CARD-30 | Đối soát phát hiện số dư/hạn mức khả dụng không khớp giao dịch chờ | Tái lập từ số dư đầu, giữ chỗ, clearing, reversal, refund và phí; điều chỉnh bằng bút toán có tham chiếu và phê duyệt. |

Kích hoạt thẻ và dịch vụ được phép giao dịch đạt yêu cầu khi trạng thái thẻ được xác lập đúng chủ thể, mỗi dịch vụ có quyền và hạn mức riêng, tài khoản/hạn mức nguồn vẫn là điều kiện bắt buộc, kích hoạt không tự tạo bút toán tiền, giao dịch chỉ làm thay đổi số dư theo đúng vòng đời cấp phép và clearing, và mọi giao dịch chưa rõ kết quả được tra soát theo mã tham chiếu đến khi có kết luận.
