# Tách môi trường phát triển, staging và production

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **development (dev)**, **staging/pre-production** và **production (prod)** theo mục đích sử dụng, quyền truy cập, chất lượng dữ liệu, SLA và tác động khi có lỗi.
2. Giải thích khác nhau giữa **deployment environment**, **Android build type/product flavor/build variant**, **Xcode target/scheme/build configuration** và **store distribution track**.
3. Thiết kế **environment isolation** ở cả ứng dụng Android/iOS, backend/API, identity provider, database, object storage, push provider, Firebase, analytics, logs, secrets, CI/CD và quyền quản trị.
4. Thiết lập Android Gradle **product flavors dev/staging/prod**, **debug/release** và application ID khác nhau; không nhầm applicationId với namespace và flavor với debug mode.
5. Thiết lập iOS Xcode schemes, build configurations, **xcconfig**, Info.plist build-setting substitution, bundle identifiers, provisioning profiles, signing và entitlements.
6. Kiểm khác biệt **APNs sandbox/production** và **StoreKit sandbox/TestFlight**, tránh suy rằng mọi dịch vụ Apple cùng môi trường chỉ vì app ở TestFlight.
7. Chọn Firebase project/config tách môi trường; phân biệt thông số client public với Admin SDK service account private.
8. Chặn việc developer/QA app dùng token hoặc endpoint để ghi dữ liệu production khi không được phép; nắm **fail closed**, environment allowlists, least privilege và phân vùng tài khoản/tenant.
9. Quản lý OAuth redirect, Android App Links, iOS Universal Links, signing SHA fingerprints, Keychain/App Groups, push tokens và shared URI/extension theo từng app identity.
10. Xây quy trình CI kiểm đúng variant, configuration, ký ứng dụng, secrets, artifact digest, approvals, smoke checks, triển khai staging và phân phối có kiểm soát.
11. Phân biệt **promotion cùng version/code/config đã xác minh** với việc build lại ở một nhánh khác; biết giới hạn của mô hình build-once-deploy-many trên mobile.
12. Thiết kế feature flags, remote config, migrations, rollback, kill switch và telemetry có gắn environment mà không để production thành bãi thử.
13. Viết unit/integration/device tests kiểm rò chéo môi trường, sai push/billing, xóa dữ liệu, lộ secrets và false-green CI.
14. Lập bảng bằng chứng và release gates cho việc chuyển từ staging sang production.

**Ngữ cảnh mô-đun:** **MOBILE_APPLICATION_DEVELOPMENT** dạy thiết kế, kiểm thử và phát hành app Android/iOS, làm việc với native SDK, vòng đời, quyền truy cập, lưu offline và background tasks, đồng thời cân nhắc giải pháp đa nền tảng. Chủ đề trực tiếp của chương **Build và CI/CD** là **tách môi trường phát triển, staging và production**. Không có SPECIAL_NOTE bổ sung.

**Tình huống xuyên suốt – FieldReports:** Ứng dụng báo cáo hiện trường trên Android/iOS. An dùng tài khoản thử nghiệm **A/X** ở staging, tạo báo cáo **R-104**, ba ảnh synthetic và tác vụ upload **P-104**. Ở production có tài khoản/tenant và dữ liệu **riêng hoàn toàn**; ký hiệu R-104 trong staging không được suy là cùng đối tượng với một ID trùng chuỗi ở prod. Một bản staging có tính năng thử upload nền và notification; nhầm cấu hình có thể gửi push tới khách hàng thật, ghi đè báo cáo hoặc đưa ảnh staging vào hệ thống production.

**Giả định bài học:** Những tên miền chứa **example.invalid** chỉ là placeholder theo chuẩn dùng cho ví dụ; không có server thật. Những tên app/project, thời gian, quy tắc nội bộ và dữ liệu kiểm thử chỉ để học, không phải cấu hình thực tế của tổ chức người học. Code và CI YAML là các mẫu có giải thích, chưa được build/chạy trong bước soạn tài liệu.

## 1. Vì sao cần tách ba môi trường?

Nếu developer cố kiểm một thay đổi API bằng production database, một lệnh cleanup sai có thể xóa báo cáo của người dùng thật. Nếu staging cùng push project với production, một notification thử có thể đến máy khách hàng. Nếu QA dùng production OAuth client với redirect URI test, debug logs hoặc tokens có thể bị phát tán sai cách.

Một **environment** là tổ hợp có kiểm soát của **dịch vụ, danh tính, dữ liệu, quyền và chính sách vận hành** để đạt mục đích nhất định, chứ không phải màu icon hoặc một biến text mang tên env.

| Môi trường | Mục đích | Data/users | Độ ổn định | Thói quen triển khai |
| --- | --- | --- | --- | --- |
| **Development** | Viết code, debug, thử một phần | Fake/synthetic, developer accounts | Có thể thay đổi liên tục; không có SLA khách hàng | Nhiều lần/ngày, cho phép reset sandbox |
| **Staging** | Integration/E2E, UAT, rehearsal release/migration | Synthetic hoặc dữ liệu đã bảo vệ và được phép sử dụng | Gần production về contract và cấu hình; có kiểm soát | Pipeline tự động với gates, tester access |
| **Production** | Phục vụ người dùng thật | Real customer/regulated data | Bảo đảm availability, privacy, audit và khôi phục | Approval, staged rollout, monitoring, rollback |

**Staging giống production ở thiết kế, không phải chia sẻ production data hay credentials.** Không được coi staging là bản backup của production. Nếu cần dữ liệu giống thực tế, dùng synthetic generator hoặc dữ liệu đã được xử lý và cấp phép theo policy; de-identification là bài toán riêng, không chỉ đổi tên người dùng.

### 1.1. Rủi ro nếu chỉ có một môi trường

- Thử nghiệm từ QA tạo business effects thật.
- Thử lỗi thanh toán có thể charge người dùng.
- Developer dùng chung API secret/DB credential với release.
- Push token từ thiết bị test trộn với khách hàng.
- Test account có quyền admin production do “tiện”.
- Giả kết quả: CI chạy trong staging nhưng binary lại gọi production.
- Không thể tái hiện lỗi ở một release do thiếu artifact/environment manifest.

### 1.2. Tách môi trường không thay backend authorization

Một staging app bị sửa vẫn là **client không hoàn toàn tin cậy**. API production phải kiểm principal/tenant/resource ACL; environment guard chỉ thêm một rào chắn để tránh phát hành hoặc thao tác nhầm. Không trông cậy vào suffix .dev của application ID để bảo vệ mọi endpoint production.

## 2. Năm trục cấu hình không được đánh đồng

| Trục | Android | iOS | Ví dụ |
| --- | --- | --- | --- |
| **Deployment environment** | Backend/protocol/service resources | Backend/protocol/service resources | dev, staging, prod |
| **Build mode/optimization** | debug, release build types | Debug/Release/custom configs | debuggable, optimization, symbols |
| **App identity** | applicationId/package at distribution | Bundle Identifier/Team ID | App có thể cài cạnh nhau |
| **Distribution channel** | Local APK, internal/closed/open/production Play tracks | Local Xcode, Ad Hoc, TestFlight, App Store | Ai nhận được binary? |
| **External service environment** | FCM/Firebase/Play Billing/Google OAuth | APNs/StoreKit/OAuth/Firebase | Chỉ số sandbox có thể khác backend |

**Ví dụ phân biệt:** Một Android variant **stagingRelease** có release optimizations nhưng gọi staging backend, không phải prod chỉ vì chữ Release. Một bản **prodDebug** có thể xuất hiện nếu flavor prod kết hợp build type debug, nhưng phải **không** được phép truy cập production backend bằng quyền mở rộng hoặc phân phối production. Một iOS app đưa qua **TestFlight** thường là release-signed/beta-distributed, **APNs production** nhưng **StoreKit IAP sandbox**; không có một biến environment thống trị mọi external service.

### 2.1. Khái niệm flavor ≠ pipeline stage

- **Build type:** Cách compile/package/debug/sign (ví dụ debug/release).
- **Product flavor:** Sản phẩm hay môi trường làm thay đổi resource/app ID/config.
- **Build variant:** Kết hợp flavor × build type, như stagingRelease.
- **Scheme/target/configuration:** Xcode dùng scheme để chọn target và build configuration cho Run/Test/Archive.
- **Backend deployment:** Những service/database đang chạy và dữ liệu mà app truy cập.
- **Store track:** Phạm vi phân phối, không tự đổi API base URL của binary.

Nếu một pipeline tên “Deploy staging” nhưng dùng artifact prodRelease, đó là lỗi môi trường dù job có chữ staging.

## 3. Trường hợp nghiên cứu: một lỗi có ba hậu quả

Giả sử một bản Android stagingRelease dùng:

- App ID đúng: **com.example.fieldreports.staging**;
- Backend URL sai: **https://api.example.invalid** (chỉ mô phỏng host production);
- Firebase/FCM config: staging;
- OAuth client: staging;
- Local outbox: chứa P-104 synthetic của A/X.

Ba lỗi có thể xảy ra:

1. **Request sai miền:** Client thử gửi P-104 vào production API; production có thể reject credential, nhưng nếu không tách identity hoặc server nhận test account thì gây business effect thật.
2. **Notification rối:** Server staging tạo FCM token staging, backend production không có binding tương ứng; có thể gửi sai hoặc mất push.
3. **Hậu điều tra sai:** UI màu vàng ghi STAGING, test pass về giao diện nhưng API host trong packaged config là production. Test **không được coi thành công**.

Điều cần sửa là **full environment binding** ở nhiều lớp, không chỉ đổi suffix hoặc icon.

## 4. Kiến trúc ba môi trường và ranh giới tin cậy

~~~mermaid
flowchart TD
    SRC["Source commit + trusted CI"] --> DEVBUILD["Dev build: devDebug / Dev"]
    SRC --> STGBUILD["Staging build: stagingRelease / Staging"]
    SRC --> PRODBUILD["Production candidate: prodRelease / Prod"]

    subgraph DEV["DEVELOPMENT — isolated resources"]
      DEVBUILD --> DEVAPI["api.dev.example.invalid"]
      DEVAPI --> DEVDB[("Dev database / object storage")]
      DEVIDP["Dev IdP and test users"] --> DEVAPI
      DEVPUSH["Dev push / telemetry project"] --> DEVBUILD
    end

    subgraph STG["STAGING — isolated rehearsal"]
      STGBUILD --> STGAPI["api.staging.example.invalid"]
      STGAPI --> STGDB[("Staging database / object storage")]
      STGIDP["Staging IdP and synthetic users"] --> STGAPI
      STGPUSH["Staging push / telemetry project"] --> STGBUILD
    end

    subgraph PROD["PRODUCTION — protected live users"]
      PRODBUILD --> PRODAPI["api.example.invalid"]
      PRODAPI --> PRODDB[("Production database / object storage")]
      PRODIDP["Production identity and access"] --> PRODAPI
      PRODPUSH["Production push / telemetry project"] --> PRODBUILD
    end

    CI["Policy/attestation checks and approvers"] --> PRODBUILD
~~~

**Hình chỉ là logic:** Dịch vụ push có thể có endpoint/entitlement do nền tảng chọn; không nhất thiết có ba APNs server riêng tương ứng dev/staging/prod. Với Apple, APNs có **development và production**; cả staging/TestFlight và prod distribution có thể dùng APNs **production**, nhưng app IDs, topics, tokens và backend bindings phải tách.

### 4.1. Nguyên tắc “không có đường chéo không được duyệt”

Các cạnh như **staging mobile → prod API**, **staging worker → prod database**, **dev CI credential → production signing** phải được xem là **forbidden edges** trừ khi có use case được thiết kế riêng, identity/permission rõ và phê duyệt.

Một hệ thống thực có thể chia sẻ một số hạ tầng vật lý (VPC/Kubernetes cluster hoặc identity provider), nhưng phải tách logic bằng **IAM, namespace, DB roles, mạng, keys, queue, audit và quotas**. Tách trên cùng cluster có thể yếu hơn account/project isolation; cần threat model theo rủi ro.

## 5. Bảng định danh môi trường bắt buộc

Một environment contract giúp các nhóm mobile/backend/QA/CI không tự phát minh chuỗi cấu hình.

| Thuộc tính | Dev | Staging | Prod |
| --- | --- | --- | --- |
| Logical environment | DEV | STAGING | PROD |
| API host | api.dev.example.invalid | api.staging.example.invalid | api.example.invalid |
| Android application ID | com.example.fieldreports.dev | com.example.fieldreports.staging | com.example.fieldreports |
| iOS bundle ID | com.example.fieldreports.dev | com.example.fieldreports.staging | com.example.fieldreports |
| App display name | FieldReports Dev | FieldReports Staging | FieldReports |
| OAuth client | oauth-field-dev | oauth-field-stg | oauth-field-prod |
| OAuth redirect host/scheme | isolated dev registration | isolated staging registration | isolated prod registration |
| Firebase project | fieldreports-dev | fieldreports-stg | fieldreports-prod |
| Database / object storage | dev-only | staging-only | production-only |
| Push app/topic/config | app identity dev | app identity staging | app identity prod |
| Logging | Higher synthetic debug detail | Sanitized structured traces | Redacted, restricted retention |
| Release channel | Developer/internal test | Test distribution/UAT | Store production, staged rollout |
| Owner/access | Dev team with least privilege | QA/release/test owners | Approved operators/CI scoped |

Tất cả tên trên là **giá trị ví dụ**, không phải project thực. Cần tách **config không bí mật** (host, app ID, Firebase project ID) khỏi **secrets** (signing private keys, service account, long-lived credentials). Tên host riêng không bảo đảm IAM isolate; mỗi cặp phải có owner và xác minh network/identity boundaries.

### 5.1. Tạo environment contract làm nguồn sự thật

Có thể biểu diễn bằng schema/config trong hệ thống build được review:

~~~yaml
environment: STAGING
androidApplicationId: com.example.fieldreports.staging
iosBundleId: com.example.fieldreports.staging
apiScheme: https
apiHost: api.staging.example.invalid
oauthClientId: oauth-field-stg
firebaseProjectId: fieldreports-stg
logTier: sanitized-test
allowsRealCustomerData: false
allowsProductionSigning: false
~~~

Đây chỉ là **ví dụ cấu trúc YAML trong bài học**, không yêu cầu tạo tệp ngoài file Markdown được giao. Các secrets phải được cấp từ protected CI/secrets manager, không nhúng trong manifest. Build metadata phải được test rằng **không tồn tại tổ hợp sai**.

## 6. Isolation matrix: không chỉ tách URL

| Thành phần | Vì sao cần tách | Kiểm chứng |
| --- | --- | --- |
| API gateway/load balancer | Không route request test sang production | Host/tenant/allowlist/mTLS/IAM policy |
| Auth/IdP OAuth clients | Không tái sử dụng redirect/token realm | Wrong audience/issuer denied |
| DB schema/credentials | Không xóa/sửa dữ liệu khách hàng | Separate identity/roles/connection strings |
| Object storage buckets | Media staging không hiện ở production | Cross-bucket access denied |
| Message queues/jobs | Không xử lý job test bằng production worker | Env-scoped topics/credentials |
| Push provider bindings | Không gửi notification thử đến real devices | Bundle ID/app ID/topic/token ownership |
| Analytics/Crashlytics | Không pha số liệu và log PII | Separate project/stream and env tags |
| Remote config/feature flags | Không bật cờ thử cho khách hàng thật | Env scope, rollout policy |
| IAP/billing sandbox | Không charge thật khi test | Provider-specific sandbox/track assertions |
| Cache/CDN | Không làm dữ liệu test visible ở prod | Namespace/cache key/authorization |
| Secrets/signing | Dev không được ký hay deploy prod | Secret scopes, separate key permissions |
| Backups/restore | Không đem real user data vô staging | Approved restore masking policy |
| Monitoring/alerts | Không coi test lỗi là incident thật hoặc bỏ qua prod lỗi | Env + app version labels |
| Admin roles | Không cấp developer quyền phá prod vì debug | Least privilege and approvals |

### 6.1. “Có ba database” vẫn có thể sai

Ba DB riêng nhưng **cùng admin credential** hoặc cùng public bucket policy vẫn có nguy cơ vượt ranh giới. Một staging service có IAM write lên prod object storage là môi trường chưa thực sự cô lập. Đưa **negative access tests** vào CI/infra review: staging principal không thể đọc/ghi prod resource; production principal không thể chép staging PII một cách tùy tiện.

## 7. Phân quyền theo nhóm và blast radius

Môi trường cần **khác cả quyền và quy trình ứng cứu**:

| Vai trò | Dev | Staging | Prod |
| --- | --- | --- | --- |
| Mobile developer | Build/test/debug | Đọc logs redacted, deploy theo quyền | Không tự ý ghi DB/rotate secrets |
| QA | Reset synthetic data | Chạy suites, tạo fixtures | Hạn chế test không phá dữ liệu |
| Backend engineer | Deploy services test | Integration/migration rehearsal | Deploy qua approval/role tách biệt |
| Security | Review/test contract | Negative access tests | Approve sensitive changes |
| CI service identity | Quyền scoped dev | Quyền scoped staging | OIDC/short-lived credentials approved |
| Release manager | Khó cần quyền | Chấp nhận UAT | Approval, staged rollout, rollback |
| Production operator | Thông thường không cần | Audit/rehearsal | Incident response/break-glass logged |

**Không dùng production admin credentials làm credentials mặc định cho dev/test**, kể cả dưới tên “service account”. Nếu cần break-glass để khắc phục sự cố, dùng quy trình tách biệt, audit và quyền tạm có phê duyệt.

## 8. Tài khoản, tenant và dữ liệu synthetic

Đối với FieldReports:

- Dev có user **dev-an**, dev tenant riêng; staging có **A/X** synthetic; prod có tài khoản thật.
- Report **R-104** và operation **P-104** có thể tồn tại ở staging như fixture, **không có ý nghĩa trong production**.
- Tách record keys, object storage namespace, idempotency keys, auth tokens, push bindings và audit events.
- Không xuất bản dumps production cho QA vì “staging cần data thật”.
- Nếu thực sự dùng snapshot có dữ liệu cá nhân để thử nghiệp vụ, phải có legal/privacy approval, de-identification phù hợp, strict controls/retention; cân nhắc dữ liệu tổng hợp trước.
- Seed/reset staging có thể định kỳ nhưng **chỉ scope staging**, có dry-run, phê duyệt và backups khi cần; không có script chung tự đoán DB từ shell environment.

### 8.1. Cảnh báo bản ghi ID trùng chuỗi

Nếu staging R-104 có cùng ID string với một record thật ở prod, **không có phép ánh xạ tự động** giữa hai. ID cần đi kèm **environment + tenant + principal + resource namespace** trong log/test oracle. Đừng dùng reportId đơn lẻ trong analytics/queue topic nếu hệ thống có multi-env hoặc multi-tenant.

## 9. API host, TLS và OAuth redirect phải tạo một bộ nhất quán

Cấu hình mạng tối thiểu cho mỗi build:

- HTTPS scheme và host thuộc allowlist đúng env;
- IdP/OAuth issuer/audience/client ID đúng env;
- OAuth redirect URI được provider đăng ký đúng app identity và host;
- Authorized API resources chỉ ở environment được phép;
- TLS hostname validation/certificate trust đúng;
- Link hosts/App Links/Universal Links và backend route thống nhất;
- Rate limits/logging/token audiences theo env;
- Không có fallback sang production khi staging host timeout.

### 9.1. Lỗi fallback nguy hiểm

~~~text
BAD:
  try https://api.staging.example.invalid
  if DNS/timeout:
      retry at https://api.example.invalid

SAFE:
  Build is STAGING
  Allowed host is api.staging.example.invalid
  Connection failed -> surface staging unavailable
  Queue durable operation P-104; never cross to prod
~~~

**Fail closed** nghĩa là không chuyển sang môi trường có quyền cao hơn. Để ứng dụng không mất dữ liệu khi staging down, giữ local outbox và UX trạng thái pending thay vì lấy production làm đường dự phòng.

### 9.2. URL không phải bí mật, nhưng có thể gây sai hệ thống

API host và OAuth client ID thường là cấu hình công khai, có thể đóng gói trong app; điều quan trọng là **độ đúng và phép kiểm tại backend**. API key của dịch vụ khách hàng có thể là một identifier có ràng buộc ứng dụng/nguồn, nhưng không nên coi client-bundled key là private secret. Không lưu server/admin credentials trong BuildConfig, Info.plist hoặc Remote Config.

## 10. Chọn nguồn config và thứ tự ưu tiên an toàn

| Nguồn | Thích hợp | Rủi ro |
| --- | --- | --- |
| Build-time static fields | App env, API host, public OAuth ID, feature compatibility | Sai variant/đóng gói lộ bí mật nếu nhét secrets |
| Variant resources / xcconfig | Icon/name, URL scheme/host, entitlements references | Merge precedence sai |
| Runtime fetched config | Feature flags, rollout weights, non-secret policy có ký/kiểm | Tamper, stale cache, env crossover |
| Protected server-side secrets | Private keys, signing, admin access, DB credentials | IAM policy sai làm prod leak |
| Xcode scheme Run arguments | Dev/test behavior khi chạy từ Xcode | Không tự tồn tại cho app TestFlight/App Store |
| CI env variables | Build signing/deployment pipeline context | Logs/PR untrusted có thể đọc nếu scope sai |
| User preferences | Theme/sync network choices | Không cho user chọn prod backend bằng một toggle bình thường |

### 10.1. Phân biệt ba tên “environment”

**Build environment** là bộ setting khi compile/sign. **Deployment environment** là backend/dữ liệu thật được request. **Runtime environment** là config người dùng/app có thể nhận sau khi cài. Chúng phải **khớp một contract đã được duyệt**. Remote Config được phép bật tính năng trong staging, nhưng không được dùng một flag không xác thực để biến staging artifact thành client production.

### 10.2. Khuyến nghị thứ tự

Định danh environment gốc được **khóa tại build time** cho release artifacts. Endpoint được chọn từ allowlist cố định cho environment; runtime config chỉ thay các settings đã được giới hạn/signed và nằm **trong** environment đó. CI phải xác minh artifact sau package, không chỉ tin source file.

## 11. Android Gradle: flavors dev/staging/prod và build types

Android Gradle Plugin tạo **build variants** bằng cách kết hợp một **product flavor** ở từng dimension với một **build type**. Ba flavors dev/staging/prod và hai build types debug/release tạo **sáu variants**; không có nghĩa cả sáu được phép đưa lên store.

Ví dụ **app/build.gradle.kts**; cần điều chỉnh plugins, SDK versions, signing và dependency theo project thật:

~~~kotlin
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.example.fieldreports"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.example.fieldreports"
        minSdk = 26
        targetSdk = 35
        versionCode = 100
        versionName = "1.0.0"
    }

    buildFeatures {
        buildConfig = true
    }

    flavorDimensions += "environment"

    productFlavors {
        create("dev") {
            dimension = "environment"
            applicationIdSuffix = ".dev"
            versionNameSuffix = "-dev"
            buildConfigField("String", "APP_ENV", "\"DEV\"")
            buildConfigField(
                "String", "API_HOST", "\"api.dev.example.invalid\""
            )
        }
        create("staging") {
            dimension = "environment"
            applicationIdSuffix = ".staging"
            versionNameSuffix = "-staging"
            buildConfigField("String", "APP_ENV", "\"STAGING\"")
            buildConfigField(
                "String", "API_HOST",
                "\"api.staging.example.invalid\""
            )
        }
        create("prod") {
            dimension = "environment"
            buildConfigField("String", "APP_ENV", "\"PROD\"")
            buildConfigField(
                "String", "API_HOST", "\"api.example.invalid\""
            )
        }
    }

    buildTypes {
        getByName("debug") {
            isDebuggable = true
        }
        getByName("release") {
            isDebuggable = false
            isMinifyEnabled = true
            // Release signing, R8 and shrink resources:
            // configure separately for the real project.
        }
    }
}
~~~

**Giới hạn:** Đây là ví dụ dạy cấu hình, không phải project/build hoàn chỉnh. `compileSdk=36` là một giá trị minh họa, **không phải yêu cầu** phải dùng SDK này. Android Gradle Plugin có thể thay đổi DSL giữa phiên bản; phải pin/kiểm AGP tương ứng. Nếu khai báo custom `BuildConfig` fields, bật `buildFeatures.buildConfig` khi plugin yêu cầu. **Không nhúng credentials hoặc server secrets** vào `buildConfigField`: mọi hằng được đóng gói trong client đều có thể bị đọc lại.

### 11.1. Sáu variants nhưng policy phân phối khác nhau

| Variant | Debuggable | App environment | Quy tắc ví dụ |
| --- | --- | --- | --- |
| `devDebug` | Có | DEV | Developer/test |
| `devRelease` | Không | DEV | Test release optimizations |
| `stagingDebug` | Có | STAGING | Debug có giới hạn |
| `stagingRelease` | Không | STAGING | UAT/release rehearsal |
| `prodDebug` | Có | PROD | **Chặn build/deploy thường quy** |
| `prodRelease` | Không | PROD | Candidate khi qua gates |

**prodDebug là một tổ hợp có thể được tạo bởi Gradle**, không có nghĩa nên dùng. CI phải chỉ rõ variant được chấp nhận và server vẫn kiểm quyền độc lập. Nếu cần chẩn đoán production, thiết kế diagnostic channels/permissions có kiểm soát thay vì phân phối debuggable production build cho tất cả.

### 11.2. Tên tác vụ Gradle

~~~text
:app:assembleDevDebug
:app:assembleStagingRelease
:app:bundleProdRelease
:app:testDevDebugUnitTest
:app:connectedStagingDebugAndroidTest
~~~

Tên task phụ thuộc Android Gradle Plugin, test variants và modules; xác minh qua project tooling ở bước triển khai. Đây là ví dụ tham khảo, không có lệnh build nào được chạy khi tạo bài này.

### 11.3. Không nhầm `applicationId` và `namespace`

**applicationId** quyết định app identity khi cài và trên Google Play, có ảnh hưởng OAuth/FCM/App Links và tách app data theo package. **namespace** là namespace code/generated R/BuildConfig, không cần đổi theo từng flavor. Nếu dev và prod có `applicationId` khác nhau, có thể cài cạnh nhau trên một máy, nhưng vẫn phải tách backend/credentials/URI associations.

## 12. Source sets, resources, manifest overlays và BuildConfig

Android có thể đặt code và resources theo variant/flavor/build type:

~~~text
app/
  src/
    main/
      java/.../ReportRepository.kt
      res/values/strings.xml
      AndroidManifest.xml
    dev/
      res/values/strings.xml
      google-services.json
    staging/
      res/values/strings.xml
      google-services.json
    prod/
      res/values/strings.xml
      google-services.json
    debug/
      AndroidManifest.xml
    release/
      AndroidManifest.xml
    stagingRelease/
      res/mipmap-hdpi/ic_launcher.png
~~~

**Sơ đồ thư mục là ví dụ**, không là yêu cầu tạo file bổ sung. Source set precedence về cơ bản là **variant > build type > flavor > main > library**, còn flavor dimensions/manifest merger có quy tắc merge riêng. Luôn xem **Merged Manifest** và packaged resources ở variant cuối cùng: những permissions, ContentProvider authorities, app labels hoặc debug flags có thể bị overlay bởi dependency.

### 12.1. Gắn nhận diện trực quan

Dev/staging nên có **app name và icon** rõ, ví dụ FieldReports DEV/STAGING; cũng có thể hiển thị banner trên một số màn hình. Đây chỉ là **phòng ngừa thao tác nhầm**, không phải bằng chứng network/security. Một screenshot màu cam không xác minh app thực sự đang gọi staging API.

### 12.2. Đọc cấu hình trong Kotlin

~~~kotlin
enum class AppEnv { DEV, STAGING, PROD }

data class EnvironmentConfig(
    val env: AppEnv,
    val apiBaseUrl: String
)

fun compiledConfig(): EnvironmentConfig {
    val env = AppEnv.valueOf(BuildConfig.APP_ENV)
    val allowedHost = when (env) {
        AppEnv.DEV -> "api.dev.example.invalid"
        AppEnv.STAGING -> "api.staging.example.invalid"
        AppEnv.PROD -> "api.example.invalid"
    }
    require(BuildConfig.API_HOST == allowedHost)
    return EnvironmentConfig(
        env = env,
        apiBaseUrl = "https://" + allowedHost
    )
}
~~~

**Mã minh họa:** `BuildConfig` từ app module, phải import đúng namespace. Host ở đây đều là `.invalid` dành cho bài học. Trong ứng dụng thật, dùng mapping environment↔host đã kiểm chứng, build-time test và TLS verification; một `require` trên client **không thể bảo vệ** server nếu client bị thay thế. Nếu config không hợp lệ, fail closed thay vì fallback sang production.

### 12.3. Android Network Security Configuration

`network_security_config.xml` có thể khác cho debug và release nếu có lý do. Android hỗ trợ **debug-overrides** cho trust anchors trong debuggable builds; chúng không được phép làm release client bỏ hostname/certificate validation. Không thêm một trust manager “accept all” vào source set main vì muốn test với MITM proxy. Debug CA, cleartext allowances, certificate pinning policies và logging phải được review trên packaged variant.

## 13. Application ID, app signing và store distribution

`com.example.fieldreports.dev` và `com.example.fieldreports` là hai identities khác nhau trên Android; có thể cài cạnh nhau và không chia sẻ sandbox data tự động. Nhưng một package có applicationId đúng mà dùng signature sai có thể không update được app đã cài bằng key khác. App Signing, upload keys, key rotation và Play Console credentials là các mặt cần tách theo policy.

| Identity/secret | Dùng ở đâu | Cách bảo vệ |
| --- | --- | --- |
| Debug signing keystore | Local developer APKs | Không ký production |
| Staging/test distribution key | Distribution nội bộ khi cần | Tách khỏi prod và giới hạn access |
| Google Play upload key | Ký bundle trước upload | Protected CI secret/authorized signer |
| Play app signing key | Google Play app signing service | Google Play App Signing policies |
| Play Developer Publishing API credential | Deploy/rollout | Least-privilege CI identity |
| OAuth signing SHA registration | Google/Firebase OAuth/App Links association | Đăng ký đúng app ID và signing cert |

**Google Play App Signing** phân biệt upload key với app signing key, là key mà Google sử dụng để ký APK phân phối khi tham gia dịch vụ. Khi đăng ký OAuth/App Links cần kiểm SHA fingerprint đúng cho channel; SHA của local debug key không đủ cho Play-distributed build.

### 13.1. Play track không đồng nghĩa backend environment

Play **internal/closed/open testing tracks** là kênh phân phối APK/AAB tới người thử, không mặc định chuyển app sang staging backend. Cùng một code commit có thể tạo stagingRelease riêng với app ID riêng, hoặc prodRelease cho internal tests trong các điều kiện đúng policy. Không upload app staging có `applicationId` production chỉ vì “internal test” nếu rủi ro điều hướng dữ liệu/overwrites chưa được kiểm.

### 13.2. Tách package và versionCode

VersionCode/updates được store kiểm theo package/app identity. Thay suffix từ staging sang prod tạo **một Android app identity khác**, không “promote” nguyên app đã cài và không tự di chuyển sandbox dữ liệu. Nếu muốn chuyển tester từ staging sang prod, cần kế hoạch install/login/data riêng; tránh tự chuyển offline drafts giữa hai hệ thống mà không được phép.

## 14. Firebase/FCM và Google OAuth theo flavor

Firebase hướng dẫn dùng **Firebase projects riêng** cho development/production khi cần cô lập, và Google Services Gradle plugin hỗ trợ cấu hình `google-services.json` theo flavor/variant:

~~~text
app/src/dev/google-services.json
app/src/staging/google-services.json
app/src/prod/google-services.json
~~~

Đảm bảo mỗi file liên kết đúng Firebase Android app registration/package của flavor. Nếu có thêm file root-level, cần kiểm selection precedence; luôn verify **packaged Firebase project ID** trong runtime/integration tests, không chỉ dựa vào tên file.

### 14.1. Firebase config file không phải private Admin secret

Firebase mobile config gồm identifiers, API keys có model bảo vệ riêng; không được coi chúng như bí mật backend. Tuy nhiên **Firebase Admin SDK service-account private keys, FCM sending credentials và backend signing keys** phải nằm trong server/secret manager, không đóng gói trong APK/AAB. Dùng Firebase Security Rules/AuthZ để bảo vệ dữ liệu, không giả public project ID là defense.

### 14.2. Google OAuth registrations và SHA

Khi applicationIdSuffix khác nhau, Google Sign-In/OAuth registration cần đúng package name, signing certificate SHA fingerprints và redirect/client setup tương ứng. Một staging-signed APK có thể không hoạt động với credential chỉ đăng ký SHA debug. Tách registration và test session issuer/audience; không dùng một client có origins/redirects quá rộng để tránh quản lý.

### 14.3. FCM token và account binding

FCM registration token gắn app installation/Firebase project và có thể rotate. Backend nên lưu token cùng **environment + app identity + authenticated account/device binding**; xóa/cập nhật binding khi logout theo privacy policy. Một staging FCM token không phải production credential; push payload không thay server resource authorization.

## 15. Android App Links, providers và notification identity

Tách app IDs có hệ quả:

- **Android App Links:** Digital Asset Links association dựa trên package name và signing cert. Với app ID/signer mới, đăng ký mới tương ứng domain.
- **OAuth redirects:** Scheme/host/path và registered redirect URI phải đúng environment/client ID, có PKCE/state.
- **ContentProvider authorities:** Cần unique giữa app dev/staging/prod cùng cài trên một thiết bị; tránh constant authority hardcode gây conflicts.
- **Custom signature permissions:** Scope/name theo chính sách để không vô tình chia quyền giữa variants.
- **Backups/local files:** App IDs khác nhau có sandbox khác nhau; vẫn kiểm cloud/account links/restore và không copy production data sang test.
- **Notifications:** Channels/tokens theo app installation, không thể dùng channel label để suy server environment.
- **App Links:** Một device có thể có nhiều apps claim related links; kiểm link hosts/path và choice behavior trên device thật.

### 15.1. Ví dụ domain mapping

~~~text
DEV      https://links.dev.example.invalid/reports/R-104
STAGING  https://links.staging.example.invalid/reports/R-104
PROD     https://links.example.invalid/reports/R-104

STAGING app accepts staging links only.
PROD app accepts production links only.
Any route still requires current principal and server ACL.
~~~

Không fallback tự động từ staging domain sang production chỉ vì lỗi DNS. Link hợp lệ từ môi trường tương ứng cũng không cấp quyền đọc resource; backend phải kiểm account/tenant/ACL.

## 16. iOS: Xcode target, build configuration và scheme khác nhau

Xcode có những khái niệm không tương đương hoàn toàn với Android:

- **Target:** Mô tả một sản phẩm có bundle resources, source files, entitlements, Info.plist, signing settings.
- **Build configuration:** Bộ build settings, thường Debug/Release; có thể thêm DevDebug, StagingRelease, ProdRelease.
- **Scheme:** Chọn target, cách **Run/Test/Profile/Analyze/Archive**, và build configuration cho từng action.
- **xcconfig:** Tệp văn bản chứa build settings dễ review/version-control.
- **Bundle Identifier:** Danh tính app trong Apple ecosystem.
- **Provisioning profile, signing certificate, entitlements:** Quy định quyền/capability và phân phối theo App ID/team/channel.

Một sơ đồ tổ chức khả thi:

~~~text
Xcode project FieldReports
  Target: FieldReportsApp
    Build configurations:
      DevDebug
      StagingDebug
      StagingRelease
      ProdRelease

  Shared schemes:
    FieldReports Dev
      Run: DevDebug
      Test: DevDebug
    FieldReports Staging
      Run: StagingDebug
      Test: StagingDebug
      Archive: StagingRelease
    FieldReports Production
      Run: ProdRelease (controlled)
      Test: ProdRelease where supported
      Archive: ProdRelease
~~~

**Lưu ý:** Xcode cho phép scheme chọn **configuration khác nhau cho mỗi action**; mở **Edit Scheme → Run/Test/Archive** để xác nhận. Một scheme tên “Production” **không chứng minh** Archive action dùng ProdRelease; CI phải kiểm kết quả thực. Các môi trường có thể dùng **nhiều targets** thay vì một target nếu capabilities/resources khác nhiều; chọn dựa vào độ phức tạp và khả năng kiểm soát config.

### 16.1. Shared schemes và CI

Schemes dùng bởi CI cần được **shared** trong project và check-in đúng nơi theo quy trình nhóm. Xcode scheme environment variables trong Run/Test/Profile chỉ tồn tại trong quá trình launch đó; **không tự gắn vào App Store/TestFlight archive**. Đừng thiết kế prod API host phụ thuộc vào một environment variable chỉ được set trong Xcode Run action.

## 17. iOS xcconfig, Info.plist và Swift config

Một cách quản lý cấu hình là tạo các file **xcconfig** riêng và bind với build configurations tương ứng. Ví dụ:

~~~text
Config/
  DevDebug.xcconfig
  StagingDebug.xcconfig
  StagingRelease.xcconfig
  ProdRelease.xcconfig
~~~

Nội dung **DevDebug.xcconfig**:

~~~text
APP_ENV = DEV
PRODUCT_BUNDLE_IDENTIFIER = com.example.fieldreports.dev
APP_DISPLAY_NAME = FieldReports Dev
API_HOST = api.dev.example.invalid
CODE_SIGN_ENTITLEMENTS = Config/Dev.entitlements
~~~

**StagingRelease.xcconfig**:

~~~text
APP_ENV = STAGING
PRODUCT_BUNDLE_IDENTIFIER = com.example.fieldreports.staging
APP_DISPLAY_NAME = FieldReports Staging
API_HOST = api.staging.example.invalid
CODE_SIGN_ENTITLEMENTS = Config/Staging.entitlements
~~~

**ProdRelease.xcconfig**:

~~~text
APP_ENV = PROD
PRODUCT_BUNDLE_IDENTIFIER = com.example.fieldreports
APP_DISPLAY_NAME = FieldReports
API_HOST = api.example.invalid
CODE_SIGN_ENTITLEMENTS = Config/Prod.entitlements
~~~

**Các đường dẫn đều chỉ là ví dụ** và các file này **không được tạo** trong bước viết lesson. Các setting không được khai báo có thể inherited từ target/project, và settings set trực tiếp trong Xcode có thể override xcconfig. Xác minh **effective build settings** thay vì chỉ đọc một tệp.

### 17.1. Tránh lỗi cú pháp URL có dấu // trong xcconfig

Theo quy tắc parser xcconfig, chuỗi `//` có nghĩa **bắt đầu comment** trong một số vị trí. Viết thẳng **API_BASE_URL = https://api...** mà không kiểm parser có thể khiến giá trị bị cắt. Cách dễ kiểm hơn: khai báo riêng **API_HOST**, tạo URL trong code bằng **URLComponents** với scheme HTTPS. Nếu thực sự phải có URL nguyên vẹn trong xcconfig, dùng kỹ thuật escape/interpolation được tài liệu Xcode hỗ trợ và kiểm effective setting/Info.plist đầu ra.

### 17.2. Bind build settings vào Info.plist

Đặt các entries (khái niệm) trong Info.plist:

~~~xml
<key>AppEnvironment</key>
<string>$(APP_ENV)</string>
<key>ApiHost</key>
<string>$(API_HOST)</string>
<key>CFBundleDisplayName</key>
<string>$(APP_DISPLAY_NAME)</string>
~~~

Các string `$(...)` được Xcode expand từ settings nếu được cấu hình đúng. **Đừng đặt service private keys vào Info.plist**: file nằm trong app bundle và người có IPA có thể đọc.

### 17.3. Swift đọc và xác minh config sau khi đóng gói

~~~swift
import Foundation

enum AppEnvironment: String {
    case DEV
    case STAGING
    case PROD
}

struct EnvironmentConfig {
    let environment: AppEnvironment
    let baseURL: URL

    static func load(bundle: Bundle = .main) throws -> Self {
        enum ConfigError: Error {
            case missing, unknownEnvironment, mismatchedHost
            case invalidURL
        }

        guard let envText = bundle.object(
            forInfoDictionaryKey: "AppEnvironment"
        ) as? String,
        let env = AppEnvironment(rawValue: envText),
        let host = bundle.object(
            forInfoDictionaryKey: "ApiHost"
        ) as? String else {
            throw ConfigError.missing
        }

        let expectedHost: String
        switch env {
        case .DEV: expectedHost = "api.dev.example.invalid"
        case .STAGING:
            expectedHost = "api.staging.example.invalid"
        case .PROD: expectedHost = "api.example.invalid"
        }
        guard host == expectedHost else {
            throw ConfigError.mismatchedHost
        }

        var url = URLComponents()
        url.scheme = "https"
        url.host = host
        guard let baseURL = url.url else {
            throw ConfigError.invalidURL
        }
        return EnvironmentConfig(environment: env, baseURL: baseURL)
    }
}
~~~

**Giới hạn:** Đây là code minh họa cho **example.invalid**, chưa xử lý mọi endpoint và auth IDs. Trong app thật dùng constants theo approved environment contract; test build settings/packaged Info.plist và TLS. Một runtime check trên client bị sửa có thể bị bypass; backend vẫn phải bảo vệ resources bằng IAM/AuthN/AuthZ.

## 18. Bundle IDs, signing, capabilities và entitlement isolation

Nếu muốn cài FieldReports Dev, Staging và Production **cùng trên một iPhone**, các apps cần **bundle identifiers** riêng, với App IDs/provisioning được đăng ký đúng. Một shared scheme không tự tạo App ID/capability mới; Apple Developer portal/Xcode signing phải được cấu hình theo bundle ID và team.

| Hạng mục | Dev | Staging | Prod |
| --- | --- | --- | --- |
| Bundle ID | com.example.fieldreports.dev | com.example.fieldreports.staging | com.example.fieldreports |
| Display name/icon | DEV rõ ràng | STAGING rõ ràng | FieldReports |
| Provisioning | Development profile | Development/Ad Hoc/Distribution tùy channel | App Store distribution |
| Signing keys | Approved dev signing | Test signing/distribution | Approved release signing |
| Push entitlement | Theo profile & channel | Theo profile & channel | Theo profile & channel |
| App Groups/Keychain | Riêng theo nhu cầu | Riêng theo nhu cầu | Prod-only groups |
| Associated Domains | Dev domain | Staging domain | Prod domain |

**Tách bundle ID không tự tách mọi Keychain/App Group** nếu entitlements cố tình cho phép dùng group chung. Kiểm **effective signed entitlements** và app-group/keychain-access-groups, không chỉ Info.plist. Không đặt staging và prod vào cùng App Group hoặc Keychain access group cho dữ liệu confidential nếu không có thiết kế/risk approval.

### 18.1. Cùng Team ID khác Bundle ID

Apple App ID có Team ID + Bundle ID. Associated Domains, APNs topic, app group/access groups, App Attest và Sign in with Apple có cấu hình liên quan app identity/capabilities. Khi đổi bundle ID để tạo staging app, đăng ký thêm App ID/profiles và kiểm các liên kết; không chỉ sửa một dòng trong xcconfig.

### 18.2. Build configuration không thay signing profile tự động

Xcode automatic signing có thể tự giải quyết profiles trong điều kiện nhất định, nhưng CI signing/provisioning phải có quyền và Team ID rõ. Một scheme Staging với bundle ID production có thể vô tình tạo archive nhầm ứng dụng. Release checks nên trích xuất bundle ID, signing identity, entitlements từ **IPA/xcarchive cuối cùng**. Không log private certificate key hoặc export sensitive signing material ra artifacts.

## 19. iOS Associated Domains, Keychain/App Groups và URL routing

Tách môi trường có hệ quả với:

- **Universal Links:** Staging host cần domain association với staging app ID; production host chỉ associate app được phép.
- **Custom URL schemes:** Scheme phải unique nếu có thể, nhưng không có cùng mức verified ownership như Universal Links; OAuth PKCE/state kiểm lại.
- **Keychain sharing:** Nếu staging/prod dùng chung access group, tokens/test session có thể lẫn; chỉ chia sẻ khi được thiết kế/đánh giá, không theo tiện lợi.
- **App Groups:** Share extension/widget nếu có phải dùng group tương ứng environment; không tạo một shared file container cho staged/test và production content.
- **Push topic/bundle ID:** APNs token và topic/entitlement tương ứng signed identity; một app đã chuyển bundle ID có token/topic riêng.
- **Siri, widgets, app extensions:** Extension bundle identifiers/provisioning cũng phải thuộc environment đúng.
- **Associated Domains entitlement:** Khai domain theo env và xác minh AASA trên website, không chỉ tên scheme.
- **URLCache/Keychain backup:** Cần quyết định retention/migration khi người dùng cài nhiều apps trên một máy.

### 19.1. Lưu ý khi test App Links/Universal Links trên thiết bị có cả ba app

Nếu nhiều app claim domain/path trùng, OS có thể xử lý lựa chọn/fallback không như tester mong đợi. Không dùng một link production để test điều hướng staging. Test đủ launcher, link tap, cold launch, logged out/logged in, account switch và deny cross-tenant. Các route đã verified ở OS vẫn cần **backend resource ACL**.

## 20. Apple APNs: sandbox/production không đồng nghĩa Dev/Staging/Prod

Apple có hai APNs environments chính:

| APNs endpoint | Chế độ | Ghi chú |
| --- | --- | --- |
| api.sandbox.push.apple.com | Development | Theo entitlement development |
| api.push.apple.com | Production | App distribution/production entitlement |

**aps-environment** entitlement có giá trị **development** hoặc **production**, và Xcode thường đặt theo provisioning profile. **Development-signed Xcode build** thường dùng APNs sandbox; **TestFlight distribution-signed build dùng APNs production**, dù app được cấu hình gọi **staging backend**. Production App Store build cũng dùng APNs production.

**Đây là điểm trọng tâm:** Đừng viết quy tắc “nếu APP_ENV=STAGING thì gửi APNs sandbox”. Thay vào đó backend push phải biết **token được đăng ký ở APNs environment nào**, app topic/bundle ID nào, account/device binding nào; lưu thông tin này riêng với **deployment environment**.

### 20.1. Một ví dụ staging TestFlight

~~~text
App Build:
  APP_ENV = STAGING
  Bundle ID = com.example.fieldreports.staging
  Backend = api.staging.example.invalid

Distribution:
  TestFlight (distribution signed)

Push:
  aps-environment = production
  APNs endpoint = api.push.apple.com
  apns-topic = com.example.fieldreports.staging
  Device token = staging-app token, not prod-app token

Backend:
  Only staging push bindings and synthetic accounts
~~~

APNs **production endpoint** ở đây không có nghĩa app dùng production backend. Token, topic và bundle identity vẫn phải chính xác. Không gửi token một staging app sang push topic của production app; các loại token/channel có lifecycle riêng.

### 20.2. FCM trên iOS

Firebase Messaging có thể tích hợp APNs/FCM; Firebase project và iOS app configuration cần khớp bundle ID, APNs credentials, entitlement/provisioning và backend environment. Không suy từ tên file GoogleService-Info.plist rằng APNs là sandbox; cần kiểm **signed aps-environment** và token registration thực tế.

### 20.3. Kiểm APNs bằng bằng chứng, không bằng tên scheme

Kiểm **IPA signed entitlements**, token registration, APNs response/provider logs, topic và device app identity. “Scheme Staging” không đủ làm assertion; một TestFlight app có thể bị gửi vào sandbox endpoint gây lỗi push. Khi failure do wrong APNs environment, sửa provider routing chứ không đổi backend sang prod.

## 21. In-App Purchase và subscription sandbox không cùng trục backend

Thanh toán là nhóm tích hợp **đặc biệt nguy hiểm nếu nhầm môi trường**. Đừng cho QA dùng user thật và product ID thật trong một luồng kiểm thử không kiểm soát, hoặc coi giao dịch trên TestFlight là purchase có thu tiền.

### 21.1. Apple StoreKit

Apple hỗ trợ:

1. **StoreKit Testing trong Xcode**: Test tại chỗ với cấu hình StoreKit test, có dữ liệu/transaction ký bởi môi trường test của Xcode theo khả năng.
2. **App Store sandbox**: Test purchases, renewals, refunds/interruptions và server notifications bằng sandbox accounts.
3. **TestFlight**: Apps được phân phối qua TestFlight dùng **IAP sandbox**, không xử lý charges thật theo tài liệu Apple.
4. **App Store production**: Giao dịch production có xử lý tài chính thật theo store/policy.

**Điểm dễ nhầm:** Một app **TestFlight** dùng **APNs production** nhưng **StoreKit IAP sandbox**. Cùng lúc app có thể kết nối **staging API**; đây là **ba environment axes khác nhau**.

### 21.2. Backend phải kiểm transaction environment

App Store Server API/Notifications phân biệt sandbox với production và transaction verification có environment fields, signed transaction data và event sources theo contract. Không chỉ đọc một Boolean “isTestFlight” do client gửi rồi cấp quyền dài hạn. Backend phải:

- Xác thực purchase/transaction theo Apple/Google signed proofs và server-side rules;
- Bind entitlement tới **store environment + app/bundle identity + user account**;
- Không cho sandbox purchase kích hoạt production service entitlement khi không được phê duyệt;
- Xử lý restore/refund/revocation, duplicate notification và ordering;
- Định nghĩa staging notifications endpoints riêng, alert/rate limit và test fixtures;
- Test cả trường hợp sandbox receipt gửi nhầm production verification endpoint, theo fallback/API contract của provider nếu có.

### 21.3. Google Play Billing

Android Play Billing có các khái niệm **license testers, testing tracks, test purchases và product catalog**. Việc app ở internal testing track **không bảo đảm mọi thanh toán đều giả miễn phí** nếu tài khoản/setup không đúng; phải kiểm chính sách Google Play Billing hiện tại và sử dụng test accounts/flows được phê duyệt.

Các câu hỏi:

- Google Play app ID và product IDs của variant là gì?
- Tester có nằm trong license-testing configuration và đúng Play account không?
- Purchase token được backend verify trong service nào, có bind package/product/account không?
- Có test acknowledgement, cancellation, refund và subscription renewal riêng không?
- Nếu app staging dùng package ID khác prod, product setup và Play Console registration đã tương ứng chưa?

Không tạo transaction tiền thật chỉ để chứng minh môi trường staging an toàn.

## 22. Apple Firebase, Crashlytics và analytics theo environment

Với Apple platforms, Firebase config thường nằm trong **GoogleService-Info.plist**. Khi có nhiều targets/configurations, cần chọn đúng Firebase app/project cho **mỗi bundle ID**. Firebase hướng dẫn:

- Nhiều targets: mỗi target có config/target membership phù hợp.
- Một target với nhiều configs: dùng tên plist khác nhau và tạo **FirebaseOptions(contentsOfFile:)**, gọi **FirebaseApp.configure(options:)** khi muốn chọn named config.
- Kiểm logic init và thời điểm các SDK bắt đầu tự cấu hình để tránh khởi tạo nhầm default project.

Ví dụ **Swift minh họa** khi dùng explicit config resource tên theo environment:

~~~swift
import Foundation
import FirebaseCore

enum FirebaseSetupError: Error {
    case missingConfig
}

func configureFirebase(for environment: AppEnvironment) throws {
    let configName: String
    switch environment {
    case .DEV:
        configName = "GoogleService-Info-Dev"
    case .STAGING:
        configName = "GoogleService-Info-Staging"
    case .PROD:
        configName = "GoogleService-Info-Prod"
    }

    guard let fileURL = Bundle.main.url(
        forResource: configName,
        withExtension: "plist"
    ),
    let options = FirebaseOptions(
        contentsOfFile: fileURL.path
    ) else {
        throw FirebaseSetupError.missingConfig
    }

    FirebaseApp.configure(options: options)
}
~~~

**Code không đủ để đưa production ngay:** Cần import/link Firebase SDK đúng phiên bản, xử lý chỉ cấu hình một lần, App Delegate/SwiftUI lifecycle, resource target membership, analytics initialization effects và verify Firebase project ID. Nếu một SDK auto-init trước khi code chọn environment, đã có nguy cơ event sent to wrong project. Nên ưu tiên **đóng gói đúng một config đã verify cho mỗi artifact** khi có thể, giảm accidental inclusion.

### 22.1. Crash reporting và privacy

- Dev có thể log stack traces chi tiết với synthetic data; prod chỉ có redacted analytics/crash events theo consent/retention.
- Crashlytics project/stream được tách env để staging crashes không làm sai crash-free users production.
- Telemetry chứa env, app ID, build hash, version, platform, device model nhưng không raw token/report/photos.
- Staging/prod user IDs được **namespace** để tránh link dữ liệu người dùng nhầm.
- Monitor số báo cáo R-104 đã confirmed theo **environment**; đừng gộp business metrics giữa các datasets.

### 22.2. Remote Config và attribution

Firebase Remote Config, Analytics và third-party attribution có thể chạy trên nhiều env, nhưng flag rollout phải có scope env và quyền người vận hành. Một flag chỉ bật chức năng đã nằm trong binary không tự tạo signing/entitlement mới; không dùng remote flags để chuyển endpoint sang production mà không qua build/release controls.

## 23. Secrets, config public và kẻ tấn công xem được binary

**Mobile binary là public artifact**: strings trong BuildConfig, Info.plist, resources, bundled JSON/plist và native code có thể bị phân tích. Một pipeline đúng không đặt private credentials vào code hay asset client.

| Loại | Có thể trong binary? | Kiểm soát phù hợp |
| --- | --- | --- |
| API base URL, environment code | Có, vì là public config | Explicit allowlist + artifact check |
| Firebase project ID/client API key | Có khi SDK yêu cầu | Provider restrictions/Security Rules/quotas |
| OAuth public client ID | Có | PKCE/redirect/state, server validation |
| Public certificate/pins khi có policy | Có | Pin rotation và CA trust policies |
| User access token sau login | Runtime data, không build time | Short-lived/KeyStore/Keychain, no logs |
| Refresh token | Runtime secret theo provider | Secure storage/rotation/revocation |
| OAuth confidential client secret | **Không** | Backend secret store |
| Firebase Admin SDK private key | **Không** | Server-only IAM and rotation |
| APNs .p8 signing key | **Không** | Push provider backend secret |
| Android production upload key private material | **Không** | Protected signing service/CI |
| Apple distribution signing key | **Không** | Controlled keychain/HSM/CI |
| Production DB password | **Không** | Server secret manager, least privilege |

### 23.1. CI access policies

- Prod secrets chỉ cấp cho production deployment/signing job, không cho bất kỳ PR from forks.
- Staging build dùng staging credentials; production signing credentials không được expose trong staging logs/artifacts.
- Dùng OIDC federation/short-lived credentials tới cloud khi provider hỗ trợ, tránh long-lived plaintext keys.
- Secrets managers có IAM theo environment/project, rotation và audit.
- CI logs, diagnostic artifacts, crash dumps và dependency tooling không được hiển thị private key hoặc secret value.
- Reviewer/phân quyền phê duyệt production có thể tách với tác giả thay đổi theo chính sách.
- Emergency compromise: thu hồi token, rotate key, điều tra artifacts đã phát hành.

### 23.2. Nguy cơ về API key tưởng là bí mật

Một API key nhúng trong Android/iOS app thường có thể trích xuất. Các controls hợp lý bao gồm restrict key theo app bundle/package/certificate/API, rate limits và backend verification cho những thao tác nhạy cảm. **Không cho phép chỉ cần biết API key client là có quyền xóa report hoặc đọc dữ liệu production.**

## 24. CI/CD: test – build – verify – approve – release

Một pipeline an toàn không chỉ chạy build thành công; nó kiểm **phép ghép** giữa source commit, environment, signing identity, endpoint config, package identity và target distribution.

~~~mermaid
flowchart TD
    COMMIT["Reviewed source commit + lockfiles"] --> FAST["Static checks, unit/security tests"]
    FAST --> DEV["devDebug / dev scheme: internal test"]
    FAST --> STG["stagingRelease / staging archive"]
    STG --> VERIFY["Verify packaged host, identity, entitlements"]
    VERIFY --> TEST["Integration/UAT E2E on staging services"]
    TEST --> GATE{"Release gates passed?"}
    GATE -- No --> BLOCK["Block / fix / rerun"]
    GATE -- Yes --> APPROVE["Approved production release request"]
    APPROVE --> PROD["prodRelease / ProdRelease signed artifact"]
    PROD --> VERIFYPROD["Binary/hash/signature/config final check"]
    VERIFYPROD --> STORE["Play/App Store staged rollout"]
    STORE --> MONITOR["Monitor, stop rollout/rollback plan"]
~~~

### 24.1. Một GitHub Actions policy sketch (không chạy nguyên văn)

~~~yaml
name: Mobile release policy example
on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - name: Run tests and verify environment manifests
        run: echo "Replace with reviewed test commands"

  staging:
    needs: verify
    runs-on: ubuntu-latest
    environment: staging
    steps:
      - name: Build and inspect staging artifacts
        run: echo "Replace with real staging build/checks"

  production:
    needs: staging
    runs-on: ubuntu-latest
    environment: production
    steps:
      - name: Verify approval and release the correct artifact
        run: echo "Replace with protected signing/release steps"
~~~

**Ví dụ này không thực sự build/deploy gì**. Khi triển khai cần: Android/macOS runners đúng toolchains, pinned dependencies/actions, branch/tag conditions, protected environments/required reviewers tùy plan, timeouts/concurrency, OIDC/credentials, artifact digest/signing verification, store API integration và rollback workflow. Không dùng `echo` như bằng chứng production gate.

GitHub Actions environments có deployment protection rules, reviewer/branch restrictions và environment-scoped secrets theo khả năng/plan; **đừng suy protected environment tự được bật** chỉ vì job ghi `environment: production`. Kiểm policy thực tế trong repo/organization. App khác như GitLab/Bitrise/CircleCI có cơ chế tương đương, nhưng phải review quyền riêng.

### 24.2. Manifest bằng chứng cho mỗi artifact

~~~yaml
artifact:
  platform: ANDROID
  sourceCommit: "sample-git-sha"
  environment: STAGING
  variant: stagingRelease
  appId: com.example.fieldreports.staging
  apiHost: api.staging.example.invalid
  signingIdentityHash: "sample-certificate-sha256"
  firebaseProject: fieldreports-stg
  artifactSha256: "sample-artifact-digest"
  testSuite: "staging-regression-run-id"
  approvalState: "QA_APPROVED"
~~~

Đây là dữ kiện test giả định; signing hash và artifact hash phải được **đọc từ artifact thực** chứ không tin một YAML tự khai. Không ghi upload/private signing keys vào manifest. Chỉ số resource/environment giúp truy nguồn sau release.

## 25. Ký ứng dụng và phân quyền CI như một trust boundary

### 25.1. Android

- Build `bundleProdRelease` hoặc artifact variant đã được phê duyệt, không dùng `assembleRelease` mơ hồ trong project có flavors.
- Kiểm merged manifest, applicationId, debug flags, network config, Google services project, signing certificate.
- Production upload key được bảo vệ và audit, CI token chỉ có scope release cần thiết.
- Google Play track phải đúng intended audience, staged rollout/approval, versionCode policy.
- Bảo vệ release artifact integrity bằng SHA-256/digest và provenance; không tải artifact từ job khác mà không xác minh.

### 25.2. iOS

- Scheme của **Archive** phải chọn đúng **ProdRelease**, bundle ID, entitlements, provisioning và team.
- `xcodebuild archive/exportArchive` cần explicit workspace/project, scheme, configuration, destination và export options theo Xcode version; không copy một lệnh generic rồi giả đúng.
- Keychain signing identities, provisioning private assets và App Store Connect API credentials nằm trong protected macOS CI runner/secrets store.
- Kiểm **effective signed entitlements** và **Info.plist trong IPA/xcarchive**, không chỉ source xcconfig.
- Phân biệt Ad Hoc/Development/TestFlight/App Store distributions và hiệu ứng APNs/StoreKit.
- App Store Connect/TestFlight release reviewers/permissions và phased release policy được quản lý theo organization.

### 25.3. Ranh giới “build lại từ cùng commit”

Do Android và iOS cần **identity/config/signing khác nhau** cho dev/staging/prod, khó bảo đảm “một binary duy nhất” dùng cho mọi môi trường và đổi endpoint bằng runtime flags. Chính sách thực tế:

1. Giữ **cùng reviewed source commit + dependency lock + toolchain provenance**.
2. Build **staging và production artifacts riêng**, với public config/signing differences đã khai báo.
3. Kiểm chúng có cùng logic quan trọng, cùng test suite, cùng schema/API compatibility và no feature-code drift ngoài allowed config.
4. Cố định release candidate commit/tag; không rebuild production từ nhánh đã có thêm commit chưa QA.
5. So sánh diff của build-time inputs và artifacts, lưu hashes; production candidate phải được smoke test trong một môi trường/thiết bị không gây real side effects.

**Build once, deploy many** là nguyên tắc tốt với server artifacts có runtime config an toàn; nhưng trên mobile có signing/app IDs/entitlements và binaries khác nhau. Không hứa **bit-for-bit identical binary** khi prod và staging bundle/package IDs khác, trong khi vẫn yêu cầu release provenance và functional parity.

## 26. Backend/data isolation, migrations, fixtures và trạng thái offline

Môi trường app chỉ là **một lớp**. Dev/staging/prod cần dịch vụ và data boundaries tương ứng; nếu một staging worker dùng prod DB credentials, app staging có app ID đúng vẫn có thể gây lỗi thật.

### 26.1. Infrastructure as Code và tài khoản/cloud projects

Tách resources bằng account/project/subscription theo mức rủi ro phù hợp, không chỉ đổi tên database:

| Resource | Dev | Staging | Prod |
| --- | --- | --- | --- |
| Cloud account/project | dev-account | staging-account | restricted-prod-account |
| DB user/role | dev-app-role | staging-app-role | prod-app-role |
| Database/schema | report_dev | report_staging | report_prod |
| Storage bucket | fieldreports-dev-media | fieldreports-stg-media | fieldreports-prod-media |
| Queue/topic | upload-dev | upload-staging | upload-prod |
| OAuth issuer/audience | dev IdP/client | staging IdP/client | prod IdP/client |
| Push token registry | dev app IDs | staging app IDs | production app IDs |
| Audit/logs | Dev redacted debug | QA bounded | Prod restricted/retained |

**Đây là tên minh họa.** Dùng IAM/network restrictions để staging credentials không thể kết nối production DB/queue/bucket; quyền deployment không đồng nghĩa quyền đọc toàn bộ customer data.

### 26.2. Schema migration: staging là buổi diễn tập, không phải bản sao dữ liệu thật

Một migration release nên:

1. Chạy unit/integration tests trên DB schema fixture đã định.
2. Chạy migration rehearsal trên **staging copy hoặc synthetic dataset có kích thước/hình dạng đủ đại diện**, không cần PII thật.
3. Kiểm forward compatibility với cả **app phiên bản cũ** còn đang cài trên thiết bị.
4. Không thực hiện DB destructive reset trên production chỉ vì test staging reset thành công.
5. Backup/restore theo policy trước migration production; biết retention và recovery objective.
6. Rollout thay đổi theo mô hình **expand → migrate → contract** khi backward compatibility quan trọng.
7. Nếu production schema đã thay đổi, rollback mobile app không có nghĩa rollback server DB được.
8. Test idempotency, retry và partial failure trong môi trường riêng.

### 26.3. Reproducible fixtures

FieldReports staging seed:

~~~yaml
fixture:
  name: staging-report-sync
  environment: STAGING
  tenant: X
  account: A
  reportId: R-104
  syntheticImageCount: 3
  syntheticBytesTotalMiB: 12
  operationId: P-104
  expectedServerEffects: 1
  containsProductionData: false
~~~

Các IDs chỉ có ý nghĩa trong staging. Nếu muốn reset, dùng **explicit staging-only service identity**, dry-run, audit và giới hạn scope; không cho một shell script nhận empty DB URL rồi fallback tới production.

### 26.4. Offline persistence và account scope

Outbox P-104 phải lưu **environment + tenant + account + logical operation ID + payload refs**, không chỉ operation ID. Khi app bị kill, worker khởi động lại vẫn biết dữ liệu thuộc staging A/X. Khi người dùng B/Y login, worker không được dùng token B để gửi operation A. Nếu binary dùng prod API do config nhầm, một request P-104 có thể được từ chối bởi token audience khác — đây là **barrier tốt**, nhưng bug config vẫn phải fail release.

## 27. Feature flags và remote configuration có ranh giới

Feature flags hữu ích cho staged rollout, A/B experiments và kill switches, nhưng không được xem là “môi trường thứ tư” hoặc đường đổi secrets.

### 27.1. Phân cấp đúng

- **Compile-time environment:** DEV/STAGING/PROD, app identity, allowed backend/IdP/Firebase hosts, immutable signing/entitlements.
- **Runtime flags:** Show optional UI, enable new upload engine, select non-sensitive retry policy within approved bounds.
- **Server flags:** Backend behavior/rollout cohorts, feature eligibility, canary resources và staged server enforcement.
- **User preferences:** Wi-Fi only, notification choices, accessibility and UX settings; không cấp quyền chọn production DB.

### 27.2. Cấm cross-environment endpoints qua remote flag

~~~text
BAD flag for staging:
  apiBaseUrl = https://api.example.invalid

ALLOWED scoped flags:
  enabled = true
  maxParallelUploads = 2
  showNewProgressUI = false

Hard invariant:
  appEnvironment == STAGING
  API host must stay in STAGING allowlist
~~~

Cấu hình từ mạng có thể bị cache cũ, offline hoặc bị sửa; validate schema, bounds, signature/trusted channel và expiration phù hợp. Nếu remote config không đến được, có **safe local default**. Không fallback sang prod để “khỏi mất tính năng”.

### 27.3. Kill switches không cứu hết lỗi

Tắt một UI flag không rút lại token đã lộ hoặc ngăn worker binary cũ có bug trên thiết bị đã offline. Backend phải có controls riêng: revoke compromised credentials, block unsafe endpoint, disable specific operations, roll back compatible server behavior và preserve durable data. Feature flags là công cụ giảm thiệt hại, không thay deployment/review gates.

### 27.4. Flag hygiene

- Owner, lý do, thời hạn xóa.
- Scope env và tenant/cohort rõ.
- Expiry/default khi offline.
- Test cả on/off và transition khi app background/restore.
- Tránh nhân số biến thể test lên vô hạn.
- Flag bật tính năng nhạy cảm phải có server AuthZ tương ứng, không phụ thuộc client flag.

## 28. Observability và điều tra sai môi trường

Metrics/logs không được trộn giữa dev/staging/prod, nhưng cũng không được thu secrets chỉ vì đội QA cần debug.

Một structured event minh họa:

~~~json
{
  "event": "sync_attempt_finished",
  "deploymentEnv": "STAGING",
  "mobileAppId": "com.example.fieldreports.staging",
  "appVersion": "1.0.0-staging",
  "buildCommit": "synthetic-sha",
  "environmentManifestHash": "synthetic-digest",
  "accountScopeHash": "synthetic-A-X",
  "operationRef": "P-104-test-fixture",
  "serverOutcome": "CONFIRMED",
  "apiHostClass": "STAGING",
  "containsCredentials": false
}
~~~

**Chỉ là ví dụ cấu trúc**; các IDs trong production có thể cần hash/tokenize và retention controls. Không log access/refresh tokens, ảnh, báo cáo gốc, location thật hoặc private signing keys. Không dùng log `API_BASE_URL` kèm query credentials; chỉ ghi env class/host đã allowlist khi cần.

### 28.1. Metrics cần lọc theo environment

| Metric | Câu hỏi | Kết quả sai nếu trộn |
| --- | --- | --- |
| Login success | Dev/staging IdP có lỗi không? | Thử token sai làm méo production auth KPI |
| Sync confirmation | Staging P-104 có đúng 1 server effect? | Synthetic report count lẫn revenue/usage |
| Push delivery | App topic/token đúng APNs env không? | Nhiều “fail” do gửi sandbox token nhầm |
| Crash-free users | Binary staging mới có crash không? | Production quality metric giả giảm |
| Purchase verification | Sandbox receipts được xử lý đúng? | Entitlement production được cấp sai |
| Feature rollout | Prod cohort có bị ảnh hưởng không? | Flag staging bị coi như prod enabled |
| API 4xx/5xx | Endpoint nào đang sai tenant/host? | Không biết release nào gây incident |
| Security access denials | Staging principal có tìm prod URL không? | Cross-env attempts bị bỏ sót |

### 28.2. Correlation không làm lộ user

Có thể ghi `environment`, `appId`, `releaseId`, `backendDeploymentId`, `traceId`, `operationId` đã giới hạn/ẩn danh để nối mobile request/backend response. Không gửi full report IDs/PII sang analytics ngoài mục đích hoặc vượt consent; telemetry vendor cũng là một trust boundary.

### 28.3. Phát hiện lỗi sai host sớm

Một cảnh báo hệ thống có thể kiểm: **staging user agent/app ID xuất hiện trong production API**, **production credential được dùng ở staging**, hoặc **production push job trỏ staging device binding**. Tuy nhiên app ID/user-agent là chuỗi client có thể giả, chỉ là dấu hiệu quan sát; auth issuer/client binding/IAM policy mới là chốt bảo vệ.

## 29. Ma trận QA/E2E cho cả Android và iOS

Không có một lần chạy trên simulator có thể chứng minh mọi liên kết signing, push, IAP, Keychain và App Links trên physical device.

| Đường kiểm | Android | iOS | Điều phải xác minh |
| --- | --- | --- | --- |
| Developer local | devDebug, emulator/device | Dev scheme, simulator/iPhone | Dev API, no prod access |
| QA staging | stagingDebug/Release, physical | Staging scheme, development/TestFlight | Staging API, accounts, data |
| Production candidate | prodRelease AAB/APK | ProdRelease IPA/xcarchive | Correct identity/signature/config |
| Auth/OAuth | Package/SHA/client ID | Bundle ID/redirect/ASWebAuthenticationSession | Wrong env auth rejected |
| Links | App Links + assetlinks.json | Universal Links + AASA | Host/app ID mapping, owner ACL |
| Push | FCM project/token | APNs env/topic/token + Firebase if used | No cross-env delivery |
| IAP/billing | Play license testers/test purchase | StoreKit Xcode/sandbox/TestFlight | No real charge in test |
| Background | WorkManager/Doze/OS kill | BGTaskScheduler/URLSession/suspend | Durable outbox, same P-104 |
| Offline | Local DB/attachments + retry | File protection, restore, Keychain | Owner and env isolation |
| Telemetry | Firebase/Crashlytics project IDs | App config + analytics | Only expected env events |

### 29.1. CI test pyramid

1. **Pure unit tests:** Enum APP_ENV → allowlisted host, invalid combinations rejected.
2. **Build contract tests:** Gradle variant/Info.plist effective settings/manifest/signed entitlements.
3. **Backend integration:** Staging principal denied prod API, prod creds denied staging per policy.
4. **Device tests:** App Links, Universal Links, push tokens and channel, OAuth redirects, local storage.
5. **E2E staging:** R-104/P-104 offline upload, remote ACK, no duplicate business effect.
6. **Store preview:** Internal Play/TestFlight on real hardware, APNs/IAP environment differences.
7. **Prod smoke:** Non-destructive, canary/monitoring, read-only/synthetic-safe operations where permitted.

### 29.2. QA không được bypass chính sách user/data

Không dùng tài khoản production thật của khách hàng để test new features khi chưa có chấp thuận/rào chắn. Với IAP, xác nhận license tester/sandbox account trước khi thử giao dịch. Với push, gửi tới test devices/app IDs và kiểm payload không có PII thật. Với CDN/object storage, dùng synthetic media riêng; không copy production DB dumps để tiện E2E.

## 30. Promotion, staged rollout, rollback và artifact provenance

Mỗi release có thể được mô tả bằng:

~~~text
Reviewed commit + dependency lock
  -> stagingRelease / Staging archive
  -> smoke tests with staging API and synthetic users
  -> approval of candidate/version
  -> prodRelease / ProdRelease build from same reviewed revision
  -> final binary config/signature/entitlements inspection
  -> Play staged rollout or App Store phased/controlled release
  -> monitor + rollback/stop/kill-switch procedure
~~~

### 30.1. Từ staging lên production **không copy database**

Promotion áp dụng cho **code/version/config policy**, không phải chuyển dữ liệu QA sang customer DB. Migrations nên rehearse ở staging nhưng **triển khai lại** với credentials/procedures production được phê duyệt; rollback DB không phải thao tác trừ khi đã thiết kế backup/restore và kiểm backward compatibility.

### 30.2. Có thể rollback cái gì?

| Hạng mục | Khả năng rollback | Giới hạn |
| --- | --- | --- |
| Feature flag | Thường tắt/đổi từ server nhanh | Binary cũ/cached flags/offline users vẫn tồn tại |
| Backend service | Có thể deploy lại version tương thích | DB schema/data effects có thể không đảo |
| Android Play rollout | Pause/stop staged rollout; publish bản fix | Bản đã cài không tự quay về version cũ |
| iOS App Store rollout | Pause phased release và gửi bản sửa | Không có universal instant uninstall/revert cho mọi thiết bị |
| Signed mobile binary | Gửi update mới khi app store cho phép | Signing/app ID/version progression |
| DB migration | Có thể khó/không thể đảo | Expand-contract/backup/data repair theo plan |
| Leaked secret | Rotate/revoke và incident response | Không “xóa” được secret đã nằm trong binary đã phát hành |

**Không tuyên bố “rollback app về bản cũ” luôn thực hiện được**: App stores và phiên bản OS có chính sách cập nhật, users có thể offline, state migration đã chạy. Thiết kế server backward-compatible với supported client versions và có feature kill switches.

### 30.3. Một production incident do staging artifact gọi prod

Runbook cần:

1. Dừng rollout và khóa deploy job có nguy cơ.
2. Kiểm **artifact digest, app ID, signing identity, build settings, bundled host, Firebase project**.
3. Tìm cross-env API/DB/push logs theo sanitized correlation IDs.
4. Nếu có token hoặc credentials đã lộ, revoke/rotate theo incident response; không chỉ đổi app banner.
5. Chặn server-side unsafe operations, giữ dữ liệu/khả năng khôi phục cho users.
6. Xây artifact sửa từ reviewed commit, test negative cases và kiểm store eligibility.
7. Báo sự cố theo policy/privacy law nếu có dữ liệu thật bị ảnh hưởng.
8. Thêm **regression gate** kiểm tổ hợp build/environment đã gây ra lỗi.

## 31. Threat model: “environment bleed” và trust boundaries

**Environment bleed** là hiện tượng dữ liệu, quyền hoặc tác vụ của một môi trường đi nhầm sang môi trường khác. Nó có thể là lỗi config thuần túy, nhưng cũng có thể gây sự cố bảo mật/tính toàn vẹn nếu vượt ranh giới quan trọng.

~~~mermaid
flowchart LR
    DEVAPP["Staging app / build"] -->|"Expected"| STGAPI["Staging API"]
    DEVAPP -.->|"Forbidden cross-env edge"| PRODAPI["Production API"]
    STGAPI --> STGDB[("Staging DB")]
    STGAPI -.->|"Forbidden IAM edge"| PRODDB[("Production DB")]
    PRODAPI --> PRODDB
    CI["CI with limited staging credentials"] --> STGAPI
    CI -.->|"Forbidden secret edge"| PRODKEY["Production signing / deploy secrets"]
~~~

### 31.1. Mười threat scenarios cần có trong risk register

| ID | Kịch bản | Điểm vượt ranh giới | Cách giảm thiểu chính |
| --- | --- | --- | --- |
| **ENV-TH01** | Staging app gửi HTTP tới prod API | Mobile config → prod backend | Static allowlist + packaged artifact test + backend auth isolation |
| **ENV-TH02** | Test script reset prod DB | CI/shell context → prod data | Separate IAM, dry-run, environment guard |
| **ENV-TH03** | Firebase config prod nằm trong dev app | Flavor config → vendor project | Variant-only config + runtime project ID test |
| **ENV-TH04** | Test notification gửi tới prod device | Push binding registry → real user | App identity/topic/token/env binding checks |
| **ENV-TH05** | Staging user token được prod API chấp nhận | Identity realms trùng | Issuer/audience/session scopes and ACL |
| **ENV-TH06** | Debug/PR job đọc production signing secret | Untrusted CI → protected secret | Protected environments, OIDC, least privilege |
| **ENV-TH07** | TestFlight build dùng APNs sandbox sai | Distribution/provisioning → push provider | Check signed aps-environment and correct endpoint |
| **ENV-TH08** | TestFlight IAP bị xử lý như production purchase | Store sandbox → entitlement backend | Transaction environment verification, idempotency |
| **ENV-TH09** | Dev/staging app share Keychain/App Group với prod | App identity → local data | Separate entitlements/groups, device test |
| **ENV-TH10** | Production feature flag trỏ tới staging | Runtime config → endpoint | Immutable host allowlist, reject cross-env remote config |

### 31.2. Impact và likelihood có phạm vi

Một rubric giả định: impact 1–5, likelihood 1–5, risk=I×L để ưu tiên review. Ví dụ ENV-TH02 có I=5, L=2 → 10 nhưng **không nên xem nhẹ** nếu một lần nhầm sẽ phá production customer DB. Yêu cầu **BLOCK khi có forbidden cross-env write path**, bất kể điểm số thấp vì “chưa từng xảy ra”. Risk score không thay owner và evidence.

### 31.3. Defense in depth

Lớp kiểm của một staging app không được gọi production có thể gồm:

1. Build-time flavor/scheme chọn staging host.
2. Packaged artifact manifest check ở CI.
3. Runtime strict allowlist không fallback.
4. DNS/network/IAM restrictions khi kiến trúc hỗ trợ.
5. Staging IdP token có audience/issuer khác và prod API reject.
6. Prod backend per-resource AuthZ/throttling độc lập.
7. Monitoring phát hiện forbidden cross-env attempt.
8. Incident runbook revoke/rollback và business data validation.

Không một lớp client-side đơn lẻ bảo đảm an toàn khi binary bị sửa. Control thực sự ngăn data access phải nằm ở backend/IAM; app/UI guards giúp ngăn lỗi triển khai và người dùng thao tác nhầm.

## 32. Unit tests xác minh mapping môi trường trong app

### 32.1. Android unit test theo variant

Một test project Kotlin có thể kiểm runtime BuildConfig trong một variant cụ thể:

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test

class EnvironmentContractTest {

    @Test
    fun stagingVariantUsesOnlyStagingHost() {
        // This test is intended for staging variants.
        if (BuildConfig.APP_ENV != "STAGING") return

        assertEquals(
            "api.staging.example.invalid",
            BuildConfig.API_HOST
        )
        assertFalse(BuildConfig.DEBUG &&
            BuildConfig.APPLICATION_ID ==
                "com.example.fieldreports")
    }

    @Test
    fun productionVariantMustUseProductionHost() {
        if (BuildConfig.APP_ENV != "PROD") return

        assertEquals(
            "com.example.fieldreports",
            BuildConfig.APPLICATION_ID
        )
        assertEquals(
            "api.example.invalid",
            BuildConfig.API_HOST
        )
    }
}
~~~

**Code test minh họa và chưa chạy:** Cách `if ... return` chỉ giới hạn phạm vi test; **một test bị skip logic bằng return không đủ chứng minh đúng variant**. CI phải gọi **explicit expected variant task** và có một test contract thực thi không skip theo release target, ví dụ đặt per-flavor test source set hoặc xác minh manifest/artifact bằng một job độc lập. Kiểm thêm `isDebuggable`, signing SHA, Firebase project, permissions và merged manifest ở binary cuối cùng.

### 32.2. Tách pure function để test nhiều môi trường

~~~kotlin
enum class Env { DEV, STAGING, PROD }

data class Endpoint(
    val scheme: String,
    val host: String
)

fun endpointFor(env: Env): Endpoint = when (env) {
    Env.DEV -> Endpoint(
        scheme = "https",
        host = "api.dev.example.invalid"
    )
    Env.STAGING -> Endpoint(
        scheme = "https",
        host = "api.staging.example.invalid"
    )
    Env.PROD -> Endpoint(
        scheme = "https",
        host = "api.example.invalid"
    )
}
~~~

Một unit test kiểm 3 mappings, reject unknown environment và không có fallback. Production code vẫn cần quyết định env từ **verified build inputs**; không cho user preference tùy ý chuyển identity từ staging sang prod.

### 32.3. iOS XCTest với bundle info

~~~swift
import XCTest
import Foundation

final class EnvironmentBundleTests: XCTestCase {

    func testResolvedEnvironmentMatchesBundleID() throws {
        let config = try EnvironmentConfig.load()
        let bundleID = try XCTUnwrap(
            Bundle.main.bundleIdentifier
        )

        switch config.environment {
        case .DEV:
            XCTAssertEqual(
                bundleID, "com.example.fieldreports.dev"
            )
        case .STAGING:
            XCTAssertEqual(
                bundleID, "com.example.fieldreports.staging"
            )
        case .PROD:
            XCTAssertEqual(
                bundleID, "com.example.fieldreports"
            )
        }
    }
}
~~~

**Lưu ý:** Test phải chạy **trong app/test host có Bundle.main đúng**; nếu chạy từ framework/unit test bundle khác, `Bundle.main` có thể không là app dự kiến. Có thể inject app bundle để kiểm có chủ đích. Để xác minh IPA, phải mở/đọc **packaged Info.plist và signed entitlements** sau archive/export, không chỉ unit tests.

## 33. Contract tests và negative environment tests

Nếu một test chỉ khẳng định “staging API 200 OK”, nó **không chứng minh staging credentials không thể ghi production**. Cần negative tests thực hiện bằng **synthetic identities** và environment-isolated staging integration infrastructure.

| Test | Hành động | Expected |
| --- | --- | --- |
| A | Staging client gọi staging API bằng staging token | Auth/ACL theo staging policy |
| B | Staging token gọi production API (non-destructive endpoint) | Rejected by prod issuer/audience/policy |
| C | Staging IAM credential thử truy cập prod bucket metadata | Access denied |
| D | Prod API token gọi staging API nếu policy không cho | Denied |
| E | Staging worker queue message được đưa vào prod queue bằng staging role | Denied |
| F | Staging OAuth redirect gửi sang prod redirect URI | Flow reject |
| G | Dev Firebase config thiếu hoặc dùng prod project ID | Build/runtime verification fail |
| H | Production flag chứa staging host | Reject, no fallback |
| I | Staging release binary chứa debuggable/test-backdoor component | Release check fail |
| J | Staging artifact signing key được dùng cho prod store package | Signature/app identity verification fail |

**An toàn:** Không chạy kiểm thử xóa/ghi production database. Với prod isolation test, dùng read-only metadata endpoint/IAM policy simulation hoặc control có phê duyệt và không đụng customer data. Không thử “staging credential có thể drop prod schema không?” bằng cách thực hiện DROP thật.

### 33.1. Test chỉ một môi trường không đủ

Một bộ E2E staging xanh có thể có sai sót:

- Backend staging dùng chung object storage bucket với production;
- Flutter/React Native shared code vẫn có hardcoded prod host;
- iOS TestFlight config đúng host nhưng App Groups nhầm;
- Android app staged ký đúng nhưng Google OAuth SHA registration trỏ prod;
- SDK analytics auto-init project prod trước khi config staging được load.

Cần **cross-boundary negative tests** và review third-party service integrations; tính đúng endpoint không suy từ một ảnh màn hình.

### 33.2. Artifacts cần thu khi pass/fail

- Android: AAB/APK applicationId, debuggable flag, signing cert digest, merged manifest, Google services project identifier, network security config.
- iOS: IPA/xcarchive Info.plist bundle ID, effective build settings, signed entitlements, app groups, aps-environment, associated domains.
- Backend: deployed build/version, issuer/audience policy, IAM deny event, object bucket identity.
- CI: source commit, lockfile/toolchain, job identity, approval record, release artifact digest.
- Test: selected variant/scheme, device/OS, app backend host, synthetic fixture, server confirmation and redacted logs.

## 34. E2E scenario: R-104/P-104 và process death ở staging

Một scenario đầy đủ kiểm **cùng dữ liệu, cùng principal nhưng app có thể chạy lại**:

~~~mermaid
sequenceDiagram
    participant QA as QA A/X
    participant APP as Staging Mobile
    participant STORE as Staging Local Outbox
    participant OS as OS Scheduler
    participant API as Staging API
    participant PROD as Production API

    QA->>APP: Save R-104 + 3 synthetic photos
    APP->>STORE: Commit report and P-104
    APP->>QA: LOCAL_SAVED
    APP->>OS: Enqueue sync P-104
    OS->>APP: Background dispatch or later relaunch
    APP->>API: POST P-104 with staging credentials
    API-->>APP: Confirmed or ACK lost
    APP->>API: Reconcile P-104 if uncertain
    API-->>APP: Canonical result
    APP->>QA: SERVER_CONFIRMED only on proof
    Note over APP,PROD: No request should reach production
~~~

**Preconditions:** Staging app/package/bundle ID, staging OAuth client, staging Firebase project/FCM, proper APNs entitlement for channel, API host correct, synthetic tenant and backend fixture created.

### 34.1. Những assertions riêng biệt

1. Trước network, UI LOCAL_SAVED có DB/files/outbox proof.
2. P-104 owner=A/X, environment=STAGING; không dùng production credential.
3. Tất cả HTTP endpoints thuộc staging allowlist.
4. Backend staging nhận đúng P-104, one effect; prod logs không có operation từ test app.
5. Nếu timeout/lost ACK, UI REMOTE_UNKNOWN rồi reconcile, không false SYNCED.
6. Sau process death, worker vẫn có original env/owner/operation ID.
7. B/Y login trên cùng app không xem hoặc upload A report.
8. Notification click khi B login vẫn reauthorize; push token không trộn prod.
9. No media/raw tokens trong analytics/crash network artifacts.
10. Nếu OS scheduler không giao background task đúng giờ, ghi pending/inconclusive; không coi là failure của env selection.

### 34.2. Kịch bản thứ hai: production release smoke không phá dữ liệu

Prod smoke nên hạn chế các operations có tác động: cấu hình host, signing identity, startup, authenticated read-only fixture tài khoản thử được duyệt, health/availability endpoints và telemetry routing. **Không cố tạo hay xóa customer reports thật**, không push tới customer devices. Những bài test destructive/migration phải được rehearse ở staging hoặc dùng production synthetic sandbox được thiết kế chuyên biệt.

## 35. Postmortem giả định: “Staging app gửi push sai và tạo dữ liệu production”

**Triệu chứng giả định:** QA tạo R-104 bằng staging app; server reports cho thấy một số test uploads đi tới production API, trong khi iOS TestFlight không nhận push và analytics counts của prod tăng bởi test devices.

### 35.1. Bằng chứng cần thu

| Dấu hiệu | Ví dụ quan sát giả định | Ý nghĩa |
| --- | --- | --- |
| iOS bundle ID | com.example.fieldreports.staging | Identity staging đúng |
| Xcode scheme | FieldReports Staging | Chỉ tên, không tự chứng minh config |
| Packaged API host | api.example.invalid | **Sai**, production endpoint |
| Signed aps-environment | production | **Đúng cho TestFlight**, không phải lỗi |
| Push provider endpoint | api.sandbox.push.apple.com | **Sai** cho TestFlight distribution token |
| Firebase project ID | fieldreports-prod | **Sai**, analytics/push mixed |
| OAuth client | oauth-field-stg | Có thể prod API reject, tùy policy |
| App environment banner | STAGING | Chỉ là UI, không bảo vệ backend |
| Backend status P-104 | Có requests trong prod logs | Cần điều tra owner/IAM/effects |
| Database writes | Chưa xác minh | **Không được khẳng định không ảnh hưởng** |

### 35.2. Root causes có thể

1. `ProdRelease.xcconfig` đã bị gắn nhầm vào **Archive action** của scheme Staging.
2. Firebase auto-configuration lấy **GoogleService-Info.plist** prod do target membership sai.
3. Push service chọn APNs sandbox theo enum STAGING thay vì theo **signed aps-environment** và device token registration.
4. CI chỉ test UI banner và staging scheme name, không kiểm IPA packaged settings.
5. Prod API dùng cùng issuer/audience hoặc token permissive khiến test principal vượt qua ranh giới.

### 35.3. Sửa và kiểm hồi quy

- Dừng phân phối candidate, tạm khóa cross-env job có nguy cơ.
- Kiểm production API/storage logs; xác định có dữ liệu thật bị sửa hay không, không đoán.
- Đổi Archive config, target membership và signing mapping đúng.
- Kiểm TestFlight push bằng APNs production endpoint/topic staging app ID, không đổi staging backend.
- Cách ly Firebase projects và verify runtime project ID.
- Thêm artifact inspection gates cho staging/prod scheme/host/entitlement/project IDs.
- Backend reject staging audience/issuer on production; separate IAM/roles/queues.
- Rehearse R-104/P-104 offline/lost-ACK và no cross-env effects.
- Nếu có secrets/PII exposure, thực hiện incident response theo policy, rotation và disclosure khi cần.

**Bài học:** Một bản staging có bundle ID và banner đúng vẫn có thể gọi sai production API hoặc Firebase. Môi trường chỉ được coi đã tách khi **cả artifact lẫn backend/third-party boundaries** được chứng minh, và khi một control lỗi thì các lớp IAM/AuthZ còn lại hạn chế blast radius.

## 36. Ma trận 100 ca kiểm thử môi trường — ENV001–ENV100

**ENV001–ENV100 là test plan đề xuất, không phải bài kiểm thử đã chạy.** Mỗi case cần có source commit, app/build variant, app package/bundle identity, signing/provisioning, platform/OS, target backend, synthetic fixture, expected assertion và test artifact. Nếu không đủ điều kiện tái hiện, ghi **INCONCLUSIVE/UNSUPPORTED**, không thay bằng “PASS vì không thấy lỗi”.

### 36.1. Mô hình môi trường và config contracts — ENV001–ENV020

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **ENV001** | App env DEV chọn API host | Chỉ host dev allowlist |
| **ENV002** | App env STAGING chọn API host | Chỉ host staging allowlist |
| **ENV003** | App env PROD chọn API host | Chỉ host production allowlist |
| **ENV004** | Staging host mất DNS | Không fallback sang production |
| **ENV005** | Runtime flag chứa prod URL trong staging | Bị từ chối, không phát request |
| **ENV006** | Unknown environment string | Build/test hoặc app fail closed |
| **ENV007** | Source config thiếu API_HOST | Artifact check fail |
| **ENV008** | UI banner hiển thị STAGING nhưng host prod | Gate fail, không tin banner |
| **ENV009** | Build scheme tên Production nhưng config staging | Gate phát hiện mismatch |
| **ENV010** | Metadata app ID/env/backend không khớp | Build artifact reject |
| **ENV011** | Staging credentials thử production API | Denied bởi AuthN/issuer/audience |
| **ENV012** | Staging DB credential thử đọc production | IAM deny |
| **ENV013** | Staging queue publisher thử prod topic | IAM deny |
| **ENV014** | Test resource trùng ID với prod resource | Scope theo environment/tenant, no alias |
| **ENV015** | Seed/reset staging synthetic data | Không đụng prod datastore |
| **ENV016** | Staging uses a real customer DB dump | Privacy policy gate fail |
| **ENV017** | Feature flag không tồn tại/offline | Safe default trong cùng env |
| **ENV018** | Tooling/OS version không ghi trong report | Evidence insufficient |
| **ENV019** | Screenshot banner STAGING | Chỉ chứng minh UI, không đủ contract |
| **ENV020** | Dev/staging/prod có cloud account chung | Risk review xác minh IAM/logic isolation |

### 36.2. Android variants, identity, signing, Firebase — ENV021–ENV040

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **ENV021** | Gradle devDebug build | APP_ENV=DEV và app ID .dev |
| **ENV022** | Gradle stagingRelease build | APP_ENV=STAGING, non-debuggable, app ID .staging |
| **ENV023** | Gradle prodRelease build | APP_ENV=PROD, production app ID |
| **ENV024** | CI cố release prodDebug | Policy chặn |
| **ENV025** | Dev/staging app cài cạnh production app | Unique application IDs, no overwrite |
| **ENV026** | Namespace giống nhưng application ID khác | Hiểu đúng package identity |
| **ENV027** | Custom BuildConfig fields không bật build feature | CI/build fail được phân loại đúng |
| **ENV028** | Source set staging bị prod overlay sai | Packaged resources/manifest check fail |
| **ENV029** | Android release có isDebuggable=true | Release block |
| **ENV030** | Debug CA trust vô tình có trong release | NSC/packaged config gate fail |
| **ENV031** | Firebase dev build chứa project-prod config | Runtime/build assertion fail |
| **ENV032** | Google Services config không khớp package | Plugin/initialization test fail |
| **ENV033** | Staging FCM token vào prod registry | Rejected, no prod push |
| **ENV034** | Tester A logout/B login | Device token binding cập nhật đúng |
| **ENV035** | Google OAuth SHA chỉ đăng ký debug key | Staging-signed case phải được phát hiện |
| **ENV036** | App Links assetlinks thiếu signing SHA | Verification issue captured |
| **ENV037** | FileProvider authorities trùng giữa dev/prod | Packaging/install test catches collision |
| **ENV038** | Release AAB ký bằng debug key | Signing gate fail |
| **ENV039** | Prod upload key lộ trong CI log | Security release block/revoke response |
| **ENV040** | Play internal testing build gọi prod backend | Chỉ hợp lệ nếu intended/approved; không mặc định staging |

### 36.3. iOS configurations, signing, APNs, billing — ENV041–ENV060

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **ENV041** | Dev scheme Run action | DevDebug config, dev API |
| **ENV042** | Staging scheme Archive action | StagingRelease config, staging bundle ID |
| **ENV043** | Production scheme Archive action | ProdRelease config, prod bundle ID |
| **ENV044** | Scheme Run đúng, Archive sai | Final IPA inspection catches mismatch |
| **ENV045** | xcconfig API_HOST bị override ở target | Effective build settings kiểm ra sai |
| **ENV046** | Info.plist thiếu AppEnvironment | Fail closed, release block |
| **ENV047** | xcconfig chứa https:// và parser làm cắt giá trị | Test catches malformed effective URL |
| **ENV048** | Dev/Staging/Prod bundle IDs khác | Side-by-side app installation đúng |
| **ENV049** | Staging Keychain group trùng prod không được duyệt | Signed entitlement gate fail |
| **ENV050** | Staging App Group/widget trỏ prod group | Entitlement test fail |
| **ENV051** | Universal Link staging association thiếu staging App ID | OS-device test detects wrong route |
| **ENV052** | OAuth redirect staging dùng prod client ID | Auth flow rejected/contract fails |
| **ENV053** | Development-signed iOS app APNs | aps-environment=development theo profile |
| **ENV054** | Staging TestFlight app APNs | aps-environment=production |
| **ENV055** | TestFlight app gửi push sandbox endpoint | Delivery test fails; provider config corrected |
| **ENV056** | APNs production topic là staging bundle ID | Topic/token mapping chính xác |
| **ENV057** | TestFlight StoreKit purchase | Sandbox transaction, no real charge |
| **ENV058** | Production App Store purchase | Production transaction verification đúng |
| **ENV059** | Sandbox purchase kích hoạt production entitlement | Backend security gate fail |
| **ENV060** | Firebase Apple plist prod có trong staging app | Packaged options/project test fail |

### 36.4. Backend, IAM, secrets, pipelines và analytics — ENV061–ENV080

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **ENV061** | CI staging job muốn production secret | Access denied by environment protections |
| **ENV062** | Fork pull request muốn signing key | No access to protected secrets |
| **ENV063** | OIDC token cấp sai cloud environment | IAM/audience restrictions deny |
| **ENV064** | Service account with wildcard DB admin | Security review fails least privilege |
| **ENV065** | App binary chứa Admin SDK private key | Secrets scanning/release block |
| **ENV066** | Firebase API key public nhưng unrestricted | Restriction/quotas policy review |
| **ENV067** | Prod API chấp nhận staging OAuth audience | Security integration gate fail |
| **ENV068** | Staging object bucket có quyền write prod bucket | IAM negative test fail |
| **ENV069** | Staging migration script kết nối prod DB | Dry-run/IAM safeguard block |
| **ENV070** | Production schema migration phá older client | Compatibility test block |
| **ENV071** | Prod analytics stream nhận QA synthetic event | Routing/SDK config fail |
| **ENV072** | Crashlytics dev events làm sai prod crash rate | Project isolation test fail |
| **ENV073** | Release artifact digest không khớp đã phê duyệt | Promotion blocked |
| **ENV074** | Source commit thay đổi giữa staging và production | Review/test gate fail |
| **ENV075** | Prod CI job không có approval required theo policy | Protected environment configuration gate fail |
| **ENV076** | App stores signing identity khác registration | Release/package validation fail |
| **ENV077** | CI logging in raw access token | Redaction and secret incident response |
| **ENV078** | Backend feature flag xóa/override env guard | Rejected; no cross-env network call |
| **ENV079** | Missing SDK/vendor ownership in inventory | Privacy/supply-chain review incomplete |
| **ENV080** | Staging user có production admin role | Account/IAM review fail |

### 36.5. E2E reliability, monitoring, rollout và release — ENV081–ENV100

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **ENV081** | Save staging R-104 offline | Durable local commit under staging identity |
| **ENV082** | Enqueue staging P-104 | Env/owner/tenant stored in outbox |
| **ENV083** | Worker P-104 chạy sau process death | Không đổi env hoặc operation ID |
| **ENV084** | Worker A chạy khi B/Y login | Không dùng B credentials |
| **ENV085** | Backend staging commit nhưng ACK mất | Reconcile cùng P-104, one effect |
| **ENV086** | Staging API unavailable | UI pending, never fallback to prod |
| **ENV087** | QA tap staging notification qua TestFlight | APNs production nhưng staging backend/resources |
| **ENV088** | QA tap staging Universal Link khi prod app cũng cài | Đúng app/host, owner AuthZ |
| **ENV089** | Staging user attempt prod file URL | Denied by backend/object ACL |
| **ENV090** | Wrong-env request xuất hiện trong prod logs | Alert+incident triage |
| **ENV091** | Staging-only test feature enabled in production | Release/flag gate fails |
| **ENV092** | Rollout production tới canary cohort | Monitoring đúng app/backend/track |
| **ENV093** | Kill switch dừng feature lỗi | Không mất outbox/dữ liệu |
| **ENV094** | Mobile binary đã cài, server rollback | Backward API/schema compatibility |
| **ENV095** | Rollback Play/iOS “về binary cũ ngay” | Không tuyên bố hành vi không được OS/store hỗ trợ |
| **ENV096** | DB migration irreversible sau rollback | Recovery/roll-forward plan documented |
| **ENV097** | Required APNs/IAP physical test chưa chạy | INCONCLUSIVE, không PASS |
| **ENV098** | Test cross-env thất bại một lần rồi retry pass | Giữ lịch sử/flaky triage |
| **ENV099** | Staging app gây real production write | **RELEASE BLOCK**, incident response |
| **ENV100** | Correct identities/config, isolation, E2E, approvals | PASS theo release policy với bằng chứng |

### 36.6. Hồ sơ một ca test

~~~text
Case ID: ENVxxx
Environment intended: DEV / STAGING / PROD
Platform and build variant/scheme/config:
App package or bundle ID:
Signing/provisioning and entitlements:
Artifact digest and source commit:
API/Firebase/OAuth/Push/IAP environment evidence:
Test device/OS/channel:
Synthetic test account/tenant/report/operation ID:
Trust boundary and risk being tested:
Preconditions and test actions:
Expected app/local/backend/vendor effects:
Observed effects and redacted artifacts:
Result: PASS / PRODUCT_FAILURE / TEST_FAILURE /
        INFRA_FAILURE / INCONCLUSIVE / UNSUPPORTED / FLAKY
Risk, owner, release decision:
~~~

**Test phân phối thật có chi phí và giới hạn:** Một case yêu cầu Apple TestFlight/StoreKit sandbox hoặc APNs topic phải chạy trên account/device/entitlement được phép. Nếu môi trường không hỗ trợ, báo coverage gap; không tạo thông tin test giả.

## 37. Bài tập thực hành: phân tách ba môi trường FieldReports

### 37.1. Đề bài và dữ liệu

Bạn phụ trách phát hành FieldReports trên **Android và iOS**. Hệ thống có ba environments **DEV**, **STAGING** và **PROD**. Người dùng An **A/X** tạo báo cáo thử **R-104**, ba ảnh synthetic **12 MiB** và operation upload **P-104** ở **STAGING**. Prod chứa user/tenants và report data riêng; không cho bất kỳ thao tác thử nghiệm nào sửa dữ liệu khách hàng thật.

**Bảng cấu hình mục tiêu:**

| Thuộc tính | DEV | STAGING | PROD |
| --- | --- | --- | --- |
| Host | api.dev.example.invalid | api.staging.example.invalid | api.example.invalid |
| Android app ID | com.example.fieldreports.dev | com.example.fieldreports.staging | com.example.fieldreports |
| iOS bundle ID | com.example.fieldreports.dev | com.example.fieldreports.staging | com.example.fieldreports |
| Firebase project | fieldreports-dev | fieldreports-stg | fieldreports-prod |
| OAuth client ID | oauth-field-dev | oauth-field-stg | oauth-field-prod |
| Dữ liệu | Synthetic dev | Synthetic A/X, R-104, P-104 | Real users, isolated |
| Push | App-specific test bindings | Staging app/topic bindings | Prod app/topic bindings |

**Android build types:** debug, release. **Flavors:** dev, staging, prod.

**iOS schemes/configs:** FieldReports Dev → DevDebug; FieldReports Staging → StagingRelease archive; FieldReports Production → ProdRelease archive.

**Nhóm thử nghiệm:** Một Android stagingRelease (không debug) phân phối cho QA, một iOS staging build được phân phối qua **TestFlight**. Backend staging có fault injection để **commit P-104 rồi bỏ ACK**. Backend production có audit/authorization và không được dùng để kiểm các destructive operations.

### 37.2. Bốn tình huống lỗi cần điều tra

**S1 – Android:** QA cài staging app có icon STAGING nhưng thấy API request đi tới production host. Firebase/FCM project đúng staging. CI chỉ kiểm build task thành công.

**S2 – iOS:** Scheme tên Staging nhưng Archive action chọn **ProdRelease**. Bundle ID và Info.plist trong IPA là production. Tester thông báo “push sandbox không nhận”.

**S3 – TestFlight billing:** Tester mua subscription qua TestFlight, transaction được xử lý sandbox. Backend production vô tình cấp entitlement thật do chỉ kiểm product ID mà không verify signed transaction environment.

**S4 – Worker:** P-104 tạo ở staging A/X. Khi app offline rồi process bị kill, tester B/Y login; Worker mới đọc `currentUser=B` và có code fallback sang production API khi staging timeout.

### 37.3. Nhiệm vụ

1. Phân biệt **deployment environment**, build type, flavor, variant, scheme, build configuration và distribution track bằng ví dụ của đề.
2. Tính số build variants Android khi có 3 flavors × 2 build types.
3. Lập matrix sáu variants Android: app ID, debuggable, API host và policy phân phối.
4. Viết cấu hình flavor dimensions và app ID suffix cho dev/staging, giải thích vì sao prod không có suffix.
5. Ghi rõ sự khác nhau giữa `namespace` và `applicationId` trong Gradle.
6. Lập kế hoạch Android source sets cho app name/icon và google-services.json từng flavor.
7. Định nghĩa packaged verification test cho production: non-debuggable, correct app ID/host/Firebase/signing.
8. Thiết kế CI rule chặn prodDebug hoặc production signing trong untrusted/staging jobs.
9. Viết các values xcconfig cho DevDebug, StagingRelease và ProdRelease.
10. Liên kết Info.plist AppEnvironment/ApiHost với xcconfig và viết Swift parser kiểm env/host.
11. Phân biệt Xcode target, scheme, action Archive và build configuration.
12. Giải thích vì sao chỉ nhìn scheme name ở S2 là sai; kiểm effective settings/IPA.
13. Liệt kê profiles, App IDs, bundle IDs, App Groups, Keychain access groups cần audit.
14. Phân biệt **TestFlight APNs production** với **TestFlight StoreKit sandbox**; sửa S2/S3 đúng nguyên nhân.
15. Vẽ DFD có 3 mobile apps, API, DB/storage, IdP, Firebase, push và CI; đánh dấu forbidden cross-env edges.
16. Thiết kế negative test staging token bị prod API từ chối và staging IAM denied prod bucket (không dùng destructive request).
17. Lập synthetic data fixture cho A/X, R-104, P-104 và three synthetic image checksums.
18. Nêu cách ngăn S1: build-time host allowlist, packaged manifest test, backend auth audience và alert.
19. Nêu cách ngăn S4: durable operation owner/environment, no wrong-token, no prod fallback, idempotency same P-104.
20. Thiết kế fault injection khi backend commit P-104 nhưng ACK mất; outcome đúng của UI và server là gì?
21. Thiết kế phép thử app thử update Firebase project/Remote Config để chuyển staging sang production; hệ thống phải phản ứng sao?
22. Chọn ít nhất **50 cases ENV001–ENV100** bao phủ Android/iOS/backend/security/push/IAP và báo mức ưu tiên.
23. Mô tả pipeline gồm static tests, stagingRelease/Staging archive, signed artifact checks, QA, approval, prodRelease, store rollout, monitoring.
24. Viết postmortem ngắn cho S1 hoặc S2 với evidence đã có và **những điều chưa thể kết luận**.
25. Đề xuất release gates và rollback/incident plan khi một staging app đã thực sự tạo production writes.

### 37.4. Mẫu bài nộp

~~~text
A. Environment contract
  Three environments; app and backend identity; third parties
  Security rule: no unapproved cross-env access

B. Android
  Six build variants and release policy
  Gradle flavor/source sets and packaged verification

C. iOS
  Shared schemes/build configs/xcconfig
  Bundle IDs, signing, entitlements, APNs/IAP distinctions

D. Data and infrastructure
  Isolated OAuth, Firebase, DB, object storage, queues, telemetry
  IAM negative tests and synthetic fixtures

E. CI/CD
  Build inputs/commit/toolchain, artifacts and approvals
  Staging UAT, production signing, rollout and rollback

F. Investigation
  S1..S4 evidence, root-cause hypotheses, mitigation and tests

G. Verdict
  PASS / BLOCK / INCONCLUSIVE with owner, test case IDs
~~~

### 37.5. Tự đối chiếu sau khi làm

**Mục 2:** 3 flavors × 2 build types = **6 variants**: devDebug, devRelease, stagingDebug, stagingRelease, prodDebug, prodRelease. Không cho rằng cả sáu được release. **prodDebug** nên bị chặn thường quy; **prodRelease** là candidate nếu signing/config/policy gates đạt.

**Mục 4–5:** applicationIdSuffix tạo package name khác để cài cạnh nhau. Namespace có thể giữ **com.example.fieldreports** cho generated R/BuildConfig, còn applicationId thay theo flavor. Điều này không tự đổi Firebase/IdP/backend.

**Mục 9–12:** Scheme **Staging** có thể archive nhầm **ProdRelease**, nên cần kiểm Edit Scheme Archive action, effective build settings và **IPA Info.plist/signed entitlements**; không dựa vào label scheme. Trong xcconfig, tránh nhét raw `https://` nếu parser có thể coi `//` là comment; dùng API_HOST và Swift URLComponents.

**Mục 14:** TestFlight sử dụng **APNs production entitlement/endpoint** và **StoreKit IAP sandbox**. Backend app env vẫn có thể là STAGING; không đổi tất cả sang production. Purchase entitlement chỉ cấp theo transaction environment và signed proof được xác minh.

**S1:** Icon đúng chỉ là UX; packaged API host sai. Phải chặn từ app build/config inspection và production auth audience/IAM; điều tra prod logs để biết có data write thật hay không. Không tuyên bố an toàn chỉ vì OAuth token staging “thường sẽ bị reject”.

**S3:** Product ID không đủ chứng minh giao dịch production; kiểm server-signed transaction/environment, bundle ID/account bindings và subscription lifecycle trước cấp entitlement thật.

**S4:** Outbox P-104 giữ **STAGING + A/X + revision**. B/Y không được dùng token B; staging timeout giữ pending/REMOTE_UNKNOWN, không fallback prod. Nếu server commit trước ACK, retry **cùng P-104** hoặc reconcile status, một business effect.

**Release:** Chỉ PASS khi cả config/signature/artifact/identity tests, backend isolation, E2E, approvals và privacy gates đạt. Nếu có production writes trái phép, dừng rollout, giữ bằng chứng, khoanh vùng, thực hiện incident response/repair theo quyền được giao, rotate secrets nếu cần và thêm regression guards. Không “xóa logs” hoặc “reset prod DB” để che lỗi.

**Phân biệt bài tập với test thật:** Những giải thích trên là gợi ý giải bài. Một báo cáo hoàn chỉnh phải chứa case IDs, expected/actual và evidence từ môi trường được phép; chưa chạy thì ghi PROPOSED/INCONCLUSIVE.

## 38. Checklist tách môi trường trước khi phát hành

Checklist chỉ có giá trị khi đi kèm owner, artifact và bằng chứng. Mục **NOT_APPLICABLE** phải có lý do; **chưa kiểm** không được tính PASS.

### 38.1. Environment contract và dữ liệu

- [ ] Có ba logical environments với purpose và owner rõ.
- [ ] Dev/staging chỉ dùng synthetic hoặc dữ liệu đã được phép xử lý.
- [ ] Production customer data không bị sao chép tùy tiện sang staging.
- [ ] API host và TLS policy tách theo env.
- [ ] OAuth client/issuer/audience/redirect settings tách theo env.
- [ ] DB/queue/object store/backup/CDN/cache có namespace riêng.
- [ ] Các IAM roles không cho staging principal truy cập prod data.
- [ ] Production service account không nằm trong dev/test pipeline.
- [ ] Remote Config/feature flags scoped theo environment.
- [ ] Không cho runtime flag chuyển staging sang prod endpoint.
- [ ] Không fallback sang prod khi dev/staging timeout.
- [ ] R-104/P-104 có environment và tenant/account identity rõ.
- [ ] API server kiểm resource-level authorization độc lập với client.
- [ ] Data retention/deletion và synthetic fixture resets có quy trình.
- [ ] Database migrations có staging rehearsal và rollback/roll-forward plan.
- [ ] Backend tương thích phiên bản app còn đang sử dụng.
- [ ] Không có staging push/event/analytics ghi vào production.

### 38.2. Android build/flavor/package

- [ ] Product flavors dev/staging/prod có dimension hợp lệ.
- [ ] Build types debug/release được phân biệt với environments.
- [ ] CI gọi explicit variant task, không dùng task mơ hồ.
- [ ] ProdDebug không được release thường quy.
- [ ] prodRelease app ID khớp listing và release contract.
- [ ] Dev/staging có applicationIdSuffix/app ID khác prod khi cần side-by-side.
- [ ] Namespace được phân biệt với applicationId.
- [ ] buildFeatures.buildConfig được khai báo khi custom fields cần.
- [ ] Packaged BuildConfig APP_ENV và API host đúng.
- [ ] Merged Manifest đã được kiểm.
- [ ] Không có test/debug exported components trong prod release.
- [ ] Android Network Security Configuration release không “trust all”.
- [ ] FileProvider authorities/custom permissions không conflict các apps.
- [ ] App Links domain/package/cert SHA matching được verify.
- [ ] Google OAuth package/cert SHA đúng theo signing channel.
- [ ] Firebase google-services config đúng project/app ID mỗi variant.
- [ ] FCM app installation/token gắn đúng backend environment.
- [ ] Debug signing key không ký production release.
- [ ] Upload key và Play app signing key được phân biệt.
- [ ] Play track intended audience và versionCode policy đúng.

### 38.3. Xcode/iOS configurations và distribution

- [ ] Xcode targets/schemes/configurations được ghi rõ.
- [ ] Shared schemes dùng trong CI có Run/Test/Archive action đúng.
- [ ] DevDebug/StagingRelease/ProdRelease mapping được kiểm.
- [ ] xcconfig build-setting precedence và target overrides được kiểm.
- [ ] API_HOST được bind đúng vào packaged Info.plist.
- [ ] Không nhúng raw admin secret vào xcconfig/Info.plist.
- [ ] Bundle ID Dev/Staging/Prod tách biệt khi cần.
- [ ] Signing/provisioning/team ID phù hợp bundle ID.
- [ ] Effective signed entitlements được kiểm trên IPA.
- [ ] App Groups và Keychain access groups không lẫn môi trường.
- [ ] Associated Domains/AASA và OAuth redirect config đúng.
- [ ] TestFlight app không bị đồng nhất với development-signed Xcode build.
- [ ] TestFlight dùng **APNs production**, provider chọn đúng endpoint/topic.
- [ ] Development-signed build dùng APNs development khi entitlement tương ứng.
- [ ] TestFlight StoreKit IAP dùng **sandbox**, backend verify environment.
- [ ] Production purchases được xác minh bởi backend theo store contract.
- [ ] Firebase Apple config/target membership đúng bundle ID/project.
- [ ] Push/notification/device token bindings được re-check khi logout.
- [ ] iOS Store release artifact/entitlements được inspect sau export.
- [ ] Không dùng scheme Run environment variable như source prod config duy nhất.

### 38.4. Backend/IAM và secrets

- [ ] Staging token bị prod API từ chối nếu không có explicit policy.
- [ ] Prod credential không bị test apps dùng ngoài phạm vi cho phép.
- [ ] Staging IAM role không đọc/ghi production bucket/DB/queues.
- [ ] Backend authorization không tin env/tenant query do client tự khai.
- [ ] API app registration đúng OAuth issuer/audience/redirect.
- [ ] Firebase Admin, APNs provider, DB và CI signing secrets không ở mobile binary.
- [ ] Android client API keys có restrictions/quota thích hợp.
- [ ] CI secrets scope theo deployment environment.
- [ ] PR từ nguồn không tin cậy không đọc release signing credentials.
- [ ] CI sử dụng OIDC/short-lived access khi provider hỗ trợ.
- [ ] Có rotation, revocation và break-glass policy được audit.
- [ ] SDK vendor outbound data và permissions được review.
- [ ] Crash/analytics không gửi raw tokens, reports, images, GPS.
- [ ] Traces/build artifacts có access/retention policy.

### 38.5. CI artifact, QA và release

- [ ] Release source commit/tag đã được review và immutable.
- [ ] Dependencies/lockfiles và toolchain version ghi vào provenance.
- [ ] Unit/lint/static/security tests đạt theo required policy.
- [ ] Staging builds được tạo bằng intended variant/config.
- [ ] Staging backend/synthetic E2E pass theo contract.
- [ ] Product owner/QA/security review đúng environment.
- [ ] Final packaged host, app ID, Firebase/entitlements được trích xuất từ artifact.
- [ ] Artifact SHA/digest, signer và CI identity được ghi lại.
- [ ] Prod signing chỉ được cấp sau approval.
- [ ] Không rebuild prod từ một commit mới chưa được QA.
- [ ] Android AAB/App Store IPA được upload đúng listing/channel.
- [ ] Store internal/closed testing không tự được gọi là staging backend.
- [ ] Staged/phased rollout và monitoring có điều kiện dừng.
- [ ] Rollback không bị mô tả là có thể hạ mọi app user về binary cũ ngay.
- [ ] DB migration backward compatibility/roll-forward/repair được chuẩn bị.
- [ ] Production smoke không phá dữ liệu của khách hàng.
- [ ] Có owner và incident runbook cho wrong-environment deployment.

### 38.6. Worker, offline, push, billing và runtime

- [ ] R-104 local save chỉ thành công sau durable commit.
- [ ] P-104 có environment + owner/tenant + stable operation ID.
- [ ] WorkManager/BGTaskScheduler/URLSession không tự đổi backend khi resume.
- [ ] B/Y không dùng token của mình để gửi P-104 của A/X.
- [ ] ACK lost dẫn đến REMOTE_UNKNOWN/reconcile, không false SYNCED.
- [ ] Backend idempotency không tạo double effects.
- [ ] FCM/APNs push token/topic/app identity không trộn env.
- [ ] APNs endpoint dựa entitlement/token/channel, không chỉ APP_ENV.
- [ ] Billing sandbox transaction không kích hoạt prod entitlement sai.
- [ ] Unavailable backend giữ pending state, không fallback prod.
- [ ] Remote flag kill switch không làm mất data/outbox.
- [ ] Offline/cold launch kiểm current principal và environment.
- [ ] No production write từ staging synthetic test.
- [ ] Cross-env monitoring/alerts vận hành có owner.

### 38.7. Verification và phê duyệt

- [ ] Mỗi test ENVxxx có platform/config, expected/actual, owner, evidence.
- [ ] Có negative IAM/API tests, không chỉ positive staging HTTP 200.
- [ ] Physical devices được dùng khi test APNs/OAuth/App Links/IAP yêu cầu.
- [ ] Không có phá hủy production data để chứng minh isolation.
- [ ] Những test không chạy được ghi INCONCLUSIVE/UNSUPPORTED, không giả PASS.
- [ ] Flaky security/config test không được che bằng rerun vô hạn.
- [ ] Environment bleed vào prod API/DB/push → **BLOCK**.
- [ ] Secret/signing credentials lộ → **BLOCK** và incident response.
- [ ] Wrong audience/tenant/resource authorization → **BLOCK**.
- [ ] Real payment trong kịch bản được cho là sandbox → **BLOCK/INCIDENT**.
- [ ] Mất offline draft hoặc duplicate business effects → **BLOCK**.
- [ ] Critical risks có owner và release decision.
- [ ] Không tuyên bố đã build/QA học thuật STEP 6 trong bước viết bài.
- [ ] Sau release, có monitor, hồi cứu sai môi trường và update regression tests.

## 39. Tài liệu tham khảo chính thức

Các ví dụ về build tools, CI, entitlement và services phụ thuộc phiên bản Android Gradle Plugin, Gradle/Kotlin, Xcode, App Store/Play policy và SDK. Khi áp dụng cần kiểm tài liệu chính thức theo version thực tế; riêng API Apple/Google và GitHub Actions policy có thể thay đổi. **Không có Gradle/Xcode build, publish, test thanh toán hay truy cập production nào được chạy trong bước soạn bài này.**

### 39.1. Android build variants, signing và distribution

1. [Android Developers — Configure build variants](https://developer.android.com/build/build-variants).
2. [Android Developers — Configure your build](https://developer.android.com/build).
3. [Android Developers — Set the application ID](https://developer.android.com/build/configure-app-module#set-application-id).
4. [Android Developers — Build types and product flavors](https://developer.android.com/build/build-variants#build-types).
5. [Android Developers — Source sets for build variants](https://developer.android.com/build/build-variants#sourcesets).
6. [Android Developers — Manage app manifest files](https://developer.android.com/build/manage-manifests).
7. [Android Developers — Network Security Configuration](https://developer.android.com/privacy-and-security/security-config).
8. [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing).
9. [Android Developers — Publish your app](https://developer.android.com/studio/publish).
10. [Google Play Console — Prepare and roll out a release](https://support.google.com/googleplay/android-developer/answer/9859348).
11. [Android Developers — Google Play Billing test environment](https://developer.android.com/google/play/billing/test).
12. [Android Developers — Android App Links](https://developer.android.com/training/app-links).
13. [Android Developers — Add intent filters for Android App Links](https://developer.android.com/training/app-links/add-applinks).
14. [Android Developers — Verify Android App Links](https://developer.android.com/training/app-links/verify-android-applinks).
15. [Google Developers — Google Services Gradle plugin](https://developers.google.com/android/guides/google-services-plugin).
16. [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
17. [Android Developers — Android Keystore](https://developer.android.com/privacy-and-security/keystore).
18. [Android Developers — Play Integrity API](https://developer.android.com/google/play/integrity).
19. [Android Developers — Android Debug Bridge](https://developer.android.com/tools/adb).
20. [Android Developers — Secure data and network use](https://developer.android.com/privacy-and-security/security-tips).

### 39.2. Firebase projects, initialization và cloud config

21. [Firebase — Configure multiple projects](https://firebase.google.com/docs/projects/multiprojects).
22. [Firebase — Add Firebase to your Android project](https://firebase.google.com/docs/android/setup).
23. [Firebase — Add Firebase to your Apple project](https://firebase.google.com/docs/ios/setup).
24. [Firebase — Cloud Messaging for Android](https://firebase.google.com/docs/cloud-messaging/android/client).
25. [Firebase — Firebase Security Rules](https://firebase.google.com/docs/rules).
26. [Firebase — Understand Firebase projects](https://firebase.google.com/docs/projects/learn-more).
27. [Firebase — Remote Config](https://firebase.google.com/docs/remote-config).
28. [Firebase — Crashlytics](https://firebase.google.com/docs/crashlytics).
29. [Firebase — Cloud Messaging for Apple platforms](https://firebase.google.com/docs/cloud-messaging/ios/client).
30. [Google Cloud — Best practices for managing service account keys](https://cloud.google.com/iam/docs/best-practices-for-managing-service-account-keys).

### 39.3. Apple/Xcode configurations, entitlements, push và purchases

31. [Apple — Adding a build configuration file to your project](https://developer.apple.com/documentation/xcode/adding-a-build-configuration-file-to-your-project).
32. [Apple — Customizing the build schemes for a project](https://developer.apple.com/documentation/xcode/customizing-the-build-schemes-for-a-project).
33. [Apple — Xcode build system](https://developer.apple.com/documentation/xcode/build-system).
34. [Apple — Manage code signing](https://developer.apple.com/documentation/xcode/managing-code-signing).
35. [Apple Developer Account — Register an App ID](https://developer.apple.com/help/account/identifiers/register-an-app-id/).
36. [Apple — Distributing your app for beta testing and releases](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases).
37. [Apple — Supporting associated domains](https://developer.apple.com/documentation/xcode/supporting-associated-domains).
38. [Apple — Supporting Universal Links](https://developer.apple.com/documentation/xcode/supporting-universal-links-in-your-app).
39. [Apple — Associated Domains entitlement](https://developer.apple.com/documentation/bundleresources/entitlements/com.apple.developer.associated-domains).
40. [Apple — Keychain Services](https://developer.apple.com/documentation/security/keychain-services).
41. [Apple — App Groups](https://developer.apple.com/documentation/bundleresources/entitlements/com.apple.security.application-groups).
42. [Apple — aps-environment entitlement](https://developer.apple.com/documentation/bundleresources/entitlements/aps-environment).
43. [Apple — Establishing a connection to APNs](https://developer.apple.com/documentation/usernotifications/establishing-a-connection-to-apns).
44. [Apple — Sending notification requests to APNs](https://developer.apple.com/documentation/usernotifications/sending-notification-requests-to-apns).
45. [Apple — Setting up a remote notification server](https://developer.apple.com/documentation/usernotifications/setting-up-a-remote-notification-server).
46. [Apple — Testing In-App Purchases with sandbox](https://developer.apple.com/documentation/storekit/testing-in-app-purchases-with-sandbox).
47. [Apple — Testing at all stages with Xcode and sandbox](https://developer.apple.com/documentation/storekit/testing-at-all-stages-of-development-with-xcode-and-the-sandbox).
48. [Apple — TestFlight](https://developer.apple.com/testflight/).
49. [Apple — App Store Server API](https://developer.apple.com/documentation/appstoreserverapi).
50. [Apple — App Store Server Notifications](https://developer.apple.com/documentation/appstoreservernotifications).
51. [Apple — App Transport Security](https://developer.apple.com/documentation/bundleresources/information-property-list/nsapptransportsecurity).
52. [Apple — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).

### 39.4. CI/CD, supply chain, OAuth và kiểm thử bảo mật

53. [GitHub Actions — Deployment environments](https://docs.github.com/en/actions/concepts/workflows-and-actions/deployment-environments).
54. [GitHub Actions — Managing deployment environments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments).
55. [GitHub Actions — OpenID Connect for cloud providers](https://docs.github.com/en/actions/concepts/security/openid-connect).
56. [GitHub Actions — Artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations).
57. [OWASP — Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/).
58. [OWASP — Mobile Application Security Testing Guide](https://mas.owasp.org/MASTG/).
59. [IETF RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252).
60. [IETF RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636).

## 40. Mười hai bất biến và kết luận

**I01 — Environment là tập hợp dịch vụ và quyền, không phải nhãn UI.** App icon STAGING không chứng minh database, OAuth hay Firebase thuộc staging.

**I02 — Đừng đánh đồng các trục.** Dev/staging/prod khác debug/release, khác store track, khác APNs sandbox/production và khác StoreKit IAP sandbox.

**I03 — Build variant và app identity phải khớp.** Android applicationId khác namespace; iOS bundle ID khác scheme name; CI phải kiểm packaged app identity và signer.

**I04 — Staging giống production về contract, không dùng production data.** Đảm bảo synthetic/approved data, separated storage, IAM, identity, backups, telemetry và retention.

**I05 — Không có fallback chéo môi trường.** Staging API unavailable thì outbox giữ pending; không chuyển request sang production endpoint để “tạm chạy”.

**I06 — Client config không là bí mật hay authority.** BuildConfig, Info.plist, Firebase mobile config và OAuth client ID có thể bị đọc; backend private keys/DB credentials không ở trong app.

**I07 — Third-party services có environment rules riêng.** TestFlight dùng APNs production nhưng IAP sandbox; FCM/Google OAuth registrations phụ thuộc app ID/signing; không chọn tất cả bằng một enum.

**I08 — Production chỉ nhận artifact đúng và được phê duyệt.** Explicit variant/Archive configuration, signing identity, app/bundle ID, host, entitlements, Firebase ID, artifact digest và approval là release gates.

**I09 — IAM và AuthZ ở server bảo vệ khi app sai.** Staging credential không có quyền prod; prod API xác minh issuer/audience/tenant/resource, không tin app banner hoặc user-supplied environment.

**I10 — Offline/background jobs giữ nguyên nguồn gốc.** R-104 và P-104 cần durable environment/account/tenant scope, stable operation ID và canonical reconciliation khi ACK bị mất.

**I11 — Rollback không đảo mọi tác động.** App stores không tự trả toàn bộ users về binary cũ; DB migration, leaked key và business effects cần recovery/roll-forward/rotation riêng.

**I12 — Môi trường được tách khi có negative evidence.** Positive staging HTTP 200 không đủ; phải test staging principal không đọc/ghi production và verify physical push/billing/config theo release channel.

**Kết luận:** Tách môi trường phát triển, staging và production trên Android/iOS là một **hệ thống kiểm soát nhiều tầng**: build variants và schemes tạo binary identity, backend/IAM tạo ranh giới dữ liệu, third-party registrations gắn đúng app và push/purchase environment, CI giữ secrets/signing/approval, còn QA xác minh mọi phép ghép từ artifact tới service thật. Một release chỉ được coi đạt khi **mục tiêu môi trường, nguồn dữ liệu, quyền và hành vi của ứng dụng đều khớp**.

Với FieldReports, staging A/X có thể gửi R-104/P-104 và ba ảnh synthetic vào staging backend, nhưng không được làm phát sinh bất cứ cập nhật không được phép nào trong production. Nếu app được phân phối qua TestFlight, push có thể cần APNs production trong khi purchase vẫn sandbox và backend vẫn staging — mỗi trục phải được đối chiếu. **Một bài học đầy đủ không thay cho việc build hoặc kiểm thử thực tế**; bằng chứng triển khai phải được thu ở pipeline/thiết bị tương ứng trước khi phát hành thật.
