# Chênh lệch tỷ giá trên bút toán và số tiền khách hàng nhận

Một giao dịch ngoại tệ có thể có nhiều con số khác nhau: số tiền khách hàng yêu cầu, số tiền quy đổi theo tỷ giá mua/bán của ngân hàng, giá trị quy đổi trên sổ kế toán, giá trị quyết toán qua tài khoản nostro và số tiền thực nhận sau phí. Các con số này không nhất thiết bằng nhau. Ngân hàng phải xác định rõ tỷ giá nào được dùng cho từng mục đích, thời điểm nào làm phát sinh hiệu lực và chênh lệch được ghi nhận ở đâu.

Bài học này thuộc module **BUSINESS_DOMAIN_BANKING**, chương **Ngoại tệ và tỷ giá**. Nội dung tập trung vào chênh lệch tỷ giá giữa số tiền khách hàng thanh toán/nhận và giá trị trên bút toán; phân biệt tỷ giá khách hàng, tỷ giá ghi sổ và tỷ giá quyết toán; tính số tiền ròng sau phí; ghi nhận chênh lệch đã thực hiện và đánh giá lại cuối kỳ; xử lý làm tròn, tỷ giá hết hiệu lực, lệnh gửi lại và đối soát. Các tài khoản kế toán trong ví dụ là tài khoản minh họa; cách phân loại thu nhập/chi phí ngoại hối, thời điểm ghi nhận và đánh giá lại phải theo chính sách kế toán, quy định và mô hình quản trị ngoại tệ của ngân hàng.

## 1. Vì sao số tiền khách hàng nhận khác giá trị trên bút toán?

Khi đổi ngoại tệ, ngân hàng đồng thời xử lý hai góc nhìn:

- **Góc nhìn khách hàng:** khách hàng đưa vào bao nhiêu tiền, đổi theo tỷ giá nào, phải trả phí nào và nhận ròng bao nhiêu.
- **Góc nhìn ngân hàng:** tài sản/nợ phải trả bằng ngoại tệ được ghi nhận theo tỷ giá ghi sổ; khi thanh toán hoặc đánh giá lại có thể phát sinh chênh lệch tỷ giá.

Ví dụ khách hàng mua 10.000 USD bằng VND. Khách hàng có thể bị ghi Nợ 250.000.000 VND theo tỷ giá bán 25.000 VND/USD. Trong khi đó, ngân hàng ghi nhận nghĩa vụ USD theo tỷ giá kế toán nội bộ 24.950 VND/USD, tương đương 249.500.000 VND. Chênh lệch 500.000 VND được phản ánh theo chính sách kinh doanh ngoại tệ của ngân hàng. Nếu đến ngày thanh toán, giá trị ghi sổ của USD đã thay đổi, có thể phát sinh thêm lãi/lỗ tỷ giá.

Vì vậy, cần phân biệt:

| Số tiền/giá trị | Câu hỏi được trả lời |
|---|---|
| Số tiền gốc theo lệnh | Khách hàng yêu cầu chuyển/đổi bao nhiêu đơn vị ngoại tệ? |
| Số tiền quy đổi theo tỷ giá khách hàng | Khách hàng phải trả hoặc được nhận bao nhiêu tiền nội tệ? |
| Số tiền phí | Ngân hàng và bên trung gian thu những khoản nào, bằng đồng tiền nào? |
| Số tiền ròng khách hàng nhận | Sau quy đổi và khấu trừ phí, người nhận thực tế được ghi Có bao nhiêu? |
| Giá trị ghi sổ | Ngân hàng ghi nhận tài sản/nợ phải trả ngoại tệ bằng đồng tiền hạch toán bao nhiêu? |
| Giá trị quyết toán | Ngân hàng thực tế thanh toán/nhận tiền qua nostro hoặc hệ thống liên ngân hàng bao nhiêu? |
| Chênh lệch tỷ giá | Giá trị quy đổi giữa các thời điểm/tỷ giá khác nhau chênh lệch bao nhiêu? |

Không lấy số tiền quy đổi cho khách hàng làm giá trị ghi sổ mặc định. Cũng không dùng số tiền ghi Có ròng cho khách hàng để thay thế số tiền gốc trên lệnh.

## 2. Phân biệt tỷ giá mua, tỷ giá bán, tỷ giá ghi sổ và tỷ giá quyết toán

Tỷ giá cần được đặt đúng góc nhìn. Cặp tỷ giá trong bài được viết theo quy ước **1 đơn vị ngoại tệ = bao nhiêu VND**. Với cặp USD/VND, ví dụ 25.000 nghĩa là 1 USD đổi được 25.000 VND.

### Tỷ giá mua và bán theo góc nhìn ngân hàng

| Tình huống | Ngân hàng đang làm gì? | Tỷ giá áp dụng cho khách hàng |
|---|---|---|
| Khách hàng bán USD lấy VND | Ngân hàng mua USD từ khách hàng | Tỷ giá mua USD của ngân hàng |
| Khách hàng mua USD bằng VND | Ngân hàng bán USD cho khách hàng | Tỷ giá bán USD của ngân hàng |
| Khách hàng bán EUR lấy USD | Ngân hàng mua EUR và bán USD, có thể qua tỷ giá chéo | Tỷ giá chéo/giá giao dịch được ngân hàng báo |
| Khách hàng chuyển USD từ tài khoản USD sang người nhận USD | Không nhất thiết có giao dịch đổi tiền | Không phát sinh tỷ giá khách hàng nếu không chuyển đổi tiền tệ |

Ví dụ:

- Ngân hàng mua USD: 24.800 VND/USD.
- Ngân hàng bán USD: 25.000 VND/USD.
- Chênh lệch mua/bán: 200 VND/USD.

Nếu khách hàng bán 5.000 USD, số tiền VND trước phí theo tỷ giá mua là:

\[
5.000 \times 24.800 = 124.000.000\text{ VND}
\]

Nếu khách hàng mua 5.000 USD, số VND phải trả trước phí theo tỷ giá bán là:

\[
5.000 \times 25.000 = 125.000.000\text{ VND}
\]

Không dùng tỷ giá bán để tính số VND khách hàng nhận khi bán USD cho ngân hàng.

### Các loại tỷ giá trong nghiệp vụ và kế toán

| Loại tỷ giá | Mục đích | Thời điểm/căn cứ |
|---|---|---|
| Tỷ giá tham chiếu/thị trường | Tham khảo diễn biến thị trường hoặc xây dựng giá | Nguồn thị trường và thời điểm cập nhật |
| Tỷ giá mua/bán khách hàng | Tính số tiền khách hàng trả/nhận | Báo giá của ngân hàng, loại khách hàng, sản phẩm, kênh và thời hạn hiệu lực |
| Tỷ giá ghi sổ/tỷ giá kế toán | Quy đổi tài sản/nợ phải trả ngoại tệ sang đồng tiền hạch toán | Chính sách kế toán và thời điểm ghi nhận |
| Tỷ giá giao dịch/settlement | Xác định giá trị thanh toán thực tế giữa ngân hàng và đối tác | Hợp đồng ngân hàng đại lý, giao dịch phòng ngừa rủi ro hoặc ngày quyết toán |
| Tỷ giá cuối kỳ | Đánh giá lại khoản mục tiền tệ ngoại tệ còn số dư | Quy định và chính sách kế toán tại ngày báo cáo |

Tỷ giá khách hàng có thể bao gồm spread của ngân hàng. Tỷ giá ghi sổ phục vụ hạch toán và quản trị vị thế ngoại tệ; không phải báo giá khách hàng. Tỷ giá settlement có thể khác tỷ giá ghi sổ ban đầu do biến động thị trường, ngày giá trị hoặc giao dịch đối ứng.

### Tỷ giá chéo

Nếu khách hàng đổi EUR sang VND nhưng ngân hàng định giá thông qua USD, tỷ giá chéo phải được xác định theo đúng chiều mua/bán và quy ước cặp tiền. Ví dụ minh họa:

- 1 EUR = 1,08 USD.
- 1 USD = 25.000 VND.
- Giá trị tham chiếu 1 EUR = 27.000 VND.

Giá khách hàng thực tế có thể khác 27.000 VND/EUR do spread ở một hoặc cả hai cặp, phí và thời điểm khóa giá. Không lấy tỷ giá tham chiếu chéo làm tỷ giá giao dịch cuối nếu chưa có báo giá được khách hàng chấp thuận.

## 3. Xác định số tiền khách hàng trả và số tiền người hưởng nhận

Trước khi tính tỷ giá, cần xác định lệnh đang cố định số tiền nào. Có ba cách phổ biến:

| Kiểu chỉ thị | Số tiền được cố định | Thành phần có thể thay đổi |
|---|---|---|
| Người chuyển cố định số tiền ngoại tệ | Ví dụ chuyển đúng 10.000 USD | Số VND bị ghi Nợ phụ thuộc tỷ giá và phí |
| Người chuyển cố định tổng số tiền ghi Nợ | Ví dụ tổng cộng không quá 250 triệu VND | Số USD mua được phụ thuộc tỷ giá và phí |
| Người chuyển cố định số tiền ròng người hưởng nhận | Ví dụ người hưởng phải nhận đủ 10.000 USD | Số tiền người gửi phải trả có thể tăng do phí ngân hàng gửi/trung gian theo chỉ dẫn |

Ngân hàng phải thể hiện rõ số tiền gốc, tỷ giá, số tiền quy đổi, phí và số tiền ròng dự kiến trước khi khách hàng xác nhận. Với chỉ thị người hưởng nhận đủ một số tiền, cần xác định tuyến có hỗ trợ chỉ dẫn phí tương ứng và có khoản phí trung gian nào không thể biết trước hay không.

### Ví dụ người chuyển mua USD

Khách hàng yêu cầu chuyển 10.000 USD ra nước ngoài từ tài khoản VND:

| Thành phần | Giá trị |
|---|---:|
| Số tiền ngoại tệ theo lệnh | 10.000 USD |
| Tỷ giá bán USD cho khách hàng | 25.000 VND/USD |
| Giá trị quy đổi tiền gốc | 250.000.000 VND |
| Phí ngân hàng gửi giả định | 200.000 VND |
| Tổng ghi Nợ nếu phí thu bằng VND | 250.200.000 VND |

Nếu số dư khả dụng trước giao dịch là 300.000.000 VND và không có khoản giữ khác, số dư khả dụng dự kiến sau giao dịch là 49.800.000 VND. Nếu phí được thu bằng USD hoặc có phí đại lý khác, tổng ghi Nợ phải được tính theo loại tiền và biểu phí thực tế.

### Ví dụ người hưởng nhận tiền sau phí

Người gửi chuyển 10.000 USD với chỉ dẫn SHA. Ngân hàng gửi thu phí của mình riêng; ngân hàng trung gian hoặc ngân hàng nhận có thể khấu trừ phí theo quy tắc tuyến. Nếu phí trung gian thực tế là 15 USD, người hưởng có thể nhận 9.985 USD. Ngân hàng gửi không được hiển thị 10.000 USD là số tiền ròng chắc chắn nhận nếu tuyến không bảo đảm điều đó.

Nếu chỉ thị là người hưởng phải nhận đủ 10.000 USD và sản phẩm hỗ trợ OUR, ngân hàng cần xác định phí dự kiến và điều kiện tuyến. OUR không phải cam kết tuyệt đối nếu hợp đồng đại lý cho phép khoản phí ngoài dự kiến; điều kiện này phải được thông báo rõ.

## 4. Chênh lệch giữa tỷ giá khách hàng và tỷ giá ghi sổ

Chênh lệch xuất hiện vì ngân hàng có thể mua/bán ngoại tệ cho khách hàng theo giá thương mại, trong khi tài sản hoặc nghĩa vụ ngoại tệ được ghi nhận theo tỷ giá kế toán nội bộ.

### Ví dụ A — khách hàng mua USD bằng VND

Khách hàng mua 10.000 USD để chuyển ra nước ngoài:

| Thành phần | Giá trị |
|---|---:|
| Số tiền USD | 10.000 USD |
| Tỷ giá bán cho khách hàng | 25.000 VND/USD |
| Số VND ghi Nợ khách hàng | 250.000.000 VND |
| Tỷ giá ghi sổ ban đầu | 24.950 VND/USD |
| Giá trị nghĩa vụ USD trên sổ theo tỷ giá ghi sổ | 249.500.000 VND |
| Chênh lệch ban đầu | 500.000 VND |

Bút toán minh họa tại thời điểm nhận tiền và tạo nghĩa vụ chuyển USD:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-FX-OUT-01 | Tiền gửi khách hàng VND | 250.000.000 |  |
| JRN-FX-OUT-01 | Phải trả chuyển tiền/ngoại tệ USD |  | 249.500.000 |
| JRN-FX-OUT-01 | Chênh lệch kinh doanh ngoại tệ |  | 500.000 |
| **Tổng** |  | **250.000.000** | **250.000.000** |

Trong ví dụ này, ngân hàng ghi nhận nghĩa vụ 10.000 USD theo tỷ giá ghi sổ 24.950 và phần chênh lệch 500.000 VND theo chính sách phân loại thu nhập ngoại hối. Không coi 500.000 VND là phí chuyển tiền nếu biểu phí không quy định đó là phí.

Nếu khách hàng còn chịu phí chuyển tiền 200.000 VND thu riêng bằng VND, phí được hạch toán tách khỏi giao dịch đổi ngoại tệ:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-FEE-OUT-01 | Tiền gửi khách hàng VND | 200.000 |  |
| JRN-FEE-OUT-01 | Thu phí dịch vụ |  | 200.000 |

Khi đó tổng ghi Nợ tài khoản khách hàng là 250.200.000 VND, gồm 250.000.000 VND tiền quy đổi và 200.000 VND phí. Phí không làm thay đổi số tiền gốc 10.000 USD.

### Biến động đến ngày settlement

Giả sử đến ngày thanh toán, giá trị ghi sổ của 10.000 USD trên tài khoản nostro là 24.980 VND/USD, tương đương 249.800.000 VND. Ngân hàng thanh toán đủ 10.000 USD:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-FX-OUT-02 | Phải trả chuyển tiền/ngoại tệ USD | 249.500.000 |  |
| JRN-FX-OUT-02 | Lỗ tỷ giá đã thực hiện | 300.000 |  |
| JRN-FX-OUT-02 | Tài khoản nostro USD |  | 249.800.000 |
| **Tổng** |  | **249.800.000** | **249.800.000** |

Kết quả kinh doanh ngoại tệ ròng của hai bước, theo ví dụ đơn giản:

\[
500.000 - 300.000 = 200.000\text{ VND}
\]

Phần chênh lệch ban đầu và phần lỗ khi thanh toán phải được theo dõi riêng để ngân hàng giải thích được từ giá bán cho khách hàng đến giá trị ngoại tệ thực tế đã sử dụng.

## 5. Chênh lệch khi ngân hàng mua ngoại tệ từ khách hàng

Khi khách hàng nhận tiền USD từ nước ngoài và yêu cầu đổi sang VND, ngân hàng đang mua USD từ khách hàng. Tỷ giá áp dụng là tỷ giá mua USD của ngân hàng.

### Ví dụ B — nhận 5.000 USD và ghi Có VND

Giả sử:

- Ngân hàng nhận 5.000 USD vào tài khoản nostro.
- Tỷ giá mua USD từ khách hàng là 24.800 VND/USD.
- Tỷ giá ghi sổ USD là 24.850 VND/USD.
- Phí nhận tiền được thu riêng 100.000 VND.

Giá trị USD theo tỷ giá ghi sổ:

\[
5.000 \times 24.850 = 124.250.000\text{ VND}
\]

Số tiền VND trước phí trả cho khách hàng:

\[
5.000 \times 24.800 = 124.000.000\text{ VND}
\]

Số tiền ghi Có ròng cho khách hàng sau phí:

\[
124.000.000 - 100.000 = 123.900.000\text{ VND}
\]

Bút toán minh họa:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-FX-IN-01 | Tài khoản nostro USD | 124.250.000 |  |
| JRN-FX-IN-01 | Tiền gửi khách hàng VND |  | 123.900.000 |
| JRN-FX-IN-01 | Thu phí dịch vụ |  | 100.000 |
| JRN-FX-IN-01 | Chênh lệch kinh doanh ngoại tệ |  | 250.000 |
| **Tổng** |  | **124.250.000** | **124.250.000** |

Khách hàng nhận 123.900.000 VND. Phần 250.000 VND là chênh lệch giữa giá trị USD theo tỷ giá ghi sổ và số VND quy đổi theo tỷ giá mua; phần 100.000 VND là phí riêng. Không gộp hai khoản thành một loại thu nhập nếu hệ thống kế toán và biểu phí phân loại riêng.

Nếu phí được thu bằng USD trước khi quy đổi, số USD đem đổi sẽ giảm trước; khi đó phải tính lại giá trị ngoại tệ, phí và chênh lệch theo đúng loại tiền thu phí.

## 6. Giao dịch ngoại tệ không làm thay đổi số tiền danh nghĩa trên tài khoản ngoại tệ

Không phải mọi giao dịch có ngoại tệ đều tạo ra chuyển đổi tỷ giá với khách hàng. Nếu khách hàng chuyển từ tài khoản USD sang một tài khoản nhận USD, số tiền danh nghĩa có thể vẫn là USD; ngân hàng chỉ ghi giảm nghĩa vụ tiền gửi USD và giảm tài sản USD tại nostro/clearing.

Ví dụ khách hàng chuyển 2.000 USD từ tài khoản USD của mình sang người hưởng có tài khoản USD:

| Thành phần | Giá trị |
|---|---:|
| Số tiền ghi Nợ tài khoản USD nguồn | 2.000 USD |
| Số tiền gốc chuyển | 2.000 USD |
| Số tiền ghi Có tài khoản USD nhận | 2.000 USD nếu không có phí khấu trừ |
| Chuyển đổi sang VND | Không phát sinh cho khách hàng nếu không có đổi tiền |

Bút toán minh họa theo cùng giá trị ghi sổ 24.900 VND/USD:

| Bút toán | Tài khoản minh họa | Nợ (VND quy đổi) | Có (VND quy đổi) |
|---|---|---:|---:|
| JRN-USD-TRF-01 | Tiền gửi khách hàng USD nguồn | 49.800.000 |  |
| JRN-USD-TRF-01 | Phải trả/clearing chuyển tiền USD |  | 49.800.000 |

Khi settlement qua nostro, ngân hàng giảm tài sản USD và tất toán khoản phải trả theo tỷ giá ghi sổ tương ứng. Nếu tỷ giá ghi sổ của tài sản và nghĩa vụ khác nhau hoặc ngày settlement khác ngày ghi nhận, có thể phát sinh chênh lệch trên sổ ngân hàng. Tuy nhiên, khách hàng không bị đổi 2.000 USD sang VND nếu chỉ thị là chuyển USD sang USD.

Nếu phí được thu bằng USD, người hưởng hoặc người chuyển có thể nhận/chi số USD ròng thấp hơn số tiền gốc tùy chỉ dẫn phí và điều khoản sản phẩm. Phí cần được thể hiện riêng, không làm thay đổi ngầm số tiền gốc của lệnh.

## 7. Chênh lệch tỷ giá đã thực hiện và chưa thực hiện

Hai khái niệm này mô tả trạng thái của khoản mục ngoại tệ trên sổ ngân hàng.

| Loại chênh lệch | Khi phát sinh | Bản chất |
|---|---|---|
| Đã thực hiện (realized) | Khi tài sản/nợ phải trả ngoại tệ được thanh toán, chuyển đổi hoặc tất toán | So sánh giá trị ghi sổ với giá trị thực tế tại thời điểm tất toán theo chính sách |
| Chưa thực hiện (unrealized) | Khi khoản mục tiền tệ ngoại tệ còn số dư tại ngày đánh giá lại | Quy đổi lại số dư theo tỷ giá đánh giá cuối kỳ; chưa có dòng tiền tất toán tương ứng |

Không gọi mọi chênh lệch giữa tỷ giá khách hàng và tỷ giá ghi sổ là lỗ/lãi đánh giá lại cuối kỳ. Spread thương mại, chênh lệch khi settlement và chênh lệch đánh giá lại là các khoản có nguyên nhân và thời điểm khác nhau.

### Ví dụ đánh giá lại tài sản USD

Ngân hàng có 10.000 USD trong tài khoản nostro, giá trị ghi sổ trước đánh giá là 248.000.000 VND (24.800 VND/USD). Tỷ giá đánh giá cuối kỳ là 25.000 VND/USD:

\[
10.000 \times 25.000 = 250.000.000\text{ VND}
\]

Chênh lệch tăng giá trị tài sản là 2.000.000 VND:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-REVAL-A | Tài sản nostro USD | 2.000.000 |  |
| JRN-REVAL-A | Lãi đánh giá lại tỷ giá |  | 2.000.000 |

### Ví dụ đánh giá lại nợ phải trả tiền gửi USD

Ngân hàng có nghĩa vụ tiền gửi khách hàng 10.000 USD, giá trị ghi sổ trước đánh giá là 248.000.000 VND. Tỷ giá cuối kỳ 25.000 VND/USD làm giá trị quy đổi nghĩa vụ tăng lên 250.000.000 VND:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-REVAL-L | Lỗ đánh giá lại tỷ giá | 2.000.000 |  |
| JRN-REVAL-L | Tiền gửi khách hàng USD |  | 2.000.000 |

Số dư danh nghĩa trên tài khoản khách hàng vẫn là 10.000 USD. Việc đánh giá lại làm thay đổi giá trị VND trong sổ kế toán ngân hàng, không tự động ghi thêm 2.000.000 VND vào tài khoản khách hàng hoặc thay đổi số USD khách hàng sở hữu.

Việc đánh giá lại thực tế phải áp dụng theo loại khoản mục, quy định kế toán và chính sách ngân hàng. Không tự bù trừ lãi tài sản với lỗ nợ phải trả nếu quy định yêu cầu theo dõi riêng hoặc theo từng vị thế.

## 8. Phí, chỉ dẫn phí và số tiền ròng

Khi tính số tiền khách hàng nhận, cần tách phí khỏi chênh lệch tỷ giá.

| Khoản | Ví dụ | Cách phản ánh |
|---|---|---|
| Spread tỷ giá | Tỷ giá bán USD 25.000 so với tỷ giá ghi sổ 24.950 | Chênh lệch kinh doanh ngoại tệ theo chính sách |
| Phí chuyển tiền | Phí ngân hàng gửi 200.000 VND | Thu phí dịch vụ theo biểu phí |
| Phí ngân hàng trung gian | 15 USD bị khấu trừ trên tuyến | Ghi nhận theo sao kê/điều khoản phân bổ phí |
| Phí ngân hàng nhận | Phí do ngân hàng nhận thu | Có thể làm giảm số tiền người hưởng nhận nếu tuyến cho phép |
| Chênh lệch tỷ giá settlement | Tỷ giá ghi sổ ban đầu khác tỷ giá khi sử dụng nostro | Lãi/lỗ tỷ giá theo chính sách |
| Chênh lệch đánh giá lại | Tỷ giá cuối kỳ khác tỷ giá ghi sổ khoản mục còn dư | Lãi/lỗ chưa thực hiện theo quy định |

### Ví dụ phân bổ phí

Lệnh chuyển 10.000 USD, người gửi chọn SHA. Ngân hàng gửi thu 200.000 VND từ tài khoản nguồn; ngân hàng trung gian khấu trừ 15 USD trên đường đi. Khi đó:

- Số tiền gốc gửi: 10.000 USD.
- Phí ngân hàng gửi: 200.000 VND, thu riêng theo thỏa thuận.
- Số tiền ngân hàng trung gian chuyển tiếp: có thể là 9.985 USD sau khấu trừ.
- Số tiền người hưởng nhận: phụ thuộc phí ngân hàng nhận và các khoản khấu trừ tiếp theo.

Không ghi số tiền 9.985 USD thành số tiền gốc trên lệnh ban đầu nếu lệnh gốc là 10.000 USD và 15 USD là phí khấu trừ trên tuyến. Phải giữ riêng số tiền gốc, phí và số tiền ròng.

## 9. Làm tròn, độ chính xác và chênh lệch nhỏ

Tỷ giá có thể có nhiều chữ số thập phân trong khi đơn vị tiền tệ có quy tắc số lẻ khác nhau. Nếu ngân hàng làm tròn không thống nhất giữa báo giá, bút toán và sao kê, khách hàng có thể thấy lệch vài đơn vị tiền.

### Các điểm cần thống nhất

- Số chữ số thập phân của tỷ giá báo khách hàng.
- Số chữ số của tỷ giá ghi sổ.
- Số chữ số được dùng trong tính toán trung gian.
- Đơn vị tiền tệ và số lẻ nhỏ nhất được phép ghi sổ.
- Quy tắc làm tròn lên/xuống/làm tròn gần nhất.
- Thời điểm làm tròn: theo từng dòng, tổng lệnh hay sau khi cộng phí.
- Cách ghi nhận chênh lệch làm tròn nếu tổng các dòng không khớp tổng lệnh.

Ví dụ số tiền quy đổi theo phép nhân có kết quả 123.456,78 VND nhưng tài khoản VND chỉ ghi nhận đơn vị đồng nguyên. Nếu làm tròn thành 123.457 VND, chênh 0,22 VND phải được xử lý theo quy tắc làm tròn của ngân hàng; không tự tạo một khoản phí khách hàng.

Không làm tròn từng dòng rồi cộng nếu hợp đồng quy định tính trên tổng lệnh. Không hiển thị một số tiền trên xác nhận giao dịch và ghi sổ số tiền khác mà không có diễn giải.

## 10. Ngày giao dịch, ngày giá trị và hiệu lực báo giá

Chênh lệch tỷ giá có thể phát sinh do báo giá và ngày thực hiện không trùng nhau.

| Mốc | Ý nghĩa |
|---|---|
| Thời điểm báo giá | Ngân hàng đưa ra tỷ giá và điều kiện áp dụng |
| Thời điểm khách hàng chấp thuận | Khách hàng xác nhận giá và số tiền |
| Thời điểm ghi nhận giao dịch | Ngân hàng chấp nhận lệnh và ghi nhận nghĩa vụ theo quy trình |
| Ngày giá trị (value date) | Ngày có hiệu lực thanh toán/ghi nhận theo sản phẩm |
| Ngày settlement | Ngày tiền thực tế được quyết toán với ngân hàng đối tác |
| Ngày đánh giá cuối kỳ | Ngày dùng tỷ giá đánh giá khoản mục ngoại tệ còn số dư |

### Báo giá hết hiệu lực

Nếu khách hàng nhập lệnh lúc 10:00 nhưng chỉ chấp thuận lúc 10:07 trong khi báo giá chỉ có hiệu lực đến 10:05:

- Không dùng tỷ giá cũ nếu điều khoản không bảo lưu giá.
- Báo giá lại và hiển thị số tiền quy đổi/phí mới.
- Yêu cầu khách hàng chấp thuận lại nếu số tiền ghi Nợ thay đổi.
- Lưu tỷ giá, thời điểm, thời hạn và phiên bản báo giá được chấp thuận.

### Giao dịch đã khóa tỷ giá

Nếu khách hàng đã chấp thuận và ngân hàng đã khóa tỷ giá theo điều kiện sản phẩm, biến động thị trường sau thời điểm khóa không được tự động chuyển sang khách hàng. Ngân hàng quản lý phần biến động trong vị thế ngoại tệ hoặc giao dịch phòng ngừa rủi ro. Nếu lệnh bị sửa số tiền, loại tiền hoặc ngày giá trị, cần xác định việc khóa giá còn hiệu lực hay phải báo giá lại.

## 11. Phê duyệt và kiểm soát ngoại lệ tỷ giá

Tỷ giá giao dịch có thể được cấu hình theo kênh, phân khúc khách hàng, giá trị giao dịch hoặc thỏa thuận. Mọi ngoại lệ phải có thẩm quyền và dấu vết.

| Tình huống | Kiểm soát cần có |
|---|---|
| Giao dịch trong biểu tỷ giá chuẩn | Áp dụng đúng bảng tỷ giá và thời điểm hiệu lực |
| Khách hàng được hưởng tỷ giá ưu đãi | Có điều kiện sản phẩm/thoả thuận và thời hạn |
| Nhân viên xin điều chỉnh spread | Có hạn mức quyền, lý do, người duyệt và mức giá tối thiểu/tối đa |
| Giao dịch vượt ngưỡng giá trị | Áp dụng cấp phê duyệt theo hạn mức và rủi ro |
| Báo giá hết hiệu lực | Báo lại và xác nhận lại theo điều khoản |
| Giao dịch thay đổi ngày giá trị | Đánh giá lại giá và chi phí funding nếu có |
| Tỷ giá nhập tay sai | Chặn hoặc yêu cầu duyệt độc lập; lưu giá trị trước/sau |
| Giao dịch sau cut-off | Xác định ngày giá trị và giá áp dụng, không tự dùng tỷ giá ngày trước |

Người nhập tỷ giá ưu đãi không nên tự duyệt ngoại lệ của chính mình nếu chính sách yêu cầu maker-checker. Chênh lệch tỷ giá không được dùng làm khoản điều chỉnh tùy ý để bù sai số tiền hoặc phí.

## 12. Gửi lại cùng lệnh ngoại tệ và hai lệnh hợp lệ độc lập

Hai lệnh ngoại tệ có cùng tài khoản nguồn, loại tiền và số tiền có thể là một lệnh bị gửi lại hoặc hai giao dịch hợp lệ. Phân biệt sai sẽ dẫn đến ghi Nợ hai lần hoặc chặn nhầm một nhu cầu đổi tiền độc lập.

### Một lệnh bị gửi lại

Khách hàng tạo lệnh FX-2026-009 mua 10.000 USD bằng VND. Ngân hàng đã ghi Nợ tài khoản nguồn và tạo nghĩa vụ USD nhưng kênh không nhận được phản hồi. Khách hàng gửi lại cùng mã lệnh/khóa chống gửi trùng:

| Dấu vết | Lần đầu | Lần gửi lại |
|---|---|---|
| Mã lệnh | FX-2026-009 | FX-2026-009 |
| Khóa chống gửi trùng | IDEM-FX-009 | IDEM-FX-009 |
| Mã request | REQ-01 | REQ-02 |
| Số tiền mua | 10.000 USD | 10.000 USD |
| Tỷ giá đã chấp thuận | 25.000 VND/USD | Tham chiếu lại báo giá gốc |
| Journal ghi Nợ VND | JRN-FX-009 | Không tạo bộ mới |
| Nghĩa vụ USD | PAY-FX-009 | Trả trạng thái PAY-FX-009 |
| Tác động tài chính bổ sung | 250.000.000 VND một lần | 0 VND |

Lần gửi lại phải tra cứu trạng thái gốc và trả về kết quả đã có. Không báo giá lại, ghi Nợ, mua ngoại tệ hoặc gửi nghĩa vụ USD lần hai nếu đây chỉ là retry của cùng chỉ thị.

### Hai lệnh độc lập

Khách hàng chủ động mua 10.000 USD để thanh toán hóa đơn A và tiếp tục mua 10.000 USD để thanh toán hóa đơn B. Hai lệnh có mã riêng, chứng từ/nghĩa vụ riêng và phê duyệt riêng:

| Thuộc tính | Lệnh A | Lệnh B |
|---|---|---|
| Mã lệnh | FX-2026-009 | FX-2026-010 |
| Khóa chống trùng | IDEM-FX-009 | IDEM-FX-010 |
| Nghĩa vụ | Invoice A | Invoice B |
| Số tiền | 10.000 USD | 10.000 USD |
| Tỷ giá | Báo giá được chấp thuận riêng | Báo giá được chấp thuận riêng |
| Journal ghi Nợ | JRN-FX-009 | JRN-FX-010 |
| Tác động VND | Ghi Nợ theo lệnh A | Ghi Nợ thêm theo lệnh B |

Nếu cả hai lệnh hợp lệ, tài khoản nguồn bị ghi Nợ hai lần. Ngân hàng phải kiểm tra số dư khả dụng, hạn mức giao dịch ngoại tệ, mục đích và quyền phê duyệt cho từng lệnh; không gộp chỉ vì cùng số tiền.

### Dữ liệu nhận diện

- Mã lệnh nghiệp vụ và khóa chống gửi trùng.
- Mã request và mã giao dịch lõi.
- Tài khoản nguồn, loại tiền, số tiền và tỷ giá đã chấp thuận.
- Tham chiếu hóa đơn/hợp đồng/mục đích.
- Người lập, người duyệt và thời điểm.
- Mã journal ghi Nợ, nghĩa vụ ngoại tệ và tham chiếu settlement.
- Trạng thái giao dịch gốc và lịch sử retry.

Hai request ID khác nhau chưa đủ chứng minh hai lệnh độc lập. Hai mã lệnh khác nhau cũng cần được đối chiếu với mục đích và hồ sơ để tránh thanh toán trùng một nghĩa vụ.

## 13. Trạng thái xử lý và hạch toán chênh lệch

Trạng thái báo giá, lệnh ngoại tệ, ghi Nợ khách hàng, nghĩa vụ ngoại tệ và settlement cần được theo dõi riêng.

| Trạng thái | Ý nghĩa | Kiểm tra |
|---|---|---|
| Chưa báo giá | Chưa có tỷ giá khách hàng | Chưa được khóa giá hoặc ghi Nợ theo giá |
| Đã báo giá | Có tỷ giá và thời hạn | Kiểm tra loại tỷ giá, chiều mua/bán và hiệu lực |
| Chờ khách hàng chấp thuận | Giá đã hiển thị nhưng chưa xác nhận | Chưa được coi là giao dịch đã khóa giá |
| Đã chấp thuận/khóa giá | Khách hàng đồng ý theo điều kiện | Lưu tỷ giá và thời điểm |
| Chờ phê duyệt | Cần cấp duyệt theo ngưỡng/ngoại lệ | Không thực hiện vượt quyền |
| Đã ghi Nợ nguồn | Tài khoản khách hàng đã giảm | Đối chiếu số tiền quy đổi và phí |
| Đã tạo nghĩa vụ ngoại tệ | Có khoản phải trả/phải thu ngoại tệ | Theo dõi số tiền và giá trị ghi sổ |
| Đang settlement | Đang chuyển/nhận ngoại tệ qua nostro | Tra cứu ngày giá trị và tỷ giá settlement |
| Đã settlement | Tiền đã được quyết toán | Ghi nhận chênh lệch đã thực hiện nếu có |
| Đã ghi Có người nhận | Tài khoản thụ hưởng đã tăng | Đối chiếu số tiền ròng và phí |
| Chưa rõ kết quả | Chưa xác định lệnh đã đi/đã nhận tiền chưa | Tra cứu mã gốc; không gửi lệnh mới |
| Đang hoàn trả | Giao dịch bị trả về | Xác định ngoại tệ thực nhận, phí và tỷ giá hoàn |
| Đã đánh giá lại | Khoản mục ngoại tệ còn số dư được quy đổi cuối kỳ | Theo dõi chênh lệch chưa thực hiện |

### Theo dõi chênh lệch theo nguyên nhân

Mỗi khoản chênh lệch nên có thông tin:

- Mã giao dịch/lệnh ngoại tệ.
- Loại tiền và số tiền gốc.
- Tỷ giá khách hàng và thời điểm chấp thuận.
- Tỷ giá ghi sổ ban đầu.
- Tỷ giá settlement hoặc tỷ giá đánh giá cuối kỳ.
- Giá trị VND theo từng tỷ giá.
- Phí được thu riêng.
- Chênh lệch đã thực hiện/chưa thực hiện.
- Tài khoản kế toán ghi nhận và người duyệt ngoại lệ nếu có.

Không gộp chênh lệch do spread, phí, làm tròn và biến động tỷ giá vào một dòng không giải thích được.

## 14. Giao dịch hoàn trả và chênh lệch tỷ giá

Khi một khoản chuyển ngoại tệ bị trả về, số ngoại tệ quay lại có thể khác số đã gửi vì phí trung gian hoặc ngân hàng nhận khấu trừ. Nếu đã chuyển đổi VND sang ngoại tệ ở giao dịch ban đầu, tỷ giá khi hoàn có thể khác tỷ giá ban đầu.

### Ví dụ hoàn trả

Khách hàng mua 5.000 USD bằng VND ở tỷ giá bán 25.000 VND/USD, bị ghi Nợ 125.000.000 VND. Giao dịch bị trả về; ngân hàng chỉ thực nhận 4.980 USD do phí đại lý 20 USD. Giả sử tỷ giá mua lại USD từ khách hàng tại ngày hoàn là 24.900 VND/USD:

\[
4.980 \times 24.900 = 124.002.000\text{ VND}
\]

Giá trị VND ban đầu đã ghi Nợ là 125.000.000 VND. Chênh lệch so với số tiền quy đổi lại là:

\[
125.000.000 - 124.002.000 = 998.000\text{ VND}
\]

Khoản 998.000 VND không được tự động coi toàn bộ là lỗ tỷ giá. Cần tách:

- Giá trị 20 USD phí đại lý bị khấu trừ: 20 × 25.000 = 500.000 VND nếu quy đổi theo tỷ giá ban đầu để phân tích.
- Chênh lệch tỷ giá trên 4.980 USD còn lại: 4.980 × (25.000 - 24.900) = 498.000 VND.
- Phí chuyển tiền/tra soát được thu riêng.
- Phần lỗi thuộc ngân hàng hay khách hàng theo điều khoản.

Ngân hàng phải xác định tỷ giá và phí hoàn theo hợp đồng. Nếu lỗi thuộc ngân hàng, chính sách có thể yêu cầu ngân hàng chịu một phần hoặc toàn bộ chi phí; nếu khách hàng chịu theo điều khoản, phải thông báo và có căn cứ. Không tự ghi Có lại toàn bộ 125.000.000 VND khi số ngoại tệ thực nhận và điều kiện hoàn không hỗ trợ số tiền đó.

## 15. Đối soát tỷ giá, số dư và bút toán

Đối soát cần giải thích được từ báo giá đến số tiền khách hàng nhận và từ nghĩa vụ ngoại tệ đến settlement.

### Dữ liệu cần đối chiếu

1. Lệnh giao dịch, mã lệnh và tài khoản nguồn.
2. Báo giá khách hàng, chiều mua/bán, thời hạn và xác nhận.
3. Số tiền ngoại tệ gốc và số tiền nội tệ quy đổi.
4. Tỷ giá ghi sổ ban đầu và giá trị VND trên journal.
5. Phí ngân hàng gửi, phí đại lý, phí ngân hàng nhận và loại tiền thu phí.
6. Tài khoản phải thu/phải trả ngoại tệ và tài khoản nostro.
7. Tỷ giá settlement, ngày giá trị và số tiền thực tế quyết toán.
8. Bút toán lãi/lỗ tỷ giá đã thực hiện.
9. Số dư ngoại tệ còn mở và tỷ giá đánh giá cuối kỳ.
10. Bút toán lãi/lỗ đánh giá lại chưa thực hiện.
11. Số tiền ròng đã ghi Có cho khách hàng/người hưởng.
12. Bảng làm tròn, điều chỉnh và ngoại lệ.

### Câu hỏi đối soát

- Tỷ giá khách hàng là mua hay bán theo góc nhìn ngân hàng?
- Tỷ giá có đúng phiên bản và còn hiệu lực tại thời điểm chấp thuận không?
- Số tiền VND ghi Nợ/ghi Có có khớp số tiền gốc nhân tỷ giá không?
- Phí có được tách riêng và thu đúng loại tiền không?
- Số tiền người hưởng nhận có phải số tiền gốc hay số ròng sau phí?
- Tỷ giá ghi sổ ban đầu có đúng chính sách kế toán không?
- Giá trị ngoại tệ tại settlement có khớp nostro và journal không?
- Chênh lệch đã thực hiện có được tách khỏi spread/fee không?
- Khoản mục ngoại tệ còn số dư đã được đánh giá lại theo đúng tỷ giá cuối kỳ chưa?
- Bản tin gửi lại có tạo thêm một journal hoặc thu thêm phí không?
- Hai lệnh độc lập có được ghi Nợ riêng và kiểm tra số dư riêng không?
- Số tiền hoàn trả có khớp ngoại tệ thực nhận, phí và tỷ giá hoàn không?

### Bảng cầu nối số tiền

Mỗi lệnh nên có bảng cầu nối như sau:

| Bước | Số tiền/giá trị | Tham chiếu |
|---|---:|---|
| Số tiền ngoại tệ theo chỉ thị | 10.000 USD | Lệnh gốc |
| Giá khách hàng | 25.000 VND/USD | Báo giá đã chấp thuận |
| Giá trị quy đổi khách hàng | 250.000.000 VND | Xác nhận giao dịch |
| Phí thu riêng | 200.000 VND | Biểu phí |
| Tổng ghi Nợ nguồn | 250.200.000 VND | Journal tài khoản khách hàng |
| Giá trị ghi sổ nghĩa vụ USD | 249.500.000 VND | Tỷ giá kế toán 24.950 |
| Chênh lệch ban đầu | 500.000 VND | Tài khoản kinh doanh ngoại tệ |
| Giá trị nostro khi settlement | 249.800.000 VND | Tỷ giá ghi sổ 24.980 |
| Lỗ tỷ giá khi settlement | 300.000 VND | Journal settlement |
| Kết quả kinh doanh ngoại tệ ròng minh họa | 200.000 VND | Spread trừ biến động settlement |

Bảng cầu nối không thay thế sổ kế toán. Nó giúp người vận hành giải thích các con số và tìm chênh lệch trước khi đóng giao dịch.

## 16. Tải cao, độ trễ và tính đúng của số dư

Khi nhiều lệnh đổi ngoại tệ được gửi cùng lúc, tỷ giá có thể thay đổi nhanh và nhiều lệnh cùng cạnh tranh số dư VND hoặc hạn mức ngoại tệ. Hệ thống cần kiểm soát thời điểm khóa giá, số dư khả dụng, phí và trạng thái settlement.

### Độ trễ cần đo

- Thời gian lấy tỷ giá và dựng báo giá khách hàng.
- Thời gian khách hàng chấp thuận và khóa giá.
- Thời gian kiểm tra số dư/hạn mức và phê duyệt.
- Thời gian ghi Nợ/ghi Có tài khoản khách hàng.
- Thời gian tạo nghĩa vụ ngoại tệ và journal.
- Thời gian gửi/nhận settlement và đối chiếu nostro.
- Thời gian tính chênh lệch và cập nhật trạng thái.
- Thời gian tra soát giao dịch chưa rõ kết quả.

SLA cần phân biệt báo giá nội bộ, phản hồi khách hàng và thời gian phụ thuộc ngân hàng đối tác. Ví dụ minh họa, lấy tỷ giá và tính số tiền trong kênh số có thể đặt mục tiêu P95 không quá 1 giây, P99 không quá 3 giây ở tải mục tiêu; thời gian settlement phụ thuộc tuyến và lịch ngân hàng đại lý, cần SLA riêng. Đây là ngưỡng ví dụ, không phải chuẩn chung.

### Tính đúng số dư và tỷ giá

- Một lệnh chỉ ghi Nợ tài khoản nguồn một lần.
- Tỷ giá đã khóa phải gắn với đúng lệnh, thời điểm và số tiền.
- Báo giá hết hiệu lực không được dùng lại nếu chưa có xác nhận theo quy tắc.
- Hai lệnh độc lập phải kiểm tra số dư và hạn mức riêng; nếu cùng trừ một tài khoản, lệnh thứ hai phải tính số dư sau lệnh thứ nhất.
- Phí không được thu hai lần do retry.
- Chênh lệch giữa tỷ giá khách hàng và tỷ giá ghi sổ phải có tài khoản và nguyên nhân.
- Chênh lệch settlement phải gắn với nghĩa vụ ngoại tệ gốc.
- Không ghi Có khách hàng theo tỷ giá/giá trị giả định khi tiền ngoại tệ chưa thực nhận nếu sản phẩm không cho phép.
- Khoản mục ngoại tệ còn mở phải được đánh giá lại đúng kỳ và không làm thay đổi số dư danh nghĩa ngoại tệ của khách hàng.

### Giao dịch chưa rõ kết quả

Nếu kênh timeout sau khi khách hàng chấp thuận tỷ giá hoặc tài khoản đã bị ghi Nợ:

1. Giữ mã lệnh và khóa chống gửi trùng.
2. Tra cứu báo giá đã chấp thuận và thời hạn hiệu lực.
3. Kiểm tra journal ghi Nợ/ghi Có, nghĩa vụ ngoại tệ và trạng thái settlement.
4. Đối chiếu nostro hoặc tài khoản clearing theo mã tham chiếu.
5. Nếu lệnh đã hoàn tất, trả trạng thái gốc; không tạo giao dịch đổi tiền mới.
6. Nếu lệnh chưa thực hiện và chưa phát sinh bút toán, xử lý tiếp theo điều khoản báo giá.
7. Nếu đã ghi Nợ nhưng settlement chưa rõ, giữ ngoại lệ và tra soát; không ghi Nợ lần hai.
8. Nếu bị hoàn trả, tính số ngoại tệ thực nhận, phí và tỷ giá hoàn trước khi ghi Có lại khách hàng.

## 17. Tiêu chí nghiệm thu nghiệp vụ

| ID | Điều kiện | Kết quả cần đạt |
|---|---|---|
| FX-01 | Báo giá mua/bán ngoại tệ | Hiển thị đúng chiều mua/bán theo góc nhìn ngân hàng và quy ước cặp tiền |
| FX-02 | Khách hàng mua ngoại tệ | Số tiền nội tệ ghi Nợ được tính theo tỷ giá bán và phí đã công bố |
| FX-03 | Khách hàng bán ngoại tệ | Số tiền nội tệ ghi Có được tính theo tỷ giá mua và phí đã công bố |
| FX-04 | Lệnh cố định số tiền ngoại tệ | Giữ nguyên số tiền ngoại tệ; tính lại số nội tệ khi báo giá thay đổi và yêu cầu xác nhận |
| FX-05 | Lệnh cố định tổng ghi Nợ | Tính số ngoại tệ mua được sau khi trừ phí theo quy tắc |
| FX-06 | Lệnh cố định số tiền ròng người hưởng | Tính phí theo tuyến và nêu rõ điều kiện bảo đảm số tiền ròng |
| FX-07 | Tỷ giá khách hàng khác tỷ giá ghi sổ | Hạch toán chênh lệch riêng theo chính sách; không nhầm với phí |
| FX-08 | Settlement khác tỷ giá ghi sổ ban đầu | Ghi nhận lãi/lỗ đã thực hiện và liên kết nghĩa vụ gốc |
| FX-09 | Khoản mục ngoại tệ còn số dư cuối kỳ | Đánh giá lại theo tỷ giá và chính sách áp dụng; theo dõi lãi/lỗ chưa thực hiện |
| FX-10 | Khách hàng giữ tài khoản USD | Đánh giá lại trong sổ ngân hàng không tự đổi số dư danh nghĩa USD của khách hàng |
| FX-11 | Chuyển USD sang USD | Không tự tạo giao dịch đổi sang VND nếu không có chuyển đổi tiền tệ |
| FX-12 | Thu phí bằng VND hoặc ngoại tệ | Tách phí, loại tiền, tỷ giá quy đổi và số tiền ròng |
| FX-13 | Phí trung gian khấu trừ | Giữ số tiền gốc trên lệnh và ghi nhận riêng phí/số tiền người hưởng thực nhận |
| FX-14 | Tỷ giá hết hiệu lực | Báo giá lại và lấy xác nhận trước khi ghi Nợ theo quy tắc |
| FX-15 | Tỷ giá ưu đãi/ngoại lệ | Có căn cứ, người duyệt, hạn mức và lịch sử trước/sau |
| FX-16 | Làm tròn số tiền | Áp dụng nhất quán; chênh lệch làm tròn có cách xử lý được quy định |
| FX-17 | Một lệnh FX bị gửi lại | Trả trạng thái lệnh gốc; không ghi Nợ, thu phí hoặc tạo nghĩa vụ ngoại tệ lần hai |
| FX-18 | Hai lệnh FX độc lập | Có mã lệnh/chứng từ/phê duyệt riêng; kiểm tra số dư và ghi Nợ riêng |
| FX-19 | Giao dịch hoàn trả | Xác định ngoại tệ thực nhận, phí và tỷ giá hoàn trước khi ghi Có lại khách hàng |
| FX-20 | Đối soát cuối ngày | Báo giá, số tiền khách hàng, journal, nostro, phí, settlement và chênh lệch khớp hoặc có ngoại lệ |
| FX-21 | Tải cao | P95/P99 đáp ứng SLA; tỷ giá đã khóa và số dư không bị ghi nhận trùng |
| FX-22 | Giao dịch chưa rõ kết quả | Tra cứu mã gốc và trạng thái settlement; không tạo lệnh mới khi lệnh cũ chưa rõ |

### Các tình huống kiểm tra trọng tâm

**Tình huống 1 — khách hàng mua USD**

- Khách hàng mua 10.000 USD, tỷ giá bán 25.000 VND/USD, tỷ giá ghi sổ 24.950 VND/USD.
- Kết quả đạt: ghi Nợ khách hàng 250.000.000 VND; ghi nghĩa vụ USD tương đương 249.500.000 VND; chênh lệch ban đầu 500.000 VND được phân loại theo chính sách.

**Tình huống 2 — settlement thay đổi tỷ giá ghi sổ**

- 10.000 USD có giá trị ghi sổ nghĩa vụ 249.500.000 VND; khi settlement, giá trị nostro là 249.800.000 VND.
- Kết quả đạt: tất toán nghĩa vụ 249.500.000 VND và ghi nhận lỗ tỷ giá 300.000 VND; không sửa số tiền USD gốc.

**Tình huống 3 — nhận USD đổi VND**

- Nhận 5.000 USD; tỷ giá mua 24.800; tỷ giá ghi sổ 24.850; phí 100.000 VND.
- Kết quả đạt: ghi Có khách hàng 123.900.000 VND; tách 100.000 VND phí và 250.000 VND chênh lệch kinh doanh ngoại tệ; journal cân 124.250.000 VND.

**Tình huống 4 — hoàn trả ngoại tệ**

- Gửi 5.000 USD đã ghi Nợ 125.000.000 VND; chỉ nhận lại 4.980 USD; tỷ giá mua lại 24.900 VND/USD.
- Kết quả đạt: tính giá trị quy đổi lại 124.002.000 VND; phân tích riêng 20 USD phí đại lý và chênh lệch tỷ giá; ghi Có khách hàng theo điều khoản.

**Tình huống 5 — retry cùng lệnh đổi tiền**

- FX-2026-009 đã ghi Nợ và tạo nghĩa vụ 10.000 USD; kênh timeout; khách hàng gửi lại cùng mã/khóa.
- Kết quả đạt: trả trạng thái lệnh gốc; không báo giá/ghi Nợ/thu phí/tạo nghĩa vụ lần hai.

**Tình huống 6 — hai lệnh mua ngoại tệ độc lập**

- Khách hàng mua 10.000 USD cho hóa đơn A và thêm 10.000 USD cho hóa đơn B, mỗi lệnh có mã và phê duyệt riêng.
- Kết quả đạt: xử lý hai lệnh riêng; kiểm tra số dư sau lệnh A trước khi thực hiện lệnh B; ghi Nợ hai lần nếu cả hai hợp lệ.

## 18. Checklist rà soát chênh lệch tỷ giá

Khi kiểm tra một giao dịch ngoại tệ, cần xác nhận:

1. Khách hàng đang mua hay bán ngoại tệ theo góc nhìn ngân hàng?
2. Số tiền gốc và quy ước cặp tỷ giá đã rõ chưa?
3. Tỷ giá khách hàng, tỷ giá ghi sổ và tỷ giá settlement được phân biệt chưa?
4. Báo giá còn hiệu lực và khách hàng đã chấp thuận chưa?
5. Lệnh cố định số tiền ngoại tệ, tổng ghi Nợ hay số tiền ròng người hưởng?
6. Số tiền quy đổi có đúng phép tính và quy tắc làm tròn không?
7. Phí được thu bằng loại tiền nào và có tách khỏi spread không?
8. Số tiền ròng khách hàng/người hưởng nhận có được giải thích không?
9. Giá trị ngoại tệ trên journal có khớp tỷ giá ghi sổ không?
10. Chênh lệch ban đầu, settlement và đánh giá lại có được phân loại riêng không?
11. Tài khoản nostro/clearing có khớp số tiền thực tế quyết toán không?
12. Giao dịch hoàn trả có xác định ngoại tệ thực nhận, phí và tỷ giá hoàn không?
13. Một request gửi lại có phải cùng lệnh gốc hay là hai lệnh độc lập?
14. Số dư khả dụng và hạn mức đã tính các lệnh cùng lúc chưa?
15. Ngoại lệ chưa rõ có mã tham chiếu, người phụ trách và thời hạn đối soát không?

Một giao dịch ngoại tệ được hạch toán và giải thích đúng khi ngân hàng nối được **số tiền khách hàng yêu cầu, tỷ giá đã chấp thuận, số tiền quy đổi và phí, giá trị ghi sổ, giá trị settlement, chênh lệch đã thực hiện/chưa thực hiện và số tiền ròng khách hàng nhận**. Mỗi chênh lệch phải có nguyên nhân và bút toán phù hợp; retry cùng lệnh chỉ tạo một hiệu ứng tài chính, trong khi hai lệnh hợp lệ độc lập phải được ghi nhận riêng.
