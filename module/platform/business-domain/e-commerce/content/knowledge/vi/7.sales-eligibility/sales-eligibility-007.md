# Xác định điều kiện bán hàng cận hạn, hàng giới hạn và hàng theo lô

> **Trọng tâm:** Xác định quyền mua, lượng giữ chỗ và quyền lợi theo từng dòng khi hàng cận hạn, hàng giới hạn và hàng theo lô cùng xuất hiện trong giỏ. **Nguyên tắc cốt lõi:** Chỉ chấp nhận lượng có thể giao đúng cam kết; giá, hạn mức và khoản hoàn phải bám giao dịch đã xác nhận, không suy từ tổng tồn hoặc nhãn giảm giá.

## Mục tiêu học tập

- Phân biệt điều kiện được bán, số lượng còn có thể giữ chỗ, quyền hưởng mức giá và quyền lợi sau mua.
- Diễn đạt điều kiện cận hạn theo lô hàng, mốc thời gian và thời gian giao dự kiến.
- Thiết kế hạn mức mua và quy cách bán theo lô mà không bị cộng sai khi khách gửi lại yêu cầu.
- Theo dõi phân bổ từ dòng giỏ hàng đến dòng đơn hàng và lô thực tế giao.
- Xây dựng tiêu chí nghiệm thu cho tranh chấp sản phẩm cuối, thay lô, hủy và trả một phần đơn.

## 1. Bối cảnh và phạm vi bài học

Một sản phẩm đang hiện nút **Mua ngay** chưa chắc được phép bán cho mọi khách, với mọi số lượng và mọi thời điểm giao hàng. Hàng cận hạn có thể còn hạn tại kho nhưng không đủ thời gian sử dụng còn lại khi đến tay khách. Hàng giới hạn có thể vẫn còn tồn nhưng khách đã dùng hết hạn mức. Hàng theo lô có thể đủ tổng số lượng nhưng không có lô nào đáp ứng đúng điều kiện khách đã chọn.

Các chính sách, con số và thời hạn trong bài là **giả định của tình huống học tập**, không phải quy định pháp luật hay chính sách mặc định áp dụng cho mọi ngành hàng. Với hàng bị điều chỉnh bởi quy định chuyên ngành, điều kiện cho phép bán phải được xác nhận riêng trước khi đưa vào bảng quy tắc.

## 2. Ba khái niệm có thể cùng áp dụng cho một sản phẩm

| Khái niệm | Câu hỏi nghiệp vụ chính | Ví dụ |
|---|---|---|
| Hàng cận hạn | Đến lúc khách dự kiến nhận, hàng còn đáp ứng thời gian còn lại đã cam kết không? | Lô A1 được bán qua chương trình xả cận hạn nhưng không đủ điều kiện bán thường |
| Hàng giới hạn | Người mua, đơn hàng hoặc toàn chiến dịch còn quyền mua bao nhiêu? | Mỗi tài khoản đã xác thực được mua tối đa 4 đơn vị trong một chiến dịch |
| Hàng theo lô | Được chọn, phối trộn, giữ và giao những lô nào, theo quy cách nào? | Một dòng được chia từ hai lô hoặc bắt buộc lấy toàn bộ từ một lô |

Ba nhãn không loại trừ nhau. Một SKU có thể vừa thuộc chương trình cận hạn, vừa giới hạn 2 hộp mỗi khách, vừa yêu cầu toàn bộ hộp trong một đơn phải cùng lô.

Cần làm rõ cách dùng từ **lô**:

1. **Lô truy xuất:** nhóm hàng có mã lô, hạn dùng và thuộc tính chung cần theo dõi. Bán một đơn vị vẫn phải biết nó thuộc lô nào.
2. **Quy cách bán nguyên kiện/nguyên lô:** khách phải mua theo một nhóm không được tách. Đây là ràng buộc số lượng, không tự động phát sinh chỉ vì sản phẩm có mã lô.
3. **Đợt mở bán:** cửa sổ nhận đơn của một chiến dịch. Một đợt mở bán có thể lấy hàng từ nhiều lô truy xuất.

Nếu đặc tả chỉ viết “bán theo lô” mà không chọn nghĩa, đội kho có thể hiểu phải lấy nguyên kiện trong khi giao diện lại cho khách nhập số lượng tùy ý.

### 2.1. Bốn kết luận cần tách riêng

Đối với từng dòng giỏ hàng, hệ thống cần trả lời ít nhất bốn câu hỏi:

- **Có đủ điều kiện mua không?** Ví dụ đúng khu vực giao, đúng nhóm khách và lô còn đáp ứng cam kết.
- **Giữ được bao nhiêu?** Ví dụ đủ quyền mua 4 nhưng chỉ còn giữ được 2.
- **Phải trả bao nhiêu?** Giá cận hạn chỉ áp dụng cho lô và lựa chọn đã được xác nhận, không tự áp dụng cho mọi hàng cùng SKU.
- **Nếu hủy hoặc trả, được hoàn bao nhiêu và có khôi phục quyền mua không?** Hoàn tiền và khôi phục hạn mức là hai quyết định khác nhau.

Thông báo “không mua được” là chưa đủ để vận hành. Cần phân biệt hết hàng, hết hạn mức, sai quy cách, không đủ thời gian còn lại hoặc điều kiện chào bán đã thay đổi.

## 3. Chọn đúng cấp dữ liệu để gắn điều kiện

| Cấp | Dữ liệu hoặc điều kiện điển hình | Sai lầm nếu chỉ lưu ở SKU |
|---|---|---|
| Sản phẩm/SKU | Đơn vị bán, ngành hàng, có quản lý lô hay không | Nhầm mọi lô có cùng hạn dùng |
| Lô tại một vị trí kho | Mã lô, mốc hết hiệu lực bán, số lượng đủ chất lượng | Cho rằng hàng cùng mã lô ở mọi kho đều sẵn sàng giao |
| Kênh/chương trình bán | Ngưỡng cận hạn, giá, thời gian mở bán, quyền kết hợp ưu đãi | Áp giá xả hàng cho lô bán thường |
| Khách hàng trong chiến dịch | Định danh tính hạn mức, lượng đã mua và đang giữ quyền mua | Chỉ chặn từng đơn nhưng cho đặt nhiều đơn vượt hạn mức |
| Dòng giỏ hàng | Số lượng, phương án giao, lựa chọn cận hạn, báo giá | Một dòng trộn những quyền lợi khác nhau |
| Dòng đơn hàng | Giá thực trả, điều kiện đã chấp nhận, phân bổ lô, lượng hủy/trả | Không biết hoàn tiền cho phần hàng nào |
| Phân bổ giao hàng | Lô thực xuất, số lượng, thời điểm giao dự kiến cập nhật | Đơn đúng lúc đặt nhưng giao lô khác không đáp ứng cam kết |

Một dòng giao diện có thể tương ứng nhiều phân bổ nội bộ. Ví dụ khách mua 3 hộp cùng giá và cùng cam kết, kho lấy 1 hộp lô X, 2 hộp lô Y. Dòng đơn giữ số lượng 3, còn bảng phân bổ ghi hai dòng con. Nếu hai lô có **giá hoặc quyền lợi khác nhau**, phải tách phần tính tiền và quyền lợi đủ rõ để khách xác nhận, dù giao diện chọn cách nhóm chúng lại.

## 4. Điều kiện bán hàng cận hạn

### 4.1. Không dùng một nhãn “cận hạn” thay cho quy tắc

Một chính sách có thể cần hai ngưỡng khác nhau:

- **Ngưỡng nhận diện cận hạn:** thời gian còn lại tại thời điểm xét bán không vượt quá một mức xác định.
- **Thời gian còn lại tối thiểu lúc nhận hàng:** khoảng thời gian khách được bảo đảm còn lại khi dự kiến nhận.

Ví dụ chương trình giả định nhận lô còn không quá 96 giờ tại lúc xác nhận đơn và yêu cầu còn ít nhất 24 giờ tại thời điểm nhận dự kiến muộn nhất. Hai phép kiểm tra này dùng hai mốc thời gian khác nhau.

Ký hiệu:

- `T_confirm`: thời điểm xét xác nhận đơn.
- `T_receive_latest`: thời điểm nhận muộn nhất theo phương án giao đang xét.
- `T_expiry`: mốc lô không còn đáp ứng điều kiện thời gian; đây là mốc độc quyền kết thúc khoảng hợp lệ.
- `W_near`: cửa sổ nhận diện cận hạn.
- `R_min`: thời gian còn lại tối thiểu đã cam kết.

Với chương trình trên:

```text
Chưa vượt mốc thời gian của lô:
    T_confirm < T_expiry

Đúng cửa sổ cận hạn:
    0 < T_expiry - T_confirm <= W_near

Đủ thời gian còn lại dự kiến khi nhận:
    T_expiry - T_receive_latest >= R_min
```

Đây mới là các điều kiện thời gian. Lô còn phải ở trạng thái được phép bán, có số lượng khả dụng và đáp ứng các điều kiện khác. Một lô đã bị khóa chất lượng không được bán chỉ vì phép tính thời gian vẫn đạt.

### 4.2. Cố định ý nghĩa ngày, giờ và dấu bằng

Đặc tả phải trả lời:

- Hạn dùng nhập theo ngày hay thời điểm? Nếu chỉ có ngày, ai xác nhận ý nghĩa của ngày đó?
- Quy đổi sang thời điểm kết thúc độc quyền thế nào, theo múi giờ nào?
- Thời gian còn lại được tính bằng giờ thực hay số ngày lịch?
- Đúng bằng ngưỡng 24 giờ được chấp nhận hay từ chối?
- Giao trong một khoảng thì lấy đầu khoảng hay cuối khoảng để đánh giá cam kết?

Ví dụ nếu nghiệp vụ đã xác nhận ngày cuối cùng hợp lệ là 13/04/2027 theo UTC+07:00, hệ thống có thể lưu mốc kết thúc là `2027-04-14T00:00:00+07:00`. Không được tự suy diễn cách quy đổi chỉ từ chuỗi “13/04/2027”. Trong bài, mọi `T_expiry` đều đã được xác nhận và ghi rõ như một thời điểm kết thúc độc quyền.

Với cam kết còn **ít nhất 24 giờ**, trường hợp còn đúng 24 giờ đạt điều kiện. Nếu dữ liệu chỉ có ngày mà bài toán cần so sánh đến giờ, thiếu dữ liệu là một trạng thái cần xử lý, không phải lý do để tùy tiện làm tròn có lợi cho giao dịch.

### 4.3. Đánh giá lại khi đầu vào thay đổi

Có thể hiển thị sản phẩm ở trang danh mục khi chưa biết địa chỉ khách, nhưng đó chỉ là thông tin tham khảo. Khi khách chọn địa chỉ và phương án giao, cần đánh giá lại vì thời điểm nhận thay đổi.

| Điểm kiểm tra | Cần xác nhận |
|---|---|
| Xem sản phẩm | Mô tả đúng chương trình, khoảng hạn dùng/cam kết có thể công bố, không hứa giữ hàng |
| Thêm giỏ | Lựa chọn của khách và điều kiện tạm tính; nêu rõ giỏ chưa giữ hàng nếu chính sách là vậy |
| Đặt/xác nhận đơn | Lô hoặc tập lô đủ điều kiện, thời gian giao, giá, quyền mua và số lượng giữ chỗ |
| Chuẩn bị xuất | Lô thực tế còn hợp lệ và đáp ứng cam kết của dòng đơn |
| Đổi kho/đổi phương án giao | Đánh giá lại thời gian còn lại, chi phí và quyền lợi chịu ảnh hưởng |
| Dự kiến giao bị trễ | Phát hiện nguy cơ vi phạm cam kết và chuyển sang quy trình xử lý ngoại lệ |

Nếu lịch giao mới làm thời gian còn lại giảm dưới mức đã cam kết, không được “hợp thức hóa” bằng cách chỉ sửa mốc giao trong đơn. Phương án có thể là đổi sang lô phù hợp, đổi phương án giao nếu khả thi và được phép, hoặc cho khách lựa chọn xử lý phần không đáp ứng. Lựa chọn phải giữ nguyên hoặc được khách chấp nhận đối với thay đổi quyền lợi liên quan.

### 4.4. Minh bạch với khách, không chỉ gắn nhãn nội bộ

Trước lúc khách xác nhận, cần công bố các điều kiện thực sự ảnh hưởng quyết định mua: đây là lựa chọn cận hạn, thông tin hạn dùng theo chính sách công bố, thời gian còn lại tối thiểu, giá áp dụng, vùng/phương án giao được hỗ trợ và điều kiện đổi trả của chương trình.

Ghi nhận phiên bản nội dung đã hiển thị cùng lựa chọn của khách. Một lần đồng ý chung không thay thế việc đánh giá lại khi hệ thống đổi sang lô có điều kiện khác. Cũng không suy ra rằng chọn hàng cận hạn đồng nghĩa khách đã từ bỏ mọi quyền khi giao sai hàng hoặc sai cam kết.

## 5. Điều kiện bán hàng giới hạn

### 5.1. Chỉ rõ đối tượng, phạm vi và đơn vị hạn mức

Một hạn mức hoàn chỉnh cần tối thiểu:

```text
Đối tượng tính: tài khoản đã xác thực
Phạm vi: chiến dịch LIMITED-APR, gộp các kênh tham gia
Đối tượng hàng: SKU-L
Đơn vị: từng hộp, không phải số dòng hay số kiện
Giới hạn: 4 hộp mỗi tài khoản trong chiến dịch
Thời điểm giữ quyền: khi tạo giữ chỗ có thời hạn
Thời điểm tính mua: khi đơn được xác nhận
Khôi phục: hủy trước xuất kho thì trả lại quyền; trả sau nhận không trả lại quyền
```

Các lựa chọn trên là chính sách ví dụ, không phải mặc định chung. Nếu doanh nghiệp muốn hạn mức theo hộ gia đình, thành viên, chương trình hoặc nhóm SKU, phải định nghĩa chính xác nguồn định danh và cách xử lý các trường hợp chưa xác thực. Không đồng nhất địa chỉ nhận giống nhau với cùng một người mua nếu chưa có chính sách được phê duyệt.

### 5.2. Lượng đang giữ quyền cũng phải được tính

Gọi:

- `L`: hạn mức của đối tượng trong phạm vi xét.
- `C`: lượng đã được tính mua, chưa bị hủy theo điều kiện khôi phục. Trong ví dụ, lượng đã nhận rồi trả vẫn nằm trong `C`.
- `H`: lượng đang được giữ quyền mua trong các yêu cầu còn hiệu lực nhưng chưa chuyển sang `C`.
- `q`: lượng yêu cầu mới.

Điều kiện cho một yêu cầu mới:

```text
C + H + q <= L
```

Khi xác nhận chính yêu cầu đã giữ `q`, chuyển `q` từ `H` sang `C`, không cộng thêm lần nữa. Nếu khách sửa giữ chỗ từ 2 lên 4, đánh giá phần thay đổi hoặc loại lượng giữ của chính yêu cầu khỏi tổng trước khi tính lại. Không tính cả lượng cũ lẫn lượng mới như hai giao dịch độc lập.

Hạn mức mua khác với tồn kho. Tài khoản có thể còn quyền mua 2 nhưng lô đủ điều kiện đã hết. Ngược lại, kho còn 100 nhưng tài khoản đã dùng hết 4 thì không được mua thêm qua yêu cầu mới.

### 5.3. Hủy, thanh toán thất bại và hoàn trả

| Sự kiện | Hàng giữ chỗ | Quyền mua | Tiền |
|---|---|---|---|
| Giữ chỗ hết hạn trước xác nhận | Giải phóng phần giữ còn hiệu lực | Giải phóng `H` tương ứng | Xử lý theo trạng thái thanh toán thực tế, không suy ra chưa thu tiền |
| Xác nhận đơn thành công | Tiếp tục giữ để xuất | Chuyển `H` sang `C` | Theo quy trình thanh toán đã chọn |
| Hủy trước xuất, được chấp nhận | Bỏ giữ; chỉ mở bán lại nếu lô vẫn phù hợp | Giảm `C` theo chính sách ví dụ | Hoàn/giải tỏa phần tương ứng nếu đã thu/giữ tiền |
| Trả sau nhận | Hàng trả cần được đánh giá riêng trước khi nhập bán | Không giảm `C` theo chính sách ví dụ | Hoàn theo giá thực trả và kết quả xử lý trả hàng |

Một thông báo thanh toán thất bại chưa chắc là trạng thái kết thúc nếu có thông báo thành công đến muộn. Quy tắc phải chỉ rõ khi nào chốt thất bại, khi nào hết giữ chỗ và cách xử lý tiền đến sau khi hàng hoặc hạn mức đã được giải phóng. Không tạo đơn có hàng bảo đảm chỉ vì nhận tiền muộn.

## 6. Điều kiện bán hàng theo lô và quy cách số lượng

### 6.1. Sàng lọc lô trước khi chọn lô

Trình tự hợp lý:

1. Lấy các lô thuộc SKU và kho có khả năng phục vụ phương án giao.
2. Loại lô không được phép bán, không đủ điều kiện thời gian hoặc không thuộc chương trình khách chọn.
3. Tính lượng khả dụng của từng lô sau giữ chỗ đang hiệu lực và các khoản loại trừ đã xác định.
4. Áp quy tắc cùng lô, phối lô, nguyên kiện và số lượng tối thiểu.
5. Chọn phương án phân bổ theo ưu tiên nghiệp vụ.

Trong mô hình đơn giản, nếu `Q_on_hand` chỉ tính hàng đạt điều kiện chất lượng và chưa xuất:

```text
Q_available(lot, location) = Q_on_hand(lot, location) - Q_reserved(lot, location)
```

Nếu hệ thống kho dùng số tồn gồm cả hàng cách ly hoặc các khoản đã cam kết khác, phải bổ sung các khoản trừ với ý nghĩa không chồng lặp. Không trừ “hàng giữ chỗ” hai lần dưới hai tên khác nhau.

**FEFO** là ưu tiên lô có mốc hết hiệu lực sớm hơn trong các lô **đã đạt điều kiện**. FEFO không cho phép lấy một lô không đủ thời gian còn lại để bán cho khách chỉ vì lô đó sắp hết hạn hơn.

### 6.2. Quy cách nguyên kiện khác với điều kiện cùng lô

| Quy tắc | Điều kiện số lượng | Ví dụ đạt | Ví dụ không đạt |
|---|---|---|---|
| Bán theo bội số 2 | `q > 0` và `q mod 2 = 0` | Mua 2 hoặc 4 đơn vị | Mua 3 đơn vị |
| Tối thiểu 3, tăng mỗi lần 2 | `q >= 3` và `(q - 3) mod 2 = 0` | Mua 3, 5, 7 | Mua 4 |
| Toàn bộ cùng một lô | Một lô đủ số lượng yêu cầu | Lô A còn 4, khách mua 4 | Lô A còn 2, B còn 2, khách mua 4 |
| Được phối nhiều lô | Tổng phân bổ hợp lệ bằng `q` | A cấp 2, B cấp 2 cho yêu cầu 4 | Có đủ tổng tồn nhưng một lô không đạt cam kết |
| Bán trọn phần lô được chào | `q` bằng lượng của gói chào bán xác định | Gói LOT-OFFER-1 gồm 8 đơn vị | Tự chọn 3 trong gói không cho tách |

Với gói nguyên lô, cần định danh và giữ toàn bộ gói để tránh hai người cùng mua hai phần của một gói được hứa là không tách. Không tự đồng nhất lượng lô còn trong kho với lượng gói chào bán nếu vẫn còn các cam kết khác.

Nếu hạn mức còn 3 nhưng hàng chỉ bán theo bội số 2, lượng tối đa có thể đề xuất là 2, không phải 3. Việc giảm yêu cầu từ 4 xuống 2 phải được khách xác nhận, không âm thầm thay số lượng đơn.

### 6.3. Khi nào cần chốt lô cụ thể?

Có hai mô hình có thể dùng:

- **Giữ lô cụ thể ngay lúc đặt:** phù hợp khi giá, hạn dùng công bố hoặc quyền lợi gắn với lô. Cần quản lý thời hạn giữ và thay lô.
- **Giữ từ tập lô đáp ứng cùng cam kết:** phù hợp khi khách mua theo cam kết chung và hệ thống có đủ khả năng bảo đảm chọn lô đáp ứng lúc xuất. Cần chứng minh lượng giữ không bị hứa trùng giữa các tập điều kiện khác nhau.

Không được ghi “chọn lô lúc xuất” rồi xem tất cả tồn SKU là một kho chung, trong khi một phần tồn không đáp ứng cam kết của đơn đã bán. Bài toán lượng giữ phải phản ánh khả năng giao hàng đủ điều kiện, không chỉ tổng số lượng.

## 7. Hồ sơ quyết định cho một dòng đơn hàng

Không cần đưa tất cả dữ liệu vào giao diện, nhưng cần xác định nơi chịu trách nhiệm lưu và đối chiếu.

| Nhóm | Trường cần làm rõ | Mục đích |
|---|---|---|
| Nhận diện | SKU, đơn vị tính, số lượng, dòng giỏ/dòng đơn | Tránh cộng theo dòng thay vì theo đơn vị |
| Chào bán | Mã chương trình, phiên bản quy tắc, cửa sổ hiệu lực | Biết điều kiện nào đã được áp dụng |
| Người mua | Khóa định danh hạn mức, phạm vi chiến dịch | Gộp đúng các yêu cầu liên quan |
| Cam kết giao | Địa chỉ/vùng giao, phương án, mốc nhận muộn nhất, múi giờ | Tính thời gian còn lại có căn cứ |
| Lô | Mã lô, vị trí kho, `T_expiry`, trạng thái được bán | Đánh giá và truy vết lô thực giao |
| Phân bổ | Mã giữ chỗ, dòng đơn, lô, lượng giữ, hạn giữ | Không giữ trùng hoặc giải phóng quá lượng |
| Hạn mức | `L`, lượng giữ quyền, lượng tính mua, sự kiện chuyển trạng thái | Giải thích quyền mua còn lại |
| Giá | Giá trước ưu đãi, ưu đãi của dòng, ưu đãi phân bổ, thực trả | Tính đúng số tiền khi trả một phần |
| Chấp nhận | Lựa chọn cận hạn, điều kiện hiển thị, thời điểm xác nhận | Đối chiếu khi có thay đổi quyền lợi |
| Kết quả | Được phép/từ chối/cần xác nhận lại, mã lý do | Giao diện và vận hành phản hồi đúng |
| Sự kiện | Khóa chống lặp, mã yêu cầu, thời điểm chuyển trạng thái | Không nhân đôi đơn, giữ hàng hay hoàn tiền |

Bản ghi điều kiện đã chấp nhận là chứng cứ về giao dịch, không phải giấy phép để bỏ qua khóa lô phát sinh sau đó. Cần giữ cả **điều kiện đã cam kết** và **trạng thái thực tế mới nhất** để xử lý ngoại lệ.

### 7.1. Bảng quyết định rút gọn

| Điều kiện quan sát | Kết luận nghiệp vụ | Hành vi với dòng giỏ |
|---|---|---|
| Lô bị khóa bán | Không được bán lô đó | Loại lô; chỉ đề nghị phương án thay thế phù hợp |
| Có lô bán thường nhưng không có lô cận hạn | Không đạt lựa chọn hiện tại | Không tự đổi sang giá thường |
| Hạn mức không đủ | Không đạt lượng yêu cầu | Báo lượng tối đa hợp lệ nếu xác định được |
| Tổng tồn đủ nhưng vi phạm cùng lô | Không có phương án phân bổ đúng | Không ghép lô trái điều kiện |
| Đủ thời gian còn lại, tồn và hạn mức | Có thể chấp nhận nếu giữ thành công | Xác nhận lượng, giá và quyền lợi |
| Báo giá cũ, điều kiện mới làm tăng tiền hoặc giảm quyền lợi | Cần khách xác nhận lại | Giữ lựa chọn cũ để đối chiếu, không tự đặt thay |
| Một thành phần giữ chỗ thất bại | Chưa có bảo đảm cho toàn dòng/đơn theo chính sách | Hoàn tác các giữ tạm liên quan hoặc xử lý trạng thái chờ có giới hạn rõ |

Mã lý do có thể là `LOT_NOT_SELLABLE`, `REMAINING_LIFE_TOO_SHORT`, `PURCHASE_LIMIT_EXCEEDED`, `PACK_SIZE_MISMATCH`, `NO_VALID_LOT_ALLOCATION`, `OFFER_CHANGED`. Đây là ví dụ về ngôn ngữ thống nhất, không bắt buộc cách đặt tên kỹ thuật.

## 8. Vòng đời từ giỏ hàng đến trả một phần

```mermaid
flowchart TD
    A["Khách chọn sản phẩm, số lượng, phương án giao"] --> B["Đánh giá điều kiện từng dòng"]
    B -->|Không đạt| C["Giải thích lý do và đề nghị lựa chọn phù hợp"]
    B -->|Đạt| D["Giữ hàng đủ điều kiện và giữ quyền mua"]
    D -->|Một phần giữ thất bại| E["Giải phóng phần giữ tạm theo chính sách"]
    D -->|Giữ thành công| F["Xác nhận đơn theo điều kiện đã chấp nhận"]
    F --> G["Kiểm tra lô thực xuất và cam kết giao"]
    G -->|Không còn đáp ứng| H["Xử lý ngoại lệ, không âm thầm đổi quyền lợi"]
    G -->|Đáp ứng| I["Xuất và giao đúng phân bổ"]
    F --> J["Hủy phần chưa xuất được chấp nhận"]
    I --> K["Tiếp nhận yêu cầu trả từng phần"]
    K --> L["Đối chiếu dòng, lô, lượng và giá thực trả"]
```

Sơ đồ chỉ thể hiện luồng nghiệp vụ, không quy định mọi hệ thống phải giữ hàng trước hay sau một bước thanh toán cụ thể. Điểm bắt buộc là không khẳng định đơn đã có hàng và quyền mua khi hai phần đó chưa được bảo đảm theo chính sách.

### 8.1. Nhiều người cùng mua phần hàng cuối

Hai người có thể cùng nhìn thấy còn 2 hộp. Nếu sản phẩm bán theo cặp 2 hộp, cả hai giỏ đều có vẻ hợp lệ ở thời điểm xem. Tuy nhiên, chỉ một yêu cầu được giữ cặp cuối thành công.

Tiêu chí nghiệp vụ phải là: tổng lượng giữ còn hiệu lực và lượng đã xuất không vượt lượng có thể bán; phần hàng cuối không được hứa chắc cho cả hai đơn. Kiểm tra ở giao diện rồi trừ tồn sau không bảo đảm điều này. Tại thời điểm cấp giữ chỗ, việc kiểm tra và cấp phải bảo vệ cùng một lượng khả dụng, hoặc có cơ chế tương đương đạt cùng kết quả.

Tồn kho và hạn mức cũng cần kết hợp nhất quán. Nếu giữ được quyền mua nhưng không giữ được hàng, không để quyền mua bị treo vô thời hạn. Nếu giữ được hàng nhưng hạn mức thất bại, không để hàng bị khóa cho một đơn không hợp lệ.

### 8.2. Khách gửi lại yêu cầu đặt hàng

Một yêu cầu đặt hàng cần khóa chống lặp trong phạm vi đã xác định. Cùng khóa, cùng nội dung và cùng người mua phải trả lại cùng kết quả giao dịch, không tạo thêm giữ chỗ, dùng thêm hạn mức hoặc thu thêm tiền.

- Cùng khóa nhưng khác số lượng hay phương án giao: báo xung đột hoặc yêu cầu tạo một thao tác sửa rõ ràng; không diễn giải thành một lần mua mới trong âm thầm.
- Khóa mới: xem là yêu cầu mới và áp các giới hạn đang có; không dùng khóa chống lặp để thay thế hạn mức.
- Mất phản hồi: cho phép truy lại kết quả bằng mã yêu cầu, thay vì ép khách đặt thêm một đơn mới.
- Khóa hết thời gian lưu: phải có quy tắc tra cứu giao dịch và thông báo phù hợp; không giả định mọi yêu cầu cũ đều chưa từng thành công.

Các sự kiện giải phóng hàng, chuyển hạn mức, hủy và hoàn tiền cũng cần chống xử lý lặp. Nhận hai thông báo hủy không được giải phóng gấp đôi lượng đã giữ.

### 8.3. Trả một phần cần bám theo dòng và lô

Khi một đơn có nhiều giá cho cùng SKU, không dùng giá niêm yết hiện tại để hoàn tiền. Cần xác định số lượng trả thuộc phần nào, số tiền thực trả đã phân bổ cho phần đó, lượng đã hoàn trước và kết quả xử lý trả hàng.

Nếu một dòng được lấy từ nhiều lô với cùng giá nhưng điều kiện hoặc kết quả xử lý khác nhau, vẫn cần biết phần hàng trả thuộc lô nào khi điều đó ảnh hưởng nghiệp vụ. Thiếu mã lô trong yêu cầu trả là một trường hợp cần xác minh, không phải lý do để tự chọn phần hoàn có số tiền thấp nhất.

Việc nhận hàng trả về không tự động tăng tồn có thể bán. Lô, trạng thái hàng trả và thời gian còn lại phải được đánh giá trước khi mở bán lại.

## 9. Sản phẩm mẫu: hàng cận hạn, hạn mức và cặp hàng cuối

### 9.1. Dữ kiện và chính sách giả định

Tất cả thời điểm dùng UTC+07:00. Xét đơn lúc **09:00 ngày 10/04/2027**. Phương án giao đang chọn có thời điểm nhận muộn nhất là **12:00 ngày 12/04/2027**.

| Hàng | Mốc hết hiệu lực thời gian | Tồn đạt chất lượng tại kho | Đang giữ cho đơn khác | Lượng khả dụng |
|---|---|---:|---:|---:|
| SKU-A, lô A1 | 00:00 ngày 14/04/2027 | 6 hộp | 4 hộp | 2 hộp |
| SKU-A, lô A2 | 00:00 ngày 18/04/2027 | 10 hộp | 3 hộp | 7 hộp |
| SKU-L, lô L1 | Đủ điều kiện thời gian trong tình huống này | 2 hộp | 0 hộp | 2 hộp |

Chính sách:

- SKU-A bán thường: 100.000 đồng/hộp, cần còn ít nhất 72 giờ tại thời điểm nhận muộn nhất.
- SKU-A cận hạn: 80.000 đồng/hộp, chỉ áp cho lô còn không quá 96 giờ tại lúc xác nhận và còn ít nhất 24 giờ tại thời điểm nhận muộn nhất.
- Được chia SKU-A thành các dòng có lựa chọn giá/quyền lợi khác nhau sau khi khách xác nhận. Không tự lấy lô thường để bù cho lượng cận hạn thiếu.
- SKU-L: 150.000 đồng/hộp, chỉ bán theo bội số 2, tối đa 4 hộp mỗi tài khoản đã xác thực trong chiến dịch.
- Khách P đã có 2 hộp SKU-L được tính trong `C`, chưa có giữ quyền nào khác. Hủy trước xuất được khôi phục hạn mức; trả sau nhận không khôi phục hạn mức.
- Đơn này không được tự động chấp nhận thiếu dòng. Nếu giữ một dòng thất bại, mọi giữ tạm mới của lần đặt này được hoàn tác; khách có thể xác nhận một đơn khác.
- Một mã giảm giá 56.000 đồng hợp lệ cho toàn bộ giỏ được phân bổ theo giá trị các dòng trước mã. Trong tình huống, mã được phép kết hợp với các giá trên. Không có phí giao hàng hay khoản tiền khác.
- Nếu trả một phần được chấp nhận, hoàn đúng thực trả đã phân bổ, không thu hồi lại ưu đãi của các phần khách giữ. Đây là giả định riêng để tính ví dụ.

### 9.2. Kiểm tra lô trước khi tính tiền

Lô A1:

- Từ lúc xác nhận đến mốc hết hiệu lực: 87 giờ, thuộc cửa sổ cận hạn 96 giờ.
- Từ thời điểm nhận muộn nhất đến mốc hết hiệu lực: 36 giờ.
- Vì `36 >= 24` nhưng `36 < 72`, lô A1 đủ điều kiện cận hạn, không đủ điều kiện bán thường theo chính sách này.

Lô A2:

- Thời gian còn lại tại lúc xác nhận là 183 giờ, không thuộc cửa sổ cận hạn.
- Thời gian còn lại lúc nhận muộn nhất là 132 giờ, đạt mức bán thường 72 giờ.

Khách chọn 3 hộp SKU-A cận hạn. Chỉ có 2 hộp đủ điều kiện cho lựa chọn đó. Phương án được đề nghị là **2 hộp cận hạn và 1 hộp bán thường**, không phải xác nhận nguyên dòng “3 hộp cận hạn” rồi thu thêm tiền.

Khách cũng chọn 2 hộp SKU-L:

```text
Hạn mức: C + H + q = 2 + 0 + 2 = 4, không vượt 4.
Quy cách: 2 là bội số của 2.
Tồn lô L1 đủ điều kiện: còn 2, vừa đủ yêu cầu 2.
```

### 9.3. Giỏ sau khi khách xác nhận phương án mới

| Dòng | Lựa chọn | Số lượng | Đơn giá | Giá trị trước mã | Mã giảm phân bổ | Thực trả |
|---|---|---:|---:|---:|---:|---:|
| D1 | SKU-A cận hạn, lô A1 | 2 | 80.000 | 160.000 | 16.000 | 144.000 |
| D2 | SKU-A bán thường, lô A2 | 1 | 100.000 | 100.000 | 10.000 | 90.000 |
| D3 | SKU-L, lô L1 | 2 | 150.000 | 300.000 | 30.000 | 270.000 |
| **Tổng** | | **5** | | **560.000** | **56.000** | **504.000** |

Mã giảm bằng 10% tổng giá trị trước mã trong tình huống này, nên phân bổ không có số lẻ. Với số lẻ, đặc tả phải quy định đơn vị tiền nhỏ nhất, cách làm tròn và dòng nhận chênh lệch để tổng phân bổ vẫn bằng mã giảm thực dùng.

Sau khi giữ thành công, lượng giữ mới là A1: 2, A2: 1, L1: 2. Tổng giữ tại kho lần lượt thành 6, 4, 2, đều không vượt tồn tương ứng. Quyền mua SKU-L của P chuyển từ `C = 2, H = 2` sang `C = 4, H = 0` khi xác nhận đơn; tổng đã chiếm hạn mức vẫn là 4.

### 9.4. Các biến thể cần giải thích được

**Một khách khác cùng đặt cặp SKU-L cuối:** chỉ một bên được giữ L1: 2. Bên thất bại không được báo đơn có hàng; theo chính sách nguyên đơn của tình huống, các giữ tạm mới ở dòng khác của lần đặt thất bại cũng được giải phóng.

**P gửi lại đúng yêu cầu đã thành công:** trả lại cùng đơn 504.000 đồng. Không lấy thêm 2 hộp L1, không tăng `C` thành 6 và không phát sinh khoản thu thứ hai.

**Giao bị trễ đến 06:00 ngày 13/04/2027:** lô A1 chỉ còn 18 giờ, không còn đáp ứng cam kết 24 giờ. Cần xử lý ngoại lệ cho D1, không coi việc đã trả tiền là lý do để bỏ qua cam kết.

**Khách trả 1 hộp D1, yêu cầu được chấp nhận:** thực trả mỗi hộp D1 là `144.000 / 2 = 72.000 đồng`. Hoàn 72.000 đồng, không phải 80.000 hay 100.000. Tổng tiền hoàn lũy kế của D1 không vượt 144.000 đồng theo giả định đang xét.

**Khách trả 1 hộp SKU-L sau nhận:** thực trả mỗi hộp là 135.000 đồng nếu yêu cầu được chấp nhận. `C` vẫn là 4 theo chính sách không khôi phục hạn mức khi trả sau nhận. Quy cách mua theo cặp không tự động quyết định có được trả một hộp hay không; điều đó phải được quy định riêng. Để biến thể này hợp lệ, giả định chương trình cho phép trả từng hộp sau nhận.

### 9.5. Sản phẩm đầu ra hoàn chỉnh cho phát triển và kiểm thử

Chọn nhánh P giữ thành công, thanh toán một lần đủ 504.000 đồng, giao đúng các dòng rồi được chấp nhận trả một hộp D1. Giả định chưa có khoản hoàn nào khác. Hồ sơ kết quả cần đối chiếu được như sau:

| Điểm chốt | Dữ liệu đầu ra và điều kiện đạt |
|---|---|
| Khách xác nhận báo giá mới | Lưu lựa chọn D1: 2 hộp A1 giá cận hạn, D2: 1 hộp A2 giá thường, D3: 2 hộp L1; tổng 504.000 đồng và phiên bản điều kiện đã hiển thị |
| Chấp nhận yêu cầu RQ-7001 | Một đơn duy nhất; phân bổ mới A1: 2, A2: 1, L1: 2. Trước xuất, tổng giữ tại kho bằng 6, 4, 2; `C = 4, H = 0` cho SKU-L của P |
| Ghi nhận tiền | Một giao dịch thu thành công 504.000 đồng gắn với đơn; thông báo trùng không tạo nghĩa vụ thu mới |
| Giao hàng | Ghi lô thực xuất và số lượng từng dòng; kiểm tra lại cam kết thời gian trước xuất. Khi xuất, chuyển lượng giữ tương ứng sang lượng đã xuất, không giữ đồng thời như hàng chưa giao |
| Chấp nhận trả một hộp D1 | Gắn yêu cầu trả với D1 và A1, lượng trả 1; ghi quyền hoàn 72.000 đồng từ thực trả 144.000 đồng/2 hộp |
| Hoàn tiền đã xác nhận thành công | Một khoản hoàn 72.000 đồng; lũy kế hoàn D1 là 72.000 đồng, còn có thể hoàn tối đa 72.000 đồng tiền hàng D1 theo giả định. Tiền thu ròng của đơn là 432.000 đồng; khách giữ hàng có thực trả tổng đúng 432.000 đồng |
| Hàng trả nhập kho | Theo dõi một hộp A1 ở trạng thái chờ đánh giá, chưa tự cộng vào tồn có thể bán. Hạn mức SKU-L không đổi bởi việc trả SKU-A |

Bộ kết quả này đi cùng bảng quyết định mục 7.1 và 13 tiêu chí nghiệm thu mục 10, không thay chúng bằng một nhãn “đơn thành công”. Các kiểm thử trọng điểm có thể viết trực tiếp:

- **Cho trước** RQ-7001 đã thành công và khách mất phản hồi; **khi** gửi lại cùng khóa và cùng nội dung; **thì** trả cùng đơn 504.000 đồng, không tăng lượng giữ, `C` hoặc tiền thu.
- **Cho trước** hai yêu cầu cùng tranh hai hộp L1 cuối; **khi** một bên không giữ được L1; **thì** bên thất bại không có đơn được bảo đảm đủ hàng và mọi giữ tạm mới của lần đặt đó được hoàn tác; bên thắng vẫn có đúng hai hộp.
- **Cho trước** hoàn một hộp D1 đã thành công với mã H-7001; **khi** nhận lại xác nhận cùng H-7001; **thì** lũy kế vẫn 72.000 đồng, lượng trả vẫn một hộp và không mở bán hàng trả chưa kiểm tra.

**Nhánh ngoại lệ trễ giao:** nếu dự kiến nhận chuyển sang 06:00 ngày 13/04, D1 chỉ còn 18 giờ. Đơn phải biểu đạt D1 đang cần xử lý cam kết giao, không đánh dấu cả đơn đã hủy hoặc toàn bộ đã hoàn. Cần đề nghị lô thay thế đạt cam kết và được phép thay; nếu thay giá/quyền lợi thì xin xác nhận phù hợp. Nếu hủy D1 theo chính sách được chấp nhận trước giao, tiền hàng cần xử lý là 144.000 đồng, không phải 160.000 đồng; D2/D3 tiếp tục khi phù hợp với lựa chọn của khách. Chỉ ghi “đã hoàn” sau kết quả hoàn thành công.

### 9.6. Vì sao chọn thiết kế này?

1. **Tách dòng theo lựa chọn giá và cam kết:** D1 và D2 cùng SKU nhưng không cùng giá/quyền lợi; tách phần tính tiền giúp khách xác nhận thay đổi và truy đúng 72.000 đồng khi trả một hộp D1.
2. **Giữ hàng và quyền mua trong cùng quyết định chấp nhận:** chỉ đạt tồn hoặc chỉ đạt hạn mức đều chưa đủ. Hoàn tác các giữ tạm khi không giữ đủ nguyên đơn tránh khóa hàng/quyền vô hạn cho giao dịch không hợp lệ.
3. **Lưu phiên bản cam kết nhưng kiểm tra trạng thái mới:** phiên bản đã chấp nhận giải thích giá và quyền lợi; trạng thái lô cùng lịch giao hiện tại ngăn giao hàng không còn đáp ứng. Hai lớp dữ liệu phục vụ hai câu hỏi khác nhau.
4. **Tách lượng, quyền và tiền thành các sổ đối chiếu:** xuất hàng chuyển lượng giữ; hoàn tiền ghi giao dịch tài chính; khôi phục hạn mức theo sự kiện được chính sách cho phép. Một sự kiện không tự kéo theo mọi chuyển trạng thái khác.

## 10. Tiêu chí nghiệm thu theo tình huống

Các tiêu chí dưới đây là mẫu nghiệp vụ. Khi đưa vào dự án, cần thay dữ kiện bằng chính sách đã được xác nhận và kiểm tra đủ các kết quả trung gian.

### AC1 — Đúng bằng ngưỡng thời gian còn lại

**Cho trước** chương trình yêu cầu còn ít nhất 24 giờ tại lúc nhận muộn nhất, một lô còn đúng 24 giờ và đạt mọi điều kiện khác. **Khi** khách xác nhận đơn và giữ hàng thành công. **Thì** dòng được chấp nhận về điều kiện thời gian; không bị từ chối do dùng nhầm dấu `>` thay cho `>=`.

### AC2 — Lô không đạt không được FEFO ưu tiên

**Cho trước** lô X hết hiệu lực sớm hơn nhưng không đủ thời gian còn lại, lô Y đủ điều kiện bán thường và đủ tồn. **Khi** khách đặt lựa chọn bán thường. **Thì** X bị loại khỏi tập cấp phát; không dùng FEFO để lấy X thay Y.

### AC3 — Đổi địa chỉ làm thay đổi điều kiện bán

**Cho trước** giỏ đã có báo giá cận hạn với phương án giao còn đủ 24 giờ. **Khi** khách đổi địa chỉ khiến thời điểm nhận muộn nhất chỉ còn 20 giờ trước mốc hết hiệu lực. **Thì** báo giá cũ không được dùng để xác nhận nguyên trạng; hệ thống nêu lựa chọn hiện tại không còn đáp ứng và chỉ xác nhận phương án mới sau khi khách chấp nhận.

### AC4 — Không tự tăng giá khi thiếu hàng cận hạn

**Cho trước** còn 2 hộp cận hạn giá 80.000 và có hàng thường giá 100.000. **Khi** khách yêu cầu 3 hộp cận hạn. **Thì** hệ thống không tự tạo đơn 3 hộp ở giá pha trộn; phương án 2 cận hạn, 1 thường được trình bày đủ giá và quyền lợi để khách xác nhận.

### AC5 — Cặp hàng cuối chỉ được cấp một lần

**Cho trước** L1 còn đúng 2 hộp, quy cách bán bội số 2. **Khi** hai khách đủ hạn mức đồng thời yêu cầu mỗi người 2 hộp. **Thì** tối đa một yêu cầu giữ thành công; tổng lượng giữ mới không vượt 2 và bên còn lại không nhận xác nhận có hàng.

### AC6 — Hạn mức không bị vượt qua nhiều yêu cầu

**Cho trước** một tài khoản có `L = 4`, `C = 2`, `H = 0`, còn đủ tồn cho mọi yêu cầu. **Khi** hai yêu cầu mới với khóa khác nhau đồng thời đòi giữ 2 hộp mỗi yêu cầu. **Thì** tối đa một yêu cầu giữ được quyền mua 2 hộp; không xuất hiện trạng thái hiệu lực `C + H = 6`.

### AC7 — Gửi lại không nhân đôi giao dịch

**Cho trước** yêu cầu với khóa K đã tạo thành công đơn 504.000 đồng. **Khi** khách gửi lại cùng K và cùng nội dung sau khi mất phản hồi. **Thì** trả lại cùng kết quả; số đơn, lượng giữ, lượng tính mua và nghĩa vụ thanh toán không tăng.

### AC8 — Cùng khóa nhưng khác nội dung

**Cho trước** K gắn với số lượng 2. **Khi** nhận K với số lượng 4. **Thì** hệ thống báo xung đột hoặc yêu cầu thao tác sửa theo chính sách; không tự tạo giao dịch mới hay đổi đơn đã xác nhận.

### AC9 — Hết giữ chỗ và có thông báo đến muộn

**Cho trước** giữ chỗ đã kết thúc và phần hàng được cấp hợp lệ cho đơn khác. **Khi** nhận thông báo thanh toán thành công đến muộn của yêu cầu cũ. **Thì** không tự khôi phục lượng giữ đã mất; chuyển giao dịch tiền vào quy trình xử lý phù hợp và thông báo đúng tình trạng chưa có hàng bảo đảm.

### AC10 — Cùng lô không được thay bằng cộng tồn

**Cho trước** khách yêu cầu 4 đơn vị cùng một lô; lô X và Y đều đạt thời gian nhưng mỗi lô chỉ còn 2. **Khi** xét đặt hàng. **Thì** không chấp nhận yêu cầu 4 cùng lô chỉ vì tổng tồn bằng 4. Nếu được phép đổi sang phối lô, phải có lựa chọn và xác nhận phù hợp.

### AC11 — Hủy không giải phóng hai lần

**Cho trước** một dòng đã xác nhận giữ 2 hộp và bị hủy hợp lệ trước xuất. **Khi** nhận hai lần cùng sự kiện hủy. **Thì** chỉ giải phóng 2 hộp và khôi phục đúng 2 quyền mua theo chính sách, không phải 4. Hàng chỉ mở bán lại nếu vẫn đáp ứng điều kiện hiện tại.

### AC12 — Trả một phần theo thực trả

**Cho trước** D1 có 2 hộp, thực trả tổng 144.000 đồng, chưa hoàn trước đó. **Khi** chấp nhận trả 1 hộp theo chính sách tình huống. **Thì** hoàn 72.000 đồng; lần xử lý lặp không tạo thêm khoản hoàn và tổng hoàn không vượt phần tiền còn đủ điều kiện hoàn.

### AC13 — Thay lô khi chuẩn bị xuất

**Cho trước** dòng được xác nhận với cam kết còn ít nhất 24 giờ khi nhận. **Khi** lô dự kiến bị khóa và kho đề nghị lô thay thế chỉ còn 18 giờ. **Thì** không cho coi đó là thay lô tương đương; dòng đi vào xử lý ngoại lệ. Nếu lô thay thế đáp ứng đầy đủ cam kết và nằm trong phạm vi được phép thay, phải ghi lại lô thực giao.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Cận hạn được gắn cố định ở SKU | Bán nhầm lô hoặc áp nhầm giá | Xét lô và thời điểm trong chương trình cụ thể |
| Dùng ngày hết hạn mà không xác định ý nghĩa giờ | Kết quả thay đổi quanh nửa đêm | Chốt quy tắc thời gian, múi giờ và dấu bằng |
| Chỉ kiểm tra lúc thêm giỏ | Giỏ cũ vẫn đặt được sau khi điều kiện thay đổi | Đánh giá lại tại xác nhận và các thay đổi đầu vào |
| Hạn mức chỉ tính đơn hoàn tất | Khách giữ nhiều đơn cùng lúc để vượt giới hạn | Tính lượng giữ quyền còn hiệu lực cùng lượng đã tính mua |
| Hạn mức tính số dòng | Tách/gộp dòng làm thay đổi quyền mua | Chuẩn hóa đơn vị và cộng theo phạm vi chính sách |
| FEFO đứng trước điều kiện được bán | Xuất lô sớm hết hiệu lực nhưng sai cam kết | Lọc đủ điều kiện rồi mới ưu tiên cấp phát |
| Cộng mọi lô để đáp ứng yêu cầu cùng lô | Xác nhận lượng không thể giao đúng | Áp ràng buộc phân bổ trước khi chấp nhận |
| Hủy đồng nghĩa hàng lập tức bán lại | Hàng đã hết điều kiện bị mở bán lại | Tách giải phóng giữ khỏi đánh giá được bán |
| Giảm giá đồng nghĩa không được trả | Bỏ sót trường hợp giao sai hoặc sai cam kết | Định nghĩa chính sách trả riêng, xác nhận quy định áp dụng |
| Hoàn theo giá hiện tại | Hoàn thừa hoặc thiếu, sai ưu đãi phân bổ | Bám giá thực trả của phần dòng đã mua |
| Gửi lại được coi là đơn mới | Nhân đôi giữ hàng, hạn mức và tiền | Chống lặp theo yêu cầu và theo sự kiện chuyển trạng thái |

## Bài thực hành

### Bài 1 — Đủ tồn nhưng có đủ điều kiện không?

Một khách mua 4 hộp bán thường và yêu cầu toàn bộ cùng lô. Mốc nhận muộn nhất là 12:00 ngày 20/05/2027, UTC+07:00. Cần còn ít nhất 48 giờ tại lúc nhận. Các lô đều ở trạng thái được phép bán:

| Lô | Mốc hết hiệu lực | Lượng khả dụng |
|---|---|---:|
| B1 | 00:00 ngày 22/05/2027 | 6 |
| B2 | 12:00 ngày 22/05/2027 | 3 |
| B3 | 00:00 ngày 24/05/2027 | 2 |

1. Lô nào đạt thời gian?
2. Có thể chấp nhận 4 hộp cùng lô không?
3. Nếu khách chấp nhận phối lô, có thể đề nghị phương án nào theo FEFO?

<details>
<summary>Đáp án gợi ý bài 1</summary>

1. B1 còn 36 giờ tại mốc nhận, không đạt 48 giờ. B2 còn đúng 48 giờ, đạt; B3 còn 84 giờ, đạt.
2. Không có lô đạt điều kiện nào đủ 4 hộp. Không chấp nhận yêu cầu cùng lô dù tổng tồn mọi lô là 11.
3. Nếu khách xác nhận được phối lô với cùng giá và quyền lợi phù hợp, có thể cấp 3 hộp B2 và 1 hộp B3. FEFO chỉ chạy trong tập B2, B3; không lấy B1.

</details>

### Bài 2 — Hạn mức và quy cách có thể cùng làm giảm lượng đề nghị

Một chiến dịch có hạn mức 8 đơn vị mỗi tài khoản. Khách đã được tính mua `C = 3`, đang có một giữ quyền còn hiệu lực `H = 2`. Hàng chỉ bán theo bội số 2 và tồn đủ. Khách tạo yêu cầu mới mua 4.

1. Yêu cầu mới có hợp lệ không?
2. Lượng lớn nhất có thể đề nghị theo chính sách này là bao nhiêu?
3. Nếu giữ quyền cũ hết hạn thì yêu cầu mới mua 4 có thể đạt hạn mức không?
4. Khi yêu cầu mới giữ thành công 4 rồi chuyển sang xác nhận, `C` và `H` là bao nhiêu?

<details>
<summary>Đáp án gợi ý bài 2</summary>

1. Ban đầu còn `8 - 3 - 2 = 3` quyền mua. Yêu cầu 4 không đạt vì `3 + 2 + 4 = 9 > 8`.
2. Do chỉ bán bội số 2, lượng lớn nhất đề nghị là 2, không phải 3. Khách phải chấp nhận thay đổi lượng trước khi đặt.
3. Nếu giữ quyền cũ thực sự hết hiệu lực và đã được giải phóng đúng một lần, `H = 0`, còn 5 quyền. Yêu cầu 4 có thể đạt hạn mức và quy cách, nhưng vẫn cần giữ được hàng.
4. Khi giữ mới 4: `C = 3`, `H = 4`. Khi xác nhận chính yêu cầu đó: `C = 7`, `H = 0`; không tăng tổng lên 11.

</details>

### Bài 3 — Đọc đúng quyền hoàn và không tự khôi phục hạn mức

Một dòng hàng giới hạn có 4 hộp, đơn giá 120.000 đồng/hộp. Ưu đãi của dòng giảm 80.000 đồng, sau đó được phân bổ thêm 40.000 đồng ưu đãi đơn. Không có khoản tiền khác. Chính sách giả định cho phép trả từng hộp, hoàn theo thực trả đã phân bổ đều; không thu hồi ưu đãi của phần giữ lại và không khôi phục hạn mức khi trả sau nhận.

1. Tổng thực trả và thực trả mỗi hộp là bao nhiêu?
2. Đã hoàn hợp lệ 1 hộp; sau đó chấp nhận trả thêm 2 hộp thì hoàn thêm bao nhiêu?
3. Nhận lại cùng thông báo chấp nhận trả 2 hộp có làm tăng khoản hoàn không?
4. Trả tổng 3 hộp có làm khách mua lại được thêm 3 hộp trong hạn mức không?

<details>
<summary>Đáp án gợi ý bài 3</summary>

1. Trước ưu đãi: `4 × 120.000 = 480.000 đồng`. Thực trả: `480.000 - 80.000 - 40.000 = 360.000 đồng`, tức 90.000 đồng/hộp.
2. Đã hoàn 90.000 đồng. Trả thêm 2 hộp được hoàn thêm 180.000 đồng; lũy kế 270.000 đồng, tương ứng 3 hộp. Phần còn lại là 90.000 đồng cho 1 hộp khách giữ.
3. Xử lý lặp cùng sự kiện không tạo khoản hoàn mới. Cần đối chiếu mã xử lý, lượng trả đã duyệt và lượng đã hoàn.
4. Không. Theo chính sách đã nêu, trả sau nhận không giảm lượng tính mua trong hạn mức. Hoàn tiền không tự mang nghĩa khôi phục quyền mua.

</details>

### Bài 4 — Thiết kế kết quả cho giỏ nhiều ràng buộc

Xét lúc 09:00 ngày 01/07/2027, UTC+07:00. Khách U đã mua 2 hộp SKU-C trong chiến dịch, không có giữ quyền khác; hạn mức là 4 hộp, chỉ mua theo bội số 2. Lô C1 có đúng 2 hộp khả dụng, hết hiệu lực lúc 09:00 ngày 03/07; nhận muộn nhất lúc 09:00 ngày 02/07. Giá cận hạn 90.000 đồng/hộp, yêu cầu còn không quá 72 giờ khi xác nhận và ít nhất 24 giờ lúc nhận. Lô C2 còn 3 hộp nhưng đang bị khóa chất lượng. Khách chọn 2 hộp SKU-C và 1 hộp SKU-D bán thường giá 120.000 đồng, đủ tồn và không có hạn mức. Mã giảm 30.000 đồng áp toàn giỏ, phân bổ theo giá trị trước mã; không có phí hay khoản tiền khác.

Đơn chỉ được chấp nhận nguyên giỏ, không tự bỏ dòng. Sau khi giữ và thu tiền thành công, cho phép trả từng hộp SKU-C theo thực trả phân bổ đều, không thu hồi ưu đãi phần giữ lại và không khôi phục hạn mức khi trả sau nhận.

1. Kết luận điều kiện lô C1, C2, hạn mức và quy cách cho yêu cầu của U; tính tổng thực trả và từng dòng.
2. Viết kết quả nghiệm thu khi U và V, hai khách đủ hạn mức, cùng tranh hai hộp C1 cuối; V cũng có một dòng khác đủ tồn.
3. Viết kết quả khi yêu cầu đã thành công được gửi lại cùng khóa nhưng sau đó lại dùng khóa đó để yêu cầu 4 hộp.
4. Nếu lịch nhận dời đến 12:00 ngày 02/07 trước xuất, hệ thống được tự giao C1 hoặc thay bằng C2 không? Nêu đường xử lý.
5. Ở nhánh giao đúng hạn, chấp nhận trả một hộp C thì hoàn bao nhiêu; nhận lại cùng sự kiện trả có thay đổi tiền hoàn và hạn mức không?

<details>
<summary>Đáp án gợi ý bài 4</summary>

1. C1 còn 48 giờ khi xác nhận và đúng 24 giờ lúc nhận, đạt cả hai ngưỡng; C2 bị loại vì khóa chất lượng. `2 + 0 + 2 = 4`, đạt hạn mức; lượng 2 đúng bội số. Dòng C trước mã 180.000 đồng, được phân bổ giảm 18.000 đồng, thực trả 162.000 đồng. Dòng D trước mã 120.000 đồng, giảm 12.000 đồng, thực trả 108.000 đồng; tổng thu 270.000 đồng. Chỉ xác nhận nếu giữ cả hàng và quyền thành công.
2. **Cho trước** C1 chỉ còn 2 hộp khả dụng và cả U/V cùng yêu cầu 2; **khi** xét giữ cạnh tranh; **thì** tối đa một yêu cầu giữ thành công 2, không lấy C2 để cứu bên thua. Theo nguyên giỏ, bên thất bại không nhận xác nhận có hàng; mọi giữ tạm mới cho dòng khác và quyền mua của lần đó được hoàn tác, không ảnh hưởng cam kết từ đơn cũ.
3. Cùng khóa/cùng nội dung trả lại cùng đơn 270.000 đồng, không tăng giữ hàng, lượng tính mua hay khoản thu. Cùng khóa/khác lượng 4 phải báo xung đột hoặc đi qua thao tác sửa được định nghĩa, không âm thầm đổi đơn. Khóa mới cũng phải đánh giá lại hạn mức hiện tại.
4. C1 chỉ còn 21 giờ tại mốc nhận mới, không đạt; C2 vẫn bị khóa. Chuyển dòng C sang ngoại lệ, không hứa giao đúng cam kết cũ. Đề nghị lô/phương án giao thực sự đáp ứng nếu có và được phép; nếu không có, lấy lựa chọn xử lý của khách theo chính sách, đối chiếu phần tiền đã thu trước khi hủy/hoàn. Không tự coi dòng D đã hủy hay đã hoàn chỉ vì C cần xử lý.
5. Mỗi hộp C thực trả `162.000 / 2 = 81.000 đồng`, nên khoản hoàn là 81.000 đồng. Lặp cùng sự kiện không tạo khoản hoàn mới; tổng lượng trả vẫn 1. Khách vẫn có `C = 4` cho SKU-C theo chính sách không khôi phục sau nhận, dù một hộp đã trả; hàng về chờ đánh giá trước khi bán lại.

</details>

## Câu hỏi tự kiểm tra

1. Hàng cận hạn có đồng nghĩa hàng không còn được phép bán không?
2. Vì sao FEFO phải chạy sau bước lọc lô đủ điều kiện?
3. Giới hạn mua theo chiến dịch khác quy cách bội số ở điểm nào?
4. Khi chuyển một yêu cầu đã giữ quyền sang xác nhận, vì sao không cộng lượng đó thêm lần nữa vào tổng chiếm hạn mức?
5. Vì sao trả lại đúng một hộp chưa chắc khôi phục được quyền mua một hộp?
6. Một cam kết hợp lệ lúc đặt có cho phép bỏ qua khóa lô hoặc lịch giao trễ phát sinh sau đó không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Không. Cận hạn là phân loại theo ngưỡng của chương trình; vẫn cần đạt trạng thái được phép bán, thời gian còn lại tại lúc nhận và các điều kiện khác. Nhãn giảm giá không thay được phép kiểm tra này.
2. FEFO là ưu tiên cấp phát trong tập hợp hợp lệ, không phải quyền dùng hàng sai cam kết. Lô sớm hết hiệu lực nhưng không đủ thời gian còn lại phải bị loại trước.
3. Hạn mức ràng buộc quyền mua của một đối tượng trong phạm vi và thời gian xác định; bội số ràng buộc số lượng của yêu cầu. Còn ba quyền không có nghĩa được mua ba nếu chỉ bán cặp hai.
4. Lượng đã nằm trong `H` được chuyển sang `C`, không phải một nhu cầu mới. Cộng cả hai lần sẽ làm giảm sai quyền mua còn lại và có thể từ chối khách hợp lệ.
5. Hoàn tiền, nhận hàng trả và khôi phục quyền mua là ba chuyển trạng thái khác nhau. Chính sách có thể giữ nguyên lượng tính mua sau trả để tránh việc mua–trả lặp vượt mục tiêu chiến dịch.
6. Không. Bản ghi cam kết giữ căn cứ giải thích quyền lợi; khóa lô và lịch giao mới quyết định có còn thực hiện đúng được không. Không đáp ứng thì cần xử lý ngoại lệ, không sửa dữ liệu để che mất vi phạm cam kết.

</details>

## Checklist nghiệm thu

Trước khi chốt quy tắc bán, kiểm tra được đủ các điều kiện sau:

- [ ] Định nghĩa rõ “lô” là lô truy xuất, gói không được tách hay đợt mở bán; dữ liệu và giao diện dùng thống nhất nghĩa đã chọn.
- [ ] Chỉ rõ điều kiện thuộc SKU, lô, chương trình, khách hay dòng đơn và nơi lưu kết quả đánh giá.
- [ ] Kiểm thử mốc xét, múi giờ và dấu bằng cho cả cửa sổ cận hạn lẫn thời gian còn lại tối thiểu lúc nhận.
- [ ] Tính lượng có thể bán sau khi loại lô không hợp lệ và trừ đúng một lần các giữ chỗ còn hiệu lực.
- [ ] Kiểm thử cùng lô, phối lô, thay lô và tách giá; mọi thay đổi tiền hoặc quyền lợi cần xác nhận đều không bị chấp nhận âm thầm.
- [ ] Xác định đơn vị, phạm vi đa kênh, lượng giữ quyền và lượng tính mua của hạn mức; kiểm thử từng sự kiện được/không được khôi phục.
- [ ] Kiểm thử hai người cùng tranh lượng cuối và hai yêu cầu cùng người mua; không vượt tồn hoặc quyền mua dù từng giỏ riêng lẻ hợp lệ.
- [ ] Gửi lại cùng khóa/cùng nội dung nhận đúng kết quả cũ; cùng khóa/khác nội dung bị xử lý xung đột, không nhân đôi giữ hoặc thu tiền.
- [ ] Khi một dòng không giữ được, kết quả nguyên đơn hoặc mua phần còn lại tuân đúng chính sách và không để giữ tạm treo.
- [ ] Thực thi được đường ngoại lệ cho trễ giao, khóa lô, tiền đến muộn và hàng trả; chưa xác nhận kết quả thì không hiển thị đã giao/đã hoàn.
- [ ] Truy được dòng/lô, lượng trả, thực trả phân bổ và hoàn lũy kế; sự kiện lặp không hoàn hoặc giải phóng thêm, hàng trả chưa đánh giá không tự bán lại.

**Điểm cốt lõi:** không chỉ chứng minh rằng “còn hàng”, mà phải chứng minh **đúng người được mua, đúng lượng có thể giữ, đúng lô đáp ứng cam kết, đúng giá đã xác nhận và đúng quyền lợi của phần hàng thực sự giao hoặc hoàn trả**.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu cơ chế và thuật ngữ; các ngưỡng giờ, hạn mức, giá và quyền hoàn trong bài vẫn là chính sách giả định cần được doanh nghiệp xác nhận, không phải quy định của các nền tảng hay chuẩn được dẫn.

1. [Odoo 19.0 — Expiration dates](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/product_management/product_tracking/expiration_dates.html): Tra cứu quản lý ngày hết hạn gắn với lô/số sê-ri và các mốc phục vụ quản lý hàng dễ hết hạn.
2. [Odoo 19.0 — FEFO removal](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/removal_strategies/fefo.html): Tra cứu lựa chọn lô theo thứ tự hết hạn trong quy trình xuất hàng; đối chiếu với bước lọc cam kết riêng của bài.
3. [Shopify Help Center — Quantity rules and volume pricing in B2B](https://help.shopify.com/en/manual/b2b/catalogs/quantity-pricing): Tra cứu số lượng tối thiểu, tối đa và bước tăng của lượng đặt; phân biệt các quy tắc này với hạn mức tích lũy theo tài khoản trong chiến dịch.
4. [GS1 — Global Traceability Standard](https://ref.gs1.org/standards/global-traceability/): Tra cứu khung truy xuất nguồn gốc xuyên chuỗi, làm cơ sở xác định thông tin nhận diện lô và sự kiện cần lưu; không dùng chuẩn này để suy ra chính sách giá hoặc hoàn tiền.
