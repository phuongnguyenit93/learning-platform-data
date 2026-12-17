# Xử lý dòng có giá bằng không, quà tặng và ưu đãi vượt giá trị hàng

> **Trọng tâm:** Đặc tả căn cứ của dòng 0đ, quyền quà và trần ưu đãi ở đúng dòng, lượng và giai đoạn mua. **Nguyên tắc cốt lõi:** Không biến giá thiếu thành miễn phí, ưu đãi không dùng thành tiền khách được nhận, hoặc giá tham chiếu quà thành nghĩa vụ hoàn.

## Mục tiêu học tập

- Phân loại được giá 0 hợp lệ, giảm hết tiền hàng, dòng quà và số còn thu 0 do nguồn thanh toán.
- Thiết kế tập xét ngưỡng, tập hưởng và tập phân bổ để quà không tự tạo quyền, dòng tiền không âm.
- Tính được mức giảm thực tế, phần ưu đãi không dùng, phí và tổng nghĩa vụ của giỏ có dòng 0đ.
- Viết được kết quả nghiệm thu cho quà cuối, đơn không cần thu, yêu cầu gửi lại và phản hồi giỏ lỗi thời.
- Đối chiếu được lượng hủy/trả và nghĩa vụ hoàn theo dòng lịch sử mà không truy thu quà ngoài chính sách đã chấp nhận.

Một chai dầu gội giá 0đ trong giỏ có thể là một quà tặng hợp lệ, một sản phẩm đang được bán miễn phí, một dòng đã được giảm 100% hoặc một lỗi chưa tìm được giá. Bốn tình huống có thể cùng hiển thị số không nhưng không có cùng quyền mua, lượng giữ chỗ hay cách hoàn tiền. Nếu chỉ kiểm tra tổng thanh toán, cửa hàng có thể vô tình cho đặt hàng chưa có giá, bán vượt quà cuối hoặc hoàn tiền mặt cho phần khách chưa từng trả.

Bài học tập trung vào hợp đồng nghiệp vụ cho **từng dòng giỏ và dòng đơn**: khi nào số không là hợp lệ, ưu đãi được giảm tới đâu, quà được cấp theo điều kiện nào và bằng chứng nào phải được giữ khi đơn thay đổi. Các mức giá, ngưỡng, phí và chính sách trong bài là dữ kiện giả định của cửa hàng phục vụ học tập, không phải quy định pháp luật hay mặc định của một nền tảng cụ thể.

## 1. Phân biệt các nguyên nhân tạo ra giá trị bằng không

Không nên dùng duy nhất `amount = 0` để quyết định một dòng được miễn phí. Cần biết số đó thuộc tầng tiền nào và tại sao nó bằng không.

| Tình huống | Dữ kiện cần có | Ý nghĩa đối với đặt hàng |
|---|---|---|
| Giá bán được công bố bằng 0 | Chào bán xác định, phiên bản giá, thời hạn và quyền nhận hàng miễn phí | Có thể mua nếu mọi điều kiện khác đều đạt |
| Giá bán dương, giảm trực tiếp 100% | Giá nền, chương trình hợp lệ và số tiền giảm thực tế | Dòng có thực trả tiền hàng bằng 0, nhưng vẫn có lịch sử giá và ưu đãi |
| Quà theo điều kiện giỏ | Mã chương trình, điều kiện đạt, SKU quà, lượng được cấp, lựa chọn của khách nếu cần | Chỉ được cấp trong phạm vi quyền quà được xác nhận |
| Dòng thanh toán bằng số dư/thẻ quà tặng | Tiền hàng vẫn dương; nguồn trả tiền bù nghĩa vụ | Không phải hàng miễn phí hoặc giảm giá 100% |
| Chưa tìm được giá | Kết quả chưa xác định hoặc thiếu cấu hình, không phải giá 0 được duyệt | Không nhận đơn theo số 0 giả |
| Dòng có số lượng 0 | Dòng đã bỏ hoặc đầu vào không hợp lệ theo hợp đồng | Không phải một món quà giá 0, không giữ hàng |
| Giá âm hoặc giảm vượt tiền hàng | Xung đột dữ liệu/quy tắc nếu chưa có nghiệp vụ riêng | Không dùng số âm để lặng lẽ bù tiền cho dòng khác |

Một giá trị `null`, một lỗi truy vấn giá và giá 0 đã công bố phải đi qua ba nhánh khác nhau. Đổi giá thiếu thành 0 để giao diện không trống là thay đổi quyền lợi thật, không chỉ là xử lý trình bày.

Cũng cần tách **đơn giá bán bằng 0** khỏi **tiền hàng thực trả bằng 0**. Dòng có giá bán 200.000đ và được giảm 200.000đ không giống dòng có giá bán được khai báo là 0đ. Khách đều không trả tiền hàng cho dòng đó, nhưng điều kiện ưu đãi, hạn mức sử dụng, báo cáo và bằng chứng quyết định khác nhau. Dù trình bày theo cách nào, không được ghi giảm hai lần.

### 1.1. Giá bằng không không loại bỏ các ràng buộc còn lại

Một dòng 0đ vẫn có thể cần địa chỉ, có giới hạn mỗi người một chiếc, chỉ phục vụ một khu vực, có hạn sử dụng, cần giữ tồn hoặc không được giao cùng mặt hàng khác. Một món quà chỉ còn một chiếc vẫn là một chiếc, không phải lượng vô hạn vì doanh thu của dòng bằng không.

Ngược lại, nhãn “quà tặng” không đủ để bỏ qua quyền hiển thị và quyền bán. SKU đã bị chặn chất lượng không trở thành hàng được phép giao chỉ vì được tặng kèm. Một yêu cầu gửi SKU quà từ giao diện cũ vẫn phải được đánh giá tại điểm chấp nhận có thẩm quyền.

## 2. Chốt đơn vị dòng và các tầng tiền trước khi tính

Dòng giao dịch tối thiểu cần xác định được sản phẩm/biến thể, chủ thể chào bán, đơn vị bán, số lượng, vai trò dòng và quan hệ với chương trình. Cùng một SKU có thể xuất hiện dưới dạng một chiếc mua trả tiền và một chiếc quà. Nếu hai dòng có căn cứ giá hoặc quyền xử lý khác nhau, gộp chúng thành một dòng không phân biệt sẽ làm mất căn cứ hoàn tiền.

Ví dụ, khách mua một bình B giá 200.000đ và được tặng thêm một B có thực trả 0đ. Ghi đơn giản “B, số lượng 2, đơn giá 100.000đ” có thể làm người xử lý hiểu nhầm mỗi chiếc đều có quyền hoàn 100.000đ. Đặc tả cần lựa chọn rõ một trong hai mô hình:

- Giữ hai dòng: B mua, lượng một, thực trả 200.000đ; B quà, lượng một, thực trả 0đ; liên kết cùng chương trình.
- Giữ một nhóm quyền lợi có phân bổ rõ tới từng đơn vị, nếu chương trình thật sự định nghĩa hai chiếc cùng chia giá và chính sách trả dựa trên phân bổ đó.

Không tự chuyển từ mô hình “mua một, tặng một dòng quà” sang mô hình “hai chiếc cùng được giảm 50%”. Cần bảo toàn đúng chương trình đã được khách chấp nhận.

### 2.1. Từ điển tiền tối thiểu

| Thành phần | Câu hỏi nó trả lời | Điều cần kiểm soát |
|---|---|---|
| Giá tham chiếu | Con số so sánh được công bố với khách là gì? | Không tự cộng vào nghĩa vụ phải trả |
| Tiền hàng nền | Giá áp dụng cho đúng lựa chọn mua nhân lượng hợp lệ là bao nhiêu? | Giá 0 cần có nguồn và quyền hợp lệ |
| Giảm trực tiếp | Dòng được giảm theo chương trình riêng bao nhiêu? | Không vượt phần tiền được phép giảm |
| Tiền sau giảm dòng | Dòng còn giá trị nào trước ưu đãi giỏ? | Là một cơ sở xét ngưỡng có thể được chọn |
| Giảm cấp giỏ phân bổ | Phần giảm của giỏ gắn vào dòng này là bao nhiêu? | Đúng tập hưởng, không chia vào dòng 0 nếu không có cơ sở dương |
| Tiền hàng thực trả | Phần tiền hàng khách có nghĩa vụ trả cho dòng | Không âm; được giữ làm căn cứ xử lý sau mua |
| Thuế/phí | Khoản ngoài hoặc thành phần đã gồm trong giá theo hợp đồng giả định | Không mặc nhiên bằng 0 chỉ vì có quà |
| Nguồn thanh toán | Nghĩa vụ được đáp ứng bằng nguồn nào? | Không ghi thành giảm giá, không mất dấu khi hoàn |

Trong các ví dụ chính của bài, giá đã là tiền hàng cuối cùng và không có thuế tách riêng. Phí giao được trình bày riêng. Nếu một triển khai có thuế của quà, cơ sở tính thuế hoặc nghĩa vụ chứng từ riêng, phải bổ sung chính sách đã được người có thẩm quyền xác nhận cho thị trường đó, không suy từ phép tính tiền hàng bằng 0.

## 3. Lập hợp đồng cho quà tặng thay vì chỉ thêm một SKU

Quà tặng là một quyền có điều kiện và có vòng đời. Cần mô tả được ai được nhận, trong giỏ nào, được nhận bao nhiêu, trong hạn nào và điều gì xảy ra khi dữ kiện đổi.

### 3.1. Tách tập xét điều kiện, tập hưởng và tập phân bổ

Ba tập này không nhất thiết giống nhau:

1. **Tập đóng góp điều kiện:** những dòng và lượng được dùng để đạt ngưỡng.
2. **Tập hưởng quyền lợi:** dòng quà hoặc dòng mua được giảm theo chương trình.
3. **Tập nhận phân bổ tiền giảm:** những dòng có cơ sở tiền được chọn để chia khoản giảm.

Chương trình “mua từ 350.000đ tiền hàng trước giảm giỏ, nhận một túi G” có thể xét A và B, cấp G, nhưng chỉ phân bổ voucher cho A và B. G không được tự tính giá tham chiếu 60.000đ vào ngưỡng để chính nó giúp giỏ đạt quyền nhận G.

Nếu cửa hàng muốn quà của chương trình trước đóng góp vào điều kiện của chương trình sau, phải có thứ tự và căn cứ tiền được định nghĩa riêng. Không xây một vòng lặp trong đó thêm G làm đạt ngưỡng, đạt ngưỡng lại sinh thêm G vô hạn.

### 3.2. Các quyết định phải được chốt

| Câu hỏi | Ví dụ câu trả lời đủ để kiểm thử |
|---|---|
| Quà gắn với ai? | Một quyền quà trên mỗi đơn được chấp nhận của tài khoản đủ điều kiện |
| Xét ngưỡng bằng tiền nào? | Tiền A/B sau giảm dòng, trước voucher giỏ; không gồm quà, thuế tách riêng và phí giao |
| Số lượng quà thế nào? | Tối đa một G, không nhân theo mỗi 350.000đ |
| Khi có nhiều quà để chọn? | Khách chọn một SKU trong danh sách còn hợp lệ, chưa chọn thì chưa xác nhận quà |
| Hết quà thì sao? | Báo hết quà và cho khách quyết định tiếp tục không quà; không tự đổi quà |
| Quà có cần giữ tồn? | Có, giữ cùng lần chấp nhận quyền mua; một G không được cam kết cho hai đơn |
| Đổi giỏ trước nhận đơn? | Đánh giá lại và trình bày mất/thay quyền quà trước xác nhận |
| Hủy trước giao sau nhận đơn? | Theo chính sách đã chấp nhận, ra quyết định riêng cho quà còn chưa giao |
| Trả sau giao? | Theo chính sách quà của đơn gốc, không tự định giá quà để truy thu |
| Mua lại/gửi lại yêu cầu? | Cùng ý định đã nhận trả kết quả cũ; không cấp thêm một quyền quà |

Nếu chương trình có hạn mức cả chiến dịch hoặc mỗi khách, phải tính cả quyền giữ còn hiệu lực theo chính sách, không chỉ đếm đơn đã giao. Nếu không, một khách có thể mở nhiều đơn chờ để giữ vượt suất quà cho phép.

### 3.3. Quà phải có dòng thực hiện được

Dòng quà cần mã định danh và lượng để kho biết soạn gì, vận chuyển biết giao gì và hỗ trợ biết món nào thiếu/hỏng. “Tặng túi” trong ghi chú không thay cho dòng hàng được quản lý.

Giá tham chiếu của quà có thể hữu ích để giải thích chương trình, nhưng chỉ được hiển thị khi có căn cứ hợp lệ. Không tự dựng giá trị cao để phóng đại tiết kiệm. Dữ liệu này không tạo quyền hoàn tiền mặt bằng giá tham chiếu.

## 4. Giới hạn ưu đãi theo giá trị của đúng phần hàng được hưởng

Giả sử một ưu đãi giảm số tiền cố định. Cần phân biệt **mức được quảng bá**, **mức được yêu cầu áp dụng** và **số tiền thực tế được giảm**.

Với chính sách giả định “giảm tối đa đến hết tiền hàng hợp lệ, phần dư không chuyển thành tiền hay tín dụng”, có thể biểu diễn:

```text
E = tổng cơ sở còn được giảm của các dòng đủ quyền hưởng
R = số tiền giảm mà quy tắc đề nghị cho lần tính này
D = min(max(R, 0), E)
Phần ưu đãi không dùng = max(R - D, 0)
```

Công thức này chỉ áp dụng sau khi quyền dùng mã, ngưỡng, thời hạn và quyền kết hợp đã đạt. `min()` không thể chữa một voucher vốn không được phép dùng. Với dữ liệu cấu hình giảm âm, cần báo lỗi cấu hình theo hợp đồng; không âm thầm diễn giải thành phụ phí hoặc coi là mức giảm bình thường.

Ví dụ, cơ sở hàng hợp lệ 80.000đ, mã cố định 100.000đ được quyền dùng và không có ngưỡng tối thiểu. Cửa hàng áp dụng giảm 80.000đ, tiền hàng còn 0đ; 20.000đ còn lại không làm phí giao âm, không trả tiền cho khách và không biến thành số dư dùng lần sau. Thông điệp phù hợp là “Đã giảm 80.000đ, tối đa bằng tiền hàng được áp dụng”, không phải “Khách được nhận lại 20.000đ”.

Nếu chính sách là “mã chỉ dùng khi đủ giá trị để dùng trọn”, cùng dữ kiện phải bị từ chối sử dụng mã và trình bày lý do, không tự đổi sang chính sách cắt trần. Hai chính sách đều cần được đặc tả, nhưng không được trộn trong cùng một lần tính.

### 4.1. Trần có thể ở nhiều phạm vi

- Trần chương trình: tối đa 100.000đ cho lần áp dụng.
- Trần dòng: không giảm vượt cơ sở còn lại của dòng.
- Trần một đơn vị: nếu chương trình chỉ áp cho một chiếc, không giảm cả lượng ba chiếc.
- Trần tập hưởng: chỉ tiền hàng của nhà bán S1, không mượn giá trị S2.
- Trần kết hợp: giảm trực tiếp đã dùng một phần tiền, voucher chỉ giảm phần còn được phép.

Một giỏ có A thực trả trước voucher 50.000đ và B 200.000đ không tự cho mã dành riêng A giảm 100.000đ chỉ vì tổng giỏ là 250.000đ. Nếu hợp đồng là cắt trần theo A, giảm thực tế chỉ 50.000đ, B vẫn 200.000đ.

### 4.2. Phân bổ không được tạo dòng âm

Giả sử tập hưởng có A 60.000đ, B 40.000đ và quà G 0đ. Voucher cố định 150.000đ theo chính sách cắt trần chỉ giảm 100.000đ. Phân bổ theo tỷ trọng cơ sở dương cho A 60.000đ, B 40.000đ, G 0đ. Không chia đều 50.000đ cho ba dòng, khiến G âm và B âm.

Khi chương trình dùng quy tắc khác như thứ tự ưu tiên dòng hoặc giới hạn mỗi dòng, cần ghi rõ cách phân bổ và xử lý phần dư. Nếu một dòng chạm trần, phần còn lại chỉ chuyển sang những dòng còn đủ quyền và còn cơ sở; không chuyển sang quà 0đ hay dòng bị loại. Tổng phân bổ cuối cùng bằng mức giảm thực tế, không nhất thiết bằng mức quảng bá.

## 5. Tính giỏ có dòng 0đ và kiểm soát tổng cần trả

Với phạm vi minh họa không có thuế tách riêng:

```text
Tiền hàng thực trả của giỏ = tổng tiền hàng thực trả các dòng
Tổng nghĩa vụ = tiền hàng thực trả + phí hợp lệ - giảm dành riêng cho phí
Còn phải đáp ứng = tổng nghĩa vụ - nguồn thanh toán đã được ghi nhận hợp lệ
```

Không lấy ưu đãi tiền hàng còn dư trừ tiếp vào phí giao trừ khi chương trình có quyền giảm phí được khai báo riêng. Không cộng thuế lần hai vào giá đã gồm thuế, và không suy thuế 0 từ tiền hàng 0 nếu hợp đồng thuế chưa cho phép kết luận đó.

### 5.1. Tiền hàng 0đ nhưng đơn vẫn cần thu tiền

Giỏ có một món được giảm toàn bộ 80.000đ, phí giao 25.000đ, không có giảm phí. Tiền hàng bằng 0đ, tổng nghĩa vụ bằng 25.000đ. Nhãn “Miễn phí đơn hàng” là sai; có thể ghi “Tiền hàng 0đ; phí giao 25.000đ”. Nếu khách chưa nhập địa chỉ và phí chưa biết, không hiển thị tổng 0đ như số tiền đã chốt.

### 5.2. Tổng nghĩa vụ 0đ không có nghĩa được bỏ qua chấp nhận đơn

Khi cả tiền hàng và phí hợp lệ bằng 0đ, cửa hàng vẫn cần một lần xác nhận của khách và một điểm chấp nhận kiểm tra quyền, tồn, số lượng, địa bàn, hạn mức và suất ưu đãi. Không bắt khách thực hiện một giao dịch thu tiền ảo chỉ để đơn tiến tiếp.

Đặc tả phương thức hoàn tất cần phù hợp khả năng của hệ thống thanh toán được chọn: luồng không cần thu, phương thức được hỗ trợ hoặc chặn có giải thích nếu chưa hỗ trợ. Không tự thêm phụ phí, thu 1đ rồi hoàn, hoặc ghi một khoản thanh toán thành công không hề có. Một sổ trạng thái rõ có thể tách:

- Nghĩa vụ cần thu: 0đ.
- Không cần yêu cầu thu tiền: có.
- Đơn được chấp nhận: có, sau các kiểm tra còn lại.
- Khoản tiền thực thu: không phát sinh.

Tránh gọi “đã thanh toán bằng thẻ” nếu không có giao dịch thẻ. Báo cáo có thể phân loại đơn được đáp ứng nghĩa vụ bằng không, nhưng cần giữ nguyên sự thật về dòng tiền.

### 5.3. Nguồn trả tiền làm số còn trả 0 không biến hàng thành quà

Đơn có nghĩa vụ 300.000đ, được trả đủ bằng thẻ quà tặng/số dư theo hợp đồng, có số còn thu bên ngoài bằng 0đ. Tiền hàng thực trả vẫn 300.000đ, không phải giảm 300.000đ. Khi trả hàng, chính sách hoàn theo nguồn gốc phải xử lý khoản đã dùng; không được kết luận “khách trả 0đ nên không được hoàn” chỉ vì màn hình không thu thêm tiền thẻ.

## 6. Sản phẩm mẫu: một quà 0đ trong giỏ có voucher

### 6.1. Dữ kiện và chính sách giả định

Cửa hàng bán A giá 150.000đ/chiếc và B giá 100.000đ/chiếc. Khách chọn hai A và một B. Quà G là một túi có giá tham chiếu được công bố có căn cứ 60.000đ, nhưng được cấp dưới dạng **dòng quà riêng có giá bán và thực trả 0đ**. Không có giảm trực tiếp và không có thuế tách riêng trong ca này.

Chính sách được chọn:

1. Một G cho giỏ có tiền A/B trước voucher từ 350.000đ; mỗi đơn tối đa một G. Quà không đóng góp vào ngưỡng và không nhận phân bổ voucher.
2. Voucher V100 giảm cố định 100.000đ cho A/B từ 250.000đ trước voucher; phân bổ theo tỷ trọng tiền hàng hợp lệ; cho phép kết hợp G.
3. Phí giao cố định 30.000đ cho đơn trong địa bàn đã xác nhận, kể cả có quà. Không có giảm phí.
4. Đơn chỉ được chấp nhận nguyên giỏ sau khi giữ đủ A/B/G và xác nhận được quyền chương trình. Nếu không giữ được G, báo khách chọn tiếp tục không quà hoặc dừng; không tự nhận đơn khác với xác nhận ban đầu.
5. Sau giao, nếu khách trả một phần đã được chấp thuận, ưu đãi phân bổ của hàng giữ lại được bảo lưu; quà đã cấp được giữ. Không truy thu giá tham chiếu G do ngưỡng sau trả giảm.
6. Phí giao không hoàn trong nhánh trả một A của ví dụ. Đơn đã thu đủ bằng một nguồn thẻ; chưa có hoàn trước đó. Việc chấp thuận trả hàng và kết quả hoàn tiền là hai sự kiện riêng.

### 6.2. Giỏ được chấp nhận và phép đối chiếu

| Dòng | Lượng | Tiền hàng nền | Cơ sở nhận voucher | Giảm phân bổ | Thực trả tiền hàng |
|---|---:|---:|---:|---:|---:|
| A mua | 2 | 300.000đ | 300.000đ | 75.000đ | 225.000đ |
| B mua | 1 | 100.000đ | 100.000đ | 25.000đ | 75.000đ |
| G quà | 1 | 0đ | 0đ | 0đ | 0đ |
| **Tổng** | | **400.000đ** | **400.000đ** | **100.000đ** | **300.000đ** |

Giỏ đạt ngưỡng nhận G vì A/B là 400.000đ, không phải 460.000đ. Tổng nghĩa vụ là 300.000đ tiền hàng cộng 30.000đ phí giao, bằng **330.000đ**. Giá tham chiếu G không được cộng vào tiền hàng trước giảm rồi vừa giảm 60.000đ vừa tạo dòng quà 0đ; cách đó dễ phóng đại “giảm tiền” và làm sai tập nhận phân bổ.

Nếu cửa hàng muốn trình bày giá trị quà, có thể tách “Quà G, giá tham chiếu 60.000đ, thực trả 0đ” với “Voucher đã giảm 100.000đ” theo chính sách hiển thị. Không gọi 160.000đ là khoản tiền có thể được hoàn. Chỉ khoản khách thật sự phải trả và đã trả mới là căn cứ nghĩa vụ tiền, trong phạm vi chính sách áp dụng.

### 6.3. Khách bỏ một A trước khi đơn được chấp nhận

Đây là nhánh độc lập, chưa có đơn và chưa thu tiền. Giỏ mới có một A và một B, tiền hàng trước voucher 250.000đ. V100 vẫn đủ ngưỡng, nhưng G không còn đủ ngưỡng 350.000đ.

| Thành phần | Kết quả giỏ mới |
|---|---:|
| A nền | 150.000đ |
| B nền | 100.000đ |
| Voucher phân bổ cho A | 60.000đ |
| Voucher phân bổ cho B | 40.000đ |
| A thực trả | 90.000đ |
| B thực trả | 60.000đ |
| G | Bỏ khỏi đề nghị mua vì mất quyền, không giữ quà |
| Phí giao | 30.000đ |
| **Tổng cần khách xác nhận lại** | **180.000đ** |

Không lấy đơn giá thực trả 112.500đ/chiếc từ giỏ cũ để tính nhánh này. Trước cam kết, giỏ thay đổi và toàn bộ quyền cùng phân bổ liên quan được tính lại. Cần thông báo mất quà và tổng mới trước khi nhận đơn, không lặng lẽ giữ G hoặc biến G thành một món bán 60.000đ.

### 6.4. Khách trả một A sau khi đơn gốc đã giao

Trong nhánh đơn gốc đã chấp nhận, thu 330.000đ và giao đủ, thực trả dòng A là 225.000đ cho hai chiếc. Phân bổ bằng nhau cho hai đơn vị, mỗi chiếc 112.500đ. Một A được chấp thuận trả, số tiền hàng phải hoàn là **112.500đ**, không phải giá bán nền 150.000đ và không phải con số 90.000đ của giỏ mới ở nhánh trước.

Sau khi bên thanh toán xác nhận hoàn thành công:

```text
Tiền đã thu:                          330.000đ
Tiền đã hoàn thành công:              112.500đ
Tiền còn giữ ròng:                    217.500đ
  Một A còn giữ:                     112.500đ
  Một B còn giữ:                      75.000đ
  Phí giao không hoàn theo giả định:   30.000đ
  Quà G:                                   0đ
```

G vẫn được giữ theo chính sách của đơn gốc. Không cộng 60.000đ vào khoản phải trả mới và không trừ 60.000đ khỏi tiền hoàn. Nếu cửa hàng áp dụng một chính sách khác về thu hồi quà khi trả hàng, chính sách đó phải được định nghĩa và kiểm tra tính phù hợp trước, được lưu theo đơn đã chấp nhận và có luồng xử lý hàng rõ ràng; không tự suy từ ngưỡng tính của giỏ hiện tại.

Nếu khách trả riêng G, yêu cầu vẫn cần mã dòng, lượng và kết quả tiếp nhận hàng. Khoản hoàn tiền hàng của G bằng 0đ. Không sinh một khoản chuyển tiền 0đ giả và không hoàn 60.000đ giá tham chiếu. Hàng G nhận lại chỉ trở về tồn được bán/cấp sau bước kiểm tra phù hợp, không phải ngay khi khách gửi yêu cầu trả.

### 6.5. Gói quy tắc đầu-cuối để bàn giao và kiểm thử

Gắn bộ dữ kiện ở mục 6.1 với giỏ C1 gồm A × 2, B × 1 và G × 1; khách đã chọn nhận G. Quyền V100 và quyền quà đều hợp lệ, hàng đủ cho nhánh chính. Ghi quyết định nhận thành đơn O1 với ý định R1; chỉ sau khi có bằng chứng thu thành công một khoản 330.000đ mới ghi đã thu đủ. O1 được giao đủ trước khi phát sinh yêu cầu trả một A. Các nhánh trước nhận ở mục 6.3 và tranh quà dưới đây là các lần chạy độc lập, không làm giảm lượng hoặc tiền của O1.

| Quy tắc | Given — dữ kiện | When — sự kiện | Then — đầu ra và bằng chứng nghiệm thu |
|---|---|---|---|
| ZERO-01 — Xác nhận phương án | C1 có cơ sở A/B 400.000đ, quyền G và V100 đạt | Khách xác nhận C1, giữ đủ hàng/quyền và hệ thống chấp nhận R1 | Một O1 có A thực trả 225.000đ, B 75.000đ, G 0đ; phí 30.000đ; nghĩa vụ 330.000đ. Lưu vai trò dòng, tập hưởng, phân bổ, phiên bản chương trình và mã giữ tương ứng |
| ZERO-02 — Kết quả thu | O1 đã nhận, một yêu cầu thu 330.000đ đang xử lý | Bên thanh toán xác nhận thành công; cùng kết quả đến hai lần | Một khoản thu thành công 330.000đ với tham chiếu gốc; không thu thêm, không cấp G lần hai và không làm tăng lượng giữ |
| ZERO-03 — Gửi lại ý định | R1 đã được nhận với đúng C1 | Khách gửi R1 cùng nội dung; hoặc dùng R1 nhưng giảm A còn một | Cùng nội dung trả O1 và trạng thái hiện hành, không tạo đơn mới. Nội dung đổi bị nhận diện xung đột; phải qua luồng thay đổi được xác nhận, không sửa O1 theo giỏ mới |
| ZERO-04 — Trả phần có tiền | O1 đã giao đủ và đã thu 330.000đ; một A được chấp thuận trả; chưa hoàn trước đó | Tạo nghĩa vụ RF1 gắn O1, dòng A và lượng một | RF1 có tiền hàng 112.500đ từ phân bổ gốc. G vẫn được giữ, phí không hoàn; trước xác nhận tiền chỉ ghi phải hoàn/đang xử lý, không ghi đã hoàn |
| ZERO-05 — Kết quả hoàn | RF1 đang được xử lý | Nhận một xác nhận thành công 112.500đ rồi nhận lại cùng xác nhận | Hoàn lũy kế 112.500đ một lần; thu ròng 217.500đ, đúng tổng A còn 112.500đ + B 75.000đ + phí 30.000đ. Không tạo nghĩa vụ thứ hai cho cùng lượng |
| ZERO-06 — Trả riêng quà | G có thực trả 0đ; khách được chấp thuận trả G | Nhận và kiểm tra đúng một G | Theo dõi lượng hàng và kết quả kiểm tra; không có khoản hoàn tiền hàng 60.000đ hay giao dịch hoàn 0đ giả. Việc đưa G về tồn cấp lại cần kết luận phù hợp riêng |

**Vì sao chọn thiết kế này?**

1. **Giữ danh tính mua/quà:** G có mã dòng và vai trò riêng nên kho vẫn thực hiện đủ quyền lợi, trong khi bộ tiền không hiểu nhầm giá tham chiếu là giá đã thu. Cùng SKU xuất hiện ở hai vai trò cũng không bị chia bình quân giá tùy tiện.
2. **Tách cơ sở xét quyền khỏi tiền hưởng:** Ngưỡng quà lấy A/B trước voucher; mức thực trả lấy sau voucher. Nhờ đó 300.000đ tiền hàng cuối vẫn đi cùng một G hợp lệ, không cần cộng giá tham chiếu quà hoặc chạy lại ngưỡng sai thời điểm.
3. **Đóng băng phân bổ theo quyết định nhận:** Phần 112.500đ của một A được tái hiện từ O1, không lấy 90.000đ của giỏ sửa trước nhận. Điều này giữ đúng cả quyền hoàn và tiền của phần khách còn giữ.
4. **Tách bằng chứng hàng và tiền:** Chấp thuận trả, nhận lại hàng và hoàn thành công là ba việc khác nhau. Một lượng quà có thể được nhận lại dù không phát sinh tiền, còn RF1 có thể đang chờ trong khi việc kiểm tra hàng đã xong; mỗi việc có khóa chống lặp và kết quả của chính nó.

**Ngoại lệ độc lập — G còn một chiếc:** Đặt lại dữ liệu để A/B đủ cho hai người nhưng G chỉ còn một; hai khách đều xác nhận nguyên phương án có G. Chỉ một quyết định được cam kết một G. Yêu cầu không đủ quyền phải nhận thông báo thay đổi và không để sót giữ A/B hoặc suất V100 chưa cần cho đơn; không tự thu 330.000đ rồi coi đó là đã có quà. Nếu khách chọn tiếp tục không G, trình bày rõ phương án mới dù tổng tiền có thể vẫn là 330.000đ, lấy xác nhận phù hợp rồi nhận với căn cứ mới. Số tiền bằng nhau không làm hai quyền lợi trở thành cùng một nội dung.

## 7. Ca độc lập: mã lớn hơn giá trị hàng và đơn không cần thu

Khách chọn một Y giá 80.000đ. Mã K100 giảm cố định tối đa 100.000đ trên tiền Y, không yêu cầu ngưỡng, được quyền dùng một lần; phần dư không lưu, không hoàn thành tiền và không áp phí. Phí giao trong địa bàn này bằng 0đ. Tồn Y còn một chiếc; chiến dịch còn một quyền K100. Ca này độc lập với giỏ A/B/G.

Kết quả đề nghị: giảm thực tế 80.000đ, tiền Y 0đ, tổng nghĩa vụ 0đ; 20.000đ ưu đãi không dùng. Giao diện không được hiện tổng -20.000đ hoặc hứa cộng 20.000đ vào ví.

Hai khách cùng xác nhận trên dữ liệu cũ đều thấy Y và quyền mã. Tại điểm chấp nhận, tổng lượng giữ Y tối đa một và tổng quyền giữ mã tối đa một theo chính sách chiến dịch. Chỉ một yêu cầu có thể được nhận đủ điều kiện; yêu cầu thua không sinh đơn 0đ không có hàng. Nếu cùng yêu cầu thắng được gửi lại, trả đúng mã đơn và trạng thái hiện hành, không tạo thêm đơn, không dùng thêm mã và không gia hạn giữ hàng một cách ngầm định.

Sau khi đơn 0đ đã được nhận và giao, một yêu cầu trả Y được chấp thuận tạo nghiệp vụ hàng trả nhưng **không có tiền hàng đã thu để hoàn**. Có thể kết thúc nghĩa vụ tiền là “không phát sinh khoản hoàn”, không gọi đó là “đã hoàn 80.000đ”. Quyền dùng lại mã sau hủy hoặc trả là một quyết định độc lập của chương trình; không tự cộng 100.000đ vào tài khoản khách.

Nếu phí giao của cùng giỏ là 25.000đ thay vì 0đ, tổng phải trả là 25.000đ. Nếu phương thức thanh toán hiện được chọn không hỗ trợ khoản đó theo cấu hình hợp lệ, cần yêu cầu phương thức phù hợp hoặc dừng có giải thích; không tự tăng tổng để vượt ngưỡng kỹ thuật.

## 8. Bảo vệ quyền quà và tiền khi sự kiện đến đồng thời

### 8.1. Hai khách tranh món quà cuối

Tồn A/B có thể đủ cho nhiều người nhưng G chỉ còn một. Nếu chính sách đơn nguyên giỏ yêu cầu có G như khách đã xác nhận, nhận A/B thành đơn rồi mới cố cấp G là muộn. Cần một quyết định chấp nhận thống nhất theo hợp đồng: có đủ quyền và lượng cần cam kết thì nhận; không đủ thì trả kết quả rõ và giải phóng phần giữ chưa thành công.

Nếu cho phép khách tiếp tục không quà, phải có bước khách xác nhận phương án đó. Không coi dòng G “không ảnh hưởng tiền” nên có thể tự bỏ mà không báo. Quyền lợi không chỉ gồm tiền.

### 8.2. Khách gửi lại hoặc sửa nội dung với mã cũ

Mã chống lặp cần đại diện cho cùng ý định và nội dung đã xác nhận. Gửi lại cùng mã/cùng nội dung của đơn đã nhận trả kết quả cũ. Nếu khách đổi từ hai A thành một A, làm mất quyền G rồi vẫn dùng mã cũ, hệ thống phải nhận diện xung đột nội dung hoặc yêu cầu ý định mới theo hợp đồng; không trả một đơn khác với nội dung đã xác nhận.

Gửi lại kết quả cấp quà không cộng lượng G lần hai. Gửi lại kết quả hủy không giải phóng suất quà lần hai. Gửi lại kết quả hoàn thành công không tăng tiền hoàn lũy kế. Chống lặp phải bảo vệ từng tác động tương ứng, không chỉ tránh tạo thêm một giao diện đơn hàng.

### 8.3. Thanh toán, hết hạn và phiên bản giỏ

Một giỏ tiền hàng 0đ nhưng còn phí giao có thể có thời hạn chờ trả phí. Khi hết hạn, quyền hàng/quà kết thúc theo chính sách và chỉ được giải phóng một lần. Nếu tiền phí đến sau khi đơn đã kết thúc, ghi nhận tiền thực đến và mở đường xử lý tiền phù hợp; không tự sống lại quyền quà đã được cấp cho người khác.

Với đơn nghĩa vụ 0đ, không cần chờ một kết quả thanh toán tưởng tượng. Dù vậy, nếu quá trình chấp nhận đang chưa rõ kết quả, khách bấm lại phải được tra cùng ý định, không tạo đơn mới để “thử”.

Phản hồi tính giỏ cũ đến sau khi khách đã bỏ A không được phục hồi G và tổng cũ. Phản hồi phải gắn phiên bản giỏ/ngữ cảnh, còn điểm chấp nhận kiểm lại đầu vào có thẩm quyền thay vì tin vào nhãn “được tặng” từ màn hình trước.

## 9. Luồng quyết định và thông tin bàn giao

```mermaid
flowchart TD
    A["Nhận phiên bản giỏ và ý định mua"] --> B{"Đúng SKU, chào bán và lượng hợp lệ?"}
    B -- "Không" --> X["Trả lý do, không nhận đơn mới"]
    B -- "Có" --> C{"Giá 0 có nguồn hợp lệ hay giá dương xác định?"}
    C -- "Thiếu hoặc lỗi" --> X
    C -- "Có căn cứ" --> D["Đánh giá quyền quà và quyền kết hợp ưu đãi"]
    D --> E["Tính trần giảm, phân bổ vào đúng dòng, giữ tổng không âm"]
    E --> F["Tính phí và tổng nghĩa vụ; trình bày quyền quà"]
    F --> G{"Khách xác nhận đúng phương án hiện hành?"}
    G -- "Chưa" --> H["Chờ chọn hoặc xác nhận lại, chưa tạo cam kết"]
    G -- "Có" --> I{"Giữ đủ tồn và quyền chương trình tại điểm nhận?"}
    I -- "Không" --> X
    I -- "Có" --> J["Nhận đúng một đơn, lưu phân bổ và quyền đã chấp nhận"]
    J --> K{"Nghĩa vụ cần thu bằng 0?"}
    K -- "Có" --> L["Không yêu cầu thu tiền, tiếp tục thực hiện đơn"]
    K -- "Không" --> M["Thu theo tổng và nguồn được xác nhận"]
    L --> N["Hủy hoặc trả theo dòng và căn cứ lịch sử"]
    M --> N
```

Sơ đồ nêu luồng chính; xử lý gửi lại cùng ý định cần được áp dụng trước khi tạo tác động mới, đồng thời bảo vệ cả lúc kết quả lần trước chưa rõ. Một giao dịch giữ thất bại ở I không được để sót suất quà hoặc giữ hàng không còn cần cho đơn.

### 9.1. Hồ sơ tối thiểu

| Nhóm dữ liệu | Thông tin cần giữ | Việc có thể giải thích |
|---|---|---|
| Danh tính dòng | Mã dòng, SKU, chào bán, lượng, đơn vị, vai trò mua/quà | Đã cam kết giao đúng món và đúng lượng nào |
| Căn cứ giá 0 | Loại lý do, mã/phiên bản giá hoặc chương trình, hiệu lực | Đây là miễn phí thật hay dữ liệu thiếu |
| Quyền quà | Điều kiện đã dùng, lượng được cấp, quan hệ với giỏ/dòng, chính sách sau mua | Vì sao có quà và khi nào được giữ/thu hồi |
| Ưu đãi | Mức đề nghị, mức thực tế, trần, tập hưởng, phân bổ, phần không dùng | Vì sao mã 100.000đ chỉ giảm 80.000đ |
| Nghĩa vụ tiền | Thực trả từng lượng, phí, nguồn đã thu, khoản đang chờ | Tiền hàng 0 có còn phải trả phí không |
| Dấu vết cam kết | Phiên bản giỏ, mã ý định, thứ tự quyết định, quyền giữ | Gửi lại có đang lặp cùng một việc không |
| Sau mua | Lượng hủy/trả, phân bổ gốc, hoàn đã thành công/đang chờ | Không hoàn quá thực trả và không xử lý lặp |

Không cần sao chép toàn bộ dữ liệu cá nhân vào hồ sơ kiểm thử. Dùng mã tham chiếu và dữ kiện tối thiểu đủ để tái hiện quyết định.

### 9.2. Bảng quyết định rút gọn

| Mã | Dữ kiện | Kết quả đúng |
|---|---|---|
| Z01 | Giá nguồn chưa xác định, giao diện đang có số 0 | Không nhận là miễn phí; yêu cầu xác định giá |
| Z02 | Giá 0 đã công bố, tồn và quyền mua hợp lệ | Được đi tiếp kiểm tra và xác nhận, không bị loại chỉ vì bằng 0 |
| Z03 | Khách dùng số dư trả đủ một dòng giá dương | Dòng vẫn có thực trả dương và nguồn thanh toán gốc |
| Z04 | Quà G 0đ, giá tham chiếu 60.000đ | Không tính 60.000đ vào ngưỡng hoặc tiền có thể hoàn khi chính sách không cho |
| Z05 | Mã 100.000đ, cơ sở đủ quyền 80.000đ, chính sách cắt trần | Giảm 80.000đ; không có dòng hay tổng âm |
| Z06 | Mã chỉ dành A 50.000đ, B 200.000đ không thuộc tập hưởng | Trần giảm của mã là 50.000đ, không mượn B |
| Z07 | Tiền hàng 0đ, phí giao 25.000đ | Nghĩa vụ 25.000đ; không dùng phần dư mã trừ phí |
| Z08 | Tổng nghĩa vụ 0đ, chưa giữ được quà cuối | Không nhận như một đơn đã đủ quyền chỉ vì không cần thu |
| Z09 | Giỏ trước nhận giảm dưới ngưỡng quà | Tính lại quyền, thông báo mất quà và xác nhận phương án mới |
| Z10 | Đơn gốc đã giao, trả một A theo ca 6.4 | Hoàn tiền hàng 112.500đ, giữ quà theo chính sách gốc |
| Z11 | Trả riêng G có thực trả 0đ | Xử lý hàng trả; không hoàn 60.000đ và không giả tạo giao dịch 0đ |
| Z12 | Cùng mã ý định/cùng nội dung đã được nhận | Trả kết quả cũ, không tăng đơn, giữ tồn hoặc số quà |

## 10. Tiêu chí nghiệm thu có thể quan sát

1. **Giá thiếu không thành miễn phí:** Cho SKU không tìm được giá hợp lệ. Khi khách xác nhận với số 0 từ giao diện cũ, hệ thống không tạo đơn miễn phí hoặc giữ hàng dưới một cam kết giá giả.
2. **Giá 0 hợp lệ:** Cho chào bán 0đ đã công bố đúng hiệu lực và khách đủ quyền. Khi xác nhận, hệ thống không từ chối chỉ do kiểm tra `price > 0`; các ràng buộc hàng/địa bàn vẫn được đánh giá.
3. **Lượng khác giá:** Cho dòng có lượng 0 và đơn giá 0. Hệ thống xử lý dòng bị bỏ hoặc đầu vào không hợp lệ theo hợp đồng, không tạo một món quà có lượng một.
4. **Tách vai trò cùng SKU:** Cho một B mua 200.000đ và một B quà 0đ. Khi ghi đơn, có thể truy đúng lượng và căn cứ tiền từng quyền; không biến cả hai thành giá 100.000đ nếu chương trình không quy định.
5. **Quà không tự giúp đạt ngưỡng:** Cho A/B chỉ 300.000đ, G tham chiếu 60.000đ và ngưỡng 350.000đ. Hệ thống không cấp G bằng cách cộng chính giá tham chiếu G vào điều kiện.
6. **Cắt trần đúng:** Cho Y 80.000đ và K100 theo ca 7. Mức giảm thực tế là 80.000đ; phần không dùng 20.000đ không thành tiền hoàn, số dư hay giảm phí.
7. **Trần đúng tập hưởng:** Cho A 50.000đ thuộc mã, B 200.000đ không thuộc mã. Mức giảm mã không vượt 50.000đ dù tổng giỏ lớn hơn.
8. **Phân bổ bảo toàn:** Cho A 60.000đ, B 40.000đ, G 0đ và ưu đãi cắt trần 150.000đ. Kết quả phân bổ 60.000đ, 40.000đ, 0đ; tổng giảm 100.000đ và mọi dòng không âm.
9. **Tiền hàng 0 còn phí:** Cho Y giảm hết, phí giao 25.000đ. Tổng xác nhận và yêu cầu thu là 25.000đ; không hiện đơn miễn phí toàn bộ.
10. **Không cần thu không phải đã thu:** Cho tổng nghĩa vụ 0đ sau tính đúng. Hệ thống không tạo khoản thu giả; đơn chỉ được nhận sau khi quyền và tồn hợp lệ.
11. **Hai khách tranh quà cuối:** Cho G còn một và hai xác nhận độc lập. Tổng lượng G được cam kết không vượt một; yêu cầu thất bại không để lại giữ A/B hoặc quyền mã ngoài chính sách.
12. **Gửi lại:** Cho ý định đã nhận với một G. Khi nhận lại cùng mã/cùng nội dung, chỉ có một đơn và một G; cùng mã/khác nội dung được xử lý xung đột, không âm thầm đổi kết quả.
13. **Đổi giỏ mất quà:** Với ca 6.3, bỏ một A trước nhận cho tổng mới 180.000đ, không còn G. Chỉ nhận sau khi khách xác nhận phương án mới.
14. **Hoàn theo lịch sử:** Với đơn ca 6.4 đã thu/giao, trả một A được chấp thuận cho nghĩa vụ 112.500đ; không chạy lại ngưỡng V100 hoặc định giá G 60.000đ để trừ thêm.
15. **Quà trả không có tiền hàng:** Trả G có thực trả 0đ không sinh hoàn 60.000đ; lượng nhận lại chưa kiểm tra không tự thành tồn được cấp.
16. **Lặp kết quả hoàn:** Nhận hai lần cùng xác nhận hoàn 112.500đ chỉ ghi hoàn lũy kế 112.500đ. Khoản còn đang xử lý được điều phối trước khi tạo nghĩa vụ chồng lấn khác.
17. **Phản hồi giỏ cũ:** Khi phản hồi còn quà đến sau giỏ mới đã mất quà, giao diện không phục hồi G/tổng cũ; điểm chấp nhận không dùng phiên bản lỗi thời để cấp quà.
18. **Tiền đến sau hết hạn:** Với đơn còn phí đã kết thúc và quyền được giải phóng, tiền đến muộn được ghi nhận riêng; không tự khôi phục đơn/quà hoặc coi tiền chưa có là đã hoàn.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả | Cách làm rõ |
|---|---|---|
| Giá thiếu được đổi thành 0 | Bán miễn phí ngoài ý định | Phân biệt giá hợp lệ với chưa xác định/lỗi |
| Mọi dòng 0đ đều là quà | Bỏ qua quyền mua và nguồn hình thành số 0 | Lưu loại dòng và lý do số 0 |
| Quà 0đ không cần giữ tồn | Cam kết vượt quà cuối, soạn thiếu | Quản lý lượng quà như hàng phải thực hiện |
| Cộng giá tham chiếu quà vào ngưỡng | Quà tự sinh quyền của chính nó | Khai báo tập đóng góp và cơ sở tiền riêng |
| Cho ưu đãi dư làm tổng âm | Tự tạo khoản cửa hàng phải trả | Chọn chính sách cắt trần/từ chối và áp đúng phạm vi |
| Chia voucher đều cả vào quà | Dòng quà âm, tiền hoàn sai | Chia theo cơ sở đủ quyền dương và kiểm tra trần dòng |
| Tiền hàng miễn phí nghĩa là miễn phí giao | Thu thiếu hoặc báo tổng sai | Tính và trình bày phí riêng, không mặc định 0 |
| Không thu thêm thẻ nghĩa là khách không trả | Mất quyền hoàn nguồn số dư/thẻ quà tặng | Tách tiền giảm khỏi nguồn đáp ứng nghĩa vụ |
| Bỏ quà im lặng khi hết tồn | Khách nhận đơn thiếu quyền lợi đã xác nhận | Báo thay đổi và xin lựa chọn phù hợp trước nhận |
| Trả hàng thì chạy lại giỏ hiện tại | Truy thu quà hoặc hoàn sai số thực trả | Bám chính sách và phân bổ của đơn gốc |
| Hoàn quà bằng giá tham chiếu | Chi tiền cho phần chưa từng thu | Hoàn theo thực trả của đúng lượng và phạm vi |
| Yêu cầu hoàn hoặc nhận lại hàng là đã xong | Báo sai tiền/tồn và dễ lặp tác động | Theo dõi nghĩa vụ, kết quả tiền và kiểm tra hàng riêng |

## Bài thực hành

Các bài độc lập với nhau. Không cộng dồn tồn, tiền hoặc suất mã giữa các bài. Mỗi câu cần nêu cả kết quả tiền và tác động lên hàng/quyền, không chỉ ghi “thành công” hay “thất bại”.

### Bài 1. Bốn con số 0 và một khoản ưu đãi dư

Có bốn giỏ độc lập, đều chưa được nhận thành đơn:

- G1: P có giá chưa xác định do thiếu cấu hình; giao diện hiện 0đ. Phí giao đã biết 0đ.
- G2: Q có giá công bố 0đ hợp lệ, lượng một, đủ tồn và đủ quyền. Phí giao đã biết 20.000đ, không có giảm phí.
- G3: R giá 70.000đ, mã X100 giảm tối đa 100.000đ cho R, đủ quyền, không ngưỡng; cắt trần theo tiền hàng, phần dư không lưu. Phí giao 0đ.
- G4: S có tiền hàng thực trả 200.000đ, phí giao 0đ; khách dùng thẻ quà tặng thanh toán đủ 200.000đ. Không có ưu đãi giảm giá.

1. Phân loại nguyên nhân số 0 hoặc số còn thu bằng 0 của từng giỏ.
2. Nêu tiền hàng, giảm thực tế và nghĩa vụ còn phải đáp ứng trước trả tiền của G2/G3/G4. Với G4, phân biệt thời điểm trước và sau khi nguồn thẻ quà tặng được ghi nhận thành công.
3. G3 có tạo khoản hoàn hoặc số dư 30.000đ không? Giải thích.
4. Những giỏ nào vẫn cần kiểm tra quyền, tồn, lượng và xác nhận trước khi nhận đơn?

<details>
<summary>Tự đối chiếu bài 1</summary>

1. G1 là giá chưa xác định, không phải chào bán miễn phí. G2 là giá công bố 0đ hợp lệ. G3 là giá dương được giảm hết tiền hàng. G4 là nghĩa vụ dương được trả bằng một nguồn tiền, không phải hàng 0đ hoặc giảm giá 100%.
2. G2: tiền hàng 0đ, giảm 0đ, tổng nghĩa vụ 20.000đ. G3: tiền hàng nền 70.000đ, giảm thực tế 70.000đ, tiền hàng sau giảm và tổng nghĩa vụ đều 0đ. G4: tiền hàng thực trả và tổng nghĩa vụ 200.000đ, giảm 0đ; trước ghi nhận nguồn thành công còn phải đáp ứng 200.000đ, sau ghi nhận nguồn đủ thì còn thu thêm 0đ. Nguồn đã dùng 200.000đ vẫn phải được lưu.
3. Không. Mã chỉ cho giảm tới tiền hàng hợp lệ, không tạo tín dụng hay quyền hoàn phần chưa dùng. 30.000đ là lợi ích không dùng, không phải tiền khách đã trả dư.
4. Mọi giỏ có ý định mua đều cần kiểm tra tương ứng và xác nhận. Riêng G1 phải xác định giá hợp lệ trước khi có thể nhận; không dùng giá giả. Với G3, luồng không cần thu tiền vẫn phải nhận đúng một đơn và giữ đúng hàng/quyền.

</details>

### Bài 2. Quà và voucher trong hai thời điểm thay đổi

Cửa hàng có A giá 200.000đ/chiếc và B giá 100.000đ/chiếc. Giỏ gồm hai A và một B. G có dòng quà thực trả 0đ, giá tham chiếu hợp lệ 50.000đ. Mỗi đơn được một G khi tiền A/B trước voucher từ 450.000đ. Voucher V100 giảm 100.000đ trên A/B từ 300.000đ trước voucher, chia theo tỷ trọng A/B, cho phép kết hợp quà. Quà không nhận phân bổ voucher. Phí giao 20.000đ, không hoàn trong nhánh trả; không có thuế tách riêng hay giảm khác.

Chính sách sau nhận: giữ ưu đãi và quà đã cấp khi trả một phần được chấp thuận; không tính lại ngưỡng. Đơn gốc đã thu đủ bằng một nguồn, giao đủ và chưa hoàn lần nào ở nhánh sau mua.

1. Tính tiền từng dòng, tổng nghĩa vụ và quyền G của giỏ gốc.
2. Nhánh trước nhận độc lập: khách bỏ một A. Tính lại voucher, quyền quà và tổng mới phải xác nhận.
3. Nhánh sau mua: một A được chấp thuận trả. Tính nghĩa vụ hoàn và khoản giữ ròng sau khi hoàn thành công; có trừ thêm 50.000đ giá tham chiếu G không?
4. Nếu khách trả riêng G, cần xử lý hàng và tiền thế nào? Nếu xác nhận hoàn của câu 3 gửi hai lần thì sao?

<details>
<summary>Tự đối chiếu bài 2</summary>

1. A nền 400.000đ, B nền 100.000đ; tổng cơ sở 500.000đ. V100 phân bổ A 80.000đ và B 20.000đ. A thực trả 320.000đ, B 80.000đ, G 0đ. Đạt ngưỡng quà vì 500.000đ từ A/B. Tiền hàng 400.000đ cộng phí 20.000đ bằng tổng nghĩa vụ 420.000đ.
2. Giỏ còn A nền 200.000đ và B 100.000đ, tổng 300.000đ; V100 vẫn đủ ngưỡng. Phân bổ tỷ trọng 2:1 tạo phần lẻ đồng: cần một quy tắc chia dư cố định. Ví dụ chọn làm tròn xuống phần tỷ trọng rồi chia đồng dư theo phần lẻ lớn nhất: A giảm 66.667đ, B giảm 33.333đ. A thực trả 133.333đ, B 66.667đ, tổng tiền hàng 200.000đ; cộng phí 20.000đ bằng 220.000đ. G mất quyền vì 300.000đ dưới 450.000đ. Các cách chia dư khác chỉ được chấp nhận nếu có hợp đồng rõ và bảo toàn đúng 100.000đ tổng giảm; không tùy ý thay giữa các lần tính.
3. Đơn gốc đã có A thực trả 320.000đ cho hai chiếc, mỗi chiếc 160.000đ. Nghĩa vụ hoàn một A là 160.000đ. Sau hoàn thành công, giữ ròng 420.000đ - 160.000đ = 260.000đ, gồm A còn lại 160.000đ, B 80.000đ, phí 20.000đ. Không trừ thêm 50.000đ và không thu hồi quà theo chính sách giả định đã chọn.
4. Trả G cần đúng mã dòng, lượng và kết quả nhận/kiểm tra hàng; tiền hàng đã trả cho G bằng 0đ nên không có khoản hoàn tiền hàng 50.000đ. Không tự đưa hàng chưa kiểm tra về tồn khả dụng. Hai lần xác nhận cùng khoản hoàn của câu 3 chỉ tạo một kết quả 160.000đ; không tăng lượng trả hoặc hoàn lũy kế lần hai.

</details>

### Bài 3. Thiết kế ca cho dòng 0đ, quà cuối và yêu cầu gửi lại

Chiến dịch H cho khách đủ điều kiện một M có giá công bố 0đ, mỗi tài khoản tối đa một M trong chiến dịch. M còn một chiếc. Quà N 0đ được cấp một N khi đơn có M và khách chọn nhận quà; N cũng còn một chiếc. Khách K1 và K2 đều đủ điều kiện ban đầu và cùng chọn nhận N. Phí giao 15.000đ cho mỗi đơn, không có giảm phí; đơn chỉ nhận nguyên phương án đã xác nhận, giữ hàng/quyền trong 10 phút để trả phí. Đơn hết hạn nếu chưa có bằng chứng thanh toán hợp lệ được hệ thống chấp nhận theo thứ tự quyết định đã định nghĩa. Hết hạn giải phóng các quyền đúng một lần, nhưng không tạo quyền mua mới cho người đã hoàn tất một đơn hợp lệ. Không có trường hợp giữ giá riêng trong bài.

1. Viết kết quả quan sát khi K1 và K2 cùng xác nhận; nêu cả M, N và phí.
2. K1 được nhận với mã ý định R1; khách gửi lại R1 cùng nội dung ba lần trong thời gian giữ. Điều gì không được tăng hoặc tự gia hạn?
3. K1 đổi sang không nhận N nhưng gửi lại R1. Phản hồi cần phân biệt điều gì?
4. Nhánh độc lập: đơn K1 hết hạn, quyền đã giải phóng, sau đó phí 15.000đ đến muộn. Nêu kết quả hàng, đơn và tiền; không tự giả định hoàn đã thành công.
5. Nếu đơn đã giao và khách được chấp thuận trả riêng N, có hoàn tiền hàng hoặc tự hoàn phí giao không?

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Chỉ tối đa một yêu cầu nhận được cả một M và một N; không cam kết tổng lượng vượt một cho mỗi SKU. Đơn thắng có tiền hàng 0đ và nghĩa vụ phí 15.000đ, không phải đơn hoàn toàn không cần thu. Yêu cầu thua nhận lý do thay đổi khả dụng, không bị thu phí và không để sót quyền giữ một phần. Nếu một nền tảng xử lý bước thu ngoài quyết định này, phải có bù/đối soát rõ, không coi thu trước là bằng chứng có hàng.
2. Cùng ý định/cùng nội dung trả một đơn và trạng thái hiện hành. Không tăng số đơn, lượng M/N, quyền giữ, suất tài khoản hoặc số lần thu phí; hạn 10 phút không được tự kéo dài chỉ vì khách gửi lại.
3. Đây không còn cùng nội dung. Hệ thống phải báo xung đột hoặc đưa sang luồng thay đổi/ý định mới theo hợp đồng; không im lặng trả một đơn đã bỏ N hoặc biến kết quả R1 cũ thành một cam kết mới. Chỉ giải phóng N qua quyết định thay đổi có căn cứ, không theo một phản hồi tính giỏ cũ.
4. Đơn vẫn đã hết hạn, không tự phục hồi giữ M/N hoặc quyền nhận quà. Ghi một khoản phí thực đến 15.000đ với tham chiếu, chuyển vào đối soát và nghĩa vụ xử lý/hoàn theo chính sách; chỉ ghi đã hoàn khi có bằng chứng kết quả. Gửi lại thông báo tiền hoặc hết hạn không nhân đôi khoản hoàn hay lần giải phóng.
5. N có thực trả tiền hàng 0đ nên không có tiền hàng để hoàn. Phí giao có phải hoàn hay không cần chính sách riêng theo phạm vi dịch vụ/đơn, không tự hoàn toàn bộ chỉ vì trả một quà. Dữ kiện đề chưa phê duyệt hoàn phí cho nhánh này, vì vậy không được bịa một khoản hoàn 15.000đ. Việc nhận và kiểm tra N vẫn được theo dõi bằng lượng.

</details>

### Bài 4. Thiết kế trần theo nhà bán khi tổng không đổi nhưng quyền quà đổi

Một giỏ độc lập có hai A của nhà bán S1 giá 120.000đ/chiếc, một B của S2 giá 90.000đ và G của S1 là dòng quà riêng 0đ, giá tham chiếu hợp lệ 50.000đ. G được cấp tối đa một khi **tiền A của S1 trước voucher từ 200.000đ**; B và G không góp vào ngưỡng. Voucher V300 đã đủ quyền, không có ngưỡng riêng, giảm tối đa 300.000đ chỉ trên A của S1; chính sách cắt trần, phần không dùng không lưu/không áp phí. Cho phép kết hợp G. Không có giảm khác hoặc thuế tách riêng. Phí giao 20.000đ, không giảm.

Giỏ gốc chỉ nhận sau xác nhận và giữ đủ hàng/quyền. Sau giao, chính sách đã chấp nhận bảo lưu ưu đãi và quà khi trả một phần; phí giao không hoàn ở các nhánh trong bài. Hai nguồn thanh toán đã ghi nhận thành công cho đơn gốc là thẻ quà tặng 30.000đ và thẻ ngân hàng 80.000đ. Phân bổ nguồn gốc được cho rõ: B nhận 30.000đ từ thẻ quà tặng và 60.000đ từ thẻ ngân hàng; phí giao nhận 20.000đ từ thẻ ngân hàng; A/G không có nguồn tiền thực trả. Chưa có khoản hoàn nào trước các nhánh trả độc lập.

1. Tính cơ sở nhận V300, mức giảm thực tế, phần không dùng, thực trả từng dòng và tổng nghĩa vụ. G có quyền nhận không?
2. Trước nhận đơn, khách bỏ một A. Tính tổng và quyền G mới; giải thích vì sao vẫn cần xác nhận phương án mới ngay cả nếu tổng tiền không đổi. Một phản hồi giỏ cũ có G đến sau được xử lý thế nào?
3. Sau mua ở nhánh đơn gốc: một A được chấp thuận trả. Nêu lượng cần xử lý, tiền hàng được hoàn, quyền G và tiền còn giữ ròng. Có hoàn 120.000đ giá nền hoặc 50.000đ của G không?
4. Nhánh độc lập sau mua: B được chấp thuận trả, nguồn hoàn phải bám đúng phân bổ đã cho. Tính nghĩa vụ theo từng nguồn và khoản giữ ròng sau khi cả hai kết quả thành công. Nếu hoàn về thẻ ngân hàng chưa rõ kết quả, được đánh dấu hoàn xong toàn bộ hay tạo lần hoàn khác không?
5. G còn một, A/B đủ cho hai khách, cả hai xác nhận nguyên phương án có G. Viết hai kết quả nghiệm thu cho tranh G và gửi lại cùng mã ý định/cùng nội dung của yêu cầu thắng.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. Cơ sở V300 chỉ là A 240.000đ; giảm thực tế 240.000đ, phần không dùng 60.000đ. A thực trả 0đ, B 90.000đ, G 0đ; phí 20.000đ, tổng nghĩa vụ 110.000đ. G hợp lệ vì cơ sở ngưỡng S1 trước voucher là 240.000đ, không phải tổng thực trả 90.000đ. Hai nguồn 30.000đ + 80.000đ đáp ứng 110.000đ; chúng không phải giảm thêm.
2. A còn nền 120.000đ, V300 thực tế giảm 120.000đ, phần không dùng 180.000đ. A 0đ, B 90.000đ cộng phí 20.000đ vẫn bằng 110.000đ, nhưng G mất quyền vì 120.000đ dưới ngưỡng 200.000đ. Cần báo mất G và xác nhận đúng lượng/phương án mới; không dùng sự bằng nhau của tổng làm bằng chứng khách đã đồng ý. Phản hồi cũ phải bị nhận diện bằng phiên bản, không phục hồi G; điểm nhận dùng dữ kiện hiện hành có thẩm quyền.
3. Xử lý đúng một A trả lại và kết quả kiểm tra hàng. A có thực trả lịch sử 0đ nên không phát sinh hoàn tiền hàng; G được giữ theo chính sách. Thu ròng vẫn 110.000đ, gồm B 90.000đ và phí 20.000đ. Không hoàn giá nền 120.000đ hoặc định giá quà để hoàn/truy thu 50.000đ; số voucher đã dùng không phải tiền đã thu từ khách.
4. Nghĩa vụ hoàn của B là 90.000đ: 30.000đ về thẻ quà tặng và 60.000đ về thẻ ngân hàng theo phân bổ đề bài. Chỉ sau cả hai kết quả thành công mới có thu ròng 20.000đ phí; A/G có thực trả 0đ. Nếu nguồn thẻ ngân hàng chưa rõ, theo dõi cùng nghĩa vụ/tham chiếu và đối soát, giữ giới hạn phần đang xử lý. Không ghi hoàn xong 90.000đ, cũng không phát sinh thêm 60.000đ để thử lại như một nghĩa vụ mới vì có thể hoàn trùng. Đây là chính sách nguồn được cho riêng, không suy ra thứ tự mặc định của mọi nền tảng.
5. Ca tranh G: tổng lượng G được cam kết cho cả hai yêu cầu tối đa một; bên không đủ G không được tự nhận phương án thiếu quà, thu tiền hay để sót quyền giữ một phần. Ca gửi lại: cùng mã/cùng nội dung của yêu cầu thắng trả cùng đơn và trạng thái hiện hành, không tăng lượng A/B/G, suất mã hoặc khoản thu, không tự gia hạn quyền. Đổi nội dung phải qua xử lý xung đột/luồng thay đổi riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `amount = 0` chưa đủ để kết luận đây là một dòng miễn phí hợp lệ?
2. Khi nào hai chiếc cùng SKU cần được phân biệt thành dòng mua và dòng quà thay vì lấy giá bình quân?
3. Vì sao tập đóng góp ngưỡng, tập hưởng và tập nhận phân bổ không được mặc nhiên coi là một tập?
4. Ưu đãi có giá trị lớn hơn tiền hàng khác thế nào với tiền khách đã trả dư?
5. Điều gì xảy ra nếu một đơn nghĩa vụ 0đ vẫn đợi callback thu tiền để được thực hiện?
6. Vì sao tổng giỏ không đổi vẫn có thể cần xác nhận mới, và giá tham chiếu quà không thể thay căn cứ hoàn sau mua?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Cần biết tầng tiền, nguồn giá, quyền và nguyên nhân số 0. Giá thiếu/lỗi không phải một quyết định miễn phí; giá hợp lệ 0đ, giảm hết và trả đủ bằng số dư tạo các nghĩa vụ hàng/tiền khác nhau nên phải lưu căn cứ riêng.
2. Khi căn cứ giá, vai trò chương trình hoặc chính sách xử lý từng lượng khác nhau. Giá bình quân sẽ làm phần quà vốn thực trả 0đ trông như có tiền đã thu; chỉ dùng mô hình chia giá nếu chính chương trình định nghĩa và lưu được phân bổ đó.
3. Mỗi tập trả lời một quyết định: đủ điều kiện, ai nhận lợi ích và tiền giảm gắn vào đâu. Quà có thể là đầu ra của điều kiện nhưng không có tiền dương để góp ngưỡng hay nhận voucher; gộp tập gây quyền tự sinh, dòng âm hoặc hoàn sai.
4. Phần ưu đãi không dùng là quyền lợi chưa được áp, không phải dòng tiền đi từ khách tới cửa hàng. Trả dư phải có bằng chứng tiền thực và nghĩa vụ xử lý riêng; không lấy mệnh giá mã chưa dùng để tạo hoàn hoặc tín dụng ngoài hợp đồng.
5. Không có giao dịch thu nên callback tưởng tượng có thể làm đơn treo hoặc khiến người dùng tạo lặp. Cần luồng hoàn tất không cần thu nhưng vẫn có một quyết định nhận, kiểm tồn/quyền, lưu lý do không thu và tiếp tục thực hiện đúng đơn.
6. Lượng, quà hoặc phạm vi quyền có thể đổi dù các khoản bù nhau cho cùng tổng; xác nhận phải gắn đúng nội dung chứ không chỉ tổng. Sau mua, nghĩa vụ hoàn bám thực trả lịch sử của lượng được trả và chính sách đã nhận; giá tham chiếu chỉ là căn cứ so sánh, không phải tiền đã thu.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt được giá 0 hợp lệ, giảm hết, quà, giá chưa xác định và số còn thu 0 do nguồn thanh toán trên cả dữ liệu lẫn nhãn.
- [ ] Mỗi dòng mua/quà có SKU, chào bán, lượng, đơn vị và căn cứ vai trò; cùng SKU không mất danh tính quyền lợi khi gộp hiển thị.
- [ ] Tập xét ngưỡng, tập hưởng và tập phân bổ có ca đối chứng; quà không dùng giá tham chiếu để tự giúp đạt điều kiện.
- [ ] Mức giảm thực tế tuân quyền kết hợp, trần chương trình/dòng/lượng và phạm vi nhà bán; mọi dòng và tổng không âm.
- [ ] Tổng phân bổ bằng số giảm thực tế; phần ưu đãi không dùng không trở thành tín dụng, tiền hoàn hoặc giảm phí ngoài chính sách.
- [ ] Tiền hàng 0đ vẫn tính phí/thuế theo hợp đồng riêng; chưa đủ dữ kiện không hiển thị tổng 0đ như cam kết chắc chắn.
- [ ] Luồng nghĩa vụ 0đ không tạo giao dịch thu giả nhưng vẫn kiểm quyền, tồn, hạn mức và xác nhận trước nhận đơn.
- [ ] Hai khách tranh quà cuối không cam kết vượt lượng; phương án thiếu quà chỉ được nhận sau lựa chọn phù hợp của khách.
- [ ] Cùng mã/cùng nội dung không tăng đơn, quà, lượt mã, giữ tồn hoặc tiền; nội dung đổi có xử lý xung đột rõ.
- [ ] Phản hồi giỏ cũ không khôi phục quà; đổi quyền/ lượng vẫn được xác nhận dù tổng tiền không đổi.
- [ ] Trả một phần bám dòng/lượng, thực trả và chính sách lịch sử; quà 0đ không hoàn giá tham chiếu, hàng nhận lại chưa kiểm tra không tự cấp lại.
- [ ] Nghĩa vụ, yêu cầu và kết quả hoàn tách biệt; phần đang xử lý được điều phối, kết quả gửi lại không tăng hoàn hoặc lượng trả.

## 11. Gói bàn giao và kết luận

Để nhóm phát triển và kiểm thử dùng được bài phân tích, cần bàn giao đồng bộ: từ điển các lý do số 0; mô hình dòng mua/quà và căn cứ quyền; tập xét ngưỡng/tập hưởng/tập nhận phân bổ; chính sách cắt trần và phần dư; công thức phí/tổng; điểm chấp nhận cùng giữ tồn và hạn mức; ma trận trước/sau cam kết; chính sách quà sau mua; dữ liệu kiểm thử và kết quả tiền theo từng lượng.

Một giỏ có số không vẫn phải giải thích được **vì sao không thu**, **đã cam kết giao bao nhiêu**, **quyền lợi nào còn hiệu lực** và **có khoản tiền thực nào để hoàn**. Giữ đúng bốn câu trả lời đó giúp tránh ba lỗi thường gặp nhất: biến dữ liệu thiếu thành miễn phí, biến ưu đãi dư thành tiền âm và biến giá tham chiếu quà thành tiền khách được hoàn.

## Tài liệu tham khảo

Các nguồn sau dùng để đối chiếu mô hình và khả năng triển khai; ngưỡng quà, cách cắt trần, giữ quà sau trả và phân bổ nguồn trong bài là hợp đồng giả định đã nêu, không phải mặc định áp cho mọi cửa hàng hoặc phiên bản nền tảng.

1. [Shopify Help Center — Buy X get Y discounts](https://help.shopify.com/en/manual/discounts/discount-types/buy-x-get-y): tra cứu điều kiện phần mua/phần nhận, số lượng quà và liên hệ với tồn của sản phẩm miễn phí.
2. [Shopify Help Center — Amount off discounts](https://help.shopify.com/en/manual/discounts/discount-types/percentage-fixed-amount): đối chiếu phạm vi giảm cố định/phần trăm, ngưỡng mua và sự khác nhau giữa giảm giá với nguồn trả như thẻ quà tặng.
3. [Shopify GraphQL Admin API — DiscountAllocation](https://shopify.dev/docs/api/admin-graphql/latest/objects/DiscountAllocation): tra cứu số tiền giảm cuối được gắn vào từng dòng và quan hệ với quy tắc giảm gốc, hữu ích khi kiểm bằng chứng phân bổ.
4. [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders): tham khảo xử lý hoàn toàn phần/từng phần và nguồn hoàn; cần kiểm tra giới hạn thực tế của phương thức được chọn trước khi triển khai hợp đồng sau mua.
