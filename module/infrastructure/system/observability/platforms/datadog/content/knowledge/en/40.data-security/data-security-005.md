# SSO, service account và vòng đời quyền truy cập

## 1. Mục tiêu của bài học

Quyền truy cập Datadog thay đổi khi một kỹ sư gia nhập nhóm, chuyển nhiệm vụ, tham gia ứng cứu hoặc rời tổ chức. Automation cũng có vòng đời riêng: được tạo, cấp quyền, thay credential, chuyển người phụ trách và ngừng sử dụng. Thiết kế tốt phải xử lý được các thay đổi đó trong khi nhóm vẫn quan sát được metrics, logs, traces, dashboard và cảnh báo cần cho vận hành.

Bài thuộc chương **Bảo mật dữ liệu**, hướng dẫn kết nối ba phần:

- **SSO**: người dùng xác thực qua hệ thống danh tính.
- **Provisioning và phân quyền**: tài khoản, role và membership được tạo hoặc cập nhật như thế nào.
- **Service account và credential**: automation dùng danh tính nào, ai chịu trách nhiệm và thu hồi bằng cách nào.

Sau bài học, bạn cần mô tả được quy trình gia nhập, chuyển nhiệm vụ và rời tổ chức; chọn danh tính phù hợp cho một automation; lập kế hoạch thay credential và kiểm chứng quyền hiệu lực. Một lần đăng nhập thành công hoặc một job chạy thành công chỉ là một bằng chứng trong quy trình đó.

Tên người, nhóm, automation và thời điểm trong bài là **ví dụ giả lập**. Tính năng được đối chiếu với tài liệu Datadog ngày 29/11/2026; hãy kiểm tra site, plan và giao diện thực tế trước khi triển khai.

## 2. Tách xác thực, vòng đời tài khoản và quyền hiệu lực

Ba câu hỏi sau cần câu trả lời riêng:

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Xác thực | Danh tính này có đăng nhập được bằng phương thức được cho phép không? | SAML qua IdP, phương thức dự phòng được quản lý |
| Vòng đời tài khoản | Ai tạo, cập nhật hoặc vô hiệu hóa tài khoản Datadog? | SCIM, quy trình quản trị đã chọn |
| Phân quyền | Sau khi xác thực, danh tính được thao tác và xem dữ liệu nào? | Role, quyền tài nguyên, giới hạn telemetry |

IdP là **Identity Provider**, nơi tổ chức quản lý danh tính. Trong luồng SAML, Datadog là Service Provider nhận thông tin xác thực. Datadog hỗ trợ SAML để người dùng đăng nhập bằng danh tính do IdP của tổ chức quản lý. [Single Sign On With SAML](https://docs.datadoghq.com/account_management/saml/)

Một mô hình cần ghi rõ:

```mermaid
flowchart LR
    A["Nguồn thông tin nhân sự và nhiệm vụ"] --> B["IdP: tài khoản và nhóm"]
    B --> C["SAML: xác thực đăng nhập"]
    B --> D["SCIM hoặc quy trình provisioning đã chọn"]
    C --> E["Người dùng trong Datadog"]
    D --> E
    E --> F["Role, membership, tài nguyên và dữ liệu"]
    G["Service account của automation"] --> H["Credential và scope"]
    H --> F
```

Sơ đồ là mô hình quản lý của bài học, không diễn tả đầy đủ mọi sự kiện hoặc thứ tự xử lý nội bộ của Datadog.

Một yêu cầu “tắt quyền của nhân viên A” chưa đủ cụ thể. Cần biết có phải chặn đăng nhập mới, vô hiệu hóa tài khoản Datadog, thu hồi credential cá nhân, chuyển ownership automation hay tất cả các việc đó. Người thực hiện cần có tiêu chí xác nhận cho từng phần.

## 3. Thiết lập SAML theo đúng organization và IdP

Tài liệu Datadog yêu cầu có IdP và quyền quản trị phù hợp. Luồng cấu hình dùng metadata Service Provider của Datadog cho IdP, sau đó vào **Organization Settings > Login Methods**, cấu hình SAML và tải IdP metadata lên. Khi SAML chưa có sẵn, cần đối chiếu hướng dẫn bật tính năng theo site. [Configuring Single Sign-On With SAML](https://docs.datadoghq.com/account_management/saml/configuration/)

Trước thay đổi, chuẩn bị một bảng cấu hình:

| Thông tin | Điều cần xác nhận |
| --- | --- |
| Datadog organization và site | Đúng nơi người dùng cần truy cập |
| IdP application | Đúng ứng dụng đại diện cho organization này |
| Metadata hai phía | Đúng nguồn và phiên bản đang sử dụng |
| Danh tính người dùng | Thuộc tính nào khớp tài khoản Datadog |
| Role và team mapping | Ai quản lý và có nguồn đồng bộ khác không |
| Người kiểm tra | Có tài khoản đại diện cho các nhóm cần hỗ trợ |
| Đường phục hồi | Ai xử lý nếu đăng nhập hoặc mapping bị lỗi |

Datadog có luồng đăng nhập bắt đầu từ Datadog và luồng bắt đầu từ portal của IdP. Assertions phải được ký; các thuộc tính danh tính cần phù hợp với cấu hình của IdP và Datadog. [Luồng đăng nhập và assertions](https://docs.datadoghq.com/account_management/saml/)

Trong thực hành, kiểm tra ít nhất một luồng sẽ được người dùng sử dụng hằng ngày. Nếu tổ chức hỗ trợ cả hai luồng, kiểm tra riêng cả hai. Không dùng việc một quản trị viên đang có phiên hoạt động để chứng minh một người dùng mới đăng nhập được.

Không sao chép nguyên assertion thật vào ticket công khai hoặc bài học. Khi cần chẩn đoán, ghi phần tên thuộc tính và kết quả khớp đã được xử lý theo quy định của tổ chức; assertion có thể chứa thông tin danh tính hoặc dữ liệu phục vụ xác thực.

## 4. Phương thức đăng nhập, ngoại lệ và truy cập dự phòng

Login Methods cho phép quản lý các phương thức như username/password, Google và SAML. Có thể đặt mặc định theo organization và override theo người dùng; không thể tắt mọi phương thức mặc định. Thiết lập MFA cho đăng nhập email/password được quản lý riêng với lựa chọn phương thức mặc định. [Configuring Login Methods](https://docs.datadoghq.com/account_management/login_methods/)

Khi yêu cầu dùng SSO, cần kiểm tra cả cấu hình mặc định lẫn ngoại lệ. Một tài khoản có override có thể có đường đăng nhập khác với người dùng thông thường.

Mẫu sổ ngoại lệ tự soạn:

```text
Danh tính: emergency-observability-admin
Mục đích: Khôi phục truy cập khi IdP gặp sự cố.
Phương thức được phép: Theo cấu hình được tổ chức phê duyệt.
Người chịu trách nhiệm: Nhóm nền tảng.
Nơi quản lý credential: Hệ thống quản lý secret của tổ chức.
Quy trình sử dụng: Ghi nhận lý do, người thực hiện và thời gian.
Lần kiểm tra gần nhất: Chưa điền trong ví dụ.
Mốc rà soát: Theo quy trình nội bộ.
```

Đây là mẫu thiết kế, không phải yêu cầu tạo một tài khoản dùng chung trên môi trường thật. Nếu tổ chức có cơ chế dự phòng khác, ghi và kiểm tra cơ chế đó.

Hai mục tiêu cần được cân bằng trong kế hoạch thay đổi:

- Người dùng bình thường đi qua phương thức được quản lý tập trung.
- Nhóm có trách nhiệm vẫn có đường phục hồi đã được kiểm tra khi cấu hình danh tính gặp lỗi.

Một ngoại lệ không có chủ sở hữu hoặc không còn mục đích sử dụng dễ tồn tại lâu hơn nhu cầu ban đầu. Khi rà soát, cần biết vì sao ngoại lệ còn cần, ai được sử dụng và đã kiểm chứng lần cuối khi nào.

## 5. Mapping SAML: kiểm tra thuộc tính thực sự được gửi

Datadog có thể map thuộc tính SAML sang role và team; cặp key-value phân biệt chữ hoa, chữ thường. Role mapping được áp dụng khi đăng nhập; mất thuộc tính sẽ làm mất role tương ứng trừ khi mapping khác vẫn cấp. Khi bật role mapping mà người dùng không khớp mapping nào, họ có thể mất các role và không đăng nhập được bằng SAML vào organization. Team mapping không quyết định việc đăng nhập theo cùng cách đó. [SAML Group Mapping](https://docs.datadoghq.com/account_management/saml/mapping/)

Ví dụ mapping giả lập:

| Thuộc tính IdP quan sát được | Giá trị | Kết quả dự kiến |
| --- | --- | --- |
| `dd_access` | `checkout-observer` | Role quan sát checkout |
| `dd_access` | `checkout-maintainer` | Role vận hành checkout được giao |
| `dd_team` | `checkout` | Team checkout |

Tên key trong ví dụ là do bài học đặt. Không giả định IdP thật gửi cùng tên hoặc cùng kiểu giá trị. Một IdP có thể gửi object ID, một IdP khác gửi nhãn nhóm; cần xem dữ liệu thực tế được phép kiểm tra.

Tình huống cần làm rõ:

```text
Nhóm trong giao diện IdP: Checkout-Maintainer
Giá trị thực sự trong assertion: group-object-8421
Mapping dự kiến đang dùng: Checkout-Maintainer

Câu hỏi:
Mapping có đang so với nhãn hiển thị thay vì giá trị được gửi không?
```

Trước bật mapping cho diện rộng, kiểm tra:

1. Một tài khoản chỉ có nhóm quan sát.
2. Một tài khoản có nhóm vận hành.
3. Một tài khoản không khớp nhóm được cấp.
4. Một tài khoản ở nhiều nhóm liên quan.
5. Một tài khoản vừa được chuyển khỏi nhóm cũ.

Với mỗi tài khoản, ghi expected và actual về role, membership và tác vụ được phép. Đừng chỉ kiểm tra thông báo “SSO success”.

## 6. JIT và SCIM: chọn nguồn quản lý vòng đời

JIT tạo người dùng Datadog ở lần đăng nhập đầu tiên. Khi role mapping được bật, mapping ưu tiên hơn role đặt bởi JIT; thiếu thuộc tính phù hợp có thể gây mất quyền. [JIT provisioning](https://docs.datadoghq.com/account_management/saml/#just-in-time-jit-provisioning)

SCIM tự động tạo, cập nhật và deprovision người dùng theo IdP, đồng bộ team và role theo khả năng hỗ trợ. Datadog hỗ trợ rõ ràng Microsoft Entra ID và Okta; plan cần được kiểm tra. Khi dùng SAML cùng SCIM, Datadog khuyến nghị tắt SAML JIT và dùng SCIM cho provisioning. SCIM role provisioning là nguồn ưu tiên so với SAML role mapping. [User Provisioning with SCIM](https://docs.datadoghq.com/account_management/scim/)

Ghi quyết định nguồn quản lý:

| Đối tượng | Nguồn quản lý được chọn | Điều cần tránh |
| --- | --- | --- |
| Tạo và vô hiệu hóa người dùng | SCIM hoặc quy trình được tổ chức chọn | Hai quy trình tự tạo lại cùng quyền ngoài ý định |
| Role | Nguồn đồng bộ và quy tắc đã xác nhận | Sửa tay bị đồng bộ thay lại mà không biết |
| Team membership | Nguồn provisioning đã cấu hình | Nhầm membership hiển thị với trạng thái nguồn |
| Ngoại lệ khẩn cấp | Quy trình có chủ sở hữu | Ngoại lệ bị bỏ quên |
| Service account | Quy trình quản trị automation | Nhầm với danh tính nhân viên |

Không cần mọi tổ chức có cùng mô hình. Điều quan trọng là biết nguồn nào có thẩm quyền cho từng trường và cách kiểm tra sau khi nguồn đó thay đổi.

Tài liệu SCIM còn nêu: nếu role gửi lên không khớp role trong organization, có hành vi fallback cần được đánh giá; trường hợp không role nào khớp có thể về default Standard. Vì vậy mapping role sai không nên được giả định là luôn từ chối cấp quyền. [SCIM role provisioning behavior](https://docs.datadoghq.com/account_management/scim/#role-provisioning-behavior)

Ví dụ kiểm tra tự soạn:

```text
Đầu vào thử:
- Role đúng tên/ID theo hướng dẫn IdP.
- Role không tồn tại.
- Người dùng chuyển từ nhóm A sang B.
- Người dùng bị gỡ khỏi phạm vi provisioning.

Cần xác minh:
- Trạng thái user tại Datadog.
- Role thực tế và lý do được cấp.
- Membership thực tế.
- Sự kiện hoặc lỗi đồng bộ.
- Kết quả thao tác bằng danh tính đó.
```

## 7. Gia nhập: cấp quyền theo nhiệm vụ và kiểm chứng đầu ra

Một hồ sơ gia nhập nên bắt đầu từ nhiệm vụ cụ thể. “Tham gia nhóm observability” có thể bao gồm xem dashboard, điều tra traces hoặc quản lý cấu hình; các việc này không mặc nhiên cần cùng mức quyền.

Mẫu giả lập:

```text
Người dùng: Linh
Nhóm: Checkout
Nhiệm vụ:
- Điều tra lỗi và latency checkout.
- Xem dashboard nền tảng chung.
- Chưa quản lý quyền organization.
- Chưa có nhiệm vụ quản lý credential automation.

Nguồn provisioning: Theo quyết định ở mục 6.
Role và team dự kiến: Ghi rõ trước khi thực hiện.
Người xác nhận nhu cầu: Chủ nhóm Checkout.
```

Bộ kiểm tra sau gia nhập:

| Kiểm tra | Kết quả cần ghi |
| --- | --- |
| Đăng nhập bằng phương thức dự kiến | Thành công hoặc lỗi cụ thể |
| Role hiệu lực | Danh sách role thực tế |
| Team membership | Có khớp nguồn quản lý không |
| Tác vụ được giao | Mở dữ liệu và tài nguyên giả được phép |
| Tác vụ ngoài nhiệm vụ | Không có quyền vượt dự kiến |
| Thông tin hỗ trợ | Người liên hệ khi mất truy cập |

Ví dụ, Linh mở được dashboard không chứng minh Linh mở được trace checkout hoặc không xem được log payment. Những quyền cần thiết và giới hạn dữ liệu phải được kiểm tra tại đúng sản phẩm.

Kết thúc gia nhập bằng một bản ghi đủ để người trực khác hiểu vì sao quyền được cấp. Không lưu secret hoặc assertion nguyên vẹn trong hồ sơ này.

## 8. Chuyển nhiệm vụ: kiểm tra quyền cũ trước khi thêm quyền mới

Khi người dùng chuyển nhóm, chỉ thêm quyền nhóm mới có thể để lại quyền nhóm cũ. Datadog cộng dồn permission từ nhiều role, nên cần xem toàn bộ assignment. [Role based access control](https://docs.datadoghq.com/account_management/rbac/#role-based-access-control)

Ví dụ Linh chuyển từ Checkout sang Platform:

| Thành phần | Trước chuyển | Sau chuyển cần quyết định |
| --- | --- | --- |
| Nhóm IdP | Checkout | Platform hoặc nhóm theo nhiệm vụ mới |
| Role Datadog | Quan sát và vận hành checkout | Bộ quyền phù hợp công việc Platform |
| Team membership | Checkout | Platform; xem có cần giữ Checkout tạm thời không |
| Quyền tài nguyên | Editor dashboard checkout | Có còn nhiệm vụ chỉnh không |
| Quyền dữ liệu | Theo phạm vi checkout | Phạm vi dữ liệu mới được giao |
| Quyền tạm | Quyền hỗ trợ sự cố cũ | Thu hồi hoặc xác nhận còn cần |
| Automation cá nhân | Script do Linh phụ trách | Chuyển chủ nhiệm nếu nhiệm vụ đổi |

Lập một kế hoạch có mốc:

```text
Sự kiện: Linh chuyển nhóm ngày 2026-12-01.
Quyền mới cần có: Để nhận nhiệm vụ Platform.
Quyền cũ cần bỏ: Những phần không còn nhiệm vụ.
Ngoại lệ bàn giao: Nếu cần, ghi mục đích và thời hạn.
Nguồn thay đổi: IdP/SCIM hoặc cơ chế đã chọn.
Người xác nhận hoàn tất: Chủ nhóm cũ và mới.
```

Sau đồng bộ, thử một tác vụ mới được phép và một tác vụ cũ đáng lẽ không còn được phép. Cũng kiểm tra resource policy, membership và credential liên quan; việc role đã đổi trên một màn hình chưa đủ chứng minh mọi đường cấp quyền cũ đã hết.

Nếu một quyền cần giữ để bàn giao, ghi thành ngoại lệ có chủ sở hữu. Không để sự chậm trễ bàn giao biến thành quyền không có thời hạn.

## 9. Rời tổ chức: thu hồi danh tính người dùng và tìm phụ thuộc

Datadog cho phép disable user thay vì xóa vĩnh viễn để giữ lịch sử tác giả và hành động. Disable user thu hồi application keys và PATs của họ; các workflow hoặc integration đang dùng credential đó sẽ dừng. [Disable existing members](https://docs.datadoghq.com/account_management/users/#disable-existing-members)

Một điểm cần phân biệt: API keys do người đó tạo không tự bị xóa và vẫn còn hợp lệ khi tài khoản bị disable. Application keys không được chuyển từ người này sang người khác; automation dùng chung nên dùng danh tính phù hợp. [API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/#disabling-a-user-account)

Với trường hợp rời tổ chức đã được lập kế hoạch:

1. Xác định các organization và nguồn cấp quyền liên quan.
2. Kiểm kê automation và tài nguyên mà người đó đang phụ trách.
3. Chuyển các phụ thuộc hợp lệ sang danh tính và chủ sở hữu phù hợp.
4. Thực hiện thay đổi ở IdP và Datadog theo nguồn quản lý đã chọn.
5. Kiểm tra trạng thái người dùng, role, membership và ngoại lệ đăng nhập.
6. Kiểm tra credential cá nhân không còn dùng được.
7. Xác nhận automation hợp lệ vẫn chạy bằng danh tính mới.
8. Lưu bằng chứng và các phần còn cần xử lý.

Nếu đang xử lý truy cập cần chấm dứt khẩn cấp, ưu tiên chặn truy cập theo quy trình ứng cứu của tổ chức. Việc chờ hoàn thành chuyển automation không nên trở thành lý do duy trì quyền của danh tính cần bị thu hồi.

Bảng kiểm kê giả lập:

| Phụ thuộc | Danh tính hiện tại | Việc cần làm |
| --- | --- | --- |
| Báo cáo monitor hằng ngày | Application key của người rời tổ chức | Chuyển sang automation identity được giao |
| Provisioning SCIM | Credential cần xác định chủ | Xác nhận không phụ thuộc người rời tổ chức |
| Agent gửi telemetry | API key của organization | Xác định nơi dùng, chủ quản lý và nhu cầu thay |
| Dashboard do người đó tạo | Tài nguyên vẫn cần vận hành | Chỉ định nhóm chịu trách nhiệm |
| Ngoại lệ đăng nhập | Tài khoản cá nhân | Rà soát và loại bỏ theo quyết định thu hồi |

Không suy rằng “đã khóa IdP” đồng nghĩa mọi credential API đã được thu hồi. Ghi từng bước và kiểm chứng trực tiếp bằng danh tính hoặc credential kiểm tra được phép sử dụng. Với phiên đang mở, xác nhận hành vi theo cấu hình hiện hành thay vì giả định đăng xuất ở một nơi đã kết thúc mọi phiên ở nơi khác.

## 10. Service account: danh tính của automation có chủ sở hữu

Service account Datadog là tài khoản không tương tác để sở hữu credential và tài nguyên dùng chung. Có thể tạo tại **Organization Settings > Service Accounts**, nhập tên, email và gán role. Tạo cần quyền Service Account Write; disable còn cần quyền quản lý truy cập tương ứng. [Service Accounts](https://docs.datadoghq.com/account_management/org_settings/service_accounts/)

Một service account cần hồ sơ giống một thành phần vận hành:

| Trường | Ví dụ giả lập |
| --- | --- |
| Tên | checkout-monitor-reporting |
| Mục đích | Đọc trạng thái monitor checkout để lập báo cáo |
| Nhóm sở hữu | Checkout Platform |
| Người liên hệ | Nhóm trực hoặc địa chỉ được theo dõi |
| Quyền | Các thao tác cần cho báo cáo |
| Phạm vi dữ liệu và tài nguyên | Phần đã được giao |
| Credential đang dùng | ID quản lý và nơi lưu, không ghi secret |
| Nơi triển khai | Job hoặc workflow đã xác định |
| Mốc rà soát | Theo quy trình nội bộ |
| Điều kiện ngừng | Báo cáo không còn được dùng hoặc được thay thế |

Đừng dùng một service account rộng cho mọi automation chỉ vì tiện vận hành. Khi một tài khoản phục vụ nhiều mục đích không liên quan, khó biết credential bị thu hồi sẽ làm hỏng phần nào và khó thu hẹp quyền cho từng công việc.

Một cách phân chia hợp lý trong ví dụ:

```text
checkout-monitor-reporting → đọc phục vụ báo cáo checkout
observability-deployer    → cập nhật tài nguyên được quản lý
identity-scim-provisioner → đồng bộ danh tính theo cấu hình SCIM
```

Tên gọi không tự giới hạn quyền. Kiểm tra role, scope, resource và dữ liệu thực tế của mỗi danh tính.

Service account giúp automation tiếp tục tồn tại khi thành viên nhóm thay đổi. Nó vẫn cần người hoặc nhóm chịu trách nhiệm. Việc người tạo rời tổ chức phải kích hoạt bàn giao ownership vận hành, rà soát quyền quản lý secret và xác nhận các thông báo vẫn đến nơi được theo dõi.

## 11. PAT, SAT, application key và API key

Lựa chọn credential cần dựa vào danh tính, công việc và cơ chế mà integration hỗ trợ.

| Loại | Danh tính hoặc chức năng | Điểm cần nhận diện |
| --- | --- | --- |
| PAT | Người dùng cá nhân | Có scope và thời hạn bắt buộc |
| SAT | Service account | Có scope; thời hạn có thể cấu hình |
| Application key | Người dùng hoặc service account | Theo quyền chủ sở hữu và scope nếu được đặt |
| API key | Organization, phục vụ gửi telemetry và các luồng yêu cầu key phù hợp | Không phải một role dành cho người dùng |

PAT dùng độc lập, không cần ghép API key; thời hạn từ 24 giờ đến một năm theo tài liệu hiện hành. Secret chỉ hiện lúc tạo; TTL không chỉnh được sau tạo, muốn đổi thời hạn cần tạo token mới. [Personal Access Tokens](https://docs.datadoghq.com/account_management/personal-access-tokens/)

SAT thuộc service account, dùng độc lập và bắt buộc có scope. Tài liệu hiện khuyến nghị SAT cho API từ service account; tùy khả năng integration mà lựa chọn credential được hỗ trợ. [Service Access Tokens](https://docs.datadoghq.com/account_management/service-access-tokens/), [Service Accounts](https://docs.datadoghq.com/account_management/org_settings/service_accounts/)

Application key có quyền của chủ sở hữu và có thể thu hẹp bằng scope; scope không cấp thêm quyền mà chủ không có. API key được dùng để Agent gửi metrics và events. [API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/)

Mẫu quyết định tự soạn:

```text
Công việc: Một kỹ sư chạy truy vấn API phục vụ nhiệm vụ cá nhân.
Cân nhắc: Danh tính cá nhân, scope cần, thời hạn và khả năng công cụ.

Công việc: Job báo cáo chạy lâu dài cho nhóm.
Cân nhắc: Service account, credential được hỗ trợ, chủ vận hành.

Công việc: IdP gọi provisioning SCIM.
Cân nhắc: Credential theo hướng dẫn SCIM cụ thể, không tự thay
bằng một loại token chỉ vì token đó phù hợp API khác.

Công việc: Agent gửi telemetry.
Cân nhắc: API key của organization và quản lý nơi sử dụng.
```

Không cần chép secret vào hồ sơ. Ghi loại, ID, owner, scope, thời hạn và tham chiếu tới nơi lưu được quản lý. Người vận hành cần biết cách thay hoặc thu hồi mà không cần xem toàn bộ secret trong một báo cáo.

## 12. SCIM là một automation quản lý quyền cần được bảo vệ riêng

Tài liệu SCIM hiện yêu cầu application key để kết nối IdP với Datadog và khuyến nghị service account riêng, tránh credential của nhân viên bị thu hồi làm hỏng provisioning. Service account cần các quyền phù hợp, tối thiểu được nêu gồm `user_access_invite` và `user_access_manage`; phải đối chiếu đầy đủ với hướng dẫn SCIM đang dùng. [Using a service account with SCIM](https://docs.datadoghq.com/account_management/scim/#using-a-service-account-with-scim)

Đây là automation có khả năng thay đổi người dùng và quyền. Không gộp nó với job chỉ đọc monitor.

Hồ sơ giả lập:

```text
Danh tính: identity-scim-provisioner
Chủ vận hành: Nhóm Identity
Mục đích: Provision/deprovision người dùng và cập nhật quyền theo IdP
Nguồn cấu hình: Ứng dụng SCIM tại IdP
Credential: Application key của service account theo hướng dẫn SCIM
Nơi lưu secret: Hệ thống được tổ chức quản lý
Người thay credential: Nhóm Identity có quyền được giao
Quan sát sức khỏe: Lỗi đồng bộ, trạng thái user và assignment thực tế
```

Nếu provisioning hỏng, người dùng hiện tại có thể vẫn làm việc trong một số đường truy cập trong khi người mới không được tạo hoặc người rời tổ chức chưa được cập nhật như dự kiến. Vì thế, không dùng “vẫn đăng nhập được” làm chỉ báo duy nhất cho sức khỏe SCIM.

Một phép kiểm tra tổng hợp phù hợp cần có:

- Người dùng giả được thêm vào phạm vi quản lý.
- Chuyển nhóm hoặc role giả.
- Gỡ người dùng giả khỏi phạm vi.
- Đối chiếu kết quả tại Datadog cùng sự kiện đồng bộ.
- Kiểm tra không có thay đổi ngoài mẫu được giao.

Chỉ chạy các thay đổi này trong môi trường và danh tính thực hành được phép. Kết quả mẫu trong bài chưa được thực thi trên tài khoản thật.

## 13. Thay credential mà biết phụ thuộc nào sẽ bị ảnh hưởng

Thay credential là một thay đổi vận hành. Cần biết nơi dùng trước khi thu hồi credential cũ trong trường hợp thay định kỳ hoặc chuyển ownership đã được lập kế hoạch.

Quy trình đề xuất:

1. Liệt kê consumer đang dùng credential cũ.
2. Chốt danh tính, scope và thời hạn của credential mới.
3. Tạo và lưu secret mới tại nơi được quản lý.
4. Cập nhật consumer trong phạm vi nhỏ.
5. Xác nhận thao tác hợp lệ chạy được và thao tác ngoài nhu cầu bị giới hạn.
6. Mở rộng sang các consumer còn lại.
7. Thu hồi credential cũ theo kế hoạch.
8. Xác nhận không còn phụ thuộc vào credential cũ.
9. Ghi kết quả và mốc rà soát tiếp theo.

Với token bị lộ hoặc truy cập cần thu hồi khẩn cấp, dùng quy trình ứng cứu; thứ tự có thể ưu tiên thu hồi trước để chấm dứt truy cập.

Mẫu sổ chuyển:

| Consumer | Credential cũ | Credential mới | Kết quả chuyển |
| --- | --- | --- | --- |
| Job monitor-report | ID giả OLD-01 | ID giả NEW-01 | Chưa kiểm tra |
| Workflow deployment | ID giả OLD-02 | ID giả NEW-02 | Chưa kiểm tra |
| SCIM connector | ID giả OLD-03 | ID giả NEW-03 | Theo quy trình SCIM riêng |

SAT đã revoke không còn xác thực được; thay đổi có thể cần vài giây để có hiệu lực. Tài liệu cũng ghi SAT không được chỉnh ngày hết hạn sau tạo. [Quản lý SAT](https://docs.datadoghq.com/account_management/service-access-tokens/#manage-service-access-tokens)

Trong tiêu chí xác nhận, phân biệt lỗi xác thực, lỗi quyền, lỗi endpoint và lỗi công việc. Một credential mới xác thực được nhưng thiếu scope vẫn chưa hoàn thành chuyển đổi. Một job trả HTTP thành công nhưng không tạo ra báo cáo đúng cũng chưa đạt mục tiêu vận hành.

## 14. Chứng chỉ SAML và thay đổi IdP cũng có vòng đời

Datadog tự gia hạn chứng chỉ SAML, nhưng khi chứng chỉ phía Datadog thay đổi, có thể cần cập nhật chứng chỉ lưu trong IdP. Tài liệu hướng dẫn lấy metadata mới, cập nhật chứng chỉ phù hợp và kiểm tra lại đăng nhập. Nếu quản lý nhiều ứng dụng SAML riêng, cần xem từng cấu hình liên quan. [Renewing SAML Certificates](https://docs.datadoghq.com/account_management/saml/renewing/)

Một kế hoạch gia hạn cần có:

| Nội dung | Cần ghi |
| --- | --- |
| Cấu hình liên quan | IdP application, Datadog org và site |
| Chứng chỉ nào | Phía IdP hay phía Datadog, mục đích sử dụng |
| Người cập nhật | Nhóm có quyền với cấu hình tương ứng |
| Mốc thay đổi | Trước thời điểm hết hạn đủ để kiểm tra |
| Tiêu chí xác nhận | Đăng nhập bằng tài khoản đại diện thành công |
| Phục hồi | Cấu hình và người xử lý nếu thất bại |
| Bằng chứng | Metadata version hoặc dấu vết thay đổi được quản lý |

Không dùng câu “chứng chỉ đã renew” để kết luận cả hai phía đều có cấu hình khớp. Cần kiểm tra luồng thực tế mà người dùng sử dụng.

Nếu chuyển IdP hoặc thêm IdP, xem lại tên và giá trị attributes để mapping tiếp tục đúng. Datadog có khả năng nhiều SAML provider cho Enterprise theo giới hạn được công bố; các mapping của provider mới cần phù hợp thuộc tính thực tế. [Multiple SAML providers](https://docs.datadoghq.com/account_management/saml/configuration/#configuring-multiple-saml-providers)

Tình huống giả lập:

```text
IdP cũ gửi: dd_access=checkout-observer
IdP mới gửi: groups=object-9137
Mapping cũ vẫn so: dd_access=checkout-observer

Kết quả cần kiểm tra:
- Xác thực có thành công không?
- Role và team có còn đúng không?
- Tài khoản không có nhiệm vụ có bị cấp nhầm không?
```

Chuyển IdP là thay đổi cả đường xác thực và có thể cả đầu vào phân quyền. Kiểm tra hai phần độc lập giúp tránh tình huống người dùng đăng nhập được nhưng nhận bộ quyền khác dự kiến.

## 15. Ngừng automation và vô hiệu hóa service account

Khi một job không còn dùng, credential của nó không nên tiếp tục tồn tại chỉ vì chưa hết hạn. Ngược lại, trước khi disable service account dùng chung, cần xác định những job hợp lệ còn phụ thuộc.

Quy trình đề xuất:

1. Xác nhận automation đã được thay thế hoặc không còn nhiệm vụ.
2. Liệt kê credential, consumer, quyền và tài nguyên liên quan.
3. Chuyển các phần còn cần sang chủ sở hữu hoặc danh tính phù hợp.
4. Dừng lịch chạy hoặc workflow cũ theo kế hoạch.
5. Thu hồi credential đã hết nhu cầu.
6. Vô hiệu hóa service account khi không còn nhiệm vụ.
7. Kiểm tra không có consumer hợp lệ bị bỏ sót.
8. Lưu kết quả để người khác không vô tình khôi phục automation cũ.

Mẫu hồ sơ:

```text
Service account: checkout-monitor-reporting
Lý do ngừng: Báo cáo được chuyển sang workflow mới.
Consumer đã xác định:
- Job báo cáo hằng ngày.
- Một script kiểm tra cũ cần xác minh còn dùng hay không.

Credential:
- ID token và key cần được liệt kê.
- Ghi nơi dùng và nơi lưu secret, không ghi secret.

Kết quả cần xác nhận:
- Workflow mới chạy bằng danh tính được giao.
- Lịch chạy cũ đã dừng.
- Credential cũ không còn xác thực.
- Không có phần việc hợp lệ bị phụ thuộc tài khoản cũ.
```

Không dùng “không thấy request gần đây” làm bằng chứng duy nhất rằng automation đã hết nhiệm vụ. Một job có thể chạy theo tháng, chỉ chạy khi sự cố hoặc đang lỗi trước khi gửi request.

Sau disable, giữ hồ sơ mục đích và lý do thu hồi. Nếu cần khôi phục một công việc cũ, đánh giá lại quyền và credential theo nhu cầu hiện tại thay vì khôi phục toàn bộ quyền lịch sử theo thói quen.

## 16. Tình huống giả lập: nhân viên rời tổ chức nhưng automation vẫn cần chạy

Giả sử Nam chuẩn bị rời nhóm. Tổ chức muốn thu hồi quyền cá nhân đúng mốc và duy trì báo cáo monitor checkout cùng provisioning danh tính.

Thông tin ban đầu:

| Mã | Thành phần | Hiện trạng giả lập |
| --- | --- | --- |
| H1 | User Nam | Đăng nhập qua SAML, nhận quyền từ nguồn đồng bộ |
| A1 | Báo cáo monitor checkout | Dùng application key cá nhân của Nam |
| A2 | SCIM connector | Đã dùng service account Identity riêng |
| K1 | API key gửi telemetry | Được Nam tạo, nhiều Agent đang sử dụng |
| R1 | Dashboard checkout | Nam là người tạo, nhóm vẫn cần vận hành |
| E1 | Ngoại lệ đăng nhập | Cần kiểm tra có tồn tại hay không |

Mục tiêu đích:

```text
- Nam không còn truy cập cá nhân theo thời điểm thu hồi được giao.
- A1 chạy bằng danh tính automation do nhóm Checkout quản lý.
- A2 tiếp tục đồng bộ; không phụ thuộc credential của Nam.
- K1 có chủ quản lý rõ và quyết định riêng về vòng đời.
- R1 có nhóm chịu trách nhiệm.
- Ngoại lệ hoặc quyền tạm cũ được xử lý rõ.
```

### Bước A: Tìm và chuyển phụ thuộc của A1

Liệt kê endpoint A1 dùng, loại dữ liệu báo cáo và nơi lưu credential. Chuẩn bị service account phù hợp, credential được integration hỗ trợ và scope cho đúng công việc.

Định nghĩa kiểm chứng:

| Trường hợp | Expected |
| --- | --- |
| Đọc monitor checkout được giao | Thành công |
| Thao tác ngoài nhu cầu báo cáo | Bị giới hạn theo cấu hình đích |
| Chạy báo cáo | Có nội dung đúng và được gửi đúng nơi |
| Bỏ credential cũ khỏi A1 | Job vẫn chạy bằng danh tính mới |
| Thu hồi credential cũ | Không còn đường phụ thuộc vào key cá nhân |

Trong bài tập, đây là kết quả mong muốn, chưa phải kết quả đã chạy thật.

### Bước B: Kiểm tra A2 và K1 riêng

A2 có service account riêng nhưng vẫn cần xác nhận role, credential và người sở hữu. Không coi tên “Identity” là bằng chứng connector đã cấu hình đúng.

K1 là API key của organization; việc Nam rời tổ chức không tự quyết định phải dừng mọi Agent đang dùng nó. Ghi nơi sử dụng, người có quyền quản lý và kế hoạch thay nếu cần. Nếu có nghi ngờ lộ secret, xử lý theo quy trình ứng cứu thay vì chỉ làm bàn giao thông thường.

### Bước C: Thu hồi H1 và các quyền liên quan

Thực hiện thay đổi ở nguồn provisioning đã chọn và xác nhận kết quả tại Datadog. Kiểm tra login override, credential cá nhân và các organization liên quan. Đối chiếu trạng thái, thay vì chỉ ghi “đã gửi yêu cầu”.

### Bước D: Xác nhận trạng thái đích

```text
H1: Truy cập cá nhân đã bị thu hồi theo kế hoạch.
A1: Báo cáo chạy bằng service account mới.
A2: Một thay đổi thử được đồng bộ đúng trong phạm vi được phép.
K1: Có chủ sở hữu và quyết định vòng đời được ghi.
R1: Nhóm Checkout chịu trách nhiệm.
E1: Đã xác nhận có/không và xử lý nếu có.
```

Trong hồ sơ thật, thay các dòng trên bằng actual cùng bằng chứng và thời điểm. Nếu một phần chưa hoàn tất, ghi rõ người xử lý và tác động; không đánh dấu toàn bộ hoàn thành chỉ vì H1 đã disable.

## 17. Rà soát định kỳ và bằng chứng cần lưu

Một lần cấp quyền đúng có thể trở nên không phù hợp sau khi nhiệm vụ thay đổi. Cần có mốc rà soát theo quy trình tổ chức cho cả người dùng và service account.

| Đối tượng | Câu hỏi rà soát |
| --- | --- |
| Người dùng | Còn nhiệm vụ cần quyền hiện tại không? |
| Nhóm IdP và mapping | Có còn phản ánh chức năng thực tế không? |
| Role | Có permission được thêm nhưng chưa được đánh giá lại không? |
| Team membership | Nguồn đồng bộ có khớp và còn cần membership không? |
| Login override | Còn lý do và người chịu trách nhiệm không? |
| PAT | Còn phục vụ nhiệm vụ cá nhân nào, còn cần scope đó không? |
| Service account | Còn automation, nhóm sở hữu và người nhận thông báo không? |
| SAT hoặc application key | Consumer nào dùng và có thể thu hồi phần nào? |
| SCIM | Đồng bộ có hoạt động và xử lý lỗi đúng không? |
| Chứng chỉ SAML | Ai theo dõi và kiểm tra trước hết hạn? |

Khi Audit Trail được bật, tài liệu token mô tả các sự kiện tạo, sử dụng và thu hồi PAT/SAT; hoạt động SAT được quy cho service account sở hữu. [PAT Audit Trail](https://docs.datadoghq.com/account_management/personal-access-tokens/#audit-trail), [SAT Audit Trail](https://docs.datadoghq.com/account_management/service-access-tokens/#audit-trail)

Bằng chứng tốt nối được ba điểm:

```text
Quyết định:
Vì nhiệm vụ X, danh tính Y cần quyền Z trong phạm vi P.

Thay đổi:
Ai đã thay ở nguồn nào, lúc nào, với cấu hình nào.

Kiểm chứng:
Danh tính Y thực hiện được việc cần và không thực hiện được
trường hợp ngoài phạm vi đã định nghĩa.
```

Không cần đưa toàn bộ lịch sử cá nhân vào hồ sơ quyền. Giữ thông tin đủ để giải thích assignment và xác nhận trạng thái. Secret không phải bằng chứng cần lưu trong ticket.

Một báo cáo rà soát có thể có các trạng thái: còn cần, cần thu hẹp, cần chuyển ownership, cần thu hồi, hoặc chưa đủ thông tin. Đây là quy ước quản lý của bài học, không phải nhãn giao diện Datadog.

## 18. Chẩn đoán lỗi theo đúng lớp

Khi mất truy cập hoặc automation dừng, hãy xác định lớp đang lỗi trước khi thay quyền.

| Triệu chứng | Điều cần kiểm tra |
| --- | --- |
| Không vào được qua SSO | IdP assignment, organization, metadata, chứng chỉ, phương thức đăng nhập |
| Xác thực được nhưng không có role đúng | Thuộc tính thực tế, mapping, nguồn SCIM và kết quả đồng bộ |
| Người mới không được tạo | JIT/SCIM được chọn, lỗi provisioning, credential connector |
| Role sửa tay bị đổi lại | Nguồn quản lý đang đồng bộ và thứ tự ưu tiên |
| Job dừng sau khi nhân viên bị disable | Job có dùng PAT hoặc application key cá nhân không |
| Token mới xác thực nhưng thao tác lỗi | Scope, quyền owner, resource, site và endpoint |
| Báo cáo chạy nhưng thiếu dữ liệu | Phạm vi query, quyền dữ liệu và nội dung đầu ra |
| Đã thu hồi ở IdP nhưng chưa rõ trạng thái Datadog | Kiểm tra deprovisioning và trạng thái đích |
| Service account không rõ chủ | Consumer, nhóm vận hành và lịch sử thay đổi |
| Thay chứng chỉ xong vẫn lỗi | Metadata, ứng dụng IdP liên quan và luồng đăng nhập thực tế |

Không tự coi một mã HTTP là chẩn đoán đầy đủ. Ghi endpoint, danh tính, credential ID, thời điểm và phần thông báo lỗi được phép chia sẻ. Không ghi header chứa secret vào ticket.

Một trình tự thực hành:

1. Xác nhận đây là người dùng hay automation.
2. Xác định site, organization và danh tính thực thi.
3. Kiểm tra phương thức xác thực hoặc loại credential.
4. Xác nhận tài khoản đang active và credential còn hiệu lực theo cấu hình.
5. Kiểm tra nguồn role, membership và sự kiện đồng bộ.
6. Kiểm tra permission, scope, resource và giới hạn dữ liệu.
7. Dùng tác vụ nhỏ được phép để xác minh giả thuyết.
8. Ghi thay đổi tối thiểu và kiểm tra lại công việc thực tế.

Không gán quyền Admin để thay cho bước chẩn đoán. Nó có thể làm một thao tác thành công nhưng đồng thời che nguyên nhân và cấp rộng hơn nhiệm vụ.

Nếu connector đang dùng credential của người đã rời tổ chức, việc tạo lại credential cá nhân khác chỉ chuyển phụ thuộc sang người tiếp theo. Cần giải quyết danh tính và ownership của automation.

## 19. Bài thực hành và mẫu hồ sơ hoàn tất

### Bài tập A: Phân biệt các cơ chế

Điền mục đích và bằng chứng kiểm tra cho từng dòng:

| Thành phần | Cần trả lời |
| --- | --- |
| SAML | Đăng nhập bằng danh tính nào, qua luồng nào? |
| Role mapping | Thuộc tính nào cấp role nào? |
| JIT | Tài khoản được tạo khi nào, nguồn role là gì? |
| SCIM | Ai tạo, cập nhật và deprovision user? |
| Service account | Automation nào dùng, nhóm nào sở hữu? |
| PAT/SAT/application key | Owner, scope, thời hạn và cách thu hồi? |
| API key | Consumer gửi telemetry và người quản lý? |

### Bài tập B: Xử lý chuyển nhóm

Linh có role CheckoutMaintainer, chuyển sang PlatformObserver nhưng vẫn được sửa dashboard checkout. Hãy liệt kê các đường cấp quyền cần kiểm tra: role khác, mapping, membership, resource policy và ngoại lệ bàn giao. Viết expected cho quyền cũ và quyền mới trước khi đề xuất sửa.

### Bài tập C: Bàn giao trước ngày rời tổ chức

Dùng H1, A1, A2, K1, R1, E1 ở mục 16. Lập kế hoạch có người phụ trách cho từng thành phần. Chỉ rõ việc nào cần hoàn tất trước khi disable theo kế hoạch và việc nào phải được kiểm tra sau đó. Thêm nhánh xử lý nếu cần thu hồi khẩn cấp.

### Bài tập D: Thay credential

Chuẩn bị sổ consumer cho một job giả; chọn danh tính và credential theo khả năng integration, scope và thời hạn phù hợp. Viết điều kiện kiểm tra thành công và cách xác nhận credential cũ đã hết dùng. Không tạo hoặc công bố secret thật để làm bài.

### Mẫu hồ sơ

```text
SỰ KIỆN
Gia nhập / chuyển nhiệm vụ / rời tổ chức / thay credential / ngừng automation

PHẠM VI
Organization, site, người dùng hoặc service account liên quan

NHU CẦU
Công việc cần thực hiện và phần quyền cần thu hồi

NGUỒN QUẢN LÝ
IdP, SAML mapping, SCIM hoặc quy trình được chọn

TRẠNG THÁI ĐÍCH
Role, membership, login method, resource và data access

PHỤ THUỘC
Job, connector, credential ID, nơi lưu secret, người sở hữu

THAY ĐỔI
Ai thực hiện, thay ở đâu, thời điểm và phạm vi

KIỂM CHỨNG
Expected và actual cho trường hợp được phép
Expected và actual cho trường hợp ngoài phạm vi
Kết quả đăng nhập hoặc API
Kết quả công việc vận hành

CÒN LẠI
Khoảng trống, người xử lý và mốc cập nhật
```

Người hoàn thành bài cần phân biệt được “đã yêu cầu thu hồi”, “đã thay ở nguồn”, “đã cập nhật tại Datadog” và “đã kiểm chứng quyền hiệu lực”. Với automation, cần thêm “công việc hợp lệ vẫn chạy bằng danh tính đích”.

## 20. Tài liệu đối chiếu

Các trang chính thức để kiểm tra tính năng và hành vi hiện hành:

- [Single Sign On With SAML](https://docs.datadoghq.com/account_management/saml/): đăng nhập, assertions và JIT.
- [Configuring SAML](https://docs.datadoghq.com/account_management/saml/configuration/): metadata và cấu hình IdP.
- [SAML Group Mapping](https://docs.datadoghq.com/account_management/saml/mapping/): mapping role và team.
- [Configuring Login Methods](https://docs.datadoghq.com/account_management/login_methods/): phương thức mặc định và override.
- [User Provisioning with SCIM](https://docs.datadoghq.com/account_management/scim/): nguồn provisioning và credential connector.
- [User Management](https://docs.datadoghq.com/account_management/users/): quản lý user và tác động khi disable.
- [Service Accounts](https://docs.datadoghq.com/account_management/org_settings/service_accounts/): danh tính automation.
- [Personal Access Tokens](https://docs.datadoghq.com/account_management/personal-access-tokens/): token cá nhân có scope và thời hạn.
- [Service Access Tokens](https://docs.datadoghq.com/account_management/service-access-tokens/): token của service account.
- [API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/): key, scope và tác động vòng đời user.
- [Renewing SAML Certificates](https://docs.datadoghq.com/account_management/saml/renewing/): gia hạn và kiểm tra SSO.

Lưu lại nhu cầu truy cập, nguồn quản lý, danh tính thực thi, credential liên quan và bằng chứng trạng thái đích. Hồ sơ này giúp thu hồi đúng quyền cá nhân, duy trì automation hợp lệ và giữ khả năng điều tra hệ thống trong suốt vòng đời vận hành.
