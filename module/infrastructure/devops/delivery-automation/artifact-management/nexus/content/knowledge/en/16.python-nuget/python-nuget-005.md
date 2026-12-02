# Tạo NuGet hosted, proxy và group trong Nexus Repository

## 1. Bối cảnh và mục tiêu

Ứng dụng .NET thường lấy thư viện từ NuGet Gallery và package nội bộ. Nếu developer và pipeline kết nối trực tiếp tới nhiều feed, việc kiểm soát nguồn package, xác thực, cache, version và quyền publish sẽ phức tạp.

**Sonatype Nexus Repository** có thể làm trung tâm quản lý NuGet feed:

- **Hosted repository** lưu package .nupkg do đội phát triển phát hành.
- **Proxy repository** truy cập một feed NuGet bên ngoài, ví dụ nuget.org, và cache package/metadata.
- **Group repository** tập hợp nhiều hosted/proxy/group member thành một URL để client restore package.

Bài học này hướng dẫn tạo đủ ba loại repository, kết nối bằng **NuGet V3**, cấu hình NuGet.Config, sử dụng dotnet CLI và kiểm thử restore/push. Đây là một phần của vận hành Nexus Repository để quản lý, phân phối và kiểm soát artifact trong build/release.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Chọn đúng hosted, proxy và group cho nhu cầu NuGet.
2. Tạo các repository có protocol phù hợp trên Nexus.
3. Cấu hình NuGet V3 source với URL kết thúc bằng /index.json.
4. Phân biệt API key, Nexus user token và password khi xác thực.
5. Restore package qua group và push package vào hosted.
6. Kiểm tra kết quả bằng dotnet nuget, dotnet restore, dotnet pack, dotnet nuget push và xử lý 401/403/404/502.

> **Bối cảnh ví dụ:** Nexus Repository 3, domain minh họa https://nexus.example.com, tên kho nuget-hosted, nuget-proxy, nuget-group. Thay bằng hostname/port, chứng thư TLS và tên repository thật của môi trường. Không sử dụng tài khoản admin trong pipeline; dùng service account có quyền tối thiểu.

## 2. Kiến trúc và vai trò từng repository

~~~mermaid
flowchart LR
    DEV["Developer / CI<br/>dotnet restore"] --> G["nuget-group<br/>Group: V3 index.json"]
    G --> H["nuget-hosted<br/>Hosted"]
    G --> P["nuget-proxy<br/>Proxy"]
    P --> U["https://api.nuget.org/v3/index.json"]
    CI["Release pipeline<br/>dotnet nuget push"] -->|"publish .nupkg"| H
~~~

| Repository | Loại | Chức năng | Client thường dùng |
|---|---|---|---|
| nuget-hosted | Hosted | Lưu package nội bộ, do tổ chức kiểm soát | Push/publish; restore trực tiếp khi cần |
| nuget-proxy | Proxy | Lấy package từ nuget.org hoặc feed upstream khác, giữ cache | Restore trực tiếp khi cần kiểm tra |
| nuget-group | Group | Cung cấp endpoint đọc hợp nhất từ hosted/proxy | Restore hằng ngày cho developer/CI |

**Mô hình khuyến nghị:** client restore qua group, publisher push vào hosted. Proxy giảm truy cập Internet và cache dependency bên ngoài; hosted giữ package nội bộ; group ẩn sự phức tạp của nhiều feed khỏi client.

Group không phải kho lưu package độc lập như một hosted repository thứ hai. Nó định tuyến request đến member theo cơ chế group, member order và metadata của định dạng. Đọc qua group không đồng nghĩa có quyền push; publish thông thường phải trỏ đến hosted.

### NuGet V2 và V3

Nexus Repository hỗ trợ cả **NuGet V2** và **NuGet V3**:

| Đặc điểm | V2 | V3 |
|---|---|---|
| Endpoint thường dùng | Repository root, ví dụ /repository/nuget-group/ | Service index, ví dụ /repository/nuget-group/index.json |
| Cơ chế | OData/feed API thế hệ cũ | Service index trỏ tới các resource endpoint |
| Khuyến nghị cho cấu hình mới | Chỉ dùng khi client cần tương thích V2 | Ưu tiên cho client hiện đại |
| Lỗi cấu hình dễ gặp | Dùng nhầm endpoint/service path | Bỏ /index.json, client tự nhận nhầm V2 và có thể gặp 502 ở group |

**Quy tắc khi dùng V3 với Nexus:** URL nguồn phải kết thúc bằng /index.json. Ví dụ:

~~~text
https://nexus.example.com/repository/nuget-group/index.json
~~~

Nếu dùng URL group root thay cho index.json, NuGet client có thể tự phát hiện V2/OData; điều đó tạo protocol mismatch, đặc biệt với group, và có thể trả HTTP 502. Không trộn URL V2 và V3 trong cùng một cấu hình nguồn rồi mong client tự chọn chính xác.

Nguồn: [Sonatype – NuGet Repositories](https://help.sonatype.com/en/nuget-repositories.html), [Configure NuGet with Nexus](https://help.sonatype.com/en/configure-nuget-with-nexus.html).

## 3. Chuẩn bị trước khi tạo repository

| Hạng mục | Giá trị ví dụ | Cần xác minh |
|---|---|---|
| Nexus base URL | https://nexus.example.com | DNS, HTTPS, reverse proxy, context path |
| Hosted name | nuget-hosted | Tên chưa được dùng, format NuGet |
| Proxy name | nuget-proxy | Remote feed có thể truy cập |
| Group name | nuget-group | Group member đúng thứ tự |
| Remote NuGet feed | https://api.nuget.org/v3/index.json | Kết nối TLS/firewall/outbound |
| Blob store | default hoặc blob store chuyên dụng | Dung lượng, chính sách backup |
| Publisher identity | ci-nuget-publisher | Chỉ được push vào hosted cần thiết |
| Consumer identity | ci-nuget-reader | Chỉ được read group |

Từ máy chủ Nexus hoặc vùng mạng có cùng outbound policy, xác minh truy cập tới NuGet feed:

~~~bash
curl --fail --silent --show-error \
  --output /tmp/nuget-upstream-index.json \
  --write-out 'http=%{http_code}\n' \
  https://api.nuget.org/v3/index.json
~~~

Lệnh này chỉ kiểm tra upstream V3 index có thể truy cập; nó không tạo hay thay đổi repository Nexus. Nếu DNS/TLS/firewall chặn outbound, proxy repository sẽ không thể lấy dependency mới dù cấu hình trong giao diện đúng.

Tạo user/role riêng: consumer có quyền read trên nuget-group; publisher có quyền thêm package vào nuget-hosted; operator có quyền quản trị repository/blob store/group membership. Không cấp nx-admin cho CI. Bảo đảm anonymous access không vô tình cấp quyền đọc hoặc ghi rộng hơn dự kiến.

## 4. Tạo NuGet hosted repository

**Hosted repository** là nơi Nexus tiếp nhận và lưu package .nupkg do tổ chức phát hành. Đây là đích publish cho package nội bộ:

~~~text
https://nexus.example.com/repository/nuget-hosted/index.json
~~~

Trong giao diện Nexus:

1. Đăng nhập bằng tài khoản operator.
2. Mở Administration → Repository → Repositories (tên menu có thể khác theo UI).
3. Chọn Create repository.
4. Chọn NuGet (hosted).
5. Nhập tên nuget-hosted.
6. Chọn blob store phù hợp với chính sách lưu trữ.
7. Chọn deployment policy theo vòng đời package; release nên giữ version bất biến và không bật redeploy nếu không có lý do được phê duyệt.
8. Lưu cấu hình, xác nhận repository ở trạng thái Online.

Các trường cụ thể có thể thay đổi theo Nexus release/edition. Dùng default hợp lý rồi đối chiếu policy của đơn vị; không thay tùy chọn vì thấy một hướng dẫn cho phiên bản khác.

Với hosted đã tạo, URL V3 là:

~~~text
https://nexus.example.com/repository/nuget-hosted/index.json
~~~

Với V2, endpoint là repository root:

~~~text
https://nexus.example.com/repository/nuget-hosted/
~~~

Chỉ chọn một giao thức nhất quán trong NuGet.Config của pipeline. Phần còn lại của bài dùng V3.

## 5. Tạo NuGet proxy repository

**Proxy repository** đại diện cho một NuGet feed từ xa. Nexus xử lý request từ client, fetch package/metadata từ remote khi cần và cache nội dung đã truy cập. Ví dụ:

~~~text
Remote storage URL:
https://api.nuget.org/v3/index.json

Nexus client URL:
https://nexus.example.com/repository/nuget-proxy/index.json
~~~

Client sử dụng URL Nexus; Nexus mới là thành phần liên hệ nuget.org. Nhờ vậy, tổ chức có thể kiểm soát egress, cache dependency và quan sát nguồn package từ một điểm.

Các bước tạo proxy:

1. Mở Repositories → Create repository.
2. Chọn NuGet (proxy).
3. Đặt tên nuget-proxy.
4. Trong Remote storage, nhập https://api.nuget.org/v3/index.json.
5. Chọn blob store.
6. Kiểm tra cache policy, negative cache và trạng thái proxy theo chuẩn vận hành.
7. Lưu và xác nhận repository Online.

Nếu upstream là feed V3 riêng, dùng V3 service index URL thật của upstream. Nếu là feed V2, nhập endpoint root V2 phù hợp. Không đoán protocol chỉ từ hostname.

### Cache và trạng thái proxy

Khi chẩn đoán package chưa tải được, kiểm tra proxy Online hay Blocked/Auto-blocked; remote URL và TLS certificate; HTTP proxy/outbound firewall; Maximum component age, Maximum metadata age, Not Found Cache; và package/version có thật tại upstream.

Cache age kiểm soát thời điểm Nexus kiểm tra lại dữ liệu; nó không phải cleanup policy xóa package khỏi blob store. Nếu package vừa được tạo sau khi request trước đó nhận 404, negative cache có thể khiến client còn thấy Not Found cho đến khi TTL hết hoặc cache được invalidate.

Kiểm tra proxy V3:

~~~bash
curl --fail --silent --show-error \
  --output /tmp/nuget-proxy-index.json \
  --write-out 'http=%{http_code}\n' \
  https://nexus.example.com/repository/nuget-proxy/index.json
~~~

Kết quả 200 và JSON hợp lệ chứng minh client có thể lấy service index. Nó chưa chứng minh mọi package upstream đều tồn tại hoặc blob tải được; restore sẽ xác minh điều đó.

## 6. Tạo NuGet group repository

**Group repository** cung cấp một NuGet endpoint tổng hợp. Ví dụ group chứa nuget-hosted và nuget-proxy:

~~~text
https://nexus.example.com/repository/nuget-group/index.json
~~~

Group giúp client chỉ cần cấu hình một package source để tìm package nội bộ và công khai.

**Member order ảnh hưởng kết quả** khi cùng một package/version tồn tại ở nhiều member. Nếu package nội bộ có cùng ID/version với package công cộng, member được ưu tiên có thể quyết định nội dung client nhận. Nên tránh trùng package ID giữa namespace nội bộ và public feed; quản trị order rõ ràng và có quy ước namespace package.

Các bước tạo group:

1. Mở Repositories → Create repository.
2. Chọn NuGet (group).
3. Đặt tên nuget-group.
4. Trong phần Group hoặc Member repositories, thêm nuget-hosted và nuget-proxy.
5. Đặt thứ tự theo chính sách, thường ưu tiên hosted nội bộ trước proxy công cộng.
6. Lưu và xác nhận Online.

Group member phải cùng format tương thích. Không thêm Maven/npm repository vào group NuGet. Group có thể aggregate proxy/hosted/group theo khả năng Nexus hỗ trợ.

~~~mermaid
flowchart TD
    APP[".NET application / CI"] --> SRC["nuget-group V3"]
    SRC --> HOST["nuget-hosted"]
    SRC --> PROXY["nuget-proxy"]
    PROXY --> ORG["nuget.org V3"]
    PUB["Release job"] -->|"Push"| HOST
~~~

### Phân quyền group và member

| Account | nuget-group | nuget-hosted | nuget-proxy |
|---|---|---|---|
| ci-nuget-reader | Read | Không cần direct access nếu chỉ restore qua group | Không cần direct access nếu chỉ restore qua group |
| ci-nuget-publisher | Read khi pipeline cần restore | Add/publish; read nếu cần verify trực tiếp | Thường không cần publish |
| Repository operator | Quản trị | Quản trị | Quản trị |

Quyền đọc group được áp dụng khi request đi qua endpoint group; không đồng nghĩa quyền gọi trực tiếp member. Ngược lại, quyền đọc một member không tự cấp quyền đọc group. Nếu một repository chứa package riêng tư được đưa vào group cấp cho nhiều team, người dùng được đọc group có thể thấy package qua group. Thiết kế group phải theo ranh giới dữ liệu và team.

Không cấp quyền add trên group chỉ để restore hoặc push nếu flow dự kiến ghi hosted trực tiếp. Với tính năng writable group nếu có, kiểm tra riêng cấu hình target và quyền thật.

## 7. Cấu hình NuGet V3 client bằng NuGet.Config

NuGet đọc cấu hình từ nhiều cấp:

| Hệ điều hành | User config phổ biến |
|---|---|
| Windows | %AppData%\\NuGet\\NuGet.Config |
| macOS/Linux | ~/.config/NuGet/NuGet.config |

Project có thể chứa nuget.config để khai báo package source chung. Thẻ clear xóa các source được kế thừa trong scope cấu hình đó, nên chỉ dùng khi chủ đích muốn kiểm soát tập nguồn.

### Chỉ cấu hình group để restore

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <packageSources>
    <clear />
    <add key="Nexus" value="https://nexus.example.com/repository/nuget-group/index.json" />
  </packageSources>
</configuration>
~~~

Nexus là tên source tùy chọn; URL là endpoint V3 của group. Cấu hình chỉ một source có thể giúp kiểm soát package supply chain, nhưng phải bảo đảm group có đầy đủ dependency cần thiết.

### Cấu hình group và hosted riêng cho restore/push

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <packageSources>
    <clear />
    <add key="NexusGroup" value="https://nexus.example.com/repository/nuget-group/index.json" />
    <add key="NexusHosted" value="https://nexus.example.com/repository/nuget-hosted/index.json" />
  </packageSources>
</configuration>
~~~

Khi restore, dùng NexusGroup; khi push, dùng NexusHosted. Tên source phải trùng chính xác khi truyền vào --source nếu dùng tên thay vì URL.

### Source mapping cho namespace nội bộ

Đối với dự án lớn, có thể cân nhắc packageSourceMapping để ràng buộc package ID pattern vào source được phép:

~~~xml
<configuration>
  <packageSources>
    <clear />
    <add key="Nexus" value="https://nexus.example.com/repository/nuget-group/index.json" />
  </packageSources>
  <packageSourceMapping>
    <packageSource key="Nexus">
      <package pattern="*" />
    </packageSource>
  </packageSourceMapping>
</configuration>
~~~

Đoạn này minh họa mapping toàn bộ package về Nexus group. Nếu khai báo nhiều source, tạo pattern rõ ràng cho package nội bộ và public. Mapping phải được thiết kế sao cho package ID không thể resolve từ nguồn ngoài dự kiến. Không xem mapping là thay thế quyền read ở Nexus.

Nguồn: [Microsoft – NuGet.Config reference](https://learn.microsoft.com/en-us/nuget/reference/nuget-config-file).

## 8. Xác thực: password, user token và NuGet API key

### Phân biệt hai cơ chế

| Credential | Cách dùng | Hỗ trợ trong client |
|---|---|---|
| **User token** | Cặp username/token name code và password/pass code của Nexus user | dotnet CLI dùng cơ chế username/password của NuGet source |
| **NuGet API key** | API key riêng được phát hành qua NuGet API-Key Realm | NuGet CLI setapikey; dotnet CLI không có setapikey tương đương |

**Tài liệu Sonatype khuyến nghị dùng API token thay cho Basic Auth với username/password thông thường.** Với dotnet CLI, hướng dẫn hiện hành là dùng **user token** làm username/password cho NuGet source. Đừng lấy API key của nuget.org để đăng nhập Nexus.

### Tạo user token cho dotnet

Đăng nhập Nexus bằng user được phép:

1. Mở My Account.
2. Chọn User Token → Access User Token.
3. Lấy cặp name code và pass code theo hướng dẫn Nexus.
4. Lưu cặp này vào secret manager; không commit vào repository.

Dùng cặp đó để thêm source V3 trong PowerShell:

~~~powershell
dotnet nuget add source "https://nexus.example.com/repository/nuget-group/index.json" --name "NexusGroup" --username "$env:NUGET_USERNAME" --password "$env:NUGET_PASSWORD" --store-password-in-clear-text --configfile ".\\nuget.config"
~~~

--store-password-in-clear-text cần trong môi trường không có credential store khả dụng, ví dụ CI/Linux runner. Trên Windows developer workstation có thể dùng credential encryption store phù hợp. Nếu dùng cờ này, file NuGet.Config chứa credential phải được bảo vệ bằng ACL và tuyệt đối không commit.

### Dùng NuGet API Key

Để dùng NuGet API key:

1. Bật **NuGet API-Key Realm** trong Active Realms.
2. Cấp privilege nx-apikey-all cho user/role cần sử dụng tính năng.
3. Vào My Account → NuGet API Key → Access API Key để lấy key.
4. Nếu regenerate key, key cũ sẽ mất hiệu lực.

Với NuGet CLI:

~~~powershell
nuget setapikey "$env:NUGET_API_KEY" -Source "https://nexus.example.com/repository/nuget-hosted/"
~~~

Với dotnet CLI, không có lệnh dotnet nuget setapikey tương đương. Dùng user token theo hướng dẫn của Sonatype cho source authentication. Khi publish, lệnh dotnet nuget push --api-key vẫn yêu cầu tham số API key theo giao thức push; Nexus xử lý dựa trên cấu hình/realm và tài liệu NuGet của Sonatype cho instance. Xác minh phương thức auth cụ thể với phiên bản Nexus và client trước khi chuẩn hóa CI.

### Không lưu credential trong file được commit

Mẫu chứa biến môi trường trong NuGet.Config:

~~~xml
<configuration>
  <packageSourceCredentials>
    <NexusGroup>
      <add key="Username" value="%NUGET_USERNAME%" />
      <add key="ClearTextPassword" value="%NUGET_PASSWORD%" />
    </NexusGroup>
  </packageSourceCredentials>
</configuration>
~~~

NuGet.Config trên Windows sử dụng cú pháp %VARIABLE_NAME% để lấy environment variable. Trong CI Linux/macOS, kiểm tra behavior/config của client và cách file được sinh; không mặc định rằng cú pháp shell $VAR sẽ được NuGet thay thế trong XML. Cách an toàn và dễ kiểm chứng là tạo file config tạm từ secret trong bước CI, bảo đảm không in file ra log.

## 9. Thao tác với dotnet CLI

### Thêm package source V3

~~~bash
dotnet nuget add source \
  "https://nexus.example.com/repository/nuget-group/index.json" \
  --name NexusGroup
~~~

Trong môi trường đã xác thực, cấp user token qua NuGet.Config/secret. Có thể chỉ định config riêng:

~~~bash
dotnet nuget add source \
  "https://nexus.example.com/repository/nuget-group/index.json" \
  --name NexusGroup \
  --configfile ./nuget.config
~~~

Kiểm tra source:

~~~bash
dotnet nuget list source --configfile ./nuget.config
~~~

Không in phần credentials để debug; lệnh list source chủ yếu xác nhận source name/URL đã được đăng ký.

### Restore dependency

Project có package reference:

~~~xml
<ItemGroup>
  <PackageReference Include="Newtonsoft.Json" Version="13.0.3" />
  <PackageReference Include="Acme.Common" Version="2.4.0" />
</ItemGroup>
~~~

Chạy restore:

~~~bash
dotnet restore --configfile ./nuget.config
~~~

Package Newtonsoft.Json có thể được tìm qua proxy member; Acme.Common được tìm qua hosted member nếu package tồn tại và group chứa member đó. Kết quả restore thành công chưa tự xác nhận package đến từ member nào nếu package ID trùng ở nhiều nguồn; kiểm tra Nexus Browse/log và dependency source theo nhu cầu audit.

### Tạo và đóng gói package

~~~bash
dotnet build -c Release
dotnet pack -c Release -o ./artifacts
~~~

Thư mục artifacts sẽ chứa file .nupkg, ví dụ:

~~~text
artifacts/
  Acme.Common.2.4.1.nupkg
~~~

Version phải tăng theo policy. Trước khi publish, xem metadata package (ID, version, authors, license, repository/project URL, dependency ranges) và kiểm tra nội dung archive nếu có file không nên phát hành.

### Push package lên hosted

~~~bash
dotnet nuget push ./artifacts/Acme.Common.2.4.1.nupkg \
  --source "https://nexus.example.com/repository/nuget-hosted/index.json" \
  --api-key "$NUGET_API_KEY"
~~~

Hoặc dùng tên source đã cấu hình:

~~~bash
dotnet nuget push ./artifacts/Acme.Common.2.4.1.nupkg \
  --source NexusHosted \
  --api-key "$NUGET_API_KEY"
~~~

--api-key không phải lúc nào cũng có ý nghĩa như nhau giữa nuget.org và private feed. Với Nexus, đối chiếu NuGet API-Key Realm/permission hoặc user-token authentication đúng cách mà client yêu cầu. Không lấy key giả AZ của ví dụ Azure Artifacts để dùng trên Nexus.

Nexus trả HTTP 400 khi package cùng ID/version đã tồn tại; dotnet nuget push --skip-duplicate của NuGet client kỳ vọng HTTP 409 và **không được Nexus hỗ trợ** theo tài liệu Sonatype. Không dựa vào --skip-duplicate để biến lỗi trùng version thành cảnh báo; hãy kiểm tra hosted và tăng version theo chính sách.

Nguồn: [Sonatype – NuGet CLI Usage](https://help.sonatype.com/en/nuget-cli-usage.html), [Microsoft – dotnet nuget push](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-nuget-push).

## 10. Ví dụ NuGet.Config và CI an toàn

### Source config cho consumer

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <packageSources>
    <clear />
    <add key="NexusGroup" value="https://nexus.example.com/repository/nuget-group/index.json" />
    <add key="NexusHosted" value="https://nexus.example.com/repository/nuget-hosted/index.json" />
  </packageSources>
  <packageSourceCredentials>
    <NexusGroup>
      <add key="Username" value="%NUGET_USERNAME%" />
      <add key="ClearTextPassword" value="%NUGET_PASSWORD%" />
    </NexusGroup>
    <NexusHosted>
      <add key="Username" value="%NUGET_PUBLISH_USERNAME%" />
      <add key="ClearTextPassword" value="%NUGET_PUBLISH_PASSWORD%" />
    </NexusHosted>
  </packageSourceCredentials>
</configuration>
~~~

Nếu chỉ có anonymous read, bỏ packageSourceCredentials. Nếu có user token, NUGET_USERNAME/NUGET_PASSWORD là cặp name code/pass code do Nexus cấp. File config chứa clear-text password trong ví dụ CI cần được tạo tạm và bảo vệ.

### Pipeline PowerShell trên Windows runner

Ví dụ job CI nhận secret từ secret store dưới dạng environment variables:

~~~powershell
$ErrorActionPreference = "Stop"
$configPath = Join-Path $env:RUNNER_TEMP "NuGet.Config"

@'
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <packageSources>
    <clear />
    <add key="NexusGroup" value="https://nexus.example.com/repository/nuget-group/index.json" />
    <add key="NexusHosted" value="https://nexus.example.com/repository/nuget-hosted/index.json" />
  </packageSources>
  <packageSourceCredentials>
    <NexusGroup>
      <add key="Username" value="%NUGET_USERNAME%" />
      <add key="ClearTextPassword" value="%NUGET_PASSWORD%" />
    </NexusGroup>
    <NexusHosted>
      <add key="Username" value="%NUGET_PUBLISH_USERNAME%" />
      <add key="ClearTextPassword" value="%NUGET_PUBLISH_PASSWORD%" />
    </NexusHosted>
  </packageSourceCredentials>
</configuration>
'@ | Set-Content -LiteralPath $configPath -Encoding UTF8

try {
  dotnet restore .\\src\\Acme.Common\\Acme.Common.csproj --configfile $configPath
  dotnet pack .\\src\\Acme.Common\\Acme.Common.csproj -c Release -o .\\artifacts
  dotnet nuget push .\\artifacts\\Acme.Common.2.4.1.nupkg --source NexusHosted --api-key $env:NUGET_API_KEY
}
finally {
  Remove-Item -LiteralPath $configPath -Force -ErrorAction SilentlyContinue
}
~~~

Đây là skeleton minh họa, cần đặt bước tạo config và push vào job phù hợp. NUGET_API_KEY phải được cấp theo phương thức auth thực tế của Nexus; NUGET_PUBLISH_USERNAME/PASSWORD và NUGET_API_KEY không phải một loại credential có thể tùy ý thay thế nhau. Bảo đảm runner không lưu workspace có credential sau job.

### Linux runner

Trên Linux, NuGet.Config với ClearTextPassword cần đặc biệt chú ý quyền file. Nếu không có secure credential provider, tạo file tạm có quyền chỉ owner đọc:

~~~bash
umask 077
CONFIG_FILE="$(mktemp)"
trap 'rm -f "$CONFIG_FILE"' EXIT

cat > "$CONFIG_FILE" <<'EOF'
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <packageSources>
    <clear />
    <add key="NexusGroup" value="https://nexus.example.com/repository/nuget-group/index.json" />
  </packageSources>
  <packageSourceCredentials>
    <NexusGroup>
      <add key="Username" value="%NUGET_USERNAME%" />
      <add key="ClearTextPassword" value="%NUGET_PASSWORD%" />
    </NexusGroup>
  </packageSourceCredentials>
</configuration>
EOF

dotnet restore --configfile "$CONFIG_FILE"
~~~

NuGet environment variable substitution dùng %NAME%; bước CI phải thực sự cung cấp các environment variable cho process NuGet. Nếu runner hoặc tool version không thay thế như kỳ vọng, dùng cơ chế config/credential provider đã được kiểm thử thay vì ghi password literal vào repository.

**Không bật shell tracing (set -x)**, không echo secret hoặc dump config ra log. Sau job, kiểm tra file tạm đã được xóa; nếu runner không ephemeral, dọn cả workspace/cache có chứa package config.

## 11. Kiểm chứng sau khi tạo

### Kiểm tra danh sách repository

Trong Nexus Browse, xác nhận:

| Repository | Trạng thái mong đợi | Bằng chứng |
|---|---|---|
| nuget-hosted | Online / hosted | Có thể nhận package test |
| nuget-proxy | Online / proxy | Service index V3 truy cập được, có thể fetch upstream |
| nuget-group | Online / group | Có hosted và proxy member đúng thứ tự |

Có thể xem danh sách qua REST API:

~~~http
GET /service/rest/v1/repositories
~~~

Đây là API read-only liệt kê repository; API chi tiết NuGet group/hosted/proxy có endpoint theo format. Hãy xem OpenAPI/Swagger đúng phiên bản Nexus trước khi sử dụng GET/PUT/POST. Không viết script gọi API ghi cấu hình chỉ dựa trên JSON ví dụ chưa kiểm tra.

### Kiểm tra service index

~~~text
https://nexus.example.com/repository/nuget-hosted/index.json
https://nexus.example.com/repository/nuget-proxy/index.json
https://nexus.example.com/repository/nuget-group/index.json
~~~

Kiểm tra nhanh:

~~~bash
for name in nuget-hosted nuget-proxy nuget-group; do
  curl --fail --silent --show-error \
    "https://nexus.example.com/repository/$name/index.json" \
    -o "/tmp/$name-index.json"
  echo "$name: OK"
done
~~~

Nếu repository yêu cầu xác thực, cấp credential read bằng biến môi trường an toàn và bổ sung cơ chế auth phù hợp; không hardcode mật khẩu vào script. HTTP 200 chưa đủ: file phải là JSON V3 có resources phù hợp.

### Kiểm thử restore từ hai nguồn

Chọn một package bên ngoài chưa cache, ví dụ Newtonsoft.Json version được phép dùng, và một package nội bộ đã publish vào nuget-hosted, ví dụ Acme.Common 2.4.1.

~~~bash
dotnet restore ./src/Acme.App/Acme.App.csproj \
  --source https://nexus.example.com/repository/nuget-group/index.json
~~~

Kỳ vọng cả package công khai (từ proxy member) và package nội bộ (từ hosted member) đều resolve được. Nếu package tồn tại ở upstream nhưng lần đầu restore chậm, Nexus có thể đang fetch và lưu cache.

### Kiểm thử publish và read-back

Trên môi trường test, tạo package ID/version riêng, ví dụ Acme.Nexus.Lab 0.1.0, rồi push vào hosted. Sau đó restore hoặc tải metadata qua group:

~~~bash
dotnet nuget push ./artifacts/Acme.Nexus.Lab.0.1.0.nupkg \
  --source https://nexus.example.com/repository/nuget-hosted/index.json \
  --api-key "$NUGET_API_KEY"

dotnet add ./src/Acme.Verify/Acme.Verify.csproj package Acme.Nexus.Lab \
  --version 0.1.0 \
  --source https://nexus.example.com/repository/nuget-group/index.json
~~~

Không dùng lại package version đã có nếu deployment policy cấm redeploy. Kiểm tra component trong Browse, metadata package, file .nupkg và checksum nếu yêu cầu kiểm toán.

## 12. Symbol package và Chocolatey

### NuGet symbol packages

Từ các Nexus release hỗ trợ symbol server (Sonatype đánh dấu tính năng từ 3.95.0), NuGet hosted/proxy/group hỗ trợ .snupkg và Microsoft Symbol Server Protocol. Symbol package .snupkg chứa portable PDB để debugger tải symbol đúng với binary.

Ví dụ cấu hình project:

~~~xml
<PropertyGroup>
  <IncludeSymbols>true</IncludeSymbols>
  <SymbolPackageFormat>snupkg</SymbolPackageFormat>
</PropertyGroup>
~~~

Build/pack và push:

~~~bash
dotnet pack -c Release -o ./artifacts
dotnet nuget push ./artifacts/Acme.Common.2.4.1.nupkg \
  --source https://nexus.example.com/repository/nuget-hosted/index.json \
  --api-key "$NUGET_API_KEY"
~~~

NuGet V3 hosted nhận .snupkg bên cạnh .nupkg; dotnet nuget push có thể tự upload sibling .snupkg nếu file tồn tại. Một .snupkg không có package .nupkg tương ứng vẫn có thể được lưu nhưng không liên kết với component cha như mong đợi, gây hạn chế index/search. Kiểm tra cả package và symbol package trong cùng repository.

### Chocolatey

Sonatype bổ sung hỗ trợ Chocolatey registry qua NuGet repository từ Nexus 3.95.0. Có thể proxy/host Chocolatey package và đưa vào group; Chocolatey CLI có thể dùng NuGet V2/V3 tùy client/nguồn. Đây là chức năng bổ sung cho nhóm NuGet, cần kiểm tra tương thích client và repository version thực tế trước khi triển khai.

Không nhầm một NuGet feed group bình thường với cấu hình Chocolatey source đầy đủ; package type, API key association và lệnh choco có chi tiết riêng.

## 13. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| HTTP 502 từ group khi restore V3 | URL group root thiếu /index.json, NuGet tự nhận nhầm V2 | Dùng đúng V3 service index URL |
| HTTP 404 | Sai tên repository/path, package/version không tồn tại, group thiếu member | Kiểm tra endpoint và Browse từng member |
| HTTP 401 | Sai credential hoặc username/token | Xác minh user token/password và nguồn config thực tế |
| HTTP 403 | Đăng nhập được nhưng thiếu quyền read/add | Kiểm tra role trên group khi restore, hosted khi push |
| Push nhận HTTP 400 | Package version đã tồn tại hoặc policy từ chối | Tăng version; không phụ thuộc --skip-duplicate |
| Proxy không tải package mới | Upstream inaccessible/blocked, cache metadata hoặc negative cache | Kiểm tra remote status, TTL, invalidation đúng proxy |
| Restore thành công qua nuget.org nhưng thất bại qua Nexus | Group/member/proxy configuration hoặc auth | Kiểm tra service index, upstream, permission, member order |
| Package private không xuất hiện qua group | Hosted member chưa nằm trong group, metadata chưa đồng bộ hoặc sai group URL | Kiểm tra membership và metadata |
| dotnet restore hoạt động local nhưng CI lỗi | NuGet.Config khác scope, credential store không có trên runner | Dùng --configfile tường minh, user token/secret runtime |
| Credential không hoạt động trên Linux CI | Password được lưu encrypted theo Windows store hoặc file config không đọc được | Dùng user token phù hợp, file tạm ACL/umask 077 và cấu hình rõ ràng |
| dotnet không nhận lệnh setapikey | .NET CLI không có NuGet CLI setapikey tương đương | Dùng user token cho source auth; đối chiếu push/API key flow |
| Package trùng ID/version khác nội dung | Nhiều member có cùng package/version hoặc release bị ghi lại | Quản lý namespace/order, giữ version bất biến |
| NuGet audit/feed request bị lỗi | Client gọi vulnerability audit resource không được proxy hoặc mạng chặn | Kiểm tra NuGet client version, audit sources và resource service index |
| Symbol/PDB không tải được | .snupkg thiếu, không cùng repository hoặc symbol endpoint chưa cấu hình | Kiểm tra sibling .snupkg, SymSrv URL và quyền read |

### Thứ tự điều tra

1. **Client và URL:** xem dotnet --info, NuGet.Config đang dùng và URL V2/V3.
2. **Service index:** GET chính xác .../index.json; xác nhận JSON có resources.
3. **Group:** kiểm tra member list, order và liệu hosted/proxy có đúng format.
4. **Hosted:** kiểm tra package/version có thật và deployment policy có từ chối trùng.
5. **Proxy:** kiểm tra remote URL, Online/Blocked, outbound network và cache.
6. **Credential/role:** xác định account, user token/API key, privilege read hoặc add.
7. **Package:** kiểm tra ID/version/metadata, signature/symbol nếu áp dụng.

Không dùng một lỗi 401/403 để kết luận server hỏng; không xóa dữ liệu blob để xử lý lỗi URL/protocol. Khi gặp 502, kiểm tra V3 /index.json trước khi thay quyền.

## 14. Checklist triển khai

### Repository

- [ ] nuget-hosted là NuGet hosted, Online và có blob store phù hợp.
- [ ] nuget-proxy trỏ tới upstream đúng protocol, ví dụ NuGet.org V3.
- [ ] nuget-group chứa đúng hosted/proxy member và order đã được phê duyệt.
- [ ] URL V3 của cả ba repository kết thúc bằng /index.json.
- [ ] Version/deployment policy phù hợp package release và vòng đời package.
- [ ] Không đưa private package vào group đọc rộng ngoài ý định.

### Client và credential

- [ ] NuGet.Config khai báo source key duy nhất, URL đúng và scope cấu hình rõ.
- [ ] Restore sử dụng group; push trỏ hosted.
- [ ] Consumer dùng user token/credential phù hợp; publisher có quyền add.
- [ ] API-Key Realm và nx-apikey-all chỉ bật/cấp khi cần NuGet API key.
- [ ] Credential không commit; file tạm có quyền truy cập hạn chế và được dọn sau job.
- [ ] TLS, proxy, DNS và outbound feed hoạt động.

### Kiểm thử

- [ ] GET service index V3 trả JSON hợp lệ.
- [ ] Restore package từ hosted qua group thành công.
- [ ] Restore package công khai từ proxy qua group thành công.
- [ ] Push package test vào hosted thành công.
- [ ] Consumer restore được package vừa publish qua group.
- [ ] Version trùng được xử lý theo policy, không bật redeploy bừa bãi.
- [ ] Log CI không lộ token/password/API key.
- [ ] .snupkg/symbol server được kiểm thử nếu dự án cần debug symbol.

## 15. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao cấu hình NuGet V3 cho nuget-group cần /index.json ở cuối URL?

*Gợi ý:* Đây là V3 service index. Bỏ hậu tố có thể khiến client tự phát hiện V2/OData, gây protocol mismatch và 502.

**Câu 2.** Tại sao developer thường restore qua group còn CI release push vào hosted?

*Gợi ý:* Group gom nguồn đọc; hosted là kho nhận package nội bộ và áp dụng chính sách publish riêng.

**Câu 3.** dotnet CLI có lệnh dotnet nuget setapikey tương đương nuget setapikey không?

*Gợi ý:* Không. Theo Sonatype, dotnet CLI dùng user token để xác thực NuGet source; NuGet API-Key Realm là cơ chế riêng.

**Câu 4.** Vì sao --skip-duplicate không phải giải pháp phù hợp cho push package trùng version trên Nexus?

*Gợi ý:* Nexus trả HTTP 400 khi package đã tồn tại; tùy chọn của NuGet client kỳ vọng HTTP 409.

**Câu 5.** Restore qua group trả 404 cho package nội bộ, nhưng truy cập hosted trực tiếp được. Cần kiểm tra gì?

*Gợi ý:* Membership/order của group, URL V3 group, quyền read và metadata/cache.

### Ghi nhớ cuối bài

NuGet trên Nexus dùng ba kiểu repository với trách nhiệm riêng: **hosted lưu package nội bộ, proxy cache feed bên ngoài, group hợp nhất endpoint đọc**. Dùng V3 với URL /index.json, restore qua group và publish vào hosted. Cấu hình NuGet.Config phải tách source và credential, dùng Nexus user token/API key theo đúng client, giữ secret ngoài Git. Nghiệm thu bằng service index, restore cả package nội bộ/công khai, push package thử và restore lại qua group.

### Tài liệu tham khảo

1. [Sonatype – NuGet Repositories](https://help.sonatype.com/en/nuget-repositories.html) — tổng quan hosted/proxy/group, V2/V3 và tính năng NuGet.
2. [Sonatype – Create a NuGet Repository](https://help.sonatype.com/en/create-a-nuget-repository.html) — quy trình tạo repository.
3. [Sonatype – Configure NuGet with Nexus](https://help.sonatype.com/en/configure-nuget-with-nexus.html) — V3 /index.json, NuGet.Config, credentials, API key và user token.
4. [Sonatype – NuGet CLI Usage](https://help.sonatype.com/en/nuget-cli-usage.html) — add source, restore, publish, symbols và Chocolatey.
5. [Sonatype – API Reference](https://help.sonatype.com/en/api-reference.html) — REST endpoints cho NuGet hosted/proxy/group.
6. [Microsoft – NuGet.Config Reference](https://learn.microsoft.com/en-us/nuget/reference/nuget-config-file) — packageSources, credentials và source mapping.
7. [Microsoft – dotnet nuget add source](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-nuget-add-source) — đăng ký feed.
8. [Microsoft – dotnet nuget push](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-nuget-push) — publish package.
