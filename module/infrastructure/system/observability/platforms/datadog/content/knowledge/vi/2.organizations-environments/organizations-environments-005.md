# Vai trò người dùng, nhóm và tài khoản dịch vụ

Một organization Datadog thường có nhiều người cùng làm việc: kỹ sư phát triển xem traces, nhóm trực xử lý cảnh báo, nhóm nền tảng quản lý Agent và các chương trình tự động gọi API. Nếu mọi người dùng chung một tài khoản hoặc mọi chương trình dùng khóa của quản trị viên, rất khó biết ai đã làm gì và khó thay đổi quyền mà không gây gián đoạn.

Để quản trị đúng, cần phân biệt **người dùng**, **vai trò**, **nhóm** và **tài khoản dịch vụ**. Người dùng và tài khoản dịch vụ là các định danh thực hiện hành động. Vai trò mô tả quyền được cấp. Nhóm giúp tổ chức con người, chủ sở hữu và trách nhiệm vận hành. Thông tin xác thực cho phép một định danh hoặc nguồn gửi dữ liệu chứng minh quyền truy cập theo cơ chế tương ứng.

Bài học này tập trung vào cách phối hợp những khái niệm đó trong Datadog, để cấp quyền phù hợp, quản lý tự động hóa và duy trì khả năng truy vết khi làm việc với metrics, logs, traces, dashboard và monitor.

## 1. Phân biệt các khái niệm nền tảng

| Khái niệm | Câu hỏi chính | Ví dụ minh họa |
|---|---|---|
| Người dùng | Người nào đang thực hiện hành động? | Kỹ sư trực vận hành |
| Vai trò | Định danh được phép thực hiện nhóm hành động nào? | Xem dữ liệu, quản lý monitor, quản trị một số cấu hình |
| Nhóm | Ai cùng chịu trách nhiệm cho một dịch vụ hoặc lĩnh vực? | Nhóm Learning Platform |
| Tài khoản dịch vụ | Chương trình nào cần một định danh độc lập với nhân sự? | Tác vụ CI gửi sự kiện triển khai |
| Khóa hoặc thông tin xác thực | Yêu cầu được xác thực bằng cách nào? | Khóa dùng bởi một chương trình gọi API |

Các khái niệm này liên quan với nhau nhưng không hoán đổi cho nhau.

Ví dụ, “Learning Platform” là nhóm chịu trách nhiệm cho dịch vụ. Điều đó không tự xác định mọi thành viên được sửa tất cả monitor, xem toàn bộ logs hay quản lý khóa. Những quyền đó cần được cấp qua cơ chế phù hợp.

Tương tự, tên một tài khoản dịch vụ không tự giới hạn quyền của nó. Tài khoản có tên “read-only-bot” vẫn có thể có quyền rộng nếu cấu hình thực tế được cấp rộng.

## 2. Người dùng: định danh cho một con người

### 2.1. Mỗi người nên có định danh riêng

Tài khoản cá nhân giúp:

- Áp dụng quyền theo công việc của từng người.
- Thay đổi hoặc thu hồi quyền khi trách nhiệm thay đổi.
- Gắn hoạt động quản trị với người thực hiện khi có dữ liệu ghi nhận tương ứng.
- Tránh việc chia sẻ mật khẩu hoặc thông tin xác thực giữa nhiều người.

Một tài khoản chung như “team-admin” khiến việc điều tra thay đổi khó hơn: cùng một tên có thể đại diện cho nhiều người, và thu hồi quyền của một người thường kéo theo việc thay đổi thông tin xác thực cho cả nhóm.

Đối với truy cập của con người, nên dùng cơ chế đăng nhập và bảo vệ tài khoản phù hợp với tổ chức. Khi có hệ thống danh tính tập trung, cần xác định rõ nơi quản lý vòng đời người dùng và cách thay đổi đó được phản ánh vào Datadog.

### 2.2. Tư cách thành viên organization là một phạm vi quan trọng

Một người có thể tham gia nhiều organization nhưng có quyền khác nhau ở từng nơi.

Ví dụ:

| Organization | Trách nhiệm của cùng một người |
|---|---|
| Organization sản phẩm A | Xem dữ liệu và quản lý monitor thuộc công việc được giao |
| Organization sản phẩm B | Chỉ xem một số dữ liệu phục vụ phối hợp |
| Organization thử nghiệm | Quản trị cấu hình phục vụ học tập |

Quyền tại một organization không nên được suy ra từ quyền tại organization khác. Khi xử lý lỗi “không sửa được monitor”, cần xác nhận người dùng đang ở đúng organization và có đúng quyền tại đó.

### 2.3. Đăng nhập được không đồng nghĩa có mọi quyền

Xác thực trả lời “đây là ai?”. Phân quyền trả lời “được làm gì?”.

Một người đăng nhập thành công có thể vẫn không được xem một loại dữ liệu, chỉnh một tài nguyên hoặc quản lý cấu hình. Đây có thể là hành vi đúng của chính sách, không phải lỗi đăng nhập.

## 3. Vai trò: tập hợp quyền theo công việc

Datadog sử dụng cơ chế quyền theo vai trò để quản trị những khả năng người dùng hoặc tài khoản được phép thực hiện. Các quyền cụ thể và khả năng tùy chỉnh cần được xác định theo cấu hình của organization.

Cách tiếp cận hữu ích là bắt đầu từ công việc cần làm, rồi ánh xạ sang quyền tương ứng. Không nên bắt đầu bằng việc cấp vai trò rộng nhất và chờ đến khi có vấn đề mới thu hẹp.

### 3.1. Tách quyền xem, sửa và quản trị

Ba nhóm trách nhiệm thường khác nhau:

- **Xem và điều tra:** đọc metrics, logs, traces hoặc dashboard trong phạm vi được phép.
- **Thay đổi tài nguyên vận hành:** tạo hay sửa monitor, dashboard hoặc cấu hình liên quan.
- **Quản trị tổ chức:** quản lý người dùng, quyền, thông tin xác thực hoặc cấu hình quan trọng.

Một kỹ sư cần tìm log để xử lý lỗi không nhất thiết cần quản lý người dùng. Một tác vụ tạo sự kiện triển khai không nhất thiết cần sửa monitor.

### 3.2. Vai trò nên phản ánh trách nhiệm ổn định

Ví dụ khái niệm:

| Vai trò theo công việc | Nhu cầu điển hình |
|---|---|
| Người xem vận hành | Đọc thông tin cần thiết để theo dõi và điều tra |
| Người vận hành dịch vụ | Điều tra và thay đổi một số tài nguyên vận hành được giao |
| Người quản trị nền tảng quan sát | Quản lý cấu hình thu thập và các thiết lập trong trách nhiệm |
| Người quản trị truy cập | Quản lý định danh và quyền theo quy trình |

Đây là mô hình thiết kế, không phải danh sách tên vai trò bắt buộc trong giao diện Datadog.

Cần kiểm tra từng quyền cụ thể thay vì chỉ đọc tên vai trò. Hai organization có thể đặt tên tương tự nhưng cấu hình khác nhau.

### 3.3. Quyền đối với dữ liệu và tài nguyên cần được xem đầy đủ

Một mô hình quyền có thể bao gồm nhiều lớp: vai trò, quyền trên tài nguyên và những hạn chế dữ liệu được hỗ trợ cho loại dữ liệu cụ thể.

Vì vậy, cần tránh hai suy luận:

- “Có quyền xem dashboard thì chắc chắn xem được mọi dữ liệu trong dashboard.”
- “Không sửa được dashboard thì chắc chắn không thể truy vấn dữ liệu của nó.”

Dashboard, dữ liệu bên dưới và hành động chỉnh sửa có thể có những cơ chế quyền khác nhau. Phải kiểm chứng theo tài khoản và tài nguyên thực tế.

Một biến dashboard được đặt sẵn theo môi trường không phải cơ chế cấp quyền. Nếu cần hạn chế dữ liệu production, phải xác định chính sách thực sự được áp dụng cho loại dữ liệu liên quan.

## 4. Nhóm: tổ chức trách nhiệm và sở hữu

### 4.1. Nhóm giúp mô tả ai chịu trách nhiệm

Nhóm có thể đại diện cho một đội sản phẩm, một chức năng nền tảng hoặc một đơn vị vận hành. Trong bối cảnh Datadog, việc gắn trách nhiệm với nhóm giúp người khác biết ai sở hữu dịch vụ và nên liên hệ với ai khi có vấn đề.

Ví dụ:

```text
Nhóm Learning Platform
  -> sở hữu learning-api
  -> phụ trách runbook đăng ký khóa học
  -> duy trì dashboard và monitor liên quan
```

Quyền thực thi những hành động cụ thể vẫn cần được cấu hình. “Sở hữu” trong tài liệu hoặc metadata không tự thay mọi lớp phân quyền.

### 4.2. Nhóm trong Datadog và nhóm ở hệ thống danh tính có thể khác nhau

Một tổ chức có thể có:

- Nhóm nhân sự ở hệ thống danh tính.
- Nhóm được dùng cho ánh xạ quyền.
- Nhóm trong Datadog dùng cho sở hữu và phối hợp.
- Nhóm trực hoặc kênh nhận cảnh báo.

Những nhóm này có thể liên kết theo cấu hình nhưng không nên mặc định luôn đồng nhất.

Nếu một người được thêm vào nhóm ở hệ thống danh tính, cần biết điều gì thực sự được đồng bộ: tư cách thành viên, vai trò hay thuộc tính khác. Nếu chưa có ánh xạ, thay đổi có thể không tạo ra quyền mong đợi.

### 4.3. Thành viên nhóm không tự bảo đảm nhận cảnh báo

Một monitor cần có cấu hình thông báo phù hợp. Chỉ ghi tên nhóm ở một nơi không chứng minh người trực sẽ nhận cảnh báo.

Cần xác định:

- Monitor gửi thông báo bằng cơ chế nào?
- Địa chỉ hoặc điểm nhận nào đang được dùng?
- Ai duy trì lịch trực hoặc danh sách nhận?
- Việc thay đổi thành viên nhóm có cập nhật nơi nhận không?
- Có kiểm thử thông báo theo quy trình được phép không?

Sở hữu dịch vụ, quyền sửa monitor và tuyến nhận thông báo là những trách nhiệm liên quan nhưng cần được xác nhận riêng.

## 5. Tài khoản dịch vụ: định danh cho chương trình

### 5.1. Tự động hóa cần danh tính độc lập với nhân sự

Một chương trình gọi API có vòng đời khác với một người. Chương trình có thể chạy liên tục hoặc theo lịch, trong khi người tạo nó có thể đổi nhóm hoặc rời tổ chức.

Tài khoản dịch vụ cung cấp một định danh không gắn với việc đăng nhập tương tác của một nhân viên cụ thể. Trong Datadog, tài khoản dịch vụ có thể được dùng để sở hữu application keys phục vụ tự động hóa, với quyền phù hợp được quản trị cho tài khoản đó.

Ví dụ:

- Tác vụ CI ghi nhận một sự kiện triển khai.
- Chương trình xuất một tập dữ liệu được phép.
- Công cụ đồng bộ cấu hình monitor trong phạm vi được giao.
- Tác vụ kiểm tra một trạng thái vận hành qua API.

Không nên dùng khóa cá nhân của quản trị viên làm thông tin xác thực mặc định cho mọi tác vụ.

### 5.2. Tài khoản dịch vụ vẫn cần chủ sở hữu là con người hoặc nhóm

“Tài khoản không phải con người” không có nghĩa “không ai chịu trách nhiệm”.

Một bản ghi quản trị tối thiểu nên trả lời:

| Thông tin | Ví dụ minh họa |
|---|---|
| Mục đích | Gửi sự kiện triển khai của learning-api |
| Định danh | svc-learning-deploy |
| Chủ sở hữu | Nhóm Learning Platform |
| Nơi sử dụng | Pipeline triển khai production |
| Quyền cần thiết | Chỉ những hành động API được công việc yêu cầu |
| Nơi lưu bí mật | Kho bí mật của hệ thống CI |
| Cách thay khóa | Cập nhật bí mật, kiểm chứng tác vụ, thu hồi khóa cũ |
| Điều kiện ngừng dùng | Pipeline hoặc dịch vụ bị loại bỏ |

Đây là mẫu quản trị trong bài học, không phải yêu cầu schema của Datadog.

### 5.3. Quyền nên theo mục đích của chương trình

Một tác vụ chỉ đọc dữ liệu không cần quyền sửa monitor. Một tác vụ đồng bộ monitor không nên có thêm quyền quản trị người dùng nếu công việc không yêu cầu.

Nếu hai chương trình có mục đích và phạm vi rất khác nhau, nên đánh giá việc dùng định danh hoặc thông tin xác thực tách biệt. Điều này giúp thu hồi và điều tra có phạm vi rõ hơn.

Tuy nhiên, tạo quá nhiều tài khoản mà không có chủ sở hữu cũng làm quản trị khó hơn. Đơn vị tách nên có lý do gắn với trách nhiệm, quyền và vòng đời thực tế.

## 6. API key, application key và định danh sử dụng

Thông tin xác thực cần được phân biệt theo chức năng. Với API của Datadog, API key và application key không phải hai tên cho cùng một thứ.

| Loại | Ý nghĩa khái quát | Điểm quản trị cần lưu ý |
|---|---|---|
| API key | Gắn yêu cầu hoặc nguồn gửi với organization theo cơ chế API tương ứng; thường xuất hiện trong đường gửi telemetry | Quản lý nguồn sử dụng, organization nhận và khả năng thu hồi |
| Application key | Gắn các thao tác API tương ứng với người dùng hoặc tài khoản dịch vụ và quyền của định danh đó | Quản lý chủ sở hữu, quyền và scope của khóa khi có cấu hình |
| Tham chiếu bí mật | Cách chương trình lấy thông tin xác thực từ nơi lưu an toàn | Không đưa giá trị bí mật vào mã nguồn hoặc đầu ra chẩn đoán |

Yêu cầu xác thực cụ thể phụ thuộc endpoint và loại sản phẩm. Không nên kết luận rằng một API key đơn lẻ cho phép mọi thao tác quản trị, hoặc mọi yêu cầu đều cần cùng một cặp khóa.

Khi dùng application key, cần xem quyền của định danh sở hữu cùng với phạm vi của khóa và các chính sách áp dụng. Một khóa không nên được hiểu là cách vượt qua quyền của chủ sở hữu.

### Ví dụ về vòng đời dễ gây lỗi

Một kỹ sư tạo application key cá nhân cho tác vụ báo cáo. Sau đó, tài khoản của kỹ sư bị vô hiệu hóa hoặc quyền bị thay đổi. Tác vụ có thể không còn thực hiện được thao tác trước đây.

Bản sửa bền vững là xác định danh tính phù hợp cho tự động hóa, cấp đúng quyền và cập nhật bí mật theo quy trình. Cấp lại quyền quản trị rộng cho tài khoản cá nhân chỉ để tác vụ chạy tiếp có thể làm sai mô hình trách nhiệm.

### Không dùng khóa như tên người

Nếu một log tác vụ chỉ ghi “dùng khóa triển khai” mà không có định danh tác vụ và chủ sở hữu, việc truy vết vẫn khó. Nên quản lý quan hệ giữa chương trình, tài khoản dịch vụ, khóa và nơi chạy.

Không ghi giá trị khóa vào log để phục vụ truy vết. Có thể dùng tên hoặc tham chiếu quản trị không chứa bí mật theo cơ chế của hệ thống.

## 7. Mô hình quan hệ tổng thể

```mermaid
flowchart TB
    HUMAN[Người dùng cá nhân] --> ROLE[Vai trò và quyền]
    BOT[Tài khoản dịch vụ] --> ROLE
    TEAM[Nhóm chịu trách nhiệm] --> OWN[Sở hữu dịch vụ và tài nguyên]
    TEAM -. ánh xạ khi được cấu hình .-> ROLE
    BOT --> APPKEY[Application key cho tác vụ API]
    JOB[Chương trình tự động] --> APPKEY
    ROLE --> ACCESS[Hành động và dữ liệu được phép]
    APPKEY --> ACCESS
    ORG[Organization Datadog] --> APIKEY[API key thuộc phạm vi organization]
    SOURCE[Nguồn telemetry hoặc chương trình phù hợp] --> APIKEY
```

Sơ đồ nhấn mạnh ba điểm:

1. Nhóm và vai trò có thể liên kết theo cấu hình, nhưng không tự đồng nghĩa.
2. Chương trình cần định danh và thông tin xác thực thích hợp cho hành động của nó.
3. Quyền thực tế phải được đánh giá cùng phạm vi organization, loại dữ liệu và tài nguyên.

Đây là sơ đồ khái niệm, không mô tả đầy đủ mọi cách xác thực được hỗ trợ.

## 8. Thiết kế ma trận quyền theo công việc

Trước khi cấu hình, có thể viết một ma trận nhu cầu.

Giả sử có bốn đối tượng:

- Người xem báo cáo.
- Kỹ sư trực dịch vụ.
- Người quản trị truy cập.
- Tài khoản dịch vụ của pipeline triển khai.

| Công việc | Người xem | Kỹ sư trực | Quản trị truy cập | Tài khoản pipeline |
|---|---|---|---|---|
| Xem dữ liệu được giao | Cần | Cần | Tùy trách nhiệm | Chỉ nếu tác vụ cần |
| Điều tra traces và logs liên quan | Tùy nhu cầu | Cần | Tùy trách nhiệm | Thường không cần |
| Chỉnh monitor được giao | Không mặc định | Theo trách nhiệm | Không mặc định | Chỉ khi tác vụ có mục tiêu đó |
| Quản lý người dùng và quyền | Không | Không mặc định | Cần | Không |
| Gửi sự kiện triển khai | Không | Có thể qua công cụ được giao | Không mặc định | Cần |
| Quản trị mọi integration | Không | Không mặc định | Tùy phân công | Không |

Đây là ma trận yêu cầu, chưa phải cấu hình quyền thật. Bước tiếp theo là ánh xạ từng ô “cần” sang quyền hoặc cơ chế tài nguyên được hỗ trợ, rồi kiểm chứng.

Không gộp mọi ô “cần” của mọi đối tượng thành một vai trò dùng chung. Điều đó sẽ làm mỗi đối tượng nhận thêm quyền mà công việc của nó không yêu cầu.

## 9. Vòng đời truy cập của con người

### 9.1. Khi tham gia

Quy trình nên xác định:

1. Organization cần tham gia.
2. Nhóm chịu trách nhiệm và người duyệt theo quy trình tổ chức.
3. Công việc phải làm.
4. Vai trò và phạm vi tài nguyên phù hợp.
5. Cách đăng nhập và bảo vệ tài khoản.
6. Bằng chứng người dùng có đủ quyền để làm việc.

Bằng chứng có thể là thực hiện một thao tác đọc cần thiết và xác nhận một thao tác ngoài phạm vi bị hạn chế, trong môi trường hoặc tài nguyên thử được giao.

### 9.2. Khi đổi trách nhiệm

Thêm quyền mới cần đi cùng xem xét quyền cũ. Nếu chỉ cộng dồn quyền qua nhiều lần chuyển nhóm, người dùng có thể giữ nhiều quyền không còn cần thiết.

Cũng cần xem lại:

- Sở hữu dashboard hoặc monitor.
- Nơi nhận cảnh báo.
- Application keys cá nhân đang được dùng bởi chương trình.
- Tài nguyên cần bàn giao.
- Quyền trong các organization khác.

### 9.3. Khi rời tổ chức hoặc ngừng tham gia

Thu hồi truy cập của con người cần được phối hợp với việc kiểm kê tự động hóa và bàn giao tài nguyên. Mục tiêu là chấm dứt quyền không còn hợp lệ mà vẫn duy trì những tác vụ được tổ chức cho phép tiếp tục hoạt động dưới định danh phù hợp.

Không giữ một tài khoản cá nhân hoạt động vô thời hạn chỉ vì chưa biết chương trình nào đang dùng khóa của tài khoản đó. Đó là dấu hiệu cần làm rõ quan hệ phụ thuộc.

## 10. Vòng đời tài khoản dịch vụ và khóa

### Tạo

Ghi mục đích, chủ sở hữu, organization, nơi chạy và quyền cần thiết. Tạo thông tin xác thực bằng cơ chế phù hợp, rồi lưu trong nơi quản lý bí mật.

### Triển khai

Chương trình lấy bí mật qua cơ chế được giao. Không đưa giá trị vào mã nguồn, tệp cấu hình công khai, dashboard hoặc output của tác vụ.

### Kiểm chứng

Xác nhận thao tác cần thiết thành công. Đồng thời, kiểm tra một giới hạn quan trọng bằng cách an toàn trong phạm vi thử, để biết quyền không rộng ngoài dự định.

### Thay khóa

Một quy trình thay khóa thường gồm:

1. Chuẩn bị khóa mới với quyền phù hợp.
2. Cập nhật nơi lưu bí mật và chương trình sử dụng.
3. Xác nhận tác vụ hoạt động bằng cấu hình mới.
4. Thu hồi khóa cũ theo quy trình.
5. Xác nhận không còn chương trình phụ thuộc khóa cũ.

Cách chuyển tiếp cụ thể cần phù hợp với cơ chế xác thực và yêu cầu vận hành của tổ chức.

### Ngừng dùng

Khi chương trình không còn tồn tại, cần thu hồi thông tin xác thực và xử lý tài khoản dịch vụ không còn mục đích sử dụng. Một khóa không được dùng gần đây chưa tự chứng minh có thể xóa ngay; cần kiểm tra những tác vụ chạy thưa hoặc theo đợt.

## 11. Chẩn đoán lỗi quyền mà không mở rộng quá mức

### Trường hợp A: xem được dữ liệu nhưng không sửa được monitor

Kiểm tra quyền thay đổi monitor và các hạn chế tài nguyên liên quan. Quyền đọc không tự bao gồm quyền sửa.

Không cần cấp quyền quản trị organization chỉ để giải quyết một quyền chỉnh sửa cụ thể.

### Trường hợp B: thành viên nhóm mới không có quyền mong đợi

Kiểm tra mối liên hệ giữa thành viên nhóm và vai trò. Có thể nhóm chỉ phục vụ sở hữu, hoặc ánh xạ từ hệ thống danh tính chưa được thiết lập hay đồng bộ đúng.

Đừng giả định việc xuất hiện trong danh sách nhóm đã hoàn tất cấp quyền.

### Trường hợp C: tác vụ API bắt đầu bị từ chối

Kiểm tra từng lớp:

1. Đúng site và organization chưa?
2. Thông tin xác thực còn hiệu lực không?
3. Chủ sở hữu application key còn đúng quyền không?
4. Scope của khóa có cho phép thao tác cần thiết không?
5. Endpoint và tài nguyên có yêu cầu quyền khác không?
6. Có chính sách hoặc giới hạn truy cập nào liên quan không?

Thông báo từ chối là bằng chứng để khoanh vùng. Không sao chép khóa quản trị viên vào chương trình như một cách thử mặc định.

### Trường hợp D: đã thu hồi một người nhưng tác vụ vẫn chạy

Nếu tác vụ dùng tài khoản dịch vụ độc lập, nó có thể tiếp tục chạy đúng thiết kế. Cần xem định danh thực sự được dùng, thay vì suy ra tác vụ phải dừng chỉ vì người từng triển khai nó đã rời nhóm.

Nếu tác vụ đáng ra không còn được phép hoạt động, phải thu hồi đúng tài khoản hoặc khóa liên quan theo phạm vi quyết định.

## 12. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa mô hình |
|---|---|---|
| Dùng một tài khoản chung cho cả nhóm | Khó quy trách nhiệm và thu hồi riêng | Dùng định danh cá nhân |
| Xem nhóm là vai trò | Cấp quyền thiếu hoặc sai kỳ vọng | Mô tả rõ liên kết nhóm, vai trò và quyền |
| Dùng khóa cá nhân cho tự động hóa lâu dài | Phụ thuộc vòng đời nhân sự | Dùng tài khoản dịch vụ phù hợp |
| Cấp quyền quản trị để tránh lỗi API | Phạm vi hành động rộng hơn công việc | Xác định endpoint và quyền thật sự cần |
| Coi bộ lọc dashboard là quyền dữ liệu | Có thể lộ dữ liệu ngoài phạm vi dự kiến | Dùng và kiểm chứng cơ chế quyền phù hợp |
| Không ghi chủ sở hữu tài khoản dịch vụ | Khó thay khóa hoặc ngừng dùng | Quản lý mục đích và trách nhiệm |
| Chỉ kiểm tra thao tác thành công | Không phát hiện quyền cấp quá rộng | Kiểm chứng cả giới hạn quan trọng |
| Thu hồi khóa mà không biết nơi sử dụng | Tác vụ hợp lệ bị gián đoạn | Kiểm kê phụ thuộc và chuyển tiếp có kiểm chứng |

## 13. Bài tập thiết kế truy cập

### Bối cảnh

Một nhóm vận hành `learning-api` và `notification-worker`. Có người chỉ xem báo cáo, người trực xử lý sự cố, người quản lý quyền và pipeline gửi thông tin triển khai.

### Yêu cầu 1: Xác định định danh

Liệt kê người dùng cá nhân và tài khoản dịch vụ cần có. Với từng định danh, ghi organization, mục đích và chủ sở hữu.

Không tạo một tài khoản dịch vụ chỉ để nhiều người cùng đăng nhập bằng nó.

### Yêu cầu 2: Tách nhóm và vai trò

Tạo một nhóm chủ sở hữu dịch vụ. Sau đó mô tả riêng các quyền cần cho người xem, người trực và chương trình triển khai.

Giải thích điều gì chỉ là quan hệ sở hữu và điều gì là quyền được thực thi.

### Yêu cầu 3: Lập ma trận kiểm chứng

| Đối tượng | Thao tác phải thành công | Giới hạn cần xác nhận |
|---|---|---|
| Người xem | Xem dữ liệu được giao | Không có quyền thay đổi ngoài công việc |
| Người trực | Điều tra và thao tác vận hành được giao | Không tự có quyền quản trị người dùng |
| Người quản lý quyền | Quản lý truy cập theo phạm vi | Không mặc định cần mọi dữ liệu nghiệp vụ |
| Tài khoản pipeline | Thực hiện thao tác API mục tiêu | Không sửa tài nguyên ngoài mục tiêu |

Thực hiện kiểm chứng trên tài nguyên thử hoặc phạm vi đã được giao. Bảng mô tả mong muốn phải được đối chiếu với quyền thực tế.

### Yêu cầu 4: Mô tả thay khóa

Viết quy trình thay application key của pipeline: người thực hiện, nơi cập nhật, cách kiểm chứng và thời điểm thu hồi khóa cũ.

Không đưa giá trị khóa vào tài liệu bài tập.

### Yêu cầu 5: Xử lý thay đổi nhân sự

Giả sử người tạo pipeline rời nhóm. Chỉ ra những gì cần bàn giao và giải thích vì sao chương trình không nên phụ thuộc vào tài khoản cá nhân của người đó.

## 14. Tự kiểm tra kiến thức

1. Người dùng, vai trò, nhóm và tài khoản dịch vụ khác nhau ở trách nhiệm nào?
2. Vì sao tư cách thành viên một nhóm không tự chứng minh người dùng có quyền sửa monitor?
3. Xác thực và phân quyền trả lời hai câu hỏi nào?
4. Vì sao một chương trình tự động nên có định danh độc lập với nhân sự?
5. API key và application key có ý nghĩa khác nhau như thế nào?
6. Quyền của chủ sở hữu khóa và scope của khóa cần được xem cùng nhau ra sao?
7. Nếu một tác vụ API bị từ chối, cần kiểm tra gì trước khi mở rộng quyền?
8. Cần kiểm kê những phụ thuộc nào khi một người rời tổ chức?
9. Vì sao kiểm tra thao tác thành công chưa đủ để xác nhận cấu hình quyền đúng?
10. Một tài khoản dịch vụ cần những thông tin quản trị nào để có thể duy trì lâu dài?

Quản trị truy cập hiệu quả bắt đầu từ việc biết rõ ai hoặc chương trình nào thực hiện hành động, công việc đó cần quyền gì và ai chịu trách nhiệm cho vòng đời của quyền. Khi những quan hệ này rõ ràng, việc điều tra, thay đổi nhân sự và duy trì tự động hóa trong Datadog sẽ có cơ sở kiểm chứng.