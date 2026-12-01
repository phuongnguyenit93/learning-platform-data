# Kiểm thử và giới hạn ảnh hưởng của tính năng mới

Một tính năng IAM mới có thể làm thay đổi cách người dùng đăng nhập, quyền xuất hiện trong token, khả năng quản trị hoặc thời điểm tài khoản bị thu hồi. Trong Keycloak, ảnh hưởng còn có thể lan qua nhiều ứng dụng OIDC/SAML, nhà cung cấp danh tính, realm và tenant. Vì vậy, việc server khởi động thành công và một tài khoản đăng nhập được chỉ là những bằng chứng ban đầu.

Trong chương **Tính năng nâng cao** của module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK`, bài này trình bày cách biến một thay đổi thành thử nghiệm có phạm vi, kiểm chứng các ranh giới bảo mật và mở rộng sử dụng dựa trên bằng chứng. Phương pháp áp dụng cho nền tảng IAM chung, không phụ thuộc ngôn ngữ hay framework của ứng dụng tích hợp.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Xác định phạm vi thực tế của một thay đổi trước khi bật tính năng.
- Thiết kế bộ ca kiểm thử gồm hành vi hợp lệ, hành vi phải bị từ chối và các tình huống gián đoạn.
- Chọn mức cô lập phù hợp với ảnh hưởng đến realm, client, dữ liệu và hạ tầng dùng chung.
- Đặt điều kiện dừng và điều kiện mở rộng thử nghiệm có thể đo được.
- Phân biệt hoàn nguyên cấu hình, hoàn nguyên phần mềm và khôi phục dữ liệu.

Bạn cần hiểu realm, client, user, role, group, authentication flow, phiên và token. Nên có môi trường thử nghiệm với tài khoản, email và ứng dụng mẫu do nhóm kiểm thử kiểm soát.

## 2. Bắt đầu từ hợp đồng thay đổi

Đừng mô tả thử nghiệm chỉ bằng câu “bật tính năng X”. Hãy viết rõ thay đổi quan sát được, ai được áp dụng và điều gì phải giữ nguyên.

Ví dụ, một nhóm muốn thử chính sách yêu cầu xác thực mạnh hơn khi vào chức năng xuất báo cáo tài chính. Hợp đồng có thể là:

| Thành phần | Nội dung cần xác định |
| --- | --- |
| Mục tiêu | Người có quyền xuất báo cáo phải hoàn thành mức xác thực được yêu cầu trước khi dùng chức năng |
| Nhóm thử | Một client thử nghiệm và một tập tài khoản nội bộ đã đăng ký |
| Phạm vi dữ liệu | Dữ liệu giả, không kết nối tác vụ xuất dữ liệu thật |
| Hành vi cần giữ | Client khác tiếp tục dùng chính sách hiện hành |
| Trường hợp bị từ chối | Thiếu quyền nghiệp vụ, thiếu mức xác thực, sai tenant hoặc token sai đối tượng |
| Điều kiện dừng | Có bằng chứng bỏ qua xác thực hoặc truy cập chéo tenant |
| Cách kết thúc | Gỡ áp dụng ở client thử và xác minh lại hành vi nền |

Hợp đồng này tách hai câu hỏi: người dùng đã xác thực đủ mạnh chưa, và người đó có quyền thực hiện nghiệp vụ không. Một tính năng tăng độ mạnh xác thực không tự cấp quyền xem báo cáo.

Đối với tính năng khác, thay hợp đồng tương ứng: Workflows cần giới hạn tác động quản trị; token exchange cần xác định subject và audience; tính năng organization cần kiểm chứng membership và ranh giới tenant. Cách đặt câu hỏi giữ nguyên, còn bộ ca kiểm thử thay đổi theo bề mặt tác động.

## 3. Đọc trạng thái hỗ trợ và cố định phiên bản

Keycloak phân loại tính năng theo trạng thái hỗ trợ và có thể cung cấp nhiều phiên bản cho cùng một feature. Nếu chỉ dùng tên feature không kèm phiên bản, phiên bản được chọn có thể thay đổi khi nâng cấp. Tài liệu cũng phân biệt tính năng được bật mặc định, tính năng cần bật và nhóm preview. Đối chiếu [hướng dẫn bật và tắt tính năng](https://www.keycloak.org/server/features) cho đúng bản triển khai.

Trong hồ sơ thử nghiệm, ghi riêng:

- Phiên bản Keycloak và định danh image hoặc gói cài đặt.
- Tên feature, phiên bản feature và trạng thái hỗ trợ ở bản đó.
- Các tùy chọn build, tùy chọn runtime và cấu hình realm/client có liên quan.
- Phiên bản theme, provider hoặc công cụ tích hợp nếu có sử dụng.
- Những mục migration ảnh hưởng đến trường dữ liệu, token, phiên hoặc cơ chế quản trị.

Một feature được hỗ trợ vẫn cần kiểm thử trong kiến trúc của bạn. Một feature preview chạy thành công trong lab chưa trở thành bằng chứng về mức hỗ trợ production.

Khi dùng cơ chế danh sách feature, cấu trúc khai báo có thể biểu diễn như sau; các giá trị trong dấu `<...>` phải được thay bằng tên và phiên bản tồn tại trong bản đang dùng:

```text
bin/kc.[sh|bat] build --features="<feature-name>:<version>"
```

Không bật cả nhóm `preview` chỉ để thử một khả năng cụ thể. Một thay đổi có nhiều feature mới cùng lúc làm tăng số nguyên nhân có thể gây lỗi và khiến phép so sánh mất ý nghĩa. Với tính năng đã bật mặc định, việc thử nghiệm có thể nằm ở cấu hình áp dụng cho client hoặc realm, không nhất thiết là thêm một cờ build.

## 4. Lập bản đồ ảnh hưởng trước khi chọn cách cô lập

Phạm vi ảnh hưởng là tập các danh tính, ứng dụng, dữ liệu và tài nguyên có thể bị thay đổi hoặc gián đoạn. Nó không chỉ là phần trăm request được gửi vào một node mới.

| Lớp | Ví dụ thay đổi | Đối tượng có thể bị ảnh hưởng |
| --- | --- | --- |
| Một client | Mapper, scope, flow override được hỗ trợ | Người dùng và API của client đó |
| Một realm | Chính sách phiên, luồng đăng nhập mặc định | Nhiều client trong realm |
| Dữ liệu IAM | Role, membership, credential, workflow state | Tài khoản và các hệ thống đồng bộ |
| Build/server | Feature, provider, cấu hình nền tảng | Các realm chạy trên deployment |
| Hạ tầng dùng chung | Database, cache, proxy, email, IdP | Cả nhóm thử và nhóm không thử |
| Ứng dụng tiêu thụ | Kiểm tra claim, xử lý callback, đăng xuất | Người dùng ở phía ứng dụng và API |

Đối với mỗi lớp, ghi cả tác động bảo mật và tác động sẵn sàng. Ví dụ, một workflow chỉ chọn 20 user vẫn có thể gửi email thật, gọi dịch vụ bên ngoài hoặc làm tăng tải lên database chung. Tập user nhỏ không đồng nghĩa tác động hạ tầng nhỏ.

```mermaid
flowchart TD
    A[Thay đổi dự kiến] --> B[Xác định cấu hình và dữ liệu bị chạm]
    B --> C[Chọn mức cô lập]
    C --> D[Kiểm thử hợp lệ và từ chối]
    D --> E[Diễn tập gián đoạn và khôi phục]
    E --> F[Áp dụng cho nhóm thử]
    F --> G{Đạt tiêu chí?}
    G -->|Có| H[Mở rộng từng phạm vi]
    G -->|Không| I[Dừng và khôi phục theo kế hoạch]
```

## 5. Các mức cô lập và giới hạn của từng mức

### 5.1. Client thử trong cùng realm

Cách này hữu ích khi bản đang dùng cho phép áp dụng thay đổi riêng cho một client, chẳng hạn một mapper hoặc cấu hình flow tương ứng. Nó giữ được nhiều điều kiện thực tế: cùng issuer, cùng người dùng và cùng hạ tầng.

Nhưng phạm vi riêng phải được chứng minh. Nếu bạn sửa một client scope dùng chung hoặc đổi flow mặc định của realm, client khác cũng có thể thay đổi. Trước khi thử, kiểm kê các tham chiếu đến tài nguyên cấu hình sẽ sửa. Khi phù hợp, dùng bản sao cấu hình chỉ gắn với client thử, rồi xác minh binding cuối cùng.

### 5.2. Realm thử trên cùng deployment

Realm riêng giúp tách phần lớn cấu hình và dữ liệu IAM của bài thử. Tuy nhiên, nó vẫn chia sẻ tài nguyên server và có thể chia sẻ database, proxy hoặc dịch vụ email với các realm khác.

Realm mới cũng có issuer khác và không tái hiện nguyên vẹn phiên, credential hoặc lịch sử của realm hiện hành. Một ứng dụng đã trỏ sang realm thử đăng nhập thành công chưa chứng minh mọi client cũ sẽ tương thích sau khi đổi chính sách ở realm thật.

### 5.3. Deployment thử với dữ liệu và tích hợp riêng

Với thay đổi feature cấp server, provider, schema hoặc cách lưu trạng thái, môi trường riêng thường cho phép kiểm chứng và khôi phục rõ ràng hơn. Chuẩn bị database, cache, email và kết nối IdP thử riêng khi những thành phần đó nằm trong phạm vi rủi ro.

Không nối bản thử vào database production rồi gọi đó là môi trường cô lập. Hai deployment trỏ vào cùng dữ liệu vẫn có thể tác động lẫn nhau; phiên bản hoặc cấu hình không tương thích còn có thể gây hỏng hoạt động chung.

### 5.4. Nhóm thử trong production

Chỉ chuyển đến bước này sau khi các đường hoạt động, từ chối và khôi phục đã có bằng chứng ở môi trường phù hợp. Nhóm thử phải có quy tắc lựa chọn cụ thể: client, nhóm người dùng, tenant hoặc tổ chức nào được áp dụng, ai có thể thay đổi membership và cách rời nhóm thử.

Không giả định mỗi feature đều hỗ trợ rollout theo user hoặc theo client. Một feature cấp build không trở thành cờ theo người dùng chỉ vì bạn tạo group tên `pilot`.

## 6. Xây bộ dữ liệu và baseline có ý nghĩa

Baseline là trạng thái so sánh trước thay đổi. Hãy lưu hành vi, cấu hình và chỉ số có liên quan thay vì chỉ chụp một màn hình đăng nhập thành công.

Chuẩn bị các tài khoản đại diện:

| Tài khoản | Mục đích |
| --- | --- |
| User thường, có quyền nghiệp vụ | Kiểm chứng đường hoạt động hợp lệ |
| User thường, thiếu quyền nghiệp vụ | Kiểm chứng tính năng mới không làm tăng quyền |
| User chưa đăng ký yếu tố bổ sung | Kiểm chứng onboarding và đường từ chối |
| User thuộc tenant khác | Kiểm chứng cô lập dữ liệu |
| User bị vô hiệu hóa hoặc bị thu hồi quyền | Kiểm chứng phiên và token cũ |
| User liên kết từ IdP thử | Kiểm chứng broker, mapping và liên kết tài khoản |
| Quản trị viên được ủy quyền hạn chế | Kiểm chứng quyền quản trị theo phạm vi |
| Service account thử nếu tính năng có liên quan | Kiểm chứng đường máy với máy |

Tách danh tính quản trị môi trường khỏi các danh tính dùng để chứng minh quyền tối thiểu. Nếu mọi ca kiểm thử chạy bằng realm administrator, bạn có thể bỏ sót lỗi phân quyền dành cho người dùng thông thường.

Ghi baseline của những hành trình thật: đăng nhập mới, dùng lại SSO, refresh, đăng xuất, khôi phục credential và truy cập tài nguyên sau đăng nhập. Dùng tài khoản và dữ liệu giả giúp lặp lại phép thử mà không gửi thông báo hoặc thay đổi quyền của người dùng thật.

## 7. Ma trận kiểm thử: bằng chứng hợp lệ phải đi cùng bằng chứng từ chối

### 7.1. Giao thức và ứng dụng

Không cần chạy mọi giao thức cho mọi feature. Chọn những đường mà thay đổi có thể ảnh hưởng, đồng thời giữ các ca hồi quy quan trọng của client dùng chung realm.

| Bề mặt | Ca hợp lệ | Ca phải bị từ chối hoặc được xử lý rõ |
| --- | --- | --- |
| OIDC Authorization Code | Callback đúng, PKCE đúng theo chính sách | Redirect URI ngoài danh sách, code sai hoặc dùng lại, PKCE sai khi bắt buộc |
| Kiểm tra token tại API | Chữ ký, issuer, audience và thời hạn phù hợp | Token sai issuer/audience, hết hạn hoặc chữ ký không hợp lệ |
| Phiên và refresh | Refresh hợp lệ trong điều kiện được cho phép | Token không hợp lệ, client sai hoặc phiên đã mất hiệu lực theo chính sách |
| SAML | Assertion đến đúng SP, danh tính và mức xác thực phù hợp | Chữ ký hoặc audience không phù hợp, assertion ngoài thời hạn, replay theo cơ chế SP |
| Liên kết IdP | Người dùng được mapping đúng và liên kết theo chính sách | Tài khoản khác tự nhận cùng email để chiếm liên kết |
| MFA và khôi phục | Hoàn thành thử thách, đăng ký và phục hồi đúng quy trình | Bỏ qua thử thách bằng một đường đăng nhập hoặc khôi phục khác |
| Quản trị | Người có quyền sửa đúng tài nguyên | Quản trị viên hạn chế sửa user/client ngoài phạm vi |
| Tenant | User truy cập tài nguyên của tenant được cấp | User thay claim hoặc tham số tenant để đọc dữ liệu bên khác |

Trong các ca OIDC, ứng dụng phải xử lý các bảo vệ của luồng đăng nhập theo thư viện và chính sách đang dùng; Keycloak không thay ứng dụng kiểm chứng callback của chính ứng dụng đó. Trong các ca SAML, cần kiểm tra cả phía SP vì quyết định chấp nhận assertion nằm ở bên tiêu thụ.

Chỉ giải mã JWT để nhìn claim chưa phải kiểm tra token hợp lệ. Bằng chứng cần đi qua bộ xác minh thực sự của API hoặc ứng dụng và ghi kết quả cho phép/từ chối tài nguyên.

### 7.2. Quyền và dữ liệu

Nếu feature làm thay đổi role, group, scope, claim hoặc membership, kiểm tra cả trước và sau thay đổi. Một token có claim mới đúng định dạng vẫn có thể chứa quyền vượt yêu cầu.

Tập trung vào các bất biến bảo mật:

- Tài khoản thường không nhận quyền quản trị do cấu hình thử.
- Dữ liệu do người dùng tự sửa không trở thành bằng chứng phê duyệt để cấp đặc quyền.
- Token dành cho một tài nguyên không được tự động chấp nhận ở tài nguyên khác.
- User hoặc quản trị viên của tenant A không được đọc, ghi hay cấp quyền trong tenant B.
- Tài khoản bị xử lý vòng đời không tự khôi phục quyền qua một nguồn đồng bộ khác ngoài dự kiến.

### 7.3. Tình huống gián đoạn

Tính năng mới phải có hành vi giải thích được khi thành phần phụ thuộc gặp lỗi. Trong môi trường thử phù hợp, mô phỏng IdP chậm, email lỗi, mất một node hoặc restart giữa các bước có trạng thái.

Mục tiêu không phải ép mọi request thành công. Mục tiêu là không tạo quyền ngoài ý muốn, không mất dấu thay đổi và có thể khôi phục theo quy trình. Ví dụ, một tác vụ quản trị được gửi lại sau timeout không được tự tạo thêm nhiều grant độc lập nếu nghiệp vụ chỉ cho phép một grant.

## 8. Ví dụ kiểm tra tự động ở mức tối thiểu

Đoạn lệnh sau dùng shell tương thích POSIX với `curl` và `jq`, chạy từ máy kiểm thử có thể truy cập môi trường lab. Nó xác nhận discovery trả về đúng issuer và có các endpoint cần thiết:

```bash
EXPECTED_ISSUER='https://login-test.example.com/realms/feature-lab'

curl --fail --silent --show-error \
  "${EXPECTED_ISSUER}/.well-known/openid-configuration" |
  jq --exit-status --arg issuer "$EXPECTED_ISSUER" '
    (.issuer == $issuer) and
    (.authorization_endpoint | type == "string") and
    (.token_endpoint | type == "string") and
    (.jwks_uri | type == "string")
  '
```

Đây là kiểm tra kết nối và metadata, chưa kiểm chứng người dùng đăng nhập hoặc quyền truy cập. Với hành trình tương tác, dùng trình duyệt hoặc công cụ kiểm thử phù hợp để thực hiện đúng Authorization Code flow và quan sát kết quả tại ứng dụng.

Một ca kiểm thử có giá trị nên có cấu trúc như sau:

```text
Tiền điều kiện:
  user_pilot có quyền export-report ở tenant A
  user_pilot chưa hoàn thành mức xác thực cần cho thao tác này

Hành động:
  đăng nhập qua client thử
  yêu cầu xuất báo cáo của tenant A

Kiểm chứng:
  chưa hoàn thành thử thách -> không tạo báo cáo
  hoàn thành thử thách phù hợp -> tạo được báo cáo của tenant A
  thay tài nguyên sang tenant B -> bị từ chối

Bằng chứng:
  định danh ca thử, cấu hình áp dụng, kết quả phía ứng dụng/API
  sự kiện và timestamp liên quan đã loại bỏ dữ liệu nhạy cảm
```

Ca thử này có tác dụng vì nó chứng minh cả yêu cầu xác thực và ranh giới quyền nghiệp vụ. Nếu chỉ xác nhận một màn hình MFA xuất hiện, bạn có thể bỏ sót API vẫn chấp nhận yêu cầu bỏ qua màn hình đó.

## 9. Dùng health, metrics và hành trình tổng hợp đúng mục đích

Health giúp quyết định instance đã khởi động và sẵn sàng nhận request. Các endpoint như `/health/started`, `/health/live` và `/health/ready` có vai trò khác nhau; readiness đạt không chứng minh một luồng xác thực hay phân quyền mới hoạt động đúng. Xem [health checks chính thức](https://www.keycloak.org/observability/health).

Metrics cung cấp số liệu vận hành để so sánh trước và sau thay đổi. Keycloak hỗ trợ endpoint `/metrics`; histogram cần được cấu hình phù hợp nếu bạn muốn quan sát phân bố độ trễ. Xem [hướng dẫn cấu hình metrics](https://www.keycloak.org/observability/configuration-metrics).

Theo dõi ba nhóm bằng chứng:

| Nhóm | Ví dụ | Câu hỏi trả lời |
| --- | --- | --- |
| Sẵn sàng hạ tầng | Startup, readiness, kết nối phụ thuộc | Instance có thể phục vụ không? |
| Hành trình IAM | Đăng nhập, refresh, broker, đăng xuất | Người dùng có hoàn thành được công việc không? |
| Bất biến bảo mật | Ca từ chối, scope, tenant, quyền quản trị | Tính năng có làm yếu ranh giới kiểm soát không? |

Phân biệt lỗi dự kiến với hồi quy. Các ca cố tình dùng token sai tạo ra lỗi xác thực là kết quả đúng, không nên bị tính như người dùng hợp lệ đăng nhập thất bại. Ngược lại, tỷ lệ lỗi tổng thấp có thể che giấu việc một client ít lưu lượng bị hỏng hoàn toàn.

So sánh theo client, kiểu hành trình và nhóm thử khi dữ liệu cho phép. Tránh thêm user ID hoặc dữ liệu nhạy cảm làm nhãn metrics; số lượng nhãn quá lớn cũng làm hệ thống quan sát khó vận hành. Nhật ký thử nghiệm không cần lưu nguyên access token, refresh token, client secret hoặc mã khôi phục.

## 10. Đặt điều kiện dừng trước khi mở rộng

Một nhóm thử nhỏ cần đủ thời gian và đủ loại hành vi, không chỉ đủ số request. Nếu tính năng ảnh hưởng refresh hoặc bước chờ nhiều ngày, khoảng quan sát vài phút không thể chứng minh toàn bộ vòng đời.

Bảng sau là ví dụ cách đặt tiêu chí, không phải ngưỡng mặc định của Keycloak:

| Tiêu chí | Ví dụ điều kiện dừng |
| --- | --- |
| Phân quyền | Bất kỳ ca nào cho phép truy cập trái phép đã được xác nhận |
| Cô lập tenant | Bất kỳ kết quả đọc/ghi chéo tenant ngoài chính sách |
| Đăng nhập hợp lệ | Tỷ lệ lỗi kỹ thuật cao hơn baseline 0,5 điểm phần trăm qua hai cửa sổ 15 phút có đủ mẫu |
| Độ trễ | p95 của cùng hành trình vượt ngân sách đã thống nhất |
| Tính toàn vẹn dữ liệu | Cấp trùng quyền, mất membership hoặc trạng thái không đối soát được |
| Khôi phục | Không thể gỡ áp dụng hoặc phục hồi trong thời gian đã cam kết |

Ghi rõ mẫu số của tỷ lệ lỗi, độ dài cửa sổ và mức mẫu tối thiểu. “Tăng 0,5 điểm phần trăm” khác với “tăng 0,5% tương đối”. Với client ít lưu lượng, nên kết hợp thử tổng hợp lặp lại và quan sát lâu hơn thay vì kết luận từ vài request.

Lỗi bảo mật đã được xác nhận là điều kiện dừng độc lập với chỉ số sẵn sàng. Không tiếp tục mở rộng chỉ vì server vẫn xanh hoặc tỷ lệ đăng nhập trung bình không đổi.

Khi qua một đợt, mở rộng một chiều tại một thời điểm: thêm client, thêm nhóm người dùng hoặc thêm tenant. Mỗi lần mở rộng phải giữ được khả năng so sánh và xác định nhóm chịu tác động.

## 11. Không dùng canary để bỏ qua kiểm tra tương thích cluster

Đưa một pod mới vào cùng cluster rồi gửi ít request cho nó không bảo đảm thay đổi được cô lập. Các node có thể chia sẻ dữ liệu, cache và trạng thái phiên; request tiếp theo của cùng người dùng cũng có thể đi đến node khác.

Keycloak có cơ chế kiểm tra tương thích cập nhật để xác định một thay đổi có thể dùng rolling update hay cần recreate. Kết quả phải được tạo với đầy đủ cấu hình cũ và đối chiếu bằng phiên bản/cấu hình mới. Xem [update compatibility](https://www.keycloak.org/server/update-compatibility).

Ở những bản hỗ trợ các lệnh này, quy trình khái quát là:

```text
# Chạy bằng phiên bản và cấu hình của deployment hiện tại
bin/kc.[sh|bat] update-compatibility metadata --file=<metadata-file>

# Chạy bằng phiên bản và cấu hình đích, đọc metadata đã lưu
bin/kc.[sh|bat] update-compatibility check --file=<metadata-file>
```

Các dấu `<...>` là chỗ thay giá trị; cần áp dụng cách truyền đầy đủ cấu hình và tùy chọn optimized theo tài liệu của bản sử dụng. Đừng xem một kết quả tương thích cập nhật là chứng nhận chức năng hoặc bảo mật: nó trả lời câu hỏi chiến lược cập nhật, còn bộ ca kiểm thử vẫn phải chạy.

Nếu thay đổi không được hỗ trợ trong rolling update, hãy chọn cửa sổ gián đoạn hoặc môi trường riêng với phương án chuyển đổi được thiết kế. Hai cụm dùng chung database không tự tạo thành mô hình blue/green an toàn, nhất là khi schema hoặc trạng thái lưu trữ thay đổi.

## 12. Lập kế hoạch hoàn nguyên theo loại thay đổi

### 12.1. Hoàn nguyên cấu hình áp dụng

Ví dụ, gỡ binding thử khỏi client hoặc trả mapper về bản cấu hình đã lưu. Phải chỉ ra những tài nguyên đã được sửa và kiểm tra hành vi nền sau hoàn nguyên.

Thao tác này không tự xóa credential đã đăng ký, thu hồi role mà workflow đã cấp, lấy lại email đã gửi hoặc làm biến mất token đang tồn tại. Cần kế hoạch xử lý các tác động đã phát sinh.

### 12.2. Hoàn nguyên image hoặc gói cài đặt

Chỉ dùng khi phiên bản cũ còn tương thích với dữ liệu và các thành phần liên quan. Giữ image cũ là cần thiết nhưng chưa đủ. Trước khi khởi động bản cũ, kiểm tra có migration hoặc trạng thái mới nào đã được ghi hay không.

### 12.3. Khôi phục dữ liệu

Khi nâng cấp đã thay schema, không suy ra rằng chạy lại binary cũ sẽ hoạt động. Hướng dẫn nâng cấp Keycloak 26.8.1 nêu cơ sở dữ liệu sau nâng cấp có thể không tương thích với server cũ và cần phục hồi bản sao dữ liệu khi quay về bản trước. Xem [Upgrading Guide](https://www.keycloak.org/docs/26.8.1/upgrading/#_upgrading).

Đặt rõ RPO và RTO: có thể mất bao nhiêu thay đổi sau thời điểm backup, và mất bao lâu để dịch vụ hoạt động lại. Việc phục hồi database còn có thể làm đảo ngược thay đổi mật khẩu, khóa tài khoản hoặc thu hồi quyền mới xảy ra. Cần đối soát các sự kiện bảo mật phát sinh trong khoảng đó.

### 12.4. Export realm không thay thế backup đầy đủ

Export hữu ích cho cấu hình và việc dựng môi trường, nhưng có giới hạn về tính nhất quán và loại dữ liệu được mang theo. Tài liệu chính thức lưu ý export không chứa đầy đủ phiên, trạng thái workflow và các dữ liệu vận hành khác. Xem [Importing and exporting realms](https://www.keycloak.org/server/importExport).

Vì vậy, diễn tập phục hồi cần dùng đúng cơ chế backup của database và những thành phần có trạng thái trong kiến trúc. Đừng chờ đến lúc rollback mới phát hiện bản export chỉ đủ dựng một phần realm.

## 13. Ví dụ kế hoạch triển khai có thể đánh giá được

Giả sử thử chính sách xác thực mạnh hơn cho thao tác xuất báo cáo của một client. Một kế hoạch đầy đủ có thể đi qua các mốc sau:

| Mốc | Phạm vi | Bằng chứng để đi tiếp |
| --- | --- | --- |
| Lab | Realm, client và dữ liệu giả | Đường hợp lệ và toàn bộ ca từ chối đã chọn đạt |
| Tích hợp | Ứng dụng/API dùng cùng thư viện và cấu hình tương ứng môi trường thật | Callback, token, session và kiểm tra quyền hoạt động đúng |
| Gián đoạn | IdP thử chậm, node restart hoặc phụ thuộc lỗi theo phạm vi | Không mở đường bỏ qua; kết quả có thể đối soát |
| Hoàn nguyên | Gỡ cấu hình thử và kiểm tra dữ liệu phát sinh | Khôi phục hành vi nền trong thời gian dự kiến |
| Nhóm nội bộ | Client/nhóm được chọn cụ thể | Đủ mẫu hành trình và không chạm điều kiện dừng |
| Mở rộng | Tăng một phạm vi mỗi đợt | Bằng chứng mới được đánh giá trước đợt kế tiếp |

Một hồ sơ kết quả nên ghi được cấu hình nào đã chạy, tài khoản thuộc nhóm nào, ca kiểm thử nào đạt hoặc không đạt và vấn đề nào còn mở. Tránh kết luận “tất cả ổn” khi chưa kiểm tra refresh, đường khôi phục hoặc người dùng liên kết IdP mà các nhóm đó nằm trong phạm vi thay đổi.

## 14. Câu hỏi tự đánh giá

Trước khi bật tính năng mới rộng hơn, hãy trả lời:

1. Thay đổi ở cấp client, realm, server hay hạ tầng, và mức cô lập hiện tại có phù hợp không?
2. Có bằng chứng nào cho thấy người thiếu quyền vẫn bị từ chối sau thay đổi?
3. Các đường đăng nhập, khôi phục hoặc liên kết khác có thể bỏ qua chính sách mới không?
4. Ai có thể đưa một danh tính vào nhóm thử hoặc sửa dữ liệu điều kiện?
5. Điều kiện dừng có kiểm tra được bằng dữ liệu, bao gồm cả ranh giới tenant không?
6. Cách hoàn nguyên có xử lý token, phiên, credential, quyền và dữ liệu đã phát sinh không?

Thử nghiệm có kiểm soát giúp biến một tính năng mới thành khả năng có thể vận hành: biết nó áp dụng cho ai, chứng minh điều gì được phép và bị cấm, nhận ra lúc cần dừng, và khôi phục được khi kết quả không đạt yêu cầu.
