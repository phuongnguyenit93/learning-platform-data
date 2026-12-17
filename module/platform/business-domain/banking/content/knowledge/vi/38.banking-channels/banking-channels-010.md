# Thực hành giải thích cùng một giao dịch trên quầy, ứng dụng và sao kê

Một giao dịch ngân hàng có thể được khởi tạo tại quầy, theo dõi trên ứng dụng và xuất hiện trên sao kê sau khi ghi sổ. Khách hàng nhìn thấy ba màn hình hoặc ba chứng từ khác nhau, nhưng ngân hàng phải nhận diện được đó là cùng một yêu cầu và cùng một lần tác động tài chính. Phiếu giao dịch tại quầy, thông báo trên ứng dụng và dòng sao kê có mục đích khác nhau; chúng không tự tạo thành ba giao dịch.

Để giải thích nhất quán, phải truy vết từ yêu cầu ban đầu đến mã giao dịch lõi, trạng thái xử lý, bút toán, số dư và kết quả thanh toán. Cần phân biệt thời điểm khách hàng gửi yêu cầu, thời điểm ngân hàng tiếp nhận, thời điểm giữ tiền, thời điểm ghi sổ, ngày giá trị và thời điểm ngân hàng nhận/chi tiền qua hệ thống thanh toán.

Bài dùng một lệnh chuyển khoản liên ngân hàng làm ví dụ xuyên suốt. Các con số, phí, trạng thái và cách hiển thị là giả định minh họa; quy tắc thực tế phụ thuộc sản phẩm, kênh, hợp đồng và chính sách của ngân hàng.

## 1. Ba góc nhìn của cùng một giao dịch

Quầy giao dịch, ứng dụng và sao kê phục vụ các giai đoạn khác nhau:

| Góc nhìn | Vai trò | Thông tin khách hàng thường thấy | Điều không thể tự kết luận |
|---|---|---|---|
| Quầy giao dịch | Tiếp nhận yêu cầu, xác minh khách hàng, kiểm tra chứng từ, nhập lệnh và cấp biên nhận | Phiếu giao dịch, mã tham chiếu, số tiền, người thụ hưởng, trạng thái tiếp nhận | Có thể chưa chứng minh tiền đã được ghi sổ hoặc người thụ hưởng đã nhận |
| Ứng dụng ngân hàng | Khởi tạo giao dịch hoặc xem trạng thái/số dư từ xa | Lịch sử giao dịch, thông báo, trạng thái đang xử lý/thành công/thất bại | Thông báo đẩy hoặc màn hình cache không tự chứng minh đã có bút toán cuối |
| Sao kê | Thể hiện các khoản ghi Nợ/Có đã được ghi nhận trong kỳ theo quy tắc sao kê | Ngày hạch toán/giá trị, diễn giải, số tiền, số dư sau giao dịch, mã tham chiếu | Không nhất thiết hiển thị mọi lệnh đang chờ hoặc toàn bộ bước xử lý thanh toán |

Sao kê là cách trình bày lịch sử tài khoản; bản thân việc tạo hoặc tải sao kê không phải giao dịch tiền. Phiếu quầy và thông báo ứng dụng cũng là bằng chứng/hiển thị trạng thái, không phải bút toán thứ hai.

### Phân biệt kênh khởi tạo và kênh tra cứu

Một giao dịch có thể được khởi tạo tại quầy nhưng khách hàng xem trên ứng dụng. Khách hàng cũng có thể khởi tạo trên ứng dụng rồi đến quầy yêu cầu nhân viên tra cứu. Việc đổi kênh xem không làm phát sinh giao dịch mới.

Nhân viên quầy có thể được phép tra cứu, giải thích hoặc tiếp nhận yêu cầu tra soát đối với giao dịch do ứng dụng khởi tạo. Quyền sửa, hủy hoặc hoàn giao dịch phải theo trạng thái và phân quyền; không phải mọi giao dịch nhìn thấy trên quầy đều có thể chỉnh sửa.

## 2. Mã tham chiếu để nhận diện cùng một giao dịch

Một giao dịch có thể có nhiều mã do các hệ thống và kênh khác nhau cấp. Cần duy trì quan hệ giữa các mã để nhân viên quầy, ứng dụng, trung tâm thanh toán và bộ phận đối soát cùng tra cứu được.

| Mã | Nơi phát sinh | Mục đích |
|---|---|---|
| Mã yêu cầu phía kênh | Quầy hoặc ứng dụng | Nhận diện yêu cầu khách hàng gửi |
| Mã giao dịch ngân hàng lõi | Core banking | Nhận diện sự kiện ghi nhận trên tài khoản |
| Mã lệnh thanh toán | Hệ thống thanh toán/chuyển tiền | Theo dõi lệnh gửi ra hoặc nhận vào |
| Mã tham chiếu liên ngân hàng | Hệ thống thanh toán/đối tác | Tra soát với ngân hàng khác hoặc đơn vị thanh toán |
| Mã bút toán | Sổ cái/hệ thống kế toán | Liên kết dòng ghi Nợ/Có |
| Mã đảo/hoàn | Giao dịch điều chỉnh | Liên kết giao dịch gốc bị đảo hoặc hoàn |
| Mã biên nhận | Quầy | Khách hàng dùng để tra cứu chứng từ tiếp nhận |

Không yêu cầu mọi kênh hiển thị toàn bộ mã kỹ thuật. Tuy nhiên, hồ sơ nội bộ phải lưu ánh xạ từ mã biên nhận hoặc mã kênh đến mã giao dịch lõi, mã thanh toán và mã bút toán.

### Khóa đối chiếu tối thiểu

Khi tra cứu cùng một giao dịch, cần kết hợp:

- Mã tham chiếu giao dịch hoặc mã yêu cầu ban đầu.
- Mã khách hàng và tài khoản nguồn.
- Số tiền, đồng tiền và loại giao dịch.
- Tài khoản/ngân hàng thụ hưởng.
- Thời điểm tạo yêu cầu và kênh khởi tạo.
- Mã giao dịch lõi và mã thanh toán.
- Trạng thái hiện tại và lịch sử trạng thái.

Số tiền, người thụ hưởng và thời điểm gần nhau chỉ là dữ kiện hỗ trợ. Chúng không đủ để kết luận hai yêu cầu là một giao dịch vì khách hàng có thể chủ động chuyển hai lần cùng số tiền cho cùng người nhận.

## 3. Tình huống xuyên suốt: chuyển khoản tại quầy

Khách hàng có tài khoản thanh toán với số dư sổ cái đầu ngày 20.000.000 VND. Khách hàng đến quầy yêu cầu chuyển 5.000.000 VND đến tài khoản tại ngân hàng khác. Phí chuyển khoản theo biểu phí giả định là 3.000 VND và được thu từ tài khoản nguồn.

Thông tin giao dịch:

| Trường | Giá trị minh họa |
|---|---|
| Mã khách hàng | KH-2048 |
| Tài khoản nguồn | 0123-456789 |
| Ngân hàng thụ hưởng | Ngân hàng B |
| Tài khoản thụ hưởng | 9988-776655 |
| Số tiền chuyển | 5.000.000 VND |
| Phí | 3.000 VND |
| Tổng số tiền ghi Nợ tài khoản nguồn | 5.003.000 VND |
| Kênh khởi tạo | Quầy chi nhánh |
| Mã biên nhận | BR-260615-0081 |
| Mã giao dịch lõi | TX-784512 |
| Mã lệnh thanh toán | PMT-650091 |

Khách hàng nhận phiếu tại quầy. Sau đó khách hàng mở ứng dụng để kiểm tra và cuối ngày tải sao kê. Cả ba góc nhìn phải liên kết được với TX-784512 và PMT-650091.

### Ba lần khách hàng quan sát

| Thời điểm | Quầy | Ứng dụng | Sao kê |
|---|---|---|---|
| Sau khi quầy tiếp nhận | Biên nhận ghi “đã tiếp nhận/đang xử lý” | Lịch sử có thể chưa hiển thị hoặc hiển thị “đang xử lý” | Chưa có dòng ghi sổ nếu chưa hạch toán |
| Ngân hàng giữ tiền/chờ thanh toán | Nhân viên tra cứu thấy lệnh đang chờ | Có thể hiển thị khoản giữ chỗ hoặc trạng thái chờ | Có thể không hiển thị; một số ngân hàng hiển thị mục chờ riêng |
| Khi ghi Nợ tài khoản nguồn | Quầy tra cứu thấy đã ghi nhận | Hiển thị “đã ghi Nợ/đang hoàn tất” hoặc “thành công” theo định nghĩa kênh | Có dòng Nợ 5.000.000 VND và dòng phí 3.000 VND, hoặc một dòng tổng hợp 5.003.000 VND |
| Khi ngân hàng nhận xác nhận thanh toán cuối | Nhân viên có thể tra cứu kết quả cuối | Trạng thái được cập nhật cuối cùng | Dòng ghi Nợ vẫn là một giao dịch; không tạo dòng Nợ thứ hai |

Trạng thái “thành công” phải được định nghĩa theo từng sản phẩm: có ngân hàng chỉ dùng khi đã ghi Nợ thành công, có ngân hàng dùng khi lệnh đã gửi thành công sang hệ thống thanh toán, và có ngân hàng chỉ xác nhận khi nhận kết quả cuối từ ngân hàng thụ hưởng. Nội dung trên quầy và ứng dụng phải nói rõ mức độ hoàn tất để tránh khách hàng hiểu nhầm.

## 4. Trạng thái giao dịch và ý nghĩa từng trạng thái

Tên trạng thái có thể khác giữa ngân hàng, nhưng cần phân biệt các sự kiện nghiệp vụ:

| Trạng thái tham khảo | Ý nghĩa | Tác động tài khoản |
|---|---|---|
| Nháp/đang nhập | Chưa gửi yêu cầu chính thức | Không thay đổi số dư |
| Đã tiếp nhận | Ngân hàng nhận yêu cầu và cấp mã tham chiếu | Chưa chắc có bút toán |
| Đang xác thực/phê duyệt | Đang kiểm tra khách hàng, chứng từ, hạn mức hoặc cấp duyệt | Chưa ghi sổ nếu chưa qua bước ghi nhận |
| Đã giữ chỗ | Một khoản tiền được dành cho giao dịch | Số dư khả dụng giảm; số dư sổ cái có thể chưa đổi |
| Đã gửi thanh toán | Lệnh đã được gửi đến hệ thống/đối tác | Tùy quy trình, tiền có thể đã ghi Nợ hoặc vẫn đang chờ |
| Đã ghi sổ | Bút toán tài khoản đã được ghi nhận | Số dư sổ cái thay đổi |
| Đã quyết toán/xác nhận cuối | Có kết quả thanh toán theo quy tắc kênh | Hoàn tất trạng thái thanh toán tương ứng |
| Bị từ chối | Không đáp ứng điều kiện hoặc bị đối tác từ chối | Giải phóng giữ chỗ/đảo bút toán nếu đã ghi |
| Đang tra soát | Kết quả chưa rõ hoặc có khiếu nại | Không tự kết luận thành công/thất bại |
| Đã trả lại/đảo | Giao dịch gốc bị trả lại hoặc có bút toán đảo hợp lệ | Có biến động bù trừ riêng, liên kết giao dịch gốc |

Không gộp “đã tiếp nhận”, “đã gửi”, “đã ghi sổ” và “đã quyết toán” thành một trạng thái chung nếu chúng có tác động khác nhau đến số dư và quyền xử lý.

## 5. Số dư sổ cái và số dư khả dụng khi giao dịch đi qua các kênh

Khách hàng có thể thấy số dư khác nhau giữa biên nhận, ứng dụng và sao kê vì mỗi nơi hiển thị một chỉ tiêu hoặc một thời điểm chốt khác nhau.

- **Số dư sổ cái (ledger/book balance):** số dư đã được ghi nhận trên tài khoản theo các bút toán đã hạch toán.
- **Số dư khả dụng (available balance):** số tiền có thể sử dụng sau khi xét các khoản giữ chỗ, phong tỏa, hạn chế, hạn mức thấu chi và quy tắc sản phẩm.
- **Khoản giữ chỗ (hold):** số tiền dành cho một giao dịch đang chờ, chưa nhất thiết là bút toán ghi sổ.
- **Số dư sao kê:** số dư tại thời điểm chốt sao kê, sau khi áp dụng các giao dịch thuộc phạm vi kỳ và quy tắc ngày giá trị/hạch toán.

### Ví dụ số dư trước và sau chuyển khoản

Số dư sổ cái đầu ngày là 20.000.000 VND. Ngân hàng giữ chỗ 5.003.000 VND để bảo đảm số tiền chuyển và phí.

| Giai đoạn | Số dư sổ cái | Khoản giữ chỗ | Số dư khả dụng |
|---|---:|---:|---:|
| Trước yêu cầu | 20.000.000 | 0 | 20.000.000 |
| Đã giữ chỗ, chưa ghi sổ | 20.000.000 | 5.003.000 | 14.997.000 |
| Đã ghi Nợ 5.000.000 và phí 3.000 | 14.997.000 | 0 | 14.997.000 |

Nếu sản phẩm không giữ chỗ mà ghi Nợ ngay, số dư sổ cái và số dư khả dụng cùng giảm khi bút toán được ghi. Không phải mọi kênh đều dùng cơ chế hold.

### Không trừ tiền hai lần khi chuyển từ hold sang posting

Khi giao dịch chuyển từ “đã giữ chỗ” sang “đã ghi sổ”, hệ thống phải giải phóng khoản giữ chỗ tương ứng và ghi bút toán đúng một lần. Nếu vừa giữ nguyên hold vừa trừ tiền sổ cái mà không giải phóng hold, số dư khả dụng có thể giảm hai lần.

## 6. Giao dịch nội bộ và liên ngân hàng

Thời điểm hiển thị trên các kênh phụ thuộc loại giao dịch và hệ thống thanh toán.

| Loại giao dịch | Tác động tại ngân hàng gửi | Tác động tại ngân hàng nhận |
|---|---|---|
| Chuyển khoản cùng ngân hàng | Ghi Nợ tài khoản nguồn và ghi Có tài khoản thụ hưởng theo cùng hệ thống, có thể trong cùng luồng xử lý | Ghi Có trên tài khoản thụ hưởng tại cùng ngân hàng |
| Chuyển khoản liên ngân hàng | Ghi nhận/giữ chỗ và gửi lệnh theo quy tắc thanh toán; có thể chờ clearing/settlement | Ghi Có khi ngân hàng nhận nhận được và xử lý hợp lệ |
| Chuyển tiền theo lô | Nhiều lệnh con có thể có trạng thái riêng dưới một lô | Không suy ra mọi lệnh con thành công chỉ từ trạng thái lô |
| Chuyển tiền định kỳ | Lệnh được tạo theo lịch; mỗi kỳ là một lần thực hiện | Mỗi lần thực hiện có mã giao dịch và kết quả riêng |

Không dùng trạng thái của ngân hàng gửi để kết luận tài khoản người thụ hưởng đã được ghi Có nếu chưa có xác nhận theo quy tắc thanh toán. Ngược lại, giao dịch có thể đã ghi Nợ nguồn nhưng phản hồi từ đối tác chưa về; khi đó phải tra soát thay vì gửi lệnh mới.

## 7. Bút toán của giao dịch chuyển khoản

Các tài khoản dưới đây minh họa bản chất kế toán. Mã tài khoản và thời điểm ghi nhận cụ thể phụ thuộc hệ thống tài khoản và quy trình thanh toán của ngân hàng.

### Chuyển khoản trong cùng ngân hàng

Khi chuyển 5.000.000 VND giữa hai tài khoản tiền gửi cùng ngân hàng:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi khách hàng – tài khoản nguồn | Nợ | 5.000.000 VND |
| Tiền gửi khách hàng – tài khoản thụ hưởng | Có | 5.000.000 VND |

Tổng nghĩa vụ tiền gửi của ngân hàng không đổi trước khi tính phí. Nếu thu phí 3.000 VND:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi khách hàng – tài khoản nguồn | Nợ | 3.000 VND |
| Thu nhập phí/phải thu phí | Có | 3.000 VND |

### Chuyển khoản liên ngân hàng

Khi ghi Nợ tài khoản khách hàng và tạo nghĩa vụ thanh toán liên ngân hàng:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi khách hàng – tài khoản nguồn | Nợ | 5.000.000 VND |
| Phải trả thanh toán liên ngân hàng/tài khoản clearing | Có | 5.000.000 VND |

Khi quyết toán qua tài khoản thanh toán tại ngân hàng khác/nostro, bút toán minh họa:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Phải trả thanh toán liên ngân hàng/tài khoản clearing | Nợ | 5.000.000 VND |
| Tiền gửi thanh toán tại ngân hàng khác/nostro | Có | 5.000.000 VND |

Phí 3.000 VND được hạch toán riêng hoặc gộp theo chính sách, nhưng phải truy được phần gốc chuyển và phần phí. Ngân hàng thụ hưởng ghi Có tài khoản người nhận khi đáp ứng điều kiện nhận tiền.

### Biên nhận và thông báo không tạo bút toán

Việc in phiếu tại quầy, gửi thông báo đẩy hoặc khách hàng tải sao kê không ghi Nợ/Có thêm lần nữa. Chỉ sự kiện tài chính được hạch toán mới làm thay đổi số dư sổ cái.

## 8. Cùng một giao dịch xuất hiện trên sao kê như thế nào?

Sao kê tài khoản nguồn phải cho biết giao dịch chuyển tiền và phí theo cách trình bày của ngân hàng. Một số ngân hàng hiển thị hai dòng riêng; một số hiển thị một dòng tổng hợp kèm chi tiết phí.

Ví dụ sao kê tài khoản nguồn:

| Ngày giá trị | Ngày hạch toán | Diễn giải | Ghi Nợ | Ghi Có | Số dư |
|---|---|---|---:|---:|---:|
| 15/06 | 15/06 | Chuyển liên ngân hàng PMT-650091 | 5.000.000 | 0 | 15.000.000 |
| 15/06 | 15/06 | Phí chuyển tiền TX-784512 | 3.000 | 0 | 14.997.000 |

Nếu sao kê dùng một dòng tổng hợp, có thể hiển thị Ghi Nợ 5.003.000 VND với chi tiết gốc 5.000.000 và phí 3.000. Cả hai cách phải cho ra cùng biến động số dư.

Sao kê tài khoản thụ hưởng tại ngân hàng B có thể hiển thị một dòng Ghi Có 5.000.000 VND với mã tham chiếu tương ứng. Đây là phía nhận của cùng khoản thanh toán, không phải một lần ghi Nợ thứ hai trên tài khoản nguồn.

### Các trường nên có trên sao kê

- Ngày giao dịch/ngày hạch toán.
- Ngày giá trị nếu khác ngày hạch toán.
- Diễn giải dễ hiểu.
- Số tiền ghi Nợ hoặc ghi Có.
- Đồng tiền.
- Số dư sau giao dịch hoặc số dư cuối kỳ.
- Mã tham chiếu có thể tra cứu.
- Phí/thuế riêng nếu có.
- Thông tin bên chuyển/nhận trong phạm vi được phép hiển thị.

Không đưa dữ liệu nhạy cảm của người khác vào diễn giải sao kê vượt quá nhu cầu và quyền được cung cấp.

## 9. Ngày giao dịch, ngày hạch toán và ngày giá trị

Ba ngày này có thể trùng hoặc khác nhau:

| Mốc | Ý nghĩa |
|---|---|
| Ngày/giờ khởi tạo | Khi khách hàng gửi yêu cầu trên quầy hoặc ứng dụng |
| Ngày tiếp nhận | Khi ngân hàng nhận và cấp mã yêu cầu |
| Ngày hạch toán (posting date) | Ngày bút toán được ghi vào sổ |
| Ngày giá trị (value date) | Ngày có hiệu lực tính lãi hoặc hiệu lực tài chính theo quy tắc |
| Ngày quyết toán (settlement date) | Ngày dòng tiền được quyết toán giữa các ngân hàng/hệ thống |
| Ngày lập sao kê | Ngày hệ thống tạo tài liệu sao kê |

Ví dụ khách hàng lập lệnh lúc 20:30 ngày 15/06, sau giờ cut-off. Ngân hàng có thể tiếp nhận lệnh ngày 15/06 nhưng xử lý/ghi sổ hoặc gán ngày giá trị là 16/06 theo điều khoản kênh. Sao kê phải thể hiện đúng mốc ngày của từng trường; không đổi ngày giao dịch thành ngày lập sao kê.

Nếu ngân hàng điều chỉnh ngày giá trị do lỗi xử lý, phải có lý do, phê duyệt và liên kết giao dịch gốc. Không sửa ngày để làm cho giao dịch có vẻ đúng hạn.

## 10. Xác thực khách hàng và quyền phê duyệt theo kênh

Cùng một giao dịch chuyển tiền có thể được khởi tạo ở các kênh khác nhau, nhưng phải đáp ứng quy tắc xác thực, thẩm quyền và hạn mức áp dụng cho kênh đó.

| Kiểm soát | Quầy giao dịch | Ứng dụng ngân hàng |
|---|---|---|
| Nhận diện khách hàng | Giấy tờ định danh, chữ ký, đối chiếu hồ sơ và người đại diện | Đăng nhập, thiết bị, thông tin xác thực và cơ chế bảo mật |
| Xác nhận lệnh | Chữ ký/chỉ thị trên chứng từ hoặc phương thức được chấp nhận | Màn hình xác nhận, OTP/sinh trắc học hoặc yếu tố xác thực phù hợp |
| Thẩm quyền | Chủ tài khoản, người được ủy quyền, người ký theo hồ sơ | Người dùng và quyền giao dịch được cấp cho tài khoản |
| Hạn mức | Hạn mức quầy, loại giao dịch và quyền của giao dịch viên | Hạn mức kênh số, người thụ hưởng, thiết bị và rủi ro |
| Phê duyệt bổ sung | Kiểm soát viên/dual control theo ngưỡng | Xác thực tăng cường hoặc cấp duyệt theo cấu hình sản phẩm |
| Chứng từ | Phiếu giao dịch, chữ ký, biên nhận | Xác nhận điện tử, mã giao dịch và lịch sử ứng dụng |

Không suy ra giao dịch hợp lệ chỉ vì nhân viên đã nhập lệnh hoặc ứng dụng đã gửi OTP. Phải xác nhận khách hàng có quyền, xác thực thành công, hạn mức đủ và các bước phê duyệt bắt buộc đã hoàn tất.

### Giao dịch do người đại diện thực hiện tại quầy

Nếu người đến quầy không phải chủ tài khoản, phải kiểm tra giấy ủy quyền/phạm vi đại diện và hiệu lực. Việc khách hàng có thể đăng nhập ứng dụng không tự trao quyền cho người khác giao dịch tại quầy.

### Giao dịch trên ứng dụng sau khi thay đổi thiết bị

Nếu giao dịch bị yêu cầu xác thực tăng cường do thiết bị mới hoặc dấu hiệu rủi ro, không bỏ qua kiểm soát chỉ vì cùng khách hàng đã từng giao dịch tại quầy. Quyền và hạn mức của từng kênh phải được áp dụng nhất quán theo chính sách.

## 11. Hạn mức và phí theo kênh

Một tài khoản có thể có hạn mức chuyển tiền theo ngày, theo lần, theo loại người thụ hưởng hoặc theo kênh. Giao dịch tại quầy và ứng dụng có thể có biểu phí/hạn mức khác nhau.

Phải xác định:

- Hạn mức cấp cho khách hàng/tài khoản.
- Hạn mức theo kênh.
- Hạn mức theo loại chuyển tiền.
- Hạn mức theo người thụ hưởng/ngân hàng nhận.
- Hạn mức còn lại trong ngày.
- Khoản giao dịch đang giữ chỗ có tiêu thụ hạn mức hay chưa.
- Phí theo kênh và điều kiện miễn/giảm.

### Cùng một giao dịch không tiêu thụ hạn mức hai lần

Nếu lệnh đã được tiếp nhận và giữ chỗ hạn mức tại quầy, việc khách hàng xem trên ứng dụng không được giữ chỗ thêm. Nếu khách hàng tạo một lệnh mới từ ứng dụng với mã khác, đó là yêu cầu riêng và phải được đánh giá trên hạn mức còn lại.

### Phí theo kênh

Nếu phí chuyển khoản tại quầy là 3.000 VND và phí trên ứng dụng là 0 VND theo biểu phí giả định, giao dịch đã được khởi tạo tại quầy phải áp dụng phí của kênh/điều kiện đã xác định cho giao dịch đó. Việc xem giao dịch trên ứng dụng không làm thay đổi phí. Nếu có yêu cầu hủy và tạo lệnh mới trên ứng dụng, phí áp dụng cho lệnh mới theo biểu phí và điều kiện riêng.

## 12. Khi khách hàng tra cứu tại kênh khác

Khách hàng thường đến quầy khi ứng dụng hiển thị chậm, hoặc mở ứng dụng để kiểm tra giao dịch vừa thực hiện tại quầy. Nhân viên cần tra cứu theo mã tham chiếu và giải thích đúng trạng thái.

Quy trình tra cứu:

1. Xác minh khách hàng và quyền được tra cứu.
2. Nhận mã biên nhận/mã giao dịch hoặc thông tin đủ để tìm đúng giao dịch.
3. Tra mã giao dịch lõi và mã lệnh thanh toán.
4. Kiểm tra lịch sử trạng thái và thời điểm cập nhật.
5. Đối chiếu số dư sổ cái, số dư khả dụng và khoản giữ chỗ.
6. Kiểm tra bút toán ghi Nợ/phí và kết quả từ hệ thống thanh toán.
7. Giải thích trạng thái và thời hạn xử lý/tra soát.
8. Chỉ tiếp nhận lệnh mới khi đã xác định yêu cầu mới là giao dịch độc lập và khách hàng xác nhận.

Không yêu cầu khách hàng chuyển lại tiền chỉ vì ứng dụng chưa cập nhật. Không hứa tiền đã vào tài khoản thụ hưởng nếu ngân hàng mới chỉ có xác nhận gửi lệnh.

## 13. Retry cùng yêu cầu và hai lệnh hợp lệ độc lập

Đây là điểm quan trọng khi khách hàng đổi kênh sau khi không thấy kết quả. Một giao dịch có thể được gửi lại do timeout; nhưng khách hàng cũng có thể chủ động thực hiện hai lần chuyển tiền cùng số tiền và cùng người thụ hưởng.

| Tình huống | Dấu hiệu | Kết quả đúng |
|---|---|---|
| Retry cùng yêu cầu tại cùng kênh | Cùng mã yêu cầu phía kênh và cùng nội dung | Trả trạng thái giao dịch gốc; không giữ chỗ/ghi Nợ lần hai |
| Khách hàng tra cứu cùng giao dịch ở kênh khác | Cùng mã giao dịch lõi hoặc mã tham chiếu được ánh xạ | Chỉ đọc trạng thái; không tạo lệnh mới |
| Retry qua kênh khác với cùng mã yêu cầu liên kết | Có mã idempotency/tham chiếu gốc và payload giống nhau | Nhận diện là cùng yêu cầu; trả kết quả gốc |
| Cùng mã nhưng thay số tiền/tài khoản nhận | Nội dung khác lệnh gốc | Báo xung đột; không ghi đè lệnh cũ |
| Hai lệnh hợp lệ độc lập | Hai mã yêu cầu riêng, mỗi lệnh được xác thực và xác nhận riêng | Xử lý từng lệnh; mỗi lệnh có tác động tài khoản riêng |
| Hai lệnh cùng số tiền, cùng người nhận, cách nhau ít phút | Có thể là retry hoặc hai yêu cầu chủ động | Tra mã và xác nhận ý định; không tự gộp chỉ dựa trên số tiền/thời gian |

### Ví dụ retry sau giao dịch tại quầy

Khách hàng gửi lệnh BR-260615-0081 tại quầy. Giao dịch lõi TX-784512 đã ghi Nợ 5.003.000 VND nhưng ứng dụng chưa cập nhật. Khách hàng mở ứng dụng và bấm “chuyển lại” cùng số tiền 5.000.000 VND cho cùng người thụ hưởng.

Ngân hàng phải tra cứu TX-784512 và trạng thái thanh toán. Nếu khách hàng chỉ muốn kiểm tra kết quả, ứng dụng phải hiển thị giao dịch gốc. Nếu khách hàng đã xác nhận tạo lệnh mới với mã riêng, ngân hàng phải coi đó là yêu cầu mới và kiểm tra số dư/hạn mức; không được tự ý gộp vào lệnh cũ chỉ vì nội dung giống nhau.

### Hai lệnh hợp lệ cùng số tiền

Khách hàng chủ động chuyển 5.000.000 VND cho cùng người nhận hai lần để thanh toán hai hóa đơn khác nhau. Hai lệnh có mã TX-1001 và TX-1002, có xác thực và xác nhận riêng. Đây là hai giao dịch độc lập; tài khoản nguồn bị ghi Nợ hai lần, tổng 10.000.000 VND cộng phí theo quy định.

### Cùng mã nhưng nội dung khác

Nếu yêu cầu TX-1001 được gửi lại với cùng mã nhưng thay tài khoản thụ hưởng hoặc số tiền, hệ thống phải báo xung đột. Không cập nhật nội dung giao dịch đã được xác nhận hoặc ghi sổ.

## 14. Hủy, từ chối, trả lại và đảo giao dịch

Không phải giao dịch nào cũng có thể hủy từ quầy hoặc ứng dụng sau khi khách hàng xác nhận.

| Trạng thái tại thời điểm yêu cầu | Khả năng xử lý | Kết quả tài khoản |
|---|---|---|
| Chưa gửi/đang nháp | Có thể hủy theo quy trình | Không có bút toán |
| Đã tiếp nhận, chưa gửi đi | Có thể dừng nếu chưa vượt điểm không thể hủy và được duyệt | Giải phóng hold nếu đã giữ |
| Đã gửi thanh toán, chưa có kết quả | Tra soát/yêu cầu thu hồi theo quy tắc hệ thống | Không cam kết hủy thành công |
| Đã ghi Nợ và quyết toán | Thường không thể xóa lệnh gốc; có thể yêu cầu thu hồi hoặc hoàn theo quy tắc | Giao dịch hoàn/đảo là giao dịch mới liên kết gốc |
| Bị từ chối trước ghi sổ | Đóng yêu cầu thất bại và giải phóng giữ chỗ | Không có ghi Nợ cuối cùng |
| Bị trả lại sau ghi Nợ | Ghi nhận hoàn/đảo khi tiền thực sự được trả | Ghi Có lại số tiền tương ứng theo ngày giá trị |

### Đảo giao dịch không phải xóa lịch sử

Nếu đã ghi Nợ 5.000.000 VND và sau đó ngân hàng nhận tiền trả lại, phải tạo bút toán đảo/hoàn liên kết giao dịch gốc. Không xóa dòng Nợ cũ khỏi sao kê đã phát hành. Sao kê kỳ sau có thể hiển thị dòng Ghi Có hoàn tiền với mã tham chiếu đến giao dịch ban đầu.

### Phí khi giao dịch thất bại

Phí có được hoàn hay không phụ thuộc biểu phí và nguyên nhân thất bại. Nếu lỗi thuộc ngân hàng hoặc phí chỉ phát sinh khi giao dịch thành công, phải hoàn/điều chỉnh theo chính sách. Không tự giữ phí khi không có căn cứ.

## 15. Ứng dụng chưa cập nhật nhưng quầy đã thấy giao dịch

Sự khác biệt có thể do độ trễ đồng bộ, cache ứng dụng, thời điểm làm mới, trạng thái mạng hoặc cách hệ thống công bố trạng thái. Cần phân biệt dữ liệu chưa cập nhật với giao dịch chưa ghi sổ.

Nhân viên cần kiểm tra:

- Mã giao dịch lõi có tồn tại không?
- Trạng thái mới nhất và thời điểm cập nhật?
- Bút toán đã được ghi vào sổ chưa?
- Số dư sổ cái và số dư khả dụng có phản ánh giao dịch không?
- Có khoản giữ chỗ đang tồn tại không?
- Lệnh thanh toán đã gửi và có xác nhận từ đối tác chưa?
- Ứng dụng đang hiển thị dữ liệu mới nhất hay dữ liệu cache?

Nếu sổ cái đã ghi Nợ nhưng ứng dụng chưa hiển thị, giải thích độ trễ hiển thị và cung cấp mã tra cứu. Không tạo bút toán bổ sung để “làm cho ứng dụng cập nhật”. Nếu ứng dụng hiển thị thành công nhưng sổ cái chưa ghi, kiểm tra xem trạng thái đó chỉ là đã tiếp nhận/đã gửi hay là lỗi đồng bộ cần xử lý.

## 16. Sao kê khác lịch sử giao dịch trên ứng dụng

Lịch sử ứng dụng có thể hiển thị nhiều trạng thái hơn sao kê, bao gồm lệnh đang chờ, bị từ chối, đang tra soát hoặc đã hủy. Sao kê thường tập trung vào các giao dịch đã ghi sổ trong khoảng thời gian và theo quy tắc ngày giá trị/hạch toán.

| Nội dung | Lịch sử ứng dụng | Sao kê |
|---|---|---|
| Lệnh nháp/chưa gửi | Có thể hiển thị | Thường không |
| Lệnh đang xử lý | Có thể hiển thị | Có thể không; có ngân hàng có mục giao dịch chờ riêng |
| Giao dịch đã ghi sổ | Hiển thị theo trạng thái và lịch sử | Hiển thị dòng Nợ/Có trong kỳ |
| Giao dịch bị từ chối trước ghi sổ | Có thể hiển thị trạng thái thất bại | Thường không có dòng tiền |
| Giao dịch đã hoàn/đảo | Có giao dịch gốc và giao dịch điều chỉnh | Thể hiện dòng gốc và dòng hoàn/đảo theo kỳ |
| Thông báo đẩy | Có thể xuất hiện độc lập với lịch sử | Không phải một dòng sao kê |

Không kết luận ứng dụng và sao kê mâu thuẫn chỉ vì một lệnh pending có trong ứng dụng nhưng không có trong sao kê. Cần so sánh cùng ngày chốt, cùng tài khoản, cùng phạm vi trạng thái và cùng ngày hạch toán/giá trị.

## 17. Xử lý giao dịch cuối ngày và ngày nghỉ

Giao dịch được tạo tại quầy trước giờ đóng cửa hoặc trên ứng dụng ngoài giờ có thể được xử lý vào ngày nghiệp vụ tiếp theo, tùy kênh và hệ thống thanh toán.

Các mốc cần lưu:

- Thời gian địa phương khách hàng khởi tạo.
- Thời gian ngân hàng tiếp nhận.
- Giờ cut-off của kênh và loại giao dịch.
- Ngày nghiệp vụ (business date).
- Ngày hạch toán.
- Ngày giá trị.
- Ngày quyết toán liên ngân hàng.
- Thời điểm lập sao kê.

Không lấy ngày in phiếu tại quầy làm ngày hạch toán nếu giao dịch chưa được ghi sổ. Không lấy ngày ứng dụng gửi thông báo làm ngày giá trị. Nếu giao dịch được tạo ngày nghỉ và xử lý ngày làm việc tiếp theo, thông tin trên ứng dụng/sao kê phải phản ánh các mốc theo quy tắc.

## 18. Quyền truy cập và dữ liệu hiển thị giữa các kênh

Khách hàng có thể xem một giao dịch qua nhiều kênh nhưng mỗi kênh chỉ hiển thị dữ liệu phù hợp với quyền và mục đích.

Tại quầy:

- Nhân viên chỉ tra cứu khách hàng/tài khoản trong phạm vi quyền.
- Thông tin người thụ hưởng và dữ liệu đối tác phải theo quy định bảo mật.
- Giao dịch viên không tự thay đổi số tiền hoặc tài khoản nhận của lệnh đã xác nhận.
- Thao tác sửa/hủy/hoàn phải lưu người thực hiện, người duyệt và lý do.

Trên ứng dụng:

- Chỉ người dùng được xác thực mới xem thông tin tài khoản.
- Thông báo trên màn hình khóa không nên lộ đầy đủ dữ liệu nhạy cảm.
- Lịch sử cần có mã tham chiếu và diễn giải đủ để nhận diện giao dịch.
- Không hiển thị dữ liệu cá nhân vượt phạm vi cần thiết.

Trên sao kê:

- Chỉ người có quyền được cấp sao kê.
- Thông tin bên chuyển/nhận hiển thị theo quy định.
- Bản sao kê tải xuống phải có thời điểm tạo và phạm vi kỳ.
- Nếu có bản sao kê điều chỉnh, phải xác định phiên bản và lý do.

## 19. Đối soát giao dịch xuyên kênh

Đối soát phải liên kết yêu cầu khách hàng, giao dịch lõi, lệnh thanh toán, bút toán, số dư và nội dung hiển thị trên từng kênh.

### Đối soát tại quầy

- Mã biên nhận.
- Mã giao dịch lõi.
- Người tiếp nhận/giao dịch viên và chi nhánh.
- Chứng từ, chữ ký hoặc xác thực.
- Số tiền, phí, đồng tiền và tài khoản nguồn/nhận.
- Trạng thái và thời điểm tiếp nhận.

### Đối soát trên ứng dụng

- Mã yêu cầu phía ứng dụng.
- Mã giao dịch lõi được ánh xạ.
- Thời gian gửi, xác thực và nhận phản hồi.
- Trạng thái hiển thị và thời điểm cập nhật.
- Thông báo đã gửi/đã nhận nếu có.
- Dữ liệu cache và thời điểm đồng bộ gần nhất khi cần tra soát.

### Đối soát sao kê và sổ

- Mã bút toán và mã giao dịch lõi.
- Ngày hạch toán/ngày giá trị.
- Số tiền ghi Nợ/Có và phí.
- Số dư đầu kỳ/cuối kỳ.
- Giao dịch đảo/hoàn liên kết.
- Phạm vi kỳ sao kê và thời điểm chốt.

### Phương trình kiểm soát số dư

Số dư sổ cái cuối kỳ = Số dư sổ cái đầu kỳ + Tổng ghi Có đã hạch toán - Tổng ghi Nợ đã hạch toán

Số dư khả dụng = Số dư sổ cái - Khoản giữ chỗ - Khoản phong tỏa/hạn chế + Hạn mức được phép sử dụng (nếu có)

Các khoản pending chỉ được trừ khỏi số dư khả dụng nếu quy tắc sản phẩm đã tạo hold. Không trừ cùng một khoản vừa ở hold vừa ở bút toán đã ghi sổ.

## 20. Xử lý chênh lệch giữa quầy, ứng dụng và sao kê

| Dạng chênh lệch | Nguyên nhân có thể | Cách xác minh |
|---|---|---|
| Quầy có biên nhận, ứng dụng chưa thấy | Độ trễ đồng bộ hoặc giao dịch chưa vào lịch sử ứng dụng | Tra mã giao dịch lõi và thời điểm đồng bộ |
| Ứng dụng báo đang xử lý, sao kê chưa có | Chưa ghi sổ hoặc sao kê chốt trước thời điểm hạch toán | Kiểm tra trạng thái và ngày chốt sao kê |
| Quầy báo thành công, sao kê không có dòng Nợ | Có thể trạng thái quầy chỉ là tiếp nhận/gửi lệnh hoặc bút toán lỗi | Kiểm tra sổ cái, mã bút toán và đối tác |
| Ứng dụng hiển thị một dòng, sao kê có hai dòng | Sao kê tách tiền chuyển và phí | Cộng số tiền và đối chiếu mã tham chiếu |
| Sao kê có dòng Nợ nhưng người nhận chưa nhận | Thanh toán liên ngân hàng đang xử lý/tra soát hoặc người nhận chưa cập nhật | Kiểm tra mã thanh toán và phản hồi ngân hàng nhận |
| Số dư khả dụng thấp hơn số dư sổ cái | Có hold, phong tỏa, hạn chế hoặc hạn mức thấu chi | Tra cứu từng khoản giữ và trạng thái |
| Có hai dòng Nợ giống nhau | Có thể là retry bị ghi trùng hoặc hai giao dịch độc lập | So sánh mã yêu cầu, mã lõi, mã thanh toán và bằng chứng xác nhận |
| Dòng Nợ bị hoàn ở kỳ sau | Giao dịch trả lại/đảo | Liên kết mã hoàn với giao dịch gốc |

Không sửa sao kê hoặc xóa dòng giao dịch để làm cho các kênh trùng nhau. Nếu sai sót được xác nhận, phải tạo giao dịch điều chỉnh/đảo và phát hành chứng từ theo quy trình.

## 21. Giao dịch chưa rõ kết quả và tra soát liên ngân hàng

Khi lệnh đã gửi đi nhưng chưa có kết quả cuối, ngân hàng cần theo dõi một hồ sơ tra soát riêng.

Thông tin cần có:

- Mã giao dịch lõi và mã lệnh thanh toán.
- Mã tham chiếu phía ngân hàng gửi/nhận.
- Tài khoản nguồn, tài khoản thụ hưởng, số tiền và đồng tiền.
- Thời điểm tiếp nhận, ghi Nợ, gửi lệnh và nhận phản hồi.
- Số dư sổ cái, số dư khả dụng và hold.
- Bằng chứng từ clearing/nostro/đối tác.
- Người phụ trách, thời hạn xử lý và trạng thái tra soát.
- Kết quả cuối: thành công, thất bại, trả lại hoặc cần hoàn tiền.

Nếu tiền đã ghi Nợ tài khoản nguồn nhưng ngân hàng chưa biết người thụ hưởng đã nhận chưa, không tự ghi Nợ lần hai. Tra soát theo mã gốc. Nếu lệnh thất bại và tiền được hoàn về, tạo bút toán Có/hoàn liên kết giao dịch gốc.

## 22. Tải cao, độ trễ và tính đúng của số dư

Vào ngày trả lương, cuối tháng hoặc giờ cao điểm, nhiều khách hàng có thể gửi cùng lúc các lệnh giống nhau hoặc mở nhiều kênh để kiểm tra. Ngân hàng cần bảo đảm trạng thái và số dư nhất quán giữa quầy, ứng dụng, core banking, thanh toán và sao kê.

Yêu cầu nghiệp vụ:

- Một yêu cầu khách hàng có mã tham chiếu xuyên suốt từ kênh đến giao dịch lõi.
- Retry cùng mã và cùng nội dung trả trạng thái gốc; không giữ chỗ, ghi Nợ hoặc thu phí lần hai.
- Cùng mã nhưng payload khác phải bị báo xung đột.
- Hai lệnh độc lập có mã riêng phải được xử lý riêng, kể cả khi số tiền/người nhận giống nhau.
- Hạn mức và số dư khả dụng phải được kiểm tra trên dữ liệu mới nhất trước khi chấp nhận lệnh mới.
- Hai lệnh đồng thời không được cùng sử dụng một phần số dư khả dụng.
- Khi chuyển từ hold sang posting, giải phóng hold đúng số tiền và chỉ ghi bút toán một lần.
- Trạng thái ứng dụng phải nêu rõ đã tiếp nhận, đã ghi Nợ hay đã quyết toán.
- Sao kê phải lấy dữ liệu từ bút toán đã ghi sổ theo cùng quy tắc ngày hạch toán/ngày giá trị.
- Giao dịch chưa rõ kết quả phải có mã tra soát, chủ xử lý và thời hạn.
- Giao dịch đảo/hoàn phải liên kết giao dịch gốc; không xóa lịch sử.
- Báo cáo cuối ngày phải phát hiện hold treo, bút toán thiếu, bút toán trùng và sai lệch giữa các kênh.

### Ví dụ hai lệnh cùng lúc

Khách hàng có số dư khả dụng 8.000.000 VND và gửi hai lệnh độc lập:

- TX-A: chuyển 5.000.000 VND.
- TX-B: chuyển 4.000.000 VND.

Nếu hai lệnh cùng được kiểm tra trên số dư cũ 8 triệu mà không giữ chỗ/ghi Nợ đồng bộ, cả hai có thể được chấp nhận và tổng ghi Nợ 9 triệu vượt số dư. Kết quả đúng là một lệnh được giữ chỗ/ghi Nợ trước; lệnh còn lại phải kiểm tra số dư khả dụng mới và bị từ chối hoặc xử lý theo hạn mức thấu chi được phép.

Nếu TX-A bị retry cùng mã, không tạo thêm một khoản giữ chỗ 5 triệu. TX-B vẫn là yêu cầu độc lập và được đánh giá trên số dư còn lại.

### Độ trễ và SLA

Theo dõi riêng:

1. Thời gian tiếp nhận yêu cầu tại quầy/ứng dụng.
2. Thời gian xác thực và phê duyệt.
3. Thời gian kiểm tra số dư và giữ chỗ.
4. Thời gian ghi Nợ/Có vào sổ cái.
5. Thời gian gửi và nhận phản hồi thanh toán liên ngân hàng.
6. Thời gian đồng bộ trạng thái lên ứng dụng.
7. Thời gian xuất hiện giao dịch trên sao kê.
8. Thời gian giải phóng hold khi thất bại.
9. Thời gian xử lý tra soát và hoàn tiền.

SLA nên quy định p95/p99 theo loại giao dịch và kênh; theo dõi tỷ lệ trạng thái pending quá hạn, giao dịch timeout, hold treo, lỗi đồng bộ, sai lệch số dư và giao dịch bị phân bổ/ghi sổ trùng. Không đánh giá đạt chỉ bằng thời gian phản hồi giao diện nếu số dư và trạng thái tài chính chưa đúng.

## 23. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra cùng một giao dịch qua quầy, ứng dụng và sao kê. Số tiền, phí, thời gian xử lý, cut-off và định nghĩa “thành công” phải lấy từ biểu phí, quy tắc kênh và sản phẩm có hiệu lực.

| Mã | Dữ kiện và thao tác | Kết quả cần đạt |
|---|---|---|
| BC-01 | Khách hàng tạo lệnh chuyển tại quầy | Có mã biên nhận, mã yêu cầu, tài khoản nguồn/nhận, số tiền và thời điểm tiếp nhận |
| BC-02 | Giao dịch quầy được ghi vào core banking | Mã biên nhận ánh xạ đúng một mã giao dịch lõi |
| BC-03 | Khách hàng mở ứng dụng xem lệnh đã tạo tại quầy | Ứng dụng tra cứu cùng giao dịch, không tạo lệnh mới |
| BC-04 | Khách hàng tải sao kê sau khi giao dịch ghi sổ | Sao kê hiển thị đúng dòng Nợ/Có, phí, ngày và mã tham chiếu |
| BC-05 | Khách hàng xem biên nhận, ứng dụng và sao kê | Ba góc nhìn liên kết cùng mã giao dịch, không phát sinh ba lần hạch toán |
| BC-06 | Lệnh mới được tiếp nhận nhưng chưa ghi sổ | Không hiển thị như đã ghi Nợ cuối cùng; trạng thái thể hiện đang xử lý |
| BC-07 | Lệnh đã giữ chỗ 5.003.000 VND trên số dư 20 triệu | Số dư sổ cái 20 triệu; khả dụng 14,997 triệu theo giả định |
| BC-08 | Lệnh chuyển từ hold sang posting | Giải phóng hold và ghi Nợ đúng một lần; khả dụng không bị trừ hai lần |
| BC-09 | Kênh không sử dụng hold và ghi Nợ ngay | Sổ cái và khả dụng giảm theo bút toán; không tạo hold giả |
| BC-10 | Chuyển 5 triệu, phí 3 nghìn được thu riêng | Số dư nguồn giảm tổng 5.003.000 VND; phí có dòng/bút toán nhận diện riêng |
| BC-11 | Sao kê tách tiền chuyển và phí thành hai dòng | Tổng ghi Nợ khớp số dư và biên nhận |
| BC-12 | Sao kê gộp tiền chuyển và phí một dòng | Hiển thị tổng 5.003.000 và có thể tra chi tiết gốc/phí |
| BC-13 | Tài khoản thụ hưởng tại cùng ngân hàng | Ghi Nợ nguồn và Ghi Có người nhận theo cùng giao dịch nội bộ |
| BC-14 | Chuyển liên ngân hàng đã ghi Nợ nguồn nhưng chờ phản hồi | Trạng thái thể hiện đúng đang chờ; không khẳng định người nhận đã được ghi Có |
| BC-15 | Ngân hàng nhận xác nhận thanh toán cuối | Cập nhật trạng thái theo định nghĩa thành công của sản phẩm |
| BC-16 | Ngày khởi tạo khác ngày hạch toán | Lưu và hiển thị đúng từng mốc; không thay ngày hạch toán bằng ngày tạo yêu cầu |
| BC-17 | Ngày giá trị khác ngày hạch toán | Sao kê thể hiện đúng hai trường và lãi/số dư dùng đúng ngày giá trị |
| BC-18 | Lệnh tạo sau cut-off | Áp dụng ngày xử lý/ngày giá trị theo quy tắc kênh; thông báo rõ cho khách hàng |
| BC-19 | Người không có quyền đến quầy yêu cầu chuyển tiền | Từ chối hoặc yêu cầu chứng từ đại diện hợp lệ |
| BC-20 | Giao dịch vượt hạn mức quầy | Không tiếp tục ghi sổ khi chưa có phê duyệt ngoại lệ |
| BC-21 | Giao dịch trên ứng dụng yêu cầu xác thực tăng cường | Chỉ xử lý sau khi xác thực và phê duyệt thành công |
| BC-22 | Khách hàng tra cứu lệnh app tại quầy | Nhân viên chỉ tra cứu theo quyền; không tự tạo giao dịch mới |
| BC-23 | Retry cùng mã yêu cầu sau timeout | Trả trạng thái gốc; không giữ chỗ, ghi Nợ hoặc thu phí lần hai |
| BC-24 | Cùng mã yêu cầu nhưng thay số tiền/tài khoản nhận | Báo xung đột; không ghi đè lệnh gốc |
| BC-25 | Hai lệnh độc lập cùng số tiền và người nhận | Ghi nhận riêng nếu có mã và xác nhận riêng; tác động số dư hai lần |
| BC-26 | Hai lệnh TX-A 5 triệu và TX-B 4 triệu trên khả dụng 8 triệu | Không chấp nhận đồng thời vượt số dư; lệnh sau kiểm tra số dư mới |
| BC-27 | Ứng dụng chưa cập nhật nhưng core đã ghi Nợ | Hiển thị trạng thái nhất quán sau đồng bộ; không tạo bút toán bổ sung |
| BC-28 | Ứng dụng báo đã tiếp nhận nhưng core chưa ghi sổ | Không giải thích là đã trừ tiền; hiển thị đúng trạng thái tiếp nhận |
| BC-29 | Sao kê chưa có giao dịch pending | Không coi là chênh lệch nếu sao kê chỉ bao gồm giao dịch đã ghi sổ |
| BC-30 | Sao kê có dòng Nợ nhưng người nhận chưa nhận | Tra cứu trạng thái thanh toán; không tự gửi lại |
| BC-31 | Lệnh bị từ chối trước ghi sổ và có hold | Giải phóng hold; không có dòng Nợ cuối cùng |
| BC-32 | Lệnh đã ghi Nợ nhưng sau đó được hoàn | Ghi Có/đảo liên kết mã gốc; giữ lịch sử dòng Nợ ban đầu |
| BC-33 | Khách hàng yêu cầu hủy sau khi lệnh đã gửi đi | Tạo yêu cầu thu hồi/tra soát; không cam kết hủy thành công |
| BC-34 | Phí giao dịch thất bại được hoàn theo chính sách | Ghi bút toán hoàn phí và cập nhật sao kê |
| BC-35 | Giao dịch nội bộ 5 triệu | Ghi Nợ nguồn 5 triệu và Ghi Có thụ hưởng 5 triệu; không ghi hai lần trên nguồn |
| BC-36 | Giao dịch liên ngân hàng đã gửi clearing | Có mã thanh toán/đối tác để tra soát và liên kết bút toán |
| BC-37 | Hai kênh hiển thị trạng thái khác nhau | Đối chiếu thời điểm cập nhật và trạng thái chuẩn; không tạo giao dịch để đồng bộ giao diện |
| BC-38 | Khách hàng tải sao kê theo kỳ | Chỉ lấy giao dịch thuộc phạm vi kỳ và quy tắc ngày hạch toán/giá trị đã công bố |
| BC-39 | Sao kê được phát hành lại sau điều chỉnh | Có phiên bản/thời điểm và liên kết điều chỉnh; không xóa lịch sử cũ |
| BC-40 | Nhân viên sửa/hủy/hoàn giao dịch | Có phân quyền, lý do, người thực hiện, người duyệt và mã giao dịch liên quan |
| BC-41 | Đối soát mã biên nhận với mã giao dịch lõi | Ánh xạ duy nhất hoặc có quan hệ một-nhiều được giải thích rõ cho lệnh con |
| BC-42 | Đối soát sổ cái với sao kê | Tổng ghi Nợ/Có và số dư cuối kỳ khớp |
| BC-43 | Đối soát số dư khả dụng với hold/phong tỏa | Khớp từng khoản giữ và không trừ trùng |
| BC-44 | Giao dịch pending cuối ngày | Có mã, trạng thái, số tiền, chủ xử lý và thời hạn tra soát |
| BC-45 | Retry cùng mã tại nhiều kênh | Chỉ một giao dịch tài chính được tạo; các kênh trả cùng trạng thái gốc |
| BC-46 | Hai yêu cầu độc lập cùng khách hàng và số tiền | Không tự gộp theo số tiền/người nhận; xử lý theo mã và xác nhận riêng |
| BC-47 | Giao dịch bị trả lại sau khi người gửi đã bị ghi Nợ | Khôi phục đúng số tiền theo ngày giá trị; liên kết giao dịch gốc |
| BC-48 | Nhiều giao dịch đồng thời trên một tài khoản | Kiểm tra và giữ chỗ theo số dư mới nhất; không vượt số dư/hạn mức |
| BC-49 | Tải cao làm ứng dụng cập nhật chậm | Sổ cái vẫn đúng; kênh hiển thị trạng thái chờ đồng bộ và không khuyến khích gửi lại |
| BC-50 | Báo cáo chất lượng xuyên kênh cuối ngày | Phát hiện hold treo, ghi sổ trùng, thiếu bút toán, sai mã và độ trễ trạng thái |

### Những lỗi nghiệp vụ cần tránh

- Coi phiếu quầy, thông báo ứng dụng và sao kê là ba giao dịch riêng.
- Dùng mã biên nhận thay cho mã giao dịch lõi mà không lưu ánh xạ.
- Coi “đã tiếp nhận” hoặc “đã gửi lệnh” là “đã quyết toán”.
- Nhầm số dư khả dụng với số dư sổ cái.
- Giữ hold sau khi đã ghi Nợ, làm số dư khả dụng giảm hai lần.
- Coi mọi lệnh pending đều phải xuất hiện trên sao kê chính thức.
- Lấy ngày khởi tạo lệnh làm ngày hạch toán/ngày giá trị khi quy tắc không cho phép.
- Gửi lại lệnh vì ứng dụng chưa cập nhật dù giao dịch gốc đã ghi Nợ.
- Tự gộp hai lệnh hợp lệ vì cùng số tiền, người nhận và thời gian gần nhau.
- Coi hai lần hiển thị một giao dịch trên hai kênh là hai lần ghi Nợ.
- Xóa dòng sao kê gốc khi giao dịch bị đảo/hoàn.
- Khẳng định người thụ hưởng đã nhận tiền khi chỉ có xác nhận gửi lệnh.
- Để hai lệnh đồng thời cùng sử dụng một phần số dư khả dụng.
- Đánh giá tải cao bằng tốc độ phản hồi giao diện mà không kiểm tra tính đúng của số dư và đối soát.

Một giao dịch được giải thích nhất quán khi khách hàng có thể dùng mã tham chiếu để nối phiếu quầy, lịch sử ứng dụng, giao dịch lõi, lệnh thanh toán, bút toán và dòng sao kê. Mỗi kênh phải nói đúng trạng thái và mốc thời gian của mình; số dư chỉ thay đổi theo hold và bút toán hợp lệ. Retry cùng yêu cầu chỉ tạo một tác động tài chính, trong khi hai lệnh độc lập đã được khách hàng xác nhận vẫn được ghi nhận riêng. Khi kết quả chưa rõ, ngân hàng phải tra soát theo mã gốc trước khi yêu cầu khách hàng gửi lại tiền.
