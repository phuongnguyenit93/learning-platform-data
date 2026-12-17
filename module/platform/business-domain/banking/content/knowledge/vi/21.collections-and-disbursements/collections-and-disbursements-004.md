# Thanh toán một phần hoặc nhiều lần cho cùng một nghĩa vụ

Trong nghiệp vụ thu hộ và chi hộ, một nghĩa vụ tài chính có thể được hoàn thành bằng một lần thanh toán hoặc nhiều lần thanh toán. Khách hàng có thể trả một phần hóa đơn, trả dần khoản vay theo lịch, hoặc thanh toán nhiều đợt cho cùng một khoản phải trả. Ở chiều chi hộ, ngân hàng có thể giải ngân/trả tiền theo nhiều đợt cho cùng một nghĩa vụ nếu hợp đồng, lệnh chi và điều kiện phê duyệt cho phép.

Điểm cốt lõi là theo dõi riêng **nghĩa vụ phải thu/phải trả** và **từng lần thanh toán**. Mã nghĩa vụ cho biết khoản tiền nào cần được thu hoặc chi; mã thanh toán cho biết một lần tiền thực sự được nộp, chuyển, ghi Nợ hoặc ghi Có. Một nghĩa vụ có thể có nhiều mã thanh toán hợp lệ. Ngược lại, một chỉ thị thanh toán bị gửi lại do timeout vẫn là cùng một lần thanh toán và không được ghi nhận hai lần.

Ví dụ, hóa đơn 12.000.000 đồng có thể được khách hàng trả 4.000.000 đồng, sau đó 3.000.000 đồng và cuối cùng 5.000.000 đồng. Ba lần trả có mã thanh toán riêng nhưng cùng tham chiếu một nghĩa vụ; số dư còn phải thu lần lượt là 8.000.000 đồng, 5.000.000 đồng và 0 đồng. Nếu lần trả 4.000.000 đồng bị gửi lại cùng mã yêu cầu do mất phản hồi, ngân hàng chỉ được phân bổ 4.000.000 đồng một lần.

Ở chiều chi hộ, nếu ngân hàng được ủy quyền chi 12.000.000 đồng thành ba đợt 4.000.000 đồng, mỗi đợt phải có điều kiện giải ngân, người nhận, chứng từ và xác nhận riêng. Sau mỗi đợt, nghĩa vụ phải trả giảm theo số tiền đã chi thành công; không được đánh dấu đã hoàn tất toàn bộ ngay khi đợt đầu tiên được thực hiện.

## 1. Phân biệt nghĩa vụ, kỳ đến hạn và lần thanh toán

| Khái niệm | Ý nghĩa nghiệp vụ | Ví dụ |
|---|---|---|
| Nghĩa vụ (obligation) | Khoản phải thu hoặc phải trả phát sinh từ hợp đồng, hóa đơn, khoản vay, lệnh chi hoặc thỏa thuận. | Hóa đơn dịch vụ 12.000.000 đồng. |
| Kỳ/đợt đến hạn (installment) | Phần nghĩa vụ có số tiền và ngày đến hạn riêng theo lịch. | Khoản vay trả 4.000.000 đồng mỗi tháng trong ba tháng. |
| Lần thanh toán (payment) | Một lần tiền được nộp, chuyển, thu hoặc chi để thực hiện một phần/toàn bộ nghĩa vụ. | Khách hàng chuyển 3.000.000 đồng ngày 10/06. |
| Phân bổ thanh toán (allocation) | Ghi nhận số tiền của một lần thanh toán vào nghĩa vụ hoặc thành phần cụ thể. | 3.000.000 đồng được phân bổ vào kỳ vay tháng 6. |
| Số dư còn phải thu/phải trả | Phần nghĩa vụ chưa được thanh toán hợp lệ sau khi trừ các khoản đã phân bổ và cộng điều chỉnh hợp lệ. | Còn phải thu 5.000.000 đồng. |
| Khoản tiền chưa phân bổ | Tiền đã nhận nhưng chưa xác định được nghĩa vụ hoặc chưa đủ điều kiện phân bổ. | Chuyển khoản không có mã hóa đơn, đang chờ tra cứu. |

Một nghĩa vụ có thể có một hoặc nhiều kỳ đến hạn; một kỳ đến hạn có thể được thanh toán bằng nhiều lần; một lần thanh toán cũng có thể được phân bổ cho nhiều nghĩa vụ nếu chỉ thị và chính sách cho phép. Các quan hệ này phải được lưu rõ để tránh ghi nhận cùng một khoản tiền vào nhiều nơi.

Không đồng nhất ngày khách hàng gửi lệnh với ngày nghĩa vụ được thanh toán. Nếu tiền mới được tiếp nhận nhưng chưa quyết toán, đang chờ đối chiếu hoặc chưa được phân bổ, trạng thái nghĩa vụ có thể vẫn là chờ thanh toán theo điều khoản sản phẩm. Ngày ghi nhận hoàn thành phải căn cứ quy tắc nhận tiền, ngày giá trị và bằng chứng quyết toán.

## 2. Các mô hình thanh toán một phần hoặc nhiều đợt

### 2.1. Một nghĩa vụ được trả thành nhiều lần không cố định lịch

Khách hàng chủ động thanh toán từng phần tùy khả năng, miễn là hợp đồng/chính sách cho phép. Mỗi lần thu làm giảm số dư còn phải thu. Cần xác định số tiền tối thiểu mỗi lần, ngày đến hạn, phí giao dịch và cách xử lý khoản còn thiếu.

### 2.2. Nghĩa vụ có lịch trả góp/định kỳ

Hợp đồng quy định nhiều kỳ đến hạn, mỗi kỳ có số tiền hoặc cấu phần gốc, lãi, phí riêng. Ngân hàng cần phân biệt:

- Thanh toán đủ một kỳ.
- Thanh toán thiếu một kỳ.
- Thanh toán nhiều kỳ cùng lúc.
- Thanh toán trước hạn cho kỳ tương lai.
- Thanh toán vượt tổng nghĩa vụ còn lại.

Không tự động phân bổ tiền thừa vào kỳ tương lai nếu hợp đồng yêu cầu chỉ thị riêng hoặc có quy tắc ưu tiên khác.

### 2.3. Một đợt thanh toán được chia thành nhiều lệnh chuyển

Khách hàng có thể dùng hai tài khoản hoặc hai kênh để chuyển các phần tiền khác nhau. Nếu đây là hai chỉ thị riêng, mỗi lệnh có mã thanh toán riêng nhưng cùng mã nghĩa vụ. Ngân hàng cần cộng số tiền đã phân bổ, kiểm tra tổng không vượt nghĩa vụ hoặc xử lý phần thừa theo chính sách.

### 2.4. Chi hộ theo nhiều đợt

Ngân hàng thực hiện chi tiền theo tiến độ, nghiệm thu hoặc điều kiện chứng từ. Mỗi đợt chi phải xác định số tiền được duyệt, số tiền thực chuyển, người nhận, tài khoản nhận, ngày chi và số dư nghĩa vụ còn phải trả. Nếu một đợt chỉ được chi một phần, phần chưa chi vẫn còn trong nghĩa vụ và phải được theo dõi.

### 2.5. Thu hộ hoặc chi hộ theo lô

Một lô có thể chứa nhiều nghĩa vụ hoặc nhiều người thụ hưởng. Không được dùng tổng lô để suy ra từng nghĩa vụ đã hoàn thành. Phải đối chiếu ở cấp từng mã nghĩa vụ và từng lần thanh toán/chi tiền, đồng thời kiểm tra tổng lô để phát hiện thiếu hoặc thừa.

## 3. Xác định số tiền còn phải thu hoặc phải trả

Với nghĩa vụ thu hộ, cách tính tổng quát:

**Còn phải thu = Số tiền nghĩa vụ gốc + khoản tăng hợp lệ - tổng thanh toán đã phân bổ hợp lệ - khoản giảm/miễn/điều chỉnh được duyệt.**

Với nghĩa vụ chi hộ:

**Còn phải chi = Số tiền được duyệt phải trả - tổng số tiền đã chi thành công - khoản giảm/hủy nghĩa vụ được duyệt.**

Các khoản đang chờ, bị từ chối, chưa quyết toán hoặc chưa xác định được nghĩa vụ không mặc nhiên được tính là đã thanh toán. Nếu chính sách cho phép ghi nhận ngày thanh toán theo ngày nhận tiền trước khi quyết toán, phải nêu rõ điều kiện và bằng chứng.

Ví dụ nghĩa vụ thu 12.000.000 đồng, không có lãi/phí:

| Sự kiện | Số tiền sự kiện | Đã phân bổ lũy kế | Còn phải thu |
|---|---:|---:|---:|
| Phát sinh nghĩa vụ | 12.000.000 | 0 | 12.000.000 |
| Thanh toán lần 1 | 4.000.000 | 4.000.000 | 8.000.000 |
| Thanh toán lần 2 | 3.000.000 | 7.000.000 | 5.000.000 |
| Thanh toán lần 3 | 5.000.000 | 12.000.000 | 0 |

Nếu lần 2 mới chỉ ở trạng thái chờ xác nhận, số đã phân bổ có thể vẫn là 4.000.000 đồng và còn phải thu là 8.000.000 đồng cho đến khi đáp ứng điều kiện ghi nhận. Không giảm số dư nghĩa vụ chỉ dựa trên ảnh chụp lệnh chuyển hoặc thông báo từ phía người trả nếu tiền chưa được xác nhận theo quy tắc.

## 4. Quy tắc phân bổ tiền thu vào nghĩa vụ

Khi nhận được một khoản thanh toán, ngân hàng cần xác định tiền được phân bổ vào khoản nào và thành phần nào. Quy tắc phụ thuộc hợp đồng, sản phẩm, chỉ thị của khách hàng và quy định áp dụng; không có thứ tự phân bổ duy nhất cho mọi loại nghĩa vụ.

### 4.1. Phân bổ theo mã nghĩa vụ

Mã hóa đơn, mã hợp đồng vay, mã khoản phải thu hoặc mã yêu cầu thanh toán giúp liên kết khoản tiền với nghĩa vụ. Nếu mã không có hoặc không hợp lệ, khoản tiền cần được đưa vào trạng thái chờ phân bổ, tra cứu theo thông tin người trả/số tiền/ngày và yêu cầu bổ sung khi cần. Không tự gán cho nghĩa vụ có số tiền gần giống nhất.

### 4.2. Phân bổ theo thành phần

Một nghĩa vụ có thể gồm gốc, lãi, phí, phạt chậm trả, thuế hoặc khoản thu khác. Ngân hàng phải áp dụng đúng thứ tự phân bổ đã được quy định. Ví dụ khoản vay có thể quy định thu phí đến hạn, lãi quá hạn, lãi trong hạn rồi mới giảm gốc; sản phẩm khác có thể có thứ tự khác.

Ví dụ khách hàng nộp 3.000.000 đồng cho khoản vay, tại thời điểm nhận còn:

| Thành phần | Số còn phải trả trước khi thu |
|---|---:|
| Phí đến hạn | 100.000 |
| Lãi đến hạn | 400.000 |
| Gốc đến hạn | 3.000.000 |
| **Tổng** | **3.500.000** |

Nếu điều khoản giả định quy định thu phí trước, lãi sau, rồi đến gốc, khoản 3.000.000 đồng được phân bổ: phí 100.000 đồng, lãi 400.000 đồng và gốc 2.500.000 đồng. Sau thanh toán, gốc còn phải trả giảm 2.500.000 đồng; phần gốc đến hạn chưa trả là 500.000 đồng. Không được ghi giảm gốc đủ 3.000.000 đồng trong khi phí và lãi vẫn còn chưa thu.

### 4.3. Phân bổ theo kỳ đến hạn

Nếu có nhiều kỳ quá hạn, ngân hàng cần xác định kỳ nào được thu trước: kỳ cũ nhất, kỳ do khách hàng chỉ định, kỳ hiện tại hay quy tắc khác theo hợp đồng. Cần lưu số tiền được phân bổ cho từng kỳ. Không dùng tổng số tiền thu để tự kết luận kỳ nào đã tất toán.

### 4.4. Khoản thanh toán không đủ một kỳ

Nếu khách hàng trả ít hơn số tiền tối thiểu hoặc số tiền đến hạn, hệ thống phải ghi nhận phần đã trả, số dư còn thiếu và trạng thái kỳ theo điều khoản. Kỳ có thể vẫn ở trạng thái chưa hoàn thành/quá hạn. Phí phạt hoặc lãi chậm trả chỉ được tính theo điều khoản và quy định, không tự động áp dụng chỉ vì có khoản trả một phần.

## 5. Khoản thanh toán nhiều lần cho cùng nghĩa vụ

Mỗi lần thanh toán hợp lệ cần có mã thanh toán riêng và liên kết với cùng mã nghĩa vụ. Ngân hàng lưu ít nhất:

- Mã nghĩa vụ và kỳ đến hạn liên quan.
- Mã thanh toán/mã yêu cầu, khóa nhận diện và mã tham chiếu bên ngoài.
- Người trả, tài khoản nguồn, kênh, ngày giờ và đồng tiền.
- Số tiền yêu cầu, số tiền thực nhận và phí/thuế.
- Số tiền đã phân bổ vào từng thành phần/kỳ.
- Số tiền chưa phân bổ hoặc được hoàn trả.
- Trạng thái tiếp nhận, giữ tiền, quyết toán, phân bổ, hoàn/đảo.
- Số dư nghĩa vụ trước và sau lần thanh toán.

Ví dụ hóa đơn 12.000.000 đồng được trả ba lần 4.000.000, 3.000.000 và 5.000.000 đồng. Cả ba lần có mã thanh toán khác nhau, nhưng cùng mã hóa đơn. Mỗi lần là một giao dịch tài chính riêng, không phải retry.

Nếu khách hàng gửi lại cùng một chỉ thị thanh toán 4.000.000 đồng do timeout, lần gửi lại phải dùng cùng khóa nhận diện và trả về cùng mã thanh toán. Không tạo lần thu thứ hai. Nếu khách hàng chủ động tạo một lệnh mới 4.000.000 đồng để trả tiếp nghĩa vụ, lệnh mới có khóa khác và được ghi nhận là lần thanh toán thứ hai.

## 6. Phân biệt retry với nhiều lần thanh toán hợp lệ

Đây là kiểm soát quan trọng trong thu hộ và chi hộ. Mã nghĩa vụ không phải khóa chống trùng của từng lần thanh toán. Nếu dùng mã nghĩa vụ để loại trùng, hệ thống có thể từ chối các khoản trả từng phần hợp lệ. Nếu không có khóa riêng cho lần thanh toán, hệ thống có thể ghi nhận một lệnh bị gửi lại thành hai khoản thu.

| Tiêu chí | Retry cùng một lần thanh toán | Nhiều lần thanh toán hợp lệ cho cùng nghĩa vụ |
|---|---|---|
| Mã nghĩa vụ | Giống nhau. | Giống nhau. |
| Mã thanh toán/khóa nhận diện | Giống nhau. | Khác nhau cho từng lần trả. |
| Chỉ thị khách hàng | Một chỉ thị bị gửi lại. | Nhiều chỉ thị được khách hàng xác nhận riêng. |
| Số tiền | Thường giống nhau vì cùng nội dung chỉ thị. | Có thể khác nhau hoặc giống nhau. |
| Ghi nhận tiền | Một lần. | Mỗi khoản thực nhận hợp lệ được ghi nhận một lần. |
| Phân bổ nghĩa vụ | Một lần phân bổ. | Cộng dồn các khoản đã phân bổ theo quy tắc. |
| Phí | Không thu trùng do retry. | Có thể thu theo từng lần thanh toán nếu biểu phí cho phép. |
| Số dư còn phải thu | Chỉ giảm theo một lần thanh toán. | Giảm dần theo tổng các lần thanh toán hợp lệ. |

Ví dụ, hóa đơn 8.000.000 đồng. Khách hàng thanh toán 2.000.000 đồng bằng mã P-001 và sau đó 3.000.000 đồng bằng mã P-002. Đây là hai lần trả hợp lệ, số dư còn 3.000.000 đồng. Nếu P-002 được gửi lại ba lần cùng khóa do timeout, số dư vẫn còn 3.000.000 đồng, không phải âm 6.000.000 đồng.

Không gộp hai lần thanh toán độc lập chỉ vì cùng mã hóa đơn và cùng số tiền. Cũng không phân bổ một lần thanh toán hai lần chỉ vì nhận được nhiều thông điệp xác nhận.

## 7. Xử lý khoản thu thiếu, thừa và không xác định được nghĩa vụ

### 7.1. Thu thiếu so với nghĩa vụ

Khi tiền nhận thấp hơn số tiền đến hạn, ngân hàng ghi nhận số tiền thực nhận và phân bổ theo thứ tự quy định. Số dư còn thiếu tiếp tục được theo dõi. Hệ thống cần hiển thị số đã trả, số còn thiếu, ngày đến hạn, trạng thái quá hạn nếu có và khoản lãi/phí phát sinh hợp lệ.

### 7.2. Thu đúng số tiền còn phải thu

Khi số tiền được phân bổ bằng đúng số dư nghĩa vụ còn lại, nghĩa vụ chuyển sang trạng thái đã thanh toán/đã tất toán theo điều kiện sản phẩm. Nếu còn khoản phí, lãi hoặc nghĩa vụ phụ chưa đến hạn, cần phân biệt trạng thái của phần nghĩa vụ chính và toàn bộ hợp đồng.

### 7.3. Thu thừa

Nếu số tiền nhận lớn hơn số dư còn phải thu, ngân hàng phải xác định cách xử lý phần thừa:

- Giữ thành khoản tiền chưa phân bổ/chờ hoàn.
- Phân bổ vào kỳ tiếp theo nếu hợp đồng và chỉ thị cho phép.
- Chuyển thành số dư có của khách hàng/người trả.
- Hoàn trả về tài khoản nguồn theo quy trình và căn cứ hợp lệ.

Không tự động dùng khoản thừa để thanh toán nghĩa vụ khác hoặc trả cho người khác nếu không có quyền/chỉ thị. Nếu hoàn, cần xác minh người nhận hoàn, đồng tiền, phí hoàn và trạng thái giao dịch gốc.

### 7.4. Không xác định được mã nghĩa vụ

Khoản tiền đã nhận nhưng thiếu mã hóa đơn/hợp đồng hoặc có nhiều nghĩa vụ phù hợp phải được theo dõi ở tài khoản chờ phân bổ. Ngân hàng tra cứu theo thông tin người trả, nội dung, số tiền, ngày, đơn vị thu hộ và yêu cầu xác nhận. Không ghi giảm một khoản phải thu bất kỳ chỉ để làm khớp tổng tiền.

### 7.5. Giao dịch bị trả lại sau khi đã phân bổ

Nếu khoản thanh toán bị trả lại hoặc bị đảo sau khi đã giảm nghĩa vụ, phải hoàn nguyên phần phân bổ tương ứng theo bút toán có liên kết. Số dư còn phải thu tăng lại theo số tiền được đảo; kỳ đến hạn có thể trở lại trạng thái chưa hoàn thành/quá hạn theo ngày hiệu lực và điều khoản. Không xóa lịch sử lần thu ban đầu.

## 8. Quy tắc xử lý thanh toán nhiều kỳ và trả trước

Đối với khoản vay hoặc hợp đồng có lịch trả góp, ngân hàng cần theo dõi từng kỳ:

| Kỳ | Ngày đến hạn | Gốc | Lãi | Phí/khác | Tổng đến hạn |
|---|---|---:|---:|---:|---:|
| 1 | 05/07 | 3.000.000 | 500.000 | 0 | 3.500.000 |
| 2 | 05/08 | 3.100.000 | 400.000 | 0 | 3.500.000 |
| 3 | 05/09 | 3.200.000 | 300.000 | 0 | 3.500.000 |

Nếu khách hàng thanh toán 4.000.000 đồng vào ngày 05/07, ngân hàng phải áp dụng thứ tự phân bổ theo hợp đồng. Nếu kỳ 1 được thanh toán đủ 3.500.000 đồng và 500.000 đồng còn lại được phép phân bổ trước vào kỳ 2, kỳ 2 còn 3.000.000 đồng. Nếu không được phép trả trước kỳ 2, 500.000 đồng phải được theo dõi riêng hoặc xử lý theo chỉ thị.

Nếu khách hàng trả 2.000.000 đồng cho kỳ 1, số còn thiếu của kỳ đó là 1.500.000 đồng nếu phân bổ theo giả định tổng kỳ. Nếu thứ tự phân bổ là phí/lãi trước rồi gốc, số gốc đã giảm có thể thấp hơn 2.000.000 đồng. Trạng thái kỳ phải dựa trên phần nghĩa vụ đến hạn còn lại chứ không chỉ dựa vào tổng tiền đã nộp.

Trả trước hạn cần phân biệt với trả một phần của kỳ đang đến hạn. Trả trước có thể làm giảm gốc, giảm kỳ tương lai hoặc giảm thời hạn vay tùy sản phẩm và lựa chọn hợp lệ của khách hàng. Có thể phát sinh phí trả nợ trước hạn; ngân hàng phải tính theo điều khoản và thông báo trước khi xác nhận.

## 9. Thanh toán một phần trong nghiệp vụ chi hộ

Ở chiều chi hộ, ngân hàng nhận lệnh thanh toán thay mặt tổ chức/người có nghĩa vụ trả tiền. Một nghĩa vụ phải trả có thể được chi thành nhiều đợt nếu có thỏa thuận hoặc phê duyệt. Ngân hàng phải phân biệt số tiền được duyệt, số tiền đã chuyển thành công, số tiền đang chờ và số tiền còn phải chi.

Ví dụ doanh nghiệp có nghĩa vụ trả nhà cung cấp 12.000.000 đồng, được phê duyệt chi thành ba đợt 4.000.000 đồng:

| Sự kiện | Số tiền chi thành công lũy kế | Còn phải chi |
|---|---:|---:|
| Phê duyệt nghĩa vụ | 0 | 12.000.000 |
| Đợt 1 ghi Có người nhận | 4.000.000 | 8.000.000 |
| Đợt 2 ghi Có người nhận | 8.000.000 | 4.000.000 |
| Đợt 3 ghi Có người nhận | 12.000.000 | 0 |

Nếu ngân hàng đã gửi lệnh đợt 2 nhưng chưa nhận xác nhận cuối, không được tự động gửi lệnh mới bằng mã khác. Phải tra cứu lệnh đợt 2 để xác định đã ghi Có chưa. Nếu đợt 2 bị từ chối và tiền quay về, nghĩa vụ còn phải chi vẫn là 8.000.000 đồng cho đến khi khoản chi được thực hiện lại hợp lệ.

### 9.1. Điều kiện cho phép chi một phần

- Hợp đồng/lệnh chi cho phép thanh toán theo đợt hoặc có phê duyệt sửa đổi.
- Có số tiền và điều kiện riêng cho từng đợt.
- Người nhận, tài khoản nhận và đồng tiền được xác định.
- Có chứng từ nghiệm thu/đề nghị thanh toán nếu thuộc điều kiện.
- Tổng các đợt không vượt số tiền nghĩa vụ đã duyệt, trừ phần điều chỉnh được phê duyệt.
- Có quy tắc xử lý đợt bị từ chối, trả lại, hủy hoặc chưa rõ kết quả.

Không tự chia một lệnh chi bắt buộc thanh toán toàn bộ thành nhiều khoản nếu hợp đồng hoặc cơ quan phê duyệt không cho phép.

## 10. Bút toán minh họa cho thu hộ và chi hộ

Tên tài khoản kế toán cụ thể phụ thuộc ngân hàng và mô hình cung cấp dịch vụ. Các bút toán sau minh họa nguyên tắc ghi nhận, không thay thế hệ thống tài khoản thực tế.

### 10.1. Ngân hàng thu hộ cho đơn vị cung cấp dịch vụ

Khách hàng nộp 4.000.000 đồng cho hóa đơn 12.000.000 đồng. Ngân hàng đóng vai trò thu hộ; số tiền thu được chưa chuyển ngay cho đơn vị thụ hưởng.

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền mặt/tiền gửi thanh toán nhận được | 4.000.000 |  |
| Phải trả đơn vị thu hộ |  | 4.000.000 |

Số dư nghĩa vụ hóa đơn còn phải thu giảm 4.000.000 đồng trên hệ thống quản lý nghĩa vụ của đơn vị thu hộ. Ngân hàng ghi nhận khoản phải trả đơn vị thu hộ 4.000.000 đồng. Nếu ngân hàng chỉ là đại lý thu hộ, không ghi nhận 4.000.000 đồng là doanh thu của ngân hàng.

Khi ngân hàng chuyển tiền cho đơn vị thu hộ:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Phải trả đơn vị thu hộ | 4.000.000 |  |
| Tiền gửi thanh toán/Nostro |  | 4.000.000 |

Nếu còn hai lần thu sau, mỗi lần tạo thêm khoản phải trả và bút toán riêng. Đối soát phải khớp tổng tiền nhận, tổng tiền chuyển và số dư còn phải chuyển cho đơn vị thu hộ.

### 10.2. Ngân hàng là bên cho vay và nhận khoản trả một phần

Giả sử khách hàng trả 3.000.000 đồng; theo điều khoản giả định, 100.000 đồng phí, 400.000 đồng lãi và 2.500.000 đồng gốc:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán của khách hàng | 3.000.000 |  |
| Phải thu phí |  | 100.000 |
| Thu lãi cho vay/phải thu lãi |  | 400.000 |
| Dư nợ gốc cho vay |  | 2.500.000 |

Dư nợ gốc giảm 2.500.000 đồng; phần gốc đến hạn còn thiếu tiếp tục được theo dõi. Nếu lãi đã được ghi nhận phải thu trước đó, khi thu tiền cần tất toán khoản phải thu lãi tương ứng, không ghi nhận thu nhập lãi lần hai.

### 10.3. Ngân hàng chi hộ theo một đợt

Ngân hàng được ủy quyền chi 4.000.000 đồng từ nguồn tiền khách hàng tổ chức đã nộp:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Phải trả người thụ hưởng/đơn vị nhận chi | 4.000.000 |  |
| Tiền gửi thanh toán/Nostro |  | 4.000.000 |

Nghĩa vụ phải trả giảm 4.000.000 đồng sau khi có bằng chứng thanh toán thành công theo quy tắc. Nếu lệnh mới chỉ gửi đi hoặc chưa rõ kết quả, khoản phải trả chưa được kết luận đã thanh toán cuối cùng.

## 11. Phí, lãi và khoản phạt khi trả một phần

Thanh toán một phần có thể ảnh hưởng đến phí, lãi và phạt. Ngân hàng cần xác định rõ cơ sở tính và thời điểm:

- Phí thu theo từng lần thanh toán hay theo tổng nghĩa vụ.
- Phí cố định hay theo tỷ lệ trên số tiền thực thu/thực chi.
- Có mức phí tối thiểu/tối đa không.
- Lãi tính trên dư nợ gốc còn lại hay số dư khác theo hợp đồng.
- Lãi chậm trả tính trên phần đến hạn chưa trả hay toàn bộ dư nợ.
- Khoản phạt có phát sinh khi trả thiếu một phần không và bắt đầu từ ngày nào.
- Khoản thanh toán một phần được phân bổ vào phí/lãi trước hay gốc trước.

Ví dụ khách hàng có khoản gốc đến hạn 5.000.000 đồng, lãi đến hạn 500.000 đồng. Khách hàng nộp 3.000.000 đồng. Nếu thứ tự phân bổ là lãi trước rồi gốc, 500.000 đồng được phân bổ cho lãi và 2.500.000 đồng cho gốc; gốc đến hạn còn thiếu 2.500.000 đồng. Nếu hợp đồng quy định thứ tự khác, kết quả phân bổ khác. Không tự đặt thứ tự phân bổ trong lúc xử lý giao dịch.

Phí giao dịch do ngân hàng thu phải được tách khỏi phí/phạt thuộc nghĩa vụ của chủ nợ. Nếu ngân hàng thu hộ cho đơn vị khác, ngân hàng cần biết khoản nào là tiền của đơn vị thu hộ, khoản nào là phí dịch vụ của ngân hàng và khoản nào là thuế.

## 12. Ngày thanh toán, ngày hạch toán và ngày giá trị

Khi thanh toán nhiều lần, từng lần có thể phát sinh vào ngày khác nhau và có ngày hạch toán/ngày giá trị khác nhau. Cần lưu:

- Ngày khách hàng lập và xác nhận lệnh.
- Ngày ngân hàng tiếp nhận tiền hoặc ghi Nợ.
- Ngày tiền được quyết toán/khả dụng theo kênh.
- Ngày hạch toán vào sổ phụ/sổ cái.
- Ngày giá trị dùng để tính lãi hoặc xác định hoàn thành nghĩa vụ.
- Ngày phân bổ khoản tiền vào kỳ/nghĩa vụ.

Ví dụ kỳ đến hạn ngày 05/08, khách hàng gửi lệnh ngày 05/08 sau cut-off và tiền được quyết toán ngày 06/08. Ngày thanh toán nghĩa vụ phụ thuộc điều khoản về thời điểm nhận tiền và kênh thanh toán; không mặc định dùng ngày khách hàng nhấn nút hoặc ngày ngân hàng xử lý nội bộ. Điều khoản cần xác định rõ để tính lãi chậm trả, trạng thái quá hạn và phí.

Với chi hộ, ngày gửi lệnh không phải lúc nào cũng là ngày người thụ hưởng nhận được tiền. Nghĩa vụ chỉ được đánh dấu đã chi theo bằng chứng ghi Có/ quyết toán hoặc quy tắc ghi nhận được thỏa thuận.

## 13. Hủy, đảo, hoàn và điều chỉnh khoản thanh toán

### 13.1. Hủy trước khi ghi nhận tiền

Nếu lệnh thu/chi chưa tạo bút toán và chưa phát sinh nghĩa vụ thanh toán, có thể hủy theo quy tắc. Nếu đã giữ tiền, cần giải phóng khoản giữ đúng một lần.

### 13.2. Đảo khoản thu sau khi đã phân bổ

Nếu khoản thu bị trả lại hoặc ghi nhận sai, ngân hàng tạo bút toán đảo/điều chỉnh liên kết với khoản thanh toán gốc. Số dư còn phải thu tăng lại theo số tiền được đảo. Không xóa lịch sử khoản thu ban đầu hoặc giữ nghĩa vụ ở trạng thái đã tất toán nếu tiền đã bị trả lại.

### 13.3. Hoàn khoản thu thừa

Nếu khách hàng trả thừa, ngân hàng kiểm tra phần thừa chưa phân bổ và quyền hoàn. Hoàn tiền cần có người nhận, tài khoản, đồng tiền, số tiền, phí hoàn và phê duyệt phù hợp. Nếu phần thừa đã được phân bổ vào kỳ khác theo chỉ thị hợp lệ, không hoàn tự động.

### 13.4. Lệnh chi bị từ chối hoặc trả lại

Nếu lệnh chi bị từ chối, khoản tiền chưa được xem là đã chi cho người thụ hưởng. Ngân hàng phải theo dõi tiền quay về, phí bị khấu trừ và trạng thái nghĩa vụ còn phải trả. Khi tiền được hoàn về nguồn, khôi phục nghĩa vụ phải chi theo bút toán và trạng thái phù hợp.

### 13.5. Sửa phân bổ

Nếu khoản tiền đã nhận đúng nhưng được gán nhầm hóa đơn/kỳ, cần điều chỉnh phân bổ: giảm số đã phân bổ sai, tăng số đã phân bổ đúng, giữ nguyên tổng tiền thực nhận và lưu lý do/phê duyệt. Không tạo thêm giao dịch tiền mới cho một thao tác chuyển phân bổ nội bộ.

## 14. Xử lý khoản thanh toán chưa rõ kết quả

Khi khách hàng đã chuyển tiền nhưng ngân hàng chưa nhận xác nhận, hoặc ngân hàng đã gửi lệnh chi nhưng chưa biết người nhận có nhận tiền không, cần giữ riêng trạng thái tiền và trạng thái nghĩa vụ.

Các nguyên tắc:

- Tra cứu bằng mã thanh toán và mã nghĩa vụ trước khi yêu cầu gửi lại.
- Không giảm số dư nghĩa vụ hai lần cho cùng một khoản tiền.
- Không coi khoản thu đang chờ là đã thanh toán nếu chưa đạt điều kiện ghi nhận.
- Không coi khoản chi đã gửi là đã chi thành công nếu chưa có bằng chứng phù hợp.
- Không hoàn tiền hoặc giải phóng khoản giữ khi chưa xác định giao dịch gốc đã thất bại/hủy.
- Nếu đã ghi Nợ khách hàng nhưng chưa rõ kết quả, theo dõi khoản phải trả/đang chuyển và đối chiếu hệ thống thanh toán.
- Nếu tiền đã về nhưng chưa xác định nghĩa vụ, theo dõi khoản chờ phân bổ, không gán tùy tiện.

Trạng thái chưa rõ cần có mã giao dịch, mã nghĩa vụ, số tiền/đồng tiền, trạng thái tài khoản, khoản giữ, bút toán đã ghi, mã tham chiếu, bên đang xử lý và thời hạn tra soát.

## 15. Đối soát thu hộ/chi hộ khi thanh toán nhiều lần

Đối soát phải thực hiện ở cả cấp nghĩa vụ và cấp lần thanh toán. Tổng tiền theo nghĩa vụ phải khớp tổng các khoản thanh toán đã phân bổ, khoản còn phải thu/phải trả và các điều chỉnh hợp lệ.

| Nhóm đối chiếu | Nội dung cần khớp |
|---|---|
| Nghĩa vụ | Mã nghĩa vụ, chủ thể, số tiền gốc, ngày đến hạn, lịch kỳ và trạng thái. |
| Từng kỳ | Số tiền gốc/lãi/phí đến hạn, số đã phân bổ, số còn thiếu và trạng thái quá hạn. |
| Lần thanh toán | Mã thanh toán, khóa nhận diện, số tiền, đồng tiền, ngày giờ, kênh và trạng thái. |
| Phân bổ | Số tiền phân bổ vào từng nghĩa vụ/kỳ/thành phần; số chưa phân bổ và số thừa. |
| Sổ phụ khách hàng | Ghi Nợ/Ghi Có, phí, ngày hạch toán, ngày giá trị và số dư sau giao dịch. |
| Sổ cái/tài khoản trung gian | Tiền thực nhận/chi, phải trả đơn vị thu hộ, phải thu/phải trả và phí ngân hàng. |
| Đơn vị thu hộ/chi hộ | Bảng kê theo mã nghĩa vụ, số đã thu/đã chi, số phải chuyển và xác nhận của đối tác. |
| Hoàn/đảo | Mã giao dịch gốc, mã hoàn/đảo, số tiền, lý do, phê duyệt và số dư nghĩa vụ sau điều chỉnh. |

Các sai lệch thường gặp:

- Một lần thanh toán được phân bổ hai lần do retry: kiểm tra khóa nhận diện/mã thanh toán và đảo phần phân bổ trùng.
- Hai lần thanh toán hợp lệ bị coi là trùng vì cùng mã nghĩa vụ: khôi phục từng khoản theo mã thanh toán riêng.
- Tổng thu đã khớp tiền ngân hàng nhưng chưa khớp nghĩa vụ: kiểm tra khoản chưa phân bổ, sai mã hóa đơn hoặc kỳ.
- Đã thu đủ tiền nhưng nghĩa vụ chưa tất toán: kiểm tra thứ tự phân bổ, phí/lãi còn lại và điều chỉnh trạng thái.
- Nghĩa vụ đã tất toán nhưng vẫn nhận thêm tiền: xác định khoản thừa, kỳ tương lai hoặc giao dịch trùng.
- Chi hộ đã gửi lệnh nhưng chưa có xác nhận ghi Có: không giảm nghĩa vụ phải trả cuối cùng nếu quy tắc yêu cầu bằng chứng quyết toán.
- Đợt chi bị trả lại nhưng nghĩa vụ vẫn ở trạng thái đã chi: khôi phục số dư phải trả và theo dõi tiền quay về.
- Tổng lô đúng nhưng từng mã nghĩa vụ sai: đối chiếu cấp chi tiết, không chỉ dựa trên tổng lô.

Mọi ngoại lệ phải có tuổi tồn đọng, số tiền, đồng tiền, mã nghĩa vụ, mã thanh toán, trạng thái, nguyên nhân, người phụ trách và hạn xử lý. Không đóng đối soát chỉ vì tổng tiền của lô bằng tổng tiền ngân hàng nếu phân bổ theo từng nghĩa vụ còn sai.

## 16. Yêu cầu khi tải giao dịch cao

Trong các kỳ thu phí, trả lương, thu học phí, thu nợ hoặc chi trả theo lô, nhiều khoản thanh toán có thể cùng tham chiếu một nghĩa vụ hoặc cùng sử dụng một tài khoản nguồn. Tải cao không được làm ghi nhận trùng một lần thanh toán, bỏ sót một lần thanh toán hợp lệ hoặc làm sai số dư nghĩa vụ.

**Độ trễ:** đo riêng thời gian tiếp nhận tiền, nhận diện mã thanh toán, phân bổ vào nghĩa vụ, cập nhật số dư còn phải thu/phải trả và phản hồi trạng thái. Có thể đặt mục tiêu tham khảo p95 trong 2 giây và p99 trong 5 giây cho tra cứu và phân bổ nội bộ sau khi có đủ dữ liệu; đối soát lô lớn và quyết toán bên ngoài có SLA riêng. Ngưỡng chính thức cần được thống nhất theo kênh, số lượng giao dịch và sản phẩm.

**Tính đúng số dư nghĩa vụ:** mỗi khoản thanh toán chỉ được phân bổ một lần; nhiều khoản thanh toán độc lập cùng mã nghĩa vụ phải được cộng dồn đúng. Tổng đã phân bổ không vượt số tiền nghĩa vụ và các khoản tăng được duyệt, trừ trường hợp phần thừa được ghi nhận riêng.

**Tính đúng số dư tài khoản:** khoản thu/chi phải khớp với bút toán sổ phụ và sổ cái. Khi nhiều lệnh cùng ghi Nợ một tài khoản hoặc cùng ghi Có một tài khoản, tổng nghĩa vụ phải được kiểm tra cộng dồn; không dùng số dư cũ cho nhiều lệnh độc lập rồi gây vượt số dư/hạn mức.

**Tính đúng phí/lãi:** phí theo từng lần và lãi theo số dư còn lại phải tính đúng thời điểm. Retry không tạo thêm phí; nhiều lần thanh toán hợp lệ có thể phát sinh phí riêng theo biểu phí. Lãi/phạt phải tính trên phần nghĩa vụ còn thiếu theo hợp đồng.

**Giao dịch chưa rõ kết quả:** khi timeout sau khi nhận tiền hoặc gửi lệnh chi, tra cứu cùng mã thanh toán trước khi thử lại. Không tạo lần thu/chi mới và không giảm nghĩa vụ lần hai. Nếu tiền đã nhận nhưng chưa phân bổ, giữ trong khoản chờ; nếu lệnh chi chưa có xác nhận, giữ trạng thái đang chuyển.

**Đối soát sau tải cao:** tổng hợp nghĩa vụ đã tất toán, nghĩa vụ còn thiếu, khoản thu thừa, khoản chờ phân bổ, khoản chi chờ xác nhận, giao dịch trả lại và các khóa có nhiều lần gửi. Đối chiếu từng mã thanh toán với mã nghĩa vụ và sổ cái; mọi ngoại lệ có người xử lý và thời hạn.

## 17. Ví dụ tổng hợp: hóa đơn được thanh toán ba lần

Đơn vị cung cấp dịch vụ ủy quyền ngân hàng thu hộ hóa đơn H-2025-081 có giá trị 12.000.000 đồng, đến hạn ngày 30/08. Không có lãi, phí phạt hoặc chiết khấu trong ví dụ. Khách hàng được phép thanh toán nhiều lần trước ngày đến hạn.

1. **Tạo nghĩa vụ:** hệ thống ghi nhận hóa đơn 12.000.000 đồng, số đã thu 0 đồng, còn phải thu 12.000.000 đồng.
2. **Lần thu thứ nhất:** khách hàng nộp 4.000.000 đồng bằng mã thanh toán P-001. Ngân hàng nhận tiền, xác định đúng hóa đơn và phân bổ 4.000.000 đồng; còn phải thu 8.000.000 đồng.
3. **Retry lần thu thứ nhất:** ứng dụng gửi lại P-001 do timeout. Ngân hàng trả trạng thái giao dịch cũ; không phân bổ thêm. Số đã thu vẫn 4.000.000 đồng.
4. **Lần thu thứ hai:** khách hàng chủ động thanh toán 3.000.000 đồng bằng mã P-002. Đây là lần thanh toán độc lập; tổng đã thu 7.000.000 đồng, còn phải thu 5.000.000 đồng.
5. **Lần thu thứ ba:** khách hàng thanh toán 5.000.000 đồng bằng mã P-003. Tổng đã thu đạt 12.000.000 đồng; nghĩa vụ chuyển sang đã thanh toán sau khi tiền đáp ứng điều kiện ghi nhận.
6. **Chuyển tiền cho đơn vị thu hộ:** ngân hàng tổng hợp ba khoản thu, chuyển số tiền phải trả cho đơn vị theo lịch thỏa thuận và đối chiếu từng mã thanh toán với hóa đơn H-2025-081.
7. **Đối soát:** tổng các lần thu hợp lệ bằng 12.000.000 đồng; không tính retry P-001 lần hai; khoản phải trả đơn vị thu hộ và số dư nghĩa vụ bằng 0 sau khi chuyển/ghi nhận đúng.

Nếu khách hàng gửi thêm một khoản 1.000.000 đồng sau khi hóa đơn đã thanh toán đủ, ngân hàng không tự gán khoản này vào hóa đơn H-2025-081. Cần xác định đó là khoản thừa, thanh toán cho kỳ khác hay một giao dịch gửi nhầm; xử lý theo chỉ thị và chính sách hoàn/phân bổ.

## 18. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| COL-DIS-004-01 | Tạo nghĩa vụ thu hộ 12.000.000 đồng. | Lưu mã nghĩa vụ, chủ thể, số tiền, ngày đến hạn và số dư còn phải thu ban đầu 12.000.000 đồng. |
| COL-DIS-004-02 | Khách hàng thanh toán một phần 4.000.000 đồng. | Ghi nhận một mã thanh toán, phân bổ 4.000.000 đồng một lần; còn phải thu 8.000.000 đồng. |
| COL-DIS-004-03 | Cùng lần thanh toán được gửi lại nhiều lần do timeout. | Trả cùng mã thanh toán/trạng thái; không ghi nhận tiền hoặc phân bổ nghĩa vụ lần hai. |
| COL-DIS-004-04 | Khách hàng thanh toán thêm 3.000.000 đồng bằng chỉ thị mới cho cùng nghĩa vụ. | Ghi nhận lần thanh toán độc lập; tổng đã phân bổ 7.000.000 đồng; còn phải thu 5.000.000 đồng. |
| COL-DIS-004-05 | Hai lần thanh toán độc lập có cùng số tiền và cùng mã nghĩa vụ. | Cả hai được ghi nhận riêng nếu có mã thanh toán/chỉ thị riêng và tiền thực nhận hợp lệ. |
| COL-DIS-004-06 | Thanh toán nhiều lần đạt đúng tổng nghĩa vụ. | Tổng phân bổ bằng số phải thu; nghĩa vụ được tất toán theo điều kiện và không còn số dư thiếu. |
| COL-DIS-004-07 | Khoản thu thấp hơn số tiền tối thiểu/kỳ đến hạn. | Ghi nhận phần thực thu; số thiếu và trạng thái kỳ được tính theo hợp đồng; không tự tất toán kỳ. |
| COL-DIS-004-08 | Khoản thu có phân bổ vào phí, lãi và gốc. | Phân bổ đúng thứ tự theo hợp đồng; số dư từng thành phần và dư nợ gốc cập nhật chính xác. |
| COL-DIS-004-09 | Khách hàng trả nhiều kỳ trong một lần. | Phân bổ đúng từng kỳ theo chỉ thị/quy tắc; không bỏ sót kỳ hoặc ghi nhận một khoản vào nhiều kỳ. |
| COL-DIS-004-10 | Khách hàng trả trước kỳ tương lai. | Áp dụng đúng quy tắc trả trước; lưu lựa chọn và phí trả trước nếu có; không tự chuyển kỳ. |
| COL-DIS-004-11 | Số tiền nhận lớn hơn số dư nghĩa vụ. | Phần thừa được theo dõi riêng hoặc phân bổ/hoàn theo chỉ thị; không tự gán sang nghĩa vụ khác. |
| COL-DIS-004-12 | Tiền nhận chưa xác định được mã nghĩa vụ. | Ghi nhận khoản chờ phân bổ; không giảm tùy tiện số dư phải thu. |
| COL-DIS-004-13 | Khoản thu bị trả lại sau khi đã phân bổ. | Tạo bút toán đảo liên kết; tăng lại số dư còn phải thu đúng phần bị trả lại. |
| COL-DIS-004-14 | Chi hộ một nghĩa vụ 12.000.000 đồng thành ba đợt. | Mỗi đợt có mã chi và bằng chứng riêng; số dư còn phải chi giảm theo từng đợt thành công. |
| COL-DIS-004-15 | Một đợt chi bị từ chối hoặc trả lại. | Không đánh dấu đã chi; khôi phục nghĩa vụ phải trả theo số tiền bị trả lại và theo dõi tiền quay về. |
| COL-DIS-004-16 | Cùng lệnh chi bị gửi lại do timeout. | Tra cứu cùng mã lệnh; không chuyển tiền hoặc ghi giảm nghĩa vụ phải trả lần hai. |
| COL-DIS-004-17 | Hai đợt chi độc lập có cùng người nhận và số tiền. | Xử lý riêng nếu có hai phê duyệt/chỉ thị hợp lệ; tổng chi không vượt nghĩa vụ được duyệt. |
| COL-DIS-004-18 | Nhiều lần thu/chi đồng thời ở tải thiết kế. | Không ghi nhận trùng; số dư tài khoản, số dư nghĩa vụ, phí và hạn mức cộng dồn chính xác; đạt SLA đã thống nhất. |
| COL-DIS-004-19 | Giao dịch thu/chi chưa rõ kết quả vào cuối ngày. | Có mã nghĩa vụ, mã thanh toán, trạng thái tiền, tuổi tồn đọng và người phụ trách; không gửi lệnh thay thế hoặc phân bổ lần hai. |
| COL-DIS-004-20 | Đối soát nghĩa vụ với các lần thanh toán và sổ cái. | Tổng tiền nhận/chi, phân bổ, khoản chờ, số dư còn lại, phí và bút toán khớp ở cấp từng mã. |

Khi nghiệm thu, cần kiểm tra cả số dư nghĩa vụ và số dư tài khoản. Một hóa đơn được đánh dấu đã thu đủ nhưng tổng các lần thu không khớp tiền thực nhận là sai; một lệnh chi được đánh dấu hoàn tất khi người nhận chưa được ghi Có cũng là sai nếu quy tắc yêu cầu xác nhận quyết toán. Cần chứng minh từng khoản tiền được ghi nhận một lần và được phân bổ đúng một nghĩa vụ/kỳ hoặc được theo dõi riêng.

## 19. Thuật ngữ nghiệp vụ

- **Thu hộ (collection):** ngân hàng nhận tiền từ người trả thay mặt đơn vị/chủ thể có quyền thu.
- **Chi hộ (disbursement):** ngân hàng thực hiện thanh toán thay mặt chủ thể có nghĩa vụ trả tiền.
- **Nghĩa vụ (obligation):** khoản phải thu hoặc phải trả phát sinh từ hợp đồng, hóa đơn, khoản vay hoặc lệnh chi.
- **Kỳ/đợt đến hạn (installment):** phần nghĩa vụ có số tiền và ngày đến hạn riêng.
- **Lần thanh toán (payment):** một lần tiền được nhận hoặc chi để thực hiện một phần/toàn bộ nghĩa vụ.
- **Phân bổ (allocation):** gắn số tiền thanh toán vào nghĩa vụ, kỳ hoặc thành phần gốc/lãi/phí.
- **Số dư còn phải thu:** phần nghĩa vụ thu hộ chưa được thanh toán hợp lệ.
- **Số dư còn phải chi:** phần nghĩa vụ chi hộ chưa được thanh toán thành công.
- **Khoản chờ phân bổ (unapplied cash):** tiền đã nhận nhưng chưa xác định hoặc chưa đủ điều kiện gắn với nghĩa vụ.
- **Khoản thanh toán thừa (overpayment):** số tiền thực nhận vượt số nghĩa vụ còn phải thu.
- **Retry:** gửi lại cùng một chỉ thị thanh toán; không tạo thêm lần thu/chi tài chính.
- **Khóa nhận diện (idempotency key):** mã dùng để nhận biết các lần gửi thuộc cùng một chỉ thị thanh toán.
- **Giao dịch đảo/hoàn:** giao dịch mới có tham chiếu đến khoản gốc để điều chỉnh hoặc trả lại tiền đã ghi nhận.

Thứ tự phân bổ gốc/lãi/phí, điều kiện trả một phần, phí/phạt, ngày ghi nhận hoàn thành và quyền hoàn trả phải căn cứ hợp đồng, sản phẩm, quy định và chính sách ngân hàng đang có hiệu lực. Nguyên tắc xuyên suốt là quản lý riêng mã nghĩa vụ và mã từng lần thanh toán, cộng dồn các lần thanh toán hợp lệ, chống ghi nhận trùng khi retry, giữ chính xác số dư còn phải thu/phải chi và đối soát đến từng bút toán.
