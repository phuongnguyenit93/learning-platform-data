# Kiểm tra hai lệnh hợp lệ cùng số tiền trên một tài khoản

Hai lệnh chuyển tiền có thể cùng được lập hợp lệ trên một tài khoản nguồn, cùng người thụ hưởng, cùng số tiền và cách nhau chỉ vài mili giây. Nếu khách hàng đã xác nhận riêng từng lệnh, mỗi lệnh có mã chỉ thị riêng và đều đáp ứng quyền, phê duyệt, số dư khả dụng và hạn mức, ngân hàng có thể phải thực hiện cả hai và ghi nợ hai lần. Ngược lại, nếu một chỉ thị duy nhất được gửi lại do timeout, các lần gửi lại phải trả về cùng kết quả của chỉ thị gốc và chỉ tạo một hiệu ứng tài chính.

Không thể phân biệt hai trường hợp chỉ bằng số tiền, tài khoản nguồn, người nhận hoặc khoảng cách thời gian. Ngân hàng phải kiểm tra định danh ý định thanh toán, bằng chứng xác nhận của khách hàng, Instruction ID, Request ID/idempotency key, lịch sử phê duyệt, reservation, bút toán và tham chiếu clearing. Đồng thời, hai lệnh độc lập phải cạnh tranh cùng một số dư và hạn mức được cập nhật; kiểm tra số dư riêng lẻ trên cùng một snapshot cũ có thể làm ngân hàng ghi nợ vượt khả năng chi trả.

Bài thực hành này dùng dữ liệu giả định để phân tích hồ sơ, lệnh giao dịch, approval, hold/reservation, ledger balance, available balance, limit, journal, clearing, settlement và EOD. Các ngưỡng, mức phí, cut-off và SLA trong bài chỉ là giả định của case, không phải chính sách chung của ngân hàng.

## 1. Mục tiêu nghiệp vụ và hai tình huống phải phân biệt

| Tình huống | Bản chất | Hiệu ứng tài chính đúng |
|---|---|---|
| A. Retry cùng một lệnh | Một chỉ thị đã được gửi nhưng kênh không nhận phản hồi; khách hàng hoặc kênh gửi lại cùng Instruction ID và idempotency key. | Một giao dịch, tối đa một reservation đang hiệu lực, một lần ghi nợ, một lần thu phí và một bộ bút toán. |
| B. Hai chỉ thị độc lập | Khách hàng xác nhận hai lần chuyển tiền riêng, có Instruction ID và idempotency key khác nhau, dù nội dung kinh tế giống nhau. | Hai giao dịch riêng; nếu từng lệnh qua kiểm tra và tổng tiền nằm trong nguồn khả dụng/hạn mức thì ghi nợ hai lần. |

Không được tự động coi hai lệnh là trùng vì cùng tài khoản nguồn, cùng người nhận, cùng số tiền và gần nhau về thời gian. Cũng không được tạo hai giao dịch chỉ vì cùng một chỉ thị xuất hiện qua hai message ID khác nhau.

## 2. Dữ liệu giả định của case

### 2.1. Khách hàng và tài khoản nguồn

| Thuộc tính | Dữ liệu giả định |
|---|---|
| Khách hàng | Công ty Minh An, CIF C-2208 |
| Tài khoản nguồn | A-001 |
| Đồng tiền | VND |
| Ngân hàng nhận | Ngân hàng Beta |
| Người thụ hưởng | Công ty Sao Việt, tài khoản B-009 tại Beta |
| Kênh | Corporate Internet Banking |
| Ngày nghiệp vụ | 15/12/2026, giờ Việt Nam |
| Cut-off chuyển liên ngân hàng trong case | 16:00 ngày làm việc |
| Điều kiện ngày giá trị | Lệnh đủ điều kiện và được ngân hàng nhận trước cut-off có ngày giá trị 15/12/2026; lệnh sau cut-off chuyển sang ngày làm việc kế tiếp 16/12/2026 |
| Phí chuyển tiền | 10.000 VND/lệnh, thu từ tài khoản A-001 khi lệnh được ghi nợ |
| Hạn mức mỗi lệnh | 80.000.000 VND tiền chuyển, chưa gồm phí |
| Hạn mức chuyển tiền còn lại trong ngày ở nhánh chính | 120.000.000 VND |
| Thấu chi | Không có |
| Phong tỏa/hold đã tồn tại | Hold thẻ 15.000.000 VND và block hợp lệ 5.000.000 VND |

Giả định phí 10.000 VND được thu riêng từ tài khoản nguồn, không nằm trong số tiền người thụ hưởng nhận. Case không có thuế hoặc phí khác. Phí chỉ được ghi nhận một lần khi lệnh được chấp nhận ghi nợ theo quy trình của case. Nếu lệnh bị từ chối trước ghi nợ thì không thu phí.

### 2.2. Hai chỉ thị độc lập có cùng nội dung kinh tế

| Trường | Lệnh T1 | Lệnh T2 |
|---|---|---|
| Instruction ID | INS-101 | INS-102 |
| Request ID | REQ-101 | REQ-102 |
| Idempotency key | IDEM-101 | IDEM-102 |
| Message ID đầu tiên | MSG-7001 | MSG-7002 |
| Transaction ID nếu được tiếp nhận | TRX-101 | TRX-102 |
| Tài khoản nguồn | A-001 | A-001 |
| Người thụ hưởng | Công ty Sao Việt, B-009 | Công ty Sao Việt, B-009 |
| Số tiền chuyển | 50.000.000 VND | 50.000.000 VND |
| Phí | 10.000 VND | 10.000 VND |
| Tổng cần ghi nợ | 50.010.000 VND | 50.010.000 VND |
| Nội dung | Thanh toán hóa đơn SV-221 | Thanh toán hóa đơn SV-221 |
| Xác nhận khách hàng | Xác nhận riêng lần thứ nhất | Xác nhận riêng lần thứ hai |

Hai chỉ thị có cùng số tiền, tài khoản, người nhận và nội dung tham chiếu. Chúng vẫn là hai ý định thanh toán độc lập vì khách hàng xác nhận riêng, có Instruction ID và idempotency key riêng, và có bằng chứng chấp thuận riêng. Case giả định khách hàng thực sự có nghĩa vụ thanh toán hai lần 50 triệu theo hai lần yêu cầu thanh toán riêng của nhà cung cấp; nội dung tham chiếu giống nhau do cùng một mã hợp đồng/hóa đơn khung.

## 3. Snapshot số dư và hạn mức của nhánh chính

Tại 10:00:00 ngày 15/12/2026, trước khi T1 và T2 được reserve:

| Chỉ tiêu | Số tiền |
|---|---:|
| Ledger balance A-001 | 100.000.000 |
| Hold thẻ đang hiệu lực | 15.000.000 |
| Block hợp lệ | 5.000.000 |
| Reservation của T1/T2 | 0 |
| Thấu chi khả dụng | 0 |
| Available balance | 80.000.000 |
| Hạn mức từng lệnh còn lại | 80.000.000/lệnh |
| Hạn mức chuyển tiền còn lại trong ngày | 120.000.000 |

Công thức trong case:

Available balance = Ledger balance - Holds - Blocks - Active reservations + Available overdraft.

Vì vậy:

100.000.000 - 15.000.000 - 5.000.000 - 0 + 0 = 80.000.000 VND.

Số tiền cần cam kết cho mỗi lệnh là 50.000.000 tiền chuyển + 10.000 phí = 50.010.000 VND. Mỗi lệnh riêng lẻ đều dưới available balance ban đầu và dưới hạn mức từng lệnh. Tuy nhiên tổng hai lệnh là 100.020.000 VND, lớn hơn available balance 80.000.000 VND.

## 4. Bộ bằng chứng để xác định một hay hai ý định thanh toán

Điều tra viên không được chỉ nhìn vào số tiền và người nhận. Phải tập hợp bằng chứng theo thứ tự từ ý định của khách hàng đến hiệu ứng tài chính.

| Bằng chứng | Dùng để xác định | Dấu hiệu cần kiểm tra |
|---|---|---|
| Instruction ID | Chỉ thị nghiệp vụ gốc | Cùng ID thường là cùng chỉ thị; khác ID cần xem có xác nhận riêng hay không. |
| Request ID | Yêu cầu gửi vào ngân hàng | Retry phải tham chiếu request gốc; request mới phải được liên kết với chỉ thị tương ứng. |
| Idempotency key | Nhận diện cùng ý định khi gửi lại | Cùng key và cùng payload phải trả kết quả cũ; cùng key nhưng payload khác phải báo conflict. |
| Customer confirmation/reference | Bằng chứng khách hàng xác nhận | Hai xác nhận riêng có thời điểm, nội dung, người dùng hoặc chữ ký điện tử riêng. |
| Authentication/session evidence | Người thực hiện và kênh | User ID, phiên đăng nhập, MFA, thiết bị hoặc chứng thư theo chính sách. |
| Beneficiary snapshot | Người nhận tại thời điểm xác nhận | Tên, số tài khoản, ngân hàng, đồng tiền và phiên bản danh bạ. |
| Server received timestamp/sequence | Thứ tự ngân hàng nhận | Dùng timestamp và sequence phía ngân hàng; không dựa riêng vào đồng hồ thiết bị khách hàng. |
| Approval record | Chấp thuận nghiệp vụ | Người duyệt, thời điểm, hạn mức, phiên bản nội dung và phạm vi duyệt. |
| Hold/reservation ID | Cam kết tiền | Mỗi chỉ thị độc lập có reservation riêng; retry cùng chỉ thị không tạo hold thứ hai. |
| Transaction ID | Giao dịch được ngân hàng tiếp nhận | Mỗi chỉ thị độc lập được thực hiện có Transaction ID riêng. |
| Journal ID | Hiệu ứng sổ cái | Đếm số bút toán ghi nợ/phí và kiểm tra không ghi nhận trùng. |
| Clearing reference | Thông điệp ra mạng lưới | Liên kết thông điệp thanh toán với Transaction ID gốc. |
| Settlement evidence | Kết quả quyết toán | Ngày, số tiền, ngân hàng đối tác và mã tham chiếu settlement. |
| Audit trail | Lịch sử toàn bộ hành động | Ai tạo, ai xác nhận, ai duyệt, ai sửa, retry lúc nào và kết quả nào. |

Message ID thường chỉ định danh một lần truyền thông điệp. Một chỉ thị có thể có nhiều message ID do retry. Vì vậy, message ID khác nhau không đủ để kết luận có hai lệnh độc lập.

## 5. Quy tắc phân loại: retry hay hai lệnh độc lập

| Tiêu chí | A. Retry cùng lệnh | B. Hai lệnh độc lập |
|---|---|---|
| Ý định khách hàng | Một lần chuyển tiền được gửi lại vì chưa nhận phản hồi. | Hai lần chuyển tiền riêng, mỗi lần được khách hàng xác nhận. |
| Instruction ID | Giống nhau | Khác nhau |
| Idempotency key | Giống nhau | Khác nhau |
| Request ID | Cùng request gốc hoặc request retry liên kết gốc | Hai request độc lập, mỗi request liên kết một chỉ thị |
| Customer confirmation | Một xác nhận gốc | Hai xác nhận riêng |
| Payload nghiệp vụ | Phải khớp với payload gốc | Có thể giống hệt nhau nhưng thuộc hai chỉ thị |
| Approval | Một bộ phê duyệt gắn với chỉ thị gốc | Mỗi lệnh có bộ phê duyệt/ủy quyền tương ứng |
| Reservation | Dùng trạng thái reservation gốc | Mỗi lệnh cần reservation riêng nếu chính sách reserve |
| Transaction ID | Một ID | Hai ID nếu cả hai được tiếp nhận |
| Journal/fee | Một lần ghi nợ và một lần thu phí | Hai lần ghi nợ và hai lần thu phí nếu cả hai được thực hiện |

Quy tắc xử lý:

- Cùng Instruction ID và cùng idempotency key, cùng payload: trả trạng thái của giao dịch gốc, không tạo hiệu ứng tài chính lần hai.
- Cùng idempotency key nhưng payload khác: từ chối với lỗi xung đột định danh; không âm thầm coi là lệnh mới hoặc ghi đè payload gốc.
- Khác Instruction ID và khác idempotency key, có hai xác nhận hợp lệ: xử lý như hai chỉ thị độc lập, sau đó kiểm tra số dư và hạn mức trên trạng thái mới nhất.
- Khác message ID nhưng cùng Instruction ID/idempotency key: xem là retry nếu bằng chứng chỉ thị gốc khớp.
- Cùng số tiền/tài khoản/người nhận/thời gian nhưng thiếu bằng chứng xác nhận độc lập: đưa vào kiểm tra bổ sung theo quy trình; không tự kết luận duplicate hoặc independent.

## 6. Vì sao không deduplicate chỉ theo số tiền, tài khoản, người nhận và thời gian

Các trường này mô tả nội dung kinh tế, không mô tả duy nhất ý định của khách hàng. Một doanh nghiệp có thể thanh toán nhiều hóa đơn cùng giá trị cho cùng một nhà cung cấp trong một ngày. Một khách hàng có thể gửi hai khoản thanh toán định kỳ cùng số tiền. Hai chỉ thị có thể cùng tham chiếu một hợp đồng nhưng là hai đợt thanh toán khác nhau.

Nếu ngân hàng tự gộp các giao dịch chỉ vì:

- cùng tài khoản nguồn;
- cùng người thụ hưởng;
- cùng số tiền và đồng tiền;
- nội dung tham chiếu giống nhau;
- được tạo trong một khoảng thời gian ngắn;

thì ngân hàng có thể bỏ sót một nghĩa vụ thanh toán hợp lệ, làm khách hàng bị ghi nợ thiếu hoặc nhà cung cấp không nhận đủ tiền. Cửa sổ thời gian cũng không phải khóa duy nhất: retry có thể đến sau vài phút, còn hai lệnh độc lập có thể đến cách nhau vài mili giây.

Ngược lại, nếu ngân hàng chỉ dựa vào message ID hoặc mỗi lần nhận HTTP request đều tạo giao dịch mới, retry có thể ghi nợ và thu phí hai lần. Khóa nhận diện phải gắn với ý định nghiệp vụ ổn định, không chỉ với lần truyền thông điệp.

## 7. Hồ sơ lệnh và trạng thái phê duyệt

Mỗi chỉ thị phải lưu snapshot nội dung đã được khách hàng xác nhận. Nếu khách hàng sửa số tiền, người nhận, tài khoản nguồn hoặc ngày thực hiện, đó là thay đổi nội dung trọng yếu và cần phiên bản/ủy quyền lại theo chính sách.

| Trường hồ sơ | Ý nghĩa |
|---|---|
| Instruction ID | Định danh chỉ thị khách hàng. |
| Account ID/Currency | Tài khoản nguồn và đồng tiền. |
| Beneficiary ID/snapshot | Người thụ hưởng và dữ liệu tại thời điểm xác nhận. |
| Amount/Fee/Total debit | Tiền chuyển, phí và tổng tiền cần ghi nợ. |
| Value date/requested execution date | Ngày khách hàng yêu cầu và ngày ngân hàng cam kết xử lý. |
| Purpose/reference | Mục đích và tham chiếu thanh toán. |
| Customer confirmation | Thời điểm, user, phương thức xác thực và nội dung được xác nhận. |
| Approval status | Chờ duyệt, đủ duyệt, bị từ chối hoặc hết hiệu lực. |
| Approval version | Phiên bản lệnh mà người duyệt đã xem. |
| Limit decision | Hạn mức từng lệnh, hạn mức ngày và kết quả kiểm tra. |
| Reservation ID | Mã giữ tiền nếu đã reserve. |
| Transaction/Journal/Clearing ID | Các mã liên kết sau khi thực hiện. |

Trong case, T1 và T2 có xác nhận riêng. Mỗi lệnh được phê duyệt riêng theo hạn mức người lập/người duyệt của khách hàng doanh nghiệp. Phê duyệt một lệnh không thay cho phê duyệt lệnh kia, dù dữ liệu hai lệnh giống nhau.

## 8. Thứ tự phê duyệt và kiểm tra cuối trước ghi nợ

Approval trả lời câu hỏi người có thẩm quyền đã chấp thuận chỉ thị chưa. Reservation/ghi nợ trả lời câu hỏi ngân hàng có cam kết tiền cho chỉ thị đó chưa. Hai sự kiện phải được theo dõi riêng.

Trình tự nghiệp vụ giả định trong case:

1. Nhận chỉ thị và kiểm tra Instruction ID/idempotency key.
2. Xác thực khách hàng, người lập và quyền sử dụng tài khoản.
3. Kiểm tra người thụ hưởng, đồng tiền, mục đích và dữ liệu lệnh.
4. Kiểm tra hạn mức từng lệnh và quyền phê duyệt.
5. Lấy approval cho đúng phiên bản chỉ thị.
6. Kiểm tra lại available balance, các hold hiện hữu và hạn mức ngày tại thời điểm cam kết.
7. Reserve tổng tiền cần ghi nợ và tiêu thụ phần hạn mức tương ứng trong cùng quyết định nghiệp vụ.
8. Chuyển lệnh sang trạng thái sẵn sàng thực hiện; ghi sổ và gửi clearing theo quy trình.

Nếu ngân hàng reserve trước approval, reservation phải có thời hạn và phải được giải phóng khi lệnh bị từ chối/hết hiệu lực. Nếu reserve sau approval, phải kiểm tra số dư/hạn mức lại vì một lệnh khác có thể đã dùng phần tiền đó trong lúc chờ duyệt.

## 9. Hold và reservation: phân biệt tiền bị giữ với tiền đã ghi nợ

| Trạng thái tiền | Ledger balance | Available balance | Có bút toán ghi nợ? |
|---|---|---|---|
| Chưa có hold | Không đổi | Không đổi | Không |
| Hold/reservation mới | Không đổi | Giảm | Thường chưa |
| Reservation được chuyển thành debit | Giảm theo bút toán | Không bị trừ reservation lần nữa | Có |
| Reservation được giải phóng trước ghi sổ | Không đổi | Tăng lại | Không |
| Debit đã ghi sổ rồi được return | Tăng theo bút toán return khi tiền được hoàn | Tăng theo số tiền thực ghi có và các hold khác | Có bút toán return riêng |

Không được đồng thời trừ reservation và debit đã thay thế reservation khỏi available balance. Khi ghi sổ, hold phải được tất toán/chuyển trạng thái đúng một lần.

## 10. Kiểm tra balance và limit phải được cam kết nhất quán

Hai lệnh có thể cùng đọc available balance 80 triệu ở thời điểm đầu. Nếu T1 và T2 cùng kiểm tra độc lập mà không tính phần tiền lệnh kia đã reserve, cả hai có thể được chấp nhận tổng 100,02 triệu dù chỉ có 80 triệu khả dụng.

Quy tắc nghiệp vụ bắt buộc:

- Mỗi tài khoản/đồng tiền có một trạng thái available balance nhất quán cho các kênh ghi nợ.
- Kiểm tra số dư, hold/reservation và hạn mức phải sử dụng trạng thái mới nhất tại thời điểm cam kết.
- Việc chấp nhận reservation và ghi nhận phần hạn mức đã dùng phải là một quyết định nguyên tử về nghiệp vụ: hoặc cả hai thành công, hoặc cả hai không phát sinh.
- Không cho hai chỉ thị cùng sử dụng một phần available balance hoặc một phần daily limit dựa trên cùng snapshot cũ.
- Nếu balance đủ nhưng limit không đủ, không giữ tiền một phần rồi mới báo vượt hạn mức.
- Nếu limit đủ nhưng balance không đủ, không tiêu thụ hạn mức như giao dịch đã thực hiện.
- Khi reservation chuyển thành debit, hạn mức phải chuyển từ phần đang giữ sang phần đã sử dụng theo chính sách; không tính hai lần.

Đây là yêu cầu về kết quả nghiệp vụ và tính đúng của số dư/hạn mức. Cách triển khai nội bộ có thể khác nhau, nhưng kết quả không được cho phép chi vượt nguồn tiền hoặc vượt hạn mức.

## 11. Timeline của hai chỉ thị độc lập trong nhánh thiếu số dư

Giả định T1 và T2 đều được gửi trước cut-off, mỗi lệnh 50 triệu và phí 10.000 VND. T1 được ngân hàng tiếp nhận hợp lệ trước T2 theo sequence phía ngân hàng.

| Thời điểm | Sự kiện | T1 | T2 | Available balance A-001 |
|---|---|---|---|---:|
| 10:00:00.000 | Snapshot ban đầu | Chưa gửi | Chưa gửi | 80.000.000 |
| 10:00:00.120 | Nhận MSG-7001 | INS-101/IDEM-101 | Chưa nhận | 80.000.000 |
| 10:00:00.125 | Nhận MSG-7002 | Đã nhận | INS-102/IDEM-102 | 80.000.000 |
| 10:00:00.180 | Xác thực và kiểm tra quyền | Hợp lệ | Hợp lệ | 80.000.000 |
| 10:00:00.250 | Approval | Đủ duyệt | Đủ duyệt | 80.000.000 |
| 10:00:00.300 | Cam kết T1 | Reserve 50.010.000 | Chờ kiểm tra trạng thái mới | 29.990.000 |
| 10:00:00.305 | Cam kết T2 | Đã reserve | Không đủ available balance | 29.990.000 |
| 10:00:00.450 | Ghi sổ T1 | Posted | Rejected: insufficient funds | 29.990.000 |
| 10:00:00.700 | Gửi clearing T1 | Sent/accepted theo phản hồi | Không gửi | 29.990.000 |

Hai chỉ thị đều hợp lệ về ý định, xác thực và approval. T2 bị từ chối ở bước cam kết tiền vì sau khi T1 reserve, available balance chỉ còn 29.990.000 VND, thấp hơn tổng cần ghi nợ 50.010.000 VND.

## 12. Bảng số dư trước và sau: nhánh một thành công, một bị từ chối

| Mốc | Ledger balance | Hold thẻ | Block | Reservation T1 | Reservation T2 | Available balance |
|---|---:|---:|---:|---:|---:|---:|
| Trước T1/T2 | 100.000.000 | 15.000.000 | 5.000.000 | 0 | 0 | 80.000.000 |
| Sau reserve T1 | 100.000.000 | 15.000.000 | 5.000.000 | 50.010.000 | 0 | 29.990.000 |
| Sau từ chối T2 | 100.000.000 | 15.000.000 | 5.000.000 | 50.010.000 | 0 | 29.990.000 |
| Sau ghi nợ T1, hold T1 được tất toán | 49.990.000 | 15.000.000 | 5.000.000 | 0 | 0 | 29.990.000 |

Kiểm tra:

- Ledger sau ghi nợ = 100.000.000 - 50.010.000 = 49.990.000 VND.
- Available sau ghi nợ = 49.990.000 - 15.000.000 - 5.000.000 = 29.990.000 VND.
- Reservation T1 bằng 0 sau khi được chuyển thành debit.
- T2 không có reservation và không có bút toán ghi nợ.

Không ghi nợ T2 rồi mới để số dư âm hoặc dựa vào việc tiền sẽ vào tài khoản sau đó. Nếu sản phẩm hỗ trợ hàng chờ, T2 chỉ được chờ mà không giữ tiền; phải kiểm tra lại khi có tiền vào và trước khi cam kết.

## 13. Nhánh cả hai lệnh độc lập thành công

Để chứng minh hai lệnh cùng số tiền có thể là hai khoản chi hợp lệ, xét một snapshot khác của cùng tài khoản với đủ tiền khả dụng.

Giả định ở nhánh này:

| Chỉ tiêu | Số tiền |
|---|---:|
| Ledger balance | 145.000.000 |
| Hold thẻ | 15.000.000 |
| Block | 5.000.000 |
| Available balance ban đầu | 125.000.000 |
| T1 tiền chuyển + phí | 60.010.000 |
| T2 tiền chuyển + phí | 60.010.000 |
| Tổng cần ghi nợ | 120.020.000 |
| Hạn mức từng lệnh | 70.000.000 tiền chuyển |
| Hạn mức ngày còn lại | 125.000.000 |

T1 và T2 vẫn có cùng người thụ hưởng và mỗi lệnh chuyển 60 triệu. Tổng cần ghi nợ 120,02 triệu nhỏ hơn available balance 125 triệu và hạn mức ngày 125 triệu. Hai lệnh có thể được reserve và ghi nợ riêng.

| Mốc | Ledger balance | Reservation T1 | Reservation T2 | Available balance |
|---|---:|---:|---:|---:|
| Ban đầu | 145.000.000 | 0 | 0 | 125.000.000 |
| T1 reserve | 145.000.000 | 60.010.000 | 0 | 64.990.000 |
| T2 reserve | 145.000.000 | 60.010.000 | 60.010.000 | 4.980.000 |
| T1/T2 posted, reservation tất toán | 24.980.000 | 0 | 0 | 4.980.000 |

Kiểm tra:

- Tổng ghi nợ = 60.010.000 + 60.010.000 = 120.020.000 VND.
- Ledger cuối = 145.000.000 - 120.020.000 = 24.980.000 VND.
- Available cuối = 24.980.000 - 15.000.000 - 5.000.000 = 4.980.000 VND.
- Tổng hạn mức ngày sử dụng = 120.020.000 VND nếu chính sách tính cả phí vào limit; nếu hạn mức chỉ tính principal, phần sử dụng là 120.000.000 VND. Case này giả định limit tính tổng debit gồm phí.

## 14. Nhánh một lệnh bị từ chối do hạn mức dù số dư còn đủ

Số dư và hạn mức là hai điều kiện riêng. Một lệnh có thể đủ available balance nhưng vượt daily limit còn lại.

Giả định:

| Chỉ tiêu | Số tiền |
|---|---:|
| Ledger balance | 160.000.000 |
| Hold và block hiện hữu | 25.000.000 |
| Available balance | 135.000.000 |
| Daily limit còn lại | 90.000.000 |
| T1 tổng cần ghi nợ | 50.010.000 |
| T2 tổng cần ghi nợ | 50.010.000 |

T1 reserve trước, daily limit còn 39.990.000 VND. Available balance sau reserve còn 84.990.000 VND. T2 có đủ tiền khả dụng để reserve 50.010.000 VND nhưng vượt daily limit còn lại 39.990.000 VND nên bị từ chối với lý do limit exceeded. Không được trả nhầm lỗi insufficient funds.

Nếu chính sách hạn mức tính principal mà không tính phí, phải dùng cùng định nghĩa đó cho cả hai lệnh và thông báo kết quả theo đúng chỉ tiêu. Case này giả định daily limit tính tổng debit bao gồm phí.

## 15. Nhánh A: cùng một lệnh được gửi lại nhiều lần

Giả định khách hàng tạo chỉ thị INS-201, Request ID REQ-201, idempotency key IDEM-201, chuyển 50 triệu và phí 10.000 VND. Ngân hàng tiếp nhận, reserve, ghi nợ và gửi clearing nhưng phản hồi đến kênh bị timeout.

| Thời điểm | Message ID | Instruction ID | Idempotency key | Kết quả |
|---|---|---|---|---|
| 11:00:00.100 | MSG-8101 | INS-201 | IDEM-201 | Nhận chỉ thị gốc |
| 11:00:00.300 | MSG-8102 | INS-201 | IDEM-201 | Retry do timeout; trả trạng thái đang xử lý |
| 11:00:01.000 | MSG-8103 | INS-201 | IDEM-201 | Retry tiếp; tra cứu Transaction ID gốc |
| 11:00:03.500 | MSG-8104 | INS-201 | IDEM-201 | Clearing xác nhận; trả trạng thái giao dịch gốc |

Kết quả đúng:

- Một Instruction ID: INS-201.
- Một idempotency key: IDEM-201.
- Một Transaction ID: TRX-201.
- Một reservation ID (nếu đã reserve).
- Một lần ghi nợ 50.010.000 VND.
- Một lần thu phí 10.000 VND.
- Một bộ journal cho giao dịch gốc.
- Nhiều message ID chỉ phản ánh các lần truyền lại.

Nếu retry đến trong khi giao dịch gốc đang UNKNOWN, ngân hàng trả UNKNOWN/PENDING của giao dịch gốc. Không tạo Transaction ID mới, không reserve lần hai và không gửi clearing lần hai.

## 16. Nhánh B: hai lệnh độc lập có nội dung giống hệt nhau

Giả định khách hàng tạo INS-101 và INS-102 riêng biệt, xác nhận mỗi lệnh một lần. Hai chỉ thị có idempotency key khác nhau, dù cùng tài khoản A-001, cùng B-009, cùng số tiền và cùng tham chiếu SV-221.

| Dấu hiệu | INS-101 | INS-102 |
|---|---|---|
| Confirmation event | CONF-101 | CONF-102 |
| User/session | U-CORP-8 / S-901 | U-CORP-8 / S-901 |
| MFA event | MFA-101 | MFA-102 |
| Instruction ID | INS-101 | INS-102 |
| Idempotency key | IDEM-101 | IDEM-102 |
| Approval record | APR-101 | APR-102 |
| Reservation ID | RSV-101 nếu đủ tiền | RSV-102 nếu đủ tiền |
| Transaction ID | TRX-101 nếu được thực hiện | TRX-102 nếu được thực hiện |

Hai lệnh vẫn độc lập dù cùng user/session. Một khách hàng doanh nghiệp có thể xác nhận hai giao dịch trong cùng phiên đăng nhập; bằng chứng là hai sự kiện xác nhận gắn với hai Instruction ID và hai payload đã ký/được xác thực. Nếu chỉ có một confirmation event mà xuất hiện hai Instruction ID, cần điều tra tính hợp lệ của việc tạo lệnh trước khi thực hiện.

### 16.1. Cả hai chỉ thị độc lập đều được gửi lại

Giả định INS-301 và INS-302 là hai chỉ thị riêng, mỗi lệnh chuyển 60 triệu và phí 10.000 VND. Mỗi lệnh bị timeout ở kênh sau khi ngân hàng đã tiếp nhận; khách hàng/kênh gửi lại đúng Instruction ID, idempotency key và payload của từng lệnh.

| Message ID | Instruction ID | Idempotency key | Ý nghĩa |
|---|---|---|---|
| MSG-8301 | INS-301 | IDEM-301 | Lần gửi đầu T1 |
| MSG-8302 | INS-302 | IDEM-302 | Lần gửi đầu T2 |
| MSG-8303 | INS-301 | IDEM-301 | Retry T1, trả trạng thái gốc |
| MSG-8304 | INS-302 | IDEM-302 | Retry T2, trả trạng thái gốc |

Nếu available balance ban đầu là 125 triệu như nhánh cả hai thành công, kết quả cuối vẫn là hai giao dịch: hai Transaction ID, hai reservation được tất toán, hai lần ghi nợ tổng 120.020.000 VND và hai lần thu phí tổng 20.000 VND. Bốn message không tạo bốn giao dịch. Mỗi chỉ thị có một hiệu ứng tài chính; hai chỉ thị độc lập tạo hai hiệu ứng tài chính.

Nếu INS-301 và INS-302 thực chất dùng cùng Instruction ID và cùng idempotency key, thì dù có bốn message cũng chỉ là một ý định thanh toán và chỉ được tạo một hiệu ứng tài chính.

## 17. Bút toán chuyển tiền liên ngân hàng và phí

Case giả định chuyển tiền ra ngân hàng Beta. Khi ghi nợ khách hàng và ghi nhận nghĩa vụ thanh toán ra ngoài, bút toán minh họa cho một lệnh 50 triệu, phí 10.000 VND:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng A-001 | 50.010.000 | 0 |
| Phải trả chuyển tiền liên ngân hàng/clearing payable | 0 | 50.000.000 |
| Thu nhập phí chuyển tiền | 0 | 10.000 |
| **Tổng** | **50.010.000** | **50.010.000** |

Khi settlement được xác nhận, bút toán thanh toán clearing principal:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả chuyển tiền liên ngân hàng/clearing payable | 50.000.000 | 0 |
| Nostro/tiền gửi thanh toán tại ngân hàng đại lý | 0 | 50.000.000 |
| **Tổng** | **50.000.000** | **50.000.000** |

Tên tài khoản GL cụ thể phụ thuộc sơ đồ kế toán của ngân hàng. Điều bắt buộc là mỗi lệnh có Journal ID, Transaction ID, Clearing Reference và số tiền Nợ/Có cân bằng. Không ghi nhận clearing settlement hai lần khi message settlement được gửi lại.

Nếu ngân hàng Beta trả tiền sau settlement, xử lý return theo một giao dịch/bút toán mới có tham chiếu giao dịch gốc. Không xóa bút toán gốc. Việc hoàn phí phụ thuộc biểu phí/hợp đồng; trong case này phí được giữ lại sau khi lệnh đã được thực hiện, trừ khi điều khoản sản phẩm quy định hoàn.

## 18. Bút toán tổng hợp của nhánh một thành công, một bị từ chối

Chỉ T1 được ghi nợ; T2 bị từ chối trước khi ghi sổ.

| Journal line | Tài khoản | Nợ | Có |
|---|---|---:|---:|
| J-101-1 | Tiền gửi thanh toán A-001 | 50.010.000 | 0 |
| J-101-2 | Clearing payable | 0 | 50.000.000 |
| J-101-3 | Thu nhập phí | 0 | 10.000 |
| **Tổng** |  | **50.010.000** | **50.010.000** |

T2 không có journal ghi nợ, không có fee posting và không có clearing reference. Nếu T2 được lưu là rejected, hồ sơ vẫn phải giữ Instruction ID, lý do từ chối, thời điểm kiểm tra balance và limit, cùng snapshot số dư đã dùng để ra quyết định.

## 19. Bút toán tổng hợp của nhánh cả hai lệnh thành công

Hai lệnh 60 triệu cùng người nhận được thực hiện độc lập:

| Lệnh | Nợ tài khoản A | Có clearing payable | Có thu nhập phí |
|---|---:|---:|---:|
| T1 | 60.010.000 | 60.000.000 | 10.000 |
| T2 | 60.010.000 | 60.000.000 | 10.000 |
| **Tổng** | **120.020.000** | **120.000.000** | **20.000** |

Tổng Nợ = tổng Có = 120.020.000 VND. Sau khi cả hai settlement:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Clearing payable | 120.000.000 | 0 |
| Nostro | 0 | 120.000.000 |
| **Tổng** | **120.000.000** | **120.000.000** |

Nếu chỉ có một settlement confirmation cho hai clearing reference, không được đánh dấu cả hai giao dịch settled. Phải đối chiếu từng reference, số tiền và ngày settlement.

## 20. Bút toán và số dư của nhánh retry

Trong nhánh retry INS-201, chỉ có một bộ bút toán:

| Chỉ tiêu | Giá trị |
|---|---:|
| Số lần nhận message | 4 |
| Số Instruction ID duy nhất | 1 |
| Số idempotency key duy nhất | 1 |
| Số Transaction ID | 1 |
| Số lần ghi nợ | 1 |
| Principal chuyển | 50.000.000 |
| Phí | 10.000 |
| Tổng ghi nợ | 50.010.000 |
| Journal debit total | 50.010.000 |
| Journal credit total | 50.010.000 |

Nếu mỗi message retry tạo một journal, ngân hàng sẽ ghi nợ 200.040.000 VND và thu phí 40.000 VND dù khách hàng chỉ xác nhận một lần. Đây là lỗi nhân bản hiệu ứng tài chính. Số lần truyền message không được dùng thay số lượng chỉ thị/giao dịch khi lập báo cáo EOD.

## 21. Clearing, settlement và trạng thái giao dịch

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Draft | Chưa gửi chỉ thị | Cho phép sửa/hủy theo quyền. |
| Submitted | Ngân hàng đã nhận chỉ thị | Kiểm tra ID, xác thực, nội dung và quyền. |
| Pending approval | Chờ phê duyệt | Chưa coi là đủ điều kiện thực hiện. |
| Approved | Đã đủ phê duyệt | Kiểm tra lại balance/limit và reserve. |
| Reserved | Tiền đã được dành cho lệnh | Không cấp cùng phần tiền cho lệnh khác. |
| Posted | Đã ghi sổ Nợ/Có | Giữ Journal ID và cập nhật ledger. |
| Sent to clearing | Thông điệp đã gửi mạng lưới | Theo dõi ACK/clearing status. |
| Clearing accepted | Clearing chấp nhận | Chờ settlement theo lịch mạng lưới. |
| Settled | Nghĩa vụ đã quyết toán | Đối chiếu settlement reference và Nostro. |
| Rejected | Bị từ chối ở một bước xác định | Không có hiệu ứng tiền nếu chưa posted; giải phóng hold theo trạng thái. |
| Returned | Tiền được trả về theo thông điệp/kết quả hợp lệ | Ghi bút toán return và cập nhật số dư. |
| Unknown | Chưa xác định kết quả cuối | Tra soát bằng mã gốc; không gửi lệnh mới mù. |

Trạng thái customer-facing có thể gộp một số trạng thái kỹ thuật, nhưng phải không gây hiểu nhầm rằng tiền đã đến người nhận khi mới chỉ gửi clearing hoặc mới được chấp nhận.

## 22. Ngày giá trị, cut-off và ngày hạch toán

Case giả định cut-off chuyển liên ngân hàng là 16:00 ngày làm việc:

| Thời điểm nhận hợp lệ | Ngày giá trị dự kiến | Lưu ý |
|---|---|---|
| 15/12/2026 lúc 15:59:59 | 15/12/2026 | Nếu đủ điều kiện, được chấp nhận và lịch clearing còn hiệu lực. |
| 15/12/2026 lúc 16:00:01 | 16/12/2026 | Chuyển sang ngày làm việc kế tiếp theo giả định case. |
| Nhận trước cut-off nhưng thiếu approval | Chưa chốt cho đến khi đủ điều kiện | Không lấy timestamp tạo lệnh làm bằng chứng chắc chắn cùng ngày. |
| Clearing bị trì hoãn sau khi đã nhận hợp lệ | Theo quy tắc sản phẩm/mạng lưới | Lưu requested date, posting date, value date và settlement date riêng. |

Ngày hạch toán có thể là ngày ngân hàng ghi sổ; ngày giá trị phản ánh ngày hiệu lực theo điều khoản; ngày settlement là ngày nghĩa vụ giữa các ngân hàng được quyết toán. Không tự thay đổi ngày giá trị chỉ để khớp báo cáo. Nếu ngày giá trị thay đổi do cut-off hoặc clearing, phải lưu nguyên nhân và thông báo theo quy định dịch vụ.

## 23. Nhánh UNKNOWN sau timeout

Giả định T1 đã reserve 50.010.000 VND và gửi thông điệp clearing, nhưng kênh không nhận được ACK. Giao dịch đang UNKNOWN.

### 23.1. Khi chưa có bút toán ghi nợ

| Chỉ tiêu | Trước T1 | Khi T1 UNKNOWN và reservation còn hiệu lực |
|---|---:|---:|
| Ledger balance | 100.000.000 | 100.000.000 |
| Hold thẻ | 15.000.000 | 15.000.000 |
| Block | 5.000.000 | 5.000.000 |
| Reservation T1 | 0 | 50.010.000 |
| Available balance | 80.000.000 | 29.990.000 |

T2 độc lập không được sử dụng 50.010.000 đã reserve cho T1. Nếu T2 cũng cần 50.010.000, T2 thiếu available balance tại thời điểm xét.

### 23.2. Khi bút toán đã ghi nhưng clearing chưa có kết quả

| Chỉ tiêu | Giá trị |
|---|---:|
| Ledger balance | 49.990.000 |
| Hold thẻ | 15.000.000 |
| Block | 5.000.000 |
| Reservation T1 | 0 (đã chuyển thành debit) |
| Available balance | 29.990.000 |
| Trạng thái thanh toán | UNKNOWN/PENDING clearing |

Không giải phóng reservation T1 vì reservation đã chuyển thành debit. Không tạo debit thứ hai. Phải truy vấn trạng thái clearing theo reference gốc.

## 24. Quy trình tra soát UNKNOWN, không gửi lại mù

1. Tra cứu Instruction ID, Request ID và idempotency key gốc.
2. Xác định có Transaction ID hay chưa.
3. Kiểm tra Reservation ID/hold đang hiệu lực hay đã chuyển thành debit.
4. Kiểm tra Journal ID, tổng Nợ/Có và ngày hạch toán.
5. Kiểm tra Clearing Reference, message status và phản hồi của mạng lưới.
6. Đối chiếu settlement file/statement/Nostro khi đã đến thời điểm đối soát.
7. Nếu clearing xác nhận đã chấp nhận/settled, cập nhật trạng thái giao dịch gốc; không tạo lệnh mới.
8. Nếu clearing xác nhận rejected/cancelled và không có bút toán/tiền đã đi, xử lý giải phóng reservation hoặc bút toán hoàn phù hợp.
9. Nếu đối tác chưa trả kết quả, giữ UNKNOWN, gán owner tra soát và mốc xử lý tiếp theo.
10. Chỉ cho phép khách hàng tạo một chỉ thị mới khi đã giải thích trạng thái lệnh cũ và khách hàng xác nhận đó là ý định mới.

Timeout là sự kiện kỹ thuật của kênh, không phải bằng chứng giao dịch thất bại. Không giải phóng hold chỉ vì hết thời gian chờ phản hồi. Không tạo idempotency key mới cho cùng một ý định để “thử lại”.

## 25. Trường hợp lệnh bị từ chối trước và sau ghi sổ

| Thời điểm từ chối | Xử lý tiền | Journal |
|---|---|---|
| Trước reservation | Không giữ tiền, không ghi nợ, không thu phí | Không có debit journal |
| Sau reservation, trước posting | Giải phóng reservation đúng một lần | Không ghi bút toán ghi có giả nếu chưa từng ghi nợ |
| Sau posting, trước clearing | Không chỉ đổi trạng thái thành rejected; phải xác định bút toán và khả năng hủy | Dùng reversal/adjustment có tham chiếu nếu được phép |
| Sau settlement, ngân hàng nhận trả tiền | Ghi nhận return khi tiền thực về/được xác nhận theo quy tắc | Bút toán return riêng liên kết giao dịch gốc |

Nếu T2 bị từ chối do thiếu tiền, không phát sinh phí theo giả định case. Nếu T1 đã ghi nợ rồi bị return, phí được xử lý theo điều khoản; không tự hoàn phí hoặc thu phí lần hai.

## 26. Đối soát EOD: số lượng message, instruction và transaction

EOD phải báo cáo riêng số lần truyền thông điệp, số chỉ thị nghiệp vụ, số giao dịch được tạo và số bút toán. Nếu gộp tất cả thành “số giao dịch”, retry có thể làm sai số lượng và tổng tiền.

| Chỉ tiêu EOD | Nhánh một thành công, một bị từ chối | Nhánh cả hai thành công | Retry cùng một lệnh | Hai lệnh độc lập, mỗi lệnh retry |
|---|---:|---:|---:|---:|
| Message count | 2 | 2 | 4 | 4 |
| Unique Instruction count | 2 | 2 | 1 | 2 |
| Transaction count | 1 | 2 | 1 | 2 |
| Settled count | 1 hoặc pending nếu clearing chưa xong | 2 hoặc pending theo từng clearing ref | 1 hoặc pending theo giao dịch gốc | 2 hoặc pending theo từng giao dịch gốc |
| Rejected count | 1 | 0 | 0 | 0 |
| Principal posted | 50.000.000 | 120.000.000 | 50.000.000 | 120.000.000 |
| Fee posted | 10.000 | 20.000 | 10.000 | 20.000 |
| Total debit | 50.010.000 | 120.020.000 | 50.010.000 | 120.020.000 |
| Duplicate financial effect | 0 | 0 | 0 | 0 |

Các số settled chỉ được tăng khi có trạng thái settlement theo định nghĩa case. Nếu clearing chưa hoàn tất vào thời điểm EOD, báo pending/unknown riêng; không gộp pending vào settled.

## 27. Đối soát số dư và bút toán cuối ngày

Với nhánh một thành công, một bị từ chối:

| Khoản mục | Số tiền |
|---|---:|
| Ledger đầu ngày/snapshot trước giao dịch | 100.000.000 |
| Tổng debit T1 | 50.010.000 |
| Debit T2 | 0 |
| Ledger sau giao dịch | 49.990.000 |
| Hold thẻ còn lại | 15.000.000 |
| Block còn lại | 5.000.000 |
| Reservation T1/T2 cuối ngày sau posting | 0 |
| Available cuối ngày | 29.990.000 |

Kiểm tra journal:

- Tổng Nợ T1 = 50.010.000 VND.
- Tổng Có T1 = 50.000.000 clearing + 10.000 phí = 50.010.000 VND.
- T2 bị từ chối nên không có journal debit, fee hoặc clearing payable.
- Clearing settlement chỉ được ghi nhận theo reference và số tiền đã quyết toán.

Với nhánh cả hai thành công:

- Ledger đầu = 145.000.000 VND.
- Tổng debit = 120.020.000 VND.
- Ledger cuối = 24.980.000 VND.
- Hold + block còn lại = 20.000.000 VND.
- Available cuối = 4.980.000 VND.
- Tổng clearing payable principal = 120.000.000 VND; tổng fee income = 20.000 VND.

## 28. Câu hỏi luyện tập

### Câu 1

Khách hàng gửi MSG-1 và MSG-2. Cả hai có Instruction ID INS-77, idempotency key IDEM-77, cùng payload và cùng tài khoản/người nhận/số tiền. Có bao nhiêu ý định thanh toán?

### Câu 2

Khách hàng tạo INS-81 và INS-82, idempotency key khác nhau, mỗi lệnh có confirmation event và approval riêng. Cả hai cùng chuyển 30 triệu đến cùng người nhận trong vòng 100 ms. Có được gộp thành một giao dịch vì dữ liệu giống nhau không?

### Câu 3

Ledger balance 100 triệu, hold 15 triệu, block 5 triệu, không có thấu chi. T1 và T2 mỗi lệnh cần ghi nợ 50,01 triệu. Nếu T1 reserve trước, available balance sau T1 là bao nhiêu và T2 có đủ tiền không?

### Câu 4

Ledger 145 triệu, hold 15 triệu, block 5 triệu. Hai lệnh độc lập mỗi lệnh ghi nợ 60,01 triệu. Tổng hạn mức ngày còn 125 triệu. Nếu mọi điều kiện khác đều đạt, cả hai có thể thực hiện không? Tính available cuối.

### Câu 5

Available balance còn 84,99 triệu sau T1. Daily limit còn 39,99 triệu. T2 cần ghi nợ 50,01 triệu. Lý do từ chối đúng là gì?

### Câu 6

T1 đã ghi nợ và gửi clearing nhưng kênh timeout. Khách hàng bấm chuyển lại bằng cùng Instruction ID và idempotency key. Ngân hàng phải làm gì?

### Câu 7

Cùng idempotency key IDEM-91 xuất hiện lần thứ hai nhưng số tiền thay đổi từ 20 triệu thành 25 triệu. Có được coi là lệnh mới không?

### Câu 8

T1 đã reserve 50,01 triệu nhưng clearing UNKNOWN. T2 là chỉ thị độc lập 50,01 triệu. Ngân hàng có được giải phóng hold T1 để cho T2 chạy không?

### Câu 9

Một lệnh được ghi nợ 50,01 triệu, gồm 50 triệu principal và 10.000 phí. Clearing settlement chỉ xác nhận principal 50 triệu. Có thể ghi settlement 50,01 triệu không?

### Câu 10

Hai lệnh độc lập cùng được gửi trước cut-off nhưng một lệnh chưa được phê duyệt cho đến sau cut-off. Có thể mặc định cả hai có cùng ngày giá trị không?

## 29. Đáp án và giải thích

| Câu | Đáp án | Giải thích |
|---|---|---|
| 1 | Một ý định thanh toán | Cùng Instruction ID, idempotency key và payload là retry. Message ID khác nhau không tạo giao dịch mới. |
| 2 | Không | Hai confirmation event, hai Instruction ID và hai key riêng chứng minh hai ý định. Vẫn phải kiểm tra balance/limit để quyết định thực hiện. |
| 3 | 29,99 triệu; T2 thiếu tiền | 100 - 15 - 5 - 50,01 = 29,99 triệu. T2 cần 50,01 triệu. |
| 4 | Có | Available đầu 125 triệu; tổng debit 120,02 triệu; available cuối 4,98 triệu. |
| 5 | Vượt daily limit | Available 84,99 triệu lớn hơn 50,01 triệu, nhưng daily limit còn 39,99 triệu. |
| 6 | Tra cứu trạng thái gốc và trả kết quả cũ | Không tạo Transaction ID, journal, reservation hoặc phí lần hai. |
| 7 | Không | Cùng key nhưng payload khác là idempotency conflict; từ chối và điều tra, không ghi đè payload. |
| 8 | Không | UNKNOWN không chứng minh T1 thất bại. Giữ reservation hoặc debit theo trạng thái; tra cứu clearing trước khi giải phóng. |
| 9 | Không | Clearing principal là 50 triệu; 10.000 phí là khoản thu riêng, không phải tiền settlement chuyển cho người nhận. |
| 10 | Không | Ngày giá trị phụ thuộc thời điểm đủ điều kiện, approval, cut-off và lịch clearing theo chính sách. |

### Giải thích thêm cho câu 3 và câu 4

Câu 3:

Available ban đầu = 100.000.000 - 15.000.000 - 5.000.000 = 80.000.000 VND.

Sau T1 reserve = 80.000.000 - 50.010.000 = 29.990.000 VND.

T2 cần 50.010.000 VND nên bị từ chối do insufficient available balance.

Câu 4:

Available ban đầu = 145.000.000 - 15.000.000 - 5.000.000 = 125.000.000 VND.

Tổng hai lệnh = 60.010.000 × 2 = 120.020.000 VND.

Available cuối = 125.000.000 - 120.020.000 = 4.980.000 VND.

Ledger cuối = 145.000.000 - 120.020.000 = 24.980.000 VND; trừ hold/block còn 20 triệu thì available còn 4,98 triệu.

## 30. Bộ tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây là điều kiện có thể kiểm thử. Mỗi tiêu chí phải có dữ liệu đầu vào, trạng thái mong đợi, số tiền mong đợi và bằng chứng đối chiếu.

| Mã | Điều kiện kiểm tra | Kết quả được chấp nhận |
|---|---|---|
| AC-01 | Gửi một chỉ thị có Instruction ID và idempotency key mới. | Tạo một chỉ thị gốc; lưu payload và confirmation evidence. |
| AC-02 | Gửi lại cùng Instruction ID, idempotency key và payload bằng message ID mới. | Trả trạng thái giao dịch gốc; không tạo Transaction ID thứ hai. |
| AC-03 | Retry cùng key sau khi giao dịch đã posted. | Không ghi nợ, thu phí hoặc gửi clearing lần hai. |
| AC-04 | Retry cùng key khi giao dịch đang UNKNOWN. | Trả UNKNOWN/PENDING của giao dịch gốc; không mở lệnh mới. |
| AC-05 | Cùng idempotency key nhưng payload khác. | Trả conflict; không thay payload gốc và không phát sinh hiệu ứng tài chính. |
| AC-06 | Hai Instruction ID và hai idempotency key khác nhau, mỗi lệnh có xác nhận riêng. | Lưu hai chỉ thị độc lập, kể cả khi amount/account/beneficiary giống nhau. |
| AC-07 | Hai lệnh cùng amount/account/beneficiary/time window nhưng có bằng chứng xác nhận riêng. | Không deduplicate chỉ theo các trường kinh tế hoặc thời gian. |
| AC-08 | Hai message ID khác nhau nhưng cùng Instruction ID/key. | Phân loại là retry nếu payload khớp. |
| AC-09 | Chỉ có một confirmation event nhưng xuất hiện hai Instruction ID. | Chuyển kiểm tra bổ sung; không tự coi hai lệnh đã được khách hàng xác nhận. |
| AC-10 | Mỗi lệnh có approval riêng. | Approval tham chiếu đúng Instruction ID và phiên bản payload. |
| AC-11 | Một lệnh thay đổi số tiền sau approval. | Lượt duyệt cũ mất hiệu lực với trường trọng yếu; yêu cầu duyệt lại theo quy tắc. |
| AC-12 | Người lập/duyệt vượt quyền hoặc hạn mức. | Từ chối approval và lưu đúng mã lý do. |
| AC-13 | Ledger 100m, hold 15m, block 5m, chưa có reservation. | Available balance bằng 80m. |
| AC-14 | T1 reserve 50,01m trên snapshot AC-13. | Ledger không đổi; available còn 29,99m. |
| AC-15 | T2 độc lập cần 50,01m sau AC-14. | Từ chối insufficient funds; không tạo reservation hoặc journal debit. |
| AC-16 | Hai lệnh mỗi lệnh 60,01m trên available 125m. | Cả hai có thể reserve; available còn 4,98m. |
| AC-17 | Hai lệnh cùng đọc snapshot cũ nhưng tổng reserve vượt available. | Chỉ lệnh cam kết trước được reserve; lệnh sau dùng số dư mới và bị từ chối/chờ. |
| AC-18 | Balance đủ nhưng daily limit không đủ. | Từ chối do limit exceeded, không báo insufficient funds. |
| AC-19 | Limit đủ nhưng available balance không đủ. | Từ chối do insufficient funds, không tiêu thụ hạn mức như giao dịch hoàn tất. |
| AC-20 | Kiểm tra balance và limit cho cùng một lệnh. | Reservation và phần limit được giữ cùng thành công hoặc cùng thất bại. |
| AC-21 | Hai kênh cùng ghi nợ một tài khoản/đồng tiền. | Cùng thấy hold/reservation/ledger mới nhất; không dùng hai snapshot độc lập để chi vượt. |
| AC-22 | Reservation chuyển thành debit. | Reservation được tất toán; available không trừ hold và debit hai lần. |
| AC-23 | Lệnh bị từ chối trước reserve. | Không có hold, debit, fee hoặc clearing instruction. |
| AC-24 | Lệnh bị từ chối sau reserve nhưng trước posting. | Giải phóng reservation đúng một lần; ledger không đổi. |
| AC-25 | Timeout sau khi đã reserve. | Không tự giải phóng hold; tra cứu trạng thái gốc trước khi xử lý tiếp. |
| AC-26 | Timeout sau khi đã posted. | Giữ debit và journal gốc; retry không tạo debit mới. |
| AC-27 | Clearing UNKNOWN. | Không tạo lệnh mới bằng idempotency key khác cho cùng ý định; có owner tra soát. |
| AC-28 | Clearing xác nhận settled. | Cập nhật settled cho đúng Transaction ID/Clearing Reference. |
| AC-29 | Clearing trả reject trước posting. | Không ghi nợ/thu phí; giải phóng reservation nếu có. |
| AC-30 | Clearing trả return sau settlement. | Tạo bút toán return có tham chiếu giao dịch gốc; không xóa journal cũ. |
| AC-31 | Tính phí hai lệnh độc lập đều thành công. | Thu hai phí riêng, mỗi phí 10.000 VND theo case. |
| AC-32 | Retry cùng một lệnh nhiều lần. | Chỉ thu một phí 10.000 VND theo case. |
| AC-33 | Lệnh bị từ chối trước ghi nợ. | Không thu phí theo giả định case. |
| AC-34 | Ghi journal một lệnh 50m và phí 10k. | Tổng Nợ 50,01m bằng tổng Có 50m clearing + 10k fee. |
| AC-35 | Settlement principal 50m. | Journal settlement Nợ clearing 50m/Có Nostro 50m; không settle phí vào clearing. |
| AC-36 | Hai lệnh độc lập cùng thành công, mỗi lệnh 60,01m debit. | Tổng debit 120,02m; tổng clearing principal 120m; tổng fee 20k; Nợ = Có. |
| AC-37 | Ngày nhận trước cut-off và đủ điều kiện. | Gán value date theo giả định case 15/12/2026; lưu timestamp và timezone. |
| AC-38 | Ngày nhận sau cut-off. | Gán value date ngày làm việc tiếp theo theo giả định case; không dùng ngày tạo trên thiết bị. |
| AC-39 | Approval hoàn tất sau cut-off. | Không mặc định giữ value date trong ngày; áp dụng quy tắc ngày hiệu lực đã công bố. |
| AC-40 | Đối soát EOD nhánh một success/một reject. | Unique instructions=2, transactions=1, settled/pending=1, rejected=1, debit=50,01m. |
| AC-41 | Đối soát EOD nhánh hai success. | Unique instructions=2, transactions=2, debit=120,02m, clearing principal=120m, fee=20k. |
| AC-42 | Đối soát EOD nhánh retry bốn messages. | Message count=4, unique instructions=1, transactions=1, debit=50,01m, fee=10k. |
| AC-43 | Đối soát ledger và available sau nhánh một success. | Ledger=49,99m; hold=15m; block=5m; available=29,99m. |
| AC-44 | Đối soát ledger và available sau nhánh hai success. | Ledger=24,98m; hold=15m; block=5m; available=4,98m. |
| AC-45 | Đối soát journal với clearing/settlement. | Mỗi Transaction ID có journal cân và clearing reference/settlement status riêng. |
| AC-46 | Kiểm tra p95 của quyết định balance/limit/reserve ở giờ cao điểm. | Không vượt 500 ms theo SLA giả định của case. |
| AC-47 | Kiểm tra p99 của quyết định balance/limit/reserve ở giờ cao điểm. | Không vượt 1.500 ms theo SLA giả định của case. |
| AC-48 | Tải đồng thời 10.000 yêu cầu/phút trên nhiều tài khoản, có nhóm lệnh cùng một tài khoản. | Không có overspend, reservation trùng, limit overshoot hoặc debit lặp; các yêu cầu chậm có trạng thái pending/unknown. |
| AC-49 | Giao dịch vượt ngưỡng SLA nhưng kết quả chưa rõ. | Không trả failed nếu chưa có bằng chứng thất bại; cho phép truy vấn bằng mã gốc. |
| AC-50 | Khách hàng tra cứu lịch sử. | Hiển thị hai giao dịch riêng nếu hai chỉ thị độc lập đã thực hiện; hiển thị một giao dịch với trạng thái gốc nếu chỉ retry. |
| AC-51 | Kiểm tra audit trail. | Lưu confirmation, Instruction ID, idempotency key, approvals, reservation, journal, clearing và settlement reference. |
| AC-52 | Đóng ngoại lệ UNKNOWN. | Chỉ đóng khi có bằng chứng trạng thái cuối, số dư, journal và clearing khớp; có người chịu trách nhiệm. |
| AC-53 | Hai chỉ thị độc lập, mỗi chỉ thị được gửi lại một lần bằng cùng key/payload của chính nó. | Bốn message tạo hai unique Instruction ID, hai Transaction ID, hai lần ghi nợ và hai lần thu phí; không tạo hiệu ứng thứ ba hoặc thứ tư. |

## 31. SLA và tính đúng số dư trong giờ cao điểm

Các mức sau là mục tiêu giả định cho bài tập, không phải SLA chung của ngân hàng:

| Chỉ tiêu | Mục tiêu giả định |
|---|---|
| Kiểm tra balance/limit/reserve p95 | ≤ 500 ms |
| Kiểm tra balance/limit/reserve p99 | ≤ 1.500 ms |
| Phản hồi tiếp nhận lệnh p95 | ≤ 1.000 ms |
| Phản hồi tiếp nhận lệnh p99 | ≤ 3.000 ms |
| Tỷ lệ quyết định balance/limit có kết quả xác định trong SLA | ≥ 99,9% trong cửa sổ đo giả định |
| Sai lệch overspend do cạnh tranh đồng thời | 0 |
| Debit trùng do retry cùng idempotency key | 0 |
| Reservation trùng cho cùng ý định | 0 |
| Journal không cân | 0 |

Trong giờ cao điểm, nếu không thể trả kết quả cuối trong SLA, kênh phải trả PENDING/UNKNOWN kèm mã tra cứu. Không được đổi timeout thành failed khi ngân hàng chưa xác định trạng thái. Không được mở lại available balance khi lệnh có thể đã reserve hoặc posted.

Các bất biến phải luôn đúng:

- Tổng reservation đang hiệu lực + debit đã cam kết chưa được thay thế không vượt nguồn tiền được phép.
- Tổng limit đang giữ + limit đã sử dụng không vượt hạn mức còn lại theo cách tính đã công bố.
- Mỗi Instruction ID/idempotency key chỉ tạo tối đa một hiệu ứng tài chính cho cùng ý định.
- Hai Instruction ID/idempotency key độc lập có thể tạo hai hiệu ứng tài chính nếu từng lệnh được chấp thuận.
- Một reservation chỉ được chuyển thành debit hoặc được giải phóng một lần.
- Mỗi debit có journal cân, liên kết đúng Transaction ID và clearing reference.
- Available balance sau mỗi quyết định phản ánh ledger, holds, blocks, reservations và overdraft theo cùng một snapshot.

## 32. Checklist xử lý cho vận hành và đối soát

Trước khi kết luận hai giao dịch là trùng hay độc lập, kiểm tra lần lượt:

1. Có bao nhiêu Instruction ID duy nhất?
2. Có bao nhiêu idempotency key duy nhất?
3. Mỗi chỉ thị có confirmation event riêng không?
4. Payload của retry có khớp payload gốc không?
5. Có cùng Request ID gốc hoặc liên kết retry không?
6. Approval gắn với chỉ thị/phiên bản nào?
7. Có bao nhiêu Reservation ID và reservation nào còn hiệu lực?
8. Available balance tại thời điểm từng lệnh cam kết là bao nhiêu?
9. Hạn mức từng lệnh và daily limit còn lại trước/sau từng lệnh là bao nhiêu?
10. Có bao nhiêu Transaction ID và Journal ID?
11. Tổng Nợ/Có và phí có cân không?
12. Clearing reference và settlement evidence có khớp từng lệnh không?
13. Ngày hạch toán, ngày giá trị và ngày settlement có nhất quán không?
14. EOD phân biệt message count, instruction count, transaction count và settled count chưa?
15. Giao dịch UNKNOWN đã có owner và bước tra soát tiếp theo chưa?

Không đóng vụ việc chỉ dựa trên việc hai dòng có cùng số tiền hoặc cùng người thụ hưởng. Kết luận phải dựa trên định danh chỉ thị, bằng chứng khách hàng, hiệu ứng số dư, bút toán và trạng thái thanh toán.

## 33. Kết luận nghiệp vụ của case

Ở nhánh A, một chỉ thị được gửi lại nhiều lần vẫn chỉ là một ý định thanh toán. Cùng Instruction ID và idempotency key với payload khớp phải trả trạng thái gốc; chỉ một reservation, một lần ghi nợ, một lần thu phí và một bộ journal được phép phát sinh.

Ở nhánh B, hai chỉ thị có ID và idempotency key khác nhau, được khách hàng xác nhận riêng, là hai ý định độc lập dù cùng tài khoản nguồn, cùng người nhận, cùng số tiền, cùng nội dung tham chiếu và gần nhau về thời gian. Nếu available balance và limit đủ sau khi tính lệnh trước, cả hai có thể được thực hiện và ghi nợ hai lần. Nếu lệnh trước dùng hết phần tiền hoặc hạn mức còn lại, lệnh sau phải bị từ chối/chờ theo chính sách với đúng lý do.

Không deduplicate theo dấu hiệu kinh tế giống nhau; không nhân đôi hiệu ứng do retry. Quyết định phải dựa trên bằng chứng ý định, kiểm tra balance/limit được cam kết nhất quán, reservation, journal và clearing/settlement. Khi UNKNOWN, tra cứu giao dịch gốc và không gửi lại mù. EOD phải chứng minh được số chỉ thị, số lần retry, số giao dịch, tổng tiền, phí, số dư và bút toán khớp nhau.
