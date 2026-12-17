# So sánh chi phí đào tạo, tuyển dụng, kiểm thử và vận hành dài hạn

## 1. So sánh tổng chi phí sở hữu, không chỉ chi phí viết phiên bản đầu

Chọn công nghệ đa nền tảng thường được kỳ vọng giúp giảm chi phí vì chỉ cần một codebase cho Android và iOS. Tuy nhiên, một ứng dụng mobile vẫn phải tích hợp API hệ điều hành, chạy trên nhiều thiết bị, kiểm thử các luồng native, ký và phát hành hai loại artifact, nâng cấp SDK và xử lý sự cố sau phát hành. Chi phí có thể chuyển từ việc viết hai lần sang đào tạo đội ngũ, duy trì plugin, quản lý bridge, xây CI hoặc điều tra lỗi riêng từng platform.

Bài **“So sánh chi phí đào tạo, tuyển dụng, kiểm thử và vận hành dài hạn”** thuộc chương **“Giải pháp đa nền tảng”** của module **MOBILE_APPLICATION_DEVELOPMENT**. Module tập trung thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, bao gồm SDK native, lifecycle, permission, offline storage và background work. Vì vậy, bài đánh giá Flutter, React Native và Kotlin Multiplatform theo **tổng chi phí sở hữu (Total Cost of Ownership — TCO)** trong toàn bộ vòng đời.

**Nguyên tắc chính:** không có framework nào tự động rẻ hơn. TCO phụ thuộc vào phần code có thể chia sẻ, năng lực đội ngũ sẵn có, mức tích hợp native, test matrix, CI/signing, tốc độ thay đổi dependency, incident rate và thời gian duy trì. Một lựa chọn giảm effort feature đầu tiên nhưng tăng chi phí tuyển người, kiểm thử hoặc xử lý sự cố có thể đắt hơn sau vài năm.

Bài không dùng số liệu lương thị trường hay tuyên bố phần trăm tiết kiệm chung cho mọi công ty. Các ví dụ định lượng được đánh dấu là **giả định đào tạo** để người học thay bằng dữ liệu nội bộ đã kiểm chứng.

### 1.1. Kết quả học tập

Sau bài học, người học có thể:

1. Lập mô hình TCO cho native, Flutter, React Native, KMP logic-only và KMP kết hợp Compose Multiplatform.
2. Tách chi phí đào tạo, tuyển dụng, onboarding, feature delivery, QA, CI/CD, signing, maintenance và incident response.
3. Ước lượng năng lực cần có theo vai trò và xác định rủi ro bus factor.
4. Tính chi phí kiểm thử theo platform, OS version, device tier, capability và mức độ rủi ro.
5. So sánh chi phí build/release hai nền tảng dù source code có thể dùng chung.
6. Ước lượng chi phí nâng cấp framework, plugin, native SDK và migration.
7. Đánh giá chi phí vận hành, crash, offline recovery, support tickets và on-call.
8. Thực hiện sensitivity analysis, break-even và NPV mà không biến giả định thành sự thật.
9. Lập kế hoạch đào tạo/tuyển dụng và migration theo từng giai đoạn.
10. Viết quyết định kiến trúc có bằng chứng, owner, budget và điều kiện xem xét lại.

## 2. Phạm vi chi phí: những gì phải đưa vào phép so sánh

Một so sánh chỉ tính số ngày viết UI thường bỏ sót các khoản làm dự án mobile tốn kém nhất. TCO nên bao gồm ít nhất tám nhóm:

| Nhóm | Nội dung | Ví dụ chi phí bị bỏ sót |
| --- | --- | --- |
| 1. Enablement | Đào tạo, POC, mentoring, tài liệu nội bộ | Học Dart/React Native/KMP, native interop |
| 2. Workforce | Tuyển dụng, onboarding, giữ người, chuyên gia native | Thời gian tuyển Swift/Kotlin/platform engineer |
| 3. Product delivery | Feature, domain logic, UI, native adapter, migration | Viết hai UI hoặc duy trì bridge |
| 4. Quality engineering | Unit, integration, device, accessibility, performance, security | OS/device matrix, test lab, regression |
| 5. Build and release | CI runners, cache, signing, artifact, store review | macOS/Xcode, provisioning, Gradle, dependency resolution |
| 6. Maintenance | Framework/SDK upgrades, dependency audit, OS changes | Breaking plugin, Kotlin/Swift interop, RN architecture |
| 7. Operations | Monitoring, support, incident response, rollback | Crash triage, offline data recovery, on-call |
| 8. Exit and change | Migration, rewrite, lock-in, data conversion | Thay plugin/framework, tách shared module |

### 2.1. Chi phí trực tiếp và chi phí cơ hội

**Chi phí trực tiếp** có thể xuất hiện trong ngân sách: lương và benefit, nhà thầu, license, thiết bị, cloud runner, signing service, test devices, support contract.

**Chi phí cơ hội** là thời gian của nhân sự bị giữ lại bởi công việc enablement, tuyển dụng, debugging hoặc upgrade thay vì feature có giá trị. Ví dụ một platform engineer dành 20 ngày giải quyết build incompatibility thì team đã mất 20 ngày capacity, ngay cả khi không có hóa đơn vendor riêng.

Không cộng trùng cùng một khoản. Nếu tiền lương đã được quy đổi thành loaded labor cost per day, không cộng thêm tiền lương đó lần nữa dưới mục “training budget”. Chi phí thiết bị/cloud/license được cộng riêng khi chưa nằm trong rate.

### 2.2. Chi phí ẩn của “một codebase”

- Shared UI vẫn cần test native permission, keyboard, navigation, accessibility và system picker.
- Shared domain code vẫn cần platform adapters cho camera, secure storage, background scheduling và file system.
- iOS archive vẫn cần macOS/Xcode/signing; Android artifact vẫn cần Gradle/signing và Play validation.
- Plugin/native package vẫn có version compatibility và maintainer risk.
- Một bug ở shared code có thể ảnh hưởng đồng thời hai platform; blast radius có thể lớn hơn.
- Một platform-specific bug có thể khó tái hiện nếu abstraction che khuất native logs hoặc lifecycle.
- Team có thể phải tuyển thêm chuyên gia native ngay cả khi chọn cross-platform.
- Upgrade framework thường phải chạy lại toàn bộ device matrix, không chỉ compile common code.

## 3. Đơn vị kế toán: person-day, loaded rate và cost bucket

Để so sánh công bằng, hãy quy đổi công việc nhân sự thành **person-day (PD)** và chi phí tiền tệ bằng loaded rate của tổ chức. Một PD cần được định nghĩa nhất quán, ví dụ một ngày làm việc hiệu dụng của một người, không phải 24 giờ lịch.

### 3.1. Loaded labor rate

\[
R_{loaded} =
R_{salary} + R_{benefits} + R_{employer\_tax}
+ R_{equipment} + R_{shared\_overhead}
\]

Có thể dùng chi phí theo ngày:

\[
C_{labor} = PD \times R_{loaded/day}
\]

Nếu các vai trò có mức chi phí khác nhau, dùng rate theo role: mobile engineer, QA engineer, SRE, platform/build engineer, engineering manager, recruiter. Không dùng một mức rate chung nếu nó làm sai lệch so sánh.

### 3.2. Phân biệt effort và elapsed time

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Effort | Tổng person-days thực sự tiêu tốn | 15 PD đào tạo |
| Elapsed time | Thời gian lịch từ bắt đầu tới hoàn tất | Khóa học kéo dài 3 tuần |
| Capacity | PD khả dụng trong một khoảng thời gian | Một engineer có 18 PD/tháng hữu ích |
| Waiting time | Thời gian chờ tuyển dụng, review hoặc vendor | Chờ iOS signing access |
| Opportunity cost | Giá trị công việc khác bị trì hoãn | Release feature chậm một sprint |

Không lấy 15 PD effort chia cho số tuần rồi kết luận chi phí chỉ bằng một nửa. Người được đào tạo vẫn có thể làm một phần công việc khác, nhưng phải ghi rõ phần capacity thực tế đã mất.

### 3.3. Ví dụ tính chi phí lao động

Giả sử một hoạt động tiêu tốn 12 PD, loaded rate giả định là 400 đơn vị tiền/ngày:

\[
12 \times 400 = 4.800
\]

Con số 4.800 chỉ là ví dụ số học, không phải mức lương hoặc benchmark thị trường. Khi lập ngân sách, thay bằng rate đã được Finance/HR phê duyệt và giữ cùng đơn vị tiền tệ, kỳ tính, thuế và overhead cho mọi phương án.

## 4. Mô hình TCO trong một khoảng thời gian xác định

Một phép so sánh phải dùng cùng **time horizon**, scope sản phẩm và yêu cầu chất lượng. Công thức đơn giản:

\[
TCO_H = C_{enablement} + C_{hiring} + C_{delivery}
+ C_{QA} + C_{CI/release} + C_{maintenance}
+ C_{operations} + C_{exit}
\]

Với horizon \(H\) năm:

\[
C_{maintenance} = \sum_{y=1}^{H} C_{maintenance,y}
\]

\[
C_{operations} = \sum_{y=1}^{H} C_{support,y}
+ \sum_{y=1}^{H} C_{incident,y}
\]

Nếu cần so dòng tiền theo thời điểm, tính Net Present Value:

\[
NPV = \sum_{t=0}^{n}\frac{CashFlow_t}{(1+d)^t}
\]

Trong đó \(d\) là discount rate được Finance chọn, không tự đặt tùy tiện. Chi phí phát sinh ở tương lai được chiết khấu về hiện tại; với dự án nhỏ, có thể bắt đầu bằng TCO không chiết khấu rồi mới thêm NPV.

### 4.1. Các nguyên tắc kế toán

1. Dùng cùng scope: feature count, data volume, supported OS/device matrix và SLO.
2. Dùng cùng horizon: ví dụ 24 hoặc 36 tháng.
3. Bao gồm chi phí chuyển đổi ban đầu và chi phí duy trì sau khi phát hành.
4. Tách one-time setup khỏi recurring costs.
5. Không giả định shared code bằng zero maintenance.
6. Không cộng trùng lương, training và opportunity cost.
7. Ghi rõ khoản nào là estimate, khoản nào lấy từ timesheet/invoice/incident records.
8. Đưa risk range (low/base/high) thay vì một con số giả chính xác.

### 4.2. Mô hình theo module

Không nhất thiết tính TCO cả sản phẩm một lần. Có thể tính theo module hoặc feature family:

- Domain rules và API contracts.
- Shared UI/design system.
- Camera/media/location.
- Offline storage và background sync.
- Authentication/secure storage.
- Notifications/deep links.
- Build/release infrastructure.
- Monitoring/support.

Cách chia này giúp thấy lợi ích chia sẻ nằm ở đâu. Ví dụ KMP có thể tiết kiệm đáng kể ở domain logic nhưng không giảm chi phí camera adapter; Flutter có thể giảm trùng lặp UI nhưng tăng effort tích hợp một SDK native đặc thù.

## 5. Năng lực đội ngũ: framework không xóa nhu cầu native

Một quyết định công nghệ cũng là quyết định về kỹ năng, tuyển dụng và ownership. Team cần đủ năng lực xây feature **và** debug ứng dụng sau khi OS, SDK hoặc vendor package thay đổi.

### 5.1. Ma trận năng lực theo lựa chọn

| Năng lực | Native riêng | Flutter | React Native | KMP logic-only | KMP + Compose |
| --- | --- | --- | --- | --- | --- |
| Android native | Kotlin/Java | Kotlin/Java cho plugin/host | Kotlin/Java cho modules/host | Kotlin/Android | Kotlin/Android |
| iOS native | Swift/Obj-C | Swift/Obj-C cho plugin/host | Swift/Obj-C cho modules/host | Swift/Obj-C cho app boundary | Swift/Obj-C cho host/interoperability |
| UI technology | Compose/Views + SwiftUI/UIKit | Dart/Flutter widgets | JS/TS/React components | Native UI | Kotlin/Compose shared UI + native host |
| Shared domain | Không bắt buộc | Dart | JS/TS | Kotlin common | Kotlin common |
| Build system | Gradle + Xcode | Flutter/Dart + Gradle/Xcode | Node/Metro + Gradle/Xcode | Gradle/KMP + Xcode | Gradle/KMP/Compose + Xcode |
| Native integration | Trực tiếp | Plugin/platform channel/FFI | Native modules/components | Source sets/adapters | Source sets/adapters + UI interop |
| QA | Hai UI/platform | Shared UI + native integration | Shared components + native integration | Common tests + hai native UIs | Shared UI + native integration |

### 5.2. Kỹ năng dùng chung và kỹ năng riêng

Có thể dùng chung năng lực ở:
- domain modeling, API contracts, validation và state machine;
- architecture, observability, security/privacy và offline-first design;
- test design, automation strategy, CI concepts và release governance;
- product understanding và accessibility principles.

Vẫn cần năng lực platform-specific:
- Android lifecycle, permission, WorkManager, foreground services, Keystore, Gradle;
- iOS lifecycle, background URLSession/BGTaskScheduler, Keychain, entitlements, Xcode;
- camera, photo picker, notification, widgets/extensions, vendor SDK và native crash diagnostics;
- app signing, store submission, device/OS compatibility.

### 5.3. Không đánh đồng “web developer” với “mobile developer”

Kinh nghiệm React web có thể rút ngắn thời gian học React Native, nhưng không tự bao gồm Android Activity lifecycle, iOS scene lifecycle, native module threading, background restrictions, signing hoặc device debugging. Tương tự, biết Kotlin backend không tự đồng nghĩa có kinh nghiệm Android UI, Gradle/AGP, permission và Play release. Ước lượng training theo gap thực tế, không theo tên ngôn ngữ.

## 6. Chi phí đào tạo: thời gian học, mentoring và năng suất trong giai đoạn chuyển đổi

Training không chỉ là khóa học. Nó gồm onboarding framework, native integration, project architecture, debugging, test tooling, build/release và các tình huống production. Người học cần thời gian để đạt năng lực tự chủ; trong giai đoạn đó, senior engineers phải dành thời gian mentoring/review.

### 6.1. Thành phần chi phí đào tạo

| Thành phần | Cách đo | Ví dụ |
| --- | --- | --- |
| Formal training | PD học/khóa học | Dart, Flutter, React Native, KMP |
| Self-study | PD đọc docs/làm lab | Native lifecycle, Gradle/Xcode |
| Prototype | PD làm vertical slice | Camera, file, background sync |
| Mentoring | PD của người hướng dẫn | Code review, pairing, design review |
| Reduced throughput | Capacity bị giảm trong ramp-up | Feature delivery chậm hơn baseline |
| Rework | Effort sửa hiểu sai ban đầu | Thay plugin, refactor shared boundary |
| Knowledge transfer | PD ghi tài liệu/demo | Runbook, ADR, examples |

### 6.2. Tính chi phí đào tạo không cộng trùng

Một mô hình:

\[
C_{training} =
(PD_{learner}+PD_{mentor}+PD_{lab}) \times R_{loaded/day}
+ C_{course}
\]

Nếu learner PD đã phản ánh năng suất bị mất, không cộng thêm toàn bộ opportunity cost của cùng số giờ. Nếu chỉ tính giờ khóa học ngoài giờ làm, cần ghi rõ không ảnh hưởng capacity công việc; nhưng không mặc định nhân sự tự học miễn phí.

### 6.3. Chương trình enablement theo framework

| Lựa chọn | Năng lực cần học trước | Lab chứng minh được kỹ năng |
| --- | --- | --- |
| Flutter | Dart, widget/state, engine, platform channels, plugin lifecycle, DevTools | Camera + file store + permission + build Android/iOS |
| React Native | TypeScript/React, New Architecture, native modules, Metro, package compatibility | TurboModule/native module + background adapter + release build |
| KMP logic-only | Kotlin common source sets, coroutines, expect/actual/DI, Swift interop, Gradle/Xcode | Shared domain module + iOS framework + native adapters |
| KMP + Compose | KMP core + Compose Multiplatform, navigation, accessibility, UIKit interop | Shared screen trên iOS/Android + VoiceOver/TalkBack |
| Native riêng | Android/iOS architecture và native UI/API sâu | End-to-end feature trên từng platform |

### 6.4. Training phải kết thúc bằng năng lực vận hành

Một khóa học hoàn thành không chứng minh team có thể phát hành. Người học cần:
- build app trên cả Android và iOS;
- đọc crash/native logs và symbolication;
- debug permission/lifecycle/background behavior;
- viết và chạy adapter tests trên device/emulator;
- ký artifact đúng môi trường;
- xử lý một incident giả lập và rollback an toàn;
- nâng cấp một dependency/plugin và giải quyết breaking change.

### 6.5. Tính chi phí khi kỹ năng chưa có

Nếu team hiện có Kotlin/Swift nhưng chưa có Dart/React, Flutter/RN có thể cần training hoặc tuyển thêm. Nếu team Android đã có Kotlin và iOS team có thể consume framework Kotlin, KMP logic-only có thể tận dụng skill hiện có; tuy vậy, Swift API design, Kotlin/Native, Gradle/Xcode integration vẫn cần đào tạo. Không coi “đã biết Kotlin” là “KMP miễn phí”.

## 7. Tuyển dụng: chi phí tìm người không dừng ở tiền recruiter

Tuyển dụng có cả chi phí trực tiếp và chi phí của thời gian vị trí còn trống. Một lựa chọn công nghệ có thể mở rộng pool ứng viên nhưng vẫn cần specialist native; hoặc tận dụng kỹ năng Kotlin/Swift hiện có nhưng tạo nhu cầu hiếm hơn ở ranh giới Kotlin/Native và Xcode.

### 7.1. Thành phần recruiting cost

| Thành phần | Cách đo | Ghi chú |
| --- | --- | --- |
| Sourcing | Recruiter/agency hours, job ads | Ghi theo role và seniority |
| Interview | PD của interviewer và candidate coordination | Có thể tăng khi cần kiểm native depth |
| Technical assessment | PD chuẩn bị/chấm bài | Bài test phải phản ánh công việc thật |
| Agency fee | Invoice hoặc phần trăm hợp đồng | Không áp dụng nếu tuyển nội bộ |
| Vacancy cost | Capacity thiếu trong thời gian tuyển | Tách khỏi chi phí recruiter |
| Offer/relocation | Signing, relocation, equipment | Chỉ tính khoản thực tế |
| Ramp-up after hire | Mentoring và onboarding | Không coi ngày đầu là fully productive |

### 7.2. Công thức chi phí tuyển dụng

\[
C_{hiring} = C_{sourcing} + C_{interview}
+ C_{agency} + C_{offer} + C_{vacancy} + C_{rampup}
\]

Vacancy cost có thể ước lượng theo:

\[
C_{vacancy} = D_{vacant} \times PD_{capacity/day}
\times R_{loaded/day} \times F_{criticality}
\]

Trong đó \(F_{criticality}\) phản ánh tỷ lệ capacity thật sự bị mất ở dự án; không mặc định một vị trí trống làm toàn team dừng hoàn toàn. Nếu công việc được phân phối lại, ghi cả overtime, context switching và delay risk thay vì nhân thẳng 100% salary.

### 7.3. Tuyển một generalist hay nhiều specialist?

Một cross-platform generalist có thể xây shared UI/logic, nhưng vẫn có những tình huống cần Android/iOS specialist:
- plugin camera hoặc media SDK lỗi ở native layer;
- iOS background URLSession, entitlements hoặc Keychain cần Swift/Xcode;
- Android process lifecycle, WorkManager hoặc Keystore cần Kotlin/Gradle;
- native crash cần symbolication và OS-specific debugging;
- signing/store review cần quyền và quy trình riêng.

Không tuyển hai đội đầy đủ nếu một shared domain team cộng hai platform owners đủ vận hành. Nhưng cũng không bỏ native ownership chỉ để giảm headcount trên sơ đồ.

### 7.4. Đánh giá kỹ năng khi phỏng vấn

| Lựa chọn | Năng lực cần kiểm tra |
| --- | --- |
| Flutter | Dart, widget/state, rendering/debugging, platform channels, Android/iOS plugin |
| React Native | TypeScript/React, JS runtime, New Architecture, native modules, Gradle/Xcode |
| KMP | Kotlin common/source sets, coroutines, Kotlin/Native, Swift interop, Gradle/Xcode |
| Native | Android lifecycle/Gradle/Play và iOS lifecycle/Xcode/App Store |
| Cross-platform lead | Architecture boundaries, QA matrix, CI/signing, security, TCO and incident ownership |

Bài phỏng vấn nên yêu cầu ứng viên phân tích một vấn đề như “upload commit nhưng ACK mất” hoặc “permission bị thu hồi khi app background”, rồi giải thích phần shared/native, tests và rollback. Không đánh giá bằng trivia framework hoặc số package đã nhớ.

## 8. Cấu trúc đội ngũ: shared team, platform owners và QA

Có nhiều cách tổ chức. Cách phù hợp phụ thuộc số sản phẩm, tốc độ release, độ native của tính năng và quy mô đội ngũ.

### 8.1. Ba mô hình phổ biến

| Mô hình | Cách tổ chức | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| Hai platform teams | Android và iOS ownership riêng | Native expertise và release autonomy | Duplicate domain rules, phối hợp chậm |
| Một cross-platform feature team | Team sở hữu shared UI/domain và adapter | Feature ownership thống nhất | Native depth có thể thiếu, bottleneck specialist |
| Shared core + platform owners | Core/domain team và Android/iOS owners | Tách logic dùng chung khỏi native integration | Cần contract và release coordination rõ |

### 8.2. Mô hình gợi ý cho ứng dụng có native requirements

~~~text
Mobile product lead / architect
          |
Shared domain & data owners
          |
    Typed contracts
      /       \
Android owner  iOS owner
      \       /
    QA / automation
          |
Build & release engineering
          |
Support / on-call / security partners
~~~

Shared owners chịu trách nhiệm logic, model, API contracts và policy. Platform owners chịu trách nhiệm adapters, lifecycle, permission, storage, build/signing và native diagnostics. QA/automation xây matrix và evidence; release engineering giữ pipeline reproducible; support/on-call phản hồi user impact.

### 8.3. RACI tối thiểu

| Hoạt động | Shared owner | Android owner | iOS owner | QA/release |
| --- | --- | --- | --- | --- |
| Domain rule/API contract | A/R | C | C | C |
| Android native adapter | C | A/R | I | C |
| iOS native adapter | C | I | A/R | C |
| Shared unit tests | A/R | C | C | C |
| Device/OS test matrix | C | R | R | A/R |
| Android signing/Play | I | A/R | I | R |
| iOS signing/App Store | I | I | A/R | R |
| Incident cross-platform | A | R | R | R |
| Dependency upgrade | A/R shared | R native | R native | C |

A = accountable, R = responsible, C = consulted, I = informed. Mỗi activity cần một accountable owner thực tế; không để một cell "mọi người cùng chịu trách nhiệm" mà không có người quyết định.

## 9. Đào tạo theo vai trò: tránh khóa học chung chung

Đào tạo hiệu quả cần theo công việc người đó sẽ sở hữu. Một QA engineer không cần học sâu rendering engine như UI lead; nhưng phải hiểu test native permission, app lifecycle và build variants. Một platform owner không cần viết toàn bộ shared UI, nhưng phải debug được plugin/module boundary.

### 9.1. Ma trận enablement

| Vai trò | Kiến thức chung | Kiến thức theo framework/platform |
| --- | --- | --- |
| Feature engineer | Domain, API, offline, security, test | Dart/Flutter, React/TS/RN hoặc Kotlin/KMP |
| Android owner | Lifecycle, permission, storage, background | Kotlin/Java, Gradle/AGP, WorkManager, Keystore |
| iOS owner | App/scene lifecycle, entitlements, background | Swift/Obj-C, Xcode, URLSession, Keychain |
| QA engineer | Risk-based testing, automation, accessibility | Widget tests, RN tests, commonTest/XCTest/device tests |
| Build/release engineer | Reproducible builds, artifact provenance, signing | Flutter tooling, Node/Metro, Gradle, Xcode |
| SRE/support | SLI/SLO, diagnostics, rollback, incident response | Crashlytics/MetricKit/Play vitals and native logs |
| Security/privacy | Threat model, data handling, secrets, permissions | Platform keystore/keychain, SDK privacy declarations |

### 9.2. Training path 30/60/90 ngày

| Giai đoạn | Mục tiêu | Evidence cần có |
| --- | --- | --- |
| Ngày 0–30 | Toolchain, codebase, architecture, unit tests | Build app, debug một issue, giải thích layer map |
| Ngày 31–60 | Native boundary, permission, storage, lifecycle | Implement một adapter và test failure cases |
| Ngày 61–90 | Release, monitoring, incident response | Ký test artifact, xử lý simulated incident, runbook |

Lịch trên là khung tham khảo, không phải cam kết mọi kỹ sư đạt năng lực production sau 90 ngày. Seniority, nền tảng cũ, complexity của app và mức mentoring làm thời gian thay đổi đáng kể.

### 9.3. Đo hiệu quả đào tạo

Không chỉ đo khóa học đã hoàn tất. Theo dõi:
- thời gian từ ngày bắt đầu đến lần đầu tự build/debug/release thành công;
- số lần senior phải sửa native integration;
- review rework và defect escape;
- tỷ lệ test/CI pipeline tự vận hành được;
- số người có thể thay thế owner cho module quan trọng;
- thời gian giải quyết issue framework/plugin sau khi nâng cấp.

## 10. Onboarding và ramp-up: tính cả năng suất giảm ban đầu

Người mới gia nhập team cần thời gian hiểu business domain, architecture, native projects, signing, test fixtures và release process. Một framework mới thường thêm chi phí onboarding; tuy nhiên, một codebase dùng chung có thể giảm số nơi phải học nếu ranh giới tốt.

### 10.1. Onboarding checklist

- [ ] Access repository, CI, artifact registry và secret vault theo least privilege.
- [ ] Build Android debug/release variant và iOS simulator/device configuration.
- [ ] Hiểu module boundaries, data flow và ownership.
- [ ] Chạy unit, integration và device tests.
- [ ] Hiểu app lifecycle, permission và background constraints.
- [ ] Biết cách debug crash native và shared runtime.
- [ ] Biết quy trình signing, internal testing và store release.
- [ ] Đọc runbook, biết escalation và rollback.
- [ ] Biết dữ liệu nhạy cảm nào không được đưa vào logs/analytics.
- [ ] Hoàn thành một change nhỏ có test và review.

### 10.2. Đo ramp-up bằng milestones

| Milestone | Evidence |
| --- | --- |
| First build | Có artifact local cho đúng targets |
| First debug | Tự tái hiện và giải thích một lỗi |
| First reviewed change | PR được merge sau review |
| First native integration | Adapter có tests cho success/failure |
| First release task | Thực hiện release checklist dưới supervision |
| First on-call shadow | Biết triage, evidence và escalation |

### 10.3. Tránh phụ thuộc vào một người

Nếu chỉ một engineer biết cách sửa iOS framework integration, team có bus factor thấp. Đưa kiến thức vào docs, runbooks, CI checks, examples và pair-review. Dùng pair programming có mục tiêu chuyển giao cụ thể, không chỉ ghép đôi cho có.

## 11. Retention và bus factor: chi phí mất người trong một kiến trúc khó bảo trì

Chi phí tuyển dụng lặp lại thường lớn hơn khoản tuyển một lần. Một hệ thống có nhiều plugin tự viết, patch native và build scripts không được tài liệu hóa sẽ làm người mới mất thời gian tái khám phá. Nếu chỉ một người hiểu Kotlin/Native interop hoặc React Native native modules, nghỉ việc của người đó có thể chặn release.

### 11.1. Các chỉ số ownership

| Chỉ số | Ý nghĩa | Hành động |
| --- | --- | --- |
| Bus factor | Số người có thể duy trì module độc lập | Tăng pairing/docs và backup owner |
| Time-to-first-change | Thời gian người mới sửa được code an toàn | Cải thiện onboarding |
| Review concentration | PR phụ thuộc một reviewer | Phân phối kiến thức và quyền review |
| Critical module coverage | Số module có owner chính/phụ | Lập succession plan |
| Incident dependency | Sự cố chỉ một người xử lý được | Runbook và incident drills |
| Upgrade dependency | Chỉ một người hiểu migration | Pair upgrade, checklist và ADR |

### 11.2. Ước lượng knowledge risk

Không cần tạo điểm số giả. Có thể lập risk register theo module:

| Module | Primary | Backup | Runbook | Test automation | Risk |
| --- | --- | --- | --- | --- | --- |
| Shared domain | Engineer A | Engineer B | Có | Có | Thấp |
| iOS signing | Engineer C | Chưa có | Một phần | Có | Cao |
| Android background adapter | Engineer D | Engineer E | Có | Một phần | Trung bình |
| Flutter plugin / RN native module | Engineer F | Chưa có | Không | Một phần | Cao |
| KMP iOS framework build | Engineer G | Engineer H | Có | Có | Trung bình |

Tên người trong bảng là placeholder. Không đưa thông tin nhân sự riêng tư vào tài liệu chia sẻ; trong project thật, dùng role/owner handle theo chính sách nội bộ.

### 11.3. Giảm chi phí thay người

- Hai người có thể review và build mỗi platform artifact.
- Tài liệu hóa setup máy mới, certificates access workflow và release recovery.
- Giữ native adapter nhỏ, interface typed và tests dễ chạy.
- Ghi lại framework/plugin versions và migration notes.
- Thực hiện rotation/shadow on-call và incident review.
- Tránh private forks không có owner và upstream plan.

## 12. QA là cost driver: test matrix tăng theo platform và capability

Dùng chung source không làm biến mất các biến thể runtime. QA effort phụ thuộc số platform, OS versions, device tiers, permission states, locales, network states, accessibility modes, vendor SDKs và release configurations.

### 12.1. Test dimensions

| Dimension | Ví dụ |
| --- | --- |
| Platform | Android, iOS |
| OS version | Minimum supported, current, latest beta nếu cần |
| Device tier | Low-memory, mid-range, flagship, tablet |
| Screen | Small, large, foldable, different aspect ratios |
| Permission | Granted, denied, restricted, revoked, limited |
| Network | Online, slow, intermittent, offline, captive portal |
| Lifecycle | Cold start, warm start, background, process death, reboot |
| Account | A login/logout, B login, tenant switch |
| Accessibility | TalkBack, VoiceOver, large text, switch access |
| Locale | Language, timezone, number/date formats |
| Native SDK | Camera, maps, push, biometrics, storage |
| Build | Debug, profile, release, minified, signed |

### 12.2. Không nhân toàn bộ dimensions thành Cartesian product

Nếu có 2 platform × 3 OS versions × 3 device tiers × 5 network states × 4 permission states × 3 lifecycle states × 2 accounts, tổng tổ hợp lý thuyết là:

\[
2 \times 3 \times 3 \times 5 \times 4 \times 3 \times 2 = 2.160
\]

Đây chưa tính locale, accessibility, native SDK và build variants. Chạy tất cả tổ hợp có thể không thực tế. Dùng risk-based matrix, pairwise/combination testing và các end-to-end journeys có giá trị cao; nhưng vẫn phải có tests bắt buộc cho security, data integrity và release-critical capabilities.

### 12.3. Shared tests và platform tests

| Test | Có thể chia sẻ? | Lý do |
| --- | --- | --- |
| Domain validation | Thường có | Cùng rule/input/output |
| Retry/idempotency state machine | Thường có | Cùng business semantics |
| API serialization/contract | Có phần lớn | Kiểm compatibility server |
| Shared UI components | Tùy framework | UI framework test không bao phủ native behavior |
| Permission prompts | Không | OS UI và state khác |
| Camera lifecycle | Không | Native session/permission khác |
| Background execution | Không | OS scheduling khác |
| Secure storage | Không | Keystore/Keychain khác |
| Accessibility end-to-end | Không | TalkBack/VoiceOver phải kiểm riêng |
| Signing/store validation | Không | Artifact và policy riêng |

### 12.4. Chi phí QA không chỉ là test case

Tính cả test authoring, fixture/data setup, device farm, manual exploratory testing, automation maintenance, flaky test triage, OS upgrade regression, accessibility audit và time-to-debug. Một test suite có 5.000 cases nhưng flaky 20% có thể tốn nhiều công hơn suite nhỏ có coverage rủi ro tốt.

## 13. Chi phí automation và test infrastructure

Automation làm giảm effort lặp lại khi test ổn định, nhưng bản thân automation cũng cần người viết, duy trì, sửa flaky tests và cập nhật theo framework/OS. Không thể xem test automation là khoản đầu tư một lần rồi bằng zero.

### 13.1. Các lớp automation

| Lớp | Mục tiêu | Chi phí bảo trì |
| --- | --- | --- |
| Unit/domain | Logic nhanh, deterministic | Fixture, contract và test data |
| Component/widget | UI state và interaction | Framework version, snapshots, semantics |
| Native adapter | Camera, storage, permission, lifecycle | Device/OS changes và native SDK |
| Integration | App với API/database/native modules | Test environment, service dependencies |
| End-to-end | User journey từ launch đến receipt | Device setup, test accounts, flaky UI |
| Performance | Startup, frame, memory, battery | Device consistency, baseline drift |
| Security/privacy | Tenant isolation, secret handling, permission | Threat model, SDK changes, audit |

### 13.2. Chi phí test automation

\[
C_{automation} =
C_{authoring} + C_{fixtures} + C_{device\_infra}
+ C_{maintenance} + C_{flaky\_triage}
+ C_{reporting}
\]

Đo theo PD và invoice thật. Một framework có widget/component tests tốt có thể giảm effort UI regression, nhưng vẫn cần native instrumentation và device tests cho camera, background task, secure storage và accessibility.

### 13.3. Test pyramid và test portfolio

- **Nhiều unit tests:** domain logic, serialization, validation, retry state machine.
- **Một số component tests:** shared UI behavior và state rendering.
- **Ít hơn nhưng có chọn lọc integration tests:** native adapter, API, storage, background.
- **End-to-end journeys:** các luồng critical như login, capture, offline, sync, receipt và account switch.
- **Device/manual exploratory:** platform conventions, accessibility, low-end performance, store build.

Không ép tỷ lệ 70/20/10 nếu risk profile khác. Số lượng test phải được điều chỉnh theo defect history, blast radius, cost of failure và tốc độ release.

### 13.4. Chi phí flaky tests

Một test flaky gây ra:
- rerun và runner minutes;
- QA/engineer triage;
- merge queue bị chậm;
- false confidence khi team bỏ qua failures;
- chi phí sửa sau khi test bị disable.

Theo dõi flake rate, rerun rate, mean time to diagnose và test quarantine age. Không làm xanh CI bằng cách tự động retry vô hạn hoặc disable test native khó chạy.

## 14. Device matrix và test strategy: giảm tổ hợp nhưng giữ critical coverage

### 14.1. Risk-based test matrix

Thay vì kiểm mọi tổ hợp, xác định các chiều quan trọng theo feature:

| Feature | Bắt buộc kiểm | Có thể lấy mẫu |
| --- | --- | --- |
| Camera capture | Permission, camera availability, orientation, save file, cancel | Model phụ nếu camera API tương đương |
| Offline proof | Process death, reboot, disk full, network transition, update migration | Locale phụ khi không ảnh hưởng file |
| Background sync | OS constraints, app killed, delayed task, ACK lost | Các thiết bị cùng OS family đã tương đương |
| Secure storage | Key unavailable, biometric change, logout, account switch | UI theme |
| Navigation/UI | Back, deep link, keyboard, accessibility, large text | Các screen cùng component pattern |
| Push | Permission, token rotation, notification action, app state | Payload variants đã cover bằng contract tests |

### 14.2. Pairwise không thay test invariant

Pairwise/combination testing giúp giảm số cấu hình nhưng không thay các invariant cần test trực tiếp:
- B không thể đọc dữ liệu A.
- Một operation không tạo hai receipt.
- File staged vẫn tồn tại sau update/process death.
- Permission bị từ chối không làm app crash hoặc ghi file sai.
- App không báo synced trước khi receipt authoritative được commit.
- Release artifact đúng bundle ID, entitlement, signing và privacy declaration.

### 14.3. Test farm: mua dịch vụ hay tự quản thiết bị?

| Mô hình | Chi phí | Phù hợp khi |
| --- | --- | --- |
| Physical device lab nội bộ | Mua thiết bị, bảo trì, kết nối, OS updates | Cần camera/Bluetooth/background và kiểm soát dữ liệu |
| Cloud device farm | Device minutes, concurrency, artifact upload | Cần mở rộng OS/model coverage nhanh |
| Simulator/emulator | Runner capacity, maintenance | Unit/UI smoke và nhiều cấu hình màn |
| Hybrid | Kết hợp farm + thiết bị trọng yếu | Sản phẩm có native hardware và cần coverage rộng |

Đừng so cloud device farm chỉ bằng giá phút chạy. Tính upload/download artifact, concurrency limits, queue wait, private device availability, data residency, network conditions và khả năng tái hiện bug.

### 14.4. Cost per meaningful test

Một chỉ số hữu ích là chi phí trên một test có giá trị:

\[
CostPerUsefulTest =
\frac{C_{authoring}+C_{execution}+C_{maintenance}}
{N_{stable,\ risk\_covering\ tests}}
\]

Không tăng mẫu số bằng test trùng lặp hoặc snapshot vô nghĩa. Một test chứng minh A/B isolation qua account switch có thể giá trị hơn hàng trăm screenshot snapshots.

## 15. CI/CD và build: hai artifact vẫn cần hai toolchain

Dù UI và domain code dùng chung, Android và iOS vẫn có artifact, signing, entitlements, dependency graph và store submission riêng. KMP logic-only vẫn cần build framework cho iOS; Flutter và React Native vẫn đóng gói native plugins/modules.

### 15.1. Thành phần chi phí CI

| Thành phần | Cách đo |
| --- | --- |
| Runner time | Minutes hoặc VM-hours theo OS/architecture |
| macOS capacity | Concurrent Xcode builds, queue time, host availability |
| Android build | Gradle configuration/compile/test/package |
| iOS build | Xcode archive, simulator/device build, signing |
| Dependency restore | Network, cache miss, CocoaPods/SwiftPM/Gradle/npm |
| Artifact storage | IPA/AAB, dSYM, mapping files, source maps |
| Secrets/signing | Secure vault, certificate/profile rotation |
| Build engineering | PD sửa pipeline, upgrade toolchain, reproducibility |
| CI failures | Reruns, debugging, blocked merge/release |
| Store validation | Internal testing, review metadata, rejection rework |

### 15.2. Công thức chi phí CI

\[
C_{CI} =
C_{runner} + C_{cache/storage} + C_{signing}
+ C_{build\_engineering} + C_{failed\_reruns}
\]

Tính theo số PR, số release, số target, test matrix, build duration, concurrency và cache hit rate. Một shared codebase có thể giảm số lần build logic, nhưng không tự giảm số Android/iOS signing jobs hoặc device tests.

### 15.3. Khác biệt toolchain

| Lựa chọn | Android | iOS |
| --- | --- | --- |
| Native | Gradle/AGP, Kotlin/Java, Android SDK | Xcode, Swift/Obj-C, signing |
| Flutter | Flutter/Dart + Gradle/Android plugins | Flutter engine/plugins + Xcode |
| React Native | Node/Metro + Gradle/native modules | Node/Metro bundle + Xcode/native modules |
| KMP logic-only | Gradle/Kotlin/JVM + Android app | Gradle/Kotlin/Native framework + Xcode app |
| KMP + Compose | Gradle + Compose/Android | Compose Multiplatform framework + Xcode host |

### 15.4. Chi phí signing và release

- Android keystore/Play App Signing, application ID, version code, R8/ProGuard và mapping files.
- iOS certificates, provisioning profiles, bundle ID, entitlements, archive, dSYM và App Store Connect.
- Privacy manifests, permission declarations, data safety disclosures và vendor SDK inventory.
- Internal/beta testing, phased rollout, review rejection và hotfix.
- Artifact provenance, reproducible build, secret rotation và release audit.

Không ghi signing secret vào repository hoặc CI logs. Dù framework có cloud build service, tổ chức vẫn cần quản lý Apple/Google account access, signing authority, approvals và incident recovery.

### 15.5. Build time và developer productivity

Build nhanh có giá trị nếu giảm feedback loop, nhưng đừng tối ưu chỉ số local build mà bỏ qua CI queue và release artifact. Đo:
- median/p95 build duration;
- queue wait và cache hit rate;
- failed build/rerun rate;
- thời gian từ merge đến internal build;
- thời gian từ release candidate đến store submission;
- số lần build lại do native dependency incompatibility.

## 16. Maintenance và upgrade: chi phí định kỳ sau mỗi OS/framework release

Framework và native SDK thay đổi theo thời gian. Chi phí nâng cấp không chỉ là đổi version number: cần đọc breaking changes, cập nhật plugins, sửa native code, chạy regression, build signed artifacts và theo dõi rollout.

### 16.1. Upgrade inventory

| Thành phần | Flutter | React Native | KMP |
| --- | --- | --- | --- |
| Main SDK | Flutter/Dart | React Native/Node/Expo | Kotlin/Gradle/Kotlin Multiplatform |
| UI | Flutter framework/widgets | React Native renderer/components | Compose Multiplatform nếu dùng |
| Native build | Gradle/AGP, Xcode | Gradle/AGP, Xcode | Gradle/AGP, Kotlin/Native, Xcode |
| Native dependencies | Plugins/pods/packages | Native modules, CocoaPods/Gradle | Platform libraries, framework linkage |
| App dependencies | pub packages | npm/pnpm/yarn + native | Gradle libraries + Swift dependencies nếu có |
| OS compatibility | Android/iOS APIs | Android/iOS APIs | Android/iOS APIs |

### 16.2. Công thức upgrade cost

\[
C_{upgrade} =
C_{assessment} + C_{migration} + C_{adapter\_fix}
+ C_{regression} + C_{release} + C_{incident\_buffer}
\]

Ước lượng theo từng release cycle:
- số dependencies phải thay;
- breaking changes và deprecation;
- số native adapters/plugin implementations;
- số test suites phải chạy;
- thời gian CI và device farm;
- risk của release và rollback.

Không giả định common code chỉ nâng cấp một lần. Nếu shared package phụ thuộc native package khác version theo platform, team vẫn phải kiểm cả hai graph.

### 16.3. Nâng cấp lớn hay nâng cấp nhỏ liên tục?

Nâng cấp nhỏ thường làm giảm khoảng cách migration, nhưng tăng tần suất review. Trì hoãn nhiều phiên bản có thể tích lũy breaking changes, tạo migration project lớn và khó phân biệt regression. Chính sách hợp lý là:
- theo dõi security advisories và OS compatibility;
- pin versions và lockfiles;
- nâng cấp thường xuyên ở nhánh riêng;
- chạy CI matrix, smoke tests và release-like build;
- lưu migration notes/ADR;
- không nâng framework, database schema và file format cùng lúc nếu không cần thiết.

### 16.4. Upgrade debt

Một dependency bị bỏ lại lâu tạo upgrade debt: API cũ, native SDK không hỗ trợ OS mới, package maintainer ngừng hoạt động hoặc security fix không thể áp dụng. Đo:
- tuổi của dependency version;
- số major versions bị tụt;
- số CVE/advisories chưa xử lý;
- số package không còn maintainer;
- effort estimate để lên supported version;
- mức độ ảnh hưởng nếu phải thay package.

Upgrade debt cần owner và thời hạn; không phải việc "để sau" vô hạn.

## 17. Plugin, native SDK và vendor ecosystem: tính chi phí phụ thuộc

Một framework có ecosystem lớn không có nghĩa mọi package phù hợp production. Với camera, biometric, payment, maps, background transfer hoặc analytics, cần kiểm implementation native, release cadence, platform coverage, privacy behavior và support policy.

### 17.1. Dependency due diligence

| Câu hỏi | Evidence |
| --- | --- |
| Ai maintain? | Maintainer/org, commit history, release cadence |
| Có hỗ trợ version đang dùng? | Compatibility matrix, CI badges, release notes |
| Có cả Android và iOS? | Source implementations và device tests từng platform |
| New Architecture/Compose/KMP support? | Codegen/source-set support và version matrix |
| Xử lý lifecycle/background? | Cancellation, process death, callback behavior |
| Bảo mật ra sao? | Security policy, advisories, dependency tree |
| Privacy ra sao? | Data collection, permissions, manifests, SDK disclosures |
| Có thể thay thế? | Adapter boundary, migration path, data export |
| Support contract? | SLA, paid support, escalation path |

### 17.2. Tổng chi phí plugin

\[
C_{plugin} =
C_{evaluation} + C_{integration} + C_{upgrade}
+ C_{workaround} + C_{support} + C_{replacement}
\]

Một plugin miễn phí vẫn có thể đắt nếu team phải fork, sửa native code, theo dõi upstream và tự xử lý OS regression. Ngược lại, một SDK trả phí có support SLA và compatibility matrix rõ có thể giảm incident effort. So sánh theo tổng chi phí, không chỉ license fee.

### 17.3. Lock-in và adapter boundary

- Đặt vendor APIs sau interface/domain contract nhỏ.
- Không để vendor-specific types lan vào mọi screen hoặc shared domain.
- Giữ file/data format portable khi có thể.
- Pin version và ghi migration path.
- Có fallback khi plugin thiếu capability hoặc không hỗ trợ OS.
- Không fork nếu chưa có owner, upstream sync và security maintenance plan.
- Test replacement path trước khi vendor dependency trở thành critical path.

### 17.4. Ecosystem không thay thế native knowledge

Flutter plugin vẫn phải implement Android/iOS code; React Native native module vẫn phải hiểu host platform; KMP library có thể cần platform-specific source sets. Nếu team không có người debug native layer, package abstraction chỉ che vấn đề cho đến khi production incident xảy ra.

## 18. Vận hành dài hạn: support, incident và chi phí lỗi sau phát hành

TCO phải tính chi phí để giữ app đáng tin cậy sau khi người dùng cài đặt. Một lỗi crash, mất file offline, permission flow sai hoặc duplicate receipt có thể tiêu tốn nhiều giờ hỗ trợ và khắc phục hơn chi phí viết feature.

### 18.1. Thành phần operational cost

| Thành phần | Ví dụ | Cách đo |
| --- | --- | --- |
| Monitoring | Crash, ANR, backend SLI, offline queue | Tooling + engineering effort |
| Support | Ticket, chat, store reviews, escalation | Tickets per active user/journey |
| Incident response | Triage, mitigation, hotfix, RCA | PD/on-call hours per incident |
| Data recovery | Khôi phục file/outbox/account scope | Recovery cases and effort |
| Release response | Pause rollout, rebuild, store review | Release cycle time |
| Security/privacy | Audit, containment, notification, remediation | Security incident cost |
| On-call | Rotation, runbooks, training, fatigue | Pages, ack time, follow-up |

### 18.2. Incident cost model

\[
C_{incident} =
PD_{triage} + PD_{mitigation} + PD_{fix}
+ PD_{verification} + PD_{support}
\]

Có thể quy đổi từng PD sang loaded rate, rồi cộng chi phí ngoài như support contract, device replacement hoặc recovery operation. Nếu cùng incident ảnh hưởng hai platform do shared code, không tính incident thành hai lần chỉ vì hai app; nhưng ghi riêng platform-specific diagnosis/mitigation nếu thực sự phát sinh.

### 18.3. Đừng dùng crash count làm proxy duy nhất

- Crash/ANR ảnh hưởng user experience nhưng không phản ánh tất cả lỗi nghiệp vụ.
- Một proof không đồng bộ có thể không crash.
- Một security leak có thể chỉ có một audit event nhưng impact rất nghiêm trọng.
- Một request retry 500 lần có thể chỉ là một logical operation.
- Một app offline pending đúng policy không nhất thiết là incident.
- Một SDK telemetry không gửi dữ liệu không chứng minh app khỏe.

Theo dõi user journey: login, capture, durable save, sync eligibility, upload, authoritative receipt và account isolation. Framework nào cũng phải nối được client diagnostics với backend outcomes mà không thu thập PII quá mức.

### 18.4. Shared code và blast radius

Shared business logic có thể giảm bug divergence nhưng làm lỗi common ảnh hưởng cả Android và iOS. Điều này không tự là lý do tránh chia sẻ; nó là lý do cần:
- unit/contract tests cho common module;
- canary rollout theo platform/build;
- feature flags và server compatibility;
- rollback strategy cho shared artifact;
- test matrix trên hai OS;
- observability phân biệt build/platform/OS;
- owner có thể triage shared và native code.

### 18.5. Cost of failure và risk-adjusted TCO

Với một lỗi có xác suất \(p_i\) và impact cost \(I_i\), expected loss đơn giản:

\[
E[C_{risk}] = \sum_i p_i \times I_i
\]

Đây chỉ là mô hình quyết định; xác suất và impact phải dựa trên incident history, threat model hoặc assumption có người phê duyệt. Không gán một xác suất giả chính xác cho security breach hoặc data loss chỉ để framework scorecard có vẻ định lượng.

## 19. Mô hình TCO minh họa: cùng scope, cùng horizon, giả định công khai

Bảng dưới mô phỏng một nhóm đang có Kotlin/Swift native engineers, chưa có Dart/React Native specialist. Nhóm cần duy trì Delivery trên Android/iOS trong 24 tháng, giữ native camera/background/storage adapters và phát triển một danh mục feature có logic nghiệp vụ trùng nhau. Các con số là **PD giả định để học cách tính**, không phải dữ liệu dự án, báo giá nhân sự hoặc benchmark ngành.

### 19.1. Ước lượng 24 tháng

| Cost bucket (PD) | Native riêng | KMP logic-only | KMP + Compose | Flutter | React Native |
| --- | ---: | ---: | ---: | ---: | ---: |
| Training/enablement | 12 | 25 | 35 | 35 | 28 |
| Recruiting/interview | 0 | 0 | 0 | 10 | 10 |
| Product delivery | 90 | 80 | 96 | 96 | 102 |
| QA/device testing | 40 | 36 | 48 | 42 | 44 |
| CI/build/release engineering | 12 | 18 | 22 | 16 | 18 |
| Maintenance/upgrades | 100 | 72 | 80 | 76 | 80 |
| Support/incident effort | 30 | 24 | 28 | 28 | 32 |
| Exit/migration reserve | 0 | 0 | 5 | 5 | 5 |
| **Tổng effort (PD)** | **284** | **255** | **314** | **308** | **319** |

Tính mẫu cho KMP logic-only:

\[
25 + 0 + 80 + 36 + 18 + 72 + 24 + 0 = 255\ PD
\]

Trong giả định này, KMP logic-only thấp hơn native 29 PD, khoảng 10,2% so với 284 PD. Flutter, React Native và KMP+Compose có chi phí enablement/QA/native integration cao hơn ở team baseline này. Kết quả không khẳng định KMP luôn rẻ hơn: nó phản ánh **đội ngũ đã có Kotlin/Swift, UI hai platform khác nhau và domain logic có thể chia sẻ**.

### 19.2. Khoản chưa tính

Bảng chưa gồm:
- lương/loaded rate quy đổi sang tiền;
- cloud CI runner, device farm, physical device lab và artifact storage invoices;
- license hoặc support contract vendor;
- chi phí vacancy thực tế và chi phí cơ hội release delay;
- xác suất/impact của security, data loss hoặc store rejection;
- chi phí thay đổi scope và product roadmap.

Cộng các khoản này riêng cho từng phương án dựa trên invoice/usage thật. Không cộng lương lần nữa nếu PD đã quy đổi thành loaded cost.

### 19.3. Cách diễn giải đúng

- Nếu team có Flutter/Dart experience từ trước, training và hiring của Flutter giảm.
- Nếu team có React/TypeScript engineers và Expo pipeline, React Native enablement có thể thấp hơn.
- Nếu team iOS không muốn Kotlin/Native framework, KMP integration và maintenance có thể cao hơn giả định.
- Nếu UI phải giống nhau và có nhiều màn mới, shared UI có thể tiết kiệm delivery/QA nhiều hơn.
- Nếu native API chiếm phần lớn effort, shared UI có thể không mang lại lợi ích tương ứng.
- Nếu domain logic thay đổi thường xuyên và dễ divergence, shared core có thể giảm defect/rework.

Không đưa ra lựa chọn chỉ từ tổng 255/284/308/319. Hãy kiểm từng cost bucket và độ tin cậy của estimate.

## 20. Sensitivity analysis: thay giả định và xem kết luận có đổi không

Một estimate có ích phải chỉ ra giả định nào chi phối kết quả. Dùng low/base/high cho training, native integration, QA, upgrade và incident costs. Khi một input thay đổi, tính lại tổng để xem quyết định có ổn định không.

### 20.1. Ví dụ kỹ năng sẵn có

Giả sử tổ chức đã có một nhóm React/TypeScript đủ kinh nghiệm mobile và native owners. Trong bảng 19.1, có thể giảm:
- 16 PD training React Native;
- 6 PD recruiting/interview;
- 4 PD initial setup nhờ reuse pipeline/component knowledge.

Tổng giả định RN giảm từ 319 xuống 293 PD. Đây là **sensitivity scenario**, không phải cam kết tiết kiệm. Cần xác nhận nhóm thực sự có thể maintain native modules, Gradle/Xcode và app lifecycle; React web skill đơn thuần không đủ.

### 20.2. Ví dụ native integration phức tạp hơn dự kiến

Nếu Delivery bổ sung BLE, camera processing và background transfer đặc thù:
- tăng adapter development cho Flutter/RN;
- tăng native integration tests và device lab;
- thêm dependency audit/vendor coordination;
- tăng incident reserve cho OS-specific behavior.

Khi đó KMP logic-only hoặc native riêng có thể phù hợp hơn nếu shared UI không giúp giảm phần lớn workload. Đừng cộng cùng một native task hai lần ở “delivery” và “QA”; phân loại effort implementation, verification và support riêng.

### 20.3. Phân tích ba kịch bản

| Kịch bản | Giả định | Kết quả cần quan sát |
| --- | --- | --- |
| Low cost | Team có skill, plugin ổn định, native APIs ít | Training/hiring thấp, ít rework |
| Base | Skill gap vừa phải, adapters phổ biến, test matrix trung bình | Dùng baseline có evidence |
| High cost | Native APIs đặc thù, plugin thiếu support, nhiều OS/device | Integration/QA/upgrade/incident tăng |

### 20.4. Tornado chart và driver ranking

Xếp các biến theo ảnh hưởng tuyệt đối lên TCO:
1. số PD native integration;
2. số PD QA/device testing;
3. maintenance/upgrades mỗi năm;
4. thời gian ramp-up/hiring;
5. incident/support effort;
6. CI runner/device farm cash costs.

Ưu tiên thu thập bằng chứng cho biến có ảnh hưởng lớn nhất. Không cần tinh chỉnh estimate recruiting đến một chữ số nếu native integration còn sai lệch 50 PD.

## 21. Break-even: khi nào đầu tư shared core hoặc shared UI có lợi?

Chi phí ban đầu của shared module có thể cao hơn viết một feature native. Lợi ích xuất hiện khi các feature tiếp theo tái sử dụng được code và test mà không tăng native adapter/coordination quá nhiều.

### 21.1. Công thức hòa vốn đơn giản

\[
N_{break-even} =
\frac{C_{shared\_setup}}
{S_{per\_feature}}
\]

Trong đó:
- \(C_{shared\_setup}\): chi phí ban đầu để tạo shared module, CI và adapter contracts;
- \(S_{per\_feature}\): effort tiết kiệm ròng trên mỗi feature sau khi trừ integration, QA và maintenance phát sinh.

Ví dụ giả định: setup shared domain module tốn 24 PD; mỗi feature sau đó tiết kiệm ròng 4 PD so với duy trì hai implementation. Break-even là:

\[
24 / 4 = 6\ features
\]

Nếu chỉ có 2 feature tương tự trong roadmap, investment chưa hòa vốn theo giả định đó. Nếu có 12 feature cùng domain và rules ổn định, khả năng có lợi cao hơn. Nhưng nếu shared module làm mỗi feature tăng thêm 2 PD native integration, saving ròng phải được tính lại.

### 21.2. Phân biệt break-even theo module

- Domain validation/API models có thể hòa vốn sớm nếu hai codebase thường lệch rules.
- Shared UI cần nhiều màn/feature tương đồng để bù chi phí framework, native interop và QA.
- Camera/background abstraction có thể không hòa vốn nếu mỗi platform cần implementation khác sâu.
- Shared CI/tooling có thể hòa vốn khi build/test được tái sử dụng và không làm chậm release độc lập.
- Vendor wrapper chỉ có lợi khi nhiều app/feature thực sự dùng chung contract.

### 21.3. Không chỉ tính tiết kiệm person-days

Break-even nên xét:
- defect/rework tránh được;
- release lead time;
- số người có thể maintain module;
- risk of common-mode failure;
- chi phí migration/exit;
- giá trị consistency và tốc độ phát triển roadmap.

Một shared module có thể tốn PD nhưng giảm lỗi authorization hoặc duplicate receipts. Khi impact risk cao, giá trị có thể vượt phần saving trực tiếp; phải nêu rõ giả định và evidence thay vì ép vào một tỷ lệ code share.

## 22. Tuyển mới, đào tạo nội bộ hay thuê ngoài?

Ba cách bổ sung năng lực có profile chi phí và rủi ro khác nhau. Không có câu trả lời chung cho mọi tổ chức; cần xét thời gian cần năng lực, tính chiến lược của kiến thức và khả năng chuyển giao.

### 22.1. So sánh make, hire và buy

| Phương án | Chi phí ban đầu | Thời gian có năng lực | Rủi ro dài hạn |
| --- | --- | --- | --- |
| Đào tạo nội bộ | Training + mentoring + reduced throughput | Phụ thuộc nền tảng kỹ năng | Kiến thức phân tán nếu không có practice |
| Tuyển chuyên gia | Recruiting + vacancy + onboarding | Phụ thuộc thị trường và notice period | Bus factor nếu chỉ tuyển một người |
| Thuê contractor | Day rate/contract + onboarding | Có thể nhanh nếu có sẵn expertise | Knowledge leaves, vendor lock-in, continuity |
| Managed service | Contract/SLA + integration | Nhanh cho một số capabilities | Scope limits, data/security, recurring cost |
| Partner/consultancy | Discovery/implementation fee | Phù hợp POC hoặc migration | Handover debt nếu thiếu internal ownership |

### 22.2. Khi thuê ngoài có thể hợp lý

- POC ngắn hạn để đánh giá một framework hoặc native SDK.
- Migration khó nhưng có phạm vi/acceptance criteria rõ.
- Security/accessibility audit cần chuyên gia độc lập.
- Thiếu năng lực tạm thời để xử lý Xcode/Gradle/toolchain upgrade.
- Test farm hoặc device lab cần scale trong thời gian ngắn.

### 22.3. Những điều phải ghi trong hợp đồng

- Deliverables, source code, build scripts, tests, documentation và IP ownership.
- Native implementation cho cả Android và iOS, không chỉ wrapper demo.
- Dependency inventory, license, SBOM và security obligations.
- CI/release setup và quyền truy cập signing secrets theo least privilege.
- Handover, training, support period, response times và escalation.
- Data handling, privacy, retention và incident notification.
- Exit assistance, export format, replacement plan và quyền tiếp tục build.

Không để vendor là người duy nhất có thể ký hoặc phát hành ứng dụng. Nội bộ phải sở hữu source, account, signing authority, CI credentials và khả năng phục hồi.

## 23. Chi phí theo mô hình đội ngũ và roadmap

TCO không cố định khi team tăng quy mô. Một shared core có thể giảm duplication ở nhiều feature teams, nhưng cũng có thể trở thành bottleneck nếu mọi thay đổi đều chờ một nhóm nhỏ.

### 23.1. Team nhỏ và startup

Ưu tiên:
- ít toolchains và ít dependency critical;
- kiến trúc đơn giản, dễ onboarding;
- một vertical slice có thể phát hành trên hai OS;
- giữ native integrations có ranh giới nhỏ;
- không xây platform abstraction tổng quát trước khi có nhu cầu thực.

Rủi ro: một engineer duy nhất biết cả Flutter plugin hoặc KMP iOS build có thể trở thành single point of failure.

### 23.2. Team trung bình với hai platform squads

Ưu tiên:
- chia sẻ domain/API contract có test;
- platform owners giữ quyền release và native integration;
- shared component library chỉ khi UI thực sự giống;
- automation và test matrix theo risk;
- release cadence không khóa lẫn nhau.

Rủi ro: coordination cost tăng khi shared module thay đổi thường xuyên và hai squads phải đồng bộ version.

### 23.3. Tổ chức nhiều app/feature teams

Ưu tiên:
- platform enablement team sở hữu SDK, templates, build/release tooling;
- shared core có API/versioning contract rõ;
- self-service documentation, sample apps và upgrade guides;
- dependency governance, compatibility matrix và deprecation policy;
- chargeback/showback để biết cost của shared infrastructure.

Rủi ro: platform team có thể thành central gatekeeper. Dùng paved road và self-service thay vì yêu cầu mọi feature chờ approval cho thay đổi nhỏ.

### 23.4. Coordination cost

Đo:
- số handoffs giữa shared/platform/QA/release teams;
- thời gian chờ review;
- số release bị chặn do shared module;
- số breaking changes ảnh hưởng consumers;
- thời gian từ issue tới owner;
- số cuộc họp/PD để giải quyết ownership.

Một framework giảm code duplication nhưng tăng handoffs có thể không giảm TCO.

## 24. Budget governance: theo dõi forecast so với actual

Estimate ban đầu cần được cập nhật bằng dữ liệu. Finance/engineering nên thống nhất đơn vị, cost center, loaded rates và cách phân bổ chi phí shared infrastructure.

### 24.1. Các nguồn dữ liệu

| Nguồn | Dữ liệu cần lấy |
| --- | --- |
| Timesheet/issue tracker | PD theo training, feature, QA, upgrade, incident |
| HR/recruiting | Time-to-fill, recruiter effort, agency, onboarding |
| CI provider | Runner minutes, queue time, cache usage, artifact storage |
| Device farm | Device minutes, concurrency, retries |
| Store/release records | Review cycles, rejection, hotfix lead time |
| Support system | Ticket volume, severity, resolution effort |
| Incident system | Triage/mitigation/recovery PD, user impact |
| Dependency inventory | Version lag, advisories, package support |
| Product analytics | Active devices/journeys, adoption and rollout cohorts |

### 24.2. Showback và chargeback

**Showback** cho team biết chi phí đang dùng mà chưa thu tiền nội bộ. **Chargeback** phân bổ chi phí vào cost center theo quy tắc đã thống nhất. Cả hai cần phân bổ minh bạch:
- shared CI runner theo runner minutes hoặc artifact usage;
- device farm theo device minutes/project;
- platform engineering theo capacity thực tế;
- vendor license theo seats/apps/transactions;
- incident cost theo service/feature có evidence, không đổ lỗi tùy tiện.

Không phân bổ toàn bộ platform team vào một feature chỉ vì feature đó vừa phát hành. Dùng quy tắc nhất quán và cho phép xem phần shared overhead.

### 24.3. Monthly cost review

Mỗi tháng xem:
1. Forecast vs actual theo cost bucket.
2. Training/hiring pipeline và ramp-up progress.
3. QA/test flake/device coverage.
4. CI queue, build duration và failed reruns.
5. Upgrade debt/security advisories.
6. Support tickets, incidents và hotfix effort.
7. Cost per release/feature hoặc cost per successful user journey.
8. Assumptions thay đổi và cần tính lại TCO.

## 25. Giảm chi phí mà không tạo quality debt

Mục tiêu tối ưu là giảm rework, duplication và waiting time trong khi giữ chất lượng. Cắt test, giảm native owners hoặc trì hoãn security upgrade có thể làm ngân sách ngắn hạn đẹp hơn nhưng tăng risk-adjusted TCO.

### 25.1. Các cách giảm chi phí có cơ sở

- Chia sẻ domain rules/API contracts có test, tránh hai implementation drift.
- Giữ native adapter nhỏ và typed để giảm debug/upgrade effort.
- Dùng component tests cho shared UI, native device tests cho OS-specific behavior.
- Chuẩn hóa CI cache, reproducible builds và dependency lockfiles.
- Dùng device farm cho coverage rộng và physical devices cho hardware-critical flows.
- Tự động hóa signing metadata/validation nhưng giữ secret trong vault.
- Nâng dependency đều đặn để giảm upgrade debt.
- Tạo sample app và onboarding docs để giảm ramp-up.
- Pair-review native modules để giảm bus factor.
- Theo dõi support/incident cost để ưu tiên sửa nguồn lỗi lặp.

### 25.2. Cách cắt giảm nguy hiểm

| Cắt giảm | Rủi ro |
| --- | --- |
| Bỏ iOS/Android native owner | Không xử lý được OS-specific incident |
| Chỉ test shared code | Bỏ sót permission, lifecycle, background, signing |
| Dùng emulator thay mọi physical device | Không thấy camera/Bluetooth/battery/thermal issues |
| Không upgrade plugin | Security/OS incompatibility tích lũy |
| Giảm QA matrix tùy tiện | Data loss hoặc accessibility regression |
| Chia sẻ storage implementation dù semantics khác | Corruption, privacy leak, migration risk |
| Bỏ on-call/runbook | MTTR và user impact tăng |
| Chọn plugin rẻ nhất | Maintenance/fork/replacement cost tăng |
| Chỉ đo build time | Bỏ qua QA, queue, release rejection và incident |
| Đo code-share làm KPI | Khuyến khích abstraction không có giá trị |

### 25.3. Quality debt và risk-adjusted budget

Khi giảm QA hoặc upgrade, ghi lại phần coverage/dependency bị hoãn, owner và hạn xử lý. Không coi khoản chưa chi là tiết kiệm thực nếu nó chỉ chuyển sang incident sau này. Với security, data integrity, tenant isolation và durable offline storage, cần acceptance criteria riêng, không cho phép "tiết kiệm" bằng cách bỏ invariant.

## 26. Worksheet lập TCO và Architecture Decision Record

### 26.1. Worksheet cho mỗi lựa chọn

| Field | Giá trị cần điền |
| --- | --- |
| Scope/horizon | App, features, 24/36 months |
| Existing skills | Kotlin, Swift, Dart, React/TS, QA, build |
| Training PD | Learner + mentor + labs |
| Hiring PD/cash | Recruiter, interviews, vacancy, agency |
| Delivery PD | UI, domain, native adapters, migration |
| QA PD/cash | Test authoring, device farm, accessibility, performance |
| CI/release PD/cash | Runner, macOS, signing, artifact, build engineer |
| Maintenance PD | Framework, plugin, OS and vendor upgrades |
| Operations PD | Support, incidents, on-call, recovery |
| Exit reserve | Migration/replacement/data conversion |
| Risk assumptions | Probability, impact, confidence, mitigations |
| Evidence | Timesheets, invoices, POC, build/test records |

### 26.2. Công thức workbook

\[
TCO_{base} = \sum_i PD_i \times R_{role(i)}
+ C_{infra} + C_{license} + C_{vendor}
\]

\[
TCO_{high} = TCO_{base} + C_{risk\_reserve}
+ C_{contingency}
\]

Nếu so NPV, dùng cùng discount rate và thời điểm cash flow cho tất cả phương án. Tách estimate confidence: measured, benchmarked, expert estimate hoặc assumption.

### 26.3. Mẫu ADR

~~~markdown
# ADR-XXX: Cross-platform TCO decision

## Context
- Product scope and supported platforms:
- Time horizon:
- Current team skills and ownership:
- Native SDK/lifecycle/offline requirements:
- Release and quality constraints:

## Options
- Native:
- Flutter:
- React Native:
- KMP logic-only:
- KMP + Compose Multiplatform:

## Cost model
- Training and hiring:
- Delivery and native integration:
- QA/device matrix:
- CI/signing/release:
- Maintenance/upgrades:
- Support/incidents:
- Exit and risk reserve:

## Evidence and assumptions
- Timesheets/invoices:
- POC and release build:
- Device/OS coverage:
- Incident/support history:
- Low/base/high assumptions:

## Decision
- Selected scope:
- Shared layers:
- Native ownership:
- Budget and owners:

## Review triggers
- Team skills change:
- New OS/vendor SDK requirements:
- Upgrade debt:
- TCO variance:
- User-impact/SLO regression:
~~~

### 26.4. Điều kiện GO/NO_GO

**GO** khi:
- cost buckets và horizon được thống nhất;
- team có owner cho shared code và cả hai native platforms;
- POC đã kiểm chứng highest-risk integrations;
- QA matrix và device evidence đáp ứng yêu cầu;
- CI/signing/release hai platform có thể vận hành độc lập;
- training/hiring budget và backup ownership đã được duyệt;
- TCO sensitivity và exit plan được ghi lại.

**NO_GO** khi:
- estimate chỉ tính feature coding;
- không có người chịu trách nhiệm native incidents;
- chưa biết cách ký/phát hành một platform;
- QA/device coverage bị loại để làm đẹp TCO;
- plugin/vendor critical không có maintenance path;
- data integrity, accessibility hoặc performance không đạt;
- không có khả năng migrate/rollback an toàn.

## 27. Ma trận 48 tình huống chi phí và vận hành (TCO-01…TCO-48)

Ma trận **TCO-01…TCO-48** dùng để rà soát giả định trước khi chọn kiến trúc. Mỗi tình huống độc lập trừ khi ghi rõ có quan hệ. Đây là checklist/decision cases, **không phải kết quả benchmark đã chạy**.

| ID | Tình huống | Điều cần tính hoặc quyết định |
| --- | --- | --- |
| **TCO-01** | Team đã có Kotlin/Swift, chưa có Dart/React | Training/hiring gap của từng lựa chọn |
| **TCO-02** | Team có React web nhưng không có mobile native | Không giả định RN không cần native training |
| **TCO-03** | Team có Flutter engineers từ sản phẩm khác | Reuse skills và platform-specific onboarding |
| **TCO-04** | Team Kotlin mạnh, Swift team ít kinh nghiệm KMP | KMP training và iOS framework ownership |
| **TCO-05** | Chỉ một engineer biết plugin camera | Bus factor và backup owner |
| **TCO-06** | Một vị trí iOS trống 45 ngày | Vacancy opportunity cost, không chỉ recruiter fee |
| **TCO-07** | Thuê contractor làm POC | Handover, source ownership, tests và exit cost |
| **TCO-08** | Vendor SDK có support contract | License + integration + renewal + exit |
| **TCO-09** | Người mới mất 30 ngày mới build được app | Ramp-up milestones và onboarding debt |
| **TCO-10** | Senior mentor dành 4 PD cho người mới | Tính mentor effort vào training cost |
| **TCO-11** | Chỉ một người biết iOS signing | Critical ownership risk, backup training |
| **TCO-12** | Shared team có 6 feature squads chờ review | Coordination/bottleneck cost |
| **TCO-13** | Domain validation trùng trên hai app | Shared logic investment và regression saving |
| **TCO-14** | UI khác nhiều theo OS | Không trả chi phí shared UI nếu không có lợi ích |
| **TCO-15** | Camera/background chiếm phần lớn effort | Native adapter/QA costs và hard constraints |
| **TCO-16** | Một codebase có 85% common lines | Không dùng code share làm TCO proxy |
| **TCO-17** | App hỗ trợ 2 OS, 3 OS versions, 3 device tiers | Test matrix và risk-based reduction |
| **TCO-18** | 2×3×3×5×4×3×2 test dimensions | 2.160 theoretical combinations; chọn coverage |
| **TCO-19** | Device farm queue time tăng | Queue wait và lost engineering capacity |
| **TCO-20** | 20% UI tests flaky | Rerun, triage, false confidence |
| **TCO-21** | Shared unit tests pass, permission tests thiếu | QA gap và release blocker |
| **TCO-22** | Không test VoiceOver/TalkBack | Accessibility debt và compliance/product risk |
| **TCO-23** | Test file18MiB trên emulator only | Thiếu physical storage/performance evidence |
| **TCO-24** | Account switch chưa được test | Cross-tenant data exposure risk |
| **TCO-25** | Android build xanh, iOS archive chưa chạy | Release readiness chưa được chứng minh |
| **TCO-26** | iOS signing profile hết hạn | CI/release engineering và outage cost |
| **TCO-27** | CI cache miss liên tục | Runner minutes và queue time |
| **TCO-28** | Mỗi PR build hai platform và device suite | CI budget theo frequency/concurrency |
| **TCO-29** | macOS runner là bottleneck | Capacity, queue và alternative host costs |
| **TCO-30** | Store review reject do permission disclosure | Rework và release delay |
| **TCO-31** | Framework major upgrade có breaking changes | Assessment/migration/regression costs |
| **TCO-32** | Plugin ngừng maintenance | Fork/replace/vendor support/exit reserve |
| **TCO-33** | Security advisory ở transitive dependency | Patch priority và regression scope |
| **TCO-34** | Kotlin/Gradle/Xcode version mismatch | KMP build integration ownership |
| **TCO-35** | React Native library chưa support New Architecture | Compatibility POC hoặc replacement cost |
| **TCO-36** | Flutter platform view jank | Native integration benchmark và mitigation |
| **TCO-37** | iOS OS update đổi background behavior | Platform-specific regression and upgrade budget |
| **TCO-38** | Android OS update thay permission policy | Native adapter changes and device regression |
| **TCO-39** | 500 retries cho một operation | Count logical outcome once, not attempts |
| **TCO-40** | One duplicate authoritative receipt | P0 integrity incident cost, independent of log volume |
| **TCO-41** | B sees A proof once | Security containment, support and recovery |
| **TCO-42** | Offline proof pending đúng policy | Do not count as failure before eligible deadline |
| **TCO-43** | Proof lost after app upgrade | Recovery and data-loss incident cost |
| **TCO-44** | Crash count low but sync journey blocked | Support/business impact beyond crash metrics |
| **TCO-45** | On-call only one person understands KMP iOS | Bus factor and incident MTTR |
| **TCO-46** | New framework reduces feature coding but increases QA | Compare full lifecycle TCO |
| **TCO-47** | Migration removes native app before parity proven | Exit/recovery and rollback risk |
| **TCO-48** | TCO estimate differs 30% after actual release | Reforecast using actual PD/invoices/incident evidence |

### 27.1. Nhóm coverage

| Nhóm | Cases | Evidence |
| --- | --- | --- |
| Skills, hiring and ownership | TCO-01…TCO-12 | Skill matrix, vacancy/ramp-up, bus factor |
| Delivery scope | TCO-13…TCO-16 | Domain overlap, UI divergence, native effort |
| QA and devices | TCO-17…TCO-24 | Test matrix, device coverage, flaky rate |
| CI and release | TCO-25…TCO-30 | Android/iOS artifacts, signing, queue, review |
| Maintenance and vendors | TCO-31…TCO-38 | Upgrade records, advisories, compatibility |
| Operations and decision | TCO-39…TCO-48 | Incident/support, rollback, actual-vs-estimate |

### 27.2. Evidence record chưa chạy

~~~json
{
  "caseId": "TCO-18",
  "scope": "Delivery",
  "platforms": ["android", "ios"],
  "dimensions": {
    "osVersions": 3,
    "deviceTiers": 3,
    "networkStates": 5,
    "permissionStates": 4,
    "lifecycleStates": 3,
    "accountStates": 2
  },
  "theoreticalCombinations": 2160,
  "selectedTests": null,
  "actualCost": null,
  "status": "NOT_RUN"
}
~~~

Không điền PASS chỉ vì nhóm đã lập matrix. Ghi actual test count, device/OS, test duration, flake rate, PD và evidence link sau khi thực thi.

## 28. Bài thực hành: lập ngân sách cho một ứng dụng Android/iOS

### 28.1. Dữ kiện độc lập D1–D6

Mỗi câu **P01–P20 độc lập**, trừ khi ghi rõ sử dụng dữ kiện chung. Các số liệu là fixture học tập, không phải dữ liệu thị trường hoặc chi phí production.

**D1 — Effort 24 tháng (PD):**

~~~text
Native:       training12, hiring0, delivery90, QA40, CI12,
              maintenance100, operations30, exit0 = 284 PD.
KMP logic:    training25, hiring0, delivery80, QA36, CI18,
              maintenance72, operations24, exit0 = 255 PD.
KMP + Compose:training35, hiring0, delivery96, QA48, CI22,
              maintenance80, operations28, exit5 = 314 PD.
Flutter:      training35, hiring10, delivery96, QA42, CI16,
              maintenance76, operations28, exit5 = 308 PD.
React Native: training28, hiring10, delivery102, QA44, CI18,
              maintenance80, operations32, exit5 = 319 PD.
~~~

**D2 — Training cost:**

~~~text
Learner effort: 12 PD.
Mentor effort: 4 PD.
Lab/prototype effort: 3 PD.
Loaded rate: 400 currency units per PD.
Course invoice: 1,200 currency units.
No overlap between PD effort and invoice.
~~~

**D3 — Vacancy cost:**

~~~text
One critical role is vacant for 45 calendar days.
Capacity loss attributed to this vacancy: 0.6 PD/day.
Loaded rate: 400 currency units per PD.
Recruiter/agency invoice is excluded from this calculation.
~~~

**D4 — Shared module break-even:**

~~~text
One-time shared setup: 24 PD.
Net saving per later feature: 4 PD.
Net saving already includes extra integration/QA effort.
~~~

**D5 — QA dimensions:**

~~~text
2 platforms × 3 OS versions × 3 device tiers
× 5 network states × 4 permission states
× 3 lifecycle states × 2 account states.
All dimensions are theoretical; not every combination is mandatory.
~~~

**D6 — Delivery constraints:**

~~~text
Native Android Kotlin/Compose and iOS Swift/SwiftUI exist.
Shared domain rules are duplicated.
Camera, encrypted file store, background scheduler,
signing and app lifecycle are platform-specific.
A 18 MiB proof file uses a 256 KiB chunk size.
One op-73 must produce at most one BB-73 receipt.
A/org-1 owns proof73; B/org-2 cannot read it.
~~~

### 28.2. Hai mươi câu hỏi độc lập

| Nhánh | Dữ kiện | Câu hỏi |
| --- | --- | --- |
| **P01 — D1** | Native284 PD, KMP logic255 PD | KMP thấp hơn native bao nhiêu PD và bao nhiêu phần trăm? |
| **P02 — D1** | KMP+Compose314 PD | Chênh lệch so với native là bao nhiêu? |
| **P03 — D1** | Flutter308 PD | Chênh lệch so với native là bao nhiêu? |
| **P04 — D1** | React Native319 PD | Chênh lệch so với native là bao nhiêu? |
| **P05 — D1** | RN team đã có skill, giảm training16 PD, recruiting6 PD, setup4 PD | TCO mới là bao nhiêu? |
| **P06 — D2** | 12 learner + 4 mentor + 3 lab PD, rate400, invoice1.200 | Training cost đầy đủ? |
| **P07 — D3** | 45 ngày, 0,6 PD/ngày, rate400 | Vacancy opportunity cost? |
| **P08 — D4** | Setup24 PD, saving4 PD/feature | Break-even sau bao nhiêu feature? |
| **P09 — D5** | 2×3×3×5×4×3×2 | Số tổ hợp lý thuyết? |
| **P10 — D1** | TCO table chưa có invoice CI/device farm | Có thể coi tổng PD là toàn bộ cash TCO không? |
| **P11 — D6** | 500 retries cho cùng op-73 | Có 500 logical failures không? |
| **P12 — D6** | B gọi order73, server trả 403 | Có nên tính thành support incident do framework không? |
| **P13 — QA** | Test suite flaky20% | Có nên tăng retry vô hạn để CI xanh? |
| **P14 — D6** | Proof18MiB, chunk256KiB | Số bytes và chunks? |
| **P15 — QA** | Common unit tests pass, camera/permission chưa test | Có thể GO release không? |
| **P16 — CI** | Android Gradle pass, iOS Xcode archive chưa chạy | Cross-platform release đã verified chưa? |
| **P17 — Upgrade** | Major framework upgrade có breaking changes | Những cost buckets nào phải dự toán? |
| **P18 — Team** | Chỉ một engineer hiểu iOS signing | Risk và hành động? |
| **P19 — Team** | 30/60/90-day onboarding plan | Evidence nào chứng minh năng lực thực? |
| **P20 — D1/D6** | Team Kotlin/Swift, UI khác, domain logic trùng | Pilot ban đầu hợp lý và điều kiện GO? |

### 28.3. Bài nộp mở rộng

1. Tạo workbook TCO 24 và 36 tháng cho native, Flutter, React Native, KMP logic-only và KMP+Compose.
2. Phân biệt PD, loaded labor cost, cash invoice, opportunity cost và elapsed time.
3. Tạo low/base/high estimates cho training, hiring, QA, CI, upgrades và incidents.
4. Lập skill matrix theo từng role và từng framework.
5. Thiết kế 30/60/90-day enablement path có measurable milestones.
6. Lập kế hoạch tuyển dụng và backup owner cho Android/iOS signing.
7. So sánh internal training, hiring, contractor và managed service.
8. Thiết kế QA matrix theo platform/OS/device/network/permission/lifecycle.
9. Tính device farm cost theo concurrency, run duration và queue time.
10. Tạo automation portfolio cho unit/component/native/integration/E2E/performance.
11. Thiết kế CI pipeline tách Android và iOS artifact/signing.
12. Ước lượng framework/plugin upgrade cost theo dependency inventory.
13. Viết vendor due diligence cho camera hoặc payment SDK.
14. Lập bus-factor risk register cho native integration.
15. Ước lượng support/incident cost theo ticket và PD.
16. Tính break-even cho shared domain module và shared UI.
17. Làm sensitivity analysis khi team có sẵn Dart hoặc React/TS skills.
18. Định nghĩa cost per useful test và flaky-test budget.
19. Lập ADR có TCO, risk reserve, owner và revisit trigger.
20. Tạo monthly review forecast-vs-actual sau mỗi release.

### 28.4. Đáp án tự đối chiếu

| Nhánh | Đáp án |
| --- | --- |
| **P01** | Tiết kiệm 29 PD; 29/284 ≈ 10,21% so với native baseline |
| **P02** | Tăng 30 PD; 30/284 ≈ 10,56% |
| **P03** | Tăng 24 PD; 24/284 ≈ 8,45% |
| **P04** | Tăng 35 PD; 35/284 ≈ 12,32% |
| **P05** | 319 − 16 − 6 − 4 = 293 PD, theo sensitivity giả định |
| **P06** | (12 + 4 + 3) × 400 + 1.200 = 8.800 currency units |
| **P07** | 45 × 0,6 × 400 = 10.800 currency units |
| **P08** | 24/4 = 6 feature |
| **P09** | 2.160 theoretical combinations; dùng risk-based selection |
| **P10** | Không; cần cộng invoice/infra/license/vendor và không cộng trùng labor |
| **P11** | Một logical operation; attempts không phải unique outcomes |
| **P12** | Không; 403 là expected authorization denial nếu B không có quyền |
| **P13** | Không; triage và sửa flaky tests, không che failure bằng retry vô hạn |
| **P14** | 18 × 1.048.576 = 18.874.368 bytes; 256 × 1.024 = 262.144 bytes; 72 chunks |
| **P15** | Chưa GO; phải test native camera/permission/lifecycle trên cả hai OS |
| **P16** | Chưa; cần iOS archive/signing và target/device evidence |
| **P17** | Assessment, migration, adapter fix, regression, release và incident buffer |
| **P18** | Bus factor1 là critical risk; đào tạo backup, runbook và kiểm thử signing recovery |
| **P19** | Build, debug, reviewed change, native adapter tests, signed test artifact và simulated incident |
| **P20** | Pilot KMP logic-only cho validation/API/sync state; giữ native UI/camera/storage/background. GO khi Android+iOS builds, adapter/device tests, data integrity, owners và TCO evidence đạt |

### 28.5. Rubric

- **TCO và accounting (30%)**: cùng horizon/scope, không double count, phân biệt PD và cash.
- **People/ownership (20%)**: training, recruiting, onboarding, bus factor và role coverage.
- **QA/CI/operations (30%)**: device matrix, automation, signing, upgrades, support/incident.
- **Decision quality (20%)**: sensitivity, break-even, risk reserve, ADR và exit plan.

Không có một framework thắng trong mọi trường hợp. Bài đạt khi người học nêu được giả định, nguồn dữ liệu, khoản chi phí bị bỏ sót và điều kiện khiến lựa chọn thay đổi.

## 29. Runbook lập, review và điều chỉnh TCO

### 29.1. Quy trình 16 bước

1. **Khóa scope:** app, platform, supported OS, features, users, data volume và horizon.
2. **Lập layer map:** domain, data, UI, native adapters, lifecycle, build/release và operations.
3. **Inventory skills:** Kotlin, Swift, Dart, React/TypeScript, QA, build, SRE, security.
4. **Định nghĩa staffing:** role, capacity, primary/backup owner, hiring/training strategy.
5. **Ước lượng enablement:** learner, mentor, labs, reduced throughput và course invoice.
6. **Ước lượng hiring:** sourcing, interview, vacancy, agency, offer và ramp-up.
7. **Ước lượng delivery:** feature implementation, native integration, migration và rework.
8. **Ước lượng QA:** unit/component/native/device/accessibility/performance/security.
9. **Ước lượng CI/release:** runners, macOS, cache, signing, artifact, store review.
10. **Ước lượng maintenance:** framework, plugins, OS SDKs, vendor and security upgrades.
11. **Ước lượng operations:** support, incidents, on-call, data recovery, rollback.
12. **Ước lượng exit:** replace plugin/framework, migrate storage/data, decommission pipelines.
13. **Gắn nguồn cho từng estimate:** timesheet, invoice, previous release, POC hoặc expert assumption.
14. **Tính low/base/high và sensitivity:** xác định driver lớn nhất.
15. **Review với Finance, HR, QA, security và platform owners:** phê duyệt rate/assumptions.
16. **Theo dõi actual sau release:** cập nhật TCO và ADR, không giữ estimate cũ như sự thật.

### 29.2. Checklist trước khi duyệt ngân sách

- [ ] Native, Flutter, React Native, KMP logic-only và KMP+Compose được so sánh thành cấu hình riêng.
- [ ] Tất cả phương án có cùng scope, horizon và quality/SLO requirements.
- [ ] Training tính learner, mentor, labs và ramp-up.
- [ ] Hiring tính recruiting, interview, vacancy và onboarding.
- [ ] Có người phụ trách Android và iOS native integrations.
- [ ] QA bao gồm permission, lifecycle, background, storage, accessibility và security.
- [ ] Device farm/physical devices, queue time và flaky triage đã được tính.
- [ ] Android Gradle và iOS Xcode/signing pipeline có estimate riêng.
- [ ] Framework/plugin/OS upgrades có recurring maintenance budget.
- [ ] Vendor support/license/exit path được đưa vào.
- [ ] Support tickets, incidents, on-call và data recovery có effort estimate.
- [ ] Risk reserve cho data loss, tenant isolation và store release được phê duyệt.
- [ ] Shared code có ownership, API versioning và deprecation policy.
- [ ] Có backup owner/runbook cho signing và native framework build.
- [ ] Có low/base/high sensitivity, break-even và revisit trigger.
- [ ] Tách PD khỏi cash invoices và không double count loaded labor.
- [ ] Các giả định được gắn nguồn hoặc confidence level.
- [ ] Có thể rollback/migrate nếu pilot không đạt.

### 29.3. Checklist sau mỗi release

- [ ] Actual PD theo training/delivery/QA/CI/maintenance/operations đã được ghi.
- [ ] Build duration, queue wait, reruns và cache hit rate được đo.
- [ ] Device matrix và test flake rate được cập nhật.
- [ ] Support tickets theo journey/severity được phân loại.
- [ ] Incident triage/mitigation/recovery effort được ghi.
- [ ] Framework/plugin upgrades và security advisories có owner.
- [ ] Time-to-fill, ramp-up và bus factor thay đổi được phản ánh.
- [ ] Release lead time và hotfix autonomy hai platform được đánh giá.
- [ ] TCO forecast vs actual được so sánh, variance có nguyên nhân.
- [ ] ADR được review nếu assumptions quan trọng thay đổi.

### 29.4. Anti-pattern trong quản trị chi phí

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ so chi phí viết UI | Bỏ native/QA/ops | Full lifecycle TCO |
| Coi shared code là free maintenance | Upgrade/incident bị thiếu budget | Recurring maintenance bucket |
| Dùng lương base thay loaded rate | Underestimate labor | Rate chuẩn Finance |
| Cộng salary và opportunity cost trùng | Overestimate | Rõ accounting convention |
| Không tính vacancy | Thấy hiring rẻ giả tạo | Vacancy capacity model |
| Chỉ đào tạo một người | Bus factor1 | Backup owners and pairing |
| Dùng React web skill thay native expertise | Thiếu lifecycle/signing knowledge | Role-specific assessment |
| Bỏ iOS build khỏi CI cost | Store release bị block | Hai native artifact pipelines |
| Chỉ chạy shared unit tests | Native defects thoát QA | Adapter/device tests |
| Test mọi tổ hợp Cartesian | Chi phí không khả thi | Risk-based/pairwise + invariants |
| Tắt flaky tests để CI xanh | Mất coverage | Triage/quarantine with owner |
| Nâng cấp framework mỗi năm một lần không kế hoạch | Upgrade debt và migration spike | Regular dependency review |
| Chọn plugin theo số stars | Không thấy support/maintenance risk | Source and compatibility audit |
| Không dự trù exit | Lock-in khó gỡ | Adapter/data portability |
| TCO không cập nhật actual | Quyết định dựa estimate cũ | Monthly/release-based reforecast |
| Tối ưu code share KPI | Abstraction không có giá trị | Measure feature/reliability outcomes |

### 29.5. Trường hợp cần NO_GO dù TCO thấp

Không duyệt lựa chọn rẻ hơn nếu:
- không có owner cho native security/lifecycle;
- không thể build và ký cả Android lẫn iOS;
- plugin critical không hỗ trợ OS hoặc không có maintenance plan;
- offline data có nguy cơ mất hoặc tenant isolation chưa được test;
- accessibility/performance không đạt acceptance criteria;
- không có rollback, recovery hoặc exit strategy;
- estimate không bao gồm QA và operations.

TCO là công cụ ra quyết định, không phải cách hợp thức hóa rủi ro không chấp nhận được.

## 30. Tài liệu chính thức, câu hỏi tự đánh giá và kết luận

### 30.1. Flutter

- Flutter — [Architectural overview](https://docs.flutter.dev/resources/architectural-overview): framework layers, engine, embedder và rendering.
- Flutter — [Add Flutter to an existing app](https://docs.flutter.dev/add-to-app): tích hợp Flutter module vào ứng dụng Android/iOS native.
- Flutter — [Platform channels](https://docs.flutter.dev/platform-integration/platform-channels): giao tiếp Dart với host platform.
- Flutter — [Testing overview](https://docs.flutter.dev/testing/overview): unit, widget và integration testing.
- Flutter — [Accessibility](https://docs.flutter.dev/ui/accessibility): semantics, screen readers, scaling và touch targets.
- Flutter — [Build modes](https://docs.flutter.dev/testing/build-modes): debug, profile và release.

### 30.2. React Native

- React Native — [Environment setup](https://reactnative.dev/docs/environment-setup): framework và Expo workflow.
- React Native — [Core components](https://reactnative.dev/docs/intro-react-native-components): React components và native UI building blocks.
- React Native — [New Architecture](https://reactnative.dev/architecture/landing-page): JSI, Fabric và native interoperability.
- React Native — [Turbo Native Modules](https://reactnative.dev/docs/turbo-native-modules-introduction): typed specs, Codegen và host implementation.
- React Native — [Integration with existing apps](https://reactnative.dev/docs/integration-with-existing-apps): tích hợp React Native vào app native.
- React Native — [Performance](https://reactnative.dev/docs/performance): JS thread và native UI performance.
- React Native — [Testing overview](https://reactnative.dev/docs/testing-overview): unit/component testing.
- React Native — [Accessibility](https://reactnative.dev/docs/accessibility): labels, roles và assistive technologies.

### 30.3. Kotlin Multiplatform và Compose Multiplatform

- Kotlin — [Kotlin Multiplatform overview](https://kotlinlang.org/docs/multiplatform/kmp-overview.html): chia sẻ code và giữ native UI.
- Kotlin — [Project structure](https://kotlinlang.org/docs/multiplatform/multiplatform-discover-project.html): common source sets và platform targets.
- Kotlin — [Platform-specific APIs](https://kotlinlang.org/docs/multiplatform/multiplatform-connect-to-apis.html): abstraction và expect/actual.
- Kotlin — [iOS integration](https://kotlinlang.org/docs/multiplatform/multiplatform-ios-integration-overview.html): framework generation và Xcode integration.
- Kotlin — [Run multiplatform tests](https://kotlinlang.org/docs/multiplatform-run-tests.html): common tests và platform-specific tests.
- JetBrains — [Compose Multiplatform](https://kotlinlang.org/compose-multiplatform/): shared UI toolkit.
- Android Developers — [Kotlin Multiplatform setup](https://developer.android.com/kotlin/multiplatform/setup): source sets và Android project integration.

### 30.4. Native platform, QA và delivery

- Android Developers — [Background work](https://developer.android.com/develop/background-work/background-tasks): task scheduling và OS constraints.
- Android Developers — [WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): persistent work và retry.
- Android Developers — [CameraX](https://developer.android.com/training/camerax): camera lifecycle và use cases.
- Android Developers — [Keystore system](https://developer.android.com/privacy-and-security/keystore): protected keys.
- Android Developers — [Accessibility](https://developer.android.com/guide/topics/ui/accessibility): semantics và TalkBack.
- Apple Developer — [App lifecycle](https://developer.apple.com/documentation/uikit/app_and_scenes): app/scene lifecycle.
- Apple Developer — [Background Tasks](https://developer.apple.com/documentation/backgroundtasks): scheduled background work.
- Apple Developer — [URLSession background transfers](https://developer.apple.com/documentation/foundation/urlsessionconfiguration): background networking.
- Apple Developer — [Keychain Services](https://developer.apple.com/documentation/security/keychain_services): credential storage.
- Apple Developer — [Human Interface Guidelines](https://developer.apple.com/design/human-interface-guidelines/): native UX and accessibility.
- Appium — [Documentation](https://appium.io/docs/en/latest/): cross-platform mobile UI automation; evaluate operational and device-farm costs.
- Google SRE — [Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/): actionable signals and operational monitoring.
- DORA — [Capabilities](https://dora.dev/capabilities/): delivery performance and organizational capabilities; use context rather than a single framework score.

**Cập nhật kiến thức:** Các trang chính thức được tham chiếu vào **15/12/2026**. Toolchains, SDK support windows, package compatibility và store policies có thể thay đổi. Trước khi triển khai, pin phiên bản Flutter/Dart, React Native/Expo, Kotlin/Gradle/Compose, Android SDK, Xcode/iOS và các vendor dependencies trong project. Documentation không thay thế POC, release build, device matrix, security review hoặc chi phí actual.

### 30.5. Hai mươi câu hỏi tự đánh giá

1. Vì sao chi phí viết UI không đại diện cho tổng chi phí sở hữu ứng dụng mobile?
2. Loaded labor rate khác salary base ở điểm nào?
3. Vì sao cần tách person-days, elapsed time và vacancy waiting time?
4. Training cost cần tính learner, mentor và lab effort ra sao?
5. Tuyển một Flutter/RN specialist có thể vẫn cần Android/iOS owners vì sao?
6. Bus factor 1 tạo ra loại rủi ro vận hành nào?
7. Vì sao test matrix không nên nhân tất cả dimensions thành Cartesian product?
8. Pairwise testing không được thay thế những security/data invariants nào?
9. Vì sao shared unit tests không thay native device tests?
10. CI cost của iOS và Android khác nhau ở đâu?
11. Một codebase dùng chung có loại bỏ signing/provisioning và store submission riêng không?
12. Vì sao plugin miễn phí có thể có TCO cao?
13. Upgrade debt làm tăng chi phí theo cách nào?
14. Tại sao phải tính support/incident effort trong TCO?
15. Công thức break-even của shared module là gì?
16. Khi nào KMP logic-only có thể rẻ hơn shared UI?
17. Khi nào Flutter hoặc React Native có thể giảm delivery/QA effort?
18. Vì sao estimate cần low/base/high và sensitivity analysis?
19. Nếu TCO thấp nhưng thiếu native owner hoặc chưa test offline data, có nên GO không?
20. Sau release cần dùng dữ liệu nào để cập nhật TCO forecast?

**Đáp án tự đối chiếu:**
1. Vì app còn native integration, QA, CI/signing, upgrades, support, incidents và exit costs.
2. Loaded rate gồm lương, benefits, employer taxes, equipment và overhead được phân bổ.
3. Effort đo công sức, elapsed time đo thời gian lịch, vacancy đo capacity bị thiếu; không thể thay thế nhau.
4. Cộng learner + mentor + lab PD nhân loaded rate, cộng invoice không trùng.
5. Plugin, native modules, lifecycle, background, signing và crash diagnostics vẫn là công việc native.
6. Người duy nhất vắng mặt có thể chặn build/release/incident recovery; tăng backup owners và runbooks.
7. Số tổ hợp có thể bùng nổ; dùng risk-based/pairwise nhưng giữ critical journeys.
8. Tenant isolation, authorization, durable file, one receipt per operation và no false synced state.
9. Unit tests không chứng minh permission, camera, lifecycle, background, signing hoặc accessibility trên thiết bị.
10. Android dùng Gradle/Android SDK/signing; iOS dùng Xcode/macOS, archive, certificates/profiles và entitlements.
11. **Không**; artifacts, signing, validation và store review vẫn riêng.
12. Vì integration, upgrade, fork, support, security và replacement có thể tốn nhiều effort.
13. Breaking changes tích lũy, OS incompatibility và security patches khó áp dụng.
14. Vì user support, triage, mitigation, data recovery và hotfix tiêu tốn capacity sau release.
15. Setup cost chia cho saving ròng mỗi feature.
16. Khi domain rules trùng nhưng UI/native behavior khác, team đã có Kotlin/Swift skills và muốn giữ native UI.
17. Khi UI/interaction tương đồng, team có skill framework và native packages phù hợp.
18. Vì estimates có bất định; sensitivity cho thấy giả định nào làm thay đổi quyết định.
19. **Không**; quality/security/ownership là hard constraints, TCO thấp không bù rủi ro không chấp nhận.
20. Timesheets, CI usage, device farm, hiring/ramp-up, support tickets, incident records, upgrade effort và release lead time.

### 30.6. Mười nguyên tắc mang đi làm

1. **Tính toàn bộ vòng đời**, không chỉ feature implementation.
2. **Dùng cùng scope, horizon và quality bar** khi so sánh các lựa chọn.
3. **Đào tạo và tuyển dụng là chi phí thật**, kể cả mentoring và vacancy.
4. **Giữ native ownership** cho lifecycle, permission, background, signing và native SDKs.
5. **QA matrix phải risk-based**, nhưng không bỏ security, offline integrity và accessibility.
6. **Một source không có nghĩa một build/release pipeline.**
7. **Plugin và vendor có recurring maintenance và exit costs.**
8. **Support/incident effort thuộc TCO**, không phải việc phát sinh ngoài kế hoạch.
9. **Break-even và sensitivity cần dùng số liệu thực**, không dùng tỷ lệ code share làm proxy.
10. **Cập nhật forecast bằng actuals** sau từng release và xem xét lại ADR.

**Kết luận:** So sánh chi phí đào tạo, tuyển dụng, kiểm thử và vận hành dài hạn phải bắt đầu từ **năng lực đội ngũ và phạm vi native integration**, sau đó cộng đủ delivery, QA, CI/signing, maintenance, support và exit cost trong cùng time horizon. Flutter hoặc React Native có thể giảm chi phí UI/domain khi team có kỹ năng phù hợp và sản phẩm cần interaction tương đồng; KMP logic-only có thể tận dụng Kotlin để chia sẻ business rules trong khi giữ native UI; KMP+Compose có thể tăng UI sharing nhưng cần thêm training, accessibility và iOS integration. Native riêng vẫn hợp lý khi OS-specific behavior là phần lớn sản phẩm hoặc cross-platform boundary làm tăng TCO. Với Delivery, một pilot chia sẻ validation/API/sync state machine, giữ camera, file storage, background scheduler và signing ở native, thường là cách đo chi phí thực tế trước khi mở rộng. **Quyết định tốt là lựa chọn có TCO minh bạch, owner đủ năng lực, QA evidence và đường thoát an toàn — không phải lựa chọn có phần trăm code share cao nhất.**

**Phạm vi thực hiện:** Đây là một bài Markdown đào tạo gồm mô hình TCO, bảng so sánh, ví dụ định lượng giả định, 48 tình huống TCO-01…TCO-48 và 20 bài tập có đáp án. **Chưa tạo project, chưa chạy Flutter/React Native/KMP builds, chưa ký/phát hành app, chưa chạy device farm và chưa thực hiện QA học thuật STEP 6.**

