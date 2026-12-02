# Giảm nguy cơ dependency confusion bằng nguồn và namespace có chủ đích

> **Chương:** Chuỗi cung ứng. **Học phần:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành, gồm hosted/proxy/group repository, Maven, npm, Docker registry, chính sách lưu giữ, quyền truy cập, CI/CD, sao lưu và xử lý sự cố.

## 1. Bài toán: package nội bộ có thể bị thay thế bởi package công khai

Một doanh nghiệp có thư viện riêng acme-payments-client, @acme/platform-config và com.acme.security:token-utils. Developer dùng Nexus group để lấy package nội bộ lẫn package công cộng. Một ngày, pipeline bất ngờ tải package cùng tên từ public registry. Package công khai có version cao hơn, nên resolver chọn nó theo quy tắc của package manager. Nếu package độc hại được cài, nó có thể chạy script lúc cài đặt, thay đổi build output hoặc đánh cắp credential CI.

Đây là **dependency confusion** (còn gọi là namespace confusion): kẻ tấn công đưa package có tên/namespace trùng hoặc gây nhầm lẫn với package nội bộ lên public registry, rồi lợi dụng cách cấu hình source, quy tắc chọn version hoặc thói quen cài package để làm client lấy nhầm package.

Nexus group giúp developer có một endpoint ổn định, nhưng bản thân group không bảo đảm package nội bộ luôn được ưu tiên. Từng package manager có cách phân giải source khác nhau: có client tìm trên nhiều nguồn, có client chọn theo source mapping, có client dùng namespace/scope, có client dựa vào URL module. Vì vậy, thiết kế nguồn và namespace phải đi cùng nhau.

Sau bài này, người học có thể:

1. Nhận diện dependency confusion, typosquatting và package import confusion.
2. Thiết kế namespace nội bộ có quyền sở hữu rõ ràng trong từng ecosystem.
3. Cấu hình hosted/proxy/group và routing để package nội bộ không bị lấy từ public source.
4. Dùng source mapping, scope mapping, module path và lockfile theo khả năng từng client.
5. Dùng Nexus Content Selectors để giới hạn quyền publish vào namespace được giao.
6. Hiểu phạm vi và điều kiện của Sonatype Repository Firewall Namespace Confusion Protection.
7. Kiểm thử bằng package trùng tên trong môi trường lab, xác minh source/digest và vận hành kiểm soát theo CI.

## 2. Dependency confusion hoạt động như thế nào?

Giả sử tổ chức sở hữu package nội bộ tên acme-payments-client, version 2.4.1, được publish vào Nexus hosted. Public registry chưa có package cùng tên. Kẻ tấn công có thể publish một package công khai cùng tên với version 99.0.0. Nếu client tìm cả public và private source rồi chọn version cao hơn, package của attacker có thể được chọn.

```mermaid
flowchart TD
    A["Build yêu cầu acme-payments-client"] --> B["Client có nhiều package source"]
    B --> P["Nexus hosted: 2.4.1"]
    B --> U["Public registry: 99.0.0 giả mạo"]
    P --> R["Resolver so sánh nguồn/version"]
    U --> R
    R --> X["Chọn package public không tin cậy"]
    X --> I["Package được restore/install vào build"]
    I --> C["Code hoặc script độc hại có cơ hội chạy"]
```

Ví dụ minh họa trường hợp resolver có thể chọn version cao từ public source. Hành vi thật phụ thuộc ecosystem, client, cấu hình repository và nguồn được công bố. Không phải mọi package manager đều chọn version cao xuyên qua mọi source; vì vậy phải kiểm tra hành vi client thực tế thay vì giả định group luôn ưu tiên hosted.

### 2.1. Ba kiểu nhầm lẫn thường gặp

| Kiểu tấn công | Cách xảy ra | Ví dụ |
| --- | --- | --- |
| **Namespace/dependency confusion** | Package public dùng tên/namespace nội bộ, có thể có version cao hơn | acme-payments-client xuất hiện trên public registry |
| **Typosquatting** | Package giả dùng tên gần giống package thật | reqeusts thay vì requests |
| **Package import confusion** | Developer cài tên import/module thay vì tên package thật | PyPI beautifulsoup4 được import bằng module bs4 |

Một tình huống liên quan là dependency substitution: pipeline hoặc cấu hình source thay đổi khiến cùng package ID được phân giải từ nguồn khác với nguồn đã phê duyệt.

### 2.2. Vì sao rủi ro tăng trong CI/CD?

CI thường có quyền truy cập cao hơn máy developer: repository deploy token, cloud credential, signing key, source control token hoặc quyền phát hành. Nếu package độc hại được thực thi trong build job, attacker có thể lấy bí mật hoặc can thiệp artifact được tạo ra.

Các thói quen làm tăng rủi ro:

- Dùng version range rộng hoặc dependency không pin.
- Khai báo nhiều public/private source mà không ràng buộc package ID.
- Cho package nội bộ dùng tên chung, không có namespace được tổ chức sở hữu.
- Cho developer hoặc CI publish package nội bộ lên cả private và public registry.
- Không khóa source trong lockfile hoặc không kiểm tra source metadata.
- Cấp credential publish rộng cho job chỉ cần restore/read.

## 3. Mô hình nguồn có chủ đích trong Nexus

Một mô hình cơ bản dùng ba loại repository:

```mermaid
flowchart TD
    D["Developer / CI"] --> G["Nexus group: team-maven-group"]
    G --> H["Hosted: team-maven-hosted"]
    G --> P["Proxy: maven-central-proxy"]
    P --> N["Public upstream"]
    CI["Protected publisher job"] --> H
```

- **Hosted:** nguồn chính thức của package do tổ chức sở hữu.
- **Proxy:** nguồn lấy package công cộng đã qua chính sách và cache.
- **Group:** endpoint cho consumer, hợp nhất hosted và proxy.
- **Publisher:** publish vào hosted; writable group chỉ dùng khi đã được thiết kế, phân quyền và kiểm thử rõ.

Mỗi ecosystem có cấu hình source riêng. Không dùng một URL group chung cho mọi format hoặc giả định group member order giải quyết mọi xung đột package.

### 3.1. Hosted và proxy không cùng vai trò

| Thuộc tính | Hosted nội bộ | Proxy công cộng |
| --- | --- | --- |
| Owner package | Team/sản phẩm nội bộ | Maintainer upstream |
| Ai được publish | CI/team được giao | Không publish package nội bộ tại đây |
| Nguồn dữ liệu | Pipeline phát hành nội bộ | Remote registry |
| Credential | Quyền deploy có giới hạn | Consumer thường chỉ cần read |
| Retention | Theo release/rollback/compliance | Theo cache/cleanup policy |
| Namespace | Thuộc quyền sở hữu nội bộ | Phải kiểm tra để tránh trùng namespace nội bộ |

Không tạo hosted repository riêng cho từng package nếu điều đó gây hàng trăm repository khó vận hành. Có thể dùng repository theo team/product và Content Selector để phân chia namespace write. Với nội dung cần private read riêng biệt, ưu tiên repository có ACL riêng thay vì một selector deny phức tạp.

### 3.2. Group không phải chính sách ưu tiên package phổ quát

Group repository hợp nhất các member. Cách group trả component và cách package manager chọn version/source còn phụ thuộc format. Ví dụ, group có thể trả cùng path theo thứ tự member, trong khi npm/NuGet/Maven client có semantics riêng khi hỏi metadata hoặc phân giải package.

Trước khi triển khai:

1. Xác định client/version thực tế trên developer machine và CI.
2. Xác nhận hosted/proxy nằm trong group theo đúng policy.
3. Thử package ID có mặt ở cả hosted và public proxy trong lab.
4. Ghi lại version, source URL và digest/hash mà client thực sự tải.
5. Chỉ cho release job dùng hosted endpoint để publish.

Không coi việc đặt hosted đứng đầu group là biện pháp duy nhất chống dependency confusion. Cần kết hợp namespace, source mapping/routing và kiểm thử resolver.

## 4. Thiết kế namespace nội bộ theo ecosystem

Namespace phải được chọn trước khi package được publish rộng rãi. Dùng prefix/scope có thể chứng minh quyền sở hữu và kiểm soát publish.

| Ecosystem | Dạng namespace/package ID | Ví dụ nội bộ |
| --- | --- | --- |
| Maven | Group ID | com.acme.payments:client-sdk |
| npm | Scope | @acme/payments-client |
| NuGet | Prefix Package ID | Acme.Payments.Client |
| PyPI | Project name đã chuẩn hóa | acme-payments-client |
| Go Modules | Module path/domain | git.example.internal/acme/payments/client |
| Cargo | Crate name hoặc registry/index | acme-payments-client trong private registry |
| Docker/OCI | Registry + repository path | nexus.example.internal/docker-hosted/acme/payments-api |

### 4.1. Quy tắc đặt namespace

- Chọn prefix thuộc quyền kiểm soát của tổ chức: com.acme, @acme, Acme.*, domain Git nội bộ hoặc private registry.
- Ghi danh sách namespace và owner trong catalog nội bộ.
- Chỉ cấp quyền publish namespace cho team sở hữu.
- Không tái sử dụng tên package công cộng phổ biến cho package nội bộ nếu ecosystem có cơ chế namespace rõ ràng.
- Không cho developer tự tạo package trong namespace của team khác.
- Quy định quy trình đổi tên/di chuyển namespace; package cũ có thể còn trong cache, lockfile hoặc artifact đã phát hành.
- Bảo đảm namespace không phụ thuộc tên nhân viên, sprint hoặc môi trường tạm.

Namespace chỉ có tác dụng khi được kiểm soát. Prefix trên package name nhưng bất kỳ ai cũng có quyền publish vào đó không tạo ranh giới tin cậy.

### 4.2. Maven: groupId là namespace chính

Với Maven, groupId thường là namespace thể hiện tổ chức/domain:

```xml
<groupId>com.acme.payments</groupId>
<artifactId>client-sdk</artifactId>
<version>2.4.1</version>
```

Giới hạn quyền deploy hosted theo group path, ví dụ com/acme/payments/. Khi Repository Firewall bảo vệ Maven namespace, Sonatype sử dụng Maven **groupId**; không dùng artifactId đơn lẻ làm namespace.

Đối với Maven mirror, cấu hình repository manager làm điểm truy cập thống nhất. Tránh khai báo public repository tùy ý trong từng POM khiến build đi vòng qua Nexus.

### 4.3. npm: dùng scope tổ chức

Package nội bộ nên có scope:

```json
{
  "name": "@acme/payments-client",
  "version": "2.4.1",
  "publishConfig": {
    "registry": "https://nexus.example.internal/repository/npm-hosted/"
  }
}
```

Consumer có thể dùng mapping:

```ini
registry=https://nexus.example.internal/repository/npm-group/
@acme:registry=https://nexus.example.internal/repository/npm-group/
```

Package @acme/* đi qua registry được chỉ định cho scope. Một scope chỉ ánh xạ tới một registry trong npm client; registry có thể phục vụ nhiều scope. Chỉ dùng scope tổ chức kiểm soát và giới hạn quyền publish theo scope. Xem [npm scopes](https://docs.npmjs.com/about-scopes/) và [Associating a scope with a registry](https://docs.npmjs.com/cli/using-npm/scope/).

### 4.4. NuGet: Package Source Mapping

NuGet 6.0 trở lên hỗ trợ Package Source Mapping để ràng buộc package ID/pattern vào source. Ví dụ:

```xml
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <packageSources>
    <clear />
    <add key="NexusGroup"
         value="https://nexus.example.internal/repository/nuget-group/index.json" />
    <add key="nuget.org"
         value="https://api.nuget.org/v3/index.json" />
  </packageSources>
  <packageSourceMapping>
    <packageSource key="NexusGroup">
      <package pattern="Acme.*" />
      <package pattern="Contoso.Internal.*" />
    </packageSource>
    <packageSource key="nuget.org">
      <package pattern="Microsoft.*" />
      <package pattern="Newtonsoft.Json" />
      <package pattern="Serilog" />
    </packageSource>
  </packageSourceMapping>
</configuration>
```

Mọi package, kể cả dependency bắc cầu, phải match một pattern. ID chính xác có ưu tiên cao hơn prefix; prefix dài hơn có ưu tiên hơn prefix ngắn; wildcard * có ưu tiên thấp nhất. Nếu cùng ID pattern nằm ở nhiều nguồn, NuGet có thể tải từ bất kỳ nguồn nào trong các nguồn đó; tránh cấu hình như vậy trừ khi mọi source đều được tin cậy. Xem [Microsoft Package Source Mapping](https://learn.microsoft.com/en-us/nuget/consume-packages/package-source-mapping).

### 4.5. Python/PyPI: tên project không tạo namespace an toàn

PyPI project name không có scope kiểu npm. Chọn prefix nội bộ có quy ước, chỉ publish package nội bộ vào private hosted/index, cấu hình pip dùng một index Nexus được quản trị và pin version/hash khi quy trình hỗ trợ.

Không coi thứ tự index là biện pháp bảo vệ. Khi cùng project name có mặt ở nhiều index, pip có thể chọn ứng viên phù hợp nhất theo version. Không dùng package import name làm bằng chứng tên project PyPI giống nhau; import name và distribution name có thể khác.

### 4.6. Go, Cargo và Docker

**Go Modules:** dùng module path thuộc domain tổ chức hoặc VCS nội bộ, ví dụ git.example.internal/acme/payments/client. Kiểm soát domain/DNS/VCS mapping và GOPROXY; ghi rõ private module pattern trong GOPRIVATE/GONOSUMDB theo policy. Không chuyển private module path sang public proxy nếu chưa được phép.

**Cargo:** chọn private registry/index và cấu hình source replacement cho client; quy định crate naming và quyền publish. Cargo crate name không có organization scope như npm.

**Docker/OCI:** dùng registry host và repository path có namespace team/product, ví dụ nexus.example.internal/docker-hosted/acme/payments-api. Không dùng tag latest làm định danh bất biến; pin digest trong deployment manifest. Namespace Confusion Protection của Repository Firewall hiện không áp dụng cho Docker; phải dùng naming, quyền push, source và digest policy riêng.

## 5. Ràng buộc source: không để client tự chọn nguồn tùy ý

### 5.1. Một endpoint được quản trị cho mỗi luồng tiêu thụ

- Developer/CI restore từ Nexus group endpoint đã được tổ chức phê duyệt.
- Public proxy chỉ truy cập upstream được phép.
- Hosted chứa package nội bộ.
- POM, package manifest, nuget.config, .npmrc, pip config và pipeline không tự thêm public source ngoài quy định.
- Chỉ release job có token publish vào hosted.

Một endpoint giúp thay đổi upstream/cache/routing tập trung và dễ audit. Tuy nhiên endpoint đơn không tự loại dependency confusion nếu registry manager vẫn phân giải package trùng namespace từ public member. Cần source mapping/namespace protection và thử nghiệm với package ID xung đột.

### 5.2. Maven mirror

```xml
<settings>
  <mirrors>
    <mirror>
      <id>nexus-all</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-all/</url>
    </mirror>
  </mirrors>
</settings>
```

Mirror * ép repository request phù hợp qua endpoint này. Endpoint Nexus phải có member/upstream và quyền đúng; không đặt public repository trực tiếp trong project. Nếu tách private/public repository, dùng settings/mirror/routing có kiểm soát và kiểm tra effective POM/settings.

### 5.3. npm registry và scope

Trong project .npmrc:

```ini
registry=https://nexus.example.internal/repository/npm-group/
@acme:registry=https://nexus.example.internal/repository/npm-group/
```

Không để scope @acme trỏ public registry. Credential trong .npmrc phải scope theo URI; không commit token.

### 5.4. NuGet mapping và Python index

Đặt nuget.config ở root solution, dùng clear, khai báo đúng nguồn và Package Source Mapping. Kiểm tra top-level và transitive dependency. Microsoft nêu mapping áp dụng khi NuGet tải package trong restore/install/update, không áp dụng cho một số metadata command như dotnet package add và dotnet list package --outdated; các lệnh đó có thể gửi package ID tới mọi configured source. Mapping không thay thế egress control hoặc kiểm soát metadata query.

Với pip, cấu hình một index Nexus được quản trị:

```ini
[global]
index-url = https://nexus.example.internal/repository/pypi-group/simple
```

Không mặc định thêm public index bằng extra-index-url để fallback. Khi cùng project name có mặt ở nhiều index, resolver có thể chọn ứng viên phù hợp nhất mà không xem index đầu tiên là nguồn ưu tiên tuyệt đối. Dùng một group/index có policy, kiểm soát namespace và pin version/hash.

## 6. Content Selectors: cấp quyền publish theo namespace

Source mapping quyết định **client được tìm package ở nguồn nào**. Nexus RBAC quyết định **ai được phép publish/read/delete ở repository nào**. Hai lớp bổ sung nhau.

Giả sử team Payments và team Identity dùng chung Maven hosted repository. Có thể tạo Content Selector theo path namespace rồi gắn selector vào privilege write cho team:

```text
format == "maven2" and path =^ "/com/acme/payments/"
```

Team Payments nhận privilege write có selector này. Team Identity nhận selector cho /com/acme/identity/. Kiểm tra biểu thức với Preview trong UI và xác nhận quyền rộng khác không vô tình cho phép write ngoài namespace.

Content Selector giới hạn nội dung theo repository path/namespace. Sonatype khuyến nghị dùng selector chủ yếu để phân quyền **write** trong namespace; với read, tốt hơn là chuyển nội dung cần bảo vệ vào hosted repository riêng và giới hạn quyền trên repository đó. Privilege khác hoặc selector rộng có thể vẫn cấp quyền; selector không tự thu hồi quyền đã cấp nơi khác.

Với group repository, privilege trên group có thể mở đường truy cập tới component ở member repository mà người dùng không có quyền trực tiếp trên member. Kiểm tra group ACL bằng request thực tế. Docker format cần lưu ý riêng về content selectors. Xem [Content Selectors](https://help.sonatype.com/en/content-selectors.html).

## 7. Sonatype Namespace Confusion Protection

Repository Firewall có tính năng Namespace Confusion Protection để xác định namespace proprietary và chặn component trùng namespace khi được tải qua proxy repository được bảo vệ.

### 7.1. Cơ chế khái quát

1. Chọn hosted repository chứa component nội bộ.
2. Đánh dấu hosted repository là **Proprietary Components** nếu toàn bộ nội dung trong đó thực sự thuộc sở hữu tổ chức.
3. Repository Firewall thu thập namespace từ hosted repository đã chọn.
4. Namespace được đồng bộ sang IQ Server và dùng để đánh giá component từ external proxy repositories được Firewall bảo vệ.
5. Policy Security-Namespace Conflict được đặt thành Fail ở Proxy stage để chặn component có namespace xung đột.

| Format | Namespace Firewall sử dụng |
| --- | --- |
| Maven | Group ID |
| npm scoped package | Scope |
| npm unscoped package | Component name |
| PyPI | Component/project name |
| Các format khác | Theo quy tắc format và hỗ trợ Firewall |

Đặc biệt với Maven, Sonatype dùng **groupId**, không dùng artifactId đơn lẻ làm namespace. Nếu hosted chứa cả package nội bộ lẫn open-source, không đánh dấu toàn repository là proprietary tùy tiện; chọn repository được phân loại đúng để tránh false positive.

### 7.2. Các bước cấu hình ở Nexus/IQ

1. Đăng nhập Nexus với quyền quản trị repository.
2. Mở Repositories và chọn hosted repository chứa package proprietary.
3. Đánh dấu **Proprietary Components**.
4. Lưu repository.
5. Trong Repository Firewall guided/manual setup, chọn hosted repositories làm nguồn namespace.
6. Xác nhận public proxy cần bảo vệ đã kết nối Firewall.
7. Kiểm tra policy Security-Namespace Conflict có action Fail ở Proxy stage.
8. Thử package public có namespace trùng trong lab và xác nhận bị quarantine/block.

Sonatype nêu namespace được đồng bộ qua scheduled task, mặc định chạy mỗi hai giờ. Sau khi đánh dấu proprietary repository, chờ sync hoàn tất hoặc kiểm tra trạng thái Firewall trước khi kết luận policy chưa hoạt động.

### 7.3. Giới hạn và điều kiện phiên bản/license

- Tính năng phụ thuộc edition/license Repository Firewall, kết nối IQ Server và phiên bản tương thích.
- Tài liệu Sonatype hiện hành ghi chức năng áp dụng cho proxy repository được Repository Firewall hỗ trợ, **ngoại trừ Docker và Hugging Face**.
- Docker không được bảo vệ bởi tính năng namespace confusion này; đặt namespace, quyền push, source và digest policy riêng.
- Format hoặc upstream ngoài danh sách hỗ trợ không tự động được bảo vệ.
- Phiên bản tối thiểu của Nexus Repository/IQ Server khác nhau theo tính năng; kiểm tra feature matrix và release documentation trước rollout.

Namespace Confusion Protection là lớp tăng cường. Nó không thay thế namespace governance, source mapping, lockfile, RBAC, proxy allowlist hay kiểm tra release.

## 8. Kiểm soát version và nguồn trong lockfile

Ngay cả khi source được thiết kế đúng, build vẫn cần dependency resolution tái lập.

### 8.1. Pin version và lock dependency graph

- Tránh version range rộng với package nội bộ, ví dụ *, latest hoặc range không có upper bound.
- Dùng lockfile phù hợp ecosystem: Maven dependency management/enforcer và checksum policy; npm package-lock; NuGet packages.lock.json; pip requirements/lock có hash; Go go.sum; Cargo Cargo.lock.
- Với release build, bật chế độ frozen/locked tương ứng để client không tự cập nhật graph.
- Review diff lockfile như code; package version/source thay đổi phải có lý do và người duyệt.
- Không bỏ qua checksum/hash mismatch để làm build xanh.

Lockfile giúp cố định version và graph, nhưng không tự chứng minh source là tin cậy. Nếu lockfile ban đầu đã ghi package độc hại hoặc registry/source bị thay đổi, build vẫn có thể tái lập package sai. Kết hợp nguồn đã kiểm soát và checksum/provenance.

### 8.2. Ghi nhận source thực tế

| Trường | Ví dụ |
| --- | --- |
| Package ID | @acme/payments-client |
| Version | 2.4.1 |
| Source repository | npm-group |
| Registry URL | https://nexus.example.internal/repository/npm-group/ |
| Package digest/hash | SHA-512 hoặc SHA-256 theo ecosystem |
| Lockfile revision | Git commit có package-lock.json |
| Build identity | CI pipeline ID/commit SHA |

Không chỉ dựa vào tên source do người dùng đặt trong config; kiểm tra URL thật và log request. Với cache sạch, xác nhận package được tải từ Nexus proxy/hosted theo đúng mapping.

## 9. Chặn publish namespace trái phép

Dependency confusion có thể xảy ra do attacker publish package lên public registry. Tổ chức cần kiểm soát ai được publish package nội bộ và cách developer đóng góp package mới.

### 9.1. Publisher identity riêng

- Consumer chỉ có read/browse trên group.
- Team publisher có add/edit đúng hosted repository hoặc namespace selector.
- CI release service account chỉ có quyền deploy vào repo/package namespace cần thiết.
- Developer không dùng admin token để publish.
- Token không dùng chung giữa team; có owner, rotation và quy trình thu hồi.
- Pipeline untrusted từ fork/PR bên ngoài không được truy cập publish secret.

### 9.2. Quy trình cấp namespace

1. Team đăng ký package ID, namespace, owner và ecosystem trong catalog.
2. Platform/security xác nhận namespace thuộc quyền kiểm soát tổ chức.
3. Cấp quyền publish cho team/CI đúng namespace.
4. Thiết lập hosted/source mapping và Firewall proprietary namespace nếu có.
5. Thử package ID trùng trên public registry trong lab.
6. Công bố cách consumer import/install và nguồn được phép.
7. Review package không còn owner, namespace trùng hoặc package chưa phát hành chính thức.

Namespace phải được đưa vào config, policy, quyền và test của pipeline; chỉ thông báo tên package là chưa đủ.

## 10. Kiểm thử dependency confusion trong lab

Chỉ thử trên package vô hại và repository thử nghiệm; không phát hành package mạo danh vào public registry đang hoạt động.

### 10.1. Kịch bản package nội bộ trùng tên public

| Nguồn | Package | Version | Nội dung |
| --- | --- | --- | --- |
| Nexus hosted | acme-demo-private | 1.0.0 | Marker SOURCE=INTERNAL |
| Public test feed/local mock | acme-demo-private | 99.0.0 | Marker SOURCE=PUBLIC-TEST |

Không dùng package có script độc hại. Mục tiêu là quan sát resolver chọn nguồn/version nào.

### 10.2. Thực hiện kiểm thử

1. Tạo hosted và proxy/group lab độc lập production.
2. Publish package nội bộ acme-demo-private:1.0.0 vào hosted.
3. Tạo public mock feed có cùng package ID nhưng version cao hơn.
4. Cấu hình client theo đúng cách team đang dùng.
5. Xóa cache client hoặc dùng global package cache mới.
6. Chạy restore/install và lưu log source URL, version, hash và package marker.
7. Thử lại sau khi bật namespace/source mapping/routing control đã thiết kế.
8. Xác nhận client nhận package nội bộ đúng nguồn; package public xung đột bị chặn hoặc không được tìm ở source đó.
9. Thử package tên gần giống để đánh giá typosquatting detection/process review.
10. Ghi kết quả cho từng ecosystem và version client.

Không kết luận kiểm soát đã hoạt động chỉ vì package có sẵn trong cache. Phải chạy cache sạch và quan sát request thực sự đi tới registry.

### 10.3. Kiểm thử NuGet Package Source Mapping

1. Dùng NuGet 6.0+ và nuget.config ở root solution.
2. Map prefix nội bộ, ví dụ Acme.*, vào NexusGroup.
3. Map package public đã duyệt vào nguồn public được phép.
4. Bảo đảm mọi dependency bắc cầu có mapping.
5. Xóa global packages cache cho test và chạy restore locked.
6. Thử package ID có trong hai source; xác nhận mapping không để NuGet chọn source ngoài policy.
7. Kiểm tra metadata command riêng vì Package Source Mapping chỉ lọc source khi tải package trong restore/install/update; metadata query có giới hạn riêng.

### 10.4. Kiểm thử Namespace Confusion Protection

Nếu edition/license hỗ trợ Repository Firewall:

1. Đánh dấu hosted repository chứa package proprietary.
2. Chờ namespace đồng bộ vào IQ Server.
3. Đảm bảo policy Security-Namespace Conflict fail ở Proxy stage.
4. Request package từ public proxy có namespace xung đột.
5. Kiểm tra quarantine/blocked result, component name, policy reason và log.
6. Thử package namespace khác để bảo đảm không chặn nhầm.

## 11. Giám sát và ứng phó

| Tín hiệu | Điều có thể xảy ra | Hành động |
| --- | --- | --- |
| Package nội bộ xuất hiện từ public proxy | Namespace confusion hoặc đăng ký tên thiếu kiểm soát | Chặn component, điều tra owner và nguồn |
| Version public cao bất thường trùng package nội bộ | Package confusion attempt | Kiểm tra metadata, thời điểm publish, upstream owner |
| Package ID/source thay đổi trong lockfile | Dependency substitution hoặc nâng cấp có chủ đích | Review diff, source URL, hash và commit |
| Publisher token dùng ngoài pipeline | Credential bị lộ hoặc quyền quá rộng | Revoke/rotate token, rà audit log |
| Firewall quarantine package namespace trùng | Namespace conflict detection | Xác nhận package nội bộ hay false positive; không release mù |
| Client request public registry trực tiếp | Source config/mirror không áp dụng hoặc metadata command bypass | Kiểm tra egress, client config và pipeline |
| Package có nhiều owner/namespace mơ hồ | Governance thiếu | Chốt owner, chuyển namespace hoặc repository |

Khi nghi ngờ dependency confusion:

1. Dừng promote/release của build bị ảnh hưởng.
2. Lưu lockfile, restore log, package file, source URL, digest và CI identity.
3. Xác định package thực tế được tải từ hosted hay proxy/public source.
4. Cách ly package suspect trong proxy policy/quarantine theo công cụ đang dùng.
5. Rà build/deployment đã sử dụng package đó, kể cả cache.
6. Thu hồi credential CI nếu package có thể đã chạy trong môi trường chứa secret.
7. Sửa namespace/source mapping/routing/permission và tạo version đúng.
8. Rebuild từ cache sạch, so hash/provenance và chỉ phát hành sau security review.
9. Ghi incident, root cause, affected products và biện pháp ngăn tái diễn.

Không xóa proxy package đã dùng trong build đang chạy mà không đánh giá ảnh hưởng tái lập. Giữ evidence và phục vụ điều tra ngay cả khi cần quarantine/block download package mới.

## 12. Bài thực hành: thiết kế namespace và source policy cho một team

**Bối cảnh:** Team Acme có package nội bộ cho Maven, npm, NuGet và Python. Public upstream phải được cache qua Nexus. Team muốn developer/CI dùng endpoint được quản trị và không thể vô tình publish package nội bộ sang public registry.

### Thực hiện

1. **Inventory:** liệt kê package ID, version, ecosystem, owner, repository source và consumer.
2. **Namespace:** chọn Maven groupId com.acme.*, npm scope @acme, NuGet prefix Acme.*, Python prefix có owner rõ.
3. **Repository:** xác định hosted/proxy/group cho từng format; ghi endpoint và member.
4. **Routing:** cấu hình Maven mirror, npm scope mapping, NuGet Package Source Mapping và pip index policy.
5. **RBAC:** consumer có read; publisher có write vào hosted/namespace được giao; public proxy không nhận publish nội bộ.
6. **Content Selector:** tạo selector cho Maven path com/acme/...; preview và kiểm tra quyền ghi bằng user của hai team.
7. **Lockfile:** bật cơ chế khóa dependency phù hợp; review source/hash trong CI.
8. **Firewall nếu có license:** đánh dấu hosted proprietary, đồng bộ namespace và đặt policy fail ở Proxy stage.
9. **Collision test:** tạo package cùng ID ở mock public feed với version cao; restore trên cache sạch và xác nhận package nội bộ không bị thay thế.
10. **Negative test:** thử publish namespace team khác bằng token hiện tại; request phải bị từ chối.
11. **CI test:** restore bằng read-only identity, publish bằng protected publisher job; xác nhận PR/fork job không có publish secret.
12. **Evidence:** lưu package config, role/selector, lockfile diff, request log, package hash và test result.

### Phiếu nghiệm thu

| Mã | Điều kiện PASS | Bằng chứng |
| --- | --- | --- |
| NSC-01 | Namespace nội bộ có owner và prefix rõ | Catalog/package inventory |
| NSC-02 | Hosted/proxy/group được tách đúng vai trò | Repository config và sơ đồ |
| NSC-03 | Developer/CI dùng endpoint được quản trị | Maven/npm/NuGet/Python config |
| NSC-04 | Package nội bộ được map vào source nội bộ | Mapping/routing và clean-cache restore |
| NSC-05 | Team không thể publish namespace team khác | Negative permission test |
| NSC-06 | Lockfile/version/hash được kiểm soát | Lockfile và build record |
| NSC-07 | Public package trùng tên không thay package nội bộ | Collision test với version cao |
| NSC-08 | Format không được Firewall hỗ trợ có kiểm soát riêng | Registry path/RBAC/digest policy |
| NSC-09 | Namespace Confusion Protection hoạt động nếu có license | Quarantine/policy evaluation log |
| NSC-10 | Có runbook xử lý dependency confusion | Incident procedure và owner |

**Câu hỏi tự kiểm tra:** Vì sao Nexus group không tự giải quyết dependency confusion cho mọi ecosystem? Namespace Maven khác npm và PyPI ở đâu? Source Mapping của NuGet có lọc metadata query không? Vì sao pip extra-index-url có thể tạo rủi ro source selection? Content Selector nên dùng chủ yếu để cấp loại quyền nào? Repository Firewall lấy proprietary namespace từ đâu? Tại sao Maven dùng groupId thay vì artifactId? Những format nào không được Namespace Confusion Protection hỗ trợ hiện nay? Vì sao cần test với cache sạch?

Người học đạt yêu cầu khi thiết kế namespace thuộc quyền kiểm soát tổ chức, cấu hình source có chủ đích cho từng client, giới hạn publisher theo namespace và chứng minh package nội bộ không bị thay bởi package public trùng tên.

## 13. Tài liệu tham khảo chính thức

- [Sonatype — Namespace Confusion Protection](https://help.sonatype.com/en/namespace-confusion-protection.html): dependency confusion, namespace theo ecosystem, hosted proprietary và giới hạn format.
- [Sonatype — Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html): repository architecture, namespace, quyền và Content Selector.
- [Sonatype — Content Selectors](https://help.sonatype.com/en/content-selectors.html): selector theo path/namespace và best practices cho read/write.
- [Sonatype — Repository Firewall](https://help.sonatype.com/en/repository-firewall.html): edition/license, phiên bản và format được hỗ trợ.
- [Sonatype — Namespace Confusion Protection in Firewall Enterprise](https://help.sonatype.com/en/namespace-confusion-protection-in-firewall-enterprise.html): đăng ký namespace và policy ở proxy stage.
- [Microsoft — Package Source Mapping](https://learn.microsoft.com/en-us/nuget/consume-packages/package-source-mapping): mapping package ID vào source, precedence và giới hạn metadata query.
- [npm — About scopes](https://docs.npmjs.com/about-scopes/): scope làm namespace package và tránh trùng tên.
- [npm — Associating a scope with a registry](https://docs.npmjs.com/cli/using-npm/scope/): ánh xạ scope tới registry.
