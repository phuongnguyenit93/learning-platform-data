# Hai lệnh hợp lệ cùng chuyển tiền từ một tài khoản

Một tài khoản có thể phát sinh nhiều lệnh chuyển tiền độc lập trong cùng ngày, cùng thời điểm hoặc cùng chuyển đến một người thụ hưởng. Nếu khách hàng thực sự xác nhận hai ý định thanh toán riêng và cả hai lệnh đáp ứng điều kiện, ngân hàng phải xử lý từng lệnh và ghi nhận cả hai khoản trích tiền. Việc hai lệnh có cùng tài khoản nguồn, người nhận, số tiền hoặc nội dung không đủ để kết luận chúng là một lệnh bị gửi lại.

Ngược lại, một lệnh bị gửi lại do timeout hoặc khách hàng bấm gửi lại vì chưa thấy phản hồi chỉ có một ý định thanh toán. Lần gửi lại phải nhận kết quả của lệnh gốc, không được tạo thêm lần giữ tiền, ghi nợ, thu phí hoặc chuyển tiền. Phân biệt đúng hai tình huống này là điều kiện để ngân hàng vừa ngăn trích tiền trùng ngoài ý muốn, vừa không tự ý gộp hoặc bỏ mất các lệnh hợp lệ mà khách hàng đã xác nhận riêng.

## 1. Khi nào hai lệnh là hai giao dịch hợp lệ?

Hai lệnh được xem là độc lập khi có bằng chứng cho thấy khách hàng đã tạo và xác nhận hai ý định thanh toán riêng biệt, mỗi lệnh có nội dung, phạm vi ủy quyền và trạng thái nghiệp vụ riêng. Các lệnh có thể giống nhau về một số thuộc tính nhưng vẫn là hai nghĩa vụ thanh toán khác nhau.

Các dấu hiệu thường dùng để xác định:

- Mỗi lệnh có mã giao dịch/mã yêu cầu riêng và được lưu thành một hồ sơ nghiệp vụ riêng.
- Có hai lần xác nhận hoặc hai chỉ thị độc lập từ chủ tài khoản/người được ủy quyền; với lệnh theo lô, mỗi dòng lệnh có định danh và phạm vi phê duyệt riêng.
- Mỗi lệnh có số tiền, người thụ hưởng, nội dung, thời điểm, kênh và trạng thái xử lý được ghi nhận riêng.
- Mỗi lệnh được kiểm tra số dư khả dụng, hạn mức, quyền lập/duyệt và điều kiện thanh toán theo chính sách.
- Việc thực hiện một lệnh không làm mất hoặc thay thế chỉ thị còn lại.

Hai lệnh hợp lệ có thể cùng chuyển 5.000.000 đồng cho một người nhận để thanh toán hai hóa đơn khác nhau; cũng có thể là hai khoản chuyển 5.000.000 đồng cùng nội dung nhưng khách hàng chủ động xác nhận hai lần. Ngân hàng không được tự gộp chúng chỉ vì các trường dữ liệu giống nhau.

Tuy nhiên, mã lệnh khác nhau không tự động chứng minh hai ý định độc lập. Nếu khách hàng chỉ xác nhận một lần nhưng kênh hoặc nhân viên tạo hai mã lệnh, đây có thể là lỗi tạo trùng. Cần kiểm tra bằng chứng xác nhận và lịch sử thao tác trước khi ghi nợ cả hai.

## 2. Phân biệt hai lệnh độc lập với một lệnh bị gửi lại

| Tiêu chí | Hai lệnh hợp lệ độc lập | Một lệnh bị gửi lại |
|---|---|---|
| Ý định khách hàng | Hai ý định/chỉ thị thanh toán riêng. | Một ý định, cùng yêu cầu được truyền hoặc gửi lại. |
| Mã yêu cầu nghiệp vụ | Mỗi lệnh có mã riêng. | Lần gửi lại giữ mã yêu cầu gốc hoặc liên kết rõ với mã gốc. |
| Bằng chứng xác nhận | Có hai lần xác nhận hoặc hai dòng lệnh được duyệt riêng. | Chỉ có một xác nhận gốc; lần sau là thao tác thử lại/tra cứu. |
| Hồ sơ giao dịch | Hai hồ sơ, hai trạng thái và hai tham chiếu thanh toán riêng. | Một hồ sơ gốc; các lần gửi lại được ghi nhận như lần truyền lại của hồ sơ đó. |
| Giữ tiền và ghi nợ | Mỗi lệnh có thể giữ và ghi nợ một lần nếu đủ điều kiện. | Chỉ giữ và ghi nợ một lần cho toàn bộ ý định gốc. |
| Phí | Tính theo từng lệnh nếu biểu phí quy định. | Không thu thêm phí chuyển tiền chỉ vì gửi lại cùng lệnh. |
| Kết quả | Một lệnh có thể thành công, lệnh còn lại thất bại hoặc cả hai thành công. | Mọi lần gửi lại trả về trạng thái của cùng một lệnh; không tạo kết quả tài chính thứ hai. |

Không dùng riêng số tiền, người nhận, nội dung hoặc khoảng cách thời gian để nhận diện retry. Cũng không dựa riêng vào mã khác nhau để kết luận là hai giao dịch độc lập. Cần kết hợp mã tham chiếu, bằng chứng khách hàng xác nhận, lịch sử phê duyệt, nguồn tạo lệnh và trạng thái bút toán.

### 2.1. Ví dụ cùng số tiền và cùng người nhận nhưng là hai lệnh hợp lệ

Khách hàng tạo hai lệnh:

| Thuộc tính | Lệnh A | Lệnh B |
|---|---|---|
| Mã lệnh | `TRF-2401` | `TRF-2402` |
| Tài khoản nguồn | `0123-xxx` | `0123-xxx` |
| Người thụ hưởng | Công ty M | Công ty M |
| Số tiền | 5.000.000 VND | 5.000.000 VND |
| Nội dung | Thanh toán hóa đơn 101 | Thanh toán hóa đơn 102 |
| Xác nhận | Khách hàng xác nhận riêng | Khách hàng xác nhận riêng |

Đây là hai giao dịch độc lập. Nếu tài khoản đủ tiền và cả hai lệnh được phê duyệt, ngân hàng ghi nợ tổng cộng 10.000.000 đồng cộng phí hợp lệ. Việc cùng người nhận và cùng số tiền không cho phép ngân hàng bỏ một lệnh.

### 2.2. Ví dụ một lệnh bị gửi lại

Khách hàng tạo lệnh `TRF-2501` chuyển 5.000.000 đồng. Ngân hàng đã tiếp nhận và ghi nợ, nhưng ứng dụng bị timeout trước khi hiển thị kết quả. Khách hàng bấm gửi lại cùng yêu cầu `TRF-2501`. Ngân hàng tra cứu lệnh gốc và trả trạng thái hiện tại; không ghi nợ thêm 5.000.000 đồng, không thu phí chuyển lần thứ hai và không tạo tham chiếu thanh toán mới.

## 3. Hồ sơ và định danh của từng lệnh

Để phân biệt chính xác hai ý định độc lập, mỗi lệnh cần có hồ sơ riêng và liên kết với cùng tài khoản nguồn. Tối thiểu cần lưu:

| Nhóm dữ liệu | Thông tin cần có | Mục đích nghiệp vụ |
|---|---|---|
| Định danh | Mã lệnh nội bộ, mã yêu cầu của kênh, mã lô/dòng lệnh nếu có, tham chiếu thanh toán. | Phân biệt hai lệnh và liên kết các lần gửi lại của từng lệnh. |
| Chủ tài khoản | CIF, số tài khoản nguồn, loại tài khoản, đồng tiền. | Xác định đúng tài khoản bị trích tiền và chủ thể có quyền. |
| Người lập/xác nhận | Người dùng, vai trò, kênh, thời điểm và bằng chứng xác nhận. | Chứng minh ý định thanh toán và quyền khởi tạo. |
| Người thụ hưởng | Tên, số tài khoản/IBAN, ngân hàng, BIC hoặc mã định tuyến. | Xác định nơi nhận của từng lệnh. |
| Chỉ thị thanh toán | Số tiền, đồng tiền, nội dung, phí, ngày thực hiện/ngày giá trị. | Xác định nghĩa vụ tài chính riêng của lệnh. |
| Phê duyệt | Người duyệt, cấp duyệt, thời điểm, giới hạn và phiên bản nội dung được duyệt. | Chứng minh lệnh được chấp thuận đúng thẩm quyền. |
| Số dư/hạn mức | Số dư khả dụng trước lệnh, khoản giữ, hạn mức còn lại và phí dự kiến. | Đánh giá khả năng thực hiện lệnh và tổng nghĩa vụ từ tài khoản. |
| Trạng thái | Đã tiếp nhận, chờ duyệt, đã giữ, đã ghi nợ, đã gửi, hoàn tất, từ chối, hoàn trả hoặc chưa rõ. | Theo dõi từng lệnh độc lập. |
| Bút toán | Mã bút toán ghi nợ, phí, đảo/hoàn và ngày hạch toán/ngày giá trị. | Đối chiếu tác động tài chính của từng lệnh. |

Mỗi lần gửi lại cùng lệnh cần lưu dấu thời gian và kết quả tra cứu nhưng vẫn trỏ về hồ sơ gốc. Hai lệnh độc lập phải có hai mã lệnh gốc và hai bộ bằng chứng xác nhận. Không tái sử dụng mã lệnh đã hoàn tất cho một chỉ thị thanh toán mới.

## 4. Kiểm tra số dư khả dụng cho nhiều lệnh cùng tài khoản

Ngân hàng phải kiểm tra khả năng thanh toán của từng lệnh trong bối cảnh tổng các lệnh đang chờ và đã được chấp nhận trên cùng tài khoản. Kiểm tra từng lệnh riêng trên cùng một số dư cũ có thể dẫn đến việc cả hai cùng được chấp nhận dù tổng số tiền vượt số dư.

Cách diễn đạt khái quát:

```text
Số dư khả dụng để xét lệnh tiếp theo
  = Số dư sổ cái
  - Tổng khoản giữ còn hiệu lực
  - Các khoản phong tỏa/hạn chế ghi nợ
  + Hạn mức thấu chi còn được phép sử dụng
```

Phải loại khỏi tổng khoản giữ những khoản đã được chuyển thành bút toán ghi nợ để tránh trừ hai lần. Nếu phí được trích cùng lệnh, phải tính cả phí/thuế bắt buộc vào số tiền cần có. Nếu phí thu riêng ở thời điểm khác, cần nêu rõ cách kiểm tra và thời điểm thu.

### 4.1. Ví dụ hai lệnh đều đủ điều kiện

Tài khoản có số dư sổ cái và số dư khả dụng là 50.000.000 đồng, không có khoản giữ hay thấu chi. Khách hàng xác nhận hai lệnh độc lập:

| Lệnh | Số tiền chuyển | Phí | Tổng tiền cần trích |
|---|---:|---:|---:|
| A | 20.000.000 VND | 5.000 VND | 20.005.000 VND |
| B | 15.000.000 VND | 5.000 VND | 15.005.000 VND |
| **Tổng** | **35.000.000 VND** | **10.000 VND** | **35.010.000 VND** |

Sau khi giữ/ghi nợ cả hai lệnh hợp lệ, số dư còn lại là 14.990.000 đồng. Mỗi lệnh có mã tham chiếu và bút toán riêng. Không gộp thành một lệnh 35.000.000 đồng vì phí, trạng thái và khả năng hoàn trả có thể khác nhau.

### 4.2. Ví dụ tổng hai lệnh vượt số dư

Tài khoản có số dư khả dụng 30.000.000 đồng. Hai lệnh độc lập lần lượt chuyển 18.000.000 đồng và 12.000.000 đồng; mỗi lệnh có phí 5.000 đồng. Tổng tiền cần trích là 30.010.000 đồng, vượt số dư 10.000 đồng.

Ngân hàng không được để cả hai lệnh cùng đọc số dư khả dụng ban đầu 30.000.000 đồng rồi cùng ghi nợ. Kết quả phụ thuộc quy tắc chấp nhận và thứ tự xử lý:

- Nếu lệnh A được giữ/ghi nợ trước, phần khả dụng còn lại là 11.995.000 đồng; lệnh B không đủ tiền và phải bị từ chối/chờ theo chính sách.
- Nếu lệnh B được xử lý trước, phần khả dụng còn lại là 17.995.000 đồng; lệnh A không đủ tiền.
- Nếu ngân hàng cho phép thấu chi và hạn mức còn đủ, cả hai có thể được chấp nhận theo điều kiện cấp tín dụng.

Không tự động chia nhỏ hoặc ghi nợ một phần của lệnh còn thiếu tiền trừ khi sản phẩm và khách hàng đã chấp thuận thanh toán một phần.

## 5. Giữ chỗ và thứ tự xử lý khi hai lệnh đến gần nhau

Hai lệnh độc lập có thể được gửi gần như đồng thời từ cùng một tài khoản qua cùng hoặc khác kênh. Ngân hàng cần xác định cách kiểm tra và dành riêng tiền để không sử dụng trùng một phần số dư.

### 5.1. Mô hình giữ chỗ khi tiếp nhận

Khi lệnh đủ điều kiện sơ bộ, ngân hàng giữ số tiền chuyển và phí dự kiến. Lệnh thứ hai phải kiểm tra số dư khả dụng sau khi đã trừ khoản giữ của lệnh thứ nhất. Khi ghi nợ, khoản giữ được tiêu thụ/tất toán tương ứng.

Ví dụ, số dư khả dụng 40.000.000 đồng. Lệnh A yêu cầu 25.000.000 đồng và phí 5.000 đồng; lệnh B yêu cầu 20.000.000 đồng và phí 5.000 đồng. Nếu A được giữ trước, khả dụng còn 14.995.000 đồng. B không đủ điều kiện; không được dựa vào số dư trước khi giữ để chấp nhận B.

### 5.2. Mô hình ghi nợ ngay khi chấp nhận

Nếu ngân hàng không giữ chỗ riêng mà ghi nợ ngay khi chấp nhận lệnh, lệnh thứ hai phải kiểm tra số dư sổ cái/khả dụng mới nhất sau bút toán thứ nhất. Không được kiểm tra cả hai trên cùng ảnh chụp số dư cũ.

### 5.3. Lệnh chờ phê duyệt

Nếu lệnh cần phê duyệt, sản phẩm phải quy định tiền được giữ khi lập lệnh, khi gửi duyệt hay chỉ khi người duyệt xác nhận. Nếu đã giữ tiền cho lệnh A, lệnh B phải tính khoản giữ đó. Nếu chưa giữ, ngân hàng phải kiểm tra lại số dư khi lệnh được phê duyệt và ngay trước khi ghi nợ.

Lệnh chờ duyệt không đồng nghĩa đã trích tiền. Nếu người duyệt từ chối hoặc lệnh hết hiệu lực, khoản giữ phải được giải phóng theo trạng thái cuối; không giải phóng nếu lệnh vẫn đang được xử lý ở hệ thống thanh toán.

## 6. Quyền phê duyệt và hạn mức tổng hợp

Hai lệnh độc lập cần được kiểm tra theo quyền và hạn mức áp dụng cho từng lệnh cũng như tổng hoạt động trên tài khoản. Một lệnh riêng lẻ nằm dưới ngưỡng duyệt không có nghĩa tổng nhiều lệnh trong ngày luôn nằm dưới giới hạn.

| Loại kiểm soát | Cách áp dụng cho hai lệnh |
|---|---|
| Quyền lập lệnh | Người dùng có quyền lập từng loại giao dịch, tài khoản nguồn và kênh tương ứng. |
| Quyền duyệt từng lệnh | Mỗi lệnh được duyệt theo số tiền, người thụ hưởng, loại giao dịch và ma trận phân quyền. |
| Nguyên tắc hai người kiểm soát | Người lập không tự duyệt nếu chính sách yêu cầu người khác phê duyệt; hai lệnh có thể cần cùng hoặc khác cấp duyệt. |
| Hạn mức mỗi giao dịch | So sánh số tiền từng lệnh với giới hạn theo lần. |
| Hạn mức ngày/kỳ | Cộng các lệnh đã thực hiện và các lệnh đang được tính vào hạn mức theo chính sách; không chỉ xét riêng lệnh hiện tại. |
| Hạn mức theo kênh | Cộng các lệnh qua Internet Banking, Mobile Banking, quầy, API hoặc kênh doanh nghiệp theo quy tắc. |
| Hạn mức người dùng/ủy quyền | Xác định tổng quyền được sử dụng bởi người lập/người duyệt trong kỳ. |
| Hạn mức ngoại tệ/quốc gia/người nhận | Áp dụng giới hạn theo đồng tiền, hành lang thanh toán, người nhận hoặc loại giao dịch. |
| Hạn mức thấu chi/tín dụng | Kiểm tra tổng sử dụng sau khi xét cả hai lệnh và các nghĩa vụ khác. |

Ví dụ, hạn mức chuyển mỗi lệnh là 20.000.000 đồng, hạn mức ngày là 30.000.000 đồng. Hai lệnh lần lượt 18.000.000 đồng và 15.000.000 đồng đều dưới hạn mức mỗi lần, nhưng tổng 33.000.000 đồng vượt hạn mức ngày. Ngân hàng phải áp dụng quy tắc tổng hợp đã công bố: lệnh vượt ngưỡng có thể bị từ chối, yêu cầu duyệt cấp cao hơn hoặc chờ sang kỳ tiếp theo. Không bỏ qua hạn mức ngày vì từng lệnh riêng lẻ hợp lệ.

Nếu chính sách yêu cầu phê duyệt dựa trên tổng giá trị của một nhóm giao dịch liên quan, cần xác định tiêu chí nhóm và khoảng thời gian tính. Không tự cộng mọi giao dịch không liên quan của khách hàng thành một giao dịch duy nhất; cũng không chia một nghĩa vụ thành nhiều lệnh nhỏ để né cấp phê duyệt.

## 7. Tác động đến số dư và bút toán

Mỗi lệnh độc lập có bút toán ghi nợ riêng. Nếu chuyển nội bộ, mỗi lệnh thường có bút toán ghi nợ tài khoản nguồn và ghi có tài khoản đích. Nếu chuyển liên ngân hàng, mỗi lệnh có bút toán ghi nợ khách hàng và liên kết với khoản thanh toán/đối ứng liên ngân hàng tương ứng.

| Sự kiện | Lệnh A | Lệnh B | Tác động tổng |
|---|---|---|---|
| Cả hai được giữ chỗ | Giữ số tiền A và phí A. | Giữ số tiền B và phí B. | Số dư sổ cái chưa đổi; số dư khả dụng giảm theo tổng giữ. |
| A được ghi nợ, B còn chờ | Ghi nợ số tiền A và phí A; tất toán giữ A. | Giữ B còn hiệu lực hoặc chưa giữ theo mô hình. | Số dư sổ cái giảm A; khả dụng tính theo B còn giữ. |
| Cả hai được ghi nợ | Ghi nợ A một lần. | Ghi nợ B một lần. | Số dư sổ cái giảm tổng A+B+phí theo quy tắc. |
| A thành công, B bị từ chối trước ghi nợ | Bút toán A giữ nguyên. | Giải phóng giữ B nếu có; không tạo bút toán hoàn nếu chưa ghi nợ. | Chỉ số tiền A và phí A làm giảm sổ cái. |
| A bị hoàn sau ghi nợ, B thành công | Ghi có hoàn A khi có căn cứ. | Bút toán B giữ nguyên. | Số dư phản ánh B và khoản hoàn thực nhận của A. |

Ví dụ, tài khoản có 50.000.000 đồng. Hai lệnh độc lập A và B lần lượt 20.000.000 đồng và 15.000.000 đồng, phí mỗi lệnh 5.000 đồng. Khi cả hai được ghi nợ:

```text
Số dư đầu kỳ                                      50.000.000 VND
Ghi nợ lệnh A                                    (20.005.000 VND)
Ghi nợ lệnh B                                    (15.005.000 VND)
Số dư sau hai lệnh                                14.990.000 VND
```

Sổ cái phải có hai giao dịch ghi nợ, mỗi giao dịch tham chiếu đúng lệnh A hoặc B. Không ghi một bút toán 35.010.000 đồng không có phân rã nếu điều đó làm mất khả năng tra soát, hoàn tiền hoặc đối chiếu phí từng lệnh.

## 8. Một lệnh thành công, lệnh còn lại thất bại

Hai lệnh độc lập có vòng đời riêng. Việc một lệnh thất bại không tự động làm lệnh kia thất bại, trừ khi có điều kiện nhóm/lô hoặc chỉ thị khách hàng quy định thực hiện toàn bộ hoặc không thực hiện gì.

| Kết quả | Xử lý nghiệp vụ |
|---|---|
| A thành công, B thành công | Ghi nhận hai khoản ghi nợ và hai kết quả thanh toán riêng. |
| A thành công, B bị từ chối trước ghi nợ | Giữ kết quả A; giải phóng khoản giữ B nếu có; không hoàn tiền A. |
| A bị từ chối trước ghi nợ, B thành công | Không tạo bút toán hoàn cho A; B tiếp tục độc lập. |
| A đã ghi nợ rồi bị trả lại, B thành công | Theo dõi hoàn trả A; ghi có lại khi có căn cứ tiền hoàn; B không bị đảo. |
| A chưa rõ kết quả, B đã thành công | Giữ A ở trạng thái chờ tra soát; không gửi lại A hoặc đảo B chỉ vì A chưa rõ. |
| A và B thuộc một lô có chế độ all-or-none | Áp dụng quy tắc lô đã thỏa thuận; nếu một dòng không hợp lệ, xử lý toàn lô theo điều khoản và phản hồi rõ từng dòng. |

Nếu khách hàng gửi hai lệnh độc lập nhưng muốn cả hai chỉ được thực hiện khi cùng thành công, điều kiện phụ thuộc này phải được thể hiện trong chỉ thị/lô và được ngân hàng hỗ trợ. Không tự suy luận chế độ all-or-none chỉ vì hai lệnh được lập gần nhau hoặc cùng một người lập.

## 9. Chuyển nội bộ, liên ngân hàng và lệnh theo lô

### 9.1. Hai lệnh chuyển nội bộ

Ngân hàng kiểm soát cả tài khoản nguồn và tài khoản đích. Mỗi lệnh được ghi nợ nguồn và ghi có đích theo mã giao dịch riêng. Nếu tài khoản đích bị hạn chế nhận tiền, chỉ lệnh liên quan bị xử lý ngoại lệ; lệnh còn lại vẫn theo trạng thái riêng trừ khi khách hàng đã lập một lô có điều kiện chung.

### 9.2. Hai lệnh chuyển liên ngân hàng

Mỗi lệnh có tham chiếu thanh toán riêng và có thể được xử lý qua các ngân hàng trung gian khác nhau. Ngân hàng nguồn phải theo dõi riêng việc ghi nợ, gửi thông điệp, quyết toán, ghi có người thụ hưởng, từ chối và hoàn trả. Hai lệnh có cùng ngân hàng nhận không có nghĩa chúng có cùng trạng thái hoặc cùng phí.

### 9.3. Hai dòng trong một lệnh chuyển theo lô

Một tệp/lô thanh toán có thể chứa nhiều dòng chuyển tiền. Cần phân biệt mã lô với mã từng dòng. Mỗi dòng có người nhận, số tiền, phí và trạng thái riêng; kết quả cấp lô có thể là đã nhận tệp, trong khi từng dòng vẫn có thể bị từ chối hoặc chờ. Nếu ngân hàng hỗ trợ xử lý một phần lô, phải thông báo rõ dòng nào thành công/thất bại và tổng số tiền thực trích.

Không coi việc gửi lại toàn bộ tệp là hai lệnh hợp lệ. Phải dùng mã lô và mã dòng để nhận diện bản gửi lại, đồng thời bảo đảm dòng đã xử lý không bị ghi nợ lần hai.

## 10. Lệnh định kỳ và hai lần thanh toán theo lịch

Hai khoản chuyển định kỳ từ cùng tài khoản có thể là hai nghĩa vụ độc lập, ví dụ trả tiền thuê và trả học phí vào cùng ngày. Mỗi lịch cần có mã ủy quyền/lịch, ngày thực hiện, số tiền, người thụ hưởng và quy tắc thu riêng.

Nếu cùng một lịch định kỳ đến ngày thực hiện và kênh gửi lại lệnh do timeout, đây là retry của kỳ đó. Nếu khách hàng có hai lịch riêng hoặc chủ động tạo một lệnh ngoài lịch, đây có thể là hai ý định độc lập. Ngân hàng phải tránh:

- Thu hai lần cho cùng một kỳ do lệnh định kỳ được gửi lại.
- Gộp hai lịch riêng chỉ vì cùng người nhận và số tiền.
- Bỏ qua hạn mức ngày khi hai lịch cùng thực hiện.
- Giữ tiền cho kỳ sau khi kỳ hiện tại đã bị từ chối nếu điều khoản không cho phép.

Nếu lịch A thành công còn lịch B không đủ tiền, trạng thái và thông báo phải riêng cho từng lịch. Việc thu lại kỳ B (nếu được phép) không được tạo giao dịch thứ hai cho lịch A.

## 11. Phân biệt idempotency của một lệnh với tính độc lập của hai lệnh

Trong nghiệp vụ, idempotency bảo đảm một yêu cầu được gửi lại nhiều lần không tạo thêm tác động tài chính. Điều này áp dụng trong phạm vi một ý định/lệnh gốc. Hai lệnh hợp lệ cần có định danh nghiệp vụ riêng, vì mỗi lệnh đại diện cho một nghĩa vụ thanh toán riêng.

| Trường hợp | Cách nhận diện nghiệp vụ | Kết quả cần bảo đảm |
|---|---|---|
| Một lệnh được gửi lại cùng mã yêu cầu | Cùng mã lệnh gốc và cùng nội dung đã xác nhận. | Một lần giữ/ghi nợ/thu phí/chuyển tiền; các lần gửi lại nhận kết quả gốc. |
| Hai lệnh độc lập, hai mã khác nhau và hai xác nhận | Hai bằng chứng ý định riêng. | Hai giao dịch tài chính độc lập nếu mỗi lệnh hợp lệ. |
| Hai mã khác nhau nhưng chỉ có một xác nhận | Có thể là lỗi tạo lệnh hoặc một ý định bị nhân đôi. | Tra cứu lịch sử và xác minh; không mặc định ghi nợ cả hai. |
| Cùng mã nhưng nội dung khác | Mã lệnh gốc bị tái sử dụng hoặc yêu cầu bị thay đổi sai. | Từ chối xung đột; không coi nội dung mới là lệnh thứ hai. |
| Mã lệnh mới sau khi lệnh cũ chưa rõ kết quả | Chưa chứng minh được ý định thứ hai. | Cảnh báo và tra cứu lệnh cũ; xác nhận khách hàng trước khi cho thực hiện lệnh mới nếu có nguy cơ chuyển trùng. |

Mã yêu cầu duy nhất phải gắn với nội dung đã xác nhận. Nếu khách hàng sửa số tiền hoặc người nhận, cần tạo phiên bản/chỉ thị sửa theo quy trình; không dùng cùng mã để tạo một giao dịch có nội dung tài chính khác. Nếu khách hàng thực sự muốn chuyển thêm một khoản nữa, tạo lệnh mới với mã riêng và bằng chứng xác nhận riêng.

## 12. Giao dịch chưa rõ kết quả và timeout

Timeout chỉ cho biết kênh chưa nhận được phản hồi trong thời gian chờ; nó không chứng minh lệnh chưa được xử lý. Khi hai lệnh độc lập cùng tài khoản, phải tra cứu từng mã lệnh riêng.

| Trạng thái tra cứu | Lệnh A | Lệnh B | Cách xử lý |
|---|---|---|---|
| Cả hai chưa được tiếp nhận | Không có hồ sơ/bút toán. | Không có hồ sơ/bút toán. | Có thể tiếp nhận từng lệnh theo mã đã cấp; không tạo nhiều mã cho cùng một ý định. |
| A đã ghi nợ, B chưa được tiếp nhận | A có bút toán. | Chưa có bút toán. | Trả trạng thái A; xử lý B như lệnh độc lập đã xác nhận, kiểm tra số dư còn lại. |
| A chưa rõ, B đã ghi nợ | A đang tra soát. | B có bút toán. | Không gửi lại A; không hoàn hoặc đảo B do trạng thái A chưa rõ. |
| Cả hai đã ghi nợ | Hai bút toán riêng. | Hai bút toán riêng. | Đối chiếu mỗi bút toán với đúng lệnh và trạng thái thanh toán. |
| A bị từ chối trước ghi nợ, B thành công | Không có ghi nợ A; có thể đã giải phóng giữ. | B hoàn tất. | Thông báo kết quả riêng; không tạo bút toán hoàn A. |
| A bị trả lại sau ghi nợ, B đang xử lý | Theo dõi khoản hoàn A. | B tiếp tục trạng thái riêng. | Chỉ ghi có hoàn A khi có căn cứ; không ảnh hưởng B. |

Khi khách hàng báo không biết lệnh nào đã thực hiện, ngân hàng cần tra cứu cả hai mã, số tiền, thời điểm, tài khoản nguồn, tham chiếu liên ngân hàng và bút toán. Không chỉ tra theo số tiền hoặc người nhận vì có thể tìm nhầm giao dịch khác.

## 13. Tải cao và bảo đảm tính đúng số dư

Tải cao làm tăng khả năng hai lệnh độc lập được tiếp nhận gần như đồng thời, nhất là khi một tài khoản được sử dụng từ nhiều kênh hoặc nhiều người dùng doanh nghiệp. Yêu cầu nghiệp vụ cần bảo đảm tính đúng của số dư và trạng thái từng lệnh, đồng thời đặt mục tiêu độ trễ phù hợp.

Các nguyên tắc cần có:

- Số dư khả dụng phải phản ánh các khoản giữ và bút toán đã được chấp nhận trước lệnh tiếp theo.
- Hai lệnh độc lập không được cùng sử dụng một phần số dư chưa được dành riêng.
- Nếu ngân hàng dùng giữ chỗ, mỗi lệnh có khoản giữ riêng; tổng giữ không vượt số dư và hạn mức cho phép.
- Khi chuyển giữ chỗ thành ghi nợ, không tiếp tục trừ khoản giữ đó lần thứ hai.
- Gửi lại cùng lệnh chỉ tra cứu/cập nhật kết quả của lệnh gốc; không làm tăng tổng khoản giữ hoặc tổng ghi nợ.
- Hai lệnh độc lập phải được giữ riêng trạng thái; một lệnh thất bại không tự đảo lệnh kia.
- Hạn mức ngày và hạn mức theo người dùng phải tính trên các lệnh đã thực hiện/đang giữ theo chính sách, kể cả lệnh qua nhiều kênh.
- Mục tiêu p95/p99 cần quy định riêng cho tiếp nhận, kiểm tra số dư, giữ chỗ, ghi nợ và cập nhật trạng thái.
- Nếu một lệnh chưa rõ kết quả, không giả định thất bại để gửi lệnh thay thế; tra cứu theo mã gốc và đối soát.

Ví dụ, tài khoản có 100.000.000 đồng khả dụng. Hai lệnh độc lập 60.000.000 đồng và 50.000.000 đồng đến đồng thời. Nếu cả hai cùng kiểm tra số dư cũ mà không dành riêng tiền, tổng 110.000.000 đồng có thể bị chấp nhận vượt số dư. Kết quả hợp lệ phải chỉ chấp nhận/giữ được trong giới hạn 100.000.000 đồng cộng hạn mức được phép; lệnh còn lại phải chờ hoặc từ chối theo thứ tự và chính sách đã công bố.

## 14. Đối soát cuối ngày

Đối soát cần xác nhận từng lệnh độc lập đã tạo đúng một lần tác động tài chính và tổng biến động tài khoản khớp các lệnh được xác nhận. Tối thiểu cần đối chiếu:

1. Mã lệnh, mã yêu cầu kênh và bằng chứng xác nhận của từng ý định.
2. Số tiền, đồng tiền, người thụ hưởng, phí và ngày giá trị của từng lệnh.
3. Số dư đầu kỳ, khoản giữ, số dư khả dụng và số dư sổ cái theo thứ tự xử lý.
4. Hạn mức mỗi lần, hạn mức ngày/kỳ, hạn mức kênh và quyền phê duyệt.
5. Bút toán ghi nợ từng lệnh và bút toán phí riêng nếu có.
6. Tham chiếu hệ thống thanh toán, trạng thái quyết toán/ghi có và kết quả hoàn trả.
7. Các lần gửi lại cùng mã được liên kết với đúng lệnh gốc, không có bút toán lặp.
8. Hai lệnh độc lập không bị gộp hoặc bỏ sót; mỗi lệnh có trạng thái và kết quả riêng.
9. Khoản giữ đã được tiêu thụ/giải phóng đúng sau ghi nợ, từ chối hoặc hủy.
10. Giao dịch chưa rõ kết quả được đưa vào danh sách tra soát, không tự kết luận thành công/thất bại.

Các sai lệch cần phát hiện gồm: một mã lệnh có hai bút toán ghi nợ; hai lệnh độc lập nhưng chỉ một lệnh có bút toán; tổng ghi nợ vượt số dư/hạn mức; khoản giữ bị trừ thêm sau khi ghi nợ; phí bị thu hai lần do retry; một lệnh bị từ chối nhưng vẫn làm giảm sổ cái; hoặc một lệnh chưa rõ kết quả bị gửi lại bằng mã mới và cùng được thanh toán.

Nếu phát hiện ghi nợ trùng hoặc sai, xử lý bằng bút toán đảo/hoàn có phê duyệt và tham chiếu lệnh gốc. Nếu phát hiện bỏ sót một lệnh hợp lệ, xác minh bằng chứng xác nhận và trạng thái trước khi tiếp tục thực hiện; không tự tạo lại lệnh chỉ từ dòng sao kê chưa rõ.

## 15. Ngoại lệ nghiệp vụ

| Ngoại lệ | Kiểm tra nghiệp vụ | Kết quả cần bảo đảm |
|---|---|---|
| Hai lệnh độc lập cùng số tiền/người nhận | Hai mã lệnh và hai bằng chứng xác nhận. | Xử lý riêng nếu cả hai hợp lệ; không tự gộp. |
| Hai mã khác nhau nhưng một lần xác nhận | Lịch sử kênh, người lập và dấu thời gian. | Xác minh khả năng tạo trùng; không ghi nợ cả hai theo mặc định. |
| Hai lệnh đồng thời vượt số dư | Số dư khả dụng, khoản giữ, phí và thứ tự chấp nhận. | Chỉ chấp nhận tổng trong khả năng sử dụng/hạn mức; từ chối hoặc chờ phần vượt. |
| Hai lệnh vượt hạn mức ngày nhưng từng lệnh dưới hạn mức lần | Tổng giao dịch trong ngày và quy tắc cộng dồn. | Áp dụng giới hạn ngày hoặc cấp phê duyệt bổ sung theo chính sách. |
| Lệnh A thành công, lệnh B bị từ chối | Trạng thái và bút toán riêng của từng lệnh. | Giữ kết quả A; giải phóng/hoàn B theo việc B đã ghi nợ hay chưa. |
| Một lệnh bị gửi lại sau timeout | Mã lệnh gốc, tham chiếu và bút toán. | Trả trạng thái gốc; không giữ/ghi nợ/thu phí lần hai. |
| Cùng mã lệnh nhưng nội dung khác | Nội dung đã xác nhận và phiên bản lệnh. | Từ chối xung đột; không ghi đè giao dịch gốc. |
| Hai kênh gửi hai lệnh cùng lúc | Mã lệnh, người dùng, xác nhận và số dư mới nhất. | Đánh giá độc lập, kiểm tra số dư tổng hợp và hạn mức dùng chung. |
| Tài khoản tổ chức có nhiều người lập | Ma trận phân quyền, hạn mức người dùng và nguyên tắc đồng duyệt. | Mỗi lệnh đáp ứng đúng quyền; tổng sử dụng hạn mức được cộng theo chính sách. |
| Một lệnh bị trả lại sau ghi nợ, lệnh kia thành công | Bút toán và khoản hoàn của lệnh bị trả. | Chỉ hoàn lệnh bị trả; không đảo lệnh đã thành công. |
| Lệnh chờ duyệt hết hạn | Thời hạn phê duyệt, trạng thái giữ và chính sách. | Giải phóng khoản giữ khi lệnh kết thúc hợp lệ; không thực hiện bằng phê duyệt hết hạn. |
| Hai dòng lệnh trong một tệp được gửi lại | Mã lô, mã dòng và kết quả từng dòng. | Dòng đã xử lý không ghi nợ lần hai; dòng chưa xử lý tiếp tục theo quy tắc. |
| Một lệnh chưa rõ kết quả, khách hàng tạo lệnh mới | Trạng thái gốc và xác nhận ý định mới. | Cảnh báo nguy cơ trùng, tra soát và xác minh trước khi tiếp tục. |

## 16. Ví dụ nghiệp vụ tổng hợp

### Ví dụ A: Hai lệnh hợp lệ, cùng người nhận, đủ số dư

Tài khoản có số dư khả dụng 80.000.000 đồng. Khách hàng xác nhận riêng hai lệnh đến cùng một nhà cung cấp: lệnh A 25.000.000 đồng cho hóa đơn 001, lệnh B 30.000.000 đồng cho hóa đơn 002. Phí mỗi lệnh là 5.000 đồng.

Ngân hàng tạo hai hồ sơ, kiểm tra tổng nhu cầu 55.010.000 đồng, kiểm tra hạn mức ngày và quyền phê duyệt. Nếu cả hai hợp lệ, ghi nợ riêng 25.005.000 đồng và 30.005.000 đồng. Số dư còn 24.990.000 đồng. Nếu một lệnh bị từ chối ở phía nhận sau ghi nợ, chỉ lệnh đó đi vào quy trình hoàn trả; lệnh còn lại vẫn có kết quả riêng.

### Ví dụ B: Hai lệnh hợp lệ nhưng tổng vượt số dư

Tài khoản có số dư khả dụng 30.000.000 đồng. Khách hàng xác nhận hai lệnh độc lập, mỗi lệnh cần trích 15.005.000 đồng gồm phí. Tổng nhu cầu 30.010.000 đồng.

Nếu ngân hàng giữ lệnh A trước, số dư khả dụng còn 14.995.000 đồng; lệnh B không đủ tiền. Ngân hàng phải từ chối hoặc để B chờ theo chính sách, đồng thời thông báo rõ lệnh A và B có kết quả khác nhau. Không ghi nợ cả hai rồi tạo số dư âm 10.000 đồng ngoài hạn mức.

### Ví dụ C: Một lệnh được gửi lại nhưng lệnh còn lại là độc lập

Khách hàng tạo lệnh A 10.000.000 đồng và lệnh B 8.000.000 đồng với hai mã riêng, xác nhận riêng. Lệnh A đã ghi nợ nhưng ứng dụng timeout nên A được gửi lại cùng mã. Lệnh B được gửi lần đầu sau đó.

Ngân hàng trả trạng thái cũ cho lần gửi lại A và không ghi nợ A lần nữa. B được đánh giá như lệnh độc lập, kiểm tra số dư còn lại sau khi A đã ghi nợ/giữ. Nếu đủ điều kiện, B được ghi nợ một lần. Tổng tác động là A 10 triệu và B 8 triệu cộng phí, không phải A 20 triệu và B 8 triệu.

### Ví dụ D: Tài khoản doanh nghiệp cần hai cấp phê duyệt

Doanh nghiệp có hai lệnh thanh toán nhà cung cấp được hai nhân viên lập riêng. Chính sách yêu cầu người lập khác người duyệt và hạn mức ngày được tính tổng. Dù mỗi lệnh dưới ngưỡng phê duyệt cấp cao, tổng hai lệnh có thể vượt hạn mức ngày. Ngân hàng phải kiểm tra quyền và tổng hạn mức trước khi thực hiện; không cho một người lập tự duyệt cả hai nếu ma trận quyền không cho phép.

## 17. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận ngân hàng xử lý đúng hai lệnh hợp lệ cùng chuyển tiền từ một tài khoản. Hạn mức, mức phí, thứ tự ưu tiên và cấp phê duyệt cụ thể phải lấy từ hợp đồng và chính sách có hiệu lực.

| Mã | Điều kiện kiểm tra | Kết quả được chấp nhận |
|---|---|---|
| AC-01 | Hai lệnh có hai mã riêng và hai bằng chứng xác nhận độc lập. | Tạo hai hồ sơ và xử lý riêng; không tự gộp vì cùng tài khoản/người nhận/số tiền. |
| AC-02 | Hai lệnh có cùng người nhận và cùng số tiền nhưng nội dung/ý định riêng. | Cả hai được đánh giá độc lập; ghi nhận cả hai nếu đủ điều kiện. |
| AC-03 | Hai mã lệnh khác nhau nhưng chỉ có một bằng chứng xác nhận. | Phát hiện khả năng tạo trùng; yêu cầu xác minh trước khi ghi nợ cả hai. |
| AC-04 | Cùng một lệnh được gửi lại với cùng mã và nội dung. | Chỉ một lần giữ, ghi nợ, thu phí và gửi thanh toán; lần gửi lại nhận kết quả gốc. |
| AC-05 | Cùng mã lệnh được gửi lại với nội dung/số tiền khác. | Từ chối xung đột; không ghi đè lệnh gốc. |
| AC-06 | Hai lệnh đến đồng thời, tổng tiền và phí nằm trong số dư khả dụng. | Cả hai có thể được giữ/ghi nợ riêng; số dư sau xử lý khớp tổng tác động. |
| AC-07 | Hai lệnh đến đồng thời, tổng tiền và phí vượt số dư khả dụng. | Không chấp nhận cả hai dựa trên cùng số dư cũ; xử lý theo thứ tự/chính sách và không vượt khả năng sử dụng. |
| AC-08 | Lệnh A đã giữ tiền, lệnh B tiếp tục đến. | B kiểm tra số dư sau khi trừ khoản giữ A; không dùng lại phần tiền đã dành riêng. |
| AC-09 | Lệnh A đã ghi nợ, khoản giữ A vẫn còn trong bản ghi. | Số dư khả dụng không trừ A lần thứ hai; khoản giữ được tiêu thụ/tất toán đúng. |
| AC-10 | Phí được thu cùng từng lệnh. | Số dư được kiểm tra đủ tiền chuyển và phí; phí ghi nhận riêng theo từng lệnh. |
| AC-11 | Hai lệnh độc lập nhưng tổng vượt hạn mức ngày. | Áp dụng đúng hạn mức tổng hợp; yêu cầu duyệt bổ sung hoặc từ chối theo chính sách. |
| AC-12 | Mỗi lệnh dưới hạn mức mỗi lần nhưng tổng vượt hạn mức ngày. | Không bỏ qua hạn mức ngày chỉ vì từng lệnh riêng lẻ hợp lệ. |
| AC-13 | Tài khoản tổ chức yêu cầu người lập và người duyệt khác nhau. | Mỗi lệnh có đủ phê duyệt theo đúng ma trận quyền; lưu người và thời điểm. |
| AC-14 | Hai lệnh độc lập có một lệnh thành công, một lệnh bị từ chối trước ghi nợ. | Giữ kết quả lệnh thành công; giải phóng khoản giữ lệnh bị từ chối, không tạo bút toán hoàn giả. |
| AC-15 | Một lệnh bị trả lại sau ghi nợ, lệnh kia thành công. | Chỉ ghi có hoàn cho lệnh bị trả khi có căn cứ; không đảo lệnh thành công. |
| AC-16 | Một lệnh chưa rõ kết quả, khách hàng gửi lại cùng mã. | Tra cứu lệnh gốc; không ghi nợ hoặc gửi thanh toán lần hai. |
| AC-17 | Hai lệnh độc lập qua hai kênh khác nhau trên cùng tài khoản. | Cùng kiểm tra số dư, khoản giữ và hạn mức dùng chung; mỗi lệnh có trạng thái riêng. |
| AC-18 | Tải cao với nhiều lệnh đồng thời từ một tài khoản. | Độ trễ p95/p99 đạt mục tiêu; không dùng trùng số dư, không vượt hạn mức và không ghi nợ trùng. |
| AC-19 | Đối soát cuối ngày hai lệnh và các lần gửi lại. | Mỗi lệnh độc lập có đúng bút toán/trạng thái; retry liên kết lệnh gốc; tổng số dư khớp. |
| AC-20 | Một lệnh chưa rõ kết quả tại thời điểm chốt ngày. | Được đưa vào danh sách tra soát; không tự đánh dấu thất bại, hoàn tiền hoặc gửi mã mới khi chưa có căn cứ. |

Hai lệnh hợp lệ cùng chuyển tiền từ một tài khoản phải được ghi nhận như hai ý định thanh toán riêng: mỗi lệnh có bằng chứng xác nhận, quyền phê duyệt, kiểm tra số dư/hạn mức, khoản giữ, bút toán và trạng thái riêng. Ngân hàng chỉ được trích cả hai khi tổng nghĩa vụ nằm trong số dư khả dụng và hạn mức được phép. Gửi lại cùng một lệnh chỉ trả kết quả của lệnh gốc; không tạo tác động tài chính lần thứ hai. Đối soát cuối ngày phải chứng minh được từng khoản ghi nợ thuộc đúng lệnh và tổng biến động tài khoản khớp các lệnh đã thực hiện.
