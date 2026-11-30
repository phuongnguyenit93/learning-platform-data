# Chọn endpoint NuGet v2 hoặc v3 theo nhu cầu công cụ

> **Chương:** Python và NuGet  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành, gồm hosted/proxy/group repository, Maven, npm, Docker registry, chính sách lưu giữ, quyền truy cập, CI/CD, sao lưu và xử lý sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:
1. Phân biệt giao thức NuGet v2 và NuGet v3, gồm cách client khám phá metadata, tìm package và tải nội dung.
2. Nhận biết endpoint v2 kiểu OData và endpoint v3 bắt đầu từ `index.json`/service index.
3. Chọn endpoint phù hợp cho `dotnet`, NuGet CLI, Visual Studio và công cụ cũ dựa trên khả năng thực tế của client.
4. Cấu hình `NuGet.Config` với Nexus hosted/proxy/group; tách nguồn restore khỏi đích push.
5. Kiểm tra authentication, TLS, package source mapping, cache và quyền publish.
6. Chẩn đoán lỗi tương thích endpoint, package metadata, 401/403/404, TLS và restore từ môi trường sạch.

## 1. Vì sao NuGet có nhiều endpoint?

NuGet là hệ sinh thái quản lý package cho .NET. Một package thường là file `.nupkg`, chứa assembly, metadata `.nuspec`, dependency declarations và các tài nguyên khác. Client không chỉ tải file package; trước đó nó cần khám phá nguồn, tìm version, đọc metadata và chọn package tương thích với target framework/runtime.

NuGet có nhiều thế hệ giao thức truy cập nguồn package. **NuGet v2** thường dùng giao diện OData; **NuGet v3** dùng service index JSON để khám phá các resource API. Một repository có thể công bố nhiều endpoint tương thích để phục vụ client khác nhau.

Với Sonatype Nexus Repository, các loại repository NuGet phổ biến:

| Repository ví dụ | Format + type | Vai trò |
| --- | --- | --- |
| `nuget-hosted` | NuGet + hosted | Lưu package nội bộ, nhận publish |
| `nuget-proxy` | NuGet + proxy | Proxy/cache package từ upstream như nuget.org |
| `nuget-group` | NuGet + group | Endpoint đọc hợp nhất hosted và proxy |

Tên repository là ví dụ. Client thường **restore từ group**, còn pipeline **push lên hosted**. Không push vào group hoặc proxy theo giả định rằng mọi endpoint đọc đều nhận upload.

~~~mermaid
flowchart LR
    C["dotnet / NuGet CLI / Visual Studio"] --> G["Nexus NuGet group"]
    G --> H["nuget-hosted"]
    G --> P["nuget-proxy"]
    P --> U["nuget.org upstream"]
    B["CI package publisher"] -->|"push"| H
~~~

## 2. NuGet v2: OData và endpoint kiểu legacy

NuGet v2 thường dựa trên OData feed. Client có thể gọi các endpoint để tìm package/version, đọc metadata và nhận URL tải nội dung. Các query có thể xuất hiện trong URL dưới dạng `$filter`, `$orderby`, `$top`, `FindPackagesById()` hoặc các route tương đương.

Endpoint v2 thường là URL gốc của repository, ví dụ:

~~~text
https://nexus.example.com/repository/nuget-group/
~~~

Client có thể thực hiện các request dạng OData tới feed này; URL ví dụ không phải endpoint dùng chung cho mọi Nexus. Tùy recipe/version, Nexus có thể hiển thị URL v2 hoặc legacy feed riêng.

### Khi nào v2 hữu ích?

- Một công cụ cũ chỉ hỗ trợ NuGet v2.
- Một phiên bản NuGet client hoặc integration cũ không hiểu service index v3.
- Tổ chức cần giữ tương thích với quy trình restore/publish đã được xác nhận trên v2.

### Hạn chế thường gặp

- Mô hình truy vấn OData cũ có thể kém hiệu quả với một số thao tác tìm kiếm/metadata quy mô lớn.
- Client có thể cần gọi nhiều request để duyệt package/version.
- Một số tính năng mới của NuGet ecosystem được thiết kế quanh v3 resources.
- Không nên mặc định v2 luôn tương thích tốt hơn chỉ vì URL ngắn hoặc quen thuộc.

## 3. NuGet v3: service index và các resource

NuGet v3 bắt đầu từ một **service index** JSON. Endpoint thường có dạng:

~~~text
https://nexus.example.com/repository/nuget-group/v3/index.json
~~~

Client đọc service index để khám phá những resource mà server cung cấp. Các resource phổ biến trong NuGet v3 ecosystem gồm:

| Resource khái niệm | Vai trò |
| --- | --- |
| `PackageBaseAddress` / flat container | Tải package/version cụ thể và đọc package metadata dạng lightweight |
| `RegistrationsBaseUrl` | Truy vấn metadata/registration theo package và version |
| `SearchQueryService` | Tìm package theo từ khóa |
| `PackagePublish` | Resource publish package nếu server/client hỗ trợ |
| `VulnerabilityInfo` hoặc resource liên quan | Cung cấp dữ liệu advisory/vulnerability nếu nguồn hỗ trợ |

Không phải mọi server đều công bố mọi resource. Client phải dựa vào service index của endpoint thực tế thay vì giả định URL resource cố định.

### 3.1. Vì sao service index quan trọng?

Client chỉ cần biết service index; từ tài liệu JSON, nó tìm resource cần thiết. Điều đó giúp server thay đổi đường dẫn resource nội bộ mà không buộc client hard-code tất cả endpoint.

Kiểm tra service index bằng browser hoặc curl:

~~~bash
curl -fsS https://nexus.example.com/repository/nuget-group/v3/index.json
~~~

Phản hồi phải là JSON hợp lệ có danh sách resource và endpoint. Nếu trả HTML trang login, 404, redirect sai base path hoặc lỗi TLS, client sẽ không thể khám phá service.

### 3.2. V3 không có nghĩa mọi thao tác đều dùng cùng URL

Restore/search/download thường được client dẫn qua resource trong service index. Push có thể yêu cầu endpoint publish riêng và hành vi phụ thuộc server, NuGet client cùng repository recipe. Vì vậy phải phân biệt:

- **Source URL:** nguồn package được khai báo cho restore/search.
- **Service index URL:** URL v3 dùng để khám phá resource.
- **Push endpoint:** endpoint hosted nhận package upload.

Không lấy URL `/v3/index.json` rồi dùng như endpoint upload nếu Nexus UI/tài liệu không chỉ định như vậy.

## 4. So sánh v2 và v3

| Tiêu chí | NuGet v2 | NuGet v3 |
| --- | --- | --- |
| Kiểu API | OData feed | JSON service index và các resource |
| Endpoint thường gặp | Repository/feed URL gốc | URL kết thúc `v3/index.json` |
| Khám phá chức năng | Client hiểu các route/query OData | Client đọc service index |
| Tìm package | Query OData | Search resource nếu được công bố |
| Tải package | Feed cung cấp package URL | Thường qua flat-container/package resource |
| Tính tương thích | Hữu ích với client/tool cũ | Phù hợp client NuGet hiện đại |
| Hiệu năng/khả năng mở rộng | Có thể nhiều truy vấn OData | Resource tách biệt, tối ưu hơn cho nhiều luồng client |
| Cấu hình Nexus | URL v2 theo repository recipe | Service index v3 theo repository recipe |

**V3 thường là lựa chọn ưu tiên cho client hiện đại nếu Nexus và công cụ cùng hỗ trợ.** V2 vẫn cần thiết khi một công cụ legacy không tương thích v3 hoặc một quy trình cụ thể yêu cầu feed v2. Đừng chọn chỉ theo tên sản phẩm; kiểm tra phiên bản client thật và thực hiện restore/push thử.

## 5. Chọn endpoint theo công cụ

| Công cụ | Hướng chọn | Kiểm tra thực tế |
| --- | --- | --- |
| `dotnet restore` / SDK hiện đại | Ưu tiên v3 khi endpoint Nexus cung cấp và SDK hỗ trợ | Thêm source v3, restore sạch, xem diagnostic log |
| `nuget.exe` hiện đại | Dùng v3 nếu phiên bản CLI hỗ trợ; v2 khi cần tương thích | Kiểm tra version CLI và lệnh `sources` |
| Visual Studio/NuGet Package Manager | Chọn endpoint phù hợp phiên bản Visual Studio/NuGet client trong môi trường | Browse, install và restore từ solution sạch |
| Build agent cũ | Có thể cần v2 nếu NuGet client không hỗ trợ service index v3 | Chạy thử trên image/agent thực |
| Công cụ third-party | Theo giao thức mà công cụ công bố hỗ trợ | Xác minh endpoint, auth flow và TLS bằng test nhỏ |

Không thể khẳng định mọi `dotnet`, `nuget.exe` hay Visual Studio đều có cùng khả năng chỉ dựa trên tên công cụ. Ghi lại **version SDK, NuGet client, Visual Studio và OS** trong biên bản tương thích.

### 5.1. Ma trận quyết định

| Tình huống | Quyết định gợi ý | Lý do |
| --- | --- | --- |
| Toàn bộ client hiện đại đã thử thành công v3 | Chuẩn hóa v3 làm source chính | Ít endpoint, tận dụng API hiện đại |
| Một build agent cũ chỉ restore được v2 | Duy trì v2 trong thời gian migration | Tránh phá vỡ pipeline chưa nâng cấp |
| Developer dùng Visual Studio, CI dùng dotnet SDK | Thử cả hai client trên cùng group | Bảo đảm trải nghiệm local và CI giống nhau |
| Push và restore yêu cầu URL khác nhau | Khai báo source đọc và push hosted riêng | Tách giao thức/endpoint theo thao tác |
| Không chắc Nexus đang công bố gì | Lấy URL từ UI/Help của repository | Tránh tự đoán path |

## 6. Cấu hình NuGet.Config cho restore

NuGet đọc cấu hình từ nhiều cấp: machine-wide, user-level và repository/solution-level. File `NuGet.Config` có thể khai báo package source, credentials, source mapping và policy liên quan. Cấu hình theo solution giúp developer và CI dùng cùng nguồn; credential nên được cấp ngoài file version control.

Ví dụ chỉ dùng Nexus group v3:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <packageSources>
    <clear />
    <add key="nexus-v3" value="https://nexus.example.com/repository/nuget-group/v3/index.json" protocolVersion="3" />
  </packageSources>
</configuration>
~~~

`<clear />` loại các source được kế thừa trước đó ở scope cấu hình hiện hành. Điều này hữu ích khi muốn bảo đảm build không âm thầm tải từ nuget.org trực tiếp. Kiểm tra cấu hình hiệu lực vì file machine/user-level vẫn có thể ảnh hưởng tùy cấp và thứ tự merge.

Ví dụ source v2:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <packageSources>
    <clear />
    <add key="nexus-v2" value="https://nexus.example.com/repository/nuget-group/" />
  </packageSources>
</configuration>
~~~

Chỉ giữ source v2 nếu endpoint đó được Nexus hiển thị và test thành công. Không khai báo đồng thời hai URL chỉ để tăng cơ hội restore nếu chưa hiểu cách NuGet hợp nhất package sources.

### 6.1. Source mapping và dependency confusion

NuGet hỗ trợ package source mapping trong các client/configuration phù hợp. Nó có thể chỉ định package pattern nào được phép lấy từ source nào. Đây là lớp kiểm soát hữu ích khi có package nội bộ và public.

Ví dụ minh họa:

~~~xml
<configuration>
  <packageSources>
    <clear />
    <add key="nexus" value="https://nexus.example.com/repository/nuget-group/v3/index.json" />
  </packageSources>
  <packageSourceMapping>
    <packageSource key="nexus">
      <package pattern="*" />
    </packageSource>
  </packageSourceMapping>
</configuration>
~~~

Ví dụ này gửi mọi package qua một group Nexus. Với nhiều nguồn, map namespace nội bộ cụ thể và giữ public package qua nguồn được quản trị. Cần xác nhận NuGet client version hỗ trợ source mapping; không copy một mẫu nhiều source mà chưa kiểm thử.

## 7. Cấu hình credential và authentication

Repository group có thể cho phép read anonymous hoặc yêu cầu xác thực; hosted publish nên yêu cầu danh tính có quyền ghi. Tách tối thiểu:

- **Restore identity:** quyền đọc metadata và package qua group.
- **Publisher identity:** quyền push vào hosted cụ thể.
- **Administrator identity:** quản trị Nexus, không dùng trong build job.

NuGet.Config hỗ trợ phần `packageSourceCredentials` trong một số mô hình. Ví dụ minh họa cấu trúc:

~~~xml
<configuration>
  <packageSources>
    <add key="nexus-v3" value="https://nexus.example.com/repository/nuget-group/v3/index.json" />
  </packageSources>
  <packageSourceCredentials>
    <nexus-v3>
      <add key="Username" value="NUGET_READ_USER" />
      <add key="ClearTextPassword" value="READ_TOKEN_FROM_SECRET" />
    </nexus-v3>
  </packageSourceCredentials>
</configuration>
~~~

Giá trị trong ví dụ là placeholder, không phải credential. Không commit token thật vào Git. Mật khẩu NuGet được mã hóa trong một số môi trường Windows có thể gắn với user/máy cụ thể và không dùng được như credential dùng chung cho Linux runner; tránh sao chép encrypted value giữa máy.

Trong CI nên dùng secret store và cơ chế xác thực do nền tảng hỗ trợ. Lệnh `dotnet nuget add source` có thể thêm source và credential; cú pháp cụ thể phụ thuộc SDK/CLI. Một ví dụ cấu hình source không chứa secret:

~~~bash
dotnet nuget add source "https://nexus.example.com/repository/nuget-group/v3/index.json" --name nexus-v3
~~~

Với credential, cấp qua secret/credential provider hoặc biến môi trường theo cách đã kiểm thử; tránh đưa password trực tiếp vào command line vì có thể xuất hiện trong process list, shell history hoặc log.

## 8. Restore và push là hai luồng khác nhau

Restore lấy package từ source được khai báo. Push gửi một `.nupkg` đến NuGet hosted repository. Endpoint source đọc có thể là group v3, trong khi endpoint push là hosted URL được Nexus công bố.

Ví dụ restore:

~~~bash
dotnet restore MySolution.sln --configfile NuGet.Config
~~~

Ví dụ kiểm tra source:

~~~bash
dotnet nuget list source
~~~

Ví dụ push package đã pack tới hosted (endpoint minh họa; xác nhận endpoint upload của Nexus trước khi chạy):

~~~bash
dotnet nuget push ./artifacts/Acme.Data.1.4.0.nupkg --source https://nexus.example.com/repository/nuget-hosted/ --api-key NUGET_PUBLISH_KEY
~~~

`--api-key` trong NuGet CLI là cơ chế client truyền giá trị tới server; cách Nexus nhận credential/publish authorization phụ thuộc cấu hình. Không coi chuỗi API key tùy ý là quyền tự sinh; cấp user/token và privilege theo hướng dẫn Nexus. Không đẩy vào group/proxy.

Với `nuget.exe`, cú pháp thường dùng `nuget push package.nupkg -Source <source> -ApiKey <value>`; với `dotnet nuget push`, dùng `--source`/`--api-key`. Kiểm tra client version và endpoint upload cụ thể trước khi chuẩn hóa pipeline.

## 9. Kiểm tra service index v3

Service index cần trả JSON chứ không phải HTML login page. Ví dụ:

~~~bash
curl -i https://nexus.example.com/repository/nuget-group/v3/index.json
~~~

Nếu index private, dùng phương thức auth đã được Nexus hỗ trợ. Không gắn password vào URL command/log. Một response 401 khi chưa xác thực có thể là hành vi bảo vệ bình thường; sau khi gửi credential, client phải đọc được JSON.

Kiểm tra nội dung service index bằng cách xem `resources` và xác định resource tương ứng search, registrations, package base address hoặc publish nếu server cung cấp. Không hard-code resource URLs vào client thay vì dùng service index.

Đối với v2, kiểm tra feed URL theo công cụ: client có thể truy vấn metadata/OData hoặc `$metadata`. Dùng NuGet CLI/Visual Studio thực tế để xác nhận feed hợp lệ thay vì chỉ dựa vào curl trả 200.

## 10. Kiểm thử từ máy sạch

Mục tiêu là xác minh một runner mới có thể restore dependency từ Nexus mà không dựa vào global package cache hoặc source cấu hình trên laptop developer.

### 10.1. Ghi nhận toolchain

~~~bash
dotnet --info
dotnet --list-sdks
dotnet nuget list source
~~~

Với `nuget.exe`, ghi lại `nuget help` hoặc version theo lệnh được hỗ trợ. Với Visual Studio, ghi phiên bản IDE và NuGet Package Manager. Kiểm thử v2/v3 riêng trên cùng toolchain.

### 10.2. Restore với package cache mới

NuGet global packages folder có thể được đặt lại bằng biến `NUGET_PACKAGES` hoặc cấu hình tương ứng. Ví dụ PowerShell:

~~~powershell
$env:NUGET_PACKAGES = Join-Path $env:TEMP ("nuget-clean-" + [guid]::NewGuid().ToString("N"))
dotnet restore .\MySolution.sln --configfile .\NuGet.Config --force
dotnet build .\MySolution.sln --no-restore
~~~

Trong Linux/macOS, tạo thư mục mới rồi đặt `NUGET_PACKAGES` trước khi restore. Dùng working directory/agent mới nếu muốn tránh obj/project.assets.json cũ; `--force` yêu cầu đánh giá lại dependencies nhưng không tự xóa mọi cache phía Nexus.

Quan sát diagnostic output/log để xác nhận source URL là Nexus group. Có thể dùng `dotnet restore -v diag` trong lab; log cần rà soát trước khi chia sẻ vì có thể chứa đường dẫn, URL private hoặc thông tin nhạy cảm.

### 10.3. Test v2 và v3 có đối chứng

1. Tạo hai bản NuGet.Config riêng: một khai báo v2, một khai báo v3.
2. Dùng cùng project, SDK, package references và global packages folder mới cho mỗi lượt.
3. Chạy `dotnet restore` (hoặc client mục tiêu thực tế) với từng config.
4. Ghi thành công/thất bại, thời gian restore, request URL và phiên bản client.
5. Nếu một client không hỗ trợ v3, giữ endpoint v2 như giải pháp tương thích có thời hạn và lập kế hoạch nâng cấp.
6. Push package lab vào hosted, rồi restore lại qua group để chứng minh đường publish/consume hoạt động.

Không kết luận v3 tốt hơn chỉ dựa trên một request index thành công; cần kiểm tra cả restore dependency, package version, authentication và các hành vi client dùng thực tế.

## 11. Chẩn đoán sự cố

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
| --- | --- | --- |
| `NU1301` hoặc không tải được service index | URL sai, TLS, DNS, auth hoặc Nexus không phản hồi | Mở service index từ đúng runner, kiểm tra HTTP/TLS và log |
| `401 Unauthorized` | Credential thiếu/sai, source name không khớp credential mapping | Kiểm tra source URL, auth config và user identity |
| `403 Forbidden` | User xác thực được nhưng thiếu read/push privilege | Kiểm tra role trên group hoặc hosted |
| `404 Not Found` | Sai v2/v3 path, repository name sai hoặc group thiếu member | Lấy endpoint từ Nexus UI, kiểm tra hosted/proxy/group |
| Client cũ restore v3 thất bại | NuGet client không hỗ trợ service index/resource | Kiểm tra version; thử v2 feed đã được Nexus công bố |
| Restore được nhưng push thất bại | Đang dùng group URL, push endpoint sai hoặc thiếu quyền | Dùng hosted upload endpoint và publisher identity |
| Package không xuất hiện trong group | Hosted chưa nằm trong group hoặc cache/metadata chưa cập nhật | Kiểm tra hosted, group members, package ID/version |
| `NU1101` / package không tìm thấy | Package ID/version sai, nguồn không có package hoặc source mapping chặn | Xem package reference, source mapping và endpoint |
| TLS/certificate error | CA chưa tin cậy hoặc hostname mismatch | Kiểm tra chain/SAN/trust store từ runner |
| Khác biệt máy developer và CI | Config merge, SDK, cache, credentials hoặc source khác | So `dotnet --info`, source list và NuGet.Config hiệu lực |
| Timeout/5xx | Nexus, reverse proxy, upstream hoặc network có vấn đề | Đối chiếu timestamp, Nexus/upstream logs và health |

### 11.1. Trình tự điều tra

1. Ghi chính xác tool/client version, source name, endpoint và lệnh restore/push.
2. Xác định client đang gọi v2 hay v3; đọc URL request trong diagnostic log.
3. Kiểm tra DNS, HTTPS certificate và service index/feed từ chính runner lỗi.
4. Xác thực danh tính rồi mới kiểm tra privilege; phân biệt 401 và 403.
5. Kiểm tra package ID/version có trên hosted/proxy và group có member đúng.
6. Rà package source mapping, source precedence và cache global/Nexus.
7. Thử lại bằng config và package cache mới; lưu log đã che dữ liệu nhạy cảm.

Không xử lý lỗi bằng cách thêm nuget.org trực tiếp vào source nếu mục tiêu là tất cả package phải đi qua Nexus. Điều đó có thể bỏ qua proxy, chính sách audit và kiểm soát package nội bộ.

## 12. Chuyển đổi từ v2 sang v3

Khi nâng cấp client, có thể chuyển endpoint theo từng nhóm:

1. Kiểm kê client/agent: Visual Studio, .NET SDK, nuget.exe, plugin build và công cụ third-party.
2. Xác nhận Nexus version/edition có công bố v3 service index cho repository đang dùng.
3. Tạo NuGet.Config thử nghiệm v3; giữ source v2 hiện tại để rollback trong giai đoạn chuyển đổi.
4. Chạy restore sạch với solution đại diện, bao gồm private package, transitive dependency và package từ proxy.
5. Kiểm tra push qua hosted riêng; không thay URL publish bằng URL group.
6. Chuyển CI và developer theo nhóm, theo dõi `NU1301`, 401/403/404, latency và package missing.
7. Loại bỏ v2 khỏi client sau khi không còn consumer phụ thuộc và đã có kế hoạch rollback hết hiệu lực.

Không xóa repository v2 hay thay endpoint đồng loạt trước khi kiểm kê. Source URL có thể nằm trong nhiều file `NuGet.Config`, pipeline template, agent image hoặc IDE profile.

## 13. Bài thực hành: chọn endpoint theo toolchain

**Bối cảnh:** Công ty có NuGet hosted `nuget-hosted`, proxy `nuget-proxy` và group `nuget-group`. Developer dùng Visual Studio hiện hành; một build agent cũ dùng `nuget.exe`; CI mới dùng .NET SDK.

### Nhiệm vụ A — lập ma trận tương thích

| Client | Version cụ thể | Endpoint thử | Kết quả restore | Quyết định |
| --- | --- | --- | --- | --- |
| Visual Studio/NuGet | ? | v2 hoặc v3 | ? | ? |
| `nuget.exe` | ? | v2 hoặc v3 | ? | ? |
| `dotnet restore` | ? | v2 hoặc v3 | ? | ? |
| Công cụ third-party | ? | Theo tài liệu | ? | ? |

### Nhiệm vụ B — cấu hình source
1. Lấy endpoint v2 và v3 từ giao diện/cấu hình NuGet repository của Nexus.
2. Tạo NuGet.Config dùng `<clear />` và chỉ một group endpoint cho mỗi lần test.
3. Tạo read-only credential cho restore; không dùng administrator.
4. Thử restore project có cả package nội bộ từ hosted và package public từ proxy.
5. Dùng global packages folder mới để loại ảnh hưởng cache client.

### Nhiệm vụ C — publish và xác nhận
1. Build package lab `.nupkg` có ID/version mới.
2. Push vào `nuget-hosted` bằng publisher identity.
3. Restore từ `nuget-group` bằng read identity.
4. Xác nhận package metadata, dependency và version đúng.
5. Thử dùng group làm push target hoặc read-only credential để quan sát lỗi quyền/endpoint trong lab.

### Biên bản nghiệm thu

| Trường | Giá trị cần ghi |
| --- | --- |
| Nexus version/edition | Phiên bản thực tế |
| Repository | Hosted/proxy/group và format |
| V2 endpoint | URL được Nexus công bố |
| V3 endpoint | Service index URL |
| Client/toolchain | Visual Studio, SDK, nuget.exe và version |
| Config | NuGet.Config hiệu lực, source name/mapping |
| Authentication | Read/publisher identity; không ghi secret |
| TLS | Hostname, CA và kết quả kiểm tra |
| Restore | Cache mới, project, package ID/version, kết quả |
| Push | Hosted endpoint và package lab |
| Evidence | Diagnostic log đã làm sạch, request URL, thời gian |

### Câu hỏi tự đánh giá
1. NuGet v2 dùng OData feed khác NuGet v3 service index như thế nào?
2. Vì sao endpoint v3 thường kết thúc bằng `v3/index.json`?
3. Service index giúp client tìm những resource nào?
4. Vì sao không thể dùng URL restore group làm push endpoint theo mặc định?
5. Khi client cũ không hiểu v3, cần kiểm tra điều gì trước khi chọn v2?
6. Vì sao phải thử cả Visual Studio, nuget.exe và dotnet SDK đang thực tế sử dụng?
7. Authentication và repository privilege khác nhau thế nào?
8. Vì sao cần `packageSources/clear` trong một pipeline yêu cầu chỉ đi qua Nexus?
9. Package source mapping có thể hỗ trợ giảm rủi ro nào?
10. Tại sao restore thành công trên laptop chưa đủ chứng minh build agent sạch thành công?
11. Khi restore được nhưng push lỗi, cần kiểm tra URL và identity nào?
12. Những bằng chứng nào cần lưu khi chuyển nguồn NuGet từ v2 sang v3?

## 14. Ghi nhớ

- **NuGet v2** dùng OData feed; **NuGet v3** dùng JSON service index để khám phá resource như search, registration và package content.
- V3 thường phù hợp client hiện đại; v2 có thể cần cho build agent/tool legacy. Quyết định theo version client đã thử, không chỉ theo tên công cụ.
- Lấy endpoint v2/v3 chính xác từ Nexus UI/tài liệu phiên bản thực tế. URL service index v3 thường có `/v3/index.json`; URL v2 thường là feed gốc.
- **Restore từ group**, **push tới hosted** bằng publisher identity. Source URL và upload endpoint là hai vai trò cần tách.
- Dùng NuGet.Config rõ ràng, source mapping khi phù hợp, TLS hợp lệ và read/publish credential riêng; không đưa secret vào Git/log.
- Kiểm thử trên package cache mới với đúng Visual Studio, nuget.exe và .NET SDK; ghi lại source, request, package/version và kết quả.
- Chuyển v2 sang v3 theo đợt, duy trì rollback trong giai đoạn migration và chỉ bỏ endpoint cũ khi đã xác nhận không còn consumer.
