# Xử lý hai sinh viên cùng tranh một suất cuối

> **Trọng tâm bài học:** Xác định ai được nhận suất cuối của một lớp học phần khi nhiều yêu cầu hợp lệ đang cạnh tranh, theo đúng thứ tự và chính sách học vụ áp dụng. **Nguyên tắc cốt lõi:** Chốt đăng ký và chiếm suất phải là một kết quả thống nhất; không vượt chỉ tiêu, không cấp thêm quyền khi gửi lại yêu cầu và không coi danh sách chờ là đăng ký chính thức.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, yêu cầu đăng ký, lần đăng ký, lần thi và mục chờ khi xác định đối tượng chiếm suất.
- Tính số suất có thể phân bổ và kiểm chứng bất biến sức chứa sau khi hai yêu cầu cùng được xử lý.
- Xác định người nhận suất theo chương trình của khóa, cơ sở đào tạo, phiên bản chính sách và thứ tự tiếp nhận có thẩm quyền.
- Thiết kế kết quả nghiệp vụ cho gửi lại yêu cầu, mất phản hồi, hủy đăng ký và nâng từ danh sách chờ.
- Viết tiêu chí nghiệm thu phân biệt cấp suất đúng, giữ thứ tự đúng và xử lý lặp an toàn, kể cả khi phát sinh trùng lịch hoặc đổi lớp.

## 1. Bài toán nghiệp vụ

Một lớp học phần còn đúng một suất. Hai sinh viên đều thấy “còn 1 chỗ”, đều đủ điều kiện học vụ và gần như đồng thời bấm đăng ký. Kết quả đúng không phải là cố gắng cho cả hai thành công, cũng không phải mặc định từ chối cả hai. Hệ thống phải chọn kết quả theo chính sách của cơ sở đào tạo, không vượt sức chứa và trả lời rõ cho từng người.

Trong phạm vi **BUSINESS_DOMAIN_EDUCATION**, đây là bài toán giao dịch đăng ký học phần. Trọng tâm phân tích là:

- Suất học thuộc lớp học phần nào, trong kỳ nào.
- Ai có quyền nhận suất và tại thời điểm nào quyền đó được xác nhận.
- Chính sách nào quyết định thứ tự khi có cạnh tranh.
- Ranh giới giữa giữ chỗ, đăng ký chính thức và danh sách chờ.
- Cách phục hồi khi người học không nhận được phản hồi hoặc một bước xử lý gặp lỗi.

Đây không chỉ là chuyện “khóa dữ liệu”. Một cơ chế kỹ thuật có thể ngăn vượt sĩ số nhưng vẫn không đúng nghiệp vụ nếu bỏ qua nhóm ưu tiên, điều kiện tiên quyết hoặc quy định dành suất theo khóa.

> Toàn bộ mã trường, phiên bản chính sách và số liệu trong bài là tình huống giả định để học phân tích. Không coi chúng là quy định chung của các trường.

## 2. Phân biệt các đối tượng trước khi tính suất

| Đối tượng | Ý nghĩa trong bài toán | Ví dụ giả định |
|---|---|---|
| Học phần | Đơn vị nội dung trong chương trình đào tạo; không tự mang một số suất đăng ký dùng chung | HP-CSDL, Cơ sở dữ liệu, 3 tín chỉ |
| Lớp học phần | Một đợt tổ chức giảng dạy học phần với lịch, giảng viên và sức chứa xác định | CSDL-26B-02, tối đa 40 người |
| Kỳ học | Khoảng đào tạo và đăng ký mà lớp học phần thuộc về | Kỳ HK-26B |
| Lần đăng ký | Bản ghi một sinh viên đăng ký một lớp học phần theo một lần xử lý nghiệp vụ | DK-A-081 |
| Yêu cầu đăng ký | Một lần người dùng gửi thao tác; gửi lại cùng yêu cầu không nhất thiết tạo thêm lần đăng ký | YC-A-01 và lần gửi lại YC-A-01 |
| Lần học | Việc học học phần của sinh viên theo một lần đăng ký được chấp nhận; có thể là học lần đầu hoặc học lại | Lần học thứ hai của HP-CSDL |
| Lần thi | Một sự kiện dự thi/đánh giá gắn với quy định và lần học liên quan | Thi cuối kỳ lần 1 |
| Mục chờ | Quyền được xét nhận suất khi có chỗ, chưa phải đăng ký chính thức | CHO-B-009 |

Một học phần có thể được mở thành nhiều lớp học phần trong cùng kỳ. “HP-CSDL còn một suất” là diễn đạt thiếu nếu chưa xác định đang nói đến lớp nào và nhóm chỉ tiêu nào. Sinh viên B có thể không nhận được suất lớp CSDL-26B-02 nhưng vẫn còn lựa chọn ở lớp khác.

Một lần thi bổ sung không tự tiêu thụ một suất của lớp học phần đang mở. Ngược lại, học lại bằng cách đăng ký lớp học phần mới thường đi qua luồng xét suất của lớp đó, theo chính sách cụ thể. Không dùng số lần thi để suy ra số lần đăng ký đang chiếm chỗ.

## 3. Tình huống xuyên suốt và phạm vi chính sách

### 3.1. Hồ sơ áp dụng

Cơ sở đào tạo giả định **Trường Đại học An Minh**, mã **AMU**, áp dụng:

| Hồ sơ | Phiên bản và phạm vi giả định |
|---|---|
| Quy chế đăng ký | AMU-DKHP v2.1, áp dụng kỳ HK-26B, múi giờ Asia/Ho_Chi_Minh |
| Chương trình áp dụng cho sinh viên A và B | CNTT-K25 v1.2, áp dụng khóa K25 |
| Lớp học phần tranh suất | CSDL-26B-02, học phần HP-CSDL, kỳ HK-26B |
| Sức chứa phê duyệt | 40 sinh viên |
| Trạng thái ban đầu | 39 đăng ký chính thức; 0 giữ chỗ có hiệu lực; không có người chờ |
| Phân bổ suất | 40 suất chung, không chia chỉ tiêu riêng theo khoa hoặc khóa |
| Tiên quyết trong CNTT-K25 v1.2 | Đã đạt HP-LTCB, hoặc có công nhận tín chỉ tương đương đang có hiệu lực |
| Lịch lớp | Thứ ba, tiết 1–3, các tuần 1–15 của HK-26B |
| Trạng thái A và B | Đang học, được mở quyền đăng ký, đủ điều kiện tài chính theo chính sách của kỳ |

AMU-DKHP v2.1 quy định riêng cho tình huống này:

1. Trong cửa sổ đăng ký, yêu cầu đủ điều kiện được hệ thống tiếp nhận hợp lệ trước được xét trước.
2. Thứ tự tiếp nhận được ghi bằng số thứ tự do hệ thống đăng ký cấp. Thời gian trên máy sinh viên, thời điểm tải trang và thời điểm bấm nút không quyết định thứ tự.
3. Kết quả cấp suất chỉ có hiệu lực khi đăng ký chính thức được xác lập cùng việc ghi nhận chiếm suất.
4. Không giữ suất trong lúc chỉ mở trang, nhập lựa chọn hay chờ hệ thống kiểm tra.
5. Khi lớp đầy, chỉ vào danh sách chờ nếu sinh viên đã chọn đồng ý; không tự ý chuyển họ sang một lớp khác.
6. Danh sách chờ dùng cơ chế tự động xét đăng ký khi có chỗ, không dùng giữ suất chờ xác nhận. Mỗi lần xét lại phải kiểm tra điều kiện hiện hành.
7. Không có bước chờ thanh toán sau đăng ký trong ví dụ này. Điều kiện tài chính được kiểm tra trước khi chốt đăng ký.
8. Hủy đăng ký trong giai đoạn được phép sẽ giải phóng suất; người chờ hợp lệ được xét trước yêu cầu mới.

Đây là lựa chọn chính sách giả định, không phải cách bắt buộc cho mọi cơ sở. Nếu một trường dùng bốc thăm, chia lượt theo nhóm ưu tiên, giữ chỗ có thời hạn hoặc yêu cầu thanh toán, phải mô tả lại luồng và tiêu chí nghiệm thu tương ứng.

### 3.2. Điều kiện của hai sinh viên

- **SV-A** và **SV-B** thuộc khóa K25, cùng theo CNTT-K25 v1.2.
- Cả hai đã đạt HP-LTCB và không có đăng ký khác trùng lịch.
- Sau khi cộng 3 tín chỉ HP-CSDL, cả hai vẫn trong giới hạn tín chỉ của AMU-DKHP v2.1.
- Chưa ai có đăng ký còn hiệu lực cho HP-CSDL trong kỳ HK-26B.
- Cả hai đồng ý vào danh sách chờ nếu hết suất.

A có số tiếp nhận **1201**, B có số **1202**. Nếu các điều kiện trên còn đúng tại lúc chốt, A nhận suất thứ 40; B vào danh sách chờ. Đây là kết quả theo thứ tự tiếp nhận được chính sách lựa chọn, không phải vì A thấy trang sớm hơn hoặc gửi từ mạng nhanh hơn.

## 4. Định nghĩa “còn một suất” bằng quy tắc có thể kiểm chứng

Với lớp học phần trong ví dụ:

```text
Suất trống có thể phân bổ
  = Sức chứa đang có hiệu lực
  - Số đăng ký chính thức đang chiếm suất
  - Số giữ chỗ đang có hiệu lực
```

Do AMU-DKHP v2.1 không sử dụng giữ chỗ trong luồng này:

```text
Trước cạnh tranh: 40 - 39 - 0 = 1
Sau khi A đăng ký: 40 - 40 - 0 = 0
Sau khi B vào chờ: 40 - 40 - 0 = 0
```

Danh sách chờ không chiếm suất. Một yêu cầu “đang xử lý” cũng không được tự động tính là đăng ký chính thức nếu chính sách chưa định nghĩa đó là giữ chỗ.

### 4.1. Các bất biến nghiệp vụ

Bất biến là điều phải luôn đúng sau mỗi giao dịch đã hoàn tất:

| Mã | Bất biến | Cách quan sát từ nghiệp vụ |
|---|---|---|
| INV-01 | Số đăng ký chiếm suất cộng giữ chỗ hiệu lực không vượt sức chứa có hiệu lực | Đối chiếu lớp, đăng ký, giữ chỗ và phiên bản chỉ tiêu |
| INV-02 | Mỗi sinh viên chỉ có tối đa một đăng ký còn hiệu lực cho cùng học phần trong kỳ, theo AMU-DKHP v2.1 | Không tồn tại hai lớp cùng chiếm chỗ cho một học phần của cùng sinh viên |
| INV-03 | Không có thông báo thành công cuối cùng nếu chưa có đăng ký chính thức tương ứng | Mỗi thông báo thành công tra được mã đăng ký |
| INV-04 | Gửi lại cùng một yêu cầu không chiếm thêm suất hoặc tạo thêm mục chờ | Một mã yêu cầu có một kết quả nghiệp vụ được xác định |
| INV-05 | Mục chờ không được đồng thời tồn tại như một đăng ký chờ xét cho chính lớp đã đăng ký thành công | Khi nâng từ chờ, mục chờ chuyển trạng thái, không còn tiếp tục tranh suất |
| INV-06 | Mỗi quyết định lưu được cơ sở đào tạo, kỳ học, chương trình áp dụng và chính sách được dùng | Có căn cứ giải thích việc chấp nhận hoặc từ chối |

INV-02 là quy định giả định của AMU. Có cơ sở cho phép học các thành phần song song hoặc có mô hình lớp ghép đặc biệt; không áp nguyên ràng buộc này mà chưa xác minh.

### 4.2. Bốn cách hiểu dễ gây sai

- **Đếm số người trong danh sách hiển thị:** danh sách có thể chưa cập nhật hoặc đã ẩn người rút học; không đủ làm nguồn quyết định cấp suất.
- **Coi học phí đã thu là bằng chứng còn chỗ:** giao dịch tài chính và quyền tham gia lớp là hai đối tượng khác nhau.
- **Coi một người hủy là chỗ luôn sẵn sàng cho người mới:** suất có thể phải ưu tiên cho danh sách chờ.
- **Cho cán bộ bấm “bỏ qua hết lớp”:** nếu chỉ tiêu không đổi mà vẫn thêm người, bất biến về sức chứa bị phá vỡ. Cần quy trình điều chỉnh chỉ tiêu hoặc quyết định ngoại lệ có phạm vi rõ, không một nút bỏ qua chung chung.

## 5. Tách quyền hợp lệ khỏi quyền nhận suất

Một sinh viên có thể đủ điều kiện học phần nhưng không nhận được suất. Hai nhóm kiểm tra này không thay thế nhau.

### 5.1. Điều kiện hợp lệ

Tại thời điểm chốt đăng ký cần đánh giá ít nhất các dữ kiện mà AMU-DKHP v2.1 quy định:

1. Cửa sổ đăng ký còn mở và lớp được phép nhận thêm người.
2. Chương trình đúng với khóa sinh viên cho phép học HP-CSDL trong trường hợp này.
3. Điều kiện tiên quyết được thỏa mãn theo CNTT-K25 v1.2.
4. Không có đăng ký hiệu lực trùng học phần trong kỳ.
5. Không trùng lịch với các lớp đang đăng ký, xét cả ngày, tiết và tuần học.
6. Tổng số tín chỉ sau đăng ký không vượt giới hạn áp dụng cho sinh viên.
7. Không có khóa quyền đăng ký, hạn chế học vụ hoặc hạn chế tài chính đang có hiệu lực theo chính sách của kỳ.
8. Nếu là học lại, sinh viên thuộc trường hợp được phép học lại và đúng nhóm xét suất mà chính sách cho phép.

Không lấy chương trình mới nhất của khoa để kiểm tra tất cả sinh viên. Nếu một sinh viên K24 theo CNTT-K24 v3.0 cùng đăng ký lớp, phải dùng chương trình áp dụng cho K24, dù lớp được mở trong kỳ HK-26B.

Điểm tiên quyết đang có đề nghị phúc khảo không đồng nghĩa đã được sửa thành đạt. Ngược lại, quyết định công nhận tín chỉ đã có hiệu lực có thể thỏa điều kiện tương đương mà không cần sinh viên học lại HP-LTCB. Phải phân biệt “đang đề nghị”, “đã phê duyệt” và “đã có hiệu lực”.

### 5.2. Quyền nhận suất

Sau khi đủ điều kiện, sinh viên vẫn phải được xét theo:

- Chỉ tiêu còn có thể cấp cho nhóm của họ.
- Thứ tự tiếp nhận hoặc cơ chế lựa chọn đã công bố.
- Người chờ đang có quyền ưu tiên.
- Trạng thái phân bổ của yêu cầu cạnh tranh khác.

Trong ví dụ, A và B đều hợp lệ nhưng chỉ A được cấp chỗ. Mã kết quả của B phải phản ánh hết suất hoặc vào chờ, không được báo sai là “không đạt tiên quyết”.

## 6. Vì sao kiểm tra rồi mới tăng sĩ số có thể cấp trùng?

Luồng lỗi có thể được mô tả không cần biết hệ thống dùng công nghệ nào:

| Bước | Yêu cầu A | Yêu cầu B | Số đăng ký thực tế |
|---|---|---|---:|
| 1 | Đọc thấy 39/40 | Chưa đọc | 39 |
| 2 | Chờ xử lý tiếp | Đọc thấy 39/40 | 39 |
| 3 | Kết luận còn suất | Kết luận còn suất | 39 |
| 4 | Ghi đăng ký A | Chờ ghi | 40 |
| 5 | Đã báo thành công | Ghi đăng ký B và báo thành công | 41 |

Cả hai lần kiểm tra riêng lẻ đều nhìn thấy dữ liệu hợp lệ tại lúc đọc. Sai sót nằm ở việc kết quả đọc cũ được dùng như cam kết rằng suất vẫn còn khi ghi.

Một biến đếm lưu “40” cũng chưa chứng minh hệ thống đúng: nếu hai lần cập nhật đè nhau, danh sách có thể có 41 người nhưng biến đếm vẫn là 40. Cần đối chiếu số liệu có cùng định nghĩa và cùng trạng thái nghiệp vụ.

### 6.1. Yêu cầu về tính nguyên tử

Phát biểu nghiệp vụ cần giao cho đội thiết kế là:

> Việc xác nhận điều kiện quyết định cấp suất, tạo đăng ký còn hiệu lực và ghi nhận chiếm suất phải có một kết quả thống nhất. Hoặc đăng ký được chốt cùng suất của nó, hoặc không phần nào được coi là đã hoàn tất.

“Tính nguyên tử” ở đây nghĩa là không để tồn tại kết quả cuối cùng nửa vời như có đăng ký nhưng không tính suất, hoặc trừ suất nhưng không tìm được đăng ký. Cơ chế thực hiện có thể khác nhau; bài học không bắt buộc một loại cơ sở dữ liệu hay kiểu khóa.

### 6.2. Không gộp ba yêu cầu thành một

| Yêu cầu | Giải quyết việc gì? | Không tự bảo đảm việc gì? |
|---|---|---|
| Cấp suất không vượt chỉ tiêu | Hai giao dịch không thể cùng nhận suất cuối | Không tự chứng minh ai được ưu tiên |
| Tuân thủ thứ tự tiếp nhận | Người đến trước theo chính sách được xét trước | Không tự ngăn xử lý trùng khi gửi lại |
| Xử lý lặp an toàn | Cùng yêu cầu chỉ tạo một kết quả | Không ngăn hai sinh viên khác nhau cùng tranh chỗ |

Nếu chỉ để giao dịch nào ghi được trước thì thắng, kết quả có thể không tuân thứ tự 1201 trước 1202. Muốn công bố “tiếp nhận trước, xét trước”, cần bảo đảm khâu xét giữ đúng thứ tự hoặc giải thích rõ cơ chế lựa chọn khác trước khi vận hành.

## 7. Luồng chuẩn cho hai yêu cầu cạnh tranh

### 7.1. Các bước và điểm quyết định

1. **Tiếp nhận yêu cầu:** lưu sinh viên, lớp học phần, kỳ học, mã yêu cầu và lựa chọn vào chờ. Xác định yêu cầu mới hay gửi lại.
2. **Cấp thứ tự:** cấp số tiếp nhận theo chính sách AMU-DKHP v2.1. Việc chỉ được cấp số không bảo đảm còn chỗ.
3. **Kiểm tra sơ bộ:** phản hồi sớm các lỗi rõ ràng; số suất trên giao diện chỉ có tính tham khảo.
4. **Đến lượt xét:** kiểm tra điều kiện quyết định trên dữ liệu có hiệu lực. Không giữ độc quyền suất trong thời gian người dùng còn suy nghĩ.
5. **Chốt kết quả thống nhất:** nếu hợp lệ và còn suất được quyền nhận, tạo đăng ký chính thức cùng việc chiếm suất. Nếu hết suất, xử lý lựa chọn vào chờ.
6. **Lưu căn cứ quyết định:** ghi mã kết quả, thứ tự, chính sách, chương trình áp dụng và tham chiếu dữ liệu quyết định.
7. **Trả kết quả:** phản hồi mã đăng ký hoặc mã mục chờ; cho phép tra cứu nếu mất phản hồi.
8. **Cập nhật thông tin phụ:** cập nhật số chỗ hiển thị và gửi thông báo. Chậm thông báo không biến giao dịch thành thất bại.

Trong ví dụ không giữ chỗ, “đang kiểm tra” không cho sinh viên quyền tham gia lớp. Chỉ khi hoàn tất bước chốt mới có đăng ký chính thức.

### 7.2. Kết quả tình huống cơ sở

| Người | Yêu cầu | Thứ tự | Kết quả | Số người chính thức sau xử lý |
|---|---|---:|---|---:|
| A | YC-A-01 | 1201 | REGISTERED, mã DK-A-081 | 40 |
| B | YC-B-01 | 1202 | WAITLISTED, mã CHO-B-009 | 40 |

Nếu A không hợp lệ tại lúc xét, A nhận kết quả từ chối có lý do; A không chiếm suất. B được xét tiếp và có thể nhận suất thứ 40. Không được giữ chỗ vô thời hạn chỉ vì một yêu cầu đứng trước đang thiếu điều kiện.

Lỗi tạm thời khi xử lý A không tương đương A bị từ chối nghiệp vụ. Chính sách vận hành phải định nghĩa thời hạn xử lý, cách thử lại và điều kiện đóng yêu cầu để không bỏ qua A tùy tiện hoặc làm cả hàng đợi đứng mãi.

### 7.3. Mô hình trạng thái tối thiểu

```mermaid
stateDiagram-v2
    [*] --> TiepNhan
    TiepNhan --> DangXet
    DangXet --> DaDangKy: Hop le va con suat
    DangXet --> TuChoi: Khong du dieu kien
    DangXet --> Cho: Het suat va da dong y cho
    DangXet --> HetSuat: Het suat va khong dong y cho
    Cho --> DangXet: Co suat va den luot
    Cho --> RoiHangCho: Sinh vien rut hoac het han hang cho
    DaDangKy --> DaHuy: Huy hop le
```

“Chưa xác định được kết quả do lỗi kết nối” là trạng thái của việc tra cứu/phản hồi, không phải bằng chứng rằng đăng ký chính thức đã bị hủy. Có thể cần trạng thái vận hành riêng, nhưng không được dùng nó để tạo thêm lần đăng ký.

## 8. Dữ liệu thay đổi trong lúc xét

Kiểm tra ở đầu luồng chưa đủ nếu dữ kiện có thể thay đổi trước lúc chốt.

| Thay đổi cạnh tranh | Rủi ro | Kết quả cần bảo đảm |
|---|---|---|
| A đăng ký một lớp khác có cùng lịch trong lúc yêu cầu HP-CSDL đang xử lý | Hai lớp đều thấy lịch cũ không trùng | Không chốt cả hai đăng ký tạo ra trùng lịch bị cấm |
| A thêm học phần khác làm chạm giới hạn tín chỉ | Mỗi yêu cầu riêng lẻ đều dưới trần | Tổng tín chỉ sau các giao dịch vẫn đúng chính sách |
| Điểm tiên quyết được sửa sau phúc khảo | Dùng điểm cũ để quyết định sai | Dùng kết quả đã có hiệu lực tại thời điểm quyết định theo chính sách |
| Quyết định công nhận tín chỉ vừa có hiệu lực | Từ chối nhầm người đã đủ tiên quyết | Kiểm tra được căn cứ tương đương có hiệu lực |
| Cán bộ thay đổi chỉ tiêu lớp | Cấp suất theo chỉ tiêu đã hết hiệu lực | Quyết định tham chiếu phiên bản chỉ tiêu phù hợp |
| Sinh viên rút khỏi lớp khác | Từ chối nhầm vì lịch hoặc trần tín chỉ cũ | Phân biệt dữ liệu đã chốt với dữ liệu chưa cập nhật trên màn hình |

Không chỉ có cạnh tranh ở cấp lớp học phần. Cần giữ đúng ràng buộc ở cấp sinh viên, vì A có thể đồng thời thao tác trên nhiều tab hoặc nhiều thiết bị. Khóa riêng số suất lớp mà bỏ qua lịch và tín chỉ của sinh viên vẫn có thể tạo kết quả sai.

Nếu chính sách thay đổi giữa đợt đăng ký, cơ sở phải nêu rõ thời điểm hiệu lực và cách xử lý yêu cầu đã tiếp nhận nhưng chưa chốt. Không tự chọn “bản mới nhất” cho một số yêu cầu và bản cũ cho số khác mà không có căn cứ.

## 9. Gửi lại, mất phản hồi và hủy đăng ký

### 9.1. A không nhận được phản hồi thành công

Giả sử DK-A-081 đã được chốt, nhưng mạng ngắt trước khi A nhìn thấy kết quả. A bấm lại.

- Với cùng mã YC-A-01, hệ thống trả lại kết quả DK-A-081, không trừ thêm suất.
- Nếu A tạo mã yêu cầu mới, vẫn phải kiểm tra đăng ký còn hiệu lực hiện có để tránh tạo thêm đăng ký cho HP-CSDL trong HK-26B.
- Nếu mã YC-A-01 được dùng lại với lớp học phần khác, phải báo xung đột nội dung yêu cầu, không trả nhầm thành công của lớp cũ.
- Nếu YC-A-01 còn đang xử lý, trả trạng thái có thể tra cứu; không giả định thất bại và mở một giao dịch cấp suất độc lập.

Giao diện nên có “Kiểm tra kết quả đăng ký” thay vì chỉ khuyên bấm liên tục. Nội dung hiển thị “hết thời gian chờ phản hồi” phải khác “đăng ký bị từ chối”.

### 9.2. Gửi lại kết quả đã vào chờ

B gửi lại YC-B-01 phải nhận cùng mục CHO-B-009. Không tạo thêm mục chờ, không đẩy B xuống cuối hàng và không nâng B lên đầu hàng.

Việc rời hàng chờ rồi đăng ký lại là hành vi nghiệp vụ khác. AMU phải nêu rõ có giữ thứ tự cũ hay cấp thứ tự mới. Trong ví dụ, rút khỏi hàng chờ kết thúc quyền chờ cũ; vào chờ lại được cấp thứ tự mới.

### 9.3. Hủy và giải phóng suất

Nếu A hủy hợp lệ:

1. DK-A-081 chuyển sang trạng thái không còn chiếm suất.
2. Suất được giải phóng đúng một lần, kể cả khi yêu cầu hủy bị gửi lại.
3. Do B đã chờ, yêu cầu mới C không được chen vào trước B theo AMU-DKHP v2.1.
4. B được kiểm tra lại điều kiện trước khi nhận suất.
5. Nếu B hợp lệ, đăng ký của B được chốt và CHO-B-009 chuyển thành đã được đăng ký; lớp trở về 40 người.

Không xóa lịch sử DK-A-081 để làm cho phép đếm “trông đúng”. Lịch sử hủy cần thiết khi giải quyết phản ánh về suất, học phí hoặc quyền tham gia lớp.

## 10. Danh sách chờ không phải lời hứa chắc chắn có chỗ

AMU-DKHP v2.1 quy định tự động xét đăng ký khi có suất và sinh viên đã đồng ý cơ chế này lúc vào chờ.

Tại thời điểm có chỗ, cần kiểm tra lại:

- B còn muốn chờ và mục chờ còn hiệu lực.
- Chưa hết hạn cho phép tự động đăng ký từ hàng chờ.
- B vẫn đúng đối tượng của lớp và chương trình áp dụng.
- B chưa nhận một lớp HP-CSDL khác hoặc phát sinh lịch trùng.
- Giới hạn tín chỉ, tiên quyết và các khóa quyền hiện hành vẫn thỏa mãn.

Trong ví dụ, nếu B đã đăng ký lớp khác trùng lịch, lần xét B thất bại với lý do rõ ràng. Theo lựa chọn giả định của AMU-DKHP v2.1, mục chờ của B kết thúc ở trạng thái không đủ điều kiện và hệ thống xét người tiếp theo. Nếu B muốn chờ lại sau khi giải quyết xung đột, phải gửi yêu cầu mới. Cơ sở khác có thể cho tạm bỏ qua và giữ thứ tự, nhưng phải định nghĩa điều đó trước.

### 10.1. Nếu trường dùng giữ suất có thời hạn

Đây là nhánh khác, không được trộn vào phép tính của tình huống cơ sở. Ví dụ trường có thể mời B nhận suất trong một thời hạn cụ thể. Khi đó phải bổ sung:

- Giữ chỗ bắt đầu và hết hiệu lực theo đồng hồ có thẩm quyền nào.
- Giữ chỗ có tiêu thụ chỉ tiêu hay không; nếu có thì phải được tính trong bất biến sức chứa.
- Có được gia hạn không và ai có quyền gia hạn.
- Xác nhận đúng lúc hết hạn được phân xử theo mốc nào.
- Hết hạn hoặc từ chối thì suất được giải phóng một lần và mời người kế tiếp.
- Thanh toán thành công sau hết hạn được xử lý thế nào, có hoàn tiền hay không.
- Kết quả thông báo mời chậm có ảnh hưởng thời hạn không.

Không tự thêm thời hạn “10 phút” hoặc “24 giờ” nếu cơ sở chưa ban hành. Giữ chỗ không có hạn kết thúc rõ ràng có thể khiến suất trống bị treo trong khi nhiều sinh viên còn nhu cầu.

## 11. Các biến thể làm “suất cuối” phức tạp hơn

### 11.1. Suất dành riêng theo nhóm

Lớp còn một suất tổng nhưng suất đó có thể dành cho một khóa hoặc ngành cụ thể. Khi đó cần đồng thời xét:

- Trần chung của lớp.
- Hạn mức còn lại của nhóm người đăng ký.
- Quy tắc chuyển suất dư sang nhóm khác và thời điểm được chuyển.

Một sinh viên thấy lớp chưa đủ sĩ số vẫn có thể không được nhận vì phần suất họ được phép dùng đã hết. Thông báo phải giải thích đúng lý do, không sửa biến đếm chung để “lách” hạn mức.

### 11.2. Lý thuyết gắn với nhóm thực hành

Nếu đăng ký HP-CSDL phải đồng thời chọn lớp lý thuyết và nhóm thực hành, một suất lý thuyết chưa đủ bảo đảm đăng ký thành công. Cần kiểm tra cả hai tài nguyên và lịch của tổ hợp.

Quy tắc cần nêu rõ: toàn bộ tổ hợp được xác nhận hoặc không thành phần nào thành đăng ký chính thức. Không để A giữ suất lý thuyết sau khi nhận kết quả “nhóm thực hành đã đầy” mà không biết mình đang có quyền gì.

Nếu cơ sở cho phép chờ riêng từng thành phần, đó là chính sách khác và cần mô hình trạng thái riêng.

### 11.3. Đổi lớp trong cùng học phần

A đang có lớp CSDL-26B-01 và muốn đổi sang CSDL-26B-02 còn một suất.

- Nếu đổi lớp thất bại, cần giữ nguyên đăng ký cũ, trừ khi người học đã chủ động chấp nhận cách xử lý khác.
- Nếu đổi thành công, giải phóng suất lớp cũ và chiếm suất lớp mới như một kết quả nghiệp vụ thống nhất.
- Không buộc sinh viên hủy lớp cũ trước chỉ để vượt qua ràng buộc “đã đăng ký học phần”, rồi khiến họ mất cả hai lớp.
- Cần định nghĩa thứ tự xét yêu cầu đổi lớp so với yêu cầu đăng ký mới; không tự ưu tiên một trong hai.

### 11.4. Học lại, cải thiện điểm và ngoại lệ

Học lại hoặc cải thiện điểm có thể có nhóm ưu tiên riêng, hạn chế số lần hoặc cách thu phí khác. Những yếu tố đó phải đến từ phiên bản chính sách của cơ sở và chương trình của khóa.

Cán bộ phê duyệt ngoại lệ tiên quyết không đồng nghĩa phê duyệt vượt chỉ tiêu. Ngoại lệ phải chỉ rõ loại điều kiện được miễn, người duyệt, thời hạn và sinh viên/lớp được áp dụng. Nếu muốn tăng sức chứa, cần quyết định chỉ tiêu mới hợp lệ thay vì âm thầm thêm người thứ 41.

## 12. Thông tin phản hồi và bằng chứng giải quyết khiếu nại

### 12.1. Thông điệp cho sinh viên

| Kết quả | Thông tin tối thiểu nên trả |
|---|---|
| Đăng ký thành công | Mã đăng ký, học phần, lớp học phần, kỳ học, trạng thái chính thức |
| Vào danh sách chờ | Mã mục chờ, lớp đang chờ, cơ chế xét khi có chỗ, thời hạn chờ nếu có |
| Hết suất và không vào chờ | Không có đăng ký mới; lựa chọn được phép như vào chờ hoặc chọn lớp khác |
| Không đủ điều kiện | Điều kiện cụ thể không thỏa và căn cứ đủ để người học biết cần xử lý gì |
| Đang xử lý hoặc chưa nhận được kết quả | Mã tra cứu; không khẳng định thành công hay thất bại khi chưa xác định |
| Gửi lại yêu cầu đã hoàn tất | Kết quả gốc và mã đăng ký/mục chờ tương ứng |

Không cần và không nên tiết lộ tên hoặc hồ sơ học vụ của người nhận suất cuối. B có thể được biết yêu cầu của mình được xét theo quy tắc nào mà không xem dữ liệu riêng của A.

### 12.2. Dấu vết nghiệp vụ

Để trả lời câu hỏi “Tôi bấm trước, vì sao lại hết suất?”, cần có:

- Mã yêu cầu, sinh viên, lớp học phần, kỳ và số thứ tự tiếp nhận.
- Các mốc tiếp nhận, bắt đầu xét và chốt kết quả, ghi rõ múi giờ.
- Phiên bản AMU-DKHP, chương trình áp dụng theo khóa và chỉ tiêu lớp.
- Kết quả kiểm tra các điều kiện quyết định; tham chiếu bằng chứng như kết quả học phần hoặc quyết định công nhận tín chỉ có hiệu lực.
- Đăng ký/mục chờ tạo ra, lý do không cấp suất, các lần gửi lại và lịch sử hủy.
- Hành động ngoại lệ, người có thẩm quyền phê duyệt và phạm vi ngoại lệ.

Số thứ tự tiếp nhận là căn cứ chính của chính sách trong ví dụ. Thời điểm ghi log với độ chính xác thấp không được dùng để thay thế số thứ tự khi hai yêu cầu có cùng giây.

Thu thập đủ bằng chứng không có nghĩa chép toàn bộ bảng điểm vào mọi bản ghi. Chỉ lưu dữ liệu cần thiết, tham chiếu và phân quyền theo quy định của cơ sở.

## Sản phẩm mẫu: đặc tả xử lý suất cuối

**Bối cảnh và đầu vào:** AMU mở lớp CSDL-26B-02 trong HK-26B, sức chứa 40, đang có 39 đăng ký chính thức và không có giữ chỗ hay mục chờ. A và B đủ điều kiện theo CNTT-K25 v1.2, cùng đồng ý chờ; YC-A-01 mang số 1201, YC-B-01 mang số 1202. AMU-DKHP v2.1 chọn tiếp nhận trước, xét trước và tự động xét người chờ hợp lệ khi có chỗ.

**Đầu ra đặc tả:** Bộ 12 tiêu chí nghiệm thu, kịch bản Given–When–Then và hồ sơ kết quả đầu-cuối dưới đây là sản phẩm bàn giao nghiệp vụ. Chúng áp dụng đúng AMU-DKHP v2.1 và CNTT-K25 v1.2 đã mô tả, không phải bộ luật chung cho mọi trường.

| Mã | Tiền đề và hành động | Kết quả bắt buộc |
|---|---|---|
| AC-01 | Lớp 39/40, A số 1201 và B số 1202 đều hợp lệ, đồng ý chờ; xử lý cạnh tranh | A có một đăng ký chính thức; B có một mục chờ; tổng chiếm suất là 40 |
| AC-02 | Đảo thứ tự tiếp nhận: B trước A; các điều kiện khác giữ nguyên | B nhận suất, A chờ; không thiên vị mã sinh viên |
| AC-03 | A đến trước nhưng chưa đạt tiên quyết có hiệu lực | A bị từ chối đúng lý do và không chiếm suất; B hợp lệ nhận suất |
| AC-04 | Đăng ký của A đã chốt nhưng phản hồi bị mất; gửi lại YC-A-01 nhiều lần | Luôn trả DK-A-081; chỉ một suất bị chiếm |
| AC-05 | B đã vào chờ rồi gửi lại YC-B-01 | Chỉ một mục CHO-B-009; thứ tự không đổi |
| AC-06 | A hủy hợp lệ hai lần do gửi lại cùng yêu cầu; B đang chờ và còn hợp lệ | Suất chỉ giải phóng một lần; B được xét trước yêu cầu mới |
| AC-07 | B đang chờ nhưng phát sinh lịch trùng trước lúc có chỗ | Không tự động đăng ký B; ghi kết quả không đủ điều kiện theo chính sách; xét tiếp hàng chờ |
| AC-08 | A đồng thời đăng ký một lớp khác trùng lịch | Không có kết quả cuối cùng gồm cả hai đăng ký trùng lịch bị cấm |
| AC-09 | Một sinh viên K24 dùng chương trình có điều kiện tiên quyết khác K25 | Kiểm tra đúng chương trình áp dụng cho K24, không dùng CNTT-K25 v1.2 vì cùng lớp |
| AC-10 | Lỗi giữa các bước trước khi kết quả cấp suất được chốt | Không có đăng ký cuối cùng thiếu suất hoặc suất bị trừ mà không có chủ thể hợp lệ |
| AC-11 | Đăng ký đã chốt, chỉ bước gửi thông báo thất bại | Đăng ký vẫn còn hiệu lực; tra cứu thấy kết quả gốc; không tự hủy để bù lỗi thông báo |
| AC-12 | A đổi lớp để tranh suất cuối, lớp đích hết chỗ trước khi chốt đổi | Không mất đăng ký lớp cũ và không chiếm suất lớp đích |

Với AC-01, chỉ chạy hai lượt lần lượt A rồi B chưa đủ kiểm chứng cạnh tranh. Cần tạo điều kiện hai yêu cầu cùng đang xử lý và kiểm tra kết quả sau khi tất cả hoàn tất. Tiêu chí quan sát vẫn là kết quả nghiệp vụ, không phải bắt buộc một cơ chế khóa cụ thể.

### Ví dụ Given–When–Then

```gherkin
Scenario: Hai sinh vien hop le tranh suat cuoi
  Given CSDL-26B-02 thuoc HK-26B co suc chua 40 va 39 dang ky hieu luc
    And AMU-DKHP v2.1 ap dung cho dot dang ky
    And A va B theo CNTT-K25 v1.2 va deu du dieu kien
    And A va B da dong y vao danh sach cho
  When YC-A-01 co so tiep nhan 1201 va YC-B-01 co so 1202 duoc xu ly canh tranh
  Then A co dung mot dang ky chinh thuc
    And B co dung mot muc cho, khong co dang ky chinh thuc moi
    And lop co dung 40 dang ky chiem suat
    And ket qua truy vet duoc ve chinh sach va chuong trinh da dung
```

### Kết quả đầu-cuối và phân tích thiết kế

| Mốc xử lý trong cùng kịch bản | Hồ sơ đầu ra hoàn chỉnh | Kiểm chứng suất |
|---|---|---|
| Tiếp nhận và xét hai yêu cầu cạnh tranh | YC-A-01 gắn số 1201; YC-B-01 gắn số 1202; cả hai lưu lựa chọn chờ và căn cứ đủ điều kiện | Chưa tạo giữ chỗ chỉ vì đã tiếp nhận |
| Chốt A rồi xét B | YC-A-01 → REGISTERED / DK-A-081; YC-B-01 → WAITLISTED / CHO-B-009; mỗi kết quả gắn lớp, kỳ, cơ sở, chương trình và chính sách áp dụng | 40 chính thức, 0 giữ chỗ; mục chờ không trừ suất |
| Ngoại lệ: phản hồi cho A bị mất và A gửi lại YC-A-01 | Tra cứu trả đúng DK-A-081; không tạo đăng ký mới; phản hồi cho B vẫn là CHO-B-009 | Vẫn 40 chính thức; kết quả gốc không bị đảo do lỗi mạng |
| Sau đó A hủy hợp lệ, B vẫn đủ điều kiện và đợt xét chờ còn mở | DK-A-081 chuyển đã hủy; lưu yêu cầu hủy và căn cứ; xét B trước người mới; tạo một đăng ký chính thức cho B và chuyển CHO-B-009 thành đã được đăng ký | Tạm giảm 39 rồi trở về 40; hủy gửi lại không giải phóng thêm suất |

Ba quyết định thiết kế cần giải thích được:

1. **Tách thứ tự xét khỏi tốc độ ghi:** số tiếp nhận 1201/1202 là căn cứ do chính sách lựa chọn, vì việc ngăn vượt 40 không tự bảo đảm đúng người ưu tiên. Bằng chứng phải cho thấy A được xét trước B, không chỉ cho thấy một người thắng.
2. **Gắn yêu cầu với kết quả gốc:** giữ quan hệ YC-A-01 → DK-A-081 để mạng lỗi không biến thành đăng ký mới. Nếu cùng mã được gửi với lớp khác, trả xung đột nội dung thay vì tái sử dụng thành công cũ.
3. **Tách quyền chờ khỏi quyền học:** CHO-B-009 chưa phải đăng ký chính thức; khi có chỗ phải kiểm tra lại lịch, tiên quyết và giới hạn tín chỉ. Nếu B đã phát sinh trùng lịch, không tạo đăng ký cho B; kết thúc mục chờ theo chính sách và xét tiếp, không tự hủy lớp khác của B.

Đối soát cuối kịch bản phải khớp cả danh sách đăng ký lẫn số suất; chỉ nhìn biến đếm 40 hoặc thông báo đã gửi chưa đủ. Sinh viên chỉ nhận hồ sơ kết quả của mình, không được xem bảng điểm hay danh tính của người tranh suất khác.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| A và B đều đọc 39/40 rồi đều được báo thành công | Dùng ảnh chụp dữ liệu cũ như cam kết; có thể tạo 41 đăng ký dù biến đếm chỉ ghi 40 | Kiểm chứng điều kiện quyết định và chốt đăng ký cùng chiếm suất như một kết quả thống nhất; đối soát danh sách và sức chứa sau cạnh tranh |
| Chọn người ghi được trước rồi tuyên bố đã tuân thứ tự tiếp nhận | Không vượt sĩ số nhưng B số 1202 có thể thắng A số 1201, trái AMU-DKHP v2.1 | Ghi và bảo toàn số tiếp nhận trong khâu xét; đảo số A/B trong AC-02 để chứng minh kết quả đổi theo thứ tự, không theo mã sinh viên |
| Mất phản hồi nên tạo đăng ký mới hoặc yêu cầu sinh viên bấm lại với mã mới | Nhầm lỗi truyền phản hồi với từ chối nghiệp vụ; dễ chiếm suất lặp | Tra YC-A-01 và trả DK-A-081; nếu chưa có kết quả thì trả đang xử lý kèm mã tra cứu; vẫn kiểm tra trùng đăng ký khi xuất hiện mã yêu cầu mới |
| Cho hồ sơ công nhận tín chỉ đang chờ hoặc đề nghị phúc khảo mặc nhiên thỏa tiên quyết | Nhầm tiến trình giải quyết hồ sơ với kết quả đã hiệu lực, cấp suất cho người chưa đủ điều kiện | Đối chiếu chương trình của khóa và bằng chứng có hiệu lực tại lúc quyết định; từ chối đúng lý do nếu chưa đạt, không đổi thành lý do hết suất |
| A hủy là cấp ngay cho C, bỏ qua B đang chờ | Coi suất vừa giải phóng là suất tự do; vi phạm quyền ưu tiên chờ đã công bố | Xét B trước C, kiểm tra lại điều kiện; chỉ xét người tiếp theo sau khi đã xác định kết quả của B theo chính sách |
| Cộng mục chờ hoặc lần thi vào số người chiếm suất | Trộn các đối tượng học vụ khác nhau, báo đầy giả hoặc không giải phóng đúng | Chỉ đếm đăng ký chính thức chiếm suất và giữ chỗ hiệu lực theo chính sách; CHO-B-009 và một lần thi bổ sung không tự tiêu thụ suất CSDL-26B-02 |
| Buộc A hủy lớp cũ trước khi tranh suất lớp đích | Đổi lớp bị tách thành hai kết quả không được bảo vệ, A có thể mất cả hai lựa chọn | Nếu đổi thất bại giữ đăng ký cũ; nếu thành công xác lập lớp mới và giải phóng lớp cũ như một kết quả thống nhất, theo thứ tự xét đổi lớp được ban hành |

## Bài thực hành

### Đề bài

Giữ nguyên hồ sơ AMU-DKHP v2.1, CNTT-K25 v1.2 và lớp CSDL-26B-02. Xét **từng ca độc lập**, mỗi ca bắt đầu từ 39 đăng ký chính thức, không có giữ chỗ và không có người chờ, trừ khi ca nêu thêm.

1. **Bài 1 — Ca A, cơ bản:** A có số 1201, B có số 1202; cả hai hợp lệ và đồng ý chờ. A đã được chốt đăng ký nhưng mất phản hồi. A gửi lại cùng yêu cầu ba lần.
2. **Bài 2 — Ca B, điều kiện học vụ:** A có số 1201, B có số 1202. A chỉ có hồ sơ công nhận tín chỉ HP-LTCB đang chờ phê duyệt, chưa có kết quả đạt học phần và không có ngoại lệ. B đã đủ tiên quyết; các điều kiện khác của A và B giữ như tình huống cơ sở.
3. **Bài 3 — Ca C, xét lại người chờ:** A đã nhận suất, B đang chờ theo kết quả ca cơ sở. Trước khi A hủy, B đăng ký thành công một lớp khác trùng lịch CSDL-26B-02. Người C gửi yêu cầu mới ngay sau khi suất được giải phóng; C đủ điều kiện và không có người chờ nào khác. Đợt tự động xét chờ còn mở.
4. **Bài 4 — Ca D, tổng hợp đổi lớp:** A giữ lớp CSDL-26B-01. A gửi yêu cầu đổi sang lớp CSDL-26B-02; B gửi đăng ký mới. Trong ca này, quy định bổ sung cho phép yêu cầu đổi lớp cùng tham gia thứ tự xét với yêu cầu mới. B được tiếp nhận trước A và nhận suất cuối. A chưa chọn vào chờ cho yêu cầu đổi lớp. Thiết kế thêm hai tiêu chí nghiệm thu để bảo vệ đăng ký cũ của A và quyền ưu tiên của B.

Với mỗi ca, hãy xác định:

- Ai có đăng ký chính thức ở lớp đích và lớp có bao nhiêu người sau khi xử lý xong?
- Có mục chờ nào còn hiệu lực không?
- Dữ kiện và phiên bản chính sách nào quyết định kết quả?
- Bằng chứng nào cần giữ để giải thích cho sinh viên?

### Đáp án gợi ý

<details>
<summary>Xem đáp án 4 bài thực hành</summary>

**1. Ca A:** A có đúng một đăng ký ở lớp đích; B có một mục chờ; lớp có 40 người. Ba lần gửi lại không làm phát sinh thêm suất, thêm đăng ký hay thứ tự mới. Cần đối chiếu cùng YC-A-01 với kết quả gốc và mã đăng ký. AMU-DKHP v2.1 quyết định thứ tự; CNTT-K25 v1.2 cung cấp căn cứ tiên quyết; hồ sơ kết quả phải tham chiếu cả hai.

**2. Ca B:** Hồ sơ công nhận tín chỉ đang chờ chưa thỏa điều kiện tiên quyết của tình huống. A bị từ chối về tiên quyết và không chiếm suất; B nhận suất, lớp có 40 người, không có mục chờ hiệu lực. Không đưa A vào chờ với lý do “hết suất” để che đi việc A chưa đủ điều kiện. Nếu sau đó có quyết định công nhận hiệu lực, A gửi yêu cầu mới và được xét theo trạng thái lúc đó. Lưu căn cứ tiên quyết CNTT-K25 v1.2, trạng thái hồ sơ công nhận tại lúc xét, kết quả từ chối A và thứ tự xét B theo AMU-DKHP v2.1.

**3. Ca C:** Khi A hủy, số đăng ký chính thức tạm giảm còn 39. B được xét trước C nhưng không đủ điều kiện vì trùng lịch; mục chờ của B kết thúc theo AMU-DKHP v2.1. Vì C hợp lệ và không còn người chờ khác, C được nhận suất, lớp trở về 40; không còn mục chờ hiệu lực. B không tự động được bỏ lớp trùng lịch để nhận chỗ. Ca này cần lưu lịch đã có hiệu lực lúc xét B, kết quả hủy của A và thứ tự xét B trước C; tham chiếu AMU-DKHP v2.1 cùng chương trình CNTT-K25 v1.2 dùng khi kiểm tra lại điều kiện.

**4. Ca D:** B nhận suất ở CSDL-26B-02, lớp đích có 40 người. Yêu cầu đổi lớp của A thất bại do hết suất và đăng ký cũ tại CSDL-26B-01 vẫn còn hiệu lực. Trong dữ kiện đề, A chưa đồng ý chờ nên không có mục chờ mới. Nếu A đồng ý vào chờ theo điều kiện dành cho yêu cầu đổi lớp, cần tạo mục chờ đúng loại; nếu chưa có lựa chọn hoặc quy định cho phép, không tự tạo. Dữ kiện bổ sung về thứ tự xét đổi lớp phải được đưa vào hồ sơ chính sách, không chỉ ghi trong lời giải thích của nhân viên. Lưu đăng ký cũ của A, yêu cầu đổi lớp, thứ tự B trước A, kết quả hết suất và tham chiếu AMU-DKHP v2.1 cùng quy định bổ sung, CNTT-K25 v1.2. Hai tiêu chí mẫu: (a) Given A có đăng ký cũ hiệu lực, When yêu cầu đổi bị từ chối vì lớp đích đầy, Then đăng ký cũ không thay đổi và không có suất mới cho A; (b) Given quy định xét chung và B có số tiếp nhận trước A, When hai yêu cầu đủ điều kiện được xét cạnh tranh, Then B nhận suất cuối, không ưu tiên ngầm yêu cầu đổi của A.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “HP-CSDL còn một suất” chưa đủ để xác định quyền đăng ký của một sinh viên?
2. Ngăn lớp vượt 40 người có tự chứng minh người nhận suất đúng thứ tự tiếp nhận không? Vì sao?
3. Mục chờ và lần thi bổ sung khác lần đăng ký chiếm suất ở điểm nào?
4. Điều gì xảy ra nếu cùng YC-A-01 được gửi lại nhưng đổi sang một lớp học phần khác?
5. Vì sao không thể luôn lấy chương trình mới nhất của khoa để kiểm tra tiên quyết cho người tranh cùng một lớp?
6. Sau khi đăng ký đã chốt, gửi thông báo thất bại có cho phép tự hủy đăng ký không? Người học nên nhìn thấy gì?

<details>
<summary>Xem đáp án 6 câu hỏi tự kiểm tra</summary>

1. **Chưa xác định lớp, kỳ và nhóm chỉ tiêu:** một học phần có nhiều lớp với sức chứa và lịch khác nhau; còn suất tổng cũng chưa chắc còn suất cho nhóm của sinh viên. Phải xác định lớp học phần, kỳ, hạn mức được dùng và chính sách áp dụng.
2. **Không:** bất biến sức chứa chỉ chứng minh không cấp quá số lượng; B có thể ghi trước nhưng mang số tiếp nhận sau. Cần đối chiếu thứ tự xét với số tiếp nhận do AMU-DKHP v2.1 lựa chọn, ngoài việc đếm đăng ký.
3. **Mục chờ là quyền được xét, lần thi là sự kiện đánh giá:** cả hai không tự tạo quyền chiếm suất lớp đang mở. Đăng ký chính thức có hiệu lực mới chiếm suất theo tình huống; nếu cơ sở có giữ chỗ thì tính riêng giữ chỗ hiệu lực theo quy định.
4. **Trả xung đột nội dung yêu cầu:** cùng mã không được đại diện cho hai ý định khác nhau. Không trả thành công DK-A-081 của lớp cũ như thể đã đăng ký lớp mới, cũng không âm thầm tạo thêm đăng ký bằng cùng mã.
5. **Chương trình gắn khóa và phạm vi áp dụng:** K24 và K25 có thể có tiên quyết hoặc tương đương khác nhau dù học cùng lớp. Dùng chương trình mới nhất cho mọi người có thể từ chối nhầm hoặc cấp suất sai; phải lưu phiên bản thực sự áp dụng cho từng người.
6. **Không tự hủy:** lỗi thông báo không làm mất quyền đăng ký đã xác lập. Người học cần tra cứu được mã đăng ký, lớp, kỳ và trạng thái gốc; nếu chưa nhận phản hồi thì hiển thị chưa xác định/đang tra cứu, không kết luận bị từ chối hoặc khuyên tạo yêu cầu cấp suất mới.

</details>

## Checklist nghiệm thu

Trước khi coi đặc tả “tranh suất cuối” là đủ để triển khai, kiểm tra:

- [ ] Xác định đúng học phần, lớp học phần, kỳ học, lần đăng ký và các trạng thái chiếm suất.
- [ ] Tách sức chứa chung, hạn mức theo nhóm, giữ chỗ và danh sách chờ.
- [ ] Ghi rõ cơ sở đào tạo, phiên bản chính sách, phạm vi và thời điểm hiệu lực.
- [ ] Kiểm tra tiên quyết theo chương trình áp dụng cho từng khóa; phân biệt phúc khảo, công nhận tín chỉ đang chờ và đã hiệu lực.
- [ ] Công bố cơ chế chọn người nhận suất; không coi “ai ghi dữ liệu trước” đương nhiên là công bằng.
- [ ] Ngăn vượt chỉ tiêu, đăng ký trùng, trùng lịch và vượt tín chỉ cả khi nhiều yêu cầu cùng xử lý.
- [ ] Xác định một kết quả thống nhất cho việc chốt đăng ký và chiếm suất.
- [ ] Gửi lại cùng yêu cầu không tạo thêm quyền; tra cứu được khi mất phản hồi.
- [ ] Hủy, hết hạn giữ chỗ nếu có và nâng từ chờ không làm tăng/giảm suất lặp.
- [ ] Quy định rõ ưu tiên hàng chờ, kiểm tra lại và xử lý người chờ không còn hợp lệ.
- [ ] Có hành vi rõ cho học lại, đổi lớp, lớp thực hành liên kết và ngoại lệ.
- [ ] Trả thông báo đúng nguyên nhân, lưu đủ bằng chứng nhưng không lộ hồ sơ sinh viên khác.

**Điểm cốt lõi:** Một suất cuối chỉ được cấp cho một quyền đăng ký hợp lệ tại một thời điểm. Đúng chỉ tiêu là điều kiện cần; đúng thứ tự, đúng chương trình của khóa, đúng chính sách và giải thích được kết quả mới làm nên một giao dịch đăng ký đáng tin cậy.

## Tài liệu tham khảo

Các nguồn sau dùng để đối chiếu thuật ngữ và cách đặc tả, không thay thế quy chế đăng ký của cơ sở. Tra đúng bản tài liệu và phiên bản hiệu lực khi áp dụng; AMU-DKHP v2.1 vẫn chỉ là chính sách giả định trong bài.

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học**. Tra phần tổ chức đăng ký học tập và trách nhiệm quy định cụ thể của cơ sở để xác định căn cứ học vụ; không suy ra từ văn bản này một cơ chế tranh suất hay thứ tự chờ thống nhất. Cổng chính thức: [moet.gov.vn](https://moet.gov.vn/).
2. **Oracle — PeopleSoft Campus Solutions, Student Records**. Tra tài liệu về enrollment requests, enrollment requirements, class capacity và wait lists để đối chiếu sự khác nhau giữa điều kiện hợp lệ, chỉ tiêu lớp, trạng thái đăng ký và hàng chờ; cơ chế sản phẩm không mặc nhiên là chính sách của trường. Thư viện tài liệu chính thức: [Oracle Documentation](https://docs.oracle.com/).
3. **SAP — Student Lifecycle Management, tài liệu về module booking và waiting lists**. Tra cách mô tả đặt chỗ học, kiểm tra điều kiện và danh sách chờ để rà soát kết quả khi hết chỗ hoặc có suất được giải phóng; đối chiếu theo phiên bản sản phẩm và quy chế của cơ sở. Cổng tài liệu chính thức: [SAP Help Portal](https://help.sap.com/).
