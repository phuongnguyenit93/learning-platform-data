# Lưu token trong kho bí mật CI thay vì mã nguồn hoặc POM

Một pipeline phát hành thư viện JVM cần xác thực với dịch vụ nhận bản phát hành. Với Maven Central, publisher thường sử dụng user token được tạo cho tài khoản phát hành trong Central Portal. Nếu đưa token vào POM, script build, Git hoặc log CI, bất kỳ ai đọc được những nơi đó đều có thể tìm cách sử dụng credential để thực hiện hành động dưới danh tính publisher.

Ví dụ, một nhóm lưu token Central trực tiếp trong POM để quy trình phát hành chạy được trên máy developer. POM được commit, nhân bản sang fork hoặc đóng gói cùng source. Token có thể bị lộ ngay cả khi JAR không chứa mã nguồn. **Credential phát hành phải được giữ trong kho bí mật của CI/CD và chỉ được cấp cho job phát hành đáng tin cậy tại thời điểm cần dùng.**

Bài thuộc chương **Token xuất bản**, tập trung vào việc quản lý token cho quy trình xuất bản Maven Central: phân biệt token với các bí mật khác, lưu trong secret store, đưa vào Maven/Gradle mà không ghi vào source, giới hạn job được phép sử dụng, xoay vòng/thu hồi và xử lý sự cố lộ credential.

## 1. Token xuất bản là gì và bảo vệ điều gì?

Token xuất bản là credential cho phép một công cụ hoặc pipeline xác thực với dịch vụ phát hành. Trong quy trình Maven Central, publisher có thể tạo user token trong Central Portal và cấu hình công cụ publish sử dụng cặp thông tin xác thực tương ứng theo hướng dẫn hiện hành.

Token cần được coi như mật khẩu: người có token và quyền tương ứng có thể thực hiện hành động thay mặt publisher. Vì vậy, bảo vệ token là bảo vệ **quyền phát hành artifact**, không chỉ là bảo vệ một chuỗi ký tự.

### 1.1. Phân biệt các loại thông tin xác thực

| Thành phần | Dùng để làm gì? | Nơi quản lý phù hợp |
|---|---|---|
| Central Portal user token | Xác thực publisher khi gửi/phát hành bundle lên Central | CI secret store hoặc secret manager |
| Mật khẩu tài khoản Portal | Đăng nhập tài khoản người dùng | Password manager; không dùng thay token trong pipeline |
| GPG/PGP private key | Ký artifact để consumer có thể kiểm tra chữ ký | Secret store hoặc hệ thống quản lý khóa |
| Passphrase của khóa ký | Mở khóa private key khi ký | Secret store, tách biệt với file khóa |
| Credential repository nội bộ | Upload artifact vào Nexus/Artifactory hoặc kho khác | Secret store riêng theo môi trường/repository |
| Credential đọc dependency | Truy cập kho private khi build | Secret store hoặc cấu hình môi trường consumer |

Các credential này có mục đích khác nhau. Token Central không thay thế khóa ký PGP; khóa ký không cấp quyền upload; mật khẩu tài khoản Portal không nên được đưa vào POM để publisher sử dụng tự động.

### 1.2. Luồng sử dụng token an toàn

~~~mermaid
flowchart TD
    A["Quản trị viên tạo token<br/>trong Central Portal"] --> B["Lưu token vào CI secret store"]
    B --> C["Release event từ tag/branch tin cậy"]
    C --> D["CI cấp token cho job publish"]
    D --> E["Publisher xác thực và gửi bundle"]
    E --> F["Theo dõi trạng thái Central"]
    F --> G["Xác minh release bằng consumer sạch"]
    D --> H["Kết thúc job và loại bỏ môi trường tạm"]
~~~

Token chỉ cần xuất hiện trong phạm vi tiến trình phát hành. Developer không cần chép token vào source repository để chạy unit test, và consumer không cần biết token publisher để tải artifact public.

## 2. Lưu token trong kho bí mật CI/CD

Các nền tảng CI/CD phổ biến cung cấp secret store ở cấp repository, project, organization hoặc environment. Ví dụ có GitHub Actions Secrets, GitLab CI/CD Variables, Jenkins Credentials và secret manager của nền tảng cloud.

Tên gọi khác nhau nhưng mục tiêu giống nhau: **giữ giá trị bí mật ngoài source code và chỉ cấp cho job được phép sử dụng**.

### 2.1. Tạo secret riêng cho publisher

Sau khi tạo user token trong Central Portal theo quy trình của tài khoản:

1. Sao chép giá trị token vào giao diện quản lý secret của CI/CD.
2. Đặt tên biến rõ mục đích, ví dụ CENTRAL_USERNAME và CENTRAL_PASSWORD nếu công cụ cần một cặp username/password.
3. Lưu ở phạm vi hẹp nhất mà pipeline release cần: environment hoặc repository được bảo vệ.
4. Cấu hình quyền đọc secret chỉ cho job phát hành phù hợp.
5. Không dán token vào issue, chat, wiki, ticket hoặc file cấu hình trong repository.

Tên biến là ví dụ; hãy dùng tên và định dạng mà publisher plugin đang cấu hình yêu cầu. Nếu Central Portal hoặc công cụ publish thay đổi cách cấp credential, làm theo tài liệu hiện hành và cập nhật mapping trong secret store.

### 2.2. Chọn phạm vi secret

| Phạm vi | Khi nào phù hợp? | Cần lưu ý |
|---|---|---|
| Organization/group | Nhiều repository được ủy quyền cùng phát hành | Hạn chế quyền truy cập theo repository/environment nếu nền tảng hỗ trợ |
| Repository/project | Một dự án cụ thể có pipeline publish | Tránh cấp quyền cho workflow không cần phát hành |
| Protected environment | Chỉ release job sau điều kiện bảo vệ/approval | Có thể yêu cầu reviewer hoặc giới hạn branch/tag |
| Runner secret injection | Cấp giá trị trong lúc job chạy | Tránh ghi ra file hoặc log lâu dài |

Không phải nền tảng nào cũng hỗ trợ cùng một mức phân quyền. Nếu secret store chỉ có phạm vi rộng, hãy bổ sung điều kiện trong workflow, protected branch/tag, environment approval và quyền repository để giới hạn job có thể nhận secret.

### 2.3. Dùng danh tính tự động hóa phù hợp

Nếu nhiều người cùng sử dụng tài khoản cá nhân để phát hành, việc truy vết ai đã tạo hoặc dùng token sẽ khó hơn. Khi quy trình tổ chức cho phép, nên dùng danh tính publisher/automation được quản trị rõ ràng, có người chịu trách nhiệm và quy trình bàn giao.

Không tạo nhiều token tùy tiện mà không có chủ sở hữu. Mỗi token nên có mục đích, nơi sử dụng, người quản lý và ngày rà soát. Nếu dịch vụ không hỗ trợ phân quyền chi tiết theo từng hành động, hãy giới hạn nơi token được đưa vào pipeline và quyền quản lý tài khoản phát hành.

## 3. Không lưu token trong mã nguồn, POM hoặc file build

### 3.1. Cấu hình sai: ghi trực tiếp credential trong POM

~~~xml
<properties>
    <central.username>publisher-user</central.username>
    <central.password>actual-secret-value</central.password>
</properties>
~~~

POM thường được commit, review, lưu trong lịch sử Git, tải về và có thể được đóng gói trong artifact. Một secret đặt trong property vẫn là secret bị lộ; đổi tên thẻ không làm nó an toàn hơn.

Cũng không nên đưa token vào URL:

~~~text
https://publisher-user:actual-secret-value@some-repository.example/upload
~~~

URL có thể xuất hiện trong log, thông báo lỗi, cấu hình proxy, lịch sử shell hoặc thông tin chẩn đoán.

### 3.2. Cấu hình sai: nhúng token trong script

Không ghi credential cố định trong publish.sh, build.gradle, gradle.properties đã commit hoặc script PowerShell. Những file này đều có thể bị lưu trong Git, artifact, cache và log.

Không dùng các cách sau:

- Gõ token trực tiếp sau tham số password trên dòng lệnh.
- Dùng echo hoặc Write-Host để in token khi debug.
- Đặt token trong biến mặc định của POM hoặc Gradle.
- Ghi token vào file .env rồi commit.
- Tạo file settings chứa token trong workspace và upload file đó như artifact.
- Gửi token vào command-line argument nếu công cụ hỗ trợ lấy từ environment/secret store.

Command-line argument có thể bị ghi trong process listing, shell history, log CI hoặc dữ liệu chẩn đoán. Ưu tiên cơ chế credentials được công cụ hỗ trợ và truyền qua environment/secret manager.

### 3.3. File ignore không thay thế secret store

Thêm settings.xml, .env hoặc file khóa vào .gitignore chỉ giúp tránh một số lần commit nhầm. Nó không bảo vệ file khỏi người dùng cùng máy, backup, log, artifact upload, malware hoặc runner dùng chung.

File có secret chỉ nên tồn tại khi thực sự cần, trong thời gian ngắn và với quyền đọc/ghi phù hợp. Với pipeline, ưu tiên secret injection trực tiếp từ nền tảng CI/CD và môi trường runner tạm thời.

## 4. Cấp token cho Maven mà không ghi vào POM

Maven thường đọc thông tin xác thực repository từ settings.xml, thông qua một server có id tương ứng với cấu hình publisher. Có thể dùng biến môi trường do CI cung cấp để điền credential.

Ví dụ một phần settings.xml của runner:

~~~xml
<settings>
    <servers>
        <server>
            <id>central-publishing</id>
            <username>${env.CENTRAL_USERNAME}</username>
            <password>${env.CENTRAL_PASSWORD}</password>
        </server>
    </servers>
</settings>
~~~

Hai placeholder trong ví dụ đại diện cho biểu thức môi trường mà Maven settings được cấu hình để đọc:

- Username: `${env.CENTRAL_USERNAME}`
- Password: `${env.CENTRAL_PASSWORD}`

Giá trị thực đến từ CI secret store, không nằm trong source repository. ID central-publishing chỉ là ví dụ: phải khớp server ID mà plugin/công cụ publishing đang dùng. Không giả định mọi plugin Central đều sử dụng cùng ID mặc định.

### 4.1. Cấp biến môi trường trong job release

Một workflow minh họa kiểu GitHub Actions:

~~~yaml
jobs:
  publish:
    if: startsWith(github.ref, 'refs/tags/')
    environment: maven-central-release
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4

      - name: Verify
        run: ./mvnw --batch-mode clean verify

      - name: Publish
        run: ./mvnw --batch-mode -Ppublish <publisher-goal>
        env:
          CENTRAL_USERNAME: ${{ secrets.CENTRAL_USERNAME }}
          CENTRAL_PASSWORD: ${{ secrets.CENTRAL_PASSWORD }}
~~~

Hai placeholder ở phần env đại diện cho biểu thức tham chiếu secret của nền tảng, ví dụ ${{ secrets.CENTRAL_USERNAME }} và ${{ secrets.CENTRAL_PASSWORD }} của GitHub Actions. Chỉ cấu hình chúng trong job phát hành, không đặt ở cấp workflow/global nếu các job khác không cần.

publisher-goal là placeholder cho goal của plugin/quy trình Central Publishing mà dự án đang sử dụng. Quy trình Central Publishing Portal có thể gửi deployment bundle và theo dõi publish theo cách riêng; không thay placeholder bằng một lệnh Maven Deploy Plugin bất kỳ nếu plugin đó không được cấu hình để làm việc với Portal.

Ví dụ chỉ minh họa cách truyền secret, không phải workflow hoàn chỉnh cho mọi repository. Hãy pin action theo chính sách supply-chain của tổ chức, bảo vệ tag/branch phát hành và cấu hình environment approval khi cần.

### 4.2. Không cần token trong các job thông thường

Các job sau thường không cần token Central:

- Compile và unit test trên pull request.
- Kiểm tra formatting, lint và static analysis.
- Kiểm tra dependency tree.
- Tạo Javadoc hoặc kiểm tra POM chưa publish.
- Consumer test tải một release public đã có trên Maven Central.

Chỉ job thực hiện publish cần credential upload. Tách job giúp giảm số lần secret được đưa vào runner và giới hạn hậu quả nếu một bước build thông thường bị xâm phạm.

## 5. Cấp credential cho Gradle khi publish qua repository tương thích Maven

Nếu dự án dùng Gradle để publish tới một remote Maven repository hỗ trợ giao thức tương ứng, có thể lấy credential từ environment:

~~~kotlin
publishing {
    repositories {
        maven {
            name = "companyReleases"
            url = uri("https://artifacts.example.org/repository/releases/")
            credentials {
                username = System.getenv("REPO_USERNAME")
                password = System.getenv("REPO_PASSWORD")
            }
        }
    }
}
~~~

URL và tên biến trong ví dụ chỉ minh họa. Secret store của CI cấp REPO_USERNAME/REPO_PASSWORD cho job publish; không đặt giá trị thực trong build.gradle.kts.

Với Maven Central, dùng plugin/quy trình Central Publishing tương thích và cấu hình đúng loại token mà plugin yêu cầu. **Không giả định Central Portal là một Maven repository upload thông thường chỉ vì Gradle có thể khai báo một Maven repository.** Kiểm tra tài liệu plugin hiện hành để biết credential, endpoint và cơ chế gửi bundle.

Nếu dùng Gradle properties, không commit file chứa secret. Có thể sử dụng project properties được ánh xạ từ environment hoặc secret provider; cần kiểm tra task/log không in giá trị khi cấu hình lỗi.

## 6. Bảo vệ job có quyền đọc secret

Lưu token trong secret store mới chỉ giải quyết nơi lưu. Pipeline vẫn phải giới hạn **khi nào và mã nào được chạy trong job có quyền đọc token**.

### 6.1. Chỉ publish từ nguồn tin cậy

Các nguyên tắc quan trọng:

- Chỉ publish từ tag release hoặc branch được bảo vệ.
- Review và merge mã nguồn trước khi tạo release.
- Giới hạn quyền tạo/sửa tag phát hành.
- Không cấp secret Central cho job xử lý pull request từ fork hoặc mã chưa review.
- Yêu cầu approval của protected environment trước khi job được cấp credential nếu quy trình cần kiểm soát thủ công.
- Hạn chế quyền token và quyền repository của nền tảng CI theo mức cần thiết.

Một workflow có thể được kích hoạt bởi sự kiện pull request từ fork. Các nền tảng thường hạn chế secrets trong ngữ cảnh đó, nhưng không nên dựa vào một giả định chung: phải xem chính sách trigger, permissions, checkout và environment của nền tảng đang dùng.

Tránh cấu hình pull_request_target rồi checkout/chạy mã chưa tin cậy với secret phát hành. Đây là một cách có thể khiến workflow đặc quyền thực thi mã do người ngoài kiểm soát.

### 6.2. Tách build và publish

~~~mermaid
flowchart TD
    A["Pull request / commit"] --> B["Build, test, audit POM"]
    B --> C["Kết quả kiểm tra"]
    C --> D["Release tag đã bảo vệ"]
    D --> E["Protected publish job"]
    E --> F["Nhận token từ CI secret store"]
    F --> G["Publish và verify Central"]
~~~

Job build/test không nhận token. Job publish chỉ chạy sau khi release đã được kiểm tra và có quyền truy cập secret. Nếu dùng artifact được chuyển từ job build sang job publish, cần bảo đảm artifact đó gắn với commit/tag đã được xác nhận và không bị thay thế bởi đầu vào không tin cậy.

### 6.3. Quyền của runner và action

- Ưu tiên runner dùng một lần hoặc runner được cô lập cho phát hành.
- Hạn chế quyền filesystem, network và token của runner theo nhu cầu.
- Pin action/plugin theo phiên bản đã review; với action bên ngoài, cân nhắc pin commit SHA theo chính sách tổ chức.
- Không chạy script tải từ nguồn không tin cậy trong job đã nhận Central token.
- Không tái sử dụng runner release có workspace chứa credential cho job không liên quan.
- Xóa file tạm và kết thúc runner sau khi publish.

## 7. Tránh token xuất hiện trong log, artifact và cache

CI secret masking là một lớp hỗ trợ, không phải bảo đảm rằng mọi cách mã hóa/biến đổi token đều được che. Nếu token được nối chuỗi, encode, chia nhỏ hoặc xuất hiện trong stack trace theo định dạng khác, masking có thể không nhận diện.

### 7.1. Không bật chế độ log quá chi tiết khi có secret

Tránh bật shell tracing (set -x, PowerShell verbose command echo) hoặc Maven debug (-X) trong bước có credential nếu không thật sự cần. Một số plugin có thể ghi request/configuration vào log; xem trước hành vi của plugin và giữ log ở mức tối thiểu cần thiết.

Không thực hiện:

~~~bash
echo "$CENTRAL_PASSWORD"
env
printenv
mvn -X deploy
~~~

Những lệnh này có thể làm lộ môi trường hoặc dữ liệu chẩn đoán. Nếu cần điều tra lỗi xác thực, log tên server ID, endpoint đã được làm sạch, mã HTTP và trạng thái task; không in username/password hoặc header Authorization.

### 7.2. Cẩn trọng với file cấu hình tạm

Nếu CI tạo settings.xml từ secret:

- Tạo file trong thư mục tạm của runner hoặc workspace được bảo vệ.
- Đặt quyền truy cập chỉ cho tài khoản job nếu hệ điều hành hỗ trợ.
- Không upload file settings vào artifact, cache hoặc log.
- Xóa file sau publish trong bước cleanup luôn chạy khi job kết thúc.
- Dùng runner ephemeral để file không tồn tại qua nhiều job.
- Không đưa file đó vào Docker build context hoặc image layer.

Nếu Maven hỗ trợ đọc credential trực tiếp từ environment qua settings interpolation, cách đó có thể tránh việc tạo một file chứa giá trị bí mật đã thay thế. Cần kiểm tra tính tương thích của Maven/plugin trong môi trường thực tế.

### 7.3. Kiểm tra log và artifact đầu ra

Trước khi lưu log release hoặc upload build artifact, rà soát:

- Không có token, password, authorization header.
- Không có settings.xml chứa credential đã render.
- Không có file .env, file key hoặc bản sao private key.
- Không có debug dump chứa cấu hình nhạy cảm.
- POM/JAR publish không chứa credential hoặc URL có credential.

Nếu cần giữ log để kiểm toán, lưu ở hệ thống có kiểm soát truy cập và retention phù hợp. Log release vẫn phải được xử lý như dữ liệu vận hành có thể chứa thông tin nhạy cảm.

## 8. Tách token publish khỏi khóa ký artifact

Maven Central release có thể cần chữ ký PGP/GPG cho các tệp được phát hành theo quy trình hiện hành. Token Central và khóa ký có chức năng khác nhau:

- Token Central xác thực publisher với dịch vụ phát hành.
- Private key tạo chữ ký số cho artifact.
- Passphrase bảo vệ private key khi sử dụng.
- Public key được phân phối để consumer hoặc hệ thống kiểm chứng có thể xác minh chữ ký.

Không lưu private key trong repository chỉ vì đã mã hóa bằng một chuỗi passphrase đặt cạnh nó. Nếu CI cần ký, hãy đưa private key và passphrase qua secret manager hoặc cơ chế quản lý khóa được tổ chức phê duyệt, chỉ cấp cho job ký/phát hành.

Nếu có thể, dùng key riêng cho hoạt động release, quản lý fingerprint, hạn sử dụng/chính sách thay thế và quy trình thu hồi. Không dùng một file private key chung cho nhiều nhóm mà không có chủ sở hữu và kiểm soát truy cập.

Bảo vệ token không thay thế kiểm soát khóa ký; một bên bị lộ không có nghĩa bên kia tự động bị lộ, nhưng cả hai đều có thể gây rủi ro cho nguồn gốc và độ tin cậy của bản phát hành.

## 9. Xoay vòng và thu hồi token

Token có thể bị lộ, người quản lý rời tổ chức, quyền tài khoản thay đổi hoặc chính sách bảo mật yêu cầu xoay vòng định kỳ. Cần có quy trình quản lý vòng đời thay vì tạo token một lần rồi quên.

### 9.1. Quy trình xoay vòng có kiểm soát

1. Xác định pipeline, repository, environment và plugin đang dùng token cũ.
2. Tạo token thay thế theo quy trình Central Portal và quyền được phê duyệt.
3. Cập nhật secret store bằng token mới.
4. Chạy kiểm tra xác thực/publish theo cách an toàn trên một release được phép hoặc bước kiểm tra không tạo phát hành.
5. Xác nhận job đã dùng token mới và không còn phụ thuộc token cũ.
6. Thu hồi token cũ trong Portal.
7. Ghi nhận thời điểm, người thực hiện và kết quả xoay vòng.

Không thu hồi token cũ trước khi biết token mới đã được cập nhật ở tất cả nơi cần thiết nếu việc đó làm gián đoạn một release đang được phê duyệt. Ngược lại, nếu token cũ có dấu hiệu bị lộ, ưu tiên thu hồi ngay và xử lý gián đoạn pipeline sau đó.

### 9.2. Khi nào phải thu hồi ngay?

- Token xuất hiện trong commit hoặc pull request.
- Token bị in ra log công khai hoặc artifact có quyền tải rộng.
- Người không còn được phép phát hành vẫn giữ token.
- Có dấu hiệu publish bất thường hoặc đăng nhập không được nhận diện.
- Runner hoặc máy có quyền đọc token bị xâm nhập.
- Không xác định được token đang nằm ở đâu hoặc ai có thể truy cập.

Việc xóa token khỏi commit mới không thu hồi credential đã lộ. Nếu token đã vào Git history, mirror, fork, cache hoặc log, hãy coi như người khác có thể đã sao chép.

## 10. Xử lý sự cố khi token bị lộ

Khi phát hiện token có khả năng bị lộ, xử lý theo thứ tự:

1. **Thu hồi token** trong Central Portal hoặc nơi cấp credential.
2. **Tạo token mới** nếu publisher vẫn cần phát hành, cập nhật secret store ở phạm vi được kiểm soát.
3. **Kiểm tra lịch sử phát hành** và hoạt động tài khoản để phát hiện deployment không được phê duyệt.
4. **Rà soát nơi lộ**: Git history, pull request, log CI, artifact, cache, file tạm, runner và bản sao.
5. **Xóa hoặc hạn chế truy cập** các bản log/artifact chứa secret theo quy trình sự cố, nhưng không coi việc xóa là thay thế thu hồi.
6. **Kiểm tra workflow** để xác định vì sao secret được truy cập/in ra và thêm biện pháp ngăn tái diễn.
7. **Ghi nhận sự cố**: thời điểm phát hiện, phạm vi, token đã thu hồi, release bị ảnh hưởng và hành động khắc phục.

Nếu phát hiện release lạ, không tự xóa hoặc thay thế artifact đã publish mà chưa đánh giá tác động. Ghi lại GAV, trạng thái Portal và bằng chứng liên quan; thực hiện quy trình xử lý release/incident phù hợp với Central và tổ chức.

### 10.1. Nếu token đã vào Git

- Thu hồi token trước.
- Tạo token mới và cập nhật secret store.
- Rà soát commit, tag, fork, mirror và bản clone.
- Có thể làm sạch lịch sử Git theo quy trình tổ chức, nhưng việc rewrite history không thể bảo đảm mọi bản sao đã biến mất.
- Thêm secret scanning và quy tắc review để ngăn tái diễn.

**Không bao giờ xem token là an toàn chỉ vì repository đã chuyển sang private hoặc commit đã bị xóa.**

## 11. Kiểm tra pipeline mà không tiết lộ token

Có thể kiểm tra quy trình theo các tầng:

| Tầng kiểm tra | Cách làm | Không cần làm |
|---|---|---|
| POM/build | Chạy compile, test, effective POM và dependency audit | Cấp Central token cho pull request |
| Secret mapping | Kiểm tra tên biến và server ID đã khớp cấu hình | In giá trị secret ra log |
| Job permissions | Kiểm tra protected tag/environment, trigger và quyền runner | Cấp token ở cấp workflow cho mọi job |
| Authentication | Thực hiện bước kiểm tra được công cụ hỗ trợ với credential mới | Dùng token thật trong lệnh echo hoặc debug dump |
| Publish | Gửi bundle bằng publisher đã cấu hình, theo dõi trạng thái | Giả định mvn deploy luôn tương đương publish Central |
| Consumer verification | Dùng GAV public từ runner sạch | Cấp token upload cho consumer chỉ đọc |
| Cleanup | Xác nhận file tạm và runner kết thúc theo chính sách | Lưu settings/private key vào cache hoặc artifact |

Một release job nên thất bại sớm nếu secret thiếu, sai server ID hoặc không được phép chạy. Thông báo lỗi nên chỉ ra tên biến/server ID hoặc bước xác thực, không in giá trị secret.

### 11.1. Checklist cho reviewer pipeline

- [ ] Token chỉ nằm trong secret store được bảo vệ.
- [ ] Job publish chỉ chạy từ tag/branch đáng tin cậy.
- [ ] Secret không được cấp cho pull request từ fork hoặc workflow chạy mã chưa review.
- [ ] Job build/test thông thường không nhận token.
- [ ] Credential được truyền qua cơ chế hỗ trợ của publisher, không hardcode trong POM/script.
- [ ] Server ID trong Maven settings khớp cấu hình plugin.
- [ ] Không có lệnh in environment, shell tracing hoặc debug log nhạy cảm.
- [ ] File settings/key tạm không được upload vào artifact/cache.
- [ ] Có người/nhóm sở hữu token và quy trình xoay vòng/thu hồi.
- [ ] Consumer verification không dùng token có quyền upload.

## 12. Bài tập tình huống

Một nhóm có workflow phát hành thư viện order-client như sau:

- POM chứa property central.password.
- Developer commit POM lên Git để mọi người dùng chung.
- Workflow chạy trên mọi pull request và gọi publisher plugin.
- Log bật Maven -X để debug.
- Khóa PGP và passphrase nằm trong cùng thư mục workspace.
- Token chưa từng được xoay vòng kể từ khi tạo.

Hãy xác định rủi ro và đề xuất sửa:

1. Credential nào phải thu hồi ngay nếu POM đã được push tới remote?
2. Secret store nên giữ những loại credential nào và tách chúng ra sao?
3. Job nào mới cần Central token? Pull request từ fork có được nhận token không?
4. Cấu hình Maven settings.xml cần thay đổi như thế nào để không chứa giá trị thực trong source?
5. Cần xử lý log -X và file khóa trong workspace ra sao?
6. Quy trình xoay vòng token và xác minh release sau khi sửa pipeline gồm những bước nào?

**Gợi ý:** Thu hồi token đã commit trước, tạo token mới và cập nhật secret store. Tách Portal token, khóa ký và passphrase. Chỉ release job từ tag/branch tin cậy mới nhận credential. Tắt debug/echo nhạy cảm, không upload settings/key vào artifact/cache, dùng runner tạm và kiểm tra publisher bằng quy trình an toàn. Sau khi publish, kiểm tra trạng thái Central và tải GAV bằng consumer không có quyền upload.

Đối với thư viện JVM public, token xuất bản là một phần của quyền kiểm soát release. **Lưu token trong kho bí mật CI, chỉ cấp cho job phát hành đáng tin cậy, không đưa vào mã nguồn/POM và có quy trình xoay vòng/thu hồi rõ ràng** giúp nhóm giảm nguy cơ phát hành trái phép, bảo vệ nguồn gốc artifact và duy trì quy trình Maven Central an toàn.
