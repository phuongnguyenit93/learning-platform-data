# Lô có một phần giao dịch thành công và một phần bị từ chối

Một lô chuyển tiền có thể chứa nhiều lệnh thanh toán riêng. Sau khi ngân hàng xử lý, một số lệnh có thể được ghi Nợ và thanh toán thành công, trong khi các lệnh khác bị từ chối do sai thông tin người hưởng, thiếu quyền, vượt hạn mức, không đủ số dư hoặc không đáp ứng điều kiện của tuyến thanh toán. Đây là kết quả **thành công một phần** của lô.

Cần phân biệt trạng thái của lô với trạng thái từng giao dịch trong lô. Lô có thể đã xử lý xong nhưng kết quả là một phần thành công, một phần bị từ chối. Một giao dịch bị từ chối không làm mất hiệu lực các giao dịch khác đã hoàn tất, trừ khi sản phẩm quy định rõ chế độ xử lý toàn bộ hoặc không xử lý gì. Ngược lại, không được báo toàn bộ lô thành công chỉ vì một số lệnh đã được ghi Có.

Bài này tập trung vào cách ngân hàng tiếp nhận, kiểm tra và xử lý lô khi các giao dịch có kết quả khác nhau; cách quản lý số dư, hạn mức, phí, giữ chỗ và bút toán cho từng lệnh; phân biệt gửi lại lô với gửi lại một giao dịch; và đối soát tổng số tiền theo trạng thái cuối. Ví dụ áp dụng cho lô trả lương, thanh toán nhà cung cấp, chi trả đại lý hoặc danh sách chuyển tiền định kỳ. Quy tắc cụ thể phụ thuộc sản phẩm và thỏa thuận dịch vụ của ngân hàng.

## 1. Lô chuyển tiền và giao dịch thành phần

Lô là một tập hợp các chỉ thị được khách hàng gửi để ngân hàng xử lý theo cùng một đợt hoặc lịch thực hiện. Mỗi dòng lệnh trong lô vẫn là một giao dịch riêng, có người hưởng, số tiền, tài khoản đích và kết quả riêng.

| Cấp dữ liệu | Nội dung | Ví dụ |
|---|---|---|
| Hồ sơ lô | Thông tin chung của đợt chuyển tiền. | Lô trả lương tháng 12 của Công ty A, ngày thực hiện 25/12. |
| Giao dịch thành phần | Một chỉ thị chuyển tiền cụ thể trong lô. | Trả lương cho nhân viên B, số tiền 18.000.000 VND. |
| Bút toán của giao dịch | Ghi nhận biến động tiền và nghĩa vụ cho từng lệnh. | Ghi Nợ tài khoản doanh nghiệp và ghi Có khoản thanh toán cho nhân viên B. |
| Kết quả tổng hợp | Tổng số lệnh và số tiền theo từng trạng thái. | 95 lệnh thành công, 3 lệnh bị từ chối, 2 lệnh đang chờ. |

Một lô không phải một giao dịch duy nhất có một bút toán tổng hợp rồi chia tiền tùy ý. Ngân hàng phải truy vết được từng lệnh, từng khoản Ghi Nợ/Ghi Có, phí và kết quả thanh toán.

### 1.1. Hồ sơ lô

Hồ sơ lô cần có các thông tin tối thiểu:

- Mã lô và mã khách hàng/tổ chức gửi.
- Tài khoản nguồn và đồng tiền nguồn.
- Ngày tạo, ngày được duyệt, ngày dự kiến thực hiện và giờ cắt.
- Tổng số giao dịch, tổng tiền theo từng đồng tiền và tổng phí dự kiến nếu có.
- Người lập, người kiểm soát, người phê duyệt và dấu vết xác nhận.
- Quy tắc xử lý: cho phép thành công một phần hay yêu cầu toàn bộ lệnh cùng thành công.
- Mã tệp hoặc phiên bản nội dung đã được ngân hàng tiếp nhận.
- Trạng thái tổng hợp và lịch sử các lần xử lý.

### 1.2. Hồ sơ từng giao dịch

Mỗi giao dịch thành phần cần có:

- Mã dòng hoặc mã giao dịch duy nhất trong phạm vi khách hàng/lô.
- Người hưởng, ngân hàng nhận, tài khoản nhận và thông tin định tuyến.
- Số tiền, đồng tiền, nội dung chuyển và ngày giá trị.
- Phí, bên chịu phí và cách thu phí.
- Trạng thái kiểm tra, giữ chỗ, ghi Nợ, gửi đi, quyết toán, Ghi Có hoặc từ chối.
- Mã lý do từ chối nếu có.
- Mã tham chiếu thanh toán và mã bút toán.
- Số tiền đã hoàn/đã trả lại nếu giao dịch đã phát sinh return.

Không dùng số thứ tự dòng trong tệp làm định danh duy nhất nếu khách hàng có thể sắp xếp lại tệp hoặc gửi lại. Mã giao dịch thành phần phải ổn định qua các lần tra cứu và retry.

## 2. Các chế độ xử lý lô

Trước khi khách hàng gửi lô, hợp đồng hoặc cấu hình dịch vụ cần xác định lô được xử lý theo chế độ nào.

| Chế độ | Quy tắc | Kết quả có thể có |
|---|---|---|
| Cho phép thành công một phần | Mỗi giao dịch được kiểm tra và quyết định độc lập trong phạm vi hạn mức và nguồn tiền chung. | Một số thành công, một số bị từ chối, một số chờ. |
| Toàn bộ hoặc không xử lý | Ngân hàng chỉ thực hiện khi toàn bộ lệnh đáp ứng điều kiện theo quy tắc đã công bố. | Cả lô được chấp nhận hoặc cả lô bị từ chối; không giữ kết quả thành công một phần nếu chế độ thực sự bảo đảm tính toàn bộ. |
| Xử lý theo nhóm | Các lệnh được chia thành nhóm, mỗi nhóm có quy tắc toàn bộ hoặc độc lập. | Một nhóm có thể thành công, nhóm khác bị từ chối. |

Đề bài thành công một phần và bị từ chối áp dụng cho chế độ cho phép xử lý từng giao dịch hoặc theo nhóm. Không được tự suy luận rằng mọi lô đều cho phép một phần thành công. Nếu khách hàng đã chọn chế độ toàn bộ hoặc không xử lý, ngân hàng phải áp dụng đúng cam kết đó.

### 2.1. Chế độ thành công một phần

Trong chế độ này, một giao dịch bị từ chối không tự động đảo các giao dịch đã hoàn tất. Ví dụ lô có 100 lệnh, 96 lệnh đủ điều kiện và 4 lệnh sai tài khoản. Ngân hàng có thể xử lý 96 lệnh thành công, từ chối 4 lệnh và trả báo cáo theo từng mã.

Các lệnh bị từ chối phải giữ lý do và trạng thái riêng để khách hàng sửa thông tin hoặc gửi lại theo quy tắc. Không yêu cầu khách hàng gửi lại toàn bộ lô nếu chỉ 4 dòng cần sửa; nếu khách hàng gửi lại cả lô, ngân hàng phải nhận diện 96 lệnh đã xử lý để không ghi Nợ lần hai.

### 2.2. Chế độ toàn bộ hoặc không xử lý

Nếu hợp đồng quy định cả lô phải thành công hoặc bị từ chối toàn bộ, ngân hàng phải kiểm tra đủ điều kiện cho tất cả dòng trước khi thực hiện. Nếu một dòng không đạt, kết quả là từ chối toàn lô hoặc yêu cầu sửa lô trước khi xử lý, tùy điều khoản.

Không được tuyên bố chế độ này nhưng vẫn ghi Nợ và thanh toán một số dòng rồi từ chối các dòng còn lại. Nếu đã có bút toán hoặc thanh toán một phần, cần xử lý như ngoại lệ và không che giấu bằng trạng thái tổng hợp “rejected”.

### 2.3. Xử lý theo nhóm

Một lô có thể chia nhóm theo ngày thực hiện, ngân hàng nhận, loại thanh toán hoặc đơn vị chi. Phải xác định rõ phạm vi độc lập của từng nhóm. Nếu nhóm A đã hoàn tất, lỗi của nhóm B không tự động đảo nhóm A trừ khi hợp đồng có quy tắc bù trừ hoặc hủy toàn bộ được phép.

## 3. Kiểm tra lô trước khi thực hiện

Ngân hàng cần phân biệt lỗi làm cho toàn bộ tệp không thể xử lý với lỗi chỉ thuộc một giao dịch thành phần.

| Loại kiểm tra | Ví dụ | Phạm vi ảnh hưởng |
|---|---|---|
| Cấu trúc lô | Không đọc được tệp, thiếu trường bắt buộc ở cấp lô, sai định dạng tổng. | Có thể từ chối toàn bộ lô trước khi xử lý dòng. |
| Xác thực khách hàng/lô | Người gửi không có quyền dùng dịch vụ, chữ ký lô không hợp lệ. | Từ chối toàn bộ lô. |
| Tổng kiểm soát | Tổng số tiền khai báo không khớp tổng các dòng, số dòng khai báo sai. | Từ chối toàn bộ lô hoặc yêu cầu xác nhận lại theo quy tắc. |
| Điều kiện tài khoản nguồn | Tài khoản bị khóa ghi Nợ, không đủ quyền hoặc không được dùng cho dịch vụ. | Có thể ảnh hưởng toàn lô. |
| Lỗi dữ liệu một dòng | Sai số tài khoản nhận, thiếu tên người hưởng, đồng tiền không được hỗ trợ. | Từ chối dòng đó nếu chế độ cho phép một phần. |
| Điều kiện người hưởng | Tài khoản đóng, cấm Ghi Có hoặc thông tin người hưởng không khớp. | Từ chối hoặc chờ riêng dòng đó. |
| Hạn mức từng lệnh | Một giao dịch vượt hạn mức mỗi lần. | Từ chối dòng vượt ngưỡng. |
| Hạn mức tổng/ngày | Tổng lô vượt hạn mức tổ chức hoặc hạn mức trong ngày. | Có thể chặn toàn lô hoặc chỉ xử lý theo quy tắc phân bổ đã công bố. |

Nếu lỗi nằm ở cấu trúc chung hoặc quyền của người gửi, không nên tiếp tục xử lý từng dòng như thể lô hợp lệ. Nếu lỗi chỉ ở một dòng và khách hàng đã chọn chế độ thành công một phần, các dòng hợp lệ có thể tiếp tục được xử lý.

### 3.1. Tổng kiểm soát

Hồ sơ lô nên có tổng số dòng và tổng tiền theo từng đồng tiền. Ngân hàng tính lại từ các dòng nhận được và so sánh với giá trị khách hàng khai báo.

Ví dụ, lô khai báo 10 dòng, tổng 100.000.000 VND. Khi đọc được chỉ 9 dòng với tổng 90.000.000 VND, ngân hàng không được tự giả định dòng thứ mười không quan trọng. Cần từ chối lô hoặc yêu cầu khách hàng gửi lại đúng nội dung theo quy tắc.

Không cộng trực tiếp tổng tiền VND và USD thành một tổng danh nghĩa. Nếu lô nhiều đồng tiền, kiểm tra riêng từng đồng tiền và quy đổi hạn mức theo tỷ giá/quy tắc được công bố.

### 3.2. Kiểm tra từng dòng

Mỗi dòng được kiểm tra tài khoản nhận, tên người hưởng, đồng tiền, số tiền, trạng thái nhận, hạn mức và dữ liệu cần thiết cho tuyến thanh toán. Một dòng không hợp lệ phải có mã lý do cụ thể để khách hàng sửa đúng nội dung.

Không sửa âm thầm số tiền, tài khoản nhận hoặc tên người hưởng trong tệp. Nếu cần thay đổi, khách hàng phải xác nhận nội dung mới theo quy tắc và dòng đó phải được nhận diện là chỉ thị mới hoặc phiên bản sửa đổi hợp lệ.

## 4. Nguồn tiền, số dư và giữ chỗ cho cả lô

Một lô có nhiều giao dịch nhưng thường dùng chung một tài khoản nguồn. Ngân hàng phải tránh việc nhiều dòng cùng sử dụng một số dư cũ và làm tổng Ghi Nợ vượt số tiền khả dụng.

### 4.1. Số tiền cần có

Tổng nhu cầu nguồn tiền có thể gồm:

\[
\text{Nhu cầu nguồn} =
\sum \text{Số tiền chuyển}
+ \sum \text{Phí do người gửi chịu}
+ \text{Khoản thu khác hợp lệ}
\]

Chỉ cộng các khoản phí thực sự được thu từ tài khoản nguồn. Phí người hưởng chịu hoặc phí đã khấu trừ ở ngân hàng nhận không được cộng vào số tiền ghi Nợ nguồn nếu điều khoản không yêu cầu.

Nếu lô có nhiều đồng tiền, phải tính nhu cầu theo từng đồng tiền. Không dùng tổng quy đổi báo cáo làm số dư khả dụng để ghi Nợ.

### 4.2. Hai cách quản lý nguồn tiền

| Cách quản lý | Cách thực hiện | Điểm cần xác định |
|---|---|---|
| Giữ chỗ tổng lô | Giữ chỗ tổng số tiền dự kiến trước khi chạy các dòng. | Khi dòng bị từ chối, giải phóng đúng phần giữ chỗ của dòng đó; phần thành công chuyển sang ghi Nợ. |
| Kiểm tra và giữ chỗ từng dòng | Mỗi dòng được kiểm tra trên số dư đã cập nhật và giữ chỗ riêng. | Thứ tự xử lý, ưu tiên, cách xử lý khi các dòng cùng cạnh tranh nguồn tiền. |

Nếu giữ chỗ tổng lô, tổng giữ chỗ phải khớp tổng các dòng đủ điều kiện cộng phí liên quan. Khi một dòng bị từ chối, giải phóng phần của dòng đó; không giữ toàn bộ số tiền lô đến khi khách hàng yêu cầu.

Nếu xử lý từng dòng, ngân hàng phải bảo đảm mỗi lần giữ chỗ cập nhật số dư khả dụng trước khi xét dòng kế tiếp. Không để hai dòng cùng đọc số dư ban đầu và đều được chấp nhận vượt tổng số tiền có thể chi.

### 4.3. Không đủ tiền cho toàn bộ lô

Trong chế độ thành công một phần, nếu tổng lô vượt số dư khả dụng, ngân hàng cần áp dụng quy tắc phân bổ đã công bố. Có thể từ chối từng dòng không đủ tiền theo thứ tự xử lý; có thể yêu cầu đủ tiền cho toàn lô trước khi bắt đầu; hoặc áp dụng mức ưu tiên theo hợp đồng.

Không tự chọn thứ tự ưu tiên tùy tiện. Nếu thứ tự tệp quyết định dòng nào được thực hiện trước, phải công bố và lưu thứ tự đó. Nếu ngân hàng yêu cầu đủ nguồn cho toàn bộ lô, thiếu tiền có thể là lỗi cấp lô và không xử lý một phần.

### 4.4. Số dư thay đổi trước ngày thực hiện

Với lô được lập trước và thực hiện vào ngày sau, số dư tại thời điểm tải lô chưa chắc còn đủ vào ngày thực hiện. Ngân hàng phải quy định có giữ chỗ từ lúc tiếp nhận hay chỉ kiểm tra lại tại ngày chạy.

Nếu đã giữ chỗ hợp lệ, số tiền đó không được dùng cho giao dịch khác trong thời gian giữ. Nếu không giữ chỗ, tại ngày thực hiện phải kiểm tra lại số dư khả dụng và hạn mức; dòng không đủ tiền được xử lý theo chế độ lô.

## 5. Lịch thực hiện và thời điểm chốt lô

Lệnh theo lịch hoặc lô có thể được gửi trước ngày thực hiện. Hồ sơ phải xác định thời điểm lô được chấp nhận, thời điểm khóa sửa đổi và ngày ngân hàng thực hiện.

| Mốc | Ý nghĩa |
|---|---|
| Ngày tạo lô | Khách hàng lập và tải danh sách lệnh. |
| Ngày duyệt lô | Người có thẩm quyền xác nhận tổng lô và nội dung. |
| Ngày chốt sửa đổi | Mốc sau đó khách hàng không thể sửa dòng theo quy tắc thông thường. |
| Ngày thực hiện | Ngày ngân hàng bắt đầu xử lý các giao dịch. |
| Giờ cắt | Thời điểm cuối nhận lô để thực hiện trong ngày hoặc chu kỳ đó. |
| Ngày giá trị | Ngày tiền được ghi nhận hiệu lực theo tuyến và sản phẩm. |
| Ngày quyết toán | Ngày nghĩa vụ thanh toán liên ngân hàng được quyết toán. |

Nếu khách hàng sửa một dòng sau khi lô đã duyệt, cần xác định có phải duyệt lại toàn lô hay chỉ dòng đó. Không tự thay đổi người hưởng hoặc số tiền sau khi lệnh đã được chấp nhận.

### 5.1. Ngày nghỉ và giờ cắt

Nếu ngày thực hiện rơi vào ngày nghỉ hoặc tuyến thanh toán không hoạt động, ngân hàng phải áp dụng lịch được công bố: chuyển sang ngày làm việc tiếp theo, từ chối lịch hoặc yêu cầu khách hàng chọn ngày mới. Cần phân biệt ngày xử lý với ngày giá trị.

Không mặc định mọi lệnh trong lô có cùng ngày giá trị nếu chúng đi qua các tuyến hoặc ngân hàng nhận khác nhau.

### 5.2. Lệnh định kỳ được sinh thành lô

Với lệnh trả lương hoặc thanh toán định kỳ, mỗi kỳ có thể sinh một lô mới từ cấu hình đã đăng ký. Ngân hàng phải lưu phiên bản danh sách người hưởng, số tiền, ngày chạy và lịch sử thay đổi. Không dùng lại trạng thái thành công của kỳ trước để đánh dấu kỳ hiện tại thành công.

## 6. Trạng thái của lô và từng giao dịch

Cần có trạng thái riêng ở hai cấp. Trạng thái tổng hợp phải được tính từ kết quả của các giao dịch thành phần và không được ghi đè trạng thái chi tiết.

### 6.1. Trạng thái lô

| Trạng thái lô | Ý nghĩa |
|---|---|
| Mới tạo | Lô được nhập nhưng chưa gửi/duyệt. |
| Đang xác thực | Kiểm tra cấu trúc, quyền, tổng số dòng và tổng tiền. |
| Chờ phê duyệt | Đã kiểm tra ban đầu nhưng chưa có đủ xác nhận. |
| Đã duyệt | Lô được chấp nhận theo quyền và lịch. |
| Đang thực hiện | Các dòng đang được xử lý. |
| Đang xử lý một phần | Một số dòng đã có kết quả, các dòng khác còn chờ. |
| Hoàn tất thành công | Tất cả dòng được xử lý thành công. |
| Hoàn tất một phần | Có ít nhất một dòng thành công và ít nhất một dòng bị từ chối/không thực hiện; không còn dòng chờ theo quy tắc kết thúc. |
| Hoàn tất bị từ chối | Không có dòng nào được thực hiện và lô bị từ chối theo quy tắc. |
| Chờ tra soát | Có giao dịch chưa rõ kết quả hoặc tiền chưa được đối soát. |
| Đã hủy | Lô bị hủy hợp lệ trước khi các giao dịch không thể dừng. |

### 6.2. Trạng thái từng giao dịch

| Trạng thái dòng | Ý nghĩa | Ảnh hưởng số dư |
|---|---|---|
| Hợp lệ | Dòng vượt qua kiểm tra ban đầu. | Chưa nhất thiết giữ chỗ hoặc ghi Nợ. |
| Bị từ chối | Dòng không đáp ứng điều kiện. | Không ghi Nợ cuối cùng; giải phóng giữ chỗ nếu có. |
| Đã giữ chỗ | Nguồn tiền dành riêng cho dòng. | Khả dụng giảm, sổ cái chưa nhất thiết đổi. |
| Đã ghi Nợ | Tài khoản nguồn đã giảm. | Sổ cái nguồn giảm theo bút toán. |
| Đã gửi thanh toán | Dòng đã được gửi ra tuyến. | Chưa đủ để kết luận đã quyết toán. |
| Đang chờ | Chưa có kết quả cuối. | Giữ trạng thái và tiền liên quan; không gửi lại bằng mã mới. |
| Thành công | Dòng hoàn tất theo định nghĩa sản phẩm/tuyến. | Ghi Nợ nguồn và nghĩa vụ thanh toán/đích được xác nhận. |
| Trả lại | Dòng đã được xử lý nhưng tiền quay lại theo giao dịch return. | Phát sinh khoản trả riêng; không xóa lịch sử thành công ban đầu. |
| Đã hoàn khách hàng | Tiền được ghi Có lại nguồn theo căn cứ. | Số dư nguồn tăng theo số tiền hoàn thực tế. |

Một lô chỉ được đánh dấu hoàn tất một phần khi các dòng đã đạt trạng thái kết thúc theo quy tắc. Nếu còn dòng đang chờ thanh toán hoặc tra soát, lô phải thể hiện còn xử lý, không đóng như đã hoàn tất hoàn toàn.

### 6.3. Phân biệt bị từ chối với đang chờ

Dòng bị từ chối có kết quả cuối theo mã lý do. Dòng đang chờ chưa có kết quả cuối. Không đưa dòng timeout vào danh sách từ chối chỉ để chốt báo cáo; cần tra cứu tuyến trước khi kết luận.

## 7. Xử lý một phần thành công, một phần bị từ chối

Ví dụ một lô có 10 giao dịch, tổng 100.000.000 VND:

- 7 giao dịch thành công, tổng 72.000.000 VND.
- 2 giao dịch bị từ chối, tổng 18.000.000 VND.
- 1 giao dịch đang chờ, số tiền 10.000.000 VND.

Ở thời điểm này, lô đang xử lý một phần/chờ kết quả, chưa phải hoàn tất một phần cuối cùng nếu giao dịch thứ mười chưa có kết quả. Khi dòng chờ được xác nhận thành công hoặc bị từ chối, lô mới có thể chuyển sang trạng thái hoàn tất một phần.

### 7.1. Kết quả ở cấp dòng

Mỗi dòng cần trả về:

- Mã dòng/mã giao dịch.
- Trạng thái hiện tại và trạng thái cuối nếu có.
- Mã lý do từ chối hoặc mã tham chiếu thanh toán.
- Số tiền đã ghi Nợ, đã thanh toán, đã trả lại hoặc còn chờ.
- Phí đã thu hoặc được hoàn.
- Ngày giá trị và thời điểm cập nhật.
- Hành động tiếp theo nếu khách hàng được phép sửa/gửi lại.

Không chỉ trả một thông báo “lô có lỗi”. Khách hàng cần biết dòng nào thành công, dòng nào bị từ chối và dòng nào còn chờ.

### 7.2. Giao dịch thành công không bị đảo vì dòng khác bị từ chối

Trong chế độ thành công một phần, giao dịch đã hoàn tất giữ trạng thái thành công. Các dòng bị từ chối được xử lý riêng. Không đảo giao dịch thành công để làm toàn lô trở về trạng thái ban đầu, trừ khi có một nghiệp vụ thu hồi/hoàn trả riêng với căn cứ.

### 7.3. Sửa và gửi lại các dòng bị từ chối

Khách hàng có thể sửa thông tin sai và gửi lại dòng bị từ chối theo quy tắc dịch vụ. Bản sửa phải có dấu vết nội dung cũ/mới, người xác nhận và mã giao dịch mới hoặc phiên bản mới theo cơ chế của ngân hàng.

Không sửa trực tiếp dòng đã thành công. Nếu khách hàng muốn chuyển thêm tiền hoặc đổi người hưởng sau khi lệnh đã thành công, đó là một chỉ thị mới.

### 7.4. Dòng đang chờ không được gửi lại như lệnh mới

Nếu một dòng timeout sau khi đã ghi Nợ hoặc gửi ra tuyến, phải tra cứu mã giao dịch gốc. Chỉ khi có kết quả từ chối cuối hoặc xác nhận chưa thực hiện mới cho phép tạo lệnh thay thế theo quy tắc. Nếu chưa rõ kết quả, giữ trạng thái chờ.

## 8. Bút toán cho lô có kết quả hỗn hợp

Bút toán phải được ghi nhận theo từng giao dịch thành phần hoặc theo cấu trúc tổng hợp có thể truy vết đến từng dòng. Trạng thái lô không thay thế bút toán của từng giao dịch.

### 8.1. Ví dụ ba dòng: hai thành công, một bị từ chối

Lô có ba lệnh từ tài khoản doanh nghiệp A:

| Dòng | Người hưởng | Số tiền | Kết quả |
|---|---|---:|---|
| 001 | B | 10.000.000 VND | Thành công |
| 002 | C | 15.000.000 VND | Bị từ chối do tài khoản nhận không hợp lệ |
| 003 | D | 5.000.000 VND | Thành công |
| **Tổng** |  | **30.000.000 VND** |  |

Số tiền thực hiện thành công là 15.000.000 VND. Số tiền bị từ chối là 15.000.000 VND. Nếu dòng 002 chưa từng bị ghi Nợ, tổng ghi Nợ khách hàng chỉ là 15 triệu đồng. Nếu ngân hàng đã giữ chỗ 30 triệu đồng trước khi chạy, phải giải phóng 15 triệu đồng của dòng 002 và chuyển 15 triệu đồng của hai dòng thành công sang ghi Nợ theo quy tắc.

### 8.2. Bút toán cho từng dòng thành công

Giả sử ngân hàng ghi Nợ tài khoản thanh toán của A và ghi nhận nghĩa vụ thanh toán cho hai người hưởng:

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Nghĩa vụ tiền gửi khách hàng A | 15.000.000 |  |
| Khoản phải trả thanh toán/nghĩa vụ chuyển tiền |  | 15.000.000 |

Khi từng lệnh được quyết toán/ghi Có đích, khoản phải trả được tất toán theo từng mã giao dịch. Nếu là chuyển nội bộ, bên Có có thể là nghĩa vụ tiền gửi của người hưởng theo bút toán chuyển nội bộ.

### 8.3. Dòng bị từ chối trước khi ghi Nợ

Với dòng 002 bị từ chối trước ghi Nợ:

- Không ghi Nợ tài khoản A cho 15 triệu đồng của dòng này.
- Không ghi Có tài khoản người hưởng C.
- Giải phóng khoản giữ chỗ của dòng nếu đã tạo.
- Giải phóng phần hạn mức tạm giữ theo quy tắc.
- Không thu phí chuyển tiền thành công nếu chưa phát sinh sự kiện tính phí.
- Lưu mã lý do từ chối và trạng thái cuối.

### 8.4. Dòng bị từ chối sau khi đã ghi Nợ

Nếu dòng đã ghi Nợ nguồn rồi mới nhận được từ chối cuối từ tuyến, ngân hàng phải ghi nhận khoản hoàn hoặc khoản phải trả chờ hoàn. Ví dụ:

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Khoản phải trả thanh toán/chờ xử lý | 15.000.000 |  |
| Nghĩa vụ tiền gửi khách hàng A |  | 15.000.000 |

Bút toán chỉ áp dụng nếu khoản phải trả thanh toán chưa được quyết toán ra ngoài. Nếu tiền đã rời tài khoản thanh toán và được trả lại sau đó, cần ghi nhận tiền trả về trước rồi mới hoàn khách hàng theo dòng tiền thực tế.

### 8.5. Phí theo từng dòng và phí theo lô

Phải phân biệt phí tính trên từng giao dịch thành công, phí xử lý từng dòng, phí nộp tệp và phí dịch vụ theo tháng. Nếu biểu phí quy định thu phí theo giao dịch thành công, chỉ các dòng thành công chịu phí đó. Nếu có phí tiếp nhận lô cố định, phí có thể phát sinh theo sự kiện tiếp nhận dù một số dòng bị từ chối, nếu điều khoản quy định.

Không phân bổ phí theo tổng số dòng thành công nếu biểu phí không quy định. Phí phải có mã, căn cứ và bên chịu phí.

## 9. Hạn mức và quyền phê duyệt ở cấp lô và cấp dòng

Lô có thể tiêu thụ nhiều loại hạn mức cùng lúc.

| Hạn mức | Cách kiểm tra |
|---|---|
| Hạn mức mỗi giao dịch | Kiểm tra từng dòng có vượt mức tối đa không. |
| Hạn mức tổng lô | Tổng tiền của các dòng được chấp nhận trong cùng lô. |
| Hạn mức ngày của khách hàng | Cộng các giao dịch đã thực hiện và các khoản đã giữ chỗ theo quy tắc. |
| Hạn mức người lập/người duyệt | Quyền theo vai trò và cấp phê duyệt của người thao tác. |
| Hạn mức tài khoản nguồn | Khả năng ghi Nợ của tài khoản và hạn mức thấu chi nếu có. |
| Hạn mức nhận của người hưởng | Giới hạn nhận tiền theo tài khoản, kênh hoặc sản phẩm. |
| Hạn mức theo tuyến | Giới hạn của hệ thống thanh toán hoặc ngân hàng nhận. |

### 9.1. Phê duyệt lô không thay thế kiểm tra từng dòng

Người duyệt có thể xác nhận tổng lô nhưng từng dòng vẫn phải đáp ứng điều kiện người hưởng, tài khoản nhận, đồng tiền và hạn mức. Phê duyệt tổng không làm hợp lệ một dòng sai tài khoản hoặc vượt hạn mức giao dịch.

### 9.2. Tổng lô vượt hạn mức

Nếu hạn mức tổng lô là 500 triệu đồng nhưng lô khai báo 550 triệu đồng, ngân hàng phải áp dụng quy tắc: từ chối toàn lô, yêu cầu chia lô hoặc xử lý một phần theo thứ tự được công bố. Không tự cắt giảm số tiền các dòng để đưa tổng xuống dưới hạn mức.

Nếu chia lô, mỗi lô mới phải có mã và phê duyệt tương ứng; các dòng đã được xử lý không được đưa vào lô mới như giao dịch chưa thực hiện.

### 9.3. Hạn mức bị thay đổi trước ngày chạy

Lô được duyệt hôm nay nhưng chạy ngày mai có thể gặp hạn mức đã thay đổi. Hợp đồng cần xác định kiểm tra hạn mức tại thời điểm duyệt, thời điểm thực hiện hay cả hai. Nếu phải kiểm tra lại ngày chạy, các dòng vượt hạn mức mới phải có kết quả rõ ràng; không âm thầm thay đổi thứ tự hoặc số tiền.

## 10. Phí và số tiền thực ghi Nợ

Phí có thể tính theo lô, theo dòng, theo tuyến hoặc theo kết quả. Khách hàng cần biết số tiền nào đã bị trừ và vì sao.

| Loại phí | Sự kiện có thể phát sinh | Cách xử lý trong lô một phần |
|---|---|---|
| Phí nộp/tiếp nhận lô | Ngân hàng tiếp nhận và xử lý tệp hợp lệ. | Có thể thu một lần theo lô nếu biểu phí quy định. |
| Phí chuyển tiền từng dòng | Giao dịch thành phần được thực hiện theo điều kiện tính phí. | Tính riêng theo dòng; không nhân phí cho dòng retry. |
| Phí giao dịch bị từ chối | Chỉ khi biểu phí có phí xử lý/từ chối riêng. | Ghi riêng mã lý do và sự kiện tính phí. |
| Phí ngân hàng trung gian | Theo tuyến và lựa chọn phí. | Gắn với giao dịch thành phần bị khấu trừ. |
| Phí sửa/hủy/tra soát | Khi khách hàng yêu cầu dịch vụ có thu phí và đủ điều kiện. | Không tự thu chỉ vì dòng bị lỗi do ngân hàng. |

Tổng ghi Nợ tài khoản nguồn cần được giải thích:

\[
\text{Tổng ghi Nợ} =
\text{Tổng tiền các dòng đã ghi Nợ}
+ \text{Phí hợp lệ thu từ nguồn}
- \text{Khoản hoàn đã ghi Có}
\]

Không cộng dòng bị từ chối chưa ghi Nợ vào tổng tiền đã thực hiện. Không tính phí hai lần cho cùng một dòng do khách hàng gửi lại lô hoặc ngân hàng chạy lại batch.

## 11. Phân biệt gửi lại cả lô, gửi lại dòng và hai lệnh hợp lệ

Đây là điểm quan trọng để tránh ghi Nợ hai lần trên cùng một tài khoản nguồn.

**Gửi lại cùng một lô** là cùng mã lô và cùng nội dung đã được ngân hàng tiếp nhận. Nếu 7 dòng đã thành công, 2 dòng bị từ chối và 1 dòng còn chờ, lần gửi lại không được tạo lại 7 giao dịch thành công. Ngân hàng phải trả trạng thái hiện hữu của từng dòng và tiếp tục tra cứu dòng đang chờ.

**Gửi lại một dòng** là cùng mã giao dịch thành phần và cùng nội dung đã xác nhận. Ngân hàng trả trạng thái của dòng gốc; không tạo khoản ghi Nợ, phí hoặc hạn mức lần hai.

**Hai lệnh hợp lệ** là hai dòng có mã giao dịch riêng và hai chỉ thị được xác nhận riêng. Cùng tài khoản nguồn, cùng người hưởng, cùng số tiền không đủ để coi là retry.

| Tình huống | Cách nhận diện | Kết quả |
|---|---|---|
| Cùng mã lô, cùng tệp được gửi lại | Mã lô và nội dung/phiên bản trùng. | Không tạo batch thực hiện thứ hai; trả báo cáo trạng thái lô gốc. |
| Cùng mã lô nhưng nội dung thay đổi | Mã lô trùng nhưng tổng tiền hoặc dòng lệnh khác. | Từ chối xung đột; yêu cầu phiên bản/lô mới có xác nhận. |
| Cùng mã dòng được gửi lại | Mã giao dịch thành phần và nội dung cốt lõi trùng. | Trả trạng thái dòng gốc; không ghi Nợ/phí lần hai. |
| Hai dòng riêng cùng người hưởng và số tiền | Hai mã dòng và hai xác nhận riêng. | Xử lý như hai giao dịch độc lập nếu đủ điều kiện. |
| Dòng bị từ chối được sửa và gửi lại | Có nội dung mới và xác nhận mới; liên kết dòng bị từ chối cũ. | Xử lý theo cơ chế sửa/phiên bản hoặc lệnh mới; giữ lịch sử cũ. |
| Dòng đang timeout được gửi lại bằng mã mới | Chưa rõ kết quả của lệnh gốc. | Tra cứu lệnh gốc trước; không tạo lệnh mới có nguy cơ thanh toán trùng. |

### 11.1. Ví dụ gửi lại lô sau kết quả một phần

Lô L có 10 dòng. Sau xử lý:

- Dòng 001–007 thành công.
- Dòng 008–009 bị từ chối.
- Dòng 010 đang chờ kết quả.

Khách hàng tải lại cùng lô L vì chưa nhận được báo cáo. Ngân hàng phải trả lại trạng thái 001–009 và tiếp tục tra cứu 010. Không ghi Nợ lại bảy dòng thành công. Hai dòng bị từ chối chỉ được gửi lại sau khi khách hàng sửa và xác nhận theo quy tắc. Dòng 010 không được gửi bằng mã mới khi chưa biết kết quả gốc.

### 11.2. Ví dụ hai dòng hợp lệ cùng trừ tiền một tài khoản

Tài khoản nguồn có 100 triệu đồng khả dụng. Lô có hai dòng riêng, mỗi dòng chuyển 30 triệu đồng cho cùng người hưởng, nhưng có hai mã giao dịch và hai chỉ thị riêng. Nếu cả hai được phê duyệt, tổng 60 triệu đồng có thể được giữ chỗ/ghi Nợ. Đây là hai giao dịch hợp lệ, không phải retry.

Nếu cùng một dòng 30 triệu đồng được gửi lại cùng mã do timeout, chỉ một lần giữ chỗ/ghi Nợ được phép.

### 11.3. Retry từng dòng bị từ chối

Nếu dòng bị từ chối là kết quả cuối do sai số tài khoản, khách hàng cần sửa thông tin và xác nhận chỉ thị mới. Không sửa nội dung dưới cùng mã giao dịch nếu cơ chế định danh yêu cầu nội dung bất biến. Dòng cũ giữ trạng thái bị từ chối; dòng mới liên kết với dòng cũ để kiểm tra lịch sử.

## 12. Giao dịch chưa rõ kết quả trong lô

Một lô có thể có các dòng đã thành công, bị từ chối và chưa rõ kết quả. Dòng timeout không được mặc định là bị từ chối.

| Tình huống | Cách xử lý |
|---|---|
| Lô đã được tiếp nhận nhưng chưa bắt đầu chạy | Giữ trạng thái đã tiếp nhận/chờ lịch; chưa ghi Nợ. |
| Một dòng đã giữ chỗ nhưng chưa ghi Nợ | Tra cứu lệnh gốc; tiếp tục hoặc giải phóng đúng một lần. |
| Đã ghi Nợ nhưng chưa có phản hồi tuyến | Giữ trạng thái chờ; tra cứu theo mã giao dịch và tham chiếu thanh toán. |
| Một số dòng thành công, một số timeout | Giữ trạng thái lô đang xử lý một phần; không chạy lại các dòng thành công. |
| Tuyến trả về kết quả muộn | Cập nhật đúng dòng gốc và tính lại trạng thái tổng hợp lô. |
| Dòng bị từ chối nhưng có bút toán Ghi Nợ | Kiểm tra trạng thái quyết toán; hoàn hoặc chuyển khoản chờ theo bằng chứng. |
| Batch chạy lại sau khi tiến trình bị gián đoạn | Đối chiếu từng mã dòng và bút toán đã có; chỉ tiếp tục dòng chưa xử lý. |

### 12.1. Không đóng lô khi còn dòng chưa rõ kết quả

Lô có thể báo “đã xử lý một phần, còn một dòng chờ” nhưng không nên báo “hoàn tất một phần” nếu định nghĩa hoàn tất yêu cầu mọi dòng có kết quả cuối. Báo cáo phải hiển thị số dòng chờ, số tiền chờ và tuổi của giao dịch.

### 12.2. Tra soát và thời hạn

Mỗi dòng chờ cần có mã giao dịch, mã tham chiếu, thời điểm gửi, trạng thái đã biết, số tiền đã ghi Nợ, số tiền đã quyết toán và người phụ trách. Thời hạn tra soát theo tuyến thanh toán và SLA sản phẩm. Không tự đặt một thời hạn chung cho mọi ngân hàng nhận.

## 13. Xử lý ngày thực hiện, ngày nghỉ và thay đổi lệnh

Lô theo lịch có thể được tạo trước ngày chạy. Trong thời gian chờ, khách hàng có thể yêu cầu sửa, hủy hoặc tạm dừng. Quyền thay đổi phụ thuộc trạng thái của lô và từng dòng.

| Trạng thái | Có thể thay đổi? | Cách xử lý |
|---|---|---|
| Mới tạo, chưa duyệt | Có thể sửa toàn bộ theo quyền. | Lưu phiên bản mới và phê duyệt. |
| Đã duyệt, chưa đến giờ chốt | Có thể sửa nếu sản phẩm cho phép. | Yêu cầu phê duyệt lại phần thay đổi. |
| Đã chốt, chưa xử lý | Chỉ sửa/hủy theo quy trình ngoại lệ. | Kiểm tra quyền và xác nhận hủy thành công. |
| Đang xử lý | Chỉ can thiệp các dòng chưa được chấp nhận nếu tuyến cho phép. | Không sửa dòng đã ghi Nợ/đã gửi. |
| Một số dòng thành công, số còn lại bị từ chối | Chỉ xử lý riêng các dòng bị từ chối hoặc chờ. | Không sửa hoặc chạy lại dòng thành công. |
| Đã hoàn tất | Không sửa lịch sử. | Giao dịch mới hoặc nghiệp vụ điều chỉnh/thu hồi riêng. |

Nếu ngày chạy rơi vào ngày nghỉ, ngân hàng áp dụng lịch đã thỏa thuận. Các dòng đi qua tuyến khác nhau có thể có ngày giá trị và thời điểm quyết toán khác nhau. Báo cáo lô phải giữ kết quả riêng cho từng dòng.

## 14. Đối soát kết quả lô

Đối soát phải thực hiện ở cấp lô và cấp giao dịch. Tổng lô giúp kiểm tra toàn cảnh; từng dòng chứng minh tiền đã đi đâu.

### 14.1. Bảng đối soát tổng

Với mỗi đồng tiền, cần đối chiếu:

- Tổng số dòng đầu vào.
- Tổng số tiền đầu vào.
- Số dòng thành công và tổng tiền thành công.
- Số dòng bị từ chối và tổng tiền bị từ chối.
- Số dòng đang chờ và tổng tiền đang chờ.
- Số dòng đã trả lại/hoàn và tổng tiền thực trả.
- Tổng phí đã thu, phí được hoàn và phí còn chờ.
- Tổng tiền ghi Nợ tài khoản nguồn.

Với một đồng tiền và một phạm vi lô:

\[
\text{Tổng tiền đầu vào} =
\text{Tiền dòng thành công}
+ \text{Tiền dòng bị từ chối}
+ \text{Tiền dòng đang chờ}
\]

Đây là phương trình phân loại giá trị lệnh ban đầu, không phải phương trình dòng tiền đã ghi sổ. Khi một dòng thành công rồi bị trả lại, phải báo cáo riêng số tiền thành công ban đầu và số tiền return; không chuyển dòng đó thành “bị từ chối ban đầu”.

### 14.2. Đối soát dòng tiền ghi sổ

Tổng ghi Nợ nguồn phải đối chiếu với số tiền các dòng đã ghi Nợ, trừ/ cộng các bút toán hoàn tương ứng, cộng phí thu hợp lệ. Dòng bị từ chối trước ghi Nợ không được nằm trong tổng ghi Nợ cuối.

Các dòng thành công phải khớp mã bút toán, mã tham chiếu thanh toán và kết quả của ngân hàng nhận. Dòng đang chờ phải có khoản tiền/giữ chỗ tương ứng và người xử lý.

### 14.3. Đối soát từng dòng

| Trường | Nguồn đối chiếu | Mục tiêu |
|---|---|---|
| Mã lô/mã dòng | Tệp gốc và hệ thống ngân hàng. | Nhận diện đúng giao dịch. |
| Tài khoản nguồn | Hồ sơ lô và sổ phụ nguồn. | Xác định tài khoản bị ghi Nợ. |
| Người hưởng/tài khoản đích | Tệp, phản hồi tuyến và sổ phụ đích nếu có. | Xác định đúng nơi nhận. |
| Số tiền/đồng tiền | Tệp gốc, bút toán, thông điệp thanh toán. | Đối chiếu số tiền gốc và thực tế. |
| Phí | Biểu phí, hồ sơ phí và bút toán. | Xác định phí đúng sự kiện và bên chịu. |
| Trạng thái | Nhật ký giao dịch, phản hồi tuyến và báo cáo đối tác. | Xác định kết quả cuối hoặc lý do chờ. |
| Ngày giá trị | Lệnh, bút toán và báo cáo quyết toán. | Xác định ngày có hiệu lực. |

Không ghép dòng chỉ theo số tiền và tên người hưởng. Hai dòng cùng người hưởng và cùng số tiền có thể là hai chỉ thị riêng.

## 15. Báo cáo kết quả và thông báo khách hàng

Báo cáo lô phải nêu trạng thái tổng hợp và cho phép xem chi tiết từng dòng.

| Trường báo cáo | Nội dung |
|---|---|
| Mã lô | Định danh duy nhất để tra cứu. |
| Tổng số dòng/tổng tiền | Theo từng đồng tiền. |
| Số dòng thành công/tổng tiền | Có mã tham chiếu và ngày giá trị. |
| Số dòng bị từ chối/tổng tiền | Có mã lý do và hướng sửa nếu được phép. |
| Số dòng đang chờ/tổng tiền | Có thời điểm cập nhật và trạng thái tra soát. |
| Phí đã thu/được hoàn | Phân biệt phí lô và phí từng giao dịch. |
| Tổng ghi Nợ thực tế | Số tiền nguồn đã giảm sau các bút toán. |
| Tệp chi tiết kết quả | Mỗi dòng gắn mã gốc, trạng thái và lý do. |

Không chỉ gửi tổng số dòng thành công. Khách hàng cần có báo cáo chi tiết để đối chiếu lương, công nợ hoặc khoản chi của từng người hưởng.

### 15.1. Thông báo thành công một phần

Thông báo cần nêu rõ: có bao nhiêu dòng thành công, bao nhiêu dòng bị từ chối, bao nhiêu dòng đang chờ; tổng tiền theo từng trạng thái; phí đã thu; và nơi tra cứu lý do từng dòng.

Không gọi toàn bộ lô là “thất bại” nếu đã có giao dịch thành công. Cũng không gọi “thành công” nếu còn dòng chờ hoặc bị từ chối.

### 15.2. Bảo toàn lịch sử

Báo cáo sau khi khách hàng sửa dòng bị từ chối phải liên kết được với lô ban đầu. Lịch sử cần thể hiện dòng cũ bị từ chối, dòng sửa mới, ai xác nhận và kết quả mới. Không ghi đè báo cáo cũ làm mất bằng chứng lô đã từng có kết quả một phần.

## 16. Ngoại lệ thường gặp

| Ngoại lệ | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Tệp sai tổng số dòng | Số dòng khai báo khác số dòng đọc được. | Từ chối lô hoặc yêu cầu gửi lại đúng tệp trước khi xử lý. |
| Tổng tiền khai báo không khớp | Tổng kiểm soát khác tổng các dòng. | Không tự sửa; yêu cầu xác nhận lại. |
| Một dòng sai tài khoản nhận | Các dòng khác hợp lệ. | Từ chối dòng sai nếu chế độ cho phép một phần. |
| Tài khoản nguồn bị khóa ghi Nợ | Không thể trích tiền cho lô. | Chặn toàn lô hoặc xử lý theo phạm vi được phép; không ghi Nợ một phần trái hợp đồng. |
| Thiếu số dư cho toàn bộ lô | Tổng tiền và phí vượt khả dụng. | Áp dụng quy tắc phân bổ/đủ nguồn đã công bố. |
| Một dòng vượt hạn mức | Dòng có số tiền vượt giới hạn mỗi giao dịch. | Từ chối dòng đó hoặc yêu cầu phê duyệt bổ sung nếu sản phẩm cho phép. |
| Hạn mức tổng lô vượt ngưỡng | Tổng giá trị vượt hạn mức tổ chức. | Từ chối lô/chia lô theo quy tắc; không tự giảm số tiền. |
| Một ngân hàng nhận ngừng dịch vụ | Các dòng cùng tuyến có thể bị ảnh hưởng. | Giữ/từ chối các dòng theo phản hồi thực tế; không kết luận các tuyến khác thất bại. |
| Một số dòng timeout | Không có phản hồi cuối. | Giữ trạng thái chờ, tra cứu từng mã; không gửi lại cả lô bằng mã mới. |
| Batch bị chạy lại | Dòng thành công có nguy cơ được xử lý lại. | Nhận diện mã lô và mã dòng; chỉ tiếp tục phần chưa xử lý. |
| Hai dòng hợp lệ cùng số tiền bị coi là trùng | Có hai mã dòng và hai xác nhận. | Xử lý riêng; không loại một dòng chỉ vì giống nội dung. |
| Dòng thành công sau đó bị return | Có giao dịch trả lại riêng. | Giữ lịch sử thành công và ghi nhận return; không đổi thành reject ban đầu. |
| Phí bị thu trên dòng bị từ chối | Phí thành công xuất hiện dù không có giao dịch thành công. | Kiểm tra sự kiện tính phí và hoàn khoản thu sai nếu cần. |

## 17. Tải cao, độ trễ và tính đúng của số dư

Lô lớn có thể tạo nhiều lệnh cùng ghi Nợ một tài khoản nguồn, đồng thời gửi đến nhiều ngân hàng nhận. Khi batch chạy theo lịch, các lệnh có thể cạnh tranh số dư với giao dịch khác của doanh nghiệp.

### 17.1. Không để vượt số dư nguồn

Nếu tài khoản nguồn có 500 triệu đồng khả dụng và lô có tổng 450 triệu đồng, trong khi một giao dịch khác ghi Nợ 100 triệu đồng trước khi lô được thực hiện, số dư còn lại không đủ cho toàn lô. Ngân hàng phải kiểm tra lại số dư tại mốc đã thỏa thuận và áp dụng chính sách lô: giữ chỗ trước, yêu cầu đủ tiền toàn lô hoặc xử lý từng dòng theo thứ tự được công bố.

Không để mỗi dòng kiểm tra cùng số dư 500 triệu đồng rồi tất cả cùng được chấp nhận vượt khả năng chi trả.

### 17.2. Một dòng không được ghi Nợ hai lần

Mỗi giao dịch thành phần cần một kết quả kinh tế duy nhất. Nếu batch bị gửi lại hoặc tiến trình chạy lại, các dòng đã ghi Nợ/đã thanh toán phải trả trạng thái gốc. Dòng đang chờ phải được tra cứu; dòng bị từ chối có thể được sửa theo quy tắc; dòng mới có mã riêng.

### 17.3. Cập nhật trạng thái tổng hợp

Khi kết quả từng dòng đến không cùng lúc, trạng thái lô phải cập nhật theo dữ liệu đã xác nhận. Không đánh dấu hoàn tất khi còn dòng chờ. Không đổi thành thất bại toàn bộ khi có dòng thành công.

### 17.4. Độ trễ và SLA

Cần xác định SLA cho:

- Tiếp nhận và kiểm tra cấu trúc lô.
- Kiểm tra quyền, hạn mức và số dư nguồn.
- Phê duyệt lô.
- Xử lý từng dòng và ghi Nợ.
- Gửi lệnh, nhận phản hồi và xác nhận quyết toán.
- Tổng hợp báo cáo kết quả.
- Tra soát các dòng chưa rõ kết quả.

Theo dõi P95/P99, tỷ lệ dòng hoàn tất đúng SLA, tỷ lệ dòng bị từ chối đúng lý do, số tiền đang chờ, tuổi của dòng chờ và thời gian tạo báo cáo cuối. SLA tiếp nhận tệp không đồng nghĩa SLA xử lý xong tất cả giao dịch.

### 17.5. Đối soát khi batch timeout

Nếu batch timeout ở cấp tổng nhưng một số dòng đã xử lý, ngân hàng phải tra cứu từng mã dòng. Không chạy lại toàn bộ lô như lệnh mới. Khi nhận kết quả muộn, cập nhật đúng dòng gốc và tính lại trạng thái tổng hợp lô. Mọi khoản chưa rõ phải có người phụ trách và thời hạn tra soát.

## 18. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra lô có kết quả hỗn hợp trong chế độ cho phép thành công một phần. Với chế độ toàn bộ hoặc không xử lý, phải có ca kiểm thử riêng chứng minh không ghi nhận kết quả một phần trái hợp đồng.

| Mã | Tình huống | Kết quả bắt buộc |
|---|---|---|
| AC-01 | Lô có 10 dòng, 7 dòng hợp lệ, 3 dòng sai thông tin người hưởng. | 7 dòng được xử lý; 3 dòng bị từ chối riêng; báo cáo lô thể hiện hoàn tất một phần khi không còn dòng chờ. |
| AC-02 | Một dòng bị từ chối do tài khoản nhận đóng. | Không Ghi Có đích; nếu chưa ghi Nợ nguồn thì không phát sinh Ghi Nợ; lưu mã lý do. |
| AC-03 | Một dòng bị từ chối trước khi ghi Nợ nhưng đã được giữ chỗ. | Giải phóng đúng khoản giữ chỗ; số dư khả dụng được phục hồi một lần. |
| AC-04 | Một dòng đã ghi Nợ rồi nhận từ chối cuối từ tuyến. | Ghi nhận khoản chờ/hoàn theo trạng thái; không báo thành công và không bỏ sót bút toán hoàn. |
| AC-05 | Một số dòng thành công, một dòng timeout. | Lô ở trạng thái đang xử lý một phần/chờ; không đóng hoàn tất và không gửi lại dòng thành công. |
| AC-06 | Dòng timeout sau khi đã ghi Nợ. | Tra cứu mã giao dịch gốc; không tạo lệnh mới hoặc ghi Nợ lần hai. |
| AC-07 | Cùng mã lô và cùng nội dung được tải lại. | Trả trạng thái lô gốc; không tạo thêm các giao dịch thành phần. |
| AC-08 | Cùng mã lô nhưng tổng tiền hoặc nội dung dòng thay đổi. | Từ chối xung đột hoặc yêu cầu phiên bản mới; không ghi đè lịch sử lô cũ. |
| AC-09 | Cùng mã dòng bị gửi lại. | Chỉ một lần giữ chỗ/ghi Nợ/phí; trả trạng thái dòng gốc. |
| AC-10 | Hai dòng riêng cùng tài khoản nguồn, người hưởng và số tiền. | Hai mã dòng và hai xác nhận riêng được xử lý độc lập; không gộp thành retry. |
| AC-11 | Một dòng bị từ chối được khách hàng sửa và gửi lại. | Dòng cũ giữ trạng thái từ chối; dòng sửa có phiên bản/mã mới và liên kết lịch sử. |
| AC-12 | Tổng lô khai báo không khớp tổng các dòng. | Từ chối lô hoặc yêu cầu xác nhận lại theo quy tắc; không tự điều chỉnh tổng. |
| AC-13 | Một dòng vượt hạn mức giao dịch. | Dòng đó bị từ chối hoặc chuyển phê duyệt theo sản phẩm; các dòng khác xử lý theo chế độ lô. |
| AC-14 | Tổng lô vượt hạn mức tổ chức. | Áp dụng đúng quy tắc chặn/chia lô; không tự giảm số tiền từng dòng. |
| AC-15 | Số dư đủ khi tải lô nhưng thiếu vào ngày thực hiện. | Kiểm tra tại mốc đã thỏa thuận; xử lý toàn lô hoặc từng dòng theo chính sách nguồn tiền. |
| AC-16 | Giữ chỗ tổng lô rồi một số dòng bị từ chối. | Chuyển phần thành công sang ghi Nợ và giải phóng chính xác phần giữ chỗ của dòng bị từ chối. |
| AC-17 | Phí được thu theo giao dịch thành công. | Chỉ thu cho dòng đủ điều kiện tính phí; không thu hai lần do retry. |
| AC-18 | Phí tiếp nhận lô cố định và phí từng dòng cùng tồn tại. | Tính riêng từng loại theo biểu phí; báo cáo phân biệt phí lô và phí dòng. |
| AC-19 | Lô có nhiều đồng tiền. | Tổng tiền và số dư được kiểm tra riêng từng đồng tiền; hạn mức quy đổi dùng đúng tỷ giá/quy tắc. |
| AC-20 | Lô được cấu hình toàn bộ hoặc không xử lý nhưng có một dòng không hợp lệ. | Không thực hiện một phần trái cam kết; từ chối toàn lô hoặc yêu cầu sửa trước khi chạy. |
| AC-21 | Lô chạy qua ngày nghỉ/giờ cắt của các tuyến khác nhau. | Mỗi dòng có ngày xử lý/ngày giá trị theo tuyến; báo cáo không gộp sai trạng thái. |
| AC-22 | Batch bị chạy lại sau khi một số dòng đã thành công. | Chỉ tiếp tục dòng chưa xử lý; không ghi Nợ/Ghi Có lại dòng thành công. |
| AC-23 | Một dòng thành công sau đó bị trả lại. | Giữ lịch sử thành công ban đầu; ghi nhận return riêng và hoàn tiền theo số thực nhận. |
| AC-24 | Đối soát cuối ngày lô có thành công, từ chối và chờ. | Tổng số dòng/tiền theo trạng thái khớp đầu vào; ghi Nợ, phí, hoàn và khoản chờ khớp từng dòng. |
| AC-25 | Tải cao với nhiều lô cùng trích một tài khoản nguồn. | Số dư và hạn mức được cập nhật nhất quán; không vượt nguồn; P95/P99 đạt SLA; không ghi trùng. |
| AC-26 | Người lập tải lô nhưng người duyệt chưa đủ quyền/hạn mức. | Không thực hiện lô; lưu trạng thái chờ/từ chối phê duyệt và không ghi Nợ. |

Một ca nghiệm thu cần lưu mã lô, phiên bản nội dung, tài khoản nguồn, tổng tiền theo đồng tiền, người lập/duyệt, mã dòng, người hưởng, số tiền, phí, trạng thái, mã lý do, mã tham chiếu, bút toán và kết quả đối soát. Với retry, phải chứng minh cùng mã lô/dòng không tạo thêm giao dịch kinh tế. Với hai lệnh độc lập, phải có hai mã và hai xác nhận riêng.

## 19. Checklist rà soát lô có kết quả hỗn hợp

- Lô dùng chế độ thành công một phần, toàn bộ hoặc không xử lý, hay xử lý theo nhóm?
- Hồ sơ lô có mã, tổng số dòng, tổng tiền từng đồng tiền và ngày thực hiện không?
- Tổng khai báo có khớp với các dòng thực nhận không?
- Tài khoản nguồn có quyền ghi Nợ, đủ số dư và hạn mức tại đúng thời điểm không?
- Ngân hàng giữ chỗ tổng lô hay giữ chỗ từng dòng?
- Dòng nào thành công, dòng nào bị từ chối, dòng nào còn chờ?
- Lý do từ chối có gắn với từng mã giao dịch không?
- Dòng thành công có bút toán và tham chiếu thanh toán riêng không?
- Dòng bị từ chối đã giải phóng giữ chỗ và hạn mức chưa?
- Phí lô và phí từng giao dịch được tính đúng sự kiện chưa?
- Retry cả lô hoặc retry một dòng có tránh ghi Nợ/phí lần hai không?
- Hai dòng độc lập cùng số tiền có được giữ riêng không?
- Dòng timeout đã được tra cứu bằng mã gốc chưa?
- Báo cáo tổng có khớp chi tiết từng dòng và số tiền thực ghi Nợ không?
- Các dòng đang chờ có người xử lý, thời hạn và số tiền được theo dõi không?

Lô chỉ được coi là hoàn tất một phần khi ngân hàng xác định được kết quả cuối của từng dòng, bảo toàn các giao dịch đã thành công, từ chối đúng các dòng không đủ điều kiện và giải thích được mọi khoản tiền đang chờ. Báo cáo tổng hợp phải khớp với bút toán, phí và trạng thái từng giao dịch. Nhờ đó, khách hàng có thể sửa đúng các dòng bị từ chối mà không làm phát sinh giao dịch trùng hoặc ghi Nợ lại các khoản đã thành công.

