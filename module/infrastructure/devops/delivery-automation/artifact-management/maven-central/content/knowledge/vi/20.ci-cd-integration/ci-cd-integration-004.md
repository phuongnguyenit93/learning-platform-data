# Cung cấp token và khóa ký qua cơ chế bí mật của CI

Một pipeline phát hành lên Maven Central cần ít nhất hai loại bí mật độc lập: **Central Portal user token** để xác thực quyền publish và **khóa riêng OpenPGP cùng passphrase** để ký artifact. Chúng phục vụ hai mục đích khác nhau, có vòng đời khác nhau và cần được cấp cho job phát hành theo cách có kiểm soát.

Không đặt token, private key hoặc passphrase trong POM, build script, file cấu hình được commit hay tham số dòng lệnh. Hãy lưu chúng trong secret manager của nền tảng CI hoặc kho bí mật bên ngoài, chỉ cấp cho job release đã được bảo vệ, rồi dọn môi trường ký sau khi job kết thúc.

## 1. Phân biệt token publish và khóa ký

| Dữ liệu | Mục đích | Có phải bí mật? | Nơi sử dụng |
| --- | --- | --- | --- |
| Central Portal token username | Xác thực publisher với Central | Có | Maven settings hoặc Publisher API |
| Central Portal token password | Thành phần còn lại của user token | Có | Maven settings hoặc Publisher API |
| OpenPGP private key | Tạo chữ ký detached .asc cho artifact | Có | Maven GPG Plugin hoặc Gradle Signing Plugin |
| Passphrase của private key | Mở khóa private key để ký | Có | Maven GPG Plugin hoặc Gradle Signing Plugin |
| Key ID/fingerprint | Chọn và nhận diện khóa ký | Không; là thông tin công khai | Kiểm tra khóa và cấu hình signer |
| Public key | Cho consumer xác minh chữ ký | Không; cần phân phối công khai | Keyserver, tài liệu dự án hoặc trang release |

Portal token không ký artifact. Private key không cấp quyền upload lên Central. Pipeline chỉ phát hành thành công khi cả hai bước xác thực và ký đều hoàn tất.

Cũng cần phân biệt hai cách xác thực Portal:

- **Maven Central Publishing Plugin** đọc username và password của user token từ hai trường username/password trong Maven settings.
- **Portal Publisher API** nhận header Bearer chứa chuỗi Base64 của username:password.

Không lưu một chuỗi Base64 rồi dùng nó làm password trong Maven settings. Với Maven plugin, cung cấp đúng hai thành phần token riêng biệt.

## 2. Tạo và quản lý Central Portal user token

Đăng nhập Central Publisher Portal, mở trang User Tokens và chọn **Generate User Token**. Đặt tên dễ nhận diện cho token (ví dụ `ci-release-production`) và thời hạn hết hạn phù hợp với chính sách vận hành. Sau khi tạo, lưu ngay username/password vào secret manager của CI.

Portal chỉ hiển thị credential khi tạo; sau khi đóng hộp thoại, không thể mở lại để lấy giá trị cũ. Nếu làm mất token, hãy tạo token thay thế và cập nhật pipeline. [Sonatype — Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/).

Các quy tắc vòng đời:

- Tạo token dành riêng cho quy trình phát hành, không dùng mật khẩu đăng nhập tài khoản Portal.
- Đặt tên theo repository/project/môi trường để dễ xác định khi rà soát.
- Chọn ngày hết hạn và lịch xoay vòng phù hợp; kiểm tra ngày hết hạn trước mỗi đợt release dài ngày.
- Cấp token chỉ cho job publish; job build/test thông thường không cần token.
- Khi token hết hạn, bị lộ hoặc người sở hữu thay đổi quyền, tạo token mới, cập nhật secret và xác nhận một lần publish thử có kiểm soát.
- Thu hồi hoặc ngừng dùng token cũ sau khi chuyển đổi xong.

Nếu pipeline gọi API trực tiếp, Base64 chỉ là cách đóng gói cặp credential vào header. Nó không mã hóa bí mật và không làm token an toàn hơn khi bị ghi vào log.

## 3. Chuẩn bị khóa OpenPGP cho CI

Tạo khóa ký và công bố public key theo quy trình quản lý khóa của dự án. Private key cần passphrase mạnh; giữ bản master key ở nơi kiểm soát riêng và cân nhắc dùng signing subkey dành riêng cho CI. Subkey có thể được thu hồi hoặc thay thế độc lập hơn khi runner hoặc credential bị xâm phạm.

Xuất private key ở dạng ASCII-armored để lưu trong secret manager:

```bash
gpg --armor --export-secret-keys YOUR_SIGNING_KEY_FINGERPRINT
```

Đầu ra của lệnh là dữ liệu bí mật. Chuyển trực tiếp vào secret manager qua giao diện hoặc luồng nhập an toàn; không dán vào ticket, chat, log, file mẫu hoặc commit. Không đưa private key vào artifact của pipeline.

Các giá trị cần quản lý:

- `MAVEN_GPG_PRIVATE_KEY`: private key ASCII-armored (hoặc GitLab File variable trỏ tới file khóa).
- `MAVEN_GPG_PASSPHRASE`: passphrase của khóa.
- `MAVEN_GPG_KEY_FINGERPRINT`: fingerprint kỳ vọng; đây là thông tin công khai để đối chiếu khóa được nạp.
- `CENTRAL_TOKEN_USERNAME` và `CENTRAL_TOKEN_PASSWORD`: cặp credential Portal.

Sau khi nạp khóa vào runner, kiểm tra fingerprint và key ID trước khi ký. Consumer sẽ xác minh chữ ký bằng public key; vì vậy fingerprint công khai cần được công bố qua kênh độc lập đáng tin cậy.

## 4. Lưu secret trong nền tảng CI

Ưu tiên secret manager hoặc tích hợp external secrets nếu tổ chức đã có. Nếu dùng secret store tích hợp của CI, chỉ lưu credential nhạy cảm trong khu vực Secrets/Variables được bảo vệ; không khai báo giá trị thật trong file workflow.

### GitHub Actions

Có thể lưu secret ở cấp repository, organization hoặc environment. Với credential publish, nên tạo environment riêng, ví dụ `maven-central`, sau đó đặt token và signing key trong Environment secrets. Environment có thể giới hạn branch/tag được phép triển khai và yêu cầu reviewer phê duyệt trước khi job chạy; secret của environment chỉ được cấp sau khi các quy tắc bảo vệ đã thông qua.

Đường dẫn tạo secret ở cấp repository: **Settings → Secrets and variables → Actions → New repository secret**. Với environment: **Settings → Environments → maven-central → Environment secrets**. [GitHub — Using secrets in GitHub Actions](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets) và [GitHub — Deployment environments](https://docs.github.com/en/actions/concepts/workflows-and-actions/deployment-environments).

Lưu ý:

- Secret không được cấp cho workflow chạy từ fork repository theo các sự kiện pull request thông thường (ngoại trừ GITHUB_TOKEN với quyền giới hạn).
- Không chạy code từ pull request chưa tin cậy trong job có quyền truy cập Portal token hoặc private key.
- Không dùng job build/test cho pull request để đồng thời publish release.
- Giới hạn trigger phát hành vào tag được bảo vệ; dùng environment approval để giữ bước duyệt cuối trước khi job nhận secret.

GitHub Actions hỗ trợ OIDC để workflow lấy credential ngắn hạn từ một số cloud provider hoặc secret manager. Cơ chế đó có thể giảm việc lưu credential dài hạn trong GitHub, nhưng Central Publisher Portal vẫn yêu cầu user token theo phương thức xác thực được Sonatype công bố. OIDC có thể giúp lấy token từ kho bí mật; không tự thay thế token mà Portal chấp nhận.

### GitLab CI/CD

Mở **Settings → CI/CD → Variables** và tạo biến cho từng credential. Với private key nhiều dòng, ưu tiên biến loại **File** để runner nhận đường dẫn tới file tạm thay vì đưa toàn bộ nội dung khóa vào command line. Đặt biến chỉ dùng cho protected branch/tag và giới hạn environment scope nếu phù hợp.

Thiết lập **Masked and hidden** nếu định dạng giá trị đáp ứng yêu cầu của GitLab; với khóa nhiều dòng, dùng File variable và bảo vệ quyền truy cập thay vì giả định masking sẽ xử lý được mọi định dạng. GitLab cảnh báo masking chỉ giúp giảm nguy cơ vô tình lộ trong log; mã pipeline độc hại vẫn có thể đọc và gửi secret ra ngoài. Ưu tiên external secrets khi có thể. [GitLab — CI/CD variables](https://docs.gitlab.com/ci/variables/) và [GitLab — Pipeline security](https://docs.gitlab.com/ci/pipeline_security/).

Không đặt secret trong phần variables của `.gitlab-ci.yml`. File pipeline chỉ nên chứa tên biến, điều kiện job và cách tham chiếu; giá trị thật nằm trong Settings/secret manager.

## 5. Cấp Portal token cho Maven bằng settings.xml

Maven Central Publishing Plugin dùng `publishingServerId` để tìm đúng server ID trong Maven settings. Có thể để Maven đọc credential từ environment variables thay vì ghi trực tiếp giá trị bí mật:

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

Maven hỗ trợ nội suy `${env.VARIABLE}` trong `settings.xml`. File này nên được tạo trong thư mục home hoặc thư mục tạm của runner, không commit vào repository. [Apache Maven — Settings Reference](https://maven.apache.org/settings.html).

Trong POM, `central-publishing-maven-plugin` cần dùng cùng server ID:

```xml
<plugin>
  <groupId>org.sonatype.central</groupId>
  <artifactId>central-publishing-maven-plugin</artifactId>
  <version>0.12.0</version>
  <extensions>true</extensions>
  <configuration>
    <publishingServerId>central</publishingServerId>
  </configuration>
</plugin>
```

`settings.xml` và POM chỉ chứa tên biến/ID server; token thực tế được CI đưa vào môi trường lúc job chạy. Plugin Sonatype yêu cầu Portal user token trong settings và tự dùng credential tương ứng khi upload bundle. [Sonatype — Publishing with Maven](https://central.sonatype.org/publish/publish-portal-maven/).

## 6. Ký artifact bằng Maven GPG Plugin

Maven GPG Plugin ký artifact chính, POM và các artifact đính kèm. Trong CI, có thể dùng GnuPG signer với private key được import vào keyring tạm của runner. Cấu hình ví dụ:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-gpg-plugin</artifactId>
  <version>3.2.8</version>
  <executions>
    <execution>
      <id>sign-artifacts</id>
      <phase>verify</phase>
      <goals>
        <goal>sign</goal>
      </goals>
    </execution>
  </executions>
  <configuration>
    <bestPractices>true</bestPractices>
    <passphraseEnvName>MAVEN_GPG_PASSPHRASE</passphraseEnvName>
    <gpgArguments>
      <arg>--pinentry-mode</arg>
      <arg>loopback</arg>
    </gpgArguments>
  </configuration>
</plugin>
```

Từ Maven GPG Plugin 3.2.0, `passphraseEnvName` cho phép đọc passphrase từ biến môi trường trong môi trường batch/non-interactive. Giá trị mặc định cũng là `MAVEN_GPG_PASSPHRASE`. `bestPractices=true` bật kiểm tra nhằm ngăn các cách xử lý bí mật không an toàn. Không truyền passphrase bằng `-Dgpg.passphrase=...` vì tham số có thể xuất hiện trong shell history hoặc process list; cấu hình passphrase trong Maven settings cũng đã bị plugin đánh dấu deprecated. [Apache Maven GPG Plugin — Usage](https://maven.apache.org/plugins/maven-gpg-plugin/usage.html).

### Nạp khóa vào GnuPG home tạm

Nếu CI không dùng action chuyên dụng để import key, có thể tạo GPG home riêng cho job. Ví dụ Bash trên Linux runner:

```bash
set -eu
set +x

export GNUPGHOME="$(mktemp -d)"
chmod 700 "$GNUPGHOME"

# Secret chứa private key ASCII-armored.
printf '%s' "$MAVEN_GPG_PRIVATE_KEY" | gpg --batch --import

# Chỉ hiển thị fingerprint/key ID để đối chiếu, không xuất private key.
gpg --batch --with-colons --fingerprint
```

So sánh fingerprint được nạp với fingerprint đã công bố hoặc giá trị kỳ vọng do dự án quản lý. Đặt cleanup bằng `trap` để xóa GPG home tạm khi job kết thúc:

```bash
cleanup() {
  gpgconf --homedir "$GNUPGHOME" --kill gpg-agent >/dev/null 2>&1 || true
  rm -rf "$GNUPGHOME"
}
trap cleanup EXIT
```

Trong pipeline thực tế, đặt `trap` ngay sau khi tạo `GNUPGHOME`, trước khi import key. Không cache thư mục GPG home, không upload nó làm artifact và không dùng chung keyring trên runner lâu dài.

## 7. Ví dụ GitHub Actions phát hành Maven

Ví dụ sau dùng environment `maven-central`, chỉ chạy khi có tag release, và để `setup-java` tạo Maven settings cùng GPG home tạm. Hãy tạo các Environment secrets sau: `CENTRAL_TOKEN_USERNAME`, `CENTRAL_TOKEN_PASSWORD`, `MAVEN_GPG_PRIVATE_KEY`, `MAVEN_GPG_PASSPHRASE`.

```yaml
name: Publish to Maven Central

on:
  push:
    tags:
      - "v*"

permissions:
  contents: read

jobs:
  publish:
    runs-on: ubuntu-latest
    environment: maven-central

    steps:
      - uses: actions/checkout@v7

      - name: Set up Java, Maven credentials and signing key
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: "21"
          server-id: central
          server-username-env-var: CENTRAL_TOKEN_USERNAME
          server-password-env-var: CENTRAL_TOKEN_PASSWORD
          gpg-private-key: ${{ secrets.MAVEN_GPG_PRIVATE_KEY }}
          gpg-passphrase-env-var: MAVEN_GPG_PASSPHRASE

      - name: Publish
        run: mvn --batch-mode --no-transfer-progress deploy
        env:
          CENTRAL_TOKEN_USERNAME: ${{ secrets.CENTRAL_TOKEN_USERNAME }}
          CENTRAL_TOKEN_PASSWORD: ${{ secrets.CENTRAL_TOKEN_PASSWORD }}
          MAVEN_GPG_PASSPHRASE: ${{ secrets.MAVEN_GPG_PASSPHRASE }}
```

`setup-java` dùng `server-id` để tạo entry tương ứng trong `settings.xml`, nạp private key vào GPG home tạm và cấu hình tên biến môi trường chứa passphrase. Action tạo keyring riêng có giới hạn quyền truy cập và dọn keyring đó khi job kết thúc. Với Maven GPG Plugin, dùng phiên bản 3.2.0 trở lên để đọc passphrase qua `passphraseEnvName`. Trong ví dụ này, `setup-java` là công cụ hỗ trợ thiết lập Java/Maven/GPG; việc publish vẫn do `mvn deploy` và Central Publishing Maven Plugin trong POM thực hiện.

Trong môi trường production, nên pin các GitHub Actions vào commit SHA đã kiểm tra thay vì chỉ dựa vào tag phiên bản, đồng thời cấu hình required reviewers và giới hạn tag được phép dùng environment `maven-central`. [actions/setup-java — Advanced usage](https://github.com/actions/setup-java/blob/main/docs/advanced-usage.md).

## 8. Cấp khóa ký cho Gradle bằng in-memory PGP keys

Gradle Signing Plugin hỗ trợ truyền khóa ASCII-armored và passphrase qua project properties. Có thể dùng biến môi trường có tiền tố `ORG_GRADLE_PROJECT_` để Gradle nhận chúng như project properties:

```kotlin
plugins {
    signing
    id("maven-publish")
}

signing {
    val signingKey = providers.gradleProperty("signingKey").orNull
    val signingPassword = providers.gradleProperty("signingPassword").orNull

    useInMemoryPgpKeys(signingKey, signingPassword)
    sign(publishing.publications["mavenJava"])
}
```

Trong job CI, cấp hai biến sau từ secret manager:

```yaml
env:
  ORG_GRADLE_PROJECT_signingKey: ${{ secrets.MAVEN_GPG_PRIVATE_KEY }}
  ORG_GRADLE_PROJECT_signingPassword: ${{ secrets.MAVEN_GPG_PASSPHRASE }}
```

Gradle Signing Plugin tạo chữ ký cho publication và tự gắn signature artifacts vào publication. Nếu dùng subkey, có thể truyền thêm `ORG_GRADLE_PROJECT_signingKeyId` và gọi overload `useInMemoryPgpKeys(signingKeyId, signingKey, signingPassword)`. Đây là cách hữu ích để chỉ đưa signing subkey vào CI, giữ master key ở nơi lưu trữ riêng. [Gradle — The Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html).

Lưu ý: `maven-publish` chỉ mô tả và xuất bản Maven publication tới repository đã cấu hình. Việc gửi bundle tới Central Publisher Portal cần uploader/API/plugin tương thích được dự án lựa chọn. Portal token phải được cấp riêng cho uploader; không giả định `maven-publish` mặc định tự xác thực và publish trực tiếp lên Portal.

## 9. GitLab CI/CD với File variable cho khóa ký

Trong GitLab, tạo các biến trong Settings → CI/CD → Variables:

| Tên biến | Loại | Bảo vệ |
| --- | --- | --- |
| `CENTRAL_TOKEN_USERNAME` | Variable | Masked/hidden nếu đáp ứng định dạng; Protected |
| `CENTRAL_TOKEN_PASSWORD` | Variable | Masked/hidden; Protected |
| `MAVEN_GPG_PRIVATE_KEY_FILE` | File | Protected; giới hạn environment scope |
| `MAVEN_GPG_PASSPHRASE` | Variable | Masked/hidden; Protected |
| `MAVEN_GPG_KEY_FINGERPRINT` | Variable | Public metadata; có thể là variable thường |

Ví dụ job release trên Linux runner:

```yaml
publish:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_TAG'
  environment:
    name: maven-central
  script:
    - |
      set -eu
      set +x

      export GNUPGHOME="$(mktemp -d)"
      SETTINGS_FILE="$CI_PROJECT_DIR/.maven-settings-ci.xml"

      cleanup() {
        gpgconf --homedir "$GNUPGHOME" --kill gpg-agent >/dev/null 2>&1 || true
        rm -rf "$GNUPGHOME" "$SETTINGS_FILE"
      }
      trap cleanup EXIT

      chmod 700 "$GNUPGHOME"
      gpg --batch --import "$MAVEN_GPG_PRIVATE_KEY_FILE"

      cat > "$SETTINGS_FILE" <<'XML'
      <settings>
        <servers>
          <server>
            <id>central</id>
            <username>${env.CENTRAL_TOKEN_USERNAME}</username>
            <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
          </server>
        </servers>
      </settings>
      XML

      mvn --batch-mode --no-transfer-progress \
        --settings "$SETTINGS_FILE" deploy
```

File variable làm cho `MAVEN_GPG_PRIVATE_KEY_FILE` chứa đường dẫn tới file tạm mà GitLab tạo, không phải nội dung khóa. GPG import file đó vào `GNUPGHOME` riêng của job. `settings.xml` chỉ chứa tham chiếu environment; Maven đọc token lúc chạy. Đảm bảo biến passphrase `MAVEN_GPG_PASSPHRASE` được cấp cho job và Maven GPG Plugin đã cấu hình `passphraseEnvName` tương ứng.

`rules` trong ví dụ chỉ minh họa trigger theo tag. Trong dự án thật, kết hợp protected tags, quyền tạo release, protected environment và approval phù hợp. Không cấp các biến này cho pipeline từ fork hoặc merge request chưa được tin cậy.

## 10. Xoay vòng token và khóa ký

Token và khóa ký có lịch xoay vòng riêng:

| Sự kiện | Token Portal | Khóa OpenPGP |
| --- | --- | --- |
| Gần hết hạn | Tạo token mới, cập nhật hai biến username/password | Kiểm tra ngày hết hạn và kế hoạch thay subkey/khóa |
| Bị lộ | Thu hồi/thay token, kiểm tra lịch sử publish | Thu hồi subkey/khóa bị lộ, tạo khóa thay thế và cập nhật public key |
| Người sở hữu rời nhóm | Chuyển quy trình sang người/tài khoản có quyền phù hợp, thay token | Chuyển quyền quản lý khóa theo chính sách; không chia sẻ passphrase cá nhân |
| Mất secret | Tạo token mới; Portal không hiển thị lại token cũ | Khôi phục từ kho backup được kiểm soát hoặc tạo khóa/subkey mới |
| Runner bị xâm phạm | Thay token nếu job có thể đã lộ credential | Thu hồi khóa/subkey nếu private key có thể đã bị lấy |

Khi đổi khóa ký, công bố fingerprint và public key mới qua kênh dự án. Giữ thông tin về thời điểm chuyển đổi và khóa nào ký version nào để consumer có thể xác minh release cũ. Không xóa public key cũ khỏi tài liệu ngay nếu vẫn cần xác minh các bản phát hành đã ký trước đó.

## 11. Ranh giới bảo vệ trong pipeline

Một secret store tốt không cứu được pipeline nếu mã chạy trong job có thể đọc secret rồi gửi ra ngoài. Các nguyên tắc sau cần được áp dụng đồng thời:

- Chỉ job publish nhận token và private key; job compile/test không cần chúng.
- Chỉ chạy job publish từ protected tag/branch và environment đã được phê duyệt.
- Review thay đổi workflow (ví dụ `.github/workflows/*` và `.gitlab-ci.yml`) như review thay đổi mã nguồn có quyền phát hành.
- Không chạy mã từ fork/untrusted pull request trong job có secret.
- Không bật `set -x`, `mvn -X`, `printenv`, `env` hoặc lệnh debug có thể in giá trị môi trường.
- Không truyền passphrase/token qua command-line argument nếu có thể dùng environment hoặc STDIN.
- Không ghi secret vào POM, Gradle build file, `gradle.properties` trong repository, Docker build argument, cache hoặc artifact upload.
- Dùng runner dùng một lần hoặc dọn GPG home, settings và file tạm sau job; không cache keyring.
- Pin phiên bản plugin và action; review thay đổi của action/plugin trước khi nâng cấp.
- Giới hạn thời gian sống và quyền truy cập secret; ghi nhận ai có thể tạo token, thay khóa và phê duyệt release.

Masking chỉ giảm khả năng secret xuất hiện vô tình trong log. Nếu script độc hại có quyền đọc biến môi trường, script vẫn có thể gửi giá trị tới máy chủ khác. Vì vậy, review workflow và giới hạn nguồn code chạy cùng secret quan trọng hơn việc chỉ bật masking.

## 12. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Maven trả 401/403 khi upload | Token sai/hết hạn, dùng nhầm Portal password, hoặc username/password bị đảo | Tạo token mới, kiểm tra hai biến và server ID `central` |
| Maven không tìm thấy credential | `publishingServerId` không khớp server ID trong settings | Đồng bộ ID và kiểm tra file settings được CI tạo |
| Maven log báo dùng user token nhưng publish bị từ chối | Token không có quyền với namespace hoặc credential hết hạn | Kiểm tra quyền namespace và trạng thái token trên Portal |
| `gpg: no secret key` | Khóa chưa import, GPG home khác với nơi import hoặc chọn sai key ID | Kiểm tra `GNUPGHOME`, fingerprint và keyring trong cùng job |
| `gpg: signing failed: Inappropriate ioctl for device` | Runner không có TTY/pinentry tương tác | Dùng passphrase environment với plugin 3.2.0+, cấu hình pinentry loopback phù hợp |
| `Bad passphrase` | Secret passphrase sai hoặc biến môi trường không được cấp cho job | Kiểm tra tên biến `passphraseEnvName` và secret scope |
| Chữ ký .asc không xuất hiện | GPG execution không chạy hoặc publication Gradle chưa được gắn với Signing Plugin | Kiểm tra phase `verify`, task `sign...Publication` và danh sách artifact |
| Job pull request không thấy secret | Nền tảng không cấp secret cho workflow từ fork hoặc biến chỉ Protected | Đưa publish sang workflow tag/release được bảo vệ |
| Secret hiển thị trong log | Bật shell tracing, debug hoặc script in environment | Tắt tracing/debug; rotate credential nếu đã lộ |
| Job self-hosted sau đó dùng được khóa của job trước | GPG home hoặc file tạm không được dọn | Tạo GPG home riêng cho từng job và cleanup kể cả khi thất bại |
| GitLab không nhận private key nhiều dòng | Lưu key dưới dạng variable thường hoặc vượt giới hạn định dạng masking | Dùng File variable và protected scope |
| `settings.xml` bị ghi đè | Action setup Java tạo file settings mặc định tại thư mục home | Dùng `settings-path` riêng hoặc hợp nhất settings theo cấu hình action |

## 13. Checklist trước khi bật job release

- [ ] Central Portal user token được tạo với tên và ngày hết hạn rõ ràng.
- [ ] Username và password token được lưu thành hai secrets riêng.
- [ ] Private key được lưu trong secret manager hoặc File variable; passphrase được lưu riêng.
- [ ] Fingerprint/key ID được đối chiếu với khóa công khai của dự án.
- [ ] Maven settings chỉ tham chiếu environment variables; không chứa credential thật.
- [ ] Maven GPG Plugin dùng phiên bản 3.2.0+ và `bestPractices=true`.
- [ ] Gradle dùng in-memory PGP keys nếu dự án ký bằng Gradle.
- [ ] Job release chỉ chạy trên tag được bảo vệ và environment có approval.
- [ ] Workflow pull request không nhận Portal token/private key.
- [ ] Runner có cleanup cho GPG home và file tạm.
- [ ] Không cache hoặc upload keyring, settings chứa credential hay private key.
- [ ] Đã có bước kiểm chứng chữ ký .asc và trạng thái deployment sau publish.
- [ ] Đã có quy trình thay token/khóa khi hết hạn hoặc nghi ngờ lộ bí mật.

## 14. Bài tập tình huống có đáp án

**Tình huống A.** Một nhóm lưu Portal token trong POM để Maven plugin dùng trực tiếp. Cách này có vấn đề gì?

**Đáp án:** POM nằm trong source control và được chia sẻ với người build. Credential có thể bị commit, xuất hiện trong log hoặc bản sao repository. Hãy lưu token trong CI secret store và để Maven settings tham chiếu environment variables.

**Tình huống B.** Pipeline Maven Central upload thành công nhưng thiếu chữ ký .asc. Portal token có thể tạo chữ ký thay private key không?

**Đáp án:** Không. Token chỉ xác thực quyền publish. Cần cấu hình Maven GPG Plugin, nạp private key và passphrase riêng, rồi kiểm tra file signature trước khi upload.

**Tình huống C.** Nhóm dùng GitHub Actions và muốn job pull request từ fork chạy test. Có nên cấp Environment secrets cho job test đó không?

**Đáp án:** Không. Job test từ fork có thể chạy code chưa tin cậy. Hãy tách job test khỏi job publish; chỉ job release từ protected tag/environment mới được nhận token và khóa ký.

**Tình huống D.** Maven GPG Plugin báo passphrase không được tìm thấy dù secret đã có trong GitHub. Nên kiểm tra gì trước?

**Đáp án:** Kiểm tra job có gán secret vào đúng environment variable hay không, `gpg.passphraseEnvName` trỏ tới đúng tên biến chưa, và phiên bản Maven GPG Plugin có hỗ trợ thuộc tính này (3.2.0 trở lên) hay không.

**Tình huống E.** Một GitLab job cần import private key nhiều dòng. Nên dùng loại biến nào?

**Đáp án:** Dùng File variable để runner cung cấp đường dẫn tới file tạm. Đánh dấu Protected, giới hạn environment và cleanup GPG home sau khi ký.

**Tình huống F.** Nhóm xoay token Portal nhưng giữ nguyên signing key. Có phải consumer cần đổi public key không?

**Đáp án:** Không. Portal token và OpenPGP key là hai cơ chế độc lập. Thay token chỉ đổi credential upload; public key vẫn xác minh được các chữ ký được tạo bởi private key cũ.

## 15. Tài liệu tham khảo chính thức

- [Sonatype — Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/): tạo token, đặt tên/thời hạn và lưu credential.
- [Sonatype — Maven Publishing Plugin](https://central.sonatype.org/publish/publish-portal-maven/): `publishingServerId`, Maven settings, credentials và Central Publishing Maven Plugin.
- [Sonatype — Publish Portal API](https://central.sonatype.org/publish/publish-portal-api/): xác thực bằng user token khi gọi Publisher API.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): Maven settings và nội suy environment variables.
- [Apache Maven GPG Plugin — Usage](https://maven.apache.org/plugins/maven-gpg-plugin/usage.html): GnuPG, passphrase environment và best practices.
- [Apache Maven GPG Plugin — Parameters](https://maven.apache.org/plugins/maven-gpg-plugin/sign-mojo.html): `bestPractices`, `passphraseEnvName` và cấu hình signer.
- [GitHub Actions — Using secrets](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets): repository/organization/environment secrets và cách truyền vào job.
- [GitHub Actions — Deployment environments](https://docs.github.com/en/actions/concepts/workflows-and-actions/deployment-environments): required reviewers, branch restrictions và environment secrets.
- [actions/setup-java — Advanced usage](https://github.com/actions/setup-java/blob/main/docs/advanced-usage.md): thiết lập Maven settings và GPG key/passphrase trong CI.
- [GitLab — CI/CD variables](https://docs.gitlab.com/ci/variables/): masked, hidden, protected và File variables.
- [GitLab — Pipeline security](https://docs.gitlab.com/ci/pipeline_security/): giới hạn rủi ro khi pipeline truy cập secret.
- [Gradle — The Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html): in-memory PGP keys, signing publications và subkeys.

Một pipeline phát hành an toàn chỉ cấp Portal token và private signing key cho job release đã được bảo vệ. Token cho phép upload; khóa riêng tạo bằng chứng chữ ký. Lưu chúng riêng biệt, cấp đúng thời điểm, kiểm tra fingerprint, không để secret xuất hiện trong source/log/cache, và luôn có quy trình xoay vòng khi credential hết hạn hoặc có dấu hiệu bị lộ.

