# Nguồn dữ liệu từ ngân hàng đối tác và đơn vị trung gian

Đối soát giao dịch ngân hàng thường cần kết hợp dữ liệu do ngân hàng tự ghi nhận với dữ liệu từ ngân hàng đối tác, hệ thống thanh toán và đơn vị trung gian. Mỗi nguồn phản ánh một phần khác nhau của giao dịch: chỉ thị của khách hàng, việc ngân hàng đã ghi nợ, việc đối tác đã tiếp nhận, việc hệ thống thanh toán đã quyết toán hoặc việc tiền đã được hoàn trả. Không phải mọi thông báo “thành công” đều chứng minh tiền đã quyết toán cuối cùng.

Ngân hàng phải xác định nguồn dữ liệu nào có thẩm quyền xác nhận từng sự kiện, khóa nào dùng để liên kết bản ghi, thời điểm/ngày giá trị nào được áp dụng và cách xử lý khi các nguồn không khớp. Sổ cái và sổ phụ nội bộ là căn cứ cho số dư mà ngân hàng đang ghi nhận với khách hàng; sao kê tài khoản thanh toán tại ngân hàng đối tác là căn cứ cho biến động tài khoản đó; báo cáo clearing/settlement xác nhận kết quả theo tuyến; dữ liệu từ đơn vị trung gian phải được diễn giải theo hợp đồng dịch vụ và phạm vi họ thực sự kiểm soát.

Bài này dùng bộ chuyển tiền liên ngân hàng để minh họa cách đối chiếu sổ nội bộ với sao kê ngân hàng đối tác. Trong ví dụ có một giao dịch đã quyết toán, một giao dịch chưa có kết quả cuối, một giao dịch bị trả lại và một khoản tiền vào chưa xác định được. Các số liệu là giả định học tập; sơ đồ tài khoản và quy tắc hạch toán thực tế phụ thuộc mô hình thanh toán, hợp đồng đối tác và chính sách ngân hàng.

## 1. Các nhóm nguồn dữ liệu trong một giao dịch liên ngân hàng

| Nguồn | Bên cung cấp | Thường xác nhận điều gì | Không tự chứng minh điều gì |
|---|---|---|---|
| Core banking và sổ phụ khách hàng | Ngân hàng phục vụ khách hàng | Chỉ thị đã ghi nhận, số dư khách hàng, khoản giữ, bút toán Nợ/Có và trạng thái nội bộ. | Đối tác đã ghi có người nhận hoặc tiền đã quyết toán cuối cùng. |
| Sổ cái GL | Ngân hàng phục vụ khách hàng | Giá trị kế toán, tài khoản clearing, phải trả, tiền gửi tại ngân hàng khác và thu nhập/phí. | Bản ghi chi tiết của từng giao dịch nếu không nối được sổ phụ/mã tham chiếu. |
| Sao kê nostro/vostro của ngân hàng đối tác | Ngân hàng giữ tài khoản thanh toán cho ngân hàng mình hoặc ngân hàng có tài khoản tại mình | Dòng tiền thực tế ghi Nợ/Có trên tài khoản thanh toán, ngày hạch toán và ngày giá trị. | Người thụ hưởng cuối cùng đã được ghi có nếu sao kê chỉ phản ánh chuyển tiền giữa các ngân hàng. |
| Báo cáo clearing/settlement | Hệ thống thanh toán hoặc đơn vị vận hành mạng | Giao dịch được nhận vào hệ thống, kết quả bù trừ/quyết toán, tổng lô và mã tham chiếu. | Sổ phụ khách hàng tại ngân hàng nhận đã cập nhật nếu báo cáo chỉ dừng ở quyết toán giữa thành viên. |
| API response | Ngân hàng đối tác hoặc đơn vị trung gian | Đã nhận yêu cầu, từ chối, đang xử lý hoặc trả trạng thái theo hợp đồng API. | Quyết toán cuối cùng nếu trạng thái chỉ là accepted/received/processing. |
| Webhook/callback | Đối tác hoặc trung gian gửi sự kiện bất đồng bộ | Sự kiện trạng thái mới mà bên gửi thông báo. | Bản ghi không thể bị gửi lặp, đến trễ hoặc sai thứ tự; cần xác minh mã sự kiện và trạng thái hiện tại. |
| File giao dịch/báo cáo lô | Đối tác, đơn vị clearing, processor hoặc aggregator | Tập hợp giao dịch theo kỳ, tổng số bản ghi, tổng tiền, phí, trạng thái và ngày giá trị. | Không có bản ghi ngoài file hoặc không còn giao dịch pending nếu file chỉ là snapshot một thời điểm. |
| Báo cáo đơn vị trung gian | Ví điện tử, cổng thanh toán, đại lý thu hộ/chi hộ hoặc processor | Giao dịch qua phạm vi dịch vụ của trung gian, phí, khoản giữ, hoàn tiền và số tiền quyết toán ròng. | Tiền đã vào tài khoản ngân hàng nếu trung gian mới chỉ xác nhận xử lý nội bộ. |

Không có một nguồn duy nhất luôn là nguồn chuẩn cho mọi thuộc tính. Phải xác định nguồn chuẩn theo sự kiện và theo hợp đồng: ngân hàng tự xác nhận số dư khách hàng; đối tác xác nhận biến động tài khoản nostro; hệ thống clearing xác nhận quyết toán của tuyến; trung gian xác nhận phần dịch vụ họ thực hiện.

## 2. Phân biệt chỉ thị, tiếp nhận, xử lý, quyết toán và ghi có

Một giao dịch đi qua nhiều mốc nghiệp vụ:

1. Khách hàng tạo và xác thực chỉ thị.
2. Ngân hàng gửi lệnh ra đối tác hoặc đơn vị trung gian.
3. Đối tác xác nhận đã nhận yêu cầu.
4. Hệ thống thanh toán tiếp nhận hoặc đưa lệnh vào hàng đợi.
5. Giao dịch được bù trừ/quyết toán giữa các thành viên.
6. Ngân hàng nhận ghi có tài khoản thụ hưởng.
7. Đối tác gửi sao kê hoặc báo cáo cuối để xác nhận biến động tiền.
8. Ngân hàng đối chiếu kết quả với sổ nội bộ và xử lý chênh lệch.

| Trạng thái bên ngoài | Diễn giải nghiệp vụ | Cách ngân hàng nên xử lý |
|---|---|---|
| Received/Accepted | Đối tác nhận được thông điệp hoặc yêu cầu. | Ghi nhận đã tiếp nhận; chưa kết luận đã quyết toán. |
| Processing/Pending | Đang xử lý hoặc chờ bước tiếp theo. | Theo dõi theo mã gốc; giữ trạng thái chờ theo quy tắc. |
| Rejected | Đối tác từ chối trước khi hoàn tất. | Xác định tiền đã bị ghi nợ/giữ hay chưa; giải phóng/hoàn theo trạng thái thực tế. |
| Settled | Tuyến hoặc tài khoản thanh toán đã quyết toán theo định nghĩa của nguồn. | Đối chiếu số tiền, đồng tiền, ngày giá trị và tài khoản thanh toán. |
| Credited to beneficiary | Đối tác xác nhận tài khoản người nhận đã được ghi có. | Có thể cập nhật trạng thái đã ghi có nếu nguồn và hợp đồng xác nhận đúng sự kiện này. |
| Returned/Recall completed | Tiền đã được trả lại hoặc yêu cầu thu hồi hoàn tất. | Liên kết giao dịch gốc, xác nhận tiền về và xử lý hoàn khách hàng. |
| Reversed | Đối tác đã đảo giao dịch theo tham chiếu gốc. | Đối chiếu cả giao dịch gốc và dòng đảo; không xóa lịch sử gốc. |

Một API trả Accepted không tương đương Settled. Một webhook Success chỉ có ý nghĩa theo định nghĩa trạng thái trong hợp đồng tích hợp. Nếu trạng thái không nói rõ đã ghi có người nhận hay mới nhận lệnh, ngân hàng phải giữ ở trạng thái chưa có kết quả cuối và tiếp tục tra soát.

## 3. Nguồn dữ liệu từ ngân hàng đối tác

Ngân hàng đối tác có thể cung cấp:
- Sao kê tài khoản nostro/vostro.
- Báo cáo giao dịch thanh toán.
- Thông báo nhận lệnh và từ chối.
- Báo cáo quyết toán theo lô.
- Thông báo hoàn trả, thu hồi hoặc đảo.
- Báo cáo phí, lãi và chênh lệch tỷ giá.
- Xác nhận tra soát theo mã giao dịch.

Cần xác định với từng đối tác:
- Tên pháp nhân và vai trò trong tuyến.
- Tài khoản thanh toán liên quan.
- Kênh trao đổi dữ liệu: API, file, portal hoặc SWIFT/định dạng thông điệp được thỏa thuận.
- Định dạng, phiên bản và từ điển trạng thái.
- Tần suất, cut-off và lịch ngày nghỉ.
- Múi giờ, ngày hạch toán và ngày giá trị.
- Cơ chế xác nhận nhận file và xử lý gửi lại.
- Tổng kiểm soát: số bản ghi, tổng Nợ/Có, tổng theo đồng tiền.
- Đầu mối tra soát và thời hạn phản hồi.
- Quy tắc xử lý file thiếu, file trùng, file sửa đổi và file đến muộn.

Sao kê tài khoản nostro thường là bằng chứng quan trọng về dòng tiền trên tài khoản thanh toán của ngân hàng. Tuy nhiên, cần nối dòng tiền đó với mã giao dịch và báo cáo tuyến để biết khoản tiền liên quan đến khách hàng hoặc lệnh nào. Một dòng Nợ tổng hợp có thể đại diện cho nhiều giao dịch trong một lô; không đối chiếu một dòng tổng với một lệnh khách hàng nếu chưa có chi tiết phân bổ.

## 4. Nguồn dữ liệu từ hệ thống clearing và settlement

Hệ thống thanh toán có thể cung cấp báo cáo theo từng giao dịch hoặc theo lô. Các trường thường cần:
- Mã thành viên gửi và nhận.
- Mã hệ thống/tuyến thanh toán.
- Mã giao dịch hoặc mã tham chiếu end-to-end.
- Mã lô, số thứ tự bản ghi và phiên xử lý.
- Số tiền, đồng tiền, chiều thanh toán.
- Thời điểm tiếp nhận và thời điểm quyết toán.
- Ngày thanh toán/ngày giá trị.
- Trạng thái cuối hoặc trạng thái đang chờ.
- Mã lý do từ chối/hoàn trả.
- Tổng số lượng và tổng giá trị lô.

Cần phân biệt:
- **Clearing:** xác định nghĩa vụ giữa các thành viên, có thể theo từng giao dịch hoặc bù trừ ròng.
- **Settlement:** chuyển giao tiền giữa các thành viên để hoàn tất nghĩa vụ.
- **Customer posting:** cập nhật tài khoản khách hàng ở ngân hàng phục vụ người nhận.

Một báo cáo clearing thành công không nhất thiết chứng minh từng tài khoản khách hàng đã được ghi có. Một báo cáo settlement ròng có thể chỉ thể hiện tổng nghĩa vụ của ngân hàng sau bù trừ, không thể ghép trực tiếp vào từng khách hàng nếu thiếu file chi tiết.

## 5. Nguồn dữ liệu từ đơn vị trung gian

Đơn vị trung gian có thể là cổng thanh toán, ví điện tử, processor thẻ, đơn vị thu hộ/chi hộ, đại lý hoặc nền tảng kết nối nhiều ngân hàng. Vai trò của họ quyết định ý nghĩa dữ liệu.

| Loại trung gian | Dữ liệu thường có | Điểm cần đối chiếu |
|---|---|---|
| Cổng thanh toán | Payment ID, order ID, authorization, capture, refund, fee. | Phân biệt ủy quyền thanh toán với capture và quyết toán tiền. |
| Ví điện tử | Wallet transaction ID, số tiền ghi nợ/ghi có ví, trạng thái nạp/rút. | Số dư ví không đồng nghĩa số dư tài khoản ngân hàng; cần đối chiếu tài khoản đảm bảo/settlement. |
| Đơn vị thu hộ/chi hộ | Mã hóa đơn, mã người nộp/nhận, tổng thu, phí và file chuyển tiền. | Tổng tiền thu hộ, tiền đã chuyển, khoản chưa xác định người thụ hưởng và phí. |
| Processor thẻ | Authorization, clearing presentment, chargeback, settlement. | Không coi authorization là giao dịch đã quyết toán; đối chiếu presentment, reversal và chargeback. |
| Aggregator chuyển tiền | Mã giao dịch của aggregator, mã ngân hàng/tuyến con, trạng thái từng tuyến. | Ánh xạ mã gốc và mã con; tránh ghi nhận trùng khi aggregator gửi lại hoặc chuyển tuyến. |

Ngân hàng phải xác định trung gian đang giữ tiền, chỉ truyền thông điệp hay trực tiếp quyết toán. Nếu trung gian giữ tiền và chuyển ròng theo lô, ngân hàng cần đối chiếu tổng gross, phí, khoản giữ/reserve, hoàn tiền và net settlement. Không coi báo cáo doanh số gross là số tiền ngân hàng sẽ nhận.

## 6. Nguồn chuẩn theo từng thuộc tính

Một giao dịch có thể có nhiều giá trị khác nhau ở các nguồn vì mỗi nguồn phản ánh một thời điểm hoặc góc nhìn. Cần chỉ định nguồn chuẩn cho từng thuộc tính:

| Thuộc tính | Nguồn thường được dùng làm căn cứ | Kiểm tra bổ sung |
|---|---|---|
| Chỉ thị khách hàng | Hồ sơ lệnh đã xác thực tại ngân hàng khởi tạo. | Người lập, người duyệt, nội dung và phiên bản chỉ thị. |
| Số dư tài khoản khách hàng | Sổ phụ/core banking của ngân hàng phục vụ tài khoản. | GL tổng hợp và lịch sử bút toán. |
| Ghi Nợ/Có tài khoản nostro | Sao kê chính thức của ngân hàng giữ tài khoản. | Báo cáo settlement và mã tham chiếu đối tác. |
| Kết quả quyết toán tuyến | Báo cáo settlement hoặc xác nhận chính thức của hệ thống thanh toán/đối tác. | Sao kê tài khoản thanh toán và trạng thái cuối. |
| Ghi có người thụ hưởng | Xác nhận từ ngân hàng phục vụ người nhận nếu có cung cấp trạng thái này. | Tra soát khi chỉ có trạng thái settlement giữa ngân hàng. |
| Phí của trung gian | Hợp đồng/biểu phí và báo cáo quyết toán có phân tách phí. | Hóa đơn, bảng kê phí và net settlement. |
| Ngày giá trị | Sao kê/điều khoản thanh toán và quy tắc sản phẩm. | Múi giờ, ngày nghỉ và lịch tuyến. |
| Trạng thái cuối | Nguồn được hợp đồng chỉ định cho sự kiện cuối tương ứng. | Bằng chứng dòng tiền và bút toán. |

Không đặt một thứ tự tin cậy cố định cho mọi nguồn. Ví dụ, sổ nội bộ là căn cứ số dư khách hàng tại ngân hàng mình nhưng không thể thay sao kê nostro để xác nhận đối tác đã trừ tiền. Ngược lại, sao kê nostro không thể tự xác định tài khoản khách hàng nào phải bị ghi Nợ nếu thiếu mã tham chiếu chi tiết.

## 7. Bộ trường dữ liệu tối thiểu để đối chiếu

| Nhóm | Trường dữ liệu | Mục đích |
|---|---|---|
| Nhận diện | Internal transaction ID | Mã giao dịch nội bộ tại ngân hàng. |
| Nhận diện | Original instruction ID | Mã chỉ thị gốc của khách hàng. |
| Nhận diện | End-to-end/reference ID | Khóa nối xuyên kênh/ngân hàng nếu được hỗ trợ. |
| Nhận diện | Partner transaction ID | Mã giao dịch do đối tác cấp. |
| Nhận diện | Clearing/settlement reference | Mã xác nhận của tuyến hoặc hệ thống thanh toán. |
| Nhận diện | Batch ID, record sequence | Xác định file/lô và vị trí bản ghi. |
| Nhận diện | Event ID, idempotency key | Phát hiện callback hoặc yêu cầu gửi lặp. |
| Tài khoản | Tài khoản nguồn/đích, participant, bank ID | Xác định đúng chủ thể và tài khoản. |
| Tiền | Amount, currency, debit/credit direction | Đối chiếu số tiền, đồng tiền và chiều tiền. |
| Tiền | Fee, tax, FX rate, gross/net amount | Phân biệt tiền chuyển, phí, thuế và tiền quyết toán ròng. |
| Thời gian | Created/received/processed/settled timestamp | Dựng lại trình tự sự kiện. |
| Thời gian | Booking date, value date, settlement date | Phân biệt ngày hạch toán và ngày hiệu lực. |
| Trạng thái | Status, status reason, return code | Xác định kết quả và nguyên nhân. |
| Liên kết | Original transaction reference | Nối giao dịch hoàn/đảo/thu hồi với giao dịch gốc. |
| Nguồn | Source system, file name, version, received time | Truy nguyên nguồn dữ liệu và phiên bản. |
| Kiểm soát | File hash, record count, debit/credit totals | Phát hiện file trùng, thiếu hoặc sai tổng. |

Không ghép dữ liệu chỉ bằng số tiền và ngày giao dịch. Nhiều khách hàng có thể chuyển cùng số tiền trong cùng ngày. Khóa đối chiếu cần kết hợp mã tham chiếu, tài khoản, đồng tiền, chiều tiền, số tiền và khoảng thời gian phù hợp.

## 8. Kiểm tra tính toàn vẹn của file và lô

Trước khi so khớp từng giao dịch, phải xác minh file/lô:
- Đúng đối tác, tài khoản và loại báo cáo.
- Đúng ngày nghiệp vụ/ngày giá trị và múi giờ.
- Đúng phiên bản schema và phiên xử lý.
- Mã file/lô chưa được nhập trước đó hoặc là phiên bản sửa đổi hợp lệ.
- Hash/checksum khớp nếu giao thức cung cấp.
- Số bản ghi thực tế khớp control count.
- Tổng Nợ, tổng Có và tổng theo từng đồng tiền khớp phần header.
- Không thiếu trang, thiếu đoạn hoặc bị cắt dữ liệu.
- File có trạng thái hoàn tất, không phải file tạm hoặc snapshot giữa phiên.

Nếu file có 100 bản ghi nhưng header khai 101, không nên tự bỏ qua chênh lệch rồi chạy đối soát như file hoàn chỉnh. Đưa file vào trạng thái lỗi/chờ đối tác gửi lại hoặc xác nhận phần thiếu.

Một file gửi lại cùng file ID và cùng nội dung không phải lô mới. Một file điều chỉnh có version mới phải được xử lý như bản sửa đổi có kiểm soát, giữ liên kết đến file trước và xác định các dòng được thêm, sửa hoặc hủy.

## 9. Quy tắc chuẩn hóa trước khi so khớp

Dữ liệu đối tác có thể khác định dạng nhưng cùng ý nghĩa nghiệp vụ. Chuẩn hóa các trường:
- Mã ngân hàng/đơn vị tham gia theo danh mục đã thống nhất.
- Tài khoản theo quy tắc bỏ khoảng trắng/ký tự trình bày nhưng không làm mất số 0 đầu.
- Số tiền về kiểu số thập phân theo precision của đồng tiền.
- Mã tiền tệ ISO hoặc danh mục được hợp đồng quy định.
- Chiều Nợ/Có theo góc nhìn của chủ tài khoản sao kê.
- Trạng thái đối tác về trạng thái nghiệp vụ nội bộ có ánh xạ.
- Timestamp về thời điểm chuẩn và giữ múi giờ gốc.
- Ngày hạch toán, ngày giá trị và ngày thanh toán thành các trường riêng.
- Mã lý do hoàn/từ chối theo bảng mã có phiên bản.

Không chuẩn hóa bằng cách xóa các ký tự có ý nghĩa trong reference. Không làm tròn số tiền trước khi đối chiếu nếu đồng tiền có đơn vị nhỏ hoặc hợp đồng yêu cầu precision cao hơn.

## 10. Các kiểu đối chiếu giữa nguồn nội bộ và nguồn bên ngoài

| Kiểu đối chiếu | Ví dụ | Quy tắc |
|---|---|---|
| Một-một | Một lệnh chuyển nội bộ tương ứng một dòng sao kê đối tác. | So khớp reference, tài khoản, chiều, số tiền, đồng tiền và ngày. |
| Một-nhiều | Một lệnh được đối tác tách thành nhiều dòng thu phí/quyết toán. | Cộng các dòng con theo reference và phân biệt gross/net. |
| Nhiều-một | Nhiều lệnh khách hàng được gom vào một khoản settlement ròng. | Cần file chi tiết phân bổ lô; không ghép chỉ bằng tổng tiền. |
| Nhiều-nhiều | Lô clearing có bù trừ, hoàn và phí giữa nhiều giao dịch. | Đối chiếu theo batch, participant, đồng tiền và bảng phân bổ. |
| Giao dịch chỉ có nội bộ | Ngân hàng có lệnh nhưng chưa có bản ghi đối tác. | Kiểm tra thời gian gửi, trạng thái pending, cut-off và lỗi truyền. |
| Giao dịch chỉ có bên ngoài | Sao kê có dòng tiền nhưng chưa có lệnh nội bộ tương ứng. | Tra cứu incoming, phí, khoản thu hộ hoặc đưa vào suspense. |

Một kết quả match cần có lý do và mức độ chắc chắn. Có thể chia:
- Match chính xác: mã tham chiếu và các thuộc tính trọng yếu khớp.
- Match theo quy tắc: thiếu một trường nhưng có đủ tập thuộc tính được phê duyệt.
- Candidate match: có khả năng liên quan nhưng cần người kiểm tra.
- Unmatched: chưa tìm thấy bản ghi đối ứng.
- Conflict: có bản ghi nhưng sai số tiền, đồng tiền, tài khoản hoặc chiều tiền.
- Duplicate: bản ghi hoặc file đã được xử lý.
- Pending: chưa đến thời hạn hoặc chưa có trạng thái cuối.

Không tự động match candidate chỉ vì số tiền và ngày gần nhau.

## 11. Ví dụ xuyên suốt: ba lệnh chuyển tiền và một dòng tiền chưa xác định

Giả định ngân hàng A chuyển tiền qua ngân hàng đối tác P. Tài khoản thanh toán của ngân hàng A tại P là tài khoản nostro. Trong ngày, ngân hàng A đã ghi nhận ba lệnh của khách hàng:

| Mã nội bộ | Khách hàng | Số tiền | Trạng thái nội bộ lúc gửi | Bút toán lúc tiếp nhận |
|---|---|---:|---|---|
| TRF-101 | An | 120.000.000 | Đã gửi đối tác | Nợ tiền gửi An / Có phải trả thanh toán |
| TRF-102 | Bình | 80.000.000 | Đã gửi đối tác | Nợ tiền gửi Bình / Có phải trả thanh toán |
| TRF-103 | Chi | 50.000.000 | Đã gửi đối tác | Nợ tiền gửi Chi / Có phải trả thanh toán |
| **Tổng** | | **250.000.000** | | |

Các lệnh đã ghi Nợ tài khoản khách hàng và ghi Có tài khoản phải trả thanh toán. Điều này cho biết ngân hàng đã nhận trách nhiệm xử lý lệnh theo trạng thái nội bộ, nhưng chưa đủ chứng minh tất cả đã quyết toán tại đối tác.

Đối tác P gửi sao kê nostro với bốn dòng:

| Mã đối tác | Reference | Chiều trên nostro | Số tiền | Trạng thái/diễn giải |
|---|---|---|---:|---|
| ST-901 | TRF-101 | Nợ | 120.000.000 | Quyết toán |
| ST-903 | TRF-103 | Nợ | 50.000.000 | Quyết toán |
| ST-904 | RET-TRF-103 | Có | 50.000.000 | Tiền trả lại từ giao dịch TRF-103 |
| ST-905 | Không có | Có | 15.000.000 | Khoản tiền vào chưa xác định |

Không có dòng tương ứng TRF-102 trong sao kê tại thời điểm nhận file. Điều đó chưa đủ kết luận TRF-102 thất bại; có thể giao dịch còn pending, chưa vào phiên settlement hoặc báo cáo được tạo trước khi đối tác cập nhật.

## 12. Kiểm soát tổng file đối tác

Header file sao kê P khai:
- Số bản ghi: 4.
- Tổng Nợ nostro: 170.000.000 đồng.
- Tổng Có nostro: 65.000.000 đồng.
- Dòng tiền ròng giảm tài khoản nostro: 105.000.000 đồng.
- Đồng tiền: VND.
- Ngày giá trị: D.
- File ID: P-STATEMENT-D-001, phiên bản 1.

Tính kiểm tra:
- Tổng Nợ = 120 triệu + 50 triệu = 170 triệu.
- Tổng Có = 50 triệu hoàn trả + 15 triệu chưa xác định = 65 triệu.
- Dòng tiền ròng giảm = 170 triệu − 65 triệu = 105 triệu.
- Số lượng bản ghi = 4.

Nếu đối tác gửi lại cùng File ID, cùng phiên bản và cùng checksum, không nhập lại bốn dòng và không tăng tổng Nợ/Có lần thứ hai. Nếu đối tác gửi version 2 có điều chỉnh, phải xác định rõ bản ghi nào được thay thế và chạy lại phần đối soát bị ảnh hưởng theo quy trình phiên bản.

## 13. Kết quả đối chiếu từng giao dịch

| Giao dịch nội bộ | Dữ liệu đối tác | Kết quả đối soát | Hành động |
|---|---|---|---|
| TRF-101: 120 triệu | ST-901 Nợ nostro 120 triệu, reference khớp. | Match chính xác, đã quyết toán. | Tất toán phải trả thanh toán của TRF-101. |
| TRF-102: 80 triệu | Chưa có dòng đối tác. | Unmatched nội bộ/pending theo thời hạn. | Tra cứu trạng thái; giữ phải trả và không gửi lệnh mới. |
| TRF-103: 50 triệu | ST-903 Nợ 50 triệu và ST-904 Có 50 triệu hoàn trả. | Đã quyết toán rồi bị trả lại. | Liên kết hai dòng; ghi nhận hoàn tiền cho khách hàng đúng một lần. |
| Không có lệnh nội bộ | ST-905 Có nostro 15 triệu, không reference. | Unmatched bên ngoài. | Tra cứu nguồn; tạm theo dõi suspense, không ghi có khách hàng tùy tiện. |

TRF-103 có cả dòng Nợ và dòng Có. Không kết luận giao dịch chưa từng xảy ra chỉ vì dòng tiền ròng bằng 0. Giao dịch đã được quyết toán rồi trả lại; lịch sử phải giữ cả hai sự kiện và trạng thái cuối là returned/refunded nếu đủ bằng chứng.

## 14. Bút toán ban đầu khi ngân hàng gửi ba lệnh

Khi ngân hàng A ghi nợ khách hàng và ghi nhận nghĩa vụ thanh toán cho đối tác, bút toán tổng hợp minh họa:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Ghi nợ tài khoản An | Tiền gửi khách hàng An: 120.000.000 | |
| Ghi nợ tài khoản Bình | Tiền gửi khách hàng Bình: 80.000.000 | |
| Ghi nợ tài khoản Chi | Tiền gửi khách hàng Chi: 50.000.000 | |
| Ghi nhận phải trả thanh toán | | Phải trả thanh toán/clearing: 250.000.000 |
| **Tổng** | **250.000.000** | **250.000.000** |

Đây là bút toán ở thời điểm ngân hàng ghi nhận nghĩa vụ thanh toán theo mô hình ví dụ. Nếu sản phẩm giữ tiền trước rồi chỉ ghi nợ khi settlement, bút toán ban đầu sẽ khác; phải áp dụng đúng mô hình đã thỏa thuận, không vừa giữ tiền vừa ghi nợ như hai lần trừ tiền.

## 15. Bút toán khi đối tác quyết toán TRF-101 và TRF-103

Đối tác P ghi Nợ tài khoản nostro tổng cộng 170 triệu cho TRF-101 và TRF-103. Ngân hàng A tất toán phần nghĩa vụ phải trả tương ứng:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Tất toán phải trả TRF-101 | Phải trả thanh toán/clearing: 120.000.000 | |
| Tất toán phải trả TRF-103 | Phải trả thanh toán/clearing: 50.000.000 | |
| Ghi giảm tài sản tại đối tác | | Tiền gửi thanh toán tại P (nostro): 170.000.000 |
| **Tổng** | **170.000.000** | **170.000.000** |

Sau bước này:
- Phải trả thanh toán còn 80 triệu tương ứng TRF-102.
- Tài khoản nostro giảm 170 triệu theo hai giao dịch đã quyết toán.
- TRF-101 và TRF-103 đã có bằng chứng dòng tiền quyết toán tại đối tác.
- TRF-102 vẫn chưa có kết quả cuối; không được tất toán clearing chỉ vì đã gửi đi.

## 16. Bút toán khi TRF-103 được đối tác trả lại

Sau khi TRF-103 đã quyết toán, đối tác P ghi Có lại tài khoản nostro 50 triệu với reference RET-TRF-103. Ngân hàng A xác minh dòng tiền hoàn, liên kết với TRF-103 và hoàn trả tài khoản khách hàng Chi:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Nhận lại tiền từ đối tác | Tiền gửi thanh toán tại P (nostro): 50.000.000 | |
| Hoàn tiền cho khách hàng Chi | | Tiền gửi khách hàng Chi: 50.000.000 |
| **Tổng** | **50.000.000** | **50.000.000** |

Sau hoàn:
- Tài khoản Chi được khôi phục 50 triệu.
- Giao dịch TRF-103 có trạng thái đã trả lại/đã hoàn cho khách hàng.
- Không ghi giảm phải trả thanh toán thêm lần nữa vì khoản phải trả của TRF-103 đã được tất toán khi đối tác quyết toán.
- Dòng hoàn phải tham chiếu TRF-103 và ST-904.

Nếu đối tác trả lại trước khi ghi Nợ nostro hoặc trước khi giao dịch được quyết toán, bút toán sẽ khác. Khi đó ngân hàng phải đảo nghĩa vụ thanh toán chưa tất toán và hoàn khách hàng theo trạng thái thực tế; không dùng bút toán của trường hợp đã settlement.

## 17. Xử lý khoản tiền vào chưa xác định ST-905

Sao kê nostro có dòng Có 15 triệu nhưng không có mã giao dịch nội bộ hoặc reference người trả. Ngân hàng đã nhận tiền trên tài khoản thanh toán, nhưng chưa xác định được người thụ hưởng.

Bút toán minh họa khi nhận tiền nhưng chưa xác định đối tượng:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Ghi nhận tiền vào nostro | Tiền gửi thanh toán tại P: 15.000.000 | |
| Theo dõi khoản chưa xác định | | Tiền nhận chờ xác định/suspense: 15.000.000 |
| **Tổng** | **15.000.000** | **15.000.000** |

Không ghi có một tài khoản khách hàng chỉ vì số tiền trùng với một khoản đang chờ thu. Cần tra cứu mã nguồn, người chuyển, ngân hàng gửi và nội dung thanh toán. Khi xác định đúng người nhận và đủ điều kiện, chuyển từ suspense sang tiền gửi khách hàng bằng bút toán có căn cứ. Nếu khoản tiền phải trả lại, ghi nhận hoàn theo yêu cầu và quyền hợp lệ.

## 18. Đối chiếu tổng số dư nostro và tài khoản clearing

Theo ví dụ:
- Dòng Nợ nostro: 170 triệu.
- Dòng Có nostro: 65 triệu.
- Dòng tiền ròng giảm nostro: 105 triệu.
- Trong đó 50 triệu là hoàn trả liên quan TRF-103 và 15 triệu là tiền vào chưa xác định.
- Nghĩa vụ phải trả thanh toán còn 80 triệu của TRF-102.

Bảng biến động tài khoản:

| Tài khoản | Biến động | Số dư/ý nghĩa cuối kỳ |
|---|---:|---|
| Phải trả thanh toán/clearing | Ban đầu Có 250m; tất toán Nợ 170m. | Còn Có 80m của TRF-102 đang chờ. |
| Nostro tại P | Có dòng tiền ra 170m, tiền vào 65m. | Giảm ròng 105m. |
| Tiền gửi khách hàng An | Ghi Nợ 120m. | Giảm 120m. |
| Tiền gửi khách hàng Bình | Ghi Nợ 80m. | Giảm 80m, chờ kết quả TRF-102. |
| Tiền gửi khách hàng Chi | Ghi Nợ 50m, sau đó ghi Có hoàn 50m. | Trở về mức trước giao dịch. |
| Suspense | Ghi Có 15m. | Còn khoản tiền vào chưa xác định. |

Các số dư trên phải được nối bằng mã giao dịch và ngày giá trị. Không lấy dòng tiền ròng nostro 105 triệu để kết luận chỉ có 105 triệu giao dịch khách hàng; gross debit 170 triệu, return 50 triệu và incoming unknown 15 triệu là các sự kiện riêng.

## 19. Dữ liệu từ trung gian có settlement ròng

Một đơn vị trung gian có thể thu tiền từ nhiều giao dịch rồi chuyển một khoản ròng về ngân hàng. Ví dụ trong một lô:
- Gross collection: 100.000.000 đồng.
- Phí trung gian: 1.000.000 đồng.
- Khoản reserve giữ lại: 2.000.000 đồng.
- Net settlement chuyển về ngân hàng: 97.000.000 đồng.

Đối soát phải thỏa:

**Gross = Net settlement + Fees + Reserve + Other deductions/adjustments**

| Thành phần | Số tiền |
|---|---:|
| Gross collection | 100.000.000 |
| Phí trung gian | 1.000.000 |
| Reserve giữ lại | 2.000.000 |
| Net settlement | 97.000.000 |
| **Tổng đối chiếu** | **100.000.000** |

Nếu ngân hàng chỉ ghi nhận 97 triệu là doanh số thu hộ, sẽ thiếu 3 triệu gross và không giải thích được phí/reserve. Nếu ghi nhận 100 triệu tiền đã vào tài khoản thanh toán, sẽ thừa 3 triệu tiền mặt thực nhận. Cần tách khoản phải thu trung gian, phí, reserve và tiền thực nhận theo hợp đồng.

Reserve không mặc nhiên là phí. Đây có thể là khoản tiền bị giữ có điều kiện và có thể được giải phóng sau một thời gian hoặc khi hết rủi ro chargeback. Cần theo dõi riêng số dư reserve, ngày dự kiến giải phóng và khoản đã được giải phóng.

## 20. Phí đối tác, phí trung gian và chênh lệch ròng

Phí có thể bị khấu trừ ở nhiều tầng:
- Phí ngân hàng gửi.
- Phí ngân hàng trung gian/correspondent.
- Phí ngân hàng nhận.
- Phí clearing/settlement.
- Phí processor/cổng thanh toán.
- Thuế trên phí theo quy định.

Cần xác định ai chịu phí và phí được trừ từ số tiền chuyển hay thu riêng. Nếu khách hàng yêu cầu người nhận nhận đủ 100 triệu nhưng ngân hàng trung gian khấu trừ 10.000 đồng, phải xác định ngân hàng nào chịu phần phí theo lựa chọn phí và hợp đồng tuyến. Không tự điều chỉnh số tiền khách hàng bị ghi Nợ hoặc người nhận được ghi Có nếu chưa có căn cứ.

Đối chiếu gross/net phải tách:
- Số tiền khách hàng chỉ thị.
- Số tiền ngân hàng ghi Nợ.
- Số tiền đối tác ghi Nợ nostro.
- Phí/thuế từng bên.
- Số tiền người nhận được ghi Có.
- Chênh lệch tỷ giá hoặc khoản khấu trừ.
- Khoản còn phải thu/phải trả giữa các bên.

Nếu tổng phí trên báo cáo trung gian không khớp biểu phí/hợp đồng, đưa vào conflict hoặc fee variance; không tự điều chỉnh phí khách hàng chỉ để khớp tổng.

## 21. Dữ liệu ngoại tệ và ngày giá trị

Với giao dịch ngoại tệ, các nguồn có thể hiển thị số tiền theo đồng tiền khác nhau. Cần lưu:
- Đồng tiền chỉ thị.
- Đồng tiền tài khoản nguồn.
- Đồng tiền tài khoản nhận.
- Đồng tiền settlement.
- Tỷ giá và thời điểm áp dụng.
- Số tiền gross/net theo từng đồng tiền.
- Phí theo từng đồng tiền.
- Ngày giao dịch, ngày hạch toán và ngày giá trị.
- Quy tắc làm tròn và tài khoản vị thế ngoại tệ.

Không đối chiếu 10.000 USD trực tiếp với 250 triệu VND mà không có tỷ giá và thời điểm quy đổi. Nếu đối tác dùng tỷ giá riêng hoặc khấu trừ phí bằng đồng tiền khác, chênh lệch phải được phân loại là FX variance, fee variance hoặc sai số dữ liệu tùy bằng chứng.

Ngày giá trị của sao kê nostro có thể khác ngày giao dịch nội bộ. Cần xác định lãi phải thu/phải trả và số dư có hiệu lực theo ngày giá trị, không chỉ theo thời điểm file được nhận.

## 22. File đến trễ, file sửa đổi và bản ghi thiếu

Một báo cáo đối tác có thể đến sau giờ đối soát hoặc được gửi bản sửa đổi. Quy tắc xử lý:
- File đến trễ được gắn thời điểm nhận thực tế và kỳ dữ liệu gốc.
- Không gán file vào ngày nhận nếu nội dung thuộc ngày giá trị khác.
- File sửa đổi phải có version/sequence hoặc xác nhận từ đối tác.
- Giữ bản gốc để kiểm toán; đánh dấu bản nào được dùng làm bản hiệu lực.
- Chỉ chạy lại các giao dịch bị ảnh hưởng, tránh ghi nhận lại các dòng đã xử lý.
- Bản ghi bị thiếu phải được theo dõi theo tuổi tồn đọng.
- Khi file cuối cùng đến, cập nhật kết quả pending và bút toán liên quan.

Không xóa file cũ hoặc thay nội dung đã nhận mà không giữ dấu vết. Nếu đối tác không cung cấp version, cần cơ chế xác nhận bằng văn bản/portal và kiểm soát nội bộ trước khi coi file mới là thay thế.

## 23. Duplicate file, duplicate record và retry giao dịch

Ba tình huống này khác nhau:

| Tình huống | Dấu hiệu | Xử lý |
|---|---|---|
| Duplicate file | Cùng file ID/version/hash được gửi lại. | Không nhập lại lô; ghi nhận lần giao nhận nhưng không nhân đôi dữ liệu. |
| Duplicate record | Cùng partner transaction ID hoặc event ID xuất hiện nhiều lần. | Giữ một bản có hiệu lực; các bản còn lại đánh dấu duplicate theo quy tắc. |
| Retry giao dịch | Cùng chỉ thị gốc được gửi lại do timeout. | Tra cứu trạng thái và bút toán gốc; không tạo lần ghi nợ thứ hai. |

Một giao dịch bị gửi lại không đồng nghĩa hai giao dịch hợp lệ. Ngược lại, hai chỉ thị độc lập có mã gốc riêng, xác thực riêng và dòng tiền thực tế riêng phải được đối chiếu riêng dù cùng số tiền và người nhận.

Nếu đối tác phát lại callback cùng event ID, ngân hàng không tạo thêm trạng thái mới hoặc bút toán. Nếu đối tác gửi một sự kiện mới như Return với reference trỏ về giao dịch gốc, đây là một sự kiện nghiệp vụ khác và phải được xử lý, không loại bỏ như duplicate của giao dịch gốc.

## 24. Xử lý các loại chênh lệch

| Loại chênh lệch | Ví dụ | Hành động |
|---|---|---|
| Nội bộ có, đối tác không có | TRF-102 chưa xuất hiện trong sao kê. | Kiểm tra pending, cut-off, trạng thái gửi và thời hạn; không tự retry. |
| Đối tác có, nội bộ không có | ST-905 nhận 15 triệu không reference. | Tra cứu incoming; tạm suspense và không ghi có khách hàng chưa xác định. |
| Sai số tiền | Nội bộ 80 triệu, đối tác ghi Nợ 79,9 triệu. | Kiểm tra phí, khấu trừ, tỷ giá và lỗi; phân loại variance. |
| Sai đồng tiền | Lệnh VND nhưng file đối tác thể hiện USD. | Kiểm tra tuyến FX, mã tiền và mapping; không match tự động. |
| Sai tài khoản | Reference khớp nhưng tài khoản nostro khác. | Kiểm tra tài khoản/đối tác và mức độ trọng yếu; đưa vào conflict. |
| Sai ngày giá trị | Nội bộ D, sao kê D+1. | Kiểm tra cut-off/lịch settlement; không tự coi là chênh lệch tiền. |
| Trạng thái chưa cuối | API Accepted, không có settlement. | Giữ pending và theo dõi SLA; không thông báo đã quyết toán. |
| Hoàn tiền | Có dòng Có tham chiếu giao dịch gốc. | Liên kết return; xác nhận tiền thực về rồi hoàn khách hàng. |
| Trùng file/bản ghi | File hoặc event được gửi lại. | Deduplicate theo khóa và version; không nhân đôi số tiền. |
| Tổng lô lệch | Header tổng 170 triệu, chi tiết cộng 169 triệu. | Chặn lô, yêu cầu đối tác xác minh; không tự tạo dòng bù. |

Mỗi chênh lệch cần có mã ngoại lệ, loại, số tiền, đồng tiền, giao dịch liên quan, nguồn phát hiện, tuổi tồn đọng, người xử lý, hạn xử lý, hành động và bằng chứng đóng.

## 25. Quy trình xử lý giao dịch chưa rõ kết quả

Khi nội bộ đã ghi Nợ khách hàng nhưng không có trạng thái cuối từ đối tác:
1. Tra cứu mã giao dịch gốc và mã đối tác.
2. Kiểm tra thời điểm gửi, ACK/response và các lần retry.
3. Đối chiếu file clearing/settlement gần nhất.
4. Đối chiếu sao kê nostro/vostro.
5. Kiểm tra có dòng ghi Nợ, ghi Có trả lại hoặc dòng pending không.
6. Xác định tiền đang ở ngân hàng mình, đối tác, clearing hay tài khoản trung gian.
7. Giữ trạng thái pending/unknown và khoản phải trả phù hợp.
8. Chỉ hoàn khách hàng khi có căn cứ tiền chưa đi hoặc đã được trả lại.
9. Chỉ gửi lại khi xác định lệnh gốc chưa được tiếp nhận/ghi nhận và quy tắc cho phép retry cùng mã.
10. Ghi kết quả tra soát, người xử lý và thời điểm.

Không tạo một lệnh mới để “thử lại” khi chưa xác định lệnh cũ. Nếu lệnh cũ đã quyết toán, lệnh mới có thể làm khách hàng bị ghi Nợ hai lần. Nếu lệnh cũ chưa được đối tác nhận, retry cùng mã theo giao thức có thể hợp lệ; không tự thay mã để né kiểm soát chống lặp.

## 26. Đối soát theo chu kỳ và theo tài khoản

Đối soát có thể chạy theo thời gian thực, theo lô trong ngày và cuối ngày:
- Real-time: xác nhận nhận lệnh, trạng thái tức thời và cảnh báo timeout.
- Intraday: đối chiếu các lệnh đã gửi với báo cáo đối tác từng phiên.
- End-of-day: đối chiếu sao kê chính thức, tổng clearing/settlement, phí và số dư tài khoản.
- Periodic: kiểm tra khoản treo, reserve, chargeback và chênh lệch kéo dài.

Từng tài khoản nostro/vostro phải có:
- Số dư đầu kỳ theo sao kê và sổ cái.
- Tổng phát sinh Nợ/Có.
- Số dư cuối kỳ theo đối tác và theo GL.
- Giao dịch đang đi đường.
- Khoản chưa xác định.
- Phí, lãi, thuế và điều chỉnh.
- Chênh lệch đã xác minh và chưa xử lý.

Công thức kiểm tra:

**Số dư cuối kỳ theo sao kê = Số dư đầu kỳ theo sao kê + Tổng Có − Tổng Nợ.**

Số dư GL phải khớp sau khi xét các giao dịch đang đi đường theo chính sách ghi nhận. Không ép số dư GL bằng sao kê bằng một bút toán điều chỉnh tổng nếu chưa giải thích được các khoản đang đi đường.

## 27. Báo cáo quản trị và tuổi chênh lệch

Báo cáo cần phân loại:
- Chênh lệch theo đối tác, tài khoản nostro/vostro và tuyến thanh toán.
- Chênh lệch theo loại: missing, duplicate, amount, currency, date, status, fee, return.
- Số tiền gross, net và phí.
- Số lượng và giá trị giao dịch pending.
- Số tiền trong clearing/suspense.
- Tuổi tồn đọng: trong SLA, quá SLA, trên một ngày, nhiều ngày.
- Tỷ lệ match tự động, match cần kiểm tra và unmatched.
- Số lần file/callback bị gửi lại.
- Tỷ lệ return, reversal và chargeback.
- Người/đơn vị chịu trách nhiệm và thời hạn đóng.

Không chỉ báo cáo tổng chênh lệch ròng. Một khoản thiếu 100 triệu và một khoản thừa 100 triệu có thể bù nhau về tổng nhưng đều là ngoại lệ cần xử lý riêng.

## 28. Tải cao, độ trễ và tính đúng của đối soát

Trong giờ cao điểm hoặc cuối ngày, nhiều file và callback có thể đến cùng lúc, đến sai thứ tự hoặc được gửi lại. Ngân hàng cần bảo đảm:
- Không xử lý cùng file ID/version hai lần.
- Không tạo nhiều giao dịch từ cùng partner transaction ID/event ID.
- Dữ liệu đến trễ được gắn đúng kỳ/ngày giá trị.
- Bản ghi mới hơn không bị ghi đè bởi callback cũ đến sau.
- Số dư nostro, clearing và khách hàng không được cập nhật hai lần.
- Giao dịch đang chờ không bị tự động chuyển thành thành công chỉ vì quá thời gian.
- Mỗi ngoại lệ có SLA và người xử lý.
- Đối soát gross/net và phí được tính theo đúng đồng tiền.
- Tính đúng của số dư được ưu tiên; khi chưa đủ bằng chứng thì giữ pending.

Các chỉ tiêu có thể theo dõi:
- Độ trễ nhận file/API/webhook p95/p99.
- Thời gian từ khi nhận file đến khi kiểm tra control total.
- Thời gian từ khi nhận sao kê đến khi hoàn tất match tự động.
- Tỷ lệ file lỗi schema/checksum/control count.
- Tỷ lệ giao dịch unmatched và tuổi tồn đọng.
- Số bản ghi duplicate bị chặn.
- Số giao dịch ghi một phía.
- Thời gian đóng ngoại lệ sau khi nhận xác nhận đối tác.

Ngưỡng SLA phải được thống nhất theo đối tác và loại tuyến. Ví dụ minh họa: 95% callback được tiếp nhận và kiểm tra trong 2 giây; 99% file hợp lệ được kiểm tra control total trong 30 giây; giao dịch ghi một phía được đưa vào hàng đợi tra soát trong chu kỳ vận hành. Không dùng thời gian phản hồi nhanh để thay thế bằng chứng settlement.

## 29. Hồ sơ và dấu vết kiểm toán

| Nhóm dữ liệu | Thông tin cần lưu |
|---|---|
| Đối tác | Pháp nhân, vai trò, tài khoản nostro/vostro, hợp đồng và đầu mối tra soát. |
| Nguồn | Tên hệ thống, kênh nhận, file ID/version/hash, thời điểm nhận và schema. |
| Bản ghi | Mã giao dịch nội bộ, partner ID, clearing reference, event ID và batch ID. |
| Tài chính | Số tiền, đồng tiền, chiều, phí, thuế, tỷ giá, gross/net và reserve. |
| Thời gian | Timestamp gốc/múi giờ, ngày hạch toán, ngày giá trị, ngày settlement và thời điểm ingest. |
| Trạng thái | Trạng thái đối tác, trạng thái nội bộ, mã lý do và lịch sử chuyển trạng thái. |
| Bút toán | Tài khoản Nợ/Có, clearing, nostro, suspense và tham chiếu giao dịch. |
| So khớp | Quy tắc match, các trường khớp/lệch, mức tin cậy và người xác nhận thủ công. |
| Ngoại lệ | Mã chênh lệch, số tiền, tuổi tồn đọng, SLA, người xử lý và bằng chứng đóng. |
| Điều chỉnh | Retry, return, reversal, refund, phí và bút toán điều chỉnh liên kết giao dịch gốc. |

Hồ sơ phải cho phép dựng lại nguồn dữ liệu nào đã xác nhận sự kiện nào, dữ liệu nhận lúc nào, bản ghi nào được ghép với giao dịch nội bộ, vì sao match hoặc unmatched, bút toán nào được tạo và ai đóng ngoại lệ.

## 30. Tiêu chí nghiệm thu nghiệp vụ

| Tình huống kiểm thử | Điều kiện và thao tác | Kết quả phải đạt |
|---|---|---|
| Nhận file đối tác hợp lệ | File đúng đối tác, version, schema, hash và header. | Nhận file; kiểm tra số bản ghi và tổng Nợ/Có trước khi đối chiếu chi tiết. |
| File sai số lượng | Header khai 100 dòng nhưng file có 99. | Đưa file vào lỗi/chờ xác minh; không coi lô hoàn tất. |
| File sai tổng | Header Nợ 170 triệu nhưng chi tiết cộng 169 triệu. | Chặn lô và yêu cầu đối tác xác nhận; không tạo bút toán bù. |
| File gửi lại | Cùng file ID/version/hash được nhận lần hai. | Không nhập lại và không nhân đôi số tiền. |
| File sửa đổi | Đối tác gửi version 2 thay thế một phần version 1. | Lưu cả hai phiên bản; chỉ cập nhật dòng bị thay đổi theo quy trình. |
| API Accepted | Đối tác trả Accepted nhưng chưa có settlement. | Trạng thái nội bộ là đã tiếp nhận/pending; không kết luận đã quyết toán. |
| Callback trùng | Cùng event ID được gửi nhiều lần. | Chỉ xử lý một sự kiện có hiệu lực. |
| Callback đến sai thứ tự | Sự kiện Pending đến sau Settled. | Không làm lùi trạng thái; kiểm tra sequence/timestamp và trạng thái cuối. |
| Match chính xác | TRF-101 120 triệu khớp ST-901 120 triệu cùng reference. | Match chính xác; tất toán clearing tương ứng một lần. |
| Nội bộ có, đối tác chưa có | TRF-102 80 triệu chưa có dòng sao kê. | Giữ pending/unmatched trong SLA; không tự retry hoặc hoàn tiền. |
| Đã quyết toán rồi trả lại | TRF-103 bị Nợ 50 triệu rồi Có hoàn 50 triệu. | Liên kết return với giao dịch gốc; hoàn khách hàng một lần; giữ lịch sử hai dòng. |
| Tiền vào chưa xác định | ST-905 Có nostro 15 triệu không reference. | Ghi nhận suspense; không ghi có khách hàng chưa xác minh. |
| Xác định người nhận suspense | Có chứng từ xác minh đúng người thụ hưởng. | Chuyển suspense sang tiền gửi khách hàng bằng bút toán cân bằng. |
| Sai số tiền | Nội bộ 80 triệu, đối tác 79,9 triệu. | Conflict/variance; kiểm tra phí, khấu trừ hoặc lỗi trước điều chỉnh. |
| Sai đồng tiền | Nội bộ VND, đối tác USD. | Không match tự động; kiểm tra FX và tỷ giá. |
| Sai ngày giá trị | Nội bộ D, đối tác D+1. | Phân loại chênh lệch ngày; áp dụng lịch/cut-off, không kết luận thiếu tiền ngay. |
| Một lệnh nhiều dòng | Một lệnh 100 triệu bị tách thành 95 triệu và 5 triệu phí. | Tổng hợp theo reference và phân biệt tiền chuyển/phí. |
| Nhiều lệnh một dòng settlement | Nhiều lệnh được bù trừ thành net settlement. | Dùng file chi tiết phân bổ; không ghép bằng tổng tiền đơn thuần. |
| Gross/net trung gian | Gross 100 triệu, fee 1 triệu, reserve 2 triệu, net 97 triệu. | Đối chiếu đủ bốn thành phần; reserve không bị phân loại nhầm là phí. |
| Fee variance | Phí đối tác khác biểu phí/hợp đồng. | Đưa vào ngoại lệ phí; không tự thay đổi phí khách hàng. |
| Retry cùng giao dịch | TRF-101 đã quyết toán, cùng mã được gửi lại. | Tra cứu kết quả gốc; không ghi Nợ/Có hoặc thu phí lần hai. |
| Hai giao dịch độc lập | TRF-101 và TRF-102 có hai chỉ thị/mã riêng. | Đối chiếu và hạch toán riêng dù cùng số tiền/người nhận. |
| Cùng mã đổi nội dung | Retry nhưng thay số tiền hoặc tài khoản nhận. | Báo xung đột nội dung; không ghi đè bản gốc. |
| Sao kê nostro | Sao kê đầu kỳ, phát sinh Nợ/Có và cuối kỳ. | Số dư cuối khớp công thức và GL sau khi giải thích khoản đang đi đường. |
| Clearing còn tồn | TRF-102 chưa có kết quả cuối. | Phải trả clearing 80 triệu còn mở, có tuổi tồn đọng và người xử lý. |
| Đảo/hoàn | Đối tác gửi dòng return có reference giao dịch gốc. | Tạo bút toán hoàn/đảo phù hợp; không xóa bút toán ban đầu. |
| Đối tác gửi file trễ | File ngày D đến vào D+1. | Gắn kỳ dữ liệu/ngày giá trị D và thời điểm nhận D+1; không nhập nhầm ngày. |
| Đối tác gửi file rỗng | File có header nhưng không có chi tiết trong khi có control total khác 0. | Đưa vào lỗi; không coi là ngày không phát sinh. |
| Tải cao | Nhiều file, callback và retry cùng đến. | Không duplicate, không ghi một phía; p95/p99 theo SLA và số dư khớp. |
| Đối soát cuối ngày | Có settled, pending, returned và unmatched incoming. | TRF-101 settled; TRF-102 còn payable 80 triệu; TRF-103 refunded 50 triệu; ST-905 suspense 15 triệu; nostro giảm ròng 105 triệu; mọi ngoại lệ có người xử lý. |

Nghiệm thu chỉ đạt khi ngân hàng xác định đúng nguồn chuẩn cho từng sự kiện; kiểm tra được tính toàn vẹn của file/lô; liên kết chính xác mã nội bộ, mã đối tác và mã settlement; phân biệt Accepted với Settled và Credited; gross/net, phí, reserve, đồng tiền và ngày giá trị được đối chiếu riêng; giao dịch chưa rõ kết quả không bị coi là thành công; duplicate/retry không tạo bút toán thứ hai; hai chỉ thị độc lập được xử lý riêng; và mọi khoản clearing, nostro, suspense cùng chênh lệch đều có bằng chứng, người xử lý và kết quả đối soát cuối cùng.
