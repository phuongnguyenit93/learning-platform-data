# Thực hành nghiệm thu ngày chi lương có tải lớn và phản hồi chậm

Ngày chi lương thường tạo ra một đợt giao dịch tập trung: doanh nghiệp gửi tệp có hàng nghìn người nhận, nhiều dòng cùng trừ trên một tài khoản nguồn, các lệnh phải qua phê duyệt và kiểm soát, sau đó được chuyển qua hệ thống thanh toán. Trong cùng khoảng thời gian, khách hàng vẫn có thể chuyển tiền, rút tiền hoặc sử dụng hạn mức khác. Phản hồi từ ngân hàng nhận hoặc mạng thanh toán có thể chậm, đến không theo thứ tự hoặc mất kết nối sau khi lệnh đã được tiếp nhận.

Nghiệm thu tải cao phải chứng minh được bốn điều:

1. Ngân hàng xử lý được khối lượng lệnh trong cửa sổ thời gian đã cam kết và cung cấp trạng thái có ý nghĩa cho doanh nghiệp.
2. Số dư khả dụng, số dư sổ cái, khoản giữ và hạn mức luôn phản ánh đúng các lệnh đã được chấp nhận.
3. Retry cùng lệnh không tạo lần ghi Nợ, phí hoặc thanh toán thứ hai; hai chỉ thị hợp lệ độc lập vẫn được ghi nhận riêng.
4. Giao dịch có kết quả chưa rõ được giữ để tra soát đến khi có bằng chứng; không bị đánh dấu thành công, từ chối hoặc gửi lại theo suy đoán.

Bài này dùng một kịch bản chi lương mẫu để thực hành nghiệm thu nghiệp vụ. Các con số SLA là giả định cho bài kiểm thử, không phải chuẩn chung cho mọi ngân hàng. Khi triển khai thực tế, phải thay bằng cam kết dịch vụ, cut-off, quy tắc sản phẩm và năng lực clearing đã được phê duyệt.

## 1. Kịch bản nghiệp vụ mẫu

### 1.1. Hồ sơ lô chi lương

Doanh nghiệp ABC gửi lô chi lương ngày 25/06 với dữ kiện:

| Thuộc tính | Giá trị giả định |
|---|---:|
| Mã lô | PAY-ABC-2026-0625 |
| Phiên bản tệp | V1 |
| Số dòng thanh toán | 12.000 |
| Tổng số tiền | 96.000.000.000 VND |
| Số tiền trung bình mỗi dòng | 8.000.000 VND |
| Tài khoản nguồn | CASA-ABC-01 |
| Số dư sổ cái trước lô | 110.000.000.000 VND |
| Số dư khả dụng trước lô | 110.000.000.000 VND |
| Ngày dự kiến người nhận có tiền | 25/06 |
| Thời điểm doanh nghiệp gửi tệp | 09:00 |
| Cut-off nhận lệnh trong ngày | 13:00 |
| Người lập tệp | Maker của doanh nghiệp |
| Người phê duyệt | Hai người duyệt theo hạn mức của doanh nghiệp |

Giả định tất cả số tiền cùng là VND, không có phí trong phép tính số dư minh họa và ngân hàng áp dụng cơ chế giữ toàn bộ giá trị lô sau khi lô vượt qua kiểm tra, trước khi giải phóng thanh toán. Nếu sản phẩm thực tế giữ tiền theo từng dòng hoặc chỉ giữ khi từng dòng được gửi đi, phải thay đổi expected result tương ứng và không được cộng trùng hold.

### 1.2. Kết quả giả định tại thời điểm kiểm tra

Sau khi xác thực, phê duyệt và xử lý qua mạng thanh toán:

| Trạng thái dòng tại thời điểm T | Số dòng | Số tiền |
|---|---:|---:|
| Đã có kết quả hoàn tất theo quy tắc của kênh | 11.850 | 94.800.000.000 |
| Bị từ chối trước khi thanh toán | 100 | 800.000.000 |
| Đã gửi đi nhưng chưa rõ kết quả cuối cùng | 50 | 400.000.000 |
| **Tổng lô** | **12.000** | **96.000.000.000** |

Các nhóm trạng thái ở bảng là loại trừ lẫn nhau tại thời điểm chụp trạng thái. Nếu một dòng pending sau đó được xác nhận đã quyết toán, dòng đó chuyển sang trạng thái hoàn tất; nếu bị trả lại, chuyển sang trạng thái return và có bút toán liên quan.

Tổng số dòng và tổng tiền phải luôn giải thích được:

\[
12.000 = 11.850 + 100 + 50
\]

\[
96,0\text{ tỷ} = 94,8\text{ tỷ} + 0,8\text{ tỷ} + 0,4\text{ tỷ}
\]

## 2. Phạm vi nghiệm thu ngày chi lương

Nghiệm thu phải đi theo vòng đời của lô và từng dòng thanh toán:

1. Nhận tệp, xác định khách hàng, mã lô và phiên bản.
2. Kiểm tra định dạng, chữ ký, số dòng, tổng tiền và đồng tiền.
3. Kiểm tra người lập, người ký và quyền phê duyệt theo tổng giá trị.
4. Kiểm tra tài khoản nguồn, số dư khả dụng, phong tỏa và hạn mức.
5. Kiểm tra từng người nhận, tài khoản nhận, dòng trùng và dấu hiệu bất thường.
6. Giữ tiền hoặc hạn mức theo mô hình sản phẩm đã công bố.
7. Giải phóng lô hoặc từng dòng để chuyển thanh toán.
8. Ghi Nợ tài khoản nguồn và ghi nhận clearing theo đúng mốc hạch toán.
9. Nhận kết quả từng dòng từ mạng thanh toán/ngân hàng nhận.
10. Xử lý từ chối, return, timeout và kết quả chưa rõ.
11. Cập nhật trạng thái cho doanh nghiệp và sao kê tài khoản nguồn.
12. Đối soát tổng lô, từng dòng, bút toán, clearing và số dư cuối ngày.

Nghiệm thu cần phân biệt kiểm soát của doanh nghiệp với kiểm soát của ngân hàng. Chữ ký hợp lệ của doanh nghiệp chứng minh chỉ thị đã được phê duyệt theo mandate; nó không thay thế việc ngân hàng kiểm tra tài khoản nguồn, hạn mức, trạng thái người nhận, quy tắc thanh toán và kiểm soát rủi ro.

## 3. Điều kiện trước khi nhận lô

Trước khi chấp nhận tệp, ngân hàng cần xác định:

- Doanh nghiệp và tài khoản nguồn có đang hoạt động không.
- Dịch vụ chi lương có hiệu lực trong ngày thanh toán không.
- Người lập tệp và người ký có quyền với đúng tài khoản và loại giao dịch không.
- Tổng giá trị lô có nằm trong hạn mức giao dịch/ngày và hạn mức phê duyệt không.
- Số người ký và ngưỡng giá trị có đáp ứng mandate không.
- Tệp có đúng định dạng, đồng tiền, kỳ lương và phiên bản không.
- Mã lô đã được tiếp nhận trước đó chưa.
- Các dòng có mã chỉ thị duy nhất và có đủ thông tin người nhận không.
- Cut-off của ngân hàng và cut-off của từng kênh thanh toán còn phù hợp không.

Nếu tệp không hợp lệ về chữ ký hoặc tổng kiểm tra, ngân hàng từ chối lô ở cấp tệp. Nếu tệp hợp lệ nhưng một vài dòng sai tài khoản nhận, phải áp dụng chính sách xử lý từng dòng hoặc toàn lô đã thống nhất. Không được tùy tiện biến một lỗi dòng thành lệnh hủy cả lô nếu khách hàng đã được cam kết xử lý từng dòng.

## 4. Phê duyệt và tính toàn vẹn phiên bản tệp

Phê duyệt phải gắn với đúng nội dung tệp mà người có thẩm quyền đã xem:

- Mã lô và phiên bản.
- Số dòng, tổng tiền và đồng tiền.
- Tài khoản nguồn.
- Ngày thanh toán dự kiến.
- Danh sách hoặc bản tổng hợp người nhận theo mức chi tiết được quy định.
- Người lập, người ký, thời điểm ký và phạm vi quyền.
- Mã kiểm tra/chữ ký của nội dung tệp.

Nếu doanh nghiệp thay đổi bất kỳ trường trọng yếu nào sau khi phê duyệt, phiên bản đã duyệt không còn đại diện cho tệp mới. Ngân hàng phải yêu cầu kiểm tra và phê duyệt lại theo chính sách. Không chấp nhận cùng tên file nhưng nội dung khác như một bản đã được duyệt.

Với lô 96 tỷ đồng trong ví dụ, giả sử ma trận mandate yêu cầu hai người phê duyệt. Một chữ ký hoặc một người duyệt vượt thẩm quyền không đủ điều kiện giải phóng lô, dù tệp đã qua kiểm tra định dạng và số dư.

## 5. Kiểm tra số dư, khoản giữ và hạn mức

### 5.1. Giữ tiền cho toàn bộ lô

Tài khoản nguồn có số dư sổ cái và khả dụng 110 tỷ đồng. Khi ngân hàng chấp nhận giữ 96 tỷ đồng cho lô:

| Chỉ tiêu | Trước khi giữ | Sau khi giữ |
|---|---:|---:|
| Số dư sổ cái | 110,0 tỷ | 110,0 tỷ |
| Hold của lô PAY-ABC-2026-0625 | 0 | 96,0 tỷ |
| Số dư khả dụng | 110,0 tỷ | 14,0 tỷ |

Hold làm giảm số dư khả dụng nhưng chưa làm giảm số dư sổ cái. Hồ sơ hold phải liên kết mã lô và có thể truy ra các dòng được bảo đảm bằng khoản giữ đó.

### 5.2. Chuyển hold thành ghi Nợ khi thanh toán

Khi 94,8 tỷ đồng của 11.850 dòng được ghi Nợ/đưa vào clearing theo quy tắc sản phẩm:

| Chỉ tiêu | Giá trị |
|---|---:|
| Số dư sổ cái sau ghi Nợ 94,8 tỷ | 15,2 tỷ |
| Hold còn lại cho 50 dòng pending | 0,4 tỷ |
| Số dư khả dụng | 14,8 tỷ |

100 dòng bị từ chối có tổng 0,8 tỷ đồng được giải phóng khỏi hold. 50 dòng pending có tổng 0,4 tỷ đồng tiếp tục được giữ nếu tiền đã gửi đi và kết quả chưa rõ. Không được vừa giữ 96 tỷ cho lô vừa giữ thêm 94,8 tỷ cho các dòng đã ghi Nợ.

Nếu chính sách của sản phẩm chỉ tạo hold cho từng dòng khi gửi đi, số dư khả dụng phải được tính từ tổng hold thực tế còn hiệu lực; nguyên tắc vẫn là không tính cùng một khoản tiền hai lần.

### 5.3. Kiểm tra giao dịch đồng thời

Giả sử trước khi lô chi lương được giữ, một giao dịch khác của doanh nghiệp yêu cầu chuyển 20 tỷ đồng. Tổng nhu cầu 116 tỷ lớn hơn số dư khả dụng 110 tỷ.

- Nếu hold lô 96 tỷ được ghi nhận trước, giao dịch 20 tỷ phải bị từ chối hoặc xử lý theo hạn mức/thấu chi đã được cấp; không thể dùng lại số dư cũ 110 tỷ.
- Nếu giao dịch 20 tỷ được ghi Nợ trước, số dư khả dụng còn 90 tỷ; lô chi lương 96 tỷ không thể được chấp nhận toàn bộ theo chính sách giữ toàn lô.
- Nếu doanh nghiệp được cấp hạn mức thấu chi, phần vượt chỉ được dùng trong hạn mức còn khả dụng và đúng quyền phê duyệt.

Kết quả phải nhất quán với thứ tự giao dịch đã được ghi nhận và cơ chế giữ tiền. Không được để cả hai yêu cầu cùng vượt qua dựa trên cùng một số dư khả dụng cũ.

## 6. Trạng thái cấp lô và cấp dòng

Không dùng một trạng thái tổng duy nhất để che kết quả từng người nhận.

### 6.1. Trạng thái lô gợi ý

| Trạng thái | Ý nghĩa |
|---|---|
| RECEIVED | Đã tiếp nhận tệp và cấp mã lô |
| VALIDATING | Đang kiểm tra tệp và các dòng |
| INVALID | Tệp không hợp lệ ở cấp cấu trúc/chữ ký/tổng kiểm tra |
| WAITING_APPROVAL | Đang chờ đủ người có thẩm quyền phê duyệt |
| APPROVED | Đã đủ phê duyệt, chưa giải phóng thanh toán |
| RELEASED | Lô hoặc các dòng đủ điều kiện đã được giải phóng |
| PROCESSING | Đang gửi và nhận kết quả thanh toán |
| PARTIALLY_COMPLETED | Một phần dòng đã hoàn tất, phần khác bị từ chối hoặc pending |
| PENDING_RECONCILIATION | Còn dòng chưa rõ kết quả hoặc cần đối chiếu |
| COMPLETED | Tất cả dòng đã có kết quả cuối theo quy tắc của kênh |
| REJECTED | Lô bị từ chối toàn bộ |
| CANCELLED | Lô được hủy trước khi các chỉ thị liên quan được gửi đi |

### 6.2. Trạng thái dòng gợi ý

- VALIDATION_REJECTED: lỗi dữ liệu hoặc điều kiện trước phê duyệt.
- WAITING_APPROVAL: cần phê duyệt bổ sung.
- APPROVED: đủ phê duyệt nhưng chưa gửi thanh toán.
- HELD: tiền/hạn mức đang được giữ.
- SUBMITTED: đã gửi tới mạng thanh toán.
- BOOKED: đã ghi Nợ theo quy tắc hạch toán của ngân hàng.
- SETTLED: đã có kết quả quyết toán cuối theo kênh.
- CREDIT_CONFIRMED: có xác nhận người thụ hưởng được ghi Có nếu kênh cung cấp.
- PENDING_UNKNOWN: đã gửi nhưng chưa xác định được kết quả.
- REJECTED: bị từ chối và không còn khả năng thực hiện theo lệnh đó.
- RETURNED: khoản đã gửi/đã ghi Nợ được trả lại; có bút toán return riêng.

Tên trạng thái thực tế có thể khác, nhưng ý nghĩa và điều kiện chuyển trạng thái phải được định nghĩa. SETTLED không nhất thiết đồng nghĩa với CREDIT_CONFIRMED nếu mạng thanh toán chỉ xác nhận quyết toán giữa các ngân hàng.

## 7. Quy tắc phản hồi chậm và kết quả chưa rõ

Phản hồi chậm không phải bằng chứng giao dịch thất bại. Có thể xảy ra:

1. Ngân hàng chưa gửi dòng thanh toán.
2. Đã gửi nhưng mạng thanh toán chưa phản hồi.
3. Đối tác đã nhận và xử lý nhưng phản hồi bị mất.
4. Đối tác đã quyết toán nhưng trạng thái chưa cập nhật về ngân hàng nguồn.
5. Giao dịch đã bị từ chối hoặc trả lại nhưng thông điệp đến chậm.

Với trạng thái PENDING_UNKNOWN:

- Giữ nguyên mã lệnh, mã dòng, mã tham chiếu và trạng thái gửi ban đầu.
- Tra cứu trạng thái theo mã gốc qua kênh đối tác/clearing.
- Không tạo mã lệnh mới để gửi lại cùng khoản tiền.
- Không ghi Nợ lần hai nếu journal gốc đã có hiệu lực.
- Không giải phóng hold khi khoản tiền vẫn có thể đã được gửi đi hoặc quyết toán.
- Không thông báo người nhận chắc chắn chưa có tiền nếu chưa có bằng chứng.
- Khi nhận kết quả, cập nhật đúng dòng và ghi nhận thời điểm, nguồn xác nhận.

Nếu đối tác xác nhận chưa nhận lệnh và quy trình cho phép gửi lại, retry phải giữ định danh nghiệp vụ gốc hoặc tham chiếu chống gửi trùng theo quy định. Nếu đối tác xác nhận đã quyết toán, đóng trạng thái tương ứng. Nếu giao dịch bị return, tạo sự kiện return và bút toán nhận lại/hoàn theo thực tế.

## 8. Phân biệt retry cùng lệnh với hai khoản lương hợp lệ

### 8.1. Retry cùng lệnh

Doanh nghiệp gửi tệp PAY-ABC-2026-0625, nhận timeout rồi gửi lại cùng mã lô và cùng phiên bản nội dung.

Kết quả đúng:

- Ngân hàng trả lại trạng thái của lô gốc.
- Không tạo thêm lô mới.
- Không tạo thêm hold 96 tỷ.
- Không ghi Nợ lại các dòng đã BOOKED/SETTLED.
- Không gửi lại các dòng đang PENDING_UNKNOWN khi chưa tra cứu kết quả gốc.

Nếu cùng mã lô nhưng nội dung tệp khác, ngân hàng báo xung đột phiên bản và yêu cầu lô mới/phiên bản được phê duyệt lại. Không ghi đè lô gốc.

### 8.2. Hai chỉ thị hợp lệ độc lập

Ngày hôm sau, doanh nghiệp tạo lô PAY-ABC-2026-0626 với mã lô mới, chỉ thị mới và phê duyệt riêng. Dù có người nhận và số tiền giống lô hôm trước, đây có thể là một đợt chi hợp lệ mới.

Ngân hàng phải xử lý như lô độc lập sau khi kiểm tra:

- Mã lô và phiên bản khác.
- Ngày/kỳ chi lương khác hoặc có lý do nghiệp vụ hợp lệ.
- Người lập và người ký có quyền.
- Không vi phạm quy tắc trùng lương của cùng nhân viên/kỳ lương.
- Số dư và hạn mức hiện tại đủ.

Không kết luận trùng chỉ dựa trên tài khoản nhận và số tiền. Tuy nhiên, nếu cùng nhân viên, cùng kỳ lương và cùng loại khoản chi xuất hiện hai lần, phải áp dụng quy tắc phát hiện trùng theo hồ sơ payroll của khách hàng; các khoản lương, thưởng, hoàn ứng hoặc phụ cấp khác nhau cần có mã loại chi để phân biệt.

## 9. Kiểm soát dòng trùng trong cùng tệp

Từng dòng nên có mã thanh toán riêng, mã nhân viên hoặc mã người nhận, loại khoản chi, kỳ lương, tài khoản nhận, số tiền và tham chiếu.

Các trường hợp cần kiểm tra:

- Cùng mã dòng xuất hiện hai lần trong một tệp.
- Cùng nhân viên/kỳ lương/loại khoản chi nhưng có hai dòng khác mã.
- Cùng tài khoản nhận và cùng số tiền nhưng là hai nhân viên khác nhau.
- Một nhân viên nhận lương và khoản hoàn ứng riêng.
- Một dòng đã hoàn tất nhưng xuất hiện lại trong phiên bản tệp sau.

Quy tắc trùng phải dựa trên khóa nghiệp vụ đã thống nhất với doanh nghiệp. Không tự động gộp hai dòng cùng số tiền hoặc cùng tài khoản vì có thể là hai khoản chi hợp lệ. Nếu phát hiện dòng trùng, phải nêu rõ dòng gốc, dòng nghi trùng, số tiền, quyết định và tác động đến tổng lô.

## 10. Cut-off, lịch thanh toán và ngày giá trị

Ngày chi lương có thể phụ thuộc ba thời điểm:

- Cut-off nhận tệp/phê duyệt của ngân hàng.
- Cut-off của mạng thanh toán hoặc ngân hàng nhận.
- Ngày giá trị/ngày người nhận dự kiến có tiền.

Nghiệm thu cần bao gồm:

| Tình huống | Kết quả mong đợi |
|---|---|
| Tệp hợp lệ được nhận và phê duyệt trước cut-off | Xử lý theo lịch chi trong ngày nếu các điều kiện khác đạt |
| Tệp nhận trước cut-off nhưng phê duyệt sau cut-off | Áp dụng quy tắc đã công bố; không tự coi đã đủ điều kiện chạy trong ngày |
| Tệp nhận sau cut-off | Chuyển sang phiên/ngày làm việc kế tiếp hoặc từ chối theo sản phẩm; thông báo ngày dự kiến |
| Một số dòng không kịp cut-off của kênh | Hiển thị trạng thái và ngày xử lý dự kiến theo từng dòng |
| Ngày chi rơi vào ngày nghỉ | Áp dụng lịch sản phẩm và lịch clearing; không tự dời ngày mà không thông báo |
| Lệnh đã gửi trước cut-off nhưng phản hồi sau cut-off | Tiếp tục tra soát lệnh gốc; không gửi lại chỉ vì sang ngày mới |

Không hứa người nhận chắc chắn có tiền đúng ngày nếu ngân hàng chỉ kiểm soát được thời điểm gửi sang hệ thống thanh toán. Phải phân biệt thời gian ngân hàng xử lý nội bộ với thời gian ngân hàng nhận ghi Có.

## 11. Mục tiêu độ trễ và cách đo

Các mục tiêu dưới đây là ví dụ cho một hợp đồng nghiệm thu giả định với tệp 12.000 dòng. Đơn vị nghiệp vụ và vận hành phải xác nhận lại trước khi dùng làm SLA chính thức.

| Chặng | Mục tiêu minh họa | Điểm bắt đầu/kết thúc |
|---|---|---|
| Tiếp nhận tệp | p95 không quá 30 giây | Từ khi tải xong đến khi trả mã tiếp nhận |
| Kiểm tra cấu trúc và dữ liệu 12.000 dòng | p95 không quá 3 phút, p99 không quá 5 phút | Từ mã tiếp nhận đến kết quả validation |
| Tổng hợp kết quả kiểm tra và hiển thị cho doanh nghiệp | p95 không quá 30 giây sau khi validation kết thúc | Từ khi có kết quả đến khi truy vấn được |
| Ghi nhận đủ phê duyệt | Theo thời gian người ký thực hiện; thời gian chờ phải được đo riêng | Từ lúc yêu cầu phê duyệt đến khi đủ quorum |
| Giải phóng và gửi các dòng đủ điều kiện | p95 không quá 5 phút, p99 không quá 10 phút sau khi đủ phê duyệt | Từ thời điểm release đến khi các dòng đủ điều kiện được gửi |
| Cập nhật kết quả đối tác | Theo SLA của mạng thanh toán/đối tác | Đo riêng từ lúc gửi đến lúc có phản hồi |
| Tra soát trạng thái chưa rõ | Theo SLA ngoại lệ riêng; có mốc cảnh báo và chủ sở hữu | Từ khi chuyển PENDING_UNKNOWN đến khi có kết quả cuối |

Không cộng thời gian chờ khách hàng phê duyệt hoặc thời gian đối tác xử lý vào cùng một chỉ số hiệu năng nội bộ nếu hai bên có SLA khác nhau. Báo cáo phải thể hiện rõ thời gian xử lý ngân hàng, thời gian chờ khách hàng và thời gian chờ mạng thanh toán.

### 11.1. Chỉ số cần theo dõi

- Số lô và số dòng tiếp nhận mỗi phút.
- Số dòng validation thành công/thất bại.
- Tổng giá trị được duyệt, được giữ, đã ghi Nợ, đã gửi và đã quyết toán.
- p50, p95 và p99 cho từng chặng.
- Tỷ lệ dòng hoàn tất trước cut-off.
- Tỷ lệ dòng pending/unknown và tuổi của từng khoản pending.
- Tỷ lệ retry, dòng trùng và bút toán trùng.
- Số tiền hold, thời gian giữ và số tiền được giải phóng.
- Số dư khả dụng sau từng đợt ghi Nợ/giải phóng hold.
- Số lượng return, giá trị return và thời gian nhận lại tiền.
- Chênh lệch giữa tệp gốc, journal, clearing và sao kê Nostro.

Một tỷ lệ hoàn tất cao không đủ chứng minh đạt yêu cầu nếu số dư sai hoặc các dòng pending không được theo dõi. Một p95 tốt cũng không bù được một giao dịch bị ghi Nợ hai lần.

## 12. Ma trận tải cần chạy

Kiểm thử phải bao gồm tải thường, tải đỉnh, burst và phản hồi chậm:

| Mức kiểm thử | Tải giả định | Mục tiêu nghiệp vụ |
|---|---|---|
| Baseline | 1 lô 12.000 dòng | Xác nhận luồng đầy đủ và các tổng tiền |
| Peak | 2 lô 12.000 dòng được xử lý đồng thời cho các doanh nghiệp khác nhau | Không lẫn tài khoản nguồn, người nhận, mã lô hoặc hạn mức |
| Burst | 3 lô đến gần như cùng lúc | Kiểm soát hàng đợi, cut-off và trạng thái từng lô |
| Dòng tiền cạnh tranh | Một lô chi lương đồng thời với chuyển tiền khác trên cùng tài khoản nguồn | Không vượt số dư khả dụng hoặc hạn mức |
| Slow response | Một tỷ lệ phản hồi đối tác đến chậm hoặc không đến trong cửa sổ chờ | Giữ trạng thái unknown và tra soát đúng |
| Duplicate request | Gửi lại cùng tệp/mã lô nhiều lần | Không nhân đôi hold, journal, phí hoặc thanh toán |
| Partial result | Một phần dòng hoàn tất, một phần bị từ chối, một phần pending | Trạng thái lô và số dư phản ánh đúng từng nhóm |
| Recovery after cut-off | Đối tác phản hồi sau cut-off hoặc sang ngày làm việc mới | Cập nhật kết quả lệnh gốc, không tạo lệnh mới |

Ở tải 2x hoặc 3x, nếu hệ thống không thể xử lý ngay, phải có quy tắc tiếp nhận/đặt lịch/đưa vào hàng chờ và phản hồi thời gian dự kiến. Không được trả thành công chỉ vì đã nhận tệp nếu lô chưa được validation hoặc chưa đủ phê duyệt.

## 13. Kịch bản nghiệm thu chi tiết

### 13.1. Nhận tệp hợp lệ trước cut-off

**Dữ kiện:** Lô PAY-ABC-2026-0625 gồm 12.000 dòng, tổng 96 tỷ đồng, tài khoản nguồn có 110 tỷ đồng khả dụng, tệp hợp lệ và đến lúc 09:00.

**Kiểm tra:**

1. Ngân hàng cấp mã lô và xác nhận số dòng/tổng tiền.
2. Validation kiểm tra đủ 12.000 dòng, đồng tiền và tài khoản nhận.
3. Kết quả lỗi được tách rõ ở cấp dòng.
4. Lô chuyển sang WAITING_APPROVAL.
5. Chưa ghi Nợ khách hàng chỉ vì đã nhận tệp.

**Kết quả mong đợi:** Có trạng thái tiếp nhận và validation; số dư sổ cái không đổi. Hold chỉ được tạo tại mốc đã quy định trong sản phẩm.

### 13.2. Thiếu một người phê duyệt

**Dữ kiện:** Mandate yêu cầu hai người phê duyệt cho lô 96 tỷ đồng; mới có một người ký.

**Kết quả mong đợi:**

- Lô ở WAITING_APPROVAL.
- Không release các dòng thanh toán.
- Không ghi Nợ tiền gửi khách hàng.
- Nếu sản phẩm giữ tiền trước khi đủ phê duyệt, hold phải được thể hiện đúng và có thời hạn; không được hiểu là đã thanh toán.
- Khi người thứ hai ký hợp lệ, hệ thống kiểm tra lại phiên bản tệp và quyền tại thời điểm phê duyệt.

### 13.3. Giữ đủ số tiền cho lô

**Dữ kiện:** Hai người ký đã phê duyệt đúng phiên bản V1, số dư khả dụng 110 tỷ đồng, tổng lô 96 tỷ đồng.

**Kết quả mong đợi:**

- Hold 96 tỷ được tạo một lần theo mã lô.
- Số dư sổ cái vẫn là 110 tỷ.
- Số dư khả dụng giảm còn 14 tỷ.
- Một lệnh chuyển tiền khác 20 tỷ trên cùng tài khoản không được cùng sử dụng số dư cũ.
- Mọi dòng trong lô tham chiếu được tới hold cấp lô hoặc phần hold được phân bổ.

### 13.4. Một phần dòng bị từ chối, một phần pending

**Dữ kiện:** Kết quả tại thời điểm T gồm 11.850 dòng hoàn tất 94,8 tỷ, 100 dòng từ chối 0,8 tỷ và 50 dòng pending 0,4 tỷ.

**Kết quả mong đợi:**

- Batch ở PARTIALLY_COMPLETED hoặc PENDING_RECONCILIATION theo định nghĩa trạng thái.
- Số dư sổ cái là 15,2 tỷ nếu 94,8 tỷ đã được ghi Nợ.
- Hold còn lại là 0,4 tỷ nếu 0,8 tỷ dòng từ chối đã được giải phóng.
- Số dư khả dụng là 14,8 tỷ.
- 100 dòng từ chối không có bút toán ghi Nợ thanh toán.
- 50 dòng pending giữ mã gốc và không được gửi lại theo mã mới.

### 13.5. Phản hồi đối tác bị timeout

**Dữ kiện:** Ngân hàng đã gửi dòng SAL-0088 nhưng không nhận được phản hồi trong thời gian chờ.

**Kết quả mong đợi:**

- Dòng chuyển sang PENDING_UNKNOWN.
- Có mã tham chiếu gửi đi, thời điểm gửi và tài khoản/clearing liên quan.
- Không ghi thêm một lần Nợ.
- Không giải phóng hold khi chưa biết tiền có thể đã đi hay chưa.
- Tra cứu trạng thái với đối tác theo mã gốc.
- Khi đối tác xác nhận đã quyết toán, cập nhật trạng thái; nếu xác nhận return, xử lý bút toán return riêng.

### 13.6. Doanh nghiệp gửi lại toàn bộ tệp

**Dữ kiện:** Sau timeout, doanh nghiệp tải lại tệp PAY-ABC-2026-0625 V1 với cùng nội dung.

**Kết quả mong đợi:**

- Ngân hàng nhận diện cùng mã lô/phiên bản và trả trạng thái lô gốc.
- Không tạo thêm hold 96 tỷ.
- Không tạo lại 11.850 khoản đã hoàn tất.
- Không tạo lại 50 khoản pending.
- Không thu lại phí xử lý lô nếu quy tắc phí không cho phép thu trùng.

### 13.7. Gửi cùng mã lô nhưng sửa nội dung

**Dữ kiện:** Doanh nghiệp gửi lại PAY-ABC-2026-0625 nhưng sửa tài khoản nhận hoặc số tiền một dòng.

**Kết quả mong đợi:**

- Báo xung đột nội dung/phiên bản.
- Không ghi đè lô V1.
- Yêu cầu phiên bản/lô mới và phê duyệt lại theo mandate.
- Không giải phóng hold của V1 cho đến khi xác định rõ số dòng nào đã được gửi và trạng thái của chúng.

### 13.8. Hai lô hợp lệ có một số dòng giống nhau

**Dữ kiện:** Lô PAY-ABC-2026-0626 là kỳ chi riêng, có mã lô mới, phê duyệt mới và có một số nhân viên nhận cùng số tiền như ngày trước.

**Kết quả mong đợi:**

- Không tự gộp dòng chỉ vì cùng người nhận/số tiền.
- Kiểm tra kỳ lương, loại khoản chi và mã chỉ thị.
- Nếu là khoản chi độc lập hợp lệ, xử lý riêng và ghi nhận journal riêng.
- Nếu trùng cùng nhân viên/kỳ lương/loại chi theo quy tắc doanh nghiệp, đưa dòng vào ngoại lệ để xác minh.

### 13.9. Giao dịch cạnh tranh trên cùng tài khoản nguồn

**Dữ kiện:** Lô chi lương cần 96 tỷ đồng; một lệnh chuyển tiền khác cần 20 tỷ đồng; số dư khả dụng ban đầu 110 tỷ đồng.

**Kết quả mong đợi:**

- Chỉ các giao dịch được giữ/ghi Nợ trong giới hạn số dư và hạn mức hiện hành.
- Tổng cam kết không vượt 110 tỷ nếu không có hạn mức thấu chi hợp lệ.
- Thứ tự được chấp nhận phản ánh thứ tự giữ/ghi nhận thực tế.
- Không để hai giao dịch cùng qua kiểm tra trên cùng số dư trước khi một giao dịch giữ tiền.

### 13.10. Return sau khi đã ghi Nợ

**Dữ kiện:** Một dòng đã được ghi Nợ và gửi đi, sau đó đối tác xác nhận trả lại tiền.

**Kết quả mong đợi:**

- Giữ giao dịch gốc và journal gốc.
- Ghi nhận return với tham chiếu dòng gốc.
- Khi tiền thực sự về, ghi bút toán nhận lại/hoàn theo quy tắc.
- Cập nhật số dư khả dụng và sổ cái theo đúng thời điểm tiền về.
- Không xóa giao dịch gốc khỏi lịch sử sao kê.

## 14. Đối soát cuối ngày cho lô chi lương

Đối soát phải nối được dữ liệu từ tệp đầu vào tới kết quả từng người nhận:

1. Mã lô, phiên bản tệp, chữ ký và thời điểm tiếp nhận.
2. Số dòng và tổng tiền ban đầu.
3. Kết quả validation ở cấp lô và từng dòng.
4. Người lập, người phê duyệt, thời điểm và phạm vi phê duyệt.
5. Hold cấp lô/cấp dòng, thời điểm tạo và giải phóng.
6. Journal ID cho từng dòng hoặc nhóm bút toán tổng hợp có bảng kê.
7. Số tiền ghi Nợ tài khoản nguồn và phí liên quan.
8. Mã thanh toán/clearing cho từng dòng.
9. Phản hồi ngân hàng nhận, trạng thái settled/credited/returned.
10. Các dòng pending/unknown và tuổi của từng dòng.
11. Các dòng bị từ chối và lý do.
12. Số tiền đã hoàn lại và bút toán return.
13. Số dư đầu ngày/cuối ngày, số dư khả dụng và hạn mức còn lại.
14. Các giao dịch khác cạnh tranh trên cùng tài khoản nguồn.

### 14.1. Bảng đối chiếu mẫu tại thời điểm T

| Nhóm | Số dòng | Số tiền | Xử lý số dư |
|---|---:|---:|---|
| Đã hoàn tất | 11.850 | 94,8 tỷ | Đã ghi Nợ theo quy tắc |
| Từ chối | 100 | 0,8 tỷ | Không ghi Nợ; hold đã giải phóng |
| Pending/unknown | 50 | 0,4 tỷ | Chưa có kết quả cuối; giữ theo chính sách |
| **Tổng** | **12.000** | **96,0 tỷ** | Khớp tệp đầu vào |

Tổng giá trị tệp phải bằng tổng các nhóm trạng thái loại trừ lẫn nhau tại cùng thời điểm. Tổng ghi Nợ thực tế phải khớp các journal đã có hiệu lực; tổng hold còn lại phải khớp các dòng chưa được giải phóng; số tiền đã quyết toán phải khớp dữ liệu clearing/Nostro theo từng đồng tiền.

### 14.2. Giao dịch chưa rõ kết quả tại cut-off

Mỗi dòng pending phải có:

- Mã lô, mã dòng và mã lệnh gốc.
- Số tiền, đồng tiền, người nhận và tài khoản nguồn.
- Thời điểm gửi, kênh thanh toán và mã tham chiếu đối tác.
- Trạng thái ghi sổ và trạng thái clearing.
- Hold còn hiệu lực hay đã tiêu thụ.
- Lần tra cứu gần nhất, nguồn tra cứu và kết quả.
- Đơn vị/người phụ trách và hạn xử lý tiếp theo.

Không được gom toàn bộ pending thành một số dư suspense không có chi tiết. Mỗi khoản phải truy được về dòng thanh toán và có người chịu trách nhiệm xử lý.

## 15. Thông báo cho doanh nghiệp và người nhận

Doanh nghiệp cần nhìn thấy:

- Mã lô và thời điểm tiếp nhận.
- Kết quả validation và số dòng lỗi.
- Trạng thái phê duyệt.
- Tổng tiền được giữ, đã ghi Nợ, đã gửi, đã quyết toán và còn pending.
- Số dòng hoàn tất/từ chối/pending/return.
- Danh sách dòng ngoại lệ có mã tham chiếu và bước tiếp theo.
- Ngày dự kiến xử lý tiếp theo nếu đã qua cut-off.

Không thông báo “Chi lương thành công” khi còn dòng pending hoặc bị từ chối. Dùng trạng thái “Đã xử lý một phần” và nêu số dòng/số tiền theo từng nhóm. Với người nhận, chỉ thông báo đã có tiền khi trạng thái của kênh cho phép khẳng định đã ghi Có hoặc sản phẩm quy định trạng thái đó là cuối cùng.

## 16. Các lỗi nghiệp vụ cần phát hiện trong nghiệm thu

- Tệp được báo thành công trước khi kiểm tra chữ ký hoặc tổng tiền.
- Lô được release khi chưa đủ người phê duyệt.
- Số dư khả dụng không giảm sau khi tạo hold.
- Hold và ghi Nợ cùng trừ khả dụng hai lần.
- Dòng bị từ chối vẫn có bút toán ghi Nợ.
- Dòng pending bị tự động gửi lại bằng mã mới.
- Một lô gửi lại tạo thêm hold hoặc journal.
- Cùng mã lô nhưng nội dung khác bị ghi đè.
- Hai lệnh hợp lệ độc lập bị gộp vì cùng số tiền/người nhận.
- Tổng số dòng theo trạng thái không bằng số dòng tệp.
- Tổng số tiền các trạng thái không bằng tổng tiền tệp.
- Batch được đánh dấu COMPLETED khi còn pending/unknown.
- Return bị xóa giao dịch gốc hoặc không có bút toán nhận lại.
- Số dư khả dụng không phản ánh giao dịch khác trên cùng tài khoản.
- Báo cáo SLA gộp thời gian ngân hàng xử lý với thời gian chờ đối tác.
- Không có người phụ trách hoặc hạn xử lý cho dòng pending cuối ngày.

## 17. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| PL-01 | Nhận tệp chi lương 12.000 dòng, tổng 96 tỷ trước cut-off | Cấp mã lô, lưu phiên bản, số dòng, tổng tiền, đồng tiền và thời điểm tiếp nhận. |
| PL-02 | Tệp sai chữ ký hoặc sai tổng kiểm tra | Từ chối cấp lô; không tạo hold hoặc bút toán thanh toán. |
| PL-03 | Tệp hợp lệ nhưng một số dòng sai tài khoản nhận | Trả lỗi từng dòng hoặc từ chối toàn lô đúng chính sách đã công bố; tổng dòng/tiền phải giải thích được. |
| PL-04 | Lô 96 tỷ cần hai người duyệt nhưng mới có một chữ ký | Giữ WAITING_APPROVAL; không release và không ghi Nợ thanh toán. |
| PL-05 | Người ký không có quyền với tài khoản nguồn | Không chấp nhận chữ ký; lưu lý do và người ký bị từ chối. |
| PL-06 | Tệp bị thay đổi sau khi đủ phê duyệt | Phê duyệt V1 không áp dụng cho nội dung mới; yêu cầu phiên bản và phê duyệt lại. |
| PL-07 | Tài khoản nguồn có 110 tỷ khả dụng, lô 96 tỷ được giữ toàn bộ | Hold 96 tỷ; sổ cái vẫn 110 tỷ; khả dụng còn 14 tỷ. |
| PL-08 | Lô đã giữ 96 tỷ, có lệnh khác 20 tỷ trên cùng tài khoản | Không cho cả hai cùng sử dụng số dư cũ; kết quả theo thứ tự giữ/ghi nhận và hạn mức hợp lệ. |
| PL-09 | Lô đã giữ đủ tiền, một dòng bị từ chối trước khi gửi | Không ghi Nợ dòng đó; giải phóng đúng phần hold của dòng theo mô hình giữ. |
| PL-10 | 11.850 dòng hoàn tất 94,8 tỷ, 100 dòng từ chối 0,8 tỷ, 50 dòng pending 0,4 tỷ | Tổng 12.000 dòng và 96 tỷ; trạng thái lô là partial/pending reconciliation. |
| PL-11 | Sau ghi Nợ 94,8 tỷ, giải phóng 0,8 tỷ bị từ chối, giữ 0,4 tỷ pending | Sổ cái 15,2 tỷ; hold 0,4 tỷ; khả dụng 14,8 tỷ trong giả định ban đầu 110 tỷ. |
| PL-12 | Hold toàn lô chuyển thành ghi Nợ từng dòng | Hold được tiêu thụ đúng phần; không trừ khả dụng hai lần. |
| PL-13 | Đối tác phản hồi chậm sau khi ngân hàng đã gửi dòng | Dòng ở PENDING_UNKNOWN; không coi là thất bại và không gửi lệnh mới. |
| PL-14 | Timeout xảy ra sau khi đối tác có thể đã nhận lệnh | Tra cứu theo mã gốc; không ghi Nợ hoặc thanh toán lần hai. |
| PL-15 | Đối tác xác nhận lệnh gốc đã quyết toán | Cập nhật trạng thái cuối theo quy tắc kênh; không gửi lại. |
| PL-16 | Đối tác xác nhận lệnh gốc bị return | Tạo trạng thái/bút toán return riêng; giữ lịch sử và journal gốc. |
| PL-17 | Doanh nghiệp gửi lại cùng mã lô và cùng nội dung | Trả trạng thái lô gốc; không tạo lô, hold, journal hoặc phí trùng. |
| PL-18 | Cùng mã lô nhưng nội dung khác | Báo xung đột; không ghi đè phiên bản đã tiếp nhận/phê duyệt. |
| PL-19 | Lô mới có mã khác, kỳ chi mới và phê duyệt riêng | Xử lý độc lập nếu đủ điều kiện; không gộp theo số tiền/người nhận. |
| PL-20 | Hai dòng cùng tài khoản nhận và số tiền nhưng là hai nhân viên khác | Không tự gộp; đối chiếu mã nhân viên, mã dòng và loại khoản chi. |
| PL-21 | Cùng nhân viên/kỳ lương/loại khoản chi xuất hiện hai dòng | Đưa vào kiểm tra trùng theo quy tắc doanh nghiệp; không tự ghi Nợ cả hai trước khi giải quyết ngoại lệ. |
| PL-22 | Một nhân viên có lương và khoản hoàn ứng riêng | Cho phép hai khoản nếu có loại chi/mã chỉ thị riêng và được phê duyệt. |
| PL-23 | Tệp đến trước cut-off nhưng phê duyệt sau cut-off | Áp dụng lịch đã công bố; không hứa thanh toán trong ngày nếu không còn cửa sổ xử lý. |
| PL-24 | Tệp đến sau cut-off | Chuyển sang phiên/ngày làm việc kế tiếp hoặc từ chối theo sản phẩm; thông báo ngày dự kiến. |
| PL-25 | Một số dòng không kịp cut-off của kênh | Trạng thái và ngày xử lý dự kiến được thể hiện riêng cho từng dòng. |
| PL-26 | Validation 12.000 dòng | Đo p95 không quá 3 phút và p99 không quá 5 phút theo SLA giả định của bài. |
| PL-27 | Giải phóng dòng sau khi đủ phê duyệt | Đo p95 không quá 5 phút và p99 không quá 10 phút đến khi các dòng đủ điều kiện được gửi theo SLA giả định. |
| PL-28 | Phản hồi đối tác chậm | Thời gian đối tác được đo riêng; không cộng nhầm vào SLA xử lý nội bộ ngân hàng. |
| PL-29 | Tải peak 2 lô đồng thời | Không lẫn mã lô, tài khoản nguồn, người nhận, số dư hoặc trạng thái giữa hai doanh nghiệp. |
| PL-30 | Burst 3 lô đến gần như cùng lúc | Có trạng thái tiếp nhận/hàng chờ rõ ràng; không trả hoàn tất khi chưa validation/phê duyệt. |
| PL-31 | Lô có một phần completed, rejected và pending | Trạng thái tổng hợp và bảng kê từng dòng nhất quán; tổng tiền không bị thiếu hoặc đếm hai lần. |
| PL-32 | Đối soát cuối ngày | Tổng tiền tệp bằng tổng các nhóm trạng thái loại trừ lẫn nhau; journal, hold, clearing và Nostro khớp. |
| PL-33 | Một dòng pending qua cut-off | Có mã gốc, số tiền, trạng thái ghi sổ/clearing, hold, lần tra cứu, người phụ trách và hạn xử lý. |
| PL-34 | Return được nhận sau ngày chi lương | Ghi nhận tiền trả lại theo ngày thực tế, liên kết dòng gốc và cập nhật số dư đúng; không xóa dòng gốc. |
| PL-35 | Tài khoản nguồn bị phong tỏa trong khi lô đang chờ | Không release dòng chưa gửi trái điều kiện; dòng đã gửi được tra soát riêng. |
| PL-36 | Một dòng người nhận bị đóng hoặc không hợp lệ | Từ chối/giữ dòng theo quy tắc; không làm sai số tiền các dòng khác nếu xử lý từng dòng được cho phép. |
| PL-37 | Phí chi lương được thu theo lô hoặc theo dòng | Tính đúng cơ sở phí, bên chịu và thuế; retry không thu phí lần hai. |
| PL-38 | Một phần lô bị hủy trước khi gửi | Chỉ giải phóng hold của phần chắc chắn chưa gửi; phần đã gửi phải tra soát hoặc recall theo quy trình. |
| PL-39 | Doanh nghiệp yêu cầu hủy sau khi các dòng đã gửi đi | Không báo hủy thành công cho dòng đã gửi; chuyển yêu cầu sang recall/tra soát theo khả năng của kênh. |
| PL-40 | Số dư khả dụng và sổ cái sau mỗi nhóm kết quả | Khớp số tiền đã ghi Nợ, hold còn lại và các khoản đã giải phóng; không vượt số dư/hạn mức. |
| PL-41 | Đối soát một dòng với journal và clearing | Truy được mã lô, mã dòng, journal ID, mã tham chiếu đối tác, số tiền và trạng thái cuối. |
| PL-42 | Nhiều dòng có cùng số tiền trong cùng lô | Mỗi dòng có định danh riêng; không ghép chỉ theo số tiền hoặc thời điểm. |
| PL-43 | Kênh truy vấn trạng thái nhận yêu cầu lặp | Trả cùng trạng thái lệnh gốc; không tạo side effect ghi sổ hoặc gửi thanh toán. |
| PL-44 | Báo cáo SLA cho ngày cao điểm | Có p50/p95/p99 riêng cho tiếp nhận, validation, phê duyệt, release và thời gian chờ đối tác. |
| PL-45 | Kết thúc ngày còn giao dịch unknown | Không đánh dấu lô hoàn tất; có danh sách ngoại lệ, tuổi pending, người xử lý và thời hạn tiếp theo. |

Thực hành nghiệm thu ngày chi lương có tải lớn và phản hồi chậm đạt yêu cầu khi ngân hàng chứng minh được năng lực xử lý theo SLA đã thống nhất, phê duyệt đúng phiên bản tệp, giữ và ghi Nợ đúng số dư/hạn mức, phân biệt rõ trạng thái từng dòng, không nhân đôi giao dịch khi retry, không tự kết luận giao dịch chưa rõ kết quả, và đối soát được toàn bộ số tiền từ tệp đầu vào đến journal, clearing, Nostro và kết quả người nhận.
