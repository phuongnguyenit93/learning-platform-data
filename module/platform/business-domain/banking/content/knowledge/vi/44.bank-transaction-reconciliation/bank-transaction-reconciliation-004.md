# Ghép một giao dịch với nhiều khoản phí hoặc nhiều phần thanh toán

Một giao dịch ngân hàng không phải lúc nào cũng tương ứng với đúng một dòng sao kê, một khoản phí hoặc một nghĩa vụ thanh toán. Một lệnh chuyển tiền có thể tạo ra nhiều khoản phí; một khoản phí có thể bị thu riêng ở thời điểm khác; một nghĩa vụ có thể được thanh toán bằng nhiều lần chuyển tiền; và một khoản tiền nhận về có thể được phân bổ cho nhiều khoản vay, hóa đơn hoặc nghĩa vụ của cùng khách hàng.

Đối soát đúng phải giữ được quan hệ giữa giao dịch gốc, các cấu phần tiền, phí, phần thanh toán, bút toán và dòng clearing. Nếu chỉ so tổng tiền hoặc ghép theo ngày gần nhau, ngân hàng có thể kết luận nhầm một khoản phí là chênh lệch, bỏ sót một phần thanh toán, hoặc ghi nhận hai lần cùng một khoản thu.

Bài này tập trung vào bốn quan hệ:

1. **Một giao dịch – nhiều khoản phí:** một lệnh có phí ngân hàng gửi, thuế, phí ngân hàng trung gian, phí xử lý hoặc phí nhận tiền.
2. **Một nghĩa vụ – nhiều giao dịch thanh toán:** một khoản nợ/hóa đơn được trả thành nhiều lần.
3. **Một giao dịch nhận tiền – nhiều nghĩa vụ:** một khoản tiền được phân bổ cho nhiều kỳ nợ, khoản vay, hóa đơn hoặc cấu phần gốc/lãi/phí.
4. **Một lô – nhiều dòng thanh toán và nhiều khoản phí:** một chỉ thị tổng có nhiều dòng, mỗi dòng có số tiền, phí và trạng thái riêng.

## 1. Phân biệt các loại số tiền

Trước khi ghép giao dịch, phải xác định đang so sánh số tiền nào. Các đại lượng sau có thể khác nhau nhưng đều đúng theo hợp đồng và chỉ thị thanh toán:

| Đại lượng | Ý nghĩa |
|---|---|
| Số tiền gốc/chỉ thị (principal/instructed amount) | Số tiền khách hàng yêu cầu chuyển hoặc số tiền của nghĩa vụ cần thanh toán |
| Phí ngân hàng gửi | Phí do ngân hàng khởi tạo thu theo biểu phí/hợp đồng |
| Thuế trên phí | Thuế tính trên khoản phí theo quy định |
| Phí ngân hàng trung gian/đại lý | Phí do ngân hàng khác hoặc tổ chức thanh toán thu trong quá trình chuyển tiền |
| Phí ngân hàng nhận | Phí ngân hàng thụ hưởng thu theo thỏa thuận |
| Tổng tiền ghi Nợ khách hàng | Tổng số tiền thực tế bị trừ khỏi tài khoản nguồn, gồm các cấu phần khách hàng chịu |
| Số tiền ngân hàng gửi đi/settlement amount | Số tiền ngân hàng nguồn thực chuyển qua hệ thống thanh toán |
| Số tiền người thụ hưởng nhận (net credited amount) | Số tiền thực ghi Có sau các khoản phí bị khấu trừ trên đường đi hoặc tại ngân hàng nhận |
| Số tiền phân bổ cho nghĩa vụ | Phần tiền được áp dụng để giảm gốc, lãi, phí hoặc hóa đơn cụ thể |
| Số tiền còn chưa phân bổ | Phần tiền đã nhận nhưng chưa có đủ căn cứ gắn với nghĩa vụ |

Không mặc định:

- Tổng tiền ghi Nợ khách hàng bằng số tiền người thụ hưởng nhận.
- Số tiền trên chỉ thị bằng số tiền ghi Có ở tài khoản nhận.
- Một dòng sao kê bằng một nghĩa vụ thanh toán.
- Một khoản phí luôn được ghi cùng ngày với tiền gốc.
- Tổng tiền của nhiều lần thanh toán có thể đối chiếu trực tiếp với nghĩa vụ mà không tách phí từng lần.

### 1.1. Công thức kiểm soát tổng tiền

Phải xác định phí được thu riêng từ tài khoản người chuyển hay bị khấu trừ từ số tiền chuyển:

- **Thu riêng từ người chuyển:** tổng ghi Nợ bằng số tiền chuyển cộng phí ngân hàng gửi, thuế và các phí bên thứ ba được thu riêng từ người chuyển.
- **Khấu trừ từ tiền chuyển (thường gặp với BEN):** tổng ghi Nợ có thể chỉ bằng số tiền gộp khách hàng chỉ thị; phí được khấu trừ khỏi số tiền đi đến người thụ hưởng. Không cộng lại các khoản phí đã khấu trừ vào tổng ghi Nợ.
- **SHA:** phí ngân hàng gửi thường được thu riêng từ người chuyển; phí trung gian/ngân hàng nhận được khấu trừ theo thỏa thuận từ số tiền chuyển hoặc thu tại ngân hàng nhận.

Khi phí được thu riêng:

\[
\text{Tổng ghi Nợ khách hàng}
=\text{Số tiền chuyển}
+\text{Phí thu riêng}
+\text{Thuế}
\]

Số tiền người thụ hưởng nhận có thể là:

\[
\text{Tiền thực nhận}
=\text{Số tiền chuyển đến ngân hàng nhận}
-\text{Phí bị khấu trừ trên đường đi}
-\text{Phí ngân hàng nhận}
\]

Các công thức này cần điều chỉnh theo chỉ thị OUR/SHA/BEN, mạng thanh toán, hợp đồng và quy định của sản phẩm. Phải ghi rõ khoản phí được thu riêng, bị khấu trừ từ tiền chuyển hay thu trực tiếp từ tài khoản người thụ hưởng.

## 2. Mô hình quan hệ một-nhiều và nhiều-một

Đối soát phải hỗ trợ quan hệ nhiều-nhiều thay vì giả định mọi giao dịch là một-một.

| Quan hệ | Ví dụ | Cách kiểm soát |
|---|---|---|
| 1 giao dịch → nhiều phí | Chuyển tiền có phí ngân hàng, VAT, phí đại lý | Mỗi phí có mã cấu phần, loại phí, bên chịu và trạng thái thu riêng |
| 1 giao dịch → nhiều chân thanh toán | Lệnh qua nhiều ngân hàng/clearing hoặc nhiều đợt quyết toán | Theo dõi từng settlement leg và tổng lũy kế |
| 1 nghĩa vụ → nhiều giao dịch | Khoản vay trả nhiều kỳ/đợt hoặc hóa đơn trả một phần | Theo dõi số đã phân bổ và số còn phải thu |
| 1 giao dịch nhận tiền → nhiều nghĩa vụ | Một khoản thu trả nhiều kỳ vay hoặc nhiều hóa đơn | Lưu bảng phân bổ có số tiền từng nghĩa vụ |
| 1 lô → nhiều giao dịch | File lương hoặc thanh toán nhà cung cấp | Đối soát cấp lô và từng dòng |
| Nhiều giao dịch → 1 dòng clearing tổng hợp | Hệ thống thanh toán quyết toán theo batch/net | Giữ chi tiết từng giao dịch và quy tắc netting, không chỉ đối chiếu tổng |

### 2.1. Các mã tham chiếu phải liên kết

Một hồ sơ đối soát nên có các định danh sau, tùy sản phẩm:

| Định danh | Phạm vi |
|---|---|
| Instruction ID | Chỉ thị gốc của khách hàng |
| Parent transaction ID | Giao dịch cha gom các cấu phần phí/settlement |
| Payment/transfer ID | Lệnh chuyển tiền cụ thể |
| Fee component ID | Từng khoản phí hoặc thuế |
| Settlement leg ID | Từng chân thanh toán/đợt quyết toán |
| Allocation ID | Bản ghi phân bổ tiền vào nghĩa vụ |
| Obligation/Invoice/Loan ID | Nghĩa vụ được thanh toán |
| Journal ID | Bút toán ghi sổ |
| Statement line ID | Dòng sao kê Nostro/clearing hoặc tài khoản |
| Batch ID/File version | Lô và phiên bản tệp |
| Bank/network reference | Mã tham chiếu do hệ thống thanh toán/ngân hàng đối tác cấp |
| End-to-end reference/UETR | Mã xuyên suốt nếu mạng thanh toán sử dụng |

Một mã giao dịch có thể liên kết đến nhiều journal hoặc fee component. Ngược lại, một journal tổng hợp có thể chứa nhiều dòng chi tiết. Không tái sử dụng cùng một ID cho hai lần thanh toán độc lập.

## 3. Phân loại các khoản phí trong một giao dịch

Phải phân biệt phí ngân hàng tự thu với phí do bên thứ ba thu hộ/khấu trừ. Điều này quyết định tài khoản kế toán, bên chịu phí và cách đối soát.

| Loại phí | Bên thu | Bên chịu có thể là | Cách đối soát |
|---|---|---|---|
| Phí chuyển tiền ngân hàng gửi | Ngân hàng nguồn | Người chuyển hoặc theo thỏa thuận | Biểu phí, số tiền, thời điểm thu và thu nhập phí |
| Thuế trên phí | Cơ quan thuế thông qua ngân hàng | Bên chịu phí theo quy định | Căn cứ tính thuế, hóa đơn/chứng từ thuế |
| Phí ngân hàng trung gian | Ngân hàng đại lý/trung gian | Người chuyển, người nhận hoặc theo chỉ thị phí | Debit advice, statement Nostro, thông điệp phí |
| Phí ngân hàng nhận | Ngân hàng thụ hưởng | Người nhận hoặc theo thỏa thuận | Số tiền ghi Có ròng và biểu phí ngân hàng nhận |
| Phí xử lý/điện/thông điệp | Ngân hàng hoặc nhà cung cấp dịch vụ | Theo hợp đồng | Mã phí, giao dịch gốc và biểu phí |
| Phí tra soát/sửa đổi/hủy | Ngân hàng/đối tác | Bên yêu cầu hoặc bên chịu theo hợp đồng | Hồ sơ yêu cầu, quyết định và chứng từ thu |
| Phí chuyển đổi ngoại tệ/chênh lệch tỷ giá | Ngân hàng/đơn vị chuyển đổi | Bên giao dịch theo thỏa thuận | Tỷ giá, thời điểm, số tiền trước/sau chuyển đổi |
| Phí trả nợ trước hạn | Ngân hàng cho vay | Bên vay | Hợp đồng tín dụng, ngày giá trị, dư nợ và biểu phí |

Mỗi fee component cần ghi tối thiểu:

- Mã phí và giao dịch cha.
- Loại phí, bên thu, bên chịu và tài khoản bị thu.
- Căn cứ tính: cố định, tỷ lệ, theo dòng, theo lô, theo lần hoặc theo số tiền.
- Mức tối thiểu/tối đa và đồng tiền.
- Thuế, tỷ giá và cách làm tròn nếu có.
- Thời điểm ghi nhận, thời điểm thu và ngày giá trị.
- Trạng thái: dự kiến, phải thu, đã thu, bị khấu trừ, miễn/giảm, hoàn hoặc đang tranh chấp.
- Mã chứng từ/statement line của ngân hàng thu phí.

Không gộp phí ngân hàng trung gian vào thu nhập phí của ngân hàng nguồn nếu ngân hàng nguồn chỉ thu hộ hoặc chịu chi phí đó. Phí do ngân hàng khác thu phải được đối chiếu với debit advice hoặc dòng sao kê tương ứng.

## 4. Chỉ thị phí OUR, SHA và BEN

Với chuyển tiền quốc tế, chỉ thị phí thường quy định cách phân bổ phí giữa người chuyển và người thụ hưởng. Ý nghĩa chi tiết phụ thuộc sản phẩm, thông điệp, mạng thanh toán và thỏa thuận giữa các ngân hàng.

| Chỉ thị | Phân bổ thường gặp | Điều cần đối chiếu |
|---|---|---|
| OUR | Người chuyển chịu phí ngân hàng gửi và phí ngân hàng trung gian/nhận trong phạm vi dịch vụ cam kết | Tổng tiền khách hàng bị trừ, phí của ngân hàng gửi, khoản phải trả/thu phí bên thứ ba và số tiền người nhận dự kiến nhận |
| SHA | Người chuyển chịu phí ngân hàng gửi; phí ngân hàng trung gian/nhận thường do người thụ hưởng chịu | Tiền gửi đi, phí bị khấu trừ trên đường đi và số tiền ghi Có ròng |
| BEN | Các khoản phí được khấu trừ từ số tiền chuyển để người thụ hưởng chịu | Số tiền gốc, tổng phí khấu trừ và số tiền ròng đến người nhận |

Không dùng tên chỉ thị phí thay cho bằng chứng số tiền. Nếu ngân hàng đối tác khấu trừ khác dự kiến, phải tra cứu thông điệp và biểu phí; không tự tạo một khoản phí ước tính để ép số liệu khớp.

### 4.1. Ví dụ minh họa cùng một lệnh 100 triệu đồng

Giả sử lệnh có:

- Số tiền khách hàng chỉ thị: 100.000.000 VND (với BEN, đây là số tiền gộp trước khi khấu trừ các khoản phí).
- Phí ngân hàng gửi trước thuế: 20.000 VND.
- Thuế trên phí: 2.000 VND.
- Phí ngân hàng trung gian: 8.000 VND.

| Chỉ thị | Tổng khách hàng bị trừ | Số tiền ngân hàng gửi/đến trung gian | Người thụ hưởng dự kiến nhận |
|---|---:|---:|---:|
| OUR, bên chuyển chịu cả phí trung gian | 100.030.000 | 100.000.000 cho người nhận và 8.000 phí riêng theo thỏa thuận | 100.000.000 |
| SHA, người nhận chịu phí trung gian | 100.022.000 | 100.000.000 | 99.992.000 |
| BEN, phí bị khấu trừ từ tiền chuyển | 100.000.000 | 99.978.000 sau phí ngân hàng gửi 22.000 | 99.970.000 sau phí trung gian 8.000 |

Đây là ví dụ đơn giản hóa để thể hiện cách phân bổ phí. Mỗi mạng thanh toán có thể thu phí theo cách khác, và phí ngân hàng nhận có thể phát sinh thêm. Khi đối soát thực tế, dùng số tiền và thông điệp đã quyết toán, không dùng số dự kiến thay cho số thực tế.

## 5. Một giao dịch có nhiều khoản phí: ví dụ bút toán

Giả sử ngân hàng nguồn xử lý lệnh chuyển tiền nội tệ:

- Khách hàng yêu cầu chuyển 100.000.000 VND.
- Phí ngân hàng nguồn 20.000 VND.
- Thuế trên phí 2.000 VND.
- Khách hàng chịu thêm phí ngân hàng đại lý 8.000 VND theo thỏa thuận OUR.
- Tổng ghi Nợ tài khoản khách hàng là 100.030.000 VND.

### 5.1. Khi ghi nhận lệnh và các khoản phải thu/phải trả

Nếu các khoản được thu cùng lúc khi giao dịch đủ điều kiện ghi sổ:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng | 100.030.000 | |
| Phải trả thanh toán/clearing người thụ hưởng | | 100.000.000 |
| Thu nhập phí chuyển tiền | | 20.000 |
| Thuế phải nộp | | 2.000 |
| Phải trả ngân hàng đại lý | | 8.000 |
| **Tổng** | **100.030.000** | **100.030.000** |

### 5.2. Khi quyết toán tiền chuyển và phí đại lý

Khi ngân hàng nguồn thanh toán 100 triệu cho người thụ hưởng và 8.000 đồng cho ngân hàng đại lý:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán/clearing người thụ hưởng | 100.000.000 | |
| Phải trả ngân hàng đại lý | 8.000 | |
| Tiền gửi tại ngân hàng đại lý (Nostro) | | 100.008.000 |
| **Tổng** | **100.008.000** | **100.008.000** |

Hai khoản phải trả được tất toán riêng; không ghi nhận 8.000 đồng phí đại lý thành thu nhập phí của ngân hàng nguồn. Nếu phí đại lý chỉ được xác định sau khi nhận debit advice, ngân hàng có thể ghi nhận khoản phải trả/chi phí hoặc khoản phải thu khách hàng theo hợp đồng ở thời điểm thích hợp, sau đó đối chiếu và điều chỉnh.

### 5.3. Khi phí được thu ở thời điểm khác

Một số phí có thể phát sinh sau khi lệnh chính đã hoàn tất. Ví dụ phí tra soát hoặc phí ngân hàng trung gian được thông báo sau:

- Giao dịch gốc giữ trạng thái đã hoàn tất nếu phần chuyển tiền đã hoàn tất.
- Phí bổ sung có mã fee component riêng liên kết giao dịch gốc.
- Nếu khách hàng chịu phí, tạo khoản phải thu/thu riêng theo hợp đồng.
- Nếu ngân hàng chịu phí, ghi nhận chi phí và khoản phải trả bên thứ ba theo chính sách.
- Không thay đổi số tiền gốc đã chuyển chỉ để đưa phí phát sinh muộn vào cùng một dòng lịch sử.

## 6. Một nghĩa vụ được thanh toán bằng nhiều lần

Một hóa đơn, khoản vay hoặc nghĩa vụ thanh toán có thể được thu bằng nhiều giao dịch độc lập. Đối soát cần theo dõi số tiền đã phân bổ, số còn phải thu, phí của từng lần và trạng thái từng khoản thanh toán.

### 6.1. Ví dụ một nghĩa vụ 300 triệu được trả thành ba lần

Một kỳ nghĩa vụ khoản vay có tổng 300.000.000 đồng, gồm:

| Cấu phần nghĩa vụ | Số tiền |
|---|---:|
| Phí đến hạn | 1.000.000 |
| Lãi đến hạn | 4.000.000 |
| Gốc đến hạn | 295.000.000 |
| **Tổng** | **300.000.000** |

Khách hàng trả bằng ba giao dịch riêng:

| Giao dịch | Tiền nhận | Phân bổ phí | Phân bổ lãi | Phân bổ gốc | Còn phải thu sau lần trả |
|---|---:|---:|---:|---:|---:|
| PAY-01 | 100.000.000 | 1.000.000 | 4.000.000 | 95.000.000 | 200.000.000 |
| PAY-02 | 120.000.000 | 0 | 0 | 120.000.000 | 80.000.000 |
| PAY-03 | 80.000.000 | 0 | 0 | 80.000.000 | 0 |
| **Tổng** | **300.000.000** | **1.000.000** | **4.000.000** | **295.000.000** | **0** |

Mỗi giao dịch có mã riêng và được ghi nhận tiền một lần. Các bản ghi phân bổ nối từng khoản thu với nghĩa vụ. Sau PAY-01, kỳ nợ vẫn chưa hoàn tất; không đóng kỳ chỉ vì đã có một khoản tiền vào. Sau PAY-03, tổng phân bổ đủ 300 triệu và kỳ nợ có thể được đánh dấu hoàn tất nếu không còn phí/lãi phát sinh khác.

### 6.2. Bút toán cho từng lần thu

Giả sử tiền được trích từ tài khoản tiền gửi của khách hàng tại cùng ngân hàng:

**PAY-01 — Thu 100 triệu:**

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng | 100.000.000 | |
| Phí phải thu | | 1.000.000 |
| Lãi phải thu | | 4.000.000 |
| Cho vay khách hàng - gốc | | 95.000.000 |
| **Tổng** | **100.000.000** | **100.000.000** |

**PAY-02 — Thu 120 triệu:**

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng | 120.000.000 | |
| Cho vay khách hàng - gốc | | 120.000.000 |
| **Tổng** | **120.000.000** | **120.000.000** |

**PAY-03 — Thu 80 triệu:**

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng | 80.000.000 | |
| Cho vay khách hàng - gốc | | 80.000.000 |
| **Tổng** | **80.000.000** | **80.000.000** |

Nếu tiền đến từ ngân hàng khác, tài khoản Nợ có thể là Nostro/tiền thanh toán nhận về thay cho tiền gửi khách hàng. Bản ghi phân bổ vẫn phải gắn đúng PAY-01/PAY-02/PAY-03 và nghĩa vụ 300 triệu.

### 6.3. Phí theo từng lần thanh toán

Nếu ngân hàng thu phí 5.000 đồng cho mỗi lần thanh toán, khách hàng thực hiện ba lần sẽ chịu tổng 15.000 đồng phí (nếu biểu phí/hợp đồng quy định). Không được phân bổ 15.000 đồng đó vào gốc hoặc lãi của khoản vay. Phải ghi nhận từng fee component, bên chịu phí, thuế và thời điểm thu.

Đối soát nghĩa vụ 300 triệu phải so với tổng phần được phân bổ cho phí/lãi/gốc theo hợp đồng, còn tổng tiền khách hàng bị trừ có thể là 300.015.000 đồng hoặc cao hơn nếu có thuế/phí khác.

## 7. Một khoản tiền nhận được phân bổ cho nhiều nghĩa vụ

Một giao dịch nhận tiền có thể được khách hàng chỉ định thanh toán nhiều kỳ nợ hoặc nhiều hóa đơn. Phải có chỉ thị phân bổ hoặc quy tắc phân bổ đã được thỏa thuận.

### 7.1. Ví dụ một khoản thu 122 triệu cho ba nghĩa vụ

Ngân hàng nhận 122.000.000 đồng từ khách hàng doanh nghiệp, với chỉ thị phân bổ:

| Nghĩa vụ | Số tiền phân bổ |
|---|---:|
| Kỳ vay LN-01 | 70.000.000 |
| Kỳ vay LN-02 | 50.000.000 |
| Phí đến hạn FEE-03 | 2.000.000 |
| **Tổng phân bổ** | **122.000.000** |

Nếu tiền đã quyết toán qua ngân hàng khác và được nhận về:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi tại ngân hàng đại lý/tiền thanh toán nhận về | 122.000.000 | |
| Phải thu kỳ vay LN-01 | | 70.000.000 |
| Phải thu kỳ vay LN-02 | | 50.000.000 |
| Phí phải thu FEE-03 | | 2.000.000 |
| **Tổng** | **122.000.000** | **122.000.000** |

Nếu một khoản phải thu gồm nhiều cấu phần, các dòng Có phải tách tiếp theo gốc, lãi trong hạn, lãi quá hạn và phí. Không dùng một dòng tổng để làm mất thông tin cấu phần nghĩa vụ.

### 7.2. Khi chưa có chỉ thị phân bổ rõ

Nếu tiền đã nhận nhưng khách hàng chưa chỉ rõ khoản vay/hóa đơn nào được thanh toán, hoặc số tiền không khớp bất kỳ nghĩa vụ nào:

- Ghi nhận tiền vào tài khoản chờ phân bổ theo sơ đồ kế toán.
- Giữ mã tham chiếu, người chuyển, số tiền, đồng tiền và ngày giá trị.
- Liên hệ khách hàng/đơn vị nhận chỉ thị theo quy trình.
- Không tự giảm dư nợ của một khoản vay chỉ vì số tiền gần bằng khoản đến hạn.
- Chỉ phân bổ sau khi có căn cứ và lưu người quyết định.

Khoản tiền chờ phân bổ có thể làm tăng tài sản thanh toán của ngân hàng và tăng nợ phải trả chờ xác định; chưa được coi là đã thu gốc/lãi của một khoản vay cụ thể.

## 8. Một khoản thanh toán có nhiều phần quyết toán

Một lệnh chuyển tiền có thể được quyết toán qua nhiều settlement leg hoặc nhiều đợt, ví dụ:

- Hệ thống thanh toán chia lệnh theo phiên/batch.
- Ngân hàng trung gian thực hiện một phần trước, phần còn lại sau.
- Một giao dịch bị trả lại một phần.
- Thanh toán theo nhiều đồng tiền hoặc nhiều tài khoản Nostro.
- Một khoản tiền được chia cho nhiều ngân hàng thụ hưởng.

Mỗi settlement leg phải có mã riêng, số tiền, đồng tiền, ngày giá trị, tài khoản thanh toán, mã đối tác và trạng thái. Tổng các leg đã quyết toán cộng phần đang chờ và phần bị trả lại phải giải thích được số tiền gốc.

Ví dụ lệnh 500.000.000 đồng được quyết toán:

| Chân thanh toán | Số tiền | Trạng thái |
|---|---:|---|
| LEG-01 | 300.000.000 | Đã quyết toán |
| LEG-02 | 150.000.000 | Đã quyết toán |
| LEG-03 | 50.000.000 | Đang chờ |
| **Tổng** | **500.000.000** | |

Không đánh dấu lệnh cha hoàn tất khi còn 50 triệu đang chờ nếu tiêu chí hoàn tất yêu cầu toàn bộ số tiền phải được quyết toán. Nếu sản phẩm cho phép xử lý từng phần, trạng thái phải là “Hoàn tất một phần” và chỉ rõ số đã quyết toán, đang chờ và bị trả lại.

## 9. Quy tắc ghép giao dịch

Ghép phải dựa trên mã tham chiếu và cấu trúc quan hệ trước, sau đó mới dùng các thuộc tính bổ trợ. Số tiền giống nhau không đủ chứng minh hai dòng thuộc cùng giao dịch.

### 9.1. Thứ tự ưu tiên khi ghép

1. Mã giao dịch gốc/End-to-end ID/UETR hoặc mã clearing đã được xác thực.
2. Mã lô, mã dòng, mã fee component hoặc mã settlement leg.
3. Tài khoản nguồn/đích và ngân hàng đối tác.
4. Đồng tiền và số tiền gốc/tiền ròng theo chỉ thị phí.
5. Ngày giao dịch, ngày giá trị và thời gian theo múi giờ quy định.
6. Người chuyển, người nhận và nội dung tham chiếu.
7. Mối quan hệ với hóa đơn, khoản vay, hợp đồng hoặc nghĩa vụ.

Nếu mã tham chiếu không có hoặc không đáng tin cậy, cần dùng nhiều thuộc tính để đề xuất ghép và có thể phải chuyển người kiểm tra. Không tự động ghép khi có nhiều ứng viên cùng phù hợp.

### 9.2. Các kiểu kết quả ghép

| Kết quả | Điều kiện | Hành động |
|---|---|---|
| Khớp chính xác | Mã, đồng tiền, số tiền và đối tượng khớp theo quy tắc | Đóng đối soát tự động |
| Khớp một-nhiều | Một giao dịch cha khớp nhiều fee/settlement/allocation component và tổng giải thích được | Lưu từng quan hệ con, đóng theo phạm vi đã khớp |
| Khớp nhiều-một | Nhiều giao dịch thanh toán được phân bổ vào một nghĩa vụ | Cập nhật số đã trả và số còn lại |
| Khớp một phần | Mới có một phần thanh toán/settlement | Giữ trạng thái partial; theo dõi phần còn lại |
| Khớp có chênh lệch phí | Chênh lệch được giải thích bằng fee advice/charge option/biểu phí | Ghi nhận phí đúng bên chịu và tài khoản |
| Chưa khớp | Không tìm được đối tượng phù hợp | Đưa vào danh sách chờ xử lý |
| Nhiều ứng viên | Có hơn một giao dịch có thể khớp | Không tự chọn; yêu cầu kiểm tra |
| Nghi trùng | Cùng mã hoặc nội dung xung đột với giao dịch đã có | Giữ ngoại lệ, không tạo bút toán lần hai |
| Khớp sai đồng tiền/ngày giá trị | Có thể do FX hoặc cut-off nhưng chưa có căn cứ | Tra soát tỷ giá/ngày giá trị, không tự điều chỉnh |

### 9.3. Không dùng dung sai tùy tiện

Chênh lệch chỉ được chấp nhận khi có quy tắc xác định:

- Phí được khấu trừ theo OUR/SHA/BEN hoặc biểu phí.
- Chênh lệch tỷ giá theo tỷ giá giao dịch và tỷ giá quyết toán đã thỏa thuận.
- Làm tròn theo đơn vị tiền tệ và quy tắc từng hệ thống.
- Phí theo dòng hoặc theo lô được thu riêng.
- Chênh lệch ngày giá trị/cut-off có căn cứ.

Không dùng dung sai phần trăm chung để tự đóng mọi chênh lệch. Chênh lệch không có chứng từ phải được giữ là ngoại lệ.

## 10. Đối soát phí theo giao dịch

Đối với mỗi giao dịch, cần đối chiếu:

1. Phí dự kiến theo biểu phí/hợp đồng.
2. Phí đã tính ở thời điểm tạo lệnh.
3. Phí đã thu từ tài khoản khách hàng.
4. Thuế đã tính và đã nộp/phải nộp.
5. Phí ngân hàng trung gian/đại lý thực tế.
6. Phí ngân hàng nhận bị khấu trừ nếu có.
7. Phí được miễn/giảm hoặc hoàn.
8. Phí còn phải thu hoặc còn phải trả.

Nếu phí thực tế khác phí dự kiến, phải phân biệt:

- Phí tính sai do sai biểu phí hoặc sai cơ sở tính.
- Phí bên thứ ba thay đổi theo debit advice.
- Phí được thu theo từng chân thanh toán.
- Phí thu hai lần do retry.
- Phí đã thu nhưng giao dịch chính bị từ chối và cần hoàn theo điều khoản.
- Phí được miễn/giảm sau phê duyệt.

Không hoàn phí tự động chỉ vì giao dịch chính bị timeout. Trước hết phải xác định lệnh đã thực hiện chưa và điều khoản quy định phí được hoàn trong trường hợp nào.

## 11. Xử lý thiếu tiền, thừa tiền và thanh toán một phần

### 11.1. Thanh toán thiếu

Nếu nghĩa vụ 300 triệu chỉ nhận được 280 triệu:

- Phân bổ 280 triệu theo thứ tự hợp đồng/quy định.
- Ghi số còn phải thu 20 triệu.
- Không đánh dấu nghĩa vụ đã hoàn tất.
- Không tự thu thêm 20 triệu nếu chưa có chỉ thị hoặc quyền trích nợ.
- Theo dõi phí của giao dịch 280 triệu riêng với số nghĩa vụ được giảm.

### 11.2. Thanh toán thừa

Nếu nghĩa vụ 300 triệu nhận 305 triệu:

- Phân bổ 300 triệu theo nghĩa vụ.
- 5 triệu còn lại ghi nhận là tiền thừa/chưa phân bổ hoặc xử lý theo chỉ thị trả trước hợp lệ.
- Không tự động giảm gốc của khoản vay khác nếu chưa có căn cứ.
- Nếu hoàn trả, tạo giao dịch hoàn riêng có liên kết với khoản thu gốc.

### 11.3. Thanh toán bị trả lại một phần

Nếu lệnh 100 triệu chỉ có 80 triệu được quyết toán và 20 triệu bị trả:

- Ghi nhận 80 triệu là phần đã quyết toán.
- Ghi nhận 20 triệu là phần return/đang chờ nhận lại.
- Không đánh dấu giao dịch cha hoàn tất toàn bộ.
- Khi 20 triệu về tài khoản và được hoàn/điều chỉnh, tạo bút toán riêng.
- Không ghi lại 100 triệu lần nữa để thay thế phần bị trả.

## 12. Đối soát phí và thanh toán đa tiền tệ

Khi giao dịch có nhiều đồng tiền, cần giữ riêng:

- Số tiền gốc và đồng tiền chỉ thị.
- Tỷ giá khách hàng chấp nhận.
- Số tiền quy đổi và đồng tiền tài khoản nguồn.
- Tỷ giá/giá trị quyết toán tại Nostro hoặc hệ thống thanh toán.
- Phí từng bên và đồng tiền thu phí.
- Chênh lệch tỷ giá và quy tắc ghi nhận.
- Phần làm tròn và đơn vị tiền tệ nhỏ nhất.

Ví dụ khách hàng chuyển 10.000 USD từ tài khoản VND. Số tiền VND bị trừ được xác định theo tỷ giá áp dụng cộng phí/thuế; ngân hàng có thể nhận một debit Nostro bằng USD. Không đối chiếu số tiền VND bị trừ với dòng USD trên sao kê Nostro bằng cách so sánh số học trực tiếp.

Nếu ngân hàng trung gian khấu trừ 10 USD, phải xác định khoản đó làm giảm tiền người nhận hay là chi phí ngân hàng nguồn theo chỉ thị phí. Chênh lệch tỷ giá phải được ghi nhận theo chính sách và không được gộp vào phí dịch vụ nếu bản chất là lãi/lỗ tỷ giá.

## 13. Bút toán khi một giao dịch có nhiều khoản phí

Tùy thời điểm thu phí, ngân hàng có thể ghi nhận phí cùng giao dịch chính hoặc ghi riêng. Cần giữ quan hệ giữa các bút toán.

### 13.1. Thu phí ngân hàng nguồn cùng lúc

Khách hàng chuyển 50 triệu, phí 10.000 đồng, VAT 1.000 đồng:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng | 50.011.000 | |
| Phải trả thanh toán/clearing | | 50.000.000 |
| Thu nhập phí | | 10.000 |
| Thuế phải nộp | | 1.000 |
| **Tổng** | **50.011.000** | **50.011.000** |

### 13.2. Thu phí đại lý sau khi có thông báo

Ngân hàng đại lý thông báo phí 6.000 đồng do ngân hàng nguồn chịu:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Chi phí dịch vụ thanh toán/chi phí ngân hàng đại lý | 6.000 | |
| Phải trả ngân hàng đại lý | | 6.000 |
| **Tổng** | **6.000** | **6.000** |

Khi thanh toán phí từ Nostro:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Phải trả ngân hàng đại lý | 6.000 | |
| Tiền gửi tại ngân hàng đại lý (Nostro) | | 6.000 |
| **Tổng** | **6.000** | **6.000** |

Nếu khách hàng phải chịu khoản phí này và hợp đồng cho phép thu bổ sung, ngân hàng ghi nhận khoản phải thu khách hàng và thu riêng; không ghi giảm thu nhập phí của ngân hàng nếu khoản phí gốc thuộc một dịch vụ khác.

## 14. Bút toán khi một khoản thu được chia cho nhiều nghĩa vụ

Giả sử ngân hàng nhận 122 triệu đồng từ tài khoản thanh toán của khách hàng và phân bổ cho hai khoản vay cùng một khoản phí:

| Nghĩa vụ | Phân bổ |
|---|---:|
| Gốc khoản vay A | 70.000.000 |
| Lãi khoản vay B | 50.000.000 |
| Phí phải thu | 2.000.000 |
| **Tổng** | **122.000.000** |

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng | 122.000.000 | |
| Cho vay khách hàng - gốc A | | 70.000.000 |
| Lãi phải thu khoản vay B | | 50.000.000 |
| Phí phải thu | | 2.000.000 |
| **Tổng** | **122.000.000** | **122.000.000** |

Đây là một lần thu tiền nhưng ba cấu phần nghĩa vụ giảm. Bản ghi phân bổ phải lưu từng nghĩa vụ và số tiền; không tạo ba lần ghi Nợ tiền gửi khách hàng.

Nếu 122 triệu là tiền nhận từ ngân hàng khác, tài khoản Nợ là Nostro/tiền thanh toán nhận về. Nếu khoản thu mới chỉ được tiếp nhận nhưng chưa xác định nghĩa vụ, phải chờ phân bổ thay vì giảm dư nợ theo suy đoán.

## 15. Xử lý hoàn phí, miễn phí và phí bị thu trùng

### 15.1. Hoàn phí

Khi ngân hàng quyết định hoàn phí 10.000 đồng đã thu:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Thu nhập phí/hoàn giảm thu nhập phí theo chính sách | 10.000 | |
| Tiền gửi thanh toán khách hàng | | 10.000 |

Nếu phí đã được ghi nhận phải thu hoặc có khoản thuế phải điều chỉnh, cần đảo/điều chỉnh đúng tài khoản tương ứng. Không hoàn phần thuế hoặc phí bên thứ ba nếu không thuộc trách nhiệm ngân hàng.

### 15.2. Phí bị thu trùng do retry

Nếu một lệnh chỉ được thực hiện một lần nhưng phí bị thu hai lần:

- Giữ một fee component hợp lệ gắn với giao dịch gốc.
- Đánh dấu fee component còn lại là nghi thu trùng.
- Kiểm tra bút toán thu phí và mã lần gửi.
- Tạo bút toán hoàn/điều chỉnh cho phần thu trùng sau khi xác minh.
- Không tạo thêm giao dịch chuyển tiền chỉ để sửa khoản phí.

### 15.3. Miễn hoặc giảm phí

Miễn/giảm phí phải có căn cứ, người phê duyệt và phạm vi. Nếu miễn trước khi thu, không tạo khoản phải thu/thu nhập tương ứng. Nếu giảm sau khi đã thu, tạo bút toán hoàn hoặc điều chỉnh riêng, liên kết fee component gốc.

## 16. Trạng thái đối soát cho giao dịch nhiều cấu phần

| Trạng thái | Ý nghĩa |
|---|---|
| Chờ dữ liệu phí | Giao dịch chính đã có nhưng chưa nhận đủ thông tin phí bên thứ ba |
| Khớp phí một phần | Một số khoản phí đã đối chiếu, còn khoản khác đang chờ |
| Khớp phí đầy đủ | Tất cả khoản phí dự kiến/thực tế đã được giải thích |
| Thanh toán một phần | Nghĩa vụ đã nhận một phần tiền, còn số dư phải thu |
| Phân bổ một phần | Tiền đã nhận nhưng chỉ một phần có đủ căn cứ phân bổ |
| Đã phân bổ đầy đủ | Tổng số tiền đã được gán hết vào nghĩa vụ hợp lệ |
| Có tiền thừa | Số tiền nhận vượt nghĩa vụ đã xác định |
| Có khoản thiếu | Số tiền nhận thấp hơn nghĩa vụ |
| Chờ quyết toán | Một hoặc nhiều settlement leg chưa hoàn tất |
| Đang tra soát | Chưa xác định được một phần tiền/phí hoặc kết quả đối tác |
| Khớp hoàn tất | Tiền, phí, phân bổ, bút toán và clearing khớp theo quy tắc |
| Ngoại lệ | Có chênh lệch chưa giải thích hoặc nghi trùng |

Trạng thái giao dịch cha phải tổng hợp từ các cấu phần con. Ví dụ giao dịch cha có thể “Đã chuyển tiền” nhưng “Chờ phí đại lý”; hoặc “Thanh toán một phần” khi hai trong ba settlement leg đã hoàn tất. Không ép tất cả cấu phần về một trạng thái duy nhất làm mất thông tin.

## 17. Giao dịch chưa rõ kết quả và đối soát nhiều khoản phí

Nếu lệnh đã gửi đi nhưng chưa rõ kết quả:

- Giữ mã giao dịch cha và từng fee component đã phát sinh.
- Xác định khoản phí nào đã thu, khoản nào chỉ dự kiến và khoản nào chưa nhận thông báo.
- Không gửi lại giao dịch gốc chỉ vì chưa có debit advice.
- Không thu lại phí đã có bút toán nếu chỉ có phản hồi bị gửi lại.
- Tra cứu trạng thái clearing/Nostro và mã tham chiếu đối tác.
- Nếu tiền gốc đã hoàn tất nhưng phí chưa rõ, có thể đóng phần gốc và giữ phần phí ở trạng thái chờ theo quy tắc.
- Nếu tiền gốc bị trả lại, đánh giá phí nào được hoàn theo hợp đồng; không tự hoàn mọi khoản phí bên thứ ba.

Một giao dịch có thể có kết quả cuối cùng khác nhau theo từng cấu phần: tiền gốc đã chuyển, phí ngân hàng gửi đã thu, phí đại lý đang chờ, phí ngân hàng nhận chưa xác định. Đối soát phải giữ trạng thái riêng và liên kết các phần đó.

## 18. Phân biệt retry với hai giao dịch hợp lệ

Retry là việc gửi lại cùng một chỉ thị vì timeout, lỗi kênh hoặc thiếu phản hồi. Hai giao dịch hợp lệ là hai chỉ thị riêng có mã riêng và được khách hàng xác nhận riêng.

| Trường hợp | Dấu hiệu | Cách xử lý |
|---|---|---|
| Retry cùng giao dịch có nhiều phí | Cùng mã giao dịch gốc và nội dung; phí có thể được trả lại cùng thông điệp | Không tạo thêm fee component hoặc journal; trả trạng thái gốc |
| Retry cùng giao dịch có nhiều settlement leg | Cùng mã cha/leg reference | Tra cứu từng leg; không gửi lại leg đã quyết toán |
| Hai lệnh chuyển tiền độc lập | Hai mã chỉ thị và hai xác nhận riêng | Tạo hai giao dịch và các khoản phí tương ứng riêng |
| Hai lần thanh toán một nghĩa vụ | Hai mã thanh toán khác nhau, cùng obligation ID | Ghi nhận hai phần thanh toán và cập nhật số còn phải thu |
| Cùng số tiền/người nhận nhưng khác mã | Có thể là hai lệnh hợp lệ | Không tự gộp theo số tiền hoặc người nhận |
| Cùng mã nhưng thay đổi số tiền/phí/người nhận | Nội dung xung đột với bản gốc | Không ghi đè; yêu cầu lệnh/phiên bản mới và phê duyệt phù hợp |

Ví dụ:

- Lệnh TX-100 chuyển 100 triệu, phí 20.000 đồng và VAT 2.000 đồng. Kênh timeout rồi gửi lại TX-100. Chỉ có một lần chuyển 100 triệu và một bộ phí hợp lệ.
- Sau đó khách hàng chủ động tạo TX-101 chuyển tiếp 100 triệu cho cùng người nhận. Đây là lệnh độc lập; nếu hợp lệ, có thêm một lần chuyển và một bộ phí theo biểu phí.

Không dùng riêng số tiền, tài khoản nguồn, người nhận hoặc ngày giao dịch để kết luận trùng. Phải đối chiếu mã chỉ thị, mã giao dịch, mã phí, mã settlement leg và dấu xác nhận của khách hàng.

## 19. Tải cao và xử lý đồng thời nhiều cấu phần

Vào ngày trả lương, ngày đáo hạn hoặc giờ cao điểm, một giao dịch có thể đồng thời phát sinh nhiều dòng phí, settlement leg và allocation. Cần bảo đảm:

- Một giao dịch cha có ID ổn định và các cấu phần con có ID riêng.
- Tổng phí không bị tính lại khi retry hoặc nhận thông điệp lặp.
- Mỗi settlement leg chỉ được quyết toán một lần.
- Tổng các phần thanh toán không vượt số tiền chỉ thị hoặc nghĩa vụ, trừ phần vượt được xử lý như tiền thừa.
- Một nghĩa vụ được trả nhiều lần thì số còn phải thu giảm đúng theo tổng phân bổ, không theo tổng tiền gộp chưa tách phí.
- Một khoản tiền phân bổ nhiều nghĩa vụ thì tổng allocation bằng số tiền được phép phân bổ; phần còn lại ở suspense/unapplied.
- Nhiều giao dịch đồng thời không được cùng sử dụng một số dư/hạn mức cũ.
- Khi phí bên thứ ba đến muộn, không mở lại hoặc ghi lại tiền gốc đã khớp; chỉ cập nhật cấu phần phí.
- Khi một phần chưa rõ kết quả, trạng thái giao dịch cha phản ánh partial/pending/investigating, không ép hoàn tất.

Đo p95/p99 cho thời gian nhận giao dịch đến khi ghép các cấu phần, thời gian cập nhật phí bên thứ ba, thời gian phân bổ khoản thu và thời gian đóng ngoại lệ. SLA phải xác định riêng cho tiền gốc, phí và các phần thanh toán.

## 20. Đối soát cuối ngày

Đối soát cần kết nối:

1. Chỉ thị gốc và số tiền gốc.
2. Giao dịch cha và từng giao dịch/settlement leg.
3. Phí ngân hàng nguồn, thuế và phí bên thứ ba.
4. Số tiền ghi Nợ khách hàng và số tiền thực chuyển.
5. Số tiền người thụ hưởng nhận hoặc khoản bị khấu trừ.
6. Các lần thanh toán và số tiền còn phải thu của từng nghĩa vụ.
7. Các bản ghi phân bổ vào gốc, lãi, phí, hóa đơn hoặc khoản vay.
8. Journal ID, tài khoản tiền gửi/cho vay, clearing và Nostro.
9. Dòng sao kê ngân hàng đại lý và debit advice.
10. Các khoản chưa phân bổ, tiền thừa, tiền thiếu và phí đang chờ.
11. Retry, thông điệp đối tác lặp và giao dịch độc lập.
12. Người xử lý, bằng chứng, quyết định điều chỉnh và thời hạn đóng.

Tổng số tiền gốc, phí và thuế phải giải thích được tổng ghi Nợ khách hàng. Tổng settlement leg phải giải thích được số tiền đã gửi/đã quyết toán/chưa quyết toán/bị trả lại. Tổng allocation phải giải thích được số tiền đã áp dụng vào nghĩa vụ và số tiền còn chưa phân bổ.

Không dùng một bút toán tổng hoặc một dòng phí tổng để che việc thiếu mã chi tiết. Nếu hệ thống ghi sổ tổng hợp theo batch, phải giữ bảng kê chi tiết để truy ngược từng giao dịch, phí và nghĩa vụ.

## 21. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| RC-01 | Một lệnh chuyển tiền có phí ngân hàng và VAT | Tách số tiền gốc, phí, thuế; tổng ghi Nợ khách hàng khớp các cấu phần. |
| RC-02 | Một lệnh có phí ngân hàng trung gian theo OUR | Ghi nhận khoản phí bên thứ ba riêng; không cộng vào thu nhập phí của ngân hàng nguồn. |
| RC-03 | Lệnh SHA bị khấu trừ phí trung gian | Số tiền người nhận thấp hơn số tiền gửi đi theo khoản phí được xác minh; ghi nhận rõ gross/net. |
| RC-04 | Lệnh BEN khấu trừ phí từ tiền chuyển | Tổng ghi Nợ, phí bị khấu trừ và tiền thực nhận được giải thích theo chỉ thị. |
| RC-05 | Phí đại lý được thông báo sau khi tiền gốc hoàn tất | Đóng phần gốc nếu đủ bằng chứng; giữ phí ở trạng thái chờ và liên kết giao dịch cha. |
| RC-06 | Phí được thu riêng sau ngày giao dịch | Có fee component riêng, ngày thu/ngày giá trị và tham chiếu giao dịch gốc. |
| RC-07 | Phí bị thu hai lần do retry cùng lệnh | Phát hiện fee component trùng; chỉ giữ một khoản thu hợp lệ và xử lý hoàn/điều chỉnh khoản thừa. |
| RC-08 | Một giao dịch có nhiều phí với các bên chịu khác nhau | Mỗi phí có bên thu, bên chịu, tài khoản và chứng từ đối soát riêng. |
| RC-09 | Một nghĩa vụ 300 triệu được trả bằng ba giao dịch 100/120/80 triệu | Mỗi giao dịch được ghi nhận riêng; tổng phân bổ đủ 300 triệu và trạng thái nghĩa vụ cập nhật đúng. |
| RC-10 | Sau lần thanh toán đầu 100 triệu của nghĩa vụ 300 triệu | Nghĩa vụ còn 200 triệu; không đánh dấu hoàn tất. |
| RC-11 | Ba lần thanh toán có phí riêng từng lần | Phí từng lần được ghi riêng; không trừ phí khỏi số gốc nghĩa vụ. |
| RC-12 | Một giao dịch nhận 122 triệu trả nhiều nghĩa vụ | Lưu allocation riêng cho từng nghĩa vụ; tổng allocation không vượt số tiền được phân bổ. |
| RC-13 | Khoản thu nhận được nhưng chưa có chỉ thị phân bổ | Ghi nhận chờ phân bổ; không tự giảm khoản vay/hóa đơn theo suy đoán. |
| RC-14 | Một khoản thu có gốc, lãi trong hạn, lãi quá hạn và phí | Phân bổ theo hợp đồng/quy định; từng cấu phần và dư nợ sau thu khớp. |
| RC-15 | Một nghĩa vụ chỉ được thanh toán một phần | Ghi số đã phân bổ và số còn phải thu; không đóng nghĩa vụ. |
| RC-16 | Khách hàng trả thừa nghĩa vụ | Phân bổ phần đến hạn; phần thừa vào tài khoản chờ/hoàn/trả trước theo chỉ thị hợp lệ. |
| RC-17 | Một lệnh 500 triệu có ba settlement leg 300/150/50 triệu, leg cuối pending | Trạng thái giao dịch cha là partial/pending; không đánh dấu hoàn tất toàn bộ. |
| RC-18 | Một settlement leg được gửi lại do timeout | Tra cứu leg gốc; không quyết toán hoặc ghi sổ lần hai. |
| RC-19 | Một lô có nhiều dòng và một dòng bị trả lại | Giữ trạng thái từng dòng; tổng lô phản ánh số hoàn tất, chờ và return. |
| RC-20 | Nhiều giao dịch độc lập cùng số tiền/người nhận | Không tự gộp; mỗi giao dịch giữ mã và phí riêng. |
| RC-21 | Mã tham chiếu khớp nhưng đồng tiền khác | Không tự động đóng; chuyển kiểm tra FX/chứng từ. |
| RC-22 | Số tiền lệch do phí có debit advice hợp lệ | Ghép theo gross/net và bên chịu phí; lưu chứng từ phí. |
| RC-23 | Số tiền lệch nhưng không có chứng từ phí hoặc quy tắc | Giữ ngoại lệ; không áp dụng dung sai tùy tiện. |
| RC-24 | Có nhiều ứng viên cùng khớp số tiền/ngày/người nhận | Không tự chọn; yêu cầu kiểm tra mã tham chiếu và bằng chứng. |
| RC-25 | Một fee component không có giao dịch cha | Đưa vào ngoại lệ; không ghi nhận là phí của giao dịch gần nhất theo suy đoán. |
| RC-26 | Một giao dịch cha có nhiều journal | Liên kết đầy đủ các journal và tổng Nợ/Có; không tạo giao dịch khách hàng mới. |
| RC-27 | Phí ngân hàng đại lý do ngân hàng nguồn chịu | Ghi nhận chi phí/phải trả bên thứ ba theo chính sách; thanh toán và đối soát Nostro riêng. |
| RC-28 | Phí khách hàng đã được ghi nhận phải thu trước | Khi thu, giảm phí phải thu; không ghi nhận thu nhập phí lần hai. |
| RC-29 | Phí được miễn trước khi thu | Không tạo khoản phải thu/thu nhập phí trái quyết định miễn. |
| RC-30 | Phí được hoàn sau khi đã thu | Tạo bút toán hoàn/điều chỉnh liên kết fee component gốc; không sửa xóa lịch sử. |
| RC-31 | Giao dịch đa tiền tệ có phí và chênh lệch tỷ giá | Giữ số tiền/đồng tiền gốc, tỷ giá, số tiền quy đổi, phí và lãi/lỗ tỷ giá riêng. |
| RC-32 | Phí trung gian đến sau khi giao dịch chính đã khớp | Chỉ cập nhật cấu phần phí; không ghi lại hoặc mở lại bút toán tiền gốc nếu không có căn cứ. |
| RC-33 | Một phần tiền bị return, phần còn lại đã quyết toán | Ghi riêng settled/returned/pending; không đánh dấu toàn bộ lệnh thành công hoặc thất bại. |
| RC-34 | Đối soát cuối ngày một nghĩa vụ được thanh toán nhiều lần | Tổng allocation, số còn phải thu, phí từng lần và journal khớp theo kỳ. |
| RC-35 | Đối soát cuối ngày một giao dịch có nhiều khoản phí | Tổng phí theo loại/bên chịu/chứng từ khớp; khoản thiếu chứng từ có chủ sở hữu và hạn xử lý. |
| RC-36 | Tải cao có nhiều phí/settlement/allocation đồng thời | Đo p95/p99; không tạo fee, journal hoặc allocation trùng; tổng tiền và số dư vẫn đúng. |

Ghép một giao dịch với nhiều khoản phí hoặc nhiều phần thanh toán đạt yêu cầu khi ngân hàng xác định đúng số tiền gốc, phí, thuế, số tiền ròng và các phần quyết toán; mọi cấu phần có mã liên kết; nghĩa vụ được giảm theo số tiền thực phân bổ; tiền chưa rõ được giữ ở trạng thái chờ; retry không tạo khoản thu hoặc bút toán lần hai; và đối soát cuối ngày truy được từ giao dịch cha đến từng phí, settlement leg, allocation, journal và dòng sao kê.
