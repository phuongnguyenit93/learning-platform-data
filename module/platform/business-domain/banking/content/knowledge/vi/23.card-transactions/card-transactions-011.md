# Thực hành lần theo số dư từ cấp phép đến quyết toán và hoàn tiền

Một giao dịch thẻ thường đi qua nhiều mốc: ngân hàng phát hành nhận yêu cầu cấp phép, kiểm tra thẻ và khả năng thanh toán, dành tiền hoặc hạn mức, nhận dữ liệu quyết toán từ tổ chức thẻ, ghi sổ giao dịch, thanh toán với hệ thống thẻ và xử lý hoàn tiền nếu có. Số dư khách hàng không nhất thiết thay đổi tại mọi mốc. Cấp phép thường làm giảm số dư khả dụng thông qua khoản giữ; quyết toán mới làm thay đổi số dư sổ cái hoặc dư nợ; hoàn tiền chỉ làm tăng số dư/giảm dư nợ khi được ghi nhận theo quy trình.

Khi theo dõi giao dịch, cần phân biệt một yêu cầu cấp phép bị gửi lại do timeout với hai giao dịch mua hàng độc lập. Cùng một yêu cầu bị gửi lại chỉ được tạo một khoản giữ và một lần ghi sổ. Hai giao dịch độc lập có mã tham chiếu riêng, được chủ thẻ thực hiện riêng và được ngân hàng chấp nhận riêng thì có thể cùng trừ tiền trên một tài khoản, nếu đủ số dư khả dụng và hạn mức.

Bài thực hành dùng thẻ ghi nợ VND để lần theo số dư từ cấp phép đến clearing, quyết toán và hoàn tiền một phần. Phần cuối nêu cách đọc tương tự với thẻ tín dụng. Các số tiền, thời điểm và tài khoản là dữ liệu giả định cho bài tập; cách hạch toán thực tế phải theo mô hình kế toán, hợp đồng, quy tắc tổ chức thẻ và chính sách của ngân hàng.

## 1. Đề bài thực hành

### 1.1. Hồ sơ thẻ và tài khoản

Khách hàng Nguyễn Minh sử dụng thẻ ghi nợ D-900 liên kết với tài khoản thanh toán VND A-900 tại Ngân hàng A. Ngày 15/12/2026, khách hàng mua hàng tại cùng một cửa hàng M hai lần độc lập. Giao dịch thứ nhất bị gửi lại yêu cầu cấp phép do thiết bị POS không nhận được phản hồi; giao dịch thứ hai là một lần mua hàng mới do khách hàng chủ động thực hiện.

Thông tin tài khoản trước giao dịch:

| Chỉ tiêu | Giá trị |
|---|---:|
| Số dư sổ cái tài khoản A-900 | 40.000.000 VND |
| Khoản giữ đã tồn tại từ giao dịch khác | 2.000.000 VND |
| Số dư khả dụng ban đầu | 38.000.000 VND |
| Trạng thái tài khoản | Hoạt động, không phong tỏa |
| Trạng thái thẻ D-900 | Hoạt động, được phép thanh toán POS |
| Hạn mức POS còn lại trong ngày | 20.000.000 VND |
| Hạn mức tổng ngày còn lại | 30.000.000 VND |

Giả định không có phí giao dịch, không có thấu chi và mọi khoản tiền đều bằng VND. Khoản giữ 2.000.000 VND đã tồn tại trước bài tập, không thuộc hai giao dịch đang xét và không được giải phóng trong thời gian này.

### 1.2. Các sự kiện nhận được

| Thời điểm | Mã/Tham chiếu | Sự kiện | Số tiền | Ghi chú |
|---|---|---:|---:|---|
| 09:00 | P-501 / RRN 710501 | POS gửi yêu cầu cấp phép lần đầu | 6.000.000 | Mua hàng lần thứ nhất tại cửa hàng M. |
| 09:01 | P-501 / RRN 710501 | POS gửi lại cùng yêu cầu cấp phép | 6.000.000 | Lần đầu timeout; cùng thẻ, merchant, số tiền và tham chiếu gốc. |
| 09:05 | P-502 / RRN 710502 | Yêu cầu cấp phép mới | 4.000.000 | Khách hàng chủ động mua thêm; tham chiếu riêng, nghĩa vụ mua hàng riêng. |
| 13:00 | CL-501 / P-501 | Clearing/presentment của giao dịch thứ nhất | 5.500.000 | Số tiền cuối cùng thấp hơn số tiền đã cấp phép 500.000. |
| 13:10 | CL-502 / P-502 | Clearing/presentment của giao dịch thứ hai | 4.000.000 | Bằng số tiền đã cấp phép. |
| 16:00 | SET-900 | Quyết toán lô với tổ chức thẻ | 9.500.000 | Gồm 5.500.000 của P-501 và 4.000.000 của P-502. |
| Ngày 18/12, 10:00 | R-501-01 / P-501 | Cửa hàng hoàn một phần cho giao dịch P-501 | 1.500.000 | Hoàn tiền được chấp nhận; tham chiếu về giao dịch gốc P-501. |
| Ngày 18/12, 10:02 | R-501-01 / EVT-R501-CREDITED | Thông báo hoàn tiền được gửi lại | 1.500.000 | Cùng khoản hoàn, cùng mã tham chiếu, không phải khoản hoàn mới. |

Thông tin bổ sung:

- P-501 được cấp phép thành công ở lần đầu. Lần gửi lúc 09:01 là bản truyền lại cùng yêu cầu, không phải khách hàng mua thêm.
- P-502 có tham chiếu riêng và được khách hàng xác nhận là một lần mua độc lập.
- Ngân hàng đã dành tiền cho khoản cấp phép được chấp nhận.
- Clearing của P-501 là 5.500.000 VND; ngân hàng chấp nhận số tiền clearing hợp lệ và giải phóng phần giữ không sử dụng 500.000 VND.
- Clearing của P-502 là 4.000.000 VND.
- Lô SET-900 đã được quyết toán với tổ chức thẻ, không có phí hoặc chênh lệch khác.
- R-501-01 là khoản hoàn 1.500.000 VND hợp lệ, đã nhận được tiền hoàn theo quy trình quyết toán và được ghi Có tài khoản A-900.
- Thông báo hoàn lúc 10:02 là thông báo lặp của cùng sự kiện, không phải một khoản hoàn tiền thứ hai.

### 1.3. Yêu cầu người học

Hãy lập bảng lần theo số dư và trạng thái tại từng mốc, trả lời:

1. Số dư sổ cái, khoản giữ và số dư khả dụng thay đổi thế nào sau khi P-501 được cấp phép?
2. Lần gửi lại P-501 lúc 09:01 có tạo thêm khoản giữ hoặc tiêu thụ hạn mức lần hai không? Cần dựa vào dữ liệu nào để kết luận?
3. P-502 có phải giao dịch trùng không? Vì sao ngân hàng được phép dành thêm 4.000.000 VND?
4. Khi clearing P-501 là 5.500.000 VND thay vì 6.000.000 VND, số dư sổ cái và số dư khả dụng thay đổi thế nào? Phần 500.000 VND được xử lý ra sao?
5. Clearing P-502 và quyết toán SET-900 tác động đến tài khoản khách hàng thế nào?
6. Khi R-501-01 hoàn 1.500.000 VND, số dư sổ cái và số dư khả dụng thay đổi thế nào?
7. Thông báo hoàn tiền bị gửi lại lúc 10:02 có được ghi Có thêm 1.500.000 VND không?
8. Nếu có một khoản mua mới khác 4.000.000 VND với tham chiếu riêng, ngân hàng cần kiểm tra điều gì trước khi chấp nhận?
9. Những trạng thái nào phải đưa vào đối soát cuối ngày nếu một giao dịch đã cấp phép nhưng chưa thấy clearing hoặc hoàn tiền chưa rõ kết quả?

## 2. Cách đọc vòng đời và dữ liệu tham chiếu

### 2.1. Các mốc nghiệp vụ

| Mốc | Bằng chứng | Ý nghĩa đối với tài khoản ghi nợ |
|---|---|---|
| Authorization request | Yêu cầu cấp phép từ POS/ATM/đơn vị chấp nhận | Ngân hàng kiểm tra thẻ, số dư khả dụng, hạn mức và rủi ro. |
| Authorization response | Chấp nhận hoặc từ chối, kèm mã cấp phép/tham chiếu | Nếu chấp nhận, ngân hàng có thể tạo khoản giữ; chưa nhất thiết ghi Nợ sổ cái. |
| Repeated authorization | Yêu cầu gửi lại cùng tham chiếu gốc | Tra cứu kết quả gốc; không tạo khoản giữ mới nếu là retry. |
| Clearing/presentment | Dữ liệu số tiền cuối cùng từ đơn vị chấp nhận/tổ chức thẻ | Đối chiếu với cấp phép; ghi Nợ tài khoản theo số tiền quyết toán hợp lệ và giải phóng phần giữ tương ứng. |
| Scheme settlement | Kết quả quyết toán giữa ngân hàng và tổ chức thẻ | Tất toán khoản phải trả/nhận thanh toán liên quan; thường không tạo lần ghi Nợ khách hàng thứ hai. |
| Reversal/void | Thông điệp hủy/đảo khoản cấp phép hoặc giao dịch | Giải phóng khoản giữ hoặc ghi bút toán đảo tùy giao dịch đã ghi sổ hay chưa. |
| Refund | Khoản hoàn từ đơn vị chấp nhận sau giao dịch gốc | Ghi Có tài khoản khi khoản hoàn đủ điều kiện và được hạch toán. |

### 2.2. Các mã tham chiếu cần lưu

Một hồ sơ giao dịch thẻ nên liên kết được:

- Mã giao dịch nội bộ của ngân hàng.
- Mã tham chiếu cấp phép như RRN, STAN hoặc mã tương đương theo hệ thống đang dùng.
- Mã cấp phép/authorization code và tham chiếu của đơn vị chấp nhận.
- Mã clearing/presentment và mã lô quyết toán.
- Mã reversal nếu có, cùng tham chiếu đến khoản cấp phép gốc.
- Mã refund riêng và tham chiếu đến giao dịch mua hàng gốc.
- Mã bút toán, ngày hạch toán, ngày giá trị và số tiền thực ghi sổ.

Không phải mọi hệ thống đều dùng cùng một tập trường hoặc cùng cách đặt tên. Cần sử dụng các định danh thực tế của tổ chức thẻ/ngân hàng và lưu quan hệ giữa chúng. Không chỉ so sánh số tiền, thời gian và merchant để kết luận một giao dịch là trùng.

### 2.3. Phân biệt retry với giao dịch độc lập

**Retry cùng giao dịch:** cùng một ý định mua hàng, cùng tham chiếu gốc hoặc có liên kết retry rõ ràng; ngân hàng trả lại kết quả cấp phép đã có và không dành tiền lần hai.

**Giao dịch độc lập:** có ý định mua/rút riêng, tham chiếu riêng, bằng chứng xác thực/chấp nhận riêng và nghĩa vụ thanh toán riêng. Giao dịch độc lập có thể cùng thẻ, cùng merchant, cùng số tiền và gần nhau về thời gian. Nếu đủ số dư và hạn mức, cả hai có thể được chấp nhận và ghi sổ riêng.

Trong đề bài, P-501 lần 09:01 là retry; P-502 là giao dịch độc lập. Không được gộp P-502 vào P-501 chỉ vì cùng cửa hàng M.

## 3. Tự đối chiếu: biến động số dư qua từng mốc

### 3.1. Công thức sử dụng

Với thẻ ghi nợ trong ví dụ:

\[
AvailableBalance = LedgerBalance - ActiveHolds - BlockedFunds
\]

Không có phong tỏa mới và không có thấu chi trong bài tập. `ActiveHolds` gồm khoản giữ cũ 2.000.000 VND và các khoản cấp phép thẻ còn hiệu lực chưa được clearing/hủy.

### 3.2. Bảng số dư tổng hợp

| Mốc | Sự kiện | Số dư sổ cái | Khoản giữ | Số dư khả dụng |
|---|---|---:|---:|---:|
| T0 | Trước P-501 | 40.000.000 | 2.000.000 | 38.000.000 |
| T1 | P-501 được cấp phép 6.000.000 | 40.000.000 | 8.000.000 | 32.000.000 |
| T2 | P-501 được gửi lại cùng tham chiếu | 40.000.000 | 8.000.000 | 32.000.000 |
| T3 | P-502 độc lập được cấp phép 4.000.000 | 40.000.000 | 12.000.000 | 28.000.000 |
| T4 | P-501 clearing 5.500.000; giải phóng phần giữ P-501 | 34.500.000 | 6.000.000 | 28.500.000 |
| T5 | P-502 clearing 4.000.000 | 30.500.000 | 2.000.000 | 28.500.000 |
| T6 | SET-900 quyết toán 9.500.000 với tổ chức thẻ | 30.500.000 | 2.000.000 | 28.500.000 |
| T7 | Nhận thông tin R-501-01, đang chờ ghi Có | 30.500.000 | 2.000.000 | 28.500.000 |
| T8 | R-501-01 được ghi Có 1.500.000 | 32.000.000 | 2.000.000 | 30.000.000 |
| T9 | Thông báo R-501-01 được gửi lại | 32.000.000 | 2.000.000 | 30.000.000 |

### 3.3. Giải thích từng bước

**T0 – số dư ban đầu:** số dư sổ cái 40 triệu; khoản giữ cũ 2 triệu; khả dụng 38 triệu.

**T1 – cấp phép P-501:** ngân hàng chấp nhận yêu cầu 6 triệu và dành 6 triệu. Số dư sổ cái chưa đổi; tổng khoản giữ thành 8 triệu; khả dụng còn 32 triệu.

**T2 – retry P-501:** cùng RRN 710501 và cùng ý định mua. Ngân hàng trả lại trạng thái cấp phép đã có. Không tạo khoản giữ mới, nên các số dư giữ nguyên.

**T3 – cấp phép P-502:** đây là giao dịch mới, có RRN 710502 và ý định mua riêng. Ngân hàng dành thêm 4 triệu. Tổng khoản giữ là 2 + 6 + 4 = 12 triệu; khả dụng còn 28 triệu.

**T4 – clearing P-501:** số tiền cuối cùng là 5,5 triệu. Ngân hàng ghi Nợ tài khoản 5,5 triệu và thay khoản giữ 6 triệu bằng số tiền đã ghi sổ. Phần giữ dư 0,5 triệu được giải phóng. Số dư sổ cái còn 34,5 triệu; khoản giữ còn lại là 2 triệu cũ + 4 triệu của P-502 = 6 triệu; khả dụng 28,5 triệu.

Phần 500.000 VND không phải khoản tiền hoàn từ merchant vì chưa từng bị ghi Nợ sổ cái. Đó là phần cấp phép đã giữ nhưng không được clearing, nên chỉ cần giải phóng khoản giữ.

**T5 – clearing P-502:** ghi Nợ thêm 4 triệu. Khoản giữ 4 triệu của P-502 được thay bằng khoản ghi sổ và giải phóng. Số dư sổ cái còn 30,5 triệu; chỉ còn khoản giữ cũ 2 triệu; khả dụng 28,5 triệu.

**T6 – quyết toán SET-900:** ngân hàng thanh toán 9,5 triệu với tổ chức thẻ. Việc này tất toán nghĩa vụ clearing/settlement giữa ngân hàng và tổ chức thẻ; không ghi Nợ tài khoản khách hàng thêm lần nữa. Số dư khách hàng không đổi so với T5.

**T7 – nhận thông tin hoàn:** khi mới nhận thông tin hoặc yêu cầu hoàn nhưng chưa ghi Có khách hàng, số dư vẫn là 30,5 triệu; khoản giữ cũ 2 triệu; khả dụng 28,5 triệu.

**T8 – ghi Có hoàn tiền:** khoản hoàn 1,5 triệu đã đủ điều kiện và được ghi Có. Số dư sổ cái tăng lên 32 triệu; khoản giữ cũ vẫn 2 triệu; khả dụng là 30 triệu.

**T9 – gửi lại thông báo hoàn:** cùng mã R-501-01/EVT-R501-CREDITED. Chỉ gửi thông báo lại; không tạo khoản hoàn mới và không ghi Có thêm 1,5 triệu.

## 4. Bút toán minh họa theo góc nhìn ngân hàng phát hành

Tên tài khoản dưới đây là tên mô tả để minh họa. Hệ thống tài khoản thực tế phụ thuộc mô hình hạch toán của ngân hàng, cách quyết toán với tổ chức thẻ và quy định áp dụng.

### 4.1. Authorization: tạo khoản giữ

Khi P-501 được cấp phép 6 triệu và P-502 được cấp phép 4 triệu, ngân hàng cập nhật khoản giữ trên tài khoản hoặc sổ theo dõi hạn mức. Trong mô hình minh họa, chưa ghi Nợ số dư sổ cái của khách hàng ở thời điểm cấp phép.

| Giao dịch | Số dư sổ cái | Khoản giữ mới | Ghi chú |
|---|---:|---:|---|
| P-501 | Không đổi | 6.000.000 | Một khoản giữ cho yêu cầu gốc. |
| P-501 retry | Không đổi | 0 | Không giữ thêm. |
| P-502 | Không đổi | 4.000.000 | Khoản giữ riêng cho giao dịch độc lập. |

Một số ngân hàng có thể theo dõi cấp phép bằng tài khoản ngoại bảng/tài khoản cam kết hoặc sổ phụ chuyên biệt. Dù cách biểu diễn kế toán khác nhau, quy tắc số dư khách hàng trong ví dụ vẫn là: khả dụng giảm khi khoản giữ có hiệu lực, còn số dư sổ cái chưa giảm cho đến khi ghi sổ giao dịch.

### 4.2. Clearing P-501

Khi clearing 5.500.000 VND được chấp nhận:

| Nợ | Có | Số tiền |
|---|---|---:|
| Nghĩa vụ tiền gửi phải trả khách hàng A-900 | Phải trả quyết toán giao dịch thẻ | 5.500.000 |

Số dư tiền gửi khách hàng giảm 5,5 triệu. Khoản giữ P-501 6 triệu được tất toán/thay thế; phần 0,5 triệu còn lại được giải phóng. Không ghi Có khách hàng 0,5 triệu vì phần này chưa từng bị ghi Nợ sổ cái.

### 4.3. Clearing P-502

Khi clearing P-502 4.000.000 VND được chấp nhận:

| Nợ | Có | Số tiền |
|---|---|---:|
| Nghĩa vụ tiền gửi phải trả khách hàng A-900 | Phải trả quyết toán giao dịch thẻ | 4.000.000 |

Sau hai giao dịch, tổng ghi Nợ tài khoản khách hàng là 9.500.000 VND. Hai giao dịch có hai bộ tham chiếu riêng; retry P-501 không tạo dòng ghi Nợ thứ ba.

### 4.4. Quyết toán SET-900 với tổ chức thẻ

Khi ngân hàng thanh toán 9.500.000 VND cho tổ chức thẻ qua tài khoản quyết toán/Nostro, bút toán minh họa:

| Nợ | Có | Số tiền |
|---|---|---:|
| Phải trả quyết toán giao dịch thẻ | Tiền gửi tại ngân hàng đại lý/tài khoản thanh toán | 9.500.000 |

Đây là biến động giữa ngân hàng và hệ thống quyết toán. Tài khoản khách hàng không bị ghi Nợ thêm. Nếu quyết toán theo lô ròng có phí, điều chỉnh, chargeback hoặc nhiều giao dịch khác, ngân hàng phải phân rã theo sao kê và bảng kê settlement; không suy ra từng giao dịch chỉ từ tổng tiền ròng.

### 4.5. Hoàn tiền R-501-01

Trong tình huống, ngân hàng đã nhận được khoản hoàn 1.500.000 VND theo quy trình quyết toán và ghi Có tài khoản khách hàng. Bút toán minh họa:

| Nợ | Có | Số tiền |
|---|---|---:|
| Tiền gửi tại ngân hàng đại lý/tài khoản nhận quyết toán thẻ | Nghĩa vụ tiền gửi phải trả khách hàng A-900 | 1.500.000 |

Tài sản tiền của ngân hàng tăng 1,5 triệu và nghĩa vụ tiền gửi phải trả khách hàng tăng 1,5 triệu. Nếu ngân hàng ghi Có trước khi nhận tiền theo một chính sách ứng hoàn được phê duyệt, tài khoản Nợ có thể là khoản phải thu/clearing receivable thay vì Nostro; phải nêu rõ căn cứ và theo dõi đến khi thu hồi.

Thông báo R-501-01 bị gửi lại không có bút toán. Mã hoàn và posting reference gốc được tra cứu để trả lại trạng thái đã ghi Có.

## 5. Theo dõi hạn mức và số dư khả dụng

### 5.1. Hạn mức giao dịch và số dư khả dụng là hai điều kiện khác nhau

Một giao dịch có thể còn nằm trong hạn mức POS/ngày nhưng vẫn bị từ chối vì số dư khả dụng không đủ. Ngược lại, tài khoản có đủ số dư nhưng giao dịch vượt hạn mức mỗi lần hoặc hạn mức kênh vẫn phải bị từ chối.

Trong bài tập, sau T0:

- Số dư khả dụng là 38 triệu đồng.
- Hạn mức POS còn lại là 20 triệu đồng.
- Hạn mức tổng ngày còn lại là 30 triệu đồng.

P-501 6 triệu và P-502 4 triệu cùng được cấp phép vì tổng 10 triệu nằm trong các giới hạn giả định và số dư khả dụng đủ. Retry P-501 không tiêu thụ thêm 6 triệu.

### 5.2. Cộng dồn giao dịch độc lập

Nếu P-502 là giao dịch độc lập, ngân hàng phải cộng thêm 4 triệu vào mức sử dụng và khoản giữ. Nếu tài khoản chỉ có 8 triệu khả dụng tại T0, ngân hàng không được cấp phép cả P-501 6 triệu và P-502 4 triệu dựa trên cùng 8 triệu. Sau khi dành 6 triệu cho P-501, khả dụng còn 2 triệu; P-502 phải bị từ chối hoặc xử lý theo sản phẩm có hạn mức khác được phê duyệt.

### 5.3. Cửa sổ hạn mức và giao dịch đang chờ

Thỏa thuận sản phẩm phải nêu hạn mức tính theo ngày lịch, 24 giờ trượt hay chu kỳ khác. Giao dịch đang được cấp phép và chưa clearing thường cần được tính vào mức sử dụng để ngăn sử dụng trùng hạn mức. Khi clearing, khoản cấp phép được thay bằng số tiền ghi sổ; không cộng cả hai.

Nếu authorization hết hạn nhưng clearing đến muộn, ngân hàng cần áp dụng quy tắc tổ chức thẻ và chính sách xử lý clearing muộn. Không tự động coi hết hạn khoản giữ là giao dịch đã bị hủy.

## 6. Hoàn tiền: phân biệt yêu cầu, quyết toán và ghi Có

### 6.1. Các trạng thái hoàn tiền

| Trạng thái | Ý nghĩa | Tác động đến số dư khách hàng |
|---|---|---|
| Merchant tạo yêu cầu hoàn | Cửa hàng khởi tạo hoàn tiền | Chưa thay đổi. |
| Ngân hàng nhận thông tin hoàn | Có thông điệp/tham chiếu hoàn | Chưa thay đổi nếu chưa ghi Có. |
| Hoàn đang xử lý | Chờ quyết toán hoặc kiểm tra | Chưa thay đổi, trừ khi ngân hàng có chính sách ứng hoàn rõ ràng. |
| Hoàn đã quyết toán/đủ điều kiện | Có bằng chứng tiền hoàn và điều kiện xử lý đạt | Có thể ghi Có. |
| Đã ghi Có khách hàng | Bút toán hoàn hoàn tất | Số dư sổ cái tăng theo số tiền ghi Có. |
| Thông báo hoàn đã gửi | Kênh thông báo đã phát tin | Không làm thay đổi số dư. |

### 6.2. Hoàn một phần

P-501 được quyết toán 5.500.000 VND. Khoản hoàn R-501-01 là 1.500.000 VND, không vượt số tiền giao dịch gốc đã quyết toán. Sau hoàn, giá trị mua hàng ròng còn lại của P-501 là 4.000.000 VND.

\[
NetPurchase_{P-501} = 5.500.000 - 1.500.000 = 4.000.000\ VND
\]

Không được hoàn vượt số tiền còn đủ điều kiện hoàn của giao dịch gốc, trừ trường hợp có khoản bồi hoàn/điều chỉnh khác với căn cứ riêng. Nếu có nhiều đợt hoàn, mỗi đợt phải có mã hoàn và số tiền riêng; tổng các khoản hoàn phải được kiểm soát theo giao dịch gốc.

### 6.3. Thông báo hoàn lặp và khoản hoàn lặp

Trong bài tập, hai bản tin R-501-01 đều tham chiếu cùng một khoản hoàn 1,5 triệu. Bản tin thứ hai là retry/thông báo lặp, không phải một khoản hoàn mới. Ngân hàng phải tra cứu `refund_id`, mã sự kiện và posting reference; nếu đã ghi Có thì chỉ trả trạng thái đã xử lý.

Nếu cửa hàng thực hiện thêm một khoản hoàn độc lập, khoản đó phải có mã hoàn riêng, số tiền riêng, tham chiếu giao dịch gốc và bằng chứng quyết toán riêng. Hai khoản hoàn có thể hợp lệ nếu tổng số tiền không vượt giới hạn hoàn và mỗi khoản có căn cứ.

## 7. Các ngoại lệ cần xử lý

| Tình huống | Cách kiểm tra | Kết quả nghiệp vụ |
|---|---|---|
| Authorization timeout, POS gửi lại cùng tham chiếu | Tra cứu RRN/STAN/mã giao dịch và trạng thái cấp phép gốc | Trả trạng thái gốc; không tạo khoản giữ thứ hai. |
| Hai giao dịch cùng merchant, cùng số tiền nhưng tham chiếu riêng | Kiểm tra ý định khách hàng, xác thực và từng tham chiếu | Xử lý riêng nếu là hai giao dịch độc lập hợp lệ. |
| Authorization 6 triệu, clearing 5,5 triệu | So sánh số tiền cuối cùng và khoản giữ gốc | Ghi Nợ 5,5 triệu; giải phóng 0,5 triệu còn giữ. |
| Authorization 6 triệu, clearing 6,5 triệu | Kiểm tra quy tắc chênh lệch, loại merchant và cấp phép bổ sung | Xử lý phần vượt theo quy tắc tổ chức thẻ; không tự động ghi Nợ toàn bộ. |
| Authorization có nhưng clearing không đến | Kiểm tra reversal, expiry và thời hạn giữ | Giải phóng khoản giữ theo quy tắc; theo dõi clearing muộn nếu có. |
| Clearing đến nhưng không tìm thấy authorization | Tra cứu dữ liệu đối tác, quy tắc giao dịch offline/stand-in | Xử lý theo quy tắc ngoại tuyến và trách nhiệm; không giả định là retry. |
| Reversal được gửi lại | Đối chiếu tham chiếu authorization gốc | Giải phóng khoản giữ đúng một lần. |
| Hoàn tiền được gửi lại cùng refund reference | Tra cứu mã hoàn và posting | Một lần ghi Có; các lần gửi lại chỉ cập nhật nhật ký. |
| Hai khoản hoàn riêng cho cùng giao dịch gốc | Kiểm tra từng mã hoàn, tiền thực nhận và tổng còn được hoàn | Ghi Có mỗi khoản hợp lệ một lần; không vượt tổng được hoàn. |
| Hoàn được thông báo nhưng chưa quyết toán | Đối chiếu trạng thái scheme/clearing | Thông báo “đang xử lý”; chưa cộng số dư nếu chưa đủ căn cứ. |
| Clearing đã ghi Nợ nhưng settlement batch chưa khớp | Đối chiếu khoản phải trả, settlement file và sao kê | Giữ khoản chờ đối soát; không ghi Nợ khách hàng lần hai. |
| Số tiền refund khác số tiền được thông báo | Đối chiếu refund reference và bút toán | Đính chính thông báo hoặc điều chỉnh theo chứng từ; không tạo bút toán để khớp tin nhắn. |
| Tài khoản bị phong tỏa khi refund đến | Kiểm tra phạm vi phong tỏa và quyền ghi Có | Xử lý theo quy định tài khoản; không tự chuyển sang tài khoản khác. |

## 8. Đối soát cuối ngày

### 8.1. Đối soát authorization với clearing

Đối chiếu từng giao dịch theo mã tham chiếu:

- Authorization được chấp nhận nhưng chưa có clearing.
- Authorization bị từ chối nhưng vẫn xuất hiện clearing.
- Authorization và clearing khớp số tiền.
- Clearing thấp hơn authorization và phần giữ đã được giải phóng.
- Clearing cao hơn authorization cần kiểm tra quy tắc chênh lệch.
- Reversal đã nhận nhưng khoản giữ vẫn còn.
- Một authorization bị ghi nhận hai lần do retry.

### 8.2. Đối soát clearing với settlement

Tổng các giao dịch clearing trong lô phải giải thích được khoản phải trả/nhận và số tiền quyết toán. Nếu có phí, chargeback, adjustment hoặc giao dịch khác, cần phân rã theo bảng kê. Không lấy tổng tiền settlement ròng để ghi Nợ một lần nữa vào tài khoản khách hàng.

### 8.3. Đối soát refund

Đối chiếu:

- Refund reference và giao dịch mua hàng gốc.
- Số tiền refund được chấp nhận, số tiền quyết toán và số tiền ghi Có.
- Mã bút toán và ngày giá trị.
- Số tiền còn đủ điều kiện hoàn của giao dịch gốc.
- Các lần gửi lại thông điệp/thông báo.

Một refund reference có hai posting ghi Có là dấu hiệu cần điều tra. Hai refund reference riêng không tự động là hợp lệ; cần kiểm tra tổng tiền, giao dịch gốc và bằng chứng quyết toán.

### 8.4. Bảng đối chiếu tổng hợp ca D-900

| Khoản | Số tiền | Kết quả |
|---|---:|---|
| P-501 clearing | 5.500.000 | Một lần ghi Nợ khách hàng. |
| P-501 retry | 0 phát sinh thêm | Không ghi Nợ/giữ lần hai. |
| P-502 clearing | 4.000.000 | Một lần ghi Nợ độc lập. |
| Tổng ghi Nợ khách hàng | **9.500.000** | Bằng tổng hai giao dịch clearing. |
| SET-900 | 9.500.000 | Tất toán với tổ chức thẻ; không ghi Nợ khách hàng thêm. |
| R-501-01 refund | 1.500.000 | Một lần ghi Có khách hàng. |
| Thông báo refund gửi lại | 0 phát sinh thêm | Không ghi Có lần hai. |
| Số dư sổ cái cuối sau refund | **32.000.000** | 40.000.000 - 9.500.000 + 1.500.000. |
| Số dư khả dụng cuối | **30.000.000** | 32.000.000 - khoản giữ cũ 2.000.000. |

## 9. Tải cao, độ trễ và tính đúng số dư

Khi nhiều giao dịch thẻ được gửi đồng thời, ngân hàng phải cập nhật nhất quán khoản giữ, mức sử dụng hạn mức, clearing, reversal và refund. Việc tăng số lần thử lại do timeout không được làm tăng số lần giữ hoặc ghi sổ. Hai giao dịch độc lập phải cạnh tranh cùng số dư khả dụng theo thứ tự chấp nhận hợp lệ.

### 9.1. Độ trễ cần đo

- P95/P99 từ lúc nhận authorization đến khi trả phản hồi.
- P95/P99 từ lúc cấp phép đến khi nhận clearing.
- Thời gian giải phóng khoản giữ sau reversal/void hoặc khi hết hiệu lực.
- P95/P99 từ lúc nhận refund đến lúc đủ điều kiện ghi Có.
- Thời gian từ lúc ghi Có refund đến lúc gửi thông báo.
- Tỷ lệ timeout, retry, giao dịch chờ, clearing muộn và refund chưa rõ kết quả.

Phải tách độ trễ xử lý nội bộ của ngân hàng khỏi thời gian phụ thuộc merchant, tổ chức thẻ hoặc ngân hàng thanh toán. Không dùng thời gian gửi thông báo làm đại diện cho thời gian quyết toán.

### 9.2. Tính đúng số dư và hạn mức

Trong xử lý đồng thời, cần bảo đảm:

- Một authorization gốc chỉ tạo một khoản giữ còn hiệu lực.
- Hai authorization độc lập cùng tài khoản được cộng dồn trước khi quyết định.
- Clearing thay thế khoản giữ tương ứng; không cộng cả authorization và clearing thành hai lần sử dụng.
- Phần chênh giữa authorization và clearing được giải phóng hoặc xử lý theo quy tắc, không ghi Có giả tạo.
- Settlement với tổ chức thẻ không làm tài khoản khách hàng bị ghi Nợ thêm.
- Một refund reference chỉ ghi Có một lần cho số tiền của mã đó.
- Refund nhiều đợt được kiểm soát tổng tiền so với số tiền gốc còn đủ điều kiện hoàn.
- Khoản giữ cũ, phong tỏa và các giao dịch khác không bị giải phóng nhầm.

### 9.3. Giao dịch chưa rõ kết quả

Nếu authorization đã được chấp nhận nhưng phản hồi bị mất, tra cứu tham chiếu gốc và trạng thái khoản giữ. Không gửi yêu cầu mới với mã mới chỉ để nhận phản hồi nhanh.

Nếu clearing đã ghi Nợ khách hàng nhưng settlement chưa khớp, theo dõi khoản phải trả và đối chiếu lô; không ghi Nợ lại khách hàng. Nếu refund đã được thông báo nhưng chưa có bằng chứng quyết toán/ghi Có, giữ trạng thái đang xử lý và không cộng số dư. Nếu đã ghi Có nhưng thông báo thất bại, gửi lại thông báo theo sự kiện gốc, không ghi Có lần hai.

## 10. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau dùng để kiểm tra ca thực hành và xử lý tương tự. Tài khoản kế toán, thời hạn giữ, quy tắc clearing và refund phải theo cấu hình sản phẩm và quy tắc tổ chức thẻ thực tế.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| CT-01 | Tài khoản có số dư sổ cái 40 triệu và khoản giữ cũ 2 triệu | Số dư khả dụng ban đầu 38 triệu. |
| CT-02 | P-501 được cấp phép 6 triệu | Sổ cái không đổi; khoản giữ tăng 6 triệu; khả dụng còn 32 triệu. |
| CT-03 | P-501 được gửi lại cùng RRN 710501 | Không tạo khoản giữ thứ hai; khả dụng vẫn 32 triệu. |
| CT-04 | P-502 là giao dịch độc lập 4 triệu, RRN 710502 | Tạo khoản giữ riêng; tổng khoản giữ 12 triệu; khả dụng 28 triệu. |
| CT-05 | P-501 clearing 5,5 triệu thay vì 6 triệu | Ghi Nợ 5,5 triệu; giải phóng phần giữ 0,5 triệu. |
| CT-06 | Sau clearing P-501 còn P-502 giữ 4 triệu và giữ cũ 2 triệu | Sổ cái 34,5 triệu; khoản giữ 6 triệu; khả dụng 28,5 triệu. |
| CT-07 | P-502 clearing 4 triệu | Ghi Nợ 4 triệu; giải phóng giữ P-502; sổ cái 30,5 triệu; khả dụng 28,5 triệu. |
| CT-08 | SET-900 quyết toán 9,5 triệu với tổ chức thẻ | Tất toán khoản phải trả settlement; không ghi Nợ khách hàng thêm. |
| CT-09 | Refund R-501-01 1,5 triệu đã quyết toán và đủ điều kiện | Ghi Có khách hàng 1,5 triệu; sổ cái 32 triệu; khả dụng 30 triệu. |
| CT-10 | Thông báo R-501-01 được gửi lại cùng mã | Không ghi Có thêm; số dư giữ nguyên. |
| CT-11 | Authorization 6 triệu nhưng clearing 5,5 triệu | Không ghi Có 0,5 triệu; chỉ giải phóng phần giữ chưa sử dụng. |
| CT-12 | Hai giao dịch cùng merchant, cùng số tiền, có hai tham chiếu và hai ý định mua riêng | Xử lý riêng nếu đủ số dư/hạn mức; mỗi giao dịch có một khoản giữ/bút toán. |
| CT-13 | Hai yêu cầu là retry cùng tham chiếu cấp phép | Trả trạng thái gốc; không tiêu thụ hạn mức hoặc giữ tiền lần hai. |
| CT-14 | Tài khoản không đủ khả dụng cho P-501 và P-502 cộng dồn | Không cấp phép cả hai dựa trên cùng số dư; từ chối giao dịch vượt khả dụng theo thứ tự xử lý. |
| CT-15 | Clearing đến sau khi authorization hết hiệu lực | Xử lý theo quy tắc clearing muộn; không tự coi là giao dịch đã hủy. |
| CT-16 | Reversal của P-501 được gửi lại | Giải phóng khoản giữ gốc tối đa một lần; không ảnh hưởng khoản giữ khác. |
| CT-17 | Clearing cao hơn authorization | Kiểm tra quy tắc chênh lệch/cấp phép bổ sung; không tự động ghi Nợ phần vượt. |
| CT-18 | Refund đến nhưng chưa có bằng chứng quyết toán/ghi Có | Trạng thái chờ; số dư khách hàng chưa tăng nếu không có chính sách ứng hoàn được phê duyệt. |
| CT-19 | Refund một phần 1,5 triệu trên giao dịch gốc 5,5 triệu | Giá trị mua hàng ròng là 4 triệu; số hoàn không vượt giao dịch gốc còn đủ điều kiện. |
| CT-20 | Cùng refund reference có hai yêu cầu ghi Có | Phát hiện trùng; chỉ một lần ghi Có; lần còn lại không tạo bút toán. |
| CT-21 | Hai refund reference riêng cho cùng giao dịch gốc | Kiểm tra từng khoản và tổng hoàn; ghi riêng khi cả hai có căn cứ. |
| CT-22 | Một refund thông báo thành công nhưng posting chưa tồn tại | Phát hiện sai trạng thái; không coi khách hàng đã nhận tiền. |
| CT-23 | Posting refund đã tồn tại nhưng thông báo thất bại | Gửi lại thông báo theo sự kiện gốc; không ghi Có lần nữa. |
| CT-24 | Khoản giữ cũ 2 triệu không liên quan vẫn tồn tại sau giao dịch | Không giải phóng; tiếp tục trừ khỏi số dư khả dụng. |
| CT-25 | Tải cao làm authorization cùng thẻ đến đồng thời | Không cho nhiều giao dịch cùng sử dụng một phần số dư/hạn mức; đo P95/P99. |
| CT-26 | Đối soát thấy một RRN tạo hai khoản giữ | Đưa vào sai lệch, xác định khoản trùng và giải phóng đúng khoản theo căn cứ. |
| CT-27 | Clearing và settlement lệch nhau | Đối chiếu bảng kê và khoản phải trả; không ghi Nợ khách hàng thêm để ép khớp. |
| CT-28 | Cuối ngày còn authorization chưa clearing hoặc refund chưa rõ | Có mã tham chiếu, số tiền, tuổi tồn đọng, trạng thái, người phụ trách và hạn xử lý. |

## 11. Đối chiếu mở rộng: nếu đây là thẻ tín dụng

Nguyên tắc theo dõi trạng thái tương tự nhưng đối tượng số dư khác:

| Mốc | Thẻ ghi nợ trong bài tập | Thẻ tín dụng |
|---|---|---|
| Authorization | Giảm số dư khả dụng tài khoản bằng khoản giữ | Giảm hạn mức tín dụng còn khả dụng bằng khoản giữ/cấp phép. |
| Clearing | Ghi Nợ nghĩa vụ tiền gửi khách hàng | Ghi tăng dư nợ đã hạch toán của chủ thẻ theo quy tắc sản phẩm. |
| Settlement | Tất toán phải trả với tổ chức thẻ | Tất toán phải trả với tổ chức thẻ; không làm tăng dư nợ chủ thẻ lần hai. |
| Refund | Ghi Có tài khoản tiền gửi khi đủ điều kiện | Giảm dư nợ thẻ hoặc tạo số dư có theo quy tắc sản phẩm. |
| Refund thông báo lại | Không ghi Có lần hai | Không giảm dư nợ/tăng số dư có lần hai. |

Ví dụ, thẻ tín dụng có hạn mức 50 triệu đồng, dư nợ đã ghi sổ 15 triệu và khoản cấp phép đang giữ 5 triệu. Hạn mức còn khả dụng theo giả định là 30 triệu. Khi giao dịch 5 triệu clearing, khoản giữ được thay bằng dư nợ đã ghi sổ; hạn mức còn khả dụng không bị giảm thêm một lần nữa. Nếu sau đó hoàn 2 triệu và khoản hoàn được ghi nhận, dư nợ giảm 2 triệu hoặc số dư có tăng theo trạng thái tài khoản; thông báo hoàn bị gửi lại không làm thay đổi hạn mức lần hai.

## 12. Checklist vận hành

Khi lần theo một giao dịch thẻ, người xử lý cần xác nhận:

- [ ] Đã xác định đúng thẻ, tài khoản liên kết và loại thẻ ghi nợ/thẻ tín dụng.
- [ ] Đã lưu mã giao dịch nội bộ, tham chiếu cấp phép, clearing, settlement, reversal và refund.
- [ ] Đã phân biệt retry cùng yêu cầu với giao dịch độc lập.
- [ ] Đã tính số dư khả dụng/hạn mức còn lại sau các khoản giữ hiện hữu.
- [ ] Đã tính giao dịch độc lập cộng dồn vào hạn mức và số dư trước khi chấp nhận.
- [ ] Đã phân biệt cấp phép với ghi sổ; không ghi Nợ khách hàng ở mốc chỉ tạo khoản giữ nếu quy trình chưa yêu cầu.
- [ ] Đã thay khoản giữ bằng số tiền clearing, không cộng cả hai.
- [ ] Đã giải phóng phần giữ chênh lệch theo đúng tham chiếu gốc.
- [ ] Đã phân biệt clearing với settlement; không ghi Nợ khách hàng hai lần.
- [ ] Đã kiểm tra refund có tham chiếu giao dịch gốc, số tiền còn được hoàn và bằng chứng quyết toán.
- [ ] Đã ghi Có refund đúng một lần; thông báo gửi lại không tạo bút toán.
- [ ] Đã giữ nguyên khoản phong tỏa/giữ khác không liên quan.
- [ ] Đã đối soát số dư sổ cái, khoản giữ, số dư khả dụng, clearing và settlement.
- [ ] Giao dịch chưa rõ kết quả có người phụ trách, trạng thái và thời hạn xử lý.

Kết quả của ca D-900 là: P-501 bị gửi lại nhưng chỉ tạo một khoản giữ và một lần ghi Nợ; P-502 là giao dịch độc lập nên tạo khoản giữ và ghi Nợ riêng; clearing P-501 thấp hơn cấp phép làm giải phóng 500.000 VND giữ dư; settlement không ghi Nợ khách hàng lần hai; refund R-501-01 chỉ ghi Có 1.500.000 VND một lần dù thông báo được gửi lại. Mọi kết luận phải dựa trên tham chiếu, trạng thái và bút toán, không dựa riêng vào số lần nhận thông điệp hoặc thông báo.
