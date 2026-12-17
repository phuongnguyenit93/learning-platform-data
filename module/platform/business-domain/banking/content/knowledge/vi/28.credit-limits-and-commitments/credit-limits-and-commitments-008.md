# Hạn mức hết hiệu lực khi vẫn còn nghĩa vụ chưa tất toán

Khi thời hạn của một hạn mức tín dụng kết thúc, ngân hàng phải xác định phần quyền rút vốn nào chấm dứt và những nghĩa vụ nào vẫn còn tồn tại. Ngày hết thời hạn được phép rút vốn không nhất thiết là ngày khách hàng phải trả hết mọi khoản đã rút. Một hạn mức có thể ngừng cho phép rút mới nhưng các khoản vay đã giải ngân vẫn còn dư nợ, lãi tiếp tục phát sinh, phí còn phải thu và tài sản bảo đảm vẫn phải duy trì cho đến khi nghĩa vụ được xử lý theo hợp đồng.

Điểm cốt lõi là phân biệt **thời hạn cam kết/rút vốn của hạn mức**, **ngày đáo hạn cuối cùng của hạn mức**, **ngày đáo hạn của từng lần rút vốn** và **thời hạn của bảo lãnh/thư tín dụng phát hành dưới hạn mức**. Các mốc này có thể khác nhau. Nếu hợp đồng quy định ngày hết hạn hạn mức cũng là ngày tất toán cuối cùng, dư nợ phải được trả theo mốc đó. Nếu hợp đồng cho phép từng lần rút có kỳ hạn riêng sau ngày kết thúc thời hạn rút vốn, các khoản đã rút vẫn được quản lý đến ngày đáo hạn tương ứng.

Bài này tập trung vào xử lý hạn mức hết hiệu lực khi vẫn còn dư nợ hoặc cam kết chưa giải phóng: phần hạn mức chưa sử dụng, khoản rút đã được phê duyệt/giữ chỗ, dư nợ đã giải ngân, lãi/phí, bảo lãnh/thư tín dụng, tài sản bảo đảm, gia hạn/tái cấp và đối soát. Không được coi việc hết hạn hạn mức là căn cứ tự xóa dư nợ, giải phóng tài sản bảo đảm hoặc cho phép khách hàng tiếp tục rút vốn.

## 1. Phân biệt các mốc thời hạn

Trong hợp đồng hạn mức, từ “hết hạn” có thể được dùng cho nhiều mốc. Hồ sơ phải ghi rõ từng mốc để đơn vị kinh doanh, tác nghiệp và khách hàng không hiểu nhầm:

| Mốc | Ý nghĩa | Hệ quả nghiệp vụ |
|---|---|---|
| Ngày bắt đầu hiệu lực hạn mức | Ngày ngân hàng bắt đầu cam kết cấp tín dụng theo hợp đồng. | Từ ngày này, khách hàng có thể gửi yêu cầu rút vốn nếu các điều kiện đã đạt. |
| Ngày cuối được gửi/được chấp nhận yêu cầu rút vốn (availability expiry) | Ngày cuối cùng khách hàng được yêu cầu rút hoặc ngân hàng được chấp nhận drawdown mới theo hợp đồng. | Sau mốc này, không tạo khoản rút mới, trừ phần cam kết đã được chấp nhận và còn hiệu lực theo điều khoản. |
| Ngày đáo hạn cuối cùng của hạn mức (facility final maturity) | Ngày cuối cùng toàn bộ nghĩa vụ thuộc hạn mức phải được thanh toán theo cấu trúc hợp đồng. | Các dư nợ/cam kết phải được tất toán, gia hạn hoặc xử lý theo điều khoản trước/sau mốc này. |
| Ngày đáo hạn từng lần rút (drawdown maturity) | Ngày khách hàng phải trả gốc của một khoản rút cụ thể. | Theo dõi và thu nợ riêng theo từng drawdown. |
| Ngày hết hiệu lực bảo lãnh/thư tín dụng | Ngày hết thời gian hiệu lực của cam kết phát hành. | Cần kiểm tra thêm thời hạn xuất trình yêu cầu thanh toán/claim period và nghĩa vụ hoàn trả phát sinh. |
| Ngày hết thời hạn yêu cầu/claim period | Mốc cuối để bên thụ hưởng xuất trình yêu cầu hợp lệ theo cam kết. | Chỉ sau khi hết các mốc liên quan và không còn yêu cầu/chi trả đang xử lý mới xem xét giải phóng cam kết. |

Không được suy ra ngày đáo hạn từng drawdown từ ngày hết thời hạn rút vốn nếu hợp đồng quy định riêng. Ngược lại, không được cho phép một drawdown đáo hạn sau ngày cuối cùng của hạn mức nếu hợp đồng cấm hoặc không có phê duyệt ngoại lệ hợp lệ.

## 2. Ba trạng thái cần phân biệt khi hạn mức kết thúc

Khi thời hạn rút vốn kết thúc, hồ sơ có thể đồng thời có:

1. **Dư nợ đã giải ngân:** tiền đã được giải ngân, khoản vay phải thu đã phát sinh và khách hàng còn nghĩa vụ trả gốc/lãi/phí.
2. **Cam kết chưa sử dụng:** phần hạn mức còn có thể rút nhưng chưa phát sinh dư nợ. Phần này thường chấm dứt hoặc được giải phóng khi thời hạn cam kết kết thúc, theo hợp đồng.
3. **Cam kết/đề nghị rút vốn đang chờ:** yêu cầu đã gửi, đã được duyệt hoặc đã giữ chỗ nhưng chưa giải ngân. Cần xác định ngân hàng đã chấp nhận cam kết ràng buộc hay chưa và điều khoản xử lý khi hết thời hạn rút vốn.

Các trạng thái này không thể gộp thành một con số “hạn mức còn lại”. Một khoản rút đã giải ngân là dư nợ. Một khoản chưa sử dụng là quyền rút vốn có thời hạn. Một khoản đã được chấp nhận nhưng đang chờ điều kiện có thể là cam kết còn hiệu lực hoặc chỉ là đề nghị chưa hoàn tất, tùy hợp đồng và quy trình.

## 3. Hồ sơ hạn mức cần kiểm tra trước ngày hết hiệu lực

Hồ sơ theo dõi hạn mức phải có tối thiểu:

- Mã hạn mức, khách hàng, nhóm khách hàng liên quan và đơn vị quản lý.
- Hạn mức ban đầu, đồng tiền, loại hạn mức quay vòng/không quay vòng.
- Ngày hiệu lực, ngày cuối được rút vốn và ngày đáo hạn cuối cùng.
- Tổng dư nợ gốc của từng drawdown tại ngày chốt.
- Ngày giải ngân, ngày giá trị, lãi suất, kỳ hạn và ngày đáo hạn của từng drawdown.
- Lãi đã phát sinh, lãi đã đến hạn, lãi chưa đến hạn và phí còn phải thu.
- Khoản đã được phê duyệt/giữ chỗ nhưng chưa giải ngân.
- Khoản bảo lãnh, thư tín dụng và cam kết khác được tính vào hạn mức.
- Tài sản bảo đảm, phạm vi nghĩa vụ được bảo đảm và điều kiện giải chấp.
- Điều kiện duy trì, sự kiện vi phạm, yêu cầu trả nợ trước hạn và điều khoản cross-default nếu có.
- Quyết định gia hạn, sửa đổi, tái cấp hoặc dừng rút vốn.
- Thông báo đã gửi cho khách hàng và xác nhận nhận thông báo nếu quy trình yêu cầu.

Thông tin phải có ngày chốt và nguồn xác minh. Số dư trên màn hình hạn mức không đủ nếu còn giao dịch giải ngân, trả nợ, phí hoặc yêu cầu bảo lãnh đang chờ quyết toán.

## 4. Tình huống thực hành: hạn mức hết thời hạn rút vốn nhưng còn dư nợ

Công ty Minh Phát được Ngân hàng A cấp hạn mức tín dụng quay vòng 1.000.000.000 VND để bổ sung vốn lưu động. Hợp đồng quy định khách hàng được rút vốn đến hết ngày 14/12/2026. Các khoản rút được chấp nhận trước ngày này có kỳ hạn riêng, nhưng ngày đáo hạn không được vượt ngày đáo hạn cuối cùng của hạn mức là 14/06/2027.

| Dữ kiện | Giá trị giả định |
|---|---|
| Khách hàng | Công ty Minh Phát |
| Mã hạn mức | FAC-2025-100 |
| Hạn mức được duyệt | 1.000.000.000 VND |
| Loại hạn mức | Quay vòng |
| Ngày bắt đầu hiệu lực | 15/12/2025 |
| Ngày cuối được rút vốn | 14/12/2026 |
| Ngày đáo hạn cuối cùng của hạn mức | 14/06/2027 |
| Lãi suất minh họa | 9%/năm |
| Tài khoản nhận tiền | CORP-001, VND |
| Tài sản bảo đảm | Hàng tồn kho và khoản phải thu đủ điều kiện |

Hai lần rút vốn đã được giải ngân:

| Drawdown | Mã khoản rút | Ngày giải ngân | Số tiền gốc ban đầu | Kỳ hạn | Ngày đáo hạn |
|---|---|---|---:|---:|---|
| Lần 1 | DD-20260915-001 | 15/09/2026 | 300.000.000 VND | 180 ngày | 14/03/2027 |
| Lần 2 | DD-20261020-002 | 20/10/2026 | 200.000.000 VND | 120 ngày | 17/02/2027 |

Điều khoản hợp đồng cho phép các khoản rút được chấp nhận trước ngày cuối được rút vốn có ngày đáo hạn riêng sau ngày đó, miễn không vượt ngày đáo hạn cuối cùng của hạn mức. Không có khoản trả gốc nào trước ngày 14/12/2026.

Tại thời điểm hết thời hạn rút vốn:

| Chỉ tiêu | Số tiền |
|---|---:|
| Hạn mức được duyệt | 1.000.000.000 VND |
| Dư nợ drawdown 1 | 300.000.000 VND |
| Dư nợ drawdown 2 | 200.000.000 VND |
| Tổng dư nợ gốc | 500.000.000 VND |
| Phần hạn mức chưa sử dụng | 500.000.000 VND |
| Quyền rút vốn mới sau 14/12/2026 | 0 VND |
| Nghĩa vụ gốc còn phải trả | 500.000.000 VND |

Phần 500.000.000 VND chưa sử dụng hết thời hạn cam kết và được giải phóng theo hợp đồng. Hai khoản rút đã giải ngân vẫn còn dư nợ 500.000.000 VND và tiếp tục đến hạn theo lịch riêng. Việc hạn mức ngừng cho phép rút vốn không làm dư nợ tự biến mất.

## 5. Dòng thời gian xử lý hạn mức

| Ngày | Sự kiện | Trạng thái hạn mức | Trạng thái nghĩa vụ |
|---|---|---|---|
| 15/12/2025 | Hạn mức FAC-2025-100 có hiệu lực | Đang trong thời hạn rút vốn | Chưa có dư nợ |
| 15/09/2026 | Giải ngân DD-001: 300 triệu VND | Đang sử dụng | Dư nợ DD-001 là 300 triệu |
| 20/10/2026 | Giải ngân DD-002: 200 triệu VND | Đang sử dụng | Tổng dư nợ 500 triệu |
| 14/12/2026 | Hết thời hạn rút vốn | Ngừng nhận drawdown mới; giải phóng phần chưa sử dụng theo hợp đồng | Hai drawdown còn dư nợ 500 triệu |
| 15/01/2027 | Minh Phát trả 100 triệu gốc vào DD-002 | Hạn mức vẫn hết thời hạn rút vốn | Tổng dư nợ còn 400 triệu; không tự khôi phục quyền rút |
| 17/02/2027 | DD-002 đáo hạn | Không có quyền rút mới | Thu 100 triệu gốc còn lại và lãi/phí liên quan |
| 14/03/2027 | DD-001 đáo hạn | Không có quyền rút mới | Thu 300 triệu gốc còn lại và lãi/phí liên quan |
| 14/06/2027 | Ngày đáo hạn cuối cùng của hạn mức | Hạn mức đã hết hiệu lực | Theo giả định, các khoản gốc đã được tất toán trước mốc này |

Ngày 14/12/2026 là ngày cuối được rút vốn, không phải ngày đến hạn trả ngay toàn bộ hai khoản vay trong ví dụ. Nếu hợp đồng quy định ngày 14/12/2026 là ngày đáo hạn cuối cùng và yêu cầu tất toán mọi drawdown, lịch khoản rút phải được thiết kế để gốc được trả chậm nhất vào ngày đó.

## 6. Điều gì chấm dứt khi hạn mức hết thời hạn rút vốn?

Tùy hợp đồng, các quyền/nghĩa vụ sau thường cần được xử lý:

| Thành phần | Xử lý khi hết thời hạn rút vốn |
|---|---|
| Quyền gửi yêu cầu rút mới | Chấm dứt từ mốc hết hạn, trừ cam kết đã được chấp nhận còn hiệu lực theo điều khoản. |
| Phần hạn mức chưa sử dụng | Giải phóng/hủy theo hợp đồng; không còn là quyền rút tiền tự động của khách hàng. |
| Dư nợ đã giải ngân | Tiếp tục tồn tại đến khi trả hết hoặc được xử lý theo hợp đồng. |
| Lãi trên dư nợ | Tiếp tục phát sinh theo hợp đồng đến ngày trả/đáo hạn, trừ trường hợp có điều chỉnh hợp lệ. |
| Phí đã phát sinh | Tiếp tục phải thu nếu hợp đồng quy định; phí cam kết trên phần chưa sử dụng thường dừng theo mốc tính phí đã thỏa thuận. |
| Khoản rút đang giữ chỗ | Xử lý theo trạng thái chấp nhận và điều khoản về drawdown pending; không mặc định giữ hoặc hủy. |
| Bảo lãnh/thư tín dụng đã phát hành | Tiếp tục tồn tại đến khi hết hiệu lực, hết thời hạn yêu cầu hoặc được giải phóng/hoàn trả theo điều khoản. |
| Tài sản bảo đảm | Tiếp tục bảo đảm các nghĩa vụ thuộc phạm vi bảo đảm cho đến khi đủ điều kiện giải chấp. |
| Điều kiện duy trì/covenant | Tiếp tục có hiệu lực trong phạm vi hợp đồng cho đến khi nghĩa vụ được hoàn tất hoặc điều khoản chấm dứt. |
| Quyền thu hồi nợ/xử lý tài sản | Vẫn được thực hiện theo hợp đồng và quy định nếu khách hàng vi phạm. |

Hạn mức hết thời hạn không phải là sự kiện xóa nợ, miễn lãi, xóa phí, giải chấp tự động hoặc miễn trách nhiệm bảo lãnh. Các nghĩa vụ này phải được đóng theo từng hồ sơ và bằng chứng hoàn tất tương ứng.

## 7. Phân biệt ngày hết hạn rút vốn với ngày tất toán cuối cùng

Có hai cấu trúc hợp đồng phổ biến:

### Cấu trúc A: ngày cuối được rút vốn sớm hơn ngày tất toán cuối cùng

Hợp đồng xác định một khoảng thời gian để khách hàng rút vốn. Các drawdown được chấp nhận trong thời gian đó có thể có kỳ hạn riêng, nhưng không vượt ngày đáo hạn cuối cùng. Khi hết thời hạn rút vốn:

- Không được tạo drawdown mới.
- Phần hạn mức chưa sử dụng được giải phóng.
- Các drawdown đã giải ngân tiếp tục theo lịch trả riêng.
- Lãi/phí tiếp tục được tính và thu theo hợp đồng.
- Tài sản bảo đảm/cam kết còn hiệu lực cho đến khi được giải phóng.

Tình huống Minh Phát ở trên áp dụng cấu trúc này.

### Cấu trúc B: ngày hết hạn hạn mức cũng là ngày tất toán cuối cùng

Hợp đồng quy định toàn bộ dư nợ gốc, lãi, phí và nghĩa vụ thuộc hạn mức phải được thanh toán chậm nhất vào ngày đáo hạn cuối cùng. Khi đến ngày này:

- Khách hàng phải tất toán toàn bộ dư nợ còn lại.
- Khoản rút có lịch đáo hạn muộn hơn phải được điều chỉnh trước đó theo hợp đồng hoặc không được phép phát sinh.
- Nếu khách hàng không trả đủ, phần chưa trả chuyển sang quá hạn theo điều khoản và quy định áp dụng.
- Ngân hàng thực hiện thu nợ, xử lý tài sản bảo đảm hoặc biện pháp khác theo hợp đồng.

Không áp dụng lịch của cấu trúc A cho hợp đồng thuộc cấu trúc B. Cần đọc đúng điều khoản “availability period”, “final maturity”, “repayment date” và quy định drawdown trong hợp đồng.

## 8. Dư nợ còn lại sau ngày hết hạn không tự động quá hạn

Một drawdown có thể còn dư nợ sau ngày hết thời hạn rút vốn nhưng vẫn chưa đến ngày trả gốc. Trạng thái này là dư nợ đang trong hạn nếu lịch khoản rút và hợp đồng cho phép.

| Tình huống | Trạng thái nghĩa vụ |
|---|---|
| Hạn mức hết thời hạn rút vốn ngày 14/12; drawdown đáo hạn 14/03 năm sau và hợp đồng cho phép | Dư nợ còn trong hạn đến ngày đáo hạn riêng. |
| Hạn mức và drawdown cùng đáo hạn ngày 14/12; khách hàng chưa trả gốc | Phần gốc chưa trả có thể chuyển quá hạn theo hợp đồng. |
| Drawdown đáo hạn trước ngày hết hạn hạn mức nhưng khách hàng chưa trả | Khoản đó có thể đã quá hạn dù hạn mức tổng thể vẫn còn thời hạn rút vốn. |
| Hợp đồng có điều khoản toàn bộ dư nợ đến hạn khi hạn mức hết hạn | Toàn bộ dư nợ phải trả theo điều khoản; không dùng lịch drawdown để trì hoãn nếu điều khoản quy định rõ. |
| Ngân hàng có quyền thu hồi trước hạn do vi phạm | Áp dụng điều kiện, thông báo và thủ tục gọi nợ trước hạn theo hợp đồng. |

Hết thời hạn rút vốn tự nó không đồng nghĩa với sự kiện vi phạm hoặc điều khoản tăng tốc thu hồi nợ (acceleration). Muốn yêu cầu tất toán trước ngày đáo hạn từng drawdown phải có căn cứ hợp đồng, sự kiện kích hoạt và thủ tục tương ứng.

## 9. Tính lãi và phí sau khi hạn mức hết hiệu lực

Lãi tiếp tục tính trên dư nợ gốc thực tế của từng drawdown theo hợp đồng. Không tính lãi trên phần hạn mức chưa sử dụng đã được giải phóng như thể khách hàng đã vay tiền.

Công thức minh họa:

\[
\text{Lãi phát sinh} =
\text{Dư nợ gốc thực tế}
\times \text{Lãi suất năm}
\times \frac{\text{Số ngày tính lãi}}{\text{Cơ sở ngày}}
\]

Với drawdown 1 có dư nợ 300.000.000 VND, lãi suất 9%/năm và cơ sở ngày 365, lãi một ngày minh họa là:

\[
300.000.000 \times 9\% \div 365 \approx 73.973\text{ VND/ngày}
\]

Nếu khách hàng trả gốc một phần, số dư tính lãi giảm từ ngày giá trị được ghi nhận theo quy tắc. Ví dụ Minh Phát trả 100.000.000 VND gốc vào DD-002 ngày 15/01/2027, dư nợ DD-002 giảm từ 200.000.000 xuống 100.000.000 VND; lãi các ngày sau tính trên 100.000.000 VND nếu khoản trả đã được phân bổ hợp lệ.

Các loại phí cần được xử lý riêng:

- **Phí cam kết trên phần chưa sử dụng:** tính đến ngày dừng tính phí theo hợp đồng, thường là ngày hết thời hạn cam kết hoặc ngày giải phóng phần chưa sử dụng.
- **Phí cấp hạn mức:** thu theo điều khoản đã phát sinh; không tự hoàn lại chỉ vì khách hàng không rút hết hạn mức.
- **Phí rút vốn:** tính theo từng lần rút nếu hợp đồng quy định.
- **Phí quản lý/duy trì:** xác định thời gian còn hiệu lực và mốc kết thúc theo hợp đồng.
- **Phí trả nợ trước hạn:** chỉ thu nếu hợp đồng và quy định cho phép, theo đúng số dư và thời gian còn lại.
- **Phí xử lý vi phạm/quá hạn:** chỉ phát sinh khi có điều kiện hợp đồng và quy tắc áp dụng.

Không tự tiếp tục thu phí cam kết trên phần hạn mức đã hết quyền rút vốn nếu thời kỳ tính phí đã kết thúc. Ngược lại, phí đã phát sinh trước ngày hết hạn vẫn là khoản phải thu nếu hợp đồng quy định.

## 10. Hạn mức quay vòng và không quay vòng khi hết hạn

Trả gốc trong thời hạn cam kết có thể khôi phục khả năng rút vốn của hạn mức quay vòng nếu hợp đồng cho phép. Nhưng khi thời hạn rút vốn đã kết thúc, việc trả gốc sau đó không tự mở lại quyền rút vốn.

| Trạng thái | Hạn mức quay vòng còn trong thời hạn | Hạn mức đã hết thời hạn rút vốn |
|---|---|---|
| Khách hàng trả gốc | Dư nợ sử dụng giảm; khả năng rút có thể tăng tương ứng nếu đủ điều kiện. | Dư nợ giảm; quyền rút mới vẫn bằng 0 theo hợp đồng đã hết hạn. |
| Khách hàng trả một phần | Hạn mức khả dụng được khôi phục theo số gốc đã phân bổ. | Không khôi phục quyền rút vốn. |
| Khách hàng trả hết dư nợ | Hạn mức có thể còn khả dụng đến ngày hết thời hạn rút vốn. | Hạn mức vẫn đóng; không tự tái kích hoạt. |
| Muốn vay tiếp | Có thể rút trong giới hạn và điều kiện hiện tại. | Cần gia hạn/tái cấp hoặc hợp đồng hạn mức mới. |

Với hạn mức không quay vòng, phần đã rút thường được tính theo tổng giải ngân lũy kế; trả gốc làm giảm dư nợ nhưng không khôi phục quyền rút ngay cả trước ngày hết hạn. Khi hết thời hạn, phần chưa sử dụng cũng chấm dứt theo điều khoản.

## 11. Khoản rút đã được yêu cầu hoặc giữ chỗ trước ngày hết hạn

Một yêu cầu drawdown đang xử lý vào ngày cuối được rút vốn cần được phân loại:

| Trạng thái tại thời điểm hết hạn | Cách xử lý |
|---|---|
| Khách hàng mới lưu bản nháp, chưa gửi | Không được coi là yêu cầu hợp lệ; không giữ quyền rút sau ngày hết hạn. |
| Đã gửi nhưng ngân hàng chưa chấp nhận | Xử lý theo điều khoản; không mặc định ngân hàng phải giải ngân sau hạn. |
| Đã được phê duyệt nội bộ nhưng khách hàng chưa hoàn tất điều kiện | Kiểm tra quyết định và điều khoản cam kết; phê duyệt nội bộ không tự động đồng nghĩa cam kết giải ngân ràng buộc. |
| Ngân hàng đã chấp nhận drawdown và xác nhận đủ điều kiện trước hạn | Có thể tiếp tục thực hiện sau mốc hết hạn nếu hợp đồng quy định cam kết đã chấp nhận được duy trì. |
| Đã giữ chỗ hạn mức nhưng chưa giải ngân | Xác định giữ chỗ có gắn với cam kết ràng buộc hay chỉ là trạng thái nội bộ; xử lý theo hợp đồng. |
| Đã giải ngân một phần | Phần đã giải ngân là dư nợ; phần chưa giải ngân xử lý theo điều khoản về giải ngân nhiều đợt và hết hạn. |

Ví dụ hạn mức 1 tỷ VND, dư nợ đã giải ngân 500 triệu VND. Ngày 14/12, khách hàng gửi yêu cầu rút thêm 200 triệu VND lúc 16:55, trong khi thời hạn nhận yêu cầu kết thúc lúc 17:00. Nếu ngân hàng xác nhận tiếp nhận nhưng chưa chấp nhận/hoàn tất điều kiện, yêu cầu đó chưa mặc nhiên trở thành quyền giải ngân. Nếu ngân hàng đã chấp nhận hợp lệ và hợp đồng cho phép hoàn tất sau giờ đóng hạn mức, khoản 200 triệu VND có thể được xử lý theo cam kết đó. Hồ sơ phải lưu thời điểm gửi, thời điểm nhận, thời điểm chấp nhận, điều kiện còn thiếu và điều khoản quyết định.

Không dùng giờ hệ thống của một kênh để thay thế mốc thời gian có hiệu lực trong hợp đồng nếu hai bên đã thỏa thuận múi giờ, ngày làm việc hoặc giờ cut-off riêng.

## 12. Bảo lãnh và thư tín dụng còn hiệu lực sau ngày hết hạn hạn mức

Hạn mức tín dụng có thể được sử dụng cho khoản vay, bảo lãnh, thư tín dụng hoặc các cam kết khác. Hết thời hạn cấp mới không đồng nghĩa bảo lãnh/thư tín dụng đã phát hành tự động hết hiệu lực.

Với từng cam kết cần lưu:

- Mã bảo lãnh/thư tín dụng và hạn mức gốc được sử dụng.
- Người được bảo lãnh, người thụ hưởng và nghĩa vụ được bảo đảm.
- Giá trị cam kết ban đầu và số dư còn hiệu lực.
- Ngày phát hành, ngày hết hiệu lực và thời hạn xuất trình yêu cầu.
- Các sửa đổi, gia hạn, giảm giá trị hoặc yêu cầu thanh toán đã nhận.
- Số tiền ngân hàng đã trả thay và khoản phải thu khách hàng.
- Nghĩa vụ hoàn trả, phí và tài sản bảo đảm liên quan.

Ví dụ hạn mức 1 tỷ VND có 500 triệu VND dư nợ vay và một bảo lãnh 200 triệu VND còn hiệu lực. Nếu hợp đồng tính bảo lãnh vào hạn mức, tổng mức sử dụng là 700 triệu VND, phần còn lại 300 triệu VND trước ngày hết hạn. Khi hết thời hạn rút vốn, ngân hàng dừng phát hành bảo lãnh mới và giải phóng phần chưa sử dụng theo quy tắc, nhưng bảo lãnh 200 triệu VND đã phát hành vẫn được theo dõi đến khi hết hiệu lực/claim period và không còn yêu cầu thanh toán.

Nếu ngân hàng phải trả thay theo bảo lãnh sau ngày hạn mức hết hiệu lực, khoản tiền trả thay có thể tạo khoản phải thu/ nghĩa vụ hoàn trả của khách hàng theo hợp đồng bảo lãnh. Không từ chối xử lý yêu cầu hợp lệ chỉ vì hạn mức cấp mới đã hết hạn.

## 13. Tài sản bảo đảm chưa được tự động giải chấp

Tài sản bảo đảm có thể bảo đảm cho toàn bộ nghĩa vụ hiện tại và tương lai trong phạm vi hợp đồng, bao gồm:

- Gốc của các drawdown đã giải ngân.
- Lãi trong hạn, lãi quá hạn và phí hợp lệ.
- Nghĩa vụ hoàn trả khi ngân hàng trả thay theo bảo lãnh.
- Nghĩa vụ phát sinh từ thư tín dụng hoặc cam kết khác nếu được bảo đảm.
- Chi phí xử lý tài sản và nghĩa vụ liên quan theo hợp đồng.

Hạn mức hết thời hạn rút vốn không đồng nghĩa nghĩa vụ được bảo đảm đã hết. Chỉ giải chấp khi xác định đủ điều kiện theo hợp đồng và phê duyệt:

1. Dư nợ gốc đã bằng 0.
2. Lãi, phí và khoản phải thu đã được thanh toán hoặc xử lý theo quyết định hợp lệ.
3. Bảo lãnh/thư tín dụng và thời hạn claim đã kết thúc hoặc được giải phóng.
4. Không còn giao dịch trả thay, tranh chấp hoặc nghĩa vụ tiềm ẩn thuộc phạm vi bảo đảm.
5. Không còn khoản cấp tín dụng khác được bảo đảm chung bằng tài sản đó.
6. Có xác nhận tất toán và quyết định giải chấp đúng thẩm quyền.

Nếu khách hàng đã trả hết khoản vay nhưng bảo lãnh vẫn còn hiệu lực, ngân hàng có thể tiếp tục giữ tài sản bảo đảm theo phạm vi hợp đồng cho đến khi cam kết được giải phóng. Không cấp giấy xác nhận giải chấp toàn bộ chỉ dựa trên dư nợ vay bằng 0.

## 14. Gia hạn, tái cấp và cấp hạn mức mới

Khách hàng muốn tiếp tục rút vốn sau ngày hết hạn cần có căn cứ tín dụng mới hoặc sửa đổi hợp đồng hợp lệ. Các hình thức thường gặp:

| Hình thức | Bản chất | Tác động |
|---|---|---|
| Gia hạn thời hạn rút vốn | Kéo dài thời gian được gửi/chấp nhận drawdown theo hạn mức hiện hữu. | Có thể mở lại quyền rút trong thời gian gia hạn nếu được phê duyệt và ký hợp lệ. |
| Gia hạn ngày đáo hạn cuối cùng | Dời ngày tất toán cuối cùng của hạn mức. | Các drawdown/cam kết được điều chỉnh theo phạm vi sửa đổi; cần kiểm tra ngày đáo hạn riêng. |
| Gia hạn một drawdown | Dời ngày trả của một khoản rút cụ thể. | Chỉ ảnh hưởng drawdown đó, không tự mở lại thời hạn rút vốn của hạn mức. |
| Tái cấp hạn mức | Thẩm định và phê duyệt một kỳ hạn hạn mức mới. | Xác định lại hạn mức, điều kiện, lãi/phí và mức phơi nhiễm. |
| Cấp hạn mức mới | Hợp đồng mới, có thể thay thế hoặc bổ sung hợp đồng cũ. | Cần xác định xử lý dư nợ cũ, tài sản bảo đảm, cam kết và thời điểm hiệu lực. |
| Cơ cấu nợ | Điều chỉnh lịch trả nợ/nghĩa vụ hiện hữu theo quy định. | Không tự tạo quyền rút thêm vốn nếu quyết định không cho phép. |

Gia hạn phải được phê duyệt đúng cấp, ký đúng hình thức, xác định ngày hiệu lực và xử lý các điều kiện còn thiếu. Không backdate quyết định hoặc coi việc khách hàng gửi yêu cầu trước ngày hết hạn là tự động gia hạn. Nếu gia hạn được ký sau ngày hết hạn, phải xác định rõ khoảng thời gian hạn mức đã đóng và việc có hay không quyền rút trong khoảng đó; không ghi nhận quyền hồi tố nếu không có căn cứ.

Tái cấp cần cập nhật dư nợ, lịch trả, tài sản bảo đảm, dòng tiền, nghĩa vụ khác, cam kết ngoại bảng và sự kiện vi phạm. Nếu khách hàng có dư nợ quá hạn hoặc chưa hoàn tất nghĩa vụ, quyết định tái cấp có thể yêu cầu tất toán/giảm dư nợ hoặc bổ sung bảo đảm trước khi có quyền rút mới.

## 15. Bút toán và biến động số dư khi hạn mức hết hiệu lực

Hết thời hạn rút vốn tự nó không tạo bút toán ghi nợ khách hàng để thu toàn bộ dư nợ và cũng không làm giảm dư nợ khoản vay. Cần phân biệt bút toán khoản vay đã phát sinh với việc giải phóng phần cam kết chưa sử dụng.

### Khi giải ngân hai drawdown

Bút toán minh họa tại ngân hàng:

| Giao dịch | Nợ | Có |
|---|---:|---:|
| Giải ngân DD-001 | Cho vay khách hàng – gốc: 300.000.000 | Tiền gửi khách hàng/tiền thanh toán: 300.000.000 |
| Giải ngân DD-002 | Cho vay khách hàng – gốc: 200.000.000 | Tiền gửi khách hàng/tiền thanh toán: 200.000.000 |
| **Tổng dư nợ phát sinh** | **500.000.000** | **500.000.000** |

### Khi hạn mức hết thời hạn rút vốn

- Dư nợ gốc trên sổ cho vay vẫn là 500.000.000 VND.
- Phần hạn mức chưa sử dụng 500.000.000 VND được đóng/giải phóng trong sổ theo dõi cam kết hoặc ngoại bảng theo chính sách kế toán.
- Không ghi Nợ tiền gửi khách hàng 500.000.000 VND chỉ vì hạn mức hết hạn.
- Lãi tiếp tục được tính trên dư nợ thực tế; phí đã phát sinh được theo dõi phải thu.

Nếu cam kết chưa sử dụng được theo dõi ngoại bảng, bút toán/ghi nhận giảm cam kết ngoại bảng phải theo hệ thống tài khoản và chính sách của ngân hàng. Không hạch toán phần chưa sử dụng thành dư nợ nội bảng.

### Khi khách hàng trả 100.000.000 VND gốc sau ngày hết hạn

| Bút toán | Nợ | Có |
|---|---:|---:|
| Ghi nợ tài khoản thanh toán Minh Phát | Tiền gửi khách hàng: 100.000.000 | — |
| Giảm dư nợ DD-002 | — | Cho vay khách hàng – gốc: 100.000.000 |

Sau khi khoản trả được xác nhận và phân bổ:

| Chỉ tiêu | Trước trả | Biến động | Sau trả |
|---|---:|---:|---:|
| Dư nợ DD-001 | 300.000.000 VND | 0 VND | 300.000.000 VND |
| Dư nợ DD-002 | 200.000.000 VND | -100.000.000 VND | 100.000.000 VND |
| Tổng dư nợ gốc | 500.000.000 VND | -100.000.000 VND | 400.000.000 VND |
| Quyền rút vốn mới | 0 VND | 0 VND | 0 VND |

Hạn mức đã hết thời hạn rút vốn nên khoản trả gốc 100.000.000 VND không làm quyền rút vốn tăng trở lại. Nếu hợp đồng được gia hạn hợp lệ trước/sau đó với ngày hiệu lực phù hợp, quyền rút mới chỉ phát sinh theo điều khoản gia hạn.

### Khi thu lãi và phí

Nếu lãi đã được ghi nhận phải thu, khi khách hàng thanh toán:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Thu lãi từ tài khoản khách hàng | Tiền gửi khách hàng: số lãi thực thu | — |
| Tất toán lãi phải thu | — | Lãi phải thu: số lãi được phân bổ |

Phí được hạch toán theo bản chất là thu nhập phí, khoản phải trả đối tác hoặc khoản phải thu khác. Không ghi nhận lãi/phí hai lần khi vừa tính dồn tích vừa thu tiền.

## 16. Quyền và trách nhiệm sau khi hạn mức đóng

Sau khi thời hạn rút vốn kết thúc:

- Khách hàng không được tự tạo drawdown mới, trừ quyền còn hiệu lực từ cam kết đã được chấp nhận hoặc hợp đồng gia hạn.
- Khách hàng vẫn phải trả gốc, lãi, phí và nghĩa vụ khác theo từng hợp đồng/drawdown.
- Ngân hàng tiếp tục quản lý khoản vay, thu nợ, nhắc nợ, xử lý quá hạn và tài sản bảo đảm.
- Các điều kiện duy trì vẫn có thể áp dụng đến khi nghĩa vụ được hoàn tất.
- Bảo lãnh/thư tín dụng đã phát hành vẫn được xử lý đến khi hết hiệu lực và không còn yêu cầu/chi trả.
- Đơn vị quan hệ khách hàng không được hứa quyền rút tiếp nếu chưa có quyết định gia hạn/tái cấp.
- Đơn vị tác nghiệp phải chặn rút mới sau ngày cut-off và lưu lý do từ chối.
- Đơn vị quản lý hạn mức phải đóng phần cam kết chưa sử dụng và theo dõi các nghĩa vụ còn lại đến khi tất toán.

Nếu khách hàng vi phạm lịch trả sau khi hạn mức đã đóng, ngân hàng xử lý khoản vay theo hợp đồng. Việc không còn hạn mức mới không làm giảm quyền thu hồi nợ hoặc quyền xử lý tài sản bảo đảm.

## 17. Phân biệt gửi lại yêu cầu rút vốn với hai lần rút độc lập

Khách hàng có thể gửi lại yêu cầu drawdown vì kênh giao dịch timeout, nhưng hạn mức đã hết thời hạn rút vốn. Ngân hàng phải tra cứu mã yêu cầu gốc và trả trạng thái hiện tại:

- Nếu yêu cầu đã được chấp nhận hợp lệ trước ngày hết hạn và hợp đồng cho phép hoàn tất sau cut-off, tiếp tục xử lý chính yêu cầu đó.
- Nếu yêu cầu chưa được chấp nhận trước thời hạn, từ chối hoặc xử lý theo điều khoản; retry không tạo quyền mới.
- Nếu yêu cầu đã giải ngân, trả lại mã drawdown và trạng thái gốc; không giải ngân lần hai.
- Nếu yêu cầu bị từ chối/hủy, retry không tự mở lại yêu cầu sau khi hạn mức hết hạn.

Hai drawdown độc lập phải có chỉ thị riêng, mã riêng và được chấp nhận trong thời hạn được phép hoặc theo cam kết còn hiệu lực. Ví dụ DD-001 là 300.000.000 VND và DD-002 là 200.000.000 VND. Cả hai là khoản rút hợp lệ trước ngày hết hạn; không gộp chúng thành retry chỉ vì cùng tài khoản nhận và cùng hạn mức.

| Tiêu chí | Retry cùng yêu cầu drawdown | Hai drawdown độc lập |
|---|---|---|
| Mã yêu cầu | Cùng mã gốc | Hai mã riêng |
| Thời điểm chấp nhận | Một lần chấp nhận gốc | Mỗi lần có mốc chấp nhận riêng |
| Giữ chỗ hạn mức | Chỉ một lần | Mỗi drawdown giữ chỗ riêng |
| Giải ngân | Tối đa một lần cho yêu cầu gốc | Có thể hai lần nếu cả hai được chấp nhận hợp lệ |
| Dư nợ | Một khoản phát sinh | Hai khoản/tranche được theo dõi riêng |
| Khi hạn mức hết hạn | Không tạo quyền rút mới bằng retry | Không nhận drawdown mới sau cut-off, trừ cam kết đã chấp nhận còn hiệu lực |

Hai mã khác nhau không đủ chứng minh hai nhu cầu độc lập. Nếu hai yêu cầu cùng hóa đơn hoặc cùng nghĩa vụ thanh toán, ngân hàng phải xác minh để tránh giải ngân trùng.

## 18. Tải cao, độ trễ và tính đúng của trạng thái hạn mức

Vào ngày cuối được rút vốn, nhiều yêu cầu có thể đến đồng thời từ các chi nhánh/kênh. Ngân hàng cần xác định mục tiêu độ trễ p95/p99 cho tra cứu trạng thái hạn mức, nhận yêu cầu, kiểm tra điều kiện, chấp nhận drawdown, giữ chỗ và chuyển trạng thái hết hạn.

Các yêu cầu nghiệp vụ cần bảo đảm:

- Mốc cut-off và múi giờ được xác định thống nhất trong hợp đồng và hồ sơ.
- Yêu cầu được nhận, chấp nhận, từ chối hoặc còn chờ phải có thời điểm và trạng thái rõ.
- Hết thời hạn rút vốn phải chặn drawdown mới ngay theo mốc hiệu lực; không dựa vào cache hạn mức cũ.
- Yêu cầu đã được chấp nhận ràng buộc trước cut-off được xử lý theo điều khoản; không bị xóa chỉ vì tác vụ đóng hạn mức chạy sau.
- Phần hạn mức chưa sử dụng chỉ được giải phóng một lần.
- Dư nợ đã giải ngân không bị xóa hoặc chuyển thành 0 khi đóng hạn mức.
- Khoản trả gốc sau ngày hết hạn không làm tăng quyền rút mới nếu chưa gia hạn/tái cấp.
- Nhiều sự kiện trả nợ, giải ngân, bảo lãnh và hết hạn cùng lúc phải cập nhật mức sử dụng không vượt giới hạn.
- Timeout khi chưa rõ drawdown đã được chấp nhận/giải ngân phải tra cứu mã gốc; không gửi yêu cầu mới để thử.
- Số dư dư nợ, lãi/phí, cam kết ngoại bảng, tài sản bảo đảm và quyền rút vốn phải được đối chiếu độc lập.

### Đối soát khi kết quả đóng hạn mức chưa rõ

Nếu tác vụ đóng hạn mức timeout hoặc khách hàng không nhận được thông báo:

1. Tra cứu mã hạn mức FAC-2025-100 và phiên bản hợp đồng.
2. Kiểm tra ngày cuối được rút vốn, ngày đáo hạn cuối cùng và múi giờ/cut-off.
3. Kiểm tra trạng thái từng drawdown, khoản đã giữ chỗ và khoản đã được chấp nhận trước hạn.
4. Đối chiếu dư nợ gốc từng khoản với sổ cho vay.
5. Đối chiếu phần hạn mức chưa sử dụng và trạng thái giải phóng cam kết.
6. Kiểm tra lãi/phí còn phải thu và các khoản thanh toán đang pending.
7. Kiểm tra bảo lãnh/thư tín dụng còn hiệu lực và claim period.
8. Xác định tài sản bảo đảm còn bảo đảm cho nghĩa vụ nào.
9. Trả lại trạng thái đóng hạn mức gốc; không đóng lần hai hoặc xóa dư nợ.

Nếu hạn mức đã đóng nhưng thông báo thất bại, gửi lại thông báo theo cùng mã sự kiện. Nếu trạng thái chưa được đóng, kiểm tra các yêu cầu được chấp nhận trước cut-off rồi thực hiện đóng theo hợp đồng. Không kéo dài ngày hiệu lực chỉ để xử lý timeout thông báo.

## 19. Đối soát cuối ngày và quản lý sau hết hạn

Sau ngày hết thời hạn rút vốn, ngân hàng phải đối chiếu ít nhất:

- Danh sách hạn mức đến hạn và trạng thái đóng/được gia hạn.
- Hạn mức ban đầu, phần đã sử dụng, phần chưa sử dụng và phần đã giải phóng.
- Từng drawdown còn dư nợ, ngày đáo hạn, lãi suất và lịch trả.
- Khoản rút đã được chấp nhận/giữ chỗ trước cut-off nhưng chưa giải ngân.
- Lãi phát sinh, lãi đến hạn, phí cam kết và phí còn phải thu.
- Bảo lãnh/thư tín dụng còn hiệu lực, số dư cam kết và claim period.
- Tài sản bảo đảm còn ràng buộc và nghĩa vụ được bảo đảm.
- Khoản thanh toán, thu nợ, đảo, hoàn và giao dịch đang pending.
- Quyết định gia hạn/tái cấp, ngày hiệu lực và người phê duyệt.
- Thông báo khách hàng và trạng thái xác nhận.

Với tình huống Minh Phát tại ngày 14/12/2026:

| Chỉ tiêu | Giá trị sau khi hết thời hạn rút vốn |
|---|---:|
| Hạn mức ban đầu | 1.000.000.000 VND |
| Quyền rút mới | 0 VND |
| Drawdown 1 còn dư nợ | 300.000.000 VND |
| Drawdown 2 còn dư nợ | 200.000.000 VND |
| Tổng dư nợ gốc | 500.000.000 VND |
| Phần hạn mức chưa sử dụng đã giải phóng | 500.000.000 VND |
| Ngày đáo hạn DD-001 | 14/03/2027 |
| Ngày đáo hạn DD-002 | 17/02/2027 |
| Tài sản bảo đảm | Tiếp tục ràng buộc theo hợp đồng |

Khi thu 100.000.000 VND gốc ngày 15/01/2027, tổng dư nợ còn 400.000.000 VND. Quyền rút mới vẫn bằng 0 VND. Báo cáo phải thể hiện đồng thời trạng thái hạn mức đã hết thời hạn và nghĩa vụ khoản vay còn mở.

## 20. Ngoại lệ nghiệp vụ

| Tình huống | Cách xử lý |
|---|---|
| Hạn mức hết thời hạn rút vốn nhưng drawdown còn trong hạn | Tiếp tục theo dõi và thu theo lịch drawdown; không tự chuyển quá hạn. |
| Hạn mức hết hạn đồng thời là ngày tất toán cuối cùng | Thu toàn bộ nghĩa vụ đến hạn theo hợp đồng; phần chưa trả chuyển trạng thái phù hợp. |
| Drawdown đáo hạn sau ngày hết hạn rút vốn nhưng hợp đồng cấm | Không chấp nhận cấu trúc này khi duyệt/rút; nếu đã phát sinh, chuyển xử lý ngoại lệ và pháp lý theo thẩm quyền. |
| Drawdown được chấp nhận trước cut-off nhưng giải ngân sau cut-off | Kiểm tra cam kết ràng buộc và điều khoản; tiếp tục chỉ khi có căn cứ. |
| Yêu cầu rút mới gửi sau cut-off | Từ chối theo trạng thái hạn mức; hướng dẫn gia hạn/tái cấp nếu khách hàng có nhu cầu. |
| Khách hàng trả gốc sau ngày hết hạn | Giảm dư nợ; không khôi phục quyền rút nếu chưa gia hạn/tái cấp. |
| Có bảo lãnh còn hiệu lực | Tiếp tục theo dõi đến khi hết hiệu lực/claim period và không còn nghĩa vụ. |
| Ngân hàng phải trả thay sau ngày hết hạn | Ghi nhận khoản phải thu khách hàng theo hợp đồng bảo lãnh; xử lý tài sản bảo đảm nếu đủ điều kiện. |
| Tài sản bảo đảm dùng chung cho khoản vay và bảo lãnh | Chỉ giải chấp sau khi tất cả nghĩa vụ được bảo đảm đã hoàn tất hoặc được giải phóng hợp lệ. |
| Lãi/phí còn phải thu sau khi gốc đã trả | Tiếp tục thu và chỉ đóng hồ sơ khi nghĩa vụ liên quan đã được xử lý. |
| Hạn mức được gia hạn sau ngày hết hạn | Xác định khoảng đóng, ngày hiệu lực và quyền rút; không ghi hiệu lực hồi tố nếu không có căn cứ. |
| Hạn mức được gia hạn nhưng khách hàng đang quá hạn | Áp dụng điều kiện tái cấp, khắc phục vi phạm và cấp phê duyệt phù hợp; không mặc nhiên mở quyền rút. |
| Hệ thống đóng hạn mức nhưng dư nợ bị đặt về 0 | Sai lệch nghiêm trọng; khôi phục trạng thái dư nợ theo sổ khoản vay và đối chiếu bút toán. |
| Thông báo hết hạn gửi trùng | Liên kết cùng sự kiện đóng; không tạo thêm bút toán hoặc thay đổi trạng thái lần hai. |
| Khách hàng gửi lại drawdown cũ sau cut-off | Tra cứu yêu cầu gốc; không tạo drawdown mới do retry. |
| Hai drawdown khác mã được gửi trước cut-off | Xử lý riêng theo điều kiện và hạn mức; không coi là retry nếu là hai chỉ thị độc lập. |

## 21. Tiêu chí nghiệm thu nghiệp vụ

| Trường hợp kiểm tra | Kết quả mong đợi |
|---|---|
| Hạn mức 1 tỷ VND hết thời hạn rút vốn ngày 14/12, còn dư nợ 500 triệu | Quyền rút mới bằng 0; dư nợ gốc 500 triệu vẫn được theo dõi theo hai drawdown. |
| Drawdown có ngày đáo hạn sau ngày hết thời hạn rút vốn và hợp đồng cho phép | Khoản vay tiếp tục trong hạn đến ngày đáo hạn riêng; không tự chuyển quá hạn. |
| Hợp đồng quy định ngày hết hạn hạn mức là ngày tất toán cuối cùng | Toàn bộ gốc/lãi/phí đến hạn phải được thu hoặc xử lý theo điều khoản. |
| Phần hạn mức chưa sử dụng 500 triệu hết thời hạn | Giải phóng cam kết/quyền rút; không ghi thành khoản thu nợ hoặc giảm dư nợ đã giải ngân. |
| Khách hàng trả 100 triệu gốc sau ngày hết hạn | Tổng dư nợ giảm từ 500 xuống 400 triệu; quyền rút mới vẫn bằng 0. |
| Khoản rút đã được chấp nhận ràng buộc trước cut-off nhưng giải ngân sau đó | Tiếp tục chỉ khi hợp đồng cho phép; không tạo mã drawdown thay thế. |
| Yêu cầu mới gửi sau cut-off | Từ chối theo hạn mức đã hết thời hạn, trừ gia hạn/tái cấp có hiệu lực. |
| Bảo lãnh 200 triệu còn hiệu lực khi hạn mức vay hết hạn | Tiếp tục theo dõi cam kết và claim period; không tự giải phóng. |
| Dư nợ gốc đã về 0 nhưng còn lãi/phí | Hồ sơ chưa được coi là tất toán đầy đủ nếu còn nghĩa vụ phải thu. |
| Khoản vay đã tất toán nhưng bảo lãnh còn hiệu lực | Chưa giải chấp tài sản bảo đảm nếu tài sản còn bảo đảm cho bảo lãnh. |
| Hạn mức quay vòng hết thời hạn, khách hàng trả gốc | Dư nợ giảm; không tự khôi phục quyền rút vốn. |
| Hạn mức được gia hạn hợp lệ | Quyền rút chỉ mở theo ngày hiệu lực, giới hạn và điều kiện trong văn bản gia hạn. |
| Retry cùng mã drawdown sau timeout | Trả trạng thái giao dịch gốc; không giữ chỗ hoặc giải ngân lần hai. |
| Hai drawdown độc lập trước ngày hết hạn | Có hai mã, hai hồ sơ, hai khoản dư nợ/lịch trả riêng; tổng sử dụng không vượt hạn mức. |
| Đối soát sau khi hết thời hạn | Trạng thái hạn mức, dư nợ từng drawdown, phần cam kết đã giải phóng, lãi/phí, bảo lãnh và tài sản bảo đảm khớp hoặc có sai lệch được giao xử lý. |

Hạn mức hết hiệu lực khi còn nghĩa vụ chưa tất toán được xử lý đúng khi ngân hàng chấm dứt quyền rút mới tại đúng mốc hợp đồng, giải phóng đúng phần cam kết chưa sử dụng, giữ nguyên và tiếp tục quản lý dư nợ đã giải ngân, tính lãi/phí đến thời điểm phù hợp, theo dõi riêng bảo lãnh/thư tín dụng và chỉ giải chấp tài sản khi toàn bộ nghĩa vụ được bảo đảm đã hoàn tất. Ngày hết thời hạn rút vốn không tự động là ngày tất toán khoản vay; ngày đáo hạn từng drawdown và ngày đáo hạn cuối cùng phải được xác định theo hợp đồng. Retry cùng yêu cầu không tạo quyền rút hoặc giải ngân lần hai, còn các drawdown độc lập phải được theo dõi riêng đến khi tất toán.
