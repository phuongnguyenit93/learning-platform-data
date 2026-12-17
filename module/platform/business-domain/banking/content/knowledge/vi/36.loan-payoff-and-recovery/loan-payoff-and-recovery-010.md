# Thực hành hoàn tất hồ sơ vay có nhiều lần thu hồi và miễn giảm

Hoàn tất hồ sơ một khoản vay sau nhiều lần thu hồi đòi hỏi ngân hàng phải chứng minh được từng khoản tiền đã thu từ đâu, được phân bổ vào nghĩa vụ nào, khoản nào được miễn/giảm theo thẩm quyền và dư nợ còn lại tại ngày tất toán. Hồ sơ chỉ được đóng khi số dư gốc, lãi, phí, chi phí thu hồi và các nghĩa vụ liên quan đã được xử lý; các giao dịch tiền có kết quả cuối; tài sản bảo đảm, bảo lãnh và biện pháp thu hồi được giải quyết theo đúng căn cứ.

Một khoản vay có thể được thu hồi qua nhiều nguồn: khách hàng tự nộp tiền, ngân hàng thu nợ từ tài khoản tiền gửi theo thỏa thuận/quyền hợp lệ, bên bảo lãnh thanh toán hoặc tiền xử lý tài sản bảo đảm. Mỗi lần thu là một giao dịch riêng có chứng từ và ngày giá trị riêng. Không gộp nhiều lần thu thành một khoản duy nhất khiến mất dấu nguồn tiền, thứ tự phân bổ hoặc quyền phê duyệt.

Bài thực hành này dùng một khoản vay VND có nhiều lần thu hồi và một quyết định miễn/giảm một phần lãi quá hạn, phí. Mục tiêu là hoàn tất hồ sơ từ khi xác định số nợ, phê duyệt miễn giảm, thu hồi từng đợt, tính số tiền tất toán cuối, đến đối soát và đóng khoản vay. Các thứ tự phân bổ và số liệu là giả định của tình huống; khi áp dụng thực tế phải theo hợp đồng, pháp luật, chính sách kế toán và quy trình của ngân hàng.

## 1. Phân biệt thu hồi, tất toán, miễn giảm và xóa nợ

Các khái niệm này có tác động khác nhau đến nghĩa vụ và sổ khoản vay:

| Nghiệp vụ | Bản chất | Tác động đến dư nợ |
|---|---|---|
| Thu hồi nợ | Ngân hàng nhận được tiền từ khách hàng, tài khoản được phép thu, bên bảo lãnh hoặc nguồn xử lý tài sản | Giảm nghĩa vụ theo số tiền thực nhận và được phân bổ |
| Thu nợ một phần | Nhận một phần tiền nhưng còn nghĩa vụ chưa thanh toán | Dư nợ/ khoản phải thu giảm theo thành phần được phân bổ; khoản còn lại tiếp tục theo dõi |
| Tất toán | Toàn bộ nghĩa vụ tài chính thuộc phạm vi khoản vay đã được thanh toán hoặc xử lý hợp lệ | Dư nợ và khoản phải thu liên quan về 0 theo ngày hiệu lực |
| Miễn/giảm (waiver) | Ngân hàng có thẩm quyền chấp thuận không thu hoặc giảm một khoản cụ thể | Giảm khoản phải thu được miễn; không phải tiền thu được |
| Cơ cấu lại | Điều chỉnh kỳ hạn, lịch trả hoặc điều kiện khoản vay | Không tự động làm giảm gốc |
| Xóa nợ kế toán | Ghi giảm khoản mục trên sổ theo căn cứ kế toán/rủi ro | Không mặc nhiên chấm dứt quyền đòi nợ hoặc nghĩa vụ pháp lý |
| Miễn nghĩa vụ pháp lý | Chủ nợ chấp thuận giải phóng nghĩa vụ trong phạm vi văn bản có hiệu lực | Chấm dứt quyền đòi phần được miễn theo phạm vi và căn cứ pháp lý |

**Thu hồi bằng tiền** và **miễn giảm** không được cộng chung thành một khoản “đã thu”. Tiền thu làm phát sinh dòng tiền thực tế; miễn giảm làm giảm khoản phải thu theo quyết định. Xóa nợ kế toán cũng không đồng nghĩa với việc ngân hàng đã nhận tiền hoặc đã giải phóng người vay khỏi nghĩa vụ.

## 2. Hồ sơ cần có để hoàn tất khoản vay

Hồ sơ phải liên kết được từ quyết định cấp tín dụng đến từng lần giải ngân, từng lần thu hồi, quyết định miễn giảm và xác nhận tất toán.

| Nhóm hồ sơ | Chứng từ cần kiểm tra | Mục đích |
|---|---|---|
| Cấp tín dụng | Quyết định phê duyệt, hợp đồng, phụ lục, khế ước nhận nợ | Xác định nghĩa vụ gốc/lãi/phí và quyền thu hồi |
| Lịch sử khoản vay | Lịch trả nợ, bảng tính lãi, sao kê dư nợ, lịch sử điều chỉnh | Xác định số nợ theo ngày |
| Thu hồi tự nguyện | Đề nghị trả nợ, lệnh chuyển tiền, sao kê, phiếu thu | Chứng minh tiền khách hàng nộp |
| Thu từ tài khoản | Điều khoản thu nợ/bù trừ, thông báo, chứng từ trích tài khoản | Chứng minh quyền và số tiền đã trích |
| Bảo lãnh | Hợp đồng bảo lãnh, yêu cầu thực hiện bảo lãnh, chứng từ bên bảo lãnh thanh toán | Xác định nghĩa vụ và nguồn thu từ bên bảo lãnh |
| Xử lý tài sản | Hồ sơ pháp lý tài sản, định giá, thông báo xử lý, biên bản bán/đấu giá, chứng từ thu tiền | Chứng minh nguồn tiền xử lý tài sản và chi phí liên quan |
| Miễn/giảm | Đề xuất, căn cứ, phê duyệt, thông báo và văn bản sửa đổi nếu cần | Chứng minh khoản được miễn/giảm đúng thẩm quyền |
| Hạch toán | Bút toán thu gốc/lãi/phí, tài khoản trung gian, bút toán điều chỉnh/hoàn | Đối chiếu sổ cái và sổ khoản vay |
| Tất toán | Báo giá tất toán, chứng từ thanh toán cuối, xác nhận không còn dư nợ | Chứng minh nghĩa vụ đã hoàn tất |
| Giải chấp/đóng | Văn bản giải chấp, trả hồ sơ tài sản, giải phóng bảo lãnh, đóng biện pháp thu hồi | Hoàn thành quyền và nghĩa vụ sau tất toán |

Mỗi chứng từ cần có mã khoản vay, ngày lập, ngày hiệu lực, số tiền, đồng tiền, bên liên quan và người phê duyệt/kiểm tra theo yêu cầu. Không dùng ảnh chụp thông báo chuyển tiền thay cho sao kê hoặc xác nhận giao dịch cuối cùng nếu quy trình yêu cầu bằng chứng ghi sổ.

### 2.1. Chuỗi tham chiếu hồ sơ

Một chuỗi truy vết điển hình:

**Mã khách hàng → Mã hồ sơ tín dụng → Mã quyết định → Mã hợp đồng → Mã khế ước → Mã khoản vay → Mã lần thu hồi → Mã bút toán → Mã quyết định miễn giảm → Mã xác nhận tất toán.**

Nếu có nhiều nguồn thu, mỗi nguồn có mã giao dịch riêng và phải nối về cùng khoản vay. Không dùng một mã giao dịch chung cho tiền khách hàng tự nộp, tiền trích tài khoản, tiền bảo lãnh và tiền bán tài sản.

## 3. Xác định số nghĩa vụ tại ngày chốt

Trước khi phê duyệt miễn giảm hoặc phân bổ các khoản thu hồi, ngân hàng cần lập bảng xác định nghĩa vụ tại một ngày chốt cụ thể. Bảng phải tách gốc, lãi trong hạn, lãi quá hạn/chậm trả, phí, chi phí thu hồi và khoản đã thu nhưng đang chờ phân bổ.

### 3.1. Các thành phần nghĩa vụ

- **Gốc:** số tiền đã giải ngân còn phải thu.
- **Lãi trong hạn:** lãi phát sinh theo dư nợ và lãi suất trong hạn.
- **Lãi quá hạn/lãi chậm trả:** khoản lãi phát sinh theo căn cứ hợp đồng và quy định áp dụng.
- **Phí:** phí quản lý, phí trả nợ trước hạn, phí dịch vụ hoặc khoản thu hợp lệ khác.
- **Chi phí thu hồi:** chi phí xử lý tài sản, định giá, bảo quản, tố tụng hoặc chi phí khác nếu hợp đồng/pháp luật cho phép thu hồi từ khách hàng.
- **Tiền chờ phân bổ:** tiền đã nhận nhưng chưa xác định được khoản vay, nghĩa vụ hoặc ngày giá trị.
- **Khoản được miễn/giảm:** phần nghĩa vụ được phê duyệt không thu; phải ghi riêng để không nhầm với tiền đã thu.

### 3.2. Bảng xác định nợ

Giả sử tại ngày chốt D0, khoản vay có số liệu:

| Thành phần | Số tiền (VND) |
|---|---:|
| Gốc còn lại | 500.000.000 |
| Lãi đến hạn | 30.000.000 |
| Lãi quá hạn | 10.000.000 |
| Phí đến hạn | 5.000.000 |
| Chi phí thu hồi hợp lệ | 3.000.000 |
| **Tổng nghĩa vụ trước miễn giảm** | **548.000.000** |

Số liệu này là số dư tại D0, đã đối chiếu với sổ khoản vay và chứng từ. Nếu có tiền đã nhận nhưng chưa phân bổ, phải trình bày riêng; không tự trừ khỏi tổng nghĩa vụ trước khi xác định giao dịch thuộc khoản vay và ngày giá trị.

### 3.3. Kiểm tra lãi tại ngày chốt

Lãi phải được tính theo dư nợ chịu lãi từng ngày, lãi suất có hiệu lực, cơ sở ngày và quy tắc làm tròn. Không dùng số lãi của kỳ trước nếu đã có thu nợ hoặc thay đổi lãi suất trong kỳ.

Với khoản vay có nhiều lần giải ngân/khế ước, cần tính lãi riêng theo dư nợ và ngày giá trị của từng phần. Khi thu hồi một phần gốc, lãi tương lai phải tính trên dư nợ sau thu; không tiếp tục tính trên gốc cũ.

## 4. Phê duyệt miễn/giảm trước khi thu hồi

Miễn/giảm phải được phân biệt theo loại nghĩa vụ, số tiền, phạm vi và thời gian hiệu lực. Quyết định cần nêu rõ khoản nào được miễn, khoản nào vẫn phải thu và ai có thẩm quyền chấp thuận.

### 4.1. Tình huống miễn giảm

Trong ví dụ này, cấp có thẩm quyền chấp thuận:

- Miễn 5.000.000 VND lãi quá hạn.
- Giảm 2.000.000 VND trong tổng phí 5.000.000 VND.
- Không miễn gốc.
- Không miễn 30.000.000 VND lãi đến hạn.
- Không miễn 3.000.000 VND chi phí thu hồi hợp lệ.

Sau quyết định:

| Thành phần | Trước miễn giảm | Được miễn/giảm | Còn phải thu |
|---|---:|---:|---:|
| Gốc | 500.000.000 | 0 | 500.000.000 |
| Lãi đến hạn | 30.000.000 | 0 | 30.000.000 |
| Lãi quá hạn | 10.000.000 | 5.000.000 | 5.000.000 |
| Phí | 5.000.000 | 2.000.000 | 3.000.000 |
| Chi phí thu hồi | 3.000.000 | 0 | 3.000.000 |
| **Tổng** | **548.000.000** | **7.000.000** | **541.000.000** |

Quyết định miễn giảm làm tổng khoản phải thu giảm 7 triệu đồng; không tạo dòng tiền 7 triệu đồng và không giảm gốc. Hồ sơ phải ghi rõ lý do, điều khoản/căn cứ, người đề xuất, người thẩm định, người phê duyệt và ngày hiệu lực.

### 4.2. Phân biệt miễn giảm theo hợp đồng và ngoại lệ

- **Miễn theo hợp đồng/chương trình:** áp dụng khi khách hàng đáp ứng điều kiện đã có hiệu lực; không cần quyết định cá biệt nếu chính sách quy định tự động.
- **Giảm theo thẩm quyền:** cấp được phân quyền chấp thuận giảm một phần trong giới hạn.
- **Miễn ngoại lệ:** cần hồ sơ đề xuất, lý do, tác động và phê duyệt cấp có thẩm quyền.
- **Miễn gốc:** là quyết định đặc biệt có tác động trực tiếp đến nghĩa vụ gốc; không suy ra từ quyết định miễn lãi/phí.

Không sửa số dư bằng cách nhập trực tiếp một con số thấp hơn mà thiếu quyết định và bút toán. Không áp dụng miễn giảm hồi tố nếu quyết định không nêu rõ phạm vi và ngày hiệu lực.

### 4.3. Phạm vi quyết định miễn giảm

Quyết định nên thể hiện:

- Mã khoản vay và khách hàng.
- Loại nghĩa vụ được miễn/giảm.
- Số tiền hoặc tỷ lệ được miễn/giảm.
- Số tiền còn phải thu.
- Kỳ/ngày phát sinh bị ảnh hưởng.
- Lý do và bằng chứng.
- Ngày hiệu lực và thời hạn áp dụng.
- Điều kiện kèm theo, nếu có.
- Người đề xuất, người rà soát và cấp phê duyệt.
- Cách xử lý nếu khách hàng không hoàn thành điều kiện kèm theo.

Miễn 5 triệu đồng lãi quá hạn tại D0 không có nghĩa miễn lãi quá hạn phát sinh sau D0. Nếu ngân hàng muốn miễn thêm khoản phát sinh tương lai, quyết định phải nêu rõ.

## 5. Thứ tự phân bổ các lần thu hồi

Thứ tự phân bổ phải căn cứ hợp đồng và quy định áp dụng. Để thực hành số liệu, tình huống này giả định thứ tự:

1. Chi phí thu hồi hợp lệ.
2. Phí đến hạn còn phải thu.
3. Lãi quá hạn còn phải thu.
4. Lãi đến hạn.
5. Gốc.

Đây chỉ là thứ tự giả định của ca thực hành. Một ngân hàng hoặc sản phẩm khác có thể quy định thứ tự khác, ví dụ ưu tiên lãi, gốc hoặc khoản đến hạn lâu nhất. Khi xử lý thực tế phải dùng đúng điều khoản và căn cứ pháp lý; không áp dụng thứ tự trong ví dụ như quy tắc chung.

Mỗi lần thu cần lưu:

- Nguồn tiền và chủ thể thanh toán.
- Mã giao dịch và ngày giá trị.
- Tổng số tiền nhận, đồng tiền và tài khoản nhận.
- Số tiền phân bổ cho từng loại nghĩa vụ.
- Số dư trước và sau từng thành phần.
- Số còn phải thu sau giao dịch.
- Bằng chứng giao dịch thành công và người kiểm tra.

## 6. Thực hành ba lần thu hồi từ ba nguồn

Sau miễn giảm, tổng nghĩa vụ còn phải thu là 541.000.000 VND. Khoản vay được thu hồi qua ba lần:

- Lần 1: khách hàng tự chuyển 40.000.000 VND.
- Lần 2: ngân hàng thu 70.000.000 VND từ tài khoản tiền gửi của khách hàng theo quyền thu/bù trừ đã được xác lập hợp lệ.
- Lần 3: ngân hàng nhận 100.000.000 VND tiền thu ròng từ xử lý tài sản bảo đảm; hồ sơ bán tài sản và chi phí liên quan được đối chiếu riêng.

### 6.1. Lần thu hồi 1 — khách hàng tự chuyển 40 triệu đồng

Theo thứ tự giả định, phân bổ:

| Thành phần | Trước thu | Thu lần 1 | Còn lại |
|---|---:|---:|---:|
| Chi phí thu hồi | 3.000.000 | 3.000.000 | 0 |
| Phí | 3.000.000 | 3.000.000 | 0 |
| Lãi quá hạn | 5.000.000 | 5.000.000 | 0 |
| Lãi đến hạn | 30.000.000 | 29.000.000 | 1.000.000 |
| Gốc | 500.000.000 | 0 | 500.000.000 |
| **Tổng** | **541.000.000** | **40.000.000** | **501.000.000** |

Lần thu đầu đã thanh toán hết chi phí, phí và lãi quá hạn; còn 1 triệu đồng lãi đến hạn và 500 triệu đồng gốc. Dư nợ gốc chưa giảm.

### 6.2. Lần thu hồi 2 — thu 70 triệu từ tài khoản tiền gửi

Ngân hàng chỉ được trích/bù trừ khi có căn cứ hợp đồng, ủy quyền hoặc quyền pháp lý phù hợp; phải đáp ứng yêu cầu thông báo và giới hạn áp dụng. Giả sử giao dịch 70 triệu đồng đã được thực hiện hợp lệ.

Phân bổ:

| Thành phần | Trước thu | Thu lần 2 | Còn lại |
|---|---:|---:|---:|
| Lãi đến hạn | 1.000.000 | 1.000.000 | 0 |
| Gốc | 500.000.000 | 69.000.000 | 431.000.000 |
| **Tổng** | **501.000.000** | **70.000.000** | **431.000.000** |

Sau lần thu thứ hai:

- Lãi đến hạn đã được thanh toán đủ.
- Gốc giảm từ 500 triệu xuống 431 triệu đồng.
- Tổng nghĩa vụ còn lại là 431 triệu đồng, chưa tính lãi mới phát sinh sau ngày giá trị.

### 6.3. Lần thu hồi 3 — 100 triệu đồng từ xử lý tài sản bảo đảm

Giả sử ngân hàng hoàn tất xử lý tài sản theo hợp đồng và quy định, nhận 100.000.000 VND tiền thu ròng được phép dùng trả nợ. Hồ sơ phải có chứng từ bán/đấu giá, xác nhận tiền vào, bảng tính chi phí và căn cứ phân bổ.

| Thành phần | Trước thu | Thu lần 3 | Còn lại |
|---|---:|---:|---:|
| Gốc | 431.000.000 | 100.000.000 | 331.000.000 |
| **Tổng** | **431.000.000** | **100.000.000** | **331.000.000** |

Sau ba lần thu hồi:

- Tổng tiền đã thu: 40 + 70 + 100 = 210 triệu đồng.
- Gốc đã thu: 69 + 100 = 169 triệu đồng.
- Gốc còn lại: 500 - 169 = 331 triệu đồng.
- Lãi đến hạn, lãi quá hạn, phí và chi phí thu hồi trong bảng đã được thanh toán hoặc miễn/giảm đúng phạm vi.

Không coi 100 triệu tiền xử lý tài sản là giảm gốc ngay từ lúc có quyết định bán. Chỉ ghi nhận khi tiền được nhận và phân bổ theo ngày giá trị. Nếu số 100 triệu là tiền thu gộp trước chi phí, phải trừ/ghi nhận chi phí theo thứ tự được phép trước khi xác định số tiền ròng dùng trả nợ.

## 7. Tính số tiền tất toán cuối

Sau lần thu hồi thứ ba, gốc còn 331.000.000 VND. Giả sử khách hàng thanh toán tất toán sau 30 ngày, lãi suất trong hạn đang áp dụng là 12%/năm, cơ sở actual/365, không có khoản thu/chi khác và lãi được tính trên gốc 331 triệu trong đủ 30 ngày.

\[
L = 331.000.000 \times 12\% \times \frac{30}{365}
= 3.264.657,53\ \text{VND}
\]

Giả sử làm tròn đến đồng theo quy tắc của ngân hàng, lãi cần thu là 3.264.658 VND. Số tiền báo tất toán:

| Thành phần | Số tiền |
|---|---:|
| Gốc còn lại | 331.000.000 |
| Lãi đến ngày tất toán | 3.264.658 |
| Lãi quá hạn còn phải thu | 0 |
| Phí còn phải thu | 0 |
| Chi phí thu hồi còn phải thu | 0 |
| **Tổng tiền tất toán** | **334.264.658** |

Báo giá phải ghi ngày giá trị dự kiến và thời hạn hiệu lực. Nếu khách hàng thanh toán muộn hơn 30 ngày, ngân hàng tính lại lãi đến ngày giá trị thực tế; không dùng báo giá cũ để đóng khoản vay nếu số tiền đã thay đổi.

### 7.1. Sau khi nhận đủ tiền tất toán

Khi nhận đủ 334.264.658 VND và phân bổ:

- 3.264.658 VND thanh toán lãi phát sinh.
- 331.000.000 VND thanh toán gốc.
- Dư nợ gốc còn 0.
- Lãi và các khoản phải thu liên quan còn 0.
- Khoản vay đủ điều kiện chuyển sang trạng thái chờ hoàn tất thủ tục đóng, sau khi kiểm tra nghĩa vụ ngoài sổ khoản vay.

Nếu khách hàng chỉ nộp 334 triệu đồng, còn thiếu 264.658 VND theo báo giá này. Không đánh dấu tất toán toàn bộ khi còn khoản phải thu, trừ khi có quyết định miễn/giảm hợp lệ cho phần thiếu.

## 8. Bút toán các lần thu hồi và miễn giảm

Tên tài khoản và cách ghi nhận cụ thể phụ thuộc sơ đồ tài khoản, chính sách kế toán và trạng thái ghi nhận trước đó. Bảng dưới đây là bút toán minh họa theo nguyên tắc phân tách gốc, lãi, phí và chi phí; không thay thế hướng dẫn hạch toán chính thức của ngân hàng.

### 8.1. Ghi nhận quyết định miễn/giảm

Giả sử 5 triệu đồng lãi quá hạn và 2 triệu đồng phí đã được ghi nhận phải thu. Khi có quyết định miễn/giảm có hiệu lực, ngân hàng điều chỉnh các khoản phải thu tương ứng:

| Nội dung | Nợ minh họa | Có minh họa |
|---|---|---|
| Miễn 5 triệu lãi quá hạn | Tài khoản điều chỉnh doanh thu lãi/chi phí hoặc dự phòng theo chính sách | Lãi phải thu quá hạn 5.000.000 |
| Giảm 2 triệu phí | Tài khoản giảm trừ doanh thu phí/chi phí theo chính sách | Phải thu phí 2.000.000 |

Tài khoản Nợ cụ thể phụ thuộc việc khoản lãi/phí đã ghi nhận doanh thu, đã dự phòng hay đang theo dõi ngoại bảng. Không tự chọn một tài khoản điều chỉnh chung cho mọi trường hợp.

### 8.2. Thu hồi lần 1 — 40 triệu đồng

Theo phân bổ giả định:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi/tiền thanh toán nhận từ khách hàng | 40.000.000 | |
| Chi phí thu hồi phải thu | | 3.000.000 |
| Phải thu phí | | 3.000.000 |
| Lãi phải thu quá hạn | | 5.000.000 |
| Lãi phải thu trong hạn | | 29.000.000 |
| **Tổng** | **40.000.000** | **40.000.000** |

Gốc không thay đổi trong lần thu này.

### 8.3. Thu hồi lần 2 — 70 triệu đồng từ tài khoản tiền gửi

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng bị trích/bù trừ | 70.000.000 | |
| Lãi phải thu trong hạn | | 1.000.000 |
| Cho vay khách hàng – dư nợ gốc | | 69.000.000 |
| **Tổng** | **70.000.000** | **70.000.000** |

Chứng từ phải thể hiện quyền trích/bù trừ, thông báo theo quy định và mã giao dịch liên kết với khoản vay.

### 8.4. Thu hồi lần 3 — 100 triệu đồng tiền xử lý tài sản

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền thanh toán nhận từ xử lý tài sản | 100.000.000 | |
| Cho vay khách hàng – dư nợ gốc | | 100.000.000 |
| **Tổng** | **100.000.000** | **100.000.000** |

Nếu tiền bán tài sản được nhận qua tài khoản trung gian, cần ghi nhận và đối chiếu cả bước nhận tiền, thanh toán chi phí hợp lệ và chuyển số tiền ròng vào khoản vay. Không ghi giảm gốc theo giá bán trước khi tiền được nhận.

### 8.5. Thu tất toán cuối — 334.264.658 VND

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi/tiền thanh toán | 334.264.658 | |
| Lãi phải thu | | 3.264.658 |
| Cho vay khách hàng – dư nợ gốc | | 331.000.000 |
| **Tổng** | **334.264.658** | **334.264.658** |

Sau bút toán, sổ khoản vay phải thể hiện gốc, lãi và phí còn phải thu bằng 0. Nếu có khoản tiền đang chờ, tranh chấp hoặc nghĩa vụ ngoài sổ, khoản vay chưa được đóng hoàn toàn cho đến khi được xử lý.

## 9. Đối soát nguồn thu và thứ tự phân bổ

Đối soát phải chứng minh tổng tiền thu hồi bằng tổng các lần thu có kết quả cuối và phân bổ đúng thành phần nghĩa vụ.

### 9.1. Bảng tổng hợp thu hồi

| Lần | Nguồn | Số tiền thu | Phí/chi phí/lãi | Gốc giảm |
|---|---|---:|---:|---:|
| 1 | Khách hàng tự chuyển | 40.000.000 | 40.000.000 | 0 |
| 2 | Thu từ tài khoản tiền gửi | 70.000.000 | 1.000.000 lãi | 69.000.000 |
| 3 | Tiền xử lý tài sản, số ròng | 100.000.000 | 0 | 100.000.000 |
| Cuối | Khách hàng tất toán | 334.264.658 | 3.264.658 lãi | 331.000.000 |
| **Tổng** | | **544.264.658** | **44.264.658** | **500.000.000** |

Trong tổng 44.264.658 VND ngoài gốc có 3 triệu chi phí thu hồi, 3 triệu phí còn phải thu sau miễn giảm, 5 triệu lãi quá hạn còn phải thu sau miễn giảm, 30 triệu lãi đến hạn và 3.264.658 VND lãi phát sinh sau lần thu thứ ba. Tổng các khoản này bằng 44.264.658 VND.

Tổng nghĩa vụ ban đầu 548 triệu đồng cộng lãi phát sinh mới 3.264.658 VND, trừ miễn giảm 7 triệu đồng, bằng tổng tiền thực thu 544.264.658 VND:

\[
548.000.000 + 3.264.658 - 7.000.000
= 544.264.658\ \text{VND}
\]

Đẳng thức này là phép kiểm tra tổng hợp cho tình huống. Nếu số tiền không khớp, cần tìm khoản thu chưa phân bổ, bút toán trùng, miễn giảm chưa ghi nhận, lãi tính sai ngày hoặc chi phí xử lý tài sản chưa được đối chiếu.

### 9.2. Đối soát từng nguồn

- **Khách hàng tự chuyển:** sao kê tài khoản nguồn, mã thanh toán, tài khoản nhận, ngày giá trị và thông tin người nộp.
- **Thu từ tài khoản tiền gửi:** căn cứ quyền thu/bù trừ, thông báo, số tiền trích, tài khoản bị trích và bút toán.
- **Xử lý tài sản:** quyết định xử lý, hồ sơ bán/đấu giá, biên bản bàn giao, tiền bán gộp, chi phí hợp lệ, số tiền ròng và ngày ngân hàng nhận.
- **Tất toán cuối:** báo giá có hiệu lực, xác nhận khách hàng, số tiền thực nhận, bút toán phân bổ và xác nhận số dư bằng 0.

### 9.3. Đối soát miễn giảm

Đối chiếu quyết định miễn/giảm với:

- Số dư lãi quá hạn/phí trước miễn.
- Số tiền được duyệt miễn/giảm.
- Loại nghĩa vụ và kỳ bị ảnh hưởng.
- Ngày hiệu lực.
- Bút toán điều chỉnh khoản phải thu.
- Số còn phải thu sau điều chỉnh.
- Thông báo khách hàng và người phê duyệt.

Không cộng 7 triệu đồng miễn giảm vào tiền thu. Báo cáo phải tách số tiền thực thu 544.264.658 VND và số nghĩa vụ được miễn/giảm 7.000.000 VND.

## 10. Xử lý tài sản bảo đảm và bảo lãnh sau thu hồi

Khoản vay được tất toán về mặt sổ khoản vay chưa đồng nghĩa mọi biện pháp bảo đảm đã tự động chấm dứt. Cần xác định:

- Tài sản đã được xử lý toàn bộ hay còn tài sản bảo đảm khác.
- Có tài sản dư cần giải chấp/trả lại không.
- Có nghĩa vụ khác được bảo đảm chung bằng tài sản đó không.
- Bên bảo lãnh còn nghĩa vụ nào khác theo văn bản bảo lãnh không.
- Hồ sơ gốc đang do ngân hàng, cơ quan đăng ký hay bên thứ ba giữ.
- Có tranh chấp, phong tỏa, kê biên hoặc lệnh của cơ quan có thẩm quyền không.

Nếu tài sản đã được bán để thu hồi nợ, hồ sơ phải có bằng chứng chuyển quyền, bàn giao và xử lý tiền bán. Nếu còn tài sản khác bảo đảm riêng cho khoản vay đã tất toán, thực hiện giải chấp theo phạm vi nghĩa vụ được giải phóng và không ảnh hưởng nghĩa vụ khác.

Với bảo lãnh, cần lập xác nhận hoàn thành nghĩa vụ hoặc văn bản giải phóng theo điều khoản. Không tự hủy bảo lãnh trên hệ thống chỉ vì dư nợ gốc bằng 0 nếu vẫn còn phí, lãi, chi phí hoặc nghĩa vụ khác thuộc phạm vi bảo lãnh.

## 11. Hoàn tất và đóng hồ sơ khoản vay

Chỉ đóng hồ sơ sau khi hoàn thành cả đối soát tài chính và các thủ tục liên quan.

### 11.1. Điều kiện đóng

- Dư nợ gốc bằng 0.
- Lãi trong hạn, lãi quá hạn và lãi chậm trả còn phải thu bằng 0.
- Phí và chi phí thu hồi còn phải thu bằng 0 hoặc đã được miễn hợp lệ.
- Không còn tiền đang chờ phân bổ, hoàn trả hoặc tra soát chưa có kết quả.
- Không còn lệnh thu nợ/FX/clearing đang xử lý liên quan đến khoản vay.
- Bút toán thu hồi, miễn giảm, hoàn/đảo đã ghi sổ và đối chiếu.
- Tài sản bảo đảm, bảo lãnh và biện pháp pháp lý đã được xử lý theo phạm vi.
- Khách hàng đã được thông báo kết quả tất toán.
- Báo cáo và trạng thái khoản vay được cập nhật theo quy định.

### 11.2. Trạng thái hồ sơ

| Trạng thái | Ý nghĩa |
|---|---|
| Đang thu hồi | Còn nghĩa vụ và đang thực hiện các biện pháp thu |
| Thu hồi một phần | Đã nhận tiền nhưng còn dư nợ/nghĩa vụ |
| Chờ miễn giảm | Đang trình phê duyệt; số dư chưa được điều chỉnh nếu chưa có quyết định |
| Đã miễn giảm một phần | Khoản phải thu đã điều chỉnh theo quyết định; vẫn còn nghĩa vụ khác |
| Chờ báo giá tất toán | Đang xác định gốc/lãi/phí đến ngày dự kiến |
| Chờ thanh toán cuối | Đã gửi báo giá, chưa nhận đủ tiền |
| Chờ đối soát | Tiền đã nhận hoặc một chân giao dịch chưa có kết quả cuối |
| Đủ điều kiện tất toán | Nghĩa vụ tài chính đã được xử lý, đang hoàn tất thủ tục liên quan |
| Chờ giải chấp/giải phóng bảo lãnh | Dư nợ đã xử lý nhưng thủ tục tài sản/bảo lãnh còn mở |
| Đã đóng | Tất cả điều kiện đóng đã hoàn tất và được kiểm tra |

Không chuyển từ “chờ thanh toán cuối” sang “đã đóng” chỉ dựa trên thông báo khách hàng đã chuyển tiền. Cần xác nhận tiền vào, bút toán và số dư cuối.

### 11.3. Chứng từ sau tất toán

Tùy sản phẩm và quy định, khách hàng có thể nhận:

- Xác nhận tất toán/không còn dư nợ.
- Sao kê lịch sử thu hồi và phân bổ.
- Thông báo miễn/giảm đã áp dụng.
- Văn bản giải chấp hoặc trả lại giấy tờ tài sản.
- Văn bản giải phóng nghĩa vụ bảo lãnh.
- Xác nhận kết thúc biện pháp thu hồi hoặc hồ sơ pháp lý liên quan.

Thông tin báo cáo tín dụng, trạng thái khoản vay và lưu trữ hồ sơ phải được cập nhật theo thời hạn, chuẩn dữ liệu và quy định hiện hành. Không tự xóa lịch sử quá hạn hoặc lịch sử thu hồi đã phát sinh.

## 12. Phân biệt retry một lần thu với hai lần thu hồi hợp lệ

Trong thu hồi nợ, khách hàng hoặc nhân viên có thể gửi lại yêu cầu thanh toán do không nhận được xác nhận. Ngân hàng phải phân biệt retry của cùng chỉ thị với hai khoản thu độc lập.

**Retry cùng một lệnh:** cùng mã yêu cầu gốc, cùng khoản vay, nguồn tiền, số tiền, đồng tiền, ngày giá trị và chỉ thị đã xác thực. Lần gửi lại phải tra cứu trạng thái lệnh gốc; không trích tiền, ghi giảm gốc, thu lãi/phí hoặc cập nhật trạng thái tất toán lần hai.

**Hai lần thu hồi hợp lệ:** có hai chỉ thị độc lập hoặc hai căn cứ thu hợp lệ, mỗi giao dịch có mã riêng và nguồn tiền riêng. Ví dụ khách hàng tự chuyển 40 triệu đồng, sau đó ngân hàng thu 70 triệu đồng từ tài khoản tiền gửi theo quyền bù trừ đã được xác lập. Đây là hai lần thu khác nguồn, dù cùng làm giảm nghĩa vụ của một khoản vay.

| Dấu hiệu | Retry cùng lệnh | Hai lần thu hồi hợp lệ |
|---|---|---|
| Mã yêu cầu gốc | Cùng mã | Hai mã riêng |
| Chỉ thị/căn cứ | Một chỉ thị được gửi lại | Hai chỉ thị hoặc căn cứ thu độc lập |
| Nguồn tiền | Cùng nguồn và cùng khoản thanh toán | Có thể khác nguồn |
| Tác động số dư | Một lần phân bổ | Mỗi lần phân bổ theo số tiền thực nhận |
| Miễn giảm | Không áp dụng lại | Áp dụng đúng phạm vi còn hiệu lực |
| Trạng thái khoản vay | Một kết quả cuối cho lệnh gốc | Cập nhật sau từng lần thu |
| Đối soát | Nối mọi lần gửi về mã gốc | Đối chiếu riêng từng mã và nguồn |

Không kết luận hai lần thu là retry chỉ vì cùng số tiền hoặc cùng khoản vay. Cũng không coi hai thông điệp khác mã là hai lần thu hợp lệ nếu không có hai chỉ thị/căn cứ độc lập.

## 13. Timeout và giao dịch thu hồi chưa rõ kết quả

Timeout có thể xảy ra khi khách hàng chuyển tiền, khi ngân hàng trích tài khoản, khi nhận tiền bán tài sản hoặc khi ghi sổ khoản vay. Một chân giao dịch thành công không có nghĩa toàn bộ giao dịch đã hoàn tất.

Thông tin cần tra cứu:

- Mã yêu cầu thu nợ gốc.
- Mã lệnh thanh toán và tài khoản nguồn.
- Sao kê tài khoản nguồn và tài khoản nhận.
- Mã tham chiếu ngân hàng trung gian/clearing/settlement.
- Mã quyết định trích/bù trừ hoặc hồ sơ bán tài sản.
- Tài khoản chờ, tài khoản trung gian và khoản tiền chưa phân bổ.
- Bút toán Nợ/Có và ngày giá trị.
- Số dư khoản vay trước/sau và lịch sử phân bổ.
- Trạng thái miễn/giảm và số phí/lãi được điều chỉnh.

Nếu tiền đã vào ngân hàng nhưng chưa phân bổ, giữ khoản tiền ở trạng thái chờ theo chính sách; không ghi giảm gốc hai lần. Nếu giao dịch thất bại cuối cùng, xử lý hoàn/đảo và cập nhật lại nghĩa vụ. Nếu chưa rõ, giữ trạng thái tra soát, không yêu cầu khách hàng gửi lại cùng lệnh và không đánh dấu tất toán.

### 13.1. Hai lệnh độc lập cùng trừ một tài khoản

Nếu khách hàng chủ động xác nhận hai khoản thu riêng, mỗi lệnh có mã riêng, tài khoản có thể bị trừ hai lần. Ngân hàng cần kiểm tra:

- Hai chỉ thị có xác thực riêng không.
- Số dư khả dụng tại thời điểm từng lệnh.
- Nghĩa vụ còn phải thu sau lệnh thứ nhất.
- Lệnh thứ hai có thuộc cùng kỳ hay một nghĩa vụ khác.
- Tiền thừa được hoàn, giữ chờ hoặc phân bổ vào gốc theo chỉ thị nào.

Nếu lệnh thứ nhất đã tất toán toàn bộ khoản vay, lệnh thứ hai không được tự động ghi giảm gốc âm hoặc ghi nhận thêm một khoản thu nợ. Phải xác định đây là khoản thu thừa và xử lý hoàn/đối soát theo căn cứ.

## 14. Ngoại lệ nghiệp vụ

| Ngoại lệ | Rủi ro | Cách xử lý |
|---|---|---|
| Miễn giảm chưa được phê duyệt | Giảm khoản phải thu ngoài thẩm quyền | Giữ số dư theo hợp đồng đến khi có quyết định |
| Quyết định miễn không rõ kỳ/nghĩa vụ | Miễn sai hoặc quá phạm vi | Làm rõ loại tiền, kỳ, số tiền và ngày hiệu lực |
| Miễn lãi nhưng ghi giảm gốc | Sai dư nợ | Đảo bút toán và ghi nhận đúng thành phần |
| Thu hồi từ tài khoản không đủ căn cứ | Trích tiền trái quyền | Dừng giao dịch, xác minh hợp đồng/ủy quyền/quyền pháp lý |
| Tiền bán tài sản là số gộp | Ghi giảm gốc trước chi phí | Đối chiếu giá bán, chi phí hợp lệ và tiền ròng |
| Thu tiền nhưng chưa rõ khoản vay | Phân bổ sai khách hàng/khoản vay | Theo dõi tài khoản chờ, xác minh mã khoản vay |
| Phân bổ sai thứ tự | Còn sai khoản lãi/phí/gốc | Tính lại theo hợp đồng và điều chỉnh có dấu vết |
| Lãi tính đến sai ngày | Báo giá tất toán thiếu/thừa | Tính lại theo ngày giá trị và cơ sở ngày |
| Phí/chi phí đã được miễn nhưng vẫn thu | Thu vượt nghĩa vụ | Hoàn/điều chỉnh theo quyết định |
| Thu hồi nhiều lần bị gộp | Mất nguồn và ngày giá trị | Giữ mã riêng từng lần thu và bảng phân bổ |
| Retry cùng lệnh | Trừ tiền/giảm gốc hai lần | Tra cứu mã gốc và trạng thái cuối trước khi gửi lại |
| Hai lần thu hợp lệ bị coi là trùng | Bỏ sót khoản thu | Xác minh chỉ thị và nguồn độc lập |
| Giao dịch timeout | Thu lại tiền hoặc đóng sai | Tra soát mã giao dịch, sao kê, clearing và sổ khoản vay |
| Dư nợ bằng 0 nhưng còn phí/chi phí | Đóng hồ sơ sớm | Kiểm tra toàn bộ nghĩa vụ tài chính |
| Tất toán nhưng tài sản chưa giải chấp | Quyền tài sản chưa hoàn tất | Theo dõi thủ tục giải chấp/giải phóng riêng |
| Xóa nợ kế toán bị hiểu là miễn nghĩa vụ | Bỏ quyền thu hồi không đúng | Phân biệt write-off với miễn nghĩa vụ pháp lý |

## 15. Yêu cầu khi tải cao

Cuối tháng, cuối quý hoặc sau một đợt xử lý tài sản, ngân hàng có thể nhận nhiều khoản thu hồi và yêu cầu miễn giảm cùng lúc. Quy trình phải bảo đảm số dư và quyền phê duyệt không bị sai do xử lý đồng thời.

- **Độ trễ xác định nợ:** đo thời gian từ yêu cầu báo số dư đến khi tính xong gốc, lãi, phí và chi phí theo ngày giá trị; theo dõi SLA, p95/p99.
- **Độ trễ ghi nhận thu:** đo từ khi tiền được xác nhận đến khi phân bổ vào khoản vay và cập nhật số dư.
- **Tính đúng số dư:** từng khoản thu chỉ được phân bổ một lần; miễn giảm không được ghi nhận như tiền mặt; gốc chỉ giảm theo tiền thực nhận được phân bổ hoặc nghiệp vụ hợp lệ khác.
- **Xử lý đồng thời:** hai nguồn thu cùng vào một khoản vay phải được phân bổ trên số dư mới nhất; không để cùng một nghĩa vụ bị thu trùng hoặc dư nợ âm.
- **Kiểm soát phê duyệt:** yêu cầu miễn/giảm đang chờ duyệt không được áp dụng như đã được chấp thuận.
- **Retry an toàn:** cùng mã lệnh không tạo lần trích, lần thu hoặc bút toán thứ hai.
- **Kết quả chưa rõ:** tra cứu tài khoản nguồn, tài khoản trung gian, clearing/settlement và sổ khoản vay trước khi gửi lại.
- **Đối soát nhiều nguồn:** so sánh tiền khách hàng nộp, tiền bù trừ, tiền bảo lãnh, tiền bán tài sản, chi phí và khoản phải thu.
- **Đóng khoản vay:** không cho đóng khi còn lệnh pending, khoản tiền chưa phân bổ, nghĩa vụ ngoài sổ hoặc thủ tục bảo đảm chưa hoàn tất.
- **Lịch sử kiểm toán:** lưu phiên bản bảng nợ, quyết định miễn giảm, từng lần thu, bút toán và người phê duyệt.

SLA cần phân biệt thời gian lập bảng nợ, phê duyệt miễn giảm, nhận tiền, phân bổ, phát hành báo giá tất toán và xác nhận đóng. Phản hồi “đã nhận lệnh” không phải bằng chứng đã thu hồi thành công.

## 16. Tiêu chí nghiệm thu nghiệp vụ

Quy trình hoàn tất hồ sơ vay có nhiều lần thu hồi và miễn giảm được nghiệm thu khi đáp ứng:

1. **Đúng hồ sơ gốc:** mỗi lần thu và quyết định miễn giảm truy được hợp đồng, khế ước và mã khoản vay.
2. **Đúng bảng nợ:** gốc, lãi trong hạn, lãi quá hạn, phí và chi phí được xác định tại ngày chốt riêng.
3. **Đúng ngày giá trị:** lãi được tính đến ngày giá trị của từng lần thu; không dùng ngày gửi lệnh thay ngày ghi nhận nếu không có căn cứ.
4. **Miễn giảm đúng thẩm quyền:** có lý do, số tiền, loại nghĩa vụ, kỳ, ngày hiệu lực và cấp duyệt.
5. **Không miễn vượt phạm vi:** miễn một khoản không tự động miễn khoản khác hoặc nghĩa vụ phát sinh sau đó.
6. **Phân biệt miễn với thu:** báo cáo tách tiền thực thu và khoản được miễn/giảm.
7. **Thứ tự phân bổ đúng:** gốc/lãi/phí/chi phí được phân bổ theo hợp đồng và quy định, không dùng thứ tự mặc định của ví dụ.
8. **Nguồn thu truy vết được:** mỗi lần thu có mã giao dịch, nguồn tiền, tài khoản, ngày giá trị và bằng chứng cuối.
9. **Thu hồi từ tài khoản hợp lệ:** có căn cứ trích/bù trừ, thông báo và chứng từ theo yêu cầu.
10. **Tiền xử lý tài sản đúng:** đối chiếu giá bán, chi phí hợp lệ, tiền ròng và ngày ngân hàng nhận.
11. **Không ghi giảm gốc trước khi nhận tiền:** quyết định bán tài sản hoặc thông báo chuyển tiền không tự làm giảm dư nợ.
12. **Không phân bổ trùng:** cùng một khoản tiền không được ghi nhận ở cả bước nhận và bước phân bổ như hai khoản thu.
13. **Tính tất toán chính xác:** báo giá gồm gốc, lãi đến ngày giá trị, phí/chi phí còn lại và khoản đã thu/chờ được sử dụng hợp lệ.
14. **Báo giá có hiệu lực:** ghi ngày tính, ngày hết hiệu lực và cách tính lại nếu khách hàng thanh toán muộn.
15. **Bút toán cân bằng:** các lần thu, miễn/giảm, hoàn/đảo và tất toán có bút toán phù hợp, liên kết mã nguồn.
16. **Retry an toàn:** gửi lại cùng mã yêu cầu không trích tiền, thu hồi hoặc ghi giảm gốc lần hai.
17. **Hai lần thu độc lập:** hai chỉ thị/căn cứ riêng được xử lý riêng, không gộp nhầm; tiền thu vượt nghĩa vụ được xử lý theo chỉ thị.
18. **Timeout:** tra cứu mã lệnh, sao kê, clearing, tài khoản trung gian và sổ khoản vay trước khi gửi lại hoặc kết luận thất bại.
19. **Đối soát tổng hợp:** tổng nghĩa vụ ban đầu + phát sinh mới - miễn giảm khớp tổng tiền thu và số dư còn lại.
20. **Điều kiện đóng đủ:** gốc, lãi, phí, chi phí, tiền chờ, giao dịch pending, bảo lãnh và tài sản bảo đảm được xử lý.
21. **Thông báo khách hàng:** có xác nhận số tiền thu, khoản miễn giảm, số dư còn lại và kết quả tất toán.
22. **Lưu vết kiểm toán:** giữ lịch sử từng lần thu, nguồn, phân bổ, quyết định, bút toán, người kiểm tra và ngày hiệu lực.
23. **SLA tải cao:** đo p95/p99 cho tính nợ, ghi nhận thu, báo giá và đóng khoản; không phát sinh dư nợ âm hoặc thu trùng khi nhiều nguồn cùng xử lý.

## 17. Bài tập tự kiểm tra

Các tình huống dưới đây độc lập; không cộng dồn dữ kiện giữa các câu:

1. Tại ngày chốt, khoản vay có gốc 500 triệu, lãi đến hạn 30 triệu, lãi quá hạn 10 triệu, phí 5 triệu và chi phí thu hồi 3 triệu. Cấp có thẩm quyền miễn 5 triệu lãi quá hạn và giảm 2 triệu phí. Tính tổng nghĩa vụ còn phải thu.
2. Sau miễn giảm, khách hàng tự chuyển 40 triệu đồng. Theo thứ tự giả định chi phí → phí → lãi quá hạn → lãi đến hạn → gốc, xác định số còn phải thu từng thành phần.
3. Ngân hàng thu tiếp 70 triệu đồng từ tài khoản tiền gửi theo quyền bù trừ hợp lệ. Xác định số tiền phân bổ vào lãi và gốc, dư nợ gốc còn lại.
4. Ngân hàng nhận 100 triệu đồng tiền thu ròng từ xử lý tài sản. Xác định dư nợ gốc sau lần thu thứ ba và các chứng từ cần có.
5. Sau 30 ngày, dư nợ gốc còn 331 triệu, lãi suất 12%/năm, actual/365. Tính lãi và số tiền tất toán, làm tròn đến đồng.
6. Khách hàng gửi lại cùng mã thanh toán sau khi tài khoản đã bị trích nhưng kết quả chưa rõ. Nêu dữ liệu cần tra soát và điều kiện để không thu trùng.

Khi giải, cần lập bảng số dư trước/sau từng lần thu, chỉ rõ nguồn tiền, ngày giá trị, thứ tự phân bổ, số được miễn/giảm, bút toán và bằng chứng. Không cộng khoản miễn giảm vào tiền đã thu và không coi lệnh đang pending là giao dịch thành công.

## 18. Kết luận

Hoàn tất hồ sơ vay có nhiều lần thu hồi cần quản lý riêng từng nguồn tiền, ngày giá trị, mã giao dịch và thứ tự phân bổ. Miễn/giảm phải có phạm vi, căn cứ và phê duyệt rõ; khoản được miễn làm giảm phải thu nhưng không phải tiền thu hồi và không tự động làm giảm gốc. Số tiền tất toán cuối phải được tính lại theo dư nợ thực tế, lãi đến ngày giá trị và các nghĩa vụ còn lại.

Khoản vay chỉ được đóng khi các lần thu hồi, miễn giảm, bút toán, khoản tiền chờ, giao dịch chưa rõ kết quả, tài sản bảo đảm và bảo lãnh đã được đối soát. Khi retry, hai lần thu độc lập hoặc xử lý nhiều nguồn cùng lúc, ngân hàng phải tra cứu mã lệnh gốc, sao kê, tài khoản trung gian và sổ khoản vay để bảo đảm không trừ tiền, ghi giảm dư nợ hoặc thu phí hai lần.
