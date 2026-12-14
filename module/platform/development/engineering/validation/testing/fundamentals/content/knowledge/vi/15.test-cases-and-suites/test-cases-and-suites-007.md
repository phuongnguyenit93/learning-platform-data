# Ca kiểm thử trừu tượng so với ca đã có dữ liệu cụ thể

## Mục tiêu học tập

Khi thiết kế kiểm thử, nhóm cần mô tả được hành vi muốn xác minh trước khi chọn dữ liệu cho một lần chạy cụ thể. Một quy tắc nghiệp vụ có thể được mô tả tổng quát trước, rồi được cụ thể hóa bằng tài khoản, dữ liệu và môi trường xác định. Hai mức mô tả này có quan hệ chặt chẽ nhưng phục vụ những mục đích khác nhau.

Sau bài học, người học có thể:

- Phân biệt ca kiểm thử trừu tượng (abstract test case) và ca kiểm thử cụ thể (concrete test case).
- Xác định thông tin cần có ở mỗi mức: mục tiêu, điều kiện, dữ liệu, bước thực hiện, expected result và hậu điều kiện.
- Chuyển một ca trừu tượng thành một hoặc nhiều ca cụ thể có thể thực thi và tái lập.
- Chọn dữ liệu đại diện bằng phân vùng tương đương, giá trị biên và bảng quyết định.
- Quản lý dữ liệu, môi trường, định danh và truy vết giữa đặc tả, ca cụ thể, lần chạy và lỗi.

## 1. Vì sao cần hai mức mô tả?

Giả sử cửa hàng trực tuyến có quy tắc: khách hàng được áp dụng mã giảm giá khi mã còn hiệu lực, giỏ hàng có sản phẩm đủ điều kiện và tổng giá trị đạt mức tối thiểu. Mô tả “với khách hàng đã đăng nhập, giỏ hàng đủ điều kiện và mã còn hiệu lực, khi áp dụng mã thì hệ thống chấp nhận và tính đúng số tiền giảm” chưa nêu tài khoản, sản phẩm, mã, giá trị giỏ hàng hoặc ngày hiệu lực cụ thể. Đây là ca kiểm thử trừu tượng.

Để thực thi, nhóm cần chọn tài khoản thử nghiệm, giỏ hàng, mã giảm giá, thời điểm và kết quả tính toán cụ thể. Trường hợp được điền đầy đủ các giá trị đó là ca kiểm thử cụ thể.

## 2. Ca kiểm thử trừu tượng là gì?

**Ca kiểm thử trừu tượng (abstract test case)** mô tả mục tiêu hoặc hành vi cần xác minh ở mức khái quát, độc lập với một bộ giá trị dữ liệu cụ thể. Nó xác định điều kiện và quy tắc mà dữ liệu phải thỏa mãn, nhưng có thể dùng biến, miền giá trị, phân vùng hoặc ràng buộc thay cho các giá trị cố định.

Một ca trừu tượng thường nêu:

- **Mục tiêu:** hành vi hoặc rủi ro nào cần xác minh.
- **Căn cứ:** yêu cầu, quy tắc nghiệp vụ hoặc tiêu chí chấp nhận liên quan.
- **Tác nhân và phạm vi:** vai trò, thành phần hoặc giao diện được kiểm tra.
- **Tiền điều kiện:** trạng thái cần có, diễn đạt bằng điều kiện tổng quát.
- **Dữ liệu trừu tượng:** loại dữ liệu, miền giá trị, phân vùng hoặc quan hệ giữa các giá trị.
- **Các bước:** hành động chính cần thực hiện.
- **Kết quả mong đợi:** quy tắc hoặc thuộc tính phải đúng, chưa nhất thiết là một giá trị đã tính sẵn.
- **Hậu điều kiện:** trạng thái cần được giữ hoặc thay đổi sau thao tác.

Ví dụ dữ liệu trừu tượng có thể là:

- cart_total lớn hơn hoặc bằng minimum_order_value.
- coupon_status bằng active.
- customer_role bằng authenticated_customer.
- remaining_uses lớn hơn 0.
- product_category thuộc nhóm được phép áp dụng.

Các biểu thức này mô tả điều kiện mà một bộ dữ liệu cần đáp ứng. Chúng chưa phải dữ liệu cụ thể để chạy ngay nếu chưa có giá trị, tài khoản và môi trường thực thi.

### 2.1. Mức trừu tượng không có nghĩa là mơ hồ

Ca trừu tượng vẫn phải chính xác về hành vi. Cụm từ kiểm tra mã giảm giá là quá chung vì không cho biết điều gì cần đúng. Một ca trừu tượng tốt có thể không chỉ rõ mã cụ thể, nhưng phải nêu rõ mã phải còn hiệu lực, đơn phải đáp ứng điều kiện và cách tính giảm giá phải tuân theo công thức nào.

Không nên dùng sự trừu tượng để che giấu yêu cầu chưa rõ. Nếu chưa biết giá trị tối thiểu, cách làm tròn hoặc giới hạn giảm tối đa, cần ghi câu hỏi để chủ sở hữu nghiệp vụ xác nhận. Không tự điền giả định rồi xem đó là quy tắc đã thống nhất.

### 2.2. Khi nào ca trừu tượng hữu ích?

- Khi phân tích yêu cầu trước khi có dữ liệu test.
- Khi muốn mô tả một quy tắc có nhiều bộ dữ liệu đại diện.
- Khi thiết kế kiểm thử theo phân vùng, giá trị biên hoặc bảng quyết định.
- Khi xây dựng test template dùng lại cho nhiều tài khoản, sản phẩm hoặc cấu hình.
- Khi review phạm vi kiểm thử và tìm phân vùng hoặc nhánh còn thiếu.
- Khi muốn tách mục tiêu kiểm tra khỏi cách tạo dữ liệu của một môi trường cụ thể.

## 3. Ca kiểm thử cụ thể là gì?

**Ca kiểm thử cụ thể (concrete test case)** là một trường hợp đã được cụ thể hóa đủ để thực thi trong một môi trường xác định. Nó gắn các điều kiện trừu tượng với dữ liệu, trạng thái, tài khoản, cấu hình hoặc giá trị cụ thể.

Một ca cụ thể thường cần:

- Test ID riêng hoặc định danh lần thực thi.
- Liên kết đến ca trừu tượng, yêu cầu hoặc rủi ro gốc.
- Phiên bản, môi trường và cấu hình liên quan.
- Tài khoản, vai trò và dữ liệu đầu vào cụ thể.
- Tiền điều kiện có thể thiết lập.
- Các bước thực hiện đủ rõ.
- Expected result cụ thể hoặc cách tính kết quả từ quy tắc.
- Hậu điều kiện và dữ liệu cần kiểm tra.
- Cách dọn dẹp hoặc khôi phục trạng thái.

Ví dụ:

| Trường | Giá trị cụ thể |
| --- | --- |
| Test ID | TC-COUPON-014 |
| Ca trừu tượng | ATC-COUPON-01 |
| Môi trường | Staging, build 2.6.1 |
| Tài khoản | qa-customer-17, vai trò khách hàng |
| Giỏ hàng | CART-TEST-481, tổng giá trị đủ điều kiện 600.000 VND |
| Mã giảm giá | SALE10, còn hiệu lực, chưa hết lượt |
| Điều kiện khác | Không có giới hạn giảm tối đa thấp hơn 60.000 VND |
| Mong đợi | Mã được chấp nhận; giảm 60.000 VND; tổng mới 540.000 VND trước các khoản phí khác |

Ca cụ thể giúp người khác tái lập cùng điều kiện. Nếu dùng tài khoản, mã hoặc dữ liệu có thể thay đổi, cần bảo đảm chúng vẫn tồn tại và ở đúng trạng thái khi thực thi.

## 4. So sánh hai mức

| Khía cạnh | Ca trừu tượng | Ca cụ thể |
| --- | --- | --- |
| Mục đích | Mô tả hành vi và quy tắc cần kiểm tra | Thực thi một trường hợp với dữ liệu xác định |
| Dữ liệu | Miền giá trị, phân vùng, điều kiện, biến | Giá trị, ID, tài khoản, trạng thái cụ thể |
| Tiền điều kiện | Ràng buộc tổng quát | Trạng thái có thể thiết lập trong môi trường |
| Expected result | Quy tắc hoặc quan hệ phải đúng | Giá trị hoặc trạng thái dự kiến cho dữ liệu đã chọn |
| Khả năng thực thi trực tiếp | Có thể cần cụ thể hóa thêm | Thường đủ chi tiết để thực thi |
| Khả năng tái sử dụng | Cao; có thể sinh nhiều trường hợp | Phụ thuộc dữ liệu và môi trường cụ thể |
| Truy vết | Liên kết yêu cầu và điều kiện kiểm thử | Liên kết ca trừu tượng, lần chạy và defect |
| Thay đổi dữ liệu | Thường ít bị ảnh hưởng bởi ID hoặc fixture | Có thể phải cập nhật khi dữ liệu hết hạn hoặc môi trường đổi |

Một ca trừu tượng có thể tạo ra nhiều ca cụ thể. Ví dụ, cùng một quy tắc mã giảm giá có thể được cụ thể hóa cho mã hợp lệ, mã hết hạn, mã không tồn tại, đơn dưới ngưỡng và đơn đúng ngưỡng. Mỗi ca cụ thể kiểm tra một bộ điều kiện xác định.

## 5. Mối quan hệ giữa yêu cầu, ca trừu tượng và ca cụ thể

Một chuỗi thiết kế thường có dạng:

1. **Yêu cầu:** quy định hành vi hoặc quy tắc.
2. **Điều kiện kiểm thử:** phân rã yêu cầu thành các khía cạnh có thể xác minh.
3. **Ca kiểm thử trừu tượng:** mô tả kịch bản và ràng buộc dữ liệu tổng quát.
4. **Ca kiểm thử cụ thể:** gán giá trị, tài khoản, trạng thái và môi trường.
5. **Lần chạy:** thực thi ca cụ thể trên một build và ghi kết quả.
6. **Defect hoặc kết luận:** liên kết sai lệch, bằng chứng và quyết định.

~~~mermaid
flowchart TD
    R[Yêu cầu / quy tắc nghiệp vụ] --> C[Điều kiện kiểm thử]
    C --> A[Ca kiểm thử trừu tượng]
    A --> D1[Ca cụ thể 1]
    A --> D2[Ca cụ thể 2]
    A --> D3[Ca cụ thể 3]
    D1 --> X1[Lần chạy và bằng chứng]
    D2 --> X2[Lần chạy và bằng chứng]
    D3 --> X3[Lần chạy và bằng chứng]
    X1 --> F[Kết luận / defect]
    X2 --> F
    X3 --> F
~~~

Không phải lúc nào quan hệ cũng là một-một:

- Một yêu cầu có thể tạo nhiều điều kiện và nhiều ca trừu tượng.
- Một ca trừu tượng có thể tạo nhiều ca cụ thể.
- Một ca cụ thể có thể được chạy nhiều lần trên các build hoặc môi trường khác nhau.
- Một failure có thể liên quan đến nhiều yêu cầu hoặc ca kiểm thử.

Giữ các liên kết bằng ID ổn định để khi yêu cầu thay đổi, nhóm biết ca nào cần xem lại; khi một lần chạy thất bại, nhóm lần ngược được về quy tắc và phạm vi liên quan.

## 6. Ví dụ chuyển từ trừu tượng sang cụ thể: mã giảm giá

Giả sử chính sách đã được xác nhận:

- Mã SALE10 giảm 10% trên giá trị sản phẩm đủ điều kiện.
- Đơn phải có giá trị đủ điều kiện từ 500.000 VND trở lên.
- Mã phải còn hiệu lực và chưa vượt giới hạn sử dụng.
- Mức giảm tối đa là 80.000 VND.
- Không áp dụng đồng thời với mã khác.

Đây là ví dụ học tập. Trong dự án thực tế, công thức tính, thuế, phí, sản phẩm bị loại trừ, cách làm tròn và thời điểm kiểm tra lượt dùng phải lấy từ chính sách đã phê duyệt.

### 6.1. Ca trừu tượng ATC-COUPON-01

**Mục tiêu:** xác minh mã giảm giá hợp lệ được chấp nhận và số tiền giảm được tính đúng.

**Căn cứ:** quy tắc mã SALE10 nêu trên.

**Tiền điều kiện:**

- Khách hàng đã đăng nhập.
- Giỏ hàng có ít nhất một sản phẩm đủ điều kiện.
- Tổng giá trị đủ điều kiện lớn hơn hoặc bằng ngưỡng tối thiểu.
- Mã đang trong thời hạn hiệu lực và còn lượt sử dụng.
- Không có mã khác đang được áp dụng.

**Dữ liệu trừu tượng:**

- eligible_subtotal >= 500000.
- coupon_status = active.
- remaining_uses > 0.
- other_coupon_applied = false.

**Các bước:**

1. Mở giỏ hàng đủ điều kiện.
2. Nhập mã SALE10.
3. Chọn áp dụng.
4. Quan sát thông tin mã, mức giảm và tổng tiền.

**Kết quả mong đợi:**

- Hệ thống chấp nhận mã.
- Số tiền giảm bằng giá trị nhỏ hơn giữa 10% của phần giá trị đủ điều kiện và 80.000 VND, theo quy tắc làm tròn đã xác nhận.
- Tổng tiền được cập nhật chính xác.
- Mã không bị áp dụng lặp ngoài chính sách.

Ca này xác định quy tắc và quan hệ dữ liệu, nhưng chưa gán một giỏ hàng hoặc tài khoản cụ thể.

### 6.2. Cụ thể hóa thành các trường hợp

| Test ID | Giá trị đủ điều kiện | Trạng thái mã | Mong đợi |
| --- | ---: | --- | --- |
| TC-COUPON-014 | 600.000 VND | Còn hạn, còn lượt | Chấp nhận; giảm 60.000 VND |
| TC-COUPON-015 | 499.999 VND | Còn hạn, còn lượt | Từ chối vì chưa đạt ngưỡng |
| TC-COUPON-016 | 500.000 VND | Còn hạn, còn lượt | Chấp nhận; giảm 50.000 VND |
| TC-COUPON-017 | 1.000.000 VND | Còn hạn, còn lượt | Chấp nhận; giảm tối đa 80.000 VND |
| TC-COUPON-018 | 600.000 VND | Hết hạn | Từ chối; không thay đổi tổng tiền |
| TC-COUPON-019 | 600.000 VND | Hết lượt | Từ chối; không thay đổi tổng tiền |
| TC-COUPON-020 | 600.000 VND | Còn hạn, còn lượt nhưng đã có mã khác | Từ chối hoặc yêu cầu bỏ mã cũ theo chính sách |

Các trường hợp trên cụ thể hóa những nhánh khác nhau. Chúng không phải chỉ là bảy cách nhập dữ liệu ngẫu nhiên; mỗi trường hợp kiểm tra một điều kiện hoặc ranh giới có ý nghĩa.

### 6.3. Một ca cụ thể đầy đủ

~~~text
Test ID: TC-COUPON-014
Abstract ID: ATC-COUPON-01
Tên: Áp dụng SALE10 cho giỏ hàng đủ điều kiện
Môi trường: Staging, build 2.6.1

Tiền điều kiện:
- Tài khoản qa-customer-17 đã đăng nhập.
- Giỏ hàng CART-TEST-481 có giá trị đủ điều kiện 600.000 VND.
- Mã SALE10 đang hoạt động và còn lượt sử dụng.
- Không có mã giảm giá nào khác được áp dụng.

Dữ liệu:
- Mã: SALE10
- Tỷ lệ giảm: 10%
- Giới hạn giảm tối đa: 80.000 VND
- Giá trị đủ điều kiện: 600.000 VND

Bước:
1. Mở giỏ hàng CART-TEST-481.
2. Nhập SALE10.
3. Chọn Áp dụng.
4. Đọc chi tiết giảm giá và tổng tiền.

Expected result:
- Mã được chấp nhận.
- Số tiền giảm là 60.000 VND.
- Tổng tiền sau giảm là 540.000 VND trước các khoản phí khác.
- Không tạo lần áp dụng trùng cho cùng một thao tác.

Hậu điều kiện:
- Dữ liệu giỏ hàng ở trạng thái xác định để dọn dẹp hoặc tái lập.
- Lượt sử dụng mã được ghi nhận theo chính sách.
~~~

Một ca cụ thể nên dùng dữ liệu thử có thể tái lập. Nếu mã hoặc giỏ hàng đã thay đổi trạng thái sau lần chạy, cần reset hoặc tạo fixture mới trước khi chạy lại.

## 7. Cách chọn dữ liệu khi cụ thể hóa

Ca trừu tượng giúp xác định miền và quan hệ dữ liệu. Khi chuyển sang ca cụ thể, cần chọn các giá trị đại diện cho quy tắc, không chỉ chọn giá trị dễ tạo.

### 7.1. Phân vùng tương đương

Chia dữ liệu thành các nhóm được xử lý theo cùng quy tắc. Với mã giảm giá:

| Phân vùng | Điều kiện tổng quát | Ví dụ cụ thể |
| --- | --- | --- |
| Hợp lệ | Mã tồn tại, còn hạn, còn lượt và đơn đủ điều kiện | SALE10 với giỏ hàng 600.000 VND |
| Không tồn tại | Mã không được hệ thống nhận diện | UNKNOWN10 |
| Hết hạn | Thời điểm hiện tại nằm ngoài thời hạn | OLD10 hết hạn ngày trước đó |
| Hết lượt | Số lượt còn lại bằng 0 | LIMIT10 đã dùng hết |
| Chưa đủ ngưỡng | Giá trị đủ điều kiện nhỏ hơn ngưỡng | 499.999 VND |
| Không đúng sản phẩm | Giỏ hàng không có sản phẩm đủ điều kiện | Giỏ hàng chỉ chứa nhóm bị loại trừ |

Mỗi phân vùng có thể cần nhiều ca nếu có điều kiện phụ. Một giá trị đại diện không bảo đảm mọi trường hợp trong phân vùng đều đúng, nhưng giúp thiết kế có chủ đích.

### 7.2. Giá trị biên

Nếu điều kiện là eligible_subtotal >= 500000, các giá trị gần biên rất quan trọng:

| Giá trị | Ý nghĩa | Kỳ vọng |
| ---: | --- | --- |
| 499.999 | Ngay dưới ngưỡng | Không đủ điều kiện |
| 500.000 | Đúng ngưỡng | Đủ điều kiện |
| 500.001 | Ngay trên ngưỡng | Đủ điều kiện |

Ca trừu tượng nên nêu rõ cần kiểm tra vùng dưới, tại và trên ngưỡng. Ca cụ thể gán các giá trị và expected result tương ứng.

### 7.3. Bảng quyết định

Khi hành vi phụ thuộc nhiều điều kiện, bảng quyết định giúp xác định những tổ hợp cần cụ thể hóa:

| Điều kiện / quy tắc | R1 | R2 | R3 | R4 |
| --- | --- | --- | --- | --- |
| Mã tồn tại | Có | Có | Có | Không |
| Mã còn hạn | Có | Không | Có | — |
| Đơn đủ ngưỡng | Có | — | Không | — |
| Còn lượt sử dụng | Có | — | Có | — |
| Áp dụng mã | Có | Không | Không | Không |

Từ mỗi cột, nhóm có thể tạo một hoặc nhiều ca cụ thể. Nếu có quá nhiều điều kiện, không nhất thiết phải thử mọi tổ hợp; hãy ưu tiên tổ hợp có rủi ro cao, có tương tác đáng kể hoặc được yêu cầu rõ.

### 7.4. Kết hợp dữ liệu và kiểm tra quan hệ

Không phải dữ liệu nào cũng độc lập. Ví dụ:

- Ngày bắt đầu hiệu lực phải trước ngày kết thúc.
- Số lượng đặt phải dương và không vượt tồn kho.
- Tài khoản phải thuộc đúng tổ chức hoặc vai trò.
- Tổng tiền phải bằng tổng các dòng sau khi áp dụng quy tắc giảm giá.
- Mã giao dịch retry phải liên kết cùng thao tác logic.

Khi cụ thể hóa, kiểm tra cả giá trị riêng lẻ và quan hệ giữa các giá trị. Một bộ dữ liệu có từng trường hợp lệ nhưng kết hợp lại vi phạm quy tắc vẫn có thể là dữ liệu âm cần kiểm tra.

## 8. Expected result ở hai mức

Expected result cần giữ được ý nghĩa khi chuyển từ ca trừu tượng sang ca cụ thể.

### 8.1. Ở mức trừu tượng

Mô tả quy tắc hoặc thuộc tính:

- Nếu mã hợp lệ và đơn đủ điều kiện, mã được chấp nhận.
- Số tiền giảm không vượt giới hạn tối đa.
- Nếu mã không hợp lệ, tổng tiền không bị thay đổi sai.
- Một thao tác áp dụng mã không tạo ra nhiều lần giảm cho cùng giỏ hàng.

### 8.2. Ở mức cụ thể

Gán giá trị và tính kết quả:

- Giá trị đủ điều kiện: 600.000 VND.
- Tỷ lệ giảm: 10%.
- Giới hạn tối đa: 80.000 VND.
- Kết quả: min(600000 × 10%, 80000) = 60000 VND.
- Tổng mới: 540.000 VND trước các khoản phí khác.

### 8.3. Oracle phải độc lập

Không nên gọi chức năng đang kiểm tra để lấy expected result rồi so sánh lại với chính nó. Dùng công thức được xác nhận, bảng quyết định, quy tắc nghiệp vụ hoặc dữ liệu tham chiếu độc lập. Nếu oracle sai, nhiều ca cụ thể có thể cùng PASS dù phần mềm sai.

Nếu kết quả phụ thuộc thời gian, tỷ giá, chính sách động hoặc dữ liệu bên ngoài, hãy ghi rõ nguồn và thời điểm tham chiếu. Một ca cụ thể cần biết expected result được tính theo phiên bản quy tắc nào.

## 9. Từ ca cụ thể đến lần chạy

Ca cụ thể mô tả điều kiện và bước có thể thực thi. **Lần chạy (test execution)** ghi lại một lần thực hiện ca đó trên một build, môi trường và trạng thái dữ liệu xác định.

Một ca cụ thể có thể được chạy nhiều lần:

| Test ID | Build | Môi trường | Lần chạy | Kết quả |
| --- | --- | --- | --- | --- |
| TC-COUPON-014 | 2.6.1 | Staging A | RUN-101 | PASS |
| TC-COUPON-014 | 2.6.2 | Staging A | RUN-118 | PASS |
| TC-COUPON-014 | 2.6.2 | Staging B | RUN-123 | BLOCKED |

Không nên tạo test case mới chỉ vì chạy trên build mới. Giữ cùng Test ID khi điều kiện và mục tiêu vẫn giống nhau; tạo execution record mới để phân biệt kết quả từng lần. Nếu dữ liệu, mục tiêu hoặc điều kiện đã thay đổi đáng kể, cập nhật phiên bản ca hoặc tạo ca mới theo quy ước nhóm.

### 9.1. Trạng thái lần chạy

- **PASS:** kết quả thực tế phù hợp với expected result trong điều kiện đã chạy.
- **FAIL:** quan sát được sai lệch so với expected result.
- **BLOCKED:** chưa thể đánh giá do môi trường, dữ liệu, quyền hoặc phụ thuộc.
- **NOT RUN:** chưa thực hiện.

Trạng thái của lần chạy không phải trạng thái của ca thiết kế. Một ca có thể hợp lệ về thiết kế nhưng lần chạy cụ thể bị BLOCKED vì môi trường. Không đổi thiết kế ca thành “không hợp lệ” chỉ vì một lần chạy bị chặn.

## 10. Quản lý dữ liệu của ca cụ thể

### 10.1. Dữ liệu có thể thay đổi

Một số dữ liệu có vòng đời:

- Mã giảm giá hết hạn.
- Tài khoản bị khóa hoặc đổi vai trò.
- Sản phẩm thay đổi giá hoặc hết hàng.
- Giao dịch đã được xử lý.
- Số lượt sử dụng giảm sau mỗi lần chạy.
- Token hoặc liên kết chỉ dùng một lần.

Nếu ca cụ thể phụ thuộc dữ liệu có trạng thái, cần có cách reset, seed hoặc tạo mới. Nếu không, lần chạy sau có thể không còn kiểm tra cùng điều kiện.

### 10.2. Dữ liệu dùng chung và chạy song song

Không cho nhiều ca cùng sửa một giỏ hàng, mã giới hạn lượt hoặc tài khoản nếu chúng có thể làm thay đổi kết quả của nhau. Có thể:

- Cấp dữ liệu riêng cho từng test.
- Dùng fixture tạo dữ liệu theo từng execution ID.
- Chạy tuần tự các ca có phụ thuộc trạng thái.
- Khóa tài nguyên dùng chung nếu hệ thống hỗ trợ.
- Dọn dữ liệu sau chạy theo quy trình.

### 10.3. Dữ liệu nhạy cảm

Ưu tiên dữ liệu giả lập hoặc đã ẩn danh. Không ghi mật khẩu, token, cookie, thông tin thanh toán đầy đủ hoặc dữ liệu cá nhân không cần thiết trong test case và log. Ca cụ thể cần đủ thông tin để tái lập nhưng vẫn phải tuân thủ quyền truy cập và chính sách bảo vệ dữ liệu.

## 11. Tổ chức bộ kiểm thử bằng ca trừu tượng và ca cụ thể

Một bộ kiểm thử tốt thường có cả mô tả tổng quát và tập dữ liệu cụ thể.

### 11.1. Cấu trúc đề xuất

~~~text
Yêu cầu: REQ-COUPON-01
  |
  +-- Điều kiện: COND-COUPON-VALID
  |     |
  |     +-- Ca trừu tượng: ATC-COUPON-01
  |            |
  |            +-- Ca cụ thể: TC-COUPON-014
  |            +-- Ca cụ thể: TC-COUPON-016
  |            +-- Ca cụ thể: TC-COUPON-017
  |
  +-- Điều kiện: COND-COUPON-INVALID
        |
        +-- Ca trừu tượng: ATC-COUPON-02
               |
               +-- Ca cụ thể: TC-COUPON-018
               +-- Ca cụ thể: TC-COUPON-019
~~~

Ví dụ trên cho thấy một yêu cầu được chia thành điều kiện, rồi mỗi điều kiện được mô tả bằng ca trừu tượng và cụ thể hóa thành dữ liệu thực thi.

### 11.2. Tránh nhân bản ca không cần thiết

Nếu nhiều ca chỉ khác một giá trị nhưng kiểm tra cùng một quy tắc, có thể dùng một template trừu tượng cùng bảng dữ liệu tham số. Tuy nhiên, vẫn cần định danh riêng từng trường hợp nếu chúng kiểm tra phân vùng hoặc rủi ro khác nhau và cần báo cáo kết quả độc lập.

Không nên gộp các trường hợp có expected result khác nhau vào một dòng dữ liệu mà không thể biết trường hợp nào thất bại. Ngược lại, không nên tạo hàng trăm test ID riêng nếu một data-driven test có thể quản lý rõ các giá trị và kết quả.

### 11.3. Phiên bản hóa

Khi quy tắc nghiệp vụ thay đổi, xem lại ca trừu tượng trước vì nó chứa logic chung. Sau đó xác định ca cụ thể nào bị ảnh hưởng:

- Dữ liệu có còn thuộc đúng phân vùng không?
- Expected result có thay đổi không?
- Ca có còn truy vết đúng yêu cầu không?
- Fixture có cần cập nhật không?
- Kết quả lịch sử có cần giữ để so sánh không?

Không sửa âm thầm một ca cũ làm mất khả năng hiểu kết quả của build trước. Theo quy ước dự án, có thể lưu lịch sử thay đổi, revision hoặc ID mới cho mục tiêu khác biệt.

## 12. Áp dụng trong kiểm thử thủ công và tự động

### 12.1. Kiểm thử thủ công

Ca trừu tượng giúp kiểm thử viên hiểu mục tiêu và các biến thể cần khám phá. Checklist hoặc test charter có thể mô tả điều kiện tổng quát. Khi thực hiện, kiểm thử viên ghi dữ liệu cụ thể, trạng thái, môi trường và kết quả thực tế vào execution record.

Ví dụ, charter áp dụng mã giảm giá ở dưới, đúng và trên ngưỡng được cụ thể hóa bằng ba giỏ hàng có giá trị 499.999, 500.000 và 500.001 VND. Người thực hiện ghi mã giỏ hàng và kết quả từng lần.

### 12.2. Kiểm thử tự động theo dữ liệu

Ca trừu tượng có thể trở thành test template hoặc hàm kiểm thử có tham số. Mỗi bộ dữ liệu tạo thành một lần thực thi cụ thể.

~~~python
def test_shipping_fee(order_total, expected_fee):
    actual_fee = calculate_shipping_fee(order_total)
    assert actual_fee == expected_fee

test_data = [
    (499_999, 30_000),
    (500_000, 0),
    (500_001, 0),
]

for total, expected in test_data:
    test_shipping_fee(total, expected)
~~~

Trong ví dụ, logic kiểm thử là template; mỗi cặp order_total và expected_fee là một bộ dữ liệu cụ thể. Framework có thể tạo một test result riêng cho từng hàng để báo cáo chính xác trường hợp nào PASS hoặc FAIL.

### 12.3. Khi nào nên tách test ID?

Tạo ID riêng khi:

- Trường hợp kiểm tra một phân vùng hoặc quy tắc khác.
- Expected result khác và cần báo cáo độc lập.
- Có rủi ro hoặc mức ưu tiên khác.
- Cần truy vết một defect cụ thể.
- Có thể được chọn chạy độc lập trong suite.

Có thể dùng cùng một test template khi chỉ thay dữ liệu có cấu trúc và mục tiêu vẫn như nhau. Cần bảo đảm hệ thống báo cáo vẫn giữ được từng bộ dữ liệu và kết quả.

### 12.4. Không tự động hóa một oracle chưa rõ

Trước khi chuyển ca trừu tượng thành script, xác nhận công thức và expected result. Nếu quy tắc còn mơ hồ, tự động hóa sẽ làm việc chạy lặp lại nhanh hơn nhưng không làm kết luận đúng hơn. Làm rõ yêu cầu trước hoặc đánh dấu giả định chưa được xác nhận.

## 13. Đánh giá bao phủ ở cả hai mức

Đánh giá bao phủ cần xem cả điều kiện tổng quát và các trường hợp cụ thể đã được thực thi.

### 13.1. Bao phủ ca trừu tượng

Đặt câu hỏi:

- Mỗi yêu cầu hoặc rủi ro có ca trừu tượng tương ứng chưa?
- Các quy tắc tích cực, tiêu cực và ngoại lệ có được mô tả không?
- Các phân vùng và giá trị biên quan trọng đã có trong thiết kế chưa?
- Có điều kiện hoặc nhánh nào chưa có test condition?

### 13.2. Bao phủ ca cụ thể

Đặt câu hỏi:

- Các ca cụ thể đại diện cho từng phân vùng đã được tạo chưa?
- Dữ liệu có thực sự thỏa điều kiện trừu tượng không?
- Các ca đã được chạy trên build và môi trường nào?
- Ca nào PASS, FAIL, BLOCKED hoặc NOT RUN?
- Dữ liệu có bị trùng, hết hạn hoặc không còn tái lập được không?

### 13.3. Ví dụ ma trận bao phủ

| Quy tắc | Ca trừu tượng | Ca cụ thể | Trạng thái | Khoảng trống |
| --- | --- | --- | --- | --- |
| Mã hợp lệ, đơn đủ điều kiện | ATC-COUPON-01 | TC-014, TC-016, TC-017 | PASS | Chưa thử nhiều nhóm sản phẩm |
| Đơn dưới ngưỡng | ATC-COUPON-02 | TC-015 | PASS | Chưa kiểm tra ngưỡng theo tiền tệ khác |
| Mã hết hạn | ATC-COUPON-03 | TC-018 | PASS | Chưa kiểm tra đúng thời điểm chuyển ngày |
| Mã hết lượt | ATC-COUPON-04 | TC-019 | BLOCKED | Fixture không reset được số lượt |
| Không cộng dồn mã | ATC-COUPON-05 | TC-020 | NOT RUN | Chưa có dữ liệu mã thứ hai |

Ma trận giúp phân biệt thiếu thiết kế với thiếu dữ liệu hoặc thiếu thực thi. Không tính một ca trừu tượng là đã được xác minh chỉ vì nó đã được viết; cũng không xem nhiều ca cụ thể cùng một phân vùng là bao phủ đầy đủ mọi quy tắc.

### 13.4. Ưu tiên theo rủi ro

Khi nguồn lực hạn chế, ưu tiên các ca cụ thể có thể phát hiện hậu quả lớn:

- Sai tiền, sai trạng thái giao dịch hoặc tạo bản ghi trùng.
- Bỏ qua kiểm tra quyền hoặc truy cập dữ liệu không đúng phạm vi.
- Điều kiện biên có thể thay đổi quyết định nghiệp vụ.
- Luồng phổ biến có lịch sử defect.
- Tổ hợp điều kiện có nhiều phụ thuộc.

Ghi rõ lý do nếu một phân vùng hoặc trường hợp cụ thể chưa được thực hiện. Số lượng test case lớn không tự chứng minh mức bao phủ rủi ro cao.

## 14. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Ca trừu tượng chỉ ghi kiểm tra chức năng | Không có hành vi hoặc quy tắc rõ ràng | Nêu điều kiện, hành động, oracle và hậu điều kiện |
| Ca cụ thể thiếu dữ liệu hoặc môi trường | Người khác không thể tái lập | Ghi giá trị, ID, phiên bản và trạng thái ban đầu |
| Dùng một dữ liệu cho mọi phân vùng | Bỏ sót nhánh hoặc biên | Cụ thể hóa dữ liệu đại diện cho từng nhóm |
| Ghi expected result theo phỏng đoán | Có thể đánh giá sai sản phẩm | Xác nhận oracle từ yêu cầu hoặc quy tắc độc lập |
| Ca trừu tượng và ca cụ thể không liên kết | Khó truy vết và cập nhật khi yêu cầu đổi | Dùng ID và ma trận liên kết |
| Thay dữ liệu nhưng không tạo execution record mới | Không biết kết quả thuộc bộ dữ liệu nào | Ghi từng lần chạy và dữ liệu đã dùng |
| Gộp nhiều trường hợp vào một test không phân biệt kết quả | Khó xác định biến thể nào thất bại | Tách kết quả theo tham số hoặc test ID |
| Giữ dữ liệu trạng thái dùng chung | Kết quả phụ thuộc thứ tự chạy | Cô lập fixture và dọn dữ liệu |
| Chỉ đếm số ca cụ thể | Bao phủ bị thổi phồng bởi nhiều ca trùng | Đánh giá theo yêu cầu, quy tắc, phân vùng và rủi ro |
| Sửa ca cũ mà không lưu lịch sử | Mất khả năng diễn giải kết quả trước đó | Phiên bản hóa và giữ liên kết lịch sử |

## 15. Mẫu thiết kế ca trừu tượng và ca cụ thể

### 15.1. Mẫu ca trừu tượng

~~~text
Abstract Test ID:
Tên / mục tiêu:
Yêu cầu và rủi ro:
Tác nhân / phạm vi:
Tiền điều kiện tổng quát:
Tham số và miền dữ liệu:
Ràng buộc giữa các tham số:
Các bước ở mức nghiệp vụ:
Expected result / oracle:
Hậu điều kiện:
Các phân vùng / nhánh cần cụ thể hóa:
~~~

### 15.2. Mẫu ca cụ thể

~~~text
Concrete Test ID:
Abstract Test ID:
Tên ca:
Build / môi trường / cấu hình:
Tài khoản / vai trò:
Tiền điều kiện có thể thiết lập:
Dữ liệu đầu vào cụ thể:
Các bước thực hiện:
Expected result cụ thể:
Trạng thái và dữ liệu cần quan sát:
Hậu điều kiện / cách dọn dẹp:
Ưu tiên / bằng chứng:
~~~

### 15.3. Mẫu ghi nhận lần chạy

~~~text
Execution ID:
Concrete Test ID:
Ngày giờ:
Build / môi trường:
Dữ liệu thực tế đã dùng:
Người hoặc worker thực hiện:
Actual result:
PASS / FAIL / BLOCKED / NOT RUN:
Log / ảnh / request ID / liên kết bằng chứng:
Defect liên quan:
Ghi chú sai khác so với thiết kế:
~~~

Ba mẫu này tách mục tiêu thiết kế, dữ liệu thực thi và kết quả từng lần chạy. Có thể gộp chúng trong công cụ quản lý test nếu các trường và liên kết vẫn được lưu rõ.

## 16. Checklist trước khi đưa ca vào bộ kiểm thử

1. **Mục tiêu:** Ca trừu tượng mô tả một hành vi hoặc rủi ro cụ thể chưa?
2. **Căn cứ:** Có yêu cầu hoặc quy tắc được xác nhận làm oracle không?
3. **Điều kiện:** Tiền điều kiện và ràng buộc dữ liệu có rõ không?
4. **Phân vùng:** Các nhóm hợp lệ, không hợp lệ và biên quan trọng đã được xét chưa?
5. **Cụ thể hóa:** Mỗi ca cụ thể có giá trị, tài khoản, trạng thái và môi trường đủ rõ không?
6. **Expected result:** Kết quả có thể tính hoặc quan sát độc lập không?
7. **Truy vết:** Có liên kết giữa yêu cầu, ca trừu tượng, ca cụ thể và lần chạy không?
8. **Tái lập:** Dữ liệu có thể tạo lại hoặc reset không?
9. **Cô lập:** Các ca có xung đột dữ liệu khi chạy song song không?
10. **Báo cáo:** Có thể biết chính xác bộ dữ liệu nào PASS, FAIL hoặc BLOCKED không?
11. **Bảo trì:** Khi yêu cầu thay đổi, có thể xác định ca nào cần cập nhật không?
12. **Rủi ro:** Các trường hợp chưa chạy có được nêu cùng lý do không?

## 17. Bài tập tự kiểm tra

Một hệ thống cho phép người dùng chuyển tiền giữa hai tài khoản nội bộ. Quy tắc giả định:

- Người chuyển phải đăng nhập và có quyền giao dịch.
- Số tiền phải lớn hơn 0 và không vượt số dư khả dụng.
- Tài khoản nhận phải tồn tại và đang hoạt động.
- Khi chuyển thành công, tài khoản nguồn giảm và tài khoản nhận tăng cùng một số tiền.
- Gửi lại cùng mã yêu cầu không được tạo giao dịch trùng.

Hãy viết một ca kiểm thử trừu tượng cho chuyển tiền thành công, sau đó cụ thể hóa thành một ca với dữ liệu xác định. Tiếp tục tạo các trường hợp cụ thể cho số tiền bằng 0, số tiền vượt số dư, tài khoản nhận không hoạt động và gửi lại cùng mã yêu cầu.

<details>
<summary>Gợi ý đáp án</summary>

**Ca trừu tượng ATC-TRANSFER-01 — Chuyển tiền hợp lệ**

- Tiền điều kiện: người chuyển đã xác thực và được phép giao dịch; tài khoản nguồn có số dư khả dụng lớn hơn hoặc bằng số tiền chuyển; tài khoản nhận đang hoạt động.
- Dữ liệu trừu tượng: amount > 0, amount <= available_balance, recipient_status = active, request_id duy nhất.
- Hành động: gửi yêu cầu chuyển tiền.
- Kết quả: giao dịch được chấp nhận; số dư nguồn giảm và số dư nhận tăng cùng số tiền; giao dịch có định danh và trạng thái phù hợp.

**Ca cụ thể TC-TRANSFER-001**

- Tài khoản nguồn: ACC-TEST-101, số dư khả dụng 2.000.000 VND.
- Tài khoản nhận: ACC-TEST-202, trạng thái hoạt động, số dư 500.000 VND.
- Số tiền: 300.000 VND.
- Request ID: REQ-TRANSFER-001.
- Mong đợi: giao dịch thành công; số dư nguồn còn 1.700.000 VND; số dư nhận thành 800.000 VND; chỉ có một giao dịch cho request ID đó.

Các ca tiêu cực cần dữ liệu riêng để chứng minh hệ thống từ chối đúng và không thay đổi số dư. Với retry, gửi lại cùng request ID và xác minh không có lần ghi nợ hoặc ghi có thứ hai. Đây là các ca cụ thể khác nhau được thiết kế từ cùng nhóm quy tắc chuyển tiền.

</details>

## Ghi nhớ

Ca kiểm thử trừu tượng mô tả hành vi, quy tắc và ràng buộc dữ liệu ở mức tổng quát. Ca kiểm thử cụ thể gán các giá trị, tài khoản, trạng thái và môi trường để có thể thực thi, tái lập và đánh giá. Một ca trừu tượng có thể sinh nhiều ca cụ thể để bao phủ các phân vùng, giá trị biên và nhánh rủi ro. Hãy giữ liên kết giữa yêu cầu, ca trừu tượng, ca cụ thể và từng lần chạy; dùng expected result độc lập; quản lý dữ liệu có thể thay đổi; và báo cáo rõ phần đã chạy, chưa chạy cùng giới hạn của bằng chứng.
