# Phân biệt đăng nhập Portal với thông tin xác thực dành cho công cụ

Khi xuất bản thư viện JVM lên Maven Central, một người có thể đăng nhập Central Portal bằng tài khoản của mình để quản lý namespace, theo dõi lần phát hành và quản trị quyền truy cập. Trong khi đó, Maven, Gradle hoặc pipeline CI/CD cần một cách xác thực phù hợp để gửi artifact tự động. Hai hoạt động này liên quan với nhau nhưng **không sử dụng cùng một loại thông tin xác thực**.

Central Portal dùng thông tin đăng nhập tài khoản để xác thực người đang thao tác trên giao diện. Công cụ phát hành nên dùng **user token** được tạo cho mục đích tự động hóa, thường gồm một cặp token username và token password. Không đưa mật khẩu đăng nhập Portal vào POM, settings.xml, Gradle build file hoặc biến môi trường của CI.

## 1. Hai loại thông tin xác thực phục vụ hai mục đích

| Nội dung | Đăng nhập Central Portal | User token dành cho công cụ |
| --- | --- | --- |
| Người hoặc thành phần sử dụng | Maintainer thao tác trực tiếp trên trình duyệt | Maven, Gradle, plugin phát hành hoặc CI/CD |
| Mục đích | Quản lý tài khoản, namespace, quyền và trạng thái phát hành | Xác thực thao tác publish từ công cụ được cấp quyền |
| Hình thức | Tài khoản Portal và phương thức đăng nhập được cấu hình, có thể kèm SSO/MFA | Cặp token username và token password do Portal cấp |
| Nơi sử dụng | Phiên đăng nhập trong trình duyệt | Kho bí mật, Maven settings hoặc cấu hình plugin/Gradle được bảo vệ |
| Có nên đưa vào mã nguồn? | Không | Không |
| Có thể dùng thay cho nhau? | Không; mật khẩu Portal không phải publishing token | Không; token không phải thông tin để đăng nhập giao diện Portal |

**User token không phải một tài khoản Portal mới.** Token là thông tin xác thực dành cho công cụ, hoạt động trong phạm vi quyền mà tài khoản hoặc chủ thể phát hành được cấp. Tạo token không tự xác minh namespace, không cấp quyền sở hữu tên miền và không mở rộng quyền publish vượt quá quyền được cho phép.

Một người có thể đăng nhập Portal thành công nhưng chưa có quyền publish vào namespace cần dùng. Ngược lại, CI có thể sử dụng một token hợp lệ để thực hiện release mà không cần mở trình duyệt hoặc đăng nhập Portal trong lúc build.

## 2. Những loại bí mật khác cũng không được nhầm lẫn

Trong một quy trình phát hành có thể có nhiều loại thông tin nhạy cảm:

| Loại | Dùng để làm gì? | Không dùng để làm gì? |
| --- | --- | --- |
| Mật khẩu/SSO của Portal | Đăng nhập giao diện quản trị | Không đặt làm username/password cho plugin publish |
| User token username/password | Xác thực công cụ phát hành với Central | Không đăng nhập giao diện Portal, không thay khóa ký |
| Khóa riêng OpenPGP/GPG và passphrase | Ký artifact để người nhận kiểm chứng chữ ký | Không xác thực tài khoản Central Portal |
| Credentials của repository nội bộ | Đọc hoặc ghi artifact tại Nexus/Artifactory/kho riêng | Không mặc định có quyền publish Maven Central |
| DNS challenge hoặc bằng chứng danh tính | Chứng minh quyền sử dụng namespace theo quy trình xác minh | Không phải publishing token để gửi artifact |

Các bước này giải quyết những vấn đề khác nhau: **xác minh chủ thể**, **cấp quyền truy cập**, **xác thực công cụ** và **ký nội dung artifact**. Không một loại bí mật nào thay thế được toàn bộ các bước còn lại.

## 3. Tạo và quản lý user token

Central Portal cung cấp cơ chế tạo user token để công cụ sử dụng khi publish. Tên mục, vị trí nút và cách hiển thị có thể thay đổi theo giao diện Portal; hãy làm theo hướng dẫn đang hiển thị trong tài khoản của tổ chức tại thời điểm tạo.

Quy trình tổng quát:

1. Maintainer đăng nhập Central Portal bằng tài khoản được tổ chức quản lý.
2. Mở khu vực quản lý user token theo hướng dẫn trong Portal.
3. Tạo token cho nhu cầu phát hành, đặt tên có thể nhận diện mục đích nếu Portal hỗ trợ nhãn.
4. Lưu lại **cả token username và token password** theo cách an toàn. Một số giao diện chỉ hiển thị đầy đủ giá trị bí mật tại thời điểm tạo; nếu mất, có thể cần tạo token mới.
5. Đưa hai giá trị vào secret store của môi trường cần publish.
6. Thử xác thực bằng một quy trình phát hành có kiểm soát và xác minh quyền namespace.
7. Ghi nhận chủ sở hữu, mục đích sử dụng, nơi lưu và lịch rà soát/thu hồi token.

Không chụp màn hình, gửi chat, ghi vào ticket công khai hoặc dán token vào tài liệu hướng dẫn. Tài liệu chỉ nên lưu **tên secret** hoặc tên biến môi trường, không lưu giá trị token.

### Token có tạo quyền publish không?

Token là thông tin xác thực của chủ thể đã được cấp quyền. Nếu tài khoản chưa được phép publish namespace hoặc thao tác không được quyền quản trị cho phép, việc tạo token không tự khắc phục được điều đó. Khi gặp lỗi quyền, cần kiểm tra namespace và quyền tài khoản trước khi tạo thêm nhiều token.

## 4. Cấu hình Maven dùng user token

Maven thường lấy thông tin xác thực từ phần tử server trong file settings.xml. Plugin phát hành tham chiếu server bằng một ID để biết phải sử dụng cặp username/password nào.

Ví dụ cấu hình trong file settings.xml:

~~~xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username>INJECT_CENTRAL_TOKEN_USERNAME_AT_RUNTIME</username>
            <password>INJECT_CENTRAL_TOKEN_PASSWORD_AT_RUNTIME</password>
        </server>
    </servers>
</settings>
~~~

Hai placeholder trong ví dụ được thay bằng **giá trị user token** do Portal cấp khi settings được cung cấp cho tiến trình Maven. Không commit file settings đã được điền bí mật vào repository.

Plugin phát hành trong pom.xml cần tham chiếu đúng server ID:

~~~xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <version>YOUR_APPROVED_PLUGIN_VERSION</version>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
    </configuration>
</plugin>
~~~

Thay YOUR_APPROVED_PLUGIN_VERSION bằng phiên bản plugin đã được dự án chọn và ghim. Giá trị publishingServerId phải trùng với id trong settings.xml. Plugin cụ thể có thể có thêm cấu hình cho staging, tự động publish hoặc thời gian chờ; hãy kiểm tra tài liệu phiên bản đang dùng.

### Server ID không phải token

Ba giá trị có vai trò khác nhau:

- Server ID như central là **tên tham chiếu** giữa POM/plugin và settings.xml.
- Username là phần token username do Portal cấp.
- Password là phần token password tương ứng.

Nếu POM dùng publishingServerId là central nhưng settings.xml chỉ có server ID khác, Maven sẽ không tìm thấy credentials theo tham chiếu đó. Không sửa bằng cách ghi token trực tiếp vào POM.

### Vị trí settings.xml

Maven thường đọc user settings tại thư mục .m2/settings.xml trong home của người dùng, hoặc file được chỉ định qua tùy chọn -s. CI có thể tạo settings tạm thời trong workspace bảo vệ hoặc cung cấp qua secret file. Không commit file có token vào repository; không in nội dung settings ra log.

## 5. Cấp user token cho Gradle và CI/CD

Gradle có nhiều cách publish, gồm maven-publish đến một Maven repository và các plugin chuyên dụng tích hợp Central Portal. Phần cấu hình nhận credentials phụ thuộc plugin, nhưng nguyên tắc chung không đổi: **đưa cặp user token vào nơi plugin yêu cầu username/password**, không dùng mật khẩu Portal.

### Ví dụ về cách lấy credentials từ biến môi trường

Với một Maven repository dùng cơ chế xác thực username/password, Gradle Kotlin DSL có thể đọc giá trị từ environment:

~~~kotlin
publishing {
    repositories {
        maven {
            name = "releaseRepository"
            url = uri("https://repo.example.org/maven/releases")
            credentials {
                username =
                    providers.environmentVariable("CENTRAL_TOKEN_USERNAME").orNull
                password =
                    providers.environmentVariable("CENTRAL_TOKEN_PASSWORD").orNull
            }
        }
    }
}
~~~

Đây là ví dụ cách đưa credentials vào một Maven repository thông thường. URL ví dụ là kho giả định; đoạn cấu hình không tự biến repository đó thành Central Portal. Khi dùng plugin chuyên dụng để publish Central Portal, cần đặt hai giá trị token vào đúng thuộc tính mà plugin đó quy định. Không mặc định rằng khối maven-publish ở trên thay thế cấu hình của plugin Central.

### Nơi lưu credentials cho Gradle

Có thể cung cấp token qua:

- Secret hoặc protected variable của CI/CD.
- Gradle user-level properties trong thư mục người dùng, không thuộc Git repository.
- Secret manager của tổ chức, được job truy xuất trong thời gian chạy.

Không đặt giá trị thật trong gradle.properties nằm trong repository, build.gradle.kts, settings.gradle.kts hoặc file cấu hình dùng chung. Nếu dùng Gradle properties, chỉ đưa tên property vào cấu hình và cung cấp giá trị từ nơi lưu bí mật phù hợp.

### Ví dụ ánh xạ secrets vào job CI

Một pipeline có thể khai báo biến môi trường từ secret store:

~~~yaml
steps:
  - name: Publish release
    env:
      CENTRAL_TOKEN_USERNAME: <secret-reference-for-token-username>
      CENTRAL_TOKEN_PASSWORD: <secret-reference-for-token-password>
    run: ./mvnw -B deploy
~~~

Đây là cấu trúc minh họa, không phải cú pháp secrets của một nền tảng CI cụ thể. Trong nền tảng thực tế, dùng cơ chế tham chiếu secret của nền tảng đó. Bảo đảm job chỉ chạy trên nhánh/tag release được phê duyệt, giới hạn người có quyền sửa workflow và không bật chế độ in lệnh hoặc môi trường chứa token.

Không truyền token trên command line kiểu -Dpassword=... vì tham số có thể bị lưu trong shell history, process list hoặc log. Cũng không dùng lệnh debug có thể in toàn bộ environment.

## 6. Tách quyền thao tác Portal khỏi quyền chạy pipeline

Một tổ chức nên xác định rõ ai cần đăng nhập Portal và thành phần nào cần token:

| Vai trò | Trách nhiệm | Thông tin xác thực phù hợp |
| --- | --- | --- |
| Chủ sở hữu namespace | Quản lý quyền sử dụng namespace và duy trì bằng chứng xác minh | Tài khoản Portal của tổ chức hoặc chủ thể có thẩm quyền |
| Maintainer release | Chuẩn bị, duyệt và theo dõi bản phát hành | Tài khoản Portal được cấp quyền; token chỉ khi cần chạy công cụ |
| CI/CD publisher | Chạy job publish đã được phê duyệt | User token được lưu trong secret store |
| Người tiêu thụ thư viện | Tải dependency công khai từ Maven Central | Thường không cần publishing token hoặc tài khoản Portal |
| Người ký artifact | Quản lý khóa ký và thực hiện ký | Khóa riêng/passphrase được bảo vệ riêng |

Đặc biệt, **đọc artifact công khai và xuất bản artifact là hai hành động khác nhau**. Ứng dụng thường có thể tải thư viện công khai từ Maven Central mà không cần user token. Không yêu cầu toàn bộ developer trong nhóm giữ publishing token chỉ để build hoặc chạy test.

Một mô hình quản trị hợp lý là:

1. Maintainer dùng Portal để quản lý namespace, xác minh trạng thái và giám sát release.
2. Một tài khoản hoặc nhóm có thẩm quyền quản lý user token dành cho CI.
3. CI chỉ nhận token trong job phát hành, từ secret store được kiểm soát.
4. Người review kiểm tra thay đổi POM, version và workflow trước khi job được phép publish.
5. Khi thay đổi nhân sự hoặc pipeline, token liên quan được rà soát và thu hồi nếu không còn cần.

## 7. Bảo vệ, luân chuyển và thu hồi token

User token có thể cho phép thực hiện hành động phát hành trong phạm vi quyền của chủ thể. Nếu token bị lộ, người khác có thể sử dụng nó để gửi yêu cầu xác thực đến dịch vụ xuất bản. Vì vậy, cần bảo vệ token như một bí mật có khả năng tác động đến chuỗi cung ứng phần mềm.

### Nguyên tắc bảo vệ

- **Không commit:** không đưa token vào Git, POM, build script, Docker image, file mẫu hoặc tài liệu.
- **Không chia sẻ qua kênh thường:** tránh chat, email không bảo vệ, issue tracker hoặc log.
- **Giới hạn nơi sử dụng:** chỉ job release được phép đọc token; job pull request từ fork hoặc mã chưa tin cậy không được tiếp cận secrets.
- **Giảm thời gian tồn tại:** chỉ nạp token trong bước publish, không xuất toàn bộ môi trường ra các bước build khác.
- **Che log:** tránh echo biến, dump cấu hình Maven/Gradle hoặc chạy chế độ debug có thể tiết lộ credentials.
- **Rà soát định kỳ:** kiểm tra token còn được sử dụng, chủ sở hữu còn phù hợp và quyền namespace vẫn đúng.

### Khi cần luân chuyển token

Luân chuyển khi đến kỳ rà soát của tổ chức, thay đổi người quản trị, chuyển hệ thống CI, thay đổi chính sách truy cập hoặc có dấu hiệu token không còn an toàn.

Quy trình tổng quát:

1. Tạo token mới trong Portal theo quyền của chủ thể được phép.
2. Lưu cặp giá trị mới vào secret store với tên/phiên bản có thể quản lý.
3. Cập nhật pipeline hoặc cấu hình môi trường sang secret mới.
4. Chạy một lần kiểm tra phát hành có kiểm soát, xác nhận xác thực và quyền thao tác.
5. Thu hồi token cũ khi đã xác nhận chuyển đổi thành công.
6. Ghi nhận thời điểm, người thực hiện và hệ thống đã cập nhật; không ghi giá trị bí mật.

Nếu nghi ngờ token đã bị lộ, thu hồi hoặc vô hiệu hóa token bị ảnh hưởng càng sớm càng tốt, rà soát log truy cập và lịch sử phát hành, sau đó cấp token mới. Không chỉ xóa token khỏi file hiện tại vì bản sao có thể vẫn còn trong Git history, log hoặc artifact build.

## 8. Phân biệt lỗi xác thực và lỗi quyền

Khi job publish thất bại, không nên tạo token mới liên tục trước khi xác định nguyên nhân.

| Dấu hiệu | Nguyên nhân có thể | Việc cần kiểm tra |
| --- | --- | --- |
| HTTP 401 hoặc thông báo authentication failed | Dùng mật khẩu Portal thay cho user token, token sai, thiếu một phần cặp token, token bị thu hồi hoặc biến môi trường chưa được cấp | Kiểm tra secret mapping, cặp username/password và trạng thái token trong Portal |
| HTTP 403 hoặc thông báo permission denied | Tài khoản/token xác thực được nhưng không có quyền với namespace hoặc thao tác đang thực hiện | Kiểm tra namespace đã xác minh, quyền của chủ thể và quyền publish |
| Plugin báo không tìm thấy server credentials | publishingServerId không trùng server id trong settings.xml hoặc settings không được nạp | Đối chiếu server ID, file settings và tham số Maven đang dùng |
| Maven/Gradle báo username/password rỗng | Secret chưa được cấp cho job, tên biến sai hoặc job chạy trong ngữ cảnh không được truy cập secrets | Kiểm tra tên secret và quyền workflow; không in giá trị bí mật |
| Portal đăng nhập được nhưng CI publish thất bại | Phiên Portal không chứng minh token của CI hợp lệ | Kiểm tra riêng user token và cấu hình công cụ |
| CI publish được nhưng người dùng không đăng nhập Portal được | Token và phiên đăng nhập giao diện là hai cơ chế riêng | Kiểm tra tài khoản Portal, SSO/MFA và trạng thái tài khoản |
| Tải dependency công khai thất bại | Lỗi repository, mạng, mirror hoặc cấu hình đọc dependency | Kiểm tra nguồn repository; không thêm publishing token vào dependency chỉ để thử |

Mã HTTP là gợi ý chẩn đoán, không phải kết luận duy nhất. Dịch vụ có thể trả thông báo khác tùy endpoint, trạng thái tài khoản hoặc cách che thông tin. Luôn đối chiếu nội dung lỗi, log không chứa bí mật và quyền thực tế của tài khoản.

## 9. Checklist trước khi bật publish trong CI

Trước khi cho phép pipeline phát hành, xác nhận:

1. Namespace đích đã được xác minh và tài khoản sở hữu có quyền publish.
2. User token được tạo riêng cho mục đích công cụ; không dùng mật khẩu Portal.
3. Cả token username và token password đã được lưu trong secret store.
4. POM/plugin hoặc Gradle publishing plugin tham chiếu đúng secret theo tài liệu của phiên bản đang dùng.
5. Server ID trong Maven settings khớp publishingServerId của plugin.
6. Job release chỉ chạy ở nhánh/tag và sự kiện đã được phê duyệt.
7. Job từ fork hoặc mã chưa tin cậy không thể đọc secrets.
8. Log không in environment, token, settings hoặc cấu hình chứa bí mật.
9. Có người chịu trách nhiệm luân chuyển và thu hồi token.
10. Khóa ký artifact và passphrase được bảo vệ riêng, không dùng chung với publishing token.

Không cần cấp publishing token cho bước build/test chỉ tải dependency công khai. Có thể tách pipeline kiểm tra chất lượng khỏi pipeline phát hành để giảm số job và người có khả năng tiếp cận token.

## 10. Bài tập thực hành

### Bài tập 1: Portal login thành công, Maven deploy thất bại

Maintainer đăng nhập Central Portal bình thường. Khi chạy Maven deploy, server trả về lỗi xác thực.

**Câu hỏi:** Có nên thay token trong settings.xml bằng mật khẩu Portal để thử không?

**Đáp án:** Không. Kiểm tra xem settings.xml đang dùng cặp user token username/password hay chưa, secret có được nạp vào môi trường Maven không và publishingServerId có khớp server ID không. Mật khẩu Portal không phải publishing token.

### Bài tập 2: Xác định loại thông tin xác thực

Một nhóm có bốn giá trị: mật khẩu Portal, user token username/password, khóa riêng GPG và credentials của Nexus nội bộ.

**Câu hỏi:** Giá trị nào dùng cho công cụ publish Central, giá trị nào dùng để ký artifact và giá trị nào chỉ dùng cho repository nội bộ?

**Đáp án:** Cặp user token username/password dành cho công cụ publish Central; khóa riêng GPG và passphrase dùng để ký artifact; credentials Nexus dùng cho repository nội bộ. Mật khẩu Portal dùng cho phiên đăng nhập giao diện theo phương thức tài khoản.

### Bài tập 3: CI báo thiếu server credentials

Plugin Maven khai báo publishingServerId là central, nhưng settings.xml chỉ có server ID là maven-central.

**Câu hỏi:** Cần sửa ở đâu?

**Đáp án:** Đồng bộ tên server ID ở settings.xml và publishingServerId trong plugin. Có thể đổi một trong hai thành cùng giá trị, ví dụ central. Không ghi token trực tiếp vào POM.

### Bài tập 4: Người tiêu thụ cần token không?

Một developer chỉ muốn thêm dependency công khai từ Maven Central và chạy test ở máy cá nhân.

**Câu hỏi:** Có cần tạo publishing token cho developer đó không?

**Đáp án:** Thông thường không. Việc tải artifact công khai là thao tác đọc; publishing token dành cho hoạt động xuất bản. Chỉ người hoặc job thực sự cần publish mới nên được cấp thông tin xác thực đó.

### Bài tập 5: Token bị lộ trong log

Pipeline vô tình in ra token trong log của một job release.

**Câu hỏi:** Chỉ xóa dòng log hoặc sửa workflow có đủ không?

**Đáp án:** Không. Cần thu hồi/vô hiệu hóa token bị lộ, rà soát log và lịch sử phát hành để phát hiện sử dụng trái phép, cấp token mới, cập nhật secret store và sửa pipeline để tránh lặp lại. Xóa log ở nơi có thể kiểm soát là bước bổ sung, không thay thế thu hồi token.

### Bài tập 6: CI xác thực được nhưng không có quyền namespace

Token được nạp đúng và dịch vụ xác thực thành công, nhưng publish bị từ chối do namespace.

**Câu hỏi:** Có nên tạo thêm token từ cùng tài khoản?

**Đáp án:** Không nên. Token mới không tự cấp quyền namespace. Cần kiểm tra namespace đã được xác minh, chủ thể tài khoản có quyền publish hay chưa và tọa độ GAV có nằm trong phạm vi được phép không.

Một quy trình an toàn tách rõ **tài khoản Portal, user token cho công cụ, quyền namespace và khóa ký artifact**. Khi mỗi loại thông tin xác thực được lưu đúng nơi, cấp đúng người và có quy trình luân chuyển/thu hồi, nhóm có thể tự động hóa phát hành Maven Central mà vẫn duy trì khả năng kiểm soát và truy vết nguồn gốc thư viện.
