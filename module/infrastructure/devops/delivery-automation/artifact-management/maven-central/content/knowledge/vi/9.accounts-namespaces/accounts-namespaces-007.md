# Quản lý thành viên và bàn giao quyền phát hành khi người phụ trách thay đổi

Một thư viện JVM có thể được phát hành ổn định trong nhiều năm, nhưng người duy trì và người có quyền phát hành có thể thay đổi. Nếu namespace Maven Central, tài khoản Portal, token CI hoặc khóa ký chỉ do một cá nhân nắm giữ, nhóm có thể mất khả năng phát hành khi người đó nghỉ việc, đổi nhóm hoặc mất quyền truy cập.

Bàn giao đúng cần giữ liên tục ba lớp quyền khác nhau: **quyền kiểm soát namespace**, **quyền thành viên trong tổ chức Central Portal** và **credential mà pipeline dùng để xuất bản**. Khóa ký GPG cũng là một tài sản riêng cần được quản lý cùng quy trình phát hành. Không nên xem việc gửi lại một token hoặc đổi email là đã hoàn tất bàn giao.

Bài học này hướng dẫn cách quản lý Admin/Member, cấp quyền theo namespace, chuẩn bị người kế nhiệm, chuyển trách nhiệm quản trị, thay credential CI và xử lý trường hợp namespace cũ thuộc OSSRH.

## 1. Phân biệt tài khoản, tổ chức, namespace và groupId

Các khái niệm liên quan nhưng không thay thế cho nhau:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Tài khoản Central Portal** | Danh tính đăng nhập của một người | Tài khoản đăng nhập bằng Google, GitHub hoặc thông tin đăng nhập Portal |
| **Organization** | Nhóm công ty/dự án quản lý thành viên và các namespace đã xác minh | `example-company` |
| **Namespace** | Phạm vi publisher được phép phát hành trên Central; gắn với domain hoặc tài khoản lưu trữ mã | `com.example` |
| **groupId** | Thành phần đầu của tọa độ Maven GAV để định danh artifact | `com.example.billing` |
| **User token** | Credential do một người tạo để xác thực yêu cầu xuất bản qua Central Publisher Portal | Token được tạo từ trang User Tokens |
| **GPG signing key** | Khóa dùng ký artifact và tạo chữ ký kiểm chứng | Fingerprint công khai cùng khóa bí mật được giữ an toàn |

Một namespace thường là tiền tố của các `groupId`. Nếu publisher có quyền trên `com.example`, họ có thể phát hành `com.example`, `com.example.billing` và các nhánh con. Người chỉ được cấp quyền trên `com.example.billing` không thể phát hành vào `com.example`. Quyền trên namespace cha bao gồm các namespace con; vì vậy cấp quyền ở cấp cha có phạm vi rộng hơn cấp con. Xem [giải thích của Sonatype về namespace và groupId](https://central.sonatype.org/faq/namespaces-vs-groupids/).

Namespace không phải tài khoản cá nhân và cũng không phải tên organization. Namespace thể hiện phạm vi phát hành; organization tập hợp những người được quản lý để cùng kiểm soát một hay nhiều namespace. Khi nhân sự thay đổi, mục tiêu là giữ namespace và lịch sử artifact ổn định, đồng thời cập nhật đúng người có quyền phát hành.

## 2. Organization Management và hai vai trò thành viên

Trong Central Publisher Portal, quản lý tổ chức nằm tại **Publish → Organizations**. Một organization có các thành viên, namespace đã xác minh và audit log về những hành động quản trị. Nếu không thấy organization hoặc tab Organizations, tài liệu Sonatype hướng dẫn liên hệ Central Support để yêu cầu quyền truy cập Organization Management. Xem [Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/).

Hiện tại organization có hai vai trò chính:

| Vai trò | Quyền | Phù hợp với |
| --- | --- | --- |
| **Admin** | Quản lý thành viên, mời/xóa/tạm khóa thành viên, quản lý quyền namespace, xem audit log và quản lý namespace của organization | Người chịu trách nhiệm quản trị quyền và duy trì tổ chức |
| **Member** | Có thể publish vào namespace đã được cấp quyền; không quản lý thành viên hoặc xem audit log | Maintainer, release engineer hoặc CI owner chỉ cần phát hành một số namespace |

Admin tự động có quyền truy cập tất cả namespace trong organization; quyền này không thể bị thu hồi riêng theo từng namespace. Member cần được cấp quyền namespace cụ thể. Do đó, hãy dùng Member khi người đó chỉ cần phát hành một dự án, và chỉ cấp Admin khi họ thực sự chịu trách nhiệm quản lý thành viên/namespace.

### Namespace permission là lớp phân quyền chi tiết

Admin có thể quản lý thành viên theo hai hướng:

- Từ tab **Namespaces**, chọn namespace và **Edit Members** để thêm hoặc gỡ quyền của nhiều thành viên.
- Từ tab **Members**, mở menu hành động của một người và chọn **Edit Namespace Permissions** để cấp hoặc thu hồi một hay nhiều namespace cho người đó.

Một người có thể là Member của organization nhưng chỉ được phát hành ở một số namespace. Kiểm tra quyền ở đúng namespace trước khi bàn giao pipeline; tư cách thành viên đơn thuần chưa bảo đảm người đó có thể publish vào mọi groupId.

### Quyền Admin có một số giới hạn bảo vệ

- Admin mới được bổ nhiệm có **30 ngày probation**. Trong thời gian này, họ chưa thể xóa thành viên, thăng cấp Member thành Admin, hoặc suspend/reinstate thành viên.
- Admin mới vẫn có thể mời thành viên, quản lý namespace, cấp quyền namespace, xem audit log và bắt đầu claim namespace.
- Admin không thể xóa, suspend hoặc sửa quyền của một Admin khác. Admin chỉ có thể tự hạ vai trò của mình nếu không phải Admin cuối cùng.
- Admin cuối cùng không thể tự rời organization hoặc bị gỡ.
- Các thao tác quản trị như thay đổi vai trò, suspend/reinstate, xóa thành viên hoặc thu hồi lời mời yêu cầu nhập lý do từ 5 đến 500 ký tự.

Những giới hạn này ảnh hưởng trực tiếp đến thứ tự bàn giao. Nếu người phụ trách cũ là Admin, họ cần chủ động tự hạ vai trò sau khi người kế nhiệm đã được nâng lên Admin; họ không thể đơn giản nhờ một Admin khác xóa tài khoản của mình.

## 3. Chuẩn bị trước khi người phụ trách rời vai trò

Trước khi thay đổi quyền, lập một danh mục tài sản và điểm phụ thuộc. Không bắt đầu bằng cách xóa người cũ hoặc thay token ngay trong một pipeline đang phát hành.

| Hạng mục | Cần ghi nhận | Vì sao cần |
| --- | --- | --- |
| Organization | Tên organization, các Admin hiện tại, Member và trạng thái lời mời | Xác định ai có thể thực hiện bàn giao |
| Namespace | Danh sách namespace, namespace cha/con, các `groupId` đang dùng | Không bỏ sót phạm vi phát hành |
| Quyền publisher | Ai được quyền trên namespace nào, ai cần quyền quản trị | Cấp quyền tối thiểu cho người kế nhiệm |
| Central Portal account | Tài khoản và nhà cung cấp đăng nhập chính xác | Tránh mời nhầm một tài khoản khác có cùng email |
| CI/CD | Repository, workflow, environment và secret đang chứa user token | Thay credential ở tất cả pipeline liên quan |
| GPG signing | Key ID/fingerprint, nơi lưu khóa bí mật, người giữ quyền truy cập, public key đã công bố | Đảm bảo artifact mới vẫn được ký và kiểm chứng |
| DNS/SCM ownership | Người quản trị domain, DNS TXT record, tài khoản GitHub/GitLab/Bitbucket liên quan | Duy trì khả năng chứng minh quyền sở hữu namespace |
| Quy trình release | Plugin Maven/Gradle, server ID, deployment flow, người phê duyệt | Giữ cho build và phê duyệt không phụ thuộc vào một cá nhân |
| Lịch sử | Release gần nhất, deployment đang chờ, lỗi và các thay đổi quyền gần đây | Bàn giao trạng thái công việc thực tế |

Namespace được xác minh dựa trên quyền kiểm soát domain hoặc tài khoản lưu trữ mã. Ví dụ namespace `com.example` được xác minh bằng DNS của `example.com`; không phải bằng một domain tùy ý như `maven-central.example.com`. Với namespace dựa trên hosting service, quy trình có thể yêu cầu chứng minh quyền kiểm soát tài khoản/repository tương ứng. Xem [hướng dẫn đăng ký và xác minh namespace](https://central.sonatype.org/register/namespace/).

Vì thế, khi nhân sự thay đổi, hãy đảm bảo quyền quản trị DNS và SCM thuộc tổ chức. Nếu chỉ người sắp rời nhóm có thể sửa DNS TXT hoặc quản lý tài khoản GitHub của namespace, việc thêm Member mới chưa giải quyết được rủi ro sở hữu dài hạn.

## 4. Mời người kế nhiệm vào organization

Người kế nhiệm cần có tài khoản Central Portal riêng. Họ nên đăng nhập bằng đúng nhà cung cấp định danh mà tổ chức muốn quản lý.

Một lưu ý quan trọng: nếu một người có nhiều tài khoản (ví dụ Google và GitHub) cùng dùng một email, Portal có thể hiển thị chúng được nhóm lại, nhưng mỗi hành động vẫn áp dụng cho **từng tài khoản xác thực riêng**. Kiểm tra provider/tài khoản thực tế trước khi cấp quyền; không chỉ đối chiếu chuỗi email.

Admin mời thành viên theo quy trình:

1. Mở **Publish → Organizations**, chọn organization.
2. Vào tab **Members**, chọn **Invite Members**.
3. Nhập email tài khoản của người kế nhiệm; có thể thêm lời nhắn.
4. Chọn **Invite Members**.
5. Yêu cầu người kế nhiệm mở Central Portal, vào tab Organizations và tự chấp nhận lời mời.

Lời mời **không tự gửi email thông báo**. Người được mời phải kiểm tra Portal của chính họ để chấp nhận. Lời mời đang chờ hết hạn sau **7 ngày** nếu chưa được chấp nhận; Admin có thể xem trạng thái Pending/Expired/Revoked/Declined và thu hồi lời mời chưa chấp nhận. Nếu hết hạn, cần mời lại. Xem [hướng dẫn mời thành viên](https://central.sonatype.org/publish/publish-portal-organizations/).

Sau khi chấp nhận, kiểm tra thành viên xuất hiện trong **Members → Active** và xác nhận đúng tên, email, authentication provider. Chưa nên xóa quyền của người cũ trước khi người kế nhiệm xuất hiện đúng trong danh sách.

## 5. Cấp quyền theo công việc mới

Hãy xác định người kế nhiệm chỉ cần phát hành hay còn phải quản trị tổ chức:

- **Chỉ phát hành:** giữ vai trò Member và cấp đúng namespace cần dùng.
- **Quản lý release cùng một số dự án:** Member với quyền trên các namespace tương ứng thường là đủ.
- **Chịu trách nhiệm tổ chức, thành viên, namespace và audit:** cân nhắc nâng lên Admin.

Để cấp quyền namespace cho Member, Admin mở tab Namespaces → chọn namespace → Edit Members → chọn người cần cấp quyền. Hoặc từ Members, mở menu hành động của người đó → Edit Namespace Permissions.

Nếu cần nâng Member lên Admin:

1. Mở **Members → Active**.
2. Chọn menu hành động của thành viên.
3. Chọn **Make Admin**.
4. Nhập lý do thay đổi (bắt buộc, 5–500 ký tự).
5. Xác nhận.

Admin mới sẽ bước vào probation 30 ngày. Trong thời gian đó, họ vẫn có thể quản lý namespace và cấp quyền namespace cho Member, nhưng chưa thể tự xóa Member, nâng cấp người khác lên Admin hoặc suspend/reinstate thành viên. Hãy tính thời gian này vào kế hoạch chuyển giao nếu người kế nhiệm cần quản trị đầy đủ ngay lập tức.

### Ví dụ phân quyền

Một organization có hai namespace:

- `com.example.billing`: thư viện thanh toán.
- `com.example.platform`: thư viện nền tảng dùng chung.

Người A duy trì billing, người B duy trì platform, người C là release manager.

| Thành viên | Vai trò organization | Namespace được phép publish | Lý do |
| --- | --- | --- | --- |
| A | Member | `com.example.billing` | Chỉ phụ trách thư viện thanh toán |
| B | Member | `com.example.platform` | Chỉ phụ trách thư viện nền tảng |
| C | Admin | Tất cả namespace trong organization | Quản lý release, thành viên và quyền |

Đây là ví dụ chính sách. Admin có quyền trên toàn bộ namespace của organization; không thể thu hồi riêng một namespace khỏi Admin. Nếu cần một người quản trị nhưng không được publish vào một số namespace, vai trò Admin hiện tại không đáp ứng mô hình giới hạn đó; hãy thiết kế lại phạm vi organization/namespace hoặc dùng Member và giao việc quản trị cho người khác.

## 6. Bàn giao Admin khi người phụ trách cũ rời tổ chức

Đây là tình huống cần lên lịch sớm vì Portal có quy tắc không cho Admin sửa vai trò của Admin khác.

Một trình tự phù hợp:

1. Người kế nhiệm đăng nhập đúng tài khoản Portal và được mời vào organization.
2. Admin hiện tại nâng người kế nhiệm lên Admin, nhập lý do thay đổi.
3. Người kế nhiệm kiểm tra có thể mở organization, xem namespace, quản lý quyền và audit log.
4. Người phụ trách cũ **tự hạ vai trò Admin** sau khi xác nhận người kế nhiệm đã là Admin.
5. Sau khi probation 30 ngày kết thúc, người kế nhiệm có thể thực hiện các tác vụ quản trị đang bị giới hạn như nâng Member khác lên Admin hoặc suspend/remove thành viên.
6. Tổ chức nên duy trì ít nhất hai Admin đang hoạt động để giảm rủi ro mất quyền quản trị khi một người không còn truy cập được tài khoản.

Admin mới trong probation vẫn là Admin và đã có quyền quản lý namespace/cấp quyền. Vì vậy, có thể bàn giao quyền publish và quyền vận hành namespace trong giai đoạn probation; chỉ các thao tác quản trị thành viên cụ thể bị giới hạn theo tài liệu Sonatype.

**Không để Admin cuối cùng rời organization trước khi người kế nhiệm đã trở thành Admin.** Portal không cho Admin cuối cùng tự rời hoặc bị xóa. Nếu người duy nhất giữ quyền Admin mất tài khoản hoặc không thể tự hạ vai trò, cần liên hệ Central Support để được hướng dẫn xử lý quyền tổ chức.

Nếu người cũ là Member, quy trình đơn giản hơn: cấp quyền cho người kế nhiệm, xác nhận pipeline mới hoạt động, sau đó Admin có thể suspend hoặc remove Member cũ theo chính sách offboarding.

## 7. Suspend hay remove người đã rời dự án?

Organization Management có hai cách xử lý thành viên:

| Hành động | Kết quả | Khi phù hợp |
| --- | --- | --- |
| **Suspend Member** | Người đó không thể truy cập organization và không thể publish vào namespace nào; vẫn còn trong danh sách với trạng thái Suspended | Tạm khóa ngay khi cần giữ trạng thái để rà soát hoặc chờ xử lý tiếp |
| **Remove Member** | Gỡ thành viên vĩnh viễn khỏi organization; muốn tham gia lại phải được mời lại | Offboarding đã hoàn tất và không còn lý do duy trì tư cách thành viên |

Cả hai thao tác yêu cầu Admin nhập lý do. Admin đang probation 30 ngày chưa thể suspend/reinstate hoặc remove thành viên. Việc remove là vĩnh viễn ở cấp organization; hãy xác minh người đó không còn sở hữu workflow, namespace hoặc nhiệm vụ đang chạy trước khi thực hiện.

Nếu người rời dự án là Admin, Admin khác không thể trực tiếp remove hoặc sửa quyền của họ. Người đó phải tự step down khi đã có Admin khác, hoặc cần hướng dẫn từ Central Support trong trường hợp mất quyền truy cập.

## 8. User token và CI secret phải được bàn giao riêng

Central Publisher Portal yêu cầu **user token** để publish. Token được tạo từ trang [User Tokens](https://central.sonatype.com/usertoken):

1. Đăng nhập bằng tài khoản của người sẽ thực hiện xuất bản.
2. Mở trang User Tokens và chọn **Generate User Token**.
3. Đặt display name để nhận diện mục đích, ví dụ `billing-release-ci`.
4. Chọn thời hạn token phù hợp với chính sách tổ chức.
5. Lưu thông tin được hiển thị vào secret manager của CI ngay khi tạo.

Portal không cho xem lại token sau khi đóng modal tạo token. Người phát hành phải tự quản lý thông tin đó hoặc tạo token thay thế khi cần. Xem [hướng dẫn tạo Portal Token](https://central.sonatype.org/publish/generate-portal-token/).

Token gắn với tài khoản người tạo. Vì vậy:

- Người kế nhiệm tạo token của chính tài khoản mình sau khi đã được cấp quyền namespace.
- Không sao chép token cá nhân của người cũ vào tài khoản mới hoặc gửi token qua chat/email.
- Đưa token vào secret store của CI (ví dụ secret của organization/repository/environment) và tham chiếu từ workflow.
- Đặt tên secret theo mục đích và môi trường để dễ tìm khi xoay vòng.
- Chọn expiry và lịch thay thế có người chịu trách nhiệm.
- Sau khi chuyển workflow sang token mới và xác nhận hoạt động, xử lý token cũ theo cơ chế quản lý token của tài khoản; nếu không còn truy cập được tài khoản cũ hoặc nghi ngờ token bị lộ, liên hệ Central Support để được hướng dẫn.

### Ví dụ cấu hình Maven

Trong `settings.xml`, plugin Maven Central tham chiếu server ID và lấy user token từ cấu hình bảo mật:

```xml
<settings>
  <servers>
    <server>
      <id>central</id>
  <username>${env.CENTRAL_TOKEN_USERNAME}</username>
  <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
    </server>
  </servers>
</settings>
```

Các giá trị ở trên là placeholder được cấp từ CI secret store; không commit credential thật vào Git. Ví dụ GitHub Actions có thể ánh xạ repository/environment secrets vào biến môi trường của job:

```yaml
jobs:
  publish:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
          server-id: central
      - name: Publish
        run: mvn --batch-mode deploy
        env:
          CENTRAL_TOKEN_USERNAME: ${{ secrets.CENTRAL_TOKEN_USERNAME }}
          CENTRAL_TOKEN_PASSWORD: ${{ secrets.CENTRAL_TOKEN_PASSWORD }}
```

Đây là ví dụ cấu trúc; cần cấu hình ánh xạ secret theo CI thực tế. Không in biến token ra log, không lưu `settings.xml` chứa credential vào Git và không dùng cùng một tài khoản đăng nhập Portal cho nhiều nhân sự.

Với Gradle hoặc Portal Publisher API, nguyên tắc tương tự: token lấy từ secret store và chỉ được đưa vào tiến trình publish cần nó. Cấu hình cụ thể tùy plugin/publisher mà dự án sử dụng.

## 9. Khóa GPG là tài sản khác với Portal user token

Một release Maven Central có thể cần chữ ký GPG cho artifact. GPG private key không phải user token và không cấp quyền truy cập namespace. Hai loại credential giải quyết hai vấn đề khác nhau:

| Credential | Dùng để | Không dùng để |
| --- | --- | --- |
| Central Portal user token | Xác thực tài khoản khi upload/publish | Ký artifact hoặc chứng minh quyền sở hữu domain |
| GPG private key | Tạo chữ ký để consumer kiểm tra tính xác thực/toàn vẹn artifact | Đăng nhập Portal hoặc cấp quyền publish namespace |
| Mã xác minh DNS/SCM | Chuỗi xác minh chứng minh quyền kiểm soát domain hoặc tài khoản code hosting khi đăng ký namespace | Thay thế token hoặc GPG signature |

Trong bàn giao, kiểm kê fingerprint của khóa ký, người chịu trách nhiệm và vị trí lưu trữ an toàn. Nếu khóa hiện thuộc cá nhân sắp rời nhóm, hãy thống nhất phương án duy trì hoặc thay thế khóa theo chính sách ký của dự án; cập nhật public key và tài liệu xác minh khi cần. Không gửi private key cho Central Support hoặc đưa nó vào repository.

Tài liệu hỗ trợ của Sonatype nhấn mạnh họ **không bao giờ yêu cầu** username/password, publishing token hoặc PGP private key để chứng minh danh tính. Nếu gửi những credential này cho Support, họ xem credential bị xâm phạm; token sẽ bị thu hồi và cần tạo mới. Trong một số quy trình khôi phục, Support có thể yêu cầu ký một file bằng private key và gửi file chữ ký tương ứng, nhưng không yêu cầu tiết lộ private key. Xem [chính sách bảo mật credential khi liên hệ Support](https://central.sonatype.org/pages/support/).

## 10. Quy trình bàn giao end-to-end

Một kế hoạch bàn giao có thể triển khai theo các giai đoạn sau:

```mermaid
flowchart TD
  A["Lập danh mục namespace, thành viên, CI secrets và GPG key"] --> B["Người kế nhiệm đăng nhập Portal bằng tài khoản riêng"]
  B --> C["Admin mời người kế nhiệm vào Organization"]
  C --> D["Người kế nhiệm chấp nhận lời mời"]
  D --> E["Cấp Member + namespace permissions hoặc nâng Admin"]
  E --> F["Người kế nhiệm tạo user token riêng"]
  F --> G["Cập nhật CI secrets và quyền workflow"]
  G --> H["Kiểm tra quyền, pipeline và quy trình ký"]
  H --> I["Xác nhận release workflow đã chuyển sang chủ sở hữu mới"]
  I --> J["Người cũ step down / bị suspend / remove theo vai trò"]
  J --> K["Rà soát audit log và hồ sơ bàn giao"]
```

Chi tiết kiểm soát:

**Trước khi chuyển quyền:** thống kê namespace và `groupId`, kiểm tra Admin cuối cùng, xác định workflow nào đang dùng token của người cũ và ai giữ khóa GPG. Đóng hoặc ghi nhận deployment đang chạy để tránh thay credential giữa lúc publish.

**Trong lúc chuyển quyền:** mời người kế nhiệm, chờ họ chấp nhận, cấp namespace phù hợp, rồi tạo token mới và cập nhật secret. Xác minh họ có thể truy cập Portal và pipeline đã lấy secret mới. Nếu cần thử publish, dùng quy trình kiểm chứng được tổ chức phê duyệt; đừng phát hành một version sản phẩm chỉ để thử credential vì component đã publish trên Central không thể sửa hoặc xóa.

**Sau khi chuyển quyền:** kiểm tra log pipeline và audit log, thu hồi quyền người cũ theo vai trò, rà soát các secret/runner còn sót, xác nhận người kế nhiệm biết cách gia hạn token và xử lý sự cố. Ghi lại ngày chuyển giao, namespace, người chịu trách nhiệm, key fingerprint và workflow liên quan.

## 11. Audit log và bằng chứng bàn giao

Tab **Audit Logs** trong Organization Management lưu lịch sử không thể chỉnh sửa của các hoạt động quản trị. Log có thể ghi nhận:

- Thành viên được thêm, xóa, suspend, reinstate hoặc thay đổi vai trò.
- Lời mời được tạo, chấp nhận, từ chối, thu hồi hoặc hết hạn.
- Namespace được claim/verify và quyền thành viên được cấp/thu hồi.
- Người thực hiện, thời điểm UTC, hành động, namespace, đối tượng và lý do quản trị.

Chỉ Admin có thể xem audit log. Sau khi bàn giao, người quản trị nên kiểm tra log để xác nhận các thay đổi đúng người và đúng namespace. Lưu lại tham chiếu audit event trong hồ sơ nội bộ nếu quy trình kiểm soát yêu cầu.

Audit log Portal không thay thế log CI/CD. CI cần giữ lịch sử job, commit/tag phát hành, deployment ID, kết quả validation, version và người phê duyệt. Hai nguồn kết hợp giúp trả lời: ai được cấp quyền, ai đã chạy pipeline và artifact nào được phát hành trong khoảng thời gian bàn giao.

## 12. Namespace cũ thuộc OSSRH và trường hợp cần Support

Không phải publisher nào cũng dùng cùng mô hình quản lý quyền. Tài liệu Sonatype phân biệt namespace của **Central Portal** với namespace của **OSSRH cũ**. Với namespace OSSRH hiện hữu, trang namespace có thể liệt kê publisher users; tài liệu nêu mô hình cũ không có các role quản lý dự án, chỉ có quyền `publisher`. Xem [đăng ký namespace và danh sách publisher users](https://central.sonatype.org/register/namespace/).

Do đó, không áp dụng máy móc hướng dẫn Admin/Member của Organization Management cho một namespace vẫn thuộc luồng OSSRH. Nếu cần thêm hoặc gỡ publisher user, yêu cầu thay đổi publisher permissions từ Central Support. Support cũng là kênh được Sonatype chỉ định cho trường hợp cần hỗ trợ quyền publisher hoặc organization không thấy Organization Management.

Một namespace không được hoạt động đồng thời trên luồng OSSRH cũ và Central Portal mới. Nếu cần chuyển quy trình, đọc hướng dẫn migration và làm việc với Support; không tự đăng ký lại cùng namespace như một namespace mới để né quyền cũ.

Liên hệ Central Support tại `central-support@sonatype.com`. Khi gửi yêu cầu, mô tả:

- Namespace và các `groupId` bị ảnh hưởng.
- Tên organization và tài khoản Portal liên quan.
- Vai trò người hiện tại và người kế nhiệm.
- Việc cần thực hiện: mời thành viên, thêm/gỡ publisher, claim namespace hoặc khôi phục quyền.
- Thông tin sự cố, ảnh chụp màn hình và log không chứa bí mật.

**Không gửi mật khẩu, user token, GPG private key hoặc secret CI cho Support.** Sonatype nói rõ họ không cần các bí mật này để xác minh danh tính.

## 13. Những lỗi thường gặp khi bàn giao

| Tình huống | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Người kế nhiệm không thấy organization | Chưa được mời/chưa chấp nhận hoặc đăng nhập bằng tài khoản khác | Kiểm tra Members → Invites và authentication provider của tài khoản |
| Lời mời không tới email | Portal không tự gửi email lời mời | Yêu cầu người được mời vào tab Organizations để chấp nhận |
| Lời mời hết hạn | Không chấp nhận trong 7 ngày | Admin gửi lại lời mời |
| Member đăng nhập được nhưng publish bị từ chối | Chưa được cấp quyền trên namespace cụ thể | Kiểm tra Edit Members/namespace permissions |
| Admin mới chưa xóa được thành viên | Đang trong 30-day probation | Dùng quyền namespace cần thiết trong giai đoạn này; lập lịch hoàn tất quản trị sau probation |
| Admin cũ không thể remove Admin mới | Admin không thể sửa quyền của Admin khác | Người cũ tự step down sau khi người kế nhiệm đã là Admin |
| Admin duy nhất không thể rời organization | Hệ thống bảo vệ Admin cuối cùng | Thêm và xác nhận Admin kế nhiệm trước |
| Pipeline vẫn dùng token người cũ | Secret nằm ở nhiều repository/environment/runner | Tìm tất cả nơi tham chiếu secret, thay bằng token mới và kiểm tra từng workflow |
| Token mới xác thực nhưng publish vẫn bị từ chối | Tài khoản mới chưa có quyền namespace hoặc token không thuộc tài khoản đó | Kiểm tra Member access, namespace permissions và secret pair |
| Người quản trị mất quyền DNS/SCM | Quyền xác minh namespace chỉ do cá nhân cũ nắm giữ | Chuyển quyền quản trị domain/SCM ở cấp tổ chức và làm việc với Support nếu namespace cần claim/transfer |
| Namespace không thấy trong Portal | Namespace thuộc OSSRH hoặc tài khoản khác | Kiểm tra khu vực Central Portal/OSSRH, đối chiếu publisher users và liên hệ Support |
| Gửi token cho Support để chứng minh quyền | Vi phạm hướng dẫn credential security | Xem credential đã lộ; thay/thu hồi token qua cơ chế phù hợp và không gửi lại bí mật |

## 14. Bài tập tình huống có đáp án

**Tình huống A.** Người phụ trách cũ là Admin duy nhất của organization và sắp nghỉ. Người kế nhiệm đã tạo tài khoản Portal. Có thể yêu cầu người cũ rời organization ngay rồi mới mời người kế nhiệm không?

**Đáp án:** Không. Admin cuối cùng không thể rời hoặc bị xóa. Hãy mời người kế nhiệm, chờ họ chấp nhận, nâng họ lên Admin, xác nhận quyền namespace/audit, rồi để người cũ tự step down. Tổ chức nên duy trì hơn một Admin đang hoạt động.

**Tình huống B.** Người kế nhiệm được mời bằng email công ty nhưng không thấy email thông báo. Lời mời có bị lỗi không?

**Đáp án:** Không nhất thiết. Portal không gửi email lời mời theo tài liệu Organization Management. Người được mời phải đăng nhập Central Portal và chấp nhận trong tab Organizations. Nếu quá 7 ngày, Admin phải gửi lời mời mới.

**Tình huống C.** Một Member được cấp quyền `com.example.billing`, nhưng pipeline publish `com.example.platform:core:1.0.0` bị từ chối. Vì sao?

**Đáp án:** `com.example.platform` nằm ngoài namespace `com.example.billing`. Member chỉ publish được trong namespace được cấp và các nhánh con của nó. Admin cần cấp đúng namespace platform hoặc điều chỉnh GAV theo cấu trúc namespace đã được xác minh.

**Tình huống D.** Người cũ gửi user token cho người kế nhiệm để pipeline không gián đoạn. Cách này có nên duy trì không?

**Đáp án:** Không. Người kế nhiệm cần dùng tài khoản riêng và tạo user token riêng sau khi được cấp quyền. Cập nhật CI secret, kiểm tra pipeline rồi xử lý token của người cũ theo cơ chế quản lý credential. Không chia sẻ token cá nhân qua chat/email.

**Tình huống E.** Người kế nhiệm vừa được nâng lên Admin nhưng chưa thể suspend một thành viên cũ. Có phải namespace access bị lỗi?

**Đáp án:** Không nhất thiết. Admin mới có probation 30 ngày và trong giai đoạn đó chưa thể suspend/reinstate, remove thành viên hoặc promote Member khác lên Admin. Họ vẫn có thể quản lý namespace và cấp quyền namespace. Lập kế hoạch xử lý các tác vụ quản trị sau khi probation kết thúc hoặc liên hệ Support nếu cần hỗ trợ khẩn cấp.

**Tình huống F.** Một namespace hiện dùng OSSRH và giao diện cho thấy danh sách publisher users nhưng không có vai trò Admin/Member. Nên tìm menu Organizations để tự chuyển quyền chứ?

**Đáp án:** Trước hết xác nhận namespace thuộc luồng OSSRH cũ hay Central Portal. Tài liệu namespace nêu OSSRH chỉ có quyền `publisher`, không có role quản lý dự án. Với thay đổi publisher permissions, liên hệ Central Support và làm theo quy trình migration nếu muốn chuyển sang Portal.

## 15. Tài liệu tham khảo chính thức

- [Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/): vai trò Admin/Member, mời thành viên, namespace permissions, probation và audit log.
- [Register a Namespace](https://central.sonatype.org/register/namespace/): chọn, xác minh và quản lý namespace; phân biệt Portal và OSSRH.
- [Namespace vs. groupId](https://central.sonatype.org/faq/namespaces-vs-groupids/): quan hệ namespace, groupId và namespace cha/con.
- [Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/): tạo user token và thời hạn token.
- [Support](https://central.sonatype.org/pages/support/): yêu cầu thay đổi publisher permissions và nguyên tắc bảo vệ credential.

Một lần bàn giao hoàn tất khi người kế nhiệm có đúng tài khoản, đúng vai trò, đúng namespace, token riêng trong CI và quyền vận hành khóa ký; người cũ đã được offboard theo đúng vai trò; audit log và hồ sơ release xác nhận các thay đổi. Giữ tổ chức và namespace ở cấp nhóm giúp hoạt động phát hành tiếp tục khi từng cá nhân thay đổi.

