# Thiết lập tài khoản phát triển và phân quyền nhóm theo nhu cầu

> **Chương:** Môi trường phát triển  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá khi nào nên chọn giải pháp đa nền tảng.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt tài khoản **chủ sở hữu pháp lý**, tài khoản **thành viên nhóm**, tài khoản **tự động hóa** và quyền trên các dịch vụ liên quan đến phát hành ứng dụng.
2. Lập kế hoạch đăng ký, xác minh và vận hành tài khoản phát triển Android qua **Google Play Console**, iOS qua **Apple Developer Program** và **App Store Connect**.
3. Thiết kế ma trận phân quyền cho lập trình viên, QA, người phát hành, quản lý sản phẩm, tài chính và nhà thầu theo nguyên tắc **đặc quyền tối thiểu**.
4. Giải thích phạm vi của khóa ký, chứng chỉ, hồ sơ cấp phép, tài khoản dịch vụ và bí mật dùng trong CI/CD.
5. Xây dựng quy trình mời thành viên, kiểm tra quyền định kỳ, thu hồi quyền khi rời nhóm và xử lý sự cố mất quyền truy cập.
6. Áp dụng các nguyên tắc đó cho một nhóm phát triển ứng dụng Android/iOS có môi trường thử nghiệm và phát hành production riêng biệt.

## 1. Vì sao tài khoản và quyền truy cập là một phần của môi trường phát triển?

Một ứng dụng di động không được phát hành chỉ nhờ viết xong mã. Đội ngũ còn phải đăng ký với hệ sinh thái phân phối, xác minh danh tính hoặc tổ chức, quản lý khóa ký, cấp quyền kiểm thử, quản lý thông tin cửa hàng và kiểm soát ai được đưa phiên bản mới đến người dùng.

Vấn đề thường lộ ra muộn: nhóm có thể build ứng dụng trên máy lập trình viên, nhưng không thể phát hành vì tài khoản do nhân viên cũ đứng tên, chỉ một người giữ khóa ký hoặc tài khoản CI không còn quyền.

**Ví dụ:** Một công ty thuê đối tác xây ứng dụng giao hàng cho cả Android và iOS. Nếu đối tác phát hành bằng tài khoản riêng, quyền sở hữu bản phát hành, báo cáo và khả năng chuyển giao có thể phụ thuộc vào đối tác. Thiết kế tốt là xác định **đơn vị sở hữu sản phẩm và kênh phân phối ngay từ đầu**, sau đó mời đội phát triển vào đúng phạm vi cần làm.

Bốn câu hỏi nền tảng:

- **Ai sở hữu ứng dụng?** Cá nhân hoặc pháp nhân nào đứng tên tài khoản và chịu trách nhiệm với cửa hàng ứng dụng?
- **Ai được thao tác?** Ai có quyền đọc báo cáo, tạo bản build, mời người dùng, thay thông tin ứng dụng, phát hành hoặc quản lý tài chính?
- **Hệ thống tự động dùng danh tính nào?** CI/CD và máy chủ dùng API key hoặc service account ra sao?
- **Ai tiếp quản khi có biến động?** Cách duy trì quyền sở hữu, bảo vệ bí mật và thu hồi quyền khi nhân viên hoặc nhà thầu rời nhóm.

Quyền phát hành là quyền có tác động lớn: một thay đổi nhầm phiên bản, biểu mẫu quyền riêng tư hoặc cấu hình phát hành có thể ảnh hưởng nhiều người dùng. Quyền cần được thiết kế theo công việc, không theo thâm niên hay sự tiện lợi.

## 2. Bản đồ tài khoản trong hệ sinh thái Android và iOS

Các hệ sinh thái có cấu trúc khác nhau. Một tài khoản có quyền truy cập kho mã nguồn chưa chắc có quyền phát hành; người có quyền phát hành chưa chắc có quyền quản trị thanh toán.

| Thành phần | Android | iOS | Mục đích chính |
|---|---|---|---|
| Danh tính con người | Google Account/định danh phù hợp | Apple Account | Đăng nhập và xác minh người thao tác |
| Chương trình/kênh phân phối | Google Play Console và tài khoản nhà phát triển Google Play | Apple Developer Program và App Store Connect | Quản lý ứng dụng, kiểm thử, phát hành, báo cáo |
| Định danh ứng dụng | Application ID/package name | Bundle identifier/App ID | Xác định ứng dụng trong hệ sinh thái |
| Ký và phân phối | Android app signing key, upload key, cơ chế Play App Signing | Signing certificate, private key, provisioning profile, automatic signing khi phù hợp | Xác thực gói và điều kiện triển khai |
| Tích hợp dịch vụ | Google Cloud, Firebase, các API khác | Dịch vụ Apple Developer như capabilities, APNs, kết hợp backend khác | Quản lý dự án dịch vụ và tích hợp |
| Mã nguồn/tự động hóa | Git, hệ thống CI/CD, kho bí mật | Git, CI/CD, công cụ build macOS/Xcode, kho bí mật | Xây dựng và triển khai có kiểm soát |

**Lưu ý quan trọng:** Google Play Console, Google Cloud/Firebase, Apple Developer và App Store Connect có **quy tắc phân quyền và đối tượng quản lý khác nhau**. Được mời vào Play Console không có nghĩa người đó tự động quản trị Firebase; được mời vào App Store Connect không có nghĩa có quyền vào kho Git hoặc hệ thống lưu bí mật.

### Phân biệt bốn loại danh tính

1. **Chủ sở hữu/đơn vị đăng ký:** pháp nhân hoặc cá nhân có quyền pháp lý và trách nhiệm với tài khoản phát triển.
2. **Người dùng quản trị:** nhân sự được cấp quyền để quản lý thành viên, ứng dụng hoặc quy trình phát hành theo phạm vi cần thiết.
3. **Người dùng nghiệp vụ/kỹ thuật:** lập trình viên, QA, nội dung, hỗ trợ khách hàng, tài chính với quyền chuyên biệt.
4. **Danh tính tự động hóa:** service account/API key hoặc cơ chế liên kết danh tính được nền tảng hỗ trợ, dùng cho pipeline; không được xem như một nhân viên có thể chia sẻ mật khẩu.

Không sử dụng một tài khoản cá nhân chung với mật khẩu phát cho cả nhóm. Việc dùng danh tính riêng giúp truy vết hành động và thu hồi quyền chính xác.

## 3. Chọn mô hình sở hữu trước khi đăng ký

Quyết định đầu tiên là **ứng dụng thuộc cá nhân hay tổ chức**, không phải lập trình bằng Kotlin, Swift, Flutter hay React Native.

| Tình huống | Hướng chọn sở hữu | Điểm cần cân nhắc |
|---|---|---|
| Dự án cá nhân do một người phát hành, tự chịu trách nhiệm | Tài khoản cá nhân nếu đáp ứng điều kiện chương trình | Danh tính hiển thị, quy trình xác minh, rủi ro phụ thuộc một người |
| Startup/công ty phát hành sản phẩm của mình | Tài khoản tổ chức nếu đủ điều kiện | Quyền sở hữu doanh nghiệp, sự liên tục, pháp lý và quản trị |
| Đội phát triển thuê ngoài làm sản phẩm cho khách hàng | Khách hàng/đơn vị sở hữu sản phẩm đứng tên tài khoản phù hợp | Đội thuê ngoài được mời bằng quyền có hạn và thời hạn rõ |
| Tập đoàn có nhiều ứng dụng/đơn vị kinh doanh | Mô hình tổ chức theo quyền pháp lý và cấu trúc quản trị | Trách nhiệm tài chính, tách ứng dụng, cấp quyền và phê duyệt |
| Ứng dụng chỉ dùng trong nội bộ | Đánh giá kênh phát hành nội bộ do từng nền tảng cho phép | Điều kiện chương trình, đối tượng phân phối và chính sách nền tảng |

**Không giả định** tài khoản doanh nghiệp, tài khoản cá nhân và các chương trình phân phối nội bộ có điều kiện xét duyệt, biểu phí hoặc tính năng giống nhau. Chương trình, yêu cầu xác minh và chính sách thay đổi theo thời điểm và khu vực.

### 3.1. Chuẩn bị thông tin đăng ký

Trước khi thao tác ở trang đăng ký, nên có:

- Tên đơn vị sở hữu, địa chỉ và thông tin pháp lý nhất quán với hồ sơ doanh nghiệp (nếu là tổ chức).
- Người được ủy quyền đủ tư cách ký kết điều khoản và xác minh tổ chức.
- Email liên lạc dài hạn thuộc quyền kiểm soát của đơn vị; cách khôi phục tài khoản và số liên lạc dự phòng theo yêu cầu nền tảng.
- Phương tiện thanh toán hợp lệ nếu chương trình yêu cầu; người chịu trách nhiệm gia hạn và xử lý chứng từ.
- Thông tin đăng ký doanh nghiệp hoặc mã định danh tổ chức khi chương trình yêu cầu. Với Apple, tổ chức có thể cần thông tin nhận diện như **D-U-N-S Number** nếu điều kiện đăng ký hiện hành áp dụng.
- Quy định nội bộ về ai được chấp nhận thỏa thuận pháp lý, ai quản lý tài chính, ai được phát hành.
- Phương án lưu trữ an toàn hồ sơ sở hữu và những bước khôi phục được nền tảng hỗ trợ.

Đăng ký và xác minh có thể bao gồm các bước bổ sung tùy loại tài khoản, quốc gia, lịch sử và chính sách đang áp dụng. **Không lập quy trình dựa trên một mức phí cố định hoặc một danh sách giấy tờ mặc định cho mọi trường hợp**; kiểm tra trực tiếp các trang đăng ký chính thức trước khi thực hiện.

## 4. Thiết lập phía Android: Google Play Console

**Google Play Console** quản lý ứng dụng phát hành qua Google Play, người dùng, các kênh kiểm thử, bản phát hành, thông tin cửa hàng và những tính năng liên quan.

### 4.1. Quy trình triển khai theo thứ tự

1. **Xác định đơn vị đứng tên.** Chọn loại tài khoản phù hợp và người chịu trách nhiệm dài hạn. Nếu là sản phẩm doanh nghiệp, cần hoàn thành quyết định sở hữu trước khi tạo ứng dụng.
2. **Tạo/đăng ký tài khoản nhà phát triển.** Làm theo luồng của Google Play, khai thông tin chính xác, hoàn thành xác minh và điều khoản áp dụng. Không chia sẻ mật khẩu tài khoản gốc với nhóm.
3. **Thiết lập bảo mật.** Bật các biện pháp xác thực mạnh theo yêu cầu/chức năng tài khoản, bảo vệ thiết bị đăng nhập và phương án khôi phục.
4. **Tạo ứng dụng trong Play Console.** Chọn thông tin cần thiết như tên, loại ứng dụng, ngôn ngữ và các lựa chọn do giao diện hiện hành cung cấp.
5. **Xác lập application ID/package name và chiến lược ký.** Đồng bộ giá trị định danh trên dự án Android với định danh sẽ phát hành; xem xét hậu quả dài hạn vì thay đổi package name có thể tạo ứng dụng khác.
6. **Tổ chức nhánh kiểm thử.** Dùng các kênh thử nghiệm được nền tảng cung cấp, phân nhóm tester và hoàn thành điều kiện phát hành đang áp dụng.
7. **Mời người dùng vào Play Console.** Cấp quyền theo tác vụ và phạm vi ứng dụng/tài khoản, kiểm tra lại bằng phiên đăng nhập của thành viên.
8. **Thiết lập đường phát hành.** Xác định ai chuẩn bị AAB, ai kiểm tra nội dung/chính sách, ai phê duyệt và ai thao tác đưa bản lên production.
9. **Tài liệu hóa việc chuyển giao.** Lưu danh sách chủ sở hữu, người quản trị, phương án khóa ký, quy trình khôi phục và lịch rà soát quyền.

Luồng và nhãn nút của Play Console có thể thay đổi; hãy thực hiện theo giao diện và hướng dẫn chính thức ở thời điểm làm.

### 4.2. Quyền của người dùng trong Play Console

Play Console hỗ trợ cấp quyền cho người dùng với **phạm vi quyền trên tài khoản** hoặc **phạm vi ứng dụng cụ thể**, tùy nhóm quyền và tính năng.

Ví dụ nhu cầu:

| Nhu cầu | Quyền nên xem xét | Phạm vi |
|---|---|---|
| QA tải/kiểm thử bản trên kênh nội bộ | Quyền xem hoặc xử lý nhánh thử nghiệm theo công việc | Chỉ ứng dụng đang kiểm thử |
| Kỹ sư release phát hành bản thử nghiệm | Quyền xử lý bản phát hành ở test track | Chỉ ứng dụng được giao |
| Người có trách nhiệm đưa bản ra người dùng | Quyền phát hành production phù hợp | Chỉ các ứng dụng chịu trách nhiệm |
| Nhóm nội dung cập nhật mô tả/ảnh | Quyền quản lý store listing liên quan | Ứng dụng cụ thể |
| Nhóm phân tích xem số liệu | Quyền xem báo cáo cần thiết | Báo cáo/ứng dụng liên quan |
| Kế toán hoặc tài chính | Quyền xem dữ liệu tài chính/hóa đơn theo nhu cầu | Phần tài chính liên quan |
| Quản trị viên | Quyền quản lý quyền/những thao tác quản trị được giao | Trong giới hạn nền tảng cho phép |

Không suy từ tên vai trò trong một công cụ khác sang quyền Play Console. Khi mời, cần đọc **từng quyền cụ thể mà giao diện hiện hành hiển thị** và kiểm tra xem nó áp dụng cấp tài khoản hay chỉ một ứng dụng. Một số quyền nhạy cảm hoặc hành động chủ tài khoản có thể có hạn chế riêng.

### 4.3. Khóa ký Android: phân biệt app signing key và upload key

Với ứng dụng phân phối qua Google Play sử dụng **Play App Signing**, cần hiểu:

- **App signing key** dùng để ký ứng dụng cuối cùng mà người dùng cài và là thành phần quan trọng của danh tính bản phát hành.
- **Upload key** dùng để xác thực gói tải lên Google Play trong quy trình phù hợp.
- Google quản lý app signing key khi ứng dụng tham gia Play App Signing theo quy tắc của chương trình.
- Upload key vẫn là bí mật cần bảo vệ. Khi mất khóa, có thể có quy trình đặt lại upload key theo cơ chế được hỗ trợ; **không được giả định khôi phục mọi loại khóa đều đơn giản như nhau**.

Không đưa **keystore**, mật khẩu, khóa riêng hoặc token phát hành lên kho Git công khai. Nếu CI cần ký AAB, lưu bí mật trong hệ thống secret được kiểm soát quyền, bảo vệ bản build và có quy trình cấp phát/thu hồi.

**Ví dụ:** Kỹ sư Android được quyền tạo AAB thử nghiệm, nhưng không cần quyền truy cập mọi thông tin tài chính của tài khoản Play. Người phụ trách phát hành mới được xử lý nhánh production; CI có quyền giới hạn cho công việc tải gói lên, tùy khả năng phân quyền của API và nền tảng.

## 5. Thiết lập phía iOS: Apple Developer và App Store Connect

iOS có hai khái niệm liên quan nhưng khác chức năng:

- **Apple Developer Program:** chương trình dành cho bên phát triển và phân phối ứng dụng theo điều khoản Apple, quản lý một phần năng lực ký, định danh, chứng chỉ và dịch vụ.
- **App Store Connect:** hệ thống quản lý ứng dụng, bản build, TestFlight, metadata, quyền người dùng, báo cáo và một số hoạt động tài chính/phát hành.

Danh tính đăng nhập thường dựa trên **Apple Account**, nhưng đăng nhập được không đồng nghĩa có đủ mọi quyền trong cả hai hệ thống.

### 5.1. Trình tự thiết lập

1. **Chọn tư cách đăng ký.** Với tổ chức, xác nhận pháp nhân, người có thẩm quyền ký kết và thông tin xác minh cần thiết.
2. **Đăng ký chương trình phù hợp.** Hoàn thành quy trình xác thực, thỏa thuận và thanh toán/gia hạn nếu áp dụng.
3. **Xác định Account Holder.** Đây là vai trò then chốt của thành viên đứng đầu tài khoản; cần xây cơ chế vận hành và kế nhiệm hợp lệ theo khả năng nền tảng cho phép, không chia sẻ tài khoản.
4. **Cấu hình App Store Connect.** Chuẩn bị người quản trị, thông tin ứng dụng, thỏa thuận và phần tài chính nếu sản phẩm cần.
5. **Xác lập Bundle ID/App ID.** Chọn giá trị định danh nhất quán với dự án Xcode, dịch vụ và chiến lược phát hành.
6. **Thiết lập signing.** Dùng quản lý ký tự động trong Xcode khi phù hợp hoặc quy trình ký thủ công được kiểm soát; chuẩn bị chứng chỉ/provisioning profile và capabilities cần thiết.
7. **Tạo app record và kênh thử nghiệm.** Chuẩn bị bản build, nhóm kiểm thử TestFlight theo cơ chế Apple hỗ trợ, kiểm tra các điều kiện áp dụng.
8. **Mời thành viên.** Cấp vai trò App Store Connect và quyền với ứng dụng được giao; xem kỹ những quyền liên quan Certificates, Identifiers & Profiles và API.
9. **Xác định quy trình phát hành.** Phân trách nhiệm metadata, upload build, gửi xét duyệt, quyết định thời điểm phát hành và theo dõi phản hồi.

### 5.2. Phân quyền phía Apple

App Store Connect có các vai trò như **Account Holder**, **Admin**, **App Manager**, **Developer**, cùng những vai trò chuyên biệt khác cho công việc nghiệp vụ hoặc hỗ trợ. **Tên vai trò không phải bản cam kết rằng tất cả quyền đều giống nhau qua mọi phiên bản và mọi loại tài khoản**; một số quyền còn phụ thuộc lựa chọn ứng dụng hoặc cấu hình truy cập.

| Nhiệm vụ | Hướng phân quyền |
|---|---|
| Chấp nhận thỏa thuận pháp lý/điều khoản cần cấp cao | Account Holder hoặc vai trò có quyền tương ứng theo chính sách Apple |
| Mời người, quản lý quyền | Vai trò quản trị đủ thẩm quyền, người chịu trách nhiệm kiểm soát truy cập |
| Quản lý dữ liệu ứng dụng/phiên bản | App Manager hoặc quyền chuyên biệt được giao cho ứng dụng |
| Xây dựng, tải lên bản build và tích hợp SDK | Vai trò kỹ thuật đủ quyền, giới hạn đúng ứng dụng/capabilities |
| Kiểm thử nội bộ/ngoài nhóm | Cơ chế mời nhóm TestFlight phù hợp, không cấp quyền quản trị nếu chỉ cần test |
| Trả lời phản hồi khách hàng | Vai trò hỗ trợ/phạm vi ứng dụng cần thiết |
| Xem báo cáo bán hàng/tài chính | Vai trò hoặc quyền có khả năng xem dữ liệu phù hợp, do người phụ trách cấp |

Khác biệt quan trọng: **quyền App Store Connect và quyền quản lý Certificates, Identifiers & Profiles không nhất thiết là cùng một điều kiện**. Có trường hợp người phát triển truy cập phần build hoặc app record nhưng cần quyền bổ sung cho dịch vụ ký hoặc cấu hình capability. Hãy kiểm tra trong tài khoản thật, theo loại vai trò, thay vì đoán từ tên “Developer”.

### 5.3. Ký ứng dụng iOS và năng lực nền tảng

Với iOS, việc ký/phân phối có thể liên quan:

- **Signing certificate và private key:** xác thực danh tính ký và cần bảo vệ khóa riêng.
- **Provisioning profile:** liên kết điều kiện ký/phân phối với App ID, chứng chỉ và các quyền/capabilities áp dụng theo loại profile.
- **Bundle identifier:** định danh ứng dụng và ảnh hưởng đến các dịch vụ được cấu hình.
- **Entitlements/capabilities:** các năng lực như push notification, app groups, keychain sharing hoặc dịch vụ nền khác cần cấu hình theo yêu cầu.
- **APNs:** thông báo đẩy có cấu hình, khóa/chứng chỉ hoặc cơ chế xác thực riêng tùy phương án tích hợp.

Quản lý chứng chỉ, private key và API key phải có chủ sở hữu, nơi lưu bí mật, giới hạn người đọc, kế hoạch hết hạn/thu hồi và thử nghiệm phát hành trước khi chứng chỉ hết hiệu lực. **Không dùng tài khoản Apple Account cá nhân chung** trên nhiều máy để thay cho quy trình quyền nhóm.

Xây dựng và ký bản iOS gốc thông thường cần môi trường macOS và Xcode phù hợp, có thể trên máy phát triển hoặc hạ tầng CI được cấp quyền. Một đội đa nền tảng vẫn phải có quy trình build/sign/release riêng cho iOS.

## 6. Phân quyền theo vai trò và phạm vi công việc

**RBAC (Role-Based Access Control)** là cách cấp quyền theo vai trò công việc. Tuy nhiên, hệ thống cửa hàng có thể cung cấp quyền chi tiết hoặc phạm vi ứng dụng riêng; thiết kế thực tế cần kết hợp **vai trò + hành động được phép + ứng dụng được phép + môi trường + thời hạn**.

### 6.1. Các nguyên tắc

1. **Least privilege (đặc quyền tối thiểu):** chỉ đủ quyền để làm nhiệm vụ được giao.
2. **Need to know:** chỉ xem dữ liệu bí mật, tài chính, báo cáo người dùng khi có lý do công việc.
3. **Separation of duties:** người viết mã hoặc build không nhất thiết là người duyệt phát hành production.
4. **Scope:** nếu nền tảng hỗ trợ, giới hạn quyền ở đúng ứng dụng, dự án hoặc môi trường.
5. **Time bound:** cấp quyền nhà thầu hoặc nhiệm vụ tạm thời có ngày xem xét/thu hồi.
6. **Traceability:** mọi người sử dụng tài khoản riêng; hành động quan trọng được ghi nhận theo khả năng audit của hệ thống.
7. **Review:** quyền cần được rà soát định kỳ và ngay khi nhân sự chuyển vai trò/nghỉ việc.

Một nhóm nhỏ có thể để một người đảm nhận nhiều vai trò, nhưng vẫn phải biết họ đang có **những quyền nào** và **ai kiểm tra hoạt động rủi ro cao**.

### 6.2. Ma trận quyền mẫu

**Ma trận dưới đây là yêu cầu phân quyền ở cấp nghiệp vụ**, không phải tên role chính xác trong Google Play Console hay App Store Connect. Khi triển khai phải ánh xạ đến quyền thực tế mà từng nền tảng cho phép.

| Vai trò nhóm | Mã nguồn | Test build/kênh thử nghiệm | Phát hành production | Quản lý thành viên | Tài chính | Khóa ký/secrets |
|---|---|---|---|---|---|---|
| Chủ sở hữu tổ chức | Có thể xem theo yêu cầu quản trị | Theo nhu cầu | Quyền giám sát/duyệt chính sách | Quyền cấp cao phù hợp | Quyền quản trị theo nhiệm vụ | Quản trị quy trình, không nhất thiết đọc mọi secret |
| Quản trị truy cập | Theo nhiệm vụ | Có thể không cần | Không mặc định | **Có** trong phạm vi được giao | Không mặc định | Quản lý cấp quyền kho secret, không mặc định xem giá trị |
| Android/iOS developer | Đọc/ghi module được giao | Build và thử nghiệm theo nhiệm vụ | **Không mặc định** | Không | Không | Chỉ các credential phục vụ dev/test cần thiết |
| QA/tester | Xem bản build/tài liệu test | **Có** | Không | Không | Không | Không cần khóa ký production |
| Release engineer | Xem mã/artefact liên quan | **Có** | Có khi được phê duyệt và cấp đúng phạm vi | Không mặc định | Không | Chỉ quyền CI/signing cần thiết |
| Product/content | Xem tài liệu/báo cáo | Xem bản thử nghiệm nếu cần | Không mặc định | Không | Không | Không |
| Finance | Không mặc định | Không | Không | Không | **Có** trong phạm vi cần thiết | Không |
| Nhà thầu thời hạn ngắn | Chỉ repo/app được giao | Chỉ kênh liên quan | Không mặc định | Không | Không | Ưu tiên dùng CI, không giao khóa riêng |

**Cần xác nhận bằng thử nghiệm quyền thật**: nếu một role nền tảng kéo theo thêm hành động không mong muốn, không mặc định rằng bảng trên đã được thực thi. Hãy chọn role khác, hạn chế bằng tổ chức quy trình hoặc phân chia trách nhiệm phù hợp.

### 6.3. Ba trục phân quyền quan trọng

**Theo ứng dụng:** thành viên chỉ làm dự án A không cần nhìn thấy ứng dụng B. Đặc biệt quan trọng với công ty vận hành nhiều sản phẩm hoặc nhà thầu phục vụ một khách hàng.

**Theo môi trường:** dev, staging và production nên có khác biệt rõ về dữ liệu, backend, API key và quyền triển khai. Quyền thao tác ở test track không mặc nhiên bao gồm quyền phát hành chính thức.

**Theo hành động:** xem số liệu, sửa store listing, sửa quyền người khác, tải build và phát hành là các hành động khác nhau. Khi nền tảng hỗ trợ quyền chi tiết, chỉ chọn tác vụ cần thiết.

## 7. Các hệ thống ngoài cửa hàng ứng dụng cũng cần phân quyền

Nhiều sự cố đến từ quyền ở hệ thống phụ trợ chứ không phải Play Console/App Store Connect.

| Hệ thống | Tài nguyên cần bảo vệ | Định hướng quyền |
|---|---|---|
| Git/GitHub/GitLab | Mã nguồn, nhánh main/release, lịch sử thay đổi | Developer có quyền theo repo; nhánh phát hành có quy tắc review và merge |
| CI/CD | Workflow, runner, credential ký/phát hành | Người sửa pipeline và người cấp secret phải được kiểm soát; giới hạn branch/environment |
| Secret manager | Upload key, App Store Connect API key, backend token | Dùng service identity và nguyên tắc tối thiểu; không in secret vào log |
| Google Cloud/Firebase | Dự án, khóa dịch vụ, analytics, crash, database | IAM theo dự án/tài nguyên; phân tách dev/prod và dữ liệu thực |
| Backend/API | Dữ liệu người dùng, quyền vận hành, schema | Role cho dev/test/ops riêng; bảo vệ thông tin cá nhân |
| Hệ thống giám sát | Crash logs, analytics, thông tin hiệu năng | Xem theo nhu cầu; hạn chế log chứa dữ liệu nhạy cảm |
| Công cụ quản lý sản phẩm | Tài liệu, ảnh, nội dung cửa hàng | Quyền biên tập và phê duyệt theo nhiệm vụ |

**Quyền Firebase/Google Cloud không nằm trong quyền Play Console chỉ vì cùng sử dụng tài khoản Google.** Tương tự, quản lý App Store Connect không tự cấp quyền trên nền tảng CI hoặc kho mã nguồn.

### Ví dụ với quyền Firebase

Lập trình viên Android có thể cần xem crash log và cấu hình ứng dụng thử nghiệm. Điều đó **không có nghĩa** người này cần quyền xóa cơ sở dữ liệu production, tạo tài khoản dịch vụ đặc quyền cao hoặc xuất dữ liệu người dùng thật.

Một cấu trúc dễ kiểm soát:

- Firebase/Google Cloud **dev**: nhóm phát triển có thể truy cập theo công việc.
- Firebase/Google Cloud **production**: quyền thay đổi hạ tầng và dữ liệu được giao hạn chế.
- Bộ khóa/cấu hình cho từng môi trường được quản lý riêng; thông tin cấu hình public của Firebase không thay thế các **security rules**, cơ chế xác thực và phân quyền phía máy chủ.

## 8. CI/CD: tự động hóa bằng danh tính riêng

Hệ thống CI/CD thường làm các việc: kiểm tra mã, build gói, ký, tải lên kênh kiểm thử, gửi xét duyệt hoặc phát hành. Nếu pipeline dùng mật khẩu cá nhân của trưởng nhóm, một lần thay nhân sự có thể làm toàn bộ quy trình ngừng hoạt động.

### 8.1. Luồng phát hành mẫu

~~~mermaid
flowchart TD
    A["Developer mở pull request"] --> B["Code review và kiểm thử tự động"]
    B --> C{"Được phê duyệt?"}
    C -->|"Chưa"| D["Chỉnh sửa và kiểm thử lại"]
    D --> B
    C -->|"Có"| E["Merge vào nhánh phù hợp"]
    E --> F["CI build và ký bằng credential có giới hạn"]
    F --> G["Đưa bản lên kênh kiểm thử"]
    G --> H["QA xác nhận và kiểm tra release checklist"]
    H --> I{"Release approval?"}
    I -->|"Không"| J["Ghi lỗi hoặc trả lại nhóm phát triển"]
    J --> A
    I -->|"Có"| K["Phát hành production qua quyền được cấp"]
    K --> L["Theo dõi crash, metric, phản hồi và rollback/khắc phục"]
~~~

Luồng thực tế có thể yêu cầu bước cửa hàng xét duyệt riêng. Việc “phê duyệt” ở sơ đồ là **quy tắc nội bộ**, không hàm ý hệ thống CI tự có quyền vượt qua xét duyệt nền tảng.

### 8.2. Danh tính cho API phát hành

- **Android/Google Play Developer API:** có thể tích hợp với cơ chế tài khoản dịch vụ và quyền thích hợp qua Google Cloud và Play Console. Cần cấu hình đúng mối liên kết và phạm vi quyền; có service account trong Cloud **chưa có nghĩa** account đã được phép phát hành ứng dụng Play.
- **iOS/App Store Connect API:** có API key với phạm vi, vai trò và quyền theo cơ chế nền tảng hỗ trợ. Lưu private key an toàn, bảo vệ các thông tin định danh và xác thực tương ứng.
- **CI runner:** nhận secret chỉ trong môi trường cần dùng, tránh đưa secret vào pull request từ nguồn không tin cậy. Giới hạn ai được sửa workflow hoặc chạy job có quyền production.

Phạm vi, tính năng và thuật ngữ của API key/service account có thể thay đổi theo chính sách và công cụ. Luôn đối chiếu quyền thực tế, đặc biệt là quyền phát hành production.

### 8.3. Quy tắc quản lý bí mật

1. **Không commit khóa riêng, keystore, mật khẩu, file cấu hình chứa token hoặc API key bí mật vào repo.**
2. **Phân tách credential cho test và production** khi nền tảng/cơ chế cho phép.
3. **Giới hạn người/công việc được đọc và dùng secret**; không bắt buộc ai có quyền bấm chạy pipeline cũng phải xem được giá trị secret.
4. **Không đưa secret vào output/log của pipeline**; dùng cơ chế masking và tránh in biến môi trường/tệp nhạy cảm.
5. **Theo dõi vòng đời credential:** nơi lưu, người chịu trách nhiệm, thời điểm tạo, thời hạn, kế hoạch thu hồi/đổi.
6. **Có bản dự phòng và phương án khôi phục an toàn** cho vật liệu ký quan trọng, phù hợp với mô hình nền tảng; không chỉ lưu duy nhất trên laptop một nhân viên.
7. **Sau thay đổi nhân sự hoặc nghi ngờ lộ bí mật**, đánh giá tác động rồi thu hồi/đổi thông tin xác thực liên quan theo quy trình được hỗ trợ.

**Không lưu mật khẩu cá nhân của Account Holder hoặc Owner dưới dạng secret CI để pipeline đăng nhập thay người.** Dùng cơ chế API hoặc tự động hóa được nền tảng cho phép, với quyền giới hạn và khả năng thu hồi.

## 9. Onboarding: cấp quyền cho thành viên mới

Onboarding hiệu quả là quy trình có **người yêu cầu**, **người phê duyệt**, **người cấp quyền** và **bằng chứng đã kiểm tra quyền**, không chỉ là gửi một lời mời.

### Quy trình gợi ý

1. **Xác minh danh tính và vai trò công việc.** Thành viên thuộc nhóm nào, làm ứng dụng nào, trong bao lâu?
2. **Xác định tác vụ:** sửa code Android/iOS, xem crash, kiểm thử, cập nhật metadata hay phát hành?
3. **Chọn quyền nhỏ nhất đủ dùng** trên từng hệ thống: Git, Play Console, App Store Connect, CI, Firebase/Cloud.
4. **Mời bằng tài khoản riêng của người nhận**, xác nhận họ bật biện pháp xác thực mạnh theo quy định.
5. **Yêu cầu người nhận kiểm tra truy cập** bằng thao tác không gây rủi ro, chẳng hạn xem đúng ứng dụng, tải bản thử nghiệm hoặc truy cập báo cáo được giao.
6. **Kiểm tra giới hạn:** xác nhận họ **không** truy cập được ứng dụng ngoài phạm vi, báo cáo tài chính hoặc nút phát hành production nếu không cần.
7. **Ghi nhận thời điểm cấp, lý do, người phê duyệt và thời hạn rà soát** trong công cụ quản trị của nhóm.

**Ví dụ:** Một QA hợp đồng ba tuần cần TestFlight build và bản Android trên kênh test. Có thể mời làm tester theo cơ chế nền tảng, cấp quyền xem kết quả kiểm thử nếu cần. Không cần cấp quyền quản trị Apple Developer Program, quyền phát hành production hay khóa ký.

### Mẫu phiếu yêu cầu cấp quyền

~~~text
Mã yêu cầu: ACCESS-MOB-017 (ví dụ)
Người nhận: [định danh công việc của thành viên]
Vai trò: QA hợp đồng
Ứng dụng: [ứng dụng A]
Môi trường: Testing
Hệ thống cần truy cập: Android test track, TestFlight, issue tracker
Hành động được phép: Cài bản thử, gửi lỗi, xem ghi chú phát hành
Hành động không yêu cầu: Production release, users & permissions, finance, signing keys
Ngày rà soát/thu hồi: [ngày kết thúc hợp đồng]
Người phê duyệt: [trưởng nhóm/sở hữu sản phẩm]
Người thực hiện và xác minh: [quản trị được ủy quyền]
~~~

Các trường trên là **mẫu nghiệp vụ nội bộ**, không phải tệp cấu hình chính thức của Google hay Apple.

## 10. Offboarding: thu hồi đúng và không làm gián đoạn sản phẩm

Một thành viên rời nhóm không chỉ kéo theo việc xóa khỏi repository. Người đó có thể còn truy cập app store, cloud, CI, email nhận cảnh báo hoặc thiết bị được phép cài bản thử.

### Trình tự khi chuyển vai trò hoặc rời nhóm

1. Xác định danh sách **tài khoản, app, dự án, team, nhóm và môi trường** mà người đó từng được cấp quyền.
2. Chuyển giao code, tài liệu, trách nhiệm phát hành và các công việc đang chạy.
3. Thu hồi/quy đổi quyền trong **Google Play Console**, **App Store Connect/Apple Developer** phù hợp, Git, CI/CD, Firebase/Cloud, hệ thống backend và công cụ quản lý.
4. Đánh giá khóa, chứng chỉ, API key hoặc secret mà người đó từng có thể **đọc/sao chép**; thu hồi/đổi khi cần, theo khả năng hỗ trợ.
5. Chuyển người nhận cảnh báo crash, hóa đơn, thông báo xét duyệt và email hỗ trợ.
6. Kiểm tra pipeline build/sign/release vẫn vận hành dưới **danh tính tự động hóa hợp lệ**, không phụ thuộc đăng nhập của người đã rời nhóm.
7. Ghi nhận kết quả và thực hiện đợt kiểm tra lại quyền, đặc biệt đối với nhà thầu.

**Không thu hồi một khóa ký quan trọng bằng cách xóa ngay mà chưa hiểu tác động đến bản phát hành.** Cần xem quy trình thay thế/thu hồi của nền tảng để tránh phá khả năng nâng cấp ứng dụng của người dùng.

### Kiểm tra khi Account Holder hoặc chủ tài khoản thay đổi

Đây là tình huống có rủi ro cao hơn người dùng thông thường. Cần thực hiện đúng **quy trình thay đổi hoặc chuyển giao vai trò/chủ sở hữu được nền tảng cho phép**, bảo toàn quyền pháp lý và phương án khôi phục. Không giả định thao tác mời một Admin mới đã tương đương chuyển Account Holder/Owner.

## 11. Bảo mật và tính liên tục vận hành

Tài khoản phát triển là tài sản vận hành cần kiểm soát như hạ tầng production.

### 11.1. Những rủi ro quan trọng

| Rủi ro | Tác động | Biện pháp phòng ngừa |
|---|---|---|
| Tài khoản chủ sở hữu bị chiếm quyền | Thay quyền, phá phát hành, rò rỉ thông tin | Xác thực mạnh, bảo vệ thiết bị, quy trình khôi phục và cảnh báo |
| Chia sẻ mật khẩu giữa nhiều người | Khó truy vết, khó thu hồi | Tài khoản cá nhân riêng và role phù hợp |
| Nhân viên cũ giữ quyền | Có thể truy cập hoặc phát hành trái phạm vi | Offboarding và rà soát quyền định kỳ |
| Khóa riêng/keystore lộ qua Git hoặc CI log | Nguy cơ giả mạo hoặc mất an toàn bản phát hành | Secret manager, kiểm soát log, thu hồi theo quy trình |
| Mất khóa ký hoặc hết hiệu lực chứng chỉ | Build/phát hành bị gián đoạn | Kiểm kê credential, backup an toàn, kế hoạch gia hạn/khôi phục |
| Một cá nhân duy nhất nắm mọi quyền | Sản phẩm đình trệ khi người đó vắng mặt | Quy trình thay thế, người quản trị hợp lệ khác, tài liệu vận hành |
| Nhà thầu có quyền production quá rộng | Có thể thay bản phát hành hoặc metadata ngoài phạm vi | Chỉ cấp app/test track cần thiết; giới hạn thời hạn |
| API key có quyền quá mức | CI bị xâm nhập kéo theo phát hành hoặc lộ dữ liệu | Giới hạn quyền, bảo vệ branch/environment, theo dõi/audit |
| Nhầm môi trường dev/prod | Ghi/xóa dữ liệu thật hoặc phát hành sai | Tách môi trường, tên rõ, phê duyệt và checklist |

### 11.2. Xác thực và khôi phục

- Bật **xác thực đa yếu tố** theo cơ chế và yêu cầu hiện hành của nhà cung cấp; cân nhắc yếu tố chống phishing khi được hỗ trợ.
- Bảo vệ email và thiết bị xác thực của người nắm vai trò cao nhất, vì đây thường là đường khôi phục tài khoản.
- Xác định trách nhiệm gia hạn thành viên, theo dõi thông báo chính sách và kiểm soát phương thức thanh toán.
- Lưu tài liệu khôi phục trong hệ thống công ty có kiểm soát truy cập; tránh lưu mật khẩu/khóa riêng vào wiki không bảo vệ.
- Có quy trình xử lý khi mất thiết bị, nghi bị phishing hoặc không thể đăng nhập.
- Thực hành trước kịch bản “release engineer nghỉ đột xuất” để bảo đảm vẫn có người **hợp lệ** thực hiện phát hành cần thiết.

**Nguyên tắc liên tục:** quyền tối cao thường bị giới hạn theo chương trình; phương án dự phòng là quy trình thay thế/khôi phục phù hợp và các quản trị viên được ủy quyền, không phải nhân bản tùy tiện tài khoản chủ sở hữu.

## 12. Phát hành thử và chính thức là hai phạm vi khác nhau

Ứng dụng mobile thường đi qua nhiều lớp kiểm thử: chạy trên máy lập trình viên, kiểm thử nội bộ, thử nghiệm với một nhóm người dùng và phát hành chính thức.

| Giai đoạn | Ai cần truy cập? | Kiểm soát chính |
|---|---|---|
| Phát triển local | Developer và tester được giao | Dữ liệu giả/lab, cấu hình dev, signing phù hợp phát triển |
| Build qua CI | Pipeline và người kiểm soát workflow | Credential có giới hạn, log an toàn, kết quả build lưu trữ |
| Phát hành thử Android | QA/release tester và người quản lý test track | Danh sách tester, quyền thử nghiệm, dữ liệu backend test |
| TestFlight iOS | Tester được mời và người vận hành bản build | Phân nhóm tester, bản build phù hợp, chính sách thử nghiệm |
| Phát hành production | Release lead và người phê duyệt | Checklist nội dung, bảo mật, chính sách, rollout và theo dõi |
| Vận hành sau phát hành | Support, analytics, kỹ thuật | Quyền đọc đúng báo cáo, xử lý sự cố, giảm quyền sửa không cần |

**Một bản build đã vượt qua test không tự trở thành quyền phát hành production.** Nền tảng có thể có các điều kiện đánh giá, kiểm thử hoặc xét duyệt khác nhau. Việc chọn native hay đa nền tảng cũng **không thay đổi trách nhiệm** về signing, store metadata, quyền phát hành và bảo mật tài khoản.

### Checklist trước khi phát hành chính thức

- Đúng tài khoản tổ chức/chủ sở hữu và đúng định danh ứng dụng.
- Đúng bản build, phiên bản, signing và môi trường backend.
- Kết quả kiểm thử chức năng và nâng cấp được xác nhận.
- Thông tin cửa hàng, quyền riêng tư và các mục khai báo đáp ứng chính sách hiện hành.
- Người phê duyệt phát hành có thẩm quyền; người thao tác production đúng phạm vi quyền.
- Có kế hoạch staged rollout, giám sát crash hoặc biện pháp xử lý sự cố phù hợp.
- Có đầu mối tiếp nhận cảnh báo và quyền xem các báo cáo cần thiết sau phát hành.

## 13. Tình huống mẫu: tổ chức nhóm phát triển hai nền tảng

Một công ty xây ứng dụng quản lý phiếu bảo trì cho cả Android và iOS. Nhóm gồm:

- **01 Product Owner:** quyết định phạm vi sản phẩm và phê duyệt ra mắt.
- **02 Developer Android/iOS:** xây tính năng, sửa lỗi SDK gốc, kiểm tra vòng đời và quyền.
- **01 Developer đa nền tảng:** hỗ trợ mã chung hoặc UI theo giải pháp đã chọn.
- **01 QA:** kiểm thử ứng dụng với mạng yếu, offline, quyền bị từ chối và các bản nâng cấp.
- **01 Release engineer:** quản lý pipeline build và luồng phát hành.
- **01 Finance/Operations:** theo dõi thanh toán, chứng từ và nghĩa vụ tài khoản.

Công ty sở hữu tài khoản phát triển. Developer cần push code và dùng kênh thử nghiệm; QA chỉ cần tiếp cận bản build và báo cáo lỗi; Release engineer thực hiện đưa bản lên kênh thử và production sau khi Product Owner phê duyệt; Finance chỉ cần phần tài chính.

### 13.1. Quyết định phân quyền

| Vai trò | Play Console | App Store Connect/Apple Developer | Hệ thống khác |
|---|---|---|---|
| Product Owner | Xem trạng thái release; quyền phê duyệt theo quy trình nội bộ | Xem thông tin app và tình trạng xét duyệt cần thiết | Quyền phê duyệt trong issue tracker/release workflow |
| Developer | Quyền cần để dùng test track hoặc xem thông tin kỹ thuật; không mặc định production | Vai trò kỹ thuật với app được giao; quyền signing nếu thực sự cần | Git, CI build thử, Firebase dev |
| QA | Tester/đọc thông tin thử nghiệm đủ dùng | TestFlight tester hoặc quyền test phù hợp | Issue tracker, bản build thử, dữ liệu test |
| Release engineer | Quyền xử lý release theo app/tracks được giao | Vai trò đủ thao tác upload/release trong phạm vi app | CI protected environment, credential phù hợp |
| Finance | Quyền tài chính khi cần | Quyền báo cáo/tài chính khi cần | Hệ thống kế toán |
| Quản trị được ủy quyền | Quản trị người dùng và rà soát quyền trong phạm vi cho phép | Quản trị quyền và theo dõi chương trình | IAM, quản lý secret, audit |

Bảng là một **phương án cấp quyền dự kiến**, phải ánh xạ lại vào danh sách quyền thực tế của từng nền tảng. Các bước phê duyệt nội bộ có thể nằm trong công cụ CI hoặc quản lý phát hành; không nên giả định Play Console hoặc App Store Connect luôn cung cấp một bước duyệt tương ứng theo đúng yêu cầu công ty.

### 13.2. Kiểm tra quyền theo kịch bản

Trước khi giao dự án:

1. Developer đăng nhập tài khoản cá nhân, nhìn thấy đúng app và có thể lấy bản test.
2. Developer không có quyền thay thông tin tài chính hoặc xuất bản production nếu không được giao.
3. QA cài ứng dụng thử, tạo bug report và không thấy khu vực khóa ký.
4. Release engineer có thể tải build lên test, nhưng việc phát hành production cần đi qua quy tắc phê duyệt nội bộ đã đặt.
5. Finance xem được dữ liệu thanh toán cần thiết, không có quyền thay mã nguồn.
6. CI chạy bằng danh tính tự động hóa; tắt quyền tài khoản một Developer không làm pipeline ngừng chạy.
7. Khi người làm thuê hết hợp đồng, nhóm có thể thu hồi quyền mà vẫn giữ quyền sở hữu ứng dụng và khả năng cập nhật.

Kiểm tra **quyền không được có** cũng quan trọng như kiểm tra quyền được cấp: đăng nhập thành công chưa chứng minh mô hình phân quyền đã an toàn.

## 14. Các trường hợp đặc biệt cần quyết định trước

### 14.1. Nhóm chỉ có một lập trình viên

Một người có thể đảm nhiệm cả phát triển, QA và phát hành ở giai đoạn đầu. Tuy nhiên, vẫn cần danh sách tài sản sở hữu, tài khoản đứng tên phù hợp, kho bí mật an toàn và quy trình khôi phục. Khi đội lớn lên, nên tách quyền phát hành và tài chính khỏi quyền dev mặc định.

### 14.2. Đơn vị thuê ngoài

Khách hàng nên kiểm soát tài khoản và tài sản theo thỏa thuận sở hữu sản phẩm. Đối tác được mời vào đúng ứng dụng, kho mã, môi trường và thời hạn hợp đồng. Hợp đồng/bàn giao nên liệt kê quyền trên cửa hàng, mã nguồn, quyền dùng signing, backend/Firebase, analytics, crash logs, hình ảnh và tên miền liên quan.

### 14.3. Nhiều ứng dụng trên một tài khoản tổ chức

Đừng mặc định tất cả nhóm đều cần quyền cấp tài khoản. Phân quyền theo app khi được hỗ trợ, giới hạn người phát hành và cân nhắc tách dự án cloud/CI để giảm ảnh hưởng chéo. Nếu có nhiều pháp nhân sở hữu sản phẩm, cần đánh giá tư cách đăng ký thay vì tùy tiện gom tất cả ứng dụng dưới một tài khoản.

### 14.4. Nhân sự dùng Windows nhưng dự án có iOS

Developer có thể viết logic dùng chung hoặc một số mã ứng dụng từ nhiều môi trường, nhưng build/ký/phát hành iOS gốc cần hạ tầng macOS/Xcode phù hợp. Phân quyền phải bao phủ máy build hoặc CI macOS, signing certificate và App Store Connect; tài khoản Apple Account của một cá nhân không phải giải pháp thay thế cho quy trình ký tập trung.

### 14.5. Ứng dụng cần camera, thông báo và đồng bộ nền

Ngoài store access, nhóm có thể cần quyền cấu hình **Bundle ID/capabilities/APNs**, **Firebase/Google Cloud**, backend và cơ chế định danh người dùng. Chỉ cấp quyền cấu hình nhạy cảm cho người thật sự triển khai; developer dùng SDK camera hoặc API WorkManager không cần mặc định quyền quản trị cửa hàng và toàn bộ dự án cloud.

## 15. Những sai lầm phổ biến

| Sai lầm | Vì sao gây vấn đề | Hướng xử lý |
|---|---|---|
| Đăng ký tài khoản tổ chức bằng thông tin cá nhân của nhà thầu | Chủ sở hữu dài hạn có thể bị phụ thuộc nhà thầu | Xác lập pháp nhân/đơn vị sở hữu trước khi tạo app |
| Cả nhóm dùng chung tài khoản Owner/Account Holder | Không truy vết và khó thu hồi | Mời thành viên dùng danh tính riêng |
| Ai cũng có quyền production để “tiện” | Tăng rủi ro phát hành nhầm hoặc thay quyền | Cấp theo công việc và phê duyệt release |
| Nhầm quyền Play Console với Firebase/Google Cloud | Quyền truy cập backend có thể sai hoặc thiếu | Quản lý IAM từng hệ thống riêng |
| Nhầm quyền App Store Connect với quyền ký iOS | Build hoặc cấu hình capabilities thất bại | Kiểm tra quyền signing và ứng dụng cụ thể |
| Dùng credential cá nhân trong CI | Pipeline hỏng khi nhân sự thay đổi | Service identity/API key phù hợp |
| Lưu private key trong repo hoặc chat | Rò rỉ credential | Secret manager và quy trình chia sẻ an toàn |
| Chỉ có một bản upload key trên laptop | Khó phát hành nếu mất máy | Sao lưu có kiểm soát và kế hoạch khôi phục |
| Thu hồi/xóa chứng chỉ ngay khi nhân sự nghỉ | Có thể làm hỏng quy trình ký | Xác định tác động và thay thế theo trình tự |
| QA phải có quyền Admin mới được test | Mở rộng quyền không cần | Dùng kênh thử nghiệm/tester và quyền xem phù hợp |
| Không có quy trình offboarding | Quyền nhà thầu tồn tại sau dự án | Danh sách hệ thống, hạn sử dụng, kiểm tra thu hồi |
| Không theo dõi gia hạn/điều khoản | Gián đoạn tài khoản hoặc phát hành | Giao đầu mối phụ trách, lịch rà soát |
| Dựa vào tên role mà không thử quyền thật | Người dùng có thể có quyền quá mức hoặc thiếu quyền | Kiểm thử thao tác được phép và không được phép |
| Chỉ kiểm tra app build chạy trên máy dev | Release có thể thất bại do signing/permission | Chạy thử đường build và phát hành đầy đủ |

## 16. Bài tập thực hành

**Tình huống giả định:** Công ty **Delta Service** phát triển ứng dụng bảo trì hiện trường cho Android và iOS. Đơn vị đứng tên và vận hành dài hạn là công ty. Nhóm gồm: một đại diện pháp lý, một quản trị kỹ thuật, hai developer, một QA hợp đồng trong **30 ngày**, một người quản lý nội dung và một release engineer. Ứng dụng có camera, lưu phiếu offline, đồng bộ nền và thông báo đẩy. Công ty sử dụng Git, CI/CD và Firebase; bản production phải được Product Owner phê duyệt trước khi release.

### Nhiệm vụ

1. Giải thích **ai nên đứng tên tài khoản phát triển**, ai được quản trị thành viên và ai được quyền thao tác bản production. Nêu tại sao.
2. Lập ma trận quyền cho **Google Play Console**, **App Store Connect**, **Git**, **CI** và **Firebase**, với phạm vi **dev/test/prod** nếu hệ thống hỗ trợ.
3. QA hợp đồng cần làm gì để cài bản Android/iOS thử nghiệm? Những quyền nào không cần cấp?
4. Hãy mô tả hai loại khóa/credential quan trọng trong luồng Android và iOS, nơi lưu, người/công việc được sử dụng và cách xử lý khi một nhân viên có quyền rời nhóm.
5. Thiết kế luồng từ pull request đến production, gồm ít nhất một bước kiểm thử và một bước phê duyệt.
6. Nếu release engineer nghỉ trước ngày phát hành, những tài sản và quyền nào phải được kiểm tra để pipeline vẫn hoạt động?
7. Giả sử một developer yêu cầu quyền Admin trong Play Console để “xem crash và chạy test”. Bạn sẽ xác minh nhu cầu và cấp quyền theo cách nào?

### Gợi ý tự đối chiếu

<details>
<summary>Xem gợi ý sau khi đã tự giải</summary>

**Sở hữu:** Công ty là đơn vị đăng ký phù hợp nếu đáp ứng điều kiện chương trình. Account Holder/Owner là người đủ thẩm quyền; quản trị viên có quyền mời/thu hồi người dùng trong phạm vi nền tảng. Release engineer thao tác release theo phân quyền, còn Product Owner phê duyệt ở quy trình nội bộ.

**Ma trận:** Developer cần quyền Git, CI build thử và Firebase dev theo nhiệm vụ; QA cần TestFlight/test track/issue tracker; người nội dung cần quyền sửa metadata liên quan; release engineer cần quyền ký và tải/phát hành bản trong phạm vi được duyệt; tài chính và quản trị tài khoản không tự động trao quyền cho developer.

**Tester:** QA có thể cài qua cơ chế tester Android và TestFlight, không cần quản trị toàn tài khoản, production release hoặc xem khóa ký.

**Bí mật:** Android có upload key/keystore cho quy trình Play App Signing; iOS có certificate/private key/provisioning và API key phù hợp với CI. Lưu trong secret manager, quản trị quyền đọc và đánh giá rotate/revoke nếu người có quyền rời nhóm. Không nhầm API key upload với signing key.

**Release:** pull request → review → unit/UI test → CI build → test track/TestFlight → QA xác nhận → Product Owner duyệt → release engineer thực hiện production → theo dõi crash và có hướng xử lý sự cố.

**Thay nhân sự:** kiểm tra người thay thế hợp lệ, quyền cửa hàng, API identity, signing credentials, CI environment, thông báo giám sát, hóa đơn/gia hạn và hướng dẫn chuyển giao. Không để pipeline phụ thuộc mật khẩu của người đã nghỉ.

**Yêu cầu Admin:** xác định hai tác vụ thực tế (xem crash và thử bản build), tìm quyền xem/kiểm thử nhỏ nhất trên từng hệ thống, cấp theo app và thời hạn nếu được, rồi thử xác nhận người đó không thể thay người dùng/tài chính hoặc phát hành production.

</details>

## 17. Checklist triển khai thực tế

- [ ] Đã xác định ai là chủ sở hữu pháp lý và vì sao chọn tài khoản cá nhân/tổ chức.
- [ ] Hồ sơ đăng ký, phương tiện thanh toán và người chịu trách nhiệm gia hạn được kiểm soát.
- [ ] Các tài khoản quyền cao sử dụng xác thực mạnh và có quy trình khôi phục hợp lệ.
- [ ] Package name/Bundle ID và chiến lược signing được xác lập trước phát hành.
- [ ] Google Play Console, Apple Developer và App Store Connect đã có quyền được phân công theo công việc.
- [ ] Quyền được giới hạn theo app, môi trường, hành động và thời hạn khi nền tảng hỗ trợ.
- [ ] Git, CI/CD, Firebase/Google Cloud, backend và secret manager có ma trận quyền riêng.
- [ ] CI dùng danh tính tự động hóa phù hợp; không lưu mật khẩu/khóa riêng trong repo hoặc log.
- [ ] Kênh test Android và TestFlight đã được kiểm chứng bằng tài khoản tester thật.
- [ ] Pipeline build, ký, kiểm thử và phát hành đã được thử trên cả Android/iOS.
- [ ] Có bước phê duyệt nội bộ trước production và người chịu trách nhiệm theo dõi sau phát hành.
- [ ] Quy trình onboarding/offboarding, bàn giao và rà soát quyền định kỳ được ghi nhận.
- [ ] Có phương án thay người chịu trách nhiệm khi vắng mặt, đúng với giới hạn của nền tảng.
- [ ] Mọi quyền cấp cao đã được thử cả **thao tác được phép** lẫn **thao tác không được phép**.

**Ghi nhớ:** Thiết lập tài khoản phát triển là bài toán **quyền sở hữu, phân quyền và tính liên tục vận hành** xuyên suốt vòng đời Android/iOS. Một môi trường phát triển tốt giúp developer, QA, người phát hành và nhóm hỗ trợ làm đúng nhiệm vụ mà không phải dùng chung tài khoản tối cao. Khóa ký, quyền production, dữ liệu và CI phải được quản lý bằng quy trình rõ ràng; việc chọn SDK gốc hay đa nền tảng không làm mất đi những trách nhiệm đó.
