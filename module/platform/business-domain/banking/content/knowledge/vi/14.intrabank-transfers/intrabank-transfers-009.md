# Bút toán khi một giao dịch chạm nhiều tài khoản liên quan

Một lệnh chuyển tiền nội bộ có thể tác động đến nhiều tài khoản trong cùng một ngân hàng. Ví dụ, doanh nghiệp dùng hai tài khoản nguồn để thanh toán cho hai tài khoản thụ hưởng; khách hàng chuyển tiền và trả phí từ một tài khoản khác; hoặc một khoản thanh toán được phân bổ đồng thời vào tài khoản tiền gửi, khoản vay và các khoản phải thu. Khi đó, ngân hàng phải xác định đầy đủ từng chân giao dịch và lập bút toán sao cho số dư của từng tài khoản thay đổi đúng, tổng Nợ bằng tổng Có và có thể truy nguyên toàn bộ các khoản phát sinh về cùng một chỉ thị thanh toán.

Điểm quan trọng là phân biệt **một giao dịch có nhiều chân bút toán** với **nhiều giao dịch độc lập**. Một giao dịch có một mã chỉ thị gốc nhưng có thể có nhiều dòng ghi Nợ, ghi Có, phí, thuế hoặc tài khoản trung gian. Việc gửi lại cùng chỉ thị không được tạo lại các chân bút toán. Ngược lại, hai chỉ thị độc lập có thể cùng trừ tiền trên một tài khoản nếu từng lệnh có thẩm quyền, đủ số dư và được chấp nhận riêng.

Bài viết tập trung vào chuyển tiền nội bộ trong cùng ngân hàng, nơi tài khoản nguồn và tài khoản nhận được quản lý trong hệ thống sổ cái của ngân hàng. Các tên tài khoản kế toán và ví dụ số tiền chỉ nhằm minh họa. Khi triển khai, phải sử dụng hệ thống tài khoản, quy tắc ghi nhận, điều kiện sản phẩm và chính sách kế toán đã được ngân hàng phê duyệt.

## 1. Nhận diện các tài khoản và chân giao dịch

### 1.1. Tài khoản khách hàng và tài khoản kế toán của ngân hàng

Khi lập bút toán, cần phân biệt tài khoản giao dịch của khách hàng với tài khoản kế toán tổng hợp của ngân hàng.

| Loại tài khoản | Ví dụ | Ý nghĩa khi chuyển tiền nội bộ |
|---|---|---|
| Tài khoản tiền gửi của người chuyển | Tài khoản thanh toán A1, A2 | Là nghĩa vụ tiền gửi ngân hàng phải trả khách hàng; ghi Nợ làm giảm nghĩa vụ và giảm số dư khách hàng. |
| Tài khoản tiền gửi của người nhận | Tài khoản thanh toán B1, B2 | Là nghĩa vụ tiền gửi ngân hàng phải trả người thụ hưởng; ghi Có làm tăng số dư khách hàng. |
| Tài khoản doanh thu phí | Doanh thu phí chuyển tiền | Ghi Có khi ngân hàng thu được phí dịch vụ theo căn cứ hợp lệ. |
| Tài khoản thuế phải nộp | Thuế phải nộp trên phí | Ghi Có phần thuế phải nộp khi phát sinh theo quy định. |
| Tài khoản chuyển tiền nội bộ chờ xử lý | Phải trả chuyển tiền nội bộ/clearing | Theo dõi tiền đã ghi Nợ nguồn nhưng chưa ghi Có đầy đủ cho bên nhận trong quy trình nhiều bước. |
| Tài khoản treo/chờ xác minh | Tài khoản chờ xử lý theo chính sách kế toán | Theo dõi khoản chưa xác định được người nhận hoặc kết quả; chỉ sử dụng khi có quy tắc kế toán và thời hạn xử lý rõ ràng. |
| Tài khoản cho vay/phải thu | Dư nợ gốc, lãi phải thu, phí phải thu | Có thể nhận phân bổ từ một giao dịch thanh toán trả nợ; mỗi cấu phần có bản chất kế toán riêng. |

Đối với ngân hàng, tiền gửi khách hàng thường là khoản nợ phải trả. Vì vậy, khi khách hàng chuyển tiền đi, ngân hàng ghi Nợ nghĩa vụ tiền gửi của người chuyển; khi tài khoản người nhận được ghi Có, ngân hàng ghi Có nghĩa vụ tiền gửi của người nhận. Không diễn giải bút toán từ góc nhìn số dư tài sản của ngân hàng theo cách ngược với bản chất tài khoản.

### 1.2. Chân giao dịch

Một chỉ thị chuyển tiền nhiều tài khoản có thể chứa các nhóm chân sau:

- **Chân ghi Nợ nguồn:** mỗi tài khoản nguồn bị trích tiền có một dòng riêng, kèm số tiền và chủ thể có quyền ra lệnh.
- **Chân ghi Có thụ hưởng:** mỗi tài khoản nhận có một dòng riêng, kèm số tiền phân bổ.
- **Chân phí:** ghi Nợ tài khoản chịu phí và ghi Có doanh thu phí theo chính sách.
- **Chân thuế:** ghi Có nghĩa vụ thuế nếu khoản phí chịu thuế và quy định yêu cầu tách riêng.
- **Chân trung gian:** dùng khi quy trình ghi Nợ và ghi Có không hoàn tất trong cùng một lần ghi sổ hoặc cần theo dõi qua bước xử lý nội bộ.
- **Chân điều chỉnh/hoàn trả:** dùng khi một phần hoặc toàn bộ giao dịch thất bại sau khi đã phát sinh bút toán; phải tham chiếu giao dịch gốc.

Mỗi chân cần có mã dòng hoặc số thứ tự để đối chiếu. Tổng số tiền chuyển gốc phải bằng tổng các chân ghi Nợ nguồn dành cho tiền chuyển và tổng các chân ghi Có thụ hưởng, sau khi tách phí và thuế ra khỏi tiền chuyển.

### 1.3. Một chỉ thị, một chứng từ hạch toán, nhiều dòng

Không nhất thiết mỗi dòng Nợ/Có là một giao dịch kinh doanh riêng. Một chỉ thị có thể tạo một chứng từ hạch toán (journal voucher) gồm nhiều dòng. Các dòng cùng thuộc một mã giao dịch cha, nhưng mỗi dòng có tài khoản, chiều Nợ/Có, số tiền, loại tiền và tham chiếu tài khoản khách hàng riêng.

Ví dụ, doanh nghiệp yêu cầu trích 80 triệu từ A1 và 40 triệu từ A2 để ghi Có 70 triệu cho B1 và 50 triệu cho B2. Đây là một chỉ thị chuyển tiền tổng 120 triệu, có hai chân nguồn và hai chân thụ hưởng. Ngân hàng phải xác minh quyền trên cả A1 và A2, sau đó ghi sổ đủ bốn chân theo cùng một kết quả nghiệp vụ.

## 2. Quy tắc cân bằng bút toán

### 2.1. Chuyển tiền nội bộ một nguồn, một người nhận

Khách hàng chuyển 120.000.000 đồng từ tài khoản A sang tài khoản B trong cùng ngân hàng, cùng loại tiền, không thu phí:

| Nợ | Có | Số tiền |
|---|---|---:|
| Nghĩa vụ tiền gửi phải trả khách hàng A | Nghĩa vụ tiền gửi phải trả khách hàng B | 120.000.000 |

Kết quả:

- Số dư A giảm 120 triệu đồng.
- Số dư B tăng 120 triệu đồng.
- Tổng nghĩa vụ tiền gửi của ngân hàng không đổi nếu không có phí/thuế hoặc khoản điều chỉnh khác.
- Không phát sinh thanh toán ra ngân hàng bên ngoài vì hai tài khoản đều thuộc cùng ngân hàng.

### 2.2. Nhiều tài khoản nguồn, một tài khoản nhận

Hai tài khoản A1 và A2 cùng cấp tiền cho một lệnh chuyển 120 triệu đồng vào B. A1 đóng góp 80 triệu, A2 đóng góp 40 triệu:

| Nợ | Có | Số tiền |
|---|---|---:|
| Nghĩa vụ tiền gửi khách hàng A1 | | 80.000.000 |
| Nghĩa vụ tiền gửi khách hàng A2 | | 40.000.000 |
| | Nghĩa vụ tiền gửi khách hàng B | 120.000.000 |
| **Tổng Nợ** | **Tổng Có** | **120.000.000** |

Ngân hàng phải kiểm tra quyền trích tiền trên cả A1 và A2. Việc người ký được quyền giao dịch trên A1 không tự động cho phép trích A2, kể cả khi hai tài khoản cùng thuộc một doanh nghiệp hoặc cùng CIF.

### 2.3. Một tài khoản nguồn, nhiều tài khoản nhận

Tài khoản A chuyển tổng 120 triệu đồng, phân bổ 70 triệu vào B1 và 50 triệu vào B2:

| Nợ | Có | Số tiền |
|---|---|---:|
| Nghĩa vụ tiền gửi khách hàng A | | 120.000.000 |
| | Nghĩa vụ tiền gửi khách hàng B1 | 70.000.000 |
| | Nghĩa vụ tiền gửi khách hàng B2 | 50.000.000 |
| **Tổng Nợ** | **Tổng Có** | **120.000.000** |

Mỗi tài khoản nhận cần được xác định đúng chủ tài khoản, loại tiền, trạng thái và số tiền phân bổ. Không được cộng hai tài khoản nhận thành một dòng ghi Có nếu việc đó làm mất khả năng truy nguyên số dư của từng người thụ hưởng.

### 2.4. Phí và thuế là các chân riêng

Giả sử lệnh chuyển 120 triệu đồng có phí 10.000 đồng và thuế minh họa 1.000 đồng; người chuyển chịu phí và thuế. Bút toán tổng hợp:

| Nợ | Có | Số tiền |
|---|---|---:|
| Nghĩa vụ tiền gửi khách hàng A | | 120.011.000 |
| | Nghĩa vụ tiền gửi khách hàng B | 120.000.000 |
| | Doanh thu phí chuyển tiền | 10.000 |
| | Thuế phải nộp | 1.000 |
| **Tổng Nợ** | **Tổng Có** | **120.011.000** |

Thuế suất và cách tính trong ví dụ chỉ là giả định để minh họa cách tách cấu phần. Thực tế phải áp dụng đúng biểu phí, cơ sở tính thuế và quy định tại thời điểm giao dịch. Không cộng phí vào số tiền người nhận nếu người chuyển chịu phí; nếu người nhận chịu phí hoặc phí được khấu trừ từ tiền chuyển, phải thể hiện đúng số tiền ghi Có và người chịu phí.

## 3. Tình huống thực hành: một lệnh dùng hai nguồn và trả cho hai tài khoản

### 3.1. Dữ liệu chỉ thị chuyển tiền

Công ty Minh Phát lập một chỉ thị chuyển tiền nội bộ T-900 với tổng tiền chuyển 120.000.000 đồng. Công ty yêu cầu sử dụng hai tài khoản nguồn để thanh toán cho hai tài khoản thụ hưởng:

| Vai trò | Tài khoản | Số tiền |
|---|---|---:|
| Nguồn 1 | A1 – tài khoản thanh toán VND của Công ty Minh Phát | 90.000.000 |
| Nguồn 2 | A2 – tài khoản thanh toán VND khác của Công ty Minh Phát | 30.000.000 |
| Nhận 1 | B1 – tài khoản VND của Nhà cung cấp Bắc Hà | 70.000.000 |
| Nhận 2 | B2 – tài khoản VND của Nhà cung cấp Đông Sơn | 50.000.000 |
| Phí | Thu từ A1 | 10.000 |
| Thuế trên phí | Thu từ A1, giả định minh họa | 1.000 |

Các giả định nghiệp vụ:

- T-900 là một chỉ thị duy nhất, có một mã tham chiếu gốc và bốn chân tài khoản khách hàng.
- A1 và A2 đều thuộc Công ty Minh Phát; hồ sơ tài khoản cho phép trích tiền theo đúng cơ chế ký đã được đăng ký.
- Người ký có thẩm quyền đối với cả hai tài khoản nguồn và tổng giá trị chỉ thị theo hạn mức được phê duyệt.
- B1 và B2 đều là tài khoản hợp lệ, được phép nhận ghi Có.
- Cả bốn tài khoản dùng VND; không có quy đổi ngoại tệ.
- Phí và thuế do Công ty Minh Phát chịu, được trích từ A1 ngoài số tiền chuyển gốc.
- Không có khoản giữ hoặc phong tỏa chồng lấn. Các khoản giữ hiện hữu được nêu riêng khi tính số dư khả dụng.
- Giao dịch được xử lý theo cơ chế tất cả hoặc không có gì: chỉ hoàn tất khi cả hai tài khoản nhận được ghi Có. Nếu một chân nhận thất bại, xử lý toàn bộ chỉ thị theo quy tắc đã công bố, trừ khi sản phẩm cho phép thanh toán từng phần và khách hàng đã chấp thuận.

### 3.2. Số dư ban đầu và điều kiện khả dụng

| Tài khoản | Số dư sổ cái | Khoản giữ hiện hữu | Số dư khả dụng trước T-900 |
|---|---:|---:|---:|
| A1 | 150.000.000 | 20.000.000 | 130.000.000 |
| A2 | 100.000.000 | 5.000.000 | 95.000.000 |
| B1 | 40.000.000 | 0 | 40.000.000 |
| B2 | 5.000.000 | 0 | 5.000.000 |

A1 phải đủ 90.011.000 đồng vì chịu 90 triệu tiền chuyển cộng 10.000 phí và 1.000 thuế. A2 phải đủ 30 triệu đồng. Cả hai đều đủ số dư khả dụng theo dữ liệu giả định. Việc kiểm tra phải tính riêng từng nguồn, không chỉ kiểm tra tổng 225 triệu đồng khả dụng của A1 và A2.

### 3.3. Bút toán của T-900

Khi chỉ thị được chấp nhận và ghi sổ thành công, bút toán theo góc nhìn ngân hàng:

| STT | Tài khoản kế toán/khách hàng | Nợ | Có | Diễn giải |
|---:|---|---:|---:|---|
| 1 | Nghĩa vụ tiền gửi khách hàng A1 | 90.011.000 | | Trích 90 triệu tiền chuyển, 10.000 phí và 1.000 thuế. |
| 2 | Nghĩa vụ tiền gửi khách hàng A2 | 30.000.000 | | Trích phần tiền chuyển từ nguồn thứ hai. |
| 3 | Nghĩa vụ tiền gửi khách hàng B1 | | 70.000.000 | Ghi Có cho Nhà cung cấp Bắc Hà. |
| 4 | Nghĩa vụ tiền gửi khách hàng B2 | | 50.000.000 | Ghi Có cho Nhà cung cấp Đông Sơn. |
| 5 | Doanh thu phí chuyển tiền | | 10.000 | Ghi nhận phí dịch vụ. |
| 6 | Thuế phải nộp | | 1.000 | Ghi nhận thuế theo giả định. |
| | **Tổng** | **120.011.000** | **120.011.000** | **Bút toán cân bằng.** |

Kiểm tra theo nhóm:

\[
DebitSources = 90.011.000 + 30.000.000 = 120.011.000
\]

\[
CreditDestinations + Fee + Tax = 70.000.000 + 50.000.000 + 10.000 + 1.000 = 120.011.000
\]

Tổng tiền chuyển gốc là 120 triệu đồng:

\[
90.000.000 + 30.000.000 = 70.000.000 + 50.000.000
\]

Phí và thuế không được tính vào tiền chuyển gốc. Chúng là các cấu phần riêng, có tài khoản kế toán và người chịu phí riêng.

### 3.4. Số dư sau khi ghi sổ

| Tài khoản | Số dư sổ cái trước | Biến động do T-900 | Số dư sổ cái sau | Khoản giữ hiện hữu | Số dư khả dụng sau |
|---|---:|---:|---:|---:|---:|
| A1 | 150.000.000 | -90.011.000 | 59.989.000 | 20.000.000 | 39.989.000 |
| A2 | 100.000.000 | -30.000.000 | 70.000.000 | 5.000.000 | 65.000.000 |
| B1 | 40.000.000 | +70.000.000 | 110.000.000 | 0 | 110.000.000 |
| B2 | 5.000.000 | +50.000.000 | 55.000.000 | 0 | 55.000.000 |

Số dư khả dụng của A1 sau giao dịch là 59.989.000 - 20.000.000 = 39.989.000 đồng. Số dư khả dụng của A2 là 70.000.000 - 5.000.000 = 65.000.000 đồng. Các khoản giữ hiện hữu không bị giải phóng chỉ vì T-900 đã hoàn tất.

### 3.5. Kết quả đối với khách hàng

- Công ty Minh Phát bị giảm tổng cộng 120.011.000 đồng trên hai tài khoản nguồn.
- Nhà cung cấp Bắc Hà được ghi Có 70 triệu đồng.
- Nhà cung cấp Đông Sơn được ghi Có 50 triệu đồng.
- Ngân hàng ghi nhận doanh thu phí 10.000 đồng và thuế phải nộp 1.000 đồng theo giả định.
- Tổng Nợ và tổng Có đều bằng 120.011.000 đồng.
- Không phát sinh khoản phải trả chuyển tiền nội bộ còn treo nếu giao dịch được ghi sổ nguyên tử và hoàn tất đủ bốn chân.

## 4. Kiểm tra quyền và điều kiện trên từng tài khoản

### 4.1. Quyền trích tiền của nhiều tài khoản nguồn

Một người ký lệnh phải có quyền trích tiền trên từng tài khoản nguồn. Nếu A1 và A2 có ma trận người ký khác nhau, phải thỏa mãn cả hai ma trận. Nếu tổng giá trị lệnh vượt ngưỡng phê duyệt, phải áp dụng cấp duyệt theo quy tắc tính tổng giao dịch, không chia nhỏ chân nguồn để né hạn mức.

Hồ sơ kiểm tra cần xác định:

- Chủ sở hữu từng tài khoản nguồn.
- Người lập lệnh và người ký/phê duyệt.
- Quyền trên từng tài khoản và phạm vi ủy quyền.
- Hạn mức mỗi giao dịch, hạn mức ngày và hạn mức theo nhóm tài khoản nếu có.
- Tổng số tiền chuyển gốc, phí, thuế và số tiền cần trích từ từng nguồn.
- Thứ tự ưu tiên hoặc tỷ lệ phân bổ tiền giữa các tài khoản nguồn.

Không dùng quyền của một tài khoản để trích tài khoản khác chỉ vì cùng CIF hoặc cùng pháp nhân. Nếu một tài khoản nguồn không đủ số dư hoặc thiếu chữ ký, giao dịch phải được xử lý theo quy tắc tất cả hoặc không có gì, hoặc theo cơ chế thanh toán từng phần đã được khách hàng chấp thuận.

### 4.2. Kiểm tra tài khoản nhận

Với mỗi tài khoản thụ hưởng, cần xác định:

- Số tài khoản, tên chủ tài khoản và loại tiền.
- Trạng thái hoạt động và quyền nhận ghi Có.
- Hạn chế ghi Có, phong tỏa hoặc yêu cầu xử lý đặc biệt.
- Số tiền phân bổ và nội dung thanh toán.
- Quy tắc xử lý nếu một người nhận không hợp lệ hoặc tài khoản đã đóng.

Tài khoản nhận không cần ký lệnh chuyển tiền của người gửi chỉ vì được ghi Có; tuy nhiên, ngân hàng phải bảo đảm việc ghi Có đúng người thụ hưởng và không vi phạm hạn chế trên tài khoản nhận. Nếu một chân nhận không thể ghi Có, không tự chuyển phần tiền đó sang một tài khoản khác do nhân viên lựa chọn.

### 4.3. Hạn mức và cách tính giá trị giao dịch

Với giao dịch nhiều tài khoản, cần xác định hạn mức áp dụng trên:

- Tổng tiền chuyển gốc của toàn chỉ thị.
- Tổng số tiền trích từ từng tài khoản nguồn.
- Tổng phí và thuế nếu quy tắc hạn mức tính cả phí.
- Tổng giao dịch trong ngày của khách hàng hoặc nhóm tài khoản.
- Từng chân thụ hưởng nếu sản phẩm đặt giới hạn theo người nhận.

Ví dụ, lệnh chuyển tổng 120 triệu được chia thành hai chân 70 triệu và 50 triệu. Nếu hạn mức phê duyệt được tính theo chỉ thị, giá trị cần xét là 120 triệu, không phải hai lệnh riêng 70 và 50 triệu. Phí và thuế được cộng vào giá trị cần trích từ tài khoản theo đúng quy tắc sản phẩm, nhưng không nhất thiết được tính vào hạn mức chuyển tiền gốc.

## 5. Xử lý phí, thuế và phân bổ chi phí

### 5.1. Xác định người chịu phí

Một lệnh nhiều nguồn/nhiều đích cần nêu rõ ai chịu phí:

- Người chuyển chịu toàn bộ phí: trích phí từ một tài khoản nguồn đã chỉ định hoặc phân bổ theo tỷ lệ đã thỏa thuận.
- Người nhận chịu phí: khấu trừ phí theo từng chân thụ hưởng nếu sản phẩm và chỉ thị cho phép.
- Chia sẻ phí: xác định phần người gửi và người nhận chịu, không tự chia đều nếu hợp đồng không quy định.

Nếu phí được trích từ một tài khoản nguồn cụ thể, phải kiểm tra số dư khả dụng của tài khoản đó bao gồm cả phí và thuế. Nếu phí được phân bổ giữa nhiều nguồn, tổng các khoản phí trích phải bằng phí đã tính; chênh lệch làm tròn cần có quy tắc.

### 5.2. Phí tính theo chỉ thị hay theo từng chân

Biểu phí có thể quy định một khoản phí cho toàn bộ chỉ thị hoặc tính phí theo từng người thụ hưởng/chân thanh toán. Đây là hai cách tính khác nhau.

Ví dụ, một chỉ thị có hai người nhận:

- Nếu phí là 10.000 đồng/lệnh, tổng phí là 10.000 đồng.
- Nếu phí là 10.000 đồng/người nhận, tổng phí là 20.000 đồng.

Hệ thống và chứng từ phải thể hiện cách tính được áp dụng. Không tự động nhân phí theo số chân nếu biểu phí tính theo lệnh, cũng không thu một lần nếu biểu phí tính theo từng người nhận.

### 5.3. Phân bổ phí giữa nhiều tài khoản nguồn

Nếu khách hàng yêu cầu trích phí theo tỷ lệ nguồn tiền, phải quy định cách tính và làm tròn. Ví dụ, A1 đóng góp 75% và A2 đóng góp 25% cho phí 10.000 đồng. Phí phân bổ lần lượt 7.500 đồng và 2.500 đồng. Nếu kết quả chia có phần lẻ, quy tắc phải xác định tài khoản chịu phần chênh lệch làm tròn.

Không để tổng phí phân bổ khác tổng phí đã được khách hàng chấp nhận. Mỗi dòng phí phải liên kết với cùng mã chỉ thị và có mã cấu phần riêng để tránh thu phí lần hai khi retry.

### 5.4. Phí và thuế trong bút toán

Phí dịch vụ, thuế và khoản phải trả bên thứ ba phải được tách theo bản chất. Nếu ngân hàng thu hộ phí cho đơn vị khác, không ghi toàn bộ khoản thu vào doanh thu phí của ngân hàng. Nếu thuế đã bao gồm trong phí, cần phân tách phần thuế trong dữ liệu kế toán mà không cộng thêm một lần nữa vào số tiền khách hàng bị trích.

## 6. Tài khoản trung gian khi giao dịch xử lý nhiều bước

### 6.1. Khi nào cần tài khoản chuyển tiền nội bộ chờ xử lý?

Nếu ngân hàng có thể ghi Nợ các tài khoản nguồn và ghi Có các tài khoản nhận trong cùng một lần hạch toán nguyên tử, có thể ghi trực tiếp các chân trong một chứng từ cân bằng. Không cần tạo số dư treo chỉ để thể hiện giao dịch có nhiều tài khoản.

Nếu quy trình xử lý theo nhiều bước, ví dụ ghi Nợ nguồn trước rồi mới ghi Có người nhận, có thể dùng tài khoản phải trả chuyển tiền nội bộ để theo dõi tiền đang đi trong quy trình. Tài khoản này phải có chủ sở hữu nghiệp vụ, thời hạn tồn đọng, trạng thái và cơ chế đối soát.

### 6.2. Ví dụ hạch toán hai giai đoạn

Chuyển 120 triệu đồng từ A sang B theo quy trình hai giai đoạn:

**Giai đoạn 1 – ghi Nợ tài khoản nguồn và chuyển vào tài khoản chờ:**

| Nợ | Có | Số tiền |
|---|---|---:|
| Nghĩa vụ tiền gửi khách hàng A | Phải trả chuyển tiền nội bộ chờ xử lý | 120.000.000 |

Sau bước này, số dư A giảm 120 triệu; tài khoản chuyển tiền nội bộ có số dư Có 120 triệu, phản ánh nghĩa vụ ngân hàng phải hoàn tất ghi Có cho B hoặc xử lý hoàn trả nếu giao dịch thất bại.

**Giai đoạn 2 – ghi Có tài khoản thụ hưởng B:**

| Nợ | Có | Số tiền |
|---|---|---:|
| Phải trả chuyển tiền nội bộ chờ xử lý | Nghĩa vụ tiền gửi khách hàng B | 120.000.000 |

Sau bước này, tài khoản chờ về 0; B tăng 120 triệu. Tổng số dư nghĩa vụ tiền gửi khách hàng toàn ngân hàng không đổi nếu không có phí/thuế.

### 6.3. Một chân thụ hưởng thất bại

Giả sử chỉ thị nhiều người nhận đã ghi Nợ nguồn 120 triệu vào tài khoản chờ. B1 được ghi Có 70 triệu nhưng B2 không thể ghi Có 50 triệu do tài khoản đã đóng. Nếu quy tắc chỉ thị là tất cả hoặc không có gì, ngân hàng phải xử lý phần B1 đã ghi Có theo quy trình đảo/thu hồi hợp lệ, hoặc giữ phần còn lại trong trạng thái chờ và chuyển cấp nếu không thể đảo ngay. Không được đánh dấu toàn bộ lệnh thành công khi B2 chưa nhận tiền.

Nếu chính sách cho phép thanh toán từng phần và khách hàng đã chấp thuận, có thể hoàn tất B1 với 70 triệu và hoàn trả 50 triệu còn lại cho nguồn theo quy tắc đã công bố. Khi đó phải thể hiện kết quả từng chân và trạng thái tổng hợp của chỉ thị là hoàn tất một phần.

### 6.4. Đối soát tài khoản trung gian

Tài khoản chuyển tiền nội bộ chờ xử lý không được tồn dư không giải thích. Mỗi số dư phải truy ra được mã chỉ thị, chân nguồn, chân nhận, số tiền, thời điểm và trạng thái. Cuối ngày cần phân loại:

- Đã ghi Nợ nguồn, chưa ghi Có người nhận.
- Đã ghi Có một phần, còn chân nhận khác đang chờ.
- Người nhận bị từ chối, chờ hoàn trả nguồn.
- Đã ghi Có nhưng tài khoản trung gian chưa được giải phóng.
- Giao dịch gửi lại tạo nhiều dòng treo cho cùng mã.

Không dùng tài khoản trung gian như nơi để bỏ qua giao dịch lỗi hoặc che giấu chênh lệch. Số dư treo cần có tuổi tồn đọng, chủ xử lý, lý do và thời hạn giải quyết.

## 7. Giao dịch chạm nhiều loại tài khoản liên quan

Một chỉ thị thanh toán nội bộ có thể dùng để thanh toán nghĩa vụ ở một sản phẩm khác, ví dụ chuyển tiền từ tài khoản thanh toán để trả khoản vay hoặc tất toán một khoản phải thu. Khi đó, chân ghi Có có thể là tài khoản kế toán khoản vay/phải thu thay vì tài khoản tiền gửi của người nhận.

### 7.1. Thanh toán khoản vay từ tài khoản thanh toán

Giả sử khách hàng trả 50 triệu đồng từ tài khoản thanh toán vào khoản vay tại cùng ngân hàng. Theo bảng phân bổ đã xác nhận:

- 45 triệu đồng trả gốc khoản vay.
- 4 triệu đồng thanh toán lãi đã dồn tích và đang được theo dõi phải thu.
- 1 triệu đồng thanh toán phí đã phát sinh và đang phải thu.

Bút toán khái quát theo góc nhìn ngân hàng:

| Nợ | Có | Số tiền |
|---|---|---:|
| Nghĩa vụ tiền gửi phải trả khách hàng | | 50.000.000 |
| | Khoản cho vay phải thu – gốc | 45.000.000 |
| | Lãi phải thu | 4.000.000 |
| | Phí phải thu | 1.000.000 |
| **Tổng Nợ** | **Tổng Có** | **50.000.000** |

Trong ví dụ, các khoản lãi và phí đã được ghi nhận phải thu trước đó nên khi thu tiền, ngân hàng ghi giảm các khoản phải thu. Nếu lãi hoặc phí chưa được ghi nhận phải thu, cách ghi Có có thể là doanh thu lãi hoặc doanh thu phí theo chính sách kế toán. Không vừa ghi Có doanh thu mới vừa ghi giảm khoản phải thu cho cùng một khoản tiền.

Việc phân bổ tiền trả nợ phải theo thứ tự thu nợ trong hợp đồng và quy định áp dụng. Không tự chọn ưu tiên trả gốc trước lãi hoặc phí nếu hợp đồng quy định thứ tự khác. Nếu số tiền khách hàng nộp không đủ trả toàn bộ nghĩa vụ, phải áp dụng quy tắc phân bổ và thông báo số dư nghĩa vụ còn lại.

### 7.2. Chuyển tiền giữa tài khoản thanh toán và tiền gửi có kỳ hạn

Nếu khách hàng chuyển tiền từ tài khoản thanh toán sang mở khoản tiền gửi có kỳ hạn tại cùng ngân hàng, bút toán khái quát:

| Nợ | Có | Số tiền |
|---|---|---:|
| Nghĩa vụ tiền gửi thanh toán của khách hàng | Nghĩa vụ tiền gửi có kỳ hạn của khách hàng | 200.000.000 |

Đây là chuyển đổi nghĩa vụ tiền gửi giữa hai sản phẩm. Phải kiểm tra điều kiện mở tiền gửi, chủ sở hữu, kỳ hạn, lãi suất, số tiền tối thiểu và thẩm quyền. Không ghi Có vào tiền gửi có kỳ hạn nếu hồ sơ mở sản phẩm chưa được chấp nhận.

### 7.3. Nhiều tài khoản cùng chủ sở hữu

Nếu khách hàng chuyển giữa hai tài khoản đứng tên cùng một chủ thể, vẫn phải ghi nhận đúng từng tài khoản. Không bù trừ số dư ở cấp CIF để bỏ qua bút toán từng tài khoản, vì hai tài khoản có thể khác loại tiền, khác sản phẩm, khác quyền sử dụng hoặc đang có khoản giữ/phong tỏa riêng.

## 8. Quy tắc phân bổ và làm tròn

### 8.1. Phân bổ số tiền cho nhiều người nhận

Chỉ thị phải xác định rõ số tiền của từng người nhận hoặc quy tắc phân bổ. Tổng các khoản phân bổ phải bằng tổng tiền chuyển gốc:

\[
PrincipalTotal = \sum_{i=1}^{n} Credit_i
\]

Nếu phân bổ theo tỷ lệ, ngân hàng phải xác định tỷ lệ, thứ tự tính và cách xử lý phần lẻ. Không tự điều chỉnh một người nhận tăng/giảm để cân bằng nếu không có căn cứ từ chỉ thị.

### 8.2. Phân bổ từ nhiều tài khoản nguồn

Tổng tiền trích từ các nguồn phải bằng tổng tiền chuyển gốc cộng các khoản phí/thuế do nguồn đó chịu:

\[
DebitTotal = PrincipalTotal + FeeTotal + TaxTotal + OtherAuthorizedCharges
\]

Mỗi nguồn cần được kiểm tra số dư khả dụng độc lập. Nếu có thứ tự ưu tiên, ví dụ trích A1 trước rồi mới trích A2, phải xác định điều kiện khi A1 không đủ tiền: từ chối toàn bộ, dùng phần còn thiếu từ A2 hay yêu cầu khách hàng xác nhận lại. Không tự chuyển sang nguồn khác khi chỉ thị không cho phép.

### 8.3. Làm tròn và loại tiền

Trong một giao dịch cùng loại tiền, tổng Nợ phải bằng tổng Có theo đơn vị tiền nhỏ nhất được phép hạch toán. Nếu phí hoặc phân bổ theo tỷ lệ tạo phần lẻ, áp dụng quy tắc làm tròn của sản phẩm và lưu khoản chênh lệch làm tròn vào đúng tài khoản kế toán được phê duyệt.

Nếu các chân dùng nhiều loại tiền, không cộng trực tiếp số VND và USD để kết luận cân bằng. Phải xác định tỷ giá, thời điểm chốt, tài khoản vị thế ngoại tệ/tài khoản đối ứng và cách ghi nhận chênh lệch tỷ giá. Mỗi đồng tiền cần được cân đối theo quy tắc sổ cái đa tiền tệ; phần chênh quy đổi phải có căn cứ và tài khoản hạch toán riêng.

## 9. Phân biệt một giao dịch nhiều chân với nhiều giao dịch độc lập

Đây là quy tắc quan trọng để không ghi Nợ hoặc ghi Có lặp. Một giao dịch nhiều chân có một chỉ thị gốc, nhiều tài khoản tham gia và một kết quả tổng thể theo quy tắc đã thỏa thuận. Nhiều giao dịch độc lập có các chỉ thị riêng, mỗi chỉ thị có quyền, hạn mức, trạng thái và bút toán riêng.

### 9.1. Gửi lại cùng chỉ thị T-900

Giả sử T-900 đã được ghi sổ đủ bốn chân tài khoản khách hàng, ghi nhận phí và thuế. Phản hồi về kênh doanh nghiệp bị mất nên hệ thống gửi lại cùng mã T-900 và cùng nội dung.

Kết quả đúng:

- Tra cứu trạng thái T-900 và trả lại kết quả đã có.
- Không ghi Nợ A1 thêm 90.011.000 đồng.
- Không ghi Nợ A2 thêm 30 triệu đồng.
- Không ghi Có B1 hoặc B2 lần hai.
- Không thu phí và thuế lần hai.
- Không tạo thêm chứng từ hạch toán độc lập cho cùng chỉ thị.

Nếu T-900 đang xử lý và mới có một phần chân được ghi sổ, phải tiếp tục hoặc khôi phục theo trạng thái gốc. Không tạo chỉ thị mới để thay thế trong khi chưa xác định các chân đã ghi nhận.

### 9.2. Hai chỉ thị độc lập cùng trích một tài khoản

Khách hàng tạo T-901 chuyển 20 triệu đồng từ A1 sang B1 và T-902 chuyển 20 triệu đồng từ A1 sang B2. Hai mã khác nhau, hai chỉ thị riêng và cả hai đều được phê duyệt. Đây là hai giao dịch độc lập, dù cùng tài khoản nguồn và cùng số tiền.

Nếu A1 có đủ số dư khả dụng cho cả hai, ngân hàng ghi Nợ A1 tổng cộng 40 triệu đồng và ghi Có B1/B2 mỗi tài khoản 20 triệu đồng. Mỗi chỉ thị có chứng từ, mã giao dịch, kiểm tra hạn mức và phí riêng. Không gộp hai chỉ thị thành một giao dịch nếu khách hàng không yêu cầu.

### 9.3. Hai chỉ thị độc lập cạnh tranh số dư

Nếu A1 có số dư khả dụng 30 triệu đồng và đồng thời nhận hai chỉ thị độc lập, mỗi chỉ thị 20 triệu đồng, tổng nhu cầu 40 triệu vượt số dư khả dụng 10 triệu. Ngân hàng không được dành tiền cho cả hai dựa trên cùng số dư 30 triệu.

Nếu T-901 được chấp nhận và dành tiền trước, số dư khả dụng còn 10 triệu; T-902 phải bị từ chối hoặc chờ theo quy tắc. Nếu T-902 được chấp nhận trước thì kết quả tương tự cho T-901. Thứ tự chấp nhận hợp lệ có thể quyết định lệnh nào được xử lý, nhưng tổng số tiền đã dành và đã ghi Nợ không được vượt số dư khả dụng cộng hạn mức thấu chi được phép.

### 9.4. So sánh nhanh

| Dấu hiệu | Một giao dịch nhiều chân | Nhiều giao dịch độc lập |
|---|---|---|
| Mã chỉ thị | Một mã cha, nhiều mã chân | Mỗi chỉ thị có mã riêng |
| Mục đích | Một nghĩa vụ/chỉ thị được phân bổ cho nhiều tài khoản | Nhiều nghĩa vụ độc lập |
| Phê duyệt | Đánh giá tổng chỉ thị và quyền trên từng tài khoản nguồn | Đánh giá riêng từng chỉ thị và cộng dồn hạn mức/số dư |
| Bút toán | Nhiều dòng thuộc cùng chứng từ hoặc cùng nhóm chứng từ được liên kết | Mỗi chỉ thị có bộ bút toán riêng |
| Retry | Gửi lại mã cha không tạo lại bất kỳ chân nào đã xử lý | Retry từng chỉ thị chỉ trả trạng thái của chính chỉ thị đó |
| Thất bại một chân | Xử lý theo quy tắc tất cả/không có gì hoặc thanh toán một phần đã thỏa thuận | Một giao dịch thất bại không tự làm giao dịch độc lập khác thất bại |

## 10. Xử lý lỗi, hoàn trả và đảo bút toán

### 10.1. Lỗi trước khi ghi sổ

Nếu kiểm tra quyền, số dư, tài khoản nhận hoặc điều kiện sản phẩm thất bại trước khi ghi sổ, ngân hàng từ chối chỉ thị và không tạo bút toán tiền gốc. Nếu đã dành tiền, phải giải phóng các khoản dành theo cùng mã chỉ thị và lưu lý do.

Ví dụ, A1 đủ tiền nhưng A2 không đủ số dư khả dụng. Nếu chỉ thị yêu cầu tất cả hoặc không có gì, không được ghi Nợ A1 rồi bỏ dở A2; phải từ chối toàn bộ hoặc xử lý theo cơ chế đã được khách hàng chấp thuận.

### 10.2. Lỗi sau khi đã ghi Nợ nguồn

Nếu ngân hàng đã ghi Nợ nguồn và chuyển tiền vào tài khoản chờ nhưng không thể ghi Có một hoặc nhiều tài khoản nhận, cần giữ tiền trong tài khoản trung gian và xác minh trạng thái. Nếu giao dịch thất bại cuối cùng và phải hoàn về nguồn, tạo bút toán hoàn trả có tham chiếu đến bút toán gốc.

Ví dụ, T-910 đã ghi Nợ A 100 triệu và ghi Có tài khoản chuyển tiền nội bộ chờ. B không thể nhận do tài khoản đã đóng. Sau khi kết luận thất bại và được phép hoàn trả:

| Nợ | Có | Số tiền |
|---|---|---:|
| Phải trả chuyển tiền nội bộ chờ xử lý | Nghĩa vụ tiền gửi khách hàng A | 100.000.000 |

Sau bút toán, khoản chờ về 0 và A được ghi Có lại 100 triệu. Không xóa bút toán ghi Nợ ban đầu; bút toán hoàn phải có mã riêng và tham chiếu T-910.

### 10.3. Đảo một phần khi một người nhận đã được ghi Có

Nếu một chỉ thị có nhiều người nhận và một chân đã ghi Có thành công trước khi phát hiện chân khác thất bại, việc đảo chân đã thành công phải dựa trên quy tắc tất cả/không có gì và căn cứ cho phép. Nếu không thể tự động ghi Nợ lại tài khoản người nhận vì tiền đã được sử dụng hoặc không có quyền thu hồi, phải chuyển xử lý theo quy trình tra soát/thu hồi. Không coi việc ghi Nợ lại tài khoản người nhận là thao tác kỹ thuật mặc định.

Nếu sản phẩm cho phép thanh toán từng phần, kết quả phải ghi rõ chân nào thành công, chân nào thất bại, phần tiền nào được hoàn và phần nào còn chờ. Trạng thái tổng thể không được hiển thị “thành công toàn bộ” khi vẫn còn chân chưa hoàn tất.

### 10.4. Sai sót về phí hoặc thuế

Nếu tiền chuyển gốc đúng nhưng phí/thuế bị thu sai, điều chỉnh riêng chân phí/thuế. Không đảo toàn bộ tiền chuyển nếu không có căn cứ. Bút toán hoàn phí phải tham chiếu khoản phí ban đầu; phần thuế điều chỉnh theo quy định kế toán/thuế.

## 11. Dữ liệu và chứng từ cần lưu cho giao dịch nhiều tài khoản

Để có thể đối chiếu từng chân, hồ sơ giao dịch nên lưu:

| Nhóm | Dữ liệu cần lưu |
|---|---|
| Chỉ thị cha | Mã giao dịch gốc, mã idempotency, ngày giờ tiếp nhận, kênh, khách hàng yêu cầu và trạng thái tổng thể. |
| Tài khoản nguồn | Chủ tài khoản, số tài khoản, loại tiền, số tiền trích, phí/thuế phân bổ, số dư trước/sau, quyền ký. |
| Tài khoản nhận | Chủ tài khoản, số tài khoản, loại tiền, số tiền được ghi Có, trạng thái và lý do từ chối nếu có. |
| Phân bổ | Tổng tiền chuyển, số tiền từng chân, tỷ lệ hoặc quy tắc phân bổ, quy tắc làm tròn. |
| Phí/thuế | Mã biểu phí, phiên bản, người chịu phí, cấu phần, cơ sở tính và số tiền. |
| Phê duyệt | Người lập, người ký, cấp duyệt, thời điểm, hạn mức áp dụng và bằng chứng xác thực. |
| Bút toán | Số chứng từ, số thứ tự dòng, tài khoản kế toán, chiều Nợ/Có, số tiền, loại tiền, ngày hạch toán và ngày giá trị. |
| Trung gian | Mã tài khoản chờ, số dư, tuổi tồn đọng, chân còn thiếu và người phụ trách. |
| Điều chỉnh | Mã bút toán gốc, mã đảo/hoàn, lý do, người phê duyệt và kết quả cuối cùng. |

Mã giao dịch cha phải liên kết được với tất cả chân nguồn, chân nhận, phí, thuế, bút toán trung gian và bút toán điều chỉnh. Nếu chỉ lưu một mã cho tổng giao dịch mà không lưu mã dòng, vận hành sẽ khó xác định chân nào đã thành công khi một phần giao dịch đang chờ.

## 12. Tải cao, độ trễ và tính đúng của số dư

Khi nhiều giao dịch nội bộ nhiều chân được xử lý đồng thời, ngân hàng phải duy trì tính nhất quán giữa quyền trên từng tài khoản, số dư khả dụng, các chân bút toán và trạng thái tổng thể. Độ trễ có thể tăng trong phạm vi SLA hoặc giao dịch chuyển sang chờ xử lý; không được đánh đổi tính đúng của số dư để trả trạng thái thành công sớm.

### 12.1. Độ trễ

- Xác định SLA riêng cho tiếp nhận chỉ thị, xác minh quyền trên từng nguồn, kiểm tra số dư, phê duyệt, ghi Nợ, ghi Có và hoàn tất đối soát.
- Theo dõi P95/P99 theo số lượng chân, số tài khoản nguồn/nhận, kênh và loại tiền.
- Đo thời gian từ lúc chấp nhận chỉ thị đến khi tất cả chân ghi sổ hoàn tất hoặc chuyển trạng thái chờ có kiểm soát.
- Theo dõi số giao dịch có chân bị treo, tuổi tồn đọng tài khoản trung gian, tỷ lệ retry và tỷ lệ phải đảo/hoàn.
- Ưu tiên giao dịch theo SLA và mức độ quan trọng nhưng không bỏ qua kiểm tra quyền, số dư hoặc phê duyệt.

Ngưỡng thời gian cụ thể phải theo SLA sản phẩm. Một lệnh một nguồn/một người nhận không nhất thiết có cùng SLA với một lệnh gồm nhiều nguồn, nhiều người nhận hoặc có phân bổ trả nợ.

### 12.2. Tính đúng của số dư

Trong xử lý đồng thời, phải bảo đảm:

- Mỗi tài khoản nguồn được kiểm tra số dư khả dụng sau khi tính khoản giữ và giao dịch đã dành tiền.
- Nhiều chân nguồn trên cùng một tài khoản được cộng dồn trước khi xác định tổng tiền cần trích.
- Không cho hai chỉ thị độc lập cùng sử dụng một phần số dư khả dụng.
- Một chỉ thị nhiều chân chỉ được ghi nhận kết quả theo đúng quy tắc tất cả/không có gì hoặc thanh toán từng phần đã thỏa thuận.
- Tổng ghi Nợ và tổng ghi Có cân bằng theo từng loại tiền và từng chứng từ.
- Phí/thuế không bị thu lặp khi retry hoặc khi xử lý lại chân giao dịch.
- Một chân đã ghi sổ không bị ghi lại chỉ vì một chân khác còn chờ.
- Bút toán đảo/hoàn không xóa lịch sử và không làm thay đổi các chân độc lập khác.

### 12.3. Giao dịch chưa rõ kết quả

Nếu ngân hàng mất phản hồi sau khi đã ghi Nợ một số nguồn hoặc đã ghi Có một số người nhận, cần tra cứu bằng mã chỉ thị gốc và đối chiếu:

1. Danh sách chân nguồn và số tiền đã ghi Nợ.
2. Danh sách chân nhận và số tiền đã ghi Có.
3. Phí, thuế và các khoản đã ghi nhận.
4. Số dư tài khoản trung gian còn lại.
5. Trạng thái tổng thể của chỉ thị và từng chân.

Không tạo mã chỉ thị mới để thử lại toàn bộ giao dịch. Nếu chỉ một chân còn chờ, tiếp tục xử lý chân đó theo mã gốc; không ghi lại các chân đã thành công. Nếu chưa thể xác định kết quả, giữ trạng thái chờ, không hoàn hoặc ghi Nợ thêm trước khi đối soát.

### 12.4. Đối soát cuối ngày

Đối soát cần so sánh:

- Chỉ thị khách hàng và các chân phân bổ.
- Quyền phê duyệt trên từng tài khoản nguồn.
- Số dư trước/sau, khoản giữ và khoản đã dành.
- Bút toán Nợ/Có của từng tài khoản khách hàng.
- Phí, thuế và doanh thu/phải trả liên quan.
- Số dư tài khoản trung gian và danh sách chân còn chờ.
- Bút toán hoàn/đảo và trạng thái cuối cùng của từng chân.

Các sai lệch thường gặp gồm tổng tiền nguồn không bằng tổng phân bổ người nhận; một tài khoản nguồn bị trích lặp; một người nhận bị ghi Có hai lần; phí bị thu theo số chân thay vì số lệnh; tài khoản trung gian còn dư không rõ; hoặc trạng thái tổng thể thành công trong khi một chân vẫn thất bại. Mỗi sai lệch cần mã chỉ thị, mã chân, tài khoản, số tiền, loại tiền, thời điểm, trạng thái, người xử lý và thời hạn.

## 13. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau dùng để xác nhận bút toán cho một giao dịch chạm nhiều tài khoản. Tên tài khoản kế toán, phí, thuế, hạn mức và quy tắc thanh toán một phần phải được thay bằng chính sách thực tế của ngân hàng.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| IT-01 | Chuyển 120 triệu từ A sang B cùng ngân hàng, không phí | Nợ nghĩa vụ tiền gửi A 120 triệu; Có nghĩa vụ tiền gửi B 120 triệu. |
| IT-02 | Hai nguồn A1 80 triệu và A2 40 triệu chuyển vào B | Hai dòng Nợ riêng; một dòng Có 120 triệu; tổng Nợ bằng tổng Có. |
| IT-03 | Một nguồn A chuyển 120 triệu, B1 nhận 70 triệu, B2 nhận 50 triệu | Một dòng Nợ 120 triệu; hai dòng Có 70/50 triệu; mỗi tài khoản nhận đúng số tiền. |
| IT-04 | T-900 có hai nguồn, hai người nhận, phí 10.000 và thuế giả định 1.000 | Tổng Nợ 120.011.000; tổng Có 120.011.000; tiền chuyển gốc vẫn là 120 triệu. |
| IT-05 | A1 đủ số dư nhưng A2 thiếu số dư; chỉ thị quy định tất cả hoặc không có gì | Từ chối toàn bộ; không ghi Nợ riêng A1 hoặc ghi Có một phần. |
| IT-06 | Người ký có quyền trên A1 nhưng không có quyền trên A2 | Không chấp nhận trích A2; yêu cầu đúng thẩm quyền cho từng tài khoản nguồn. |
| IT-07 | Một chân nhận là tài khoản đã đóng | Xử lý theo quy tắc tất cả/không có gì hoặc thanh toán một phần đã thỏa thuận; không chuyển sang tài khoản khác tùy ý. |
| IT-08 | Phí tính theo chỉ thị cho lệnh có hai người nhận | Thu một lần theo biểu phí; không nhân phí theo số chân. |
| IT-09 | Phí tính theo từng người nhận | Tính phí riêng cho từng chân nhận theo biểu phí; tổng phí bằng tổng cấu phần. |
| IT-10 | Phí phân bổ giữa A1/A2 theo tỷ lệ 75%/25% | Tổng phí phân bổ khớp phí đã tính; làm tròn theo quy tắc và lưu từng phần. |
| IT-11 | Chuyển tiền từ tài khoản thanh toán để trả khoản vay gồm gốc/lãi/phí phải thu | Ghi Nợ tiền gửi và ghi Có đúng từng khoản phải thu theo thứ tự phân bổ đã thỏa thuận. |
| IT-12 | Chuyển từ tài khoản thanh toán sang tiền gửi có kỳ hạn cùng chủ sở hữu | Ghi Nợ nghĩa vụ tiền gửi thanh toán và ghi Có nghĩa vụ tiền gửi có kỳ hạn; chỉ khi hồ sơ mở tiền gửi hợp lệ. |
| IT-13 | Giao dịch xử lý hai giai đoạn, đã ghi Nợ nguồn nhưng chưa ghi Có người nhận | Ghi Có tài khoản chuyển tiền nội bộ chờ; số dư treo liên kết mã chỉ thị và có thời hạn xử lý. |
| IT-14 | Chân nhận thành công, chân khác thất bại trong chỉ thị tất cả hoặc không có gì | Không báo thành công toàn bộ; xử lý đảo/thu hồi hoặc chuyển cấp theo quy tắc. |
| IT-15 | Chân nhận thất bại trong sản phẩm cho phép thanh toán từng phần | Ghi rõ chân thành công/thất bại, số tiền hoàn và trạng thái hoàn tất một phần. |
| IT-16 | Cùng mã T-900 được gửi lại sau khi tất cả chân đã ghi sổ | Trả trạng thái gốc; không ghi Nợ/Có hoặc thu phí/thuế lần hai. |
| IT-17 | Hai chỉ thị độc lập T-901 và T-902 cùng trích A1, mỗi lệnh 20 triệu | Mỗi lệnh có bút toán riêng; tổng giảm A1 40 triệu nếu đủ số dư và thẩm quyền. |
| IT-18 | A1 có khả dụng 30 triệu, hai chỉ thị độc lập cùng yêu cầu 20 triệu | Không dành tiền cho cả hai; lệnh được chấp nhận trước làm giảm khả dụng, lệnh sau được kiểm tra lại. |
| IT-19 | Một chân đã ghi sổ, chân khác còn chờ và phản hồi tổng thể bị mất | Tra cứu theo mã gốc; không ghi lại chân đã thành công; tiếp tục/đối soát chân còn chờ. |
| IT-20 | Giao dịch thất bại sau khi đã ghi Nợ nguồn vào tài khoản chờ | Tạo bút toán hoàn có tham chiếu; đưa tài khoản chờ về 0 sau khi hoàn tất. |
| IT-21 | Tài khoản trung gian còn số dư sau khi mọi chân đã hoàn tất | Phát hiện sai lệch; xác định và giải phóng khoản treo theo bút toán có căn cứ. |
| IT-22 | Giao dịch có nhiều loại tiền | Cân đối theo từng loại tiền và quy tắc ngoại hối; không cộng trực tiếp các loại tiền để kết luận cân bằng. |
| IT-23 | Một tài khoản nhận bị phong tỏa ghi Có | Không ghi Có trái phạm vi; xử lý chân đó theo quyết định và quy tắc giao dịch. |
| IT-24 | Một chỉ thị có nhiều chân và được xử lý tải cao | Báo cáo P95/P99 theo số chân; không trừ lặp, không bỏ sót chân và số dư từng tài khoản chính xác. |
| IT-25 | Đối soát cuối ngày có tổng nguồn khác tổng người nhận | Đưa vào danh sách sai lệch; không tự điều chỉnh một chân để ép cân bằng. |
| IT-26 | Phát hiện một chân ghi Có sai tài khoản | Đính chính/đảo theo căn cứ, tham chiếu bút toán gốc và lưu lịch sử; không xóa chứng từ gốc. |

### 13.1. Tự đối chiếu tình huống T-900

Với chỉ thị T-900:

1. Tiền chuyển gốc từ nguồn: A1 90 triệu + A2 30 triệu = 120 triệu đồng.
2. Phân bổ người nhận: B1 70 triệu + B2 50 triệu = 120 triệu đồng.
3. Phí và thuế: 10.000 + 1.000 = 11.000 đồng, trích từ A1.
4. Tổng ghi Nợ: A1 90.011.000 + A2 30.000.000 = 120.011.000 đồng.
5. Tổng ghi Có: B1 70.000.000 + B2 50.000.000 + phí 10.000 + thuế 1.000 = 120.011.000 đồng.
6. A1 còn số dư sổ cái 59.989.000 đồng; sau khoản giữ 20 triệu, khả dụng 39.989.000 đồng.
7. A2 còn số dư sổ cái 70 triệu; sau khoản giữ 5 triệu, khả dụng 65 triệu.
8. B1 có số dư sổ cái 110 triệu; B2 có số dư sổ cái 55 triệu.
9. Gửi lại T-900 không tạo thêm bất kỳ dòng Nợ/Có nào. Một chỉ thị mới với mã khác phải được đánh giá riêng.

## 14. Checklist kiểm tra bút toán nhiều tài khoản

Trước khi hoàn tất giao dịch, người xử lý cần xác nhận:

- [ ] Đã xác định đây là một chỉ thị nhiều chân hay nhiều chỉ thị độc lập.
- [ ] Mã chỉ thị gốc và mã từng chân được liên kết rõ ràng.
- [ ] Mỗi tài khoản nguồn có quyền trích tiền và hạn mức hợp lệ.
- [ ] Số dư khả dụng được kiểm tra riêng trên từng nguồn, sau khoản giữ và lệnh đã dành.
- [ ] Tổng tiền chuyển gốc bằng tổng các chân ghi Nợ tiền chuyển và tổng các chân ghi Có thụ hưởng.
- [ ] Mỗi tài khoản nhận đúng chủ tài khoản, loại tiền, trạng thái và số tiền phân bổ.
- [ ] Phí, thuế và khoản thu hộ được tách riêng; người chịu phí và cách tính đúng biểu phí.
- [ ] Quy tắc tất cả/không có gì hoặc thanh toán một phần được xác định trước.
- [ ] Bút toán Nợ/Có cân bằng theo từng loại tiền và chứng từ.
- [ ] Tài khoản trung gian chỉ được dùng khi quy trình nhiều bước cần thiết và có thời hạn đối soát.
- [ ] Retry cùng mã không ghi lại chân đã thành công hoặc thu phí lần hai.
- [ ] Hai chỉ thị độc lập cùng trích một tài khoản được kiểm tra cộng dồn số dư và hạn mức.
- [ ] Bút toán đảo/hoàn có tham chiếu đến giao dịch gốc và không xóa lịch sử.
- [ ] Đã đối chiếu số dư từng tài khoản, tài khoản trung gian và trạng thái từng chân.
- [ ] Giao dịch chưa rõ kết quả có người phụ trách, trạng thái và thời hạn xử lý.

Một giao dịch chạm nhiều tài khoản chỉ được coi là hoàn tất khi từng chân nguồn, chân nhận, phí/thuế và bút toán liên quan khớp với chỉ thị đã được phê duyệt. Nếu một chân chưa rõ kết quả, phải giữ trạng thái chờ và đối soát theo mã gốc; không gửi lại bằng mã mới, không ghi Nợ lần hai và không báo thành công toàn bộ khi chưa đủ bằng chứng.
