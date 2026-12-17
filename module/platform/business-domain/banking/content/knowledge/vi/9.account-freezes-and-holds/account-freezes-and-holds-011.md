# Thực hành theo dõi một khoản giữ tiền qua các lần điều chỉnh

Khoản giữ tiền làm giảm số tiền khách hàng có thể sử dụng mà không nhất thiết làm thay đổi số dư sổ cái. Trong vòng đời một giao dịch, ngân hàng có thể tạo khoản giữ, tăng hoặc giảm số tiền giữ, giải phóng một phần, sử dụng khoản giữ để thanh toán hoặc giải phóng phần còn lại. Nếu chỉ lưu số tiền giữ hiện tại mà không có lịch sử điều chỉnh, ngân hàng khó giải thích vì sao số dư khả dụng thay đổi và dễ giữ tiền hai lần hoặc giải phóng quá mức.

Để theo dõi chính xác, cần quản lý một khoản giữ bằng mã định danh ổn định, số tiền ban đầu, số tiền đang còn bị giữ, số tiền đã sử dụng, số tiền đã giải phóng và lịch sử từng sự kiện. Mỗi thay đổi phải gắn với căn cứ, thời điểm hiệu lực, tài khoản, đồng tiền, giao dịch liên quan và người/hệ thống thực hiện. Bài học tập trung vào nghiệp vụ giữ tiền trong tài khoản ngân hàng, tác động đến số dư, ngoại lệ và đối soát; không coi mọi khoản giữ tiền là một loại phong tỏa pháp lý.

## 1. Phân biệt giữ tiền, phong tỏa và ghi sổ

Các thuật ngữ này có thể cùng làm giảm khả năng sử dụng tiền nhưng có căn cứ và cách xử lý khác nhau.

| Khái niệm | Bản chất | Tác động thường gặp |
|---|---|---|
| Giữ tiền/giữ chỗ (hold/reservation) | Dành trước một khoản tiền cho giao dịch hoặc nghĩa vụ cụ thể | Giảm số dư khả dụng; thường chưa làm giảm số dư sổ cái |
| Phong tỏa | Hạn chế quyền sử dụng tiền theo căn cứ pháp luật, quyết định có thẩm quyền hoặc thỏa thuận bảo đảm | Giảm số dư khả dụng trong phạm vi lệnh; không tự làm thay đổi số dư sổ cái |
| Ghi Nợ đã hạch toán | Giao dịch tài chính đã được ghi sổ | Giảm số dư sổ cái và thường làm giảm số dư khả dụng |
| Giải phóng khoản giữ | Hủy toàn bộ hoặc một phần số tiền đã dành trước | Tăng số dư khả dụng; không tạo bút toán tiền gửi nếu khoản giữ chưa được ghi sổ |
| Sử dụng khoản giữ | Chuyển một phần/toàn bộ khoản giữ thành khoản thanh toán hoặc nghĩa vụ đã hạch toán theo sản phẩm | Giảm khoản đang giữ; khi ghi Nợ, đồng thời giảm số dư sổ cái |

Ví dụ, tài khoản có số dư sổ cái 100 triệu đồng và ngân hàng giữ 20 triệu đồng để chờ thanh toán. Số dư sổ cái vẫn là 100 triệu đồng, nhưng số dư khả dụng tối đa còn 80 triệu đồng trước khi xét các khoản hạn chế khác. Khi thanh toán 20 triệu đồng được ghi Nợ, số dư sổ cái còn 80 triệu đồng và khoản giữ tương ứng được tất toán; không được vừa giữ 20 triệu đồng vừa ghi Nợ 20 triệu đồng như hai khoản giảm khả dụng độc lập.

**Phân biệt với phong tỏa pháp lý:** khoản giữ cho một lệnh chuyển tiền có thể được giải phóng khi lệnh bị từ chối hoặc hủy theo quy tắc sản phẩm. Khoản phong tỏa theo lệnh của cơ quan có thẩm quyền chỉ được gỡ theo căn cứ và thủ tục tương ứng. Không dùng thao tác “release hold” để bỏ qua lệnh phong tỏa còn hiệu lực.

## 2. Hồ sơ định danh một khoản giữ tiền

Một khoản giữ phải có mã duy nhất và đủ dữ liệu để có thể tái dựng trạng thái tại bất kỳ thời điểm nào. Hồ sơ tối thiểu nên gồm:

| Nhóm dữ liệu | Trường cần lưu | Mục đích |
|---|---|---|
| Định danh | Mã khoản giữ, mã yêu cầu gốc, mã giao dịch liên quan | Liên kết các lần điều chỉnh và ngăn tạo trùng |
| Chủ thể | Mã khách hàng, chủ tài khoản, người yêu cầu/đơn vị phát sinh | Xác định quyền và nghĩa vụ |
| Tài khoản | Số tài khoản, loại tài khoản, chi nhánh/đơn vị quản lý | Xác định nơi ảnh hưởng số dư |
| Số tiền | Đồng tiền, số tiền ban đầu, số tiền hiện còn giữ, đã sử dụng, đã giải phóng | Tính đúng số dư khả dụng |
| Căn cứ | Lệnh thanh toán, giao dịch thẻ, hợp đồng, tài sản bảo đảm hoặc văn bản phong tỏa | Chứng minh lý do giữ tiền |
| Phạm vi | Giữ toàn bộ hay một phần; cho phép ghi Có hay ghi Nợ; mục đích sử dụng | Xác định quyền giao dịch còn lại |
| Thời hạn | Thời điểm tạo, hiệu lực, ngày hết hạn hoặc điều kiện giải phóng | Quản lý vòng đời |
| Trạng thái | Chờ tạo, đang giữ, điều chỉnh, sử dụng một phần, đã giải phóng, đã tất toán, hết hạn, tranh chấp | Điều khiển nghiệp vụ |
| Kiểm soát | Người/hệ thống tạo, phê duyệt, lý do, mã sự kiện, thời điểm và kênh | Kiểm toán và đối soát |

Không dùng số tài khoản và số tiền làm định danh duy nhất. Một tài khoản có thể có nhiều khoản giữ hợp lệ cùng số tiền, ví dụ hai giao dịch chuyển tiền riêng biệt hoặc một khoản giữ thẻ và một khoản giữ theo hợp đồng. Mỗi khoản giữ phải có mã riêng và liên kết với đúng nghĩa vụ.

Nếu khoản giữ có thể được điều chỉnh nhiều lần, không ghi đè số tiền ban đầu. Lưu số tiền gốc và từng sự kiện tăng, giảm, sử dụng hoặc giải phóng để lịch sử luôn đầy đủ.

## 3. Mô hình số tiền và quy tắc theo dõi

Đối với một khoản giữ có thể điều chỉnh, cần tách các đại lượng:

- \(H_0\): số tiền giữ ban đầu.
- \(I\): tổng số tiền tăng thêm đã được chấp nhận.
- \(R\): tổng số tiền đã giải phóng/giảm khỏi khoản giữ.
- \(C\): tổng số tiền đã sử dụng để thanh toán hoặc chuyển thành nghĩa vụ đã hạch toán.
- \(H_{\text{còn}}\): số tiền hiện còn bị giữ.

Quan hệ kiểm soát:

\[
H_{\text{còn}} = H_0 + I - R - C
\]

Trong đó, mỗi sự kiện chỉ được tính một lần. Nếu một yêu cầu điều chỉnh mang số tiền mục tiêu mới, hệ thống phải chuyển từ số hiện tại sang số mục tiêu; không được cộng số mục tiêu vào số đang giữ. Nếu yêu cầu mang giá trị chênh lệch, phải ghi rõ đó là tăng/giảm bao nhiêu.

Số dư khả dụng của tài khoản có thể được tính khái quát:

\[
\text{Số dư khả dụng}
= \text{Số dư sổ cái}
- \text{Tổng khoản giữ còn hiệu lực}
- \text{Khoản phong tỏa chưa nằm trong khoản giữ}
- \text{Các khoản ghi Nợ đang chờ khác}
+ \text{Hạn mức được phép sử dụng}
\]

Phải bảo đảm không trừ cùng một nghĩa vụ ở nhiều thành phần. Ví dụ, nếu một lệnh đã được tính trong khoản giữ thì không trừ thêm lần nữa như một khoản ghi Nợ đang chờ riêng. Nếu giao dịch đã ghi Nợ vào sổ cái, phần tiền tương ứng phải được loại khỏi số giữ còn lại.

### 3.1. Quy tắc bất biến

Trong suốt vòng đời, các điều kiện sau phải luôn đúng:

1. Số tiền giữ còn lại không âm.
2. Tổng số tiền đã giải phóng và đã sử dụng không vượt số tiền ban đầu cộng các lần tăng hợp lệ.
3. Mỗi sự kiện điều chỉnh chỉ được áp dụng một lần.
4. Tổng khoản giữ có hiệu lực trên tài khoản không được làm số dư khả dụng âm ngoài hạn mức đã được phép.
5. Giải phóng hoặc sử dụng một khoản giữ không được tác động đến khoản giữ khác.
6. Số tiền, đồng tiền và tài khoản của sự kiện điều chỉnh phải khớp khoản giữ gốc.
7. Lịch sử phải cho biết ai/đơn vị nào thay đổi, vì sao, khi nào và theo căn cứ nào.

## 4. Vòng đời của một khoản giữ

| Trạng thái | Ý nghĩa | Hành động tiếp theo thường gặp |
|---|---|---|
| Chờ tạo | Yêu cầu giữ đã tiếp nhận nhưng chưa được chấp nhận | Kiểm tra số dư, căn cứ và thẩm quyền |
| Đang giữ | Số tiền đã được dành và làm giảm số dư khả dụng | Điều chỉnh, sử dụng, giải phóng hoặc chờ hết hạn |
| Đã điều chỉnh | Số tiền còn giữ đã thay đổi theo sự kiện hợp lệ | Tiếp tục theo dõi trên cùng mã khoản giữ |
| Sử dụng một phần | Một phần đã được thanh toán/ghi Nợ, phần còn lại vẫn bị giữ | Sử dụng tiếp hoặc giải phóng phần còn lại |
| Đã giải phóng một phần | Một phần được trả lại khả năng sử dụng | Giữ tiếp phần còn lại hoặc xử lý tiếp |
| Đã tất toán | Không còn tiền bị giữ; toàn bộ đã được sử dụng hoặc giải phóng | Lưu lịch sử, không nhận điều chỉnh thông thường |
| Hết hạn chờ xử lý | Đã đến hạn nhưng chưa xác định được trạng thái nghĩa vụ | Tra soát trước khi giải phóng hoặc gia hạn |
| Đang tranh chấp | Có yêu cầu đối chiếu hoặc khiếu nại về khoản giữ | Giữ theo căn cứ còn hiệu lực và chuyển xử lý |

Trạng thái “đã giải phóng” và “đã sử dụng” không giống nhau. Giải phóng làm tăng số dư khả dụng mà không tạo khoản chi; sử dụng làm giảm số dư khả dụng và thường đi kèm ghi Nợ khi thanh toán được hạch toán. Nếu khoản giữ được sử dụng một phần, trạng thái phải thể hiện cả số đã dùng và số còn giữ.

## 5. Theo dõi một khoản giữ qua nhiều lần điều chỉnh

Ví dụ dưới đây dùng một khoản giữ cho lệnh thanh toán của khách hàng doanh nghiệp. Tất cả số tiền cùng bằng VND; khoản giữ chưa được ghi vào sổ cái cho đến khi giao dịch thanh toán được hạch toán.

**Dữ kiện ban đầu:**

- Số dư sổ cái tài khoản: 120.000.000 VND.
- Một khoản giữ khác đang có hiệu lực: 8.000.000 VND.
- Tạo khoản giữ H-001 cho lệnh thanh toán: 30.000.000 VND.

| Thời điểm/sự kiện | Thay đổi của H-001 | H-001 còn giữ | Số dư sổ cái | Số dư khả dụng |
|---|---:|---:|---:|---:|
| Trước khi tạo H-001 | 0 | 0 | 120.000.000 | 112.000.000 |
| Tạo H-001 | +30.000.000 | 30.000.000 | 120.000.000 | 82.000.000 |
| Tăng khoản giữ | +15.000.000 | 45.000.000 | 120.000.000 | 67.000.000 |
| Giải phóng một phần | -5.000.000 | 40.000.000 | 120.000.000 | 72.000.000 |
| Thanh toán được ghi Nợ 25 triệu | -25.000.000 đã sử dụng | 15.000.000 | 95.000.000 | 72.000.000 |
| Giải phóng phần còn lại | -15.000.000 | 0 | 95.000.000 | 87.000.000 |

Diễn giải:

1. Trước khi tạo H-001, số dư khả dụng là 120 triệu trừ khoản giữ khác 8 triệu, còn 112 triệu.
2. Khi tạo H-001 30 triệu, số dư sổ cái không đổi; số dư khả dụng giảm còn 82 triệu.
3. Ngân hàng tăng khoản giữ thêm 15 triệu theo căn cứ mới. H-001 còn giữ 45 triệu; số dư khả dụng giảm còn 67 triệu.
4. Một phần 5 triệu được giải phóng. H-001 còn giữ 40 triệu; số dư khả dụng tăng lên 72 triệu.
5. Thanh toán 25 triệu được ghi Nợ. H-001 giảm còn 15 triệu và số dư sổ cái giảm từ 120 triệu xuống 95 triệu. Số dư khả dụng vẫn là 72 triệu vì phần giảm khoản giữ 25 triệu được bù đúng bằng bút toán ghi Nợ 25 triệu.
6. Khi nghĩa vụ còn lại không cần giữ nữa, giải phóng 15 triệu. Số dư sổ cái vẫn 95 triệu; số dư khả dụng tăng lên 87 triệu sau khi chỉ còn khoản giữ khác 8 triệu.

Kiểm tra tổng khoản H-001:

\[
30 + 15 - 5 - 25 - 15 = 0\ \text{triệu VND}
\]

Tổng số tiền đã giải phóng là 20 triệu; tổng số đã sử dụng là 25 triệu; tổng ban đầu và tăng thêm là 45 triệu. Các thành phần khớp nhau và khoản giữ đã tất toán.

### 5.1. Lịch sử sự kiện của H-001

Ngoài bảng số dư tổng hợp, ngân hàng cần lưu từng sự kiện:

| Mã sự kiện | Loại sự kiện | Giá trị | Số tiền còn giữ sau sự kiện | Căn cứ |
|---|---|---:|---:|---|
| EVT-001 | Tạo khoản giữ | +30.000.000 | 30.000.000 | Lệnh thanh toán gốc |
| EVT-002 | Tăng khoản giữ | +15.000.000 | 45.000.000 | Điều chỉnh giá trị nghĩa vụ được phê duyệt |
| EVT-003 | Giải phóng một phần | -5.000.000 | 40.000.000 | Xác nhận giảm nhu cầu giữ |
| EVT-004 | Sử dụng/ghi Nợ | -25.000.000 | 15.000.000 | Thanh toán một phần đã xác nhận |
| EVT-005 | Giải phóng phần còn lại | -15.000.000 | 0 | Nghĩa vụ còn lại được hủy/hoàn tất |

Mã sự kiện phải duy nhất trong phạm vi xử lý. Nếu hệ thống nhận lại EVT-003 do timeout, kết quả phải trả về trạng thái đã xử lý của EVT-003; không giải phóng thêm 5 triệu. Nếu một lần giảm khác được khách hàng yêu cầu hợp lệ, sự kiện đó phải có mã mới và căn cứ mới.

## 6. Tác động của giữ tiền đến bút toán

### 6.1. Tạo, tăng, giảm và giải phóng khoản giữ

Đối với khoản giữ chỗ mang tính dự phòng cho một giao dịch chưa ghi sổ, việc tạo, tăng, giảm hoặc giải phóng thường chỉ cập nhật số tiền bị hạn chế và số dư khả dụng. Các thao tác này không tự tạo bút toán Nợ/Có trên tài khoản tiền gửi.

Một số sản phẩm hoặc mô hình kế toán có thể dùng tài khoản ngoại bảng/tài khoản theo dõi cam kết để quản lý khoản giữ. Nếu có, ngân hàng phải phân biệt bút toán theo dõi đó với bút toán làm thay đổi số dư tiền gửi của khách hàng. Không suy ra rằng mọi khoản giữ đều phải ghi Nợ tài khoản khách hàng.

### 6.2. Sử dụng khoản giữ để thanh toán

Khi khoản giữ được sử dụng và giao dịch được hạch toán, bút toán tổng quát của lệnh chuyển tiền có thể là:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 25.000.000 | |
| Phải trả thanh toán/clearing | | 25.000.000 |

Đồng thời, số tiền giữ còn lại của H-001 giảm 25 triệu. Việc cập nhật khoản giữ và ghi Nợ phải được liên kết cùng một giao dịch nghiệp vụ để không có khoảng thời gian khách hàng bị giảm khả năng sử dụng hai lần hoặc được sử dụng lại phần tiền đã dành.

Nếu lệnh được gửi đi nhưng chưa xác định đã thanh toán hay chưa, không đánh dấu đã sử dụng khoản giữ chỉ dựa trên phản hồi timeout. Giữ trạng thái chờ và đối chiếu với sổ cái, thông điệp thanh toán, tài khoản đối ứng và ngân hàng nhận.

### 6.3. Giao dịch bị từ chối hoặc hoàn trả

Nếu lệnh bị từ chối trước khi ghi Nợ, khoản giữ được giải phóng theo quy tắc sản phẩm và bằng chứng từ chối. Nếu đã ghi Nợ rồi mới nhận hoàn trả, phải ghi nhận bút toán hoàn/ghi Có liên kết giao dịch gốc; khoản giữ không được khôi phục tùy tiện như thể chưa có thanh toán.

Ví dụ, đã sử dụng 25 triệu từ H-001 và sau đó ngân hàng nhận được khoản hoàn trả 25 triệu. Sổ cái tăng lại 25 triệu theo bút toán hoàn trả hợp lệ. Nếu nghĩa vụ gốc đã chấm dứt, phần H-001 còn giữ 15 triệu được giải phóng theo quyết định. Không vừa ghi Có hoàn trả 25 triệu vừa cộng lại 25 triệu vào khoản giữ mà không có căn cứ, vì điều đó có thể làm giảm số dư khả dụng hai lần.

## 7. Điều chỉnh tăng, giảm và giải phóng một phần

### 7.1. Tăng khoản giữ

Chỉ tăng khi có căn cứ làm tăng nghĩa vụ hoặc nhu cầu bảo đảm, ví dụ số tiền thanh toán cuối cùng lớn hơn số tiền ước tính, phí/thuế được phép giữ thêm hoặc hợp đồng yêu cầu tăng bảo đảm. Trước khi tăng, kiểm tra số dư khả dụng, hạn mức được phép, đồng tiền và thẩm quyền phê duyệt.

Nếu khách hàng không còn đủ số dư khả dụng, không được tự tăng khoản giữ làm số dư khả dụng âm ngoài hạn mức. Giao dịch cần bị từ chối, giảm số tiền hoặc chuyển cấp phê duyệt theo quy tắc sản phẩm.

### 7.2. Giảm khoản giữ

Giảm khoản giữ làm tăng số dư khả dụng. Cần xác định phần giảm là do nghĩa vụ giảm, do tính toán ban đầu thừa, do một phần giao dịch không còn cần bảo đảm hay do điều chỉnh sai cần khắc phục. Mỗi lần giảm phải nêu số tiền giảm, số tiền còn lại và căn cứ.

Phải phân biệt lệnh giảm theo **số tiền mục tiêu** và lệnh giảm theo **giá trị chênh lệch**:

- Nếu số tiền mục tiêu mới là 35 triệu trong khi đang giữ 45 triệu, số tiền phải giảm là 10 triệu và số còn giữ là 35 triệu.
- Nếu yêu cầu nói giảm 10 triệu, số tiền còn giữ cũng là 35 triệu.
- Không được hiểu số tiền mục tiêu 35 triệu là khoản giảm thêm 35 triệu, làm số còn giữ sai thành 10 triệu.

### 7.3. Giải phóng toàn bộ

Chỉ giải phóng toàn bộ khi nghĩa vụ đã hoàn tất, lệnh bị hủy/từ chối, thời hạn giữ kết thúc theo điều khoản hoặc có quyết định hợp lệ. Trước khi giải phóng, kiểm tra không có giao dịch đã được chấp nhận đang chờ quyết toán và không có căn cứ phong tỏa độc lập.

### 7.4. Hết hạn nhưng chưa rõ kết quả

Hết thời gian dự kiến không đồng nghĩa nghĩa vụ đã chấm dứt. Ví dụ, giao dịch thẻ có thể được gửi quyết toán muộn hoặc lệnh chuyển tiền đã được ngân hàng nhận xử lý nhưng phản hồi bị mất. Nếu giải phóng tự động khi chưa kiểm tra, khách hàng có thể sử dụng lại tiền trong khi giao dịch gốc vẫn được thanh toán.

Hồ sơ phải chuyển sang trạng thái hết hạn chờ xử lý, truy vấn bên phát sinh/đối tác, kiểm tra sổ cái và mã tham chiếu. Chỉ giải phóng khi có bằng chứng không còn nghĩa vụ hoặc quy tắc pháp lý/sản phẩm cho phép giải phóng sau thời hạn cụ thể.

## 8. Phân biệt gửi lại cùng yêu cầu với hai khoản giữ hợp lệ

Một yêu cầu giữ tiền có thể bị gửi lại do ứng dụng hoặc kết nối không nhận được phản hồi. Ngân hàng phải phân biệt lần gửi lại cùng yêu cầu với một yêu cầu giữ mới có căn cứ độc lập.

**Gửi lại cùng yêu cầu:** cùng mã yêu cầu gốc hoặc mã sự kiện điều chỉnh. Hệ thống trả về kết quả đã xử lý hoặc tiếp tục cùng một khoản giữ; không tạo khoản giữ mới và không giảm số dư khả dụng lần thứ hai.

**Hai yêu cầu hợp lệ:** có hai giao dịch/nghĩa vụ độc lập, mỗi giao dịch có mã riêng và được chấp nhận theo điều kiện sản phẩm. Hai khoản giữ có thể cùng tồn tại trên một tài khoản, kể cả khi số tiền và người thụ hưởng giống nhau. Mỗi khoản phải được đối chiếu và tất toán riêng.

| Dấu hiệu | Gửi lại cùng yêu cầu | Hai khoản giữ hợp lệ |
|---|---|---|
| Mã yêu cầu | Cùng mã gốc/sự kiện gốc | Hai mã riêng |
| Căn cứ | Một nghĩa vụ được gửi lại do chưa rõ phản hồi | Hai nghĩa vụ hoặc giao dịch riêng |
| Mã khoản giữ | Một mã khoản giữ | Mỗi khoản giữ có mã riêng |
| Tác động số dư khả dụng | Chỉ một lần | Cộng dồn hai khoản giữ |
| Điều chỉnh/giải phóng | Theo lịch sử khoản giữ gốc | Theo từng khoản, không giải phóng chéo |
| Đối soát | Truy vấn kết quả sự kiện gốc | Đối chiếu độc lập từng giao dịch |

Đối với chuyển tiền, cần phân biệt rõ: một lệnh bị gửi lại không được tạo thêm khoản giữ và không được ghi Nợ lần hai; hai lệnh chuyển tiền độc lập được khách hàng xác nhận có thể cùng trừ tiền nếu cả hai đáp ứng điều kiện số dư, hạn mức và phê duyệt. Không kết luận giao dịch trùng chỉ vì cùng số tiền/tài khoản/người nhận; cần kiểm tra mã lệnh, mã yêu cầu, bằng chứng xác nhận và bút toán.

## 9. Nhiều khoản giữ trên cùng tài khoản

Một tài khoản có thể đồng thời có khoản giữ cho chuyển tiền, thẻ, bảo đảm nghĩa vụ, lệnh phong tỏa và các khoản giữ khác. Cần tổng hợp đúng các khoản đang có hiệu lực và phân biệt căn cứ của từng khoản.

Ví dụ, số dư sổ cái 100 triệu đồng có:

- Khoản giữ H-A cho chuyển tiền: 20 triệu đồng.
- Khoản giữ H-B cho giao dịch thẻ: 5 triệu đồng.
- Khoản phong tỏa theo quyết định: 10 triệu đồng, chưa được phản ánh trong H-A/H-B.

Số dư khả dụng tối đa là 65 triệu đồng trước khi xét các khoản ghi Nợ đang chờ hoặc hạn mức. Nếu H-A được giải phóng, chỉ 20 triệu đồng được trả lại khả năng sử dụng; H-B và khoản phong tỏa 10 triệu vẫn còn hiệu lực. Không được giải phóng toàn bộ hạn chế trên tài khoản chỉ vì một khoản giữ đã tất toán.

Mỗi khoản phải có thứ tự ưu tiên xử lý khi số dư không đủ, nếu pháp luật/hợp đồng quy định. Không tự chọn khoản nào được ưu tiên chỉ dựa trên thời điểm tạo; cần theo căn cứ, mức độ ưu tiên pháp lý và quy tắc sản phẩm.

## 10. Kiểm soát khi tải cao và đối soát giao dịch chưa rõ

Trong giờ cao điểm, nhiều yêu cầu giữ, tăng, giảm hoặc giải phóng có thể đến đồng thời từ các kênh khác nhau. Nếu mỗi kênh tính số dư khả dụng trên dữ liệu cũ, tổng khoản giữ có thể vượt số dư được phép hoặc một khoản có thể bị giải phóng hai lần.

Yêu cầu nghiệp vụ cần quy định:

- **Độ trễ:** đo thời gian từ khi tiếp nhận yêu cầu đến khi khoản giữ được xác nhận và số dư khả dụng được cập nhật trên các kênh. Theo dõi SLA theo loại sự kiện, p95/p99, tỷ lệ timeout và số yêu cầu chờ; ngưỡng cụ thể theo sản phẩm và cam kết ngân hàng.
- **Tính đúng của số dư:** mỗi thay đổi phải được kiểm tra trên tổng các khoản giữ đang hiệu lực, số dư sổ cái, phong tỏa và hạn mức; không để hai yêu cầu đồng thời cùng dành một phần số dư.
- **Cập nhật một lần:** mã yêu cầu/mã sự kiện phải duy nhất; retry cùng sự kiện không tạo thêm giữ, giải phóng hoặc bút toán.
- **Thứ tự điều chỉnh:** nếu tăng, giảm và sử dụng cùng xảy ra gần nhau, phải có thứ tự hiệu lực và số phiên bản khoản giữ để không áp dụng sự kiện trên trạng thái cũ.
- **Kết quả chưa rõ:** timeout không đồng nghĩa yêu cầu đã thành công hay thất bại. Truy vấn mã gốc, kiểm tra lịch sử sự kiện, trạng thái khoản giữ, số dư khả dụng, bút toán và phản hồi hệ thống thanh toán trước khi gửi lại.
- **Đối soát:** so danh sách yêu cầu đã được chấp nhận với tổng khoản giữ theo tài khoản, mã giao dịch, đồng tiền và trạng thái; đối chiếu phần đã sử dụng với bút toán Nợ/Có và phần đã giải phóng với số dư khả dụng.

Đối soát phải so cả số lượng và giá trị. Một khoản giữ thiếu và một khoản giữ thừa cùng số tiền có thể làm tổng giá trị khớp nhưng từng tài khoản vẫn sai. Ngược lại, số lượng khoản giữ có thể khớp nhưng giá trị từng khoản bị điều chỉnh sai. Mỗi khoản chênh cần có mã tài khoản, mã khoản giữ, số tiền, đồng tiền, sự kiện gần nhất, trạng thái, đơn vị xử lý và thời hạn.

Không giải phóng khoản giữ chỉ vì kênh giao dịch hết thời gian chờ. Nếu không rõ lệnh gốc đã được chấp nhận hay chưa, cần tra soát với hệ thống thanh toán hoặc đối tác. Khi đã xác định không còn nghĩa vụ, giải phóng theo đúng số còn giữ; nếu đã có bút toán ghi Nợ, xử lý hoàn trả bằng bút toán liên kết thay vì khôi phục khoản giữ như thể chưa từng sử dụng.

## 11. Ví dụ ngoại lệ cần xử lý

### 11.1. Yêu cầu tăng khoản giữ bị gửi lại

H-001 đang giữ 30 triệu đồng. Ngân hàng nhận sự kiện tăng EVT-002 thêm 15 triệu đồng và đã cập nhật số còn giữ thành 45 triệu, nhưng phản hồi về kênh bị timeout. Kênh gửi lại EVT-002.

Ngân hàng phải nhận diện EVT-002 đã được xử lý và trả về số còn giữ 45 triệu. Không cộng thêm 15 triệu thành 60 triệu. Nếu có một yêu cầu tăng mới thêm 10 triệu cho cùng nghĩa vụ, yêu cầu đó phải có mã sự kiện mới, căn cứ và kiểm tra số dư khả dụng riêng.

### 11.2. Hai khoản giữ riêng cùng số tiền

Khách hàng xác nhận hai lệnh chuyển riêng biệt, mỗi lệnh 10 triệu đồng, có hai mã giao dịch và hai lần xác nhận. Ngân hàng tạo H-A và H-B, mỗi khoản giữ 10 triệu đồng. Nếu tài khoản có đủ số dư và hai lệnh được chấp nhận, tổng số tiền bị giữ là 20 triệu đồng. Đây không phải giữ trùng chỉ vì số tiền giống nhau.

### 11.3. Giao dịch đã ghi Nợ nhưng khoản giữ chưa giảm

Sổ cái đã ghi Nợ 25 triệu đồng nhưng H-001 vẫn hiển thị còn giữ 40 triệu. Nếu số tiền ghi Nợ đã sử dụng một phần khoản giữ này, số dư khả dụng có thể bị giảm hai lần. Ngân hàng cần đối chiếu mã lệnh và mã khoản giữ, xác định giao dịch nào đã tiêu thụ khoản giữ, rồi cập nhật sự kiện sử dụng 25 triệu liên kết với bút toán. Không xóa bút toán hoặc giải phóng toàn bộ khoản giữ để ép số dư khớp.

### 11.4. Đã hết hạn nhưng nhận quyết toán muộn

Khoản giữ giao dịch thẻ đã đến thời điểm hết hạn dự kiến nhưng ngân hàng chưa nhận được thông điệp quyết toán cuối. Không tự động giải phóng nếu quy tắc tuyến thanh toán cho phép quyết toán muộn và chưa có bằng chứng giao dịch bị hủy. Đưa khoản giữ vào danh sách chờ tra soát, áp dụng thời hạn xử lý và chỉ giải phóng theo quy tắc đã phê duyệt.

## 12. Tiêu chí nghiệm thu nghiệp vụ

Chức năng quản lý khoản giữ tiền qua nhiều lần điều chỉnh được nghiệm thu khi đáp ứng các điều kiện sau:

1. **Định danh khoản giữ:** mỗi khoản có mã ổn định, liên kết khách hàng, tài khoản, đồng tiền, giao dịch/căn cứ và thời hạn; không dùng riêng số tiền làm khóa nhận diện.
2. **Lưu số tiền theo thành phần:** phân biệt số tiền ban đầu, tăng thêm, đã giải phóng, đã sử dụng và số còn giữ; có thể tái tính từ lịch sử sự kiện.
3. **Tính đúng số dư khả dụng:** tổng khoản giữ và phong tỏa được trừ đúng một lần; số dư sổ cái không thay đổi khi chỉ tạo/điều chỉnh/giải phóng khoản giữ chưa ghi sổ.
4. **Điều chỉnh tăng có căn cứ:** số tiền tăng, lý do, thẩm quyền và số dư khả dụng sau tăng được kiểm tra; không vượt quá số tiền được phép giữ.
5. **Điều chỉnh giảm chính xác:** phân biệt số tiền mục tiêu với số tiền chênh lệch; số còn giữ sau giảm được tính đúng và không âm.
6. **Giải phóng đúng phạm vi:** giải phóng một phần chỉ tăng khả năng sử dụng đúng phần đó; giải phóng toàn bộ chỉ khi có căn cứ và không xóa các khoản giữ/phong tỏa khác.
7. **Sử dụng khoản giữ đúng bút toán:** khi thanh toán được ghi sổ, khoản giữ giảm đúng số đã sử dụng và bút toán Nợ/Có liên kết giao dịch gốc; không giảm khả năng sử dụng hai lần.
8. **Xử lý từ chối/hoàn trả:** lệnh bị từ chối giải phóng khoản giữ theo quy tắc; khoản đã ghi Nợ rồi hoàn trả phải có bút toán hoàn liên kết, không tự khôi phục khoản giữ sai.
9. **Phân biệt retry và yêu cầu riêng:** gửi lại cùng mã sự kiện không thay đổi khoản giữ lần thứ hai; hai nghĩa vụ độc lập có mã riêng được theo dõi thành hai khoản giữ và cộng dồn đúng.
10. **Kiểm soát thời hạn:** khoản hết hạn nhưng chưa rõ kết quả được chuyển tra soát; không giải phóng tự động trái quy tắc hoặc giữ vô thời hạn không có chủ sở hữu xử lý.
11. **Đối soát được:** đối chiếu lịch sử khoản giữ với số dư khả dụng, số dư sổ cái, bút toán, giao dịch thanh toán và thông điệp đối tác; so cả số lượng và tổng giá trị.
12. **Đáp ứng tải cao:** đo được độ trễ tạo/điều chỉnh/giải phóng và cập nhật số dư theo SLA, p95/p99; không có khoản giữ trùng, giải phóng lặp, số dư âm ngoài hạn mức hoặc sự kiện mất dấu vết.
13. **Có lịch sử kiểm toán:** lưu người/đơn vị tạo và phê duyệt, thời điểm, lý do, căn cứ, mã sự kiện, số tiền trước/sau và liên kết giao dịch; không sửa/xóa lịch sử đã ghi nhận.

## 13. Kết luận theo dõi khoản giữ

Một khoản giữ chỉ được xem là quản lý đúng khi ngân hàng giải thích được số tiền ban đầu, từng lần tăng/giảm, phần đã sử dụng, phần đã giải phóng và số còn giữ tại thời điểm tra soát. Mỗi sự kiện phải gắn với cùng mã khoản giữ, có mã sự kiện riêng và có căn cứ hợp lệ. Số dư khả dụng phải được tính từ tổng các khoản giữ còn hiệu lực cùng những hạn chế khác, trong khi số dư sổ cái chỉ thay đổi khi có bút toán tài chính.

Khi có retry, nhiều lệnh cùng lúc hoặc timeout, cần truy vấn mã gốc và đối chiếu lịch sử sự kiện, số dư, bút toán và trạng thái thanh toán trước khi điều chỉnh tiếp. Cách theo dõi này giúp ngân hàng không giữ tiền hai lần, không giải phóng quá mức, không ghi Nợ lặp và có thể chứng minh chính xác quyền sử dụng tiền của khách hàng qua từng thời điểm.
