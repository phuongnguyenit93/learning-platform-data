# Thực hành lần theo chuyển khoản nội bộ có phí và giữ tiền

Chuyển khoản nội bộ là giao dịch chuyển tiền giữa hai tài khoản cùng một ngân hàng. Dù không cần quyết toán qua ngân hàng bên ngoài, ngân hàng vẫn phải kiểm soát quyền của người lập lệnh, trạng thái tài khoản nguồn và đích, số dư khả dụng, hạn mức, khoản phí, giữ tiền và bút toán ghi nợ/ghi có. Khi xử lý bất đồng bộ hoặc cần phê duyệt, khoản tiền có thể được giữ trước khi ghi sổ. Người phân tích nghiệp vụ phải lần theo được từ yêu cầu ban đầu đến kết quả cuối cùng và giải thích được mỗi bước đã làm thay đổi số dư nào.

Bài thực hành này dùng một giao dịch VND đơn giản để làm rõ ba việc: giữ tiền không phải là ghi nợ cuối cùng; phí là một thành phần riêng cần được tính và hạch toán đúng; và một yêu cầu gửi lại do timeout phải được phân biệt với hai lệnh chuyển tiền độc lập.

## 1. Hồ sơ tình huống và dữ kiện giao dịch

Khách hàng cá nhân Nguyễn An có tài khoản thanh toán VND tại Ngân hàng A. An đăng nhập kênh ngân hàng số và yêu cầu chuyển tiền cho Trần Bình, người cũng có tài khoản thanh toán VND tại Ngân hàng A.

| Dữ kiện | Giá trị giả định |
|---|---|
| Khách hàng gửi | Nguyễn An, **CIF-10025** |
| Tài khoản nguồn | **ACC-10025**, tài khoản thanh toán VND |
| Số dư sổ cái trước giao dịch | 8.000.000 VND |
| Số dư khả dụng trước giao dịch | 8.000.000 VND, giả định không có khoản giữ/phong tỏa khác |
| Người thụ hưởng | Trần Bình, **CIF-20040** |
| Tài khoản thụ hưởng | **ACC-20040**, tài khoản thanh toán VND cùng ngân hàng |
| Số tiền chuyển | 5.000.000 VND |
| Phí chuyển khoản | 10.000 VND, thu riêng từ tài khoản nguồn |
| Tổng số tiền cần có | 5.010.000 VND |
| Hạn mức chuyển khoản | 6.000.000 VND/lệnh, giả định xét trên tiền gốc |
| Mã yêu cầu | **REQ-20261215-0001** |
| Mã giao dịch ngân hàng | **TRF-20261215-0001** |

Các giả định nghiệp vụ của tình huống:

- Hai tài khoản đều hoạt động, cùng đồng tiền VND và được phép ghi nợ/ghi có.
- An là chủ tài khoản nguồn và có quyền chuyển khoản qua kênh số.
- Tài khoản nguồn đủ số dư cho tiền gốc và phí.
- Phí 10.000 VND được thu riêng, không khấu trừ vào số tiền Bình nhận.
- Khoản giữ được tạo trước khi ghi sổ vì lệnh phải qua bước kiểm tra/phê duyệt và xử lý ghi sổ. Với sản phẩm ghi sổ tức thời, ngân hàng có thể không cần trạng thái giữ riêng; bài này giả định có bước giữ để minh họa.
- Không có chuyển đổi ngoại tệ, thuế hoặc phí ngân hàng bên ngoài trong ví dụ.

Mục tiêu của giao dịch là Bình nhận đủ 5.000.000 VND, An bị ghi nợ tổng cộng 5.010.000 VND và ngân hàng ghi nhận 10.000 VND phí theo biểu phí có hiệu lực.

## 2. Hồ sơ và điều kiện trước khi tạo lệnh

Trước khi giữ tiền, ngân hàng phải xác định đúng chủ thể và tài khoản. Hồ sơ giao dịch cần lưu hoặc tham chiếu:

| Nhóm kiểm tra | Dữ liệu/căn cứ | Kết quả trong tình huống |
|---|---|---|
| Khách hàng | CIF, trạng thái KYC, trạng thái quan hệ | CIF-10025 hợp lệ, không có hạn chế ngăn giao dịch |
| Người thực hiện | Phiên đăng nhập, phương thức xác thực, quyền trên kênh | An là chủ tài khoản và được phép lập lệnh |
| Tài khoản nguồn | Số tài khoản, đồng tiền, trạng thái, quyền ghi nợ | ACC-10025 hoạt động, VND, cho phép ghi nợ |
| Người thụ hưởng | CIF, thông tin nhận diện, trạng thái khách hàng | Trần Bình được xác định đúng |
| Tài khoản đích | Số tài khoản, đồng tiền, trạng thái, quyền ghi có | ACC-20040 hoạt động, VND, cho phép ghi có |
| Nội dung lệnh | Số tiền, đồng tiền, nội dung, thời điểm | 5.000.000 VND |
| Biểu phí | Mã phí, phiên bản, cơ sở tính, tài khoản thu | 10.000 VND/lệnh, thu riêng từ ACC-10025 |
| Hạn mức | Hạn mức mỗi lệnh/ngày và mức đã sử dụng | 5.000.000 VND không vượt 6.000.000 VND/lệnh |

Nếu tài khoản nguồn bị phong tỏa, người thực hiện không có quyền chuyển tiền, tài khoản đích không nhận được tiền hoặc hồ sơ có hạn chế phù hợp, ngân hàng phải từ chối hoặc chuyển xử lý theo quy tắc. Không được tạo khoản giữ và ghi nợ chỉ vì khách hàng đã nhập đủ thông tin người thụ hưởng.

### Phân biệt quyền và hạn mức

Quyền xác định người đó có được yêu cầu chuyển tiền từ tài khoản hay không. Hạn mức xác định số tiền tối đa được thực hiện trong phạm vi quy định. Đủ hạn mức không thay thế quyền giao dịch; có quyền giao dịch cũng không cho phép vượt hạn mức.

Trong tình huống này, hạn mức 6.000.000 VND/lệnh chỉ áp dụng cho tiền gốc. Vì vậy, 5.000.000 VND đạt điều kiện hạn mức. Tuy nhiên, số dư khả dụng phải đủ cho tổng 5.010.000 VND vì phí được thu riêng. Nếu chính sách của một ngân hàng quy định hạn mức tính trên tổng số tiền ghi nợ, phải so sánh 5.010.000 VND với hạn mức thay vì chỉ so sánh tiền gốc.

## 3. Tính số tiền cần giữ

Ngân hàng phải xác định số tiền cần bảo đảm trước khi chấp nhận lệnh. Với phí thu riêng:

\[
\text{Tổng tiền cần giữ} = \text{Tiền gốc chuyển} + \text{Phí phải thu}
\]

\[
5.000.000 + 10.000 = 5.010.000\text{ VND}
\]

Tài khoản có 8.000.000 VND khả dụng nên đủ tiền. Sau khi giữ 5.010.000 VND:

| Thành phần | Trước giữ | Sau giữ |
|---|---:|---:|
| Số dư sổ cái | 8.000.000 VND | 8.000.000 VND |
| Khoản giữ cho lệnh | 0 VND | 5.010.000 VND |
| Số dư khả dụng | 8.000.000 VND | 2.990.000 VND |

Khoản giữ làm giảm số dư khả dụng, nhưng trong mô hình này chưa tạo bút toán ghi nợ cuối cùng trên sổ phụ. Số dư sổ cái vẫn là 8.000.000 VND. Ngân hàng phải thể hiện rõ khoản giữ gắn với REQ-20261215-0001 để không sử dụng cùng số tiền cho một giao dịch khác.

Nếu chỉ giữ 5.000.000 VND mà bỏ qua phí 10.000 VND, khách hàng có thể còn đủ tiền gốc nhưng thiếu tiền thu phí khi ghi sổ. Điều này có thể khiến giao dịch đã được duyệt nhưng không hoàn tất. Quy tắc tính số tiền giữ phải nhất quán với cách thu phí đã thông báo.

## 4. Lần theo các trạng thái của lệnh

Một lệnh chuyển khoản nội bộ có thể được theo dõi qua các trạng thái nghiệp vụ:

| Trạng thái | Ý nghĩa | Tác động tài chính |
|---|---|---|
| Draft/Initiated | Khách hàng nhập và gửi yêu cầu | Chưa thay đổi số dư |
| Validating | Ngân hàng kiểm tra hồ sơ, quyền, tài khoản, phí, số dư và hạn mức | Chưa ghi nợ; chưa có khoản giữ nếu chưa qua kiểm tra |
| Rejected | Lệnh không đạt điều kiện | Không ghi nợ; nếu đã giữ trước đó thì giải phóng khoản giữ |
| Reserved/Held | Ngân hàng đã giữ tiền để bảo đảm xử lý | Số dư khả dụng giảm; số dư sổ cái chưa đổi trong mô hình giả định |
| Awaiting approval | Lệnh chờ chữ ký/phê duyệt bổ sung | Khoản giữ tiếp tục tồn tại theo thời hạn chính sách; chưa ghi nợ cuối cùng |
| Approved | Đã đủ quyền và phê duyệt | Có thể chuyển sang ghi sổ; chưa được coi là hoàn tất nếu bút toán chưa thành công |
| Posting | Đang ghi nợ nguồn, ghi có đích và ghi nhận phí | Phải bảo đảm các thành phần tài chính cùng hoàn tất hoặc được xử lý như một giao dịch chưa rõ kết quả |
| Posted/Completed | Các bút toán cần thiết đã được ghi nhận | Số dư sổ cái nguồn giảm, số dư đích tăng, phí được ghi nhận; khoản giữ được tiêu thụ/giải phóng |
| Reversed/Cancelled | Lệnh bị hủy/đảo theo căn cứ hợp lệ | Khoản giữ được giải phóng hoặc bút toán đảo được ghi nhận tùy lệnh đã ghi sổ hay chưa |
| Pending investigation | Kết quả chưa xác định | Không gửi lệnh mới để thử lại; tra cứu theo mã yêu cầu và bút toán gốc |

Trạng thái phải phản ánh đúng điểm đã hoàn tất. “Đã xác thực”, “đã duyệt”, “đã giữ tiền”, “đã ghi sổ” và “đã hoàn tất” không phải các cách diễn đạt thay thế nhau.

### Luồng xử lý minh họa

~~~mermaid
flowchart TD
    A[Khách hàng gửi lệnh 5.000.000 VND] --> B[Kiểm tra hồ sơ, quyền, tài khoản]
    B --> C{Đủ điều kiện?}
    C -- Không --> D[Từ chối, không ghi nợ]
    C -- Có --> E[Kiểm tra hạn mức và tổng tiền 5.010.000]
    E --> F{Đủ số dư khả dụng?}
    F -- Không --> D
    F -- Có --> G[Giữ 5.010.000 VND]
    G --> H[Phê duyệt và ghi sổ]
    H --> I{Bút toán hoàn tất?}
    I -- Có --> J[Ghi nợ nguồn, ghi có đích, ghi nhận phí]
    J --> K[Tiêu thụ/giải phóng hold, hoàn tất]
    I -- Không rõ --> L[Tra cứu theo mã giao dịch gốc]
    I -- Thất bại chắc chắn --> M[Giải phóng hold hoặc đảo bút toán]
~~~

## 5. Bút toán khi chuyển khoản thành công

Khi lệnh được chấp nhận và ghi sổ thành công, ngân hàng phải phản ánh ba thành phần: giảm nghĩa vụ tiền gửi với An, tăng nghĩa vụ tiền gửi với Bình và ghi nhận doanh thu phí.

Với giả định phí 10.000 VND được thu riêng và không có thuế trong ví dụ:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Ghi nợ tài khoản nguồn ACC-10025 | Tiền gửi thanh toán của An: 5.010.000 | — |
| Ghi có tài khoản đích ACC-20040 | — | Tiền gửi thanh toán của Bình: 5.000.000 |
| Ghi nhận phí chuyển khoản | — | Thu nhập phí dịch vụ: 10.000 |
| **Tổng** | **5.010.000** | **5.010.000** |

Diễn giải theo biến động số dư:

| Thành phần | Trước ghi sổ | Biến động | Sau ghi sổ |
|---|---:|---:|---:|
| Số dư sổ cái An | 8.000.000 VND | -5.010.000 VND | 2.990.000 VND |
| Số dư khả dụng An | 2.990.000 VND sau giữ | Hold được tiêu thụ khi ghi nợ | 2.990.000 VND |
| Số dư Bình | Giả định 1.000.000 VND | +5.000.000 VND | 6.000.000 VND |
| Doanh thu phí ngân hàng | — | +10.000 VND | +10.000 VND |

Số dư khả dụng của An không giảm thêm 5.010.000 VND khi ghi sổ nếu khoản giữ trước đó đã chiếm dụng đúng số tiền và được chuyển thành bút toán. Sau khi ghi nợ, khoản giữ phải được đóng hoặc tiêu thụ để không trừ hai lần. Nếu ngân hàng ghi nợ mà vẫn để nguyên hold, số dư khả dụng sẽ bị giảm sai.

Đây là bút toán khái quát cho giao dịch nội bộ cùng ngân hàng. Hệ thống kế toán có thể sử dụng tài khoản trung gian hoặc tài khoản điều chuyển nội bộ, nhưng sổ phụ nguồn, sổ phụ đích và doanh thu phí phải đối chiếu được với cùng mã giao dịch.

## 6. Khi lệnh bị từ chối sau khi đã giữ tiền

Giả sử ngân hàng đã giữ 5.010.000 VND nhưng trong bước phê duyệt phát hiện người thực hiện không đáp ứng quy tắc phê duyệt bổ sung. Lệnh bị từ chối trước khi ghi sổ.

Kết quả cần đạt:

- Không ghi nợ tiền gốc 5.000.000 VND.
- Không ghi nhận phí 10.000 VND nếu sự kiện thu phí chưa phát sinh theo biểu phí.
- Giải phóng khoản giữ 5.010.000 VND.
- Số dư sổ cái An vẫn là 8.000.000 VND.
- Số dư khả dụng An trở lại 8.000.000 VND, giả định không có giao dịch khác.
- Tài khoản Bình không thay đổi.
- Hồ sơ lưu lý do từ chối, người/quy tắc phê duyệt, thời điểm giải phóng và mã yêu cầu.

Nếu biểu phí quy định một khoản phí xử lý hồ sơ riêng đã phát sinh ngay khi tiếp nhận, ngân hàng chỉ được thu khoản đó theo đúng điều kiện đã công bố. Không tự động thu phí chuyển khoản thành công khi lệnh chưa được thực hiện.

## 7. Xử lý timeout và trạng thái chưa rõ

Một tình huống phổ biến là khách hàng nhấn chuyển tiền, kênh bị timeout và không biết giao dịch đã hoàn tất hay chưa. Timeout của kênh chỉ cho biết chưa nhận được phản hồi trong thời gian chờ; nó không chứng minh rằng ngân hàng chưa ghi sổ.

Giả sử REQ-20261215-0001 đã được ghi sổ thành công nhưng phản hồi về ứng dụng bị mất. Khách hàng gửi lại đúng yêu cầu với cùng mã tham chiếu. Ngân hàng phải tra cứu kết quả gốc và trả lại trạng thái Completed. Không được:

- Giữ thêm 5.010.000 VND lần thứ hai.
- Ghi nợ An thêm 5.010.000 VND.
- Ghi có Bình thêm 5.000.000 VND.
- Thu thêm 10.000 VND phí.
- Cộng thêm một lần sử dụng hạn mức cho cùng lệnh.

Nếu hệ thống chưa xác định được lệnh đã ghi sổ hay chưa, trạng thái phải là Pending investigation hoặc trạng thái tương đương. Tra cứu cần dựa trên mã yêu cầu, mã giao dịch, bút toán tài khoản nguồn/đích, khoản giữ và nhật ký xử lý. Không tạo một mã yêu cầu mới để “thử lại” khi kết quả lệnh gốc chưa rõ.

### Phân biệt gửi lại cùng lệnh và hai lệnh hợp lệ

| Tiêu chí | Gửi lại cùng lệnh | Hai lệnh độc lập |
|---|---|---|
| Mã yêu cầu | Cùng mã yêu cầu/idempotency của lệnh gốc | Hai mã yêu cầu riêng |
| Ý chí khách hàng | Một chỉ thị bị gửi lại vì chưa nhận phản hồi | Khách hàng chủ động xác nhận hai lần chuyển riêng |
| Khoản giữ | Tối đa một khoản giữ cho cùng lệnh | Mỗi lệnh có thể tạo một khoản giữ riêng |
| Bút toán | Chỉ ghi nợ/ghi có/phí một lần | Mỗi lệnh ghi nợ/ghi có/phí theo điều kiện riêng |
| Hạn mức | Không cộng thêm lần sử dụng do retry | Mỗi lệnh được tính vào hạn mức theo chính sách |

Ví dụ, An chủ động tạo hai lệnh riêng: REQ-0001 chuyển 5.000.000 VND và REQ-0002 chuyển 1.000.000 VND cho Bình. Nếu cả hai lệnh hợp lệ và đủ số dư, ngân hàng có thể ghi nợ hai lần và thu phí theo biểu phí của từng lệnh. Dù số tiền hoặc người thụ hưởng giống nhau, không được gộp hai lệnh độc lập thành một.

Không dùng riêng tài khoản nguồn, tài khoản đích, số tiền hoặc thời điểm gần nhau để kết luận trùng. Định danh yêu cầu và lịch sử xác nhận của khách hàng là căn cứ chính; kiểm soát phát hiện giao dịch đáng ngờ hoặc giới hạn tần suất là lớp kiểm soát riêng.

## 8. Đảo giao dịch sau khi đã ghi sổ

Nếu lệnh đã ghi nợ An và ghi có Bình nhưng sau đó phát hiện cần hoàn nguyên theo căn cứ hợp lệ, ngân hàng phải tạo giao dịch đảo có tham chiếu lệnh gốc. Không xóa bút toán ban đầu.

Ví dụ đảo toàn bộ giao dịch:

| Bút toán đảo | Nợ | Có |
|---|---:|---:|
| Thu hồi tiền đã ghi có cho Bình theo căn cứ hợp lệ | Tiền gửi thanh toán của Bình: 5.000.000 | — |
| Hoàn lại tiền gốc cho An | — | Tiền gửi thanh toán của An: 5.000.000 |
| Điều chỉnh phí nếu điều kiện yêu cầu hoàn phí | Nợ/giảm thu nhập phí: 10.000 | Có tiền gửi thanh toán của An: 10.000 |

Bút toán thực tế phụ thuộc lý do đảo, quyền thu hồi tiền đã ghi có, trạng thái tài khoản đích và chính sách phí. Nếu không thể thu hồi tiền từ tài khoản Bình vì tiền đã được sử dụng hoặc tài khoản bị hạn chế, ngân hàng phải chuyển xử lý khoản phải thu/tranh chấp theo quy trình. Không ghi có lại cho An mà không xác định cách xử lý nghĩa vụ với Bình và rủi ro tổn thất.

Nếu giao dịch bị từ chối trước ghi sổ thì chỉ giải phóng hold; không cần tạo bút toán đảo tiền gốc chưa từng ghi nhận. Nếu giao dịch đã ghi sổ rồi mới hoàn nguyên, phải có bút toán đảo riêng và liên kết giao dịch gốc.

## 9. Phí và các trường hợp tính phí đặc biệt

Trong tình huống chính, phí là 10.000 VND/lệnh và được thu riêng. Khi vận dụng cho sản phẩm khác, cần làm rõ:

- Phí tính theo lệnh tạo mới, lệnh thành công, số tiền chuyển hay theo gói dịch vụ.
- Phí thu từ tài khoản nguồn hay một tài khoản phí riêng.
- Phí có được cộng vào số tiền giữ hay thu ở thời điểm ghi sổ.
- Nếu giao dịch thất bại, phí nào được hoàn hoặc không hoàn.
- Nếu lệnh được sửa trước ghi sổ, phí được tính theo số tiền cũ hay số tiền mới.
- Nếu lệnh chuyển nội bộ giữa hai tài khoản cùng CIF, có được miễn phí theo gói hay không.
- Nếu có thuế, phí tổng phải tách thành doanh thu phí và khoản thuế phải nộp theo quy định.

Không tự ý trừ phí vào số tiền Bình nhận nếu khách hàng đã chọn phương thức thu riêng. Nếu khách hàng chọn phương thức người thụ hưởng chịu phí, hợp đồng và màn hình xác nhận phải cho biết số tiền Bình nhận thực tế và khoản phí bị khấu trừ như thế nào.

## 10. Đối soát giao dịch nội bộ cuối ngày

Vì hai tài khoản cùng ngân hàng, giao dịch không cần đối soát với ngân hàng bên ngoài, nhưng vẫn cần đối chiếu giữa lệnh, sổ phụ, sổ cái, khoản giữ và sổ phí. Với mỗi mã giao dịch, ngân hàng cần kiểm tra:

1. Lệnh đã được tạo bởi người có quyền và qua đúng cấp phê duyệt.
2. Khoản giữ đã được tạo đúng số tiền 5.010.000 VND và gắn với mã yêu cầu.
3. Nếu thành công, tài khoản nguồn giảm đúng 5.010.000 VND.
4. Tài khoản đích tăng đúng 5.000.000 VND.
5. Doanh thu phí ghi nhận đúng 10.000 VND hoặc được xử lý theo điều khoản miễn/hoàn.
6. Khoản giữ đã được tiêu thụ/giải phóng, không còn làm giảm khả dụng lần thứ hai.
7. Tổng Nợ bằng tổng Có theo đồng tiền ghi sổ.
8. Hạn mức đã sử dụng được cập nhật một lần cho mỗi lệnh hợp lệ.
9. Lệnh bị từ chối không có bút toán tiền gốc/phí trái quy tắc; khoản giữ được giải phóng.
10. Lệnh đang chờ có danh sách tồn đọng, người xử lý và thời hạn tra soát.

### Bảng đối chiếu số dư của ca thành công

| Đối tượng | Số dư trước | Biến động | Số dư sau |
|---|---:|---:|---:|
| An – ACC-10025 | 8.000.000 VND | -5.010.000 VND | 2.990.000 VND |
| Bình – ACC-20040 | 1.000.000 VND | +5.000.000 VND | 6.000.000 VND |
| Ngân hàng – doanh thu phí | 0 VND | +10.000 VND | +10.000 VND |

Đối chiếu này giả định không có giao dịch khác trong kỳ. Nếu có nhiều giao dịch đồng thời, phải đối chiếu theo từng mã giao dịch rồi tổng hợp theo tài khoản và đồng tiền.

## 11. Tải cao, độ trễ và tính đúng của số dư

Khi có nhiều lệnh chuyển nội bộ đồng thời, ngân hàng cần quy định mục tiêu độ trễ riêng cho xác thực, kiểm tra quyền, kiểm tra hạn mức/số dư, tạo hold, phê duyệt, ghi sổ và trả kết quả. Theo dõi p95/p99 cho từng chặng giúp phân biệt thời gian phản hồi khách hàng với thời gian hoàn tất bút toán.

Các yêu cầu nghiệp vụ cần giữ:

- Việc kiểm tra số dư khả dụng và giữ tiền phải nhất quán để hai lệnh đồng thời không cùng sử dụng một phần số dư.
- Ghi nợ nguồn, ghi có đích và ghi nhận phí phải liên kết trong cùng hồ sơ giao dịch; không báo thành công nếu chỉ một phía đã ghi sổ.
- Một mã yêu cầu chỉ tạo một khoản giữ, một lần ghi nợ, một lần ghi có và một lần thu phí.
- Hai mã yêu cầu độc lập được xử lý riêng và chỉ thành công khi từng lệnh đáp ứng số dư/hạn mức tại thời điểm xử lý.
- Khi hold được chuyển thành bút toán, không tiếp tục trừ hold khỏi số dư khả dụng.
- Khi giao dịch timeout, trạng thái phải có thể tra cứu theo mã gốc; không yêu cầu khách hàng tạo mã mới để thử lại.
- Thời gian hold phải được theo dõi; lệnh bị từ chối/hủy phải giải phóng đúng khoản giữ và không để tiền bị treo vô thời hạn.
- Số dư sổ cái, số dư khả dụng, hạn mức và phí phải nhất quán sau mỗi giao dịch và sau đối soát cuối ngày.

### Đối soát khi kết quả chưa rõ

Nếu kênh timeout sau khi ngân hàng đã giữ tiền nhưng chưa rõ bút toán đã ghi sổ chưa, tra cứu theo thứ tự:

1. Mã yêu cầu và mã giao dịch ngân hàng.
2. Trạng thái phê duyệt và quyết định ghi sổ.
3. Khoản giữ trên tài khoản nguồn.
4. Bút toán ghi nợ nguồn và ghi có đích.
5. Bút toán phí và sổ theo dõi doanh thu phí.
6. Trạng thái cập nhật hạn mức.

Nếu chưa có bút toán, tiếp tục xử lý hoặc giải phóng hold theo kết quả cuối cùng. Nếu bút toán đã hoàn tất, trả kết quả thành công và không ghi lần nữa. Nếu chỉ ghi nợ nguồn mà chưa ghi có đích, không được coi giao dịch đã hoàn tất; đưa vào xử lý ngoại lệ, hoàn tất ghi có hoặc thực hiện bút toán khắc phục có kiểm soát. Nếu cả hai phía đã ghi sổ nhưng phản hồi mất, chỉ cần trả lại kết quả hiện có.

## 12. Tiêu chí nghiệm thu nghiệp vụ

| Trường hợp kiểm tra | Kết quả mong đợi |
|---|---|
| An chuyển 5.000.000 VND, phí 10.000 VND, số dư khả dụng 8.000.000 VND | Ngân hàng giữ 5.010.000 VND; số dư sổ cái vẫn 8.000.000 VND; số dư khả dụng còn 2.990.000 VND trước khi ghi sổ. |
| Lệnh được ghi sổ thành công | An giảm 5.010.000 VND; Bình tăng 5.000.000 VND; doanh thu phí tăng 10.000 VND; tổng Nợ bằng tổng Có. |
| Lệnh bị từ chối sau khi giữ tiền nhưng trước ghi sổ | Không ghi nợ tiền gốc/phí nếu chưa phát sinh sự kiện thu; giải phóng 5.010.000 VND; số dư khả dụng An trở lại mức trước giữ. |
| Tài khoản nguồn đủ tiền gốc nhưng thiếu phí | Từ chối hoặc xử lý theo phương thức thu phí đã công bố; không tự giảm tiền chuyển để bù phí. |
| Người thực hiện không có quyền chuyển khoản | Từ chối trước ghi sổ; không tạo biến động số dư. |
| Giao dịch vượt hạn mức | Từ chối hoặc chuyển phê duyệt theo chính sách; không ghi nợ chỉ vì tài khoản đủ số dư. |
| Cùng một mã yêu cầu được gửi lại sau timeout | Trả trạng thái của lệnh gốc; không giữ tiền, ghi nợ, ghi có, thu phí hoặc sử dụng hạn mức lần hai. |
| Hai lệnh riêng có mã yêu cầu khác nhau | Xét độc lập; nếu đều đủ điều kiện thì ghi nhận hai lần chuyển và phí tương ứng. |
| Lệnh đã ghi nợ nguồn nhưng chưa ghi có đích | Trạng thái chưa hoàn tất; xử lý ngoại lệ, không thông báo thành công. |
| Giao dịch bị đảo sau ghi sổ | Có bút toán đảo tham chiếu lệnh gốc; xử lý tiền ở tài khoản đích, phí và số dư nguồn theo căn cứ. |
| Nhiều lệnh đồng thời trên cùng tài khoản nguồn | Không cho phép tổng tiền giữ/ghi nợ vượt số dư khả dụng và hạn mức được phép. |
| Đối soát cuối ngày | Lệnh, hold, sổ phụ nguồn/đích, phí, sổ cái và hạn mức khớp theo từng mã; chênh lệch có trạng thái và người xử lý. |

Một giao dịch chuyển khoản nội bộ có phí và giữ tiền được xem là xử lý đúng khi ngân hàng chứng minh được người yêu cầu có quyền, tài khoản và hạn mức đáp ứng, số tiền giữ bao gồm đúng tiền gốc và phí, bút toán nguồn–đích–phí cân bằng, khoản giữ được tiêu thụ/giải phóng đúng lúc và trạng thái khách hàng nhận được phản ánh kết quả thực tế. Khi có timeout, retry, từ chối hoặc đảo giao dịch, lịch sử theo mã gốc phải đủ để chứng minh không trừ tiền hai lần và cũng không gộp nhầm hai lệnh hợp lệ.
