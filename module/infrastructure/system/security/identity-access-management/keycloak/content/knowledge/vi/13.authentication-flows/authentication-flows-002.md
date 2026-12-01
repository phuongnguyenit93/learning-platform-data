# Flow, subflow, execution và thứ tự thực hiện

Trong Keycloak, một authentication flow không đơn thuần là danh sách màn hình được hiển thị từ trên xuống dưới. Nó là một cây các bước xác thực và nhánh xử lý. Mỗi bước được xét trong phạm vi cha của nó, theo requirement, trạng thái hiện tại và kết quả của các bước liên quan.

Vì vậy, hai cấu hình có cùng các authenticator nhưng khác cách lồng subflow có thể tạo ra hai chính sách đăng nhập khác hẳn nhau. Đổi một bước từ Required sang Alternative cũng không chỉ làm bước đó trở thành “không bắt buộc”. Nó thay đổi cách Keycloak quyết định một nhóm đã đạt yêu cầu hay chưa.

Bài học giải thích cách đọc và thiết kế cây flow trong nền tảng quản lý danh tính Keycloak, sử dụng ví dụ trung lập về ngôn ngữ và framework. Mục tiêu là suy được đường đi thực tế của một lượt xác thực, thay vì chỉ nhận biết tên các hàng trong giao diện quản trị.

## 1. Bốn khái niệm cần tách biệt

### Flow: một định nghĩa quy trình

Flow là một vùng chứa các bước và nhóm bước cho một ngữ cảnh xác thực. Keycloak có những ngữ cảnh khác nhau như đăng nhập trình duyệt, đăng ký, khôi phục thông tin xác thực hoặc xử lý đăng nhập qua nhà cung cấp danh tính.

Một flow có thể là điểm vào được hệ thống chọn cho một loại yêu cầu. Việc tạo ra định nghĩa flow chưa làm mọi yêu cầu đăng nhập tự động sử dụng nó. Cần xem cách flow được chọn hoặc gắn với ngữ cảnh đang xét.

Trong bài này, các ví dụ chủ yếu là flow dành cho đăng nhập trình duyệt. Không suy rằng một bước hiển thị form trình duyệt có thể dùng nguyên dạng cho mọi loại giao thức hoặc luồng xác thực khác.

### Subflow: nhóm lồng bên trong cây

Subflow là một nhóm có các phần tử con, giúp biểu diễn phạm vi chính sách. Nó được đặt trong flow cha và có requirement tại vị trí đó. Các phần tử bên trong lại có requirement riêng đối với subflow này.

Điểm quan trọng là **cấp cha trực tiếp**. Một OTP Form Required nằm trong subflow Alternative không có nghĩa OTP luôn chạy ở mọi lượt đăng nhập. Nó bắt buộc khi nhánh cha tương ứng thực sự được thực hiện và yêu cầu bước đó.

### Execution: một vị trí thực thi

Execution thể hiện một bước được cấu hình trong flow. Với một bước authenticator, nó gắn logic thực thi với requirement, vị trí và cấu hình tương ứng. Ví dụ có thể là kiểm tra cookie SSO, hiển thị form tên người dùng và mật khẩu, hoặc xác thực OTP.

Một loại authenticator không đồng nhất với một execution cụ thể. Cùng một loại có thể xuất hiện ở các vị trí khác nhau với cấu hình hoặc phạm vi khác nhau. Khi phân tích sự cố, chỉ nói “OTP là Required” chưa đủ; phải nói OTP nào, ở subflow nào và subflow cha có requirement gì.

### Thứ tự: quan hệ thực hiện trong một phạm vi

Các execution và subflow có thứ tự trong nhóm cha. Thứ tự quyết định bước nào được xét trước, nhưng còn chịu quy tắc của requirement và hành vi của authenticator. Không thể lấy tất cả các hàng đang hiển thị, bỏ qua thụt lề rồi đọc như một danh sách phẳng.

Tài liệu quản trị Keycloak mô tả flow như vùng chứa xác thực, màn hình và hành động; các hàng thụt lề thuộc subflow và có thể được thực hiện hay không tùy hành vi của cha. [Authentication flows trong Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

## 2. Đọc cây trước khi đọc thứ tự

Xét cây minh họa sau. Đây là ví dụ phục vụ học tập, không cam kết trùng nguyên dạng flow mặc định của mọi phiên bản Keycloak:

```text
Browser Lab
├── Cookie                              ALTERNATIVE
└── Interactive Forms                   ALTERNATIVE
    ├── Username Password Form          REQUIRED
    └── OTP When Configured              CONDITIONAL
        ├── Condition - User Configured  REQUIRED
        └── OTP Form                    REQUIRED
```

Có ba phạm vi:

| Phạm vi cha | Những phần tử ngang cấp trực tiếp |
|---|---|
| Browser Lab | Cookie, Interactive Forms |
| Interactive Forms | Username Password Form, OTP When Configured |
| OTP When Configured | Condition - User Configured, OTP Form |

Cookie và Username Password Form không ngang cấp. Interactive Forms và OTP Form cũng không ngang cấp. Đây là điều cần xác định trước khi áp dụng quy tắc Required hoặc Alternative.

Mỗi dòng trong cây có thể được mô tả bằng một đường dẫn:

```text
Browser Lab / Cookie
Browser Lab / Interactive Forms / Username Password Form
Browser Lab / Interactive Forms / OTP When Configured / OTP Form
```

Đường dẫn có ích hơn tên ngắn khi thảo luận một flow lớn có nhiều nhóm cùng dùng OTP, WebAuthn hoặc kiểm tra điều kiện.

Trong giao diện quản trị, tên hiển thị và thụt lề giúp đọc cấu trúc. Đừng chỉ dựa vào tên nhóm như “MFA Required” để suy chính sách; tên là nhãn cho con người, requirement và cây thực tế mới điều khiển đường đi.

## 3. Requirement quyết định cách một cấp đạt yêu cầu

| Requirement | Cách hiểu |
|---|---|
| REQUIRED | Các phần tử bắt buộc trong phạm vi phải hoàn tất thành công |
| ALTERNATIVE | Một phương án thành công có thể đủ cho nhóm các phương án thay thế |
| DISABLED | Phần tử bị loại khỏi việc thực hiện và đánh giá thành công |
| CONDITIONAL | Chỉ dành cho subflow; quyết định có áp dụng nhóm đó dựa trên các condition |

Theo quy tắc Keycloak, nếu cùng cấp có các phần tử Required cần thực hiện, các phần tử Alternative ở cấp ấy không được dùng như một chuỗi phương án bổ sung. Subflow Conditional có các condition đều đúng hoạt động như Required; một condition sai làm nhóm hoạt động như Disabled. [Quy tắc requirement của Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

### Required không có nghĩa luôn hiện màn hình

Một execution Required có thể kiểm tra trạng thái hoặc thực hiện một hành động mà không cần hiển thị form. Việc bắt buộc thành công và việc có màn hình tương tác là hai thuộc tính khác nhau.

Ngoài ra, Required còn phụ thuộc cha có được thực hiện hay không. Nếu cha đã bị bỏ qua vì một nhánh Alternative khác thành công, các bước Required bên trong cha đó không trở thành nghĩa vụ độc lập ở bên ngoài.

### Alternative không có nghĩa “thích thì bỏ qua”

Trong một nhóm các phương án thay thế, hệ thống vẫn cần một đường hợp lệ để nhóm đạt yêu cầu. Chọn Alternative không phải cách tự động cho phép tất cả người dùng bỏ qua một bước xác thực.

Alternative cũng không bảo đảm khi người dùng nhập sai một thông tin xác thực, Keycloak sẽ tự thử mọi nhánh còn lại. Kết quả thất bại, form challenge và việc cho chọn phương thức khác còn phụ thuộc authenticator và cấu hình.

### Conditional không có nghĩa “sai thì chặn”

Một điều kiện sai thường làm subflow Conditional không được áp dụng. Nó không tự biến thành kết quả từ chối toàn bộ đăng nhập.

Ví dụ, nhóm “MFA cho người có role operator” chứa condition kiểm tra role và OTP. Người không có role có thể đi tiếp mà không qua nhóm này. Nếu mục tiêu là từ chối người không có role, cần thiết kế nhánh từ chối rõ ràng; không dùng điều kiện kích hoạt MFA như một quy tắc từ chối ngầm.

### Disabled không có nghĩa đã xóa cấu hình

Một bước Disabled vẫn có thể hiện diện trong định nghĩa nhưng không tham gia vào đường xác thực như bước đang bật. Khi bật lại, cấu hình cũ của nó có thể vẫn có tác động. Vì vậy, cần kiểm tra cả cấu hình lẫn requirement khi khôi phục một bước.

## 4. Theo dấu ba lượt đăng nhập trên cùng một cây

Quay lại cây Browser Lab. Giả sử chỉ xét những cơ chế được vẽ trong cây, không có yêu cầu nâng mức xác thực hoặc chính sách khác làm thay đổi đường đi.

### Trường hợp A: cookie SSO đáp ứng yêu cầu

1. Keycloak xét Cookie ở cấp Browser Lab.
2. Cookie xác nhận được trạng thái đăng nhập phù hợp.
3. Cấp trên có một phương án Alternative thành công.
4. Interactive Forms không cần chạy.
5. Các bước mật khẩu và OTP bên trong Interactive Forms không được thực hiện ở lượt này.

Điểm kết luận là nhánh Forms đã được bỏ qua. Không nên ghi log phân tích thành “OTP Required bị Keycloak bỏ qua sai” khi OTP nằm trong một nhánh cha không được chọn.

Tuy nhiên, từ việc Cookie thành công không thể tự suy phiên SSO đã đạt một mức MFA cụ thể. Yêu cầu về độ mới xác thực, mức bảo đảm hoặc step-up cần được biểu diễn và kiểm chứng bằng cơ chế tương ứng; chỉ nhìn thấy OTP trong một nhánh không chứng minh mọi lần dùng SSO đều đi qua OTP.

### Trường hợp B: không có cookie SSO, người dùng đã có OTP

1. Cookie không xác thực được bằng trạng thái SSO hiện có.
2. Keycloak đi vào Interactive Forms như một phương án còn phù hợp.
3. Username Password Form yêu cầu người dùng chứng minh danh tính bằng mật khẩu.
4. Sau khi bước đó thành công, người dùng đã được xác định cho các bước tiếp theo.
5. Condition - User Configured nhận thấy thông tin xác thực OTP cần thiết đã được cấu hình trong ngữ cảnh ví dụ.
6. Subflow OTP When Configured được áp dụng.
7. OTP Form phải hoàn tất thành công để nhánh Forms hoàn tất.

Ở đây, OTP là Required bên trong nhóm đã được kích hoạt. Việc mật khẩu đúng chưa đủ để kết thúc nhánh Forms.

### Trường hợp C: không có cookie SSO, người dùng chưa có OTP

1. Keycloak đi vào Interactive Forms.
2. Username Password Form hoàn tất thành công.
3. Condition - User Configured không thỏa với cấu hình OTP của ví dụ.
4. Nhóm OTP When Configured được bỏ qua.
5. Nhánh có thể hoàn tất mà không yêu cầu OTP nếu không có yêu cầu khác.

Cây này thể hiện “hỏi OTP khi người dùng đã cấu hình”, không thể tự được coi là “bắt buộc mọi người dùng phải có MFA”. Nếu chính sách yêu cầu tất cả người dùng phải đăng ký yếu tố thứ hai, cần thêm chính sách đăng ký hoặc đường xử lý thích hợp.

### Bảng tổng hợp

| Điều kiện ban đầu | Nhánh tương tác | Mật khẩu | OTP theo cây ví dụ |
|---|---|---|---|
| SSO đáp ứng yêu cầu | Không cần chạy | Không hỏi lại | Không hỏi lại ở nhánh này |
| Không SSO, đã cấu hình OTP | Chạy | Bắt buộc | Bắt buộc sau mật khẩu |
| Không SSO, chưa cấu hình OTP | Chạy | Bắt buộc | Nhóm điều kiện bị bỏ qua |
| Không SSO, mật khẩu sai | Chưa đạt | Thất bại hoặc tiếp tục challenge theo cơ chế | Không được coi như đã vượt qua mật khẩu |

## 5. Thứ tự thực hiện còn bao gồm việc tạm dừng và tiếp tục

Một execution không nhất thiết bắt đầu và kết thúc trong cùng một HTTP request. Nó có thể trả về một challenge, chẳng hạn form đăng nhập, yêu cầu OTP hoặc một bước chuyển sang hệ thống xác thực khác.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant B as Trình duyệt
    participant K as Bộ xử lý flow Keycloak
    U->>B: Mở ứng dụng cần đăng nhập
    B->>K: Bắt đầu xác thực
    K->>K: Chọn flow và xét nhánh phù hợp
    K-->>B: Challenge nhập tên người dùng/mật khẩu
    U->>B: Gửi thông tin xác thực
    B->>K: Tiếp tục lượt xác thực
    K->>K: Xác minh, đánh dấu bước hoàn tất
    K->>K: Xét subflow điều kiện
    K-->>B: Challenge OTP nếu nhóm được áp dụng
    U->>B: Gửi OTP
    B->>K: Tiếp tục lượt xác thực
    K->>K: Hoàn tất các nghĩa vụ còn lại
    K-->>B: Kết quả xác thực theo giao thức
```

Vì vậy, thứ tự cấu hình là thứ tự logic, không phải lịch gửi mọi màn hình cùng lúc. Trạng thái của lượt xác thực giúp Keycloak biết bước nào đang chờ tương tác và bước nào đã hoàn tất.

Một challenge đang hiển thị không đồng nghĩa execution đã thành công. Người dùng còn có thể nhập sai, bỏ dở, hết thời gian hoặc chọn đường khác được hỗ trợ.

Các sự kiện như làm mới trang, mở thêm tab hoặc dùng nút Back cần được kiểm tra theo cơ chế phiên xác thực. Không suy việc trang OTP xuất hiện hai lần có nghĩa trong cây có hai execution OTP; có thể đó là lặp challenge, phiên xác thực khác hoặc trạng thái tương tác chưa hoàn tất.

## 6. Thứ tự cần tuân theo phụ thuộc dữ liệu

Một số bước chỉ có nghĩa sau khi đã biết người dùng. Ví dụ, kiểm tra role, thuộc tính người dùng hoặc loại credential đã đăng ký cần ngữ cảnh danh tính phù hợp.

Nếu đặt những bước ấy trước phần xác định người dùng, quản trị viên có thể gặp:

- Điều kiện không có đủ dữ liệu để đánh giá như kỳ vọng.
- Authenticator không thể xử lý vì người dùng chưa được xác định.
- Người dùng bị đưa vào một đường không phù hợp với trạng thái credential.
- Một kiểm tra bảo mật chỉ chạy ở nhánh này nhưng bị bỏ qua ở nhánh khác.

Cần phân biệt việc **xác định người dùng** và **chứng minh người dùng**. Một form nhận username có thể xác định tài khoản mà chưa chứng minh người gửi có quyền sử dụng tài khoản đó. Không dùng kết quả tra cứu tài khoản thay cho xác thực.

Khi thiết kế, ghi phụ thuộc theo dạng:

```text
Kiểm tra credential đã cấu hình
  cần: người dùng đã được xác định theo đúng ngữ cảnh

Yêu cầu OTP để hoàn tất xác thực
  cần: nhánh cha đang được áp dụng và có yếu tố đầu tiên phù hợp

Kiểm tra chính sách phiên của người dùng
  cần: danh tính đã rõ và vị trí kiểm tra đúng với các đường đăng nhập
```

Danh sách phụ thuộc giúp giải thích vì sao kéo một hàng lên trên có thể làm thay đổi bảo mật, dù requirement vẫn giữ nguyên.

## 7. Dùng subflow để đặt đúng dấu ngoặc chính sách

Có thể dùng biểu thức logic để hỗ trợ suy nghĩ, miễn là nhớ rằng flow còn có challenge và hành vi authenticator.

Giả sử yêu cầu nghiệp vụ là một trong hai cách:

```text
Phương thức passwordless
HOẶC
(Mật khẩu VÀ OTP)
```

Cách biểu diễn khái niệm là:

```text
Choice of Authentication Methods
├── Passwordless Path                ALTERNATIVE
│   └── Xác thực passwordless        REQUIRED
└── Password and OTP Path            ALTERNATIVE
    ├── Kiểm tra mật khẩu            REQUIRED
    └── Kiểm tra OTP                 REQUIRED
```

Các nhãn bước ở ví dụ này mô tả trách nhiệm, không phải danh sách provider để sao chép nguyên vào Admin Console. Cần chọn authenticator thực tế, ngữ cảnh xác định người dùng và chính sách credential phù hợp khi triển khai.

Điều quan trọng là hai nhánh bên ngoài thay thế nhau; trong nhánh mật khẩu, hai bước đều bắt buộc. Subflow tạo ra dấu ngoặc bao quanh cặp mật khẩu và OTP.

### Sai lầm khi làm phẳng các phương thức

```text
Authentication Methods
├── Kiểm tra mật khẩu                ALTERNATIVE
├── Kiểm tra OTP                     ALTERNATIVE
└── Xác thực passwordless            ALTERNATIVE
```

Cây phẳng không còn biểu diễn cặp “mật khẩu và OTP”. Một phương án Alternative thành công có thể đủ ở cấp đó. Ngoài ra, bước OTP còn có thể thiếu ngữ cảnh người dùng nếu chưa có bước xác định phù hợp.

### Sai lầm khi trộn requirement ở cùng cấp

```text
Browser Lab
├── Cookie                           ALTERNATIVE
├── Username Password Form           REQUIRED
└── OTP Form                         REQUIRED
```

Không đọc cây này thành “thử Cookie trước; nếu không được thì bắt buộc mật khẩu và OTP”. Required và Alternative ở cùng cấp không tạo ra mẫu fallback như vậy. Cần nhóm các bước bắt buộc vào một subflow rồi đặt nhóm đó trong quan hệ Alternative với Cookie nếu đó là chính sách mong muốn.

Sau khi sửa cây, phải xem lại cả ý nghĩa của Cookie: nó cho phép tái sử dụng phiên nào và có đáp ứng yêu cầu hiện tại hay không.

## 8. Đọc condition như cổng kích hoạt một nhóm

Condition là một execution đặc biệt dùng đánh giá điều kiện cho subflow Conditional. Nó không nhất thiết chứng minh người dùng sở hữu thêm yếu tố xác thực.

Ví dụ khái niệm:

```text
Interactive Login
├── Username Password Form           REQUIRED
└── Extra Verification for Operators CONDITIONAL
    ├── Condition - User Role        REQUIRED
    └── OTP Form                     REQUIRED
```

Cấu hình condition được đặt để nhận biết role mục tiêu. Cây trên cần được đọc thành:

```text
Sau khi hoàn tất bước mật khẩu,
ếu điều kiện role của nhóm thỏa,
thì phải hoàn tất OTP của nhóm.
```

Không đọc thành:

```text
Chỉ người có role mới được đăng nhập.
```

Nếu không có role, condition có thể làm nhóm không áp dụng và người dùng vẫn đi tiếp theo các nghĩa vụ còn lại.

Khi có nhiều condition trong cùng nhóm, cần xác định quan hệ đánh giá của chúng. Trong cơ chế conditional được mô tả ở Keycloak, tất cả condition phải thỏa để nhóm được áp dụng. Không đặt hai condition vào cùng nhóm rồi suy chúng là lựa chọn OR.

Một nhóm Conditional không có condition phù hợp cũng không phải cách viết “luôn chạy”. Cần tạo subflow với requirement thể hiện đúng ý định và kiểm tra cấu hình theo phiên bản đang dùng.

Nếu muốn từ chối theo điều kiện, nên biểu diễn điều kiện kích hoạt nhánh từ chối và hành động từ chối một cách tường minh. Việc thiết kế chính sách cho phép hoặc từ chối cần có các ca đối chứng, đặc biệt người thiếu role, thiếu attribute hoặc chưa có credential.

## 9. Flow được định nghĩa chưa chắc là flow được sử dụng

Trước khi phân tích một đường đi bất thường, xác nhận chính xác flow mà yêu cầu đã chọn. Một realm có thể có nhiều định nghĩa với tên gần giống nhau, các bản sao phục vụ thử nghiệm hoặc lựa chọn khác theo ngữ cảnh client và chính sách.

Quy trình kiểm tra nên là:

1. Xác định realm và client đang gửi yêu cầu.
2. Xác định loại yêu cầu: đăng nhập trình duyệt, luồng khác, hay một giai đoạn của identity brokering.
3. Kiểm tra binding hoặc cơ chế chọn flow thực tế.
4. Mở đúng flow đã chọn và dựng lại cây từ cấp gốc.
5. Kiểm tra cấu hình execution ở đường đi liên quan.
6. Đối chiếu với trạng thái phiên và credential của người dùng thử nghiệm.

Đừng sửa một flow mang tên `browser-test` rồi kết luận Keycloak không áp dụng thay đổi nếu client vẫn đi qua flow khác.

Đăng nhập qua IdP bên ngoài còn có các giai đoạn riêng. Không giả định đặt một bước sau redirector trong Browser flow sẽ luôn làm nó chạy sau khi IdP hoàn tất. Với yêu cầu xử lý sau đăng nhập IdP, cần xem đúng flow dành cho giai đoạn broker đó. Tài liệu Keycloak mô tả Post Login Flow để bổ sung các hành động sau đăng nhập qua IdP. [Post login flow của Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

Đây là vấn đề chọn đúng quy trình trước khi xem thứ tự trong quy trình. Một cây được thiết kế đúng nhưng không nằm trên đường xác thực thực tế sẽ không bảo vệ được yêu cầu đang xét.

## 10. Không đồng nhất flow execution với required action

Execution trong authentication flow điều khiển các bước của quá trình đang xét. Required action là yêu cầu người dùng hoàn tất một hành động tài khoản, chẳng hạn cập nhật thông tin hoặc thiết lập credential, theo chính sách và thời điểm phù hợp.

Sự khác nhau này ảnh hưởng cách đọc kết quả:

- Thấy trang thiết lập OTP không đồng nghĩa người dùng vừa chứng minh một OTP đã được đăng ký từ trước.
- Có OTP Form Required không đủ để kết luận người thiếu OTP luôn bị từ chối.
- Một yếu tố thứ hai cần có ngữ cảnh yếu tố đầu tiên và chính sách đăng ký tương ứng.

Tài liệu Keycloak lưu ý rằng một số authenticator yếu tố thứ hai được đặt Required có thể dẫn đến việc người dùng thiết lập credential khi chưa có. Vì vậy, phải kiểm tra cả người đã có và chưa có credential khi đánh giá chính sách. [Lưu ý thiết kế authentication flow](https://www.keycloak.org/docs/latest/server_admin/).

Nếu yêu cầu nghiệp vụ là người dùng phải sở hữu một yếu tố đã được cấp trước đó, đó là yêu cầu khác với “cho thiết lập yếu tố ngay sau khi nhập mật khẩu”. Cây flow, required action và quy trình cấp credential phải cùng biểu diễn được ý định này.

## 11. Phương pháp thiết kế và kiểm chứng một cây flow

### Bắt đầu bằng câu chính sách

Ví dụ:

```text
Cho phép tái sử dụng phiên SSO đáp ứng yêu cầu.
Nếu phải xác thực tương tác, yêu cầu mật khẩu.
Với người đã có OTP theo chính sách mẫu, yêu cầu thêm OTP.
Không coi việc thiếu OTP là từ chối trong cấu hình mẫu này.
```

Viết chính sách bằng câu trước giúp phát hiện điều mà cây chưa mô tả, như yêu cầu MFA cho mọi người hoặc xử lý người chưa có credential.

### Chuyển thành cây có phạm vi rõ ràng

Với mỗi phần tử, ghi:

| Thuộc tính | Câu hỏi |
|---|---|
| Cha | Bước này được đánh giá trong nhóm nào? |
| Requirement | Nó bắt buộc, thay thế, điều kiện hay bị tắt? |
| Thứ tự | Nó cần đứng trước hoặc sau bước nào? |
| Tiền điều kiện | Người dùng, phiên hoặc credential nào phải được biết? |
| Kết quả | Thành công, challenge, không áp dụng hoặc thất bại dẫn đi đâu? |
| Phạm vi | Nhánh khác có thể hoàn tất mà không đi qua bước này không? |

### Kiểm tra đường đi bằng dữ liệu đối chứng

| Ca thử | Câu hỏi cần trả lời |
|---|---|
| Không có SSO, có OTP | Có đi qua mật khẩu rồi OTP đúng thứ tự không? |
| Không có SSO, chưa có OTP | Bỏ qua, thiết lập hay từ chối có đúng chính sách không? |
| SSO đang đáp ứng yêu cầu | Nhánh nào được tái sử dụng và nhánh nào không chạy? |
| Mật khẩu sai | Có đường nào được coi là thành công ngoài ý định không? |
| OTP sai hoặc bỏ dở | Nhánh có giữ nghĩa vụ chưa hoàn tất không? |
| Có và không có role điều kiện | Nhóm được bật hoặc bỏ qua đúng ý nghĩa không? |
| Có IdP bên ngoài | Bước sau broker có nằm đúng flow không? |
| Client hoặc ngữ cảnh khác | Có thực sự chọn cùng flow hay một flow khác? |

Khi thử thay đổi cây, cần ghi lại phiên bản định nghĩa, binding và trạng thái credential. Một lần đăng nhập vẫn dùng cookie SSO cũ có thể không đi qua nhánh vừa sửa, làm quản trị viên tưởng thay đổi không có tác dụng.

## 12. Cách chẩn đoán nhanh từ triệu chứng

| Triệu chứng | Điểm cần kiểm tra |
|---|---|
| OTP Required nhưng không thấy hỏi | Cha có bị bỏ qua bởi nhánh khác hoặc condition không? |
| SSO không còn được dùng sau khi thêm bước | Có trộn Required với Alternative ở cùng cấp không? |
| Người thiếu role vẫn đăng nhập được | Condition đang kích hoạt nhóm hay thực sự có nhánh từ chối? |
| Người chưa có OTP vẫn vào được | Condition - User Configured có làm nhóm bị bỏ qua không? |
| Điều kiện không biết tài khoản | Bước đã chạy trước khi có đủ ngữ cảnh người dùng chưa? |
| Đăng nhập IdP xong thiếu bước kiểm tra | Đang dùng đúng giai đoạn broker và flow liên quan chưa? |
| Sửa flow nhưng hành vi không đổi | Binding, lựa chọn client, SSO hiện hữu và đúng bản flow |
| Cùng tên bước nhưng hành vi khác | Cấu hình execution, đường dẫn cha và requirement tại từng vị trí |

Để đọc một flow chính xác, hãy đọc cây từ cấp gốc, xác định các phần tử ngang cấp, áp dụng requirement trong đúng phạm vi rồi theo dõi trạng thái của từng bước qua các lượt tương tác. Thứ tự các hàng chỉ có ý nghĩa đầy đủ khi đi cùng cấu trúc subflow, điều kiện và ngữ cảnh xác thực thực tế.