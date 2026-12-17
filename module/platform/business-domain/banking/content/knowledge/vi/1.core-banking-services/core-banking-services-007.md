# Đồng tiền giao dịch, đồng tiền tài khoản và đồng tiền báo cáo

Trong ngân hàng, một giao dịch có thể mang nhiều đơn vị tiền tệ cùng lúc. Khách hàng có thể yêu cầu chuyển một khoản tiền bằng USD, nguồn tiền lại nằm trong tài khoản VND, ngân hàng thanh toán qua một tài khoản nostro bằng USD và tổng hợp sổ sách bằng VND. Nếu các loại tiền này bị gộp thành một trường “currency”, ngân hàng có thể trừ sai số tiền, áp dụng sai tỷ giá, tính sai hạn mức hoặc không giải thích được chênh lệch khi đối soát.

Khi phân tích một nghiệp vụ, cần xác định riêng đồng tiền của số tiền khách hàng giao dịch, đồng tiền dùng để quản lý số dư từng tài khoản và đồng tiền dùng để lập báo cáo. Việc quy đổi để báo cáo không làm thay đổi số dư thực tế của tài khoản khách hàng.

## 1. Phân biệt ba loại đồng tiền

| Loại đồng tiền | Ý nghĩa nghiệp vụ | Quyết định điều gì? |
|---|---|---|
| **Đồng tiền giao dịch** (*transaction currency*) | Đồng tiền thể hiện giá trị mà khách hàng và ngân hàng thỏa thuận trong lệnh chuyển tiền, hợp đồng tiền gửi, khoản vay, khoản trả nợ hoặc giao dịch khác. | Số tiền gốc của giao dịch, cách hiển thị cam kết với khách hàng và đơn vị dùng để theo dõi nghĩa vụ giao dịch. |
| **Đồng tiền tài khoản** (*account currency*) | Đồng tiền định danh sổ số dư của một tài khoản. Các khoản ghi nợ, ghi có và số dư của tài khoản được quản lý theo đồng tiền này. | Số tiền thực tế được trừ hoặc cộng trên tài khoản, số dư sổ cái và số dư khả dụng. |
| **Đồng tiền báo cáo** (*reporting currency*) | Đồng tiền dùng để quy đổi, tổng hợp và trình bày số liệu trong báo cáo kế toán, quản trị hoặc báo cáo theo quy định. | Cách tổng hợp giá trị tài sản, nợ phải trả, doanh thu, chi phí và các chỉ tiêu báo cáo. |

Ví dụ: khách hàng yêu cầu chuyển 1.000 USD từ tài khoản VND. USD là đồng tiền giao dịch; VND là đồng tiền tài khoản nguồn; ngân hàng có thể dùng VND làm đồng tiền báo cáo. Nếu ngân hàng thanh toán qua tài khoản nostro USD, USD cũng là đồng tiền thanh toán liên ngân hàng trong ví dụ này.

**Đồng tiền thanh toán** (*settlement currency*) là khái niệm liên quan cần nhận diện riêng. Đây là đồng tiền dùng để quyết toán nghĩa vụ giữa ngân hàng với ngân hàng khác hoặc với hệ thống thanh toán. Nó có thể trùng hoặc khác đồng tiền giao dịch và đồng tiền tài khoản khách hàng. Không được suy ra đồng tiền thanh toán chỉ từ đồng tiền trên lệnh của khách hàng.

Một tài khoản đơn tệ chỉ có một đồng tiền tài khoản. Với sản phẩm tài khoản đa tệ, mỗi đồng tiền phải có số dư và biến động riêng; không cộng trừ trực tiếp số dư USD với số dư VND nếu chưa có nghiệp vụ quy đổi được ghi nhận.

## 2. Xác định đồng tiền trong từng nghiệp vụ

Trước khi xử lý, hồ sơ giao dịch cần làm rõ ít nhất các thông tin nghiệp vụ sau:

- Số tiền và đồng tiền khách hàng yêu cầu hoặc cam kết trong hợp đồng.
- Tài khoản nguồn, đồng tiền tài khoản nguồn và số tiền dự kiến ghi nợ trên tài khoản đó.
- Tài khoản thụ hưởng, đồng tiền tài khoản thụ hưởng và số tiền dự kiến ghi có.
- Đồng tiền thanh toán, nếu giao dịch đi qua ngân hàng trung gian hoặc hệ thống thanh toán.
- Tỷ giá áp dụng, chiều quy đổi, nguồn tỷ giá, thời điểm báo giá, thời hạn hiệu lực và phần chênh lệch tỷ giá (*spread*) nếu có.
- Phí, thuế và đồng tiền thu từng khoản; tổng số tiền khách hàng phải chịu.
- Đồng tiền báo cáo và tỷ giá quy đổi phục vụ ghi nhận hoặc tổng hợp báo cáo.

Các thông tin này phải được giữ xuyên suốt từ lúc lập lệnh, báo giá, phê duyệt, giữ tiền, ghi sổ đến đối soát. Khi tra soát, ngân hàng cần truy được số tiền ban đầu và đồng tiền ban đầu, không chỉ lưu giá trị đã quy đổi.

Quy trình nghiệp vụ thường gồm các bước:

1. **Kiểm tra sản phẩm và tài khoản:** xác nhận loại tiền được phép dùng cho sản phẩm, tài khoản nguồn, tài khoản thụ hưởng và tuyến thanh toán. Kiểm tra trạng thái tài khoản, hạn chế giao dịch và điều kiện hợp đồng.
2. **Xác định nhu cầu quy đổi:** nếu đồng tiền giao dịch khác đồng tiền tài khoản bị ghi nợ hoặc ghi có, xác định chiều quy đổi và lấy tỷ giá phù hợp. Nếu các đồng tiền trùng nhau thì không tự tạo một giao dịch ngoại hối cho phần tiền gốc.
3. **Thông báo số tiền và phí:** cho khách hàng biết số tiền giao dịch, tỷ giá, số tiền ghi nợ hoặc ghi có trên tài khoản và các khoản phí. Khách hàng chấp thuận báo giá trước khi ngân hàng ràng buộc giao dịch theo điều kiện sản phẩm.
4. **Kiểm tra số dư, hạn mức và phê duyệt:** tính nghĩa vụ theo đồng tiền tài khoản và đồng tiền quy đổi dùng trong chính sách hạn mức. Tính cả phí nếu quy định yêu cầu.
5. **Giữ tiền và ghi sổ:** giữ hoặc ghi nợ số tiền theo đồng tiền tài khoản; ghi nhận nghĩa vụ thanh toán và các khoản phí theo quy tắc kế toán. Việc giữ tiền và việc ghi sổ hoàn tất phải có trạng thái nghiệp vụ rõ ràng.
6. **Thanh toán và đối soát:** so sánh lệnh, bút toán, xác nhận của hệ thống thanh toán và số tiền thực tế quyết toán theo từng đồng tiền.

## 3. Tỷ giá và cách tính số tiền quy đổi

Tỷ giá phải được hiểu theo cặp tiền và chiều quy đổi. Nếu tỷ giá được công bố là 25.000 VND cho 1 USD thì:

\[
\text{Số tiền VND} = \text{Số tiền USD} \times 25.000
\]

Không chỉ lưu con số tỷ giá. Hồ sơ phải cho biết đồng tiền yết giá, đồng tiền định giá, chiều mua/bán theo góc nhìn áp dụng, loại tỷ giá, nguồn cung cấp và thời điểm hiệu lực. Cùng một cặp tiền có thể có tỷ giá mua, tỷ giá bán, tỷ giá khách hàng, tỷ giá nội bộ và tỷ giá kế toán khác nhau.

Ngân hàng cần phân biệt mục đích sử dụng của từng tỷ giá:

- **Tỷ giá giao dịch với khách hàng:** dùng để xác định số tiền khách hàng được ghi nợ hoặc ghi có theo báo giá đã chấp thuận.
- **Tỷ giá nội bộ hoặc tỷ giá điều chuyển:** dùng cho nghiệp vụ giữa các đơn vị hoặc vị thế ngoại tệ nội bộ theo chính sách ngân hàng.
- **Tỷ giá kế toán:** dùng để ghi nhận hoặc đánh giá lại các khoản mục theo chính sách kế toán áp dụng.
- **Tỷ giá báo cáo:** dùng để quy đổi số liệu khi lập một loại báo cáo cụ thể.

Không thay thế tỷ giá khách hàng đã chấp thuận bằng tỷ giá báo cáo cuối ngày. Tỷ giá báo cáo không phải là căn cứ để tự động thay đổi số tiền đã ghi nợ tài khoản khách hàng.

Nếu báo giá có thời hạn, giao dịch phải được xác nhận trong thời hạn đó. Khi báo giá hết hạn trước khi khách hàng chấp thuận hoặc trước thời điểm mà quy tắc sản phẩm yêu cầu khóa tỷ giá, ngân hàng phải lấy báo giá mới và thông báo lại số tiền có thể bị ghi nợ hoặc ghi có. Không được âm thầm áp dụng tỷ giá mới cho một cam kết đã được khóa theo báo giá cũ.

### Ví dụ chuyển tiền khác đồng tiền tài khoản

Giả định khách hàng chuyển **1.000 USD** từ tài khoản VND; tỷ giá khách hàng đã chấp thuận là **25.000 VND/USD**; phí chuyển tiền là **50.000 VND** và được thu riêng bằng VND.

| Thành phần | Số tiền | Đồng tiền |
|---|---:|---|
| Số tiền chuyển theo lệnh | 1.000 | USD |
| Tiền gốc quy đổi để ghi nợ tài khoản nguồn | 25.000.000 | VND |
| Phí chuyển tiền | 50.000 | VND |
| Tổng tiền ghi nợ tài khoản nguồn | 25.050.000 | VND |
| Số tiền dự kiến ghi có cho người thụ hưởng | 1.000 | USD |

Khách hàng có số dư tài khoản VND giảm 25.050.000 VND. Người thụ hưởng nhận 1.000 USD nếu không có khoản khấu trừ tại ngân hàng trung gian hoặc ngân hàng nhận. Không được hiển thị 1.000 USD như số tiền đã trừ khỏi tài khoản VND.

Nếu phí được thu bằng USD, ngân hàng phải xác định rõ phí USD được trừ từ tài khoản USD nào hoặc được quy đổi sang VND theo tỷ giá và quy tắc nào. Không cộng một khoản phí USD trực tiếp vào số tiền VND khi chưa quy đổi.

### Quy tắc độ chính xác và làm tròn

Độ chính xác phải theo quy tắc của từng đồng tiền và sản phẩm. Số chữ số thập phân để lưu hoặc tính toán có thể khác số chữ số hiển thị cho khách hàng. Khi quy đổi nhiều bước, giữ độ chính xác tính toán đến bước ghi sổ được quy định; không làm tròn tùy tiện ở từng bước trung gian.

Quy tắc làm tròn phải xác định rõ:

- Đồng tiền nào được làm tròn và số chữ số thập phân được phép.
- Phương pháp làm tròn và thời điểm áp dụng: theo từng khoản, theo tổng giao dịch hay theo bút toán.
- Cách xử lý phần chênh lệch làm tròn giữa số tiền nguồn, số tiền đích và tổng bút toán.
- Cách hiển thị số tiền đã làm tròn trên xác nhận giao dịch và sao kê.

Tổng các bút toán phải cân bằng theo đồng tiền ghi sổ hoặc đồng tiền chức năng áp dụng. Chênh lệch làm tròn không được biến thành khoản thu hoặc trừ tiền không có quy tắc và dấu vết nghiệp vụ.

## 4. Tác động đến số dư tài khoản

Số dư tài khoản luôn được quản lý theo đồng tiền tài khoản. Với tài khoản VND, một lệnh chuyển 1.000 USD được tài trợ từ tài khoản đó phải tạo ra số tiền ghi nợ VND theo tỷ giá và phí đã xác định. Với tài khoản USD, số dư USD được cập nhật bằng USD; việc báo cáo số dư đó thành VND chỉ là bước quy đổi báo cáo.

Khi phân tích biến động số dư, cần tách:

- **Số dư sổ cái:** phản ánh các bút toán đã ghi nhận trên tài khoản.
- **Số dư khả dụng:** phản ánh số tiền khách hàng có thể sử dụng sau khi tính các khoản giữ tiền, phong tỏa, giao dịch chờ xử lý và hạn mức thấu chi được phép.
- **Khoản giữ tiền hoặc chờ quyết toán:** làm giảm số dư khả dụng theo quy tắc sản phẩm, nhưng chưa chắc đã là bút toán ghi nợ cuối cùng.

Một giao dịch đổi tiền có thể làm giảm số dư ở đồng tiền tài khoản nguồn và tăng số dư ở đồng tiền tài khoản đích. Không được cộng hai biến động đó thành một số dư thuần nếu chưa quy đổi theo một tỷ giá và mục đích báo cáo xác định.

Đối với tiền gửi có kỳ hạn, đồng tiền hợp đồng thường quyết định đồng tiền của tiền gốc và tiền lãi. Nếu khách hàng tất toán hoặc nhận lãi vào tài khoản khác đồng tiền, cần xác định tỷ giá và thời điểm quy đổi cho khoản tiền được chi trả. Đối với khoản vay, đồng tiền hợp đồng quyết định đồng tiền dư nợ gốc, lãi và lịch trả nợ; nếu thu nợ từ tài khoản khác đồng tiền, số tiền bị trừ phải được tính theo quy tắc tỷ giá của khoản thu nợ.

## 5. Tác động đến hạn mức và quyền phê duyệt

Hạn mức có thể được quy định theo đồng tiền giao dịch, đồng tiền tài khoản, đồng tiền hợp đồng hoặc một đồng tiền cơ sở do ngân hàng chọn. Quy tắc sản phẩm phải nêu rõ đồng tiền dùng để so sánh với hạn mức và tỷ giá dùng để quy đổi.

Ví dụ, hạn mức chuyển tiền trong ngày được quản lý bằng VND nhưng khách hàng gửi lệnh bằng USD. Ngân hàng phải quy đổi giá trị lệnh sang VND theo nguồn tỷ giá và thời điểm được chính sách quy định, sau đó cộng dồn với các giao dịch đã tính vào hạn mức trong ngày. Không được so sánh trực tiếp số USD với hạn mức VND.

Khi xác định cấp phê duyệt, cần kiểm tra:

- Giá trị giao dịch sau quy đổi theo đồng tiền hạn mức.
- Phí và nghĩa vụ liên quan có được cộng vào ngưỡng phê duyệt hay không.
- Hạn mức còn lại của khách hàng, tài khoản, sản phẩm, người dùng và đơn vị phê duyệt.
- Tỷ giá có thay đổi trong thời gian chờ phê duyệt hay không; nếu thay đổi làm giao dịch vượt ngưỡng, phải áp dụng lại cấp phê duyệt theo chính sách.
- Với khoản vay hoặc hạn mức tín dụng ngoại tệ, cách quy đổi dư nợ và mức sử dụng hạn mức khi tỷ giá biến động.

Việc chia nhỏ một lệnh thành nhiều lệnh không được làm mất kiểm soát hạn mức tổng nếu chính sách yêu cầu cộng gộp. Ngược lại, hai lệnh độc lập, có chủ đích và được phê duyệt riêng không được tự động coi là một lệnh trùng chỉ vì có cùng số tiền, người thụ hưởng và thời điểm gần nhau.

## 6. Ghi sổ và lập báo cáo

Sổ phụ tài khoản khách hàng phải thể hiện đúng đồng tiền tài khoản. Sổ cái của ngân hàng có thể cần thêm tài khoản thanh toán, tài khoản trung gian ngoại tệ, tài khoản chênh lệch tỷ giá hoặc tài khoản phí để phản ánh đầy đủ nghiệp vụ. Với giao dịch nhiều đồng tiền, các bút toán phải cân bằng theo quy tắc kế toán của ngân hàng; giá trị quy đổi phục vụ ghi sổ không được làm mất số tiền và đồng tiền gốc của giao dịch.

Trong ví dụ chuyển 1.000 USD từ tài khoản VND, phần tiền gốc làm giảm nghĩa vụ tiền gửi của ngân hàng với khách hàng là 25.000.000 VND; phí 50.000 VND được ghi nhận theo tài khoản phí phù hợp; nghĩa vụ thanh toán 1.000 USD được ghi nhận theo quy tắc tài khoản thanh toán ngoại tệ. Đây là mô tả nghiệp vụ giản lược: hệ thống tài khoản thực tế có thể có tài khoản trung gian hoặc vị thế ngoại tệ để phản ánh việc mua/bán và quyết toán ngoại tệ.

Khi lập báo cáo bằng VND, số dư USD có thể được quy đổi theo tỷ giá báo cáo hoặc tỷ giá đánh giá lại tại ngày báo cáo. Chênh lệch giữa giá trị ghi nhận ban đầu và giá trị đánh giá lại được xử lý theo chính sách kế toán áp dụng. Cần phân biệt:

- **Lãi/lỗ tỷ giá đã thực hiện:** phát sinh khi giao dịch hoặc thanh toán làm hiện thực hóa chênh lệch tỷ giá.
- **Lãi/lỗ tỷ giá chưa thực hiện:** phát sinh do đánh giá lại khoản mục tiền tệ còn tồn tại tại ngày lập báo cáo.

Giá trị quy đổi trên báo cáo không được ghi ngược vào sổ phụ để thay đổi số dư ngoại tệ của khách hàng. Báo cáo cần cho phép truy ngược từ số tổng hợp về số dư theo từng đồng tiền, tỷ giá sử dụng, ngày tỷ giá và nguồn dữ liệu.

## 7. Ngoại lệ và xử lý sai lệch

| Tình huống | Cách xử lý nghiệp vụ cần quy định |
|---|---|
| Đồng tiền không được hỗ trợ cho sản phẩm hoặc tuyến thanh toán | Từ chối trước khi giữ tiền hoặc ghi nợ; trả mã lý do rõ ràng. Không tự đổi sang đồng tiền gần nhất. |
| Không có tỷ giá phù hợp hoặc báo giá hết hạn | Lấy báo giá hợp lệ mới và yêu cầu khách hàng chấp thuận lại khi số tiền phải trả thay đổi. |
| Số dư khả dụng không đủ sau khi tính tỷ giá và phí | Không ghi nợ một phần nếu sản phẩm không cho phép; giải phóng khoản giữ tiền nếu đã tạo. |
| Giao dịch bị từ chối trước khi ghi sổ | Không để lại bút toán ghi nợ cuối cùng; giải phóng tiền đã giữ theo thời hạn quy định. |
| Giao dịch đã ghi sổ nhưng thanh toán thất bại | Thực hiện bút toán đảo hoặc hoàn trả có tham chiếu giao dịch gốc; xử lý phí và chênh lệch tỷ giá theo chính sách. |
| Giao dịch chỉ hoàn tất một phần | Xác định phần đã quyết toán, phần còn chờ và số tiền còn giữ; không báo toàn bộ giao dịch thành công nếu chưa đáp ứng điều kiện hoàn tất. |
| Số tiền giữa lệnh, bút toán và xác nhận thanh toán khác nhau | Đưa vào hàng đợi tra soát; đối chiếu số tiền, đồng tiền, tỷ giá, phí, ngày giá trị và tham chiếu. Không tự điều chỉnh số dư để ép khớp. |

Khi đảo giao dịch đã ghi sổ, phải tham chiếu bút toán gốc và xác định số tiền cần hoàn lại theo đồng tiền tài khoản. Không mặc nhiên dùng tỷ giá hiện tại để tính lại khoản tiền khách hàng đã bị trừ; nếu việc đảo tạo ra chênh lệch ngoại tệ, phần chênh lệch được xử lý theo quy tắc kế toán và sản phẩm. Phí được hoàn hay giữ lại cũng phải theo điều kiện đã công bố.

### Phân biệt gửi lại một lệnh và hai lệnh hợp lệ

Đây là điểm kiểm soát quan trọng để tránh trừ tiền hai lần hoặc chặn nhầm giao dịch hợp lệ.

- **Gửi lại cùng một lệnh:** khách hàng hoặc kênh giao dịch gửi lại do chưa nhận được phản hồi. Lệnh gửi lại phải giữ cùng mã tham chiếu/idempotency của yêu cầu ban đầu. Ngân hàng tra cứu kết quả của yêu cầu đó và trả lại trạng thái đã có; không tạo bút toán ghi nợ thứ hai.
- **Hai lệnh độc lập:** khách hàng chủ động tạo hai lệnh riêng, mỗi lệnh có mã tham chiếu riêng và vượt qua kiểm tra/phê duyệt riêng. Dù hai lệnh có cùng tài khoản nguồn, số tiền, đồng tiền và người thụ hưởng, cả hai vẫn là hai nghĩa vụ hợp lệ và được ghi nợ hai lần nếu đều đủ điều kiện.

Không dùng riêng tổ hợp số tiền, tài khoản và người thụ hưởng để kết luận một lệnh là trùng. Cần dựa vào định danh yêu cầu và lịch sử xử lý; các quy tắc phát hiện giao dịch đáng ngờ hoặc giới hạn tần suất là kiểm soát riêng, không được âm thầm thay thế quy tắc nhận diện lần gửi lại.

## 8. Tải cao, độ trễ và tính đúng của số dư

Khi lưu lượng giao dịch tăng cao, ngân hàng phải xác định mục tiêu độ trễ cho từng chặng như kiểm tra tài khoản, lấy tỷ giá, phê duyệt, giữ tiền, ghi sổ và nhận kết quả thanh toán. Mục tiêu nên được quy định bằng thời gian phản hồi và phân vị như p95/p99 theo từng loại giao dịch; không dùng một chỉ tiêu chung để che khuất chặng đang gây chậm. Thời gian chờ phản hồi của kênh khách hàng phải được phân biệt với thời gian hoàn tất thanh toán liên ngân hàng.

Tính đúng của số dư phải được giữ ngay cả khi nhiều lệnh cùng tác động đến một tài khoản:

- Việc kiểm tra số dư khả dụng, giữ tiền và ghi nợ phải tuân theo thứ tự xử lý nhất quán để hai giao dịch đồng thời không cùng sử dụng một phần số dư.
- Mỗi lệnh hợp lệ chỉ tạo một lần ghi nợ cho cùng một định danh yêu cầu; lệnh độc lập có định danh khác vẫn được xét và ghi nhận riêng.
- Số dư theo từng đồng tiền phải được cập nhật đúng đồng tiền tài khoản. Không cho phép một giao dịch quy đổi làm số dư ngoại tệ hoặc nội tệ bị cập nhật theo giá trị của đồng tiền khác.
- Bút toán ghi nợ, ghi có, phí và nghĩa vụ thanh toán phải liên kết được với cùng hồ sơ giao dịch; không hiển thị thành công trước khi điều kiện ghi nhận thành công đã được đáp ứng.
- Khi giao dịch đang chờ, số tiền giữ phải được phản ánh nhất quán trong số dư khả dụng và được giải phóng hoặc chuyển thành bút toán theo kết quả cuối cùng.

Các chỉ tiêu độ trễ không được đánh đổi bằng việc bỏ qua kiểm tra số dư, bỏ qua phê duyệt hoặc ghi nhận kết quả chưa được xác nhận. Nếu một chặng xử lý vượt thời gian chờ, trạng thái nghiệp vụ phải thể hiện rõ giao dịch đang chờ xác minh.

### Đối soát giao dịch chưa rõ kết quả

Ví dụ: ngân hàng đã gửi lệnh thanh toán USD sang hệ thống bên ngoài nhưng bị hết thời gian chờ trước khi nhận phản hồi. Kênh khách hàng không thể kết luận rằng giao dịch thất bại chỉ từ việc không nhận được phản hồi.

Quy trình xử lý cần thực hiện theo thứ tự:

1. Giữ trạng thái **đang chờ xác minh** và giữ nguyên mã tham chiếu của lệnh gốc.
2. Tra cứu trạng thái bằng mã tham chiếu tại sổ giao dịch nội bộ, tài khoản thanh toán/clearing và hệ thống thanh toán hoặc ngân hàng đối tác.
3. Đối chiếu số tiền, đồng tiền, tỷ giá, phí, ngày giá trị và trạng thái quyết toán. Phân biệt trường hợp bên ngoài đã nhận lệnh, đã quyết toán, từ chối hoặc chưa tìm thấy giao dịch.
4. Nếu đã quyết toán, hoàn tất cập nhật trạng thái và bút toán còn thiếu theo đúng kết quả. Nếu có bằng chứng chắc chắn giao dịch thất bại, giải phóng khoản giữ hoặc thực hiện hoàn trả theo trạng thái sổ sách.
5. Nếu chưa đủ bằng chứng, tiếp tục tra soát hoặc chuyển xử lý ngoại lệ; không gửi một lệnh mới với mã tham chiếu khác chỉ để thử lại.

Kết quả đối soát phải chỉ ra được giao dịch nào đã ghi nợ khách hàng, giao dịch nào đã được bên ngoài quyết toán và khoản chênh lệch đang nằm ở tài khoản trung gian nào. Không tự động tạo giao dịch bù trừ khi chưa xác định được kết quả của lệnh gốc, vì thao tác đó có thể làm phát sinh lần trừ tiền thứ hai.

## 9. Tiêu chí nghiệm thu nghiệp vụ

| Trường hợp kiểm tra | Kết quả mong đợi |
|---|---|
| Chuyển tiền cùng đồng tiền giữa tài khoản USD và người thụ hưởng USD | Số tiền gốc được ghi nợ/ghi có bằng USD; không phát sinh quy đổi tiền gốc. Phí, nếu khác USD, được xử lý theo quy tắc riêng. |
| Chuyển 1.000 USD từ tài khoản VND với tỷ giá 25.000 VND/USD và phí 50.000 VND | Tài khoản nguồn bị ghi nợ tổng 25.050.000 VND; hồ sơ vẫn lưu lệnh 1.000 USD, tỷ giá và phí; số tiền thụ hưởng được thể hiện bằng USD. |
| Báo giá hết hạn trước khi khách hàng chấp thuận | Không dùng báo giá hết hạn; lấy báo giá mới và yêu cầu chấp thuận lại nếu số tiền thay đổi. |
| Giao dịch ngoại tệ được tính vào hạn mức VND | Giá trị được quy đổi theo đúng tỷ giá, nguồn và thời điểm của chính sách hạn mức; cấp phê duyệt được xác định trên giá trị quy đổi. |
| Cùng một yêu cầu được gửi lại sau khi kênh bị timeout | Hệ thống trả trạng thái của yêu cầu gốc; không phát sinh thêm lần ghi nợ. |
| Hai lệnh riêng có cùng số tiền và người thụ hưởng | Mỗi lệnh được xử lý theo mã tham chiếu và phê duyệt riêng; cả hai được ghi nợ nếu đều hợp lệ. |
| Không nhận được phản hồi quyết toán từ bên ngoài | Giao dịch ở trạng thái chờ xác minh; ngân hàng tra cứu và đối soát theo mã gốc, không tự gửi lệnh mới để thay thế. |
| Lập báo cáo VND từ các tài khoản có số dư USD | Báo cáo dùng tỷ giá và ngày tỷ giá được quy định; số dư USD trên sổ phụ không bị thay đổi bởi bước quy đổi báo cáo. |
| Đảo giao dịch ngoại tệ đã ghi sổ | Bút toán đảo liên kết giao dịch gốc, hoàn lại đúng số tiền theo đồng tiền tài khoản và xử lý phí/chênh lệch theo chính sách. |

Một hồ sơ giao dịch được xem là đầy đủ khi người tra soát có thể trả lời được: khách hàng đã yêu cầu bao nhiêu và bằng đồng tiền nào; tài khoản nào bị ghi nợ hoặc được ghi có bao nhiêu; tỷ giá và phí nào đã áp dụng; giao dịch đã được phê duyệt, ghi sổ và quyết toán đến đâu; giá trị nào được dùng trong báo cáo; và mọi chênh lệch còn tồn tại đang được xử lý ở đâu.
