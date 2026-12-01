# Default role, default group và rủi ro quyền mặc định rộng

Quyền mặc định quyết định một tài khoản mới có gì trước khi có bất kỳ phê duyệt riêng nào. Nếu cấu hình này quá rộng, chỉ riêng việc tạo tài khoản thành công đã có thể đưa một người vào nhóm có quyền nghiệp vụ, xuất dữ liệu hoặc quản trị ứng dụng.

Trong Keycloak, default role và default group giúp tự động hóa việc tiếp nhận người dùng. Hai cơ chế này liên quan nhưng có cách tác động khác nhau, đặc biệt đối với tài khoản đã tồn tại. Muốn sử dụng an toàn, cần phân tích cả đường cấp quyền ban đầu lẫn các quan hệ kế thừa tiếp tục tồn tại sau đó.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt default role, default group, role scope mapping và giá trị thuộc tính mặc định.
- Giải thích vì sao một thay đổi default role có thể ảnh hưởng người dùng cũ qua composite.
- Giải thích vì sao bỏ một group khỏi danh sách mặc định chưa chắc thu hồi membership đã cấp trước đó.
- Thiết kế quyền nền tối thiểu cho người dùng mới trong realm có nhiều ứng dụng hoặc tenant.
- Kiểm tra tác động, chuyển đổi cấu hình và xử lý sự cố do quyền mặc định rộng.

Các ví dụ sử dụng Keycloak cho nhiều loại ứng dụng và giao thức. Các cơ chế phân quyền không phụ thuộc ngôn ngữ triển khai ứng dụng; nơi thực thi quyền vẫn phải kiểm tra token và điều kiện nghiệp vụ thích hợp.

## 2. Bốn khái niệm dễ nhầm

| Khái niệm | Câu hỏi nó trả lời | Điều nó không tự thực hiện |
|---|---|---|
| Default role | Khi tạo tài khoản theo cơ chế tương ứng, role nền nào được cấp? | Không chứng minh người dùng đã được phê duyệt nghiệp vụ |
| Default group | Tài khoản mới được thêm vào group nào? | Không bảo đảm mọi thành viên đã thuộc một tổ chức hoặc tenant hợp lệ |
| Role scope mapping | Những role có hiệu lực nào được phép thể hiện trong token của ngữ cảnh client? | Không tự gán role cho người dùng |
| Giá trị hồ sơ mặc định | Một trường hồ sơ được khởi tạo với giá trị nào? | Không tự trở thành bằng chứng hay quyền được cấp |

Ví dụ, `invoice-reader` được gán cho tài khoản là một đường cấp quyền. Mapper đưa role đó vào token là một đường truyền dữ liệu quyền. API kiểm tra `invoice-reader` để cho đọc hóa đơn là nơi thực thi quyền. Không nên gộp ba bước này thành một thao tác duy nhất.

Một cấu hình thiếu mapper có thể tạm làm role không xuất hiện trong token, nhưng không biến phép gán role rộng thành cấu hình an toàn. Sau này thêm scope hoặc mapper có thể làm quyền đó được sử dụng ngay.

## 3. Default role trong Keycloak

Keycloak quản lý default roles thông qua cơ chế role mặc định của realm, thường thể hiện bằng một composite role có tên dạng `default-roles-<realm>`. Tên cụ thể và các role thành phần ban đầu cần được kiểm tra trên realm thực tế, nhất là realm được nhập hoặc nâng cấp qua nhiều phiên bản.

Mô hình minh họa:

```text
Realm: company

Composite mặc định: default-roles-company
  -> role nền 1
  -> role nền 2
```

Tài khoản được tạo theo đường tạo người dùng áp dụng mặc định sẽ nhận role mặc định của realm. Các role thành phần được nhận gián tiếp qua composite đó.

Một cấu hình có thể tổng hợp realm role và client role trong cùng realm. Vì thế, thêm một client role nghiệp vụ vào composite mặc định vẫn là thêm quyền mặc định, dù role đó nằm dưới một client cụ thể.

```text
default-roles-company
  -> company-member
  -> orders-api: order-reader
```

Nếu `order-reader` cho phép đọc dữ liệu đơn hàng, bạn vừa đưa quyền đó vào tập quyền nền của những chủ thể nhận composite mặc định. Đây không chỉ là cấu hình hiển thị giao diện.

### Không coi danh mục có sẵn là bất biến

Realm có thể có sẵn các role phục vụ chức năng tài khoản, offline access hoặc khả năng khác. Danh mục phụ thuộc cấu hình và lịch sử triển khai.

Không xóa hàng loạt các role có sẵn chỉ vì không nhận ra tên. Hãy xác định role phục vụ chức năng gì và kiểm tra các luồng phụ thuộc trước khi bỏ. Ngược lại, không cho rằng role do hệ thống tạo luôn phù hợp với chính sách hiện tại chỉ vì nó xuất hiện từ đầu.

Quyền nền nên được quyết định bằng nhu cầu thực tế, không bằng việc chấp nhận mọi cấu hình mặc định hoặc xóa toàn bộ theo tên gọi.

## 4. Default group trong Keycloak

Default group là group mà tài khoản mới được thêm vào theo cơ chế tạo người dùng áp dụng cấu hình này.

Ví dụ:

```text
Default groups:
  /accounts/new-users
```

Người dùng mới được thêm vào `/accounts/new-users`. Từ membership đó, họ có thể nhận:

- Role được gán cho group.
- Role được nhận qua các quan hệ kế thừa group liên quan.
- Role thành phần của những composite được gán cho group.
- Tác động của các chính sách ứng dụng kiểm tra group hoặc thuộc tính group.

Một default group không có role gán trực tiếp vẫn có thể tạo quyền nếu ứng dụng cấp quyền dựa trên group hoặc group nằm trong một nhánh có role được kế thừa.

### Ví dụ quyền rộng ẩn ở group cha

```text
/organization
  role: portal-api: internal-reader
  |
  +-- new-users                 <- được chọn làm default group
```

Nếu quan hệ group hiện tại làm thành viên nhóm con nhận role của nhóm cha, việc chọn `new-users` làm mặc định có thể đưa người mới vào quyền `internal-reader`. Chỉ nhìn tab role của nhóm con rồi kết luận “group này không có quyền” là chưa đủ.

Cần xem toàn bộ đường membership và role có hiệu lực, cùng cách ứng dụng dùng đường dẫn hoặc claim group để quyết định quyền.

## 5. Khác biệt quan trọng đối với tài khoản đã tồn tại

Default role và default group đều phục vụ khởi tạo, nhưng không nên giả định rằng thay đổi chúng có cùng cách tác động hồi tố.

### 5.1. Sửa thành phần composite mặc định

Giả sử người dùng A và B đã được gán composite `default-roles-company` khi tạo tài khoản. Sau đó quản trị viên thêm:

```text
default-roles-company
  -> reporting-api: report-exporter
```

A và B vẫn giữ phép gán composite đó. Thành phần composite đã đổi, nên quyền có hiệu lực của họ có thể được mở rộng theo quan hệ mới. Không cần gán lại role tổng cho từng người.

Do đó, câu “default role chỉ ảnh hưởng tài khoản tạo sau này” có thể dẫn đến đánh giá sai nghiêm trọng trong mô hình default role dựa trên composite.

Tương tự, bỏ một role thành phần có thể thu hẹp quyền kế thừa của những chủ thể đang giữ composite. Tuy nhiên, role mục tiêu vẫn có thể còn được cấp trực tiếp hoặc qua group, composite khác.

Không phải mọi tài khoản đều nhất thiết đang giữ composite mặc định: tài khoản có thể được nhập theo cách khác, được quản trị viên sửa phép gán hoặc được tạo bởi luồng tùy biến. Cần đối chiếu trạng thái thực tế thay vì suy từ ngày tạo.

### 5.2. Đưa một group vào danh sách default groups

Đối với cơ chế default group chuẩn, đưa group G vào danh sách mặc định nhằm tự động thêm người dùng được tạo sau đó. Nó không phải thao tác tự động đưa toàn bộ người dùng hiện có vào G.

Nếu muốn thêm tài khoản cũ, cần một tác vụ di chuyển membership được phê duyệt và có phạm vi rõ ràng. Không xem thay đổi cấu hình default group là một công cụ cấp group hàng loạt cho người dùng hiện tại.

### 5.3. Bỏ group khỏi danh sách default groups

Bỏ G khỏi danh sách mặc định dừng việc cấp G theo mặc định cho các tài khoản mới qua đường tương ứng. Việc đó không tự xóa mọi membership G đã được cấp trước đây.

Các thành viên cũ có thể tiếp tục nhận quyền của G. Muốn thu hồi, cần xử lý membership hoặc nguồn quyền cụ thể, rồi xác minh quyền có hiệu lực.

### Bảng tác động tóm tắt

| Thay đổi | Tài khoản mới theo đường áp dụng mặc định | Tài khoản đã tồn tại |
|---|---|---|
| Thêm role vào composite mặc định | Có thể nhận role mới qua composite | Người đang giữ composite có thể nhận thêm role |
| Bỏ role khỏi composite mặc định | Không còn nhận role qua đường đó | Có thể mất đường kế thừa này, nhưng còn các nguồn khác |
| Thêm group vào default groups | Được thêm vào group theo cơ chế tương ứng | Không tự được đưa vào group chỉ vì cấu hình này đổi |
| Bỏ group khỏi default groups | Không còn được thêm mặc định vào group đó | Membership đã có không tự biến mất |
| Đổi role của một default group | Thành viên mới nhận quyền theo cấu hình mới | Thành viên cũ cũng bị ảnh hưởng vì group của họ đã đổi quyền |

Bảng này mô tả cơ chế tiêu chuẩn. Các công cụ import, provisioning, federation hoặc luồng tùy biến có thể tự xử lý phép gán theo cách riêng; phải kiểm tra các đường đang được triển khai.

## 6. Những đường tạo tài khoản cần kiểm kê

Một realm có thể tạo người dùng qua nhiều nguồn:

1. Người dùng tự đăng ký.
2. Quản trị viên tạo trong Admin Console.
3. Dịch vụ provisioning gọi Admin REST API.
4. Lần đăng nhập đầu qua nhà cung cấp danh tính bên ngoài.
5. User federation, nhập hoặc đồng bộ từ thư mục.
6. Import cấu hình và dữ liệu người dùng.
7. Tạo danh tính dịch vụ hoặc service account theo cấu hình client.

Không nên thử nghiệm một lần tự đăng ký rồi kết luận mọi đường khác có cùng tập quyền ban đầu. Các nguồn có thể có mapper riêng, nhóm được gán từ bên ngoài hoặc cách xử lý default khác nhau.

Với service account, cần kiểm tra riêng role có hiệu lực và token của dịch vụ. Đừng mặc định rằng một quy tắc áp dụng cho “người dùng mới” sẽ không liên quan đến danh tính máy, hoặc rằng xác thực client thành công là đủ để cho phép nghiệp vụ.

Một bảng kiểm kê có thể như sau:

| Nguồn tạo | Tập quyền thực tế sau tạo | Nguồn cấp thêm ngoài mặc định | Bên chịu trách nhiệm |
|---|---|---|---|
| Tự đăng ký | Baseline đã kiểm chứng | Required actions, phê duyệt riêng | Nhóm quản lý danh tính |
| Nhân sự provisioning | Baseline và quyền theo hồ sơ được duyệt | Group theo đơn vị | Nhân sự và quản trị quyền |
| Broker đối tác | Baseline theo luồng đã kiểm tra | Mapper được kiểm soát | Chủ tích hợp đối tác |
| Import dữ liệu | Phụ thuộc gói import và cách thực thi | Phép gán có sẵn trong dữ liệu | Nhóm chuyển đổi dữ liệu |
| Service account | Phụ thuộc cấu hình danh tính dịch vụ | Role dịch vụ được cấp riêng | Chủ hệ thống tích hợp |

Không cho một nguồn bên ngoài ghi trực tiếp thuộc tính hoặc group có đặc quyền chỉ vì nó được gọi là “nguồn danh tính tin cậy”. Mức tin cậy phải được xác định cho từng loại dữ liệu và quyền cấp.

## 7. Rủi ro khi quyền mặc định quá rộng

### 7.1. Tự đăng ký trở thành cấp quyền nghiệp vụ

Giả sử mở tự đăng ký và chọn `/departments/finance` làm default group. Group này có `billing-api:invoice-reader`.

```text
Đăng ký tài khoản
  -> vào group tài chính
  -> nhận invoice-reader
  -> token có role theo scope và mapper
  -> API chấp nhận đọc hóa đơn nếu điều kiện còn lại cho phép
```

Tạo danh tính không chứng minh người đăng ký là nhân viên tài chính. Nếu API không có điều kiện hạn chế bổ sung, đây là đường nhận quyền ngoài ý muốn.

Xác minh email cũng không sửa được sai lầm này. Người dùng có thể chứng minh họ kiểm soát một email nhưng chưa được phê duyệt tham gia đơn vị hoặc truy cập dữ liệu đó.

### 7.2. Quyền xuất dữ liệu bị xem là quyền đọc thông thường

`reader` và `exporter` có thể khác nhau về tác động. Xuất hàng loạt có thể đưa nhiều dữ liệu ra khỏi hệ thống hơn thao tác đọc từng bản ghi.

Không thêm role xuất dữ liệu vào baseline chỉ để người dùng mới tránh gặp lỗi trong một màn hình tiện ích. Cần thiết kế trải nghiệm tiếp nhận phù hợp thay vì cấp đặc quyền rộng cho mọi người.

### 7.3. Composite lồng nhau che khuất quyền

```text
default-roles-company
  -> employee-baseline
      -> reporting-api: report-reader
      -> operations-suite
          -> admin-api: configuration-editor
```

Tên `employee-baseline` nghe có vẻ hạn chế, nhưng quyền cuối cùng có thể rộng. Khi rà soát default role, phải mở rộng các tầng composite và giữ đúng danh tính role theo client.

### 7.4. Đường dẫn group bị ứng dụng diễn giải quá rộng

Ứng dụng có thể kiểm tra “người dùng thuộc nhánh `/staff`” để cấp quyền. Một default group `/staff/pending` có thể vô tình thỏa điều kiện đó dù bản thân group không được gán role nghiệp vụ.

Cần kiểm tra chính sách thực tế của ứng dụng. Việc đổi tên group thành `pending` không tự làm ứng dụng hiểu trạng thái chờ phê duyệt.

### 7.5. Mở rộng quyền hồi tố qua một thay đổi nhỏ

Thêm một role vào composite mặc định hoặc đổi role của default group có thể ảnh hưởng nhiều tài khoản cũ. Đây là thay đổi quyền hàng loạt, dù giao diện quản trị chỉ cần vài thao tác.

Phạm vi đánh giá phải bao gồm người dùng, service account và các composite cấp cao hoặc nguồn cấp quyền có liên quan.

## 8. Thiết kế baseline tối thiểu

Một baseline hợp lý nên chỉ chứa quyền mà mọi chủ thể thuộc phạm vi nhận mặc định thực sự cần, trước khi có xác nhận nghiệp vụ riêng.

Đối với realm có đăng ký công khai, baseline có thể bao gồm khả năng quản lý tài khoản cá nhân cần thiết và truy cập quy trình hoàn tất tiếp nhận, theo cấu hình của hệ thống. Nó thường không nên bao gồm quyền đọc dữ liệu nghiệp vụ riêng tư chỉ vì người dùng đã tạo tài khoản.

### Câu hỏi đánh giá từng quyền mặc định

1. Một người ngoài tổ chức vừa đăng ký có được phép sở hữu quyền này không?
2. Người dùng chưa xác minh email có được phép sở hữu quyền này không?
3. Tài khoản tạo từ một đối tác mới có nên nhận quyền này không?
4. Nếu tài khoản mới bị tạo hàng loạt, tác động từ quyền này là gì?
5. Quyền có thể cấp sau một phê duyệt cụ thể thay vì cấp mặc định không?
6. Có quyền quản trị hoặc quyền xuất dữ liệu nào được kéo theo gián tiếp không?
7. Ứng dụng nào sử dụng quyền đó và ai có thẩm quyền đổi ý nghĩa của nó?

Không nhất thiết mọi quyền nền đều phải bị sử dụng trước khi xác minh. Required actions và luồng xác thực có thể ngăn người dùng tiếp tục, nhưng không nên dùng giả định về một luồng duy nhất để hợp lý hóa baseline rộng. Realm có thể còn luồng hoặc client khác.

### Tách trạng thái chờ và quyền nghiệp vụ

Ví dụ:

```text
Khi tạo tài khoản:
  -> baseline tối thiểu
  -> group /onboarding/pending, nếu cần cho vận hành
  -> required actions phù hợp

Sau khi được phê duyệt:
  -> gỡ membership chờ nếu quy trình yêu cầu
  -> thêm group theo chức năng được xác nhận
  -> cấp quyền nghiệp vụ cần thiết
```

Group chờ không nên chứa role nghiệp vụ. Nếu ứng dụng dùng group chờ để dẫn hướng giao diện, hãy bảo đảm quyết định cho phép API không dựa vào một đường dẫn group cha quá rộng.

## 9. Default ở cấp realm không phải quyền theo từng tenant

Trong realm dùng chung cho nhiều tenant, default group là cấu hình chung theo phạm vi realm, không phải một quy tắc tự xác định tenant đã được phê duyệt cho từng người.

Ví dụ sai:

```text
Realm: customers
Default group: /tenants/tenant-a/members
```

Một người đăng ký cho tenant B có thể được đưa vào group tenant A nếu luồng tạo người dùng áp dụng mặc định này mà không có xử lý thích hợp.

Một thiết kế tốt hơn cần xác nhận quan hệ tenant bằng nguồn có thẩm quyền, chẳng hạn lời mời hợp lệ, phê duyệt của quản trị tenant hoặc dữ liệu provisioning đã được kiểm tra. Sau đó mới cấp membership đúng phạm vi.

Tại API, quyết định còn phải kiểm tra tenant của tài nguyên. Role `project-reader` dùng chung không tự biểu diễn việc người dùng được đọc dự án của tenant nào.

Nếu dùng realm riêng theo tenant, vẫn phải kiểm tra baseline của từng realm và cách sao chép cấu hình. Một mẫu realm chứa quyền mặc định rộng có thể nhân bản sai sót sang nhiều tenant.

## 10. Role mặc định khác với Full Scope Allowed

Hai cấu hình có thể kết hợp tạo tác động rộng, nhưng xử lý ở hai lớp khác nhau.

```text
Default role hoặc group
    -> chủ thể nhận quyền

Role scope và Full Scope Allowed
    -> role có hiệu lực nào được phép thể hiện trong token

Protocol mapper
    -> claim cụ thể trong token

API
    -> kiểm tra token, role và phạm vi dữ liệu
```

Tắt Full Scope Allowed có thể giúp hạn chế token mang quyền không liên quan. Nó không tự thu hồi những role đã cấp mặc định cho người dùng.

Tương tự, bật Full Scope Allowed không tự tạo ra role mà chủ thể không có, nhưng có thể làm nhiều quyền đang có được đưa vào token khi các mapper tương ứng áp dụng.

Cần xử lý ở đúng lớp:

- Quyền không nên được cấp cho mọi tài khoản: sửa nguồn cấp mặc định và các phép gán liên quan.
- Token không nên mang role của API khác: sửa phạm vi role và mapper.
- API chấp nhận token sai đối tượng: sửa kiểm tra audience.
- Người có role đọc được dữ liệu tenant khác: sửa chính sách phạm vi tài nguyên.

## 11. Quy trình rà soát quyền mặc định của một realm

### Bước 1: xác định baseline đang dùng

Kiểm tra role mặc định của realm, các thành phần composite và danh sách default groups. Không suy từ tên rằng một role chắc chắn không có đặc quyền.

Ghi lại danh tính role đầy đủ:

```text
realm: company
role tổng mặc định: default-roles-company

role thành phần:
  realm-role: baseline-member
  client: account / role: <role-quan-ly-tai-khoan-can-thiet>

default groups:
  /onboarding/pending
```

Ví dụ này chỉ minh họa cách ghi nhận. Danh mục role của client quản lý tài khoản phải được đối chiếu với triển khai thực tế.

### Bước 2: mở rộng mọi đường cấp quyền

Với composite mặc định và từng default group:

- Mở rộng composite lồng nhau.
- Kiểm tra role nhận qua quan hệ group cha, con liên quan.
- Kiểm tra group hoặc thuộc tính nào đang được ứng dụng dùng trực tiếp.
- Tìm role quản trị, quyền ghi nhạy cảm và quyền xuất dữ liệu.
- Phân biệt các role trùng tên ở những client khác nhau.

### Bước 3: kiểm tra chủ thể thực tế

Tạo tài khoản thử nghiệm từ từng đường tạo đang triển khai. Với tài khoản cũ, kiểm tra họ có giữ role mặc định và membership nào từ trước.

Không thực hiện thao tác thay đổi baseline trực tiếp trên tài khoản quản trị duy nhất để thử nghiệm. Cần bảo đảm vẫn có đường quản trị hợp lệ trong môi trường thử nghiệm và kế hoạch thay đổi.

### Bước 4: kiểm tra token và hành vi ứng dụng

Lấy token mới của đúng client và luồng. Đối chiếu issuer, audience, role claim, group claim và scope theo hợp đồng.

Sau đó gọi API thực tế để kiểm tra cả được phép và bị từ chối. Giao diện ẩn nút không chứng minh API đã chặn quyền.

### Bước 5: ghi nhận kết luận theo nguồn quyền

Một kết luận hữu ích cần chỉ ra:

```text
Quyền: billing-api:invoice-reader
Nguồn: default-roles-company -> employee-baseline -> invoice-reader
Ai bị ảnh hưởng: các chủ thể đang giữ composite và tài khoản mới tương ứng
Đề xuất: bỏ khỏi baseline, cấp qua group đã phê duyệt
Kiểm tra thêm: token cũ, phép gán trực tiếp và quyền từ nguồn khác
```

Không chỉ ghi “quyền mặc định quá rộng” mà thiếu đường cấp quyền cụ thể.

## 12. Chuyển đổi từ baseline rộng sang baseline tối thiểu

Giả sử trước đây mọi người dùng nhận `orders-api:order-reader`, nhưng nay chỉ thành viên được phê duyệt của bộ phận vận hành mới được đọc đơn hàng.

Một kế hoạch có thể gồm:

1. Xác định danh sách người hợp lệ theo nguồn nghiệp vụ có thẩm quyền.
2. Tạo hoặc chuẩn hóa group cấp `order-reader` riêng.
3. Gán membership cho những người hợp lệ đã được phê duyệt.
4. Kiểm tra token và hành vi của nhóm hợp lệ, nhóm không hợp lệ.
5. Bỏ role khỏi composite mặc định hoặc bỏ đường cấp mặc định tương ứng.
6. Với quyền đến từ default group, xử lý các membership cũ cần thu hồi bằng tác vụ riêng.
7. Tìm và xử lý các phép gán trực tiếp hoặc composite khác còn cấp quyền ngoài ý muốn.
8. Áp dụng kế hoạch xử lý token, phiên và thời gian thu hồi.
9. Đối soát tài khoản mới và cũ sau thay đổi.

Thứ tự chi tiết phụ thuộc nhu cầu giảm gián đoạn và mức độ khẩn cấp. Khi đang có lộ quyền nghiêm trọng, ưu tiên chặn đường truy cập thay vì giữ nguyên quyền rộng để chờ hoàn thiện toàn bộ di chuyển.

### Đừng đánh đồng thay đổi cấu hình và dọn dữ liệu

Hai công việc thường phải thực hiện cùng nhau:

| Công việc | Mục đích |
|---|---|
| Sửa default role hoặc danh sách default groups | Ngăn cấu hình tiếp tục tạo đường cấp quyền sai |
| Sửa role mapping hoặc membership đã tồn tại | Loại bỏ quyền không hợp lệ ở các tài khoản đã bị ảnh hưởng |

Chỉ làm một trong hai có thể để lại lỗ hổng: hoặc người cũ vẫn giữ quyền, hoặc người mới tiếp tục nhận lại quyền rộng.

## 13. Token cũ và thời gian thu hồi

Một access token đã phát hành có thể vẫn chứa role được cấp từ baseline cũ. Thay đổi default role hoặc membership không sửa trực tiếp nội dung JWT đó.

Nếu API xác minh token cục bộ bằng chữ ký và thời hạn mà không có cơ chế thu hồi phù hợp, token cũ có thể tiếp tục được chấp nhận đến khi hết hiệu lực.

Vì vậy, sau thay đổi quyền mặc định cần kiểm tra:

- Tập role có hiệu lực tại Keycloak đã đúng chưa.
- Token mới có còn quyền không mong muốn không.
- Token cũ được API chấp nhận đến thời điểm nào.
- Refresh, phiên Keycloak và phiên ứng dụng được xử lý ra sao.
- Có offline access hoặc API key ngoài Keycloak cần xử lý riêng không.

Đăng xuất người dùng là một bước có thể cần thiết, nhưng không nên giả định một lời gọi logout khiến mọi access token hoặc phiên tự quản của mọi ứng dụng lập tức mất hiệu lực. Phải kiểm tra tích hợp thực tế và yêu cầu thời gian thu hồi của hệ thống.

## 14. Ma trận kiểm tra nên có

Dùng realm thử nghiệm và các tài khoản độc lập để phân biệt tác động.

| Trường hợp | Thao tác | Điều cần xác minh |
|---|---|---|
| Người dùng mới | Tạo sau khi baseline tối thiểu đã được thiết lập | Chỉ có quyền nền dự kiến |
| Người dùng cũ giữ composite mặc định | Thêm role thử nghiệm ít tác động vào composite | Hiểu tác động qua quan hệ composite, không cần gán lại |
| Người dùng cũ không giữ composite | Quan sát cùng thay đổi | Không suy rằng mọi tài khoản cũ có cùng kết quả |
| Default group mới | Đưa group vào danh sách rồi tạo người dùng | Người dùng mới nhận membership theo cơ chế tương ứng |
| Người dùng đã có trước | Chỉ đổi danh sách default groups | Không tự được thêm membership bởi cấu hình này |
| Gỡ group khỏi danh sách mặc định | Tạo thêm người dùng và kiểm tra người cũ | Người mới không còn được cấp mặc định; người cũ có thể vẫn ở group |
| Đổi role của group | Thêm hoặc bỏ một role thử nghiệm | Thành viên đang có bị ảnh hưởng qua group |
| Broker và provisioning | Tạo qua từng luồng thực tế | Phát hiện các mapper hoặc phép gán bổ sung |
| Tenant khác | Thử truy cập tài nguyên ngoài membership | API từ chối dù có một role hành động dùng chung |
| Token trước thay đổi | Gọi API bằng token cũ và token mới | Đo được khoảng thời gian quyền cũ còn được chấp nhận |

Role thử nghiệm phải có tác động được kiểm soát trong môi trường thử nghiệm. Không thêm quyền quản trị vào baseline của realm đang phục vụ người dùng thật để quan sát hành vi.

## 15. Xử lý sự cố quyền mặc định rộng

Ví dụ phát hiện default group `/all-users` đang cấp `reporting-api:report-exporter` ngoài dự kiến.

### Ngăn tiếp tục cấp sai

Xác định và sửa nguồn cấu hình, bao gồm danh sách default groups, role của group, composite liên quan và nguồn provisioning có thể ghi đè. Nếu chỉ sửa thủ công một nơi nhưng công cụ đồng bộ vẫn giữ cấu hình cũ, quyền có thể được cấp lại.

### Khoanh vùng tài khoản và truy cập

Xác định người dùng hoặc dịch vụ đã nhận quyền từ nguồn đó, khoảng thời gian liên quan và những đường quyền còn tồn tại. Kiểm tra sự kiện sử dụng chức năng xuất dữ liệu nếu hệ thống có thu thập đủ bằng chứng.

Không kết luận “chưa có rò rỉ” chỉ vì log Keycloak không ghi thao tác xuất báo cáo. Hoạt động nghiệp vụ đó thường cần bằng chứng từ ứng dụng tương ứng.

### Thu hồi đúng phạm vi

Loại bỏ đường cấp không hợp lệ, xử lý membership hoặc role mapping cũ, rồi kiểm tra token và phiên theo mức độ khẩn cấp. Những người hợp lệ có thể được cấp lại quyền qua quy trình riêng đã phê duyệt.

Không cần xóa toàn bộ tài khoản chỉ để thu hồi một role. Cũng không nên giữ nguyên quyền cho mọi người chỉ vì khó xác định ai là người cần thiết; hãy dùng nguồn nghiệp vụ và chủ sở hữu dữ liệu để quyết định.

### Ngăn tái diễn

Thêm kiểm tra cấu hình trước triển khai, ghi nhận chủ sở hữu baseline và đưa quyền mặc định vào đợt rà soát định kỳ. Một thay đổi vào composite mặc định hoặc group mặc định cần được review như thay đổi phân quyền, không chỉ là chỉnh cấu hình tiếp nhận.

## 16. Quản trị cấu hình và bằng chứng

Baseline nên có chủ sở hữu cụ thể. Với mỗi role hoặc group mặc định, cần biết:

- Vì sao mọi chủ thể thuộc phạm vi nhận mặc định cần nó.
- Những quyền hiệu lực nào được kéo theo.
- Những ứng dụng nào sử dụng role, group hoặc claim liên quan.
- Ai có quyền phê duyệt thay đổi.
- Cách kiểm tra tài khoản mới và tài khoản đang tồn tại.
- Điều kiện và thời gian xử lý thu hồi.

Nếu quản lý realm bằng cấu hình hoặc công cụ tự động, review phần thay đổi quyền mặc định trong cùng quy trình triển khai. Không coi một dòng thêm role vào composite là thay đổi ít rủi ro chỉ vì số dòng nhỏ.

Ghi sự kiện quản trị và lưu giữ bằng chứng theo nhu cầu thực tế. Bằng chứng nên chỉ ra cấu hình trước, sau, người thực hiện, phạm vi tác động và kết quả kiểm tra. Không đưa token, mật khẩu hoặc hồ sơ cá nhân không cần thiết vào bản ghi thay đổi.

## 17. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách điều chỉnh |
|---|---|---|
| Thêm quyền nghiệp vụ vào default role cho tiện | Mọi tài khoản nhận baseline có thể được mở quyền | Cấp qua group hoặc phê duyệt đúng đối tượng |
| Cho rằng default role chỉ tác động người mới | Bỏ sót quyền mở rộng cho tài khoản đang giữ composite | Đánh giá mọi chủ thể nhận composite |
| Bỏ default group rồi tin membership cũ đã mất | Người cũ còn quyền | Dọn membership và kiểm tra quyền có hiệu lực riêng |
| Chỉ nhìn role trực tiếp của group | Bỏ sót quyền qua group cha hoặc composite | Mở rộng toàn bộ đường kế thừa |
| Dùng email đã xác minh làm bằng chứng chức vụ | Người ngoài có thể nhận quyền nội bộ | Tách xác minh danh tính liên hệ và phê duyệt nghiệp vụ |
| Đặt group của một tenant làm mặc định chung | Tài khoản có thể vào sai tenant | Xác nhận membership bằng nguồn có thẩm quyền |
| Sửa scope thay cho thu hồi role | Quyền vẫn tồn tại và có thể lộ qua client khác | Sửa nguồn cấp và phạm vi token ở đúng lớp |
| Thử bằng tài khoản quản trị có nhiều quyền | Kết quả không chứng minh baseline | Dùng tài khoản mới độc lập và trường hợp bị từ chối |
| Chỉ thay cấu hình, không đối soát dữ liệu cũ | Còn quyền được cấp từ trước | Thực hiện cả ngăn cấp mới và thu hồi tồn đọng |
| Tin token cũ tự cập nhật | Thu hồi chậm hơn yêu cầu | Kiểm tra token, phiên và cơ chế chặn tại API |

## 18. Câu hỏi tự đánh giá

1. Vì sao default role và default group không có cùng cách tác động đến tài khoản đã tồn tại?
2. Nếu bỏ một group khỏi danh sách mặc định, thành viên cũ có mất group ngay không?
3. Nếu thêm `invoice-approver` vào composite mặc định, những chủ thể nào cần được đánh giá tác động?
4. Vì sao default group không có role trực tiếp vẫn có thể tạo quyền nghiệp vụ?
5. Tắt Full Scope Allowed có thu hồi được role đã gán mặc định không?
6. Trong realm đa tenant, dữ liệu nào chứng minh một người được phép tham gia tenant thay vì chỉ tự khai báo tenant?
7. Khi thu hẹp baseline, vì sao phải kiểm tra cả token cũ và token mới?
8. Những bước nào cần làm ngoài sửa cấu hình nếu quyền đã được cấp rộng trong nhiều tháng?

Quyền mặc định là một quyết định cấp quyền ở quy mô lớn. Hãy giữ baseline đủ nhỏ để an toàn với một tài khoản chưa có phê duyệt nghiệp vụ, hiểu rõ đường kế thừa và kiểm tra riêng tác động đối với người mới, người cũ cùng các danh tính dịch vụ. Khi quyền nghiệp vụ được cấp qua quy trình đúng đối tượng, việc tiếp nhận vẫn thuận tiện mà phạm vi truy cập dễ kiểm soát hơn.