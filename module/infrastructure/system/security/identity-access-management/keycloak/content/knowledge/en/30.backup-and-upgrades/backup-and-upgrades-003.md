# RPO, RTO và kiểm thử khôi phục

Trong một nền tảng quản lý danh tính tập trung, mất dữ liệu có thể đồng nghĩa với mất tài khoản mới, khôi phục lại mật khẩu cũ, mất thiết lập MFA hoặc đưa một quyền đã thu hồi trở lại. Ngừng dịch vụ có thể khiến nhiều ứng dụng cùng mất khả năng đăng nhập. Vì vậy, chiến lược sao lưu Keycloak phải được đánh giá bằng hai câu hỏi cụ thể: **có thể mất tối đa bao nhiêu thay đổi danh tính** và **bao lâu thì các luồng xác thực, phân quyền cần thiết hoạt động trở lại**.

Bài này tập trung vào cách đặt RPO, RTO và chứng minh khả năng khôi phục bằng diễn tập. Phạm vi bao gồm realm, client, người dùng, role, group, MFA, liên kết OIDC/SAML, đa tenant và các phụ thuộc vận hành; không phụ thuộc vào công nghệ lập trình của ứng dụng sử dụng Keycloak.

## 1. Phân biệt mục tiêu với kết quả đo được

### 1.1. RPO: mức mất dữ liệu tối đa có thể chấp nhận

**Recovery Point Objective — RPO** là khoảng mất dữ liệu tối đa mà tổ chức chấp nhận khi khôi phục sau sự cố. RPO 15 phút nghĩa là trong phạm vi sự cố đã thống nhất, tổ chức yêu cầu khả năng phục hồi đến một điểm cách thời điểm sự cố không quá 15 phút.

RPO là mục tiêu nghiệp vụ. Khoảng mất dữ liệu thực tế chỉ xác định được sau khi chọn và kiểm chứng điểm phục hồi:

```text
Khoảng mất dữ liệu thực tế
    = thời điểm sự cố − thời điểm dữ liệu mới nhất đã phục hồi nhất quán
```

Công thức này hữu ích cho sự cố hạ tầng tại một thời điểm rõ ràng. Khi xử lý lỗi logic hoặc xâm nhập, cần chọn một **điểm phục hồi sạch**, có thể sớm hơn nhiều so với thời điểm phát hiện. Không được chọn bản sao mới nhất chỉ để đạt con số RPO nếu bản sao đó đã chứa thay đổi độc hại.

Ví dụ: sự cố xảy ra lúc 10:00; dữ liệu khôi phục được xác nhận chứa giao dịch hợp lệ đến 09:52. Khoảng mất dữ liệu là 8 phút. Mục tiêu RPO 15 phút đã đạt, nhưng vẫn phải xác định những thay đổi trong 8 phút đó và tác động bảo mật của chúng.

Trong Keycloak, các thay đổi cần xem xét bao gồm:

- Tạo, khóa hoặc xóa người dùng; thay đổi email và thông tin hồ sơ.
- Đổi mật khẩu, đăng ký hoặc gỡ bỏ phương thức MFA.
- Gán hoặc thu hồi role, group và quyền quản trị.
- Đổi client secret, URI chuyển hướng và cấu hình liên kết nhà cung cấp danh tính.
- Thay đổi chính sách đăng nhập, phiên, realm và vật liệu mật mã có liên quan.

Một RPO nhỏ vẫn có thể tạo ra rủi ro lớn nếu thay đổi bị mất là việc khóa tài khoản đã bị chiếm quyền. Vì vậy, cần đánh giá cả **thời lượng mất dữ liệu** và **loại dữ liệu bị mất**.

### 1.2. RTO: thời gian gián đoạn tối đa có thể chấp nhận

**Recovery Time Objective — RTO** là thời gian gián đoạn tối đa mà tổ chức đặt mục tiêu cho một dịch vụ hoặc nhóm chức năng cụ thể.

Cách bắt đầu và kết thúc đồng hồ phải được ghi rõ. Một định nghĩa thực hành là:

```text
Thời gian khôi phục thực tế
    = lúc dịch vụ vượt qua tiêu chí chấp nhận
      − lúc dịch vụ bắt đầu không đáp ứng mức phục vụ đã cam kết
```

Nếu quy trình nội bộ tính từ lúc tuyên bố thảm họa, hãy ghi riêng khoảng đó. Không dùng cách tính này để che mất thời gian phát hiện và ra quyết định mà người dùng đã chịu gián đoạn.

RTO phải bao gồm toàn bộ đường đi đến trạng thái sử dụng được:

```text
Phát hiện → đánh giá → quyết định → chuẩn bị hạ tầng
→ phục hồi dữ liệu và cấu hình → khởi động
→ xác minh chức năng và bảo mật → chuyển lưu lượng
→ xác nhận dịch vụ đáp ứng tiêu chí
```

Một cơ sở dữ liệu đã phục hồi không đồng nghĩa với Keycloak đã phục vụ được. Một tiến trình báo healthy cũng chưa chứng minh rằng người dùng có thể đăng nhập bằng MFA, ứng dụng xác minh token được và quản trị viên vẫn có thể thu hồi quyền.

### 1.3. Bốn khái niệm thường bị nhầm

| Khái niệm | Câu hỏi trả lời | Điều chưa chứng minh |
|---|---|---|
| RPO | Có thể chấp nhận mất tối đa bao nhiêu dữ liệu? | Bản sao thực tế có khôi phục được hay không |
| RTO | Có thể chấp nhận gián đoạn tối đa bao lâu? | Hệ thống đạt mục tiêu đó trong diễn tập |
| Sao lưu | Có bản sao độc lập để quay về một trạng thái trước đó không? | Bản sao đủ mới, sạch, giải mã được và đầy đủ |
| Sẵn sàng cao | Có thể tiếp tục phục vụ khi một thành phần hỏng không? | Có thể quay lui sau xóa nhầm, hỏng logic hoặc xâm nhập |

Nhiều node Keycloak và cơ sở dữ liệu dự phòng giúp giảm gián đoạn trước một số lỗi. Chúng không thay thế sao lưu: một thao tác xóa realm hoặc cấp quyền sai có thể được sao chép sang các bản dự phòng.

## 2. Đặt mục tiêu theo nghiệp vụ và phạm vi sự cố

Không nên bắt đầu bằng câu hỏi “hệ thống hiện sao lưu mỗi bao lâu”. Hãy bắt đầu từ hậu quả của mất đăng nhập, mất thay đổi danh tính và khả năng tái tạo dữ liệu.

Một bảng mục tiêu minh họa:

| Nhóm chức năng | RPO mục tiêu | RTO mục tiêu | Tiêu chí hoàn tất chính |
|---|---:|---:|---|
| Đăng nhập cho hệ thống vận hành quan trọng | 5 phút | 30 phút | OIDC, MFA và ứng dụng đại diện hoạt động với tải tối thiểu đã định |
| Cổng khách hàng thông thường | 15 phút | 60 phút | Đăng nhập, đăng xuất, refresh và khôi phục tài khoản hoạt động |
| Môi trường thử nghiệm nội bộ | 24 giờ | 1 ngày làm việc | Realm thử nghiệm và client cần thiết phục hồi được |

Các giá trị trên chỉ là ví dụ. Mục tiêu thực phải được chủ sở hữu nghiệp vụ, đội vận hành và đội an ninh thống nhất dựa trên tác động và chi phí.

Đồng thời ghi rõ các kịch bản mà mục tiêu áp dụng:

1. Một node ứng dụng hỏng.
2. Cơ sở dữ liệu hoặc vùng lưu trữ chính mất khả dụng.
3. Mất toàn bộ vùng triển khai.
4. Quản trị viên xóa hoặc sửa nhầm cấu hình.
5. Kẻ tấn công thay đổi tài khoản, quyền hoặc vật liệu mật mã.
6. Nâng cấp thất bại và cần quay về trạng thái trước nâng cấp.

Một giải pháp có thể đạt RTO 10 phút khi hỏng một node nhưng cần nhiều giờ khi phục hồi dữ liệu ở vùng khác. Không gộp các kết quả này thành một tuyên bố “RTO của Keycloak là 10 phút”.

Trong mô hình đa tenant, xác định tenant nào dùng chung cơ sở dữ liệu, realm nào dùng chung client hoặc nhà cung cấp danh tính, và thành phần nào có thể khôi phục riêng. Không mặc định rằng mỗi realm là một đơn vị khôi phục độc lập chỉ vì nó là một ranh giới cấu hình trong giao diện quản trị.

## 3. Xác định tập dữ liệu phải khôi phục cùng nhau

Một bản sao cơ sở dữ liệu là thành phần quan trọng, nhưng kế hoạch khôi phục cần bao phủ cả những gì khiến dữ liệu đó sử dụng được.

| Thành phần | Điều cần chuẩn bị | Cách xác minh khi diễn tập |
|---|---|---|
| Cơ sở dữ liệu Keycloak | Bản sao nhất quán, chuỗi nhật ký giao dịch nếu dùng phục hồi đến thời điểm, quy trình phục hồi được hỗ trợ | Phục hồi trên một cơ sở dữ liệu riêng; kiểm tra các mốc dữ liệu |
| Cấu hình triển khai | Phiên bản triển khai, hostname, proxy, TLS, kết nối cơ sở dữ liệu và cấu hình tính năng | Khởi động đúng bản dựng với cấu hình được ghi nhận |
| Secret và khóa giải mã bản sao | Quyền truy cập kho bí mật, khóa mã hóa, quy trình cấp lại khi vùng chính mất | Người thực hiện khôi phục truy cập được theo quy trình được duyệt |
| Vật liệu mật mã phục vụ danh tính | Cấu hình nhà cung cấp khóa, kho khóa ngoài hoặc HSM nếu có, phương án khôi phục hoặc luân chuyển | Token, chữ ký và xác minh hoạt động theo kịch bản đã chọn |
| Giao diện và phần mở rộng | Theme, provider và artifact tùy chỉnh đúng phiên bản | Luồng đăng nhập liên quan chạy được |
| Phụ thuộc bên ngoài | LDAP, nhà cung cấp OIDC/SAML, DNS, SMTP, chứng chỉ, cân bằng tải, đồng bộ thời gian | Kiểm tra từng phụ thuộc, bao gồm trạng thái lỗi và đường dự phòng |
| Nhật ký kiểm toán | Nơi lưu độc lập, thời gian lưu, quyền truy cập và khả năng đối chiếu | Tìm được các thay đổi quan trọng quanh điểm phục hồi |

Bản xuất realm có thể hữu ích cho di chuyển hoặc tái tạo một phần cấu hình theo khả năng của phiên bản và cách xuất. Không mặc định rằng nó chứa toàn bộ dữ liệu vận hành, mọi loại phiên, mọi bí mật bên ngoài và một ảnh nhất quán của toàn hệ thống. Muốn dùng nó cho một mục tiêu khôi phục cụ thể, phải chứng minh trực tiếp bằng diễn tập.

Tương tự, không mặc định toàn bộ phiên đăng nhập là dữ liệu tạm hoặc toàn bộ phiên đều nằm trong cơ sở dữ liệu. Cách lưu phiên phụ thuộc vào phiên bản, tính năng và topology. Runbook phải ghi rõ trạng thái nào được phục hồi, trạng thái nào được tái tạo và trường hợp nào buộc người dùng đăng nhập lại.

### 3.1. Tính nhất quán quan trọng hơn dấu thời gian đẹp

Một bản sao “mới nhất” có thể không dùng được nếu dữ liệu và các phụ thuộc thuộc những trạng thái không tương thích. Ví dụ:

- Dữ liệu chứa client secret mới nhưng hệ thống triển khai ứng dụng chỉ còn secret cũ.
- Cấu hình tham chiếu một kho khóa ngoài không thể truy cập từ vùng dự phòng.
- Cơ sở dữ liệu đã được nâng cấp schema nhưng artifact phục hồi là phiên bản Keycloak cũ.
- Khôi phục tài khoản quản trị trong cơ sở dữ liệu nhưng không có phương thức MFA hoặc quyền truy cập cần thiết để sử dụng tài khoản đó.

Một **bộ phục hồi** nên có manifest xác định: bản sao nào, điểm phục hồi nào, phiên bản triển khai nào, cấu hình nào, phụ thuộc bí mật nào và bằng chứng kiểm tra tính toàn vẹn. Manifest không được chứa trực tiếp mật khẩu, client secret hoặc khóa riêng.

## 4. Từ mục tiêu RPO đến cơ chế bảo vệ dữ liệu

### 4.1. Sao lưu định kỳ

Nếu chỉ tạo một bản sao mỗi ngày, khoảng cách giữa hai bản sao đã có thể lớn hơn RPO 15 phút. Ngoài lịch chạy, cần tính cả thời gian tạo bản sao, chuyển bản sao sang nơi phục hồi và độ trễ phát hiện tác vụ thất bại.

Vì vậy, “chạy job mỗi 15 phút” chưa chứng minh RPO 15 phút. Điều cần đo là **độ tuổi của điểm dữ liệu mới nhất có thể khôi phục tại nơi khôi phục**.

### 4.2. Phục hồi đến thời điểm

Khi cơ sở dữ liệu và cơ chế sao lưu hỗ trợ phục hồi đến thời điểm, thường cần một bản sao nền cùng chuỗi nhật ký giao dịch đầy đủ đến điểm đích. Một mắt xích bị thiếu có thể làm mất khả năng phục hồi đến thời điểm mong muốn.

Diễn tập cần xác minh:

- Chuỗi dữ liệu cần thiết có mặt ở nơi phục hồi.
- Khóa giải mã truy cập được dù vùng chính không hoạt động.
- Điểm dừng được lựa chọn và diễn giải đúng theo hệ thống cơ sở dữ liệu.
- Giao dịch ngay trước điểm dừng tồn tại và giao dịch sau điểm dừng không xuất hiện ngoài dự kiến.
- Dữ liệu sau phục hồi đáp ứng các kiểm tra chức năng của Keycloak.

### 4.3. Sao chép dữ liệu và RPO gần bằng không

Sao chép dữ liệu có thể giảm mất dữ liệu khi hỏng hạ tầng, nhưng mức bảo đảm phụ thuộc vào chế độ đồng bộ, cách xác nhận ghi, topology và quy trình chuyển vai trò. Không cam kết RPO bằng không chỉ vì có một replica.

Ngay cả khi một kiến trúc bảo vệ được mọi giao dịch đã xác nhận trước lỗi hạ tầng, nó vẫn có thể sao chép xóa nhầm hoặc thay đổi độc hại. Vẫn cần điểm phục hồi lịch sử và khả năng chọn một điểm sạch.

### 4.4. Giữ bản sao lâu hơn thời gian phát hiện lỗi

Một lỗi phân quyền có thể chỉ được phát hiện sau nhiều ngày. Nếu mọi bản sao trước lỗi đã hết hạn, quy trình khôi phục lịch sử không còn giúp được. Chính sách lưu giữ cần xét thời gian phát hiện, nghĩa vụ lưu dữ liệu, khả năng xóa dữ liệu cá nhân và chi phí.

Dữ liệu sao lưu danh tính thường nhạy cảm. Cần mã hóa, giới hạn quyền, theo dõi truy cập và bảo vệ bản sao khỏi bị sửa hoặc xóa ngoài ý muốn. Tài khoản quản trị hệ thống chính không nên mặc nhiên có khả năng phá hủy toàn bộ các điểm phục hồi.

## 5. Từ mục tiêu RTO đến ngân sách thời gian

Chia RTO thành các bước giúp thấy rõ nút thắt. Ví dụ cho RTO 60 phút:

| Bước | Ngân sách minh họa | Bằng chứng hoàn tất |
|---|---:|---|
| Phát hiện và đánh giá | 8 phút | Cảnh báo được xác nhận, xác định phạm vi lỗi |
| Tuyên bố khôi phục và chọn điểm dữ liệu | 7 phút | Điểm đích và người quyết định được ghi lại |
| Chuẩn bị hạ tầng và quyền truy cập | 10 phút | Cơ sở dữ liệu đích, mạng và bí mật sẵn sàng |
| Phục hồi dữ liệu | 15 phút | Dữ liệu phục hồi thành công đến điểm đã chọn |
| Khởi động và kiểm tra | 12 phút | Các kiểm tra chấp nhận bắt buộc đạt |
| Chuyển lưu lượng và xác nhận | 5 phút | Yêu cầu đi qua đường truy cập thực tế thành công |
| Dự phòng cho sai lệch | 3 phút | Khoảng dự trữ chưa bị tiêu hết |

Đây là ngân sách kế hoạch. Nếu một số bước chạy song song, thời gian tổng được đo trên đường găng, không cộng các thời lượng chồng lấp một cách máy móc.

Các yếu tố dễ khiến RTO tăng khi sự cố thật xảy ra:

- Quyền truy cập khẩn cấp chỉ có ở một người không trực ca.
- Phải tải bản sao lớn qua đường truyền hạn chế.
- Khóa giải mã nằm trong chính vùng đang hỏng.
- DNS, chứng chỉ hoặc proxy không được chuẩn bị cho vùng dự phòng.
- Nhà cung cấp danh tính ngoài chưa cho phép địa chỉ truy cập của môi trường phục hồi.
- Kiểm tra chỉ chạy trên một tài khoản quản trị, bỏ sót người dùng thật và client dịch vụ.
- Cơ sở dữ liệu phục hồi nhanh nhưng hiệu năng sau khôi phục không đủ cho tải tối thiểu.

Hãy đo kích thước dữ liệu và tốc độ khôi phục trên quy mô gần thực tế. Kết quả từ một realm thử nghiệm có vài người dùng không chứng minh RTO của môi trường có hàng triệu danh tính.

## 6. Thiết kế diễn tập an toàn và có thể lặp lại

### 6.1. Đặt phạm vi và giả thuyết rõ ràng

Mỗi lần diễn tập cần trả lời một giả thuyết có thể kiểm chứng, chẳng hạn:

> Khi mất vùng chính, đội trực có thể khôi phục bộ dịch vụ đăng nhập đã định tại vùng dự phòng trong 60 phút, với khoảng mất dữ liệu không quá 15 phút, bằng các bản sao và quyền truy cập đang được duy trì.

Ghi rõ điều kiện giả lập, các phụ thuộc vẫn hoạt động, phần nào đã được chuẩn bị trước và phần nào được làm trong đồng hồ RTO. Diễn tập với hạ tầng dựng sẵn không được báo cáo như bằng chứng của kịch bản phải dựng lại từ đầu.

### 6.2. Cô lập môi trường phục hồi

Khôi phục bản sao production vào môi trường thử nghiệm có thể mang theo dữ liệu cá nhân, tài khoản quản trị, client secret và cấu hình kết nối thật. Trước khi khởi động dịch vụ phục hồi, cần kiểm soát mạng và đường truy cập:

- Hạn chế người có thể vào môi trường và bảo vệ dữ liệu phục hồi.
- Chặn email, SMS hoặc webhook thật; dùng điểm nhận thử nghiệm khi cần kiểm tra.
- Kiểm soát kết nối ra LDAP, nhà cung cấp danh tính và hệ thống bên ngoài; tránh ghi hoặc đồng bộ ngoài dự kiến.
- Ngăn môi trường thử nghiệm đăng ký nhầm vào cân bằng tải hoặc cụm production.
- Không để người dùng hoặc ứng dụng thật vô tình sử dụng bản phục hồi thử nghiệm.

Các bước thay hostname, secret hoặc cấu hình liên kết phục vụ thử nghiệm phải được ghi lại. Thay đổi những giá trị này có thể làm bài kiểm tra khác với hoạt động phục hồi thực tế. Khi cần kiểm chứng nguyên trạng hostname và issuer, sử dụng môi trường cô lập cùng cơ chế phân giải tên và tuyến mạng được kiểm soát; không đưa một bản phục hồi thứ hai ra công khai với cùng danh tính dịch vụ một cách tùy tiện.

### 6.3. Tạo mốc dữ liệu để đo RPO

Chỉ so sánh giờ của tệp sao lưu là chưa đủ. Trong môi trường diễn tập hoặc qua các tài khoản tổng hợp được phê duyệt, tạo một chuỗi mốc dữ liệu có định danh và thời gian rõ ràng:

```text
09:40  Tạo người dùng tổng hợp A
09:45  Gán group thử nghiệm cho A
09:50  Đổi thuộc tính đánh dấu của A
09:55  Thu hồi một role thử nghiệm của A
10:00  Giả lập sự cố
```

Sau phục hồi, đối chiếu trạng thái từng mốc với dữ liệu nguồn và nhật ký kiểm toán. Các mốc tổng hợp chứng minh một khoảng khôi phục quan sát được; nếu cần kết luận chính xác đến giao dịch cuối, phải dùng thêm bằng chứng từ cơ chế phục hồi của cơ sở dữ liệu.

Sử dụng thời gian có múi giờ rõ ràng, ưu tiên lưu UTC trong biên bản, và bảo đảm các hệ thống tham gia đồng bộ thời gian. Một sai lệch đồng hồ vài phút có thể làm kết luận RPO sai.

## 7. Runbook khôi phục mẫu

Runbook dưới đây mô tả thứ tự công việc, không phải tập lệnh chạy trực tiếp. Câu lệnh cụ thể phải theo phiên bản Keycloak, cơ sở dữ liệu và nền tảng triển khai đang sử dụng.

### Bước 1: Xác nhận sự cố và chặn thay đổi cạnh tranh

Xác định đây là lỗi hạ tầng, lỗi logic hay sự cố an ninh. Nếu chuyển sang vùng dự phòng, cô lập phía cũ theo thiết kế để tránh hai phía cùng nhận ghi ngoài dự kiến. Bảo toàn nhật ký và bằng chứng cần thiết; không ghi đè nguồn dữ liệu còn có thể hỗ trợ điều tra.

### Bước 2: Chọn điểm phục hồi

Chọn điểm đích dựa trên tính toàn vẹn, độ sạch và yêu cầu nghiệp vụ. Ghi lại khoảng thay đổi dự kiến bị mất, người phê duyệt quyết định và những thao tác bảo mật cần áp lại sau phục hồi.

Với sự cố xâm nhập, không đưa vật liệu mật mã hoặc thông tin xác thực đã nghi bị lộ trở lại sử dụng chỉ vì chúng có trong bản sao hợp lệ. Quyết định khôi phục và quyết định luân chuyển bí mật phải được phối hợp.

### Bước 3: Chuẩn bị bộ triển khai tương thích

Chuẩn bị đúng artifact, cấu hình, theme, provider và quyền truy cập kho bí mật theo manifest. Khi phục hồi sau nâng cấp thất bại, sử dụng cặp phiên bản triển khai và trạng thái cơ sở dữ liệu đã được kiểm chứng cùng nhau. Không giả định chạy phiên bản cũ trên schema đã nâng cấp là cách quay lui hợp lệ.

### Bước 4: Phục hồi dữ liệu trên đích kiểm soát được

Thực hiện quy trình phục hồi cơ sở dữ liệu đã chuẩn hóa; xác nhận bản sao và nhật ký cần thiết đã được áp dụng. Kiểm tra lỗi phục hồi và trạng thái nhất quán trước khi cho Keycloak kết nối.

### Bước 5: Khởi động có kiểm soát

Khởi động đủ thành phần cần thiết để kiểm tra. Xác minh kết nối cơ sở dữ liệu, kho bí mật, chứng chỉ, thời gian hệ thống và phụ thuộc bên ngoài. Các thao tác quản trị khẩn cấp phải được kiểm toán và kết thúc bằng thu hồi hoặc điều chỉnh quyền tạm thời.

### Bước 6: Chạy kiểm tra chấp nhận

Thực hiện ma trận kiểm tra đã thống nhất. Nếu dữ liệu khôi phục cũ hơn trạng thái ngay trước sự cố, đối chiếu và áp lại những thay đổi bảo mật quan trọng bằng nguồn đáng tin cậy. Không tái áp tự động toàn bộ lịch sử thay đổi khi đang xử lý xâm nhập.

### Bước 7: Chuyển lưu lượng

Chuyển theo quy trình DNS, proxy hoặc cân bằng tải được thiết kế. Xác nhận đường đi mà người dùng và ứng dụng thật sử dụng, bao gồm issuer, TLS và khả năng truy cập điểm cuối cần thiết. Theo dõi tải, lỗi, độ trễ và dấu hiệu ghi vào phía cũ.

### Bước 8: Ghi nhận thời điểm phục hồi và tiếp tục giám sát

Chỉ dừng đồng hồ khi đủ tiêu chí chấp nhận. Một số công việc như khôi phục chức năng thứ yếu hoặc điều tra nguyên nhân có thể tiếp tục sau đó, nhưng phải được phân loại rõ từ trước; không loại chúng khỏi phạm vi sau khi đã thấy kết quả không đạt.

## 8. Ma trận kiểm tra sau phục hồi

Không cần kiểm tra mọi tổ hợp trong mỗi lần diễn tập. Cần có một tập bắt buộc đại diện cho các luồng quan trọng, và luân phiên mở rộng theo rủi ro.

| Nhóm kiểm tra | Tình huống đại diện | Điều cần xác nhận |
|---|---|---|
| Realm và cấu hình | Realm đại diện, chính sách mật khẩu, cấu hình đăng nhập | Có dữ liệu đúng điểm phục hồi, không có cấu hình lệch ngoài dự kiến |
| OIDC | Đăng nhập qua client thử nghiệm, đổi authorization code, refresh nếu được dùng | URI chuyển hướng, issuer, audience và xác minh token phù hợp |
| SAML | Đăng nhập qua một service provider đại diện | Metadata, chứng chỉ, ánh xạ thuộc tính và chữ ký hoạt động |
| MFA | Tài khoản thử nghiệm với phương thức đang dùng | Có thể xác thực; không phát sinh đường bỏ qua MFA ngoài chủ đích |
| Phân quyền | Người dùng có quyền và người dùng bị cấm | Luồng cho phép và luồng từ chối đều đúng |
| Role và group | Người dùng thuộc nhiều group, role tổng hợp nếu có | Quyền hiệu lực phù hợp với điểm dữ liệu và phần đối chiếu bảo mật |
| Danh tính liên kết | Đăng nhập qua LDAP hoặc IdP ngoài đại diện | Liên kết danh tính và phụ thuộc ngoài hoạt động theo chính sách |
| Phiên | Phiên cũ, đăng nhập mới, refresh và đăng xuất | Hành vi phù hợp với thiết kế lưu phiên và chính sách khôi phục |
| Client dịch vụ | Client lấy token theo luồng được phép | Secret hoặc khóa đúng; scope và quyền tối thiểu đúng |
| Đa tenant | Hai tenant có dữ liệu và quyền khác nhau | Không rò rỉ danh tính, cấu hình hoặc quyền qua ranh giới tenant |
| Quản trị | Tài khoản quản trị vận hành và tài khoản bị giới hạn | Quản trị được nhưng không mở rộng quyền ngoài dự kiến |
| Hiệu năng | Tải đăng nhập và refresh tối thiểu đã cam kết | Độ trễ và tỷ lệ lỗi trong ngưỡng chấp nhận |
| Quan sát | Cảnh báo, log và sự kiện phục hồi | Đội trực nhìn thấy lỗi, có bằng chứng và không ghi lộ bí mật |

### 8.1. Token còn tồn tại sau sự cố

Phục hồi Keycloak không tự động bảo đảm mọi token đã cấp trước sự cố bị vô hiệu hóa. Một số ứng dụng xác minh token đã ký tại chỗ và có thể tiếp tục chấp nhận token đến khi hết hạn theo chính sách của chúng.

Nếu kịch bản yêu cầu thu hồi truy cập khẩn cấp, cần diễn tập đường xử lý đầy đủ: chính sách phiên, vòng đời token, cơ chế kiểm tra của ứng dụng và luân chuyển khóa hoặc bí mật khi có căn cứ. Không coi “đã xóa phiên trên máy chủ” là bằng chứng mọi ứng dụng đã từ chối mọi token cũ.

### 8.2. Kiểm tra tình huống từ chối

Một hệ thống khôi phục được nhưng cho tài khoản bị khóa đăng nhập hoặc cho người dùng thường vào chức năng quản trị vẫn là kết quả thất bại. Các trường hợp từ chối nên bao gồm tài khoản bị vô hiệu hóa, thiếu role, sai tenant và thiếu MFA theo chính sách.

## 9. Ví dụ đo và đánh giá một lần diễn tập

Giả sử mục tiêu đã được chấp thuận là RPO 15 phút và RTO 60 phút cho bộ luồng đăng nhập chính.

```text
10:00  Dịch vụ chính bắt đầu gián đoạn
10:04  Cảnh báo được xác nhận
10:10  Quyết định phục hồi tại vùng dự phòng
10:18  Hạ tầng đích và quyền truy cập sẵn sàng
10:34  Cơ sở dữ liệu phục hồi hoàn tất
10:39  Keycloak khởi động và kiểm tra cơ bản đạt
10:49  OIDC, SAML, MFA, phân quyền và kiểm tra từ chối đạt
10:54  Chuyển lưu lượng và kiểm tra đường truy cập thực tế đạt
```

Bằng chứng cơ sở dữ liệu và các mốc kiểm tra xác nhận điểm dữ liệu phục hồi là 09:52. Khi đó:

```text
Khoảng mất dữ liệu thực tế = 10:00 − 09:52 = 8 phút
Thời gian khôi phục thực tế = 10:54 − 10:00 = 54 phút
```

Hai mục tiêu đều đạt trong điều kiện diễn tập này. Tuy nhiên, báo cáo vẫn phải ghi các giới hạn, ví dụ môi trường dự phòng đã được tạo trước, kiểm thử tải chỉ đạt mức tối thiểu đã định và một nhà cung cấp danh tính ngoài không nằm trong phạm vi.

Nếu chỉ dừng đồng hồ ở 10:39, kết quả 39 phút sẽ bỏ qua 15 phút cần để chứng minh dịch vụ sử dụng được và đưa lưu lượng vào đúng đường truy cập. Đây là sai lệch đo lường, dù quy trình phục hồi cơ sở dữ liệu đã thành công.

Sau đó đối chiếu khoảng 09:52–10:00. Nếu phát hiện một thao tác khóa tài khoản lúc 09:56 đã bị mất, đội vận hành cần áp lại quyết định khóa từ nguồn tin cậy trước khi mở dịch vụ theo tiêu chí bảo mật đã định. Thời gian làm việc này phải nằm trong đồng hồ nếu nó là điều kiện bắt buộc để phục vụ an toàn.

## 10. Mẫu hồ sơ diễn tập

Mẫu sau là dữ liệu quản lý diễn tập do tổ chức tự định nghĩa, không phải cấu hình Keycloak:

```yaml
exercise:
  id: iam-dr-2026-01
  scenario: loss-of-primary-region
  scope:
    realms: [customer, workforce]
    capabilities: [oidc-login, saml-login, mfa, authorization]
  objectives:
    rpo_minutes: 15
    rto_minutes: 60
  measurement:
    clock_start: service-impact-start
    clock_end: all-required-acceptance-checks-pass-after-traffic-switch
  recovery_set:
    backup_reference: backup-catalog-reference
    database_recovery_point_utc: "2026-01-20T02:52:00Z"
    deployment_manifest_reference: approved-manifest-reference
    secrets_reference: recovery-secret-access-procedure
  results:
    observed_data_loss_minutes: 8
    observed_recovery_minutes: 54
    required_checks_passed: true
    security_reconciliation_completed: true
  limitations:
    - standby-infrastructure-preprovisioned
    - external-provider-outage-not-simulated
  evidence:
    - restore-job-log-reference
    - transaction-marker-report-reference
    - acceptance-report-reference
  follow_up:
    owner: iam-operations
    action: reduce-manual-secret-access-delay
    due_date: "2026-02-15"
```

Hồ sơ thực tế nên lưu cả thời điểm bắt đầu/kết thúc từng bước, người thực hiện, sai lệch runbook, lỗi gặp phải, cách xử lý và bằng chứng. Không ghi mật khẩu, token, mã phục hồi MFA hoặc khóa riêng vào biên bản.

## 11. Tần suất và điều kiện phải diễn tập lại

Tần suất phù hợp phụ thuộc vào mức quan trọng của dịch vụ và yêu cầu tổ chức. Có thể kết hợp kiểm tra tự động thường xuyên với diễn tập có người vận hành định kỳ. Một lịch hợp lý phải để lỗi khôi phục được phát hiện trước khi hệ thống cần dùng đến bản sao.

Ngoài lịch định kỳ, cần cân nhắc diễn tập lại khi:

- Nâng cấp Keycloak hoặc thay đổi tính năng ảnh hưởng đến lưu trữ và phiên.
- Đổi phiên bản cơ sở dữ liệu, cơ chế sao lưu hoặc chính sách lưu giữ.
- Đổi topology, vùng triển khai, kho bí mật, HSM hoặc cách quản lý chứng chỉ.
- Thay đổi hostname, proxy, nhà cung cấp danh tính hoặc đường đăng nhập quan trọng.
- Dữ liệu tăng đáng kể, khiến giả định về thời gian tải và phục hồi không còn đúng.
- Một lần diễn tập không đạt hoặc một sự cố thật bộc lộ bước thiếu trong runbook.

Sau nâng cấp, cần kiểm tra khả năng phục hồi ở trạng thái mới và phương án quay về đã được hỗ trợ, thử nghiệm trước. Một bản sao tạo thành công trước nâng cấp chỉ có giá trị khi còn đủ artifact, cấu hình và quy trình để sử dụng nó.

## 12. Những kết luận sai cần tránh

| Kết luận sai | Cách đánh giá đúng |
|---|---|
| “Job backup xanh nên DR đã sẵn sàng” | Chứng minh có thể phục hồi, giải mã và chạy các luồng chấp nhận |
| “Backup mỗi 15 phút nên RPO là 15 phút” | Đo điểm dữ liệu nhất quán mới nhất thực sự phục hồi được tại đích |
| “Có replica nên không mất dữ liệu trong mọi trường hợp” | Xác định chế độ sao chép, lỗi được bảo vệ và nhu cầu phục hồi lịch sử |
| “Keycloak healthy nghĩa là RTO đã kết thúc” | Hoàn tất kiểm tra nghiệp vụ, bảo mật và đường lưu lượng đã cam kết |
| “Phục hồi cả DB thì mọi phụ thuộc đều trở lại” | Kiểm tra cấu hình, bí mật, khóa, artifact và dịch vụ ngoài |
| “RPO đạt nên không cần kiểm tra quyền bị mất” | Đối chiếu các thay đổi khóa tài khoản, MFA, secret và phân quyền |
| “Đăng nhập lại thành công là đủ” | Kiểm tra cả từ chối truy cập, phiên, đa tenant và client dịch vụ |
| “Lần diễn tập trước đạt nên luôn đạt” | Kiểm chứng lại sau thay đổi và theo quy mô dữ liệu hiện tại |

## 13. Tiêu chí hoàn thành của một chiến lược khôi phục

Một chiến lược khôi phục Keycloak có thể đưa vào vận hành khi đáp ứng được các điều kiện cụ thể:

- Mỗi nhóm chức năng quan trọng có RPO, RTO, phạm vi sự cố và chủ sở hữu rõ ràng.
- Bộ phục hồi bao gồm dữ liệu, phiên bản triển khai, cấu hình và đường truy cập các bí mật cần thiết.
- Có thể phục hồi từ bản sao độc lập trong điều kiện tương ứng với kịch bản đã cam kết.
- Có bằng chứng đo điểm dữ liệu phục hồi và toàn bộ thời gian gián đoạn.
- Các kiểm tra đăng nhập, phân quyền, MFA, liên kết danh tính, phiên và từ chối truy cập đạt theo phạm vi.
- Có quy trình xử lý các thay đổi bảo mật bị mất và bí mật nghi bị lộ.
- Các giới hạn của diễn tập được công khai, và các điểm không đạt có người chịu trách nhiệm xử lý.

Giá trị của RPO và RTO nằm ở khả năng ra quyết định: đầu tư vào đâu, chấp nhận mất dữ liệu nào, khi nào chuyển sang vùng dự phòng và bằng chứng nào đủ để mở dịch vụ trở lại. Kiểm thử khôi phục biến những mục tiêu đó thành năng lực vận hành có thể quan sát và lặp lại.