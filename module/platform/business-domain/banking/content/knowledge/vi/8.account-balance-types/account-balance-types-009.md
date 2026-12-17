# Số dư theo từng đồng tiền trong cùng quan hệ khách hàng

Một khách hàng có thể duy trì nhiều tài khoản bằng nhiều đồng tiền trong cùng một quan hệ khách hàng: tài khoản thanh toán VND, tài khoản USD, tiền gửi EUR, khoản vay VND và tài khoản nhận tiền từ nước ngoài. Một số ngân hàng còn cung cấp một tài khoản đa ngoại tệ, trong đó mỗi đồng tiền được theo dõi bằng một số dư riêng. Dù tổ chức hồ sơ theo cách nào, ngân hàng phải xác định được **số tiền khách hàng đang có hoặc đang nợ ở từng đồng tiền**, phần nào được phép sử dụng, phần nào bị giữ hoặc phong tỏa và giao dịch nào đã làm thay đổi số dư.

Số dư USD và số dư VND không thể cộng trực tiếp thành một số tiền duy nhất. Nếu màn hình quan hệ khách hàng hiển thị tổng tài sản quy đổi sang VND, đó là giá trị tham khảo theo tỷ giá và thời điểm định giá; nó không có nghĩa khách hàng có thể rút số tiền VND đó từ tài khoản USD. Muốn sử dụng tiền ở đồng tiền khác, phải có giao dịch chuyển đổi ngoại tệ hoặc nghiệp vụ được phép theo hợp đồng.

Bài này giải thích cách tổ chức và tính số dư theo từng đồng tiền, cách chuyển đổi ngoại tệ tác động đến hai bên số dư, cách xử lý hạn mức và phí, cùng các yêu cầu đối soát khi giao dịch nhiều đồng tiền.

## 1. Quan hệ khách hàng, tài khoản và đồng tiền

Cần phân biệt ba cấp dữ liệu:

| Cấp | Ý nghĩa | Ví dụ |
|---|---|---|
| Quan hệ khách hàng | Hồ sơ tổng hợp một khách hàng hoặc một pháp nhân tại ngân hàng, liên kết các sản phẩm và tài khoản. | Công ty A có tài khoản thanh toán, tiền gửi, khoản vay và dịch vụ thanh toán quốc tế. |
| Tài khoản/sản phẩm | Quan hệ tiền gửi, tiền vay hoặc sản phẩm cụ thể với điều khoản riêng. | Tài khoản thanh toán số 001, tiền gửi có kỳ hạn số 002, khoản vay số 003. |
| Số dư theo đồng tiền | Số dư được theo dõi riêng cho từng đồng tiền trong tài khoản hoặc sản phẩm. | Tài khoản đa ngoại tệ có các số dư con VND, USD và EUR. |

Một quan hệ khách hàng có thể gồm nhiều tài khoản cùng đồng tiền và nhiều tài khoản khác đồng tiền. Một tài khoản đa ngoại tệ có thể có nhiều số dư con nhưng vẫn dùng chung một mã tài khoản hoặc một hồ sơ sản phẩm. Ngân hàng phải xác định mô hình nào đang được áp dụng vì điều kiện phí, quyền ghi Nợ/Ghi Có, hạn mức và sao kê có thể khác nhau.

### 1.1. Một quan hệ khách hàng không phải một ví tiền chung

Ví dụ, khách hàng có:

- Tài khoản thanh toán VND: 80.000.000 VND.
- Tài khoản thanh toán USD: 2.000 USD.
- Tiền gửi có kỳ hạn EUR: 5.000 EUR.
- Khoản vay VND còn dư nợ: 120.000.000 VND.

Các số dư này thuộc những sản phẩm và đồng tiền khác nhau. Không thể lấy 80 triệu VND cộng trực tiếp với 2.000 USD và 5.000 EUR. Cũng không thể tự động dùng tiền gửi EUR để bù trừ khoản vay VND nếu hợp đồng không cho phép cầm cố, chuyển đổi hoặc khấu trừ.

Màn hình tổng quan quan hệ khách hàng có thể quy đổi các số dư sang một đồng tiền báo cáo để xem tổng tài sản và nghĩa vụ. Việc quy đổi đó không làm thay đổi số dư gốc và không tạo ra quyền sử dụng chéo giữa các tài khoản.

### 1.2. Tài khoản đơn tiền và tài khoản đa ngoại tệ

| Mô hình | Cách theo dõi | Điểm cần làm rõ |
|---|---|---|
| Tài khoản đơn tiền | Mỗi tài khoản chỉ có một đồng tiền hạch toán. | Giao dịch khác đồng tiền phải qua tài khoản/khâu chuyển đổi riêng. |
| Nhiều tài khoản đơn tiền trong một quan hệ khách hàng | Mỗi tài khoản có số dư và điều khoản riêng. | Quyền chuyển tiền giữa các tài khoản, phí nội bộ, hạn mức và điều kiện quy đổi. |
| Một tài khoản đa ngoại tệ | Một mã tài khoản có nhiều số dư con theo từng đồng tiền. | Sổ phụ, số dư khả dụng, phí, lãi, giữ chỗ và quyền giao dịch phải được phân biệt theo đồng tiền. |

Dù theo mô hình nào, mỗi bút toán tiền tệ phải có đồng tiền xác định. Nếu một giao dịch làm giảm USD và tăng VND, phải ghi nhận riêng hai chân giao dịch và tỷ giá dùng để quy đổi.

## 2. Các loại số dư cần theo dõi riêng theo từng đồng tiền

Mỗi đồng tiền cần có số dư sổ cái và số dư khả dụng riêng. Ngoài ra, ngân hàng có thể theo dõi các khoản đang giữ chỗ, phong tỏa, chờ ghi sổ hoặc chờ xác nhận.

| Loại số dư | Ý nghĩa | Ví dụ với số dư USD |
|---|---|---:|
| Số dư sổ cái | Tổng số dư theo các bút toán đã được ghi nhận bằng đồng tiền đó. | 2.000 USD |
| Số dư khả dụng | Phần khách hàng được phép sử dụng sau khi trừ các khoản hạn chế và cam kết chưa được phản ánh đầy đủ. | 1.500 USD |
| Số dư giữ chỗ | Tiền được dành riêng cho một lệnh hoặc giao dịch chưa hoàn tất. | 300 USD |
| Số dư phong tỏa | Tiền bị hạn chế sử dụng theo căn cứ hợp lệ. | 200 USD |
| Ghi Nợ đang chờ | Khoản ghi Nợ đã cam kết hoặc đang xử lý nhưng chưa hoàn tất hạch toán. | 100 USD |
| Ghi Có đang chờ | Khoản tiền đến chưa đủ điều kiện để tính là tiền khả dụng. | 400 USD |
| Số dư có kỳ hạn | Tiền gửi có kỳ hạn, có điều kiện rút và đáo hạn riêng. | 5.000 EUR |
| Dư nợ theo đồng tiền | Khoản vay hoặc thấu chi được ghi nhận bằng đồng tiền tương ứng. | 10.000 USD |

Công thức khái quát cho số dư khả dụng theo một đồng tiền:

Số dư khả dụng = Số dư sổ cái - Tiền giữ chỗ - Tiền phong tỏa - Các khoản ghi Nợ đã cam kết chưa nằm trong các khoản giữ chỗ/phong tỏa + Hạn mức thấu chi được phép bằng đồng tiền đó.

Chỉ trừ riêng khoản ghi Nợ cam kết nếu khoản đó chưa được tính trong tiền giữ chỗ hoặc phong tỏa. Nếu một khoản đã được trừ trong giữ chỗ rồi lại bị trừ lần nữa ở nhóm ghi Nợ chờ, số dư khả dụng sẽ thấp sai.

Khoản Ghi Có đang chờ không được tự động cộng vào số dư khả dụng. Chỉ khi giao dịch đã đủ điều kiện ghi Có theo quy tắc sản phẩm và tuyến thanh toán, số tiền mới được đưa vào số dư có thể sử dụng.

### 2.1. Số dư có và số dư nợ theo từng đồng tiền

Một khách hàng có thể đồng thời có số dư Có VND và dư nợ USD. Đây là hai nghĩa vụ khác nhau. Không được tự động lấy giá trị quy đổi của số dư Có VND để xóa dư nợ USD, trừ khi có thỏa thuận bù trừ hoặc giao dịch chuyển đổi hợp lệ.

Nếu một tài khoản cho phép thấu chi bằng USD, số dư khả dụng USD có thể gồm hạn mức thấu chi USD đã được phê duyệt. Hạn mức VND không tự động trở thành hạn mức USD. Mỗi đồng tiền cần có hạn mức, lãi suất, tài sản bảo đảm và điều kiện sử dụng phù hợp.

### 2.2. Số dư gốc và số dư quy đổi báo cáo

Số dư gốc là số tiền thực tế khách hàng nắm giữ hoặc còn nợ theo đồng tiền tài khoản. Số dư quy đổi là giá trị tham khảo bằng đồng tiền báo cáo, được tính theo tỷ giá tại thời điểm định giá.

Ví dụ:

| Đồng tiền | Số dư gốc | Tỷ giá tham khảo | Giá trị quy đổi VND |
|---|---:|---:|---:|
| VND | 80.000.000 VND | 1 VND = 1 VND | 80.000.000 VND |
| USD | 2.000 USD | 25.000 VND/USD | 50.000.000 VND |
| EUR | 1.000 EUR | 27.000 VND/EUR | 27.000.000 VND |
| **Tổng giá trị tham khảo** |  |  | **157.000.000 VND** |

157 triệu VND chỉ là tổng giá trị quy đổi theo tỷ giá tham khảo trong ví dụ. Khách hàng không thể mặc nhiên rút 157 triệu VND nếu trong đó có tiền gửi kỳ hạn, tiền bị phong tỏa hoặc ngoại tệ chưa được bán đổi. Khi tỷ giá thay đổi, giá trị quy đổi có thể thay đổi dù số dư gốc USD và EUR không đổi.

## 3. Hồ sơ cần có để quản lý số dư đa tiền tệ

Để xác định đúng số dư trong cùng quan hệ khách hàng, hồ sơ cần giữ các thông tin sau:

| Hồ sơ | Trường nghiệp vụ quan trọng | Tác động |
|---|---|---|
| Hồ sơ khách hàng/quan hệ khách hàng | Mã khách hàng, pháp nhân, phân khúc, trạng thái và đồng tiền báo cáo. | Liên kết đúng các tài khoản mà không gộp nhầm chủ thể. |
| Hồ sơ tài khoản | Mã tài khoản, loại sản phẩm, đồng tiền được phép, ngày mở, trạng thái và quyền ghi Nợ/Ghi Có. | Xác định đồng tiền và điều kiện giao dịch. |
| Hồ sơ số dư con | Đồng tiền, số dư sổ cái, khả dụng, giữ chỗ, phong tỏa và ngày giá trị. | Theo dõi từng vị thế tiền tệ độc lập. |
| Hồ sơ sản phẩm | Lãi suất, phí, kỳ hạn, hạn mức và quy tắc chuyển đổi. | Xác định quyền và nghĩa vụ theo từng đồng tiền. |
| Hồ sơ tỷ giá | Cặp tiền, chiều mua/bán, tỷ giá, nguồn, thời điểm báo giá, thời hạn hiệu lực và biên độ. | Xác định số tiền quy đổi và giá trị giao dịch. |
| Hồ sơ lệnh ngoại tệ | Đồng tiền nguồn/đích, số tiền nguồn/đích, tài khoản, mã báo giá và mã lệnh. | Truy vết hai chân của một giao dịch chuyển đổi. |
| Hồ sơ phí | Đồng tiền thu phí, bên chịu phí, cách tính, thuế, miễn giảm và thời điểm thu. | Tránh trừ nhầm đồng tiền hoặc thu phí hai lần. |
| Hồ sơ bút toán | Tài khoản kế toán, đồng tiền, số tiền, bên Nợ/Có, ngày hạch toán, ngày giá trị. | Đối chiếu sổ phụ và sổ cái theo từng đồng tiền. |
| Hồ sơ thanh toán bên ngoài | Mã nostro/vostro, ngân hàng đại lý, mã tham chiếu, trạng thái và ngày giá trị. | Đối chiếu dòng tiền ngoại tệ thực tế với nghĩa vụ khách hàng. |

Không nên chỉ lưu số tiền quy đổi VND ở cấp quan hệ khách hàng. Phải giữ số tiền gốc và đồng tiền của từng số dư để có thể tái lập sao kê và phép tính lãi/phí.

## 4. Quy tắc cộng gộp số dư

Có thể cộng các số dư cùng đồng tiền nếu chúng thuộc phạm vi tổng hợp được phép. Không được cộng trực tiếp số dư khác đồng tiền.

### 4.1. Cộng số dư cùng đồng tiền

Nếu khách hàng có hai tài khoản thanh toán VND, mỗi tài khoản có số dư sổ cái 20 triệu và 30 triệu VND, tổng số dư sổ cái VND của nhóm tài khoản là 50 triệu VND, nếu báo cáo được phép tổng hợp cả hai tài khoản.

Tuy nhiên, số dư khả dụng của nhóm không nhất thiết bằng tổng số dư sổ cái. Cần trừ giữ chỗ, phong tỏa và nghĩa vụ của từng tài khoản; đồng thời không bù trừ số dư Có của một tài khoản với dư nợ của tài khoản khác nếu không có quyền bù trừ hợp lệ.

### 4.2. Không cộng trực tiếp khác đồng tiền

USD, EUR, JPY và VND có đơn vị giá trị khác nhau. Tổng số tiền danh nghĩa không có ý nghĩa nếu chưa quy đổi. Khi tổng hợp báo cáo, cần chọn đồng tiền báo cáo và tỷ giá quy đổi phù hợp.

Quy tắc quy đổi cần xác định:

- Đồng tiền báo cáo.
- Cặp tỷ giá và chiều áp dụng.
- Nguồn tỷ giá được phép sử dụng.
- Ngày và thời điểm định giá.
- Tỷ giá mua, bán hay tỷ giá kế toán.
- Quy tắc làm tròn.
- Cách xử lý đồng tiền không có tỷ giá trực tiếp.
- Cách thể hiện số dư bị phong tỏa hoặc chưa khả dụng trong báo cáo.

Không dùng tỷ giá mua/bán giao dịch của khách hàng để thay thế tỷ giá định giá báo cáo nếu chính sách kế toán hoặc báo cáo quy định tỷ giá khác.

### 4.3. Không tự động bù trừ tài sản và nghĩa vụ khác đồng tiền

Ví dụ, khách hàng có 100.000.000 VND tiền gửi và khoản vay 2.000 USD. Báo cáo tài sản ròng có thể quy đổi cả hai về VND để tham khảo. Nhưng ngân hàng không được tự động ghi giảm tiền gửi VND để thanh toán khoản vay USD nếu chưa có chỉ thị chuyển đổi hoặc quyền khấu trừ hợp lệ.

Việc bù trừ phải có căn cứ hợp đồng, đồng tiền thanh toán, tỷ giá, ngày giá trị, phí và sự chấp thuận theo quy định.

## 5. Giao dịch làm thay đổi số dư theo từng đồng tiền

Mỗi nghiệp vụ phải thể hiện đồng tiền trước và sau giao dịch. Một giao dịch cùng đồng tiền chỉ làm thay đổi số dư trong đồng tiền đó; giao dịch chuyển đổi ngoại tệ làm thay đổi ít nhất hai số dư gốc.

| Nghiệp vụ | Số dư bị tác động | Điều cần kiểm tra |
|---|---|---|
| Nộp tiền VND | Số dư VND tăng. | Nguồn tiền, tài khoản nhận và quyền Ghi Có. |
| Chuyển nội bộ USD | Tài khoản USD nguồn giảm, tài khoản USD đích tăng. | Hai tài khoản cùng đồng tiền và đủ quyền giao dịch. |
| Nhận chuyển khoản EUR | Số dư EUR tăng khi đủ điều kiện ghi Có. | Mã tham chiếu, ngân hàng gửi, phí trung gian và ngày giá trị. |
| Bán USD lấy VND | Số dư USD giảm, số dư VND tăng. | Tỷ giá bán USD, số tiền hai chân, phí và làm tròn. |
| Mua USD bằng VND | Số dư VND giảm, số dư USD tăng. | Tỷ giá mua USD, số tiền hai chân, phí và hạn mức ngoại tệ. |
| Thu phí bằng VND cho giao dịch USD | Số dư USD có thể giảm theo tiền giao dịch; số dư VND giảm theo phí. | Điều khoản cho phép thu phí khác đồng tiền và cách quy đổi. |
| Trả lãi tiền gửi USD | Số dư USD tăng. | Lãi suất USD, số dư chịu lãi và ngày giá trị. |
| Thu nợ vay EUR | Số dư EUR giảm, dư nợ EUR giảm. | Ủy quyền thu nợ, thứ tự phân bổ gốc/lãi/phí. |

### 5.1. Giao dịch cùng đồng tiền

Khi chuyển 1.000 USD từ tài khoản USD của khách hàng sang một tài khoản USD khác cùng ngân hàng:

| Tài khoản kế toán minh họa | Đồng tiền | Bên Nợ | Bên Có |
|---|---|---:|---:|
| Nghĩa vụ tiền gửi khách hàng A | USD | 1.000 |  |
| Nghĩa vụ tiền gửi khách hàng B | USD |  | 1.000 |

Số dư USD của A giảm 1.000 USD, B tăng 1.000 USD. Không phát sinh chuyển đổi ngoại tệ. Nếu hai tài khoản có điều kiện phí khác nhau, phí được ghi nhận riêng theo quy tắc sản phẩm.

### 5.2. Giao dịch khác đồng tiền

Khi khách hàng bán USD và nhận VND, ngân hàng phải ghi nhận chân USD và chân VND riêng. Không thể ghi một bút toán duy nhất chỉ có số tiền quy đổi VND mà bỏ mất số USD đã bán.

Nếu giao dịch qua ngân hàng đại lý, các tài khoản nostro/vostro và nghĩa vụ thanh toán cũng phải được theo dõi theo đúng đồng tiền. Một khoản USD thanh toán qua tài khoản nostro USD không được đối chiếu trực tiếp với số dư VND trên sổ khách hàng nếu chưa có bước quy đổi.

## 6. Chuyển đổi ngoại tệ và cách chọn tỷ giá

Chuyển đổi ngoại tệ là giao dịch khách hàng bán một đồng tiền và mua một đồng tiền khác theo tỷ giá và điều kiện đã được xác nhận.

### 6.1. Các thành phần của báo giá

| Thành phần | Ý nghĩa |
|---|---|
| Đồng tiền khách hàng bán | Đồng tiền bị ghi Nợ. |
| Đồng tiền khách hàng mua | Đồng tiền được ghi Có. |
| Số tiền bán | Số tiền nguồn khách hàng đồng ý chuyển đổi. |
| Số tiền mua | Số tiền đích được xác định theo tỷ giá và quy tắc làm tròn. |
| Tỷ giá | Tỷ lệ quy đổi theo chiều mua/bán áp dụng cho ngân hàng. |
| Thời điểm báo giá | Mốc xác định tỷ giá và thời hạn khách hàng có thể chấp nhận. |
| Biên độ/phí | Khoản chênh lệch tỷ giá hoặc phí riêng theo sản phẩm. |
| Ngày giá trị | Ngày có hiệu lực thanh toán/ghi nhận ngoại tệ. |
| Mã báo giá | Mã tham chiếu để chứng minh mức giá khách hàng đã chấp nhận. |

Cần thể hiện rõ chiều tỷ giá. Ví dụ 25.000 VND/USD có nghĩa một USD tương đương 25.000 VND theo chiều quy đổi đang được nêu. Nếu khách hàng bán USD cho ngân hàng, ngân hàng áp dụng tỷ giá mua USD của ngân hàng; nếu khách hàng mua USD, áp dụng tỷ giá bán USD. Hai tỷ giá này có thể khác nhau.

### 6.2. Ví dụ bán USD lấy VND

Giả sử khách hàng bán 100 USD, tỷ giá ngân hàng mua USD là 25.000 VND/USD. Số tiền VND trước phí là:

100 USD × 25.000 VND/USD = 2.500.000 VND.

Nếu phí chuyển đổi là 10.000 VND được thu từ số tiền nhận, khách hàng được ghi Có ròng 2.490.000 VND.

| Thành phần | Đồng tiền | Số tiền |
|---|---|---:|
| Ghi Nợ tài khoản nguồn | USD | 100 USD |
| Giá trị quy đổi trước phí | VND | 2.500.000 VND |
| Phí chuyển đổi | VND | 10.000 VND |
| Ghi Có tài khoản đích | VND | 2.490.000 VND |

Số dư USD giảm 100 USD. Số dư VND tăng 2.490.000 VND. Không cộng 100 USD vào 2.490.000 VND thành một số dư duy nhất.

Ví dụ bút toán minh họa theo hai chân tiền tệ:

| Tài khoản kế toán minh họa | Đồng tiền | Bên Nợ | Bên Có |
|---|---|---:|---:|
| Nghĩa vụ tiền gửi khách hàng bán USD | USD | 100 |  |
| Tài khoản vị thế/đối ứng ngoại tệ USD | USD |  | 100 |
| Tài khoản vị thế/đối ứng ngoại tệ VND | VND | 2.500.000 |  |
| Nghĩa vụ tiền gửi khách hàng mua VND | VND |  | 2.490.000 |
| Thu nhập phí dịch vụ | VND |  | 10.000 |

Các tài khoản vị thế và cách ghi nhận chênh lệch tỷ giá thực tế tùy sơ đồ tài khoản của ngân hàng. Hai chân phải được đối chiếu theo mã giao dịch và tỷ giá đã chấp nhận.

### 6.3. Mua USD bằng VND

Nếu khách hàng mua 100 USD theo tỷ giá bán USD 25.200 VND/USD, số tiền VND trước phí là 2.520.000 VND. Nếu phí 10.000 VND thu riêng từ tài khoản VND, tổng giảm số dư VND là 2.530.000 VND; số dư USD tăng 100 USD.

| Thành phần | Đồng tiền | Số tiền |
|---|---|---:|
| Ghi Nợ tài khoản nguồn | VND | 2.520.000 VND |
| Phí riêng | VND | 10.000 VND |
| Ghi Có tài khoản đích | USD | 100 USD |
| Tổng giảm tài khoản VND | VND | 2.530.000 VND |

Ngân hàng phải kiểm tra số dư khả dụng VND và điều kiện nhận USD. Nếu tài khoản đích USD bị hạn chế Ghi Có hoặc không đủ điều kiện nhận ngoại tệ, giao dịch không được hoàn tất như thể đã mua xong.

### 6.4. Tỷ giá thay đổi sau khi báo giá

Nếu khách hàng chấp nhận báo giá trong thời hạn hiệu lực, ngân hàng phải giữ được mức giá đã chấp nhận theo điều kiện báo giá. Nếu báo giá hết hạn trước khi khách hàng xác nhận, ngân hàng cần báo giá mới và yêu cầu khách hàng chấp thuận lại.

Không được dùng tỷ giá hiện tại để tính lại một giao dịch đã được chốt hợp lệ theo báo giá còn hiệu lực, trừ khi điều khoản báo giá có quy định điều chỉnh cụ thể. Nếu giao dịch chưa được chấp nhận, chưa có căn cứ khóa tỷ giá thì không được ghi nhận số tiền đích như một nghĩa vụ đã xác định.

## 7. Ngày giao dịch, ngày hạch toán và ngày giá trị theo từng đồng tiền

Một giao dịch ngoại tệ có thể có các ngày khác nhau:

| Mốc | Ý nghĩa |
|---|---|
| Ngày nhận lệnh | Ngày ngân hàng nhận chỉ thị từ khách hàng. |
| Ngày chấp nhận/báo giá | Ngày khách hàng chấp thuận tỷ giá và điều kiện giao dịch. |
| Ngày giao dịch | Ngày giao dịch được xác lập theo quy tắc sản phẩm. |
| Ngày hạch toán | Ngày bút toán được ghi vào sổ. |
| Ngày giá trị | Ngày số tiền được tính lãi hoặc có hiệu lực thanh toán. |
| Ngày thanh toán | Ngày tiền thực tế được quyết toán giữa các ngân hàng/đại lý. |

Ngày giá trị có thể khác nhau giữa hai đồng tiền do lịch nghỉ, múi giờ, ngày làm việc và quy tắc thanh toán của từng đồng tiền. Giao dịch USD/VND hoặc EUR/USD có thể cần lịch làm việc của cả hai đồng tiền và ngân hàng đại lý.

Khi tính lãi, ngân hàng phải dùng số dư và ngày giá trị theo đúng đồng tiền. Không lấy ngày hạch toán VND làm ngày giá trị USD nếu quy tắc giao dịch quy định khác. Nếu một chân tiền tệ bị chậm thanh toán, hồ sơ phải thể hiện trạng thái của từng chân và ảnh hưởng đến số dư khả dụng.

## 8. Hạn mức và quyền giao dịch theo đồng tiền

Hạn mức có thể được quy định theo từng đồng tiền, theo giá trị quy đổi hoặc đồng thời cả hai.

| Loại hạn mức | Cách quản lý |
|---|---|
| Hạn mức số dư/ghi Nợ theo đồng tiền | Giới hạn số tiền VND, USD, EUR được phép giao dịch riêng. |
| Hạn mức chuyển đổi ngoại tệ | Giới hạn số tiền mua/bán theo đồng tiền và loại khách hàng. |
| Hạn mức giao dịch theo ngày | Cộng các giao dịch đã chấp nhận và đang giữ chỗ trong cùng kỳ. |
| Hạn mức tổng quy đổi | Quy đổi giao dịch về đồng tiền cơ sở theo tỷ giá và thời điểm quy định để kiểm tra giới hạn tổng. |
| Hạn mức tín dụng ngoại tệ | Hạn mức vay/giải ngân theo hợp đồng và đồng tiền được cấp. |
| Hạn mức theo kênh/người dùng | Giới hạn theo vai trò, kênh, người lập và người duyệt. |

Nếu ngân hàng dùng hạn mức tổng quy đổi VND, phải quy định tỷ giá kiểm tra hạn mức, thời điểm quy đổi và cách xử lý khi tỷ giá thay đổi trong ngày. Không được cộng danh nghĩa 10.000 USD với 100 triệu VND để so sánh hạn mức.

Quyền lập và phê duyệt giao dịch ngoại tệ cần xác định người có quyền giao dịch từng đồng tiền, quyền chấp nhận tỷ giá, quyền mua/bán ngoại tệ và hạn mức được phép. Người có quyền chuyển tiền VND không mặc nhiên có quyền mua bán ngoại tệ hoặc sử dụng hạn mức tín dụng ngoại tệ.

### 8.1. Hạn mức và giao dịch đang chờ

Giao dịch chuyển đổi đã được chấp nhận nhưng chưa thanh toán vẫn có thể tiêu thụ hạn mức theo quy tắc. Nếu lệnh timeout, không tự giải phóng hạn mức chỉ vì chưa có phản hồi. Chỉ hoàn lại hạn mức khi có bằng chứng giao dịch bị từ chối/hủy hoặc đã được xử lý theo cơ chế giải phóng.

## 9. Phí và lãi theo đồng tiền

Phí và lãi cần được xác định theo đồng tiền của sản phẩm và điều kiện thu/trả.

### 9.1. Phí thu bằng đồng tiền khác với đồng tiền giao dịch

Nếu khách hàng chuyển 1.000 USD nhưng ngân hàng thu phí bằng VND, cần nêu rõ:

- Phí được thu bằng VND theo thỏa thuận nào.
- Tỷ giá quy đổi phí nếu phí gốc được niêm yết bằng USD.
- Tỷ giá và thời điểm khóa giá trị phí.
- Tài khoản VND nào bị ghi Nợ.
- Cách xử lý nếu tài khoản VND không đủ số dư.

Không được tự động trừ phí VND vào số dư USD nếu chưa có điều khoản chuyển đổi hoặc chỉ thị hợp lệ. Nếu phí bị trừ từ số tiền nhận, phải thể hiện số tiền trước phí và số tiền ròng sau phí.

### 9.2. Lãi tiền gửi theo đồng tiền

Lãi suất tiền gửi VND, USD và EUR có thể khác nhau. Mỗi số dư tiền gửi phải tính lãi theo điều kiện sản phẩm và đồng tiền tương ứng. Nếu khách hàng có nhiều số dư con trong cùng tài khoản đa ngoại tệ, cần xác định số dư nào được hưởng lãi và cách tính riêng.

Hồ sơ tính lãi cần lưu số dư chịu lãi, lãi suất, ngày giá trị, số ngày, cơ sở tính lãi, đồng tiền trả lãi và quy tắc làm tròn. Không quy đổi số dư USD sang VND rồi dùng lãi suất VND để tính lãi cho USD.

### 9.3. Lãi vay và thấu chi ngoại tệ

Dư nợ USD phải tính lãi theo hợp đồng vay USD. Nếu khách hàng có tiền gửi VND và khoản vay USD, không được tự lấy lãi suất hoặc số dư VND để tính nghĩa vụ USD. Việc trả nợ từ VND phải thông qua giao dịch chuyển đổi ngoại tệ được phép, với tỷ giá, phí và ngày giá trị được xác định.

## 10. Phong tỏa, giữ chỗ và tài sản bảo đảm theo đồng tiền

Các hạn chế cần gắn với đúng đồng tiền và đúng khoản tiền.

| Tình trạng | Ví dụ | Ảnh hưởng |
|---|---|---|
| Giữ chỗ USD | Lệnh chuyển 500 USD đang chờ. | Số dư khả dụng USD giảm 500 USD; số dư VND không đổi. |
| Phong tỏa EUR | 2.000 EUR bị phong tỏa theo căn cứ hợp lệ. | Chỉ phần EUR bị hạn chế; không tự phong tỏa số dư VND nếu quyết định không yêu cầu. |
| Cầm cố USD | Tiền gửi USD bảo đảm khoản vay USD hoặc nghĩa vụ khác. | Không được rút/giải tỏa phần bảo đảm khi chưa đủ điều kiện. |
| Giữ chỗ VND cho lệnh mua USD | Lệnh mua ngoại tệ đã chấp nhận nhưng chưa hoàn tất. | Số dư khả dụng VND giảm; số dư USD chỉ tăng khi chân nhận được ghi Có theo quy tắc. |
| Khoản Ghi Có USD đang chờ | Tiền đến từ ngân hàng nước ngoài chưa đủ xác nhận. | Chưa cộng vào số dư khả dụng USD cho đến khi đủ điều kiện. |

Nếu phong tỏa một số tiền tương đương 1.000 USD nhưng tài khoản thực tế có nhiều đồng tiền, quyết định phải nêu rõ số tiền bị phong tỏa bằng đồng tiền nào hoặc quy tắc quy đổi nào được phép. Ngân hàng không tự chuyển đổi khoản phong tỏa giữa các đồng tiền nếu không có căn cứ.

## 11. Giao dịch ngoại tệ bị timeout và phân biệt retry với hai lệnh hợp lệ

Giao dịch đa tiền tệ thường có hai chân tiền. Nếu một chân đã được ghi nhận hoặc gửi đi nhưng phản hồi chân còn lại đến chậm, ngân hàng phải quản lý trạng thái chưa rõ kết quả và không để khách hàng bị ghi Nợ hai lần.

**Gửi lại cùng một lệnh** là cùng yêu cầu chuyển đổi được gửi lại do timeout hoặc lỗi phản hồi. Lần gửi lại phải giữ cùng mã lệnh và nội dung đã xác nhận, bao gồm đồng tiền nguồn, đồng tiền đích, số tiền, tỷ giá và mã báo giá. Ngân hàng trả trạng thái giao dịch gốc; không tạo thêm một lần ghi Nợ USD/VND, không giữ chỗ lần hai và không tiêu thụ hạn mức lần hai.

**Hai lệnh hợp lệ** là hai chỉ thị chuyển đổi độc lập có hai mã lệnh và hai lần xác nhận riêng. Dù cùng bán 100 USD để nhận VND trong cùng ngày, hai lệnh có thể là hai giao dịch riêng nếu khách hàng xác nhận hai lần và từng lệnh đủ điều kiện.

| Tình huống | Xử lý |
|---|---|
| Cùng mã lệnh, cùng cặp tiền và cùng số tiền được gửi lại | Trả trạng thái lệnh gốc; không tạo bút toán thứ hai. |
| Cùng mã lệnh nhưng đổi đồng tiền đích hoặc số tiền | Từ chối xung đột; yêu cầu tạo lệnh mới sau khi khách hàng xác nhận lại. |
| Hai mã lệnh khác nhau, hai xác nhận riêng | Xử lý độc lập; kiểm tra số dư và hạn mức cho cả hai. |
| Đã ghi Nợ đồng tiền nguồn nhưng chưa rõ chân đồng tiền đích | Giữ trạng thái tra soát; tra cứu chân thanh toán còn lại; không tự tạo giao dịch bù bằng mã mới. |
| Chân nguồn bị ghi Nợ nhưng chân đích bị từ chối | Hoàn/đảo chân nguồn hoặc thực hiện quy trình hoàn trả theo bằng chứng; giữ liên kết hai chân. |
| Tỷ giá báo giá hết hạn trước khi chấp nhận | Yêu cầu báo giá và xác nhận mới; không ghi nhận theo tỷ giá cũ nếu chưa được khóa hợp lệ. |

### 11.1. Ví dụ timeout sau khi bán ngoại tệ

Khách hàng chấp nhận bán 100 USD lấy VND. Ngân hàng ghi nhận giữ chỗ 100 USD và gửi lệnh chuyển đổi. Kênh bị timeout trước khi trả kết quả. Khách hàng bấm gửi lại.

Ngân hàng phải tra cứu mã lệnh gốc. Nếu giao dịch đã được hoàn tất, trả lại trạng thái và số tiền VND đã ghi Có. Nếu giao dịch vẫn đang xử lý, giữ nguyên khoản giữ chỗ và trạng thái chờ. Nếu giao dịch bị từ chối, giải tỏa 100 USD hoặc hoàn khoản đã ghi Nợ theo đúng bút toán. Không được bán tiếp 100 USD lần thứ hai chỉ vì ứng dụng không nhận được phản hồi.

### 11.2. Hai lệnh bán ngoại tệ độc lập

Nếu khách hàng xác nhận hai lệnh riêng, mỗi lệnh bán 100 USD, tổng số USD bị giữ chỗ hoặc ghi Nợ có thể là 200 USD. Hai lệnh có thể nhận tỷ giá khác nhau nếu được báo giá và chấp nhận tại các thời điểm khác nhau. Hồ sơ phải lưu riêng mã báo giá, tỷ giá, phí, số tiền VND nhận và trạng thái của từng lệnh.

## 12. Đối soát số dư theo từng đồng tiền

Đối soát đa tiền tệ phải kiểm tra cả số tiền gốc theo đồng tiền và giá trị quy đổi kế toán/báo cáo.

### 12.1. Nguồn dữ liệu

| Nguồn | Dữ liệu | Mục tiêu đối soát |
|---|---|---|
| Sổ phụ khách hàng | Số dư đầu/cuối, giao dịch, đồng tiền, ngày giá trị. | Xác định biến động số dư khách hàng theo từng đồng tiền. |
| Sổ cái ngân hàng | Tài khoản kế toán, đồng tiền, số tiền Nợ/Có, tỷ giá kế toán. | Xác nhận nghĩa vụ tiền gửi và tài sản/nghĩa vụ tương ứng. |
| Sổ vị thế ngoại tệ | Vị thế mua/bán, số dư theo cặp tiền, giao dịch chuyển đổi. | Xác định ngân hàng có vị thế ngoại tệ phù hợp với các giao dịch đã thực hiện. |
| Sao kê nostro/vostro | Số tiền, đồng tiền, ngày giá trị, mã tham chiếu, phí ngân hàng đại lý. | Đối chiếu tiền thực tế thanh toán ở ngân hàng đối tác. |
| Báo cáo tỷ giá | Tỷ giá áp dụng, nguồn, thời điểm và cặp tiền. | Tái lập số tiền quy đổi và chênh lệch tỷ giá. |
| Báo cáo phí/lãi | Đồng tiền, số tiền, kỳ tính, miễn giảm và bút toán. | Kiểm tra khoản thu/trả đúng sản phẩm và đúng đồng tiền. |

### 12.2. Đối chiếu theo đồng tiền trước, quy đổi sau

Trước tiên, đối chiếu số dư và giao dịch theo từng đồng tiền: USD với USD, EUR với EUR, VND với VND. Sau khi số tiền gốc khớp, mới kiểm tra giá trị quy đổi sang đồng tiền kế toán/báo cáo theo tỷ giá quy định.

Không dùng tổng quy đổi để che một khoản lệch tiền gốc. Ví dụ thiếu 100 USD nhưng thừa 2.500.000 VND có thể có giá trị quy đổi gần tương đương; điều đó không chứng minh hai khoản đã được xử lý đúng.

### 12.3. Chênh lệch tỷ giá và đánh giá lại

Giá trị quy đổi của số dư ngoại tệ có thể thay đổi khi tỷ giá kế toán thay đổi, dù số dư gốc của khách hàng không đổi. Đánh giá lại ngoại tệ phục vụ báo cáo và ghi nhận chênh lệch tỷ giá của ngân hàng không tự động làm thay đổi số dư USD/EUR của khách hàng.

Chỉ khi có giao dịch chuyển đổi hoặc điều chỉnh hợp lệ thì số dư gốc của khách hàng mới thay đổi. Hồ sơ phải phân biệt bút toán đánh giá lại kế toán với bút toán ghi Nợ/Ghi Có tài khoản khách hàng.

### 12.4. Các trường hợp lệch thường gặp

| Trường hợp | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Sổ phụ USD khác sổ cái USD | Tổng giao dịch USD hoặc số dư cuối ngày không khớp. | Đối chiếu mã bút toán, ngày giá trị và các giao dịch đang chờ. |
| Số tiền VND nhận khác báo giá | Chênh do tỷ giá, phí, làm tròn hoặc báo giá hết hạn. | Tái lập theo báo giá đã chấp nhận và điều kiện phí. |
| Nostro USD đã ghi Nợ nhưng sổ khách hàng chưa ghi Nợ | Tiền ngân hàng đã chuyển nhưng nghĩa vụ khách hàng chưa được phản ánh. | Tra cứu mã tham chiếu và trạng thái lệnh; xử lý bút toán thiếu theo thẩm quyền. |
| Sổ khách hàng đã ghi Nợ USD nhưng nostro chưa biến động | Giao dịch còn chờ thanh toán hoặc đã đi qua tuyến khác. | Kiểm tra trạng thái trung gian, ngày giá trị và tài khoản đại lý liên quan. |
| Một chân giao dịch chuyển đổi có, chân còn lại thiếu | USD đã giảm nhưng VND chưa tăng hoặc ngược lại. | Treo ngoại lệ theo mã lệnh; xác định nghĩa vụ còn lại và hoàn/điều chỉnh theo bằng chứng. |
| Phí bị thu sai đồng tiền | Phí VND bị trừ vào USD hoặc bị thu hai lần. | Kiểm tra quy tắc thu phí, tỷ giá quy đổi và hoàn khoản sai. |
| Tổng quy đổi thay đổi nhưng số dư gốc không đổi | Tỷ giá định giá cuối ngày thay đổi. | Phân biệt đánh giá lại với giao dịch khách hàng; không ghi điều chỉnh số dư gốc. |

Mọi điều chỉnh phải có căn cứ, người phê duyệt, mã giao dịch gốc, đồng tiền và số tiền trước/sau. Không bù trừ sai lệch giữa hai đồng tiền chỉ để làm cho tổng giá trị quy đổi khớp.

## 13. Tải cao và tính đúng của số dư đa tiền tệ

Khi nhiều lệnh chuyển đổi, chuyển tiền và thu phí đến đồng thời, ngân hàng phải bảo đảm số dư từng đồng tiền và tổng hạn mức được cập nhật nhất quán. Một tài khoản có thể đủ USD nhưng thiếu VND; một giao dịch chuyển đổi có thể tiêu thụ đồng thời số dư của hai đồng tiền.

### 13.1. Giữ chỗ đúng đồng tiền

Khi khách hàng bán 100 USD lấy VND, ngân hàng phải giữ chỗ 100 USD ở tài khoản nguồn theo quy tắc. Không giữ chỗ 100 đơn vị ở tài khoản VND hoặc trừ giá trị quy đổi mà không có căn cứ. Nếu phí thu bằng VND, cần kiểm tra riêng số dư khả dụng VND để thu phí.

Nếu giao dịch dùng số tiền VND nhận để khấu trừ phí, số tiền VND ghi Có phải là số tiền ròng đã được xác nhận. Không được ghi Có toàn bộ rồi thu phí thêm lần nữa nếu khách hàng đã chấp nhận phí trừ trực tiếp vào số tiền nhận.

### 13.2. Hai giao dịch đồng thời trên cùng một số dư

Giả sử số dư USD khả dụng là 150 USD. Hai lệnh độc lập, mỗi lệnh bán 100 USD, đến đồng thời. Ngân hàng chỉ được chấp nhận tổng lượng USD không vượt 150 USD cộng hạn mức ngoại tệ được phép. Nếu lệnh thứ nhất giữ chỗ 100 USD, lệnh thứ hai chỉ còn 50 USD khả dụng và phải bị từ chối hoặc chờ theo quy tắc.

Nếu lệnh đầu bị gửi lại do timeout với cùng mã lệnh, không được giữ chỗ thêm 100 USD. Nếu khách hàng tạo hai lệnh khác mã và xác nhận độc lập, phải kiểm tra tổng số tiền và hạn mức cho cả hai.

### 13.3. Tính nhất quán của hai chân chuyển đổi

Một giao dịch chuyển đổi phải được theo dõi như một nghiệp vụ có hai chân gắn cùng mã lệnh: chân đồng tiền bán và chân đồng tiền mua. Trạng thái có thể khác nhau giữa hai chân trong lúc thanh toán, nhưng khách hàng không được thấy kết quả cuối cùng sai hoặc bị ghi Nợ/Ghi Có lặp.

Nếu một chân đã hoàn tất và chân kia chưa rõ, giao dịch phải ở trạng thái chờ xử lý/tra soát. Khi có kết quả, ngân hàng cập nhật cả hai chân theo cùng một giao dịch gốc hoặc thực hiện bút toán hoàn/điều chỉnh có liên kết.

### 13.4. Độ trễ và SLA

Mục tiêu thời gian cần xác định theo từng mốc:

- Kiểm tra số dư khả dụng theo đồng tiền nguồn.
- Kiểm tra quyền và hạn mức ngoại tệ.
- Khóa báo giá và xác nhận giao dịch.
- Giữ chỗ hoặc ghi Nợ đồng tiền nguồn.
- Ghi Có đồng tiền đích.
- Nhận phản hồi thanh toán từ ngân hàng đại lý/trung gian.
- Đối soát hai chân và trả kết quả cuối.

Có thể đo P95/P99, tỷ lệ giao dịch hoàn tất trong SLA, tỷ lệ timeout và tuổi của giao dịch đang chờ theo từng cặp tiền. SLA tiếp nhận lệnh không được coi là SLA hoàn tất thanh toán. Với đồng tiền có lịch thanh toán hoặc giờ cắt khác nhau, phải công bố thời gian xử lý theo từng tuyến.

### 13.5. Giao dịch chưa rõ kết quả

Khi timeout, ngân hàng giữ mã lệnh gốc, cặp tiền, số tiền hai chân, tỷ giá đã chấp nhận, phí và các khoản giữ chỗ. Tra cứu tại hệ thống nội bộ, mạng trung gian và ngân hàng đại lý theo mã tham chiếu. Không tạo lệnh mới hoặc tính lại tỷ giá chỉ vì khách hàng gửi lại cùng yêu cầu.

Nếu chưa xác định được kết quả, giữ trạng thái tra soát và phân công người xử lý. Đối soát phải chỉ ra chân nào đã ghi sổ, chân nào đã thanh toán, số dư nào đang bị giữ và số tiền nào chưa được xác nhận.

## 14. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận ngân hàng quản lý đúng số dư theo từng đồng tiền trong cùng quan hệ khách hàng. Tỷ giá, thời gian và mức phí cụ thể cần lấy theo cấu hình sản phẩm và báo giá của từng ca kiểm thử.

| Mã | Tình huống | Kết quả bắt buộc |
|---|---|---|
| AC-01 | Khách hàng có tài khoản VND và USD trong cùng quan hệ. | Hai số dư gốc được hiển thị riêng; tổng quan quy đổi ghi rõ đồng tiền báo cáo, tỷ giá và thời điểm định giá. |
| AC-02 | Cộng số dư của hai tài khoản cùng đồng tiền. | Chỉ cộng trong phạm vi được phép; giữ nguyên phân biệt số dư sổ cái, khả dụng, giữ chỗ và phong tỏa. |
| AC-03 | Quan hệ có số dư VND, USD và EUR. | Không cộng trực tiếp số tiền danh nghĩa khác đồng tiền; báo cáo quy đổi dùng đúng tỷ giá và ngày định giá. |
| AC-04 | Khách hàng chuyển nội bộ 1.000 USD giữa hai tài khoản USD. | Tài khoản nguồn giảm 1.000 USD, tài khoản đích tăng 1.000 USD; không phát sinh chuyển đổi ngoại tệ. |
| AC-05 | Khách hàng bán 100 USD lấy VND theo báo giá đã chấp nhận. | Số dư USD giảm đúng 100 USD; số dư VND tăng đúng số tiền quy đổi sau phí; lưu tỷ giá và mã báo giá. |
| AC-06 | Khách hàng mua USD bằng VND. | Số dư VND giảm theo số tiền mua và phí; số dư USD tăng đúng số tiền đích; hai chân được liên kết cùng mã giao dịch. |
| AC-07 | Báo giá hết hạn trước khi khách hàng xác nhận. | Yêu cầu báo giá mới và chấp thuận lại; không dùng tỷ giá cũ để ghi nhận nghĩa vụ mới. |
| AC-08 | Phí được thu bằng đồng tiền khác đồng tiền giao dịch. | Thu đúng tài khoản và đồng tiền theo điều khoản; lưu tỷ giá quy đổi phí; không tự trừ nhầm số dư nguồn. |
| AC-09 | Tiền bị phong tỏa 2.000 EUR trong quan hệ có cả VND và USD. | Chỉ số dư EUR bị hạn chế trong phạm vi quyết định; các đồng tiền khác xử lý theo quyền và căn cứ riêng. |
| AC-10 | Giao dịch nhận USD đang chờ xác nhận. | Không cộng khoản Ghi Có chưa đủ điều kiện vào số dư khả dụng; cập nhật khi có bằng chứng hợp lệ. |
| AC-11 | Cùng một lệnh chuyển đổi bị gửi lại sau timeout. | Một giao dịch kinh tế, một lần giữ chỗ/ghi Nợ mỗi chân và một lần tính phí; lần gửi lại trả trạng thái gốc. |
| AC-12 | Hai lệnh chuyển đổi độc lập cùng bán 100 USD. | Mỗi lệnh có mã và xác nhận riêng; tổng USD giữ chỗ/ghi Nợ không vượt số dư và hạn mức. |
| AC-13 | Chân USD đã ghi Nợ nhưng chân VND chưa có kết quả. | Giao dịch ở trạng thái chờ/tra soát; giữ mã gốc và khoản tiền liên quan; không tạo lệnh thay thế. |
| AC-14 | Tỷ giá kế toán cuối ngày thay đổi nhưng số dư USD khách hàng không đổi. | Chỉ giá trị quy đổi báo cáo/đánh giá lại thay đổi; số dư gốc USD không bị ghi Nợ/Ghi Có. |
| AC-15 | Lãi tiền gửi USD đến kỳ trả. | Tính theo số dư chịu lãi USD, lãi suất USD, ngày giá trị và quy ước của sản phẩm; ghi Có đúng đồng tiền. |
| AC-16 | Thu nợ khoản vay USD từ nguồn VND theo thỏa thuận chuyển đổi. | Ghi nhận chuyển đổi VND/USD, phân bổ gốc/lãi/phí USD và cập nhật dư nợ đúng; có tỷ giá và ngày giá trị. |
| AC-17 | Đối soát sổ phụ, sổ cái và nostro/vostro. | Khớp số tiền gốc theo từng đồng tiền trước khi kiểm tra giá trị quy đổi; mọi chân lệch có mã giao dịch và người xử lý. |
| AC-18 | Tải cao với nhiều giao dịch trên cùng số dư USD. | Không giữ chỗ/ghi Nợ vượt số dư và hạn mức; P95/P99 và tỷ lệ hoàn tất đạt SLA theo cặp tiền; không ghi trùng. |
| AC-19 | Giao dịch chưa rõ kết quả đến giờ khóa sổ. | Được đưa vào danh sách tra soát theo cặp tiền, số tiền từng chân, mã tham chiếu và tuổi giao dịch; không tự kết luận thành công/thất bại. |
| AC-20 | Báo cáo tổng quan quan hệ khách hàng. | Hiển thị số dư gốc từng đồng tiền, trạng thái khả dụng/hạn chế và giá trị quy đổi có tỷ giá, ngày định giá; không thể hiện tổng quy đổi như tiền có thể rút. |

Một ca nghiệm thu cần lưu mã quan hệ khách hàng, mã tài khoản, đồng tiền, số dư trước/sau, khoản giữ chỗ/phong tỏa, mã lệnh, cặp tiền, tỷ giá, phí, ngày giá trị, bút toán hai chân và kết quả đối soát. Khi giao dịch bị gửi lại, phải chứng minh cùng mã lệnh chỉ tạo một giao dịch kinh tế. Khi có hai lệnh độc lập, phải chứng minh hai lần xác nhận và hai hồ sơ giao dịch riêng.

## 15. Checklist rà soát số dư đa tiền tệ

- Quan hệ khách hàng có những tài khoản và đồng tiền nào?
- Mỗi tài khoản là đơn tiền hay đa ngoại tệ có số dư con?
- Số dư sổ cái, khả dụng, giữ chỗ và phong tỏa được tính riêng cho từng đồng tiền chưa?
- Có khoản Ghi Có hoặc Ghi Nợ đang chờ chưa đủ điều kiện hạch toán không?
- Số dư cùng đồng tiền được cộng trong phạm vi nào; có bù trừ trái phép giữa tài khoản không?
- Tổng giá trị quy đổi dùng đồng tiền báo cáo, nguồn tỷ giá và ngày định giá nào?
- Giao dịch chuyển đổi có đủ hai chân, tỷ giá, mã báo giá, phí và ngày giá trị không?
- Hạn mức được kiểm tra theo đồng tiền gốc hay theo giá trị quy đổi? Tỷ giá kiểm tra là gì?
- Quyền mua/bán ngoại tệ có khác quyền chuyển tiền thông thường không?
- Lãi, phí và thuế được thu/trả bằng đồng tiền nào?
- Khi timeout, mã lệnh gốc và hai chân tiền tệ có được giữ để tra soát không?
- Sổ phụ, sổ cái, vị thế ngoại tệ và sao kê nostro/vostro có khớp theo từng đồng tiền không?
- Báo cáo tổng quan có phân biệt giá trị quy đổi với số tiền thực sự khả dụng không?

Khi mỗi số dư được giữ theo đồng tiền gốc, mỗi giao dịch chuyển đổi có đủ hai chân và mọi giá trị quy đổi đều ghi rõ tỷ giá cùng thời điểm định giá, ngân hàng có thể giải thích chính xác khách hàng đang có bao nhiêu tiền ở từng đồng tiền, phần nào được phép sử dụng và vì sao tổng giá trị hiển thị thay đổi.

