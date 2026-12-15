# Theo dõi bản vá, cảnh báo bảo mật và vòng đời hỗ trợ của Bitbucket Data Center

Bitbucket Data Center là nơi lưu trữ mã nguồn, pull requests (PR), lịch sử review và các tích hợp CI/CD. Một lỗ hổng chưa được vá hoặc một phiên bản đã hết hỗ trợ có thể ảnh hưởng đến source code, credentials, pipeline và quy trình phát hành. Vì vậy, quản trị viên cần có quy trình liên tục để **theo dõi cảnh báo, xác định phiên bản bị ảnh hưởng, đánh giá rủi ro, lên lịch vá và chứng minh hệ thống đã được cập nhật**.

Bài thuộc chương **Vận hành Data Center** của mô-đun **COLLABORATION_BITBUCKET**. Nội dung tập trung vào Bitbucket Data Center tự quản lý: security advisories, CVE, monthly security bulletins, release notes, supported platforms, End of Support (EoS), nâng cấp, maintenance window, kiểm thử và quản trị các ứng dụng Marketplace.

> **Mốc thông tin:** Các ví dụ phiên bản và thời hạn trong bài được đối chiếu với tài liệu Atlassian đến **15/12/2026**. Bản phát hành, fixed versions và ngày EoS có thể được cập nhật. Trước mỗi quyết định production, hãy mở lại security advisory, release notes, supported platforms và Atlassian End of Support Policy mới nhất. Bài không thay thế đánh giá rủi ro hoặc quy trình change management của tổ chức.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt security advisory, monthly security bulletin, CVE, CVSS, bug-fix release, feature release, platform release và EoS.
2. Tìm đúng nguồn Atlassian để theo dõi lỗ hổng và thay đổi hỗ trợ cho Bitbucket Data Center.
3. Đọc advisory để xác định affected versions, fixed versions, severity, điều kiện ảnh hưởng và mitigation.
4. Đánh giá CVE theo phiên bản thực tế, cách triển khai, mức phơi bày và dữ liệu mà instance bảo vệ.
5. Duy trì inventory của Bitbucket nodes, Java, Git, database, search, Mesh, Marketplace apps và integrations.
6. Lập lịch vá định kỳ và quy trình xử lý cảnh báo khẩn cấp.
7. Phân biệt nhánh feature và Long Term Support (LTS), theo dõi ngày EoS cho từng nhánh.
8. Lập kế hoạch nâng cấp với supported platforms, upgrade matrix, app compatibility và staging.
9. Chuẩn bị backup, maintenance window, rollback và truyền thông trước khi thay đổi production.
10. Thực hiện kiểm tra sau nâng cấp đối với Git, PR, permissions, webhooks, CI và cluster health.
11. Hiểu khác biệt giữa EoS của một phiên bản Bitbucket và EOL của toàn bộ sản phẩm Data Center.
12. Lưu bằng chứng để chứng minh bản vá đã được triển khai trên mọi node và mọi môi trường cần bảo vệ.

## 2. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Hành động quản trị |
| --- | --- | --- |
| **Security advisory** | Thông báo cụ thể về một lỗ hổng cần chú ý, thường có CVE, severity, affected versions, fixed versions và hướng dẫn xử lý. | Đánh giá ngay phạm vi bị ảnh hưởng và thời hạn hành động. |
| **Security bulletin** | Bản tổng hợp định kỳ về các lỗ hổng đã được khắc phục trong những phiên bản mới. | Đưa vào lịch bảo trì và nâng cấp thường xuyên. |
| **CVE** | Mã định danh duy nhất cho một lỗ hổng đã được công bố, ví dụ `CVE-2026-21589`. | Dùng để đối chiếu advisory, scanner và inventory. |
| **CVSS** | Hệ thống chấm điểm mức độ nghiêm trọng kỹ thuật của lỗ hổng. | Dùng làm một tín hiệu ưu tiên, không phải toàn bộ đánh giá rủi ro. |
| **Affected version** | Phiên bản nằm trong phạm vi bị ảnh hưởng theo advisory. | Đối chiếu chính xác version/build đang chạy. |
| **Fixed version** | Phiên bản đã chứa bản sửa theo advisory. | Chọn phiên bản phù hợp với nhánh và nền tảng được hỗ trợ. |
| **Bug-fix release** | Bản cập nhật sửa lỗi và có thể chứa security fixes cho một nhánh. | Thường có thể áp dụng trong maintenance cadence ngắn hơn feature upgrade. |
| **Feature release** | Phiên bản mang thay đổi tính năng và có thể có điều chỉnh tương thích. | Đánh giá app compatibility, platform requirements và migration. |
| **Platform release** | Bản phát hành nền tảng có thể thay đổi framework, runtime hoặc API tương thích. | Lập kế hoạch nâng cấp và kiểm thử sâu. |
| **Deprecation** | Thành phần vẫn có thể hoạt động nhưng Atlassian thông báo sẽ ngừng hỗ trợ trong tương lai. | Lập kế hoạch thay thế trước mốc đã công bố. |
| **End of Support (EoS)** | Một nhánh phiên bản không còn nhận hỗ trợ theo chính sách Atlassian. | Chuyển sang nhánh còn hỗ trợ. |
| **End of Life (EOL)** | Toàn bộ sản phẩm hoặc dịch vụ kết thúc vòng đời theo thông báo riêng. | Thực hiện lộ trình chuyển đổi theo thông báo sản phẩm. |

Một CVE có thể ảnh hưởng tới thư viện bên thứ ba mà Bitbucket sử dụng. Điểm CVSS của thư viện không tự động bằng mức rủi ro thực tế trong cách Atlassian tích hợp thư viện đó. Cần đọc cả mô tả, đánh giá của Atlassian và fixed versions cho sản phẩm.

## 3. Nguồn chính thức cần theo dõi

| Nguồn Atlassian | Dùng để làm gì | Tần suất kiểm tra gợi ý |
| --- | --- | --- |
| [Security Advisories & Bulletins](https://confluence.atlassian.com/security/public-security-advisories-1236937381.html) | Critical advisories và monthly security bulletins cho Server/Data Center. | Theo dõi liên tục; kiểm tra khi có thông báo mới. |
| [Atlassian Vulnerability Disclosure Portal](https://www.atlassian.com/trust/data-protection/vulnerabilities) | Tìm lỗ hổng, CVE và disclosure liên quan. | Khi triage CVE hoặc audit. |
| [Bitbucket Data Center release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-release-notes-872139866.html) | Phiên bản, bug-fix releases, feature releases và resolved issues. | Hằng tuần hoặc trước maintenance. |
| [Bitbucket 11.0 release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-11-0-release-notes-1904149891.html) | Các thay đổi platform, yêu cầu Java và app compatibility của 11.0. | Trước nâng cấp 11.0. |
| [Bitbucket Data Center upgrade guide](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-upgrade-guide-996641198.html) | Quy trình nâng cấp, staging, backup, dừng cluster và khởi động lại. | Trước mỗi lần upgrade. |
| [Supported platforms](https://confluence.atlassian.com/bitbucketserver/supported-platforms-776640981.html) | OS, Java, database, search, Git và các nền tảng được hỗ trợ. | Khi lập kế hoạch upgrade và sau thay đổi hạ tầng. |
| [End of support announcements](https://confluence.atlassian.com/bitbucketserver/end-of-support-announcements-776640855.html) | Nền tảng hoặc thành phần sẽ bị loại bỏ trong phiên bản tương lai. | Hằng tháng và trước upgrade. |
| [Atlassian End of Support Policy](https://confluence.atlassian.com/support/atlassian-support-end-of-life-policy-201851003.html) | Thời hạn hỗ trợ cho từng nhánh Bitbucket. | Hằng quý và khi lập roadmap. |
| [Atlassian Marketplace](https://marketplace.atlassian.com/) | Tương thích và phiên bản bảo mật của app bên thứ ba. | Trước và sau mỗi upgrade. |

**Phân biệt kênh:** Statuspage thông báo sự cố dịch vụ, không thay thế security advisory. Release notes mô tả phiên bản và sửa lỗi, còn advisory/bulletin cho biết lỗ hổng và fixed versions. Hãy đối chiếu cả hai trước khi quyết định.

Quản trị viên có thể đăng ký **Alerts emails** trong tài khoản Atlassian tại `my.atlassian.com/email` để nhận thông báo security advisory. Hãy dùng mailbox/nhóm do tổ chức quản lý và có người dự phòng; không phụ thuộc hộp thư cá nhân của một admin.

## 4. Security advisory và monthly security bulletin

Atlassian công bố hai loại thông tin quan trọng:

### Security advisory khẩn cấp

- Đưa ra khi có lỗ hổng được đánh giá cần hành động ngay.
- Nêu sản phẩm bị ảnh hưởng, CVE, severity, affected versions và fixed versions.
- Có thể được công bố ngoài lịch monthly bulletin.
- Có thể kèm mitigation tạm thời nếu chưa thể nâng cấp ngay.

### Monthly security bulletin

- Tổng hợp các lỗ hổng đã được khắc phục trong những phiên bản mới.
- Có thể gồm lỗ hổng high/critical trong thư viện bên thứ ba.
- Nêu CVE, CVSS, affected versions và fixed versions.
- Giúp tổ chức lập lịch bảo trì bảo mật định kỳ.

Atlassian cho biết monthly bulletins thường được công bố vào **thứ Ba tuần thứ ba mỗi tháng**. Các critical security advisories vẫn có thể được phát hành ngoài lịch này khi cần xử lý rủi ro tức thời.

Security Bug Fix Policy hiện hành nêu SLO xử lý lỗ hổng cho sản phẩm self-managed/Data Center: Critical, High và Medium trong vòng **90 ngày** từ khi được xác minh; Low trong vòng **180 ngày**. Đây là mục tiêu thời gian của Atlassian để cung cấp bản sửa, **không phải thời hạn khách hàng được phép trì hoãn triển khai**. Khi fixed version đã phát hành, khách hàng vẫn phải đánh giá rủi ro và áp dụng kịp thời; critical advisory có thể yêu cầu hành động ngay.

Trong bulletin, Atlassian có thể ghi CVSS của thư viện ở mức Critical nhưng đánh giá mức rủi ro khi thư viện được sử dụng trong sản phẩm ở mức thấp hơn. Không được bỏ qua thông báo chỉ vì điểm số hoặc severity không trùng nhau; hãy đọc cả phần giải thích của Atlassian và fixed versions.  
Nguồn: [Security Advisories & Bulletins](https://confluence.atlassian.com/security/public-security-advisories-1236937381.html).

Ví dụ trong bulletin ngày 09/12/2026: `CVE-2026-59313` của Spring Framework dependency được ghi CVSS 9.8 Critical; Atlassian đồng thời giải thích rằng cách dependency này được áp dụng trong Bitbucket có mức rủi ro đánh giá thấp hơn, không critical. Đây là lý do cần đọc product-specific assessment thay vì chỉ sao chép CVSS vào risk register.

## 5. Đọc một CVE đúng cách

Khi nhận một CVE, không chỉ ghi lại số điểm CVSS. Hãy trích xuất tối thiểu các trường sau:

| Trường | Câu hỏi cần trả lời |
| --- | --- |
| CVE ID | Mã định danh nào? |
| Product/component | Có áp dụng cho Bitbucket Data Center hay chỉ cho một sản phẩm khác? |
| Affected versions | Chính xác những nhánh và version nào bị ảnh hưởng? |
| Fixed versions | Phiên bản nào chứa bản sửa? Có nhánh LTS riêng không? |
| Severity/CVSS | Atlassian đánh giá thế nào? CVSS vector thể hiện điều kiện gì? |
| Preconditions | Có cần đăng nhập, quyền đặc biệt, cấu hình hoặc điều kiện mạng không? |
| Exposure | Instance có truy cập Internet, proxy hoặc vùng mạng tin cậy không? |
| Impact | Source code, credentials, PR metadata, service availability hay hệ thống phụ thuộc có thể bị ảnh hưởng? |
| Mitigation | Atlassian có đưa workaround tạm thời không? |
| Evidence | Log, scanner, version output hoặc change record nào chứng minh đã xử lý? |

### CVSS không phải risk score của tổ chức

CVSS mô tả mức độ nghiêm trọng kỹ thuật theo vector chuẩn. Rủi ro của một instance còn phụ thuộc:

- Instance có public-facing hay chỉ nằm trong mạng nội bộ.
- Chức năng bị ảnh hưởng có được bật và sử dụng không.
- Quyền cần thiết để khai thác có tồn tại trong môi trường không.
- Source code, secrets và dữ liệu nào có thể bị tác động.
- Có dấu hiệu khai thác thực tế hoặc cảnh báo từ Atlassian không.
- Có fixed version và khả năng triển khai bản vá ngay không.

Không tự hạ mức ưu tiên chỉ vì “máy chủ nằm sau VPN”. VPN/WAF là lớp giảm rủi ro, không thay thế bản vá.

## 6. Duy trì inventory để biết instance nào cần vá

Security advisory chỉ có ích khi tổ chức biết mình đang chạy phiên bản nào và dependency nào.

### Inventory Bitbucket

| Nhóm | Dữ liệu cần ghi |
| --- | --- |
| Instance | Tên môi trường, URL, owner, business criticality, internet exposure. |
| Version | Bitbucket version/build, ngày cài đặt và ngày patch gần nhất. |
| Topology | Single-node hay cluster; danh sách tất cả application nodes. |
| Runtime | Java version, OS, container image, JVM options. |
| Database | Product, version, driver và topology. |
| Git/search | Git version, OpenSearch version và vị trí search service. |
| Mesh | Mesh version, số node, repository placement. |
| Marketplace apps | Tên app, vendor, version, Data Center compatibility. |
| Custom apps | App nội bộ, JDK/framework, owner và version tương thích. |
| Integrations | Jenkins, Bamboo, LDAP/AD, SAML, webhooks, REST clients, reverse proxy. |
| Operations | Backup status, maintenance window, monitoring và rollback owner. |

### Nguồn lấy version

- Trang **Administration → System information** trong Bitbucket.
- Version/build trên từng application node.
- Package hoặc container image đang triển khai.
- Java runtime thực tế mà service sử dụng.
- Database/server inventory của DBA.
- Marketplace app version trong **Manage apps**.
- SBOM nếu phiên bản sản phẩm cung cấp.

Không chỉ đọc version ở node đầu tiên. Trong cluster, tất cả application nodes phải được xác minh. Nếu một node vẫn chạy binary cũ sau maintenance, hệ thống có thể ở trạng thái không đồng nhất.

## 7. SBOM và kiểm kê dependency

SBOM (Software Bill of Materials) là danh sách các thành phần phần mềm, thư viện và dependency có trong sản phẩm. SBOM giúp đối chiếu một CVE với component cụ thể thay vì chỉ dựa vào tên sản phẩm.

Bitbucket Data Center 8.19 giới thiệu SBOM dạng CycloneDX JSON trong thư mục `sbom/` của installation directory. Tên file theo mẫu:

```text
<product_name>-<version>-cyclonedx-sbom.json
<product_name>-<version>-sbom.cdx.json
```

Atlassian lưu ý SBOM hiện chỉ bao phủ một phần dependency do kiến trúc sản phẩm có nhiều plugin và thành phần. Vì vậy:

- Dùng SBOM để hỗ trợ triage thư viện.
- Kiểm kê Marketplace apps và custom apps riêng.
- Không kết luận “không bị ảnh hưởng” chỉ vì CVE không xuất hiện trong SBOM.
- Kiểm tra SBOM của đúng version đang chạy, không dùng file từ version khác.
- Lưu SBOM cùng version/build và change record để audit.

Nguồn: [Bitbucket 8.19 release notes — SBOM](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-8-19-release-notes-1354498386.html).

## 8. Quy trình xử lý thông báo bảo mật

```mermaid
flowchart TD
    A["Nhận advisory / bulletin"] --> B["Ghi CVE, ngày công bố và nguồn"]
    B --> C["Đối chiếu inventory version/build"]
    C --> D{"Có affected version?"}
    D -->|"Không"| E["Ghi Not affected + bằng chứng"]
    D -->|"Có"| F["Đánh giá exposure, impact, CVSS và mitigation"]
    F --> G{"Critical / khai thác thực tế / cần xử lý ngay?"}
    G -->|"Có"| H["Incident/change khẩn cấp"]
    G -->|"Không"| I["Đưa vào maintenance backlog"]
    H --> J["Áp dụng mitigation và lập lịch patch sớm nhất"]
    I --> K["Chọn fixed version còn hỗ trợ"]
    J --> K
    K --> L["Backup + staging + compatibility tests"]
    L --> M["Maintenance / upgrade"]
    M --> N["Verify mọi node và chức năng"]
    N --> O["Đóng ticket với bằng chứng"]
```

### Bảy bước thực hiện

1. Lưu link advisory, CVE ID, ngày phát hành và ngày cập nhật.
2. Đối chiếu affected versions với tất cả instance và node.
3. Xác định mức độ phơi bày và business impact.
4. Chọn fixed version theo nhánh còn hỗ trợ, không chọn một số version chỉ vì nó là “fixed” cho một CVE cũ.
5. Chuẩn bị mitigation nếu advisory yêu cầu xử lý khẩn cấp trước khi patch.
6. Kiểm thử, triển khai và xác minh bản vá.
7. Đóng ticket bằng version/build, thời gian, node list và kết quả kiểm tra.

Nếu chưa xác định được instance có bị ảnh hưởng hay không, ghi `Unknown` và giao owner điều tra; không tự đánh dấu `Not affected`.

## 9. Ưu tiên bản vá theo rủi ro

Bảng dưới đây là **quy ước nội bộ gợi ý**, không phải SLA do Atlassian công bố.

| Mức nội bộ | Điều kiện ví dụ | Cách xử lý |
| --- | --- | --- |
| **P0 – Khẩn cấp** | Critical advisory yêu cầu hành động ngay; có bằng chứng khai thác; instance public-facing và nằm trong affected versions. | Kích hoạt incident/change khẩn cấp, hạn chế exposure theo advisory, patch và xác minh sớm nhất có thể. |
| **P1 – Cao** | High/Critical CVE có ảnh hưởng phù hợp; fixed version đã có; instance trọng yếu hoặc nhiều nhóm sử dụng. | Ưu tiên maintenance window gần nhất, staging rút gọn nhưng có kiểm soát. |
| **P2 – Theo lịch** | Monthly bulletin, có thời gian chuẩn bị và chưa có dấu hiệu khai thác trực tiếp. | Gộp vào chu kỳ patch định kỳ, kiểm thử và triển khai theo change calendar. |
| **P3 – Theo dõi** | Thay đổi tương thích, thành phần chưa sử dụng hoặc advisory chưa ảnh hưởng theo bằng chứng hiện có. | Ghi nhận, theo dõi release notes và đánh giá lại khi inventory thay đổi. |

Không dùng CVSS làm tiêu chí duy nhất. Một CVE điểm thấp nhưng tác động trực tiếp tới hệ thống public-facing có thể cần ưu tiên cao hơn một CVE điểm cao trong dependency không được sử dụng theo cách bị ảnh hưởng.

## 10. Tình huống thực tế: CVE-2026-21589

Ngày **05/10/2026**, Atlassian công bố advisory cho **CVE-2026-21589 – Arbitrary File Access Vulnerability** ảnh hưởng Bitbucket Data Center và một số sản phẩm Data Center khác.

Atlassian mô tả đây là lỗ hổng cho phép một attacker chưa xác thực truy cập một số file cụ thể bên trong web application root nếu biết trước tên và đường dẫn chính xác. Advisory đánh giá mức độ **Critical, CVSS 9.3**. Atlassian nêu fixed versions ban đầu cho Bitbucket Data Center:

| Nhánh | Fixed version ban đầu trong advisory |
| --- | --- |
| 9.4 | 9.4.26 |
| 10.2 LTS | 10.2.8 |
| 10.5 | 10.5.1 |

Các version này là mốc fixed ban đầu cho CVE cụ thể. Những bulletin phát hành sau có thể yêu cầu version mới hơn để xử lý các CVE khác. Không nên dừng ở mốc 9.4.26 hoặc 10.2.8 nếu có bản vá mới hơn.

Nếu chưa thể patch ngay, advisory hướng dẫn xem xét hạn chế truy cập từ Internet và các biện pháp giảm thiểu được Atlassian công bố. Mitigation chỉ là biện pháp tạm thời; phải tiếp tục kế hoạch nâng cấp lên fixed version còn hỗ trợ.

Nguồn: [CVE-2026-21589 — Atlassian Security Advisory](https://confluence.atlassian.com/security/cve-2026-21589-arbitrary-file-access-vulnerability-impacts-multiple-products-1870495748.html).

## 11. Tình huống thực tế: Security Bulletin tháng 11/2026

Atlassian công bố **November 2026 Security Bulletin** ngày **17/11/2026**. Bulletin liệt kê nhiều vulnerability trong dependency của Bitbucket và các sản phẩm khác, với affected ranges và fixed versions riêng.

Ví dụ trong bảng Bitbucket:

| Nhánh | Affected range được bulletin liệt kê | Fixed version trong bulletin |
| --- | --- | --- |
| 10.5 | 10.5.0–10.5.1 | 10.5.2 Data Center Only |
| 10.2 LTS | 10.2.0–10.2.8 | 10.2.9 LTS Data Center Only |
| 9.4 LTS | 9.4.0–9.4.26 | 9.4.27 Data Center Only |

Bulletin cũng liệt kê CVE từ các dependency như Netty, Bouncy Castle, Tomcat và những thư viện khác. Một số CVSS của dependency có thể ở mức Critical, nhưng Atlassian giải thích cách sử dụng trong sản phẩm có thể dẫn tới đánh giá rủi ro khác.

Bài học vận hành:

- Đọc cột affected range và fixed version, không chỉ tiêu đề CVE.
- Kiểm tra đúng nhánh LTS nếu tổ chức đang dùng LTS.
- Xác nhận fixed version có dành cho Data Center.
- Sau khi cài fixed version, kiểm tra các bulletin mới hơn để biết có bản cập nhật tiếp theo hay không.

Nguồn: [November 17 2026 Security Bulletin](https://confluence.atlassian.com/security/security-bulletin-november-17-2026-1874690748.html).

## 12. Tình huống thực tế: Security Bulletin tháng 12/2026

Atlassian công bố **December 2026 Security Bulletin** ngày **09/12/2026**. Tại ngày công bố, bulletin nêu các nhánh Bitbucket bị ảnh hưởng và fixed versions như sau:

| Nhánh | Affected range được liệt kê | Fixed versions được liệt kê |
| --- | --- | --- |
| 10.5 | 10.5.0–10.5.2 | 10.5.3 đến 10.5.4, Data Center Only |
| 10.4 | 10.4.1–10.4.3 | Không có fixed version riêng được liệt kê trong bảng này |
| 10.3 | 10.3.0–10.3.2 | Không có fixed version riêng được liệt kê trong bảng này |
| 10.2 LTS | 10.2.0–10.2.9 | 10.2.10 đến 10.2.11 LTS, Data Center Only |
| 9.4 LTS | 9.4.0–9.4.29 | Không có fixed version 9.4 được liệt kê trong bảng này |

Tại cùng thời điểm, release notes cho biết Bitbucket 10.5.4 đã phát hành ngày **07/12/2026**. Nhánh 10.2 LTS có 10.2.11 trong danh sách fixed versions của bulletin. Nhánh 9.4 đã hết hỗ trợ ngày 03/12/2026 nên không nên chờ một bản vá mới cho nhánh đó; cần lập kế hoạch chuyển sang nhánh còn hỗ trợ.

Atlassian FAQ của bulletin lưu ý rằng nếu một feature version không xuất hiện trong cột Fixed Versions, có thể cần nâng lên phiên bản mới nhất hoặc nhánh LTS. Với LTS, bản backport có thể chưa được phát hành hoặc không khả thi về mặt kỹ thuật. Vì vậy, **không có fixed version riêng trong bảng không phải bằng chứng rằng nhánh đó không bị ảnh hưởng**; hãy kiểm tra Security Bug Fix Policy, release notes và hướng dẫn mới nhất.

**Không suy diễn từ bảng:** Nếu một version như 11.0 không xuất hiện trong affected range của bulletin này, không được tự kết luận rằng nó không có bất kỳ lỗ hổng nào. Hãy kiểm tra release notes và advisory riêng cho version đó. Bảng bulletin là snapshot tại ngày công bố, không phải danh sách cố định vĩnh viễn.

Nguồn: [December 9 2026 Security Bulletin](https://confluence.atlassian.com/security/security-bulletin-december-9-2026-1904017739.html), [Bitbucket 10.5 release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-10-5-release-notes-1822000407.html).

## 13. Phiên bản Bitbucket Data Center và ngày EoS

Atlassian hỗ trợ các nhánh trong **hai năm kể từ lần phát hành feature hoặc LTS ban đầu**. Khi một nhánh đạt EoS, Atlassian không còn hỗ trợ nhánh đó. Bảng sau phản ánh Atlassian End of Support Policy được kiểm tra ngày **15/12/2026**:

| Nhánh Bitbucket | Phân loại | Ngày EoS | Trạng thái tại 15/12/2026 |
| --- | --- | --- | --- |
| 11.0 | Feature/platform release | 08/12/2028 | Còn hỗ trợ |
| 10.5 | Feature release | 29/09/2028 | Còn hỗ trợ |
| 10.4 | Feature release | 21/07/2028 | Còn hỗ trợ |
| 10.3 | Feature release | 12/05/2028 | Còn hỗ trợ |
| 10.2 | **LTS** | 03/03/2028 | Còn hỗ trợ |
| 10.1 | Feature release | 20/11/2027 | Còn hỗ trợ |
| 10.0 | Feature release | 08/09/2027 | Còn hỗ trợ |
| 9.6 | Feature release | 18/01/2027 | Còn hỗ trợ, sắp EoS |
| 9.5 | Feature release | 07/01/2027 | Còn hỗ trợ, sắp EoS |
| 9.4 | **LTS** | 03/12/2026 | Đã hết hỗ trợ |

### Cách sử dụng bảng EoS

- Xác định nhánh hiện tại và ngày EoS chính xác.
- Đặt internal deadline trước EoS để còn thời gian staging và rollback.
- Nếu nhánh sắp EoS, không đợi đến ngày cuối cùng mới bắt đầu upgrade.
- Nếu nhánh đã EoS, coi đây là công việc remediation ưu tiên; không lập kế hoạch dài hạn dựa vào việc chờ bản vá cho nhánh đó.
- Kiểm tra lại policy vì Atlassian có thể điều chỉnh ngày hỗ trợ.

Nguồn: [Atlassian End of Support Policy](https://confluence.atlassian.com/support/atlassian-support-end-of-life-policy-201851003.html).

## 14. LTS và feature release: chọn nhánh nào?

Atlassian cung cấp feature releases và các nhánh Long Term Support.

| Tiêu chí | Feature release | LTS release |
| --- | --- | --- |
| Mục tiêu | Tiếp cận tính năng và nền tảng mới sớm hơn. | Có nhịp nâng cấp dễ dự đoán hơn cho instance lớn, phức tạp. |
| Thay đổi | Có thể mang thay đổi platform/API và yêu cầu tương thích mới. | Tập trung ổn định nhánh trong cửa sổ hỗ trợ. |
| Security fixes | Theo policy và trạng thái nhánh được hỗ trợ. | Atlassian backport critical security/product bug fixes trong cửa sổ LTS; các security fixes khác được backport khi kiến trúc cho phép. |
| Phù hợp | Tổ chức có năng lực test và upgrade thường xuyên. | Tổ chức cần chu kỳ upgrade ít thường xuyên hơn. |

Tại mốc 15/12/2026, **10.2 là nhánh LTS hiện hành trong danh sách EoS**. 9.4 từng là LTS nhưng đã hết hỗ trợ ngày 03/12/2026.

LTS không có nghĩa là có thể bỏ qua patch. Hãy theo dõi fixed versions và cập nhật bug-fix release mới nhất trong nhánh LTS còn hỗ trợ.

Atlassian thay đổi Security Bug Fix Policy từ **15/03/2024**: tiếp tục cung cấp bug-fix cho các LTS còn được hỗ trợ, nhưng chính sách bug-fix thông thường chỉ hỗ trợ feature release mới nhất. Với critical vulnerability, Atlassian nêu sẽ phát hành fix cho feature release mới nhất và các LTS còn hỗ trợ; nhánh feature cũ có thể cần nâng lên feature mới nhất hoặc LTS thay vì chờ backport. Luôn đọc fixed-version table của từng advisory và FAQ của bulletin.

Nguồn: [Bitbucket 8.19 LTS release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-8-19-release-notes-1354498386.html), [Atlassian End of Support Policy](https://confluence.atlassian.com/support/atlassian-support-end-of-life-policy-201851003.html).

## 15. Phân biệt EoS của phiên bản và EOL của sản phẩm

Hai khái niệm này không giống nhau:

- **Version EoS:** một nhánh như Bitbucket 9.4 hoặc 10.2 hết thời hạn hỗ trợ; cần chuyển sang nhánh còn hỗ trợ.
- **Product EOL:** toàn bộ sản phẩm kết thúc vòng đời theo thông báo sản phẩm.

Atlassian công bố một số sản phẩm Data Center sẽ EOL ngày **28/03/2029**. Tuy nhiên, trang Data Center EOL nêu rõ **Bitbucket Data Center và Bamboo Data Center không nằm trong nhóm sản phẩm kết thúc EOL vào ngày đó**; các khách hàng Bitbucket/Bamboo Data Center hiện hữu sẽ có quyền sử dụng Bitbucket Hybrid License để tiếp tục dùng Data Center và Bitbucket Cloud.

Vì vậy:

1. Không dùng ngày 28/03/2029 làm EOL cho Bitbucket Data Center.
2. Vẫn phải tuân thủ ngày EoS của từng nhánh Bitbucket.
3. Vẫn cần duy trì license, software maintenance, security patching và compatibility.
4. Theo dõi thông tin Bitbucket Hybrid License và điều kiện áp dụng từ Atlassian.
5. Không suy luận rằng Bitbucket Data Center được miễn cập nhật bảo mật chỉ vì sản phẩm tiếp tục tồn tại sau 2029.

Nguồn: [Atlassian Data Center End of Life](https://www.atlassian.com/licensing/data-center-end-of-life).

## 16. Vòng đời của nền tảng đi kèm

Bitbucket có thể vẫn nằm trong nhánh được hỗ trợ nhưng môi trường runtime hoặc dependency của nó đã bị deprecate. Phải theo dõi cả phiên bản Bitbucket và nền tảng bên dưới.

### Ví dụ các thay đổi platform

| Thành phần | Thông báo Atlassian | Tác động |
| --- | --- | --- |
| Java 17 | Deprecated từ Bitbucket 10.0 | Cần chuyển sang Java được hỗ trợ ở version đích. |
| PostgreSQL 13/14 và PostgreSQL 15 | Thông báo deprecation; PostgreSQL 15 không được hỗ trợ từ Bitbucket 10.0 theo bảng end-of-support. | Kiểm tra database version trước khi upgrade. |
| Git 2.34.x–2.41.x | Hỗ trợ kết thúc từ Bitbucket 10.0 theo bảng deprecation. | Chọn Git version trong supported platforms của version đang chạy. |
| OpenSearch 1 | Hỗ trợ kết thúc từ Bitbucket 9.0. | Dùng OpenSearch version được hỗ trợ. |
| Elasticsearch | Bị loại bỏ từ Bitbucket 9.0; OpenSearch là search distribution được hỗ trợ. | Không duy trì search server đã bị loại khỏi support matrix. |
| Windows hosting | Bitbucket Data Center 8.0+ không hỗ trợ host trên Windows. | Production host phải theo nền tảng được Atlassian hỗ trợ. |

Đây là ví dụ từ end-of-support announcements, không phải danh sách đầy đủ. Trước upgrade, mở [Supported platforms](https://confluence.atlassian.com/bitbucketserver/supported-platforms-776640981.html) của đúng version đích.

### Bitbucket 11.0 có thay đổi nền tảng đáng chú ý

Bitbucket 11.0 được phát hành ngày **08/12/2026** và là platform release trên Atlassian Data Center Platform 9:

- Yêu cầu **Java 25**.
- Bỏ hỗ trợ **Java 21**.
- Bổ sung hỗ trợ Microsoft SQL Server 2025 theo release notes.
- Bỏ runtime plugin transformation.
- Một số thư viện không còn được export cho app; app có thể phải bundle dependency riêng.
- App dựa vào runtime transformation sẽ bị vô hiệu hóa khi upgrade lên 11.0.
- Marketplace app và custom app cần kiểm tra compatibility trước khi production upgrade.

Nguồn: [Bitbucket Data Center 11.0 release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-11-0-release-notes-1904149891.html).

## 17. Phân biệt bug-fix, feature và platform upgrade

| Loại thay đổi | Ví dụ | Đánh giá và kiểm thử |
| --- | --- | --- |
| Bug-fix update | 10.5.3 → 10.5.4 | Đọc resolved issues/security bulletin, test chức năng bị tác động và theo quy trình bug-fix. |
| Feature release | 10.4 → 10.5 | Đọc release notes, upgrade matrix, platform support và app compatibility. |
| Major/platform release | 10.x → 11.0 | Phân tích breaking changes, runtime, Java, app packaging, API và database/platform. |
| Platform dependency upgrade | Java, database, Git, OpenSearch | Kiểm tra compatibility matrix và thay đổi thứ tự triển khai. |
| Marketplace app update | App version mới | Kiểm tra app vendor, Data Center compatibility, permission và release notes. |

Atlassian cho phép cluster nhiều node thực hiện no-downtime upgrade trong phạm vi **bug-fix update tiếp theo** và theo quy trình hỗ trợ. Điều này không có nghĩa mọi feature/major/platform upgrade đều không downtime.

Upgrade guide 11.0 nói nâng cấp cluster lên major hoặc minor version sẽ có downtime. Cần đặt maintenance window phù hợp và làm theo đúng hướng dẫn phiên bản.

## 18. Lập lịch patch và maintenance

Một quy trình có thể kết hợp hai nhịp:

### Nhịp khẩn cấp

Dùng cho critical advisory, dấu hiệu khai thác hoặc rủi ro lớn:

1. Triage ngay sau khi nhận notice.
2. Xác định instance và version bị ảnh hưởng.
3. Restrict exposure hoặc dùng mitigation do Atlassian công bố nếu chưa patch được ngay.
4. Chọn fixed version được hỗ trợ.
5. Chuẩn bị emergency change, backup và staging test theo mức độ rủi ro.
6. Patch sớm nhất có thể và xác minh mọi node.

### Nhịp định kỳ

Dùng cho monthly security bulletins và bug-fix updates:

- Hằng tuần: kiểm tra advisories, release notes và Marketplace app notices.
- Hằng tháng: tổng hợp CVE, EoS dates và backlog patch.
- Mỗi sprint hoặc maintenance cycle: kiểm thử và nâng cấp các nhánh phù hợp.
- Hằng quý: rà soát supported platforms, Java, database, Git, search, OS và plugin lifecycle.
- Trước mỗi major release: tạo kế hoạch staging, backup, test, communication và rollback riêng.

Đây là cadence nội bộ gợi ý. Nếu advisory yêu cầu hành động ngay, không chờ chu kỳ maintenance định kỳ.

## 19. Chuẩn bị trước khi nâng cấp

Trước khi chọn ngày maintenance, hoàn thành các kiểm tra:

### Xác định đường nâng cấp

- Ghi version/build hiện tại và version đích.
- Kiểm tra [upgrade guide](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-upgrade-guide-996641198.html).
- Kiểm tra [upgrade matrix](https://confluence.atlassian.com/bitbucketserver/upgrade-matrix-966065971.html).
- Kiểm tra release notes của version đích và các thay đổi trung gian cần chú ý.
- Kiểm tra End of Support announcements và supported platforms.

Atlassian nêu rằng có thể nâng cấp từ các version Bitbucket Data Center trước đó lên latest version mà không có một upgrade path bắt buộc chung; tuy vậy, các migration và version-specific requirements vẫn phải được kiểm tra.

### Kiểm tra app và customizations

1. Mở **Administration → Manage apps → Bitbucket update check**.
2. Chọn version đích và chạy compatibility check.
3. Đối chiếu app version trên Marketplace.
4. Kiểm tra custom plugins, scripts, hooks và REST integrations.
5. Kiểm tra app có phụ thuộc thư viện được Bitbucket export hay runtime plugin transformation không.
6. Với Bitbucket 11.0, kiểm tra yêu cầu Platform 9 và JDK 25 cho app nội bộ.
7. Xác nhận app vendor có bản Data Center tương thích.

Nếu app thiết yếu chưa tương thích, đánh giá khả năng trì hoãn upgrade hoặc tạm vô hiệu hóa app theo kế hoạch đã được business owner chấp thuận.

## 20. Staging và kiểm thử trước production

Atlassian khuyến nghị tạo staging copy của production và nâng cấp thử trước khi nâng cấp production.

### Tạo staging đại diện

- Dùng cùng Bitbucket version/build, database type, topology và Marketplace app versions.
- Bảo đảm có dữ liệu đại diện nhưng tuân thủ chính sách bảo vệ dữ liệu.
- Tách URL, DNS, webhook receiver, SMTP, CI endpoint và credentials khỏi production.
- Không để staging gửi email, trigger build hoặc gọi webhook thật ngoài ý muốn.
- Ghi lại thời gian nâng cấp, lỗi, log và mọi bước migration.

### Bộ kiểm thử sau staging upgrade

| Nhóm | Kiểm tra |
| --- | --- |
| Startup | Tất cả application nodes khởi động thành công. |
| Cluster | Node membership, load balancer và health checks ổn định. |
| Git | Clone, fetch, push qua SSH/HTTPS. |
| Repository | Branches, tags, refs và repository browsing. |
| PR/review | Mở PR, diff, comment, approval, merge checks và merge. |
| Permissions | Workspace/project/repository permissions và branch restrictions. |
| REST/API | API clients, authentication, pagination và response contracts. |
| Webhooks | Event delivery, signature validation và retry. |
| CI/CD | Bamboo/Jenkins integrations, build status và deployment links. |
| Marketplace apps | App load, UI modules, hooks, background jobs và permissions. |
| Search | OpenSearch connectivity và indexing. |
| Operations | Logs, metrics, monitoring, backup job và alerting. |

Chỉ chuyển sang production khi staging có kết quả rõ ràng, các lỗi nghiêm trọng đã xử lý và owner ký duyệt.

## 21. Backup, maintenance window và rollback

### Trước maintenance

- Tạo backup nhất quán của Bitbucket home và external database.
- Backup cấu hình cần thiết, TLS/SSH keys, `bitbucket.properties`, app inventory và customizations.
- Nếu dùng Mesh, xác nhận backup theo đúng quy trình của Mesh nodes.
- Kiểm tra checksum và khả năng đọc backup.
- Ghi restore point, người chịu trách nhiệm và thời gian dự kiến.
- Thông báo developer, reviewer, release manager và CI owners.
- Đóng băng thay đổi hoặc điều phối thời điểm push/merge theo maintenance plan.

### Rollback phải được định nghĩa trước

Không giả định chỉ cần cài lại binary cũ là có thể rollback. Upgrade có thể thay đổi database schema, home data và app state. Rollback plan cần xác định:

- Restore point của filesystem/database trước upgrade.
- Cách khôi phục installation và config.
- Cách quay lại load balancer/DNS.
- Tình trạng dữ liệu phát sinh trong maintenance window.
- Ai quyết định rollback và điều kiện kích hoạt.
- Cách xác minh Git refs, PR và permissions sau rollback.

Thử runbook restore trong staging trước khi sử dụng làm phương án khôi phục production.

## 22. Maintenance runbook cho cluster

Quy trình dưới đây tóm tắt các bước chính trong Atlassian upgrade guide; luôn làm theo hướng dẫn chi tiết của version đích và nền tảng triển khai.

1. Thông báo bắt đầu maintenance và ngăn traffic mới tới Bitbucket.
2. Cấu hình load balancer chuyển traffic ra khỏi Bitbucket.
3. Xác nhận backup và restore point trước upgrade đã sẵn sàng.
4. Dừng **tất cả application nodes** trong cluster theo hướng dẫn.
5. Tải đúng archive/package cho hệ điều hành.
6. Giải nén vào installation directory mới; không ghi đè nhầm installation directory cũ.
7. Cấu hình `BITBUCKET_HOME` trỏ đúng home hiện có.
8. Copy customizations cần thiết như service config, ports, external authentication và các file được Atlassian yêu cầu.
9. Cài version mới trên các node còn lại với cấu hình đồng nhất.
10. Khởi động các node **lần lượt từng node một** theo hướng dẫn Atlassian.
11. Kiểm tra cluster connectivity và trạng thái node trong Administration → Settings → Clustering.
12. Mở lại traffic sau khi smoke tests và health checks đạt.
13. Theo dõi logs, Git traffic, PR, webhook và CI sau maintenance.

### Mirrors

Nếu có Bitbucket mirrors hoặc mirror farm:

- Kiểm tra compatibility giữa primary và mirror version.
- Lập kế hoạch nâng cấp mirror theo trình tự trong upgrade guide.
- Sau khi upgrade, xác minh mirror đã được authorize và trở lại trạng thái Online/Synchronized.
- Không kết luận upgrade hoàn tất khi primary tốt nhưng mirrors chưa đồng bộ.

Nguồn: [Bitbucket Data Center upgrade guide](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-upgrade-guide-996641198.html).

## 23. Kiểm tra sau patch và đóng change

Sau khi triển khai, ghi bằng chứng cho từng môi trường và node.

### Xác minh version

- Lấy version/build từ System Information.
- Đối chiếu từng application node.
- Đối chiếu Mesh version nếu có.
- Kiểm tra Java runtime, database, Git và OpenSearch theo supported platforms.
- Kiểm tra Marketplace app versions và trạng thái enabled/disabled.

### Kiểm tra bảo mật

- Xác nhận fixed version khớp advisory.
- Chạy lại scanner hoặc version check nếu tổ chức sử dụng.
- Kiểm tra log để xác định các lỗi sau patch.
- Nếu advisory có dấu hiệu khai thác, thực hiện incident response; patch không tự chứng minh rằng instance chưa bị xâm nhập.
- Rotate credentials hoặc secrets nếu điều tra cho thấy có khả năng bị lộ.
- Lưu log và evidence theo chính sách bảo mật.

### Tiêu chí đóng ticket

Một patch ticket chỉ nên đóng khi:

1. Fixed version được triển khai trên mọi node liên quan.
2. Tất cả chức năng chính đã smoke test.
3. Cluster, mirrors và integrations hoạt động.
4. Không còn node hoặc môi trường bị bỏ sót.
5. Log/monitoring không có lỗi mới nghiêm trọng.
6. Rollback/backup evidence được lưu.
7. Owner kỹ thuật và business owner xác nhận.

## 24. Xử lý khi chưa thể patch ngay

Nếu advisory yêu cầu hành động ngay nhưng maintenance chưa thể thực hiện:

- Đọc mitigation trong advisory cụ thể; không tự tạo workaround dựa trên tên CVE.
- Hạn chế public exposure hoặc access path theo khuyến nghị Atlassian.
- Sử dụng WAF/network restrictions chỉ khi advisory hoặc security team xác nhận phù hợp.
- Tăng logging/monitoring và kiểm tra dấu hiệu bất thường.
- Ghi rõ owner, lý do trì hoãn, thời hạn xử lý và người phê duyệt.
- Không coi mitigation là fixed version; giữ ticket mở cho đến khi patch và verify.
- Nếu có dấu hiệu exploitation, chuyển sang incident response thay vì chỉ change ticket.

## 25. Quản lý Marketplace apps và custom integrations

Bitbucket Data Center có thể chạy Marketplace apps, custom plugins và tích hợp ngoài. Chúng cũng cần được quản lý vòng đời:

- Theo dõi release notes/security notices của vendor app.
- Xác nhận app được hỗ trợ trên version Bitbucket đích.
- Kiểm tra app permissions và quyền truy cập repository.
- Cập nhật app trong staging trước khi production.
- Đánh giá thư viện bundled trong custom app.
- Kiểm tra app có tương thích Java/JDK và Atlassian Data Center Platform của version mới không.
- Có thể tạm disable app không tương thích nếu business process cho phép; ghi rõ chức năng bị ảnh hưởng.
- Không cài app từ nguồn không xác minh hoặc bỏ qua chữ ký/validation chỉ để vượt lỗi upgrade.

Với Bitbucket 11.0, Platform 9 thay đổi cách đóng gói plugin và loại bỏ runtime plugin transformation. Đây là ví dụ cho thấy nâng cấp sản phẩm có thể buộc app nội bộ phải thay đổi build và dependency.

## 26. Ví dụ change register cho patch management

| ID | Notice/CVE | Affected version | Fixed version | Priority | Owner | Deadline nội bộ | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- |
| BB-SEC-001 | CVE-2026-21589 | 10.5.0 / 10.2.0 / 9.4.x trước fixed | 10.5.1 / 10.2.8 / 9.4.26 (mốc fixed ban đầu) | P0/P1 theo exposure | Platform team | Theo advisory | Version, logs, change ID |
| BB-SEC-002 | Dec 2026 Security Bulletin | 10.5.0–10.5.2 | 10.5.3–10.5.4 | P1/P2 | Bitbucket owner | Trước maintenance kế tiếp | System Information |
| BB-SEC-003 | Dec 2026 Security Bulletin | 10.2.0–10.2.9 LTS | 10.2.10–10.2.11 LTS | P1/P2 | Bitbucket owner | Trước maintenance kế tiếp | System Information |
| BB-LIFE-001 | EoS 9.4 | 9.4.x | Nhánh còn hỗ trợ | P1 | Platform architect | Trước/khẩn sau EoS | Upgrade plan |
| BB-UPG-001 | Platform 11.0 | 10.x | 11.0 | Theo change plan | DevEx + Ops | Theo roadmap | Staging report |

Các hàng trên là ví dụ đào tạo. Fixed versions trong từng advisory là mốc tại ngày công bố; khi xử lý thật phải kiểm tra bulletin mới nhất. Không sử dụng bảng mẫu như trạng thái thực tế của hệ thống.

## 27. Bài thực hành

**Bối cảnh:** Tổ chức `acme-dev` đang chạy Bitbucket Data Center 10.5.2 trên cluster ba node. Họ có Marketplace apps, custom plugin, Jenkins integration, OpenSearch và một số Git mirrors. Security team gửi thông báo về December 2026 Security Bulletin.

### Phần A — Triage bulletin

1. Mở December 9 2026 Security Bulletin.
2. Xác định 10.5.2 có nằm trong affected range không.
3. Ghi fixed versions cho nhánh 10.5.
4. Xác định ngày release notes của 10.5.4.
5. Lập kế hoạch kiểm thử app, custom plugin, Jenkins, mirrors và cluster trước maintenance.
6. Viết tiêu chí đóng ticket và bằng chứng version của cả ba node.

### Phần B — Xử lý instance EoS

Một instance khác đang chạy Bitbucket 9.4.29 vào ngày 15/12/2026.

1. Nhánh 9.4 đã qua EoS chưa?
2. Vì sao không nên tiếp tục chờ patch mới cho 9.4?
3. Lập phương án chuyển sang nhánh còn hỗ trợ.
4. Chọn LTS hay feature release và giải thích trade-off.
5. Xác định Java, database, Git, search và app compatibility cần kiểm tra.

### Phần C — Lập kế hoạch lên 11.0

1. Xác định Java runtime hiện tại có tương thích Java 25 không.
2. Kiểm tra app có phụ thuộc runtime plugin transformation không.
3. Kiểm tra dependency của custom app có cần bundle riêng không.
4. Tạo staging copy và chạy upgrade test.
5. Xác định maintenance window vì platform release có breaking changes.
6. Lập backup, rollback, node upgrade order và smoke tests.

### Phần D — Câu hỏi tự kiểm tra

1. CVE và CVSS khác nhau như thế nào?
2. Monthly Security Bulletin khác Critical Security Advisory ra sao?
3. Vì sao CVSS 9.8 của dependency không tự động có nghĩa Bitbucket có cùng mức rủi ro thực tế?
4. Fixed version trong một advisory có thể đã cũ khi bulletin mới phát hành không?
5. Nhánh Bitbucket 9.4 hết hỗ trợ ngày nào?
6. Bitbucket 10.2 có phải LTS không và EoS ngày nào?
7. Bitbucket Data Center có nằm trong Data Center EOL ngày 28/03/2029 không?
8. Bitbucket 11.0 yêu cầu Java version nào?
9. 11.0 bỏ hỗ trợ Java version nào?
10. Vì sao phải kiểm tra Marketplace apps trước platform upgrade?
11. Khi nào cluster có thể no-downtime upgrade theo hướng dẫn?
12. Vì sao cần staging trước production?
13. Những dữ liệu nào cần backup trước upgrade?
14. Khi nào mitigation không còn đủ và cần incident response?
15. Điều kiện nào để đóng patch ticket?

**Gợi ý:** (1) CVE là ID, CVSS là thang điểm severity; (2) bulletin định kỳ, critical advisory có thể ngoài lịch; (3) phải xét cách dependency được sử dụng; (4) có; (5) 03/12/2026; (6) 10.2 LTS, EoS 03/03/2028; (7) không; (8) Java 25; (9) Java 21; (10) Platform 9 thay đổi plugin packaging/runtime; (11) bug-fix update tiếp theo trong điều kiện được hỗ trợ; (12) giảm rủi ro và phát hiện incompatibility; (13) home, database, config, keys, app inventory; (14) khi có dấu hiệu khai thác hoặc không thể kiểm soát rủi ro bằng mitigation; (15) mọi node đã patch, smoke tests pass và có evidence.

## 28. Checklist quản lý bản vá và vòng đời

- [ ] Có inventory đầy đủ version/build của mọi Bitbucket instance và node.
- [ ] Theo dõi Security Advisories & Bulletins của Atlassian.
- [ ] Có owner đọc và triage advisory khẩn cấp.
- [ ] Có lịch rà soát monthly bulletin và release notes.
- [ ] CVE được đối chiếu với affected versions và fixed versions.
- [ ] Đánh giá CVSS cùng exposure, exploitability và business impact.
- [ ] Có inventory Marketplace apps và custom plugins.
- [ ] Có inventory Java, Git, database, OpenSearch, OS và Mesh.
- [ ] Đã biết ngày EoS của nhánh hiện tại.
- [ ] Không tiếp tục lập kế hoạch dài hạn trên nhánh đã EoS.
- [ ] Phân biệt version EoS với product EOL.
- [ ] Có maintenance calendar và emergency change process.
- [ ] Có staging copy đại diện production.
- [ ] Có backup/rollback plan trước khi upgrade.
- [ ] Đã kiểm tra supported platforms và upgrade matrix.
- [ ] Đã kiểm tra app compatibility và customizations.
- [ ] Đã thông báo người dùng và CI/release owners.
- [ ] Có version verification trên tất cả nodes.
- [ ] Có smoke tests cho Git, PR, permissions, webhook và CI.
- [ ] Có evidence và owner sign-off trước khi đóng ticket.

## 29. Tài liệu Atlassian tham khảo

1. [Security Advisories & Bulletins](https://confluence.atlassian.com/security/public-security-advisories-1236937381.html) — nguồn advisory khẩn cấp và monthly security bulletins.
2. [CVE-2026-21589 — Arbitrary File Access Vulnerability](https://confluence.atlassian.com/security/cve-2026-21589-arbitrary-file-access-vulnerability-impacts-multiple-products-1870495748.html) — ví dụ advisory, affected versions, fixed versions và mitigation.
3. [November 17 2026 Security Bulletin](https://confluence.atlassian.com/security/security-bulletin-november-17-2026-1874690748.html) — ví dụ affected/fixed versions cho các nhánh Bitbucket.
4. [December 9 2026 Security Bulletin](https://confluence.atlassian.com/security/security-bulletin-december-9-2026-1904017739.html) — bulletin mới nhất được đối chiếu trong bài.
5. [Bitbucket Data Center release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-release-notes-872139866.html) — tổng hợp version và resolved issues.
6. [Bitbucket Data Center 11.0 release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-11-0-release-notes-1904149891.html) — Platform 9, Java 25, app compatibility và breaking changes.
7. [Bitbucket Data Center upgrade guide](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-upgrade-guide-996641198.html) — staging, backup, cluster stop/start và maintenance.
8. [Supported platforms](https://confluence.atlassian.com/bitbucketserver/supported-platforms-776640981.html) — runtime, database, OS, Git và search support matrix.
9. [End of support announcements](https://confluence.atlassian.com/bitbucketserver/end-of-support-announcements-776640855.html) — thay đổi support của Git, Java, database và search.
10. [Atlassian End of Support Policy](https://confluence.atlassian.com/support/atlassian-support-end-of-life-policy-201851003.html) — thời hạn hỗ trợ từng nhánh Bitbucket và chính sách hai năm.
11. [Atlassian Data Center End of Life](https://www.atlassian.com/licensing/data-center-end-of-life) — phân biệt sản phẩm Data Center bị EOL với Bitbucket Data Center.
12. [Bitbucket 8.19 release notes — LTS and security bug fix policy](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-8-19-release-notes-1354498386.html) — LTS, security bug fixes và SBOM.
13. [Atlassian Marketplace](https://marketplace.atlassian.com/) — kiểm tra app compatibility và phiên bản của nhà cung cấp.
14. [Atlassian Vulnerability Disclosure Portal](https://www.atlassian.com/trust/data-protection/vulnerabilities) — tra cứu CVE và disclosure đã công bố.
15. [Atlassian Security Bug Fix Policy](https://www.atlassian.com/trust/security/bug-fix-policy) — chính sách và SLO xử lý security bug fixes.

## Tổng kết

Quản lý bản vá Bitbucket Data Center là một quy trình liên tục: **theo dõi advisory và bulletin, đối chiếu CVE với inventory, chọn fixed version còn hỗ trợ, thử trong staging, triển khai theo maintenance plan và xác minh mọi node**. Hãy phân biệt LTS với feature release, version EoS với product EOL, và bug-fix update với platform upgrade. Tại mốc 15/12/2026, Bitbucket 11.0 là platform release mới nhất, 10.2 là LTS và 9.4 đã hết hỗ trợ; Bitbucket Data Center không nằm trong đợt product EOL Data Center ngày 28/03/2029. Các mốc này phải được kiểm tra lại trên trang Atlassian chính thức trước mỗi lần thay đổi production.
