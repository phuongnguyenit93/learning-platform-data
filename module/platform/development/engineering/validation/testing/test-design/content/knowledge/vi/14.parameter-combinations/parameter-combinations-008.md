# Kết hợp tổ hợp với ưu tiên rủi ro và giá trị biên

Một chức năng thường phụ thuộc vào nhiều tham số: loại tài khoản, trạng thái dữ liệu, kênh truy cập, cấu hình, loại tệp, số lượng hoặc thời điểm. Nếu kiểm tra mọi tổ hợp có thể có, số test tăng rất nhanh. Ngược lại, nếu chỉ chọn một vài trường hợp thuận tiện, nhóm có thể bỏ sót lỗi xuất hiện khi các tham số tương tác.

Thiết kế test cần phối hợp ba góc nhìn:

- **Kiểm thử tổ hợp tham số (combinatorial testing):** chọn các tổ hợp đại diện để bao phủ tương tác giữa các tham số.
- **Ưu tiên theo rủi ro (risk-based prioritization):** tập trung nguồn lực vào những tổ hợp có khả năng gây lỗi hoặc hậu quả lớn.
- **Phân tích giá trị biên (Boundary Value Analysis – BVA):** kiểm tra sát các điểm chuyển giữa miền hợp lệ và không hợp lệ.

Ba góc nhìn này bổ sung cho nhau. Bao phủ tổ hợp giúp phát hiện lỗi tương tác; phân tích rủi ro quyết định tổ hợp nào cần chạy trước hoặc cần kiểm tra sâu; BVA bảo đảm các điểm giới hạn quan trọng được kiểm tra có chủ đích. Bài học này hướng dẫn cách kết hợp chúng để tạo bộ test vừa có cơ sở bao phủ, vừa tập trung vào những tình huống quan trọng đối với sản phẩm.

## 1. Vì sao cần kết hợp ba kỹ thuật?

Giả sử một chức năng tải tệp có các tham số:

- Trình duyệt: Chrome hoặc Firefox.
- Hệ điều hành: Windows hoặc macOS.
- Kích thước tệp: dưới giới hạn, đúng giới hạn hoặc vượt giới hạn.
- Loại tệp: PDF hoặc PNG.

Nếu kiểm tra toàn bộ tổ hợp, số trường hợp là:

2 × 2 × 3 × 2 = 24 tổ hợp.

Khi số tham số hoặc số giá trị mỗi tham số tăng, số tổ hợp đầy đủ tăng theo tích của số giá trị. Với 8 tham số, mỗi tham số có 4 giá trị, số tổ hợp đã là 4^8 = 65.536.

Không phải mọi tổ hợp đều có cùng mức quan trọng. Một số tổ hợp có thể ít được sử dụng; một số khác nằm tại giới hạn dung lượng hoặc liên quan đến trình duyệt có lịch sử lỗi. Vì vậy:

- Combinatorial testing tạo tập tổ hợp có độ bao phủ tương tác xác định.
- Risk-based prioritization xếp hạng và bổ sung các tổ hợp có hậu quả cao.
- BVA bổ sung giá trị ngay dưới, đúng tại và ngay trên các ranh giới.

Nếu chỉ dùng pairwise, nhóm có thể bỏ sót lỗi chỉ xuất hiện khi ba hoặc nhiều điều kiện cùng kết hợp. Nếu chỉ chọn test theo rủi ro, nhóm có thể bỏ qua những tương tác ít hiển nhiên. Nếu chỉ kiểm tra giá trị biên, nhóm có thể không phát hiện lỗi do cấu hình, môi trường hoặc loại dữ liệu kết hợp.

## 2. Xác định tham số và miền giá trị

Tham số (*factor*) là một yếu tố đầu vào hoặc điều kiện có thể thay đổi và ảnh hưởng đến hành vi cần kiểm tra. Giá trị của tham số (*level*) là một lựa chọn hoặc lớp đại diện cụ thể.

Ví dụ:

| Tham số | Các giá trị |
|---|---|
| Browser | Chrome, Firefox |
| Operating system | Windows, macOS |
| File size class | Dưới giới hạn, đúng giới hạn, vượt giới hạn |
| File type | PDF, PNG |

Khi lập danh sách tham số, hãy xem xét:

- Đầu vào trực tiếp từ người dùng.
- Trạng thái hoặc loại dữ liệu đã lưu.
- Cấu hình và feature flag.
- Vai trò, quyền hoặc nhóm khách hàng.
- Môi trường, nền tảng, trình duyệt và phiên bản.
- Dịch vụ ngoài hoặc phương thức tích hợp.
- Giá trị thời gian, hạn mức và điều kiện tài nguyên.

Không nên đưa mọi trường kỹ thuật vào bộ tổ hợp. Chọn tham số có khả năng làm thay đổi hành vi, tạo nhánh xử lý hoặc ảnh hưởng đến rủi ro. Một trường chỉ phục vụ log và không ảnh hưởng đến chức năng có thể không cần trở thành factor.

### 2.1. Dùng lớp tương đương để chọn level

Không nhất thiết liệt kê mọi giá trị có thể có. Hãy dùng phân lớp tương đương để gom các giá trị được kỳ vọng xử lý giống nhau, sau đó chọn đại diện cho mỗi lớp.

Ví dụ kích thước tệp tối đa là 10 MiB:

| Level | Lớp dữ liệu | Giá trị đại diện |
|---|---|---|
| SIZE-BELOW | Nhỏ hơn giới hạn | 9 MiB |
| SIZE-AT | Đúng giới hạn | 10 MiB |
| SIZE-ABOVE | Lớn hơn giới hạn | 10 MiB + 1 byte |

Ba level này giữ lại khác biệt quan trọng quanh giới hạn. Nếu chỉ dùng “tệp nhỏ” và “tệp lớn”, test có thể bỏ qua lỗi tại đúng 10 MiB.

### 2.2. Không gom những giá trị có hành vi khác nhau

Một level cần có hành vi kỳ vọng nhất quán đối với mục tiêu đang kiểm tra. Ví dụ:

- Tệp PDF và PNG có thể cần level riêng nếu hệ thống dùng parser hoặc quy tắc kiểm tra khác nhau.
- Trạng thái tài khoản Active và Suspended phải là hai level nếu quyền tải tệp khác nhau.
- Kích thước dưới ngưỡng, tại ngưỡng và trên ngưỡng cần được tách khi điều kiện so sánh là mục tiêu kiểm thử.

Nếu một lớp quá rộng hoặc có nhánh xử lý riêng, hãy tách level trước khi sinh tổ hợp.

## 3. Hiểu các mức bao phủ tổ hợp

Combinatorial testing có nhiều mức bao phủ. Mức được chọn quyết định những tương tác nào phải xuất hiện trong bộ test.

### 3.1. Full combination (bao phủ toàn bộ tổ hợp)

Full combination kiểm tra mọi tổ hợp của tất cả tham số. Đây là mức đầy đủ nhất đối với tập level đã xác định, nhưng chi phí tăng nhanh.

Nên cân nhắc full combination khi:

- Số tham số và level ít.
- Hậu quả lỗi rất cao.
- Các tham số có tương tác chặt chẽ.
- Chức năng là lõi tài chính, bảo mật hoặc an toàn.
- Có thể tự động hóa và chạy ổn định với chi phí chấp nhận được.

### 3.2. Pairwise (bao phủ từng cặp)

Pairwise bảo đảm mọi cặp level của mọi cặp tham số đều xuất hiện ít nhất một lần trong bộ test, trong phạm vi các tổ hợp hợp lệ.

Ví dụ, với Browser và Operating system, bộ test cần có:

- Chrome + Windows.
- Chrome + macOS.
- Firefox + Windows.
- Firefox + macOS.

Nếu có thêm File size class và File type, các cặp giữa hai tham số này cũng phải được bao phủ. Pairwise không yêu cầu mọi tổ hợp bốn tham số phải xuất hiện.

Pairwise thường hữu ích vì nhiều lỗi phát sinh từ tương tác giữa hai yếu tố, chẳng hạn trình duyệt với hệ điều hành hoặc loại tệp với kích thước.

### 3.3. T-wise (bao phủ tương tác nhiều chiều)

T-wise mở rộng pairwise:

- 2-wise: mọi cặp level.
- 3-wise: mọi tổ hợp level của từng bộ ba tham số.
- 4-wise: mọi tổ hợp level của từng bộ bốn tham số.

Mức càng cao thường cần nhiều test hơn. Không nên mặc định 2-wise luôn đủ. Nếu có bằng chứng lỗi chỉ xuất hiện khi nhiều yếu tố cùng kết hợp, cần tăng mức bao phủ cho nhóm tham số liên quan hoặc bổ sung test có mục tiêu.

### 3.4. So sánh các mức

| Mức bao phủ | Điều được bảo đảm | Khi nên dùng |
|---|---|---|
| Full combination | Mọi tổ hợp level đã chọn | Ít tham số, rủi ro rất cao |
| Pairwise | Mọi cặp level của các tham số | Bộ cấu hình lớn, tương tác hai chiều phổ biến |
| 3-wise | Mọi bộ ba level | Có rủi ro hoặc lịch sử lỗi tương tác ba chiều |
| 4-wise hoặc cao hơn | Tương tác nhiều chiều hơn | Miền đặc biệt quan trọng hoặc có bằng chứng cần thiết |
| Targeted combinations | Những tổ hợp được chọn theo quy tắc hoặc rủi ro | Bổ sung cho mức bao phủ nền |

Một bộ test có pairwise coverage không có nghĩa mọi hành vi đều được kiểm tra. Cần ghi rõ mức bao phủ và những tổ hợp bị loại do ràng buộc.

## 4. Tạo tổ hợp nền trước khi ưu tiên

Để kết hợp các kỹ thuật có hệ thống, hãy bắt đầu bằng một tập tham số và level có căn cứ. Không nên chọn tổ hợp theo cảm tính rồi gọi đó là pairwise.

Quy trình cơ bản:

1. Liệt kê tham số có thể ảnh hưởng đến hành vi.
2. Xác định level cho mỗi tham số bằng lớp tương đương, trạng thái hoặc cấu hình.
3. Đánh dấu các ràng buộc khiến một số tổ hợp không hợp lệ.
4. Chọn mức bao phủ: full, pairwise, 3-wise hoặc mục tiêu khác.
5. Sinh hoặc xây dựng tập tổ hợp đáp ứng mức bao phủ.
6. Kiểm tra lại rằng mọi cặp hoặc bộ level cần thiết đã xuất hiện.
7. Bổ sung tổ hợp bắt buộc theo nghiệp vụ và rủi ro.

### Ràng buộc giữa tham số

Một số tổ hợp không thể xảy ra hoặc không hợp lệ theo mô hình. Ví dụ:

- Chế độ đăng nhập SSO không dùng mật khẩu cục bộ.
- Một định dạng tệp không được hỗ trợ trên một kênh nhập cụ thể.
- Tài khoản Suspended không thể thực hiện thao tác tạo tài nguyên.

Khi sinh tổ hợp, cần đưa ràng buộc vào mô hình để không tạo ra các trường hợp vô nghĩa. Tuy nhiên, nếu hệ thống có thể nhận một tổ hợp sai qua API hoặc tích hợp, hãy thiết kế test âm riêng để xác minh validation từ chối nó.

Không được loại bỏ tổ hợp chỉ vì khó thiết lập hoặc chưa có dữ liệu. Mỗi ràng buộc loại trừ cần có căn cứ từ yêu cầu, hợp đồng hoặc mô hình nghiệp vụ.

## 5. Đưa giá trị biên vào mô hình tổ hợp

Giá trị biên là những điểm gần ranh giới nơi hành vi có thể chuyển từ chấp nhận sang từ chối hoặc đổi mức xử lý. Khi có tham số số, ngày giờ, độ dài hoặc dung lượng, hãy xác định biên trước khi tạo tổ hợp.

### 5.1. Dùng level thể hiện vị trí quanh biên

Ví dụ giới hạn tệp là 10 MiB, với đơn vị nhỏ nhất là byte:

| Level | Giá trị | Kết quả riêng của quy tắc kích thước |
|---|---:|---|
| Below | 10 MiB - 1 byte | Chấp nhận |
| At | 10 MiB | Chấp nhận |
| Above | 10 MiB + 1 byte | Từ chối |

Khi đưa vào bộ pairwise, tham số File size có ba level. Mỗi level sẽ được kết hợp với các level của Browser, OS và File type theo mức bao phủ đã chọn.

### 5.2. Không thay thế biên bằng một đại diện giữa miền

Nếu tham số kích thước chỉ có level “nhỏ” và “lớn”, bộ pairwise có thể bao phủ đầy đủ các cặp level nhưng vẫn không kiểm tra đúng giới hạn. Pairwise chỉ bảo đảm những level đã khai báo được kết hợp; nó không tự tạo giá trị biên.

Vì vậy, trước khi sinh tổ hợp, cần chọn level đủ chi tiết:

- Đại diện bên trong lớp hợp lệ.
- Ngay dưới biên.
- Đúng tại biên.
- Ngay trên biên.
- Các lớp không hợp lệ khác nếu có ý nghĩa.

Không phải biên nào cũng cần mọi điểm trong mọi vòng chạy. Hãy dựa vào rủi ro và mục tiêu của yêu cầu, nhưng phải giữ các biên quan trọng trong bộ test bắt buộc.

### 5.3. Biên của nhiều tham số

Nếu có nhiều tham số cùng có biên, số tổ hợp có thể tăng mạnh. Một cách làm thực tế:

1. Kiểm tra từng biên độc lập, giữ các tham số khác ở giá trị ổn định.
2. Đưa các level biên quan trọng vào bộ combinatorial.
3. Tạo thêm test cho những tương tác biên có rủi ro cao.
4. Dùng 3-wise hoặc mức cao hơn khi có lý do rõ ràng.

Ví dụ, số lượng đơn hàng và tồn kho đều có giới hạn. Test cần kiểm tra:

- Số lượng ngay tại giới hạn trường.
- Số lượng ngay tại tồn kho còn lại.
- Trường hợp cả hai giới hạn cùng sát nhau.

Không nên chỉ kiểm tra mỗi trường riêng lẻ nếu quy tắc thực tế là quantity không được vượt available_stock.

## 6. Ưu tiên tổ hợp theo rủi ro

Sau khi có tập tổ hợp nền, hãy đánh giá tổ hợp nào có hậu quả lớn nếu hệ thống xử lý sai và tổ hợp nào có khả năng lỗi cao.

Rủi ro có thể được đánh giá theo:

- **Impact (mức ảnh hưởng):** hậu quả nếu lỗi xảy ra, ví dụ mất dữ liệu, sai tiền, vượt quyền hoặc gián đoạn dịch vụ.
- **Likelihood (khả năng xảy ra):** xác suất tương đối dựa trên độ phức tạp, tần suất sử dụng, thay đổi gần đây và lịch sử lỗi.
- **Exposure (mức phơi nhiễm):** số người dùng, giao dịch hoặc hệ thống bị ảnh hưởng.
- **Detectability (khả năng phát hiện):** lỗi có dễ được phát hiện trước khi gây hậu quả hay không.

Một cách chấm điểm đơn giản là:

Risk score = Impact × Likelihood

Có thể chấm mỗi yếu tố từ 1 đến 5. Điểm cao dùng để xếp thứ tự tương đối, không phải xác suất thống kê chính xác. Exposure và detectability có thể được ghi như yếu tố điều chỉnh hoặc dùng để phân xử khi hai test có cùng điểm; nếu đưa chúng vào công thức, hãy dùng nhất quán mô hình rủi ro đã được nhóm thống nhất. Nếu tổ chức có mô hình rủi ro chính thức, hãy dùng mô hình đó.

Ví dụ thang đánh giá:

| Điểm | Impact | Likelihood |
|---:|---|---|
| 1 | Hậu quả rất nhỏ, dễ khôi phục | Rất hiếm hoặc ít có dấu hiệu xảy ra |
| 2 | Ảnh hưởng nhỏ đến một nhóm hẹp | Khả năng thấp |
| 3 | Ảnh hưởng đáng kể nhưng có cách xử lý | Có thể xảy ra |
| 4 | Ảnh hưởng lớn đến quy trình hoặc nhiều người dùng | Khả năng cao |
| 5 | Mất dữ liệu, sai tài chính, vượt quyền hoặc ngừng dịch vụ nghiêm trọng | Rất có khả năng hoặc có lịch sử tái diễn |

Nhóm có thể đặt ngưỡng High, Medium và Low theo quy trình quản trị rủi ro. Không nên coi một ngưỡng điểm minh họa là tiêu chuẩn bắt buộc cho mọi dự án.

### 6.1. Dấu hiệu làm tăng ưu tiên

- Tham số vừa thay đổi trong phiên bản hiện tại.
- Khu vực có nhiều lỗi trong quá khứ.
- Dữ liệu hoặc thao tác liên quan đến tiền, quyền, bảo mật hoặc tính toàn vẹn.
- Tổ hợp nằm tại ranh giới giữa hai dịch vụ.
- Tình huống được sử dụng thường xuyên hoặc ảnh hưởng nhiều người.
- Lỗi khó phát hiện bằng giám sát thông thường.
- Hành vi có thể tạo dữ liệu không thể khôi phục hoặc giao dịch trùng.

### 6.2. Ưu tiên theo tổ hợp, không chỉ theo từng tham số

Một tham số có thể có rủi ro trung bình khi đứng riêng nhưng rủi ro cao khi kết hợp với yếu tố khác.

Ví dụ:

- File size tại giới hạn có rủi ro do xử lý byte và dung lượng.
- Trình duyệt cũ có rủi ro về upload hoặc xử lý bộ nhớ.
- Loại PNG có thể đi qua nhánh giải mã ảnh khác với PDF.
- Kết hợp Firefox + macOS + tệp đúng giới hạn có thể đáng ưu tiên nếu thay đổi gần đây ảnh hưởng đến trình duyệt đó.

Do đó, đánh giá rủi ro cần xem cả tham số, cặp tham số và tổ hợp nhiều chiều có căn cứ.

## 7. Ví dụ xuyên suốt: kết hợp cấu hình upload với giới hạn tệp

Giả sử yêu cầu được xác nhận:

- Hệ thống hỗ trợ upload PDF và PNG.
- Kích thước tối đa là 10 MiB, bao gồm đúng 10 MiB.
- Trong ví dụ này, 1 MiB = 1.048.576 byte, nên giới hạn 10 MiB tương ứng 10.485.760 byte.
- Tệp vượt giới hạn phải bị từ chối và không được lưu một phần.
- Chức năng được hỗ trợ trên Chrome và Firefox, chạy trên Windows và macOS.

Đây là ví dụ minh họa. Nếu sản phẩm có thêm trình duyệt, hệ điều hành, định dạng hoặc giới hạn khác, cần cập nhật tham số và level.

### 7.1. Xác định tham số và level

| Mã tham số | Tham số | Level 0 | Level 1 | Level 2 |
|---|---|---|---|---|
| A | Browser | Chrome | Firefox | — |
| B | OS | Windows | macOS | — |
| C | File size | 10 MiB - 1 byte | 10 MiB | 10 MiB + 1 byte |
| D | File type | PDF | PNG | — |

Số tổ hợp đầy đủ là 2 × 2 × 3 × 2 = 24.

### 7.2. Bộ sáu test pairwise minh họa

Bảng sau bao phủ mọi cặp level giữa bốn tham số A, B, C và D:

| Test | Browser | OS | File size | File type |
|---|---|---|---:|---|
| P1 | Chrome | Windows | 10 MiB - 1 byte | PDF |
| P2 | Firefox | macOS | 10 MiB - 1 byte | PNG |
| P3 | Chrome | macOS | 10 MiB | PNG |
| P4 | Firefox | Windows | 10 MiB | PDF |
| P5 | Firefox | Windows | 10 MiB + 1 byte | PNG |
| P6 | Chrome | macOS | 10 MiB + 1 byte | PDF |

Kiểm tra tính bao phủ:

- Browser × OS: có đủ Chrome/Windows, Chrome/macOS, Firefox/Windows và Firefox/macOS.
- Browser × File type: có đủ Chrome/PDF, Chrome/PNG, Firefox/PDF và Firefox/PNG.
- OS × File type: có đủ Windows/PDF, Windows/PNG, macOS/PDF và macOS/PNG.
- File size × Browser: mỗi level kích thước xuất hiện cùng cả hai trình duyệt.
- File size × OS: mỗi level kích thước xuất hiện cùng cả hai hệ điều hành.
- File size × File type: mỗi level kích thước xuất hiện cùng cả PDF và PNG.

Với tập level và giả định độc lập trong ví dụ này, sáu test bao phủ tất cả cặp level. Bộ pairwise giảm số trường hợp từ 24 xuống 6, nhưng không bao phủ mọi tổ hợp bốn tham số.

### 7.3. Gắn expected result vào từng level biên

| File size | Expected result |
|---|---|
| 10 MiB - 1 byte | Upload thành công; kích thước lưu đúng với số byte đầu vào |
| 10 MiB | Upload thành công; hệ thống chấp nhận đúng giới hạn |
| 10 MiB + 1 byte | Từ chối; không lưu tệp một phần; không tiêu thụ quota như một upload thành công |

Mỗi test trong bảng pairwise cần kiểm tra thêm:

- Loại tệp được nhận diện đúng.
- Nội dung tải lên không bị thay đổi ngoài quy tắc đã công bố.
- Tệp được liên kết với đúng tài khoản hoặc bản ghi.
- Khi từ chối, không có tệp mồ côi hoặc trạng thái upload dở dang.
- Kết quả nhất quán qua giao diện, API và kho lưu trữ nếu các tầng đó thuộc phạm vi.

### 7.4. Xếp thứ tự chạy theo rủi ro

Ví dụ đánh giá rủi ro tương đối:

| Test | Tổ hợp trọng tâm | Impact | Likelihood | Score | Ưu tiên |
|---|---|---:|---:|---:|---|
| P3 | Chrome, macOS, đúng giới hạn, PNG | 5 | 4 | 20 | Cao |
| P4 | Firefox, Windows, đúng giới hạn, PDF | 5 | 4 | 20 | Cao |
| P5 | Firefox, Windows, vượt giới hạn, PNG | 5 | 3 | 15 | Cao |
| P6 | Chrome, macOS, vượt giới hạn, PDF | 5 | 3 | 15 | Cao |
| P1 | Chrome, Windows, dưới giới hạn, PDF | 3 | 2 | 6 | Thấp hơn |
| P2 | Firefox, macOS, dưới giới hạn, PNG | 3 | 2 | 6 | Thấp hơn |

Điểm số trên chỉ minh họa cách xếp thứ tự. Nhóm cần điều chỉnh theo lịch sử lỗi, mức độ sử dụng, thay đổi của phiên bản và hậu quả thực tế.

Các test tại giới hạn và vượt giới hạn được chạy sớm vì lỗi có thể làm từ chối tệp hợp lệ hoặc cho phép tệp quá lớn được lưu. Những test còn lại vẫn cần chạy để hoàn tất pairwise coverage.

## 8. Bổ sung tổ hợp rủi ro cao ngoài bộ pairwise

Một bộ pairwise có thể chưa chứa một tổ hợp ba hoặc bốn chiều mà nhóm biết là quan trọng. Trong ví dụ upload, giả sử có một thay đổi mới liên quan đến xử lý PNG trên Firefox chạy macOS ở đúng giới hạn. Nếu bộ pairwise không có chính xác tổ hợp đó, hãy thêm một test có mục tiêu.

Một test bổ sung có thể là:

| Thuộc tính | Giá trị |
|---|---|
| Test ID | TC-UPLOAD-RISK-001 |
| Mục tiêu | Xác minh nhánh xử lý PNG tại đúng giới hạn trên Firefox/macOS |
| Browser / OS | Firefox / macOS |
| File type | PNG |
| File size | Đúng 10 MiB |
| Tiền điều kiện | Tài khoản được phép upload; quota đủ; endpoint sẵn sàng |
| Hành động | Upload tệp PNG có kích thước chính xác 10 MiB |
| Kết quả mong đợi | Upload thành công; tệp được lưu đầy đủ; byte count đúng; không có lỗi giải mã |
| Bằng chứng | Request, response, file metadata và checksum nội dung |

Test này có thể trùng một phần với P3 về tổ hợp, nhưng nó bổ sung kiểm tra sâu theo rủi ro, chẳng hạn checksum và đường xử lý ảnh. Một test trùng tổ hợp không phải lúc nào cũng thừa nếu nó kiểm tra một oracle hoặc tác động khác.

### Khi nào nên bổ sung 3-wise hoặc 4-wise?

- Có lỗi trước đây chỉ xuất hiện khi ba tham số kết hợp.
- Một thay đổi lớn tác động đồng thời đến nhiều factor.
- Các tham số chia sẻ tài nguyên hoặc cấu hình.
- Hành vi phụ thuộc thứ tự hoặc trạng thái trung gian.
- Rủi ro còn cao sau khi đã có pairwise.

Không cần tăng toàn bộ bộ test lên 3-wise nếu rủi ro chỉ tập trung ở một nhóm nhỏ. Có thể giữ pairwise làm nền và bổ sung 3-wise cho nhóm tham số liên quan.

## 9. Kết hợp test biên độc lập và test biên trong tổ hợp

Khi có một tham số biên, có hai câu hỏi khác nhau:

1. Bản thân quy tắc biên có đúng không?
2. Quy tắc biên có còn đúng khi kết hợp với các tham số khác không?

Ví dụ kiểm tra file size:

- Test độc lập: upload tệp đúng 10 MiB trên một cấu hình chuẩn để xác minh giới hạn.
- Test tổ hợp: upload tệp đúng 10 MiB trên các browser, OS và file type theo pairwise.
- Test rủi ro: kiểm tra tổ hợp cụ thể có thay đổi parser hoặc đường lưu trữ.

Test độc lập giúp chẩn đoán lỗi giới hạn. Test tổ hợp phát hiện tương tác giữa giới hạn và môi trường. Test rủi ro kiểm tra sâu các nhánh có hậu quả lớn.

### Một biên có thể cần nhiều test theo loại dữ liệu

Đối với tệp 10 MiB, giá trị sát biên phải tính theo byte. Đối với chuỗi 40 ký tự, cần xác định đếm byte, code point hay grapheme. Đối với timestamp, cần dùng độ chính xác mà hợp đồng hỗ trợ. Không thể dùng chung một bước tăng giảm cho mọi loại tham số.

## 10. Tạo bộ test theo chiến lược nhiều lớp

Một chiến lược thực tế có thể gồm bốn lớp:

| Lớp | Nội dung | Mục tiêu |
|---|---|---|
| Lớp 1: Core | Luồng nghiệp vụ chính với dữ liệu điển hình | Xác minh chức năng cơ bản |
| Lớp 2: Boundaries | Giá trị ngay dưới, tại và ngay trên biên quan trọng | Phát hiện lỗi so sánh, giới hạn và làm tròn |
| Lớp 3: Combinatorial | Pairwise hoặc t-wise trên các tham số có ảnh hưởng | Phát hiện lỗi tương tác |
| Lớp 4: Risk-focused | Tổ hợp có impact cao, lịch sử lỗi hoặc thay đổi gần đây | Tập trung vào rủi ro lớn |

Các lớp có thể dùng chung test. Ví dụ một test pairwise có thể đồng thời kiểm tra đúng biên và nằm trong nhóm rủi ro cao. Hãy gắn nhiều nhãn coverage cho một test thay vì tạo bản sao chỉ để biểu diễn nhiều mục tiêu.

### Tránh trùng lặp không tạo thêm bằng chứng

Hai test có cùng dữ liệu, cùng môi trường, cùng hành động và cùng expected result thường không tăng bao phủ. Nếu cần giữ hai test, hãy nêu rõ khác biệt như:

- Khác oracle hoặc tầng quan sát.
- Khác đường nhập dữ liệu.
- Khác trạng thái ban đầu.
- Khác mục tiêu rủi ro.
- Khác cách tạo dữ liệu hoặc cơ chế lưu.

## 11. Đặt mức bao phủ phù hợp với rủi ro

Không nên chọn pairwise chỉ vì đây là kỹ thuật phổ biến. Hãy cân nhắc:

- Số lượng tham số và level.
- Số tổ hợp hợp lệ sau khi áp dụng ràng buộc.
- Tần suất sử dụng của từng tổ hợp.
- Mức độ độc lập giữa các tham số.
- Lịch sử lỗi và thay đổi hiện tại.
- Mức độ tự động hóa và thời gian chạy.
- Hậu quả nếu một tương tác bị bỏ sót.

Gợi ý lựa chọn:

| Tình huống | Chiến lược phù hợp |
|---|---|
| 2–3 tham số, ít level | Full combination có thể khả thi |
| Nhiều cấu hình độc lập, lỗi thường do tương tác hai chiều | Pairwise làm nền |
| Có bằng chứng lỗi ba chiều | 3-wise cho nhóm liên quan |
| Chức năng tài chính hoặc quyền truy cập quan trọng | Pairwise hoặc t-wise cộng test bắt buộc theo rủi ro |
| Nhiều biên số hoặc thời gian | BVA độc lập và các tổ hợp biên trọng yếu |
| Có nhiều tổ hợp không hợp lệ | Áp dụng constraints và tạo test âm riêng |

Nếu không có dữ liệu lịch sử, hãy bắt đầu với đánh giá định tính từ nhóm nghiệp vụ, phát triển, vận hành và bảo mật. Cập nhật ưu tiên khi có defect hoặc telemetry mới.

## 12. Kiểm soát ràng buộc và tổ hợp không khả thi

Trong combinatorial testing, constraint (ràng buộc) xác định những tổ hợp không hợp lệ theo mô hình. Chúng giúp giảm số trường hợp và tránh sinh test vô nghĩa. Ràng buộc phải xuất phát từ quy tắc nghiệp vụ, hợp đồng dữ liệu hoặc điều kiện kỹ thuật đã được xác nhận.

Ví dụ:

- File type PDF chỉ được upload qua một số kênh.
- Một loại tài khoản không có quyền dùng chức năng.
- Chế độ xác thực SSO không có mật khẩu cục bộ.

Khi loại một tổ hợp:

1. Ghi rõ ràng buộc nguồn.
2. Xác định tổ hợp không thể biểu diễn hay có thể gửi nhưng không được phép.
3. Nếu API có thể nhận tổ hợp sai, tạo test âm xác minh từ chối.
4. Không tính tổ hợp không khả thi vào tập pairwise hợp lệ.
5. Kiểm tra công cụ sinh test đã áp dụng constraints đúng chưa.

Đừng đánh dấu tổ hợp là không khả thi chỉ vì nó ít xảy ra hoặc khó chuẩn bị. Một tổ hợp hiếm nhưng có thể xuất hiện trong sản xuất vẫn có thể có rủi ro cao.

## 13. Chọn thứ tự thực thi theo rủi ro và phụ thuộc

Ưu tiên rủi ro giúp quyết định test nào nên chạy sớm. Tuy nhiên, thứ tự chạy còn phụ thuộc vào dữ liệu, setup và phụ thuộc môi trường.

Một thứ tự thực thi hợp lý:

1. Chạy smoke test và xác minh môi trường sẵn sàng.
2. Chạy test có rủi ro nghiêm trọng và chi phí phát hiện lỗi thấp.
3. Chạy test biên quan trọng và tổ hợp thay đổi gần đây.
4. Chạy các test còn lại để hoàn tất pairwise hoặc t-wise coverage.
5. Chạy test mở rộng hoặc full combination nếu phạm vi và thời gian cho phép.

Nếu một test cần dữ liệu do test khác tạo ra, hãy xem xét tạo fixture độc lập hoặc mô tả dependency rõ ràng. Không sắp xếp test chỉ theo điểm rủi ro rồi bỏ qua thứ tự trạng thái bắt buộc.

### Ưu tiên không đồng nghĩa với bỏ test

Xếp hạng thấp không tự động có nghĩa có thể bỏ test. Việc cắt giảm phạm vi cần theo tiêu chí phát hành, thời gian, mức chấp nhận rủi ro và quyết định có thẩm quyền. Báo cáo nên nêu:

- Mức bao phủ đã hoàn thành.
- Test nào chưa chạy.
- Rủi ro nào còn mở.
- Lý do và người chấp nhận rủi ro nếu có quy trình.

## 14. Viết test case có truy vết cho tổ hợp và biên

Mỗi test nên liên kết được với:

- Requirement hoặc business rule.
- Các factor và level được sử dụng.
- Tổ hợp hoặc cặp level mà test bao phủ.
- Boundary ID nếu có.
- Risk ID và mức ưu tiên.
- Expected result và oracle.
- Test run, môi trường và bằng chứng.

Ví dụ bảng truy vết:

| Test ID | Factor combination | Boundary ID | Risk ID | Requirement |
|---|---|---|---|---|
| P1 | Chrome / Windows / Below / PDF | BND-UPLOAD-MAX-BELOW | RISK-UPLOAD-01 | REQ-UPLOAD-01 |
| P3 | Chrome / macOS / At / PNG | BND-UPLOAD-MAX-AT | RISK-UPLOAD-01 | REQ-UPLOAD-01 |
| P5 | Firefox / Windows / Above / PNG | BND-UPLOAD-MAX-ABOVE | RISK-UPLOAD-02 | REQ-UPLOAD-01 |
| TC-UPLOAD-RISK-001 | Firefox / macOS / At / PNG | BND-UPLOAD-MAX-AT | RISK-UPLOAD-03 | REQ-UPLOAD-01 |

Nếu một test bao phủ nhiều cặp, có thể ghi danh sách cặp trong trường coverage hoặc để công cụ quản lý sinh báo cáo. Điều quan trọng là có thể chứng minh mức bao phủ thay vì chỉ ghi nhãn “pairwise”.

## 15. Ví dụ test case chi tiết cho trường hợp vượt giới hạn

| Thuộc tính | Giá trị |
|---|---|
| Test case ID | TC-UPLOAD-BOUNDARY-ABOVE-001 |
| Tiêu đề | Hệ thống từ chối tệp lớn hơn giới hạn một byte |
| Requirement | REQ-UPLOAD-01 |
| Boundary ID | BND-UPLOAD-MAX |
| Risk ID | RISK-UPLOAD-02 |
| Kỹ thuật | BVA + combinatorial + risk-based |
| Factor levels | Firefox, Windows, PNG, 10 MiB + 1 byte |
| Tiền điều kiện | Tài khoản được phép upload; quota đủ; dịch vụ lưu trữ hoạt động |
| Dữ liệu | Tệp PNG có kích thước chính xác 10 MiB + 1 byte |
| Bước 1 | Mở chức năng upload trên Firefox/Windows |
| Bước 2 | Chọn tệp PNG đã chuẩn bị |
| Bước 3 | Gửi yêu cầu upload |
| Kết quả bước 3 | Hệ thống từ chối theo giới hạn kích thước đã công bố |
| Kết quả cuối | Không có tệp được lưu một phần; không tạo bản ghi upload thành công; quota không bị trừ như một upload thành công |
| Bằng chứng | Request/response, kích thước byte, truy vấn metadata và trạng thái quota |
| Cleanup | Xóa dữ liệu tạm do test tạo nếu có |

Test này có mục tiêu kiểm tra đầu vào vượt biên trong một tổ hợp được chọn theo rủi ro. Khi test thất bại, bằng chứng cho phép phân biệt lỗi giới hạn kích thước với lỗi trình duyệt hoặc lưu trữ.

## 16. Những giới hạn và sai lầm thường gặp

- **Tin rằng pairwise bao phủ mọi lỗi:** lỗi ba chiều hoặc nhiều chiều vẫn có thể bị bỏ sót.
- **Không đưa biên vào level:** bộ pairwise chỉ kết hợp những giá trị đã khai báo, không tự tạo giá trị sát ngưỡng.
- **Chọn level quá rộng:** lớp tương đương chứa nhiều nhánh xử lý khác nhau.
- **Không áp dụng constraints:** sinh ra tổ hợp không thể xảy ra hoặc sai ý nghĩa.
- **Loại tổ hợp hiếm một cách tùy tiện:** bỏ sót tình huống có hậu quả lớn.
- **Chấm rủi ro chỉ theo cảm tính:** không ghi impact, likelihood hoặc căn cứ.
- **Chỉ ưu tiên test mới:** bỏ qua đường chức năng cũ có rủi ro hồi quy.
- **Dùng điểm rủi ro để xóa test:** biến xếp hạng thành quyết định cắt phạm vi mà không ghi nhận rủi ro còn lại.
- **Không xác minh coverage:** gọi bộ test là pairwise nhưng chưa kiểm tra mọi cặp level.
- **Bỏ qua expected result:** biết tổ hợp nào được chạy nhưng không biết trạng thái hoặc tác động đúng phải là gì.
- **Tạo test trùng lặp:** thêm test cùng tổ hợp nhưng không bổ sung oracle hay bằng chứng.
- **Không cập nhật khi yêu cầu đổi:** factor, level, constraint và risk score không còn phản ánh sản phẩm.

## 17. Checklist rà soát chiến lược kết hợp

| Nhóm | Câu hỏi |
|---|---|
| Phạm vi | Các tham số có ảnh hưởng đến hành vi đã được xác định chưa? |
| Level | Level có đại diện đúng lớp tương đương và nhánh xử lý không? |
| Biên | Các biên dưới, tại và trên quan trọng đã được đưa vào chưa? |
| Độ phân giải | Bước kế cận có đúng đơn vị nhỏ nhất của dữ liệu không? |
| Constraints | Tổ hợp không khả thi có căn cứ và được ghi lại không? |
| Coverage | Mức full, pairwise hay t-wise có được nêu rõ không? |
| Xác minh | Mọi cặp hoặc bộ level cần thiết đã xuất hiện chưa? |
| Rủi ro | Impact, likelihood, exposure và lịch sử lỗi đã được cân nhắc chưa? |
| Bổ sung | Tổ hợp rủi ro cao ngoài bộ nền đã có test riêng chưa? |
| Expected result | Mỗi tổ hợp có kết quả và oracle kiểm chứng được không? |
| Thứ tự chạy | Test ưu tiên cao và phụ thuộc setup đã được sắp xếp phù hợp chưa? |
| Truy vết | Test liên kết với requirement, factor, boundary và risk ID chưa? |
| Báo cáo | Test chưa chạy và rủi ro còn lại có được công bố không? |

## 18. Quy trình thực hành

Khi xây dựng bộ test kết hợp tổ hợp, ưu tiên rủi ro và giá trị biên, hãy thực hiện:

1. Xác định hành vi, yêu cầu và rủi ro cần kiểm tra.
2. Liệt kê các tham số có thể làm thay đổi kết quả.
3. Dùng phân lớp tương đương để xác định level có ý nghĩa.
4. Xác định biên và thêm level ngay dưới, tại và ngay trên các ranh giới quan trọng.
5. Ghi ràng buộc và loại tổ hợp không hợp lệ khỏi mô hình hợp lệ; tạo test âm nếu hệ thống có thể nhận chúng.
6. Ước lượng số tổ hợp đầy đủ để hiểu chi phí.
7. Chọn full, pairwise, 3-wise hoặc mức phù hợp theo rủi ro và bằng chứng.
8. Sinh bộ tổ hợp nền và xác minh mức bao phủ thực tế.
9. Đánh giá impact và likelihood của từng khu vực hoặc tổ hợp quan trọng.
10. Bổ sung test biên và test nhiều chiều cho các rủi ro cao chưa được bộ nền bao phủ.
11. Sắp xếp thứ tự chạy theo rủi ro, phụ thuộc và khả năng chuẩn bị dữ liệu.
12. Ghi expected result, oracle, traceability và các rủi ro còn lại.
13. Cập nhật factor, level, constraints và ưu tiên khi sản phẩm hoặc lịch sử lỗi thay đổi.

Một bộ test hiệu quả không chỉ giảm số lượng tổ hợp. Nó phải giải thích được mức tương tác nào đã được bao phủ, các biên nào đã được kiểm tra và vì sao những tình huống nhất định được ưu tiên. Pairwise hoặc t-wise cung cấp nền bao phủ có hệ thống; BVA giữ lại những điểm chuyển quan trọng; phân tích rủi ro giúp tập trung vào nơi lỗi có hậu quả lớn. Kết hợp đúng ba kỹ thuật sẽ tạo bộ test có thể giải thích, truy vết và điều chỉnh theo rủi ro của sản phẩm.
