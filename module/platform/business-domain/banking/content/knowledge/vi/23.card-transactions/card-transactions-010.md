# Khiếu nại giao dịch thẻ, bồi hoàn và hoàn tiền từ đơn vị bán

Khi khách hàng không nhận được hàng hóa/dịch vụ, bị tính tiền sai hoặc không nhận ra một giao dịch thẻ, ngân hàng phát hành cần tiếp nhận và xác minh khiếu nại. Tùy bản chất vụ việc, ngân hàng có thể hướng dẫn khách hàng yêu cầu đơn vị bán hoàn tiền, gửi yêu cầu tra soát, hoặc khởi tạo tranh chấp theo quy tắc mạng lưới thẻ. Nếu tranh chấp đủ điều kiện, ngân hàng phát hành có thể gửi chargeback qua mạng lưới đến ngân hàng thanh toán của đơn vị bán. Đơn vị bán có thể chấp nhận hoặc cung cấp chứng cứ phản hồi (representment).

**Refund của đơn vị bán** và **chargeback theo quy tắc thẻ** là hai dòng nghiệp vụ khác nhau. Refund là giao dịch ghi có do đơn vị bán khởi tạo để trả lại một phần hoặc toàn bộ tiền. Chargeback là cơ chế tranh chấp giữa các bên tham gia mạng lưới, có mã lý do, điều kiện chứng minh và thời hạn riêng. Một khoản refund đã được ghi có phải được trừ khỏi số tiền khiếu nại để tránh khách hàng được hoàn hai lần.

Bài thực hành sử dụng thẻ ghi nợ liên kết với tài khoản thanh toán. Khách hàng mua hàng 3.200.000 VND, đơn vị bán đã hoàn 1.000.000 VND, nhưng khách hàng chưa nhận phần hàng còn lại và khiếu nại 2.200.000 VND. Bài theo dõi hồ sơ khiếu nại, chứng từ, tạm ghi có, chargeback, phản hồi của đơn vị bán, kết quả cuối cùng, bút toán và đối soát. Thời hạn, mã lý do và quyền tạm ghi có thực tế phải căn cứ quy tắc mạng lưới, hợp đồng phát hành và quy định áp dụng; không có một mốc chung cho mọi loại tranh chấp.

## 1. Phân biệt refund, inquiry, dispute và chargeback

| Thuật ngữ | Bản chất | Ai khởi tạo? | Tác động tài chính |
|---|---|---|---|
| Merchant refund | Đơn vị bán chủ động trả lại tiền cho chủ thẻ qua giao dịch refund riêng. | Đơn vị bán/acquirer theo quy trình chấp nhận thẻ. | Khi được ghi có, làm tăng số dư tài khoản chủ thẻ; là khoản hoàn riêng có tham chiếu giao dịch mua. |
| Inquiry/transaction inquiry | Yêu cầu tra cứu thông tin hoặc chứng từ giao dịch. | Ngân hàng phát hành hoặc bên tham gia theo quy tắc. | Không tự ghi có/ghi nợ khách hàng. |
| Dispute/chargeholder dispute | Khách hàng phản ánh giao dịch có vấn đề và yêu cầu ngân hàng xem xét quyền tranh chấp. | Chủ thẻ gửi qua ngân hàng phát hành. | Mở hồ sơ; chưa tự tạo khoản hoàn cuối cùng. |
| Chargeback | Ngân hàng phát hành yêu cầu chuyển trách nhiệm tài chính về ngân hàng thanh toán/đơn vị bán theo quy tắc mạng lưới. | Ngân hàng phát hành, nếu đủ điều kiện. | Có thể tạo bút toán tranh chấp/tạm ghi có; kết quả còn phụ thuộc phản hồi và quyết định cuối cùng. |
| Representment | Ngân hàng thanh toán/đơn vị bán phản hồi chargeback bằng chứng cứ cho thấy giao dịch hợp lệ hoặc chargeback không đáp ứng điều kiện. | Ngân hàng thanh toán/đơn vị bán. | Có thể dẫn đến việc đảo khoản chargeback hoặc tiếp tục tranh chấp. |
| Pre-arbitration/arbitration | Giai đoạn tranh chấp tiếp theo khi các bên không đồng ý kết quả trước đó. | Bên có quyền theo quy tắc mạng lưới. | Có thể phát sinh phí và kết quả tài chính cuối cùng theo quyết định của mạng lưới. |

Không phải mọi khiếu nại đều đủ điều kiện chargeback. Ví dụ, khách hàng không thích chất lượng hàng hóa có thể cần giải quyết trực tiếp với đơn vị bán trước, trong khi giao dịch không được chủ thẻ thực hiện hoặc bị tính trùng có thể thuộc nhóm lý do tranh chấp khác. Ngân hàng phải phân loại theo sự kiện thực tế và quy tắc áp dụng, không chọn mã lý do chỉ để tăng khả năng đòi tiền.

## 2. Hồ sơ tình huống và số tiền tranh chấp

Ngày 08/12/2026, Nguyễn An dùng thẻ ghi nợ của Ngân hàng A thanh toán tại cửa hàng điện tử Minh Tâm. Đơn hàng có hai sản phẩm, tổng giá trị 3.200.000 VND. Một sản phẩm được giao, sản phẩm còn lại không được giao. Đơn vị bán chấp thuận hoàn 1.000.000 VND cho phần hàng chưa giao, nhưng khách hàng vẫn khiếu nại số tiền còn lại vì cho rằng phần hoàn chưa phản ánh đầy đủ nghĩa vụ của người bán và yêu cầu ngân hàng xem xét.

| Dữ kiện | Giá trị giả định |
|---|---|
| Chủ thẻ | Nguyễn An, CIF A-10025 |
| Ngân hàng phát hành | Ngân hàng A |
| Thẻ | Thẻ ghi nợ **** **** **** 4455 |
| Tài khoản liên kết | ACC-10025-01, VND |
| Đơn vị bán | Cửa hàng điện tử Minh Tâm |
| Ngân hàng thanh toán của đơn vị bán | Ngân hàng B |
| Ngày giao dịch mua | 08/12/2026 |
| Mã giao dịch mua | CARD-PUR-20261208-501 |
| Mã tham chiếu mạng lưới | RRN-8801501 |
| Số tiền giao dịch gốc | 3.200.000 VND |
| Ngày ghi nợ tài khoản | 08/12/2026 |
| Refund đã được ghi có | 1.000.000 VND |
| Ngày ghi có refund | 12/12/2026 |
| Số tiền khách hàng khiếu nại còn lại | 2.200.000 VND |
| Mã hồ sơ khiếu nại | DSP-20261215-009 |
| Số dư sổ cái trước giao dịch mua | 10.000.000 VND |

Giả định:

- Giao dịch mua 3.200.000 VND được cấp phép và ghi sổ hợp lệ ban đầu.
- Refund 1.000.000 VND là giao dịch riêng, đã được nhận và ghi có vào tài khoản An.
- An khiếu nại phần 2.200.000 VND còn lại với lý do hàng hóa/dịch vụ chưa được cung cấp đầy đủ.
- Ngân hàng A tiếp nhận khiếu nại trong thời hạn theo quy tắc áp dụng và xác định có căn cứ gửi tranh chấp.
- Ngân hàng A xem xét tạm ghi có 2.200.000 VND trong thời gian xử lý theo chính sách giả định.
- Ngân hàng B/đơn vị bán có quyền phản hồi bằng chứng theo thời hạn và quy trình của mạng lưới.
- Không có giao dịch khác, phí chủ thẻ hoặc phong tỏa tài khoản trong ví dụ.

Số tiền khiếu nại được xác định:

\[
\text{Số tiền còn tranh chấp} = \text{Giao dịch gốc} - \text{Refund đã ghi có}
\]

\[
3.200.000 - 1.000.000 = 2.200.000\text{ VND}
\]

Không gửi chargeback 3.200.000 VND trong khi 1.000.000 VND đã được hoàn và ghi có, trừ khi quy tắc và hồ sơ chứng minh refund đó đã bị đảo hoặc không còn hiệu lực. Nếu khoản refund mới chỉ được đơn vị bán hứa hoàn nhưng chưa có giao dịch ghi có, ngân hàng phải ghi nhận là refund dự kiến/đang chờ, không coi là tiền khách hàng đã nhận.

## 3. Tiếp nhận khiếu nại và xác minh chủ thẻ

Ngân hàng A cần ghi nhận yêu cầu của An và xác minh:

- Người khiếu nại là chủ thẻ hoặc người được ủy quyền hợp lệ.
- Thẻ và tài khoản liên kết đúng với giao dịch.
- Mã giao dịch, ngày, số tiền, đơn vị bán và đồng tiền.
- Giao dịch đã ghi sổ hay mới chỉ có authorization/hold.
- Khách hàng khiếu nại toàn bộ hay một phần.
- Lý do khiếu nại thuộc nhóm nào: không nhận hàng/dịch vụ, hàng hóa không đúng mô tả, giao dịch trùng, sai số tiền, refund chưa nhận, giao dịch không được ủy quyền hoặc lý do khác.
- Đơn vị bán đã được liên hệ chưa, có phản hồi hoặc refund nào đã phát sinh không.
- Khách hàng có cung cấp chứng từ phù hợp và nhất quán không.

Hồ sơ khiếu nại tối thiểu:

| Nhóm | Dữ liệu/chứng từ |
|---|---|
| Định danh giao dịch | Mã giao dịch nội bộ, RRN, ngày giờ, số tiền, đồng tiền, mã cấp phép và thông tin đơn vị bán. |
| Chủ thẻ | CIF, thẻ được che số, tài khoản liên kết, phương thức xác minh người khiếu nại. |
| Nội dung tranh chấp | Lý do, phần tiền tranh chấp, diễn biến và thời điểm khách hàng phát hiện. |
| Chứng cứ khách hàng | Hóa đơn, đơn hàng, xác nhận giao hàng, trao đổi với đơn vị bán, thông báo hủy/hoàn nếu có. |
| Refund | Mã giao dịch refund, số tiền, ngày gửi, ngày ghi có, trạng thái và khả năng bị đảo. |
| Quy tắc mạng lưới | Mã lý do, thời hạn nộp, điều kiện chứng minh, giới hạn số tiền và các bước tiếp theo. |
| Xử lý ngân hàng | Kết quả phân loại, quyết định tạm ghi có, chargeback, phản hồi, phê duyệt và lịch sử trao đổi. |

Không yêu cầu khách hàng cung cấp dữ liệu thẻ nhạy cảm không cần thiết. Chứng từ được tiếp nhận phải được bảo vệ theo chính sách dữ liệu và chỉ dùng cho mục đích xử lý tranh chấp.

## 4. Phân loại lý do khiếu nại

Mã lý do tranh chấp phải phù hợp sự kiện và quy tắc của mạng lưới. Một số nhóm tình huống thường gặp:

| Nhóm khiếu nại | Câu hỏi cần xác minh | Chứng cứ có thể liên quan |
|---|---|---|
| Giao dịch không được chủ thẻ ủy quyền | Chủ thẻ có thực hiện hoặc đồng ý giao dịch không? | Kết quả xác thực, dữ liệu giao dịch, thông tin thiết bị/kênh theo quy tắc. |
| Hàng hóa/dịch vụ không nhận được | Đơn vị bán có giao hàng/cung cấp dịch vụ đúng hạn không? | Vận đơn, xác nhận giao hàng, biên bản bàn giao, lịch sử liên hệ. |
| Hàng hóa/dịch vụ không đúng mô tả hoặc có lỗi | Khác biệt nào giữa hàng đặt mua và hàng thực nhận? | Mô tả sản phẩm, hình ảnh, biên bản lỗi, trao đổi xử lý. |
| Giao dịch bị tính trùng | Có hai khoản ghi nợ cho cùng một lần mua không? | Hai RRN, hóa đơn, dữ liệu presentment và sao kê. |
| Sai số tiền | Số tiền ghi nợ có vượt hoặc khác số tiền đã thỏa thuận không? | Hóa đơn, biên nhận, dữ liệu authorization/presentment. |
| Refund chưa nhận | Đơn vị bán đã khởi tạo refund chưa và tiền đã được ghi có chưa? | Mã refund, thông điệp clearing và sao kê tài khoản. |
| Giao dịch đã hủy nhưng vẫn bị ghi nợ | Việc hủy có được chấp nhận và có reversal/refund hợp lệ không? | Xác nhận hủy, reversal, refund và mốc thời gian. |

Không chọn nhóm “không được ủy quyền” chỉ vì khách hàng không hài lòng với hàng hóa. Cũng không chọn “hàng không nhận được” nếu chứng từ cho thấy khách hàng đã nhận đầy đủ và tranh chấp thực chất là chất lượng. Phân loại sai có thể khiến hồ sơ bị từ chối hoặc gây bất lợi cho khách hàng và ngân hàng.

## 5. Phân biệt refund của đơn vị bán với chargeback

| Tiêu chí | Merchant refund | Chargeback |
|---|---|---|
| Bên khởi tạo | Đơn vị bán/acquirer | Ngân hàng phát hành theo yêu cầu và căn cứ của chủ thẻ |
| Cơ sở | Đơn vị bán đồng ý trả tiền hoặc chính sách bán hàng | Quy tắc tranh chấp của mạng lưới thẻ |
| Mã tham chiếu | Mã giao dịch refund riêng, liên kết giao dịch mua | Mã hồ sơ dispute/chargeback và tham chiếu giao dịch gốc |
| Phạm vi tiền | Một phần hoặc toàn bộ theo số tiền refund | Phần tiền đủ điều kiện tranh chấp, sau khi trừ refund đã nhận/được ghi có |
| Chứng cứ | Xác nhận refund và bản ghi clearing của khoản ghi có | Hồ sơ khiếu nại, lý do, chứng cứ và phản hồi các bên |
| Trạng thái | Đã khởi tạo, đang xử lý, đã ghi có, bị từ chối/đảo | Đã nộp, bị phản hồi, chấp nhận, bị đảo, pre-arbitration/arbitration hoặc đóng |
| Tác động đến khách hàng | Ghi có khi khoản refund được hạch toán | Có thể tạm ghi có; kết quả cuối cùng có thể giữ hoặc đảo khoản tạm ghi có |

Nếu đơn vị bán đã refund 1.000.000 VND, ngân hàng phải ghi nhận khoản đó riêng và giảm phần tranh chấp còn 2.200.000 VND. Không được ghi có thêm 3.200.000 VND bằng chargeback nếu 1.000.000 VND đã được ghi có hợp lệ.

Nếu merchant hứa refund nhưng chưa gửi, ngân hàng cần xác định có chờ refund hay vẫn mở dispute theo thời hạn. Không để thời hạn tranh chấp hết chỉ vì một lời hứa chưa có xác nhận tài chính. Khách hàng phải được thông báo rõ khoản nào đã ghi có và khoản nào mới chỉ được hứa/đang chờ.

## 6. Dòng thời gian xử lý hồ sơ

| Ngày/giờ | Sự kiện | Trạng thái | Tác động tài chính |
|---|---|---|---|
| 08/12 | An mua hàng 3.200.000 VND | Giao dịch mua được ghi sổ | Tài khoản An giảm 3.200.000 VND. |
| 12/12 | Minh Tâm khởi tạo refund 1.000.000 VND | Refund được quyết toán/ghi có | Tài khoản An tăng 1.000.000 VND. |
| 15/12, 09:00 | An khiếu nại phần hàng chưa nhận | Dispute opened | Chưa có bút toán chỉ vì tiếp nhận khiếu nại. |
| 15/12, 11:00 | A xác minh hồ sơ và xác định số tranh chấp 2.200.000 VND | Eligible for dispute review | Không thay đổi số dư nếu chưa tạm ghi có. |
| 15/12, 13:00 | A quyết định tạm ghi có theo chính sách | Provisional credit | Tài khoản An tăng tạm 2.200.000 VND. |
| 16/12 | A gửi chargeback qua mạng lưới đến B | Chargeback submitted | Theo dõi khoản phải thu tranh chấp/clearing. |
| 22/12 | B/đơn vị bán gửi representment | Evidence received | Chưa tự kết luận thắng/thua; đánh giá chứng cứ. |
| 24/12 | A đánh giá chứng cứ, chấp nhận kết quả tranh chấp có lợi cho An theo giả định | Chargeback upheld | Khoản tạm ghi có được giữ thành ghi có cuối cùng; tất toán khoản phải thu. |

Ngày và thời hạn trong bảng chỉ minh họa. Thời hạn thực tế phải lấy theo loại tranh chấp, quy tắc mạng lưới, ngày giao dịch/ghi có, ngày khách hàng phát hiện, loại thẻ và quy định pháp luật có liên quan. Hệ thống phải lưu mốc bắt đầu tính hạn và lịch ngày làm việc theo đúng nguồn quy tắc.

## 7. Quyết định tạm ghi có cho chủ thẻ

Tạm ghi có là quyết định nghiệp vụ cho phép khách hàng được sử dụng khoản tiền trong khi tranh chấp chưa có kết quả cuối cùng. Đây không phải kết luận chargeback đã thắng và không phải refund của merchant.

Ngân hàng cần xác định:

- Có bắt buộc tạm ghi có theo quy định áp dụng hay không.
- Hồ sơ đã đủ điều kiện và được nộp đúng hạn chưa.
- Phạm vi tạm ghi có là toàn bộ hay một phần số tiền tranh chấp.
- Khoản refund đã nhận phải được trừ trước khi tính số tạm ghi có.
- Khách hàng có được thông báo rằng khoản ghi có có thể bị đảo nếu tranh chấp không thành công không.
- Thời điểm ghi có và cách thể hiện trên sao kê.
- Người/cấp có thẩm quyền phê duyệt ngoại lệ hoặc khoản vượt ngưỡng.

Trong ví dụ, số tiền tạm ghi có là 2.200.000 VND. Không tạm ghi có 3.200.000 VND vì An đã nhận refund 1.000.000 VND. Nếu ngân hàng không tạm ghi có trong thời gian điều tra, tài khoản An vẫn giữ số dư sau giao dịch mua và refund; hồ sơ dispute tiếp tục được xử lý mà không có bút toán tạm.

## 8. Bút toán giao dịch mua và refund đã nhận

Giả định thẻ ghi nợ liên kết tài khoản thanh toán, phí chủ thẻ bằng 0:

### Giao dịch mua 3.200.000 VND

| Bút toán khái quát tại Ngân hàng A | Nợ | Có |
|---|---:|---:|
| Ghi nợ tài khoản tiền gửi của An | Tiền gửi khách hàng: 3.200.000 | — |
| Ghi nhận nghĩa vụ thanh toán thẻ | — | Phải trả thanh toán thẻ/clearing: 3.200.000 |
| **Tổng** | **3.200.000** | **3.200.000** |

Khi quyết toán mạng lưới, ngân hàng tất toán nghĩa vụ clearing theo báo cáo quyết toán và tài khoản thanh toán tương ứng.

### Refund 1.000.000 VND

Refund là giao dịch ghi có riêng:

| Bút toán khái quát tại Ngân hàng A | Nợ | Có |
|---|---:|---:|
| Nhận khoản refund qua clearing/quyết toán | Tài khoản thanh toán/quyết toán: 1.000.000 | — |
| Ghi có tài khoản tiền gửi của An | — | Tiền gửi khách hàng: 1.000.000 |
| **Tổng** | **1.000.000** | **1.000.000** |

Sau giao dịch mua và refund, tác động ròng đến tài khoản An là giảm 2.200.000 VND:

\[
3.200.000 - 1.000.000 = 2.200.000\text{ VND}
\]

Với số dư ban đầu 10.000.000 VND, số dư sau mua và refund là 7.800.000 VND, giả định không có giao dịch khác.

## 9. Bút toán tạm ghi có và chargeback

Nếu ngân hàng quyết định tạm ghi có 2.200.000 VND cho An, bút toán minh họa:

| Sự kiện | Nợ | Có |
|---|---:|---:|
| Ghi nhận khoản phải thu tranh chấp/chargeback receivable | Phải thu tranh chấp thẻ: 2.200.000 | — |
| Tạm ghi có tài khoản An | — | Tiền gửi khách hàng: 2.200.000 |
| **Tổng** | **2.200.000** | **2.200.000** |

Sau tạm ghi có, số dư tài khoản An tăng từ 7.800.000 lên 10.000.000 VND. Trên sao kê hoặc thông báo phải ghi rõ đây là khoản tạm ghi có đang chờ kết quả tranh chấp nếu chính sách yêu cầu.

Khi chargeback được mạng lưới chấp nhận và ngân hàng nhận được khoản thanh toán tương ứng:

| Sự kiện | Nợ | Có |
|---|---:|---:|
| Nhận tiền chargeback/quyết toán | Tài khoản thanh toán/quyết toán: 2.200.000 | — |
| Tất toán khoản phải thu tranh chấp | — | Phải thu tranh chấp thẻ: 2.200.000 |

Khoản tạm ghi có trở thành khoản ghi có cuối cùng. Số dư An giữ ở mức 10.000.000 VND theo ví dụ.

Tên tài khoản kế toán thực tế phụ thuộc mô hình thành viên và chính sách ghi nhận. Có thể có tài khoản clearing hoặc khoản phải thu trung gian. Điều quan trọng là khoản tạm ghi có, khoản phải thu tranh chấp và tiền quyết toán phải được liên kết với cùng hồ sơ, không ghi nhận trùng doanh thu hoặc tiền hoàn.

## 10. Bằng chứng của đơn vị bán và representment

Sau khi nhận chargeback, Ngân hàng B có thể yêu cầu Minh Tâm cung cấp chứng cứ. Tùy lý do tranh chấp, chứng cứ có thể gồm:

- Hóa đơn và chi tiết mặt hàng.
- Đơn hàng, điều khoản giao hàng và chính sách hoàn/hủy đã được khách hàng chấp nhận.
- Chứng từ vận chuyển và xác nhận giao hàng.
- Biên bản bàn giao hoặc xác nhận cung cấp dịch vụ.
- Trao đổi giữa khách hàng và đơn vị bán về phần hàng chưa giao.
- Mã giao dịch refund 1.000.000 VND và trạng thái ghi có.
- Chứng từ chứng minh phần nghĩa vụ còn lại đã được thực hiện hoặc khách hàng đã chấp thuận phương án khác.
- Dữ liệu giao dịch thẻ theo phạm vi quy tắc cho phép.

Ngân hàng A phải đánh giá chứng cứ theo đúng lý do tranh chấp. Một hóa đơn chỉ chứng minh giao dịch đã phát sinh, chưa chắc chứng minh hàng hóa đã được giao. Một xác nhận gửi hàng chỉ có giá trị phù hợp khi chứng minh được việc giao đến đúng người/địa chỉ theo quy tắc. Một thông điệp refund khởi tạo chưa chứng minh khách hàng đã nhận tiền.

Representment không tự động thắng chargeback. Ngân hàng phát hành cần đánh giá:

- Chứng cứ có liên quan trực tiếp đến lý do tranh chấp không?
- Có xác định được phần hàng/dịch vụ đã giao và phần chưa giao không?
- Refund 1.000.000 VND có thực sự được ghi có và có bị đảo không?
- Chứng cứ có hợp lệ, đầy đủ và được nộp đúng thời hạn không?
- Số tiền representment có trừ khoản refund và khoản đã ghi có khác không?
- Có căn cứ tiếp tục tranh chấp ở giai đoạn tiếp theo hay không?

Trong ví dụ, chứng cứ cho thấy chỉ phần hàng trị giá 1.000.000 VND được hoàn; đơn vị bán không chứng minh đã giao phần hàng còn lại trị giá 2.200.000 VND. Ngân hàng A giữ nguyên chargeback 2.200.000 VND và kết quả cuối cùng có lợi cho An theo giả định.

## 11. Nếu tranh chấp không thành công

Nếu đơn vị bán cung cấp chứng cứ hợp lệ cho thấy phần hàng 2.200.000 VND đã được giao hoặc khách hàng đã nhận đúng dịch vụ, ngân hàng có thể phải đảo khoản tạm ghi có theo quy tắc và điều khoản áp dụng.

Bút toán đảo khoản tạm ghi có minh họa:

| Sự kiện | Nợ | Có |
|---|---:|---:|
| Thu hồi khoản tạm ghi có từ tài khoản An | Tiền gửi khách hàng: 2.200.000 | — |
| Đóng khoản phải thu tranh chấp | — | Phải thu tranh chấp thẻ: 2.200.000 |

Nếu tài khoản không đủ số dư để thu hồi, ngân hàng phải xử lý theo hợp đồng, quy định và chính sách thu hồi khoản phải thu; không tự tạo số dư âm nếu sản phẩm không cho phép. Khách hàng cần được thông báo căn cứ và kết quả, cùng quyền khiếu nại/kháng nghị tiếp theo nếu có.

Nếu chargeback đã được quyết toán tạm thời nhưng sau đó bị đảo do representment hoặc arbitration, ngân hàng cần hạch toán khoản phải trả lại cho bên thanh toán và xử lý khoản tạm ghi có theo kết quả cuối cùng. Không vừa giữ khoản phải thu tranh chấp vừa ghi nhận tiền chargeback cuối cùng.

## 12. Khi refund phát sinh trong lúc dispute đang mở

Một đơn vị bán có thể khởi tạo refund sau khi khách hàng đã mở dispute. Ngân hàng phải kiểm tra refund đó có cùng giao dịch gốc và cùng phần tiền tranh chấp hay không.

| Tình huống | Cách xử lý |
|---|---|
| Refund 1.000.000 VND đã ghi có trước khi dispute | Chỉ xem xét tranh chấp phần còn lại 2.200.000 VND trong ví dụ. |
| Merchant hứa refund nhưng chưa khởi tạo | Chưa trừ khỏi số tiền tranh chấp; theo dõi thời hạn và yêu cầu xác nhận. |
| Refund được khởi tạo khi dispute đang mở nhưng chưa ghi có | Theo dõi refund pending; không coi là tiền khách hàng đã nhận và không đóng hồ sơ chỉ dựa vào thông báo. |
| Refund 1.000.000 VND được ghi có sau khi chargeback 2.200.000 VND đã nộp | Đối chiếu tổng lợi ích khách hàng nhận; cập nhật hồ sơ/điều chỉnh số tranh chấp để tránh thu hồi vượt mức. |
| Refund toàn bộ 3.200.000 VND sau khi tạm ghi có 2.200.000 VND | Tính tổng số tiền khách hàng đã được ghi có; xử lý phần trùng theo quy tắc, không để khách hàng nhận 5.400.000 VND cho giao dịch gốc 3.200.000 VND. |
| Refund bị đảo hoặc không quyết toán | Không coi khoản refund là đã nhận; kiểm tra lại số tiền còn tranh chấp và bằng chứng. |

Nguyên tắc là khách hàng không được nhận tổng số tiền hoàn vượt quá số tiền thực tranh chấp hợp lệ, trừ khoản bồi thường/đền bù riêng có căn cứ. Mọi refund, provisional credit, chargeback và adjustment phải có mã tham chiếu riêng và liên kết với giao dịch mua gốc.

## 13. Phí, lãi và tác động đến số dư

Trong ví dụ không thu phí chủ thẻ. Tuy nhiên, sản phẩm thực tế cần quy định:

- Có thu phí tiếp nhận/tra soát hay không.
- Phí có được hoàn nếu tranh chấp thành công không.
- Phí mạng lưới hoặc phí xử lý tranh chấp do ngân hàng hay đơn vị bán chịu.
- Có tính lãi trên số tiền giao dịch đang tranh chấp đối với thẻ tín dụng hay không.
- Nếu tạm ghi có, số tiền đó có được tính vào số dư thanh toán, hạn mức hoặc dư nợ thẻ như thế nào.
- Nếu tạm ghi có bị đảo, lãi/phí liên quan được điều chỉnh ra sao.

Với thẻ tín dụng, việc tạm ghi có có thể điều chỉnh dư nợ thẻ hoặc số tiền đến hạn thay vì số dư tài khoản tiền gửi. Cách hạch toán và tác động đến hạn mức tín dụng phải theo sản phẩm. Không lấy bút toán thẻ ghi nợ trong bài này áp dụng nguyên trạng cho thẻ tín dụng.

## 14. Ngoại lệ và cách xử lý

| Tình huống | Xử lý nghiệp vụ |
|---|---|
| Khách hàng khiếu nại giao dịch chưa ghi sổ, chỉ còn hold | Kiểm tra authorization, reversal và thời hạn hold; chưa mở chargeback cho giao dịch tài chính chưa presentment nếu quy tắc không cho phép. |
| Giao dịch không được chủ thẻ ủy quyền | Xác minh theo nhóm gian lận/unauthorized; bảo vệ thẻ, kiểm tra giao dịch liên quan và áp dụng quy tắc riêng. |
| Khách hàng khiếu nại chất lượng hàng hóa | Xác định đã liên hệ merchant, chính sách bán hàng và lý do tranh chấp phù hợp; không phân loại thành unauthorized. |
| Refund đã ghi có nhưng khách hàng yêu cầu toàn bộ giao dịch gốc | Trừ refund khỏi số tiền tranh chấp; chỉ yêu cầu phần còn lại nếu đủ điều kiện. |
| Refund mới được hứa, chưa ghi có | Theo dõi pending; không coi là hoàn tất tài chính. |
| Merchant gửi refund trùng | Đối chiếu mã refund và số tiền; không ghi có hai lần cho cùng refund. |
| Merchant representment sau hạn | Đánh giá theo quy tắc tiếp nhận chứng cứ và thời hạn; lưu căn cứ chấp nhận/từ chối. |
| Chứng cứ merchant không liên quan lý do tranh chấp | Không chấp nhận chỉ vì có chứng từ; đánh giá theo nội dung cần chứng minh. |
| Chargeback bị từ chối do sai mã lý do hoặc thiếu chứng từ | Xác định khả năng bổ sung/điều chỉnh theo quy tắc; thông báo khách hàng và không tự đổi mã sai sự thật. |
| Khách hàng gửi lại cùng khiếu nại | Liên kết vào hồ sơ gốc; không mở chargeback hoặc tạm ghi có lần hai. |
| Có hai giao dịch mua độc lập cùng merchant và số tiền | Tạo hai hồ sơ giao dịch riêng nếu khách hàng khiếu nại cả hai; không gộp thành một giao dịch. |
| Tài khoản khách hàng đóng hoặc bị phong tỏa | Xử lý khoản ghi có/thu hồi theo trạng thái tài khoản và căn cứ; không bỏ qua quyền nhận tiền hoàn. |
| Kết quả arbitration khác kết quả tạm thời | Hạch toán điều chỉnh theo quyết định cuối cùng và cập nhật hồ sơ/khách hàng. |
| Số tiền refund bằng hoặc lớn hơn số tiền khiếu nại | Giảm hoặc đóng phần tranh chấp tương ứng; kiểm tra không hoàn vượt mức. |

## 15. Phân biệt gửi lại khiếu nại với hai giao dịch độc lập

Nếu An gửi lại cùng khiếu nại vì chưa nhận phản hồi, ngân hàng phải tìm hồ sơ DSP-20261215-009 và trả trạng thái hiện có. Retry không được:

- Tạo thêm hồ sơ tranh chấp tài chính cho cùng giao dịch gốc.
- Tạm ghi có thêm 2.200.000 VND.
- Gửi thêm chargeback trùng.
- Tính lại số tiền khiếu nại thành 3.200.000 VND khi refund 1.000.000 VND đã ghi có.
- Tạo thêm phí xử lý nếu biểu phí chỉ thu một lần cho cùng hồ sơ.

Hai giao dịch mua độc lập có thể cùng merchant, cùng thẻ và cùng số tiền. Mỗi giao dịch có mã tham chiếu, chứng từ và thời điểm riêng. Nếu cả hai đều bị khiếu nại, ngân hàng mở hai phần hồ sơ gắn với từng giao dịch gốc, đánh giá chứng cứ và số tiền riêng.

| Tiêu chí | Gửi lại cùng khiếu nại | Hai giao dịch độc lập |
|---|---|---|
| Mã hồ sơ | Cùng mã hồ sơ gốc hoặc yêu cầu liên kết | Mỗi giao dịch có hồ sơ riêng |
| Mã giao dịch thẻ | Cùng RRN/giao dịch gốc | Hai RRN/giao dịch gốc khác nhau |
| Refund đã nhận | Trừ một lần vào số tranh chấp của giao dịch gốc | Đối chiếu refund riêng cho từng giao dịch |
| Tạm ghi có/chargeback | Không tạo lần hai | Mỗi hồ sơ có thể có quyết định riêng |
| Kết quả | Trả trạng thái hồ sơ cũ | Hai kết quả tranh chấp độc lập |

Không dựa riêng vào merchant, ngày hoặc số tiền để kết luận trùng. Phải đối chiếu RRN, mã cấp phép, mã refund, hóa đơn và chứng từ khách hàng.

## 16. Tải cao, thời hạn và tính đúng của số dư

Khi số lượng khiếu nại tăng cao, ngân hàng cần theo dõi độ trễ p95/p99 cho tiếp nhận, phân loại, xác minh giao dịch, kiểm tra thời hạn, nộp chargeback, nhận representment, quyết định tạm ghi có và hạch toán kết quả cuối cùng. Thời hạn phản hồi với khách hàng và thời hạn nộp theo mạng lưới là hai mốc khác nhau; phải theo dõi riêng để không bỏ lỡ quyền tranh chấp.

Các yêu cầu nghiệp vụ cần bảo đảm:

- Mỗi hồ sơ khiếu nại gắn với đúng giao dịch gốc và mã tham chiếu mạng lưới.
- Refund đã ghi có được trừ khỏi số tiền tranh chấp; refund pending được theo dõi riêng.
- Một giao dịch không được vừa refund toàn bộ vừa chargeback toàn bộ mà không có điều chỉnh bù trừ.
- Tạm ghi có phải được phân biệt với ghi có cuối cùng và có quyết định/phê duyệt theo chính sách.
- Representment phải được đánh giá theo lý do tranh chấp, chứng cứ và thời hạn; không tự động chấp nhận hoặc từ chối.
- Kết quả cuối cùng phải cập nhật đúng khoản phải thu tranh chấp, tiền quyết toán, số dư khách hàng và phí.
- Retry cùng hồ sơ không tạo thêm provisional credit, chargeback hoặc refund.
- Hai giao dịch độc lập được xử lý và đối soát riêng, kể cả khi cùng merchant và số tiền.
- Mọi khoản điều chỉnh phải có tham chiếu gốc, lý do, người phê duyệt và dấu vết hạch toán.
- Khi kết quả chưa rõ, không đảo khoản tạm ghi có hoặc ghi có thêm lần nữa chỉ vì timeout.

### Đối soát khi phản hồi bị timeout

Nếu ngân hàng A gửi chargeback nhưng timeout trước khi nhận xác nhận, cần tra cứu mã hồ sơ, RRN, thông điệp mạng lưới và trạng thái clearing. Không gửi lại chargeback bằng mã mới nếu chưa biết thông điệp gốc đã được nhận hay chưa.

Nếu khách hàng đã được tạm ghi có, kiểm tra bút toán 2.200.000 VND và khoản phải thu tranh chấp. Nếu mạng lưới đã chấp nhận chargeback, cập nhật kết quả và đối chiếu tiền quyết toán. Nếu chưa nhận, gửi lại theo quy tắc với cùng định danh tham chiếu. Nếu merchant đã gửi refund trong lúc chờ, kiểm tra refund đã quyết toán/ghi có chưa rồi điều chỉnh số tiền tranh chấp; không giả định chỉ vì có thông điệp refund là khách hàng đã nhận tiền.

## 17. Đối soát cuối ngày và đóng hồ sơ

Ngân hàng A cần đối chiếu:

1. Giao dịch mua gốc 3.200.000 VND và bút toán ghi nợ khách hàng.
2. Refund 1.000.000 VND, mã refund và ngày ghi có thực tế.
3. Số tiền tranh chấp còn lại 2.200.000 VND.
4. Quyết định tạm ghi có và bút toán liên quan.
5. Thông điệp chargeback, mã lý do, mã tham chiếu và trạng thái mạng lưới.
6. Representment, chứng cứ merchant và kết quả đánh giá.
7. Tiền chargeback thực nhận hoặc khoản bị đảo/hoàn trả.
8. Phí, điều chỉnh, khoản tạm ghi có bị đảo nếu tranh chấp không thành công.
9. Trạng thái khách hàng, sao kê và thông báo kết quả.

Đối soát phải bảo đảm tổng lợi ích khách hàng nhận từ refund, tạm ghi có và chargeback cuối cùng không vượt quá số tiền tranh chấp hợp lệ của giao dịch gốc, trừ khoản bồi thường riêng có căn cứ. Nếu tạm ghi có đã được giữ thành ghi có cuối cùng, không ghi có thêm chargeback lần nữa vào tài khoản khách hàng; khoản chargeback chỉ tất toán khoản phải thu đã ghi nhận.

Hồ sơ có thể đóng khi đã có kết quả cuối cùng theo quy tắc, các bút toán đã được ghi nhận/đối chiếu, phí và số tiền hoàn đã rõ, khách hàng đã được thông báo và mọi bước tiếp theo (nếu có) được ghi nhận. Nếu còn arbitration, khoản tiền đang chờ hoặc khiếu nại bổ sung, hồ sơ phải tiếp tục ở trạng thái mở hoặc được liên kết với hồ sơ tiếp theo.

## 18. Tiêu chí nghiệm thu nghiệp vụ

| Trường hợp kiểm tra | Kết quả mong đợi |
|---|---|
| Giao dịch mua thẻ 3.200.000 VND được ghi sổ | Tài khoản An giảm 3.200.000 VND; có mã giao dịch và tham chiếu clearing. |
| Merchant refund 1.000.000 VND đã quyết toán | Tài khoản An được ghi có 1.000.000 VND bằng giao dịch refund riêng. |
| An khiếu nại phần hàng chưa nhận | Mở hồ sơ đúng giao dịch gốc; xác định phần tiền còn tranh chấp là 2.200.000 VND. |
| Tạm ghi có theo chính sách | Ghi có tạm 2.200.000 VND và ghi nhận khoản phải thu tranh chấp; thông báo tính chất tạm thời. |
| Gửi chargeback | Sử dụng đúng mã lý do, RRN, số tiền và thời hạn; không gửi 3.200.000 VND khi refund 1.000.000 VND đã được ghi có. |
| Merchant representment không chứng minh giao hàng phần còn lại | Đánh giá chứng cứ và giữ chargeback theo kết quả giả định; tất toán khoản phải thu khi tiền quyết toán. |
| Merchant chứng minh giao hàng hợp lệ và tranh chấp không thành công | Đảo khoản tạm ghi có theo quy tắc; cập nhật số dư và thông báo khách hàng. |
| Refund phát sinh trong lúc dispute mở | Kiểm tra đã ghi có hay còn pending; điều chỉnh số tiền tranh chấp để không hoàn trùng. |
| Refund toàn bộ sau khi đã tạm ghi có | Tính tổng khoản khách hàng đã nhận; xử lý phần trùng theo quy tắc, không để tổng hoàn vượt nghĩa vụ hợp lệ. |
| Khách hàng gửi lại cùng khiếu nại sau timeout | Trả trạng thái hồ sơ gốc; không tạo thêm provisional credit hoặc chargeback. |
| Hai giao dịch độc lập cùng merchant và số tiền | Hai RRN và chứng từ riêng; mở/đối soát hai hồ sơ riêng. |
| Chargeback hoặc representment timeout | Tra cứu cùng mã tham chiếu; không gửi trùng hoặc kết luận trước khi có trạng thái. |
| Đối soát cuối ngày | Giao dịch gốc, refund, provisional credit, chargeback, tiền quyết toán, phí và số dư khách hàng khớp hoặc có sai lệch được phân công xử lý. |

Khiếu nại giao dịch thẻ được xử lý đúng khi ngân hàng xác định đúng giao dịch gốc và lý do tranh chấp, trừ các khoản refund đã thực nhận khỏi số tiền yêu cầu, quản lý riêng provisional credit và chargeback, đánh giá representment theo chứng cứ và thời hạn, rồi hạch toán đúng kết quả cuối cùng. Refund của merchant là giao dịch ghi có riêng; chargeback là quy trình tranh chấp theo mạng lưới. Hai cơ chế có thể cùng xuất hiện trong một hồ sơ nhưng phải liên kết bằng mã tham chiếu và không được làm khách hàng nhận tiền hai lần cho cùng phần nghĩa vụ.
