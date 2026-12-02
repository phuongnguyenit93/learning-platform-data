# REQUIRED, ALTERNATIVE, CONDITIONAL và DISABLED

Requirement là quy tắc Keycloak dùng để quyết định một execution hoặc subflow tham gia xác thực như thế nào. Bốn giá trị REQUIRED, ALTERNATIVE, CONDITIONAL và DISABLED không chỉ điều khiển việc có hiển thị một màn hình hay không; chúng quyết định những đường đi nào có thể dẫn đến đăng nhập thành công.

Điểm quan trọng nhất là requirement có ý nghĩa trong cấu trúc flow. Một OTP đặt REQUIRED bên trong một nhánh ALTERNATIVE chưa chắc là yêu cầu OTP cho mọi lần đăng nhập. Muốn đánh giá đúng, phải đọc cả cấp cha, các phần tử cùng cấp và những đường đi có thể bỏ qua nhánh đó.

Bài học này tập trung vào ngữ nghĩa của bốn requirement ở cấp cấu hình Keycloak. Các ví dụ độc lập với ngôn ngữ và framework của ứng dụng sử dụng OIDC hoặc SAML.

## 1. Đọc flow như một cây có phạm vi

Một flow có thể chứa execution trực tiếp và subflow. Subflow lại có các phần tử con. Hãy luôn vẽ thụt dòng:

```text
Flow đăng nhập
├─ Nhánh nhận diện phiên có sẵn                  ALTERNATIVE
└─ Nhánh xác thực tương tác                      ALTERNATIVE
   ├─ Username Password Form                    REQUIRED
   └─ OTP Form                                  REQUIRED
```

Ở cấp ngoài, hai nhánh là hai cách thay thế nhau. Ở trong nhánh tương tác, mật khẩu và OTP là các bước bắt buộc của chính nhánh đó.

Từ cây này có thể đặt hai câu hỏi khác nhau:

- Nếu đã đi vào nhánh tương tác, OTP có bắt buộc không? Có, vì nó là REQUIRED trong nhánh đó.
- Mọi đường đăng nhập thành công có đi qua OTP không? Chưa chắc, vì nhánh nhận diện phiên ở ngoài có thể thành công trước.

Sai lầm thường đến từ việc trả lời câu hỏi thứ hai bằng cách chỉ nhìn một dòng OTP REQUIRED.

Mỗi lần đọc cấu hình, ghi rõ phần tử cha trực tiếp. Hai dòng cùng tên nhưng nằm ở các subflow khác nhau không có cùng phạm vi quyết định.

## 2. Ý nghĩa của bốn requirement

| Requirement | Ý nghĩa ở phạm vi đang xét |
|---|---|
| REQUIRED | Các phần tử bắt buộc phải hoàn thành thành công; một bước bắt buộc thất bại làm luồng tương ứng không hoàn thành |
| ALTERNATIVE | Một phương án có thể đủ để đáp ứng nhóm phương án thay thế; không yêu cầu mọi phương án cùng hoàn thành |
| CONDITIONAL | Dùng cho subflow; điều kiện quyết định subflow hoạt động như REQUIRED hay DISABLED |
| DISABLED | Bỏ qua phần tử trong việc thực thi và xác định thành công của flow |

Một quy tắc đặc biệt: nếu REQUIRED và ALTERNATIVE được đặt cùng cấp trong cùng flow, các phần tử ALTERNATIVE không được thực thi. Xem [Execution requirements của Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

Các từ AND và OR có thể giúp ghi nhớ ý định, nhưng flow không phải biểu thức Boolean thuần túy. Execution có thể hiển thị challenge, chờ người dùng nhập, xử lý điều hướng hoặc kết thúc bằng lỗi. Không bỏ qua các hành vi đó khi thiết kế fallback.

## 3. REQUIRED: bắt buộc trong nhánh thực sự được chọn

Ví dụ một nhóm không có nhánh thay thế:

```text
Xác thực tương tác                              REQUIRED
├─ Username Password Form                       REQUIRED
└─ OTP Form                                     REQUIRED
```

Ý định là cả hai bước phải được đáp ứng trong subflow này. Nếu mật khẩu không hợp lệ, người dùng không được coi là đã hoàn thành chỉ vì có thể cung cấp OTP. Nếu OTP không hoàn thành, mật khẩu đúng chưa đủ để hoàn tất nhánh.

Tuy nhiên, chữ REQUIRED không tự tạo điều kiện tiên quyết cho execution. OTP cần xác định đúng người dùng và credential liên quan. Đặt OTP trước bước xác định người dùng không tạo ra một flow hợp lệ chỉ nhờ cùng đánh dấu REQUIRED.

### REQUIRED và việc đăng ký credential

Cũng cần phân biệt:

```text
Thực hiện yếu tố xác thực trong lần đăng nhập
                         khác với
Đăng ký yếu tố đó cho tài khoản
```

Nếu người dùng chưa có credential cần thiết, kết quả phụ thuộc authenticator và cấu hình required action liên quan. Khi triển khai OTP bắt buộc, phải kiểm thử đường đăng ký, đường khôi phục và tài khoản chưa có OTP; không chỉ kiểm thử tài khoản đã đăng ký.

Một cấu hình tốt cần trả lời được: người thuộc nhóm bắt buộc MFA nhưng chưa đăng ký sẽ được hướng dẫn đăng ký như thế nào, và có đường nào phát hành kết quả đăng nhập trước khi yêu cầu đó được đáp ứng không?

## 4. ALTERNATIVE: một phương án có thể đáp ứng, không phải lỗi nào cũng bỏ qua

Một nhóm lựa chọn có thể là:

```text
Bằng chứng xác thực thứ hai                      REQUIRED
├─ Phương thức OTP                              ALTERNATIVE
└─ Phương thức khóa bảo mật                      ALTERNATIVE
```

Đây là cây ý tưởng về việc cho phép một trong hai phương thức. Các phương thức thực tế phải được authenticator, credential và phiên bản Keycloak hỗ trợ. Không tạo hai dòng rồi mặc định người dùng sẽ có đúng trải nghiệm lựa chọn mong muốn.

ALTERNATIVE không đồng nghĩa “không bắt buộc làm gì”. Nếu subflow chứa các phương án thay thế là REQUIRED, nó vẫn cần một phương án đủ thành công để hoàn thành. DISABLED toàn bộ phương án không biến nhóm đó thành một bằng chứng xác thực hợp lệ.

### Thứ tự và challenge

Nếu một phương án có thể dùng lại phiên đã xác thực thành công, các phương án phía sau có thể không cần chạy. Nếu phương án cần tương tác, Keycloak có thể trả một challenge và tiếp tục sau phản hồi của người dùng.

Không coi danh sách ALTERNATIVE là chương trình “thử nhập sai mật khẩu, rồi tự động chuyển sang cách yếu hơn”. Một lỗi xác thực thực sự có thể kết thúc hoặc giữ người dùng trong bước đang xử lý; khả năng chuyển cách phụ thuộc các authenticator và giao diện hỗ trợ.

Khi chính sách cho phép nhiều cách, kiểm thử rõ:

| Trường hợp | Điều phải quan sát |
|---|---|
| Người dùng có một credential | Có thể dùng cách đã được cho phép và đã cấu hình |
| Người dùng có nhiều credential | Thứ tự ưu tiên và đường chọn cách khác đúng thiết kế |
| Phương thức chưa được cấu hình | Không tạo đường thành công rỗng |
| Nhập sai bằng chứng | Không tự hạ xuống phương thức ngoài chính sách |
| Hủy một challenge | Kết quả nhất quán, không coi việc hủy là thành công |

## 5. Không trộn REQUIRED và ALTERNATIVE cùng cấp

Cấu hình dễ gây hiểu nhầm:

```text
Nhóm đăng nhập
├─ Username Password Form                       REQUIRED
└─ OTP Form                                     ALTERNATIVE
```

Nhiều người đọc cây này thành “mật khẩu bắt buộc, OTP được dùng nếu có”. Nhưng quy tắc cùng cấp khiến ALTERNATIVE bị bỏ qua khi có REQUIRED. Đây không phải cách diễn đạt MFA tùy điều kiện.

Không sửa bằng cách đổi cả hai dòng thành ALTERNATIVE nếu ý định là mật khẩu cộng OTP. Khi đó đang thay ý định thành các phương án có thể đáp ứng thay nhau.

Một cách diễn đạt rõ hơn là tách trách nhiệm:

```text
Nhóm đăng nhập
├─ Xác thực chính                               REQUIRED
│  └─ Username Password Form                    REQUIRED
└─ Yếu tố bổ sung theo chính sách                CONDITIONAL
   ├─ Điều kiện chính sách                       REQUIRED
   └─ OTP Form                                  REQUIRED
```

Điều kiện phải là condition execution phù hợp, đặt trong conditional subflow. Tên “Điều kiện chính sách” ở đây là nhãn mô tả, không phải tên một authenticator có thể chọn nguyên văn trong mọi bản Keycloak.

Đây cũng là lý do phải giữ thụt dòng khi trao đổi cấu hình. Một ảnh chụp hoặc bản ghi chỉ liệt kê tên và requirement nhưng mất cấp cha có thể che hoàn toàn lỗi cấu trúc.

## 6. CONDITIONAL: cổng bật hoặc tắt subflow

Keycloak đánh giá các condition execution của conditional subflow. Khi tất cả condition đều đúng, subflow hoạt động như REQUIRED; nếu có điều kiện sai, nó hoạt động như DISABLED. Condition thành công không tự tạo ra một bằng chứng xác thực; một flow chỉ có các kiểm tra điều kiện chưa đủ để đăng nhập. Xem [mô hình xử lý flow trong tài liệu Keycloak](https://www.keycloak.org/docs/latest/server_development/index.html).

Bảng chân trị cho hai điều kiện:

| Điều kiện A | Điều kiện B | Trạng thái hiệu lực của subflow |
|---|---|---|
| Đúng | Đúng | REQUIRED |
| Đúng | Sai | DISABLED |
| Sai | Đúng | DISABLED |
| Sai | Sai | DISABLED |

Hai điều kiện cùng cấp trong một conditional subflow biểu đạt đồng thời đáp ứng, không phải “A hoặc B”. Nếu yêu cầu nghiệp vụ là OR, cần một thiết kế cấu trúc hoặc điều kiện được hỗ trợ thể hiện đúng OR; không ghép hai condition rồi đoán kết quả.

### Ví dụ yêu cầu OTP cho một nhóm đã xác định

```text
Xác thực chính                                 REQUIRED
└─ Username Password Form                      REQUIRED

OTP theo role                                  CONDITIONAL
├─ Condition - User Role                       REQUIRED
│  cấu hình role: require-mfa
└─ OTP Form                                    REQUIRED
```

`Condition - User Role` kiểm tra role được cấu hình. Với ví dụ này, ý định là người có role `require-mfa` phải đi qua OTP; người không có role bỏ qua subflow đó.

Điều kiện role cần người dùng đã được xác định, nên thứ tự trong ví dụ có chủ đích. Chính sách gán role cũng là một phần của kiểm soát: nếu đáng lẽ phải có role mà tài khoản không được gán, conditional subflow có thể bị tắt đúng theo cấu hình nhưng sai với yêu cầu nghiệp vụ.

### “Điều kiện sai” không đồng nghĩa “từ chối đăng nhập”

Trong conditional subflow nói trên, role không khớp làm bước OTP bị bỏ qua. Nó không tự từ chối người dùng. Nếu ý định là chỉ cho một nhóm được đăng nhập, cần thiết kế hành vi từ chối rõ ràng; không dùng một condition bật MFA như thể đó là cổng cấp quyền ứng dụng.

Đặc biệt, không thay thế kiểm tra quyền ở API bằng điều kiện trong login flow. Người đã xác thực vẫn cần được kiểm tra quyền trên tài nguyên họ yêu cầu.

## 7. `Condition - User Configured` có thể làm MFA chỉ áp dụng cho người đã đăng ký

Một mẫu dễ gây hiểu nhầm:

```text
Nhóm OTP                                       CONDITIONAL
├─ Condition - User Configured                 REQUIRED
└─ OTP Form                                    REQUIRED
```

Trong mẫu đơn giản này, condition xét việc người dùng đã được cấu hình cho authenticator liên quan. Nếu người dùng chưa có OTP, condition có thể sai và cả subflow bị bỏ qua. Do đó mẫu này phù hợp với ý định “dùng OTP khi đã cấu hình”, không tự thể hiện “mọi người phải đăng ký rồi dùng OTP”. Cách hoạt động này được giải thích trong [ví dụ conditional 2FA của Keycloak](https://www.keycloak.org/docs/latest/server_development/index.html).

Phân biệt ba chính sách:

| Chính sách | Câu hỏi quyết định |
|---|---|
| MFA tự nguyện | Người dùng đã đăng ký phương thức chưa? |
| MFA bắt buộc theo nhóm | Người dùng có thuộc phạm vi phải dùng MFA không? |
| MFA bắt buộc toàn bộ | Mọi đường thành công đã bảo đảm yếu tố cần thiết chưa? |

Không dùng tình trạng chưa đăng ký làm lý do bỏ qua một yêu cầu vốn bắt buộc. Đường enrollment và đường recovery phải được thiết kế cùng chính sách xác thực.

Khi subflow chứa nhiều phương thức, `Condition - User Configured` có thể xét nhiều authenticator theo cấu trúc requirement. Không mang kết luận từ mẫu một OTP sang cây phức tạp mà chưa kiểm tra cấu hình cụ thể.

## 8. Đổi parent từ CONDITIONAL sang REQUIRED không giữ nguyên phép kiểm tra điều kiện

Một thao tác sửa nhanh thường là đổi requirement của subflow sang REQUIRED và giữ nguyên các condition bên trong. Điều đó thay đổi vai trò của container; không nên hiểu thành “vẫn kiểm tra điều kiện nhưng làm mạnh hơn”.

Condition execution được dùng trong conditional subflow; nếu flow không mang requirement CONDITIONAL thì các condition không được đánh giá như cổng điều kiện đó. Tài liệu requirement của Keycloak nêu giới hạn này. Xem [quy tắc conditional subflow](https://www.keycloak.org/docs/latest/server_admin/).

Ví dụ cần phân biệt:

```text
Trước:
  OTP theo role                                CONDITIONAL
    Condition - User Role                      REQUIRED
    OTP Form                                   REQUIRED

Sau khi đổi container:
  OTP theo role                                REQUIRED
    Condition - User Role                      REQUIRED
    OTP Form                                   REQUIRED
```

Không kết luận bản sau vẫn chỉ áp dụng OTP cho đúng role dựa vào tên subflow. Tên chỉ là nhãn. Muốn bắt buộc OTP không điều kiện, hãy thiết kế nhóm thực thi không điều kiện rõ ràng; muốn phụ thuộc role, giữ đúng mô hình conditional và kiểm tra đầu vào role.

Tương tự, conditional subflow không có condition hợp lệ không phải cách tạo một nhánh mặc định luôn chạy. Hãy dùng requirement phù hợp với ý định.

## 9. DISABLED: bỏ một bước, không xóa credential hay thu hồi phiên

DISABLED loại phần tử khỏi việc thực thi trong flow đó. Nó không đồng nghĩa:

- Xóa OTP hoặc khóa bảo mật đã đăng ký của người dùng.
- Vô hiệu hóa credential đó trong mọi flow khác.
- Kết thúc các phiên SSO đang tồn tại.
- Thu hồi token đã phát hành.

Nếu tắt subflow cha, requirement của các phần tử con không làm chúng tự chạy bên ngoài nhánh. Một OTP REQUIRED nằm trong container DISABLED không còn là bước bắt buộc của lần thực thi đó.

Cần đặc biệt thận trọng khi dùng DISABLED trong xử lý sự cố MFA. Nếu policy yêu cầu yếu tố bổ sung, việc tắt nó có thể mở một đường đăng nhập yếu hơn. Phương án khôi phục nên được mô tả rõ về đối tượng, thời hạn, cách kiểm toán và điều kiện hoàn nguyên trong quy trình vận hành của hệ thống.

Trong bài học này, hãy kiểm thử các biến thể trên realm thử nghiệm và giữ một đường quản trị độc lập phù hợp. Không chuyển binding của flow thử nghiệm cho cả hệ thống khi chưa biết những đường thành công nó cho phép.

## 10. Ví dụ tổng hợp: nhận diện chính bằng một trong nhiều cách, rồi xét MFA

Giả sử ý định chính sách là:

1. Nhận diện người dùng bằng phiên SSO hợp lệ hoặc bằng mật khẩu.
2. Sau khi đã nhận diện, người có role `require-mfa` phải đáp ứng OTP trong flow này.
3. Người không có role đó được bỏ qua bước OTP.

Một cây ý tưởng:

```text
Flow chính
├─ Xác thực chính                               REQUIRED
│  ├─ Cookie                                    ALTERNATIVE
│  └─ Đăng nhập tương tác                        ALTERNATIVE
│     └─ Username Password Form                 REQUIRED
└─ OTP theo role                                CONDITIONAL
   ├─ Condition - User Role                     REQUIRED
   │  role = require-mfa
   └─ OTP Form                                  REQUIRED
```

Điểm cấu trúc là Cookie và nhánh mật khẩu cùng nằm trong container REQUIRED, còn việc xét MFA nằm phía sau ở cấp ngoài. Cookie thành công chỉ hoàn thành “Xác thực chính”; nó không tự bỏ qua subflow OTP ở cấp ngoài.

Đây là mô hình minh họa, không phải cấu hình mặc định của Keycloak và không phải giải pháp step-up hoàn chỉnh. Nó chưa mô tả tuổi của bằng chứng MFA, ACR/LoA hoặc yêu cầu tái xác thực theo ứng dụng. Những yêu cầu đó cần chính sách bổ sung, không suy ra từ chữ REQUIRED.

### Dự đoán kết quả trước khi chạy

| Phiên SSO | Role `require-mfa` | Đường dự kiến |
|---|---|---|
| Hợp lệ | Có | Cookie đáp ứng xác thực chính, sau đó xét và yêu cầu OTP |
| Hợp lệ | Không | Cookie đáp ứng xác thực chính, bỏ subflow OTP |
| Không có | Có | Mật khẩu, sau đó OTP hoặc đường đăng ký được chính sách cho phép |
| Không có | Không | Mật khẩu, bỏ subflow OTP |

Nếu một tài khoản có role mà không bị yêu cầu OTP khi dùng Cookie, cần kiểm tra cây thực tế, flow đang được chọn và các điều kiện hiệu lực. Không vội đổi OTP thành REQUIRED lần nữa nếu nó đã có requirement đó nhưng nằm sai nhánh.

## 11. Mẫu đối lập: OTP REQUIRED vẫn có thể bị một nhánh ngoài bỏ qua

Xét cây khác:

```text
Flow chính
├─ Cookie                                       ALTERNATIVE
└─ Mật khẩu và OTP                              ALTERNATIVE
   ├─ Username Password Form                    REQUIRED
   └─ OTP Form                                  REQUIRED
```

Trong cây này, Cookie hợp lệ có thể đáp ứng nhóm lựa chọn ngoài. Nhánh mật khẩu và OTP không cần được thực thi chỉ vì OTP bên trong là REQUIRED.

Cả hai cây đều có dòng “OTP Form REQUIRED”, nhưng có chính sách khác nhau. Đây là ví dụ cho thấy kiểm tra cấu hình bằng cách tìm một từ khóa không đủ để đánh giá bảo đảm xác thực.

Một cách rà soát hữu ích là liệt kê mọi đường thành công:

```text
Đường 1: Cookie
Đường 2: Username/Password + OTP
```

Sau đó hỏi đường 1 có đáp ứng ý định bảo đảm của ứng dụng không. Nếu mục tiêu chỉ là dùng lại phiên SSO đã đáp ứng chính sách, cần đánh giá trạng thái và độ mới của phiên. Nếu mục tiêu là luôn yêu cầu một yếu tố mới, cấu trúc trên chưa diễn đạt yêu cầu đó.

## 12. Quy trình thiết kế và kiểm thử requirement

### Bước 1: Viết chính sách bằng câu đầy đủ

Ví dụ: “Người thuộc nhóm quản trị phải đáp ứng một trong các phương thức MFA đã được cho phép trước khi hoàn tất đăng nhập trong phạm vi flow này”. Câu đó rõ hơn “bật OTP”.

### Bước 2: Vẽ cây và chỉ rõ cấp cha

Ghi requirement của cả container lẫn các execution con. Đặt tên theo mục đích, nhưng luôn đánh giá requirement thật thay vì suy luận từ tên.

### Bước 3: Liệt kê mọi đường thành công

Với mỗi nhánh ALTERNATIVE, ghi những bằng chứng có thể đủ để hoàn thành. Với mỗi conditional subflow, ghi tình huống nó chuyển thành DISABLED.

### Bước 4: Kiểm tra điều kiện có đủ dữ liệu

Nếu condition cần user hoặc role, bảo đảm người dùng đã được xác định tại điểm đó. Nếu dùng client scope hoặc trạng thái phương thức trước đó, ghi rõ đầu vào và các giả định tương ứng.

### Bước 5: Xác nhận flow thực sự được chọn

Một flow được lưu chưa chắc đang dùng cho yêu cầu hiện tại. Kiểm tra binding của realm, override của client hoặc chính sách chọn flow nếu có. Browser flow cũng không tự bao phủ mọi grant hay đường xác thực khác của hệ thống.

### Bước 6: Chạy ma trận dương và âm

| Ca thử | Mục đích |
|---|---|
| Không có cookie SSO | Quan sát đầy đủ đường tương tác |
| Có cookie SSO hợp lệ | Tìm những nhánh bị bỏ qua do tái sử dụng phiên |
| Có và không có role điều kiện | Xác nhận ranh giới bật/tắt conditional subflow |
| Có và chưa có credential | Kiểm tra enrollment, không chỉ challenge |
| Nhập sai credential bắt buộc | Không hoàn thành qua đường ngoài chính sách |
| Có nhiều phương thức thay thế | Kiểm tra lựa chọn và thứ tự thực tế |
| Tắt một execution hoặc subflow | Quan sát phạm vi tác động thực sự |
| Client có override khác | Không đánh giá nhầm một flow chưa được gọi |

Ghi kết quả bằng đường thực thi, yếu tố đã đáp ứng và trạng thái cuối. Việc “đã thấy màn hình OTP một lần” không chứng minh mọi đường thành công đều tuân thủ MFA.

## 13. Những suy luận cần tránh

| Suy luận | Vấn đề |
|---|---|
| REQUIRED nghĩa là mọi người đều phải làm bước đó | Có thể có nhánh cha bị bỏ qua |
| ALTERNATIVE là bước tùy thích cạnh REQUIRED | Các alternative cùng cấp có thể không chạy |
| CONDITIONAL sai nghĩa là login bị từ chối | Thường là tắt subflow đó |
| Condition đúng nghĩa là user đã xác thực | Condition không tự tạo bằng chứng xác thực |
| OTP REQUIRED chắc chắn buộc đăng ký OTP | Phải xem điều kiện bao ngoài và required action |
| DISABLED xóa phương thức của người dùng | Chỉ tác động phần tử trong flow được cấu hình |
| Hai condition là chọn một trong hai | Trong conditional subflow, các condition phải đồng thời đúng |
| Đổi tên subflow làm thay đổi chính sách | Tên không thay requirement và cấu trúc |

## 14. Bài tập tự kiểm tra

Một quản trị viên muốn “mật khẩu bắt buộc, OTP nếu đã đăng ký” và tạo:

```text
Đăng nhập
├─ Username Password Form                       REQUIRED
└─ OTP Form                                     ALTERNATIVE
```

Sau đó họ thấy OTP không xuất hiện và đổi thành:

```text
Đăng nhập
├─ Cookie                                       ALTERNATIVE
└─ Nhập thông tin                               ALTERNATIVE
   ├─ Username Password Form                    REQUIRED
   └─ OTP Form                                  REQUIRED
```

Hãy giải thích hai cấu hình khác nhau ở đâu và cấu hình thứ hai có bắt buộc OTP cho người đã có cookie SSO hay không.

Một lời giải đúng là cấu hình đầu trộn REQUIRED với ALTERNATIVE cùng cấp nên OTP không được thực thi theo quy tắc đó. Cấu hình thứ hai nhóm mật khẩu và OTP thành một phương án, nhưng Cookie là phương án khác ở ngoài. Nếu Cookie thành công, nhánh có OTP có thể bị bỏ qua.

Để đạt ý định “OTP nếu đã đăng ký”, cần diễn đạt điều kiện cấu hình credential trong conditional subflow tại đúng vị trí, đồng thời quyết định rõ điều kiện đó có áp dụng sau tái sử dụng SSO hay chỉ trong nhánh tương tác. Nếu đổi yêu cầu thành “MFA bắt buộc”, phải thay cả thiết kế enrollment và mọi đường thành công có thể tránh MFA, không chỉ đổi một ô requirement.