# Chuyển mỗi quy tắc khả thi thành một hoặc nhiều test case

Bảng quyết định (decision table) biểu diễn mối quan hệ giữa các điều kiện nghiệp vụ và hành động hệ thống phải thực hiện. Mỗi cột quy tắc mô tả một tổ hợp điều kiện cùng kết quả tương ứng. Khi chuyển bảng thành test case, người kiểm thử cần xác định tổ hợp đó có thể xảy ra hay không, tạo dữ liệu để kích hoạt nó, rồi mô tả kết quả mong đợi đủ cụ thể để thực thi và đánh giá.

Mục tiêu là bảo đảm **mỗi quy tắc khả thi đều có ít nhất một test case đại diện**, đồng thời bổ sung thêm test case khi một quy tắc cần nhiều dữ liệu, trạng thái hoặc đường thực thi để kiểm chứng đầy đủ. Không phải mọi tổ hợp logic đều là một tình huống có thể xảy ra trong nghiệp vụ; các tổ hợp bất khả thi cần được nhận diện và ghi rõ lý do thay vì biến thành test case giả định.

## 1. Từ bảng quyết định đến test case

Một bảng quyết định thường có ba phần:

- **Điều kiện (conditions):** các yếu tố ảnh hưởng đến quyết định, thường được biểu diễn bằng Có/Không hoặc các giá trị phân loại.
- **Hành động (actions):** những gì hệ thống cần thực hiện hoặc không được thực hiện.
- **Quy tắc (rules):** mỗi cột thể hiện một tổ hợp điều kiện và tập hành động tương ứng.

Ví dụ, một cửa hàng chỉ áp dụng mã giảm giá khi tài khoản hợp lệ, giỏ hàng đạt ngưỡng, mã còn hiệu lực và khách hàng chưa sử dụng mã. Từ quy tắc này, nhóm có thể lập bảng quyết định, xác định các cột khả thi, sau đó chuyển từng cột thành test case.

Cần phân biệt ba khái niệm:

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| Tổ hợp điều kiện | Một cách kết hợp giá trị của các điều kiện | Tài khoản hoạt động, giỏ hàng đủ ngưỡng, mã còn hạn, chưa dùng |
| Quy tắc khả thi | Tổ hợp có thể xảy ra trong phạm vi nghiệp vụ và có hành vi xác định | Khách hàng đủ mọi điều kiện để dùng mã |
| Test case | Cách thực hiện cụ thể để kích hoạt và xác minh quy tắc | Tạo tài khoản hoạt động, giỏ hàng 600.000 VND, mã hợp lệ chưa dùng, nhập mã và kiểm tra số tiền giảm |

Một cột trong bảng quyết định chưa tự động là một test case hoàn chỉnh. Cột đó mới mô tả logic. Test case phải bổ sung tiền điều kiện, dữ liệu cụ thể, thao tác, kết quả mong đợi và bằng chứng cần kiểm tra.

## 2. Xác nhận bảng quyết định trước khi tạo test case

Nếu bảng quyết định chưa chính xác, việc chuyển từng cột thành test case sẽ tạo ra bộ kiểm thử sai ngay từ đầu. Trước tiên, hãy kiểm tra:

1. Các điều kiện có xuất phát từ yêu cầu hoặc quy tắc nghiệp vụ đã được xác nhận không?
2. Mỗi điều kiện có các giá trị rõ ràng và không chồng lấn không?
3. Các hành động có mô tả kết quả quan sát được không?
4. Các cột quy tắc có phân biệt được hành vi khác nhau không?
5. Các tổ hợp quan trọng đã được bao phủ chưa?
6. Có cột nào không thể xảy ra do ràng buộc nghiệp vụ hoặc trạng thái hệ thống không?
7. Có tổ hợp nào chưa có hành động hoặc có nhiều hành động xung đột không?
8. Các quy tắc có phụ thuộc vào thứ tự ưu tiên hay không?

### 2.1. Điều kiện phải có ý nghĩa kiểm thử

Điều kiện cần được viết theo cách có thể xác định giá trị trước khi thực hiện test. Ví dụ:

- Tài khoản đang hoạt động?
- Giá trị hàng hóa trong giỏ có đạt ít nhất 500.000 VND?
- Mã giảm giá còn hiệu lực tại thời điểm xác nhận?
- Khách hàng đã sử dụng mã này chưa?

Tránh điều kiện như “khách hàng hợp lệ?” nếu chưa định nghĩa hợp lệ gồm những gì. Nếu một điều kiện gộp nhiều quy tắc độc lập, hãy cân nhắc tách ra để bảng quyết định thể hiện được các trường hợp khác nhau.

### 2.2. Hành động phải mô tả được kết quả

Hành động nên dùng các động từ có thể xác minh như:

- Áp dụng mức giảm giá.
- Từ chối mã và trả lý do.
- Tạo bản ghi giao dịch.
- Giữ nguyên số dư.
- Đánh dấu mã đã sử dụng.
- Gửi thông báo xác nhận.

Một hành động như “xử lý phù hợp” không đủ cụ thể để làm kết quả mong đợi. Cần biết hệ thống thay đổi dữ liệu nào, phản hồi gì và có tác động phụ nào được phép.

## 3. Ví dụ bảng quyết định cho mã giảm giá

Giả sử yêu cầu nghiệp vụ đã xác nhận các quy tắc sau:

1. Chỉ tài khoản đang hoạt động được áp dụng mã.
2. Giá trị hàng hóa trong giỏ phải từ 500.000 VND trở lên.
3. Mã giảm giá phải đang hoạt động và nằm trong thời hạn sử dụng.
4. Mỗi khách hàng chỉ được sử dụng mã một lần.
5. Khi đủ điều kiện, hệ thống giảm 10% giá trị hàng hóa; phí vận chuyển không được giảm.
6. Nếu có nhiều điều kiện không đạt, hệ thống báo lý do đầu tiên theo thứ tự: tài khoản, giá trị giỏ, hiệu lực mã, lịch sử sử dụng.

Điều kiện thứ sáu xác định thứ tự ưu tiên thông báo lỗi. Nếu nghiệp vụ không quy định thứ tự này, không nên tự đặt ra trong test case; nhóm cần làm rõ hành vi khi nhiều điều kiện cùng không đạt.

### 3.1. Bảng quyết định

Ký hiệu “—” nghĩa là điều kiện không cần xét để xác định quy tắc ở cột đó, vì một điều kiện trước đó đã quyết định kết quả.

| Điều kiện / hành động | R1 | R2 | R3 | R4 | R5 |
|---|---|---|---|---|---|
| Tài khoản đang hoạt động? | Có | Không | Có | Có | Có |
| Giỏ hàng đạt 500.000 VND? | Có | — | Không | Có | Có |
| Mã đang hoạt động và còn hạn? | Có | — | — | Không | Có |
| Khách hàng chưa sử dụng mã? | Có | — | — | — | Không |
| Áp dụng giảm giá 10%? | Có | Không | Không | Không | Không |
| Lý do từ chối | — | Tài khoản | Giá trị giỏ | Mã không hiệu lực | Đã sử dụng |

Các quy tắc được sắp theo thứ tự kiểm tra đã thống nhất. Nhờ vậy, mỗi tổ hợp được phân vào đúng một cột:

- R1: tất cả điều kiện đều đạt.
- R2: tài khoản không hoạt động, nên các điều kiện sau không quyết định kết quả.
- R3: tài khoản hoạt động nhưng giỏ hàng chưa đạt ngưỡng.
- R4: tài khoản và giỏ hàng đạt, nhưng mã không còn hiệu lực.
- R5: các điều kiện trước đạt, nhưng khách hàng đã sử dụng mã.

Nếu một tổ hợp có nhiều điều kiện cùng sai, thứ tự ưu tiên xác định nó thuộc quy tắc đầu tiên không đạt. Ví dụ, tài khoản bị khóa và mã đã hết hạn vẫn thuộc R2 trong bảng này. Điều đó chỉ đúng khi thứ tự ưu tiên thông báo đã được yêu cầu xác nhận.

### 3.2. Mỗi quy tắc khả thi tạo ra một test case cơ sở

Từ năm cột trên, có thể tạo năm test case cơ sở:

| Test case | Quy tắc | Dữ liệu và trạng thái chính | Kết quả mong đợi |
|---|---|---|---|
| TC-VCH-01 | R1 | Tài khoản hoạt động; giỏ 600.000 VND; mã còn hạn; chưa dùng | Áp dụng giảm 60.000 VND |
| TC-VCH-02 | R2 | Tài khoản bị khóa; các dữ liệu khác hợp lệ | Từ chối vì tài khoản |
| TC-VCH-03 | R3 | Tài khoản hoạt động; giỏ 499.000 VND; mã còn hạn; chưa dùng | Từ chối vì chưa đạt ngưỡng |
| TC-VCH-04 | R4 | Tài khoản hoạt động; giỏ 600.000 VND; mã hết hạn; chưa dùng | Từ chối vì mã không hiệu lực |
| TC-VCH-05 | R5 | Tài khoản hoạt động; giỏ 600.000 VND; mã còn hạn; đã dùng | Từ chối vì mã đã sử dụng |

Các test case này là đại diện ban đầu cho từng quy tắc. Chúng cần được viết đầy đủ hơn trước khi thực thi, đặc biệt là tiền điều kiện và dữ liệu cụ thể.

### 3.3. Ví dụ chi tiết một test case

**TC-VCH-01 — Áp dụng mã giảm giá khi mọi điều kiện đều đạt**

- **Yêu cầu liên quan:** Mã giảm 10% giá trị hàng hóa khi tài khoản hoạt động, giỏ hàng đạt ít nhất 500.000 VND, mã còn hiệu lực và khách hàng chưa dùng mã.
- **Quy tắc bảng quyết định:** R1.
- **Tiền điều kiện:** Tài khoản đang hoạt động; mã đang hoạt động và còn hạn; khách hàng chưa có giao dịch sử dụng mã; giỏ hàng có thể thanh toán.
- **Dữ liệu:** Giá trị hàng hóa 600.000 VND; phí vận chuyển 30.000 VND; tỷ lệ giảm 10%.
- **Bước thực hiện:** Đăng nhập, thêm hàng hóa có tổng giá trị 600.000 VND, nhập mã, xác nhận áp dụng và xem tổng kết thanh toán.
- **Kết quả mong đợi:** Mã được chấp nhận; tiền giảm là 60.000 VND; giá trị hàng hóa sau giảm là 540.000 VND; phí vận chuyển vẫn là 30.000 VND; tổng trước các khoản khác là 570.000 VND; mã được ghi nhận đã sử dụng theo đúng thời điểm quy định.
- **Bằng chứng:** Phản hồi giao diện hoặc API, chi tiết tính tiền và trạng thái sử dụng mã trong dữ liệu được phép kiểm tra.

Ví dụ này cho thấy một quy tắc trong bảng cần được chuyển thành các giá trị cụ thể và kết quả có thể đo được. Không nên chỉ ghi “áp dụng thành công” vì như vậy có thể bỏ sót lỗi tính sai số tiền giảm hoặc giảm nhầm phí vận chuyển.

## 4. Khi nào một quy tắc cần nhiều test case?

Một quy tắc khả thi cần ít nhất một test case đại diện. Tuy nhiên, một test case không phải lúc nào cũng đủ để xác minh toàn bộ hành vi thuộc quy tắc đó.

Có thể cần nhiều test case khi:

- Một điều kiện có nhiều giá trị đại diện hoặc nhiều cách tạo trạng thái.
- Quy tắc có các giới hạn cần kiểm tra ngay dưới, đúng tại và ngay trên biên.
- Cùng quy tắc được thực hiện qua nhiều kênh, ví dụ giao diện web, ứng dụng di động và API.
- Có nhiều loại dữ liệu hoặc cấu hình có thể làm thay đổi cách xử lý.
- Một hành động gồm nhiều tác động cần xác minh độc lập.
- Rủi ro hoặc lịch sử lỗi cho thấy một đại diện chưa đủ.
- Cần kiểm tra tính lặp lại, gửi request đồng thời hoặc thử lại sau lỗi.

### 4.1. Một quy tắc với nhiều giá trị biên

R1 yêu cầu giỏ hàng đạt ít nhất 500.000 VND. Test case cơ sở dùng 600.000 VND xác minh luồng thành công bên trong miền hợp lệ, nhưng chưa kiểm tra cách xử lý tại ngưỡng.

Có thể bổ sung:

| Test case | Giá trị giỏ hàng | Quy tắc được kiểm tra | Kết quả mong đợi |
|---|---:|---|---|
| TC-VCH-01A | 499.999 VND | R3 | Từ chối vì chưa đạt ngưỡng |
| TC-VCH-01B | 500.000 VND | R1 | Chấp nhận |
| TC-VCH-01C | 500.001 VND | R1 | Chấp nhận |

Các trường hợp này có thể được gắn với R1 hoặc R3 tùy theo giá trị điều kiện, nhưng cần ghi rõ ranh giới được kiểm tra. Chúng bổ sung cho test case đại diện và giúp phát hiện lỗi so sánh. Khi lập ma trận truy vết, một test case có thể liên kết với một quy tắc và một mục tiêu biên cụ thể.

### 4.2. Một quy tắc với nhiều loại dữ liệu hoặc kênh thực thi

Nếu cùng quy tắc R1 được thực hiện qua web và API, có thể tạo:

- TC-VCH-01-WEB: áp dụng mã từ trang thanh toán.
- TC-VCH-01-API: gửi yêu cầu áp dụng mã qua API.

Hai test case có thể dùng cùng điều kiện nghiệp vụ nhưng xác minh hai đường thực thi. Kết quả phải nhất quán theo hợp đồng của từng kênh. Không nên tạo thêm test case chỉ vì khác kênh nếu kênh đó không thuộc phạm vi hoặc không có hành vi riêng cần xác minh.

### 4.3. Một quy tắc với nhiều hành động

Nếu một quy tắc đồng thời áp dụng giảm giá, cập nhật tổng tiền, đánh dấu mã đã dùng và phát sự kiện xác nhận, test case có thể kiểm tra tất cả hành động trong cùng một lần chạy. Tuy nhiên, nếu các tác động có thể lỗi độc lập hoặc cần bằng chứng khác nhau, hãy bổ sung test case tập trung cho từng tác động.

Ví dụ, kiểm tra mã chỉ được đánh dấu đã dùng sau khi giao dịch hoàn tất có thể cần một trường hợp thanh toán thất bại. Trường hợp đó thuộc một biến thể của quy tắc xử lý giao dịch và cần được mô tả rõ điều kiện bổ sung, thay vì cho rằng test case áp dụng mã thành công đã bao phủ.

## 5. Nhận diện quy tắc bất khả thi

Không phải mọi tổ hợp giá trị trong bảng quyết định đều có thể xảy ra. Một quy tắc bất khả thi (infeasible rule) là tổ hợp không thể xuất hiện trong miền nghiệp vụ hoặc trạng thái hợp lệ của hệ thống.

Ví dụ:

- Một tài khoản không thể vừa ở trạng thái Đang hoạt động vừa ở trạng thái Bị khóa tại cùng một thời điểm.
- Một số lượng nguyên không thể đồng thời nhỏ hơn 1 và lớn hơn hoặc bằng 1.
- Một mã có cùng mốc thời gian không thể vừa “đã hết hạn” vừa “còn hiệu lực” nếu quy tắc thời gian được định nghĩa đơn nghĩa.
- Một đơn hàng đã hoàn tất không thể đồng thời ở trạng thái Chờ thanh toán nếu mô hình trạng thái không cho phép.

### 5.1. Phân biệt bất khả thi với chưa thể tạo dữ liệu

Một quy tắc có thể khó tạo trong môi trường kiểm thử nhưng vẫn hợp lệ về mặt nghiệp vụ. Ví dụ, một tài khoản cần được phê duyệt bởi hai vai trò khác nhau. Việc tạo dữ liệu có thể cần thao tác chuẩn bị phức tạp, nhưng điều đó không khiến quy tắc trở thành bất khả thi.

Cần phân biệt:

| Tình huống | Ý nghĩa | Cách xử lý |
|---|---|---|
| Mâu thuẫn logic | Các điều kiện không thể đồng thời đúng | Đánh dấu quy tắc bất khả thi và ghi lý do |
| Không thể tạo dữ liệu hiện tại | Quy tắc có thể xảy ra nhưng môi trường thiếu dữ liệu hoặc quyền | Chuẩn bị fixture, seed data hoặc nhờ chủ sở hữu môi trường hỗ trợ |
| Chưa rõ quy tắc | Không biết tổ hợp có được phép hay không | Gửi câu hỏi làm rõ, chưa chốt test oracle |
| Không có hành động xác định | Tổ hợp có thể xảy ra nhưng yêu cầu chưa nói hệ thống phải làm gì | Bổ sung hoặc xác nhận quy tắc nghiệp vụ |

Không được đánh dấu một quy tắc là bất khả thi chỉ vì nhóm chưa biết cách tạo dữ liệu. Ngược lại, không nên tạo test case cho một tổ hợp tự mâu thuẫn chỉ để đạt đủ số cột trong bảng.

### 5.2. Ghi nhận quy tắc bất khả thi

Một quy tắc không khả thi nên có mã hoặc ghi chú riêng trong bảng quyết định và lý do có thể kiểm tra lại.

Ví dụ:

| Quy tắc | Tổ hợp điều kiện | Trạng thái | Lý do |
|---|---|---|---|
| R-IMP-01 | Tài khoản vừa hoạt động vừa bị khóa | Bất khả thi | Hai trạng thái loại trừ nhau |
| R-IMP-02 | Số lượng nhỏ hơn 1 và từ 1 trở lên | Bất khả thi | Điều kiện số học không thể đồng thời đúng |
| R-IMP-03 | Tài khoản hoạt động, lớp mở, còn chỗ | Khả thi | Có thể tạo dữ liệu hợp lệ |
| R-IMP-04 | Tài khoản bị khóa, lớp mở, còn chỗ | Khả thi | Có thể tạo tài khoản bị khóa và lớp còn chỗ |

Nếu một quy tắc bị đánh dấu bất khả thi do ràng buộc nghiệp vụ, không cần tạo test case thực thi cho chính tổ hợp đó. Tuy nhiên, nhóm có thể cần test các cơ chế bảo vệ dữ liệu hoặc xác thực nhằm bảo đảm trạng thái bất khả thi không thể được tạo ra qua API, import hoặc tích hợp. Đó là mục tiêu kiểm thử khác và phải có yêu cầu hoặc rủi ro tương ứng.

## 6. Xử lý quy tắc có điều kiện không cần quan tâm

Trong bảng quyết định, dấu “—” (don't care) có nghĩa giá trị của điều kiện đó không ảnh hưởng đến hành động được chọn trong quy tắc đang xét. Ví dụ, nếu tài khoản bị khóa thì hệ thống từ chối mã ngay, không cần xét giỏ hàng có đạt ngưỡng hay không.

Khi chuyển quy tắc có “—” thành test case:

- Chọn một giá trị hợp lệ, ổn định cho điều kiện không cần quan tâm.
- Không để điều kiện phụ vô tình kích hoạt một nhánh khác trước điều kiện chính.
- Nếu thứ tự ưu tiên ảnh hưởng kết quả, ghi rõ thứ tự trong tiền điều kiện hoặc mục tiêu.
- Tạo test case bổ sung khi cần xác minh các giá trị khác nhau của điều kiện “—” không làm thay đổi hành vi.

Ví dụ, với R2, có thể dùng giỏ hàng 600.000 VND, mã còn hạn và chưa sử dụng để cô lập nguyên nhân từ chối là tài khoản bị khóa. Nếu mục tiêu là kiểm tra ưu tiên thông báo, tạo thêm trường hợp tài khoản bị khóa đồng thời mã hết hạn và xác minh hệ thống báo lý do tài khoản theo yêu cầu.

Không nên xem dấu “—” là dữ liệu không cần chuẩn bị. Nó chỉ có nghĩa giá trị không quyết định quy tắc đó; dữ liệu thực tế vẫn phải hợp lệ hoặc được kiểm soát để test có thể thực hiện.

## 7. Chuyển từng cột thành test case theo một quy trình nhất quán

Có thể thực hiện theo các bước sau:

### Bước 1: Gán mã cho từng quy tắc

Mỗi cột cần có ID ổn định như R1, R2 hoặc RULE-VOUCHER-01. Mã này sẽ được dùng trong test case, ma trận truy vết và báo cáo độ bao phủ.

### Bước 2: Xác định tính khả thi

Kiểm tra xem tổ hợp điều kiện có thể xảy ra trong cùng một phạm vi, thời điểm và trạng thái hay không. Nếu bất khả thi, ghi lý do và không tạo test case thực thi cho tổ hợp đó.

### Bước 3: Xác định hành động mong đợi

Đọc các hàng hành động của cột và chuyển chúng thành kết quả cụ thể. Phân biệt hành động phải xảy ra, hành động không được xảy ra và dữ liệu phải giữ nguyên.

### Bước 4: Chọn dữ liệu đại diện

Chọn dữ liệu cụ thể thỏa mãn tất cả điều kiện của quy tắc. Với điều kiện không cần quan tâm, chọn dữ liệu ổn định để tránh ảnh hưởng đến kết quả.

### Bước 5: Xác định tiền điều kiện và cách tạo trạng thái

Nêu tài khoản, dữ liệu, quyền, cấu hình, lịch sử giao dịch và trạng thái tài nguyên cần có. Nếu test phụ thuộc vào dữ liệu đã sử dụng hoặc đã hết hạn, hãy chuẩn bị trạng thái đó theo cách có thể lặp lại.

### Bước 6: Viết bước thực hiện và kết quả mong đợi

Các bước phải đủ rõ để thành viên khác có thể thực hiện. Kết quả mong đợi cần bao gồm phản hồi, thay đổi dữ liệu và tác động phụ quan trọng.

### Bước 7: Đánh giá có cần thêm test case không

Xem xét giá trị biên, nhiều cách tạo dữ liệu, kênh thực thi, lỗi tích hợp, tính đồng thời và mức rủi ro. Nếu có thêm mục tiêu xác minh độc lập, tạo test case riêng và liên kết với cùng quy tắc.

### Bước 8: Truy vết và rà soát

Liên kết test case với ID quy tắc, điều kiện, hành động và yêu cầu nguồn. Rà soát để bảo đảm mọi quy tắc khả thi đều được đại diện và không có test case nào thiếu kết quả mong đợi.

## 8. Mẫu chuyển đổi từ quy tắc sang test case

Một bảng theo dõi giúp kiểm soát tiến độ chuyển đổi:

| Rule ID | Khả thi? | Hành động chính | Test case cơ sở | Test case bổ sung | Trạng thái |
|---|---|---|---|---|---|
| R1 | Có | Áp dụng giảm giá | TC-VCH-01 | TC-VCH-01A, 01B, 01C | Đã thiết kế |
| R2 | Có | Từ chối do tài khoản | TC-VCH-02 | Kiểm tra ưu tiên lỗi nếu cần | Đã thiết kế |
| R3 | Có | Từ chối do giá trị giỏ | TC-VCH-03 | TC-VCH-03A tại ngưỡng | Đã thiết kế |
| R4 | Có | Từ chối do mã không hiệu lực | TC-VCH-04 | Trước/sau thời hạn nếu cần | Đã thiết kế |
| R5 | Có | Từ chối do đã sử dụng | TC-VCH-05 | Gửi lặp hoặc đồng thời nếu cần | Đã thiết kế |
| R6 | Không | Không áp dụng | Không tạo | Không áp dụng | Có lý do bất khả thi |

R6 chỉ là ví dụ minh họa cho một tổ hợp được xác định là bất khả thi sau khi rà soát. Trong bảng thực tế, không tạo thêm R6 nếu nó không tồn tại trong bảng quyết định nguồn.

Một test case đầy đủ có thể dùng mẫu:

| Trường | Nội dung |
|---|---|
| Test case ID | Mã duy nhất |
| Rule ID | Cột quy tắc trong bảng quyết định |
| Requirement ID | Yêu cầu nguồn |
| Mục tiêu | Hành vi cần xác minh |
| Tiền điều kiện | Trạng thái và dữ liệu ban đầu |
| Dữ liệu kiểm thử | Giá trị cụ thể cho từng điều kiện |
| Bước thực hiện | Thao tác theo thứ tự |
| Kết quả mong đợi | Hành động, phản hồi, dữ liệu và tác động |
| Bằng chứng | Nguồn quan sát kết quả |
| Test case liên quan | Các trường hợp bổ sung cùng quy tắc |

## 9. Đánh giá độ bao phủ quy tắc

Độ bao phủ quy tắc (rule coverage) có thể được tính bằng tỷ lệ quy tắc khả thi đã có ít nhất một test case được thiết kế hoặc thực thi, tùy mục đích báo cáo.

\[
\text{Rule coverage} =
\frac{\text{Số quy tắc khả thi được bao phủ}}
{\text{Tổng số quy tắc khả thi trong phạm vi}}
\times 100\%
\]

Cần nêu rõ đang đo độ bao phủ thiết kế hay độ bao phủ thực thi:

- **Độ bao phủ thiết kế:** mỗi quy tắc khả thi đã được liên kết với ít nhất một test case.
- **Độ bao phủ thực thi:** mỗi quy tắc khả thi đã được chạy và có kết quả ghi nhận.

Ví dụ, nếu có 5 quy tắc khả thi và 1 quy tắc bất khả thi được ghi nhận, mẫu số là 5. Nếu test case đã được tạo cho cả 5 quy tắc nhưng mới thực thi 4 quy tắc, độ bao phủ thiết kế là 100%, còn độ bao phủ thực thi là 80%.

Tỷ lệ này không chứng minh chất lượng test case. Một test case có thể được gắn với R1 nhưng dữ liệu không thực sự thỏa điều kiện R1, hoặc kết quả mong đợi không kiểm tra đủ hành động. Vì vậy, khi rà soát độ bao phủ, hãy xác nhận:

- Test case thực sự kích hoạt đúng cột quy tắc.
- Dữ liệu và tiền điều kiện phù hợp với tất cả điều kiện trong cột.
- Hành động được kiểm tra đầy đủ.
- Các tác động không được phép cũng được xác minh khi có ý nghĩa.
- Các quy tắc bất khả thi có lý do và căn cứ rõ ràng.
- Các quy tắc chưa có test case được ghi nhận là khoảng trống.

## 10. Quản lý thay đổi của bảng quyết định

Khi yêu cầu thay đổi, bảng quyết định có thể thay đổi theo nhiều cách:

- Thêm hoặc bỏ một điều kiện.
- Thay đổi ngưỡng hoặc giá trị của điều kiện.
- Thêm hành động hoặc thay đổi kết quả.
- Thay đổi thứ tự ưu tiên khi nhiều điều kiện không đạt.
- Một tổ hợp trước đây bất khả thi trở thành khả thi.
- Một quy tắc khả thi trở nên không còn áp dụng.

Khi có thay đổi, hãy xác định các cột bị ảnh hưởng, rà soát dữ liệu và kết quả mong đợi của test case liên quan, rồi cập nhật liên kết truy vết. Không chỉ sửa test case thành công; các trường hợp từ chối và thứ tự ưu tiên lỗi cũng có thể bị ảnh hưởng.

Nên duy trì phiên bản hoặc lịch sử thay đổi của bảng quyết định nếu nó là cơ sở quan trọng cho kiểm thử và nghiệm thu. Điều này giúp nhóm giải thích vì sao một test case được thêm, sửa hoặc loại bỏ.

## 11. Những sai sót thường gặp

**Tạo một test case cho mọi tổ hợp mà không kiểm tra tính khả thi:** Điều này tạo dữ liệu không thể tồn tại và làm lãng phí thời gian. Hãy phân biệt tổ hợp logic với quy tắc có thể xảy ra trong nghiệp vụ.

**Bỏ sót quy tắc khả thi:** Một cột có thể bị quên khi chuyển bảng thành test case. Hãy dùng Rule ID và ma trận theo dõi để kiểm tra từng cột.

**Chỉ kiểm tra hành động chính:** Test case có thể xác minh mã được chấp nhận nhưng bỏ qua số tiền giảm, dữ liệu lưu hoặc trạng thái sử dụng. Hãy chuyển tất cả hành động liên quan thành tiêu chí quan sát.

**Không xác định giá trị cho điều kiện “—”:** Dù điều kiện không quyết định quy tắc, test vẫn cần dữ liệu cụ thể. Hãy chọn giá trị ổn định và ghi rõ trong test case.

**Bỏ qua thứ tự ưu tiên:** Khi nhiều điều kiện sai, hệ thống có thể trả lý do khác với kỳ vọng. Chỉ kiểm tra thứ tự ưu tiên khi nghiệp vụ đã định nghĩa; nếu chưa, cần làm rõ.

**Dùng một test case cho mọi biến thể:** Một đại diện cơ sở có thể không kiểm tra biên, kênh khác hoặc tác động độc lập. Hãy thêm test case khi có mục tiêu xác minh riêng hoặc rủi ro cao.

**Đánh đồng độ bao phủ thiết kế với độ bao phủ thực thi:** Test case tồn tại không có nghĩa quy tắc đã được chạy. Hãy báo cáo riêng hai chỉ số.

**Không cập nhật khi bảng quyết định thay đổi:** Quy tắc cũ có thể khiến test case không còn phản ánh yêu cầu hiện tại. Hãy rà soát các Rule ID và liên kết liên quan sau mỗi thay đổi.

## Kết luận

Chuyển bảng quyết định thành test case là quá trình biến từng cột quy tắc thành một tình huống có dữ liệu, tiền điều kiện, bước thực hiện và kết quả mong đợi cụ thể. Mỗi quy tắc khả thi cần ít nhất một test case đại diện; các biến thể về biên, kênh thực thi, trạng thái hoặc rủi ro có thể cần thêm test case. Các quy tắc bất khả thi phải được ghi nhận cùng lý do, còn độ bao phủ cần được đo riêng cho thiết kế và thực thi. Khi giữ liên kết giữa yêu cầu, Rule ID và test case, nhóm có thể chứng minh những quy tắc nào đã được kiểm tra và phát hiện rõ phần còn thiếu.
