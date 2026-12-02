# Password manager compatibility

Password manager là ứng dụng hoặc tính năng của trình duyệt giúp người dùng tạo, lưu và tự động điền thông tin đăng nhập. Khi một website tương thích tốt, người dùng có thể dùng mật khẩu dài, ngẫu nhiên và riêng cho từng tài khoản mà không phải ghi nhớ hay nhập lại thủ công. Điều này hỗ trợ trực tiếp mục tiêu của module: bảo vệ luồng đăng nhập và xác minh mật khẩu an toàn.

Website không cần truy cập vào kho mật khẩu của người dùng. Trình quản lý mật khẩu điền giá trị vào biểu mẫu; trình duyệt gửi thông tin đăng nhập qua kết nối HTTPS; máy chủ xác minh mật khẩu bằng password hash đã lưu. Kho mật khẩu trên thiết bị và password hash trên máy chủ là hai lớp lưu trữ khác nhau, mỗi lớp có trách nhiệm bảo vệ riêng.

## Trình quản lý mật khẩu nhận diện biểu mẫu như thế nào?

Các trình quản lý mật khẩu thường kết hợp nhiều tín hiệu để nhận biết một biểu mẫu: cấu trúc `form`, loại trường nhập, nhãn hiển thị, thuộc tính `name` và `id`, thứ tự các trường, tên miền của trang và giá trị `autocomplete`. Không phải trình quản lý nào cũng suy luận giống nhau. HTML có ngữ nghĩa rõ ràng giúp trình duyệt và nhiều công cụ nhận diện biểu mẫu ổn định hơn.

Hãy dùng các phần tử biểu mẫu chuẩn:

- Trường tài khoản dùng `type="text"` hoặc `type="email"`; gắn `autocomplete="username"`, kể cả khi người dùng đăng nhập bằng địa chỉ email.
- Trường mật khẩu khi đăng nhập dùng `type="password"` và `autocomplete="current-password"`.
- Trường tạo, đổi hoặc đặt lại mật khẩu dùng `type="password"` và `autocomplete="new-password"`.
- Mỗi trường cần có nhãn nhìn thấy được, liên kết với trường bằng `label for` và `id`.
- Dùng `name` ổn định để gửi dữ liệu lên máy chủ; không đổi tên trường theo mỗi lần render nếu không có lý do nghiệp vụ.

Ví dụ biểu mẫu đăng nhập:

```html
<form action="/login" method="post">
  <label for="login-username">Email hoặc tên đăng nhập</label>
  <input
    id="login-username"
    name="username"
    type="text"
    autocomplete="username"
    required
  >

  <label for="login-password">Mật khẩu</label>
  <input
    id="login-password"
    name="password"
    type="password"
    autocomplete="current-password"
    required
  >

  <button type="submit">Đăng nhập</button>
</form>
```

Ví dụ biểu mẫu tạo tài khoản:

```html
<form action="/register" method="post">
  <label for="register-email">Email</label>
  <input
    id="register-email"
    name="email"
    type="email"
    autocomplete="username"
    required
  >

  <label for="register-password">Tạo mật khẩu</label>
  <input
    id="register-password"
    name="password"
    type="password"
    autocomplete="new-password"
    required
  >

  <button type="submit">Tạo tài khoản</button>
</form>
```

Các giá trị `autocomplete` mô tả mục đích của trường, không phải lệnh buộc trình duyệt phải tự điền. `username` có thể đại diện cho email, số điện thoại hoặc tên tài khoản mà hệ thống dùng để xác định người dùng. Nếu biểu mẫu có mã xác minh một lần, có thể dùng `autocomplete="one-time-code"` cho trường mã đó; không gắn token này vào trường mật khẩu.

## Giữ luồng đăng ký, đăng nhập và đổi mật khẩu nhất quán

Ở bước đăng ký, `new-password` báo cho trình quản lý biết đây là mật khẩu mới. Nhiều công cụ có thể đề xuất tạo mật khẩu ngẫu nhiên và hỏi người dùng có muốn lưu thông tin đăng nhập sau khi gửi biểu mẫu hay không. Đừng ngăn hành vi này bằng cách thay trường nhập ngay trước khi gửi hoặc xóa giá trị theo cách làm mất khả năng nhận diện biểu mẫu.

Ở bước đăng nhập, dùng `current-password`. Khi đăng nhập thất bại, giữ nguyên cấu trúc và định danh trường để người dùng có thể thử lại hoặc chọn một thông tin đăng nhập khác. Có thể giữ lại tên tài khoản để giảm thao tác; không đưa mật khẩu vào thông báo lỗi, URL, log hoặc dữ liệu phân tích.

Ở màn hình đổi mật khẩu, gắn `current-password` cho mật khẩu hiện tại và `new-password` cho mật khẩu mới. Nếu có trường xác nhận, trường đó cũng nên mô tả rõ là xác nhận mật khẩu mới và được xử lý nhất quán với trường mật khẩu mới. Một số trình quản lý sẽ điền cả hai trường; máy chủ vẫn phải kiểm tra hai giá trị khớp nhau trước khi cập nhật.

Ở màn hình đặt lại mật khẩu sau khi người dùng xác thực bằng liên kết hoặc mã đặt lại, trường mật khẩu mới vẫn dùng `new-password`. Không yêu cầu người dùng tự nghĩ ra một mật khẩu hoàn toàn mới nếu trình quản lý có thể tạo và lưu một mật khẩu mạnh.

Nếu luồng đăng nhập chia thành nhiều trang, hãy cung cấp tín hiệu đúng ở từng trang: trang nhập tài khoản dùng `username`, trang nhập mật khẩu dùng `current-password`. Giữ nhãn, `name` và `id` dễ hiểu, ổn định. Nếu xác thực diễn ra trên một tên miền hoặc nhà cung cấp danh tính khác, cần kiểm thử hành vi lưu và tự điền trên tên miền thực tế; trình quản lý có thể xem mỗi origin là một website riêng.

## Những cách triển khai thường làm hỏng tự động điền

Một số kỹ thuật giao diện có thể khiến trình quản lý không nhận diện được trường hoặc không lưu được thông tin:

- Không chặn dán bằng sự kiện bàn phím, không vô hiệu hóa menu ngữ cảnh và không bắt người dùng nhập từng ký tự. Dán mật khẩu từ trình quản lý là thao tác hợp lệ.
- Không đặt `autocomplete="off"` lên biểu mẫu đăng nhập hoặc trường mật khẩu với mục đích ngăn lưu và tự điền. Hãy mô tả đúng loại thông tin bằng token phù hợp.
- Không dùng `div` giả làm trường nhập. Dùng `input` chuẩn với `type="password"` và nhãn truy cập được.
- Không tạo trường mật khẩu giả hoặc trường ẩn để đánh lừa trình quản lý. Cách này có thể khiến công cụ điền nhầm trường.
- Không thay thế toàn bộ phần tử `input` mỗi khi trạng thái giao diện thay đổi. Giữ phần tử và các thuộc tính nhận diện ổn định trong suốt tương tác.
- Không chèn thêm trường mật khẩu ẩn hoặc nhiều trường có cùng vai trò nếu không cần thiết. Nếu có nhiều bước, chỉ hiển thị trường phù hợp với bước hiện tại.
- Không bắt buộc người dùng phải tắt trình quản lý mật khẩu, cài một tiện ích riêng hoặc nhập mật khẩu theo một thứ tự bất thường.
- Không gửi mật khẩu qua query string hoặc URL. Biểu mẫu đăng nhập phải gửi bằng `POST` qua HTTPS.

Tính năng hiện/ẩn mật khẩu có thể hữu ích cho người dùng. Nên dùng một nút có tên truy cập được để đổi thuộc tính `type` của chính trường hiện tại giữa `password` và `text`. Tránh xóa rồi tạo lại trường nhập, vì việc thay thế phần tử có thể làm gián đoạn tự động điền hoặc khiến trình quản lý không còn nhận diện được trường.

Nếu ứng dụng dùng JavaScript để xử lý biểu mẫu, vẫn nên giữ cấu trúc HTML chuẩn và hành vi gửi biểu mẫu có thể dự đoán. Không ngăn sự kiện submit nếu ứng dụng không thực sự cần xử lý tùy chỉnh; khi cần xử lý, hãy bảo đảm giá trị được lấy từ đúng trường, không bị biến đổi và lỗi phía máy chủ được hiển thị rõ ràng.

## Bảo toàn chính xác mật khẩu trước khi băm

Trình quản lý mật khẩu có thể tạo chuỗi dài, ngẫu nhiên, có dấu cách hoặc chứa ký tự Unicode. Hệ thống cần tiếp nhận và xác minh đúng giá trị mà người dùng đã chọn. Không tự ý:

- cắt bỏ khoảng trắng ở đầu hoặc cuối;
- đổi chữ hoa thành chữ thường;
- loại bỏ dấu cách hoặc ký tự đặc biệt;
- thay thế ký tự Unicode;
- cắt chuỗi theo giới hạn độ dài quá thấp;
- áp dụng quy tắc biến đổi khác nhau giữa lúc đăng ký và lúc đăng nhập.

Tên tài khoản có thể cần chuẩn hóa theo quy tắc riêng để tra cứu tài khoản. Không áp dụng quy tắc chuẩn hóa đó cho mật khẩu. Mật khẩu là dữ liệu bí mật cần được xử lý nhất quán từ lúc nhận đầu vào đến lúc xác minh hash.

Hãy thống nhất cách mã hóa chuỗi, thường là UTF-8, và cách đo giới hạn đầu vào giữa frontend, backend và thư viện băm. Số ký tự người dùng nhìn thấy không luôn bằng số byte sau khi mã hóa. Nếu hệ thống có chính sách chuẩn hóa Unicode, chính sách đó phải được định nghĩa rõ và áp dụng giống hệt khi tạo hash, xác minh và nâng cấp hash; không âm thầm thay đổi hành vi đối với tài khoản cũ.

Đặt giới hạn tối đa đủ rộng để hỗ trợ mật khẩu do trình quản lý tạo. Tránh giới hạn thấp trong thuộc tính `maxlength` hoặc trong API. Kiểm tra giới hạn ở cả frontend và backend, đồng thời trả lỗi dễ hiểu nếu đầu vào vượt giới hạn thực sự của hệ thống. Đặc biệt, nhiều triển khai bcrypt có giới hạn đầu vào 72 byte; cách thư viện xử lý phần vượt giới hạn có thể khác nhau, chẳng hạn từ chối hoặc cắt bớt. Nếu đang dùng bcrypt, phải kiểm tra chính xác hành vi của thư viện và không âm thầm xác minh trên một chuỗi đã bị cắt. Khi cần hỗ trợ mật khẩu dài hơn, hãy lập kế hoạch chuyển sang cấu hình thuật toán phù hợp như Argon2id theo quy trình nâng cấp hash của hệ thống.

Sau khi nhận mật khẩu, máy chủ phải xác minh bằng password hashing chuyên dụng với salt riêng cho từng tài khoản và chi phí tính toán phù hợp, chẳng hạn Argon2id hoặc thuật toán tương thích đang được hệ thống hỗ trợ. Password manager không cần biết thuật toán, salt hay hash. Máy chủ không lưu mật khẩu dạng rõ, không mã hóa thuận nghịch để lấy lại mật khẩu và không ghi giá trị mật khẩu vào log. Khi đăng nhập thành công, hệ thống chỉ cần xác minh mật khẩu và có thể nâng cấp hash theo chính sách đã cấu hình.

## Kiểm thử tương thích trước khi phát hành

Kiểm thử cần bao phủ toàn bộ vòng đời thông tin đăng nhập, không chỉ việc trình duyệt có điền được một trường hay không. Thực hiện trên các trình duyệt desktop và mobile mà sản phẩm hỗ trợ, kết hợp tính năng quản lý mật khẩu tích hợp và một số trình quản lý phổ biến.

| Luồng | Điều cần xác nhận |
|---|---|
| Đăng ký | Trình quản lý nhận diện trường tài khoản và mật khẩu mới, đề xuất tạo mật khẩu và lưu thông tin sau khi đăng ký thành công. |
| Đăng nhập | Trình quản lý tìm đúng tài khoản theo website, điền tên đăng nhập và mật khẩu hiện tại. |
| Nhiều tài khoản | Người dùng chọn được đúng thông tin đăng nhập khi có nhiều tài khoản trên cùng website. |
| Đổi mật khẩu | Mật khẩu hiện tại và mật khẩu mới được điền vào đúng trường; thông tin đã lưu được cập nhật sau khi đổi thành công. |
| Đặt lại mật khẩu | Mật khẩu mới được nhận diện là thông tin cần lưu hoặc cập nhật. |
| Dán và hiện mật khẩu | Người dùng có thể dán mật khẩu, xem lại giá trị khi cần và gửi biểu mẫu bằng bàn phím hoặc thao tác thông thường. |
| Mật khẩu dài và Unicode | Giá trị được truyền nguyên vẹn, không bị cắt, đổi chữ hoa/thường hoặc biến đổi ngoài chính sách đã công bố. |
| Luồng nhiều bước | Trình quản lý vẫn nhận diện được tài khoản ở bước đầu và mật khẩu ở bước tiếp theo. |
| Lỗi xác thực | Thông báo lỗi rõ ràng; người dùng có thể thử lại hoặc chọn tài khoản khác mà biểu mẫu vẫn hoạt động. |

Khi kiểm thử, hãy quan sát cả thao tác của trình quản lý: tạo mật khẩu, điền, lưu mới, cập nhật bản ghi cũ và chọn giữa nhiều tài khoản. Một trường hợp “đã tự điền được” chưa chứng minh luồng đổi mật khẩu hoặc đặt lại mật khẩu hoạt động đúng.

Có thể dùng danh sách kiểm tra sau trong review giao diện:

- [ ] Trường tài khoản có nhãn rõ ràng và `autocomplete="username"`.
- [ ] Trường đăng nhập dùng `type="password"` và `autocomplete="current-password"`.
- [ ] Trường tạo, đổi hoặc đặt lại mật khẩu dùng `autocomplete="new-password"`.
- [ ] Các trường có `id`, `name` và nhãn ổn định.
- [ ] Người dùng được phép dán và dùng trình quản lý mật khẩu.
- [ ] Giao diện không tạo trường giả, không chặn tự động điền và không xóa giá trị ngoài ý muốn.
- [ ] Mật khẩu được gửi qua HTTPS, không xuất hiện trong URL, log hoặc telemetry.
- [ ] Backend không cắt, trim hay biến đổi mật khẩu ngoài chính sách nhất quán đã công bố.
- [ ] Giới hạn đầu vào tương thích với thuật toán băm và được kiểm thử bằng mật khẩu dài.
- [ ] Đăng ký, đăng nhập, đổi mật khẩu và đặt lại mật khẩu đều được kiểm thử trên trình duyệt desktop và mobile hỗ trợ.

Tương thích với password manager là một phần của trải nghiệm đăng nhập an toàn. Biểu mẫu có ngữ nghĩa chuẩn giúp công cụ tự điền chính xác; việc bảo toàn nguyên vẹn mật khẩu giúp máy chủ xác minh đúng giá trị; password hashing có salt và chi phí phù hợp bảo vệ thông tin xác thực nếu cơ sở dữ liệu bị lộ. Ba phần này cần hoạt động cùng nhau để người dùng có thể sử dụng mật khẩu mạnh mà không gặp trở ngại không cần thiết.

