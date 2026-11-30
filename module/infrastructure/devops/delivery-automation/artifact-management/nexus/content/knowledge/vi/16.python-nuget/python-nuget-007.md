# Cấu hình nguồn gói, xác thực và xuất bản gói .NET

> **Chương:** Python và NuGet. **Học phần:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành, gồm hosted/proxy/group repository, Maven, npm, Docker, quyền truy cập, CI/CD, sao lưu và xử lý sự cố.

## 1. Bài toán và mục tiêu

Một nhóm .NET duy trì thư viện nội bộ như Acme.Payments.Contracts và Acme.Platform.Logging, đồng thời dùng package công cộng từ nuget.org. Nhóm nền tảng muốn developer và CI restore qua một endpoint Nexus thống nhất, package công cộng được cache qua proxy, package nội bộ được lưu trong hosted, consumer chỉ đọc theo quyền được cấp, và pipeline phát hành có quyền push riêng.

Trong hệ sinh thái .NET, file NuGet.Config hoặc nuget.config khai báo package source, credential và quy tắc phân giải. Các lệnh dotnet restore, dotnet build, Visual Studio NuGet Package Manager và dotnet nuget push đều có thể sử dụng cấu hình này.

Sau bài này, người học có thể:

1. Phân biệt NuGet hosted, proxy và group; chọn endpoint cho restore/publish.
2. Tạo nuget.config có packageSources, clear và URL V3 đúng.
3. Cấu hình credential qua environment variable/secret provider, không commit secret.
4. Dùng dotnet nuget, dotnet restore, dotnet pack và dotnet nuget push.
5. Áp dụng Package Source Mapping để giới hạn package ID vào nguồn tin cậy.
6. Đối chiếu package/version/hash và xử lý lỗi 401/403/404/409/502/TLS.

Hostname, repository và package trong bài là ví dụ. Thay bằng Nexus URL và tên repository thực tế; dùng HTTPS ở production.

## 2. NuGet và ba loại repository Nexus

NuGet là package manager cho .NET. File .nupkg chứa metadata, assemblies, dependency và các file được đóng gói; .snupkg là package symbol bổ sung, thường chứa portable PDB để debugging.

| Loại repository | Chức năng | Ví dụ |
| --- | --- | --- |
| **Hosted** | Lưu package do tổ chức phát hành | nuget-hosted |
| **Proxy** | Truy cập feed bên ngoài và cache theo yêu cầu | nuget.org-proxy |
| **Group** | Hợp nhất NuGet hosted/proxy/group thành endpoint | nuget-group |

```mermaid
flowchart TD
    C["Developer / CI consumer"] --> N["NuGet client"]
    N --> G["Nexus nuget-group (restore)"]
    G --> H["nuget-hosted (private packages)"]
    G --> P["nuget.org-proxy (public cache)"]
    P --> U["api.nuget.org"]
    R["Protected release job"] --> W["Nexus nuget-hosted (push)"]
```

- **Restore:** consumer truy cập group để phân giải package nội bộ và công cộng.
- **Proxy:** Nexus tải package từ nuget.org khi có request, rồi cache theo chính sách.
- **Hosted:** nơi ghi nhận package nội bộ đã phát hành.
- **Group:** cung cấp endpoint đọc chung; không tự chứa package chưa publish/cache.

Nexus hỗ trợ NuGet V2/V3, NuGet CLI, Visual Studio và .NET CLI. Từ Nexus Repository 3.95.0, tài liệu Sonatype nêu hỗ trợ .snupkg và symbol server theo Microsoft SymSrv/SSQP; kiểm tra version/edition instance trước khi dùng tính năng này. Xem [NuGet Repositories](https://help.sonatype.com/en/nuget-repositories.html).

## 3. Chọn đúng URL NuGet V3

Với NuGet V3, URL source phải kết thúc bằng /index.json:

| Repository | URL V3 minh họa | Mục đích |
| --- | --- | --- |
| Group | https://nexus.example.internal/repository/nuget-group/index.json | Restore package nội bộ và công cộng |
| Hosted | https://nexus.example.internal/repository/nuget-hosted/index.json | Push package nội bộ |
| Proxy | https://nexus.example.internal/repository/nuget.org-proxy/index.json | Cache nuget.org |

**Không bỏ /index.json khi cấu hình V3.** Nếu chỉ trỏ tới root group, NuGet client có thể nhận diện nhầm V2 (OData); với group repository, protocol mismatch có thể gây 502. Dùng URL V3 có /index.json theo hướng dẫn Sonatype. Xem [Configure NuGet With Nexus](https://help.sonatype.com/en/configure-nuget-with-nexus.html).

| Giao thức | URL thường gặp | Ghi chú |
| --- | --- | --- |
| V3 | https://host/repository/nuget-group/index.json | Service index JSON, phù hợp client hiện đại |
| V2 | https://host/repository/nuget-group | OData endpoint khi client/feed yêu cầu V2 |

Đừng thêm /api/v2/package vào URL V3 hoặc dùng root group URL thay cho /index.json. NuGet client khám phá resource push từ service index theo giao thức đã chọn.

## 4. Vị trí và phạm vi nuget.config

NuGet đọc nhiều file cấu hình theo phạm vi machine-wide, user-level và directory/project-level. Các file được gộp; cấu hình gần project hơn có thể ghi đè giá trị trước. Một package source có thể xuất hiện dù project không khai báo nếu user config đã thêm nó.

| Phạm vi | Vị trí phổ biến |
| --- | --- |
| User Windows | %AppData%\\NuGet\\NuGet.Config |
| User Linux/macOS | ~/.nuget/NuGet/NuGet.Config |
| Project/solution | nuget.config ở root repository/solution |
| Cấu hình tường minh | --configfile <path> |

Microsoft khuyến nghị đặt nuget.config trong root repository để mọi người restore với cùng nguồn. Dùng <clear /> trong <packageSources> nếu muốn loại source kế thừa và chỉ dùng nguồn đã khai báo. Xem [nuget.config reference](https://learn.microsoft.com/en-us/nuget/reference/nuget-config-file).

### 4.1. File project cho restore qua Nexus group

Ví dụ nuget.config có thể commit vì chỉ chứa URL không bí mật:

```xml
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <packageSources>
    <clear />
    <add key="NexusGroup"
         value="https://nexus.example.internal/repository/nuget-group/index.json" />
  </packageSources>
</configuration>
```

NexusGroup là **key định danh package source**; key này được dùng khi khai báo credential. Nó không bắt buộc giống repository name nuget-group trong URL.

### 4.2. Khi cần giữ nuget.org trực tiếp

```xml
<configuration>
  <packageSources>
    <clear />
    <add key="NexusGroup"
         value="https://nexus.example.internal/repository/nuget-group/index.json" />
    <add key="nuget.org"
         value="https://api.nuget.org/v3/index.json" />
  </packageSources>
</configuration>
```

Mô hình này cho phép client có nhiều nguồn; nó không bảo đảm mọi package đi qua Nexus. Nếu policy yêu cầu tập trung nguồn tải, chỉ khai báo group hoặc dùng Package Source Mapping. Khi group đã proxy nuget.org, thường không cần thêm nuget.org trực tiếp.

## 5. User token và NuGet API key

Nexus hỗ trợ xác thực NuGet bằng username/password, user token và NuGet API key. Sonatype khuyến nghị dùng API token thay cho mật khẩu tài khoản thông thường.

| Cơ chế | Dùng khi nào | Ghi chú |
| --- | --- | --- |
| **Nexus user token** | .NET CLI (dotnet) kết nối source có auth | Token name làm username, pass code làm password |
| **NuGet API key** | NuGet API-key feature/nuget.exe setapikey | Cần bật NuGet API-Key Realm và privilege nx-apikey-all |
| **Credential provider** | Feed có provider tương thích | Tránh lưu secret trong config |

**Phân biệt quan trọng:** Sonatype ghi rõ .NET CLI không hỗ trợ trực tiếp setapikey như nuget.exe; dotnet CLI sử dụng **Nexus user tokens** để xác thực với NuGet sources. Với NuGet CLI cổ điển, API key có thể được thiết lập bằng nuget setapikey khi realm/privilege tương ứng được bật. Xem [Configure NuGet With Nexus](https://help.sonatype.com/en/configure-nuget-with-nexus.html).

### 5.1. Cấp user token

Người dùng Nexus đã có tài khoản và role phù hợp:

1. Đăng nhập My Account.
2. Mở User Token/Access User Token theo giao diện Nexus.
3. Lấy token name (username code) và token pass code.
4. Lưu chúng trong secret manager của developer/CI.
5. Cấp token read cho consumer; publisher dùng token có quyền deploy vào hosted.

User token là bí mật. Không đưa token vào project config, source control, shell history hoặc build log. Nếu token bị lộ, thu hồi/tạo lại theo quy trình quản trị Nexus và cập nhật secret ở runner liên quan.

### 5.2. NuGet API key và realm

Muốn dùng API key của Nexus, quản trị viên bật NuGet API-Key Realm; user cần privilege nx-apikey-all; người dùng lấy key trong My Account → NuGet API Key → Access API Key. Khi key được regenerate, key cũ mất hiệu lực.

Với NuGet CLI:

```powershell
nuget setapikey <NUGET_API_KEY> -Source https://nexus.example.internal/repository/nuget-hosted/
```

Không đưa API key thật vào command history. Với dotnet CLI, dùng Nexus user token trong cấu hình source; không dựa vào nuget setapikey để thiết lập credential cho dotnet. Quyền quản lý API key khác với quyền deploy package lên hosted.

## 6. Đưa credential vào config mà không commit secret

### 6.1. Environment variable macro trong nuget.config

NuGet hỗ trợ macro dạng %VARIABLE_NAME% trong giá trị cấu hình; cú pháp này dùng trên Windows, Linux và macOS. Không dùng $VARIABLE_NAME trong XML để mong NuGet tự mở rộng.

Ví dụ file CI/user config:

```xml
<configuration>
  <packageSources>
    <clear />
    <add key="NexusGroup"
         value="https://nexus.example.internal/repository/nuget-group/index.json" />
    <add key="NexusHosted"
         value="https://nexus.example.internal/repository/nuget-hosted/index.json" />
  </packageSources>
  <packageSourceCredentials>
    <NexusGroup>
      <add key="Username" value="%NEXUS_READ_USERNAME%" />
      <add key="ClearTextPassword" value="%NEXUS_READ_PASSWORD%" />
    </NexusGroup>
    <NexusHosted>
      <add key="Username" value="%NEXUS_PUBLISH_USERNAME%" />
      <add key="ClearTextPassword" value="%NEXUS_PUBLISH_PASSWORD%" />
    </NexusHosted>
  </packageSourceCredentials>
</configuration>
```

CI phải cấp các biến từ secret store tại runtime. Dù file chỉ chứa macro, vẫn cần bảo vệ file và kiểm tra log. ClearTextPassword là tên field NuGet dùng sau khi nội suy; không đưa giá trị secret thật vào source control.

### 6.2. Environment variable theo tên source

NuGet còn nhận biến theo quy ước:

`NuGetPackageSourceCredentials_{name}`

Trong đó {name} khớp key source, ví dụ NexusGroup. Giá trị có dạng:

`Username=<user-token-name>;Password=<user-token-pass-code>`

Ví dụ biến NuGetPackageSourceCredentials_NexusGroup được secret manager thiết lập cho process chạy dotnet restore.

NuGet tìm credential theo thứ tự gồm environment variable theo source name, credential trong config và credential provider tương ứng. Nếu tên biến/format sai, NuGet có thể bỏ qua biến đó; lỗi 401 trông giống token hết hạn. Kiểm tra exact key và format, không in secret. Xem [Consuming packages from authenticated feeds](https://learn.microsoft.com/en-us/nuget/consume-packages/consuming-packages-authenticated-feeds).

### 6.3. Thêm source bằng .NET CLI

```powershell
dotnet nuget add source "https://nexus.example.internal/repository/nuget-group/index.json" --name "NexusGroup"
dotnet nuget list source
```

Sau đó cập nhật authentication bằng user config an toàn hoặc environment variables. Tránh đưa password trực tiếp vào lệnh nếu shell history/process inspection/CI log có thể lưu lại. Encrypted password của NuGet chỉ giải mã được trên cùng máy và cùng user Windows; không portable cho Linux CI.

## 7. Package Source Mapping

Khi cấu hình nhiều package source, cùng Package ID có thể xuất hiện ở nhiều nguồn. **Package Source Mapping** chỉ định package ID/pattern được phép lấy từ source nào, giảm rủi ro dependency confusion.

Ví dụ consumer chỉ dùng Nexus group:

```xml
<configuration>
  <packageSources>
    <clear />
    <add key="NexusGroup"
         value="https://nexus.example.internal/repository/nuget-group/index.json" />
  </packageSources>
  <packageSourceMapping>
    <clear />
    <packageSource key="NexusGroup">
      <package pattern="*" />
    </packageSource>
  </packageSourceMapping>
</configuration>
```

Nếu công ty có nhiều source được phê duyệt:

```xml
<packageSources>
  <clear />
  <add key="NexusInternal"
       value="https://nexus.example.internal/repository/nuget-hosted/index.json" />
  <add key="NexusPublicGroup"
       value="https://nexus.example.internal/repository/nuget-group/index.json" />
</packageSources>
<packageSourceMapping>
  <clear />
  <packageSource key="NexusInternal">
    <package pattern="Acme.*" />
  </packageSource>
  <packageSource key="NexusPublicGroup">
    <package pattern="*" />
  </packageSource>
</packageSourceMapping>
```

Pattern cụ thể Acme.* được ưu tiên hơn wildcard *. Tuy nhiên package nội bộ ở ví dụ này chỉ restore từ hosted. Nếu mục tiêu mọi restore qua group, map Acme.* vào group hoặc tạo group/policy phù hợp thay vì cho consumer truy cập hosted trực tiếp.

Khi bật mapping, **mọi package kể cả dependency bắc cầu phải match một nguồn**. Thiếu mapping có thể khiến restore thất bại. Inventory toàn dependency graph, không chỉ package top-level.

Source mapping áp dụng cho restore/install/update khi NuGet lấy package. Nó không áp dụng cho mọi metadata query như dotnet package add hoặc một số lệnh list/update metadata; không coi nó là firewall mạng cho mọi request. Xem [Package Source Mapping](https://learn.microsoft.com/en-us/nuget/consume-packages/package-source-mapping).

## 8. Restore và build qua Nexus

Ví dụ project dùng PackageReference trong .csproj:

```xml
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <TargetFramework>net8.0</TargetFramework>
  </PropertyGroup>
  <ItemGroup>
    <PackageReference Include="Acme.Payments.Contracts" Version="2.4.1" />
    <PackageReference Include="Serilog" Version="4.0.0" />
  </ItemGroup>
</Project>
```

Version trên chỉ là ví dụ. Source trong nuget.config được sử dụng khi restore:

```powershell
dotnet nuget list source
dotnet restore .\Acme.Payments.sln --configfile .\nuget.config
dotnet build .\Acme.Payments.sln --no-restore
```

--configfile chỉ định file config mong muốn. Với solution dùng packages.lock.json, chạy restore theo policy khóa của CI và review lock file; không xóa lock file hoặc integrity để vượt lỗi source.

### 8.1. Xác minh request thực sự tới Nexus

Chạy trên runner có global packages cache sạch hoặc dùng NUGET_PACKAGES trỏ tới thư mục lab mới:

```powershell
$env:NUGET_PACKAGES = "$PWD\.nuget-packages-verify"
dotnet restore .\Acme.Payments.sln --configfile .\nuget.config --verbosity normal
```

Đối chiếu source name/URL trong dotnet nuget list source, log restore, Nexus request log/proxy metrics, package ID/version và hash. Restore thành công với cache global cũ không chứng minh Nexus được truy cập; cache mới giúp phân biệt client cache với proxy cache.

## 9. Pack và publish package .NET vào hosted

### 9.1. Sinh package

Trong project thư viện, cấu hình metadata:

```xml
<PropertyGroup>
  <TargetFramework>net8.0</TargetFramework>
  <PackageId>Acme.Payments.Contracts</PackageId>
  <Version>2.4.1</Version>
  <Authors>Acme Platform Team</Authors>
  <Description>Shared contracts for payment services.</Description>
  <PackageLicenseExpression>MIT</PackageLicenseExpression>
  <RepositoryUrl>https://git.example.internal/platform/payments-contracts</RepositoryUrl>
</PropertyGroup>
```

Chỉ khai báo license MIT nếu đó thực sự là giấy phép áp dụng; với code proprietary, dùng metadata license phù hợp và không gắn license công khai sai.

Chạy:

```powershell
dotnet test .\Acme.Payments.sln --configuration Release
dotnet pack .\src\Acme.Payments.Contracts\Acme.Payments.Contracts.csproj --configuration Release --output .\artifacts
```

Kiểm tra .nupkg, Package ID, version, target framework, dependencies và danh sách file. Nếu cần symbols:

```powershell
dotnet pack .\src\Acme.Payments.Contracts\Acme.Payments.Contracts.csproj --configuration Release --include-symbols --output .\artifacts
```

Tùy cấu hình/SDK, .snupkg có thể được tạo cùng package chính. Kiểm tra output trước khi push; symbol server Nexus cần version hỗ trợ và repository/format phù hợp.

### 9.2. Push tới hosted

```powershell
dotnet nuget push .\artifacts\Acme.Payments.Contracts.2.4.1.nupkg --source "NexusHosted" --skip-duplicate
```

NexusHosted là key source đã khai báo trong config mà command sử dụng. Credential user token phải có quyền deploy vào nuget-hosted. --skip-duplicate chỉ phù hợp với policy CI cho phép coi package đã tồn tại là không cần push lại; **không chứng minh bytes trên server giống bản build hiện tại**. Nếu cần kiểm tra phát hành bất biến, tải lại package và so hash với artifact đầu vào.

Có thể chỉ định URL source trực tiếp với --source, nhưng phải đảm bảo credential được gắn với URL tương ứng trong config. Dùng tên source giúp URL và credential rõ ràng hơn.

### 9.3. Không push vào group dành cho restore

| Thao tác | Endpoint | Quyền |
| --- | --- | --- |
| dotnet restore | nuget-group/index.json | Read/browse |
| dotnet pack | Tạo package local | Không cần quyền Nexus |
| dotnet nuget push | nuget-hosted | Deploy/add/edit |
| Consumer tải package đã publish | nuget-group/index.json | Read/browse |

Nexus có thể hỗ trợ writable group ở một số cấu hình/edition, nhưng publisher cần biết group định tuyến dữ liệu đến đâu. Dùng hosted làm publish target rõ ràng cho phân quyền, audit và redeploy policy.

## 10. CI/CD: restore, test, pack, push

```mermaid
flowchart TD
    A["Checkout commit đã pin"] --> B["Restore qua Nexus group"]
    B --> C["Build + test + scan"]
    C --> D["Pack .nupkg / .snupkg"]
    D --> E["Ghi artifact hash + build metadata"]
    E --> F{"Protected release approval"}
    F -- "No" --> H["Giữ artifact / không publish"]
    F -- "Yes" --> G["Push tới Nexus hosted"]
    G --> I["Download lại / so SHA-256"]
    I --> J["Release record VERIFIED"]
```

Ví dụ PowerShell:

```powershell
# Secret read/publish do CI secret manager cấp trong environment.
dotnet restore .\Acme.Payments.sln --configfile .\nuget.config
dotnet test .\Acme.Payments.sln --configuration Release --no-restore
dotnet pack .\src\Acme.Payments.Contracts\Acme.Payments.Contracts.csproj --configuration Release --no-restore --output .\artifacts

# Chỉ chạy trong protected release job sau approval.
dotnet nuget push .\artifacts\Acme.Payments.Contracts.2.4.1.nupkg --source NexusHosted
```

Không echo secret, không bật transcript/shell tracing cho bước credential, không upload config có secret như build artifact. Dùng token read và publish riêng, giới hạn publish vào repository/package namespace cần thiết.

### 10.1. Package identity và version bất biến

NuGet package được định danh bằng Package ID và version. Nếu Acme.Payments.Contracts 2.4.1 đã publish, không rebuild code khác rồi ghi đè cùng version. Bật hosted policy phù hợp để ngăn redeploy nếu quy trình cần release bất biến; khi nội dung thay đổi, tăng version.

CI nên lưu commit SHA, build ID, Package ID/version/target framework, SHA-256 của .nupkg/.snupkg, repository đích, thời điểm publish và kết quả test/scan/approval.

## 11. Kiểm tra package sau publish

Không chỉ dựa vào exit code của dotnet nuget push. Xác minh package xuất hiện ở hosted và consumer tải lại qua group.

1. Mở Search → NuGet hoặc Browse repository nuget-hosted.
2. Tìm Package ID Acme.Payments.Contracts.
3. Kiểm tra version 2.4.1 và asset .nupkg.
4. Nếu phát hành symbol, kiểm tra .snupkg/symbol asset theo tính năng Nexus.
5. Đối chiếu file size và checksum với build output.

### 11.1. Restore từ consumer sạch

```powershell
$env:NUGET_PACKAGES = "$PWD\.nuget-packages-consumer"
dotnet add .\Consumer\Consumer.csproj package Acme.Payments.Contracts --version 2.4.1 --source "https://nexus.example.internal/repository/nuget-group/index.json"
dotnet restore .\Consumer\Consumer.csproj --configfile .\nuget.config
dotnet build .\Consumer\Consumer.csproj --no-restore
```

dotnet add package có thể cập nhật project file; chạy trong sample project/branch test và review diff. Với source mapping, đảm bảo Package ID được ánh xạ đúng nguồn.

### 11.2. So checksum

```powershell
Get-FileHash .\artifacts\Acme.Payments.Contracts.2.4.1.nupkg -Algorithm SHA256
```

```bash
sha256sum artifacts/Acme.Payments.Contracts.2.4.1.nupkg
```

Nếu cần chứng minh bytes được lưu đúng, tải lại package từ Nexus hosted/group vào thư mục sạch và tính SHA-256 lần nữa. Hash phải khớp build record. Metadata query có thể trả version nhưng chưa đủ chứng minh package bytes tải chính xác.

## 12. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| 502 Bad Gateway với group V3 | URL source thiếu /index.json, client nhận diện nhầm V2/OData | Thêm hậu tố và kiểm tra source URL |
| NU1301 hoặc không tải service index | DNS/TLS/proxy/URL sai hoặc Nexus không sẵn sàng | Mở đúng index.json, kiểm tra certificate chain và Nexus logs |
| 401 Unauthorized | User token sai/hết hạn, source key không khớp credential key, config không được nạp | Kiểm tra token, packageSourceCredentials và environment key |
| 403 Forbidden | Đã xác thực nhưng thiếu quyền read/deploy | Kiểm tra role trên group/hosted |
| 404 Not Found khi restore private package | Chưa publish, group thiếu hosted, sai ID/version hoặc endpoint | Tìm hosted trực tiếp, kiểm tra group member và Package ID |
| Push bị từ chối vì version đã tồn tại | Redeploy policy chặn ghi đè hoặc package trùng version | So package/hash cũ, tăng version nếu nội dung đổi |
| dotnet nuget push lỗi auth dù nuget.exe hoạt động | Nhầm API key với user token hoặc dotnet chưa có source credential | Dùng user token cho dotnet source, kiểm tra auth |
| Source mapping chặn package transitive | Package ID chưa khớp pattern | Inventory dependency graph và bổ sung mapping có review |
| Restore đi qua nuget.org ngoài policy | nuget.org được kế thừa từ config khác | Kiểm tra dotnet nuget list source và clear |
| CI restore pass runner cũ nhưng fail runner sạch | Global packages cache che source/credential thiếu | Dùng NUGET_PACKAGES mới, xác minh source và Nexus logs |
| Credential có trong file nhưng vẫn 401 | Macro environment sai tên hoặc biến không tồn tại | Kiểm tra exact env key/source key; không in value |
| TLS certificate error | CA nội bộ chưa được client tin cậy hoặc hostname sai | Sửa chain/trust store và hostname; không tắt TLS |
| Package publish nhưng consumer chưa thấy | Group membership, restore cache hoặc metadata/cache delay | Kiểm tra hosted, group members và request logs |

### Quy trình điều tra nhanh

1. Xác nhận SDK/NuGet version bằng dotnet --info.
2. Xác nhận URL V2/V3 và hậu tố /index.json.
3. Xác nhận file config đang được nạp, source key và clear.
4. Xác nhận user token/API-key realm phù hợp client.
5. Kiểm tra quyền read group hoặc deploy hosted.
6. Xem Nexus logs, request status, group membership và proxy/upstream.
7. Restore với package cache sạch, sau đó push/consume trong lab.

Không khắc phục bằng cách lưu mật khẩu admin trong Git, chuyển endpoint sang HTTP không TLS, bật deploy cho consumer hoặc cấp nx-apikey-all cho mọi runner.

## 13. Bài thực hành và tiêu chí nghiệm thu

**Bối cảnh lab:** Nexus có nuget-hosted (package nội bộ), nuget.org-proxy (proxy nuget.org) và nuget-group chứa hai repository. Có user ci-reader chỉ đọc và ci-publisher được phép deploy hosted.

### Thực hiện

1. Khảo sát URL V3 của group/hosted và quyền hai user; xác minh URL có /index.json.
2. Tạo nuget.config ở root sample solution, dùng clear và chỉ khai báo NexusGroup.
3. Chạy dotnet nuget list source, xác nhận không còn nguồn ngoài policy.
4. Cấp user token qua secret/environment; chạy dotnet restore với package cache mới.
5. Nếu bật mapping, map toàn bộ top-level/transitive package vào nguồn đúng; thử package sai mapping trong lab.
6. Tạo class library Acme.Payments.Contracts, khai báo PackageId/version/authors/license phù hợp rồi test/pack.
7. Kiểm tra .nupkg/.snupkg, metadata, dependencies, target framework và SHA-256.
8. Cấp credential publisher, chạy dotnet nuget push tới NexusHosted.
9. Dùng account read restore package qua group, build sample consumer.
10. Dùng ci-reader thử push và xác nhận Nexus từ chối; không dùng admin token.
11. Thử publish lại cùng version trong lab, quan sát redeploy policy; đổi version cho nội dung mới.
12. Ghi release record: Package ID/version, commit, build ID, hash, repository, publisher và consumer restore result.

| Mã | Điều kiện PASS | Bằng chứng |
| --- | --- | --- |
| NUGET-01 | Group và hosted V3 URL chính xác | URL kết thúc /index.json; source listing |
| NUGET-02 | nuget.config có source cần thiết, clear scope hợp lý | File config project đã review |
| NUGET-03 | Credential inject an toàn | User token/secret manager; không secret literal trong Git/log |
| NUGET-04 | Restore package public/private qua Nexus group | Restore cache sạch, Nexus request log |
| NUGET-05 | Source mapping không để dependency trôi sang nguồn ngoài | Mapping đủ dependency graph |
| NUGET-06 | .nupkg có metadata đúng | Package ID/version/framework/dependencies |
| NUGET-07 | Publisher push vào hosted | Nexus Browse và publish log |
| NUGET-08 | Consumer chỉ đọc không deploy được | Permission-denied dự kiến |
| NUGET-09 | Package tải lại từ group có hash khớp | SHA-256 downloaded và build artifact |
| NUGET-10 | Có release record/runbook | Build metadata, ticket, hướng xử lý lỗi |

**Câu hỏi tự kiểm tra:** Vì sao URL NuGet V3 của Nexus cần /index.json? Tại sao consumer restore qua group trong khi publisher push vào hosted? NexusGroup trong packageSources có vai trò gì khi khai báo credential? Khác biệt giữa Nexus user token và NuGet API key là gì? Vì sao dotnet CLI không dùng nuget setapikey theo hướng dẫn Sonatype? Package Source Mapping kiểm soát gì và có giới hạn nào? Vì sao restore cache sạch là bằng chứng tốt hơn runner đã restore từ lâu?

Người học đạt yêu cầu khi cấu hình **restore qua Nexus group, xác thực theo đúng NuGet client, publish .nupkg vào hosted và xác minh package consumer tải lại có cùng hash**.

## 14. Tài liệu tham khảo chính thức

- [Sonatype — NuGet Repositories](https://help.sonatype.com/en/nuget-repositories.html): hosted/proxy/group, NuGet V2/V3 và .snupkg/symbol server.
- [Sonatype — Configure NuGet With Nexus](https://help.sonatype.com/en/configure-nuget-with-nexus.html): V3 /index.json, NuGet.Config, user token, API key, .NET CLI và push.
- [Microsoft — nuget.config reference](https://learn.microsoft.com/en-us/nuget/reference/nuget-config-file): configuration hierarchy, package sources, credentials, source mapping và environment macros.
- [Microsoft — Consuming packages from authenticated feeds](https://learn.microsoft.com/en-us/nuget/consume-packages/consuming-packages-authenticated-feeds): credential provider, environment credentials và bảo vệ secret.
- [Microsoft — Package Source Mapping](https://learn.microsoft.com/en-us/nuget/consume-packages/package-source-mapping): package ID pattern, ưu tiên và mapping cho dependency graph.
- [Microsoft — dotnet nuget push](https://learn.microsoft.com/en-us/dotnet/articles/core/preview3/tools/dotnet-nuget-push): tham số push, source, API key và skip duplicate.
