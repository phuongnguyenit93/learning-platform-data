# Thứ tự phân bổ tiền vào phí, lãi và gốc theo thỏa thuận

Khi ngân hàng nhận được một khoản tiền trả nợ, số tiền đó phải được phân bổ vào đúng nghĩa vụ của khách hàng: phí, lãi, gốc và các khoản khác được phép thu. Thứ tự phân bổ quyết định phần nghĩa vụ nào được tất toán trước, phần nào còn thiếu, dư nợ gốc còn lại và cơ sở tính lãi cho các ngày tiếp theo. Vì vậy, ghi nhận tiền vào tài khoản thu nợ chưa đồng nghĩa với việc đã giảm gốc khoản vay.

Thứ tự phân bổ phải căn cứ hợp đồng tín dụng, khế ước nhận nợ, thỏa thuận thu nợ, quy định áp dụng và chính sách sản phẩm có hiệu lực. Không có một thứ tự cố định dùng cho mọi ngân hàng và mọi khoản vay. Ví dụ minh họa trong bài chỉ thể hiện cách vận hành của một waterfall giả định; khi triển khai phải thay bằng đúng thứ tự đã được thỏa thuận và được phép áp dụng.

## 1. Phân biệt nhận tiền, ghi có, phân bổ và giảm dư nợ

Một khoản thanh toán có thể đi qua nhiều trạng thái. Hệ thống cần tách thời điểm tiền được tiếp nhận khỏi thời điểm khoản vay được cập nhật.

| Trạng thái/sự kiện | Ý nghĩa | Tác động đến nghĩa vụ khoản vay |
|---|---|---|
| Khách hàng lập lệnh thanh toán | Khách hàng yêu cầu chuyển/trích một khoản tiền để trả nợ. | Chưa giảm phí, lãi hoặc gốc. |
| Ngân hàng tiếp nhận yêu cầu | Kênh thu nợ ghi nhận yêu cầu và cấp mã giao dịch. | Có thể tạo trạng thái chờ; chưa chắc tiền đã được nhận. |
| Tài khoản nguồn bị ghi nợ | Tiền bị trừ khỏi tài khoản nguồn theo trạng thái của kênh. | Cần xác định tiền đã đến ngân hàng thu nợ hay còn ở clearing/trung gian. |
| Tiền được nhận/ghi có hợp lệ | Ngân hàng có bằng chứng nhận tiền theo quy tắc thanh toán và ngày giá trị. | Có thể đưa vào hàng đợi phân bổ hoặc tài khoản chờ. |
| Phân bổ tiền | Số tiền được gán vào từng cấu phần nghĩa vụ theo thứ tự áp dụng. | Giảm đúng khoản phí/lãi/gốc được phân bổ. |
| Hạch toán khoản thu | Bút toán tiền và khoản phải thu/dư nợ được ghi nhận. | Số dư khoản vay và sổ cái thay đổi theo các cấu phần. |
| Đối soát hoàn tất | Tiền, bút toán, khoản vay và thông tin thanh toán khớp nhau. | Trạng thái thanh toán được xác nhận cuối cùng. |

Nếu khách hàng chuyển 5 triệu đồng nhưng giao dịch đang chờ ngân hàng nhận, không được mặc nhiên giảm gốc ngay. Nếu tiền đã nhận nhưng chưa phân bổ được do thiếu mã khoản vay, cần theo dõi khoản tiền chờ và tra soát; không để khoản tiền biến mất khỏi đối chiếu hoặc tính khách hàng chưa thanh toán mà không xem xét ngày giá trị được áp dụng.

## 2. Các cấu phần nghĩa vụ có thể nhận phân bổ

| Cấu phần | Bản chất | Điều cần xác định |
|---|---|---|
| Phí đến hạn | Phí quản lý, phí dịch vụ, phí cam kết hoặc phí khác được phép thu. | Loại phí, kỳ phát sinh, biểu phí/hợp đồng, ngày đến hạn và quyền dùng tiền thu nợ. |
| Chi phí hợp lệ | Chi phí thông báo, bảo quản, xử lý tài sản hoặc thu hồi nếu hợp đồng/quy định cho phép. | Chứng từ, người nhận, giới hạn và thứ tự ưu tiên. |
| Tiền phạt/vi phạm | Khoản thu do sự kiện vi phạm theo căn cứ hợp lệ. | Sự kiện, điều khoản và cách tính riêng; không gộp thành lãi. |
| Lãi chậm trả trên lãi | Khoản lãi đến hạn nhưng chưa trả, nếu được phép tính. | Số lãi gốc chưa trả, ngày bắt đầu và mức áp dụng. |
| Lãi trên gốc quá hạn | Lãi phát sinh trên phần gốc đã chuyển quá hạn. | Gốc quá hạn, lãi suất, ngày và cơ sở tính. |
| Lãi trong hạn | Lãi phát sinh trên dư nợ còn trong hạn. | Dư nợ chịu lãi, lãi suất, kỳ tính và ngày giá trị. |
| Gốc quá hạn | Phần gốc đến hạn nhưng chưa trả. | Kỳ gốc, ngày chuyển quá hạn và số còn thiếu. |
| Gốc đến hạn trong kỳ | Phần gốc phải trả theo lịch hiện hành. | Kỳ trả nợ và số tiền đến hạn. |
| Gốc trả trước hạn | Phần gốc khách hàng chủ động trả trước ngày đến hạn. | Yêu cầu trả trước, phí nếu có, cách tính lại lịch và phạm vi giảm gốc. |
| Nghĩa vụ khác | Khoản phải thu khác được xác định trong hợp đồng. | Phạm vi, căn cứ và có được phép phân bổ từ khoản thanh toán này không. |

Không phải cấu phần nào cũng tồn tại trong mọi khoản vay. Hệ thống phải chỉ phân bổ vào khoản thực sự phát sinh, đến hạn hoặc đủ điều kiện thu; không tạo phí/lãi giả để làm đầy waterfall.

## 3. Thứ tự phân bổ là quy tắc hợp đồng, không phải một công thức chung

Thứ tự có thể khác theo sản phẩm, loại khách hàng, khoản vay, đồng tiền và thỏa thuận cụ thể. Một ví dụ minh họa có thể là:

1. Chi phí hợp lệ đến hạn được ưu tiên theo thỏa thuận.
2. Phí đến hạn.
3. Tiền phạt/vi phạm được phép thu.
4. Lãi chậm trả trên lãi.
5. Lãi trên gốc quá hạn.
6. Lãi trong hạn.
7. Gốc quá hạn.
8. Gốc đến hạn trong kỳ.
9. Gốc trả trước hạn hoặc khoản khác theo chỉ định hợp lệ.

Đây chỉ là thứ tự giả định để minh họa. Một hợp đồng khác có thể ưu tiên gốc quá hạn trước một số khoản phí; có thể không cho thu một loại phí từ khoản thanh toán tự động; hoặc cho phép khách hàng chỉ định khoản vay/kỳ được thanh toán. Hệ thống phải cấu hình và lưu phiên bản thứ tự áp dụng, không hard-code ví dụ này làm quy tắc mặc định.

### Thông tin cần xác định cho từng thứ tự

| Câu hỏi | Quy tắc cần có |
|---|---|
| Khoản nào được ưu tiên trước? | Thứ tự giữa phí, chi phí, lãi, gốc và các cấu phần khác. |
| Phạm vi ưu tiên là gì? | Theo từng hợp đồng, từng khoản vay, từng kỳ hay toàn bộ quan hệ tín dụng. |
| Khách hàng có quyền chỉ định không? | Có chấp nhận chỉ định trả gốc, trả lãi, trả kỳ cụ thể hoặc trả trước hạn không? |
| Khi tiền không đủ thì xử lý thế nào? | Phân bổ lần lượt theo thứ tự hay chia theo tỷ lệ trong cùng một nhóm. |
| Khi có nhiều kỳ quá hạn thì chọn kỳ nào? | Kỳ cũ nhất, kỳ được chỉ định hay thứ tự khác trong hợp đồng. |
| Khoản không được phép thu thì sao? | Bỏ qua cấu phần không đủ điều kiện và chuyển sang cấu phần tiếp theo theo quy tắc. |
| Phần tiền còn thừa xử lý ra sao? | Trả gốc trước hạn, giữ tiền chờ, hoàn trả hoặc ghi có tài khoản theo thỏa thuận. |

## 4. Xác định nghĩa vụ tại thời điểm phân bổ

Trước khi phân bổ, ngân hàng cần lập danh sách các khoản phải thu còn mở tại thời điểm hiệu lực của khoản thanh toán. Danh sách này phải dựa trên lịch trả nợ và các giao dịch đã được ghi nhận trước đó.

Các dữ liệu chính:

- Khách hàng, CIF, hợp đồng, khế ước nhận nợ và khoản vay.
- Đồng tiền của khoản vay và đồng tiền khoản thanh toán.
- Kỳ đến hạn, ngày đến hạn và trạng thái trong hạn/quá hạn.
- Phí/chi phí đến hạn và căn cứ thu.
- Lãi trong hạn, lãi trên gốc quá hạn, lãi chậm trả trên lãi.
- Gốc quá hạn, gốc đến hạn và gốc chưa đến hạn.
- Khoản trả trước hạn đã được yêu cầu/phê duyệt.
- Các khoản đã được thanh toán, giữ hoặc đang chờ tra soát.
- Ngày nhận tiền, ngày hạch toán và ngày giá trị dùng cho phân bổ.
- Phiên bản hợp đồng/chính sách quy định thứ tự phân bổ.

Không phân bổ dựa trên số phải thu của ngày trước nếu trong ngày đã có khoản trả, đảo giao dịch, điều chỉnh lãi hoặc thay đổi lịch có hiệu lực. Ngược lại, không dùng một lịch mới chưa có hiệu lực để phân bổ khoản tiền có ngày giá trị thuộc giai đoạn lịch cũ nếu hợp đồng quy định khác.

## 5. Waterfall khi khoản thanh toán không đủ

Khi số tiền nhận nhỏ hơn tổng nghĩa vụ đủ điều kiện thu, hệ thống phân bổ tuần tự theo thứ tự đã thỏa thuận cho đến khi hết tiền hoặc hết nghĩa vụ.

Ví dụ giả định: khách hàng có nghĩa vụ đến hạn gồm phí 100.000 VND, lãi 900.000 VND và gốc 5.000.000 VND. Thứ tự của hợp đồng giả định là phí → lãi → gốc. Khách hàng trả 3.000.000 VND.

| Thứ tự | Cấu phần | Nghĩa vụ trước thu | Phân bổ | Còn thiếu |
|---:|---|---:|---:|---:|
| 1 | Phí | 100.000 | 100.000 | 0 |
| 2 | Lãi | 900.000 | 900.000 | 0 |
| 3 | Gốc | 5.000.000 | 2.000.000 | 3.000.000 |
|  | **Tổng** | **6.000.000** | **3.000.000** | **3.000.000** |

Trong ví dụ, gốc giảm 2 triệu đồng; gốc còn thiếu 3 triệu đồng. Không được giảm gốc 3 triệu chỉ vì khách hàng đã trả tổng cộng 3 triệu. Cũng không được đánh dấu kỳ đã tất toán khi còn thiếu gốc.

Nếu hợp đồng ưu tiên gốc trước lãi/phí, kết quả sẽ khác. Cần tính theo đúng thứ tự được lưu cho khoản vay, đồng thời giải thích được số tiền được phân bổ vào từng cấu phần.

## 6. Phân bổ theo tỷ lệ trong cùng một nhóm

Một số thỏa thuận có thể quy định chia tiền theo tỷ lệ cho các nghĩa vụ cùng cấp ưu tiên, thay vì trả hết từng khoản theo thứ tự. Khi đó phải xác định rõ nhóm được chia, tỷ lệ và cách xử lý phần lẻ do làm tròn.

Ví dụ giả định, sau khi thanh toán các khoản ưu tiên, khách hàng còn 6 triệu đồng phải trả cho hai khoản gốc quá hạn A và B; hợp đồng quy định chia theo tỷ lệ dư nợ gốc quá hạn. A còn 4 triệu, B còn 2 triệu; tỷ lệ là 2:1. Nếu có 3 triệu đồng được phân bổ vào nhóm này, A nhận 2 triệu và B nhận 1 triệu.

Không tự chia theo tỷ lệ nếu hợp đồng quy định thu kỳ cũ nhất trước. Cũng không chia tỷ lệ giữa phí và gốc chỉ vì chúng cùng đến hạn; cách chia phải được xác định rõ trong thỏa thuận.

## 7. Phân bổ giữa nhiều kỳ trả nợ

Khoản vay trả góp có thể có nhiều kỳ cùng quá hạn. Ngân hàng cần xác định thứ tự giữa các kỳ và từng cấu phần của mỗi kỳ.

| Kỳ | Phí | Lãi | Gốc | Trạng thái |
|---|---:|---:|---:|---|
| Kỳ 1 | 50.000 | 300.000 | 2.000.000 | Quá hạn 30 ngày |
| Kỳ 2 | 50.000 | 250.000 | 2.000.000 | Quá hạn 5 ngày |
| Kỳ 3 | 50.000 | 220.000 | 2.000.000 | Chưa đến hạn |

Nếu hợp đồng quy định trả kỳ cũ nhất trước, tiền được phân bổ vào các cấu phần của kỳ 1 rồi mới sang kỳ 2. Nếu quy định khách hàng được chỉ định kỳ trả, ngân hàng phải kiểm tra điều kiện chỉ định và không tự chuyển tiền sang kỳ khác.

Không gộp tất cả lãi/gốc của nhiều kỳ thành một số tổng nếu việc gộp làm mất ngày quá hạn, cơ sở tính lãi hoặc khả năng giải thích khoản còn thiếu của từng kỳ.

## 8. Phân bổ giữa nhiều khoản vay của cùng khách hàng

Một khách hàng có thể có nhiều khoản vay, thẻ tín dụng, thấu chi hoặc hạn mức. Một khoản tiền chuyển vào tài khoản thu nợ chung không mặc nhiên được dùng để thanh toán mọi khoản vay.

| Trường hợp | Cách xử lý |
|---|---|
| Khách hàng chỉ định hợp đồng cụ thể | Phân bổ vào đúng hợp đồng nếu chỉ định hợp lệ và tiền đủ nhận diện. |
| Lệnh thu nợ tự động gắn với một khoản vay | Chỉ phân bổ theo ủy quyền/phạm vi của lệnh đó. |
| Tài khoản thu nợ chung cho nhiều khoản | Áp dụng thứ tự ưu tiên được thỏa thuận giữa các khoản; lưu phần phân bổ cho từng hợp đồng. |
| Không xác định được khoản vay | Đưa vào tiền chờ tra soát; không tự chọn khoản vay theo phỏng đoán. |
| Có nghĩa vụ quá hạn ở nhiều sản phẩm | Kiểm tra quyền bù trừ/thu nợ và thứ tự theo từng hợp đồng, không tự cộng gộp nghĩa vụ. |

Nếu khách hàng có khoản vay A và B, một lệnh chuyển tiền 10 triệu chỉ ghi nội dung “trả nợ” nhưng không có mã hợp đồng, hệ thống cần dùng quy tắc nhận diện đã công bố hoặc chuyển tra soát. Không tự động trả khoản quá hạn lâu nhất nếu hợp đồng không cho phép phân bổ chéo.

## 9. Khách hàng chỉ định trả gốc, trả lãi hoặc trả trước hạn

Chỉ định của khách hàng cần được kiểm tra với điều khoản sản phẩm và trạng thái nghĩa vụ.

| Chỉ định | Câu hỏi cần kiểm tra | Kết quả có thể có |
|---|---|---|
| Chỉ trả lãi | Lãi nào, kỳ nào, có khoản phí/gốc đến hạn ưu tiên trước không? | Phân bổ vào lãi nếu thỏa thuận cho phép; phần gốc vẫn còn nguyên. |
| Chỉ trả gốc | Có cho phép trả gốc riêng khi còn lãi/phí đến hạn không? | Có thể từ chối, yêu cầu thanh toán khoản ưu tiên trước hoặc chấp nhận theo hợp đồng. |
| Trả gốc trước hạn | Có yêu cầu báo trước, phê duyệt, phí trả trước hoặc số tiền tối thiểu không? | Tạo giao dịch trả trước hạn, tính phí hợp lệ và cập nhật lịch. |
| Trả một kỳ cụ thể | Khách hàng có quyền chỉ định kỳ không; kỳ đó có còn mở không? | Phân bổ vào đúng kỳ theo điều kiện chỉ định. |
| Tất toán toàn bộ | Số tiền tất toán gồm gốc, lãi đến ngày hiệu lực, phí và chi phí nào? | Lập báo giá tất toán có thời điểm hiệu lực; phân bổ và đóng nghĩa vụ khi đủ tiền. |

Không coi nội dung ghi chú tự do trong lệnh chuyển tiền là đủ để thay đổi thứ tự phân bổ nếu hợp đồng không cho phép. Khi chỉ định không hợp lệ hoặc thiếu thông tin, cần yêu cầu khách hàng xác nhận hoặc áp dụng quy tắc mặc định đã thỏa thuận.

## 10. Phân biệt trả gốc đến hạn và trả gốc trước hạn

| Tiêu chí | Gốc đến hạn | Gốc trả trước hạn |
|---|---|---|
| Thời điểm | Đến ngày phải trả theo lịch. | Trước ngày đến hạn. |
| Căn cứ | Lịch trả nợ/khế ước. | Yêu cầu trả trước và điều khoản cho phép. |
| Phí | Áp dụng phí hợp lệ nếu có căn cứ. | Có thể có phí trả trước hạn theo sản phẩm/hợp đồng. |
| Tác động lịch | Giảm gốc của kỳ đến hạn. | Có thể giảm kỳ sau, rút ngắn thời hạn hoặc điều chỉnh khoản trả. |
| Lãi | Tính đến ngày hiệu lực trả. | Tính trên gốc đến ngày hiệu lực; không tính tiếp trên phần đã trả. |
| Hạn mức quay vòng | Có thể khôi phục hạn mức nếu hợp đồng cho phép. | Cũng chỉ khôi phục nếu loại hạn mức và điều khoản cho phép. |

Khi khách hàng trả trước hạn, ngân hàng cần xác định khoản trả được phân bổ vào gốc nào và lịch sau trả được điều chỉnh ra sao. Không chỉ giảm gốc mà bỏ qua việc tính lại lãi/kỳ trả tiếp theo.

## 11. Phân bổ tiền từ tài khoản thanh toán và trích nợ tự động

Nếu khách hàng ủy quyền trích nợ tự động, ngân hàng phải kiểm tra tài khoản nguồn, phạm vi ủy quyền, ngày thu, số tiền và quy tắc khi số dư không đủ.

| Tình huống | Xử lý nghiệp vụ |
|---|---|
| Số dư đủ toàn bộ nghĩa vụ | Trích nợ số tiền cần thiết, sau đó phân bổ theo waterfall. |
| Số dư chỉ đủ một phần | Áp dụng quy tắc trích một phần/không trích nếu hợp đồng quy định; không tự suy ra quyền trích một phần. |
| Tài khoản bị phong tỏa | Kiểm tra phạm vi phong tỏa và quyền trích nợ; không vượt lệnh hạn chế. |
| Tài khoản đang thấu chi | Xác định ủy quyền có cho phép dùng thấu chi để trả nợ không và hạn mức còn khả dụng. |
| Nhiều lệnh thu nợ cùng lúc | Kiểm soát tổng số tiền trích và số dư khả dụng; không để nhiều lệnh cùng dùng một số dư cũ. |
| Khách hàng hủy ủy quyền | Áp dụng thời điểm hủy có hiệu lực; lệnh đã tiếp nhận trước đó xử lý theo trạng thái và điều khoản. |

Nếu trích nợ tự động thành công 4 triệu nhưng nghĩa vụ còn 6 triệu, số tiền 4 triệu phải được phân bổ đúng thứ tự. Phần 2 triệu còn thiếu vẫn được theo dõi; không đánh dấu kỳ đã hoàn thành chỉ vì lệnh trích nợ chạy thành công.

## 12. Phân bổ tiền nhận từ chuyển khoản ngoài ngân hàng

Khoản chuyển từ ngân hàng khác có thể đến với nội dung thiếu hoặc không đúng mã khoản vay. Cần tách nhận diện khoản tiền với quyết định phân bổ.

Các trường cần đối chiếu:

- Tên người chuyển và tài khoản nguồn nếu được cung cấp.
- Số tiền, đồng tiền, thời điểm chuyển và ngày giá trị.
- Nội dung chuyển tiền, mã hợp đồng/khế ước và mã khách hàng.
- Tài khoản nhận tiền của ngân hàng và mã giao dịch liên ngân hàng.
- Bằng chứng tiền đã quyết toán, không chỉ trạng thái gửi lệnh.
- Khoản vay đang có nghĩa vụ đến hạn phù hợp với chỉ định.

Nếu không xác định được khoản vay, ghi nhận tiền vào tài khoản chờ/tiền chưa phân bổ theo quy trình. Khi tra soát xong, phân bổ với ngày giá trị phù hợp và lưu lý do. Không dùng số tiền chờ để tự giảm gốc của khoản vay có vẻ gần khớp.

## 13. Ngày nhận tiền, ngày hạch toán và ngày giá trị

Ngày phân bổ có thể ảnh hưởng ngày kết thúc tính lãi trên gốc được trả. Cần phân biệt các mốc:

| Mốc | Ý nghĩa |
|---|---|
| Ngày khách hàng khởi tạo | Ngày khách hàng gửi lệnh từ kênh của mình. |
| Ngày ngân hàng nguồn ghi nợ | Ngày tài khoản nguồn bị trừ tiền. |
| Ngày ngân hàng nhận tiền | Ngày ngân hàng thu nợ nhận được tiền theo trạng thái thanh toán. |
| Ngày hạch toán | Ngày bút toán được ghi trên sổ. |
| Ngày giá trị | Ngày có hiệu lực tài chính theo hợp đồng/quy tắc thanh toán. |
| Ngày phân bổ | Ngày hệ thống gán tiền vào các cấu phần nghĩa vụ. |

Ngày phân bổ có thể đến sau ngày nhận tiền do thiếu thông tin hoặc xử lý cuối ngày. Khi đó phải xác định ngày giá trị được áp dụng theo hợp đồng và quy định; không tự dùng ngày xử lý muộn làm ngày trả nếu điều khoản yêu cầu ghi nhận theo ngày nhận tiền hợp lệ. Cũng không tự backdate nếu chưa có bằng chứng tiền đã đến ngân hàng.

## 14. Phân bổ thanh toán ngoại tệ và quy đổi

Nếu đồng tiền thanh toán khác đồng tiền khoản vay, phải xác định đồng tiền nghĩa vụ, tỷ giá, thời điểm khóa tỷ giá, phí quy đổi và số tiền thực tế được phân bổ.

| Thành phần | Kiểm soát |
|---|---|
| Đồng tiền thanh toán | Đồng tiền khách hàng chuyển và ngân hàng thực nhận. |
| Đồng tiền nghĩa vụ | Đồng tiền gốc/lãi/phí của khoản vay. |
| Tỷ giá | Nguồn tỷ giá, thời điểm áp dụng, loại tỷ giá mua/bán và thỏa thuận. |
| Phí quy đổi | Thu riêng hay khấu trừ trước khi phân bổ; căn cứ và người chịu phí. |
| Số tiền quy đổi | Số tiền nghĩa vụ nhận được sau quy đổi và làm tròn. |
| Chênh lệch tỷ giá | Cách ghi nhận chênh lệch theo chính sách kế toán. |

Ví dụ: khách hàng chuyển 1.000 USD để trả khoản vay VND. Ngân hàng không được phân bổ 1.000 như 1.000 VND. Phải áp dụng tỷ giá và phí được thỏa thuận, xác định số VND thực nhận để phân bổ. Nếu số tiền quy đổi nhỏ hơn nghĩa vụ, phần thiếu tiếp tục còn mở.

## 15. Phân bổ cho khoản vay có nhiều cấu phần lãi

Một khoản vay có thể đồng thời có lãi trong hạn, lãi trên gốc quá hạn và lãi chậm trả trên lãi. Các cấu phần này có cơ sở và thời gian khác nhau; không được gộp thành một số “lãi phải trả” nếu làm mất khả năng kiểm tra.

| Cấu phần | Cơ sở | Lưu ý khi phân bổ |
|---|---|---|
| Lãi trong hạn | Gốc trong hạn theo từng khoảng ngày. | Giảm khoản lãi phải thu khi phân bổ; không giảm gốc. |
| Lãi trên gốc quá hạn | Phần gốc quá hạn. | Theo dõi kỳ, ngày bắt đầu và lãi suất áp dụng. |
| Lãi chậm trả trên lãi | Lãi đến hạn chưa trả nếu được phép tính. | Tách riêng khỏi lãi trên gốc; không tự nhập vào gốc. |
| Lãi đã thu trước | Khoản lãi đã được thu theo thỏa thuận tại đầu kỳ/giải ngân. | Đối chiếu thời kỳ đã thu để không thu lặp. |
| Lãi điều chỉnh/hoàn | Chênh lệch do sửa ngày giá trị, lãi suất hoặc đảo giao dịch. | Có mã điều chỉnh và liên kết kỳ tính gốc. |

Nếu lãi được miễn/giảm theo quyết định, phải giảm đúng cấu phần và số tiền được duyệt. Không phân bổ tiền vào khoản lãi đã được miễn hoặc đã được đảo; đồng thời không xóa lãi đã phát sinh nếu chưa có quyết định hợp lệ.

## 16. Phân bổ phí, chi phí và tiền phạt

Phí và tiền phạt phải có căn cứ riêng, không dùng làm một khoản tổng hợp để ưu tiên thu không rõ lý do.

| Loại khoản thu | Nội dung cần xác định |
|---|---|
| Phí quản lý khoản vay | Kỳ phát sinh, biểu phí, thời điểm đến hạn và cách thu. |
| Phí thanh toán/chuyển tiền | Kênh giao dịch, bên chịu phí, thu riêng hay khấu trừ. |
| Phí cam kết | Cơ sở tính trên hạn mức chưa sử dụng và thời gian theo hợp đồng. |
| Phí trả trước hạn | Số gốc trả trước, mức phí, miễn giảm và ngày hiệu lực. |
| Chi phí xử lý tài sản | Chứng từ chi phí, phạm vi được hoàn trả và thứ tự phân bổ. |
| Tiền phạt vi phạm | Sự kiện vi phạm, căn cứ và giới hạn áp dụng. |

Không tự tạo khoản phí chỉ vì hệ thống cần một khoản ưu tiên trong waterfall. Nếu phí chưa đến hạn, đang tranh chấp hoặc không được phép thu từ khoản tiền này, phải xử lý theo trạng thái tương ứng.

## 17. Phân bổ khi số tiền trả lớn hơn tổng nghĩa vụ đến hạn

Nếu khách hàng trả nhiều hơn tổng nghĩa vụ đến hạn, phần thừa không tự động được ghi nhận là doanh thu hoặc phí. Cách xử lý phụ thuộc chỉ định và hợp đồng.

| Cách xử lý có thể áp dụng | Điều kiện cần kiểm tra |
|---|---|
| Trả gốc trước hạn | Có yêu cầu/chấp thuận trả trước; tính phí và cập nhật lịch nếu cần. |
| Giữ tiền cho kỳ sau | Hợp đồng cho phép trả trước/ghi có trước; xác định khoản tiền có được hưởng lãi hay không. |
| Ghi có tài khoản thanh toán | Có tài khoản nhận hợp lệ và không bị hạn chế. |
| Hoàn trả khách hàng | Có căn cứ hoàn, xác minh tài khoản nhận và phê duyệt. |
| Giữ ở tài khoản chờ | Chưa xác định được ý định hoặc cần tra soát; theo dõi thời hạn và chủ xử lý. |

Ví dụ: tổng nghĩa vụ đến hạn là 6 triệu, khách hàng chuyển 8 triệu. Nếu hợp đồng không tự động áp dụng phần thừa vào gốc trước hạn, ngân hàng phân bổ 6 triệu vào nghĩa vụ đến hạn và xử lý 2 triệu còn lại theo chỉ định/điều khoản; không tự ghi giảm gốc 2 triệu mà không xác định giao dịch trả trước.

## 18. Bút toán và biến động số dư theo từng cấu phần

Định khoản cụ thể phụ thuộc sơ đồ tài khoản, chuẩn kế toán và chính sách ngân hàng. Ở mức nghiệp vụ, mỗi khoản thanh toán cần thể hiện tiền nhận và các khoản phải thu được giảm đúng cấu phần.

### Ví dụ: nhận 3 triệu, phân bổ phí 100 nghìn, lãi 900 nghìn, gốc 2 triệu

```text
Khi tiền được nhận:
  Nợ: Tiền gửi/tài khoản thanh toán/clearing phù hợp  3.000.000
    Có: Tài khoản tiền chờ phân bổ (nếu dùng)           3.000.000

Khi phân bổ:
  Nợ: Tài khoản tiền chờ phân bổ                       3.000.000
    Có: Phải thu phí                                     100.000
    Có: Lãi phải thu                                     900.000
    Có: Dư nợ gốc khoản vay                            2.000.000
```

Một số ngân hàng có thể hạch toán tiền và phân bổ trong cùng bút toán; ví dụ trên chỉ tách hai bước để minh họa. Tác động cuối cùng phải là tiền nhận 3 triệu, phí phải thu giảm 100 nghìn, lãi phải thu giảm 900 nghìn và dư nợ gốc giảm 2 triệu.

### Bảng tác động

| Chỉ tiêu | Trước thu | Phân bổ | Sau thu |
|---|---:|---:|---:|
| Phí phải thu | 100.000 | -100.000 | 0 |
| Lãi phải thu | 900.000 | -900.000 | 0 |
| Gốc phải thu | 5.000.000 | -2.000.000 | 3.000.000 |
| Tiền nhận | 0 | +3.000.000 | +3.000.000 |

Không ghi toàn bộ 3 triệu vào giảm gốc rồi đồng thời ghi giảm phí/lãi lần nữa. Mỗi đồng tiền chỉ được phân bổ một lần vào một cấu phần, trừ trường hợp bút toán điều chỉnh/đảo có tham chiếu.

## 19. Phân bổ tiền thu nợ qua nhiều tài khoản kế toán

Khoản thanh toán có thể liên quan tài khoản tiền gửi khách hàng, tài khoản thanh toán liên ngân hàng, clearing, tiền chờ phân bổ, phải thu phí, lãi phải thu và dư nợ cho vay. Cần bảo đảm tổng Có/Nợ theo sơ đồ kế toán cân bằng và mỗi cấu phần khớp sổ phụ khoản vay.

| Sự kiện | Tác động cần đối chiếu |
|---|---|
| Trích nợ nội bộ | Giảm số dư tài khoản nguồn và tăng tiền nhận/clearing; phân bổ vào nghĩa vụ. |
| Nhận chuyển khoản ngoài ngân hàng | Ghi có tài khoản thanh toán/clearing; sau xác nhận, phân bổ vào khoản vay. |
| Thu phí | Giảm tiền chờ/tiền nhận và giảm phải thu phí hoặc ghi nhận doanh thu theo chính sách. |
| Thu lãi | Giảm tiền chờ/tiền nhận và giảm lãi phải thu; thu nhập được ghi nhận theo chính sách. |
| Thu gốc | Giảm tiền chờ/tiền nhận và giảm dư nợ gốc. |
| Tiền chưa xác định | Theo dõi ở tài khoản chờ; không tự giảm dư nợ. |
| Hoàn tiền | Ghi giảm tiền/clearing và điều chỉnh phân bổ theo lý do; không xóa lịch sử gốc. |

## 20. Ảnh hưởng của phân bổ gốc đến lãi và lịch trả nợ

Chỉ phần tiền được phân bổ vào gốc mới làm giảm dư nợ gốc chịu lãi. Sau khi giảm gốc, hệ thống phải tính lại lãi tương lai và cập nhật lịch nếu điều khoản yêu cầu.

Ví dụ: dư nợ gốc 100 triệu, lãi suất 12%/năm, cơ sở Actual/365. Khách hàng trả 10 triệu; waterfall phân bổ 2 triệu vào phí/lãi và 8 triệu vào gốc. Dư nợ gốc sau phân bổ là 92 triệu. Từ ngày hiệu lực giảm gốc, lãi được tính trên 92 triệu, không phải 90 triệu (trừ 10 triệu toàn bộ) và cũng không phải 100 triệu.

Nếu khách hàng trả trước hạn, ngân hàng cần xác định lịch còn lại được giữ nguyên số tiền kỳ, giảm số tiền kỳ hay rút ngắn thời hạn. Không tự thay đổi lịch trả nợ chỉ dựa trên việc gốc giảm; áp dụng phương án đã thỏa thuận hoặc được khách hàng chấp nhận.

## 21. Phân bổ khi có lãi/gốc quá hạn

Khi khoản vay có nghĩa vụ quá hạn, thứ tự phân bổ cần xác định cách xử lý từng kỳ và từng cấu phần quá hạn. Có thể ưu tiên kỳ cũ nhất hoặc theo thỏa thuận khác.

| Thành phần | Câu hỏi cần xác định |
|---|---|
| Phí/chi phí quá hạn | Có được thu trước gốc/lãi không; có khoản nào đang tranh chấp/miễn giảm? |
| Lãi chậm trả trên lãi | Có được tính và thu trong thứ tự nào? |
| Lãi trên gốc quá hạn | Thu theo kỳ cũ nhất hay theo tổng số dư quá hạn? |
| Gốc quá hạn | Có ưu tiên trước gốc trong hạn hay trước lãi trong hạn không? |
| Gốc đến hạn hiện tại | Có được thanh toán sau khi hoàn tất kỳ quá hạn không? |
| Gốc chưa đến hạn | Có được nhận trả trước hay phải có chỉ định riêng? |

Nếu tiền chỉ đủ trả lãi quá hạn mà không đủ gốc, gốc quá hạn vẫn còn. Nếu waterfall ưu tiên gốc quá hạn, lãi chưa trả có thể còn mở. Bảng kê phải thể hiện phần nào đã trả và phần nào còn thiếu, không chỉ hiển thị một trạng thái “đã thu một phần”.

## 22. Miễn, giảm, điều chỉnh và đảo khoản đã phân bổ

Việc miễn/giảm hoặc sửa một khoản phải thu có thể làm thay đổi số tiền còn lại để phân bổ. Chỉ điều chỉnh theo quyết định hợp lệ, có ngày hiệu lực và người phê duyệt.

| Sự kiện | Xử lý |
|---|---|
| Miễn phí trước khi nhận tiền | Loại khoản phí khỏi nghĩa vụ đủ điều kiện; không phân bổ tiền vào phí đã miễn. |
| Giảm lãi theo quyết định | Điều chỉnh đúng cấu phần/kỳ; tính lại số tiền cần thu. |
| Hủy phí bị thu sai | Ghi bút toán hoàn/điều chỉnh có tham chiếu; xác định có hoàn tiền hay chuyển sang nghĩa vụ khác theo thỏa thuận. |
| Đảo khoản thu gốc | Khôi phục gốc phải thu và tính lại lãi từ ngày hiệu lực phù hợp; cần lý do/phê duyệt. |
| Đảo khoản thu lãi | Khôi phục lãi phải thu theo cấu phần/kỳ; không tự tăng gốc. |
| Sửa ngày giá trị | Tính lại lãi và phân bổ; lưu cả dữ liệu trước/sau. |
| Hoàn tiền do thu thừa | Xác định nguyên nhân, số tiền, tài khoản nhận và phê duyệt; không để dư nợ bị giảm sai. |

Không sửa trực tiếp lịch sử phân bổ đã hoàn tất để thay thế dấu vết. Dùng giao dịch điều chỉnh/đảo có mã liên kết với giao dịch gốc để có thể tái lập số dư.

## 23. Phân biệt retry một khoản thanh toán với hai khoản thanh toán độc lập

Một lệnh trả nợ có thể được gửi lại vì timeout hoặc mất phản hồi. Hai lệnh riêng từ cùng một tài khoản, cùng số tiền và cùng khoản vay vẫn có thể là hai khoản trả hợp lệ nếu khách hàng xác nhận hai ý định riêng.

| Tiêu chí | Retry cùng khoản thanh toán | Hai khoản thanh toán độc lập |
|---|---|---|
| Ý định khách hàng | Một lần trả nợ được gửi lại. | Hai lần trả riêng có xác nhận riêng. |
| Mã yêu cầu | Cùng mã gốc/idempotency key và nội dung. | Hai mã riêng và hai bằng chứng xác nhận. |
| Ghi nợ tài khoản nguồn | Chỉ một lần cho cùng ý định. | Có thể hai lần nếu số dư và quyền trích nợ đủ. |
| Phân bổ khoản vay | Một lần theo waterfall. | Mỗi khoản phân bổ riêng trên nghĩa vụ còn lại sau khoản trước. |
| Tác động gốc | Giảm một lần theo phần gốc được phân bổ. | Có thể giảm tiếp sau lần thanh toán thứ hai. |
| Phí giao dịch | Không thu lặp do retry. | Có thể thu riêng theo biểu phí/hợp đồng cho từng giao dịch. |
| Khi kết quả chưa rõ | Tra cứu mã gốc, không tạo khoản thu mới. | Xác minh ý định và trạng thái của từng mã riêng. |

**Ví dụ:** khách hàng còn 10 triệu gốc quá hạn và gửi `PAY-LOAN-1001` trả 4 triệu. Ngân hàng đã ghi nợ tài khoản và phân bổ 4 triệu, trong đó 3 triệu vào gốc, 1 triệu vào lãi; phản hồi bị timeout. Khách hàng gửi lại cùng mã. Ngân hàng phải trả trạng thái giao dịch gốc; gốc quá hạn còn 7 triệu, không giảm thêm 3 triệu và không ghi nợ thêm 4 triệu.

Nếu khách hàng tạo `PAY-LOAN-1002` trả thêm 2 triệu với xác nhận riêng, đây là khoản độc lập. Ngân hàng kiểm tra nghĩa vụ còn mở và phân bổ 2 triệu theo waterfall hiện hành. Nếu thứ tự vẫn ưu tiên lãi còn thiếu trước gốc, phần giảm gốc có thể ít hơn 2 triệu.

Không kết luận trùng chỉ vì cùng số tiền/tài khoản/khoản vay. Cũng không kết luận độc lập chỉ vì mã khác nhau nếu kênh tạo mã mới cho cùng lần gửi; phải đối chiếu bằng chứng khách hàng, thời điểm, tham chiếu và bút toán.

## 24. Tải cao, đồng thời và tính đúng của phân bổ

Ngày đến hạn, cuối tháng hoặc sau ngày nghỉ có thể có nhiều lệnh thu nợ đồng thời. Nếu hai lệnh cùng đọc một số dư nghĩa vụ cũ, hệ thống có thể phân bổ vượt số phải thu, giảm gốc hai lần hoặc để sót một khoản.

Yêu cầu nghiệp vụ cần bảo đảm:

- Mỗi khoản thanh toán có mã duy nhất, đồng tiền, ngày giá trị, tài khoản nguồn và tham chiếu khoản vay.
- Mỗi cấu phần nghĩa vụ có số dư trước/sau phân bổ và lịch sử nguồn gốc.
- Thứ tự phân bổ được xác định theo phiên bản hợp đồng/chính sách có hiệu lực tại ngày áp dụng.
- Hai khoản thanh toán độc lập trên cùng khoản vay phải tuần tự hóa hoặc kiểm soát trên nghĩa vụ còn lại đã cập nhật.
- Retry cùng mã không tạo thêm lần ghi nợ, phí hoặc phân bổ.
- Tiền đang chờ không được tính như tiền đã phân bổ; khoản giữ/ủy quyền phải được xử lý theo trạng thái gốc.
- Phần gốc đã giảm phải làm giảm cơ sở tính lãi từ đúng ngày giá trị; không để tác vụ tính lãi dùng snapshot cũ.
- Miễn/giảm/đảo phải có ngày hiệu lực, người phê duyệt và tham chiếu; không làm thay đổi lịch sử ngoài dấu vết.
- Số tiền phân bổ không vượt số tiền thực nhận và không vượt số dư nghĩa vụ của từng cấu phần.
- Phần thừa phải chuyển sang trạng thái phù hợp, không ghi nhận thành doanh thu hoặc giảm gốc ngoài ý định.
- Mục tiêu p95/p99 cần xác định cho tiếp nhận tiền, nhận diện khoản vay, tính waterfall, ghi sổ, cập nhật lịch và phản hồi khách hàng.
- Khi trạng thái thanh toán chưa rõ, giữ chờ tra soát theo mã gốc; không yêu cầu khách hàng thanh toán lần nữa chỉ vì timeout.

Ví dụ: khoản vay có 5 triệu nghĩa vụ đến hạn. Hai lệnh độc lập 4 triệu và 3 triệu đến gần như đồng thời. Tổng tiền yêu cầu là 7 triệu, nhưng nghĩa vụ đến hạn chỉ 5 triệu. Hệ thống phải phân bổ tối đa 5 triệu vào nghĩa vụ đến hạn và xử lý 2 triệu còn lại theo chỉ định/hợp đồng; không phân bổ 4 triệu và 3 triệu vào cùng một khoản phải thu 5 triệu. Nếu lệnh 4 triệu được gửi lại cùng mã, lần gửi lại không được tính thành khoản thanh toán mới.

## 25. Giao dịch chưa rõ kết quả và đối soát cuối ngày

Khi tài khoản nguồn đã bị ghi nợ nhưng khoản vay chưa giảm, hoặc khoản vay đã giảm nhưng chưa có bằng chứng tiền nhận, ngân hàng cần xác định tiền đang ở đâu và giao dịch đã được phân bổ chưa.

Đối chiếu tối thiểu:

1. Khách hàng, hợp đồng, khế ước và khoản vay.
2. Phiên bản thứ tự phân bổ và điều khoản chỉ định của khách hàng.
3. Các khoản phải thu trước thanh toán: phí, chi phí, lãi, gốc và từng kỳ.
4. Mã yêu cầu, mã thanh toán, mã giao dịch và bằng chứng xác nhận.
5. Tài khoản nguồn, tài khoản nhận, clearing và trạng thái quyết toán.
6. Số tiền nhận, đồng tiền, tỷ giá, phí quy đổi và ngày giá trị.
7. Số tiền đã phân bổ vào từng cấu phần và số dư còn thiếu.
8. Bút toán tiền, phải thu phí, lãi phải thu, dư nợ gốc và tài khoản chờ.
9. Giao dịch retry cùng mã, các lệnh độc lập và giao dịch đảo/hoàn.
10. Số dư gốc trong hạn/quá hạn, lãi trong hạn/quá hạn và lịch trả nợ sau phân bổ.
11. Quyết định miễn/giảm, cơ cấu, thay đổi lịch hoặc điều chỉnh ngày giá trị.
12. Khoản tiền thừa/chưa xác định và thời gian chờ xử lý.

Sai lệch cần phát hiện:

- Tiền nhận đã ghi có nhưng không được phân bổ hoặc không có khoản tiền chờ tương ứng.
- Gốc giảm nhưng không có tiền thực nhận hoặc bút toán điều chỉnh hợp lệ.
- Tiền được phân bổ vượt số dư phí/lãi/gốc phải thu.
- Một khoản thanh toán bị phân bổ hai lần do retry.
- Hai khoản thanh toán độc lập bị gộp làm thiếu tiền thu hoặc sai phí.
- Phí/lãi đã miễn vẫn được thu.
- Thứ tự phân bổ dùng sai phiên bản hợp đồng/chính sách.
- Khoản trả gốc không làm giảm dư nợ chịu lãi từ đúng ngày giá trị.
- Tiền thừa bị tự động ghi giảm gốc khi chưa có chỉ định trả trước.
- Khoản tiền không xác định bị phân bổ sang khoản vay khác.
- Tỷ giá/chi phí quy đổi không khớp số tiền thực phân bổ.
- Bút toán đảo không khôi phục đúng cấu phần đã phân bổ.

Nếu giao dịch đang chờ, không kết luận khách hàng chưa trả chỉ vì khoản vay chưa hiển thị giảm. Tra cứu clearing/tài khoản nhận, xác định ngày giá trị và xử lý khoản tiền chờ. Nếu cần phân bổ lại, dùng giao dịch điều chỉnh có tham chiếu và lưu kết quả trước/sau; không sửa trực tiếp số dư khoản vay.

## 26. Ngoại lệ nghiệp vụ thường gặp

| Ngoại lệ | Kiểm tra | Kết quả cần bảo đảm |
|---|---|---|
| Khách hàng trả thiếu | Số tiền nhận, thứ tự phân bổ và nghĩa vụ từng cấu phần. | Phân bổ đúng waterfall; phần thiếu vẫn còn mở. |
| Khách hàng trả thừa | Tổng nghĩa vụ đến hạn và chỉ định phần thừa. | Xử lý phần thừa theo hợp đồng; không tự ghi giảm gốc. |
| Không nhận diện được khoản vay | Mã hợp đồng, CIF, nội dung chuyển tiền và tài khoản nhận. | Đưa vào tiền chờ/tra soát; không phân bổ theo phỏng đoán. |
| Nhiều kỳ quá hạn | Ngày đến hạn và thứ tự giữa các kỳ. | Phân bổ đúng kỳ; giữ chi tiết từng kỳ và số ngày quá hạn. |
| Nhiều khoản vay cùng khách hàng | Phạm vi ủy quyền, chỉ định và quyền thu nợ chéo. | Chỉ phân bổ chéo khi có căn cứ; tách sổ từng hợp đồng. |
| Khách hàng chỉ định trả gốc | Quyền chỉ định và khoản phí/lãi ưu tiên. | Chấp nhận hoặc từ chối theo điều khoản; thông báo cấu phần được phân bổ. |
| Trả trước hạn | Số gốc trả trước, phí, ngày hiệu lực và lịch mới. | Giảm gốc đúng ngày, tính lại lãi/lịch theo phương án hợp lệ. |
| Tiền đến sau cut-off | Ngày nhận, ngày giá trị và quy tắc kênh. | Áp dụng đúng ngày thanh toán có hiệu lực. |
| Chuyển khoản khác đồng tiền | Tỷ giá, phí và số tiền quy đổi. | Phân bổ theo số tiền nghĩa vụ thực nhận sau quy đổi. |
| Phí chưa đến hạn/tranh chấp | Căn cứ thu và trạng thái khoản phí. | Không thu nếu chưa đủ điều kiện hoặc đang bị khóa theo quyết định. |
| Miễn/giảm sau khi đã thu | Quyết định, ngày hiệu lực và khoản đã thu. | Hoàn/điều chỉnh đúng cấu phần, có bút toán tham chiếu. |
| Một khoản trả bị gửi lại | Mã gốc, trạng thái ghi nợ và phân bổ. | Chỉ một lần thu/phân bổ; trả trạng thái giao dịch gốc. |
| Hai khoản trả độc lập cùng tài khoản | Hai mã, hai xác nhận và số dư nguồn. | Xử lý riêng; kiểm tra nghĩa vụ còn lại sau khoản đầu. |
| Tài khoản nguồn bị phong tỏa | Phạm vi lệnh và quyền trích nợ. | Không trích vượt phạm vi; theo dõi khoản phải trả còn lại. |
| Giao dịch đã ghi nợ nhưng chưa vào khoản vay | Clearing, tài khoản chờ, ngày giá trị và mã tham chiếu. | Tra soát trước khi yêu cầu khách hàng trả lại. |
| Đảo khoản thu nợ | Giao dịch gốc, lý do và phê duyệt. | Khôi phục đúng phí/lãi/gốc đã giảm và tính lại nghĩa vụ. |

## 27. Ví dụ nghiệp vụ tổng hợp

### Ví dụ A: Khoản thanh toán không đủ theo waterfall

Nghĩa vụ đến hạn theo hợp đồng giả định: phí 100.000 VND, lãi 900.000 VND, gốc 5.000.000 VND. Thứ tự là phí → lãi → gốc. Khách hàng trả 3 triệu. Kết quả: phí hết 100.000; lãi hết 900.000; gốc giảm 2 triệu và còn thiếu 3 triệu. Dư nợ gốc chỉ giảm 2 triệu.

### Ví dụ B: Hai kỳ quá hạn, kỳ cũ nhất trước

Kỳ 1 còn thiếu 2 triệu gốc và 300.000 lãi; kỳ 2 còn thiếu 3 triệu gốc và 250.000 lãi. Hợp đồng giả định yêu cầu thu kỳ cũ nhất trước, trong mỗi kỳ thu lãi rồi gốc. Khách hàng trả 2,5 triệu: 300.000 được phân bổ vào lãi kỳ 1, 2 triệu vào gốc kỳ 1 và 200.000 còn lại vào lãi kỳ 2 nếu quy tắc cho phép tiếp tục sang kỳ kế tiếp. Sau phân bổ, kỳ 1 được tất toán; kỳ 2 còn 50.000 lãi và 3 triệu gốc. Bảng kết quả phải thể hiện rõ bước chuyển giữa các kỳ.

### Ví dụ C: Trả thừa nghĩa vụ đến hạn

Tổng nghĩa vụ đến hạn là 6 triệu, khách hàng chuyển 8 triệu. Ngân hàng phân bổ 6 triệu theo waterfall. Hai triệu còn lại được giữ ở trạng thái chờ chỉ định hoặc áp dụng vào gốc trả trước/hoàn lại theo điều khoản; không tự động ghi giảm gốc nếu chưa xác định ý định và điều kiện.

### Ví dụ D: Nhiều khoản vay

Khách hàng có khoản vay A đến hạn 4 triệu và khoản vay B đến hạn 3 triệu. Khách hàng chuyển 5 triệu vào tài khoản thu nợ chung, không nêu mã hợp đồng. Nếu thỏa thuận cho phép thu khoản quá hạn cũ nhất trước, ngân hàng áp dụng quy tắc đó và lưu phân bổ. Nếu không có quyền phân bổ chéo, tiền phải được tra soát/chờ chỉ định; không tự chia 4 triệu cho A và 1 triệu cho B.

### Ví dụ E: Retry và hai khoản thanh toán độc lập

Lệnh `PAY-LOAN-1001` trả 4 triệu đã được ghi nợ và phân bổ, phản hồi timeout. Gửi lại cùng mã không tạo lần thu/phân bổ thứ hai. Lệnh `PAY-LOAN-1002` trả thêm 2 triệu với xác nhận riêng là khoản độc lập; ngân hàng phân bổ trên nghĩa vụ còn lại theo waterfall.

## 28. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận tiền thu nợ được phân bổ đúng thỏa thuận. Thứ tự ưu tiên, quyền chỉ định, ngày giá trị, phí, lãi, xử lý tiền thừa và phạm vi thu nợ nhiều khoản vay phải lấy từ hợp đồng và chính sách có hiệu lực.

| Mã | Điều kiện kiểm tra | Kết quả được chấp nhận |
|---|---|---|
| AC-01 | Nhận khoản thanh toán gắn với một hợp đồng. | Nhận diện đúng khách hàng, hợp đồng, khoản vay, đồng tiền và ngày giá trị. |
| AC-02 | Lấy nghĩa vụ còn mở tại ngày phân bổ. | Có chi tiết phí, lãi, gốc và từng kỳ; loại trừ khoản đã trả/đã miễn/đã đảo. |
| AC-03 | Áp dụng thứ tự phân bổ hợp đồng. | Dùng đúng phiên bản waterfall có hiệu lực; không dùng một thứ tự chung cho mọi sản phẩm. |
| AC-04 | Khoản thanh toán nhỏ hơn tổng nghĩa vụ. | Phân bổ tuần tự/ theo tỷ lệ đúng thỏa thuận; phần chưa trả vẫn còn mở. |
| AC-05 | Có quy tắc chia theo tỷ lệ trong cùng nhóm. | Chia đúng cơ sở/tỷ lệ và xử lý phần lẻ; tổng phân bổ khớp số tiền. |
| AC-06 | Có nhiều kỳ quá hạn. | Áp dụng đúng thứ tự giữa kỳ; giữ chi tiết số tiền và ngày quá hạn từng kỳ. |
| AC-07 | Khách hàng có nhiều khoản vay. | Chỉ phân bổ chéo khi có chỉ định/ủy quyền/căn cứ hợp lệ; tách sổ từng hợp đồng. |
| AC-08 | Khách hàng chỉ định trả gốc/lãi/kỳ cụ thể. | Kiểm tra quyền chỉ định; chấp nhận hoặc từ chối theo điều khoản và lưu kết quả. |
| AC-09 | Khách hàng trả gốc trước hạn. | Kiểm tra phí/điều kiện, giảm đúng gốc và cập nhật lịch/lãi theo phương án hợp lệ. |
| AC-10 | Tiền được trích từ tài khoản thanh toán. | Kiểm tra ủy quyền, số dư, phong tỏa, thấu chi và quyền trích; không vượt phạm vi. |
| AC-11 | Tiền chuyển từ ngân hàng khác. | Xác nhận tiền nhận/clearing và nhận diện khoản vay; tiền không rõ được đưa vào trạng thái chờ. |
| AC-12 | Thanh toán khác đồng tiền khoản vay. | Dùng đúng tỷ giá, thời điểm, phí quy đổi và số tiền nghĩa vụ thực nhận. |
| AC-13 | Khoản thanh toán lớn hơn nghĩa vụ đến hạn. | Phân bổ phần đến hạn; phần thừa được xử lý theo chỉ định/hợp đồng, không tự ghi doanh thu hoặc giảm gốc. |
| AC-14 | Phí/lãi được miễn hoặc điều chỉnh. | Loại đúng khoản khỏi nghĩa vụ hoặc ghi điều chỉnh có phê duyệt; không thu trùng. |
| AC-15 | Phân bổ vào phí/lãi/gốc. | Bút toán và sổ khoản vay phản ánh đúng từng cấu phần; tổng phân bổ bằng tiền được phân bổ. |
| AC-16 | Phân bổ vào gốc. | Dư nợ gốc và cơ sở tính lãi giảm từ đúng ngày giá trị; lịch được cập nhật khi cần. |
| AC-17 | Một lệnh thanh toán bị gửi lại cùng mã sau timeout. | Chỉ một lần ghi nợ/phân bổ; retry trả trạng thái giao dịch gốc. |
| AC-18 | Hai khoản thanh toán độc lập cùng tài khoản/khoản vay. | Có hai mã/xác nhận riêng; phân bổ từng khoản trên nghĩa vụ còn lại sau khoản trước. |
| AC-19 | Đảo/hoàn một khoản đã phân bổ. | Có tham chiếu giao dịch gốc; khôi phục đúng cấu phần và tính lại nghĩa vụ. |
| AC-20 | Tải cao, nhiều khoản thu đồng thời. | Độ trễ p95/p99 đạt mục tiêu; không phân bổ vượt nghĩa vụ, không giảm gốc hai lần. |
| AC-21 | Giao dịch chưa rõ kết quả. | Tra cứu mã gốc, tài khoản nguồn/nhận và clearing; không yêu cầu thanh toán lần hai khi chưa xác định. |
| AC-22 | Đối soát cuối ngày. | Khớp tiền nhận, tiền chờ, waterfall, phí/lãi/gốc, bút toán, dư nợ và các giao dịch đảo/hoàn. |
| AC-23 | Khách hàng xem lịch sử thanh toán. | Hiển thị số tiền nhận, từng cấu phần được phân bổ, số còn thiếu/thừa, ngày giá trị và mã tham chiếu. |

Một khoản thanh toán chỉ được coi là phân bổ hoàn tất khi số tiền thực nhận, ngày giá trị, thứ tự theo thỏa thuận, từng cấu phần phí/lãi/gốc và bút toán đều khớp. Phần tiền phân bổ vào gốc mới làm giảm dư nợ gốc và cơ sở tính lãi; tiền vào nhưng chưa phân bổ phải được theo dõi riêng. Gửi lại cùng lệnh chỉ trả trạng thái giao dịch gốc, còn hai khoản thanh toán độc lập phải được xử lý riêng trên nghĩa vụ còn lại sau khoản trước. Khi giao dịch chưa rõ kết quả, cần đối soát tài khoản nguồn, clearing, tiền nhận và bút toán trước khi yêu cầu khách hàng thanh toán lại.
