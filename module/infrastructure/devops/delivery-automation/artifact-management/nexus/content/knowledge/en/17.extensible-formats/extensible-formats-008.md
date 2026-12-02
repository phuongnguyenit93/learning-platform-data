# Phân biệt khả năng tích hợp chính thức với plugin cộng đồng

## 1. Vì sao cần phân biệt mức hỗ trợ?

Sonatype Nexus Repository là nền tảng quản lý artifact phục vụ build và phát hành. Tổ chức có thể dùng các repository format được sản phẩm cung cấp, API, webhook hoặc tích hợp với công cụ CI/CD; trong một số trường hợp còn cân nhắc plugin hoặc extension do bên thứ ba phát triển.

Tuy nhiên, **cài được một plugin không đồng nghĩa plugin được Sonatype hỗ trợ chính thức**. Hai cách triển khai có thể cho cùng kết quả trước mắt nhưng khác nhau về nguồn phát hành, cam kết tương thích, chu kỳ vá lỗi, trách nhiệm hỗ trợ, khả năng nâng cấp và rủi ro bảo mật.

Bài học trong chương **Định dạng mở rộng** giúp bạn:
1. Phân biệt tính năng tích hợp sẵn, định dạng/tích hợp được nhà cung cấp hỗ trợ và plugin cộng đồng.
2. Đọc đúng tuyên bố hỗ trợ theo sản phẩm, phiên bản, edition và nền tảng.
3. Đánh giá nguồn gốc, quyền hạn, dependency, bảo mật và bảo trì của plugin.
4. Thiết kế quy trình kiểm chứng plugin trong môi trường staging trước production.
5. Quản lý cài đặt, nâng cấp, rollback và vòng đời plugin.
6. Chọn cách tích hợp phù hợp với yêu cầu vận hành Nexus Repository.

**Phạm vi:** Nội dung áp dụng cho việc mở rộng/tích hợp quanh Sonatype Nexus Repository. Khả năng plugin, API, repository format và chính sách hỗ trợ thay đổi theo phiên bản/edition. Ví dụ tên plugin và hệ thống bên dưới mang tính minh họa; cần kiểm tra tài liệu và danh sách tương thích chính thức của đúng phiên bản trước khi triển khai.

## 2. Ba nhóm cần phân biệt

Không nên gom mọi khả năng mở rộng vào một nhóm “plugin”. Trong thực tế có ba nhóm chính:

| Nhóm | Bản chất | Ai chịu trách nhiệm chính? | Cách đánh giá |
| --- | --- | --- | --- |
| **Tính năng tích hợp sẵn** | Có trong bản Nexus/edition đang dùng, được cấu hình qua UI, REST API hoặc cơ chế sản phẩm công bố | Sonatype theo phạm vi sản phẩm và hợp đồng | Product documentation, edition, version, release notes |
| **Tích hợp/extension được nhà cung cấp hỗ trợ** | Cơ chế hoặc thành phần được Sonatype công bố hỗ trợ, có điều kiện và giới hạn cụ thể | Sonatype trong phạm vi tuyên bố hỗ trợ | Support matrix, compatibility, support policy |
| **Plugin cộng đồng/third-party** | Mã hoặc gói do cá nhân, tổ chức khác phát hành; không mặc nhiên thuộc support contract của Nexus | Publisher, maintainer hoặc đội nội bộ nhận vận hành | Source, release history, security, compatibility và ownership |

Cách phân loại phải dựa trên **tuyên bố hỗ trợ có thể kiểm chứng**, không dựa vào việc plugin xuất hiện trên GitHub, được chia sẻ trong diễn đàn hay hoạt động trên một máy thử nghiệm.

Một tính năng có thể được hỗ trợ chính thức trong phiên bản/edition này nhưng không có ở edition khác. Một plugin bên thứ ba có thể được một vendor khác hỗ trợ theo hợp đồng riêng, nhưng điều đó không tự biến nó thành plugin được Sonatype hỗ trợ.

## 3. “Chính thức” có nghĩa là gì?

Một khả năng được xem là chính thức trong phạm vi vận hành khi nhà cung cấp có tài liệu công bố rõ:
- Sản phẩm và edition áp dụng.
- Phiên bản tối thiểu/tối đa hoặc ma trận tương thích.
- Cách cấu hình, cài đặt, vận hành và nâng cấp.
- Các giới hạn, điều kiện và tính năng không được hỗ trợ.
- Kênh báo lỗi và phạm vi hỗ trợ thương mại/kỹ thuật.
- Trách nhiệm khi có lỗi hoặc cần hotfix.

Cần phân biệt thêm:

- **Có trong sản phẩm:** tính năng được đóng gói sẵn, không yêu cầu nạp plugin bên ngoài.
- **Được hỗ trợ:** nhà cung cấp chấp nhận xử lý theo phạm vi chính sách/hợp đồng.
- **Được khuyến nghị:** nhà cung cấp hướng người dùng tới một cách thiết kế, nhưng vẫn cần xem chính xác điều kiện.
- **Được chứng nhận/tương thích:** một thành phần hoặc phiên bản đã qua kiểm tra theo chương trình cụ thể; không nhất thiết mọi cấu hình tùy biến đều được hỗ trợ.
- **Có thể chạy:** quan sát thực tế trên một môi trường, không phải cam kết hỗ trợ.

Không suy rộng câu “plugin compatible with Nexus” thành “Sonatype sẽ xử lý mọi lỗi của plugin”.

## 4. Plugin cộng đồng là gì và trách nhiệm thuộc về ai?

Plugin cộng đồng/third-party thường được phát triển độc lập để bổ sung format, thay đổi workflow, kết nối hệ thống hoặc thêm hành vi quản trị. Nguồn có thể là repository công khai, tổ chức vendor, dự án nội bộ hoặc cá nhân maintainer.

Một plugin có thể hữu ích, nhưng tổ chức cần tự trả lời:
- Ai phát hành binary và source?
- Ai review code, dependency và bản dựng?
- Ai theo dõi CVE, issue và release?
- Ai xác minh plugin tương thích sau khi nâng cấp Nexus?
- Ai chịu trách nhiệm khi plugin làm Nexus không khởi động hoặc gây lỗi dữ liệu?
- Ai có quyền phát hành bản vá khẩn cấp?
- Nếu maintainer ngừng hoạt động, tổ chức có thể fork/duy trì không?

Nếu không có support contract với publisher, đội vận hành sử dụng plugin thường phải nhận phần lớn trách nhiệm tích hợp, kiểm thử và khắc phục. Không nên để một plugin quan trọng vận hành production mà không có owner và kế hoạch bảo trì.

## 5. Ma trận so sánh khi ra quyết định

| Tiêu chí | Tích hợp sẵn / chính thức | Plugin cộng đồng |
| --- | --- | --- |
| Tương thích Nexus | Theo version/edition được công bố | Phải xác minh từ publisher và kiểm thử nội bộ |
| Tài liệu | Theo product documentation/support | Có thể đầy đủ hoặc chỉ có README |
| Security advisory | Theo quy trình nhà cung cấp | Phụ thuộc maintainer và chính sách dự án |
| Release cadence | Theo vòng đời sản phẩm | Tùy publisher |
| Nâng cấp Nexus | Có hướng dẫn/ma trận trong phạm vi hỗ trợ | Có thể phải chờ plugin release hoặc tự sửa |
| Hỗ trợ sự cố | Theo hợp đồng và phạm vi sản phẩm | Publisher/community hoặc đội nội bộ |
| Source/binary provenance | Theo quy trình phát hành sản phẩm | Phải kiểm chứng riêng |
| Khả năng tùy biến | Theo API/configuration được công bố | Có thể linh hoạt nhưng tăng chi phí duy trì |
| Rollback | Theo hướng dẫn sản phẩm | Phải thiết kế và thử riêng |
| Tổng chi phí | Có thể gắn với subscription/edition | Có thể không mất license nhưng phát sinh engineering và vận hành |

Không có lựa chọn mặc định tốt cho mọi tổ chức. Plugin cộng đồng có thể phù hợp với nhu cầu thử nghiệm hoặc trường hợp có owner kỹ thuật mạnh. Với thành phần nằm trên đường phát hành quan trọng, yêu cầu audit/compliance hoặc xử lý dữ liệu nhạy cảm, tiêu chuẩn bằng chứng và kế hoạch hỗ trợ phải cao hơn.

## 6. Xác minh tuyên bố tương thích với đúng Nexus version

### 6.1. Lập ma trận phiên bản

Trước khi tải plugin, ghi rõ nền tảng mục tiêu:

```text
Nexus product:       Nexus Repository
Nexus edition:       Edition đang sử dụng
Nexus version:       X.Y.Z
Java/runtime:        Theo yêu cầu của version Nexus
OS/container image:  Nền tảng triển khai
Database/storage:    Theo kiến trúc instance
Plugin version:      A.B.C
Plugin API target:   Theo tài liệu publisher
```

Không chỉ so sánh major version. Plugin có thể phụ thuộc API nội bộ hoặc runtime thay đổi ở patch/minor release. Cần xác minh:
- Plugin tuyên bố hỗ trợ đúng Nexus version.
- Runtime/Java dependency tương thích.
- Plugin có được build cho đúng plugin API/SPI không.
- Các thư viện phụ thuộc không xung đột với thư viện Nexus.
- Edition/license có cho phép tính năng được dùng không.
- Có giới hạn về cluster, HA, blob store hoặc repository format không.

Một thử nghiệm trên Nexus version cũ không xác nhận plugin chạy an toàn trên bản mới.

### 6.2. Đọc release notes và support matrix

Ưu tiên nguồn chính thức của sản phẩm để xác định tính năng có sẵn, API được công bố, repository format và thay đổi tương thích. Với plugin bên ngoài, đọc release notes của plugin và xem liệu maintainer có công bố phiên bản Nexus được kiểm tra.

Nếu không có support matrix:
- Hỏi publisher về version Nexus đã test.
- Xem CI/test workflow của dự án nếu công khai.
- Kiểm tra ngày release gần nhất và issue tương thích còn mở.
- Tự chạy test matrix trong staging.
- Ghi rõ mức bằng chứng còn thiếu trước khi quyết định production.

Không tự tạo kết luận “supported” khi chỉ có một issue comment hoặc người dùng báo chạy thành công.

## 7. Đánh giá nguồn gốc và chuỗi cung ứng của plugin

Plugin chạy trong hoặc gần Nexus có thể có quyền truy cập rộng tới filesystem, network, repository metadata, credentials hoặc process runtime tùy API và cách đóng gói. Vì vậy cần xem plugin như một phần mềm production có bề mặt tấn công.

Checklist nguồn gốc:

1. **Publisher:** xác minh tổ chức/tài khoản phát hành, lịch sử duy trì và kênh liên lạc.
2. **Source repository:** có source tương ứng binary không; license rõ không; ai review thay đổi?
3. **Release artifact:** tải từ kênh chính thức của publisher; kiểm checksum/signature nếu có.
4. **Build provenance:** binary được build từ commit/tag nào, CI nào, dependency nào?
5. **Dependencies:** kiểm tra SBOM, thư viện transitive, version pin và license.
6. **Security:** xem CVE/advisory, issue bảo mật, quy trình disclosure và lịch vá.
7. **Permissions:** plugin cần quyền gì; có kết nối ra ngoài hoặc đọc secret không?
8. **Maintenance:** ngày release cuối, tốc độ phản hồi issue và kế hoạch tương thích Nexus tiếp theo.

Không dùng binary được chia sẻ qua chat, file hosting không xác minh hoặc mirror không có nguồn phát hành đáng tin. Không tắt antivirus, signature check hay policy của hệ thống chỉ để cài một plugin.

### 7.1. License và quyền sử dụng

Kiểm tra license của plugin và dependency trước khi đưa vào doanh nghiệp. “Open source” không có nghĩa được phép dùng tùy ý trong mọi sản phẩm; cần xem điều khoản phân phối, sửa đổi, attribution, copyleft và nghĩa vụ cung cấp source nếu áp dụng. Nếu plugin chứa dependency có license không tương thích với policy nội bộ, chuyển sang legal/security review trước khi triển khai.

## 8. Chọn cơ chế tích hợp phù hợp trước khi chọn plugin

Không phải mọi yêu cầu tích hợp đều cần plugin. Đánh giá lần lượt:

| Nhu cầu | Cơ chế nên xem xét trước |
| --- | --- |
| Tạo/quản lý repository | UI và REST API được Nexus công bố |
| Tự động publish/consume artifact | Client chuẩn của format và endpoint repository |
| CI/CD pipeline | Plugin/step của hệ thống CI hoặc gọi CLI/API |
| Nhận sự kiện/notification | Webhook hoặc event mechanism nếu version hỗ trợ |
| Đồng bộ identity | LDAP/SAML/OIDC/realm hoặc integration được công bố theo edition |
| Báo cáo/quan sát | API, logs, metrics và monitoring được hỗ trợ |
| Format chưa được hỗ trợ sẵn | Kiểm tra format chính thức, roadmap hoặc giải pháp repository chuyên biệt; sau đó mới đánh giá plugin |

Dùng API/CLI được công bố thường giảm sự phụ thuộc vào plugin nạp trong process Nexus. Tuy nhiên API cũng có versioning, authentication và compatibility requirements; phải dùng endpoint/documentation đúng phiên bản, không coi API nội bộ chưa công bố là hợp đồng ổn định.

Nếu cần một format mới, hãy xác định liệu Nexus đã hỗ trợ format đó ở edition/version khác hay không, hoặc có một repository manager chuyên dụng phù hợp hơn. Plugin cộng đồng chỉ là một phương án sau khi đánh giá support và lifecycle.

## 9. Quy trình đánh giá plugin trong sandbox

Không thử plugin mới trực tiếp trên production. Quy trình tham khảo:

```mermaid
flowchart TD
    R["Yêu cầu tích hợp"] --> A["Kiểm tra tính năng/API chính thức"]
    A --> B{"Có đáp ứng?"}
    B -- Có --> C["Dùng cơ chế chính thức"]
    B -- Không --> D["Đánh giá plugin bên ngoài"]
    D --> E["Source, publisher, license, security"]
    E --> F{"Bằng chứng đạt?"}
    F -- Không --> X["Từ chối hoặc yêu cầu thêm bằng chứng"]
    F -- Có --> G["Staging đúng Nexus version/edition"]
    G --> H["Functional + security + upgrade tests"]
    H --> I{"Đạt acceptance?"}
    I -- Không --> Y["Gỡ/rollback sandbox, ghi blocker"]
    I -- Có --> J["Phê duyệt owner, support và rollback"]
    J --> K["Triển khai có change control"]
    K --> L["Monitor và review định kỳ"]
```

### 9.1. Chuẩn bị staging

Staging nên tương đồng production ở các yếu tố quan trọng:
- Cùng Nexus version/edition và Java/runtime.
- Cùng kiểu triển khai (standalone/cluster) nếu liên quan.
- Cùng loại repository format cần tích hợp.
- Blob store và database tương đương về loại, nhưng dùng dữ liệu thử.
- Network egress, TLS, identity và authentication gần giống production.
- Backup/snapshot trước khi cài.
- Tạo test repository và package không nhạy cảm.

Không clone nguyên production credentials hoặc dữ liệu nhạy cảm sang staging nếu chưa có biện pháp bảo vệ phù hợp.

### 9.2. Kiểm thử chức năng và lỗi

Tạo bộ test theo yêu cầu plugin:
- Cài đặt/khởi động và trạng thái plugin.
- Hành vi với repository format cần dùng.
- Upload/download/list/search theo use case.
- Quyền read/write và anonymous access.
- Xử lý lỗi network, timeout, upstream unavailable.
- Hiệu năng khi nhiều request đồng thời.
- Log, metrics và thông tin audit.
- Hành vi khi Nexus restart hoặc node failover nếu kiến trúc có HA.
- Data integrity và khả năng khôi phục.
- Không làm hỏng repository khác hoặc REST API hiện hữu.

Kiểm thử âm tính cũng quan trọng: user không có quyền phải bị từ chối; request sai format/path phải thất bại an toàn; lỗi upstream không được trả artifact không rõ nguồn.

## 10. Cài đặt và quản lý plugin có kiểm soát

Cơ chế cài plugin có thể khác giữa plugin framework, edition và Nexus version. Chỉ làm theo hướng dẫn được publisher/Nexus công bố cho đúng bản. Không suy ra đường dẫn plugin directory, lệnh cài hoặc tham số JVM từ một bài blog cũ.

Trước khi cài:
- Đã xác minh publisher, binary, checksum/signature và license.
- Đã xác nhận compatibility matrix.
- Đã lưu bản cấu hình và backup theo quy trình Nexus.
- Có cửa sổ thay đổi và người có quyền admin.
- Đã thống nhất cách theo dõi log và điều kiện dừng.
- Có kế hoạch gỡ/rollback được thử trên staging.

Trong quá trình cài:
1. Dùng tài khoản admin được phân công.
2. Lấy artifact từ nguồn phát hành đã xác minh.
3. Thực hiện đúng bước cài đặt cho version.
4. Restart/reload chỉ khi tài liệu yêu cầu; đánh giá ảnh hưởng availability.
5. Xem startup log, plugin state và error/warning.
6. Thử use case tối thiểu trên repository sandbox.
7. Lưu version, checksum, thời gian, người thực hiện và kết quả.

Không chép jar/plugin vào thư mục tùy ý hoặc thay đổi classpath nội bộ nếu tài liệu không yêu cầu. Việc sửa trực tiếp thư viện Nexus có thể làm mất khả năng hỗ trợ và khiến nâng cấp khó dự đoán.

## 11. Nâng cấp Nexus và plugin

Hai vòng đời phải được phối hợp:
- Nexus Repository có version/edition release riêng.
- Plugin có release riêng và compatibility riêng.

Không nâng Nexus production rồi mới hy vọng plugin hiện tại tương thích. Trước mỗi lần nâng cấp:
1. Kiểm tra ma trận Nexus version mới với plugin version hiện tại.
2. Kiểm tra plugin release mới có yêu cầu runtime/API khác không.
3. Đọc release notes, deprecated API và migration note.
4. Chạy upgrade rehearsal trên staging với bản sao dữ liệu thích hợp.
5. Kiểm repository, upload/download, permission, performance và recovery.
6. Quyết định nâng plugin trước, nâng Nexus trước hay gỡ plugin dựa trên hướng dẫn tương thích.
7. Ghi kết quả, owner và điều kiện rollback.

Nếu publisher chưa xác nhận phiên bản Nexus sắp dùng, xem đây là **rủi ro chưa giải quyết**. Có thể trì hoãn nâng cấp, thay plugin, tự duy trì fork hoặc loại bỏ tính năng tùy mức độ quan trọng; cần có quyết định được phê duyệt.

## 12. Rollback và khôi phục khi plugin gây lỗi

Rollback không chỉ là xóa file plugin. Plugin có thể đã:
- Thay đổi cấu hình hoặc repository metadata.
- Tạo database schema/data.
- Ghi artifact hoặc metadata theo format riêng.
- Thêm scheduled task, listener hoặc background job.
- Tạo side effect trên upstream hoặc hệ thống ngoài.

Vì vậy, trước khi triển khai phải hiểu plugin có migration/data side effect hay không và xác định cách quay lui được publisher hỗ trợ.

Một kế hoạch rollback gồm:
- Phiên bản Nexus/plugin trước thay đổi.
- Backup nhất quán database, blob store và cấu hình theo phương pháp hỗ trợ.
- Snapshot/staging evidence và test restore.
- Cách disable/uninstall plugin được tài liệu chỉ định.
- Xử lý dữ liệu do plugin tạo ra.
- Kiểm tra repository sau rollback.
- Người quyết định dừng và người thực hiện khôi phục.

Không restore riêng database hoặc blob store theo cách phá vỡ tính nhất quán. Không xóa plugin binary rồi giả định mọi side effect đã biến mất. Nếu plugin làm Nexus không khởi động, dùng recovery procedure đã thử và hỗ trợ bởi tài liệu; nếu chưa có, escalte theo support/incident plan của tổ chức.

## 13. Vận hành, quan sát và quản lý vòng đời

Plugin production cần owner và quy trình tương tự một dịch vụ phụ thuộc quan trọng.

| Nội dung | Việc cần quản lý |
| --- | --- |
| Ownership | Đội phụ trách, contact và người duyệt nâng cấp |
| Version inventory | Nexus version, plugin version, checksum, source |
| Compatibility | Ma trận version và ngày kiểm tra gần nhất |
| Security | CVE/advisory, dependency, patch SLA |
| Health | Startup status, error logs, latency, thread/resource usage |
| Change | Cài, cấu hình, nâng cấp, gỡ và audit |
| Backup/recovery | Side effect, dữ liệu, restore test |
| Support | Publisher, hợp đồng, escalation path |
| End of life | Maintainer bỏ dự án, thay thế hoặc retire plugin |

Theo dõi Nexus log để phát hiện class-loading errors, plugin startup failures, API exceptions, thread leak, tăng CPU/heap và request latency. Không nên chỉ giám sát endpoint HTTP của Nexus; plugin có thể gây lỗi một tính năng trong khi health endpoint chung vẫn trả OK.

Định kỳ rà soát:
- Plugin còn cần thiết không?
- Publisher còn phát hành và xử lý security issue không?
- Nexus version sắp nâng có được hỗ trợ không?
- Có cơ chế tích hợp chính thức thay thế không?
- Dependency có CVE hoặc license thay đổi không?
- Có thể gỡ plugin mà không mất dữ liệu/workflow quan trọng không?

## 14. Ví dụ ra quyết định

### Tình huống A: Có REST API chính thức

Đội muốn tự động tạo repository và cập nhật quyền bằng một plugin tùy biến.

**Cách xử lý:** Trước tiên kiểm tra REST API/UI được Nexus công bố cho version/edition. Nếu đáp ứng yêu cầu, dùng API và authentication được hỗ trợ thay vì nạp code vào process Nexus. Plugin chỉ đáng xem xét khi có nhu cầu không thể đáp ứng bằng API và có owner vận hành.

### Tình huống B: Plugin community chỉ hỗ trợ Nexus cũ

Plugin format mới hoạt động trên Nexus staging cũ, nhưng tổ chức đang chuẩn bị nâng Nexus.

**Cách xử lý:** Không suy ra tương thích ở version mới. Yêu cầu publisher xác nhận matrix; nếu không có, thử staging đúng version đích, kiểm API/runtime và có phương án thay thế. Không đưa plugin vào production upgrade khi chưa có bằng chứng.

### Tình huống C: Binary có trên kho chia sẻ nhưng thiếu source/checksum

Một nhóm gửi file plugin jar qua chat và nói đã dùng ổn.

**Cách xử lý:** Không cài vào Nexus. Yêu cầu source/release từ publisher, provenance và checksum/signature đáng tin cậy. Nếu không xác minh được nguồn gốc, từ chối sử dụng hoặc tổ chức phải thực hiện review/build nội bộ theo quy trình supply-chain.

### Tình huống D: Plugin không có maintainer hoạt động

Plugin cộng đồng đáp ứng chức năng nhưng release cuối đã lâu và issue bảo mật không được phản hồi.

**Cách xử lý:** Đánh giá rủi ro maintenance và khả năng tự fork. Nếu plugin nằm trên đường phát hành quan trọng, không tiếp tục phụ thuộc mà không có owner nội bộ, kế hoạch vá và kiểm thử tương thích. Xem API/tính năng chính thức hoặc giải pháp khác.

### Tình huống E: Plugin cần quyền quá rộng

Plugin yêu cầu truy cập toàn bộ filesystem, credentials và network nhưng chỉ cần đọc metadata một repository.

**Cách xử lý:** Yêu cầu publisher giải thích quyền và luồng dữ liệu. Nếu không thể thu hẹp hoặc cô lập quyền theo cách được hỗ trợ, đánh giá là rủi ro cao; không cấp quyền rộng trên production chỉ để tiện triển khai.

### Tình huống F: Plugin cài được nhưng Nexus restart lỗi

Sau khi cài, Nexus không khởi động hoặc log có class-loading/API errors.

**Cách xử lý:** Dừng rollout, theo recovery/rollback plan đã thử, thu thập log và version inventory. Không tiếp tục cài thêm plugin hoặc sửa classpath bằng phỏng đoán. Nếu không phục hồi được theo runbook, escalte tới publisher hoặc support channel phù hợp.

## 15. Checklist trước khi chấp thuận plugin cộng đồng

- [ ] Đã kiểm tra tính năng tích hợp sẵn và API chính thức trước.
- [ ] Publisher và source repository được xác minh.
- [ ] Binary lấy từ kênh phát hành tin cậy; checksum/signature/provenance được kiểm tra khi có.
- [ ] License của plugin và dependency được phê duyệt.
- [ ] Nexus edition/version, runtime và plugin API nằm trong matrix đã kiểm chứng.
- [ ] Có lịch sử release, maintainer và quy trình security response.
- [ ] Dependency/SBOM và CVE đã được rà soát.
- [ ] Quyền plugin cần là tối thiểu và phù hợp.
- [ ] Functional, negative, performance, HA/restart và data integrity tests đạt trên staging.
- [ ] Đã thử cài/nâng/gỡ trên môi trường đại diện.
- [ ] Backup/restore và rollback đã được diễn tập.
- [ ] Có owner nội bộ, support/escalation path và patch plan.
- [ ] Có inventory, monitoring và lịch review vòng đời.
- [ ] Thay đổi production được duyệt và có cửa sổ triển khai.

## 16. Kết luận

Tích hợp sẵn hoặc được Sonatype hỗ trợ chính thức đem lại tài liệu, điều kiện tương thích và phạm vi hỗ trợ có thể xác minh theo version/edition và hợp đồng. Plugin cộng đồng có thể mở rộng khả năng của Nexus, nhưng tổ chức cần tự đánh giá nguồn gốc, license, bảo mật, dependency, compatibility, maintenance và trách nhiệm xử lý sự cố.

Hãy kiểm tra cơ chế UI/API/tích hợp chính thức trước; chỉ chọn plugin bên ngoài khi có lý do rõ ràng, publisher tin cậy, ma trận tương thích, staging test, owner và rollback plan. Với thành phần ảnh hưởng tới lưu trữ hoặc phân phối artifact, **“cài được” chỉ là bước đầu; khả năng duy trì, nâng cấp và phục hồi mới quyết định plugin có phù hợp production hay không**.

