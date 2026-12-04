# Consent, chính sách tổ chức và quyền quản trị cấp trước

Trong OAuth 2.0, client yêu cầu quyền truy cập bằng các `scope`. Authorization server (AS) quyết định có cấp quyền hay không dựa trên sự cho phép của resource owner và chính sách áp dụng. Với ứng dụng phục vụ doanh nghiệp, quyết định đó còn có thể chịu sự kiểm soát của quản trị viên tổ chức hoặc tenant. OpenID Connect (OIDC) bổ sung cách chuẩn hóa việc xác thực người dùng; consent trong OIDC thường được xử lý cùng luồng authorize của OAuth 2.0.

Trong module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, cần phân biệt sự đồng ý của người dùng, phê duyệt của quản trị viên và quyền được cấp trước theo chính sách. Đây là các yếu tố ảnh hưởng đến việc AS phát hành token cho ứng dụng web, mobile và dịch vụ. Các khái niệm trong bài áp dụng chung cho mọi nền tảng, không phụ thuộc Java hoặc framework.

## 1. Consent nằm ở đâu trong luồng OAuth 2.0/OIDC?

Consent là quyết định cho phép một client truy cập một tập tài nguyên hoặc thực hiện một nhóm hành động trong phạm vi nhất định. Khi client yêu cầu scope, AS kiểm tra yêu cầu đó có hợp lệ với client, resource server, người dùng và chính sách hay không. Tùy hệ thống, AS có thể yêu cầu người dùng chấp thuận, yêu cầu quản trị viên phê duyệt, sử dụng một quyền đã được cấp trước đó hoặc từ chối yêu cầu.

Consent thường xuất hiện sau khi người dùng được xác thực và trước khi AS phát hành authorization code hoặc token. Tuy nhiên, OAuth 2.0 không quy định một giao diện consent duy nhất, cũng không bắt buộc mọi yêu cầu đều phải hiển thị màn hình xác nhận. AS có thể lưu lại quyết định trước đó hoặc áp dụng chính sách quản trị.

```mermaid
flowchart TD
    A[Client yêu cầu scope] --> B[AS kiểm tra client, redirect URI và scope]
    B --> C{Chính sách tổ chức cho phép?}
    C -->|Không| X[Từ chối hoặc yêu cầu admin review]
    C -->|Có| D{Đã có grant hợp lệ?}
    D -->|Có| G[Áp dụng grant đã lưu]
    D -->|Chưa| E{Ai có quyền chấp thuận?}
    E -->|Người dùng| F[Hiển thị consent cho người dùng]
    E -->|Quản trị viên| H[Quản trị viên phê duyệt]
    F --> I{Được chấp thuận?}
    H --> I
    I -->|Không| X
    I -->|Có| J[Lưu grant theo chính sách]
    G --> K[AS phát hành code hoặc token trong phạm vi được cấp]
    J --> K
    K --> L[Resource server xác minh token và quyền trên tài nguyên]
```

Sơ đồ thể hiện các quyết định thường gặp, không phải một state machine bắt buộc của mọi nhà cung cấp. Một hệ thống có thể kết hợp consent của người dùng với phê duyệt của quản trị viên hoặc bỏ qua màn hình khi đã có grant hợp lệ.

## 2. User consent: người dùng chấp thuận quyền cho ứng dụng

User consent là sự đồng ý của người dùng đối với quyền mà client yêu cầu. Ví dụ, ứng dụng quản lý lịch yêu cầu:

```text
scope=openid profile calendar.read
```

AS có thể hiển thị cho người dùng biết ứng dụng muốn đọc thông tin hồ sơ và xem lịch. Nếu người dùng chấp thuận, AS ghi nhận grant tương ứng rồi tiếp tục luồng. Nếu người dùng từ chối, AS không được phát hành token với các quyền đã bị từ chối; client cần xử lý phản hồi từ chối hoặc lỗi tương ứng.

Một màn hình consent hữu ích cần giúp người dùng hiểu:

- **Ứng dụng nào đang yêu cầu quyền:** tên và danh tính client phải rõ ràng, tránh để ứng dụng giả mạo tên của dịch vụ đáng tin cậy.
- **Quyền nào được yêu cầu:** diễn giải scope bằng ngôn ngữ dễ hiểu, ví dụ đọc lịch, xem email hoặc tạo tệp.
- **Quyền được dùng vào mục đích gì:** giải thích ngắn gọn chức năng cần quyền đó và phạm vi dữ liệu liên quan.
- **Ai đang cấp quyền:** người dùng cần biết họ đang cho phép ứng dụng truy cập dữ liệu của chính họ hay một nguồn lực thuộc tổ chức.
- **Cách xem lại hoặc thu hồi:** cung cấp đường dẫn đến nơi quản lý các ứng dụng đã được cấp quyền nếu nền tảng có hỗ trợ.

Người dùng có thể chỉ chấp thuận một phần quyền nếu AS và giao diện hỗ trợ lựa chọn đó. Client phải kiểm tra quyền thực tế được cấp, không giả định toàn bộ scope yêu cầu đều được chấp thuận. Nếu một chức năng phụ thuộc vào scope bị từ chối, ứng dụng nên giải thích chức năng nào không thể hoạt động và chỉ yêu cầu lại quyền khi có nhu cầu rõ ràng.

### Consent trước đó và yêu cầu tương tác

AS có thể lưu grant theo người dùng, client, resource và scope. Khi người dùng quay lại ứng dụng, AS có thể nhận ra grant còn hiệu lực và không hiển thị màn hình consent lần nữa. Điều này giúp giảm phiền toái, nhưng grant cũ cần được quản lý khi quyền thay đổi hoặc ứng dụng không còn được sử dụng.

Trong OIDC, tham số `prompt` điều khiển một số hành vi tương tác tại authorization endpoint:

| Giá trị | Ý nghĩa |
| --- | --- |
| `prompt=consent` | Yêu cầu OP hiển thị bước consent, kể cả khi có thể đã lưu quyết định trước đó, theo khả năng và quy tắc của OP. |
| `prompt=none` | Yêu cầu xử lý không tương tác. Nếu cần đăng nhập hoặc consent mà không thể hoàn tất âm thầm, OP trả lỗi thích hợp như `login_required` hoặc `consent_required`. |
| `prompt=login` | Yêu cầu OP xác thực lại người dùng. |

`prompt=none` không phải cách để vượt qua consent hoặc chính sách tổ chức. Nếu thiếu grant hoặc cần người dùng tương tác, client phải chuyển sang luồng tương tác phù hợp và xử lý lỗi đúng cách. `prompt=consent` cũng không có nghĩa người dùng buộc phải chấp thuận.

## 3. Admin consent: quản trị viên phê duyệt quyền cho tổ chức

Trong môi trường doanh nghiệp, một ứng dụng có thể yêu cầu quyền truy cập dữ liệu của nhiều người dùng hoặc tài nguyên thuộc tổ chức. Tổ chức thường giới hạn người dùng tự chấp thuận ứng dụng, đặc biệt khi scope cho phép đọc dữ liệu nhạy cảm, truy cập nhiều tài khoản hoặc thực hiện thao tác ghi.

**Admin consent** là cách gọi phổ biến trong các nền tảng định danh doanh nghiệp cho quyết định phê duyệt của quản trị viên. Đây không phải một endpoint hay tham số chung bắt buộc của OAuth 2.0 core. Cách thực hiện, loại vai trò được phép phê duyệt và phạm vi tác động phụ thuộc nhà cung cấp cùng chính sách tenant.

Quản trị viên có thể:

- Phê duyệt một ứng dụng được phép sử dụng trong tenant.
- Chấp thuận một tập delegated permissions để người dùng đăng nhập và ứng dụng hành động trong phạm vi quyền của họ.
- Cấp application permissions cho một dịch vụ hoạt động bằng danh tính ứng dụng, thường không có người dùng cuối trong yêu cầu.
- Giới hạn ứng dụng chỉ dành cho một nhóm người dùng được gán hoặc cho phép theo điều kiện của tổ chức.
- Từ chối, thu hồi hoặc yêu cầu xem xét lại quyền đã cấp khi ứng dụng thay đổi hoặc có dấu hiệu rủi ro.

Quyền admin consent có thể có phạm vi rộng, ví dụ chấp thuận đọc dữ liệu của toàn tenant. Vì vậy, việc phê duyệt cần dựa trên danh tính ứng dụng đã xác minh, nhà phát hành, mục đích kinh doanh, scope thực tế, dữ liệu bị tác động và khả năng thu hồi. Không nên cấp quyền quản trị chỉ để làm biến mất màn hình consent cho người dùng.

## 4. Delegated permissions và application permissions

Nhiều nền tảng doanh nghiệp dùng hai nhóm quyền sau. Tên gọi có thể khác nhau giữa các nhà cung cấp; đây là mô hình triển khai phổ biến, không phải hai từ khóa OAuth bắt buộc trong mọi hệ thống.

| Nhóm quyền | Ai là chủ thể thực hiện? | Phạm vi quyết định | Ví dụ |
| --- | --- | --- | --- |
| **Delegated permission** | Ứng dụng hành động thay mặt một người dùng đã đăng nhập. | Quyền của ứng dụng được kết hợp với quyền và chính sách của người dùng. | Ứng dụng lịch đọc lịch của người dùng đang đăng nhập. |
| **Application permission** | Dịch vụ hành động bằng danh tính của chính ứng dụng, không cần người dùng cuối hiện diện. | Quyền được cấp cho service principal hoặc danh tính workload theo chính sách tổ chức. | Dịch vụ sao lưu đọc dữ liệu trong một phạm vi tenant đã được phê duyệt. |

Delegated permission thường gắn với authorization code flow và phiên người dùng. Application permission thường gắn với Client Credentials Grant hoặc cơ chế workload identity tương đương. Các quyền application có thể cho phép truy cập rộng hơn vì không có quyền của người dùng làm giới hạn bổ sung; do đó thường cần quản trị viên phê duyệt và nên được giới hạn ở mức tối thiểu.

Ví dụ: ứng dụng báo cáo có thể yêu cầu delegated scope `reports.read` để người dùng xem báo cáo mà họ được phép xem. Một tiến trình tổng hợp dữ liệu chạy mỗi đêm có thể cần application permission để đọc một tập dữ liệu do tổ chức chỉ định. Hai trường hợp không nên dùng chung một quyền rộng chỉ để đơn giản hóa cấu hình.

**Admin consent không tự biến delegated permission thành application permission.** Quản trị viên có thể phê duyệt trước delegated permission cho tenant, nhưng ứng dụng vẫn hành động thay mặt người dùng khi dùng luồng delegated. Application permission là một loại quyền khác, với chủ thể và cách kiểm soát riêng.

## 5. Quyền được cấp trước (pre-authorized permissions)

Quyền được cấp trước là quyền mà tổ chức, quản trị viên hoặc quy trình tin cậy đã chấp thuận trước khi người dùng bắt đầu một phiên sử dụng cụ thể. Khi client yêu cầu đúng tập scope đã được cấp, AS có thể bỏ qua màn hình consent tương ứng hoặc áp dụng grant có sẵn.

Thuật ngữ `pre-authorized` và cách lưu grant khác nhau giữa các nền tảng. Trong mô hình tổng quát, quyền cấp trước có thể đến từ:

- **Quản trị viên phê duyệt cho tenant:** tổ chức đã rà soát ứng dụng và chấp thuận một tập quyền được phép sử dụng.
- **Quy trình cấp quyền nội bộ:** bộ phận IT hoặc chủ sở hữu dữ liệu đăng ký ứng dụng vào danh sách được phép theo một mục đích đã xác định.
- **Grant đã được người dùng chấp thuận trước:** người dùng đã cấp quyền trong lần sử dụng trước và quyết định đó vẫn còn hiệu lực.
- **Ứng dụng hoặc client được tin cậy theo chính sách:** nền tảng có thể đánh dấu một số client nội bộ đã được kiểm duyệt để giảm bước tương tác, trong phạm vi cho phép.

Quyền cấp trước giúp trải nghiệm nhất quán và giảm consent fatigue. Tuy nhiên, nó không phải một token, không làm cho client trở thành ứng dụng đáng tin cậy trong mọi ngữ cảnh và không bỏ qua kiểm tra redirect URI, client identity, grant type, token validation hoặc phân quyền tại resource server.

### Những điều quyền cấp trước không đảm bảo

- Không đảm bảo mọi người dùng trong tenant đều được phép sử dụng ứng dụng; tổ chức vẫn có thể yêu cầu gán người dùng hoặc nhóm.
- Không cấp scope mà client chưa được đăng ký hoặc AS không hỗ trợ.
- Không biến scope thành quyền truy cập mọi bản ghi; resource server vẫn kiểm tra quyền trên từng tài nguyên.
- Không kéo dài vô hạn hiệu lực của grant. Tổ chức hoặc người dùng có thể thu hồi, thay đổi hoặc giới hạn grant theo chính sách.
- Không thay thế việc đánh giá nhà phát hành, mã ứng dụng, quyền quản trị và mục đích sử dụng.

## 6. Chính sách tổ chức và tenant kiểm soát consent

Chính sách tổ chức quyết định ai được phép cấp quyền và trong điều kiện nào. Một tenant có thể áp dụng nhiều lớp kiểm soát:

| Lớp chính sách | Câu hỏi cần trả lời | Biện pháp thường dùng |
| --- | --- | --- |
| Ai được consent? | Người dùng thường có thể tự cấp quyền không? | Cho phép, giới hạn hoặc tắt user consent; yêu cầu admin approval với scope nhạy cảm. |
| Ứng dụng nào được dùng? | Client có được tổ chức tin cậy và cho phép không? | Allowlist, publisher verification, app assignment, rà soát nguồn phát hành. |
| Scope nào được cấp? | Quyền có vượt quá nhu cầu nghiệp vụ không? | Phân loại scope, chặn quyền rủi ro cao, yêu cầu phê duyệt riêng. |
| Ai được phê duyệt? | Vai trò nào có thẩm quyền đối với loại dữ liệu này? | Phân quyền quản trị tối thiểu, phê duyệt nhiều bước với quyền rộng. |
| Áp dụng cho ai? | Toàn tenant hay chỉ nhóm người dùng/dịch vụ? | Gán ứng dụng cho nhóm, giới hạn tenant hoặc resource cụ thể. |
| Theo dõi và rà soát? | Ai đã cấp quyền, khi nào và vì lý do gì? | Audit log, định kỳ rà soát grant, thu hồi quyền không còn cần thiết. |

Một số nền tảng gọi quy trình chuyển yêu cầu consent của người dùng sang hàng đợi quản trị là **admin consent workflow** hoặc **admin approval workflow**. Đây là tính năng của nhà cung cấp, không phải giao thức chuẩn chung. Client cần xử lý trạng thái chờ phê duyệt theo cách nền tảng quy định và không được giả định rằng yêu cầu đã gửi đồng nghĩa quyền đã được cấp.

Chính sách có thể thay đổi theo loại dữ liệu, mức độ rủi ro và nhóm người dùng. Ví dụ, scope đọc tên hiển thị có thể được cho phép theo user consent, trong khi scope đọc hộp thư hoặc ghi dữ liệu toàn tổ chức cần admin approval. Quy tắc cụ thể thuộc tổ chức và nhà cung cấp; không có một ngưỡng scope chung áp dụng cho mọi doanh nghiệp.

## 7. Từ scope yêu cầu đến quyền thực tế được thực thi

Để phân tích một yêu cầu, hãy phân biệt bốn tập quyền:

1. **Scope được client yêu cầu:** giá trị client gửi trong authorization request.
2. **Scope được AS cho phép:** phần yêu cầu vượt qua kiểm tra đăng ký, consent và chính sách tổ chức.
3. **Scope được thể hiện trong token:** quyền thực tế mà token đại diện theo hợp đồng của issuer; có thể ít hơn scope yêu cầu.
4. **Hành động được resource server cho phép:** kết quả sau khi RS xác minh token, kiểm tra scope, vai trò, tenant, quyền sở hữu và quy tắc nghiệp vụ.

```mermaid
flowchart LR
    A[Requested scopes] --> B[AS policy and consent]
    B --> C[Granted scopes]
    C --> D[Scopes represented by token]
    D --> E[RS validates token]
    E --> F[Resource-level authorization]
    F --> G[Allow or deny action]
```

Ví dụ, client yêu cầu `orders.read orders.write`. Người dùng chỉ chấp thuận `orders.read`, hoặc chính sách tổ chức chỉ cho phép scope đọc. AS có thể phát hành token với `orders.read`. Khi client gọi API để đọc đơn hàng, RS kiểm tra token và quyền trên đơn hàng cụ thể. Khi client gọi thao tác cập nhật, RS từ chối vì token không có `orders.write`. Ngay cả khi token có `orders.read`, RS vẫn phải xác minh đơn hàng thuộc người dùng hoặc tenant được phép truy cập.

Vì vậy, consent là một đầu vào của quyết định cấp quyền. Nó không thay thế kiểm tra token và phân quyền tại resource server. AS không thể biết mọi điều kiện nghiệp vụ của từng bản ghi mà API quản lý.

## 8. Vòng đời grant và thu hồi consent

Grant cần được quản lý từ lúc cấp đến khi hết hiệu lực hoặc bị thu hồi. Một vòng đời phổ biến gồm:

- **Yêu cầu:** client xin scope phục vụ một tính năng cụ thể.
- **Đánh giá:** AS kiểm tra đăng ký client, consent hiện có, chính sách tổ chức và thẩm quyền phê duyệt.
- **Cấp và lưu:** AS ghi nhận grant theo client, subject hoặc tenant, resource và tập scope liên quan.
- **Sử dụng:** client nhận token; RS xác minh token và thực thi quyền.
- **Rà soát:** người dùng hoặc quản trị viên xem lại ứng dụng, scope, lần sử dụng và mục đích còn phù hợp hay không.
- **Thu hồi hoặc thay đổi:** grant có thể bị thu hẹp hoặc xóa; refresh token có thể bị thu hồi; client cần xử lý việc không thể làm mới token.

Thu hồi consent và thu hồi token liên quan nhưng không phải lúc nào cũng đồng thời hoặc tức thì. Nếu AS thu hồi grant, các lần refresh tiếp theo có thể bị từ chối. Access token dạng JWT đã phát hành có thể vẫn được RS chấp nhận cho đến khi hết hạn nếu RS chỉ xác minh chữ ký tại chỗ và không có cơ chế kiểm tra trạng thái hoặc thu hồi. Hệ thống có yêu cầu thu hồi nhanh cần cân nhắc access token thời hạn ngắn, introspection, danh sách thu hồi hoặc cơ chế kiểm soát phiên phù hợp.

Khi nhân viên rời tổ chức, chuyển nhóm hoặc ứng dụng ngừng hoạt động, tổ chức cần xem xét thu hồi cả grant của người dùng, quyền ứng dụng và thông tin xác thực workload liên quan. Chỉ xóa ứng dụng khỏi màn hình người dùng không đảm bảo mọi token hoặc quyền phía máy chủ đã mất hiệu lực.

## 9. Rủi ro consent và cách phòng vệ

### Consent phishing và ứng dụng độc hại

Kẻ tấn công có thể tạo một ứng dụng trông giống dịch vụ quen thuộc rồi yêu cầu người dùng cấp quyền đọc dữ liệu hoặc gửi thư. Người dùng có thể tin vào màn hình đăng nhập của nhà cung cấp mà không nhận ra họ đang trao quyền cho một client khác. Đây là dạng consent phishing.

Biện pháp giảm rủi ro:

- Hiển thị tên, nhà phát hành và danh tính ứng dụng rõ ràng; người dùng cần kiểm tra ứng dụng nào đang xin quyền.
- Giới hạn user consent, đặc biệt với scope nhạy cảm hoặc quyền truy cập dữ liệu rộng.
- Ưu tiên ứng dụng đã xác minh nhà phát hành và được tổ chức cho phép; publisher verification hỗ trợ đánh giá nguồn phát hành nhưng không tự chứng minh ứng dụng an toàn.
- Yêu cầu admin approval cho quyền rủi ro cao và rà soát scope trước khi phê duyệt.
- Đào tạo người dùng nhận biết yêu cầu quyền không liên quan đến chức năng họ đang sử dụng.

### Cấp quyền quá rộng hoặc cấp trước thiếu kiểm soát

Một client yêu cầu nhiều scope hơn nhu cầu có thể truy cập dữ liệu nhạy cảm nếu người dùng hoặc quản trị viên chấp thuận. Grant cấp trước diện rộng làm giảm cơ hội người dùng nhận biết quyền đang được cấp.

Biện pháp giảm rủi ro:

- Áp dụng least privilege: chỉ yêu cầu scope tối thiểu cho tính năng hiện tại.
- Tách client theo mục đích hoặc mức rủi ro để không phải cấp mọi quyền cho một ứng dụng.
- Ghi nhận lý do nghiệp vụ, chủ sở hữu ứng dụng, dữ liệu được truy cập và người phê duyệt.
- Đặt thời điểm rà soát hoặc điều kiện hết hiệu lực cho quyền cấp trước nếu nền tảng hỗ trợ.
- Thu hồi scope không còn cần thiết và kiểm tra token/refresh token sau thay đổi.

### Lạm dụng quyền quản trị

Tài khoản quản trị có thể phê duyệt quyền ảnh hưởng đến nhiều người dùng hoặc dữ liệu toàn tổ chức. Nếu tài khoản này bị chiếm đoạt hoặc cấp quyền thiếu thận trọng, phạm vi ảnh hưởng có thể rất lớn.

Biện pháp giảm rủi ro gồm dùng tài khoản quản trị chuyên biệt, xác thực mạnh, cấp vai trò tối thiểu cần thiết, phê duyệt độc lập cho quyền nhạy cảm, ghi log đầy đủ và rà soát định kỳ. Không dùng tài khoản quản trị toàn cục cho các thao tác thông thường nếu vai trò hẹp hơn có thể thực hiện nhiệm vụ.

## 10. Ví dụ: triển khai ứng dụng lịch trong doanh nghiệp

Một công ty muốn triển khai ứng dụng lịch cho nhân viên. Ứng dụng yêu cầu `openid profile calendar.read` để người dùng đăng nhập và xem lịch cá nhân.

1. Nhóm phát triển đăng ký client với redirect URI, loại client và grant phù hợp. Client chỉ yêu cầu các scope cần cho chức năng.
2. Chính sách tenant cho phép user consent với scope hồ sơ cơ bản nhưng yêu cầu admin approval với scope lịch.
3. Quản trị viên kiểm tra nhà phát hành, mục đích, quyền và phạm vi dữ liệu. Nếu chấp thuận, tenant có thể lưu grant delegated cho ứng dụng.
4. Người dùng đăng nhập và ứng dụng nhận token theo Authorization Code + PKCE. Tùy cấu hình, AS có thể không hiển thị lại consent cho scope đã được admin cấp trước.
5. API lịch xác minh access token, kiểm tra scope `calendar.read` và áp dụng quyền trên lịch mà người dùng được phép xem.
6. Khi công ty ngừng triển khai ứng dụng, quản trị viên thu hồi grant, vô hiệu hóa hoặc gỡ gán ứng dụng và rà soát token/phiên còn hiệu lực theo cơ chế của hệ thống.

Nếu ứng dụng cần một tiến trình nền tổng hợp lịch mà không có người dùng đăng nhập, đó là nhu cầu khác. Tổ chức phải đánh giá application permission riêng, giới hạn tài nguyên mà tiến trình được phép đọc và phê duyệt theo thẩm quyền phù hợp. Không nên chuyển delegated permission thành quyền ứng dụng rộng chỉ để tiến trình chạy nền thuận tiện hơn.

## 11. Checklist cho người thiết kế và quản trị

- [ ] Mỗi scope được yêu cầu gắn với một tính năng và mục đích cụ thể.
- [ ] User consent chỉ được bật trong phạm vi rủi ro mà tổ chức chấp nhận.
- [ ] Scope nhạy cảm cần quy trình admin approval rõ ràng.
- [ ] Delegated permissions và application permissions được đánh giá riêng.
- [ ] Quyền cấp trước được giới hạn theo client, tenant, resource và scope cần thiết.
- [ ] Người phê duyệt có vai trò phù hợp và quyền quản trị tối thiểu.
- [ ] Grant được ghi nhận, kiểm toán và rà soát định kỳ.
- [ ] Client xử lý trường hợp consent bị từ chối, cần admin approval hoặc chỉ được cấp một phần scope.
- [ ] Resource server vẫn xác minh token và kiểm tra quyền trên từng tài nguyên.
- [ ] Có quy trình thu hồi grant, refresh token và phiên khi ứng dụng hoặc người dùng không còn cần quyền.

Consent cho biết ai đã cho phép ứng dụng yêu cầu một tập quyền trong một bối cảnh nhất định. Chính sách tổ chức xác định ai có thẩm quyền cấp quyền và ứng dụng nào được phép hoạt động. Quyền cấp trước giúp giảm tương tác lặp lại, nhưng chỉ an toàn khi được giới hạn, theo dõi và thu hồi đúng cách. Cuối cùng, resource server vẫn phải xác minh token và quyết định hành động cụ thể trên tài nguyên.
