# Authentication flow, execution và required action

## 1. Vì sao cần mô hình luồng xác thực?

Một màn hình đăng nhập có thể chỉ hiển thị hai ô tên người dùng và mật khẩu, nhưng chính sách phía sau thường phức tạp hơn. Hệ thống có thể nhận ra phiên SSO hiện có, chuyển người dùng tới nhà cung cấp danh tính, yêu cầu một yếu tố bổ sung hoặc buộc người dùng hoàn thiện tài khoản trước khi trở về ứng dụng.

Keycloak tổ chức những công việc đó bằng **authentication flow**. Hiểu cấu trúc flow giúp người quản trị trả lời chính xác người dùng phải trải qua bước nào và điều kiện nào cho phép bỏ qua một nhánh.

Bài học dùng ba khái niệm:

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| Authentication flow | Cấu trúc tổ chức các bước và nhánh trong một quy trình | Luồng đăng nhập trình duyệt |
| Execution | Một lần đưa một bước hoặc subflow vào cấu trúc, kèm requirement và cấu hình | Bước nhập mật khẩu trong một nhánh |
| Required action | Việc người dùng phải hoàn thành để kết thúc quá trình truy cập theo yêu cầu tài khoản | Đổi mật khẩu tạm thời hoặc cấu hình OTP |

Các định nghĩa nền tảng được trình bày ở phần khái niệm của [tài liệu Keycloak](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/overview/concepts.adoc). Phần dưới đặt chúng vào các tình huống thiết kế, không coi một sơ đồ minh họa là cấu hình mặc định của mọi phiên bản.

## 2. Flow là cấu trúc có nhiều cấp

Một flow có thể chứa các bước và các subflow. Subflow lại chứa các bước khác. Cấu trúc này cho phép diễn tả những ý như “dùng một trong các cách đăng nhập” hoặc “khi đi vào nhánh này, phải hoàn thành toàn bộ các bước của nhánh”.

Mô hình minh họa:

```text
Browser entry
├── Existing session                         ALTERNATIVE
└── Login by credentials                     ALTERNATIVE
    ├── Username and password                REQUIRED
    └── Additional factor                    REQUIRED
```

Trong ví dụ giả định này:

- Ở cấp trên cùng, phiên hợp lệ và đăng nhập bằng credential là hai đường thay thế.
- Nếu đi vào nhánh credential, hai bước bên trong đều được yêu cầu.
- Yêu cầu hai bước trong nhánh credential không có nghĩa mọi người dùng có phiên SSO đều bị hỏi lại hai bước đó.

Điểm thứ ba rất quan trọng. Muốn yêu cầu xác thực lại cho một ngữ cảnh nhạy cảm, cần thiết kế rõ chính sách tái xác thực hoặc mức xác thực. Chỉ thêm một bước bên dưới một nhánh có thể bị bỏ qua sẽ không diễn tả được yêu cầu đó.

Flow không chỉ dành cho đăng nhập trình duyệt. Những quy trình như đăng ký, khôi phục credential hay lần đầu liên kết qua nhà cung cấp danh tính cũng có ngữ cảnh và cấu hình luồng riêng. Không mặc định thay đổi Browser flow sẽ thay đổi mọi đường đi vào tài khoản.

## 3. Authenticator và execution không phải một đối tượng

Authenticator có thể được hiểu là loại bước có khả năng thực hiện một nhiệm vụ. Execution là nơi loại bước đó được sử dụng trong một flow cụ thể, với vị trí, requirement và cấu hình tương ứng.

Ví dụ học tập: một loại bước kiểm tra OTP có thể được dùng trong hai luồng có mục đích khác nhau. Requirement hoặc cấu hình của execution trong luồng A không nên được suy ra từ execution ở luồng B.

[Server Developer Guide](https://www.keycloak.org/docs/latest/server_development/index.html) phân biệt authenticator, execution và cấu hình cho từng execution. Hiểu ở mức mô hình này đã đủ để quản trị flow; không cần triển khai mã mở rộng để sử dụng các bước có sẵn.

Một execution không nhất thiết hiển thị một trang. Kiểm tra phiên hiện có có thể hoàn tất mà không cần tương tác; bước nhập credential cần người dùng cung cấp dữ liệu. Vì vậy, số dòng trong bảng flow không bằng số màn hình người dùng sẽ thấy.

## 4. Requirement điều khiển cách đánh giá

Trong [Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/index.html), requirement gồm các giá trị quan trọng sau:

| Requirement | Ý nghĩa cốt lõi |
|---|---|
| `REQUIRED` | Những phần tử bắt buộc của cấp đang xét phải thành công |
| `ALTERNATIVE` | Một đường thay thế thành công có thể đáp ứng cấp đó khi cấu trúc cho phép |
| `DISABLED` | Phần tử không tham gia đánh giá |
| `CONDITIONAL` | Dùng cho subflow; điều kiện quyết định subflow được coi như bắt buộc hay bị bỏ qua |

Không coi `ALTERNATIVE` là “người dùng có thể bỏ qua tùy thích”. Đây là quy tắc đánh giá của flow. Việc có màn hình chọn cách khác còn phụ thuộc bước nào được cấu hình và credential người dùng có.

Cũng không trộn `REQUIRED` với `ALTERNATIVE` ở cùng một cấp rồi suy luận rằng tất cả đều chạy theo thứ tự nhìn thấy. Tài liệu nêu các phần tử required ở một cấp có thể khiến các phần tử alternative cùng cấp không được thực thi. Khi cần “A hoặc (B và C)”, biểu diễn bằng subflow có cấu trúc rõ ràng.

```text
Lựa chọn đăng nhập
├── Phương án A                       ALTERNATIVE
└── Phương án B gồm hai bước           ALTERNATIVE
    ├── B                             REQUIRED
    └── C                             REQUIRED
```

Đây là cấu trúc logic minh họa. Chỉ thay A/B/C bằng bước thật sau khi xác minh requirement mà bước đó hỗ trợ và hành vi trên phiên bản đang dùng.

## 5. Conditional subflow và điều kiện đã cấu hình credential

Một conditional subflow dùng điều kiện để xác định nhánh có được yêu cầu hay không. Cần phân biệt **đánh giá điều kiện** với **thực hiện bước xác thực** trong nhánh.

Ví dụ ý niệm:

```text
Bước xác thực chính                       REQUIRED
Nhánh xác thực bổ sung                    CONDITIONAL
├── Điều kiện: người dùng đã có credential phù hợp
└── Bước kiểm tra credential bổ sung       REQUIRED
```

Nếu điều kiện hỏi “người dùng đã có OTP chưa?”, một người chưa có OTP có thể không đi vào nhánh. Cấu hình đó diễn tả việc sử dụng yếu tố đã có, chưa diễn tả chính sách bắt mọi tài khoản đăng ký MFA.

Tài liệu chính thức về [các điều kiện xác thực](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/authentication/conditions.adoc) chỉ ra ý nghĩa của cấu hình conditional khi không có credential 2FA. Khi thiết kế chính sách bắt buộc, cần xử lý cả quá trình ghi danh yếu tố và việc dùng yếu tố trong những lần sau.

Một ma trận yêu cầu minh họa:

| Trạng thái tài khoản | Yêu cầu nghiệp vụ | Cần thiết kế |
|---|---|---|
| Chưa có yếu tố bổ sung | Phải đăng ký trước khi dùng ứng dụng | Đường ghi danh và required action hoặc cấu hình tương ứng |
| Đã có yếu tố bổ sung | Phải chứng minh yếu tố trong ngữ cảnh cần thiết | Execution và điều kiện áp dụng |
| Mất yếu tố | Khôi phục truy cập theo quy trình được kiểm soát | Luồng phục hồi và hỗ trợ riêng |
| Đã có phiên | Cần tăng mức xác thực cho thao tác nhạy cảm | Chính sách tái xác thực hoặc step-up phù hợp |

Một checkbox hoặc một execution không tự giải quyết cả bốn hàng.

## 6. Required action là việc còn phải hoàn thành

Người dùng có thể chứng minh được credential hiện tại nhưng vẫn chưa được hoàn tất đăng nhập vì tài khoản còn việc phải làm. Ví dụ, người dùng đang dùng mật khẩu tạm cần đặt mật khẩu mới; tài khoản thiếu thông tin bắt buộc cần cập nhật hồ sơ.

Các hành động như Update Password, Configure OTP, Verify Email hay cập nhật hồ sơ phụ thuộc khả năng và cấu hình của hệ thống. Required action có thể được đặt cho một người dùng, làm mặc định cho người dùng mới hoặc được kích hoạt bởi chính sách. [Nguồn: Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/index.html).

Không coi required action là một màn hình luôn xuất hiện ở mọi lần đăng nhập. Hành vi phụ thuộc loại action và điều kiện kích hoạt. Một action đã hoàn thành có thể không còn cần ở lần sau, nhưng chính sách thay đổi hoặc trạng thái tài khoản có thể phát sinh yêu cầu mới.

Sơ đồ khái niệm:

```mermaid
flowchart TD
    A[Bắt đầu yêu cầu đăng nhập] --> B[Thực hiện authentication flow phù hợp]
    B --> C{Xác thực đạt yêu cầu?}
    C -->|Không| D[Từ chối hoặc xử lý lỗi]
    C -->|Có| E{Còn required action áp dụng?}
    E -->|Có| F[Người dùng hoàn thành hành động]
    F --> E
    E -->|Không| G[Hoàn tất quá trình và trở về ứng dụng]
```

Sơ đồ diễn tả quan hệ trách nhiệm, không quy định thứ tự giữa mọi action hoặc mọi trường hợp đặc thù của giao thức.

### Configure OTP khác OTP Form

Một cách ghi nhớ bằng công việc:

- **Configure OTP:** thiết lập credential OTP cho tài khoản.
- **OTP Form:** kiểm tra bằng chứng OTP trong quá trình xác thực theo flow.

Chỉ thiết lập yếu tố không chứng minh yếu tố sẽ được kiểm tra ở mọi đường đăng nhập cần bảo vệ. Ngược lại, yêu cầu kiểm tra yếu tố nhưng chưa có quá trình ghi danh hay phục hồi có thể tạo trải nghiệm bị chặn.

## 7. Binding quyết định flow nào thật sự được sử dụng

Tạo hoặc chỉnh một flow chưa đủ để nó phục vụ yêu cầu đăng nhập. Cần xác định flow được gắn với ngữ cảnh nào, chẳng hạn binding ở realm hoặc lựa chọn override của client khi phiên bản và cấu hình hỗ trợ.

Một tình huống thường gặp:

```text
Quản trị viên sao chép và chỉnh flow "employee-login"
Client đang thử vẫn dùng Browser binding cũ
Kết quả: màn hình đăng nhập không thay đổi
```

Lúc chẩn đoán, cần kiểm tra flow thực tế được chọn trước khi tiếp tục sửa từng execution. Đồng thời xác định có phiên SSO hiện hữu, đường đăng nhập qua IdP hay cơ chế khác khiến nhánh đang quan sát không được thực hiện hay không.

Quy trình quản trị nên dùng bản sao của flow có sẵn để tạo cấu hình phù hợp, đặt tên có ý nghĩa và chuyển binding sau khi thử nghiệm. Trước khi thay đổi luồng quản trị, phải có đường phục hồi đã xác định để tránh khóa chính người vận hành khỏi hệ thống.

## 8. Ví dụ thiết kế cho cổng nhân viên

Yêu cầu giả định:

1. Nhân viên phải chứng minh yếu tố chính.
2. Nhân viên mới phải ghi danh yếu tố bổ sung trước khi hoàn tất truy cập.
3. Những lần đăng nhập sau phải đáp ứng chính sách xác thực bổ sung.
4. Thao tác nhạy cảm có thể cần xác thực lại theo ngữ cảnh riêng.
5. Mất yếu tố phải đi qua quy trình phục hồi được quản lý.

Phân tích trách nhiệm:

| Yêu cầu | Nơi cần xem xét |
|---|---|
| Chứng minh yếu tố chính | Authentication flow và credential được chấp nhận |
| Ghi danh yếu tố mới | Required action và chính sách tài khoản |
| Kiểm tra yếu tố đã ghi danh | Execution, subflow, condition và yêu cầu của flow |
| Xác thực lại khi cần | Phiên, ngữ cảnh client và chính sách mức xác thực |
| Phục hồi | Luồng phục hồi, quy trình hỗ trợ và cơ chế xác minh |

Không nên biến các dòng này thành “mọi tài khoản luôn phải dùng mật khẩu và OTP” khi yêu cầu thật còn cho phép phương pháp khác. Đầu tiên xác định mức bảo đảm cần đạt, rồi chọn các phương pháp được chấp nhận và thiết kế từng đường đi.

## 9. Kiểm tra một flow bằng nhiều trạng thái

Chỉ kiểm tra tài khoản đã có đủ credential và phiên mới sẽ bỏ sót nhiều nhánh. Một bộ tình huống có ý nghĩa có thể gồm:

| Tình huống | Điều phải quan sát |
|---|---|
| Tài khoản mới, chưa có credential bổ sung | Có hoàn thành được quá trình ghi danh bắt buộc không? |
| Tài khoản đã có credential bổ sung | Nhánh nào thực hiện và bằng chứng nào được yêu cầu? |
| Nhập credential sai | Có bị chặn theo đúng điểm kiểm soát không? |
| Đã có phiên SSO | Nhánh nào được bỏ qua, có phù hợp yêu cầu không? |
| Truy cập từ client có override | Đúng flow dự kiến có được chọn không? |
| Người dùng đi qua IdP bên ngoài | Chính sách được áp dụng ở đâu và bằng chứng nào được tin cậy? |
| Hủy một required action | Có ngăn hoàn tất truy cập theo đúng yêu cầu không? |
| Mất hoặc xóa một credential | Có đường phục hồi đúng chính sách không? |

Đối với MFA, cần có cả ca kiểm tra rằng người chưa đăng ký yếu tố không thể đi vòng qua chính sách và ca kiểm tra rằng người dùng hợp lệ không bị kẹt không có cách xử lý.

Không dùng việc ẩn một nút trên giao diện để thay thế điều kiện ở flow. Các client hoặc đường giao thức khác vẫn phải được xem xét theo cùng yêu cầu bảo đảm.

## 10. Chẩn đoán theo cấu trúc thay vì sửa ngẫu nhiên

Khi một bước không xuất hiện, có thể lần lượt hỏi:

1. Yêu cầu đang đi vào realm và client nào?
2. Flow nào đang được binding hoặc override chọn?
3. Có phiên hiện hữu hoặc nhánh thay thế nào đã thành công không?
4. Requirement của subflow và execution có đúng cấp không?
5. Điều kiện đang đánh giá tài khoản hay credential nào?
6. Bước bị disabled hoặc có cấu hình riêng nào chưa đúng?
7. Có required action đang chặn ở giai đoạn sau không?

Khi một bước xuất hiện quá thường xuyên, kiểm tra lại mục đích của nó: đó là bước chứng minh credential mỗi lần, hành động ghi danh hay yêu cầu do một chính sách chưa được thỏa mãn. Không gỡ action hoặc đổi requirement chỉ để bỏ qua màn hình mà chưa hiểu nguyên nhân.

Các log và sự kiện cần được đọc với mã tương quan thích hợp, tránh ghi credential hoặc mã OTP vào nhật ký để theo dõi luồng.

## 11. Tự kiểm tra

**Câu hỏi:** Đặt OTP trong một nhánh conditional chỉ chạy khi tài khoản đã có OTP có bắt mọi người dùng mới thiết lập OTP không?

**Trả lời:** Không thể suy luận như vậy. Cần một chính sách ghi danh và đường thực hiện cho người chưa có yếu tố, đồng thời kiểm tra đường đi thực tế.

**Câu hỏi:** Gán Configure OTP có thay thế bước kiểm tra OTP ở những lần đăng nhập sau không?

**Trả lời:** Không. Ghi danh credential và kiểm tra credential là hai công việc khác nhau.

**Câu hỏi:** Một flow mới đã có đủ execution nhưng người dùng vẫn dùng hành vi cũ thì nên xem gì trước?

**Trả lời:** Xác định flow đang thực sự được chọn, trạng thái phiên và các nhánh thay thế trước khi tiếp tục thay đổi execution.

Mô hình flow, execution và required action giúp biến yêu cầu xác thực thành những đường đi có thể phân tích, kiểm chứng và vận hành theo từng trạng thái tài khoản.