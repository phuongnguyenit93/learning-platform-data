# Chuyển tiền khi tài khoản nhận bị hạn chế giao dịch

Khi khách hàng chuyển tiền nội bộ, ngân hàng phải kiểm tra cả tài khoản nguồn và tài khoản nhận. Tài khoản nguồn có đủ số dư, quyền ghi Nợ và hạn mức không có nghĩa tài khoản nhận chắc chắn được phép nhận tiền. Tài khoản nhận có thể bị khóa Ghi Có, phong tỏa toàn bộ hoặc một phần, hạn chế theo kênh, tạm ngừng do hồ sơ khách hàng, hoặc được phép nhận tiền nhưng số tiền nhận phải tiếp tục bị phong tỏa.

Vì vậy, ngân hàng cần xác định **hạn chế áp dụng cho loại giao dịch nào, số tiền nào, có hiệu lực từ khi nào và kết quả của lệnh chuyển tiền là từ chối, ghi Có nhưng bị hạn chế sử dụng hay chờ xử lý**. Mỗi kết quả có tác động khác nhau đến số dư người chuyển, số dư người nhận, khoản giữ chỗ, phí và hạn mức.

Bài này tập trung vào chuyển tiền giữa hai tài khoản trong cùng ngân hàng khi tài khoản nhận bị hạn chế. Trọng tâm là phân biệt quyền nhận tiền với quyền sử dụng tiền, xác định thời điểm kiểm tra hạn chế, xử lý hai chân Ghi Nợ/Ghi Có, hoàn trả và đối soát. Các ví dụ bút toán minh họa quan hệ Nợ/Có; tên tài khoản kế toán cụ thể phụ thuộc hệ thống tài khoản và chính sách của ngân hàng.

## 1. Phân biệt hạn chế nhận tiền và hạn chế sử dụng tiền

Một trạng thái “bị hạn chế” không đủ để quyết định lệnh chuyển tiền phải bị từ chối. Ngân hàng phải biết chính xác quyền nào bị hạn chế.

| Loại hạn chế tại tài khoản nhận | Ý nghĩa nghiệp vụ | Cách xử lý khoản chuyển đến |
|---|---|---|
| Cấm Ghi Có | Tài khoản không được nhận khoản tiền mới trong phạm vi quyết định. | Từ chối Ghi Có; xử lý hoàn trả hoặc khoản chờ theo căn cứ. |
| Cho phép Ghi Có nhưng cấm Ghi Nợ | Tài khoản vẫn nhận tiền nhưng chủ tài khoản không được rút/chuyển tiền ra. | Có thể Ghi Có nếu lệnh và quyết định cho phép; số tiền có thể không khả dụng. |
| Phong tỏa toàn bộ số dư | Toàn bộ số dư và có thể cả khoản phát sinh mới bị hạn chế theo nội dung quyết định. | Phải xác định khoản Ghi Có mới có thuộc phạm vi phong tỏa không; không tự động coi là được tự do sử dụng. |
| Phong tỏa một khoản tiền xác định | Chỉ một phần số dư bị hạn chế. | Có thể Ghi Có; phải xác định phần tiền mới có bị bổ sung vào phạm vi phong tỏa hay không. |
| Giữ chỗ cho giao dịch khác | Một khoản tiền đã được dành riêng cho lệnh đang xử lý. | Không nhất thiết chặn Ghi Có; cần kiểm tra số dư và quy tắc giữ chỗ. |
| Hạn chế một kênh | Tài khoản bị chặn nhận qua một kênh hoặc phương thức cụ thể. | Có thể nhận qua kênh khác nếu hồ sơ và chính sách cho phép. |
| Tạm ngừng do hồ sơ khách hàng | Khách hàng cần cập nhật hoặc xác minh thông tin. | Phải xem chính sách quy định chặn Ghi Có, Ghi Nợ hay cả hai. |
| Tài khoản đóng/không còn tồn tại | Quan hệ tài khoản đã chấm dứt hoặc không còn đủ điều kiện nhận tiền. | Không Ghi Có vào tài khoản đóng; xử lý từ chối/trả lại theo quy trình. |

**Cấm Ghi Có** khác với **cho phép Ghi Có nhưng cấm sử dụng tiền**. Ở trường hợp thứ nhất, khoản chuyển không được ghi vào tài khoản nhận. Ở trường hợp thứ hai, khoản chuyển có thể được ghi Có nhưng làm tăng phần số dư bị hạn chế, không làm tăng số dư khả dụng.

Không được suy luận từ một nhãn trạng thái chung như “blocked”, “restricted” hoặc “dormant”. Hồ sơ hạn chế phải chỉ rõ loại quyền bị chặn và phạm vi áp dụng.

## 2. Hồ sơ hạn chế của tài khoản nhận

Trước khi quyết định kết quả chuyển tiền, ngân hàng cần truy xuất hồ sơ tài khoản và hồ sơ hạn chế có hiệu lực.

| Dữ liệu/hồ sơ | Nội dung cần xác định | Tác động đến lệnh |
|---|---|---|
| Hồ sơ tài khoản nhận | Mã tài khoản, chủ tài khoản, đồng tiền, loại tài khoản, trạng thái hoạt động. | Xác nhận đúng đích chuyển và khả năng nhận tiền. |
| Hồ sơ hạn chế | Mã quyết định, loại hạn chế, phạm vi Ghi Nợ/Ghi Có, số tiền, kênh và thời hạn. | Xác định lệnh được nhận, bị từ chối hay phải chờ. |
| Căn cứ ban hành | Chủ thể có thẩm quyền, yêu cầu pháp lý, yêu cầu bảo mật hoặc chính sách ngân hàng. | Xác nhận hạn chế hợp lệ và phạm vi áp dụng. |
| Thời điểm hiệu lực | Ngày giờ bắt đầu, kết thúc, múi giờ và thời điểm ngân hàng ghi nhận. | Xác định lệnh nào bị ảnh hưởng. |
| Hồ sơ số dư | Số dư sổ cái, khả dụng, giữ chỗ và phần phong tỏa trước giao dịch. | Tính số dư sau khi nhận tiền. |
| Hồ sơ quyền nhận tiền | Điều kiện sản phẩm, đồng tiền, giới hạn nhận và quyền Ghi Có. | Xác định tài khoản có được nhận loại tiền và giao dịch này không. |
| Hồ sơ tra soát | Lệnh đang chờ, khoản tiền chưa rõ kết quả và mã tham chiếu. | Tránh xử lý lặp hoặc trả tiền khi lệnh gốc đã thành công. |

### 2.1. Phạm vi phong tỏa phải nêu rõ khoản tiền mới

Một quyết định có thể phong tỏa số dư tại một thời điểm, phong tỏa một số tiền cố định hoặc hạn chế mọi khoản tiền phát sinh trong thời gian hiệu lực. Đây là những phạm vi khác nhau.

Ví dụ, tài khoản có 50 triệu đồng và quyết định phong tỏa 20 triệu đồng đang có tại thời điểm ban hành. Sau đó tài khoản nhận thêm 5 triệu đồng. Ngân hàng phải căn cứ nội dung quyết định để xác định:

- Chỉ giữ 20 triệu đồng đã xác định, phần tiền mới vẫn được xử lý theo quyền còn lại; hoặc
- Phần tiền mới cũng thuộc phạm vi phong tỏa; hoặc
- Cần chờ làm rõ vì nội dung quyết định chưa xác định được cách áp dụng.

Không tự mở rộng phong tỏa sang mọi khoản Ghi Có nếu căn cứ chỉ giới hạn một khoản tiền cụ thể. Cũng không tự coi khoản tiền đến sau là tự do sử dụng nếu quyết định có hiệu lực với mọi khoản phát sinh.

### 2.2. Hạn chế theo tài khoản, khách hàng và giao dịch

Hạn chế có thể áp dụng cho một tài khoản cụ thể, nhiều tài khoản của cùng khách hàng hoặc một loại giao dịch. Ngân hàng cần xác định đúng phạm vi được ban hành. Không tự lan hạn chế từ một tài khoản sang tài khoản khác chỉ vì cùng chủ tài khoản, trừ khi quyết định hoặc quy định áp dụng cho phép.

Ngược lại, nếu quyết định áp dụng ở cấp khách hàng và bao gồm tất cả tài khoản thuộc phạm vi, chỉ kiểm tra trạng thái của một tài khoản riêng lẻ là chưa đủ.

## 3. Ma trận quyết định đối với lệnh chuyển đến

Kết quả phụ thuộc loại hạn chế và trạng thái lệnh tại thời điểm ngân hàng chấp nhận giao dịch.

| Trạng thái tài khoản nhận | Quyết định với khoản chuyển đến | Tác động đến người chuyển |
|---|---|---|
| Được phép Ghi Có, không có hạn chế khác | Ghi Có bình thường. | Ghi Nợ nguồn và Ghi Có đích; lệnh hoàn tất. |
| Được phép Ghi Có nhưng khóa Ghi Nợ | Ghi Có vào tài khoản nhận; đánh dấu khoản tiền không khả dụng theo phạm vi hạn chế. | Người chuyển bị Ghi Nợ; lệnh có thể hoàn tất nếu các điều kiện khác đạt. |
| Phong tỏa một phần, khoản chuyển không thuộc phần bị cấm | Ghi Có; xác định phần mới có bị phong tỏa hay không theo quyết định. | Ghi Nợ nguồn và Ghi Có đích hoặc ghi vào trạng thái chờ nếu phạm vi chưa rõ. |
| Phong tỏa toàn bộ, quyết định bao gồm khoản phát sinh mới | Chỉ Ghi Có theo cách thức được quyết định cho phép; khoản tiền vẫn bị hạn chế. | Có thể hoàn tất Ghi Có nhưng người nhận không được sử dụng tiền. |
| Cấm Ghi Có | Không ghi Có vào tài khoản nhận. | Từ chối trước khi ghi Nợ nếu có thể; nếu đã ghi Nợ thì hoàn/treo theo trạng thái. |
| Tài khoản đóng | Không ghi Có vào tài khoản đã đóng. | Từ chối hoặc trả lại; không tự chuyển sang tài khoản khác. |
| Không xác định được phạm vi hạn chế | Chuyển trạng thái chờ kiểm tra; không tự giả định được phép. | Chưa xác nhận hoàn tất; giữ trạng thái và tiền theo quy tắc an toàn đã phê duyệt. |

### 3.1. Khi nào Ghi Có nhưng vẫn bị phong tỏa?

Nếu hạn chế chỉ cấm Ghi Nợ hoặc quyết định cho phép nhận tiền, ngân hàng có thể Ghi Có khoản chuyển đến. Khi đó:

- Số dư sổ cái tăng theo số tiền nhận.
- Số dư khả dụng có thể không tăng.
- Phần phong tỏa được cập nhật theo số tiền và phạm vi quyết định.
- Người nhận có thể xem khoản tiền đã đến nhưng không thể rút/chuyển ra.
- Sao kê phải thể hiện khoản Ghi Có và trạng thái hạn chế phù hợp.

Không được ghi Có vào số dư khả dụng rồi mới khóa lại sau đó nếu quy tắc yêu cầu khoản tiền phải bị hạn chế ngay khi nhận.

### 3.2. Khi nào phải từ chối Ghi Có?

Nếu hồ sơ quy định tài khoản không được nhận khoản tiền mới, lệnh phải bị từ chối trước khi tạo bút toán Ghi Có. Nếu hệ thống chưa ghi Nợ nguồn, giải phóng mọi khoản giữ chỗ và trả kết quả từ chối cho người chuyển.

Nếu nguồn đã bị ghi Nợ trước khi phát hiện tài khoản nhận bị cấm Ghi Có, ngân hàng phải theo dõi khoản tiền như một giao dịch chưa hoàn tất, hoàn lại nguồn hoặc giữ ở khoản phải trả/chờ xử lý theo căn cứ. Không được báo thành công khi người nhận chưa được Ghi Có.

## 4. Quy trình chuyển tiền nội bộ và thời điểm kiểm tra hạn chế

Một lệnh chuyển nội bộ thường có các bước: tạo lệnh, xác thực quyền, kiểm tra nguồn, kiểm tra đích, giữ chỗ/ghi Nợ, Ghi Có và trả kết quả. Việc kiểm tra hạn chế ở tài khoản nhận cần được thực hiện lại tại mốc chấp nhận/ghi sổ theo quy tắc ngân hàng.

~~~mermaid
sequenceDiagram
    participant S as Người chuyển
    participant B as Ngân hàng
    participant A as Tài khoản nguồn
    participant R as Tài khoản nhận

    S->>B: Gửi lệnh chuyển nội bộ
    B->>B: Kiểm tra quyền, chữ ký và hạn mức
    B->>A: Kiểm tra số dư khả dụng
    B->>R: Kiểm tra trạng thái và quyền Ghi Có
    R-->>B: Cho phép / Ghi Có có hạn chế / Từ chối / Chờ xác minh
    alt Được phép Ghi Có
        B->>A: Ghi Nợ nguồn
        B->>R: Ghi Có đích
        B-->>S: Xác nhận kết quả
    else Được phép Ghi Có nhưng tiền bị hạn chế
        B->>A: Ghi Nợ nguồn
        B->>R: Ghi Có và đánh dấu phần tiền bị hạn chế
        B-->>S: Thông báo đã chuyển, người nhận chưa thể sử dụng tiền
    else Cấm Ghi Có
        B-->>S: Từ chối; giải phóng giữ chỗ nếu có
    else Chưa rõ phạm vi
        B-->>S: Chuyển tra soát/chờ xác minh
    end
~~~

Sơ đồ là luồng nghiệp vụ khái quát. Nếu ngân hàng dùng cơ chế giữ chỗ trước, phải thể hiện bước giữ chỗ và điều kiện chuyển thành ghi Nợ. Nếu hai chân ghi sổ không thể hoàn tất đồng thời, khoản tiền phải có trạng thái trung gian và tài khoản đối ứng phù hợp.

### 4.1. Kiểm tra tại thời điểm nào?

Cần phân biệt:

- Thời điểm khách hàng tạo lệnh.
- Thời điểm lệnh được duyệt.
- Thời điểm ngân hàng tiếp nhận/chấp nhận.
- Thời điểm ghi Nợ nguồn.
- Thời điểm Ghi Có tài khoản nhận.
- Thời điểm giao dịch hoàn tất.

Nếu tài khoản nhận bị hạn chế sau khi khách hàng tạo lệnh nhưng trước khi ngân hàng chấp nhận, phải áp dụng hạn chế có hiệu lực tại thời điểm chấp nhận. Nếu hạn chế phát sinh sau khi lệnh đã được chấp nhận hợp lệ và hai chân đã ghi sổ, không tự đảo giao dịch chỉ vì trạng thái hiện tại đã thay đổi; xử lý theo quyết định và trạng thái thực tế.

### 4.2. Trạng thái hạn chế phải có thời điểm hiệu lực

Hồ sơ hạn chế cần có thời điểm hiệu lực rõ ràng, không chỉ có ngày cập nhật. Nếu một quyết định được nhập vào hệ thống lúc 15:00 nhưng có hiệu lực từ 14:00, ngân hàng phải xác định cách xử lý giao dịch đã được chấp nhận trong khoảng đó theo căn cứ và quy trình. Không dùng thời điểm nhân viên nhập dữ liệu thay cho thời điểm hiệu lực pháp lý.

## 5. Trạng thái của lệnh chuyển tiền

Một lệnh chuyển đến tài khoản bị hạn chế cần có trạng thái đủ rõ để người chuyển, người nhận và bộ phận vận hành hiểu khoản tiền đang ở đâu.

| Trạng thái | Ý nghĩa | Tác động đến số dư |
|---|---|---|
| Mới tạo | Khách hàng vừa nhập lệnh. | Chưa ghi Nợ/Ghi Có. |
| Đang kiểm tra | Đang xác thực quyền, số dư, hạn mức và trạng thái tài khoản nhận. | Chưa có bút toán chính thức; có thể chưa giữ chỗ. |
| Đã giữ chỗ | Số tiền nguồn được dành riêng cho lệnh. | Số dư khả dụng nguồn giảm; số dư sổ cái có thể chưa đổi. |
| Đã chấp nhận | Ngân hàng xác nhận lệnh đủ điều kiện xử lý. | Hạn mức có thể được tiêu thụ theo quy tắc. |
| Đã ghi Nợ nguồn | Nghĩa vụ tiền gửi của người chuyển đã giảm. | Số dư sổ cái nguồn giảm. |
| Đã Ghi Có đích | Nghĩa vụ tiền gửi của ngân hàng với người nhận tăng. | Số dư sổ cái đích tăng; khả dụng phụ thuộc hạn chế. |
| Đã Ghi Có nhưng bị hạn chế | Tiền đã vào tài khoản nhận nhưng không được sử dụng. | Số dư sổ cái tăng, số dư khả dụng không tăng tương ứng. |
| Bị từ chối | Lệnh không được thực hiện. | Không được để lại khoản Ghi Nợ/Ghi Có chưa có căn cứ; giữ chỗ được giải phóng. |
| Chờ hoàn trả | Nguồn đã bị ghi Nợ nhưng chưa thể Ghi Có đích hoặc cần trả lại. | Theo dõi khoản phải trả/chờ xử lý; chưa được báo hoàn tất. |
| Đã hoàn trả | Tiền đã được trả lại tài khoản nguồn. | Số dư nguồn tăng lại theo bút toán hoàn. |
| Đang tra soát | Chưa rõ kết quả tại một hoặc cả hai chân. | Giữ nguyên mã lệnh và khoản tiền liên quan; không tạo lệnh mới thay thế. |

Không nên dùng một trạng thái “thành công” nếu mới chỉ ghi Nợ nguồn nhưng chưa Ghi Có đích. Nếu tiền đã Ghi Có nhưng bị phong tỏa, trạng thái phải cho biết giao dịch chuyển đã hoàn tất và khoản tiền nhận bị hạn chế sử dụng.

## 6. Ảnh hưởng đến số dư và hạn mức của hai bên

### 6.1. Tài khoản nguồn

Ngân hàng phải kiểm tra:

- Số dư sổ cái và số dư khả dụng.
- Khoản giữ chỗ và phong tỏa hiện có.
- Hạn mức mỗi giao dịch và hạn mức trong ngày.
- Quyền lập/duyệt lệnh và quy tắc chữ ký.
- Phí chuyển tiền và đồng tiền thu phí.
- Trạng thái của các lệnh khác đang chờ.

Nếu lệnh bị từ chối trước khi ghi Nợ, số dư sổ cái nguồn không đổi; khoản giữ chỗ (nếu đã tạo) phải được giải phóng. Nếu đã ghi Nợ rồi mới không thể Ghi Có đích, phải ghi nhận khoản phải trả/chờ hoàn hoặc hoàn nguồn theo trạng thái.

### 6.2. Tài khoản nhận

Tài khoản nhận có thể có hạn mức nhận tiền theo ngày, theo giao dịch, theo loại tài khoản hoặc theo sản phẩm. Ngoài ra, số dư nhận có thể bị hạn chế do phong tỏa.

Ngân hàng cần xác định:

- Tài khoản có được nhận tiền nội bộ không.
- Có giới hạn số tiền nhận hoặc số lần nhận không.
- Khoản nhận có thuộc phạm vi phong tỏa hiện tại không.
- Số dư sổ cái tăng hay khoản tiền được đưa vào tài khoản chờ.
- Số dư khả dụng tăng bao nhiêu.
- Khoản nhận có làm thay đổi hạn mức hoặc nghĩa vụ khác không.

### 6.3. Tiêu thụ và hoàn lại hạn mức

Hạn mức chuyển tiền của người chuyển thường được tiêu thụ tại mốc ngân hàng chấp nhận lệnh hoặc ghi Nợ, tùy quy tắc sản phẩm. Lệnh bị từ chối trước mốc này phải giải phóng phần hạn mức đã giữ. Nếu lệnh đã được chấp nhận rồi bị trả lại, việc hoàn hạn mức phải theo chính sách đã công bố; không mặc định hoàn ngay khi tạo lệnh trả lại.

Hạn mức nhận của tài khoản đích cũng cần xác định mốc tiêu thụ: khi Ghi Có, khi chấp nhận hoặc khi khoản tiền được giải phóng. Nếu khoản chuyển được Ghi Có nhưng bị phong tỏa, ngân hàng phải làm rõ hạn mức nhận được tính theo tổng Ghi Có hay chỉ số tiền khả dụng.

## 7. Bút toán theo từng kết quả

### 7.1. Chuyển thành công, tài khoản nhận được phép sử dụng tiền

Giả sử khách hàng A chuyển 5.000.000 đồng cho khách hàng B cùng ngân hàng. Không có phí trong ví dụ.

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Nghĩa vụ tiền gửi khách hàng A | 5.000.000 |  |
| Nghĩa vụ tiền gửi khách hàng B |  | 5.000.000 |

Số dư sổ cái A giảm 5 triệu đồng; số dư sổ cái B tăng 5 triệu đồng. Nếu không có hạn chế khác, số dư khả dụng B tăng tương ứng.

### 7.2. Tài khoản nhận được phép Ghi Có nhưng tiền bị phong tỏa

Bút toán chuyển tiền vẫn có thể ghi nhận hai chân như giao dịch bình thường:

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Nghĩa vụ tiền gửi khách hàng A | 5.000.000 |  |
| Nghĩa vụ tiền gửi khách hàng B |  | 5.000.000 |

Đồng thời, hồ sơ hạn chế/sổ phụ phải ghi nhận 5 triệu đồng thuộc phần bị hạn chế nếu quyết định bao gồm khoản phát sinh mới. Khi đó:

- Số dư sổ cái B tăng 5 triệu đồng.
- Số dư khả dụng B không tăng phần bị phong tỏa.
- Khoản phong tỏa được cập nhật theo phạm vi quyết định.
- Không phát sinh một khoản Ghi Nợ thứ hai để “giữ” số tiền đã Ghi Có.

### 7.3. Từ chối trước khi ghi Nợ nguồn

Nếu ngân hàng phát hiện tài khoản nhận cấm Ghi Có trước khi chấp nhận lệnh:

- Không ghi Nợ tài khoản nguồn.
- Không ghi Có tài khoản nhận.
- Nếu đã giữ chỗ, giải phóng đúng khoản giữ chỗ.
- Hạn mức đã giữ tạm được giải phóng theo quy tắc.
- Không thu phí chuyển tiền thành công nếu sự kiện tính phí chưa xảy ra.
- Trả mã lý do phù hợp và lưu trạng thái hạn chế đã kiểm tra.

### 7.4. Đã ghi Nợ nguồn nhưng không thể Ghi Có đích

Nếu hai chân không được ghi sổ đồng thời và nguồn đã bị ghi Nợ, ngân hàng cần theo dõi khoản tiền chưa thể chuyển đến người nhận. Một cách hạch toán minh họa là chuyển đối ứng sang khoản phải trả/chờ xử lý:

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Nghĩa vụ tiền gửi khách hàng A | 5.000.000 |  |
| Khoản phải trả chuyển tiền/chờ xử lý |  | 5.000.000 |

Sau khi xác định không được Ghi Có đích và được phép hoàn tiền cho A:

| Tài khoản kế toán minh họa | Bên Nợ | Bên Có |
|---|---:|---:|
| Khoản phải trả chuyển tiền/chờ xử lý | 5.000.000 |  |
| Nghĩa vụ tiền gửi khách hàng A |  | 5.000.000 |

Nếu sau tra soát có căn cứ cho phép Ghi Có B, khoản chờ được kết chuyển sang nghĩa vụ tiền gửi B thay vì hoàn A. Không vừa hoàn A vừa Ghi Có B cho cùng một lệnh.

### 7.5. Giao dịch đã hoàn tất rồi mới có quyết định hạn chế

Nếu cả hai chân đã ghi sổ hợp lệ trước thời điểm hạn chế có hiệu lực, giao dịch chuyển tiền không tự động bị đảo. Quyết định mới có thể làm hạn chế số dư hiện có của B, nhưng việc thu hồi giao dịch đã hoàn tất phải có căn cứ riêng và xử lý theo trạng thái, quyền và quy định áp dụng.

Không dùng một quyết định khóa tài khoản hiện tại để tự động xóa bút toán lịch sử hoặc ghi Nợ lại tài khoản A.

## 8. Phong tỏa một phần và cách xử lý tiền nhận mới

Phong tỏa một phần thường gây nhầm lẫn giữa số tiền đã bị hạn chế và số tiền mới đến.

Ví dụ, tài khoản B có 20 triệu đồng, trong đó 8 triệu đồng bị phong tỏa. B nhận thêm 5 triệu đồng từ A. Có ba cách áp dụng tùy nội dung quyết định:

| Phạm vi quyết định | Số dư sau Ghi Có | Số dư khả dụng minh họa |
|---|---|---:|
| Chỉ phong tỏa cố định 8 triệu đồng hiện có | Sổ cái 25 triệu; phong tỏa vẫn 8 triệu. | 17 triệu |
| Phong tỏa mọi khoản tiền vào trong thời hạn quyết định | Sổ cái 25 triệu; 5 triệu mới cũng bị hạn chế. | 12 triệu |
| Chưa rõ khoản tiền mới có thuộc phạm vi hay không | Chuyển khoản nhận sang trạng thái chờ xác minh theo quy trình. | Chỉ phần đã xác định được phép sử dụng |

Các con số trên giả định không có giữ chỗ hoặc hạn chế khác. Ngân hàng phải lưu riêng số tiền phong tỏa gốc và số tiền phát sinh thêm nếu quyết định mở rộng đến khoản mới. Không ghi một con số tổng phong tỏa mà không thể giải thích nguồn hình thành.

### 8.1. Tiền nhận mới không tự động giải phóng phần phong tỏa cũ

Nếu tài khoản có 8 triệu đồng bị phong tỏa và nhận thêm 5 triệu đồng được phép sử dụng, số tiền mới không làm giảm khoản phong tỏa 8 triệu đồng. Không tự động dùng tiền nhận mới để thay thế hoặc bù trừ khoản tiền đang bị giữ.

### 8.2. Không chuyển tiền sang tài khoản khác để né hạn chế

Nếu tài khoản nhận bị cấm Ghi Có hoặc khoản tiền phải bị phong tỏa, ngân hàng không được tự chuyển sang một tài khoản khác của cùng khách hàng chỉ để hoàn tất giao dịch. Chuyển sang tài khoản thay thế chỉ được thực hiện khi có chỉ thị hợp lệ và không làm trái phạm vi hạn chế.

## 9. Phí chuyển tiền và các khoản phí liên quan

Phí phải được chọn theo biểu phí và sự kiện tính phí của kênh. Tài khoản nhận bị hạn chế có thể khiến lệnh bị từ chối, Ghi Có nhưng không khả dụng hoặc phải tra soát.

| Kết quả giao dịch | Cách xử lý phí |
|---|---|
| Từ chối trước khi chấp nhận và chưa phát sinh dịch vụ tính phí | Không thu phí chuyển tiền thành công. |
| Có phí xử lý lệnh bị từ chối được công bố riêng | Chỉ thu nếu điều kiện tính phí đã xảy ra và có căn cứ. |
| Ghi Có thành công nhưng tiền bị phong tỏa | Phí chuyển tiền có thể được thu theo biểu phí nếu giao dịch đã hoàn tất theo định nghĩa sản phẩm. |
| Đã ghi Nợ nguồn, chưa Ghi Có đích, đang chờ xử lý | Chưa tự kết luận phí thành công; áp dụng quy tắc phí theo trạng thái và thời điểm khóa phí. |
| Giao dịch bị trả lại sau khi đã hoàn tất | Hoàn phí hoặc giữ phí theo điều khoản; tách phí trả lại/tra soát nếu có. |
| Cùng lệnh bị gửi lại | Không thu phí lần hai. |
| Hai lệnh độc lập | Mỗi lệnh áp dụng phí riêng nếu biểu phí quy định thu theo giao dịch. |

Nếu phí đã thu nhưng giao dịch bị từ chối do tài khoản nhận không thể nhận tiền, phải xác định chính sách hoàn phí. Không ghi giảm số tiền chuyển hoặc tự trừ phí vào khoản tiền đang chờ mà không có căn cứ.

## 10. Quyền phê duyệt và trách nhiệm của hai bên

Hạn chế ở tài khoản nhận không làm mất hiệu lực quyền của người chuyển, nhưng ngân hàng vẫn phải kiểm tra quyền của cả hai phía theo loại thao tác.

| Chủ thể | Quyền/trách nhiệm cần kiểm tra |
|---|---|
| Người chuyển | Có quyền lập lệnh, đúng tài khoản nguồn, đúng người thụ hưởng và mục đích giao dịch. |
| Người duyệt phía nguồn | Có đủ hạn mức và chữ ký theo quy tắc tài khoản nguồn. |
| Chủ tài khoản nhận | Có quyền sử dụng tài khoản trong phạm vi còn hiệu lực; không thể yêu cầu ngân hàng bỏ qua hạn chế hợp lệ. |
| Người đại diện tài khoản nhận | Có quyền cập nhật chỉ thị hoặc yêu cầu giải tỏa nếu căn cứ cho phép; không tự hủy quyết định của cơ quan có thẩm quyền. |
| Ngân hàng | Kiểm tra hạn chế, quyết định kết quả, ghi sổ đúng, thông báo và tra soát. |

Người chuyển không cần quyền trên tài khoản nhận để gửi tiền đến đó. Tuy nhiên, người chuyển cũng không thể dùng quyền trên tài khoản nguồn để thay đổi trạng thái hoặc yêu cầu giải tỏa hạn chế ở tài khoản nhận.

Nếu người chuyển yêu cầu hủy lệnh sau khi giao dịch đã Ghi Có, việc thu hồi cần theo quy tắc và sự chấp thuận/căn cứ phù hợp. Không tự ghi Nợ tài khoản nhận khi chủ tài khoản nhận không còn đủ tiền hoặc không có quyền thu hồi.

## 11. Phân biệt một lệnh gửi lại với hai lệnh hợp lệ

Đây là điểm bắt buộc khi xử lý chuyển tiền trong thời gian tài khoản nhận bị hạn chế.

**Gửi lại cùng một lệnh** xảy ra khi khách hàng bấm lại, ứng dụng thử lại sau timeout hoặc mạng gửi lại thông điệp. Các lần truyền phải dùng cùng mã lệnh gốc và cùng nội dung đã xác nhận. Ngân hàng chỉ xử lý một giao dịch kinh tế: một lần ghi Nợ nguồn, một lần Ghi Có hoặc một lần chuyển sang khoản chờ, một lần tính phí và một lần tiêu thụ hạn mức.

**Hai lệnh hợp lệ** là hai chỉ thị riêng, có mã lệnh và bằng chứng xác nhận riêng. Hai lệnh có thể cùng tài khoản nguồn, cùng tài khoản nhận, cùng số tiền và thời điểm gần nhau nhưng vẫn là hai giao dịch độc lập.

| Tình huống | Nhận diện | Kết quả |
|---|---|---|
| Cùng lệnh được gửi lại | Cùng mã lệnh/khóa chống lặp, cùng nội dung và xác nhận gốc. | Tra cứu và trả trạng thái giao dịch gốc; không ghi Nợ/Ghi Có hoặc thu phí lần hai. |
| Cùng mã lệnh nhưng thay đổi số tiền/người nhận | Khóa trùng nhưng nội dung trọng yếu khác. | Từ chối xung đột; yêu cầu xác nhận lệnh mới. |
| Hai lệnh độc lập cùng người nhận | Hai mã lệnh và hai xác nhận riêng. | Đánh giá từng lệnh theo hạn chế hiện tại, hạn mức và số dư. |
| Retry sau khi tài khoản nhận bị khóa Ghi Có | Lệnh gốc có thể đã được chấp nhận trước hạn chế; lần truyền lại đến sau. | Tra cứu trạng thái gốc; không đánh giá retry như một lệnh mới. |
| Hai lệnh riêng đến sau khi cấm Ghi Có | Hai mã khác nhau, mỗi lệnh được xác nhận riêng. | Cả hai đều bị xử lý theo hạn chế; không gộp thành một lệnh. |

Ví dụ, A chuyển 3 triệu đồng cho B. Lệnh đã được ghi Nợ A nhưng phản hồi Ghi Có B bị timeout. A gửi lại cùng mã lệnh. Ngân hàng phải tra cứu lệnh gốc và xác định B đã được Ghi Có hay khoản tiền đang chờ; không ghi Nợ A lần thứ hai.

Nếu A thực sự tạo hai lệnh riêng, mỗi lệnh 3 triệu đồng, cả hai có mã và xác nhận riêng. Nếu B bị cấm Ghi Có, cả hai lệnh đều được xử lý theo quy tắc từ chối/chờ; không coi lệnh thứ hai là retry chỉ vì cùng số tiền và người nhận.

## 12. Giao dịch chưa rõ kết quả và xử lý hoàn trả

Timeout hoặc mất phản hồi không chứng minh lệnh thất bại. Trong chuyển tiền nội bộ, ngân hàng phải biết trạng thái của cả chân nguồn và chân đích.

| Trạng thái thực tế | Hướng xử lý |
|---|---|
| Chưa ghi Nợ nguồn, chưa Ghi Có đích | Từ chối hoặc chờ xác minh; không có bút toán tiền gửi. |
| Đã giữ chỗ nguồn, chưa ghi Nợ | Kiểm tra lệnh gốc; tiếp tục hoặc giải phóng giữ chỗ đúng một lần. |
| Đã ghi Nợ nguồn, chưa Ghi Có đích | Theo dõi khoản phải trả/chờ xử lý; tra cứu khả năng Ghi Có hoặc hoàn nguồn. |
| Đã Ghi Có đích nhưng tiền bị hạn chế | Giao dịch có thể đã hoàn tất; giữ số tiền theo phạm vi hạn chế, không hoàn về nguồn chỉ vì người nhận không dùng được. |
| Đã ghi Nợ và Ghi Có, sau đó phát hiện hạn chế có hiệu lực trước giao dịch | Tra soát căn cứ và thời điểm; không tự đảo bút toán khi chưa có quyết định xử lý hợp lệ. |
| Đã hoàn trả nguồn | Ghi nhận bút toán hoàn liên kết với giao dịch gốc; đóng trạng thái chờ khi đối soát hoàn tất. |

### 12.1. Khi nào hoàn lại tài khoản nguồn?

Có thể hoàn lại khi ngân hàng xác nhận giao dịch không được Ghi Có đích và có căn cứ trả tiền cho người chuyển. Nếu hạn chế hoặc quyết định pháp lý yêu cầu giữ khoản tiền trong trạng thái chờ, ngân hàng cần tuân thủ phạm vi đó. Không được mặc định mọi trường hợp tài khoản nhận bị hạn chế đều phải trả tiền ngay cho nguồn.

### 12.2. Khi nào chuyển vào khoản phải trả/chờ xử lý?

Nếu nguồn đã bị ghi Nợ nhưng chưa thể xác định được khoản tiền có thể Ghi Có cho người nhận hay phải hoàn lại, ngân hàng cần theo dõi khoản tiền ở trạng thái/tài khoản chờ phù hợp. Hồ sơ phải gắn mã giao dịch gốc, số tiền, tài khoản nguồn, tài khoản đích, lý do chờ, thời điểm tra cứu và người phụ trách.

Không để khoản tiền mất dấu trong tài khoản treo chung mà không có mã giao dịch và thời hạn xử lý.

### 12.3. Không hoàn tiền hai lần

Nếu giao dịch đã được hoàn về tài khoản nguồn nhưng phản hồi hoàn bị timeout, lần retry phải trả trạng thái hoàn gốc. Không ghi Có nguồn thêm lần nữa. Nếu có hai lệnh riêng bị từ chối, mỗi lệnh có thể có một khoản hoàn riêng và phải đối chiếu bằng mã lệnh tương ứng.

## 13. Tải cao và tính đúng của số dư

Trong giờ cao điểm, nhiều lệnh có thể chuyển đến cùng một tài khoản nhận đang bị hạn chế hoặc trạng thái hạn chế có thể thay đổi trong lúc lệnh đang được xử lý. Ngân hàng phải bảo đảm quyết định Ghi Có nhất quán và không tạo ra số dư khả dụng sai.

### 13.1. Kiểm tra hạn chế tại mốc chấp nhận

Nếu hạn chế có hiệu lực trước mốc chấp nhận, lệnh phải tuân theo hạn chế. Nếu lệnh đã được chấp nhận và ghi sổ hoàn tất trước thời điểm hiệu lực, trạng thái mới không tự động đảo giao dịch lịch sử. Mốc chấp nhận, ghi Nợ và Ghi Có phải có dấu thời gian rõ ràng, cùng múi giờ nghiệp vụ.

### 13.2. Nhiều khoản chuyển đến cùng lúc

Giả sử tài khoản B được phép Ghi Có nhưng phong tỏa mọi khoản phát sinh mới. Ba lệnh độc lập, mỗi lệnh 2 triệu đồng, đến đồng thời. Nếu cả ba đủ điều kiện, số dư sổ cái B tăng tổng cộng 6 triệu đồng; phần 6 triệu đồng mới cũng bị đánh dấu hạn chế theo quyết định. Số dư khả dụng không tăng từ các khoản này.

Nếu quyết định chỉ phong tỏa một số tiền cố định đã xác định trước, việc xử lý ba khoản mới phải theo phạm vi đó. Không tự mở rộng hoặc thu hẹp số tiền bị phong tỏa.

### 13.3. Không ghi Nợ nguồn trước khi biết đích có được nhận

Nếu có thể kiểm tra trạng thái đích trước khi ghi Nợ nguồn, nên hoàn tất kiểm tra này trước mốc ghi sổ. Nếu nghiệp vụ bắt buộc giữ chỗ/ghi Nợ trước, phải có cơ chế xử lý khi Ghi Có đích bị từ chối: khoản chờ, hoàn nguồn hoặc xử lý khác đã được phê duyệt. Không để nguồn giảm tiền nhưng giao dịch không có trạng thái tiếp theo.

### 13.4. Độ trễ và SLA

Ngân hàng cần xác định SLA riêng cho:

- Tra cứu trạng thái và phạm vi hạn chế tài khoản nhận.
- Kiểm tra số dư khả dụng, quyền và hạn mức tài khoản nguồn.
- Chấp nhận lệnh và giữ chỗ/ghi Nợ.
- Ghi Có đích hoặc chuyển sang trạng thái chờ.
- Phản hồi kết quả cho người chuyển.
- Tra cứu giao dịch timeout và hoàn trả.
- Đồng bộ trạng thái hạn chế giữa các kênh.

Có thể đo độ trễ P95/P99, tỷ lệ lệnh hoàn tất trong SLA, tỷ lệ từ chối đúng lý do, tuổi giao dịch chờ và tỷ lệ lệch số dư. SLA tiếp nhận lệnh không đồng nghĩa SLA Ghi Có hoặc hoàn trả thành công.

### 13.5. Tính nhất quán số dư

Mỗi lệnh phải có một kết quả duy nhất ở cấp giao dịch kinh tế. Không được để hai tiến trình đồng thời cùng ghi Nợ nguồn hoặc cùng Ghi Có đích. Số dư khả dụng phải phản ánh cả giữ chỗ, phong tỏa và lệnh đã chấp nhận; không sử dụng số dư cũ để chấp nhận nhiều lệnh vượt khả năng chi trả.

### 13.6. Đối soát giao dịch chưa rõ kết quả

Khi timeout, lưu mã lệnh gốc, mã giao dịch nội bộ, tài khoản nguồn/đích, số tiền, trạng thái hạn chế tại thời điểm chấp nhận, bút toán và kết quả từng lần tra cứu. Đối chiếu sổ phụ hai tài khoản, sổ cái, tài khoản chờ và nhật ký thanh toán nội bộ.

Nếu chưa biết đích đã được Ghi Có hay chưa, không gửi lệnh mới và không hoàn nguồn chỉ dựa trên việc mất phản hồi. Khi có kết quả muộn, cập nhật đúng giao dịch gốc và chỉ ghi bút toán còn thiếu.

## 14. Ngoại lệ nghiệp vụ

| Ngoại lệ | Dấu hiệu | Cách xử lý |
|---|---|---|
| Hồ sơ hạn chế thiếu phạm vi Ghi Có/Ghi Nợ | Chỉ có nhãn “restricted”, không rõ quyền bị chặn. | Chuyển xác minh; không tự suy diễn. |
| Quyết định phong tỏa hết hiệu lực nhưng trạng thái chưa cập nhật | Tài khoản vẫn bị từ chối dù quyết định đã gỡ. | Xác minh văn bản và thời điểm hiệu lực; cập nhật có kiểm soát, tra soát lệnh bị từ chối. |
| Tài khoản nhận bị khóa Ghi Có sau khi lệnh đã được tạo | Lệnh chưa được chấp nhận hoặc đang giữ chỗ. | Kiểm tra mốc hiệu lực; từ chối hoặc xử lý theo trạng thái đã được chấp nhận. |
| Tài khoản nhận bị khóa Ghi Nợ nhưng cho phép Ghi Có | Người nhận thấy tiền vào nhưng không rút được. | Ghi Có nếu được phép; hiển thị trạng thái tiền bị hạn chế. |
| Phong tỏa một phần, số tiền phong tỏa không rõ | Số dư có nhiều khoản giữ chỗ và phong tỏa. | Đối chiếu từng mã hạn chế; không trừ trùng hoặc phong tỏa vượt phạm vi. |
| Tài khoản nhận đã đóng | Mã tài khoản không còn hoạt động. | Không Ghi Có; xử lý từ chối/trả lại hoặc khoản chờ theo quy trình. |
| Sai đồng tiền tài khoản nhận | Lệnh chuyển khác đồng tiền sản phẩm nhận. | Từ chối hoặc yêu cầu giao dịch chuyển đổi được chấp thuận; không tự quy đổi. |
| Tài khoản nhận vượt hạn mức nhận | Tổng tiền nhận trong kỳ vượt ngưỡng. | Từ chối/chờ theo quy tắc; không Ghi Có một phần nếu sản phẩm không cho phép. |
| Lệnh đã ghi Nợ nguồn nhưng đích từ chối | Hai chân chưa hoàn tất. | Theo dõi khoản chờ và hoàn nguồn hoặc xử lý theo quyết định. |
| Giao dịch bị gửi lại sau timeout | Cùng mã lệnh xuất hiện nhiều lần. | Trả trạng thái gốc; không ghi Nợ/Ghi Có/phí lần hai. |
| Hai lệnh hợp lệ bị nhận diện nhầm là trùng | Hai mã lệnh và hai xác nhận riêng. | Xử lý riêng từng lệnh; không gộp chỉ vì cùng số tiền/người nhận. |
| Phí bị thu dù lệnh bị từ chối | Batch phí chạy trước khi có kết quả cuối. | Kiểm tra sự kiện tính phí; hoàn khoản thu sai nếu không đủ căn cứ. |

### 14.1. Tài khoản nhận bị hạn chế nhưng người chuyển yêu cầu đổi đích

Người chuyển có thể yêu cầu chuyển sang tài khoản khác sau khi nhận thông báo từ chối. Đây phải là một chỉ thị mới hoặc thao tác sửa lệnh được phép theo trạng thái hiện tại. Ngân hàng cần xác thực lại người thụ hưởng, tài khoản đích, số tiền và quyền phê duyệt. Không tự sửa đích của lệnh đã ghi Nợ hoặc đã gửi mà không có cơ chế hủy/thay thế hợp lệ.

### 14.2. Người nhận khiếu nại không nhận được tiền

Ngân hàng cần phân biệt lệnh đã bị từ chối, tiền đã Ghi Có nhưng bị phong tỏa, tiền đang ở khoản chờ và tiền đã được hoàn nguồn. Sao kê hoặc thông báo phải thể hiện trạng thái phù hợp. Không trả lời “đã chuyển thành công” nếu người nhận chưa được Ghi Có, cũng không trả lời “chưa nhận” chỉ vì số dư khả dụng không tăng trong khi tiền đã được Ghi Có nhưng bị hạn chế.

## 15. Đối soát hai tài khoản và trạng thái hạn chế

Đối soát phải chứng minh lệnh đã đi qua đúng trạng thái và tiền không bị mất, ghi trùng hoặc chuyển sai.

| Nguồn dữ liệu | Trường cần đối chiếu | Mục tiêu |
|---|---|---|
| Lệnh chuyển | Mã lệnh, người chuyển, người nhận, số tiền, đồng tiền, thời điểm và nội dung xác nhận. | Xác định chỉ thị gốc. |
| Hồ sơ quyền nguồn | Người lập/duyệt, hạn mức, chữ ký và trạng thái quyền. | Chứng minh lệnh được phê duyệt hợp lệ. |
| Hồ sơ hạn chế đích | Mã quyết định, phạm vi, thời điểm hiệu lực và loại hạn chế. | Chứng minh quyết định Ghi Có/giữ/chờ/từ chối đúng. |
| Sổ phụ nguồn | Số dư trước/sau, khoản giữ chỗ, bút toán Ghi Nợ/hoàn. | Xác định tiền đã rời nguồn hay chưa. |
| Sổ phụ đích | Ghi Có, số dư khả dụng, khoản phong tỏa và mã giao dịch. | Xác định tiền đã vào đích và có được sử dụng không. |
| Sổ cái/tài khoản chờ | Bút toán hai chân, khoản phải trả/chờ xử lý và bút toán hoàn. | Bảo đảm tổng Nợ/Có cân bằng và không bỏ sót tiền. |
| Nhật ký trạng thái | Thời điểm tiếp nhận, chấp nhận, ghi Nợ, Ghi Có, từ chối và tra soát. | Tái lập trình tự xử lý. |

### 15.1. Các sai lệch cần xử lý

| Sai lệch | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Nguồn bị ghi Nợ nhưng đích không có Ghi Có hoặc khoản chờ | Số dư nguồn giảm, không tìm thấy đối ứng. | Tra cứu mã lệnh và tạo/điều chỉnh khoản chờ có căn cứ. |
| Đích Ghi Có nhưng nguồn không bị ghi Nợ | Nghĩa vụ tiền gửi tăng không có nguồn đối ứng. | Khoanh vùng bút toán, kiểm tra giao dịch gốc và xử lý theo thẩm quyền. |
| Tiền đã Ghi Có nhưng số dư khả dụng tăng sai | Hạn chế Ghi Nợ/phong tỏa chưa được áp dụng. | Cập nhật trạng thái hạn chế và điều chỉnh số dư khả dụng theo phạm vi. |
| Phong tỏa bị áp dụng hai lần | Cùng khoản tiền bị trừ khỏi khả dụng ở cả hai nhóm. | Đối chiếu mã giữ chỗ/phong tỏa và tính lại số dư. |
| Hoàn nguồn hai lần | Cùng mã lệnh có hai bút toán Ghi Có nguồn. | Xác định khoản hoàn trùng và xử lý thu hồi/điều chỉnh. |
| Hai lệnh hợp lệ bị gộp | Hai mã lệnh riêng nhưng chỉ có một bút toán. | Đối chiếu từng lệnh và xử lý phần còn thiếu. |
| Phí không khớp trạng thái | Lệnh bị từ chối nhưng bị thu phí thành công. | Kiểm tra biểu phí và hoàn khoản thu sai nếu cần. |
| Trạng thái hạn chế không khớp quyết định | Lệnh bị chặn sai hoặc được Ghi Có trái phạm vi. | Rà soát thời điểm hiệu lực, hồ sơ quyết định và các giao dịch chịu ảnh hưởng. |

Không đối soát chỉ bằng tổng số tiền cuối ngày. Cần ghép từng lệnh bằng mã tham chiếu và xác định trạng thái từng chân. Một khoản Ghi Có bị phong tỏa vẫn phải xuất hiện trong sổ phụ đích và hồ sơ hạn chế.

## 16. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận ngân hàng xử lý đúng chuyển tiền nội bộ khi tài khoản nhận bị hạn chế. Mốc thời gian, mức phí và hạn mức cụ thể phải lấy theo sản phẩm và chính sách đã phê duyệt.

| Mã | Tình huống | Kết quả bắt buộc |
|---|---|---|
| AC-01 | Tài khoản nhận hoạt động bình thường, được phép Ghi Có. | Ghi Nợ nguồn và Ghi Có đích đúng một lần; số dư hai bên và trạng thái lệnh khớp. |
| AC-02 | Tài khoản nhận bị khóa Ghi Nợ nhưng được phép Ghi Có. | Khoản chuyển được Ghi Có nếu đủ điều kiện; số dư sổ cái tăng nhưng khả dụng bị hạn chế theo hồ sơ. |
| AC-03 | Tài khoản nhận bị cấm Ghi Có trước khi lệnh được chấp nhận. | Từ chối trước khi ghi sổ; không Ghi Nợ nguồn, không Ghi Có đích và giải phóng giữ chỗ/hạn mức tạm. |
| AC-04 | Tài khoản nhận bị phong tỏa một phần, quyết định chỉ áp dụng khoản tiền xác định. | Ghi Có khoản mới theo quyền còn lại; không tự mở rộng phong tỏa sang khoản mới. |
| AC-05 | Quyết định phong tỏa bao gồm mọi khoản tiền phát sinh mới. | Khoản Ghi Có mới được xử lý theo quyết định và không trở thành số dư khả dụng. |
| AC-06 | Phạm vi quyết định không rõ có cho phép Ghi Có hay không. | Chuyển xác minh/tra soát; không tự suy diễn là được phép hoặc bị cấm. |
| AC-07 | Tài khoản nhận đã đóng. | Không Ghi Có vào tài khoản đóng; trả kết quả và xử lý hoàn/chờ theo quy trình. |
| AC-08 | Hạn chế chỉ áp dụng một kênh. | Chỉ chặn kênh thuộc phạm vi; kênh khác chỉ được dùng nếu chính sách cho phép và được xác thực. |
| AC-09 | Hạn chế được gỡ trước khi ngân hàng chấp nhận lệnh. | Kiểm tra trạng thái mới theo thời điểm hiệu lực và xử lý nếu các điều kiện khác đạt. |
| AC-10 | Hạn chế phát sinh sau khi giao dịch đã Ghi Nợ và Ghi Có hoàn tất. | Không tự đảo giao dịch lịch sử; áp dụng hạn chế lên số dư theo phạm vi và thời điểm có hiệu lực. |
| AC-11 | Đã ghi Nợ nguồn nhưng đích bị từ chối Ghi Có. | Theo dõi khoản phải trả/chờ xử lý; hoàn nguồn hoặc Ghi Có sau khi có căn cứ; không báo thành công sớm. |
| AC-12 | Tài khoản nhận được Ghi Có nhưng số tiền phải bị phong tỏa. | Số dư sổ cái tăng đúng; số dư khả dụng không tăng phần bị hạn chế; hồ sơ phong tỏa liên kết lệnh. |
| AC-13 | Phí chuyển tiền khi lệnh bị từ chối. | Không thu phí thành công nếu chưa phát sinh sự kiện tính phí; phí xử lý riêng chỉ thu khi có căn cứ. |
| AC-14 | Lệnh đã được chấp nhận trước khi hạn chế có hiệu lực. | Xử lý theo trạng thái gốc và mốc hiệu lực; không tự hủy chỉ vì trạng thái hiện tại thay đổi. |
| AC-15 | Cùng một lệnh bị gửi lại sau timeout. | Một giao dịch kinh tế, một lần ghi Nợ/Ghi Có hoặc chuyển khoản chờ, một lần tính phí và tiêu thụ hạn mức; retry trả trạng thái gốc. |
| AC-16 | Hai lệnh độc lập cùng người nhận, cùng số tiền và gần cùng thời điểm. | Hai mã lệnh và hai xác nhận riêng được xử lý riêng; không tự gộp thành retry. |
| AC-17 | Hai lệnh độc lập cùng đến tài khoản nhận đang cấm Ghi Có. | Mỗi lệnh có kết quả từ chối/chờ riêng và tham chiếu riêng; không ghi Có lệnh nào trái hạn chế. |
| AC-18 | Nhiều lệnh đồng thời đến tài khoản nhận bị phong tỏa một phần. | Tổng Ghi Có và phần bị hạn chế được cập nhật nhất quán; không vượt giới hạn hoặc trừ phong tỏa hai lần. |
| AC-19 | Lệnh hoàn trả bị timeout. | Tra cứu mã hoàn gốc; không Ghi Có tài khoản nguồn hai lần. |
| AC-20 | Đối soát cuối ngày giữa nguồn, đích, tài khoản chờ và hồ sơ hạn chế. | Mỗi lệnh có trạng thái cuối hoặc lý do chờ; tổng Nợ/Có cân bằng, không mất tiền và không ghi trùng. |
| AC-21 | Tải cao khi trạng thái hạn chế thay đổi đồng thời với lệnh chuyển. | Quyết định dựa trên mốc hiệu lực nhất quán; P95/P99 đạt SLA; không chấp nhận lệnh trái hạn chế hoặc sai số dư. |
| AC-22 | Người nhận khiếu nại không sử dụng được tiền đã chuyển. | Tra cứu được Ghi Có và trạng thái phong tỏa; thông báo phân biệt tiền đã vào tài khoản với tiền khả dụng. |

Một ca nghiệm thu cần lưu mã lệnh, tài khoản nguồn/đích, chủ thể, quyền phê duyệt, số dư trước/sau, mã hạn chế, loại quyền bị chặn, thời điểm hiệu lực, bút toán, phí, khoản giữ chỗ, trạng thái và mã tra soát. Với retry, phải chứng minh nhiều lần truyền cùng tham chiếu một giao dịch gốc. Với hai lệnh độc lập, phải có hai mã và hai bằng chứng xác nhận riêng.

## 17. Checklist xử lý chuyển tiền đến tài khoản bị hạn chế

- Tài khoản nhận có còn tồn tại và được phép nhận đúng đồng tiền không?
- Hạn chế cấm Ghi Có, cấm Ghi Nợ hay chỉ khóa một kênh?
- Phong tỏa áp dụng số tiền cố định hay cả khoản tiền phát sinh mới?
- Quyết định có đúng thẩm quyền, đúng tài khoản và còn hiệu lực không?
- Thời điểm kiểm tra hạn chế là lúc tạo, duyệt hay chấp nhận lệnh?
- Tài khoản nguồn có đủ số dư khả dụng, quyền và hạn mức không?
- Lệnh được phép Ghi Có bình thường, Ghi Có nhưng phong tỏa, từ chối hay chờ xác minh?
- Nếu nguồn đã bị ghi Nợ mà đích không Ghi Có, khoản tiền đang ở đâu?
- Phí có phát sinh theo trạng thái thực tế không; có cần hoàn phí không?
- Hạn mức nguồn/đích được tiêu thụ và giải phóng theo mốc nào?
- Retry của cùng lệnh có tránh ghi Nợ, Ghi Có, thu phí và tiêu thụ hạn mức hai lần không?
- Hai lệnh độc lập có hai mã và hai xác nhận riêng không?
- Giao dịch timeout đã được tra cứu bằng mã gốc chưa?
- Sổ phụ nguồn, sổ phụ đích, sổ cái và khoản chờ có đối soát được không?
- Người chuyển và người nhận được thông báo đúng trạng thái tiền đã chuyển, đã nhận hay đang bị hạn chế chưa?

Ngân hàng xử lý đúng khi phân biệt được tài khoản không được nhận tiền với tài khoản được nhận nhưng không được sử dụng tiền. Mỗi lệnh phải có quyết định rõ ràng, hai chân tiền được đối chiếu, hạn chế được áp dụng đúng phạm vi và mọi khoản chưa rõ kết quả đều có mã tra soát. Nhờ đó, người chuyển không bị ghi Nợ trùng, người nhận không sử dụng trái phép khoản tiền bị hạn chế và ngân hàng có thể giải thích chính xác số dư sau giao dịch.

