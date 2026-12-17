# Lập hồ sơ vay có nhiều lần giải ngân và tài sản dùng chung

Một khoản cấp tín dụng có thể được giải ngân thành nhiều lần theo tiến độ dự án, hóa đơn hoặc nhu cầu vốn lưu động. Đồng thời, một tài sản bảo đảm có thể được dùng để bảo đảm cho nhiều khoản vay hoặc nhiều hạn mức của cùng một khách hàng/nhóm khách hàng nếu hợp đồng, quyền sở hữu, đăng ký bảo đảm và thứ tự ưu tiên cho phép. Khi lập hồ sơ, ngân hàng phải nối được từng lần giải ngân với hạn mức cấp tín dụng, dư nợ, điều kiện giải ngân, lịch trả nợ và phần giá trị tài sản bảo đảm thực sự được phân bổ cho nghĩa vụ đó.

Điểm kiểm soát quan trọng là không đếm toàn bộ giá trị một tài sản nhiều lần cho nhiều khoản vay. Nếu tài sản có giá trị đủ điều kiện sau haircut là 7 tỷ VND và đã phân bổ 4,5 tỷ cho khoản vay A, phần còn có thể phân bổ cho khoản vay B tối đa là 2,5 tỷ, trừ khi chính sách và hồ sơ pháp lý quy định một cơ chế chia sẻ quyền bảo đảm khác. Ngân hàng phải theo dõi riêng giá trị thẩm định, giá trị đủ điều kiện, giá trị đã phân bổ, dư nợ được bảo đảm và nghĩa vụ ưu tiên trước.

## 1. Phân biệt hạn mức cấp tín dụng, khoản vay và lần giải ngân

Các đối tượng này có quan hệ với nhau nhưng không phải một hồ sơ hay một số dư duy nhất.

| Đối tượng | Ý nghĩa nghiệp vụ | Dữ liệu cần quản lý |
|---|---|---|
| Khách hàng/nhóm khách hàng | Chủ thể vay, đồng vay, bảo lãnh hoặc cung cấp tài sản bảo đảm. | CIF, tư cách pháp lý, quan hệ liên quan, người đại diện và quyền ký. |
| Facility/hạn mức cấp tín dụng | Phê duyệt tổng mức ngân hàng cam kết cho khách hàng trong phạm vi và thời hạn nhất định. | Facility ID, hạn mức, đồng tiền, mục đích, kỳ hạn, revolving/non-revolving, điều kiện và ngày hết hiệu lực. |
| Loan contract/khoản vay | Nghĩa vụ vay cụ thể theo hợp đồng, có thể sử dụng một facility hoặc một phần facility. | Loan ID, số tiền cam kết, lãi suất, kỳ hạn, phương thức trả nợ, tài khoản hạch toán. |
| Drawdown/lần giải ngân | Một lần ngân hàng thực chi tiền theo đề nghị và điều kiện được duyệt. | Drawdown ID, số tiền, ngày giải ngân, người nhận tiền, chứng từ, lãi suất và lịch trả nợ. |
| Loan account/tài khoản vay | Tài khoản theo dõi dư nợ gốc, lãi, phí và trạng thái thu nợ. | Account ID, dư nợ, lãi phải thu, quá hạn, lịch sử ghi nợ/ghi có. |
| Collateral/tài sản bảo đảm | Tài sản bảo đảm cho một hoặc nhiều nghĩa vụ theo hồ sơ pháp lý. | Collateral ID, chủ sở hữu, giá trị, haircut, tình trạng pháp lý, đăng ký, thứ tự ưu tiên và phân bổ. |

Một facility có thể có nhiều loan contract; một loan contract có thể có nhiều drawdown; một drawdown có thể được giải ngân cho một hoặc nhiều người thụ hưởng theo hợp đồng. Hệ thống có thể dùng một loan account tổng hoặc các sub-account theo tranche, nhưng phải truy vết được từng lần giải ngân và phần dư nợ còn lại.

## 2. Các bên trong hồ sơ vay và tài sản bảo đảm

Không mặc định người vay luôn là chủ sở hữu tài sản bảo đảm. Hồ sơ phải xác định vai trò và quyền của từng bên.

| Chủ thể | Vai trò | Kiểm tra bắt buộc |
|---|---|---|
| Borrower/bên vay | Nhận vốn và chịu nghĩa vụ trả nợ. | Tư cách pháp lý, thẩm quyền ký, tình trạng tín dụng và nghĩa vụ hiện hữu. |
| Co-borrower/đồng vay | Cùng chịu nghĩa vụ theo hợp đồng. | Phạm vi nghĩa vụ liên đới/riêng, quyền ký và năng lực trả nợ. |
| Guarantor/bên bảo lãnh | Cam kết thực hiện nghĩa vụ nếu điều kiện bảo lãnh phát sinh. | Phạm vi, thời hạn, giới hạn và hiệu lực bảo lãnh. |
| Collateral provider/bên bảo đảm | Chủ sở hữu hoặc người có quyền hợp pháp dùng tài sản bảo đảm. | Quyền sở hữu, chấp thuận của đồng sở hữu/vợ chồng/thành viên có quyền và thẩm quyền ký. |
| Lender/ngân hàng cho vay | Cấp tín dụng, nhận bảo đảm và quản lý quyền ưu tiên. | Quyền phê duyệt, đăng ký giao dịch bảo đảm, giải ngân và xử lý tài sản. |
| Supplier/beneficiary | Bên nhận tiền giải ngân trực tiếp nếu khoản vay thanh toán cho nhà cung cấp. | Hợp đồng, hóa đơn, tài khoản nhận và bằng chứng hàng hóa/dịch vụ. |

Nếu công ty mẹ vay nhưng công ty con sở hữu đất/nhà bảo đảm, hồ sơ phải có cơ sở pháp lý để bên sở hữu tài sản bảo đảm cho nghĩa vụ của bên vay. Không chỉ ghi tên tài sản trong hồ sơ tín dụng rồi coi quyền bảo đảm đã hoàn tất.

## 3. Cấu trúc hồ sơ cấp tín dụng nhiều lần giải ngân

Hồ sơ phải nối được quyết định cấp hạn mức với từng hợp đồng, từng lần giải ngân và tài sản bảo đảm.

| Nhóm hồ sơ | Nội dung cần có |
|---|---|
| Hồ sơ khách hàng | Đăng ký pháp nhân/cá nhân, đại diện, chủ sở hữu hưởng lợi, quan hệ liên quan và thông tin tài chính. |
| Hồ sơ đề nghị cấp tín dụng | Nhu cầu vốn, mục đích, kế hoạch sử dụng vốn, nguồn trả nợ và đề nghị hạn mức. |
| Quyết định phê duyệt | Facility limit, loại tiền, thời hạn, mục đích, điều kiện, lãi suất/biên độ, tài sản và thẩm quyền. |
| Hợp đồng tín dụng | Nghĩa vụ, điều kiện rút vốn, thời hạn rút, lịch trả nợ, lãi/phí, sự kiện vi phạm và quyền xử lý. |
| Khế ước nhận nợ/drawdown request | Số tiền từng lần, ngày, mục đích, tài khoản nhận, lãi suất và lịch trả nợ tương ứng. |
| Chứng từ giải ngân | Hóa đơn, hợp đồng mua bán, đề nghị thanh toán, chứng từ góp vốn đối ứng hoặc bằng chứng sử dụng vốn. |
| Hồ sơ tài sản bảo đảm | Giấy tờ sở hữu, định giá, đăng ký, bảo hiểm, tình trạng tranh chấp và hồ sơ bên bảo đảm. |
| Thỏa thuận bảo đảm dùng chung | Phạm vi nghĩa vụ được bảo đảm, các facility/loan được bảo đảm, thứ tự ưu tiên, chia sẻ tiền xử lý và điều kiện giải chấp. |
| Hồ sơ điều kiện giải ngân | Bằng chứng hoàn thành điều kiện tiên quyết, điều kiện theo từng đợt và phê duyệt ngoại lệ. |
| Hồ sơ sau giải ngân | Xác nhận chuyển tiền, chứng từ sử dụng vốn, kiểm tra mục đích, lịch trả nợ và giám sát covenant. |

Một quyết định phê duyệt facility không tự động là phê duyệt cho mọi lần giải ngân. Mỗi drawdown phải được kiểm tra theo điều kiện còn hiệu lực, hạn mức chưa sử dụng, giá trị tài sản còn khả dụng và tình trạng nghĩa vụ tại thời điểm giải ngân.

## 4. Hồ sơ facility/hạn mức cấp tín dụng

Hồ sơ facility là căn cứ xác định ngân hàng đã cam kết bao nhiêu và còn có thể giải ngân bao nhiêu.

| Trường | Ý nghĩa |
|---|---|
| Facility ID | Mã duy nhất của hạn mức. |
| Borrower/CIF | Khách hàng hoặc nhóm khách hàng được cấp hạn mức. |
| Approved limit | Số tiền tối đa được phê duyệt theo đồng tiền. |
| Facility type | Hạn mức vay từng lần, hạn mức quay vòng, hạn mức dự án, bảo lãnh hoặc cấu trúc khác. |
| Revolving flag | Xác định khoản gốc trả có khôi phục hạn mức hay không. |
| Availability period | Thời gian được phép yêu cầu giải ngân. |
| Maturity/expiry | Ngày đáo hạn facility và ngày hết hiệu lực rút vốn. |
| Purpose | Mục đích sử dụng vốn được phê duyệt. |
| Borrowing base/collateral requirement | Cơ sở tính khả năng giải ngân theo tài sản và tỷ lệ bảo đảm. |
| Pricing | Lãi suất, biên độ, kỳ điều chỉnh, phí và điều kiện áp dụng. |
| Covenants | Điều kiện tài chính/phi tài chính phải duy trì. |
| Security package | Danh sách Collateral ID, bảo lãnh và phạm vi nghĩa vụ được bảo đảm. |
| Approval authority | Cấp duyệt, hạn mức thẩm quyền và điều kiện ngoại lệ. |

Phải phân biệt `approved limit`, `cumulative disbursement`, `outstanding principal`, `undrawn commitment` và `available to draw`. Với facility non-revolving, khoản gốc đã trả không tự khôi phục hạn mức đã giải ngân. Với facility revolving, phần trả gốc có thể khôi phục hạn mức nếu hợp đồng cho phép và còn trong availability period.

## 5. Hồ sơ từng lần giải ngân

Mỗi drawdown phải có hồ sơ riêng, kể cả khi cùng một hợp đồng và cùng tài sản bảo đảm.

| Trường | Nội dung |
|---|---|
| Drawdown ID | Mã duy nhất của lần giải ngân. |
| Facility ID/Loan ID | Hạn mức và hợp đồng mà drawdown sử dụng. |
| Request date/value date | Ngày đề nghị và ngày giá trị giải ngân. |
| Requested/approved amount | Số tiền đề nghị và số tiền được chấp thuận. |
| Currency | Đồng tiền giải ngân và quy tắc quy đổi nếu khác đồng tiền facility. |
| Purpose/evidence | Mục đích và chứng từ chứng minh sử dụng vốn. |
| Beneficiary | Người nhận tiền: bên vay, nhà cung cấp hoặc bên thụ hưởng hợp lệ. |
| Interest terms | Lãi suất, biên độ, kỳ điều chỉnh, day-count và ngày bắt đầu tính lãi. |
| Repayment terms | Ngày đến hạn, lịch trả gốc/lãi và phương thức phân bổ. |
| Conditions | Điều kiện tiên quyết/điều kiện riêng của drawdown. |
| Collateral allocation | Các Collateral ID và giá trị được phân bổ cho phần dư nợ này. |
| Approval | Người lập, người kiểm tra, cấp phê duyệt và phiên bản điều kiện được duyệt. |
| Posting references | Journal ID, tài khoản Nợ/Có và trạng thái thanh toán. |

Không tái sử dụng cùng Drawdown ID cho lần giải ngân mới. Nếu một yêu cầu giải ngân được gửi lại vì timeout, đó là retry cùng yêu cầu và phải trả trạng thái gốc; lần giải ngân mới cần mã và chỉ thị riêng.

## 6. Hồ sơ tài sản bảo đảm dùng chung

Một tài sản dùng chung phải có một hồ sơ tài sản gốc và nhiều bản ghi liên kết nghĩa vụ. Không tạo bản sao tài sản cho từng facility để mỗi facility có thể nhận toàn bộ giá trị như một tài sản riêng.

| Nhóm dữ liệu | Trường cần quản lý |
|---|---|
| Định danh | Collateral ID, loại tài sản, mô tả, địa chỉ/số đăng ký hoặc số serial. |
| Chủ sở hữu | CIF chủ sở hữu, tỷ lệ sở hữu, đồng sở hữu và bên bảo đảm. |
| Pháp lý | Giấy chứng nhận, quyền sử dụng, quyền sở hữu, tranh chấp, quy hoạch và hạn chế chuyển nhượng. |
| Định giá | Giá trị thị trường, ngày định giá, đơn vị định giá, phương pháp và thời hạn hiệu lực. |
| Haircut | Tỷ lệ khấu trừ theo loại tài sản/rủi ro/thanh khoản. |
| Giá trị đủ điều kiện | Giá trị sau haircut và các khoản khấu trừ ưu tiên/chi phí nếu chính sách quy định. |
| Bảo đảm | Hợp đồng bảo đảm, nghĩa vụ được bảo đảm, đăng ký, ngày hiệu lực và thứ tự ưu tiên. |
| Bảo hiểm | Số hợp đồng, giá trị bảo hiểm, bên thụ hưởng và thời hạn. |
| Phân bổ | Facility/Loan ID, giá trị phân bổ, tỷ lệ coverage và ngày hiệu lực. |
| Giám sát | Lịch định giá lại, covenant, sự kiện giảm giá và trạng thái giải chấp. |

Mỗi liên kết tài sản-nghĩa vụ phải có hiệu lực từ ngày nào, bảo đảm khoản nợ nào, tối đa bao nhiêu và thứ tự ưu tiên ra sao. Nếu một tài sản bảo đảm cho nhiều nghĩa vụ theo cơ chế cross-collateral, hợp đồng phải quy định phạm vi nghĩa vụ và cách phân chia tiền xử lý tài sản; bảng phân bổ nội bộ không thay thế quyền pháp lý trong hợp đồng.

## 7. Kiểm tra quyền sở hữu và hiệu lực bảo đảm

Trước khi tính giá trị tài sản vào khả năng giải ngân, phải xác minh ngân hàng có quyền nhận và thực thi bảo đảm.

- Người ký hợp đồng bảo đảm có phải chủ sở hữu/người có quyền định đoạt hợp pháp không.
- Tài sản có đồng sở hữu, tài sản chung vợ chồng, tài sản của công ty con hoặc tài sản của bên thứ ba không.
- Có cần nghị quyết hội đồng thành viên/hội đồng quản trị, chấp thuận của đồng sở hữu hoặc cơ quan quản lý không.
- Tài sản có tranh chấp, kê biên, phong tỏa, hạn chế giao dịch, thế chấp trước hoặc quyền ưu tiên của bên khác không.
- Hợp đồng bảo đảm có mô tả đúng tài sản và đúng các nghĩa vụ được bảo đảm không.
- Đăng ký giao dịch bảo đảm đã hoàn tất và đúng thứ tự ưu tiên chưa.
- Có điều kiện bảo hiểm, bảo quản, kiểm soát hàng hóa hoặc quyền thu tiền bảo hiểm không.
- Hồ sơ có cho phép dùng tài sản bảo đảm chung cho facility mới và nghĩa vụ hiện hữu không.

Nếu tài sản chưa hoàn tất đăng ký hoặc chưa có quyền ưu tiên như điều kiện phê duyệt, không đưa toàn bộ giá trị vào collateral headroom để giải ngân, trừ khi có cơ chế giải ngân có điều kiện được cấp có thẩm quyền chấp thuận.

## 8. Định giá, haircut và giá trị đủ điều kiện

Giá trị thị trường không đồng nghĩa giá trị có thể dùng để bảo đảm dư nợ. Ngân hàng thường áp dụng haircut để phản ánh biến động giá, thanh khoản, chi phí xử lý và rủi ro pháp lý theo chính sách.

Ví dụ công thức minh họa:

\[
Eligible\ Value = Market\ Value \times (1 - Haircut) - Prior\ Claims - Other\ Deductions
\]

Chỉ trừ `Prior Claims` hoặc chi phí riêng nếu chưa được phản ánh trong haircut, tránh trừ hai lần. Với tài sản nhiều đồng sở hữu, chỉ tính phần quyền sở hữu hợp lệ được đưa vào bảo đảm. Với tài sản đã có nghĩa vụ ưu tiên, phải xác định phần giá trị còn lại sau nghĩa vụ ưu tiên.

| Loại tài sản | Yếu tố định giá cần xem xét |
|---|---|
| Bất động sản | Vị trí, pháp lý, quy hoạch, diện tích, khả năng chuyển nhượng, thanh khoản và thời gian xử lý. |
| Máy móc/thiết bị | Tuổi đời, tình trạng, chuyên dụng, khả năng tháo dỡ, thị trường bán lại và bảo hiểm. |
| Hàng tồn kho | Quyền sở hữu, chất lượng, vòng quay, hàng dễ hư hỏng, khả năng kiểm kê và kiểm soát kho. |
| Khoản phải thu | Tuổi nợ, khả năng thu, tranh chấp, tập trung người mua và quyền chuyển nhượng. |
| Tiền gửi/giấy tờ có giá | Đồng tiền, kỳ hạn, khả năng phong tỏa/chuyển nhượng và ngân hàng phát hành. |
| Tài sản bên thứ ba | Quan hệ bên bảo đảm, thẩm quyền, hiệu lực hợp đồng và khả năng thực thi. |

Định giá phải có ngày hiệu lực và thời hạn rà soát. Nếu báo cáo hết hạn, tài sản bị hư hỏng, mất bảo hiểm hoặc thị trường giảm mạnh, giá trị đủ điều kiện phải được xem xét lại trước lần giải ngân tiếp theo.

## 9. Phân bổ một tài sản cho nhiều facility

Phân bổ là cách ngân hàng quản lý phần giá trị tài sản được dùng để hỗ trợ từng nghĩa vụ. Tổng giá trị phân bổ không được vượt giá trị đủ điều kiện có thể sử dụng, sau khi tính thứ tự ưu tiên và các quyền khác.

| Trường phân bổ | Nội dung |
|---|---|
| Collateral ID | Tài sản gốc được phân bổ. |
| Facility/Loan ID | Nghĩa vụ được tài sản hỗ trợ. |
| Allocated eligible value | Giá trị đủ điều kiện được phân bổ cho nghĩa vụ đó. |
| Allocation percentage | Tỷ lệ phân bổ nếu chính sách theo tỷ lệ. |
| Priority/ranking | Thứ tự ưu tiên pháp lý và thứ tự nội bộ theo hồ sơ. |
| Secured exposure | Dư nợ/cam kết được bảo đảm theo định nghĩa chính sách. |
| Effective date | Ngày bắt đầu và ngày kết thúc phân bổ. |
| Release status | Đang phân bổ, giảm một phần, thay thế hoặc giải chấp. |

Ví dụ: tài sản C-01 có giá trị đủ điều kiện 7 tỷ. Nếu facility F-A được phân bổ 4,5 tỷ, facility F-B chỉ còn tối đa 2,5 tỷ từ C-01. Không được ghi C-01 có giá trị 7 tỷ cho F-A và thêm 7 tỷ cho F-B.

Nếu hợp đồng bảo đảm áp dụng cross-collateral toàn bộ cho nhiều nghĩa vụ, ngân hàng vẫn phải có cách theo dõi tổng secured exposure và quy tắc chia sẻ giá trị/tiền xử lý. Không được dùng bảng phân bổ nội bộ để làm giảm quyền của chủ nợ ưu tiên hoặc tạo ra quyền bảo đảm chưa đăng ký.

## 10. Tránh đếm trùng giá trị tài sản

Các lỗi thường gặp khi tài sản dùng chung:

- Tạo hai Collateral ID cho cùng một giấy chứng nhận/số serial và cộng cả hai giá trị.
- Mỗi facility đều lấy toàn bộ giá trị thẩm định của cùng tài sản.
- Không trừ nghĩa vụ ưu tiên hoặc khoản bảo đảm đã cấp cho facility khác.
- Phân bổ toàn bộ giá trị đủ điều kiện nhưng vẫn hiển thị phần chưa phân bổ.
- Giải chấp một facility nhưng không cập nhật lại phân bổ của các facility còn lại.
- Định giá lại tài sản ở một hồ sơ nhưng không cập nhật các nghĩa vụ đang dùng chung.
- Không kiểm tra tài sản đã được dùng bảo đảm ngoài hệ thống hoặc tại tổ chức tín dụng khác.

Quy tắc kiểm soát:

\[
\sum Allocations_{Collateral\ i} \le Eligible\ Value_{Collateral\ i}
\]

Nếu chính sách yêu cầu coverage ratio lớn hơn 100%, cần so sánh giá trị phân bổ với secured exposure theo tỷ lệ đó; không dùng tổng giá trị thẩm định chưa haircut để chứng minh coverage.

## 11. Hạn mức còn lại và khả năng giải ngân

Hạn mức còn lại không giống dư nợ hiện tại. Đặc biệt, với facility non-revolving, khoản gốc đã trả không tự động làm tăng phần cam kết chưa sử dụng.

| Chỉ tiêu | Cách hiểu |
|---|---|
| Approved limit | Tổng hạn mức được phê duyệt. |
| Cumulative disbursement | Tổng giải ngân lũy kế trong facility. |
| Outstanding principal | Dư nợ gốc còn phải thu sau các khoản trả gốc. |
| Undrawn commitment | Phần hạn mức chưa từng giải ngân hoặc còn được phép rút theo hợp đồng. |
| Collateral headroom | Phần giá trị bảo đảm còn có thể hỗ trợ thêm dư nợ theo coverage requirement. |
| Available to draw | Phần có thể giải ngân sau khi áp dụng hạn mức, collateral, điều kiện, covenant và các giới hạn khác. |

Với facility non-revolving, cách tính minh họa:

\[
Undrawn\ Commitment = Approved\ Limit - Cumulative\ Disbursement - Cancelled\ Commitment
\]

Với facility revolving, hạn mức khả dụng có thể tính theo dư nợ gốc cộng các khoản đã cam kết nhưng chưa giải ngân, sau khi trừ các khoản giữ và áp dụng điều kiện hợp đồng. Phải dùng đúng định nghĩa trong hợp đồng, không lấy một công thức cho cả hai loại.

Khả năng giải ngân tối đa tại một thời điểm có thể được giới hạn bởi mức nhỏ nhất trong: yêu cầu giải ngân, undrawn commitment, collateral headroom, hạn mức khách hàng còn lại và số tiền đủ điều kiện sau khi kiểm tra điều kiện giải ngân. Đây là mô hình kiểm soát; chính sách cụ thể có thể dùng borrowing base hoặc tỷ lệ bảo đảm riêng.

## 12. Điều kiện tiên quyết cấp facility và điều kiện từng drawdown

Điều kiện tiên quyết của facility có thể được hoàn thành một lần; điều kiện theo từng drawdown phải được kiểm tra lại ở mỗi lần rút vốn.

| Loại điều kiện | Ví dụ | Tần suất kiểm tra |
|---|---|---|
| Điều kiện pháp lý facility | Hợp đồng tín dụng/bảo đảm có hiệu lực, đăng ký bảo đảm hoàn tất. | Trước giải ngân đầu tiên và khi có thay đổi. |
| Điều kiện khách hàng | Hồ sơ pháp nhân, tài khoản, chữ ký, ủy quyền còn hiệu lực. | Khi mở facility và khi có thay đổi/sự kiện cần rà soát. |
| Điều kiện tài sản | Định giá, bảo hiểm, quyền sở hữu, thứ tự ưu tiên và phân bổ. | Trước lần giải ngân và theo lịch giám sát. |
| Điều kiện mục đích | Hợp đồng mua bán, hóa đơn, tiến độ dự án, chứng từ vốn đối ứng. | Từng drawdown theo mục đích. |
| Điều kiện tài chính | Không vi phạm covenant, không có sự kiện vi phạm, tỷ lệ nợ/EBITDA hoặc DSCR đạt mức. | Trước từng lần giải ngân và theo kỳ. |
| Điều kiện hạn mức | Facility còn hiệu lực, còn undrawn commitment và không vượt giới hạn tập trung. | Từng drawdown. |
| Điều kiện phê duyệt | Người duyệt đúng thẩm quyền; ngoại lệ có phê duyệt riêng. | Từng drawdown/điều chỉnh trọng yếu. |
| Điều kiện thanh toán | Tài khoản nhận, nhà cung cấp và chứng từ đúng hợp đồng. | Từng lần giải ngân. |

Không coi việc đã giải ngân lần đầu là bằng chứng rằng mọi điều kiện cho lần thứ hai/thứ ba vẫn còn hiệu lực. Một covenant có thể bị vi phạm hoặc tài sản có thể giảm giá giữa hai lần giải ngân.

## 13. Quy trình xử lý từng đề nghị giải ngân

Trước mỗi drawdown, ngân hàng cần thực hiện các kiểm tra theo cùng một mốc dữ liệu.

1. Nhận đề nghị giải ngân và xác định Drawdown ID, Facility ID, Loan ID.
2. Kiểm tra người yêu cầu, chữ ký, thẩm quyền và tính toàn vẹn chứng từ.
3. Kiểm tra facility còn hiệu lực, đúng mục đích và còn thời gian rút vốn.
4. Tính undrawn commitment theo loại revolving/non-revolving.
5. Kiểm tra dư nợ hiện tại, khoản đã cam kết chưa giải ngân và các khoản quá hạn.
6. Kiểm tra covenant, sự kiện vi phạm và điều kiện tiên quyết còn hiệu lực.
7. Cập nhật giá trị tài sản, haircut, phân bổ đang dùng và collateral headroom.
8. Kiểm tra tài sản dùng chung với các facility khác; không tính trùng giá trị.
9. Tính số tiền tối đa được giải ngân sau các giới hạn.
10. Kiểm tra mục đích, hóa đơn, bên nhận tiền và tài khoản nhận.
11. Kiểm tra lãi suất, phí, ngày giải ngân và lịch trả nợ của tranche mới.
12. Trình đúng cấp phê duyệt; ghi rõ ngoại lệ nếu có.
13. Ghi nhận giải ngân, tạo lịch nợ và bút toán riêng cho drawdown.
14. Cập nhật dư nợ, hạn mức còn lại, phân bổ tài sản và hồ sơ sau giải ngân.

Nếu collateral headroom hoặc undrawn commitment không đủ, chỉ được giải ngân một phần khi hợp đồng/chỉ thị cho phép và khách hàng xác nhận. Không tự giảm số tiền đề nghị mà không lưu sự chấp thuận hoặc phê duyệt phù hợp.

## 14. Phân quyền và phê duyệt nhiều lần giải ngân

Quyết định cấp facility và phê duyệt drawdown có thể thuộc các cấp khác nhau. Cần xác định phần nào đã được phê duyệt trước và phần nào phải xét lại.

| Vai trò | Trách nhiệm nghiệp vụ |
|---|---|
| Relationship/credit officer | Tiếp nhận nhu cầu, kiểm tra hồ sơ khách hàng và đề nghị giải ngân. |
| Credit analyst | Kiểm tra hạn mức, dư nợ, tài sản, covenant và điều kiện. |
| Collateral/legal officer | Xác minh quyền tài sản, định giá, đăng ký, thứ tự ưu tiên và giải chấp. |
| Checker | Kiểm tra dữ liệu drawdown, phép tính và chứng từ. |
| Approver/credit authority | Duyệt theo thẩm quyền, nhất là ngoại lệ hoặc thay đổi điều kiện. |
| Operations/disbursement | Thực hiện chuyển tiền và ghi nhận bút toán sau khi đủ điều kiện. |
| Loan servicing | Theo dõi dư nợ, lãi, lịch trả nợ, quá hạn và covenant. |

Người lập không tự phê duyệt nếu nguyên tắc maker-checker yêu cầu tách biệt. Nếu thay đổi số tiền, mục đích, tài sản phân bổ, người nhận hoặc ngày giải ngân sau phê duyệt, phải xác định có cần phê duyệt lại hay không; không sử dụng lượt duyệt của phiên bản cũ cho nội dung mới.

## 15. Giải ngân trực tiếp cho bên vay hay nhà cung cấp

Phương thức giải ngân phải phù hợp mục đích và điều khoản hợp đồng.

| Phương thức | Hồ sơ cần đối chiếu |
|---|---|
| Ghi có tài khoản bên vay | Tài khoản đứng tên bên vay, quyền nhận tiền và mục đích được phê duyệt. |
| Chuyển trực tiếp nhà cung cấp | Hợp đồng mua bán, hóa đơn, tiến độ giao hàng, tài khoản nhà cung cấp và xác nhận thanh toán. |
| Giải ngân nhiều người thụ hưởng | Danh sách người nhận, tỷ lệ/số tiền, chứng từ và tổng số tiền không vượt drawdown. |
| Giải ngân theo tiến độ | Biên bản nghiệm thu, xác nhận khối lượng, vốn đối ứng và điều kiện từng giai đoạn. |
| Giải ngân ngoại tệ | Đồng tiền, tỷ giá, mục đích, quy định ngoại hối và số tiền quy đổi. |

Nếu khoản vay phải thanh toán cho nhà cung cấp, không chuyển vào tài khoản cá nhân/đơn vị khác chỉ dựa trên yêu cầu miệng. Thay đổi người thụ hưởng là thay đổi trọng yếu và cần xác minh/phê duyệt theo quy định.

## 16. Theo dõi từng drawdown và dư nợ hợp nhất

Mỗi drawdown cần lưu dư nợ đầu kỳ, giải ngân, trả gốc, điều chỉnh và dư nợ cuối kỳ. Tổng dư nợ facility phải bằng tổng dư nợ các tranche liên quan, sau khi loại trừ các khoản chuyển/điều chỉnh nội bộ.

| Chỉ tiêu | Cấp drawdown | Cấp facility |
|---|---|---|
| Số tiền giải ngân | Ghi riêng từng lần. | Tổng lũy kế tất cả drawdown. |
| Dư nợ gốc | Theo dõi theo tranche nếu điều khoản khác nhau. | Tổng dư nợ gốc các tranche. |
| Lãi suất | Có thể khác nhau theo ngày giải ngân/điều khoản. | Không nên gộp thành một rate nếu các tranche khác nhau. |
| Ngày đáo hạn | Có thể khác theo từng lần giải ngân. | Facility có ngày hết hiệu lực/rút vốn riêng. |
| Lịch trả nợ | Lịch riêng hoặc phân bổ theo tranche. | Tổng nghĩa vụ đến hạn theo kỳ. |
| Tài sản bảo đảm | Có thể phân bổ một phần giá trị chung. | Theo dõi tổng phân bổ và coverage của toàn facility/nhóm nghĩa vụ. |

Nếu tất cả tranche có cùng lãi suất, ngày trả và điều kiện, ngân hàng có thể hiển thị một lịch tổng hợp. Tuy nhiên dữ liệu gốc vẫn phải cho phép tái lập số dư và lãi từng drawdown.

## 17. Bút toán khi giải ngân từng lần

Giải ngân tạo tài sản cho vay và giảm tiền/ghi nhận nghĩa vụ thanh toán của ngân hàng. Mỗi drawdown phải có Journal ID riêng hoặc tham chiếu riêng trong nhóm bút toán.

Ví dụ giải ngân D1 1,2 tỷ VND vào tài khoản thanh toán bên vay:

```text
Nợ: Cho vay khách hàng - gốc D1                 1.200.000.000
  Có: Tiền gửi thanh toán khách hàng/Clearing    1.200.000.000
```

Ví dụ giải ngân trực tiếp nhà cung cấp:

```text
Nợ: Cho vay khách hàng - gốc D2                   800.000.000
  Có: Tiền gửi thanh toán/Clearing nhà cung cấp   800.000.000
```

Tên tài khoản GL cụ thể phụ thuộc sơ đồ kế toán của ngân hàng. Điều bắt buộc là mỗi lần giải ngân có số tiền, đồng tiền, tài khoản đối ứng, ngày hạch toán, ngày giá trị, Loan ID, Drawdown ID và chứng từ liên quan.

Việc nhận tài sản bảo đảm thường được theo dõi trong hồ sơ/quản lý tài sản và tài khoản ngoại bảng hoặc sổ theo dõi cam kết theo chính sách kế toán. Không ghi tăng tiền cho vay chỉ vì đã ký hợp đồng bảo đảm; tài sản bảo đảm không phải tiền giải ngân.

## 18. Lãi suất và accrual theo từng tranche

Các lần giải ngân có ngày bắt đầu tính lãi khác nhau; lãi suất có thể cố định hoặc thay đổi theo kỳ. Vì vậy không lấy tổng dư nợ facility nhân một lãi suất duy nhất nếu các tranche có điều khoản khác nhau.

Với lãi đơn theo Actual/365, công thức minh họa:

\[
Interest_i = Principal_i \times AnnualRate_i \times \frac{EligibleDays_i}{365}
\]

Nếu gốc thay đổi do trả nợ, phải chia khoảng tính theo số dư từng thời đoạn. Nếu lãi suất thay đổi, chia tiếp theo từng khoảng rate. Hồ sơ tính lãi phải giữ Drawdown ID, gốc, lãi suất, số ngày, day-count basis và quy tắc làm tròn.

Ví dụ: D1 giải ngân 1,2 tỷ từ 02/01 với lãi 9%; D2 giải ngân 800 triệu từ 01/02 với lãi 9,5%; D3 giải ngân 1,9 tỷ từ 15/03 với lãi 10%. Không tính lãi D2 trước 01/02 hoặc D3 trước 15/03. Nếu 200 triệu gốc được trả vào D1 ngày 01/03, từ ngày đó lãi D1 chỉ tính trên gốc còn lại 1 tỷ.

## 19. Thu nợ và phân bổ trả gốc theo tranche

Khi khách hàng trả một khoản tiền, phải xác định thứ tự phân bổ vào lãi, phí, gốc quá hạn, gốc đến hạn và tranche cụ thể theo hợp đồng/chính sách.

| Cấu phần | Câu hỏi cần xác định |
|---|---|
| Lãi đến hạn | Lãi của tranche nào, kỳ nào, rate nào và ngày nào? |
| Phí | Phí quản lý, phí cam kết chưa giải ngân hoặc phí trả nợ trước hạn có phát sinh không? |
| Gốc đến hạn | Khoản gốc theo lịch tranche nào đến hạn? |
| Gốc quá hạn | Phần nào đã chuyển quá hạn và áp dụng lãi quá hạn từ ngày nào? |
| Trả trước hạn | Khách hàng chỉ định tranche nào hay ngân hàng áp dụng waterfall? |
| Tất toán một tranche | Có giải phóng phần collateral allocation tương ứng hay vẫn bảo đảm nghĩa vụ khác? |

Không tự phân bổ khoản trả gốc vào tranche có lãi suất cao nhất hoặc thấp nhất nếu hợp đồng không cho phép. Nếu khách hàng chỉ định trả D1, hồ sơ phải lưu chỉ thị và cập nhật dư nợ D1; D2/D3 không bị giảm theo.

## 20. Quản lý tài sản bảo đảm dùng chung qua vòng đời khoản vay

Tài sản dùng chung cần được quản lý đồng thời ở cấp tài sản và cấp nghĩa vụ. Khi một facility tăng dư nợ, trả nợ, thay đổi hạn mức hoặc vi phạm, tất cả facility cùng dùng tài sản phải được đánh giá lại.

| Sự kiện | Kiểm soát cần thực hiện |
|---|---|
| Tạo facility mới | Kiểm tra tài sản đã dùng ở đâu, giá trị còn khả dụng và quyền bảo đảm có bao trùm nghĩa vụ mới không. |
| Giải ngân thêm | Tính lại collateral headroom và coverage sau drawdown. |
| Trả gốc | Cập nhật secured exposure; không tự giải phóng tài sản nếu nghĩa vụ khác vẫn được bảo đảm. |
| Tăng/giảm giá trị tài sản | Định giá lại và phân bổ lại theo phê duyệt; thông báo nếu coverage thiếu. |
| Tài sản bị hư hỏng/mất bảo hiểm | Giảm giá trị đủ điều kiện hoặc dừng giải ngân theo điều kiện. |
| Bổ sung tài sản | Xác minh pháp lý, định giá, đăng ký và phân bổ trước khi tính vào headroom. |
| Thay thế tài sản | Chỉ giải chấp tài sản cũ sau khi tài sản mới đủ hiệu lực và đạt coverage. |
| Giải chấp một phần | Kiểm tra nghĩa vụ còn lại và tài sản có còn đủ bảo đảm sau giải chấp. |
| Xử lý tài sản | Áp dụng thứ tự ưu tiên, chi phí xử lý và waterfall phân chia tiền thu hồi. |

## 21. Coverage ratio và collateral headroom

Coverage ratio cho biết giá trị tài sản được phân bổ có đáp ứng yêu cầu bảo đảm cho dư nợ/cam kết hay không.

\[
Coverage\ Ratio = \frac{Allocated\ Eligible\ Collateral\ Value}{Secured\ Exposure} \times 100\%
\]

Nếu chính sách yêu cầu coverage tối thiểu 100%, giá trị phân bổ 3,7 tỷ chỉ hỗ trợ tối đa 3,7 tỷ exposure theo giả định không có hệ số bổ sung. Nếu yêu cầu 120%, exposure tối đa chỉ là 3,7/1,2 ≈ 3,083 tỷ. Phải dùng đúng cơ sở exposure: dư nợ hiện tại, dư nợ cộng cam kết chưa giải ngân hay nghĩa vụ tối đa theo hợp đồng.

Collateral headroom theo mô hình coverage đơn giản:

\[
Collateral\ Headroom = \frac{Allocated\ Eligible\ Value}{Required\ Coverage} - Current\ Secured\ Exposure
\]

Không được giải ngân chỉ vì facility còn undrawn commitment nếu collateral headroom không đủ. Ngược lại, còn tài sản chưa phân bổ không có nghĩa facility còn hạn mức nếu đã hết commitment.

## 22. Case study: một facility có nhiều lần giải ngân, dùng tài sản chung

Các dữ kiện dưới đây là giả định học tập. Hãy dùng cùng đơn vị VND và cùng ngày nghiệp vụ; không cộng tài sản đã phân bổ cho facility khác lần thứ hai.

### 22.1. Các bên và facility

| Thuộc tính | Dữ kiện |
|---|---|
| Bên vay | Công ty An Phát, CIF C-1008 |
| Facility mới | F-B-2026-015 |
| Hạn mức phê duyệt | 5.000.000.000 VND |
| Loại hạn mức | Non-revolving, thời hạn rút vốn đến 30/06/2026 |
| Mục đích | Thanh toán thiết bị và vốn lưu động theo chứng từ |
| Coverage tối thiểu trong case | 100% dư nợ gốc được bảo đảm |
| Lãi suất các tranche | Theo từng lần giải ngân, khác nhau như bảng dưới |
| Facility hiện hữu | F-A-2025-022, dư nợ được bảo đảm 4.500.000.000 VND |

### 22.2. Tài sản bảo đảm

| Collateral ID | Tài sản | Giá trị thẩm định | Haircut | Giá trị đủ điều kiện |
|---|---|---:|---:|---:|
| C-01 | Nhà xưởng và quyền sử dụng đất | 10.000.000.000 | 30% | 7.000.000.000 |
| C-02 | Máy móc thiết bị | 2.000.000.000 | 40% | 1.200.000.000 |
| **Tổng** |  | **12.000.000.000** |  | **8.200.000.000** |

Giả định C-01 có hồ sơ bảo đảm hợp lệ và được dùng chung theo thỏa thuận cross-collateral có hiệu lực, cùng thứ tự ưu tiên giữa hai facility. Giá trị đủ điều kiện 7 tỷ của C-01 đã phân bổ 4,5 tỷ cho F-A; phần còn lại 2,5 tỷ có thể phân bổ cho F-B. C-02 được phân bổ 1,2 tỷ cho F-B.

| Tài sản | Giá trị đủ điều kiện | Phân bổ F-A | Phân bổ F-B | Chưa phân bổ |
|---|---:|---:|---:|---:|
| C-01 | 7.000.000.000 | 4.500.000.000 | 2.500.000.000 | 0 |
| C-02 | 1.200.000.000 | 0 | 1.200.000.000 | 0 |
| **Tổng** | **8.200.000.000** | **4.500.000.000** | **3.700.000.000** | **0** |

F-B có giá trị tài sản được phân bổ 3,7 tỷ. C-01 không còn headroom để cấp cho facility khác trong mô hình phân bổ này; C-02 cũng đã phân bổ hết. Nếu muốn cấp thêm một facility, ngân hàng phải bổ sung tài sản, tăng giá trị đủ điều kiện sau định giá, giảm nghĩa vụ đang được bảo đảm hoặc có cơ chế chia sẻ được phê duyệt và hợp pháp.

### 22.3. Các lần giải ngân của F-B

| Drawdown ID | Ngày giải ngân | Số tiền | Lãi suất giả định | Người nhận |
|---|---|---:|---:|---|
| D1 | 02/01/2026 | 1.200.000.000 | 9,0%/năm | Tài khoản Công ty An Phát |
| D2 | 01/02/2026 | 800.000.000 | 9,5%/năm | Nhà cung cấp thiết bị |
| D3 đề nghị | 15/03/2026 | 2.000.000.000 | 10,0%/năm | Nhà cung cấp theo hóa đơn |

Trước D3, An Phát đã trả 200.000.000 VND gốc vào ngày 01/03/2026; theo chỉ thị và waterfall trong case, khoản trả được phân bổ vào D1. Vì vậy:

| Chỉ tiêu trước D3 | Số tiền |
|---|---:|
| Tổng giải ngân lũy kế D1 + D2 | 2.000.000.000 |
| Gốc đã trả | 200.000.000 |
| Dư nợ gốc hiện tại | 1.800.000.000 |
| Undrawn commitment non-revolving | 5.000.000.000 - 2.000.000.000 = 3.000.000.000 |
| Giá trị tài sản phân bổ F-B | 3.700.000.000 |
| Collateral headroom tại coverage 100% | 3.700.000.000 - 1.800.000.000 = 1.900.000.000 |

### 22.4. Quyết định đối với D3

D3 đề nghị 2 tỷ, nhưng collateral headroom chỉ còn 1,9 tỷ. Undrawn commitment là 3 tỷ nên không phải giới hạn chặn; collateral headroom mới là giới hạn thấp hơn.

\[
Maximum\ D3 = \min(2.000.000.000, 3.000.000.000, 1.900.000.000) = 1.900.000.000\ VND
\]

Nếu hợp đồng cho phép giải ngân một phần và khách hàng xác nhận, D3 có thể được phê duyệt 1,9 tỷ. Nếu hợp đồng yêu cầu giải ngân toàn bộ 2 tỷ, ngân hàng phải từ chối/chờ bổ sung tài sản hoặc giảm nghĩa vụ theo thỏa thuận; không tự ghi nợ 2 tỷ khi coverage chỉ đủ 1,9 tỷ.

Sau khi giải ngân 1,9 tỷ:

| Chỉ tiêu sau D3 | Số tiền |
|---|---:|
| Tổng giải ngân lũy kế | 1.200.000.000 + 800.000.000 + 1.900.000.000 = 3.900.000.000 |
| Gốc đã trả | 200.000.000 |
| Dư nợ gốc | 3.700.000.000 |
| Undrawn commitment non-revolving | 5.000.000.000 - 3.900.000.000 = 1.100.000.000 |
| Giá trị tài sản phân bổ F-B | 3.700.000.000 |
| Coverage ratio | 3.700.000.000 / 3.700.000.000 = 100% |
| Collateral headroom | 0 |

Khoản trả gốc 200 triệu không khôi phục undrawn commitment vì facility là non-revolving. Nó làm giảm dư nợ hiện tại và có thể tạo collateral headroom, nhưng trong case này headroom đã được dùng để hỗ trợ D3.

## 23. Tính lãi theo từng lần giải ngân trong case

Giả định Actual/365, lãi đơn, tính ngày đầu và loại trừ ngày cuối theo chênh lệch ngày; chưa có thay đổi lãi suất; khoản trả gốc 200 triệu vào D1 có hiệu lực từ 01/03/2026. Tính đến 31/03/2026:

| Drawdown/tranche | Khoảng tính | Gốc tính lãi | Rate | Số ngày |
|---|---|---:|---:|---:|
| D1 | 02/01–01/03 | 1.200.000.000 | 9,0% | 58 |
| D1 | 01/03–31/03 | 1.000.000.000 | 9,0% | 30 |
| D2 | 01/02–31/03 | 800.000.000 | 9,5% | 58 |
| D3 | 15/03–31/03 | 1.900.000.000 | 10,0% | 16 |

Lãi minh họa:

\[
I_{D1} = 1.200.000.000 \times 9\% \times \frac{58}{365} + 1.000.000.000 \times 9\% \times \frac{30}{365}
\]

\[
I_{D2} = 800.000.000 \times 9,5\% \times \frac{58}{365}
\]

\[
I_{D3} = 1.900.000.000 \times 10\% \times \frac{16}{365}
\]

| Tranche | Lãi accrual xấp xỉ |
|---|---:|
| D1 | 24.558.904 VND |
| D2 | 12.076.712 VND |
| D3 | 8.328.767 VND |
| **Tổng** | **44.964.383 VND** |

Số làm tròn trong bảng có thể lệch 1 VND so với tổng làm tròn từ số chưa làm tròn, tùy quy tắc làm tròn theo từng tranche hay toàn facility. Hệ thống phải áp dụng một quy tắc đã được sản phẩm/kế toán quy định, không tự chọn cách làm tròn để khớp tổng.

## 24. Bút toán thu nợ và cập nhật dư nợ

Giả định khoản trả 200 triệu ngày 01/03 được phân bổ toàn bộ vào gốc D1:

```text
Nợ: Tiền gửi thanh toán khách hàng/Clearing       200.000.000
  Có: Cho vay khách hàng - gốc D1                 200.000.000
```

Sau bút toán, dư nợ D1 giảm từ 1,2 tỷ xuống 1 tỷ; D2 vẫn 800 triệu. Khi giải ngân D3 1,9 tỷ:

```text
Nợ: Cho vay khách hàng - gốc D3                 1.900.000.000
  Có: Tiền gửi thanh toán/Clearing người nhận   1.900.000.000
```

Lãi phải thu được ghi nhận theo từng tranche theo chính sách kế toán, ví dụ:

```text
Nợ: Lãi cho vay phải thu                         44.964.383
  Có: Thu nhập lãi cho vay                       44.964.383
```

Định khoản và thời điểm ghi nhận thực tế theo sơ đồ tài khoản, phương pháp kế toán và chính sách accrual của ngân hàng. Cần giữ chi tiết lãi D1/D2/D3 để khi khách hàng trả một phần có thể phân bổ đúng.

## 25. Thay đổi tài sản bảo đảm và giải chấp một phần

Khi khách hàng trả một phần dư nợ hoặc muốn rút một tài sản ra khỏi gói bảo đảm, không tự động giải chấp theo tỷ lệ số gốc đã trả. Phải kiểm tra coverage của tất cả nghĩa vụ còn lại được bảo đảm bằng tài sản đó.

Ví dụ C-01 đang phân bổ 4,5 tỷ cho F-A và 2,5 tỷ cho F-B. Nếu F-A trả 1 tỷ, phần giá trị được phân bổ có thể được xem xét giảm nhưng chỉ khi hợp đồng, thứ tự ưu tiên và coverage cho phép. Nếu F-B đang sử dụng toàn bộ 3,7 tỷ collateral allocation và dư nợ bằng 3,7 tỷ, không thể giải phóng C-02 hoặc giảm phân bổ F-B mà không bổ sung tài sản/giảm dư nợ.

Trước giải chấp cần:

- Xác nhận nghĩa vụ nào được trả hết và nghĩa vụ nào còn được tài sản bảo đảm.
- Kiểm tra các facility/loan khác có cùng Collateral ID.
- Tính lại coverage sau khi giảm phân bổ hoặc giải chấp.
- Kiểm tra quyền của bên nhận bảo đảm, chủ sở hữu và bên đồng bảo đảm.
- Có phê duyệt đúng thẩm quyền và xác nhận không còn nghĩa vụ được bảo đảm (nếu giải chấp toàn bộ).
- Cập nhật đăng ký bảo đảm, hồ sơ tài sản, phân bổ nội bộ và trạng thái tài sản.

Nếu thay thế tài sản, chỉ giải chấp tài sản cũ sau khi tài sản mới đã được xác minh, định giá, đăng ký và đưa vào phân bổ hợp lệ.

## 26. Theo dõi covenant và điều kiện giữa các lần giải ngân

Giữa D1 và D2/D3, điều kiện khách hàng có thể thay đổi. Hồ sơ phải thể hiện kết quả kiểm tra theo thời điểm.

| Điều kiện | Bằng chứng/kiểm tra |
|---|---|
| Không có sự kiện vi phạm | Quá hạn, vi phạm nghĩa vụ, tranh chấp hoặc sự kiện vi phạm chéo. |
| DSCR/khả năng trả nợ | Báo cáo tài chính, dòng tiền và kỳ đo lường theo hợp đồng. |
| Tỷ lệ nợ/vốn chủ sở hữu | Số liệu tài chính được xác nhận và công thức covenant. |
| Mục đích sử dụng vốn | Hóa đơn, hợp đồng, chứng từ thanh toán và kiểm tra sau giải ngân. |
| Bảo hiểm tài sản | Hiệu lực, giá trị bảo hiểm, bên thụ hưởng và phí đã thanh toán. |
| Giá trị tài sản | Báo cáo định giá lại, haircut và collateral headroom. |
| Thuế/pháp lý | Nghĩa vụ thuế, tranh chấp, giấy phép và điều kiện pháp lý của dự án. |

Nếu covenant bị vi phạm, phải xác định hậu quả theo hợp đồng: dừng giải ngân, yêu cầu khắc phục, xin waiver, tăng tài sản bảo đảm hoặc thu hồi nợ. Không bỏ qua vi phạm chỉ vì facility còn hạn mức.

## 27. Quản lý khoản giải ngân bị hủy, chưa sử dụng hoặc timeout

Yêu cầu giải ngân có thể bị hủy trước khi ghi sổ, bị từ chối do thiếu điều kiện hoặc timeout sau khi ngân hàng đã chuyển tiền. Các trường hợp phải phân biệt rõ.

| Tình huống | Xử lý |
|---|---|
| Đề nghị chưa phê duyệt bị rút | Hủy request; không tạo dư nợ và không tiêu thụ commitment nếu chưa cam kết theo hợp đồng. |
| Đã phê duyệt nhưng chưa giải ngân | Hủy/giảm commitment theo quyền; cập nhật undrawn commitment. |
| Đã ghi nợ khoản vay nhưng chuyển tiền lỗi | Kiểm tra tài khoản đối ứng/clearing; không tạo drawdown mới khi kết quả chưa rõ. |
| Chuyển tiền timeout | Tra cứu Drawdown ID, Journal ID và tài khoản nhận; retry cùng mã nếu cần. |
| Người nhận trả tiền | Ghi nhận return/đảo bút toán theo kết quả thực nhận; cập nhật dư nợ/commitment theo chính sách. |
| Khách hàng không sử dụng phần còn lại | Hủy phần commitment chưa rút theo hợp đồng; tính phí cam kết nếu có. |

Không giải phóng tài sản bảo đảm chỉ vì một drawdown chưa được thực hiện nếu facility/loan khác vẫn sử dụng tài sản đó.

## 28. Phân biệt retry cùng drawdown và lần giải ngân độc lập

Một yêu cầu giải ngân có thể được gửi lại do timeout. Retry phải dùng cùng mã yêu cầu gốc và trả trạng thái đã có; không tạo dư nợ hoặc chuyển tiền lần hai.

| Tiêu chí | Retry cùng drawdown | Drawdown độc lập mới |
|---|---|---|
| Ý định | Một lần rút vốn được gửi lại do chưa nhận phản hồi. | Khách hàng đề nghị một lần giải ngân khác. |
| Drawdown ID/Request ID | Cùng mã gốc/idempotency key. | Mã drawdown/request riêng và chứng từ riêng. |
| Số tiền | Cùng số tiền/nội dung đã yêu cầu. | Có thể khác số tiền, ngày, người nhận hoặc mục đích theo facility. |
| Commitment | Chỉ tiêu thụ một lần. | Tiêu thụ thêm theo hạn mức còn lại. |
| Dư nợ | Chỉ tăng một lần nếu đã giải ngân. | Tăng theo số tiền thực giải ngân mới. |
| Bút toán | Một bộ bút toán gốc. | Một bộ bút toán riêng và lịch lãi riêng. |
| Tài sản bảo đảm | Không tạo phân bổ mới cho cùng ý định. | Kiểm tra collateral headroom và phân bổ trước khi giải ngân. |

Không coi message ID khác nhau là drawdown mới nếu Request ID/Drawdown ID gốc giống nhau. Ngược lại, hai đề nghị giải ngân có chứng từ và xác nhận riêng không được gộp thành retry chỉ vì cùng Facility ID.

## 29. Nhiều facility dùng chung tài sản và nghĩa vụ liên đới

Khi một tài sản bảo đảm cho nhiều facility, hồ sơ phải xác định rõ phạm vi nghĩa vụ: chỉ một loan cụ thể, toàn bộ nghĩa vụ theo một facility, hay mọi nghĩa vụ hiện tại/tương lai của khách hàng trong phạm vi cross-collateral.

| Cấu trúc | Điểm cần xác định |
|---|---|
| Một tài sản bảo đảm nhiều khoản vay cùng khách hàng | Tổng giá trị đủ điều kiện, allocation, coverage và thứ tự ưu tiên. |
| Một tài sản bảo đảm khoản vay của công ty mẹ và công ty con | Quyền bên thứ ba, nghị quyết, phạm vi nghĩa vụ và hiệu lực thực thi. |
| Nhiều tài sản bảo đảm một facility | Giá trị tổng hợp sau haircut, ưu tiên và điều kiện thay thế từng tài sản. |
| Một tài sản bảo đảm nhiều ngân hàng | Thứ tự đăng ký, pari passu/intercreditor agreement và waterfall xử lý. |
| Tài sản bảo đảm nghĩa vụ hiện tại và tương lai | Phạm vi mô tả nghĩa vụ trong hợp đồng và giới hạn pháp lý. |

Nếu nhiều ngân hàng cùng nhận bảo đảm, ngân hàng phải biết thứ tự ưu tiên và cách phân chia tiền xử lý. Không giả định mỗi ngân hàng được tính toàn bộ giá trị tài sản vào coverage riêng.

## 30. Đối soát hồ sơ, dư nợ và tài sản bảo đảm

Đối soát phải nối facility, drawdown, loan account, tài sản và GL.

Đối chiếu tối thiểu:

1. Facility ID, Loan ID, Drawdown ID và quyết định phê duyệt.
2. Hạn mức phê duyệt, tổng giải ngân lũy kế, dư nợ gốc, undrawn commitment và ngày hết hiệu lực.
3. Mỗi drawdown có chứng từ, người nhận, ngày giá trị, lãi suất và lịch trả nợ.
4. Tổng dư nợ facility bằng tổng dư nợ các tranche theo cùng snapshot.
5. Khoản trả gốc được phân bổ đúng tranche và không giảm nhầm tranche khác.
6. Collateral ID duy nhất, chủ sở hữu, giá trị thẩm định, haircut và giá trị đủ điều kiện.
7. Tổng allocation cho mỗi tài sản không vượt giá trị đủ điều kiện sau ưu tiên/khấu trừ.
8. Allocation cho facility khớp secured exposure và coverage requirement.
9. Hồ sơ pháp lý, đăng ký, thứ tự ưu tiên và thỏa thuận cross-collateral còn hiệu lực.
10. Thay đổi định giá, bảo hiểm, phong tỏa, tranh chấp và giải chấp đã cập nhật vào mọi facility liên quan.
11. Bút toán giải ngân, thu gốc, accrual/thu lãi, phí và GL có tham chiếu Drawdown ID.
12. Các yêu cầu retry/timeout và trạng thái chuyển tiền được tra cứu theo mã gốc.

Sai lệch cần phát hiện:

- Một Collateral ID bị tạo thành hai tài sản và tính trùng giá trị.
- Một tài sản được phân bổ vượt giá trị đủ điều kiện.
- Facility dùng tài sản nhưng không nằm trong phạm vi nghĩa vụ của hợp đồng bảo đảm.
- Thứ tự ưu tiên hoặc đăng ký chưa hoàn tất nhưng đã tính đủ coverage.
- Dư nợ facility không bằng tổng tranche.
- Trả gốc làm giảm nhầm tranche hoặc tự khôi phục hạn mức non-revolving.
- Drawdown retry tạo dư nợ/bút toán lần hai.
- Drawdown mới không kiểm tra lại collateral headroom/covenant.
- Giải chấp một phần làm facility khác thiếu bảo đảm.
- Lãi được tính trên toàn dư nợ bằng một rate dù các tranche khác rate/ngày giải ngân.
- Tài sản giảm giá nhưng các facility dùng chung không được rà soát.

## 31. Tải cao, nhiều lần giải ngân và tính đúng của hạn mức

Cuối kỳ giải ngân, nhiều đề nghị từ cùng khách hàng hoặc nhiều facility có thể được xử lý gần như đồng thời. Việc kiểm tra hạn mức và collateral headroom phải tính cả các drawdown đã được cam kết nhưng chưa ghi sổ theo định nghĩa của hợp đồng.

Yêu cầu nghiệp vụ:

- Mọi lần giải ngân có Drawdown ID/Request ID ổn định; retry cùng mã không tạo dư nợ hoặc chuyển tiền lần hai.
- Các drawdown độc lập phải có chỉ thị và chứng từ riêng, tiêu thụ commitment riêng.
- Undrawn commitment phải được cập nhật sau mỗi lần cam kết/giải ngân/hủy theo loại revolving/non-revolving.
- Collateral allocation phải được kiểm tra trên trạng thái mới nhất của tất cả facility cùng dùng tài sản.
- Không cho hai drawdown đồng thời sử dụng cùng một phần collateral headroom hoặc cùng phần undrawn commitment.
- Khi trả gốc, chỉ cập nhật hạn mức được khôi phục nếu facility revolving cho phép; không tự khôi phục non-revolving.
- Giá trị tài sản, haircut, nghĩa vụ ưu tiên và coverage phải dùng cùng snapshot định giá/đăng ký.
- Nếu tài sản giảm giá hoặc phát sinh nghĩa vụ ưu tiên mới, phải tính lại headroom trước drawdown tiếp theo.
- Mỗi drawdown có bút toán gốc, lịch lãi, lịch trả nợ và tài khoản nhận riêng.
- Khi timeout, phải tra cứu Loan ID, Drawdown ID, Journal ID, tài khoản nhận và clearing trước khi retry.
- Mục tiêu p95/p99 cần quy định cho truy vấn facility, kiểm tra covenant, định giá/coverage, reserve commitment, phê duyệt, ghi sổ và cập nhật dư nợ.
- Báo cáo cuối ngày phải khớp commitment, drawdown, principal outstanding, lãi, allocation và GL.

Ví dụ: hai đề nghị giải ngân D3 1,5 tỷ và D4 1 tỷ cùng được gửi khi collateral headroom chỉ còn 1,9 tỷ. Nếu D3 cam kết 1,5 tỷ trước, D4 chỉ còn 0,4 tỷ headroom; không thể cùng chấp nhận đủ 2,5 tỷ dựa trên snapshot 1,9 tỷ cũ. Nếu D3 timeout sau khi đã ghi sổ, phải tra cứu mã gốc trước khi giải phóng headroom hoặc tạo yêu cầu khác.

## 32. Ngoại lệ nghiệp vụ thường gặp

| Ngoại lệ | Kiểm tra | Kết quả cần bảo đảm |
|---|---|---|
| Tài sản đã thế chấp facility khác | Collateral ID, allocation và hợp đồng bảo đảm. | Chỉ tính phần giá trị còn khả dụng; không đếm trùng. |
| Tài sản của bên thứ ba | Quyền sở hữu, nghị quyết/chấp thuận và hợp đồng bảo đảm. | Chỉ giải ngân khi quyền bảo đảm hợp lệ. |
| Định giá hết hạn | Ngày định giá và chính sách rà soát. | Định giá lại hoặc áp dụng giá trị theo quy tắc; không dùng giá cũ trái chính sách. |
| Tài sản giảm giá | Haircut mới, nghĩa vụ đang bảo đảm và coverage. | Dừng/giảm drawdown, bổ sung tài sản hoặc xin waiver. |
| Đăng ký bảo đảm chưa hoàn tất | Trạng thái đăng ký và điều kiện tiên quyết. | Không tính quyền ưu tiên như đã hoàn tất. |
| Dư nợ còn nhưng muốn giải chấp | Tất cả facility dùng chung tài sản. | Chỉ giải chấp nếu coverage nghĩa vụ còn lại vẫn đủ và có quyền. |
| Facility non-revolving đã trả gốc | Hợp đồng và loại hạn mức. | Không tự khôi phục undrawn commitment. |
| Lần giải ngân vượt collateral headroom | Giá trị allocation, secured exposure và coverage. | Từ chối/chờ/bổ sung tài sản; partial chỉ khi được phép và xác nhận. |
| Điều kiện giải ngân thay đổi | Covenant, quá hạn, sự kiện vi phạm và chứng từ. | Kiểm tra lại trước từng drawdown. |
| Hai drawdown cùng cam kết | Sequence, commitment và collateral headroom mới nhất. | Không vượt hạn mức hoặc dùng trùng tài sản. |
| Retry sau timeout | Drawdown ID, Request ID, Journal ID và tài khoản nhận. | Một lần giải ngân; trả trạng thái gốc. |
| Lãi suất khác nhau theo tranche | Ngày giải ngân, rate và số dư từng tranche. | Tính lãi riêng; không dùng một rate tổng hợp sai. |
| Thu nợ phân bổ sai tranche | Chỉ thị trả nợ và waterfall. | Điều chỉnh phân bổ có tham chiếu; giữ lịch sử. |

## 33. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận hồ sơ vay nhiều lần giải ngân và tài sản dùng chung được quản lý đúng ở cấp facility, drawdown, loan account và collateral.

| Mã | Điều kiện kiểm tra | Kết quả được chấp nhận |
|---|---|---|
| AC-01 | Tạo facility/hạn mức. | Có Facility ID, borrower, limit, currency, purpose, availability, maturity và revolving flag. |
| AC-02 | Tạo loan contract. | Loan ID liên kết đúng Facility ID và điều khoản lãi/trả nợ. |
| AC-03 | Tạo drawdown. | Mỗi lần có Drawdown ID, số tiền, ngày, người nhận, chứng từ và phê duyệt riêng. |
| AC-04 | Quản lý các bên. | Borrower, co-borrower, guarantor và collateral provider được phân vai, quyền ký rõ. |
| AC-05 | Hồ sơ tài sản. | Collateral ID duy nhất; có chủ sở hữu, pháp lý, định giá, bảo hiểm và trạng thái đăng ký. |
| AC-06 | Tài sản dùng chung. | Một hồ sơ tài sản gốc liên kết nhiều nghĩa vụ; không tạo bản sao để nhân giá trị. |
| AC-07 | Tính eligible value. | Áp dụng valuation, haircut, nghĩa vụ ưu tiên và khoản khấu trừ theo chính sách. |
| AC-08 | Phân bổ tài sản. | Tổng allocation không vượt eligible value; có Facility/Loan ID, effective date và priority. |
| AC-09 | Cross-collateral. | Hợp đồng bảo đảm bao phủ đúng các nghĩa vụ và quy định thứ tự/waterfall. |
| AC-10 | Tính collateral headroom. | Dùng allocation còn khả dụng và coverage requirement; không dùng toàn bộ market value. |
| AC-11 | Tính undrawn commitment. | Phân biệt revolving/non-revolving; trả gốc chỉ khôi phục hạn mức khi hợp đồng cho phép. |
| AC-12 | Xét khả năng giải ngân. | Số tiền được duyệt không vượt request, commitment, collateral headroom và các giới hạn khác. |
| AC-13 | Kiểm tra điều kiện trước giải ngân. | Điều kiện facility và điều kiện riêng drawdown được xác minh tại thời điểm thực hiện. |
| AC-14 | Covenant. | Vi phạm/waiver được ghi nhận; drawdown bị dừng hoặc tiếp tục theo phê duyệt. |
| AC-15 | Phê duyệt. | Maker-checker, thẩm quyền và phiên bản điều kiện đúng; thay đổi trọng yếu được duyệt lại. |
| AC-16 | Giải ngân nhiều người nhận. | Tổng chi tiết bằng drawdown; người nhận/tài khoản đúng chứng từ. |
| AC-17 | Bút toán giải ngân. | Mỗi drawdown có Journal ID, Nợ khoản vay, Có tài khoản nhận/clearing đúng số tiền. |
| AC-18 | Lãi theo tranche. | Tính theo ngày giải ngân, rate, principal, day-count và thay đổi dư nợ từng tranche. |
| AC-19 | Thu nợ gốc. | Phân bổ đúng tranche theo hợp đồng/chỉ thị; dư nợ tổng bằng tổng tranche. |
| AC-20 | Thu lãi/phí. | Đối chiếu kỳ, rate, phí và tài khoản GL; không tính trùng. |
| AC-21 | Định giá lại tài sản. | Thay đổi value/haircut cập nhật headroom cho mọi facility liên quan. |
| AC-22 | Giải chấp/thay thế tài sản. | Coverage các nghĩa vụ còn lại vẫn đạt; đăng ký và phê duyệt hoàn tất trước release. |
| AC-23 | Retry cùng drawdown. | Cùng idempotency key chỉ tạo một lần giải ngân và một bộ bút toán. |
| AC-24 | Hai drawdown độc lập đồng thời. | Hai mã riêng; commitment và collateral headroom được cập nhật tuần tự, không vượt giới hạn. |
| AC-25 | Timeout/kết quả chưa rõ. | Tra cứu Drawdown ID, Journal ID, tài khoản nhận và clearing trước khi retry. |
| AC-26 | Tải cao. | Độ trễ p95/p99 đạt mục tiêu; không cấp trùng commitment/collateral headroom. |
| AC-27 | Đối soát cuối ngày. | Facility, drawdown, dư nợ, lãi, allocation, tài sản, subledger và GL khớp; ngoại lệ có owner. |

Hồ sơ chỉ sẵn sàng giải ngân khi facility còn hiệu lực và đủ commitment, từng drawdown có chỉ thị/chứng từ/phê duyệt riêng, điều kiện giải ngân được xác nhận, tài sản bảo đảm có quyền pháp lý và giá trị đủ điều kiện còn khả dụng sau khi trừ phần đã phân bổ cho nghĩa vụ khác. Mỗi lần giải ngân phải tạo dư nợ, bút toán, lãi và lịch trả nợ có thể truy vết riêng. Một tài sản dùng chung không được tính toàn bộ giá trị cho nhiều facility; tổng allocation phải nằm trong giá trị đủ điều kiện và đúng phạm vi hợp đồng bảo đảm. Retry cùng mã chỉ là một lần giải ngân; hai yêu cầu độc lập phải tiêu thụ hạn mức và collateral headroom riêng. Khi timeout, phải tra cứu Drawdown ID, Journal ID, tài khoản nhận và clearing trước khi gửi lại hoặc giải phóng phần cam kết.
