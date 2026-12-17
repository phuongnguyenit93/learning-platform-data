# Lệnh được tiếp nhận nhưng chưa gửi sang bên ngoài

## 1. Bản chất nghiệp vụ và ranh giới trạng thái

Trong chuyển tiền liên ngân hàng, khách hàng gửi lệnh cho ngân hàng phục vụ mình. Ngân hàng tiếp nhận, kiểm tra hồ sơ và điều kiện giao dịch, có thể chấp nhận lệnh, dành tiền hoặc ghi nhận nghĩa vụ xử lý, sau đó mới gửi thông điệp thanh toán sang hệ thống thanh toán hoặc ngân hàng nhận.

**Lệnh được tiếp nhận nhưng chưa gửi sang bên ngoài** là trạng thái ngân hàng đã nhận và ghi nhận yêu cầu trong hệ thống nội bộ, nhưng thông điệp thanh toán chưa được chuyển đến mạng thanh toán, ngân hàng nhận hoặc đơn vị xử lý bên ngoài. Đây là một trạng thái trung gian có ý nghĩa tài chính: ngân hàng đã có trách nhiệm xử lý theo điều kiện đã công bố, nhưng chưa có bằng chứng rằng bên ngoài đã nhận lệnh.

Phải phân biệt ít nhất các mốc:

1. **Đã nhận yêu cầu:** ngân hàng đã nhận được nội dung lệnh và cấp mã tham chiếu. Chưa khẳng định lệnh hợp lệ.
2. **Đã xác thực:** người thao tác và phương thức xác thực đáp ứng yêu cầu.
3. **Đã phê duyệt:** đủ chữ ký hoặc cấp duyệt theo hồ sơ khách hàng và hạn mức.
4. **Đã chấp nhận nội bộ:** ngân hàng xác nhận lệnh đáp ứng các điều kiện tiếp nhận tại thời điểm chốt; lệnh được đưa vào hàng đợi chờ gửi.
5. **Đang chờ gửi:** lệnh đã được chấp nhận nhưng chưa có bằng chứng thông điệp đã rời hệ thống gửi của ngân hàng.
6. **Đã gửi ra bên ngoài:** ngân hàng đã chuyển thông điệp qua kênh thanh toán và có bằng chứng gửi tương ứng.
7. **Bên ngoài đã tiếp nhận:** hệ thống thanh toán hoặc ngân hàng nhận xác nhận đã nhận thông điệp. Đây chưa nhất thiết là xác nhận người thụ hưởng đã được ghi Có.
8. **Đã quyết toán/hoàn tất:** kết quả thanh toán đã đạt trạng thái cuối theo quy tắc của kênh.

Một số ngân hàng có thể dùng tên trạng thái khác, hoặc gộp các mốc trên. Tuy nhiên, hồ sơ nghiệp vụ phải phân biệt được **đã nhận**, **đã chấp nhận**, **đã gửi**, **đã được bên ngoài tiếp nhận** và **đã hoàn tất**. Không được hiển thị “đã chuyển thành công” chỉ vì lệnh đã được ngân hàng tiếp nhận hoặc chấp nhận nội bộ.

### 1.1. Ngân hàng đã cam kết điều gì khi chấp nhận lệnh?

Khi chuyển trạng thái sang đã chấp nhận, ngân hàng xác nhận rằng lệnh đã vượt qua các điều kiện cần thiết để được xếp vào quy trình gửi, theo điều khoản dịch vụ. Tùy sản phẩm, ngân hàng có thể:

- Giữ chỗ số tiền chuyển và phí trên tài khoản nguồn.
- Ghi Nợ tài khoản khách hàng và ghi Có tài khoản chuyển tiền chờ gửi.
- Chưa ghi Nợ nhưng ghi nhận lệnh đã được chấp nhận, với điều kiện số dư được kiểm tra lại và bảo đảm tại thời điểm gửi.

Ngân hàng cần nêu rõ mô hình áp dụng. Khách hàng không nên bị trừ tiền hai lần khi lệnh chuyển từ hàng đợi sang gửi clearing; ngân hàng cũng không được chấp nhận lệnh mà không có cơ chế bảo đảm tiền hoặc hạn mức cần thiết.

### 1.2. Chưa gửi bên ngoài không đồng nghĩa giao dịch thất bại

Lệnh có thể chờ vì đang ngoài giờ xử lý, chờ phiên gửi, chờ hoàn tất kiểm soát, chờ điều kiện thanh khoản hoặc đang được xếp lịch theo ngày giá trị. Nếu lệnh đã được chấp nhận và vẫn đáp ứng điều kiện, trạng thái chờ gửi không phải là trạng thái từ chối.

Ngược lại, việc chưa gửi cũng không chứng minh lệnh chắc chắn sẽ được gửi. Nếu phát hiện điều kiện không còn đáp ứng, ngân hàng có thể dừng, yêu cầu bổ sung, từ chối hoặc hủy theo điều khoản và quy trình. Mỗi kết quả phải có lý do, thời điểm và tác động đến khoản tiền đã giữ hoặc đã ghi sổ.

## 2. Hồ sơ của một lệnh liên ngân hàng đang chờ gửi

Để giải thích và xử lý một lệnh đã chấp nhận nhưng chưa gửi, ngân hàng cần truy xuất được các thông tin sau:

| Nhóm thông tin | Trường dữ liệu nghiệp vụ | Mục đích |
|---|---|---|
| Định danh lệnh | Mã lệnh nội bộ, mã tham chiếu khách hàng, mã lần gửi | Phân biệt lệnh gốc, lần thử gửi và giao dịch độc lập |
| Khách hàng | CIF, tên chủ tài khoản, phân khúc, trạng thái hồ sơ | Xác định chủ thể ra lệnh |
| Tài khoản nguồn | Số tài khoản, loại tiền, số dư sổ cái, số dư khả dụng | Xác định nguồn tiền và tác động số dư |
| Người khởi tạo | Người dùng, vai trò, kênh, thời điểm | Kiểm tra quyền tạo lệnh |
| Phê duyệt | Người duyệt, cấp duyệt, chữ ký, thời điểm và kết quả | Chứng minh lệnh đủ quyền |
| Người thụ hưởng | Tên, số tài khoản, ngân hàng nhận, mã định tuyến | Xác định đích chuyển tiền |
| Giá trị thanh toán | Số tiền, loại tiền, ngày giá trị, mục đích | Xác định nghĩa vụ thanh toán |
| Phí | Người chịu phí, biểu phí, tài khoản thu, thuế | Xác định tổng tiền cần dành và thu |
| Điều kiện gửi | Kênh thanh toán, phiên gửi, giờ chốt, ngày làm việc | Xác định khi nào có thể gửi |
| Kiểm soát | Kết quả kiểm tra hạn mức, tuân thủ, gian lận và cảnh báo | Xác định lệnh có được phép đi tiếp |
| Tài chính | Mã khoản giữ, mã bút toán, tài khoản chờ, clearing | Đối chiếu số dư và nghĩa vụ |
| Trạng thái | Nhận, xác thực, phê duyệt, chấp nhận, chờ gửi, gửi, phản hồi | Theo dõi tiến trình |
| Dấu vết | Người/cơ chế cập nhật, thời điểm, lý do, phiên bản dữ liệu | Tra soát và kiểm toán |

Không dùng riêng mô tả giao dịch hoặc số tiền để tra cứu. Hai lệnh hợp lệ có thể cùng số tiền, cùng người thụ hưởng và cùng nội dung; mã lệnh và hồ sơ phê duyệt mới giúp xác định chúng là hai nghĩa vụ riêng.

## 3. Các nguyên nhân khiến lệnh đã chấp nhận nhưng chưa gửi

### 3.1. Ngoài giờ chốt hoặc chờ phiên thanh toán

Một số kênh thanh toán hoạt động theo phiên, lịch xử lý hoặc ngày làm việc. Lệnh được tiếp nhận sau giờ chốt có thể được xếp vào phiên tiếp theo. Với ngày nghỉ, ngày lễ hoặc lịch riêng của kênh, ngày gửi và ngày giá trị có thể khác ngày khách hàng khởi tạo.

Ngân hàng cần quy định:

- Giờ chốt theo từng kênh, loại tiền và loại giao dịch.
- Lệnh đến sau giờ chốt được xếp phiên nào.
- Ngày gửi dự kiến và ngày giá trị dự kiến.
- Cách xử lý khi phiên tiếp theo không hoạt động hoặc bị gián đoạn.
- Có cho phép khách hàng hủy trước khi đến phiên gửi không.
- Khoản giữ tiền và phí được duy trì đến thời điểm nào.

Không tự động xem lệnh đến sau giờ chốt là lệnh thất bại nếu điều khoản cho phép chuyển sang phiên sau. Cũng không được hứa tiền đến ngay trong ngày nếu lệnh chưa được gửi và kênh không bảo đảm thời gian đó.

### 3.2. Chờ kiểm soát nghiệp vụ hoặc rà soát bổ sung

Lệnh có thể được tiếp nhận và qua kiểm tra cơ bản, nhưng cần hoàn tất một bước rà soát bổ sung trước khi gửi, ví dụ:

- Thông tin người thụ hưởng cần xác minh.
- Giao dịch có dấu hiệu bất thường so với hồ sơ khách hàng.
- Mục đích chuyển tiền hoặc chứng từ cần bổ sung.
- Giao dịch vượt ngưỡng cần phê duyệt bổ sung.
- Cần xác nhận lại thông tin tài khoản hoặc ngân hàng nhận.
- Có cảnh báo tuân thủ, gian lận hoặc hạn chế tài khoản cần người có thẩm quyền xử lý.

Trong giai đoạn này, ngân hàng phải phân biệt “đã chấp nhận chờ gửi” với “đang rà soát, chưa chấp nhận”. Nếu lệnh đã được chấp nhận rồi mới phát sinh một cảnh báo mới, trạng thái phải thể hiện rõ việc tạm dừng gửi và lý do. Không âm thầm giữ lệnh vô thời hạn mà không có thời hạn rà soát hoặc thông báo phù hợp.

### 3.3. Chờ điều kiện thanh khoản hoặc hạn mức gửi của ngân hàng

Trong một số kênh, ngân hàng cần quản lý số dư quyết toán, hạn mức gửi hoặc khả năng thanh toán của chính ngân hàng. Lệnh có thể được xếp hàng chờ nguồn thanh khoản hoặc phiên quyết toán phù hợp.

Đây là điều kiện ở cấp ngân hàng/kênh thanh toán, khác với số dư tài khoản khách hàng. Khách hàng có đủ tiền không có nghĩa ngân hàng đã gửi lệnh ra bên ngoài. Ngân hàng cần:

- Theo dõi giá trị lệnh đang chờ theo kênh, loại tiền và phiên.
- Quản lý hạn mức và nguồn thanh khoản ở cấp ngân hàng.
- Xác định thứ tự ưu tiên và thời gian chờ tối đa.
- Không dùng khoản tiền đã giữ của khách hàng như bằng chứng rằng ngân hàng đã quyết toán với bên ngoài.
- Thông báo khi thời gian xử lý dự kiến thay đổi theo điều khoản dịch vụ.

Nếu ngân hàng không thể đáp ứng điều kiện gửi trong thời hạn cho phép, phải có quyết định tiếp tục chờ, từ chối hoặc hoàn trả theo chính sách. Không để lệnh ở trạng thái đã chấp nhận mà không có người/bộ phận chịu trách nhiệm.

### 3.4. Chờ lịch ngày giá trị hoặc lệnh định kỳ

Lệnh có thể được khách hàng yêu cầu thực hiện vào một ngày trong tương lai. Ngân hàng nhận và xác nhận lệnh trước, nhưng chỉ đưa sang bước gửi khi đến ngày thực hiện hoặc thời điểm quy định.

Phải phân biệt:

- Lệnh chuyển ngay được tiếp nhận nhưng đang chờ phiên gửi.
- Lệnh chuyển theo ngày giá trị tương lai đã được khách hàng lên lịch.
- Lệnh định kỳ được tạo theo ủy quyền và chỉ phát sinh từng kỳ.

Với lệnh tương lai, việc giữ tiền ngay khi đặt lịch hay chỉ kiểm tra/giữ vào ngày thực hiện phải được quy định rõ. Không giữ tiền quá lâu nếu sản phẩm không quy định; cũng không cam kết thực hiện khi đến ngày nếu số dư hoặc quyền có thể thay đổi và hợp đồng yêu cầu kiểm tra lại.

### 3.5. Sự cố hoặc gián đoạn kênh gửi

Lệnh có thể đã chấp nhận nhưng chưa gửi do kênh kết nối với hệ thống thanh toán đang gián đoạn, phiên gửi bị đóng, dữ liệu chưa đạt điều kiện đóng gói hoặc ngân hàng chủ động dừng gửi để kiểm tra. Khi đó:

- Lệnh phải tiếp tục được theo dõi trong hàng đợi.
- Không đánh dấu đã gửi nếu chưa có bằng chứng gửi.
- Không tạo lệnh mới thay thế chỉ vì kênh gửi đang lỗi.
- Có thời hạn xử lý và ngưỡng chuyển cấp.
- Nếu phải hủy, thực hiện đúng quy tắc giải phóng giữ chỗ hoặc đảo bút toán.

## 4. Điều kiện để chuyển từ tiếp nhận sang chấp nhận

Không phải mọi lệnh đã đến ngân hàng đều được chấp nhận. Trước khi đưa vào hàng đợi gửi, ngân hàng cần hoàn tất các điều kiện tối thiểu theo sản phẩm:

1. Tài khoản nguồn tồn tại, đúng loại tiền và được phép ghi nợ.
2. Người khởi tạo có quyền thực hiện loại giao dịch này.
3. Chữ ký/xác thực và phê duyệt đáp ứng ma trận thẩm quyền.
4. Số tiền nằm trong hạn mức giao dịch, hạn mức ngày và giới hạn kênh.
5. Số dư khả dụng hoặc hạn mức thấu chi đủ theo quy tắc.
6. Thông tin người thụ hưởng và ngân hàng nhận đáp ứng định dạng, điều kiện tiếp nhận.
7. Loại tiền, ngày giá trị, mục đích và loại chuyển tiền được hỗ trợ.
8. Phí, thuế, bên chịu phí và tài khoản thu phí được xác định.
9. Không có trạng thái tài khoản hoặc quyết định hạn chế ngăn giao dịch.
10. Các kiểm tra tuân thủ và rủi ro bắt buộc đã có kết quả cho phép đi tiếp.
11. Lệnh chưa bị hủy, thay thế hoặc xử lý trước đó.
12. Các điều kiện về chứng từ, nguồn tiền hoặc thông tin bổ sung đã hoàn tất nếu sản phẩm yêu cầu.

Nếu một điều kiện chưa đạt, lệnh phải ở trạng thái chờ bổ sung/chờ phê duyệt hoặc bị từ chối; không gọi đó là đã chấp nhận chờ gửi. Khi đã chấp nhận, ngân hàng cần lưu phiên bản dữ liệu và kết quả kiểm tra để xác định căn cứ của quyết định.

## 5. Quyền phê duyệt và hạn mức trong giai đoạn chờ gửi

### 5.1. Quyền của người khởi tạo và người phê duyệt

Đối với tài khoản doanh nghiệp, người khởi tạo lệnh có thể khác người phê duyệt. Trước khi chấp nhận, ngân hàng cần xác nhận:

- Người lập lệnh nằm trong danh sách được đăng ký.
- Người phê duyệt có đúng vai trò và cấp duyệt.
- Số lượng chữ ký/đồng ký đáp ứng ma trận.
- Hạn mức theo người dùng và hạn mức tổng của doanh nghiệp còn đủ.
- Người phê duyệt đã xác nhận đúng nội dung cuối cùng của lệnh.

Nếu khách hàng sửa người thụ hưởng hoặc số tiền sau khi phê duyệt, phải xác định việc sửa có làm mất hiệu lực phê duyệt cũ không. Thông thường, thay đổi trọng yếu cần xác thực/phê duyệt lại; không dùng chữ ký cho một nội dung cũ để gửi một lệnh mới có giá trị khác.

### 5.2. Hạn mức giao dịch và hạn mức ngày

Lệnh đã chấp nhận nhưng chưa gửi có thể đã tiêu thụ một phần hạn mức của khách hàng, tùy quy tắc sản phẩm. Cần phân biệt:

- Hạn mức theo một lệnh.
- Hạn mức tổng trong ngày.
- Hạn mức theo người khởi tạo/người phê duyệt.
- Hạn mức theo kênh hoặc loại người thụ hưởng.
- Hạn mức theo loại tiền hoặc tuyến thanh toán.
- Hạn mức tín dụng/thấu chi được dùng để tài trợ lệnh.

Nếu ngân hàng tính lệnh chờ gửi vào hạn mức ngày, phải giảm phần hạn mức còn lại ngay khi chấp nhận và hoàn lại khi lệnh bị hủy/từ chối trước khi gửi. Nếu hạn mức chỉ được tính khi gửi, phải bảo đảm nhiều lệnh chờ cùng lúc không vượt tổng hạn mức tại thời điểm phát hành.

Không được vừa trừ hạn mức lúc chấp nhận, vừa trừ lại cùng lệnh khi gửi. Nếu hạn mức ngày đã được sử dụng bởi lệnh A, lệnh B độc lập phải được kiểm tra trên phần hạn mức còn lại.

### 5.3. Thay đổi quyền khi lệnh đang chờ

Nếu người phê duyệt bị thu hồi quyền hoặc tài khoản bị hạn chế sau khi lệnh đã chấp nhận nhưng trước khi gửi, ngân hàng phải áp dụng quy tắc về thời điểm chốt quyền:

- Nếu điều kiện quyền đã được chốt và hợp đồng cho phép lệnh tiếp tục, phải có căn cứ rõ ràng.
- Nếu quyết định mới có hiệu lực ngăn giao dịch trước mốc gửi, lệnh phải được tạm dừng hoặc xử lý theo quyết định.
- Nếu lệnh cần phê duyệt lại, không gửi bằng phê duyệt cũ.
- Nếu không thể gửi trong thời hạn, xử lý theo chính sách và thông báo phù hợp.

Việc thay đổi quyền không được xóa lịch sử phê duyệt cũ; phải lưu cả quyền tại thời điểm chấp nhận và quyền tại thời điểm gửi.

## 6. Tác động đến số dư khách hàng khi lệnh chưa gửi

Ngân hàng có thể áp dụng nhiều mô hình tài chính. Cần xác định mô hình sản phẩm thay vì giả định mọi ngân hàng đều ghi Nợ tài khoản ngay khi chấp nhận.

### 6.1. Mô hình giữ chỗ, chưa ghi Nợ

Trong mô hình này, khi lệnh được chấp nhận và chờ gửi, ngân hàng giữ số tiền chuyển và khoản phí cần thiết (nếu thu cùng thời điểm). Số dư sổ cái chưa thay đổi, nhưng số dư khả dụng giảm.

Ví dụ:

- Số dư sổ cái tài khoản nguồn: 80.000.000 đồng.
- Lệnh chuyển liên ngân hàng: 25.000.000 đồng.
- Phí và thuế dự kiến thu từ cùng tài khoản: 5.500 đồng.
- Không có khoản giữ khác và không có thấu chi.

~~~text
Tổng tiền cần giữ = 25.000.000 + 5.500
                 = 25.005.500 đồng

Số dư sổ cái sau chấp nhận: 80.000.000 đồng
Số dư khả dụng:            54.994.500 đồng
~~~

Trong thời gian chờ gửi:

- Số dư sổ cái vẫn là 80.000.000 đồng.
- Khoản giữ chỗ là 25.005.500 đồng.
- Số dư khả dụng là 54.994.500 đồng.
- Chưa có bút toán clearing bên ngoài và chưa có xác nhận từ ngân hàng nhận.

Khi lệnh được gửi và ngân hàng thực hiện ghi sổ, khoản giữ được chuyển thành ghi Nợ theo quy tắc. Không trừ khoản giữ thêm một lần.

### 6.2. Mô hình ghi Nợ vào tài khoản chờ chuyển

Một số sản phẩm có thể ghi Nợ tài khoản khách hàng ngay khi chấp nhận, đồng thời ghi Có tài khoản nội bộ chờ gửi/tiền chuyển đi chưa phát hành. Khi đó, số dư sổ cái của khách hàng giảm dù lệnh chưa được gửi ra ngoài.

Bút toán minh họa:

~~~text
Nợ  Tiền gửi khách hàng - tài khoản nguồn
Có  Tài khoản chuyển tiền chờ gửi/tiền chuyển đi chờ xử lý
~~~

Khoản Có nội bộ này thể hiện nghĩa vụ xử lý tiếp của ngân hàng. Nó không chứng minh clearing đã nhận lệnh. Khi gửi ra ngoài, ngân hàng có thể tái phân loại:

~~~text
Nợ  Tài khoản chuyển tiền chờ gửi/tiền chuyển đi chờ xử lý
Có  Tài khoản thanh toán/clearing phải trả
~~~

Tại bước gửi, không ghi Nợ tài khoản khách hàng lần thứ hai. Nếu lệnh bị hủy trước khi gửi, ngân hàng phải đảo bút toán nội bộ theo căn cứ và khôi phục tiền gửi:

~~~text
Nợ  Tài khoản chuyển tiền chờ gửi/tiền chuyển đi chờ xử lý
Có  Tiền gửi khách hàng - tài khoản nguồn
~~~

Tên tài khoản kế toán thực tế phụ thuộc sơ đồ tài khoản và chính sách của ngân hàng. Mấu chốt là tách nghĩa vụ nội bộ chờ gửi với nghĩa vụ clearing bên ngoài.

### 6.3. Không được trộn hai mô hình

Nếu đã giữ chỗ nhưng chưa ghi Nợ, không được đồng thời coi khoản tiền đã bị ghi Nợ vào tài khoản chờ. Nếu đã ghi Nợ và chuyển vào tài khoản chờ, không được tiếp tục trừ toàn bộ khoản giữ chỗ như một khoản độc lập.

Trong mọi mô hình, cần xác định rõ:

- Số dư sổ cái của khách hàng.
- Số tiền đang giữ chỗ.
- Số tiền đã ghi Nợ vào tài khoản chờ.
- Số tiền phí đã thu hoặc đang giữ.
- Số dư khả dụng.
- Khoản clearing đã gửi và khoản đã quyết toán.

### 6.4. Số dư không đủ khi lệnh đang chờ

Nếu ngân hàng đã giữ đủ tiền khi chấp nhận, khách hàng không thể sử dụng lại khoản tiền đó cho lệnh khác trong thời gian giữ. Nếu ngân hàng chỉ kiểm tra số dư nhưng không giữ hoặc ghi Nợ, một giao dịch khác có thể làm số dư giảm trước khi lệnh được gửi.

Ngân hàng cần chọn quy tắc rõ:

- Dành tiền ngay khi chấp nhận; hoặc
- Chỉ chấp nhận có điều kiện và kiểm tra/giữ tiền lại trước khi gửi.

Không nên hiển thị lệnh là đã chấp nhận vô điều kiện nếu ngân hàng vẫn có thể từ chối chỉ vì số dư đã bị sử dụng bởi một lệnh khác mà khách hàng không được thông báo về cơ chế đó.

## 7. Phí, tỷ giá và ngày giá trị trong thời gian chờ gửi

### 7.1. Phí chuyển tiền

Phí có thể được tính khi tiếp nhận, khi chấp nhận, khi gửi hoặc khi hoàn tất tùy điều khoản. Ngân hàng phải xác định:

- Bên chịu phí.
- Tài khoản trả phí.
- Phí cố định, theo tỷ lệ, tối thiểu/tối đa và thuế.
- Thời điểm xác định biểu phí.
- Phí có được giữ chỗ hay ghi Nợ ngay không.
- Khi lệnh bị hủy trước gửi, phí được hoàn, không thu hoặc vẫn thu theo điều khoản nào.

Nếu phí được thu từ tài khoản khác, cần có căn cứ thu phí và kiểm tra số dư tài khoản đó. Không tự động lấy phí từ tài khoản nguồn chuyển tiền khi thỏa thuận chỉ định tài khoản khác.

### 7.2. Chuyển tiền ngoại tệ

Với lệnh có quy đổi ngoại tệ, cần xác định:

- Loại tiền của tài khoản nguồn và loại tiền người thụ hưởng nhận.
- Số tiền nguyên tệ và số tiền quy đổi.
- Tỷ giá áp dụng và thời điểm chốt tỷ giá.
- Thời hạn hiệu lực của báo giá.
- Phí ngân hàng trung gian và cách phân bổ phí.
- Cách xử lý khi lệnh chờ qua thời hạn báo giá.

Nếu tỷ giá chỉ được bảo đảm trong một khoảng thời gian, lệnh chờ gửi quá thời hạn có thể cần báo giá lại và khách hàng xác nhận lại trước khi gửi. Không tự thay đổi số tiền VND bị ghi Nợ hoặc số tiền người nhận nhận mà không có căn cứ và xác nhận theo sản phẩm.

### 7.3. Ngày giá trị và ngày gửi dự kiến

Ngày khách hàng tạo lệnh, ngày ngân hàng chấp nhận, ngày gửi ra ngoài, ngày quyết toán và ngày giá trị có thể khác nhau. Cần lưu riêng:

- Ngày giao dịch/yêu cầu.
- Ngày ngân hàng chấp nhận.
- Ngày dự kiến gửi.
- Ngày thực tế gửi.
- Ngày giá trị.
- Ngày quyết toán hoặc ngày người nhận được ghi Có nếu có dữ liệu.

Không dùng ngày tiếp nhận làm ngày thanh toán hoàn tất. Nếu lệnh được chấp nhận hôm nay nhưng dự kiến gửi ở phiên ngày làm việc tiếp theo, cần thể hiện điều đó rõ ràng.

## 8. Quyền sửa và hủy khi lệnh chưa gửi

### 8.1. Sửa lệnh

Trước khi gửi ra ngoài, ngân hàng có thể cho phép sửa một số trường theo điều khoản. Cần phân biệt thay đổi không trọng yếu và thay đổi ảnh hưởng đến nghĩa vụ thanh toán:

| Trường thay đổi | Tác động nghiệp vụ |
|---|---|
| Số tiền | Tính lại số tiền giữ/ghi Nợ, phí, hạn mức và yêu cầu phê duyệt |
| Tài khoản nguồn | Kiểm tra lại chủ tài khoản, quyền, số dư và hạn mức |
| Người thụ hưởng/số tài khoản nhận | Kiểm tra lại thông tin, cảnh báo, xác thực và phê duyệt |
| Ngân hàng nhận/tuyến thanh toán | Có thể đổi kênh, phí, ngày gửi và điều kiện xử lý |
| Loại tiền/tỷ giá | Tính lại giá trị quy đổi và yêu cầu xác nhận |
| Ngày giá trị | Xác định lại phiên gửi và điều kiện ngày làm việc |
| Nội dung thanh toán | Kiểm tra yêu cầu chứng từ, mục đích và quy tắc thông tin |
| Người chịu phí | Tính lại khoản phí và tài khoản bị ghi Nợ; cần xác nhận đúng chủ thể |

Thay đổi trọng yếu phải tạo phiên bản lệnh mới hoặc lưu rõ lịch sử trước/sau và yêu cầu xác thực/phê duyệt lại. Không ghi đè dữ liệu đã được phê duyệt mà không để lại dấu vết.

### 8.2. Hủy lệnh

Nếu lệnh chưa gửi ra ngoài, ngân hàng có thể hủy theo quy tắc dịch vụ khi:

- Người yêu cầu hủy có quyền.
- Lệnh chưa vượt mốc gửi.
- Không có căn cứ pháp lý hoặc nghĩa vụ khác ngăn hủy.
- Hủy đã được phê duyệt nếu sản phẩm yêu cầu.
- Khoản giữ chỗ hoặc bút toán chờ được xử lý đúng.

Kết quả tài chính:

- Mô hình giữ chỗ: giải phóng khoản giữ; số dư sổ cái không đổi.
- Mô hình đã ghi Nợ vào tài khoản chờ: ghi bút toán đảo để khôi phục tiền gửi.
- Phí: xử lý theo biểu phí và điều khoản; không mặc định phí luôn được hoàn.
- Hạn mức: hoàn lại phần hạn mức đã dành cho lệnh, nếu chính sách tính hạn mức từ thời điểm chấp nhận.

### 8.3. Khi nào không còn là hủy trước gửi?

Nếu ngân hàng đã chuyển thông điệp ra ngoài hoặc không thể xác định thông điệp có rời hệ thống hay chưa, không được coi đây là hủy trước gửi. Khi đó:

- Nếu có bằng chứng chưa gửi và lệnh vẫn ở hàng đợi nội bộ, tiếp tục xử lý hủy.
- Nếu đã gửi, phải dùng quy trình yêu cầu thu hồi/cancel/recall theo quy tắc kênh; không bảo đảm bên ngoài sẽ hủy được.
- Nếu trạng thái gửi chưa rõ do timeout, phải tra cứu theo mã lệnh và mã thông điệp trước khi gửi lại hoặc hủy.

Ranh giới này rất quan trọng vì sau khi thông điệp ra khỏi ngân hàng, bên ngoài có thể đã tiếp nhận và bắt đầu xử lý. Khách hàng không thể mặc nhiên coi lệnh đã được hủy chỉ vì ngân hàng tiếp nhận yêu cầu hủy.

## 9. Thời điểm gửi và điều kiện chuyển sang bên ngoài

Trước khi phát hành lệnh, ngân hàng cần kiểm tra lần cuối các điều kiện thay đổi được kể từ lúc chấp nhận:

- Lệnh còn hiệu lực và chưa bị hủy/thay thế.
- Tài khoản nguồn và khoản giữ/ghi Nợ còn hợp lệ.
- Phê duyệt không bị thu hồi theo quy tắc áp dụng.
- Hạn mức và giới hạn ngày vẫn đáp ứng.
- Thông tin người thụ hưởng và ngân hàng nhận không bị thay đổi.
- Kênh thanh toán và phiên gửi đang hoạt động.
- Ngày giá trị, loại tiền và tỷ giá còn hiệu lực.
- Kiểm soát tuân thủ/gian lận không phát sinh quyết định chặn mới.
- Ngân hàng có đủ điều kiện thanh khoản và giới hạn gửi.

Khi đạt điều kiện, ngân hàng tạo thông điệp theo định dạng của kênh, gắn mã tham chiếu ngoài và ghi nhận sự kiện gửi. Chỉ sau khi có bằng chứng gửi thành công mới chuyển trạng thái sang đã gửi. Nếu gửi bị lỗi trước khi thông điệp rời hệ thống, lệnh vẫn có thể ở trạng thái chờ gửi hoặc lỗi gửi nội bộ; không tạo mã lệnh khách hàng mới.

### 9.1. Gửi theo lô

Với một số kênh, ngân hàng gom nhiều lệnh vào một lô. Khi đó cần quản lý:

- Mã lô và danh sách lệnh thành viên.
- Tổng số lệnh và tổng số tiền theo loại tiền.
- Lệnh nào được chấp nhận vào lô, lệnh nào bị loại.
- Phiên gửi và thời điểm đóng lô.
- Tổng phí hoặc khoản thu liên quan nếu có.
- Mã thông điệp/lô bên ngoài và kết quả tiếp nhận.

Một lô bị lỗi không có nghĩa tất cả lệnh thành viên đều thất bại. Cần xác định bên ngoài đã nhận toàn bộ, một phần hay chưa nhận. Không gửi lại cả lô nếu một số lệnh đã được tiếp nhận; phải xử lý theo từng mã giao dịch để tránh thanh toán trùng.

### 9.2. Gửi từng lệnh

Nếu gửi từng lệnh, mỗi lệnh có mã thông điệp và kết quả riêng. Một lệnh bị lỗi không làm các lệnh khác trong cùng tài khoản tự động thất bại. Tuy nhiên, tất cả vẫn phải cạnh tranh trên số dư và hạn mức của tài khoản.

## 10. Phân biệt gửi lại cùng lệnh và hai lệnh hợp lệ

Đây là điểm bắt buộc khi lệnh đã chấp nhận và đang chờ gửi. Một yêu cầu có thể bị truyền lại do mất phản hồi; hai lệnh khác nhau có thể cùng được chấp nhận từ một tài khoản nếu khách hàng thực sự tạo hai chỉ thị riêng.

### 10.1. Một lệnh được gửi lại

Khách hàng tạo lệnh A chuyển 30.000.000 đồng cho nhà cung cấp X. Ngân hàng đã tiếp nhận và chấp nhận lệnh, tạo khoản giữ chỗ nhưng phản hồi về kênh bị timeout. Kênh gửi lại cùng mã tham chiếu và cùng nội dung.

Đây là cùng một lệnh. Ngân hàng phải:

- Tra cứu mã lệnh gốc.
- Trả trạng thái đã chấp nhận/chờ gửi.
- Không tạo thêm khoản giữ chỗ 30.000.000 đồng.
- Không ghi Nợ tài khoản lần thứ hai.
- Không đưa hai bản ghi của cùng lệnh vào cùng hoặc hai lô gửi.

Nếu cùng mã tham chiếu được gửi lại với số tiền, tài khoản nguồn hoặc người thụ hưởng khác, phải từ chối như xung đột dữ liệu và đưa vào tra soát.

### 10.2. Hai lệnh hợp lệ cùng tài khoản

Tài khoản doanh nghiệp có số dư khả dụng 80.000.000 đồng. Kế toán tạo hai lệnh riêng:

- Lệnh A: 30.000.000 đồng cho nhà cung cấp X, mã A.
- Lệnh B: 20.000.000 đồng cho nhà cung cấp Y, mã B.

Hai lệnh có chỉ thị, mã tham chiếu và phê duyệt riêng. Nếu cả hai đủ điều kiện, ngân hàng có thể chấp nhận và giữ tổng cộng 50.000.000 đồng. Số dư khả dụng còn 30.000.000 đồng, giả sử không có khoản giữ khác và phí được thu riêng sau.

Không gộp hai lệnh thành một vì cùng tài khoản nguồn. Cũng không xem lệnh B là retry của A vì hai mã và hai nghĩa vụ khác nhau.

### 10.3. Hai lệnh độc lập cạnh tranh số dư

Nếu số dư khả dụng chỉ là 40.000.000 đồng và hai lệnh độc lập lần lượt 30.000.000 đồng và 20.000.000 đồng đến gần như đồng thời, tổng yêu cầu 50.000.000 đồng vượt số dư.

Ngân hàng phải kiểm tra và giữ tiền theo một quyết định nhất quán:

1. Lệnh A được chấp nhận và giữ 30.000.000 đồng.
2. Số dư khả dụng còn 10.000.000 đồng.
3. Lệnh B được kiểm tra trên số dư mới và bị từ chối hoặc chờ bổ sung tiền theo quy tắc sản phẩm.

Không được để cả hai lệnh cùng đọc số dư cũ 40.000.000 đồng rồi cùng được chấp nhận.

### 10.4. Hủy một lệnh không hủy lệnh còn lại

Nếu A và B là hai lệnh độc lập, khách hàng hủy A trước khi gửi thì khoản giữ và hạn mức của A được xử lý riêng. B vẫn ở trạng thái chờ gửi nếu còn hợp lệ. Không hủy toàn bộ hàng đợi của tài khoản chỉ vì một lệnh bị hủy, trừ khi có căn cứ áp dụng cho toàn tài khoản.

## 11. Các tình huống ngoại lệ và cách xử lý

| Tình huống | Rủi ro | Quy tắc xử lý |
|---|---|---|
| Lệnh nhận sau giờ chốt | Khách hàng hiểu nhầm sẽ đi ngay | Ghi nhận phiên gửi tiếp theo và ngày giá trị dự kiến |
| Lệnh chờ quá thời gian cam kết | Giữ tiền hoặc hạn mức quá lâu | Chuyển cấp, thông báo và quyết định tiếp tục/hủy theo điều khoản |
| Thiếu chứng từ sau khi đã nhận | Lệnh không đủ căn cứ để gửi | Chuyển trạng thái chờ bổ sung hoặc từ chối; không giả là đã gửi |
| Người phê duyệt bị thu hồi quyền | Lệnh dùng phê duyệt không còn hiệu lực | Kiểm tra thời điểm và yêu cầu duyệt lại nếu cần |
| Tài khoản bị tạm ngừng ghi Nợ | Lệnh chờ có thể không còn được phép gửi | Áp dụng quyết định theo phạm vi và mốc hiệu lực |
| Số dư bị sử dụng bởi giao dịch khác | Lệnh chờ không đủ tiền khi gửi | Giữ tiền ngay hoặc kiểm tra lại trước gửi theo mô hình đã công bố |
| Hạn mức ngày đã hết | Gửi vượt giới hạn | Tính lệnh chờ theo quy tắc hạn mức; không trừ lặp |
| Tỷ giá hết hiệu lực | Số tiền quy đổi thay đổi | Báo giá lại và xin xác nhận theo sản phẩm |
| Ngân hàng nhận thay đổi thông tin | Gửi sai đích | Xác minh lại thông tin và yêu cầu phê duyệt nếu thay đổi trọng yếu |
| Kênh gửi bị gián đoạn | Lệnh chờ kéo dài hoặc gửi không rõ kết quả | Giữ trạng thái, tra cứu trước khi retry, có thời hạn xử lý |
| Lệnh bị gửi hai lần vào cùng lô | Người thụ hưởng có thể nhận trùng | Đối chiếu mã lệnh, loại bản ghi trùng trước khi phát hành |
| Một phần lô đã được bên ngoài nhận | Gửi lại cả lô gây trùng | Đối chiếu từng lệnh và chỉ gửi phần chưa được tiếp nhận |
| Khách hàng yêu cầu hủy khi lệnh còn chờ | Không giải phóng tiền hoặc hủy sai lệnh | Xác nhận chưa gửi, kiểm tra quyền hủy, giải phóng/đảo đúng một lần |
| Khách hàng yêu cầu hủy sau khi đã gửi | Khách hàng kỳ vọng hủy tức thì | Chuyển sang quy trình recall/tra soát, không cam kết chắc chắn thu hồi |
| Timeout tại ranh giới gửi | Không biết thông điệp đã ra ngoài chưa | Tra cứu mã thông điệp và nhật ký gửi trước khi gửi lại |
| Gửi thành công nhưng chưa có phản hồi | Nhầm chưa gửi với chưa được chấp nhận | Trạng thái đã gửi/chờ phản hồi; không tạo thông điệp mới |
| Ngân hàng thiếu thanh khoản gửi | Lệnh chờ dù khách hàng đủ tiền | Theo dõi điều kiện cấp ngân hàng, thời hạn và thông báo phù hợp |
| Lệnh tương lai bị khách hàng thu hồi | Lệnh có thể vẫn được đưa vào phiên | Kiểm tra thời điểm thu hồi so với điểm chốt tạo lô/gửi |

## 12. Ví dụ nghiệp vụ tổng hợp

### 12.1. Lệnh được chấp nhận sau giờ chốt

Công ty Sao Mai gửi lệnh chuyển 25.000.000 đồng cho nhà cung cấp An Phú lúc 17:10. Kênh thanh toán trong ví dụ đã qua giờ chốt 17:00. Lệnh đã được xác thực, phê duyệt, kiểm tra số dư và chấp nhận nội bộ. Ngân hàng giữ 25.005.500 đồng gồm tiền chuyển và phí/thuế dự kiến.

Kết quả tại thời điểm 17:10:

- Lệnh ở trạng thái đã chấp nhận, chờ phiên gửi tiếp theo.
- Chưa có mã tiếp nhận từ hệ thống thanh toán bên ngoài.
- Số dư sổ cái chưa đổi nếu áp dụng mô hình giữ chỗ.
- Số dư khả dụng giảm 25.005.500 đồng.
- Ngày gửi dự kiến là phiên làm việc tiếp theo theo lịch kênh.

Nếu khách hàng hủy trước khi lệnh được đưa vào lô và chưa gửi, ngân hàng kiểm tra quyền hủy, hủy lệnh và giải phóng khoản giữ. Nếu lệnh được gửi trước khi yêu cầu hủy được xử lý, không còn là hủy trước gửi; ngân hàng phải tra cứu và áp dụng quy trình recall nếu kênh cho phép.

### 12.2. Lệnh được chấp nhận nhưng chờ rà soát

Công ty Sao Mai tạo lệnh 180.000.000 đồng cho một người thụ hưởng mới, vượt ngưỡng giao dịch thường gặp trong hồ sơ. Hệ thống tiếp nhận và xác thực lệnh nhưng yêu cầu phê duyệt bổ sung. Trạng thái phải là chờ phê duyệt/rà soát, chưa phải đã chấp nhận chờ gửi.

Sau khi cấp có thẩm quyền phê duyệt và các điều kiện đạt, lệnh mới chuyển sang đã chấp nhận. Nếu khách hàng không cung cấp được tài liệu cần thiết hoặc yêu cầu bị từ chối, ngân hàng kết thúc lệnh theo trạng thái phù hợp và giải phóng khoản giữ nếu đã tạo.

### 12.3. Lệnh chờ gửi bị hủy

Tài khoản có số dư sổ cái 80.000.000 đồng. Lệnh chuyển 25.000.000 đồng và phí/thuế 5.500 đồng được giữ chỗ. Số dư khả dụng còn 54.994.500 đồng.

Khách hàng yêu cầu hủy và ngân hàng xác nhận lệnh chưa gửi. Khi hủy:

- Lệnh chuyển được đánh dấu đã hủy trước gửi.
- Khoản giữ 25.000.000 đồng và 5.500 đồng được giải phóng theo chính sách phí.
- Số dư sổ cái vẫn là 80.000.000 đồng.
- Số dư khả dụng trở lại 80.000.000 đồng nếu không có khoản giữ khác.
- Hạn mức ngày được hoàn lại nếu đã dành cho lệnh theo quy tắc.

Nếu phí đã được ghi Nợ riêng trước đó, phải xử lý phí theo điều khoản và bút toán hoàn nếu được phép; không chỉ giải phóng một khoản giữ không còn tồn tại.

### 12.4. Hai lệnh độc lập và một lần gửi lại

Tài khoản có số dư khả dụng 60.000.000 đồng. Công ty tạo lệnh A 25.000.000 đồng và lệnh B 20.000.000 đồng, mỗi lệnh có mã riêng và được phê duyệt riêng. Cả hai được chấp nhận và giữ tiền; khả dụng còn 15.000.000 đồng.

Phản hồi cho lệnh A bị mất nên kênh gửi lại cùng mã A. Ngân hàng trả trạng thái A đang chờ gửi; không tạo thêm khoản giữ 25.000.000 đồng. Lệnh B vẫn là một nghĩa vụ riêng và tiếp tục trong hàng đợi.

Nếu lệnh C mới 18.000.000 đồng được gửi đến sau đó, số dư khả dụng 15.000.000 đồng không đủ; ngân hàng phải từ chối hoặc xử lý theo cơ chế thấu chi hợp lệ nếu có.

## 13. Thông tin và trạng thái cần cung cấp cho khách hàng

Khách hàng cần hiểu lệnh đang ở đâu và tiền của mình đang được xử lý thế nào. Thông tin hiển thị nên phân biệt:

| Trạng thái hiển thị | Nội dung nên giải thích |
|---|---|
| Đã nhận yêu cầu | Ngân hàng đã nhận thông tin; đang kiểm tra điều kiện |
| Chờ xác thực/phê duyệt | Cần hoàn tất xác thực hoặc phê duyệt; lệnh chưa được chấp nhận gửi |
| Đã chấp nhận, chờ gửi | Ngân hàng đã chấp nhận lệnh; lệnh đang chờ phiên/kênh gửi, chưa có xác nhận đã gửi ra ngoài |
| Đã gửi, chờ phản hồi | Ngân hàng đã gửi thông điệp; đang chờ kết quả từ hệ thống thanh toán/ngân hàng nhận |
| Bên ngoài đã tiếp nhận | Kênh thanh toán đã nhận lệnh; chưa nhất thiết người thụ hưởng đã được ghi Có |
| Đã hoàn tất | Có kết quả cuối theo quy tắc kênh |
| Bị từ chối/hủy trước gửi | Lệnh không được gửi; tiền/giữ chỗ/hạn mức được xử lý theo chính sách |
| Đang tra soát | Kết quả tại ranh giới gửi hoặc thanh toán chưa rõ; ngân hàng đang xác minh |

Thông tin hữu ích nên gồm mã tham chiếu, số tiền, người thụ hưởng, thời điểm chấp nhận, ngày gửi dự kiến, trạng thái tiền bị giữ/đã ghi Nợ, phí và thời gian dự kiến cập nhật tiếp theo. Không nên hiển thị trạng thái “thành công” ở bước chấp nhận nội bộ.

## 14. Tải cao, độ trễ và tính đúng của số dư

Trong giờ cao điểm, nhiều lệnh có thể cùng được tiếp nhận và xếp hàng chờ gửi. Ngân hàng cần bảo đảm thời gian phản hồi hợp lý, đồng thời không để lệnh vượt số dư, vượt hạn mức hoặc bị gửi lặp.

### 14.1. Chỉ số độ trễ

Nên theo dõi riêng:

- Thời gian tiếp nhận yêu cầu.
- Thời gian xác thực và phê duyệt.
- Thời gian kiểm tra số dư, hạn mức và tạo giữ chỗ.
- Thời gian từ chấp nhận đến khi được xếp vào phiên gửi.
- Thời gian từ khi xếp hàng đến khi gửi ra ngoài.
- Tuổi lớn nhất của lệnh đang chờ gửi.
- Tỷ lệ lệnh bị từ chối do hết hạn/điều kiện thay đổi.
- Tỷ lệ timeout tại ranh giới gửi.
- Thời gian tra soát và đối soát cuối ngày.

Theo dõi p50, p95, p99 theo kênh, loại tiền, tuyến thanh toán, giá trị giao dịch và khung giờ. Mục tiêu cụ thể phải lấy từ SLA của ngân hàng. Ví dụ minh họa: p95 phản hồi tiếp nhận dưới 2 giây và p95 lệnh được đưa vào phiên gửi trong vòng 5 phút ở giờ hoạt động bình thường; đây không phải chuẩn chung cho mọi ngân hàng.

Không chỉ đo độ trễ trung bình. Một số ít lệnh chờ rất lâu có thể gây khiếu nại, giữ tiền quá thời hạn và sai lệch đối soát dù p50 vẫn thấp.

### 14.2. Tính đúng số dư và hạn mức

Ngân hàng cần bảo đảm:

- Mỗi lệnh được chấp nhận chỉ giữ hoặc ghi Nợ một lần.
- Nhiều lệnh độc lập cùng tài khoản cạnh tranh trên số dư khả dụng mới nhất.
- Lệnh gửi lại cùng mã không tạo thêm giữ chỗ, bút toán hoặc lần gửi.
- Khi gửi, khoản giữ chuyển thành ghi Nợ hoặc được tất toán đúng một lần.
- Khi hủy trước gửi, khoản giữ và hạn mức được giải phóng đúng một lần.
- Phí được tính và thu theo đúng tài khoản chịu phí.
- Không dùng hạn mức thấu chi hết hiệu lực hoặc không được phép cho loại giao dịch.
- Không báo số dư khả dụng cao hơn thực tế do khoản giữ chờ chưa được tính.

Nếu ngân hàng chấp nhận lệnh nhưng chưa giữ tiền, cần kiểm tra lại số dư và hạn mức trước gửi. Nếu không đủ, xử lý theo điều khoản đã công bố; không để lệnh được chấp nhận vô điều kiện rồi âm thầm từ chối vì tiền đã bị dùng cho giao dịch khác.

### 14.3. Hàng đợi và ưu tiên gửi

Nếu ngân hàng có nhiều lệnh chờ, cần quy định thứ tự xử lý:

- Theo thời điểm chấp nhận (FIFO) hoặc theo lớp ưu tiên đã công bố.
- Lệnh ưu tiên do loại dịch vụ, ngày giá trị hoặc mức độ khẩn cấp.
- Cách xử lý lệnh có cùng thời điểm hoặc cùng khách hàng.
- Cách bảo đảm lệnh ưu tiên không làm lệnh khác hết hạn ngoài dự kiến.
- Thời gian tối đa một lệnh được giữ ở hàng đợi.
- Điều kiện chuyển cấp khi hàng đợi tăng nhanh hoặc kênh ngừng hoạt động.

Không tự thay đổi thứ tự để ưu tiên khách hàng hoặc lệnh có giá trị cao nếu không có chính sách. Nếu lệnh bị trì hoãn, cần lưu lý do và thời điểm thay đổi dự kiến.

## 15. Đối soát cuối ngày đối với lệnh đã chấp nhận nhưng chưa gửi

Đối soát cần tách lệnh đã gửi và lệnh chưa gửi. Một lệnh đang ở hàng đợi nội bộ không được xuất hiện như giao dịch đã được clearing bên ngoài tiếp nhận.

### 15.1. Đối chiếu hàng đợi nội bộ

Cuối ngày, lập danh sách:

- Mã lệnh, tài khoản nguồn và khách hàng.
- Số tiền, loại tiền, người thụ hưởng và ngày giá trị.
- Thời điểm tiếp nhận, xác thực, phê duyệt và chấp nhận.
- Trạng thái hiện tại và lý do chờ.
- Số tiền giữ chỗ hoặc bút toán đã ghi Nợ vào tài khoản chờ.
- Phí và hạn mức đã dành.
- Phiên gửi dự kiến và tuổi lệnh.
- Người/bộ phận chịu trách nhiệm và thời hạn xử lý.

### 15.2. Đối chiếu với danh sách thông điệp gửi ra ngoài

Mỗi lệnh được đánh dấu đã gửi phải có bằng chứng gửi và mã thông điệp tương ứng. Đối chiếu:

- Tổng số lệnh và tổng số tiền đã gửi theo phiên/kênh.
- Mã lệnh nội bộ với mã thông điệp bên ngoài.
- Các lệnh chờ gửi không có mã thông điệp.
- Các thông điệp đã gửi nhưng không liên kết được với lệnh nội bộ.
- Các lệnh bị loại khỏi lô và lý do.
- Lô đã gửi một phần và kết quả của từng thành viên.

Nếu lệnh chưa gửi, phải bảo đảm không có bản ghi bên ngoài xác nhận đã tiếp nhận. Nếu lệnh có trạng thái gửi chưa rõ do timeout, đưa vào nhóm riêng để tra cứu; không xếp vào nhóm chắc chắn chưa gửi.

### 15.3. Đối chiếu tiền và bút toán

Đối với mô hình giữ chỗ:

- Tổng giữ chỗ của các lệnh chờ phải khớp danh sách lệnh chờ.
- Các lệnh đã hủy phải không còn khoản giữ hiệu lực.
- Các lệnh đã ghi sổ phải được loại khỏi tổng giữ chỗ.

Đối với mô hình ghi Nợ vào tài khoản chờ:

- Tổng số tiền trong tài khoản chuyển tiền chờ gửi phải khớp các lệnh chưa gửi đã ghi Nợ.
- Lệnh đã gửi phải được tái phân loại sang clearing theo đúng bút toán.
- Lệnh hủy phải có bút toán đảo.
- Không có số dư tài khoản chờ không giải thích được bằng danh sách lệnh.

### 15.4. Xử lý lệnh tồn qua ngày

Lệnh còn chờ qua ngày phải có quyết định:

- Tiếp tục chờ sang phiên tiếp theo.
- Yêu cầu khách hàng xác nhận lại nếu ngày giá trị, tỷ giá hoặc phí thay đổi.
- Hủy và giải phóng tiền theo điều khoản.
- Chuyển cấp xử lý do vượt thời gian cam kết.

Không để lệnh tồn vô thời hạn. Không tự động hủy tất cả lệnh cuối ngày nếu hợp đồng cho phép lệnh qua ngày; cũng không tự động gửi mọi lệnh tồn vào phiên kế tiếp nếu điều kiện đã thay đổi.

## 16. Bài thực hành tự đối chiếu

### 16.1. Dữ kiện

Công ty Sao Mai có tài khoản thanh toán VND với số dư sổ cái 100.000.000 đồng, không có thấu chi. Trong ngày, ngân hàng tiếp nhận:

| Lệnh | Số tiền | Trạng thái tại 16:30 | Phí/thuế dự kiến |
|---|---:|---|---:|
| A | 30.000.000 | Đã chấp nhận, chờ phiên gửi | 5.500 |
| B | 20.000.000 | Đã chấp nhận, chờ phiên gửi | 5.500 |
| C | 15.000.000 | Chờ phê duyệt bổ sung | 5.500 |

Giả định:

- A và B đã được phê duyệt đầy đủ, đang giữ chỗ cả tiền chuyển và phí.
- C chưa được chấp nhận nên chưa giữ tiền.
- Không có giao dịch hoặc khoản giữ khác.
- Phí được thu từ cùng tài khoản nguồn khi lệnh được gửi.

### 16.2. Yêu cầu tự giải

1. Tính số dư sổ cái và số dư khả dụng tại 16:30.
2. Xác định lệnh nào đã được chấp nhận và lệnh nào chưa.
3. Nếu A bị khách hàng hủy trước khi gửi, tính lại số dư khả dụng.
4. Nếu B được gửi và ghi Nợ, xác định cách chuyển giữ chỗ thành bút toán.
5. Nếu C được phê duyệt sau đó, kiểm tra số dư khả dụng còn đủ không.
6. Nếu kênh gửi timeout sau khi phát hành B, cần làm gì trước khi gửi lại?

### 16.3. Đáp án tự kiểm tra

Tổng giữ của A và B:

~~~text
A = 30.000.000 + 5.500 = 30.005.500
B = 20.000.000 + 5.500 = 20.005.500
Tổng giữ = 50.011.000 đồng
~~~

Số dư sổ cái vẫn 100.000.000 đồng. Số dư khả dụng:

~~~text
100.000.000 - 50.011.000
= 49.989.000 đồng
~~~

Lệnh A và B đã được chấp nhận chờ gửi; C mới chờ phê duyệt nên chưa được xem là lệnh đã chấp nhận.

Nếu A được hủy trước gửi, giải phóng 30.005.500 đồng:

~~~text
Số dư khả dụng mới
= 49.989.000 + 30.005.500
= 79.994.500 đồng
~~~

Khi B được gửi và ghi Nợ, ngân hàng ghi Nợ tài khoản khách hàng 20.000.000 đồng và xử lý phí 5.500 đồng theo bút toán riêng; khoản giữ tương ứng được tất toán. Số dư sổ cái giảm tổng cộng 20.005.500 đồng, còn 79.994.500 đồng. Nếu không có khoản giữ khác, số dư khả dụng vẫn 79.994.500 đồng.

Sau khi A bị hủy và B đã ghi Nợ, C có thể được xem xét trên số dư khả dụng 79.994.500 đồng, trừ các điều kiện quyền, hạn mức và phí. Nếu C được chấp nhận và giữ 15.005.500 đồng, số dư khả dụng còn 64.989.000 đồng.

Nếu timeout sau khi phát hành B, phải tra cứu mã thông điệp và trạng thái gửi trước khi phát lại. Nếu đã gửi hoặc bên ngoài đã tiếp nhận, trả trạng thái hiện có; không tạo lệnh B mới hoặc ghi Nợ lần hai.

## 17. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra đúng ranh giới giữa tiếp nhận, chấp nhận và gửi ra bên ngoài; tác động đến tiền, hạn mức và khả năng đối soát. Giờ chốt, thời gian xử lý và biểu phí thực tế phải lấy từ điều khoản sản phẩm và SLA đã được phê duyệt.

### 17.1. Trạng thái và điều kiện chấp nhận

1. **Phân biệt đã nhận và đã chấp nhận:** Lệnh mới nhận nhưng chưa qua kiểm tra không được hiển thị là đã chấp nhận chờ gửi.
2. **Chưa gửi bên ngoài:** Lệnh đã chấp nhận nhưng chưa phát hành có trạng thái riêng và không có mã xác nhận tiếp nhận từ bên ngoài.
3. **Đủ quyền:** Chỉ lệnh có người khởi tạo, xác thực và phê duyệt đúng ma trận mới được chấp nhận.
4. **Đủ hạn mức:** Lệnh được kiểm tra trên hạn mức theo lệnh, ngày, người dùng và kênh còn hiệu lực.
5. **Đủ số dư:** Ngân hàng giữ tiền hoặc có cơ chế kiểm tra lại trước gửi theo điều khoản; không chấp nhận vô điều kiện rồi âm thầm từ chối do số dư bị sử dụng.
6. **Đúng người thụ hưởng:** Thông tin người nhận và ngân hàng nhận được kiểm tra trước khi lệnh vào hàng đợi gửi.
7. **Đúng ngày giá trị:** Lệnh ngoài giờ chốt hoặc có ngày giá trị tương lai được xếp phiên đúng và thông tin dự kiến được lưu.
8. **Kiểm soát hoàn tất:** Lệnh cần chứng từ, rà soát hoặc phê duyệt bổ sung không bị chuyển sang đã chấp nhận trước khi điều kiện đạt.

### 17.2. Tiền, phí và hạn mức

9. **Mô hình giữ chỗ:** Với số dư 80.000.000 đồng và lệnh 25.000.000 đồng cùng phí 5.500 đồng, số dư sổ cái không đổi và số dư khả dụng còn 54.994.500 đồng khi giữ chỗ.
10. **Mô hình ghi Nợ chờ:** Nếu ghi Nợ khi chấp nhận, tài khoản chờ được ghi Có và số dư khách hàng giảm đúng một lần.
11. **Không trộn mô hình:** Một lệnh không đồng thời bị trừ cả khoản giữ chỗ và bút toán ghi Nợ đại diện cùng nghĩa vụ.
12. **Gửi thành công:** Khi giữ chỗ chuyển thành ghi Nợ, khoản giữ được tất toán; không trừ khả dụng lần thứ hai.
13. **Hủy trước gửi:** Giữ chỗ được giải phóng hoặc bút toán chờ được đảo; số dư và hạn mức được khôi phục đúng.
14. **Phí:** Phí/thuế được tính theo biểu phí, bên chịu phí và tài khoản thu phí đã xác định.
15. **Tỷ giá:** Lệnh ngoại tệ vượt thời hạn báo giá phải được xử lý theo quy tắc báo giá lại/xác nhận, không tự thay đổi số tiền.
16. **Hạn mức ngày:** Lệnh chờ được tính vào hạn mức đúng thời điểm theo chính sách và không bị trừ lặp khi gửi.

### 17.3. Sửa, hủy và gửi ra ngoài

17. **Sửa trọng yếu:** Thay đổi số tiền, tài khoản nguồn, người thụ hưởng hoặc loại tiền làm phát sinh kiểm tra/phê duyệt lại theo quy tắc.
18. **Hủy trước gửi:** Chỉ hủy theo luồng trước gửi khi có bằng chứng lệnh chưa rời hệ thống gửi và người yêu cầu có quyền.
19. **Sau khi gửi:** Yêu cầu hủy sau mốc gửi được chuyển sang quy trình recall/tra soát; không cam kết đã hủy ngay.
20. **Bằng chứng gửi:** Trạng thái đã gửi chỉ được ghi khi có bằng chứng phát hành thông điệp và mã liên kết.
21. **Gửi theo lô:** Kết quả được đối chiếu theo từng lệnh thành viên; không gửi lại cả lô nếu chỉ một phần chưa được tiếp nhận.
22. **Lệnh tồn:** Lệnh chờ qua ngày có quyết định tiếp tục, xác nhận lại hoặc hủy theo điều khoản; không tồn vô thời hạn.

### 17.4. Chống trùng, tải cao và đối soát

23. **Retry cùng mã:** Cùng mã tham chiếu và cùng nội dung được gửi lại chỉ trả trạng thái lệnh gốc; không tạo thêm khoản giữ, bút toán hoặc lần gửi.
24. **Xung đột mã:** Cùng mã nhưng khác số tiền, tài khoản nguồn hoặc người thụ hưởng bị từ chối và đưa vào tra soát.
25. **Hai lệnh độc lập:** Hai mã riêng, chỉ thị và phê duyệt riêng được xử lý độc lập nếu đủ số dư và hạn mức.
26. **Cạnh tranh số dư:** Hai lệnh độc lập đồng thời không cùng sử dụng một số dư cũ để được chấp nhận vượt khả năng.
27. **Trạng thái timeout:** Timeout tại ranh giới gửi không tự động bị coi là chưa gửi; phải tra cứu nhật ký và mã thông điệp trước khi retry.
28. **Độ trễ:** Báo cáo có p50, p95, p99 cho tiếp nhận, phê duyệt, giữ tiền, chờ gửi, phát hành và tra soát.
29. **Đối soát hàng đợi:** Tổng số lệnh và tổng số tiền chờ gửi khớp với khoản giữ hoặc tài khoản chờ tương ứng.
30. **Đối soát bên ngoài:** Mỗi lệnh đã gửi liên kết được với thông điệp; lệnh chưa gửi không bị ghi nhận như đã được bên ngoài tiếp nhận.
31. **Đối soát phí/hạn mức:** Phí, hạn mức đã dành và số tiền đã thu được đối chiếu đúng với trạng thái từng lệnh.
32. **Ngoại lệ cuối ngày:** Lệnh chờ quá hạn, giữ tiền không có lệnh, lệnh đã hủy còn giữ, thông điệp gửi không có lệnh hoặc lệnh chưa rõ kết quả được đưa vào danh sách xử lý.
33. **Dấu vết:** Mọi thay đổi trạng thái, sửa/hủy, phê duyệt, lần gửi và điều chỉnh số dư lưu người/cơ chế thực hiện, thời điểm, lý do và mã tham chiếu.

## 18. Nguyên tắc vận hành xuyên suốt

Lệnh được tiếp nhận nhưng chưa gửi là một trạng thái nội bộ có tác động đến trách nhiệm xử lý, số dư, hạn mức và thông tin khách hàng. Ngân hàng phải phân biệt nhận yêu cầu, xác thực, phê duyệt, chấp nhận, chờ gửi, đã gửi và hoàn tất. Chỉ khi có bằng chứng phát hành thông điệp mới được kết luận lệnh đã gửi ra ngoài.

Trong thời gian chờ, tiền phải được quản lý theo một mô hình nhất quán: giữ chỗ hoặc ghi Nợ vào tài khoản chờ. Khi gửi, hủy hoặc từ chối, khoản giữ, bút toán, phí và hạn mức phải được tất toán đúng một lần. Không để khách hàng mất khả năng sử dụng tiền mà không biết lý do và thời hạn xử lý; cũng không giải phóng tiền khi lệnh có thể đã rời ngân hàng.

Một yêu cầu gửi lại cùng mã không tạo thêm lệnh; hai lệnh độc lập phải được kiểm tra riêng trên số dư và hạn mức mới nhất. Khi kết quả gửi chưa rõ, phải tra cứu mã lệnh và thông điệp trước khi gửi lại hoặc hủy. Trong tải cao, yêu cầu về độ trễ phải đi cùng tính đúng của số dư, khả năng theo dõi hàng đợi và đối soát được từng lệnh với thông điệp bên ngoài.
