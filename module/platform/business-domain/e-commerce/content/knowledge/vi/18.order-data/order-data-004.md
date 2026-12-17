# Lưu đơn giá, tiền giảm, thuế, phí và tiền phải trả của từng dòng

> **Trọng tâm bài học:** Đặc tả ảnh chụp tiền của từng dòng để giải thích được đơn giá đã chốt, tiền giảm, thuế, phí và số khách phải trả, kể cả khi chỉ hủy hoặc trả một phần đơn. **Nguyên tắc cốt lõi:** Bảo toàn thành phần và phiên bản được khách chấp nhận; phân bổ tiền không đồng nghĩa với quyền được hoàn, và nghĩa vụ thanh toán không đồng nghĩa với tiền đã thu.

## Mục tiêu học tập

- Phân biệt đơn giá, thành tiền, tiền giảm, thuế, phí và phải trả của dòng với các tổng đã thu, được duyệt hoàn và đã hoàn.
- Thiết kế hợp đồng dữ liệu ảnh chụp có tiền tệ, nhận diện dòng, phiên bản, nguồn ưu đãi và căn cứ phân bổ đủ để đối soát lịch sử.
- Tính phân bổ ưu đãi/phí và xử lý phần dư theo khóa ổn định, bảo toàn tổng ở cấp đơn, dòng và phần lượng.
- Xác định số tiền được hoàn cho một phần dòng từ thành phần đã chốt và chính sách của sự kiện, không tính lại theo danh mục hiện tại.
- Viết tiêu chí nghiệm thu cho gửi lại yêu cầu, tranh mua sản phẩm cuối và hoàn đồng thời mà không tạo thêm nghĩa vụ hoặc hoàn vượt trần.

## 1. Vì sao dữ liệu tiền phải nằm ở từng dòng đơn hàng?

Một đơn hàng có thể được thanh toán một lần nhưng lại được giữ tồn, giao, hủy và trả theo từng phần. Nếu chỉ lưu tổng tiền cuối cùng ở đầu đơn, hệ thống không trả lời chắc chắn được ba câu hỏi rất thường gặp:

- Khách đã mua đúng sản phẩm này với đơn giá và ưu đãi nào?
- Khi một dòng thiếu hàng hoặc khách chỉ trả một sản phẩm, phần tiền nào thuộc sản phẩm đó?
- Vì sao tổng tiền của các dòng khớp số tiền khách phải trả, nhưng không nhất thiết bằng số tiền đã thu hoặc số tiền sẽ hoàn?

Bài này thuộc chương **Dữ liệu đơn hàng**, tập trung vào cách đặc tả dữ liệu tiền trong nghiệp vụ thương mại điện tử. Mục tiêu không phải hướng dẫn thiết kế cơ sở dữ liệu chung, kế toán thuế hay tích hợp cổng thanh toán. Mục tiêu là xác định được dữ kiện nào phải được chụp lại tại thời điểm chốt đơn, công thức nào phải được giữ nhất quán và bằng chứng nào cần có khi đối soát hoặc hoàn một phần đơn.

Một nguyên tắc xuyên suốt:

> Dòng đơn hàng là ảnh chụp của thỏa thuận mua bán tại một phiên bản xác định. Giá hiện tại trên danh mục không phải bằng chứng cho số tiền khách đã đồng ý trả trước đó.

Ví dụ, khách mua hai áo với giá ưu đãi hôm qua. Hôm nay giá áo tăng và chương trình giảm giá đã hết. Khi khách xem lại đơn hoặc trả một áo, hệ thống phải dùng ảnh chụp hôm qua và chính sách đổi trả áp dụng cho giao dịch đó, không chạy lại giỏ hàng bằng giá hôm nay.

## 2. Thống nhất ngôn ngữ trước khi chốt dữ liệu

### 2.1. Phân biệt đơn giá, giá trị dòng và số tiền phải trả

Trong mô hình minh họa chính của bài, giá bán chưa bao gồm thuế. Đơn vị tiền tệ là VND; các số tiền ví dụ được biểu diễn bằng đồng nguyên. Đây là giả định học tập, không phải kết luận về cách tính thuế bắt buộc cho mọi doanh nghiệp.

| Ký hiệu | Ý nghĩa nghiệp vụ | Ví dụ hoặc lưu ý |
|---|---|---|
| q | Số lượng được xác nhận của dòng | Hai áo cùng SKU và cùng điều kiện giá |
| u | Đơn giá bán trước giảm giá, chưa thuế, được chốt | Không đồng nhất với giá niêm yết để gạch ngang |
| B | Thành tiền trước giảm giá: q × u | Tổng của dòng, không phải giá một đơn vị |
| D_product | Tiền giảm trực tiếp thuộc dòng/sản phẩm | Khuyến mãi sản phẩm đã được chấp nhận |
| D_order | Phần giảm cấp đơn được phân bổ về dòng | Ví dụ mã giảm 60.000 đồng cho cả đơn |
| D | Tổng tiền giảm của dòng | D_product + D_order trong mô hình đơn giản này |
| N | Tiền hàng sau giảm, trước thuế | B − D |
| T | Tiền thuế thuộc dòng | Có thể gồm nhiều thành phần thuế |
| F | Phí khách chịu đã phân bổ cho dòng | Phí vận chuyển, dịch vụ hoặc thành phần khác theo mô hình |
| P | Số tiền phải trả của dòng | N + T + F theo giả định đang dùng |

Không dùng một field mơ hồ tên “giá” để đồng thời chỉ u, N/q và P/q. Khi hiển thị đơn giá sau giảm, cần ghi rõ đây là giá trị hiển thị hay dữ liệu có thể dùng để tính lại tổng dòng. Một dòng có phần dư làm tròn có thể không có một đơn giá sau giảm nguyên đồng duy nhất áp dụng giống nhau cho mọi đơn vị.

Giá niêm yết dùng để so sánh, giá bán trước giảm và đơn giá thực thu là ba khái niệm khác nhau. Nếu doanh nghiệp cần thể hiện cả ba, lưu tên và ý nghĩa riêng. Không lấy chênh lệch giữa giá niêm yết hiện tại và giá đã chốt để suy ra khoản giảm của giao dịch lịch sử.

### 2.2. Giảm giá khác với phương thức thanh toán

Một mã khuyến mãi làm giảm nghĩa vụ thanh toán có thể được ghi vào thành phần giảm giá. Một thẻ quà tặng được dùng như phương tiện thanh toán lại có thể chỉ làm thay đổi nguồn tiền thu, không làm giảm giá hàng. Điểm thưởng cũng cần được quyết định rõ đang là ưu đãi hay phương tiện thanh toán trong sản phẩm cụ thể.

Ví dụ: đơn phải trả 500.000 đồng; khách dùng thẻ quà tặng 100.000 đồng và thẻ ngân hàng 400.000 đồng. Nếu thẻ quà tặng là phương tiện thanh toán, tổng phải trả vẫn là 500.000 đồng. Không ghi thêm giảm giá 100.000 đồng rồi lại thu đủ 500.000 đồng từ hai nguồn.

Tương tự, trợ giá vận chuyển do sàn hoặc nhà bán chịu không tự động là phí khách phải trả. Có thể cần lưu riêng phần phí gốc, bên tài trợ và phần khách chịu để giải thích quyền lợi, nhưng chỉ phần khách chịu mới đi vào F của mô hình đang trình bày.

### 2.3. Cần phân biệt bốn tổng tiền

| Tổng tiền | Trả lời câu hỏi | Không được suy ra nhầm thành |
|---|---|---|
| Tổng phải trả đã chốt | Khách có nghĩa vụ trả bao nhiêu theo phiên bản đơn này? | Tiền đã thu thành công |
| Tổng đã thu | Các giao dịch thu tiền đã xác nhận là bao nhiêu? | Tổng có thể hoàn ngay lập tức |
| Tổng được duyệt hoàn | Chính sách và tình trạng hàng cho phép hoàn bao nhiêu? | Tiền đã về tài khoản khách |
| Tổng đã hoàn | Các giao dịch hoàn đã xác nhận là bao nhiêu? | Tổng tiền giảm giá ban đầu |

Đơn COD có thể có P lớn hơn 0 nhưng chưa thu tiền. Đơn trả một phần vẫn giữ lịch sử P ban đầu, đồng thời có khoản điều chỉnh hoặc khoản hoàn liên kết. Không đổi P thành “tiền còn giữ lại” chỉ để làm màn hình nhìn có vẻ khớp.

## 3. Chốt ranh giới ảnh chụp giá và thay đổi đơn

### 3.1. Từ giỏ hàng đến phiên bản đơn được xác nhận

Giỏ hàng là nơi giá và quyền dùng ưu đãi còn có thể được đánh giá lại. Đơn được xác nhận phải liên kết đến kết quả định giá cụ thể mà khách đã chấp nhận. Một luồng minh họa:

```mermaid
flowchart LR
    A[Giỏ hàng] --> B[Báo giá có phiên bản và hạn hiệu lực]
    B --> C[Kiểm tra lại điều kiện chốt đơn]
    C -->|Hợp lệ| D[Đơn xác nhận cùng ảnh chụp tiền]
    C -->|Đã thay đổi| E[Thông báo báo giá mới]
    D --> F[Thu tiền theo đúng phiên bản]
    D --> G[Tham chiếu giữ tồn theo SKU và số lượng]
    D --> H[Hủy hoặc trả một phần]
    H --> I[Bản ghi điều chỉnh và quyền hoàn]
```

Điểm kiểm tra lại cần được sản phẩm xác định: giá, hạn khuyến mãi, hạn mức mã giảm, địa chỉ liên quan đến phí và thuế, số lượng còn có thể giữ chỗ. Không có nghĩa mọi hệ thống phải triển khai một giao dịch kỹ thuật duy nhất cho tất cả thành phần; nghĩa vụ nghiệp vụ là không tạo một đơn “nửa báo giá cũ, nửa báo giá mới”.

Nếu hai khách cùng mua sản phẩm cuối, kết quả giữ tồn quyết định đơn nào có thể được xác nhận theo chính sách. Kết quả đó không cho phép âm thầm tăng đơn giá của khách còn lại hoặc tạo thêm một ảnh chụp tài chính khác dưới cùng mã đơn mà không có lịch sử. Nếu hệ thống đã thu tiền nhưng không giữ được tồn, cần luồng xử lý ngoại lệ và hoàn tương ứng, không xóa giao dịch để che chênh lệch.

### 3.2. Khi nào được tính lại?

| Tình huống | Cách xử lý dữ liệu cần thống nhất |
|---|---|
| Khách đổi số lượng khi còn ở giỏ hàng | Tính báo giá mới; chỉ kết quả mới được chấp nhận mới dùng để chốt |
| Khách đổi địa chỉ trước xác nhận | Xác định lại phí, thuế và điều kiện liên quan; thông báo thay đổi tiền |
| Đơn đã xác nhận, danh mục đổi giá | Không thay ảnh chụp dòng đã mua |
| Đơn đã xác nhận, thêm hoặc thay sản phẩm | Tạo phiên bản hoặc điều chỉnh được phê duyệt; bảo toàn dữ liệu trước đó |
| Hủy một phần do thiếu hàng | Tính khoản giảm nghĩa vụ/hoàn theo dòng và chính sách; không chạy lại toàn bộ giỏ hàng mặc định |
| Khách trả một phần sau giao | Dùng thành phần tiền lịch sử và chính sách hoàn; không coi như đặt một đơn mới |
| Lỗi tính giá được phát hiện sau thu tiền | Ghi nhận xử lý ngoại lệ được phép, dấu vết và thông báo cần thiết; không sửa lén lịch sử |

Nếu chính sách quy định việc hủy khiến ưu đãi cấp đơn không còn đủ điều kiện, phải mô tả cách điều chỉnh, giới hạn, thời điểm áp dụng và cách khách được biết. Đây là một quyết định nghiệp vụ riêng. Không tự thêm hành vi “thu hồi ưu đãi” chỉ vì hệ thống có thể chạy lại công thức hiện tại.

### 3.3. Khóa chống gửi lại phải giữ cả kết quả tiền

Cùng một yêu cầu đặt hàng hợp lệ được gửi lại do mất mạng phải trả về cùng kết quả nghiệp vụ đã tạo, bao gồm mã đơn và phiên bản tài chính, không phát sinh thêm một lần dùng mã giảm hay một đơn hàng thứ hai. Nếu khách chủ động chấp nhận báo giá mới, cần phân biệt đó là thao tác mới, không ép vào khóa của thao tác cũ.

Cũng cần nhận diện xung đột: cùng khóa yêu cầu nhưng khác SKU, số lượng hoặc báo giá không được im lặng trả về thành công cho một nội dung khác. Cách báo lỗi và khả năng gửi lại có thể khác nhau giữa sản phẩm, nhưng điều kiện “một thao tác không tạo hai nghĩa vụ thanh toán” phải rõ.

## 4. Một hợp đồng dữ liệu tài chính tối thiểu

Không bắt buộc mọi hệ thống dùng đúng tên field dưới đây. Điều quan trọng là người phân tích mô tả được nguồn, đơn vị, thời điểm chốt và quan hệ đối soát của mỗi dữ kiện.

### 4.1. Cấp đầu đơn

| Nhóm dữ liệu | Nội dung cần có | Vì sao cần |
|---|---|---|
| Nhận diện | Mã đơn, phiên bản tài chính, mã báo giá được chấp nhận | Biết khoản tiền thuộc thỏa thuận nào |
| Tiền tệ | Mã tiền tệ, đơn vị lưu nhỏ nhất, quy tắc làm tròn | Không cộng nhầm đồng với xu hoặc nhiều tiền tệ |
| Tổng đối soát | Tiền trước giảm, tổng giảm, tiền hàng sau giảm, thuế, phí, phải trả | So khớp với tổng các dòng |
| Quy tắc | Phiên bản chính sách giá/ưu đãi/phí, cách tính giá có hay chưa thuế | Giải thích lại kết quả mà không phụ thuộc cấu hình hiện tại |
| Thời điểm | Thời điểm định giá, xác nhận và hiệu lực liên quan | Phân biệt báo giá hết hạn và đơn đã chốt |
| Thanh toán | Tham chiếu giao dịch, trạng thái thu, tổng thu và tổng hoàn | Tách nghĩa vụ tiền khỏi dòng tiền thực tế |

### 4.2. Cấp dòng đơn hàng

| Nhóm dữ liệu | Trường hoặc cấu trúc minh họa | Yêu cầu nghiệp vụ |
|---|---|---|
| Nhận diện dòng | order_line_id ổn định, SKU/biến thể, số thứ tự | Không dùng vị trí mảng hiện tại làm danh tính |
| Số lượng và đơn vị | quantity, quantity_unit | Phân biệt cái, bộ, kg; không mặc định mọi số lượng đều là số nguyên |
| Giá chốt | unit_price, base_amount, tax_inclusion_mode | Biết đơn giá tính trước hay sau thuế và trước hay sau giảm |
| Thành phần giảm | discount_components[] | Có nguồn ưu đãi, tiền giảm, thứ tự/nhóm áp dụng, bên tài trợ nếu cần |
| Thành phần thuế | tax_components[] | Có căn cứ tính, thuế suất hoặc loại thuế, tiền thuế, quy tắc làm tròn |
| Thành phần phí | fee_components[] | Phân biệt phí trực tiếp của dòng và phần phí cấp đơn phân bổ |
| Kết quả | net_merchandise_amount, tax_total, fee_total, payable_amount | Giá trị đã chốt và có thể đối soát |
| Dấu vết phân bổ | allocation_group_id, nguồn, trọng số, quy tắc, phần dư | Giải thích vì sao dòng nhận khoản giảm/phí đó |
| Quyền hoàn | Tham chiếu chính sách áp dụng và các phân vùng số lượng/tiền khi cần | Tránh hoàn vượt thành phần còn được phép |

Ảnh chụp không đồng nghĩa với lưu mọi nội dung của danh mục hoặc mọi dữ liệu cá nhân. Với chủ đề này, chỉ lưu dữ kiện cần để giải thích và thực hiện nghĩa vụ tiền. Quyền đọc dữ liệu tài chính, địa chỉ tính phí hay thông tin thanh toán phải phù hợp với vai trò và mục đích nghiệp vụ.

### 4.3. Ví dụ một dòng đã chốt

Ví dụ dưới đây dùng chuỗi số nguyên cho giá trị tiền để thể hiện rõ không dùng số thực dấu phẩy động cho phép tính tiền. Đây là dạng hợp đồng minh họa, không phải định dạng API bắt buộc.

```json
{
  "order_id": "DH-2026-0184",
  "financial_version": 1,
  "order_line_id": "L-A",
  "sku": "AO-XANH-M",
  "currency": "VND",
  "minor_unit_scale": 0,
  "quantity": 2,
  "quantity_unit": "cai",
  "tax_inclusion_mode": "EXCLUSIVE",
  "unit_price": "250000",
  "base_amount": "500000",
  "discount_components": [
    {"source": "PRODUCT", "amount": "50000"},
    {"source": "ORDER_COUPON", "allocation_group_id": "D-60K", "amount": "36000"}
  ],
  "net_merchandise_amount": "414000",
  "tax_components": [
    {"basis_amount": "414000", "illustrative_rate": "0.08", "amount": "33120"}
  ],
  "fee_components": [
    {"type": "SHIPPING_CUSTOMER_SHARE", "allocation_group_id": "F-SHIP", "amount": "18000"},
    {"type": "SERVICE_CUSTOMER_SHARE", "allocation_group_id": "F-SERVICE", "amount": "3600"}
  ],
  "payable_amount": "468720",
  "pricing_policy_version": "POLICY-DEMO-1"
}
```

Nếu có thể truy vết trực tiếp đến mã chương trình cụ thể và căn cứ chấp nhận ưu đãi, cấu trúc thành phần giảm nên giữ các tham chiếu đó. Một mã văn bản “SALE” không đủ để giải thích khi cùng mã được tái sử dụng ở chiến dịch khác.

Các tổng có thể được lưu cùng thành phần để phục vụ đọc nhanh, nhưng phải có một nguồn sự thật và kiểm tra nhất quán. Không để mỗi kênh tự tính ra một payable_amount riêng từ các field không còn cùng phiên bản.

## 5. Công thức và bất biến phải được kiểm soát

Với mô hình giá chưa thuế, phí đã được thể hiện theo cách không cộng thuế lần thứ hai:

```text
B_i = quantity_i × unit_price_i
D_i = tổng các thành phần giảm giá thuộc dòng i
N_i = B_i − D_i
T_i = tổng các thành phần thuế thuộc dòng i
F_i = tổng các thành phần phí khách chịu thuộc dòng i
P_i = N_i + T_i + F_i

Tổng phải trả của đơn = tổng P_i
Tổng giảm cấp đơn đã dùng = tổng phần giảm cấp đơn phân bổ cho các dòng
Tổng từng loại phí cấp đơn khách chịu = tổng phần phí đó phân bổ cho các dòng
```

Nếu phí có thuế riêng, cần chọn cấu trúc nhất quán. Chẳng hạn F lưu phần phí trước thuế và T bao gồm cả thuế phí, hoặc F lưu phí đã gồm thuế và T chỉ chứa thuế tiền hàng. Không vừa cộng phí đã gồm thuế vào F, vừa cộng lại cùng tiền thuế đó vào T.

Các bất biến cần viết thành điều kiện chấp nhận:

1. Mọi số tiền được cộng trong cùng một tổng đều cùng tiền tệ và đơn vị lưu.
2. Thành tiền trước giảm tương ứng đúng đơn giá, số lượng và quy tắc lượng của dòng đã chốt.
3. Trong mô hình giảm giá thông thường, tổng giảm không làm tiền hàng sau giảm âm. Nếu có tín dụng thương mại khác, phải mô hình riêng thay vì ẩn số âm vào tiền hàng.
4. Tổng các thành phần giảm bằng tổng giảm của dòng; không cộng trùng phần giảm cấp đơn ở đầu đơn lần nữa.
5. Tổng các thành phần thuế, phí và phải trả khớp cả chiều dòng lẫn chiều đơn.
6. Tiền khách chịu khác với tiền nhà bán hoặc sàn tài trợ; chỉ cộng đúng phần vào nghĩa vụ của khách.
7. Phiên bản chốt tiền dùng để yêu cầu thu tiền phải khớp phiên bản đã được khách chấp nhận.
8. Cộng các khoản hoàn đã xác nhận và khoản đang được giữ quyền hoàn không được vượt trần thành phần còn được hoàn.
9. Chạy lại thao tác đã xử lý không tạo thêm phân bổ, nghĩa vụ thu hoặc quyền hoàn.
10. Dữ liệu lịch sử vẫn giải thích được khi cấu hình giá hoặc chương trình đã đổi.

“Đối soát được” không chỉ là tổng cuối cùng đúng. Một đơn có thể đúng tổng nhưng sai thành phần: giảm giá thừa 10.000 đồng và phí thừa 10.000 đồng vẫn cho cùng P. Sai lệch này sẽ lộ khi hoàn tiền hoặc giải thích cho khách, nên phải đối soát cả cấu phần.

## 6. Phân bổ ưu đãi và phí từ cấp đơn xuống dòng

### 6.1. Quyết định tập dòng đủ điều kiện trước

Không mặc định mã giảm cho cả đơn áp dụng cho mọi dòng. Ví dụ mã chỉ áp dụng hàng thời trang thì dòng thẻ quà tặng hoặc dòng của nhà bán khác có thể không đủ điều kiện. Phân bổ phải bắt đầu bằng tập dòng hợp lệ đã được xác định và lưu bằng chứng cần thiết.

Những câu hỏi cần chốt:

- Giảm trước hay sau khuyến mãi sản phẩm? Có cho cộng dồn không?
- Trọng số phân bổ là tiền hàng trước giảm, sau giảm sản phẩm, số lượng hay một cơ sở khác?
- Ngưỡng mua được tính bằng tiền trước hay sau giảm, có tính phí và thuế không?
- Có trần giảm cho từng dòng hoặc từng nhóm hàng không?
- Dòng quà tặng bằng 0, dòng bị loại trừ và dòng miễn phí vận chuyển được xử lý thế nào?
- Phí vận chuyển có gắn trực tiếp với kiện giao/nhà bán, hay được phân bổ theo chính sách giải thích tiền của đơn?

Một phép chia tỷ lệ đẹp về toán học không thay thế được các quyết định này. Với vận chuyển nhiều nhà bán, có thể cần phân bổ trong từng nhóm phí trước, không lấy phí của nhà bán A chia cho dòng của nhà bán B nếu chính sách không cho phép.

### 6.2. Xử lý phần dư bằng quy tắc ổn định

Giả sử khoản giảm D cần chia theo trọng số w_i đã hợp lệ, tất cả trọng số không âm:

```text
phần lý thuyết_i = D × w_i / tổng w
phần nền_i = lấy phần nguyên xuống của phần lý thuyết_i
phần dư cần chia = D − tổng phần nền_i
```

Cấp thêm từng đơn vị tiền nhỏ nhất cho dòng có phần lẻ lớn hơn; nếu bằng nhau, dùng khóa ổn định đã công bố, ví dụ order_line_id theo thứ tự được chốt. Không dựa vào thứ tự trả về ngẫu nhiên của truy vấn.

Ví dụ giảm 10.001 đồng cho ba dòng A, B, C với trọng số 100.000; 100.000; 50.000:

| Dòng | Phần lý thuyết | Phần nền | Nhận phần dư | Tiền giảm cuối |
|---|---:|---:|---:|---:|
| A | 4.000,4 | 4.000 | 1 | 4.001 |
| B | 4.000,4 | 4.000 | 0 | 4.000 |
| C | 2.000,2 | 2.000 | 0 | 2.000 |
| Tổng | 10.001 | 10.000 | 1 | 10.001 |

A và B hòa phần lẻ, nên khóa ổn định A trước B quyết định đồng cuối cùng. Khi mở lại đơn, đổi thứ tự hiển thị dòng không được chuyển đồng đó từ A sang B.

Nếu có trần từng dòng, cần phân bổ trong sức chứa còn lại và xử lý phần vượt theo quy tắc đã chốt, chẳng hạn loại dòng chạm trần rồi phân bổ lại phần còn lại cho nhóm còn đủ điều kiện. Không làm tiền hàng âm để ép tổng khớp. Nếu tổng trọng số bằng 0 hoặc không đủ sức chứa cho khoản giảm, phải xử lý theo chính sách như từ chối ưu đãi hoặc giới hạn mức áp dụng; không chia cho 0 và không tự bịa trọng số.

### 6.3. Phân bổ để giải thích tiền khác với quyền được hoàn

Một dòng nhận 18.000 đồng phí vận chuyển không có nghĩa trả dòng đó chắc chắn được hoàn 18.000 đồng. Phân bổ trả lời “phần phí nào được gắn vào dòng để đối soát”. Chính sách hoàn trả trả lời “trong sự kiện này, phần nào còn được hoàn”.

Nên tách loại thành phần, số tiền được phân bổ ban đầu, căn cứ hoàn và số tiền đã/đang được hoàn. Không dùng một cờ “refundable=true” áp dụng vĩnh viễn cho mọi tình huống. Phí có thể được hoàn khi người bán hủy trước giao nhưng không hoàn khi khách trả một phần sau giao; đây là hai nhánh chính sách khác nhau.

## 7. Ví dụ hoàn chỉnh: hai dòng, một mã giảm và hai loại phí

### 7.1. Dữ kiện đã chốt

Đơn minh họa có hai dòng:

- A: hai áo, đơn giá chưa thuế 250.000 đồng; giảm sản phẩm tổng cộng 50.000 đồng.
- B: một túi, đơn giá chưa thuế 300.000 đồng; không có giảm sản phẩm.
- Mã giảm cấp đơn: 60.000 đồng, cả hai dòng đủ điều kiện; chia theo tiền hàng sau giảm sản phẩm.
- Thuế minh họa: 8% tính trên tiền hàng sau tất cả các khoản giảm. Không suy ra đây là thuế suất thực tế của hai loại sản phẩm.
- Khách chịu phí vận chuyển 30.000 đồng và phí dịch vụ 6.000 đồng. Trong ca này đây là số phí cuối cùng, không cộng thêm thuế phí; cả hai loại phí được phân bổ theo cùng tỷ lệ 60:40.
- Không có thẻ quà tặng, điểm thưởng hoặc phí khác.

Sau giảm sản phẩm, trọng số A:B là 450.000:300.000 = 60:40. Vì vậy phần mã giảm là 36.000 đồng cho A, 24.000 đồng cho B. Không dùng tỷ lệ 500.000:300.000 trước giảm sản phẩm vì đó không phải chính sách đã nêu.

### 7.2. Bảng tiền theo dòng

| Thành phần, đồng | Dòng A | Dòng B | Tổng đơn |
|---|---:|---:|---:|
| Số lượng | 2 | 1 | Không cộng thành số tiền |
| Đơn giá trước giảm, chưa thuế | 250.000 | 300.000 | Không cộng thành tổng đơn giá |
| Thành tiền trước giảm B | 500.000 | 300.000 | 800.000 |
| Giảm sản phẩm | 50.000 | 0 | 50.000 |
| Giảm cấp đơn được phân bổ | 36.000 | 24.000 | 60.000 |
| Tiền hàng sau giảm N | 414.000 | 276.000 | 690.000 |
| Thuế T | 33.120 | 22.080 | 55.200 |
| Phí vận chuyển khách chịu | 18.000 | 12.000 | 30.000 |
| Phí dịch vụ khách chịu | 3.600 | 2.400 | 6.000 |
| Phải trả P | 468.720 | 312.480 | 781.200 |

Kiểm tra hai chiều:

```text
Dòng A: 500.000 − 50.000 − 36.000 + 33.120 + 18.000 + 3.600 = 468.720
Dòng B: 300.000 − 0 − 24.000 + 22.080 + 12.000 + 2.400 = 312.480
Đầu đơn: 800.000 − 110.000 + 55.200 + 36.000 = 781.200
Tổng dòng: 468.720 + 312.480 = 781.200
```

Hai lỗi dễ xảy ra: cộng tiếp khoản giảm 60.000 đồng ở đầu đơn sau khi đã trừ trên dòng, hoặc cộng tiếp phí 36.000 đồng sau khi đã đưa phí vào P từng dòng. Cả hai đều là tính hai lần cùng một thành phần.

### 7.3. Khách trả một áo sau khi đã nhận đủ đơn

Giả định riêng cho sự kiện trả hàng này:

- Khách đã thanh toán đủ 781.200 đồng.
- Hai áo A giống nhau về giá và thành phần tiền, không có phần dư khi chia đôi.
- Chính sách ca học cho hoàn tiền hàng sau giảm và thuế tương ứng; không hoàn phí vận chuyển, không hoàn phí dịch vụ khi khách trả một phần sau giao.
- Không thu hồi mã giảm của những sản phẩm khách giữ lại, không có bồi thường hoặc khoản khấu trừ khác.

Một áo có tiền hàng sau giảm 207.000 đồng và thuế 16.560 đồng. Số được duyệt hoàn là **223.560 đồng**, không phải 250.000 đồng, 234.360 đồng hay một nửa tổng đơn.

| Chỉ tiêu sau khi hoàn thành công | Số tiền, đồng |
|---|---:|
| Phải trả lịch sử ban đầu | 781.200 |
| Đã thu | 781.200 |
| Đã hoàn | 223.560 |
| Tiền thực thu còn lại | 557.640 |
| Phần giữ lại thuộc dòng A | 245.160 |
| Phần giữ lại thuộc dòng B | 312.480 |

Phần còn lại của A bằng 468.720 − 223.560 = 245.160 đồng. Nó gồm tiền hàng và thuế của một áo khách giữ, cộng toàn bộ phí ban đầu thuộc A vì chính sách ca này không hoàn phí. Không sửa P lịch sử của A từ 468.720 thành 245.160. Hai số trả lời hai câu hỏi khác nhau.

Nếu hoàn mới được duyệt nhưng chưa có xác nhận hoàn thành công, không ghi “đã hoàn 223.560 đồng”. Cần trạng thái và số tiền đang xử lý riêng, đồng thời giữ quyền hoàn để hai nhân viên không cùng duyệt hoàn vượt trần.

### 7.4. Sản phẩm đầu ra: hồ sơ tiền và bảng chuyển trạng thái

Gắn ca trên với mã đơn DH-2026-0184, phiên bản tài chính 1, báo giá BG-184 và khóa đặt hàng K-184. Dòng A có định danh L-A, dòng B là L-B; tất cả số tiền là VND nguyên đồng. Đây là hồ sơ nghiệp vụ minh họa để BA và người kiểm thử đối chiếu, không phải quy định tên field của một nền tảng cụ thể.

**Bộ quy tắc đã chốt:** (R1) chỉ xác nhận khi báo giá được khách chấp nhận còn hợp lệ và giữ đủ số lượng; (R2) khóa K-184 nhận diện duy nhất nội dung đặt hàng và kết quả phiên bản 1; (R3) mã D-60K phân bổ 36.000/24.000, phí vận chuyển 18.000/12.000, phí dịch vụ 3.600/2.400 theo A/B; (R4) trả một áo sau giao được hoàn tiền hàng sau giảm và thuế, không hoàn phí, không thu hồi ưu đãi của hàng giữ lại; (R5) khoản đang giữ quyền hoàn và khoản đã hoàn cùng tiêu thụ trần của đúng phần lượng, không được tính trùng một khoản khi chuyển từ đang xử lý sang thành công.

| Bước và đầu vào | Bản ghi/kết quả đầu ra phải có | Kiểm chứng tiền và quyền lợi |
|---|---|---|
| 1. Khách chấp nhận BG-184; giữ đủ hai áo và một túi | DH-2026-0184 phiên bản 1; L-A/L-B cùng ảnh chụp mục 7.2; tham chiếu giữ tồn theo SKU và số lượng | P của A/B là 468.720/312.480; tổng 781.200; chưa có xác nhận thu thì đã thu bằng 0 |
| 2. Khách gửi lại đúng K-184 do mất phản hồi | Trả lại cùng mã đơn, cùng phiên bản và cùng ảnh chụp; không tạo đơn/giảm giá nguồn mới | Vẫn chỉ một nghĩa vụ 781.200, không phải hai nghĩa vụ |
| 3. Xác nhận thu TX-184 thành công và giao đủ hàng | Tham chiếu TX-184 thuộc đơn và phiên bản 1; tổng đã thu 781.200; trạng thái giao theo dòng | P lịch sử không đổi; số lượng đã giao cho A/B là 2/1 |
| 4. Chấp nhận trả một áo L-A; duyệt RF-184 | Quyền hoàn RF-184 liên kết L-A, phiên bản 1, một phần lượng, tiền hàng 207.000, thuế 16.560, phí 0; trạng thái đang xử lý | Giữ quyền 223.560; tổng đã hoàn vẫn 0 khi chưa có xác nhận thành công |
| 5. Xác nhận giao dịch hoàn của RF-184 thành công | RF-184 chuyển thành công; giải phóng phần giữ quyền tương ứng khi ghi vào đã hoàn, không mở lại quyền hoàn phần lượng đó | Đã hoàn 223.560; tiền thực thu còn 557.640; P gốc A vẫn 468.720 |
| 6. Xác nhận hoàn bước 5 được gửi lặp | Nhận diện cùng giao dịch và trả kết quả đã xử lý, không ghi thêm hoàn | Đã hoàn vẫn 223.560; không biến thành 447.120 |

**Nhánh biên phải nghiệm thu:** Given RF-184 đang giữ quyền hoàn cho chính một áo đã chọn, When một nhân viên khác xin hoàn lại cùng phần lượng đó với mã yêu cầu mới, Then hệ thống từ chối chồng lấn hoặc trả kết quả xử lý đang có theo quy tắc sản phẩm; không mở thêm quyền 223.560 cho cùng phần lượng. Quyền hoàn của áo còn lại là đối tượng khác và chỉ được xét khi chính áo đó đủ điều kiện; không được nhầm với yêu cầu lặp.

Một biên khác nằm trước bước 1: nếu không giữ được chiếc túi cuối, không ghi nhận đơn xác nhận như đã giữ đủ. Sản phẩm phải chọn luồng từ chối hoặc báo giá mới cho phương án thiếu dòng và xin khách chấp nhận; không giữ nguyên K-184 rồi âm thầm đổi nội dung đơn. Nếu đã có thu tiền vì một ngoại lệ vận hành, liên kết giao dịch đó để xử lý nghĩa vụ/hoàn, không xóa lịch sử thu.

### 7.5. Vì sao chọn thiết kế này?

1. **Giữ ảnh chụp thay vì hỏi lại danh mục:** đơn giá 250.000 và 300.000 cùng các phân bổ đã chốt giải thích được giao dịch dù ngày hôm sau đổi giá hoặc kết thúc chiến dịch.
2. **Đối soát từng cấu phần, không chỉ P:** bảng 7.2 phát hiện được giảm giá và phí cùng sai nhưng bù nhau ở tổng; cũng cung cấp đúng căn cứ hoàn 207.000 tiền hàng và 16.560 thuế cho một áo.
3. **Tách phân bổ khỏi quyền hoàn:** L-A mang phí 21.600 nhưng RF-184 có phí hoàn bằng 0 theo nhánh sau giao; vì thế không hoàn nhầm 234.360 là nửa P của A.
4. **Tách phiên bản nghĩa vụ khỏi dòng tiền và giữ quyền:** khóa đặt hàng bảo vệ một nghĩa vụ; mã giao dịch hoàn bảo vệ một lần ghi tiền; phạm vi lượng và thành phần bảo vệ trần quyền lợi. Chỉ dùng một trong ba không ngăn được mọi kiểu gửi lại hoặc xử lý đồng thời.

## 8. Thuế, phí và làm tròn: những điểm phải ghi rõ

### 8.1. Giá đã gồm thuế không dùng lại công thức giá chưa thuế

Khi giá đã gồm thuế, cần tách phần trước thuế và phần thuế theo quy tắc áp dụng. Không lấy giá đã gồm thuế rồi nhân thêm thuế suất để tăng P lần nữa.

Ví dụ thuần toán học: một dòng sau giảm có giá đã gồm thuế 108.000 đồng với tỷ lệ minh họa 8%. Nếu không có vấn đề làm tròn, phần trước thuế là 100.000 đồng và thuế là 8.000 đồng. Tổng khách phải trả cho tiền hàng vẫn là 108.000 đồng, chưa xét phí. Không phải 116.640 đồng.

Căn cứ tính thuế sau ưu đãi, cách xử lý tiền nhà bán/sàn tài trợ, thuế của phí và chứng từ điều chỉnh cần được xác nhận với chính sách tài chính và yêu cầu áp dụng của doanh nghiệp. Bài học không mặc định một quy tắc pháp lý chung. Dữ liệu phải đủ chứa quy tắc đã được xác nhận thay vì mã hóa một giả định vào tên field.

### 8.2. Xác định cấp làm tròn

Cùng một tỷ lệ thuế, làm tròn từng đơn vị, từng dòng hay tổng nhóm thuế có thể cho kết quả khác nhau. Đặc tả phải nêu rõ:

- Độ chính xác trung gian của phép tính và đơn vị tiền nhỏ nhất khi chốt.
- Phương pháp làm tròn, gồm cách xử lý giá trị đúng nửa đơn vị.
- Cấp tính và chốt: đơn vị, dòng, nhóm thuế hay chứng từ.
- Nếu chốt ở nhóm rồi phân bổ về dòng, cách xử lý phần dư và khóa phá hòa.
- Với tiền hoàn hoặc điều chỉnh âm, quy tắc có tương thích với dữ liệu gốc hay không.

Không dùng lệnh làm tròn mặc định của ngôn ngữ lập trình làm chính sách nghiệp vụ. Cũng không tạo “phí chênh lệch” không có căn cứ chỉ để ép tổng tiền khớp. Nếu doanh nghiệp thực sự có điều chỉnh làm tròn ở đầu đơn, phải có thành phần được đặt tên, nguồn và cách phân bổ hoặc cách thể hiện riêng được chấp nhận.

Các nhóm có thuế suất hoặc căn cứ khác nhau cần được tính trong đúng nhóm. Phân bổ tổng thuế của cả đơn theo tỷ lệ tiền hàng có thể chuyển thuế từ hàng chịu thuế sang hàng không chịu cùng mức thuế, dù tổng đơn vẫn không đổi.

### 8.3. Không đánh mất tiền lẻ khi hiển thị

Dữ liệu lưu và dữ liệu hiển thị phải được phân biệt. Giao diện có thể rút gọn “781,2 nghìn”, nhưng thanh toán, đối soát và hoàn tiền phải dùng 781.200 đồng đã chốt. Một số tiền định dạng theo locale không phải giá trị số đáng tin cậy để gửi sang cổng thanh toán.

Nếu hệ thống phục vụ nhiều tiền tệ, không giả định tiền nào cũng có hai chữ số thập phân. Một đơn hoặc một nhóm tổng cần ranh giới tiền tệ rõ ràng. Chuyển đổi ngoại tệ, nếu có, phải có số tiền gốc, số tiền thanh toán, tỷ giá/chính sách và chênh lệch được giải thích; không trộn vào ví dụ một tiền tệ rồi coi tổng tự khớp.

## 9. Chia dòng có nhiều đơn vị để hỗ trợ hủy và hoàn một phần

### 9.1. Không chia độc lập mọi tổng bằng một phép làm tròn

Với q đơn vị giống nhau, tiền giảm hoặc phí có thể không chia hết cho q. Nếu chia và làm tròn độc lập đơn giá sau giảm, thuế, phí và P, tổng các phần có thể không còn khớp hoặc một đơn vị có các thành phần không cộng ra P của nó.

Cách tiếp cận cần chốt là phân chia các **thành phần gốc** theo quy tắc ổn định, rồi suy ra tiền hàng sau giảm và phải trả cho mỗi phần. Tổng các phần của từng thành phần phải khớp dòng. Khi cần xử lý trả hàng, lưu phân vùng đã chốt hoặc lưu đủ dữ kiện và phiên bản thuật toán để tái tạo đúng cùng phân vùng.

“Đơn vị số 1” có thể là một vị trí phân bổ logic khi hàng đồng nhất, không nhất thiết là mã seri vật lý. Nếu sản phẩm có seri hoặc từng đơn vị có giá/điều kiện khác nhau, cần liên kết đúng đơn vị thực tế hoặc tách dòng phù hợp. Với hàng cân đo hoặc số lượng thập phân, thay đơn vị “cái” bằng phân vùng lượng được nghiệp vụ cho phép; không tự làm tròn 0,5 kg thành một sản phẩm.

### 9.2. Ví dụ phần dư ở cấp đơn vị

Một dòng gồm ba đơn vị, mỗi đơn vị có giá trước giảm 33.334 đồng. Tổng trước giảm là 100.002 đồng. Giảm giá cả dòng 10.001 đồng, chia đều theo trọng số và trao phần dư cho vị trí trước. Thuế minh họa 10% trên tiền hàng sau giảm được chốt ở cấp dòng, làm tròn đến đồng gần nhất; trong ví dụ thuế 9.000,1 làm tròn thành 9.000 đồng. Phí khách chịu là 1.000 đồng, không tính thêm thuế phí.

| Thành phần, đồng | Đơn vị 1 | Đơn vị 2 | Đơn vị 3 | Tổng dòng |
|---|---:|---:|---:|---:|
| Trước giảm | 33.334 | 33.334 | 33.334 | 100.002 |
| Giảm giá | 3.334 | 3.334 | 3.333 | 10.001 |
| Tiền hàng sau giảm | 30.000 | 30.000 | 30.001 | 90.001 |
| Thuế được phân bổ | 3.000 | 3.000 | 3.000 | 9.000 |
| Phí được phân bổ | 334 | 333 | 333 | 1.000 |
| Phải trả | 33.334 | 33.333 | 33.334 | 100.001 |

Không thể lấy P/q rồi làm tròn giống nhau cho cả ba đơn vị mà giữ được mọi hàng của bảng. Thứ tự hoàn cũng không được làm thuật toán chia lại phần dư trên số lượng còn lại, vì như vậy một đơn vị có thể đổi giá sau lần trả trước.

### 9.3. Theo dõi phần còn được hoàn, không chỉ số lượng đã trả

Một yêu cầu hoàn nên liên kết đến dòng, phạm vi lượng được chấp nhận và các thành phần tiền được hoàn. Cần kiểm soát ít nhất:

- Lượng đã hủy, đang được xử lý trả và đã trả có được chồng lấn không?
- Thành phần nào của các phần đó đã hoàn thành công hoặc đang giữ quyền hoàn?
- Giao dịch hoàn thất bại được thử lại theo cùng quyền hoàn hay tạo một yêu cầu mới?
- Khi có nhiều nguồn thanh toán, tiền hoàn sẽ về nguồn nào và trần của từng nguồn ra sao?

Tiền được hoàn theo thành phần chưa đủ để bảo đảm đã có tiền thu để hoàn. Ngược lại, có tiền thu chưa đủ để cho phép hoàn mọi thành phần. Cần đồng thời thỏa quyền hoàn nghiệp vụ và khả năng hoàn từ các giao dịch thu hợp lệ. Với đơn chưa thu, hủy đơn có thể là giảm nghĩa vụ hoặc giải tỏa ủy quyền, không nhất thiết tạo giao dịch hoàn tiền.

## 10. Luồng đối soát và xử lý bất thường

### 10.1. Ba phép đối soát khác nhau

**Đối soát cấu trúc tiền:** thành phần cộng ra dòng; dòng cộng ra đơn; phân bổ khớp khoản nguồn. Phép đối soát này chạy trước khi dùng phiên bản tiền để thu hoặc công bố cho khách.

**Đối soát nghĩa vụ với dòng tiền:** số cần thu, số đã thu, số được giảm nghĩa vụ, số được duyệt hoàn và số thực hoàn có trạng thái riêng. Ví dụ thanh toán hai lần cho một đơn là ngoại lệ thu tiền, không phải tăng P lịch sử để làm hai bên bằng nhau.

**Đối soát quyền lợi sau biến động:** số lượng giữ lại, hủy hoặc trả liên kết đúng phần tiền tương ứng. Một kiện đã giao không có nghĩa mọi dòng đã giao, và một lần hoàn thành công không có nghĩa toàn bộ đơn đã được hoàn.

### 10.2. Màn hình vận hành cần thấy gì?

Nhân viên xử lý nên thấy được tiền gốc của dòng, ưu đãi đã phân bổ, thuế/phí, các điều chỉnh và số còn được phép hoàn theo sự kiện đang xử lý. Không chỉ hiển thị một con số “còn lại” mà không giải thích đó là còn phải thu, còn giữ lại sau hoàn hay còn có thể hoàn.

Thông báo cho khách có thể giản lược tên kỹ thuật nhưng vẫn cần phân biệt tiền hàng, giảm giá, phí và tiền hoàn dự kiến. Đừng hiển thị “hoàn toàn bộ giá sản phẩm” trong khi quy tắc thực tế trừ phần ưu đãi đã dùng. Nội dung hiển thị phải phản ánh đúng dữ liệu đã chốt.

Khi phát hiện tổng dòng không khớp tổng đơn, cần chặn bước tài chính có rủi ro theo quy trình và đưa vào xử lý ngoại lệ có dấu vết. Không cho nhân viên sửa tùy ý một tổng để bỏ cảnh báo trong khi các thành phần vẫn sai. Nếu cần điều chỉnh hợp lệ, lưu căn cứ, người thực hiện, thời điểm và liên kết về phiên bản cũ.

### 10.3. Sự kiện và báo cáo cũng phải biết phiên bản

Các hệ thống kho, thanh toán, chăm sóc khách hàng hoặc báo cáo có thể nhận sự kiện không đồng thời. Mỗi sự kiện tiền cần xác định đơn, dòng và phiên bản liên quan; sự kiện hoàn cần có nhận diện thao tác ổn định để xử lý lặp an toàn.

Không để một sự kiện giá cũ đến muộn ghi đè ảnh chụp mới đã được chấp nhận. Cũng không gửi toàn bộ dữ liệu nhạy cảm chỉ để các bên tính lại cùng một tổng. Có thể chia sẻ đúng thành phần cần thiết cùng tham chiếu, phiên bản và trạng thái để bên nhận hiểu dữ liệu đang nói về nghĩa vụ gốc hay điều chỉnh.

## 11. Tiêu chí nghiệm thu theo hành vi nghiệp vụ

Bảng dưới đây dùng để chuyển quyết định dữ liệu thành ca kiểm thử có kết quả quan sát được. Các ca thuế/phí đều phải dùng chính sách đã được xác nhận cho hệ thống thực tế; các số trong bài chỉ là dữ kiện học tập.

| Mã | Điều kiện hoặc thao tác | Kết quả phải quan sát được |
|---|---|---|
| AC01 | Chốt đơn ví dụ hai dòng ở mục 7 | A = 468.720, B = 312.480, tổng = 781.200; từng thành phần khớp |
| AC02 | Tăng giá danh mục sau khi đơn đã xác nhận | Đơn giá và các khoản tiền lịch sử không đổi |
| AC03 | Thay đổi chương trình mã giảm sau xác nhận | Phần 36.000/24.000 và dấu vết phiên bản cũ vẫn được giữ |
| AC04 | Một dòng không đủ điều kiện mã giảm | Dòng đó không nhận phân bổ; các dòng còn lại tuân theo chính sách đã chốt |
| AC05 | Chia 10.001 đồng theo trọng số 100.000:100.000:50.000 | Kết quả 4.001:4.000:2.000 theo khóa phá hòa A trước B |
| AC06 | Đổi thứ tự hiển thị dòng của AC05 | Không đổi phân bổ lịch sử |
| AC07 | Khoản giảm vượt tổng sức chứa hợp lệ | Không có tiền hàng âm; xử lý từ chối/giới hạn theo chính sách, không tự chia bừa |
| AC08 | Phí đã phân bổ vào P từng dòng | Tổng đơn không cộng phí nguồn lần thứ hai |
| AC09 | Giá 108.000 đã gồm thuế minh họa 8% | Phần tiền hàng gồm thuế vẫn 108.000, không tăng thêm 8% |
| AC10 | Hai dòng thuộc hai nhóm thuế khác nhau | Không chuyển thuế giữa nhóm chỉ để khớp tổng |
| AC11 | Báo giá hết hạn trước khi chốt, giá đã thay đổi | Khách nhận kết quả báo giá mới/luồng từ chối đã định; không thu theo giá chưa được chấp nhận |
| AC12 | Cùng thao tác đặt hàng được gửi lại sau mất mạng | Một đơn, một phiên bản tiền, một lần ghi nhận sử dụng ưu đãi theo thao tác |
| AC13 | Cùng khóa thao tác nhưng nội dung số lượng khác | Nhận diện xung đột; không âm thầm coi là cùng một yêu cầu hợp lệ |
| AC14 | Hai người mua sản phẩm cuối | Không xác nhận quá số lượng giữ được; xử lý tiền của nhánh thất bại có dấu vết |
| AC15 | Khách trả một áo A trong mục 7, đủ điều kiện | Quyền hoàn là 223.560; không tự hoàn phí hoặc chạy lại ưu đãi của hàng giữ lại |
| AC16 | Khoản hoàn AC15 mới được duyệt, chưa xác nhận thành công | Không báo là tiền đã hoàn; giữ trần để tránh duyệt lặp |
| AC17 | Hai nhân viên cùng hoàn cùng phần lượng | Tối đa một quyền hoàn hợp lệ cho cùng thành phần; không vượt trần khi cộng đang xử lý |
| AC18 | Cổng thanh toán gửi lại xác nhận hoàn | Không tăng tổng đã hoàn lần thứ hai |
| AC19 | Hủy đơn chưa thu tiền | Không ghi một giao dịch hoàn thành công không có căn cứ thu; xử lý nghĩa vụ/ủy quyền đúng loại |
| AC20 | Dòng ba đơn vị ở mục 9 được trả qua nhiều lần | Giữ các phần dư gốc; tổng hoàn theo thành phần không vượt quyền hoàn |
| AC21 | Thanh toán bằng thẻ quà tặng được định nghĩa là phương tiện thanh toán | Không trừ lại giá trị đó như một mã giảm vào P |
| AC22 | Tiền hàng, giảm, thuế, phí có hai sai lệch bù nhau | Đối soát thành phần vẫn phát hiện sai, không chỉ so tổng cuối |
| AC23 | Nhận sự kiện phiên bản tài chính cũ đến muộn | Không ghi đè dữ liệu đã chốt của phiên bản mới |
| AC24 | Màn hình khách làm tròn hiển thị dạng rút gọn | Dữ liệu thu/hoàn vẫn dùng số tiền nguyên vẹn và đúng đơn vị |

## Lỗi thường gặp và cách sửa

| Lỗi | Dấu hiệu trong yêu cầu hoặc dữ liệu | Hệ quả thực tế | Hướng sửa đặc tả |
|---|---|---|---|
| Chỉ lưu mã SKU và tổng tiền | Mở đơn cũ phải hỏi bảng giá hiện tại | Giá danh mục thay đổi làm mất căn cứ giải thích tiền của giao dịch cũ | Lưu ảnh chụp giá và thành phần theo dòng |
| Gọi mọi thứ là “đơn giá” | Không biết giá có thuế hoặc đã giảm chưa | Các kênh có thể cộng thuế hoặc trừ giảm thêm vì hiểu khác cùng một field | Đặt tên theo ý nghĩa, cấp và thời điểm chốt |
| Lưu giảm cấp đơn mà không phân bổ | Hoàn một dòng phải chọn tỷ lệ tùy ý | Hai nhân viên có thể duyệt hai khoản hoàn khác nhau cho cùng một dòng | Chốt tập hợp lệ, trọng số, phần dư và dấu vết |
| Trừ ưu đãi hai lần | Tổng dòng đã giảm nhưng đầu đơn vẫn trừ mã | Nghĩa vụ thanh toán thấp hơn thỏa thuận đúng bằng khoản bị trừ lặp | Quy định rõ tổng đầu đơn là tổng đối soát, không phải thành phần cộng thêm |
| Chia thuế chung cho mọi dòng | Dòng khác nhóm thuế vẫn nhận cùng tỷ lệ | Thuế của dòng trả hàng sai dù tổng thuế ban đầu vẫn có thể khớp | Tính và đối soát theo nhóm/căn cứ đúng |
| Cộng thuế vào giá đã gồm thuế | P tăng sau khi tách thuế | Khách bị tính cùng một khoản thuế hai lần | Gắn chế độ giá và công thức phù hợp |
| Đồng nhất phân bổ phí với quyền hoàn | Trả một món mặc định hoàn cả phí đã giao | Hoàn cả phí không đủ điều kiện làm vượt quyền lợi theo chính sách sự kiện | Tách ảnh chụp phân bổ và chính sách theo sự kiện |
| Chia lại phần dư sau mỗi lần trả | Cùng một đơn vị đổi số tiền sau lần hoàn trước | Hoàn qua nhiều lần có thể lệch tổng hoặc chuyển quyền lợi giữa các đơn vị | Giữ phân vùng gốc hoặc tái tạo xác định theo phiên bản |
| Dùng số thực rồi chữa ở giao diện | Cổng thanh toán lệch một đơn vị tiền | Dữ liệu thu, đối soát và hoàn không còn cùng một giá trị chính xác | Dùng biểu diễn tiền chính xác và quy tắc làm tròn thống nhất |
| Sửa P để khớp tiền đã thu | Thu thừa làm giá bán lịch sử tăng | Giá giao dịch bị sửa theo lỗi thu tiền và che mất ngoại lệ cần xử lý | Đối soát dòng tiền riêng và xử lý ngoại lệ |
| Chỉ kiểm số lượng trả | Hai yêu cầu cùng hoàn phần tiền đã giữ quyền | Hai quyền đang xử lý có thể cùng tiêu thụ một phần tiền và dẫn tới hoàn vượt | Theo dõi cả lượng và từng thành phần tiền đang/đã xử lý |
| Chỉ ghi “hoàn thành” | Không biết duyệt hoàn hay đã nhận xác nhận tiền | Nhân viên báo tiền đã về khi giao dịch thực tế mới được duyệt hoặc còn chờ | Tách trạng thái nghiệp vụ và trạng thái giao dịch |
| Dựa thứ tự dòng trên giao diện | Sắp xếp lại làm đổi đồng phân bổ cuối | Quyền hoàn thay đổi chỉ vì khách sắp xếp lại danh sách sản phẩm | Dùng khóa ổn định thuộc ảnh chụp |
| Để kênh khác tự tính lại | Website, vận hành và báo cáo có ba tổng khác nhau | Tổng tiền và quyền hoàn khác nhau giữa các kênh, không truy ra cùng phiên bản | Dùng cùng ảnh chụp, phiên bản và hợp đồng thành phần |

## Bài thực hành

Các bài tập dưới đây là các ca độc lập. Không cộng tiền hoặc mang ưu đãi từ ca trước sang ca sau. Có thể giải bằng bảng tính hoặc tính tay; trọng tâm là giải thích số tiền được lưu và căn cứ sử dụng, không phải chọn công nghệ.

### Bài 1. Dựng bảng tiền hai dòng

Một đơn có các dữ kiện sau:

- X: ba sản phẩm, đơn giá chưa thuế 120.000 đồng; giảm sản phẩm của cả dòng 36.000 đồng.
- Y: hai sản phẩm, đơn giá chưa thuế 90.000 đồng; không giảm sản phẩm.
- Giảm cấp đơn 50.400 đồng, áp dụng cả hai dòng và phân bổ theo tiền sau giảm sản phẩm.
- Thuế minh họa 10% trên tiền hàng sau mọi khoản giảm.
- Phí khách chịu cuối cùng 25.200 đồng, không cộng thêm thuế phí; phân bổ theo cùng trọng số dùng cho giảm cấp đơn.
- Không có khoản tiền nào khác.

Yêu cầu:

1. Lập bảng B, giảm sản phẩm, giảm cấp đơn, N, T, F và P cho từng dòng.
2. Chỉ ra những field nào là ảnh chụp phải giữ khi giá Y hôm sau tăng lên 100.000 đồng.
3. Một nhân viên đề xuất trừ thêm 50.400 đồng tại đầu đơn. Giải thích lỗi bằng số.

<details>
<summary>Tự đối chiếu bài 1</summary>

Tiền sau giảm sản phẩm của X là 360.000 − 36.000 = 324.000 đồng; Y là 180.000 đồng. Tỷ trọng 324.000:180.000 cho phần giảm cấp đơn lần lượt 32.400 và 18.000 đồng, phần phí 16.200 và 9.000 đồng.

| Thành phần, đồng | X | Y | Tổng |
|---|---:|---:|---:|
| B | 360.000 | 180.000 | 540.000 |
| Giảm sản phẩm | 36.000 | 0 | 36.000 |
| Giảm cấp đơn | 32.400 | 18.000 | 50.400 |
| N | 291.600 | 162.000 | 453.600 |
| T | 29.160 | 16.200 | 45.360 |
| F | 16.200 | 9.000 | 25.200 |
| P | 336.960 | 187.200 | 524.160 |

Giá chốt của Y vẫn là 90.000 đồng; số lượng, thành tiền, từng khoản giảm, thuế, phí, phải trả, tiền tệ và các tham chiếu chính sách/phiên bản của đơn phải bảo toàn. Giá danh mục mới không sửa đơn lịch sử.

Nếu trừ tiếp 50.400 đồng tại đầu đơn, tổng sai còn 473.760 đồng thay vì 524.160 đồng. Khoản giảm cấp đơn đã được trừ đầy đủ trong N của hai dòng.

</details>

### Bài 2. Đồng cuối cùng thuộc dòng nào?

Một đơn dùng đơn vị tiền nhỏ nhất là 1 đồng, có ba dòng A, B, C với tiền hàng trước khoản giảm cấp đơn lần lượt 11; 11; 8 đồng. Cả ba đều đủ điều kiện, không có giảm khác, thuế hoặc phí. Khoản giảm cấp đơn là 7 đồng, phân bổ theo tiền hàng; lấy phần nguyên xuống rồi cấp phần dư theo phần lẻ lớn nhất, hòa thì theo A trước B trước C.

Yêu cầu:

1. Tính giảm từng dòng và tiền phải trả của từng dòng.
2. Sau khi sắp giao diện thành C, B, A, kết quả có được thay đổi không?
3. Nếu người kiểm thử chỉ xác nhận tổng phải trả bằng 23 đồng thì đã đủ chưa?

<details>
<summary>Tự đối chiếu bài 2</summary>

Phần lý thuyết của A và B đều là 77/30, tức 2 + 17/30 đồng. C là 56/30, tức 1 + 26/30 đồng. Phần nền tổng cộng 5 đồng, còn 2 đồng: đồng đầu cho C vì phần lẻ lớn nhất, đồng tiếp cho A vì A và B hòa và A đứng trước theo khóa đã chốt.

Giảm A/B/C là 3/2/2 đồng; phải trả là 8/9/6 đồng, tổng 23 đồng. Đổi thứ tự hiển thị không đổi phân bổ. Kiểm tổng 23 chưa đủ, vì phân bổ 2/3/2 cũng cùng tổng nhưng vi phạm quy tắc phá hòa và sẽ làm khác quyền hoàn từng dòng.

</details>

### Bài 3. Hoàn hai lần rồi trả nốt phần còn lại

Dùng riêng dòng ba đơn vị ở mục 9: tiền trước giảm 100.002 đồng, giảm 10.001 đồng, tiền hàng sau giảm 90.001 đồng, thuế 9.000 đồng, phí 1.000 đồng; P là 100.001 đồng. Phân bổ đã chốt như bảng mục 9. Khách đã trả đủ. Chính sách ca này hoàn tiền hàng sau giảm và thuế, không hoàn phí khi trả sau giao.

Khách trả đơn vị 1, sau đó trả đơn vị 2. Cổng thanh toán gửi lặp xác nhận của lần hoàn thứ hai. Cuối cùng khách trả đơn vị 3. Cả ba đơn vị đều được chấp nhận trả, không có khoản khấu trừ khác.

Yêu cầu:

1. Tính quyền hoàn của từng đơn vị và tổng hoàn sau hai lần đầu.
2. Tính tiền thực thu còn lại sau hai lần đầu và sau khi hoàn cả ba.
3. Phản hồi gửi lặp có làm tăng tổng đã hoàn không?
4. Chỉ ra dữ liệu nào phải liên kết với yêu cầu hoàn để không dùng lại cùng đơn vị.

<details>
<summary>Tự đối chiếu bài 3</summary>

Quyền hoàn đơn vị 1 là 30.000 + 3.000 = 33.000 đồng; đơn vị 2 cũng 33.000 đồng; đơn vị 3 là 30.001 + 3.000 = 33.001 đồng. Sau hai lần đầu, đã hoàn 66.000 đồng và tiền thực thu còn lại là 100.001 − 66.000 = 34.001 đồng.

Khi hoàn cả ba, tổng hoàn là 99.001 đồng, còn 1.000 đồng phí theo đúng giả định không hoàn phí. Việc trả hết sản phẩm không đồng nghĩa phải hoàn cả 100.001 đồng trong chính sách ca này. Không chia lại 90.001 đồng cho một đơn vị cuối cùng; phải dùng phần 30.001 đồng của nó trong phân bổ gốc.

Xác nhận gửi lặp của lần thứ hai không tạo giao dịch hoàn mới và không tăng tổng đã hoàn. Cần liên kết mã đơn, dòng, phiên bản tiền, phần lượng/vị trí phân bổ, thành phần được duyệt hoàn, mã quyền hoàn và tham chiếu giao dịch cùng trạng thái. Kiểm soát cả các quyền đang xử lý, không chỉ giao dịch đã hoàn thành công.

</details>

### Bài 4. Thiết kế hợp đồng tiền khi vừa gửi lại, vừa tranh mua và trả một phần

Đây là ca độc lập, không dùng số liệu các mục 7 hoặc 9. Báo giá Q-9 có hai dòng: X gồm hai cái, đơn giá chưa thuế 100.000 đồng; Y gồm một cái, đơn giá chưa thuế 200.000 đồng. Không giảm sản phẩm; mã cấp đơn giảm 40.000 đồng cho cả hai dòng theo tiền hàng trước mã. Thuế ca học bằng 0; phí khách chịu cuối cùng 20.000 đồng phân bổ cùng trọng số với mã, không có khoản khác. Báo giá còn hiệu lực được khách chấp nhận bằng yêu cầu K-9.

Chính sách đã chốt: chỉ xác nhận khi giữ đủ toàn bộ hàng, chỉ bắt đầu thu tiền sau xác nhận; gửi lại cùng khóa và cùng nội dung trả về kết quả gốc; cùng khóa khác nội dung là xung đột. Sau giao, hoàn tiền hàng sau giảm cho phần lượng được chấp nhận, không hoàn phí và không thu hồi ưu đãi của phần giữ lại. Các quyền hoàn đang xử lý phải tiêu thụ trần của đúng phần lượng.

Xét độc lập các nhánh: (a) K-9 thành công rồi được gửi lại; (b) sau thành công, khách đổi Y thành hai cái nhưng vẫn dùng K-9; (c) trước xác nhận, chiếc Y cuối bị người khác giữ mất, chưa thu tiền; (d) đơn thành công đã trả đủ tiền và giao đủ, khách trả một cái X, quyền hoàn còn đang xử lý thì nhân viên khác xin hoàn cùng cái X đó.

Yêu cầu đầu ra:

1. Lập bảng B, giảm cấp đơn, N, T, F, P của X/Y và tổng báo giá.
2. Viết bảng quyết định cho bốn nhánh, nêu dữ liệu giữ nguyên, tác động tiền và hành vi không được phép.
3. Nêu nội dung tối thiểu của bản ghi quyền hoàn ở nhánh (d) và kết quả khi cùng xác nhận hoàn được gửi hai lần.

<details>
<summary>Tự đối chiếu bài 4</summary>

Trọng số X/Y là 200.000:200.000 nên mỗi dòng nhận giảm 20.000 và phí 10.000. Đây là phân bổ theo thành tiền, không phải theo số cái.

| Thành phần, đồng | X | Y | Tổng |
|---|---:|---:|---:|
| B | 200.000 | 200.000 | 400.000 |
| Giảm cấp đơn | 20.000 | 20.000 | 40.000 |
| N | 180.000 | 180.000 | 360.000 |
| T | 0 | 0 | 0 |
| F | 10.000 | 10.000 | 20.000 |
| P | 190.000 | 190.000 | 380.000 |

| Nhánh | Kết quả cần đặc tả | Không được phép và lý do |
|---|---|---|
| (a) Gửi lại đúng K-9 | Cùng mã đơn, phiên bản và ảnh chụp 380.000; không tạo nghĩa vụ hoặc lần dùng mã mới | Không tạo đơn/thu thêm chỉ vì phản hồi trước bị mất; đó vẫn là một thao tác |
| (b) K-9 nhưng Y thành hai cái | Báo xung đột nội dung; đơn cũ không đổi; thao tác mới cần báo giá và nhận diện phù hợp | Không sửa âm thầm bản chụp cũ hoặc gọi thay đổi số lượng là gửi lại hợp lệ |
| (c) Không giữ được Y trước xác nhận | Không xác nhận đơn đủ hàng; không phát sinh thu/hoàn thành công vì chưa thu; nếu đề xuất chỉ mua X, phải báo giá mới để khách chấp nhận | Không tự trừ tiền Y rồi xác nhận X bằng điều kiện ưu đãi/phí cũ vì khách chưa chấp nhận phương án mới |
| (d) Trả một cái X, có yêu cầu chồng lấn | Mỗi cái X có N = 90.000, thuế 0, phí phân bổ 5.000 nhưng phí hoàn 0; giữ quyền hoàn 90.000 cho đúng một cái | Không hoàn 95.000 là nửa P của X; không cấp thêm quyền 90.000 cho chính phần lượng đang giữ quyền |

Bản ghi quyền hoàn tối thiểu liên kết mã đơn, dòng X, phiên bản tài chính, phần lượng/vị trí phân bổ của một cái, chính sách sau giao, thành phần hoàn (tiền hàng 90.000, thuế 0, phí 0), mã quyền hoàn, trạng thái và tham chiếu giao dịch. Giữ nguyên P lịch sử 380.000; khi còn xử lý, đã hoàn vẫn 0 còn quyền đang giữ là 90.000.

Khi giao dịch hoàn thành công, chuyển quyền 90.000 sang đã hoàn một lần, không cùng tính ở cả hai nhóm. Tiền thực thu còn 290.000. Xác nhận gửi lặp không tăng đã hoàn thành 180.000; phải nhận diện cùng giao dịch và liên kết đúng quyền gốc.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không nên lấy đơn giá sau giảm đã làm tròn trên giao diện nhân với số lượng để tái tạo tiền dòng?
2. Một đơn có tổng P đúng nhưng tổng giảm của một dòng và phí dòng đó cùng thừa 10.000 đồng. Có thể coi đối soát đạt không?
3. Vì sao phần phí phân bổ trên dòng không đủ để quyết định số tiền phí được hoàn?
4. Nếu thẻ quà tặng được định nghĩa là phương tiện thanh toán, nó làm thay đổi P hay nguồn tiền thu?
5. Vì sao trần hoàn phải tính cả quyền đang xử lý, và cần làm gì khi quyền đó chuyển thành hoàn thành công?
6. Danh mục đã đổi giá và một sự kiện tài chính cũ đến muộn. Hai rủi ro này cần được ngăn bằng dữ liệu nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Đơn giá hiển thị có thể chỉ là giá trị xấp xỉ sau chia và làm tròn; phần dư thuộc các phần lượng không nhất thiết giống nhau. Phải dùng thành phần/tổng đã chốt và phân vùng ổn định, nếu không tổng hoặc quyền hoàn từng phần sẽ lệch.
2. Không. Hai sai lệch bù nhau ở P nhưng làm sai căn cứ ưu đãi, phí và hoàn tiền; cần đối soát từng thành phần với nguồn và quy tắc của nó.
3. Phân bổ chỉ xác định phí nào gắn vào dòng để giải thích tiền. Quyền hoàn còn phụ thuộc loại sự kiện, chính sách áp dụng, phần đã sử dụng dịch vụ và tiền đã/đang hoàn; trả sau giao có thể không được hoàn phí dù dòng có phần phí dương.
4. Nó thay đổi nguồn tiền thu, không tự giảm P. Ghi thêm khoản giảm cùng giá trị sẽ làm giảm nghĩa vụ hai lần nếu vừa dùng thẻ quà tặng như tiền thu vừa dùng như mã ưu đãi.
5. Hai người có thể cùng thấy chưa có hoàn thành công và cùng duyệt một phần tiền. Khi thành công, chuyển đúng khoản giữ quyền sang đã hoàn một lần, giữ liên kết phần lượng; không tính trùng cả hai và không mở lại trần đã tiêu thụ.
6. Ảnh chụp giá/thành phần có phiên bản và tham chiếu báo giá/chính sách bảo vệ giá lịch sử; nhận diện đơn/dòng/phiên bản và quy tắc chấp nhận sự kiện ngăn bản cũ ghi đè phiên bản mới. Chỉ lưu thời điểm nhận sự kiện không đủ giải thích nó thuộc thỏa thuận nào.

</details>

## Checklist nghiệm thu

- [ ] Kiểm tra mỗi dòng có định danh ổn định, số lượng/đơn vị, tiền tệ và đơn vị lưu rõ ràng; không trộn nhiều tiền tệ trong một tổng.
- [ ] Đối chiếu đơn giá, thành tiền, giảm sản phẩm, giảm cấp đơn, thuế, phí và P với đúng báo giá/phiên bản khách chấp nhận.
- [ ] Xác minh tập dòng đủ điều kiện ưu đãi, trọng số, trần giảm và nguồn tài trợ đã được quyết định; dòng bị loại không nhận phân bổ.
- [ ] Thử ca chia không hết, hòa phần lẻ, tổng trọng số bằng 0 và vượt sức chứa; không có tiền hàng âm hoặc phần dư thất lạc.
- [ ] Đổi thứ tự hiển thị và trả hàng qua nhiều lần để xác nhận khóa phá hòa/phân vùng gốc không đổi.
- [ ] Kiểm tra chế độ giá gồm/chưa gồm thuế, nhóm/căn cứ thuế, cấp làm tròn và thuế phí không bị cộng hai lần.
- [ ] Đối soát từng cấu phần từ nguồn phân bổ đến dòng và từ dòng đến đơn; phát hiện cả hai lỗi có số tiền bù nhau ở P.
- [ ] Thử gửi lại đúng nội dung và cùng khóa khác nội dung; quan sát một kết quả gốc hoặc xung đột, không phát sinh đơn/nghĩa vụ mới.
- [ ] Cho hai khách tranh mua sản phẩm cuối; không xác nhận quá lượng giữ được, và khoản thu bất thường nếu có phải có nhánh xử lý có dấu vết.
- [ ] Tính quyền hoàn một phần từ ảnh chụp gốc và chính sách sự kiện; xác nhận phí phân bổ không tự biến thành phí được hoàn.
- [ ] Thử hai yêu cầu hoàn chồng lấn và xác nhận giao dịch gửi lặp; tổng đang giữ quyền cộng đã hoàn không vượt trần và không tính trùng lúc chuyển trạng thái.
- [ ] Đối chiếu màn hình khách/vận hành với P lịch sử, đã thu, đang xử lý và đã hoàn riêng biệt; chỉ lộ dữ liệu cần thiết theo vai trò.

## 12. Kết luận

Lưu tiền theo dòng không phải chép tổng đơn xuống nhiều hàng. Đó là giữ được ảnh chụp đầy đủ của giá đã chấp nhận, nguồn ưu đãi, thuế, phí và kết quả phân bổ, sao cho tổng dòng khớp tổng đơn và từng phần lượng có thể xử lý độc lập.

Một đặc tả tốt phải giải thích được cả ba thời điểm: khách chấp nhận trả bao nhiêu khi đặt, hệ thống thực sự đã thu/hoàn bao nhiêu, và một phần đơn còn được quyền hoàn bao nhiêu khi trạng thái thay đổi. Khi ba câu hỏi này được tách rõ và liên kết bằng dữ liệu có phiên bản, các tình huống hết hàng, gửi lại yêu cầu, giao nhiều phần và trả một phần mới không làm mất dấu quyền lợi khách hàng.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây minh họa cách một nền tảng tách dữ liệu giá, phân bổ và hoàn theo dòng. Chúng không thay thế chính sách tài chính/thuế đã được xác nhận của doanh nghiệp, không quy định bắt buộc cách phân bổ phí hoặc tên field của mô hình trong bài.

1. [Shopify GraphQL Admin API 2026-01 — LineItem](https://shopify.dev/docs/api/admin-graphql/2026-01/objects/LineItem)
   Tra cứu đơn giá gốc, tổng dòng, phân bổ giảm và các dòng thuế; đọc kỹ phạm vi từng field giá trước khi ánh xạ sang hợp đồng nghiệp vụ.
2. [Shopify GraphQL Admin API 2026-01 — DiscountAllocation](https://shopify.dev/docs/api/admin-graphql/2026-01/objects/DiscountAllocation)
   Tra cứu số giảm thực tế phân bổ cho dòng và liên kết tới nguồn áp dụng ưu đãi, phân biệt quy tắc ưu đãi với kết quả phân bổ.
3. [Shopify GraphQL Admin API 2026-01 — RefundLineItem](https://shopify.dev/docs/api/admin-graphql/2026-01/objects/RefundLineItem)
   Tra cứu liên kết về dòng gốc, số lượng, tiền dòng hoàn và thuế liên quan; không suy diễn rằng một bản ghi dòng hoàn tự chứng minh tiền đã về khách.
