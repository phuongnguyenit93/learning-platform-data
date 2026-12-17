# Phân biệt giá trị đơn hàng, tiền đã thu và doanh thu được ghi nhận

> Giá trị khách chấp nhận mua, số tiền hệ thống đã thu và phần doanh thu đủ điều kiện ghi nhận là ba góc nhìn khác nhau của cùng giao dịch. Phải theo dõi riêng từng dòng hàng và từng sự kiện để không biến một lần đặt hàng, một lần giữ tiền hay một lần hoàn tiền thành doanh thu sai.

## Mục tiêu học tập

- Phân biệt số tiền phải trả của đơn, tiền thu thành công, tiền thực nhận qua ngân hàng và doanh thu được ghi nhận.
- Tính giá trị thuần của từng dòng sau phân bổ ưu đãi để xử lý giao thiếu, hủy một phần và trả một phần đơn.
- Xác định sự kiện nào làm thay đổi nghĩa vụ với khách, dòng tiền hoặc doanh thu mà không gộp các trạng thái này.
- Viết điều kiện nghiệm thu cho thanh toán gửi lại, hoàn tiền chờ xử lý và ghi nhận doanh thu theo phần đã thực hiện.

## 1. Ba câu hỏi không thể trả lời bằng một trường tổng tiền

Trong thương mại điện tử, một khách có thể đặt hàng hôm nay, trả trước hôm nay, nhận một phần hàng ngày mai và được hoàn phần còn thiếu sau đó. Nếu tất cả màn hình cùng hiển thị một trường `total` với nhãn “doanh thu”, bộ phận vận hành không biết còn phải giao gì, chăm sóc khách không biết còn phải hoàn bao nhiêu, còn kế toán không truy được căn cứ ghi nhận.

| Góc nhìn | Câu hỏi cần trả lời | Bằng chứng chủ yếu | Không chứng minh được điều gì |
| --- | --- | --- | --- |
| Giá trị đơn hàng | Khách đã chấp nhận mua gì, với số tiền nào? | Phiên bản giá của đơn, dòng hàng, ưu đãi, phí và điều chỉnh được chấp thuận | Chưa chứng minh tiền đã thu hoặc hàng đã giao |
| Tiền đã thu | Có những giao dịch thu tiền thành công nào? | Giao dịch thanh toán, xác nhận thu hộ hoặc đối soát theo định nghĩa đã chọn | Chưa chứng minh doanh thu đã đủ điều kiện ghi nhận |
| Doanh thu được ghi nhận | Đơn vị báo cáo đã thực hiện nghĩa vụ nào, được hưởng phần giá trị nào? | Chính sách được duyệt, bằng chứng thực hiện và bút toán ghi nhận/điều chỉnh | Không cho biết tiền đã về ngân hàng hay lợi nhuận |

**Đơn vị báo cáo phải được xác định trước:** doanh thu của nhà bán khác doanh thu của sàn, dù cả hai cùng nhìn thấy đơn của khách. Bài này tập trung thiết kế dữ liệu và quy tắc nghiệp vụ cho bán hàng trực tuyến, không thay thế quyết định về chuẩn kế toán, thuế hoặc hợp đồng của doanh nghiệp.

Theo nguyên tắc của IFRS 15, căn cứ ghi nhận doanh thu gắn với việc chuyển hàng hóa hoặc dịch vụ đã cam kết cho khách và phần giá trị doanh nghiệp dự kiến được hưởng. Không thể suy ra thời điểm ghi nhận chỉ từ việc có đơn hoặc có thanh toán. Khi triển khai, BA cần để kế toán phê duyệt cách ánh xạ các bằng chứng nghiệp vụ sang quy tắc ghi nhận cụ thể. [IFRS Foundation: IFRS 15](https://www.ifrs.org/issued-standards/list-of-standards/ifrs-15-revenue-from-contracts-with-customers/).

## 2. Giá trị đơn hàng phải có phạm vi và phiên bản

### 2.1. Từ giỏ hàng đến số tiền khách phải trả

Giỏ hàng là một dự tính có thể đổi theo giá, tồn kho và điều kiện ưu đãi. Khi khách xác nhận đặt hàng, cần lưu ảnh chụp giá và quy tắc đã áp dụng cho đơn, thay vì tính lại lịch sử bằng giá sản phẩm hiện tại.

Với mô hình đơn giản, các khoản giảm giá đều do nhà bán tài trợ:

```text
Giá niêm yết của dòng = Số lượng × Đơn giá
Giá trị dòng sau giảm = Giá niêm yết của dòng
                     − Giảm giá riêng của dòng
                     − Phần giảm giá toàn đơn phân bổ cho dòng

Số tiền khách phải trả = Tổng giá trị dòng sau giảm
                       + Phí khách phải chịu
                       + Thuế áp dụng
                       − Các khoản giảm khác chưa tính ở trên
```

Không trừ một ưu đãi hai lần. Không mặc định mọi mã do sàn phát hành đều là khoản giảm doanh thu của nhà bán; phải lưu bên tài trợ, cách bù trừ và kết luận của kế toán. Thẻ quà tặng hay số dư ví dùng để thanh toán cũng không tự động là mã giảm giá.

Quy tắc cần chốt ngay ở mức giỏ hàng và dòng hàng:

- Điều kiện áp dụng mã dựa vào tổng nào: trước giảm, sau giảm, chỉ hàng đủ điều kiện hay gồm phí giao hàng?
- Ưu đãi có cộng dồn được không? Phân bổ về những dòng nào?
- Phí và thuế thuộc hàng, vận chuyển hay khoản thu hộ nào?
- Khi hủy hoặc trả một phần, giữ phân bổ gốc hay xét lại điều kiện hưởng ưu đãi?
- Nếu phát sinh số lẻ, làm tròn ở đâu và dòng nào nhận phần dư?

Mọi số tiền phải kèm tiền tệ. Với ví dụ VND dưới đây, dùng số nguyên đồng; không dùng số thực nhị phân để chia ưu đãi rồi bỏ sai số đối soát.

### 2.2. Không ghi đè giá trị ban đầu bằng giá trị sau trả hàng

Trong bài, dùng hai tên **do thiết kế ví dụ quy định**, không coi là tên chỉ số mặc định của mọi nền tảng:

- `order_total_confirmed`: tổng khách chấp nhận tại lần xác nhận ban đầu.
- `customer_obligation_current`: số tiền khách phải chịu theo các thay đổi về giá, hủy và trả hàng đã được duyệt đến thời điểm xem.

Khi đơn 786.000 đồng được chấp thuận hủy một phần trị giá 162.000 đồng, giá trị ban đầu vẫn là 786.000 đồng; nghĩa vụ hiện hành còn 624.000 đồng. Việc tiền hoàn chưa chạy thành công không làm nghĩa vụ hiện hành quay lại 786.000 đồng.

Một báo cáo có thể đếm giá trị đơn tạo mới, còn báo cáo khác tính giá trị sau điều chỉnh. Hai số khác nhau chưa đủ để kết luận lỗi. Cần xác minh thời điểm chốt, trạng thái được tính, kỳ báo cáo, cách xử lý hủy/trả và phiên bản công thức.

## 3. Tiền đã thu không phải tiền được giữ chỗ và cũng không phải tiền về ngân hàng

### 3.1. Đặt tên rõ cho từng số

| Chỉ tiêu dùng trong bài | Cách xác định | Điểm cần lưu ý |
| --- | --- | --- |
| Tiền được cấp phép giữ, `authorized` | Hạn mức thanh toán được tổ chức thanh toán chấp thuận giữ | Chưa coi là thu thành công |
| Tổng tiền thu thành công, `captured_gross` | Tổng các giao dịch capture thành công duy nhất | Không trừ hoàn tiền hoặc phí cổng ở đây |
| Tổng tiền hoàn thành công, `refunded_success` | Tổng các giao dịch hoàn thành công duy nhất | Lệnh hoàn đang chờ chưa được cộng |
| Tiền thu ròng của đơn, `collected_net` | `captured_gross − refunded_success` | Chỉ là định nghĩa trong phạm vi các giao dịch này |
| Tiền chuyển về ngân hàng, `payout` | Dòng chuyển thực tế từ bên trung gian theo đợt đối soát | Có thể khác kỳ, trừ phí, giữ lại hoặc bù trừ nhiều đơn |

Ví dụ thu thành công 786.000 đồng qua cổng, cổng giữ phí 15.720 đồng và chuyển một đợt 770.280 đồng. Khi chưa có hoàn tiền, số tiền thu từ khách vẫn là 786.000 đồng. Không dùng 770.280 đồng làm giá trị khách phải trả hoặc tự động làm doanh thu.

Với COD, phải nêu rõ “đã thu” là tiền đơn vị vận chuyển xác nhận đã thu từ khách hay tiền doanh nghiệp đã nhận từ đơn vị vận chuyển. Có thể cần cả hai chỉ tiêu. Việc chọn điểm đo này không được thay đổi ngầm giữa các báo cáo.

### 3.2. Các trạng thái dễ bị gộp sai

`PAYMENT_PENDING`, `AUTHORIZED`, `CAPTURED`, `REFUND_PENDING`, `PARTIALLY_REFUNDED` mô tả các diễn biến khác nhau. Không thay bằng một cờ `is_paid` rồi suy ra cả giá trị đơn và doanh thu.

Nếu một khách trả thành công 300.000 đồng rồi trả thêm 486.000 đồng cho đơn 786.000 đồng, tổng thu là 786.000 đồng. Nếu thông báo của giao dịch 486.000 đồng được gửi lại ba lần, vẫn chỉ có một giao dịch thu 486.000 đồng. Khóa giao dịch của bên thanh toán và quy tắc chống ghi lặp là dữ liệu nghiệp vụ bắt buộc, không chỉ là chi tiết tích hợp.

Khoản tranh chấp, chargeback, bù trừ ví hoặc chênh lệch tỷ giá cần các loại sự kiện riêng khi phát sinh. Không ép mọi khoản giảm tiền nhận được vào “khách trả hàng” rồi xóa doanh thu.

### 3.3. Sơ đồ phân loại tác động của sự kiện

Sơ đồ dưới đây là quy tắc phân tích cho mô hình của bài: một sự kiện có thể liên kết với nhiều hồ sơ, nhưng chỉ được tạo tác động đúng loại và đúng một lần. Nhánh “điều chỉnh bán” không đại diện cho mọi khoản chi tiền; phải có căn cứ giảm phần bán theo chính sách được duyệt.

```mermaid
flowchart TD
    A["Nhận sự kiện gắn mã giao dịch và dòng đơn"] --> B{"Đã xử lý cùng tác động chưa?"}
    B -->|Có| C["Trả kết quả cũ và không tăng số dư"]
    B -->|Chưa| D{"Sự kiện thuộc nhóm nào?"}
    D -->|Authorization| E["Theo dõi hạn mức giữ tiền và chưa cộng tiền thu"]
    D -->|Capture thành công| F["Cộng tổng thu và chưa tự ghi nhận doanh thu"]
    D -->|Thực hiện nghĩa vụ| G["Kiểm chứng lượng thực hiện và chính sách ghi nhận"]
    G --> H["Ghi doanh thu đúng phần đủ điều kiện"]
    D -->|Điều chỉnh bán được duyệt| I["Điều chỉnh nghĩa vụ khách và doanh thu theo căn cứ"]
    I --> J["Theo dõi khoản phải hoàn còn mở"]
    D -->|Hoàn tiền thành công| K["Cộng tổng hoàn và giảm tiền thu ròng"]
    K --> L["Đóng đúng khoản phải hoàn và không đảo doanh thu lặp"]
```

Mã chống lặp phải nhận diện **tác động nghiệp vụ**, không chỉ trùng nội dung thông báo. Một thông báo được gửi lại có thể có mã vận chuyển tin mới nhưng vẫn nói về cùng capture hoặc cùng phần hàng đã giao; ngược lại, hai lần giao những đơn vị khác nhau không được bị gộp thành một chỉ vì cùng thuộc một đơn.

## 4. Doanh thu phải đi theo nghĩa vụ đã thực hiện

### 4.1. Đừng đồng nhất mã trạng thái vận chuyển với kết luận kế toán

Với hàng vật lý, bằng chứng khách đã nhận và chấp nhận hàng có thể là đầu vào quan trọng. Nhưng `SHIPPED`, `DELIVERED`, `COMPLETED` chỉ là nhãn hệ thống. Phải xác định chúng đại diện cho điều gì trong hợp đồng và chính sách được kế toán duyệt.

Những câu hỏi cần chốt với chủ sở hữu chính sách:

1. Đang xét doanh nghiệp nào: nhà bán tự bán hàng hay nền tảng thu hộ?
2. Đơn có những hàng hóa, dịch vụ hay cam kết riêng nào?
3. Phần giá trị được hưởng phân bổ cho chúng ra sao?
4. Bằng chứng nào đủ để xác nhận từng phần đã được thực hiện?
5. Có khoản thu hộ, quyền trả hàng, ước tính hoàn, ưu đãi tương lai hoặc nghĩa vụ còn lại nào cần xử lý riêng?

Không tự áp dụng quy tắc “cứ hết thời hạn trả hàng mới có doanh thu”. Với chính sách có quyền trả hàng, việc ước tính khoản hoàn và điều chỉnh liên quan phải được kế toán xác định; bài toán không chỉ là chờ một đồng hồ hết hạn. Tương tự, một phần đơn chưa giao không buộc phần đã đủ điều kiện phải có cùng thời điểm ghi nhận.

### 4.2. Phân biệt nhà bán và sàn

Khi có bên khác cung cấp hàng, việc doanh nghiệp là bên bán chính hay bên đại lý phải căn cứ vào bản chất cam kết và quyền kiểm soát hàng hóa/dịch vụ, không chỉ căn cứ vào bên thu tiền. [NZ IFRS 15, phần B34–B38](https://standards.xrb.govt.nz/standards-navigator/nz-ifrs-15/).

Ví dụ giả định sàn **chỉ là đại lý** cho giao dịch đã được đánh giá, khách mua hàng 1.000.000 đồng và phí hoa hồng sàn được hưởng là 100.000 đồng. Việc sàn thu cả 1.000.000 đồng không làm toàn bộ số đó thành doanh thu của sàn. Phần phải trả nhà bán và phần phí sàn được hưởng phải được tách; thời điểm ghi nhận khoản phí còn theo cam kết dịch vụ tương ứng.

Ngược lại, nếu doanh nghiệp thực sự là bên bán chính của hàng hóa, không thể mặc định chỉ phần chênh lệch giữa giá bán và tiền trả nhà cung cấp là doanh thu. Phần chênh lệch còn liên quan giá vốn và lợi nhuận, là một câu hỏi khác.

### 4.3. Tiền, nghĩa vụ và doanh thu có thể lệch nhau hợp lệ

| Tình huống giả định | Giá trị khách cam kết | Tiền thu ròng | Doanh thu |
| --- | --- | --- | --- |
| Trả trước, chưa thực hiện nghĩa vụ | Có | Có | Chưa ghi nhận phần chưa đủ điều kiện |
| Giao hàng đủ điều kiện, cho nợ hợp lệ | Có | Có thể chưa thu | Có thể đã ghi nhận |
| Hoàn tiền chờ xử lý sau giảm giá/đổi trả được duyệt | Đã giảm nghĩa vụ khách | Chưa giảm đến khi hoàn thành công | Theo sự kiện và chính sách điều chỉnh, không chờ đồng hồ thanh toán |
| Cổng chuyển tiền trễ | Không đổi | Tiền đã thu từ khách có thể không đổi | Không tự dời kỳ ghi nhận chỉ vì payout trễ |

Đối với báo cáo theo kỳ, lưu riêng `order_confirmed_at`, `payment_effective_at`, `performance_at`, `adjustment_at` và `payout_at`. Ngày nhận thông báo không nhất thiết là ngày sự kiện có hiệu lực. Báo cáo doanh số theo đơn và báo cáo thanh toán có thể thuộc các kỳ khác nhau; tài liệu chính thức của Shopify cũng phân biệt hai cơ sở thời gian này. [Shopify: Finance reports](https://help.shopify.com/en/manual/reports-and-analytics/shopify-reports/report-types/default-reports/finances-report).

## 5. Ví dụ hoàn chỉnh: một đơn, hai lần hoàn, ba số tiền

### 5.1. Giả định và giá đã chốt

Cửa hàng tự bán hàng, là bên bán chính. Tất cả số liệu sau là dữ liệu học tập, tính bằng VND. Không xét thuế, ngoại tệ, nợ xấu, tranh chấp hoặc ước tính hoàn tại thời điểm giao; đây là mô hình giản lược, không phải kết luận áp dụng cho mọi doanh nghiệp.

Chính sách đã chốt cho ca này:

- A và B đều được dùng mã giảm toàn đơn; giảm riêng của A được áp dụng trước.
- Mã toàn đơn giảm 84.000 đồng do cửa hàng tài trợ, phân bổ theo giá trị hàng sau giảm riêng.
- Khi hủy hoặc trả một đơn vị, giữ phần ưu đãi đã phân bổ cho đơn vị đó; không thu hồi thêm ưu đãi của phần khách giữ lại.
- Khách chịu phí giao hàng 30.000 đồng. Trong ví dụ, dịch vụ giao hàng được theo dõi riêng và kế toán đã duyệt ghi nhận đủ khoản này khi chuyến giao cho khách hoàn thành. Phí không hoàn trong hai tình huống bên dưới.
- Ghi nhận giá trị hàng tương ứng số lượng thực giao được khách chấp nhận. Sự kiện trả hàng được duyệt trong ca này là đảo phần bán của đúng hàng trả, không phải đổi bảo hành hoặc bồi thường.
- Số lượng hủy và trả không trùng nhau.

| Dòng | Số lượng | Đơn giá | Thành tiền niêm yết | Giảm riêng | Giá trị làm cơ sở phân bổ mã |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 3 | 200.000 | 600.000 | 60.000 | 540.000 |
| B | 2 | 150.000 | 300.000 | 0 | 300.000 |
| Tổng | 5 | | 900.000 | 60.000 | 840.000 |

Phân bổ mã: A nhận `84.000 × 540.000 / 840.000 = 54.000`; B nhận `84.000 × 300.000 / 840.000 = 30.000`. Các phép chia ở ca này không có phần lẻ.

| Dòng | Giá trị sau mọi giảm | Giá trị thuần một đơn vị | Căn cứ dùng khi hủy/trả |
| --- | ---: | ---: | --- |
| A | 486.000 | 162.000 | 180.000 sau giảm riêng, trừ 18.000 mã phân bổ |
| B | 270.000 | 135.000 | 150.000, trừ 15.000 mã phân bổ |

Tổng hàng sau giảm = `486.000 + 270.000 = 756.000`. Tổng đơn xác nhận = `756.000 + 30.000 = 786.000`.

Giữ chỗ tồn kho A = 3 và B = 2 giúp đảm bảo khả năng thực hiện đơn. Bản thân việc giữ chỗ không phải giao hàng, không phải capture và không sinh doanh thu.

### 5.2. Diễn biến và số dư

Trong bảng, “doanh thu lũy kế” là doanh thu hàng và giao hàng theo chính sách giản lược ở trên. Các dòng được đọc theo thứ tự; không cộng các số dư lũy kế với nhau.

| Mốc | Sự kiện | Nghĩa vụ tiền hiện hành của khách | Thu thành công lũy kế | Hoàn thành công lũy kế | Tiền thu ròng | Doanh thu lũy kế |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| T0 | Xác nhận đơn, giữ A3 và B2 | 786.000 | 0 | 0 | 0 | 0 |
| T1 | Cổng authorize đủ số tiền, chưa capture | 786.000 | 0 | 0 | 0 | 0 |
| T2 | Capture thành công 786.000 | 786.000 | 786.000 | 0 | 786.000 | 0 |
| T3 | Duyệt hủy A1 trước giao, phát sinh phải hoàn 162.000 | 624.000 | 786.000 | 0 | 786.000 | 0 |
| T4 | Giao A2, B2 được chấp nhận; hoàn thành dịch vụ giao | 624.000 | 786.000 | 0 | 786.000 | 624.000 |
| T5 | Hoàn tiền hủy A1 thành công | 624.000 | 786.000 | 162.000 | 624.000 | 624.000 |
| T6 | Khách trả B1, duyệt đảo phần bán và phải hoàn 135.000 | 489.000 | 786.000 | 162.000 | 624.000 | 489.000 |
| T7 | Hoàn tiền B1 thành công | 489.000 | 786.000 | 297.000 | 489.000 | 489.000 |

Các phép kiểm độc lập:

- T4: doanh thu hàng `A2 × 162.000 + B2 × 135.000 = 594.000`; cộng giao hàng 30.000 = **624.000**.
- T6: giảm phần bán B1 là 135.000; doanh thu còn `624.000 − 135.000 = 489.000`. Chưa hoàn tiền thành công nên tiền thu ròng vẫn 624.000 và còn phải hoàn 135.000.
- T7: tiền thu ròng `786.000 − 162.000 − 135.000 = 489.000`.
- Giá trị khách giữ cuối cùng `A2 × 162.000 + B1 × 135.000 + 30.000 = 489.000`.
- `order_total_confirmed` vẫn là 786.000 ở cả tám mốc; có lịch sử điều chỉnh để giải thích chênh lệch.

### 5.3. Những quyết định thiết kế rút ra từ ca này

**Tách tiền khỏi doanh thu.** T2 đã thu đủ nhưng chưa thực hiện nghĩa vụ. Nếu dùng capture làm trigger ghi nhận toàn bộ, sẽ phải đảo cả phần A1 vốn chưa từng được giao. Thiết kế đúng giữ căn cứ thực hiện theo dòng và ghi nhận phần đủ điều kiện.

**Giữ phân bổ ưu đãi gốc.** A1 được hoàn 162.000, không phải giá niêm yết 200.000; B1 được hoàn 135.000, không phải 150.000. Tổng tiền trả khách phải bám vào phần họ thực chịu theo chính sách đã chấp thuận.

**Tách phê duyệt quyền lợi khỏi việc chuyển tiền.** T6 xác lập khoản phải hoàn; T7 thực thi thanh toán. Nếu cổng hoàn thất bại, quyền được hoàn vẫn còn. Chăm sóc khách phải thấy “đã duyệt, đang chờ hoàn”, không được coi khách đã nhận tiền.

**Tách lượng hàng và giá trị tiền.** Hủy A1 giải phóng giữ chỗ A1 nếu còn giữ; trả B1 không tự làm tăng tồn có thể bán. Hàng trả cần kiểm tra chất lượng trước khi quyết định nhập lại tồn bán được, dù nghĩa vụ hoàn đã được duyệt.

### 5.4. Nhánh ngoại lệ: thông báo được gửi lại hoặc đến trễ

- Cổng gửi lại thông báo capture của T2: nhận diện cùng giao dịch, không cộng thêm 786.000, không tạo lại đơn và không giữ thêm tồn.
- Thông báo hoàn của T5 đến sau thông báo trả hàng T6: xử lý theo mã khoản hoàn và mã điều chỉnh tương ứng, không dùng thứ tự nhận tin để gán 162.000 vào khoản trả B1.
- Lệnh hoàn T7 thất bại: giữ tiền thu ròng 624.000 và khoản phải hoàn 135.000; không tự tạo một lần đảo doanh thu B1 nữa khi thử lại.
- Đơn vị vận chuyển gửi lại bằng chứng T4: doanh thu không tăng lần hai; khóa nhận diện phải bao gồm phần nghĩa vụ và lượng đã ghi nhận, không chỉ nhìn trạng thái đơn tổng.

## 6. Mô hình dữ liệu nghiệp vụ để ba số đối soát được

Không cần gộp mọi thông tin vào một bảng. Cần truy vết được các mối liên hệ sau:

| Nhóm dữ liệu | Trường/quan hệ thiết yếu | Câu hỏi được trả lời |
| --- | --- | --- |
| Giá của đơn | `order_id`, phiên bản giá, tiền tệ, tổng xác nhận, các điều chỉnh | Khách đã chấp nhận và sau đó đổi những gì? |
| Dòng hàng | Mã dòng ổn định, SKU, lượng đặt/hủy/giao/trả, giá chốt | Phần hàng nào còn hiệu lực? |
| Phân bổ ưu đãi | Mã ưu đãi, bên tài trợ, cơ sở phân bổ, số tiền từng dòng/đơn vị | Vì sao một đơn vị được hoàn đúng số đó? |
| Thanh toán | Mã giao dịch duy nhất, loại, số tiền, trạng thái, thời điểm hiệu lực | Tiền nào thực sự đã thu/hoàn? |
| Thực hiện nghĩa vụ | Mã sự kiện, dòng hoặc nghĩa vụ liên quan, lượng, bằng chứng | Phần giá trị nào đủ điều kiện ghi nhận? |
| Điều chỉnh bán/hoàn | Mã điều chỉnh, lý do, dòng/đơn vị, số tiền đã duyệt, giao dịch hoàn liên quan | Quyền được hoàn nào còn chưa thực hiện? |
| Ghi nhận doanh thu | Sự kiện nguồn, đơn vị báo cáo, chính sách/phiên bản, số tiền tăng/giảm | Tại sao số doanh thu này nằm ở kỳ này? |
| Đối soát trung gian | Mã đợt chuyển, giao dịch thành phần, phí, giữ lại | Vì sao tiền chuyển về khác tổng tiền khách trả? |

Các ràng buộc cần diễn đạt được thành điều kiện kiểm tra:

1. Không tạo tác động tiền hoặc doanh thu lần hai cho cùng một sự kiện nghiệp vụ đã xử lý.
2. Với một đơn vị hàng, lượng hủy trước giao không đồng thời là lượng đã giao hoặc đã trả sau giao.
3. Tổng lượng trả được duyệt không vượt lượng khách đã nhận trừ các lần trả trước.
4. Tổng phân bổ mã phải khớp số mã được hưởng; điều chỉnh không được âm thầm thay đổi ảnh chụp giá gốc.
5. Mỗi khoản hoàn phải truy được căn cứ, hạn mức còn được hoàn và giao dịch thu có thể hoàn; không có hai lệnh cùng chiếm một hạn mức.
6. Lệnh hoàn `PENDING` và `SUCCEEDED` không được đồng thời cộng vào tổng hoàn thành công.
7. Có thể đối soát theo từng tiền tệ và đơn vị báo cáo; không cộng VND và USD trực tiếp.
8. Mọi thay đổi làm lệch tiền thu ròng, quyền lợi khách hoặc doanh thu phải có lý do và thời điểm hiệu lực, không chỉ ghi đè số tổng.

Không dùng công thức tổng quát “tiền thu ròng trừ doanh thu = tiền phải hoàn”. Chênh lệch còn có thể là tiền nhận trước cho hàng chưa giao, khoản thu hộ, khoản khách chưa thanh toán hoặc các yếu tố khác. Phải phân loại bằng sự kiện và nghĩa vụ, không đoán chỉ từ phép trừ.

## 7. Tình huống nghiệm thu quan trọng

### 7.1. Thu trước nhưng chưa giao

**Given** đơn xác nhận 786.000 đồng, chưa có phần nghĩa vụ nào được xác nhận thực hiện.  
**When** capture 786.000 đồng thành công.  
**Then** tổng thu thành công tăng 786.000 đồng; doanh thu theo mô hình ca này vẫn bằng 0; đơn vẫn có nghĩa vụ giao hàng. Không phát sinh doanh thu chỉ vì trạng thái thanh toán là đủ tiền.

### 7.2. Trả một phần và hoàn chưa thành công

**Given** đã hoàn A1 ở T5, tiền thu ròng 624.000 đồng và doanh thu 624.000 đồng.  
**When** B1 được duyệt trả, đảo phần bán 135.000 đồng và lệnh hoàn còn chờ.  
**Then** doanh thu còn 489.000 đồng, tiền thu ròng vẫn 624.000 đồng, khoản phải hoàn còn 135.000 đồng. Khi hoàn thành công chỉ giảm tiền thu ròng, không đảo doanh thu lần nữa.

### 7.3. Nhiều khách cùng mua sản phẩm cuối

**Given** SKU X chỉ còn một đơn vị có thể giữ và hai khách cùng xác nhận giỏ hàng; mỗi giỏ hiển thị 200.000 đồng.  
**When** hệ thống áp dụng quy tắc giữ chỗ trước capture và chỉ một khách giữ chỗ thành công.  
**Then** chỉ khách thắng giữ chỗ được đi tiếp đến capture trong luồng này; khách còn lại nhận kết quả hết hàng, không sinh một “doanh thu” 200.000 đồng từ giỏ thất bại. Giữ chỗ thành công cũng chưa tạo doanh thu cho khách thắng.

Nếu doanh nghiệp chọn luồng capture trước khi đảm bảo tồn, phải đặc tả riêng việc hủy/hoàn khi hết hàng. Không bỏ mất giao dịch đã thu chỉ để làm báo cáo trông giống không có đơn.

### 7.4. Gửi lại yêu cầu hoặc thông báo

**Given** sự kiện capture mã `PAY-01` cho 786.000 đồng đã được xử lý.  
**When** cùng sự kiện được gửi lại hoặc người dùng bấm lại với khóa yêu cầu cũ.  
**Then** trả kết quả đã có; tổng thu vẫn 786.000 đồng, số đơn không tăng, không giữ thêm hàng và không phát sinh thêm doanh thu.

### 7.5. Hoàn tiền không đồng nghĩa trả hàng

**Given** khách được bù một khoản do giao trễ, không gửi lại hàng.  
**When** đề nghị chi tiền được duyệt.  
**Then** phải có loại lý do và cách phân loại kế toán được duyệt; không tự tăng lượng hàng trả hoặc nhập kho, cũng không mặc định đảo toàn bộ doanh thu đơn.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong giao dịch thương mại điện tử | Cách sửa |
| --- | --- | --- |
| Dùng tổng giá trị giỏ/đơn mới tạo làm doanh thu | Tính cả giỏ chưa mua, đơn chưa thực hiện hoặc sẽ hủy | Tách dự tính giỏ, đơn xác nhận và sự kiện đủ điều kiện ghi nhận |
| Coi authorization là tiền đã thu | Báo khách đã trả trong khi giao dịch còn có thể hết hạn hoặc không capture | Tách số được cấp phép giữ với các capture thành công |
| Lấy payout sau phí làm giá khách trả | Đối soát đơn và hoàn tiền sai; phí bị trộn với giá bán | Lưu giao dịch khách và đối soát trung gian riêng |
| Hoàn hàng theo giá niêm yết, bỏ phần mã phân bổ | Hoàn thừa, khách giữ nguyên ưu đãi nhưng cửa hàng chịu lỗ không chủ ý | Dùng giá trị thuần và chính sách xét lại mã đã chốt |
| Đợi hoàn tiền thành công mới ghi quyền được hoàn | Mất dấu nghĩa vụ với khách khi cổng chậm hoặc lỗi | Tách khoản phải hoàn đã duyệt và tiến trình thực thi |
| Một dòng bị trả thì xóa doanh thu toàn đơn | Xóa cả hàng khách vẫn giữ và dịch vụ đã hoàn thành | Điều chỉnh đúng dòng, lượng và thành phần giá |
| Thấy sàn thu tiền thì coi toàn bộ là doanh thu sàn | Phần phải trả nhà bán bị báo thành lợi ích của sàn | Xác định đơn vị báo cáo, vai trò và cam kết dịch vụ |
| Dùng một trạng thái “hoàn tất” cho mọi mục đích | Không xử lý được giao nhiều đợt, trả một phần và hoàn chờ | Tách trạng thái giao hàng, tiền, quyền lợi và ghi nhận |

## Bài thực hành

### Bài 1. Tính hai mặt của thanh toán

Một đơn có tổng xác nhận 500.000 đồng. Khách mới được authorize đủ tiền, chưa capture và chưa giao. Sau đó cổng capture thành công toàn bộ, trừ phí 10.000 đồng và chuyển về ngân hàng 490.000 đồng. Theo mô hình ghi nhận khi thực hiện nghĩa vụ, hãy lập ba chỉ tiêu tại mỗi mốc: tổng thu thành công, payout và doanh thu; giải thích vì sao không dùng 490.000 đồng làm tổng đơn.

### Bài 2. Trả lại một phần có ưu đãi

Khách mua 2 đơn vị X giá 250.000 đồng/đơn vị và 1 đơn vị Y giá 500.000 đồng. Không giảm riêng, không phí, không thuế. Mã do nhà bán tài trợ giảm 100.000 đồng, phân bổ theo giá hàng; chính sách giữ phân bổ khi trả một phần. Khách đã trả đủ và nhận đủ hàng, doanh thu đã được ghi nhận theo giá sau giảm.

Khách được duyệt trả X1 nhưng tiền hoàn còn chờ. Tính phần mã cho X và Y, số tiền phải hoàn cho X1, tiền thu ròng và doanh thu sau khi duyệt trả; sau đó tính lại khi hoàn tiền thành công.

### Bài 3. Phát hiện lỗi số liệu và lỗi quyền lợi

Một đơn đã capture 786.000 đồng. Sau lần hủy A1 và hoàn thành công 162.000 đồng, tiền thu ròng và doanh thu đã ghi nhận đều là 624.000 đồng. Sau đó, B1 được duyệt trả và đảo phần bán 135.000 đồng; khoản hoàn B1 vẫn còn chờ. Dữ kiện này tương ứng mốc T6 của ví dụ mục 5 nhưng đủ để giải độc lập.

Màn hình lại hiển thị: “đã hoàn 297.000”, tiền thu ròng 489.000, doanh thu 354.000. Không có giao dịch, điều chỉnh hoặc nghĩa vụ mới nào ngoài các sự kiện vừa nêu.

Chỉ ra từng số sai, đưa số đúng và giải thích loại sự kiện nào có thể đã bị xử lý hai lần. Viết một điều kiện nghiệm thu ngăn việc thử lại hoàn tiền B1 làm doanh thu giảm thêm.

### Bài 4. Thiết kế bản đối soát khi giao thiếu và nhận tin lặp

Một đơn C mua 2 đơn vị Z với giá 200.000 đồng/đơn vị và phí giao hàng 20.000 đồng. Không có giảm giá hoặc thuế. Đơn được capture đủ 420.000 đồng. Theo chính sách đã duyệt trong ca học tập này, doanh thu hàng ghi nhận theo lượng thực giao được khách chấp nhận, phí giao hàng ghi nhận đủ khi chuyến giao hoàn thành; phí này không hoàn khi chỉ giao một phần.

Cửa hàng giao được Z1 và hoàn thành chuyến giao. Z1 còn lại bị duyệt hủy trước giao, phát sinh phải hoàn 200.000 đồng nhưng lệnh hoàn vẫn `PENDING`. Sau đó, hệ thống nhận lại thông báo của chính capture 420.000 đồng và bằng chứng của chính lần giao Z1 đã xử lý. Các thông báo có mã truyền tin mới nhưng cùng mã giao dịch và cùng phần thực hiện nghĩa vụ.

Lập một bản đối soát gồm tổng đơn ban đầu, nghĩa vụ tiền hiện hành, tổng thu thành công, tổng hoàn thành công, tiền thu ròng, doanh thu và khoản phải hoàn còn mở. Nêu số lượng hàng đã giao/hủy và viết **hai tiêu chí Given–When–Then** ngăn thông báo capture/giao hàng lặp tạo tác động lần hai. Cuối cùng, chỉ ra những chỉ tiêu nào đổi khi hoàn 200.000 đồng thành công và những chỉ tiêu nào phải giữ nguyên.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1.** Sau authorize: tổng thu 0, payout 0, doanh thu 0. Sau capture nhưng trước chuyển tiền: tổng thu 500.000, payout 0, doanh thu 0. Sau chuyển tiền: tổng thu 500.000, payout 490.000, doanh thu vẫn 0 khi nghĩa vụ chưa thực hiện. Khoản phí 10.000 cần theo dõi riêng; không đổi số khách đã cam kết trả.

**Bài 2.** Giá trước giảm là 1.000.000. Dòng X nhận 50.000 ưu đãi và còn 450.000 cho hai đơn vị, tức 225.000/đơn vị. Dòng Y nhận 50.000 ưu đãi và còn 450.000. Thu ban đầu và doanh thu ban đầu đều 900.000. Duyệt trả X1 làm phát sinh phải hoàn 225.000 và giảm phần bán tương ứng: doanh thu còn 675.000. Tiền thu ròng vẫn 900.000 khi hoàn còn chờ. Sau hoàn thành công, tiền thu ròng còn 675.000; doanh thu không giảm lần hai.

**Bài 3.** Tổng hoàn thành công chỉ 162.000; tiền thu ròng là 624.000; doanh thu là 489.000. Số 297.000 đã gộp khoản chờ vào khoản hoàn thành công. Doanh thu 354.000 thấp hơn đúng 135.000, có thể phần B1 đã bị đảo khi duyệt trả rồi bị đảo thêm khi tạo lệnh hoàn; cần truy vết sự kiện để xác nhận, không kết luận chỉ từ số tổng. Điều kiện nghiệm thu: với một điều chỉnh bán B1 đã ghi giảm 135.000, mọi lần thử lại cùng yêu cầu hoàn chỉ thay đổi tiến trình thanh toán của khoản đó; khi thành công chỉ ghi nhận đúng một giao dịch hoàn 135.000 và không ghi thêm điều chỉnh doanh thu.

**Bài 4.** Khi hoàn còn chờ, tổng đơn ban đầu là **420.000**, nghĩa vụ hiện hành **220.000**, tổng thu thành công **420.000**, tổng hoàn thành công **0**, tiền thu ròng **420.000**, doanh thu **220.000** và khoản phải hoàn còn mở **200.000 đồng**. Lượng giao là Z1 và lượng hủy là Z1; không ghi cả hai tác động cho cùng một đơn vị hàng. Doanh thu 220.000 gồm hàng 200.000 và dịch vụ giao 20.000 đã hoàn thành; phần Z1 hủy chưa từng được ghi doanh thu nên không cần đảo một khoản doanh thu chưa có.

- **Capture lặp:** Given giao dịch capture của đơn C đã cộng 420.000 đồng, When nhận lại thông báo cùng mã giao dịch nhưng mã truyền tin khác, Then tổng thu vẫn 420.000 đồng, số đơn và lượng giữ hàng không tăng. Nhận diện giao dịch kinh tế giúp tránh cộng theo số tin nhận được.
- **Giao hàng lặp:** Given phần thực hiện nghĩa vụ của Z1 và chuyến giao đã ghi nhận 220.000 đồng, When bằng chứng của chính phần đó được gửi lại, Then lượng đã giao vẫn Z1 và doanh thu vẫn 220.000 đồng. Phải nhận diện cả phần hàng và dịch vụ đã ghi nhận, không chỉ kiểm tra trạng thái đơn tổng.

Khi hoàn 200.000 đồng thành công, tổng hoàn thành công tăng lên **200.000**, tiền thu ròng giảm còn **220.000** và khoản phải hoàn còn mở về **0**. Tổng đơn ban đầu 420.000, nghĩa vụ hiện hành 220.000, tổng thu thành công 420.000, doanh thu 220.000 và lượng giao/hủy giữ nguyên. Hoàn tiền thực hiện nghĩa vụ thanh toán đã có, không tạo thêm hủy hàng hay điều chỉnh doanh thu.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao giữ chỗ thành công cho sản phẩm cuối không chứng minh đã có doanh thu?
2. Nếu tiền thu ròng lớn hơn doanh thu, vì sao chưa thể kết luận chênh lệch là số tiền cần hoàn?
3. Khách trả một đơn vị đã dùng mã giảm toàn đơn thì những dữ liệu nào cần giữ để tính quyền được hoàn?
4. Vì sao bản ghi doanh thu và giao dịch hoàn tiền cần khóa nhận diện khác nhau nhưng phải liên kết được?
5. Nếu cổng chuyển tiền sang tháng sau và khấu trừ phí, vì sao không thể lấy ngày và số tiền payout thay cho ngày ghi nhận doanh thu và giá khách phải trả?

<details>
<summary>Gợi ý trả lời</summary>

1. Giữ chỗ chỉ dành khả năng cung ứng cho đơn. Nó chưa chứng minh đã thu tiền hoặc hoàn thành cam kết chuyển hàng/dịch vụ, nên không đủ làm sự kiện ghi nhận.
2. Chênh lệch có thể là tiền nhận trước cho phần chưa giao, tiền thu hộ hoặc khoản phải hoàn. Phải phân loại nghĩa vụ còn lại bằng dữ kiện nghiệp vụ thay vì dùng một phép trừ.
3. Cần giá chốt, lượng, ưu đãi theo dòng/đơn vị, bên tài trợ, chính sách xét lại quyền dùng mã, lịch sử hủy/trả/hoàn và hạn mức còn được hoàn. Nếu thiếu phân bổ gốc, dễ hoàn theo giá sai.
4. Điều chỉnh bán giải thích thay đổi doanh thu/quyền lợi; giao dịch hoàn chứng minh việc chuyển tiền. Một khoản được duyệt có thể phải thử thanh toán nhiều lần, nên không thể coi mỗi lần thử là một điều chỉnh doanh thu mới.
5. Payout là đợt chuyển tiền từ bên trung gian, có thể gộp nhiều đơn và trừ phí; nó không phải giá của riêng đơn. Thời điểm chuyển tiền cũng không thay thế bằng chứng thực hiện nghĩa vụ theo chính sách ghi nhận. Cần lưu thời điểm hiệu lực từng sự kiện và đối soát phí riêng, nếu không sẽ chuyển sai kỳ và làm giảm sai giá bán.

</details>

## Checklist nghiệm thu

- [ ] Tên chỉ tiêu phân biệt tổng đơn ban đầu, nghĩa vụ tiền hiện hành, tổng thu, tổng hoàn, tiền thu ròng, payout và doanh thu; mỗi chỉ tiêu có thời điểm chốt rõ ràng.
- [ ] Mỗi số tiền kèm tiền tệ và đơn vị báo cáo; không cộng tiền của nhà bán với phí sàn hoặc cộng trực tiếp hai tiền tệ.
- [ ] Ảnh chụp giá giữ được lượng, giảm riêng, mã toàn đơn, bên tài trợ, quy tắc làm tròn và phân bổ về từng dòng/đơn vị.
- [ ] Authorization hoặc giữ chỗ tồn không tự làm tăng tiền thu thành công hay doanh thu; có ca kiểm thử cho sản phẩm cuối.
- [ ] Capture lặp với mã truyền tin mới nhưng cùng giao dịch không làm tăng tổng thu, số đơn hoặc lượng giữ chỗ lần hai.
- [ ] Doanh thu truy được bằng chứng thực hiện, lượng hàng/dịch vụ và phiên bản chính sách được duyệt, thay vì chỉ dựa vào trạng thái vận chuyển.
- [ ] Hủy và trả một phần xác định đúng lượng, phần ưu đãi và phí được/không được hoàn; không điều chỉnh cả phần khách vẫn giữ.
- [ ] Khoản phải hoàn đã duyệt hiển thị riêng với lệnh hoàn chờ hoặc thất bại; chỉ giao dịch hoàn thành công làm tăng tổng hoàn thành công.
- [ ] Giao hàng, điều chỉnh bán và hoàn tiền gửi lại không làm ghi nhận hoặc đảo doanh thu hai lần; lượng hủy không đồng thời là lượng đã giao của cùng đơn vị hàng.
- [ ] Đối soát payout tách phí và kỳ chuyển tiền; các chênh lệch với doanh thu được giải thích bằng sự kiện/nghĩa vụ chứ không mặc định là khoản phải hoàn.

## 8. Ghi nhớ khi phân tích yêu cầu

Một thiết kế tốt phải trả lời được bốn câu độc lập: **khách còn phải chịu bao nhiêu, hệ thống đã thu/hoàn bao nhiêu, doanh nghiệp đã thực hiện phần nào, còn nợ khách việc gì**. Gắn câu trả lời vào đúng dòng hàng, nghĩa vụ, phiên bản giá và sự kiện; đừng ép chúng vào một trường `total` hoặc một trạng thái “xong”.

Nếu các chỉ tiêu cuối cùng bằng nhau như T7, đó là kết quả của những sự kiện đã hoàn thành trong ca cụ thể, không phải quy luật buộc chúng phải luôn bằng nhau ở mọi thời điểm.

## Tài liệu tham khảo

- [IFRS Foundation: IFRS 15 Revenue from Contracts with Customers](https://www.ifrs.org/issued-standards/list-of-standards/ifrs-15-revenue-from-contracts-with-customers/): nguyên tắc ghi nhận theo hàng hóa/dịch vụ đã cam kết, xác định và phân bổ giá giao dịch; dùng làm cơ sở thảo luận với kế toán, không suy diễn thành chính sách mặc định của module.
- [External Reporting Board: NZ IFRS 15](https://standards.xrb.govt.nz/standards-navigator/nz-ifrs-15/): tra cứu phần B20–B27 về bán hàng có quyền trả lại và B34–B38 về bên bán chính/đại lý. Đây là văn bản theo bối cảnh New Zealand, không phải khẳng định chuẩn bắt buộc áp dụng tại Việt Nam.
- [Shopify Help Center: Finance reports](https://help.shopify.com/en/manual/reports-and-analytics/shopify-reports/report-types/default-reports/finances-report): ví dụ sản phẩm thực tế phân biệt báo cáo doanh số, thanh toán, phí và tiền chuyển về; không đồng nhất chỉ số “sales” của nền tảng với doanh thu kế toán.
