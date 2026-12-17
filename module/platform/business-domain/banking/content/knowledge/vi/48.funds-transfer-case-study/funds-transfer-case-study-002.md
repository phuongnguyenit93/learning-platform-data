# Theo dõi một lệnh từ giữ tiền đến ghi nợ và quyết toán

Một lệnh chuyển tiền không kết thúc ngay khi khách hàng nhấn nút xác nhận. Ngân hàng phải tiếp nhận và kiểm tra chỉ thị, xác thực quyền giao dịch, kiểm tra số dư khả dụng và hạn mức, giữ đủ tiền, ghi Nợ tài khoản, gửi lệnh qua kênh thanh toán, nhận kết quả clearing/settlement và xác định tiền đã được ghi Có cho người thụ hưởng hay chưa.

Các mốc **giữ tiền**, **ghi Nợ**, **gửi lệnh**, **được chấp nhận**, **quyết toán** và **ghi Có người thụ hưởng** có ý nghĩa khác nhau. Nếu gộp các mốc này thành một trạng thái “thành công”, ngân hàng có thể ghi Nợ hai lần khi retry, giải phóng tiền quá sớm, thông báo sai cho khách hàng hoặc bỏ sót giao dịch đang đi qua hệ thống thanh toán.

Bài này theo dõi một lệnh chuyển tiền liên ngân hàng từ lúc tạo đến khi quyết toán. Trọng tâm là hồ sơ lệnh, quyền phê duyệt, số dư và hạn mức, khoản giữ chỗ, bút toán ghi Nợ, clearing/settlement, xử lý từ chối/hoàn trả, retry, hai lệnh độc lập cùng trừ một tài khoản, timeout, tải cao và đối soát cuối ngày. Các quy tắc về thời điểm thanh toán cuối cùng, khả năng hủy và ngày giá trị phụ thuộc kênh thanh toán, thỏa thuận tài khoản và quy định áp dụng.

## 1. Các mốc nghiệp vụ trong vòng đời lệnh chuyển tiền

| Mốc | Ý nghĩa | Tác động chính |
|---|---|---|
| Tạo lệnh | Khách hàng nhập tài khoản nguồn, người nhận, số tiền và nội dung. | Chưa làm thay đổi số dư. |
| Tiếp nhận | Ngân hàng nhận được chỉ thị và cấp mã tham chiếu. | Có hồ sơ lệnh để tra cứu; chưa mặc định đã giữ tiền. |
| Kiểm tra/xác thực | Kiểm tra tài khoản, người lập, quyền duyệt, hạn mức, số dư, người thụ hưởng và quy tắc kiểm soát. | Có thể chấp nhận, từ chối hoặc yêu cầu bổ sung xác minh. |
| Phê duyệt | Người có thẩm quyền chấp thuận lệnh theo hạn mức và cơ chế maker-checker. | Cho phép chuyển sang bước giữ tiền/thực hiện. |
| Giữ tiền (hold/reservation) | Dành trước số tiền cần thanh toán và phí nếu khách hàng chịu phí. | Giảm số dư khả dụng; thông thường chưa làm giảm số dư sổ cái. |
| Ghi Nợ (debit posting) | Hạch toán tiền ra khỏi tài khoản khách hàng. | Giảm số dư sổ cái và giải phóng khoản hold tương ứng. |
| Gửi clearing | Chuyển chỉ thị sang hệ thống thanh toán/ngân hàng trung gian. | Tạo trạng thái đang xử lý/đang chuyển; không đồng nghĩa đã quyết toán. |
| Quyết toán (settlement) | Các ngân hàng hoàn tất nghĩa vụ thanh toán qua tài khoản quyết toán. | Hoàn tất chuyển giá trị giữa các ngân hàng theo cơ chế của hệ thống thanh toán. |
| Ghi Có người thụ hưởng | Ngân hàng nhận ghi Có tài khoản người nhận theo quy tắc kênh. | Người nhận có thể sử dụng tiền theo trạng thái tài khoản. |
| Đối soát/đóng lệnh | So khớp lệnh, bút toán, thông điệp clearing, sao kê quyết toán và kết quả ghi Có. | Đóng lệnh khi các trạng thái liên quan đã được xác nhận. |

Không phải mọi kênh đều trả về các trạng thái theo cùng thứ tự hoặc cùng thời điểm. Một hệ thống có thể xác nhận người nhận đã được ghi Có sau khi nhận thông báo quyết toán; hệ thống khác có thể có cơ chế ghi Có trước theo quy tắc riêng. Hồ sơ nghiệp vụ phải chỉ rõ trạng thái nào là cuối cùng đối với từng kênh.

## 2. Hồ sơ của một lệnh chuyển tiền

Mỗi lệnh cần có đủ dữ liệu để xác định ai yêu cầu, tiền đi từ đâu, đến ai, theo căn cứ nào và được xử lý đến đâu:

| Nhóm thông tin | Trường dữ liệu cần có |
|---|---|
| Định danh lệnh | Mã lệnh nội bộ, mã yêu cầu từ kênh, mã tham chiếu duy nhất/idempotency key. |
| Chủ tài khoản nguồn | CIF, tên chủ tài khoản, số tài khoản, pháp nhân và trạng thái tài khoản. |
| Người lập/người duyệt | User ID, vai trò, thời điểm, phương thức xác thực và dấu vết phê duyệt. |
| Người thụ hưởng | Tên, số tài khoản, ngân hàng nhận, chi nhánh/mã định tuyến nếu cần. |
| Số tiền | Số tiền chuyển, đồng tiền, phí, bên chịu phí và tổng tiền cần giữ. |
| Nội dung/căn cứ | Mục đích, hóa đơn/hợp đồng hoặc mã thanh toán nếu sản phẩm yêu cầu. |
| Thời gian | Thời điểm tạo, tiếp nhận, phê duyệt, giữ tiền, ghi Nợ, ngày giá trị và cut-off. |
| Trạng thái | Trạng thái nghiệp vụ hiện tại, trạng thái clearing/settlement và lý do từ chối nếu có. |
| Liên kết giao dịch | Mã hold, bút toán Nợ, mã clearing, mã quyết toán, mã hoàn trả/đảo. |
| Hạn mức | Hạn mức giao dịch, hạn mức ngày, hạn mức kênh và phần đã sử dụng/giữ chỗ. |

Không dùng số tài khoản nguồn, số tiền và thời điểm gần nhau làm định danh duy nhất. Một khách hàng có thể chủ động gửi hai lệnh hợp lệ cùng số tiền đến cùng người nhận. Mã lệnh phải cho phép phân biệt hai chỉ thị độc lập với một chỉ thị bị gửi lại.

## 3. Kiểm tra trước khi giữ tiền

Trước khi tạo hold, ngân hàng kiểm tra:

- Tài khoản nguồn đang hoạt động và được phép chuyển tiền.
- Người lập lệnh có quyền tạo lệnh trên tài khoản/pháp nhân.
- Lệnh đã được phê duyệt theo cơ chế maker-checker nếu vượt ngưỡng.
- Người thụ hưởng và ngân hàng nhận có thông tin định tuyến hợp lệ.
- Số dư khả dụng đủ cho số tiền chuyển và phí do người gửi chịu.
- Hạn mức mỗi giao dịch, hạn mức ngày và hạn mức theo kênh còn đủ.
- Tài khoản không bị phong tỏa hoặc hạn chế loại giao dịch này.
- Lệnh không trùng với chỉ thị gốc đã tiếp nhận và đang xử lý.
- Các kiểm soát gian lận, AML/sanctions và quy tắc sản phẩm đã trả kết quả cho phép tiếp tục.

Nếu một điều kiện không đạt, lệnh phải bị từ chối hoặc chuyển trạng thái chờ xác minh theo quy tắc. Không tạo hold rồi mới kiểm tra quyền phê duyệt nếu quy trình yêu cầu phê duyệt trước khi giữ tiền.

## 4. Số dư sổ cái, số dư khả dụng và khoản giữ tiền

Số dư sổ cái phản ánh các bút toán đã hạch toán. Số dư khả dụng phản ánh phần tiền có thể sử dụng sau khi trừ các khoản phong tỏa, giữ chỗ và hạn chế hợp lệ.

\[
\text{Số dư khả dụng}
= \text{Số dư sổ cái}
- \text{Các khoản phong tỏa/giữ chỗ chưa hạch toán}
- \text{Các khoản hạn chế khác chưa được phản ánh}
\]

Các thành phần bị trừ phải không trùng nhau. Nếu core banking đã trả số dư khả dụng sau khi trừ một hold, không được trừ hold đó lần nữa trong phép tính của kênh chuyển tiền.

Hold là việc dành trước tiền cho một giao dịch. Trong mô hình thông thường:

- Số dư sổ cái chưa đổi khi hold được tạo.
- Số dư khả dụng giảm đúng số tiền được giữ.
- Hold gắn với một mã lệnh và có trạng thái riêng.
- Hold chỉ được giải phóng khi lệnh bị hủy/từ chối hợp lệ hoặc được chuyển thành bút toán Nợ.
- Không giải phóng hold chỉ vì kênh gọi bị timeout; phải xác định lệnh đã ghi Nợ hay chưa.

## 5. Tình huống xuyên suốt: lệnh TX-001

Công ty An Phát sử dụng tài khoản thanh toán VND 0123-OPS tại Ngân hàng A để chuyển tiền cho nhà cung cấp tại Ngân hàng B.

Thông tin lệnh:

| Thuộc tính | Giá trị giả định |
|---|---|
| Mã lệnh | TX-001 |
| Tài khoản nguồn | 0123-OPS |
| Số dư sổ cái lúc 09:00 | 200.000.000 VND |
| Hold khác đang tồn tại | 30.000.000 VND |
| Số dư khả dụng lúc 09:00 | 170.000.000 VND |
| Người thụ hưởng | Công ty Nhà cung cấp B |
| Tài khoản nhận | 9988-B |
| Ngân hàng nhận | Ngân hàng B |
| Số tiền chuyển | 120.000.000 VND |
| Phí do người gửi chịu | 11.000 VND |
| Tổng tiền cần giữ/ghi Nợ | 120.011.000 VND |
| Phê duyệt | Người lập và người duyệt độc lập |
| Kênh | Chuyển khoản liên ngân hàng trong nước |

Giả định tài khoản không có hạn chế khác, phí được thu cùng lúc với tiền chuyển, và số tiền 120 triệu VND được chuyển nguyên vẹn cho người thụ hưởng. Các khoản hold khác 30 triệu VND tiếp tục tồn tại trong toàn bộ ví dụ.

### Kiểm tra khả năng thực hiện

Số dư khả dụng ban đầu là 170.000.000 VND. Tổng tiền cần giữ là:

\[
120.000.000 + 11.000 = 120.011.000\text{ VND}
\]

Phần khả dụng còn lại sau khi giữ tiền:

\[
170.000.000 - 120.011.000
= 49.989.000\text{ VND}
\]

Lệnh đủ số dư để giữ tiền. Nếu hạn mức chuyển ngày và quyền phê duyệt cũng còn đủ, ngân hàng có thể chấp nhận lệnh để chuyển sang bước reservation.

## 6. Tạo hold cho TX-001

Khi lệnh được phê duyệt và đủ điều kiện, ngân hàng tạo hold 120.011.000 VND gắn với mã TX-001.

| Chỉ tiêu | Trước hold | Sau hold |
|---|---:|---:|
| Số dư sổ cái | 200.000.000 | 200.000.000 |
| Hold cũ | 30.000.000 | 30.000.000 |
| Hold của TX-001 | 0 | 120.011.000 |
| Tổng hold | 30.000.000 | 150.011.000 |
| Số dư khả dụng | 170.000.000 | 49.989.000 |

Hold không làm số dư sổ cái giảm từ 200 triệu xuống 79.989 triệu. Nó chỉ làm giảm số tiền khách hàng có thể sử dụng trong thời gian lệnh chờ ghi Nợ.

Hồ sơ hold cần có mã hold, mã lệnh gốc, số tiền, đồng tiền, thời điểm tạo, thời hạn hiệu lực, trạng thái và lý do giải phóng/chuyển thành debit. Không dùng một hold chung không có liên kết đến lệnh vì khi có nhiều lệnh đồng thời sẽ khó xác định khoản nào cần giải phóng.

## 7. Thời hạn hold và xử lý lệnh chưa hoàn tất

Hold có thể tồn tại trong thời gian ngắn hoặc dài tùy kênh thanh toán. Quy tắc phải nêu:

- Hold bắt đầu khi lệnh được chấp nhận hay khi người duyệt xác nhận.
- Hold có hết hạn tự động không và thời gian hết hạn là bao lâu.
- Nếu lệnh đang ở clearing mà chưa có phản hồi, có được gia hạn hold không.
- Ai có quyền giải phóng hold thủ công.
- Điều kiện giải phóng khi ngân hàng nhận xác nhận từ chối.
- Điều kiện chuyển hold thành debit.
- Cách xử lý nếu lệnh hết hạn ở kênh nhưng đã được ghi Nợ ở core banking.

Không giải phóng hold chỉ vì quá thời gian chờ phản hồi. Nếu lệnh đã ghi Nợ nhưng phản hồi clearing bị chậm, việc giải phóng hold lần nữa có thể làm số dư khả dụng tăng sai hoặc tạo cơ hội chi tiêu trùng tiền. Trước khi giải phóng, phải đối chiếu trạng thái debit và clearing.

## 8. Ghi Nợ tài khoản khách hàng

Khi ngân hàng quyết định thực hiện lệnh, khoản hold 120.011.000 VND được chuyển thành bút toán ghi Nợ. Việc giải phóng hold tương ứng và ghi Nợ phải được xử lý như một chuyển đổi thống nhất về mặt nghiệp vụ để tránh khoảng thời gian tiền vừa được giải phóng vừa chưa bị ghi Nợ.

Sau khi ghi Nợ:

| Chỉ tiêu | Giá trị |
|---|---:|
| Số dư sổ cái trước ghi Nợ | 200.000.000 VND |
| Tiền chuyển | 120.000.000 VND |
| Phí | 11.000 VND |
| Tổng ghi Nợ | 120.011.000 VND |
| **Số dư sổ cái sau ghi Nợ** | **79.989.000 VND** |
| Hold cũ còn lại | 30.000.000 VND |
| Hold TX-001 | 0 VND sau khi chuyển thành debit |
| **Số dư khả dụng sau ghi Nợ** | **49.989.000 VND** |

Số dư khả dụng sau ghi Nợ bằng số dư khả dụng sau hold vì khoản giữ tiền đã trở thành khoản ghi Nợ thực tế. Nếu có giao dịch khác phát sinh giữa hai thời điểm, phải tính lại số dư khả dụng theo trạng thái mới.

## 9. Bút toán ghi Nợ và phí

Giả định phí 11.000 VND được thu cùng lúc và ghi nhận là phí dịch vụ theo chính sách kế toán của ngân hàng:

| Bút toán khái quát tại Ngân hàng A | Nợ | Có |
|---|---:|---:|
| Ghi Nợ tiền gửi khách hàng | Tiền gửi khách hàng: 120.011.000 | — |
| Ghi nhận khoản phải trả chuyển tiền | — | Phải trả chuyển tiền/clearing: 120.000.000 |
| Ghi nhận phí | — | Thu phí dịch vụ: 11.000 |
| **Tổng** | **120.011.000** | **120.011.000** |

Tài khoản đối ứng thực tế phụ thuộc hệ thống tài khoản và cách ngân hàng ghi nhận phí, thuế. Nếu phí có phần thuế hoặc khoản phải trả cho bên thứ ba, phải tách riêng theo quy định. Bảng trên chỉ thể hiện tác động kinh tế chính.

Hold thường được quản lý bằng sổ phụ giữ tiền hoặc cơ chế reservation, không nhất thiết tạo bút toán Nợ/Có vào sổ cái. Nếu hệ thống có tài khoản ngoại bảng hoặc tài khoản kiểm soát hold, phải bảo đảm không ghi giảm tiền gửi khách hàng hai lần.

## 10. Gửi lệnh qua clearing

Sau khi ghi Nợ, ngân hàng tạo thông điệp thanh toán và gửi sang hệ thống clearing hoặc ngân hàng trung gian. Hồ sơ gửi đi phải liên kết:

- Mã lệnh TX-001.
- Mã giao dịch debit trên core banking.
- Mã thông điệp thanh toán.
- Tài khoản nguồn và người thụ hưởng.
- Số tiền 120.000.000 VND và đồng tiền.
- Ngày giá trị, nội dung thanh toán và thông tin định tuyến.
- Trạng thái gửi, nhận, chấp nhận, từ chối hoặc đang chờ.

“Đã gửi” chỉ xác nhận thông điệp đã được chuyển khỏi hệ thống ngân hàng gửi. “Đã nhận” chỉ xác nhận hệ thống tiếp nhận đã nhận thông điệp. “Được chấp nhận” có thể chỉ là kết quả kiểm tra sơ bộ. Chỉ trạng thái quyết toán cuối cùng theo quy tắc của kênh mới xác nhận nghĩa vụ giữa các ngân hàng đã được hoàn tất.

## 11. Quyết toán giữa các ngân hàng

Trong chuyển tiền liên ngân hàng, Ngân hàng A và Ngân hàng B phải hoàn tất nghĩa vụ thanh toán qua hệ thống quyết toán được chỉ định. Cơ chế cụ thể có thể là quyết toán gộp từng giao dịch, quyết toán ròng theo phiên hoặc cơ chế khác.

Với ví dụ TX-001:

- Ngân hàng A đã ghi Nợ tiền gửi khách hàng 120.011.000 VND.
- Ngân hàng A có khoản phải trả chuyển tiền 120.000.000 VND.
- Khi quyết toán, khoản phải trả chuyển tiền được tất toán bằng dòng tiền qua tài khoản quyết toán/Nostro hoặc tài khoản liên quan.
- Ngân hàng B nhận giá trị thanh toán và xử lý ghi Có tài khoản 9988-B theo quy tắc kênh.
- Phí 11.000 VND đã được thu riêng từ khách hàng gửi; không trừ vào số tiền 120 triệu VND của người thụ hưởng theo giả định.

Bút toán khái quát tại Ngân hàng A khi quyết toán:

| Bút toán | Nợ | Có |
|---|---|---|
| Tất toán khoản phải trả chuyển tiền | Phải trả chuyển tiền/clearing: 120.000.000 | — |
| Giảm tiền tại tài khoản quyết toán/Nostro | — | Tiền tại ngân hàng trung ương/Nostro: 120.000.000 |

Tài khoản thực tế phụ thuộc mô hình quyết toán. Nếu hệ thống thanh toán ghi nhận một tài khoản clearing trung gian, cần đối chiếu cả bút toán clearing và tài khoản tiền quyết toán.

## 12. Ghi Có cho người thụ hưởng

Ngân hàng B nhận thông điệp và/hoặc giá trị quyết toán, kiểm tra tài khoản người thụ hưởng, sau đó ghi Có theo quy tắc của kênh:

| Bút toán khái quát tại Ngân hàng B | Nợ | Có |
|---|---|---|
| Nhận giá trị quyết toán | Tiền tại ngân hàng trung ương/Nostro/clearing: 120.000.000 | — |
| Ghi Có tài khoản người thụ hưởng | — | Tiền gửi khách hàng: 120.000.000 |

Người thụ hưởng nhận đủ 120.000.000 VND. Phí do người gửi chịu nên không giảm số tiền ghi Có của người nhận. Nếu loại phí là shared charges hoặc beneficiary-paid, số tiền ròng người nhận có thể khác; phải xác định theo chỉ thị và quy tắc thanh toán.

Trạng thái “settled” và “beneficiary credited” cần được theo dõi riêng nếu kênh cung cấp hai mốc này. Ngân hàng gửi không nên thông báo người nhận đã có tiền khả dụng chỉ dựa trên trạng thái gửi thông điệp nếu chưa có căn cứ theo quy tắc sản phẩm.

## 13. Dòng thời gian và trạng thái của TX-001

| Thời điểm | Sự kiện | Trạng thái lệnh | Số dư tài khoản nguồn |
|---|---|---|---|
| 09:00 | Nhận chỉ thị TX-001 | RECEIVED | Ledger 200.000.000; available 170.000.000 |
| 09:01 | Kiểm tra và xác thực đạt | VALIDATED | Không đổi |
| 09:02 | Người duyệt chấp thuận | AUTHORIZED | Không đổi |
| 09:03 | Giữ 120.011.000 VND | FUNDS_RESERVED | Ledger 200.000.000; available 49.989.000 |
| 09:04 | Ghi Nợ và chuyển hold thành debit | DEBIT_POSTED | Ledger 79.989.000; available 49.989.000 |
| 09:05 | Gửi thông điệp clearing | SENT_TO_CLEARING | Không đổi |
| 09:06 | Hệ thống thanh toán chấp nhận | ACCEPTED | Không đổi |
| Theo phiên | Quyết toán liên ngân hàng hoàn tất | SETTLED | Không đổi |
| Sau đó | Ngân hàng B ghi Có người thụ hưởng | BENEFICIARY_CREDITED | Không đổi |
| Cuối quy trình | Đối soát khớp | COMPLETED | Ledger 79.989.000; available 49.989.000 |

Thời gian trong bảng chỉ là ví dụ minh họa. Giao dịch thực tế có thể được quyết toán theo phiên hoặc theo thời điểm của hệ thống thanh toán.

## 14. Từ chối trước khi ghi Nợ

Nếu lệnh bị từ chối ở bước kiểm tra, phê duyệt hoặc kiểm tra định tuyến trước khi ghi Nợ:

- Không tạo bút toán Nợ tài khoản khách hàng.
- Nếu hold đã được tạo, giải phóng hold theo mã TX-001.
- Số dư sổ cái giữ nguyên.
- Số dư khả dụng tăng lại đúng số tiền hold được giải phóng, sau khi tính các hold khác.
- Ghi lý do từ chối, thời điểm, hệ thống/đơn vị trả kết quả và người có quyền xử lý.
- Thông báo cho khách hàng theo nội dung được phép.

Ví dụ nếu TX-001 bị từ chối khi đang giữ tiền:

| Chỉ tiêu | Trước giải phóng hold | Sau giải phóng hold |
|---|---:|---:|
| Số dư sổ cái | 200.000.000 | 200.000.000 |
| Hold cũ | 30.000.000 | 30.000.000 |
| Hold TX-001 | 120.011.000 | 0 |
| Số dư khả dụng | 49.989.000 | 170.000.000 |

Không ghi bút toán hoàn tiền nếu chưa từng ghi Nợ. Giải phóng hold chỉ khôi phục quyền sử dụng tiền, không tạo ra tiền mới.

## 15. Từ chối sau khi đã ghi Nợ nhưng trước quyết toán

Nếu ngân hàng đã ghi Nợ khách hàng nhưng hệ thống clearing trả từ chối cuối cùng trước quyết toán, ngân hàng phải:

1. Xác định lệnh bị từ chối là TX-001 và chưa có quyết toán cuối cùng.
2. Kiểm tra khoản phải trả clearing chưa được tất toán.
3. Ghi bút toán hoàn lại tiền cho khách hàng theo số tiền phải hoàn.
4. Xử lý phí theo biểu phí và điều khoản: hoàn phí nếu không thu, hoặc giữ phí nếu có căn cứ hợp lệ.
5. Cập nhật trạng thái lệnh REJECTED/REVERSED và liên kết bút toán đảo.
6. Thông báo khách hàng và đối soát số dư.

Nếu hoàn cả tiền chuyển 120.000.000 VND và phí 11.000 VND:

| Bút toán khái quát | Nợ | Có |
|---|---|---|
| Đảo khoản phải trả chuyển tiền | Phải trả chuyển tiền/clearing: 120.000.000 | — |
| Hoàn phí đã thu | Thu phí dịch vụ/điều chỉnh phí: 11.000 | — |
| Ghi Có lại tài khoản khách hàng | — | Tiền gửi khách hàng: 120.011.000 |

Nếu phí không được hoàn theo điều khoản, chỉ hoàn 120 triệu VND và giữ phí theo căn cứ; thông báo phải giải thích rõ. Không tự động hoàn phí hoặc giữ phí khi biểu phí và trạng thái thực hiện chưa được kiểm tra.

## 16. Hoàn trả sau khi đã quyết toán

Nếu Ngân hàng B không thể ghi Có người thụ hưởng hoặc giao dịch bị trả lại sau khi đã quyết toán, khoản hoàn trả là một sự kiện thanh toán mới liên kết với lệnh gốc. Cần xác định:

- Lý do trả lại và mã tham chiếu của giao dịch gốc.
- Số tiền thực tế được ngân hàng nhận lại.
- Phí bị khấu trừ bởi ngân hàng trung gian/ngân hàng nhận.
- Ngày giá trị nhận tiền hoàn trả.
- Khoản phí có được hoàn cho khách hàng gửi không.
- Có lệnh phong tỏa, tranh chấp hoặc yêu cầu pháp lý mới không.

Ngân hàng A chỉ ghi Có lại tài khoản khách hàng sau khi nhận được tiền hoàn trả hoặc có căn cứ khác cho phép ghi Có. Không ghi Có trước dựa trên thông báo “đang trả lại” nếu tiền chưa về và chưa có cơ chế cấp tín dụng/ứng trước được phê duyệt.

Nếu nhận lại đủ 120 triệu VND:

| Bút toán khái quát tại Ngân hàng A | Nợ | Có |
|---|---|---|
| Nhận tiền hoàn trả qua Nostro/clearing | Tiền tại ngân hàng trung ương/Nostro: 120.000.000 | — |
| Ghi Có lại tài khoản khách hàng | — | Tiền gửi khách hàng: 120.000.000 |

Nếu hoàn phí 11.000 VND, ghi thêm bút toán hoàn phí theo chính sách. Nếu ngân hàng nhận lại ít hơn 120 triệu do phí/khấu trừ, phải phân loại phần chênh lệch và xử lý theo quy tắc chịu phí, không tự giảm số tiền gốc khách hàng được hoàn nếu không có căn cứ.

## 17. Phân biệt retry cùng lệnh với hai lệnh hợp lệ cùng trừ một tài khoản

Đây là kiểm soát quan trọng nhất khi kênh giao dịch timeout hoặc khách hàng nhấn gửi lại. Hai trường hợp có thể cùng xuất hiện trên một tài khoản nguồn nhưng kết quả phải khác nhau.

| Tiêu chí | Retry cùng lệnh TX-001 | Hai lệnh độc lập TX-001 và TX-002 |
|---|---|---|
| Chỉ thị của khách hàng | Một chỉ thị được gửi lại do timeout/mất phản hồi. | Hai chỉ thị riêng biệt do khách hàng chủ động tạo. |
| Mã lệnh gốc | Cùng mã lệnh/idempotency key. | Hai mã lệnh riêng. |
| Nghĩa vụ thanh toán | Cùng hóa đơn/đơn hàng/nghĩa vụ. | Hai hóa đơn hoặc nghĩa vụ độc lập. |
| Hold | Không tạo hold mới; trả trạng thái hold của lệnh gốc. | Mỗi lệnh có hold riêng. |
| Ghi Nợ | Tối đa một lần cho TX-001. | Mỗi lệnh ghi Nợ một lần nếu đủ tiền và hợp lệ. |
| Phê duyệt | Kế thừa kết quả phê duyệt của lệnh gốc; không tạo phê duyệt thanh toán lần hai. | Mỗi lệnh đáp ứng quy tắc phê duyệt riêng. |
| Clearing/settlement | Một giao dịch thanh toán gốc. | Hai giao dịch thanh toán riêng. |

Ví dụ một tài khoản có 100.000.000 VND khả dụng:

| Lệnh | Chứng từ | Người thụ hưởng | Số tiền |
|---|---|---|---:|
| TX-101 | Hóa đơn INV-A | Nhà cung cấp B | 40.000.000 VND |
| TX-102 | Hóa đơn INV-B | Nhà cung cấp B | 35.000.000 VND |

Hai lệnh có chỉ thị, hóa đơn, mã tham chiếu và phê duyệt riêng. Ngân hàng có thể giữ và ghi Nợ tổng 75 triệu VND trên cùng tài khoản; số dư khả dụng còn 25 triệu VND nếu không có hold/chi phí khác. Đây là hai lệnh hợp lệ dù cùng người thụ hưởng và cùng tài khoản nguồn.

Nếu TX-101 đã ghi Nợ 40 triệu nhưng phản hồi bị timeout, khách hàng gửi lại TX-101 thì ngân hàng phải tra cứu và trả trạng thái gốc; không tạo thêm hold hoặc ghi Nợ 40 triệu lần nữa. TX-102 vẫn được xử lý như lệnh độc lập nếu đủ điều kiện.

Không kết luận lệnh trùng chỉ vì cùng tài khoản nguồn, người thụ hưởng và số tiền. Cũng không kết luận độc lập chỉ vì mã yêu cầu khác nhau nếu hai mã cùng tham chiếu một chỉ thị gốc hoặc cùng một nghĩa vụ do kênh gửi lại.

Nếu một idempotency key đã được dùng nhưng yêu cầu gửi lại có số tiền, đồng tiền, tài khoản nguồn hoặc người thụ hưởng khác với chỉ thị gốc, ngân hàng phải từ chối yêu cầu do xung đột dữ liệu và giữ nguyên hồ sơ gốc. Chỉ trả kết quả cũ khi khóa và nội dung nghiệp vụ khớp với chỉ thị đã tiếp nhận.

## 18. Nhiều lệnh đồng thời trên cùng tài khoản

Giả sử tài khoản có 100 triệu VND khả dụng và hai lệnh độc lập cùng đến gần như đồng thời, mỗi lệnh 60 triệu VND:

- Nếu TX-A được giữ trước 60 triệu, số dư khả dụng còn 40 triệu.
- TX-B không thể giữ thêm 60 triệu nếu không có hạn mức thấu chi hoặc nguồn bổ sung được phép.
- Nếu hai yêu cầu cùng đọc số dư 100 triệu trước khi giữ tiền, hệ thống không được chấp nhận cả hai rồi ghi Nợ tổng 120 triệu.
- Kết quả phải tương đương một thứ tự xử lý tuần tự hợp lệ: một lệnh được giữ, lệnh còn lại bị từ chối/chờ do không đủ số dư.

Việc kiểm tra số dư và tạo hold phải bảo đảm không có khoảng trống để hai lệnh cùng sử dụng một phần tiền. Nếu ngân hàng cho phép thấu chi, phải kiểm tra hạn mức còn khả dụng và quyền sử dụng trước khi chấp nhận lệnh thứ hai.

## 19. Kiểm soát hạn mức và quyền phê duyệt

Ngoài số dư, ngân hàng cần kiểm tra:

- Hạn mức mỗi giao dịch.
- Tổng hạn mức chuyển trong ngày.
- Hạn mức theo kênh hoặc loại người thụ hưởng.
- Hạn mức ngoại tệ nếu chuyển khác đồng tiền.
- Hạn mức thấu chi hoặc hạn mức tín dụng được phép sử dụng.
- Phần hạn mức đã được các lệnh khác giữ chỗ.
- Quy tắc một người lập/một người duyệt hoặc nhiều cấp phê duyệt.
- Quyền phê duyệt thay đổi theo số tiền, pháp nhân và loại giao dịch.

Ví dụ khách hàng có hạn mức chuyển trong ngày 500 triệu VND, đã sử dụng 420 triệu và có lệnh khác giữ chỗ 30 triệu. Phần hạn mức còn lại theo quy tắc giả định là 50 triệu. Một lệnh mới 60 triệu không đủ hạn mức dù số dư tài khoản còn lớn.

Không dùng số dư khả dụng để thay thế hạn mức chuyển. Cũng không giảm hạn mức hai lần khi một lệnh bị retry; phần hạn mức đã giữ phải liên kết với lệnh gốc và được giải phóng hoặc chuyển thành phần đã sử dụng theo trạng thái cuối cùng.

## 20. Ngày giá trị, cut-off và lịch thanh toán

Ngày khách hàng tạo lệnh, ngày ghi Nợ, ngày giá trị và ngày quyết toán có thể khác nhau:

| Mốc | Cần xác định |
|---|---|
| Ngày/giờ tạo lệnh | Thời điểm khách hàng gửi chỉ thị. |
| Ngày/giờ phê duyệt | Thời điểm hoàn tất quyền duyệt. |
| Ngày/giờ giữ tiền | Thời điểm số dư khả dụng bị giảm. |
| Ngày/giờ ghi Nợ | Thời điểm bút toán tiền gửi được ghi sổ. |
| Ngày giá trị | Ngày dùng để tính giá trị thanh toán/lãi theo quy tắc. |
| Cut-off | Mốc cuối nhận lệnh để xử lý trong ngày. |
| Ngày quyết toán | Ngày nghĩa vụ giữa các ngân hàng được hoàn tất. |
| Ngày ghi Có người nhận | Ngày ngân hàng nhận ghi Có theo quy tắc kênh. |

Nếu lệnh được gửi sau cut-off hoặc vào ngày nghỉ, ngân hàng phải thông báo thời điểm dự kiến xử lý và ngày giá trị. Không mặc định giữ tiền hôm nay đồng nghĩa người nhận sẽ có tiền hôm nay. Nếu lệnh bị từ chối vào ngày kế tiếp, quy tắc giải phóng hold và ngày hạch toán phải được xác định.

## 21. Hủy lệnh và thời điểm không thể thu hồi

Khả năng hủy phụ thuộc trạng thái:

- Trước phê duyệt: người lập có thể hủy theo quyền.
- Sau phê duyệt nhưng trước hold: hủy theo quyền và quy tắc kênh.
- Sau hold nhưng trước debit: có thể hủy nếu lệnh chưa vào giai đoạn không thể dừng; phải giải phóng hold.
- Sau debit nhưng trước gửi clearing: có thể đảo bút toán nếu được phép và chưa phát sinh nghĩa vụ không thể hủy.
- Sau khi gửi clearing: yêu cầu hủy/recall có thể chỉ là đề nghị thu hồi; không bảo đảm thành công.
- Sau settlement: thường không thể coi là hủy lệnh gốc; xử lý hoàn trả/thu hồi theo quy tắc và sự đồng ý/căn cứ liên quan.

Không hiển thị “đã hủy” khi mới gửi yêu cầu hủy. Cần có trạng thái xác nhận từ hệ thống xử lý hoặc ngân hàng nhận. Nếu không thể hủy, thông báo cho khách hàng và chuyển sang quy trình tra soát/thu hồi.

## 22. Xử lý timeout và kết quả chưa rõ

Timeout có thể xảy ra ở bất kỳ mốc nào: tạo hold, ghi Nợ, gửi clearing, nhận phản hồi, quyết toán hoặc ghi Có người thụ hưởng. Timeout không đồng nghĩa giao dịch thất bại.

Khi trạng thái chưa rõ, tra cứu theo mã gốc:

1. Mã lệnh và idempotency key.
2. Mã hold và số tiền còn bị giữ.
3. Mã bút toán ghi Nợ và trạng thái hạch toán.
4. Mã thông điệp clearing và phản hồi của hệ thống thanh toán.
5. Mã quyết toán, sao kê tài khoản thanh toán/Nostro.
6. Phản hồi ngân hàng nhận và trạng thái ghi Có người thụ hưởng nếu có.
7. Mã hoàn trả/đảo nếu giao dịch đã bị trả lại.
8. Ngày giá trị, số tiền và phí đã ghi nhận.

Quy tắc xử lý:

- Nếu debit đã ghi sổ, không ghi Nợ lần hai.
- Nếu hold còn hiệu lực và debit chưa ghi, không tạo hold thứ hai; tiếp tục tra cứu lệnh gốc.
- Nếu clearing đã nhận nhưng chưa có kết quả cuối, giữ trạng thái pending và theo dõi cùng mã lệnh.
- Nếu settlement đã hoàn tất, không gửi lại thanh toán.
- Nếu có xác nhận thất bại cuối cùng trước settlement, giải phóng hold hoặc đảo debit theo trạng thái thực tế.
- Nếu tiền đã quyết toán và sau đó bị trả lại, ghi nhận giao dịch return riêng liên kết giao dịch gốc.

Không tạo mã lệnh mới để “thử lại” một giao dịch đang không rõ kết quả. Cách này có thể tạo hai khoản ghi Nợ hoặc hai lần thanh toán cho cùng một nghĩa vụ.

## 23. Đối soát từ lệnh đến quyết toán

Đối soát phải nối được các lớp:

| Lớp dữ liệu | Khóa/đối tượng cần khớp |
|---|---|
| Chỉ thị khách hàng | Mã lệnh, tài khoản nguồn, người thụ hưởng, số tiền và phí. |
| Hold | Mã hold, mã lệnh gốc, số tiền giữ, trạng thái và thời điểm giải phóng/chuyển đổi. |
| Core banking | Mã bút toán debit, số tiền, ngày giá trị, số dư trước/sau. |
| Payment switch | Mã thông điệp, mã tham chiếu, trạng thái gửi/nhận/chấp nhận/từ chối. |
| Clearing/settlement | Mã giao dịch thanh toán, số tiền quyết toán, ngày/phiên quyết toán. |
| Nostro/tài khoản quyết toán | Dòng tiền thực tế ra/vào, phí và ngày giá trị. |
| Ngân hàng nhận | Xác nhận nhận lệnh, quyết toán và ghi Có người thụ hưởng theo khả năng dữ liệu. |
| Khách hàng | Thông báo, biên nhận và trạng thái hiển thị trên kênh. |

Các điều kiện đối soát:

- Tổng tiền ghi Nợ khách hàng bằng tiền chuyển cộng phí do khách hàng chịu.
- Hold được giải phóng hoặc chuyển thành debit đúng một lần.
- Khoản phải trả clearing bằng số tiền cần quyết toán.
- Số tiền Nostro/settlement khớp thông điệp và sao kê, có giải thích phí/chênh lệch.
- Tổng số tiền quyết toán ra khớp tổng các lệnh đã quyết toán theo phiên.
- Lệnh bị từ chối không còn hold hoặc có lý do giữ hold hợp lệ.
- Lệnh pending có chủ sở hữu xử lý, thời hạn và mã tham chiếu.
- Giao dịch return/reversal liên kết đúng lệnh gốc và không tạo hoàn tiền hai lần.

## 24. Đối soát cuối ngày cho TX-001

Với lệnh TX-001 đã hoàn tất:

| Chỉ tiêu | Giá trị |
|---|---:|
| Số dư sổ cái đầu ngày | 200.000.000 VND |
| Hold khác | 30.000.000 VND |
| Số tiền chuyển | 120.000.000 VND |
| Phí người gửi chịu | 11.000 VND |
| Tổng ghi Nợ | 120.011.000 VND |
| Số dư sổ cái cuối sau debit | 79.989.000 VND |
| Hold TX-001 cuối ngày | 0 VND |
| Hold khác còn lại | 30.000.000 VND |
| Số dư khả dụng cuối ngày | 49.989.000 VND |
| Tiền quyết toán cho Ngân hàng B | 120.000.000 VND |
| Tiền ghi Có người thụ hưởng | 120.000.000 VND |

Phương trình kiểm tra số dư tài khoản nguồn:

\[
200.000.000 - 120.000.000 - 11.000
= 79.989.000\text{ VND}
\]

Số dư khả dụng:

\[
79.989.000 - 30.000.000
= 49.989.000\text{ VND}
\]

Phần hold TX-001 không được trừ thêm lần nữa sau khi đã ghi Nợ. Tiền chuyển 120 triệu VND phải khớp số tiền quyết toán và số tiền ghi Có cho người thụ hưởng theo giả định phí do người gửi chịu.

## 25. Tải cao, độ trễ và tính đúng của số dư

Trong giờ cao điểm, nhiều khách hàng có thể tạo lệnh cùng lúc, đặc biệt vào ngày trả lương, ngày thanh toán nhà cung cấp hoặc trước cut-off. Ngân hàng phải xác định SLA riêng cho từng mốc:

- Tiếp nhận và trả mã lệnh.
- Xác thực, kiểm tra hạn mức và số dư.
- Phê duyệt và tạo hold.
- Ghi Nợ core banking.
- Gửi thông điệp clearing và nhận phản hồi.
- Nhận kết quả settlement.
- Nhận xác nhận ghi Có người thụ hưởng.
- Đối soát lệnh pending/timeout.

Một mục tiêu tham khảo cho chuyển khoản nội bộ hoặc bước tiếp nhận/giữ tiền của chuyển khoản nội địa có thể là p95 không quá 3 giây và p99 không quá 10 giây từ khi lệnh hợp lệ được tiếp nhận. Đây chỉ là SLA ví dụ để ngân hàng phê duyệt theo kênh; thời gian clearing/settlement liên ngân hàng phụ thuộc hệ thống thanh toán, cut-off và phiên quyết toán nên phải có SLA riêng.

Yêu cầu tính đúng:

- Không cho hai lệnh cùng sử dụng một phần số dư khả dụng.
- Không tạo hold vượt số dư khả dụng và hạn mức được phép.
- Hold và debit phải liên kết cùng mã lệnh.
- Không giải phóng hold khi chưa xác định debit/clearing.
- Một lệnh retry không tạo hold, debit hoặc settlement lần hai.
- Hai lệnh độc lập có thể cùng ghi Nợ nếu tổng tiền và hạn mức đủ, mỗi lệnh có mã và phê duyệt riêng.
- Số dư khả dụng được cập nhật nhất quán sau mọi hold, debit, release và return.
- Trạng thái pending không được hiển thị thành completed.
- Lệnh đã settlement không được gửi lại.
- Mọi chênh lệch giữa core banking, clearing và settlement phải có trạng thái xử lý và người chịu trách nhiệm.

## 26. Ngoại lệ nghiệp vụ

| Tình huống | Cách xử lý |
|---|---|
| Số dư đủ tiền chuyển nhưng không đủ phí | Từ chối hoặc xử lý theo chính sách thu phí; không ghi Nợ thiếu phí ngoài thỏa thuận. |
| Tài khoản bị phong tỏa sau khi tạo lệnh nhưng trước debit | Kiểm tra phạm vi và thời điểm hiệu lực; dừng/giữ theo căn cứ, không tự bỏ qua lệnh phong tỏa. |
| Hold thành công nhưng debit thất bại | Giải phóng hold sau khi xác nhận debit không xảy ra. |
| Debit thành công nhưng gửi clearing lỗi | Giữ khoản phải trả và xử lý gửi lại cùng lệnh gốc theo cơ chế an toàn; không ghi Nợ lại. |
| Clearing nhận lệnh nhưng timeout phản hồi | Tra cứu mã thông điệp gốc; giữ pending, không tạo lệnh mới. |
| Settlement hoàn tất nhưng người nhận chưa ghi Có | Tra soát ngân hàng nhận; không mặc định đã hoàn tiền cho người gửi. |
| Lệnh bị từ chối trước debit | Không ghi Nợ; giải phóng hold nếu có. |
| Lệnh bị từ chối sau debit nhưng trước settlement | Đảo bút toán và xử lý phí theo điều khoản. |
| Tiền bị trả lại sau settlement | Ghi nhận return riêng khi nhận tiền; liên kết với lệnh gốc. |
| Hai lệnh độc lập cùng trừ một tài khoản | Xử lý riêng nếu có chỉ thị, chứng từ, phê duyệt và đủ số dư/hạn mức. |
| Retry cùng lệnh sau timeout | Trả trạng thái gốc; không tạo debit/settlement lần hai. |
| Hai lệnh đồng thời vượt số dư | Chỉ giữ lệnh theo thứ tự hợp lệ; từ chối/chờ lệnh không đủ nguồn. |
| Lệnh sau cut-off | Xác định ngày giá trị và phiên xử lý kế tiếp; thông báo đúng trạng thái. |
| Người thụ hưởng sai hoặc tài khoản đóng | Từ chối/return theo trạng thái và quy tắc; xử lý hold/debit phù hợp giai đoạn. |
| Phí bị khấu trừ bởi ngân hàng trung gian | Đối chiếu số tiền ròng và thỏa thuận bên chịu phí; không tự quy lỗi thiếu tiền cho khách hàng. |
| Giao dịch return bị gửi lại | Tra cứu mã return gốc; không ghi Có lại khách hàng lần hai. |

## 27. Đề bài tự thực hành

Một doanh nghiệp có tài khoản thanh toán với số dư sổ cái 150.000.000 VND. Tài khoản đang có hold khác 20.000.000 VND. Doanh nghiệp lập lệnh chuyển 90.000.000 VND cho nhà cung cấp; phí người gửi chịu là 10.000 VND. Lệnh được phê duyệt và ngân hàng tạo hold đúng tổng tiền cần thanh toán. Sau đó ngân hàng ghi Nợ thành công, gửi clearing và nhận timeout trước khi có phản hồi cuối cùng.

Người học cần tự xác định:

1. Số dư khả dụng trước khi tạo hold.
2. Tổng số tiền hold cho lệnh mới.
3. Số dư sổ cái và khả dụng ngay sau hold.
4. Số dư sổ cái và khả dụng sau khi hold được chuyển thành debit.
5. Các trạng thái nào phải được giữ khi clearing timeout.
6. Những mã tham chiếu và nguồn dữ liệu cần tra cứu trước khi gửi lại.
7. Cách xử lý nếu sau tra cứu xác nhận lệnh đã settlement.
8. Cách xử lý nếu có xác nhận từ chối cuối cùng trước settlement.
9. Cách phân biệt retry lệnh này với một lệnh độc lập khác cùng trừ tài khoản.

## 28. Tự đối chiếu kết quả thực hành

Với dữ kiện ở đề:

\[
\text{Số dư khả dụng ban đầu}
= 150.000.000 - 20.000.000
= 130.000.000\text{ VND}
\]

Tổng tiền cần giữ:

\[
90.000.000 + 10.000 = 90.010.000\text{ VND}
\]

Số dư khả dụng sau hold:

\[
130.000.000 - 90.010.000
= 39.990.000\text{ VND}
\]

Sau khi ghi Nợ:

\[
150.000.000 - 90.010.000
= 59.990.000\text{ VND}
\]

Số dư khả dụng sau debit, giữ nguyên hold cũ 20 triệu:

\[
59.990.000 - 20.000.000
= 39.990.000\text{ VND}
\]

Khi clearing timeout, trạng thái phải là đang xử lý/chưa rõ kết quả. Vì debit đã thành công, không ghi Nợ lần hai. Cần tra cứu mã lệnh, mã debit, mã thông điệp clearing, phản hồi hệ thống thanh toán, sao kê tài khoản quyết toán và xác nhận ngân hàng nhận. Nếu settlement đã hoàn tất, cập nhật trạng thái hoàn tất theo quy tắc kênh. Nếu có xác nhận từ chối cuối cùng trước settlement, đảo khoản phải trả và ghi Có lại khách hàng theo số tiền được hoàn; xử lý phí theo biểu phí.

Nếu doanh nghiệp tạo một lệnh mới cho một hóa đơn khác, có mã lệnh, chứng từ và phê duyệt riêng, đó có thể là lệnh độc lập. Nếu doanh nghiệp chỉ gửi lại cùng chỉ thị sau timeout, đó là retry và phải trả kết quả của lệnh gốc.

## 29. Tiêu chí nghiệm thu nghiệp vụ

| Trường hợp kiểm tra | Kết quả mong đợi |
|---|---|
| Số dư sổ cái 200 triệu, hold cũ 30 triệu | Số dư khả dụng ban đầu 170 triệu VND. |
| TX-001 chuyển 120 triệu, phí 11.000 VND | Tổng hold và tổng debit là 120.011.000 VND nếu phí thu cùng lúc. |
| Tạo hold TX-001 | Sổ cái vẫn 200 triệu; khả dụng giảm còn 49.989.000 VND. |
| Ghi Nợ TX-001 thành công | Sổ cái còn 79.989.000 VND; hold TX-001 về 0; khả dụng còn 49.989.000 VND. |
| Gửi clearing thành công nhưng chưa settlement | Lệnh ở trạng thái đang xử lý; không hiển thị hoàn tất chỉ từ trạng thái gửi. |
| Settlement 120 triệu hoàn tất | Tất toán khoản phải trả clearing; tiền quyết toán khớp 120 triệu. |
| Ngân hàng B ghi Có người nhận | Người thụ hưởng nhận 120 triệu theo giả định sender pays fee. |
| Từ chối trước debit | Không có bút toán Nợ; hold được giải phóng đúng một lần. |
| Từ chối sau debit trước settlement | Đảo khoản phải trả và hoàn tiền theo số tiền/biểu phí được áp dụng. |
| Return sau settlement | Chỉ ghi Có lại khách hàng khi tiền hoàn trả đã nhận hoặc có căn cứ hợp lệ; liên kết giao dịch gốc. |
| Retry TX-001 sau timeout | Không tạo hold, debit hoặc settlement lần hai; trả trạng thái gốc. |
| TX-101 40 triệu và TX-102 35 triệu là hai nghĩa vụ độc lập | Có thể ghi Nợ riêng trên tài khoản có 100 triệu khả dụng; còn 25 triệu nếu không có khoản khác. |
| Hai lệnh 60 triệu đồng thời trên tài khoản có 100 triệu | Không chấp nhận tổng hold 120 triệu nếu không có hạn mức được phép; kết quả tương đương xử lý tuần tự. |
| Hold và debit chuyển đổi | Không có khoảng thời gian giải phóng tiền khiến cùng số tiền được dùng cho lệnh khác trước khi debit. |
| Hạn mức ngày đã gần hết | Kiểm tra phần đã dùng và phần giữ chỗ; không chỉ dựa vào số dư tài khoản. |
| Lệnh sau cut-off | Xác định đúng phiên xử lý/ngày giá trị; không cam kết người nhận có tiền trong ngày nếu không có căn cứ. |
| Clearing timeout sau debit | Tra cứu mã gốc, giữ trạng thái pending; không tạo lệnh mới. |
| Đối soát cuối ngày | Lệnh, hold, debit, clearing, settlement, Nostro và trạng thái người nhận khớp hoặc có sai lệch truy nguyên được. |

Một lệnh được theo dõi đúng khi ngân hàng tách bạch giữ tiền, ghi Nợ, gửi clearing, quyết toán và ghi Có người thụ hưởng; giữ và ghi Nợ không làm sử dụng trùng số dư; mỗi lệnh có mã và dấu vết phê duyệt; retry không tạo giao dịch lần hai; hai lệnh độc lập vẫn được xử lý riêng khi đủ điều kiện. Khi kết quả chưa rõ, ngân hàng tra cứu mã gốc và các nguồn xác nhận trước khi gửi lại, giải phóng hold hoặc hoàn tiền. Số dư tài khoản, khoản phải trả clearing, dòng tiền quyết toán và sao kê phải đối soát được.
