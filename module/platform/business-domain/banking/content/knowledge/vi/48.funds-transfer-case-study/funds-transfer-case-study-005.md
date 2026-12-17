# Xử lý lô chuyển tiền có kết quả thành công từng phần

Case study mô phỏng một doanh nghiệp gửi một lô gồm nhiều lệnh chuyển tiền đến các người thụ hưởng tại ngân hàng khác. Ngân hàng tiếp nhận và kiểm tra toàn file, sau đó xử lý từng dòng độc lập. Kết quả của lô có thể gồm dòng thành công, dòng bị từ chối và dòng chưa rõ kết quả do timeout sau khi đã ghi Nợ tài khoản nguồn và gửi thông điệp thanh toán.

Một file được tiếp nhận không có nghĩa mọi dòng trong file đã được chấp nhận. Một dòng bị từ chối không làm các dòng hợp lệ khác tự động thất bại. Một dòng đã ghi Nợ nhưng chưa có phản hồi clearing cũng không được xem là thất bại hoặc thành công khi chưa có bằng chứng cuối. Ngân hàng phải theo dõi trạng thái ở cả cấp lô và cấp từng lệnh, đồng thời bảo đảm số dư, hạn mức, phí, bút toán và kết quả đối soát nhất quán.

Các doanh nghiệp, tài khoản, người thụ hưởng, mã tham chiếu và số liệu trong bài đều là giả lập. Quy tắc hạn mức, phê duyệt, biểu phí và thời gian xử lý được nêu như giả định của case, không phải quy định chung áp dụng cho mọi ngân hàng.

## 1. Mục tiêu thực hành

Sau khi xử lý case, người học cần:

- Phân biệt trạng thái tiếp nhận file, xác thực file, chấp nhận xử lý lô và kết quả của từng dòng.
- Xác định quyền lập, quyền phê duyệt và điều kiện hiệu lực của phê duyệt cho cả lô.
- Kiểm tra hạn mức mỗi giao dịch, hạn mức lô, hạn mức ngày và số dư khả dụng.
- Tính số tiền đã ghi Nợ, phí, số dư sổ cái và số dư khả dụng sau khi xử lý một phần.
- Lập bút toán cho dòng thành công, dòng pending sau khi ghi Nợ và dòng bị từ chối trước ghi Nợ.
- Phân biệt retry cùng lệnh với hai lệnh hợp lệ có mã yêu cầu riêng.
- Xác định cách tra soát dòng pending/unknown và điều kiện hoàn tiền.
- Đối chiếu tổng tiền file, tổng tiền thành công, thất bại, pending và các khoản clearing.
- Xác định yêu cầu SLA, p95/p99, tính đúng số dư và kiểm soát tải cao.

## 2. Bối cảnh doanh nghiệp và tài khoản nguồn

Công ty Minh An sử dụng tài khoản thanh toán doanh nghiệp tại Ngân hàng A để trả tiền cho năm nhà cung cấp. Bộ phận kế toán lập file chuyển tiền từ hệ thống quản trị doanh nghiệp và gửi qua ngân hàng số doanh nghiệp.

### 2.1. Hồ sơ doanh nghiệp

| Trường | Dữ liệu giả lập |
|---|---|
| Tên khách hàng | Công ty Minh An |
| Mã khách hàng | CIF-CORP-0100 |
| Tài khoản nguồn | DDA-CORP-0100 |
| Đồng tiền | VND |
| Trạng thái tài khoản | Hoạt động |
| Kênh giao dịch | Ngân hàng số doanh nghiệp |
| Quyền lập lệnh | Nhân viên kế toán được ủy quyền |
| Quyền phê duyệt | Hai người ký độc lập theo hồ sơ ủy quyền |
| Thấu chi | Không có |
| Hạn chế tài khoản | Không có phong tỏa trong tình huống |

### 2.2. Số dư đầu và các khoản hạn chế

Tại thời điểm trước khi gửi lô:

| Chỉ tiêu | Số tiền |
|---|---:|
| Số dư sổ cái DDA-CORP-0100 | 1.200.000.000 VND |
| Hold từ một giao dịch thẻ đã được cấp phép trước đó | 100.000.000 VND |
| Phong tỏa khác | 0 VND |
| Số dư khả dụng | 1.100.000.000 VND |

Khoản hold 100 triệu là giao dịch riêng đã được chấp nhận trước đó và vẫn còn hiệu lực. Khoản này tiếp tục làm giảm số dư khả dụng trong suốt case; không thuộc lô chuyển tiền đang xét và không được ghi Nợ lại khi xử lý lô.

## 3. Chính sách hạn mức và phê duyệt giả định

Ngân hàng A áp dụng các quy tắc sau cho khách hàng doanh nghiệp trong case:

| Loại kiểm soát | Giới hạn/điều kiện |
|---|---|
| Hạn mức mỗi dòng chuyển tiền | Tối đa 400.000.000 VND |
| Hạn mức tổng giá trị một file | Tối đa 1.000.000.000 VND |
| Hạn mức chuyển tiền trong ngày | 1.500.000.000 VND |
| Đã sử dụng hạn mức ngày trước lô này | 400.000.000 VND |
| Số người phê duyệt cho file trên 500 triệu | Hai người ký độc lập |
| Quyền người lập | Được tạo và gửi file, không được tự phê duyệt |
| Quyền người duyệt | Mỗi người có thẩm quyền phê duyệt file đến 1 tỷ VND |
| Phí chuyển tiền | 5.500 VND cho mỗi dòng thành công |
| Thời điểm thu phí | Khi dòng có kết quả thành công cuối cùng |

Hạn mức ngày tính trên số tiền gốc của các dòng được ngân hàng chấp nhận xử lý; dòng pending tiếp tục chiếm hạn mức cho đến khi có kết quả cuối. Dòng bị từ chối trước khi chấp nhận không tính vào hạn mức đã sử dụng. Phí không tính vào hạn mức chuyển tiền trong case này.

Phê duyệt gắn với nội dung file đã ký: mã file, tổng số dòng, tổng số tiền, đồng tiền, tài khoản nguồn và nội dung từng người thụ hưởng. Nếu sửa bất kỳ dòng nào sau khi ký, file phải được xác thực/phê duyệt lại theo quy tắc. Người lập không được tự phê duyệt file do mình tạo.

## 4. Dữ liệu lô chuyển tiền

Kế toán tạo file có mã BATCH-MA-20261215-001 vào ngày nghiệp vụ 15/12. File có năm dòng, tất cả bằng VND.

| Mã dòng | Người thụ hưởng | Ngân hàng nhận | Số tiền | Thông tin ban đầu |
|---|---|---|---:|---|
| TX-001 | Công ty An Phát | Ngân hàng B | 250.000.000 | Tài khoản nhận hợp lệ |
| TX-002 | Công ty Bình Minh | Ngân hàng C | 180.000.000 | Tài khoản nhận hợp lệ |
| TX-003 | Công ty Cường Thịnh | Ngân hàng B | 120.000.000 | Số tài khoản nhận sai định dạng/không tồn tại |
| TX-004 | Công ty Đại Lộc | Ngân hàng D | 300.000.000 | Thông tin hợp lệ; kết quả clearing chưa rõ sau khi gửi |
| TX-005 | Công ty Đông Hải | Ngân hàng C | 90.000.000 | Tài khoản nhận hợp lệ |
| **Tổng file** | | | **940.000.000** | **5 dòng** |

Tổng giá trị file là 940 triệu VND, thấp hơn hạn mức file 1 tỷ. Mỗi dòng đều dưới hạn mức mỗi giao dịch 400 triệu. File được hai người ký độc lập phê duyệt vì tổng giá trị vượt ngưỡng 500 triệu.

### 4.1. Kết quả xử lý được ghi nhận

Sau khi file qua kiểm tra cấu trúc và chữ ký, ngân hàng xử lý từng dòng:

| Mã dòng | Kết quả | Sự kiện đã xảy ra | Tác động tài chính |
|---|---|---|---|
| TX-001 | Thành công | Đã ghi Nợ nguồn, gửi clearing và nhận xác nhận quyết toán | Ghi Nợ khách hàng 250 triệu |
| TX-002 | Thành công | Đã ghi Nợ nguồn, gửi clearing và nhận xác nhận quyết toán | Ghi Nợ khách hàng 180 triệu |
| TX-003 | Từ chối | Kiểm tra người thụ hưởng thất bại trước khi ghi Nợ | Không ghi Nợ, không thu phí |
| TX-004 | Pending/unknown | Đã ghi Nợ nguồn, ghi nhận phải trả clearing, gửi thông điệp; timeout trước phản hồi cuối | Ghi Nợ khách hàng 300 triệu; 300 triệu còn ở khoản phải trả clearing |
| TX-005 | Thành công | Đã ghi Nợ nguồn, gửi clearing và nhận xác nhận quyết toán | Ghi Nợ khách hàng 90 triệu |

Như vậy:

- Thành công cuối cùng: 3 dòng, tổng 520.000.000 VND.
- Từ chối trước ghi Nợ: 1 dòng, tổng 120.000.000 VND.
- Pending/unknown sau khi ghi Nợ: 1 dòng, tổng 300.000.000 VND.
- Đã được chấp nhận xử lý: 4 dòng, tổng 820.000.000 VND.
- Tổng file gửi lên: 940.000.000 VND.

File có kết quả xử lý một phần. Trạng thái tổng của lô không được hiển thị là toàn bộ thành công.

## 5. Trạng thái ở cấp file và cấp từng dòng

### 5.1. Vòng đời file

| Trạng thái file | Ý nghĩa |
|---|---|
| Received | Ngân hàng đã nhận file và cấp mã lô |
| Validating | Đang kiểm tra cấu trúc, chữ ký, quyền, tổng tiền và số dòng |
| Rejected | File không đạt điều kiện cấp lô; chưa xử lý các dòng |
| Accepted for processing | File đủ điều kiện để xử lý các dòng; chưa có nghĩa mọi dòng thành công |
| Processing | Các dòng đang được xử lý |
| Partially completed | Có ít nhất một dòng thành công và ít nhất một dòng thất bại/pending |
| Completed | Tất cả dòng đã có kết quả cuối và file được đối soát hoàn tất |
| Completed with exceptions | Tất cả dòng đã có kết quả cuối nhưng còn các dòng bị từ chối/hoàn cần được thể hiện trong báo cáo |
| Reconciliation pending | Kết quả từng dòng chưa khép được với clearing/GL hoặc sao kê |

Trong tình huống, file đi qua Received, Validating, Accepted for processing, Processing và Partially completed. Do TX-004 chưa có kết quả cuối, file chưa được coi là Completed.

### 5.2. Vòng đời từng dòng

| Trạng thái dòng | Ý nghĩa nghiệp vụ |
|---|---|
| Received | Dòng đã được nhận trong file |
| Validation failed | Dữ liệu dòng không hợp lệ, chưa chấp nhận xử lý |
| Rejected | Ngân hàng từ chối dòng trước khi phát sinh tác động tài chính |
| Accepted | Dòng đủ điều kiện và được nhận xử lý |
| Debit posted | Tài khoản nguồn đã bị ghi Nợ |
| Sent to clearing | Đã gửi chỉ thị sang hệ thống thanh toán |
| Pending/unknown | Chưa có kết quả cuối đáng tin cậy |
| Settled/success | Đã có bằng chứng hoàn tất theo quy tắc của kênh |
| Failed | Có kết quả thất bại cuối cùng |
| Returned/refunded | Tiền đã được hoàn và ghi nhận lại theo quy trình |

Một dòng có thể đi qua nhiều trạng thái. Hệ thống cần lưu lịch sử trạng thái và thời điểm thay đổi, không chỉ lưu trạng thái hiện tại.

### 5.3. Quy tắc hiển thị cho doanh nghiệp

Màn hình kết quả lô cần hiển thị:

- Tổng số dòng và tổng giá trị file.
- Số dòng/giá trị thành công.
- Số dòng/giá trị bị từ chối.
- Số dòng/giá trị pending/unknown.
- Phí đã thu và phí chưa phát sinh.
- Số tiền đã ghi Nợ tài khoản nguồn.
- Số tiền còn ở clearing/chờ quyết toán.
- Mã tham chiếu của từng dòng.

Không hiển thị “Lô thành công” nếu còn TX-004 chưa có kết quả cuối. Cách diễn đạt phù hợp là “Đã xử lý một phần: 3 thành công, 1 từ chối, 1 đang chờ xác nhận”.

## 6. Kiểm tra file, quyền và hạn mức

### 6.1. Kiểm tra cấp file

Ngân hàng kiểm tra:

- Định dạng file và phiên bản mẫu được hỗ trợ.
- Kiểm tra mã file: nếu mã đã tồn tại và nội dung trùng khớp, trả trạng thái của lô gốc; nếu cùng mã nhưng nội dung khác, từ chối do xung đột mã.
- Tài khoản nguồn và đồng tiền phù hợp.
- Tổng số dòng và tổng số tiền khớp dữ liệu file.
- Chữ ký/phê duyệt đủ số lượng và đúng người.
- Nội dung phê duyệt gắn với đúng phiên bản file.
- Tổng giá trị file không vượt 1 tỷ VND.
- Tài khoản nguồn đủ điều kiện sử dụng kênh batch.

Nếu kiểm tra cấp file thất bại, toàn file có thể bị từ chối trước khi xử lý dòng. Khi đó không có dòng nào được ghi Nợ.

### 6.2. Kiểm tra cấp dòng

Sau khi file được nhận xử lý, từng dòng được kiểm tra riêng:

- Mã dòng duy nhất trong file.
- Người thụ hưởng, ngân hàng nhận và tài khoản nhận hợp lệ.
- Số tiền dương, đúng đồng tiền và không vượt 400 triệu.
- Tài khoản nguồn còn đủ số dư khả dụng khi đến lượt xử lý.
- Hạn mức ngày còn đủ.
- Không trùng mã yêu cầu gốc đã được xử lý.
- Không vi phạm hạn chế, phong tỏa hoặc quy tắc tuân thủ áp dụng.

TX-003 bị từ chối ở bước kiểm tra người thụ hưởng. Do chưa được chấp nhận và chưa ghi Nợ, dòng này không làm thay đổi số dư tài khoản nguồn.

### 6.3. Kiểm tra hạn mức ngày

Trước lô, khách hàng đã sử dụng 400 triệu trong hạn mức ngày 1,5 tỷ. Trong lô:

\[
250 + 180 + 300 + 90 = 820\ triệu\ VND
\]

TX-003 bị từ chối nên không tính vào số tiền được chấp nhận. TX-004 pending vẫn chiếm hạn mức vì ngân hàng đã chấp nhận và ghi Nợ; chưa có kết quả cuối để giải phóng nghĩa vụ.

\[
400 + 820 = 1.220\ triệu\ VND
\]

Hạn mức còn lại trong ngày khi TX-004 còn pending:

\[
1.500 - 1.220 = 280\ triệu\ VND
\]

Nếu TX-004 có kết quả thất bại cuối cùng và khoản chuyển được hủy/hoàn hợp lệ, phần 300 triệu được giải phóng khỏi hạn mức theo quy tắc case. Khi đó hạn mức đã dùng còn 920 triệu và phần còn lại là 580 triệu.

### 6.4. Quyền phê duyệt

File 940 triệu vượt ngưỡng 500 triệu nên cần hai chữ ký. Trước khi xử lý, ngân hàng xác nhận:

- Người lập có quyền tạo file nhưng không tự phê duyệt.
- Hai người duyệt khác nhau, có ủy quyền còn hiệu lực.
- Mỗi người có giới hạn phê duyệt đủ cho file theo quy định case.
- Hai chữ ký cùng gắn với đúng mã file, tổng tiền và nội dung từng dòng.
- Không có dòng nào bị sửa sau phê duyệt.

Nếu TX-003 bị thay bằng tài khoản người thụ hưởng mới sau khi ký, nội dung file đã phê duyệt không còn khớp. File hoặc dòng sửa đổi phải được xử lý theo cơ chế phê duyệt lại; không tự thay dữ liệu người nhận sau phê duyệt.

## 7. Tác động số dư tài khoản nguồn

### 7.1. Tổng số tiền đã ghi Nợ

Các dòng thành công TX-001, TX-002 và TX-005 có tổng:

\[
250 + 180 + 90 = 520\ triệu\ VND
\]

TX-004 đã ghi Nợ 300 triệu dù kết quả clearing chưa rõ. Tổng tiền gốc đã ghi Nợ tài khoản nguồn:

\[
520 + 300 = 820\ triệu\ VND
\]

TX-003 không được ghi Nợ.

### 7.2. Phí chuyển tiền

Phí 5.500 VND chỉ thu cho mỗi dòng có kết quả thành công cuối cùng. Ba dòng TX-001, TX-002 và TX-005 đã thành công:

\[
3 \times 5.500 = 16.500\ VND
\]

TX-004 chưa có kết quả cuối nên chưa thu phí trong case. TX-003 bị từ chối trước ghi Nợ nên không thu phí.

### 7.3. Số dư sổ cái sau xử lý một phần

| Thành phần | Số tiền |
|---|---:|
| Số dư sổ cái đầu | 1.200.000.000 |
| Ghi Nợ 3 dòng thành công | (520.000.000) |
| Ghi Nợ dòng pending TX-004 | (300.000.000) |
| Phí 3 dòng thành công | (16.500) |
| **Số dư sổ cái hiện tại** | **379.983.500** |

Khoản hold 100 triệu từ giao dịch thẻ trước đó vẫn còn hiệu lực:

\[
379.983.500 - 100.000.000 = 279.983.500\ VND
\]

Số dư khả dụng hiện tại là 279.983.500 VND. Không trừ thêm 300 triệu pending lần nữa khỏi số dư khả dụng vì TX-004 đã được ghi Nợ vào sổ cái. Không cộng 120 triệu TX-003 vì dòng đó bị từ chối trước khi ghi Nợ.

### 7.4. Bảng tổng hợp trạng thái và tác động

| Nhóm kết quả | Số dòng | Tiền gốc | Đã ghi Nợ nguồn | Phí đã thu |
|---|---:|---:|---:|---:|
| Thành công | 3 | 520.000.000 | 520.000.000 | 16.500 |
| Từ chối trước ghi Nợ | 1 | 120.000.000 | 0 | 0 |
| Pending sau ghi Nợ | 1 | 300.000.000 | 300.000.000 | 0 |
| **Tổng** | **5** | **940.000.000** | **820.000.000** | **16.500** |

Số tiền 820 triệu đã ghi Nợ gồm 520 triệu thành công và 300 triệu pending. Chỉ 520 triệu được xác nhận quyết toán thành công tại thời điểm báo cáo.

## 8. Bút toán ngân hàng

Các bút toán minh họa đứng trên sổ ngân hàng. Tên tài khoản GL cụ thể phải theo hệ thống tài khoản của ngân hàng.

### 8.1. Ghi Nợ và ghi nhận phải trả clearing cho TX-001, TX-002, TX-005

Tổng ba dòng thành công là 520 triệu:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng | 520.000.000 | |
| Phải trả thanh toán liên ngân hàng | | 520.000.000 |

Khi clearing xác nhận quyết toán:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán liên ngân hàng | 520.000.000 | |
| Tiền gửi/dự trữ tại ngân hàng trung ương | | 520.000.000 |

Sau khi quyết toán, phần phải trả clearing tương ứng ba dòng thành công được tất toán.

### 8.2. Ghi Nợ và ghi nhận phải trả clearing cho TX-004 pending

Vì case xác định TX-004 đã ghi Nợ nguồn và đã gửi thông điệp ra clearing trước khi timeout:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng | 300.000.000 | |
| Phải trả thanh toán liên ngân hàng | | 300.000.000 |

Khoản phải trả clearing 300 triệu tiếp tục tồn tại. Không ghi Nợ khách hàng lần hai khi tra cứu hoặc gửi lại thông điệp cùng mã gốc.

### 8.3. Thu phí ba dòng thành công

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng | 16.500 | |
| Thu nhập phí dịch vụ thanh toán | | 16.500 |

Nếu chính sách ngân hàng yêu cầu thuế hoặc tài khoản thu phí riêng, phải tách theo biểu phí thực tế. Case giả định phí 5.500 là số tiền cuối cùng khách hàng bị thu, không xét thêm thuế.

### 8.4. Dòng TX-003 bị từ chối trước ghi Nợ

Không có bút toán Nợ tài khoản khách hàng, không có bút toán Có clearing và không có phí. Chỉ lưu kết quả từ chối cùng lý do dữ liệu người thụ hưởng không hợp lệ.

Không tạo bút toán đảo cho TX-003 vì chưa có bút toán gốc để đảo.

## 9. Xử lý TX-004 pending/unknown

TX-004 đã được ngân hàng chấp nhận, ghi Nợ 300 triệu và gửi sang hệ thống thanh toán. Sau đó kết nối timeout trước khi nhận phản hồi cuối.

### 9.1. Trạng thái cần giữ

- Mã dòng: TX-004.
- Mã lô: BATCH-MA-20261215-001.
- Mã yêu cầu gốc/idempotency key: giữ nguyên.
- Số tiền: 300.000.000 VND.
- Sổ chi tiết nguồn: đã ghi Nợ.
- GL: đã ghi Nợ tiền gửi khách hàng và ghi Có phải trả clearing.
- Clearing: đã gửi, chưa có kết quả cuối.
- Phí: chưa thu theo giả định của case.
- Hạn mức ngày: 300 triệu tiếp tục bị chiếm cho đến khi có kết quả cuối.

Trạng thái khách hàng/doanh nghiệp nhìn thấy là đang xử lý/chờ xác nhận. Không được hiển thị thành công chỉ vì tài khoản nguồn đã bị ghi Nợ; cũng không được hiển thị thất bại chỉ vì ngân hàng chưa nhận phản hồi.

### 9.2. Dữ liệu cần tra soát

- Mã lô và mã dòng.
- Mã yêu cầu gốc và mã thông điệp clearing.
- Tài khoản nguồn và thông tin người thụ hưởng đã được che phù hợp.
- Số tiền, đồng tiền, ngày hạch toán và ngày giá trị.
- Thời điểm chấp nhận, ghi Nợ và gửi thông điệp.
- Mã bút toán sổ chi tiết và GL.
- Trạng thái tài khoản phải trả clearing.
- Phản hồi từ hệ thống thanh toán/ngân hàng nhận.
- Sao kê tài khoản dự trữ/nostro nếu đã có quyết toán.
- Lịch sử retry và các lần tra cứu.

### 9.3. Nếu TX-004 được xác nhận thành công

Khi có bằng chứng clearing/settlement thành công, ngân hàng ghi giảm khoản phải trả clearing và ghi giảm tài sản thanh toán:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán liên ngân hàng | 300.000.000 | |
| Tiền gửi/dự trữ tại ngân hàng trung ương | | 300.000.000 |

Nếu biểu phí quy định thu phí khi thành công, ghi thêm phí 5.500:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng | 5.500 | |
| Thu nhập phí dịch vụ thanh toán | | 5.500 |

Không ghi Nợ gốc 300 triệu lần nữa vì đã ghi Nợ trước đó.

### 9.4. Nếu TX-004 bị từ chối cuối và tiền chưa quyết toán ra ngoài

Nếu có xác nhận thất bại cuối và khoản phải trả clearing bị hủy trước khi tiền rời tài khoản thanh toán:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả thanh toán liên ngân hàng | 300.000.000 | |
| Tiền gửi thanh toán khách hàng | | 300.000.000 |

Sau đó:

- Số dư sổ cái khách hàng tăng lại 300 triệu.
- Số dư khả dụng tăng lại 300 triệu, sau khi xét các hold khác.
- Hạn mức ngày giải phóng 300 triệu theo quy tắc.
- Không thu phí TX-004 theo giả định.
- Lưu mã tham chiếu giao dịch thất bại và bút toán hoàn.

### 9.5. Nếu tiền đã quyết toán rồi mới được hoàn

Nếu tiền đã rời tài khoản thanh toán của ngân hàng rồi sau đó ngân hàng nhận tiền hoàn, không dùng bút toán từ chối trước quyết toán. Khi tiền hoàn về:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi/dự trữ tại ngân hàng trung ương | 300.000.000 | |
| Phải trả hoàn tiền cho khách hàng | | 300.000.000 |

Khi ghi Có lại khách hàng:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải trả hoàn tiền cho khách hàng | 300.000.000 | |
| Tiền gửi thanh toán khách hàng | | 300.000.000 |

Chỉ ghi Có lại khách hàng khi có bằng chứng tiền hoàn về hoặc căn cứ xử lý được phê duyệt. Hồ sơ hoàn phải liên kết TX-004 và giữ lịch sử bút toán gốc.

## 10. Retry và hai lệnh hợp lệ

Trong giờ cao điểm, người lập file có thể gửi lại file do không nhận được phản hồi. Cũng có thể doanh nghiệp tạo một lệnh thanh toán mới có cùng số tiền và người nhận. Ngân hàng phải phân biệt hai tình huống.

**Retry cùng lệnh/lô:** cùng mã file hoặc mã yêu cầu gốc, cùng nội dung đã ký, cùng mã dòng và cùng thông tin thanh toán. Ngân hàng phải trả trạng thái hiện tại của lô/dòng; không tạo lại bút toán, không ghi Nợ lần hai, không thu phí lần hai và không gửi một chỉ thị thanh toán mới có tác động tài chính. Nếu mã file/mã dòng đã dùng nhưng payload hoặc nội dung người thụ hưởng/số tiền khác, ngân hàng phải từ chối do xung đột mã và yêu cầu lập chỉ thị mới cùng phê duyệt tương ứng.

**Hai lệnh hợp lệ:** doanh nghiệp tạo hai chỉ thị riêng, có mã yêu cầu riêng và phê duyệt hợp lệ cho từng nội dung. Hai lệnh có thể cùng người nhận, cùng số tiền nhưng phải được xử lý như hai giao dịch độc lập nếu khách hàng đã xác nhận riêng.

| Dấu hiệu | Retry cùng lệnh | Hai lệnh hợp lệ |
|---|---|---|
| Mã file/mã yêu cầu gốc | Cùng mã | Mã riêng |
| Mã dòng | Cùng mã dòng | Mã dòng riêng hoặc file riêng |
| Nội dung đã ký | Một chỉ thị được gửi lại | Hai chỉ thị được xác nhận riêng |
| Ghi Nợ | Một lần cho lệnh gốc | Mỗi lệnh một lần |
| Phí | Không thu lại | Thu theo từng lệnh thành công |
| Hạn mức | Không chiếm thêm do retry | Tính cho từng lệnh theo quy tắc |
| Đối soát | Nối mọi lần gửi về lệnh gốc | Đối chiếu từng mã riêng |

Ví dụ, TX-001 250 triệu đã được ghi Nợ và quyết toán nhưng phản hồi file bị timeout. Khi doanh nghiệp gửi lại cùng file và cùng mã TX-001, ngân hàng chỉ trả trạng thái thành công của giao dịch gốc. Nếu doanh nghiệp tạo TX-006 mới chuyển thêm 250 triệu và ký xác nhận riêng, TX-006 là lệnh thứ hai; ngân hàng kiểm tra lại số dư/hạn mức và ghi nhận riêng nếu đủ điều kiện.

Không coi hai dòng trùng người nhận/số tiền là retry nếu chúng có hai chỉ thị riêng. Không coi một file được gửi lại với cùng mã là một lô mới.

## 11. Đối soát lô và đối soát từng dòng

### 11.1. Đối soát số lượng và giá trị

Tại thời điểm báo cáo hiện tại:

| Nhóm | Số dòng | Giá trị |
|---|---:|---:|
| File nhận được | 5 | 940.000.000 |
| Được chấp nhận xử lý | 4 | 820.000.000 |
| Thành công cuối | 3 | 520.000.000 |
| Bị từ chối trước ghi Nợ | 1 | 120.000.000 |
| Pending/unknown sau ghi Nợ | 1 | 300.000.000 |

Kiểm tra:

\[
520.000.000 + 120.000.000 + 300.000.000 = 940.000.000
\]

Và:

\[
520.000.000 + 300.000.000 = 820.000.000
\]

Tổng file phải được giải thích đầy đủ bằng thành công, từ chối và pending. Tổng được chấp nhận bằng thành công cộng pending tại thời điểm chưa có kết quả cuối.

### 11.2. Đối soát tài khoản nguồn

Đối chiếu:

- Số dư đầu 1.200.000.000 VND.
- Ghi Nợ TX-001, TX-002, TX-005: 520.000.000 VND.
- Ghi Nợ TX-004 pending: 300.000.000 VND.
- Phí ba dòng thành công: 16.500 VND.
- Số dư sổ cái hiện tại: 379.983.500 VND.
- Hold độc lập còn hiệu lực: 100.000.000 VND.
- Số dư khả dụng: 279.983.500 VND.

TX-003 không có bút toán. Không được ghi nhận 120 triệu như một khoản phải trả clearing.

### 11.3. Đối soát GL và clearing

Tại thời điểm hiện tại, khoản phải trả thanh toán có thể được đối chiếu:

| Thành phần | Giá trị |
|---|---:|
| Phải trả clearing từ ba dòng đã thành công, chưa quyết toán nếu còn | Theo trạng thái từng dòng |
| Phải trả clearing TX-004 pending | 300.000.000 VND |
| Dòng bị từ chối TX-003 | 0 VND |

Trong case, TX-001, TX-002 và TX-005 đã có xác nhận quyết toán và khoản phải trả tương ứng đã được tất toán. Vì vậy số dư phải trả clearing còn lại liên quan đến lô là 300 triệu của TX-004.

Đối chiếu từng dòng theo mã tham chiếu, không chỉ so tổng tiền. Hai giao dịch khác nhau có thể có cùng số tiền; chỉ so tổng không phát hiện được một dòng bị thiếu và một dòng bị ghi trùng.

### 11.4. Điều kiện đóng lô

Lô chỉ được coi là đối soát hoàn tất khi:

- Mỗi dòng có kết quả cuối hoặc được tách thành case ngoại lệ có owner/SLA theo quy trình đóng kỳ.
- Tổng giá trị file được phân loại đủ thành thành công, từ chối, hoàn hoặc pending được kiểm soát.
- Mọi khoản đã ghi Nợ có đối ứng clearing/settlement hoặc bút toán hoàn hợp lệ.
- Phí chỉ thu đúng các dòng thuộc diện thu.
- Số dư tài khoản nguồn, GL, clearing và sao kê khớp.
- Không có dòng retry tạo thêm tác động tài chính.

Trong tình huống TX-004 vẫn pending, file chưa thể đóng như lô hoàn tất toàn bộ. Có thể chốt phần ba dòng thành công và một dòng bị từ chối, nhưng TX-004 phải tiếp tục theo dõi bằng mã giao dịch gốc.

## 12. Ngoại lệ và cách xử lý

| Ngoại lệ | Rủi ro | Cách xử lý |
|---|---|---|
| File sai cấu trúc | Không thể xác định dòng và tổng tiền | Từ chối toàn file trước xử lý; không ghi Nợ |
| Chữ ký không đủ | Giao dịch trái thẩm quyền | Từ chối file, ghi rõ người/ủy quyền thiếu |
| Nội dung file đổi sau ký | Phê duyệt không còn áp dụng cho nội dung mới | Yêu cầu ký lại file đã sửa |
| Một dòng sai người nhận | Chuyển sai tài khoản | Từ chối dòng trước ghi Nợ; các dòng khác tiếp tục nếu chính sách cho phép |
| Một dòng vượt hạn mức | Vượt quyền hoặc giới hạn sản phẩm | Từ chối dòng hoặc yêu cầu phê duyệt nâng hạn mức hợp lệ |
| Số dư không đủ ở thời điểm xử lý | Ghi Nợ vượt khả năng thanh toán | Kiểm tra số dư sau hold và các dòng đã được chấp nhận |
| Timeout trước ghi Nợ | Không rõ yêu cầu đã được nhận/chấp nhận | Tra cứu mã gốc; không tự tạo dòng mới |
| Timeout sau ghi Nợ | Có nguy cơ ghi Nợ trùng | Giữ pending/unknown, tra cứu clearing và GL |
| Retry cùng file | Xử lý lô hai lần | Dùng mã file/mã yêu cầu gốc để trả trạng thái cũ |
| Hai lệnh riêng bị gộp | Bỏ sót thanh toán hợp lệ | Kiểm tra mã yêu cầu và chỉ thị ký riêng |
| Clearing trả kết quả muộn | Lô bị đóng sai trạng thái | Giữ pending đến khi có bằng chứng cuối |
| Ngân hàng nhận từ chối sau ghi Nợ | Tiền khách hàng đã bị trừ nhưng không chuyển thành công | Đối chiếu tiền đã quyết toán hay chưa, hoàn theo đúng đường đi |
| Phí thu khi pending | Thu phí khi chưa có kết quả cuối theo giả định case | Hoàn/điều chỉnh phí nếu đã thu sai |
| Phí bị thu hai lần do retry | Sai số dư khách hàng | Đối chiếu mã dòng và mã phí, đảo phần trùng |
| Tổng file khớp nhưng từng dòng lệch | Che giấu dòng thiếu/trùng | Đối soát từng mã dòng và số tiền |
| Hold cũ bị giải phóng nhầm | Tăng số dư khả dụng sai | Chỉ giải phóng hold theo mã giao dịch và trạng thái của hold đó |

## 13. Yêu cầu khi tải cao

Trong ngày trả lương, cuối tháng hoặc kỳ thanh toán nhà cung cấp, nhiều file và nhiều dòng có thể được gửi đồng thời. Ngân hàng cần bảo đảm thời gian phản hồi nhưng không được hy sinh tính đúng số dư, hạn mức và kết quả từng dòng.

- **Độ trễ tiếp nhận file:** đo từ khi ngân hàng nhận đủ file đến khi trả mã lô; theo dõi p95/p99.
- **Độ trễ xác thực file:** đo thời gian kiểm tra chữ ký, quyền, tổng tiền, số dòng và hạn mức file.
- **Độ trễ xử lý từng dòng:** đo riêng thời gian kiểm tra, ghi Nợ, gửi clearing và nhận kết quả.
- **Kết quả từng dòng:** cập nhật thành công/từ chối/pending theo mã dòng; không đợi cả file mới phản hồi nếu kênh cho phép trả kết quả từng phần.
- **Tính đúng số dư:** mỗi dòng được chấp nhận phải giữ/ghi Nợ đúng một lần; các dòng đồng thời không được cùng sử dụng một phần số dư.
- **Hạn mức:** cập nhật hạn mức ngày theo các dòng đã chấp nhận; pending tiếp tục chiếm hạn mức đến khi có kết quả cuối theo chính sách.
- **Không ghi trùng:** cùng mã file/mã dòng/idempotency key không tạo lần ghi Nợ, phí hoặc clearing thứ hai.
- **Hai chỉ thị riêng:** hai dòng có mã riêng vẫn được xử lý riêng nếu khách hàng đã xác nhận độc lập; không gộp theo số tiền/người nhận.
- **Đối soát:** backlog clearing, dòng pending quá SLA và chênh lệch GL phải có owner, mã tham chiếu và tuổi tồn.
- **Khả năng truy vấn:** doanh nghiệp có thể truy vấn trạng thái lô và từng dòng ngay cả khi thông báo đẩy bị chậm.
- **Bảo vệ hệ thống:** nếu quá tải, ngân hàng có thể xếp hàng hoặc từ chối tiếp nhận theo quy tắc; không báo accepted nếu chưa bảo đảm được việc giữ tiền/hạn mức.

SLA cần tách tiếp nhận file, quyết định cấp file, quyết định từng dòng, cập nhật số dư, gửi clearing, nhận kết quả cuối và xử lý ngoại lệ. Báo cáo tải cao phải có p95/p99, tỷ lệ timeout, số dòng pending, giá trị pending, backlog clearing, tỷ lệ retry và số trường hợp ghi trùng/điều chỉnh.

## 14. Đề bài thực hành

Sử dụng dữ kiện case:

- Số dư sổ cái ban đầu: 1.200.000.000 VND.
- Hold cũ còn hiệu lực: 100.000.000 VND.
- Số dư khả dụng ban đầu: 1.100.000.000 VND.
- Hạn mức mỗi dòng: 400.000.000 VND.
- Hạn mức file: 1.000.000.000 VND.
- Hạn mức ngày: 1.500.000.000 VND; đã dùng 400.000.000 VND trước lô.
- File có năm dòng TX-001 đến TX-005 với tổng 940.000.000 VND như bảng ở mục 4.
- TX-001, TX-002 và TX-005 thành công; TX-003 bị từ chối trước ghi Nợ; TX-004 đã ghi Nợ 300 triệu và gửi clearing nhưng chưa có phản hồi cuối.
- Phí là 5.500 VND mỗi dòng thành công cuối cùng; chưa thu phí TX-004.

Hãy tự giải:

1. Xác định file có đạt hạn mức file không và cần bao nhiêu chữ ký phê duyệt.
2. Tính tổng tiền được chấp nhận xử lý, tổng thành công, tổng bị từ chối và tổng pending.
3. Tính số tiền gốc đã ghi Nợ và phí đã thu.
4. Tính số dư sổ cái và số dư khả dụng của tài khoản nguồn sau xử lý một phần.
5. Tính hạn mức ngày đã sử dụng và hạn mức còn lại khi TX-004 pending.
6. Lập bút toán cho ba dòng thành công, TX-004 pending và phí.
7. Nêu bút toán nếu TX-004 thành công; nếu bị từ chối trước quyết toán; nếu đã quyết toán rồi mới hoàn.
8. Nêu dữ liệu cần tra cứu trước khi gửi lại TX-004 sau timeout.
9. Phân biệt gửi lại cùng file với một lệnh mới có mã riêng và chỉ thị ký riêng.
10. Xác định trạng thái file và trạng thái từng dòng được phép hiển thị cho doanh nghiệp.
11. Nêu điều kiện cần đạt trước khi đóng lô và cách xử lý nếu TX-004 còn pending khi hết ngày.

## 15. Lời giải và kiểm tra số liệu tham khảo

### 15.1. Kiểm tra hạn mức

Tổng file 940 triệu nhỏ hơn hạn mức file 1 tỷ. Mỗi dòng đều nhỏ hơn 400 triệu. File vượt ngưỡng 500 triệu nên cần hai người ký theo giả định case.

TX-003 bị từ chối trước khi được chấp nhận; bốn dòng còn lại được chấp nhận xử lý:

\[
250 + 180 + 300 + 90 = 820\ triệu\ VND
\]

Hạn mức ngày đã dùng:

\[
400 + 820 = 1.220\ triệu\ VND
\]

Hạn mức còn lại khi TX-004 pending:

\[
1.500 - 1.220 = 280\ triệu\ VND
\]

### 15.2. Kiểm tra kết quả từng dòng

- Thành công: TX-001 250 triệu + TX-002 180 triệu + TX-005 90 triệu = 520 triệu.
- Từ chối: TX-003 = 120 triệu.
- Pending: TX-004 = 300 triệu.
- Tổng: 520 + 120 + 300 = 940 triệu.

### 15.3. Số dư và phí

Tiền gốc đã ghi Nợ:

\[
520 + 300 = 820\ triệu\ VND
\]

Phí đã thu:

\[
3 \times 5.500 = 16.500\ VND
\]

Số dư sổ cái:

\[
1.200.000.000 - 820.000.000 - 16.500
= 379.983.500\ VND
\]

Số dư khả dụng:

\[
379.983.500 - 100.000.000
= 279.983.500\ VND
\]

### 15.4. Kết quả nếu TX-004 thành công

Không ghi Nợ khách hàng lần nữa. Chỉ tất toán khoản phải trả clearing 300 triệu với tài sản thanh toán. Thu thêm phí 5.500 theo giả định. Số dư DDA giảm thêm 5.500 VND do phí, còn số dư gốc 300 triệu đã được ghi Nợ từ trước.

### 15.5. Kết quả nếu TX-004 thất bại trước quyết toán

Đảo khoản phải trả clearing 300 triệu và ghi Có lại tài khoản khách hàng 300 triệu. Số dư sổ cái và khả dụng tăng lại 300 triệu; giải phóng 300 triệu hạn mức ngày. Không thu phí theo giả định.

### 15.6. Nếu tiền đã quyết toán rồi mới hoàn

Ghi nhận tiền hoàn về tài khoản thanh toán của ngân hàng và khoản phải trả hoàn tiền; sau đó ghi Có khách hàng khi đủ căn cứ. Không sử dụng bút toán hủy clearing trước quyết toán.

## 16. Tiêu chí nghiệm thu nghiệp vụ

Chức năng xử lý lô chuyển tiền có kết quả thành công từng phần được nghiệm thu khi đáp ứng:

1. **Nhận diện lô:** file có mã duy nhất, phiên bản, ngày nghiệp vụ, tài khoản nguồn, đồng tiền, số dòng và tổng tiền; cùng mã và cùng nội dung trả trạng thái gốc, cùng mã nhưng khác nội dung bị từ chối.
2. **Kiểm tra file:** định dạng, chữ ký, quyền, tổng số dòng và tổng giá trị được xác minh trước xử lý.
3. **Phê duyệt:** đúng số lượng người ký, quyền và hạn mức; người lập không tự phê duyệt.
4. **Toàn vẹn nội dung:** mọi sửa đổi sau ký làm mất hiệu lực phê duyệt cũ và yêu cầu phê duyệt lại.
5. **Hạn mức file:** tổng file được kiểm tra với hạn mức file.
6. **Hạn mức dòng:** từng dòng được kiểm tra với hạn mức giao dịch.
7. **Hạn mức ngày:** tính theo các dòng được chấp nhận; pending chiếm hạn mức cho đến khi có kết quả cuối theo quy tắc.
8. **Kiểm tra người nhận:** dòng sai dữ liệu bị từ chối trước ghi Nợ; các dòng hợp lệ được xử lý độc lập nếu chính sách cho phép.
9. **Trạng thái cấp file:** phân biệt Received, Validating, Accepted, Processing, Partially completed, Completed và trạng thái đối soát.
10. **Trạng thái từng dòng:** lưu riêng trạng thái nhận, kiểm tra, chấp nhận, ghi Nợ, gửi clearing, pending, thành công, thất bại và hoàn.
11. **Kết quả một phần:** tổng thành công, từ chối, pending và giá trị tương ứng luôn được hiển thị riêng.
12. **Số dư:** chỉ dòng được chấp nhận và ghi Nợ mới làm giảm số dư sổ cái; dòng từ chối trước ghi Nợ không làm thay đổi số dư.
13. **Hold:** khoản hold có sẵn không bị giải phóng hoặc trừ lần nữa do xử lý lô.
14. **Phí:** thu đúng số dòng thành công theo biểu phí; không thu dòng bị từ chối hoặc pending khi chính sách case chưa cho phép.
15. **Bút toán cân:** mỗi dòng có bút toán Nợ/Có phù hợp; clearing pending có khoản phải trả tương ứng.
16. **Retry an toàn:** gửi lại cùng file/mã dòng không tạo bút toán, phí hoặc lệnh thanh toán trùng.
17. **Hai lệnh riêng:** hai chỉ thị có mã riêng và xác nhận riêng được xử lý riêng nếu đủ số dư/hạn mức.
18. **Timeout:** timeout sau ghi Nợ giữ trạng thái pending/unknown; không tự đánh dấu thất bại hoặc ghi Nợ lại.
19. **Tra soát:** có mã giao dịch gốc, mã clearing, owner, tuổi tồn, bằng chứng và SLA.
20. **Hoàn tiền:** phân biệt từ chối trước quyết toán với hoàn sau quyết toán; chỉ ghi Có khách hàng theo trạng thái tiền thực tế.
21. **Đối soát file:** tổng file bằng tổng thành công, từ chối, pending/hoàn theo trạng thái tại thời điểm báo cáo.
22. **Đối soát dòng:** mỗi dòng được nối với bút toán sổ chi tiết, GL, clearing và sao kê bằng mã tham chiếu.
23. **Đóng lô:** không đóng hoàn tất khi còn dòng pending chưa có case/owner và trạng thái được kiểm soát.
24. **Tải cao:** đo p95/p99 cho tiếp nhận, xác thực, xử lý dòng và cập nhật kết quả; không ghi trùng hoặc vượt số dư.
25. **Kiểm toán:** lưu người lập/duyệt, mã file, mã dòng, thời điểm, nội dung ký, trạng thái, bút toán và lịch sử retry.

## 17. Kết luận

Một lô chuyển tiền có thể được xử lý thành công từng phần. Ngân hàng phải tách trạng thái file khỏi trạng thái từng dòng, đồng thời phân biệt dòng bị từ chối trước ghi Nợ với dòng đã ghi Nợ nhưng đang chờ kết quả clearing. Chỉ các dòng có kết quả cuối mới được tính vào tổng thành công; pending phải tiếp tục chiếm hạn mức và được đối soát bằng mã gốc.

Trong case, file 940 triệu có ba dòng thành công 520 triệu, một dòng từ chối 120 triệu và một dòng pending 300 triệu. Tài khoản nguồn đã bị ghi Nợ 820 triệu và thu phí 16.500 đồng; số dư sổ cái còn 379.983.500 đồng, số dư khả dụng còn 279.983.500 đồng sau hold cũ 100 triệu.

Khi tải cao hoặc timeout, ngân hàng phải giữ đúng số dư, hạn mức, phí và trạng thái từng dòng. Retry cùng mã không tạo tác động tài chính thứ hai; hai chỉ thị hợp lệ riêng được ghi nhận riêng. Lô chỉ được đóng khi từng dòng có kết quả cuối hoặc được kiểm soát như ngoại lệ có owner, bằng chứng và SLA.
