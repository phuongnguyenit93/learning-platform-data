# Cơ sở của equivalence partitioning và giả định tính tương đương

Phân lớp tương đương (*equivalence partitioning*) là kỹ thuật thiết kế test chia miền đầu vào thành những nhóm giá trị được kỳ vọng xử lý theo cùng một quy tắc. Thay vì kiểm tra mọi giá trị có thể có, người kiểm thử chọn một hoặc một vài giá trị đại diện cho mỗi nhóm. Cách làm này giảm số test cần thiết mà vẫn tạo được độ bao phủ có ý nghĩa, nếu các nhóm được xác định đúng.

Điểm cốt lõi của kỹ thuật là **giả định tính tương đương**: các giá trị trong cùng một lớp sẽ dẫn đến cùng loại hành vi đối với mục tiêu kiểm thử đang xét. Đây là giả định để thiết kế test, không phải bằng chứng rằng mọi giá trị trong lớp chắc chắn giống nhau ở mọi khía cạnh. Nếu có lý do cho thấy một phần của lớp được xử lý khác, cần tách lớp đó thành các nhóm nhỏ hơn.

Trong module thiết kế test, phân lớp tương đương giúp chuyển yêu cầu và quy tắc nghiệp vụ thành các nhóm dữ liệu có thể kiểm tra, sau đó liên kết từng nhóm với test case, kết quả kỳ vọng và rủi ro tương ứng.

## 1. Ý tưởng nền tảng của phân lớp tương đương

Một trường dữ liệu thường có nhiều giá trị đầu vào. Tuy nhiên, hệ thống không nhất thiết xử lý từng giá trị theo một nhánh riêng. Ví dụ, nếu quy tắc cho phép số khách từ 1 đến 8, các giá trị 2, 3, 4 hoặc 7 có thể đều được chấp nhận theo cùng một quy tắc. Ta có thể xem chúng là một lớp tương đương hợp lệ.

Với cùng trường đó, giá trị 0 và số âm có thể bị từ chối vì không phải số khách hợp lệ. Giá trị 9 hoặc lớn hơn có thể bị từ chối vì vượt sức chứa. Các nhóm này là những lớp khác nhau vì lý do và kết quả nghiệp vụ khác nhau.

| Lớp | Miền giá trị của `guest_count` | Hành vi kỳ vọng |
|---|---|---|
| EP-GUEST-01 | Số nguyên từ 1 đến 8 | Chấp nhận nếu các điều kiện khác hợp lệ |
| EP-GUEST-02 | Số nguyên nhỏ hơn 1 | Từ chối vì số khách không hợp lệ |
| EP-GUEST-03 | Số nguyên lớn hơn 8 | Từ chối vì vượt sức chứa tối đa |
| EP-GUEST-04 | Giá trị không phải số nguyên | Từ chối nếu hợp đồng yêu cầu số nguyên |
| EP-GUEST-05 | Null hoặc thiếu thuộc tính | Xử lý theo quy tắc bắt buộc của trường |

Một giá trị đại diện, chẳng hạn `4`, có thể được chọn từ EP-GUEST-01. Một giá trị `0` đại diện cho EP-GUEST-02 và `9` đại diện cho EP-GUEST-03. Việc chọn một giá trị cho mỗi lớp giúp giảm số test so với thử mọi số nguyên trong miền.

### Lớp tương đương gắn với mục tiêu kiểm thử

Một lớp không phải thuộc tính cố định của dữ liệu. Nó được xác định theo quy tắc và mục tiêu đang kiểm tra.

Ví dụ, với trường `amount`, các giá trị 100.000 và 200.000 đồng có thể thuộc cùng lớp “đơn hàng đạt ngưỡng áp dụng mã”. Nhưng nếu mục tiêu là kiểm tra mức giảm tối đa, hai giá trị đó có thể tạo ra kết quả khác nhau và cần được chia thành các lớp riêng.

Vì vậy, trước khi gom các giá trị vào một lớp, hãy hỏi: **đối với quy tắc cụ thể này, hệ thống có được kỳ vọng xử lý các giá trị đó theo cùng cách không?** Nếu câu trả lời chưa rõ, cần xem lại yêu cầu hoặc tách lớp để kiểm tra thêm.

## 2. Giả định tính tương đương là gì?

Giả định tính tương đương (*equivalence assumption*) cho rằng nếu hai giá trị thuộc cùng một lớp, việc kiểm tra một giá trị đại diện có thể cung cấp bằng chứng về cách hệ thống xử lý các giá trị còn lại trong lớp đó.

Giả định này thường dựa trên một hoặc nhiều căn cứ:

- Cùng thỏa mãn một điều kiện nghiệp vụ.
- Cùng đi qua một quy tắc validation hoặc một nhánh xử lý.
- Cùng tạo ra loại kết quả hoặc mã lỗi.
- Không có ranh giới, điều kiện phụ hay trạng thái nào được biết là phân biệt các giá trị trong lớp.
- Tài liệu yêu cầu hoặc hiểu biết về thiết kế cho thấy các giá trị có cùng ý nghĩa đối với mục tiêu kiểm tra.

Ví dụ, nếu hệ thống chỉ kiểm tra `age >= 18` để xác định khách hàng đủ tuổi, các tuổi từ 18 trở lên có thể được xem là một lớp hợp lệ cho điều kiện tuổi. Nếu sau đó chính sách thêm nhóm khách hàng từ 65 tuổi được hưởng ưu đãi riêng, lớp hợp lệ ban đầu không còn đồng nhất đối với mục tiêu kiểm tra ưu đãi. Khi đó cần tách thành nhóm 18–64 và từ 65 trở lên.

### Tính tương đương không có nghĩa là giá trị giống nhau

Các giá trị trong một lớp có thể khác nhau về mặt số học, ký tự hoặc biểu diễn. Điều quan trọng là chúng có cùng hành vi theo quy tắc đang xét.

Ví dụ với tên người dùng:

- `minh_an` và `lan_anh` có thể cùng thuộc lớp chuỗi hợp lệ nếu cả hai thỏa độ dài và tập ký tự được phép.
- `a` thuộc lớp quá ngắn.
- `user name` thuộc lớp chứa khoảng trắng nếu khoảng trắng bị cấm.
- `minh@an` có thể thuộc lớp chứa ký tự `@` nếu ký tự này không được phép.

Nếu hệ thống chuẩn hóa chữ hoa/thường, hai chuỗi chỉ khác chữ hoa/thường có thể tương đương. Nếu hệ thống phân biệt hoa/thường, chúng có thể cần lớp riêng. Không được suy ra quy tắc chuẩn hóa từ cách giao diện hiển thị; phải dựa vào hợp đồng thực tế.

### Tính tương đương chỉ áp dụng trong phạm vi quy tắc

Một giá trị có thể thuộc cùng lớp cho validation nhưng khác lớp cho tính phí, quyền truy cập hoặc báo cáo.

Ví dụ, hai tài khoản đều ở trạng thái `ACTIVE` có thể tương đương cho điều kiện “được phép đăng nhập”. Nhưng nếu một tài khoản là khách hàng cá nhân và tài khoản còn lại là doanh nghiệp, chúng có thể khác nhau khi kiểm tra hạn mức giao dịch.

Do đó, lớp tương đương luôn cần gắn với trường, quy tắc hoặc điều kiện kiểm thử. Không nên tạo một nhãn “dữ liệu hợp lệ” chung cho toàn bộ module rồi tái sử dụng cho mọi mục tiêu.

## 3. Các nguyên tắc tạo lớp tương đương tốt

Một bộ lớp tương đương hữu ích cần đáp ứng một số nguyên tắc.

### 3.1. Bao phủ miền đầu vào liên quan

Các lớp cần bao phủ miền giá trị có thể xuất hiện đối với mục tiêu kiểm thử. Với một trường bắt buộc, miền có thể gồm giá trị hợp lệ, giá trị không hợp lệ, null và trường bị bỏ qua. Với trường tùy chọn, cần xác định rõ khi nào vắng mặt là hợp lệ.

Không nên bỏ qua một nhóm chỉ vì hiếm gặp. Nếu hệ thống có thể nhận dữ liệu từ API, import hoặc dịch vụ ngoài, những giá trị bất thường vẫn có thể xuất hiện dù giao diện không cho người dùng nhập.

### 3.2. Các lớp loại trừ nhau trong cùng một phân hoạch

Trong một phân hoạch (*partition*) của cùng một miền và cùng một mục tiêu, một giá trị nên thuộc đúng một lớp. Nếu một giá trị có thể nằm trong hai lớp, định nghĩa lớp chưa rõ hoặc các lớp đang chồng lấn.

Ví dụ không tốt:

| Lớp | Định nghĩa |
|---|---|
| EP-01 | Giá trị từ 1 trở lên |
| EP-02 | Giá trị từ 8 trở lên |

Giá trị 10 thuộc cả hai lớp. Nếu mục tiêu là số khách từ 1 đến 8, một phân hoạch rõ hơn là:

| Lớp | Định nghĩa |
|---|---|
| EP-01 | Số nguyên từ 1 đến 8 |
| EP-02 | Số nguyên nhỏ hơn 1 |
| EP-03 | Số nguyên lớn hơn 8 |
| EP-04 | Giá trị không phải số nguyên |

Các lớp cần được hiểu trong cùng một miền dữ liệu. Null, thiếu thuộc tính và giá trị không đúng kiểu có thể cần được mô tả riêng tùy giao thức và mục tiêu kiểm tra.

### 3.3. Mỗi lớp phải có hành vi kỳ vọng nhất quán

Nếu hai phần của một lớp có thể tạo ra kết quả khác nhau theo quy tắc đã biết, hãy tách chúng. Ví dụ, lớp “mã giảm giá hợp lệ” có thể đang gộp mã còn hiệu lực, mã chỉ dùng cho khách hàng mới và mã chỉ dùng cho sản phẩm nhất định. Những điều kiện này có thể dẫn đến các kết quả khác nhau khi kết hợp với đơn hàng.

### 3.4. Dùng số lượng lớp vừa đủ

Không cần tạo một lớp cho từng giá trị riêng lẻ nếu không có lý do nghiệp vụ. Ngược lại, không nên gom quá nhiều giá trị chỉ để giảm số test. Số lớp phải phản ánh những khác biệt có ý nghĩa đối với hành vi, không phải mục tiêu đạt số lượng tối thiểu.

## 4. Phân biệt lớp hợp lệ và lớp không hợp lệ

Một cách phân loại phổ biến là lớp hợp lệ (*valid equivalence class*) và lớp không hợp lệ (*invalid equivalence class*).

- **Lớp hợp lệ:** giá trị được chấp nhận theo quy tắc đang xét, khi các điều kiện liên quan khác cũng hợp lệ.
- **Lớp không hợp lệ:** giá trị vi phạm miền, định dạng hoặc ràng buộc của quy tắc đang xét.

Ví dụ trường `email` bắt buộc có định dạng email và tối đa 254 ký tự:

| Mã lớp | Đặc điểm | Loại | Hành vi kỳ vọng |
|---|---|---|---|
| EP-EMAIL-01 | Địa chỉ đúng định dạng, độ dài không vượt 254 | Hợp lệ | Chấp nhận |
| EP-EMAIL-02 | Thiếu phần tên trước `@` | Không hợp lệ | Từ chối |
| EP-EMAIL-03 | Thiếu `@` hoặc phần miền | Không hợp lệ | Từ chối |
| EP-EMAIL-04 | Có khoảng trắng không được phép theo quy tắc | Không hợp lệ | Từ chối hoặc chuẩn hóa theo hợp đồng |
| EP-EMAIL-05 | Dài hơn 254 ký tự | Không hợp lệ | Từ chối |
| EP-EMAIL-06 | Null hoặc không có thuộc tính | Không hợp lệ nếu trường bắt buộc | Từ chối |

Ví dụ này cần được điều chỉnh theo bộ quy tắc email thực tế. Định dạng email có nhiều trường hợp phức tạp; không nên dùng một biểu thức đơn giản rồi khẳng định đã bao phủ mọi địa chỉ hợp lệ. Nếu sản phẩm chỉ hỗ trợ một tập con định dạng, tập con đó phải được mô tả trong hợp đồng.

### Một test cho mỗi lớp hay nhiều test cho một lớp?

Quy tắc cơ bản là chọn ít nhất một giá trị đại diện cho mỗi lớp cần bao phủ. Tuy nhiên, có thể cần nhiều test trong cùng một lớp khi:

- Có nhiều cách biểu diễn đầu vào, ví dụ chữ hoa/thường, Unicode hoặc dấu phân cách.
- Lớp rộng và có nhiều vùng triển khai khác nhau.
- Rủi ro của lớp cao hoặc lịch sử lỗi cho thấy các giá trị khác nhau thường gây lỗi.
- Cần kiểm tra thêm giá trị biên của lớp.
- Có nhiều giao thức hoặc đường nhập dữ liệu đưa cùng giá trị vào hệ thống.

Phân lớp tương đương giúp giảm số test có cơ sở; nó không đặt giới hạn rằng mỗi lớp chỉ được kiểm tra đúng một lần.

## 5. Phân lớp cho các kiểu dữ liệu thường gặp

### 5.1. Số nguyên và số lượng

Giả sử `quantity` là số nguyên từ 1 đến 99:

| Mã lớp | Miền | Ví dụ đại diện | Hành vi |
|---|---|---:|---|
| EP-QTY-01 | Số nguyên 1–99 | 25 | Chấp nhận |
| EP-QTY-02 | Số nguyên nhỏ hơn 1 | 0 | Từ chối |
| EP-QTY-03 | Số nguyên lớn hơn 99 | 100 | Từ chối |
| EP-QTY-04 | Số thập phân | 2,5 | Từ chối nếu chỉ nhận số nguyên |
| EP-QTY-05 | Chuỗi hoặc kiểu khác | `"two"` | Từ chối hoặc lỗi kiểu theo hợp đồng |
| EP-QTY-06 | Null hoặc thiếu | `null` / không gửi trường | Theo quy tắc bắt buộc |

Nếu số lượng tối đa còn phụ thuộc vào tồn kho, cần thêm điều kiện liên trường. `quantity = 5` có thể hợp lệ khi tồn kho là 10 nhưng không hợp lệ khi tồn kho là 3. Một phân hoạch chỉ dựa trên miền 1–99 chưa đủ để kiểm tra quy tắc sức chứa.

### 5.2. Số tiền và tỷ lệ

Giả sử đơn hàng được giảm giá khi giá trị hàng hóa từ 300.000 đồng trở lên:

| Mã lớp | Miền giá trị | Ví dụ đại diện | Kết quả |
|---|---|---:|---|
| EP-AMT-01 | Từ 300.000 đồng trở lên | 450.000 | Đạt ngưỡng |
| EP-AMT-02 | Từ 0 đến dưới 300.000 đồng | 150.000 | Chưa đạt ngưỡng |
| EP-AMT-03 | Số âm | -1 | Không hợp lệ nếu không cho phép hoàn/điều chỉnh âm |
| EP-AMT-04 | Sai kiểu hoặc sai định dạng | `"abc"` | Từ chối |
| EP-AMT-05 | Null hoặc thiếu | `null` / không gửi | Theo hợp đồng |

Phân hoạch này chưa thay thế kiểm thử giá trị biên. Các giá trị ngay dưới, đúng tại và ngay trên 300.000 đồng cần được kiểm tra riêng nếu ranh giới quan trọng. Đơn vị nhỏ nhất của tiền tệ và quy tắc làm tròn cũng phải rõ.

### 5.3. Chuỗi và độ dài

Giả sử tên hiển thị cho phép từ 2 đến 40 ký tự và chấp nhận chữ cái, dấu cách cùng dấu tiếng Việt:

| Mã lớp | Đặc điểm | Ví dụ |
|---|---|---|
| EP-NAME-01 | Chuỗi hợp lệ, 2–40 ký tự | `Nguyễn An` |
| EP-NAME-02 | Chuỗi ngắn hơn 2 ký tự | `A` |
| EP-NAME-03 | Chuỗi dài hơn 40 ký tự | Một tên dài 41 ký tự |
| EP-NAME-04 | Chứa ký tự bị cấm | `An_123` nếu dấu gạch dưới và chữ số không được phép |
| EP-NAME-05 | Chỉ có khoảng trắng | `   ` |
| EP-NAME-06 | Null hoặc thiếu | `null` / không gửi |

Đối với Unicode, cần xác định cách đếm độ dài: byte, code point hay ký tự hiển thị. Hai chuỗi nhìn giống nhau có thể có cách mã hóa khác nhau. Nếu sản phẩm chuẩn hóa Unicode trước khi kiểm tra, đó là một phần của quy tắc và có thể cần lớp riêng để xác minh.

### 5.4. Ngày và thời gian

Giả sử ngày giao hàng phải nằm trong 30 ngày tới và không được ở quá khứ. Các lớp có thể gồm:

- Ngày trong khoảng cho phép.
- Ngày trước ngày hiện tại.
- Ngày sau giới hạn 30 ngày.
- Chuỗi ngày sai định dạng hoặc ngày không tồn tại.
- Giá trị null hoặc thiếu.

Nếu ngày hiện tại được tính theo múi giờ nghiệp vụ, cần ghi múi giờ và thời điểm tham chiếu. Ngày lịch và timestamp có offset là hai miền khác nhau; không nên gộp chúng nếu hệ thống xử lý khác nhau.

### 5.5. Enum và trạng thái

Giả sử trường `account_status` chỉ nhận `ACTIVE`, `SUSPENDED` và `CLOSED`:

| Mã lớp | Miền | Hành vi cho mục tiêu đăng nhập |
|---|---|---|
| EP-STATUS-01 | `ACTIVE` | Cho phép tiếp tục kiểm tra xác thực |
| EP-STATUS-02 | `SUSPENDED` | Từ chối đăng nhập theo chính sách |
| EP-STATUS-03 | `CLOSED` | Từ chối đăng nhập theo chính sách |
| EP-STATUS-04 | Giá trị enum không biết | Từ chối hoặc xử lý tương thích theo hợp đồng |
| EP-STATUS-05 | Null hoặc thiếu | Theo quy tắc bắt buộc |

Mặc dù `SUSPENDED` và `CLOSED` đều không cho đăng nhập, chúng có thể cần tách lớp nếu thông báo, quyền khôi phục hoặc audit khác nhau. Tính tương đương phụ thuộc vào mục tiêu: có thể cùng lớp cho câu hỏi “được đăng nhập không”, nhưng khác lớp cho câu hỏi “được phép khôi phục tài khoản không”.

## 6. Phân lớp theo nhiều điều kiện và trường phụ thuộc

Nhiều quy tắc nghiệp vụ không phụ thuộc vào một trường đơn lẻ. Một mã giảm giá có thể chỉ áp dụng khi mã còn hiệu lực, khách hàng đủ điều kiện và giá trị đơn đạt ngưỡng.

Hãy phân lớp từng yếu tố trước:

| Yếu tố | Lớp 1 | Lớp 2 |
|---|---|---|
| Trạng thái mã | Còn hiệu lực | Hết hạn hoặc bị vô hiệu hóa |
| Nhóm khách hàng | Đủ điều kiện | Không đủ điều kiện |
| Giá trị đơn | Đạt ngưỡng | Dưới ngưỡng |

Ba yếu tố nhị phân tạo ra tối đa tám tổ hợp. Bảng dưới đây minh họa các tổ hợp và kết quả theo chính sách giả định:

| Mã | Mã còn hiệu lực | Khách đủ điều kiện | Đơn đạt ngưỡng | Kết quả |
|---|---|---|---|---|
| R1 | Có | Có | Có | Chấp nhận |
| R2 | Có | Có | Không | Từ chối do chưa đạt ngưỡng |
| R3 | Có | Không | Có | Từ chối do khách không đủ điều kiện |
| R4 | Có | Không | Không | Từ chối theo thứ tự ưu tiên đã quy định |
| R5 | Không | Có | Có | Từ chối do mã không hoạt động |
| R6 | Không | Có | Không | Từ chối do mã không hoạt động |
| R7 | Không | Không | Có | Từ chối do mã không hoạt động |
| R8 | Không | Không | Không | Từ chối do mã không hoạt động |

Phân lớp riêng từng yếu tố không chứng minh rằng mọi tổ hợp đều đúng. Khi nhiều điều kiện kết hợp, cần kiểm tra các tổ hợp theo bảng quyết định, rủi ro hoặc tiêu chí bao phủ đã chọn. Nếu thứ tự ưu tiên thông báo chưa được quy định, kết quả của R4 hoặc các tổ hợp vi phạm nhiều điều kiện phải được làm rõ.

### Điều kiện phụ thuộc làm thay đổi miền hợp lệ

Ví dụ `child_count` không được lớn hơn `party_size`:

\[
0 \le child\_count \le party\_size
\]

Miền riêng của `child_count` có thể là 0–12, nhưng giá trị hợp lệ trong một bản đặt chỗ còn phụ thuộc `party_size`. Nếu `party_size = 2`, các giá trị `child_count = 0, 1, 2` hợp lệ; `3` không hợp lệ dù vẫn thuộc miền riêng 0–12.

Để thiết kế test rõ ràng, hãy giữ một trường cố định và phân lớp trường còn lại, sau đó đổi trường cố định để kiểm tra các điều kiện phụ thuộc quan trọng. Ví dụ:

| `party_size` | `child_count` | Mục tiêu |
|---:|---:|---|
| 2 | 1 | Đại diện lớp quan hệ hợp lệ |
| 2 | 3 | Vi phạm quan hệ nhưng vẫn nằm trong miền riêng của `child_count` |
| 1 | 1 | Hai trường bằng nhau tại giới hạn quan hệ |
| 1 | 0 | Biên dưới hợp lệ |

Không nên gọi `child_count = 13` là test riêng cho quan hệ nếu giá trị đó đã vi phạm miền riêng 0–12. Test sẽ không chỉ ra được hệ thống kiểm tra đúng ràng buộc nào.

## 7. Chọn giá trị đại diện cho mỗi lớp

Sau khi xác định lớp, hãy chọn giá trị đại diện (*representative value*) có khả năng thể hiện hành vi của lớp. Một giá trị đại diện nên:

- Nằm rõ ràng bên trong lớp, trừ khi mục tiêu là kiểm tra ranh giới.
- Dễ hiểu và có thể tái hiện.
- Không vô tình vi phạm một điều kiện khác.
- Phù hợp với dữ liệu thực tế mà hệ thống có thể nhận.
- Có thể được xác minh qua kết quả quan sát.

Ví dụ với `guest_count` từ 1 đến 8, giá trị `4` là đại diện giữa miền. Giá trị `1` hoặc `8` nằm ở biên và nên được chọn khi có mục tiêu kiểm tra ranh giới.

### Khi nào một giá trị đại diện là chưa đủ?

Một lớp có thể rộng nhưng có nhiều rủi ro khác nhau. Ví dụ chuỗi hợp lệ từ 2 đến 40 ký tự có thể bao gồm:

- Chữ cái ASCII.
- Chữ tiếng Việt có dấu.
- Ký tự Unicode ngoài bảng chữ cái Latin.
- Khoảng trắng giữa các từ.
- Ký tự tổ hợp Unicode.

Nếu quy tắc cho phép tất cả, một giá trị ASCII không cung cấp bằng chứng cho các dạng Unicode. Có thể cần nhiều đại diện để kiểm tra khả năng mã hóa, chuẩn hóa và lưu trữ, dù chúng thuộc cùng lớp hợp lệ theo quy tắc độ dài.

Tương tự, một lớp số tiền lớn có thể bao gồm giá trị nhỏ, rất lớn và giá trị gần giới hạn lưu trữ. Nếu các tầng xử lý có kiểu số hoặc giới hạn khác nhau, cần chia lớp theo các ranh giới kỹ thuật có ảnh hưởng đến hành vi hoặc bổ sung test theo rủi ro.

### Kết hợp phân lớp tương đương với giá trị biên

Phân lớp tương đương chọn nhóm hành vi; phân tích giá trị biên tập trung vào các điểm chuyển giữa nhóm. Hai kỹ thuật bổ trợ nhau.

Với khoảng hợp lệ 1–8:

| Giá trị | Vai trò |
|---:|---|
| 4 | Đại diện bên trong lớp hợp lệ |
| 0 | Ngay dưới biên dưới |
| 1 | Đúng biên dưới |
| 2 | Ngay trên biên dưới |
| 7 | Ngay dưới biên trên |
| 8 | Đúng biên trên |
| 9 | Ngay trên biên trên |

Không cần đưa tất cả các giá trị này vào mọi vòng kiểm thử. Hãy chọn mức bao phủ dựa trên rủi ro và khả năng lỗi ở ranh giới. Nhưng nếu chỉ lấy giá trị 4, nhóm chưa có bằng chứng rằng điều kiện so sánh ở 1 và 8 được triển khai đúng.

## 8. Quy trình xây dựng phân hoạch tương đương

Có thể áp dụng quy trình sau cho từng yêu cầu hoặc quy tắc nghiệp vụ:

1. **Xác định mục tiêu:** nêu rõ hành vi hoặc quy tắc đang cần kiểm tra.
2. **Xác định đầu vào liên quan:** liệt kê trường, sự kiện, trạng thái hoặc tham số có thể ảnh hưởng đến mục tiêu.
3. **Đọc quy tắc:** xác định miền hợp lệ, điều kiện từ chối, giá trị mặc định và phụ thuộc.
4. **Chia lớp ban đầu:** nhóm các giá trị dự kiến có cùng hành vi.
5. **Kiểm tra độ phủ:** bảo đảm các lớp bao phủ miền liên quan và không chồng lấn.
6. **Kiểm tra giả định:** tìm ranh giới, nhánh, trạng thái hoặc yếu tố kỹ thuật có thể khiến một lớp không đồng nhất.
7. **Tách lớp nếu cần:** tạo lớp riêng cho nhóm có hành vi hoặc kết quả khác nhau.
8. **Chọn đại diện:** chọn dữ liệu cụ thể cho từng lớp và ghi lý do.
9. **Xác định kết quả:** mô tả hành vi chấp nhận, từ chối, mã lỗi hoặc tác động cần quan sát.
10. **Truy vết:** liên kết lớp, giá trị đại diện và test case với yêu cầu hoặc rủi ro nguồn.

Một bảng phân hoạch ban đầu có thể dùng mẫu sau:

| Field / condition | Class ID | Định nghĩa lớp | Validity | Representative | Expected behavior | Requirement / Risk |
|---|---|---|---|---|---|---|
| `guest_count` | EP-GUEST-01 | Số nguyên 1–8 | Hợp lệ | 4 | Chấp nhận nếu còn đủ chỗ | REQ-BOOK-01 |
| `guest_count` | EP-GUEST-02 | Số nguyên nhỏ hơn 1 | Không hợp lệ | 0 | Từ chối | REQ-BOOK-01 |
| `guest_count` | EP-GUEST-03 | Số nguyên lớn hơn 8 | Không hợp lệ | 9 | Từ chối vì vượt giới hạn | REQ-BOOK-01 |
| `guest_count` | EP-GUEST-04 | Không phải số nguyên | Không hợp lệ | 2,5 | Từ chối theo hợp đồng kiểu dữ liệu | API-BOOK-02 |

Định nghĩa lớp cần đủ cụ thể để người khác có thể xác định một giá trị thuộc lớp nào mà không phải đoán.

## 9. Ví dụ xuyên suốt: phân lớp cho mã giảm giá

Giả sử quy tắc được xác nhận như sau:

- Mã `SAVE10` giảm 10% giá trị hàng hóa.
- Đơn hàng phải đạt tối thiểu 300.000 đồng.
- Mã phải còn hiệu lực.
- Khách hàng phải thuộc nhóm được phép sử dụng mã.
- Phí giao hàng không nằm trong giá trị được giảm.

### Phân lớp từng điều kiện

**Giá trị hàng hóa:**

| Class ID | Miền | Giá trị đại diện | Kết quả |
|---|---|---:|---|
| EP-AMOUNT-01 | Từ 300.000 đồng trở lên | 450.000 | Đạt điều kiện giá trị |
| EP-AMOUNT-02 | Từ 0 đến dưới 300.000 đồng | 150.000 | Chưa đạt điều kiện giá trị |
| EP-AMOUNT-03 | Số âm | -1 | Dữ liệu không hợp lệ nếu đơn hàng không cho phép âm |
| EP-AMOUNT-04 | Sai kiểu hoặc định dạng | `"abc"` | Từ chối |

**Trạng thái mã:**

| Class ID | Miền | Giá trị đại diện | Kết quả |
|---|---|---|---|
| EP-COUPON-01 | Mã đang hiệu lực | `SAVE10` còn hạn | Điều kiện mã đạt |
| EP-COUPON-02 | Mã hết hạn | Mã có `valid_to` đã qua | Từ chối |
| EP-COUPON-03 | Mã bị vô hiệu hóa | Mã có trạng thái Disabled | Từ chối |
| EP-COUPON-04 | Mã không tồn tại | `UNKNOWN10` | Từ chối |

**Điều kiện khách hàng:**

| Class ID | Miền | Giá trị đại diện | Kết quả |
|---|---|---|---|
| EP-CUSTOMER-01 | Khách đủ điều kiện | Tài khoản thuộc nhóm được phép | Điều kiện khách hàng đạt |
| EP-CUSTOMER-02 | Khách không đủ điều kiện | Tài khoản ngoài nhóm | Từ chối |
| EP-CUSTOMER-03 | Tài khoản không hoạt động | Tài khoản bị khóa | Theo quy tắc tài khoản và ưu tiên lỗi đã xác nhận |

### Chọn test đại diện

Một bộ test cơ bản có thể gồm:

| Test ID | Giá trị đại diện | Mục tiêu |
|---|---|---|
| TC-EP-001 | 450.000 đồng, mã còn hiệu lực, khách đủ điều kiện | Kiểm tra lớp hợp lệ và phép tính giảm 10% |
| TC-EP-002 | 150.000 đồng, mã còn hiệu lực, khách đủ điều kiện | Kiểm tra lớp dưới ngưỡng |
| TC-EP-003 | 450.000 đồng, mã hết hạn, khách đủ điều kiện | Kiểm tra lớp mã hết hạn |
| TC-EP-004 | 450.000 đồng, mã còn hiệu lực, khách không đủ điều kiện | Kiểm tra lớp khách hàng không hợp lệ |
| TC-EP-005 | Giá trị hàng hóa sai kiểu | Kiểm tra lớp dữ liệu không đúng kiểu nếu API nhận đầu vào này |

Đây là tập test đại diện cho từng lớp chính, chưa phải toàn bộ tổ hợp. Cần bổ sung bảng quyết định nếu yêu cầu kiểm tra tương tác giữa nhiều điều kiện, và bổ sung test giá trị biên quanh 300.000 đồng nếu ranh giới có rủi ro.

### Một test case mẫu

| Thuộc tính | Giá trị |
|---|---|
| Test case ID | TC-EP-001 |
| Mục tiêu | Xác minh lớp đơn đạt ngưỡng với mã còn hiệu lực và khách đủ điều kiện |
| Requirement | REQ-COUPON-01 |
| Equivalence classes | EP-AMOUNT-01, EP-COUPON-01, EP-CUSTOMER-01 |
| Tiền điều kiện | Mã `SAVE10` đang hiệu lực; khách hàng thuộc nhóm được phép; sản phẩm đều đủ điều kiện áp dụng |
| Dữ liệu | Giá trị hàng hóa 450.000 đồng; phí giao hàng 20.000 đồng |
| Bước 1 | Tạo đơn hàng với dữ liệu trên |
| Bước 2 | Áp dụng mã `SAVE10` |
| Kết quả mong đợi | Mã được chấp nhận; tiền giảm là 45.000 đồng; phí giao hàng vẫn là 20.000 đồng; tổng thanh toán là 425.000 đồng |
| Bằng chứng | Chi tiết đơn hàng, phản hồi áp dụng mã và mã đơn |

Kết quả giả định không có giới hạn giảm tối đa, không có thuế hoặc khoản phí khác và giảm giá tính trên toàn bộ giá trị hàng hóa. Nếu quy tắc thực tế khác, cần điều chỉnh dữ liệu và expected result.

## 10. Đánh giá lại giả định và tách lớp khi phát hiện khác biệt

Sau khi chọn đại diện, hãy tìm bằng chứng cho thấy lớp có thể chứa nhiều hành vi. Một số tín hiệu cần tách lớp:

- Có điều kiện nghiệp vụ mới áp dụng cho một phần của lớp.
- Có một ranh giới ẩn như giới hạn lưu trữ, độ chính xác, ngày hiệu lực hoặc loại tài khoản.
- Các giá trị khác nhau tạo ra mã lỗi hoặc thông báo khác nhau theo hợp đồng.
- Dữ liệu đi qua các nhánh triển khai khác nhau.
- Lịch sử lỗi cho thấy một nhóm con thường gây lỗi.
- Một phần của lớp được xử lý bởi dịch vụ hoặc cấu hình khác.

Ví dụ ban đầu, mọi `ACTIVE` account được xếp vào một lớp cho mục tiêu đăng nhập. Sau đó phát hiện tài khoản `ACTIVE` nhưng đã yêu cầu đổi mật khẩu phải đi qua luồng xác minh bổ sung. Cần tách lớp:

| Lớp mới | Điều kiện | Hành vi |
|---|---|---|
| EP-LOGIN-01 | ACTIVE và không yêu cầu đổi mật khẩu | Đăng nhập theo luồng thông thường |
| EP-LOGIN-02 | ACTIVE và yêu cầu đổi mật khẩu | Chuyển đến bước đổi mật khẩu |
| EP-LOGIN-03 | SUSPENDED | Từ chối đăng nhập |

Việc tách lớp không có nghĩa lớp ban đầu được thiết kế sai nếu lúc đó chưa có quy tắc mới. Nó phản ánh hiểu biết được cập nhật về hành vi sản phẩm.

### Không tách lớp chỉ vì các giá trị khác nhau về hình thức

Ngược lại, không cần tách lớp khi khác biệt không ảnh hưởng đến mục tiêu. Ví dụ hai mã khách hàng khác nhau nhưng đều có cùng trạng thái, quyền và điều kiện ưu đãi có thể thuộc cùng lớp cho quy tắc áp dụng mã. Việc tách từng ID thành một lớp không làm tăng độ bao phủ có ý nghĩa.

Hãy dựa vào khác biệt về hành vi, không dựa vào việc các giá trị trông khác nhau.

## 11. Giới hạn của phân lớp tương đương

Phân lớp tương đương giúp giảm số test, nhưng không chứng minh toàn bộ giá trị trong lớp đều đúng. Kỹ thuật có một số giới hạn:

- Có thể bỏ sót lỗi tại ranh giới giữa các lớp.
- Có thể bỏ sót tương tác giữa nhiều trường.
- Việc phân lớp phụ thuộc chất lượng và mức đầy đủ của yêu cầu.
- Một lớp quá rộng có thể che giấu nhánh xử lý hoặc khác biệt dữ liệu.
- Một giá trị đại diện có thể không bộc lộ lỗi liên quan định dạng, encoding hoặc trạng thái đặc biệt.
- Các lớp hợp lệ riêng lẻ không bảo đảm tổ hợp của chúng hợp lệ.

Vì vậy, hãy kết hợp với kỹ thuật phù hợp:

| Vấn đề | Kỹ thuật bổ sung |
|---|---|
| Lỗi ở đúng ngưỡng hoặc sát ngưỡng | Boundary Value Analysis |
| Nhiều điều kiện kết hợp | Decision Table Testing |
| Quy trình phụ thuộc trạng thái | State Transition Testing |
| Nhiều tham số và tương tác cặp | Pairwise / Combinatorial Testing khi giả định phù hợp |
| Khu vực có hậu quả lỗi lớn | Risk-based Testing |
| Kết quả không có đáp án cố định | Oracle theo thuộc tính hoặc tập kết quả hợp lệ |

Không nên tuyên bố đã bao phủ đầy đủ chỉ vì mỗi lớp có một test. Báo cáo cần nêu lớp nào đã có đại diện, lớp nào chưa kiểm tra, các ranh giới và tổ hợp nào được xử lý bằng kỹ thuật khác.

## 12. Những sai lầm thường gặp

- **Gom lớp quá rộng:** các giá trị có kết quả khác nhau bị đặt chung một lớp.
- **Lớp chồng lấn:** một giá trị thuộc nhiều lớp trong cùng một phân hoạch.
- **Bỏ sót miền:** không xét null, thiếu thuộc tính, sai kiểu hoặc dữ liệu ngoài dự kiến.
- **Chỉ tạo lớp hợp lệ:** không kiểm tra các nhóm đầu vào bị từ chối.
- **Nhầm lớp với giá trị biên:** có lớp dưới ngưỡng và trên ngưỡng nhưng không kiểm tra đúng tại ngưỡng.
- **Phân lớp không gắn mục tiêu:** tái sử dụng lớp “hợp lệ” cho các quy tắc có hành vi khác nhau.
- **Bỏ qua quan hệ liên trường:** từng trường hợp lệ riêng lẻ nhưng tổ hợp vi phạm nghiệp vụ.
- **Chọn đại diện không phù hợp:** giá trị được chọn vô tình vi phạm điều kiện khác, làm sai lệch kết quả.
- **Giả định không được xác nhận:** tự quyết định cách chuẩn hóa, xử lý null hoặc thứ tự ưu tiên lỗi.
- **Dừng ở một test mỗi lớp:** bỏ qua rủi ro, encoding, lịch sử lỗi và các nhánh phụ.

## 13. Checklist rà soát phân hoạch

Trước khi chuyển các lớp thành test case, hãy kiểm tra:

| Tiêu chí | Câu hỏi |
|---|---|
| Mục tiêu | Mỗi phân hoạch gắn với một quy tắc hoặc mục tiêu kiểm thử cụ thể chưa? |
| Miền dữ liệu | Các giá trị có thể xuất hiện đã được xem xét chưa? |
| Bao phủ | Các lớp có bao phủ toàn bộ miền liên quan không? |
| Loại trừ nhau | Một giá trị có thể thuộc nhiều lớp không? |
| Tính tương đương | Các giá trị trong lớp có cùng hành vi kỳ vọng theo mục tiêu không? |
| Lớp hợp lệ | Đã có các nhóm đầu vào được chấp nhận chưa? |
| Lớp không hợp lệ | Đã xem xét sai kiểu, ngoài miền, null và thiếu thuộc tính chưa? |
| Phụ thuộc | Có điều kiện liên trường hoặc trạng thái làm thay đổi lớp không? |
| Đại diện | Giá trị chọn có nằm rõ trong lớp và không gây nhiễu bởi điều kiện khác không? |
| Ranh giới | Có cần thêm test biên hoặc test tổ hợp không? |
| Truy vết | Mỗi lớp có liên kết với yêu cầu, test case và rủi ro không? |

Nếu chưa thể trả lời một câu hỏi, hãy ghi rõ giả định hoặc vấn đề cần xác nhận. Không nên xem bảng phân lớp là hoàn chỉnh chỉ vì nó có đủ hàng và mã lớp.

## 14. Quy trình thực hành

Khi áp dụng phân lớp tương đương cho một yêu cầu mới, hãy thực hiện:

1. Đọc yêu cầu và xác định chính xác quy tắc cần kiểm tra.
2. Liệt kê các trường, tham số và trạng thái có ảnh hưởng.
3. Mô tả miền hợp lệ và các nhóm không hợp lệ cho từng trường.
4. Chia miền thành các lớp không chồng lấn và bao phủ miền liên quan.
5. Kiểm tra giả định rằng các giá trị trong cùng lớp có cùng hành vi theo mục tiêu.
6. Tách lớp nếu có nhánh, ranh giới, điều kiện phụ hoặc rủi ro tạo ra hành vi khác nhau.
7. Chọn một hoặc nhiều giá trị đại diện phù hợp cho từng lớp.
8. Xác định kết quả kỳ vọng và bằng chứng cho mỗi đại diện.
9. Bổ sung phân tích giá trị biên, bảng quyết định hoặc kỹ thuật khác khi cần.
10. Liên kết lớp với test case, yêu cầu và rủi ro; cập nhật phân hoạch khi quy tắc thay đổi.

Phân lớp tương đương có hiệu quả khi nhóm biết rõ vì sao các giá trị được gom chung và giới hạn của giả định đó. Một phân hoạch tốt không chỉ giảm số test; nó còn giải thích được miền nào được kiểm tra, hành vi nào được đại diện và những khác biệt nào cần thêm test. Nhờ vậy, bộ test gọn hơn nhưng vẫn có cơ sở để đánh giá độ bao phủ.
