# Đồng bộ đầy đủ, đồng bộ thay đổi và lịch thực hiện

Khi dùng LDAP hoặc Active Directory làm nguồn người dùng, Keycloak cần nhìn thấy những thay đổi của thư mục trong thời gian phù hợp với yêu cầu đăng nhập và phân quyền. Một tài khoản mới cần được nhận diện, email có thể thay đổi, nhân viên có thể chuyển bộ phận và tài khoản nghỉ việc phải bị xử lý đúng chính sách.

Đồng bộ đầy đủ và đồng bộ thay đổi là hai công cụ phục vụ việc duy trì dữ liệu federation. Chúng có phạm vi và giới hạn khác nhau. Lập lịch hợp lý đòi hỏi hiểu dữ liệu nào được sao chép, thay đổi nào được phát hiện và những cơ chế nào vẫn cần thiết để thu hồi quyền truy cập.

Bài học tập trung vào đồng bộ người dùng từ thư mục vào Keycloak, cách tổ chức lịch chạy và vận hành trong hệ thống quản lý danh tính tập trung. Nội dung áp dụng độc lập với ngôn ngữ hay framework của các ứng dụng sử dụng Keycloak.

## 1. Đồng bộ giải quyết vấn đề nào?

Giả sử LDAP là nguồn dữ liệu gốc cho tài khoản nhân viên. Keycloak dùng thông tin đó để cung cấp đăng nhập tập trung cho nhiều ứng dụng.

Khi bật import người dùng, Keycloak có thể giữ một bản ghi cục bộ gắn với federation provider cùng những thuộc tính được mapper cho phép. Bản ghi này giúp Keycloak quản lý danh tính trong realm, nhưng tạo ra nhu cầu làm mới dữ liệu khi thư mục thay đổi.

Có thể gặp ba thời điểm tiếp cận dữ liệu:

- **Theo nhu cầu:** Keycloak tìm hoặc nhập người dùng khi có một thao tác như đăng nhập hoặc truy vấn người dùng.
- **Theo lệnh quản trị:** người vận hành yêu cầu một lần đồng bộ.
- **Theo lịch:** provider thực hiện đồng bộ định kỳ theo cấu hình.

Đồng bộ định kỳ giúp giảm phụ thuộc vào việc người dùng phải tự đăng nhập để xuất hiện hoặc được cập nhật trong Keycloak. Nó cũng tạo một quy trình có thể quan sát và kiểm tra thay vì chỉ chờ hành vi truy cập phát sinh.

Tuy vậy, một bản ghi đã được import không đồng nghĩa Keycloak đã có bản sao mật khẩu để xác thực độc lập với thư mục. Với cấu hình LDAP xác thực mật khẩu thông thường, thư mục vẫn tham gia kiểm tra thông tin xác thực. Không dùng full sync như một phương án bảo đảm đăng nhập ngoại tuyến khi LDAP ngừng hoạt động.

## 2. Những thành phần quyết định kết quả đồng bộ

Kết quả không chỉ phụ thuộc vào lựa chọn full hay changed. Một lần chạy là sự kết hợp của nhiều thành phần:

```mermaid
flowchart LR
    A[Phạm vi DN và bộ lọc] --> Q[Truy vấn LDAP]
    B[Quyền của bind account] --> Q
    C[Điều kiện full hoặc changed] --> Q
    Q --> R[Đối tượng LDAP tìm thấy]
    R --> M[Mapper và định danh ổn định]
    M --> K[Bản ghi liên kết trong Keycloak]
    K --> V[Bộ nhớ đệm và dữ liệu được sử dụng]
```

Để giải thích một tài khoản không xuất hiện, cần trả lời:

1. Tài khoản có thuộc base DN và search scope không?
2. Nó có khớp bộ lọc người dùng không?
3. Bind account có thể tìm đối tượng và đọc thuộc tính cần thiết không?
4. Nó có thỏa điều kiện thời gian của changed sync không?
5. Thuộc tính định danh có được ánh xạ đúng không?
6. Có xung đột tên đăng nhập, email hoặc ràng buộc khác trong realm không?
7. Mapper có bỏ qua, chỉ đọc, biến đổi hoặc giới hạn thuộc tính không?
8. Giao diện hoặc ứng dụng có đang nhìn dữ liệu cũ từ cache hay token không?

Full sync không thể khắc phục mọi lỗi trong các lớp này. Nếu tài khoản bị bộ lọc loại bỏ hoặc ACL che khuất, chạy full nhiều lần vẫn không làm nó xuất hiện.

## 3. Đồng bộ đầy đủ là gì?

**Đồng bộ đầy đủ**, hay full sync, truy vấn tập người dùng thuộc phạm vi cấu hình của provider thay vì chỉ chọn những đối tượng có dấu thời gian thay đổi gần đây.

Trong phạm vi đó, provider có thể nhập các người dùng chưa được import và cập nhật những bản ghi đã liên kết theo cơ chế, mapper và chế độ chỉnh sửa được cấu hình.

“Đầy đủ” cần được hiểu đúng:

- Đầy đủ đối với base DN, search scope và bộ lọc hiện tại.
- Chỉ gồm đối tượng mà danh tính kết nối được phép nhìn thấy.
- Chỉ đưa vào hoặc xử lý dữ liệu thuộc cơ chế của provider và mapper.
- Không có nghĩa sao chép mọi thuộc tính, mật khẩu, quyền quản trị hoặc toàn bộ cây thư mục.

### 3.1. Khi nào nên dùng full sync?

Những tình huống điển hình gồm:

- Khởi tạo tập người dùng trước khi đưa realm vào sử dụng.
- Đối soát định kỳ để giảm nguy cơ bỏ sót cập nhật.
- Khôi phục sự nhất quán sau một khoảng gián đoạn dài.
- Kiểm tra lại dữ liệu sau thay đổi mapper hoặc cấu hình có ảnh hưởng đến các bản ghi cũ.
- Xử lý sau khi changed sync có lỗi hoặc nghi ngờ cơ chế dấu thời gian không bao phủ đầy đủ.

Không phải mọi thay đổi cấu hình đều được giải quyết chỉ bằng full sync. Đổi thuộc tính định danh ổn định, thay federation provider hoặc thay ranh giới người dùng có thể cần kế hoạch di chuyển riêng để bảo toàn liên kết và dữ liệu cục bộ.

### 3.2. Chi phí của full sync

Chi phí có thể đến từ:

- Đọc nhiều đối tượng và nhiều thuộc tính từ LDAP.
- Truy vấn bổ sung của mapper, đặc biệt khi xử lý nhóm.
- Tạo hoặc cập nhật bản ghi trong cơ sở dữ liệu Keycloak.
- Thay đổi cache, cạnh tranh tài nguyên và gia tăng ghi log.
- Độ trễ mạng giữa các vùng hoặc trung tâm dữ liệu.

Một tập người dùng lớn thường được đọc qua nhiều trang và xử lý thành nhiều đợt. Đây không phải ảnh chụp nguyên tử của cả thư mục tại một thời điểm duy nhất. Trong khi chạy, thư mục vẫn có thể thay đổi.

Cũng không nên mặc định toàn bộ full sync nằm trong một giao dịch có thể hoàn tác cùng lúc. Một số người dùng có thể cập nhật thành công trước khi các bản ghi khác gặp lỗi. Báo cáo cuối cùng và kiểm tra sau chạy là một phần bắt buộc của vận hành.

## 4. Đồng bộ thay đổi là gì?

**Đồng bộ thay đổi**, hay changed users sync, dùng thông tin về những lần chạy trước để giới hạn truy vấn vào các đối tượng được xem là mới tạo hoặc đã thay đổi kể từ một mốc thời gian.

Với LDAP, việc phát hiện thường dựa trên các thuộc tính thời gian mà thư mục và provider sử dụng, chẳng hạn thời điểm tạo hoặc sửa đối tượng. Tên thuộc tính và cách truy vấn phải phù hợp với loại thư mục, cấu hình và phiên bản thực tế.

Có thể minh họa như sau:

```text
T0: Mốc đồng bộ được ghi nhận
T1: Người dùng A đổi email
T2: Người dùng B được tạo
T3: Chạy changed sync

Truy vấn hướng tới những đối tượng có thời gian liên quan sau mốc T0.
A và B là các ứng viên được xử lý nếu còn thuộc phạm vi truy vấn.
```

Đây là mô hình khái niệm. Không nên suy ra chính xác điều kiện so sánh, thời điểm lưu mốc hoặc cách cập nhật mốc khi lỗi nếu chưa kiểm tra triển khai tương ứng.

### 4.1. Changed sync không phải luồng sự kiện đầy đủ

Changed sync không nên được xem như một hệ thống CDC có nhật ký bền vững về mọi sự kiện thư mục. Một truy vấn theo dấu thời gian thường trả về trạng thái hiện tại của các đối tượng phù hợp, không phải toàn bộ lịch sử trước đó.

Nếu một tài khoản đổi email ba lần giữa hai lần chạy, Keycloak có thể chỉ nhận giá trị hiện tại. Điều đó phù hợp với mục tiêu đồng bộ trạng thái nhưng không thể thay thế audit log của thư mục.

Changed sync cũng không phải cơ chế đẩy tức thời. Thời gian nhìn thấy thay đổi phụ thuộc lịch chạy, thời lượng xử lý, sự sẵn sàng của thư mục và các lớp lưu dữ liệu sau đó.

### 4.2. Lợi ích và điều kiện sử dụng

Changed sync thường giảm lượng dữ liệu quét so với full sync khi chỉ một phần nhỏ người dùng thay đổi trong mỗi chu kỳ. Lợi ích đó phụ thuộc việc truy vấn dấu thời gian được thư mục xử lý hiệu quả.

Để sử dụng có ý nghĩa, cần xác nhận:

- Thuộc tính thời gian tồn tại và có thể đọc hoặc dùng trong bộ lọc cần thiết.
- Các thay đổi quan trọng thực sự làm cập nhật dấu thời gian được truy vấn.
- Mốc đồng bộ và thời gian của hệ thống không bị diễn giải sai.
- Dữ liệu trả về không bị giới hạn hoặc cắt bớt ngoài dự kiến.
- Các lần chạy lỗi được phát hiện và có phương án xử lý bản ghi còn thiếu.

Không tự chỉnh mốc lần đồng bộ cuối trong cơ sở dữ liệu như một thủ thuật vận hành thông thường. Thay đổi mốc không đúng có thể bỏ qua dữ liệu hoặc tạo ra khối lượng truy vấn lớn ngoài dự kiến.

## 5. So sánh full sync và changed sync

| Khía cạnh | Full sync | Changed sync |
|---|---|---|
| Cách chọn người dùng | Tất cả người dùng trong phạm vi truy vấn | Người dùng phù hợp điều kiện thay đổi từ mốc được dùng |
| Mục tiêu nổi bật | Khởi tạo và đối soát rộng | Cập nhật thường xuyên với tập ứng viên nhỏ hơn |
| Khối lượng điển hình | Lớn hơn khi thư mục lớn | Nhỏ hơn khi tỷ lệ thay đổi thấp |
| Phụ thuộc dấu thời gian | Không dùng dấu thời gian để giới hạn toàn bộ tập như changed sync | Có phụ thuộc vào cơ chế phát hiện thay đổi |
| Xử lý thay đổi mapper | Có thể quét lại các bản ghi cũ để áp dụng xử lý tương ứng | Có thể bỏ qua bản ghi không đổi ở LDAP |
| Đảm bảo phát hiện tài khoản bị xóa | Không nên mặc định có bảo đảm đó | Thường không thấy đối tượng đã biến mất chỉ qua truy vấn thời gian |
| Thay thế thu hồi phiên hoặc token | Không | Không |

Hai chế độ bổ sung cho nhau. Changed sync phục vụ cập nhật ngắn hạn; full sync có thể đóng vai trò đối soát định kỳ. Không có một tỷ lệ lịch chạy phù hợp cho mọi thư mục.

## 6. Những thay đổi dễ bị hiểu sai hoặc bỏ sót

### 6.1. Xóa người dùng khỏi thư mục

Nếu một đối tượng bị xóa, truy vấn những người dùng hiện còn tồn tại với thời gian sửa gần đây có thể không trả về gì về đối tượng đó.

Vì thế, không suy ra rằng chạy changed sync sẽ tự xóa bản ghi tương ứng trong Keycloak. Cũng không nên mặc định full sync là phép so sánh hai tập rồi xóa tất cả bản ghi không còn xuất hiện.

Hành vi khi người dùng LDAP không còn tồn tại còn phụ thuộc cơ chế xác minh người dùng đã import, cấu hình provider, cách truy cập và phiên bản. Cần xây dựng quy trình vòng đời riêng nếu yêu cầu phải vô hiệu hóa hoặc xử lý bản ghi trong một thời hạn xác định.

### 6.2. Chuyển người dùng ra khỏi phạm vi truy vấn

Một nhân viên có thể bị chuyển sang OU khác hoặc không còn khớp bộ lọc. Đối với truy vấn hiện tại, tài khoản đó trở nên không nhìn thấy, dù vẫn còn tồn tại trong thư mục.

Điều này khác với một bản cập nhật bình thường trên đối tượng vẫn khớp bộ lọc. Cần kiểm thử riêng các trường hợp đổi OU, đổi loại nhân sự và thay bộ lọc người dùng.

### 6.3. Thay đổi nhóm

Trong nhiều mô hình LDAP, thêm một thành viên là thay đổi trên **đối tượng nhóm**. Dấu thời gian của đối tượng người dùng không nhất thiết được cập nhật theo cách changed users sync đang kiểm tra.

Do đó, không dùng kết quả “không có người dùng thay đổi” để kết luận nhóm và quyền truy cập đã được đồng bộ.

Việc đọc nhóm, nhập nhóm và cập nhật thành viên phụ thuộc group mapper cùng chế độ của nó. Một số dữ liệu được đọc khi truy cập, một số có thể cần thao tác đồng bộ mapper riêng. Lịch đồng bộ người dùng và cơ chế đồng bộ nhóm phải được thiết kế, kiểm thử theo đúng cấu hình thực tế.

### 6.4. Đổi mapper nhưng LDAP không đổi

Giả sử trước đây không ánh xạ mã phòng ban. Hôm nay quản trị viên thêm mapper cho thuộc tính đó, còn dữ liệu LDAP đã có từ lâu và không vừa thay đổi.

Changed sync có thể không chọn những người dùng cũ để xử lý vì dấu thời gian của họ không đổi. Full sync là một công cụ để quét lại tập người dùng, nhưng vẫn phải kiểm tra quy tắc mapper, giá trị cục bộ và chế độ cập nhật để xác nhận kết quả mong muốn.

### 6.5. Đổi tên và định danh

Tên đăng nhập và DN có thể thay đổi. Liên kết federation cần dựa vào cấu hình định danh ổn định phù hợp, thay vì giả định rằng tên hoặc vị trí trong cây thư mục luôn bất biến.

Khi đổi tên hoặc di chuyển tài khoản, kiểm tra cả:

- Bản ghi cũ có tiếp tục được nhận diện là cùng một người dùng không?
- Có phát sinh bản ghi trùng hoặc lỗi xung đột không?
- Dữ liệu gắn với tài khoản trong Keycloak có được giữ đúng không?

Full sync không thay thế kế hoạch di chuyển định danh khi thay đổi nền tảng hoặc thuộc tính liên kết.

### 6.6. Lỗi trên một phần dữ liệu

Một lần chạy có thể có người dùng thành công và người dùng thất bại. Nếu chỉ nhìn thời điểm lần chạy cuối, vận hành có thể bỏ qua những bản ghi bị lỗi.

Không giả định lần changed sync kế tiếp sẽ tự động thử lại chính xác mọi bản ghi thất bại. Điều này còn phụ thuộc cách quản lý mốc và trạng thái của triển khai. Cần lưu kết quả, sửa nguyên nhân và chọn cách thử lại hoặc full sync có kiểm soát khi cần.

## 7. Thiết lập lịch chạy từ yêu cầu về độ trễ

Lịch đồng bộ nên xuất phát từ câu hỏi: sau khi nguồn thay đổi, dữ liệu nào cần xuất hiện ở Keycloak trong bao lâu?

Ví dụ yêu cầu có thể gồm:

| Loại thay đổi | Yêu cầu minh họa | Cơ chế cần đánh giá |
|---|---|---|
| Tạo người dùng mới | Có thể đăng nhập trong vòng vài phút | Tra cứu theo nhu cầu và changed sync |
| Đổi email hoặc tên hiển thị | Được cập nhật trong ngày | Changed sync và cache |
| Rút nhóm có quyền cao | Bị hạn chế truy cập nhanh | Đồng bộ nhóm, role mapping, cache, phiên và token |
| Nhân viên nghỉ việc | Không được đăng nhập mới và xử lý phiên theo chính sách | Vô hiệu hóa nguồn, cơ chế xác thực, quy trình Keycloak và ứng dụng |
| Đối soát tổng thể | Phát hiện sai lệch định kỳ | Full sync và kiểm tra kết quả |

Nếu chu kỳ changed sync là `P` và một lần chạy hoàn tất trong `D`, thì trong điều kiện lịch chạy đúng, không có hàng đợi và thay đổi được truy vấn phát hiện, độ trễ cập nhật có thể tiến gần `P + D`.

Đây là ước lượng để lập kế hoạch, không phải cam kết của hệ thống. Lỗi mạng, dữ liệu, cơ sở dữ liệu hoặc một lần chạy bị chậm sẽ làm giới hạn này không còn đúng.

Độ trễ để **ứng dụng áp dụng quyền mới** còn có thể bao gồm cache và thời gian sống của thông tin xác thực đang được sử dụng. Không gộp tất cả các loại độ trễ thành một con số “chu kỳ LDAP”.

### 7.1. Ví dụ lịch minh họa

Một tổ chức có 30.000 người dùng, mỗi giờ chỉ một phần nhỏ thay đổi, có thể thử nghiệm:

- Changed sync mỗi 10 phút.
- Full sync vào một khung giờ ít tải mỗi tuần.
- Đối soát nhóm theo cơ chế mapper đã lựa chọn.
- Quy trình riêng cho thu hồi quyền khẩn cấp.

Các giá trị này chỉ là điểm xuất phát cho thử nghiệm. Phải đo thời lượng thật, tải LDAP, tải cơ sở dữ liệu và độ trễ nghiệp vụ trước khi chốt lịch.

Nếu một lần changed sync mất 14 phút thì chu kỳ 10 phút là dấu hiệu phải xem xét lại. Cần kiểm tra hiệu năng và cơ chế chống chạy chồng, không đơn giản giảm chu kỳ xuống thấp hơn để mong dữ liệu mới hơn.

### 7.2. Đơn vị thời gian và múi giờ

Cấu hình LDAP provider thường có các tùy chọn cho periodic full sync và periodic changed users sync, kèm khoảng thời gian. Cần đọc đúng đơn vị mà giao diện hoặc API của phiên bản sử dụng yêu cầu; không nhập số phút vào trường tính bằng giây.

Một khoảng chạy định kỳ không nhất thiết là biểu thức cron hoặc cam kết “chạy đúng 02:00 mỗi ngày”. Nếu nghiệp vụ yêu cầu khung giờ cụ thể, hãy xác định scheduler đang dùng có đáp ứng cách lập lịch đó không.

Với scheduler bên ngoài, ghi rõ múi giờ và xử lý chuyển đổi giờ tại khu vực liên quan. Các mốc dùng để quan sát nên có múi giờ hoặc lưu thống nhất theo UTC để đối chiếu log giữa Keycloak và thư mục.

## 8. Scheduler tích hợp và scheduler bên ngoài

### 8.1. Dùng lịch tích hợp của provider

Lịch tích hợp giúp tập trung cấu hình ở provider và thường đủ cho chu kỳ đơn giản. Người vận hành cần kiểm tra:

- Hai loại periodic sync được bật hoặc tắt đúng chủ đích.
- Chu kỳ được lưu đúng đơn vị.
- Thời điểm thực tế tác vụ bắt đầu và hoàn tất.
- Hành vi sau restart, failover hoặc thay cấu hình.
- Việc điều phối trong cụm tương ứng với cấu hình và phiên bản triển khai.

Không suy luận rằng mỗi node phải tự chạy một bản đồng bộ, cũng không mặc định mọi kiểu triển khai đều ngăn được tất cả lần gọi trùng. Phải xác nhận cơ chế thực tế và quan sát kết quả ở môi trường thử.

### 8.2. Dùng scheduler bên ngoài

Scheduler bên ngoài hữu ích khi cần khung giờ nghiệp vụ, trình tự phụ thuộc hoặc quy trình thông báo tập trung. Cách kích hoạt nên dựa trên API quản trị được phiên bản hỗ trợ.

Thiết kế này cần giải quyết thêm:

- Danh tính gọi API có quyền tối thiểu cần thiết.
- Lưu trữ và luân chuyển credential quản trị.
- Timeout của tác vụ và timeout của lời gọi API.
- Chống lặp, chống chạy chồng và xử lý kết quả không rõ ràng.
- Phân biệt yêu cầu đã được nhận với tác vụ thực sự hoàn tất.
- Theo dõi trạng thái nếu scheduler bị restart.

Không đưa token quản trị vào log hoặc cấu hình công khai. Việc lập lịch đồng bộ không đòi hỏi phát hành một credential quản trị toàn quyền cho mọi hệ thống vận hành.

### 8.3. Chỉ định một nguồn điều phối chính

Bật lịch tích hợp, thêm cron ngoài rồi cho phép nhiều người chạy thủ công cùng lúc khiến khó giải thích tải và kết quả.

Nên xác định một nguồn điều phối chính cho mỗi tác vụ. Khi chạy thủ công trong xử lý sự cố, ghi rõ tác vụ nào đang hoạt động và cách tránh xung đột với lịch định kỳ.

Một lần gọi API timeout không chứng minh tác vụ đã bị hủy. Trước khi gọi lại, cần kiểm tra trạng thái vận hành và log phù hợp để tránh kích hoạt thêm công việc giống nhau.

## 9. Lập kế hoạch hiệu năng và tránh ảnh hưởng đăng nhập

Đồng bộ là công việc nền nhưng có thể sử dụng cùng tài nguyên với đăng nhập trực tuyến.

Các chỉ số cần đo gồm:

| Nhóm tài nguyên | Chỉ số có ích |
|---|---|
| LDAP hoặc Active Directory | Độ trễ truy vấn, số kết nối, giới hạn kết quả, tải bộ điều khiển miền hoặc máy chủ |
| Keycloak | Thời lượng sync, CPU, bộ nhớ, pool kết nối, tỷ lệ lỗi đăng nhập |
| Cơ sở dữ liệu | Độ trễ ghi, khóa, kết nối, tải I/O |
| Mạng | Độ trễ, timeout, lỗi TLS và kết nối |
| Dữ liệu | Số được thêm, cập nhật, thất bại và sai lệch so với dự kiến |

Có thể tối ưu bằng cách:

- Giới hạn phạm vi và thuộc tính theo nhu cầu thực tế.
- Dùng phân trang được provider và thư mục hỗ trợ; kiểm thử với tập dữ liệu vượt kích thước một trang.
- Xem lại truy vấn, chỉ mục và giới hạn máy chủ cùng quản trị thư mục.
- Tránh xếp full sync trùng sao lưu lớn hoặc các tác vụ đồng bộ khác.
- Phân tán lịch giữa các provider hoặc realm dùng chung thư mục.
- Đo chi phí của mapper nhóm và truy vấn bổ sung trước khi tăng tần suất.

Không tăng giới hạn máy chủ hoặc quyền bind account một cách rộng rãi chỉ để làm tác vụ hết lỗi. Giới hạn kích thước, phân trang và lỗi quyền là những nguyên nhân khác nhau, cần được xử lý riêng.

Nếu tỷ lệ thay đổi quá lớn, changed sync cũng có thể gần với full sync về khối lượng. Tên tác vụ không đảm bảo chi phí nhỏ.

## 10. Quy trình triển khai lịch đồng bộ

### Bước 1: Chốt phạm vi dữ liệu

Ghi nhận realm, provider, nhánh người dùng, bộ lọc, mapper, cấu hình import và định danh ổn định. Xác định thư mục có phải nguồn gốc cho từng thuộc tính hay Keycloak đang giữ một số giá trị cục bộ.

Bước này giúp tránh việc “cập nhật dữ liệu” vô tình ghi đè giá trị vốn được quản lý ở nơi khác.

### Bước 2: Chuẩn bị tập kiểm thử đại diện

Tạo hoặc chọn dữ liệu thử đã được cho phép, gồm:

- Người dùng mới chưa import.
- Người dùng đã import với một thuộc tính vừa thay đổi.
- Người dùng không có thay đổi.
- Thành viên nhóm vừa được thêm hoặc rút.
- Tài khoản bị vô hiệu hóa.
- Tài khoản được di chuyển ra ngoài phạm vi.
- Một tình huống xung đột dữ liệu để kiểm tra cách báo lỗi.

Không dùng tài khoản sản xuất thật để thử những thao tác phá vỡ vòng đời như xóa hoặc thay định danh.

### Bước 3: Chạy đồng bộ có kiểm soát

Thực hiện một lần full sync trên phạm vi thử. Đọc báo cáo và kiểm tra bản ghi thật trong Keycloak, thay vì chỉ nhìn thông báo hoàn tất.

Sau đó thay đổi dữ liệu ở nguồn và chạy changed sync. Ghi lại thời gian thay đổi, thời gian bắt đầu, thời gian kết thúc và kết quả mong đợi.

### Bước 4: Kiểm tra nhóm và quyền riêng

Thay đổi thành viên nhóm rồi kiểm tra dữ liệu nhóm, role được ánh xạ và token mới. Nếu thay đổi chưa hiện ra, xác định đúng mapper và cơ chế tải dữ liệu trước khi kết luận user sync bị lỗi.

### Bước 5: Thử lỗi có giới hạn

Trong môi trường phù hợp, kiểm tra khi LDAP không sẵn sàng hoặc khi một bản ghi không hợp lệ. Xác nhận có thể phân biệt:

- Tác vụ không bắt đầu được.
- Tác vụ thất bại toàn bộ.
- Tác vụ hoàn tất với một số người dùng thất bại.
- Tác vụ hoàn tất nhưng không thấy dữ liệu mong đợi.

### Bước 6: Bật lịch và quan sát

Chọn chu kỳ dựa trên thời lượng đã đo. Quan sát nhiều vòng để xác nhận lịch thực tế, không có chạy chồng ngoài dự kiến và tải đăng nhập vẫn đáp ứng yêu cầu.

### Bước 7: Lưu runbook vận hành

Runbook nên nêu ai được chạy thủ công, khi nào cần full sync, cách xử lý lỗi một phần và cách phối hợp với quản trị thư mục. Không lưu bind credential hoặc token trong runbook.

## 11. Đọc kết quả và đặt cảnh báo

Một lần đồng bộ cần được đánh giá bằng dữ liệu quan sát được. Các trường trong báo cáo phụ thuộc API và phiên bản, nhưng về mặt vận hành nên ghi nhận:

```text
Realm: workforce
Provider: directory-employees
Loại chạy: changed users sync
Bắt đầu: 2026-11-30T01:00:00Z
Kết thúc: 2026-11-30T01:00:24Z
Người dùng thêm: 6
Người dùng cập nhật: 18
Người dùng thất bại: 1
Kết luận vận hành: cần xử lý bản ghi lỗi; chưa xem là cập nhật hoàn chỉnh
```

Đây là mẫu ghi nhận khái niệm, không phải cấu trúc JSON chuẩn để gửi vào Keycloak.

Các cảnh báo hữu ích gồm:

- Không có lần chạy thành công trong khoảng thời gian cho phép.
- Số người dùng thất bại lớn hơn ngưỡng được chấp nhận.
- Thời lượng tăng mạnh hoặc gần vượt chu kỳ.
- Full sync trả về số lượng thấp bất thường so với phạm vi đã biết.
- Nhiều lần changed sync liên tiếp không cập nhật dù có thay đổi thử đã được xác nhận.
- Tỷ lệ lỗi hoặc độ trễ đăng nhập tăng trong lúc đồng bộ.

Không dùng riêng số “0 người dùng thay đổi” để báo lỗi hoặc báo khỏe. Kết quả đó có thể hoàn toàn đúng, hoặc có thể do sai mốc, sai filter, thiếu quyền hay dữ liệu nguồn không cập nhật dấu thời gian.

Việc kiểm tra bằng một tài khoản thử được cập nhật có kiểm soát giúp xác minh toàn bộ đường đi khi cần. Tần suất và cách thực hiện phải phù hợp quy trình vận hành, tránh tạo thay đổi không cần thiết trên tài khoản thật.

## 12. Xử lý sự cố theo hiện tượng

| Hiện tượng | Khả năng cần kiểm tra | Bước xác minh phù hợp |
|---|---|---|
| Full sync không nhập đủ người dùng | DN, filter, quyền, phân trang, giới hạn máy chủ | Truy vấn cùng danh tính bind và cùng phạm vi |
| Changed sync bỏ sót đổi email | Thuộc tính thời gian, mốc sync, mapper hoặc lỗi bản ghi | Đối chiếu đối tượng LDAP và kết quả full trên tập thử |
| Đổi nhóm nhưng quyền không đổi | Thay đổi nằm ở đối tượng nhóm, chế độ mapper, cache hoặc token | Kiểm tra nhóm và token mới độc lập với user sync |
| Sync có lỗi xung đột tên | Tài khoản cục bộ, nhiều provider hoặc ánh xạ tên không duy nhất | Xác định nguồn sở hữu và liên kết trước khi sửa |
| Sau restart có lần chạy ngoài dự kiến | Cách scheduler khởi tạo, lịch ngoài và lịch tích hợp | Kiểm tra dòng thời gian của các bộ điều phối |
| API timeout nhưng dữ liệu vẫn thay đổi | Lời gọi hết thời gian trong khi tác vụ còn xử lý | Kiểm tra tiến trình thực tế trước khi kích hoạt lại |
| Người bị xóa vẫn còn bản ghi | Giới hạn của phát hiện xóa và cơ chế xác minh người dùng import | Thực hiện quy trình vòng đời, không giả định full sẽ xóa |
| Sync xong nhưng token vẫn có role cũ | Token đã phát hành, phiên ứng dụng hoặc cache | Kiểm tra bằng token mới và cơ chế thu hồi phù hợp |

Khi khắc phục lỗi, tránh xóa rồi import lại người dùng hàng loạt như một phản xạ mặc định. Danh tính Keycloak có thể đang gắn với phiên, role cục bộ, liên kết tài khoản và dữ liệu ứng dụng. Xóa tạo lại có thể làm đổi định danh hoặc mất liên kết ngay cả khi tên đăng nhập giữ nguyên.

Nếu thay đổi cấu hình gây kết quả sai, khôi phục cấu hình không nhất thiết hoàn tác mọi bản ghi đã được cập nhật. Phương án phục hồi phải xét đến dữ liệu, không chỉ xét một nút bật tắt của lịch chạy.

## 13. Đồng bộ và thu hồi quyền là hai phần của một quy trình

Ví dụ một người dùng đã nhận access token có role quản trị ứng dụng. Sau đó, nhóm tương ứng bị rút trong LDAP.

Để quyền mới được áp dụng, có thể cần đi qua nhiều bước:

```text
Thư mục thay đổi
  → cơ chế đọc hoặc đồng bộ nhóm nhận biết
  → dữ liệu và ánh xạ quyền trong Keycloak được cập nhật
  → thông tin xác thực mới phản ánh quyền hiện tại
  → ứng dụng áp dụng dữ liệu quyền mới
```

Một access token đã phát hành có thể tiếp tục chứa claim cũ đến khi hết hiệu lực. Ứng dụng còn có thể duy trì phiên riêng hoặc cache quyền của mình. Vì vậy, đồng bộ thành công chưa chứng minh quyền đã bị thu hồi ngay ở mọi ứng dụng.

Với thay đổi nhạy cảm, thiết kế cần quy định riêng việc xử lý phiên, token, cache và hành vi kiểm tra quyền của dịch vụ. Biện pháp phải phù hợp giao thức, loại token và khả năng của ứng dụng.

Tương tự, vô hiệu hóa người dùng ở LDAP và xóa bản ghi ở Keycloak là hai thao tác khác nhau. Yêu cầu an ninh nên mô tả hành vi cần đạt, chẳng hạn không được đăng nhập mới trong một thời hạn và phải xử lý các phiên hiện tại ra sao, rồi mới chọn cơ chế thực hiện.

## 14. Bài tập xây dựng lịch vận hành

Một doanh nghiệp có 80.000 tài khoản. Full sync hiện mất 45 phút; changed sync thông thường mất 2 phút nhưng có thể tăng lên 12 phút vào ngày điều chuyển nhân sự. Email cần cập nhật trong một giờ. Rút quyền đặc biệt phải có hiệu lực trong vài phút. Các ứng dụng dùng access token còn hiệu lực sau khi được phát hành.

Hãy thiết kế đề xuất với các nội dung:

1. Lịch changed sync và full sync, cùng cơ sở chọn chu kỳ.
2. Cách tránh nhiều tác vụ cùng đánh vào một thư mục khi có nhiều realm.
3. Cơ chế phát hiện changed sync vượt thời lượng hoặc có lỗi một phần.
4. Phương án riêng để nhận biết thay đổi nhóm.
5. Cách xử lý token và phiên khi thu hồi quyền đặc biệt.
6. Bộ kiểm thử cho đổi email, thêm người dùng, đổi OU, xóa tài khoản và rút nhóm.
7. Quy trình phục hồi khi một lần full sync làm cập nhật sai dữ liệu do mapper cấu hình nhầm.

Một phương án đạt yêu cầu phải giải thích được sự khác biệt giữa dữ liệu đã đồng bộ, lần đăng nhập mới và quyền mà một phiên ứng dụng đang sử dụng. Lịch chạy chỉ là một thành phần; tính đúng đắn còn phụ thuộc phạm vi truy vấn, mapper, vòng đời tài khoản và cách hệ thống sử dụng dữ liệu sau đồng bộ.