# Bản đồ kiến thức từ realm, client đến vận hành sản xuất

Học Keycloak hiệu quả cần nối được ba lớp năng lực: mô hình danh tính, tích hợp ứng dụng và vận hành dịch vụ trung tâm. Một người tạo được realm và client đã có bước khởi đầu tốt, nhưng vẫn cần hiểu token, ranh giới quyền, vòng đời phiên và khả năng phục hồi trước khi chịu trách nhiệm cho hệ thống sản xuất.

Bản đồ dưới đây tổ chức việc học theo quan hệ phụ thuộc. Mỗi chặng có một câu hỏi thiết kế, một sản phẩm thực hành và bằng chứng cho thấy người học đã sẵn sàng chuyển tiếp. Các ví dụ dùng giao thức và hạ tầng chung, phù hợp nhiều nền tảng ứng dụng.

## 1. Nhìn toàn bộ hệ thống trước khi chọn một màn hình cấu hình

```mermaid
flowchart TD
    A[Mô hình danh tính và ranh giới tin cậy] --> B[Realm, người dùng, role và group]
    B --> C[Client, scope và protocol mapper]
    C --> D[Đăng nhập OIDC hoặc SAML]
    D --> E[Token, phiên, logout và phân quyền API]
    E --> F[MFA, liên kết IdP và nguồn người dùng]
    E --> G[Quản trị và tự động hóa cấu hình]
    F --> H[Bảo vệ môi trường sản xuất]
    G --> H
    H --> I[Database, cluster, hiệu năng và quan sát]
    I --> J[Sao lưu, nâng cấp và ứng phó sự cố]
    J --> K[Dự án tích hợp và diễn tập toàn hệ thống]
```

Các nhánh có thể học xen kẽ sau khi đã hiểu nền tảng. Ví dụ, người làm vận hành có thể đi sâu vào database sớm, nhưng vẫn cần hiểu issuer và client để chẩn đoán lỗi sau thay đổi hostname. Người tích hợp ứng dụng cần biết timeout và khóa ký để xử lý token đúng khi hệ thống nâng cấp.

## 2. Chặng nền tảng — mô hình và môi trường học

**Câu hỏi trung tâm:** Keycloak quản lý những đối tượng nào, ứng dụng tin nó bằng cách nào và đâu là giới hạn trách nhiệm?

Trước khi cấu hình nhiều tính năng, cần hiểu:

- Xác thực, đăng nhập một lần và phân quyền là các trách nhiệm liên quan nhưng khác nhau.
- Realm là một phạm vi quản lý danh tính và chính sách; client là đăng ký của ứng dụng hoặc dịch vụ tương tác với realm.
- Người dùng, trình duyệt, backend và API giữ vai trò khác nhau trong một luồng đăng nhập.
- Cookie SSO, phiên ứng dụng, access token và ID token có mục đích riêng.
- API vẫn phải thực thi quyền truy cập tài nguyên, kể cả khi người dùng đã đăng nhập thành công.

Môi trường thực hành nên dùng danh tính và dữ liệu giả, có cách khởi tạo lại và ghi nhận phiên bản đang chạy. Những lựa chọn phù hợp cho lab không tự trở thành cấu hình sản xuất.

**Sản phẩm thực hành:** sơ đồ gồm một realm, hai ứng dụng và một API; chú thích ai giữ credential, ai cấp token và ai quyết định đọc tài nguyên.

**Bằng chứng đạt:** giải thích được vì sao một người đã đăng nhập vẫn bị API từ chối và vì sao hai realm trên cùng server không tự chia sẻ SSO.

## 3. Chặng realm và danh tính — tổ chức ai được tham gia hệ thống

**Câu hỏi trung tâm:** danh tính được tạo, phân nhóm và thay đổi quyền theo vòng đời nào?

| Khối kiến thức | Nội dung cần nắm | Bài thực hành |
| --- | --- | --- |
| Realm | Chính sách và phạm vi cấu hình, ranh giới giữa các môi trường | Tách lab khỏi môi trường khác bằng cấu hình có chủ đích |
| Người dùng và hồ sơ | Thuộc tính, credential, required action và trạng thái tài khoản | Tạo người dùng giả, yêu cầu cập nhật credential hoặc xác minh thông tin |
| Role | Role cấp realm, role của client và vai trò tổng hợp khi cần | Tạo quyền đọc và quyền quản trị riêng |
| Group | Tổ chức người dùng và quan hệ gán quyền | Đưa người dùng vào nhóm rồi quan sát quyền hiệu lực |
| Quản trị | Ai được đổi cấu hình, ai được xem dữ liệu, ai được cấp quyền | Phân công tài khoản quản trị theo trách nhiệm tối thiểu |

Không bắt đầu bằng cách cho mọi tài khoản một role quản trị rộng để giảm lỗi. Một cấu hình có ý nghĩa phải biểu diễn được cả người được phép và người bị từ chối.

**Sản phẩm thực hành:** ma trận người dùng–nhóm–role và quy trình cấp, đổi, thu hồi quyền.

**Bằng chứng đạt:** xác định được nguồn của một quyền hiệu lực và giải thích tác động khi người dùng rời nhóm hoặc bị khóa. Cần phân biệt thay đổi cấu hình hiện tại với nội dung của token đã phát hành trước đó.

## 4. Chặng client và hợp đồng token — nối danh tính với ứng dụng

**Câu hỏi trung tâm:** ứng dụng yêu cầu gì, được cấp gì và bên nào được phép sử dụng kết quả?

Client không chỉ có tên. Người học cần thiết kế redirect URI, loại ứng dụng, khả năng bảo vệ bí mật, giao thức và tập quyền được yêu cầu. Ứng dụng web có backend, SPA, ứng dụng di động và tiến trình máy với máy không nên nhận một cấu hình sao chép nguyên xi.

Các khái niệm đi cùng client:

- **Client scope:** tổ chức các cấu hình liên quan tới thông tin và phạm vi được cấp theo mô hình của Keycloak.
- **Protocol mapper:** ánh xạ thông tin vào kết quả giao thức theo cấu hình; cần biết claim được đưa vào loại token nào.
- **Audience:** đối tượng nhận dự kiến của token; không suy từ việc token có chữ ký Keycloak là mọi API đều chấp nhận.
- **Issuer:** định danh bên phát hành mà client và API phải đối chiếu với nguồn tin cậy.
- **Credential của client:** được lưu, sử dụng và luân chuyển theo khả năng của loại client.

**Sản phẩm thực hành:** hợp đồng tích hợp ghi rõ client, redirect URI, issuer, API audience mong đợi, các claim cần dùng và bên chịu trách nhiệm kiểm tra.

**Bằng chứng đạt:** giải thích được vì sao access token cho API A bị API B từ chối; xác định được một claim tới từ cấu hình nào mà không thêm tùy tiện mọi thông tin hồ sơ vào token.

## 5. Chặng giao thức — đi hết một luồng đăng nhập

**Câu hỏi trung tâm:** mỗi thông điệp được gửi bởi ai, tới đâu và phải được kiểm chứng ở bước nào?

Với OIDC, cần đi hết Authorization Code Flow và hiểu PKCE, `state`, `nonce`, callback, token endpoint, ID token và access token. Không dừng ở việc giao diện hiện tên người dùng.

Với SAML, cần hiểu quan hệ Identity Provider–Service Provider, metadata, assertion, điểm nhận phản hồi, chữ ký và các ràng buộc của thông điệp. Có thể học SAML sau luồng OIDC đầu tiên, nhưng không chuyển nguyên các thuật ngữ token OIDC sang SAML rồi xem chúng là một.

**Sản phẩm thực hành:** sơ đồ tuần tự của một lần đăng nhập thành công và hai lần thất bại, ví dụ callback không khớp giao dịch và token sai audience khi gọi API.

**Bằng chứng đạt:** tìm đúng điểm gây lỗi mà không bỏ kiểm tra giao thức. Người học phải phân biệt được lỗi tại authorization endpoint, lỗi đổi code và lỗi truy cập API.

## 6. Chặng phiên và phân quyền — duy trì quyền đúng sau đăng nhập

**Câu hỏi trung tâm:** quyền truy cập thay đổi thế nào theo thời gian và theo tài nguyên?

| Chủ đề | Điều cần làm rõ |
| --- | --- |
| Phiên SSO và phiên client | Phiên nào dùng lại xác thực, ứng dụng nào đang tham gia |
| Phiên ứng dụng | Cách ứng dụng tạo, hết hạn và kết thúc phiên cục bộ |
| Token và refresh | Khi nào token hết hạn, ai xin token mới, lỗi được xử lý ra sao |
| Logout | Logout cục bộ, logout tại IdP và thông báo tới client có phạm vi nào |
| Role và quyền API | Role nào cho phép hành động nào, ràng buộc nào còn phụ thuộc dữ liệu nghiệp vụ |
| Authorization Services | Khi nào mô hình tài nguyên, scope và chính sách phù hợp với thiết kế |

**Sản phẩm thực hành:** bảng kết quả cho các tình huống token hết hạn, người dùng mất role, tài khoản bị khóa, phiên bị thu hồi và người dùng truy cập sai tenant.

**Bằng chứng đạt:** biết tác động nào có thể có độ trễ do token đã phát hành; chứng minh kiểm tra quyền tại server cho cả hành động và đối tượng tài nguyên.

## 7. Chặng chính sách xác thực và hệ thống danh tính bên ngoài

**Câu hỏi trung tâm:** làm thế nào tăng mức bảo đảm xác thực và tích hợp nguồn danh tính sẵn có?

Các nhánh chính gồm:

- Luồng xác thực, chính sách mật khẩu, MFA, WebAuthn hoặc các phương thức phù hợp với môi trường.
- Đăng ký tài khoản, quên mật khẩu và phục hồi quyền truy cập.
- Identity brokering với IdP ngoài và việc liên kết danh tính.
- User federation với nguồn người dùng như thư mục doanh nghiệp.
- Danh tính dịch vụ và tài khoản máy với máy.
- Tổ chức người dùng theo mô hình đa tenant hoặc tổ chức, cùng ranh giới dữ liệu tại ứng dụng.

Brokering và federation giải quyết những phần khác nhau của bài toán: một bên liên quan việc ủy quyền quá trình xác thực cho IdP khác; một bên liên quan kết nối nguồn người dùng. Khi chúng kết hợp, cần xác định rõ nơi sở hữu credential, thuộc tính và quyết định khóa tài khoản.

**Sản phẩm thực hành:** sơ đồ nguồn danh tính và bảng trách nhiệm đối với tạo, khóa, liên kết và phục hồi tài khoản.

**Bằng chứng đạt:** mô tả được điều gì xảy ra khi IdP hoặc thư mục gián đoạn; không dùng email trùng làm bằng chứng duy nhất để liên kết tài khoản nhạy cảm.

## 8. Chặng quản trị và tự động hóa — tạo thay đổi có kiểm soát

**Câu hỏi trung tâm:** một cấu hình đúng có thể được tái tạo, kiểm tra và thay đổi mà không phụ thuộc vào thao tác thủ công không?

Học quản trị qua giao diện giúp hiểu đối tượng. Khi hệ thống mở rộng, cần hiểu Admin API, quy trình thay đổi, quản lý bí mật và ranh giới tài khoản tự động hóa. Một công cụ triển khai có thể thực hiện thay đổi cấu hình nhưng không vì vậy được cấp quyền quản trị vô hạn lâu dài.

Các đầu việc quan trọng:

1. Phân biệt cấu hình mong muốn với dữ liệu chạy thực tế và credential.
2. Kiểm soát ai được thay redirect URI, mapper, role và luồng xác thực.
3. Ghi nhận thay đổi, kiểm tra trước/sau và có phương án phục hồi.
4. Tách cấu hình theo môi trường, bảo vệ secret và khóa ký.
5. Tùy biến theme, ngôn ngữ hoặc trải nghiệm mà vẫn giữ đúng giao thức.

**Sản phẩm thực hành:** một thay đổi nhỏ có mô tả mục đích, phạm vi, bằng chứng kiểm tra và cách hoàn nguyên.

**Bằng chứng đạt:** tái tạo cấu hình lab mà không đưa secret vào kho mã; xác định những dữ liệu không được xem là bản sao lưu chỉ vì chúng xuất hiện trong một file export realm.

## 9. Chặng sản xuất — bảo vệ dịch vụ danh tính trung tâm

**Câu hỏi trung tâm:** hệ thống có thể phục vụ đăng nhập an toàn dưới tải thực và trong các điều kiện lỗi không?

Đây là chặng gắn cấu hình ứng dụng với hạ tầng. Các chủ đề gồm TLS, hostname, reverse proxy, database, giao diện quản trị, secret, khóa ký, giới hạn tài nguyên và khả năng sẵn sàng.

Hướng dẫn sản xuất của Keycloak bao quát kênh truyền an toàn, hostname công khai, reverse proxy, database và triển khai nhiều instance. Phần triển khai cụ thể phụ thuộc môi trường. Xem [Configuring Keycloak for production](https://www.keycloak.org/server/configuration-production).

| Quyết định | Câu hỏi cần trả lời | Bằng chứng phù hợp |
| --- | --- | --- |
| Hostname và proxy | URL nào client nhìn thấy, header proxy nào được tin? | Issuer, redirect và discovery nhất quán qua đường truy cập thực |
| TLS | Kênh nào truyền credential hoặc token? | Xác minh chứng thư và kênh tin cậy theo thiết kế |
| Quản trị | Ai có thể tới console/API quản trị? | Kiểm soát mạng và quyền quản trị đã được thử |
| Database | Dữ liệu nào bền vững, khi database lỗi hệ thống xử lý thế nào? | Theo dõi kết nối, giới hạn tài nguyên và diễn tập phục hồi |
| Cluster | Khi một instance dừng, người dùng trải nghiệm ra sao? | Kịch bản failover với kết quả quan sát được |
| Khóa và secret | Ai giữ, ai xoay, dịch vụ tiêu thụ khóa xử lý thế nào? | Thực hành luân chuyển không làm mất kiểm soát truy cập |
| Tải | Đăng nhập, refresh và liên kết IdP tạo áp lực ở đâu? | Đo workload thực tế thay vì chỉ đếm request bất kỳ |

Kubernetes là một lựa chọn triển khai, không phải bằng chứng tự động về tính sẵn sàng cao. Nhiều replica vẫn có thể cùng phụ thuộc một database, một cấu hình proxy sai hoặc một nguồn bí mật không sẵn sàng.

**Sản phẩm thực hành:** sơ đồ triển khai, mô hình lưu dữ liệu và danh sách phụ thuộc quan trọng.

**Bằng chứng đạt:** nêu được điểm lỗi đơn và chứng minh ứng dụng xử lý những thất bại dự kiến, thay vì chỉ quan sát rằng container đang chạy.

## 10. Chặng vận hành — quan sát, khôi phục và thay đổi phiên bản

**Câu hỏi trung tâm:** khi hành vi lệch khỏi mong đợi, đội vận hành có phát hiện, giới hạn tác động và khôi phục được không?

Các nhóm kiến thức cần nối với nhau:

- Health và readiness để phân biệt tiến trình còn chạy với khả năng phục vụ.
- Metrics, log, event và trace phục vụ chẩn đoán mà không làm lộ token hoặc credential.
- Sao lưu và khôi phục dữ liệu cùng cấu hình, khóa và phụ thuộc cần thiết.
- Nâng cấp theo khả năng hỗ trợ của phiên bản, đánh giá migration và điều kiện quay lui.
- Ứng phó sự cố như lộ client secret, khóa ký bị nghi xâm phạm hoặc tăng đột biến lỗi đăng nhập.

**Sản phẩm thực hành:** runbook cho một sự cố, một lần khôi phục và một lần nâng cấp đã thử trong môi trường kiểm chứng.

**Bằng chứng đạt:** báo được thời gian phát hiện và khôi phục trong diễn tập, xác định dữ liệu nào có thể mất, chỉ ra bước kiểm tra chức năng sau phục hồi. Có file backup mà chưa thử khôi phục chưa đủ chứng minh khả năng phục hồi.

Các nhóm tài liệu chính thức về server, tích hợp ứng dụng, quan sát, tính sẵn sàng cao và migration được tập hợp tại [Keycloak Guides](https://www.keycloak.org/guides). Khi chọn tài liệu thao tác, đối chiếu với phiên bản triển khai thực tế, đặc biệt đối với tính năng mới hoặc tùy chọn đã đổi.

## 11. Dự án xuyên suốt để nối các chặng

Một dự án phù hợp là hệ thống nội bộ có hai ứng dụng và một API:

```text
Ứng dụng nhân viên ─┐
                   ├── Keycloak ── Nguồn danh tính ngoài, khi cần
Ứng dụng quản lý ───┘
        │
        └── API nghiệp vụ: kiểm tra token, role và quyền trên tài nguyên
```

Thực hiện tăng dần:

1. Tạo realm và danh tính giả; mô tả vai trò của từng thành phần.
2. Đăng ký client, cấu hình callback và hoàn tất một luồng OIDC.
3. Bảo vệ API; kiểm thử token sai audience và người dùng thiếu quyền.
4. Dùng hai ứng dụng để quan sát SSO và sự độc lập của phiên cục bộ.
5. Thêm chính sách xác thực phù hợp; thử phục hồi tài khoản.
6. Kết nối nguồn danh tính ngoài nếu đó là yêu cầu của dự án.
7. Triển khai qua proxy với hostname ổn định và cấu hình được quản lý.
8. Đo tải, ngắt một phụ thuộc, khôi phục dữ liệu và thử nâng cấp.

Mỗi bước cần giữ lại kết quả kiểm tra và quyết định thiết kế. Không cần bật tất cả tính năng để hoàn thành một hệ thống có chất lượng; cần chứng minh những tính năng đã chọn phục vụ yêu cầu và hoạt động đúng trong các tình huống liên quan.

## 12. Chọn nhánh học sâu theo trách nhiệm

| Vai trò | Ưu tiên sau nền tảng chung | Vẫn phải hiểu |
| --- | --- | --- |
| Người tích hợp ứng dụng | Client, OIDC/SAML, phiên, token và xử lý lỗi | Hostname, khóa ký và ảnh hưởng khi Keycloak gián đoạn |
| Người quản trị danh tính | Người dùng, group, role, MFA, brokering và federation | Hợp đồng token và quyền mà API thực sự thực thi |
| Người vận hành nền tảng | Proxy, database, cluster, quan sát, sao lưu và nâng cấp | Realm, client và các luồng người dùng quan trọng |
| Người thiết kế bảo mật | Ranh giới tin cậy, quyền tối thiểu, vòng đời credential và mô hình tenant | Chi phí vận hành và khả năng kiểm chứng chính sách |

Trước mỗi chủ đề mới, hãy viết một câu hỏi thiết kế và một tình huống bị từ chối. Sau khi học, bổ sung bằng chứng cho cả hai. Cách này giúp biến danh sách tính năng thành năng lực thiết kế, tích hợp và vận hành một dịch vụ danh tính mà ứng dụng có thể tin cậy.