# Nhiều yêu cầu rút vốn cùng sử dụng phần hạn mức còn lại

Một hạn mức tín dụng có thể được sử dụng qua nhiều lần rút vốn trong thời hạn đã thỏa thuận. Khi khách hàng gửi nhiều yêu cầu rút vốn gần nhau, ngân hàng phải xác định phần hạn mức còn khả dụng sau khi tính cả số đã giải ngân và các yêu cầu đã được giữ chỗ nhưng chưa hoàn tất. Mỗi yêu cầu rút vốn hợp lệ có mã riêng; các yêu cầu này cùng làm giảm phần hạn mức còn lại. Một yêu cầu bị gửi lại do timeout vẫn là cùng một chỉ thị và không được giữ chỗ hoặc giải ngân lần hai.

Vấn đề nghiệp vụ quan trọng là tránh để nhiều yêu cầu cùng đọc một số dư hạn mức cũ rồi cùng được chấp thuận vượt tổng hạn mức. Ví dụ hạn mức được duyệt là 1 tỷ đồng, đã giải ngân 400 triệu đồng nên còn 600 triệu đồng. Nếu khách hàng gửi hai yêu cầu độc lập 350 triệu và 300 triệu, tổng yêu cầu là 650 triệu đồng. Ngân hàng không thể chấp thuận cả hai toàn bộ chỉ vì mỗi yêu cầu riêng lẻ đều nhỏ hơn 600 triệu đồng. Phải giữ chỗ và cập nhật phần còn lại theo từng quyết định.

Phải phân biệt bốn đại lượng:

- **Hạn mức được duyệt:** giới hạn tối đa theo quyết định tín dụng/hợp đồng.
- **Số đã giải ngân hoặc đã sử dụng:** phần hạn mức đã được rút vốn hoặc sử dụng cho sản phẩm tín dụng khác theo quy tắc của hợp đồng.
- **Số giữ chỗ:** phần hạn mức dành cho yêu cầu đã qua bước phê duyệt/đặt chỗ nhưng chưa hoàn tất thanh toán.
- **Hạn mức còn khả dụng:** phần có thể tiếp tục rút sau khi trừ số đã sử dụng và số giữ chỗ theo quy tắc sản phẩm.

Hạn mức được duyệt không phải tiền đã chuyển cho khách hàng và không tự động trở thành dư nợ. Giữ chỗ hạn mức cũng chưa phải dư nợ gốc. Dư nợ chỉ tăng khi ngân hàng thực hiện giải ngân và ghi nhận hợp lệ.

## 1. Phân biệt hạn mức, cam kết, giữ chỗ và dư nợ

| Khái niệm | Ý nghĩa nghiệp vụ | Có phải dư nợ gốc không? |
|---|---|---|
| Hạn mức được duyệt | Mức tối đa cấp có thẩm quyền cho phép khách hàng sử dụng theo điều kiện. | Không. |
| Cam kết tín dụng | Nghĩa vụ/cam kết của ngân hàng cung cấp vốn theo hợp đồng khi khách hàng đáp ứng điều kiện. | Không, nếu chưa giải ngân. |
| Hạn mức đã sử dụng | Phần hạn mức đã được dùng theo định nghĩa của sản phẩm, có thể gồm dư nợ và các cấu phần sử dụng khác. | Không phải lúc nào cũng trùng dư nợ gốc. |
| Số tiền yêu cầu rút vốn | Số tiền khách hàng đề nghị trong một chỉ thị cụ thể. | Không. |
| Số giữ chỗ (reservation) | Phần hạn mức tạm dành cho một yêu cầu đã đủ điều kiện giữ chỗ. | Không. |
| Số đang chuyển/đang quyết toán | Số tiền đã được gửi đi nhưng chưa có kết quả cuối cùng. | Có thể đã được ghi nhận dư nợ tùy thời điểm hạch toán và quy tắc sản phẩm; phải theo dõi riêng. |
| Dư nợ gốc | Số tiền đã giải ngân và còn phải hoàn trả. | Có. |
| Hạn mức còn khả dụng | Phần còn có thể sử dụng sau các khoản sử dụng/giữ chỗ theo hợp đồng. | Không. |

Trong một khoản vay theo hạn mức, ngân hàng có thể quản lý cả cam kết chưa giải ngân và dư nợ đã giải ngân. Tùy sản phẩm, phần cam kết chưa rút có thể được theo dõi ngoài bảng, trong hệ thống quản trị cam kết hoặc trong tính toán rủi ro. Cách hạch toán cam kết phải theo chính sách kế toán; không được ghi nhận toàn bộ hạn mức thành dư nợ cho vay khi chưa giải ngân.

## 2. Công thức xác định phần hạn mức còn khả dụng

Với hạn mức tín dụng đơn giản, có thể mô hình hóa:

**Hạn mức còn khả dụng = Hạn mức được duyệt - Giá trị sử dụng tính vào hạn mức - Số giữ chỗ cho các yêu cầu đang xử lý.**

Trong đó:

- Giá trị sử dụng tính vào hạn mức được xác định theo loại facility: với hạn mức quay vòng thường là dư nợ gốc hiện tại cộng các khoản sử dụng khác; với hạn mức không quay vòng là số vốn đã rút lũy kế được tính vào quyền rút vốn, không tự giảm khi khách hàng trả gốc.
- Số giữ chỗ là tổng các yêu cầu độc lập đã được chấp thuận giữ hạn mức nhưng chưa được chuyển thành khoản sử dụng thực tế.
- Các khoản sử dụng khác như bảo lãnh, thư tín dụng, thấu chi hoặc khoản cam kết phụ chỉ được cộng vào khi hợp đồng quy định dùng chung hạn mức.

Với hạn mức dùng chung cho nhiều sản phẩm, công thức cần mở rộng:

**Hạn mức còn khả dụng = Hạn mức tổng - Giá trị sử dụng của facility và sản phẩm dùng chung - Số giữ chỗ của các yêu cầu đang xử lý.**

Không cộng trùng cùng một khoản ở hai nhóm. Ví dụ một lệnh giải ngân đã được hạch toán dư nợ thì phần giữ chỗ tương ứng phải được chuyển đổi/giải phóng; không tiếp tục trừ cả dư nợ và khoản giữ chỗ của cùng lệnh.

Đối với hạn mức không quay vòng, cần theo dõi riêng **dư nợ hiện tại** và **số vốn đã rút lũy kế**. Khi khách hàng trả gốc, dư nợ hiện tại giảm nhưng số vốn đã rút lũy kế vẫn được tính vào quyền rút vốn; vì vậy phần hạn mức có thể sử dụng không tự tăng. Với hạn mức quay vòng, phần gốc đã trả có thể khôi phục quyền rút sau khi tiền được ghi nhận và điều kiện hợp đồng được đáp ứng.

### 2.1. Ví dụ cơ bản

Hạn mức được duyệt 1.000.000.000 đồng, đã giải ngân 400.000.000 đồng, chưa có yêu cầu giữ chỗ:

| Thành phần | Số tiền |
|---|---:|
| Hạn mức được duyệt | 1.000.000.000 |
| Đã giải ngân/đã sử dụng | 400.000.000 |
| Đang giữ chỗ | 0 |
| Còn khả dụng | 600.000.000 |

Khách hàng có thể gửi một hoặc nhiều yêu cầu mới, nhưng tổng số tiền được chấp thuận và giữ chỗ không được làm phần sử dụng/giữ chỗ vượt giới hạn áp dụng.

### 2.2. Phân biệt hạn mức cam kết với hạn mức rút vốn

Hợp đồng có thể cam kết ngân hàng duy trì một hạn mức trong một thời gian, nhưng quyền rút vốn còn phụ thuộc điều kiện sử dụng, ngày hết hạn rút vốn, chứng từ và hạn mức phụ. Khách hàng có thể còn hạn mức danh nghĩa nhưng không còn quyền rút nếu:

- Đã hết thời hạn rút vốn.
- Có điều kiện tiên quyết chưa đạt hoặc cam kết bị vi phạm.
- Hạn mức phụ theo mục đích/đồng tiền đã hết.
- Hạn mức bị giảm, tạm dừng hoặc hủy theo quyết định hợp lệ.
- Khách hàng không đáp ứng điều kiện tín dụng tại thời điểm rút vốn.

Do đó, số khả dụng tính toán dương không đồng nghĩa yêu cầu rút vốn chắc chắn được chấp thuận.

## 3. Các loại hạn mức cần kiểm soát

Một giao dịch rút vốn có thể chịu nhiều giới hạn đồng thời. Hệ thống nghiệp vụ phải kiểm tra tất cả giới hạn áp dụng, không chỉ hạn mức tổng của khoản vay.

| Loại hạn mức | Ví dụ | Cách kiểm tra |
|---|---|---|
| Hạn mức khách hàng/tập đoàn | Tổng cấp tín dụng cho một khách hàng hoặc nhóm liên quan. | Cộng các khoản vay và cam kết thuộc phạm vi hợp nhất theo chính sách. |
| Hạn mức khoản vay/facility | Hạn mức vốn lưu động 1 tỷ đồng. | Dư nợ và giữ chỗ của facility không vượt hạn mức. |
| Hạn mức phụ/sublimit | Tối đa 300 triệu đồng cho nhập hàng, 200 triệu đồng cho chi phí vận hành. | Giao dịch phải đúng mục đích và không vượt hạn mức phụ. |
| Hạn mức theo sản phẩm | Vay, thấu chi, bảo lãnh hoặc thư tín dụng. | Xác định sản phẩm nào sử dụng hạn mức chung và sản phẩm nào có hạn mức riêng. |
| Hạn mức theo đồng tiền | Hạn mức VND hoặc ngoại tệ. | Quy đổi theo tỷ giá và thời điểm quy định; kiểm tra giới hạn từng đồng tiền. |
| Hạn mức mỗi lần rút | Tối đa 200 triệu đồng/lần. | Kiểm tra số tiền từng chỉ thị, ngoài kiểm tra tổng hạn mức. |
| Hạn mức ngày/kỳ | Tổng giải ngân tối đa trong ngày hoặc tháng. | Cộng các lệnh đã giải ngân và các lệnh giữ chỗ trong kỳ theo chính sách. |
| Hạn mức theo mục đích/nhà cung cấp | Chi trả cho nhà cung cấp đã được phê duyệt. | Đối chiếu chứng từ, người thụ hưởng và số tiền còn được phép thanh toán. |
| Hạn mức theo thời hạn | Chỉ được rút trong thời gian cam kết. | Kiểm tra ngày tiếp nhận/chấp nhận và ngày giá trị theo hợp đồng. |
| Hạn mức dealer/người phê duyệt | Ngưỡng số tiền người xử lý được phép duyệt. | Yêu cầu cấp duyệt cao hơn khi vượt thẩm quyền. |

Nếu một yêu cầu đạt hạn mức facility nhưng vượt hạn mức phụ, ngân hàng phải từ chối hoặc yêu cầu điều chỉnh đúng mục đích/đúng thẩm quyền. Không tự động lấy phần dư của một sublimit để bù cho sublimit khác nếu quyết định tín dụng không cho phép.

## 4. Vòng đời của một yêu cầu rút vốn

Mỗi yêu cầu rút vốn cần có mã định danh riêng, gắn với mã khoản vay/facility nhưng không dùng mã khoản vay làm mã chống trùng cho mọi lần rút.

| Trạng thái | Ý nghĩa | Tác động đến hạn mức |
|---|---|---|
| Nháp | Khách hàng đang lập yêu cầu, chưa gửi chính thức. | Chưa giữ chỗ. |
| Đã gửi/chờ kiểm tra | Ngân hàng đã tiếp nhận và kiểm tra thông tin. | Thường chưa giữ chỗ cho đến mốc được quy định. |
| Chờ phê duyệt | Đang kiểm tra điều kiện và thẩm quyền. | Tùy chính sách có thể chưa giữ hoặc giữ tạm một phần. Phải nêu rõ quy tắc. |
| Đã phê duyệt, chờ thực hiện | Yêu cầu được chấp thuận và dành hạn mức cho khoản rút. | Tạo reservation theo số tiền được duyệt. |
| Đang giải ngân/đang chuyển | Lệnh đã được gửi để thanh toán. | Giữ chỗ được chuyển trạng thái; phải tránh trừ đồng thời cả reservation và dư nợ của cùng khoản. |
| Giải ngân một phần | Một phần số tiền đã chuyển thành công. | Phần thành công chuyển thành dư nợ; phần chưa thực hiện tiếp tục giữ hoặc giải phóng theo kết quả. |
| Hoàn tất | Toàn bộ số tiền được giải ngân hợp lệ. | Reservation được chuyển hết thành sử dụng/dư nợ. |
| Bị từ chối | Không chấp thuận yêu cầu. | Không giữ chỗ; nếu đã giữ tạm thì giải phóng. |
| Bị hủy | Khách hàng/ngân hàng hủy theo căn cứ hợp lệ. | Giải phóng phần giữ chỗ chưa sử dụng. |
| Hết hiệu lực | Yêu cầu hoặc phê duyệt đã quá hạn. | Giải phóng reservation sau khi xác nhận chưa có thanh toán đang diễn ra. |
| Chưa rõ kết quả | Đã gửi lệnh nhưng chưa xác định thanh toán thành công/thất bại. | Tiếp tục giữ phần liên quan; không cấp phần đó cho yêu cầu mới cho đến khi đối soát. |

Điểm bắt đầu giữ chỗ phải được xác định trong chính sách. Một số ngân hàng giữ hạn mức khi yêu cầu được phê duyệt; một số giữ tạm từ lúc tiếp nhận hoặc khi bắt đầu thực hiện. Dù chọn mốc nào, cùng một yêu cầu chỉ được giữ một lần và các yêu cầu độc lập phải được cộng dồn.

## 5. Nhiều yêu cầu độc lập cùng sử dụng phần hạn mức còn lại

Khi có nhiều yêu cầu, ngân hàng phải tính hạn mức còn khả dụng sau từng lần chấp thuận/giữ chỗ. Không được kiểm tra từng yêu cầu riêng lẻ trên cùng một số dư ban đầu rồi chấp thuận tất cả.

### 5.1. Ví dụ hai yêu cầu vượt phần còn lại

Hạn mức 1.000.000.000 đồng; đã giải ngân 400.000.000 đồng; phần còn khả dụng ban đầu 600.000.000 đồng. Khách hàng gửi:

- Yêu cầu R-001: 350.000.000 đồng.
- Yêu cầu R-002: 300.000.000 đồng.

Nếu R-001 được duyệt và giữ chỗ trước:

| Thành phần | Trước R-001 | Sau khi giữ R-001 |
|---|---:|---:|
| Hạn mức được duyệt | 1.000.000.000 | 1.000.000.000 |
| Đã giải ngân | 400.000.000 | 400.000.000 |
| Reservation | 0 | 350.000.000 |
| Còn khả dụng | 600.000.000 | 250.000.000 |

R-002 yêu cầu 300.000.000 đồng nhưng chỉ còn 250.000.000 đồng. Ngân hàng phải áp dụng một trong các cách đã được quy định:

- Từ chối R-002 do vượt phần còn lại.
- Chuyển R-002 sang chờ hạn mức nếu sản phẩm và khách hàng chấp thuận.
- Đề xuất giải ngân một phần 250.000.000 đồng nếu khách hàng đồng ý và cấp có thẩm quyền phê duyệt phần điều chỉnh.
- Trình tăng hạn mức theo quy trình mới; không tự nâng hạn mức để đáp ứng yêu cầu.

Không được âm thầm cắt yêu cầu từ 300 triệu xuống 250 triệu đồng rồi coi khách hàng đã đồng ý.

### 5.2. Ví dụ hai yêu cầu cùng nằm trong hạn mức

Với cùng hạn mức còn 600.000.000 đồng, khách hàng gửi R-101 là 250.000.000 đồng và R-102 là 300.000.000 đồng. Nếu cả hai đáp ứng điều kiện và được duyệt, tổng giữ chỗ là 550.000.000 đồng; phần còn khả dụng còn 50.000.000 đồng.

| Thành phần | Sau R-101 | Sau R-102 |
|---|---:|---:|
| Đã giải ngân | 400.000.000 | 400.000.000 |
| Giữ chỗ R-101 | 250.000.000 | 250.000.000 |
| Giữ chỗ R-102 | 0 | 300.000.000 |
| Tổng giữ chỗ | 250.000.000 | 550.000.000 |
| Còn khả dụng | 350.000.000 | 50.000.000 |

Mỗi yêu cầu có mã riêng, điều kiện riêng và chứng từ riêng. Khi giải ngân, số giữ chỗ của từng yêu cầu được chuyển thành số đã sử dụng; tổng mức sử dụng không đổi chỉ vì chuyển trạng thái từ giữ chỗ sang dư nợ.

## 6. Quy tắc ưu tiên khi nhiều yêu cầu đến cùng lúc

Nếu nhiều yêu cầu cùng tranh phần hạn mức còn lại, ngân hàng cần có quy tắc thứ tự xử lý. Không mặc nhiên cho rằng yêu cầu gửi trước luôn được ưu tiên nếu hợp đồng hoặc chính sách không quy định.

Các căn cứ ưu tiên có thể gồm:

- Thời điểm yêu cầu được tiếp nhận hợp lệ.
- Mức độ hoàn tất điều kiện và chứng từ.
- Mục đích sử dụng vốn đã được phê duyệt.
- Ngày đến hạn thanh toán cho nhà cung cấp.
- Nhóm sản phẩm hoặc sublimit được cấp riêng.
- Quy tắc phân bổ đã thỏa thuận trong hợp đồng.
- Quyết định của cấp có thẩm quyền trong tình huống ngoại lệ.

Thời điểm gửi yêu cầu và thời điểm được chấp thuận giữ chỗ có thể khác nhau. Cần lưu cả hai để giải quyết tranh chấp ưu tiên. Nếu hai yêu cầu cùng được xử lý tại một thời điểm, ngân hàng phải có cách xác định thứ tự hợp lệ và ghi nhận kết quả nhất quán.

Không được ưu tiên một yêu cầu bằng thao tác thủ công ngoài quy trình nếu việc đó làm mất quyền sử dụng hạn mức đã cam kết cho khách hàng khác hoặc vi phạm điều kiện hợp đồng.

## 7. Giữ chỗ hạn mức và giải phóng reservation

Giữ chỗ là bước quản trị hạn mức, không phải giao dịch tiền. Nó ngăn các yêu cầu khác sử dụng cùng phần hạn mức trong khi ngân hàng đang thực hiện yêu cầu đã được chấp thuận.

### 7.1. Khi nào tạo reservation

Chính sách phải quy định reservation được tạo khi:

- Yêu cầu đã qua kiểm tra điều kiện và được phê duyệt.
- Lệnh giải ngân đã sẵn sàng gửi đi.
- Một phần hạn mức được cấp có điều kiện cho yêu cầu trong thời hạn xác định.

Nếu yêu cầu chỉ mới ở trạng thái nháp hoặc đang bổ sung hồ sơ, có thể chưa giữ chỗ. Nếu ngân hàng cần giữ tạm để tránh cấp vượt hạn mức trong thời gian phê duyệt, phải ghi rõ thời hạn và điều kiện tự giải phóng.

### 7.2. Khi nào giải phóng reservation

Reservation có thể được giải phóng khi:

- Yêu cầu bị từ chối trước giải ngân.
- Khách hàng hủy hợp lệ và ngân hàng xác nhận chưa có thanh toán đang xử lý.
- Yêu cầu/phê duyệt hết hiệu lực và không còn giao dịch đang chuyển.
- Phần giải ngân thất bại đã được xác nhận và tiền chưa rời ngân hàng hoặc đã quay về đầy đủ.
- Phần yêu cầu chưa sử dụng bị hủy/giảm theo phê duyệt hợp lệ.

Không giải phóng reservation chỉ vì giao dịch timeout. Khi kết quả chưa rõ, ngân hàng phải tra cứu giao dịch gốc và giữ phần hạn mức liên quan cho đến khi xác định trạng thái.

### 7.3. Giải ngân một phần

Nếu yêu cầu 300.000.000 đồng được giữ chỗ nhưng chỉ chuyển thành công 200.000.000 đồng:

- 200.000.000 đồng được chuyển thành số đã giải ngân/dư nợ theo bút toán.
- 100.000.000 đồng còn lại tiếp tục giữ chỗ nếu lệnh còn hiệu lực và khách hàng vẫn có nhu cầu.
- Nếu khách hàng hủy phần còn lại hoặc thời hạn hết, giải phóng 100.000.000 đồng sau khi xác nhận không còn lệnh đang xử lý.

Không vừa giữ đủ 300 triệu đồng vừa cộng thêm 200 triệu đồng vào số đã sử dụng cho cùng lệnh; điều đó sẽ làm hạn mức bị trừ hai lần.

## 8. Hạn mức quay vòng và không quay vòng

Việc khách hàng trả nợ có khôi phục phần hạn mức đã sử dụng hay không phụ thuộc loại sản phẩm và hợp đồng.

| Loại hạn mức | Khi khách hàng trả gốc | Hạn mức có khôi phục không? |
|---|---|---|
| Không quay vòng (non-revolving) | Dư nợ gốc giảm. | Không tự động khôi phục quyền rút vốn; phần đã trả không được rút lại trừ khi quyết định/hợp đồng cho phép. |
| Quay vòng (revolving) | Dư nợ gốc giảm sau khi khoản trả được ghi nhận hợp lệ. | Có thể khôi phục phần khả dụng theo điều khoản và ngày giá trị. |
| Hạn mức theo món/đợt cố định | Từng lần rút vốn có lịch và số tiền riêng. | Không mặc nhiên cho phép rút lại số đã trả. |
| Thấu chi | Sử dụng và hoàn trả trong hạn mức tài khoản. | Hạn mức khả dụng thường tăng khi tiền trả vào được ghi nhận, theo điều kiện sản phẩm. |

Ví dụ hạn mức quay vòng 500.000.000 đồng, dư nợ 300.000.000 đồng, không có reservation. Khách hàng trả gốc 100.000.000 đồng đã được ghi nhận; dư nợ còn 200.000.000 đồng và hạn mức khả dụng có thể tăng lên 300.000.000 đồng. Nếu khoản trả mới chỉ ở trạng thái chờ quyết toán, không được khôi phục hạn mức trước thời điểm quy định.

Với hạn mức không quay vòng 500.000.000 đồng, khách hàng đã rút lũy kế 300.000.000 đồng và trả lại 100.000.000 đồng. Dư nợ hiện tại giảm còn 200.000.000 đồng nhưng số vốn đã rút lũy kế vẫn là 300.000.000 đồng; quyền rút vốn còn lại vẫn là 200.000.000 đồng, không tự tăng lên 300 triệu đồng.

## 9. Hạn mức dùng chung, hạn mức phụ và quy đổi ngoại tệ

Một facility có thể dùng chung cho nhiều hình thức cấp tín dụng. Ví dụ khách hàng có hạn mức tổng 2 tỷ đồng, trong đó sử dụng cho vay 1,2 tỷ, bảo lãnh 500 triệu và thư tín dụng 300 triệu. Nếu hợp đồng quy định các sản phẩm dùng chung hạn mức, tổng mức sử dụng là 2 tỷ đồng và không còn phần khả dụng.

Nếu một sản phẩm có hạn mức phụ, ngân hàng phải kiểm tra cả hạn mức tổng và hạn mức phụ. Ví dụ hạn mức tổng còn 400 triệu đồng nhưng sublimit nhập hàng chỉ còn 100 triệu; yêu cầu nhập hàng 150 triệu không được chấp thuận toàn bộ chỉ vì hạn mức tổng còn đủ.

Với khoản rút bằng ngoại tệ trong hạn mức quy đổi VND, cần xác định:

- Tỷ giá quy đổi dùng để kiểm tra hạn mức.
- Thời điểm chốt tỷ giá (lúc phê duyệt, lúc giữ chỗ hay lúc giải ngân).
- Cách xử lý khi tỷ giá thay đổi trước giải ngân.
- Biên độ dự phòng và giới hạn từng đồng tiền.
- Cách giải phóng phần giữ chỗ nếu số tiền quy đổi thực tế thấp hơn/dưới mức đã giữ.

Không dùng tỷ giá tại thời điểm khác nhau cho các yêu cầu đồng thời nếu chính sách yêu cầu cùng một mốc định giá. Khi tỷ giá làm tổng giá trị quy đổi vượt hạn mức, phải yêu cầu điều chỉnh số tiền, bổ sung phê duyệt hoặc từ chối theo quy tắc; không tự ghi nhận vượt.

## 10. Điều kiện rút vốn và chứng từ cho từng yêu cầu

Một yêu cầu rút vốn chỉ được sử dụng hạn mức khi đáp ứng điều kiện của facility và điều kiện riêng của lần rút:

- Facility còn hiệu lực và còn quyền rút vốn.
- Khách hàng không có sự kiện vi phạm làm dừng quyền rút.
- Điều kiện tiên quyết áp dụng cho khoản vay/đợt rút đã đạt hoặc được miễn trừ đúng thẩm quyền.
- Mục đích sử dụng vốn phù hợp quyết định tín dụng.
- Hóa đơn, hợp đồng, đề nghị thanh toán hoặc chứng từ sử dụng vốn hợp lệ.
- Người thụ hưởng và tài khoản nhận tiền được xác minh.
- Số tiền và đồng tiền nằm trong hạn mức tổng, sublimit và hạn mức mỗi lần.
- Ngày giá trị nằm trong thời hạn được phép.
- Phê duyệt đúng cấp nếu vượt ngưỡng thông thường.

Nếu một yêu cầu không đạt điều kiện, ngân hàng không nên giữ hạn mức vô thời hạn. Cần quy định thời hạn bổ sung, thời điểm reservation bắt đầu/kết thúc và cách xử lý khi khách hàng không hoàn tất.

## 11. Tác động đến số dư tài khoản, hạn mức và dư nợ

Yêu cầu rút vốn, phê duyệt và giữ chỗ không nhất thiết tạo bút toán trên tài khoản khách hàng. Tác động cần được tách theo trạng thái.

| Sự kiện | Hạn mức | Dư nợ gốc | Tài khoản tiền gửi khách hàng |
|---|---|---|---|
| Khách hàng gửi yêu cầu | Có thể chưa thay đổi hoặc giữ tạm theo chính sách. | Không đổi. | Không đổi. |
| Yêu cầu được duyệt và giữ chỗ | Phần khả dụng giảm theo số giữ chỗ. | Không đổi. | Không đổi. |
| Lệnh giải ngân thành công | Reservation chuyển thành phần đã sử dụng; tổng mức sử dụng không bị trừ hai lần. | Tăng theo số tiền giải ngân. | Tăng nếu tiền ghi Có vào tài khoản khách hàng; nếu trả nhà cung cấp thì tài khoản người thụ hưởng tăng. |
| Giải ngân một phần | Phần thành công chuyển thành sử dụng; phần chưa thực hiện tiếp tục giữ hoặc được giải phóng. | Tăng theo phần thực tế. | Tăng theo số tiền thực nhận nếu khách hàng là người nhận. |
| Yêu cầu bị từ chối/hủy trước giải ngân | Reservation được giải phóng. | Không đổi. | Không đổi. |
| Khách hàng trả gốc | Dư nợ giảm; khả dụng tăng hay không tùy loại hạn mức. | Giảm theo gốc đã thu. | Giảm theo số tiền ghi Nợ tài khoản trả nợ. |
| Giao dịch chưa rõ kết quả | Giữ phần hạn mức liên quan cho đến khi xác định. | Có thể đã tăng nếu bút toán giải ngân đã ghi; không được tăng lần hai. | Theo dõi số tiền đã ghi Nợ/Ghi Có và trạng thái chuyển tiền. |

### 11.1. Ví dụ chuyển reservation thành dư nợ

Hạn mức 1 tỷ đồng, dư nợ 400 triệu đồng. Yêu cầu R-001 được giữ chỗ 350 triệu đồng:

| Trạng thái | Dư nợ | Reservation | Mức đã sử dụng + giữ chỗ | Còn khả dụng |
|---|---:|---:|---:|---:|
| Trước yêu cầu | 400.000.000 | 0 | 400.000.000 | 600.000.000 |
| Đã giữ R-001 | 400.000.000 | 350.000.000 | 750.000.000 | 250.000.000 |
| R-001 giải ngân thành công | 750.000.000 | 0 | 750.000.000 | 250.000.000 |

Khi giải ngân thành công, reservation 350 triệu đồng không còn tồn tại như một khoản giữ chỗ độc lập. Dư nợ tăng 350 triệu đồng; tổng mức sử dụng/giữ chỗ vẫn là 750 triệu đồng.

## 12. Bút toán kế toán minh họa

Tên tài khoản kế toán cụ thể tùy ngân hàng, sản phẩm và chính sách kế toán. Các bút toán dưới đây minh họa nguyên tắc ghi nhận.

### 12.1. Phê duyệt hạn mức và giữ chỗ

Phê duyệt hạn mức 1 tỷ đồng hoặc giữ chỗ 350 triệu đồng cho một yêu cầu chưa tự tạo bút toán ghi Nợ dư nợ cho vay và ghi Có tiền gửi khách hàng. Ngân hàng cập nhật dữ liệu hạn mức/commitment/reservation. Cam kết chưa giải ngân có thể được theo dõi ngoài bảng hoặc theo cơ chế quản trị phù hợp; phải tách khỏi dư nợ đã giải ngân.

### 12.2. Giải ngân vào tài khoản khách hàng

Giải ngân R-001 số tiền 350.000.000 đồng:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Cho vay khách hàng/dư nợ gốc | 350.000.000 |  |
| Tiền gửi thanh toán của khách hàng |  | 350.000.000 |

Reservation 350 triệu được chuyển thành số đã sử dụng. Không ghi thêm một bút toán chỉ vì reservation được giải phóng; việc chuyển đổi reservation là thay đổi trạng thái hạn mức.

### 12.3. Giải ngân trực tiếp cho nhà cung cấp

Nếu ngân hàng thanh toán trực tiếp cho nhà cung cấp theo mục đích vay:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Cho vay khách hàng/dư nợ gốc | 350.000.000 |  |
| Tiền gửi thanh toán của nhà cung cấp/tài khoản thanh toán phù hợp |  | 350.000.000 |

Dư nợ thuộc khách hàng vay dù tiền được chuyển thẳng cho nhà cung cấp theo chỉ thị và điều kiện tín dụng.

### 12.4. Thu nợ gốc

Khách hàng trả 50.000.000 đồng gốc từ tài khoản tiền gửi:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán của khách hàng | 50.000.000 |  |
| Dư nợ gốc cho vay |  | 50.000.000 |

Đối với hạn mức quay vòng, phần khả dụng có thể tăng sau khi khoản trả gốc được ghi nhận theo điều khoản. Đối với hạn mức không quay vòng, dư nợ giảm nhưng quyền rút vốn không tự động khôi phục.

### 12.5. Phí và lãi

Phí cam kết, phí rút vốn, phí quản lý và lãi vay phải được tách khỏi số tiền gốc được giải ngân. Nếu phí được thu trước hoặc khấu trừ vào tiền giải ngân, chứng từ cần thể hiện số tiền gốc, số phí, thuế và số tiền ròng khách hàng/người thụ hưởng nhận được. Không giảm dư nợ gốc theo số tiền ròng nếu hợp đồng quy định khoản vay được giải ngân theo số tiền gốc trước phí.

## 13. Phân biệt retry cùng yêu cầu rút vốn với nhiều yêu cầu độc lập

Đây là kiểm soát cốt lõi khi khách hàng gửi nhiều lệnh rút vốn trên cùng facility. Mã khoản vay nhận diện quan hệ tín dụng; mã yêu cầu rút vốn nhận diện từng chỉ thị cụ thể.

### 13.1. Retry cùng yêu cầu

Nếu khách hàng gửi R-001 350 triệu đồng và không nhận được phản hồi, sau đó gửi lại cùng mã yêu cầu/khóa nhận diện với cùng nội dung, ngân hàng phải tra cứu R-001 và trả lại trạng thái hiện có. Không tạo reservation thứ hai, không tạo lệnh giải ngân mới, không ghi tăng dư nợ lần hai và không thu phí rút vốn hai lần.

Nếu cùng mã yêu cầu nhưng thay đổi số tiền, đồng tiền, người thụ hưởng hoặc mục đích, đây là xung đột nội dung. Ngân hàng phải yêu cầu tạo yêu cầu mới hoặc xử lý điều chỉnh theo thẩm quyền; không âm thầm ghi đè lệnh đã được chấp thuận.

### 13.2. Hai yêu cầu độc lập

Nếu khách hàng chủ động gửi R-001 và R-002 với hai mã yêu cầu riêng, đây là hai chỉ thị độc lập dù:

- Cùng khoản vay/facility.
- Cùng tài khoản nguồn hoặc tài khoản nhận.
- Cùng số tiền.
- Cùng mục đích hoặc cùng nhà cung cấp.

Mỗi yêu cầu phải được kiểm tra điều kiện và hạn mức. Khi giữ chỗ hoặc giải ngân yêu cầu thứ nhất, phần khả dụng phải được cập nhật trước khi quyết định yêu cầu thứ hai.

| Tiêu chí | Retry cùng yêu cầu | Hai yêu cầu độc lập |
|---|---|---|
| Mã yêu cầu/khóa nhận diện | Cùng mã. | Khác mã. |
| Nội dung chỉ thị | Giống nhau. | Mỗi yêu cầu có nội dung và sự chấp thuận riêng. |
| Reservation | Một lần giữ chỗ. | Mỗi yêu cầu có reservation riêng nếu được duyệt. |
| Mã giải ngân | Một mã/đợt gốc. | Mỗi yêu cầu/đợt có mã riêng. |
| Dư nợ | Tăng một lần theo số thực giải ngân. | Tăng theo tổng số tiền của các yêu cầu thực hiện thành công. |
| Hạn mức | Tính một lần cho yêu cầu gốc. | Cộng dồn từng yêu cầu. |
| Phí | Không thu trùng do retry. | Có thể thu riêng từng lần theo biểu phí. |

Ví dụ: facility còn 600 triệu đồng. Khách hàng gửi R-001 250 triệu và R-002 250 triệu bằng hai chỉ thị riêng; nếu cả hai hợp lệ thì tổng reservation là 500 triệu, còn 100 triệu. Nếu R-001 bị gửi lại bốn lần cùng khóa nhận diện, reservation vẫn chỉ là 250 triệu; không được xem là năm yêu cầu.

### 13.3. Hai lệnh thanh toán hợp lệ cùng ghi Nợ một tài khoản

Sau khi tiền vay được giải ngân vào tài khoản thanh toán của khách hàng, khách hàng có thể lập hai lệnh chuyển tiền riêng để thanh toán cho hai nhà cung cấp. Nếu hai lệnh có mã tham chiếu riêng, được khách hàng xác nhận riêng và đáp ứng điều kiện, cả hai đều là giao dịch hợp lệ dù cùng ghi Nợ một tài khoản.

Ví dụ tài khoản thanh toán có số dư khả dụng 500.000.000 đồng sau giải ngân. Khách hàng lập lệnh P-001 chuyển 200.000.000 đồng cho nhà cung cấp X và lệnh P-002 chuyển 250.000.000 đồng cho nhà cung cấp Y. Hai lệnh có tham chiếu riêng; nếu cả hai được chấp nhận và thực hiện thành công, tài khoản bị ghi Nợ tổng cộng 450.000.000 đồng, số dư khả dụng còn 50.000.000 đồng.

Nếu P-001 bị gửi lại do timeout với cùng mã lệnh/tham chiếu, ngân hàng phải tra cứu P-001 và trả kết quả gốc; không ghi Nợ thêm 200.000.000 đồng. Không gộp P-001 và P-002 thành một lệnh chỉ vì cùng tài khoản nguồn, cũng không coi P-001 retry là lệnh thứ ba. Cần kiểm tra riêng số dư khả dụng tài khoản và hạn mức tín dụng: hạn mức quyết định quyền rút vốn, còn số dư khả dụng quyết định khả năng thực hiện các lệnh thanh toán từ tài khoản.

## 14. Hủy, giảm số tiền và thay đổi yêu cầu

Khách hàng có thể muốn giảm số tiền, đổi người thụ hưởng hoặc hủy yêu cầu sau khi đã gửi. Tác động phụ thuộc trạng thái:

- **Trước khi giữ chỗ:** cập nhật hoặc hủy theo quy trình tiếp nhận.
- **Đã giữ chỗ, chưa gửi lệnh thanh toán:** chỉ giảm/giải phóng reservation sau khi xác nhận yêu cầu điều chỉnh hợp lệ và đúng thẩm quyền.
- **Đã gửi lệnh thanh toán:** không tự giải phóng reservation chỉ vì khách hàng yêu cầu hủy; phải tra cứu trạng thái và khả năng dừng lệnh.
- **Đã giải ngân thành công:** không thể coi là hủy yêu cầu; xử lý hoàn trả/thu nợ hoặc giao dịch điều chỉnh theo hợp đồng và căn cứ.
- **Giải ngân một phần:** tách phần đã thành công với phần còn lại; chỉ giải phóng phần chưa thực hiện khi có kết quả cuối và chỉ thị hợp lệ.

Nếu khách hàng thay đổi số tiền từ 300 triệu xuống 200 triệu trước khi lệnh được gửi, reservation có thể giảm 100 triệu sau phê duyệt điều chỉnh. Nếu lệnh 300 triệu đã được gửi đi và chưa rõ kết quả, ngân hàng phải giữ trạng thái chờ và không cấp lại 100 triệu cho yêu cầu khác cho đến khi biết chắc phần nào đã được thực hiện.

## 15. Xử lý yêu cầu rút vốn chưa rõ kết quả

Tình huống chưa rõ thường xuất hiện khi kênh timeout sau khi ngân hàng nhận lệnh, hệ thống giải ngân đã gửi lệnh thanh toán nhưng chưa nhận xác nhận, hoặc tiền đã ghi Nợ tài khoản nguồn mà chưa có xác nhận người thụ hưởng.

Ngân hàng cần tách các trạng thái:

- Chưa tiếp nhận yêu cầu.
- Đã tiếp nhận nhưng chưa phê duyệt.
- Đã phê duyệt và giữ chỗ.
- Đã gửi lệnh thanh toán nhưng chưa có phản hồi cuối.
- Đã ghi nhận dư nợ nhưng kênh chưa nhận được kết quả.
- Người thụ hưởng đã nhận tiền.
- Lệnh bị từ chối/thất bại và tiền đã quay về.

Nguyên tắc xử lý:

1. Tra cứu theo mã yêu cầu rút vốn và mã giải ngân gốc.
2. Kiểm tra reservation, hạn mức đã sử dụng và dư nợ hiện tại.
3. Đối chiếu sổ phụ, sổ cái, tài khoản thanh toán và xác nhận từ ngân hàng/đối tác liên quan.
4. Giữ phần hạn mức chưa rõ kết quả; không cho yêu cầu mới sử dụng phần đó.
5. Không tạo mã yêu cầu mới để thử lại cùng một chỉ thị.
6. Nếu giao dịch thành công, chuyển reservation thành số đã sử dụng và trả trạng thái gốc.
7. Nếu thất bại được xác nhận và tiền chưa rời ngân hàng hoặc đã quay về đầy đủ, giải phóng reservation/điều chỉnh dư nợ theo bút toán có tham chiếu.
8. Nếu chỉ thành công một phần, giữ lại phần đang chờ và cập nhật phần thành công riêng.

Không coi timeout là thất bại. Không giải phóng hạn mức khi chưa biết tiền đã được chuyển hay chưa, vì khách hàng có thể sử dụng cùng phần hạn mức cho một lệnh khác và làm vượt cam kết.

## 16. Đối soát hạn mức và các yêu cầu rút vốn

Đối soát cần thực hiện ở cả cấp facility và cấp từng yêu cầu. Tổng mức sử dụng phải khớp với số dư dư nợ, reservation, khoản sử dụng khác và cam kết theo hợp đồng.

| Nhóm dữ liệu | Nội dung cần đối chiếu |
|---|---|
| Quyết định/hợp đồng | Hạn mức tổng, hạn mức phụ, đồng tiền, thời hạn rút vốn, loại quay vòng/không quay vòng. |
| Khách hàng/facility | Tổng số đã sử dụng trên khách hàng, nhóm liên quan và facility. |
| Yêu cầu rút vốn | Mã yêu cầu, số tiền, ngày, mục đích, người thụ hưởng và trạng thái. |
| Reservation | Mã giữ chỗ, số tiền, thời điểm tạo, số còn lại và lý do giải phóng. |
| Phê duyệt | Cấp duyệt, điều kiện, miễn trừ và hạn mức áp dụng. |
| Giải ngân | Mã đợt/lệnh, số tiền thực hiện, số tiền thành công/thất bại và ngày giá trị. |
| Sổ phụ khách hàng | Ghi Nợ/Ghi Có, số dư trước/sau và nội dung giao dịch. |
| Sổ cái | Dư nợ gốc, tiền gửi/tiền thanh toán, khoản phải trả, phí và bút toán đảo. |
| Thu nợ | Gốc đã thu, ngày giá trị, phần hạn mức khôi phục nếu là revolving. |
| Hạn mức dùng chung | Bảo lãnh, LC, thấu chi hoặc sản phẩm khác nếu cùng sử dụng một hạn mức. |

Các sai lệch thường gặp:

- Nhiều yêu cầu cùng kiểm tra một số dư hạn mức cũ: tổng reservation vượt phần còn lại.
- Một yêu cầu retry tạo nhiều reservation: cùng mã yêu cầu bị giữ chỗ nhiều lần.
- Hai yêu cầu độc lập bị gộp vì cùng số tiền/tài khoản: bỏ sót mức sử dụng hợp lệ.
- Reservation không được chuyển thành dư nợ sau giải ngân: hạn mức bị trừ hai lần hoặc số khả dụng sai.
- Lệnh thất bại nhưng reservation vẫn tồn tại: hạn mức bị khóa lâu hơn cần thiết.
- Lệnh chưa rõ kết quả nhưng reservation đã giải phóng: có nguy cơ cấp vượt hạn mức.
- Dư nợ tăng theo toàn bộ hạn mức dù chỉ giải ngân một phần: ghi nhận dư nợ sai.
- Khoản trả nợ làm tăng hạn mức không quay vòng: cấp lại quyền rút vốn ngoài hợp đồng.
- Hạn mức phụ đã hết nhưng tổng facility còn dư: sử dụng sai mục đích/hạn mức phụ.
- Hạn mức quy đổi ngoại tệ dùng sai tỷ giá/thời điểm: tổng mức sử dụng bị tính thiếu hoặc thừa.

Mọi chênh lệch cần có mã facility, mã yêu cầu, số tiền, đồng tiền, trạng thái reservation/dư nợ, thời điểm, nguyên nhân, người phụ trách và hạn xử lý. Không đóng đối soát chỉ vì tổng dư nợ trên báo cáo bằng tổng giải ngân; phải kiểm tra cả reservation và các khoản đang chuyển.

## 17. Yêu cầu khi tải giao dịch cao

Khi nhiều yêu cầu rút vốn được gửi đồng thời, ngân hàng phải bảo đảm tổng số sử dụng và giữ chỗ không vượt hạn mức tại cùng một thời điểm. Tính đúng hạn mức quan trọng hơn việc chấp thuận nhanh một yêu cầu riêng lẻ.

**Độ trễ:** đo riêng thời gian tiếp nhận yêu cầu, kiểm tra điều kiện, kiểm tra hạn mức, giữ chỗ, phê duyệt, gửi lệnh và cập nhật trạng thái. Có thể đặt mục tiêu tham khảo p95 trong 2 giây và p99 trong 5 giây cho kiểm tra/giữ chỗ nội bộ ở tải thiết kế; xác minh chứng từ, phê duyệt thủ công và thanh toán bên ngoài có SLA riêng. Mục tiêu chính thức phải được ngân hàng thống nhất theo sản phẩm và kênh.

**Tính đúng hạn mức:** mọi yêu cầu độc lập phải được tính trên số khả dụng mới nhất sau các reservation đã được chấp nhận. Không cho hai yêu cầu cùng giữ một phần hạn mức. Tổng dư nợ + reservation + các khoản sử dụng chung không được vượt hạn mức áp dụng.

**Tính đúng dư nợ và số dư tài khoản:** phê duyệt/giữ chỗ không làm tăng dư nợ; chỉ số tiền giải ngân thực tế mới làm tăng dư nợ. Giao dịch giải ngân thành công ghi nhận một lần; retry cùng chỉ thị không ghi Nợ/Ghi Có lần hai. Nếu tiền đã ghi Nợ nhưng chưa có kết quả, theo dõi khoản đang chuyển và không cấp lại hạn mức tương ứng.

**Tính đúng khi giải ngân một phần:** phần đã giải ngân chuyển thành dư nợ; phần chưa thực hiện tiếp tục giữ hoặc giải phóng sau khi có kết quả cuối. Không giữ toàn bộ và cộng thêm phần đã giải ngân, cũng không giải phóng toàn bộ khi mới thành công một phần.

**Retry và hai yêu cầu hợp lệ:** cùng mã yêu cầu/khóa nhận diện phải trả cùng trạng thái và chỉ có một reservation/một lần giải ngân. Hai mã yêu cầu độc lập phải được tính cộng dồn, kể cả khi cùng tài khoản nhận, cùng số tiền hoặc cùng nhà cung cấp.

**Đối soát sau cao điểm:** tổng hợp facility gần/vượt hạn mức, nhiều reservation đồng thời, reservation quá hạn, yêu cầu chưa rõ kết quả, giải ngân một phần, khoản trả nợ đang chờ và chênh lệch giữa dư nợ với số tiền đã chuyển. Mỗi ngoại lệ có người phụ trách và thời hạn xử lý.

## 18. Ví dụ tổng hợp: hai yêu cầu rút vốn cùng lúc

Doanh nghiệp A có facility vốn lưu động 1.000.000.000 đồng, loại không quay vòng. A đã giải ngân 400.000.000 đồng, không có khoản sử dụng chung hoặc reservation trước đó. Hạn mức còn khả dụng là 600.000.000 đồng.

### 18.1. Hai yêu cầu độc lập vượt hạn mức còn lại

A gửi hai yêu cầu:

- R-001: 350.000.000 đồng để thanh toán nhà cung cấp X.
- R-002: 300.000.000 đồng để thanh toán nhà cung cấp Y.

R-001 được phê duyệt và giữ chỗ trước. Hạn mức khả dụng còn 250.000.000 đồng. R-002 vượt 50.000.000 đồng so với phần còn lại. Ngân hàng không được chấp thuận toàn bộ R-002 nếu chưa có phê duyệt tăng hạn mức hoặc điều chỉnh hợp lệ. Có thể từ chối, chờ hạn mức hoặc đề nghị khách hàng xác nhận giải ngân một phần 250 triệu đồng nếu sản phẩm cho phép.

Nếu khách hàng đồng ý điều chỉnh R-002 còn 250.000.000 đồng và được phê duyệt, tổng reservation là 600.000.000 đồng. Khi cả hai yêu cầu giải ngân thành công:

| Thành phần | Số tiền |
|---|---:|
| Hạn mức được duyệt | 1.000.000.000 |
| Dư nợ ban đầu | 400.000.000 |
| Giải ngân R-001 | 350.000.000 |
| Giải ngân R-002 | 250.000.000 |
| Dư nợ sau hai lần giải ngân | 1.000.000.000 |
| Hạn mức còn khả dụng | 0 |

### 18.2. Retry R-001

Sau khi gửi R-001, kênh doanh nghiệp timeout. Người dùng bấm gửi lại cùng mã R-001. Ngân hàng tra cứu yêu cầu gốc và trả trạng thái đã giữ chỗ/đã giải ngân. Reservation của R-001 vẫn chỉ là 350 triệu đồng; không tạo thêm 350 triệu đồng giữ chỗ và không tăng dư nợ lần hai.

### 18.3. R-001 chỉ giải ngân một phần

Giả sử R-001 được giữ 350 triệu đồng nhưng nhà cung cấp X chỉ nhận thành công 300 triệu đồng; 50 triệu còn lại chưa rõ kết quả. Ngân hàng ghi nhận 300 triệu đồng đã giải ngân, tiếp tục giữ 50 triệu đồng cho đến khi xác định kết quả. Phần khả dụng không được tăng thêm 50 triệu chỉ vì kênh chưa nhận phản hồi. Nếu 50 triệu được xác nhận thất bại và tiền quay về, ngân hàng giải phóng phần reservation tương ứng; nếu thành công, ghi nhận phần dư nợ còn lại.

## 19. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| CL-010-01 | Facility được duyệt 1 tỷ đồng, chưa giải ngân/giữ chỗ. | Hạn mức khả dụng ban đầu là 1 tỷ đồng; dư nợ bằng 0. |
| CL-010-02 | Facility đã giải ngân 400 triệu đồng. | Dư nợ tăng 400 triệu; hạn mức khả dụng giảm còn 600 triệu nếu không có khoản sử dụng khác. |
| CL-010-03 | Một yêu cầu rút vốn được phê duyệt và giữ chỗ 350 triệu đồng. | Reservation tăng 350 triệu; dư nợ và số dư tiền gửi chưa đổi; khả dụng còn 250 triệu. |
| CL-010-04 | Hai yêu cầu độc lập 350 triệu và 300 triệu cùng sử dụng phần còn 600 triệu. | Không chấp thuận cả hai toàn bộ; sau khi giữ 350 triệu, yêu cầu sau chỉ còn tối đa 250 triệu theo chính sách. |
| CL-010-05 | Hai yêu cầu độc lập 250 triệu và 300 triệu cùng facility còn 600 triệu. | Cả hai có thể được giữ chỗ nếu đủ điều kiện; tổng reservation 550 triệu; còn 50 triệu. |
| CL-010-06 | Cùng mã yêu cầu rút vốn được gửi lại nhiều lần do timeout. | Trả cùng mã/trạng thái; chỉ một reservation và một lần giải ngân. |
| CL-010-07 | Hai yêu cầu khác mã có cùng số tiền và cùng tài khoản nhận. | Xử lý độc lập nếu có hai chỉ thị hợp lệ; cộng dồn mức sử dụng và kiểm tra hạn mức. |
| CL-010-08 | Cùng mã yêu cầu nhưng thay đổi số tiền hoặc người thụ hưởng. | Phát hiện xung đột nội dung; không ghi đè lệnh đã chấp thuận; yêu cầu điều chỉnh/tạo mới đúng thẩm quyền. |
| CL-010-09 | Yêu cầu bị từ chối trước khi giải ngân. | Không phát sinh dư nợ; reservation đã tạo tạm được giải phóng đúng một lần. |
| CL-010-10 | Khách hàng hủy yêu cầu đã giữ chỗ nhưng chưa gửi thanh toán. | Hủy theo thẩm quyền và giải phóng reservation; dư nợ không đổi. |
| CL-010-11 | Lệnh đã gửi thanh toán nhưng timeout/chưa rõ kết quả. | Giữ phần hạn mức liên quan; tra cứu lệnh gốc; không gửi lệnh mới hoặc giải phóng reservation sớm. |
| CL-010-12 | Yêu cầu 300 triệu được giải ngân thành công 200 triệu. | Dư nợ tăng 200 triệu; 100 triệu còn lại tiếp tục giữ hoặc được giải phóng sau kết quả cuối và chỉ thị hợp lệ. |
| CL-010-13 | Reservation 350 triệu được giải ngân toàn bộ. | Reservation giảm về 0; dư nợ tăng 350 triệu; tổng mức sử dụng không bị trừ hai lần. |
| CL-010-14 | Lệnh giải ngân thất bại được xác nhận và tiền quay về đầy đủ. | Điều chỉnh/đảo có tham chiếu; giải phóng reservation và khôi phục hạn mức theo chính sách. |
| CL-010-15 | Facility không quay vòng, khách hàng trả 100 triệu gốc. | Dư nợ giảm 100 triệu; không tự khôi phục quyền rút vốn nếu hợp đồng không cho phép. |
| CL-010-16 | Facility quay vòng, khách hàng trả 100 triệu gốc đã ghi nhận. | Dư nợ giảm và hạn mức khả dụng khôi phục theo điều khoản/ngày giá trị; không khôi phục khi khoản trả còn chờ. |
| CL-010-17 | Nhiều yêu cầu cùng đến khi hạn mức còn 600 triệu. | Tổng reservation và số đã sử dụng không vượt 600 triệu phần còn lại; thứ tự xử lý được lưu. |
| CL-010-18 | Hạn mức tổng còn đủ nhưng sublimit mục đích đã hết. | Không chấp thuận vượt sublimit; không tự chuyển sang sublimit khác. |
| CL-010-19 | Facility dùng chung cho vay, bảo lãnh và thư tín dụng. | Tính tổng mức sử dụng đúng phạm vi dùng chung; không cộng trùng một khoản. |
| CL-010-20 | Yêu cầu rút ngoại tệ được quy đổi vào hạn mức VND. | Dùng đúng tỷ giá và thời điểm quy đổi theo chính sách; kiểm tra cả hạn mức đồng tiền và hạn mức tổng. |
| CL-010-21 | Lệnh giải ngân đã hạch toán nhưng kênh timeout. | Tra cứu và trả trạng thái giao dịch gốc; không ghi tăng dư nợ hoặc chuyển tiền lần hai. |
| CL-010-22 | Nhiều lệnh rút vốn đồng thời ở tải thiết kế. | Đạt SLA p95/p99 đã thống nhất; không dùng cùng phần hạn mức cho hai reservation độc lập. |
| CL-010-23 | Đối soát cuối ngày có reservation quá hạn/chưa rõ kết quả. | Có mã yêu cầu, số tiền, trạng thái, người phụ trách và hạn xử lý; chỉ giải phóng khi đủ căn cứ. |
| CL-010-24 | So sánh dư nợ, reservation, tiền đã giải ngân và hạn mức. | Công thức khả dụng khớp; không ghi nhận toàn bộ hạn mức thành dư nợ khi mới giải ngân một phần. |
| CL-010-25 | Hai lệnh thanh toán riêng P-001 và P-002 cùng ghi Nợ một tài khoản; P-001 được gửi lại do timeout. | Hai lệnh độc lập được ghi Nợ theo số tiền riêng nếu đều hợp lệ; retry P-001 không tạo khoản ghi Nợ lần hai; số dư khả dụng cập nhật đúng. |

Khi nghiệm thu, phải thử cả yêu cầu độc lập đến đồng thời, retry cùng mã, giải ngân một phần, hủy, thất bại, trả nợ, hạn mức quay vòng/không quay vòng và facility dùng chung. Cần đối chiếu reservation, dư nợ, số tiền thực chuyển và hạn mức còn lại ở từng thời điểm; chỉ kiểm tra kết quả cuối ngày là chưa đủ để phát hiện việc hai yêu cầu cùng sử dụng một phần hạn mức.

## 20. Thuật ngữ nghiệp vụ

- **Facility:** khoản/hạn mức tín dụng được cấp theo quyết định và hợp đồng.
- **Hạn mức được duyệt:** mức tối đa được cấp có thẩm quyền chấp thuận.
- **Hạn mức khả dụng:** phần hạn mức còn được phép sử dụng sau khi trừ các khoản đã sử dụng và giữ chỗ theo hợp đồng.
- **Cam kết tín dụng:** nghĩa vụ cung cấp vốn của ngân hàng khi khách hàng đáp ứng điều kiện.
- **Rút vốn/drawdown:** khách hàng yêu cầu sử dụng một phần hạn mức đã được cấp.
- **Reservation/giữ chỗ:** phần hạn mức dành cho một yêu cầu đang được xử lý, chưa nhất thiết là dư nợ.
- **Dư nợ gốc:** số tiền đã giải ngân còn phải trả.
- **Hạn mức phụ/sublimit:** giới hạn dành riêng cho mục đích hoặc sản phẩm trong hạn mức tổng.
- **Hạn mức quay vòng (revolving):** hạn mức có thể được sử dụng lại theo điều kiện sau khi khách hàng trả nợ.
- **Hạn mức không quay vòng (non-revolving):** phần đã rút không tự khôi phục quyền rút sau khi trả nợ.
- **Giải ngân một phần:** chỉ một phần số tiền yêu cầu được chuyển thành công.
- **Retry:** gửi lại cùng một chỉ thị rút vốn; không tạo thêm reservation hoặc giải ngân tài chính.
- **Giao dịch chưa rõ kết quả:** lệnh đã tiếp nhận/gửi đi nhưng chưa có đủ bằng chứng kết luận thành công hay thất bại.

Hạn mức, cam kết, reservation, cách tính sử dụng chung, thời điểm khôi phục sau trả nợ, thứ tự ưu tiên, tỷ giá quy đổi và thẩm quyền điều chỉnh phải theo quyết định tín dụng, hợp đồng và chính sách ngân hàng đang có hiệu lực. Nguyên tắc xuyên suốt là mỗi yêu cầu độc lập phải sử dụng phần hạn mức còn lại sau các yêu cầu đã được giữ chỗ; retry cùng một yêu cầu chỉ được tính một lần; reservation phải chuyển thành dư nợ khi giải ngân thành công hoặc được giải phóng khi có kết quả cuối; dư nợ chỉ phản ánh số tiền thực tế đã giải ngân.
